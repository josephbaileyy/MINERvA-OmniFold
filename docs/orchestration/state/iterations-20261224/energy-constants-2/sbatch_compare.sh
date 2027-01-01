#!/usr/bin/env -S -u BASH_ENV -u ENV /bin/bash --noprofile --norc
#SBATCH --account=m5425
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --time=0:30:00
#SBATCH --job-name=energy_compare
#SBATCH --export=NIL
#SBATCH --output=/pscratch/sd/j/josephrb/energy-constants-r2-stage/slurm-%j.out
#SBATCH --error=/pscratch/sd/j/josephrb/energy-constants-r2-stage/slurm-%j.err
# Do measured and simulated events carry the same energy constants? One node, one process with 64 workers: compare_constants.py, with read_constants.py of the first job.
#
#   sbatch sbatch_compare.sh <M deploy> <M>
#
# <M deploy>: a clean checkout at commit M. It reads event files only from event-paths.txt (1,818 with measured events, all of them; 489 simulated, of which it opens the 36 of the first job), read-only,
# without changing their access times. It writes only below W, which the login's submit created empty; the stage takes Slurm's own output. It also reads the first job's result.json (REF, at its sum). The logs show whether the measured files were read, not what came out.
# Never at the same time as another job that reads these files: it could move an access time, and this job would stop (exit 4).
# Exit: 0 finished; 2 a guard; 3 it would take too long; 4 an error. Pattern: energy-constants/sbatch_constants.sh.
# Local test: EC_LOCAL_TEST=1 with EC_T_W, EC_T_PY, EC_T_ROOT, EC_T_LIST, EC_T_PATHS, EC_T_NDATA, EC_T_REF, EC_T_REF_SHA; never with a cluster path.
set -o pipefail
W=/pscratch/sd/j/josephrb/energy-constants-r2
PY=/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python
ROOT=/pscratch/sd/j/josephrb/minerva/minerva_large_files
NDATA=1818; WORKERS=64
REF=/pscratch/sd/j/josephrb/energy-constants-r1/out/result.json
REF_SHA=804a7950d334a904bd700c0dff7b5ed1e115c32fa6354891d8a20aef4373b6cd
RULES_SHA=478a5da60e74880648f139c00eb09b6468d100d26bb65c65e518ca30a2362a47
MAX_HOURS=0.43            # the program stops itself if it expects more; the signed limit is 0.5 node-hours
WALL=1650                 # seconds; the job's limit is 1800
PKG_REL=docs/orchestration/state/iterations-20261224/energy-constants-2
LIST_REL=publication/release/preservation/anatuple-checksums/ANATUPLE-SHA256.tsv
LIST_SHA=913e004d538c6d47932ba5a343d382d2a599be1c6f143ab64f49ccbd40bdf7b1
stop() { echo "[compare] STOP: $*" >&2; exit 2; }

# the environment: once more under env -i with only named variables
if [ "${EC_REEXEC:-}" != 1 ]; then
    keep=(EC_REEXEC=1 HOME=/global/homes/j/josephrb PATH=/usr/bin:/bin LC_ALL=C PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
          GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null)
    for v in $(compgen -e); do case "$v" in SLURM_*|EC_LOCAL_TEST|EC_T_*) keep+=("$v=${!v}") ;; esac; done
    exec /usr/bin/env -i "${keep[@]}" /bin/bash --noprofile --norc "$0" "$@"
fi
DM="${1:-}"; M="${2:-}"
[ $# -eq 2 ] && [ -n "$DM" ] && [[ "$M" =~ ^[0-9a-f]{40}$ ]] || stop "usage: sbatch_compare.sh <M deploy> <M>"
P="$DM/$PKG_REL"; LIST="$DM/$LIST_REL"; PATHS="$P/event-paths.txt"
if [ -n "${SLURM_JOB_ID:-}" ]; then
    [ -z "${EC_LOCAL_TEST:-}" ] || stop "EC_LOCAL_TEST inside Slurm"
    [ "${SLURM_JOB_NUM_NODES:-}" = 1 ] && [ "${SLURM_JOB_NAME:-}" = energy_compare ] || stop "not one node, or another job name"
    info=$(scontrol show job "$SLURM_JOB_ID" 2>/dev/null) || stop "scontrol"
    case "$info" in *TimeLimit=00:30:00*) ;; *) stop "the time limit isn't 30 minutes" ;; esac
else
    [ "${EC_LOCAL_TEST:-}" = 1 ] || stop "outside Slurm"
    W=${EC_T_W:?}; PY=${EC_T_PY:?}; ROOT=${EC_T_ROOT:?}; LIST=${EC_T_LIST:?}; PATHS=${EC_T_PATHS:?}; NDATA=${EC_T_NDATA:?}; REF=${EC_T_REF:?}; REF_SHA=${EC_T_REF_SHA:?}; WORKERS=4; LIST_SHA=$(sha256sum < "$LIST" | cut -c1-64)
    case "$W$PY$ROOT$LIST$PATHS$REF" in */pscratch/*|*/global/*) stop "a local test names a cluster path" ;; esac
fi
# the checkout: at M, clean, with the reviewed files
[ -d "$DM" ] && [ ! -L "$DM" ] || stop "no M deploy"
[ "$(git -C "$DM" -c core.fsmonitor=false rev-parse HEAD 2>/dev/null)" = "$M" ] || stop "the deploy isn't at M"
st=$(git -C "$DM" -c core.fsmonitor=false --no-optional-locks status --porcelain 2>/dev/null) && [ -z "$st" ] || stop "the deploy isn't clean"
(cd "$P" && sha256sum -c --quiet --strict PACKAGE.sha256) || stop "a file of the package has another sum"
[ "$(sha256sum < "$LIST" | cut -c1-64)" = "$LIST_SHA" ] || stop "the list of files has another sum"
# the paths that the fence knows are exactly the ones that the program can open
diff -q <(awk -F'\t' -v r="$ROOT/" '$4 ~ /^(Data|MC\/StandardMC)\/Playlist1[A-P]\/MasterAnaDev_(data|mc)_AnaTuple_run[0-9]+_Playlist\.root$/ {print r $4}' "$LIST" | sort) <(sort "$PATHS") > /dev/null || stop "event-paths.txt and the list differ"
# every one of these files is there with its listed size, before the first one is opened
differ=$(comm -3 <(awk -F'\t' -v r="$ROOT/" '$4 ~ /_Playlist\.root$/ {print $2 " " r $4}' "$LIST" | grep -F -f "$PATHS" | sort) <(xargs -d '\n' stat -c '%s %n' < "$PATHS" 2>/dev/null | sort) | sed 's/^[[:space:]]*[0-9]* //' | sort -u | wc -l)
[ "$differ" = 0 ] || stop "$differ event files are missing or have another size than in the list"
[ -f "$REF" ] && [ ! -L "$REF" ] && [ "$(sha256sum < "$REF" | cut -c1-64)" = "$REF_SHA" ] || stop "the first job's result is missing or has another sum"
[ -x "$PY" ] || stop "no python"
[ -d "$W" ] && [ ! -L "$W" ] && [ -z "$(ls -A "$W")" ] || stop "W is missing or not empty"

umask 022
mkdir "$W/logs" || stop "mkdir logs"
echo "[compare] job=${SLURM_JOB_ID:-local} host=$(hostname) M=$M start=$(date -u +%FT%TZ)"
"$PY" -I -B -c 'import sys, numpy, uproot, awkward; print(sys.version.split()[0], "numpy", numpy.__version__, "uproot", uproot.__version__, "awkward", awkward.__version__)' > "$W/logs/python.txt" 2>&1 || stop "python can't import numpy, uproot and awkward"
printf '{"root": "%s", "list": "%s", "list_sha256": "%s", "data_files": %s, "workers": %s, "max_node_hours": %s, "rules_sha256": "%s", "reference": "%s", "reference_sha256": "%s"}\n' "$ROOT" "$LIST" "$LIST_SHA" "$NDATA" "$WORKERS" "$MAX_HOURS" "$RULES_SHA" "$REF" "$REF_SHA" > "$W/config.json"
/usr/bin/time -v -o "$W/logs/time.txt" timeout -k 10 "$WALL" "$PY" -I -B "$P/compare_constants.py" "$W/config.json" "$W/out" > "$W/logs/run.log" 2>&1; rc=$?
echo "$rc" > "$W/logs/rc"
(cd "$W" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum) > "$W/SHA256SUMS"
echo "[compare] rc=$rc end=$(date -u +%FT%TZ)"
case "$rc" in 0|3) exit "$rc" ;; *) exit 4 ;; esac
