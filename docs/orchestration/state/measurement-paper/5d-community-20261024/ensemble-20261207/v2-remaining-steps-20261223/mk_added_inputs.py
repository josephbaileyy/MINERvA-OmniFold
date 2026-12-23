"""The inputs files of v2_cresp.py and v2_run_periods.py for version 2, from committed records and the copies on this machine.

    mk_added_inputs.py cresp   --repo R --out NEW --assembly S1.npz SHA --source-assembly-sha256 SHA
    mk_added_inputs.py periods --repo R --out NEW --assembly S1.npz SHA --source-assembly-sha256 SHA --cresp CRESP.npz SHA [--readout-5a FILE SHA]

S1.npz is the assembly in version 1's layout. Every file named is hashed first and must be at its digest. Without --readout-5a the
comparison with 5A is left out. It prints the new file's sha256 and nothing else. It opens no product."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
T, R, J = E + "arrays-a-20261210/tables/", E + "arrays-a-run-20261211/class-reports-139-20261222/", E + "arrays-a-run-20261211/class-join-139-20261222/"
H2 = ("nd-unfolding/pv-ladder/readouts/h2_definition.json", None)
EXPOSURE = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/readout/fd_ct_5b_periods.json",
            "a5b17895b1189543d773e94717e14cd9b1409535e366c96788f94bf6f40759db")
RECORD = E + "cresp-hook-20261222/out/cresp139-hook-20261222T070426Z/s.out.txt"
ADDED = Path("/home/agent/ibu-chi-data/copyhome/v2added-20261222T125204Z/unpacked")
CRESP_ROOT = ADDED / "ensemble-arraysa-cresp139-20261222T060231Z"
PARTS = {"centrals": ("arrays-a-periods139.json", "periods139-centrals", "0befc962", "7f1c760e", ADDED / "ensemble-arraysa-periods139-20261219T061733Z"),
         "replicas": ("arrays-a-periods139r.json", "periods139r-replicas", "ddf9d0ff", "26b3ea57",
                      Path("/home/agent/ibu-chi-data/copyhome/periods139r-20261223T002924Z/unpacked/ensemble-arraysa-periods139r-20261222T215543Z"))}
VERDICT = (J + "periods-join-verdict.json.txt", "5a3ba06c")
FINE = Path("/Users/josephbailey/fs4-data/ptruth/fine-truths")          # the fine-grid truths of 2026-12-13; their digests are in TRUTHS
TRUTHS = E + "period-truth-union-20261222/truths.tsv"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pin(p, want=None):
    """{path, sha256} of a file that is there; ``want`` is its accepted digest or the first eight digits that the record gives."""
    got = sha(p)
    if want is not None and not (len(want) >= 8 and got.startswith(want)):
        raise SystemExit(f"STOP: {p} is not at {want}")
    return {"path": str(Path(p).resolve()), "sha256": got}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("what", choices=("cresp", "periods"))
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--assembly", nargs=2, required=True)
    ap.add_argument("--source-assembly-sha256", required=True)
    ap.add_argument("--cresp", nargs=2)
    ap.add_argument("--readout-5a", nargs=2)
    a = ap.parse_args()
    r = a.repo
    if any(len(s) != 64 for s in (a.assembly[1], a.source_assembly_sha256, *(x[1] for x in (a.cresp, a.readout_5a) if x))):
        raise SystemExit("STOP: give full sha256")
    if (a.what == "cresp") != (a.cresp is None) or (a.what == "cresp" and a.readout_5a):
        raise SystemExit("STOP: --cresp belongs to periods, and periods needs it")
    d = {"definition": "139", "h2_definition": pin(r / H2[0]), "assembly": pin(*a.assembly), "source_assembly_sha256": a.source_assembly_sha256}
    if a.what == "cresp":
        d.update(schema="v2-cresp-inputs/1", members_table=pin(r / T / "arrays-a-cresp139.json"), record=pin(r / RECORD), root=str(CRESP_ROOT))
    else:
        truths = {k: (s, int(n)) for k, s, n in (x.split("\t") for x in (r / TRUTHS).read_text().splitlines())}
        d.update(schema="v2-run-periods-inputs/1", cresp=pin(*a.cresp), rosters=[pin(r / T / "rosters/periods-139.tsv")], verdict=pin(r / VERDICT[0], VERDICT[1]),
                 exposure=pin(r / EXPOSURE[0], EXPOSURE[1]), readout_5a=pin(*a.readout_5a) if a.readout_5a else None,
                 truths={k: pin(FINE / f"truth_{k}.npz", truths[k][0]) for k in ("PA", "PB", "PC")},
                 parts={k: {"members_table": pin(r / T / t), "manifest": pin(r / R / f / "class-manifest.tsv", m), "report": pin(r / R / f / "class-verify.json.txt", v),
                            "root": str(root)} for k, (t, f, m, v, root) in PARTS.items()})
    raw = (json.dumps(d, indent=1, sort_keys=True) + "\n").encode()
    with open(a.out, "xb") as fh:
        fh.write(raw)
    print(hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    sys.exit(main())
