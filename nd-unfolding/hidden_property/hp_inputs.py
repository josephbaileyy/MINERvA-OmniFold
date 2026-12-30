#!/usr/bin/env python3
"""Copies the inputs named in inputs.tsv into the node's memory for the hidden-property job, each against its sha256.

The originals are opened without moving their access time (ref_g1.copy_noatime, which also reads each copy back). ``--to`` must not
exist. Beside the copies: one list "sha256  path" for each generator, in the table's order, as hp_gen.py takes it. If one file is
missing or differs, the program stops with an error and writes no list. ``--look`` only opens every file in the same way, reads none
and writes nothing: for the login step, before a node is asked for.

MEASURES: nothing. CANNOT AUTHORIZE: a run, or the opening of a file that the director's form doesn't name.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "ref_g1")]
import hp_count as H  # noqa: E402
import ref_g1 as R  # noqa: E402

LISTS = {"genie_cv": "genie/genie_mefhc_cv_ALL.gst.root", "genie_mec": "genie/genie_mefhc_mec_ALL.gst.root", "nuwro_flat": "nuwro_flat/", "gibuu": "gibuu/"}
need = H.need


def table(path: Path) -> list[tuple[str, str, Path]]:
    """The rows (place, sha256, original)."""
    rows = [x.split("\t") for x in path.read_text().splitlines()]
    need(len(rows) > 1 and rows[0] == ["place", "sha256", "path"] and all(len(r) == 3 for r in rows), "the table can't be read")
    for place, sha, src in rows[1:]:
        p = PurePosixPath(place)
        need(not p.is_absolute() and ".." not in p.parts and str(p) == place, f"{place}: not a place below the folder")
        need(len(sha) == 64 and set(sha) <= set("0123456789abcdef") and src.startswith("/") and not set(src) & set(" \n"), f"{place}: no sha256 or no full path")
    need(len({r[0] for r in rows}) == len(rows), "two files have one place")
    return [(a, b, Path(c)) for a, b, c in rows[1:]]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="hp_inputs.py", allow_abbrev=False)
    ap.add_argument("--table", type=Path, default=HERE / "inputs.tsv")
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--to", type=Path)
    what.add_argument("--look", action="store_true")
    a = ap.parse_args(argv)
    try:
        rows = table(a.table)
        for place, _, src in rows:
            need(src.is_file(), f"{place}: no file")
            R.open_noatime(src).close()
        size = sum(src.stat().st_size for _, _, src in rows)
        if a.look:
            print(f"there: {len(rows)} files, {size / 1e9:.1f} GB; none was read")
            return 0
        a.to.mkdir()
        need(2 * size < shutil.disk_usage(a.to).free, "less than twice the files' size is free")
        for place, _, _ in rows:
            (a.to / place).parent.mkdir(parents=True, exist_ok=True)

        def one(row):
            place, sha, src = row
            need(R.copy_noatime(src, a.to / place) == sha, f"{place}: another sha256")
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(one, rows))
        for name, start in LISTS.items():
            mine = [f"{sha}  {a.to / place}\n" for place, sha, _ in rows if place.startswith(start)]
            need(mine, f"no file for {name}")
            (a.to / f"{name}.list").write_text("".join(mine))
    except (H.C.Refused, ValueError, OSError, R.GateFailure) as e:
        print(f"refusing: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(f"copied: {len(rows)} files, {size / 1e9:.1f} GB, every sha256 as in the table")
    return 0


if __name__ == "__main__":
    sys.exit(main())
