#!/usr/bin/env python3
"""One block of LL5D-139 again, with the missed events' own weights: ``ens_ll5d_139.py run`` unchanged, and one step put in where the producer loads a
variation's weights.

    own139.py --own F --expect-own-sha256 H --map F run <ens_ll5d_139.py's own arguments>

In version 2's bank an event that the reconstruction missed carries its central weight in every weight-only variation (COMPLETENESS-1222). Here it takes the
variation's own, from the list of all true events:  wt[missed] = tdw[truth_row[missed]].  This is ens-build's swap (few_vars/fv_batch.py), made in this
process's memory, because LL5D's weights are pinned by their path. ``--own`` (own139.json, mk_own139.py) names the map with its sha256 and, for each of the
175 variations, what must come out:
  own       the sha256 of the corrected file, as ens-build's runs recorded it. The corrected weights, written as that file would be, must have it BEFORE the
            unfolding starts
  same      the same, but every missed event's own weight is the central one: the corrected file is the original
  detector  nothing is put in: these variations leave the truth weights at the central ones
Beside the run's done marker comes RUN-....own139.json, which class_own139.py asks for. The product's own header doesn't show the swap.

CANNOT AUTHORIZE: a job, a grade, a coverage statement. It prints no weight and no result.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import sys
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import bind139  # noqa: E402
import ens_ll5d_139 as e139  # noqa: E402
import ensemble_common as ec  # noqa: E402

SCHEMA, SCHEMA_RUN = "ll5d139-own/1", "ll5d139-own-run/1"
KINDS = {"own": 159, "same": 8, "detector": 8}
OPTS = ("--own", "--expect-own-sha256", "--map")
USAGE = "own139.py --own F --expect-own-sha256 H --map F run <the arguments of ens_ll5d_139.py run>"


def need(ok, why: str) -> None:
    if not ok:
        raise bind139.Refusal(why)


def read_list(raw: bytes, want: str) -> dict:
    need(hashlib.sha256(raw).hexdigest() == want, "the list of the corrected weights is not at its sha256")
    d = json.loads(raw)
    u = d.get("universes") or {}
    count = {k: sum(x.get("kind") == k for x in u.values()) for k in KINDS}
    need(d.get("schema") == SCHEMA and count == KINDS and len(u) == sum(KINDS.values()), f"the list has {count}, not {KINDS}")
    for tag, x in u.items():
        need((x["own_wt_sha256"] is None) == (x["kind"] == "detector") and (x["kind"] != "same" or x["own_wt_sha256"] == x["wt_sha256"])
             and (x["kind"] != "own" or x["own_wt_sha256"] != x["wt_sha256"]), f"the list's {tag} contradicts itself")
    return d


def bytes_of(path: Path) -> bytes:
    """A file's bytes, read without moving its access time (it fails instead of reading normally)."""
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOATIME), "rb") as fh:
        return fh.read()


def read_map(path: Path, want: str) -> tuple[int, np.ndarray, np.ndarray]:
    """(number of simulated events, the missed ones' rows, their rows in the list of all true events)."""
    raw = bytes_of(path)
    need(hashlib.sha256(raw).hexdigest() == want, "the map of the missed events is not at its sha256")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        need(set(z.files) == {"truth_row", "missed"}, "the map has other arrays")
        missed, row = z["missed"], z["truth_row"]
    need(missed.dtype == bool and missed.ndim == 1 and missed.shape == row.shape and missed.any(), "the map's arrays have another shape")
    at = np.flatnonzero(missed)
    need(row[at].min() >= 0, "a missed event has no row in the list of true events")
    return missed.size, at, row[at]


def dtype_of(path: Path) -> np.dtype:
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOATIME), "rb") as fh:
        np.lib.format.read_magic(fh)
        return np.lib.format.read_array_header_1_0(fh)[2]


def npy_sha256(a: np.ndarray) -> str:
    """The sha256 of the file that np.save writes for this array."""
    b = io.BytesIO()
    np.save(b, a)
    return hashlib.sha256(b.getbuffer()).hexdigest()


def corrected(wt: np.ndarray, tdw: np.ndarray, the_map: tuple) -> np.ndarray:
    """ens-build's swap, on a copy."""
    n, at, row = the_map
    need(wt.shape == (n,) and tdw.ndim == 1 and row.max() < tdw.size, f"weights of {wt.shape} and {tdw.shape} don't fit the map's {n} events")
    out = wt.copy()
    out[at] = tdw[row]
    return out


def swapped_loader(real, listed: dict, the_map: tuple, item: str, seen: list, where):
    """``ll5d.verified_weights`` for this run's one variation, with the corrected truth weights in both of its forms. ``where(a, tag)``: its folder."""
    def load(world, a, tag):
        need(tag == item and not seen, f"the run loads the weights of {tag} after {[s['universe'] for s in seen]}; it is the run of {item} alone")
        keep, zero = real(world, a, tag)                              # every file at its pinned sha256
        x = listed[tag]
        rec = {"universe": tag, "kind": x["kind"], "wt_sha256": x["wt_sha256"], "own_wt_sha256": x["own_wt_sha256"], "changed_events": 0}
        path = where(a, tag) / f"{tag}_wt.npy"
        need(world["pins"]["files"][str(path)]["sha256"] == x["wt_sha256"], f"{tag}: the list was made for another weight file")
        if x["kind"] != "detector":
            new = corrected(keep["wt"], keep["tdw"], the_map)
            need(npy_sha256(new.astype(dtype_of(path))) == x["own_wt_sha256"], f"{tag}: the corrected weights are not the ones that ens-build's runs used")
            rec["changed_events"] = int(np.count_nonzero((new != keep["wt"]) & ~(np.isnan(new) & np.isnan(keep["wt"]))))
            need((rec["changed_events"] == 0) == (x["kind"] == "same"), f"{tag}: {rec['changed_events']} events changed, and the list says {x['kind']}")
            keep["wt"], zero["wt"] = new, np.nan_to_num(new.copy(), nan=0.0, posinf=0.0, neginf=0.0)      # as verified_weights makes them
        seen.append(rec)
        return keep, zero
    return load


def split(argv: list[str]) -> tuple[dict, list[str]]:
    need("run" in argv, f"usage: {USAGE}")
    k = argv.index("run")
    head = argv[:k]
    need(len(head) == 2 * len(OPTS) and sorted(head[::2]) == sorted(OPTS), f"usage: {USAGE}")
    return dict(zip(head[::2], head[1::2])), argv[k + 1:]


def main(argv=None) -> int:
    argv, seen, real = list(sys.argv[1:] if argv is None else argv), [], e139.load
    try:
        o, rest = split(argv)
        own = read_list(Path(o["--own"]).read_bytes(), o["--expect-own-sha256"])
        w = e139.eb.parse_writer_argv(e139.split_args(rest)[1])
        need(w.role == "block" and len(w.item_list) == 1 and w.item_list[0] in own["universes"], "this program repeats one block at a time")
        item = w.item_list[0]
        the_map = read_map(Path(o["--map"]), own["map"]["sha256"])

        def load(producer):
            mods, rec = real(producer)
            ll5d = sys.modules["ll5d"]
            ll5d.verified_weights = swapped_loader(ll5d.verified_weights, own["universes"], the_map, item, seen,
                                                   lambda a, tag: ll5d.mc.universe_dir(tag, a.bank, a.detector_dir))
            return mods, rec
    except (*e139.STOPS, ValueError) as exc:
        print(json.dumps({"own139": "STOP", "refused": f"{type(exc).__name__}: {exc}"[:1500]}), flush=True)
        return e139.RC_STOP
    e139.load = load
    try:
        rc = e139.run_main(rest)
    finally:
        e139.load = real
    if rc == 0 and len(seen) != 1:
        print(json.dumps({"own139": "STOP", "refused": f"the run loaded {len(seen)} variations' weights, not one"}), flush=True)
        return e139.RC_STOP
    for done in sorted(Path(w.out).glob(f"RUN-*-{os.getpid()}.done")) if rc == 0 else ():
        ec.write_json_atomic(done.with_name(done.name[:-len(".done")] + ".own139.json"), {
            "schema": SCHEMA_RUN, "done": done.name, "done_sha256": ec.sha256_file(done), "list_sha256": o["--expect-own-sha256"],
            "map_sha256": own["map"]["sha256"], **seen[0], "own139_sha256": ec.sha256_file(Path(__file__).resolve())})
    if seen:
        print(json.dumps({"own139": "PASS" if rc == 0 else "FAIL", **{k: seen[0][k] for k in ("universe", "kind", "changed_events")}}), flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
