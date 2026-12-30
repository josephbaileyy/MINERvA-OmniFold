#!/usr/bin/env python3
"""Write submit_remote.sh and connect_inttypes.sh, or check them: python3 -B mk_launch.py --repo <a clone with main> [--check]

submit_remote.sh      submit.tmpl.sh with the package's four files and their sums; regions.npz in base64
connect_inttypes.sh   the launcher of inputs-copy-20261227, which ran, with its name, title, output folder and script sums changed, and the mode submit in place of
                      first and repeat"""
import base64
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
C = "b6956bcf0bdde5e26b04728e426a4125bf09c76e"
MODEL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-copy-20261227/connect_incopy.sh"
MODEL_SHA = "33b321175748832c60e405ec997442fac37a897f31ba048c265494bee909eab5"
SENT = ["int_types.py", "job.sh", "regions.npz", "s1.sha256"]
EDITS = [
    (b"The copy of version 2's 62 input files", b"The interaction types of the simulated signal in the sixteen regions", 1),
    (b"(inputs-copy-20261227)", b"(interaction-types-20261228)", 1),
    (b"by mk_launch.py from small139's launcher; do not hand-edit. One gate more: the hub's NERSC-STOP file.",
     b"by mk_launch.py from inputs-copy-20261227's launcher; do not hand-edit. Its gates, snapshot and step are unchanged.", 1),
    (b"<cov2d window token> first|repeat [--check-only]", b"<cov2d window token> submit [--check-only]", 1),
    (b"first and repeat make one new PW on scratch, write the package's files there and submit ONE xfer job on m3246; fetch prints its logs. The",
     b"submit makes one new PW on scratch, writes the package's files there and submits ONE small job on m5425; fetch prints its logs and its table. The", 1),
    (b"/ens-build-data/incopy\n", b"/ibu-chi-data/inttypes\n", 1),
    (b"<sha> <token> first | repeat | fetch", b"<sha> <token> submit | fetch", 3),
    (b"\n  first|repeat) [", b"\n  submit) [", 1),
    (b'bash -s $MODE"', b'bash -s submit"', 1),
    (b"not a incopy PW name", b"not an inttypes PW name", 1),
    (b"incopy", b"inttypes", 3)]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def submit(files):
    """The login step, from the template and {name: bytes} of the four files."""
    parts = []
    for n in [*SENT, "SHA256SUMS"]:
        b = files[n] if n in files else "".join(f"{sha(files[x])}  {x}\n" for x in SENT).encode()
        text, how, mark = base64.encodebytes(b).decode() if n.endswith(".npz") else b.decode("ascii"), "base64 -d" if n.endswith(".npz") else "cat", "END-OF-" + n
        if not text.endswith("\n") or "\r" in text or mark in text.splitlines():
            raise SystemExit(f"{n} can't be sent as text")
        parts.append(f"{how} > {n} <<'{mark}' || stop \"could not write {n}\"\n{text}{mark}\n")
    out = (HERE / "submit.tmpl.sh").read_text()
    if out.count("@@FILES@@\n") != 1:
        raise SystemExit("the template has no place for the files")
    return out.replace("@@FILES@@\n", "".join(parts)).encode()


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
    sub, rc = submit({n: (HERE / n).read_bytes() for n in SENT}), 0
    for name, body in (("submit_remote.sh", sub), ("connect_inttypes.sh", connect(argv[1], sub))):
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
