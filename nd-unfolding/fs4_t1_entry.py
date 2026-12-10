#!/usr/bin/env python3
"""Fix study step (iv), the T1 cells: the entry point of every T1 row (STEP4-T1-INTERFACE-SPEC.md §6 W-T1a, W-T1b's
prep, W-T1c; the T1 GO's erratum E1 and pair widening, accepted by the compute-director on 2026-12-10).

    fs4_t1_entry.py prep --root ROOT --key KEY [--reuse-step3] -- <fs4_t0_entry.py arguments>
    fs4_t1_entry.py members --root ROOT --rows ROWS.json
    fs4_t1_entry.py run --root ROOT --task-id ID -- <fs4_t0_entry.py arguments>

The T0 arguments are a T0 row's (``--install {B0,R} [--signal-only] -- <entry> <args>``); the cell is (T1, install).
No bound file is edited. Each invocation composes, outermost first:

1. **T0's run()** (``fs4_t0_entry.run``, unchanged): W1 (the install), W2 (signal-only), the audit hook on the staged
   roots, and the ``meta["fs4"]`` block. T1 changes nothing above it.
2. **The T1 layer** (this module), entered where T0's run() calls the runner (``estimator_stability_probe.main`` or
   ``s5e_candidate.main``, each called by attribute):
   - **step (iii)'s install**, ``fb_pilot_s.make_install(state, o3)`` over ``fb_pilot_probe.install``, in ``prep`` or
     in ``run`` on the row's member set (set E1);
   - **the chain capture** (W-T1a). ``fb_pilot_probe.install`` captures the base and rebuilt role matrices, and checks
     the runner's arguments, on ``s5p_numerics``'s path only (the S rows). For the closures (``s5p_nullexp``, which
     calls ``s5p_numerics.unfold_one``) and the C3 rows (``s5n_pseudo.main``, which calls ``unfold_negweight``),
     this layer rebinds that call to the same capture: base = rebuilt = ``role_matrices(exp, float32)``, no jitter.
     There, "checked" means that T0's own check of the runner's arguments passed (it exits 2 otherwise);
   - **the member check**: the row's base construction (the first ``role_matrices`` call of the row) must have its
     member's digest (``fs4_t1_members``), and the set used must be its member's (INDEX sha256 and, when built here,
     INDEX "member");
   - **erratum E1** (E_sig, the signal-only closure; ``--signal-only``): ``fb_pilot_edges.ROLES`` and
     ``fb_pilot_probe.role_matrices`` give the three loop roles only, so its set has no ref role. A row that is not
     E_sig must have all four roles in its set;
   - **the pair widening**: ``fb_pilot_probe.check_namespace`` checks set E1's S rows against base + jitters 1-51 (RS1's
     other rules are the bound check's, unchanged, on a ``-:-`` copy of the arguments).
3. **The T1 write**, under T0's: ``meta["fs4"]`` becomes schema ``fs4-t1-product/1``, T0's keys plus ``cell``,
   ``chain``, ``task_id``, ``member``, ``edges``, ``edges_index_sha256`` and ``gates_t1``. ``gates_t1`` holds the bound
   gates (PILOT-FB's G2, G3, identity and J; fb_pilot_s's z), the roles missing from the four, and erratum E1's
   acceptance: ``missing == ["ref"]`` exactly, on an E_sig row only, with T0's signal-only witness held.

MEASURES: nothing; it runs the bound unfold. CANNOT AUTHORIZE: a reading.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import sys
import time
import types
from pathlib import Path

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import fb_pilot_edges as E  # noqa: E402
import fb_pilot_probe as P  # noqa: E402
import fb_pilot_s as S  # noqa: E402
import fs4_t0_entry as T0  # noqa: E402
import fs4_t1_members as M  # noqa: E402

SCHEMA = "fs4-t1-product/1"
T1_SET = M.T1_SET
S_PAIRS = ["-:-"] + [f"-:{j}" for j in range(1, 52)]  # the T1 S family: base + jitters 1-51
CHAINS = {"probe-stability": "s5p_numerics", "probe-closure": "s5p_nullexp", "s5e-candidate": "s5n_pseudo"}


class Refusal(Exception):
    pass


@contextlib.contextmanager
def rebound(obj, **names):
    saved = {k: getattr(obj, k) for k in names}
    for k, v in names.items():
        setattr(obj, k, v)
    try:
        yield
    finally:
        for k, v in saved.items():
            setattr(obj, k, v)


def row(t0_argv: list[str]) -> dict:
    """The T0 row's install, kind and chain, by T0's own parse (its refusals are T0's)."""
    try:
        install, signal_only, entry, rest = T0.parse(t0_argv)
    except T0.Refusal as exc:
        raise Refusal(str(exc)) from None
    kind = T0.entry_kind(entry, rest)
    return {"install": install, "cell": f"T1,{install}", "esig": signal_only, "kind": kind, "chain": CHAINS[kind]}


def widened_check(cn0):
    """fb_pilot_probe.check_namespace with set E1's pairs widened to base + 1-51 (the T1 GO); any other set, and every
    other rule, the bound check's."""
    def check_namespace(ns, s):
        if s != T1_SET:
            return cn0(ns, s)
        why = cn0(argparse.Namespace(**{**vars(ns), "pairs": "-:-"}), s)
        if why:
            return why
        try:
            pairs = P.s5p_numerics.parse_pairs(getattr(ns, "pairs", ""))
        except ValueError as exc:
            return f"the pairs do not parse: {exc}"
        if len(pairs) != 1 or pairs[0] not in set(P.s5p_numerics.parse_pairs(",".join(S_PAIRS))):
            return "a T1 S row runs one of the pairs -:-, -:1 ... -:51 per invocation"
        return None
    return check_namespace


def full_components(exp, rm0) -> dict:
    """The member's components from the bound role matrices of a base construction, on all four roles (also for
    E_sig, whose ref role has no reference population)."""
    mats = rm0(exp, P.np.float32)
    with rebound(E, ROLES=M.ROLES):
        refs = S.references(exp, mats)
    return M.components(mats, {r: refs[r]["sim_fit"] for r in M.ROLES})


def esig_problems(r: dict, missing: list, meta: dict) -> list[str]:
    """Why erratum E1 does not accept this product's missing roles (empty: accepted). Only an E_sig row; only the ref
    role, exactly; only with T0's signal-only witness held (T0's own conditions, builds counted by T0)."""
    out = []
    if not r["esig"]:
        out.append("the row is not E_sig")
    if missing != ["ref"]:
        out.append(f"the missing roles are {missing}, not exactly ['ref']")
    fs4 = meta.get("fs4", {})
    if fs4.get("signal_only") is not True:
        out.append("T0's block does not read signal_only")
    out += T0.signal_only_problems(1, meta)
    return out


def gates_t1(r: dict, fitted: set, meta: dict) -> dict:
    pf, ps = meta.get("pilot_fb", {}), meta.get("pfb_s", {})
    bound = dict(pf.get("gates_pass", {}))
    bound["z"] = bool(ps.get("z", {}).get("pass"))
    missing = sorted(set(M.ROLES) - set(fitted))
    erratum = None
    if missing:
        erratum = {"rule": "T1 erratum E1", "problems": esig_problems(r, missing, meta), "ref": M.ESIG_REF}
        erratum["accepted"] = not erratum["problems"]
    ok = bool(bound) and all(bound.values()) and {"G2", "G3", "identity", "J"} <= set(bound) and \
        (not missing or erratum["accepted"])
    return {"bound": bound, "missing_roles": missing, "erratum_e1": erratum, "pass": ok}


class Layer:
    """The T1 layer for one invocation: what it rebinds, and what it records."""

    def __init__(self, mode: str, r: dict, root: Path, key: str | None = None, task_id: str | None = None,
                 reuse: bool = False, o3: dict | None = None):
        self.mode, self.r, self.root, self.key, self.task_id, self.reuse, self.o3 = mode, r, root, key, task_id, reuse, o3
        self.state: dict = {}
        self.t1 = {"base_digest": None, "rm_calls": 0, "writes": 0, "seconds": {}, "comp": None}
        self.member = self.entry = self.edges = None
        self.receipt = None

    # -------------------------------------------------------------------------- the role matrices and the member
    def role_matrices(self, rm0):
        def role_matrices(exp, dtype):
            self.t1["rm_calls"] += 1
            if self.t1["rm_calls"] == 1:  # the row's base construction: s5p_numerics' and this layer's first call
                self.t1["comp"] = full_components(exp, rm0)
                self.t1["base_digest"] = M.member_digest(self.t1["comp"])
                if self.mode == "run" and self.t1["base_digest"] != self.member:
                    raise Refusal(f"row {self.task_id}: its base construction is member {self.t1['base_digest']}, "
                                  f"not members.json's {self.member}")
            mats = rm0(exp, dtype)
            return {k: mats[k] for k in M.LOOP_ROLES} if self.r["esig"] else mats
        return role_matrices

    # ------------------------------------------------------------------------------------------- the chain capture
    def capture(self, st, orig):
        """The closure and C3 chains' capture, then (run) the bound call or (prep) the member's set."""
        def captured(exp, *args, **kw):
            t = time.time()
            base = P.role_matrices(exp, P.np.float32)
            if self.mode == "prep":
                st["prep_index"] = E.build_edges(base, Path(st["edges_out"]))
                raise P.PrepDone()
            st["base_roles"] = st["rebuilt_roles"] = base
            st["j"] = {"j1": [], "j3": None}
            st["gate_seconds"] += time.time() - t
            return orig(exp, *args, **kw)
        return captured

    def parse_args(self, st, o):
        """Non-S chains: the runner's arguments are checked by T0 (it exits 2 on a refusal); record them."""
        def parse_args(parser, args=None, namespace=None):
            ns = o(parser, args, namespace)
            if hasattr(ns, "npz") and hasattr(ns, "expect_npz_sha256"):
                seeds = getattr(ns, "pseudo_seeds", None)
                if seeds is None or len(set(seeds.split(":"))) != 1:
                    print("refusing: a T1 closure or C3 row is one pseudo-experiment (--pseudo-seeds s:s)", file=sys.stderr)
                    raise SystemExit(2)
                st["checked"], st["ns"] = True, ns
                truth = getattr(ns, "truth", None)
                if getattr(ns, "hypothesis", None) is not None:
                    truth = f"hypothesis sha256 {T0.sha256_path(Path(ns.hypothesis))}"
                self.state["ns"] = types.SimpleNamespace(expect_npz_sha256=ns.expect_npz_sha256,
                                                         expect_bkg_sha256=ns.expect_bkg_sha256,
                                                         pseudo_seed=int(seeds.split(":")[0]), truth=truth)
            return ns
        return parse_args

    # ----------------------------------------------------------------------------------------------- prep's build
    def prep_rebindings(self, pr0):
        def prep_rebindings(state):
            new, old = pr0(state)
            build = new["build_edges"]

            def build_edges(matrices, out_dir, sets=E.SETS):
                comp = self.t1["comp"]
                if comp is None:
                    raise Refusal("the base construction's member was never computed")
                if self.reuse:
                    ns = state["ns"]
                    inputs = {"npz_sha256": ns.expect_npz_sha256, "bkg_sha256": ns.expect_bkg_sha256,
                              "pseudo_seed": ns.pseudo_seed, "truth": ns.truth}  # INDEX.json's "inputs" (fb_pilot_s)
                    bad = M.reuse_problems(Path(M.S_REUSE_DIR) / "INDEX.json", comp, inputs)
                    if not bad:
                        self.receipt = {"edges": M.S_REUSE_DIR, "reused_from": M.S_REUSE_DIR, "reuse_refused": []}
                        raise P.PrepDone()
                    self.receipt = {"reuse_refused": bad}
                t = time.time()
                index = build(matrices, out_dir, {T1_SET: E.SETS[T1_SET]})
                self.t1["seconds"]["build_edges"] = round(time.time() - t, 3)
                return index

            return {**new, "build_edges": build_edges}, old
        return prep_rebindings

    def index_extras(self, ie0):
        def index_extras(state):
            out = ie0(state)
            comp = self.t1["comp"]
            out.update(member=M.member_digest(comp), sim=comp["sim"], obs=comp["obs"])
            if self.r["esig"]:
                out["roles_not_fitted"] = {"ref": M.ESIG_REF}
            return out
        return index_extras

    # ----------------------------------------------------------------------------------------------------- write
    def write_product(self, w0):
        """Under T0's write: T0's block amended to fs4-t1-product/1."""
        def write_product(out, arrays, meta):
            st = self.state.get("st")
            block = meta.get("fs4")
            if st is None or block is None or block.get("schema") != T0.SCHEMA:
                raise Refusal("refusing to write: the product has no T0 block, or step (iii)'s install never ran")
            pf = meta.get("pilot_fb", {})
            if pf.get("set") != T1_SET or pf.get("edges_index_sha256") != self.entry["index_sha256"]:
                raise Refusal("refusing to write: the product's edges are not its member's set")
            if self.t1["base_digest"] != self.member:
                raise Refusal("refusing to write: the row's base construction was never checked against its member")
            fs4 = {**block, "schema": SCHEMA, "t0_schema": block["schema"], "cell": self.r["cell"],
                   "chain": self.r["chain"], "task_id": self.task_id, "member": self.member,
                   "edges": str(self.edges), "edges_index_sha256": self.entry["index_sha256"],
                   "gates_t1": gates_t1(self.r, set(st["roles"]), meta),
                   "code_sha256": {**block["code_sha256"], "fs4_t1_entry.py": T0.sha256_path(Path(__file__).resolve()),
                                   "fs4_t1_members.py": T0.sha256_path(Path(M.__file__).resolve())}}
            self.t1["writes"] += 1
            return w0(out, arrays, {**meta, "fs4": fs4})
        return write_product

    # ---------------------------------------------------------------------------------------------- the composition
    def runner(self, main0):
        """The runner T0's run() calls, inside step (iii)'s install and this layer's capture."""
        def main(argv):
            edges = self.edges if self.mode == "run" else self.root / "sets" / self.key
            install = S.make_install(self.state, self.o3)
            with install(self.mode, T1_SET if self.mode == "run" else None, edges) as st, contextlib.ExitStack() as x:
                st["edges_out"] = edges
                if self.r["chain"] != "s5p_numerics":
                    x.enter_context(rebound(argparse.ArgumentParser,
                                            parse_args=self.parse_args(st, argparse.ArgumentParser.parse_args)))
                    if self.r["chain"] == "s5p_nullexp":
                        x.enter_context(rebound(P.s5p_numerics, unfold_one=self.capture(st, self.unfold_one0)))
                    else:
                        x.enter_context(rebound(P.s5n_pseudo, unfold_negweight=self.capture(
                            st, P.s5n_pseudo.unfold_negweight)))
                return main0(argv)
        return main

    @contextlib.contextmanager
    def installed(self):
        import estimator_stability_probe as esp
        import s5e_candidate
        self.unfold_one0 = P.s5p_numerics.unfold_one  # the bound unfold, before any install wraps it
        names = [(P, "check_namespace", widened_check(P.check_namespace)),
                 (P, "role_matrices", self.role_matrices(P.role_matrices)),
                 (S, "prep_rebindings", self.prep_rebindings(S.prep_rebindings)),
                 (S, "index_extras", self.index_extras(S.index_extras)),
                 (P.s5n_pseudo, "write_product", self.write_product(P.s5n_pseudo.write_product)),
                 (esp, "main", self.runner(esp.main)), (s5e_candidate, "main", self.runner(s5e_candidate.main))]
        if self.r["esig"]:
            names.append((E, "ROLES", M.LOOP_ROLES))
        saved = [(m, k, getattr(m, k)) for m, k, _ in names]
        for m, k, v in names:
            setattr(m, k, v)
        try:
            yield
        finally:
            for m, k, v in reversed(saved):
                setattr(m, k, v)


def check_set(r: dict, edges: Path, entry: dict, member: str) -> None:
    """The member set's roles: E_sig's the three loop roles with ref not fitted (erratum E1), every other row's all
    four. A set built here carries its member."""
    index = json.loads((edges / "INDEX.json").read_text())
    roles = set(index.get("sets", {}).get(T1_SET, {}).get("roles", {}))
    if r["esig"]:
        if roles != set(M.LOOP_ROLES) or index.get("roles_not_fitted") != {"ref": M.ESIG_REF}:
            raise Refusal(f"an E_sig row's set has the roles {sorted(roles)}; erratum E1 gives the three loop roles")
    elif roles != set(M.ROLES):
        raise Refusal(f"the set has the roles {sorted(roles)}, not all four: only E_sig's may lack ref (erratum E1)")
    if entry["reused_from"] is None and index.get("member") != member:
        raise Refusal("the set's INDEX.json does not carry its member")


def prep(a, t0_argv: list[str], repo: Path, o3: dict) -> int:
    r = row(t0_argv)
    if a.reuse_step3 and r["chain"] != "s5p_numerics":
        raise Refusal("only the S member may reuse step (iii)'s set")
    receipt = a.root / "prep" / f"{a.key}.json"
    edges = a.root / "sets" / a.key
    for p in (receipt, edges):
        if p.exists() or p.is_symlink():
            raise Refusal(f"{p} exists")
    layer = Layer("prep", r, a.root, key=a.key, reuse=a.reuse_step3, o3=o3)
    t = time.time()
    try:
        with layer.installed():
            rc = T0.run(t0_argv, repo)
    except P.PrepDone:
        rc = None
    if rc is not None:
        print(f"refusing: the runner exited {rc} before its unfold" if rc else "refusing: prep never reached the unfold",
              file=sys.stderr)
        return rc or 5
    got = layer.receipt or {}
    if "edges" in got:
        edges_rec, edges_dir, reused = got["edges"], Path(got["edges"]), got["reused_from"]
        roles = {k: "reused" for k in M.ROLES}
    else:
        edges_rec, edges_dir, reused = f"sets/{a.key}", edges, None
        roles = {k: "built" for k in M.LOOP_ROLES}
        roles["ref"] = M.ESIG_REF if r["esig"] else "built"
    seconds = {**layer.t1["seconds"], "total": round(time.time() - t, 3)}
    rec = M.receipt(a.key, layer.t1["comp"], edges_rec, T0.sha256_path(edges_dir / "INDEX.json"), reused, seconds,
                    M.role_files(edges_dir), roles, got.get("reuse_refused"))
    rec.update(cell=r["cell"], chain=r["chain"], esig=r["esig"], t0_argv=t0_argv)
    receipt.parent.mkdir(parents=True, exist_ok=True)
    P.write_new(receipt, json.dumps(rec, indent=1) + "\n")
    print(json.dumps({"key": a.key, "member": rec["member"], "edges": edges_rec, "reused_from": reused}))
    return 0


def members(a) -> int:
    out = a.root / "members.json"
    if out.exists() or out.is_symlink():
        raise Refusal(f"{out} exists")
    rows = json.loads(Path(a.rows).read_text())
    receipts = [json.loads(p.read_text()) for p in sorted((a.root / "prep").glob("*.json"))]
    doc = M.compose(receipts, rows)
    P.write_new(out, json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"members": len(doc["members"]), "rows": len(doc["rows"])}))
    return 0


def run(a, t0_argv: list[str], repo: Path, o3: dict) -> int:
    r = row(t0_argv)
    try:
        member, entry, edges = M.resolve(a.root / "members.json", a.task_id)
    except M.Refusal as exc:
        raise Refusal(str(exc)) from None
    check_set(r, edges, entry, member)
    layer = Layer("run", r, a.root, task_id=a.task_id, o3=o3)
    layer.member, layer.entry, layer.edges = member, entry, edges
    with layer.installed():
        rc = T0.run(t0_argv, repo)
    if rc == 0 and layer.t1["writes"] != 1:
        print(f"fs4-t1: a T1 row writes one product; this one wrote {layer.t1['writes']}", file=sys.stderr)
        return 5
    return rc


def main(argv=None, lightgbm_version: str | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] not in (["prep"], ["members"], ["run"]):
        print("usage: fs4_t1_entry.py {prep,members,run} ...", file=sys.stderr)
        return 2
    cut = argv.index("--") if "--" in argv else len(argv)
    ap = argparse.ArgumentParser(prog=f"fs4_t1_entry.py {argv[0]}", allow_abbrev=False)
    ap.add_argument("--root", type=Path, required=True)
    if argv[0] == "prep":
        ap.add_argument("--key", required=True)
        ap.add_argument("--reuse-step3", action="store_true")
    elif argv[0] == "members":
        ap.add_argument("--rows", type=Path, required=True)
    else:
        ap.add_argument("--task-id", required=True)
    a = ap.parse_args(argv[1:cut])
    try:
        if argv[0] == "members":
            return members(a)
        if cut == len(argv):
            raise Refusal("the T0 row's arguments follow a bare --")
        o3 = S.o3_check(lightgbm_version)
        return (prep if argv[0] == "prep" else run)(a, argv[cut + 1:], _ND.parent, o3)
    except (Refusal, M.Refusal, S.Refusal, P.Refusal) as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 5
    except E.Infeasible as exc:
        print(f"INFEASIBLE: {exc}", file=sys.stderr)
        return 6


if __name__ == "__main__":
    sys.exit(main())
