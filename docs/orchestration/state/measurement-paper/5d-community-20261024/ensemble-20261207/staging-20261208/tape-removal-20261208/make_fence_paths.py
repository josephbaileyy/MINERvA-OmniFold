"""The tape removal's read, lstat, list and unlink set for cov2d's fence, one line per path, in the merged package's
shape:  <connect> <host> <op: READ|LSTAT|LIST|UNLINK> <exact path> <source of the path>
generated from tables/tape-table.json and the launcher's RCMD_E (no other input). The connect is "E" (this package
has one). Run: python3 -I make_fence_paths.py > fence-paths.txt   (the test checks the file is current)"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
T = json.load(open(os.path.join(HERE, "tables", "tape-table.json")))
TB = "tables/tape-table.json"


def rcmd():
    src = open(os.path.join(HERE, "connect_ensemble_tape_removal.sh")).read()
    py = re.search(r"^PY_L=(\S+)$", src, re.M).group(1)
    return re.search(r'^RCMD_E="(.*)"$', src, re.M).group(1).replace("$PY_L", py)


def main():
    tape = T["dir"]
    S = os.path.dirname(tape)
    py = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
    print("# remote command, exactly as connect_ensemble_tape_removal.sh sends it (the script is on stdin):")
    print("#   E saul.nersc.gov %s" % rcmd())
    print("# lookup-only ancestors (lstat/realpath by path, never listed): every proper ancestor of each path below")
    print("# no CFS path, no protected path, no HPSS path and nothing outside %s is opened, listed, lstat'ed or unlinked" % tape)
    if not all(t["part"] for t in T["tars"]):
        print("# INCOMPLETE: the stage-5 part name is filled from connect D's committed d.out; the script refuses until then")
    rows = [("LSTAT", S, "S (realpath, namespace check, own_dir; must already exist)"),
            ("LSTAT", tape, "must already exist (own_dir accepts, never creates)"),
            ("LIST", tape, "exactness before the checks, again before the first unlink, and after (must be empty)")]
    for t in T["tars"]:
        for n in (t["name"], t["part"] or "<stage-5 part name from d.out>"):
            rows.append(("LSTAT", tape + "/" + n, "%s %s: one inode with its pair, nlink 2, size %d" % (TB, t["key"], t["size"])))
        rows.append(("READ", tape + "/" + t["name"], "%s %s: %s of the whole file (O_NOATIME), against %s"
                     % (TB, t["key"], t["algo"], t["source"]["digest"])))
        for n in (t["part"] or "<stage-5 part name from d.out>", t["name"]):
            rows.append(("UNLINK", tape + "/" + n, "%s %s (guarded_unlink: under $S, regular, the checked inode)" % (TB, t["key"])))
    rows.append(("READ", "%s and its stdlib" % py, "launcher RCMD_E (env -i PATH=/usr/bin:/bin LC_ALL=C)"))
    for op, p, src in rows:
        print("E saul %s %s %s" % (op, p, src))


main()
