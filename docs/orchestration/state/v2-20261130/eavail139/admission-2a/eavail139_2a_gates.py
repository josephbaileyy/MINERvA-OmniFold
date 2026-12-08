#!/usr/bin/env python3
"""2a admission at 139.57 MeV: S1's products gate (G3) and matched-CV gate (G4) on U-A's fetched pilot products.

The director, 2026-12-08 (c): G2 is DEFERRED until 139.57 data_R and P5 references exist, so 2a's admission rests on
G4 plus the products gate until then. Both gates run LOCALLY on the U-A fetch (job 62732369, receipt
``binding-u1/receipts/fetch-ua-20261206``); no NERSC contact.

The gates are ``nd-unfolding/s1_controls.py``'s ``products`` and ``cv``, calling the same ``s1_assemble``
functions, with these 139.57 substitutions and nothing else:

* **Input pins.** ``check_meta`` pins the 135 inputs (``of_inputs_5d.npz`` 07fccc1a, ``bkg_dump.npz`` 2addac8f).
  Here every product must name A1 (binding 1 run2's ``of_inputs_5d_v2.npz``) and its OWN lane's U-A background
  re-dump. ``pins()`` swaps the two module constants for one call and restores them.
* **Backgrounds.** U-A re-dumped the background in each lane, and the dumps' shas differ because their meta records
  ``seconds``. The gate requires lanes 4, 6 and 7's ``bkg_reco``/``bkg_w``/``bkg_nd`` to be bitwise equal with equal
  dtypes, their metas to differ only in ``seconds``, and each meta's ``npz_sha256`` to be A1.
* **Weight files.** The 135 gate checked each universe's weight-file digests against sf1's manifest and the
  detector-dump receipt. Here the reference is the U-A lane config's verify steps (binding 1 run2's ``bank_v2`` and
  ``bank_detector_v2``), and each must equal the sha the lane MEASURED (``steps.json``, sha == expect).
* **Central.** At 135, G2 pinned central's sha (fb5cc679). Here central is 2c''s O5, pinned by the fetch manifest,
  and its meta must pass ``check_meta`` as a seed-42 data unfold of A1 with lane 4's background.

Every product is opened only after its sha matches the committed fetch manifest. Every record is sha-pinned.
Output is PASS/FAIL lines only, never a cross-section value (the H2 rule). Exit 0 when every check passes, else 1.

MEASURES: the two gates on the fetched products. CANNOT AUTHORIZE: 2b, or any claim.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[6]
_ND = REPO / "nd-unfolding"
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import s1_assemble as sa  # noqa: E402
import s1_controls as sc  # noqa: E402

E = "docs/orchestration/state/v2-20261130/eavail139"
UA = f"{E}/binding-u1/receipts/fetch-ua-20261206"
# Each record, with the sha256 it had when this gate was written (shasum -a 256 at origin/main 30798f2d).
RECORDS = {
    "manifest": (f"{UA}/npz.manifest.txt", "b4c08b1ee3ba83dcf1615ae49a162b8dbbab82fd2ab1ee85db2f383349ef9c94"),
    "b1": (f"{E}/binding1/receipts/fetch-run2-20261203/manifest.txt",
           "8bcfcd0aa68b0cd4cb1dc2c1aa5c549a0161ebf65fcc8159f62a0a51dbe194f8"),
    "config6": (f"{E}/binding-u1/config-ua-lane6.json", "d4870b891bdcb10fd0a44ab04410c63291db79afe89117fcc5a4103b391350f3"),
    "config7": (f"{E}/binding-u1/config-ua-lane7.json", "1f650381dac8a3899d619d2a4790118eb38db7f61615374f45fcd29587dd1ecf"),
    "steps6": (f"{UA}/out/lane6/out/steps.json", "2b1208b9efcf7f419feafdb4800d5da71d05cbf68189e22662d82b954eee796b"),
    "steps7": (f"{UA}/out/lane7/out/steps.json", "3f1171c5452174b5986aa79e3f37fd53eddfafac466d89dfca904967cd96eccd"),
}
A1_NAME = "fetch-run2-20261203/out/of_inputs_5d_v2.npz"   # its row in binding 1's manifest gives A1's sha
CV = "./out/lane6/out/s1_pilot_0/S1_CV.npz"
CENTRAL = "./out/lane4/out/o5/data_b-_j-.npz"
BKG = {lane: f"./out/lane{lane}/out/bkg/bkg_dump.npz" for lane in (4, 6, 7)}
# tasks-pilot.tsv lines 1-7 (the 135 pilot's universes), with the U-A lane and step that remade each
PILOT = (("Flux", "0", 6, 1), ("Flux", "99", 6, 2), ("2p2h", "0", 6, 3), ("MaCCQE", "1", 7, 4),
         ("FrAbs_pi", "0", 7, 5), ("MinosEfficiency", "0", 7, 6), ("GEANT_Neutron", "1", 7, 7))
BKG_ARRAYS = ("bkg_reco", "bkg_w", "bkg_nd")


class Refused(Exception):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def record(name: str) -> Path:
    rel, want = RECORDS[name]
    p = REPO / rel
    got = sha256(p)
    if got != want:
        raise Refused(f"record {rel}: sha256 {got} != {want}")
    return p


def fetch_manifest() -> dict[str, str]:
    """npz.manifest.txt rows ``sha256  bytes  ./path`` -> {./path: sha256}."""
    out = {}
    for line in record("manifest").read_text().splitlines()[1:]:
        t = line.split()
        if len(t) == 3 and len(t[0]) == 64:
            out[t[2]] = t[0]
    return out


def a1_sha() -> str:
    for line in record("b1").read_text().splitlines():
        t = line.split("\t")
        if len(t) == 3 and t[0] == A1_NAME:
            return t[2]
    raise Refused(f"{A1_NAME} is not in binding 1's manifest")


def product(fetch: Path, rel: str, man: dict[str, str]) -> Path:
    """The fetched file at ``rel``, only once its sha matches its fetch-manifest row."""
    want = man.get(rel)
    if want is None:
        raise Refused(f"{rel} is not in the fetch manifest")
    p = fetch / rel
    if not p.is_file() or p.is_symlink():
        raise Refused(f"{rel}: missing or not a regular file")
    got = sha256(p)
    if got != want:
        raise Refused(f"{rel}: sha256 {got} != the fetch manifest's {want}")
    return p


@contextlib.contextmanager
def pins(npz_sha: str, bkg_sha: str):
    """check_meta's two input pins, for one call."""
    saved = sa.INPUT_NPZ_SHA256, sa.BKG_SHA256
    sa.INPUT_NPZ_SHA256, sa.BKG_SHA256 = npz_sha, bkg_sha
    try:
        yield
    finally:
        sa.INPUT_NPZ_SHA256, sa.BKG_SHA256 = saved


def weight_maps(lane: int) -> tuple[dict[str, str], dict[str, str]]:
    """(bank_listed, detector_listed) for check_universe from lane's config verify steps; each sha must be the one
    the lane measured (steps.json: sha256 == expect)."""
    steps = [s for s in json.loads(record(f"config{lane}").read_text())["steps"] if s["kind"] == "verify"]
    measured = {s["path"]: (s.get("sha256"), s.get("expect"))
                for s in json.loads(record(f"steps{lane}").read_text()) if s.get("kind") == "verify"}
    bank, det = {}, {}
    for s in steps:
        if measured.get(s["path"]) != (s["sha256"], s["sha256"]):
            raise Refused(f"lane {lane} {s['name']}: config sha {s['sha256']} is not the measured {measured.get(s['path'])}")
        parent, _, name = s["path"].rpartition("/")
        if parent.endswith("/bank_v2") and name.endswith(".npy"):
            bank[s["path"]] = s["sha256"]
        elif parent.endswith("/bank_detector_v2"):
            det[name] = s["sha256"]
    return bank, det


def backgrounds(fetch: Path, man: dict[str, str], a1: str) -> bool:
    paths = {lane: product(fetch, rel, man) for lane, rel in BKG.items()}
    z = {lane: np.load(p, allow_pickle=False) for lane, p in paths.items()}
    metas = {lane: json.loads(str(z[lane]["meta"])) for lane in z}
    ok = True
    for lane, m in metas.items():
        ok &= sc.report(f"bkg_lane{lane}_made_from_A1", m.get("npz_sha256") == a1, f"npz_sha256 {m.get('npz_sha256')}")
    ref = min(z)
    strip = {lane: {k: v for k, v in m.items() if k != "seconds"} for lane, m in metas.items()}
    for lane in sorted(z):
        if lane == ref:
            continue
        same = all(z[lane][k].dtype == z[ref][k].dtype and np.array_equal(z[lane][k], z[ref][k]) for k in BKG_ARRAYS)
        ok &= sc.report(f"bkg_lane{lane}_arrays_equal_lane{ref}", same, "background arrays differ")
        ok &= sc.report(f"bkg_lane{lane}_meta_equal_lane{ref}_but_seconds", strip[lane] == strip[ref], "meta differs")
    return ok


def products_gate(fetch: Path, man: dict[str, str], a1: str) -> bool:
    """s1_controls.products on the seven pilot universes."""
    ok = True
    maps = {lane: weight_maps(lane) for lane in sorted({p[2] for p in PILOT})}
    for band, idx, lane, step in PILOT:
        rel = f"./out/lane{lane}/out/s1_pilot_{step}/S1_{band}_{idx}.npz"
        p = product(fetch, rel, man)
        bank, det = maps[lane]
        try:
            with pins(a1, man[BKG[lane]]):
                sa.check_universe(p, band, bank, det)
        except SystemExit as e:
            ok &= sc.report(p.name, False, str(e))
            continue
        good, why = sc.gate_finite(p)
        ok &= sc.report(p.name, good, why)
    return ok


def cv_gate(fetch: Path, man: dict[str, str], a1: str) -> bool:
    """s1_controls.cv: the CV control's meta, central's meta, and their xsec_flat bitwise."""
    cv, central = product(fetch, CV, man), product(fetch, CENTRAL, man)
    try:
        with pins(a1, man[BKG[6]]):
            sa.check_meta(cv, "s5p-universe/1")
    except SystemExit as e:
        return sc.report("cv_control_meta", False, str(e))
    try:
        with pins(a1, man[BKG[4]]):
            sa.check_meta(central, "s5p-numerics/1",
                          expect={"construction": "data", "bootstrap_seed": None, "jitter_seed": None})
    except SystemExit as e:
        return sc.report("central_meta", False, str(e))
    return sc.report("cv_control_equals_central_bitwise", np.array_equal(sa.xs(cv), sa.xs(central)),
                     "xsec_flat differs")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--fetch", type=Path, required=True, help="the directory holding the fetch's ./out tree")
    a = ap.parse_args(argv)
    try:
        man, a1 = fetch_manifest(), a1_sha()
        ok = backgrounds(a.fetch, man, a1)
        ok &= products_gate(a.fetch, man, a1)
        ok &= cv_gate(a.fetch, man, a1)
    except Refused as e:
        print(f"REFUSED {e}", flush=True)
        ok = False
    print(f"{'ALL PASS' if ok else 'STOP'} 2a-admission (G3 products, G4 cv; G2 deferred)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
