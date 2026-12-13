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

import ast
import csv
import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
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
#: each target's __defaults__ in those bytes (none has keyword-only defaults or a closure)
DEFAULTS = {"check_binding": (False,)}
_PY_KEY = re.compile(r"[a-zA-Z0-9_]+\.py")
SWAPS = {fv.MODE: ("row_operands", "capture_unfold", "wrapper_code_digests", "code_pins", "check_binding"),
         "reference-free": ("row_operands", "capture_unfold", "wrapper_code_digests", "validation_code")}
WRITER = "s5p_numerics"
RC_STOP = ed.RC_STOP
USAGE = ("ens_data_fix.py (--fix-validation | --reference-free) --fix-files F --expect-fix-files-sha256 S "
         "-- <ensemble_data argv>")


def _compiled(raw: bytes, filename: str) -> dict:
    """(name, first line) -> code object, for every function compiled from the pinned bytes."""
    out, todo = {}, [compile(raw, filename, "exec", dont_inherit=True)]
    while todo:
        code = todo.pop()
        for const in code.co_consts:
            if isinstance(const, types.CodeType):
                out[(const.co_name, const.co_firstlineno)] = const
                todo.append(const)
    return out


def check_frozen() -> dict:
    """ensemble_data.py is the pinned bytes and every target is still its own function: its code object EQUALS the one
    compiled from those bytes (read 1 of arrays-a, BLOCKER 2: a replaced ``__code__`` that keeps its name and first
    line), with the pinned defaults, no closure, and ensemble_data's own globals."""
    path = Path(ed.__file__).resolve()
    raw = path.read_bytes()
    have = hashlib.sha256(raw).hexdigest()
    if have != ED_SHA256:
        raise ec_refused(f"ensemble_data.py is {have}, not the pinned {ED_SHA256}: no swap is installed")
    compiled = _compiled(raw, str(path))
    for name, line in TARGETS.items():
        f = getattr(ed, name, None)
        code = getattr(f, "__code__", None)
        if not (isinstance(f, types.FunctionType) and f.__module__ == ed.__name__ and code is not None
                and Path(code.co_filename).resolve() == path and code.co_name == name and code.co_firstlineno == line
                and code == compiled.get((name, line)) and _typed_equal(f.__defaults__, DEFAULTS.get(name))
                and f.__kwdefaults__ is None and f.__closure__ is None and f.__globals__ is vars(ed)):
            raise ec_refused(f"ensemble_data.{name} is not the pinned file's own function: no swap is installed")
    _frozen_globals(raw, path, compiled)
    return {name: getattr(ed, name) for name in TARGETS}


# module-level names ensemble_data itself changes after import: _FENCE (install_fence fills it in place) and
# _previous_bytecode (sys.dont_write_bytecode as it was during the import)
RUNTIME_NAMES = frozenset({"_FENCE", "_previous_bytecode"})


def _module_statements(body: list):
    """The statements an import of the module runs at top level, a ``try``'s blocks included (``import
    ensemble_common as common`` sits in one: the delta read of arrays-a, B2)."""
    for node in body:
        if isinstance(node, ast.Try):
            yield from _module_statements(node.body + node.orelse + node.finalbody)
        else:
            yield node


def _typed_equal(have, want) -> bool:
    """Equal with the same types, element by element (the delta read, B2: a truthy default that == False)."""
    if isinstance(want, tuple):
        return type(have) is tuple and len(have) == len(want) and all(_typed_equal(h, w) for h, w in zip(have, want))
    return type(have) is type(want) and have == want


def _frozen_globals(raw: bytes, path: Path, compiled: dict) -> None:
    """The rest of ensemble_data's module namespace is the pinned file's own (the delta read of arrays-a, B2: a target
    is its own function but calls a replaced ``ed.common``): every top-level function is the compiled code with its
    literal defaults, no closure and these globals; every top-level import is the module ``sys.modules`` holds under
    its name; every top-level NAME = <literal> still holds that literal, typed."""
    g = vars(ed)
    for node in _module_statements(ast.parse(raw, str(path)).body):
        if isinstance(node, ast.FunctionDef):
            f = g.get(node.name)
            if node.decorator_list:                           # contextlib.contextmanager: the function it wraps
                f = getattr(f, "__wrapped__", None)
            code = getattr(f, "__code__", None)
            try:
                want = tuple(ast.literal_eval(d) for d in node.args.defaults) or None
            except ValueError:
                want = Ellipsis                               # a non-literal default: the code check alone
            first = node.decorator_list[0].lineno if node.decorator_list else node.lineno
            if not (isinstance(f, types.FunctionType) and code is not None and f.__globals__ is g
                    and f.__closure__ is None and code == compiled.get((node.name, first))
                    and (want is Ellipsis or _typed_equal(f.__defaults__, want))):
                raise ec_refused(f"ensemble_data.{node.name} is not the pinned file's own function: no swap is "
                                 "installed")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.asname or alias.name.partition(".")[0]
                module = alias.name if alias.asname else name
                if g.get(name) is not sys.modules.get(module) or g.get(name) is None:
                    raise ec_refused(f"ensemble_data.{name} is not the module {module}: no swap is installed")
        elif isinstance(node, ast.ImportFrom) and node.module != "__future__":
            source = sys.modules.get(node.module)
            for alias in node.names:
                name = alias.asname or alias.name
                if source is None or g.get(name, Ellipsis) is not getattr(source, alias.name, None):
                    raise ec_refused(f"ensemble_data.{name} is not {node.module}.{alias.name}: no swap is installed")
        elif isinstance(node, ast.ClassDef):
            c = g.get(node.name)
            if not (isinstance(c, type) and c.__module__ == ed.__name__ and c.__qualname__ == node.name
                    and c.__doc__ == ast.get_docstring(node, clean=False)
                    and c.__bases__ == tuple(eval(compile(ast.Expression(b), str(path), "eval"), dict(g))
                                             for b in node.bases)
                    and set(vars(c)) <= {"__module__", "__qualname__", "__doc__", "__firstlineno__",
                                         "__static_attributes__", "__weakref__", "__dict__"}):
                raise ec_refused(f"ensemble_data.{node.name} is not the pinned file's class: no swap is installed")
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], (ast.Name,
                                                                                                    ast.Tuple)):
            target = node.targets[0]
            names = [target.id] if isinstance(target, ast.Name) else [getattr(e, "id", None) for e in target.elts]
            try:
                value = ast.literal_eval(node.value)
            except ValueError:
                # a computed value (REPO, ROSTER, FENCE, READ_ERRORS, ...): what its pinned expression gives now, in
                # ensemble_data's checked namespace
                value = eval(compile(ast.Expression(node.value), str(path), "eval"), dict(g))
            wants = [value] if isinstance(target, ast.Name) else list(value)
            if None in names or len(wants) != len(names):
                raise ec_refused("ensemble_data.py has a top-level assignment this check cannot read: no swap is "
                                 "installed")
            for name, want in zip(names, wants):
                if name not in RUNTIME_NAMES and not _typed_equal(g.get(name, Ellipsis), want):
                    raise ec_refused(f"ensemble_data.{name} is not the pinned file's value: no swap is installed")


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
        # the member's producer argv, read ONCE before ensemble_data runs (read 1 of arrays-a, BLOCKER 1: swap 5 must
        # not reread a task file that could change during the run); its bytes' sha256 is recorded by swap 5
        self.args = self.argv_sha256 = None
        if getattr(a, "argv_json", None) is not None:
            _, self.args, self.argv_sha256 = ed.producer_args(_Bytes(a.argv_json, Path(a.argv_json).read_bytes()),
                                                              WRITER)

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
        row = fv.fixval_compare(remade, saved, Path(self.a.reference).name, self.fix, c, c_b)
        # the frozen check_binding's own capture checks: bits AND shape (read 1 of arrays-a, MAJOR 6)
        same = bool(ed.evw.same_bits(np.ravel(captured, order="C"), remade["xsec_flat"]))
        same_shape = bool(tuple(remade["shape"]) == np.shape(captured))
        return {"kind": fv.MODE, "fix": {k: self.fix[k] for k in ("path", "sha256", "pr", "head", "files")},
                "code_guard": self.guard, "completeness_check": check, "row": row, "captured_equals_remade": same,
                "captured_shape_equals_remade": same_shape,
                "pass": bool(row["pass"] and same and same_shape and check["pass"])}

    def member_c(self, d: dict):
        """c and c_b from the captured unfold input, and c and c_b again on CPU from the member's own MC loaded from
        the pinned --npz (the producer's load_inputs, then jittered at j) and the producer's MC stream at b."""
        s5c, numerics = sys.modules["s5c_unfold"], sys.modules[WRITER]
        key = s5c.COMP_KEY
        if key not in d:
            raise ec_refused(f"fix validation: the captured unfold input has no {key}: not a member the fix reaches")
        if self.args is None:
            raise ec_refused("fix validation: the member names no --argv-json")
        args = self.args
        (b, j), = sys.modules[WRITER].parse_pairs(args.pairs)
        if b is None:
            raise ec_refused("fix validation: the member has no bootstrap seed: the fix does not reach it")
        mask = np.asarray(d["pass_truth"], bool)
        c = fv.completeness(d["MCgen"], mask, np.asarray(d[key], float), d["denom_nd"], d["edges"])
        c_b = fv.completeness(d["MCgen"], mask, np.asarray(d["w_truth"], float), d["denom_nd"], d["edges"])
        # the pinned inputs, read once from bytes hashed against the member's own argv (read 1 of arrays-a, BLOCKER 1)
        inputs = s5c.load_inputs(io.BytesIO(_pinned(args.npz, args.expect_npz_sha256)))
        if j is not None:
            bz = np.load(io.BytesIO(_pinned(args.bkg, args.expect_bkg_sha256)), allow_pickle=True)
            inputs, _ = numerics.jittered(inputs, {"bkg_reco": bz["bkg_reco"], "bkg_w": bz["bkg_w"],
                                                   "bkg_nd": bz["bkg_nd"]}, j)
        w = np.asarray(inputs["w_truth"], float)
        pt = np.asarray(inputs["pass_truth"], bool)
        c_cpu = fv.completeness(inputs["MCgen"], pt, w, inputs["denom_nd"], inputs["edges"])
        w_b = fv.replica_weights(sys.modules["s5n_pseudo"].bootstrap_replica, w, b)
        c_b_cpu = fv.completeness(inputs["MCgen"], pt, w_b, inputs["denom_nd"], inputs["edges"])
        # per row and per dtype, not per bin only (read 1 of arrays-a, MAJOR 4: swapped Poisson counts, or a jitter, can
        # keep every bin's c and c_b)
        check = {"b": b, "j": j, "argv_sha256": self.argv_sha256,
                 "comp_key_is_unresampled_w_truth": _same(d[key], inputs["w_truth"]),
                 "mask_equal": _same(d["pass_truth"], inputs["pass_truth"]),
                 "mc_rows_equal": _same(d["MCgen"], inputs["MCgen"]),
                 "replica_weights_equal": _same(d["w_truth"], w_b.astype(np.asarray(inputs["w_truth"]).dtype)),
                 "c_equal": bool(np.array_equal(c, c_cpu)), "c_b_equal": bool(np.array_equal(c_b, c_b_cpu))}
        check["pass"] = all(check[k] for k in ("comp_key_is_unresampled_w_truth", "mask_equal", "mc_rows_equal",
                                               "replica_weights_equal", "c_equal", "c_b_equal"))
        if not check["pass"]:
            raise ec_refused(f"fix validation: the captured completeness is not the CPU recomputation: {check}")
        return c, c_b, check

    # 6
    def validation_code(self, val, writer):
        # a reference-free member must be one the fix reaches: one data pair with a bootstrap seed (s5p_numerics'
        # parse_pairs grammar, "b:j" with "-" for none; read 1 of arrays-a, MAJOR 5). Checked here, before the writer
        # is imported, on the argv read once at the start
        items = self.args.pairs.split(",") if self.args is not None else []
        if len(items) != 1 or items[0].split(":")[0] == "-":
            raise ec_refused("C-SAMECODE: a reference-free member must be ONE data pair with a bootstrap seed: the fix "
                             "does not reach it otherwise")
        ref_files = self.orig["validation_code"](val, writer)
        bind = val.get("controls", {}).get("C-BIND") if isinstance(val.get("controls"), dict) else None
        fix = bind.get("fix") if isinstance(bind, dict) else None
        if not isinstance(bind, dict) or bind.get("kind") != fv.MODE or not isinstance(fix, dict) or \
                any(fix.get(k) != self.fix[k] for k in ("sha256", "pr", "head", "files")):
            raise ec_refused("C-SAMECODE: the validation is not a fix validation of this fix")
        # the validation's wrapper snapshot is the task the frozen runner read (the delta read of arrays-a, B1)
        cc = bind.get("completeness_check")
        if not isinstance(cc, dict) or cc.get("argv_sha256") is None or cc.get("argv_sha256") != val.get("task_argv_sha256"):
            raise ec_refused("C-SAMECODE: the validation's argv snapshot is not the task its runner read")
        # the M' set from COMMITTED records (read 1 of arrays-a, BLOCKER 3 and MAJOR 8): the cited validation's reference
        # is the pinned 135 release manifest's product, read from this deploy's repo at its sha256, and swap 4's own
        # guard runs on it (every declared file tracked once at its declared digest, present in the reference or not)
        ref_path = committed_reference(val)
        try:
            guard = fv.fix_code_guard([ref_path], self.a.producer_repo, self.fix)
        finally:
            shutil.rmtree(ref_path.parent, ignore_errors=True)
        row = guard["rows"][0]
        if {k: v for k, v in row["reference_files"].items() if _PY_KEY.fullmatch(k)} != ref_files:
            raise ec_refused("C-SAMECODE: the validation's reference_code_sha256 is not its committed reference's")
        mprime = row["files"]
        expected = {p.name: v for p, v in self.orig["code_pins"]({"code_sha256": mprime}, self.a.producer_repo,
                                                                  writer).items()}
        executed = val.get("code")
        ran = {Path(k).name: v for k, v in executed.items()} if isinstance(executed, dict) else None
        if ran != expected:
            raise ec_refused("C-SAMECODE: the code set the validation executed is not the M' set (the v1 reference's "
                             "recorded digests with the fix's declared files)")
        return mprime

    def install(self) -> None:
        try:
            for name in SWAPS[self.kind]:
                setattr(ed, name, getattr(self, name))
        except BaseException:
            self.restore()        # an interrupted install leaves no partial swap (read 1 of arrays-a, MINOR 11)
            raise

    def restore(self) -> None:
        for name, f in self.orig.items():
            setattr(ed, name, f)


class _Bytes:
    """A path whose read_bytes() returns bytes already read (ensemble_data.producer_args reads ``path.read_bytes()``)."""

    def __init__(self, path, raw: bytes):
        self.path, self.raw = Path(path), raw

    def read_bytes(self) -> bytes:
        return self.raw

    def __fspath__(self):
        return str(self.path)


def _pinned(path, sha: str) -> bytes:
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ec_refused(f"{path} is not the bytes the member's argv pins ({sha})")
    return raw


def _same(a, b) -> bool:
    """dtype, shape and bits."""
    a, b = np.asarray(a), np.asarray(b)
    return bool(a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes())


def committed_reference(val: dict) -> Path:
    """The cited validation's reference: one row of the pinned 135 release manifest (by file name), at the digest the
    validation recorded, read from this deploy's repo at the manifest's ``repo:`` location and hashed."""
    name = Path(str(val.get("reference") or "")).name
    raw = fv.cap._pinned(fv.cap.RELEASE, fv.cap.RELEASE_SHA, "the 135 release manifest").decode()
    rows = [(r["sha256"], r["location"]) for r in csv.DictReader(io.StringIO(raw), delimiter="\t")
            if r.get("file_name") == name and r.get("content") == fv.cap.RELEASE_CONTENT]
    if len(rows) != 1:
        raise ec_refused(f"C-SAMECODE: the validation's reference {name!r} is not one product of the 135 release")
    (sha, location), = rows
    if val.get("reference_sha256") != sha or not location.startswith("repo:"):
        raise ec_refused(f"C-SAMECODE: the validation's reference {name} is not the release's committed bytes")
    path = Path(ed.REPO) / location[len("repo:"):]
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ec_refused(f"C-SAMECODE: {path} is not the release's {sha}")
    # read ONCE (the delta read of arrays-a, B3): the guard reads a private copy of the bytes just hashed
    copy = Path(tempfile.mkdtemp(prefix="edf-ref-")) / name
    copy.write_bytes(data)
    return copy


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
        if a.make_table:
            raise ec_refused("--make-table is a preparation step: run it with plain ensemble_data")
        # the frozen fence first, as ensemble_data.main runs it, before anything is probed or opened (read 1 of
        # arrays-a, MAJOR 7); then a reused destination, even a dangling symlink, refuses before ensemble_data runs
        protected = tuple(Path(x) for x in ed.evw.strict_json(ed.pinned_bytes(ed.FENCE, ed.FENCE_SHA))
                          ["cov2d_protected_paths"])
        protected = tuple(dict.fromkeys([*protected, *(x.resolve() for x in protected)]))
        ed.check_paths([Path(opts["--fix-files"]), *([Path(a.out)] if a.out is not None else []),
                        *([Path(a.argv_json)] if a.argv_json is not None else [])], protected)
        if a.out is not None:
            ed.absent(a.out)
        fix = fv.read_fix_files(opts["--fix-files"], opts["--expect-fix-files-sha256"])
        sw = Swapper(kind, fix, a)
    except (fv.ec.Refused, ed.Stop, OSError, ValueError, TypeError, KeyError, SystemExit) as exc:
        print(json.dumps({"ens_data_fix": "STOP", "refused": str(exc)}), flush=True)
        return RC_STOP
    sw.install()
    try:
        rc = run_frozen(rest)
    finally:
        sw.restore()
    return after_run(sw, a, rc)


def run_frozen(rest: list) -> int:
    """The frozen runner's own main, with the swaps installed (the one seam the tests replace: ensemble_data.main
    itself is checked unreplaced by check_frozen)."""
    return ed.main(rest)


def after_run(sw: "Swapper", a, rc: int) -> int:
    """The task the frozen runner read is the wrapper's snapshot (the delta read of arrays-a, B1): run.json's
    task_argv_sha256 must be the sha256 of the bytes Swapper read, or the invocation STOPs whatever ed.main returned."""
    run = Path(a.out) / "run.json" if a.out is not None else None
    if run is None or not run.is_file():
        # publish_verdict writes run.json for PASS and FAIL: a 0 without one is no verdict; a refusal has none
        if rc == 0:
            print(json.dumps({"ens_data_fix": "STOP", "refused": "the runner returned 0 with no run.json"}), flush=True)
            return RC_STOP
        return rc
    try:
        task = json.loads(run.read_text()).get("task_argv_sha256")
    except (OSError, ValueError, AttributeError) as exc:
        task = f"unreadable: {exc}"
    if task != sw.argv_sha256:
        print(json.dumps({"ens_data_fix": "STOP", "refused": f"the runner read task {task}, not the wrapper's "
                          f"snapshot {sw.argv_sha256}"}), flush=True)
        return RC_STOP
    return rc


if __name__ == "__main__":
    sys.exit(main())
