#!/usr/bin/env python3
"""Run one step-(iv) smooth candidate product through the T0 entries.

Observed data goes through the M5-hybrid path. The namespace guard is covered
by test (g) on each pseudo-experiment route:

* PROBE stability (g), through s5p_numerics.
* PROBE closure, including --signal-only (g), through s5p_nullexp.
* S5E B0 (g), through s5n_pseudo.
* S5E R (g), through s5n_pseudo.

The queue can supply FS4_TASK_ID. Otherwise the product's output stem is used.
"""
from __future__ import annotations

import argparse
import contextlib
import os
import re
import sys
from pathlib import Path

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))

import fs4_t0_entry as t0

SCHEMA = "fs4-sm-product/1"
CANDIDATES = ("C2", "C3P", "C4")


class ProductRefusal(RuntimeError):
    pass


def parse(argv):
    """Parse the smooth pins and delegate the entry grammar to T0."""
    split = argv.index("--") if "--" in argv else len(argv)
    sep, tail = argv[split:split + 1], argv[split + 1:]
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--candidate", choices=CANDIDATES, required=True)
    ap.add_argument("--config", required=True, metavar="PATH:SHA256")
    ap.add_argument("--signal-only", action="store_true")
    args = ap.parse_args(argv[:split])
    path, _, sha = args.config.rpartition(":")
    if not path or not re.fullmatch(r"[0-9a-fA-F]{64}", sha):
        raise t0.Refusal("--config must be PATH:SHA256")
    if args.candidate != "C2":
        raise t0.Refusal(f"{args.candidate} not wired")
    label = "R"
    if len(tail) >= 3 and tail[0] == t0.S5E and tail[2] in t0.INSTALLS:
        label = tail[2]
    flags = ["--signal-only"] if args.signal_only else []
    label, signal_only, entry, rest = t0.parse(["--install", label, *flags, *sep, *tail])
    return args.candidate, Path(path), sha.lower(), label, signal_only, entry, rest


def nominal_template(runner_args, staged, pseudo, smooth):
    """Read just the edges and the nominal background template before entry."""
    parser = argparse.ArgumentParser(add_help=False)
    for key in ("npz", "bkg"):
        parser.add_argument(f"--{key}", required=True)
        parser.add_argument(f"--expect-{key}-sha256", required=True)
    pins, _ = parser.parse_known_args(runner_args)
    for key in ("npz", "bkg"):
        if getattr(pins, key) != staged[key]:
            raise t0.Refusal(f"--{key} must be the staged input {staged[key]}")
        if t0.sha256_path(Path(staged[key])) != getattr(pins, f"expect_{key}_sha256"):
            raise ProductRefusal(f"--{key} digest differs from its expected sha256")
    edges = pseudo.s5c_unfold.load_inputs(Path(staged["npz"]))["edges"]
    with pseudo.np.load(staged["bkg"], allow_pickle=False) as bkg:
        reco = bkg["bkg_reco"]
        mask = pseudo.fid_mask(reco, edges)
        template_feat, n_rows = smooth.template_rows({"tmpl": reco[mask], "tmpl_w": bkg["bkg_w"][mask].astype(float)})
    return template_feat, n_rows, pins


def check_identity(evidence, candidate, config_sha256):
    identity = evidence.get("identity")
    if not isinstance(identity, dict):
        raise ProductRefusal("refinement is missing its identity")
    for key, pin in (("candidate", candidate), ("config_sha256", config_sha256)):
        if identity.get(key) != pin:
            raise ProductRefusal(f"refinement identity {key} differs from its pin")
    if identity.get("overlap_path") not in ("subsample", "full"):
        raise ProductRefusal("refinement identity needs overlap_path subsample or full")
    for key in ("overlap_k", "overlap_seed", "overlap_n_rows"):
        if type(identity.get(key)) is not int:
            raise ProductRefusal(f"refinement identity needs integer {key}")


def run(argv, repo):
    candidate, config_path, config_sha, expected_label, signal_only, entry, rest = parse(argv)
    staged = t0.roots(repo)
    probe = entry == t0.PROBE
    closure = probe and rest[2] == "closure"
    runner_args = rest[4:] if probe else rest[3:]
    import s5e_candidate
    import s5n_pseudo as pseudo
    import s5p_truths
    import smooth_candidate as smooth

    original_truths = pseudo.TRUTHS
    truth_contents = tuple(original_truths)
    orig_install = s5e_candidate.install
    orig_record = pseudo.recorded_classifier
    orig_build = pseudo.build_pseudo
    orig_write = pseudo.write_product
    orig_load_rho = s5p_truths.load_fine_rho
    orig_parse = argparse.ArgumentParser.parse_args
    st = {"opened": set(), "forbidden": [], "fits": []}
    parsed = installed = installing = base_called = False
    install_calls = builds = refinements = writes = 0

    def install_smooth():
        nonlocal installed, installing
        installing = True
        try:
            result = smooth.install(candidate, config_path, config_sha, template_feat, n_rows)
        finally:
            installing = False
        if not base_called:
            raise RuntimeError("fs4: smooth install did not call the saved B0 install")
        smooth_refine = pseudo.refine

        def refine(*args, **kwargs):
            nonlocal refinements
            weights, evidence = smooth_refine(*args, **kwargs)
            check_identity(evidence, candidate, config_sha)
            refinements += 1
            return weights, evidence

        pseudo.refine = refine
        installed = True
        return result

    def install(label):
        nonlocal base_called, install_calls
        if installing:
            if label != "B0" or base_called:
                raise RuntimeError("fs4: smooth install may call the saved B0 install once")
            base_called = True
            return orig_install("B0")
        if label != expected_label or install_calls:
            raise RuntimeError(f"fs4: the entry may call install({expected_label!r}) once")
        install_calls += 1
        if parsed:
            return install_smooth()
        # S5E constructs its truth choices after this call. Expose B0's extra
        # choice for parsing and perform the actual install after the guard.
        if not probe and "ratio_nd" not in original_truths:
            pseudo.TRUTHS = (*truth_contents, "ratio_nd")

    @contextlib.contextmanager
    def recorded_classifier(u2d, record):
        start = len(record)
        with orig_record(u2d, record):
            yield
        st["fits"].extend(t0.jsonable(p) for p in record[start:])

    def build_pseudo(*args, **kwargs):
        nonlocal builds
        if signal_only:
            from s5p_nullexp import ExpectationRNG

            if pseudo.np.random.default_rng is not ExpectationRNG:
                raise ProductRefusal("the signal-only closure is the expectation branch only")
            if "no_background" in kwargs or len(args) > 7:
                raise ProductRefusal("build_pseudo was called with its own no_background")
            kwargs["no_background"] = True
            builds += 1
        return orig_build(*args, **kwargs)

    def write_product(out, arrays, meta):
        nonlocal writes
        if not (parsed and installed) or install_calls != 1:
            raise ProductRefusal("the runner must parse its arguments and install the candidate once")
        if writes or "fs4" in meta or st["forbidden"]:
            raise ProductRefusal("expected one new product with no access to original paths")
        if signal_only:
            problems = t0.signal_only_problems(builds, meta)
            if refinements:
                problems.append("a refinement was called")
            if problems:
                raise ProductRefusal("signal-only closure: " + "; ".join(problems))
        digests = meta.get("code_sha256")
        if not isinstance(digests, dict) or digests.get("candidate") != candidate:
            raise ProductRefusal("code_sha256.candidate differs from the smooth candidate")
        refinement = meta.get("refinement") or {}
        if refinements or refinement.get("ran") or "identity" in refinement:
            check_identity(refinement, candidate, config_sha)
        block = {
            "schema": SCHEMA, "install": candidate, "install_calls": install_calls,
            "refine_fits": list(st["fits"]), "signal_only": signal_only, "opened": sorted(st["opened"]),
            "opened_roots": t0.opened_roots(staged), "entry": t0.entry_kind(entry, rest),
            "code_sha256": code_sha256,
            "cell": f"T0,{candidate}", "task_id": os.environ.get("FS4_TASK_ID") or Path(out).stem,
            "config_sha256": config_sha, "candidate": candidate, "n_rows": n_rows,
        }
        writes += 1
        return orig_write(out, arrays, {**meta, "fs4": block})

    def load_fine_rho(ratio):
        rho = ratio.get("rho_npz") or {}
        pinned = staged["ratios"].get(rho.get("path"))
        if pinned is None or rho.get("sha256") != pinned[1]:
            raise ProductRefusal("the fine ratio has no staged copy at its sha256")
        path, sha = pinned
        return orig_load_rho({**ratio, "rho_npz": {"path": path, "sha256": sha}})

    def parse_args(self, args=None, namespace=None):
        nonlocal parsed
        ns = orig_parse(self, args, namespace)
        if hasattr(ns, "npz"):
            why = t0.check_namespace(ns, staged, closure)
            if getattr(ns, "data", False) or getattr(ns, "construction", None) == "data":
                why = "observed data requires the M5-hybrid path"
            if why:
                print(f"refusing: {why}", file=sys.stderr)
                raise SystemExit(2)
            for key in ("expect_npz_sha256", "expect_bkg_sha256"):
                if getattr(ns, key) != getattr(pins, key):
                    raise ProductRefusal("the parsed input pins differ from the template pins")
            parsed = True
            if install_calls and not installed:
                pseudo.TRUTHS = original_truths
                install_smooth()
        return ns

    names = [
        (s5e_candidate, "install", install), (pseudo, "recorded_classifier", recorded_classifier),
        (pseudo, "build_pseudo", build_pseudo), (pseudo, "write_product", write_product),
        (s5p_truths, "load_fine_rho", load_fine_rho), (argparse.ArgumentParser, "parse_args", parse_args),
    ]
    saved = [(module, key, getattr(module, key)) for module, key, _ in names]
    saved.extend((pseudo, key, getattr(pseudo, key)) for key in (
        "refine", "refine_params", "code_digests", "truth_weight", "TRUTHS",
    ))
    sys.addaudithook(t0.audit_hook(staged, st))
    try:
        code_sha256 = {
            "fs4_sm_entry.py": t0.sha256_path(Path(__file__).resolve()),
            "fs4_t0_entry.py": t0.sha256_path(Path(t0.__file__).resolve()),
            "relocation.json": t0.RELOCATION_SHA256, "ratio-relocation.json": t0.RATIO_RELOCATION_SHA256,
        }
        template_feat, n_rows, pins = nominal_template(runner_args, staged, pseudo, smooth)
        for module, key, value in names:
            setattr(module, key, value)
        if probe:
            import estimator_stability_probe

            rc = estimator_stability_probe.main(rest)
        else:
            rc = s5e_candidate.main(rest)
    except (ProductRefusal, smooth.SmoothRefusal) as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 4
    finally:
        st["live"] = False
        st["fits"].clear()
        for module, key, value in saved:
            setattr(module, key, value)
        if isinstance(original_truths, list):
            original_truths[:] = truth_contents
    if rc == 0 and writes != 1:
        print(f"fs4: a smooth row writes one product; this one wrote {writes}", file=sys.stderr)
        return 5
    return rc


def main(argv=None):
    try:
        return run(list(sys.argv[1:] if argv is None else argv), _ND.parent)
    except t0.Refusal as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
