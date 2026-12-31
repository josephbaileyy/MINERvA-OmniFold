#!/usr/bin/env python3
"""Unpacks test C6a's event file at home, beside its tar, and checks it: unpack_c6a.py <closed root>/results-<UTC>

The folder holds s.out, the tar of the results step. Writes c6a-columns.npz and c6a-receipt.json there and makes them read-only. Prints names and sums,
never a value of either file. Exit code 0 only if the receipt names this very file and checks 1 to 3 passed for all 12 playlists."""
import hashlib, json, os, re, sys, tarfile

NAMES = ["c6a-columns.npz", "c6a-receipt.json"]
PLAYLISTS = ["1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P"]


def main(folder):
    if not re.fullmatch(r"results-\d{8}T\d{6}Z", os.path.basename(folder)) or os.path.islink(folder):
        return "not a results folder"
    if open(os.path.join(folder, "s-rc.txt")).read().strip() != "0":
        return "the results step didn't end with 0"
    sums = {}
    with tarfile.open(os.path.join(folder, "s.out"), "r:") as t:
        members = t.getmembers()
        if [m.name for m in members] != NAMES or not all(m.isreg() for m in members):
            return "the tar doesn't hold exactly the two files"
        for m in members:
            h, src = hashlib.sha256(), t.extractfile(m)
            with open(os.path.join(folder, m.name), "xb") as f:
                while b := src.read(1 << 22):
                    f.write(b), h.update(b)
            os.chmod(f.name, 0o400)
            sums[m.name] = h.hexdigest()
            print(sums[m.name], m.name)
    with open(os.path.join(folder, NAMES[1])) as f:
        r = json.load(f)
    checks = {k: r.get(k) for k in ("check 1", "check 2", "check 3")}
    if r.get("schema") != "c6a-checks/1" or r.get("columns_sha256") != sums[NAMES[0]] or r.get("playlists") != PLAYLISTS or not all(v is True for v in checks.values()):
        return "the receipt doesn't say that all checks passed for this file"


if __name__ == "__main__":
    why = main(sys.argv[1].rstrip("/")) if len(sys.argv) == 2 else "usage: unpack_c6a.py <closed root>/results-<UTC>"
    print("REFUSED: " + why if why else "PASS")
    sys.exit(1 if why else 0)
