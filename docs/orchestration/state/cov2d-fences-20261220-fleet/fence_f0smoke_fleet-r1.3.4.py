"""Rev 1.3.3 (cov2d DRAFT 2026-12-18, the M' re-pin on r1.3.2 = DIR-OK-F0-FENCE-R132): M' 75828a12 (#2326 merge).
GO pins only, no logic change: CON_SHA, LOG_SHA, GATES_SHA re-measured by git show at M' (the three files #2326 changed:
f0_gates.py smoke_fetch_walls regex per DIR-RULING-F0-FETCH-REGEX-1218, and the connect/login pins that follow it);
SUBMIT_PARAMS = step4-20261218/params.json at M' (f0-step4-params/2); SUBMIT_NODE_H = f0_gates.py production's
node_h_exact at M' (111 jobs x 1800 s). Every other pin (FET, MEMBER, PACK, TABLE, SUMS, PRODUCERS, BANKV, PACK_PC) is
the same blob sha at M'. The r1.3.2 SETNEW map (ensll5d_new_*) is kept.
Rev 1.3 (cov2d DRAFT 2026-12-18, on r1.2 = DIR-OK-F0-FENCE-R12; drafted at M 3a2ecdca for the F0 production GO that
follows the PARAMS PR at M'): mode submit, plus two folds into the modes that run a member job.
 - submit: family eav139_f0p_<pool>_NNN (the login's NAME_RE), QW regular, every producer group's commit a commit on
   origin/main (the group-keyed loop), NEEDLOG and EXEMPT as smoke, writes the submit PW + the submit lock + one TMPDIR
   pycache dir per member, section 7 over every member's reads with the same NAMED set. The job count, member list,
   pack, time limit and need_kib are NOT hard-coded: they come from f0_gates.py production at trial time, fed the GO's
   PARAMS (a blob at M, its sha the GO's), its smoke verdict (a blob at M, the sha PARAMS names) and the verdict's fetch
   (a blob at its own commit, an ancestor of M on origin/main), exactly as the login does. need_kib is PARAMS' (the
   login's norm takes meta["need_kib"] in submit, not the SMOKE_UNIT_KIB formula; f0_gates.py load_params). Each GO pin
   that is not at M yet (SUBMIT_PARAMS, SUBMIT_NODE_H) is None here and STOPs submit by name: the M' fence is a re-pin
   of those two (and the M-bound shas if the PR moves them) plus a trial.
 - the TMPDIR class (DIR ruling 2026-12-18: smoke and submit, as packsmoke): each member job leaves one empty
   <X>/tmp/ens-pycache-XXXXXXXX dir, X = the job's $SCRATCH. No committed receipt shows $SCRATCH's value for an F0 job
   (count-only search 2026-12-18), so the gate needs none (DIR ruling on r1.3 (b)): in smoke, packsmoke and submit, any
   protected (the 36) or union entry CONTAINING "/tmp/ens-pycache-" STOPs (count only), for any X. The P-prefixed form
   stays in the written set as the expected case, labelled "assumed $SCRATCH = P (not a gate)". CHANGES SMOKE'S OUTPUT:
   section 6's main line counts it (written 3, not 2; ancestors +1 for P/tmp) and a new "writes outside the PW" line
   prints; smoke's section 5 checks the two pinned lines (silent unless they STOP).
 - section 7 (packsmoke, submit; DIR ruling on r1.3 (a)): f0-reads.tsv's paths are NOT unique at M by design (40 rows,
   31 paths, 5 repeated, one kind each): a path with two kinds, or a row that is not 4 fields, STOPs, so no row can win
   the kind lookup silently. CHANGES PACKSMOKE'S OUTPUT: one new section-7 line (the rows/paths count).
Rev 1.2 (cov2d DRAFT 2026-12-18, for DIR-GO-F0-PACKSMOKE-GPU-20261218, issued to eav139 after the F0 GPU smoke
PASSED bit-identical; M 3a2ecdca): mode packsmoke, ONE held job eav139_f0k_<POOL> (sbatch_f0_pack.sh) running the two
f0r4-1 members PACK_MEMBERS on one GPU debug node. Postfetch and smoke are unchanged (their output byte-identical):
every rev-1.2 check runs in packsmoke only, and every smoke-only branch of rev 1.1.1 now names its packsmoke twin.
 - 1: the smoke checks (the group's producer commit on origin/main, the bank verdict) run for packsmoke too; the pack
   (the f0r4 members from the smoke member by name, PACK_MEMBERS long) is the GO's, all in SMOKE_PKEY, its commit
   PACK_PC; f0_gates.py packsmoke at C (the bound blob, = M) prints exactly the GO's plan (PACK_LINE).
 - 3/4: the family eav139_f0k_<POOL> is taken by NAME_RE (and so by logjobs); the login's readback name case, PLANPY's
   pack branch and pack-argument check, and the job-script copy loop (both scripts bound-checked) are exact.
 - 5: sbatch_f0_pack.sh at M mirrors the member checks: literal PY only; no sbatch/scancel/ssh/salloc/scontrol/squeue/
   sacct or other write tool; srun, mv and mkdir exactly their stated lines; the setup-log lines; the '>' lines exact;
   f0_gates.py holds the pack lines (PACK_MAX, the chunk, -J eav139_f0k_{pool}, the sbatch head) exactly once.
 - 6: written = the packsmoke PW + the submit lock; read = the smoke read set with both members' argv pieces.
 - 7: tokens and NAMED as smoke (rev 1.1.1's two rulings, unchanged); each pack member's every read is an
   f0-reads.tsv row of its kind and its opened/in-place and staged reads are covered by a token.
 - 8/9: the family is eav139_f0k_<POOL>; EAV139_EXEMPT_JOBS is printed as for smoke.
Rev 1.1 (cov2d DRAFT 2026-12-18, for eav139's F0 smoke re-issue: PR #2282, merged as M 3a2ecdca):
re-pinned to the package at c63f7f54 (connect, login, f0_gates.py; + sbatch_f0_pack.sh, the members table, SHA256SUMS
and the NEW f0-producers.json at M) and re-anchored to its changes:
 - the producer binding is per producer GROUP (DIR-RULING-F0R4-TWO-PRODUCERS-1217): the smoke member's group is
   SMOKE_PKEY; the table is f0-members/2, its producer_commit keys are exactly its members' groups; f0-producers.json
   at M (f0-producers/2, the generator's input: not bound by the login, not in SHA256SUMS, never read at NERSC) names
   exactly the table's commit per group and exactly the table's members per group; the smoke group's commit is a
   commit on origin/main (smoke).
 - DIR-RULING-EAV139-LOG-POT-1218: smoke|packsmoke|submit set NEEDLOG; the launcher requires EAV139_LOG (a LOCAL
   writable regular file) before any connect and, after the step whatever its rc, appends the s.out's EAV139-LOG
   lines to it (logjobs): those lines, the gate and the step/log/exit lines are pinned exactly, and $LOG/logjobs occur
   nowhere else; logjobs' name regex is the login's NAME_RE. The login prints EAV139-LOG exactly twice (after each
   sbatch's id; in cancel_all for a found job not in JOBS), its TLS lines exact.
 - DIR-RULING-F0-CPU-LEG-POOL-1217: both smoke legs on a GPU node under m3246_g: the login's pool case and the
   jobcheck call are exact (QOS read back gpu_<QW>, Features gpu or gpu&a100); f0_gates.py at M holds the smoke line
   form `-A m3246_g -C gpu -q debug` (the CLI form for GPU debug, never gpu_debug) with --gpus-per-node=4.
 - the cancel_all safe lines, the fill line and the new Features count line in the '>' list follow the login.
Rev 1 follows.
cov2d fence of eav139's F0 rows 1-4 launch package (ensemble-20261207/f0-20261213/launch) for the windows of
DIR-GO-F0-POSTFETCH-20261217 (mode postfetch: FAMILIES '-', submits nothing) and the F0 smoke GO that follows it (mode
smoke: FAMILIES eav139_f0s_<pool>, one held sbatch). Rev 1 (2026-12-17), built on fence_t0_fleet.py rev 1.5 (52d71ac5):
its helpers and its fleet-render section verbatim (this launcher's two pf_ call sites), its paths/atime/live-job
sections re-aimed at F0. The director's ruling (2026-12-17, on cov2d's producer finding): ONE fence for both modes,
pins per GO, a gate on the smoke class's producer commit at M. Read only: every package file from `git show C:path`,
every bound file from `git show M:path`. COUNT-ONLY output: no protected or union entry is printed (path gates give
relation counts), and no protected_original cell of the read set is ever read into a candidate list.

Usage: fence_f0smoke_fleet.py C M MODE [--trial]   MODE = postfetch | smoke | packsmoke | submit (rev 1.3)
  (exactly one final RESULT line; rc 0 CLEAR, 1 STOP, 2 usage). C is the fleet checkout the launcher runs from
  (origin/main at window time); M is the commit the login deploys (the GO's M). --trial turns ONLY the "C is on
  origin/main" gate into a TRIAL line, so a trial can never be a FENCE_OUT. fetch is not in this fence: usage STOP.

The read/write set (connect_f0.sh at C, login_f0.sh at C, the bound files at M):
 LOCAL: the launcher, the login snapshot (SNAPROOT), the window lock (token line only: this launcher has no rev-13
   families check, a NOTE), the cert (ssh-keygen -L in certleft only), OUT under OUTROOT, the bound files at C (the
   blinding scan hashes them), the committed fleet-hosts.txt.
 REMOTE (saul), ONE connect per window, `timeout -k 150 1500|3000 nice -n 19 bash -s`:
   postfetch WRITES PW = P/eav139-f0-postfetch-<UTC> (the clone at M under PW/deploy/wrapper, logs); READS the
             staged references under ROOT (f0_gates.py postfetch: credit + the npz meta) and the clone's committed
             delete receipt; squeue (no eav139_f0 job), sacct (no unended cov2d job). Submits nothing.
   smoke     the same PW kind (eav139-f0-smoke-<UTC>) and the submit lock P/eav139-f0-submit.lock; READS ROOT (the
             preflight credits and lstats all 727 read-set rows and every reference) and every member's in-place and
             opened-indirect read (hashed, no O_NOATIME); the producer worktree at the table's f0r4 commit under PW;
             iris, lfs quota; ONE held sbatch eav139_f0s_<pool> (sbatch_f0_member.sh), scontrol readback, ONE release.
             The JOB writes PW/out-<pool>-<member>, PW/rerun-…json, PW/manifest-…tsv, PW/logs; reads its member's reads.
Sections:
 0. C on origin/main; M on origin/main and an ancestor of C; the 36 file (sha, 36 distinct).
 1. pins: connect/login/fetch at C are the GO's shas; connect's SL_SHA/SF_SHA are login's/fetch's; the four launch
    files and every bound file are the same blob at C and M; login's BOUND block is exactly fill_f0_launch_pins.py's
    bound list with each blob at M; f0_gates.py and the member job script are the GO's shas; the package's bound
    prot.txt is byte-equal to cov2d's 36 file; fill_f0_launch_pins.py --check at C (detached worktree, removed after);
    smoke: the table's producer commit for the smoke member's class is 40 hex and a commit on origin/main, the bank
    verdict is a blob at M with the GO's sha.
 2. the fleet render (fence_t0 rev 1.5's constants and checks; this launcher's 2 pf_ call sites).
 3. the launcher: the RCMDs exact; HOST_L saul; the token line; the lock gate (token-only, NOTE); the EXEMPT lines
    exact (eav139_ refused, commas for spaces, '-' when empty); the blinding scan lines; one 5-line ssh call; step once;
    the snapshot hashed then sent; ssh-keygen only in certleft; no Slurm call; the one NERSC literal PS.
 4. the login: the constants exact; PW and the lock exact; Slurm calls exactly the stated lines (one sbatch, one
    release, one show, one scancel of squeue-found ids under this package's NAME_RE, four squeue, one sacct); python
    only "$PYL" -I -B; write tools only the stated lines; every redirect target under PW, the lock, CLOG or the plan;
    git exactly the deploy lines; NERSC literals exactly P and PYL; no /global/cfs; the modes exact.
 5. the member job script at M: its NERSC literal is PY only; no sbatch/scancel/ssh/srun/salloc; redirects only to the
    setup log; f0_gates.py's write calls exactly its three (mkdir of the member OUT, the manifest, the census).
 6. paths vs the 36 + the union at C: written (the PW of this mode, the submit lock), read (ROOT, every read-set
    read_from row, every reference, every in-place and opened-indirect read of every member, the smoke member's argv
    pieces, PYL, every /pscratch|/global literal of the bound files at M and the package at C), and their ancestors:
    any EQUAL/UNDER hit STOPs (counts only); a protected entry matching the PW pattern or the lock STOPs.
 7. atime-named files at C naming an F0 read token (ROOT, the six in-place/opened paths): a gate unless NAMED to
    exactly the tokens it names; a NAMED file naming none is stale (gate).
 8. the pair table: the rows matching the window's family are listed (INFO; no row names eav139_ at rev 1).
 9. live jobs: fenced-jobs.tsv minus TERMINAL ledger rows. A live eav139_ job STOPs; any other live job needs a map
    whose package at its commit names no F0 write token (eav139-f0-, eav139_f0); its F0 read tokens are counted (INFO).
    smoke: the EAV139_EXEMPT_JOBS value for this window is printed (every live job, id:name, single spaces, or empty);
    postfetch: EAV139_EXEMPT_JOBS must be UNSET (the launcher refuses it set).
"""
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

REPO = "/home/agent/wt-cov2d"
HERE_DIR = os.path.dirname(os.path.abspath(__file__))
MODES_OK = ("postfetch", "smoke", "packsmoke", "submit")
JOBMODES = ("smoke", "packsmoke", "submit")     # rev 1.3: the modes whose window runs member jobs (the TMPDIR class)
_A = sys.argv[4:]
if len(sys.argv) < 4 or _A not in ([], ["--trial"]) or not re.fullmatch(r"[0-9a-f]{40}", sys.argv[1]) \
        or not re.fullmatch(r"[0-9a-f]{40}", sys.argv[2]) or sys.argv[3] not in MODES_OK:
    print("RESULT: STOP (usage: fence_f0smoke_fleet.py C M postfetch|smoke|packsmoke|submit [--trial])")
    sys.exit(2)
C, M, MODE = sys.argv[1], sys.argv[2], sys.argv[3]
TRIAL = _A == ["--trial"]
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
F0 = E + "f0-20261213"
LAU, GAT, STG = F0 + "/launch", F0 + "/gates", F0 + "/stage"
CON, LOG, FET, FILL = LAU + "/connect_f0.sh", LAU + "/login_f0.sh", LAU + "/fetch_f0.sh", LAU + "/fill_f0_launch_pins.py"
GATES_PY, MEMBER, PACK = GAT + "/f0_gates.py", GAT + "/sbatch_f0_member.sh", GAT + "/sbatch_f0_pack.sh"
TABLE, SUMSF, READSET = GAT + "/tables/f0-members.json", GAT + "/tables/SHA256SUMS", STG + "/tables/f0-read-set.tsv"
PROT_PKG = "docs/orchestration/state/pscratch-listing-20261212/package/prot.txt"
PRODUCERS = GAT + "/tables/f0-producers.json"
# ---- the GO pins (re-pinned per GO; a byte change of this block goes to the director by sha and diff)
# the F0 smoke re-issue (eav139, PR #2282 merged: M 3a2ecdca; package identical to its head c63f7f54): rev 1.1, every sha
# from git show 3a2ecdca:<path>
# rev 1.3.3: CON/LOG/GATES re-pinned at M' 75828a12 (git show); the rest unchanged at M'
CON_SHA = "fb204aabc1a7a305167d18cc8cdc9cddcfa09bf40b153da83a57f229032bef5d"   # rev 1.3.4 (F0 (B) fetch at e41b31eb, DIR-RULING-F0B-FENCE-POSTFETCH-1220; was 9c5532f8)
LOG_SHA = "31494c33a42305d688700205ebcff65c0f2557f4385017e92b2d3cd62f8b9a26"
FET_SHA = "0dba8b49642e74ca02b24affcc5b54488d14b1536abe320741e5bf42310dd0d6"   # rev 1.3.4 (was 8df9719f)
GATES_SHA = "7add0745871d9f7c226a346aabf618675f0ad8cd5ac8503068bebc8886aa595e"
MEMBER_SHA = "20b0a84ef92ee78af4b5b84c389a0da04a55eeaa9b521856d7414b52f85048cb"
PACK_SHA = "1319333fda64a6fca64ae966f6454d7b627532ea893da0aaa11c9394285524cc"
TABLE_SHA = "75d86a1a25afb16b9bbae748ae874fb9f0d0eacc968d5f2d06ea9eb350da1c29"
SUMS_SHA = "25f4de3ac2fbbe3eb27374485925da2067ec693625cf9103e1ebef04592475e1"
PRODUCERS_SHA = "d0ef1e44d9e6c9d1a6275d7d08f7aae74b74c05057fa34375812b9d1585a69c5"
SMOKE_PKEY = "f0r4-1"     # the smoke member's producer group (f0_gates.SPLITS; DIR-RULING-F0R4-TWO-PRODUCERS-1217)
# the smoke GO's bank verdict (REPOPATH, sha256): DIR-GO-F0-SMOKE-GPU-20261217's (VOID at 549443fe); rev 1.1: the same
# blob and sha at 3a2ecdca (git show, 2026-12-18); the re-issue GO must state it (or this pin moves with a diff)
BANKV = (F0 + "/stage-run-20261215/run-20261215T164942Z/a.out",
         "fa71186e3cca21cbb196962d361011040fb4a410104ae35dc6470f10d105f678")
POOL = "gpu"                                   # the smoke GO's leg (the director, 2026-12-15: GPU first)
# rev 1.2: DIR-GO-F0-PACKSMOKE-GPU-20261218 (packsmoke): ONE job eav139_f0k_<POOL> via sbatch_f0_pack.sh (PACK_SHA above,
# re-measured at 3a2ecdca), its two members (group SMOKE_PKEY) and their producer commit (the table's f0r4-1 commit at
# 3a2ecdca, git show; the producer worktree eav139 names, f0_gates.py:678-695)
PACK_MEMBERS = ("f4_genie_cv_half_s970000", "f4_genie_cv_half_s970001")
PACK_PC = "66cf3129a10742c633842ca5c5ef0840a3039562"
# rev 1.3: the F0 production (submit) GO, after the PARAMS PR (M'). NOT AT M 3a2ecdca: each None STOPs submit, by name.
SUBMIT_PARAMS = (F0 + "/step4-20261218/params.json",    # rev 1.3.3: at M' 75828a12 (git show; eav139 20:2xZ)
                 "7519664c2de7c961c19fd2a89ae18d7efbeedc17b469578a2cb8592d988970f3")
SUBMIT_NODE_H = "199800/3600"    # rev 1.3.3: f0_gates.py production node_h_exact at M' (the GO must state it)
# ---- end of the GO pins
SMOKE_MEMBER = "f4_genie_cv_half_s970000"
PACK_FAM = "eav139_f0k_" + POOL                # rev 1.2: the packed smoke's family (f0_gates.packsmoke_lines)
PACK_LINE = ["sbatch", "--parsable", "--hold", "-A", "m3246_g", "-C", POOL, "-q", "debug", "-t", "00:15:00", "-N", "1",
             "--exclusive", "--no-requeue", "--gpus-per-node=4", "-J", PACK_FAM, "-o", "{PW}/logs/%x_%j.out",
             "{PW}/job/sbatch_f0_pack.sh", "{PW}", "{M}", "{PRODUCER_COMMIT}", POOL, *PACK_MEMBERS]
P = "/pscratch/sd/j/josephrb"
ROOT = P + "/eav139-f0-stage-20261213"
PYL = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
PW_RE = re.compile(re.escape(P) + r"/eav139-f0-(postfetch|smoke|packsmoke|submit)-[0-9]{8}T[0-9]{6}Z(/|$)")
LOCKP = P + "/eav139-f0-submit.lock"
PW_TPL = P + "/eav139-f0-%s-20261217T000000Z" % MODE    # the PW's form (the UTC second is chosen by the login)
PROT_FILE = os.path.expanduser("~/cov2d-ops/fence-ll5drerun-7301ac57/prot.txt")
# rev 1.2 (eav139's finding, checked at M): the member's environment sets TMPDIR=$SCRATCH/tmp and the wrapper's
# producer_first makes one private pycache dir there per member process (mkdtemp, never removed; empty under -B):
# a write OUTSIDE the PW, at <$SCRATCH>/tmp/ens-pycache-XXXXXXXX. Pinned to the two lines (each exactly once at M).
# rev 1.3 (DIR ruling on r1.3 (b)): the gate needs no $SCRATCH value: any protected or union entry containing TMPW_SUB
# STOPs, in every JOBMODES mode (smoke, packsmoke, submit). The P-prefixed form stays in written as the expected case:
# "assumed $SCRATCH = P (not a gate)".
TMP_SETUP = ("setup_salloc_env.sh", "export TMPDIR=$SCRATCH/tmp")
TMP_CAP = ("nd-unfolding/ensemble/ens_capture.py",
           '        sys.pycache_prefix = sys._ens_private_pycache = tempfile.mkdtemp(prefix="ens-pycache-")')
TMPW_SUB = "/tmp/ens-pycache-"       # the class for ANY $SCRATCH (mkdtemp: <X>/tmp/ens-pycache-XXXXXXXX)
TMPW_PFX = P + TMPW_SUB              # the expected case: assumed $SCRATCH = P (not a gate)
TMPW_TPL = TMPW_PFX + "zzzzzzzz"     # the dir's form (mkdtemp picks 8 characters)
PROT_SHA = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"
LEDGER = os.path.expanduser("~/.cov2d/window-ledger.tsv")
FENCED = os.path.expanduser("~/.cov2d/fenced-jobs.tsv")
PAIRS = os.path.expanduser("~/cov2d-ops/rev11-installed/pair-exclusions.tsv")
PYGEN = os.path.expanduser("~/miniconda3/bin/python3")
# ---- section 3: the launcher's exact lines
RCMDS = ['          RCMD="exec timeout -k 150 1500 nice -n 19 bash -s $M postfetch" ;;',
         '          RCMD="exec timeout -k 150 3000 nice -n 19 bash -s $M $MODE $BANKV $EXA $ARG5" ;;',
         '          RCMD="exec timeout -k 10 900 nice -n 19 bash -s fetch $PWN" ;;']
TOKEN_LINE = '[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || { echo "REFUSED: the token is not a cov2d ack token"; exit 2; }'
LOCK_GATE = ('[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held cov2d window with '
             'token $TOKEN"; exit 3; }')
EXEMPT_LINES = ['          EXEMPT=${EAV139_EXEMPT_JOBS-}',
                "          XRE='^[0-9]+(_[0-9]+)?:[A-Za-z0-9_.-]+( [0-9]+(_[0-9]+)?:[A-Za-z0-9_.-]+)*$'",
                '          if [ -z "$EXEMPT" ]; then EXA=-',
                '          else',
                '            [[ "$EXEMPT" =~ $XRE ]] || { echo "REFUSED: EAV139_EXEMPT_JOBS is not single-space-separated id:name pairs"; exit 2; }',
                '            for x in $EXEMPT; do',
                '              [[ "${x#*:}" != eav139_* ]] || { echo "REFUSED: EAV139_EXEMPT_JOBS may not exempt our own job \'$x\'"; exit 2; }',
                '            done',
                '            EXA=${EXEMPT// /,}',
                '          fi']
UNSET_LINE = ('          [ -z "${EAV139_EXEMPT_JOBS+x}" ] || { echo "REFUSED: EAV139_EXEMPT_JOBS is set: postfetch submits no job '
              'and takes no exemptions"; exit 2; }')
BLIND_LINES = ['if [ "$MODE" != fetch ]; then',
               '  ROOT=$(cd "$REPOROOT" && pwd -P) || { echo "REFUSED: blinding: no repo root $REPOROOT"; exit 6; }',
               "  rows=$(/usr/bin/awk '/^cat > .*bound[.]sha256.* <<.SUMS.$/ {on=1; next} /^SUMS$/ {on=0}",
               '                       on && index($2, "/ensemble-20261207/f0-20261213/")\' "$SNAP") || { echo "REFUSED: blinding: awk failed"; exit 6; }']
TAPE_RAW = "TAPE_RE=$'(^|[/\"\\'[:space:]=])[.]tape([/\"\\'[:space:]]|$)'"
SSH_CALL = [
    '  $CAFF "$PERL" -e \'alarm shift; exec @ARGV or exit 127\' "$wall" "$SSH" -F /dev/null -T -o ControlPath=none -o BatchMode=yes \\',
    '    -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=40 -o LogLevel=ERROR \\',
    '    -o ProxyJump=none -o ProxyCommand=none -o ForwardAgent=no -o StdinNull=no -o SessionType=default \\',
    '    -o User="$NUSER" -o IdentityFile="$KEY" -o CertificateFile="$CERT" -o IdentitiesOnly=yes "$host" "$rcmd" \\',
    '    < "$script" > "$OUT/$x.out" 2> "$OUT/$x.err"']
STEP_CALL = 'step s "$HOST_L" "$RCMD" "$SNAP" "$WALL"; src=$?'     # rev 1.1 (was `... || exit $?`)
# rev 1.1: the EAV139_LOG hand-off, generated from connect_f0.sh at c63f7f54 (comment-stripped code lines, jq -R)
NEEDLOG_LINE = "          NEEDLOG=1"
LOG_GATE = [
    "if [ -n \"${NEEDLOG:-}\" ]; then",
    "  LOG=${EAV139_LOG-}",
    "  [[ \"$LOG\" == /* ]] && [ -f \"$LOG\" ] && [ ! -L \"$LOG\" ] && [ -w \"$LOG\" ] \\",
    "    || { echo \"REFUSED: EAV139_LOG (the eav139 submission log: an existing writable regular file, not a link) is required for $MODE\"; exit 3; }",
    "fi",
]
LOGJOBS = [
    "logjobs() {",
    "  local f=$1 n=0 bad id s nm",
    "  [ -f \"$f\" ] || { echo \"eav139-log: no step output (no connect was made): nothing to log\"; return 0; }",
    "  bad=$(awk '/^EAV139-LOG/ && !/^EAV139-LOG [0-9]+ [0-9]+ eav139_f0(s_(cpu|gpu)|k_(cpu|gpu)|p_(cpu|gpu)_[0-9][0-9][0-9])$/ {n++} END {print n + 0}' \"$f\") \\",
    "    || { echo \"REFUSED: eav139-log: cannot read the step output: log every submitted job by hand before any connect\"; return 7; }",
    "  [ \"$bad\" = 0 ] || { echo \"REFUSED: eav139-log: $bad malformed EAV139-LOG line(s): log every submitted job by hand before any connect\"; return 7; }",
    "  [ -f \"$LOG\" ] && [ ! -L \"$LOG\" ] && [ -w \"$LOG\" ] \\",
    "    || { echo \"REFUSED: eav139-log: $LOG is no longer a writable regular file: log every submitted job by hand before any connect\"; return 7; }",
    "  while read -r id s nm; do",
    "    awk -v j=\"$id\" -v n=\"$nm\" '($1 \"\") == (j \"\") && $3 == n {f = 1} END {exit !f}' \"$LOG\" && continue",
    "    printf '%s %s %s\\n' \"$id\" \"$s\" \"$nm\" >> \"$LOG\" \\",
    "      || { echo \"REFUSED: job $id is submitted but the log append failed: log it by hand before any connect\"; return 7; }",
    "    n=$((n + 1))",
    "  done < <(awk '/^EAV139-LOG / {print $2, $3, $4}' \"$f\")",
    "  echo \"eav139-log: $n job(s) appended to $LOG\"",
    "}",
]
AFTER_STEP = [
    "step s \"$HOST_L\" \"$RCMD\" \"$SNAP\" \"$WALL\"; src=$?",
    "if [ -n \"${NEEDLOG:-}\" ]; then logjobs \"$OUT/s.out\" || exit 7; fi",
    "[ \"$src\" -eq 0 ] || exit \"$src\"",
]
SNAP_LINES = ['  cat -- "$1" > "$2" || { echo "REFUSED: cannot copy $1"; return 3; }',
              '  s=$(shasum -a 256 "$2") || { echo "REFUSED: cannot hash the snapshot of $1"; return 3; }',
              '  [ "${s%% *}" = "$3" ] || { echo "REFUSED: $1 is ${s%% *}, not the pinned $3"; return 3; }',
              'snapcheck "$SCRIPT" "$SNAP" "$PIN" || exit 3']
# ---- section 4: the login's exact lines
LCONSTS = ["P=/pscratch/sd/j/josephrb", "URL=https://github.com/josephbaileyy/MINERvA-OmniFold",
           "HERE=" + LAU, "GATES=" + GAT, "STAGE=" + STG, "PYL=" + PYL, "J=eav139_f0", "SMOKE_TL=00:15:00",
           "SMOKE_UNIT_KIB=10485760", "TO_K=5; TO_Q=20; TO_SB=60",
           "NAME_RE='^eav139_f0(s_(cpu|gpu)|k_(cpu|gpu)|p_(cpu|gpu)_[0-9]{3})$'"]
L_PW = ["PW=$P/eav139-f0-$MODE-$TS", "DD=$PW/deploy; W=$DD/wrapper"]
L_LOCK = ['  mkdir -- "$P/eav139-f0-submit.lock" \\', "  LOCKD=$P/eav139-f0-submit.lock"]
SLURM = {
    "sbatch": ['  "$PYL" -I -B "$W/$GATES/f0_gates.py" sbatch -- sbatch "${ARGV[@]}" > /dev/null || stop "line $k fails f0_gates.py sbatch"',
               '  c=$(timeout -k "$TO_K" "$TO_SB" sbatch "${ARGV[@]}") || { AMBIG=1; stop "sbatch $name failed or timed out (its job may exist)"; }'],
    "scontrol": ['  sj=$(timeout -k "$TO_K" "$TO_Q" scontrol show job "$1") || stop "scontrol show $1 failed or timed out"',
                 'timeout -k "$TO_K" "$TO_SB" scontrol release "$(IFS=,; echo "${IDS[*]}")" \\'],
    "scancel": ['  if [ "${#all[@]}" -gt 0 ]; then timeout -k "$TO_K" "$TO_Q" scancel "${all[@]}" || rc=1; fi'],
    "squeue": ['    if q=$(timeout -k "$TO_K" "$TO_Q" squeue -u josephrb -h -o \'%i|%j|%T|\' -n "$(IFS=,; echo "${safe[*]}")"); then',
               '    q=$(timeout -k "$TO_K" "$TO_Q" squeue -u josephrb -h -o \'%i|%j|%T|\' -n "$(IFS=,; echo "${safe[*]}")") \\',
               '  sq=$(timeout -k "$TO_K" "$TO_Q" squeue --me -h -o \'%i|%T|%j|\') || stop "squeue failed or timed out ($1)"',
               'sqs=$(timeout -k "$TO_K" "$TO_Q" squeue -j "$(IFS=,; echo "${IDS[*]}")" --start -o \'%i %T %r %S\' 2>&1); sqrc=$?'],
    "sacct": ['sa=$(timeout -k "$TO_K" "$TO_SB" sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"'],
    "srun": [], "salloc": [], "ssh": [],
}
CANCEL_SAFE = ['    if [[ $n =~ $NAME_RE ]]; then safe+=("$n"); else rc=1; fi']
# rev 1.1: the login lines generated from login_f0.sh at c63f7f54 (comment-stripped code lines, jq -R): CANCEL_SAFE's
# two new lines (the id test, then the seen/all line that also prints EAV139-LOG for a found job not in JOBS), the
# fill line, the Features count line, the pool case, the TLS lines, the post-sbatch emit, the jobcheck call, the QW lines
_CANCEL_NEW = [
    "        if [[ $id =~ ^[0-9]+$ ]] && inlist \"$nm\" \"${safe[@]}\"; then",
    "          [ -n \"${seen[$id]}\" ] || { seen[$id]=1; all+=(\"$id\"); inlist \"$id\" \"${JOBS[@]}\" || echo \"EAV139-LOG $id ${TLS:-0} $nm\"; }",
]
CANCEL_SAFE += _CANCEL_NEW
L_FILL = "  fill \"$k\" \"$name\" \"$cls\" \"$pk\" \"${PCOF[$pk]}\" > \"$PW/job/$k.argv\" || stop \"fill line $k (the plan's assertion is above)\""
L_FEATC = "  c=$(awk -v k=\" Features=\" '{n = 0; s = $0; while ((i = index(s, k)) > 0) {n++; s = substr(s, i + 1)}; print n}' <<< \"$kv\") \\"
L_POOL = "case $POOL in cpu|gpu) ACCT=m3246_g; QRE=\"^gpu_$QW\\$\"; FRE='^gpu(&a100)?$' ;; esac"
L_TLS = [
    "[[ $TLW =~ ^([0-9]{2}):([0-5][0-9]):([0-5][0-9])$ ]] || stop \"the time limit [$TLW] is not HH:MM:SS\"",
    "TLS=$(( 10#${BASH_REMATCH[1]} * 3600 + 10#${BASH_REMATCH[2]} * 60 + 10#${BASH_REMATCH[3]} ))",
]
L_EMIT = [
    "  c=${c%%;*}; [[ $c =~ ^[0-9]+$ ]] || { AMBIG=1; stop \"sbatch $name printed [$c]\"; }",
    "  echo \"EAV139-LOG $c $TLS $name\"",
    "  JOBS+=(\"$c\"); IDS+=(\"$c\"); echo \"$c $name\" >> \"$PW/jobids.txt\" || stop \"jobids.txt\"",
]
L_JOBCHECK = "for ((x = 0; x < ${#IDS[@]}; x++)); do jobcheck \"${IDS[$x]}\" \"${JN[$x]}\" \"$ACCT\" gpu; done"
L_QW = [
    "             POOL=$ARG5; TLW=$SMOKE_TL; QW=debug ;;",
    "             POOL=$ARG5; TLW=$SMOKE_TL; QW=debug ;;",
    "             QW=regular ;;",
]
L_PCOF = [
    "  PCOF[$pk]=$pc",
    "  [ -n \"${PCOF[$pk]:-}\" ] || stop \"line $k's group $pk has no bound producer\"",
    "  fill \"$k\" \"$name\" \"$cls\" \"$pk\" \"${PCOF[$pk]}\" > \"$PW/job/$k.argv\" || stop \"fill line $k (the plan's assertion is above)\"",
    "    [ \"${ARGV[$((i + 3))]}\" = \"${PCOF[$pk]}\" ] || stop \"line $k's producer commit is not group $pk's\"",
]
COV2D_LINES = ["cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< \"$sa\") \\",
               '[ -z "$cv" ] || stop "a cov2d job is unended: $cv"']
WRITES = ['trap \'[ -n "$DONE" ] || cancel_all; [ -z "$LOCKD" ] || rmdir -- "$LOCKD" 2>/dev/null\' EXIT',
          '  mkdir -- "$P/eav139-f0-submit.lock" \\',
          'mkdir "$PW" || stop "could not reserve $PW (exists?)"',
          'mkdir "$PW/logs" "$PW/job" || stop "mkdir under $PW"',
          'exec > >(tee -a "$PW/logs/login.log"; echo "$?" > "$PW/logs/tee.rc") 2>&1',
          'PLANH=$(sha256sum < "$PLAN") && PLANH=${PLANH%% *} && [[ $PLANH =~ ^[0-9a-f]{64}$ ]] && chmod 0444 "$PLAN" \\',
          'echo "$CH" > "$PW/census.sha256" && chmod 0444 "$PW/census.json" "$PW/census.sha256" || stop "census.sha256"',
          '  cp "$W/$GATES/$js" "$PW/job/$js" && chmod 0500 "$PW/job/$js" || stop "copy the job script $js"']
# every login code line with a '>' outside its embedded python programs (each write's target is $PW/..., the lock's
# UNRESOLVED, CLOG, the plan, blob_at's "$3" (every caller passes $PW/job/...) or /dev/null; the rest are fd dups and
# message text): pinned exactly
LOGIN_GT = [
    '  echo "$(date -u +%FT%TZ) $*" >> "$LOCKD/UNRESOLVED" || echo "WARNING could not write $LOCKD/UNRESOLVED"',
    '  [ -n "$CLOG" ] && echo "$(date -u +%FT%TZ) $msg" >> "$CLOG"',
    '    [ -n "$CLOG" ] && echo "$(date -u +%FT%TZ) $msg" >> "$CLOG"; echo "$msg"',
    'trap \'trap "" PIPE; exec >> "${CLOG:-/dev/null}" 2>&1; echo "SIGPIPE: the console is gone; the rest is here"',
    'trap \'[ -n "$DONE" ] || cancel_all; [ -z "$LOCKD" ] || rmdir -- "$LOCKD" 2>/dev/null\' EXIT',
    '  postfetch) [ "$#" -eq 2 ] || { echo "STOP usage: <M> postfetch"; exit 2; } ;;',
    '             [ "$#" -eq 5 ] || { echo "STOP usage: <M> $MODE <bank verdict REPOPATH:SHA> <EXEMPT> <POOL | PARAMS REPOPATH:SHA>"; exit 2; }',
    '                 || { echo "STOP the params are not <a committed docs/orchestration/state path>:<sha256>"; exit 2; }',
    '               || { echo "STOP the bank verdict is not <a committed docs/orchestration/state path>:<sha256>"; exit 2; }',
    '      || stop "squeue printed a row that is not <id>|<state>|<name>| ($1): [$row]"',
    'exec 3>&1',
    'exec > >(tee -a "$PW/logs/login.log"; echo "$?" > "$PW/logs/tee.rc") 2>&1',
    '  exec 1>&3 2>&3',
    '  echo "$1" >> "$PW/logs/login.log" || echo "WARNING login.log append failed (this output is the receipt)"',
    '  git -C "$W" cat-file blob "$1:$2" > "$3"',
    'cat > "$PW/bound.sha256" <<\'SUMS\'',
    '  smoke)     "$PYL" -I -B "$W/$GATES/f0_gates.py" smoke --table "$T" --expect-table-sha256 "$TH" > "$PLAN" || stop "f0_gates.py smoke"',
    '  packsmoke) "$PYL" -I -B "$W/$GATES/f0_gates.py" packsmoke --table "$T" --expect-table-sha256 "$TH" --pool "$ARG5" > "$PLAN" \\',
    '\'\' "$PW/job/smoke-verdict.json") || stop "the smoke verdict\'s fetch is not <commit>:<docs/orchestration/state path>"',
    '               --smoke-verdict "$PW/job/smoke-verdict.json" --smoke-fetch "$PW/job/smoke-fetch.out" > "$PLAN" \\',
    'echo "$CH" > "$PW/census.sha256" && chmod 0444 "$PW/census.json" "$PW/census.sha256" || stop "census.sha256"',
    'ir=$(timeout -k "$TO_K" "$TO_SB" iris 2>&1) || stop "iris failed or timed out"',
    'q=$(timeout -k "$TO_K" "$TO_SB" lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed or timed out"',
    L_FILL,                                                     # rev 1.1: fill takes the group (was ${PCOF[$cls]})
    '  "$PYL" -I -B "$W/$GATES/f0_gates.py" sbatch -- sbatch "${ARGV[@]}" > /dev/null || stop "line $k fails f0_gates.py sbatch"',
    '  printf \'%s\\n\' "${ARGV[*]}" >> "$PW/logs/sbatch-lines.txt" || stop "sbatch-lines.txt"',
    '    c=$(awk -v k=" $f=" \'{n = 0; s = $0; while ((i = index(s, k)) > 0) {n++; s = substr(s, i + 1)}; print n}\' <<< "$kv") \\',
    L_FEATC,                                                    # rev 1.1: jobcheck counts Features (now gated)
    '  echo "$(date -u +%FT%TZ) intent $name" >> "$PW/logs/submit-journal.txt" || stop "submit-journal.txt"',
    '  JOBS+=("$c"); IDS+=("$c"); echo "$c $name" >> "$PW/jobids.txt" || stop "jobids.txt"',
    '  echo "$(date -u +%FT%TZ) held $c $name" >> "$PW/logs/submit-journal.txt" || stop "submit-journal.txt"',
    'echo "$(date -u +%FT%TZ) released ${#IDS[@]}" >> "$PW/logs/submit-journal.txt" || stop "submit-journal.txt"',
    'sqs=$(timeout -k "$TO_K" "$TO_Q" squeue -j "$(IFS=,; echo "${IDS[*]}")" --start -o \'%i %T %r %S\' 2>&1); sqrc=$?',
]
BLOB_CALLS = ['             blob "$PF" "$PW/job/params.json" || stop "the params $PF are not a regular file committed at M"',
              '             blob "$sv" "$PW/job/smoke-verdict.json" || stop "the smoke verdict $sv is not a regular file committed at M"',
              '             blob_at "$FC" "$FP" "$PW/job/smoke-fetch.out" || stop "the smoke verdict\'s fetch $FP is not a regular file committed at $FC"',
              'blob "$BV" "$PW/job/bank-verdict.txt" || stop "the bank verdict $BV is not a regular file committed at M"']
GIT_LINES = ['  t=$(git -C "$W" ls-tree "$1" -- "$2") || return 1',
             '  git -C "$W" cat-file blob "$1:$2" > "$3"',
             'git clone --quiet "$URL" "$W" && git -C "$W" checkout --quiet --detach "$M" || stop clone',
             'st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"',
             '             git -C "$W" merge-base --is-ancestor "$FC" "$M" || stop "the smoke verdict\'s fetch commit $FC is not an ancestor of M"',
             '  if [ ! -e "$PROD" ]; then git -C "$W" worktree add --quiet --detach "$PROD" "$pc" || stop "worktree $pc"; fi',
             '  st=$(git -C "$PROD" status --porcelain) || stop "git status $pc"; h=$(git -C "$PROD" rev-parse HEAD) || stop "git rev-parse $pc"']
PYENV_LINE = "for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE; do"
MODE_CASES = ['  postfetch) [ "$#" -eq 2 ] || { echo "STOP usage: <M> postfetch"; exit 2; } ;;',
              '  smoke|packsmoke|submit)',
              '  *) echo "STOP mode must be postfetch, smoke, packsmoke or submit"; exit 2 ;;']
FENCE_EARLY = '  [ "$MODE" != postfetch ] || return 0'
# ---- section 5
GATES_WRITES = ["    os.mkdir(out, 0o750)", '    with open(man, "x", encoding="utf-8") as fh:',
                '            with open(a.out, "x", encoding="utf-8") as fh:']
MEMBER_PY = "PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
MEMBER_USAGE = '[ "$#" -eq 5 ] || stop "takes exactly <PW> <M> <producer commit> <member> <cpu|gpu>"'
MEMBER_CONSTRAINT = ('echo "constraints env=[${SLURM_JOB_CONSTRAINTS:-}] scontrol=[$(scontrol show job "$SLURM_JOB_ID" 2>/dev/null '
                     '| grep -oE \'Features=[^ ]*\')]"')
MEMBER_REDIR = ['SLOG=$PW/logs/env-$POOL-${SLURM_JOB_ID:-x}.log', ': > "$SLOG" || stop "cannot write the setup log $SLOG"',
                'source "$W/setup_salloc_env.sh" > "$SLOG" 2>&1 || stop "environment did not activate (the setup script returned $?)"']
# rev 1.1: f0_gates.py at M (DIR-RULING-F0-CPU-LEG-POOL-1217): both smoke legs' account and node, the only node/account
# an F0 line may carry, and the smoke line's head (-q debug: the CLI form for GPU debug); generated from c63f7f54 (jq -R)
GATES_SMOKE = [
    "POOLS = {\"cpu\": \"m3246_g\", \"gpu\": \"m3246_g\"}   # each smoke leg's account: both legs on GPU nodes (ruling above)",
    "NODE = {\"cpu\": \"gpu\", \"gpu\": \"gpu\"}            # each leg's -C (DIR-RULING-F0-CPU-LEG-POOL-1217)",
    "NODE_ACCOUNT = {\"gpu\": \"m3246_g\"}               # the only constraint an F0 sbatch line may carry, and its account",
    "        a = [\"sbatch\", \"--parsable\", \"--hold\", \"-A\", POOLS[pool], \"-C\", NODE[pool], \"-q\", \"debug\", \"-t\", SMOKE_TL,",
    "             \"-N\", \"1\", \"--exclusive\", \"--no-requeue\", \"--gpus-per-node=4\", \"-J\", f\"eav139_f0s_{pool}\",",
]
# rev 1.2: the login's packsmoke lines, generated from login_f0.sh at 3a2ecdca (code lines; each exactly once)
L_PACK = [
    "    smoke) [ \"$name\" = \"${J}s_$POOL\" ] ;; packsmoke) [ \"$name\" = \"${J}k_$POOL\" ] ;; submit) [[ $name == \"${J}p_${POOL}_\"* ]] ;;",
    "    elif mode == \"packsmoke\":",
    "        jobs = [{\"name\": lj[\"name\"], \"class\": \"f0r4\", \"pkey\": lj[\"pkey\"], \"argv\": lj[\"line\"], \"members\": lj[\"members\"]}]",
    "        if a[i] == \"{PW}/job/sbatch_f0_pack.sh\":",
    "            assert t[3:] == [p] + ms, f\"{n}: the pack arguments are not the plan pool and members\"",
    "for js in sbatch_f0_member.sh sbatch_f0_pack.sh; do",
]
# rev 1.2: sbatch_f0_pack.sh at M: the pack bound (kmax), packcheck before any child, the status dir under PW
PACK_LINES = [
    "case \"$POOL\" in cpu) kmax=4 ;; gpu) kmax=2 ;; *) kmax=0 ;; esac",
    "python3 -I -B \"$W/$PKG/f0_gates.py\" packcheck --table \"$T\" --expect-table-sha256 \"$TH\" --pool \"$POOL\" \\",
    "ST=$PW/status",
]
# its one srun line (f0_gates.SRUN; each member's job step)
PACK_SRUN = [
    "  ( srun --exact -n1 -c 32 --mem 56G --gres=none python3 -I -B \"$W/$PKG/f0_gates.py\" job --table \"$T\" \\",
]
# its one mv (the member status file, whole or not at all)
PACK_MV = [
    "      && mv -- \"$ST/.member-$POOL-$NAME.rc.tmp\" \"$ST/member-$POOL-$NAME.rc\" \\",
]
# its one mkdir (the status dir)
PACK_MKDIR = [
    "mkdir -p \"$ST\" || stop \"mkdir $ST\"",
]
# its lines with '>' (generated; exactly these, in order)
PACK_GT = [
    "[ \"$n\" -ge 1 ] && [ \"$n\" -le \"$kmax\" ] || stop \"takes <PW> <M> <producer commit> <cpu|gpu> and 1..$kmax members, not $n\"",
    "echo \"constraints env=[${SLURM_JOB_CONSTRAINTS:-}] scontrol=[$(scontrol show job \"$SLURM_JOB_ID\" 2>/dev/null | grep -oE 'Features=[^ ]*')]\"",
    ": > \"$SLOG\" || stop \"cannot write the setup log $SLOG\"",
    "source \"$W/setup_salloc_env.sh\" > \"$SLOG\" 2>&1 || stop \"environment did not activate (the setup script returned $?)\"",
    "      --pool \"$POOL\" --pw \"$PW\" --wrapper-root \"$W\" --producer \"$PROD\" --in-step > \"$PW/logs/member-$POOL-$NAME.log\" 2>&1",
    "    printf 'rc=%s end=%s\\n' \"$r\" \"$(date -u +%FT%TZ)\" > \"$ST/.member-$POOL-$NAME.rc.tmp\" \\",
    "  st=$(cat \"$ST/member-$POOL-$NAME.rc\" 2>/dev/null) && [[ $st =~ ^rc=0\\ end=[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] \\",
]
# rev 1.2: f0_gates.py at M: the packed smoke's lines (packsmoke_lines: PACK_MAX[gpu] members from the smoke member by name, -C gpu -q debug, --gpus-per-node=4, -J eav139_f0k_<pool>, sbatch_f0_pack.sh)
GATES_PACK = [
    "PACK_MAX = {\"cpu\": 4, \"gpu\": 2}         # 32-core members (SRUN -c 32) on a 128-core CPU node or a 64-core GPU node",
    "    chunk = (names[i:] + names[:i])[:PACK_MAX[pool]]",
    "    j = f\"eav139_f0k_{pool}\"",
    "    a = [\"sbatch\", \"--parsable\", \"--hold\", \"-A\", POOLS[pool], \"-C\", pool, \"-q\", \"debug\", \"-t\", SMOKE_TL, \"-N\", \"1\",",
    "         \"--exclusive\", \"--no-requeue\", *([\"--gpus-per-node=4\"] if pool == \"gpu\" else []), \"-J\", j,",
    "         \"-o\", \"{PW}/logs/%x_%j.out\", \"{PW}/job/sbatch_f0_pack.sh\", \"{PW}\", \"{M}\", \"{PRODUCER_COMMIT}\", pool, *chunk]",
]
# rev 1.3: the login's submit lines, generated from login_f0.sh at 3a2ecdca (sed -n + jq -R; each exactly once among its code
# lines): the PARAMS blob, the production call, PLANPY's submit branch (every member exactly once; need_kib and node_h_exact
# from the plan, i.e. PARAMS), norm's need (PARAMS' need_kib, not SMOKE_UNIT_KIB) and node-h check, TLW from the plan, the
# headroom gate, the per-line producer-commit block
L_SUBMIT = [
    "  submit)    PF=${ARG5%%:*}; PFH=${ARG5##*:}",
    "             blob \"$PF\" \"$PW/job/params.json\" || stop \"the params $PF are not a regular file committed at M\"",
    "             \"$PYL\" -I -B \"$W/$GATES/f0_gates.py\" production --table \"$T\" --expect-table-sha256 \"$TH\" \\",
    "               --params \"$PW/job/params.json\" --expect-params-sha256 \"$PFH\" \\",
    "               --smoke-verdict \"$PW/job/smoke-verdict.json\" --smoke-fetch \"$PW/job/smoke-fetch.out\" > \"$PLAN\" \\",   # rev 1.3.1 (DIR-OK-F0-FENCE-R13 gap): the smoke-verdict/fetch args submit_plan mirrors
    "             git -C \"$W\" merge-base --is-ancestor \"$FC\" \"$M\" || stop \"the smoke verdict's fetch commit $FC is not an ancestor of M\"",   # rev 1.3.1: the fetch-commit ancestry check submit_plan mirrors
    "               || stop \"f0_gates.py production (its REFUSED line is above)\"",
    "        assert mode == \"submit\", mode",
    "        jobs = [{\"name\": x[\"name\"], \"class\": x[\"class\"], \"pkey\": x[\"pkey\"], \"argv\": x[\"argv\"], \"members\": x[\"members\"]}",
    "                for x in lj[\"lines\"]]",
    "        meta = {\"tl\": lj[\"time_limit\"], \"need_kib\": lj[\"need_kib\"], \"node_h_exact\": lj[\"node_h_exact\"]}",
    "        assert sorted(m for j in jobs for m in j[\"members\"]) == sorted(tm), \"the plan does not run every table member exactly once\"",
    "    need = int(unit) * (1 + len(jobs[0][\"members\"])) if mode != \"submit\" else meta[\"need_kib\"]",
    "    if mode == \"submit\":",
    "        assert meta[\"node_h_exact\"] == f\"{secs}/3600\", (meta[\"node_h_exact\"], secs)",
    "[ \"$MODE\" = submit ] && TLW=$TLR",
    "[ \"$head\" -ge \"$NEED_KIB\" ] || stop \"pscratch headroom $head KiB is under $NEED_KIB\"",
    "  if [ \"$MODE\" = submit ]; then",
]
# rev 1.3: f0_gates.py at M: production (PROD_NAME, PARAMS gpu only, need_kib from PARAMS, the line per job: its name, its
# script by pack, its -q regular head) and PARAMS' exact field set; generated (sed -n + jq -R), each exactly once
GATES_PROD = [
    "PROD_NAME = re.compile(r\"eav139_f0p_(cpu|gpu)_[0-9]{3}\")",
    "    need(set(p) == {\"schema\", \"pool\", \"pack\", \"time_limit\", \"need_kib\", \"smoke_verdict\", \"smoke_verdict_sha256\"},",
    "    need(pool == \"gpu\", f\"pool {pool!r}: PARAMS may not select CPU nodes (DIR-RULING-F0-CPU-LEG-POOL-1217)\")",
    "    need(type(k) is int and 1 <= k <= PACK_MAX[pool], f\"pack {k!r} is not 1..{PACK_MAX[pool]} for {pool}\")",
    "    need(type(p[\"need_kib\"]) is int and p[\"need_kib\"] > 0, f\"need_kib {p['need_kib']!r} is not a positive int\")",
    "                j = f\"eav139_f0p_{pool}_{len(lines):03d}\"",
    "                script = ([\"{PW}/job/sbatch_f0_member.sh\", \"{PW}\", \"{M}\", pc, chunk[0], pool] if k == 1 else",
    "                          [\"{PW}/job/sbatch_f0_pack.sh\", \"{PW}\", \"{M}\", pc, pool, *chunk])",
    "                a = [\"sbatch\", \"--parsable\", \"--hold\", \"-A\", POOLS[pool], \"-C\", pool, \"-q\", \"regular\", \"-t\", tl,",
    "                     \"-N\", \"1\", \"--exclusive\", \"--no-requeue\", *([\"--gpus-per-node=4\"] if pool == \"gpu\" else []),",
    "                     \"-J\", j, \"-o\", \"{PW}/logs/%x_%j.out\", *script]",
    "            \"need_kib\": params[\"need_kib\"],",
]
# ---- section 7: atime-named file -> exactly the F0 token labels it may name (a director ruling each); none at rev 1
# rev 1.1.1 (NAMED only): smoke reads the six in-place/opened tokens IP1..IP6 (the sorted in-place list of the table at M);
# postfetch reads only ROOT, so none of these names a postfetch token and postfetch keeps NAMED empty (no stale gates).
# DIR-RULING-F0SMOKE-NAMED-20261217: the two REF-G1 atime records -> exactly (IP1,).
# DIR-RULING-F0SMOKE-NAMED-B-1218: the four fdbias-v2 amendA a0n atime records (closed records) -> exactly (IP3, IP4, IP5, IP6).
# Keys taken from the r1.1 smoke trial gate lines (trials-20261218T132130Z/f0-smoke.txt), each a blob at 3a2ecdca.
NAMED = {
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ref-g1/atime/atime_groups.txt": ("IP1",),
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ref-g1/atime/stat-all-20261105T154245Z.txt": ("IP1",),
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/cov-run-2/fetch/OUT-fetch/out/atime.json": ("IP3", "IP4", "IP5", "IP6"),
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/cov-run-2/submit/OUT-submit/atime.txt": ("IP3", "IP4", "IP5", "IP6"),
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/job-run-1/fetch/OUT-fetch/out/atime.json": ("IP3", "IP4", "IP5", "IP6"),
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/job-run-1/submit/OUT-submit/atime.txt": ("IP3", "IP4", "IP5", "IP6"),
} if MODE in JOBMODES else {}     # rev 1.2: packsmoke reads the smoke's tokens; rev 1.3: submit too (the same set, unchanged)
# ---- section 9: live-job maps (fence_t0 rev 1.5's four, same commits and dirs)
MAPS = [
    ("RERUN", r"ensll5d_rerun_(first|main|repeat)", "7301ac57cea3cf137440b334c83d7453fadbb839", [E + "ll5d-launch-20261209"]),
    ("SETNEW", r"ensll5d_new_(first|main|repeat)", "3a564cc69d13c41869f7bcc685fc3d1c3c41da0d", [E + "ll5d-launch-20261209"]),   # rev 1.3.2 (DIR-RULING-LL5D-SETNEW-ORDER-1218): ens-build LL5D set-new production may overlap F0 production; RERUN semantics
    ("ARRAYSA", r"ensarra(dbg|_(first|main|rep))_[a-z0-9]{3}", "4f5e7267caa2aaef68fda991a94832ee77c5d12d",
     [E + "arrays-a-20261210", E + "pilot-c-20261209"]),
    ("REBIND", r"ensrbd_lat", "9c6d41d925a720be222ed22503e3ec1559b7f700", [E + "laterals139-rebind-20261215"]),
    ("FINALP", r"enspilotf(sp|o)_(main|repeat)", "9c6d41d925a720be222ed22503e3ec1559b7f700",
     [E + "final-members-20261210", E + "pilot-c-20261209"]),
]
WTOK = ["eav139-f0-", "eav139_f0"]       # F0 write tokens: a mapped package naming one STOPs
TESTPFX = ("test_", "mutants_", "plants_")
# the fleet render: constants verbatim from fence_t0 rev 1.5 (= fence_f1copy rev 1)
FP = "docs/orchestration/fleet-power"
PORT_SHA = "acc58daa4a6b8a8bdd72200d3b33f0e9664e3573433e020921a0639c621977cb"
POWER_SHA = "80966cfabac077300511384c3e11ea66407fcdbf87aab46c83560d7337c3c1e4"
PORT_BEGIN = "# >>> fleet portability: rendered from %s/portable.sh sha256 %s; do not hand-edit\n" % (FP, PORT_SHA)
PORT_END = "# <<< fleet portability\n"
POWER_BEGIN = "# >>> fleet power predicate: rendered from %s/power_linux.sh sha256 %s; do not hand-edit\n" % (FP, POWER_SHA)
POWER_HEAD = 'pp_os=$(/usr/bin/uname -s) || pp_os=\ncase "$pp_os" in\nDarwin)\n'
POWER_MID = ";;\nLinux)\nPP_REPO=$HERE\n"
POWER_TAIL = ';;\n*) echo "REFUSED: power: unsupported OS"; exit 3 ;;\nesac\n# <<< fleet power predicate\n'
LOCK_MAP = '[ "$LOCK" = /Users/josephbailey/.cov2d/window.lock ] && LOCK=%s' % os.path.expanduser("~/.cov2d/window.lock")
GUARD_LOCK = "/home/agent/.cov2d/window.lock"
PF_SITES = ['    st=$(pf_stat_mp "$cur") || { echo "$cur"; return 1; }',
            '  e=$(pf_epoch "$end") && now=$(date -u +%s) || { echo -1; return; }']

gates = []
notes = []


def gate(m):
    gates.append(m)
    print("GATE: " + m)


def note(m):
    notes.append(m)
    print("NOTE: " + m)


def git(*a):
    return subprocess.run(["git", "-C", REPO, *a], capture_output=True, check=True).stdout


def show(p, commit=None):
    return git("show", "%s:%s" % (commit or C, p))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read_local(p):
    with open(p, "rb") as f:
        return f.read()


under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")


def rel(plist, cand):
    h = []
    for r in cand:
        for q in plist:
            if r == q:
                h.append(("EQUAL", r, q))
            elif under(r, q):
                h.append(("UNDER-PROTECTED", r, q))
            elif under(q, r):
                h.append(("PROTECTED-UNDER", r, q))
    return h


def kinds(hh):
    k = {}
    for x in hh:
        k[x[0]] = k.get(x[0], 0) + 1
    return k


def onmain(commit):
    return subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", commit, "origin/main"]).returncode == 0


def strip_c(l):
    """l without a trailing shell comment (a # outside quotes, at the start or after whitespace)"""
    q = None
    for i, ch in enumerate(l):
        if q:
            q = None if ch == q else q
        elif ch in "'\"":
            q = ch
        elif ch == "#" and (i == 0 or l[i - 1] in " \t"):
            return l[:i].rstrip()
    return l


def code_lines(text):
    """non-comment lines without trailing comments, with the login's SUMS heredoc rows dropped"""
    out, skip = [], False
    for l in map(strip_c, text.splitlines()):
        if skip:
            skip = l != "SUMS"
            continue
        if l == "cat > \"$PW/bound.sha256\" <<'SUMS'":
            out.append(l)
            skip = True
            continue
        if l.strip():
            out.append(l)
    return out


def names(x, t):
    """t names x: x not followed by a path-name character, nor by a period that continues a name"""
    return re.search(re.escape(x) + r"(?![A-Za-z0-9_+-])(?!\.[A-Za-z0-9_])", t) is not None


def word(w, s):
    """w as a command word, outside double-quoted strings (messages)"""
    return re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(w), re.sub(r'"[^"]*"', '""', s)) is not None


def lits(text):
    return sorted(set(re.findall(r"/(?:global|pscratch)/[^\s\"'`)<>|;,]*", text)))


PIECE = re.compile(r"[=,:;\s'\"]+")    # f0_gates.PIECE


def gt_lines(lines):
    """the comment-stripped lines that hold a '>', outside the embedded python programs ('import ... up to the line
    with the program's closing quote; that line's text after the quote is kept)"""
    out, inpy = [], False
    for l in lines:
        if inpy:
            if "'" not in l:
                continue
            l, inpy = "''" + l.split("'", 1)[1], False
        elif "'import " in l and l.count("'") == 1:
            l, inpy = l.split("'import ", 1)[0] + "''", True
        if ">" in l:
            out.append(l)
    return out


# rev 1.3: submit. The production line's head (f0_gates.production_lines at M; GATES_PROD pins its source lines)
SUBMIT_HEAD = lambda tl, name: ["sbatch", "--parsable", "--hold", "-A", "m3246_g", "-C", POOL, "-q", "regular", "-t", tl,
                                "-N", "1", "--exclusive", "--no-requeue", "--gpus-per-node=4", "-J", name,
                                "-o", "{PW}/logs/%x_%j.out"]
SUBMIT_PLAN_KEYS = {"pool", "pack", "time_limit", "jobs", "members", "need_kib", "node_h_max", "node_h_exact", "lines"}
PYENV = {"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"], "LC_ALL": "C"}


def check_plan(pl, table, tpc, prm):
    """rev 1.3: f0_gates.py production's plan against the table, PARAMS and the GO: a list of problems (counts and
    names of this package only, never a path). Nothing of its shape is hard-coded but the pool and the line head."""
    if not isinstance(pl, dict) or set(pl) != SUBMIT_PLAN_KEYS:
        return ["the plan is not production's record (its keys)"]
    bad = []
    tm = {m_["name"]: m_ for m_ in table["members"]}
    lines = pl["lines"] if isinstance(pl["lines"], list) else []
    for k_ in ("pool", "pack", "time_limit", "need_kib"):     # need_kib is PARAMS' (eav139: never the SMOKE_UNIT formula)
        if pl.get(k_) != prm.get(k_):
            bad.append("%s %r is not PARAMS' %r" % (k_, pl.get(k_), prm.get(k_)))
    if pl.get("pool") != POOL:
        bad.append("pool %r is not %s" % (pl.get("pool"), POOL))
    tl = pl.get("time_limit") if isinstance(pl.get("time_limit"), str) else ""
    m_tl = re.fullmatch(r"([0-9]{2}):([0-5][0-9]):00", tl)
    tls = (int(m_tl.group(1)) * 3600 + int(m_tl.group(2)) * 60) if m_tl else 0
    if not tls:
        bad.append("time limit %r is not a positive whole number of minutes" % tl)
    if pl.get("jobs") != len(lines) or not lines or len(lines) > 999:
        bad.append("jobs %r is not its %d lines (1..999)" % (pl.get("jobs"), len(lines)))
    if pl.get("members") != len(tm):
        bad.append("members %r is not the table's %d" % (pl.get("members"), len(tm)))
    if tls and pl.get("node_h_exact") != "%d/3600" % (len(lines) * tls):
        bad.append("node_h_exact %r is not %d jobs x %s" % (pl.get("node_h_exact"), len(lines), tl))
    if SUBMIT_NODE_H is None:
        bad.append("the GO's node-h pin SUBMIT_NODE_H is not set (the plan's node_h_exact is %r)" % pl.get("node_h_exact"))
    elif pl.get("node_h_exact") != SUBMIT_NODE_H:
        bad.append("node_h_exact %r is not the GO's %r" % (pl.get("node_h_exact"), SUBMIT_NODE_H))
    k = pl.get("pack")
    cov, nbad = [], 0
    for i_, ln in enumerate(lines):
        try:
            nm, ms, a, pk = ln["name"], ln["members"], ln["argv"], ln["pkey"]
            ok = (set(ln) == {"name", "class", "pkey", "members", "argv"} and nm == "eav139_f0p_%s_%03d" % (POOL, i_)
                  and isinstance(ms, list) and 1 <= len(ms) <= (k if type(k) is int else 0) and len(set(ms)) == len(ms)
                  and all(m in tm and tm[m].get("class") == ln["class"] and tm[m].get("pkey") == pk for m in ms)
                  and isinstance(tpc, dict) and isinstance(tpc.get(pk), str)
                  and a == SUBMIT_HEAD(tl, nm) + (["{PW}/job/sbatch_f0_member.sh", "{PW}", "{M}", tpc[pk], ms[0], POOL]
                                                  if k == 1 else ["{PW}/job/sbatch_f0_pack.sh", "{PW}", "{M}", tpc[pk], POOL, *ms]))
        except (KeyError, TypeError, IndexError):
            ok = False
        if ok:
            cov += ms
        else:
            nbad += 1
    if nbad:
        bad.append("%d of %d lines are not: name eav139_f0p_%s_NNN in order, one group's members (1..pack), the -q regular "
                   "head, the script by pack with its group's commit" % (nbad, len(lines), POOL))
    if sorted(cov) != sorted(tm):
        bad.append("the lines do not run every table member exactly once (%d run, %d members)" % (len(cov), len(tm)))
    return bad


def submit_plan(wt, table, tpc):
    """rev 1.3: the plan the login gets in submit, made as the login makes it: the GO's PARAMS (a blob at M, its sha the
    GO's), its smoke verdict (a blob at M, the sha PARAMS names), the verdict's fetch (a blob at its own commit, an
    ancestor of M on origin/main), then f0_gates.py production at C (the bound blob, = M). Fails closed: a GO pin not
    set, a blob not there or a refusal STOPs submit by name; the plan is returned only if check_plan finds nothing."""
    if SUBMIT_PARAMS is None:
        gate("1. submit: the GO's PARAMS pin (SUBMIT_PARAMS) is not set: no committed f0-step4-params/2 at M %s "
             "(re-pin at M' and re-trial)" % M[:8])
        if SUBMIT_NODE_H is None:
            gate("1. submit: the GO's node-h pin (SUBMIT_NODE_H) is not set (re-pin at M' from the GO)")
        return None
    pf, pfh = SUBMIT_PARAMS
    try:
        pb = show(pf, M)
    except subprocess.CalledProcessError:
        pb = None
    if pb is None or sha(pb) != pfh:
        gate("1. submit: PARAMS %s is not a blob at M with the GO's sha %s" % (os.path.basename(pf), pfh[:8]))
        return None
    try:
        prm = json.loads(pb)
        sv, svh = prm["smoke_verdict"], prm["smoke_verdict_sha256"]
        vb = show(sv, M)
        fc, fp = json.loads(vb)["fetch"].split(":", 1)
    except (subprocess.CalledProcessError, ValueError, KeyError, TypeError, AttributeError):
        gate("1. submit: PARAMS' smoke verdict, or the verdict's fetch reference, cannot be read at M")
        return None
    if sha(vb) != svh:
        gate("1. submit: the smoke verdict at M is not the sha PARAMS names (%s)" % str(svh)[:8])
        return None
    if not re.fullmatch(r"[0-9a-f]{40}", fc) \
            or subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", fc, M], capture_output=True).returncode != 0 \
            or not onmain(fc):
        gate("1. submit: the smoke verdict's fetch commit %s is not an ancestor of M on origin/main" % fc[:8])
        return None
    try:
        fb = show(fp, fc)
    except subprocess.CalledProcessError:
        gate("1. submit: the smoke verdict's fetch is not a blob at its commit %s" % fc[:8])
        return None
    d_ = os.path.dirname(wt)
    fpath = {}
    for nm, b_ in (("params.json", pb), ("smoke-verdict.json", vb), ("smoke-fetch.out", fb)):
        fpath[nm] = os.path.join(d_, nm)
        with open(fpath[nm], "xb") as fh:
            fh.write(b_)
    r = subprocess.run([PYGEN, "-I", "-B", os.path.join(wt, GATES_PY), "production", "--table", os.path.join(wt, TABLE),
                        "--expect-table-sha256", TABLE_SHA, "--params", fpath["params.json"], "--expect-params-sha256", pfh,
                        "--smoke-verdict", fpath["smoke-verdict.json"], "--smoke-fetch", fpath["smoke-fetch.out"]],
                       capture_output=True, text=True, cwd=wt, timeout=120, env=PYENV)
    try:
        pl = json.loads(r.stdout) if r.returncode == 0 else None
    except ValueError:
        pl = None
    if pl is None:
        last = ((r.stdout + r.stderr).strip().splitlines() or [""])[-1]
        gate("1. submit: f0_gates.py production at C refused: rc %d [%s]" % (
            r.returncode, last[:120] if "/" not in last else "its message names a path: not printed (count-only)"))
        return None
    bad = check_plan(pl, table, tpc, prm)
    for b_ in bad:
        gate("1. submit plan: " + b_)
    if bad:
        return None
    print("1. submit plan (f0_gates.py production at C; PARAMS %s %s): pool %s, pack %d, %d jobs, %d members, time limit %s, "
          "node-h %s (= the GO's), need_kib %d (PARAMS')" % (os.path.basename(pf), pfh[:8], pl["pool"], pl["pack"], pl["jobs"],
                                                            pl["members"], pl["time_limit"], pl["node_h_exact"], pl["need_kib"]))
    return pl


def body():
    # ---------------- 0. C and M on origin/main; the 36
    git("cat-file", "-e", C + "^{commit}")
    git("cat-file", "-e", M + "^{commit}")
    om = onmain(C)
    if not om:
        if TRIAL:
            print("TRIAL: C %s is not on origin/main (a trial)" % C)
        else:
            gate("C %s is not on origin/main" % C)
    if not onmain(M):
        gate("M %s is not on origin/main" % M)
    if subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", M, C]).returncode != 0:
        gate("M %s is not an ancestor of C" % M)
    raw = read_local(PROT_FILE)
    prot = [l.strip() for l in raw.decode().splitlines() if l.strip()]
    if sha(raw) != PROT_SHA or len(prot) != 36 or len(set(prot)) != 36:
        gate("the 36 file does not hold 36 distinct paths at sha %s… (%s, %d lines)" % (PROT_SHA[:16], sha(raw)[:16], len(prot)))
        return
    print("C %s | M %s | mode %s | trial %s | C on origin/main %s | prot.txt %s (36)" % (C, M, MODE, TRIAL, om, sha(raw)[:16]))

    # ---------------- 1. pins
    cb, lb, fb = show(CON), show(LOG), show(FET)
    con, login = cb.decode(), lb.decode()
    for nm, b, want in (("connect", cb, CON_SHA), ("login", lb, LOG_SHA), ("fetch", fb, FET_SHA),
                        ("f0_gates.py at M", show(GATES_PY, M), GATES_SHA), ("sbatch_f0_member.sh at M", show(MEMBER, M), MEMBER_SHA),
                        ("sbatch_f0_pack.sh at M", show(PACK, M), PACK_SHA), ("f0-members.json at M", show(TABLE, M), TABLE_SHA),
                        ("tables/SHA256SUMS at M", show(SUMSF, M), SUMS_SHA), ("f0-producers.json at M", show(PRODUCERS, M), PRODUCERS_SHA)):
        if sha(b) != want:
            gate("1. %s is %s, not the GO's %s" % (nm, sha(b), want))
    if re.findall(r"^SL_SHA=(\S*)$", con, re.M) != [sha(lb)] or re.findall(r"^SF_SHA=(\S*)$", con, re.M) != [sha(fb)]:
        gate("1. connect's SL_SHA/SF_SHA are not login's/fetch's shas")
    moved_l = [f for f in (CON, LOG, FET, FILL) if show(f) != show(f, M)]
    if moved_l:
        gate("1. launch files differ between C and M: %s" % [os.path.basename(f) for f in moved_l])
    # fill_f0_launch_pins.bound_files() at M, recomputed here (its --check at C runs below)
    tree_m = git("ls-tree", "-r", "--name-only", M).decode().splitlines()
    wrappers = sorted(f for f in tree_m if re.fullmatch(r"nd-unfolding/ensemble/[^/]+\.py", f)
                      and not os.path.basename(f).startswith("test_"))
    bound = sorted({*["%s/%s" % (GAT, f) for f in ("f0_gates.py", "sbatch_f0_member.sh", "sbatch_f0_pack.sh",
                                                   "tables/SHA256SUMS", "tables/f0-members.json", "tables/f0-reads.tsv",
                                                   "tables/delete-receipt-1123db85.tsv")],
                    READSET, PROT_PKG, *wrappers, "setup_salloc_env.sh"})
    want_sums = "".join("%s  %s\n" % (sha(show(f, M)), f) for f in bound)
    bh = "cat > \"$PW/bound.sha256\" <<'SUMS'\n"
    a = login.find(bh)
    z = login.find("SUMS\n# --- end BOUND\n")
    got = login[a + len(bh):z] if a >= 0 and z > a and login.count(bh) == 1 else None
    if got != want_sums:
        gate("1. login's BOUND block is not fill_f0_launch_pins's %d bound files' blobs at M in order" % len(bound))
    moved = [f for f in bound if show(f) != show(f, M)]
    if moved:
        gate("1. %d bound files differ between C and M (the launcher's blinding scan hashes C): %s" % (len(moved), moved[:4]))
    if show(PROT_PKG, M) != raw:
        gate("1. the package's bound prot.txt at M is not byte-equal to cov2d's 36 file")
    print("1. connect %s login %s fetch %s gates %s member %s: GO shas %s; BOUND = %d files at M %s; same at C %s; prot.txt = the 36 %s"
          % (sha(cb)[:8], sha(lb)[:8], sha(fb)[:8], sha(show(GATES_PY, M))[:8], sha(show(MEMBER, M))[:8],
             all(sha(b) == w for b, w in ((cb, CON_SHA), (lb, LOG_SHA), (fb, FET_SHA))), len(bound), got == want_sums,
             not moved, show(PROT_PKG, M) == raw))
    table = json.loads(show(TABLE, M))
    sums = show(SUMSF, M).decode().splitlines()
    if [l.split()[0] for l in sums if l.split()[1:] == ["f0-members.json"]] != [sha(show(TABLE, M))]:
        gate("1. tables/SHA256SUMS at M does not name f0-members.json once with its sha")
    sm = [m for m in table["members"] if m.get("name") == SMOKE_MEMBER]
    if len(sm) != 1:
        gate("1. the table at M has %d members named %s" % (len(sm), SMOKE_MEMBER))
        return
    sm = sm[0]
    # rev 1.1: the producer binding is per producer group (DIR-RULING-F0R4-TWO-PRODUCERS-1217)
    tpc = table.get("producer_commit")
    tgrp = {}
    for m_ in table["members"]:
        tgrp.setdefault(m_.get("pkey"), []).append(m_.get("name"))
    if table.get("schema") != "f0-members/2" or not isinstance(tpc, dict) or sorted(tpc) != sorted(k_ for k_ in tgrp if isinstance(k_, str)) \
            or None in tgrp or any(not re.fullmatch(r"(f0r[1-4])(-[1-9])?", k_) for k_ in tpc):
        gate("1. the table at M is not f0-members/2 with producer_commit keyed exactly by its members' producer groups")
    if sm.get("pkey") != SMOKE_PKEY:
        gate("1. the smoke member's producer group is %r, not the GO's %s" % (sm.get("pkey"), SMOKE_PKEY))
    try:
        prod = json.loads(show(PRODUCERS, M))
    except (subprocess.CalledProcessError, ValueError):
        prod = None
    pg = prod.get("groups") if isinstance(prod, dict) else None
    if not (isinstance(prod, dict) and prod.get("schema") == "f0-producers/2" and isinstance(pg, dict)
            and all(isinstance(g_, dict) for g_ in pg.values())):
        gate("1. f0-producers.json at M is not an f0-producers/2 document with groups")
    else:
        tpcd = tpc if isinstance(tpc, dict) else {}
        badg = sorted(k_ for k_ in set(pg) | {x for x in tgrp if isinstance(x, str)} if not isinstance(pg.get(k_), dict)
                      or pg[k_].get("producer_commit") != tpcd.get(k_)
                      or sorted(pg[k_].get("members") or []) != sorted(n_ for n_ in tgrp.get(k_, []) if isinstance(n_, str)))
        if badg:
            gate("1. f0-producers.json at M and the table differ in %d producer group(s) (commit or members): %s" % (len(badg), badg[:5]))
        else:
            print("1. f0-producers.json at M (f0-producers/2, not bound, never read at NERSC) = the table: %d groups, "
                  "commit and members each" % len(pg))
    if [l.split()[1:] for l in sums] != [["f0-members.json"], ["f0-reads.tsv"]]:
        gate("1. tables/SHA256SUMS at M does not name exactly f0-members.json and f0-reads.tsv")
    if MODE in JOBMODES:   # rev 1.3: submit too (its smoke member's group is one of all the groups checked below)
        pc = tpc.get(sm.get("pkey")) if isinstance(tpc, dict) else None
        if not (isinstance(pc, str) and re.fullmatch(r"[0-9a-f]{40}", pc)):
            gate("1. the table at M has no producer commit for the smoke member's group %s (%r): the login STOPs at the producer "
                 "binding (postfetch + resolve_producers.py first, new M)" % (sm.get("pkey"), pc))
        elif subprocess.run(["git", "-C", REPO, "cat-file", "-e", pc + "^{commit}"], capture_output=True).returncode != 0 \
                or not onmain(pc):
            gate("1. the smoke group's producer commit %s is not a commit on origin/main" % pc[:8])
        else:
            print("1. producer commit for %s (group %s): %s (on origin/main)" % (sm["class"], sm.get("pkey"), pc[:8]))
        try:
            bv = show(BANKV[0], M)
        except subprocess.CalledProcessError:
            bv = None
        if bv is None or sha(bv) != BANKV[1]:
            gate("1. the bank verdict %s is not a blob at M with the GO's sha %s" % (os.path.basename(BANKV[0]), BANKV[1][:8]))
    if MODE == "packsmoke":   # rev 1.2: the pack is the GO's (f0_gates.packsmoke_lines' chunk, recomputed), one group, its commit
        f4 = sorted(m_.get("name") for m_ in table["members"] if m_.get("class") == "f0r4")
        i_ = f4.index(SMOKE_MEMBER) if SMOKE_MEMBER in f4 else None
        chunk = (f4[i_:] + f4[:i_])[:len(PACK_MEMBERS)] if i_ is not None else []
        pm = [m_ for m_ in table["members"] if m_.get("name") in PACK_MEMBERS]
        if chunk != list(PACK_MEMBERS) or len(pm) != len(PACK_MEMBERS):
            gate("1. the pack at M (the f0r4 members from the smoke member by name) is not the GO's %d members" % len(PACK_MEMBERS))
        badm = sorted(m_.get("name") for m_ in pm if m_.get("pkey") != SMOKE_PKEY or m_.get("class") != "f0r4")
        if badm:
            gate("1. pack members not f0r4 in group %s: %s" % (SMOKE_PKEY, badm))
        pcp = tpc.get(SMOKE_PKEY) if isinstance(tpc, dict) else None
        if pcp != PACK_PC:
            gate("1. the table's producer commit for %s is %r, not the GO's %s" % (SMOKE_PKEY, pcp, PACK_PC[:8]))
        if not (chunk != list(PACK_MEMBERS) or len(pm) != len(PACK_MEMBERS) or badm or pcp != PACK_PC):
            print("1. pack: %s (f0r4, group %s, producer %s = the GO's)" % (" ".join(PACK_MEMBERS), SMOKE_PKEY, PACK_PC[:8]))
    if MODE == "submit":   # rev 1.3: the group-keyed producer loop: EVERY group's commit is a commit on origin/main
        badg = sorted(k_ for k_, v_ in (tpc.items() if isinstance(tpc, dict) else [])
                      if not (isinstance(v_, str) and re.fullmatch(r"[0-9a-f]{40}", v_)
                              and subprocess.run(["git", "-C", REPO, "cat-file", "-e", v_ + "^{commit}"],
                                                 capture_output=True).returncode == 0 and onmain(v_)))
        if not isinstance(tpc, dict) or not tpc or badg:
            gate("1. submit: producer group(s) whose commit is not a commit on origin/main: %s" % (badg or "the table has none"))
        else:
            print("1. submit: producer commits of all %d groups are commits on origin/main (%s)" % (
                len(tpc), ", ".join("%s %s" % (k_, v_[:8]) for k_, v_ in sorted(tpc.items()))))
    plan_ = None     # rev 1.3: submit's plan (f0_gates.py production), when every GO pin is set and it runs clean
    wt = os.path.join(tempfile.mkdtemp(prefix="ff0wt-", dir=HERE_DIR), "wt")
    try:
        subprocess.run(["git", "-C", REPO, "worktree", "add", "--quiet", "--detach", wt, C], check=True, capture_output=True)
        r = subprocess.run([PYGEN, "-I", "-B", os.path.join(wt, FILL), "--check"], capture_output=True, text=True, cwd=wt,
                           timeout=300, env={"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"], "LC_ALL": "C"})
        last = ((r.stdout + r.stderr).strip().splitlines() or [""])[-1]
        print("1. fill_f0_launch_pins.py --check at C: rc %d [%s]" % (r.returncode, last[:100]))
        if r.returncode != 0:
            gate("1. fill_f0_launch_pins.py --check at C: rc %d [%s]" % (r.returncode, last[:120]))
        if MODE == "packsmoke":   # rev 1.2: the plan the login gets (C's f0_gates.py and table: the bound blobs, = M)
            r = subprocess.run([PYGEN, "-I", "-B", os.path.join(wt, GATES_PY), "packsmoke", "--table", os.path.join(wt, TABLE),
                                "--expect-table-sha256", TABLE_SHA, "--pool", POOL], capture_output=True, text=True, cwd=wt,
                               timeout=120, env={"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"], "LC_ALL": "C"})
            try:
                pl = json.loads(r.stdout) if r.returncode == 0 else None
            except ValueError:
                pl = None
            wantp = {"pool": POOL, "members": list(PACK_MEMBERS), "pkey": SMOKE_PKEY, "name": PACK_FAM, "line": PACK_LINE,
                     "node_h_max": 0.25}
            if pl != wantp:
                gate("1. f0_gates.py packsmoke at C does not print the GO's pack plan: rc %d, differs in %s" % (
                    r.returncode, sorted(k_ for k_ in wantp if not isinstance(pl, dict) or pl.get(k_) != wantp[k_])
                    + (["extra keys"] if isinstance(pl, dict) and set(pl) - set(wantp) else [])))
            else:
                print("1. f0_gates.py packsmoke at C: the GO's plan: ONE job %s, %d members, -A m3246_g -C %s -q debug -t 00:15:00 "
                      "-N 1 --exclusive --gpus-per-node=4, sbatch_f0_pack.sh, node_h_max 0.25" % (PACK_FAM, len(PACK_MEMBERS), POOL))
        if MODE == "submit":   # rev 1.3: the plan the login gets, from the GO's PARAMS (fail closed on any pin not at M)
            plan_ = submit_plan(wt, table, tpc)
    finally:
        subprocess.run(["git", "-C", REPO, "worktree", "remove", "--force", wt], capture_output=True)
        subprocess.run(["/bin/rm", "-rf", "--", os.path.dirname(wt)])
        if os.path.exists(os.path.dirname(wt)):
            gate("1. the temp worktree dir %s could not be removed" % os.path.dirname(wt))

    # ---------------- 2. the fleet render (fence_t0 rev 1.5, verbatim but PF_SITES)
    port_b, power_b = show(FP + "/portable.sh"), show(FP + "/power_linux.sh")
    port, power = port_b.decode(), power_b.decode()
    if sha(port_b) != PORT_SHA or sha(power_b) != POWER_SHA:
        gate("2. helpers at C: portable.sh %s power_linux.sh %s, not %s %s" % (sha(port_b)[:8], sha(power_b)[:8], PORT_SHA[:8], POWER_SHA[:8]))
    probs = []
    for tag, b_, e_ in (("portability", PORT_BEGIN, PORT_END), ("power", POWER_BEGIN, "# <<< fleet power predicate\n")):
        if con.count(b_) != 1 or con.count(e_) != 1:
            probs.append("2. the %s block's BEGIN/END lines occur %d/%d times, not once" % (tag, con.count(b_), con.count(e_)))
    for p_ in probs:
        gate(p_)
    if probs:
        return
    a, z = con.index(PORT_BEGIN), con.index(PORT_END)
    if not con[:a].endswith("\n# --- end of the block\n"):
        gate("2. the portability block is not right after `# --- end of the block`")
    if con[a + len(PORT_BEGIN):z] != port:
        gate("2. the portability block's body is not portable.sh at C byte for byte")
    rest = con[:a] + con[z + len(PORT_END):]
    a = rest.index(POWER_BEGIN)
    z = rest.index("# <<< fleet power predicate\n") + len("# <<< fleet power predicate\n")
    blk = rest[a:z]
    h = len(POWER_BEGIN) + len(POWER_HEAD)
    k = blk.find(POWER_MID, h)
    darwin = blk[h:k] if blk.startswith(POWER_BEGIN + POWER_HEAD) and k > 0 else None
    if darwin is None or blk != POWER_BEGIN + POWER_HEAD + darwin + POWER_MID + power + POWER_TAIL:
        gate("2. the power block is not BEGIN + the Darwin lines + power_linux.sh at C + the fixed tail")
        darwin = ""
    out = rest[:a] + darwin + rest[z:]
    for f, pin in (("render_power.py", 'HELPER_SHA = "%s"' % POWER_SHA), ("render_portable.py", '"portable.sh", "%s"' % PORT_SHA)):
        if show(FP + "/" + f).decode().count(pin) != 1:
            gate("2. %s at C does not pin %s once" % (f, pin))
    if port.count(LOCK_MAP + "\n") != 1 or os.path.expanduser("~/.cov2d/window.lock") != GUARD_LOCK:
        gate("2. portable.sh does not map LOCK to this guard's %s exactly once" % GUARD_LOCK)
    pf = [l for l in out.splitlines() if re.search(r"\bp[fp]_\w+", l) and not l.lstrip().startswith("#")]
    if pf != PF_SITES:
        gate("2. outside the blocks the pf_/pp_ names are not exactly the 2 stated call sites: %s" % pf[:5])
    print("2. fleet render: helpers %s %s, blocks exact, %d call sites outside, LOCK -> %s" % (sha(port_b)[:8], sha(power_b)[:8], len(pf), GUARD_LOCK))

    # ---------------- 3. the launcher (its own code lines)
    rawl = out.splitlines()
    code = code_lines(out)
    cj = "\n".join(code)
    if [l for l in code if l.lstrip().startswith("RCMD=")] != RCMDS:
        gate("3. the RCMDs are not exactly the three stated")
    if [l for l in code if l.startswith("HOST_L=")] != ["HOST_L=saul.nersc.gov"] or [l for l in code if l.startswith("SSH=")] != ["SSH=/usr/bin/ssh"]:
        gate("3. HOST_L is not saul.nersc.gov or SSH is not /usr/bin/ssh")
    if code.count(TOKEN_LINE) != 1 or len([l for l in code if "ACK-COV2D" in l]) != 1:
        gate("3. the token check is not exactly the one ^ACK-COV2D-[A-Z0-9-]+$ line")
    if code.count(LOCK_GATE) != 1 or len([l for l in code if '"$LOCK"' in l]) != 1:
        gate("3. the window gate is not exactly the one token-line grep of $LOCK")
    else:
        note("3. the launcher's window gate checks the token line only (no rev-13 families check): the guard's FAMILIES "
             "is not re-read by the launcher; this fence and the guard carry the family rule")
    i = [k_ for k_, l in enumerate(rawl) if l == EXEMPT_LINES[0]]
    if len(i) != 1 or rawl[i[0]:i[0] + len(EXEMPT_LINES)] != EXEMPT_LINES or len([l for l in code if "EAV139_EXEMPT_JOBS" in l]) != 5:
        gate("3. the EXEMPT hand-off is not exactly the stated 10 lines (plus the two refusals)")
    if rawl.count(UNSET_LINE) != 1:
        gate("3. postfetch does not refuse EAV139_EXEMPT_JOBS set")
    i = [k_ for k_, l in enumerate(rawl) if l == BLIND_LINES[0]]
    if len(i) != 1 or rawl[i[0]:i[0] + len(BLIND_LINES)] != BLIND_LINES or not any(l.startswith(TAPE_RAW) for l in rawl):
        gate("3. the blinding scan is not the stated lines (mode != fetch, the bound rows of f0-20261213, TAPE_RE)")
    ssh_lines = [l for l in code if '"$SSH"' in l]
    if ssh_lines != ['[ -x "$SSH" ] || { echo "REFUSED: no $SSH"; exit 3; }', SSH_CALL[0]]:
        gate("3. the uses of $SSH are not exactly the -x check and the one perl-walled call")
    i = [k_ for k_, l in enumerate(code) if l == SSH_CALL[0]]
    if len(i) != 1 or code[i[0]:i[0] + len(SSH_CALL)] != SSH_CALL:
        gate("3. the ssh call is not exactly the stated 5 lines")
    if [l for l in code if re.match(r"\s*step ", l)] != [STEP_CALL]:
        gate("3. step is not called exactly once, as %s" % STEP_CALL)
    # rev 1.1: the EAV139_LOG hand-off (DIR-RULING-EAV139-LOG-POT-1218): NEEDLOG set once, right before the
    # smoke|packsmoke|submit RCMD; the gate, logjobs and the step/log/exit lines exact; $LOG, EAV139_LOG and logjobs
    # nowhere else; logjobs' name regex is the login's NAME_RE (awk has no {3})
    i = [k_ for k_, l in enumerate(code) if l == RCMDS[1]]
    if len(i) != 1 or code[i[0] - 1] != NEEDLOG_LINE or len([l for l in code if "NEEDLOG=" in l]) != 1:
        gate("3. NEEDLOG=1 is not set exactly once, right before the smoke|packsmoke|submit RCMD")
    inblk = set()
    for tag, blk in (("the EAV139_LOG gate", LOG_GATE), ("logjobs", LOGJOBS), ("the step, the log call and the exit", AFTER_STEP)):
        i = [k_ for k_, l in enumerate(code) if l == blk[0]]
        if len(i) != 1 or code[i[0]:i[0] + len(blk)] != blk:
            gate("3. %s is not exactly the stated %d lines" % (tag, len(blk)))
        else:
            inblk.update(range(i[0], i[0] + len(blk)))
    lo = [l for k_, l in enumerate(code) if k_ not in inblk and ("$LOG" in l or "EAV139_LOG" in l or "logjobs" in l)]
    if lo:
        gate("3. $LOG / EAV139_LOG / logjobs outside the stated blocks: %d line(s)" % len(lo))
    nre = [c_ for c_ in LCONSTS if c_.startswith("NAME_RE='")][0].split("'")[1]
    if " [0-9]+ [0-9]+ %s/" % nre[1:].replace("[0-9]{3}", "[0-9][0-9][0-9]") not in "\n".join(LOGJOBS):
        gate("3. logjobs' EAV139-LOG name regex is not the login's NAME_RE")
    for l_ in SNAP_LINES:
        if code.count(l_) != 1:
            gate("3. the bytes sent are not the snapshot that is hashed: missing %s" % l_[:60])
    if [l for l in code if l.startswith("SL=") or l.startswith("SF=")] != ["SL=$HERE/login_f0.sh", "SF=$HERE/fetch_f0.sh"]:
        gate("3. SL/SF are not $HERE/login_f0.sh and $HERE/fetch_f0.sh")
    kg = [l for l in code if word("ssh-keygen", l)]
    if kg != ['  out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null) || { echo -1; return; }']:
        gate("3. ssh-keygen is not used exactly once, inside certleft")
    for w in ("scp", "rsync", "sftp"):
        if word(w, cj):
            gate("3. another transfer: %s" % w)
    for w in ("sbatch", "srun", "salloc", "scancel", "squeue", "sacct", "scontrol"):
        if word(w, cj):
            gate("3. the launcher calls %s itself" % w)
    if lits(cj) != [P]:
        gate("3. the launcher's NERSC literals are not exactly PS (%d; %d relate to the 36)" % (len(lits(cj)), len(rel(prot, lits(cj)))))
    print("3. launcher: one ssh to saul, RCMDs exact, token ACK-COV2D-, lock token line, EXEMPT hand-off exact, postfetch "
          "refuses EXEMPT, blinding scan, snapshot hashed then sent, ssh-keygen in certleft only, no Slurm call, literal PS only")

    # ---------------- 4. the login
    lc = code_lines(login)
    lj = "\n".join(lc)
    for c_ in LCONSTS:
        if lc.count(c_) != 1:
            gate("4. login constant missing or doubled: %s" % c_.split("=")[0])
    for c_ in L_PW + L_LOCK:
        if lc.count(c_) != 1:
            gate("4. login PW/lock line missing or doubled: %s" % c_[:40])
    if len([l for l in lc if re.match(r"\s*PW=", l)]) != 1 or len([l for l in lc if re.match(r"\s*LOCKD=", l)]) != 1:
        gate("4. PW or LOCKD is assigned more than once")
    for w, want in SLURM.items():
        if [l for l in lc if word(w, l)] != want:
            gate("4. %s is not used exactly as the stated %d line(s)" % (w, len(want)))
    for c_ in CANCEL_SAFE:
        if lc.count(c_) != 1:
            gate("4. cancel_all does not cancel only squeue-found ids under NAME_RE: missing %s" % c_[:50])
    i = [k_ for k_, l in enumerate(lc) if l == SLURM["sacct"][0]]
    if len(i) != 1 or lc[i[0] + 1] != COV2D_LINES[0] or lc[i[0] + 3] != COV2D_LINES[1]:
        gate("4. the cov2d-unended lines are not the stated three")
    if lc.count(FENCE_EARLY) != 1:
        gate("4. the login's queue fence has no single postfetch early return")
    py = [l for l in lc if re.search(r"python", re.sub(r'"[^"]*"', '""', l))]
    pyl = [l for l in lc if '"$PYL"' in l]
    if py != ["PYL=" + PYL] or any(not re.search(r'"\$PYL" -I -B ', l) for l in pyl):
        gate("4. python is not only \"$PYL\" -I -B: %d python lines, %d PYL lines without -I -B"
             % (len(py), len([l for l in pyl if not re.search(r'"\$PYL" -I -B ', l)])))
    if [l for l in lc if "PYTHONPATH" in l] != [PYENV_LINE] or "/global/cfs" in login:
        gate("4. login names PYTHONPATH beyond the report loop, or /global/cfs")
    if lits(lj) != sorted({P, PYL}):
        gate("4. login's NERSC literals are not exactly P and PYL (%d)" % len(lits(lj)))
    wr = [l for l in lc if re.search(r"(?<![\w$/.-])(rm|rmdir|mv|cp|ln|chmod|chown|touch|tee|dd|truncate|mkdir|install)(?![\w-])",
                                     re.sub(r'"[^"]*"', '""', l))]
    if wr != WRITES:
        gate("4. login write tools are not exactly the stated %d lines (%d)" % (len(WRITES), len(wr)))
    tg = gt_lines(lc)
    if tg != LOGIN_GT:
        gate("4. the login's lines with '>' are not exactly the stated %d (%d; a new or changed redirect)" % (len(LOGIN_GT), len(tg)))
    bl = [l for l in lc if re.match(r"\s*blob(_at)? ", l)]
    if bl != BLOB_CALLS:
        gate("4. the blob/blob_at calls are not the stated 4 (each writes under $PW/job)")
    if [l for l in lc if re.search(r"\bgit\b", re.sub(r'"[^"]*"', '""', l))] != GIT_LINES:
        gate("4. git is not used exactly as the stated %d lines (clone into W, worktrees under DD)" % len(GIT_LINES))
    if [l for l in lc if l in MODE_CASES] != MODE_CASES:
        gate("4. login's modes are not exactly postfetch | smoke|packsmoke|submit | refused")
    # rev 1.1: EAV139-LOG (exactly the cancel_all line and the one right after each sbatch's id), TLS, the GPU-only pool
    # case and jobcheck call, the QW lines (smoke/packsmoke debug, submit regular), the group-keyed producer loop
    if [l for l in lc if "EAV139-LOG" in l] != [CANCEL_SAFE[2], L_EMIT[1]]:
        gate("4. the login's EAV139-LOG lines are not exactly the cancel_all one and the one after sbatch")
    for tag, blk in (("the post-sbatch EAV139-LOG emit", L_EMIT), ("the TLS lines", L_TLS)):
        i = [k_ for k_, l in enumerate(lc) if l == blk[0]]
        if len(i) != 1 or lc[i[0]:i[0] + len(blk)] != blk:
            gate("4. %s are not exactly the stated %d lines" % (tag, len(blk)))
    if lc.count(L_POOL) != 1 or len([l for l in lc if re.match(r"\s*case \$POOL in", l)]) != 1:
        gate("4. the pool case is not exactly: both legs m3246_g, QOS read back gpu_<QW>, Features gpu or gpu&a100")
    if [l for l in lc if re.search(r"\bjobcheck \"", l)] != [L_JOBCHECK]:
        gate("4. jobcheck is not called exactly once, with the feature gpu")
    if [l for l in lc if re.search(r"\bQW=", l)] != L_QW:
        gate("4. the QW lines are not exactly smoke/packsmoke debug and submit regular")
    if [l for l in lc if re.search(r"\bPCOF\[", l)] != L_PCOF:
        gate("4. PCOF is not keyed by the producer group exactly as the stated %d lines" % len(L_PCOF))
    if MODE in ("packsmoke", "submit"):   # rev 1.2: the family at the readback, PLANPY's pack branch, the job-script copies
        for l_ in L_PACK:                    # rev 1.3: submit too (its lines use the pack script when PARAMS' pack > 1)
            if lc.count(l_) != 1:
                gate("4. the login's packsmoke line is not there exactly once: %s" % l_.strip()[:70])
        nre4 = [c_ for c_ in LCONSTS if c_.startswith("NAME_RE='")][0].split("'")[1]
    if MODE == "packsmoke":
        if not re.fullmatch(nre4, PACK_FAM) or "${J}k_$POOL" not in L_PACK[0] or "J=eav139_f0" not in LCONSTS:
            gate("4. the login's NAME_RE / readback name ${J}k_$POOL do not take %s" % PACK_FAM)
        else:
            print("4. packsmoke: NAME_RE, logjobs and the readback name ${J}k_$POOL take %s; PLANPY's pack branch and pack "
                  "arguments, both job scripts copied and bound-checked: exact" % PACK_FAM)
    if MODE == "submit":   # rev 1.3: the submit lines (PARAMS blob, production, PLANPY's submit branch, need_kib, node-h)
        for l_ in L_SUBMIT:
            if lc.count(l_) != 1:
                gate("4. the login's submit line is not there exactly once: %s" % l_.strip()[:70])
        sfam = [n_ for n_ in ("eav139_f0p_%s_000" % POOL, "eav139_f0p_%s_999" % POOL)]
        if not all(re.fullmatch(nre4, n_) for n_ in sfam) or re.fullmatch(nre4, "eav139_f0p_%s_1000" % POOL) \
                or '[[ $name == "${J}p_${POOL}_"* ]]' not in L_PACK[0] or "J=eav139_f0" not in LCONSTS:
            gate("4. the login's NAME_RE / readback name ${J}p_${POOL}_* do not take exactly eav139_f0p_%s_NNN" % POOL)
        else:
            print("4. submit: NAME_RE, logjobs and the readback name ${J}p_${POOL}_* take eav139_f0p_%s_NNN; the PARAMS blob, "
                  "production, PLANPY's submit branch (every member once; need_kib and node-h from the plan, i.e. PARAMS), "
                  "TLW from the plan, QW regular, the headroom gate, the per-line producer commit: exact" % POOL)
    print("4. login: constants exact, PW/lock exact, Slurm lines exact (1 sbatch, 1 release, 1 show, 1 scancel of NAME_RE ids, "
          "4 squeue, 1 sacct), python \"$PYL\" -I -B only, writes %d stated lines, %d '>' lines exact, git "
          "deploy lines, literals P and PYL" % (len(wr), len(tg)))

    # ---------------- 5. the member job script at M; f0_gates.py's writes
    mtxt = show(MEMBER, M).decode()
    mc = code_lines(mtxt)
    mj = "\n".join(mc)
    if lits(mj) != [PYL] or mc.count(MEMBER_PY) != 1:
        gate("5. the member job script's NERSC literals are not PY alone (%d)" % len(lits(mj)))
    for w in ("sbatch", "scancel", "ssh", "srun", "salloc", "rm", "mv", "cp", "mkdir", "tee"):
        if word(w, mj):
            gate("5. the member job script uses %s" % w)
    for l_ in MEMBER_REDIR:
        if mc.count(l_) != 1:
            gate("5. the member job script's setup log lines are not the stated three: %s" % l_[:40])
    mr = [l for l in mc if ">" in l]
    if mr != [MEMBER_USAGE, MEMBER_CONSTRAINT, MEMBER_REDIR[1], MEMBER_REDIR[2]]:
        gate("5. the member job script's lines with '>' are not exactly the usage message, the constraint echo and the two "
             "setup-log lines (%d)" % len(mr))
    gtxt = show(GATES_PY, M).decode()
    gw = [l for l in gtxt.splitlines() if re.search(r"os\.(mkdir|makedirs|rename|replace|remove|unlink|symlink|chmod|link|rmdir)\(|shutil|"
                                                     r"open\([^)]*['\"][wax+]['\"]", l)]
    gw = [strip_py(l) for l in gw]
    if gw != GATES_WRITES:
        gate("5. f0_gates.py's write calls are not exactly its three (%d)" % len(gw))
    # rev 1.1: the GPU-only smoke form (DIR-RULING-F0-CPU-LEG-POOL-1217), each line exactly once at M
    gl_ = gtxt.splitlines()
    for l_ in GATES_SMOKE:
        if gl_.count(l_) != 1:
            gate("5. f0_gates.py at M does not hold the GPU-only smoke line exactly once: %s" % l_.split("  #")[0].strip()[:70])
    print("5. member job script at M: literal PY only, no Slurm/ssh/write tool, redirects to the setup log only; "
          "f0_gates.py writes: mkdir OUT, manifest x, census x; smoke legs -A m3246_g -C gpu -q debug --gpus-per-node=4")
    if MODE in ("packsmoke", "submit"):   # rev 1.2: the pack job script at M, mirroring the member checks; anything else
        pc5 = code_lines(show(PACK, M).decode())   # STOPs (rev 1.3: submit too: PARAMS' pack > 1 runs it)
        pj = "\n".join(pc5)
        if lits(pj) != [PYL] or pc5.count(MEMBER_PY) != 1:
            gate("5. the pack job script's NERSC literals are not PY alone (%d)" % len(lits(pj)))
        for w in ("sbatch", "scancel", "ssh", "salloc", "scontrol", "squeue", "sacct", "rm", "cp", "tee", "ln", "chmod",
                  "touch", "dd", "rsync", "install", "truncate"):
            if word(w, pj):
                gate("5. the pack job script uses %s" % w)
        for w, blk in (("srun", PACK_SRUN), ("mv", PACK_MV), ("mkdir", PACK_MKDIR)):
            if [l for l in pc5 if word(w, l)] != blk:
                gate("5. the pack job script's %s lines are not exactly the stated %d" % (w, len(blk)))
        for l_ in PACK_LINES + MEMBER_REDIR:
            if pc5.count(l_) != 1:
                gate("5. the pack job script does not hold exactly once: %s" % l_[:60])
        if [l for l in pc5 if ">" in l] != PACK_GT:
            gate("5. the pack job script's lines with '>' are not exactly the stated %d (%d)" % (len(PACK_GT), len([l for l in pc5 if ">" in l])))
        for l_ in GATES_PACK:
            if gl_.count(l_) != 1:
                gate("5. f0_gates.py at M does not hold the packed smoke line exactly once: %s" % l_.split("  #")[0].strip()[:70])
        print("5. pack job script at M: literal PY only, no Slurm/ssh but one srun step per member, mkdir of the status dir, "
              "one mv of a status file, %d '>' lines exact (setup log, member logs, status files under PW); f0_gates.py holds "
              "the pack lines (PACK_MAX, chunk, -J eav139_f0k_{pool}, the sbatch head)" % len(PACK_GT))
    if MODE == "submit":   # rev 1.3: f0_gates.py's production lines and PARAMS' checks, each exactly once at M
        for l_ in GATES_PROD:
            if gl_.count(l_) != 1:
                gate("5. f0_gates.py at M does not hold the production line exactly once: %s" % l_.strip()[:70])
        print("5. submit: f0_gates.py holds the production lines (PROD_NAME, PARAMS' fields, gpu only, pack 1..PACK_MAX, "
              "need_kib, the per-job name, the script by pack, the -q regular head)")
    if MODE in JOBMODES:   # rev 1.2 (packsmoke); rev 1.3: smoke and submit too (no line printed unless it STOPs)
        tmpbad = [fn for fn, l_ in (TMP_SETUP, TMP_CAP) if show(fn, M).decode("utf-8", "replace").splitlines().count(l_) != 1]
        tmpall = [x for x in git("grep", "-n", "-E", r"mkdtemp\(prefix=.ens-pycache-|export TMPDIR=", M, "--", "setup_salloc_env.sh",
                                 "nd-unfolding/ensemble/*.py").decode().splitlines() if "/test_" not in x]
        if tmpbad or len(tmpall) != 2:
            gate("5. the TMPDIR write class is not exactly the two pinned lines at M (%s; %d matching lines)" % (tmpbad, len(tmpall)))

    # ---------------- 6. paths vs the 36 and the union at C
    rows = [l.split("\t") for l in show(READSET, M).decode().splitlines()[1:]]
    if len(rows) != 727 or any(len(r) != 4 for r in rows):
        gate("6. the read set at M is not 727 rows of 4 fields")
        return
    readfrom = [r[1] for r in rows]                   # column 2 only: column 1 (the protected originals) is never read
    refs = [m["reference"]["staged"] for m in table["members"]]
    inplace = sorted({r["path"] for m in table["members"] for r in m["reads"]
                      if r["kind"] == "inplace" or (r["kind"] == "indirect" and r.get("opened") is True)})
    labels = sorted({r["path"] for m in table["members"] for r in m["reads"] if r["kind"] == "indirect" and not r.get("opened")})
    staged = sorted({r["path"] for m in table["members"] for r in m["reads"] if r["kind"] in ("staged", "staged-dir")})
    argm = ([m_ for m_ in table["members"] if m_.get("name") in PACK_MEMBERS] if MODE == "packsmoke"      # rev 1.2
            else list(table["members"]) if MODE == "submit" else [sm])                                     # rev 1.3: submit runs all
    argvp = sorted({x for m_ in argm for t in m_["argv"] for x in PIECE.split(t) if x.startswith("/")})
    # literals of CODE only: the bound .py/.sh at M and the package's launch/gates .py/.sh at C (no tests, mutants,
    # plants). The tables are data whose read columns are checked structurally above and below; the read set's first
    # column and prot.txt hold the protected originals BY DESIGN and are never candidates.
    blits = set()
    for f in bound:
        if f.endswith((".py", ".sh")):
            blits.update(lits(show(f, M).decode("utf-8", "replace")))
    for f in git("ls-tree", "-r", "--name-only", C, F0 + "/launch/", F0 + "/gates/").decode().split():
        if f.endswith((".py", ".sh")) and "/mutant-runs/" not in f and "/tests/" not in f \
                and not os.path.basename(f).startswith(TESTPFX):
            blits.update(lits(show(f).decode("utf-8", "replace")))
    blits = {x.rstrip("/.") for x in blits if x.rstrip("/.") not in ("/global", "/pscratch")}
    # rev 1.3: the TMPDIR class in every mode that runs member jobs (smoke: CHANGES ITS OUTPUT, written 3 not 2)
    written = [PW_TPL] + ([LOCKP, TMPW_TPL] if MODE in JOBMODES else [])
    if MODE == "postfetch":
        read = sorted({ROOT, PYL, *refs} | blits - set(written))
    else:
        read = sorted({ROOT, PYL, *refs, *readfrom, *inplace, *staged, *argvp} | blits - set(written))
    anc = sorted({"/" + "/".join(p.strip("/").split("/")[:i]) for p in written + read for i in range(1, len(p.strip("/").split("/")))})
    files = git("grep", "-l", "cov2d_protected_paths", C, "--", "*.json").decode().split()
    union, unparsed = set(), []

    def walkj(o):
        if isinstance(o, dict):
            for kk, v in o.items():
                if kk == "cov2d_protected_paths" and isinstance(v, list):
                    union.update(x for x in v if isinstance(x, str))
                walkj(v)
        elif isinstance(o, list):
            for v in o:
                walkj(v)
    for fn in files:
        try:
            walkj(json.loads(git("show", fn)))
        except ValueError:
            unparsed.append(fn)
    if not files:
        gate("6. no file at C holds cov2d_protected_paths")
    if unparsed:
        gate("6. unparsed protected-path json at C: %d" % len(unparsed))
    allp = sorted(set(prot) | union)
    pwhit = [q for q in allp if PW_RE.match(q.rstrip("/") + "/") or under(q, LOCKP)]   # rev 1.3: the pycache class: below
    if pwhit:
        gate("6. protected entries at or under an F0 PW form or the submit lock: %d" % len(pwhit))
    h_w = rel(allp, written)
    h_r = [x for x in rel(allp, read) if x[0] != "PROTECTED-UNDER"]
    h_a = [x for x in rel(allp, anc) if x[0] != "PROTECTED-UNDER"]
    h_root = [x for x in rel(allp, [ROOT]) if x[0] == "PROTECTED-UNDER"]
    for tag, hh in (("written", h_w), ("read", h_r), ("ancestors (at or under a protected path)", h_a),
                    ("ROOT (a protected path under the staged root)", h_root)):
        if hh:
            gate("6. %s vs the 36 + union: %d %s" % (tag, len(hh), kinds(hh)))
    h_l = [x for x in rel(allp, labels) if x[0] != "PROTECTED-UNDER"]
    print("6. vs the 36 and the union at C (%d entries / %d files): written %d, read %d (ROOT, %d refs%s, %d literals), "
          "ancestors %d: %s" % (len(union), len(files), len(written), len(read), len(set(refs)),
                                "" if MODE == "postfetch" else ", %d read-set rows, %d in-place/opened, %d staged, %d argv pieces"
                                % (len(readfrom), len(inplace), len(staged), len(argvp)),
                                len(blits), len(anc), "none" if not (h_w or h_r or h_a or h_root) else "HITS"))
    if h_l:
        note("6. labels (indirect paths never opened, postfetch checks them as noted) vs the 36 + union: %d %s" % (len(h_l), kinds(h_l)))
    r_above = [x for x in rel(allp, read) if x[0] == "PROTECTED-UNDER"]
    if r_above:
        note("6. read literals that are ancestors of a protected path (directory names, not reads of it): %d" % len(r_above))
    if MODE in JOBMODES:   # rev 1.3 (DIR ruling (b)): the pycache class for ANY $SCRATCH; smoke: CHANGES ITS OUTPUT (new line)
        subhit = [q for q in allp if TMPW_SUB in q]
        if subhit:
            gate("6. protected or union entries containing %s (the pycache class, any $SCRATCH): %d" % (TMPW_SUB, len(subhit)))
        ntmp = {"smoke": 1, "packsmoke": len(PACK_MEMBERS), "submit": len(table["members"])}[MODE]
        print("6. %s writes outside the PW: the submit lock and %d empty dir(s) <$SCRATCH>%s* (TMPDIR=$SCRATCH/tmp; ens_capture's "
              "pycache mkdtemp, one per member, never removed; in written as %s*: assumed $SCRATCH = P (not a gate)); "
              "protected or union entries containing %s: %d" % (MODE, ntmp, TMPW_SUB, TMPW_PFX, TMPW_SUB, len(subhit)))

    # ---------------- 7. atime-named files at C
    ls = git("ls-tree", "-r", C).decode()
    at = [(l.split()[2], l.split("\t", 1)[1]) for l in ls.splitlines() if "atime" in l.split("\t", 1)[1].lower()]
    # postfetch reads only ROOT (the references and the receipt); the smoke's preflight also hashes the in-place reads
    toks = [("ROOT", ROOT)] + ([("IP%d" % (k_ + 1), p_) for k_, p_ in enumerate(inplace)] if MODE in JOBMODES else [])
    print("7. F0 read tokens (%s): ROOT + %d in-place/opened (%s)" % (MODE, len(toks) - 1, ", ".join(
        "%s=%s" % (k_, os.path.basename(p_)) for k_, p_ in toks[1:]) or "none: postfetch opens none"))
    if MODE in ("packsmoke", "submit"):   # rev 1.2: each member's reads: f0-reads.tsv rows of their kind, covered by the tokens
        # rev 1.3 (the director's item a): no row may silently win. f0-reads.tsv's paths are NOT unique at M by design
        # (an indirect path reached via several originals has one row per original: 40 rows, 31 paths, 5 repeated, at
        # 3a2ecdca); what the check reads is the KIND per path, so it STOPs on a path with two kinds, on a row that is
        # not 4 fields, and counts the repeated paths (path and kind columns only; original_or_via is never read).
        rtk, rtn, nrow, nbadrow = {}, {}, 0, 0
        for l in show(GAT + "/tables/f0-reads.tsv", M).decode().splitlines()[1:]:
            f_ = l.split("\t")
            nrow += 1
            if len(f_) == 4:
                rtk.setdefault(f_[0], set()).add(f_[1])
                rtn[f_[0]] = rtn.get(f_[0], 0) + 1
            else:
                nbadrow += 1
        amb = [p_ for p_, ks_ in rtk.items() if len(ks_) != 1]
        if nbadrow or amb or not rtk:
            gate("7. f0-reads.tsv at M: %d row(s) not 4 fields, %d path(s) with more than one kind (a row could win silently)"
                 % (nbadrow, len(amb)))
        rt = {p_: next(iter(ks_)) for p_, ks_ in rtk.items() if len(ks_) == 1}
        print("7. f0-reads.tsv at M: %d rows, %d distinct paths (%d on more than one row, each path ONE kind: %s)"
              % (nrow, len(rtk), len([p_ for p_, n_ in rtn.items() if n_ > 1]), not amb))
        tokp = {p_: k_ for k_, p_ in toks}
        sbad, stok = [], set()
        for m_ in argm:
            mt, unc = set(), 0
            for r_ in m_["reads"]:
                p_, k_ = r_["path"], r_["kind"]
                if rt.get(p_) != k_:
                    unc += 1
                elif k_ == "inplace" or (k_ == "indirect" and r_.get("opened") is True):
                    if p_ in tokp:
                        mt.add(tokp[p_])
                    else:
                        unc += 1
                elif k_ in ("staged", "staged-dir"):
                    if under(p_, ROOT):
                        mt.add("ROOT")
                    else:
                        unc += 1
            if MODE == "packsmoke":
                if unc:
                    gate("7. pack member %s: %d read(s) not an f0-reads.tsv row of their kind or not covered by an F0 read token"
                         % (m_["name"], unc))
                print("7. pack member %s: %d reads, f0-reads.tsv rows of their kind %s; its tokens %s" % (
                    m_["name"], len(m_["reads"]), not unc, sorted(mt, key=lambda x: (x != "ROOT", x))))
            elif unc:   # rev 1.3 submit: every member, counted (222 per-member lines would bury the gates)
                sbad.append((m_["name"], unc))
            stok |= mt
        if MODE == "submit":
            if sbad:
                gate("7. submit: %d member(s) with read(s) not an f0-reads.tsv row of their kind or not covered by an F0 read "
                     "token (%d reads): %s" % (len(sbad), sum(n_ for _, n_ in sbad), [n_ for n_, _ in sbad[:5]]))
            print("7. submit: %d members, %d reads, every one an f0-reads.tsv row of its kind and covered: %s; tokens they "
                  "name %s" % (len(argm), sum(len(m_["reads"]) for m_ in argm), not sbad, sorted(stok, key=lambda x: (x != "ROOT", x))))
    hits = {}
    for bs, path in at:
        t = git("cat-file", "blob", bs).decode("utf-8", "replace")
        hit = tuple(sorted(k_ for k_, w in toks if names(w, t)))
        if hit:
            hits[path] = hit
    print("7. atime-named files at C: %d; naming an F0 read token: %d (NAMED %d)" % (len(at), len(hits), len(set(hits) & set(NAMED))))
    for p_, hit in sorted(hits.items()):
        if p_ not in NAMED:
            gate("7. an atime-named file names an F0 read token and is not NAMED: %s %s" % (p_, list(hit)))
        elif hit != tuple(sorted(NAMED[p_])):
            gate("7. a NAMED atime-named file names other than its tokens: %s %s, NAMED to %s" % (p_, list(hit), list(NAMED[p_])))
        else:
            print("   NAMED %s: %s" % (p_.rsplit("/", 2)[-2], list(hit)))
    for p_ in sorted(set(NAMED) - set(hits)):
        gate("7. a NAMED atime-named file names no F0 read token at C (stale): %s" % p_)

    # ---------------- 8. the pair table
    fam = {"smoke": "eav139_f0s_" + POOL, "packsmoke": PACK_FAM}.get(MODE)     # rev 1.2: packsmoke's family
    fnames = [fam] if fam else []
    if MODE == "submit":   # rev 1.3: every job name of the plan (no plan: the family's first and last possible names)
        fnames = [ln["name"] for ln in plan_["lines"]] if plan_ else ["eav139_f0p_%s_000" % POOL, "eav139_f0p_%s_999" % POOL]
        fam = "eav139_f0p_%s_NNN (%s)" % (POOL, "%d jobs, %s..%s" % (len(fnames), fnames[0], fnames[-1]) if plan_
                                         else "no plan: the GO pins are not set")
    prs = [l.split("\t") for l in read_local(PAIRS).decode().splitlines() if l.strip() and not l.startswith("#")]
    pm = [r[2] for r in prs if len(r) >= 3 and any(re.search(r[0], f_) or re.search(r[1], f_) for f_ in fnames)]
    print("8. pair table: %d rows; rows matching %s: %s" % (len(prs), fam or "FAMILIES '-'", pm or "none"))

    # ---------------- 9. live jobs
    term = set()
    for l in read_local(LEDGER).decode().splitlines():
        f = l.rstrip("\n").split("\t")
        if len(f) >= 2 and f[1] == "TERMINAL":
            mm = re.fullmatch(r"([0-9]+):\S+", f[3]) if len(f) == 4 and f[2] == "-" else None
            if not mm:
                gate("9. ledger TERMINAL row is not utc<TAB>TERMINAL<TAB>-<TAB>ID:NAME: %r" % l)
                continue
            term.add(mm.group(1))
    live = []
    for l in read_local(FENCED).decode().splitlines():
        f = l.rstrip("\n").split("\t")
        if len(f) >= 2 and re.fullmatch(r"[0-9]+", f[0]) and f[0] not in term:
            live.append((f[0], f[1]))
    print("9. live jobs (fenced-jobs.tsv minus TERMINAL ledger rows): %d %s" % (len(live), [n for _, n in live]))
    rtok = [ROOT] + inplace
    active = {}
    for name, rx, commit, dirs in MAPS:
        if not any(re.fullmatch(rx, fam_) for _, fam_ in live):
            continue
        if not onmain(commit):
            gate("9. %s map: %s is not on origin/main" % (name, commit[:8]))
            continue
        pall = [x for d in dirs for x in git("ls-tree", "-r", "--name-only", commit, d + "/").decode().splitlines()
                if not re.search(r"/read-[^/]*/", x)]
        pf_ = [x for x in pall if not os.path.basename(x).startswith(TESTPFX)]
        texts = {x: show(x, commit).decode("utf-8", "replace") for x in pf_}
        wh = sorted({"%s: %s" % (os.path.basename(x), q) for x, t in texts.items() for q in WTOK if q in t})
        rh = sum(1 for t in texts.values() if any(q in t for q in rtok))
        if not pf_ or wh:
            gate("9. %s map: the package at %s names an F0 write token (%d) or is empty (%d files): %s" % (name, commit[:8], len(wh), len(pf_), wh[:4]))
        else:
            active[name] = (rx, commit)
            print("9. %s map ACTIVE at %s: %d package files name no F0 write token; %d name an F0 read token (INFO: readers coexist)"
                  % (name, commit[:8], len(pf_), rh))
    for jid, fam_ in live:
        if fam_.startswith("eav139_"):
            gate("9. live eav139 job %s (%s): end it (TERMINAL in the ledger) before this window" % (jid, fam_))
        else:
            mp = [n for n, (rx, c) in active.items() if re.fullmatch(rx, fam_)]
            if mp:
                print("9. live %s %s: %s mapped at %s" % (jid, fam_, mp[0], active[mp[0]][1][:8]))
            else:
                gate("9. live job %s (%s) has no map in this fence" % (jid, fam_))
    if MODE in JOBMODES:   # rev 1.3: submit too (EXEMPT in the token, as smoke)
        print("9. EAV139_EXEMPT_JOBS for this window: [%s]" % " ".join("%s:%s" % (j, n) for j, n in live))
        note("FAMILIES %s; the login also STOPs on any live job of ours not in EAV139_EXEMPT_JOBS" % fam)
    else:
        print("9. EAV139_EXEMPT_JOBS for this window: UNSET (the launcher refuses it set for postfetch)")
        note("FAMILIES '-': the window guard never pair-refuses '-'; this fence is the only live-job check for this window")


def strip_py(l):
    """a python line without its trailing # comment (no # inside the write lines' strings)"""
    return l.split("  #", 1)[0].rstrip() if "  #" in l else l.rstrip()


try:
    body()
except Exception as e:   # fail closed
    gate("fence error: %s: %s" % (type(e).__name__, str(e)[:300]))
if gates:
    print("RESULT: %sSTOP (%d gates)" % ("TRIAL " if TRIAL else "", len(gates)))
    sys.exit(1)
print("RESULT: %sCLEAR" % ("TRIAL " if TRIAL else ""))
sys.exit(0)
