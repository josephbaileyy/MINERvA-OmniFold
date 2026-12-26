#!/usr/bin/env python3
"""The steps around miss_map.py in its NERSC job: the inputs' copy before it, one more check after it, and an explanation if it refused.

    miss_job.py copy    --bank BANK_V2 --manifest inputs-139.json --to NEW_FOLDER [--workers 16]
    miss_job.py check   --bank COPY --map miss_map.npz --report report.json
    miss_job.py explain --bank COPY

``copy`` puts cv.npz and the wt and tdw file of every variation into the node's memory. It opens each source with O_NOATIME, which fails instead of
moving the access time, and compares its sha256 with the manifest on the way. miss_map.py then reads only the copies.

``check`` looks at the finished map the way the 2D matcher did (2d-closeout/stageB/diagnostics/p5/build_miss_override.py). The event loop appends the
missed events in the order of the truth list, so in every playlist they must be the last rows and their truth rows must strictly increase. miss_map.py
matches by coordinates alone and doesn't use that order, so this is an independent check. The map must also be one-to-one within every playlist.
It also counts the events without a true q3 or W (NaN in the saved file).

``explain`` runs only if miss_map.py found no match. For each playlist it counts the events that share all five coordinates with another one, and the
events without a partner: as the bits stand, with every NaN made the same, and with -0 made 0 as well. It decides nothing.

Prints names, counts and verdicts, no weight. Exit 0: all good. 1: a source is refused or a check failed."""
import argparse
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import miss_map as mm  # noqa: E402

NO_TRUE_VALUE = 2801                 # s5p_universe.SENTINEL_ROWS


def copy_one(src, dst, want):
    h, fd = hashlib.sha256(), os.open(src, os.O_RDONLY | os.O_NOATIME)
    with os.fdopen(fd, "rb") as s, open(dst, "xb") as d:
        while block := s.read(1 << 24):
            h.update(block)
            d.write(block)
    mm.require(h.hexdigest() == want, f"{src} has sha256 {h.hexdigest()}, not {want}")
    return dst.stat().st_size


def copy(bank, manifest, to, workers):
    listing, variations = mm.load_manifest(manifest)
    names = ["cv.npz", *(f"{tag}_{side}.npy" for tag in variations for side in ("wt", "tdw"))]
    to.mkdir()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        size = sum(pool.map(lambda n: copy_one(bank / n, to / n, listing[n]), names))
    print(f"copied {len(names)} files, {size} bytes, every sha256 as in the manifest")


def check(bank, map_path, report):
    said = json.loads(report.read_text())
    mm.require(said["passed"] is True and said["sha256"]["miss_map.npz"] == mm.sha256(map_path), "the report doesn't say that this map passed")
    with np.load(map_path, allow_pickle=False) as z:
        row, missed = z["truth_row"], z["missed"]
    rows = sum(mm.PLAYLIST_ROWS.values())
    mm.require(row.shape == missed.shape == (rows,) and row.dtype == np.int32 and missed.dtype == np.bool_, "the map has another shape or type")
    for name, block in mm.slices(mm.PLAYLIST_ROWS).items():
        r, m = row[block], missed[block]
        mm.require(int(r.min()) == block.start and int(r.max()) == block.stop - 1 and np.unique(r).size == r.size, f"{name}: the map isn't one-to-one")
        first = r.size - int(m.sum())
        mm.require(bool(m[first:].all()), f"{name}: the missed events aren't the last rows")
        mm.require(bool(np.all(np.diff(r[first:]) > 0)), f"{name}: the missed events aren't in the order of the truth list")
        print(f"{name}: {r.size} events, {r.size - first} missed, one-to-one, missed ones last and in order")
    mm.require(int(missed.sum()) == mm.EXPECTED_MISSED, "another number of missed events")
    with np.load(bank / "cv.npz", allow_pickle=False) as cv:
        no_value = np.isnan(cv["MCgen"]).any(axis=1)
    mm.require(int(no_value.sum()) == NO_TRUE_VALUE, f"{int(no_value.sum())} events without a true q3 or W, not {NO_TRUE_VALUE}")
    print(f"events without a true q3 or W: {NO_TRUE_VALUE}, all matched; missed ones among them: {int((no_value & missed).sum())}")


def explain(bank, workers=8):
    with np.load(bank / "cv.npz", allow_pickle=False) as cv:
        sides = [np.ascontiguousarray(a).astype(np.float32, copy=False) for a in (cv["MCgen"], np.column_stack([cv[k] for k in mm.TRUTH_KEYS]))]

    def one(item):
        name, block = item
        out = []
        for how in ("as they stand", "every NaN the same", "and -0 as 0"):
            keys = []
            for a in (s[block] for s in sides):
                if how != "as they stand":
                    a = np.where(np.isnan(a), np.float32(np.nan), a)
                if how == "and -0 as 0":
                    a = a + np.float32(0)
                keys.append(np.unique(a.view(np.dtype((np.void, a.dtype.itemsize * a.shape[1]))).ravel(), return_counts=True))
            shared = [int(n[n > 1].sum()) for _, n in keys]
            k = np.concatenate([keys[0][0], keys[1][0]])
            k.sort()
            alone = k.size - 2 * int(np.count_nonzero(k[1:] == k[:-1]))
            out.append(f"{name}, {how}: {shared[0]} simulated and {shared[1]} true events share their coordinates; {alone} different coordinates stand on one side only")
        return out
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for lines in pool.map(one, mm.slices(mm.PLAYLIST_ROWS).items()):
            print("\n".join(lines), flush=True)


def main(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    sub = ap.add_subparsers(dest="step", required=True)
    c, k, x = (sub.add_parser(n, allow_abbrev=False) for n in ("copy", "check", "explain"))
    for p in (c, k, x):
        p.add_argument("--bank", type=Path, required=True)
    c.add_argument("--manifest", type=Path, required=True)
    c.add_argument("--to", type=Path, required=True)
    c.add_argument("--workers", type=int, default=16)
    k.add_argument("--map", type=Path, required=True)
    k.add_argument("--report", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.step == "copy":
            copy(a.bank, a.manifest, a.to, a.workers)
        elif a.step == "check":
            check(a.bank, a.map, a.report)
        else:
            explain(a.bank)
    except (OSError, ValueError, KeyError) as exc:
        print(f"STOP {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
