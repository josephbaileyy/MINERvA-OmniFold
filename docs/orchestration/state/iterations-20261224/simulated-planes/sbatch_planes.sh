#!/usr/bin/env -S -u BASH_ENV -u ENV /bin/bash --noprofile --norc
#SBATCH --account=m5425
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --time=0:06:00
#SBATCH --job-name=planes
#SBATCH --export=NIL
#SBATCH --output=/pscratch/sd/j/josephrb/planes-r1-stage/slurm-%j.out
#SBATCH --error=/pscratch/sd/j/josephrb/planes-r1-stage/slurm-%j.err
# Which scintillator planes do the simulation files have? One node, one process with 12 workers: read_planes.py (rules: PLANES-RULES.md).
#
#   sbatch sbatch_planes.sh <M deploy> <M>
#
# <M deploy>: a clean checkout at commit M. It reads the 12 simulated event files of event-paths.txt and no measured event, read-only, without changing their access times.
# It writes only below W, which the login's submit created empty; the stage takes Slurm's own output. The logs don't show what came out.
# Never at the same time as another job that reads these files: it stops (exit 2) if one of BUSY is queued or running, and the program stops (exit 4) if an access time moves.
# Exit: 0 finished; 2 a guard, no event file was opened; 3 it would take too long; 4 an error. After sbatch_constants.sh (energy-constants).
# Local test: PL_LOCAL_TEST=1 with PL_T_W, PL_T_PY, PL_T_ROOT, PL_T_LIST, PL_T_PATHS, PL_T_QUEUE; never with a cluster path.
set -o pipefail
W=/pscratch/sd/j/josephrb/planes-r1
PY=/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python
ROOT=/pscratch/sd/j/josephrb/minerva/minerva_large_files
WORKERS=12
BUSY="energy_constants|c6a|movedpass|rdx_s.*"   # names of jobs that read the same files
MAX_HOURS=0.08            # the program stops itself if it expects more; the signed limit is 0.1 node-hours
WALL=300                  # seconds; the job's limit is 360
PKG_REL=docs/orchestration/state/iterations-20261224/simulated-planes
LIST_REL=publication/release/preservation/anatuple-checksums/ANATUPLE-SHA256.tsv
LIST_SHA=913e004d538c6d47932ba5a343d382d2a599be1c6f143ab64f49ccbd40bdf7b1
stop() { echo "[planes] STOP: $*" >&2; exit 2; }

# the environment: once more under env -i with only named variables
if [ "${PL_REEXEC:-}" != 1 ]; then
    keep=(PL_REEXEC=1 HOME=/global/homes/j/josephrb PATH=/usr/bin:/bin LC_ALL=C PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
          GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null)
    for v in $(compgen -e); do case "$v" in SLURM_*|PL_LOCAL_TEST|PL_T_*) keep+=("$v=${!v}") ;; esac; done
    exec /usr/bin/env -i "${keep[@]}" /bin/bash --noprofile --norc "$0" "$@"
fi
DM="${1:-}"; M="${2:-}"
[ $# -eq 2 ] && [ -n "$DM" ] && [[ "$M" =~ ^[0-9a-f]{40}$ ]] || stop "usage: sbatch_planes.sh <M deploy> <M>"
P="$DM/$PKG_REL"; LIST="$DM/$LIST_REL"; PATHS="$P/event-paths.txt"
if [ -n "${SLURM_JOB_ID:-}" ]; then
    [ -z "${PL_LOCAL_TEST:-}" ] || stop "PL_LOCAL_TEST inside Slurm"
    [ "${SLURM_JOB_NUM_NODES:-}" = 1 ] && [ "${SLURM_JOB_NAME:-}" = planes ] || stop "not one node, or another job name"
    queue=$(squeue --me -h -o "%j") || stop "squeue"
    info=$(scontrol show job "$SLURM_JOB_ID" 2>/dev/null) || stop "scontrol"
    case "$info" in *TimeLimit=00:06:00*) ;; *) stop "the time limit isn't 6 minutes" ;; esac
else
    [ "${PL_LOCAL_TEST:-}" = 1 ] || stop "outside Slurm"
    W=${PL_T_W:?}; PY=${PL_T_PY:?}; ROOT=${PL_T_ROOT:?}; LIST=${PL_T_LIST:?}; PATHS=${PL_T_PATHS:?}; WORKERS=2; LIST_SHA=$(sha256sum < "$LIST" | cut -c1-64); queue=$(cat "${PL_T_QUEUE:?}") || stop "squeue"
    case "$W$PY$ROOT$LIST$PATHS$PL_T_QUEUE" in */pscratch/*|*/global/*) stop "a local test names a cluster path" ;; esac
fi
busy=$(grep -x -E "$BUSY" <<< "$queue" | head -n 1); [ -z "$busy" ] || stop "the job $busy is queued or running and reads the same files"
# the checkout: at M, clean, with the reviewed files
[ -d "$DM" ] && [ ! -L "$DM" ] || stop "no M deploy"
[ "$(git -C "$DM" -c core.fsmonitor=false rev-parse HEAD 2>/dev/null)" = "$M" ] || stop "the deploy isn't at M"
st=$(git -C "$DM" -c core.fsmonitor=false --no-optional-locks status --porcelain 2>/dev/null) && [ -z "$st" ] || stop "the deploy isn't clean"
(cd "$P" && sha256sum -c --quiet --strict PACKAGE.sha256) || stop "a file of the package has another sum"
[ "$(sha256sum < "$LIST" | cut -c1-64)" = "$LIST_SHA" ] || stop "the list of files has another sum"
# 12 different paths, all in the list; the program itself checks that they are the 12 middle runs
[ "$(wc -l < "$PATHS")" = 12 ] && [ "$(sort -u "$PATHS" | wc -l)" = 12 ] || stop "event-paths.txt doesn't hold 12 paths"
[ "$(awk -F'\t' -v r="$ROOT/" '{print r $4}' "$LIST" | grep -c -x -F -f "$PATHS")" = 12 ] || stop "a path of event-paths.txt isn't in the list"
# every one of these files is there with its listed size, before the first one is opened
differ=$(comm -3 <(awk -F'\t' -v r="$ROOT/" '$4 ~ /_Playlist\.root$/ {print $2 " " r $4}' "$LIST" | grep -F -f "$PATHS" | sort) <(xargs -d '\n' stat -c '%s %n' < "$PATHS" 2>/dev/null | sort) | sed 's/^[[:space:]]*[0-9]* //' | sort -u | wc -l)
[ "$differ" = 0 ] || stop "$differ event files are missing or have another size than in the list"
[ -x "$PY" ] || stop "no python"
[ -d "$W" ] && [ ! -L "$W" ] && [ -z "$(ls -A "$W")" ] || stop "W is missing or not empty"

umask 022
mkdir "$W/logs" || stop "mkdir logs"
echo "[planes] job=${SLURM_JOB_ID:-local} host=$(hostname) M=$M start=$(date -u +%FT%TZ)"
"$PY" -I -B -c 'import sys, numpy, uproot, awkward; print(sys.version.split()[0], "numpy", numpy.__version__, "uproot", uproot.__version__, "awkward", awkward.__version__)' > "$W/logs/python.txt" 2>&1 || stop "python can't import numpy, uproot and awkward"
printf '{"root": "%s", "list": "%s", "list_sha256": "%s", "paths": "%s", "workers": %s, "max_node_hours": %s}\n' "$ROOT" "$LIST" "$LIST_SHA" "$PATHS" "$WORKERS" "$MAX_HOURS" > "$W/config.json"
/usr/bin/time -v -o "$W/logs/time.txt" timeout -k 10 "$WALL" "$PY" -I -B "$P/read_planes.py" "$W/config.json" "$W/out" > "$W/logs/run.log" 2>&1; rc=$?
echo "$rc" > "$W/logs/rc"
(cd "$W" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum) > "$W/SHA256SUMS"
echo "[planes] rc=$rc end=$(date -u +%FT%TZ)"
case "$rc" in 0|3) exit "$rc" ;; *) exit 4 ;; esac
