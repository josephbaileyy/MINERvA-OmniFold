"""The inputs file of ``v2_projection.py measure`` for version 2. It hashes what it names, prints the new file's sha256, and computes nothing.

    mk_projection_inputs.py --repo CLONE --out NEW --go FILE --replay FILE --assembly-inputs COMMITTED_COPY --assembly NPZ SHA --cresp-inputs FILE --cresp DIR
                            --periods-inputs FILE --periods-readout FILE SHA --inflation NPZ SHA

The given files (weights, table, models, truths, empty bins, model record, ruling) are fixed below, at the places where ``check_projection_inputs.py``
read them with the real program. The committed copy of the assembly's inputs file names its files by relative paths, so it is refused here if one of them
isn't there: the copy must lie three folders below /home/agent, as the original does."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
COPY = Path("/home/agent/ibu-chi-data/copyhome")
CENTRAL = COPY / "central-20261222T053427Z/unpacked/ensemble-refree-leg-20261211/main"
UNION = COPY / "ms139-20261222T045637Z/unpacked/ensemble-ms139-20261218/main"
PRODUCTS = Path("/home/agent/ens-build-data/models139-20261223")
TRUTH = Path("/Users/josephbailey/fs4-data/ptruth/build-20261222")
TAR = TRUTH.parent / "ptruth-20261222T092229Z/s.out"
MODELS = ("tune_v1", "genie_mec", "nuwro", "gibuu")


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pin(p, want=None) -> dict:
    p = Path(p).resolve(strict=True)
    got = sha(p)
    if want is not None and got != want:
        raise SystemExit(f"STOP: {p} is not at {want}")
    return {"path": str(p), "sha256": got}


def named(x):
    """Every {path, sha256} of an inputs file."""
    if isinstance(x, dict):
        if isinstance(x.get("path"), str) and isinstance(x.get("sha256"), str):
            yield x
        for v in x.values():
            yield from named(v)
    elif isinstance(x, list):
        for v in x:
            yield from named(v)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for k in ("repo", "out", "go", "replay", "assembly-inputs", "cresp-inputs", "cresp", "periods-inputs"):
        ap.add_argument(f"--{k}", type=Path, required=True)
    for k in ("assembly", "periods-readout", "inflation"):
        ap.add_argument(f"--{k}", nargs=2, required=True)
    a = ap.parse_args()
    if any(len(s) != 64 for _, s in (a.assembly, a.periods_readout, a.inflation)):
        raise SystemExit("STOP: give full sha256")
    r, at = a.repo.resolve(), a.assembly_inputs.resolve().parent
    lost = [p["path"] for p in named(json.loads(a.assembly_inputs.read_text())) if not (at / p["path"]).is_file() or sha(at / p["path"]) != p["sha256"]]
    if lost:
        raise SystemExit(f"STOP: from this copy {len(lost)} files of the assembly's inputs file can't be reached at their sha256, first {lost[0]}")
    truths = {"report": pin(TRUTH / "report.json"), "histograms": pin(TAR), **{P: pin(TRUTH / f"truth_{P}.union.npz") for P in ("PA", "PB", "PC", "ALL")}}
    doc = {"schema": "v2-projection-inputs/1", "definition": "139", "first_number_go": pin(a.go), "replay": pin(a.replay),
           "empty": pin(r / E / "v2-projection-20261222/run-139/empty/empty.json"), "assembly": {"inputs": pin(a.assembly_inputs), "npz": pin(*a.assembly)},
           "central": {"weights": str((CENTRAL / "r1/product/ensemble-columns/data_b-_j-.w.npz").resolve(strict=True)),
                       "table": str((CENTRAL / "table/of_inputs_5d_v2.table.npz").resolve(strict=True))},
           "cresp": {"inputs": pin(a.cresp_inputs), "run": pin(a.cresp / "run.json"), "npz": pin(a.cresp / "cresp.npz")},
           "run_periods": {"inputs": pin(a.periods_inputs), "readout": pin(*a.periods_readout)}, "truths": truths,
           "models": {v: {"product": str((PRODUCTS / f"L-5D-PV_e_{v}.npz").resolve(strict=True)),
                          "side": str((UNION / f"ms139_{v}/ensemble-union/L-5D-PV_e_{v}.union.npz").resolve(strict=True))} for v in MODELS},
           "model_label": pin(r / E / "cmodel139-20261222/readout/cmodel_5d_139.json"), "inflation": pin(*a.inflation),
           "completeness_ruling": pin(r / E / "period-truth-union-20261222/receipts/build-20261222/RULING-COMPLETENESS-1222.md")}
    raw = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()
    with open(a.out, "xb") as fh:
        fh.write(raw)
    print(hashlib.sha256(raw).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
