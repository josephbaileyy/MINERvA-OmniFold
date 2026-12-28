#!/usr/bin/env python3
"""Write submit_remote.sh and connect_wpack.sh, or check them.

    python3 -B mk_launch.py --repo <a clone with main> [--check]
    python3 -B mk_launch.py --repo <a clone with main> --made-up <a folder with the four data files> --out <a new folder>     (for a closed box)

submit_remote.sh   submit.tmpl.sh with the package's files, their sums and the number of tests. Programs go as text, the data files in base64,
                   the list compressed. --check unpacks the list again and compares it, so another version of the compressor doesn't matter.
connect_wpack.sh   the launcher that ran for inputs-copy-20261227, with its name, title, output folder, mode, and script sums changed. New: in the mode submit
                   the h5py wheel follows the script on stdin. It lies outside git (4.5 MB) and is held to its sha256 here and again at NERSC."""
import base64
import gzip
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
C = "65ef6cd241e02d24f9928e60a4c19158b06f6232"
MODEL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-copy-20261227/connect_incopy.sh"
MODEL_SHA = "33b321175748832c60e405ec997442fac37a897f31ba048c265494bee909eab5"
TEXT = ["job.sh", "made_up.py", "newbins.py", "pack_weights.py", "test_pack.py"]
DATA = ["central-table.txt", "edges.npz", "list.tsv", "minos-0.npy", "minos-1.npy"]
WHEEL_SHA = "782ff0ac39f455f21fd1c8ebc007328f65f43d56718a89327eec76677ebf238a"
SENT_WHEEL = b'''[ "$MODE" = submit ] && {   # the h5py wheel follows the script on stdin
  cat -- "$WHEEL" >> "$SNAP" || { echo "REFUSED: cannot copy $WHEEL"; exit 3; }
  w=$(tail -c "+$(( $(wc -c < "$SCRIPT") + 1 ))" "$SNAP" | shasum -a 256) || { echo "REFUSED: cannot hash the snapshot of the wheel"; exit 3; }
  [ "${w%% *}" = "$WHEEL_SHA" ] || { echo "REFUSED: $WHEEL is ${w%% *}, not the pinned $WHEEL_SHA"; exit 3; }
}
'''
EDITS = [
    (b"The copy of version 2's 62 input files", b"The per-event weights of version 2, packed for the release", 1),
    (b"(inputs-copy-20261227)", b"(weights-pack-20261227)", 1),
    (b"by mk_launch.py from small139's launcher; do not hand-edit. One gate more: the hub's NERSC-STOP file.",
     b"by mk_launch.py from inputs-copy-20261227's launcher; do not hand-edit. Its gates and its step are unchanged; new: the wheel in the snapshot.", 1),
    (b"/hub/NERSC-STOP\n", b"/hub/NERSC-STOP\nWHEEL=/Users/josephbailey/ibu-chi-data/wpack-sent/h5py-3.13.0-cp311-cp311-manylinux_2_17_x86_64.manylinux2014_x86_64.whl\nWHEEL_SHA=" + WHEEL_SHA.encode() + b"\n", 1),
    (b'snapcheck "$SCRIPT" "$SNAP" "$PIN" || exit 3\n', b'snapcheck "$SCRIPT" "$SNAP" "$PIN" || exit 3\n' + SENT_WHEEL, 1),
    (b"script goes on stdin as the private snapshot whose bytes were hashed against its pin; nothing else is sent.",
     b"script goes on stdin as the private snapshot whose bytes were hashed against its pin; after submit's script comes the h5py wheel, held to its own; nothing else is sent.", 1),
    (b"first and repeat make one new PW on scratch, write the package's files there and submit ONE xfer job on m3246; fetch prints its logs. The",
     b"submit makes one new PW on scratch, writes the package's files there and submits ONE CPU job on m5425; fetch prints its logs. The", 1),
    (b"<cov2d window token> first|repeat [--check-only]", b"<cov2d window token> submit [--check-only]", 1),
    (b"/ens-build-data/incopy\n", b"/ibu-chi-data/wpack\n", 1),
    (b"<sha> <token> first | repeat | fetch", b"<sha> <token> submit | fetch", 3),
    (b"\n  first|repeat) [", b"\n  submit) [", 1),
    (b'bash -s $MODE"', b'bash -s submit"', 1),
    (b"incopy", b"wpack", None)]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def block(name, blob=None, data=None):
    """The lines that write one file."""
    mark = "END-OF-" + name
    if name in TEXT or name == "SHA256SUMS":
        text = data.decode("ascii")
        if not text.endswith("\n") or "\r" in text or mark in text.splitlines():
            raise SystemExit(f"{name} can't be sent as text")
        how = f"cat > {name}"
    else:
        packed = blob if blob is not None else gzip.compress(data, 9, mtime=0) if name == "list.tsv" else data
        text = base64.encodebytes(packed).decode()
        how = f"base64 -d | gzip -dc > {name}" if name == "list.tsv" else f"base64 -d > {name}"
    return f"( set -o pipefail; {how} ) <<'{mark}' || stop \"could not write {name}\"\n{text}{mark}\n"


def submit(files, blob=None):
    """The login step, from the template and {name: bytes}. blob: the compressed list to use, if there is one already."""
    names = sorted(TEXT + DATA)
    sums = "".join(f"{sha(files[n])}  {n}\n" for n in names) + f"{WHEEL_SHA}  h5py.whl\n"
    parts = [block(n, blob if n == "list.tsv" else None, files[n]) for n in names] + [block("SHA256SUMS", None, sums.encode())]
    out = (HERE / "submit.tmpl.sh").read_text()
    tests = str(len(re.findall(r"\n    def test_", files["test_pack.py"].decode())))
    for a, b in (("@@NTESTS@@", tests), ("@@FILES@@\n", "".join(parts))):
        if out.count(a) != 1:
            raise SystemExit(f"{a} occurs {out.count(a)} times in the template")
        out = out.replace(a, b)
    return out.encode()


def compressed_list(script):
    """The compressed list inside an existing submit_remote.sh, if it unpacks to list.tsv."""
    m = re.search(rb"<<'END-OF-list.tsv' [^\n]*\n(.*?)END-OF-list.tsv\n", script, re.S)
    return base64.decodebytes(m[1]) if m else None


def connect(repo, sub):
    con = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{C}:{MODEL}"], capture_output=True, check=True).stdout
    if sha(con) != MODEL_SHA:
        raise SystemExit("the model launcher is not the one that ran")
    for old, new, n in EDITS:
        if n is not None and con.count(old) != n:
            raise SystemExit(f"{old!r} occurs {con.count(old)} times, not {n}")
        con = con.replace(old, new)
    for var, body in (("SL_SHA", sub), ("SF_SHA", (HERE / "fetch_remote.sh").read_bytes())):
        con, n = re.subn(rf"\n{var}=[0-9a-f]{{64}}\n".encode(), f"\n{var}={sha(body)}\n".encode(), con)
        if n != 1:
            raise SystemExit(f"{var} occurs {n} times")
    return con


def main(argv):
    opts = dict(zip(argv[::2], argv[1::2]))
    check = argv[2:] == ["--check"]
    if not (argv[:1] == ["--repo"] and (check or len(argv) == 2 or (len(argv) == 6 and set(opts) == {"--repo", "--made-up", "--out"}))):
        raise SystemExit("usage: mk_launch.py --repo <clone> [--check | --made-up <folder> --out <new folder>]")
    files, out, blob = {n: (HERE / n).read_bytes() for n in TEXT + DATA}, HERE, None
    if len(argv) == 6:
        files |= {n: (Path(opts["--made-up"]) / n).read_bytes() for n in DATA}
        out = Path(opts["--out"])
        out.mkdir()
        (out / "fetch_remote.sh").write_bytes((HERE / "fetch_remote.sh").read_bytes())
    if check:
        blob = compressed_list((HERE / "submit_remote.sh").read_bytes())
        if blob is None or gzip.decompress(blob) != files["list.tsv"]:
            raise SystemExit("submit_remote.sh carries another list")
    sub, rc = submit(files, blob), 0
    for name, body in (("submit_remote.sh", sub), ("connect_wpack.sh", connect(argv[1], sub))):
        p = out / name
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
