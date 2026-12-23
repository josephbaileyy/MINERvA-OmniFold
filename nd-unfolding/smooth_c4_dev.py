#!/usr/bin/env python3
"""Run a C4 development unfold and record the row-weighted loss of each epoch.

These are the losses seen during training while the network weights change.
"""

import argparse
import hashlib
import json
import math
import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

_USAGE = "usage: smooth_c4_dev.py --candidate C4 --config PATH:SHA256 -- <s5n_pseudo args>"


def _refuse(reason, code):
    print(f"refusing: {reason}", file=sys.stderr)
    return code


def _output_path(args):
    # Count abbreviations too, since the downstream parser can use one to override --out.
    parser = argparse.ArgumentParser(add_help=False, exit_on_error=False)
    parser.add_argument("--out", action="append")
    outputs, _ = parser.parse_known_args(args)
    if (outputs.out and len(outputs.out) == 1 and outputs.out[0]
            and any(arg.split("=", 1)[0] == "--out" for arg in args)):
        return Path(outputs.out[0])


@contextmanager
def _record_fit(mlp):
    fit = mlp.refine_stay_positive_mlp
    minibatch_loss = mlp._minibatch_loss
    fits, batches = [], []

    def record_fit(*args, **kwargs):
        signed_w = args[1] if len(args) > 1 else kwargs["signed_w"]
        fits.append((len(signed_w), kwargs["epochs"], kwargs["batch_size"]))
        return fit(*args, **kwargs)

    def record_loss(logits, targets, weights):
        loss = minibatch_loss(logits, targets, weights)
        batches.append((logits.shape[0], float(loss.detach())))
        return loss

    try:
        mlp.refine_stay_positive_mlp = record_fit
        mlp._minibatch_loss = record_loss
        yield fits, batches
    finally:
        mlp.refine_stay_positive_mlp = fit
        mlp._minibatch_loss = minibatch_loss


def _sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _write_record(path, record):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         delete=False) as stream:
            temporary = stream.name
            json.dump(record, stream, sort_keys=True, indent=1, allow_nan=False)
            stream.write("\n")
        os.link(temporary, path)
    finally:
        if temporary is not None:
            os.unlink(temporary)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if (len(args) < 5 or args[0] != "--candidate" or args[1] != "C4"
            or args[2] != "--config" or args[4] != "--"):
        print(_USAGE, file=sys.stderr)
        return 2

    for arg in args[5:]:
        option = arg.split("=", 1)[0]
        if len(option) >= 3 and "--data".startswith(option):
            return _refuse("observed data", 2)

    config_path, _, config_sha256 = args[3].rpartition(":")
    if not config_path or not config_sha256:
        print(_USAGE, file=sys.stderr)
        return 2

    try:
        product = _output_path(args[5:])
    except argparse.ArgumentError:
        product = None
    if product is None:
        return _refuse("give exactly one --out PATH", 2)
    record_path = Path(f"{product}.loss.json")
    for path in (product, record_path):
        if os.path.lexists(path):
            return _refuse(f"{path} already exists", 3)

    script = Path(__file__).resolve()
    if str(script.parent) not in sys.path:
        sys.path.insert(0, str(script.parent))
    import smooth_candidate
    try:
        import mlp_refine
    except Exception as exc:
        return _refuse(f"unable to import mlp_refine: {exc}", 4)

    try:
        with _record_fit(mlp_refine) as (fits, batches):
            code = smooth_candidate.main(args)
    except smooth_candidate.SmoothRefusal as exc:
        return _refuse(str(exc), 4)
    if code != 0:
        return code

    if not product.is_file():
        return _refuse("expected a product file", 5)
    if len(fits) != 1:
        return _refuse(f"expected one fit, saw {len(fits)}", 5)
    rows, epochs, batch_size = map(int, fits[0])
    if min(rows, epochs, batch_size) <= 0:
        return _refuse("expected positive rows, epochs and batch size", 5)
    batches_per_epoch = (rows + batch_size - 1) // batch_size
    if len(batches) != epochs * batches_per_epoch:
        return _refuse("unexpected minibatch count", 5)

    loss_per_epoch = []
    for start in range(0, len(batches), batches_per_epoch):
        epoch = batches[start:start + batches_per_epoch]
        if sum(size for size, _ in epoch) != rows:
            return _refuse("unexpected row count in an epoch", 5)
        loss = sum(size * value for size, value in epoch) / rows
        if not math.isfinite(loss) or any(not math.isfinite(value) for _, value in epoch):
            return _refuse("non-finite loss", 5)
        loss_per_epoch.append(loss)

    sources = (script, script.parent / "smooth_candidate.py",
               script.parent.parent / "2d-unfolding" / "mlp_refine.py")
    try:
        record = dict(schema="smooth-c4-loss/1", candidate="C4", config_sha256=config_sha256,
                      product=product.name, product_sha256=_sha256(product), n_rows_fit=rows,
                      epochs=epochs, batch_size=batch_size, loss_per_epoch=loss_per_epoch,
                      code_sha256={path.name: _sha256(path) for path in sources})
        _write_record(record_path, record)
    except FileExistsError:
        return _refuse(f"{record_path} already exists", 3)
    except OSError as exc:
        return _refuse(f"unable to write loss record: {exc}", 5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
