#!/usr/bin/env python3
"""Write connect_wplace.sh, or check it: python3 -B mk_launch.py --repo <a clone with main> [--check]

It is the launcher of weights-pack-20261227, which ran, with its name, title, output folder, modes and script sums changed. That one sends a fixed wheel after the submit
script; this one sends the tar of the files to place, held to the sha256 that stands in the signed line."""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
C = "8d188cfdc0b68230eca8d2eaae4cbe65cb7b196b"
MODEL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/weights-pack-20261227/connect_wpack.sh"
MODEL_SHA = "985083731efefc72034269b88e555e027d08613100d296cba5b0d55a7abc8b14"
USE = b"<sha> <token> place <sha256 of the tar> | look [--check-only]"
EDITS = [
    (b"The per-event weights of version 2, packed for the release", b"The files of the weights upload, placed at NERSC for the person who starts it", 1),
    (b"(weights-pack-20261227)", b"(weights-place-20261228)", 1),
    (b"by mk_launch.py from inputs-copy-20261227's launcher; do not hand-edit. Its gates and its step are unchanged; new: the wheel in the snapshot.",
     b"by mk_launch.py from weights-pack-20261227's launcher; do not hand-edit. Its gates and its step are unchanged; the tar takes the wheel's place.", 1),
    (b"<cov2d window token> submit [--check-only]", b"<cov2d window token> place <sha256 of the tar> [--check-only]", 1),
    (b"<cov2d window token> fetch <PW name> [--check-only]", b"<cov2d window token> look [--check-only]", 1),
    (b"# submit makes one new PW on scratch, writes the package's files there and submits ONE CPU job on m5425; fetch prints its logs. The\n",
     b"# place puts the tar's files into the upload's folder in the home directory; look prints the upload's state and log. Neither submits a job or starts a transfer. The\n", 1),
    (b"after submit's script comes the h5py wheel, held to its own;", b"after place's script comes the tar, held to the sha256 of the command line;", 1),
    (b"/ibu-chi-data/wpack\n", b"/ibu-chi-data/wplace\n", 1),
    (b"connect_wpack.sh", b"connect_wplace.sh", 2),
    (b"WHEEL=/Users/josephbailey/ibu-chi-data/wpack-sent/h5py-3.13.0-cp311-cp311-manylinux_2_17_x86_64.manylinux2014_x86_64.whl\nWHEEL_SHA=782ff0ac39f455f21fd1c8ebc007328f65f43d56718a89327eec76677ebf238a\n",
     b"TARS=/Users/josephbailey/ibu-chi-data/wplace-sent\n", 1),
    (b"SL=$HERE/submit_remote.sh\nSF=$HERE/fetch_remote.sh\n", b"SL=$HERE/place_remote.sh\nSF=$HERE/look_remote.sh\n", 1),
    (b"<sha> <token> submit | fetch <PW name> [--check-only]", USE, 3),
    (b'  submit) [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } ||', b'  place)  [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } ||', 1),
    (b"          FLAG=${4:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1200\n",
     b'          FLAG=${5:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1200\n          [[ "$4" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: not a sha256 of a tar"; exit 2; }\n          TAR=$TARS/$4.tar; TAR_SHA=$4\n', 1),
    (b'bash -s submit"', b'bash -s place $4"', 1),
    (b'  fetch)  [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } ||', b'  look)   [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } ||', 1),
    (b'          PWN=$4; FLAG=${5:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200\n          [[ "$PWN" =~ ^wpack-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a wpack PW name"; exit 2; }\n',
     b'          FLAG=${4:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200\n', 1),
    (b'bash -s fetch $PWN"', b'bash -s look"', 1),
    (b'[ "$MODE" = submit ] && {   # the h5py wheel follows the script on stdin\n  cat -- "$WHEEL" >> "$SNAP" || { echo "REFUSED: cannot copy $WHEEL"; exit 3; }',
     b'[ "$MODE" = place ] && {   # the tar follows the script on stdin\n  cat -- "$TAR" >> "$SNAP" || { echo "REFUSED: cannot copy $TAR"; exit 3; }', 1),
    (b'cannot hash the snapshot of the wheel"', b'cannot hash the snapshot of the tar"', 1),
    (b'[ "${w%% *}" = "$WHEEL_SHA" ] || { echo "REFUSED: $WHEEL is ${w%% *}, not the pinned $WHEEL_SHA"; exit 3; }', b'[ "${w%% *}" = "$TAR_SHA" ] || { echo "REFUSED: $TAR is ${w%% *}"; exit 3; }', 1)]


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
    for word in (b"WHEEL", b"wpack-", b"PWN", b"submit)", b"fetch)"):
        if word in con:
            raise SystemExit(f"{word!r} is left over")
    for var, name in (("SL_SHA", "place_remote.sh"), ("SF_SHA", "look_remote.sh")):
        con, n = re.subn(rf"\n{var}=[0-9a-f]{{64}}\n".encode(), f"\n{var}={sha((HERE / name).read_bytes())}\n".encode(), con)
        if n != 1:
            raise SystemExit(f"{var} occurs {n} times")
    return con


def main(argv):
    check = argv[2:] == ["--check"]
    if not (argv[:1] == ["--repo"] and (check or len(argv) == 2)):
        raise SystemExit("usage: mk_launch.py --repo <clone> [--check]")
    p, body = HERE / "connect_wplace.sh", connect(argv[1])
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
