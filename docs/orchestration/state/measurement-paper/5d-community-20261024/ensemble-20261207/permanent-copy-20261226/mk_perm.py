#!/usr/bin/env python3
"""Write the scripts and the list of one permanent copy, or check them. Everything comes from the package that copied the 62 input files
(inputs-copy-20261227, at the commit from which it ran); only the names below, the list and the target folder are new.

    python3 -B mk_perm.py --repo <a clone with main> <copy> [--check]
    python3 -B mk_perm.py --repo <a clone with main> <copy> --out <a new folder>       (the whole derived package, for a closed box and the tests)

<copy> is a key of COPIES. Its folder beside this file gets files.tsv, submit_remote.sh, fetch_remote.sh and connect_<copy>.sh.
The list takes each file's sha256 from the pinned list of the copies at home (copyhome-20261222/files.tsv) and its size from the receipt of the fetch
that brought it home; it stops if the two disagree, or if a set doesn't have the number of files and bytes on record."""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "permanent-copy-20261226"
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
M = "910e8fef534543654987a7975a748f8fbbf3d3af"                     # the merge commit of #2920, from which the copy of the 62 files ran
OLD, HOME = E + "inputs-copy-20261227/", E + "copyhome-20261222/"
TAKEN = ["copy_inputs.py", "job.sh", "submit.tmpl.sh", "fetch_remote.sh", "mk_launch.py", "test_copy_inputs.py", "test_launch.py"]
# copy: title, job name (enscopy_ is what every login step and cov2d's fence look for), target folder, and its sets with receipt, files and bytes
COPIES = {"permcopy1": ("49 of version 2's oldest files", "enscopy_perm1", "permanent139-1-20261226", [
    ("period2d", "period2d-20261222T100615Z", 36, 2188824),
    ("run5a", "run5a-20261222T095516Z", 5, 1870073),
    ("dnrepeat", "dnrepeat-20261222T095825Z", 2, 112889),
    ("pool", "pool-20261222T050401Z", 6, 1596996224)])}


def show(repo, path):
    return subprocess.run(["git", "-C", repo, "show", f"{M}:{path}"], capture_output=True, check=True).stdout


def table(repo, copy):
    """files.tsv, in the sets' order and in each set in the pinned list's order."""
    pinned = [x.split("\t") for x in show(repo, HOME + "files.tsv").decode().splitlines()]
    rows = ["order\tgroup\tpath\tbytes\tsha256\trecord"]
    for name, receipt, files, size in COPIES[copy][3]:
        record = f"{HOME}receipts/{receipt}/s.err.txt"
        log = show(repo, record).decode()
        sizes = {p: int(n) for n, p in re.findall(r"^(?:SIZE|OK [0-9a-f]{64}) (\d+) (\S+)$", log, re.M)}
        sums = {p: s for s, p in re.findall(r"^OK ([0-9a-f]{64}) (?:\d+ )?(\S+)$", log, re.M)}
        mine = [r for r in pinned if r[0] == name]
        for _, sha, want, path in mine:
            if path not in sizes or want not in ("-", str(sizes[path])) or sums.get(path) != sha:
                raise SystemExit(f"{name}: {path}: the pinned list and the receipt disagree, or one has no value")
            rows.append(f"{len(rows)}\t{name}\t{path}\t{sizes[path]}\t{sha}\t{record}")
        if (len(mine), sum(sizes[r[3]] for r in mine)) != (files, size):
            raise SystemExit(f"{name}: {len(mine)} files, {sum(sizes[r[3]] for r in mine)} bytes, not {files} and {size}")
    return ("\n".join(rows) + "\n").encode()


def package(repo, copy):
    """{name: bytes} of the derived package. A name that isn't found as often as expected stops it."""
    title, job, dest, sets = COPIES[copy]
    out = {n: show(repo, OLD + n) for n in TAKEN}
    for old, new, where in (
            (b"version 2's 62 input files", title.encode(), ("job.sh", "submit.tmpl.sh", "fetch_remote.sh", "mk_launch.py")),
            (b"incopy", copy.encode(), ("submit.tmpl.sh", "fetch_remote.sh", "mk_launch.py", "test_launch.py")),
            (b"enscopy_inputs", job.encode(), ("submit.tmpl.sh", "test_launch.py")),
            (b"inputs139-20261227", dest.encode(), ("job.sh", "test_launch.py")),
            (b"inputs-copy-20261227", NAME.encode(), ("mk_launch.py",)),
            (b"self.assertEqual(len(rows), 62)", b"self.assertEqual(len(rows), %d)" % sum(s[2] for s in sets), ("test_launch.py",)),
            (b"import mk_files as MF  # noqa: E402\n", b"", ("test_launch.py",)),
            (b"        self.assertEqual((PKG / \"files.tsv\").read_bytes(), MF.table(REPO))\n", b"", ("test_launch.py",))):
        found = tuple(n for n in TAKEN if old in out[n])
        if found != tuple(n for n in TAKEN if n in where):
            raise SystemExit(f"{old!r} is in {found}, not in {where}")
        for n in where:
            out[n] = out[n].replace(old, new)
    out["files.tsv"] = table(repo, copy)
    mk = {"__name__": "mk_launch", "__file__": str(HERE / copy / "mk_launch.py")}
    exec(compile(out["mk_launch.py"], "mk_launch.py", "exec"), mk)

    class Here:                                            # mk_launch reads its template and the fetch from beside itself
        def __truediv__(self, name):
            return type("File", (), {"read_bytes": lambda _: out[name], "read_text": lambda _: out[name].decode()})()
    mk["HERE"] = Here()
    out["submit_remote.sh"] = mk["submit"]({n: out[n] for n in mk["SENT"]})
    out[f"connect_{copy}.sh"] = mk["connect"](repo, out["submit_remote.sh"])
    return out


def main(argv):
    if not (len(argv) >= 3 and argv[0] == "--repo" and argv[2] in COPIES and (argv[3:] in ([], ["--check"]) or (len(argv) == 5 and argv[3] == "--out"))):
        raise SystemExit("usage: mk_perm.py --repo <clone> <copy> [--check | --out <new folder>]")
    repo, copy = argv[1], argv[2]
    out, folder, rc = package(repo, copy), HERE / copy, 0
    names = ["files.tsv", "submit_remote.sh", "fetch_remote.sh", f"connect_{copy}.sh"]
    if argv[3:4] == ["--out"]:
        folder, names = Path(argv[4]), sorted(out)
    if argv[3:] != ["--check"]:
        folder.mkdir()
    for n in names:
        p = folder / n
        if argv[3:] == ["--check"]:
            same = p.is_file() and p.read_bytes() == out[n]
            rc |= not same
            print("OK" if same else "DIFFERS", n, hashlib.sha256(out[n]).hexdigest())
        else:
            p.write_bytes(out[n])
            p.chmod(0o755 if n in ("submit_remote.sh", f"connect_{copy}.sh") else 0o644)
            print("wrote", p, hashlib.sha256(out[n]).hexdigest())
    return int(rc)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
