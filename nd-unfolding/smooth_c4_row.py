#!/usr/bin/env python3
"""Run one C4 row and record its row-weighted training loss per epoch."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

LOSS_SCHEMA = "smooth-c4-loss/1"


def loss_path(product):
    return Path(f"{product}.loss.json")


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def epoch_means(batches, n_rows, batch_size, epochs):
    full, rest = divmod(n_rows, batch_size)
    sizes = [batch_size] * full + ([rest] if rest else [])
    count = len(sizes)
    if not count or [size for _, size in batches] != sizes * epochs:
        raise ValueError("C4 minibatches do not make up the configured epochs")
    if not all(math.isfinite(value) for value, _ in batches):
        raise ValueError("C4 training loss is not finite")
    means = [math.fsum(value * (size / n_rows) for value, size in batches[i:i + count])
             for i in range(0, len(batches), count)]
    if not all(math.isfinite(value) for value in means):
        raise ValueError("C4 epoch loss is not finite")
    return means, count


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:2] != ["--candidate", "C4"]:
        print("smooth_c4_row: only --candidate C4 is supported", file=sys.stderr)
        return 2

    # Importing smooth_candidate adds the path to the refinement modules.
    import smooth_candidate
    try:
        import mlp_refine
    except ModuleNotFoundError as exc:
        if exc.name != "torch":
            raise
        # Let the candidate report any input refusal before it needs the fit.
        rc = smooth_candidate.main(argv)
        if rc != 0:
            return rc
        raise ValueError("C4 loss readout needs exactly one fit") from exc

    batches, fits = [], []
    original_loss = mlp_refine._minibatch_loss
    original_fit = mlp_refine.refine_stay_positive_mlp

    def record_loss(*args, **kwargs):
        loss = original_loss(*args, **kwargs)
        targets = args[1] if len(args) > 1 else kwargs["targets"]
        batches.append((loss.item(), len(targets)))
        return loss

    def count_fit(feat, signed_w, **options):
        fits.append(len(signed_w))
        return original_fit(feat, signed_w, **options)

    mlp_refine._minibatch_loss = record_loss
    mlp_refine.refine_stay_positive_mlp = count_fit
    try:
        rc = smooth_candidate.main(argv)
    finally:
        mlp_refine._minibatch_loss = original_loss
        mlp_refine.refine_stay_positive_mlp = original_fit
    if rc != 0:
        return rc
    if len(fits) != 1:
        raise ValueError("C4 loss readout needs exactly one fit")

    config, _, expected = argv[3].rpartition(":")
    raw = Path(config).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("C4 configuration digest changed")
    cfg = json.loads(raw)
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)  # --pseudo-seed is not --pseudo-seeds
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--bootstrap-seeds")
    parser.add_argument("--pseudo-seeds")
    parser.add_argument("--truth", default="nominal")
    parser.add_argument("--amplitude", type=float, default=0.0)
    args, _ = parser.parse_known_args(argv[5:])
    product = args.out
    if args.bootstrap_seeds is not None:
        first, last = map(int, args.bootstrap_seeds.split(":"))
        if first != last:
            raise ValueError("C4 loss readout needs exactly one bootstrap")
        product /= f"boot_b{first}.npz"
    if args.pseudo_seeds is not None:
        first, last = map(int, args.pseudo_seeds.split(":"))
        if first != last:
            raise ValueError("C4 loss readout needs exactly one pseudo-experiment")
        product /= f"{args.truth}_a{args.amplitude:g}_s{first}.npz"
    means, count = epoch_means(batches, fits[0], cfg["batch_size"], cfg["epochs"])
    doc = {"schema": LOSS_SCHEMA, "epoch_loss": means, "rows_per_epoch": fits[0], "minibatches_per_epoch": count,
           "product_sha256": sha256(product), "config_sha256": expected,
           "code_sha256": {"mlp_refine.py": sha256(mlp_refine.__file__), "smooth_c4_row.py": sha256(__file__)}}
    target = loss_path(product)
    with NamedTemporaryFile(dir=target.parent, prefix=f"{target.name}.partial-", delete=False) as stream:
        part = Path(stream.name)
        try:
            stream.write((json.dumps(doc, sort_keys=True, indent=1, allow_nan=False) + "\n").encode())
            stream.close()
            part.replace(target)
        finally:
            part.unlink(missing_ok=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
