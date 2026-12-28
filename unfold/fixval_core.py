#!/usr/bin/env python3
"""The KNOWN_ISSUES 113 fix validation: the core every writer's fix-validation mode shares (the director's rulings,
2026-12-12; ens-build's plan, ll5d-repin-fixed-20261212/PLAN.md).

At the fixed producer M' a replica divides by the central's completeness c instead of its own c_b. The training
inputs and the Poisson streams are untouched, so per fine cell xs_new == xs_ref * c_b / c (``ens_identity``). A
validation member therefore cannot run in either existing mode: reproduction's code guard refuses the fix's files, and
the reference-free mode would cite the very validation it is. This module holds the pieces of the third mode:

* ``read_fix_files``: the fix PR's declared files (basename -> sha256 at M'), pinned by digest, never typed;
* ``fix_code_guard``: every code digest a reference records must be the deploy's, EXCEPT the declared files, which must
  be the declared digests; the guard's file set is then the M' set;
* ``completeness`` / ``replica_weights``: c and c_b exactly as ``s5c_unfold.unfold`` forms comp (s5c_unfold.py:135-142),
  the replica's Poisson(1) factors drawn by the producer's own ``bootstrap_replica``;
* ``power``: the same identity on the OLD numbers must FAIL on most class-(a) cells, or c_b/c is trivial and the check
  cannot tell a fixed product from an unfixed one (ens-build, 2026-12-12);
* ``fixval_row``: one product against its v1 reference (identity on ``xsec_flat``; every other array bit for bit; the
  meta under rerun_check's rules, except the declared files' code digests, each checked reference -> M');
* ``check_fixval_doc`` / ``fix_samecode_guard``: C-SAMECODE for a reference-free member that cites a fix validation.

``ens_capture.py``, ``ensemble_common.py``, ``ensemble_data.py`` and the writers' wrappers are imported, never edited:
their digests are the wrapper digests every existing validation binds (the director, 2026-12-12).
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
_ENS = _HERE
for _p in (_HERE, _ENS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import ens_capture as cap  # noqa: E402
import ens_identity  # noqa: E402
import ensemble_common as ec  # noqa: E402

MODE = "fix-validation"
SCHEMA_FIX_FILES = "ensemble-fix-files/1"
SCHEMA_FIXVAL = "ensemble-fixval/1"
#: the runtime power check: the identity applied to the unfixed numbers must fail on at least this fraction of the
#: class-(a) cells (ens-build, 2026-12-12; the measured median |c_b/c - 1| is about 3.3%)
POWER_MIN_FRAC = 0.5
_HEX40 = re.compile(r"[0-9a-f]{40}")
_HEX64 = re.compile(r"[0-9a-f]{64}")
#: A3 §6's relocation verdict, the one DECISION-20261210 item 1 binds (LR, 2026-12-12): a fixval row that compared
#: the products' pins pair is citable only under THIS verdict, verified by THIS checker's ``verify-verdict``.
A3_DIR = "docs/orchestration/state/measurement-paper/5d-community-20261024/a3-relocation-20261209"
A3_CHECKER = A3_DIR + "/a3_relocation_check.py"
A3_CHECKER_SHA256 = "88821d3e9573ef5b990920b9041dd7229c68562f71389b504380289f7a95dd46"
A3_VERDICT = A3_DIR + "/run-20261209T031916Z/verdict.json"
A3_VERDICT_SHA256 = "97b65506a28897b9ba911278b1ae8c8be50e57c5ec2c7c5e6768af94981566e2"
WRAPPER_ROOT = _HERE.parents[0]
_BASENAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.py")


def fixval_code_digests() -> dict:
    """sha256 of this mode's own files, recorded beside the wrapper's code_sha256 and compared by C-SAMECODE."""
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (_HERE / n for n in ("ens_data_fix.py", "ens_identity.py", "fixval_core.py"))}


# ------------------------------------------------------------------------------------------------ the fix's files

def read_fix_files(path, expect_sha256: str) -> dict:
    """The fix PR's declared files: ``{"schema": "ensemble-fix-files/1", "pr": N, "head": "<40 hex>", "files":
    {"<basename>.py": "<sha256 at M'>", ...}}``, read once from the pinned bytes. Anything else refuses."""
    if not (isinstance(expect_sha256, str) and _HEX64.fullmatch(expect_sha256)):
        raise ec.Refused("the fix's declared files: --expect-fix-files-sha256 is not a sha256")
    try:
        doc = ec._strict_json(cap._pinned(path, expect_sha256, "the fix's declared files"))
    except (OSError, ValueError, ec.Refused) as exc:
        raise ec.Refused(f"the fix's declared files: {type(exc).__name__}: {exc}") from None
    if not isinstance(doc, dict) or set(doc) != {"schema", "pr", "head", "files"} or \
            doc["schema"] != SCHEMA_FIX_FILES:
        raise ec.Refused(f"the fix's declared files are not exactly an {SCHEMA_FIX_FILES} record")
    pr, head, files = doc["pr"], doc["head"], doc["files"]
    if not (type(pr) is int and pr > 0) or not (isinstance(head, str) and _HEX40.fullmatch(head)):
        raise ec.Refused("the fix's declared files: pr is not a positive integer or head is not a 40-hex commit")
    if not isinstance(files, dict) or not files:
        raise ec.Refused("the fix's declared files name no file")
    for name, sha in files.items():
        if not (isinstance(name, str) and _BASENAME.fullmatch(name)) or not (isinstance(sha, str)
                                                                             and _HEX64.fullmatch(sha)):
            raise ec.Refused(f"the fix's declared files: {name!r} -> {sha!r} is not a .py basename and a sha256")
    return {"path": str(Path(path).resolve()), "sha256": expect_sha256, "pr": pr, "head": head, "files": dict(files)}


def fix_code_guard(references: list, deploy_root, fix: dict) -> dict:
    """Before any unfold: each declared file is tracked exactly once in the deploy and has its declared digest; every
    other FILE digest a reference's meta records in ``code_sha256`` is the deploy's tracked file of that basename (as
    ``ens_capture.code_guard``). At least one recorded file must differ from its reference (else the run is a
    reproduction and belongs in that mode). Each row's ``files`` is the M' set (the declared digests in place of the
    reference's), which C-SAMECODE compares to a later deploy. Refuses on any failure."""
    if not references:
        raise ec.Refused("fix validation: no --code-reference (the member's v1 product)")
    if deploy_root is None:
        raise ec.Refused("fix validation: no producer checkout given (--producer-repo)")
    deploy_root = Path(deploy_root)
    names = cap._tracked_by_basename(deploy_root)
    declared = fix["files"]
    deploy = {}
    for base, want in sorted(declared.items()):
        hits = names.get(base, [])
        if len(hits) != 1:
            raise ec.Refused(f"fix validation: the declared file {base} is tracked {len(hits)} times in the deploy")
        have = hashlib.sha256((deploy_root / hits[0]).read_bytes()).hexdigest()
        if have != want:
            raise ec.Refused(f"fix validation: the deploy's {hits[0]} is {have}, not the fix's declared {want}")
        deploy[base] = hits[0]
    rows = []
    for ref in references:
        _, arr = ec.read_npz_hashed(ref)
        record = json.loads(str(arr["meta"])).get("code_sha256") or {}
        files = {k: v for k, v in record.items() if isinstance(v, str) and _HEX64.fullmatch(v)}
        if not files:
            raise ec.Refused(f"fix validation: {Path(ref).name} records no code digest")
        effective, delta, bad = {}, {}, {}
        for key, want in sorted(files.items()):
            base = key.rsplit(":", 1)[-1]
            if base in declared:
                effective[key] = declared[base]
                if declared[base] != want:
                    delta[key] = {"reference": want, "fix": declared[base]}
                continue
            hits = names.get(base, [])
            if len(hits) != 1:
                bad[key] = {"want": want, "why": f"{len(hits)} tracked files named {base}"}
                continue
            have = hashlib.sha256((deploy_root / hits[0]).read_bytes()).hexdigest()
            if have != want:
                bad[key] = {"want": want, "have": have, "file": hits[0]}
            effective[key] = want
        if bad:
            raise ec.Refused("fix validation: a file outside the fix's declared list differs from the reference: "
                             + json.dumps(bad)[:2000])
        if not delta:
            raise ec.Refused(f"fix validation: no declared file differs from {Path(ref).name}'s record: this is a "
                             "reproduction (use that mode)")
        recorded = {k.rsplit(":", 1)[-1] for k in files}
        rows.append({"reference": Path(ref).name, "pass": True, "n_files": len(files), "files": effective,
                     "reference_files": files, "fix_delta": delta,
                     "declared_unrecorded": sorted(set(declared) - recorded)})
    return {"pass": True, "mode": MODE, "rows": rows,
            "fix": {k: fix[k] for k in ("path", "sha256", "pr", "head", "files")}, "deploy_paths": deploy}


# ------------------------------------------------------------------------------------------------ c, c_b and power

def completeness(mcgen, pass_truth, w_truth, denom_nd, edges) -> np.ndarray:
    """comp as ``s5c_unfold.unfold`` forms it (s5c_unfold.py:135-142), the mask used as given, flattened in C order
    as the products' ``xsec_flat`` is."""
    m = pass_truth
    samp = np.column_stack([mcgen[m, i] for i in range(mcgen.shape[1])])
    ofin, _ = np.histogramdd(samp, bins=edges, weights=w_truth[m])
    dn = denom_nd
    comp = np.zeros_like(ofin)
    nz = dn > 0
    comp[nz] = ofin[nz] / dn[nz]
    return comp.ravel(order="C")


def replica_weights(bootstrap_replica, w_truth: np.ndarray, b: int) -> np.ndarray:
    """The replica's MC truth weights, w_truth * pm, with pm drawn by the producer's own ``bootstrap_replica`` at b on
    a stub whose w_truth is ones (so its output IS pm; the MC stream depends only on b and the row count)."""
    w_truth = np.asarray(w_truth)
    n = w_truth.shape[0]
    stub = {"obs_counts": np.zeros(0), "w_truth": np.ones(n), "w_reco": np.ones(n), "tmpl_w": np.zeros(0)}
    pm = np.asarray(bootstrap_replica(stub, b)["w_truth"])
    if pm.shape != (n,) or not np.all(np.isfinite(pm)) or np.any(pm < 0) or np.any(pm != np.round(pm)):
        raise ec.Refused("the producer's bootstrap_replica did not return one Poisson count per MC row")
    return w_truth * pm


def power(xs_ref, c_b, c) -> dict:
    """The identity applied to the OLD numbers (xs_new := xs_ref) must FAIL on at least POWER_MIN_FRAC of the
    class-(a) cells; otherwise c_b/c is trivial (a dropped stream, the same weights twice) and an unfixed M' would pass.
    Never raises on a failed identity: a record with ``pass``."""
    rec = ens_identity.check(xs_ref, xs_ref, c_b, c)
    c_b, c = np.asarray(c_b, np.float64), np.asarray(c, np.float64)
    a = (c_b > 0) & (c > 0)
    r = np.abs(c_b[a] / c[a] - 1.0)
    n_a, fail = int(rec["n_a"]), int(rec["fail_a"])
    return {"n_a": n_a, "fail_a_unfixed": fail, "frac_fail_unfixed": fail / n_a if n_a else 0.0,
            "min_frac": POWER_MIN_FRAC, "median_abs_ratio_minus_1": float(np.median(r)) if r.size else 0.0,
            "pass": bool(n_a > 0 and fail >= POWER_MIN_FRAC * n_a)}


#: KNOWN_ISSUES 113 (b2): s5e_trace.unf_inputs copies a fixed key list and drops a replica's COMP_KEY, and the fixed
#: s5c_unfold.unfold refuses a registered replica w_truth that arrives without it. Every wrapper runs the producer
#: inside the fix's own swap, ``s5c_unfold.completeness_forwarding()``.
FORWARDING = "s5c_unfold.completeness_forwarding"


@contextmanager
def forwarding(mods: dict):
    """The fix's swap of ``s5e_trace.unf_inputs`` for a forwarding one, for the duration of the writer's run; refused
    when the producer's s5c_unfold has none (not the fixed code), when it swaps nothing, or when it does not restore."""
    trace, cm = mods["s5e_trace"], getattr(mods["s5c_unfold"], "completeness_forwarding", None)
    if not callable(cm):
        raise ec.Refused("the producer's s5c_unfold has no completeness_forwarding: not the KNOWN_ISSUES 113 fix")
    before = trace.unf_inputs
    with cm():
        if trace.unf_inputs is before:
            raise ec.Refused(f"{FORWARDING}() left s5e_trace.unf_inputs in place: no forwarding installed (the "
                             f"writer's scope must be the outermost: an open scope does not re-wrap)")
        yield
    if trace.unf_inputs is not before:
        raise ec.Refused(f"{FORWARDING}() did not restore s5e_trace.unf_inputs")


def verify_relocation(checker, checker_sha256: str, verdict, verdict_sha256: str, old: str, new: str) -> dict:
    """A3 §6: the relocation verdict is PASS only from the checker's ``verify-verdict`` (rc 0, one line PASS), run as
    the launch driver runs it (run_ll5d_launch.py relocation()); the checker's bytes are hashed against their pin
    first. Never raises on a FAIL verdict: a record with ``verdict``."""
    checker, verdict = Path(checker), Path(verdict)
    for v, what in ((checker_sha256, "checker"), (verdict_sha256, "verdict"), (old, "old pins"), (new, "new pins")):
        if not (isinstance(v, str) and _HEX64.fullmatch(v)):
            raise ec.Refused(f"the relocation {what} sha256 {v!r} is not a full sha256")
    have = hashlib.sha256(checker.read_bytes()).hexdigest()
    if have != checker_sha256:
        raise ec.Refused(f"the relocation checker {checker} is {have}, not the pinned {checker_sha256}")
    argv = [sys.executable, "-I", "-B", str(checker), "verify-verdict", "--verdict", str(verdict),
            "--verdict-sha256", verdict_sha256, "--old-pins-sha256", old, "--new-pins-sha256", new]
    r = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    return {"checker": {"path": str(checker), "sha256": checker_sha256},
            "verdict_file": {"path": str(verdict), "sha256": verdict_sha256}, "pins_pair": [old, new],
            "rc": r.returncode, "stdout": r.stdout[-2000:], "stderr": r.stderr[-2000:],
            "verdict": "PASS" if r.returncode == 0 and r.stdout.splitlines() == ["PASS"] else "FAIL"}


def check_bound_relocation(rel) -> list:
    """The guard's side of a cited pins pair: the doc's relocation record names the bound checker and verdict
    (A3_CHECKER_SHA256, A3_VERDICT_SHA256) and says PASS; the committed files under WRAPPER_ROOT are re-hashed and
    ``verify-verdict`` is RE-RUN on them with the doc's pair. Returns that pair."""
    if not isinstance(rel, dict) or not isinstance(rel.get("checker"), dict) or \
            not isinstance(rel.get("verdict_file"), dict):
        raise ec.Refused("C-SAMECODE: a fixval row compared a pins pair, but the record binds no relocation verdict")
    pair = rel.get("pins_pair")
    if rel["checker"].get("sha256") != A3_CHECKER_SHA256 or rel["verdict_file"].get("sha256") != A3_VERDICT_SHA256 \
            or rel.get("verdict") != "PASS" or not (isinstance(pair, list) and len(pair) == 2):
        raise ec.Refused("C-SAMECODE: the fixval record's relocation verdict is not the bound A3 verdict "
                         f"{A3_VERDICT_SHA256[:12]} with a PASS from the bound checker")
    again = verify_relocation(WRAPPER_ROOT / A3_CHECKER, A3_CHECKER_SHA256, WRAPPER_ROOT / A3_VERDICT,
                              A3_VERDICT_SHA256, *pair)
    if again["verdict"] != "PASS":
        raise ec.Refused(f"C-SAMECODE: verify-verdict re-run on the committed A3 verdict does not pass for the pair "
                         f"{pair}: {again['stdout'].strip()[-300:]}")
    return pair


# ------------------------------------------------------------------------------------------------ one product

def _meta_code_normalized(r_meta: dict, s_meta: dict, fix: dict) -> dict:
    """The declared files' code digests: on the reference side what the reference recorded, on the remade side the
    fix's declared digest; both then set to the reference's so the strict meta comparison sees the rest."""
    declared = fix["files"]
    rc, sc = r_meta.get("code_sha256"), s_meta.get("code_sha256")
    if not isinstance(rc, dict) or not isinstance(sc, dict):
        raise ec.Refused("a product's meta records no code_sha256 map")
    out, ok = {}, True
    for key in sorted(set(rc) | set(sc)):
        base = key.rsplit(":", 1)[-1] if isinstance(key, str) else key
        if base not in declared:
            continue
        good = key in rc and key in sc and rc[key] == declared[base] and isinstance(sc[key], str) \
            and _HEX64.fullmatch(sc[key]) is not None
        out[key] = {"reference": sc.get(key), "remade": rc.get(key), "declared": declared[base], "pass": bool(good)}
        ok &= bool(good)
        if key in rc and key in sc:
            rc[key] = sc[key]
    if not out:
        ok = False
    return {"pass": bool(ok), "files": out}


def fixval_row(remade, saved, saved_sha256: str, fix: dict, c, c_b, *, pins_pair=None,
               relocation_verdict=None, log=print) -> dict:
    """One remade product against its v1 reference (its bytes pinned by the manifest's sha256): ``fixval_compare`` on
    the two files' arrays. Returns a row with ``pass``."""
    s_sha, s_arr = ec.read_npz_hashed(saved)
    if s_sha != saved_sha256:
        raise ec.Refused(f"{Path(saved).name}: sha256 {s_sha} is not the manifest's {saved_sha256}")
    r_sha, r_arr = ec.read_npz_hashed(remade)
    row = fixval_compare(r_arr, s_arr, Path(remade).name, fix, c, c_b, pins_pair=pins_pair,
                         relocation_verdict=relocation_verdict, log=log)
    return {**row, "saved_sha256": s_sha, "remade_sha256": r_sha}


def fixval_compare(r_arr: dict, s_arr: dict, name: str, fix: dict, c, c_b, *, pins_pair=None, relocation_verdict=None,
                   log=print) -> dict:
    """A remade product's arrays against its v1 reference's: ``ens_identity.check`` on ``xsec_flat`` (both dtypes
    printed first) and the runtime power check; every other array bit for bit and the meta under
    ``ens_capture.rerun_check``'s rules (PER_RUN removed; A3's per-run symmetry and bound pins pair), except the declared
    files' code digests (reference -> declared). Returns a row with ``pass``."""
    if "xsec_flat" not in r_arr or "xsec_flat" not in s_arr:
        raise ec.Refused(f"{name}: no xsec_flat on both sides")
    xs_new, xs_ref = r_arr["xsec_flat"], s_arr["xsec_flat"]
    log(json.dumps({"fixval": name, "xsec_flat_dtype": {"remade": str(xs_new.dtype),
                                                         "reference": str(xs_ref.dtype)}}), flush=True)
    try:
        identity = ens_identity.check(xs_new, xs_ref, c_b, c)
        pw = power(xs_ref, c_b, c)
    except ens_identity.IdentityRefused as exc:
        raise ec.Refused(f"{name}: identity refused: {exc}") from None
    r_meta, s_meta = json.loads(str(r_arr["meta"])), json.loads(str(s_arr["meta"]))
    code = _meta_code_normalized(r_meta, s_meta, fix)
    a3 = {}
    one_sided = [f for f in ec.PER_RUN if cap._has_dotted(r_meta, f) != cap._has_dotted(s_meta, f)]
    a3["per_run_symmetric"] = {"one_sided": one_sided, "pass": not one_sided}
    if pins_pair is not None:
        old, new = pins_pair
        if not (cap._hex64(old) and cap._hex64(new) and old != new):
            raise ec.Refused(f"the bound pins pair is not two distinct full sha256s: {pins_pair!r}")
        got = {"saved": s_meta.get("pins_sha256"), "remade": r_meta.get("pins_sha256")}
        a3["pins_pair"] = {**got, "relocation_verdict": relocation_verdict,
                           "pass": got["saved"] == old and got["remade"] == new and relocation_verdict == "PASS"}
        s_meta.pop("pins_sha256", None)
        r_meta.pop("pins_sha256", None)
    rest_r = {k: v for k, v in r_arr.items() if k != "xsec_flat"}
    rest_s = {k: v for k, v in s_arr.items() if k != "xsec_flat"}
    rest_r["meta"], rest_s["meta"] = np.array(json.dumps(r_meta)), np.array(json.dumps(s_meta))
    rest = ec.check_rerun(rest_r, rest_s)
    ok = bool(identity["passes"] and pw["pass"] and code["pass"] and rest["pass"]
              and all(v["pass"] for v in a3.values()))
    return {"product": name, "pass": ok, "identity": identity, "power": pw, "code_delta": code, "rest": rest, "a3": a3}


def fixval_doc(rows: list, member_set: dict, fix: dict, extra: dict | None = None) -> dict:
    """The ``ensemble-fixval/1`` record a reference-free member cites as ``--validation-rerun``."""
    return {"schema": SCHEMA_FIXVAL, "pass": bool(rows and all(r["pass"] for r in rows) and not member_set["missing"]
                                                 and not member_set["extra"]),
            "n_checked": len(rows), "member_set": member_set, "rows": rows,
            "fix": {k: fix[k] for k in ("sha256", "pr", "head", "files")}, "fixval_code_sha256": fixval_code_digests(),
            **(extra or {})}


# ------------------------------------------------------------------------------------------------ C-SAMECODE

def check_fixval_doc(path, expect_sha256: str, run: dict, marker: dict | None, klass: str | None) -> dict:
    """``ens_capture.validation_rerun`` for a fix validation: the pinned ``ensemble-fixval/1`` record PASSES, names
    exactly the validation's products once each, each row passes with a passing identity and power check, binds the
    validation's product (remade_sha256) and the pinned 135 release manifest's reference (saved_sha256), accepted no
    pins relocation on the caller's word, and was made under the validation run's own declared files."""
    doc = ec._strict_json(cap._pinned(path, expect_sha256, "the validation's fixval-check"))
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA_FIXVAL or doc.get("pass") is not True:
        raise ec.Refused(f"C-SAMECODE: the validation's fixval-check is not a PASS {SCHEMA_FIXVAL}")
    ms = doc.get("member_set")
    if not isinstance(ms, dict) or ms.get("missing") != [] or ms.get("extra") != []:
        raise ec.Refused("C-SAMECODE: the validation's fixval-check has missing or extra members")
    fix_run = run.get("fix") if isinstance(run.get("fix"), dict) else {}
    fix_doc = doc.get("fix") if isinstance(doc.get("fix"), dict) else {}
    if not fix_run or any(fix_doc.get(k) != fix_run.get(k) for k in ("sha256", "pr", "head", "files")):
        raise ec.Refused("C-SAMECODE: the validation's fixval-check was made under other declared files than its run")
    side = [r for r in run.get("side_files") or () if isinstance(r, dict)]
    written = {r.get("product"): r.get("product_sha256") for r in side}
    comp = run.get("complete") if isinstance(run.get("complete"), dict) else {}
    crow = [r for r in comp.get("rows") or () if isinstance(r, dict)]
    done = {r.get("product") for r in crow}
    rows = doc.get("rows")
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        raise ec.Refused("C-SAMECODE: the validation's fixval-check has no rows")
    if len(written) != len(side) or len(done) != len(crow):
        raise ec.Refused("C-SAMECODE: the validation's run record names a product twice")
    if comp.get("pass") is not True or not all(r.get("pass") is True for r in crow):
        raise ec.Refused("C-SAMECODE: the validation's complete() did not pass every product")
    names = [r.get("product") for r in rows]
    if len(set(names)) != len(names) or set(names) != set(written) or set(names) != done:
        raise ec.Refused("C-SAMECODE: the validation's fixval-check rows are not exactly the validation's products")
    if marker is not None:
        listed = {k: v for k, v in (marker.get("products") or {}).items()
                  if isinstance(k, str) and not k.startswith(f"{cap.SIDE_DIR}/")}
        if listed != written:
            raise ec.Refused("C-SAMECODE: the validation's marker lists other products or digests than its run record")
    saved = cap.release_products()
    classes = cap.release_products(classes=True)
    bound = None
    for r in rows:
        name = r["product"]
        digests = (r.get("remade_sha256"), written[name], r.get("saved_sha256"), saved.get(name))
        ident = r.get("identity") if isinstance(r.get("identity"), dict) else {}
        pw = r.get("power") if isinstance(r.get("power"), dict) else {}
        if r.get("pass") is not True or ident.get("passes") is not True or pw.get("pass") is not True \
                or not all(cap._hex64(d) for d in digests) or digests[0] != digests[1] or digests[2] != digests[3]:
            raise ec.Refused(f"C-SAMECODE: the validation's fixval-check row {name} is not a PASS of the validation's "
                             "product against its saved 135 reference")
        a3 = r.get("a3")
        if not isinstance(a3, dict):
            raise ec.Refused(f"C-SAMECODE: the fixval-check row {name} has no comparator record")
        if "pins_pair" in a3:
            pp = a3["pins_pair"] if isinstance(a3["pins_pair"], dict) else {}
            if bound is None:
                bound = check_bound_relocation(doc.get("relocation"))
            if pp.get("pass") is not True or pp.get("relocation_verdict") != "PASS" or \
                    [pp.get("saved"), pp.get("remade")] != bound:
                raise ec.Refused(f"C-SAMECODE: the fixval-check row {name} accepted a pins relocation on the caller's "
                                 f"word: its pins pair is not the bound A3 verdict's {bound}")
        if klass is not None and klass not in classes.get(name, ()):
            raise ec.Refused(f"C-SAMECODE: {name} is not a {klass!r} product of the release manifest")
    return {"path": str(Path(path).resolve()), "sha256": expect_sha256, "n_rows": len(rows), "products": sorted(names),
            "relocation_pins_pair": bound}


def fix_samecode_guard(validation, expect_sha256: str, deploy_root, code_sha256: dict, *, writer: str, role: str,
                       klass: str, rerun: tuple | None = None) -> dict:
    """C-SAMECODE for a reference-free member whose class validation is a FIX validation: the validation's done chain;
    its run is a PASS, mode fix-validation, DEF 135, this writer, role and class, this wrapper set (``code_sha256``)
    and this fix-validation code (``fixval_code_digests``); its code guard is a fix guard with ONE producer file set
    (the M' set), and that set is this deploy's tracked files; then its fixval-check (``check_fixval_doc``), whose rows
    are exactly the references the guard read."""
    marker, run = ec.done_chain(Path(validation), expect_sha256, cap.SCHEMA_DONE)
    guard = run.get("code_guard") if isinstance(run.get("code_guard"), dict) else {}
    if not isinstance(guard.get("rows"), list) or not guard["rows"] or \
            not all(isinstance(r, dict) for r in guard["rows"]):
        raise ec.Refused("C-SAMECODE: the validation's code guard has no rows")
    checks = {"verdict": run.get("verdict") == "PASS", "mode": run.get("mode") == MODE,
              "definition": run.get("definition") == "135", "writer": run.get("writer") == writer,
              "role": run.get("role") == role, "class": run.get("class") == klass,
              "wrapper code": run.get("code_sha256") == code_sha256,
              "fix-validation code": run.get("fixval_code_sha256") == fixval_code_digests(),
              "code guard": guard.get("pass") is True and guard.get("mode") == MODE,
              "declared files": isinstance(run.get("fix"), dict) and guard.get("fix") == run.get("fix")}
    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise ec.Refused(f"C-SAMECODE: the validation's {', '.join(failed)} is not this run's")
    sets = {json.dumps(r.get("files"), sort_keys=True) for r in guard["rows"]}
    files = json.loads(next(iter(sets))) if len(sets) == 1 else None
    if not isinstance(files, dict) or not files or not all(_HEX64.fullmatch(str(v)) for v in files.values()):
        raise ec.Refused(f"C-SAMECODE: the validation's code guard names {len(sets)} producer file sets, not one")
    names = cap._tracked_by_basename(Path(deploy_root))
    bad = {}
    for key, want in sorted(files.items()):
        hits = names.get(key.rsplit(":", 1)[-1], [])
        have = hashlib.sha256((Path(deploy_root) / hits[0]).read_bytes()).hexdigest() if len(hits) == 1 else None
        if have != want:
            bad[key] = {"want": want, "have": have, "n_tracked": len(hits)}
    if bad:
        raise ec.Refused(f"C-SAMECODE: the deploy is not the validation's M' code set: {json.dumps(bad)[:2000]}")
    if rerun is None:
        raise ec.Refused("C-SAMECODE: no fixval-check of the validation (--validation-rerun)")
    checked = check_fixval_doc(rerun[0], rerun[1], run, marker, klass)
    refs = [r.get("reference") for r in guard["rows"]]
    if len(set(refs)) != len(refs) or set(refs) != set(checked["products"]):
        raise ec.Refused("C-SAMECODE: the validation's code guard was read from other references than the products "
                         "its fixval-check compared")
    return {"pass": True, "validation": {"done": str(Path(validation).resolve()), "sha256": expect_sha256},
            "rerun": checked, "files": files, "kind": MODE}
