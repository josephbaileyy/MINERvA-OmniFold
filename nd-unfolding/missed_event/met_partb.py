#!/usr/bin/env python3
"""Missed-event test, Part B. Read the declared simulation bank at 139.57 MeV.

NPZ schema met-partb/2. All fields below are NumPy arrays, including scalars
(shape ()). Strings are NumPy Unicode. There are no objects or pickles.
The 136 originals (event file, cv.npz, 134 weight files) are opened with O_NOATIME, never with a plain read.
Rows of all (67, ...) arrays follow variations. The reporting cell axis is
R00 through R15 in H2 definition ID order.

schema                 () str         "met-partb/2"
declaration_sha256     () str         SHA-256 of the bound declaration with section 11
code_sha256            () str         JSON {path in the repository: SHA-256} of this file and each in CODE_SHA256
input_sha256           () str         JSON {event, cv, manifest, h2_definition: SHA-256}, of the bytes the job checked
atime_moved            () str         JSON list of {path, before, after}, in ns since 1970: the originals whose access
                                         time moved during the run, and nothing else did. Empty if none
variations           (67,) str        Variation names, lexicographically sorted
parameters           (67,) str        Parameter of each variation, in the same order
zero_parameters       (4,) str        Parameters with zero transfer error by construction
zero_variations       (8,) str        Variations checked before setting their B and variance to zero
B_u                (67,16) float64    Signed transfer error, percent of central cross section
var_B_u            (67,16) float64    Sampling variance of B_u, in percent squared
shift              (67,16) float64    Signed varied truth shift from central, in percent
error_over_shift   (67,16) float64    B_u / shift, signed and unitless, NaN at zero shift
B_tot_raw            (16,) float64    RMS within parameters, quadrature across parameters, in percent
B_tot                (16,) float64    Same total after subtracting sampling noise in square, in percent
noise                (16,) float64    Sum of parameter-averaged var_B_u, in percent squared
B_tot_se             (16,) float64    Fully correlated standard error, in percent
B_tot_half_width     (16,) float64    Section 4 half-width, 2.95 times B_tot_se, in percent
unsupported_missed_weight (16,) float64  Sum of central M in fine cells with fewer than 20 detected events
unsupported_missed_percent (16,) float64  Same missed contribution divided by flux bin by bin and
                                         expressed as a percent of the full central cross section
nonfinite_wt         (67,) int64      Non-finite entries replaced with zero, counted across each wt file
nonfinite_tdw        (67,) int64      Non-finite entries replaced with zero, counted across each tdw file
negative_wt          (67,) int64      Finite negative entries across each wt file
negative_tdw         (67,) int64      Finite negative entries across each tdw file
negative_missed      (67,) int64      Fine-grid cells with a negative varied missed sum, before cuts
variance_fallback    (67,) int64      Supported fine-grid cells using full truth residual sums
detected_fine     (65856,) int64      In-grid detected counts, in flat C order
mc_rows                () int64      Rows in the event file (also the length of the truth arrays)
sentinel_rows          () int64      Expected alignment exceptions, using the version 2 rule
event_off_grid         () int64      Truth-selected event rows outside the grid
truth_off_grid         () int64      Truth-array rows outside the grid
completeness_max       () float64    Largest per-cell relative event-file completeness deviation
proxy_weight_max       () float64    Largest relative EtaNCEL_0 wt deviation from w_truth
proxy_fine_max         () float64    Largest per-cell relative central truth proxy deviation
proxy_total_deviation  () float64    Relative central truth proxy deviation over the whole grid
zero_control_max       () float64    Largest absolute B_u of the eight zero controls, in percent
"""
from __future__ import annotations

import argparse
from collections import Counter
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from typing import NamedTuple

import numpy as np

DECLARATION_SHA256 = "1fc9f2c603d1f3e2288a26a945ada94275406154f9c177f58cb69d8eeb20ba3c"
EVENT_SHA256 = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"
CV_SHA256 = "a91ada468314a2183bdd77d17cbcee6ef6357c58dee7c7377838f38d758ea8cd"
MANIFEST_SHA256 = "527d9cd223c5464cf30f7491bfce8520d98be5660af73967e66185e7bbc2db77"
H2_SHA256 = "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"
PROXY_SHA256 = "c0ae3c18b7dde9261509e4b6f1007d7578f028e9bee4fc3619291565b601524b"
CODE_SHA256 = {
    "s1_assemble.py": "b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7",
    "s5p_stage1_inspect.py": "26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71",
    "s5e_trace.py": "c47e9dd3feef9eab323e40f4e0da770ad67e86431a1ce95f99a10007decc66c1",
    "omnifold_nn_core.py": "24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582",
    "s5c_pseudo.py": "b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c",
    "s5c_unfold.py": "1e25d57bd862c84169d9edd4abd57e8aa0e7deb1b35c7cbe3332cc9b14c362de",
    "s5n_pseudo.py": "029745a40c0b35edd313fd03c19ae1524d774f14ce4842e6e60728cbd69f9945",
    "xsec_nd.py": "454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5",
    "writer_temp.py": "6f08a1b0e358c48340295eadf877a0ab538a4d3afcbf78092417df39a9c5d9cc",
    "ref_g1/ref_g1.py": "8e34c48552857f5eec55e1067f70f4d26b2a6de0eaae46c57983fd91fbc6e7b1",
    "ibu1/ibu1.py": "f862a953425c006f6c73f2190bd65172eb9295f0f6c181d3d2247d4de881cf12",
}
N_ROWS, N_FINE, N_CELLS = 32_849_103, 65_856, 16
SENTINEL_ROWS = 2801
MIN_DETECTED = 20
CHUNK_ROWS = 1 << 20
ZERO_PARAMETERS = ("EtaNCEL", "MaNCEL", "NormDISCC", "NormNCRES")
ZERO_VARIATIONS = tuple(f"{p}_{i}" for p in ZERO_PARAMETERS for i in range(2))
PROXY = "EtaNCEL_0"
TD_COORDS = ("td_pt", "td_pz", "td_ea", "td_q3", "td_w")


# Open an original without moving its access time. If that fails the job stops: no plain read instead.
def open_original(path):
    import ref_g1  # loaded by study_grid, after its pin
    try:
        return ref_g1.open_noatime(path)
    except ref_g1.GateFailure as exc:
        raise OSError(str(exc)) from None


# np.load(path, mmap_mode="r", allow_pickle=False), which takes no open file. The map keeps O_NOATIME.
def map_original(path):
    header = {(1, 0): np.lib.format.read_array_header_1_0, (2, 0): np.lib.format.read_array_header_2_0}
    with open_original(path) as f:
        version = np.lib.format.read_magic(f)
        if version not in header:
            raise ValueError(f"{path.name}: unexpected .npy version {version}")
        shape, fortran, dtype = header[version](f)
        if dtype.hasobject:
            raise ValueError(f"{path.name}: Python objects can't be memory-mapped")
        return np.memmap(f, dtype=dtype, mode="r", offset=f.tell(), shape=shape, order="F" if fortran else "C")


def file_state(path):
    st = os.stat(path)
    return dict(size=st.st_size, mtime=st.st_mtime_ns, atime=st.st_atime_ns, inode=st.st_ino)


# A changed size, modification time or inode stops the job. An access time that moved alone is reported: this job
# can't move one, so something else read the file.
def check_unmoved(before):
    atime_moved = []
    for path, old in before.items():
        now = file_state(path)
        moved = [key for key in old if now[key] != old[key]]
        if moved == ["atime"]:
            atime_moved.append(dict(path=str(path), before=old["atime"], after=now["atime"]))
        elif moved:
            raise ValueError(f"{path.name} changed during the run: {', '.join(moved)}")
    for row in atime_moved:
        print(f"ATIME MOVED: {row['path']}, before {row['before']}, after {row['after']} (ns since 1970)")
    return atime_moved


def require_sha(path, expected, opener=lambda path: path.open("rb")):
    h = hashlib.sha256()
    with opener(path) as f:
        for block in iter(lambda: f.read(1 << 24), b""):
            h.update(block)
    if h.hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch for {path.name}")
    return h.hexdigest()


def study_grid(definition):
    nd = Path(__file__).resolve().parents[1]
    own = Path(__file__).resolve()
    code = {str(own.relative_to(nd.parent)): hashlib.sha256(own.read_bytes()).hexdigest()}
    for name, digest in CODE_SHA256.items():
        code[str((nd / name).relative_to(nd.parent))] = require_sha(nd / name, digest)
    h2 = require_sha(definition, H2_SHA256)
    previous_path = list(sys.path)
    sys.path[:0] = [str(nd), str(nd / "ref_g1")]
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        from s1_assemble import fine_map, s1
        from s5e_trace import flat_index
        import ref_g1  # noqa: F401  (for open_original)
    finally:
        sys.dont_write_bytecode = previous
        sys.path[:] = previous_path
    return fine_map(definition), [np.asarray(s1.FINE[axis]) for axis in s1.AXES], flat_index, code, h2


def parameter(variation):
    return variation.rsplit("_", 1)[0]


def bank_pins(manifest):
    data = json.loads(manifest.read_text())
    if data["definition"] != "139":
        raise ValueError("wrong bank definition")
    pins = {}
    for entry in data["inputs"]:
        path = Path(entry["name"])
        if path.parent != Path("bank_v2") or not path.name.endswith(("_tdw.npy", "_wt.npy")):
            continue
        if path.name in pins or not re.fullmatch("[0-9a-f]{64}", entry["sha256"]):
            raise ValueError(f"invalid bank pin for {path.name}")
        pins[path.name] = entry["sha256"]
    names = sorted(key.removesuffix("_tdw.npy") for key in pins
                   if key.endswith("_tdw.npy") and not key.startswith(("Flux_", "GEANT_")))
    if len(names) != 67:
        raise ValueError(f"expected 67 variations, found {len(names)}")
    for name in names:
        if not re.fullmatch(r"[A-Za-z0-9_]+_[0-9]+", name) or f"{name}_wt.npy" not in pins:
            raise ValueError(f"invalid or incomplete variation {name}")
    counts = Counter(map(parameter, names))
    if len(counts) != 33 or counts["2p2h"] != 3 or any(
            n != 2 for p, n in counts.items() if p != "2p2h"):
        raise ValueError(f"invalid parameter counts for {len(counts)} parameters")
    if any(pins.get(f"{name}_tdw.npy") != PROXY_SHA256 for name in ZERO_VARIATIONS):
        raise ValueError("central truth proxy hashes disagree with the eight declared pins")
    return names, pins


def checked(array, name, shape, kinds="fiu"):
    if not isinstance(array, np.ndarray) or array.shape != shape or array.dtype.kind not in kinds:
        raise ValueError(f"{name} must be a numeric array of shape {shape} with dtype kind in {kinds}")
    return array


def chunks():
    for start in range(0, N_ROWS, CHUNK_ROWS):
        yield slice(start, min(start + CHUNK_ROWS, N_ROWS))


def align(event, cv, gen):
    # Version 2's check_alignment for MCgen and the two pass flags only.
    bank_gen = checked(cv["MCgen"], "cv MCgen", (N_ROWS, 5))
    for key in ("pass_truth", "pass_reco"):
        flags = checked(cv[key], f"cv {key}", (N_ROWS,), "biu")
        if not np.array_equal(flags, event[key]):
            raise ValueError(f"alignment FAIL: {key} differs")
    outside, sentinels = 0, 0
    for rows in chunks():
        b, e = bank_gen[rows], gen[rows]
        differ = np.any(b != e, axis=1)
        sentinel = np.any(np.isnan(b), axis=1) & np.any(e < -9000, axis=1)
        outside += np.count_nonzero(differ & ~sentinel)
        sentinels += np.count_nonzero(sentinel)
    if outside or sentinels != SENTINEL_ROWS:
        raise ValueError(f"alignment FAIL: {outside} other differences, "
                         f"{sentinels} sentinel rows, expected {SENTINEL_ROWS}")
    print(f"alignment PASS: {N_ROWS} event rows, {sentinels} sentinel rows, {outside} other differences")
    return sentinels


def binned(flat, values):
    inside = flat >= 0
    return np.bincount(flat[inside], values[inside], minlength=N_FINE).astype(np.float64, copy=False)


def relative_max(actual, reference):
    delta = np.abs(np.asarray(actual) - reference)
    scale = np.abs(reference)
    relative = np.where(delta == 0, 0.0, np.inf)
    np.divide(delta, scale, out=relative, where=scale != 0)
    return float(relative.max())


def control(label, deviation, tolerance):
    ok = deviation <= tolerance
    print(f"{label} {'PASS' if ok else 'FAIL'}: largest deviation {deviation:.9g}")
    if not ok:
        raise ValueError(f"{label} exceeds {tolerance:g}")


def read_central(event_path, cv_path, expected_edges, flat_index):
    shape = tuple(len(e) - 1 for e in expected_edges)
    with open_original(event_path) as event_file, open_original(cv_path) as cv_file, \
            np.load(event_file, allow_pickle=False) as event, np.load(cv_file, allow_pickle=False) as cv:
        edges = []
        for i, expected in enumerate(expected_edges):
            key = f"edges_{i}"
            stored = checked(event[key], key, expected.shape, "f")
            if not np.array_equal(stored, expected.astype(stored.dtype)):
                raise ValueError(f"{key} differs from the reporting grid")
            edges.append(stored.astype(np.float64))
        denom = checked(event["denom_nd"], "denom_nd", shape).astype(np.float64).ravel()
        flux = checked(event["flux"], "flux", (shape[0],)).astype(np.float64)
        if not np.all(np.isfinite(denom)) or not np.all(np.isfinite(flux) & (flux > 0)):
            raise ValueError("non-finite denominator or invalid flux")
        gen = checked(event["MCgen"], "MCgen", (N_ROWS, 5))
        flags = {k: checked(event[k], k, (N_ROWS,), "biu") for k in ("pass_truth", "pass_reco")}
        if any(np.any((f != 0) & (f != 1)) for f in flags.values()):
            raise ValueError("invalid selection flags")
        sentinels = align(flags, cv, gen)
        wt = checked(event["w_truth"], "w_truth", (N_ROWS,)).astype(np.float64)
        if not np.all(np.isfinite(wt)):
            raise ValueError("non-finite central event weights")
        truth_coords = [checked(cv[key], key, (N_ROWS,)) for key in TD_COORDS]
        eflat, tflat = np.empty(N_ROWS, np.int32), np.empty(N_ROWS, np.int32)
        for rows in chunks():
            eflat[rows] = flat_index(gen[rows], edges)
        for rows in chunks():
            tflat[rows] = flat_index(np.column_stack([x[rows] for x in truth_coords]), edges)

    selected = flags["pass_truth"].astype(bool, copy=False)
    detected = selected & flags["pass_reco"].astype(bool, copy=False)
    counts = dict(mc_rows=N_ROWS, sentinel_rows=sentinels,
                  event_off_grid=np.count_nonzero(selected & (eflat < 0)),
                  truth_off_grid=np.count_nonzero(tflat < 0))
    print(f"off grid: {counts['event_off_grid']} truth-selected event rows, "
          f"{counts['truth_off_grid']} truth-array rows")
    eflat[~selected] = -1
    completeness = relative_max(binned(eflat, wt), denom)
    control("event completeness", completeness, 1e-3)
    counts["completeness_max"] = completeness
    eflat[~detected] = -1
    k = np.repeat(1.0 / flux, N_FINE // shape[0])
    return eflat, wt, tflat, denom, k, counts


def weight_map(bank, pins, name, suffix):
    filename = f"{name}_{suffix}.npy"
    path = bank / filename
    require_sha(path, pins[filename], open_original)
    return checked(map_original(path), filename, (N_ROWS,))


def central_truth(bank, pins, wt, tflat, denom):
    proxy_max = 0.0
    proxy_wt = weight_map(bank, pins, PROXY, "wt")
    for rows in chunks():
        if not np.all(np.isfinite(proxy_wt[rows])):
            raise ValueError("non-finite central proxy event weights")
        proxy_max = max(proxy_max, relative_max(proxy_wt[rows], wt[rows]))
    control("central proxy event weights", proxy_max, 1.2e-7)
    del proxy_wt

    truth_wt = weight_map(bank, pins, PROXY, "tdw").astype(np.float64, subok=False)
    if not np.all(np.isfinite(truth_wt)):
        raise ValueError("non-finite central proxy truth weights")
    truth = binned(tflat, truth_wt)
    fine_max = relative_max(truth, denom)
    control("central proxy fine totals", fine_max, 1e-3)
    total_dev = relative_max(truth.sum(), denom.sum())
    control("central proxy grid total", total_dev, 1e-6)
    return truth_wt, dict(proxy_weight_max=proxy_max, proxy_fine_max=fine_max,
                          proxy_total_deviation=total_dev)


class Sample(NamedTuple):
    flat: np.ndarray
    weight: np.ndarray
    total: np.ndarray
    square: np.ndarray


def sample(flat, weight):
    return Sample(flat, weight, binned(flat, weight), binned(flat, weight ** 2))


# M_f from separate fine-cell histograms.
def central_missed(detected, truth):
    missed = truth - detected
    tolerance = 1e-9 * truth
    if np.any(truth < 0) or np.any(missed < -tolerance):
        raise ValueError("negative central truth or missed sum")
    return np.where(np.abs(missed) <= tolerance, 0.0, missed)


def clean_weights(values):
    return np.nan_to_num(np.asarray(values, np.float64), nan=0.0, posinf=0.0, neginf=0.0)


# Varied first and second moments, with diagnostics over the entire weight file.
def varied_moments(source, varied):
    total, square, cross = np.zeros((3, N_FINE))
    nonfinite, negative = 0, 0
    for rows in chunks():
        raw = varied[rows]
        finite = np.isfinite(raw)
        nonfinite += np.count_nonzero(~finite)
        negative += np.count_nonzero(finite & (raw < 0))
        flat = source.flat[rows]
        inside = flat >= 0
        cells = flat[inside]
        w = clean_weights(raw[inside])
        total += np.bincount(cells, w, minlength=N_FINE)
        square += np.bincount(cells, w ** 2, minlength=N_FINE)
        cross += np.bincount(cells, w * source.weight[rows][inside], minlength=N_FINE)
    return total, square, cross, nonfinite, negative


# R_D and R_M. An unsupported fine cell contributes neither ratio.
def ratios(detected, missed, varied_detected, varied_missed, supported):
    if np.any(supported & (detected == 0)):
        raise ValueError("zero central detected sum in a supported fine cell")
    rd = np.divide(varied_detected, detected, out=np.zeros_like(detected), where=supported)
    rm = np.divide(varied_missed, missed, out=np.zeros_like(missed), where=supported)
    return rd, rm


def residual_squares(source, varied, ratio, include):
    numerator = np.zeros(N_FINE)
    for rows in chunks():
        flat = source.flat[rows]
        inside = (flat >= 0) & include[flat]
        cells = flat[inside]
        residual = clean_weights(varied[rows][inside]) - ratio[cells] * source.weight[rows][inside]
        numerator += np.bincount(cells, residual ** 2, minlength=N_FINE)
    return numerator


# Var(R_D), computed from the event residuals.
def detected_variance(source, varied, rd, supported):
    numerator = residual_squares(source, varied, rd, supported)
    return np.divide(numerator, source.total ** 2, out=np.zeros_like(rd), where=supported)


# Var(R_M), using truth-minus-detected moments or the full truth residual sum.
def missed_variance(detected, truth, d_moments, t_moments, tdw, missed, rm, supported):
    u2 = t_moments[1] - d_moments[1]
    uw = t_moments[2] - d_moments[2]
    w2 = truth.square - detected.square
    numerator = u2 - 2 * rm * uw + rm ** 2 * w2
    fallback = supported & ((u2 < 0) | (w2 < 0) | (numerator < 0))
    if np.any(fallback):
        full = residual_squares(truth, tdw, rm, fallback)
        numerator[fallback] = full[fallback]
    var = np.divide(numerator, missed ** 2, out=np.zeros_like(rm), where=supported)
    return var, np.count_nonzero(fallback)


def report(fine, cell_map):
    inside = cell_map >= 0
    return np.bincount(cell_map[inside], fine[inside], minlength=N_CELLS)


# B_u and Var(B_u), in percent and percent squared.
def transfer(rd, rm, vd, vm, weighted_missed, denominator, cell_map):
    bias = 100 * report(weighted_missed * (rd - rm), cell_map) / denominator
    var = 100 ** 2 * report(weighted_missed ** 2 * (vd + vm), cell_map) / denominator ** 2
    return bias, var


# The truth shift from central, and signed error over the shift.
def variation_shift(varied_truth, k, denominator, cell_map, bias):
    shift = 100 * (report(k * varied_truth, cell_map) / denominator - 1)
    quotient = np.divide(bias, shift, out=np.full_like(shift, np.nan), where=shift != 0)
    return shift, quotient


def evaluate(bank, pins, name, detected, truth, missed, supported, k, denominator, cell_map):
    wt = weight_map(bank, pins, name, "wt")
    tdw = weight_map(bank, pins, name, "tdw")
    d = varied_moments(detected, wt)
    t = varied_moments(truth, tdw)
    varied_missed = t[0] - d[0]
    rd, rm = ratios(detected.total, missed, d[0], varied_missed, supported)
    vd = detected_variance(detected, wt, rd, supported)
    vm, fallback = missed_variance(detected, truth, d, t, tdw, missed, rm, supported)
    weighted_missed = np.where(supported, k * missed, 0.0)
    bias, var = transfer(rd, rm, vd, vm, weighted_missed, denominator, cell_map)
    return bias, var, t[0], dict(nonfinite_wt=d[3], nonfinite_tdw=t[3],
                                  negative_wt=d[4], negative_tdw=t[4],
                                  negative_missed=np.count_nonzero(varied_missed < 0),
                                  variance_fallback=fallback)


# B_tot before and after subtracting noise, with fully correlated standard error.
def combine(parameters, bias, variance):
    squared, noise, correlated = (np.zeros(bias.shape[1]) for _ in range(3))
    for p in sorted(set(parameters)):
        group = parameters == p
        squared += np.mean(bias[group] ** 2, axis=0)
        noise += np.mean(variance[group], axis=0)
        correlated += np.mean(np.abs(bias[group]) * np.sqrt(variance[group]), axis=0)
    raw = np.sqrt(squared)
    se = np.divide(correlated, raw, out=np.sqrt(noise), where=raw != 0)
    return dict(B_tot_raw=raw, B_tot=np.sqrt(np.maximum(0.0, squared - noise)), noise=noise,
                B_tot_se=se, B_tot_half_width=2.95 * se)


def collect(event, bank, manifest, definition):
    inputs = dict(manifest=require_sha(manifest, MANIFEST_SHA256))
    cell_map, edges, flat_index, code, inputs["h2_definition"] = study_grid(definition)
    names, pins = bank_pins(manifest)
    cv = bank / "cv.npz"
    before = {path: file_state(path) for path in (
        event, cv, *(bank / f"{name}_{suffix}.npy" for name in names for suffix in ("wt", "tdw")))}
    inputs["event"] = require_sha(event, EVENT_SHA256, open_original)
    inputs["cv"] = require_sha(cv, CV_SHA256, open_original)
    eflat, wt, tflat, denom, k, controls = read_central(event, cv, edges, flat_index)
    truth_wt, proxy_controls = central_truth(bank, pins, wt, tflat, denom)
    # M_f needs both sums from 32-bit weights. w_truth is 64-bit, so a fully detected cell would not cancel.
    wt = weight_map(bank, pins, PROXY, "wt").astype(np.float64, subok=False)
    detected, truth = sample(eflat, wt), sample(tflat, truth_wt)
    missed = central_missed(detected.total, truth.total)
    counts = np.bincount(eflat[eflat >= 0], minlength=N_FINE).astype(np.int64, copy=False)
    supported = (counts >= MIN_DETECTED) & (missed > 0)
    unsupported = np.where(counts < MIN_DETECTED, missed, 0.0)
    denominator = report(k * truth.total, cell_map)
    if np.any(denominator <= 0):
        raise ValueError("zero central cross section in a reporting cell")

    results = []
    zero_max = 0.0
    for name in names:
        start = time.monotonic()
        bias, var, varied_truth, diagnostics = evaluate(
            bank, pins, name, detected, truth, missed, supported, k, denominator, cell_map)
        if name in ZERO_VARIATIONS:
            zero_max = max(zero_max, float(np.max(np.abs(bias))))
            bias.fill(0.0)
            var.fill(0.0)
        shift, quotient = variation_shift(varied_truth, k, denominator, cell_map, bias)
        results.append(dict(B_u=bias, var_B_u=var, shift=shift, error_over_shift=quotient, **diagnostics))
        print(f"{name}: {time.monotonic() - start:.2f}s, "
              + ", ".join(f"{key}={value}" for key, value in diagnostics.items()))
    atime_moved = check_unmoved(before)
    control("zero variations", zero_max, np.nextafter(1e-4, 0.0))

    arrays = {key: np.asarray([row[key] for row in results]) for key in results[0]}
    parameters = np.asarray([parameter(name) for name in names])
    return dict(schema="met-partb/2", declaration_sha256=DECLARATION_SHA256, variations=names,
                code_sha256=json.dumps(code), input_sha256=json.dumps(inputs), atime_moved=json.dumps(atime_moved),
                parameters=parameters, zero_parameters=ZERO_PARAMETERS, zero_variations=ZERO_VARIATIONS,
                detected_fine=counts, zero_control_max=zero_max,
                unsupported_missed_weight=report(unsupported, cell_map),
                unsupported_missed_percent=100 * report(k * unsupported, cell_map) / denominator,
                **controls, **proxy_controls, **arrays,
                **combine(parameters, arrays["B_u"], arrays["var_B_u"]))


def rename_new(source, target):
    # Atomically publish a complete file and refuse a concurrently created target.
    libc = ctypes.CDLL(None, use_errno=True)
    src, dst = os.fsencode(source), os.fsencode(target)
    if sys.platform.startswith("linux") and hasattr(libc, "renameat2"):
        status = libc.renameat2(-100, src, -100, dst, 1)  # AT_FDCWD, RENAME_NOREPLACE
    elif sys.platform == "darwin":
        status = libc.renamex_np(src, dst, 4)  # RENAME_EXCL
    else:
        raise OSError("atomic no-replace rename unavailable")
    if status:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), target)


def write_product(path, arrays):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as out:
            temp = Path(out.name)
            np.savez(out, **arrays)
        rename_new(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read the declared missed-event test, Part B")
    for name in ("event", "bank", "manifest", "h2_definition", "output"):
        parser.add_argument(name, type=Path)
    a = parser.parse_args(argv)
    start = time.monotonic()
    try:
        if os.path.lexists(a.output):
            raise FileExistsError(f"output already exists: {a.output}")
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            arrays = collect(a.event, a.bank, a.manifest, a.h2_definition)
        write_product(a.output, arrays)
    except (OSError, ValueError, KeyError, FloatingPointError, ImportError, SystemExit) as exc:
        print(f"Part B FAIL after {time.monotonic() - start:.2f}s: {exc}", file=sys.stderr)
        return 1
    print(f"Part B PASS: {len(arrays['variations'])} variations, {N_CELLS} reporting cells, "
          f"{time.monotonic() - start:.2f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
