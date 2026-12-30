#!/usr/bin/env python3
"""The columns that the second round's first tests need, from the file with the particle clouds: rules b1b7b75b, sections 3 and 4, and NOTE-1.

    sr_columns.py --clouds FILE --clouds-sha256 SHA --events FILE --events-sha256 SHA --out columns.npz

For every DETECTED event the fifteen cluster summaries, in the order of the rules (``FIFTEEN``); the first two are ``lp_prep.clusters``', so
they are test D's. For every event four true quantities (``FOUR``), the number of true protons, and the summed kinetic energy of the true
neutrons in GeV. All from the at most twelve stored clusters and particles. The cluster file has MeV and mm; the four are in GeV.

BAD CLUSTERS (NOTE-1). An energy that is negative or not finite: the cluster counts as not there, and those behind it move up. A good energy
with an undefined position or z: the cluster is left out of the summaries 8 to 15 and stays in 1 to 7. If more than 1 in 1,000 detected
events have a bad cluster of either kind, the fifteen are not written, and what needs them doesn't run. Undefined is not finite or -9999.

CONTROLS. The events are the event file's (``lp_prep.same_events``). At least 98% of the missed events that pass the truth selection have a
stored particle; otherwise ``four_ok`` is false, and methods 3 and 1 + 3 don't run.

EXIT CODES. 0: written; ``record`` says in ``fifteen_ok`` and ``four_ok`` what may be used. 3: the cloud file is not the recorded one or has
other events; nothing is written. 2: anything else.
MEASURES: columns and counts. It prints counts and pass or fail. CANNOT AUTHORIZE: a run.
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE.parents[7] / "nd-unfolding/loop_tests") not in sys.path:
    sys.path.insert(0, str(HERE.parents[7] / "nd-unfolding/loop_tests"))
import lp_prep as P  # noqa: E402

RULES_SHA256 = "b1b7b75b68ed4ac46df8426feab917205c98a33cf5db9b24e4a4bdb6ee5a0f5e"
UNDEFINED = -9999.0
ONE_IN = 1000
MISSED_WITH_A_PARTICLE = 0.98
# MeV; Particle Data Group 2024, Phys. Rev. D 110, 030001: summary tables and the review of physical constants, looked up on 29 December 2026
MASS = {"proton": 938.27208816, "pion": 139.57039, "neutron": 939.56542052}
CODE = {"proton": 2212, "pion": 211, "neutron": 2112}
FIFTEEN = ("energy sum", "number", "highest energy", "second highest", "third highest", "highest over sum", "number with a tenth of the sum",
           "mean z", "spread of z", "smallest z", "largest minus smallest z", "mean position", "spread of position",
           "energy up to 200 mm behind the smallest z", "energy more than 1000 mm behind it")
FOUR = ("number of protons", "kinetic energy of protons", "number of charged pions", "kinetic energy of charged pions")
NEAR, FAR, SHARE = 200.0, 1000.0, 0.1


def cleaned(block: np.ndarray, count: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(energy, position, z, has a place) of a block of clusters, with bad energies gone and the rest moved up. Adds to ``count``."""
    e, x, z = (block[:, :, c].astype(np.float64) for c in range(3))
    undefined = ~np.isfinite(e)
    negative = ~undefined & (np.where(undefined, 0.0, e) < 0)
    bad = undefined | negative
    hit = bad.any(1)
    if hit.any():
        order = np.argsort(bad[hit], axis=1, kind="stable")
        e[hit] = np.take_along_axis(np.where(bad[hit], 0.0, e[hit]), order, axis=1)
        x[hit], z[hit] = np.take_along_axis(x[hit], order, axis=1), np.take_along_axis(z[hit], order, axis=1)
    if np.any(np.diff(e, axis=1) > 0):
        raise P.PrepError("the clusters are not in the order of falling energy: the columns are not what we expect")
    placed = np.isfinite(x) & np.isfinite(z) & (x != UNDEFINED) & (z != UNDEFINED)
    lost = (e > 0) & ~placed
    count["negative energy"] += int(negative.sum())
    count["undefined energy"] += int(undefined.sum())
    count["undefined place"] += int(lost.sum())
    count["events"].append(hit | lost.any(1))
    return e, np.where(placed, x, 0.0), np.where(placed, z, 0.0), placed & (e > 0)


def _mean_and_spread(e, v, total):
    mean = np.divide((e * v).sum(1), total, out=np.zeros(len(e)), where=total > 0)
    var = np.divide((e * (v - mean[:, None]) ** 2).sum(1), total, out=np.zeros(len(e)), where=total > 0)
    return mean, np.sqrt(var)


def fifteen(block: np.ndarray, count: dict) -> np.ndarray:
    e, x, z, on = cleaned(block, count)
    two = P.clusters(e[:, :, None])
    total = e.sum(1)
    ep, any_ = np.where(on, e, 0.0), on.any(1)
    placed = ep.sum(1)
    mz, sz = _mean_and_spread(ep, z, placed)
    mx, sx = _mean_and_spread(ep, x, placed)
    first = np.where(any_, np.where(on, z, np.inf).min(1), 0.0)
    last = np.where(any_, np.where(on, z, -np.inf).max(1), 0.0)
    behind = z - first[:, None]
    out = np.column_stack([
        two, e[:, :3], np.divide(e[:, 0], total, out=np.zeros(len(e)), where=total > 0), ((e > 0) & (e >= SHARE * total[:, None])).sum(1),
        mz, sz, first, last - first, mx, sx, np.where(behind <= NEAR, ep, 0.0).sum(1), np.where(behind > FAR, ep, 0.0).sum(1)]).astype(np.float32)
    if out.shape[1] != len(FIFTEEN) or not np.all(np.isfinite(out)):
        raise P.PrepError("a cluster summary is not finite")
    return out


def _kinetic(block, name):
    """The number of a kind's particles and their summed kinetic energy, GeV; each one's is at least 0."""
    on = (np.abs(block[:, :, 4]) == CODE[name]) & (block[:, :, 0] > 0)
    return on.sum(1), np.where(on, np.maximum(block[:, :, 0].astype(np.float64) - MASS[name], 0.0), 0.0).sum(1) / 1000.0


def particles(block: np.ndarray) -> np.ndarray:
    """FOUR, then the kinetic energy of the neutrons, then the numbers of protons (as test D counted them) and of all stored particles."""
    d = P.protons(block)
    if not np.all(np.isfinite(block[:, :, 0])) or np.any(block[:, :, 0] < 0):
        raise P.PrepError("a true particle's energy is negative or not finite")
    if np.any(np.diff(block[:, :, 0], axis=1) > 0):
        raise P.PrepError("the particles are not in the order of falling energy: the columns are not what we expect")
    (np_, tp), (npi, tpi), (_, tn) = (_kinetic(block, k) for k in ("proton", "pion", "neutron"))
    return np.column_stack([np_, tp, npi, tpi, tn, d]).astype(np.float32)


def unmoved(path: Path) -> dict:
    """Size, time of the last change and inode. Not the last access: the copy lies in the project space, where nobody has tried whether O_NOATIME keeps it, and nothing there is deleted by age."""
    return {k: v for k, v in P.stat_of(path).items() if k != "atime_ns"}


def prepare(clouds: Path, clouds_sha256: str, events: Path, events_sha256: str) -> tuple[dict, dict]:
    if P.sha256_of(events) != events_sha256:
        raise P.PrepError("the event file is not the pinned one")
    try:
        before, sha = unmoved(clouds), P.sha256_of(clouds)
        if sha != clouds_sha256:
            raise P.NoD(f"the cloud file's sha256 is {sha}, not the recorded one")
        same = P.same_events(clouds, events)
        det, truth, n = same.pop("pass_reco"), same.pop("pass_truth"), same["events"]
        gen = P.per_block(clouds, "part_gen", 5, n, particles)
        count, at, kept = {"negative energy": 0, "undefined energy": 0, "undefined place": 0, "events": []}, [0], []

        def summaries(block):
            mine = det[at[0]:at[0] + len(block)]
            at[0] += len(block)
            kept.append(fifteen(block[mine], count))
            return np.zeros(len(block), bool)
        P.per_block(clouds, "part_reco", 3, n, summaries)
        if unmoved(clouds) != before:
            raise P.NoD("the cloud file's size, time of change or inode moved while it was read")
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as e:  # the event file was the pinned one
        raise P.NoD(f"the cloud file can't be read: {type(e).__name__}: {e}") from None
    summary, missed, detected = np.concatenate(kept), truth & ~det, int(det.sum())
    with_one = int(np.concatenate(count.pop("events")).sum())
    filled = float(np.mean(gen[missed, 6] > 0)) if missed.any() else 0.0
    if not np.any(summary[:, 1] > 0) or not np.any(gen[:, 0] > 0) or not np.any(gen[:, 2] > 0) or not np.any(gen[:, 4] > 0):
        raise P.PrepError("no cluster, proton, charged pion or neutron at all: the columns are not what we expect")
    if not np.array_equal(gen[:, 0], gen[:, 5]):
        raise P.PrepError("the number of protons isn't test D's")
    ok = with_one * ONE_IN <= detected
    rec = {**same, "rules_sha256": RULES_SHA256, "same_events": True, "missed": int(missed.sum()), "missed_with_a_particle": filled,
           "four_ok": filled >= MISSED_WITH_A_PARTICLE, "fifteen_ok": ok, "bad_clusters": {**count, "detected events with one": with_one},
           "detected_without_a_cluster": int(np.sum(summary[:, 1] == 0)), "events_with_twelve_particles": int(np.sum(gen[:, 6] == P.STORED)),
           "z_outside_0_to_20000_mm": int(np.sum((summary[:, 9] < 0) | (summary[:, 9] + summary[:, 10] > 20000))),
           "clouds": {"path": str(clouds), "sha256": sha}, "events_sha256": events_sha256}
    out = {"four": gen[:, :4], "neutron_energy": gen[:, 4], "n_protons": gen[:, 5].astype(np.int8)}
    if ok:
        out["fifteen"] = summary
    return out, rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for name in ("clouds", "events", "out"):
        ap.add_argument(f"--{name}", type=Path, required=True)
    for name in ("clouds", "events"):
        ap.add_argument(f"--{name}-sha256", required=True)
    a = ap.parse_args(argv)
    if not (a.clouds.is_absolute() and a.events.is_absolute()) or a.out.exists():
        print("refusing: the inputs are named by their full paths, and the output is new", file=sys.stderr)
        return 2
    try:
        arrays, rec = prepare(a.clouds, a.clouds_sha256, a.events, a.events_sha256)
    except P.NoD as e:
        print(json.dumps({"control": "same-events", "pass": False, "why": str(e)}))
        return 3
    except (P.PrepError, OSError, KeyError, zipfile.BadZipFile) as e:
        print(f"refusing: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    part = a.out.with_name(a.out.name + ".partial")
    with open(part, "xb") as fh:
        np.savez(fh, **arrays, record=json.dumps(rec))
    part.rename(a.out)
    sha = P.sha256_of(a.out)
    a.out.with_name(a.out.name + ".sha256").write_text(f"{sha}  {a.out.name}\n")
    print(json.dumps({"control": "same-events", "pass": True, **{k: rec[k] for k in ("events", "detected", "fifteen_ok", "four_ok", "bad_clusters", "missed_with_a_particle",
                                                                                "detected_without_a_cluster", "events_with_twelve_particles", "z_outside_0_to_20000_mm")}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
