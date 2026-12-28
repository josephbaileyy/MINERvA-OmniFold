#!/usr/bin/env python3
"""Write submit_remote.sh and connect_wcheck.sh, or check them.

    python3 -B mk_launch.py --repo <a clone with main> [--check]

submit_remote.sh   submit.tmpl.sh with the package's files and their sums. Programs go as text, number files in base64, constants.json compressed. --check
                   unpacks it again and compares it, so another version of the compressor doesn't matter.
connect_wcheck.sh  the launcher of weights-pack-20261227, which ran, with its name, title, output folder and script sums changed, and with one argument
                   more. It still sends the h5py wheel after the submit script.
submit takes one argument more: the sha256 of the packing job's SHA256SUMS, as its fetch brought it home. So the GO names the files that are checked."""
import base64
import gzip
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
C = "a195ff125d34afd14b8ee0091c5dfc4c9d9bd537"
MODEL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/weights-pack-20261227/connect_wpack.sh"
MODEL_SHA = "985083731efefc72034269b88e555e027d08613100d296cba5b0d55a7abc8b14"
BINNINGS = ["W", "eavail", "eavail_W", "eavail_q3", "pt", "pt_pz", "pz", "q3", "sixteen", "total"]
TEXT = ["check_factors.py", "check_sums.py", "compare.py", "job.sh", "newbins.py", "ownbins.py"] + [f"comparison/{b}.json" for b in BINNINGS if b != "sixteen"]
DATA = ["constants.json"] + [f"comparison/{b}.npz" for b in BINNINGS]
PACKED = "constants.json"
WHEEL_SHA = "782ff0ac39f455f21fd1c8ebc007328f65f43d56718a89327eec76677ebf238a"
EDITS = [
    (b"The per-event weights of version 2, packed for the release", b"The packed per-event weights of version 2, checked as a user would use them", 1),
    (b"(weights-pack-20261227)", b"(weights-check-20261228)", 1),
    (b"by mk_launch.py from inputs-copy-20261227's launcher; do not hand-edit. Its gates and its step are unchanged; new: the wheel in the snapshot.",
     b"by mk_launch.py from weights-pack-20261227's launcher; do not hand-edit. Its gates and its step are unchanged.", 1),
    (b"fetch prints its logs. The", b"fetch prints its logs (s.err) and sends the results as one tar (s.out). The", 1),
    (b"/ibu-chi-data/wpack\n", b"/ibu-chi-data/wcheck\n", 1),
    (b"connect_wpack.sh", b"connect_wcheck.sh", 2),
    (b"^wpack-", b"^wcheck-", 1),
    (b"<cov2d window token> submit [--check-only]", b"<cov2d window token> submit <sha256 of the packing job's SHA256SUMS> [--check-only]", 1),
    (b"<sha> <token> submit | fetch", b"<sha> <token> submit <sha256 of SHA256SUMS> | fetch", 3),
    (b'submit) [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } ||', b'submit) [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } ||', 1),
    (b"FLAG=${4:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1200\n", b'FLAG=${5:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1200\n          [[ "$4" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: not a sha256 of SHA256SUMS"; exit 2; }\n', 1),
    (b'bash -s submit"', b'bash -s submit $4"', 1),
    (b"not a wpack PW name", b"not a wcheck PW name", 1)]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def block(name, data, blob=None):
    """The lines that write one file."""
    mark = "END-OF-" + name.replace("/", "-")
    if name in TEXT or name == "SHA256SUMS":
        text = data.decode("ascii")
        if not text.endswith("\n") or "\r" in text or mark in text.splitlines():
            raise SystemExit(f"{name} can't be sent as text")
        how = f"cat > {name}"
    else:
        text = base64.encodebytes(data if name != PACKED else blob or gzip.compress(data, 9, mtime=0)).decode()
        how = f"base64 -d | gzip -dc > {name}" if name == PACKED else f"base64 -d > {name}"
    return f"( set -o pipefail; {how} ) <<'{mark}' || stop \"could not write {name}\"\n{text}{mark}\n"


def submit(files, blob=None):
    """The login step, from the template and {name: bytes}. blob: the compressed constants to use, if there are some already."""
    names = sorted(TEXT + DATA)
    sums = "".join(f"{sha(files[n])}  {n}\n" for n in names) + f"{WHEEL_SHA}  h5py.whl\n"
    parts = [block(n, files[n], blob) for n in names] + [block("SHA256SUMS", sums.encode())]
    out = (HERE / "submit.tmpl.sh").read_text()
    if out.count("@@FILES@@\n") != 1:
        raise SystemExit("the template has no place for the files")
    return out.replace("@@FILES@@\n", "".join(parts)).encode()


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
    files, blob = {n: (HERE / n).read_bytes() for n in TEXT + DATA}, None
    if check:
        blob = compressed((HERE / "submit_remote.sh").read_bytes())
        if blob is None or gzip.decompress(blob) != files[PACKED]:
            raise SystemExit("submit_remote.sh carries other constants")
    sub, rc = submit(files, blob), 0
    for name, body in (("submit_remote.sh", sub), ("connect_wcheck.sh", connect(argv[1], sub))):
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
