"""The step (iv) T0 job, sbatch_fs4_t0.sh: the bound FD-STAB job, sbatch_fd_stab.sh, with only the lines listed here
changed (STEP4-T0-INTERFACE-SPEC.md §9 Q6; AMENDMENT-1 §A(2), §A(3)). tests/test_fs4_t0.py rebuilds the job from its
parent and this table and requires the result to equal the file byte for byte.

The changes, each a row below:
* the QOS, nodes and time: the header is the smoke's (debug, 1 node, 0:30); the full run's are the GO's (8 nodes, or
  the 1-node fallback), and the job checks Slurm's node count against the mode;
* the mode names (dry -> smoke), the queue file names, and the node count per mode, checked against Slurm's;
* the full run's prerequisite: the smoke's DONE, no STOP and its readout rc 0 (AMENDMENT-1 §A(3)); the dry run's
  timing copy is dropped, since the shards hold no smoke row;
* the environment check also records the interpreter and imports the bound analyzer's modules, and every node's step
  must see the batch step's CPU count;
* the truth control reads its own one-line queue (the bound probe's closure_nuwro line at the staged paths);
* the lanes: the bound xargs pipeline, byte for byte, run by one ``srun`` step per node on that node's shard, log and
  per-node cap (CAP_LEFT / nodes); the lanes unset SLURM_CPUS_PER_TASK, so a row without ``--threads`` (C3) gets
  s5n_pseudo's default 32, as in the bound one-node job and in s5e's own 32-CPU steps;
* the end checks read every node's log; then fs4-readout's manifest and readout run, READOUT holds their rc, and a
  readout rc other than 0 fails the job (so sacct reads FAILED);
* the job's own limits (LR's read of #1975): CAP_LEFT must be a positive decimal; Slurm's readback (scontrol) must
  show the mode's QOS (``debug`` / ``debug_*`` for the smoke, the GO's for the full run) and TimeLimit (0:30 for the
  smoke, the GO's for the full run); the per-node cap must fit TimeLimit less the elapsed time and a declared readout
  reserve (300 s smoke, 600 s full), checked at start and again at T0, after the truth control;
* the queue files the job reads must be the committed ``fs4_t0_queue.sha256`` (made at the GO's root);
* fail closed where the parent does not: a failed ``git status`` counts as a dirty deploy, and a failed products
  SHA256SUMS fails the run;
* the truth control runs through ``fs4_t0_entry.py --audit-only``: the rows' audit hook, with a record of its opens;
* the T0 fix (2026-12-10, after 62963719): the smoke runs on 2 debug nodes, one round of smoke-2-<k>.tsv each; every
  node step is placed by host name from the job's own host list (``--relative`` put two shards on one node), the CPU
  check also checks the host, and each lane step first checks its host, records it with its start in node-k/STEP,
  and waits for every node's STEP (a barrier) before its gate opens; a node whose lanes fail or stop writes a STOP
  into every node's log, so no node starts anything further.

An entry is {parent line number (1-based): change}. A change is ("tokens", [(old, new), ...]): every old token occurs
in that line and is replaced; or ("lines", [line, ...]): the parent line is replaced by these lines (an insertion
repeats the parent line; [] deletes it).
"""
PARENT = "sbatch_fd_stab.sh"
DERIVED = "sbatch_fs4_t0.sh"
SRUN = ('srun --nodes=1 --ntasks=1 --cpus-per-task="$NCPU" --cpu-bind=none --exclusive --gres=none '
        '--nodelist="${HOSTS[$k]}"')

SBATCH_T0 = {
    4: ("tokens", [("--qos=regular", "--qos=debug")]),
    5: ("lines", ["#SBATCH --nodes=2", "#SBATCH --time=00:30:00"]),
    9: ("lines", [
        "# Fix study step (iv), the T0 cells (STEP4-T0-INTERFACE-SPEC.md §3 W3, §9 Q6; AMENDMENT-1 §A): FD-STAB's job,",
        "# sbatch_fd_stab.sh, with only the lines in tests/fs4_t0_derived.py changed. One unfold per queue row.",
        "#   smoke: the header's debug, 2 nodes, 0:30. The truth control (ADDENDUM-A1 §2) on truth-control.tsv, then the",
        "#          16 rows of smoke.tsv, one round of smoke-2-<k>.tsv on each node's 8 lanes, in one srun step per node,",
        "#          at a per-node cap of CAP_LEFT/2. A sixth argument names the pinned F0b closure product the control reads.",
        "#   full:  n = 8 nodes (the GO's --qos=regular --nodes=8 --time=0:45) or the one-node fallback n = 1. Each node",
        "#          runs its own shard-<n>-<k>.tsv (the rows outside the smoke) on 8 lanes, in one srun step, under the",
        "#          bound gate at a per-node cap of CAP_LEFT/n. Refuses without the smoke's DONE and its readout's rc 0.",
        "#          Its sixth and seventh arguments are the GO's QOS and TimeLimit, read back from Slurm before anything runs.",
        "# Both modes refuse unless Slurm's readback shows the mode's QOS and TimeLimit, the per-node cap fits that limit less",
        "# the time already spent and a readout reserve (at start and at T0), and the queue files are fs4_t0_queue.sha256's.",
        "# A readout rc other than 0 fails the job. Each node step is placed by host name and checks its host; no gate opens",
        "# until every node's step has started (a barrier, at most BARRIER_S s); a node whose lanes fail or stop STOPs all.",
    ]),
    10: ("lines", []),
    11: ("lines", []),
    12: ("lines", []),
    13: ("lines", []),
    14: ("tokens", [("the node-hours charged so far", "the node's node-hours charged so far")]),
    15: ("tokens", [("remainder of the whole run must stay within CAP_LEFT",
                     "remainder of its shard must stay within CAP_LEFT/nodes")]),
    17: ("tokens", [("Only a run whose every task ended", "Only a run whose every task (on every node) ended"),
                    ("the full run refuses without the", "the full run refuses without the smoke's")]),
    18: ("tokens", [("# dry run's (a failed task", "# (a failed task")]),
    22: ("tokens", [("dry|full", "smoke|full")]),
    23: ("lines", [
        'F0B="$6"   # smoke: the pinned F0b closure product; full: $6 and $7 are the GO\'s QOS and TimeLimit',
        '[[ $CAP_LEFT =~ ^[0-9]+(\\.[0-9]+)?$ ]] && awk -v c="$CAP_LEFT" \'BEGIN { exit !(c > 0) }\' || { echo "[stab] '
        'refusing: CAP_LEFT $CAP_LEFT is not a positive decimal" >&2; exit 2; }',
    ]),
    25: ("lines", [
        'st=$(git -C "$D" status --porcelain --untracked-files=no 2>/dev/null) || st="(git status failed)"',
        'dirty=$(printf \'%s\' "$st" | grep -c .)',
    ]),
    30: ("tokens", [("dry)  Q=\"$OUT/dry.tsv\"; P=8",
                     "smoke) Q=\"$OUT/smoke.tsv\"; P=${T0_LANES-8}; NODES=2; QOS_WANT=debug; TL_WANT=00:30:00; RESERVE_S=300; QOS_GPU=gpu_debug")]),
    31: ("tokens", [("the dry run needs", "the smoke needs")]),
    32: ("lines", ['    full)  Q="$OUT/queue.tsv"; P=${T0_LANES-8}; NODES="$SLURM_JOB_NUM_NODES"; QOS_WANT="$6"; TL_WANT="$7"; RESERVE_S=600; QOS_GPU=',
                   '           [ "$NODES" = 8 ] || [ "$NODES" = 1 ] || { echo "[stab] refusing: the full run is 8 nodes '
                   'or the 1-node fallback, not ${NODES:-none}" >&2; exit 2; } ;;']),
    35: ("lines", [
        '[[ $P =~ ^[1-8]$ ]] || { echo "[stab] refusing: T0_LANES [$P] is not an integer from 1 to 8" >&2; exit 2; }',
        '[ -s "$Q" ] || { echo "[stab] refusing: no queue $Q" >&2; exit 2; }',
        '[ "$SLURM_JOB_NUM_NODES" = "$NODES" ] || { echo "[stab] refusing: $MODE runs on $NODES nodes, the job has '
        '${SLURM_JOB_NUM_NODES:-none}" >&2; exit 2; }',
        'if [ "$MODE" = full ]; then SH=shard; else SH=smoke; fi',
        'for k in $(seq 0 $((NODES - 1))); do',
        '    [ -s "$OUT/$SH-$NODES-$k.tsv" ] || { echo "[stab] refusing: no shard $OUT/$SH-$NODES-$k.tsv" >&2; exit 2; }',
        'done',
        'if [ "$MODE" = smoke ]; then',
        '    [ -s "$OUT/truth-control.tsv" ] || { echo "[stab] refusing: no $OUT/truth-control.tsv" >&2; exit 2; }',
        'fi',
        'CAP_NODE=$(awk -v c="$CAP_LEFT" -v n="$NODES" \'BEGIN { print c / n }\')',
        'SUMS="$D/nd-unfolding/fs4_t0_queue.sha256"',
        '[ -s "$SUMS" ] && ( cd "$OUT" && sha256sum -c "$SUMS" ) > /dev/null 2>&1 || { echo "[stab] refusing: the queue '
        'files in $OUT are not fs4_t0_queue.sha256\'s" >&2; exit 2; }',
        'JOBINFO=$(scontrol show job "$SLURM_JOB_ID" 2>/dev/null) || { echo "[stab] refusing: no scontrol readback of '
        'job ${SLURM_JOB_ID:-none}" >&2; exit 2; }',
        'QOS=$(printf \'%s\\n\' "$JOBINFO" | tr \' \' \'\\n\' | sed -n \'s/^QOS=//p\')',
        'TL=$(printf \'%s\\n\' "$JOBINFO" | tr \' \' \'\\n\' | sed -n \'s/^TimeLimit=//p\')',
        'case "$QOS" in "$QOS_WANT"|"$QOS_WANT"_*|${QOS_GPU:-"$QOS_WANT"}) ;; *) echo "[stab] refusing: QOS ${QOS:-none}, not '
        '$QOS_WANT" >&2; exit 2 ;; esac',
        '[ "$TL" = "$TL_WANT" ] || { echo "[stab] refusing: TimeLimit ${TL:-none}, not $TL_WANT" >&2; exit 2; }',
        'TL_S=$(awk -v t="$TL" \'BEGIN { d = 0; i = index(t, "-"); if (i) { d = substr(t, 1, i - 1); t = substr(t, i + 1) }; '
        'if (split(t, a, ":") != 3) exit 1; print d * 86400 + a[1] * 3600 + a[2] * 60 + a[3] }\') || { echo "[stab] '
        'refusing: TimeLimit $TL is not [D-]HH:MM:SS" >&2; exit 2; }',
        'fits() { awk -v c="$CAP_NODE" -v tl="$TL_S" -v e="$SECONDS" -v r="$RESERVE_S" \'BEGIN { exit !(c * 3600 <= tl - e - r) }\'; }',
        'fits || { echo "[stab] refusing: the per-node cap $CAP_NODE node-h does not fit TimeLimit $TL less ${SECONDS} s '
        'spent and the ${RESERVE_S} s readout reserve" >&2; exit 2; }',
    ]),
    39: ("lines", [
        '    [ -s "$OUT/log-smoke/DONE" ] && [ ! -e "$OUT/log-smoke/STOP" ] || { echo "[stab] refusing: no DONE receipt '
        'from the smoke" >&2; exit 2; }',
        '    n_s=$(grep -vc \'^#\' "$OUT/smoke.tsv")',
        '    grep -q "\\"tasks\\": $n_s," "$OUT/log-smoke/DONE" || { echo "[stab] refusing: the smoke\'s DONE does not '
        'count smoke.tsv\'s $n_s tasks" >&2; exit 2; }',
        '    [ "$(cat "$OUT/log-smoke/READOUT" 2>/dev/null)" = 0 ] || { echo "[stab] refusing: the smoke\'s readout did '
        'not pass (log-smoke/READOUT)" >&2; exit 2; }',
    ]),
    40: ("tokens", [('"$OUT/dry.tsv"', '"$OUT/smoke.tsv"')]),
    41: ("lines", ['        ls "$OUT"/log-smoke/node-*/"$id.end" > /dev/null 2>&1 || { echo "[stab] refusing: smoke task $id '
                   'never ended" >&2; exit 2; }']),
    45: ("lines", []),
    46: ("lines", []),
    47: ("lines", []),
    48: ("lines", [
        'source "$D/setup_salloc_env.sh" > "$L/env.log" 2>&1',
        'echo "lanes: P=$P (T0_LANES ${T0_LANES-unset})" >> "$L/env.log"',
        'grep MemTotal /proc/meminfo >> "$L/env.log" 2>&1 || echo "MemTotal: unreadable" >> "$L/env.log"',
    ]),
    49: ("tokens", [("the dry run's to establish (§11)", "the smoke's to establish (FD-STAB §11)")]),
    50: ("lines", [
        'python3 -c "import lightgbm, scipy, numpy" >> "$L/env.log" 2>&1 || { echo "[stab] refusing: the environment '
        'lacks lightgbm/scipy" >&2; exit 7; }',
        'python3 -VV >> "$L/env.log" 2>&1',
        '( cd "$D/nd-unfolding" && python3 -c "import s5c_coverage, s1_assemble" ) >> "$L/env.log" 2>&1 || { echo '
        '"[stab] refusing: the environment cannot import the bound analyzer\'s modules" >&2; exit 7; }',
        'NCPU=$(nproc)',
        '# Node k is the k-th host of the job\'s own list, and every step names its host (the T0 fix).',
        'HOSTS=($(scontrol show hostnames "$SLURM_JOB_NODELIST" 2>> "$L/env.log"))',
        '[ "${#HOSTS[@]}" = "$NODES" ] || { echo "[stab] refusing: the job\'s host list has ${#HOSTS[@]} hosts, not $NODES" >&2; '
        'exit 7; }',
        'for k in $(seq 0 $((NODES - 1))); do',
        f'    hn=$({SRUN} bash -c \'echo "$(hostname) $(nproc)"\' 2>> "$L/env.log") || '
        '{ echo "[stab] refusing: node $k\'s check step exited $? in srun" >&2; exit 7; }',
        '    echo "node $k: host=${HOSTS[$k]} step=\'$hn\' of $NCPU CPUs" >> "$L/env.log"',
        '    [ "$hn" = "${HOSTS[$k]} $NCPU" ] || { echo "[stab] refusing: node $k\'s step is \'$hn\', not \'${HOSTS[$k]} $NCPU\'" '
        '>&2; exit 7; }',
        'done',
    ]),
    51: ("tokens", [('"$MODE" = dry', '"$MODE" = smoke')]),
    53: ("tokens", [("charged to the dry run", "charged to the smoke")]),
    54: ("tokens", [("python3 nd-unfolding/estimator_stability_probe.py truth-control",
                     'python3 nd-unfolding/fs4_t0_entry.py --audit-only "$L/truth-control.fs4.json" -- '
                     "estimator_stability_probe.py truth-control"),
                    ('--queue "$Q"', '--queue "$OUT/truth-control.tsv"')]),
    62: ("lines", [
        'T0=$(python3 -c "import time; print(time.time())")  # the same clock and resolution as the gate\'s starts and ends',
        'fits || { echo "the per-node cap $CAP_NODE node-h no longer fits TimeLimit $TL at T0 (${SECONDS} s spent, '
        '${RESERVE_S} s reserve)" > "$L/STOP"; echo "[stab] STOP: $(cat "$L/STOP")" >&2; exit 1; }',
    ]),
    63: ("tokens", [("lanes=$P cap_left=$CAP_LEFT", "nodes=$NODES lanes=$P cap_left=$CAP_LEFT cap_node=$CAP_NODE")]),
    65: ("lines", [
        'BARRIER_S="${STAB_BARRIER_S:-120}"  # how long a node step waits for the others; the local test shortens it',
        "export D T0 TIME_BIN P NODES BARRIER_S",
        "# Before its lanes, a node step checks it runs on host k, records its start and host in node-k/STEP, and waits up",
        "# to BARRIER_S s for every node's STEP: a wrong host, a missing step or another node's STOP is its STOP. After its",
        "# lanes, a node whose lanes failed or stopped writes a STOP into every node's log (one already there is kept).",
        "IFS= read -r -d '' STEP_PRE <<'EOF'",
        'k="$4"; host="$5"; me=$(hostname)',
        '[ "$me" = "$host" ] || { echo "{\\"reason\\": \\"node $k\'s step runs on $me, not $host\\"}" > "$2/STOP"; exit 9; }',
        'printf \'%s %s\\n\' "$(python3 -c \'import time; print(time.time())\')" "$me" > "$2/STEP.tmp" && mv "$2/STEP.tmp" "$2/STEP"',
        'w=0',
        'while :; do',
        '    up=0',
        '    for d in "$2"/../node-*; do',
        '        [ -e "$d/STOP" ] && { echo "{\\"reason\\": \\"node $k: another node stopped before every step started\\"}" '
        '> "$2/STOP"; exit 9; }',
        '        [ -s "$d/STEP" ] && up=$((up + 1))',
        '    done',
        '    [ "$up" -ge "$NODES" ] && break',
        '    [ "$w" -ge "$BARRIER_S" ] && { echo "{\\"reason\\": \\"node $k: $up of $NODES node steps started within '
        '$BARRIER_S s: a step was not created\\"}" > "$2/STOP"; exit 9; }',
        '    sleep 1; w=$((w + 1))',
        'done',
        "EOF",
        "IFS= read -r -d '' STEP_POST <<'EOF'",
        'rc=$?',
        'if [ "$rc" -ne 0 ]; then',
        '    if [ -e "$L/STOP" ]; then why="node $k stopped"; else why="a task failed on node $k"; fi',
        '    for d in "$L"/../node-*; do',
        '        ( set -C; echo "{\\"reason\\": \\"$why (lanes rc=$rc): every node stops\\", \\"node\\": $k}" > "$d/STOP" ) '
        '2> /dev/null',
        '    done',
        'fi',
        'exit "$rc"',
        "EOF",
    ]),
    66: ("lines", [
        "# One node's lanes: the bound pipeline, byte for byte, on the node's shard (Q), log (L) and cap (CAP_LEFT).",
        "IFS= read -r -d '' LANES <<'EOF'",
        'Q="$1"; L="$2"; CAP_LEFT="$3"; export Q L CAP_LEFT; unset SLURM_CPUS_PER_TASK',
        "grep -v '^#' \"$Q\" | cut -f1 | xargs -P \"$P\" -I{} bash -c '",
    ]),
    78: ("lines", [
        """    python3 -c "import time; print(time.time())" > "$L/$id.end.tmp" && mv "$L/$id.end.tmp" "$L/$id.end"' _ {}  """,
        "EOF",
        "pids=()",
        'for k in $(seq 0 $((NODES - 1))); do',
        '    S="$OUT/$SH-$NODES-$k.tsv"',
        '    mkdir -p "$L/node-$k/tasks"',
        f'    {SRUN} bash -c "$STEP_PRE$LANES$STEP_POST" _ "$S" "$L/node-$k" "$CAP_NODE" "$k" "${{HOSTS[$k]}}" &',
        '    pids+=($!)',
        'done',
    ]),
    79: ("lines", ['rc=0; for p in "${pids[@]}"; do wait "$p"; r=$?; [ "$r" -eq 0 ] || rc=$r; done']),
    82: ("lines", ['sums_rc=0; ( cd "$OUT" && find runs -type f -name \'*.npz\' -print0 | sort -z | xargs -0 sha256sum ) '
                   '> "$L/SHA256SUMS" || sums_rc=$?']),
    83: ("lines", ['for s in "$L/STOP" "$L"/node-*/STOP; do [ -e "$s" ] && { echo "[stab] STOP: $(cat "$s")" >&2; exit 1; }; done']),
    84: ("lines", [
        '[ "$rc" -eq 0 ] || { echo "rc=$rc" > "$L/FAILED"; echo "[stab] STOP: a task failed (rc=$rc)" >&2; exit 1; }',
        '[ "$sums_rc" -eq 0 ] || { echo "SHA256SUMS rc=$sums_rc" > "$L/FAILED"; echo "[stab] STOP: the products\' '
        'SHA256SUMS failed (rc=$sums_rc)" >&2; exit 1; }',
    ]),
    88: ("lines", [
        'for id in $(grep -v \'^#\' "$Q" | cut -f1); do',
        '    for f in "$L"/node-*/"$id.end" "$OUT"/log-smoke/node-*/"$id.end"; do [ -e "$f" ] && { n_end=$((n_end + 1)); break; }; done',
        'done',
    ]),
    91: ("lines", [
        "# AMENDMENT-1 §A(3): fs4-readout's manifest and readout (W4, W5) on this mode's products; their rc is READOUT.",
        'R="$OUT/read"; mkdir -p "$R"',
        'if [ "$MODE" = smoke ]; then RMODE=smoke; QARG=(--queue "$OUT/smoke.tsv"); else RMODE=t0; QARG=(); fi',
        '( cd "$D" && python3 nd-unfolding/fs4_manifest.py build --root "$OUT" --products "$OUT/products.tsv" --mode "$MODE" \\',
        '    "${QARG[@]}" \\',
        '    --repo . --out "$R/fs4-manifest-$MODE.json" && python3 nd-unfolding/fs4_readout.py "$RMODE" \\',
        '    --manifest "$R/fs4-manifest-$MODE.json" --repo . --out "$R/fs4-readout-$MODE.json" ) > "$L/readout.log" 2>&1',
        'echo "$?" > "$L/READOUT"',
        'echo "[stab] done; readout rc=$(cat "$L/READOUT")"',
        '[ "$(cat "$L/READOUT")" = 0 ] || exit 1',
    ]),
}


def derive(parent_text: str, table: dict) -> str:
    """The derived file's text: the parent with exactly the table's lines changed. Raises ValueError if a token is
    absent from its line, a change leaves its line unchanged, or a line number is outside the parent."""
    lines = parent_text.split("\n")
    bad = [k for k in table if not 1 <= k <= len(lines)]
    if bad:
        raise ValueError(f"lines outside the parent: {bad}")
    out = []
    for i, line in enumerate(lines, 1):
        if i not in table:
            out.append(line)
            continue
        kind, arg = table[i]
        if kind == "tokens":
            new = line
            for old, rep in arg:
                if old not in new:
                    raise ValueError(f"line {i}: the token {old!r} is absent")
                new = new.replace(old, rep)
            if new == line:
                raise ValueError(f"line {i}: the change leaves the line unchanged")
            out.append(new)
        elif kind == "lines":
            if list(arg) == [line]:
                raise ValueError(f"line {i}: the change leaves the line unchanged")
            out.extend(arg)
        else:
            raise ValueError(f"line {i}: unknown change kind {kind!r}")
    return "\n".join(out)


if __name__ == "__main__":
    import sys
    from pathlib import Path
    nd = Path(__file__).resolve().parents[1]
    text = derive((nd / PARENT).read_text(), SBATCH_T0)
    if sys.argv[1:] == ["--write"]:
        (nd / DERIVED).write_text(text)
    else:
        sys.stdout.write(text)
