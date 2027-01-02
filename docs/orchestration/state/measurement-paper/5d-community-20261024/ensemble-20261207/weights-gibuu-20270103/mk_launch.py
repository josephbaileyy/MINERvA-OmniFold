#!/usr/bin/env python3
"""Write submit_remote.sh and connect_wgibuu.sh, or check them.

    python3 -B mk_launch.py --repo <a clone with main> [--check]

submit_remote.sh    submit.tmpl.sh with the package's files and their sums. The programs of the packing and of December's check come from their own folders beside this
                    one and are held to the sums in THEIRS. Programs go as text, constants.json compressed. --check unpacks it again and compares it.
connect_wgibuu.sh   the launcher of weights-check-20261228 that ran on 28 December 2026, with its name, title, output folder and script sums changed."""
import base64
import gzip
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
C = "a4ee6c848154db36e5ea052b1ed25d7e9103d9cc"
MODEL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/weights-check-20261228/connect_wcheck.sh"
MODEL_SHA = "7bcb9f95e95986e44e9bbbb374fc41d33fe9465fa3bfd61da4adb6bba47e7463"
EDGED = ["W", "eavail", "eavail_W", "eavail_q3", "pt", "pt_pz", "pz", "q3", "total"]
MINE = ["gibuu_column.py", "job.sh", "repeat.txt", "row.tsv"]
THEIRS = {"pack_weights.py": ("weights-pack-20261228", "fa4aa2a4dd1392da3cff8ac9df8ddd7250629dfd918375474483727ca7820f27"),
          "check_factors.py": ("weights-check-20261228", "d186948fad2512ab0f16658ec517aa8c4dc3e2a1ec898d10688ed8548858f94d"),
          "check_sums.py": ("weights-check-20261228", "86be325c3605c13cf5e23d66db414e26097a512923aa406a57b9e733841e7cdb"),
          "newbins.py": ("weights-check-20261228", "20cd88c1c7ac7d0e6a78637ba0d11a0472b3045c03a2bb269713526d08873f9c"),
          "ownbins.py": ("weights-check-20261228", "af54d73628f3d8eb57ce39a449cc65dcec7458dd030809ecb7aa9ae80729ea5f"),
          "constants.json": ("weights-check-20261228", "3fcde11480f70e4d6e4e322cb00ebbced76f49e70b78ff6bba3f1133f38ea714")}
EDGES_SHA = "d997db1281b177e7cfb3e059112895d46de9755d3ff3588e745c2ac434da4b92"                              # of the nine lines "<sha256>  comparison/<name>.json"
PACKED = "constants.json"
INPUTS = 7                                          # files that the login step looks for: the repeated run, four runs' weights, and two archives with their results
WHEEL_SHA = "782ff0ac39f455f21fd1c8ebc007328f65f43d56718a89327eec76677ebf238a"
EDITS = [
    (b"The packed per-event weights of version 2, checked as a user would use them", b"GiBUU's column of the packed per-event weights, made again with the corrected starting shape", 1),
    (b"(weights-check-20261228)", b"(weights-gibuu-20270103)", 1),
    (b"by mk_launch.py from weights-pack-20261227's launcher;", b"by mk_launch.py from weights-check-20261228's launcher;", 1),
    (b"/ibu-chi-data/wcheck\n", b"/ibu-chi-data/wgibuu\n", 1),
    (b"connect_wcheck.sh", b"connect_wgibuu.sh", 2),
    (b"^wcheck-", b"^wgibuu-", 1),
    (b"not a wcheck PW name", b"not a wgibuu PW name", 1)]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def package():
    """{name: bytes} of everything that is sent; the files of other folders at their sums."""
    files = {n: (HERE / n).read_bytes() for n in MINE}
    for n, (folder, want) in THEIRS.items():
        files[n] = (HERE.parent / folder / n).read_bytes()
        if sha(files[n]) != want:
            raise SystemExit(f"{folder}/{n} is {sha(files[n])}, not the file of December")
    edges = {f"comparison/{b}.json": (HERE.parent / "weights-check-20261228/comparison" / f"{b}.json").read_bytes() for b in EDGED}
    if sha("".join(f"{sha(b)}  {n}\n" for n, b in sorted(edges.items())).encode()) != EDGES_SHA:
        raise SystemExit("the edges of the nine binnings aren't December's")
    return files | edges


def block(name, data, blob=None):
    """The lines that write one file."""
    mark = "END-OF-" + name.replace("/", "-")
    if name != PACKED:
        text = data.decode("ascii")
        if not text.endswith("\n") or "\r" in text or mark in text.splitlines():
            raise SystemExit(f"{name} can't be sent as text")
        how = f"cat > {name}"
    else:
        text = base64.encodebytes(blob or gzip.compress(data, 9, mtime=0)).decode()
        how = f"base64 -d | gzip -dc > {name}"
    return f"( set -o pipefail; {how} ) <<'{mark}' || stop \"could not write {name}\"\n{text}{mark}\n"


def submit(files, blob=None):
    """The login step, from the template and {name: bytes}. blob: the compressed constants to use, if there are some already."""
    sums = "".join(f"{sha(files[n])}  {n}\n" for n in sorted(files)) + f"{WHEEL_SHA}  h5py.whl\n"
    parts = [block(n, files[n], blob) for n in sorted(files)] + [block("SHA256SUMS", sums.encode())]
    out = (HERE / "submit.tmpl.sh").read_text()
    if out.count("@@FILES@@\n") != 1 or out.count("@@INPUTS@@") != 1:
        raise SystemExit("the template has no place for the files or the number of inputs")
    return out.replace("@@INPUTS@@", str(INPUTS)).replace("@@FILES@@\n", "".join(parts)).encode()


def compressed(script):
    """The compressed constants inside an existing submit_remote.sh."""
    m = re.search(rb"<<'END-OF-constants.json' [^\n]*\n(.*?)END-OF-constants.json\n", script, re.S)
    return base64.decodebytes(m[1]) if m else None


def connect(repo, sub):
    con = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{C}:{MODEL}"], capture_output=True, check=True).stdout
    if sha(con) != MODEL_SHA:
        raise SystemExit("the model launcher is not the one that ran")
    for old, new, n in EDITS:
        if con.count(old) != n:
            raise SystemExit(f"{old!r} occurs {con.count(old)} times, not {n}")
        con = con.replace(old, new)
    for var, body in (("SL_SHA", sub), ("SF_SHA", (HERE / "fetch_remote.sh").read_bytes())):
        con, n = re.subn(rf"\n{var}=[0-9a-f]{{64}}\n".encode(), f"\n{var}={sha(body)}\n".encode(), con)
        if n != 1:
            raise SystemExit(f"{var} occurs {n} times")
    return con


def main(argv):
    check = argv[2:] == ["--check"]
    if not (argv[:1] == ["--repo"] and (check or len(argv) == 2)):
        raise SystemExit("usage: mk_launch.py --repo <clone> [--check]")
    files, blob = package(), None
    if check:
        blob = compressed((HERE / "submit_remote.sh").read_bytes())
        if blob is None or gzip.decompress(blob) != files[PACKED]:
            raise SystemExit("submit_remote.sh carries other constants")
    sub, rc = submit(files, blob), 0
    for name, body in (("submit_remote.sh", sub), ("connect_wgibuu.sh", connect(argv[1], sub))):
        p = HERE / name
        if check:
            same = p.is_file() and p.read_bytes() == body
            rc |= not same
            print("OK" if same else "DIFFERS", name, sha(body))
        else:
            p.write_bytes(body)
            p.chmod(0o755)
            print("wrote", p, sha(body))
    return int(rc)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
