#!/usr/bin/env -S -u BASH_ENV -u ENV /bin/bash --noprofile --norc
#SBATCH --account=m3246_g
#SBATCH --constraint=gpu
#SBATCH --qos=gpu_debug
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --time=0:30:00
#SBATCH --job-name=g0_proton
#SBATCH --export=NIL
#SBATCH --output=/pscratch/sd/j/josephrb/protonmult-g0-20261224-stage/slurm-%j.out
#SBATCH --error=/pscratch/sd/j/josephrb/protonmult-g0-20261224-stage/slurm-%j.err
# G0 of the proton-multiplicity program (G0-DECLARATION-DRAFT.md; PROTON-G0-OPTIONS and -O5-AMEND/-AMEND-2, 2026-12-21).
# One gpu_debug node runs ONE process: g0_produce.py under the omnifold_py310 python (uproot), from the M deploy. It
# reads the 12 playlists' first AnaTuples (headers), the 1B AnaTuples' section-2 and identity branches, the selected
# set (the G2 FPS merged omnifile), the bkgaware 1B event loop on CFS (counts only), the merge-completeness directory,
# the generator inputs (stat only) and W/hsi-ls.txt, and writes only W/g0.out. Adapted from step4/e-witness's
# sbatch_e_witness.sh (its re-exec, guards and status are that file's code).
#
#   sbatch sbatch_g0.sh <M deploy> <M>
#
# <M deploy> is a clean checkout at M. W and the stage are fixed below. The login's submit created W holding exactly
# hsi-ls.txt; anything else in W stops the job. Exit codes: 0 the producer ended rc 0; 2 usage/guard; 4 the producer
# ended non-zero (its OUT says why and reads INCOMPLETE). Local tests run outside Slurm with G0_LOCAL_TEST=1; they may
# name other paths, never under /pscratch or /global.
set -o pipefail
W_DECLARED=/pscratch/sd/j/josephrb/protonmult-g0-20261224
STAGE_DECLARED=/pscratch/sd/j/josephrb/protonmult-g0-20261224-stage
PY_DECLARED=/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python   # uproot 5.6.9 (VERDICT-20260920 :176)
# the 1B selected set (declaration section 5 item 4): G2_MEFHC_MERGE_RECEIPT.json:26-28, sha256 9a16331f, 113496440965 B
SELSET_DECLARED=/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/g2_fullevent/merged/runEventLoopOmniFold_G2_FPS_MEFHC.root
PKG_REL=docs/orchestration/state/measurement-paper/v21-design/proton-mult-g0-20261220
PRODUCE_WALL=1500         # seconds; the job's limit is 1800

stop() { local rc=$1; shift; echo "[g0] STOP: $*" >&2; [ -n "${W:-}" ] && [ -d "$W" ] && [ -d "$W/logs" ] && \
    printf '{"stop": "%s", "rc": %s}\n' "$(printf '%s' "$*" | tr -d '"\\' | tr '\n' ' ')" "$rc" > "$W/status.json"; exit "$rc"; }

# --- the environment: re-execute once under env -i with only named variables (sbatch_e_witness.sh) ---
if [ "${G0_REEXEC:-}" != 1 ]; then
    keep=(G0_REEXEC=1 HOME=/global/homes/j/josephrb PATH=/usr/bin:/bin LC_ALL=C PYTHONDONTWRITEBYTECODE=1
          PYTHONNOUSERSITE=1 OMP_NUM_THREADS=1 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null)
    for v in $(compgen -e); do case "$v" in SLURM_*) keep+=("$v=${!v}") ;; esac; done
    if [ -z "${SLURM_JOB_ID:-}" ] && [ "${G0_LOCAL_TEST:-}" = 1 ]; then
        keep=(G0_REEXEC=1 "HOME=$HOME" "PATH=$PATH" LC_ALL=C PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
              OMP_NUM_THREADS=1 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null G0_LOCAL_TEST=1)
        for v in $(compgen -e); do case "$v" in G0_T_*) keep+=("$v=${!v}") ;; esac; done
    fi
    exec /usr/bin/env -i "${keep[@]}" /bin/bash --noprofile --norc "$0" "$@"
fi

DM="${1:-}"; M="${2:-}"
[ $# -eq 2 ] && [ -n "$DM" ] && [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "usage: sbatch_g0.sh <M deploy> <M>" >&2; exit 2; }
if [ -n "${SLURM_JOB_ID:-}" ]; then
    [ -z "${G0_LOCAL_TEST:-}" ] || { echo "[g0] STOP: G0_LOCAL_TEST inside Slurm" >&2; exit 2; }
    JOB=$SLURM_JOB_ID; W=$W_DECLARED; STAGE=$STAGE_DECLARED; PY=$PY_DECLARED; SELSET=$SELSET_DECLARED
    [ "${SLURM_JOB_NUM_NODES:-}" = 1 ] || { echo "[g0] STOP: not one node" >&2; exit 2; }
    [ "${SLURM_JOB_NAME:-}" = g0_proton ] || { echo "[g0] STOP: job name ${SLURM_JOB_NAME:-}" >&2; exit 2; }
    info=$(scontrol show job "$JOB" 2>/dev/null) || { echo "[g0] STOP: scontrol" >&2; exit 2; }
    q=$(printf '%s\n' "$info" | grep -o 'QOS=[^ ]*' | head -1); t=$(printf '%s\n' "$info" | grep -o 'TimeLimit=[^ ]*' | head -1)
    [[ "$q" = QOS=gpu_debug || "$q" =~ ^QOS=gpu_debug_ ]] || { echo "[g0] STOP: $q is not gpu_debug" >&2; exit 2; }
    [ "$t" = TimeLimit=00:30:00 ] || { echo "[g0] STOP: $t is not 00:30:00" >&2; exit 2; }
else
    [ "${G0_LOCAL_TEST:-}" = 1 ] || { echo "[g0] STOP: outside Slurm without G0_LOCAL_TEST" >&2; exit 2; }
    JOB=local$$; W=${G0_T_W:?}; STAGE=${G0_T_STAGE:?}; PY=${G0_T_PY:?}; SELSET=${G0_T_SELSET:?}
    case "$W$STAGE$PY$SELSET" in */pscratch/*|*/global/*) echo "[g0] STOP: a local test names a cluster path" >&2; exit 2 ;; esac
fi
[ -d "$STAGE" ] && [ ! -L "$STAGE" ] || { echo "[g0] STOP: no stage $STAGE" >&2; exit 2; }
# W: the login's, a plain directory holding exactly hsi-ls.txt (a plain file)
[ -d "$W" ] && [ ! -L "$W" ] || { echo "[g0] STOP: no G0 root $W (the login's submit creates it)" >&2; exit 2; }
[ -f "$W/hsi-ls.txt" ] && [ ! -L "$W/hsi-ls.txt" ] || { echo "[g0] STOP: no $W/hsi-ls.txt" >&2; exit 2; }
inw=$(cd "$W" && ls -A) || { echo "[g0] STOP: cannot list $W" >&2; exit 2; }
[ "$inw" = hsi-ls.txt ] || { echo "[g0] STOP: $W holds more than hsi-ls.txt: ${inw:0:200}" >&2; exit 2; }
[ -x "$PY" ] || { echo "[g0] STOP: no python $PY" >&2; exit 2; }
# the M deploy: at M, clean, holding this package (read without refreshing its index)
[ -d "$DM" ] && [ ! -L "$DM" ] || { echo "[g0] STOP: no M deploy $DM" >&2; exit 2; }
h=$(git -C "$DM" -c core.fsmonitor=false rev-parse HEAD 2>/dev/null) && [ "$h" = "$M" ] || { echo "[g0] STOP: $DM is at ${h:-?}, not M" >&2; exit 2; }
st=$(git -C "$DM" -c core.fsmonitor=false --no-optional-locks status --porcelain 2>/dev/null) && [ -z "$st" ] || { echo "[g0] STOP: $DM is not clean" >&2; exit 2; }
PROD="$DM/$PKG_REL/g0_produce.py"; GENS="$DM/$PKG_REL/generators.tsv"; MAN="$DM/2d-unfolding/playlist_manifests"
[ -f "$PROD" ] && [ -f "$GENS" ] && [ -d "$MAN" ] || { echo "[g0] STOP: the package is not in $DM" >&2; exit 2; }

umask 022
mkdir "$W/logs" || { echo "[g0] STOP: mkdir $W/logs" >&2; exit 2; }
echo "[g0] job=$JOB host=$(hostname) M=$M W=$W start=$(date -u +%FT%TZ)"
printf '{"stop": "the job did not finish (time limit or interruption)", "rc": null}\n' > "$W/status.json"
PYC=(env -u PYTHONPATH -u PYTHONHOME -u PYTHONSTARTUP -u PYTHONUSERBASE "$PY" -I -B)
"${PYC[@]}" -c 'import sys, numpy, uproot, awkward; print(sys.version.split()[0], "numpy", numpy.__version__, "uproot", uproot.__version__, "awkward", awkward.__version__)' \
    > "$W/logs/python.txt" 2>&1 || stop 2 "the python cannot import numpy, uproot and awkward: $(tail -1 "$W/logs/python.txt")"

# --- the one step: the producer, bounded; it writes only W/g0.out ---
/usr/bin/time -v -o "$W/logs/produce.time" timeout -k 10 "$PRODUCE_WALL" "${PYC[@]}" "$PROD" --manifests "$MAN" \
    --selset "$SELSET" --generators "$GENS" --hsi "$W/hsi-ls.txt" --out "$W/g0.out" > "$W/logs/produce.log" 2>&1
prc=$?
echo "$prc" > "$W/logs/produce.rc"
( cd "$W" && find . -type f ! -name SHA256SUMS ! -name status.json -print0 | sort -z | xargs -0 sha256sum ) > "$W/SHA256SUMS"
if [ "$prc" = 0 ]; then
    printf '{"result": "PRODUCED", "job": "%s", "M": "%s", "rc": 0}\n' "$JOB" "$M" > "$W/status.json"
    echo "[g0] PRODUCED end=$(date -u +%FT%TZ)"; exit 0
fi
printf '{"result": "PRODUCER-NONZERO", "producer_rc": %s, "job": "%s", "M": "%s", "rc": 4}\n' "$prc" "$JOB" "$M" > "$W/status.json"
echo "[g0] the producer ended rc=$prc end=$(date -u +%FT%TZ)"
exit 4
