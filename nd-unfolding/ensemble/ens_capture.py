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
import subprocess
import sys
import types
from contextlib import contextmanager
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

SIDE_DIR = "ensemble-union"
SIDE_SUFFIX = ".union.npz"
SCHEMA_SIDE = ec.SCHEMA_UNION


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
                 unfold_target=None, onc=None, truth_target=None, *, definition: str, truth_reuse_key=None):
        """unfold_target: (module, attribute) of the function that runs ONE OmniFold loop and histograms
        wpush * w_truth over its first argument's pass_truth rows (default ``s5c_unfold.unfold``; pv-ladder:
        ``pvl_unfold.unfold``). onc: the omnifold_nn_core module that function calls (default ``s5c_unfold.onc``).
        truth_target: (module, attribute, rows) where rows(args, kwargs, result) gives (MCgen, row mask, w_truth, r,
        factor, x_true) (default ``s5n_pseudo.true_xsec`` with ``rows_true_xsec``).
        truth_reuse_key: None (each truth capture serves one product with xtrue_flat), or a function of a product's
        meta whose value (compared as sorted JSON) must be equal for every product that reuses one capture."""
        self.s5c, self.s5n, self.flat_index = s5c_unfold, s5n_pseudo, flat_index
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
        self.truth_uses, self.truth_key = 0, None   # product writes since the last truth capture, and their key
        self._truth_bound = False
        self.written: list[dict] = []
        self._orig = {}

    # -------------------------------------------------------------------------------------- the pass-throughs

    def _unfold(self, unf_in, *args, **kwargs):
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
                "fine_edges_sha256": ec.edges_sha256(edges), "code_sha256": code_digests(self.extra_code)}
        if "definition" in pmeta and pmeta["definition"] != self.definition:
            raise ec.Refused(f"{product.name}: the product's definition {pmeta['definition']!r} is not the run's "
                             f"{self.definition!r}")
        if "input_npz_sha256" in pmeta:
            meta["input_npz_sha256"] = pmeta["input_npz_sha256"]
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
        rec = {"product": product.name, "product_sha256": product_sha, "product_identity_sha256": identity,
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
        setattr(um, ua, self._unfold)
        setattr(tm, ta, self._truth)
        self.s5n.write_product = self._write_product
        try:
            yield self
        finally:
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
        rows.append({"reference": Path(ref).name, "pass": row_ok, "n_files": len(files), "differ": bad})
        ok &= row_ok
    return {"pass": ok, "rows": rows}


def guard_or_refuse(references: list[Path] | None, deploy_root: Path | None) -> dict | None:
    """code_guard over ``references`` (none given: None) against the PRODUCER checkout (``--producer-repo``), never
    the wrapper's own; a failure refuses the task before the writer runs."""
    if not references:
        return None
    if deploy_root is None:
        raise ec.Refused("code guard: no producer checkout given (--producer-repo)")
    g = code_guard(list(references), Path(deploy_root))
    if not g["pass"]:
        raise ec.Refused("code guard: " + json.dumps([r for r in g["rows"] if not r["pass"]])[:2000])
    return g


RUN_USAGE = "--definition {135,139} --producer-repo DIR [--code-reference F]..."


def split_run_args(rest: list[str], extra: tuple[str, ...] = ()) -> tuple[list[Path], list[str], dict]:
    """``--definition D --producer-repo DIR [--code-reference F]... [<extra option> V]... -- <writer argv>`` ->
    (references, writer argv, options). ``--definition`` (declaration §0.1) and ``--producer-repo`` (the CODE_PIN
    producer clone, rev 4 deploy rule) are required, once each; ValueError otherwise."""
    if "--" not in rest:
        raise ValueError("no --")
    k = rest.index("--")
    head, refs, opts = rest[:k], [], {}
    single = ("--definition", "--producer-repo", *extra)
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
    out = {"definition": opts.pop("--definition"), "producer_repo": Path(opts.pop("--producer-repo")),
           **{k2.lstrip("-").replace("-", "_"): v for k2, v in opts.items()}}
    return refs, rest[k + 1:], out


def producer_first(producer_repo: Path, subdirs: tuple[str, ...]) -> list[Path]:
    """Put the producer checkout's directories first on sys.path (rev 4 deploy rule: the writers come from the
    CODE_PIN clone, the wrapper from its own pinned checkout). The wrapper checkout's own nd-unfolding is removed
    from sys.path unless it IS the producer's. Returns the producer directories (``2d-unfolding`` included when the
    checkout has it: s5n_pseudo imports from it lazily, ``s5n_pseudo.py:257``)."""
    root = Path(producer_repo).resolve()
    dirs = [root / d for d in subdirs]
    missing = [str(d) for d in dirs if not d.is_dir()]
    if missing:
        raise ec.Refused(f"producer checkout {root} lacks {missing}")
    if (root / "2d-unfolding").is_dir() and root / "2d-unfolding" not in dirs:
        dirs.append(root / "2d-unfolding")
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
    names = {f.stem for d in allowed for f in d.glob("*.py")}
    seen, bad = {}, {}
    objs = [(n, m) for n, m in list(sys.modules.items()) if n in names and m is not None]
    for key, m in (mods or {}).items():
        if not isinstance(m, types.ModuleType):
            m = sys.modules.get(getattr(m, "__module__", ""), None)
        if m is not None:
            objs.append((getattr(m, "__name__", key), m))
    for name, m in objs:
        f = getattr(m, "__file__", None)
        where = Path(f).resolve().parent if f else None
        seen[name] = str(f)
        if where not in allowed:
            bad[name] = str(f)
    return {"pass": not bad, "n_modules": len(seen), "not_from_producer": bad}


def check_module_origins(dirs: list[Path], mods: dict | None = None) -> dict:
    rec = module_origins(dirs, mods)
    if not rec["pass"]:
        raise ec.Refused(f"modules not loaded from the producer checkout: {rec['not_from_producer']}")
    return rec


def require_new_out(out: Path) -> None:
    """The writers skip an existing product silently (ll5d_b.py:310-311; s5n_pseudo's --pseudo-seeds loop), so a
    wrapper run needs a new or empty out directory."""
    out = Path(out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ec.Refused(f"{out} exists and is not an empty directory: the writer would skip its products silently")


def complete(out: Path, expected: list[str], xtrue_expected: dict[str, bool], definition: str) -> dict:
    """C-COMPLETE for one job: every expected product has its side file; the side file links to the product on disk
    (C-LINK: product_identity_sha256 recomputed from the product), carries the run's definition and no raw
    product_sha256, and holds union_xtrue exactly when the product holds xtrue_flat. Nothing is filled by
    substitution."""
    rows, ok = [], True
    for name in expected:
        p = Path(out) / name
        s = side_path(p)
        row = {"product": name, "has_product": p.exists(), "has_side": s.exists(),
               "stop": stop_path(p).exists()}
        if row["has_product"] and row["has_side"]:
            _, side = ec.read_npz_hashed(s)
            meta = json.loads(str(side["meta"]))
            _, prod = ec.read_npz_hashed(p)
            try:
                ec.check_product_link(meta, prod)
                row["link_matches"] = True
            except ec.Refused:
                row["link_matches"] = False
            row["definition_matches"] = meta.get("definition") == definition and definition in ec.DEFINITIONS
            row["no_raw_sha"] = "product_sha256" not in meta
            row["xtrue_matches"] = ("union_xtrue" in side) == bool(xtrue_expected.get(name, False))
            row["pass"] = bool(row["link_matches"] and row["definition_matches"] and row["no_raw_sha"]
                               and row["xtrue_matches"] and not row["stop"])
        else:
            row["pass"] = False
        ok &= row["pass"]
        rows.append(row)
    return {"pass": bool(ok), "n_expected": len(expected), "n_pass": sum(r["pass"] for r in rows), "rows": rows}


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
    _, r_arr = ec.read_npz_hashed(remade)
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
    return out
