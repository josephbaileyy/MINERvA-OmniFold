#!/usr/bin/env python3
"""ENSEMBLE (B): the union-grid capture shared by the wrappers of writers that unfold through ``s5c_unfold.unfold``
and write through ``s5n_pseudo.write_product`` (``ll5d_b`` and ``s5n_pseudo``). DRAFT against ENSEMBLE-DECLARATION.md
@ f792d67f, §3 and §5; it binds nothing.

The writer's ``main`` runs unchanged. Three module attributes are replaced, in this process only, by pass-through
wrappers that return exactly what the originals return:

* ``s5c_unfold.unfold`` (with ``s5c_unfold.onc.omnifold_loop`` replaced for the duration of each call): keeps, for
  the last unfold, the truth coordinates of the unfolding MC's ``pass_truth`` rows and their final weights
  ``wpush * w_truth`` (the expression the driver histograms, ``s5c_unfold.py:138``), with the returned ``xs``.
* ``s5n_pseudo.true_xsec``: keeps, for the last call, the truth rows ``is_b & pass_truth``, their coordinates and their
  numerator weights ``2 * w_truth * r`` (``s5n_pseudo.py:170-186``), with the returned ``x_true``. Both writers' truths
  go through it: ``s5n_pseudo.build_pseudo`` directly, ``ll5d_b`` through ``fd_1b_toys.build_full``.
* ``s5n_pseudo.write_product``: calls the original, then, if it returned 0, writes the SIDE file for that product.

Those are the defaults. A writer with its own unfold or truth function names them instead (``UnionCapture``'s
``unfold_target``, ``onc`` and ``truth_target``): pv-ladder uses ``pvl_unfold.unfold`` with ``pvl_unfold.onc`` and
``pvl_lib.closure_inputs`` (``rows_closure_inputs``).

The side file is matched to the product by VALUE: the captured ``xs`` must equal the product's ``xsec_flat`` bit for
bit, and for a product with ``xtrue_flat`` the captured ``x_true`` must equal it bit for bit. No match, or two
different matches, is a refusal. This is what binds a side file to its product; the order of calls is not trusted.
A truth capture serves ONE product write: a product with ``xtrue_flat`` that follows any product write (with or
without a truth, refused or not) with no truth call in between is refused, since equal fine totals cannot show that its truth rows are the captured ones (a skipped truth hook; codex-school
read 1 of decision (A), finding 4). A writer that computes one truth and writes several products from it
(``s5n_pseudo --bootstrap-seeds``) declares ``truth_reuse_key``: a function of the product's meta naming the truth it
was made from. A capture is then reused only by products whose key equals the first one's.

Per product, before the side file gets its final name:
* C-IDX: the rows' fine index (``s5e_trace.flat_index``, histogramdd's convention) gives, cell by cell, exactly the
  unweighted counts of ``np.histogramdd`` on the same rows and edges (integers: equality, not a tolerance).
* C-UNION (a), for the result and, where present, the truth (``ensemble_common.check_union``), on the side file AS
  READ BACK from its partial file (C-READBACK), never on the in-memory histogram.
* C-UNION (b), for the result and, where present, the truth, after each C-UNION (a) (ENSEMBLE §5: on EVERY side file;
  §6: on every member; the director's decision (A), 2026-12-09): ``ensemble_data.check_union_published``, a second
  code path that sums the captured rows directly into MINERvA's 14 pT bins x p∥ x the three hadronic axes, with each
  row's weight phi_f * w recomputed from the captured rows and fine cross section, never from the union histogram,
  and compares it per hadronic cell with the union histogram's projection onto the same bins (``UNION_RTOL``). A
  delta moved between two slivers of one fine pT bin keeps C-UNION (a) and fails here. Like (a) it runs on the
  saved histogram and saved union edges as read back, as ``ensemble_data``'s own side file does. Its result goes in
  the run record's controls (``result_union_b``, ``truth_union_b``).
* C-LINK, on the side file and the product both as read back.
Only then is the partial renamed to the side file. A failure writes ``STOP-<product>.json`` in the side directory,
removes the partial, leaves no side file, and raises ``ensemble_common.Refused``,
which ends the writer's job: the class is then incomplete (C-COMPLETE), reported unrepaired.

The side file links to its product by ``product_identity_sha256`` (``ensemble_common.product_identity_sha256``: the
product's non-meta arrays and its meta minus exactly PER_RUN), never by the raw file sha256, which changes with
``slurm_job`` (``s5p_numerics.py:203-217``; declaration rev 4, C-REPEAT and C-LINK). The raw sha256 goes in the run
record only. Every side file
carries ``definition`` (``135`` or ``139``, declaration §0.1), which the wrapper is given and never infers.

The side files go in a SUBDIRECTORY of the writer's out directory (``SIDE_DIR``), so that no glob of the writer's own
product names (``ll5d_<truth>_toy_*.npz`` and the like) can match one.

MEASURES: nothing by itself. CANNOT AUTHORIZE: any change to a writer, a product or a reported number.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import stat
import subprocess
import sys
import tempfile
import types
import zipfile
from contextlib import ExitStack, contextmanager
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import ensemble_common as ec  # noqa: E402


def _import_union_published():
    """``ensemble_data`` (for ``check_union_published``, C-UNION (b)), imported with ``sys.path`` and
    ``sys.modules`` restored afterwards. ``ensemble_data`` puts the wrapper checkout's ``nd-unfolding``, ``evw5d`` and
    ``2d-unfolding`` first on ``sys.path`` when it is imported (``ensemble_data.py:33-36``), and ``evw5d`` registers
    the wrapper's ESS module as ``sys.modules["ess_capture"]`` (``evw5d.py:88``). Left there, either would serve the
    wrapper checkout's modules to the writer's own (lazy) imports, against the producer-first deploy rule
    (``producer_first``). So every module the import adds from the wrapper checkout is dropped from ``sys.modules``
    again, and an entry it replaced is put back; the objects stay referenced by the returned module (the checker's
    globals), and the standard library and numpy modules it loads stay loaded. A wrapper checkout without the pinned
    ESS file, or with other bytes, refuses here, at import, for every command (``evw5d._load_ess``)."""
    root = _HERE.parents[1]
    saved_path, saved_mods = list(sys.path), dict(sys.modules)
    try:
        import ensemble_data
    finally:
        sys.path[:] = saved_path
        for name, mod in list(sys.modules.items()):
            if name in saved_mods:
                if mod is not saved_mods[name]:
                    sys.modules[name] = saved_mods[name]
                continue
            f = getattr(mod, "__file__", None)
            if f and Path(f).resolve().is_relative_to(root):
                del sys.modules[name]
    return ensemble_data


_ensemble_data = _import_union_published()
for _mod, _want in ((_ensemble_data, _HERE / "ensemble_data.py"),
                    (_ensemble_data.evw, _HERE.parent / "evw5d" / "evw5d.py")):
    if Path(_mod.__file__).resolve() != _want.resolve():   # a cached module of the same name, from elsewhere
        raise SystemExit(f"ens_capture: {_mod.__name__} was loaded from {_mod.__file__}, not {_want}: refusing")
if Path(_ensemble_data.evw.ESS_PATH).resolve() != (_HERE.parent / "ess_e" / "ess_capture.py").resolve():
    raise SystemExit(f"ens_capture: evw5d's ESS_PATH is {_ensemble_data.evw.ESS_PATH}: refusing")
check_union_published = _ensemble_data.check_union_published
# the files C-UNION (b) executes, recorded with the wrapper's own in code_digests
UNION_B_FILES = {"ensemble_data.py": Path(_ensemble_data.__file__).resolve(),
                 "evw5d.py": Path(_ensemble_data.evw.__file__).resolve(),
                 "ess_capture.py": Path(_ensemble_data.evw.ESS_PATH).resolve()}

# C-INPUT's 139 receipts are files tracked in the wrapper's own checkout (design note, C-INPUT)
RECEIPT_REPO = _HERE.parents[1]
SIDE_DIR = "ensemble-union"
SIDE_SUFFIX = ".union.npz"
SCHEMA_SIDE = ec.SCHEMA_UNION


# ---------------------------------------------------------------------------------- O_NOATIME reads of shared inputs
# Here, not in ensemble_common: ensemble_common.py and ensemble_data.py are ensemble_data's wrapper_code_digests, which
# every 135 validation binds (C-SAMECODE); a byte there voids them (the director, 2026-12-11).

NOATIME = getattr(os, "O_NOATIME", 0)
NEED_NOATIME = sys.platform.startswith("linux")     # where the jobs run: never a silent plain read there


def open_noatime(p: Path):
    """A binary file object on ``p`` opened O_RDONLY | O_NOATIME, for the wrapper's own reads of a SHARED input: a plain
    read moves the input's atime under a sibling member's atime guard (LL5D re-smoke 3, 2026-12-11: two of three
    members exited 8 on of_inputs_5d.npz, its atime moved during the members' start). On Linux a python without os.O_NOATIME refuses; an EPERM (a file the caller
    does not own) is raised, never retried as a plain read. Off Linux (the laptop's tests) the read is plain."""
    if NEED_NOATIME and not NOATIME:
        raise ec.Refused("no os.O_NOATIME on Linux: refusing a plain read of a shared input")
    fd = os.open(p, os.O_RDONLY | NOATIME)
    try:
        return os.fdopen(fd, "rb")
    except BaseException:                   # e.g. a directory: the descriptor is closed, never leaked (HIGH read 1)
        os.close(fd)
        raise


def sha256_file_noatime(p: Path) -> str:
    """ensemble_common.sha256_file through open_noatime."""
    h = hashlib.sha256()
    with open_noatime(p) as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def read_bytes_noatime(p: Path) -> bytes:
    """Path.read_bytes through open_noatime."""
    with open_noatime(p) as fh:
        return fh.read()


def _unlink_quietly(p: Path) -> None:
    """Remove p if present; a failure to remove it must not mask the error being raised (the STOP marker that
    _write_product writes then fails the product in complete())."""
    try:
        Path(p).unlink(missing_ok=True)
    except OSError:
        pass


def side_path(product: Path) -> Path:
    product = Path(product)
    stem = product.name[:-4] if product.name.endswith(".npz") else product.name
    return product.parent / SIDE_DIR / (stem + SIDE_SUFFIX)


def attempt_node() -> dict:
    """Where this attempt ran, for its run record and STOP file: C-REPEAT ("on ANOTHER node") and V2-F2D section 3.4
    need it (tier3-design, 2026-12-08). The same two keys as ensemble_data's record (ibu-chi, 2026-12-08), so one
    verifier reads every class. `node` is null off Slurm; the class verifier refuses a null one. Never in a side
    file, whose meta a repeat on another node must reproduce."""
    return {"node": os.environ.get("SLURMD_NODENAME"), "hostname": socket.gethostname()}


def stop_path(product: Path) -> Path:
    product = Path(product)
    return product.parent / SIDE_DIR / f"STOP-{product.name}.json"


def code_digests(extra: dict | None = None) -> dict:
    """sha256 of the wrapper's own files, of ensemble_common and of the files C-UNION (b) executes
    (``UNION_B_FILES``): recorded in every side file's meta."""
    files = {"ens_capture.py": Path(__file__).resolve(), "ensemble_common.py": Path(ec.__file__).resolve(),
             **UNION_B_FILES}
    files.update(extra or {})
    return {k: hashlib.sha256(Path(p).read_bytes()).hexdigest() for k, p in files.items()}


def _bitwise(a, b) -> bool:
    a, b = np.asarray(a, np.float64).ravel(order="C"), np.asarray(b, np.float64).ravel(order="C")
    return a.shape == b.shape and a.tobytes() == b.tobytes()


def check_idx(coords, fine_index, edges) -> dict:
    """C-IDX: bincount of the fine index equals np.histogramdd's unweighted counts, cell by cell, exactly."""
    fi = np.asarray(fine_index, np.int64)
    shape = tuple(len(e) - 1 for e in edges)
    n = int(np.prod(shape))
    ours = np.bincount(fi[fi >= 0], minlength=n)
    hd, _ = np.histogramdd(np.asarray(coords), bins=[np.asarray(e, float) for e in edges])
    hd = hd.ravel(order="C")
    ok = bool(ours.size == n and np.array_equal(ours.astype(np.float64), hd))
    return {"pass": ok, "rows_inside": int((fi >= 0).sum()), "rows_outside": int((fi < 0).sum()),
            "cells_differing": int(np.sum(ours.astype(np.float64) != hd)) if ours.size == n else None}


def rows_true_xsec(args, kwargs, x_true):
    """s5n_pseudo.true_xsec(inputs, is_b, r): numerator 2 * w_truth * r over is_b & pass_truth (s5n_pseudo.py:177-180)."""
    inputs, is_b, r = args
    return inputs["MCgen"], np.asarray(is_b, bool) & np.asarray(inputs["pass_truth"], bool), inputs["w_truth"], r, 2.0, x_true


def rows_closure_inputs(args, kwargs, result):
    """pvl_lib.closure_inputs(inputs, r) -> (exp, x_true): numerator w_truth * r over pass_truth (pvl_lib.py:261-263)."""
    inputs, r = args
    return inputs["MCgen"], np.asarray(inputs["pass_truth"], bool), inputs["w_truth"], r, 1.0, result[1]


class UnionCapture:
    """Install with ``with cap.installed():`` around the writer's ``main``. ``flat_index`` is s5e_trace.flat_index;
    the modules are passed in so that a test can pass stand-ins."""

    def __init__(self, s5c_unfold, s5n_pseudo, flat_index, writer: str, extra_code: dict | None = None,
                 unfold_target=None, onc=None, truth_target=None, *, definition: str, truth_reuse_key=None,
                 side_meta_extra: dict | None = None, normalization: dict | None = None, dry_run: bool = False,
                 s5e_trace=None):
        """normalization: ``normalization(a.npz, mode)`` of the writer's --npz, read before the writer; every side file
        carries it, bound to the product's recorded input_npz_sha256 (required: a capture without one refuses).
        unfold_target: (module, attribute) of the function that runs ONE OmniFold loop and histograms
        wpush * w_truth over its first argument's pass_truth rows (default ``s5c_unfold.unfold``; pv-ladder:
        ``pvl_unfold.unfold``). onc: the omnifold_nn_core module that function calls (default ``s5c_unfold.onc``).
        truth_target: (module, attribute, rows) where rows(args, kwargs, result) gives (MCgen, row mask, w_truth, r,
        factor, x_true) (default ``s5n_pseudo.true_xsec`` with ``rows_true_xsec``).
        truth_reuse_key: None (each truth capture serves one product with xtrue_flat), or a function of a product's
        meta whose value (compared as sorted JSON) must be equal for every product that reuses one capture.
        dry_run: ENS_DRY_RUN's stop (``dry_run_switch``). Installed, it raises ``ec.DryRunStop`` BEFORE the writer's
        first estimator step: ``s5e_trace.measured_side``, ``s5n_pseudo.refine``, the unfold target, or (the second
        net) ``onc.omnifold_loop``, whichever is entered first (``DRY_STEPS``). Each is replaced as a module
        attribute, which every caller on the four writers' paths resolves at call time. s5e_trace: that module,
        required for a dry run."""
        self.s5c, self.s5n, self.flat_index = s5c_unfold, s5n_pseudo, flat_index
        self.dry_run, self.s5e_trace, self.dry_step = bool(dry_run), s5e_trace, None
        if self.dry_run and s5e_trace is None:
            raise ec.Refused("a dry run needs s5e_trace, whose measured_side is one of its stops")
        self.unfold_target = unfold_target or (s5c_unfold, "unfold")
        self.onc = onc if onc is not None else s5c_unfold.onc
        self.truth_target = truth_target or (s5n_pseudo, "true_xsec", rows_true_xsec)
        if definition not in ec.DEFINITIONS:
            raise ec.Refused(f"definition {definition!r} is not one of {ec.DEFINITIONS}")
        self.writer = writer
        self.definition = definition
        self.extra_code = extra_code or {}
        self.result = None          # (MCgen, pass_truth, w_truth, wpush, xs_flat, edges) of the last unfold
        self.n_unfolds_since_write = 0
        self.truth = None           # (MCgen, row mask, w_truth, r, factor, xtrue_flat) of the last truth call
        self.truth_reuse_key = truth_reuse_key
        # the reference-free mode's input_manifest_sha256 (RunMode.side_meta_extra), in every side file's meta
        self.side_meta_extra = dict(side_meta_extra or {})
        if set(self.side_meta_extra) - {"input_manifest_sha256"}:
            raise ec.Refused(f"undeclared side meta fields {sorted(self.side_meta_extra)}")
        if not isinstance(normalization, dict) or set(normalization) - ec.NORMALIZATION_FIELDS or (
                set(ec.NORMALIZATION_FIELDS) - set(normalization) - {"input_npz_sha256"}):
            raise ec.Refused("a capture needs the --npz's normalization (data_pot, n_nucleons, flux sha256)")
        self.normalization = dict(normalization)
        self.truth_uses, self.truth_key = 0, None   # product writes since the last truth capture, and their key
        self._truth_bound = False
        self.written: list[dict] = []
        self._orig = {}

    # -------------------------------------------------------------------------------------- the pass-throughs

    def _dry_stop(self, step: str):
        """The hook that replaces one estimator entry in a dry run: it never calls the real function."""
        def stop(*args, **kwargs):
            if self.dry_step is None:
                self.dry_step = step
            raise ec.DryRunStop(step)
        return stop

    def _unfold(self, unf_in, *args, **kwargs):
        if self.dry_run:
            self._dry_stop("unfold")()
        orig_loop = self.onc.omnifold_loop
        box = {}

        def loop(*a, **k):
            pull, push = orig_loop(*a, **k)
            box["calls"] = box.get("calls", 0) + 1
            box["push"] = np.array(push, copy=True)
            return pull, push
        self.onc.omnifold_loop = loop
        try:
            xs, params = self._orig["unfold"](unf_in, *args, **kwargs)
        finally:
            self.onc.omnifold_loop = orig_loop
        if box.get("calls", 1) != 1:
            raise ec.Refused(f"{box['calls']} OmniFold loops ran inside one unfold, expected 1")
        if "push" not in box:
            raise ec.Refused("an unfold ran without an OmniFold loop")
        # references, not copies: the rows are taken only when the product is written (peak RSS; the pilot measures it)
        self.result = (unf_in["MCgen"], unf_in["pass_truth"], unf_in["w_truth"], box["push"],
                       np.asarray(xs, np.float64).ravel(order="C"), [np.asarray(e, float) for e in unf_in["edges"]])
        self.n_unfolds_since_write += 1
        return xs, params

    def _truth(self, *args, **kwargs):
        res = self._orig["truth"](*args, **kwargs)
        gen, mask, wt, r, factor, x_true = self.truth_target[2](args, kwargs, res)
        self.truth = (gen, np.asarray(mask, bool), wt, r, float(factor), np.asarray(x_true, np.float64).ravel(order="C"))
        self.truth_uses, self.truth_key = 0, None
        return res

    def _write_product(self, out, arrays, meta):
        self._truth_bound = False
        try:
            rc = self._orig["write_product"](out, arrays, meta)
            if rc == 0:
                try:
                    self.side(Path(out), arrays)
                except Exception as exc:                # any failure: STOP, no side file, the job ends
                    self._stop(Path(out), f"{type(exc).__name__}: {exc}")
                    raise
        finally:
            # A product that did not bind the truth capture (no xtrue_flat, a nonzero writer status, a refusal)
            # still consumes it: a later product may not claim a capture made before this write.
            if self.truth is not None and not self._truth_bound:
                self.truth_uses += 1
            self.result, self.n_unfolds_since_write = None, 0
        return rc

    # ------------------------------------------------------------------------------------------ the side file

    def side(self, product: Path, arrays: dict) -> dict:
        # C-READBACK: the side file is made from the product AS WRITTEN, never from the arrays the writer passed
        product_sha, on_disk = ec.read_npz_hashed(product)
        for k in ("xsec_flat", "xtrue_flat"):
            if (k in arrays) != (k in on_disk) or (k in arrays and not _bitwise(arrays[k], on_disk[k])):
                raise ec.Refused(f"{product.name}: the written product's {k} is not what the writer passed")
        xs = np.asarray(arrays["xsec_flat"], np.float64)
        if self.result is None:
            raise ec.Refused(f"{product.name}: no unfold was captured for this product")
        if self.n_unfolds_since_write != 1:
            raise ec.Refused(f"{product.name}: {self.n_unfolds_since_write} unfolds ran since the last product, expected 1")
        gen, m, w_truth, push, xs_cap, edges = self.result
        if not _bitwise(xs_cap, xs):
            raise ec.Refused(f"{product.name}: the captured unfold's xs is not the product's xsec_flat bit for bit")
        m = np.asarray(m, bool)
        coords = np.column_stack([np.asarray(gen)[m, i] for i in range(np.asarray(gen).shape[1])])
        w = push * np.asarray(w_truth)[m]               # s5c_unfold.py:138's weights
        out_arrays, controls = {}, {}
        pmeta = json.loads(str(on_disk["meta"])) if "meta" in on_disk else {}
        fi = np.asarray(self.flat_index(coords, edges), np.int64)
        controls["result_idx"] = check_idx(coords, fi, edges)
        if not controls["result_idx"]["pass"]:
            raise ec.Refused(f"{product.name}: C-IDX fails for the result rows {controls['result_idx']}")
        H, ue = ec.union_histogram(coords, w, fi, xs, edges, self.flat_index)
        out_arrays["union_xsec"] = H
        truth_rows = None
        if "xtrue_flat" in arrays:
            xt = np.asarray(arrays["xtrue_flat"], np.float64)
            if self.truth is None or not _bitwise(self.truth[5], xt):
                raise ec.Refused(f"{product.name}: no captured truth equals the product's xtrue_flat bit for bit")
            key = (None if self.truth_reuse_key is None
                   else json.dumps(self.truth_reuse_key(pmeta), sort_keys=True, default=str))
            if self.truth_uses and key is None:
                raise ec.Refused(f"{product.name}: no truth call since the last product write; a truth capture "
                                 f"serves one product unless the writer declares a truth_reuse_key")
            if self.truth_uses and key != self.truth_key:
                raise ec.Refused(f"{product.name}: reuses the last truth capture, but its truth key {key} is not "
                                 f"the capture's {self.truth_key}")
            self.truth_uses, self.truth_key = self.truth_uses + 1, key
            self._truth_bound = True
            controls["truth_capture"] = {"use": self.truth_uses, "reuse_key": key, "pass": True}
            tgen, sel, twt, r, factor, _ = self.truth
            tc = np.asarray(tgen)[sel]
            tw = factor * np.asarray(twt)[sel] * np.asarray(r)[sel]  # the truth's numerator weights (see rows_*)
            tfi = np.asarray(self.flat_index(tc, edges), np.int64)
            controls["truth_idx"] = check_idx(tc, tfi, edges)
            if not controls["truth_idx"]["pass"]:
                raise ec.Refused(f"{product.name}: C-IDX fails for the truth rows {controls['truth_idx']}")
            Ht, _ = ec.union_histogram(tc, tw, tfi, xt, edges, self.flat_index)
            out_arrays["union_xtrue"] = Ht
            truth_rows = (tc, tw, tfi, xt)
        for k, e in enumerate(ue):
            out_arrays[f"union_edges_{k}"] = np.asarray(e, np.float64)
        # Only fields that a same-seed repeat in another job reproduces (ibu-chi 12-07, C-REPEAT): no slurm_job, no
        # timing, no host, no control verdicts. Those go in the run record (self.written).
        identity = ec.product_identity_sha256(on_disk)
        meta = {"schema": SCHEMA_SIDE, "writer": self.writer, "product": product.name, "definition": self.definition,
                "product_identity_sha256": identity, "union_edges_sha256": ec.edges_sha256(ue),
                "fine_edges_sha256": ec.edges_sha256(edges), "code_sha256": code_digests(self.extra_code),
                **self.side_meta_extra}
        if "definition" in pmeta and pmeta["definition"] != self.definition:
            raise ec.Refused(f"{product.name}: the product's definition {pmeta['definition']!r} is not the run's "
                             f"{self.definition!r}")
        if "input_npz_sha256" in pmeta:
            meta["input_npz_sha256"] = pmeta["input_npz_sha256"]
        norm = dict(self.normalization)
        recorded = pmeta.get("input_npz_sha256")
        if "input_npz_sha256" not in norm:              # reproduction: the product's recorded digest binds it
            norm["input_npz_sha256"] = recorded
        norm["extraction"] = extraction_of(self.writer, pmeta)
        if not ec.check_normalization(norm, recorded):
            raise ec.Refused(f"{product.name}: the product's input_npz_sha256 {recorded!r} does not bind the "
                             f"normalization read from the --npz ({norm.get('input_npz_sha256')!r})")
        meta["normalization"] = norm
        out_arrays["meta"] = np.array(json.dumps(meta, sort_keys=True, default=str))
        dest = side_path(product)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + f".partial-{os.getpid()}")
        ours = True                                     # an existing partial is not this call's: never removed
        try:
            try:
                written = ec.write_npz_x(tmp, out_arrays)   # "xb": refuses an existing partial
            except FileExistsError:
                ours = False
                raise
            # C-READBACK: the union controls and C-LINK run on the side file as read back, before it is renamed
            side_sha, side_back = ec.read_npz_hashed(tmp)
            if side_sha != written:
                raise ec.Refused(f"{dest.name}: the partial read back is not the bytes written")
            if json.loads(str(side_back["meta"])) != json.loads(str(out_arrays["meta"])):
                raise ec.Refused(f"{dest.name}: the partial's meta read back is not the meta written")
            saved_ue = [side_back[f"union_edges_{k}"] for k in range(len(ue))]
            self._union_controls(product.name, "result", side_back["union_xsec"], saved_ue, coords, w, fi, xs, edges,
                                 controls)
            if truth_rows is not None:
                tc_, tw_, tfi_, xt_ = truth_rows
                self._union_controls(product.name, "truth", side_back["union_xtrue"], saved_ue, tc_, tw_, tfi_, xt_,
                                     edges, controls)
            prod_sha_again, prod_back = ec.read_npz_hashed(product)
            if prod_sha_again != product_sha:
                raise ec.Refused(f"{product.name}: the product changed on disk while its side file was written")
            ec.check_product_link(json.loads(str(side_back["meta"])), prod_back)
            controls["link"] = {"product_identity_sha256": identity, "pass": True}
            if dest.exists():
                raise ec.Refused(f"{dest.name} exists already: the out directory was not new")
            # The out directory is new and this job is its only writer (no-clobber is not relied on; the published
            # bytes are re-hashed below, and complete() fails any product with a STOP marker).
            os.replace(tmp, dest)
        except BaseException:
            if ours:
                _unlink_quietly(tmp)
            raise
        try:
            # the published bytes are the checked bytes (a change between the readback and the rename is refused);
            # any failure here, a hash that raises included, removes the published file
            if ec.sha256_file(dest) != side_sha:
                raise ec.Refused(f"{dest.name}: the published side file is not the bytes the controls checked")
        except BaseException:
            _unlink_quietly(dest)
            raise
        rec = {"product": product.name, "stem": product.name[:-4] if product.name.endswith(".npz") else product.name,
               "product_sha256": product_sha, "product_identity_sha256": identity,
               "side": dest.name, "side_sha256": side_sha, "controls": controls, "n_result_rows": int(coords.shape[0]),
               "n_truth_rows": int(tc.shape[0]) if "union_xtrue" in out_arrays else None}
        self.written.append(rec)
        return rec

    @staticmethod
    def _union_controls(name, role, union, union_edges, coords, w, fi, x, edges, controls) -> None:
        """C-UNION (a) then (b) for one role, on the saved histogram and edges; a failure refuses."""
        controls[f"{role}_union_a"] = ec.check_union(union, union_edges, x, edges)
        if not controls[f"{role}_union_a"]["pass"]:
            raise ec.Refused(f"{name}: C-UNION (a) fails for the {role} {controls[f'{role}_union_a']}")
        controls[f"{role}_union_b"] = check_union_published(union, union_edges, coords, w, fi, x, edges)
        if not controls[f"{role}_union_b"]["pass"]:
            raise ec.Refused(f"{name}: C-UNION (b) fails for the {role} {controls[f'{role}_union_b']}")

    def _stop(self, product: Path, why: str) -> None:
        p = stop_path(product)
        p.parent.mkdir(parents=True, exist_ok=True)
        ec.write_json_atomic(p, {"schema": SCHEMA_SIDE, "verdict": "STOP", "product": product.name, "why": why,
                                 "code_sha256": code_digests(self.extra_code), **attempt_node()})

    # ------------------------------------------------------------------------------------------- install

    @contextmanager
    def installed(self):
        if self._orig:
            raise ec.Refused("the capture is already installed")
        um, ua = self.unfold_target
        tm, ta, _ = self.truth_target
        self._orig = {"unfold": getattr(um, ua), "truth": getattr(tm, ta), "write_product": self.s5n.write_product}
        dry = [(self.s5e_trace, "measured_side"), (self.s5n, "refine"), (self.onc, "omnifold_loop")] if self.dry_run else []
        dry_orig = [getattr(m, n) for m, n in dry]
        setattr(um, ua, self._unfold)
        setattr(tm, ta, self._truth)
        self.s5n.write_product = self._write_product
        for m, n in dry:
            setattr(m, n, self._dry_stop(n))
        try:
            yield self
        finally:
            for (m, n), f in zip(dry, dry_orig):
                setattr(m, n, f)
            setattr(um, ua, self._orig["unfold"])
            setattr(tm, ta, self._orig["truth"])
            self.s5n.write_product = self._orig["write_product"]
            self._orig = {}


# ------------------------------------------------------------------------------------------ after the job


_HEX64 = re.compile(r"[0-9a-f]{64}")


def _tracked_by_basename(deploy_root: Path) -> dict[str, list[str]]:
    r = subprocess.run(["git", "-C", str(deploy_root), "ls-files", "-z"], capture_output=True)
    if r.returncode != 0:
        raise ec.Refused(f"{deploy_root}: git ls-files rc={r.returncode}")
    out: dict[str, list[str]] = {}
    for rel in r.stdout.decode().split("\0"):
        if rel:
            out.setdefault(Path(rel).name, []).append(rel)
    return out


def code_guard(references: list[Path], deploy_root: Path) -> dict:
    """Before any unfold: every FILE digest a reference's meta records in ``code_sha256`` (a 64-hex value; keys like
    ``s5n_pseudo.py`` or ``ll5d:fd_1b_c2.py``, the part after ``:`` naming the file) must equal the deploy's tracked
    file of that basename, found uniquely by ``git ls-files``. Non-file entries (``candidate``, ``versions``, …) are
    not code files and are left to C-RERUN's meta comparison. A reference whose code record the deploy does not
    reproduce STOPs the task before it spends an unfold (ENSEMBLE-DECLARATION.md §0.1 rev 3: the code is pinned per
    reference, never relocated). Returns a record with ``pass``."""
    names = _tracked_by_basename(deploy_root)
    rows, ok = [], bool(references)
    for ref in references:
        _, arr = ec.read_npz_hashed(ref)
        record = json.loads(str(arr["meta"])).get("code_sha256") or {}
        files = {k: v for k, v in record.items() if isinstance(v, str) and _HEX64.fullmatch(v)}
        bad = {}
        for key, want in sorted(files.items()):
            base = key.rsplit(":", 1)[-1]
            hits = names.get(base, [])
            if len(hits) != 1:
                bad[key] = {"want": want, "why": f"{len(hits)} tracked files named {base}"}
                continue
            have = hashlib.sha256((deploy_root / hits[0]).read_bytes()).hexdigest()
            if have != want:
                bad[key] = {"want": want, "have": have, "file": hits[0]}
        row_ok = bool(files) and not bad
        rows.append({"reference": Path(ref).name, "pass": row_ok, "n_files": len(files), "differ": bad,
                     "files": files})
        ok &= row_ok
    return {"pass": ok, "rows": rows}


def guard_or_refuse(references: list[Path] | None, deploy_root: Path | None) -> dict:
    """code_guard over ``references`` against the PRODUCER checkout (``--producer-repo``), never the wrapper's own; a
    failure refuses the task before the writer runs. No reference is a refusal: a reproduction with no
    --code-reference would reach the writer unbound (delta read, BLOCKER 4; the director's ruling, 2026-12-09)."""
    if not references:
        raise ec.Refused("reproduction mode with no --code-reference: nothing binds this run (use --reference-free "
                         "with the class's validation, or name the saved references)")
    if deploy_root is None:
        raise ec.Refused("code guard: no producer checkout given (--producer-repo)")
    g = code_guard(list(references), Path(deploy_root))
    if not g["pass"]:
        raise ec.Refused("code guard: " + json.dumps([r for r in g["rows"] if not r["pass"]])[:2000])
    return g


RUN_USAGE = ("--definition {135,139} --producer-repo DIR [--class C] [--code-reference F]... | --reference-free "
             "--definition D --producer-repo DIR --input-manifest F --expect-input-manifest-sha256 H --validation DONE "
             "--expect-validation-sha256 H --validation-rerun F --expect-validation-rerun-sha256 H --roster F "
             "--expect-roster-sha256 H [--dir-census F --expect-dir-census-sha256 H]")
# the reference-free options (design note, (B)); the validation's rerun-check is its C-RERUN evidence (read 1, B2a)
FREE_OPTS = ("--input-manifest", "--expect-input-manifest-sha256", "--validation", "--expect-validation-sha256",
             "--validation-rerun", "--expect-validation-rerun-sha256", "--roster", "--expect-roster-sha256")
# C-NOREF and the validation's saved side: the pinned 135 release manifest, as (A)'s (ensemble_data.ROSTER), never a
# caller's file (read 1, B1)
RELEASE = _HERE.parents[1] / ("docs/orchestration/state/measurement-paper/5d-community-20261024/"
                              "release-finegrid-20261207/RELEASE-MANIFEST.tsv")
RELEASE_SHA = "c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b"
RELEASE_CONTENT = "fine-grid unfold"
# the array's first-step directory census (the director, 2026-12-09); required when the writer reads a directory
CENSUS_OPTS = ("--dir-census", "--expect-dir-census-sha256")
# the data classes of each (B) writer: the release manifest's ensemble names (declaration §1; the class verifier's KIND)
B_CLASSES = {"s5n_pseudo": ("closure and coverage (F0, 8,545)",),
             "s5p_nullexp": ("closure and coverage (F0, 8,545)",),
             "pvl_unfold": ("closure and coverage (F0, 8,545)", "model spread"),
             "ll5d_b": ("LL5D null roles", "LL5D toys", "LL5D extras")}


def split_run_args(rest: list[str], extra: tuple[str, ...] = ()) -> tuple[list[Path], list[str], dict]:
    """``--definition D --producer-repo DIR [--code-reference F]... [<extra option> V]... -- <writer argv>`` ->
    (references, writer argv, options). ``--definition`` (declaration §0.1) and ``--producer-repo`` (the CODE_PIN
    producer clone, rev 4 deploy rule) are required, once each; ValueError otherwise."""
    if "--" not in rest:
        raise ValueError("no --")
    k = rest.index("--")
    head, refs, opts = rest[:k], [], {}
    free = "--reference-free" in head
    if free:
        if head.count("--reference-free") != 1:
            raise ValueError("--reference-free given twice")
        head = [h for h in head if h != "--reference-free"]
    single = ("--definition", "--producer-repo", "--class", *FREE_OPTS, *CENSUS_OPTS, *extra)
    while head:
        if len(head) < 2 or head[0] not in ("--code-reference", *single):
            raise ValueError(f"unknown run option {head[0]}")
        if head[0] == "--code-reference":
            refs.append(Path(head[1]))
        elif head[0] in opts:
            raise ValueError(f"{head[0]} given twice")
        else:
            opts[head[0]] = head[1]
        head = head[2:]
    for need in ("--definition", "--producer-repo"):
        if need not in opts:
            raise ValueError(f"{need} is required")
    if opts["--definition"] not in ec.DEFINITIONS:
        raise ValueError(f"--definition must be one of {ec.DEFINITIONS}")
    given_free = [o for o in (*FREE_OPTS, *CENSUS_OPTS) if o in opts]
    if free:
        if refs:
            raise ValueError("--reference-free refuses --code-reference: its code set is the validation's")
        if "--class" in opts:
            raise ValueError("--reference-free takes its class from the frozen roster, never --class")
        missing = [o for o in FREE_OPTS if o not in opts]
        if missing:
            raise ValueError(f"--reference-free requires {' '.join(missing)}")
        if any(o in opts for o in CENSUS_OPTS) and not all(o in opts for o in CENSUS_OPTS):
            raise ValueError("--dir-census and --expect-dir-census-sha256 go together")
    elif given_free:
        raise ValueError(f"{' '.join(given_free)} belong to --reference-free")
    out = {"definition": opts.pop("--definition"), "producer_repo": Path(opts.pop("--producer-repo")),
           "reference_free": free, **{k2.lstrip("-").replace("-", "_"): v for k2, v in opts.items()}}
    return refs, rest[k + 1:], out


IMPORTABLE = (".py", ".pyc", ".so", ".pyd")         # what an import can load from a producer directory


def _tracked_blobs(root: Path) -> dict[str, str]:
    r = subprocess.run(["git", "-C", str(root), "--literal-pathspecs", "ls-files", "-s", "-z"], capture_output=True)
    if r.returncode != 0:
        raise ec.Refused(f"{root}: git ls-files rc={r.returncode}")
    blobs = {}
    for line in r.stdout.decode().split("\0"):
        if line:
            head, rel = line.split("\t", 1)
            blobs[rel] = head.split()[1]
    return blobs


def producer_tree_scan(root: Path, dirs: list[Path]) -> dict:
    """Before any producer import, and again after the writer (delta read, BLOCKER 3): the producer checkout is its own
    git top level; no producer directory is, or holds, a symlinked directory; every importable file under them (any
    depth: packages, lazily imported modules, extension modules, sourceless .pyc) is a regular file git-tracked at
    its tracked blob. ``__pycache__`` is skipped: imports never read it (``sys.pycache_prefix`` is a fresh private
    directory, set by ``producer_first``). Raises Refused."""
    root = Path(root)
    top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode != 0 or Path(top.stdout.strip()).resolve() != root.resolve():
        raise ec.Refused(f"the producer checkout {root} is not its own git top level")
    blobs = _tracked_blobs(root)
    bad, n = {}, 0
    for d in dirs:
        d = Path(d)
        if d.is_symlink() or d.resolve() != root.resolve() / d.relative_to(root):
            raise ec.Refused(f"producer directory {d} is a symlink or resolves outside {root}")
        for cur, subdirs, files in os.walk(d, followlinks=False):
            if "__pycache__" in subdirs:
                subdirs.remove("__pycache__")
            for sd in subdirs:
                if os.path.islink(os.path.join(cur, sd)):
                    bad[os.path.join(cur, sd)] = "a symlinked directory"
            for f in files:
                if not f.endswith(IMPORTABLE) and not (".cpython-" in f and f.endswith(".so")):
                    continue
                full = Path(cur) / f
                rel = full.relative_to(root).as_posix()
                n += 1
                if not stat.S_ISREG(os.lstat(full).st_mode):
                    bad[rel] = "not a regular file"
                elif blobs.get(rel) != _git_blob(full.read_bytes()):
                    bad[rel] = "untracked, or not its tracked blob"
    if bad:
        raise ec.Refused(f"producer tree: {json.dumps(dict(sorted(bad.items())))[:2000]}")
    return {"pass": True, "n_importable": n}


def _cached_shadows(dirs: list[Path]) -> dict:
    """A module named like a producer module (top-level stem or package) that is loaded already, from another
    file: it ran before the scan (delta read, BLOCKER 3)."""
    bad = {}
    for d in dirs:
        d = Path(d).resolve()
        for f in list(d.glob("*.py")) + [q for q in d.iterdir() if (q / "__init__.py").is_file()]:
            name = f.stem if f.suffix == ".py" else f.name
            m = sys.modules.get(name)
            if m is None:
                continue
            got = getattr(m, "__file__", None)
            want = f if f.suffix == ".py" else f / "__init__.py"
            if not got or Path(got).resolve() != want.resolve():
                bad[name] = str(got)
    return bad


class ProducerDirs(list):
    """The producer directories, with the checkout they belong to as ``root``: the one ``--producer-repo`` named,
    recorded by ``producer_first`` so that no later check derives it from a directory (the pilot-c re-smoke,
    2026-12-10: ``Path(dirs[0]).parent`` is ``<repo>/nd-unfolding`` for ens_pvl_unfold's ``nd-unfolding/pv-ladder``)."""

    def __init__(self, dirs, root: Path):
        super().__init__(dirs)
        self.root = Path(root)


def producer_first(producer_repo: Path, subdirs: tuple[str, ...]) -> ProducerDirs:
    """Put the producer checkout's directories first on sys.path (rev 4 deploy rule: the writers come from the
    CODE_PIN clone, the wrapper from its own pinned checkout). The wrapper checkout's own nd-unfolding is removed
    from sys.path unless it IS the producer's. Returns the producer directories (``2d-unfolding`` included when the
    checkout has it: s5n_pseudo imports from it lazily, ``s5n_pseudo.py:257``), with the checkout as ``.root``; a
    wrapper stores it as ``mods["_producer_root"]`` for ``check_module_origins`` and ``origins_after``."""
    root = Path(producer_repo).resolve()
    dirs = ProducerDirs([root / d for d in subdirs], root)
    missing = [str(d) for d in dirs if not d.is_dir()]
    if missing:
        raise ec.Refused(f"producer checkout {root} lacks {missing}")
    if (root / "2d-unfolding").is_dir() and root / "2d-unfolding" not in dirs:
        dirs.append(root / "2d-unfolding")
    producer_tree_scan(root, dirs)                       # before any import (delta read, BLOCKER 3)
    shadows = _cached_shadows(dirs)
    if shadows:
        raise ec.Refused(f"producer modules loaded before the scan, from other files: {shadows}")
    if not getattr(sys, "_ens_private_pycache", None):     # no bytecode from the checkout's __pycache__ is read
        sys.pycache_prefix = sys._ens_private_pycache = tempfile.mkdtemp(prefix="ens-pycache-")
    own = _HERE.parent.resolve()
    if own not in dirs:
        sys.path[:] = [q for q in sys.path if not q or Path(q).resolve() != own]
    for d in reversed(dirs):
        if str(d) in sys.path:
            sys.path.remove(str(d))
        sys.path.insert(0, str(d))
    return dirs


def module_origins(dirs: list[Path], mods: dict | None = None) -> dict:
    """Every loaded module named like a top-level .py file of a producer directory, and every module (or a function's
    module) in ``mods``, was loaded from a producer directory. Returns a record with ``pass``."""
    allowed = {Path(d).resolve() for d in dirs}
    names = {f.stem for d in allowed for f in d.glob("*.py")} | {q.name for d in allowed for q in d.iterdir()
                                                                  if (q / "__init__.py").is_file()}

    def under(f):
        r = Path(f).resolve()
        return any(r == a or a in r.parents for a in allowed)

    seen, bad = {}, {}
    objs = [(n, m) for n, m in list(sys.modules.items()) if m is not None
            and (n.split(".")[0] in names or (getattr(m, "__file__", None) and under(m.__file__)))]
    for key, m in (mods or {}).items():
        if not isinstance(m, types.ModuleType):
            m = sys.modules.get(getattr(m, "__module__", ""), None)
        if m is not None:
            objs.append((getattr(m, "__name__", key), m))
    for name, m in objs:
        f = getattr(m, "__file__", None)
        seen[name] = str(f)
        if not f or not under(f):
            bad[name] = str(f)
    origins = {n: f for n, f in seen.items() if n not in bad and f not in (None, "None")}
    return {"pass": not bad, "n_modules": len(seen), "not_from_producer": bad, "origins": origins}


def _git_blob(raw: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()


def tracked_origins(dirs: list[Path], rec: dict, pinned: dict | None = None, *, root: Path) -> dict:
    """Each loaded producer module's file is git-tracked in THE PRODUCER checkout ``root`` (the explicit
    ``--producer-repo``, never derived from ``dirs`` and never a checkout found by walking up from the file: delta
    read, BLOCKER 3), with its bytes the tracked blob, and, where ``pinned`` names its basename, that sha256 (read 1,
    B2b: an untracked shadow on sys.path STOPs)."""
    bad, blobs = {}, {}
    roots = {Path(root).resolve()}
    for name, f in rec["origins"].items():
        path = Path(f).resolve()
        top = subprocess.run(["git", "-C", str(path.parent), "rev-parse", "--show-toplevel"], capture_output=True,
                             text=True)
        if top.returncode != 0:
            bad[name] = "not in a git checkout"
            continue
        root = Path(top.stdout.strip()).resolve()
        if root not in roots:
            bad[name] = f"in the checkout {root}, not the producer's"
            continue
        if root not in blobs:
            blobs[root] = _tracked_blobs(root)
        raw = path.read_bytes()
        rel = path.relative_to(root).as_posix()
        if blobs[root].get(rel) != _git_blob(raw):
            bad[name] = f"{rel} is not a tracked file at its tracked blob"
        elif pinned and path.name in pinned and hashlib.sha256(raw).hexdigest() != pinned[path.name]:
            bad[name] = f"{rel} is not the guard's pinned {pinned[path.name]}"
    return {"pass": not bad, "not_tracked_or_pinned": bad}


def origins_after(dirs: list[Path], pinned: dict | None = None, *, root: Path | None) -> dict:
    """After the writer (lazy imports ran inside it): the tree scan again, of the explicit producer checkout ``root``
    (``mods["_producer_root"]``; never derived from ``dirs``), every producer-named or producer-located module from a
    producer directory, tracked and pinned. Never raises: a record with ``pass``; no root FAILS it."""
    try:
        if root is None:
            raise ec.Refused("no explicit producer root (mods['_producer_root'])")
        producer_tree_scan(root, dirs)
        rec = module_origins(dirs, {})
        rec["tracked"] = tracked_origins(dirs, rec, pinned, root=root)
        rec["pass"] = bool(rec["pass"] and rec["tracked"]["pass"])
        return rec
    except Exception as exc:                            # a failed check FAILS the run, never crashes it
        return {"pass": False, "error": f"{type(exc).__name__}: {exc}"}


def check_module_origins(dirs: list[Path], mods: dict | None = None, pinned: dict | None = None, *,
                         root: Path) -> dict:
    rec = module_origins(dirs, mods)
    if not rec["pass"]:
        raise ec.Refused(f"modules not loaded from the producer checkout: {rec['not_from_producer']}")
    rec["tracked"] = tracked_origins(dirs, rec, pinned, root=root)
    if not rec["tracked"]["pass"]:
        raise ec.Refused(f"producer modules not tracked or not pinned: {rec['tracked']['not_tracked_or_pinned']}")
    return rec


def require_new_out(out: Path) -> None:
    """The writers skip an existing product silently (ll5d_b.py:310-311; s5n_pseudo's --pseudo-seeds loop), so a
    wrapper run needs a new or empty out directory."""
    out = Path(out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ec.Refused(f"{out} exists and is not an empty directory: the writer would skip its products silently")


def npz_listing(where: Path) -> set[str]:
    """The .npz names directly in ``where`` and in its side directory, before the writer runs: ``complete`` fails any
    new one the invocation does not expect (delta read, MAJOR 6: a writer's own extra npz)."""
    where = Path(where)
    return {q.name for q in where.glob("*.npz")} | {f"{SIDE_DIR}/{q.name}" for q in (where / SIDE_DIR).glob("*.npz")}


def complete(out: Path, expected: list[str], xtrue_expected: dict[str, bool], definition: str, *,
             written: list[dict] | None = None, mode: "RunMode | None" = None, before: set[str] | None = None,
             normalization: dict | None = None, writer: str | None = None) -> dict:
    """C-COMPLETE for one job: every expected product has its side file; the side file links to the product on disk
    (C-LINK: product_identity_sha256 recomputed from the product), carries the run's definition and no raw
    product_sha256, and holds union_xtrue exactly when the product holds xtrue_flat. Nothing is filled by
    substitution.

    The run record's digests are the authority (the director, 2026-12-09): ONE ``written`` record (``c.written``) must
    name each product, and the product's and side file's bytes on disk must hash to that record's ``product_sha256``
    and ``side_sha256``. A file changed after its record FAILS its row; with no ``written`` list every row fails.
    In the reference-free mode (``mode``) each side file must also carry the run's ``input_manifest_sha256``, and each
    product's meta the input digests the manifest pins (``RunMode.recorded_inputs``).
    Every side file carries the run's ``normalization`` (the values the wrapper read from --npz), bound to its product's
    recorded input_npz_sha256; a side file without one FAILS its row, and so does every row when none is given.
    Its ``extraction`` must be ``extraction_of(writer, <the product's meta on disk>)``, derived again here; ``writer``
    is the wrapper's (a side naming another writer FAILS its row)."""
    rows, ok = [], True
    by_product: dict[str, list[dict]] = {}
    for rec in written or ():
        by_product.setdefault(rec.get("product"), []).append(rec)
    extra = mode.side_meta_extra() if mode is not None else {}
    stray = sorted(str(k) for k in by_product if k not in expected)
    before = set(before or ())                          # none given: every npz it does not expect is stray
    sides = {f"{SIDE_DIR}/{side_path(Path(out) / n).name}" for n in expected}
    stray += sorted(n for n in npz_listing(out) - set(before) if n not in expected and n not in sides)
    for name in expected:
        p = Path(out) / name
        s = side_path(p)
        row = {"product": name, "has_product": p.exists(), "has_side": s.exists(),
               "stop": stop_path(p).exists()}
        recs = by_product.get(name, [])
        row["recorded"] = len(recs) == 1
        if row["has_product"] and row["has_side"] and row["recorded"]:
            try:
                side_sha, side = ec.read_npz_hashed(s)
                meta = json.loads(str(side["meta"]))
                prod_sha, prod = ec.read_npz_hashed(p)
                prod_meta = json.loads(str(prod["meta"])) if "meta" in prod else {}
                if not isinstance(meta, dict) or not isinstance(prod_meta, dict):
                    raise ValueError("a meta is not a JSON object")
            except Exception as exc:                    # an unreadable file FAILS its row (read 1, M6)
                row.update({"unreadable": f"{type(exc).__name__}: {exc}", "pass": False})
                ok = False
                rows.append(row)
                continue
            row["product_bytes_recorded"] = prod_sha == recs[0].get("product_sha256")
            row["side_bytes_recorded"] = side_sha == recs[0].get("side_sha256") and recs[0].get("side") == s.name
            try:
                ec.check_product_link(meta, prod)
                row["link_matches"] = True
            except Exception:                           # C-LINK on a malformed meta FAILS, never raises (MAJOR 6)
                row["link_matches"] = False
            row["definition_matches"] = meta.get("definition") == definition and definition in ec.DEFINITIONS
            row["no_raw_sha"] = "product_sha256" not in meta
            row["xtrue_matches"] = ("union_xtrue" in side) == bool(xtrue_expected.get(name, False))
            row["mode_meta_matches"] = all(meta.get(k) == v for k, v in extra.items()) and (
                bool(extra) or "input_manifest_sha256" not in meta)
            row["inputs_recorded"] = mode.check_recorded(prod_meta) if mode is not None else True
            norm = meta.get("normalization")
            try:
                ex = extraction_of(writer if writer is not None else meta.get("writer"), prod_meta)
            except ec.Refused:
                ex = None
            run_level = ("input_npz_sha256", "extraction")
            row["normalization_matches"] = bool(
                isinstance(normalization, dict) and isinstance(norm, dict) and ex is not None
                and (writer is None or meta.get("writer") == writer)
                and ec.check_normalization(norm, prod_meta.get("input_npz_sha256"))
                and {k: v for k, v in norm.items() if k not in run_level}
                == {k: v for k, v in normalization.items() if k not in run_level}
                and norm["extraction"] == ex
                and normalization.get("input_npz_sha256", norm["input_npz_sha256"]) == norm["input_npz_sha256"])
            row["pass"] = bool(row["link_matches"] and row["definition_matches"] and row["no_raw_sha"]
                               and row["xtrue_matches"] and row["product_bytes_recorded"]
                               and row["side_bytes_recorded"] and row["mode_meta_matches"]
                               and row["inputs_recorded"] and row["normalization_matches"] and not row["stop"])
        else:
            row["pass"] = False
        ok &= row["pass"]
        rows.append(row)
    # a product the capture wrote that the invocation does not expect FAILS the run (read 1, M6)
    return {"pass": bool(ok and not stray), "n_expected": len(expected), "n_pass": sum(r["pass"] for r in rows),
            "rows": rows, "unexpected_products": stray}


FLUX = "Flux"            # s1_assemble.FLUX (s1_assemble.py:55), not imported before the producer scan; a test pins it
LL5D_ROLES = ("central", "seed", "block", "stat", "toy", "clipmean", "control")      # ll5d_b.ROLES (ll5d_b.py:59)


def extraction_of(writer: str, pmeta: dict) -> dict:
    """Which flux and denominator a product's extraction used, from the product's OWN meta (LR, the director,
    2026-12-09). Every wrapper but ens_ll5d_b extracts with the --npz's CV flux and denom_nd (``NPZ_EXTRACTION``;
    s5p_nullexp's own Flux draw reweights only the pseudo-data source, s5p_nullexp.py:11-14). ll5d_b composes
    universes (fd_1b_mc.compose: the flux is the one Flux universe's phi, the denominator is composed over every
    universe): a toy's are its recorded ``universes`` (ll5d_b.py:271); a block's or a control's, other than setA_b1,
    its ``item`` (ll5d_b.py:228-246); central, seed, stat, clipmean and setA_b1 use the --npz's. The Flux universe is
    the one tag whose prefix before its last "_" is ``FLUX``, the producer's own rule (ll5d_b.py:265); more than one is
    refused. The role is read from the meta, never the argv; a missing or unknown role is refused."""
    if writer != "ll5d_b":
        return dict(ec.NPZ_EXTRACTION)
    role, item = pmeta.get("role"), pmeta.get("item")
    if role not in LL5D_ROLES:
        raise ec.Refused(f"extraction: the product's role {role!r} is not one of ll5d_b's {LL5D_ROLES}")
    if role == "toy":
        universes = pmeta.get("universes")
    elif role in ("block", "control") and item != "setA_b1":
        universes = [item]
    else:
        universes = []
    if not isinstance(universes, list) or not all(isinstance(t, str) and t for t in universes):
        raise ec.Refused(f"extraction: the product's universes {universes!r} are not a list of tags")
    flux = [t for t in universes if t.rpartition("_")[0] == FLUX]
    if len(flux) > 1:
        raise ec.Refused(f"extraction: the product names {len(flux)} Flux universes {flux}, not at most one")
    digests = {k: pmeta.get(k) if universes else None for k in ("flux_table_sha256", "pins_sha256")}
    ex = {"source": "product-meta", "universes": list(universes), "flux_universe": flux[0] if flux else None, **digests}
    if not ec.check_extraction(ex):
        raise ec.Refused(f"extraction: the product's flux table or pins digest is missing or malformed: {digests}")
    return ex


def normalization(npz, mode: "RunMode") -> dict:
    """The --npz's normalization, read once before the writer (after C-INPUT pinned the file). In the reference-free
    mode it is bound to the C-INPUT pin of this path; in reproduction, UnionCapture.side binds it to each product's
    recorded input_npz_sha256."""
    pin = None
    if mode.free:
        pin = mode.matched.get(str(Path(os.path.abspath(npz))))
        if pin is None:
            raise ec.Refused(f"normalization: C-INPUT did not pin the --npz {npz}")
    with open_noatime(npz) as fh:              # a shared input: never a plain read (LL5D re-smoke 3)
        return ec.normalization_of_npz(fh, pin)


# ---------------------------------------------------------------------- the reference-free mode (design note, (B))

SCHEMA_DONE = "ensemble-capture/1"


OUT_TOKEN = "<OUT>"
OUT_ABBREVIATIONS = ("--o", "--ou")               # argparse's allow_abbrev prefixes of --out (read 1, Q2)


def roster_argv(writer_argv: list[str]) -> list[str]:
    """The writer argv as the frozen roster binds it: the ONE ``--out`` value (``--out V`` or ``--out=V``) replaced by
    ``OUT_TOKEN``. A member's main and repeat passes differ only there (C-REPEAT: each needs a new out path), so one
    roster row covers both; the product name is bound by the row's ``stem``, and the real ``--out`` stays in the run
    record's ``writer_argv`` (LR's review, blocker 1). No ``--out``, or two, is a refusal."""
    argv, out, hits, k = list(writer_argv), [], 0, 0
    abbreviated = [x for x in argv if x.split("=", 1)[0] in OUT_ABBREVIATIONS]
    if abbreviated:
        raise ec.Refused(f"the writer argv abbreviates --out ({abbreviated}): argparse would take it as --out")
    sep = argv.index("--") if "--" in argv else -1           # s5n_pseudo: --candidate R -- <writer argv>
    if any(x == "--out" or x.startswith("--out=") for x in argv[:sep + 1]):
        raise ec.Refused("an --out before the writer argv's -- (the candidate's part) is refused")
    while k < len(argv):
        x = argv[k]
        if x == "--out":
            out += [x, OUT_TOKEN]
            hits += 1 if k + 1 < len(argv) else 2       # a trailing --out with no value is refused
            k += 2
        elif x.startswith("--out="):
            out.append(f"--out={OUT_TOKEN}")
            hits += 1
            k += 1
        else:
            out.append(x)
            k += 1
    if hits != 1:
        raise ec.Refused(f"the writer argv names --out {hits} times, not once: its roster argv is ambiguous")
    return out


def argv_sha256(writer_argv: list[str]) -> str:
    """The frozen roster's ``task_argv_sha256`` for a (B) member: ``roster_argv`` of the writer argv after ``--``, as
    compact JSON."""
    return ec.sha256_bytes(json.dumps(roster_argv(writer_argv), separators=(",", ":"), ensure_ascii=False).encode())


def _pinned(path, digest: str, what: str) -> bytes:
    raw = Path(path).read_bytes()
    if ec.sha256_bytes(raw) != digest:
        raise ec.Refused(f"{what} {path} is not the pinned bytes")
    return raw


def validation_rerun(path: Path, expect_sha256: str, run: dict, marker: dict | None = None,
                     klass: str | None = None) -> dict:
    """The validation's C-RERUN evidence (read 1, B2a; LR's format, 2026-12-09): its rerun-check, pinned, schema
    ``ensemble-rerun/1``, pass, no missing or extra member; its rows are exactly the validation's products, each
    passing, each remade_sha256 equal to the validation record's product_sha256 and each saved_sha256 equal to the
    pinned 135 release manifest's digest of that product (the saved side is the reference, not any file)."""
    doc = ec._strict_json(_pinned(path, expect_sha256, "the validation's rerun-check"))
    if not isinstance(doc, dict) or doc.get("schema") != "ensemble-rerun/1" or doc.get("pass") is not True:
        raise ec.Refused("C-SAMECODE: the validation's rerun-check is not a PASS ensemble-rerun/1")
    ms = doc.get("member_set")
    if not isinstance(ms, dict) or ms.get("missing") != [] or ms.get("extra") != []:
        raise ec.Refused("C-SAMECODE: the validation's rerun-check has missing or extra members")
    side = [r for r in run.get("side_files") or () if isinstance(r, dict)]
    written = {r.get("product"): r.get("product_sha256") for r in side}
    comp = run.get("complete") if isinstance(run.get("complete"), dict) else {}
    crow = [r for r in comp.get("rows") or () if isinstance(r, dict)]
    done = {r.get("product") for r in crow}
    rows = doc.get("rows")
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        raise ec.Refused("C-SAMECODE: the validation's rerun-check has no rows")
    # each list once per product (delta read, BLOCKER 2: duplicates collapsed in a dict)
    if len(written) != len(side) or len(done) != len(crow):
        raise ec.Refused("C-SAMECODE: the validation's run record names a product twice")
    if comp.get("pass") is not True or not all(r.get("pass") is True for r in crow):
        raise ec.Refused("C-SAMECODE: the validation's complete() did not pass every product")
    names = [r.get("product") for r in rows]
    if len(set(names)) != len(names) or set(names) != set(written) or set(names) != done:
        raise ec.Refused("C-SAMECODE: the validation's rerun-check rows are not exactly the validation's products")
    # the marker's own product map (what SHA256SUMS lists) names the same products at the same digests
    if marker is not None:
        listed = {k: v for k, v in (marker.get("products") or {}).items()
                  if isinstance(k, str) and not k.startswith(f"{SIDE_DIR}/")}
        if listed != written:
            raise ec.Refused("C-SAMECODE: the validation's marker lists other products or digests than its run record")
    saved = release_products()
    classes = release_products(classes=True)
    for r in rows:
        name = r["product"]
        digests = (r.get("remade_sha256"), written[name], r.get("saved_sha256"), saved.get(name))
        if r.get("pass") is not True or not all(_hex64(d) for d in digests) or digests[0] != digests[1] \
                or digests[2] != digests[3]:
            raise ec.Refused(f"C-SAMECODE: the validation's rerun-check row {name} is not a PASS of the validation's "
                             "product against its saved 135 reference")
        a3 = r.get("a3")
        if not isinstance(a3, dict) or "pins_pair" in a3:    # rerun_check always writes a3
            raise ec.Refused(f"C-SAMECODE: the rerun-check row {name} has no comparator record, or accepted a pins "
                             "relocation on the caller's word: no relocation receipt binds it (delta read, MAJOR)")
        if klass is not None and klass not in classes.get(name, ()):
            raise ec.Refused(f"C-SAMECODE: {name} is not a {klass!r} product of the release manifest")
    return {"path": str(Path(path).resolve()), "sha256": expect_sha256, "n_rows": len(rows), "products": sorted(names)}


def samecode_guard(validation: Path, expect_sha256: str, deploy_root: Path, code_sha256: dict, *, writer: str,
                   role: str, klass: str, rerun: tuple[Path, str] | None = None) -> dict:
    """C-SAMECODE for a (B) member: the class's PASSING 135 validation (its done marker, SHA256SUMS and run record,
    hashed in a chain) was run in the reproduction mode by THIS wrapper set (``code_sha256``: code_digests of this
    run), for the same writer, role and class; its code guard passed with ONE producer file set; and that set is this
    deploy's tracked files (``_tracked_by_basename``, as code_guard). Returns a record with ``pass``."""
    marker, run = ec.done_chain(Path(validation), expect_sha256, SCHEMA_DONE)
    guard = run.get("code_guard") if isinstance(run.get("code_guard"), dict) else {}
    if not isinstance(guard.get("rows"), list) or not all(isinstance(r, dict) for r in guard["rows"]):
        raise ec.Refused("C-SAMECODE: the validation's code guard has no rows")
    checks = {"verdict": run.get("verdict") == "PASS", "mode": run.get("mode") == "reproduction",
              "definition": run.get("definition") == "135", "writer": run.get("writer") == writer,
              "role": run.get("role") == role, "class": run.get("class") == klass,
              "wrapper code": run.get("code_sha256") == code_sha256, "code guard": guard.get("pass") is True}
    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise ec.Refused(f"C-SAMECODE: the validation's {', '.join(failed)} is not this run's")
    sets = {json.dumps(r.get("files"), sort_keys=True) for r in guard.get("rows") or ()}
    files = json.loads(next(iter(sets))) if len(sets) == 1 else None
    if not isinstance(files, dict) or not files or not all(_HEX64.fullmatch(str(v)) for v in files.values()):
        raise ec.Refused(f"C-SAMECODE: the validation's code guard names {len(sets)} producer file sets, not one")
    names = _tracked_by_basename(Path(deploy_root))
    bad = {}
    for key, want in sorted(files.items()):
        hits = names.get(key.rsplit(":", 1)[-1], [])
        have = hashlib.sha256((Path(deploy_root) / hits[0]).read_bytes()).hexdigest() if len(hits) == 1 else None
        if have != want:
            bad[key] = {"want": want, "have": have, "n_tracked": len(hits)}
    if bad:
        raise ec.Refused(f"C-SAMECODE: the deploy is not the validation's code set: {json.dumps(bad)[:2000]}")
    if rerun is None:
        raise ec.Refused("C-SAMECODE: no rerun-check of the validation (--validation-rerun)")
    checked = validation_rerun(rerun[0], rerun[1], run, marker, klass)
    # the code guard was read from the very references C-RERUN compared (delta read, BLOCKER 2)
    refs = [r.get("reference") for r in guard["rows"]]
    if len(set(refs)) != len(refs) or set(refs) != set(checked["products"]):
        raise ec.Refused("C-SAMECODE: the validation's code guard was read from other references than the products "
                         "its rerun-check compared")
    return {"pass": True, "validation": {"done": str(Path(validation).resolve()), "sha256": expect_sha256},
            "rerun": checked, "files": files}


def release_products(classes: bool = False) -> dict:
    """The pinned 135 release manifest's saved products: file name -> sha256 (content ``fine-grid unfold``); with
    ``classes``, file name -> the set of its classes (the ``ensemble`` column; a product may be in two)."""
    import csv
    import io
    rows = csv.DictReader(io.StringIO(_pinned(RELEASE, RELEASE_SHA, "the 135 release manifest").decode()),
                          delimiter="\t")
    out, cls = {}, {}
    for row in rows:
        if row.get("content") == RELEASE_CONTENT:
            if out.get(row["file_name"], row["sha256"]) != row["sha256"]:
                raise ec.Refused(f"the release manifest names {row['file_name']} at two digests")
            out[row["file_name"]] = row["sha256"]
            cls.setdefault(row["file_name"], set()).add(row["ensemble"])
    return cls if classes else out


# the errors a wrapper's ``run`` path turns into its one STOP line and RC_STOP (read 1, M7; LR 2026-12-09): never
# BaseException, so KeyboardInterrupt and SystemExit propagate
STOP_ERRORS = (ec.Refused, OSError, ValueError, TypeError, AttributeError, KeyError, ImportError, zipfile.BadZipFile,
               RecursionError)


def refusal(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"


# ----------------------------------------------------------- ENS_DRY_RUN (LR's spec (a), the director, 2026-12-09)

DRY_RUN_ENV = "ENS_DRY_RUN"
DEBUG_PW_NAME = re.compile(r"ensemble-debug-[A-Za-z0-9_.+-]+")
DEBUG_PW_MARKER = "ENS-DEBUG-PW.json"
DEBUG_PW_SCHEMA = "ensemble-debug-pw/1"
DRY_STEPS = ("measured_side", "refine", "unfold", "omnifold_loop")    # LR's driver's DRY_STEPS, the same four


def _debug_pw_marker(d: Path) -> bool:
    try:
        st = os.lstat(d / DEBUG_PW_MARKER)
    except OSError:
        return False
    if not stat.S_ISREG(st.st_mode):
        return False
    try:
        doc = ec._strict_json((d / DEBUG_PW_MARKER).read_bytes())
    except (OSError, ValueError, ec.Refused):
        return False
    return isinstance(doc, dict) and doc.get("schema") == DEBUG_PW_SCHEMA


def debug_pw(out) -> Path | None:
    """The debug PW that holds ``out``: the nearest directory, walking up from ``Path(out).resolve()``, whose name is
    ``ensemble-debug-<token>`` AND that holds a regular file ENS-DEBUG-PW.json with the schema ensemble-debug-pw/1. A
    directory with the name but no marker does not end the walk."""
    r = Path(out).resolve()
    for d in (r, *r.parents):
        if DEBUG_PW_NAME.fullmatch(d.name) and _debug_pw_marker(d):
            return d
    return None


def dry_run_switch(out) -> bool:
    """ENS_DRY_RUN, read once per call, before any producer import: unset is a normal run, exactly "1" a dry run, any
    other value refused. A dry run's OUT must lie under a debug PW; a normal run's must not."""
    v = os.environ.get(DRY_RUN_ENV)
    pw = debug_pw(out)
    if v is None:
        if pw is not None:
            raise ec.Refused(f"{out} lies under the debug PW {pw}: a normal run may not write there")
        return False
    if v != "1":
        raise ec.Refused(f"{DRY_RUN_ENV}={v!r}: only 1 (a dry run) or unset")
    if pw is None:
        raise ec.Refused(f"a dry run ({DRY_RUN_ENV}=1) needs its OUT {out} under a debug PW (a directory named "
                         f"ensemble-debug-<token> holding {DEBUG_PW_MARKER} with schema {DEBUG_PW_SCHEMA})")
    return True


def call_writer(c: "UnionCapture", main, argv: list[str], contexts=()) -> tuple:
    """The writer's ``main(argv)`` inside ``contexts`` and the capture: (rc, refused, dry_step). A SystemExit or any
    Exception is recorded as ``refused``, as before; ``ec.DryRunStop`` is caught only here, and its step must be the
    hook that fired first."""
    rc = refused = step = None
    try:
        with ExitStack() as stack:
            for cm in contexts:
                stack.enter_context(cm)
            stack.enter_context(c.installed())
            rc = main(argv)
    except ec.DryRunStop as exc:
        step = exc.step
        if not c.dry_run or step != c.dry_step:
            refused, step = f"DryRunStop({exc.step!r}) is not this capture's first dry-run stop {c.dry_step!r}", None
    except SystemExit as exc:      # a writer's argparse error or sys.exit: recorded, never escapes the record
        refused = f"SystemExit({exc.code})"
    except Exception as exc:          # the writer's own refusal, a capture refusal, or any crash
        refused = f"{type(exc).__name__}: {exc}"
    return rc, refused, step


def producer_head(producer_repo) -> str | None:
    if producer_repo is None:
        return None
    r = subprocess.run(["git", "-C", str(producer_repo), "rev-parse", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def dry_run_end(wrapper: str, writer: str, role: str, product: str, argv: list[str], producer_repo,
                code_sha256: dict, rc, refused, step, rc_stop: int) -> int:
    """A dry run's whole end: no complete(), run record, side file or SHA256SUMS. Exactly one stdout line starts
    with DRY-RUN: the PASS line when a stop fired (rc 0), or the FAIL line when the writer returned without reaching
    any stop (rc_stop). A writer's SystemExit or exception before a stop keeps its STOP line and rc_stop."""
    if refused is None and step in DRY_STEPS:
        print(f"DRY-RUN PASS reached-estimator writer={writer} role={role} product={product} step={step}", flush=True)
        print(json.dumps({"dry_run": "PASS", "step": step, "argv_sha256": hashlib.sha256(json.dumps(argv).encode())
                          .hexdigest(), "producer_head": producer_head(producer_repo), "code_sha256": code_sha256},
                         sort_keys=True), flush=True)
        return 0
    if refused is None:
        print(f"DRY-RUN FAIL no-estimator-hook writer={writer} role={role}", flush=True)
        print(json.dumps({wrapper: "STOP", "dry_run": True, "writer_rc": rc}), flush=True)
        return rc_stop
    print(json.dumps({wrapper: "STOP", "dry_run": True, "writer_rc": rc, "refused": refused}), flush=True)
    return rc_stop


def check_class(klass: str, writer: str) -> None:
    """The class (the roster's, or a reproduction run's --class) is one of the writer's data classes (B_CLASSES)."""
    if klass not in B_CLASSES.get(writer, ()):
        raise ec.Refused(f"the class {klass!r} is not a data class of {writer}: {B_CLASSES.get(writer, ())}")


# ------------------------------------------------------------------------------------- C-INPUT on a directory
SCHEMA_CENSUS = "ensemble-dir-census/1"


def _spelled(d) -> Path:
    """The absolute path of a directory input as given, refused when its spelling has a . or .. component: abspath
    collapses .. lexically while an open resolves it through any link (read 1, B3)."""
    if any(c in (".", "..") for c in str(d).split(os.sep)):
        raise ec.Refused(f"C-INPUT: {d} has a . or .. component: the census's lexical path and the writer's open "
                         "could name two directories (read 1, B3)")
    return Path(os.path.abspath(d))


def _walk(d: Path) -> dict[str, os.stat_result]:
    """Every regular file under ``d`` by its relative POSIX path, with its lstat; a symlink, or anything that is not a
    regular file or a directory, is a refusal. Nothing is opened."""
    d = Path(d)
    if os.path.islink(d) or not os.path.isdir(d):
        raise ec.Refused(f"C-INPUT: {d} is not a directory")
    _spelled(d)
    out = {}

    def stop(err):
        raise ec.Refused(f"C-INPUT: {d} could not be listed: {err}")
    for root, dirnames, filenames in os.walk(d, followlinks=False, onerror=stop):
        for name in [*dirnames, *filenames]:
            q = Path(root) / name
            st = os.lstat(q)
            if stat.S_ISLNK(st.st_mode) or not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):
                raise ec.Refused(f"C-INPUT: {q} under {d} is not a regular file")
            if stat.S_ISREG(st.st_mode):
                out[q.relative_to(d).as_posix()] = st
    return out


def dir_entries(d: Path, entries: list[dict]) -> dict[str, dict]:
    """The manifest entries that pin files under directory ``d``, by relative path: an entry whose name begins with
    ``d``'s last k components (k >= 1) and continues below it. An entry placed twice, or two entries on one file,
    is a refusal."""
    parts = Path(os.path.abspath(d)).parts
    out = {}
    for e in entries:
        name = Path(e["name"]).parts
        rels = {Path(*name[k:]).as_posix() for k in range(1, len(name)) if name[:k] == parts[-k:]}
        if len(rels) > 1:
            raise ec.Refused(f"C-INPUT: the manifest entry {e['name']} places two files under {d}")
        for rel in rels:
            if rel in out:
                raise ec.Refused(f"C-INPUT: two manifest entries pin {d}/{rel}")
            out[rel] = e
    return out


LSTAT_KEYS = ("size", "mtime_ns", "ino", "dev")


def _lstat_key(st: os.stat_result) -> dict:
    return {"size": st.st_size, "mtime_ns": st.st_mtime_ns, "ino": st.st_ino, "dev": st.st_dev}


def _set_diff(have, want) -> str:
    return f"extra {sorted(set(have) - set(want))[:5]}, missing {sorted(set(want) - set(have))[:5]}"


def dir_census(definition: str, manifest: Path, manifest_sha256: str, dirs: dict, out: Path) -> str:
    """The array's FIRST step for its directory inputs (the director, 2026-12-09): every file under each directory
    (path -> role) is hashed in full against its ONE manifest entry; the file set equals the manifest's; each file's
    lstat is taken before and after its hash and must not change. Writes ``out`` (``ensemble-dir-census/1``),
    exclusively, and returns its sha256. Every member then cites it (``--dir-census``) and checks only the file set
    and the lstat (``census_dir``)."""
    out = Path(out)
    if out.exists() or out.is_symlink():
        raise ec.Refused(f"{out} exists: a census is written once")
    entries = ec.input_manifest(_pinned(manifest, manifest_sha256, "the input manifest"), definition)
    rec = {"schema": SCHEMA_CENSUS, "definition": definition, "input_manifest_sha256": manifest_sha256,
           "node": socket.gethostname(), "slurm_job": os.environ.get("SLURM_JOB_ID"), "dirs": []}
    placed: dict[str, Path] = {}
    for d, role in sorted((_spelled(k), v) for k, v in dirs.items()):
        want, have = dir_entries(d, entries), _walk(d)
        for e in want.values():                     # one manifest entry, one file (read 1, Q3: bank/x under two banks)
            if placed.setdefault(e["name"], d) != d:
                raise ec.Refused(f"C-INPUT: the manifest entry {e['name']} pins a file under {placed[e['name']]} and "
                                 f"under {d}")
        if set(have) != set(want):
            raise ec.Refused(f"C-INPUT: {d} ({role}) is not its manifest's file set: {_set_diff(have, want)}")
        files = {}
        for rel in sorted(have):
            q = d / rel
            if ec.match_input(q, entries) is not want[rel]:
                raise ec.Refused(f"C-INPUT: {q} matches another manifest entry than {want[rel]['name']}")
            got = sha256_file_noatime(q)
            after = os.lstat(q)
            if _lstat_key(after) != _lstat_key(have[rel]) or got != want[rel]["sha256"]:
                raise ec.Refused(f"C-INPUT: {q} ({role}) is not its manifest pin {want[rel]['name']}, or changed "
                                 "while it was hashed")
            files[rel] = {"name": want[rel]["name"], "sha256": got, **_lstat_key(after)}
        rec["dirs"].append({"path": str(d), "realpath": os.path.realpath(d), "role": role, "files": files})
    rec["verdict"] = "PASS"
    raw = (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode()
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("xb") as fh:
        fh.write(raw)
    return ec.sha256_bytes(raw)


def check_census(path: Path, expect_sha256: str, definition: str, manifest_sha256: str) -> dict:
    """A member's view of the census: the pinned bytes, a PASS ``ensemble-dir-census/1`` of this definition and this
    input manifest."""
    rec = ec._strict_json(_pinned(path, expect_sha256, "the directory census"))
    if not isinstance(rec, dict) or rec.get("schema") != SCHEMA_CENSUS or rec.get("verdict") != "PASS" \
            or rec.get("definition") != definition or rec.get("input_manifest_sha256") != manifest_sha256 \
            or not isinstance(rec.get("dirs"), list):
        raise ec.Refused(f"C-INPUT: {path} is not a PASS {SCHEMA_CENSUS} of definition {definition} and this input "
                         "manifest")
    return rec


def census_dir(census: dict, d: Path, role: str, entries: list[dict]) -> dict[Path, dict]:
    """Per member, for one directory input: the census's record of this path and role; the directory's file set
    equals the census's and the manifest's; it resolves to the census's real path; each file's lstat (size,
    mtime_ns, inode, device) and pin equal the census's.
    Nothing is opened. Returns {absolute path: manifest entry}."""
    d = _spelled(d)
    recs = [r for r in census["dirs"] if isinstance(r, dict) and r.get("path") == str(d) and r.get("role") == role]
    if len(recs) != 1 or not isinstance(recs[0].get("files"), dict):
        raise ec.Refused(f"C-INPUT: the directory census has {len(recs)} records of {d} ({role}), not one")
    if recs[0].get("realpath") != os.path.realpath(d):
        raise ec.Refused(f"C-INPUT: {d} ({role}) now resolves to {os.path.realpath(d)}, not the census's "
                         f"{recs[0].get('realpath')}: an ancestor link was retargeted")
    files, want, have = recs[0]["files"], dir_entries(d, entries), _walk(d)
    if not set(have) == set(files) == set(want):
        raise ec.Refused(f"C-INPUT: {d} ({role}) is not its census's file set: {_set_diff(have, files)}; manifest: "
                         f"{_set_diff(files, want)}")
    out = {}
    for rel in sorted(have):
        f = files[rel]
        if not isinstance(f, dict) or {k: f.get(k) for k in LSTAT_KEYS} != _lstat_key(have[rel]):
            raise ec.Refused(f"C-INPUT: {d / rel} ({role}) changed after the census (size, mtime_ns, inode or "
                             "device)")
        if (f.get("name"), f.get("sha256")) != (want[rel]["name"], want[rel]["sha256"]):
            raise ec.Refused(f"C-INPUT: the census's pin of {d / rel} is not the manifest's")
        out[d / rel] = want[rel]
    return out


PRODUCT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_+.-]*\.npz")


def check_product_names(expected: list[str]) -> None:
    """Each product is named ``<stem>.npz`` by its plain file name (no directory, no ``./``, no ``..``): the roster,
    C-NOREF and the release manifest compare names by spelling (delta read, BLOCKER 1: ``--tag ./foo``)."""
    odd = [n for n in expected if not (isinstance(n, str) and PRODUCT_NAME.fullmatch(n) and ".." not in n)]
    if odd or not expected:
        raise ec.Refused(f"products {odd[:3]} are not plain <stem>.npz file names: the roster, C-NOREF and the release "
                         "manifest would not bind them")


class RunMode:
    """The run's mode, from split_run_args' options: the reproduction mode (code_guard against the references, as
    before) or the reference-free mode (C-SAMECODE against the class's passing 135 validation, the frozen roster,
    C-NOREF on 135 and C-INPUT). ``role`` names the writer's role (one writer serves several classes; LR's A3)."""

    def __init__(self, opts: dict, refs: list[Path] | None, *, writer: str, role: str):
        self.opts, self.refs, self.writer, self.role = opts, list(refs or ()), writer, role
        self.free = bool(opts.get("reference_free"))
        self.definition = opts["definition"]
        self.klass = opts.get("class")
        if self.klass is not None:
            check_class(self.klass, writer)
        self.entries, self.matched, self.recorded = [], {}, {}
        self._census, self._census_dirs, self._census_files = None, {}, set()
        self.manifest_sha256 = self.rows = self.samecode = self.census = None
        self._guard_key = self._guarded = None
        if self.free:
            raw = _pinned(opts["input_manifest"], opts["expect_input_manifest_sha256"], "the input manifest")
            self.entries = ec.input_manifest(raw, self.definition)
            self.manifest_sha256 = opts["expect_input_manifest_sha256"]

    def guard(self, deploy_root: Path, code_sha256: dict, writer_argv: list[str], expected: list[str]) -> dict | None:
        """Before any producer module is imported (the wrapper's main runs it first; read 1, B2b) and before any
        unfold. Reproduction: guard_or_refuse. Reference-free: every expected product is ONE row of the frozen roster
        on this definition, writer and argv, all of one class; on 135 none has a saved reference (C-NOREF); then
        C-SAMECODE. A second call with the same arguments returns the first's result; any other call is refused. A
        failed read is a refusal (read 1, M7)."""
        key = json.dumps([str(deploy_root), code_sha256, list(writer_argv), list(expected)], sort_keys=True,
                         default=str)
        if self._guard_key is not None:
            if key != self._guard_key:
                raise ec.Refused("the guard ran for another invocation")
            return self._guarded
        try:
            self._guarded = self._guard(deploy_root, code_sha256, writer_argv, expected)
        except (OSError, ValueError, TypeError, AttributeError, KeyError, zipfile.BadZipFile, RecursionError) as exc:
            raise ec.Refused(f"guard: {type(exc).__name__}: {exc}") from None
        self._guard_key = key
        return self._guarded

    def _guard(self, deploy_root, code_sha256, writer_argv, expected):
        check_product_names(expected)
        if not self.free:
            if self.definition != "135":
                raise ec.Refused(f"reproduction mode on {self.definition}: no saved reference binds it (use "
                                 "--reference-free; the director's ruling, 2026-12-09)")
            return guard_or_refuse(self.refs, deploy_root)
        raw = _pinned(self.opts["roster"], self.opts["expect_roster_sha256"], "the frozen roster")
        sha = argv_sha256(writer_argv)
        self.rows = [ec.roster_row(raw, self.definition, self.writer, n[:-4] if n.endswith(".npz") else n, sha)
                     for n in expected]
        classes = {r["class"] for r in self.rows}
        if len(classes) != 1:
            raise ec.Refused(f"one invocation's products are rostered in {len(classes)} classes")
        self.klass = classes.pop()
        check_class(self.klass, self.writer)
        if self.definition == "135":
            clash = sorted(set(expected) & set(release_products()))
            if clash:
                raise ec.Refused(f"C-NOREF: {clash[:5]} have saved 135 references; they run C-RERUN")
        self.samecode = samecode_guard(Path(self.opts["validation"]), self.opts["expect_validation_sha256"],
                                       deploy_root, code_sha256, writer=self.writer, role=self.role,
                                       klass=self.klass, rerun=(Path(self.opts["validation_rerun"]),
                                                                self.opts["expect_validation_rerun_sha256"]))
        return self.samecode

    def pinned_code(self) -> dict:
        """The producer code set the guard pinned (basename -> sha256): the validation's, or the references'."""
        if self.samecode:
            files = self.samecode["files"]
        elif self._guarded:
            files = {k: v for r in self._guarded["rows"] for k, v in r["files"].items()}
        else:
            return {}
        return {k.rsplit(":", 1)[-1]: v for k, v in files.items()}

    def check_loaded(self, mods: dict) -> dict | None:
        """After load_modules: every loaded producer module is the deploy's tracked blob and, where the guard pinned
        its basename, that digest (read 1, B2b). Stand-in modules (no ``_producer_dirs``) are not checked."""
        if "_producer_dirs" not in mods:
            return None
        if mods.get("_producer_root") is None:
            raise ec.Refused("mods has _producer_dirs but no explicit _producer_root")
        loaded = {k: v for k, v in mods.items() if not k.startswith("_")}     # the records, never modules
        return check_module_origins(mods["_producer_dirs"], loaded, pinned=self.pinned_code(),
                                    root=mods["_producer_root"])

    def check_inputs(self, files: dict | None = None, dirs: dict | None = None, ratios: dict | None = None) -> dict:
        """C-INPUT (reference-free; LR's A4): each argv-named FILE (path -> role) matches ONE manifest entry and hashes
        to it. Each argv-named DIRECTORY (path -> role) is checked against the array's first-step census
        (``dir_census``; the director, 2026-12-09): its file set equals the census's and the manifest's, and each
        file's lstat (size, mtime_ns, inode) equals the census's; the full re-hash is the census's, once per array.
        On 139 each matched entry's receipt is checked (ensemble_common.check_receipts). A failed read is a refusal,
        never a crash. Reproduction: a no-op."""
        if not self.free:
            return {"pass": True, "mode": "reproduction"}
        try:
            return self._check_inputs(files, dirs, ratios)
        except (OSError, ValueError, TypeError, AttributeError, KeyError) as exc:
            raise ec.Refused(f"C-INPUT: an input could not be read: {type(exc).__name__}: {exc}") from None

    def _check_inputs(self, files, dirs, ratios) -> dict:
        reads = {Path(p): r for p, r in (files or {}).items() if p is not None}
        used = []
        for ratio, role in (ratios or {}).items():      # an s5p-coarse-ratio/1 file and the rho npz it names
            if ratio is None:
                continue
            ratio = Path(ratio)
            if not stat.S_ISREG(os.lstat(ratio).st_mode):
                raise ec.Refused(f"C-INPUT: {ratio} ({role}) is not a regular file")
            raw = read_bytes_noatime(ratio)          # ONE read: pinned, then parsed (read 1, B4); no atime move
            entry = ec.match_input(ratio, self.entries)
            if ec.sha256_bytes(raw) != entry["sha256"]:
                raise ec.Refused(f"C-INPUT: {ratio} ({role}) is not its manifest pin {entry['name']}")
            self.matched[str(Path(os.path.abspath(ratio)))] = entry["sha256"]
            used.append(entry)
            rho = embedded_rho_bytes(raw)
            if rho is not None:
                reads[rho] = f"{role} rho_npz"
        dirs = {Path(d): r for d, r in (dirs or {}).items() if d is not None}
        if not reads and not dirs and not used:
            raise ec.Refused("C-INPUT: the wrapper named no inputs")
        if self.opts.get("dir_census") and not dirs:
            raise ec.Refused("C-INPUT: --dir-census given, but the writer reads no directory")
        n_files = len(reads) + len(used)
        for path, role in reads.items():
            if not stat.S_ISREG(os.lstat(path).st_mode):
                raise ec.Refused(f"C-INPUT: {path} ({role}) is not a regular file")
            entry = ec.match_input(path, self.entries)
            if sha256_file_noatime(path) != entry["sha256"]:       # a shared input: no atime move
                raise ec.Refused(f"C-INPUT: {path} ({role}) is not its manifest pin {entry['name']}")
            self.matched[str(Path(os.path.abspath(path)))] = entry["sha256"]
            used.append(entry)
        census = None
        if dirs:
            if not self.opts.get("dir_census"):
                raise ec.Refused("C-INPUT: the writer reads a directory; --dir-census (the array's first step) is "
                                 "required")
            census = check_census(Path(self.opts["dir_census"]), self.opts["expect_dir_census_sha256"],
                                  self.definition, self.manifest_sha256)
            self._census = census
            for d, role in dirs.items():
                self._census_dirs[d] = role
                for q, entry in census_dir(census, d, role, self.entries).items():
                    self.matched[str(q)] = entry["sha256"]
                    self._census_files.add(Path(str(q)))
                    used.append(entry)
            self.census = {"path": str(Path(self.opts["dir_census"]).resolve()),
                           "sha256": self.opts["expect_dir_census_sha256"]}
        receipts = ec.check_receipts(used, RECEIPT_REPO)
        return {"pass": True, "n_files": n_files, "n_dir_files": len(used) - n_files,
                "dir_census": self.census, "receipts": receipts}

    def recheck_inputs(self) -> dict:
        """After the writer: every input C-INPUT pinned hashes to its pin again (delta read, MAJOR 4: a ratio replaced
        between the preflight and the writer's own open). Directory files are lstat-checked against the census by
        ``census_dir``. Never raises: a record with ``pass``. Reproduction: a no-op."""
        if not self.free:
            return {"pass": True, "mode": "reproduction"}
        changed = {}
        for path, want in sorted(self.matched.items()):
            try:
                if Path(path) in self._census_files:
                    continue
                if sha256_file_noatime(path) != want:   # a shared input: no atime move under a sibling's guard
                    changed[path] = "not its pin"
            except Exception as exc:
                changed[path] = f"{type(exc).__name__}: {exc}"
        for d, role in self._census_dirs.items():
            try:
                census_dir(self._census, d, role, self.entries)
            except Exception as exc:
                changed[str(d)] = f"{type(exc).__name__}: {exc}"
        return {"pass": not changed, "n_rehashed": len(self.matched) - len(self._census_files), "changed": changed}

    def expect_recorded(self, fields: dict) -> None:
        """After the run, each product's meta must record these input digests (dotted meta key -> the input's path):
        input_npz_sha256, bkg_dump_sha256, ratio_sha256, hypothesis.sha256 and the like (LR's A4 (c))."""
        for key in ("input_npz_sha256", "bkg_dump_sha256"):
            if self.free and key in fields and fields[key] is None:
                raise ec.Refused(f"C-INPUT: the writer argv names no input for {key}: the reference-free mode needs "
                                 "it named and pinned")
        for key, path in fields.items():
            if path is not None and self.free:
                got = self.matched.get(str(Path(os.path.abspath(path))))
                if got is None:
                    raise ec.Refused(f"C-INPUT: {key} names {path}, which check_inputs did not pin")
                self.recorded[key] = got

    def check_recorded(self, product_meta: dict) -> bool:
        return all(_get(product_meta, key) == (True, want) for key, want in self.recorded.items())

    def side_meta_extra(self) -> dict:
        return {"input_manifest_sha256": self.manifest_sha256} if self.free else {}

    def record(self) -> dict:
        return {"mode": "reference-free" if self.free else "reproduction", "definition": self.definition,
                "role": self.role, "class": self.klass,
                **({"input_manifest_sha256": self.manifest_sha256, "roster_rows": self.rows,
                    "dir_census": self.census,
                    "roster_sha256": self.opts["expect_roster_sha256"], "inputs": self.matched,
                    "validation": self.samecode and self.samecode["validation"]} if self.free else {})}


def embedded_rho_bytes(raw: bytes) -> Path | None:
    """The rho npz an s5p-coarse-ratio/1 file names, which the writer opens at that literal path
    (``s5p_truths.py:239``): a C-INPUT read of its own (LR's A4 (d)). Parsed from the bytes that were pinned."""
    doc = ec._strict_json(raw)
    rho = doc.get("rho_npz") if isinstance(doc, dict) else None
    return Path(rho["path"]) if isinstance(rho, dict) and isinstance(rho.get("path"), str) else None


def finish_run(where: Path, rec_name: str, record: dict, ok: bool, expected: list[str]) -> bool:
    """End a (B) invocation. Writes, in order: the run record ``where/ensemble-union/<rec_name>`` (the wrappers' own
    path, kept for rerun-check and the pilot) with ``verdict``; ``where/<rec stem>.SHA256SUMS`` over this
    invocation's products, their side files and the record; the done marker ``where/<rec stem>.done``
    (``ensemble-capture/1``: publish_verdict's shape plus ``sha256sums`` and ``run_record``). Named after the record,
    so invocations that share an out directory (pvl_unfold, a single-product s5n_pseudo) never collide; the attempt
    is the done marker. Returns whether the verdict is PASS."""
    where = Path(where)
    rec_path = where / SIDE_DIR / rec_name
    stem = rec_name[:-len(".json")] if rec_name.endswith(".json") else rec_name
    sums, marker = where / f"{stem}.SHA256SUMS", where / f"{stem}.done"
    if sums.exists() or marker.exists() or rec_path.exists():
        raise ec.Refused(f"{stem}: its record, SHA256SUMS or done marker exists already")
    record["verdict"] = "PASS" if ok and record.get("complete", {}).get("pass") else "FAIL"
    products = {}
    for rec in record.get("side_files") or ():
        if rec.get("product") in expected:
            products[rec["product"]] = rec["product_sha256"]
            products[f"{SIDE_DIR}/{rec['side']}"] = rec["side_sha256"]
    rec_path.parent.mkdir(parents=True, exist_ok=True)
    ec.write_json_atomic(rec_path, record)
    products[f"{SIDE_DIR}/{rec_name}"] = ec.sha256_file(rec_path)
    with sums.open("x", encoding="ascii") as fh:
        fh.write("".join(f"{d}  {n}\n" for n, d in sorted(products.items())))
    ec.write_json_atomic(marker, {"schema": SCHEMA_DONE, "verdict": record["verdict"], "products": products,
                                  "sha256sums": sums.name, "sha256sums_sha256": ec.sha256_file(sums),
                                  "run_record": f"{SIDE_DIR}/{rec_name}"})
    return record["verdict"] == "PASS"


def _get(meta: dict, dotted: str):
    cur = meta
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return False, None
        cur = cur[part]
    return True, cur


def path_content_check(r_meta: dict, s_meta: dict, path_fields) -> tuple[dict, dict, dict]:
    """Input path fields in C-RERUN, as ENSEMBLE-DECLARATION.md §5 C-BIND (ii) words it (decl @ 2f11303e; the
    director's ruling of 2026-12-07). For each (path field, sha field):
    * the PATH string is excluded from the strict meta comparison ONLY where the same meta records that input's
      sha256 and the sha256 is compared: both metas must record the sha field, and the two must be equal;
    * where the reference meta records no sha, nothing is excluded: the path stays in the strict comparison.
    (Both writers compute the sha from the file they read, ``s5p_nullexp.py:343-346``, ``pvl_unfold.py:146,190``,
    so a reference without one is not expected.) The rerun's meta keeps the path it read and that sha.
    Returns (remade meta, saved meta, each without the excluded fields, per-field record)."""
    r_meta, s_meta = json.loads(json.dumps(r_meta)), json.loads(json.dumps(s_meta))
    rec = {}
    for pf, sf in path_fields:
        parent = pf.rpartition(".")[0]
        if parent:
            _, r_par = _get(r_meta, parent)
            _, s_par = _get(s_meta, parent)
            if r_par is None and s_par is None:          # e.g. "alternative": null in both: nothing to compare
                rec[pf] = {"pass": True, "why": "absent in both"}
                continue
        r_hp, r_path = _get(r_meta, pf)
        s_hp, s_path = _get(s_meta, pf)
        r_hs, r_sha = _get(r_meta, sf)
        s_hs, s_sha = _get(s_meta, sf)
        if not (s_hs and s_sha):                         # §5 (ii) does not apply: compared strictly, not excluded
            rec[pf] = {"pass": True, "why": "reference records no sha256: path compared strictly"}
            continue
        ok = bool(r_hs and r_sha == s_sha and r_hp and s_hp)
        rec[pf] = {"pass": ok, "sha256": s_sha, "remade_sha256": r_sha, "remade_path": r_path, "saved_path": s_path}
        for m in (r_meta, s_meta):           # both now checked above: the path excluded, the sha compared
            _drop_dotted(m, pf)
            _drop_dotted(m, sf)
    return r_meta, s_meta, rec


def _drop_dotted(meta: dict, dotted: str) -> None:
    head, _, rest = dotted.partition(".")
    if head in meta:
        if rest:
            if isinstance(meta[head], dict):
                _drop_dotted(meta[head], rest)
        else:
            del meta[head]


def _has_dotted(meta: dict, dotted: str) -> bool:
    head, _, rest = dotted.partition(".")
    if not isinstance(meta, dict) or head not in meta:
        return False
    return _has_dotted(meta[head], rest) if rest else True


def _hex64(x) -> bool:
    return isinstance(x, str) and len(x) == 64 and all(c in "0123456789abcdef" for c in x)


def rerun_member_set(remade: Path, want: dict, pattern: str = "*.npz") -> tuple[list[str], dict]:
    """The remade directory's products against the manifest's names (A3 rev 4.1 §6: each output directory holds
    exactly the roster's products, none missing, none extra). Returns (the names in both, sorted;
    {"missing": [...], "extra": [...]}); a rerun-check passes only when both lists are empty."""
    have = {p.name for p in Path(remade).glob(pattern) if p.is_file() and not p.is_symlink()}
    odd = sorted(p.name for p in Path(remade).glob(pattern) if not (p.is_file() and not p.is_symlink()))
    if odd:
        raise ec.Refused(f"{remade}: {odd} match {pattern} but are not regular files")
    return sorted(have & set(want)), {"missing": sorted(set(want) - have), "extra": sorted(have - set(want))}


def rerun_check(remade: Path, saved: Path, saved_sha256: str, path_fields=(), *, per_run_symmetric: bool = False,
                pins_pair: tuple[str, str] | None = None, relocation_verdict: str | None = None) -> dict:
    """C-RERUN for one product: the saved reference's bytes must hash to the manifest's sha256 first; then
    ensemble_common.check_rerun (every member, bit for bit; meta minus exactly PER_RUN; threads and numpy_version
    strict, the director's ruling of 2026-12-07). ``path_fields``: (path field, sha field) pairs handled by
    ``path_content_check`` (§5 C-BIND (ii)); none for ll5d_b and s5n_pseudo.

    A3 rev 4.1 §6's two comparator rules, as the grader enforces them (``v2_f2d_grade.compare_rerun`` at 40112a3e7);
    ll5d_b turns both on:
    * ``per_run_symmetric``: each PER_RUN key present on either side must be present on both;
    * ``pins_pair`` (old, new): the saved meta's ``pins_sha256`` must be exactly ``old`` and the remade one exactly
      ``new``, and only with ``relocation_verdict == "PASS"``; the pair is then removed from both before the strict
      meta comparison. Any other pins difference fails there."""
    s_sha, s_arr = ec.read_npz_hashed(saved)
    if s_sha != saved_sha256:
        raise ec.Refused(f"{Path(saved).name}: sha256 {s_sha} is not the manifest's {saved_sha256}")
    r_sha, r_arr = ec.read_npz_hashed(remade)
    r_meta, s_meta = json.loads(str(r_arr["meta"])), json.loads(str(s_arr["meta"]))
    paths = {}
    if path_fields:
        r_meta, s_meta, paths = path_content_check(r_meta, s_meta, path_fields)
    a3 = {}
    if per_run_symmetric:
        one_sided = [f for f in ec.PER_RUN if _has_dotted(r_meta, f) != _has_dotted(s_meta, f)]
        a3["per_run_symmetric"] = {"one_sided": one_sided, "pass": not one_sided}
    if pins_pair is not None:
        old, new = pins_pair
        if not (_hex64(old) and _hex64(new) and old != new):
            raise ec.Refused(f"the bound pins pair is not two distinct full sha256s: {pins_pair!r}")
        got = {"saved": s_meta.get("pins_sha256"), "remade": r_meta.get("pins_sha256")}
        a3["pins_pair"] = {**got, "relocation_verdict": relocation_verdict,
                           "pass": got["saved"] == old and got["remade"] == new and relocation_verdict == "PASS"}
        s_meta.pop("pins_sha256", None)
        r_meta.pop("pins_sha256", None)
    r_arr = dict(r_arr, meta=np.array(json.dumps(r_meta)))
    s_arr = dict(s_arr, meta=np.array(json.dumps(s_meta)))
    out = ec.check_rerun(r_arr, s_arr)
    out["path_content"] = paths
    out["a3"] = a3
    out["pass"] = bool(out["pass"] and all(v["pass"] for v in paths.values()) and all(v["pass"] for v in a3.values()))
    out["saved_sha256"] = s_sha
    out["remade_sha256"] = r_sha                      # the validation's C-RERUN evidence binds its product (LR)
    return out


def census_main(argv: list[str]) -> int:
    """``census --definition D --input-manifest F --expect-input-manifest-sha256 H --dir ROLE=PATH... --out F``: the
    array's first step for its directory inputs (``dir_census``). Prints one JSON line; rc 0 PASS, 2 refused."""
    import argparse
    ap = argparse.ArgumentParser(prog="ens_capture.py census")
    ap.add_argument("--definition", choices=ec.DEFINITIONS, required=True)
    ap.add_argument("--input-manifest", type=Path, required=True)
    ap.add_argument("--expect-input-manifest-sha256", required=True)
    ap.add_argument("--dir", action="append", required=True, help="ROLE=PATH, once per directory input")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    dirs = {}
    for item in a.dir:
        role, sep, path = item.partition("=")
        if not sep or not role or not path or path in dirs:
            ap.error(f"--dir {item!r} is not ROLE=PATH, or repeats a path")
        dirs[path] = role
    try:
        sha = dir_census(a.definition, a.input_manifest, a.expect_input_manifest_sha256, dirs, a.out)
    except (ec.Refused, OSError) as exc:
        print(json.dumps({"ens_capture census": "STOP", "refused": f"{type(exc).__name__}: {exc}"}))
        return 2
    print(json.dumps({"ens_capture census": "PASS", "out": str(a.out), "sha256": sha}))
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] != ["census"]:
        sys.exit("usage: ens_capture.py census ...")
    sys.exit(census_main(sys.argv[2:]))
