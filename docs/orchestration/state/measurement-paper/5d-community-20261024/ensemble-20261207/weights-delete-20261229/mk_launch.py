#!/usr/bin/env python3
"""Write connect_wdelete.sh, or check it: python3 -B mk_launch.py --repo <a clone with main> [--check]

It is the launcher of weights-place-20261228, which ran, with its name, title and output folder changed. Its mode `look`, which sends one script and nothing after it,
becomes `delete`; its other mode, with the tar, is taken out."""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
C = "8e0681208a649c7e0b7b165c57f368ea48ceb1ad"
MODEL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/weights-place-20261228/connect_wplace.sh"
MODEL_SHA = "1609571720840b70ba85cf7eab89d47cf6bca24e87387ef85db6a5af53cec51e"
USE = b"<sha> <token> place <sha256 of the tar> | look [--check-only]"
EDITS = [
    (b"The files of the weights upload, placed at NERSC for the person who starts it", b"The first try's packed weights, deleted at NERSC", 1),
    (b"(weights-place-20261228)", b"(weights-delete-20261229)", 1),
    (b"by mk_launch.py from weights-pack-20261227's launcher; do not hand-edit. Its gates and its step are unchanged; the tar takes the wheel's place.",
     b"by mk_launch.py from weights-place-20261228's launcher; do not hand-edit. Its gates and its step are unchanged; its mode with a tar is taken out.", 1),
    (b"#   connect_wplace.sh <sha256 of this file named in the GO> <cov2d window token> place <sha256 of the tar> [--check-only]\n", b"", 1),
    (b"<cov2d window token> look [--check-only]\n", b"<cov2d window token> delete [--check-only]\n", 1),
    (b"# place puts the tar's files into the upload's folder in the home directory; look prints the upload's state and log. Neither submits a job or starts a transfer. The\n",
     b"# delete removes the 118 files of one folder by their names, after its checks, and then the empty folder. It submits no job. The\n", 1),
    (b"; after place's script comes the tar, held to the sha256 of the command line; nothing else is sent.", b"; nothing else is sent.", 1),
    (b"/ibu-chi-data/wplace\n", b"/ibu-chi-data/wdelete\n", 1),
    (b"connect_wplace.sh", b"connect_wdelete.sh", 1),
    (b"TARS=/Users/josephbailey/ibu-chi-data/wplace-sent\n", b"", 1),
    (b"SL=$HERE/place_remote.sh\nSF=$HERE/look_remote.sh\n", b"SF=$HERE/delete_remote.sh\n", 1),
    (USE, b"<sha> <token> delete [--check-only]", 3),
    (b"  look)   [", b"  delete) [", 1),
    (b'bash -s look"', b'bash -s delete"', 1)]
CUTS = [(rb"\nSL_SHA=[0-9a-f]{64}(?=\n)", b""), (rb'\n  place\)  \[.*?;;(?=\n  delete\) )', b""), (rb'\n\[ "\$MODE" = place \] && \{.*?\n\}(?=\n)', b"")]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def connect(repo):
    con = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{C}:{MODEL}"], capture_output=True, check=True).stdout
    if sha(con) != MODEL_SHA:
        raise SystemExit("the model launcher is not the one that ran")
    for old, new, n in EDITS:
        if con.count(old) != n:
            raise SystemExit(f"{old!r} occurs {con.count(old)} times, not {n}")
        con = con.replace(old, new)
    for pat, new in [*CUTS, (rb"\nSF_SHA=[0-9a-f]{64}(?=\n)", f"\nSF_SHA={sha((HERE / 'delete_remote.sh').read_bytes())}".encode())]:
        con, n = re.subn(pat, new, con, flags=re.S)
        if n != 1:
            raise SystemExit(f"{pat!r} occurs {n} times")
    for word in (b"TAR=", b"TAR_SHA", b"TARS", b"wplace", b"-s look", b"look)", b"look_", b"$SL", b"= place", b"place)"):
        if word in con:
            raise SystemExit(f"{word!r} is left over")
    return con


def main(argv):
    check = argv[2:] == ["--check"]
    if not (argv[:1] == ["--repo"] and (check or len(argv) == 2)):
        raise SystemExit("usage: mk_launch.py --repo <clone> [--check]")
    p, body = HERE / "connect_wdelete.sh", connect(argv[1])
    if check:
        same = p.is_file() and p.read_bytes() == body
        print("OK" if same else "DIFFERS", p.name, sha(body))
        return int(not same)
    p.write_bytes(body)
    p.chmod(0o755)
    print("wrote", p, sha(body))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
