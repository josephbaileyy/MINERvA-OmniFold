#!/usr/bin/env python3
"""Copy exactly the files of FILES.tsv, unchanged and with their paths, into an empty folder.

    python3 export.py NEW_DIR              copy
    python3 export.py --check              only compare this checkout with the list

A file that is missing, or whose checksum isn't the listed one, stops the export: the small case was run with the listed versions.
Only programs and small settings files are allowed on the list, so no result can get into the folder by accident.

The minimal set is made from main. For the branch for readers, screen(files, readers=True) is stricter: it takes no file of MINERvA's
tutorial, which has no license, and none of the lines allowed only on main.

Nothing is written either if a file holds an e-mail address, the name or login of a person who isn't an author, or something that
looks like a key or token. The few such places that are meant stand in ALLOWED, each with its file and its whole line.
Addresses, logins, GitHub and GitLab accounts in web addresses, "Author:" lines and keys are found by their form; other names only if they are in NAMES.
"""
import hashlib
import io
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
COLUMNS = ["path", "job", "checked", "sha256"]
CHECKED = {"ran", "own test", "read"}
KINDS = {".py", ".json", ".h", ".cpp"}      # and CMakeLists.txt
LARGEST = 250_000            # bytes

AUTHORS = ("Joseph Bailey", "Benjamin Nachman")
AUTHOR_LOGINS = {"josephrb", "josephbailey", "josephbaileyy"}
# people whose names stand in code or records that our files began from or cite; a new one has to be added here to be found.
# The first are found anywhere, also inside a longer word; the second only as words, being parts of ordinary ones
NAMES = ("Akhtar", "Bashyal", "Carneiro", "Kleykamp", "McFarland", "Messerly", "Mikuni", "Olivier", "Perdue", "Ruterbories",
         "Schellman", "Vinicius", "Zazueta", "rymilton")
WORD_NAMES = ("Andrew", "Dan", "Mateus", "Milton")
FORMS = {
    "an e-mail address": r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![\w-])",
    "a person's name": r"(?i:%s|(?<![A-Za-z])(?:%s)(?![A-Za-z]))" % ("|".join(NAMES), "|".join(WORD_NAMES)),
    "a key or token": (r"-----BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|glpat-[A-Za-z0-9_-]{20,}|\bhf_[A-Za-z0-9]{30,}"
                       r"|A[KS]IA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|\bsk-[A-Za-z0-9_-]{20,}|xox[abprs]-[A-Za-z0-9-]{10,}|ssh-(?:rsa|ed25519) AAAA[0-9A-Za-z+/]{40,}"
                       r"|eyJ[A-Za-z0-9_-]{15,}\.eyJ[A-Za-z0-9_-]{15,}\."
                       # also as JSON writes it, "password": "...", and inside a longer name
                       r"|(?i:password|passwd|secret|api_?key|access_?token)\\?['\"]?\s*[:=]\s*\\?['\"][^'\"\s\\]{8,}\\?['\"]"
                       # without quotes, as in a .env file or a web address; a call, an index or a name with a dot on the right is code,
                       # and a full stop that only ends a sentence is not
                       r"|(?i:password|passwd|secret|api_?key|access_?token)=[A-Za-z0-9!#%^*+/_-]{8,}(?![\w!#%^*+/(\[-]|\.[\w(\[])"
                       # without quotes after a colon, as in YAML, or with blanks: only with a digit, a plain name there is code
                       r"|(?i:password|passwd|secret|api_?key|access_?token)\s*[:=]\s*(?=[A-Za-z!#%^*+/_-]*[0-9])"
                       r"[A-Za-z0-9!#%^*+/_-]{8,}(?![\w!#%^*+/(\[-]|\.[\w(\[])"
                       r"|(?i:bearer)\s+(?=[A-Za-z0-9._~+/-]*[0-9])[A-Za-z0-9._~+/-]{16,}"),
}
LOGIN = re.compile(r"(?:/pscratch/sd/[a-z]/|/global/homes/[a-z]/|/global/u[12]/[a-z]/|/global/cscratch1/sd/(?:[a-z]/)?|/global/cfs/(?:cdirs/)?[A-Za-z0-9_]+/|/home/|/Users/"
                   r"|/(?:pnfs|minerva|exp)/(?:[A-Za-z0-9_.-]+/)*users/|(?i:github\.com|gitlab\.com)/)([A-Za-z0-9][A-Za-z0-9_-]*)")
AUTHOR_LINE = re.compile(r"^\W*(?:@authors?\b|[Aa]uthors?\s*:|[Aa]uthors?\s+[-\u2013\u2014](?=\s))\s*(.*?)\s*$")
WRITTEN_BY = re.compile(r"\b[Ww]ritten by\s+([A-Z][a-z]+(?:\s[A-Z]\.)?\s[A-Z][A-Za-z]+)")
# (path, the whole line without the blanks at its ends)
ALLOWED = {
    # the network's credit
    ("nd-unfolding/omnifold_nn_core.py",
     'from the vendored ViniciusMikuni/omnifold `omnifold/net.py` (MLP, weighted_binary_'),
    ("nd-unfolding/omnifold_nn_core.py",
     '"""ViniciusMikuni/omnifold net.py MLP: Dense stack -> Dense(1) logit output."""'),
    # our comment on a cross-check by an author of the measurement that the paper cites
    ("MINERvA101/MINERvA-101-Cross-Section/runEventLoopOmniFold.cpp",
     "// Truth channel labels (KNOWN_ISSUES #13 closure, Ruterbories 0.2% cross-check)."),
}
TUTORIAL = "MINERvA101/MINERvA-101-Cross-Section/"
# the tutorial's own public comments, in its file as we hold it on main. Only for the minimal set: the branch for readers
# doesn't hold the tutorial's files
ALLOWED_ON_MAIN = {(TUTORIAL + "event/CVUniverse.h", line) for line in (
    "// matched to Dan's CCQENuInclusiveME variables from:",
    "// `/minerva/app/users/drut1186/cmtuser/Minerva_v22r1p1_OrigCCQENuInc/Ana/CCQENu/ana_common/include/CCQENuUtils.h`",
    "//Some functions to match CCQENuInclusive treatment of DIS weighting. Name matches same Dan area as before.",
)}


def texts(path, raw):
    """(where, text) of a file; an .npz is read member by member"""
    if not path.endswith(".npz"):
        return [(path, raw.decode("utf-8", "replace"))]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return [(f"{path}!{m}", z.read(m).decode(code, "replace")) for m in z.namelist() for code in ("utf-8", "utf-32-le")]


def kinds_of(line):
    """what a line, or a path, holds that must not be published"""
    kinds = [kind for kind, form in FORMS.items() if re.search(form, line)]
    if any(name not in AUTHOR_LOGINS for name in LOGIN.findall(line)):
        kinds.append("a login or account")
    others = r"\band\b|[,&.*/]|" + "|".join(AUTHORS)
    named = [m.group(1) for m in (AUTHOR_LINE.match(line), *WRITTEN_BY.finditer(line)) if m]
    if any(re.sub(others, "", name).strip() for name in named):
        kinds.append("another author")
    return kinds


def screen(files, readers=False, also=frozenset()):
    """the places of ``files`` (path -> bytes) that must not be published; a key's text is never part of the answer.
    ``also`` adds allowed (path, line) pairs: those of the texts that the builder of the branch for readers writes."""
    found, allowed = [], (ALLOWED if readers else ALLOWED | ALLOWED_ON_MAIN) | also
    for path, raw in files.items():
        if readers and path.startswith(TUTORIAL):
            found.append(f"{path}: a file of MINERvA's tutorial, which has no license")
        found += [f"{path}: its own path: {kind}" for kind in kinds_of(path)]
        for where, text in texts(path, raw):
            for n, line in enumerate(text.split("\n"), 1):
                if (path, line.strip()) in allowed:
                    continue
                found += [f"{where}:{n}: {kind}" for kind in kinds_of(line)]
    return found


def listed():
    lines = [x for x in (HERE / "FILES.tsv").read_text().splitlines() if x and not x.startswith("#")]
    if not lines or lines[0].split("\t") != COLUMNS:
        raise SystemExit(f"FILES.tsv: the columns must be {COLUMNS}")
    rows = [dict(zip(COLUMNS, x.split("\t"), strict=True)) for x in lines[1:]]
    if not rows:
        raise SystemExit("FILES.tsv: no files listed")
    paths = [r["path"] for r in rows]
    if len(set(paths)) != len(paths):
        raise SystemExit("FILES.tsv: a path is listed twice")
    for r in rows:
        p = PurePosixPath(r["path"])
        if (p.as_posix() != r["path"] or p.is_absolute() or ".." in p.parts
                or (p.suffix not in KINDS and p.name != "CMakeLists.txt") or r["checked"] not in CHECKED):
            raise SystemExit(f"FILES.tsv: not allowed: {r}")
    return rows


def contents():
    out, wrong = {}, []
    for r in listed():
        p = REPO / r["path"]
        raw = p.read_bytes() if p.resolve() == p and p.is_file() else None
        if raw is None or hashlib.sha256(raw).hexdigest() != r["sha256"] or len(raw) > LARGEST:
            wrong.append(f"{r['path']}: " + ("missing" if raw is None else "too large" if len(raw) > LARGEST else "changed since the small case was run"))
        out[r["path"]] = raw
    if wrong:
        raise SystemExit("nothing was copied:\n  " + "\n  ".join(wrong))
    if places := screen(out):
        raise SystemExit("nothing was copied, not to be published:\n  " + "\n  ".join(places))
    return out


def main(argv):
    if len(argv) != 1:
        raise SystemExit(__doc__)
    files = contents()
    if argv[0] == "--check":
        print(f"{len(files)} files are as listed")
        return 0
    target = Path(argv[0]).resolve()
    if target == REPO or REPO in target.parents:
        raise SystemExit("the new folder must be outside the repository")
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise SystemExit("the export folder must be empty")
    target.mkdir(exist_ok=True)
    for path, raw in files.items():
        (target / path).parent.mkdir(parents=True, exist_ok=True)
        (target / path).write_bytes(raw)
    there = {p.relative_to(target).as_posix(): p.read_bytes() for p in target.rglob("*") if p.is_file()}
    if there != files:
        raise SystemExit("the copy differs from the list")
    print(f"{len(files)} files copied to {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
