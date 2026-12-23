#!/usr/bin/env python3
"""Run one step-(iv) T0 smooth-candidate product through a T0 entry.

Observed-data guards cover PROBE stability, PROBE closure (including
--signal-only), S5E B0, and S5E R.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))

import fs4_t0_entry as t0

SCHEMA = "fs4-sm-product/1"
CANDIDATES = ("C2", "C3P", "C4")


class ProductRefusal(Exception):
    pass


def guard_observed_data(args: list[str]) -> None:
    for i, token in enumerate(args):
        name, equals, value = token.partition("=")
        if len(name) >= 3 and "--data".startswith(name):
            raise t0.Refusal("observed data is refused")
        if len(name) >= 6 and "--construction".startswith(name):
            if not equals and i + 1 < len(args):
                value = args[i + 1]
            if value == "data":
                raise t0.Refusal("observed data is refused")


def parse(argv: list[str]):
    if len(argv) < 4 or argv[0] != "--candidate" or argv[1] not in CANDIDATES or argv[2] != "--config":
        raise t0.Refusal("usage: fs4_sm_entry.py --candidate {C2,C3P,C4} --config PATH:SHA256 "
                         "[--signal-only] -- <entry> <args>")
    entry_index = 6 if argv[4:5] == ["--signal-only"] else 5
    label = "B0"
    if (argv[entry_index:entry_index + 2] == [t0.S5E, "--candidate"]
            and argv[entry_index + 2:entry_index + 3] == ["R"]):
        label = "R"
    _, signal_only, entry, rest = t0.parse(["--install", label, *argv[4:]])
    guard_observed_data(rest[4:] if entry == t0.PROBE else rest[3:])  # SMOOTH-DATA-GUARD-1221
    candidate = argv[1]
    path, sep, sha = argv[3].rpartition(":")
    if not sep or not path or re.fullmatch(r"[0-9a-fA-F]{64}", sha) is None:
        raise t0.Refusal("--config must be PATH:SHA256")
    return candidate, Path(path), sha, signal_only, entry, label, rest


def nominal_template(args, staged, pseudo, smooth):
    """Read only the staged inputs needed by the smooth constants."""
    parser = argparse.ArgumentParser(add_help=False)
    for key in ("npz", "bkg"):
        parser.add_argument(f"--{key}", type=Path, required=True)
        parser.add_argument(f"--expect-{key}-sha256", required=True)
    ns, _ = parser.parse_known_args(args)
    for key in ("npz", "bkg"):
        if str(getattr(ns, key)) != staged[key]:  # SMOOTH-CONSTANTS-1221
            raise t0.Refusal(f"--{key} must be the staged input {staged[key]}")
    try:
        for key in ("npz", "bkg"):
            if t0.sha256_path(getattr(ns, key)) != getattr(ns, f"expect_{key}_sha256"):
                raise ProductRefusal(f"--{key} digest differs from its expected sha256")
        edges = pseudo.s5c_unfold.load_inputs(ns.npz)["edges"]
        with pseudo.np.load(ns.bkg) as dump:
            reco = dump["bkg_reco"]
            mask = pseudo.fid_mask(reco, edges)
            template = {"tmpl": reco[mask], "tmpl_w": pseudo.np.asarray(dump["bkg_w"][mask], dtype=float)}
    except (OSError, KeyError, ValueError, EOFError, zipfile.BadZipFile) as exc:
        raise ProductRefusal(f"cannot read the staged inputs: {exc}") from exc
    return smooth.template_rows(template)


def one_product_problem(ns) -> str | None:
    pairs = getattr(ns, "pairs", None)
    if pairs is not None and (not pairs.strip() or "," in pairs):
        return "--pairs must name one pair"
    if pairs is not None:
        try:
            bootstrap, jitter = pairs.split(":")
            for part in (bootstrap, jitter):
                if part != "-":
                    int(part)
        except ValueError:
            return "--pairs must be bootstrap:jitter, each '-' or an integer"
    for key in ("pseudo_seeds", "bootstrap_seeds"):
        seeds = getattr(ns, key, None)
        if seeds is not None:
            first, sep, last = seeds.partition(":")
            try:
                single = bool(sep) and int(first) == int(last)
            except ValueError:
                single = False
            if not single:
                return f"--{key.replace('_', '-')} must name one seed"
    return None


def check_evidence(evidence, candidate: str, config_sha: str) -> None:
    identity = evidence.get("identity") if isinstance(evidence, dict) else None
    if not isinstance(identity, dict):
        raise ProductRefusal("refinement evidence must carry an identity dict")
    for key, expected in (("candidate", candidate), ("config_sha256", config_sha)):
        value = identity.get(key)
        if not isinstance(value, str) or value != expected:
            raise ProductRefusal(f"refinement identity {key} differs from its pin")
    overlap_ints = ("overlap_k", "overlap_seed", "overlap_n_rows")
    if candidate == "C4":
        for key in ("torch_num_threads", "torch_num_interop_threads"):
            if type(identity.get(key)) is not int:
                raise ProductRefusal(f"refinement identity {key} must be an int")
        for key in ("overlap_path", *overlap_ints):
            if key in identity:
                raise ProductRefusal(f"refinement identity {key} must be absent for C4")
        return
    path = identity.get("overlap_path")
    if type(path) is not str or path not in {"subsample", "full"}:
        raise ProductRefusal("refinement identity must name a valid overlap_path")
    for key in overlap_ints:
        if type(identity.get(key)) is not int:
            raise ProductRefusal(f"refinement identity {key} must be an int")


def run(argv: list[str], repo: Path) -> int:
    candidate, config_path, config_sha, signal_only, entry, label, rest = parse(argv)
    staged = t0.roots(repo)
    import s5e_candidate
    import s5n_pseudo as pseudo
    import s5p_truths
    import smooth_candidate as smooth

    closure = entry == t0.PROBE and rest[2] == "closure"
    expected_arg = "R" if entry == t0.PROBE else label
    task_id = os.environ.get("FS4_TASK_ID") or hashlib.sha256(json.dumps(argv).encode()).hexdigest()
    code_sha256 = {"fs4_t0_entry.py": t0.sha256_path(Path(t0.__file__).resolve()),
                   "fs4_sm_entry.py": t0.sha256_path(Path(__file__).resolve()),
                   "relocation.json": t0.RELOCATION_SHA256, "ratio-relocation.json": t0.RATIO_RELOCATION_SHA256}
    audit = {"opened": set(), "forbidden": []}
    install_calls = inner_calls = builds = writes = 0
    installing = installed = parsed = refine_attempted = False
    fits = []
    held = None

    orig_install = s5e_candidate.install

    def install(arg):
        nonlocal install_calls, inner_calls, installing, installed
        if installing:
            inner_calls += 1
            if arg != "B0" or inner_calls != 1:
                raise RuntimeError("fs4: the smooth install must call the original B0 install once")
            return orig_install(arg)
        install_calls += 1
        if arg != expected_arg or install_calls != 1:
            raise RuntimeError(f"fs4: the entry must call install({expected_arg!r}) once")
        installing = True
        try:
            result = smooth.install(candidate, config_path, config_sha, template_feat, n_rows)
        finally:
            installing = False
        if inner_calls != 1:
            raise RuntimeError("fs4: the smooth install must call the original B0 install once")
        smooth_refine = pseudo.refine

        def refine(*args, **kwargs):
            nonlocal refine_attempted
            refine_attempted = True
            if signal_only:
                raise ProductRefusal("the signal-only closure called refine")
            weights, evidence = smooth_refine(*args, **kwargs)
            check_evidence(evidence, candidate, config_sha)
            return weights, evidence

        pseudo.refine = refine
        installed = True
        return result

    orig_record = pseudo.recorded_classifier

    @contextlib.contextmanager
    def recorded_classifier(u2d, record):
        start = len(record)
        with orig_record(u2d, record):
            yield
        fits.extend(t0.jsonable(p) for p in record[start:])

    orig_build = pseudo.build_pseudo

    def build_pseudo(*args, **kwargs):
        nonlocal builds
        if signal_only:
            import s5p_nullexp
            if pseudo.np.random.default_rng is not s5p_nullexp.ExpectationRNG:
                raise ProductRefusal("the signal-only closure requires the expectation branch")
            if "no_background" in kwargs or len(args) > 7:
                raise ProductRefusal("build_pseudo supplied its own no_background")
            builds += 1
            return orig_build(*args, **kwargs, no_background=True)
        return orig_build(*args, **kwargs)

    orig_write = pseudo.write_product

    def write_product(out, arrays, meta):
        nonlocal writes, held
        writes += 1
        if writes > 1:
            return 0
        meta = copy.deepcopy(meta)
        arrays = copy.deepcopy(arrays)
        if not installed or install_calls != 1 or not parsed or audit["forbidden"] or "fs4" in meta:
            raise ProductRefusal("the product failed its install, namespace, audit or fs4 metadata check")
        digests = meta.get("code_sha256")
        code_candidate = digests.get("candidate") if isinstance(digests, dict) else None
        if not isinstance(code_candidate, str) or code_candidate != candidate:
            raise ProductRefusal("code_sha256.candidate differs from the candidate pin")
        evidence = meta.get("refinement")
        if signal_only:
            if not isinstance(evidence, dict) or not isinstance(meta.get("experiment"), dict):
                raise ProductRefusal("the signal-only closure requires refinement and experiment metadata")
            problems = t0.signal_only_problems(builds, meta)
            if refine_attempted or problems:
                raise ProductRefusal("signal-only closure: " + (", ".join(problems) or "called refine"))
            if "identity" in evidence:
                check_evidence(evidence, candidate, config_sha)
        else:
            check_evidence(evidence, candidate, config_sha)
        block = {"schema": SCHEMA, "install": candidate, "install_calls": install_calls,
                 "refine_fits": list(fits), "signal_only": signal_only, "opened": sorted(audit["opened"]),
                 "opened_roots": t0.opened_roots(staged), "entry": t0.entry_kind(entry, rest), "code_sha256": code_sha256,
                 "cell": f"T0,{candidate}", "task_id": task_id, "config_sha256": config_sha,
                 "candidate": candidate, "n_rows": n_rows}
        meta["fs4"] = block
        held = out, arrays, meta
        return 0

    orig_load_rho = s5p_truths.load_fine_rho

    def load_fine_rho(ratio):
        rho = ratio.get("rho_npz") or {}
        staged_ratio = staged["ratios"].get(rho.get("path"))
        if staged_ratio is None or rho.get("sha256") != staged_ratio[1]:
            raise ProductRefusal("the fine ratio has no staged copy at its pinned sha256")
        path, sha = staged_ratio
        return orig_load_rho({**ratio, "rho_npz": {"path": path, "sha256": sha}})

    orig_parse = argparse.ArgumentParser.parse_args

    def parse_args(self, args=None, namespace=None):
        nonlocal parsed
        ns = orig_parse(self, args, namespace)
        if hasattr(ns, "npz"):
            why = t0.check_namespace(ns, staged, closure)
            if getattr(ns, "data", False) or getattr(ns, "construction", None) == "data":
                why = "observed data is refused"
            why = why or one_product_problem(ns)
            if why:
                print(f"refusing: {why}", file=sys.stderr)
                raise SystemExit(2)
            parsed = True
        return ns

    bindings = [(s5e_candidate, "install", install), (pseudo, "recorded_classifier", recorded_classifier),
                (pseudo, "build_pseudo", build_pseudo), (pseudo, "write_product", write_product),
                (argparse.ArgumentParser, "parse_args", parse_args), (s5p_truths, "load_fine_rho", load_fine_rho)]
    saved = [(module, key, getattr(module, key)) for module, key, _ in bindings]
    saved.extend((pseudo, key, getattr(pseudo, key)) for key in ("refine", "refine_params", "code_digests", "truth_weight"))
    truths = pseudo.TRUTHS
    truth_contents = tuple(truths)
    sys.addaudithook(t0.audit_hook(staged, audit))
    try:
        args = rest[4:] if entry == t0.PROBE else rest[3:]
        template_feat, n_rows = nominal_template(args, staged, pseudo, smooth)
        for module, key, value in bindings:
            setattr(module, key, value)
        if entry == t0.PROBE:
            import estimator_stability_probe
            rc = estimator_stability_probe.main(rest)
        else:
            rc = s5e_candidate.main(rest)
        if rc != 0:
            return rc
        if writes != 1 or held is None:
            print(f"fs4: expected one product, got {writes} write calls", file=sys.stderr)
            return 5
        if audit["forbidden"] or install_calls != 1 or (signal_only and (refine_attempted or builds != 1)):
            raise ProductRefusal("the entry violated the audit, install or signal-only checks")
        held[2]["fs4"]["opened"] = sorted(audit["opened"])
        return orig_write(*held)
    except (ProductRefusal, smooth.SmoothRefusal) as exc:
        message = str(exc)
        cause = exc.__cause__
        if cause is not None:
            cause_text = str(cause)
            if cause_text not in message:
                message += f" ({type(cause).__name__}: {cause_text})"
        print(f"refusing: {message}", file=sys.stderr)
        return 4
    finally:
        audit["live"] = False
        for module, key, value in saved:
            setattr(module, key, value)
        if isinstance(truths, list):
            truths[:] = truth_contents
        pseudo.TRUTHS = truths


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        return run(argv, _ND.parent)
    except t0.Refusal as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
