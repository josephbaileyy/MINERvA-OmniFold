#!/bin/bash
# Sends four small calibration files of MINERvA home, read-only: sent on stdin by connect_calib4.sh as `bash -s calib4`.
# They lie in MINERvA's public parameter archive (2.6 GB), which data-survey-20261022 fetched and only listed. First the archive: a regular file, no link,
# with the recorded size; if it's missing or has another size, the step stops there and reads nothing. Then ONE pass through it: the sha256 of the whole
# archive, and the four files into memory. Only if that sha256 is the recorded one and each file is there once with its recorded size does stdout get one
# tar with the four files; otherwise it stays empty. The log goes to stderr: names, sizes and sums, no content.
# It writes, submits, unpacks and deletes nothing on NERSC. The read is O_NOATIME, so the access time stays as it was.
# Exit 0: sent; 3: a check failed; 2: usage.
[ "$#" -eq 1 ] && [ "$1" = calib4 ] || { echo "STOP usage" >&2; exit 2; }
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
[ -x "$PY" ] || { echo "STOP no $PY; nothing sent" >&2; exit 3; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) set=$1" >&2
"$PY" -I -S -B - <<'@@END'
import hashlib
import io
import os
import stat
import sys
import tarfile
import time

F = "/pscratch/sd/j/josephrb/data-survey-20261022/FluxAndReweightFiles_Tarred_Feb_20_2026_1145_FNALTime.tgz"
SIZE = 2596125261
SHA = "aa75e6296d1baf58d31ee507b54388ada8bf7ba9ea9bf0ee7c1f4225457d77ca"
FOLDER = "MParamFiles/data/Calibrations/energy_calib/"
WANT = {"PolyLineWeightCalorimeterConstantsBySubdet_DATA.txt": 627, "PolyLineWeightCalorimeterConstantsBySubdet_MC.txt": 631,
        "EMTunings.txt": 510, "CCNueCalorimetryTunning.txt": 406}


def say(text):
    print(text, file=sys.stderr, flush=True)


def stop(text):
    say(f"STOP {text}; nothing sent; end={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} rc=3")
    sys.exit(3)


class Hashed:
    """The archive as a stream: every byte that is read is counted and hashed."""

    def __init__(self, fd):
        self.fd, self.sum, self.n = fd, hashlib.sha256(), 0

    def read(self, size=1 << 22):
        b = os.read(self.fd, size)
        self.sum.update(b)
        self.n += len(b)
        return b


def main():
    try:
        st = os.lstat(F)
    except FileNotFoundError:
        stop("the archive is missing")
    if not stat.S_ISREG(st.st_mode):
        stop("the archive is not a regular file")
    say(f"SIZE {st.st_size}")
    if st.st_size != SIZE:
        stop(f"the archive has {st.st_size} bytes, not {SIZE}")
    src = Hashed(os.open(F, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME))
    got = {}
    with tarfile.open(fileobj=src, mode="r|gz", bufsize=1 << 20) as tar:
        for m in tar:
            name = m.name[2:] if m.name.startswith("./") else m.name
            if name.startswith(FOLDER) and name[len(FOLDER):] in WANT:
                short = name[len(FOLDER):]
                if short in got or not m.isreg() or m.size != WANT[short]:
                    stop(f"{short}: there twice, not a regular file, or {m.size} bytes, not {WANT[short]}")
                got[short] = tar.extractfile(m).read()
    while src.read():
        pass
    if (src.n, src.sum.hexdigest()) != (SIZE, SHA):
        stop(f"read {src.n} bytes with sha256 {src.sum.hexdigest()}, not {SIZE} with {SHA}")
    say(f"OK archive {SHA}")
    if set(got) != set(WANT):
        stop(f"not in the archive: {sorted(set(WANT) - set(got))}")
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name in WANT:
            info = tarfile.TarInfo(name)
            info.size = len(got[name])
            tar.addfile(info, io.BytesIO(got[name]))
            say(f"OK {hashlib.sha256(got[name]).hexdigest()} {len(got[name])} {name}")
    sys.stdout.buffer.write(out.getvalue())
    sys.stdout.buffer.flush()
    say(f"end={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} files={len(got)} rc=0")


try:
    main()
except Exception as e:                    # a damaged archive, a failed read: stop with its name, not with a traceback
    stop(f"{type(e).__name__}: {e}")
@@END
