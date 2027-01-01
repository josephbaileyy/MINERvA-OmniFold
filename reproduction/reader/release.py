#!/usr/bin/env python3
"""Make the branch for readers from one commit of main, and check it. It never pushes.

    python3 release.py folder COMMIT NEW_DIR              write the branch's files into a new folder
    python3 release.py check  COMMIT DIR_OR_BRANCH        compare a folder or a branch with COMMIT, every file byte for byte
    python3 release.py branch COMMIT BRANCH [--final]     add one commit with these files to the LOCAL branch BRANCH (new: without a parent)
    python3 release.py tutorial COMMIT UPSTREAM_CLONE     apply the tutorial patch to its base commit there; the results must be COMMIT's files

The files are the programs of ../minimal/FILES.tsv, at their own paths, and the rows of CONTENTS.tsv (source: path on main; target:
path in the branch). One exception: our files of MINERvA's tutorial (no licence upstream) are not copied. The branch carries them as
a patch against the upstream commit BASE. The patch must name the blob of each of them at COMMIT; that its lines give those blobs
is what ``tutorial`` checks, and ``--final`` needs ``--upstream`` for it. Everything is read from COMMIT, never from the working folder, so nobody can edit the copy by hand: ``check``
fails for a changed, a missing and an extra file. The commit's message names COMMIT.

The texts for readers (*.md under reproduction/reader/) must hold no internal names or numbers; ``--final`` also refuses a gap that is still open
(@@NAME@@). Without it the gaps stay in, for a draft.

The branch is never merged into main, nor main into it, and no pull request is made against it: the next version is one more commit
made by this program.
"""
import argparse
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "minimal"))
import export  # noqa: E402
REPO = HERE.parents[1]
PROGRAMS, CONTENTS = "reproduction/minimal/FILES.tsv", "reproduction/reader/CONTENTS.tsv"
KINDS = {".py", ".json", ".h", ".cpp", ".md", ".tsv", ".png", ".patch"}      # and CMakeLists.txt, LICENSE
_M = "docs/orchestration/state/2d-closeout/stageF/methods/"
# the files of another kind, each by its path: what the figures are drawn from. Any other result file is refused
DATA = {_M + "note-figstyle-20261113/runs/family1b/dumps/control_plots_ext_arrays.npz",
        _M + "methods-short-20261109/lrows-g/g4-runperiod/inputs/work_proxy.npz",
        "docs/orchestration/state/precharge-20261125/inputs/replay/release.root",     # MINERvA's published result
        "2d-unfolding/minerva_paper_anc/model_ptpl_minerva_inclusive_6GeV_MINERvA_Tune_v1.txt",
        # the figures' record, which holds GENIE's binned numbers
        "docs/orchestration/state/v2-5d-own-weights-20261227/projection/note-figures/figures.json.txt"}
LARGEST = 2_000_000          # bytes; the largest is the figures' table of the projected results
TUTORIAL = "MINERvA101/MINERvA-101-Cross-Section/"
PATCH = "MINERvA101/tutorial.patch"          # its path in the branch
HOWTO = "MINERvA101/README.md"               # the reader's commands, which name BASE
BASE = "43f7f58af704b7612dfe4409d2a2f1ffd34dea38"
VERSION_LINE = "Internal records and some file names call this analysis version 2."
INTERNAL = re.compile(r"KNOWN_ISSUES|\bOI-\d|\bVL\d|DECISION-|\bPR ?#?\d|#\d{3,}|\blanes?\b|\bdirector\b|PRELIMINARY|\b[Vv]ersion 2\b|\bv2\.0\b|202[67]\d{4}|/pscratch|/global/|/home/|hub/")
GAP = re.compile(r"@@[A-Z]+@@")
# the lines of the branch that the screen of export.py would refuse and that are meant: the contact address, the paper we cite and
# our comment on its author's cross-check, and the accounts that hold the projects we credit. Each with its whole line
ALLOWED = {
    ('CITING.md',
     "2. **MINERvA's measurement**, whose data we use: D. Ruterbories *et al.* (MINERvA Collaboration), Phys. Rev. D **104**, 092007 (2021),"),
    ('README.md',
     '- **Questions:** Joseph Bailey, <josephrb@stanford.edu>, or an issue on GitHub.'),
    ('THIRD_PARTY_LICENSES.md',
     '<https://github.com/MinervaExpt/MINERvA-101-Cross-Section> has no license file. None of its files are here. Our changes to it are a patch,'),
    ('THIRD_PARTY_LICENSES.md',
     '<https://github.com/MinervaExpt/MAT> and <https://github.com/MinervaExpt/MAT-MINERvA> are under the MIT license. They are not here; the'),
    ('THIRD_PARTY_LICENSES.md',
     '<https://github.com/rymilton/unbinned_unfolding> is under the BSD 3-Clause license. None of its files are here. Our two-step loop follows'),
    ('THIRD_PARTY_LICENSES.md',
     'its method. Please cite R. Milton et al., *Tools for Unbinned Unfolding*, JINST 20 P05034 (2025).'),
    ('THIRD_PARTY_LICENSES.md',
     'activation and loss of `omnifold/net.py` in <https://github.com/ViniciusMikuni/omnifold>, which has no license file. The result'),
    ('MINERvA101/README.md',
     '[MINERvA-101-Cross-Section](https://github.com/MinervaExpt/MINERvA-101-Cross-Section). The tutorial has no license file, so its files'),
    ('MINERvA101/README.md',
     'git clone https://github.com/MinervaExpt/MINERvA-101-Cross-Section.git MINERvA101/MINERvA-101-Cross-Section'),
    ('MINERvA101/README.md',
     "To build and run them you need ROOT, the packages MAT and MAT-MINERvA from <https://github.com/MinervaExpt>, and the experiment's files."),
    ('MINERvA101/tutorial.patch',
     '+  // Truth channel labels (KNOWN_ISSUES #13 closure, Ruterbories 0.2% cross-check).'),
    ('reproduction/minimal/README.md',
     'from <https://github.com/MinervaExpt>.'),
}


def git(*a, repo=None, env=None, data=None):
    r = subprocess.run(["git", "-C", str(repo or REPO), *map(str, a)], capture_output=True, input=data, env={**os.environ, **(env or {})})
    if r.returncode:
        raise SystemExit(f"git {a[0]}: {r.stderr.decode().strip()}")
    return r.stdout


def tree(commit):
    """path -> (mode, blob) of every file of a commit"""
    out = {}
    for x in git("ls-tree", "-r", "-z", commit).decode().split("\0"):
        if x:
            head, path = x.split("\t", 1)
            out[path] = tuple(head.split()[::2])
    return out


def blobs(names):
    """The contents of many blobs, in one call."""
    raw, out = git("cat-file", "--batch", data="".join(f"{n}\n" for n in names).encode()), []
    for n in names:
        head, raw = raw.split(b"\n", 1)
        if head.split()[:2] != [n.encode(), b"blob"]:
            raise SystemExit(f"not a file: {head.decode()}")
        size = int(head.split()[2])
        out.append(raw[:size])
        raw = raw[size + 1:]
    return out


def table(raw, columns):
    lines = [x.split("\t") for x in raw.decode().splitlines() if x and not x.startswith("#")]
    if lines[0][:len(columns)] != columns:
        raise SystemExit(f"the columns must be {columns}")
    return [dict(zip(lines[0], x, strict=True)) for x in lines[1:]]


def wanted(commit, final=False):
    """target path -> bytes, all from ``commit``"""
    there = tree(commit)
    if {PROGRAMS, CONTENTS} - set(there):
        raise SystemExit(f"{commit} has no {PROGRAMS} or {CONTENTS}")
    programs, more = blobs([there[PROGRAMS][1], there[CONTENTS][1]])
    programs = table(programs, ["path", "job", "checked", "sha256"])
    ours = [r for r in programs if r["path"].startswith(TUTORIAL)]          # carried by the patch
    programs = [r for r in programs if r not in ours]
    pairs = [(r["path"], r["path"]) for r in programs] + [(r["source"], r["target"]) for r in table(more, ["source", "target"])]
    targets = [t for _, t in pairs]
    if len(set(targets)) != len(targets):
        raise SystemExit("two files for one path")
    for source, target in pairs:
        p = PurePosixPath(target)
        if there.get(source, ("",))[0] not in ("100644", "100755"):
            raise SystemExit(f"{source}: not a plain file of {commit}")
        if p.is_absolute() or ".." in p.parts or p.suffix not in KINDS and p.name not in ("CMakeLists.txt", "LICENSE") and target not in DATA:
            raise SystemExit(f"not allowed: {target}")
    files = dict(zip(targets, blobs([there[s][1] for s, _ in pairs])))
    wrong = [r["path"] for r in programs if hashlib.sha256(files[r["path"]]).hexdigest() != r["sha256"]]
    wrong += [f"{t}: larger than {LARGEST} bytes" for t, raw in files.items() if len(raw) > LARGEST]
    for r in ours:
        if r["path"] not in there or hashlib.sha256(blobs([there[r["path"]][1]])[0]).hexdigest() != r["sha256"]:
            wrong.append(r["path"])
    if ours or PATCH in files:
        named = patch_results(files.get(PATCH, b"").decode("latin-1"))
        want = {r["path"][len(TUTORIAL):]: there.get(r["path"], ("", ""))[1] for r in ours}
        wrong += [f"{PATCH}: not up to date with {n}" for n in sorted(set(want) | set(named)) if want.get(n) != named.get(n)]
        if BASE not in files.get(HOWTO, b"").decode():
            wrong.append(f"{HOWTO}: doesn't name the patch's base {BASE}")
    if wrong:
        raise SystemExit("changed since the small example was run, or too large:\n  " + "\n  ".join(wrong))
    problems = [p for (s, t) in pairs if s.startswith("reproduction/reader/") and s.endswith(".md") for p in reader_text(t, files[t].decode(), set(targets), final)]
    if problems:
        raise SystemExit("the texts for readers:\n  " + "\n  ".join(problems))
    theirs = {r["sha256"] for r in ours}
    places = [f"{t}: a file of MINERvA's tutorial, which has no license" for t, raw in files.items() if hashlib.sha256(raw).hexdigest() in theirs]
    places += export.screen({t: readable(t, raw) for t, raw in files.items()}, readers=True, also=ALLOWED)
    if places:
        raise SystemExit("not to be published:\n  " + "\n  ".join(places))
    return files


def readable(path, raw):
    """What the screen reads of a file. A .root file is mostly compressed bytes, in which three letters in a row can look like
    a name: of it only the runs of ten or more readable characters are screened. Its compressed contents aren't read."""
    return b"\n".join(re.findall(rb"[ -~]{10,}", raw)) if path.endswith(".root") else raw


def patch_results(patch):
    """path -> the blob the patch says it makes, for every file it touches"""
    out, name = {}, None
    for line in patch.splitlines():
        if line.startswith("diff --git "):
            name = line.split(" b/", 1)[1]
            out[name] = ""
        elif name and line.startswith("index ") and not out[name]:
            out[name] = line.split("..", 1)[1].split()[0]
    return out


def tutorial(files, upstream):
    """Apply the patch to BASE in a temporary index of an upstream clone: nothing of that clone is run or changed."""
    with tempfile.TemporaryDirectory() as t:
        env = {"GIT_INDEX_FILE": f"{t}/index"}
        git("read-tree", BASE, repo=upstream, env=env)
        git("-c", "core.hooksPath=/dev/null", "apply", "--cached", "--whitespace=nowarn", "-", repo=upstream, env=env, data=files[PATCH])
        made = {x.split("\t", 1)[1]: x.split()[1] for x in git("ls-files", "-s", "-z", repo=upstream, env=env).decode().split("\0") if x}
    wrong = []
    for name, blob in patch_results(files[PATCH].decode("latin-1")).items():
        if made.get(name) != blob:
            wrong.append(f"after the patch, not as on main: {name}")
    return wrong


def reader_text(name, text, targets, final):
    """What a reader's text must not hold: internal names and numbers, links to files that aren't there, and for --final open gaps."""
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        out += [f"{name}:{i}: internal: {m.group()}" for m in INTERNAL.finditer(line.replace(VERSION_LINE, ""))]
        if final:
            out += [f"{name}:{i}: still open: {m.group()}" for m in GAP.finditer(line)]
        for link in re.findall(r"\]\(([^)#]+)[^)]*\)", line):
            if "://" not in link and os.path.normpath(PurePosixPath(name).parent / link) not in targets:
                out.append(f"{name}:{i}: no such file: {link}")
    return out


def compare(files, there):
    """The differences between what should be there and what is there."""
    return ([f"missing: {p}" for p in sorted(set(files) - set(there))] + [f"extra: {p}" for p in sorted(set(there) - set(files))]
            + [f"changed: {p}" for p in sorted(set(files) & set(there)) if files[p] != there[p]])


def present(where):
    """path -> bytes of a folder or of a branch"""
    if Path(where).is_dir():
        d = Path(where)
        odd = [p for p in d.rglob("*") if p.is_symlink()]
        if odd:
            raise SystemExit(f"a link: {odd[0]}")
        return {p.relative_to(d).as_posix(): p.read_bytes() for p in d.rglob("*") if p.is_file() and p.relative_to(d).parts[0] != ".git"}
    t = tree(git("rev-parse", "--verify", f"{where}^{{commit}}").decode().strip())
    odd = [p for p, (mode, _) in t.items() if mode != "100644"]
    if odd:
        raise SystemExit(f"not a plain file: {odd[0]}")
    return dict(zip(t, blobs([b for _, b in t.values()])))


def make_branch(commit, branch, files, now):
    if branch in ("main", "HEAD") or not re.fullmatch(r"[a-z][a-z0-9._/-]*", branch):
        raise SystemExit(f"not a name for this branch: {branch}")
    ref = f"refs/heads/{branch}"
    old = subprocess.run(["git", "-C", str(REPO), "rev-parse", "-q", "--verify", ref], capture_output=True, text=True).stdout.strip()
    if old and "Made from commit " not in git("log", "-1", "--format=%B", old).decode():
        raise SystemExit(f"{branch} exists and wasn't made by this program")
    with tempfile.TemporaryDirectory() as t:
        env = {"GIT_INDEX_FILE": f"{t}/index"}
        lines = "".join(f"100644 {git('hash-object', '-w', '--stdin', data=raw).decode().strip()}\t{p}\n" for p, raw in sorted(files.items()))
        git("update-index", "--add", "--index-info", env=env, data=lines.encode())
        made = git("write-tree", env=env).decode().strip()
    if old and git("rev-parse", f"{old}^{{tree}}").decode().strip() == made:
        raise SystemExit(f"{branch} already holds exactly these files")
    message = f"The code for readers\n\nMade from commit {commit} of the branch main by reproduction/reader/release.py.\n"
    new = git("commit-tree", made, *(["-p", old] if old else []), "-F", "-", data=message.encode(), env={"GIT_AUTHOR_DATE": now, "GIT_COMMITTER_DATE": now}).decode().strip()
    git("update-ref", ref, new, old or "0" * 40)
    return new


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("what", choices=("folder", "check", "branch", "tutorial"))
    ap.add_argument("commit")
    ap.add_argument("where")
    ap.add_argument("--final", action="store_true", help="refuse open gaps in the texts")
    ap.add_argument("--upstream", help="a clone of MINERvA's tutorial; --final needs it")
    a = ap.parse_args(argv)
    commit = git("rev-parse", "--verify", f"{a.commit}^{{commit}}").decode().strip()
    files = wanted(commit, a.final)
    where = a.where
    upstream = where if a.what == "tutorial" else a.upstream
    if a.final and not upstream and PATCH in files:
        raise SystemExit("--final needs --upstream: the patch has to be tried")
    wrong = tutorial(files, upstream) if upstream else []
    if wrong:
        raise SystemExit("\n  ".join(["the tutorial patch:", *wrong]))
    if a.what == "tutorial":
        print(f"the patch on {BASE} gives {len(patch_results(files[PATCH].decode('latin-1')))} files as in {commit}")
        return 0
    if a.what == "folder":
        d = Path(where).resolve()
        if d == REPO or REPO in d.parents:
            raise SystemExit("the new folder must be outside the repository")
        d.mkdir()
        for p, raw in files.items():
            (d / p).parent.mkdir(parents=True, exist_ok=True)
            (d / p).write_bytes(raw)
    elif a.what == "branch":
        where = make_branch(commit, where, files, git("log", "-1", "--format=%cI", commit).decode().strip())
    wrong = compare(files, present(where))
    if wrong:
        print("DIFFERENT from " + commit, *wrong, sep="\n  ")
        return 1
    print(f"{len(files)} files, all as in {commit}: {where}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
