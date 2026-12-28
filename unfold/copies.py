#!/usr/bin/env python3
"""unfold/ holds the unfolding programs in one folder. Each is a copy of an older file, equal to it except for the lines that
COPIES.json lists. While both exist, a fix made in only one of them makes this check fail.

    python3 unfold/copies.py            # check; exit 1 if a copy differs, or if a file here is not listed
    python3 unfold/copies.py --write    # make the copies from the older files and the list
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OWN = {"COPIES.json", "README.md", "copies.py", "test_unfold.py"}      # written for this folder, not copies


def listed(root):
    return json.loads((root / "unfold/COPIES.json").read_text(encoding="utf-8"))["copies"]


def made(root, entry):
    """The copy's bytes: the older file with each listed line replaced. A line that isn't there the listed number of times (once, if none is given) is refused."""
    lines = (root / entry["from"]).read_bytes().split(b"\n")
    for before, after, *count in entry["changes"]:
        at = [i for i, line in enumerate(lines) if line == before.encode()]
        if len(at) != (count[0] if count else 1):
            raise ValueError(f"{entry['from']}: the line {before!r} is there {len(at)} times, not {count[0] if count else 1}")
        for i in at:
            lines[i] = after.encode()
    return b"\n".join(lines)


def problems(root=ROOT):
    found, copies = [], listed(root)
    for name, entry in copies.items():
        try:
            want = made(root, entry)
            if (root / name).read_bytes() != want:
                found.append(f"{name}: not {entry['from']} with the listed lines replaced")
        except (OSError, ValueError) as problem:
            found.append(f"{name}: {problem}")
    for path in sorted((root / "unfold").rglob("*")):
        name = path.relative_to(root).as_posix()
        if path.is_file() and "__pycache__" not in path.parts and name not in copies and path.name not in OWN:
            found.append(f"{name}: not listed in COPIES.json")
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--write", action="store_true")
    if parser.parse_args(argv).write:
        for name, entry in listed(ROOT).items():
            (ROOT / name).write_bytes(made(ROOT, entry))
    found = problems()
    print("\n".join(found) if found else f"{len(listed(ROOT))} files are their older files with only the listed lines replaced")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
