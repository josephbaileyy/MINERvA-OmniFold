#!/usr/bin/env python3
"""Test D's inputs from the file with the particle clouds, and control 3: are its simulated events the event file's?

    lp_prep.py --clouds of_inputs_pc_fullcloud.npz --clouds-sha256 SHA --events of_inputs_5d_v2.npz
               --events-sha256 SHA --out extras.npz

Both files are opened by their full path with O_NOATIME, and no folder is listed. The cloud file's sha256 is checked before
anything else is read from it, and its size, times and inode must not move while it is read.

For every simulated event: the energy sum and the number of its stored clusters (at most the twelve with the most energy),
and the number of its stored true protons (|code| 2212 among at most twelve particles). ``part_reco`` is (events, 12, 3) =
energy, position, z; ``part_gen`` is (events, 12, 5) = energy, px, py, pz, code; both by falling energy, filled up with zeros
(``pet/dump_pointcloud_inputs.py``).

The events are the same if ``w_truth``, ``w_reco``, ``pass_reco`` and ``pass_truth`` agree bit for bit, and reconstructed pT
and p-parallel for every detected event. The clusters and the true protons have nothing to be compared with; for them the
program refuses values that can't be right, and asks that at least 90% of the missed events that pass the truth selection
have a stored true particle (before 28 June 2026 nearly all of them had none).

EXIT CODES. 0: done. 3: something is wrong with the cloud file; no summaries are written, ``NO-D`` beside them says what
differed, and test D doesn't run (the other tests don't need the file). 2: anything else; the job stops.

MEASURES: whether the events agree. It prints counts and pass or fail, no spectrum. CANNOT AUTHORIZE: a run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path

import numpy as np

PER_EVENT = ("w_truth", "w_reco", "pass_reco", "pass_truth")
STORED = 12
PROTON = 2212
CHUNK = 2_000_000
MISSED_WITH_A_PARTICLE = 0.9


class PrepError(RuntimeError):
    pass


class NoD(PrepError):
    """The cloud file is not the recorded one, or it doesn't hold the event file's simulated events."""


def open_noatime(path: Path):
    """No fallback: a file that can't be opened this way stops the program."""
    return os.fdopen(os.open(path, os.O_RDONLY | os.O_NOATIME), "rb")


def stat_of(path: Path) -> dict:
    s = os.stat(path)
    return {"bytes": s.st_size, "mtime_ns": s.st_mtime_ns, "atime_ns": s.st_atime_ns, "inode": s.st_ino}


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open_noatime(path) as fh:
        while block := fh.read(1 << 24):
            h.update(block)
    return h.hexdigest()


def rows(path: Path, name: str, chunk: int = CHUNK):
    """One array of an .npz in blocks of rows, so that a cloud never has to fit into memory as a whole."""
    with open_noatime(path) as raw_file, zipfile.ZipFile(raw_file) as z, z.open(name + ".npy") as fh:
        version = np.lib.format.read_magic(fh)
        read = np.lib.format.read_array_header_1_0 if version == (1, 0) else np.lib.format.read_array_header_2_0
        shape, fortran, dtype = read(fh)
        if fortran or dtype.hasobject or not shape:
            raise PrepError(f"{name}: the array can't be read by rows")
        yield shape, dtype
        size, left = int(np.prod(shape[1:], dtype=np.int64)) * dtype.itemsize, shape[0]
        while left:
            n = min(chunk, left)
            raw = fh.read(n * size)
            if len(raw) != n * size:
                raise PrepError(f"{name} ends early")
            yield np.frombuffer(raw, dtype).reshape((n, *shape[1:]))
            left -= n


def whole(path: Path, name: str) -> np.ndarray:
    it = rows(path, name)
    next(it)
    return np.concatenate(list(it))


def clusters(block: np.ndarray) -> np.ndarray:
    e = block[:, :, 0].astype(np.float64)
    if not np.all(np.isfinite(e)) or np.any(e < 0):
        raise PrepError("a cluster's energy is negative or not finite")
    if np.any(np.diff(e, axis=1) > 0):
        raise PrepError("the clusters are not in the order of falling energy: the columns are not what we expect")
    return np.column_stack([e.sum(1), (e > 0).sum(1)]).astype(np.float32)


def protons(block: np.ndarray) -> np.ndarray:
    """The numbers of stored true protons and of all stored true particles."""
    code = block[:, :, 4]
    if not np.all(np.isfinite(code)) or np.any(code != np.round(code)):
        raise PrepError("a particle code is not a whole number: the columns are not what we expect")
    return np.column_stack([(np.abs(code) == PROTON).sum(1), (block[:, :, 0] > 0).sum(1)]).astype(np.int8)


def per_block(path: Path, name: str, columns: int, n: int, f) -> np.ndarray:
    it = rows(path, name)
    shape, _ = next(it)
    if shape != (n, STORED, columns):
        raise PrepError(f"{name} has the shape {shape}, not {(n, STORED, columns)}")
    return np.concatenate([f(b) for b in it])


def same_events(clouds: Path, events: Path) -> dict:
    """Control 3. Returns the event file's flags and the counts; raises ``NoD`` if anything differs."""
    differ, keep = [], {}
    for name in PER_EVENT:
        a, b = whole(clouds, name), whole(events, name)
        if a.dtype != b.dtype or a.shape != b.shape or a.tobytes() != b.tobytes():
            differ.append(name)
        keep[name] = b
    det = keep["pass_reco"].astype(bool)
    a, b = whole(clouds, "reco_scalars"), whole(events, "MCreco")
    if len(a) != len(b) or len(b) != len(det) or \
            not np.array_equal(a[det, :2].astype(np.float32), b[det, :2].astype(np.float32)):
        differ.append("reconstructed pT and p-parallel")
    if differ:
        raise NoD(f"not the same events: {', '.join(differ)} ({len(det)} events, {int(det.sum())} detected)")
    return {"events": len(det), "detected": int(det.sum()), "pass_reco": det, "pass_truth": keep["pass_truth"].astype(bool),
            "compared": {"every event, bit for bit": list(PER_EVENT),
                         "every detected event, bit for bit as float32": ["reconstructed pT", "reconstructed p-parallel"]}}


def prepare(clouds: Path, clouds_sha256: str, events: Path, events_sha256: str) -> tuple[dict, dict]:
    if sha256_of(events) != events_sha256:
        raise PrepError("the event file is not the pinned one")
    try:
        return summaries(clouds, clouds_sha256, events, events_sha256)
    except FileNotFoundError:
        raise NoD("the cloud file is not there") from None
    except OSError as e:  # no permission, O_NOATIME refused, a read error
        raise NoD(f"the cloud file can't be read: {type(e).__name__}: {e}") from None
    except NoD:
        raise
    except (PrepError, KeyError, ValueError, zipfile.BadZipFile) as e:  # the event file was the pinned one
        raise NoD(f"the cloud file is not what we expect: {e}") from None


def summaries(clouds: Path, clouds_sha256: str, events: Path, events_sha256: str) -> tuple[dict, dict]:
    before = stat_of(clouds)
    sha = sha256_of(clouds)
    if sha != clouds_sha256:
        raise NoD(f"the cloud file's sha256 is {sha}, not the recorded one")
    same = same_events(clouds, events)
    det, truth, n = same.pop("pass_reco"), same.pop("pass_truth"), same["events"]
    particles = per_block(clouds, "part_gen", 5, n, protons)
    missed = truth & ~det
    filled = float(np.mean(particles[missed, 1] > 0)) if missed.any() else 0.0
    if filled < MISSED_WITH_A_PARTICLE:
        raise NoD(f"only {filled:.4f} of the missed events have a stored true particle")
    out = {"clusters": per_block(clouds, "part_reco", 3, n, clusters), "n_protons": particles[:, 0]}
    rec = {**same, "same_events": True, "missed": int(missed.sum()), "missed_with_a_particle": filled,
           "detected_without_a_cluster": int(np.sum(out["clusters"][det, 1] == 0)), "events_with_a_proton": int(np.sum(out["n_protons"] > 0))}
    if rec["detected_without_a_cluster"] == rec["detected"] or rec["events_with_a_proton"] == 0:
        raise PrepError("no detected event has a cluster, or no event has a proton: the columns are not what we expect")
    if stat_of(clouds) != before:
        raise NoD("the cloud file's size, times or inode moved while it was read")
    return out, {**rec, "clouds": {"path": str(clouds), "sha256": sha, **before}, "events_sha256": events_sha256}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for name in ("clouds", "events", "out"):
        ap.add_argument(f"--{name}", type=Path, required=True)
    for name in ("clouds", "events"):
        ap.add_argument(f"--{name}-sha256", required=True)
    a = ap.parse_args(argv)
    if not (a.clouds.is_absolute() and a.events.is_absolute()):
        print("refusing: the inputs are named by their full paths", file=sys.stderr)
        return 2
    if a.out.exists():
        print(f"refusing: {a.out} exists", file=sys.stderr)
        return 2
    try:
        arrays, rec = prepare(a.clouds, a.clouds_sha256, a.events, a.events_sha256)
    except NoD as e:
        with open(a.out.with_name("NO-D"), "x") as fh:
            fh.write(f"{e}\n")
        print(json.dumps({"control": "same-events", "pass": False, "why": str(e)}))
        return 3
    except (PrepError, OSError, KeyError, zipfile.BadZipFile) as e:
        print(f"refusing: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    part = a.out.with_name(a.out.name + ".partial")
    with open(part, "xb") as fh:
        np.savez(fh, **arrays, record=json.dumps(rec))
    part.rename(a.out)
    print(json.dumps({"control": "same-events", "pass": True, "events": rec["events"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
