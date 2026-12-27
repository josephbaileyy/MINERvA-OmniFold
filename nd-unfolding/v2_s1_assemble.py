#!/usr/bin/env python3
"""v2 assembly: configuration (e)'s statistical and systematic covariance from the version-2 ensemble, on a binning that is
a parameter (specification: ``docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/
v2-assembly-20261222/FORMAT.md``; the recipe is S1-DECLARATION.md section 2, unchanged).

What differs from ``s1_assemble.py`` (version 1):

* every member is read from its class manifest and its union-grid side file (``v2_union_cells.read_member``), not from a
  directory of binned products;
* N, the seeds, every digest and the binning come from ONE pinned inputs file; this file holds none of them;
* the statistical replicas are exactly the released roster's (b = 1..N), and C_seed is refused unless the stat class holds
  every one of its first replicas.

The block formulas are ``s1_assemble``'s own functions (``mat_cov``, ``seed_block``, ``model_abs``), so version 1's reviewed
arithmetic is what runs. Each block's lower triangle is then mirrored, so the blocks and their sums equal their transposes
bit for bit: ``mat_cov`` is a general matrix product, whose rounding need not be symmetric.

With a block ``own_weights`` in the class ``universe``, the 167 weight-only variations are the runs with the missed events' own weights, and f and every
block without them must equal version 2's bit for bit (``v2_own_weights.py``). Without it nothing changes.

    python3 v2_s1_assemble.py --inputs INPUTS.json --expect-inputs-sha256 SHA --out OUT.npz

Exit 0 when the outputs are written. Any refusal exits 1 with its reason and writes nothing.

MEASURES: the assembled blocks on the pinned inputs. CANNOT AUTHORIZE: coverage, adoption, a release or any claim.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import s1_assemble as sa  # noqa: E402
import v2_own_weights as ow  # noqa: E402
import v2_union_cells as uc  # noqa: E402
from v2_union_cells import exact_keys, is_sha256, pinned_bytes, refuse, strict_json  # noqa: E402

SCHEMA_INPUTS = "v2-s1-inputs/1"
INPUT_KEYS = ("schema", "definition", "mode", "binning", "h2_definition", "n_stat", "seeds", "seed_tag", "universe_tag",
              "input_npz_sha256", "bkg_dump_sha256", "normalization_fraction", "flux_constraint", "x01", "input_manifests",
              "weight_dirs", "cmodel", "classes")
CLASSES = ("central", "stat", "seed", "universe", "lateral")
MANIFEST_HEADER = "# ensemble-class-manifest/2"
MANIFEST_COLUMNS = ("member", "reference_sha256", "done", "done_sha256", "product", "product_sha256", "side", "side_sha256",
                    "column", "column_sha256", "attempt", "rejected_attempts", "rerun_sha256")
ROSTER_HEADER = "# ensemble-roster/1"
ROSTER_COLUMNS = ("definition", "class", "writer", "stem", "task_argv_sha256")
CENTRAL = "data_b-_j-"
SENTINEL_ROWS = 2801
STATUS = "PRELIMINARY"
PSD_TOL = 1e-12


# ------------------------------------------------------------------------------------------------- the inputs file

def positive_int(v, low: int) -> bool:
    return type(v) is int and v >= low


def check_inputs(d: dict) -> dict:
    """FORMAT.md section 1: the exact keys and the form of each value."""
    exact_keys(d, INPUT_KEYS, "the inputs file")
    if d["schema"] != SCHEMA_INPUTS or d["definition"] not in ("135", "139") or d["mode"] not in ("assembly", "plumbing"):
        refuse(f"inputs: schema {d['schema']!r}, definition {d['definition']!r}, mode {d['mode']!r}")
    exact_keys(d["seeds"], ("stat_seed", "others", "replicas"), "inputs: seeds")
    s = d["seeds"]
    if not positive_int(d["n_stat"], 2) or not positive_int(s["stat_seed"], 0) or not positive_int(s["replicas"], 1) \
            or not isinstance(s["others"], list) or not s["others"] or not all(positive_int(v, 0) for v in s["others"]):
        refuse("inputs: n_stat or seeds is not a positive integer")
    if len({s["stat_seed"], *s["others"]}) != 1 + len(s["others"]):
        refuse("inputs: a seed is named twice")
    if d["mode"] == "assembly" and s["replicas"] > d["n_stat"]:
        refuse(f"inputs: C_seed needs replicas 1..{s['replicas']} of the stat class, which has {d['n_stat']}")
    for k in ("seed_tag", "universe_tag"):
        if not isinstance(d[k], str) or not re.fullmatch(r"[A-Za-z0-9]+", d[k]):
            refuse(f"inputs: {k} {d[k]!r}")
    for k in ("input_npz_sha256", "bkg_dump_sha256"):
        if not is_sha256(d[k]):
            refuse(f"inputs: {k} is not a sha256")
    q = d["normalization_fraction"]
    if type(q) is not float or not 0 < q < 1:
        refuse(f"inputs: normalization_fraction {q!r}")
    exact_keys(d["h2_definition"], ("path", "sha256", "fine_map_sha256"), "inputs: h2_definition")
    for k in ("binning", "flux_constraint", "x01"):
        exact_keys(d[k], ("path", "sha256"), f"inputs: {k}")
    if d["cmodel"] is None:
        if d["mode"] == "assembly":
            refuse("inputs: an assembly needs C_model on its binning; cmodel is null")
    else:
        exact_keys(d["cmodel"], ("path", "sha256", "key", "abs_key"), "inputs: cmodel")
    exact_keys(d["weight_dirs"], ("bank", "detector"), "inputs: weight_dirs")
    if not isinstance(d["input_manifests"], list):
        refuse("inputs: input_manifests is not a list")
    if d["mode"] == "assembly":
        exact_keys(d["classes"], CLASSES, "inputs: classes")
    elif not isinstance(d["classes"], dict) or not d["classes"] or not set(d["classes"]) <= set(CLASSES):
        refuse(f"inputs: classes are not among {list(CLASSES)}")
    for name, c in d["classes"].items():
        own = name == "universe" and "own_weights" in c
        exact_keys(c, ("rosters", "manifests", *(["own_weights"] if own else [])), f"inputs: class {name}")
        if own:
            ow.check_spec(c["own_weights"])
        if not isinstance(c["manifests"], list) or not c["manifests"] or not isinstance(c["rosters"], list) \
                or bool(c["rosters"]) == (name == "central"):
            refuse(f"inputs: class {name} needs a manifest, and a roster unless it is the central")
        for m in c["manifests"]:
            exact_keys(m, ("path", "sha256", "root", "report"), f"inputs: class {name}: a manifest")
            if m["report"] is None and d["mode"] == "assembly":
                refuse(f"inputs: class {name}: a manifest without its class verifier report")
    return d


def tsv(raw: bytes, header: str, columns: tuple, what: str) -> list[dict]:
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        refuse(f"{what} is not ASCII")
    lines = text.split("\n")
    if "\r" in text or lines[-1] != "" or len(lines) < 4 or lines[0] != header or tuple(lines[1].split("\t")) != columns:
        refuse(f"{what} is not an LF-terminated {header[2:]} table with rows")
    rows = []
    for n, line in enumerate(lines[2:-1], start=3):
        cells = line.split("\t")
        if len(cells) != len(columns) or not all(cells):
            refuse(f"{what}: line {n} is malformed")
        rows.append(dict(zip(columns, cells)))
    return rows


def below(root: Path, rel: str, what: str) -> Path:
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts or not p.parts:
        refuse(f"{what}: {rel!r} is not a plain relative path")
    return root / p


def load_class(name: str, c: dict, base: Path, definition: str) -> tuple[dict, set | None]:
    """One class's manifest rows by member, over its batches, and its rosters' stems (None for the central)."""
    members: dict[str, dict] = {}
    for m in c["manifests"]:
        rows = tsv(pinned_bytes(m, base, f"class {name}: manifest"), MANIFEST_HEADER, MANIFEST_COLUMNS,
                   f"class {name}: manifest {m['path']}")
        if m["report"] is not None:
            r = strict_json(pinned_bytes(m["report"], base, f"class {name}: report"), f"class {name}: report")
            ok = isinstance(r, dict) and r.get("schema") == "ensemble-class-verify/1" and all(
                isinstance(r.get(k), dict) and r[k].get("pass") is True for k in ("C-COMPLETE", "C-REPEAT"))
            if not ok or (r.get("manifest") or {}).get("sha256") != m["sha256"]:
                refuse(f"class {name}: the class verifier did not pass this manifest: {m['report']['path']}")
        root = Path(m["root"])
        root = root if root.is_absolute() else base / root
        for row in rows:
            stem = row["member"].removesuffix(".npz")          # the manifest names the product file, the rosters its stem
            if stem == row["member"] or Path(row["product"]).name != row["member"]:
                refuse(f"class {name}: member {row['member']} is not the file name of its product {row['product']}")
            if stem in members:
                refuse(f"class {name}: {stem} is named twice")
            for k in ("product_sha256", "side_sha256"):
                if not is_sha256(row[k]):
                    refuse(f"class {name}: {row['member']}: {k} is not a sha256")
            members[stem] = {
                "product": below(root, row["product"], row["member"]), "product_sha256": row["product_sha256"],
                "side": below(root, row["side"], row["member"]), "side_sha256": row["side_sha256"]}
    if name == "universe" and "own_weights" in c:
        members = ow.replace(c["own_weights"], base, members)
    if name == "central":
        return members, None
    stems: set[str] = set()
    for pin in c["rosters"]:
        for row in tsv(pinned_bytes(pin, base, f"class {name}: roster"), ROSTER_HEADER, ROSTER_COLUMNS,
                       f"class {name}: roster {pin['path']}"):
            if row["definition"] != definition or row["stem"] in stems:
                refuse(f"class {name}: roster row {row['stem']} is repeated or of definition {row['definition']}")
            stems.add(row["stem"])
    return members, stems


def pins_of(manifests: list, base: Path, definition: str) -> dict[str, str]:
    """The ensemble-inputs/1 pins, by name. A name with two digests is refused."""
    out: dict[str, str] = {}
    for pin in manifests:
        exact_keys(pin, ("path", "sha256"), "inputs: an input manifest")
        raw = pinned_bytes(pin, base, "input manifest")
        try:
            entries = uc.common.input_manifest(raw, definition)
        except uc.common.Refused as exc:
            refuse(f"{pin['path']}: {exc}")
        for e in entries:
            if out.setdefault(e["name"], e["sha256"]) != e["sha256"]:
                refuse(f"the input manifests give {e['name']} two digests")
    return out


def pin_for(pins: dict[str, str], tail: str) -> str:
    """The digest of the one pinned input whose path ends in ``tail``, whole components only."""
    want = Path(tail).parts
    hits = {sha for name, sha in pins.items() if Path(name).parts[-len(want):] == want}
    if len(hits) != 1:
        refuse(f"the input manifests give {len(hits)} digests for {tail}, not one")
    return hits.pop()


# ------------------------------------------------------------------------------------------------------- the members

def data_stem(tag: str, b: int) -> str:
    return f"{tag}_b{b}_j{100 + b}"


def expected(d: dict) -> dict[str, list[dict]]:
    """FORMAT.md section 3: every class's members in order, each with what its metadata must say."""
    s, null = d["seeds"], {"b": None}
    return {
        "central": [{"stem": CENTRAL, "seed": s["stat_seed"], **null}],
        "stat": [{"stem": data_stem("data", b), "seed": s["stat_seed"], "b": b} for b in range(1, d["n_stat"] + 1)],
        "seed": [{"stem": data_stem(f"{d['seed_tag']}{v}", b), "seed": v, "b": b}
                 for v in s["others"] for b in range(1, s["replicas"] + 1)],
        "universe": [{"stem": f"{d['universe_tag']}_{band}_{i}", "seed": s["stat_seed"], "band": band, "i": i}
                     for band, n in sorted(sa.EXPECT.items()) for i in range(n)],
        "lateral": [{"stem": f"lat_{band}_{i}_b-_j-", "seed": s["stat_seed"], "band": band, "i": i, **null}
                    for band in sa.LATERAL_BANDS for i in (0, 1)]}


def check_meta(klass: str, w: dict, m: dict, d: dict, pins: dict[str, str], own: dict[str, str] | None = None) -> None:
    """FORMAT.md section 3, checks 6-9, on the product's metadata. ``own``: weight files whose digest isn't in the input manifests."""
    stem, s, bad = w["stem"], w["seed"], []

    def need(key, want):
        if key not in m or m[key] != want or type(m[key]) is not type(want):
            bad.append(f"{key} {m.get(key)!r}, not {want!r}")
    need("schema", "s5p-universe/1" if klass == "universe" else "s5p-numerics/1")
    need("config", "R")
    need("capacity", None)
    need("iters", 5)
    need("estimator_seed", s)
    est = [(e.get("n_estimators"), e.get("num_leaves"), e.get("random_state")) for e in m.get("estimator_params") or []]
    cp = (m.get("refinement") or {}).get("classifier_params") or {}
    if est != [(100, 8, s)] * 3:
        bad.append(f"estimators {est}")
    if (cp.get("n_estimators"), cp.get("num_leaves"), cp.get("random_state")) != (400, 31, s + 3):
        bad.append(f"refinement {(cp.get('n_estimators'), cp.get('num_leaves'), cp.get('random_state'))}")
    if klass == "lateral":
        need("input_npz_sha256", pin_for(pins, f"lat_{w['band']}_{w['i']}_v2.npz"))
        need("bkg_dump_sha256", pin_for(pins, f"lat_{w['band']}_{w['i']}_bkg.npz"))
    else:
        need("input_npz_sha256", d["input_npz_sha256"])
        need("bkg_dump_sha256", d["bkg_dump_sha256"])
    if klass == "universe":
        need("universe", f"{w['band']}:{w['i']}")
        detector = w["band"] in sa.DETECTOR_BANDS
        keys = {"wt", "wr", "bkgw", "denom_nd" if detector else "tdw"}
        got = m.get("bank_weight_sha256") or {}
        where = d["weight_dirs"]["detector" if detector else "bank"]
        if set(got) != keys:
            bad.append(f"weight files {sorted(got)}, not {sorted(keys)}")
        else:
            bad += [f"weight file {k} is not the pinned one" for k in sorted(keys)
                    if got[k] != ((own or {}).get(k) or pin_for(pins, f"{where}/{w['band']}_{w['i']}_{k}.npy"))]
        if (m.get("alignment") or {}).get("sentinel_rows") != SENTINEL_ROWS:
            bad.append("alignment evidence missing")
        if w["band"] == sa.FLUX and not (m.get("flux_universe_file") and "flux_ratio_mean" in (m.get("universe_info") or {})):
            bad.append("a Flux universe without its own flux")
    else:
        need("construction", "data")
        need("bootstrap_seed", w["b"])
        need("jitter_seed", None if w["b"] is None else 100 + w["b"])
        need("coords", "float32" if w["b"] is None else "float64")
    if bad:
        refuse(f"{stem}: {'; '.join(bad)}")


def check_flux(side_meta: dict, phi_cv: np.ndarray, stem: str) -> None:
    """X01's Phi_CV is this product's flux bit for bit, through the digest its side file carries."""
    n = side_meta.get("normalization") or {}
    try:
        phi = phi_cv.astype(np.dtype(n["flux_cv_dtype"]))
        ok = np.array_equal(phi.astype(np.float64), phi_cv) and list(phi.shape) == n["flux_cv_shape"] \
            and hashlib.sha256(phi.tobytes(order="C")).hexdigest() == n["flux_cv_sha256"]
    except (KeyError, TypeError):
        ok = False
    if not ok:
        refuse(f"{stem}: X01's phi_cv is not the flux this product was extracted with")


def x01_factors(raw: bytes) -> tuple[np.ndarray, np.ndarray]:
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        phi, scale = np.asarray(z["phi_cv"], np.float64), np.asarray(z["scale"], np.float64)
    if phi.shape != (uc.FINE_SHAPE[0],) or scale.shape != (2, phi.size) or not np.all(np.isfinite(scale)) or np.any(scale <= 0):
        refuse(f"X01: phi_cv {phi.shape}, scale {scale.shape}, or a factor that is not positive")
    return phi, scale


def flux_weights(raw: bytes) -> np.ndarray:
    """The first 100 ``Flux`` entries of the constraint file, by universe index (s1_assemble.flux_weights' rule)."""
    n, got = sa.EXPECT[sa.FLUX], {}
    for line in raw.decode("ascii", "replace").splitlines():
        t = line.split()
        if len(t) == 3 and t[0] == sa.FLUX and int(t[1]) < n:
            if int(t[1]) in got:
                refuse(f"the constraint file gives Flux {t[1]} twice")
            got[int(t[1])] = float(t[2])
    w = np.array([got[i] for i in sorted(got)])
    if sorted(got) != list(range(n)) or not np.all(np.isfinite(w)) or np.any(w < 0) or w.sum() <= 0:
        refuse(f"the constraint file gives {len(got)} usable Flux weights, {n} needed")
    return w


# --------------------------------------------------------------------------------------------------------- the blocks

def require_psd(C: np.ndarray, name: str) -> None:
    top = float(np.abs(np.diag(C)).max())
    if not np.all(np.isfinite(C)) or np.abs(C - C.T).max() > PSD_TOL * top:
        refuse(f"{name} is not finite and symmetric")
    if np.linalg.eigvalsh((C + C.T) / 2).min() < -PSD_TOL * top:
        refuse(f"{name} is not positive semidefinite")


def model_block(raw: bytes, spec: dict, f: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        if not {spec["key"], spec["abs_key"]} <= set(z.files):
            refuse(f"cmodel holds {z.files}, not {spec['key']} and {spec['abs_key']}")
        C, ref = np.asarray(z[spec["key"]], np.float64), np.asarray(z[spec["abs_key"]], np.float64)
    if C.shape != (f.size, f.size) or ref.shape != C.shape or not np.array_equal(C, C.T):
        refuse(f"cmodel: shape {C.shape} on {f.size} cells, or not symmetric")
    C_abs = sa.model_abs(f, C)
    if not np.allclose(C_abs, ref, rtol=1e-12, atol=0.0):
        refuse("cmodel: diag(f) C diag(f) is not the builder's absolute matrix (another central value, or swapped keys)")
    return C, C_abs


def mirrored(C: np.ndarray) -> np.ndarray:
    """C with its lower triangle written over the upper one: exactly symmetric, and unchanged where C already was."""
    return np.tril(C) + np.tril(C, -1).T


def assemble(d: dict, x: dict[str, np.ndarray], w: np.ndarray) -> tuple[dict, np.ndarray, np.ndarray]:
    """FORMAT.md section 4. ``x`` maps a stem to its vector on the binning."""
    want, s = expected(d), d["seeds"]
    f = x[CENTRAL]
    X_stat = np.array([x[e["stem"]] for e in want["stat"]])
    blocks = {"C_stat": np.atleast_2d(np.cov(X_stat, rowvar=False, ddof=1))}
    for prefix, klass in (("C_band_", "universe"), ("C_lat_", "lateral")):
        bands: dict[str, list] = {}
        for e in want[klass]:
            bands.setdefault(e["band"], []).append(x[e["stem"]])
        for band, rows in bands.items():
            blocks[prefix + band] = sa.mat_cov(np.array(rows), w if band == sa.FLUX else None)
    q = d["normalization_fraction"]
    blocks["C_normalization"] = np.outer(q * f, q * f)
    n = s["replicas"]
    means = [np.mean(X_stat[:n], axis=0)]
    means += [np.mean([x[data_stem(f"{d['seed_tag']}{v}", b)] for b in range(1, n + 1)], axis=0) for v in s["others"]]
    means = np.array(means)
    blocks["C_seed"] = np.atleast_2d(sa.seed_block(means))
    return {name: mirrored(C) for name, C in blocks.items()}, X_stat, means


def group_of(name: str) -> str:
    if name.startswith("C_band_"):
        band = name[len("C_band_"):]
        return "flux" if band == sa.FLUX else ("detector" if band in sa.DETECTOR_BANDS else "interaction")
    return "lateral" if name.startswith("C_lat_") else name[2:]


def relative(C: np.ndarray, f: np.ndarray) -> list:
    sigma = np.sqrt(np.clip(np.diag(C), 0, None))
    return [float(a / b) if b > 0 else None for a, b in zip(sigma, f)]


def readout(f: np.ndarray, blocks: dict, totals: dict, labels: list[str]) -> dict:
    groups: dict[str, np.ndarray] = {}
    for name, C in blocks.items():
        groups[group_of(name)] = groups.get(group_of(name), 0) + C
    ev = {k: np.linalg.eigvalsh((C + C.T) / 2) for k, C in totals.items() if k in ("C_e", "C_total")}
    return {"cells": labels, "relative_sigma": {k: relative(C, f) for k, C in {**groups, **totals}.items()},
            "eigen": {k: {"min": float(e.min()), "max": float(e.max()), "rank_rel_1e-12": int(np.sum(e > 1e-12 * e.max()))}
                      for k, e in ev.items()}}


# ----------------------------------------------------------------------------------------------------------- the run

def code_digests() -> dict[str, str]:
    files = (Path(__file__), Path(ow.__file__), Path(uc.__file__), Path(sa.__file__), Path(uc.s1.__file__), Path(uc.common.__file__))
    return {p.resolve().relative_to(_ND).as_posix(): sa.sha256(p.resolve()) for p in files}


def check_members(d: dict, have: dict) -> None:
    """The member sets: each class's manifests, its rosters and the declared names are one set. In plumbing mode a class
    may be incomplete, but no member may be outside the declared names or the rosters."""
    for klass, (members, stems) in have.items():
        want, got = {e["stem"] for e in expected(d)[klass]}, set(members)
        if any(sa.DROPPED in m for m in got | (stems or set())):
            refuse(f"{sa.DROPPED} is not a band of this construction (KI 92)")
        extra = sorted(got - want) + (sorted(got - stems) if stems is not None else [])
        if extra:
            refuse(f"class {klass}: {len(extra)} members outside the declared set or the roster, e.g. {extra[0]}")
        if d["mode"] == "assembly" and want - got:
            miss = sorted(want - got)
            refuse(f"class {klass}: {len(miss)} of {len(want)} members are missing, e.g. {miss[0]}")
        if d["mode"] == "assembly" and stems is not None and stems != want:
            diff = sorted(stems ^ want)
            refuse(f"class {klass}: the roster is not the declared set, e.g. {diff[0]}")


def read_all(d: dict, base: Path, binning: uc.Binning, have: dict, pins: dict[str, str]) -> tuple[dict, dict, dict]:
    """Every member's vector on the binning, its digests, and each class's largest C-UNION (a) deviation."""
    phi, scale = x01_factors(pinned_bytes(d["x01"], base, "X01"))
    pti = uc.union_pt_index()
    x, used, worst, seen = {}, {}, {}, {}
    for klass, (members, _) in have.items():
        worst[klass] = {"members": 0, "union_max_rel": 0.0}
        equal, own = [], [k for k, row in members.items() if "own" in row]
        for e in expected(d)[klass]:
            row = members.get(e["stem"])
            if row is None:                                   # plumbing mode only (check_members)
                continue
            r = uc.read_member(e["stem"], row["product"], row["product_sha256"], row["side"], row["side_sha256"],
                               d["definition"])
            mine = row.get("own")
            check_meta(klass, e, r["meta"], d, pins, mine and {"wt": mine["own_wt_sha256"]})
            if mine and ow.check_member(e["stem"], row, r, d["definition"]):
                equal.append(e["stem"])
            for sha in (row["product_sha256"], row["side_sha256"], r["side_meta"]["product_identity_sha256"]):
                if seen.setdefault(sha, e["stem"]) != e["stem"]:
                    refuse(f"{e['stem']} and {seen[sha]} are one product")
            u = r["union_xsec"].ravel(order="C")
            minos = klass == "lateral" and e["band"] == sa.MINOS
            if minos or klass == "central":
                check_flux(r["side_meta"], phi, e["stem"])
            if minos:
                u = u * scale[e["i"]][pti]
            x[e["stem"]] = binning.project(u)
            used[e["stem"]] = {"product": row["product_sha256"], "side": row["side_sha256"]}
            worst[klass]["members"] += 1
            worst[klass]["union_max_rel"] = max(worst[klass]["union_max_rel"], r["union_max_rel"])
        if own:
            worst[klass]["own_weights"] = {"runs": len(own), "equal_to_version_2": equal}
    return x, used, worst


def write_new(path: Path, raw: bytes) -> None:
    with open(path, "xb") as fh:
        fh.write(raw)
        fh.flush()
        os.fsync(fh.fileno())


def run(inputs: Path, expect_sha256: str, out: Path) -> dict:
    js = out.with_suffix(".json")
    if out.suffix != ".npz" or any(os.path.lexists(p) for p in (out, js)):
        refuse(f"--out {out} must be a new .npz whose .json does not exist either")
    d = check_inputs(strict_json(pinned_bytes({"path": str(Path(inputs).resolve()), "sha256": expect_sha256}, Path("/"),
                                              "the inputs file"), "the inputs file"))
    base = Path(inputs).resolve().parent
    definition_raw = pinned_bytes(d["h2_definition"], base, "the H2 definition")
    binning = uc.load_binning(d["binning"], base, definition_raw, d["h2_definition"]["fine_map_sha256"])
    pins = pins_of(d["input_manifests"], base, d["definition"])
    have = {k: load_class(k, d["classes"][k], base, d["definition"]) for k in CLASSES if k in d["classes"]}
    check_members(d, have)
    w = flux_weights(pinned_bytes(d["flux_constraint"], base, "the flux constraint file"))
    x, used, worst = read_all(d, base, binning, have, pins)
    head = {"status": STATUS, "inputs_file_sha256": expect_sha256, "definition": d["definition"], "binning": binning.name,
            "code_sha256": code_digests()}
    if d["mode"] == "plumbing":
        doc = {"schema": "v2-s1-plumbing/1", **head, "classes": worst,
               "note": "a reader test on part of the ensemble; no cross section and no uncertainty is written"}
        write_new(js, (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode())
        return {"wrote": [str(js)]}

    f = x[CENTRAL]
    blocks, X_stat, means = assemble(d, x, w)
    C_e = sum(blocks.values())
    frac, C_abs = model_block(pinned_bytes(d["cmodel"], base, "cmodel"), d["cmodel"], f)
    totals = {"C_e": C_e, "C_model_abs": C_abs, "C_total": C_e + C_abs}
    arrays = {"f": f, **blocks, "C_model_frac": frac, **totals}
    if "own_weights" in d["classes"]["universe"]:
        ow.check_unchanged(d["classes"]["universe"]["own_weights"], base, arrays)
    missing = ["C_resp", "C_PL,5D", "V_F", "inflation D", "C_ML", "envelope h", sa.DROPPED]
    for name in ("C_e", "C_total"):
        require_psd(totals[name], name)
    meta = {"schema": "v2-s1-assembly/1", **head, "n_stat": d["n_stat"], "seeds": d["seeds"], "blocks": sorted(blocks),
            "not_included": missing, "normalization_fraction": d["normalization_fraction"], "cells": binning.labels,
            "flux_weights": {"sum": float(w.sum()), "n_eff": float(w.sum() ** 2 / (w ** 2).sum())},
            "members_sha256": used, "classes": worst}
    arrays.update(cell_of_union=binning.cell_of_union, cell_divisor=binning.divisor, X_stat=X_stat, X_seed_means=means,
                  meta=np.array(json.dumps(meta, sort_keys=True)))
    buf = io.BytesIO()
    np.savez_compressed(buf, **arrays)
    raw = buf.getvalue()
    doc = {"schema": "v2-s1-readout/1", "status": STATUS, "assembly_sha256": hashlib.sha256(raw).hexdigest(), "meta": meta,
           **readout(f, blocks, totals, binning.labels)}
    write_new(out, raw)
    write_new(js, (json.dumps(doc, indent=1, sort_keys=True, allow_nan=False) + "\n").encode())
    said = {"wrote": [str(out), str(js)], "sha256": doc["assembly_sha256"], "blocks": len(blocks)}
    if "own_weights" in worst["universe"]:
        said["own_weights"] = worst["universe"]["own_weights"]
    return said


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--inputs", type=Path, required=True, help="the v2-s1-inputs/1 JSON (FORMAT.md section 1)")
    ap.add_argument("--expect-inputs-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True, help="a new .npz; its .json readout is written beside it")
    a = ap.parse_args(argv)
    print(json.dumps(run(a.inputs, a.expect_inputs_sha256, a.out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
