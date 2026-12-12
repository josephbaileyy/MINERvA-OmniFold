"""ENSEMBLE (A) at a KNOWN_ISSUES 113 fixed producer: ``ensemble_data``, byte-identical, run in this process with
recorded runtime swaps of its functions (the director's rulings, 2026-12-12).

At the fixed producer an MC-bootstrap replica (``s5p_numerics --pairs b:j`` with a bootstrap seed b: the seeds class,
centralstat139's set A) divides by the central's completeness, kept under ``s5c_unfold.COMP_KEY``. The frozen writer
recomputes the completeness from the replica's resampled ``w_truth`` (``row_operands``, then ``evw5d.driver_maps``),
so its C-GRID refuses such a member. ``ensemble_data.py``, ``ensemble_common.py`` and ``evw5d.py`` stay byte-identical
(their digests are what every existing validation binds); this module changes their behaviour only here, only as
listed, and only after checking that each target is the pinned file's own function.

The swaps (``SWAPS``):

1. ``row_operands``: for an input carrying COMP_KEY the prior (the completeness weights the driver maps, C-SELF and
   C-FLOW use) is ``s5c_unfold.completeness_weights(d)[mask]``; the unfolded weights are unchanged. Without COMP_KEY it
   returns the original's own result.
2. ``capture_unfold``: the original, inside ``s5c_unfold.completeness_forwarding()`` (fixval_core.forwarding), with its
   captured unfold input kept for swap 5.
3. ``wrapper_code_digests``: ensemble_data's and ensemble_common's digests plus this directory's (``fixval/*.py``), so
   run.json's ``wrapper_code_sha256`` names the code that ran, and the frozen ``validation_code`` (which compares it)
   binds a reference-free member only to a validation that ran through this module.

With ``--fix-validation`` only (a member against its saved v1 reference):

4. ``code_pins``: the reference's digests with the fix's declared files at their declared digests
   (``fixval_core.fix_code_guard``: each declared file tracked once at its declared digest, every undeclared recorded
   file equal to the reference, at least one real delta).
5. ``check_binding``: ens-build's identity on ``xsec_flat`` and the runtime power check, every other array and the meta
   under ``check_rerun`` (``fixval_core.fixval_compare``). c and c_b come from the captured unfold input; c is ALSO
   recomputed on CPU from the member's own MC, loaded again from the pinned ``--npz`` (``load_inputs``, then
   ``jittered`` at j), with c_b from the producer's MC stream at b: both must agree exactly, or the member refuses.
   The record is C-BIND, with ``kind: fix-validation``.

With ``--reference-free`` only (a production member citing a fix validation):

6. ``validation_code``: the original's checks, then the validation must be a fix validation of THIS fix, and the code
   set it executed must EQUAL the M' set computed from committed records (the v1 reference's recorded digests with the
   fix's declared files at their declared digests, as code_pins pins them); that M' set is returned.

    ens_data_fix.py (--fix-validation | --reference-free) --fix-files F --expect-fix-files-sha256 S -- <ensemble_data argv>
"""
from __future__ import annotations

import hashlib
import json
import sys
import types
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
_ENS = _HERE.parent
if str(_ENS) not in sys.path:
    sys.path.insert(0, str(_ENS))
# ensemble_data FIRST: ens_capture (imported by fixval_core) then finds it in sys.modules and keeps this module object,
# the one whose functions are swapped and whose main runs
import ensemble_data as ed  # noqa: E402

if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import fixval_core as fv  # noqa: E402

#: ensemble_data.py's bytes (the arrays-a login pins the same digest); a target is swapped only in these bytes
ED_SHA256 = "cbf4d99c61b1dd98540723129a087766350d3ca06bc4b97e2bf7108c75a7eac6"
#: each swap target, by name, with its first line in those bytes
TARGETS = {"row_operands": 704, "capture_unfold": 582, "wrapper_code_digests": 762, "code_pins": 534,
           "check_binding": 555, "validation_code": 948}
SWAPS = {fv.MODE: ("row_operands", "capture_unfold", "wrapper_code_digests", "code_pins", "check_binding"),
         "reference-free": ("row_operands", "capture_unfold", "wrapper_code_digests", "validation_code")}
WRITER = "s5p_numerics"
RC_STOP = ed.RC_STOP
USAGE = ("ens_data_fix.py (--fix-validation | --reference-free) --fix-files F --expect-fix-files-sha256 S "
         "-- <ensemble_data argv>")


def check_frozen() -> dict:
    """ensemble_data.py is the pinned bytes and every target is still its own function (not already replaced)."""
    path = Path(ed.__file__).resolve()
    have = hashlib.sha256(path.read_bytes()).hexdigest()
    if have != ED_SHA256:
        raise ec_refused(f"ensemble_data.py is {have}, not the pinned {ED_SHA256}: no swap is installed")
    for name, line in TARGETS.items():
        f = getattr(ed, name, None)
        code = getattr(f, "__code__", None)
        if not (isinstance(f, types.FunctionType) and f.__module__ == ed.__name__ and code is not None
                and Path(code.co_filename).resolve() == path and code.co_name == name and code.co_firstlineno == line):
            raise ec_refused(f"ensemble_data.{name} is not the pinned file's own function: no swap is installed")
    return {name: getattr(ed, name) for name in TARGETS}


def ec_refused(msg: str) -> Exception:
    return fv.ec.Refused(msg)


class Swapper:
    """The swaps for one invocation: ``kind`` (fv.MODE or "reference-free"), the fix's declared files, and the
    ensemble_data arguments (parsed by ensemble_data's own parse_cli)."""

    def __init__(self, kind: str, fix: dict, a):
        self.kind, self.fix, self.a = kind, fix, a
        self.orig = check_frozen()
        self.capture = None
        self.guard = None

    # 1
    def row_operands(self, inputs, pushes, table, base_mask, edges, jitter, flat_index):
        out = self.orig["row_operands"](inputs, pushes, table, base_mask, edges, jitter, flat_index)
        s5c = sys.modules.get("s5c_unfold")
        key = getattr(s5c, "COMP_KEY", None)
        if key is None or key not in inputs:
            return out
        coords, sample, _, weights = out
        mask = np.asarray(inputs["pass_truth"], bool)
        return coords, sample, np.asarray(s5c.completeness_weights(inputs))[mask], weights

    # 2
    def capture_unfold(self, writer, driver, argv):
        with fv.forwarding({"s5c_unfold": driver, "s5e_trace": sys.modules["s5e_trace"]}):
            out = self.orig["capture_unfold"](writer, driver, argv)
        self.capture = out
        return out

    # 3
    def wrapper_code_digests(self):
        return {**self.orig["wrapper_code_digests"](),
                **{f"fixval/{k}": v for k, v in sorted(fv.fixval_code_digests().items())}}

    # 4
    def code_pins(self, meta, repo, writer):
        self.guard = fv.fix_code_guard([self.a.reference], repo, self.fix)
        row = self.guard["rows"][0]
        if row["reference_files"] != {k: v for k, v in meta["code_sha256"].items()
                                      if isinstance(v, str) and fv._HEX64.fullmatch(v)}:
            raise ec_refused("fix validation: the guard's reference is not the reference ensemble_data read")
        return self.orig["code_pins"]({"code_sha256": row["files"]}, repo, writer)

    # 5
    def check_binding(self, writer, remade, saved, captured, relocation, lateral=False):
        if writer != WRITER or relocation or lateral:
            raise ec_refused(f"fix validation: {writer} with relocation {relocation!r} / lateral {lateral}: only "
                             f"{WRITER} bootstrap members are fix-validated")
        if self.capture is None or self.guard is None:
            raise ec_refused("fix validation: no captured unfold input or code guard")
        d = self.capture[0]
        c, c_b, check = self.member_c(d)
        row = fv.fixval_compare(remade, saved, "product", self.fix, c, c_b)
        same = bool(np.array_equal(np.ravel(captured, order="C"), remade["xsec_flat"]))
        return {"kind": fv.MODE, "fix": {k: self.fix[k] for k in ("path", "sha256", "pr", "head", "files")},
                "code_guard": self.guard, "completeness_check": check, "row": row, "captured_equals_remade": same,
                "pass": bool(row["pass"] and same and check["pass"])}

    def member_c(self, d: dict):
        """c and c_b from the captured unfold input, and c and c_b again on CPU from the member's own MC loaded from
        the pinned --npz (the producer's load_inputs, then jittered at j) and the producer's MC stream at b."""
        s5c, numerics = sys.modules["s5c_unfold"], sys.modules[WRITER]
        key = s5c.COMP_KEY
        if key not in d:
            raise ec_refused(f"fix validation: the captured unfold input has no {key}: not a member the fix reaches")
        _, args, _ = ed.producer_args(self.a.argv_json, WRITER)
        (b, j), = numerics.parse_pairs(args.pairs)
        if b is None:
            raise ec_refused("fix validation: the member has no bootstrap seed: the fix does not reach it")
        mask = np.asarray(d["pass_truth"], bool)
        c = fv.completeness(d["MCgen"], mask, np.asarray(d[key], float), d["denom_nd"], d["edges"])
        c_b = fv.completeness(d["MCgen"], mask, np.asarray(d["w_truth"], float), d["denom_nd"], d["edges"])
        inputs = s5c.load_inputs(args.npz)
        if j is not None:
            bz = np.load(args.bkg, allow_pickle=True)
            inputs, _ = numerics.jittered(inputs, {"bkg_reco": bz["bkg_reco"], "bkg_w": bz["bkg_w"],
                                                   "bkg_nd": bz["bkg_nd"]}, j)
        w = np.asarray(inputs["w_truth"], float)
        pt = np.asarray(inputs["pass_truth"], bool)
        c_cpu = fv.completeness(inputs["MCgen"], pt, w, inputs["denom_nd"], inputs["edges"])
        w_b = fv.replica_weights(sys.modules["s5n_pseudo"].bootstrap_replica, w, b)
        c_b_cpu = fv.completeness(inputs["MCgen"], pt, w_b, inputs["denom_nd"], inputs["edges"])
        check = {"b": b, "j": j, "comp_key_is_unresampled_w_truth": bool(np.array_equal(np.asarray(d[key], float), w)),
                 "mask_equal": bool(np.array_equal(mask, pt)), "c_equal": bool(np.array_equal(c, c_cpu)),
                 "c_b_equal": bool(np.array_equal(c_b, c_b_cpu))}
        check["pass"] = all(check[k] for k in ("comp_key_is_unresampled_w_truth", "mask_equal", "c_equal", "c_b_equal"))
        if not check["pass"]:
            raise ec_refused(f"fix validation: the captured completeness is not the CPU recomputation: {check}")
        return c, c_b, check

    # 6
    def validation_code(self, val, writer):
        ref_files = self.orig["validation_code"](val, writer)
        bind = val.get("controls", {}).get("C-BIND") if isinstance(val.get("controls"), dict) else None
        fix = bind.get("fix") if isinstance(bind, dict) else None
        if not isinstance(bind, dict) or bind.get("kind") != fv.MODE or not isinstance(fix, dict) or \
                any(fix.get(k) != self.fix[k] for k in ("sha256", "pr", "head", "files")):
            raise ec_refused("C-SAMECODE: the validation is not a fix validation of this fix")
        declared = self.fix["files"]
        mprime = {k: declared.get(k, v) for k, v in ref_files.items()}
        expected = {p.name: v for p, v in self.orig["code_pins"]({"code_sha256": mprime}, self.a.producer_repo,
                                                                  writer).items()}
        executed = val.get("code")
        ran = {Path(k).name: v for k, v in executed.items()} if isinstance(executed, dict) else None
        if ran != expected:
            raise ec_refused("C-SAMECODE: the code set the validation executed is not the M' set (the v1 reference's "
                             "recorded digests with the fix's declared files)")
        return mprime

    def install(self) -> None:
        for name in SWAPS[self.kind]:
            setattr(ed, name, getattr(self, name))

    def restore(self) -> None:
        for name, f in self.orig.items():
            setattr(ed, name, f)


def split(argv: list[str]):
    if "--" not in argv:
        raise ValueError("no -- before the ensemble_data argv")
    i = argv.index("--")
    own, rest = argv[:i], argv[i + 1:]
    kinds = [k for k in ("--fix-validation", "--reference-free") if k in own]
    if len(kinds) != 1:
        raise ValueError("exactly one of --fix-validation / --reference-free")
    kind = fv.MODE if kinds[0] == "--fix-validation" else "reference-free"
    opts = {}
    left = [x for x in own if x != kinds[0]]
    while left:
        flag = left.pop(0)
        if flag not in ("--fix-files", "--expect-fix-files-sha256") or not left or flag in opts:
            raise ValueError(f"unexpected or repeated option {flag!r}")
        opts[flag] = left.pop(0)
    if set(opts) != {"--fix-files", "--expect-fix-files-sha256"}:
        raise ValueError("--fix-files and --expect-fix-files-sha256 are required")
    return kind, opts, rest


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        kind, opts, rest = split(argv)
    except ValueError as exc:
        print(f"{exc}\nusage: {USAGE}", file=sys.stderr)
        return 2
    try:
        a = ed.parse_cli(rest)
        if a.writer != WRITER:
            raise ec_refused(f"--writer {a.writer}: only {WRITER} members are reached by the fix")
        if bool(a.reference_free) != (kind == "reference-free"):
            raise ec_refused(f"{kind} needs ensemble_data's {'--reference-free' if kind == 'reference-free' else 'reproduction'} mode")
        if kind == fv.MODE and a.definition != "135":
            raise ec_refused(f"fix validation on {a.definition}: a v1 reference exists on 135 only")
        if a.out is not None and Path(a.out).exists():
            # the frozen writer skips an existing target: a reused destination refuses here, before ensemble_data runs
            raise ec_refused(f"{a.out} already exists: a fixed run needs a fresh destination")
        fix = fv.read_fix_files(opts["--fix-files"], opts["--expect-fix-files-sha256"])
        sw = Swapper(kind, fix, a)
    except (fv.ec.Refused, OSError, ValueError, SystemExit) as exc:
        print(json.dumps({"ens_data_fix": "STOP", "refused": str(exc)}), flush=True)
        return RC_STOP
    sw.install()
    try:
        return ed.main(rest)
    finally:
        sw.restore()


if __name__ == "__main__":
    sys.exit(main())
