"""The flux addendum's read, write, list and HPSS set for cov2d's fence, one line per path, in the merged package's
shape:  <connect> <host> <op: READ|LSTAT|LIST|WRITE|HPSS-GET> <exact path or HPSS path> <source of the path>
generated from tables/flux-table.json and the launcher's RCMD_D (no other input). The connect is "D" (this package
has one). Run: python3 -I make_fence_paths.py > fence-paths.txt   (the test checks the file is current)"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
T = json.load(open(os.path.join(HERE, "tables", "flux-table.json")))
S = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
TB = "tables/flux-table.json"


def rcmd():
    src = open(os.path.join(HERE, "connect_ensemble_flux_addendum.sh")).read()
    py = re.search(r"^PY_L=(\S+)$", src, re.M).group(1)
    return re.search(r'^RCMD_D="(.*)"$', src, re.M).group(1).replace("$PY_L", py)


def main():
    tar, mem = T["tar"], T["member"]
    local = S + "/.tape/" + os.path.basename(tar["hpss"])
    py = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
    print("# remote command, exactly as connect_ensemble_flux_addendum.sh sends it (the script is on stdin):")
    print("#   D saul.nersc.gov %s" % rcmd())
    print("# lookup-only ancestors (lstat/realpath by path, never listed): every proper ancestor of each path below")
    print("# no CFS path, no protected path and no original (%s) is opened, listed or lstat'ed" % mem["orig"])
    rows = [
        ("LSTAT", S, "S (realpath, namespace check; must already exist)"),
        ("LSTAT", S + "/.tape", "must already exist (own_dir accepts, never creates)"),
        ("LSTAT", S + "/.partial", "must already exist (own_dir accepts, never creates)"),
        ("WRITE", S + "/inputs-flux", "own_dir: mkdir 0750 if absent (the new sibling directory)"),
        ("HPSS-GET", tar["hpss"], "%s tar (size %d, sha256 %s; %s)" % (TB, tar["size"], tar["sha256"], tar["source"])),
        ("WRITE", local + ".part.<host>.<pid>", "hsi get target (checked absent first; never unlinked)"),
        ("WRITE", local, "os.link of the size-checked part"),
        ("READ", local, "the whole-tar sha256 (rehash), then tarfile: every member header listed"),
        ("READ", "tar:stage5 member " + mem["member"], "%s member (size %d, sha256 %s)" % (TB, mem["size"], mem["sha256"])),
        ("WRITE", S + "/.partial/" + os.path.basename(mem["dest"]) + ".<host>.<pid>", "O_EXCL partial (unlinked by inode after the link)"),
        ("READ", S + "/.partial/" + os.path.basename(mem["dest"]) + ".<host>.<pid>", "re-hash of the partial"),
        ("WRITE", mem["dest"], "%s member dest (via $S/.partial, os.link; never replaced)" % TB),
        ("READ", mem["dest"], "receipt: measure() with O_NOATIME (and the resume re-hash)"),
        ("LIST", S + "/inputs-flux", "exactness (own directory; one name)"),
        ("READ", "/usr/bin/hsi; %s and its stdlib; /global/homes/j/josephrb dotfiles and the hsi token (~/.netrc)" % py,
         "launcher RCMD_D (login environment, as the merged RCMD_B)"),
    ]
    for op, p, src in rows:
        print("D saul %s %s %s" % (op, p, src))


main()
