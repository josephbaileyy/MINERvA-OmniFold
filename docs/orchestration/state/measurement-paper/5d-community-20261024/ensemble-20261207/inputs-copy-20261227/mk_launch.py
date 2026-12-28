#!/usr/bin/env python3
"""Write submit_remote.sh and connect_incopy.sh, or check them.

    python3 -B mk_launch.py --repo <a clone with main> [--check]
    python3 -B mk_launch.py --repo <a clone with main> --list <another files.tsv> --out <a new folder>     (for a closed box with made-up files)

submit_remote.sh    submit.tmpl.sh with the package's four files as text, their sums and the number of tests
connect_incopy.sh   small139-20261222's launcher with its name, title, output folder and script digests changed, the modes first and repeat in place
                    of submit, and the hub's NERSC-STOP file as one gate more"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
C = "7f28348becb927811c1c7bc491997f1f6d0afd59"
SMALL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/small139-20261222/connect_small139.sh"
SMALL_SHA = "7286b2782bda7c112e50ecdb91d30291c40bc5f6a5c8d1ebee12719a6df3d1fe"  # the bytes that submitted small139
SENT = ["copy_inputs.py", "files.tsv", "job.sh", "test_copy_inputs.py"]
EDITS = [
    (b"The rounding repeats and the closure runs at 139.57 MeV", b"The copy of version 2's 62 input files", 1),
    (b"(small139-20261222)", b"(inputs-copy-20261227)", 1),
    (b"submit makes one new PW, writes the package's files there, makes one sparse clone and submits ONE CPU job on m5425; fetch prints its logs. The",
     b"first and repeat make one new PW on scratch, write the package's files there and submit ONE xfer job on m3246; fetch prints its logs. The", 1),
    (b"<cov2d window token> submit [--check-only]", b"<cov2d window token> first|repeat [--check-only]", 1),
    (b"/ibu-chi-data/small139\n", b"/ens-build-data/incopy\n", 1),
    (b"REPOROOT=$HERE/../../../../../../..\n", b"REPOROOT=$HERE/../../../../../../..\nSTOPFILE=/home/agent/director-tools/hub/NERSC-STOP\n", 1),
    (b"<sha> <token> submit | fetch", b"<sha> <token> first | repeat | fetch", 3),
    (b"\n  submit) [", b"\n  first|repeat) [", 1),
    (b'bash -s submit"', b'bash -s $MODE"', 1),
    (b"small139", b"incopy", None),
    (b"by mk_incopy.py from arrays-a's connect_arrays_a.sh; do not hand-edit. Its gates, snapshot and step are unchanged.",
     b"by mk_launch.py from small139's launcher; do not hand-edit. One gate more: the hub's NERSC-STOP file.", 1)]
GATE = b'[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK"'
STOPGATE = b'[ ! -e "$STOPFILE" ] && [ ! -L "$STOPFILE" ] || { echo "REFUSED: $STOPFILE is there: no new NERSC step"; exit 3; }\n'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def submit(files):
    """The login step, from the template and {name: bytes} of the four files."""
    files = {**files, "SHA256SUMS": "".join(f"{sha(files[n])}  {n}\n" for n in SENT).encode()}
    parts = []
    for n in [*SENT, "SHA256SUMS"]:
        text, mark = files[n].decode("ascii"), "END-OF-" + n
        if not text.endswith("\n") or "\r" in text or mark in text.splitlines():
            raise SystemExit(f"{n} can't be sent as text")
        parts.append(f"cat > {n} <<'{mark}' || stop \"could not write {n}\"\n{text}{mark}\n")
    out = (HERE / "submit.tmpl.sh").read_text()
    tests = str(len(re.findall(r"\n    def test_", files["test_copy_inputs.py"].decode())))
    for a, b in (("@@NTESTS@@", tests), ("@@FILES@@\n", "".join(parts))):
        if out.count(a) != 1:
            raise SystemExit(f"{a} occurs {out.count(a)} times in the template")
        out = out.replace(a, b)
    return out.encode()


def connect(repo, sub):
    con = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{C}:{SMALL}"], capture_output=True, check=True).stdout
    if sha(con) != SMALL_SHA:
        raise SystemExit("small139's launcher is not the one that ran")
    for old, new, n in EDITS:
        if n is not None and con.count(old) != n:
            raise SystemExit(f"{old!r} occurs {con.count(old)} times, not {n}")
        con = con.replace(old, new)
    if con.count(GATE) != 1:
        raise SystemExit("the window's gate is not where it was")
    con = con.replace(GATE, STOPGATE + GATE)
    for var, body in (("SL_SHA", sub), ("SF_SHA", (HERE / "fetch_remote.sh").read_bytes())):
        con, n = re.subn(rf"\n{var}=[0-9a-f]{{64}}\n".encode(), f"\n{var}={sha(body)}\n".encode(), con)
        if n != 1:
            raise SystemExit(f"{var} occurs {n} times")
    return con


def main(argv):
    opts = dict(zip(argv[::2], argv[1::2]))
    check = argv[2:] == ["--check"]
    if not (argv[:1] == ["--repo"] and (check or (len(argv) == 2) or (len(argv) == 6 and set(opts) == {"--repo", "--list", "--out"}))):
        raise SystemExit("usage: mk_launch.py --repo <clone> [--check | --list <files.tsv> --out <new folder>]")
    files, out = {n: (HERE / n).read_bytes() for n in SENT}, HERE
    if len(argv) == 6:
        files["files.tsv"], out = Path(opts["--list"]).read_bytes(), Path(opts["--out"])
        out.mkdir()
        (out / "fetch_remote.sh").write_bytes((HERE / "fetch_remote.sh").read_bytes())
    sub = submit(files)
    rc = 0
    for name, body in (("submit_remote.sh", sub), ("connect_incopy.sh", connect(argv[1], sub))):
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
