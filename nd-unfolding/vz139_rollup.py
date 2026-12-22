#!/usr/bin/env python3
"""The v2.1 V_Z member-to-band rollup at E_avail 139 (VZ139-PRICING [S2]; route R, DIR ruling 2026-12-20).

It turns v2's 139 ensemble members into the donor files ``z_build.py`` reads. The declaration is
``docs/orchestration/state/v2-20261130/eavail139/vz139-declaration-20261221/VZ139-DECLARATION.md`` ("D" below).
The band recipe is v2's own (``s1_assemble``, ``build_cresp``), kept on the full reported support instead of the
sixteen cells:

* support rows: ``central > 0`` (``z_statistics.support_mask``), in C order;
* universe bands: MAT ``CalcCovMx``, mean-centred, 1/N; ``Flux`` with the nu-e + IMD weights (C04);
  ``Rvp1pi`` is not a band (KI 92);
* laterals: mean-centred over the two endpoints; ``Muon_Energy_MINOS`` rescaled per pT bin first (X01);
* ``__Normalization_flat``: ``(0.014 x)(0.014 x)^T`` from the central;
* C_resp: one band per primary species (``Resp_<species>``), the half-span outer product. Cross-talk is written to
  ``beside.npz`` and never enters the support file, where ``z_build`` would sum it;
* stat: ddof-1 covariance of the 50 set-A replicas; ml: the estimator-seed main effect (D section 4).

``z_build`` derives its residual set from the support inventory and also requires the five lateral NAMES there, so the
lateral blocks are written to both the support and the active file. It reads their numbers from the active file only.

A run on real members refuses unless a gate record names this declaration's sha256 and an ACCEPT by tier3-design.

MEASURES: the donor blocks on the declared members. CANNOT AUTHORIZE: a V_Z, its adoption, any claim.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import zipfile
from pathlib import Path
from typing import Iterator

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import build_cresp as bc  # noqa: E402
import p4_lib as p4  # noqa: E402
import s1_assemble as sa  # noqa: E402
import z_contract as contract  # noqa: E402
import z_receipt as receipt  # noqa: E402
import z_statistics as statistics  # noqa: E402

SUPPORT_PREFIX = "hCov_universe5d_"          # z_build.SUPPORT_PREFIX (asserted equal by test)
NORM_BAND = "__Normalization_flat"
RESP_BANDS = tuple(f"Resp_{s}" for s in bc.PRIMARY)
STAT_KEY, ML_KEY = "hCov_stat5d_v2139_reported", "hCov_seed5d_v2139_reported"
#: D section 3: the v2.1 residual set. The 135 contract's 27, without Rvp1pi (KI 92), with the four response bands.
RESIDUAL_V21 = tuple(sorted((set(contract.RESIDUAL_BANDS) - {sa.DROPPED}) | set(RESP_BANDS)))
ROLES = ("central", "universes", "laterals", "stat", "seeds", "cresp")
COLUMNS = ("role", "member", "path", "sha256", "input_npz_sha256", "bkg_dump_sha256")
READER = "tier3-design"
#: of_inputs_5d_v2.npz (A1), inputs-139-20261211/inputs-139.json: what makes a run "real", whatever the caller says
REAL_INPUTS_SHA256 = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"


def expected_members() -> dict[str, set[str]]:
    """Every member the declaration names, by role. Seed 42's replicas are set A's b1-b20 (s1_assemble), so the
    ``seeds`` role lists the other four seeds only."""
    return {
        "central": {"central"},
        "universes": {f"{b}_{i}" for b, n in sa.EXPECT.items() for i in range(n)},
        "laterals": {f"{b}_{i}" for b in sa.LATERAL_BANDS for i in (0, 1)},
        "stat": {f"b{b}" for b in sa.STAT_REPLICAS},
        "seeds": {f"s{s}_b{b}" for s in sa.SEEDS if s != 42 for b in sa.SEED_REPLICAS},
        "cresp": {"zero"} | {f"{s}_{e}" for s in bc.PRIMARY + bc.VARIANT for e in ("m1", "p1")},
    }


def load_roster(path: Path) -> dict[str, dict[str, dict[str, str]]]:
    """The frozen member table -> {role: {member: row}}; the member sets must equal the declared ones exactly."""
    with path.open(newline="") as fh:
        rd = csv.DictReader(fh, delimiter="\t")
        if tuple(rd.fieldnames or ()) != COLUMNS:
            raise SystemExit(f"roster columns {rd.fieldnames} != {list(COLUMNS)}")
        rows = list(rd)
    out: dict[str, dict[str, dict[str, str]]] = {r: {} for r in ROLES}
    seen: dict[str, str] = {}
    for r in rows:
        role, name = r["role"], f"{r['role']}/{r['member']}"
        if role not in out:
            raise SystemExit(f"roster: unknown role {role!r}")
        if r["member"] in out[role]:
            raise SystemExit(f"roster: {name} is listed twice")
        for k in COLUMNS[3:]:
            v = r[k] or ""
            if len(v) != 64 or set(v) - set("0123456789abcdef"):
                raise SystemExit(f"roster: {name} has no 64-hex {k}")
        if r["sha256"] in seen:                 # one product standing in for two members
            raise SystemExit(f"roster: {name} and {seen[r['sha256']]} are the same bytes")
        seen[r["sha256"]] = name
        out[role][r["member"]] = r
    for role, want in expected_members().items():
        got = set(out[role])
        if got != want:
            raise SystemExit(f"roster: {role} differs from the declared set: missing {sorted(want - got)[:6]}, "
                             f"extra {sorted(got - want)[:6]}")
    return out


class Members:
    """Read members through the roster: digest, estimator, inputs and identity are checked on every read."""

    def __init__(self, roster: dict[str, dict[str, dict[str, str]]]) -> None:
        self.roster, self.rows, self.size = roster, np.array([], int), 0

    def read(self, role: str, member: str, schema: str = "s5p-numerics/1", seed: int = 42, **expect) -> np.ndarray:
        """The member's full-grid xsec_flat, finite."""
        r = self.roster[role][member]
        p, what = Path(r["path"]), f"{role}/{member}"
        sa.require_sha(p, r["sha256"], what)
        m = sa.check_meta(p, schema, seed=seed, inputs=False,
                          expect={"input_npz_sha256": r["input_npz_sha256"], "bkg_dump_sha256": r["bkg_dump_sha256"],
                                  **expect})
        if role == "universes" and member.startswith(sa.FLUX + "_") and not (
                m.get("flux_universe_file") and "flux_ratio_mean" in (m.get("universe_info") or {})):
            raise SystemExit(f"{what}: a Flux universe without its own flux")
        x = sa.xs(p)
        if x.ndim != 1 or (self.size and x.size != self.size) or not np.all(np.isfinite(x)):
            raise SystemExit(f"{what}: xsec_flat shape {x.shape} or non-finite entries")
        return x

    def on_support(self, *a, **k) -> np.ndarray:
        return self.read(*a, **k)[self.rows]


def ddof1(X: np.ndarray) -> np.ndarray:
    """Sample covariance over members (rows), divisor N-1."""
    Z = X - X.mean(axis=0)
    return (Z.T @ Z) / (X.shape[0] - 1)


def universe_blocks(m: Members, w: np.ndarray) -> Iterator[tuple[str, np.ndarray]]:
    for b, n in sorted(sa.EXPECT.items()):
        X = np.array([m.on_support("universes", f"{b}_{i}", schema="s5p-universe/1", universe=f"{b}:{i}")
                      for i in range(n)])
        yield b, sa.mat_cov(X, w if b == sa.FLUX else None)


def lateral_blocks(m: Members, scale: np.ndarray, pti: np.ndarray) -> Iterator[tuple[str, np.ndarray]]:
    for b in sa.LATERAL_BANDS:
        X = []
        for i in (0, 1):
            x = m.read("laterals", f"{b}_{i}", bootstrap_seed=None, jitter_seed=None)
            X.append((x * scale[i][pti] if b == sa.MINOS else x)[m.rows])
        yield b, sa.mat_cov(np.array(X))


def response_blocks(m: Members) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """({Resp_<primary>: C}, cross-talk C)."""
    def block(s: str) -> np.ndarray:
        lo, hi = (m.on_support("cresp", f"{s}_{e}", bootstrap_seed=None, jitter_seed=None) for e in ("m1", "p1"))
        d = (hi - lo) / 2.0
        return np.outer(d, d)
    m.on_support("cresp", "zero", bootstrap_seed=None, jitter_seed=None)      # admitted, but in no block
    return {f"Resp_{s}": block(s) for s in bc.PRIMARY}, block(bc.VARIANT[0])


def replica(m: Members, b: int, seed: int = 42) -> np.ndarray:
    role, name = ("stat", f"b{b}") if seed == 42 else ("seeds", f"s{seed}_b{b}")
    return m.on_support(role, name, seed=seed, bootstrap_seed=b, jitter_seed=100 + b, coords="float64")


def stat_block(m: Members) -> np.ndarray:
    return ddof1(np.array([replica(m, b) for b in sa.STAT_REPLICAS]))


def seed_block(m: Members) -> np.ndarray:
    return ddof1(np.array([np.mean([replica(m, b, s) for b in sa.SEED_REPLICAS], axis=0) for s in sa.SEEDS]))


class NpzStream:
    """An uncompressed npz written one array at a time (a band is about 0.9 GB on the real support)."""

    def __init__(self, path: Path) -> None:
        self.path, self.digests = path, {}
        self.z = zipfile.ZipFile(path, "x", zipfile.ZIP_STORED, allowZip64=True)

    def add(self, key: str, a: np.ndarray) -> None:
        if key in self.digests:
            raise SystemExit(f"{self.path.name}: {key} written twice")
        a = np.ascontiguousarray(a, float)
        if not np.all(np.isfinite(a)):
            raise SystemExit(f"{self.path.name}: {key} has non-finite entries")
        if a.ndim == 2:                          # BLAS leaves a last-bit asymmetry in the weighted product
            if np.abs(a - a.T).max() > 1e-12 * np.abs(a).max():
                raise SystemExit(f"{self.path.name}: {key} is not symmetric")
            a = 0.5 * (a + a.T)
        with self.z.open(f"{key}.npy", "w", force_zip64=True) as fh:
            np.lib.format.write_array(fh, a, allow_pickle=False)
        self.digests[key] = receipt.sha256_array(a)

    def __enter__(self) -> NpzStream:
        return self

    def __exit__(self, *exc) -> None:
        self.z.close()


def check_gate(record: Path | None, declaration: Path) -> dict:
    """D section 7: real members need tier3-design's ACCEPT of exactly this declaration."""
    if record is None:
        raise SystemExit("real members need --gate-record (tier3-design's second read of the declaration)")
    g, want = json.loads(record.read_text()), sa.sha256(declaration)
    if (g.get("reader"), g.get("verdict"), g.get("declaration_sha256")) != (READER, "ACCEPT", want):
        raise SystemExit(f"gate record {record.name} is not {READER}'s ACCEPT of declaration {want}")
    return {"path": str(record), "sha256": sa.sha256(record), "declaration_sha256": want}


def rollup(roster_path: Path, inputs_npz: Path, inputs_sha: str, x01: Path, constraint: Path, out: Path,
           gate: dict | None) -> dict:
    """Build the five donor files, beside.npz and rollup.json in a NEW directory ``out``."""
    roster = load_roster(roster_path)
    real = inputs_sha == REAL_INPUTS_SHA256 or any(
        r["input_npz_sha256"] == REAL_INPUTS_SHA256 for rows in roster.values() for r in rows.values())
    if real != (gate is not None):
        raise SystemExit("the 139 inputs are bound, so this is a real run and needs the gate record" if real else
                         f"a gated run must bind the 139 inputs {REAL_INPUTS_SHA256}")
    m = Members(roster)
    sa.require_sha(inputs_npz, inputs_sha, "139 inputs")
    flux = np.asarray(np.load(inputs_npz, allow_pickle=False)["flux"], float)
    scale, pti, w = sa.x01_scale(x01, flux), sa.pt_index(), sa.flux_weights(constraint)
    central = m.read("central", "central", bootstrap_seed=None, jitter_seed=None)
    if central.size != pti.size:
        raise SystemExit(f"central has {central.size} fine bins, the grid {pti.size}")
    mask = statistics.support_mask(central)
    m.size, m.rows = central.size, np.flatnonzero(mask).astype(np.int64)
    if not m.rows.size:
        raise SystemExit("central: empty support")
    out.mkdir(parents=True, exist_ok=False)
    files: dict[str, dict[str, str]] = {}

    with NpzStream(out / "central.npz") as z:
        z.add("hXSecND_flat", central)
    files["central"] = z.digests
    with NpzStream(out / "support.npz") as sup, NpzStream(out / "active.npz") as act:
        for b, C in universe_blocks(m, w):
            sup.add(SUPPORT_PREFIX + b, C)
        total = np.zeros((m.rows.size, m.rows.size))
        for b, C in lateral_blocks(m, scale, pti):
            sup.add(SUPPORT_PREFIX + b, C)
            act.add(p4.candidate_band_key(b), C)
            total += C
        act.add(p4.CANDIDATE_ACTIVE_TOTAL_KEY, total)
        v = sa.NORM_FRACTION * central[m.rows]
        sup.add(SUPPORT_PREFIX + NORM_BAND, np.outer(v, v))
        resp, xtalk = response_blocks(m)
        for b, C in resp.items():
            sup.add(SUPPORT_PREFIX + b, C)
    files["support"], files["active"] = sup.digests, act.digests
    inventory = {k[len(SUPPORT_PREFIX):] for k in sup.digests}
    if inventory != set(contract.VERT_BANDS) | set(RESIDUAL_V21) | set(contract.LATERAL_BANDS):
        raise SystemExit(f"support inventory is not the declared v2.1 partition: {sorted(inventory)}")
    for name, key, C in (("stat", STAT_KEY, stat_block(m)), ("ml", ML_KEY, seed_block(m)),
                         ("beside", "hCov_resp_xtalk_NOT_SUMMED", xtalk)):
        with NpzStream(out / f"{name}.npz") as z:
            z.add(key, C)
        files[name] = z.digests

    rec = {"schema": "vz139-rollup/1", "input_kind": "real" if gate else "synthetic", "gate": gate,
           "n_rows": int(m.rows.size), "mask_sha256": receipt.sha256_array(mask),
           "row_order_sha256": receipt.sha256_array(m.rows), "stat_key": STAT_KEY, "ml_key": ML_KEY,
           "bands": {"vert": list(contract.VERT_BANDS), "residual": list(RESIDUAL_V21),
                     "lateral": list(contract.LATERAL_BANDS)},
           "flux_weights": {"sum": float(w.sum()), "n_eff": float(w.sum() ** 2 / (w ** 2).sum())},
           "not_included": [sa.DROPPED, "C_model,5D", "C_PL,5D", "cross-talk (beside.npz)", "throw and null roles"],
           "members": {r: len(v) for r, v in m.roster.items()},
           "inputs_sha256": {"roster": sa.sha256(roster_path), "inputs_npz": inputs_sha, "x01": sa.sha256(x01),
                             "constraint": sa.sha256(constraint)},
           "code_sha256": {Path(f).name: sa.sha256(Path(f)) for f in (__file__, sa.__file__, bc.__file__)},
           "files": {n: {"sha256": sa.sha256(out / f"{n}.npz"), "arrays": d} for n, d in files.items()}}
    (out / "rollup.json").write_text(json.dumps(rec, indent=1) + "\n")
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--input-kind", choices=("synthetic", "real"), required=True)
    ap.add_argument("--roster", type=Path, required=True, help="TSV: " + " ".join(COLUMNS))
    ap.add_argument("--inputs-npz", type=Path, required=True, help="the 139 of_inputs npz (its flux key only)")
    ap.add_argument("--inputs-sha256", required=True)
    ap.add_argument("--x01", type=Path, required=True)
    ap.add_argument("--flux-constraint", type=Path, required=True)
    ap.add_argument("--declaration", type=Path, required=True)
    ap.add_argument("--gate-record", type=Path)
    ap.add_argument("--out", type=Path, required=True, help="a directory that does not exist")
    a = ap.parse_args(argv)
    gate = check_gate(a.gate_record, a.declaration) if a.input_kind == "real" else None
    rec = rollup(a.roster, a.inputs_npz, a.inputs_sha256, a.x01, a.flux_constraint, a.out, gate)
    print(json.dumps({"wrote": str(a.out), "n_rows": rec["n_rows"], "input_kind": rec["input_kind"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
