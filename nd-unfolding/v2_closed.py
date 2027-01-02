#!/usr/bin/env python3
"""The closed folder in which version 2's steps run, so that no output leaves it before the director's V2-OPEN line.

    v2_closed.py make DIR COMMIT --source REPO --sparse FILE      make DIR (mode 700): DIR/repo, a separate clone at COMMIT, DIR/scratch, DIR/runs, DIR/out, DIR/tmp
    v2_closed.py run NAME [--stdout FILE] -- PROGRAM.py ARGS      run one program with v2_run_zen.py; everything it prints goes to files in DIR/out
    v2_closed.py commit WHAT                                      commit version 2's folder and its profile, on the clone's own branch
    v2_closed.py check                                            is this clone closed?

``run``, ``commit`` and ``check`` are started from DIR/repo itself. The clone has no remote, a hook that refuses every push, push addresses that lead
nowhere, and its branches are hidden from a fetch. A fetch by a commit's full number, and a clone of it, can't be refused by git, so
no commit is named on the screen: the numbers are in DIR/out/steps.tsv, with every start and every end. FILE lists the clone's sparse-checkout
patterns. On the screen ``run`` shows the name, the exit code, the time, and the output file with its sha256, also when the program fails: a
STOP line can hold a value. ``run`` starts only committed programs, and refuses an argument that names a new file outside DIR. After V2-OPEN the
branch is pushed as it is. That is done by hand: take away the hook and the settings below.
CANNOT AUTHORIZE: a run, a number or a claim.
"""
import argparse
import hashlib
import os
import re
import stat
import subprocess
import sys
import time
from pathlib import Path

ND = Path(__file__).resolve().parent
REPO = ND.parent
V2 = "docs/orchestration/state/v2-5d-own-weights-20261227"      # as v2_profile.py has it; a test compares them
PROFILE = "nd-unfolding/profiles/v2.json"
BRANCH = "v2-closed-run"
FOLDERS = ("scratch", "runs", "out", "tmp")
HUB = Path("/home/agent/director-tools")
NOWHERE = "closed-until-v2-open://"                          # no such protocol, so git stops before it asks any host
SETTINGS = {"v2.closed": ["true"], f"url.{NOWHERE}.pushInsteadOf": [""], "transfer.hideRefs": ["refs/", "HEAD"], "gc.auto": ["0"],
            "user.name": ["infra-247"], "user.email": ["infra-247@minerva-omnifold.invalid"]}
HOOK = "#!/bin/sh\necho 'STOP: this clone holds version 2 values and is closed until the V2-OPEN line' >&2\nexit 1\n"
TRAILERS = "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_01BWHQ5pdShXPAibZg49FfFe\n"


def need(ok, why: str) -> None:
    if not ok:
        raise SystemExit(f"STOP v2_closed: {why}")


def git(root: Path, *a, ok=(0,)) -> str:
    r = subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True)
    need(r.returncode in ok, f"git {a[0]} ended with {r.returncode}: {r.stderr.strip()[:200]}")
    return r.stdout


def outside(d: Path) -> None:
    """``d`` is in no git checkout and not under the hub."""
    need(not any((p / ".git").exists() for p in (d, *d.parents)), f"{d} is in a git checkout")
    need(not d.is_relative_to(HUB) and not d.is_relative_to(HUB.resolve()), f"{d} is under the hub")


def closed(root: Path = REPO) -> Path:
    """The closed folder that ``root`` is the clone of, or stop."""
    d = Path(root).resolve().parent
    need(Path(root).name == "repo" and (root / ".git").is_dir(), f"{root} isn't a closed folder's own clone")
    outside(d)
    st = d.stat()
    need(stat.S_IMODE(st.st_mode) == 0o700 and st.st_uid == os.getuid(), f"{d} isn't mode 700 and ours")
    for x in FOLDERS:
        need((d / x).is_dir() and not (d / x).is_symlink(), f"{d / x} isn't a folder")
    for k, want in SETTINGS.items():
        need(git(root, "config", "--local", "--get-all", k, ok=(0, 1)).splitlines() == want, f"the clone's setting {k} isn't what make wrote")
    urls = git(root, "config", "--get-regexp", r"^url\.", ok=(0, 1)).splitlines()       # of every level: a longer match elsewhere would win
    urls = [u for u in urls if not re.match(r"url\.https://[a-z0-9.-]+\.invalid/\.insteadof ", u)]      # these only block an address: .invalid is no real host
    need(len(urls) == 1, f"{len(urls)} settings change addresses, not only the clone's own")
    need(git(root, "remote") == "", "the clone has a remote")
    need(git(root, "worktree", "list", "--porcelain").count("worktree ") == 1, "the clone has another worktree")
    hook = root / ".git/closed-hooks/pre-push"
    need(git(root, "rev-parse", "--path-format=absolute", "--git-path", "hooks").strip() == str(hook.parent), "the clone's hooks are elsewhere")
    need(hook.is_file() and hook.read_text() == HOOK and os.access(hook, os.X_OK), "the hook that refuses a push isn't there")
    need(git(root, "symbolic-ref", "-q", "--short", "HEAD", ok=(0, 1)).strip() == BRANCH, f"the clone isn't on {BRANCH}")
    return d


def make(d: Path, commit: str, source: Path, sparse: Path) -> None:
    need(re.fullmatch("[0-9a-f]{40}", commit), "give the full commit")
    need(d.is_absolute() and not os.path.lexists(d), f"{d} is there already, or isn't a full path")
    outside(d.resolve())
    want = sparse.read_text()
    d.mkdir(mode=0o700)
    os.chmod(d, 0o700)
    for x in FOLDERS:
        (d / x).mkdir()
    root = d / "repo"
    r = subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", "--no-tags", str(source), str(root)], capture_output=True, text=True)
    need(r.returncode == 0, f"git clone: {r.stderr.strip()[:200]}")
    git(root, "remote", "remove", "origin")
    for b in git(root, "for-each-ref", "--format=%(refname)").splitlines():
        git(root, "update-ref", "--no-deref", "-d", b)
    for k, vs in SETTINGS.items():
        for v in vs:
            git(root, "config", "--local", "--add", k, v)
    hook = root / ".git/closed-hooks/pre-push"
    hook.parent.mkdir()
    hook.write_text(HOOK)
    hook.chmod(0o755)
    git(root, "config", "--local", "core.hooksPath", str(hook.parent))
    git(root, "sparse-checkout", "init", "--no-cone")
    (root / ".git/info/sparse-checkout").write_text(want)
    git(root, "checkout", "-q", "-b", BRANCH, commit)
    closed(root)
    print(f"PASS v2_closed: {d}, a clone at {commit}, branch {BRANCH}", flush=True)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def row(d: Path, *cells) -> None:
    with open(d / "out/steps.tsv", "a") as fh:
        print(time.strftime("%FT%TZ", time.gmtime()), *cells, sep="\t", file=fh)


def new_and_outside(d: Path, arg: str) -> bool:
    """Whether an argument names a file that isn't there yet and wouldn't be in the closed folder."""
    p = Path(arg.split("=", 1)[1] if arg.startswith("--") and "=" in arg else arg)
    return ("/" in str(p)) and not (d / "runs" / p).exists() and not (d / "runs" / p).resolve().is_relative_to(d)


def run(name: str, argv: list, stdout: Path | None = None, root: Path = REPO) -> int:
    """One program. Its exit code is this one's. Nothing it says reaches the screen."""
    d = closed(root)
    need(re.fullmatch(r"[\w.-]+", name), "a name has letters, digits, dots and dashes only")
    need(argv and Path(argv[0]).resolve().is_relative_to(root) and Path(argv[0]).is_file(), "the program isn't one of this clone's")
    argv = [str(Path(argv[0]).resolve()), *map(str, argv[1:])]
    left = git(root, "status", "--porcelain", "--untracked-files=all", "--", "nd-unfolding", f":(exclude){PROFILE}").splitlines()
    need(not left, f"{len(left)} programs aren't as committed: {left[:3]}")
    out_there = [a for a in argv[1:] if new_and_outside(d, a)]
    need(not out_there, f"these would be made outside the closed folder: {out_there}")
    log = d / "out/steps.tsv"
    n = 1 + sum("\tSTART\t" in x for x in log.read_text().splitlines()) if log.exists() else 1
    text, out = d / f"out/{n:03d}-{name}.txt", None
    if stdout is not None:
        out = Path(stdout).resolve()
        need(out.is_relative_to(d) and not os.path.lexists(out), f"{stdout} is there already, or isn't in the closed folder")

    row(d, f"{n:03d}", "START", name, " ".join(a.replace(str(d), "$C") for a in argv))
    t = time.time()
    with open(text, "xb") as e, open(out, "xb") if out else open(os.devnull, "wb") as o:
        rc = subprocess.run([sys.executable, "-I", "-B", str(root / "nd-unfolding/v2_run_zen.py"), *argv], stdin=subprocess.DEVNULL,
                            stdout=o if out else e, stderr=e, cwd=d / "runs",
                            env={**os.environ, "TMPDIR": str(d / "tmp"), "MPLCONFIGDIR": str(d / "tmp/mpl")}).returncode
    row(d, f"{n:03d}", "END", name, f"rc {rc}, {time.time() - t:.0f} s, {text.name} {sha(text)}" + (f", {out.name} {sha(out)}" if out else ""))
    print(f"{n:03d} {name}: rc {rc}, {time.time() - t:.0f} s, output in out/{text.name}, sha256 {sha(text)}", flush=True)
    return rc


def commit(what: str, root: Path = REPO) -> None:
    d = closed(root)
    need(re.fullmatch(r"[\w .,()/-]+", what), "say what in plain words")
    there = [p for p in (V2, PROFILE) if (root / p).exists()]
    need(there, "there is nothing of version 2's here")
    git(root, "add", "-A", "--sparse", "--", *there)
    git(root, "commit", "-q", "--allow-empty", "-m", f"[v2 closed run] {what}\n\nPRELIMINARY. Committed in the closed clone, before V2-OPEN.\n\n{TRAILERS}")
    left = git(root, "status", "--porcelain", "--ignored", "--untracked-files=all", "--", V2, PROFILE).splitlines()
    need(not left, f"{len(left)} files of version 2's aren't in the commit: {left[:3]}")
    row(d, "", "COMMIT", what, git(root, "rev-parse", "HEAD").strip())
    print(f"committed: {what}", flush=True)


def main(argv=None, root: Path = REPO) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    program = argv[argv.index("--") + 1:] if "--" in argv else []
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make", allow_abbrev=False)
    m.add_argument("dir", type=Path)
    m.add_argument("commit")
    m.add_argument("--source", type=Path, required=True)
    m.add_argument("--sparse", type=Path, required=True)
    r = sub.add_parser("run", allow_abbrev=False)
    r.add_argument("name")
    r.add_argument("--stdout", type=Path)
    sub.add_parser("commit", allow_abbrev=False).add_argument("what")
    sub.add_parser("check", allow_abbrev=False)
    a = ap.parse_args(argv[:argv.index("--")] if "--" in argv else argv)
    os.umask(0o077)
    if a.cmd == "make":
        make(a.dir, a.commit, a.source, a.sparse)
    elif a.cmd == "run":
        return run(a.name, program, a.stdout, root)
    elif a.cmd == "commit":
        commit(a.what, root)
    else:
        print(f"PASS v2_closed: {closed(root)} is closed", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
