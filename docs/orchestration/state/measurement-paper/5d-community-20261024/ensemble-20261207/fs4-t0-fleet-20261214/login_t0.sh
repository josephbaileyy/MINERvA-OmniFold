#!/bin/bash
# The fs4 T0 rerun's login script (fs4-t0-fleet-20261214): connect_fs4_t0.sh sends it as its verified snapshot on stdin,
# `bash -s <mode> <M>` on a NERSC login node. The 12-10 CHAIN-PLAN bodies (C1 deploy, C2 queue, C3 smoke, F1 full) made
# into gates, at ruling C's terms (step4/t0-fix/README.md) and STEP-A-PLAN.md's: the NEW root fs4-20261210b and its
# deploy, the queue's 15 sums, the three input pins; smoke = GPU debug, 2 nodes, 00:30:00 with CAP_LEFT 0.60 and the F0b
# product; full = GPU regular, 8 nodes, 01:10:00, CAP_LEFT 7.2 (DIR-RULING-T0-FULL-SHAPE-1218, from the A2 smoke's measured
# GPU rates; was 00:45:00 and 4.0) (DIR-ORDER-T0-GPU-REBIND-20261215: SB with each mode's
# -N and -q overrides the job script's CPU header; Slurm reads back gpu_debug / gpu_regular, Features=gpu&a100 on m3246_g).
# A2 (DIR-RULING-T0-A2-20261217): Features is read as Perlmutter prints it (gpu&a100, the A1 smoke's receipt), and the
# smoke and full modes first pass a pscratch quota gate (space and inodes) for their declared NEED.
# Each mode is its own GO and
# window; nothing chains. Any failed check prints "STOP: <why>" and exits nonzero; a pass ends "<MODE>-OK ...".
# The SUMS block below is GENERATED (make_t0_fleet.py): the deploy's bound files' blobs at M, checked against M by the
# launcher before it connects and against the clone here, in every mode.
# The whole body is one { ...; exit; } group: bash reads it all from stdin before running any of it, so a child that
# reads stdin cannot eat the rest of the script (bash -s), and every child's stdin is /dev/null.
{
set -u
shopt -u nocasematch nocaseglob   # read6 (A2): an inherited BASHOPTS cannot make a match case-blind
MODE=${1:-}; M=${2:-}
exec < /dev/null
# --- environment-bound constants (the test rewrites only this block)
OUT=/pscratch/sd/j/josephrb/fs4-20261210b
URL=https://github.com/josephbaileyy/MINERvA-OmniFold.git
NHOME=/global/homes/j/josephrb
JPATH=/usr/bin:/bin
QBASH=/bin/bash
NPY=/usr/bin/python3
NPZ=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz
BKG=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/bkg_dump.npz
F0B=/pscratch/sd/j/josephrb/pv-ladder-20261024/products/L-5D-PV_e_closure_nuwro.npz
NPZ_SHA=07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f
BKG_SHA=2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955
F0B_SHA=fff9030e7fd63c538b27c58f2a35417b5d28c3d2f6de2880219b181812215182
# --- end of the block
D=$OUT-deploy
QN=15                     # fs4_t0_queue.sha256's files at the root (STEP-A-PLAN.md: 15 OK, not the 12-10 13)
SMOKE_TASKS=16            # smoke.tsv's rows (STEP-A-PLAN.md: smoke 16 [8, 8])
# The GPU bind, verbatim from arrays-a-20261210/login_arrays_a.sh:279 (at c235a9d1) but for -N, which each mode gives
# (2 smoke, 8 full); with each mode's -q, on the command line it overrides sbatch_fs4_t0.sh's #SBATCH --account=m3246
# --constraint=cpu --qos.
SB=(-A m3246_g -C gpu --gpus-per-node=4 --exclusive --no-requeue)
LANES=8                   # the job's T0_LANES (1-8; DIR-ORDER-T0-GPU-REBIND-20261215 (2)): a cap is a commit here
FRE='^gpu(&a100)?$'       # Slurm's Features readback of -C gpu: "Features=gpu&a100" on Perlmutter (receipts/smoke-20261217T133037Z)
# pscratch NEED per mode (DIR-RULING-PSCRATCH-20261217, accepted bounds): smoke 0.1 GiB / 400 inodes, full 0.5 GiB / 1500.
SMOKE_NEED_B=107374183; SMOKE_NEED_I=400; FULL_NEED_B=536870912; FULL_NEED_I=1500
QUOTA_PCT=90              # pscratch stays <= 90% of quota after the job (the director, 2026-12-04; eav139 order3's rule)
stop() { local rc=$1; shift; echo "STOP: $*"; exit "$rc"; }
echo "fs4-t0 login: mode=$MODE M=$M host=$(hostname) start=$(date -u +%FT%TZ)"
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop 2 "M is not 40 hex"
case "$MODE" in deploy|queue|smoke|full) ;; *) stop 2 "unknown mode [$MODE]" ;; esac
[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"
# cov2d parity with login_arrays_a.sh and login_f0.sh (director 2026-12-15): in every mode, before anything is written,
# refuse while a cov2d job of ours from the last 14 days is in a non-terminal state. The three lines are theirs.
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop 3 "sacct failed"
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") \
  || stop 3 "could not read sacct's rows"
[ -z "$cv" ] || stop 3 "a cov2d job is unended: $cv"
echo "cov2d: no unended cov2d job in sacct's last 14 days"
T=$(mktemp -d "${TMPDIR:-/tmp}/fs4t0.XXXXXX") || stop 3 "mktemp -d"
trap 'rm -rf -- "${T:?}"' EXIT
cat > "$T/bound.sha256" <<'SUMS'
ea3c6998d33f45c831b80da5e5228032a19fc392018ede54a7f52f2f283d1d48  setup_salloc_env.sh
b5db39b979ee4146e89eabec18541971a386b3b25956b2eb152d9a7e93f4df0e  nd-unfolding/sbatch_fs4_t0.sh
3e2d33e3bd07d6bca62af48ddd7000c883fd15f83a5d43f2ba9a0d5e889fd601  nd-unfolding/fs4_t0_entry.py
a1b4c60bf7c790deeaabbf859ab37273858bacf7c6944bbbb82661c28d684a6a  nd-unfolding/fs4_t0_queue.py
7654d48485ad9c22cd373827a5ed8cec5bec2446d89d6990624385cb4c644b28  nd-unfolding/fs4_t0_queue.sha256
6ed3cd5425553f40615705e8ebf3d98d1c728ccefdb0d5c1f73902cd84f4fda2  nd-unfolding/fs4_manifest.py
5fba18cc764d95d1f61a5847d67f66465bd84ad9e7565f07d94711b1a0c23898  nd-unfolding/fs4_readout.py
8fbfb7031fbb09147db18c619286b0ca656513eb4ead946d5215dda83850b1df  nd-unfolding/sbatch_fd_stab.sh
03b85a6fb5d9ee97cb4e489ee69186f208a4d7d8c261b40dd9d64e4e41b81415  nd-unfolding/estimator_stability_probe.py
bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7  nd-unfolding/s5e_candidate.py
c25b7534fb4044ca6f72e933763e46d0670639878effdeef1980f09ef48e5af1  nd-unfolding/s5n_pseudo.py
789271bb76e0d589e8b3252ce72ef7e4fab40acdf1ab4744162bd64e339fd2ab  nd-unfolding/s5p_nullexp.py
7ad8ca0f73989128b783b59d55670687c293d186b2643ea799a3e67c047bf185  nd-unfolding/s5p_numerics.py
1e25d57bd862c84169d9edd4abd57e8aa0e7deb1b35c7cbe3332cc9b14c362de  nd-unfolding/s5c_unfold.py
827679e265e38c70d75ee2a6e2bfcca6f833225000a90f59cbd9aadbcf155212  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/t0-fix/ratio-relocation.json
f151eb9dcf286e4ce0bd2d514f2e6b367591d6515445ab6f4930b20850af8c85  nd-unfolding/eavail_pion_mass.py
391fdc82d57357433c52c723599aec86a846564a83d09b70378d5c0fb7a3677b  nd-unfolding/estimator_stability_analyze.py
0dfa722c2b74abed09fb255ccb7c0e80e6c55eb922ea1326dd74e6c880697aa2  nd-unfolding/fd_f0_regrade.py
75cb60531ea87f0738d26842183babbe16c3bdab9817548326492e7e675bd28c  nd-unfolding/flux_universe.py
24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582  nd-unfolding/omnifold_nn_core.py
c70319c06907d2e099cca908b012025b6343b5d52cf380444a2fcacb594ab976  nd-unfolding/project_cov_nd.py
b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7  nd-unfolding/s1_assemble.py
e47f0d8f5677f53fe80f8d9d44b461788e0677992574877922b462d0e25ce37c  nd-unfolding/s5c_coverage.py
b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c  nd-unfolding/s5c_pseudo.py
3e0b3975c0893f1e7506359b1ea956d2beadc0025bc494afca4b4ba8d4c0b6df  nd-unfolding/s5c_samplesize.py
6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f  nd-unfolding/s5e_deform.py
c47e9dd3feef9eab323e40f4e0da770ad67e86431a1ce95f99a10007decc66c1  nd-unfolding/s5e_trace.py
26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71  nd-unfolding/s5p_stage1_inspect.py
40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913  nd-unfolding/s5p_truths.py
805a00063a6136e25c6f8f57d228ec996c85a9bc997981632643baeee6c13d80  nd-unfolding/s5p_universe.py
2161e7ca3c5bbacdac69b6b59456c8a5d5fba2e4b9c3047a531d6467f01b6d22  nd-unfolding/seed_offset_policy.py
c5ab5ca49e9b766140f26891a33b5665099daee33816f3a0247a23869a884267  nd-unfolding/unfold_nd_omnifold_unbinned.py
dde84d0a36b9bb7b2b747b27f3d6b3aa86e9bc004003d20a9f3ac0c0d6bb4977  nd-unfolding/uq_math.py
454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5  nd-unfolding/xsec_nd.py
SUMS
NB=$(awk 'END { print NR }' "$T/bound.sha256")
[ "$NB" -gt 0 ] || stop 9 "the bound list is empty"

bound_ok() {   # the deploy is at M, clean, and holds the bound files' bytes
  local h st ok n
  [ -d "$D" ] && [ ! -L "$D" ] || stop 9 "no deploy $D"
  h=$(git -C "$D" rev-parse HEAD) || stop 9 "git rev-parse in the deploy"
  [ "$h" = "$M" ] || stop 9 "the deploy is at $h, not M"
  st=$(git -C "$D" --no-optional-locks status --porcelain) || stop 9 "git status in the deploy"
  [ -z "$st" ] || stop 9 "the deploy is not clean: ${st:0:300}"
  ok=$(cd "$D" && sha256sum --strict -c "$T/bound.sha256" 2>&1) || stop 9 "the bound files differ: ${ok:0:600}"
  n=$(printf '%s\n' "$ok" | grep -c ': OK$')
  [ "$n" = "$NB" ] || stop 9 "$n of $NB bound files OK"
  echo "bound: the $NB bound files in the deploy are their bytes at M"
}
queue_ok() {   # the queue at the root: QN files, each OK against the deploy's committed sums
  local ok n
  n=$(awk 'END { print NR }' "$D/nd-unfolding/fs4_t0_queue.sha256") || stop 4 "the deploy's fs4_t0_queue.sha256"
  [ "$n" = "$QN" ] || stop 4 "fs4_t0_queue.sha256 lists $n files, not $QN"
  ok=$(cd "$OUT" && sha256sum --strict -c "$D/nd-unfolding/fs4_t0_queue.sha256" 2>&1) || stop 4 "queue sums: ${ok:0:600}"
  n=$(printf '%s\n' "$ok" | grep -c ': OK$')
  [ "$n" = "$QN" ] || stop 4 "$n of $QN queue files OK"
  echo "queue: the $QN queue files at $OUT are OK against the deploy's sums"
}
pins_ok() {   # pins_ok <path> <sha256> ...: each read with O_NOATIME, never followed through a link
  "$NPY" -I -c 'import hashlib, os, sys
a = sys.argv[1:]
for p, w in zip(a[::2], a[1::2]):
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME); h = hashlib.sha256()
    while True:
        b = os.read(fd, 1 << 24)
        if not b: break
        h.update(b)
    os.close(fd); g = h.hexdigest(); print(g, p, "ok" if g == w else "MISMATCH")
    if g != w: sys.exit(4)' "$@" || stop 4 "input pins"
  echo "pins: $(( $# / 2 )) input files ok"
}
submit() {   # submit <job name> <QOS ERE> <nodes> <TimeLimit> <sbatch args...>: one sbatch, Slurm's readback, scancel on a mismatch
  local jn=$1 qre=$2 nn=$3 tl=$4 out rc id q n t j i a f src prc sc
  shift 4
  trap '' INT TERM HUP      # the sbatch and its readback are not split by a signal; timeout's -k 10 still ends us
  # every status is taken in an if (read5: nothing here depends on bash -e being off), and once a job id exists every
  # path either prints SUBMITTED after a full match or reaches scancel
  if out=$(/usr/bin/env -i HOME="$NHOME" PATH="$JPATH" T0_LANES="$LANES" sbatch "$@" 2>&1); then rc=0; else rc=$?; fi
  echo "$out"; echo "sbatch_rc=$rc"
  id=$(printf '%s\n' "$out" | sed -n 's/^Submitted batch job \([0-9][0-9]*\)$/\1/p')
  [ -n "$id" ] || stop 5 "no job id from sbatch (rc $rc)"
  [ "$(printf '%s\n' "$id" | awk 'END { print NR }')" = 1 ] || stop 5 "sbatch printed more than one job id"
  # read4/read5 (A2): scontrol's stdout only (the A1 smoke read its readback through a pipe, so stdout is proven), from
  # a file; its exit must be 0; the bytes must be printable ASCII or newline; tokens split on space and newline (the A1
  # receipt's own form), and each of the seven keys must be exactly one token's key. Anything else is a mismatch.
  if scontrol show job "$id" > "$T/scontrol.out" 2> "$T/scontrol.err"; then src=0; else src=$?; fi
  echo "scontrol_rc=$src"
  if [ -s "$T/scontrol.err" ]; then echo "scontrol stderr:"; head -c 4096 "$T/scontrol.err" | cat -v || true; fi
  if "$NPY" -I -c 'import sys
K = ("JobId", "JobName", "Account", "QOS", "NumNodes", "TimeLimit", "Features")
with open(sys.argv[1], "rb") as fh:
    raw = fh.read(65537)
if len(raw) > 65536:
    print("readback over 64 KiB"); sys.exit(1)
if any(not (32 <= c < 127 or c == 10) for c in bytearray(raw)):
    print("readback has a byte outside printable ASCII"); sys.exit(1)
seen = dict((k, []) for k in K)
for tok in raw.decode("ascii").split():
    k, eq, v = tok.partition("=")
    if eq and k in seen:
        seen[k].append(v)
for k in K:
    for v in seen[k]:
        print(k + "=" + v)
bad = [k for k in K if len(seen[k]) != 1]
if bad:
    print("readback keys not exactly once: " + " ".join(bad)); sys.exit(1)
with open(sys.argv[2], "w") as fh:
    fh.write("".join(seen[k][0] + "\n" for k in K))' "$T/scontrol.out" "$T/readback.vals" > "$T/readback.txt" 2>&1; then prc=0; else prc=$?; fi
  cat "$T/readback.txt" || true
  squeue -h -j "$id" -o '%i|%j|%T|%r|%S|%q|%l|%D' || echo "squeue_rc=$?"
  # read6 (A2): the values come only from the parser's own file, read by builtins inside the if (no external command,
  # no errexit exit between here and scancel)
  if [ "$rc" = 0 ] && [ "$src" = 0 ] && [ "$prc" = 0 ] && { IFS= read -r i && IFS= read -r j && IFS= read -r a && IFS= read -r q && IFS= read -r n && IFS= read -r t && IFS= read -r f; } < "$T/readback.vals" && [ "$i" = "$id" ] && [ "$j" = "$jn" ] && [ "$a" = m3246_g ] && [[ $f =~ $FRE ]] && [[ $q =~ ^($qre)$ ]] && [[ $n =~ ^$nn(-$nn)?$ ]] && [ "$t" = "$tl" ]; then
    echo "SUBMITTED JobId=$id JobName=$jn Account=$a QOS=$q NumNodes=$n TimeLimit=$t Features=$f"
    return 0
  fi
  if scancel "$id"; then sc=0; else sc=$?; fi
  echo "scancel_rc=$sc"
  [ "$sc" = 0 ] || stop 5 "Slurm's readback of $id is not $jn / m3246_g / $FRE / $qre / $nn nodes / $tl, one of each (rc $rc, scontrol $src, parse $prc), and scancel exited $sc: the job may still be queued"
  stop 5 "Slurm's readback of $id is not $jn / m3246_g / $FRE / $qre / $nn nodes / $tl, one of each (rc $rc, scontrol $src, parse $prc): cancelled"
}
quota_ok() {   # quota_ok <need bytes> <need inodes>: showquota's one pscratch row; after the job, used + NEED stays
  # <= QUOTA_PCT% of quota in space AND inodes. Each printed figure may be rounded, so used counts one display unit more
  # and quota one less (eav139 order3, read b3-p-r2). Read4-6 (A2): stdout and stderr each to its own file (no byte
  # dropped by a command substitution, and never merged, so one stream cannot splice into a line of the other: read6);
  # the table may be on either (the receipts were captured 2>&1, so either is accepted: the director, 2026-12-17) but on
  # exactly one; each stream at most 64 KiB of printable ASCII. That stream must hold ONE table: a border, the header,
  # a border, rows that each match every cell, a closing border; no table-shaped line (| or +, however indented)
  # outside it; exactly one row whose filesystem cell is pscratch.
  # Figures are bounded decimals compared in exact integers; the pscratch row's printed percents must agree with its
  # figures (a sanity check on columns, deliberately loose: one display unit on each of the three values). Anything
  # else STOPs (no override). Every status is taken in an if.
  local rc v
  if showquota > "$T/showquota.out" 2> "$T/showquota.err"; then rc=0; else rc=$?; fi
  head -c 65536 "$T/showquota.out" 2> /dev/null | cat -v || true
  if [ -s "$T/showquota.err" ]; then echo "showquota stderr:"; head -c 65536 "$T/showquota.err" 2> /dev/null | cat -v || true; fi
  [ "$rc" = 0 ] || stop 6 "showquota exited $rc"
  if v=$("$NPY" -I -c 'import re, sys
from fractions import Fraction as F
def no(why):
    print(why); sys.exit(1)
opath, epath, nb, ni, pct = sys.argv[1:6]
if not all(re.match(r"^[0-9]{1,12}\Z", x) for x in (nb, ni, pct)): no("quota_ok arguments are not small integers")
nb, ni, pct = int(nb), int(ni), int(pct)
def stream(path, name):
    with open(path, "rb") as fh:
        raw = fh.read(65537)
    if len(raw) > 65536: no("showquota printed more than 64 KiB on " + name)
    if any(not (32 <= c < 127 or c == 10) for c in bytearray(raw)): no("showquota printed a byte outside printable ASCII on " + name)
    return raw.decode("ascii").split("\n")
def tabled(l):   # a table-shaped line, however indented (read6)
    return l.lstrip(" ").startswith(("|", "+"))
out, err = stream(opath, "stdout"), stream(epath, "stderr")
# read6 (A2): the streams are never merged, so no write on one can land inside a line of the other. The table must be
# on exactly one stream (stdout, or stderr alone); the other may carry only lines that are not table-shaped.
has = [n for n, ls in (("stdout", out), ("stderr", err)) if any(tabled(l) for l in ls)]
if len(has) != 1: no("showquota table lines on %s, not exactly one stream" % (" and ".join(has) or "neither stream"))
lines = out if has == ["stdout"] else err
c = r"\s*\|\s*"
head = "^\\|" + c.join(["\\s*File system", "Space used", "Space quota", "Space used \\(%\\)", "Inode used", "Inode quota",
                         "Inode used \\(%\\)"]) + "\\s*\\|$"
border = re.compile(r"^\+(-+\+){7}$")
num = r"(0|[1-9][0-9]{0,5})(?:\.([0-9]{1,4}))?"
pc = r"(0|[1-9][0-9]{0,2})(?:\.([0-9]))?%"
row = re.compile("^\\|\\s*([a-z]+)" + c + num + "(B|KiB|MiB|GiB|TiB|PiB)" + c + num + "(B|KiB|MiB|GiB|TiB|PiB)" + c + pc + c
                 + num + "(K|M|G|)" + c + num + "(K|M|G|)" + c + pc + "\\s*\\|$")
hs = [i for i, l in enumerate(lines) if re.match(head, l)]
if len(hs) != 1: no("showquota has no single header line")
h = hs[0]
if h < 1 or h + 1 >= len(lines) or not border.match(lines[h - 1]) or not border.match(lines[h + 1]):
    no("showquota header is not between two border lines")
e = h + 2
while e < len(lines) and not border.match(lines[e]):
    e += 1
if e >= len(lines): no("showquota table has no closing border")
ms = []
for l in lines[h + 2:e]:
    m = row.match(l)
    if not m: no("showquota table row not read: " + l[:200])
    ms.append(m)
for i, l in enumerate(lines):
    if (i < h - 1 or i > e) and tabled(l): no("showquota has a table line outside its one table: " + l[:200])
ps = [m for m in ms if m.group(1) == "pscratch"]
if len(ps) != 1: no("showquota table has %d pscratch rows, not 1" % len(ps))
m = ps[0]
BU = {"B": 1, "KiB": 2**10, "MiB": 2**20, "GiB": 2**30, "TiB": 2**40, "PiB": 2**50}
IU = {"": 1, "K": 10**3, "M": 10**6, "G": 10**9}
def fig(i, d, u, units):   # (value, one display unit), exact
    q = F(10) ** -len(d or "")
    return (F(int(i)) + (F(int(d)) * q if d else 0)) * units[u], q * units[u]
def pcf(i, d):
    return F(int(i)) + (F(int(d), 10) if d else 0)
def agrees(u, q, p):   # the printed percent, +- one printed unit, meets used/quota, each +- one display unit
    (uv, uu), (qv, qu), (pv, pu) = u, q, p
    lo, hi = (uv - uu) * 100, (uv + uu) * 100
    return lo <= (pv + pu) * (qv + qu) and hi >= (pv - pu) * (qv - qu)
g = m.groups()
su, sq = fig(g[1], g[2], g[3], BU), fig(g[4], g[5], g[6], BU)
iu, iq = fig(g[9], g[10], g[11], IU), fig(g[12], g[13], g[14], IU)
ub, qb, ui, qi = su[0] + su[1], sq[0] - sq[1], iu[0] + iu[1], iq[0] - iq[1]
if qb <= 0 or qi <= 0: no("showquota pscratch quota is not above one display unit: " + m.group(0)[:200])
spc = (pcf(g[7], g[8]), F(1, 10) if g[8] else F(1)); ipc = (pcf(g[15], g[16]), F(1, 10) if g[16] else F(1))
if not (agrees(su, sq, spc) and agrees(iu, iq, ipc)): no("showquota pscratch percents disagree with its figures: " + m.group(0)[:200])
ok = 100 * (ub + nb) <= pct * qb and 100 * (ui + ni) <= pct * qi
print("pscratch after +%d bytes and +%d inodes (one display unit each side): space %.2f%%, inodes %.2f%% of quota (limit %d%%): %s"
      % (nb, ni, float(100 * (ub + nb) / qb), float(100 * (ui + ni) / qi), pct, "ok" if ok else "over"))
sys.exit(0 if ok else 1)' "$T/showquota.out" "$T/showquota.err" "$1" "$2" "$QUOTA_PCT" 2>&1); then rc=0; else rc=$?; fi
  printf '%s\n' "$v"
  [ "$rc" = 0 ] || stop 6 "pscratch quota: $(printf '%s\n' "$v" | tail -n 1)"
}

none_queued() {   # no fs4_t0_ job of ours is pending or running
  local q
  q=$(squeue --me -h -o '%i %j' | awk '$2 ~ /^fs4_t0_/') || stop 3 "squeue"
  [ -z "$q" ] || stop 3 "an fs4_t0_ job is already queued: $q"
}

case "$MODE" in
deploy)
  for p in "$OUT" "$D"; do [ ! -e "$p" ] && [ ! -L "$p" ] || stop 3 "$p exists"; done
  git clone -q "$URL" "$D" || stop 3 "git clone"
  git -C "$D" -c advice.detachedHead=false checkout -q --detach "$M" || stop 3 "git checkout M"
  git -C "$D" merge-base --is-ancestor "$M" origin/main || stop 9 "M is not on origin/main"
  bound_ok
  echo "porcelain_ignored=$(git -C "$D" --no-optional-locks status --porcelain --ignored | awk 'END { print NR }')"
  echo "du: $(du -sh "$D" | cut -f1)"
  echo "DEPLOY-OK M=$M deploy=$D files=$NB" ;;
queue)
  [ ! -e "$OUT" ] && [ ! -L "$OUT" ] || stop 3 "$OUT exists"
  bound_ok
  /usr/bin/env -i HOME="$NHOME" PATH=/usr/bin:/bin "$QBASH" --noprofile --norc -c 'source "$1/setup_salloc_env.sh" > /dev/null 2>&1 && cd "$1" && python3 -c "import lightgbm, scipy, numpy" && python3 -B nd-unfolding/fs4_t0_queue.py --root "$2" --out "$2"' _ "$D" "$OUT"
  qrc=$?; echo "queue_rc=$qrc"
  [ "$qrc" = 0 ] || stop 4 "fs4_t0_queue.py rc $qrc"
  queue_ok
  pins_ok "$NPZ" "$NPZ_SHA" "$BKG" "$BKG_SHA" "$F0B" "$F0B_SHA"
  ls -la "$OUT"
  echo "QUEUE-OK M=$M root=$OUT files=$QN" ;;
smoke)
  bound_ok
  [ -d "$OUT" ] && [ ! -L "$OUT" ] || stop 3 "no root $OUT (queue first)"
  queue_ok
  for p in log-smoke log-full; do [ ! -e "$OUT/$p" ] || stop 3 "$OUT/$p exists"; done
  pins_ok "$NPZ" "$NPZ_SHA" "$BKG" "$BKG_SHA" "$F0B" "$F0B_SHA"
  quota_ok "$SMOKE_NEED_B" "$SMOKE_NEED_I"
  none_queued
  submit fs4_t0_smoke gpu_debug 2 00:30:00 "${SB[@]}" -N 2 -q debug --time=00:30:00 --job-name=fs4_t0_smoke --output="$OUT/%x_%j.out" \
    "$D/nd-unfolding/sbatch_fs4_t0.sh" smoke "$D" "$M" "$OUT" 0.60 "$F0B"
  echo "SMOKE-OK M=$M" ;;
full)
  bound_ok
  [ -d "$OUT" ] && [ ! -L "$OUT" ] || stop 3 "no root $OUT"
  queue_ok
  [ ! -e "$OUT/log-full" ] || stop 3 "$OUT/log-full exists"
  for s in STOP FAILED; do [ ! -e "$OUT/log-smoke/$s" ] || stop 4 "the smoke left log-smoke/$s"; done
  [ "$(cat "$OUT/log-smoke/READOUT" 2> /dev/null)" = 0 ] || stop 4 "the smoke's READOUT is not 0"
  grep -q "\"tasks\": $SMOKE_TASKS, \"ended\": $SMOKE_TASKS, \"rc\": 0" "$OUT/log-smoke/DONE" 2> /dev/null || stop 4 "the smoke's DONE is not $SMOKE_TASKS of $SMOKE_TASKS ended, rc 0"
  pins_ok "$NPZ" "$NPZ_SHA" "$BKG" "$BKG_SHA"
  quota_ok "$FULL_NEED_B" "$FULL_NEED_I"
  none_queued
  submit fs4_t0_full gpu_regular 8 01:10:00 "${SB[@]}" -N 8 -q regular --time=01:10:00 --job-name=fs4_t0_full \
    --output="$OUT/%x_%j.out" "$D/nd-unfolding/sbatch_fs4_t0.sh" full "$D" "$M" "$OUT" 7.2 gpu_regular 01:10:00
  echo "FULL-OK M=$M" ;;
esac
echo "end=$(date -u +%FT%TZ)"
exit
}
