#!/usr/bin/env python3
"""Install C2, C3P and CPU S-MLP C4 under FSD and its amendments and rulings.

Under SMOOTH-DATA-GUARD-1221, main is M1's only observed-data entry.
It refuses observed-data flags before any file access and uses only the
analysis edges and the background template to check the pinned constants.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pickle
import sys
import time
from pathlib import Path
from zipfile import BadZipFile

import numpy as np

_ND = Path(__file__).resolve().parent
_2D = _ND.parent / "2d-unfolding"
for _path in (_2D, _ND):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import spl_refine
from srff_refine import SRFFRefusal, draw_frequencies, refine_stay_positive_srff

CANDIDATES = ("C2", "C3P", "C4")
N_ROWS = 3289238
N_ROWS_SOURCE = "fs4-manifest-full.json sha256 7ae20ea015d23ca11eb08ba1b8f642c6caa17549059f5204d032b361513bdb26"
_USAGE = f"usage: smooth_candidate.py --candidate {{{','.join(CANDIDATES)}}} --config PATH:SHA256 -- <s5n_pseudo args>"


class SmoothRefusal(ValueError):
    """The run does not satisfy the candidate's pinned configuration."""


def _sha256_path(path):
    try:
        with Path(path).open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()
    except (OSError, TypeError, ValueError) as exc:
        raise SmoothRefusal("unable to hash file") from exc


def _array_sha256(array):
    return hashlib.sha256(array.tobytes()).hexdigest()


def _check_n_rows(n_rows):
    if type(n_rows) is not int or n_rows != N_ROWS:
        raise SmoothRefusal("n_rows differs from the pinned row count")


def _template_matrix(template_feat):
    try:
        feat = np.asarray(template_feat, dtype=np.float64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise SmoothRefusal("invalid template features") from exc
    if feat.ndim != 2 or feat.shape[1] != 5 or not feat.size or not np.isfinite(feat).all():
        raise SmoothRefusal("template features must be a nonempty, finite matrix with five columns")
    return feat


def _draw(D, seed):
    try:
        return draw_frequencies(5, D, seed)
    except (TypeError, ValueError, OverflowError, RuntimeError) as exc:
        raise SmoothRefusal("unable to draw frequencies and phases") from exc


def _check_fit_fields(doc, integer_fields, c_values):
    if doc.get("c") not in c_values:
        raise SmoothRefusal("invalid manifest c")
    for name in (*integer_fields, "max_iter", "threads"):
        value = doc.get(name)
        if type(value) is not int or value <= 0:
            raise SmoothRefusal(f"invalid manifest {name}")
    tol = doc.get("tol")
    if type(tol) not in (int, float) or not 0 < tol <= sys.float_info.max:
        raise SmoothRefusal("invalid manifest tol")


def _load_arrays(doc, shapes):
    arrays = {}
    for name, shape in shapes:
        try:
            array = np.asarray(doc.get(name), dtype=np.float64)
        except (TypeError, ValueError, OverflowError) as exc:
            raise SmoothRefusal(f"invalid manifest {name} array") from exc
        if array.shape != shape or not np.isfinite(array).all():
            raise SmoothRefusal(f"invalid manifest {name} shape or values")
        if _array_sha256(array) != doc.get(f"{name}_sha256"):
            raise SmoothRefusal(f"invalid manifest {name} SHA-256")
        arrays[name] = array
    return arrays


class _C2:
    schema = "smooth-config-c2/1"
    module = "srff_refine.py"
    template_mismatch = "template statistics differ from the pinned manifest"
    extra_arrays = ("freq", "phase")
    params = ("D", "c", "seed", "tol", "max_iter", "threads")
    identity = ("seed", "threads", "D")
    refusal = SRFFRefusal

    @staticmethod
    def template_arrays(template_feat):
        feat = _template_matrix(template_feat)
        with np.errstate(over="ignore", invalid="ignore"):
            mean = feat.mean(axis=0)
            sd = feat.std(axis=0, ddof=0)
        if not np.isfinite(mean).all() or not np.isfinite(sd).all() or np.any(sd <= 0):
            raise SmoothRefusal("template statistics must be finite with strictly positive sd")
        return dict(mean=mean, sd=sd)

    @staticmethod
    def check_fields(doc):
        D = doc.get("D")
        if type(D) is not int or D not in (64, 128, 256):
            raise SmoothRefusal("invalid manifest D")
        _check_fit_fields(doc, ("seed",), (1e-4, 1e-3, 1e-2))
        arrays = _load_arrays(doc, (("mean", (5,)), ("sd", (5,)), ("freq", (D, 5)), ("phase", (D,))))
        if np.any(arrays["sd"] <= 0):
            raise SmoothRefusal("invalid manifest sd: every entry must be positive")
        freq, phase = _draw(D, doc["seed"])
        if freq.tobytes() != arrays["freq"].tobytes() or phase.tobytes() != arrays["phase"].tobytes():
            raise SmoothRefusal("manifest frequencies or phases differ from the seeded draw")

    @staticmethod
    def fit(feat, s, **options):
        return refine_stay_positive_srff(feat, s, **options)


class _C3P:
    schema = "smooth-config-c3p/1"
    module = "spl_refine.py"
    template_mismatch = "template knots differ from the pinned manifest"
    extra_arrays = ()
    params = ("c", "tol", "max_iter", "threads")
    identity = ("threads",)
    refusal = spl_refine.SPLRefusal

    @staticmethod
    def template_arrays(template_feat):
        feat = _template_matrix(template_feat)
        try:
            return dict(axis_knots=spl_refine.template_knots(feat, 8),
                        pair_knots=spl_refine.template_knots(feat, 4))
        except spl_refine.SPLRefusal as exc:
            raise SmoothRefusal(str(exc)) from exc

    @staticmethod
    def check_fields(doc):
        _check_fit_fields(doc, (), (1e-6, 1e-5, 1e-4, 1e-3, 1e-2))
        arrays = _load_arrays(doc, (("axis_knots", (8, 5)), ("pair_knots", (4, 5))))
        for name, array in arrays.items():
            if np.any(array[1:] <= array[:-1]):
                raise SmoothRefusal(f"invalid manifest {name}: knots must be strictly increasing")

    @staticmethod
    def fit(feat, s, **options):
        return spl_refine.refine_stay_positive_spl(feat, s, **options)


class _C4:
    schema = "smooth-config-c4/1"
    module = "mlp_refine.py"
    template_mismatch = _C2.template_mismatch
    template_arrays = staticmethod(_C2.template_arrays)
    architecture = {"n_hidden": (2, 3), "width": (32, 64, 128)}
    fixed = {
        "lr": 1e-3,
        "betas": [0.9, 0.999],
        "eps": 1e-8,
        "weight_decay": 1e-2,
        "epochs": 20,
        "batch_size": 4096,
        "seed": 2042,
        "device": "cpu",
        "threads": 32,
    }

    @classmethod
    def check_architecture(cls, doc):
        for name, allowed in cls.architecture.items():
            value = doc.get(name)
            if type(value) is not int or value not in allowed:
                raise SmoothRefusal(f"invalid manifest {name}")

    @classmethod
    def check_fields(cls, doc):
        cls.check_architecture(doc)
        betas = doc.get("betas")
        if type(betas) is not list or any(type(beta) is not float for beta in betas):
            raise SmoothRefusal("invalid manifest betas")
        for name, expected in cls.fixed.items():
            value = doc.get(name)
            if type(value) is not type(expected) or value != expected:
                raise SmoothRefusal(f"invalid manifest {name}")
        arrays = _load_arrays(doc, (("mean", (5,)), ("sd", (5,))))
        if np.any(arrays["sd"] <= 0):
            raise SmoothRefusal("invalid manifest sd: every entry must be positive")


_SPECS = {"C2": _C2, "C3P": _C3P, "C4": _C4}


def _manifest(spec, arrays, **scalars):
    doc = dict(schema=spec.schema, module=spec.module, **scalars)
    for name, array in arrays.items():
        doc[name] = array.tolist()
        doc[f"{name}_sha256"] = _array_sha256(array)
    return doc


def build_c2_manifest(template_feat, n_rows, D, c, seed, tol, max_iter, threads):
    _check_n_rows(n_rows)
    arrays = _C2.template_arrays(template_feat)
    arrays["freq"], arrays["phase"] = _draw(D, seed)
    return _manifest(_C2, arrays, n_rows_source=N_ROWS_SOURCE, n_rows=n_rows, D=D, c=c, seed=seed,
                     tol=tol, max_iter=max_iter, threads=threads)


def build_c3p_manifest(template_feat, n_rows, c, tol, max_iter, threads):
    _check_n_rows(n_rows)
    return _manifest(_C3P, _C3P.template_arrays(template_feat), n_rows_source=N_ROWS_SOURCE, n_rows=n_rows, c=c,
                     tol=tol, max_iter=max_iter, threads=threads)


def build_c4_manifest(template_feat, n_hidden, width):
    architecture = dict(n_hidden=n_hidden, width=width)
    _C4.check_architecture(architecture)
    settings = dict(_C4.fixed, betas=_C4.fixed["betas"].copy())
    return _manifest(_C4, _C4.template_arrays(template_feat), **architecture, **settings)


def write_manifest(doc, path):
    Path(path).write_bytes((json.dumps(doc, sort_keys=True, indent=1) + "\n").encode("utf-8"))


def load_manifest(path, sha256):
    try:
        raw = Path(path).read_bytes()
    except (OSError, TypeError, ValueError) as exc:
        raise SmoothRefusal("unable to read manifest") from exc
    if hashlib.sha256(raw).hexdigest() != sha256:
        raise SmoothRefusal("manifest SHA-256 differs from the expected digest")
    try:
        doc = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise SmoothRefusal("invalid manifest JSON") from exc
    if not isinstance(doc, dict):
        raise SmoothRefusal("manifest must be a JSON object")
    for spec in _SPECS.values():
        if doc.get("schema") == spec.schema:
            break
    else:
        raise SmoothRefusal("invalid manifest schema")
    fields = (("module", spec.module),)
    if spec is not _C4:
        fields += (("n_rows_source", N_ROWS_SOURCE),)
    for name, expected in fields:
        if doc.get(name) != expected:
            raise SmoothRefusal(f"invalid manifest {name}")
    if spec is not _C4:
        _check_n_rows(doc.get("n_rows"))
    spec.check_fields(doc)
    return doc


def template_rows(exp):
    return np.asarray(exp["tmpl"][exp["tmpl_w"] > 0], dtype=np.float64), N_ROWS


def install(candidate, config_path, config_sha256, template_feat, n_rows):
    if candidate not in CANDIDATES:
        raise SmoothRefusal("unknown smooth candidate")
    spec = _SPECS[candidate]
    doc = load_manifest(config_path, config_sha256)
    if doc["schema"] != spec.schema:
        raise SmoothRefusal("manifest schema differs from the requested candidate")
    _check_n_rows(n_rows)
    fit_arrays = spec.template_arrays(template_feat)
    if any(array.tobytes() != np.asarray(doc[name], dtype=np.float64).tobytes()
           for name, array in fit_arrays.items()):
        raise SmoothRefusal(spec.template_mismatch)

    smooth_sha256 = _sha256_path(_ND / "smooth_candidate.py")
    module_sha256 = _sha256_path(_2D / spec.module)
    if spec is _C4:
        try:
            import mlp_refine
            import torch
        except BaseException as exc:
            raise SmoothRefusal("unable to import the C4 fit") from exc
        refusal = mlp_refine.MLPRefusal
    else:
        refusal = spec.refusal
    import s5e_candidate
    import s5n_pseudo

    s5e_candidate.install("B0")
    base_digests = s5n_pseudo.code_digests
    if spec is _C4:
        fit_settings = {name: doc[name] for name in (*spec.architecture, *spec.fixed) if name != "threads"}
        params = dict(fit_settings, threads=doc["threads"])
        identity_fields = dict(seed=doc["seed"], threads=doc["threads"])
    else:
        fit_arrays.update((name, np.asarray(doc[name], dtype=np.float64)) for name in spec.extra_arrays)
        lam = doc["c"] * N_ROWS
        params = {name: doc[name] for name in spec.params}
        params["lam"] = lam
        identity_fields = dict({name: doc[name] for name in spec.identity}, threads=doc["threads"], lam=lam)

    def refine(feat, signed_w, estimator_seed, threads, refine_fn=None):
        if refine_fn is not None:
            raise SmoothRefusal(f"{candidate} does not accept an injected refine function")
        if threads != doc["threads"]:
            raise SmoothRefusal("threads differs from the pinned manifest")
        keep = signed_w != 0
        s = signed_w[keep].astype(np.float64, copy=False)
        if float(s.sum()) == 0.0:
            raise SmoothRefusal("the signed weight sum is zero")
        try:
            if spec is _C4:
                fit_feat = np.asarray(feat[keep], dtype=np.float64)
                for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
                    if os.environ.get(name) != str(threads):
                        raise SmoothRefusal(f"{name} differs from the pinned thread count")
                torch_num_threads = torch.get_num_threads()
                if torch_num_threads != threads:
                    raise SmoothRefusal("torch.get_num_threads() differs from the pinned thread count")
                torch_num_interop_threads = torch.get_num_interop_threads()
                started = time.perf_counter()
                w, g, frac = mlp_refine.refine_stay_positive_mlp(fit_feat, s, **fit_arrays, **fit_settings)
            else:
                info = {}
                started = time.perf_counter()
                w, g, frac = spec.fit(
                    np.asarray(feat[keep], dtype=np.float64), s, **fit_arrays, lam=lam, threads=threads,
                    tol=float(doc["tol"]), max_iter=doc["max_iter"], overlap_info=info,
                )
        except refusal as exc:
            raise SmoothRefusal(str(exc)) from exc
        seconds = time.perf_counter() - started
        w_ref = np.zeros(len(signed_w), dtype=np.float64)
        w_ref[keep] = w
        evidence_params = dict(params, betas=params["betas"].copy()) if spec is _C4 else params
        ev = s5n_pseudo.refinement_evidence(s, w, g, frac, evidence_params, seconds)
        if spec is _C4:
            fit_details = dict(torch_num_threads=torch_num_threads, torch_num_interop_threads=torch_num_interop_threads)
        else:
            fit_details = dict(overlap_path=info["overlap_path"], overlap_k=info["k"],
                               overlap_seed=info["seed"], overlap_n_rows=info["n_rows"])
        ev["identity"] = dict(
            candidate=candidate, module=spec.module, module_sha256=module_sha256,
            config_sha256=config_sha256, **dict(identity_fields, threads=threads),
            n_rows_pinned=n_rows, n_rows_fit=len(s), n_dropped=len(signed_w) - len(s),
            frac_clipped=float(frac), seconds=seconds, **fit_details,
        )
        return w_ref, ev

    def code_digests():
        return {**base_digests(), "smooth_candidate.py": smooth_sha256, spec.module: module_sha256,
                "candidate": candidate, "config_sha256": config_sha256}

    s5n_pseudo.refine = refine
    s5n_pseudo.code_digests = code_digests


class _InputParser(argparse.ArgumentParser):
    def error(self, message):
        raise SmoothRefusal(f"invalid input arguments: {message}")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if (len(argv) < 5 or argv[0] != "--candidate" or argv[1] not in CANDIDATES
            or argv[2] != "--config" or argv[4] != "--"):
        print(_USAGE, file=sys.stderr)
        return 2

    rest = argv[5:]
    for token in rest:
        option = token.split("=", 1)[0]
        if len(option) >= 3 and "--data".startswith(option):
            print("refusing: observed data", file=sys.stderr)
            return 2

    config_path, _, config_sha256 = argv[3].rpartition(":")
    if not config_path or not config_sha256:
        print(_USAGE, file=sys.stderr)
        return 2
    parser = _InputParser(add_help=False)
    parser.add_argument("--npz", type=Path, required=True)
    parser.add_argument("--bkg", type=Path, required=True)
    parser.add_argument("--expect-npz-sha256", required=True)
    parser.add_argument("--expect-bkg-sha256", required=True)
    args, _ = parser.parse_known_args(rest)
    for path, expected in ((args.npz, args.expect_npz_sha256), (args.bkg, args.expect_bkg_sha256)):
        if _sha256_path(path) != expected:
            raise SmoothRefusal("input SHA-256 differs from the expected digest")

    import s5n_pseudo

    inputs = None
    try:
        inputs = s5n_pseudo.s5c_unfold.load_inputs(args.npz)
        with np.load(args.bkg, allow_pickle=True) as archive:
            bkg = {name: archive[name] for name in ("bkg_reco", "bkg_w", "bkg_nd")}
        mask = s5n_pseudo.fid_mask(bkg["bkg_reco"], inputs["edges"])
        template_feat, n_rows = template_rows({
            "tmpl": bkg["bkg_reco"][mask],
            "tmpl_w": np.asarray(bkg["bkg_w"][mask], dtype=np.float64),
        })
    except (OSError, ValueError, KeyError, TypeError, IndexError, EOFError, BadZipFile,
            pickle.UnpicklingError) as exc:
        raise SmoothRefusal("unable to load the analysis edges and background template") from exc
    finally:
        del inputs
    install(argv[1], config_path, config_sha256, template_feat, n_rows)
    return s5n_pseudo.main(rest)


if __name__ == "__main__":
    sys.exit(main())
