#!/usr/bin/env python3
"""ENSEMBLE (B), ``ll5d_b``: the KNOWN_ISSUES 113 fix-validation mode and the reference-free mode that cites it.
``ens_ll5d_b.py`` and ``ens_capture.py`` are imported and never edited (their digests are the wrapper digests every
existing validation binds); ``ens_ll5d_b.run`` runs unchanged with a ``RunMode`` subclass from here.

Subcommands:

* ``run --fix-validation --definition 135 --producer-repo M' --class C --code-reference <v1 product> --fix-files F
  --expect-fix-files-sha256 H -- unfold <ll5d_b's argv>``: ONE item, whose v1 product is the code reference. The code
  guard is ``fixval_core.fix_code_guard`` (every recorded file the reference's, except the fix's declared files, which
  must be the declared digests); the writer, complete() and the done marker are ``ens_ll5d_b.run``'s. The run record
  says mode ``fix-validation`` and carries the declared files and this mode's own code digests.
* ``run --reference-free <ens_capture's reference-free options> -- unfold <argv>``: as ``ens_ll5d_b.py``'s, except
  that C-SAMECODE takes a FIX validation (``fixval_core.fix_samecode_guard``): ``--validation`` its done marker,
  ``--validation-rerun`` its ``fixval-check`` record.
* ``fixval-check --remade DIR --saved DIR --manifest TSV --out JSON --pins-old SHA --pins-new SHA --relocation-verdict
  V --fix-files F --expect-fix-files-sha256 H --producer-repo M' --npz F --expect-npz-sha256 H --bkg F
  --expect-bkg-sha256 H``: in rerun-check's place. For every remade product the manifest names (and no other): c and
  c_b from the member's OWN unfolding MC, built by the producer's functions at M' (stat and control:
  ``s5p_numerics.jittered`` at ``JITTER_OFFSET + b``; toy: the nominal inputs), the replica factors drawn by the
  producer's ``bootstrap_replica`` at b (stat: the id; control ``setA_b<b>``: b; toy: the seed); then
  ``fixval_core.fixval_row``. Writes ``ensemble-fixval/1``; rc 0 PASS, 9 otherwise.

MEASURES, when run: the writer's products, side files and run record, or the fixval-check record. CANNOT AUTHORIZE:
any job, any change to ``ll5d_b`` or to a reported number.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
_ENS = _HERE.parent
for _p in (_HERE, _ENS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import ens_capture as cap  # noqa: E402
import ens_ll5d_b as eb  # noqa: E402
import ensemble_common as ec  # noqa: E402
import fixval_core as fv  # noqa: E402

RC_STOP = eb.RC_STOP
#: KNOWN_ISSUES 113 (b2): s5e_trace.unf_inputs copies a fixed key list and drops a replica's COMP_KEY, and the fixed
#: s5c_unfold.unfold refuses a registered replica w_truth that arrives without it. Both modes run the writer inside
#: the fix's own swap, ``s5c_unfold.completeness_forwarding()``; ens_ll5d_b.py stays byte-identical.
FORWARDING = "s5c_unfold.completeness_forwarding"
FIX_OPTS = ("--fix-files", "--expect-fix-files-sha256")
#: the roles the fix reaches (PLAN.md's table: toy, stat, control setA_b1); every other role is unchanged at M' and
#: runs C-BIND in the reproduction mode
FIX_ROLES = ("toy", "stat", "control")
CONTROL_ITEM = re.compile(r"setA_b([1-9][0-9]*)")
PRODUCT = re.compile(r"ll5d_([a-z0-9]+)_(toy|stat|control)_([A-Za-z0-9_]+)\.npz")
USAGE = ("run --fix-validation --definition 135 --producer-repo DIR --class C --code-reference F --fix-files F "
         "--expect-fix-files-sha256 H [--stat-reference-argv F] -- unfold <ll5d_b argv> | run --reference-free "
         "<ens_capture reference-free options> [--stat-reference-argv F] -- unfold <ll5d_b argv> | fixval-check ...")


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


class FixValidationMode(cap.RunMode):
    """The fix-validation mode for one member: DEF 135, one product, its own v1 product as the code reference, a
    declared class, the reference in the pinned 135 release manifest under that class, then ``fix_code_guard``."""

    def __init__(self, opts: dict, refs: list, *, writer: str, role: str, fix: dict):
        super().__init__(dict(opts, reference_free=False), refs, writer=writer, role=role)
        self.fix = fix

    def _guard(self, deploy_root, code_sha256, writer_argv, expected):
        cap.check_product_names(expected)
        if self.definition != "135":
            raise ec.Refused(f"fix validation on {self.definition}: a v1 reference exists on 135 only")
        if self.role not in FIX_ROLES:
            raise ec.Refused(f"fix validation: role {self.role!r} is not one the fix reaches {FIX_ROLES}")
        if len(expected) != 1 or len(self.refs) != 1:
            raise ec.Refused("fix validation runs ONE item against ONE --code-reference (its own v1 product)")
        if Path(self.refs[0]).name != expected[0]:
            raise ec.Refused(f"fix validation: the code reference {Path(self.refs[0]).name} is not the member's own "
                             f"v1 product {expected[0]}")
        if self.klass is None:
            raise ec.Refused("fix validation needs --class: its done marker is a class's C-SAMECODE reference")
        if self.klass not in cap.release_products(classes=True).get(expected[0], ()):
            raise ec.Refused(f"fix validation: {expected[0]} is not a {self.klass!r} product of the 135 release "
                             "manifest")
        return fv.fix_code_guard(self.refs, deploy_root, self.fix)

    def record(self) -> dict:
        rec = super().record()
        rec.update(mode=fv.MODE, fix={k: self.fix[k] for k in ("path", "sha256", "pr", "head", "files")},
                   fixval_code_sha256=fv.fixval_code_digests(), completeness_forwarding=FORWARDING)
        return rec


class FixFreeMode(cap.RunMode):
    """``ens_capture.RunMode``'s reference-free mode, with C-SAMECODE taken from a FIX validation."""

    def __init__(self, opts: dict, refs: list, *, writer: str, role: str):
        super().__init__(opts, refs, writer=writer, role=role)
        if not self.free:
            raise ec.Refused("FixFreeMode is the reference-free mode")

    def _guard(self, deploy_root, code_sha256, writer_argv, expected):
        cap.check_product_names(expected)
        raw = cap._pinned(self.opts["roster"], self.opts["expect_roster_sha256"], "the frozen roster")
        sha = cap.argv_sha256(writer_argv)
        self.rows = [ec.roster_row(raw, self.definition, self.writer, n[:-4] if n.endswith(".npz") else n, sha)
                     for n in expected]
        classes = {r["class"] for r in self.rows}
        if len(classes) != 1:
            raise ec.Refused(f"one invocation's products are rostered in {len(classes)} classes")
        self.klass = classes.pop()
        cap.check_class(self.klass, self.writer)
        if self.definition == "135":
            clash = sorted(set(expected) & set(cap.release_products()))
            if clash:
                raise ec.Refused(f"C-NOREF: {clash[:5]} have saved 135 references; they run C-RERUN")
        self.samecode = fv.fix_samecode_guard(Path(self.opts["validation"]), self.opts["expect_validation_sha256"],
                                              deploy_root, code_sha256, writer=self.writer, role=self.role,
                                              klass=self.klass,
                                              rerun=(Path(self.opts["validation_rerun"]),
                                                     self.opts["expect_validation_rerun_sha256"]))
        return self.samecode

    def record(self) -> dict:
        rec = super().record()
        rec.update(validation_kind=fv.MODE, fixval_code_sha256=fv.fixval_code_digests(),
                   completeness_forwarding=FORWARDING)
        return rec


def split_args(rest: list[str]) -> tuple[list[Path], list[str], dict, str]:
    """``--fix-validation`` or ``--reference-free`` (exactly one), then ens_capture's options plus the fix's."""
    fixv = rest[:rest.index("--")].count("--fix-validation") if "--" in rest else 0
    if fixv > 1:
        raise ValueError("--fix-validation given twice")
    head_free = "--reference-free" in (rest[:rest.index("--")] if "--" in rest else rest)
    if bool(fixv) == head_free:
        raise ValueError("give exactly one of --fix-validation and --reference-free (plain reproduction: "
                         "ens_ll5d_b.py)")
    if fixv:
        k = rest.index("--")
        rest = [x for x in rest[:k] if x != "--fix-validation"] + rest[k:]
    refs, wargv, opts = cap.split_run_args(rest, extra=(*FIX_OPTS, "--stat-reference-argv"))
    given = [o for o in FIX_OPTS if o.lstrip("-").replace("-", "_") in opts]
    if fixv and len(given) != len(FIX_OPTS):
        raise ValueError(f"--fix-validation requires {' '.join(FIX_OPTS)}")
    if head_free and given:
        raise ValueError(f"{' '.join(given)} belong to --fix-validation")
    return refs, wargv, opts, (fv.MODE if fixv else "reference-free")


def run_main(rest: list[str]) -> int:
    if "--" not in rest:
        print(f"usage: {USAGE}", file=sys.stderr)
        return 2
    try:
        refs, wargv, opts, kind = split_args(rest)
    except ValueError as exc:
        print(f"{exc}\nusage: {USAGE}", file=sys.stderr)
        return 2
    try:
        sra = opts.get("stat_reference_argv")
        ref_argv = json.loads(Path(sra).read_text()) if sra else None
        a = eb.parse_writer_argv(wargv)
        # The frozen writers skip an existing target silently, so a pre-fix product in a reused --out would stand beside
        # the fixed ones (#2116 read 2; the director, 2026-12-12): a destination that holds anything refuses, here,
        # before any producer import.
        cap.require_new_out(Path(a.out))
        cap.dry_run_switch(Path(a.out))                      # before any producer import
        if kind == fv.MODE:
            fix = fv.read_fix_files(opts["fix_files"], opts["expect_fix_files_sha256"])
            mode = FixValidationMode(opts, refs, writer=eb.WRITER, role=a.role, fix=fix)
        else:
            mode = FixFreeMode(opts, refs, writer=eb.WRITER, role=a.role)
        eb.preflight(wargv, mode, opts["producer_repo"])
        mods = eb.load_modules(opts["producer_repo"], pinned=mode.pinned_code())
        with forwarding(mods):
            return eb.run(wargv, ref_argv, mods, refs, opts["producer_repo"], definition=opts["definition"], mode=mode)
    except cap.STOP_ERRORS as exc:
        print(json.dumps({"ens_ll5d_fix": "STOP", "refused": cap.refusal(exc)}), flush=True)
        return RC_STOP


# ------------------------------------------------------------------------------------------------ fixval-check

def member_b(mods: dict, truth: str, role: str, item: str) -> int:
    """The replica index b of a member the fix reaches, from its item (the writer's own parse for a toy)."""
    if role == "toy":
        try:
            return int(mods["ll5d_b"].parse_toy(item, truth)[1])
        except Exception as exc:
            raise ec.Refused(f"toy item {item!r}: {exc}") from None
    if role == "stat":
        if not item.isdigit() or item.startswith("0"):
            raise ec.Refused(f"stat item {item!r} is not an id")
        return int(item)
    m = CONTROL_ITEM.fullmatch(item)
    if role != "control" or m is None:
        raise ec.Refused(f"{role} {item!r}: not a member the fix reaches")
    return int(m.group(1))


def member_completeness(mods: dict, inputs: dict, bkg: dict, role: str, b: int) -> tuple[np.ndarray, np.ndarray, dict]:
    """c and c_b of the member's own unfolding MC (PLAN.md's table; fd_1b_mc.toy_experiment / stat_experiment): the
    toy's MC is the nominal inputs; stat's and the control's are ``s5p_numerics.jittered(inputs, bkg, JITTER_OFFSET +
    b)``. The jittered MC's cells are recorded against the nominal ones (a moved row is binned where the unfold binned
    it: the c here is computed on the jittered coordinates themselves)."""
    if role == "toy":
        mc = inputs
    else:
        mc, _ = mods["s5p_numerics"].jittered(inputs, bkg, mods["mc"].JITTER_OFFSET + b)
    edges = mc["edges"]
    w = np.asarray(mc["w_truth"])
    c = fv.completeness(mc["MCgen"], mc["pass_truth"], w, mc["denom_nd"], edges)
    c_b = fv.completeness(mc["MCgen"], mc["pass_truth"],
                          fv.replica_weights(mods["s5n_pseudo"].bootstrap_replica, w, b), mc["denom_nd"], edges)
    info = {"b": b, "mc": "nominal" if role == "toy" else f"jittered at {mods['mc'].JITTER_OFFSET + b}",
            "n_mc_rows": int(w.shape[0])}
    if role != "toy":
        c_nom = fv.completeness(inputs["MCgen"], inputs["pass_truth"], np.asarray(inputs["w_truth"]),
                                inputs["denom_nd"], inputs["edges"])
        info["cells_moved_by_jitter"] = int(np.count_nonzero(c_nom != c))
    return c, c_b, info


def check_meta_b(meta: dict, role: str, b: int, jitter_offset: int) -> None:
    """The product's own record of b, where it keeps one (ll5d_b.py: stat writes bootstrap_seed and jitter_seed)."""
    if role == "stat" and (meta.get("bootstrap_seed") != b or meta.get("jitter_seed") != jitter_offset + b):
        raise ec.Refused(f"stat product records bootstrap_seed {meta.get('bootstrap_seed')} / jitter_seed "
                         f"{meta.get('jitter_seed')}, not {b} / {jitter_offset + b}")


def load_world_inputs(mods: dict, npz: Path, npz_sha: str, bkg: Path, bkg_sha: str) -> tuple[dict, dict]:
    """The input npz and background dump through the producer's own loaders (fd_1b_mc._load_world's), each hashed
    first against its pin."""
    inv = mods["mc"].inv
    for p, want, what in ((npz, npz_sha, "--npz"), (bkg, bkg_sha, "--bkg")):
        got = inv.sha256_noatime(p)
        if got != want:
            raise ec.Refused(f"{what} {p}: sha256 {got} is not the pinned {want}")
    inputs = inv.load_inputs(npz)
    bz = inv.load_npz(bkg, allow_pickle=True)
    return inputs, {"bkg_reco": bz["bkg_reco"], "bkg_w": bz["bkg_w"], "bkg_nd": bz["bkg_nd"]}


def read_manifest(manifest: Path) -> dict:
    """rerun-check's manifest: one ``name<TAB>sha256`` per line; a malformed or repeated line refuses."""
    want = {}
    for line in Path(manifest).read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 2 or not parts[0] or not fv._HEX64.fullmatch(parts[1]):
            raise ec.Refused(f"the manifest line {line[:200]!r} is not a name and a sha256")
        if parts[0] in want:
            raise ec.Refused(f"the manifest names {parts[0]} twice")
        want[parts[0]] = parts[1]
    return want


def mprime_pins(saved: Path, want: dict, fix: dict) -> dict:
    """The M' set fixval-check pins its producer modules to (LR's read, F1): each saved reference's recorded code
    digests, the declared files at their declared digests, ONE set over every reference (or refuse), plus the declared
    files themselves (basename -> sha256), the set the validation run's code guard bound."""
    declared, sets = fix["files"], set()
    for name, sha in want.items():
        got, arr = ec.read_npz_hashed(Path(saved) / name)
        if got != sha:
            raise ec.Refused(f"{name}: the saved reference is {got}, not the manifest's {sha}")
        code = json.loads(str(arr["meta"])).get("code_sha256") if "meta" in arr else None
        if not isinstance(code, dict) or not code:
            raise ec.Refused(f"{name}: the saved reference records no code digests")
        eff = {}
        for k, v in code.items():
            base = k.rsplit(":", 1)[-1]
            eff[base] = declared.get(base, v)
        sets.add(json.dumps(eff, sort_keys=True))
    if len(sets) != 1:
        raise ec.Refused(f"the saved references name {len(sets)} producer code sets, not one")
    return {**json.loads(sets.pop()), **declared}


def fixval_check_dir(remade: Path, saved: Path, manifest: Path, pins_pair, relocation: dict, fix: dict,
                     mods: dict, inputs: dict, bkg: dict) -> dict:
    """``relocation``: ``fixval_core.verify_relocation``'s record; its verdict is the rows' relocation verdict and
    the record is kept in the doc (the guard re-verifies it)."""
    want = read_manifest(manifest)
    names, member_set = cap.rerun_member_set(remade, want, "ll5d_*.npz")
    rows = []
    for name in names:
        m = PRODUCT.fullmatch(name)
        if m is None:
            raise ec.Refused(f"{name}: not a product of a role the fix reaches {FIX_ROLES}")
        truth, role, item = m.groups()
        b = member_b(mods, truth, role, item)
        _, arr = ec.read_npz_hashed(Path(remade) / name)
        check_meta_b(json.loads(str(arr["meta"])), role, b, mods["mc"].JITTER_OFFSET)
        c, c_b, info = member_completeness(mods, inputs, bkg, role, b)
        row = fv.fixval_row(Path(remade) / name, Path(saved) / name, want[name], fix, c, c_b,
                            pins_pair=pins_pair, relocation_verdict=relocation.get("verdict"))
        row["member"] = {"truth": truth, "role": role, "item": item, **info}
        rows.append(row)
    return fv.fixval_doc(rows, member_set, fix, {"relocation": relocation})


def fixval_main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="ens_ll5d_fix fixval-check")
    for k in ("remade", "saved", "manifest", "out", "fix-files", "producer-repo", "npz", "bkg", "relocation-verdict",
              "relocation-checker"):
        p.add_argument(f"--{k}", type=Path, required=True)
    for k in ("pins-old", "pins-new", "expect-relocation-verdict-sha256", "expect-relocation-checker-sha256",
              "expect-fix-files-sha256", "expect-npz-sha256", "expect-bkg-sha256"):
        p.add_argument(f"--{k}", required=True)
    o = p.parse_args(argv)
    if o.out.exists():
        print(f"refusing to overwrite {o.out}", file=sys.stderr)
        return 3
    try:
        fix = fv.read_fix_files(o.fix_files, o.expect_fix_files_sha256)
        if (o.expect_relocation_verdict_sha256, o.expect_relocation_checker_sha256) != (fv.A3_VERDICT_SHA256,
                                                                                         fv.A3_CHECKER_SHA256):
            raise ec.Refused("the relocation verdict or checker is not the bound A3 one (fixval_core.A3_*_SHA256)")
        pinned = mprime_pins(o.saved, read_manifest(o.manifest), fix)
        rel = fv.verify_relocation(o.relocation_checker, o.expect_relocation_checker_sha256, o.relocation_verdict,
                                   o.expect_relocation_verdict_sha256, o.pins_old, o.pins_new)
        mods = eb.load_modules(o.producer_repo, pinned=pinned)
        inputs, bkg = load_world_inputs(mods, o.npz, o.expect_npz_sha256, o.bkg, o.expect_bkg_sha256)
        res = fixval_check_dir(o.remade, o.saved, o.manifest, (o.pins_old, o.pins_new), rel, fix, mods, inputs, bkg)
        after = cap.origins_after(mods["_producer_dirs"], pinned, root=mods["_producer_root"])
    except cap.STOP_ERRORS as exc:
        print(json.dumps({"fixval": "STOP", "refused": cap.refusal(exc)}), flush=True)
        return RC_STOP
    res.update(pinned_code=pinned, module_origins=mods["_module_origins"], module_origins_after=after)
    res["pass"] = bool(res["pass"] and after["pass"])
    res["inputs"] = {"npz_sha256": o.expect_npz_sha256, "bkg_sha256": o.expect_bkg_sha256}
    res["producer_repo"] = str(o.producer_repo)
    ec.write_json_atomic(o.out, res)
    print(json.dumps({"fixval": "PASS" if res["pass"] else "FAIL", "n_checked": res["n_checked"],
                      "rows": [{"product": r["product"], "pass": r["pass"], "max_rel_a": r["identity"]["max_rel_a"],
                                "frac_fail_unfixed": r["power"]["frac_fail_unfixed"]} for r in res["rows"]]}),
          flush=True)
    return 0 if res["pass"] else RC_STOP


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["run"]:
        return run_main(argv[1:])
    if argv[:1] == ["fixval-check"]:
        return fixval_main(argv[1:])
    print(f"usage: {USAGE}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
