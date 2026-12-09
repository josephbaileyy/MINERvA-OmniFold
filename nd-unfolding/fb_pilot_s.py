#!/usr/bin/env python3
"""PILOT-FB-S: PILOT-FB with each edge's quantile target taken from the role's simulation rows (fix study step (iii)).

Governing text: docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/
FIX-STUDY-DECLARATION.md rev 1.1 §3 (bound by DECISION-20261209f), mapped onto PILOT-FB's code by step3/
STEP3-INTERFACE-SPEC.md. The base is PILOT-FB as bound (declaration rev 3 at 522ac0b6, code at 378f0bed); no bound file
is edited.

    fb_pilot_s.py prep --edges-out DIR -- <s5p_numerics.py arguments, --pairs=-:->
    fb_pilot_s.py run --set E1|E2|E3 --edges DIR -- <s5p_numerics.py arguments, one pair>

The arguments are fb_pilot_probe.py's; this module checks O3 (the LightGBM version), then runs ``fb_pilot_probe.main``
with these rebindings, each a name the bound code resolves at call time:

* ``fb_pilot_probe.install``: wraps the bound install. Prep and run both rebind ``fb_pilot_probe.role_matrices`` (the
  bound function, unchanged, plus a record of each role's reference population P and its row classes) and
  ``fb_pilot_probe.check_namespace`` (the bound check, unchanged, plus a record of the checked arguments).
* prep only: ``fb_pilot_edges.place`` becomes ``place_s`` with the role's P, and ``fb_pilot_edges.build_edges`` the
  bound build plus D-STRAD's prep count and INDEX.json's additional fields.
* run only: ``omnifold_nn_core.make_estimators``, ``s5n_pseudo.recorded_classifier`` and ``s5n_pseudo.write_product``
  sit under the bound probe's own wrappers. They record z for every forced fit and add the ``pfb_s`` witness block to
  each product's meta.

§3.1's rule: placement (PILOT-FB §3 rule 6: B_k and N) reads only P. Rules 1-2, z (rule 3), the admissible gaps
(rule 5), rule 7's JSON, G0, G2, G3 and identity stay PILOT-FB's, on the full populations.

INDEX.json keeps PILOT-FB's schema "pfb-edges/1", so the bound analysis reads it unchanged, and records the variant in
"variant": "pfb-s-edges/1" with "placement": "simulation" (the compute-director's ruling on the step (iii) interface,
2026-12-09). fb_pilot_s_analyze.py refuses an INDEX without that variant.

MEASURES: the edges a simulation-placed policy places, and the witnesses of §3.2-§3.5. CANNOT AUTHORIZE: a reading.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import fb_pilot_edges as E  # noqa: E402
import fb_pilot_gates as G  # noqa: E402
import fb_pilot_probe as P  # noqa: E402
import omnifold_nn_core as onc  # noqa: E402
import s5n_pseudo  # noqa: E402

SCHEMA = "pfb-edges/1"  # PILOT-FB's INDEX schema, which fb_pilot_analyze.edges_problems requires
VARIANT = "pfb-s-edges/1"
PLACEMENT = "simulation"
WITNESS_SCHEMA = "pfb-s-witness/1"
BASE_CODE = "378f0bed"
BOUND_IMPORTS = (E, G, P)
O3_RECEIPT = (_ND.parent / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/"
              "rounding-stability-20261106/pilot-fb/code7/tests_lightgbm.txt")
REFERENCE_RULE = {
    "ref": "the template rows tmpl[tmpl_w > 0]: the trailing n_t rows of s5n_pseudo.signed_sample(exp)[0]",
    "clf1": "MCreco[pass_truth][pass_reco]: the fit column's leading rows, before the measured rows",
    "reg": "MCgen[pass_truth][pass_reco]: the whole fit column (P = F)",
    "clf2": "MCgen[pass_truth] twice: the whole fit column (P = F)",
}
_WHAT = re.compile(r"^(E[1-3])/(clf1|reg|clf2|ref)/feature ([0-4])$")


class Refusal(P.Refusal):
    """A refusal of this module; fb_pilot_probe.main reports it (exit 5) as it reports its own."""


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ------------------------------------------------------------------------------------------------- §3.1 placement


def place_s(F: np.ndarray, Pr: np.ndarray, U: np.ndarray, max_bin: int, offset: float, what: str = "") -> dict:
    """fb_pilot_edges.place with B_k = #(P <= u_k) and N = |P|; rules 1-3 and 5 on F and U through the bound helpers.
    With P = F the result equals place's, field by field."""
    F = np.asarray(F, np.float64)
    E.check_policy(F, U, what)
    Pr = np.asarray(Pr, np.float64)
    if Pr.size == 0:
        raise E.Infeasible(f"{what}: the reference population is empty")
    zb = E.zero_bounds(F)
    n = int(max_bin) - len(zb) - 1
    lower, edges = E.admissible_gaps(U)
    if lower.size < n:
        raise E.Infeasible(f"{what}: {lower.size} admissible gaps for {n} edges")
    Ps = np.sort(Pr)
    N = Ps.size
    B = np.searchsorted(Ps, lower, side="right").astype(np.float64)  # #(P <= u_k), non-decreasing in k
    chosen = []
    prev = -1
    for i in range(1, n + 1):
        t = (i + offset) / (n + 1) * N
        k = int(np.argmin(np.abs(B - t)))  # the lowest k among tied distances (numpy.argmin returns the first)
        if k <= prev:
            k = prev + 1
        if k >= B.size:
            raise E.Infeasible(f"{what}: the next-gap walk ran out of admissible gaps at edge {i} of {n}")
        chosen.append(k)
        prev = k
    out_edges = [float(edges[k]) for k in chosen]
    intended = sorted(zb + out_edges + [float("inf")])
    if len(intended) != int(max_bin):
        raise E.Infeasible(f"{what}: the intended list has {len(intended)} bounds, not max_bin {max_bin}")
    return {"z": len(zb), "n": n, "zero_bounds": zb, "edges": out_edges, "admissible": int(lower.size),
            "intended": intended}


def references(exp: dict, mats: dict) -> dict:
    """{role: {"P": rows, "sim_fit": bool mask over the fit rows, ...}} for role_matrices(exp)'s output mats. P is a
    slice of the role's fit matrix (a sub-multiset of F by construction), checked against its source in exp."""
    _, _, n_o, n_t = s5n_pseudo.signed_sample(exp)
    pt = np.asarray(exp["pass_truth"], bool)
    pr = np.asarray(exp["pass_reco"], bool)[pt]
    out = {}
    for r in E.ROLES:
        fit = np.asarray(mats[r][0])
        mask = np.zeros(fit.shape[0], bool)
        if r == "ref":
            if fit.shape[0] != n_o + n_t:
                raise Refusal(f"ref: the fit has {fit.shape[0]} rows, not n_o + n_t = {n_o + n_t}")
            mask[n_o:] = True
            src = np.asarray(exp["tmpl"])[np.asarray(exp["tmpl_w"]) > 0]
        elif r == "clf1":
            n_mc = int(pr.sum())
            mask[:n_mc] = True
            src = np.asarray(exp["MCreco"])[pt][pr]
        elif r == "reg":
            mask[:] = True
            src = np.asarray(exp["MCgen"])[pt][pr]
        else:
            mask[:] = True
            g = np.asarray(exp["MCgen"])[pt]
            src = np.concatenate([g, g])
        Pr = fit[mask]
        if Pr.shape != np.shape(src) or not np.array_equal(Pr.astype(np.float64), np.asarray(src, np.float64)):
            raise Refusal(f"{r}: the reference rows of the fit are not {REFERENCE_RULE[r]}")
        out[r] = {"P": Pr, "sim_fit": mask, "n_o": n_o, "n_t": n_t}
    return out


def reference_record(r: str, ref: dict) -> dict:
    """INDEX.json's per-(set, role) "reference" field."""
    Pr = np.ascontiguousarray(np.asarray(ref["P"], np.float64))
    rec = {"rule": REFERENCE_RULE[r], "n_rows": int(Pr.shape[0]), "sha256_float64": sha256_bytes(Pr.tobytes())}
    if r == "ref":
        rec.update(n_o=int(ref["n_o"]), n_t=int(ref["n_t"]))
    return rec


# ------------------------------------------------------------------------------------------------- §3.3 D-STRAD


def straddles(values: np.ndarray, intended: np.ndarray) -> np.ndarray:
    """Whether each value's closed envelope [u - s(u)/2, u + s(u)/2] (the bound half_step) holds an intended bound."""
    u = np.asarray(values, np.float64)
    L = np.asarray(intended, np.float64)
    h = E.half_step(u)
    i = np.searchsorted(L, u - h, side="left")
    hit = np.zeros(u.shape, bool)
    ok = i < L.size
    hit[ok] = L[i[ok]] <= (u + h)[ok]
    return hit


def potential(fit: np.ndarray, scored, sim_fit: np.ndarray, intended: list) -> list:
    """D-STRAD's potential straddlers per feature, over the rows of U = fit then scored: {"simulation", "observed"}.
    A scored row is a simulation row (every role's scored matrix is unfolding MC)."""
    fit = np.asarray(fit, np.float64)
    sim = np.asarray(sim_fit, bool)
    out = []
    for f in range(fit.shape[1]):
        hf = straddles(fit[:, f], intended[f])
        n_sim = int(hf[sim].sum())
        if scored is not None:
            n_sim += int(straddles(np.asarray(scored, np.float64)[:, f], intended[f]).sum())
        out.append({"simulation": n_sim, "observed": int(hf[~sim].sum())})
    return out


def realized(received: dict, base: dict, intended: dict, sim_fit: dict) -> dict:
    """D-STRAD's realized crossings: G2's per-row comparison (fb_pilot_gates.g2's rule), split by row class."""
    out = {}
    for r, (fit, scored) in received.items():
        bf, bs = base[r]
        rec = {}
        for name, a, b in (("fit", fit, bf), ("scored", scored, bs)):
            if a is None and b is None:
                continue
            if a is None or b is None or np.shape(a) != np.shape(b):
                rec[name] = "row sets differ"
                continue
            d = G.intended_index(a, intended[r]) != G.intended_index(b, intended[r])
            sim = sim_fit[r] if name == "fit" else np.ones(d.shape[0], bool)
            rec[name] = {"simulation": d[sim].sum(axis=0).astype(int).tolist(),
                         "observed": d[~sim].sum(axis=0).astype(int).tolist()}
        out[r] = rec
    return out


# ------------------------------------------------------------------------------------------------- §3.5 O3


def recorded_lightgbm(receipt: Path = O3_RECEIPT) -> str:
    """The LightGBM version of PILOT-FB's G3 tests, from the committed receipt's header (and its exit 0)."""
    text = Path(receipt).read_text()
    m = re.search(r"^# clean clone, .*?\blightgbm ([0-9][0-9A-Za-z.+-]*),", text, re.M)
    if not m or not text.rstrip().endswith("# exit 0"):
        raise Refusal(f"O3: {receipt} does not record a passing LightGBM test run")
    return m.group(1)


def o3_check(version: str | None = None, receipt: Path = O3_RECEIPT) -> dict:
    """§3.5 open item O3: the job's LightGBM must be the version G3's tests ran on. Re-running G3's tests on another
    version is a new committed receipt and a new constant here, not a run-time choice."""
    if version is None:
        try:
            import lightgbm
        except ImportError as exc:
            raise Refusal(f"O3: LightGBM is not importable ({exc})") from None
        version = lightgbm.__version__
    want = recorded_lightgbm(receipt)
    if version != want:
        raise Refusal(f"O3: LightGBM {version} is not {want}, the version of PILOT-FB's G3 tests ({Path(receipt).name})")
    return {"lightgbm": version, "receipt": str(Path(receipt).relative_to(_ND.parent)), "receipt_sha256":
            sha256_bytes(Path(receipt).read_bytes())}


# ------------------------------------------------------------------------------------------------- the installs


def file_sha(path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def index_extras(state: dict) -> dict:
    ns = state.get("ns")
    if ns is None:
        raise Refusal("the runner's arguments were never checked; INDEX.json's inputs are unknown")
    return {"variant": VARIANT, "placement": PLACEMENT,
            "inputs": {"npz_sha256": ns.expect_npz_sha256, "bkg_sha256": ns.expect_bkg_sha256,
                       "pseudo_seed": ns.pseudo_seed, "truth": ns.truth},
            "base_code": {"commit": BASE_CODE, "sha256": {Path(m.__file__).name: file_sha(m.__file__) for m in BOUND_IMPORTS}},
            "code_sha256": {Path(__file__).name: file_sha(__file__)}}


@contextmanager
def _rebound(obj, **names):
    saved = {k: getattr(obj, k) for k in names}
    for k, v in names.items():
        setattr(obj, k, v)
    try:
        yield
    finally:
        for k, v in saved.items():
            setattr(obj, k, v)


def prep_rebindings(state: dict):
    """The prep step's place and build_edges, reading state["last"] (role_matrices' latest output and references)."""
    place0, build0 = E.place, E.build_edges

    def place(F, U, max_bin, offset, what=""):
        m = _WHAT.match(what)
        last = state.get("last")
        if m is None or last is None:
            raise Refusal(f"place was called outside the recorded prep build ({what!r})")
        r, f = m.group(2), int(m.group(3))
        mats, refs = last
        if not np.array_equal(np.asarray(F, np.float64), np.asarray(mats[r][0], np.float64)[:, f]):
            raise Refusal(f"{what}: the fit column is not role_matrices' {r} column {f}")
        out = place_s(F, refs[r]["P"][:, f], U, max_bin, offset, what)
        out["N_reference"] = int(refs[r]["P"].shape[0])
        return out

    def build_edges(matrices, out_dir, sets=E.SETS):
        last = state.get("last")
        if last is None or matrices is not last[0]:
            raise Refusal("build_edges was handed matrices role_matrices did not record")
        out_dir = Path(out_dir)
        if out_dir.exists() or out_dir.is_symlink():
            raise FileExistsError(str(out_dir))
        extras = index_extras(state)
        tmp = out_dir.with_name(out_dir.name + f".partial-{os.getpid()}")
        index = build0(matrices, tmp, sets)  # raises Infeasible before writing anything, as bound
        try:
            if index.get("schema") != SCHEMA:
                raise Refusal(f"the bound build wrote schema {index.get('schema')!r}, not {SCHEMA!r}")
            refs = last[1]
            bad = []
            for s, c in index["sets"].items():
                for r, v in c["roles"].items():
                    fit, scored = matrices[r]
                    intended = [np.asarray(q["intended"], np.float64) for q in v["features"]]
                    pot = potential(fit, scored, refs[r]["sim_fit"], intended)
                    for f, (q, p_) in enumerate(zip(v["features"], pot)):
                        q["d_strad_potential"] = p_
                        if p_["simulation"] or p_["observed"]:
                            bad.append(f"{s}/{r}/feature {f}: {p_}")
                    v["reference"] = reference_record(r, refs[r])
            if bad:
                raise Refusal("D-STRAD at prep: a row present at prep straddles an intended bound (a code bug): "
                              + "; ".join(bad))
            index.update(extras)
            (tmp / "INDEX.json").write_text(json.dumps(index, indent=1, allow_nan=True) + "\n")
            os.rename(tmp, out_dir)
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        return index

    return {"place": place, "build_edges": build_edges}, (place0, build0)


class ZFit:
    """A pass-through under the bound probe's Role: records z of every fit's columns (§3.2)."""

    def __init__(self, base, role: str, state: dict):
        self.base, self.role, self.state = base, role, state

    def __getattr__(self, name):
        return getattr(self.base, name)

    def get_params(self, deep: bool = True):
        return self.base.get_params(deep)

    def set_params(self, **params):
        self.base.set_params(**params)
        return self

    def fit(self, X, y, sample_weight=None):
        record_z(self.state, self.role, X)
        self.base.fit(X, y, sample_weight=sample_weight)
        return self


def record_z(state: dict, role: str, X) -> None:
    X = np.asarray(X, np.float64)
    got = [len(E.zero_bounds(X[:, f])) for f in range(X.shape[1])]
    want = state["index_z"][role]
    state["z"].append({"role": role, "z": got, "index_z": want, "pass": got == want})


def z_witness(state: dict) -> dict:
    recs = state["z"]
    missing = sorted(set(E.ROLES) - {x["role"] for x in recs})
    ok = bool(recs) and not missing and all(x["pass"] for x in recs)
    return {"pass": ok, "outcome": None if ok else "PREMISE FAILED (z)", "missing_roles": missing, "fits": list(recs)}


def run_rebindings(state: dict, s: str, edges: Path, o3: dict | None):
    index = json.loads((Path(edges) / "INDEX.json").read_text())
    if index.get("variant") != VARIANT:
        raise Refusal(f"the edges INDEX.json is not a {VARIANT} index (variant {index.get('variant')!r})")
    state["index_z"] = {r: [q["z"] for q in index["sets"][s]["roles"][r]["features"]] for r in E.ROLES}
    state["intended"] = {r: E.load_intended(Path(edges) / "INDEX.json", s, r) for r in E.ROLES}
    state["z"] = []
    me0, rc0, wp0 = onc.make_estimators, s5n_pseudo.recorded_classifier, s5n_pseudo.write_product

    def make_estimators(kind, nvars, seed=None):
        ests = me0(kind, nvars, seed=seed)
        return tuple(ZFit(e, r, state) for e, r in zip(ests, P.LOOP_ROLES))

    @contextmanager
    def recorded_classifier(u2d, record):
        with rc0(u2d, record):
            inner = u2d._make_bkg_classifier

            def factory(estimator, params, device):
                clf = inner(estimator, params, device)
                fit0 = clf.fit

                def fit(X, y, sample_weight=None):
                    record_z(state, "ref", X)
                    return fit0(X, y, sample_weight=sample_weight)

                clf.fit = fit
                return clf

            u2d._make_bkg_classifier = factory
            try:
                yield
            finally:
                u2d._make_bkg_classifier = inner

    def write_product(out, arrays, meta):
        meta = {**meta, "pfb_s": witness_block(state, s, o3)}
        state["z"] = []
        return wp0(out, arrays, meta)

    return {"make_estimators": make_estimators, "recorded_classifier": recorded_classifier,
            "write_product": write_product}


def witness_block(state: dict, s: str, o3: dict | None) -> dict:
    st = state["st"]
    split = state["splits"]
    rebuilt = st["rebuilt_roles"]
    sim_rebuilt = split.get(id(rebuilt))
    if sim_rebuilt is None:
        raise Refusal("the rebuilt role matrices were not recorded by role_matrices")
    pot = {r: potential(rebuilt[r][0], rebuilt[r][1] if r != "ref" else None, sim_rebuilt[r], state["intended"][r])
           for r in E.ROLES}
    real = None
    if st.get("seed") is not None:
        roles = st["roles"]
        received = {r: (roles[r].get("fit"), roles[r].get("scored") if r != "ref" else None) for r in E.ROLES if r in roles}
        base = st["base_roles"]
        sim_base = split.get(id(base))
        if sim_base is None:
            raise Refusal("the base role matrices were not recorded by role_matrices")
        real = realized(received, {r: (base[r][0], base[r][1] if r != "ref" else None) for r in received},
                        state["intended"], sim_base)
    return {"schema": WITNESS_SCHEMA, "variant": VARIANT, "set": s, "jitter_seed": st.get("seed"),
            "z": z_witness(state), "d_strad": {"potential": pot, "realized": real}, "o3": o3,
            "code_sha256": {Path(__file__).name: file_sha(__file__)}}


def make_install(state: dict, o3: dict | None):
    """fb_pilot_probe.install, wrapped: the role_matrices and check_namespace records, then each mode's rebindings."""
    install0, rm0, cn0 = P.install, P.role_matrices, P.check_namespace
    state.setdefault("splits", {})
    state.setdefault("keep", [])

    def role_matrices(exp, dtype):
        mats = rm0(exp, dtype)
        refs = references(exp, mats)
        state["last"] = (mats, refs)
        state["splits"][id(mats)] = {r: refs[r]["sim_fit"] for r in E.ROLES}
        state["keep"].append(mats)  # an id stays unique while its object lives
        return mats

    def check_namespace(ns, s):
        why = cn0(ns, s)
        if why is None:
            state["ns"] = ns
        return why

    @contextmanager
    def install(mode, s, edges, workdir=None):
        with _rebound(P, role_matrices=role_matrices, check_namespace=check_namespace):
            if mode == "prep":
                new, _ = prep_rebindings(state)
                with _rebound(E, **new), install0(mode, s, edges, workdir) as st:
                    state["st"] = st
                    yield st
            else:
                rb = run_rebindings(state, s, Path(edges), o3)
                with _rebound(onc, make_estimators=rb["make_estimators"]), \
                        _rebound(s5n_pseudo, recorded_classifier=rb["recorded_classifier"],
                                 write_product=rb["write_product"]), \
                        install0(mode, s, edges, workdir) as st:
                    state["st"] = st
                    yield st

    return install


def main(argv=None, lightgbm_version: str | None = None) -> int:
    try:
        o3 = o3_check(lightgbm_version)
    except Refusal as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 5
    state: dict = {}
    with _rebound(P, install=make_install(state, o3)):
        return P.main(argv)


if __name__ == "__main__":
    sys.exit(main())
