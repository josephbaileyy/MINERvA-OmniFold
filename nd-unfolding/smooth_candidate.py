#!/usr/bin/env python3
"""Run the pinned C2 refinement under SMOOTH-CONSTANTS-1221.

``main`` is M1's only observed-data entry. SMOOTH-DATA-GUARD-1221
requires it to reject observed-data arguments before reading any input.
G5 observed data runs through the M5-hybrid path.
"""

import argparse
import hashlib
import json
import math
import sys
import time
from numbers import Integral
from pathlib import Path
from pickle import UnpicklingError
from zipfile import BadZipFile

import numpy as np

_PATH = Path(__file__).resolve()
_2D = _PATH.parent.parent / "2d-unfolding"
if str(_2D) not in sys.path:
    sys.path.insert(0, str(_2D))
from srff_refine import SRFFRefusal, draw_frequencies, refine_stay_positive_srff


class SmoothRefusal(ValueError):
    """The pinned C2 configuration or its inputs failed validation."""


CANDIDATES = ("C2",)
N_ROWS = 3289238
N_ROWS_SOURCE = "fs4-manifest-full.json sha256 7ae20ea015d23ca11eb08ba1b8f642c6caa17549059f5204d032b361513bdb26"
_SCHEMA = "smooth-config-c2/1"
_MODULE = "srff_refine.py"


def _sha256_path(path):
    digest = hashlib.sha256()
    try:
        with Path(path).open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
    except (OSError, TypeError, ValueError) as exc:
        raise SmoothRefusal("cannot hash file") from exc
    return digest.hexdigest()


def _float64_bytes(array):
    return np.asarray(array, dtype=np.float64).tobytes()


def _check_n_rows(n_rows):
    if not isinstance(n_rows, Integral) or n_rows != N_ROWS:
        raise SmoothRefusal("n_rows must equal the pinned row count")


def _template_stats(template_feat):
    try:
        feat = np.asarray(template_feat, dtype=np.float64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise SmoothRefusal("invalid template features") from exc
    if feat.ndim != 2 or feat.shape[1] != 5 or not feat.size or not np.isfinite(feat).all():
        raise SmoothRefusal("template features must be a nonempty finite five-column matrix")
    with np.errstate(over="ignore", invalid="ignore"):
        mean = feat.mean(axis=0)
        sd = feat.std(axis=0, ddof=0)
    if not (np.isfinite(mean).all() and np.isfinite(sd).all() and (sd > 0).all()):
        raise SmoothRefusal("template means must be finite and standard deviations finite and positive")
    return mean, sd


def _draw(D, seed):
    try:
        return draw_frequencies(5, D, seed)
    except (TypeError, ValueError, OverflowError, RuntimeError) as exc:
        raise SmoothRefusal("cannot draw pinned frequencies and phases") from exc


def build_c2_manifest(template_feat, n_rows, D, c, seed, tol, max_iter, threads):
    _check_n_rows(n_rows)
    mean, sd = _template_stats(template_feat)
    freq, phase = _draw(D, seed)
    doc = dict(schema=_SCHEMA, module=_MODULE, n_rows_source=N_ROWS_SOURCE, n_rows=N_ROWS,
               D=D, c=c, seed=seed, tol=tol, max_iter=max_iter, threads=threads)
    for name, array in (("mean", mean), ("sd", sd), ("freq", freq), ("phase", phase)):
        doc[name] = array.tolist()
        doc[f"{name}_sha256"] = hashlib.sha256(_float64_bytes(array)).hexdigest()
    return doc


def write_manifest(doc, path):
    Path(path).write_bytes((json.dumps(doc, sort_keys=True, indent=1) + "\n").encode("utf-8"))


def load_manifest(path, sha256):
    try:
        raw = Path(path).read_bytes()
    except (OSError, TypeError, ValueError) as exc:
        raise SmoothRefusal("cannot read C2 manifest") from exc
    if hashlib.sha256(raw).hexdigest() != sha256:
        raise SmoothRefusal("C2 manifest digest does not match")
    try:
        doc = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise SmoothRefusal("invalid C2 manifest JSON") from exc
    if not isinstance(doc, dict):
        raise SmoothRefusal("C2 manifest must be an object")
    for name, value in (("schema", _SCHEMA), ("module", _MODULE), ("n_rows_source", N_ROWS_SOURCE)):
        if doc.get(name) != value:
            raise SmoothRefusal(f"invalid C2 manifest {name}")
    _check_n_rows(doc.get("n_rows"))
    D = doc.get("D")
    if type(D) is not int or D not in (64, 128, 256):
        raise SmoothRefusal("invalid C2 manifest D")
    if doc.get("c") not in (1e-4, 1e-3, 1e-2):
        raise SmoothRefusal("invalid C2 manifest c")
    for name in ("seed", "max_iter", "threads"):
        value = doc.get(name)
        if type(value) is not int or value <= 0:
            raise SmoothRefusal(f"invalid C2 manifest {name}")
    tol = doc.get("tol")
    try:
        valid_tol = type(tol) in (int, float) and tol > 0 and math.isfinite(tol)
    except OverflowError:
        valid_tol = False
    if not valid_tol:
        raise SmoothRefusal("invalid C2 manifest tol")

    arrays = {}
    for name, shape in (("mean", (5,)), ("sd", (5,)), ("freq", (D, 5)), ("phase", (D,))):
        try:
            array = np.asarray(doc.get(name), dtype=np.float64)
        except (TypeError, ValueError, OverflowError) as exc:
            raise SmoothRefusal(f"invalid C2 manifest {name}") from exc
        if array.shape != shape or not np.isfinite(array).all():
            raise SmoothRefusal(f"invalid C2 manifest {name} shape or values")
        arrays[name] = array.tobytes()
        if hashlib.sha256(arrays[name]).hexdigest() != doc.get(f"{name}_sha256"):
            raise SmoothRefusal(f"C2 manifest {name} digest does not match")
        if name == "sd" and (array <= 0).any():
            raise SmoothRefusal("C2 manifest sd must be positive")
    freq, phase = _draw(D, doc["seed"])
    if arrays["freq"] != _float64_bytes(freq) or arrays["phase"] != _float64_bytes(phase):
        raise SmoothRefusal("C2 manifest frequencies or phases differ from the seeded draw")
    return doc


def template_rows(exp):
    return np.asarray(exp["tmpl"][exp["tmpl_w"] > 0], dtype=np.float64), N_ROWS


def install(candidate, config_path, config_sha256, template_feat, n_rows):
    if candidate not in CANDIDATES:
        raise SmoothRefusal("unknown smooth candidate")
    doc = load_manifest(config_path, config_sha256)
    _check_n_rows(n_rows)
    mean, sd = _template_stats(template_feat)
    if mean.tobytes() != _float64_bytes(doc["mean"]) or sd.tobytes() != _float64_bytes(doc["sd"]):
        raise SmoothRefusal("template statistics differ from the C2 manifest")

    module_sha256 = _sha256_path(_2D / _MODULE)
    candidate_sha256 = _sha256_path(_PATH)
    import s5e_candidate
    import s5n_pseudo

    s5e_candidate.install("B0")
    previous_digests = s5n_pseudo.code_digests
    params = {name: doc[name] for name in ("D", "c", "seed", "tol", "max_iter", "threads")}
    params["lam"] = lam = doc["c"] * n_rows
    freq = np.asarray(doc["freq"], dtype=np.float64)
    phase = np.asarray(doc["phase"], dtype=np.float64)

    def refine(feat, signed_w, estimator_seed, threads, refine_fn=None):
        if refine_fn is not None or threads != params["threads"]:
            raise SmoothRefusal("C2 requires the manifest thread count and its own refinement")
        keep = signed_w != 0
        s = np.asarray(signed_w[keep], dtype=np.float64)
        info = {}
        start = time.perf_counter()
        try:
            w, g, frac = refine_stay_positive_srff(
                np.asarray(feat[keep], dtype=np.float64), s, mean=mean, sd=sd, freq=freq, phase=phase,
                lam=lam, threads=threads, tol=float(params["tol"]), max_iter=params["max_iter"], overlap_info=info,
            )
        except SRFFRefusal as exc:
            raise SmoothRefusal(str(exc)) from exc
        seconds = time.perf_counter() - start
        w_ref = np.zeros(len(signed_w), dtype=np.float64)
        w_ref[keep] = w
        ev = s5n_pseudo.refinement_evidence(s, w, g, frac, params, seconds)
        ev["identity"] = dict(
            candidate=candidate, module=_MODULE, module_sha256=module_sha256, config_sha256=config_sha256,
            seed=params["seed"], threads=threads, D=params["D"], lam=lam, n_rows_pinned=N_ROWS,
            n_rows_fit=len(s), n_dropped=len(signed_w) - len(s), frac_clipped=float(frac), seconds=seconds,
            overlap_path=info["overlap_path"], overlap_k=info["k"], overlap_seed=info["seed"],
            overlap_n_rows=info["n_rows"],
        )
        return w_ref, ev

    def code_digests():
        return {**previous_digests(), _PATH.name: candidate_sha256, _MODULE: module_sha256,
                "candidate": candidate, "config_sha256": config_sha256}

    s5n_pseudo.refine = refine
    s5n_pseudo.code_digests = code_digests


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if (len(argv) < 5 or argv[0] != "--candidate" or argv[1] not in CANDIDATES
            or argv[2] != "--config" or argv[4] != "--"):
        print("usage: smooth_candidate.py --candidate C2 --config PATH:SHA256 -- <s5n_pseudo args>",
              file=sys.stderr)
        return 2
    rest = argv[5:]
    for token in rest:
        option = token.split("=", 1)[0]
        if len(option) >= 3 and "--data".startswith(option):
            raise SmoothRefusal("M1 does not accept observed-data arguments")
    config_path, _, config_sha256 = argv[3].rpartition(":")
    if not config_path or not config_sha256:
        print("usage: --config PATH:SHA256", file=sys.stderr)
        return 2

    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--npz", type=Path, required=True)
    parser.add_argument("--bkg", type=Path, required=True)
    parser.add_argument("--expect-npz-sha256", required=True)
    parser.add_argument("--expect-bkg-sha256", required=True)
    try:
        args, _ = parser.parse_known_args(rest)
    except SystemExit as exc:
        raise SmoothRefusal("C2 requires input paths and their expected digests") from exc
    if _sha256_path(args.npz) != args.expect_npz_sha256 or _sha256_path(args.bkg) != args.expect_bkg_sha256:
        raise SmoothRefusal("C2 input digest does not match")

    import s5n_pseudo

    try:
        inputs = s5n_pseudo.s5c_unfold.load_inputs(args.npz)
        with np.load(args.bkg, allow_pickle=True) as archive:
            bkg = {name: archive[name] for name in ("bkg_reco", "bkg_w", "bkg_nd")}
        mask = s5n_pseudo.fid_mask(bkg["bkg_reco"], inputs["edges"])
        template_feat, n_rows = template_rows({"tmpl": bkg["bkg_reco"][mask],
                                               "tmpl_w": np.asarray(bkg["bkg_w"][mask], dtype=float)})
    except (OSError, ValueError, TypeError, KeyError, IndexError, EOFError, BadZipFile, UnpicklingError) as exc:
        raise SmoothRefusal("cannot load C2 inputs and background template") from exc
    del inputs
    install(argv[1], config_path, config_sha256, template_feat, n_rows)
    return s5n_pseudo.main(rest)


if __name__ == "__main__":
    sys.exit(main())
