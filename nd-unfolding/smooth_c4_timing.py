#!/usr/bin/env python3
"""Time one C4 refinement of the nominal K1 pseudo-experiment."""

import argparse
import json
import os
import platform
import sys
import tempfile
import time
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


class _TimingDone(Exception):
    """Unwind the pseudo-experiment at the refinement boundary."""


class _Once(argparse.Action):
    def __call__(self, parser, namespace, value, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f"{option_string} was supplied more than once")
        setattr(namespace, self.dest, value)


def _digest(value):
    if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise argparse.ArgumentTypeError("expected a lowercase SHA-256 digest")
    return value


def _cpu_model():
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as stream:
            for line in stream:
                name, _, value = line.partition(":")
                if name.strip() == "model name":
                    return value.strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def _version(name):
    try:
        return version(name)
    except PackageNotFoundError:
        return None


@contextmanager
def _quiet_fit():
    """Discard Python and native diagnostics while the candidate runs."""
    with open(os.devnull, "w", encoding="utf-8") as quiet:
        saved = []
        try:
            for fd in (1, 2):
                saved.append((fd, os.dup(fd)))
                os.dup2(quiet.fileno(), fd)
            with redirect_stdout(quiet), redirect_stderr(quiet):
                yield
        finally:
            for fd, original in saved:
                os.dup2(original, fd)
                os.close(original)


def _write_receipt(out, receipt):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=out.parent,
                                     prefix=".c4-timing-", delete=False) as stream:
        tmp = Path(stream.name)
        try:
            json.dump(receipt, stream, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.close()
            os.link(tmp, out)
        finally:
            tmp.unlink()


def _run_candidate(candidate, pseudo, argv):
    original_install = candidate.install
    unfold = pseudo.s5c_unfold.unfold
    names = ("refine", "refine_params", "code_digests", "truth_weight", "TRUTHS", "write_product")
    original = {name: getattr(pseudo, name) for name in names}
    timing = None

    def forbid(*args, **kwargs):
        raise RuntimeError("timing run reached an unfolding or product writer")

    def install(*args, **kwargs):
        original_install(*args, **kwargs)
        refine = pseudo.refine

        def time_refinement(*fit_args, **fit_kwargs):
            nonlocal timing
            try:
                fitted, evidence = refine(*fit_args, **fit_kwargs)
            except candidate.SmoothRefusal:
                timing = {"refused": True}
            else:
                identity = evidence["identity"]
                timing = {
                    "seconds": identity["seconds"],
                    "rows": identity["n_rows_fit"],
                    "config_sha256": identity["config_sha256"],
                    "module_sha256": identity["module_sha256"],
                }
                del fitted, evidence, identity
                timing["code_sha256"] = {
                    name: digest for name, digest in pseudo.code_digests().items()
                    if name.endswith(".py")
                }
            raise _TimingDone

        pseudo.refine = time_refinement

    try:
        candidate.install = install
        pseudo.s5c_unfold.unfold = forbid
        pseudo.write_product = forbid
        status = candidate.main(argv)
    except _TimingDone:
        return 0, timing
    finally:
        candidate.install = original_install
        pseudo.s5c_unfold.unfold = unfold
        for name, value in original.items():
            setattr(pseudo, name, value)
    return status or 1, None


def main(argv=None):
    started = time.perf_counter()
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--config", action=_Once, required=True)
    parser.add_argument("--npz", action=_Once, type=Path, required=True)
    parser.add_argument("--bkg", action=_Once, type=Path, required=True)
    parser.add_argument("--expect-npz-sha256", action=_Once, type=_digest, required=True)
    parser.add_argument("--expect-bkg-sha256", action=_Once, type=_digest, required=True)
    parser.add_argument("--pseudo-seed", action=_Once, type=int, choices=(700000,), required=True)
    parser.add_argument("--out", action=_Once, type=Path, required=True)
    args = parser.parse_args(argv)
    config_path, _, config_sha = args.config.rpartition(":")
    if not config_path:
        parser.error("--config requires PATH:SHA256")
    try:
        _digest(config_sha)
    except argparse.ArgumentTypeError as exc:
        parser.error(str(exc))
    if os.path.lexists(args.out):
        parser.error("--out already exists")
    if any(os.environ.get(name) != "32" for name in THREAD_VARS):
        parser.error("OMP_NUM_THREADS, OPENBLAS_NUM_THREADS and MKL_NUM_THREADS must all be 32")

    try:
        import torch

        threads = torch.get_num_threads()
        interop = torch.get_num_interop_threads()
        print(f"torch.get_num_threads() = {threads}\ntorch.get_num_interop_threads() = {interop}", flush=True)
        if threads != 32:
            return 3

        with _quiet_fit():
            import numpy
            import s5n_pseudo
            import smooth_candidate

            try:
                doc = smooth_candidate.load_manifest(config_path, config_sha)
            except smooth_candidate.SmoothRefusal:
                doc = {}
            if (doc.get("schema"), doc.get("n_hidden"), doc.get("width")) != ("smooth-config-c4/1", 3, 128):
                raise SystemExit(2)

            status, timing = _run_candidate(smooth_candidate, s5n_pseudo, [
                "--candidate", "C4", "--config", args.config, "--",
                "--npz", str(args.npz.absolute()), "--bkg", str(args.bkg.absolute()),
                "--expect-npz-sha256", args.expect_npz_sha256, "--expect-bkg-sha256", args.expect_bkg_sha256,
                "--bkg-mode", "negweight-refined", "--truth", "nominal", "--amplitude", "0",
                "--pseudo-seed", str(args.pseudo_seed), "--threads", "32", "--out", str(args.out.absolute()),
            ])
            if status:
                raise SystemExit(status)

        if timing.get("refused"):
            _write_receipt(args.out, {"refused": True, "seconds": time.perf_counter() - started})
            return 4

        code = timing["code_sha256"]
        code["mlp_refine.py"] = timing.pop("module_sha256")
        here = Path(__file__).resolve()
        for path in (here, here.with_name("writer_temp.py"),
                     here.parent.parent / "2d-unfolding" / "spl_refine.py",
                     here.parent.parent / "2d-unfolding" / "srff_refine.py"):
            code[path.name] = smooth_candidate._sha256_path(path)
        timing.update(
            schema="smooth-c4-timing/1", epochs=doc["epochs"], batch_size=doc["batch_size"],
            layers=doc["n_hidden"], width=doc["width"], threads=threads,
            torch_num_threads=threads, torch_num_interop_threads=interop,
            versions={"python": platform.python_version(), "numpy": numpy.__version__,
                      "torch": torch.__version__, "sympy": _version("sympy"), "mpmath": _version("mpmath")},
            cpu_model=_cpu_model(),
        )
        timing["seconds_total"] = time.perf_counter() - started
        _write_receipt(args.out, timing)
        return 0
    except SystemExit as exc:
        code, what = (exc.code if isinstance(exc.code, int) and exc.code else 1), "SystemExit"
    except KeyboardInterrupt:
        code, what = 130, "KeyboardInterrupt"
    except Exception as exc:
        code, what = 1, type(exc).__name__
    # Only the type: tracebacks and error strings can contain fit diagnostics.
    print(f"smooth_c4_timing: no timing, stopped by {what}, exit code {code}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
