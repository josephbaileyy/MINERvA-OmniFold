#!/usr/bin/env python3
"""Read the listed weight files in the project space and compare each with its accepted size and sha256. Read-only: it writes one table, into the run folder.

    python3 -I -B -S check_weights.py LIST LIST_SHA256 FOLDER TABLE

LIST has path (below FOLDER), bytes ("-" if no size is on record) and sha256. The reading is copy_inputs.py's, from the file beside this one, and never changes an access
time. It looks at every file, also after a bad one. Exit 0: all are right, last line DONE. Exit 1: some aren't, and the table says which. Exit 9: nothing was read."""
import csv
import hashlib
import importlib.util
import os
import re
import sys

spec = importlib.util.spec_from_file_location("copy_inputs", os.path.join(os.path.dirname(os.path.realpath(__file__)), "copy_inputs.py"))
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


def main(argv):
    try:
        C.need(len(argv) == 4, "usage: LIST LIST_SHA256 FOLDER TABLE")
        with open(argv[0], "rb") as fh:
            raw = fh.read()
        C.need(hashlib.sha256(raw).hexdigest() == argv[1], "the list does not have the given sha256")
        rows = list(csv.DictReader(raw.decode("ascii").splitlines(), delimiter="\t"))
        C.need(rows and all(re.fullmatch(r"[A-Za-z0-9_.+-]+(/[A-Za-z0-9_.+-]+)+", r["path"]) and ".." not in r["path"].split("/") for r in rows), "the list's paths")
        C.real_folder(argv[2], "the weights' folder")
        with open(argv[3], "x") as table:
            table.write("path\tbytes\tsha256_read\tsha256_accepted\tresult\n")
            bad = size = 0
            for r in rows:
                path, got, n = f"{argv[2]}/{r['path']}", "-", "-"
                try:
                    st = os.lstat(path)
                    C.plain_file(path, st.st_size if r["bytes"] == "-" else int(r["bytes"]), "weights")
                    got, st = C.read_sum(path, os.O_NOATIME)
                    n = st.st_size
                    size += n
                    result = "right" if got == r["sha256"] else "another sha256"
                except (C.Stop, OSError) as e:
                    result = str(e)
                bad += result != "right"
                table.write("\t".join([r["path"], str(n), got, r["sha256"], result]) + "\n")
    except (C.Stop, OSError, ValueError, KeyError) as e:
        print(f"STOP: {e}", flush=True)
        return 9
    print(f"{'STOP' if bad else 'DONE'} weights={len(rows)} weight_bytes={size} wrong={bad}", flush=True)
    return int(bad > 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
