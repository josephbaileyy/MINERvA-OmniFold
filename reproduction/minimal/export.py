#!/usr/bin/env python3
"""Copy exactly the files of FILES.tsv, unchanged and with their paths, into an empty folder.

    python3 export.py NEW_DIR              copy
    python3 export.py --check              only compare this checkout with the list

A file that is missing, or whose checksum isn't the listed one, stops the export: the small case was run with the listed versions.
Only programs and small settings files are allowed on the list, so no result can get into the folder by accident.
"""
import hashlib
import sys
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
COLUMNS = ["path", "job", "checked", "sha256"]
CHECKED = {"ran", "own test", "read"}
KINDS = {".py", ".json", ".h", ".cpp"}      # and CMakeLists.txt
LARGEST = 250_000            # bytes


def listed():
    lines = [x for x in (HERE / "FILES.tsv").read_text().splitlines() if x and not x.startswith("#")]
    if lines[0].split("\t") != COLUMNS:
        raise SystemExit(f"FILES.tsv: the columns must be {COLUMNS}")
    rows = [dict(zip(COLUMNS, x.split("\t"), strict=True)) for x in lines[1:]]
    paths = [r["path"] for r in rows]
    if len(set(paths)) != len(paths):
        raise SystemExit("FILES.tsv: a path is listed twice")
    for r in rows:
        p = PurePosixPath(r["path"])
        if p.is_absolute() or ".." in p.parts or (p.suffix not in KINDS and p.name != "CMakeLists.txt") or r["checked"] not in CHECKED:
            raise SystemExit(f"FILES.tsv: not allowed: {r}")
    return rows


def contents():
    out, wrong = {}, []
    for r in listed():
        p = REPO / r["path"]
        raw = p.read_bytes() if p.is_file() and not p.is_symlink() else None
        if raw is None or hashlib.sha256(raw).hexdigest() != r["sha256"] or len(raw) > LARGEST:
            wrong.append(f"{r['path']}: " + ("missing" if raw is None else "too large" if len(raw) > LARGEST else "changed since the small case was run"))
        out[r["path"]] = raw
    if wrong:
        raise SystemExit("nothing was copied:\n  " + "\n  ".join(wrong))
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
    target.mkdir()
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
