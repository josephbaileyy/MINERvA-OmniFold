#!/usr/bin/env python3
"""Fix study step (iv), the T1 cells: the T1 readout, C1's G3 and G4 (W-T1e, part 2).

Spec: docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/
STEP4-T1-INTERFACE-SPEC.md (§1, §4, §5, §7 tests 3 and 5) and its erratum 1 (E_sig's edge set); declaration
FIX-STUDY-DECLARATION.md §1.3 (G3, G4), §3.5, §4.3, and the declaration's erratum 1 (G4(c) on 22 functionals). G2 read
OPTION B (step (iii)'s rerun, job 62950872), so the edge policy is E1 and S3's policy sensitivity is printed beside the
reading as a contrast only.

    fs4t1_readout.py t1 --manifest <fs4t1-manifest.json> --t0-readout <fs4-readout-full.json> --repo . --out J

It reads the manifest fs4t1_manifest.py built (which names T0's full manifest by sha256) and T0's readout of that
manifest. Products are read through fs4_manifest.read_bytes (O_NOATIME), each against the manifest's sha256.

VALIDITY, G3(a): every product finite; the refinement-identity witness on every fit (B0 100/8, R 400/31: T0's check);
every file a closure opened is a pinned relocation entry (T0's check); E_sig signal-only in both cells and equal
across them; the determinism pair bitwise in each cell; and §3.5's fixed-edge witnesses on EVERY T1 product, credited
ones included: its gate sidecar names it by sha256, its set (E1), seed, member INDEX sha256 and the bound
fb_pilot_* code, and its gate bits equal meta["pilot_fb"].gates_pass; G2, G3 and identity pass, and J passes on
every jittered product; meta["pfb_s"] is the pfb-s-edges/1 witness with z passing, both D-STRAD records and O3's
LightGBM record; and on every new and witness product, the T1 gate wrapper's ``fs4.gates_t1`` passes with the
product's own gate bits, no role missing, except on E_sig, where exactly ref is and erratum E1's acceptance is recorded
(spec erratum 1). A product that fails a witness is PREMISE FAILED, and its gate reads INVALID.

G3(b): T0's readout: the control (T0,R) failed FD-STAB's bars (``g3b.informative``).
G3(c): FD-STAB's statistic on (T1,R)'s S family (base + 51 jitters), by the bound ``stability_stats``: 25 disjoint
pairs, mean median <= 0.3 and mean max <= 1.0 pseudo-sigma.
G4(a): (T1,R) no worse than (T0,R) at the 17 distinct F0b truths, by the bound ``no_worse`` (FD-STAB §5.2's floor,
zero-floor branch kept), with s_c from (T1,R)'s own S family and s_control from T0's readout. The (T0,R) closures are
re-read from T0's manifest rows and must give T0's printed RMS and MAX exactly.
G4(b): s5e's A1 on (T1,R)'s 40: the bound s5e_analyze_candidate.point and c3, with s5e's K5 sigma recomputed by its
bound sigma_from from the 100 replicas; the recomputed sigma_rel_pct must equal the pinned assess receipt's bit for
bit (LR's conditions of 2026-12-10). A missing replica or a mismatch reads G4(b) INVALID, not FAIL.
G4(c): on declaration erratum 1's 22 functionals, EVERY |b_bkg(T1,R)| / |b_bkg(T1,B0)| <= 0.2; a functional with no
finite ratio (a zero denominator, a non-finite term, an overflow) reads INVALID.
Each source set (11 and 12) and all 153 are reported beside it.

CONTRASTS, no criterion (§4.3): R's repair at T0 and at T1 and their difference; T's stability gain at B0 and at R;
each T1 base's shift from its T0 base in pseudo-sigma; step (iii)'s S3 (OPTION B: POLICY-SENSITIVE).

VERDICTS, first that applies: STOP or INCOMPLETE (the manifest or T0's readout); FALLBACK-REQUIRED (step (iii)'s
credit failed; INVALID if a validity check also failed); INVALID (G3(a)); UNINFORMATIVE (G3(b)); G3-FAIL (C1 stops);
G4-FAIL-A (C1 stops); G4-INVALID (the director rules); G4-FAIL-BC (C1 stops unless Joseph authorizes an exception);
G4-PASS (to G5). EXIT: 0 for G3-FAIL, G4-FAIL-A, G4-FAIL-BC and G4-PASS (a reading); 3 INCOMPLETE; 4 otherwise.

MEASURES: C1's G3 and G4 and the §4.3 contrasts on pseudo-data. CANNOT AUTHORIZE: any compute, G5, an exception, or
the adoption of any estimator.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import fs4_manifest as M  # noqa: E402
import fs4_readout as R  # noqa: E402
import fs4t1_manifest as T  # noqa: E402

SCHEMA = "fs4-t1-readout/1"
RC_INCOMPLETE, RC_STOP = 3, 4
READINGS = ("G3-FAIL", "G4-FAIL-A", "G4-FAIL-BC", "G4-PASS")
GATES = ("J", "G2", "G3", "identity")
BOUND_CODE = ("fb_pilot_probe.py", "fb_pilot_edges.py", "fb_pilot_gates.py")
WITNESS_SCHEMA, WITNESS_VARIANT = "pfb-s-witness/1", "pfb-s-edges/1"
REPAIR_BOUND = 0.2
FEEDS = {("T1R", "S"): "G3(c)", ("T1R", "B"): "G4(a)", ("T1R", "C3"): "G4(b)", ("T1R", "E"): "G4(c)",
         ("T1B0", "B"): "G4(c)", ("T1B0", "E"): "G4(c)", ("T1B0", "S"): "contrasts", ("T1B0", "C3"): "pairing"}

STATE = "docs/orchestration/state"
AMENDMENT3 = f"{STATE}/s5e/contract-amendment-3-candidate-R-and-assessment.json"
AMENDMENT3_SHA256 = "f6d3791c78154e315f33e42203dcdbedc342335a77a8bbb52ff2c5df42cbe115"
SIGMA_DIR = "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/dev/sigma"  # LR condition 4: the T1 GO's read list
STEP3_READ = f"{T.STEP3_DIR}/pfbs-read-62950872.json"
STEP3_READ_SHA256 = "f97d409eaf5c3da2327f75e65bf9c695b0233060d89177a5480409c39b4f2538"


class Stop(R.Stop):
    """A premise of the readout failed: nothing further is computed."""


# ------------------------------------------------------------------------------------------------- reading
@contextmanager
def recorded_load(allowed: dict | None, record: dict):
    """Rebind numpy.load for a bound module's reads: O_NOATIME; with ``allowed``, only those files at those digests;
    every file read is recorded with its sha256."""
    orig = np.load

    def load(file, *args, **kwargs):
        p = M.norm(file)
        if allowed is not None and p not in allowed:
            raise Stop(f"a bound module opened {p}, which this readout does not name")
        data = M.read_bytes(p)
        sha = M.sha256_bytes(data)
        if allowed is not None and sha != allowed[p]:
            raise Stop(f"{p} changed after the manifest was built")
        record[p] = sha
        return orig(io.BytesIO(data), *args, **kwargs)

    np.load = load
    try:
        yield
    finally:
        np.load = orig


def bound_code(repo: Path) -> dict:
    return {n: M.sha256_bytes((Path(repo) / "nd-unfolding" / n).read_bytes()) for n in BOUND_CODE + ("fb_pilot_s.py",)}


# ------------------------------------------------------------------------------------------------ the units
def units(man: dict) -> list:
    """Every T1 product the manifest names, in T0's unit shape (for T0's identity, E_sig and opened checks)."""
    out = []
    for r in man["rows"]:
        u = dict(r, origin="new" if r["origin"] in ("new", "witness") else "reused")
        if r["origin"] == "witness":
            u["role"] = "witness"
        out.append(u)
    return out


def label(r: dict) -> str:
    return f"{r['cell']}/{r['family']}/{r['name']}" + ("(witness)" if r["origin"] == "witness" else "") \
        + ("(step iii)" if r["origin"] == "credited" else "")


def fixed_edge_problems(r: dict, index_sha: str | None, code: dict, o3_want) -> list:
    """§3.5's witnesses on one product (the binding rules of fb_pilot_s_analyze.gate_records, per product)."""
    side, pfb, pfs = r.get("sidecar"), r.get("pilot_fb"), r.get("pfb_s")
    if side is None:
        return ["no gate sidecar"]
    if "unreadable" in side:
        return [f"the sidecar is unreadable ({side['unreadable']})"]
    if pfb is None or pfs is None:
        return ["the product's meta has no pilot_fb or no pfb_s block"]
    out = []
    if side.get("product") != os.path.basename(r["path"]) or side.get("product_sha256") != r["sha256"]:
        out.append("the sidecar does not name this product by sha256")
    seed = r["jitter_seed"]
    for who, blk in (("sidecar", side), ("pilot_fb", pfb), ("pfb_s", pfs)):
        if blk.get("set") != T.EDGE_SET or not M.same(blk.get("jitter_seed"), seed):
            out.append(f"{who} names set/seed {blk.get('set')}/{blk.get('jitter_seed')}, not {T.EDGE_SET}/{seed}")
    if index_sha is None or side.get("edges_index_sha256") != index_sha or pfb.get("edges_index_sha256") != index_sha:
        out.append("the sidecar or pilot_fb names another edges INDEX than the member's")
    want_code = {k: code[k] for k in BOUND_CODE}
    if side.get("code_sha256") != want_code or pfb.get("code_sha256") != want_code:
        out.append("the sidecar or pilot_fb names fb_pilot code other than the deploy's")
    if side.get("gates") != pfb.get("gates_pass"):
        out.append(f"the sidecar's gate bits {side.get('gates')} are not pilot_fb.gates_pass {pfb.get('gates_pass')}")
    gates = side.get("gates") or {}
    for g in GATES:
        if g == "J" and seed is None:
            continue
        if gates.get(g) is not True:
            out.append(f"gate {g} did not pass")
    if pfs.get("schema") != WITNESS_SCHEMA or pfs.get("variant") != WITNESS_VARIANT:
        out.append("pfb_s is not the pfb-s-edges/1 witness")
    if pfs.get("z_pass") is not True:
        out.append("PREMISE FAILED (z): the z record does not pass")
    if pfs.get("d_strad") != ["potential", "realized"]:
        out.append("pfb_s has no D-STRAD potential and realized records")
    if pfs.get("o3") != o3_want:
        out.append(f"O3: pfb_s.o3 {pfs.get('o3')} is not the bound LightGBM record")
    if pfs.get("code_sha256") != {"fb_pilot_s.py": code["fb_pilot_s.py"]}:
        out.append("pfb_s names fb_pilot_s code other than the deploy's")
    if r["origin"] != "credited":
        out += gates_t1_problems(r)
    return out


def gates_t1_problems(r: dict) -> list:
    """The T1 gate wrapper's record on a new or witness product (fs4_t1_entry.gates_t1; T1 erratum E1). It passes; its
    bound gates are the product's own; no role is missing, except on an E_sig row, where exactly ref is, and the
    erratum's acceptance is recorded. T0's signal-only witness is rechecked by ``validity`` (T0's esig_problems)."""
    g = (r.get("fs4") or {}).get("gates_t1")
    if not isinstance(g, dict):
        return ["no fs4.gates_t1 (the T1 gate wrapper's record)"]
    out = []
    if g.get("pass") is not True:
        out.append(f"fs4.gates_t1 does not pass ({g.get('pass')!r})")
    want_bound = {**((r.get("pilot_fb") or {}).get("gates_pass") or {}), "z": (r.get("pfb_s") or {}).get("z_pass")}
    if g.get("bound") != want_bound:
        out.append(f"fs4.gates_t1.bound {g.get('bound')} is not the product's gates {want_bound}")
    erratum = g.get("erratum_e1")
    if r["role"] == "E_sig":
        if g.get("missing_roles") != ["ref"]:
            out.append(f"an E_sig row's missing roles are {g.get('missing_roles')!r}, not exactly ['ref'] (erratum E1)")
        if not isinstance(erratum, dict) or erratum.get("accepted") is not True:
            out.append("an E_sig row's erratum E1 acceptance is not recorded")
    else:
        if g.get("missing_roles") != []:
            out.append(f"missing roles {g.get('missing_roles')!r} on a row that is not E_sig (erratum E1 is E_sig's only)")
        if erratum is not None:
            out.append("an erratum E1 record on a row that is not E_sig")
    return out


def o3_record(repo: Path) -> dict:
    """The O3 record the bound fb_pilot_s writes for the bound LightGBM version (its own constant and receipt)."""
    import fb_pilot_s as S
    return S.o3_check(S.recorded_lightgbm(S.O3_RECEIPT))


def validity(man: dict, staged: dict, code: dict, o3_want) -> dict:
    us = units(man)
    index_of = {d: e["index_sha256"] for d, e in man["members"].items()}
    premise = {}
    for r in man["rows"]:
        bad = fixed_edge_problems(r, index_of.get(r["member"]), code, o3_want)
        if bad:
            premise[label(r)] = {"feeds": "credit" if r["origin"] == "witness" else FEEDS[(r["cell"], r["family"])],
                                 "problems": bad}
    by = {(r["cell"], r["family"], r["name"]): r for r in man["rows"] if r["origin"] != "witness"}
    esig = [by.get((c, "E", "E_sig")) for c in T.CELLS]
    det = {c: by.get((c, "B", M.DETERMINISM_PAIR[0]), {}).get("arrays") == by.get((c, "B", M.DETERMINISM_PAIR[1]), {}).get("arrays")
           and (c, "B", M.DETERMINISM_PAIR[0]) in by for c in T.CELLS}
    checks = {
        "finite": [f"{label(r)}: a non-finite value" for r in man["rows"] if not r["finite"]],
        "refinement_identity": [p for u in us for p in R.identity_problems(u)],
        "opened_files": [p for u in us if u["origin"] == "new" for p in R.opened_problems(u, staged)],
        "esig_fields": [p for u in us if u["role"] == "E_sig" for p in R.esig_problems(u)],
        "esig_equal": [] if None not in esig and esig[0]["arrays"] == esig[1]["arrays"] else
        ["E_sig of (T1,B0) differs from E_sig of (T1,R), or one is absent"],
        "determinism_pair": [f"{c}: the closures {M.DETERMINISM_PAIR} are not bitwise equal" for c, ok in det.items() if not ok],
        "fixed_edge_witnesses": [f"{k}: PREMISE FAILED: {'; '.join(v['problems'])}" for k, v in sorted(premise.items())],
    }
    return {"checks": {k: {"pass": not v, "problems": v} for k, v in checks.items()},
            "premise_failed": premise, "gates_invalid": sorted({v["feeds"] for v in premise.values()})}


# --------------------------------------------------------------------------------------------- statistics
def cell_rows(man: dict, cell: str, family: str) -> list:
    return [r for r in man["rows"] if r["cell"] == cell and r["family"] == family and r["origin"] != "witness"]


def stability_set(esa, rows: list):
    """base and the 51 jitters of one cell's S family, from the manifest's rows, with the bound reader's input checks
    (estimator_stability_analyze.stability_products, without its directory scan: (T1,R)'s rows lie in two roots)."""
    probe = esa.probe
    base, jit = None, {}
    for r in rows:
        t, s = r["truth"], r["settings"]
        if (s.get("construction"), t.get("truth"), t.get("eavail_ratio_sha256"), r["pseudo_seed"]) != (
                "pseudo", probe.STABILITY_TRUTH["truth"], probe.STABILITY_TRUTH["ratio_sha256"], probe.STABILITY_PSEUDO_SEED):
            raise Stop(f"{label(r)}: not the declared stability input")
        if s.get("bootstrap_seed") is not None:
            raise Stop(f"{label(r)}: a bootstrap replica is not part of the stability family")
        x = R.arrays_of(r)["xsec_flat"]
        if r["jitter_seed"] is None:
            base = x
        else:
            jit[int(r["jitter_seed"])] = x
    if base is None or sorted(jit) != list(probe.JITTER_SEEDS):
        raise Stop(f"a stability family is incomplete (base {base is not None}, jitters {len(jit)})")
    return base, [jit[j] for j in probe.JITTER_SEEDS]


def stability(esa, base, jits, U, sigma) -> dict:
    Fb = U @ base
    ok = (Fb != 0) & np.isfinite(sigma) & (sigma > 0)
    if int(ok.sum()) != esa.N_FUNCTIONALS:
        raise Stop(f"{int(ok.sum())} usable functionals, not s5e's {esa.N_FUNCTIONALS}")
    rel = np.array([(U @ x)[ok] / Fb[ok] - 1.0 for x in jits])
    return {**esa.stability_stats(rel, sigma[ok]), "functionals_used": int(ok.sum())}


def closures(esa, rows: list, M16) -> dict:
    out = {}
    for r in rows:
        a = R.arrays_of(r)
        if "xtrue_flat" not in a:
            raise Stop(f"{r['path']}: a closure with no truth array")
        out[r["name"]] = (M16 @ a["xsec_flat"]) / (M16 @ a["xtrue_flat"]) - 1.0
    return out


def g4a(esa, t1_closures: dict, s_c, t0_closures: dict, s_control, t0_printed: dict) -> dict:
    judged = [t for t, *_ in esa.probe.CLOSURES if t != M.DETERMINISM_PAIR[1]]
    for name, b in t0_closures.items():
        rms, mx, _ = esa.bias_metrics(b)
        if t0_printed.get(name) != {"rms": rms, "max": mx}:
            raise Stop(f"(T0,R)'s closure {name} does not give T0's printed RMS and MAX: not the same products")
    per = {t: esa.no_worse(t1_closures[t], s_c, t0_closures[t], s_control) for t in judged}
    status = esa.bias_status([v["no_worse"] for v in per.values()])
    return {"reading": "INVALID" if status is None else "PASS" if status else "FAIL", "truths_judged": judged,
            "n_truths": len(judged), "per_truth": per, "s_c": np.asarray(s_c).tolist(), "s_control": list(s_control),
            "not_no_worse": [t for t, v in per.items() if v["no_worse"] is False],
            "zero_floor": [t for t, v in per.items() if v["no_worse"] is None]}


def g4b(sac, rows: list, U, allowed: dict, crit: dict, sigma_receipt: dict, sigma_dir: str, k5: tuple) -> dict:
    """s5e's A1 on the 40, with s5e's K5 sigma recomputed by its own sigma_from (LR conditions 1-3)."""
    out = {"sigma_dir": sigma_dir, "bootstrap_seeds": list(k5), "criterion": crit, "sigma_files": {}}
    record = {}
    try:
        with recorded_load(None, record):
            sig, reps = sac.sigma_from(Path(sigma_dir), U, *k5)
    except M.Missing as exc:
        out.update(sigma_files=record, reading="INVALID", why=f"a sigma replica is missing: {exc}")
        return out
    out["sigma_files"] = record
    names = [M.norm(Path(sigma_dir) / f"boot_b{b}.npz") for b in range(k5[0], k5[1] + 1)]
    if sorted(record) != sorted(names):
        out.update(reading="INVALID", why="the replicas read are not the K5 list")
        return out
    rel_pct = (100 * sig / np.abs(reps.mean(0))).tolist()  # s5e_analyze_candidate.py:117, verbatim
    out["sigma_abs"] = sig.tolist()
    tie = np.array_equal(np.array(rel_pct, float), np.array(sigma_receipt["sigma_rel_pct"], float))
    out["sigma_rel_pct_equals_receipt"] = bool(tie)
    if not tie:
        out.update(reading="INVALID", why="the recomputed sigma_rel_pct is not the pinned assess receipt's, bit for bit")
        return out
    with recorded_load(allowed, {}):
        pt = sac.point(sorted(r["path"] for r in rows), U, sig)
    c = sac.c3(pt, crit)
    out.update(reading="PASS" if c["pass"] else "FAIL", c3=c, n=pt["n"], summary=pt["summary"],
               t0r_committed_A1=sigma_receipt.get("A1"))
    return out


def ratio_of(n: float, d: float) -> tuple:
    """(|b_bkg(T1,R)| / |b_bkg(T1,B0)|, None) at one functional, or (None, why there is no finite ratio)."""
    if not (np.isfinite(n) and np.isfinite(d)):
        return None, "non-finite"
    if d == 0:
        return None, "zero denominator"
    with np.errstate(over="ignore", under="ignore"):
        q = n / d
    return (float(q), None) if np.isfinite(q) else (None, "non-finite")


def ratio_view(by_name: dict, subset: list, why: dict) -> dict:
    vals = [by_name[n] for n in subset]
    good = [v for v in vals if v is not None]
    return {"names": list(subset), "ratio": vals, "n": len(subset),
            "zero_denominator": [n for n in subset if why[n] == "zero denominator"],
            "non_finite": [n for n in subset if why[n] == "non-finite"],
            "max": max(good) if good else None, "over_bound": [n for n in subset if by_name[n] is not None and by_name[n] > REPAIR_BOUND]}


def g4c(names: list, b_r, b_b0, sets: dict) -> dict:
    """Declaration erratum 1's 22. A functional with no finite ratio (a zero or non-finite term, or an overflow) reads
    INVALID: it is never within the bound."""
    by_name, why = {}, {}
    for name, n, d in zip(names, np.abs(np.asarray(b_r, float)), np.abs(np.asarray(b_b0, float))):
        by_name[name], why[name] = ratio_of(n, d)
    union = ratio_view(by_name, sets["union"], why)
    if len(sets["union"]) != R.N_UNION:
        raise Stop("G4(c)'s set is not declaration erratum 1's 22")
    reading = "INVALID" if union["zero_denominator"] or union["non_finite"] else "FAIL" if union["over_bound"] else "PASS"
    return {"reading": reading, "bound": REPAIR_BOUND, "rule": "EVERY one of the 22 at most the bound",
            "union_22": union, "J85_J107_supported_11": ratio_view(by_name, sets["J85_J107_supported"], why),
            "s5e_worst_12": ratio_view(by_name, sets["s5e_worst"], why), "all_153_no_criterion": ratio_view(by_name, names, why),
            "cells_in_85_107_with_no_functional": sets["no_functional"], "by_name": by_name}


def base_shift(U, sigma, t1_base, t0_base) -> dict:
    d = np.abs((U @ t1_base) / (U @ t0_base) - 1.0) / sigma
    return {"median": float(np.median(d)), "max": float(np.max(d)), "units": "pseudo-data sigma"}


# -------------------------------------------------------------------------------------------------- the read
def premises(man: dict, t0r: dict) -> list:
    out = []
    if t0r.get("schema") != R.SCHEMA or t0r.get("mode") != "t0":
        out.append("the T0 readout is not an fs4-t0-readout/1 t0 document")
    if t0r.get("verdict") not in ("T0-READ", "UNINFORMATIVE"):
        out.append(f"the T0 readout reads {t0r.get('verdict')!r}: T0 has no reading to build on")
    if (t0r.get("manifest") or {}).get("sha256") != (man.get("t0_manifest") or {}).get("sha256") or not man.get("t0_manifest", {}).get("sha256"):
        out.append("the T0 readout is not of the T0 manifest this T1 manifest paired with")
    return out


def t1(man: dict, t0r: dict, t0_manifest: dict, staged: dict, repo: Path, esa, sac, contract: dict, sigma_receipt: dict,
       h2_definition: str, diag: dict, amendment: dict, step3_read: dict, sigma_dir: str = SIGMA_DIR,
       code: dict | None = None, o3_want: dict | None = None) -> dict:
    if man.get("schema") != T.SCHEMA:
        return {"verdict": "STOP", "rc": RC_STOP, "why": "not an fs4-t1-manifest/1 document"}
    if man.get("verdict") == "INCOMPLETE":
        return {"verdict": "INCOMPLETE", "rc": RC_INCOMPLETE, "why": man.get("missing")}
    if man.get("verdict") != "BUILT":
        return {"verdict": "STOP", "rc": RC_STOP, "why": man.get("refusals")}
    bad = premises(man, t0r)
    if bad:
        return {"verdict": "STOP", "rc": RC_STOP, "why": bad}
    code = code or bound_code(repo)
    o3_want = o3_want if o3_want is not None else o3_record(repo)
    if not isinstance(o3_want, dict) or not o3_want.get("lightgbm"):
        raise Stop(f"the bound O3 record {o3_want!r} is not a LightGBM record")
    val = validity(man, staged, code, o3_want)
    checks = val["checks"]
    failed = sorted(k for k, c in checks.items() if not c["pass"])
    credit = man["credit"]
    if credit.get("source") == "step3" and not credit.get("credited"):
        return {"verdict": "INVALID" if failed else "FALLBACK-REQUIRED", "rc": RC_STOP, "checks": checks,
                "credit": credit, "premise_failed": val["premise_failed"],
                "why": "step (iii)'s credit failed (§4): the 21 are rerun (the 222 line) before T1 is read"
                       + (f"; and these checks failed: {failed}" if failed else "")}

    U, names = esa.functionals(contract)
    names = list(names)
    if list(sigma_receipt["functional_names"]) != names:
        raise Stop("the sigma receipt's functionals are not s5c's reported functionals")
    sigma = np.asarray(sigma_receipt["sigma_rel_pct"], float) / 100.0
    bad_sigma = [names[i] for i in np.flatnonzero(~(np.isfinite(sigma) & (sigma > 0)))]
    checks["sigma"] = {"pass": not bad_sigma, "problems": [f"sigma is not finite and > 0 at {bad_sigma}"] if bad_sigma else []}
    failed = sorted(k for k, c in checks.items() if not c["pass"])
    if bad_sigma:
        return {"verdict": "INVALID", "rc": RC_STOP, "checks": checks, "why": "G3(a): a sigma_j is not finite and > 0"}
    M16 = esa.cell_matrix(h2_definition)
    sets = R.worst_sets(names, diag)
    t0_rows = {tuple(r["key"]): r for r in t0_manifest["rows"]}

    stab, sd, bases = {}, {}, {}
    for cell in T.CELLS:
        base, jits = stability_set(esa, cell_rows(man, cell, "S"))
        stab[cell] = stability(esa, base, jits, U, sigma)
        sd[cell] = esa.cell_sd(M16 @ base, [M16 @ x for x in jits])
        bases[cell] = base
    g3c = {"cell": "(T1,R)", "stability": stab["T1R"], "reading": "PASS" if stab["T1R"]["passes"] else "FAIL",
           "bounds": {"mean_median": esa.BOUND_MEDIAN, "mean_max": esa.BOUND_MAX}, "rule": "25 disjoint jitter pairs"}
    g3b = {"source": "T0's readout, g3b", "informative": t0r["g3b"]["informative"], "control": t0r["g3b"]["stability"]}

    t1c = closures(esa, cell_rows(man, "T1R", "B"), M16)
    t0c = closures(esa, [r for k, r in t0_rows.items() if k[0] == "T0R" and k[1] == "B"], M16)
    a = g4a(esa, t1c, sd["T1R"], t0c, t0r["s_control"]["T0R"], t0r["closures_for_T1"]["T0R"])
    crit = amendment["criteria"]["C3"]
    k5 = tuple(amendment["development"]["K5"]["bootstrap_seeds"])
    c3_rows = cell_rows(man, "T1R", "C3")
    b = g4b(sac, c3_rows, U, {r["path"]: r["sha256"] for r in c3_rows}, crit, sigma_receipt, sigma_dir, k5)
    xs = {}
    for cell in T.CELLS:
        e_bkg = next(r for r in cell_rows(man, cell, "B") if r["name"] == M.DETERMINISM_PAIR[0])
        e_sig = cell_rows(man, cell, "E")[0]
        xs[cell] = R.b_bkg(U, R.arrays_of(e_bkg)["xsec_flat"], R.arrays_of(e_sig)["xsec_flat"])
    c = g4c(names, xs["T1R"], xs["T1B0"], sets)

    t0_repair = t0r["repair_at_T0"]["all_153"]["ratio"]
    t1_repair = [c["by_name"][n] for n in names]
    contrasts = {
        "criterion": None,
        "repair": {"T0": t0_repair, "T1": t1_repair,
                   "T1_minus_T0": [None if x is None or y is None else y - x for x, y in zip(t0_repair, t1_repair)],
                   "union_22": {n: {"T0": t0_repair[names.index(n)], "T1": t1_repair[names.index(n)]} for n in sets["union"]}},
        "stability_gain": {B: {"T0": t0s, "T1": stab[c1], "T0_minus_T1": {k: t0s[k] - stab[c1][k] for k in ("mean_median", "mean_max")}}
                           for B, c1, t0s in (("R", "T1R", t0r["g3b"]["stability"]),
                                              ("B0", "T1B0", t0r["t0b0_informativeness"]["stability"]))},
        "base_shift_T1_from_T0": {c1: base_shift(U, sigma, bases[c1], R.arrays_of(t0_rows[(T.T0_OF[c1], "S", "base")])["xsec_flat"])
                                  for c1 in T.CELLS},
        "s3_option_b": {"source": STEP3_READ, "outcome": step3_read["outcome"]["outcome"],
                        "S3": step3_read["statistics"].get("S3"), "note": "policy sensitivity beside E1; no criterion"},
        "note": "on one pseudo-experiment a shift is not a bias (PILOT-FB §6)",
    }
    g4 = {"a": a, "b": b, "c": c}
    if failed:
        verdict = "INVALID"
    elif not g3b["informative"]:
        verdict = "UNINFORMATIVE"
    elif g3c["reading"] == "FAIL":
        verdict = "G3-FAIL"
    elif a["reading"] == "FAIL":
        verdict = "G4-FAIL-A"
    elif "INVALID" in (a["reading"], b["reading"], c["reading"]):
        verdict = "G4-INVALID"
    elif "FAIL" in (b["reading"], c["reading"]):
        verdict = "G4-FAIL-BC"
    else:
        verdict = "G4-PASS"
    route = {"INVALID": "the director rules (G3(a))", "UNINFORMATIVE": "the route stops; the director rules",
             "G3-FAIL": "C1 stops", "G4-FAIL-A": "C1 stops", "G4-INVALID": "the director rules",
             "G4-FAIL-BC": "C1 stops unless Joseph authorizes an exception; the director records his choice",
             "G4-PASS": "to G5"}[verdict]
    return {"verdict": verdict, "rc": 0 if verdict in READINGS else RC_STOP, "route": route, "checks": checks,
            "premise_failed": val["premise_failed"], "gates_invalid_by_premise": val["gates_invalid"],
            "credit": {k: credit.get(k) for k in ("source", "credited", "run", "in_place", "why", "seeds", "witness")},
            "g3": {"a": {"pass": not failed, "failed_checks": failed}, "b": g3b, "c": g3c},
            "g3_b0_reported_only": stab["T1B0"], "g4": g4, "functional_names": names,
            "b_bkg": {"T1R": xs["T1R"].tolist(), "T1B0": xs["T1B0"].tolist()}, "contrasts": contrasts}


# ------------------------------------------------------------------------------------------------------ the CLI
def run(a) -> int:
    if a.out.exists():
        print(f"refusing to overwrite {a.out}", file=sys.stderr)
        return RC_STOP
    repo = Path(a.repo)
    doc = {"schema": SCHEMA, "mode": "t1"}
    pins = {}

    def pinned(rel: str, sha256: str) -> dict:
        pins[rel] = sha256
        return R.read_pinned(repo, rel, sha256)

    try:
        raw = Path(a.manifest).read_bytes()
        man = json.loads(raw)
        raw0 = Path(a.t0_readout).read_bytes()
        t0r = json.loads(raw0)
        doc["manifest"] = {"path": M.norm(a.manifest), "sha256": M.sha256_bytes(raw)}
        doc["t0_readout"] = {"path": M.norm(a.t0_readout), "sha256": M.sha256_bytes(raw0)}
        t0m_path = (man.get("t0_manifest") or {}).get("path")
        raw_t0m = Path(t0m_path).read_bytes() if t0m_path else b"{}"
        if M.sha256_bytes(raw_t0m) != (man.get("t0_manifest") or {}).get("sha256"):
            raise Stop("the T0 manifest is not the file the T1 manifest paired with")
        t0_manifest = json.loads(raw_t0m)
        staged = R.readout_staged(repo, pinned)  # the entry records three roots: bank, detector_dir and ratios
        import estimator_stability_analyze as esa
        import s5e_analyze_candidate as sac
        contract = pinned(R.S5C_CONTRACT, R.S5C_CONTRACT_SHA256)
        pinned(R.H2_DEFINITION, R.H2_DEFINITION_SHA256)
        sigma = pinned(R.SIGMA_RECEIPT, esa.SIGMA_RECEIPT_SHA256)
        diag = pinned(R.DIAG_RECEIPT, R.DIAG_RECEIPT_SHA256)
        amendment = pinned(AMENDMENT3, AMENDMENT3_SHA256)
        step3 = pinned(STEP3_READ, STEP3_READ_SHA256)
        doc.update(t1(man, t0r, t0_manifest, staged, repo, esa, sac, contract, sigma, str(repo / R.H2_DEFINITION), diag,
                      amendment, step3, o3_want=o3_record(repo)))
    except (R.Stop, M.Refusal, M.Missing, OSError, ValueError, KeyError) as exc:
        doc.update(verdict="STOP", rc=RC_STOP, why=f"{type(exc).__name__}: {exc}")
    doc["pins"] = pins
    doc["code_sha256"] = {f.name: M.sha256_bytes(f.read_bytes())
                          for f in (Path(__file__).resolve(), Path(T.__file__).resolve(), Path(R.__file__).resolve(),
                                    Path(M.__file__).resolve())}
    doc["label"] = "step (iv) T1; C1's G3 and G4 on pseudo-data only; no data read; no estimator adopted"
    rc = doc.pop("rc")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(doc, indent=1, sort_keys=True, default=float) + "\n")
    failed = sorted(k for k, c in doc.get("checks", {}).items() if not c["pass"])
    print(json.dumps({"verdict": doc["verdict"], "route": doc.get("route"), "failed_checks": failed, "why": doc.get("why")}))
    return rc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("t1")
    s.add_argument("--manifest", required=True)
    s.add_argument("--t0-readout", required=True)
    s.add_argument("--repo", default=".")
    s.add_argument("--out", required=True, type=Path)
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
