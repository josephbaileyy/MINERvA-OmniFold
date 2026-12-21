#!/usr/bin/env python3
"""Run one step-(iv) product for a smooth candidate in the T0 cell.

Set FS4_TASK_ID to the queue's task ID. Without it, the ID is the SHA-256
of the JSON-encoded argument vector.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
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
USAGE = "fs4_sm_entry.py --candidate {C2,C3P,C4} --config PATH:SHA256 [--signal-only] -- <entry> <args>"


class ProductRefusal(RuntimeError):
    """The smooth row cannot produce a product."""


def parse(argv):
    if len(argv) < 4 or argv[0] != "--candidate" or argv[1] not in CANDIDATES or argv[2] != "--config":
        raise t0.Refusal(f"usage: {USAGE}")
    path, _, sha = argv[3].rpartition(":")
    if not path or not re.fullmatch(r"[0-9a-fA-F]{64}", sha):
        raise t0.Refusal("--config requires PATH:SHA256")

    tail = argv[4:]
    offset = 2 if tail[:1] == ["--signal-only"] else 1
    install = "R"
    if tail[offset:offset + 1] == [t0.S5E] and len(tail) > offset + 2:
        label = tail[offset + 2]
        if label in t0.INSTALLS:
            install = label
    _, signal_only, entry, rest = t0.parse(["--install", install, *tail])
    return argv[1], Path(path), sha.lower(), signal_only, entry, rest


def nominal_template(args, staged, pseudo, smooth):
    # S5E installs before its runner parses, so get the nominal pins up front.
    parser = argparse.ArgumentParser(prog="fs4_sm_entry.py", add_help=False)
    for key in ("npz", "bkg"):
        parser.add_argument(f"--{key}", type=Path, required=True)
        parser.add_argument(f"--expect-{key}-sha256", required=True)
    ns, _ = parser.parse_known_args(args)
    for key in ("npz", "bkg"):
        path = getattr(ns, key)
        if str(path) != staged[key]:
            raise t0.Refusal(f"--{key} must be the staged input {staged[key]}")
        if t0.sha256_path(path) != getattr(ns, f"expect_{key}_sha256"):
            raise ProductRefusal(f"--{key} sha256 differs from the expected digest")

    edges = pseudo.s5c_unfold.load_inputs(ns.npz)["edges"]
    with pseudo.np.load(ns.bkg, allow_pickle=True) as dump:
        reco = dump["bkg_reco"]
        mask = pseudo.fid_mask(reco, edges)
        template_feat, n_rows = smooth.template_rows({"tmpl": reco[mask], "tmpl_w": dump["bkg_w"][mask].astype(float)})
    return ns, template_feat, n_rows


def check_identity(identity, candidate, config_sha256):
    if not isinstance(identity, dict):
        raise ProductRefusal("missing refinement identity")
    if identity.get("candidate") != candidate or identity.get("config_sha256") != config_sha256:
        raise ProductRefusal("refinement identity candidate or config_sha256 differs from the pins")
    if identity.get("overlap_path") not in ("subsample", "full"):
        raise ProductRefusal("refinement identity overlap_path must be subsample or full")
    for key in ("k", "seed", "n_rows"):
        if type(identity.get(key)) is not int:
            raise ProductRefusal(f"refinement identity {key} must be an int")


def run(argv: list[str], repo: Path) -> int:
    candidate, config_path, config_sha256, signal_only, entry, rest = parse(argv)
    if candidate != "C2":
        print(f"refusing: {candidate} not wired", file=sys.stderr)
        return 4

    staged = t0.roots(repo)
    st = {"opened": set(), "forbidden": []}
    sys.addaudithook(t0.audit_hook(staged, st))
    try:
        import smooth_candidate
        import s5n_pseudo

        try:
            prefix = 4 if entry == t0.PROBE else 3
            pins, template_feat, n_rows = nominal_template(rest[prefix:], staged, s5n_pseudo, smooth_candidate)
            return run_entry(entry, rest, signal_only, candidate, config_path, config_sha256,
                             pins, template_feat, n_rows, staged, st, argv)
        except (ProductRefusal, smooth_candidate.SmoothRefusal) as exc:
            print(f"refusing: {exc}", file=sys.stderr)
            return 4
    finally:
        st["live"] = False


def run_entry(entry, rest, signal_only, candidate, config_path, config_sha256,
              pins, template_feat, n_rows, staged, st, argv):
    import s5e_candidate
    import s5n_pseudo
    import s5p_truths
    import smooth_candidate

    closure = entry == t0.PROBE and rest[2] == "closure"
    expected_arg = "R" if entry == t0.PROBE else rest[1]
    task_id = os.environ.get("FS4_TASK_ID") or hashlib.sha256(json.dumps(argv).encode()).hexdigest()
    code_sha256 = {
        "fs4_sm_entry.py": t0.sha256_path(Path(__file__).resolve()),
        "fs4_t0_entry.py": t0.sha256_path(Path(t0.__file__).resolve()),
        "relocation.json": t0.RELOCATION_SHA256,
        "ratio-relocation.json": t0.RATIO_RELOCATION_SHA256,
    }
    install_calls = inner_calls = builds = parsed = writes = 0
    installing = installed = original_installed = False
    fits = []
    identities = []

    orig_install = s5e_candidate.install

    def install(arg):
        nonlocal install_calls, inner_calls, installing, installed, original_installed
        if installing:
            inner_calls += 1
            if arg != "B0" or inner_calls != 1:
                raise ProductRefusal("smooth install must call the original install('B0') exactly once")
            result = orig_install(arg)
            original_installed = True
            return result

        install_calls += 1
        if arg != expected_arg or install_calls != 1:
            raise ProductRefusal(f"entry must call install({expected_arg!r}) exactly once")
        installing = True
        try:
            result = smooth_candidate.install(candidate, config_path, config_sha256, template_feat, n_rows)
        finally:
            installing = False
        if inner_calls != 1 or not original_installed:
            raise ProductRefusal("smooth install must call the original install('B0') exactly once")

        smooth_refine = s5n_pseudo.refine

        def refine(*args, **kwargs):
            if signal_only:
                raise ProductRefusal("the signal-only closure must not run refinement")
            weights, evidence = smooth_refine(*args, **kwargs)
            identity = evidence.get("identity") if isinstance(evidence, dict) else None
            identity = dict(identity) if isinstance(identity, dict) else None
            identities.append(identity)
            fits.append({"identity": identity})
            return weights, evidence

        s5n_pseudo.refine = refine
        installed = True
        return result

    orig_recorded = s5n_pseudo.recorded_classifier

    @contextlib.contextmanager
    def recorded_classifier(u2d, record):
        start = len(record)
        with orig_recorded(u2d, record):
            yield
        fits.extend(t0.jsonable(params) for params in record[start:])

    orig_build = s5n_pseudo.build_pseudo

    def build_pseudo(*args, **kwargs):
        nonlocal builds
        if signal_only:
            import s5p_nullexp

            if s5n_pseudo.np.random.default_rng is not s5p_nullexp.ExpectationRNG:
                raise ProductRefusal("the signal-only closure is the expectation branch only")
            if "no_background" in kwargs or len(args) > 7:
                raise ProductRefusal("build_pseudo was called with its own no_background")
            builds += 1
            return orig_build(*args, **kwargs, no_background=True)
        return orig_build(*args, **kwargs)

    orig_write = s5n_pseudo.write_product

    def write_product(out, arrays, meta):
        nonlocal writes
        if not installed or install_calls != 1:
            raise ProductRefusal("the entry did not install the smooth candidate exactly once")
        if not parsed:
            raise ProductRefusal("the runner's arguments were never checked")
        if st["forbidden"]:
            raise ProductRefusal("an original path was touched")
        if writes or "fs4" in meta:
            raise ProductRefusal("a smooth row writes one product with a new fs4 block")
        if signal_only:
            problems = t0.signal_only_problems(builds, meta)
            if problems:
                raise ProductRefusal("the signal-only closure must build once without background or refinement: "
                                     + "; ".join(problems))

        digests = meta.get("code_sha256")
        if not isinstance(digests, dict) or digests.get("candidate") != candidate:
            raise ProductRefusal("code_sha256.candidate differs from the smooth candidate")
        ref = meta.get("refinement", {})
        if not isinstance(ref, dict):
            raise ProductRefusal("invalid refinement evidence")
        for identity in identities:
            check_identity(identity, candidate, config_sha256)
        if identities or ref.get("ran") or "identity" in ref:
            check_identity(ref.get("identity"), candidate, config_sha256)

        block = {"schema": SCHEMA, "install": candidate, "install_calls": install_calls,
                 "refine_fits": list(fits), "signal_only": signal_only, "opened": sorted(st["opened"]),
                 "opened_roots": t0.opened_roots(staged), "entry": t0.entry_kind(entry, rest),
                 "code_sha256": code_sha256, "cell": f"T0,{candidate}", "task_id": task_id,
                 "config_sha256": config_sha256, "candidate": candidate, "n_rows": n_rows}
        writes += 1
        return orig_write(out, arrays, {**meta, "fs4": block})

    orig_load_rho = s5p_truths.load_fine_rho

    def load_fine_rho(ratio):
        rho = ratio.get("rho_npz") or {}
        if rho.get("path") not in staged["ratios"]:
            raise ProductRefusal("the fine ratio has no staged copy")
        path, sha = staged["ratios"][rho["path"]]
        if rho.get("sha256") != sha:
            raise ProductRefusal("the staged fine ratio does not match the hypothesis sha256")
        return orig_load_rho({**ratio, "rho_npz": {"path": path, "sha256": sha}})

    orig_parse = argparse.ArgumentParser.parse_args

    def parse_args(self, args=None, namespace=None):
        nonlocal parsed
        ns = orig_parse(self, args, namespace)
        if hasattr(ns, "npz"):
            why = t0.check_namespace(ns, staged, closure)
            if not why and getattr(ns, "construction", None) == "data":
                why = "a smooth row is a pseudo-experiment: no --construction data"
            if why:
                print(f"refusing: {why}", file=sys.stderr)
                raise SystemExit(2)
            for key in ("expect_npz_sha256", "expect_bkg_sha256"):
                if getattr(ns, key, None) != getattr(pins, key):
                    raise ProductRefusal("the runner's input digests differ from the nominal template pins")
            parsed += 1
        return ns

    rebound = (
        (s5e_candidate, "install", install),
        (s5n_pseudo, "recorded_classifier", recorded_classifier),
        (s5n_pseudo, "build_pseudo", build_pseudo),
        (s5n_pseudo, "write_product", write_product),
        (s5p_truths, "load_fine_rho", load_fine_rho),
        (argparse.ArgumentParser, "parse_args", parse_args),
    )
    saved = [(obj, name, getattr(obj, name)) for obj, name, _ in rebound]
    # The baseline and smooth installers also rebind runner functions.
    saved.extend((s5n_pseudo, name, getattr(s5n_pseudo, name))
                 for name in ("refine", "refine_params", "code_digests", "truth_weight"))
    try:
        for obj, name, replacement in rebound:
            setattr(obj, name, replacement)
        if entry == t0.PROBE:
            import estimator_stability_probe

            rc = estimator_stability_probe.main(rest)
        else:
            rc = s5e_candidate.main(rest)
    finally:
        for obj, name, original in reversed(saved):
            setattr(obj, name, original)
    if rc == 0 and writes != 1:
        print(f"fs4: a smooth row writes one product; this one wrote {writes}", file=sys.stderr)
        return 5
    return rc


def main(argv=None) -> int:
    try:
        return run(list(sys.argv[1:] if argv is None else argv), _ND.parent)
    except t0.Refusal as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
