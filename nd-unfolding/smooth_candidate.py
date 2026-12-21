#!/usr/bin/env python3
"""Run the pinned C2 stay-positive refinement from SMOOTH-CONSTANTS-1221."""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve()
_SRFF = _HERE.parent.parent / "2d-unfolding" / "srff_refine.py"
if str(_SRFF.parent) not in sys.path:
    sys.path.insert(0, str(_SRFF.parent))
from srff_refine import SRFFRefusal, draw_frequencies, refine_stay_positive_srff

CANDIDATES = ("C2",)
N_ROWS = 3289238
N_ROWS_SOURCE = (
    "fs4-manifest-full.json\n"
    "7ae20ea015d23ca11eb08ba1b8f642c6caa17549059f5204d032b361513bdb26"
)
_SCHEMA = "smooth-config-c2/1"
_MODULE = "srff_refine.py"


class SmoothRefusal(ValueError):
    """The inputs do not permit a pinned C2 run."""


def _file_sha256(path):
    try:
        with open(path, "rb") as source:
            return hashlib.file_digest(source, "sha256").hexdigest()
    except (OSError, TypeError, ValueError) as exc:
        raise SmoothRefusal("could not hash file") from exc


def _array_sha256(array):
    return hashlib.sha256(array.tobytes()).hexdigest()


def _template_stats(template_feat):
    try:
        feat = np.asarray(template_feat, dtype=np.float64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise SmoothRefusal("invalid template features") from exc
    if feat.ndim != 2 or feat.shape[1] != 5 or feat.shape[0] == 0:
        raise SmoothRefusal("template must contain rows with five features")
    with np.errstate(over="ignore", invalid="ignore", under="ignore"):
        mean = feat.mean(axis=0)
        sd = feat.std(axis=0, ddof=0)
    if not (np.isfinite(mean).all() and np.isfinite(sd).all() and (sd > 0).all()):
        raise SmoothRefusal("template statistics must be finite with positive standard deviations")
    return mean, sd


def build_c2_manifest(template_feat, n_rows, D, c, seed, tol, max_iter, threads):
    """Build the JSON manifest from the full positive-weight background template."""
    if n_rows != N_ROWS:
        raise SmoothRefusal("row pin differs from the required value")
    mean, sd = _template_stats(template_feat)
    try:
        freq, phase = draw_frequencies(5, D, seed)
    except (TypeError, ValueError, OverflowError) as exc:
        raise SmoothRefusal("could not draw frequencies and phases") from exc
    scalars = dict(D=D, c=c, seed=seed, tol=tol, max_iter=max_iter, threads=threads)
    doc = dict(schema=_SCHEMA, module=_MODULE, n_rows_source=N_ROWS_SOURCE, n_rows=N_ROWS)
    doc.update({key: value.item() if isinstance(value, np.generic) else value
                for key, value in scalars.items()})
    for name, array in (("mean", mean), ("sd", sd), ("freq", freq), ("phase", phase)):
        doc[name] = array.tolist()
        doc[f"{name}_sha256"] = _array_sha256(array)
    return doc


def write_manifest(doc, path):
    """Write the pinned manifest serialization."""
    Path(path).write_bytes((json.dumps(doc, sort_keys=True, indent=1) + "\n").encode("utf-8"))


def load_manifest(path, sha256):
    """Verify the manifest bytes and contents, then return the JSON document."""
    try:
        raw = Path(path).read_bytes()
    except (OSError, TypeError, ValueError) as exc:
        raise SmoothRefusal("could not read manifest") from exc
    if hashlib.sha256(raw).hexdigest() != sha256:
        raise SmoothRefusal("manifest digest mismatch")
    try:
        doc = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise SmoothRefusal("invalid manifest JSON") from exc
    if not isinstance(doc, dict) or (
        doc.get("schema"), doc.get("module"), doc.get("n_rows_source"), doc.get("n_rows")
    ) != (_SCHEMA, _MODULE, N_ROWS_SOURCE, N_ROWS):
        raise SmoothRefusal("manifest does not identify the pinned C2 configuration")

    D, c, tol = doc.get("D"), doc.get("c"), doc.get("tol")
    if type(D) is not int or D not in (64, 128, 256) or c not in (1e-4, 1e-3, 1e-2):
        raise SmoothRefusal("manifest D or c is outside the allowed set")
    for name in ("seed", "max_iter", "threads"):
        value = doc.get(name)
        if type(value) is not int or value <= 0:
            raise SmoothRefusal(f"manifest {name} must be a positive integer")
    if type(tol) not in (int, float) or not 0 < tol <= sys.float_info.max:
        raise SmoothRefusal("manifest tol must be positive and finite")

    arrays = {}
    for name, shape in (("mean", (5,)), ("sd", (5,)), ("freq", (D, 5)), ("phase", (D,))):
        try:
            array = np.asarray(doc.get(name), dtype=np.float64)
        except (TypeError, ValueError, OverflowError) as exc:
            raise SmoothRefusal(f"invalid manifest {name}") from exc
        if array.shape != shape or not np.isfinite(array).all():
            raise SmoothRefusal(f"manifest {name} has invalid shape or values")
        if _array_sha256(array) != doc.get(f"{name}_sha256"):
            raise SmoothRefusal(f"manifest {name} digest mismatch")
        arrays[name] = array
    if np.any(arrays["sd"] <= 0):
        raise SmoothRefusal("manifest sd must be positive")
    freq, phase = draw_frequencies(5, D, doc["seed"])
    if arrays["freq"].tobytes() != freq.tobytes() or arrays["phase"].tobytes() != phase.tobytes():
        raise SmoothRefusal("manifest frequencies or phases differ from the seeded draw")
    return doc


def template_rows(exp):
    """Select positive-weight template features and return the pinned row count."""
    return np.asarray(exp["tmpl"][exp["tmpl_w"] > 0], dtype=np.float64), N_ROWS


def install(candidate, config_path, config_sha256, template_feat, n_rows):
    """Install C2 over B0 after its pinned configuration has been verified."""
    if candidate not in CANDIDATES:
        raise SmoothRefusal("unknown smooth candidate")
    doc = load_manifest(config_path, config_sha256)
    if n_rows != N_ROWS:
        raise SmoothRefusal("row pin differs from the required value")
    mean, sd = _template_stats(template_feat)
    for name, array in (("mean", mean), ("sd", sd)):
        if array.tobytes() != np.asarray(doc[name], dtype=np.float64).tobytes():
            raise SmoothRefusal("template statistics differ from the manifest")

    freq = np.asarray(doc["freq"], dtype=np.float64)
    phase = np.asarray(doc["phase"], dtype=np.float64)
    params = {name: doc[name] for name in ("D", "c", "seed", "tol", "max_iter", "threads")}
    lam = params["c"] * n_rows
    params["lam"] = lam
    module_sha256 = _file_sha256(_SRFF)
    smooth_sha256 = _file_sha256(_HERE)

    import s5e_candidate
    import s5n_pseudo

    s5e_candidate.install("B0")
    base_digests = s5n_pseudo.code_digests

    def refine(feat, signed_w, estimator_seed, threads, refine_fn=None):
        if refine_fn is not None or threads != params["threads"]:
            raise SmoothRefusal("C2 requires the pinned threads and refinement function")
        keep = signed_w != 0
        s = np.asarray(signed_w[keep], dtype=np.float64)
        start = time.time()
        try:
            w, g, frac = refine_stay_positive_srff(
                np.asarray(feat[keep], dtype=np.float64), s,
                mean=mean, sd=sd, freq=freq, phase=phase, lam=lam,
                threads=threads, tol=float(params["tol"]), max_iter=params["max_iter"],
            )
        except SRFFRefusal as exc:
            raise SmoothRefusal(str(exc)) from exc
        seconds = time.time() - start
        w_ref = np.zeros(len(signed_w), dtype=np.float64)
        w_ref[keep] = w
        ev = s5n_pseudo.refinement_evidence(s, w, g, frac, params, seconds)
        ev["identity"] = dict(
            candidate=candidate, module=_MODULE, module_sha256=module_sha256,
            config_sha256=config_sha256, seed=params["seed"], threads=threads,
            D=params["D"], lam=lam, n_rows_pinned=N_ROWS, n_rows_fit=len(s),
            n_dropped=len(signed_w) - len(s), frac_clipped=float(frac), seconds=seconds,
        )
        return w_ref, ev

    def code_digests():
        return {**base_digests(), "smooth_candidate.py": smooth_sha256, _MODULE: module_sha256,
                "candidate": candidate, "config_sha256": config_sha256}

    s5n_pseudo.refine = refine
    s5n_pseudo.code_digests = code_digests


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    config_path, sep, config_sha256 = argv[3].rpartition(":") if len(argv) >= 4 else ("", "", "")
    if (len(argv) < 5 or argv[0] != "--candidate" or argv[1] not in CANDIDATES
            or argv[2] != "--config" or argv[4] != "--"
            or not (config_path and sep and config_sha256)):
        print("usage: smooth_candidate.py --candidate C2 --config PATH:SHA256 -- <s5n_pseudo args>",
              file=sys.stderr)
        return 2

    rest = argv[5:]
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False, exit_on_error=False)
    parser.add_argument("--npz", type=Path)
    parser.add_argument("--bkg", type=Path)
    parser.add_argument("--expect-npz-sha256")
    parser.add_argument("--expect-bkg-sha256")
    try:
        args, _ = parser.parse_known_args(rest)
    except argparse.ArgumentError as exc:
        raise SmoothRefusal("invalid input paths or digests") from exc
    if (args.npz is None or not args.expect_npz_sha256
            or _file_sha256(args.npz) != args.expect_npz_sha256):
        raise SmoothRefusal("input npz digest mismatch")
    if (args.bkg is None or not args.expect_bkg_sha256
            or _file_sha256(args.bkg) != args.expect_bkg_sha256):
        raise SmoothRefusal("background digest mismatch")

    import s5n_pseudo

    inputs = s5n_pseudo.s5c_unfold.load_inputs(args.npz)
    try:
        with np.load(args.bkg, allow_pickle=True) as archive:
            bkg = {name: archive[name] for name in ("bkg_reco", "bkg_w", "bkg_nd")}
    except (KeyError, OSError, TypeError, ValueError) as exc:
        raise SmoothRefusal("could not load the required background arrays") from exc
    m = s5n_pseudo.fid_mask(bkg["bkg_reco"], inputs["edges"])
    template_feat, n_rows = template_rows({"tmpl": bkg["bkg_reco"][m],
                                          "tmpl_w": np.asarray(bkg["bkg_w"][m], dtype=np.float64)})
    del inputs, bkg, m
    install(argv[1], config_path, config_sha256, template_feat, n_rows)
    del template_feat
    return s5n_pseudo.main(rest)


if __name__ == "__main__":
    sys.exit(main())
