"""Mutants of the ll5d_b package's shell side and reference fetcher, run on a COPY: argv[1] = the copy's
ll5d-launch-20261209 dir inside a detached checkout of the commit (the login test regenerates the class table from
that checkout's git history; never the live tree). Baseline: test_ll5d_scripts.py passes on the copy. Each mutant is
an exact one-occurrence substitution in one file, and it counts as killed only if the test CLASS meant for it fails
(not the pins check, which every changed byte of a pinned script trips)."""
import subprocess
import sys
from pathlib import Path

D = Path(sys.argv[1])
MUTANTS = {
 'J-switch-not-refused': ('sbatch_ll5d.sh', '[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set in the job\'s environment', 'true || stop "ENS_DRY_RUN is set in the job\'s environment', 'JobScript'),
 'J-switch-after-setup-not-refused': ('sbatch_ll5d.sh', '[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set after', 'true || stop "ENS_DRY_RUN is set after', 'JobScript'),
 'J-debug-in-any-pw': ('sbatch_ll5d.sh', '|| stop "the debug pass runs only in an ensemble-debug-*', '|| true "', 'JobScript'),
 'J-production-in-debug-pw': ('sbatch_ll5d.sh', '; } && stop "$PW is a debug PW', '; } && true "', 'JobScript'),
 'J-debug-gets-plan': ('sbatch_ll5d.sh', '[ "$PASS" = debug ] || A+=(--plan', 'A+=(--plan', 'JobScript'),
 'J-exclude-whole-array': ('sbatch_ll5d.sh', 'scontrol update JobId="${REPEAT}_${SLURM_ARRAY_TASK_ID}"', 'scontrol update JobId="${REPEAT}"', 'JobScript'),
 'J-bound-unchecked': ('sbatch_ll5d.sh', '|| stop "bound blobs differ"', '|| true', 'JobScript'),
 'J-debug-argc-loose': ('sbatch_ll5d.sh', 'debug) [ "$#" -eq 5 ] ||', 'debug) [ "$#" -ge 5 ] ||', 'JobScript'),
 'L-switch-not-refused': ('ll5d_login.sh', '[ -z "${ENS_DRY_RUN+x}" ] || { echo "STOP ENS_DRY_RUN', 'true || { echo "STOP ENS_DRY_RUN', 'Login'),
 'L-debug-tl-unbounded': ('ll5d_login.sh', 'a[1]*3600 + a[2]*60 + a[3] <= 1800', 'a[1]*3600 + a[2]*60 + a[3] <= 99999', 'Login'),
 'L-debug-under-regular': ('ll5d_login.sh', '-q debug -t "$TL"', '-q regular -t "$TL"', 'Login'),
 'L-table-sums-unchecked': ('ll5d_login.sh', '|| stop "the regenerated tables are not tables/SHA256SUMS"', '|| true', 'Login'),
 'L-receipt-any-pw': ('ll5d_login.sh', '[[ $RECEIPT =~ ^$P/ensemble-debug-ll5d-$SET-', '[[ $RECEIPT =~ ^$P/ensemble-(debug-)?ll5d-[a-z]+-', 'Login'),
 'L-no-start-estimate': ('ll5d_login.sh', 'sqs=$(squeue -j "$dbg" --start', 'sqs=$(echo "$dbg"', 'Login'),
 'L-preflight-ignored': ('ll5d_login.sh', '|| { echo "$pf"; stop "the preflight"; }', '|| true', 'Login'),
 'L-repeat-afterany': ('ll5d_login.sh', '--dependency="aftercorr:$main"', '--dependency="afterany:$main"', 'Login'),
 'L-main-not-cancelled': ('ll5d_login.sh', 'JOBS+=("$main")', ':', 'Login'),
 'L-no-debug-marker': ('ll5d_login.sh', '> "$PW/ENS-DEBUG-PW.json"', '> "$PW/ENS-DEBUG-PW.txt"', 'Login'),
 'L-receipt-not-to-preflight': ('ll5d_login.sh', '--plan "$PLAN" --debug-receipt "$RECEIPT") ||', '--plan "$PLAN") ||', 'Login'),
 'L-plan-values-unchecked': ('ll5d_login.sh', 'assert all(isinstance(d[k], int)', 'assert True or all(isinstance(d[k], int)', 'Login'),
 'L-cov2d-unchecked': ('ll5d_login.sh', '[ -z "$cv" ] || stop "a cov2d job is unended', 'true || stop "a cov2d job is unended', 'Login'),
 'C-receipt-any-set': ('connect_ll5d.sh', '^$PS/ensemble-debug-ll5d-$SET-', '^$PS/ensemble-debug-ll5d-[a-z]+-', 'Launcher'),
 'C-fetch-any-name': ('connect_ll5d.sh', '[[ "$PWN" =~ ^ensemble-(debug-)?ll5d-(rerun|new|validation)-[0-9]{8}T[0-9]{6}Z$ ]]', '[[ "$PWN" =~ ^.+$ ]]', 'Launcher'),
 'C-blinding-no-rows': ('connect_ll5d.sh', 'on && index($2, "/ensemble-20261207/ll5d-launch-20261209/")', 'on && index($2, "/nothing/")', 'Launcher'),
 'F-deploy-listed': ('ll5d_fetch.sh', '-path "$PW/deploy" -prune -o ', '', 'Fetch'),
 'F-any-name': ('ll5d_fetch.sh', '[[ $2 =~ ^ensemble-(debug-)?ll5d-(rerun|new|validation)-[0-9]{8}T[0-9]{6}Z$ ]]', '[[ $2 =~ ^.+$ ]]', 'Fetch'),
 'R-digest-unchecked': ('ll5d_refs.py', 'if h.hexdigest() != ref["sha256"] or', 'if False and', 'Refs'),
 'R-size-unchecked': ('ll5d_refs.py', 'info.size != ref["bytes"]', 'False', 'Refs'),
 'R-ref-dir-unchecked': ('ll5d_refs.py', 'if not name.startswith(table["ref_dir"].rstrip("/") + "/"):', 'if False:', 'Refs'),
 'R-no-code-refs': ('ll5d_refs.py', 'else {m["code_reference"] for m in members}', 'else set()', 'Refs'),
 'R-dup-bytes-unchecked': ('ll5d_refs.py', 'if prev and (prev["sha256"], prev["bytes"], prev["hpss_tar"]) != (ref["sha256"], ref["bytes"], ref["hpss_tar"]):', 'if False:', 'Refs'),
 'L-no-term-trap': ('ll5d_login.sh', 'trap \'stop "signal TERM"\' TERM', 'true', 'Login'),
 'L-cancel-ids-only': ('ll5d_login.sh', '    timeout 20 scancel -u josephrb -n "$n" || rc=1', '    :', 'Login'),
 'L-cancel-failure-hidden': ('ll5d_login.sh', 'if [ "$rc" -eq 0 ]; then msg="cancelled', 'if true; then msg="cancelled', 'Login'),
 'L-residual-unchecked': ('ll5d_login.sh', '    [ -z "$left" ] || rc=1', '    :', 'Login'),
 'L-no-cancel-log': ('ll5d_login.sh', 'CLOG=$PW/logs/cancel.txt', 'CLOG=', 'Login'),
 'L-name-guard-off': ('ll5d_login.sh', 'for n in "${NAMES[@]}"; do [[ $n =~ $NAME_RE ]] || stop', 'for n in "${NAMES[@]}"; do true || stop', 'Login'),
 'L-name-re-loose': ('ll5d_login.sh', "NAME_RE='^ensll5d(dbg_(rerun|new|validation)|_(rerun|new|validation)_(first|main|repeat))$'", "NAME_RE='^ens'", 'Login'),
 'L-sbatch-env-ok': ('ll5d_login.sh', '[ -z "$bad" ] || { echo "STOP Slurm input variables', 'true || { echo "STOP Slurm input variables', 'Login'),
 'L-queue-count-unchecked': ('ll5d_login.sh', ' || stop "could not count the queued jobs"', '', 'Login'),
 'L-sacct-parse-unchecked': ('ll5d_login.sh', '  || stop "could not read sacct\'s rows"', '  || true', 'Login'),
 'L-records-any': ('ll5d_login.sh', '[ "$n" = 1 ] || stop "job $1 has $n records', 'true || stop "job $1 has $n records', 'Login'),
 'L-range-any': ('ll5d_login.sh', '[ "$t" = "$5" ] || stop "array $1', 'true || stop "array $1', 'Login'),
 'L-throttle-any': ('ll5d_login.sh', '  for x in "${th[@]}"; do [ "$x" = "$6" ] || stop', '  for x in "${th[@]}"; do true || stop', 'Login'),
 'L-qos-any': ('ll5d_login.sh', '[[ $kv == *" QOS=$2 "* || $kv == *" QOS=gpu_$2 "* ]] || stop', 'true || stop', 'Login'),
 'L-name-readback-any': ('ll5d_login.sh', '[[ $kv == *" JobName=$4 "* && $kv == *" Account=m3246_g "* ]] || stop', 'true || stop', 'Login'),
 'L-array-debug-ok': ('ll5d_login.sh', '[[ $kv != *" ArrayJobId="* && $kv != *" ArrayTaskId="* ]] || stop', 'true || stop', 'Login'),
 # KNOWN_ISSUES 162 (the director, 2026-12-19): a sparse array's records must PARTITION the requested ids
 'L-parts-off': ('ll5d_login.sh', 'if [ "$n" != 1 ] && [ "$#" -eq 6 ] && [[ $5 == *,* ]]; then jobparts "$sj" "$@"; return 0; fi', ':', 'Login'),
 'L-parts-contiguous-ok': ('ll5d_login.sh', '[ "$#" -eq 6 ] && [[ $5 == *,* ]]; then jobparts', '[ "$#" -eq 6 ]; then jobparts', 'Login'),
 'L-parts-overlap-ok': ('ll5d_login.sh', '[ -z "${dup// /}" ] || stop', 'true || stop', 'Login'),
 'L-parts-union-any': ('ll5d_login.sh', '[ "$got" = "$want" ] || stop', 'true || stop', 'Login'),
 'L-parts-pending-any': ('ll5d_login.sh', '[[ $rv == *" JobState=PENDING "* ]] || stop', 'true || stop', 'Login'),
 'L-parts-arrayjob-any': ('ll5d_login.sh', '[[ $rv == *" ArrayJobId=$1 "* ]] || stop', 'true || stop', 'Login'),
 'L-parts-throttle-any': ('ll5d_login.sh', 'for y in "${tp[@]}"; do [ "$y" = "$6" ] || stop', 'for y in "${tp[@]}"; do true || stop', 'Login'),
 'L-parts-no-throttle-ok': ('ll5d_login.sh', '[ "${#tp[@]}" -gt 0 ] || stop', 'true || stop', 'Login'),
 'L-parts-name-any': ('ll5d_login.sh', '[[ $rv == *" JobName=$4 "* && $rv == *" Account=m3246_g "* ]] || stop', 'true || stop', 'Login'),
 'L-parts-tl-any': ('ll5d_login.sh', '[[ $rv == *" TimeLimit=$3 "* ]] || stop', 'true || stop', 'Login'),
 'L-parts-qos-any': ('ll5d_login.sh', '[[ $rv == *" QOS=$2 "* || $rv == *" QOS=gpu_$2 "* ]] || stop', 'true || stop', 'Login'),
 'L-parts-reversed-range-ok': ('ll5d_login.sh', ' && [ "$((10#${BASH_REMATCH[1]}))" -le "$((10#${BASH_REMATCH[2]}))" ]; then', '; then', 'Login'),
 'L-job-copy-unchecked': ('ll5d_login.sh', '|| stop "the job script copy is not the bound one"', '|| true', 'Login'),
 'J-python-any': ('sbatch_ll5d.sh', '[ -n "$p3" ] && [ "$p3" = "$want" ] || stop', 'true || stop', 'JobScript'),
 'J-version-any': ('sbatch_ll5d.sh', '[ "$pv" = 3.11 ] || stop', 'true || stop', 'JobScript'),
 'J-python-rc-ignored': ('sbatch_ll5d.sh', '|| stop "environment did not activate (python3 did not run)"', '|| true', 'JobScript'),
 'C-keygen-rc-ignored': ('connect_ll5d.sh', 'out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null) || { echo -1; return; }', 'out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null)', 'Launcher'),
 'F-symlink-read': ('ll5d_fetch.sh', 'do cur=$cur/$part; [ ! -L "$cur" ] || return 1; done', 'do cur=$cur/$part; done', 'Fetch'),
 'F-hardlink-read': ('ll5d_fetch.sh', '[ -f "$cur" ] && [ "$(stat -c %h "$cur")" = 1 ]', '[ -f "$cur" ]', 'Fetch'),
 'F-name-unchecked': ('ll5d_fetch.sh', '        if not re.fullmatch(r"[A-Za-z0-9_.+-]+", name) or name in (".", ".."):', '        if False:', 'Fetch'),
 'F-tails-unplain': ('ll5d_fetch.sh', '    if plain "$f"; then\n      if [ "$head" = 1 ]', '    if true; then\n      if [ "$head" = 1 ]', 'Fetch'),   # retargeted 12-16: #2223 split this line
 'R-table-not-committed': ('ll5d_refs.py', '    if digest != committed_table_sha():', '    if False:', 'Refs'),
 'R-symlink-dir-ok': ('ll5d_refs.py', '        if cur.is_symlink() or not cur.is_dir():', '        if not cur.is_dir():', 'Refs'),
 'R-refused-overwrite': ('ll5d_refs.py', '            os.link(target, target.with_name(target.name + ".REFUSED"))', '            os.replace(target, target.with_name(target.name + ".REFUSED"))', 'Refs'),
 'P-launcher-line-changed': ('connect_ll5d.sh', '[ -x "$SSH" ] || { echo "REFUSED: no $SSH"; exit 3; }', '[ -e "$SSH" ] || { echo "REFUSED: no $SSH"; exit 3; }', 'Pins'),
 'L2-after-submitted-silent': ('ll5d_login.sh', '  if [ -n "$DONE" ]; then   # the console may be gone', '  if false; then   # the console may be gone', 'Login'),
 'L2-pipe-no-redirect': ('ll5d_login.sh', 'trap \'trap "" PIPE; exec >> "${CLOG:-/dev/null}" 2>&1; echo "SIGPIPE: the console is gone; the rest is here"', 'trap \'trap "" PIPE', 'Login'),
 'L2-pipe-no-flush': ('ll5d_login.sh', '; echo "SIGPIPE: the console is gone; the rest is here"\n      stop', '\n      stop', 'Login'),
 'L2-cancel-awk-rc-ignored': ('ll5d_login.sh', ' <<< "$q") || { rc=1; left="(awk failed)"; }', ' <<< "$q")', 'Login'),
 'L2-cancel-queue-unreported': ('ll5d_login.sh', 'names=[${NAMES[*]}] queue after=[$q]"\n', 'names=[${NAMES[*]}]"\n', 'Login'),
 'L2-throttle-field-required': ('ll5d_login.sh', '  [[ $kv =~ \\ ArrayTaskThrottle=([^ ]+)\\  ]] && th+=("${BASH_REMATCH[1]}")', '  [[ $kv =~ \\ ArrayTaskThrottle=([^ ]+)\\  ]] || stop "no field"; th+=("${BASH_REMATCH[1]}")', 'Login'),
 'L2-throttle-pct-ignored': ('ll5d_login.sh', 'if [[ $t == *%* ]]; then th+=("${t##*%}"); t=${t%\\%*}; fi', 'if [[ $t == *%* ]]; then t=${t%\\%*}; fi', 'Login'),
 'L2-throttle-none-ok': ('ll5d_login.sh', '  [ "${#th[@]}" -gt 0 ] || stop "array $1 shows no throttle"', '  :', 'Login'),
 'J2-setup-end-unchecked': ('sbatch_ll5d.sh', '  || stop "environment did not activate (the setup script did not run to its end:', '  || : "', 'JobScript'),
 'J2-setup-unset-dropped': ('sbatch_ll5d.sh', 'unset MINERVA_PREFIX CONDA_PREFIX\n', '', 'JobScript'),
 'J2-setup-log-unchecked': ('sbatch_ll5d.sh', ': > "$SLOG" || stop "environment did not activate (cannot write the setup log $SLOG)"', ':', 'JobScript'),
 'J2-setup-rc-ignored': ('sbatch_ll5d.sh', '2>&1 || stop "environment did not activate (the setup script returned $?)"', '2>&1', 'JobScript'),
 'L2-quota-rc-ignored': ('ll5d_login.sh', ' <<< "$q") \\\n  || stop "could not read the pscratch quota"', ' <<< "$q")', 'Login'),
 'L2-iris-rc-ignored': ('ll5d_login.sh', '<<< "$ir") || stop "could not read iris\'s rows"', '<<< "$ir")', 'Login'),
 'L2-balance-rc-ignored': ('ll5d_login.sh', '<<< "$row") || stop "could not read the m3246_g balance"', '<<< "$row")', 'Login'),
 'I1-inode-gate-gone': ('ll5d_login.sh', '[ $(( 10 * (FILES + NEED_INODES) )) -le $(( 9 * FQUOTA )) ]', 'true', 'Login'),
 'I2-inode-line-at-100': ('ll5d_login.sh', '-le $(( 9 * FQUOTA ))', '-le $(( 10 * FQUOTA ))', 'Login'),
 'I3-inode-need-dropped': ('ll5d_login.sh', '10 * (FILES + NEED_INODES)', '10 * (FILES)', 'Login'),
 'I4-no-quota-accepted': ('ll5d_login.sh', 'if ($7 > 0 && f', 'if ($7 >= 0 && f', 'Login'),
 'I5-inode-rc-ignored': ('ll5d_login.sh', ' <<< "$q") \\\n  || stop "could not read the pscratch inode quota"', ' <<< "$q")', 'Login'),
 'I6-plan-need-unchecked': ('ll5d_login.sh', '"scratch_need_kib", "scratch_need_inodes"))', '"scratch_need_kib"))', 'Login'),
 'C2-kill-grace-short': ('connect_ll5d.sh', 'timeout -k 150 3000 nice -n 19 bash -s $M submit', 'timeout -k 10 3000 nice -n 19 bash -s $M submit', 'Launcher'),
 'P-setup-unbound': ('fill_ll5d_pins.py', '"nd-unfolding/evw5d/evw5d.py", "setup_salloc_env.sh"]', '"nd-unfolding/evw5d/evw5d.py"]', 'Pins'),
 'L1-clone-full': ('ll5d_login.sh', 'git clone --quiet --filter=blob:none --no-checkout "$URL" "$W"', 'git clone --quiet "$URL" "$W"', 'Login'),
 'L2-sparse-set-unchecked': ('ll5d_login.sh', '  | cmp -s - "$SPARSE" || stop "the sparse set used', '  | cat > /dev/null || stop "the sparse set used', 'Login'),
 'L3-producer-full-checkout': ('ll5d_login.sh', 'worktree add --quiet --no-checkout --detach', 'worktree add --quiet --detach', 'Login'),
 'L4-producer-not-sparse': ('ll5d_login.sh', 'git -C "$PROD" sparse-checkout set --no-cone --stdin < "$SPARSE" || stop "sparse-checkout (producer)"\n', '', 'Login'),
 'L6-validation-name-refused': ('ll5d_login.sh', "NAME_RE='^ensll5d(dbg_(rerun|new|validation)|_(rerun|new|validation)_(first|main|repeat))$'", "NAME_RE='^ensll5d(dbg_(rerun|new)|_(rerun|new)_(first|main|repeat))$'", 'Login'),
 'J-validation-refused': ('sbatch_ll5d.sh', 'case "$SET" in rerun|new|validation) ;;', 'case "$SET" in rerun|new) ;;', 'JobScript'),
 'J-any-set': ('sbatch_ll5d.sh', 'case "$SET" in rerun|new|validation) ;;', 'case "$SET" in *) ;;', 'JobScript'),
 'C-validation-debug-refused': ('connect_ll5d.sh', '^(rerun|new|validation)$ ]] || { echo "REFUSED: set must be rerun, new or validation"; exit 2; }\n          RCMD="exec timeout -k 150 3000 nice -n 19 bash -s $M debug $SET"', '^(rerun|new)$ ]] || { echo "REFUSED: set must be rerun, new or validation"; exit 2; }\n          RCMD="exec timeout -k 150 3000 nice -n 19 bash -s $M debug $SET"', 'Launcher'),
 'C-validation-submit-refused': ('connect_ll5d.sh', '^(rerun|new|validation)$ ]] || { echo "REFUSED: set must be rerun, new or validation"; exit 2; }\n          [[ "$REC"', '^(rerun|new)$ ]] || { echo "REFUSED: set must be rerun, new or validation"; exit 2; }\n          [[ "$REC"', 'Launcher'),
 'F-validation-name-refused': ('ll5d_fetch.sh', '^ensemble-(debug-)?ll5d-(rerun|new|validation)-', '^ensemble-(debug-)?ll5d-(rerun|new)-', 'Fetch'),
 'R-validation-refused': ('ll5d_refs.py', 'if which not in ("rerun", "new", "validation"):', 'if which not in ("rerun", "new"):', 'Refs'),
 'R-validation-untaped-ok': ('ll5d_refs.py', 'if which in ("rerun", "validation"):', 'if which == "rerun":', 'Refs'),
 'L7-wrapper-list-not-in-set': ('ll5d_login.sh', ' && \\\n  git -C "$W" show "$M:$HERE/sparse-wrapper.txt" | grep -v \'^#\' | sed \'s#^#/#\'; } > "$SPARSE"', '; } > "$SPARSE"', 'Login'),
 'J-new-refused': ('sbatch_ll5d.sh', 'case "$SET" in rerun|new|validation) ;;', 'case "$SET" in rerun|validation) ;;', 'JobScript'),
 'C-new-refused-debug': ('connect_ll5d.sh', '^(rerun|new|validation)$ ]] || { echo "REFUSED: set must be rerun, new or validation"; exit 2; }\n          RCMD="exec timeout -k 150 3000 nice -n 19 bash -s $M debug $SET"', '^(rerun|validation)$ ]] || { echo "REFUSED: set must be rerun, new or validation"; exit 2; }\n          RCMD="exec timeout -k 150 3000 nice -n 19 bash -s $M debug $SET"', 'Launcher'),
 'C-new-refused-submit': ('connect_ll5d.sh', '^(rerun|new|validation)$ ]] || { echo "REFUSED: set must be rerun, new or validation"; exit 2; }\n          [[ "$REC"', '^(rerun|validation)$ ]] || { echo "REFUSED: set must be rerun, new or validation"; exit 2; }\n          [[ "$REC"', 'Launcher'),
 'L-new-refused': ('ll5d_login.sh', 'case "$SET" in rerun|new|validation) ;;', 'case "$SET" in rerun|validation) ;;', 'Login'),
 'L-validation-refused': ('ll5d_login.sh', 'case "$SET" in rerun|new|validation) ;;', 'case "$SET" in rerun|new) ;;', 'Login'),
 'R-new-refused': ('ll5d_refs.py', 'if which not in ("rerun", "new", "validation"):', 'if which not in ("rerun", "validation"):', 'Refs'),
 'R-new-reads-tapes': ('ll5d_refs.py', 'paths = set() if which == "new" else', 'paths = set() if False else', 'Refs'),
 'L-squeue-gate-no-all': ('ll5d_login.sh', 'sq=$(squeue --all --me -h', 'sq=$(squeue --me -h', 'Login'),
 'L-cancel-readback-no-all': ('ll5d_login.sh', 'q=$(timeout 20 squeue --all -u josephrb', 'q=$(timeout 20 squeue -u josephrb', 'Login'),
 # KI 127: the tee dies with the group TERM again (Linux: STOP SIGPIPE; macOS: no STOP line reaches login.log)
 'L-tee-dies-on-TERM': ('ll5d_login.sh', "exec > >(trap '' TERM; exec tee -a", 'exec > >(exec tee -a', 'Login'),
 'F-no-err-head': ('ll5d_fetch.sh', 'if [ "$head" = 1 ] && [[ $f == *.err ]]; then', 'if false; then', 'Fetch'),
 'F-err-head-on-pass': ('ll5d_fetch.sh', '{name}\\t{int(bad)}', '{name}\\t1', 'Fetch'),
 # the director's ruling (A), 2026-12-16: submit tasks=K,... (the subset rerun of a set's failed tasks)
 'L-tasks-format-any': ('ll5d_login.sh', '[[ $TASKS =~ ^tasks=(0|[1-9][0-9]{0,3})(,(0|[1-9][0-9]{0,3})){0,7}$ ]] \\', '[[ $TASKS =~ ^tasks=.*$ ]] \\', 'Login'),
 'L-tasks-order-unchecked': ('ll5d_login.sh', '[ "$k" -gt "$prev" ] || { echo "STOP tasks=$TASKS is not strictly increasing"', 'true || { echo "STOP tasks=$TASKS is not strictly increasing"', 'Login'),
 'L-tasks-repeat-ok': ('ll5d_login.sh', '[ "$k" -gt "$prev" ]', '[ "$k" -ge "$prev" ]', 'Login'),
 'L-tasks-range-unchecked': ('ll5d_login.sh', '[ "$k" -lt "$NT" ] || stop "tasks=', 'true || stop "tasks=', 'Login'),
 'L-tasks-range-off-by-one': ('ll5d_login.sh', '[ "$k" -lt "$NT" ]', '[ "$k" -le "$NT" ]', 'Login'),
 'L-tasks-usage-loose': ('ll5d_login.sh', '{ [ "$#" -eq 5 ] && [[ $TASKS == tasks=* ]]; }', '[ "$#" -ge 5 ]', 'Login'),
 'L-tasks-not-in-array': ('ll5d_login.sh', 'if [ -n "$TASKS" ]; then IDX=$TASKS; else', 'if false; then IDX=$TASKS; else', 'Login'),
 'L-tasks-readback-whole-range': ('ll5d_login.sh', 'if [ -n "$TASKS" ]; then   # scontrol prints', 'if false; then   # scontrol prints', 'Login'),
 'L-tasks-readback-no-runs': ('ll5d_login.sh', 'while (j < n && a[j+1] == a[j] + 1) j++', 'while (0) j++', 'Login'),
 'L-tasks-reserve-scaled': ('ll5d_login.sh', '    echo "subset: tasks=$TASKS of the plan', '    THIS=0.1; echo "subset: tasks=$TASKS of the plan', 'Login'),
 'C-tasks-format-any': ('connect_ll5d.sh', '[ -z "$TASKS" ] || [[ "$TASKS" =~ ^tasks=(0|[1-9][0-9]{0,3})(,(0|[1-9][0-9]{0,3})){0,7}$ ]]', '[ -z "$TASKS" ] || true', 'Launcher'),
 'C-tasks-not-sent': ('connect_ll5d.sh', '$REC${TASKS:+ $TASKS}"', '$REC"', 'Launcher'),
 'C-tasks-flag-any': ('connect_ll5d.sh', 'elif [ "$#" -eq 8 ] && [[ "$7" == tasks=* ]] && [ "$8" = --check-only ]; then', 'elif [ "$#" -eq 8 ]; then', 'Launcher'),
}


def run(cls=None):
    return subprocess.run([sys.executable, "-B", "test_ll5d_scripts.py", *([cls] if cls else [])], cwd=D,
                          capture_output=True, text=True, timeout=1800)


ONLY = set(sys.argv[2:])                                  # optional: run only these mutants (the baseline always runs)
if ONLY - set(MUTANTS):
    sys.exit(f"unknown mutants: {sorted(ONLY - set(MUTANTS))}")
base = run()
if base.returncode:
    sys.exit("BASELINE FAILS on the copy: no mutant is meaningful\n" + base.stdout[-2000:] + base.stderr[-2000:])
out = ["BASELINE PASS"]
for name, (fname, old, new, cls) in MUTANTS.items():
    if ONLY and name not in ONLY:
        continue
    f = D / fname
    orig = f.read_text()
    n = orig.count(old)
    if n != 1:
        out.append(f"INVALID {name}: pattern occurs {n} times in {fname}")
        continue
    try:
        f.write_text(orig.replace(old, new))
        r = run(cls)
    finally:
        f.write_text(orig)
    fails = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith(("FAIL:", "ERROR:"))]
    out.append(f"{'KILLED' if r.returncode else 'SURVIVED'} {name} [{fname}, {cls}]: " + (fails[0] if fails else "tests passed"))
print("\n".join(out))
print(f"killed {sum(l.startswith('KILLED') for l in out)} of {len(ONLY or MUTANTS)}")
