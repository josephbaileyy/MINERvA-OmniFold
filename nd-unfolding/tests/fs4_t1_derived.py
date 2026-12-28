"""The step (iv) T1 job, sbatch_fs4_t1.sh: T0's bound job, sbatch_fs4_t0.sh (sha256 PARENT_SHA256, as bound in #2011,
the T0 fix, and run by the T0 rerun's smoke, fix-study step B; T1 erratum E4), with only the lines listed here changed
(STEP4-T1-INTERFACE-SPEC.md §6 W-T1d; T1 erratum E2 and the compute-director's conditions on it).
tests/test_fs4_t1_runner.py rebuilds the job from the parent at that sha256 and this table, requires the result to
equal the file byte for byte, and requires every row's classes to be among ALLOWED: a hunk outside these classes fails
the test. E4 re-derivation (2026-12-14): every row of the #1975-parent table is kept with its change and classes,
renumbered to the #2011 parent; the T0 fix's lines are inherited, and the rows on lines the fix added (the smoke's
header and mode lines, its shard checks, its .end glob and the smoke-<n>-<k> shard name) carry the classes of the
rows they replace. 70 rows, against 68.
E5 re-derivation (2026-12-16): the parent moves to #2225's GPU re-bind (sha256 b5db39b9...). Every E4 row is kept with
its change and classes, re-keyed (+1 from line 47, +3 from line 80); one row is new, 47 (qos-time-nodes): T1's P,
QOS_WANT and TL_WANT line, now P=${T0_LANES-8} and QOS_GPU=gpu_debug, set before the parent's own lane-count check,
which it keeps verbatim. #2225's other lines (the QOS case, env.log's lanes and MemTotal, --gres=none on both srun
lines) are inherited byte for byte. 71 rows.
E6 (2026-12-20, DIR-RULING-T1-SHAPE-1220): the run jobs move to regular (GPU readback gpu_regular), TimeLimit 00:45:00;
prep and the readout stay debug, 0:30. Only row 47's line (qos-time-nodes) and two lines of the docs rows' header text
change; no row is added or re-keyed, no class is added, no T0-fix line is touched, the parent stays b5db39b9. 71 rows.
E7 (2026-12-22, T1 erratum 7 and the director's ruling on the pilot): a run job's TimeLimit is its eighth argument, 00:45:00
(the default) or 01:00:00 and nothing else, so the pilot's result needs no new bytes. Row 47 (qos-time-nodes) gains the
check, row 32's comment names the argument, and two header lines change (the limit; the rows per node, now the shard
files'). No row is added or re-keyed, no class is added, the parent stays b5db39b9. 71 rows.
T1-EXIT-1224 (2026-12-24, the director's ruling after job 63796800): one row is new, 155 (row-exit): each row's program is
started through fs4_row_exit.py, which ends the process with the row's own exit code and skips the exit routines, where
ROOT had crashed after the row was done. The parent stays b5db39b9. 72 rows.

An entry is {parent line number (1-based): (classes, kind, change)}. A change is ("tokens", [(old, new), ...]): every
old token occurs in that line and is replaced; or ("lines", [line, ...]): the parent line is replaced by these lines
(an insertion repeats the parent line; [] deletes it). A row whose only class is "docs" may change comment lines only.
"""
import fs4_t0_derived as DV

PARENT = "sbatch_fs4_t0.sh"
PARENT_SHA256 = "b5db39b979ee4146e89eabec18541971a386b3b25956b2eb152d9a7e93f4df0e"  # #2225's GPU re-bind (T1 erratum E5); was #2011's 7d31a1f9 (E4)
DERIVED = "sbatch_fs4_t1.sh"

# E2's five classes, the compute-director's readout job, and the comments that describe them.
ALLOWED = {
    "qos-time-nodes": "E2 class 1: the QOS and TimeLimit (prep and readout debug, 0:30; run jobs regular, 0:45 since "
                      "T1 erratum 6, or 1:00 since T1 erratum 7) and the node count (the shard files', checked against Slurm's)",
    "shard": "E2 class 2: the run job's shard, job-<K>-node-<k>.tsv, at most 64 rows; its own products' SHA256SUMS",
    "prep-mode": "E2 class 3: the prep mode (member preps, the serial members compose, its DONE with members.json's "
                 "sha256) in place of T0's smoke and full modes and the smoke's truth control; every run job refuses "
                 "without prep's DONE and members.json at its sha256",
    "root-family": "E2 class 4: the root (the GO's <OUT>) and the job family fs4t1_, checked against SLURM_JOB_NAME",
    "names": "E2 class 5: fs4_t1_entry.py, fs4t1_manifest.py, fs4t1_readout.py and fs4_t1_queue.sha256",
    "readout-job": "the compute-director's condition on E2: a separate 1-node readout job (afterok on every run job) "
                   "that refuses unless prep's DONE, members.json and every run job's DONE are present and sha-matched; "
                   "no run job writes READOUT",
    "charge-guard": "the compute-director's serial ruling: each job records its id in the root's charge ledger before "
                    "any refusal, then refuses unless sacct's measured charge of every other job in the ledger plus its "
                    "own nodes x TimeLimit fits the node-hours step (iv) had left before the root's first job (STEP_LEFT)",
    "row-exit": "the director's T1-EXIT-1224: the row's program runs through fs4_row_exit.py, with the same arguments",
    "docs": "the header comment and comments naming the above (comment lines only)",
}


CLS = {
    5: ("qos-time-nodes",),
    **{i: ("docs",) for i in range(10, 23)},
    26: ("docs",),
    31: ("prep-mode", "shard", "readout-job"),
    32: ("shard", "readout-job", "charge-guard"),
    41: ("prep-mode", "shard", "readout-job"),
    **{i: ("prep-mode",) for i in range(42, 45)},
    47: ("qos-time-nodes",),
    48: ("qos-time-nodes", "root-family", "shard", "readout-job"),
    49: ("shard",),
    50: ("shard",),
    **{i: ("shard", "prep-mode") for i in range(51, 57)},
    58: ("names",),
    59: ("names",),
    68: ("prep-mode", "shard", "readout-job"),
    70: ("prep-mode", "readout-job"),
    **{i: ("prep-mode",) for i in range(71, 79)},
    79: ("charge-guard",),
    83: ("docs",),
    **{i: ("prep-mode",) for i in range(96, 107)},
    109: ("readout-job", "names"),
    155: ("row-exit",),
    161: ("shard",),
    169: ("prep-mode", "shard"),
    177: ("prep-mode",),
    180: ("prep-mode", "readout-job"),
    **{i: ("readout-job",) for i in range(181, 191)},
}

SBATCH_T1 = {
    5: (CLS[5], "lines", [
        '#SBATCH --nodes=8',
    ]),
    10: (CLS[10], "lines", [
        "# Fix study step (iv), the T1 cells (STEP4-T1-INTERFACE-SPEC.md §6 W-T1d; T1 errata E1, E2): T0's job,",
        '# sbatch_fs4_t0.sh, with only the lines in tests/fs4_t1_derived.py changed. One unfold, or one member prep, per row.',
        "# prep and readout are debug, 0:30; run jobs regular, 0:45 or 1:00 (T1 errata 6, 7). Nodes: the shard files' (up to 8 rows).",
        "#   prep:    the member preps of prep.tsv (S's set reused in place), prep-node-<k>.tsv on node k's 8 lanes, then the",
        '#            serial members compose (fs4_t1_entry.py members) writes members.json; DONE records its sha256.',
        "#   run:     the run job its seventh argument names (0, 1, ... or fallback): job-<K>-node-<k>.tsv on node k's 8 lanes,",
        "#            at most 64 rows; its limit is the eighth argument, 00:45:00 (the default) or 01:00:00. Refuses without",
        "#            prep's DONE and members.json at the sha256 that DONE records.",
        "#            A run job's SHA256SUMS lists its own rows' products (products.tsv); no run job writes READOUT.",
        '#   readout: one node, submitted with --dependency=afterok on every run job of its set (seventh argument: main = run',
        "#            jobs 0, 1, ...; fallback = those and the fallback job). Refuses unless prep's DONE, members.json at its",
        "#            sha256 and every run job's DONE are present and sha-matched (DONE's SHA256SUMS sha256, then every",
        "#            product), with no STOP or FAILED, and T0's manifest and readout (eighth argument: T0's root) at the",
        "#            sha256 the ninth and tenth give. Then the set's list, fs4-readout's T1 manifest and readout run;",
        '#            READOUT holds their rc.',
        "# Every mode refuses unless the job is in the fs4t1_ family, Slurm's readback shows its mode's QOS and limit, the per-node cap",
        "# fits that limit less the time already spent and the mode's reserve (at start and at T0), and the queue files are",
        "# fs4_t1_queue.sha256's. A readout rc other than 0 fails the readout job.",
        "# Serial (the compute-director's ruling): each job is afterok on the one before. Every job first records its id in",
        '# <OUT>/charge/, before any refusal; it then refuses unless the charge sacct measured for every other job recorded',
        "# there plus its own nodes x TimeLimit fits the node-hours step (iv) had left before the root's first job (sixth",
        '# argument, the same for every job under the root). A refusal there is a STOP to the compute-director, not a row trim.',
    ]),
    11: (CLS[11], "lines", []),
    12: (CLS[12], "lines", []),
    13: (CLS[13], "lines", []),
    14: (CLS[14], "lines", []),
    15: (CLS[15], "lines", []),
    16: (CLS[16], "lines", []),
    17: (CLS[17], "lines", []),
    18: (CLS[18], "lines", []),
    19: (CLS[19], "lines", []),
    20: (CLS[20], "lines", []),
    21: (CLS[21], "lines", [
        "# Each node step is placed by host name and checks its host; no gate opens until every node's step has started",
    ]),
    22: (CLS[22], "lines", [
        '# (a barrier, at most BARRIER_S s); a node whose lanes fail or stop STOPs all (T0 fix, #2011; T1 erratum E4).',
    ]),
    26: (CLS[26], "tokens", [("the full run refuses without the smoke's", "the run jobs and the readout refuse without prep's")]),
    31: (CLS[31], "tokens", [('smoke|full', 'prep|run|readout')]),
    32: (CLS[32], "lines", [
        'STEP_LEFT="$6"   # the node-hours step (iv) had left before this root\'s first job: one value for every job under it',
        'ARG="$7"   # run: the run job (0, 1, ... or fallback), then its TimeLimit (TL_WANT below); readout: its set (main or fallback), then T0\'s root and',
        'T0OUT="$8"; T0M_SHA="$9"; T0R_SHA="${10}"   # the sha256 of its read/fs4-manifest-full.json and read/fs4-readout-full.json',
        '[[ $STEP_LEFT =~ ^[0-9]+(\\.[0-9]+)?$ ]] && awk -v s="$STEP_LEFT" \'BEGIN { exit !(s > 0) }\' || { echo "[stab] refusing: STEP_LEFT ${STEP_LEFT:-none} is not a positive decimal" >&2; exit 2; }',
        '[[ $SLURM_JOB_ID =~ ^[0-9]+$ ]] || { echo "[stab] refusing: the job id ${SLURM_JOB_ID:-none} is not a number" >&2; exit 2; }',
        '# The charge ledger: this job is recorded before any refusal, so a job refused at start is charged to the next.',
        '[ -d "$OUT" ] && mkdir -p "$OUT/charge" && : > "$OUT/charge/$SLURM_JOB_ID" || { echo "[stab] refusing: cannot record job $SLURM_JOB_ID in ${OUT:-none}/charge" >&2; exit 2; }',
    ]),
    41: (CLS[41], "lines", [
        '    prep)    SH="prep"; L="$OUT/log-prep"; RESERVE_S=300 ;;',
        '    run)     [[ $ARG =~ ^([0-9]+|fallback)$ ]] || { echo "[stab] refusing: the run job is 0, 1, ... or fallback, not ${ARG:-none}" >&2; exit 2; }',
        '             SH="job-$ARG"; L="$OUT/log-run-$ARG"; RESERVE_S=300 ;;',
        '    readout) [ "$ARG" = main ] || [ "$ARG" = fallback ] || { echo "[stab] refusing: the readout\'s set is main or fallback, not ${ARG:-none}" >&2; exit 2; }',
        '             SH=""; L="$OUT/log-readout-$ARG"; RESERVE_S=600 ;;',
    ]),
    42: (CLS[42], "lines", []),
    43: (CLS[43], "lines", []),
    44: (CLS[44], "lines", []),
    # E5: #2225's lane count and GPU QOS, in kind. T1 sets P where T0's modes did, before the parent's own check (kept
    # verbatim); every T1 mode is debug 0:30, as T0's smoke, so it accepts the smoke's gpu_debug readback too.
    47: (CLS[47], "lines", [
        'P=${T0_LANES-8}; if [ "$MODE" = run ]; then QOS_WANT=regular; TL_WANT="${8:-00:45:00}"; QOS_GPU=gpu_regular; else QOS_WANT=debug; TL_WANT=00:30:00; QOS_GPU=gpu_debug; fi',
        '[ "$MODE" != run ] || [ "$TL_WANT" = 00:45:00 ] || [ "$TL_WANT" = 01:00:00 ] || { echo "[stab] refusing: a run job\'s TimeLimit is 00:45:00 or 01:00:00, not $TL_WANT" >&2; exit 2; }',
        '[[ $P =~ ^[1-8]$ ]] || { echo "[stab] refusing: T0_LANES [$P] is not an integer from 1 to 8" >&2; exit 2; }',
    ]),
    48: (CLS[48], "lines", [
        'case "$SLURM_JOB_NAME" in fs4t1_*) ;; *) echo "[stab] refusing: the job name ${SLURM_JOB_NAME:-none} is not in the fs4t1_ family" >&2; exit 2 ;; esac',
        'if [ "$MODE" = readout ]; then',
        '    Q="$OUT/run.tsv"; NODES=1',
        'else',
        '    Q="$OUT/$SH.tsv"; NODES=0',
        '    while [ -s "$OUT/$SH-node-$NODES.tsv" ]; do NODES=$((NODES + 1)); done',
        'fi',
        '[ -s "$Q" ] || { echo "[stab] refusing: no queue $Q" >&2; exit 2; }',
    ]),
    49: (CLS[49], "tokens", [('$MODE runs on $NODES nodes', '$MODE $ARG runs on $NODES nodes')]),
    50: (CLS[50], "lines", [
        '[ "$MODE" != run ] || [ "$(grep -vc \'^#\' "$Q")" -le 64 ] || { echo "[stab] refusing: a run job holds at most 64 rows" >&2; exit 2; }',
    ]),
    51: (CLS[51], "lines", []),
    52: (CLS[52], "lines", []),
    53: (CLS[53], "lines", []),
    54: (CLS[54], "lines", []),
    55: (CLS[55], "lines", []),
    56: (CLS[56], "lines", []),
    58: (CLS[58], "tokens", [('fs4_t0_queue.sha256', 'fs4_t1_queue.sha256')]),
    59: (CLS[59], "tokens", [('fs4_t0_queue.sha256', 'fs4_t1_queue.sha256')]),
    68: (CLS[68], "lines", []),
    70: (CLS[70], "lines", [
        'if [ "$MODE" != prep ]; then  # checked before anything is written, so a refusal leaves no trace',
        '    [ -s "$OUT/log-prep/DONE" ] && [ ! -e "$OUT/log-prep/STOP" ] && [ ! -e "$OUT/log-prep/FAILED" ] || { echo "[stab] refusing: no DONE receipt from prep" >&2; exit 2; }',
        '    n_s=$(grep -vc \'^#\' "$OUT/prep.tsv")',
        '    grep -q "\\"tasks\\": $n_s," "$OUT/log-prep/DONE" || { echo "[stab] refusing: prep\'s DONE does not count prep.tsv\'s $n_s tasks" >&2; exit 2; }',
        '    MEMBERS_SHA=$(sed -n \'s/.*"members_sha256": "\\([0-9a-f]\\{64\\}\\)".*/\\1/p\' "$OUT/log-prep/DONE")',
        '    [ -n "$MEMBERS_SHA" ] && [ "$(sha256sum "$OUT/members.json" 2>/dev/null | cut -d \' \' -f1)" = "$MEMBERS_SHA" ] || { echo "[stab] refusing: members.json is not at the sha256 prep\'s DONE records" >&2; exit 2; }',
        '    for id in $(grep -v \'^#\' "$OUT/prep.tsv" | cut -f1); do',
        '        compgen -G "$OUT/log-prep/node-*/$id.end" > /dev/null || { echo "[stab] refusing: prep task $id never ended" >&2; exit 2; }',
        '    done',
        'fi',
        'if [ "$MODE" = readout ]; then  # E2: every run job of the set ended with its DONE, and its products are unchanged',
        '    grep -q "\\"sums_sha256\\": \\"$(sha256sum "$OUT/log-prep/SHA256SUMS" 2>/dev/null | cut -d \' \' -f1)\\"" "$OUT/log-prep/DONE" && ( cd "$OUT" && sha256sum -c log-prep/SHA256SUMS ) > /dev/null 2>&1 || { echo "[stab] refusing: prep\'s files are not the SHA256SUMS its DONE records" >&2; exit 2; }',
        '    JOBS=""; k=0; while [ -s "$OUT/job-$k.tsv" ]; do JOBS="$JOBS $k"; k=$((k + 1)); done',
        '    [ "$ARG" = fallback ] && JOBS="$JOBS fallback"',
        '    [ -n "$JOBS" ] || { echo "[stab] refusing: no run job" >&2; exit 2; }',
        '    for f in "fs4-manifest-full.json $T0M_SHA" "fs4-readout-full.json $T0R_SHA"; do',
        '        set -- $f; [ -n "$2" ] && [ "$(sha256sum "$T0OUT/read/$1" 2>/dev/null | cut -d \' \' -f1)" = "$2" ] || { echo "[stab] refusing: T0\'s read/$1 under ${T0OUT:-none} is not at the sha256 ${2:-none}" >&2; exit 2; }',
        '    done',
        '    for K in $JOBS; do',
        '        J="$OUT/log-run-$K"; n_k=$(grep -vc \'^#\' "$OUT/job-$K.tsv")',
        '        [ -s "$J/DONE" ] || { echo "[stab] refusing: no DONE receipt from run job $K" >&2; exit 2; }',
        '        for s in "$J/STOP" "$J/FAILED" "$J"/node-*/STOP; do [ ! -e "$s" ] || { echo "[stab] refusing: run job $K left $s" >&2; exit 2; }; done',
        '        grep -q "\\"tasks\\": $n_k," "$J/DONE" && grep -q "\\"members_sha256\\": \\"$MEMBERS_SHA\\"" "$J/DONE" || { echo "[stab] refusing: run job $K\'s DONE does not count its $n_k tasks at members.json\'s sha256" >&2; exit 2; }',
        '        grep -q "\\"sums_sha256\\": \\"$(sha256sum "$J/SHA256SUMS" 2>/dev/null | cut -d \' \' -f1)\\"" "$J/DONE" && ( cd "$OUT" && sha256sum -c "$J/SHA256SUMS" ) > /dev/null 2>&1 || { echo "[stab] refusing: run job $K\'s products are not the SHA256SUMS its DONE records" >&2; exit 2; }',
        '    done',
        'fi',
    ]),
    71: (CLS[71], "lines", []),
    72: (CLS[72], "lines", []),
    73: (CLS[73], "lines", []),
    74: (CLS[74], "lines", []),
    75: (CLS[75], "lines", []),
    76: (CLS[76], "lines", []),
    77: (CLS[77], "lines", []),
    78: (CLS[78], "lines", []),
    79: (CLS[79], "lines", [
        "# Serial charge: sacct's measured ElapsedRaw x NNodes for every other job in the ledger, ended jobs only, read until",
        '# accounting shows it ended (12 reads, 10 s apart). Fails closed: a sacct failure, or no single ended row, refuses.',
        "ENDED='^(COMPLETED|FAILED|TIMEOUT|CANCELLED[^|]*|NODE_FAIL|OUT_OF_MEMORY|PREEMPTED|BOOT_FAIL|DEADLINE)[|][0-9]+[|][0-9]+$'",
        'CHARGED_S=0',
        'for f in "$OUT"/charge/*; do',
        '    id=${f##*/}',
        '    [ "$id" != "$SLURM_JOB_ID" ] || continue',
        '    [[ $id =~ ^[0-9]+$ ]] || { echo "[stab] refusing: $f is not a job id" >&2; exit 2; }',
        '    tries=0',
        '    while :; do',
        '        row=$(sacct -j "$id" -X -n -P -o State,ElapsedRaw,NNodes 2>/dev/null); src=$?',
        '        [ "$src" -eq 0 ] && [[ $row =~ $ENDED ]] && break',
        '        tries=$((tries + 1))',
        '        [ "$tries" -lt 12 ] || { echo "[stab] refusing: sacct gives job $id no single ended row (rc=$src: ${row:-none})" >&2; exit 2; }',
        '        sleep 10',
        '    done',
        '    IFS=\'|\' read -r _ e n <<< "$row"',
        '    CHARGED_S=$((CHARGED_S + 10#$e * 10#$n))',
        'done',
        'awk -v c="$CHARGED_S" -v n="$NODES" -v t="$TL_S" -v s="$STEP_LEFT" \'BEGIN { exit !(c + n * t <= s * 3600) }\' || { echo "[stab] refusing: STOP to the compute-director: $CHARGED_S node-s charged + $NODES x $TL is more than the $STEP_LEFT node-h step (iv) had left" >&2; exit 2; }',
        'mkdir -p "$L/tasks"',
    ]),
    83: (CLS[83], "tokens", [("the smoke's to establish (FD-STAB §11)", "prep's to establish, as the T0 smoke's (FD-STAB §11)")]),
    96: (CLS[96], "lines", []),
    97: (CLS[97], "lines", []),
    98: (CLS[98], "lines", []),
    99: (CLS[99], "lines", []),
    100: (CLS[100], "lines", []),
    101: (CLS[101], "lines", []),
    102: (CLS[102], "lines", []),
    103: (CLS[103], "lines", []),
    104: (CLS[104], "lines", []),
    105: (CLS[105], "lines", []),
    106: (CLS[106], "lines", []),
    109: (CLS[109], "lines", [
        'echo "[stab] mode=$MODE job=$SLURM_JOB_ID host=$(hostname) pin=$PIN nodes=$NODES lanes=$P cap_left=$CAP_LEFT cap_node=$CAP_NODE start=$(date -u +%FT%TZ)"',
        'if [ "$MODE" = readout ]; then',
        "    # E2 (the compute-director's ruling): fs4-readout's T1 manifest and readout (W-T1e) on the set's products, in this",
        '    # separate job after every run job (afterok); their rc is READOUT. No lanes, no gate: TimeLimit bounds the charge.',
        '    R="$OUT/read"; mkdir -p "$R"',
        '    ( cd "$D" && python3 nd-unfolding/fs4_t1_queue.py list --root "$OUT" --set "$ARG" --out "$R/products-$ARG.tsv" && \\',
        '        python3 nd-unfolding/fs4t1_manifest.py build --root "$OUT" --products "$R/products-$ARG.tsv" \\',
        '        --members "$OUT/members.json" --t0-manifest "$T0OUT/read/fs4-manifest-full.json" --repo . \\',
        '        --out "$R/fs4t1-manifest-$ARG.json" && python3 nd-unfolding/fs4t1_readout.py t1 \\',
        '        --manifest "$R/fs4t1-manifest-$ARG.json" --t0-readout "$T0OUT/read/fs4-readout-full.json" --repo . \\',
        '        --out "$R/fs4t1-readout-$ARG.json" ) > "$L/readout.log" 2>&1',
        '    echo "$?" > "$L/READOUT"',
        '    echo "[stab] done; readout rc=$(cat "$L/READOUT")"',
        '    [ "$(cat "$L/READOUT")" = 0 ] || exit 1',
        '    exit 0',
        'fi',
    ]),
    155: (CLS[155], "tokens", [('python3 "nd-unfolding/${cols[2]}"', 'python3 nd-unfolding/fs4_row_exit.py "nd-unfolding/${cols[2]}"')]),
    161: (CLS[161], "tokens", [('$SH-$NODES-$k', '$SH-node-$k')]),
    169: (CLS[169], "lines", [
        'sums_rc=0',
        'if [ "$MODE" = prep ]; then',
        '    ( cd "$OUT" && find sets prep -type f -print0 | sort -z | xargs -0 sha256sum ) > "$L/SHA256SUMS" || sums_rc=$?',
        "else  # this job's own rows' products (products.tsv): every run job writes under the one root",
        '    ( cd "$OUT" && awk -F \'\\t\' \'NR == FNR { if ($1 !~ /^#/) ids[$1]; next } ($5 in ids) { print $6 }\' "$Q" products.tsv | sort | xargs sha256sum ) > "$L/SHA256SUMS" || sums_rc=$?',
        '    [ "$(grep -c . "$L/SHA256SUMS")" -eq "$(grep -vc \'^#\' "$Q")" ] || [ "$sums_rc" -ne 0 ] || sums_rc=1',
        'fi',
    ]),
    177: (CLS[177], "tokens", [(' "$OUT"/log-smoke/node-*/"$id.end"', '')]),
    180: (CLS[180], "lines", [
        'if [ "$MODE" = prep ]; then  # E2 term 1: the serial members compose, from every prep receipt and rows.json',
        '    ( cd "$D" && python3 nd-unfolding/fs4_t1_entry.py members --root "$OUT" --rows "$OUT/rows.json" ) > "$L/members.log" 2>&1',
        '    m=$?',
        '    [ "$m" -eq 0 ] && [ -s "$OUT/members.json" ] || { echo "members rc=$m" > "$L/FAILED"; echo "[stab] STOP: the members compose failed (rc=$m)" >&2; exit 1; }',
        '    MEMBERS_SHA=$(sha256sum "$OUT/members.json" | cut -d \' \' -f1)',
        'fi',
        'SUMS_SHA=$(sha256sum "$L/SHA256SUMS" | cut -d \' \' -f1)',
        'echo "{\\"mode\\": \\"$MODE\\", \\"tasks\\": $n_q, \\"ended\\": $n_end, \\"rc\\": 0, \\"job\\": \\"$SLURM_JOB_ID\\", \\"run\\": \\"$ARG\\", \\"members_sha256\\": \\"$MEMBERS_SHA\\", \\"sums_sha256\\": \\"$SUMS_SHA\\"}" > "$L/DONE"',
    ]),
    181: (CLS[181], "lines", [
        'echo "[stab] done; $(cat "$L/DONE")"',
    ]),
    182: (CLS[182], "lines", []),
    183: (CLS[183], "lines", []),
    184: (CLS[184], "lines", []),
    185: (CLS[185], "lines", []),
    186: (CLS[186], "lines", []),
    187: (CLS[187], "lines", []),
    188: (CLS[188], "lines", []),
    189: (CLS[189], "lines", []),
    190: (CLS[190], "lines", []),
}


def problems(parent_text: str, table: dict, allowed=ALLOWED) -> list[str]:
    """Rows outside the allowlist: a class not in ``allowed``, a row with no class, or a "docs"-only row that changes a
    line that is not a comment, or puts in one."""
    lines = parent_text.split("\n")
    out = []
    for i, (classes, kind, arg) in sorted(table.items()):
        if not classes or any(c not in allowed for c in classes):
            out.append(f"line {i}: classes {classes!r} are not all allowlisted")
        if tuple(classes) == ("docs",):
            new = [arg_new for _, arg_new in arg] if kind == "tokens" else list(arg)
            if not lines[i - 1].startswith("#") or any(not l.startswith("#") for l in (DV.derive(
                    lines[i - 1], {1: (kind, arg)}).split("\n") if kind == "tokens" else new)):
                out.append(f"line {i}: a docs row changes code")
    return out


def derive(parent_text: str, table: dict) -> str:
    """The derived file's text: the parent with exactly the table's lines changed (fs4_t0_derived.derive's rules)."""
    return DV.derive(parent_text, {i: (kind, arg) for i, (_, kind, arg) in table.items()})


if __name__ == "__main__":
    import hashlib
    import sys
    from pathlib import Path
    nd = Path(__file__).resolve().parents[1]
    parent = (nd / PARENT).read_bytes()
    if hashlib.sha256(parent).hexdigest() != PARENT_SHA256:
        sys.exit(f"{PARENT} is not the bound parent {PARENT_SHA256[:12]}...")
    bad = problems(parent.decode(), SBATCH_T1)
    if bad:
        sys.exit("\n".join(bad))
    text = derive(parent.decode(), SBATCH_T1)
    if sys.argv[1:] == ["--write"]:
        (nd / DERIVED).write_text(text)
    else:
        sys.stdout.write(text)
