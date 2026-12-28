#!/bin/bash
# The interaction types of the simulated signal in the sixteen regions: the login step, sent on stdin as `bash -s submit`. submit_remote.sh is written by mk_launch.py from
# submit.tmpl.sh and carries the package's four files; the number file is in base64. There is no clone and no download, and nothing is installed.
# In order: the queue against the fence, cov2d's jobs, the m5425 balance, the room on scratch, all before the first write; one new run folder with the files, each
# checked against its sum; ONE held job (int_types, shared queue), read back, then released. It opens neither input.
# Any failure from sbatch on cancels that job, by name if sbatch gave no number.
{
P=/pscratch/sd/j/josephrb
J=int_types; ACC=m5425; TL=00:30:00; CPUS=16; MEM=32G; NODE_H=0.1      # 16 of a node's 256 for half an hour: 0.03 node-hours
NEED_KIB=20480; NEED_INODES=40                     # 20 MiB, 40 files on scratch; it writes far less
MAX_KIB=19756849561; MAX_INODES=9200000            # the director's limits on scratch, this run included
FENCE="cov2d int_types"
umask 077
[ "$#" -eq 1 ] && [ "$1" = submit ] || { echo "STOP usage: submit"; exit 2; }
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
PW=$P/inttypes-$(date -u +%Y%m%dT%H%M%SZ)
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
old=$(compgen -G "$P/inttypes-*/job.jobid")
[ -z "$old" ] || stop "this job was already submitted: $old"
fenced() {   # stops if a queued or running job's name starts with one of FENCE's names
  local sq n
  sq=$(squeue --me -h -o '%j') || stop "squeue failed"
  echo "squeue: [$(tr '\n' ' ' <<< "$sq")]"
  for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
}
fenced
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(awk -F'|' '$2 ~ /^(cov2d|int_types)/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d job or an earlier one of this step is unended: $cv"
ir=$(iris 2>&1) || stop "iris failed"
awk -v n="$NODE_H" -v a="$ACC" '$1 == a {k++; ok = ($4 ~ /^[0-9.]+$/ && $5 ~ /^[0-9.]+$/ && n <= ($5 - $4) / 2); print} END {exit !(k == 1 && ok)}' <<< "$ir" \
  || stop "iris: $NODE_H node-h is above half the $ACC balance, or iris is unreadable"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
room=$(awk 'NR==1 && NF>=8 {u=$2; f=$6; gsub(/\*/,"",u); gsub(/\*/,"",f)
  if ($3 > 0 && $7 > 0 && u ~ /^[0-9]+$/ && f ~ /^[0-9]+$/) printf "%d %d %d %d", u, f, $3-u, $7-f}' <<< "$q")
echo "scratch: [$room] KiB used, files used, KiB free, files free"
[[ $room =~ ^([0-9]+)\ ([0-9]+)\ ([0-9]+)\ ([0-9]+)$ ]] || stop "the scratch quota is unreadable or already exceeded"
[ "${BASH_REMATCH[3]}" -ge "$NEED_KIB" ] && [ "${BASH_REMATCH[4]}" -ge "$NEED_INODES" ] || stop "the scratch room is under $NEED_KIB KiB or $NEED_INODES files"
[ $(( BASH_REMATCH[1] + NEED_KIB )) -le "$MAX_KIB" ] && [ $(( BASH_REMATCH[2] + NEED_INODES )) -le "$MAX_INODES" ] \
  || stop "with this run, scratch would be above $MAX_KIB KiB or $MAX_INODES files"   # what other lanes have reserved is in cov2d's sum, not here
mkdir "$PW" "$PW/code" "$PW/logs" "$PW/run" && cd "$PW/code" || stop "could not make $PW"
cat > int_types.py <<'END-OF-int_types.py' || stop "could not write int_types.py"
#!/usr/bin/env python3
"""The interaction types of the simulated signal (MINERvA Tune v1, before unfolding) in the sixteen regions.

    python3 int_types.py S1_FOLDER S1_SUMS EVENT_TABLE.npz ITS_SHA256 REGIONS.npz OUT.json

S1_FOLDER holds the twelve files s1_<period>.npz of MP-2, S1_SUMS their sha256. They have GENIE's interaction type (`mc_intType`) of every simulated signal event,
in the row order of version 1. EVENT_TABLE is version 2's central event table, in its own row order. First the rows have to be the same events: every row's
p_T and p_parallel equal, bit for bit; anything else stops the program and writes nothing. Then, per region of version 2, the sum of
w_prior x factor_by_pt, the simulation's cross section, by type. REGIONS.npz comes from mk_regions.py. The table goes to OUT.json."""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

COLUMNS = {"g2_MC": "truth_pt", "g2_MC_pz": "truth_pz"}                # must agree; the names in the event table
ALSO = {"g2_MC_q3": "truth_q3", "g2_MC_W": "truth_W"}                  # only counted
SCRATCH = "/pscratch/"                                                # reading a file there leaves its access time as it is
MISSING = -9999.0                                                     # version 2 stores a missing q3 or W so


def stop(why):
    print("STOP", why)
    raise SystemExit(2)


def pinned(path, want):
    keep, h = os.O_NOATIME if str(path).startswith(SCRATCH) else 0, hashlib.sha256()
    f = open(path, "rb", opener=lambda p, flags: os.open(p, flags | keep))  # noqa: SIM115
    while b := f.read(1 << 24):
        h.update(b)
    if h.hexdigest() != want:
        stop(f"{path} is not at its sha256")
    f.seek(0)
    return np.load(f, allow_pickle=False)


def types(folder, sums, table):
    """The interaction type of every row, after the comparison with the event table; and how many rows differ in what need not agree."""
    n = table["truth_pt"].size
    kind, placed, differ = np.full(n, -1, np.int32), 0, dict.fromkeys((*ALSO, "w_truth"), 0)
    files = [(x[66:], x[:64]) for x in Path(sums).read_text().splitlines()]
    if len(files) != 12 or len(set(files)) != 12:
        stop(f"{len(files)} files, not 12")
    blocks = []
    for name, sha in files:
        z = pinned(folder / name, sha)
        blocks.append((int(z["mcgen_row0"]), int(z["n_rows"]), name, z))
    for first, rows, name, z in sorted(blocks, key=lambda b: b[0]):
        if first != placed or first + rows > n:
            stop(f"{name}: starts at row {first}, expected {placed}, of {n}")
        at = slice(first, first + rows)
        for mine, theirs in COLUMNS.items():
            x = z[mine].astype(np.float32)
            if x.shape != (rows,) or x.tobytes() != table[theirs][at].tobytes():
                stop(f"{name}: {mine} isn't {theirs} of version 2's events, row by row")
        for mine, theirs in ALSO.items():
            x = z[mine].astype(np.float32)
            differ[mine] += int(np.sum(np.where(np.isfinite(x), x, np.float32(MISSING)) != table[theirs][at]))
        differ["w_truth"] += int(np.sum(z["w_truth_raw"] * float(z["pot_scale"]) != table["w_prior"][at]))
        kind[at] = z["mc_intType"]
        placed += rows
    if placed != n:
        stop(f"the files hold {placed} events, version 2 has {n}")
    if kind.min() < 1 or kind.max() > 99:
        stop(f"an interaction type of {kind.min()} or {kind.max()}")
    return kind, differ


def count(kind, table, regions):
    """Sums of the cross section and numbers of events: one row per region (0 to 15, then fine cells outside them, then events without a fine cell), one column per type."""
    edges, factor, region = regions["pt_edges"], regions["factor_by_pt"], regions["region"]
    pt, cell = table["truth_pt"].astype(float), table["fine_index"]
    if cell.min() < -1 or cell.max() >= region.size or pt.min() < edges[0] or pt.max() > edges[-1]:
        stop("an event outside the grid")
    value = table["w_prior"] * factor[np.minimum(np.searchsorted(edges, pt, side="right") - 1, factor.size - 1)]
    row = np.where(cell >= 0, region[cell], 17).astype(np.int64)
    row[row == -1] = 16
    codes, column = np.unique(kind, return_inverse=True)
    shape = (18, codes.size)
    at = row * codes.size + column
    total = lambda w: np.bincount(at, weights=w, minlength=shape[0] * shape[1]).reshape(shape)  # noqa: E731
    return codes, total(value), total(value ** 2), total(None).astype(np.int64)


def main(argv):
    if len(argv) != 6:
        stop("usage")
    folder, sums, table, sha, regions, out = Path(argv[0]), argv[1], argv[2], argv[3], np.load(argv[4], allow_pickle=False), Path(argv[5])
    z = pinned(table, sha)
    if not np.array_equal(z["entry"], np.arange(z["entry"].size)):
        stop("the event table isn't in the order of version 2's input file")
    table = {c: z[c] for c in (*COLUMNS.values(), *ALSO.values(), "w_prior", "fine_index")}
    kind, differ = types(folder, sums, table)
    codes, s, s2, n = count(kind, table, regions)
    if not np.all(s[:16].sum(axis=1) > 0):
        stop("a region without a cross section")
    share = s / np.where(s.sum(axis=1) > 0, s.sum(axis=1), 1)[:, None]
    with open(out, "x") as f:
        json.dump({"events": int(kind.size), "codes": codes.tolist(), "rows": [*range(16), "outside the sixteen", "no fine cell"], "cross_section": s.tolist(), "squares": s2.tolist(),
                   "number": n.tolist(), "share": share.tolist(), "rows_that_differ": differ}, f, indent=1)
    print(f"DONE {kind.size} events: p_T and p_parallel equal in every row; types {codes.tolist()}; rows that differ elsewhere: {differ}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
END-OF-int_types.py
cat > job.sh <<'END-OF-job.sh' || stop "could not write job.sh"
#!/bin/bash
# The interaction types of the simulated signal in the sixteen regions: one small job in the shared queue, sent by submit_remote.sh.
#   job.sh <run folder> <sha256 of code/SHA256SUMS>
# It reads the permanent copies of the twelve S1 files and of version 2's central event table, holds each to its sha256, and writes one table into its run folder. It leaves
# run/DONE or run/STOP; without either it was cut short.
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
COPY=/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209
S1=$COPY/permanent-mp2-s1-20261228/measurement-paper/phase1/mp2/s1
TABLE=$COPY/permanent139-2to5-20261226/ensemble-refree-leg-20261211/main/table/of_inputs_5d_v2.table.npz
TABLE_SHA=a207d63bdef5c4d5de79dbf8c890e88b7acedec081fa21f0c49b3562f30be78e
PW=$1; SUMS=$2
umask 077
C=$PW/code; R=$PW/run
end() { echo "$2" >> "$R/$1"; echo "$1 $2"; echo "end=$(date -u +%FT%TZ)"; [ "$1" = DONE ] && exit 0; exit 2; }
[ "$#" -eq 2 ] && [ -d "$R" ] && [ -d "$C" ] || { echo "STOP usage, or no run folder"; exit 2; }
[[ ${SLURM_JOB_ID:-} =~ ^[0-9]+$ ]] || end STOP "not inside a job"
trap 'end STOP "signal"' TERM INT
s=$(sha256sum < "$C/SHA256SUMS") && [ "${s%% *}" = "$SUMS" ] || end STOP "code/SHA256SUMS is not the submitted one"
(cd "$C" && sha256sum -c --quiet --strict SHA256SUMS) || end STOP "a file of the package differs"
unset "${!PYTHON@}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUNBUFFERED=1
echo "host=$(hostname) job=$SLURM_JOB_ID start=$(date -u +%FT%TZ)"
[ -d "$S1" ] && [ -f "$TABLE" ] || end STOP "a permanent copy isn't there"
"$PY" -s -B "$C/int_types.py" "$S1" "$C/s1.sha256" "$TABLE" "$TABLE_SHA" "$C/regions.npz" "$R/types.json" > "$R/types.log" 2>&1
rc=$?
[ "$rc" -eq 0 ] && [[ $(tail -n 1 "$R/types.log") == "DONE "* ]] || end STOP "int_types.py, rc=$rc: $(tail -n 1 "$R/types.log")"
end DONE "job=$SLURM_JOB_ID"
END-OF-job.sh
base64 -d > regions.npz <<'END-OF-regions.npz' || stop "could not write regions.npz"
UEsDBC0AAAAIAAAAIQCJTcj9//////////8KABQAcmVnaW9uLm5weQEAEADAAQEAAAAAAF4DAAAA
AAAA7dg7TptBGEZhX/A9Nltw94PkhsIIZQF0idKkSBVZYAQSwshGNAmryIKNswFyFMl6v+L8xUi2
TjNPM/PNn6/fv3z70W69tn41t+vdzbb5PG9+P1w0i3lzt9m+bFdPPzfb2/Xf/69Xj7v14f/d/ep5
ffh9drm8Wl4uzhfzt/l/fuMW+Pb7fbvdzpadTqfb7X68Hq/M7p2XKpFSJVKqREqVSJlVOgHfoez1
etmy3+8PBoOP1+OV2b3zUiVSqkRKlUipEilVIqVKpFSJlCqRMquUnTt46RxHSpVIqRIpVSKlSqT0
fYmU3pdIqRIpVSKlSqRUiZQqkVIlUqpESpVImVXKzh28dI4jpUqkVImUKpFSJVL6vkRK70ukVImU
KpFSJVKqREqVSKkSKVUipUqkzCpl5w5eOseRUiVSqkRKlUipEil9XyKl9yVSqkRKlUipEilVIqVK
pFSJlCqRUiVSZpWycwcvneNIqRIpVSKlSqRUiZS+L5HS+xIpVSKlSqRUiZQqkVIlUqpESpVIqRIp
s0rZuYOXznGkVImUKpFSJVKqRErfl0jpfYmUKpFSJVKqREqVSKkSKVUipUqkVImUWaXs3MFL5zhS
qkRKlUipEilVIqXvS6T0vkRKlUipEilVIqVKpFSJlCqRUiVSqkTKrFJ27uClcxwpVSKlSqRUiZQq
kdL3JVJ6XyKlSqRUiZQqkVIlUqpESpVIqRIpVSJlVmk4HI5Go/rreDz+5zqZTI5UVhBQSSWVqq0q
1Vf6BL7pdDqbzbLlKfiOV2b3zkuVSKkSKVUipUqkVImUKpFSJVKqRMqsUoXpo/6EUkFAJZVUqraq
VF8pe77zMnsTyO6dlyqRUiVSqkRKlUipEilVIqVKpFSJlFmlCtNH/QmlgoBKKqlUbVWpvlL2fOdl
9iaQ3TsvVSKlSqRUiZQqkVIlUqpESpVIqRIps0oVpo/6E0oFAZVUUqnaqlJ9pez5zsvsTSC7d16q
REqVSKkSKVUipUqkVImUKpFSJVJmlSpMH/UnlAoCKqmkUrVVpfpK2fOdl9mbQHbvvFSJlCqRUiVS
qkRKlUipEilVIqVKpMwqVZg+6k8oFQRUUkmlaqtK9ZWy5zsvszeB7N55qRIpVSKlSqRUiZQqkVIl
UqpESpVImVV6B1BLAwQtAAAACAAAACEAusVmwP//////////DAAUAHB0X2VkZ2VzLm5weQEAEAD4
AAAAAAAAAIgAAAAAAAAAm+wX6hsQychQxlCtnpJanFykbqWgbpNmoa6joJ6WX1RSlJgXn1+UkgoS
d0vMKU4FihdnJBakAvkahqY6mjoKtQrkAy4GKHgTuEOu9fVGe2MwOGwPEb1gL9/6Gihz1X7WTBC4
aS+yzv1hlcg9KP+hfRoYPIPqew3V9wFKf4HSP6A0iwOEFnIAAFBLAwQtAAAACAAAACEAim77ef//
////////EAAUAGZhY3Rvcl9ieV9wdC5ucHkBABAA8AAAAAAAAABTAAAAAAAAAJvsF+obEMnIUMZQ
rZ6SWpxcpG6loG6TZqGuo6Cell9UUpSYF59flJIKEndLzClOBYoXZyQWpAL5GoYmOpo6CrUK5AOu
DLM96w/t2mVGKzodjQYAUEsBAi0DLQAAAAgAAAAhAIlNyP1eAwAAwAEBAAoAAAAAAAAAAAAAAIAB
AAAAAHJlZ2lvbi5ucHlQSwECLQMtAAAACAAAACEAusVmwIgAAAD4AAAADAAAAAAAAAAAAAAAgAGa
AwAAcHRfZWRnZXMubnB5UEsBAi0DLQAAAAgAAAAhAIpu+3lTAAAA8AAAABAAAAAAAAAAAAAAAIAB
YAQAAGZhY3Rvcl9ieV9wdC5ucHlQSwUGAAAAAAMAAwCwAAAA9QQAAAAA
END-OF-regions.npz
cat > s1.sha256 <<'END-OF-s1.sha256' || stop "could not write s1.sha256"
edb1f615f92585f4fbd3a14e3466d567db5a7008ef2ea83d90d08772e39b8ec0  s1_1A.npz
3ea17d2a3021ad342f8c3ed25c247bb70eb27b0a2e718981511986a660902289  s1_1B.npz
4259429e6ad57744ff130187d008b6c62659774af208d6f4c518b223159b32d8  s1_1C.npz
d0dc1ec9b4f886552affe40603cb5cf54c8b7a59447ee59e750a290ce5750472  s1_1D.npz
a478cb735fe94ca02d6723d08796effd5727ee0519dcd1a33437c6f41539984d  s1_1E.npz
00429926be14dc168415bda72dbb673012439cf523421bfb2862df33bb294dff  s1_1F.npz
8993ecfc1786dd2ac0acbe4a6e999be425a91217bbf122416e5952f232f977dd  s1_1G.npz
a8082a81e09697ee1d163632cf568c3c1247efec9f86009a2a9c38e04bd43939  s1_1L.npz
af0dbe66c4aa28c9b04900c05596d45baf9f95468bd978c1bc01ffacfc78848a  s1_1M.npz
91ee119ec868ff5e1161063b1b206782a4e52c0ae43087592722bf77451436c7  s1_1N.npz
84056acb11fb59cbe5988eed771a40f3dc72a60414c6feeb9112747842f0e935  s1_1O.npz
bb333f5def7b92aa180eb88d15540ee66592d255e33bdfbb47d311bae414c248  s1_1P.npz
END-OF-s1.sha256
cat > SHA256SUMS <<'END-OF-SHA256SUMS' || stop "could not write SHA256SUMS"
c5f74d7ce25a2926c4ae8dc571cbb966b17b599731e2b39e4cf110cef35a608a  int_types.py
4108746e7bc396f8221a16d5b63647324944e7b3006fe14290e33e4cfe6efeed  job.sh
2d0d5f2f19fe02b686eb1dab59500d7358cbf33328494e6b69e94fd07a5f927a  regions.npz
5227cf566f2445123bd88198e7027c3698cc6dcf75b6ca21d64a63cd1d182d0b  s1.sha256
END-OF-SHA256SUMS
sha256sum -c --strict SHA256SUMS || stop "a file of the package did not arrive as sent"
s=$(sha256sum < SHA256SUMS) && SUMS=${s%% *} && [[ $SUMS =~ ^[0-9a-f]{64}$ ]] || stop "SHA256SUMS"
find . -type f -exec chmod 0400 {} + && chmod 0500 job.sh . || stop "chmod"
cd / || stop "cd"
fenced
SENT=1
b=$(sbatch --parsable --hold -A "$ACC" -q shared -C cpu -N 1 -n 1 -c "$CPUS" --mem="$MEM" --licenses=scratch,cfs --no-requeue -t "$TL" -J "$J" --chdir "$PW" \
      -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$PW/code/job.sh" "$PW" "$SUMS") \
  || stop "sbatch failed and printed [$b]"         # JOB is still empty here and on the next line, so stop cancels by name
b=${b%%;*}; [[ $b =~ ^[0-9]+$ ]] || stop "sbatch printed [$b]"
JOB=$b
echo "$JOB" > "$PW/job.jobid" || stop "job.jobid"
kv=$(scontrol show job "$JOB") || stop "scontrol"; kv=" $(tr '\n' ' ' <<< "$kv") "
for w in "JobId=$JOB" "JobName=$J" "Account=$ACC" "TimeLimit=$TL" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
[[ $kv =~ \ QOS=shared\  ]] && [[ $kv =~ \ NumNodes=1(-1)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] && [[ $kv != *" ArrayJobId="* ]] \
  || stop "job $JOB is not one held shared job on one node"
scontrol release "$JOB" || stop "release $JOB"
trap '' PIPE TERM INT HUP
echo "$JOB|$J|PENDING"                             # sacct's form, for cov2d's register step
echo "SUBMITTED job=$JOB PW=$PW"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
}
