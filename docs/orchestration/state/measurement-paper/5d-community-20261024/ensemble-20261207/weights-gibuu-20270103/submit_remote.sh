#!/bin/bash
# GiBUU's column of the packed weights, made again: the login step, sent on stdin as `bash -s submit <sha256 of the packing job's SHA256SUMS>`. submit_remote.sh is written by mk_launch.py
# from submit.tmpl.sh and carries the package's files; constants.json is compressed. There is no clone and no download. The h5py wheel (4.5 MB) follows this script
# on stdin: the braces make bash read the whole script first, and then the script reads the wheel. Nothing is installed.
# In order: the queue against the fence, cov2d's jobs, the m5425 balance, the room in the project space and on scratch, that the packing job's folder is there with the
# checksums that came home and that the new folder isn't there, all before the first write; one new run folder with the files, each checked against its sum; every
# input is there; ONE held job (weights_gibuu, one CPU node), read back, then released. It opens no packed file and writes nothing in the project space.
# Any failure from sbatch on cancels that job, by name if sbatch gave no number.
{
P=/pscratch/sd/j/josephrb
STORE=/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228
NEW=/global/cfs/cdirs/m3246/josephrb/unbinned-weights-gibuu-20270103
WHEEL_BYTES=4509058
J=weights_gibuu; ACC=m5425; TL=04:00:00; NODE_H=4
NEED_KIB=2097152; NEED_INODES=300                  # 2 GiB, 300 files and links on scratch; it writes about 0.6 GB in about 200
MAX_KIB=19756849561; MAX_INODES=9200000            # the director's limits on scratch, this run included
CFS_GB=5121; CFS_FILES=750010                      # free in the project space before: 1 GB for this job, and 5,120 GB and 750,000 files stay free
FENCE="cov2d weights_pack weights_check weights_gibuu"
umask 077
[ "$#" -eq 2 ] && [ "$1" = submit ] && [[ $2 =~ ^[0-9a-f]{64}$ ]] || { echo "STOP usage: submit <sha256 of SHA256SUMS>"; exit 2; }
STORE_SUMS=$2
JOB=; SENT=
stop() { trap '' PIPE TERM INT HUP
  if [ -n "$JOB" ]; then timeout 20 scancel "$JOB" && echo "cancelled $JOB" || echo "CANCEL FAILED $JOB: tell cov2d and the director"
  elif [ -n "$SENT" ]; then   # sbatch was called and gave no job number, but the job may exist
    timeout 20 scancel -u josephrb -n "$J" && echo "cancelled any job named $J; look for one before anything else" \
      || echo "CANCEL FAILED by name $J: tell cov2d and the director"; fi
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
trap 'stop signal' TERM INT HUP PIPE
for v in $(compgen -e); do case "$v" in
  SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) stop "Slurm input variable $v in the login environment" ;;
  SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_CLUSTERS|SLURM_TIME_FORMAT|PYTHON*|OMP_*|MKL_*|OPENBLAS_*|HDF5_*) echo "login env: $v unset here"; unset "$v" ;;
esac; done
PW=$P/wgibuu-$(date -u +%Y%m%dT%H%M%SZ)
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW STORE=$STORE"
old=$(compgen -G "$P/wgibuu-*/job.jobid")
[ -z "$old" ] || stop "this job was already submitted: $old"
[ -d "$STORE" ] && [ ! -L "$STORE" ] || stop "no $STORE"
x=$(sha256sum < "$STORE/SHA256SUMS") && [ "${x%% *}" = "$STORE_SUMS" ] || stop "the packing job's SHA256SUMS is not the one that came home"
[ ! -e "$NEW" ] && [ ! -L "$NEW" ] || stop "$NEW is there already"
fenced() {   # stops if a queued or running job's name starts with one of FENCE's names
  local sq n
  sq=$(squeue --me -h -o '%j') || stop "squeue failed"
  echo "squeue: [$(tr '\n' ' ' <<< "$sq")]"
  for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
}
fenced
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(awk -F'|' '$2 ~ /^(cov2d|weights_)/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d job or an earlier one of this step is unended: $cv"
ir=$(iris 2>&1) || stop "iris failed"
awk -v n="$NODE_H" -v a="$ACC" '$1 == a {k++; ok = ($4 ~ /^[0-9.]+$/ && $5 ~ /^[0-9.]+$/ && n <= ($5 - $4) / 2); print} END {exit !(k == 1 && ok)}' <<< "$ir" \
  || stop "iris: $NODE_H node-h is above half the $ACC balance, or iris is unreadable"
cq=$(timeout 120 cfsquota m3246 2>&1) && awk -v g="$CFS_GB" -v f="$CFS_FILES" '$1 == "m3246" {k++; ok = ($2 ~ /^[0-9]+$/ && $3 ~ /^[0-9]+$/ && $5 ~ /^[0-9]+$/ && $6 ~ /^[0-9]+$/ && $3 - $2 >= g && $6 - $5 >= f); print} END {exit !(k == 1 && ok)}' <<< "$cq" \
  || stop "the project space has less than $CFS_GB GB or $CFS_FILES files free, or cfsquota is unreadable: $cq"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
room=$(awk 'NR==1 && NF>=8 {u=$2; f=$6; gsub(/\*/,"",u); gsub(/\*/,"",f)
  if ($3 > 0 && $7 > 0 && u ~ /^[0-9]+$/ && f ~ /^[0-9]+$/) printf "%d %d %d %d", u, f, $3-u, $7-f}' <<< "$q")
echo "scratch: [$room] KiB used, files used, KiB free, files free"
[[ $room =~ ^([0-9]+)\ ([0-9]+)\ ([0-9]+)\ ([0-9]+)$ ]] || stop "the scratch quota is unreadable or already exceeded"
[ "${BASH_REMATCH[3]}" -ge "$NEED_KIB" ] && [ "${BASH_REMATCH[4]}" -ge "$NEED_INODES" ] || stop "the scratch room is under $NEED_KIB KiB or $NEED_INODES files"
[ $(( BASH_REMATCH[1] + NEED_KIB )) -le "$MAX_KIB" ] && [ $(( BASH_REMATCH[2] + NEED_INODES )) -le "$MAX_INODES" ] \
  || stop "with this run, scratch would be above $MAX_KIB KiB or $MAX_INODES files"   # what other lanes have reserved is in cov2d's sum, not here
mkdir "$PW" "$PW/code" "$PW/code/comparison" "$PW/logs" "$PW/run" && cd "$PW/code" || stop "could not make $PW"
( set -o pipefail; cat > check_factors.py ) <<'END-OF-check_factors.py' || stop "could not write check_factors.py"
#!/usr/bin/env python3
"""factors.h5 against the packing job's own parts of it, bit for bit.

    python3 check_factors.py FACTORS.h5 PARTS_FOLDER UNFOLDINGS PARTS

The packing job made each unfolding's factors, compared them with a second calculation from the source, and left them in factor-parts/<file>.npz (`names`, and
`phi` on every fine cell). It wrote factors.h5 from these parts afterwards, and nothing has read it since. For every unfolding: its row of factors.h5, put back on
the fine grid, is its row of the parts. `cells` are the fine cells in which any unfolding has a factor. It prints counts and names, never a factor. Its end is 0,
or 2 at the first fault."""
import sys
from pathlib import Path

import h5py
import numpy as np


def stop(why):
    print("STOP", why)
    raise SystemExit(2)


def main(argv):
    if len(argv) != 4:
        stop("usage")
    want, files = int(argv[2]), int(argv[3])
    with h5py.File(argv[0]) as f:
        names, cells, phi, size = f["names"].asstr()[:].tolist(), f["cells"][:], f["phi"][:], int(f.attrs["fine_cells"])
    if len(names) != want or len(set(names)) != want or phi.shape != (want, cells.size) or phi.dtype != np.float64:
        stop(f"factors.h5 holds {len(set(names))} unfoldings and factors {phi.dtype} {phi.shape}, not {want} on {cells.size} cells")
    if cells.dtype.kind not in "iu" or cells.size == 0 or np.any(np.diff(cells.astype(np.int64)) <= 0) or cells[0] < 0 or cells[-1] >= size:
        stop("the cells aren't a rising list of fine cells")
    row, seen, used = {n: i for i, n in enumerate(names)}, set(), np.zeros(size, bool)
    parts = sorted(Path(argv[1]).iterdir())
    if len(parts) != files:
        stop(f"{len(parts)} parts, not {files}")
    for p in parts:
        with np.load(p, allow_pickle=False) as z:
            inside, part = z["names"].tolist(), z["phi"]
        if part.shape != (len(inside), size) or part.dtype != np.float64:
            stop(f"{p.name}: factors {part.dtype} {part.shape}, not on the {size} fine cells")
        for n, x in zip(inside, part):
            if n not in row or n in seen:
                stop(f"{p.name}: {n} is not in factors.h5, or in two parts")
            seen.add(n)
            full = np.zeros(size)
            full[cells] = phi[row[n]]
            if full.tobytes() != x.tobytes():
                stop(f"{n}: {int(np.sum(full.view(np.uint64) != x.view(np.uint64)))} fine cells differ from {p.name}")
            used |= x != 0
    if len(seen) != want:
        stop(f"the parts hold {len(seen)} unfoldings, not {want}")
    if not np.array_equal(np.flatnonzero(used), cells):
        stop("the cells aren't those with a factor")
    print(f"SAME {want} unfoldings in {files} parts, {cells.size} of {size} fine cells")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
END-OF-check_factors.py
( set -o pipefail; cat > check_sums.py ) <<'END-OF-check_sums.py' || stop "could not write check_sums.py"
#!/usr/bin/env python3
"""Every packed file against its sum: check_sums.py <the packed files' folder> <SHA256SUMS> <files at a time> <seconds for one file>

It reads in pieces of 4 MiB. On 28 December 2026 sha256sum, which reads 32 KiB at a time, hadn't finished the 204 GB in 53 minutes on a compute node.
Each file gets one line when it ends, with its size and time. A file that takes longer than its limit is named and left, and the others go on.
The last line starts with SAME, exit code 0, only if every file was read and is at its sum; otherwise with STOP, exit code 2."""
import hashlib
import os
import queue
import re
import sys
import threading
import time

PIECE = 4 << 20


def read(path, name, ended):
    try:
        h, n = hashlib.sha256(), 0
        fd = os.open(path, os.O_RDONLY)
        try:
            while b := os.read(fd, PIECE):
                h.update(b)
                n += len(b)
        finally:
            os.close(fd)
        ended.put((name, h.hexdigest(), n))
    except OSError as x:
        ended.put((name, f"can't be read: {x.strerror}", 0))


def main(folder, listing, at_once, limit):
    rows = [re.fullmatch(r"([0-9a-f]{64})  (\S+)", x) for x in open(listing).read().splitlines()]
    if not rows or None in rows or len({m[2] for m in rows}) != len(rows):
        print("STOP the list isn't one of sums and different names")
        return 2
    want = {m[2]: m[1] for m in rows}
    path = {n: os.path.join(folder, n) for n in want}
    todo = sorted(want, key=lambda n: (-(os.path.getsize(path[n]) if os.path.exists(path[n]) else 0), n))     # the large ones first
    total, count, begun, ended = 0, {"OK": 0, "DIFFERS": 0, "TIMEOUT": 0}, {}, queue.Queue()

    def say(what, name, rest):
        count[what] += 1
        print(what, name, rest, f"{time.monotonic() - begun.pop(name):.0f} s", flush=True)

    while todo or begun:
        while todo and len(begun) < at_once:
            n = todo.pop(0)
            begun[n] = time.monotonic()
            threading.Thread(target=read, args=(path[n], n, ended), daemon=True).start()
        try:
            n, got, size = ended.get(timeout=0.5)
            if n in begun:                                                        # otherwise its time was up before
                total += size
                say("OK" if got == want[n] else "DIFFERS", n, f"{size} bytes" if len(got) == 64 else got)
        except queue.Empty:
            pass
        for n in [n for n, t in begun.items() if time.monotonic() - t > limit]:
            say("TIMEOUT", n, "not finished after")
    good = count["OK"] == len(want)
    print(f"{'SAME' if good else 'STOP'} {count['OK']} of {len(want)} files at their sums, {count['DIFFERS']} not, {count['TIMEOUT']} out of time, {total} bytes", flush=True)
    return 0 if good else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4])))      # the threads are daemons: a hanging one doesn't hold up the end
END-OF-check_sums.py
( set -o pipefail; cat > comparison/W.json ) <<'END-OF-comparison-W.json' || stop "could not write comparison/W.json"
{"W": [0.0, 1.1, 1.4, 1.8, 2.2, 3.0, 100.0]}
END-OF-comparison-W.json
( set -o pipefail; cat > comparison/eavail.json ) <<'END-OF-comparison-eavail.json' || stop "could not write comparison/eavail.json"
{"eavail": [0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0]}
END-OF-comparison-eavail.json
( set -o pipefail; cat > comparison/eavail_W.json ) <<'END-OF-comparison-eavail_W.json' || stop "could not write comparison/eavail_W.json"
{"eavail": [0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0], "W": [0.0, 1.1, 1.4, 1.8, 2.2, 3.0, 100.0]}
END-OF-comparison-eavail_W.json
( set -o pipefail; cat > comparison/eavail_q3.json ) <<'END-OF-comparison-eavail_q3.json' || stop "could not write comparison/eavail_q3.json"
{"eavail": [0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0], "q3": [0.0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100.0]}
END-OF-comparison-eavail_q3.json
( set -o pipefail; cat > comparison/pt.json ) <<'END-OF-comparison-pt.json' || stop "could not write comparison/pt.json"
{"pt": [0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5]}
END-OF-comparison-pt.json
( set -o pipefail; cat > comparison/pt_pz.json ) <<'END-OF-comparison-pt_pz.json' || stop "could not write comparison/pt_pz.json"
{"pt": [0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5], "pz": [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0]}
END-OF-comparison-pt_pz.json
( set -o pipefail; cat > comparison/pz.json ) <<'END-OF-comparison-pz.json' || stop "could not write comparison/pz.json"
{"pz": [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0]}
END-OF-comparison-pz.json
( set -o pipefail; cat > comparison/q3.json ) <<'END-OF-comparison-q3.json' || stop "could not write comparison/q3.json"
{"q3": [0.0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100.0]}
END-OF-comparison-q3.json
( set -o pipefail; cat > comparison/total.json ) <<'END-OF-comparison-total.json' || stop "could not write comparison/total.json"
{"pt": [0.0, 4.5]}
END-OF-comparison-total.json
( set -o pipefail; base64 -d | gzip -dc > constants.json ) <<'END-OF-constants.json' || stop "could not write constants.json"
H4sIAAAAAAACA+2dbXMcyXGt/wqCX/xlCdap9/K3XYq0N6SlV7sO3atQOBADYEDiGgR48cJdWaH/
frN6prtOY0EZcAiy4voouNAg0dOZk135dFV3np4/vXh/fXX36ebFPx786cXN7eb2/Ob2/KT/+ofp
1yO8+Opg98ovr8LyKi6v0vIqL6/K8qour9ryCm68HF4w3GD4wXCE4QnDFYYvDGcY3vzw5ukzDW9+
ePPDmx/e/PDmhzc/vPnhLQxvYXgLlMLhLQxvYXgLw1sY3sLwFoa3OLzF4S0Ob5GO2PAWh7c4vMXh
LQ5vcXhLw1sa3tLwloa3RANkeEvDWxre0vCWhrc8vOXhLQ9veXjLw1um8Ti85eEtD295eCvDWxne
yvBWhrcyvJXhrdDwH97K8FaGtzq81eGtDm91eKvDWx3e6vBWqdqGtzq8teGtDW9teGvDWxve2vDW
hrc2vDUqbq5uKm9H9e2owB1VuKMSd1TjjorcUZU7KnNHfldYIb8MFiYLo4XZwnBhujBeiC8gwMAz
z8gvMQYEGRBlQJgBcQYEGhBpQKgBsQaBQUp+CTcg3oCAAyIOCDkg5oCgA6IOCDuITHDyS+QBoQfE
HhB8QPQB4QfEHxCAQARC4lMH+SUIgSgEwhCIQyAQgUgEQhGIRSAYIfM5i/wSj0BAAhEJhCQQk0BQ
AlEJhCUQl1D4ZEl+CU0gNoHgBKITCE8gPoEABSIUCFGofJYmv0QpEKZAnAKBCkQqEKpArALBCkQr
NJ4e8PyAJgjEK0+88sQrT7zyxCtPvPLEK0+88sQrD56YkF/ilSdeeeKVJ1554pUnXnnilef5EE+I
VjMi8stzIp4U8ayIp0U8L+KJEfHKE6888coHnoqRX+KVJ1554pUnXnnilSdeeeKVJ1554pWPPAck
v8QrT7zyxCtPvPLEK0+88sQrT7zyxCufePJJfolXnnjliVeeeOWJV5545YlXnnjliVc+86yX/BKv
PPHKE6888coTrzzxyhOvPPHKE6984ek2+SVeeeKVJ1554pUnXnnilSdeeeKVJ175yvN88ku88sQr
T7zyxCtPvPLEK0+88sQrT7zyjRcYvMKgJQbxKhCvAvEqEK8C8SoQrwLxKhCvAvEqgJc25Jd4FYhX
gXgViFeBeBWIV4F4FYhXgXgVPK+pyC/xKhCvAvEqEK8C8SoQrwKv5Hgpx2u51WKO/PJyjtdzvKDj
FR0v6YhXgXgViFeBeBUiryLJL/EqEK8C8SoQrwLxKhCvAvEqEK8C8SokXr6SX+JVIF4F4lUgXgXi
VSBeBeJVIF4F4lXIvG4mv8SrQLwKxKtAvArEq0C8CsSrQLwKxKtQeMFOfolXgXgViFeBeBWIV4F4
FYhXgXgViFeh8pUC8ku8CsSrQLwKxKtAvArEq0C8CsSrQLwKjS9R8DUKukhBvIrEq0i8isSrSLyK
xKtIvIrEq0i8iuCLI+SXeBWJV5F4FYlXkXgViVeReBWJV5F4FT1flSG/xKtIvIrEq0i8isSrSLyK
xKtIvIrEqxj4chD5JV5F4lUkXkXiVSReRb4GxReh+CoUX4ZaXYciv3wlii9F8bUovhhFvIrEq0i8
isSrSLyKiS+AkV/iVSReReJVJF5F4lUkXkXiVSReReJVzHzljfwSryLxKhKvIvEqEq8i8SoSryLx
KhKvYuFLfuSXeBWJV5F4FYlXkXgViVeReBWJV5F4FStfayS/xKtIvIrEq0i8isSrSLyKxKtIvIrE
q9j4Iidf5aTLnMSrRLxKxKtEvErEq0S8SsSrRLxKxKsEvrxKfolXiXiViFeJeJWIV4l4lYhXiXiV
iFfJ83Vd8ku8SsSrRLxKxKtEvErEq0S8SsSrRLxKgS8ok1/iVSJeJeJVIl4l4lUiXiXiVSJeJeJV
inwlm/wSrxLxKhGvEvEq8dVzvnzO18/5AjpfQV9dQie/fBGdr6LzZXTiVSJeJeJVIl4l4lUiXqXM
1+7JL/EqEa8S8SoRrxLxKhGvEvEqEa8S8SoVvmlAfolXiXiViFeJeJWIV4l4lYhXiXiViFep8t0K
8ku8SsSrRLxKxKtEvErEq0S8SsSrRLxKjW+T8H0SulFCvMrEq0y8ysSrTLzKxKtMvMrEq0y8yuAb
NOSXeJWJV5l4lYlXmXiViVeZeJWJV5l4lT3fGSK/xKtMvMrEq0y8ysSrTLzKxKtMvMrEqxz4lhT5
JV5l4lUmXmXiVSZeZeJVJl5l4lUmXuXI98LIL/EqE68y8SoTrzLxKhOvMvEqE68y8SonvglHfolX
mXiViVeZ7/vxjT++88e3/vjeH9/8W939I798/49vABKvMvEqE68y8SoTrzLxKhOvcuHbjuSXeJWJ
V5l4lYlXmXiViVeZeJWJV5l4lSvf7yS/xKtMvMrEq0y8ysSrTLzKxKtMvMrEq9z4RivfaaVbrcSr
QrwqxKtCvCrEq0K8KsSrQrwqxKsCvsVLfolXhXhViFeFeFWIV4V4VYhXhXhViFfF871l8ku8KsSr
QrwqxKtCvCrEq0K8KsSrQrwqgW9qk1/iVSFeFeJVIV4V4lUhXhXiVSFeFeJViXw3nfwSrwrxqhCv
CvGqEK8K8aoQrwrxqhCvSuLb+OSXeFWIV4V4VYhXhXhViFeFeFWIV4V4VTL3D5Bf4lUhXhXuWOCW
Be5Z4KYF7lrgtgXuW1g1LpBfbl0gXhXiVSFeFeJVIV4V4lUhXhXiVancMUF+iVeFeFWIV4V4VYhX
hXhViFeFeFWIV6Vxqwb3alCzBvGqEq8q8aoSryrxqhKvKvGqEq8q8aqCm0TIL/GqEq8q8aoSryrx
qhKvKvGqEq8q8ap67k4hv8SrSryqxKtKvKrEq0q8qsSrSryqxKsauC2G/BKvKvGqEq8q8aoSryrx
qhKvKvGqEq9q5H4c8ku8qsSrSryqxKtKvKrEq0q8qsSrSryqiRuByC/xqhKvKvGqEq8q8aoSryrx
qhKvKvGqZu5AIr/Eq0q8qsSrSryqxKtKvKrEq0q8qsSrWrj1ifwSryr3WnGzFXdbcbsV91txwxV3
XHHL1arnivwSryrxqhKvKvGqEq8q8aoSryrxqhKvauNmL+72onYv4lUjXjXiVSNeNeJVI1414lUj
XjXiVQO3mZFf4lUjXjXiVSNeNeJVI1414lUjXjXiVfPc30Z+iVeNeNWIV4141YhXjXjViFeNeNWI
Vy1wYx35JV414lUjXjXiVSNeNeJVI1414lUjXrXIHX3kl3jViFeNeNWIV4141YhXjXjViFeNeNUS
txKSX+JVI1414lUjXjXiVSNeNeJVI1414lXL3MNIfolXjXjViFeNeNWIV4141YhXjXjViFetcPMk
+SVeNeJVI1414lUjXjXiVSNeNeJVI161yl2b5Je7RLlNlPtEuVGUO0W5VZR7RblZlLtFV+2iq35R
bhhddYyuWkZXPaOrptFV1+iqbXTVN7pqHOXOUYdVyypHwM2jjrtHHbePOu4fddxA6riD1HELqeMe
UsdNpM6vumY5Au4jddxI6riT1HErqeNeUsfNpI67SR23kzruJ3Vh1bjLEXBLqeOeUsdNpY67Sh23
lTruK3XcWOq4s9Rxa6mLq95hjoC7Sx23lzruL3XcYOq4w9Rxi6njHlPHTaaOu0xdWrUvcwTcaOq4
09Rxq6njXlPHzaaOu00dt5s67jd13HDq8qqDmiPgnlPHTaeOu04dt5067jt13HjquPPUceup495T
V1ZN3BwBt5867j913IDquAPVcQuq4x5Ux02ojrtQHbehurrqI+cIuBPVcSuq415Ux82ojrtRHbej
Ou5HddyQ6rgj1bVVK/uql52b2ZmJqzb6VR/9qpF+1Um/aqVf9dKvmunX3fTrdnqOYNVQv+qoX7XU
r3rqV031q676VVs9M3HVWL/qrF+11q9661fN9avu+lV7/aq/ftVgv+qwX7XYr3rsV032qy77VZv9
qs9+1Wi/6rRftdqveu1XzfarbvtVu/2q337VcL/quF+13K967ldN96uu+1Xb/arvftV4v+q8X7Xe
r3rvV833q+77Vfv9qv9+1YC/6sBfteCvevBXTfirLvxVG/6qD3/ViL/qxF+14q968VfN+Ktu/FU7
/qoff9WQv+rIX7Xkr3ryV035q678VVv+qi9/1Zi/6sxfteavevNXzfmr7vxVe/6qP3/VoL/q0F+1
6K969FdN+qsu/VWbPvfpgxv1wZ364FZ9cK8+uFkf3K0PbtcH9+uDG/bBHfvgln34lXaRmchd++C2
fXDfPrhxH9y5D27dh19pjVZio7XaiCNY6Y1WgqOV4mglOVppjlaiI2Yit/GD+/jBjfzgTn5wKz+4
lx/czA/u5ge384P7+cEN/eCOfnBLP7inH9zUD+7qB7f1g/v6wY394M5+cGs/uLcf3NwP7u4Ht/eD
+/vBDf7gDn9wiz+4xx/c5A/u8ge3+YP7/MGN/uBOf3CrP7jXH9zsD+72B7f7g/v9wQ3/4I5/cMs/
uOcf3PQP7voHt/2D+/7Bjf/gzn9w6z+49x/c/A/u/ge3/4P7/8ECALACACwBAGsAwCIAsAoALAMA
6wDAQgCwEgAsBQBrAcBiALAaACwHAOsBwIIAsCIALAkAawLAogCwKgAsCwDrAhBWim5mIksDwNoA
sDgArA4AywPA+gCwQACsEABLBMAaAbBIAKwSAMsEwDoBsFAAYaXEXEkxV1rMtRiTI1jJMVd6zJUg
c6XIXEkymYksGgCrBsCyAbBuACwcACsHwNIBsHYALB4AqwfA8gGwfgAsIAArCMASArCGACwiAKsI
wDICsI4ALCQAKwnAUgKwlgAsJgCrCcByArCeACwoACsKwJICsKYALCoAqwrAsgKwrgAsLAArC8DS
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
pXB4C8NbGN7C8BaGtzC8heEtDm9xeIvDW6QjNrzF4S0Ob3F4i8NbHN7S8JaGtzS8peEt0QAZ3tLw
loa3NLyl4S0Pb3l4y8NbHt7y8JZpPA5veXjLw1se3srwVoa3MryV4a0Mb2V4KzT8h7cyvJXhrQ5v
dXirw1sd3urwVoe3OrxVqrbhrQ5vbXhrw1sb3trw1oa3Nry14a0Nb42Ku734tz/bL+eXt9vrzcnt
+dXlBBf/yX+Y4NJf7OAyvcLyyk80+vqffv37n9/i0/m08fLb7h3jV+w2/nD7ze93G/ZX+42ml7sN
vlk2+GZs8A1t8Pr1b998v7m7OP/x7tPvzje/fjtt/Avr7o2/NO938jvc7d3sXu43372et/FjG0/b
+LHNm9vNu9dvfjNttH+922r+ZbfZ2+uvj2+O3u1QvXu9p/X+F95sn8j5F95wSePb69dvfl52OL2e
t9v9wpstO9z9whvSDt9cbEaIu1/mLfe/rbZcdrr/bbUt7fbby+3FstvdL/Om+9/mLb8///766nTZ
dv513nr5/d72SyDL7/fesQTzz+fvP/zWT1vvXu423L/ebfObq5/2m0yvdlvsXu42+G7Tx9S0xe7l
bpP963mbZVB8R2PiOx4S321+ePPjfhN7NW/RX+43ePv9PhfTq/0G08uxwf7D716OTZaP/N3nxcvn
4eXz8PLu6vrjr7798fXraaPlt92G49ex8bvX8x6X38bGu193G//wq+3JNz/g/ebjx820PRt2b1lZ
9u/6fDmTZPdyv+Xu9bKNH9t42sbTNp/GNp9om09jm3/9sL3dHP1qe3G78e/2G9+z7d5137h7+++2
J2/f9qN+82HzaTu9e23avfmeDTvYnm5vtye3V9cTaf/pzdfv/vXo3fbu9npi7x/Wlt1+1qZdCDvb
9+erd/Vf+S3T76vtr69u1++YDKv37Cz7QXR+eXXz5uzs/OR8e3nyx91wWtv2A+uecf9Zbz6cn91u
T4/+/fxy+3Gz/w6wP734Zrv5+PXl+4vt/572eGEz3GHa7fCebX+GmA2//+X7fv/A+2ZWf3d3dfnD
9ubq4u52Tljfbm0e779nH/s4enO5vX7/x6Pvvn335ofPX692dO9v673d/+ODu/yXH7+0w3/58Yu7
+5cf51xfb28+XV3ebKcMfxoHevfy6ON08t7/8mkXwEf7kLuNplf7bXav95tsP05/337c/9Fe7P9y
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
5v324LvvN9ebj29tnzfT0fzZ4XEH05++PLm4utnaQHt14uLL6+2nzfn1q0/XV6d3JxbMR/tcN0fX
W/tEF9vTw0ur3tUh6c/mDiVvz/wmn5ydbOvx9jQhnZy0mE7bqR2henKWTmr/bti4yTXFkE7CSTnZ
+hSRT6dotz9/urq5u94+LuTP/uU82rz3r85O50qxl0cnt0fp+OiT5f7q9OaBWmmnMdeTTeiPDd6c
IdTT5jZxe2qj5Ow42XDalpMUTlFOz8ppOi7Ru7PkXYz9ma6tnUzx9mTYsX1KuFc/Xb7cj7A59NJD
/+n89sPLz2e7Knr1+exoevHLPDdY+ZazDSxvIdkQb+G4RaRN3baNVb0vx9Esx3YmiSexf4H0xrbI
3sIucbstqzwf2aA8urw7udjaAJs+xU8ftlP6X1xe3dpwnQa5DYWrm/Pbq+s/7grkZHtpn+ziYGHV
P9zYNjd3FzYad++4u7SPffD++vz08ODb24OL8+3NwVQNlpCTDweb2wOruB9fzw76brbXB9vLm+3H
44vty+ntXx0cb2/OT7f7EKbd337Y3E6/X5zfTEP/8PDVnMxeAXNG68Hl5qP5tP334ri++mkOep3M
Yv9fj1NLx2fIzVnyNjGcmvU4b05OtjEen4aY8okvW0QbCMkhGWiOz3I925wiT8m0I3q0D+LRKZzj
76+Ry4GR8mb/eT6e39xsT++PkXzQB8iB+Vr4dHZ1vQPTjiyGmc3J7ZS4n67PjTqXHUnm4Py6v217
/dXO8+Zy2zP98vju/OJ0nQ7j9KkP9r/NaUjb07YxyG4qTs6Oj09abm17YlW7TfbaasM3w+lZ3W7j
2aZti4slvfjzn//8/wCzbdzLkdMEAA==
END-OF-constants.json
( set -o pipefail; cat > gibuu_column.py ) <<'END-OF-gibuu_column.py' || stop "could not write gibuu_column.py"
#!/usr/bin/env python3
"""GiBUU's column of the packed weights, made again with the corrected starting shape: the list, the control before and the comparison after. No value is printed.

    python3 gibuu_column.py list    OLD_LIST ROW NEW_LIST                     the packing's list with one row replaced: gibuu
    python3 gibuu_column.py control OLD_SHAPES.h5 REPEAT.npz SHA256 TABLE_SHA256    the old run, repeated beside the corrected one, has the packed column's weights bit for bit
    python3 gibuu_column.py counts  CORRECTED.npz SHA256 EVENTS.h5            counts for the users' README: negative and not finite weights of the corrected run
    python3 gibuu_column.py others  OLD_SHAPES.h5 NEW_SHAPES.h5 OLD_FACTORS.h5 NEW_FACTORS.h5 SHA256     only gibuu changed, in both files; SHA256 is its new source's

Each ends with one line SAME ... or COUNTS ... and exit code 0, or with STOP ... and exit code 2."""
import hashlib
import io
import json
import sys
from pathlib import Path

NAME, FILE = "gibuu", "starting-shapes.h5"
COLUMNS = "name file kind path sha256 table table_sha256 product product_sha256 scale scale_sha256".split()
KEPT = ("name", "file", "kind", "table", "table_sha256", "scale", "scale_sha256")


def stop(why):
    print("STOP", why)
    raise SystemExit(2)


def cmd_list(old, row, new):
    lines, mine = Path(old).read_text().splitlines(), Path(row).read_text().splitlines()
    if len(mine) != 2 or lines[0].split("\t") != COLUMNS or mine[0] != lines[0] or len(mine[1].split("\t")) != len(COLUMNS):
        stop("the lists haven't the packing's columns, or the new row isn't one row")
    at = [i for i, x in enumerate(lines) if x.split("\t")[0] == NAME]
    if len(at) != 1:
        stop(f"{NAME} stands {len(at)} times in the list")
    was, now = (dict(zip(COLUMNS, x.split("\t"))) for x in (lines[at[0]], mine[1]))
    if any(was[c] != now[c] for c in KEPT) or was["file"] != FILE:
        stop("the new row is for another column, file or event table")
    if any(was[c] == now[c] for c in COLUMNS if c not in KEPT):
        stop("the new row still names an old file or checksum")
    lines[at[0]] = mine[1]
    with open(new, "x") as f:
        f.write("\n".join(lines) + "\n")
    print(f"SAME list but for {NAME}: {len(lines) - 1} rows")


def cmd_control(shapes, repeat, digest, table):
    import h5py
    import numpy as np
    raw = Path(repeat).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        stop("the repeated run's file has another checksum")
    z = np.load(io.BytesIO(raw), allow_pickle=False)
    w, m = z["w"], json.loads(str(z["meta"]))
    if m["table_sha256"] != table:
        stop("the repeated run has another event table")
    with h5py.File(shapes) as f:
        old = f[NAME][:]
    if w.dtype != np.float32 or old.dtype != w.dtype or old.shape != w.shape:
        stop(f"the repeated run has {w.dtype} {w.shape}, the packed column {old.dtype} {old.shape}")
    n = int(np.sum(old.view(np.uint32) != w.view(np.uint32)))
    if n:
        stop(f"the repeated run's weights differ from the packed column in {n} of {w.size} events")
    print(f"SAME weights in the repeated run and the packed column: {w.size} events")


def cmd_counts(path, digest, events):
    import h5py
    import numpy as np
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        stop("the corrected run's file has another checksum")
    w = np.load(io.BytesIO(raw), allow_pickle=False)["w"].astype(np.float64)
    with h5py.File(events) as f:
        cell = f["cell"][:]
    if w.shape != cell.shape:
        stop(f"{w.size} weights for {cell.size} events")
    good = np.isfinite(w)
    low, use = good & (w < 0), good & (cell >= 0)
    sums = np.bincount(cell[use], weights=w[use])
    share = -w[low].sum() / w[good].sum() if low.any() else 0.0
    print(f"COUNTS {w.size} events; negative weights: {int(low.sum())}, {share:.1e} of the sum of weights; fine cells with a negative sum: {int(np.sum(sums < 0))}; weights that aren't finite: {int(np.sum(~good))}")


def fine(path):
    """Names in their order, and every unfolding's factors on the whole fine grid."""
    import h5py
    import numpy as np
    with h5py.File(path) as f:
        names, cells, phi, size = f["names"].asstr()[:].tolist(), f["cells"][:], f["phi"][:], int(f.attrs["fine_cells"])
    full = np.zeros((len(names), size), phi.dtype)
    full[:, cells] = phi
    return names, full


def cmd_others(old_shapes, new_shapes, old_factors, new_factors, digest):
    import h5py
    with h5py.File(old_shapes) as a, h5py.File(new_shapes) as b:
        if sorted(a) != sorted(b) or len(a) < 2 or NAME not in a:
            stop("the two files of starting shapes hold other columns")
        for n in sorted(a):
            x, y = a[n], b[n]
            same = x.dtype == y.dtype and x.shape == y.shape and x[:].tobytes() == y[:].tobytes()
            if n != NAME and not (same and dict(x.attrs) == dict(y.attrs)):
                stop(f"the column {n} changed")
            if n == NAME and (same or x.dtype != y.dtype or x.shape != y.shape or y.attrs["source_sha256"] != digest):
                stop(f"the column {n} isn't the corrected run's")
        columns = len(a)
    (names, x), (again, y) = fine(old_factors), fine(new_factors)
    if names != again or x.shape != y.shape or x.dtype != y.dtype or len(set(names)) != len(names) or NAME not in names:
        stop("the two files of factors hold other unfoldings, or in another order")
    changed = [n for n, p, q in zip(names, x, y) if p.tobytes() != q.tobytes()]
    if changed != [NAME]:
        stop(f"the factors of {len(changed)} unfoldings changed, not of {NAME} alone: {' '.join(changed[:5])}")
    print(f"SAME but for {NAME}: {columns - 1} columns and {len(names) - 1} rows of factors, bit for bit")


if __name__ == "__main__":
    do = {"list": (cmd_list, 3), "control": (cmd_control, 4), "counts": (cmd_counts, 3), "others": (cmd_others, 5)}
    if len(sys.argv) < 2 or sys.argv[1] not in do or len(sys.argv) - 2 != do[sys.argv[1]][1]:
        stop("usage")
    do[sys.argv[1]][0](*sys.argv[2:])
END-OF-gibuu_column.py
( set -o pipefail; cat > job.sh ) <<'END-OF-job.sh' || stop "could not write job.sh"
#!/bin/bash
# GiBUU's column of the packed per-event weights, made again with the corrected starting shape: one CPU node, sent by submit_remote.sh.
#   job.sh <run folder> <sha256 of code/SHA256SUMS> <sha256 of the packing job's SHA256SUMS>
# 1. The control: the old run, repeated beside the corrected one, has the packed column's weights bit for bit. If not, nothing is made.
# 2. pack_weights.py of the packing makes starting-shapes.h5 and factors.h5 again in the run folder on scratch, and reads them back against their sources.
# 3. Only gibuu changed, in both files, bit for bit. Then both files go into ONE new folder in the project space and are read there again.
# 4. The check of December 2026 on the package as a user will have it, the two new files among the old ones: newbins.py and the outside user's program in
#    ten binnings, check_factors.py, and last every packed file against its sum. The comparison with our own covariances is made at home.
# The packing job's folder is only read. The logs hold no value of the measurement. It leaves run/DONE or run/STOP; without either it was cut short. run/RESULTS
# says that everything before the checksums is done; then the results can go home without them, as "checksums open".
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
STORE=/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228
NEW=/global/cfs/cdirs/m3246/josephrb/unbinned-weights-gibuu-20270103
SHM=/dev/shm
WANT="python 3.11.14 numpy 1.26.4 h5py 3.13.0"
MANY=47; OWN=64; PER_FILE=3000                      # processes: one for each file; the outside user's program. Seconds for the checksum of one file
UNFOLDINGS=2204; EVENTS=32849103; FILES=47
BINNINGS="eavail pt_pz pt pz total q3 W eavail_q3 eavail_W sixteen"
PW=$1; SUMS=$2; STORE_SUMS=$3
umask 077
C=$PW/code; R=$PW/run; LIB=; WATCH=; OPEN=
say() { echo "$(date -u +%T) $*"; }
end() { [ -z "$WATCH" ] || kill "$WATCH" 2>/dev/null; [ -z "$LIB" ] || rm -rf -- "${LIB:?}"; echo "$2" >> "$R/$1"; echo "$1 $2"; echo "end=$(date -u +%FT%TZ)"; [ "$1" = DONE ] && exit 0; exit 2; }
[ "$#" -eq 3 ] && [ -d "$R" ] && [ -d "$C" ] || { echo "STOP usage, or no run folder"; exit 2; }
[[ ${SLURM_JOB_ID:-} =~ ^[0-9]+$ ]] || end STOP "not inside a job"
trap 'end STOP "${OPEN}signal"' TERM INT
s=$(sha256sum < "$C/SHA256SUMS") && [ "${s%% *}" = "$SUMS" ] || end STOP "code/SHA256SUMS is not the submitted one"
(cd "$C" && sha256sum -c --quiet --strict SHA256SUMS) || end STOP "a file of the package differs"
unset "${!PYTHON@}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HDF5_USE_FILE_LOCKING=FALSE PYTHONUNBUFFERED=1
echo "host=$(hostname) job=$SLURM_JOB_ID start=$(date -u +%FT%TZ)"
mkdir "$R/pkg" "$R/theirs" || end STOP "this job has run already"
LIB=$(mktemp -d "$SHM/weights_gibuu-$SLURM_JOB_ID.XXXXXX") || { LIB=; end STOP "mktemp"; }
"$PY" -I -m zipfile -e "$C/h5py.whl" "$LIB" || end STOP "the wheel"
export PYTHONPATH=$LIB
have=$("$PY" -s -B -c 'import sys, numpy, h5py; assert h5py.__file__.startswith(sys.argv[1]); print("python", sys.version.split()[0], "numpy", numpy.__version__, "h5py", h5py.__version__)' "$LIB")
[ "$have" = "$WANT" ] || end STOP "the Python is [$have], not [$WANT]"
s=$(sha256sum < "$STORE/SHA256SUMS") && [ "${s%% *}" = "$STORE_SUMS" ] || end STOP "the folder's SHA256SUMS is not the one that came home"
cp "$STORE/SHA256SUMS" "$R/store.sha256" || end STOP "the copy of the checksums"
names=$(cd "$STORE" && find . -type f ! -name SHA256SUMS | cut -c3- | LC_ALL=C sort) && [ "$names" = "$(cut -c67- "$R/store.sha256" | LC_ALL=C sort)" ] || end STOP "the folder holds other files than the packing job left"

run() {   # run <log> <program and arguments>: its last line goes into the job's log
  local log=$R/$1 t0=$SECONDS; shift
  "$PY" -s -B "$@" > "$log" 2>&1 || end STOP "$(basename "$1") $2: $(tail -n 1 "$log")"
  say "$(basename "$1") $2: $(tail -n 1 "$log"), $((SECONDS - t0)) s"
}
F=starting-shapes.h5; W=$R/work
# the packed files that this job builds on, at their sums. check_sums.py reads in large pieces: sha256sum is very slow on the project space (December 2026)
grep -xE "[0-9a-f]{64}  (list[.]tsv|events[.]h5|factors[.]h5|edges[.]npz|weights/$F|factor-parts/.*)" "$R/store.sha256" > "$R/used.sha256"
[ "$(wc -l < "$R/used.sha256")" -eq $((FILES + 5)) ] || end STOP "the packing job's list of checksums"
run used.log "$C/check_sums.py" "$STORE" "$R/used.sha256" 8 "$PER_FILE"
read -r RSUM RTABLE REPEAT < "$C/repeat.txt" && [[ $RSUM =~ ^[0-9a-f]{64}$ && $RTABLE =~ ^[0-9a-f]{64}$ && $REPEAT == /* ]] || end STOP "repeat.txt"
GSUM=$(tail -n 1 "$C/row.tsv" | cut -f 5) && [[ $GSUM =~ ^[0-9a-f]{64}$ ]] || end STOP "row.tsv"
run control.log "$C/gibuu_column.py" control "$STORE/weights/$F" "$REPEAT" "$RSUM" "$RTABLE"
IFS=$'\t' read -r _ _ _ GFILE _ <<< "$(tail -n 1 "$C/row.tsv")"
run counts.log "$C/gibuu_column.py" counts "$GFILE" "$GSUM" "$STORE/events.h5"
mkdir "$W" "$W/weights" "$W/factor-parts" && ln -s "$STORE/events.h5" "$STORE/edges.npz" "$W/" || end STOP "the work folder"
for p in "$STORE"/factor-parts/*; do [ "${p##*/}" = "$F.npz" ] || ln -s "$p" "$W/factor-parts/" || end STOP "the links to the parts"; done
run list.log "$C/gibuu_column.py" list "$STORE/list.tsv" "$C/row.tsv" "$W/list.tsv"
run pack.log "$C/pack_weights.py" pack "$W/list.tsv" "$W" "$F"
run verify.log "$C/pack_weights.py" verify "$W/list.tsv" "$W" "$F"
run make-factors.log "$C/pack_weights.py" factors "$W/list.tsv" "$W"
run others.log "$C/gibuu_column.py" others "$STORE/weights/$F" "$W/weights/$F" "$STORE/factors.h5" "$W/factors.h5" "$GSUM"
run factors.log "$C/check_factors.py" "$W/factors.h5" "$W/factor-parts" "$UNFOLDINGS" "$FILES"
MADE="factor-parts/$F.npz factors.h5 list.tsv weights/$F"
(cd "$W" && for f in $MADE; do s=$(dd if="$f" bs=4M status=none | sha256sum) && echo "${s%% *}  $f" || exit 1; done) > "$R/new.sha256" && [ "$(wc -l < "$R/new.sha256")" -eq 4 ] || end STOP "the checksums of the new files"
(umask 027; mkdir "$NEW" && mkdir "$NEW/weights" "$NEW/factor-parts" && for f in $MADE; do cp "$W/$f" "$NEW/$f" || exit 1; done && cp "$R/new.sha256" "$NEW/SHA256SUMS") || end STOP "$NEW is there already, or can't be written"
run new-sums.log "$C/check_sums.py" "$NEW" "$R/new.sha256" 4 "$PER_FILE"
find "$NEW" -type f -exec chmod 0440 {} + || end STOP "chmod"
(cd "$NEW" && stat -c '%s %n' $MADE) > "$R/new.sizes" || end STOP "the sizes of the new files"
say "made: 4 files in $NEW"
# the package as a user will have it: links to the large files, the two new ones among them, and the small ones from this job's folder
mkdir "$R/pkg/weights" && ln -s "$STORE/events.h5" "$NEW/factors.h5" "$C/constants.json" "$R/pkg/" && ln -s "$NEW/weights/$F" "$R/pkg/weights/" || end STOP "the links"
for p in "$STORE"/weights/*; do [ "${p##*/}" = "$F" ] || ln -s "$p" "$R/pkg/weights/" || end STOP "the links to the weights"; done
[ "$(find "$R/pkg/weights" -type l | wc -l)" -eq "$FILES" ] || end STOP "the package hasn't $FILES files of weights"

memory() { local m=0 n; while :; do n=$(cat /proc/[0-9]*/smaps_rollup 2>/dev/null | awk '/^Pss:/ {s += $2} END {print s + 0}'); [ "$n" -le "$m" ] || { m=$n; echo "$m" > "$1"; }; sleep 2; done; }
newbins() {   # newbins <binning> <processes>: one result, its log, its time and the largest memory of all processes together
  local how t0=$SECONDS rc
  [ "$1" = sixteen ] && how=(--sixteen) || how=(--edges "$C/comparison/$1.json")
  memory "$R/memory-$1.txt" & WATCH=$!
  "$PY" -s -B "$C/newbins.py" "$R/pkg" "${how[@]}" --processes "$2" --out "$R/theirs/$1.npz" > "$R/newbins-$1.log" 2>&1; rc=$?
  kill "$WATCH"; wait "$WATCH" 2>/dev/null; WATCH=
  say "newbins $1: rc=$rc, $2 processes, $((SECONDS - t0)) s, at most $(( $(cat "$R/memory-$1.txt" 2>/dev/null || echo 0) / 1024 )) MiB"
  return "$rc"
}
for b in $BINNINGS; do newbins "$b" "$MANY" || end STOP "newbins.py $b"; done
t0=$SECONDS
"$PY" -s -B "$C/ownbins.py" "$R/pkg" --binnings "$C/comparison" --out "$R/own" --processes "$OWN" --unfoldings "$UNFOLDINGS" --events "$EVENTS" > "$R/ownbins.log" 2>&1 || end STOP "ownbins.py"
say "ownbins: $((SECONDS - t0)) s"
(cd "$R" && LC_ALL=C sha256sum theirs/*.npz own/*) > "$R/products.sha256" && [ "$(grep -c '  theirs/' "$R/products.sha256")" -eq 10 ] && [ "$(grep -c '  own/.*[.]npz$' "$R/products.sha256")" -eq 10 ] \
  || end STOP "the results aren't ten and ten"
echo "job=$SLURM_JOB_ID new=$NEW" > "$R/RESULTS" || end STOP "run/RESULTS"
OPEN="checksums: "; t0=$SECONDS
"$PY" -s -B "$C/check_sums.py" "$STORE" "$R/store.sha256" "$MANY" "$PER_FILE" > "$R/sums.log" 2>&1 || end STOP "$OPEN$(tail -n 1 "$R/sums.log")"
say "sums: $(tail -n 1 "$R/sums.log"), $((SECONDS - t0)) s"
end DONE "job=$SLURM_JOB_ID new=$NEW"
END-OF-job.sh
( set -o pipefail; cat > newbins.py ) <<'END-OF-newbins.py' || stop "could not write newbins.py"
#!/usr/bin/env python3
"""Cross section and covariance in bins of your own, from the per-event weights.

    python3 newbins.py PACKAGE --edges BINS.json --out RESULT.npz [--processes 8]
    python3 newbins.py PACKAGE --bin-numbers BINS.npy --quantity NAME [--bins N] [--muon-only] --out RESULT.npz
    python3 newbins.py PACKAGE --sixteen --out RESULT.npz                     the sixteen cells of the analysis note

BINS.json: {"pt": [...], "pz": [...], "eavail": [...], "q3": [...], "W": [...]}, one or more of the five, edges in GeV. The bins
are all combinations; variables that aren't named are summed over. Their order is always pt, pz, eavail, q3, W, whatever the order
in BINS.json, and the last of them runs fastest. The last edge belongs to the last bin; events above it are left out.
BINS.npy: one bin number per event, in the order of events.h5, -1 for none. The program can't see what the numbers were made
from, so NAME says it: some of the five, with commas ("eavail,q3"), or a quantity computed from them ("muon angle"). N is the
number of bins; without it the highest number in the file is the last bin, so empty bins after it are missing in the result. With
--muon-only the bins depend on the muon's momenta alone; every other bin has to give -1 to events without a true q3 or W.
Needs numpy and h5py. PACKAGE is the folder with events.h5, factors.h5, constants.json and weights/*.h5; with some of the
files for the statistical replicas missing, the program uses those that are there and says how many.

RESULT.npz: f (integrated over each bin, cm^2 per nucleon), V_total, V_without_scaling, one matrix V_<term> per term, labels (one
per bin; what each means is in the README), quantity, edges_<variable> for each variable of BINS.json, X (every unfolding's
values, in muon bins with the events without a true q3 or W only for flux and interaction) with names, share_undefined (the part
of f from events without a true q3 or W), share_outside_cells, and share_cut_cells: the part of f in fine cells that your bins
cut, where the division between the bins follows the event weights alone. A bin without an uncertainty has nan in its whole row and column.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import h5py
import numpy as np

AXES = ("pt", "pz", "eavail", "q3", "W")
MUON_AXES = {"pt", "pz"}
UNDEFINED = -9999
OWN_TERMS = ("flux", "interaction")      # with own weights for the events without a true q3 or W, by the factors in constants.json
WARN_SHARE = 0.05
OUTSIDE_MAX = 0.01      # more of a bin's cross section outside the sixteen cells than this: no scaling
AS_OURS = "scaling as in our result"
CARRIED = "scaling carried over, by assumption"
UNTESTED = "not tested in this quantity"
NO_SCALING = "no scaling available: too small by an unknown amount"
EMPTY = "empty"


def stop(msg: str):
    raise SystemExit(f"newbins: {msg}")


def bin_of(x, edges) -> np.ndarray:
    """The bin of each value, -1 outside. The last edge belongs to the last bin."""
    x, e = np.asarray(x, np.float64), np.asarray(edges, np.float64)
    i = np.searchsorted(e, x, side="right") - 1
    i[x == e[-1]] = e.size - 2
    i[i > e.size - 2] = -1
    return i


def bins_from_edges(ev, edges: dict, limits: dict) -> tuple[np.ndarray, int]:
    if not edges or set(edges) - set(AXES):
        stop(f"the bins name {sorted(edges)}; the variables are {AXES}")
    number, n = None, 1
    for a in AXES:
        if a not in edges:
            continue
        e = np.asarray(edges[a], float)
        if e.ndim != 1 or e.size < 2 or not np.all(np.isfinite(e)) or np.any(np.diff(e) <= 0):
            stop(f"the edges of {a} don't increase")
        if e[0] < limits[a][0] or e[-1] > limits[a][1]:
            stop(f"the edges of {a} leave the range {limits[a]} that the measurement covers")
        i = bin_of(ev[a][:], e)
        number = i if number is None else np.where((number >= 0) & (i >= 0), number * (e.size - 1) + i, -1)
        n *= e.size - 1
    return number, n


def column_sums(job) -> list[tuple[str, np.ndarray]]:
    """For each unfolding of one file: its value in every bin. It comes from the events of the fine grid; for the unfoldings named in
    `own`, the events without a true q3 or W are added, with that unfolding's own weights and factor per pt row."""
    path, package, number_file, n, own, pt_edges = job
    number = np.load(number_file, mmap_mode="r")
    with h5py.File(package / "events.h5") as ev:
        cell = ev["cell"][:]
        off = np.flatnonzero((number >= 0) & (cell < 0))
        row_off = bin_of(ev["pt"][:][off], pt_edges)
    use = (number >= 0) & (cell >= 0)
    b, c = np.asarray(number[use]), cell[use]
    out = []
    with h5py.File(package / "factors.h5") as fa, h5py.File(path) as f:
        row = {k: i for i, k in enumerate(fa["names"].asstr()[:])}
        n_fine, cells = int(fa.attrs["fine_cells"]), fa["cells"][:]
        for name in f:
            if name not in row:
                stop(f"{path.name}: {name} has no factors")
            w = f[name][:]
            if w.shape != cell.shape:
                stop(f"{path.name}: {name} has {w.size} rows; the event table has {cell.size}")
            w_off, w = w[off].astype(np.float64), w[use].astype(np.float64)
            if not np.all(np.isfinite(w)):
                stop(f"{path.name}: {name} has no value for an event of the fine grid")
            phi = np.zeros(n_fine)
            phi[cells] = fa["phi"][row[name]]
            x = np.bincount(b, weights=w * phi[c], minlength=n)
            if name in own:
                if not np.all(np.isfinite(w_off)):
                    stop(f"{path.name}: {name} has no own weight for an event without a true q3 or W")
                x += np.bincount(number[off], weights=w_off * np.array(own[name])[row_off], minlength=n)
            out.append((name, x))
    return out


def spread(x: np.ndarray, weights=None) -> np.ndarray:
    """Mean of the squared deviations from the (weighted) mean."""
    w = np.ones(len(x)) if weights is None else np.asarray(weights, float)
    z = x - (w[:, None] * x).sum(axis=0) / w.sum()
    return (z.T * w) @ z / w.sum()


def terms(x: dict, k: dict) -> dict[str, np.ndarray]:
    """The terms of the covariance. x: name -> values in the bins; k: constants.json. The scaling isn't among them."""
    f, g = x["central"], k["groups"]
    ff = np.outer(f, f)
    rep = np.array([x[n] for n in g["statistics"] if n in x])
    if len(rep) < 2:
        stop("no statistical replicas")
    out = {"statistics": np.atleast_2d(np.cov(rep, rowvar=False, ddof=1))}
    for term in ("flux", "interaction", "detector", "shifted_kinematics", "response"):
        out[term] = sum(spread(np.array([x[n] for n in names]), k["flux_weights"] if term == "flux" else None)
                        for names in g[term].values())
    out["normalization"] = k["normalization"] ** 2 * ff
    undefined = []
    for n in (g["shape_reference"], *(f"truth_{p}" for p in k["period_exposure"])):
        term = "starting_shape" if n == g["shape_reference"] else "run_periods"
        for i in np.flatnonzero((x[n] <= 0) & (f > 0)):              # a ratio to nothing: our own program refuses such a bin
            print(f"WARNING: bin {i} holds no simulated events of {n}: V_{term} and the totals are nan there", flush=True)
            undefined.append((term, i))
    s = np.array([np.divide(x[n], x[g["shape_reference"]], out=np.ones(f.size), where=x[g["shape_reference"]] > 0) - 1
                  for n in g["starting_shape"]])
    out["starting_shape"] = s.T @ s * ff
    share = k["period_exposure"]
    r = {p: np.divide(x[f"period_{p}"], x[f"truth_{p}"], out=np.zeros(f.size), where=x[f"truth_{p}"] > 0) for p in share}
    mean = sum(share[p] * r[p] for p in share)
    v2 = sum(v * v for v in share.values())
    d = {p: np.divide(r[p], mean, out=np.ones(f.size), where=mean > 0) - 1 for p in share}
    out["run_periods"] = v2 / (1 - v2) * sum(share[p] * np.outer(d[p], d[p]) for p in share) * ff
    for term, i in undefined:
        out[term][i, :] = out[term][:, i] = np.nan
    return out


def scaling(region, number, n, value, k: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The covariance that the scaling adds, W D W^T: W is the share of each of the sixteen cells' cross section that lies in the
    bin, from the central result. Also: is each bin a sum of whole cells, and which share of it lies outside the cells."""
    in_bin, in_cell = number >= 0, region >= 0
    both = in_bin & in_cell
    pair = number[both] * 16 + region[both]
    part = np.bincount(pair, weights=value[both], minlength=16 * n).reshape(n, 16)
    whole = np.bincount(region[in_cell], weights=value[in_cell], minlength=16)
    if not np.all(whole > 0):
        stop(f"cell {int(np.argmin(whole > 0))} of the sixteen has no cross section: this package isn't complete")
    W = part / whole
    events = np.bincount(pair, minlength=16 * n).reshape(n, 16)
    sums = np.all((events == 0) | (events == np.bincount(region[in_cell], minlength=16)), axis=1)
    beside = np.bincount(number[in_bin & ~in_cell], weights=value[in_bin & ~in_cell], minlength=n)
    outside = np.divide(beside, beside + part.sum(axis=1), out=np.zeros(n), where=beside + part.sum(axis=1) > 0)
    return W @ np.array(k["scaling_16"]) @ W.T, sums & (beside == 0), outside


def cut_cells(cell, number, value, n: int, fine_cells: int) -> np.ndarray:
    """The part of each bin's cross section in fine cells whose events don't all have the same bin number."""
    on = cell >= 0
    c, b, v = cell[on], number[on], value[on]
    one = np.full(fine_cells, -1, np.int64)
    one[c] = b                                       # the number of one event of the cell; a cell is cut if another event has another
    cut = np.zeros(fine_cells, bool)
    cut[c[b != one[c]]] = True
    here = b >= 0
    whole = np.bincount(b[here], weights=v[here], minlength=n)
    here &= cut[c]
    return np.divide(np.bincount(b[here], weights=v[here], minlength=n), whole, out=np.zeros(n), where=whole > 0)


def run(package: Path, number, n: int, muon_only: bool, quantity: str, out: Path, processes: int, by_number: bool = False,
        edges: dict | None = None) -> dict:
    k = json.loads((package / "constants.json").read_text())
    files = sorted((package / "weights").glob("*.h5"))
    with h5py.File(package / "events.h5") as ev:
        off = ev["cell"][:] < 0
        if np.any(off & (ev["q3"][:] != UNDEFINED) & (ev["W"][:] != UNDEFINED)):
            stop("an event outside the fine grid has both a true q3 and a true W")
    inside = int(np.count_nonzero(number[off] >= 0))
    if by_number and not muon_only and inside:
        stop(f"{inside} events without a true q3 or W have a bin number. If the bins depend on the muon's momenta alone, say "
             "--muon-only; otherwise give these events -1")
    held = {}
    for p in files:
        with h5py.File(p) as h:
            for name in h:
                if name in held:
                    stop(f"{name} is in two files")
                held[name] = p
    g = k["groups"]
    need = {"central", g["shape_reference"], *g["starting_shape"], *(f"{a}_{p}" for a in ("period", "truth") for p in k["period_exposure"])}
    need |= {m for t in ("flux", "interaction", "detector", "shifted_kinematics", "response") for names in g[t].values() for m in names}
    if need - set(held):
        stop(f"{len(need - set(held))} unfoldings are missing, e.g. {sorted(need - set(held))[0]}")
    # in muon bins these unfoldings have their own part from the events without a true q3 or W; all others get the bin's factor below
    own = {}
    if muon_only:
        if "own_factor_by_pt" not in k:
            stop("constants.json doesn't hold the factors for the events without a true q3 or W of flux and interaction")
        own = k["own_factor_by_pt"]
        if own is None:                         # said so in the file, never by default
            print("TRIAL: every term gets the bin's factor for the events without a true q3 or W, as in the covariance before January 2027. "
                  "Not for the released covariance", flush=True)
            own = {}
    if own and set(own) != {m for t in OWN_TERMS for names in g[t].values() for m in names}:
        stop("constants.json has own factors for other unfoldings than those of flux and interaction")
    n_rep = sum(m in held for m in g["statistics"])
    print(f"{len(held)} unfoldings, {n_rep} of {len(g['statistics'])} statistical replicas", flush=True)
    if n_rep <= n:
        print(f"WARNING: {n_rep} replicas for {n} bins: the statistical matrix can't be inverted", flush=True)
    handle, tmp = tempfile.mkstemp(suffix=".bins.npy", dir=out.parent)         # a new name, so that no file of yours is touched
    os.close(handle)
    x: dict[str, np.ndarray] = {}
    try:
        np.save(tmp, number.astype(np.int64))
        with ProcessPoolExecutor(processes) as pool:
            for part in pool.map(column_sums, [(p, package, tmp, n, own, k["pt_edges_fine"]) for p in files]):
                x.update(part)
    finally:
        os.unlink(tmp)
    V = terms(x, k)
    with h5py.File(package / "events.h5") as ev, h5py.File(package / "factors.h5") as fa:
        cell = ev["cell"][:]
        with h5py.File(held["central"]) as h:
            w = h["central"][:].astype(np.float64)
        phi = np.zeros(int(fa.attrs["fine_cells"]))
        phi[fa["cells"][:]] = fa["phi"][list(fa["names"].asstr()[:]).index("central")]
        value = np.where(cell >= 0, w * phi[cell], 0.0)
        # the events without a true q3 or W: in the central value of muon bins; in the spread only of the unfoldings in `own`
        off = cell < 0
        plain = w * np.array(k["factor_by_pt"])[bin_of(ev["pt"][:], k["pt_edges_fine"])]     # as our muon bins: the same factor for all
        extra_value = plain[off]
        inside = number[off] >= 0
        extra = np.bincount(number[off][inside], weights=extra_value[inside], minlength=n)
        every = np.bincount(number[number >= 0], weights=plain[number >= 0], minlength=n)
        region = np.where(cell >= 0, np.array(k["region_of_fine_cell"])[cell], -1)
        V["scaling"], whole_cells, outside = scaling(region, number, n, value, k)
        share_cut = cut_cells(cell, number, value, n, phi.size)
    g_b = x["central"]
    if muon_only:
        f = every
        s = np.divide(f, g_b, out=np.full(n, np.nan), where=g_b > 0)
        share = np.divide(extra, f, out=np.zeros(n), where=f > 0)
        V = {t: m if own and t in OWN_TERMS else m * np.outer(s, s) for t, m in V.items()}
        for i in np.flatnonzero(share > WARN_SHARE):
            print(f"WARNING: bin {i}: {100 * share[i]:.1f} % comes from events without a true q3 or W; their relative uncertainty is taken from the bin's other events"
                  + (", except for flux and interaction" if own else ""))
    else:
        f, share = g_b, np.zeros(n)
        left = extra_value.sum() / (value.sum() + extra_value.sum())
        print(f"events without a true q3 or W are left out: {100 * left:.4f} % of the total cross section")
    if share_cut.any():
        i = int(np.argmax(share_cut))
        print(f"your bins cut fine cells: in {np.count_nonzero(share_cut)} of {n} bins, at most {100 * share_cut[i]:.1f} % of the cross section (bin {i}) lies in such cells. "
              "There the division between the bins follows the event weights alone; see share_cut_cells and the README")
    empty, alone = g_b <= 0, outside > OUTSIDE_MAX
    other = "" if set(quantity.split(",")) <= set(AXES) else f"; {UNTESTED}"
    labels = [EMPTY if empty[i] else NO_SCALING + other if alone[i] else (AS_OURS if whole_cells[i] and share[i] == 0 else CARRIED + other)
              for i in range(n)]
    base = sum(m for t, m in V.items() if t != "scaling")
    total = base + V["scaling"]
    for m, none in ((base, empty), (V["scaling"], empty | alone), (total, empty | alone)):
        m[none, :] = m[:, none] = np.nan
    result = {"f": f, "V_total": total, "V_without_scaling": base, **{f"V_{t}": m for t, m in V.items()},
              "labels": np.array(labels), "quantity": np.array(quantity), "share_undefined": share, "share_outside_cells": outside, "share_cut_cells": share_cut,
              "names": np.array(sorted(x)), "X": np.array([x[m] for m in sorted(x)]),
              **{f"edges_{a}": np.asarray(edges[a], float) for a in AXES if a in (edges or {})}}
    several = "," in quantity and edges
    print(f"{n} bins in: {quantity}" + (" (in this order; the last one runs fastest)" if several else ""))
    for label in dict.fromkeys(labels):
        where = [i for i in range(n) if labels[i] == label]
        print(f'"{label}": {"all bins" if len(where) == n else "bins " + ", ".join(map(str, where))}')
    np.savez(out, **result)
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("package", type=Path)
    how = ap.add_mutually_exclusive_group(required=True)
    how.add_argument("--edges", type=Path)
    how.add_argument("--bin-numbers", type=Path)
    how.add_argument("--sixteen", action="store_true")
    ap.add_argument("--muon-only", action="store_true", help="with --bin-numbers: the bins depend on pt and pz alone")
    ap.add_argument("--bins", type=int, help="with --bin-numbers: how many bins there are, so that empty ones at the end are kept")
    ap.add_argument("--quantity", help="with --bin-numbers: what the bin numbers were made from")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--processes", type=int, default=4)
    a = ap.parse_args(argv)
    if a.out.suffix != ".npz" or a.out.exists():
        stop(f"{a.out} must be a new .npz file")
    if bool(a.quantity and a.quantity.strip()) != bool(a.bin_numbers) or ((a.muon_only or a.bins is not None) and not a.bin_numbers):
        stop("--bin-numbers needs --quantity NAME; --quantity, --bins and --muon-only belong to --bin-numbers")
    k, edges = json.loads((a.package / "constants.json").read_text()), None
    with h5py.File(a.package / "events.h5") as ev:
        if a.sixteen:
            cell = ev["cell"][:]
            number, n, muon = np.where(cell >= 0, np.array(k["region_of_fine_cell"])[cell], -1), 16, False
            quantity = ",".join(AXES)
        elif a.edges:
            edges = json.loads(a.edges.read_text())
            number, n = bins_from_edges(ev, edges, k["limits"])
            muon = set(edges) <= MUON_AXES
            quantity = ",".join(x for x in AXES if x in edges)
        else:
            number = np.load(a.bin_numbers)
            if number.shape != ev["cell"].shape or number.dtype.kind not in "iu" or number.min() < -1:
                stop("the bin numbers must be one integer per event, -1 for none")
            quantity = ",".join(q.strip() for q in a.quantity.split(","))
            five = set(quantity.split(",")) & set(AXES)
            n, muon = int(number.max()) + 1, a.muon_only or (bool(five) and set(quantity.split(",")) <= MUON_AXES)
            if n < 1:
                stop("no event has a bin")
            if a.bins is None:
                print(f"{n} bins found: the highest bin number is {n - 1}. If you have empty bins after it, give the number of bins with --bins")
            elif a.bins < n:
                stop(f"--bins {a.bins}, but the highest bin number is {n - 1}; with {a.bins} bins it can be {a.bins - 1} at most")
            else:
                n = a.bins
            if muon and five - MUON_AXES:
                stop(f"--muon-only, but the bins are made from {quantity}")
    run(a.package, number, n, muon, quantity, a.out, a.processes, by_number=bool(a.bin_numbers), edges=edges)
    return 0


if __name__ == "__main__":
    sys.exit(main())
END-OF-newbins.py
( set -o pipefail; cat > ownbins.py ) <<'END-OF-ownbins.py' || stop "could not write ownbins.py"
#!/usr/bin/env python3
"""An outside user's own program for version 2's weights package, for the run on the real files (coverage-139, 2026-12-28).

    ownbins.py PACKAGE_DIR --binnings DIR --out NEW_DIR --processes N [--unfoldings 2204] [--events 32849103]

DIR holds nine files, <name>.json, with edges as newbins.py's --edges takes them. The tenth binning is the sixteen cells. For each binning NEW_DIR/<name>.npz
holds f, V_<source> for every source, V_total, V_without_scaling, X (each unfolding's value in each bin; in muon bins flux and interaction with the events that
have no true q3 or W) with names, labels, and the edges.

Written from the package's README alone; newbins.py was never opened. It uses nothing of it.

It prints progress and counts, and no value of a cross section, a weight or a matrix. It stops with exit code 2 and writes no result if anything is missing or
isn't as the README says: a file, an unfolding, a column's length, a value that isn't finite where it has to be, a process that was killed. NEW_DIR appears only
when all ten binnings are complete.

A bin that has events, but none of one of the three run periods, gets nan for the run-period term and the two sums, and the log names it.
"""
import argparse
import glob
import json
import multiprocessing as mp
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")
import h5py  # noqa: E402
import numpy as np  # noqa: E402

OBS = ("pt", "pz", "eavail", "q3", "W")
EDGED = ("pt_pz", "pt", "pz", "total", "eavail", "q3", "W", "eavail_q3", "eavail_W")
SOURCES = ("statistics", "flux", "interaction", "detector", "shifted_kinematics", "response", "normalization", "starting_shape", "run_periods", "scaling")
OWN = ("flux", "interaction")                   # their unfoldings have weights of their own for the events without a true q3 or W


class Stop(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Stop(why)


def digitize(x, edges):
    """Bins [e_k, e_k+1), the last one closed; the stored single-precision values are compared in double precision."""
    e = np.asarray(edges, float)
    n = np.searchsorted(e, x, side="right") - 1
    n[x == e[-1]] = e.size - 2
    n[(x < e[0]) | (x > e[-1])] = -1
    return n


def read(h5, name, size=None):
    need(name in h5, f"{os.path.basename(h5.filename)} has no {name}")
    v = h5[name][:]
    need(v.ndim == 1 and (size is None or v.size == size), f"{name} has another length than the events")
    return v


class Package:
    def __init__(self, d):
        self.c = json.load(open(os.path.join(d, "constants.json")))
        with h5py.File(os.path.join(d, "events.h5"), "r") as f:
            cell = read(f, "cell").astype(np.int64)
            self.n = cell.size
            self.ev = {k: read(f, k, self.n).astype(float) for k in OBS}
        with h5py.File(os.path.join(d, "factors.h5"), "r") as f:
            self.names = [x.decode() if isinstance(x, bytes) else str(x) for x in f["names"][:]]
            cells, n_fine, self.phi = f["cells"][:], int(f.attrs["fine_cells"]), f["phi"][:].astype(float)
        need(all(np.isfinite(v).all() for v in self.ev.values()), "an observable isn't finite")
        need(len(set(self.names)) == len(self.names) and self.phi.shape == (len(self.names), cells.size), "factors.h5 doesn't fit together")
        self.has = cell >= 0
        self.undefined = (self.ev["q3"] == -9999) | (self.ev["W"] == -9999)
        need(np.array_equal(self.has, ~self.undefined), "the events without a fine cell are not the ones without a true q3 or W")
        need(cell.max() < n_fine, "a fine cell's number is too high")
        where = np.full(n_fine, -1)
        where[cells] = np.arange(cells.size)
        self.col = where[cell[self.has]]
        need((self.col >= 0).all(), "an event's fine cell has no factor")
        self.region = np.asarray(self.c["region_of_fine_cell"])[cell[self.has]]
        need(len(self.c["region_of_fine_cell"]) == n_fine and self.region.min() >= -1 and self.region.max() <= 15, "region_of_fine_cell doesn't fit")
        self.pt_row = digitize(self.ev["pt"], self.c["pt_edges_fine"])
        need((self.pt_row >= 0).all(), "an event's transverse momentum lies outside pt_edges_fine")
        self.at = {}
        for p in sorted(glob.glob(os.path.join(d, "weights", "*.h5"))):
            with h5py.File(p, "r") as f:
                for k in f:
                    need(k not in self.at, f"{k} is there twice")
                    need(f[k].shape == (self.n,), f"{k} has another length than the events")
                    self.at[k] = p
        self.groups()

    def groups(self):
        """The unfoldings of each source; every one has to be there, once, and nothing else."""
        g, e = self.c["groups"], self.c["period_exposure"]
        self.sets = {"statistics": [list(g["statistics"])], **{s: [list(v) for v in g[s].values()] for s in ("flux", "interaction", "detector", "shifted_kinematics", "response")}}
        self.shapes, self.reference = list(g["starting_shape"]), g["shape_reference"]
        want = ["central", self.reference, *self.shapes, *(f"{a}_{p}" for a in ("period", "truth") for p in e), *(m for s in self.sets.values() for v in s for m in v)]
        need(len(set(want)) == len(want), "an unfolding belongs to two sources")
        for where, there in (("weights/", self.at), ("factors.h5", self.names)):
            gone, more = sorted(set(want) - set(there)), sorted(set(there) - set(want))
            need(not gone and not more, f"{where}: {len(gone)} unfoldings are missing {gone[:5]}, {len(more)} belong to no source {more[:5]}")
        own = {m for s in OWN for v in self.sets[s] for m in v}
        need(set(self.c["own_factor_by_pt"]) >= own, "own_factor_by_pt lacks an unfolding of flux or interaction")
        self.own = {m: np.asarray(self.c["own_factor_by_pt"][m], float) for m in own}
        need(len(self.c["flux_weights"]) == sum(map(len, self.sets["flux"])) and len(self.sets["flux"]) == 1, "flux_weights doesn't fit the flux unfoldings")
        need(abs(sum(e.values()) - 1) < 1e-9, "the periods' shares of the exposure don't add up to one")
        self.want = want


class Binning:
    """The number of each event's bin, n for none: apart for events with a fine cell and for the others, which count in bins of the muon's momenta only."""

    def __init__(self, P, edges):
        self.edges = edges
        if edges is None:
            self.n, self.muon = 16, False
            k = P.region.copy()
            self.other = np.full(int(P.undefined.sum()), 16)
        else:
            keys = [o for o in OBS if o in edges]
            need(keys and len(keys) == len(edges), "the edges name an unknown observable")
            need(all(len(v) > 1 and np.isfinite(v).all() and (np.diff(v) > 0).all() for v in edges.values()), "edges that don't increase")
            self.muon, self.n = set(keys) <= {"pt", "pz"}, 1
            num, bad = np.zeros(P.n, np.int64), np.zeros(P.n, bool)
            for o in keys:                                           # C order, always in the order of OBS
                x = digitize(P.ev[o], edges[o])
                bad |= x < 0
                num = num * (len(edges[o]) - 1) + x
                self.n *= len(edges[o]) - 1
            num[bad] = self.n
            k = num[P.has]
            self.other = num[P.undefined] if self.muon else np.full(int(P.undefined.sum()), self.n)
        k[k < 0] = self.n
        self.k = k


_P = _B = None


def add(k, v, n):
    return np.bincount(k, v, n + 1)[:n]


def sums(name):
    """One unfolding: {binning: (x over the events with a fine cell, the part of the others by its own factor or None, and for central f and the others' part)}."""
    P = _P
    with h5py.File(P.at[name], "r") as f:
        w = read(f, name, P.n).astype(float)
    y = w[P.has]
    need(np.isfinite(y).all(), f"{name}: an event with a fine cell has no finite weight")
    central = name == "central"
    everyone = None
    if central:
        need(np.isfinite(w).all(), "central: an event has no finite weight")
        everyone = w * np.asarray(P.c["factor_by_pt"], float)[P.pt_row]
        with_cell, without = everyone[P.has], everyone[P.undefined]
    rest = None
    if name in P.own:
        rest = w[P.undefined] * P.own[name][P.pt_row[P.undefined]]
        need(np.isfinite(rest).all(), f"{name}: an event without a true q3 or W has no finite weight")
    del w
    y *= P.phi[P.names.index(name)][P.col]
    need(np.isfinite(y).all(), f"{name}: a factor isn't finite")
    out = {}
    for b, B in _B.items():
        x = add(B.k, y, B.n)
        more = add(B.other, rest, B.n) if B.muon and rest is not None else None
        f = None
        if central:
            u = add(B.other, without, B.n)
            f = (add(B.k, with_cell, B.n) + u, u) if B.muon else (x, np.zeros(B.n))
        out[b] = (x, more, f)
    if not central:
        return name, out, None
    shared = {}
    for b, B in _B.items():                                          # what the scaling needs: the central result by bin and by cell of the sixteen
        inside = (B.k < B.n) & (P.region >= 0)
        key = B.k[inside] * 16 + P.region[inside]
        shared[b] = (np.bincount(key, y[inside], B.n * 16).reshape(B.n, 16), np.bincount(key, minlength=B.n * 16).reshape(B.n, 16),
                     np.bincount(B.k[P.region < 0], minlength=B.n + 1)[:B.n])
    r = P.region >= 0
    shared[None] = (np.bincount(P.region[r], y[r], 16), np.bincount(P.region[r], minlength=16))
    return name, out, shared


def S(X, u=None):
    u = np.ones(len(X)) if u is None else np.asarray(u, float)
    d = X - u @ X / u.sum()
    return (d * u[:, None]).T @ d / u.sum()


def matrices(P, b, B, got, shared):
    n, c = B.n, P.c
    x = {m: v[b][0] for m, v in got.items()}
    full = {m: v[b][0] + (0 if v[b][1] is None else v[b][1]) for m, v in got.items()}
    f, others = got["central"][b][2]
    f0 = x["central"]
    rows = lambda ns, y: np.array([y[m] for m in ns])  # noqa: E731
    with np.errstate(divide="ignore", invalid="ignore"):
        s = f / f0 if B.muon else np.ones(n)
        V = {"statistics": np.cov(rows(P.sets["statistics"][0], x), rowvar=False, ddof=1).reshape(n, n), "flux": S(rows(P.sets["flux"][0], full), c["flux_weights"]),
             "interaction": sum(S(rows(v, full)) for v in P.sets["interaction"])}
        for k in ("detector", "shifted_kinematics", "response"):
            V[k] = sum(S(rows(v, x)) for v in P.sets[k])
        V["normalization"] = np.outer(c["normalization"] * f0, c["normalization"] * f0)
        d = [x[m] / x[P.reference] - 1 for m in P.shapes]
        V["starting_shape"] = np.outer(f0, f0) * sum(np.outer(y, y) for y in d)
        e = c["period_exposure"]
        r = {p: x[f"period_{p}"] / x[f"truth_{p}"] for p in e}
        mean, sq = sum(e[p] * r[p] for p in e), sum(y * y for y in e.values())
        V["run_periods"] = np.outer(f0, f0) * sq / (1 - sq) * sum(e[p] * np.outer(r[p] / mean - 1, r[p] / mean - 1) for p in e)
        part, count, out_of_all = shared[b]
        whole_x, whole_n = shared[None]
        W = part / whole_x
        V["scaling"] = W @ np.asarray(c["scaling_16"], float) @ W.T
        if B.muon:
            for k in V:
                if k not in OWN:
                    V[k] = V[k] * np.outer(s, s)
        outside = 1 - part.sum(1) / f0                               # among the events with a fine cell
        undefined = others / f
    events = np.bincount(B.k, minlength=n + 1)[:n]
    empty = events == 0                                              # also a muon bin that holds only events without a true q3 or W; its f stays
    whole = ((count == 0) | (count == whole_n)).all(1) & (out_of_all == 0)
    none = ~empty & (outside > 0.01)
    labels = np.where(empty, "empty", np.where(none, "no scaling", np.where(whole, "as in our result", "carried over")))
    without = sum(V[k] for k in SOURCES if k != "scaling")
    total = without + V["scaling"]
    without[empty, :] = without[:, empty] = np.nan
    gone = empty | none
    total[gone, :] = total[:, gone] = np.nan
    lacking = ~empty & np.any([x[f"truth_{p}"] == 0 for p in c["period_exposure"]], axis=0)        # no event of a run period: the README defines no ratio there
    good = np.ix_(~empty & ~lacking, ~empty & ~lacking)
    need(np.isfinite(f).all() and np.isfinite(without[good]).all() and np.isfinite(V["scaling"][good]).all() and np.isfinite(total[np.ix_(~gone & ~lacking, ~gone & ~lacking)]).all()
         and all(np.isfinite(V[k][np.ix_(~empty, ~empty)]).all() for k in V if k != "run_periods"),
         f"{b}: a bin with events has no finite result")
    return {"f": f, "V_total": total, "V_without_scaling": without, **{f"V_{k}": V[k] for k in SOURCES}, "X": rows(P.want, full), "names": np.array(P.want), "labels": labels, "lacks_a_period": lacking,
            "share_outside_cells": outside, "share_undefined": undefined, **({f"edges_{o}": np.asarray(v, float) for o, v in B.edges.items()} if B.edges else {})}


def binnings(d):
    there = sorted(os.path.basename(p) for p in glob.glob(os.path.join(d, "*.json")))
    need(there == sorted(f"{n}.json" for n in EDGED), f"{d} doesn't hold exactly the nine files with edges")
    out = {n: json.load(open(os.path.join(d, f"{n}.json"))) for n in EDGED}
    return {**out, "sixteen": None}


def main():
    global _P, _B
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("package")
    p.add_argument("--binnings", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--processes", type=int, required=True)
    p.add_argument("--unfoldings", type=int)
    p.add_argument("--events", type=int)
    a = p.parse_args()
    t0 = time.monotonic()
    say = lambda x: print(f"{time.monotonic() - t0:7.0f} s  {x}", flush=True)  # noqa: E731
    os.umask(0o077)
    part = a.out.rstrip("/") + f".partial-{os.getpid()}"
    try:
        need(not os.path.exists(a.out), f"{a.out} exists")
        need(a.processes > 0, "no process")
        edges = binnings(a.binnings)
        _P = Package(a.package)
        need(a.events in (None, _P.n), f"{_P.n} events, not {a.events}")
        need(a.unfoldings in (None, len(_P.want)), f"{len(_P.want)} unfoldings, not {a.unfoldings}")
        _B = {n: Binning(_P, v) for n, v in edges.items()}
        _P.ev = None                                                 # not needed any more
        say(f"{_P.n} events, {int(_P.undefined.sum())} without a true q3 or W; {len(_P.want)} unfoldings; bins {({n: B.n for n, B in _B.items()})}")
        got, shared, step = {}, None, max(1, len(_P.want) // 20)
        with ProcessPoolExecutor(a.processes, mp_context=mp.get_context("fork")) as pool:
            jobs = [pool.submit(sums, m) for m in sorted(_P.want, key=lambda m: (_P.at[m], m))]
            try:
                for j in as_completed(jobs):
                    name, x, more = j.result()
                    got[name] = x
                    shared = more or shared
                    if len(got) % step == 0:
                        say(f"{len(got)} of {len(jobs)} unfoldings")
            except BaseException:
                pool.shutdown(wait=False, cancel_futures=True)
                raise
        need(set(got) == set(_P.want) and shared is not None, "an unfolding has no result")
        done = {b: matrices(_P, b, B, got, shared) for b, B in _B.items()}
        for b, x in done.items():
            if x["lacks_a_period"].any():
                say(f"{b}: no event of one of the run periods in bins {np.flatnonzero(x['lacks_a_period']).tolist()}; their run-period term and sums are nan")
        os.mkdir(part)
        for b, x in done.items():
            np.savez(os.path.join(part, f"{b}.npz"), **x)
        os.rename(part, a.out)
        say(f"OK: {len(done)} binnings written")
        return 0
    except BrokenProcessPool:
        say("STOP a process was killed; the memory may have been too small")
    except Stop as x:
        say(f"STOP {x}")
    except (OSError, KeyError, ValueError, TypeError, IndexError, MemoryError) as x:
        say(f"STOP {type(x).__name__}: {str(x)[:200]}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
END-OF-ownbins.py
( set -o pipefail; cat > pack_weights.py ) <<'END-OF-pack_weights.py' || stop "could not write pack_weights.py"
#!/usr/bin/env python3
"""Packs per-event weight files into the release's HDF5 files, and reads them back. No value is printed.

    python3 pack_weights.py rows   LIST CENTRAL_TABLE SHA256 OUT_DIR     own event tables against the central one -> OUT_DIR/rows/<table>.npy
    python3 pack_weights.py events CENTRAL_TABLE SHA256 OUT_DIR          OUT_DIR/events.h5
    python3 pack_weights.py pack   LIST OUT_DIR FILE                     OUT_DIR/weights/FILE and OUT_DIR/factor-parts/FILE.npz
    python3 pack_weights.py verify LIST OUT_DIR FILE                     a separate process: each column against its source, bit for bit
    python3 pack_weights.py factors LIST OUT_DIR                         OUT_DIR/factors.h5 from all parts

LIST is a tab-separated file with the header COLUMNS; paths in full. One row per unfolding (kind w) or per run period's simulated
truth (kind truth: the column is the prior weight of its own table). `product` may be ARCHIVE.tar!MEMBER, a file inside an archive. `table` is "central" or the full path of the file's own table.
`scale` is "-" or a .npy with one number per pT row of the fine grid, multiplied into the factors (the MINOS energy scale).
A file whose checksum, length, order, or type isn't the listed one stops the program; nothing is overwritten. Each source is read once
into memory: the bytes that are compared with the checksum are the bytes that are used. A file on scratch keeps its access time.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sys
import tarfile
from pathlib import Path

import h5py
import numpy as np

COLUMNS = ("name", "file", "kind", "path", "sha256", "table", "table_sha256", "product", "product_sha256", "scale", "scale_sha256")
TRUTH = ("truth_pt", "truth_pz", "truth_eavail", "truth_q3", "truth_W")
SHORT = dict(zip(TRUTH, ("pt", "pz", "eavail", "q3", "W")))
CHUNK = 1 << 20


def packed(n: int) -> dict:
    return {"chunks": (min(CHUNK, n),), "shuffle": True, "compression": "gzip", "compression_opts": 4}


def stop(msg: str):
    raise SystemExit(f"pack_weights: {msg}")


def say(line: str) -> None:
    """One write per line: 21 processes share a log, and print() writes the line's end on its own."""
    sys.stdout.write(line + "\n")


def sha(path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


NEGATIVE, NEGATIVE_MAX = ("HighQ2_1", "LowQ2_1"), 1e-4      # the two variations with negative weights (EXCEPTION-20260927-s5p-pilot-negative-rate-resubmission.md), and the
                                                             # largest accepted sum of them, as a share of the column's sum
SCRATCH = "/pscratch/"           # files here are read without a new access time; whether the project space allows that from a node is unknown


def pinned(path: str, digest: str):
    """The npz or npy, after its checksum was compared. ARCHIVE.tar!MEMBER is a file inside an archive; the checksum is the member's."""
    if not os.path.isabs(path):
        stop(f"{path} isn't a full path")
    file, _, member = path.partition("!")
    keep = os.O_NOATIME if file.startswith(SCRATCH) else 0
    with open(file, "rb", opener=lambda p, flags: os.open(p, flags | keep)) as f:
        if member:
            with tarfile.open(fileobj=f, mode="r:") as t:
                found = [m for m in t if m.name == member]
                if len(found) != 1 or not found[0].isfile():
                    stop(f"{path}: the archive holds {len(found)} such files, not one")
                raw = t.extractfile(found[0]).read()
        else:
            raw = f.read()
    if hashlib.sha256(raw).hexdigest() != digest:
        stop(f"{path}: another checksum than listed")
    return np.load(io.BytesIO(raw), allow_pickle=False)


def read_list(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        r = csv.DictReader(f, delimiter="\t")
        if tuple(r.fieldnames or ()) != COLUMNS:
            stop(f"{path} has the columns {r.fieldnames}")
        rows = list(r)
    names = [x["name"] for x in rows]
    if not rows or len(set(names)) != len(names) or any(None in x.values() or "" in x.values() for x in rows):
        stop(f"{path}: no rows, an empty field or a name twice")
    if any(x["kind"] not in ("w", "truth") or Path(x["file"]).name != x["file"] or not x["file"].endswith(".h5") for x in rows):
        stop(f"{path}: an unknown kind or file name")
    once = [x["sha256"] for x in rows if x["name"] != "tune_v1"]        # Tune v1 is the central unfolding again
    if len(set(once)) != len(once):
        stop(f"{path}: one checksum stands for two unfoldings")
    return rows


def new(path: Path) -> Path:
    if os.path.lexists(path):
        stop(f"{path} exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


# ------------------------------------------------------------------------------------------------------ rows and events

def key(table) -> np.ndarray:
    """One 64-bit number per row from the bits of the five true variables."""
    k = np.zeros(table["entry"].size, np.uint64)
    for c in TRUTH:
        k = (k ^ table[c].view(np.uint32)) * np.uint64(0x9E3779B97F4A7C15)
        k ^= k >> np.uint64(29)
    return k


def same_rows(central, own, rows) -> bool:
    """Are these rows of `central`, in rising order, the rows of `own`: the same five values, bit for bit?"""
    return (rows.size == own["entry"].size and not np.any(np.diff(rows) <= 0)
            and all(np.array_equal(central[c][rows].view(np.uint32), own[c].view(np.uint32)) for c in TRUTH))


def place(central, own) -> np.ndarray | None:
    """For each row of `own` its row in `central`: the same five values, bit for bit, in the same order. None if there is none."""
    a, b = key(central), key(own)
    order = np.argsort(a, kind="stable")
    s = a[order]
    lo, hi = np.searchsorted(s, b, "left"), np.searchsorted(s, b, "right")
    if np.any(lo == hi):
        return None
    rows, last, many = order[lo], -1, np.flatnonzero(hi - lo > 1)
    if many.size:                                   # equal values: the first place after the row before
        rows = rows.copy()
        for i in many:
            last = rows[i - 1] if i else -1
            c = order[lo[i]:hi[i]]
            c = c[c > last]
            if not c.size:
                return None
            rows[i] = c[0]
    return rows if same_rows(central, own, rows) else None


def cmd_rows(listing: Path, table: str, digest: str, out: Path) -> None:
    rows = read_list(listing)
    central = pinned(table, digest)
    central = {k: central[k] for k in ("entry", *TRUTH)}
    tables = sorted({(r["table"], r["table_sha256"]) for r in rows if r["table"] != "central"})
    odd = (central["truth_q3"] == -9999) | (central["truth_W"] == -9999)
    say(f"central: {odd.size} rows, {int(odd.sum())} without a true q3 or W")
    bad, period = 0, {r["table"] for r in rows if r["name"].startswith(("period_", "truth_"))}
    for path, own in tables:
        t = pinned(path, own)
        t = {k: t[k] for k in ("entry", *TRUTH)}
        got = np.flatnonzero(~odd)                      # most tables lack exactly these rows; if not, each row is looked for
        if not same_rows(central, t, got):
            got = place(central, t)
        missing = "-" if got is None else odd.size - got.size
        only = got is not None and got.size == odd.size - odd.sum() and not np.any(odd[got])
        say(f"{Path(path).name}: {t['entry'].size} rows, {'NOT the central rows' if got is None else 'the central rows'}, missing {missing}, "
              f"exactly the ones without a true q3 or W: {only}")
        if got is not None and path not in period:      # a run period lacks the other periods' events; any other table may only lack these
            gone = ~odd
            gone[got] = False
            if gone.any():
                stop(f"{Path(path).name}: {int(gone.sum())} events with a true q3 and W have no row")
        if got is None:
            bad += 1
        else:
            np.save(new(out / "rows" / (Path(path).name + "." + own[:12] + ".npy")), got.astype(np.int32))
    if bad:
        stop(f"{bad} tables need a table of their own: ask before packing")


def cmd_events(table: str, digest: str, out: Path) -> None:
    t = pinned(table, digest)
    if t["entry"].dtype != np.uint32:                            # the weight files give this column's checksum as 32-bit numbers
        stop("the event table's entry isn't a 32-bit number")
    with h5py.File(new(out / "events.h5"), "x") as f:
        for c, name in (("entry", "entry"), *SHORT.items(), ("w_prior", "w_prior"), ("fine_index", "cell")):
            f.create_dataset(name, data=t[c], **packed(t[c].size))
        f.attrs.update(source_sha256=digest, entry_sha256=hashlib.sha256(t["entry"].astype("<u4").tobytes()).hexdigest(), input_file=json.loads(str(t["meta"]))["input_npz_sha256"])
    with h5py.File(out / "events.h5") as f:
        for c, name in (("entry", "entry"), *SHORT.items(), ("w_prior", "w_prior"), ("fine_index", "cell")):
            if f[name].dtype != t[c].dtype or f[name][:].tobytes() != t[c].tobytes():
                stop(f"events.h5: {name} differs when read back")
    say(f"events.h5: {t['entry'].size} events, read back")


# ----------------------------------------------------------------------------------------------------------- the columns

def source(r: dict, out: Path, cell: np.ndarray, central: tuple[str, str]) -> np.ndarray:
    """The row's column on the central rows. Events without a true q3 or W that its table lacks: `not a number`. A run period has
    only its own events, so the others are zero there; in every other table a missing event of the fine grid is a fault.
    `central`: the checksums of the central table and of its list of events, from events.h5."""
    n = cell.size
    z = pinned(r["path"], r["sha256"])
    if r["kind"] == "w":
        w, m = z["w"], json.loads(str(z["meta"]))
        if w.dtype != np.float32 or m["n_rows"] != w.size or m["table_sha256"] != r["table_sha256"]:
            stop(f"{r['name']}: not a single-precision column of the listed table")
    else:
        w = z["w_prior"]
        if w.dtype != np.float64 or r["path"] != r["table"]:
            stop(f"{r['name']}: a truth column is the prior weight of its own table")
    if not np.all(np.isfinite(w)):
        stop(f"{r['name']}: a weight isn't finite")
    below = w < 0
    if below.any():                                              # packed as version 2 used them, nothing is cut off
        amount, total = -w[below].sum(dtype=np.float64), w.sum(dtype=np.float64)
        if r["name"] not in NEGATIVE:
            stop(f"{r['name']}: {int(below.sum())} negative weights, in a column that has none")
        say(f"{r['name']}: {int(below.sum())} negative weights, {amount / total:.1e} of the column's sum")
        if not amount <= NEGATIVE_MAX * total:
            stop(f"{r['name']}: its negative weights are more than {NEGATIVE_MAX} of the column's sum")
    if r["table"] == "central":
        if r["table_sha256"] != central[0]:
            stop(f"{r['name']}: its table isn't the one of events.h5")
        if m["entry_sha256"] != central[1]:
            stop(f"{r['name']}: its events aren't those of events.h5, or in another order")
        if w.size != n:
            stop(f"{r['name']}: {w.size} rows, not {n}")
        return w
    rows = np.load(out / "rows" / (Path(r["table"]).name + "." + r["table_sha256"][:12] + ".npy"))
    if rows.size != w.size:
        stop(f"{r['name']}: {w.size} rows, its table has {rows.size}")
    full = np.where(cell >= 0, 0, np.nan).astype(w.dtype)
    if not r["name"].startswith(("period_", "truth_")):
        lacks = cell >= 0
        lacks[rows] = False
        if lacks.any():
            stop(f"{r['name']}: {int(lacks.sum())} events of the fine grid have no row")
    full[rows] = w
    return full


def factor(r: dict, w: np.ndarray, cell: np.ndarray, volume: np.ndarray) -> np.ndarray:
    """Per fine cell: the unfolding's cross section in the cell over the sum of its stored weights."""
    p = pinned(r["product"], r["product_sha256"])
    x = np.asarray(p["xsec_flat"], np.float64) * volume.ravel()
    if x.shape != (volume.size,):
        stop(f"{r['name']}: its result isn't on the fine grid")
    use = (cell >= 0) & np.isfinite(w)
    s = np.bincount(cell[use], weights=w[use].astype(np.float64), minlength=volume.size)
    if np.any((x != 0) & (s == 0)):
        stop(f"{r['name']}: a cell with a cross section and no weight")
    if np.any((x != 0) & (np.sign(x) != np.sign(s))):
        stop(f"{r['name']}: a cell whose cross section and sum of weights have opposite signs")
    if np.any(s < 0):
        say(f"{r['name']}: {int(np.sum(s < 0))} fine cells with a negative sum of weights")
    phi = np.divide(x, s, out=np.zeros(x.size), where=x != 0)    # never negative: x and s have the same sign
    if r["scale"] != "-":
        c = pinned(r["scale"], r["scale_sha256"])
        if c.shape != volume.shape[:1] or not np.all(c > 0):
            stop(f"{r['name']}: the scale isn't one positive number per pT row")
        phi = phi * np.repeat(c, volume.size // c.size)
    return phi


def fine_volume(table_npz_edges) -> np.ndarray:
    v = np.ones(())
    for e in table_npz_edges:
        v = np.multiply.outer(v, np.diff(np.asarray(e, float)))
    return v


def of_file(listing: Path, name: str) -> list[dict]:
    rows = [r for r in read_list(listing) if r["file"] == name]
    if not rows:
        stop(f"the list has no file {name}")
    return rows


def cmd_pack(listing: Path, out: Path, name: str) -> None:
    rows = of_file(listing, name)
    with h5py.File(out / "events.h5") as f:
        cell, central = f["cell"][:], (f.attrs["source_sha256"], f.attrs["entry_sha256"])
    volume = fine_volume([np.load(out / "edges.npz")[f"edges_{i}"] for i in range(5)])
    part, phis = new(out / "weights" / (name + ".part")), {}
    final = new(out / "weights" / name)
    with h5py.File(part, "x") as f:
        for r in rows:
            w = source(r, out, cell, central)
            d = f.create_dataset(r["name"], data=w, **packed(w.size))
            d.attrs["source_sha256"] = r["sha256"]
            phis[r["name"]] = factor(r, w, cell, volume)
    np.savez_compressed(new(out / "factor-parts" / (name + ".npz")), names=np.array(list(phis)), phi=np.array(list(phis.values())))
    os.rename(part, final)
    say(f"{name}: {len(rows)} columns, {final.stat().st_size} bytes")


def cmd_verify(listing: Path, out: Path, name: str) -> None:
    rows = of_file(listing, name)
    with h5py.File(out / "weights" / name) as f:
        if sorted(f) != sorted(r["name"] for r in rows):
            stop(f"{name} doesn't hold the listed columns")
        with h5py.File(out / "events.h5") as e:
            cell, central = e["cell"][:], (e.attrs["source_sha256"], e.attrs["entry_sha256"])
        volume = fine_volume([np.load(out / "edges.npz")[f"edges_{i}"] for i in range(5)])
        with np.load(out / "factor-parts" / (name + ".npz"), allow_pickle=False) as z:
            names, phi = z["names"].tolist(), z["phi"]
        if names != [r["name"] for r in rows] or len(phi) != len(rows):
            stop(f"{name}: its factors are for other unfoldings")
        for r, given in zip(rows, phi):
            d, w = f[r["name"]], source(r, out, cell, central)
            if d.attrs["source_sha256"] != r["sha256"] or d.dtype != w.dtype or d[:].tobytes() != w.tobytes():
                stop(f"{name}: {r['name']} isn't its source bit for bit")
            if factor(r, w, cell, volume).tobytes() != given.tobytes():
                stop(f"{name}: {r['name']} has other factors than its source gives")
    say(f"SAME {name} {sha(out / 'weights' / name)} {len(rows)}")


def cmd_factors(listing: Path, out: Path) -> None:
    want = [r["name"] for r in read_list(listing)]
    got = {}
    for name in sorted({r["file"] for r in read_list(listing)}):
        with np.load(out / "factor-parts" / (name + ".npz"), allow_pickle=False) as z:
            got.update(zip(z["names"].tolist(), z["phi"]))
    if sorted(got) != sorted(want):
        stop("the parts don't hold the listed unfoldings")
    phi = np.array([got[n] for n in want])
    cells = np.flatnonzero(np.any(phi != 0, axis=0))
    with h5py.File(new(out / "factors.h5"), "x") as f:
        f["names"], f["cells"] = np.array(want, dtype=h5py.string_dtype()), cells
        f.create_dataset("phi", data=phi[:, cells], shuffle=True, compression="gzip")
        f.attrs["fine_cells"] = phi.shape[1]
    say(f"factors.h5: {len(want)} unfoldings, {cells.size} cells")


def main(argv: list[str]) -> int:
    do = {"rows": (cmd_rows, (Path, str, str, Path)), "events": (cmd_events, (str, str, Path)), "pack": (cmd_pack, (Path, Path, str)),
          "verify": (cmd_verify, (Path, Path, str)), "factors": (cmd_factors, (Path, Path))}
    if not argv or argv[0] not in do or len(argv) - 1 != len(do[argv[0]][1]):
        stop("see the first lines of this file for the calls")
    f, kinds = do[argv[0]]
    f(*(t(a) for t, a in zip(kinds, argv[1:])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
END-OF-pack_weights.py
( set -o pipefail; cat > repeat.txt ) <<'END-OF-repeat.txt' || stop "could not write repeat.txt"
44fe900ea4cfbc6a782e0f6c2a138c6fc087ebfbf6532cb8b534055130001284 a207d63bdef5c4d5de79dbf8c890e88b7acedec081fa21f0c49b3562f30be78e /global/cfs/cdirs/m3246/josephrb/unfold2d-20261226/fv2d-gibuu-20270102T005757Z/starting-shape/five_ms139_gibuu.w.npz
END-OF-repeat.txt
( set -o pipefail; cat > row.tsv ) <<'END-OF-row.tsv' || stop "could not write row.tsv"
name	file	kind	path	sha256	table	table_sha256	product	product_sha256	scale	scale_sha256
gibuu	starting-shapes.h5	w	/global/cfs/cdirs/m3246/josephrb/unfold2d-20261226/fv2d-gibuu-20270102T005757Z/starting-shape/five_ms139_gibuu_corrected.w.npz	b3083399932d19ce67372c8b128ae09dfedb56582cde596768c3e0632dc6b89d	central	a207d63bdef5c4d5de79dbf8c890e88b7acedec081fa21f0c49b3562f30be78e	/pscratch/sd/j/josephrb/fv2d-gibuu-20270102T005757Z/run/part-0.tar!five_ms139_gibuu_corrected/product/five_ms139_gibuu_corrected.npz	0db573c5cd9ebb6dfa683bec77fc29fd60670ceb374485a91ba27537702e7a58	-	-
END-OF-row.tsv
( set -o pipefail; cat > SHA256SUMS ) <<'END-OF-SHA256SUMS' || stop "could not write SHA256SUMS"
d186948fad2512ab0f16658ec517aa8c4dc3e2a1ec898d10688ed8548858f94d  check_factors.py
86be325c3605c13cf5e23d66db414e26097a512923aa406a57b9e733841e7cdb  check_sums.py
7399d075265fb12d586604061016a831db6999b92244a072b237091821e15d80  comparison/W.json
25d0b396e8de5befaf68842276cc68bea8f47d3a5122b01b8df450e80691de30  comparison/eavail.json
382acc9607a05d1854160aea6fdededfc2810dd3a2c72ce7e1bfbd8cc430e16a  comparison/eavail_W.json
af2592548c914d431e8fdd1b9a21c717b81c618cb56aefadfd7538726b23201e  comparison/eavail_q3.json
6b5d3dec13cbc3351470e159d9924ad362d51570c4e65e7e1c3405dbd7164ff7  comparison/pt.json
e02f1045174eba06dcbc4a4462cc6d9b63a0e69f10ffb7079fc03220aea3fee9  comparison/pt_pz.json
dc46045da3b0c6130909934636ecf7cd7444772ddbbcecfec7e778ce80372de5  comparison/pz.json
11e70fc245d753e32f5ce45c79414a959f712a472a5dde59e8085760b5fd8620  comparison/q3.json
da8122e8912759a0683f94a6930b4568b36f59f67f4a137b5874c457f8b730b6  comparison/total.json
3fcde11480f70e4d6e4e322cb00ebbced76f49e70b78ff6bba3f1133f38ea714  constants.json
cf94af437fab2c206b8913895e7d349f53b8bbf9b8e7a60cc543bf6a1e5bba7b  gibuu_column.py
1f5745c64694fc9504d4a6a1005a27281b89e6f50bc97997fea2546e35401484  job.sh
20cd88c1c7ac7d0e6a78637ba0d11a0472b3045c03a2bb269713526d08873f9c  newbins.py
af54d73628f3d8eb57ce39a449cc65dcec7458dd030809ecb7aa9ae80729ea5f  ownbins.py
fa4aa2a4dd1392da3cff8ac9df8ddd7250629dfd918375474483727ca7820f27  pack_weights.py
e7676b3581772526ea33badc2787e0377352628b42b1200f50c0fe180f05267a  repeat.txt
ef57ecba4eb1407560a48c06fb1dc667d847512d1f5f60acf66c03efba9efb45  row.tsv
782ff0ac39f455f21fd1c8ebc007328f65f43d56718a89327eec76677ebf238a  h5py.whl
END-OF-SHA256SUMS
timeout 300 head -c "$WHEEL_BYTES" > h5py.whl && [ "$(stat -c %s h5py.whl)" = "$WHEEL_BYTES" ] || stop "the h5py wheel did not follow the script whole"
sha256sum -c --strict SHA256SUMS || stop "a file of the package did not arrive as sent"
s=$(sha256sum < SHA256SUMS) && SUMS=${s%% *} && [[ $SUMS =~ ^[0-9a-f]{64}$ ]] || stop "SHA256SUMS"
find . -type f -exec chmod 0400 {} + && chmod 0500 job.sh comparison . || stop "chmod"
cd / || stop "cd"
n=0
while IFS= read -r f; do [ -f "$f" ] && [ -r "$f" ] || stop "no input $f"; n=$((n + 1))
done < <({ cut -d' ' -f 3 "$PW/code/repeat.txt"; { grep -P '\tstarting-shapes\.h5\t' "$STORE/list.tsv" | grep -v '^gibuu	'; tail -n 1 "$PW/code/row.tsv"; } | awk -F'\t' '{sub(/!.*/, "", $8); print $4; print $8}'; } | LC_ALL=C sort -u)
echo "inputs: $n files are there"; [ "$n" -eq 7 ] || stop "the list of the inputs"
fenced
SENT=1
b=$(sbatch --parsable --hold -A "$ACC" -q regular -C cpu -N 1 --exclusive --licenses=scratch,cfs --no-requeue -t "$TL" -J "$J" --chdir "$PW" \
      -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$PW/code/job.sh" "$PW" "$SUMS" "$STORE_SUMS") \
  || stop "sbatch failed and printed [$b]"         # JOB is still empty here and on the next line, so stop cancels by name
b=${b%%;*}; [[ $b =~ ^[0-9]+$ ]] || stop "sbatch printed [$b]"
JOB=$b
echo "$JOB" > "$PW/job.jobid" || stop "job.jobid"
kv=$(scontrol show job "$JOB") || stop "scontrol"; kv=" $(tr '\n' ' ' <<< "$kv") "
for w in "JobId=$JOB" "JobName=$J" "Account=$ACC" "TimeLimit=$TL" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
[[ $kv =~ \ QOS=regular(_[01])?\  ]] && [[ $kv =~ \ NumNodes=1(-1)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] && [[ $kv != *" ArrayJobId="* ]] \
  || stop "job $JOB is not one held regular job on one node"
scontrol release "$JOB" || stop "release $JOB"
trap '' PIPE TERM INT HUP
echo "$JOB|$J|PENDING"                             # sacct's form, for cov2d's register step
echo "SUBMITTED job=$JOB PW=$PW STORE=$STORE"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
}
