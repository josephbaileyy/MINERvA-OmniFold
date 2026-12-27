#!/usr/bin/env python3
"""Write the scripts and the list that copy the old cluster file to the project space, or check them. Everything comes from the package that copied
version 2's 62 input files (inputs-copy-20261227, at its merge commit); only the names below and the list are new. Same way as ens-build's mk_perm.py.

    python3 -B mk_cluster.py --repo <a clone with main> [--check]
    python3 -B mk_cluster.py --repo <a clone with main> --out <a new folder>       (the whole derived package, for a closed box and the tests)

The list has one file. Its sha256 comes from the receipt of the job that read it on 23 September 2026, its size from the record of 22 September."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-copy-20261227/"
M = "910e8fef534543654987a7975a748f8fbbf3d3af"                     # the merge commit of #2920
TAKEN = ["copy_inputs.py", "job.sh", "submit.tmpl.sh", "fetch_remote.sh", "mk_launch.py", "test_copy_inputs.py", "test_launch.py"]
WRITTEN = ["files.tsv", "submit_remote.sh", "fetch_remote.sh", "connect_clustcopy.sh"]
SCRATCH, FILE = "/pscratch/sd/j/josephrb/", "MINERvA-OmniFold/nd-unfolding/of_inputs_pc_fullcloud.npz"
SUM_RECORD = "nd-unfolding/products/pet/fullcloud/pointcloud_projection_rerun_20260923.receipt.json"
SIZE_RECORD = "docs/orchestration/BLOCKED-20260922-issue59-figure-rerun.md"
SWAPS = (                                                          # old, new, the files that have it
    (b"version 2's 62 input files", b"the old cluster file", ("job.sh", "submit.tmpl.sh", "fetch_remote.sh", "mk_launch.py")),
    (b"enscopy_inputs", b"enscopy_cluster", ("submit.tmpl.sh", "test_launch.py")),
    (b"inputs139-20261227", b"clusterfile-20261226", ("job.sh", "test_launch.py")),
    (b"inputs-copy-20261227", b"cluster-copy-20261226", ("mk_launch.py",)),
    (b"incopy", b"clustcopy", ("submit.tmpl.sh", "fetch_remote.sh", "mk_launch.py", "test_launch.py")),
    (b"self.assertEqual(len(rows), 62)", b"self.assertEqual(len(rows), 1)", ("test_launch.py",)),
    (b"import mk_files as MF  # noqa: E402\n", b"", ("test_launch.py",)),
    (b"        self.assertEqual((PKG / \"files.tsv\").read_bytes(), MF.table(REPO))\n", b"", ("test_launch.py",)))


def show(repo, path):
    return subprocess.run(["git", "-C", repo, "show", f"{M}:{path}"], capture_output=True, check=True).stdout


def table(repo):
    """files.tsv: one row, from the two records."""
    receipt = json.loads(show(repo, SUM_RECORD))
    sha = receipt["inputs_sha256"].get(SCRATCH + FILE, "")
    sizes = re.findall(r"`of_inputs_pc_fullcloud\.npz` \*\*([0-9,]+) B\*\*", show(repo, SIZE_RECORD).decode())
    if (receipt["jobid"], receipt["exit_code"]) != ("58796643", 0) or not re.fullmatch(r"[0-9a-f]{64}", sha) or len(sizes) != 1:
        raise SystemExit("the records don't give one sha256 and one size for the file")
    size = sizes[0].replace(",", "")
    return f"order\tgroup\tpath\tbytes\tsha256\trecord\n1\tclusters\t{FILE}\t{size}\t{sha}\t{SUM_RECORD}\n".encode()


def package(repo):
    """{name: bytes} of the derived package. A name that isn't in the files where it is expected stops it."""
    out = {n: show(repo, OLD + n) for n in TAKEN}
    for old, new, where in SWAPS:
        found = tuple(n for n in TAKEN if old in out[n])
        if found != where:
            raise SystemExit(f"{old!r} is in {found}, not in {where}")
        for n in where:
            out[n] = out[n].replace(old, new)
    out["files.tsv"] = table(repo)
    mk = {"__name__": "mk_launch", "__file__": str(HERE / "mk_launch.py")}
    exec(compile(out["mk_launch.py"], "mk_launch.py", "exec"), mk)

    class Here:                                                    # mk_launch reads its template and the fetch from beside itself
        def __truediv__(self, name):
            return type("File", (), {"read_bytes": lambda _: out[name], "read_text": lambda _: out[name].decode()})()
    mk["HERE"] = Here()
    out["submit_remote.sh"] = mk["submit"]({n: out[n] for n in mk["SENT"]})
    out["connect_clustcopy.sh"] = mk["connect"](repo, out["submit_remote.sh"])
    return out


def main(argv):
    if not (len(argv) >= 2 and argv[0] == "--repo" and (argv[2:] in ([], ["--check"]) or (len(argv) == 4 and argv[2] == "--out"))):
        raise SystemExit("usage: mk_cluster.py --repo <clone> [--check | --out <new folder>]")
    out, folder, names, rc = package(argv[1]), HERE, WRITTEN, 0
    if argv[2:3] == ["--out"]:
        folder, names = Path(argv[3]), sorted(out)
        folder.mkdir()
    for n in names:
        p = folder / n
        if argv[2:] == ["--check"]:
            same = p.is_file() and p.read_bytes() == out[n]
            rc |= not same
            print("OK" if same else "DIFFERS", n, hashlib.sha256(out[n]).hexdigest())
        else:
            p.write_bytes(out[n])
            p.chmod(0o755 if n in ("submit_remote.sh", "connect_clustcopy.sh") else 0o644)
            print("wrote", p, hashlib.sha256(out[n]).hexdigest())
    return int(rc)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
