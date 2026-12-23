"""cov2d fence of power-predicate's fs4 T0 fleet package (ensemble-20261207/fs4-t0-fleet-20261214) for the windows of
DIR-GO-T0-SMOKE-20261216: deploy, queue, smoke, fetch smoke (token families ACK-COV2D-FS4T0{DEPLOY,QUEUE,SMOKE,FETCHSMOKE}
-<UTC>; FAMILIES '-' except smoke, which names fs4_t0_smoke). Rev 1 (2026-12-16), built on fence_f1copy_fleet.py rev 1
(8517789a): its fleet-render section verbatim, its paths/atime/live-job sections re-aimed at T0. Rev 1.1 (2026-12-16, the director's one change to rev 1 c7f92660): section 7 is narrow (NAMED files only, each to
exactly its tokens; any other atime file naming NPZ/BKG gates) and its matcher counts a token before a sentence period.
Rev 1.2 (2026-12-16): the rev-1.1.1 plants baseline STOPped at section 9: arrays-a's test_arrays_a_scripts.py lists
"fs4_t0_full" among job names, a hit on the write token fs4_t0_; the MAPS scan now skips test_/mutants_/plants_ files
(counted as a NOTE). Rev 1.3 (2026-12-17): #2251 (merged ccdfc32b) changed connect_fs4_t0.sh in its full-mode gate only;
CON_SHA re-pinned 336b9f70 -> c847330a, no other byte of the fence changed.
Rev 1.4 (2026-12-17, DIR-RULING-T0-A2-20261217: the A1 smoke stopped at readback, Features=gpu&a100): CON_SHA
c847330a -> 53d4c769 (SL_SHA only) and LOG_SHA f845fd99 -> 021e6e8e (FRE readback, quota_ok via showquota); D01: section
9's one rsplit-index-1 basename is os.path.basename (its keys come from git ls-tree under d + "/": no behaviour change).
Rev 1.5 (2026-12-17, power-predicate's A2 FINAL pair at a8b1669e): CON_SHA 53d4c769 -> c25316e6 (SL_SHA only) and
LOG_SHA 021e6e8e -> 8ecbd162; section 4's exact lines follow the A2 login: the sbatch and scancel statuses taken in an
if, the -j squeue's "|| echo squeue_rc", and "$NPY" -I at three sites (pins_ok, the readback parser, quota_ok).
Rev 1.6 (2026-12-18, DIR-RULING-T0-FULL-SHAPE-1218; power-predicate's lane/t0-full-shape-20261218 c934917d): the FULL
windows. MODE full and fetch-full join deploy|queue|smoke|fetch-smoke (tokens ACK-COV2D-FS4T0{FULL,FETCHFULL}-<UTC>;
FAMILIES fs4_t0_full for full, '-' for fetch-full). CON_SHA c25316e6 -> c2e8f83d (SL_SHA and its full-go gate only) and
LOG_SHA 8ecbd162 -> 52ec8d74 (2 header comment lines and the full submit: 8 nodes, 01:10:00, CAP_LEFT 7.2); section
4's full submit lines follow. Sections 0-9 are unchanged for every mode; section 9's closing NOTE names fs4_t0_full for
full. The connect's own full-go gate (exit 8: the committed full-go.txt names M, the smoke's fetch receipt, the reprice
record) stays the launcher's: this fence does not re-check it.
Rev 1.8 (2026-12-20, DIR-RULING-T0-FENCE-BOUND-AT-M-1220): section 1's bound-file gate is the launcher's own pins gate,
the 34 SUMS rows == the blobs at M (git cat-file in C's object store; the job runs the deploy at M, login bound_ok).
A bound file whose blob at C differs from M is now a NOTE (count + names), no longer a STOP: rev 1.7 assumed the launcher
hashed C's worktree, which connect_fs4_t0.sh 55f985c0 never does. No other change.
Read only, every package
file from `git show C:path` and every bound file from `git show STEP_A_M:path`. COUNT-ONLY output: no protected or union
entry is printed (path gates give relation counts).

Usage: fence_t0_fleet.py C MODE [--trial]   MODE = deploy | queue | smoke | fetch-smoke | full | fetch-full
  (exactly one final RESULT line; rc 0 CLEAR, 1 STOP, 2 usage). (rev 1.6: full and fetch-full added.)
  C is the fleet checkout the launcher runs from (origin/main); --trial turns ONLY the "C is on origin/main" gate into a
  TRIAL line, so a trial can never be a FENCE_OUT.

The read/write set, from the package at C and the job script at STEP_A_M:
 LOCAL: the launcher, the login/fetch snapshots, the window lock, the cert (ssh-keygen -L in certleft only), OUT under
   OUTROOT, the committed fleet-hosts.txt.
 REMOTE (saul), ONE connect per window, `timeout -k 10 1500|900 nice -n 19 bash -s`:
   deploy  WRITES D = $OUT-deploy (git clone of the public repo at STEP_A_M); OUT and D must not exist.
   queue   WRITES OUT (fs4_t0_queue.py --root OUT --out OUT under env -i); READS D; NPZ, BKG, F0B with O_NOATIME.
   smoke   READS D, OUT, NPZ, BKG, F0B (O_NOATIME); one sbatch of fs4_t0_smoke (GPU debug, 2 nodes, 00:30:00), Slurm
           readback; the JOB writes OUT/log-smoke, OUT/read, OUT/runs and reads its queue rows' inputs and F0B.
   fetch   READS OUT's fixed list (sacct, ls, tar to stdout); writes nothing on the cluster.
   Every login mode first refuses while sacct shows an unended cov2d* job (the arrays-a/F0 parity lines).
Sections:
 0. C on origin/main; STEP_A_M on origin/main and an ancestor of C; the 36 file.
 1. pins: connect/login/fetch at C are the GO's shas; connect's SL_SHA/SF_SHA are login's/fetch's; the job script is the
    GO's sha at C and at STEP_A_M; login's SUMS block is exactly make_t0_fleet's BOUND list (34) with each blob at
    STEP_A_M (the launcher's pins gate reads blobs at M, never C's files); a bound file moved at C is a NOTE;
    make_t0_fleet.py --check at C (detached worktree, removed after) passes.
 2. the fleet render (fence_f1copy rev 1's constants and checks; this launcher's 2 pf_ call sites).
 3. the launcher: the six modes -> FAM/JOBN; one token line ^ACK-COV2D-FS4T0${FAM}-<UTC>$; the rev-13 lock block;
    families '-' for a JOBN '-' mode, else naming JOBN; the two RCMDs; HOST_L saul; one 5-line ssh call; step once; the
    snapshot is hashed then sent; ssh-keygen only inside certleft; nothing submitted from the laptop side; no /global or
    /pscratch literal.
 4. the login: the constants block exactly the design's; D=$OUT-deploy; exactly one sbatch (submit, env -i), two submit
    calls (fs4_t0_smoke / fs4_t0_full with their GPU shapes); SB exact; squeue only -j "$id" and --me; scancel only "$id";
    the cov2d-unended lines; python only via env -i (queue) or "$NPY" -I; no PYTHONPATH; no /global/cfs; /global and
    /pscratch literals only the constants; no rm/mv/cp/ln/chmod outside the temp-dir trap.
    The fetch: OUT constant only; tar to stdout; no write tools.
 5. the job script at STEP_A_M: /global|/pscratch literals only HOME's export; no sbatch/scancel inside.
 6. paths vs the 36 + the union at C: written (OUT, D), read (NPZ, BKG, F0B, every /pscratch|/global literal of the bound
    files at STEP_A_M and the package at C), and their ancestors: any EQUAL/UNDER hit STOPs (counts only).
 7. atime-named files at C naming a T0 token (OUT, D, fs4-20261210b, F0B, NPZ, BKG; a token followed by a sentence
    period counts): a gate unless NAMED to exactly the tokens it names; a NAMED file naming none is stale (gate).
 8. the pair table: R2-LL5D-STAGE's right side matches fs4_t0_smoke and fs4_t0_full, its left is the LL5D families.
 9. live jobs: fenced-jobs.tsv minus TERMINAL ledger rows. An R2-left (LL5D) job STOPs (no T0 window while one is queued
    or running); an fs4_t0_ job STOPs; any other live job needs a map whose package at its commit names no T0 write
    token (fs4-20261210b, fs4_t0_); its T0 read tokens are counted (INFO: readers coexist; queue/smoke re-pin the inputs).
    The scan skips the package's test_/mutants_/plants_ files (they never run in a job; P rev 1.1's scope rule); their
    write-token hits are counted (INFO).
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
MODES_OK = ("deploy", "queue", "smoke", "fetch-smoke", "full", "fetch-full")
_A = sys.argv[3:]
if len(sys.argv) < 3 or _A not in ([], ["--trial"]) or not re.fullmatch(r"[0-9a-f]{40}", sys.argv[1]) \
        or sys.argv[2] not in MODES_OK:
    print("RESULT: STOP (usage: fence_t0_fleet.py C deploy|queue|smoke|fetch-smoke|full|fetch-full [--trial])")
    sys.exit(2)
C = sys.argv[1]
MODE = sys.argv[2]
TRIAL = _A == ["--trial"]
STEP_A_M = "c235a9d139955c2219603e7d44bb41c2f09b901a"     # make_t0_fleet.py STEP_A_M (tier3 #2189, re-pin #2225)
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
PKG = E + "fs4-t0-fleet-20261214"
CON, LOG, FET, GEN = PKG + "/connect_fs4_t0.sh", PKG + "/login_t0.sh", PKG + "/fetch_t0.sh", PKG + "/make_t0_fleet.py"
JOB = "nd-unfolding/sbatch_fs4_t0.sh"
# DIR-GO-T0-SMOKE-20261216 (power-predicate's request, the files at main 91344716); connect re-pinned for -A1 (#2251, main ccdfc32b)
CON_SHA = "55f985c085bb3e49776d024111f9604e6e1b274862176883fa80b0dd5d7228fb"   # rev 1.7 (#2381 b3fca6328: SF_SHA only; was c2e8f83d r1.6)
LOG_SHA = "52ec8d7444c6b7d208a333c016dc722e1f038f1bf46be0c235e458b22ad2ee78"   # rev 1.6 (c934917d)
FET_SHA = "07aeba64ff5201ee69bf0cc6237c892a76d562e99b62b344fbe0fe7335e47635"   # rev 1.7 (#2381: KI-117 *.partial-* count before the tar; was 7cf3089f)
JOB_SHA = "b5db39b979ee4146e89eabec18541971a386b3b25956b2eb152d9a7e93f4df0e"
NB_WANT = 34
OUT = "/pscratch/sd/j/josephrb/fs4-20261210b"
D = OUT + "-deploy"
NHOME = "/global/homes/j/josephrb"
NPZ = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz"
BKG = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/bkg_dump.npz"
F0B = "/pscratch/sd/j/josephrb/pv-ladder-20261024/products/L-5D-PV_e_closure_nuwro.npz"
CONSTS = ["OUT=" + OUT, "URL=https://github.com/josephbaileyy/MINERvA-OmniFold.git", "NHOME=" + NHOME,
          "JPATH=/usr/bin:/bin", "QBASH=/bin/bash", "NPY=/usr/bin/python3", "NPZ=" + NPZ, "BKG=" + BKG, "F0B=" + F0B,
          "NPZ_SHA=07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f",
          "BKG_SHA=2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955",
          "F0B_SHA=fff9030e7fd63c538b27c58f2a35417b5d28c3d2f6de2880219b181812215182"]
CONST_BEGIN = "# --- environment-bound constants (the test rewrites only this block)\n"
CONST_END = "# --- end of the block\n"
PROT_FILE = os.path.expanduser("~/cov2d-ops/fence-ll5drerun-7301ac57/prot.txt")
PROT_SHA = "9de02274bd834d11"
LEDGER = os.path.expanduser("~/.cov2d/window-ledger.tsv")
FENCED = os.path.expanduser("~/.cov2d/fenced-jobs.tsv")
PAIRS = os.path.expanduser("~/cov2d-ops/rev11-installed/pair-exclusions.tsv")
R2_LEFT = r"^(enspilotps?|ensll5d|ensll5ddbg)_"
PYGEN = os.path.expanduser("~/miniconda3/bin/python3")
RCMDS = ['    RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $MODE $M"',
         '    RCMD="exec timeout -k 10 900 nice -n 19 bash -s $KIND $JOB" ;;']
MODE_LINES = ["      deploy) FAM=DEPLOY; JOBN=- ;;", "      queue) FAM=QUEUE; JOBN=- ;;",
              "      smoke) FAM=SMOKE; JOBN=fs4_t0_smoke ;;", "      full) FAM=FULL; JOBN=fs4_t0_full ;;",
              '    case "$KIND" in smoke) FAM=FETCHSMOKE ;; full) FAM=FETCHFULL ;; *) echo "REFUSED: the fetch kind must be smoke or full"; exit 2 ;; esac']
TOKEN_LINE = ('[[ "$TOKEN" =~ ^ACK-COV2D-FS4T0${FAM}-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: the token is not a cov2d '
              'ACK-COV2D-FS4T0${FAM}- token"; exit 2; }')
FAM_LINES = ['if [ "$JOBN" = - ]; then',
             '  [ "$fams" = - ] || { echo "REFUSED: this mode submits nothing, so the window\'s families must be \'-\', not $fams"; exit 3; }',
             'else',
             '  case ",$fams," in *",$JOBN,"*) ;; *) echo "REFUSED: the window\'s families ($fams) do not name $JOBN"; exit 3 ;; esac',
             'fi']
SNAP_LINES = ['  cat -- "$1" > "$2" || { echo "REFUSED: cannot copy $1"; return 3; }',
              '  s=$(shasum -a 256 "$2") || { echo "REFUSED: cannot hash the snapshot of $1"; return 3; }',
              '  [ "${s%% *}" = "$3" ] || { echo "REFUSED: $1 is ${s%% *}, not the pinned $3"; return 3; }',
              'snapcheck "$SCRIPT" "$SNAP" "$PIN" || exit 3']
# DIR-RULING-FINALP-ATIME-LL5D-20261216, extended to T0 by the director (2026-12-16): the three closed LL5D pilot-part
# records (12-10/12-11 reads, the 12-11T23:15Z fetch) that no live gate reads; T0's reads move those atimes. Each is
# NAMED only to the token(s) it names at 7a1c5700.
# DIR-RULING-T0-ATIME-F0B-20261216: the four F0B records, closed fd receipts (fdbias-v2 amendA a0n 12-07, REF-G1
# 11-05) that name F0B, NAMED to ("F0B",); the smoke job reads F0B plainly and moves its atime (accepted).
_LL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
_FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/"
NAMED = {   # atime-named file -> exactly the T0 token labels it may name
    _LL + "ll5d-pilot-part-20261210/read-codex-school2-12-atime/prompt.txt": ("NPZ",),
    _LL + "ll5d-pilot-part-20261210/read-codex-school2-13-atime-last/report.txt": ("NPZ",),
    _LL + "ll5d-pilot-part-run-20261211/fetch-atimeread-20261211T231519Z/s.out": ("NPZ", "BKG"),
    _FD + "fdbias-v2-20261130/amendA/a0n/cov-run-2/submit/OUT-submit/atime.txt": ("F0B",),
    _FD + "fdbias-v2-20261130/amendA/a0n/job-run-1/fetch/OUT-fetch/out/atime.json": ("F0B",),
    _FD + "fdbias-v2-20261130/amendA/a0n/job-run-1/submit/OUT-submit/atime.txt": ("F0B",),
    _FD + "receipts-ref-g1/atime/stat-all-20261105T154245Z.txt": ("F0B",),
}
# live-job maps (fence_f1copy rev 1's four, same commits and dirs)
MAPS = [
    ("RERUN", r"ensll5d_rerun_(first|main|repeat)", "7301ac57cea3cf137440b334c83d7453fadbb839", [E + "ll5d-launch-20261209"]),
    ("ARRAYSA", r"ensarra(dbg|_(first|main|rep))_[a-z0-9]{3}", "4f5e7267caa2aaef68fda991a94832ee77c5d12d",
     [E + "arrays-a-20261210", E + "pilot-c-20261209"]),
    ("REBIND", r"ensrbd_lat", "9c6d41d925a720be222ed22503e3ec1559b7f700", [E + "laterals139-rebind-20261215"]),
    ("FINALP", r"enspilotf(sp|o)_(main|repeat)", "9c6d41d925a720be222ed22503e3ec1559b7f700",
     [E + "final-members-20261210", E + "pilot-c-20261209"]),
]
WTOK = ["fs4-20261210b", "fs4_t0_"]      # T0 write tokens: a mapped package naming one STOPs
RTOK = [NPZ, BKG, F0B]                   # T0 read tokens: counted (INFO)
TESTPFX = ("test_", "mutants_", "plants_")   # mapped-package files the MAPS scan skips (rev 1.2)
# the fleet render: constants verbatim from fence_f1copy rev 1 (= fence_gen5d rev 1.2 = fence_dc rev 2)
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
            '  e=$(pf_epoch "$end" 2>/dev/null) || { echo -1; return; }']
SSH_CALL = [
    '  $CAFF "$PERL" -e \'alarm shift; exec @ARGV or exit 127\' "$wall" "$SSH" -F /dev/null -T -o ControlPath=none -o BatchMode=yes \\',
    '    -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=40 -o LogLevel=ERROR \\',
    '    -o ProxyJump=none -o ProxyCommand=none -o ForwardAgent=no -o StdinNull=no -o SessionType=default \\',
    '    -o User="$NUSER" -o IdentityFile="$KEY" -o CertificateFile="$CERT" -o IdentitiesOnly=yes "$host" "$rcmd" \\',
    '    < "$script" > "$OUT/$so" 2> "$OUT/$x.err.txt"']
STEP_CALL = 'step "$X" "$HOST_L" "$RCMD" "$SNAP" "$WALL"; rc=$?'
# the login (section 4)
SBATCH_LINE = '  if out=$(/usr/bin/env -i HOME="$NHOME" PATH="$JPATH" T0_LANES="$LANES" sbatch "$@" 2>&1); then rc=0; else rc=$?; fi'
SUBMITS = [
    ('  submit fs4_t0_smoke gpu_debug 2 00:30:00 "${SB[@]}" -N 2 -q debug --time=00:30:00 --job-name=fs4_t0_smoke --output="$OUT/%x_%j.out" \\',
     '    "$D/nd-unfolding/sbatch_fs4_t0.sh" smoke "$D" "$M" "$OUT" 0.60 "$F0B"'),
    ('  submit fs4_t0_full gpu_regular 8 01:10:00 "${SB[@]}" -N 8 -q regular --time=01:10:00 --job-name=fs4_t0_full \\',
     '    --output="$OUT/%x_%j.out" "$D/nd-unfolding/sbatch_fs4_t0.sh" full "$D" "$M" "$OUT" 7.2 gpu_regular 01:10:00')]
SB_LINE = "SB=(-A m3246_g -C gpu --gpus-per-node=4 --exclusive --no-requeue)"
SQUEUE_OK = ["  squeue -h -j \"$id\" -o '%i|%j|%T|%r|%S|%q|%l|%D' || echo \"squeue_rc=$?\"",
             "  q=$(squeue --me -h -o '%i %j' | awk '$2 ~ /^fs4_t0_/') || stop 3 \"squeue\""]
SCANCEL_OK = '  if scancel "$id"; then sc=0; else sc=$?; fi'
COV2D_LINES = ["sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop 3 \"sacct failed\"",
               "cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< \"$sa\") \\",
               '[ -z "$cv" ] || stop 3 "a cov2d job is unended: $cv"']
QUEUE_PY = ("  /usr/bin/env -i HOME=\"$NHOME\" PATH=/usr/bin:/bin \"$QBASH\" --noprofile --norc -c 'source \"$1/setup_salloc_env.sh\" "
            "> /dev/null 2>&1 && cd \"$1\" && python3 -c \"import lightgbm, scipy, numpy\" && python3 -B nd-unfolding/fs4_t0_queue.py "
            "--root \"$2\" --out \"$2\"' _ \"$D\" \"$OUT\"")
NPY_CALLS = ["  \"$NPY\" -I -c 'import hashlib, os, sys", "  if \"$NPY\" -I -c 'import sys",
             "  if v=$(\"$NPY\" -I -c 'import re, sys"]   # pins_ok; A2: the readback parser and quota_ok
TMP_LINES = ['T=$(mktemp -d "${TMPDIR:-/tmp}/fs4t0.XXXXXX") || stop 3 "mktemp -d"', "trap 'rm -rf -- \"${T:?}\"' EXIT"]
FETCH_TAR = 'tar -cf - "${f[@]}"'
JOB_HOME = "#SBATCH --export=ALL,HOME=/global/homes/j/josephrb"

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
        if l == "cat > \"$T/bound.sha256\" <<'SUMS'":
            out.append(l)
            skip = True
            continue
        if l.strip():
            out.append(l)
    return out


def names(x, t):
    """t names x: x not followed by a path-name character, nor by a period that continues a name (a sentence period
    ends the name; rev 1's lookahead treated every period as a name character and missed "x.")"""
    return re.search(re.escape(x) + r"(?![A-Za-z0-9_+-])(?!\.[A-Za-z0-9_])", t) is not None


def word(w, s):
    """w as a command word, outside double-quoted strings (messages)"""
    return re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(w), re.sub(r'"[^"]*"', '""', s)) is not None


def lits(text):
    return sorted(set(re.findall(r"/(?:global|pscratch)/[^\s\"'`)<>|;,]*", text)))


def body():
    # ---------------- 0. C and STEP_A_M on origin/main
    git("cat-file", "-e", C + "^{commit}")
    om = onmain(C)
    if not om:
        if TRIAL:
            print("TRIAL: C %s is not on origin/main (a trial)" % C)
        else:
            gate("C %s is not on origin/main" % C)
    if not onmain(STEP_A_M):
        gate("STEP_A_M %s is not on origin/main" % STEP_A_M)
    if subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", STEP_A_M, C]).returncode != 0:
        gate("STEP_A_M %s is not an ancestor of C" % STEP_A_M)
    raw = read_local(PROT_FILE)
    prot = [l.strip() for l in raw.decode().splitlines() if l.strip()]
    if not sha(raw).startswith(PROT_SHA) or len(prot) != 36 or len(set(prot)) != 36:
        gate("the 36 file does not hold 36 distinct paths at sha %s… (%s, %d lines)" % (PROT_SHA, sha(raw)[:16], len(prot)))
        return
    print("C %s | mode %s | trial %s | on origin/main %s | STEP_A_M %s | prot.txt %s (36)"
          % (C, MODE, TRIAL, om, STEP_A_M[:8], sha(raw)[:16]))

    # ---------------- 1. pins
    cb, lb, fb, jb = show(CON), show(LOG), show(FET), show(JOB)
    con, login, fetch = cb.decode(), lb.decode(), fb.decode()
    for nm, b, want in (("connect", cb, CON_SHA), ("login", lb, LOG_SHA), ("fetch", fb, FET_SHA), ("job script at C", jb, JOB_SHA),
                        ("job script at STEP_A_M", show(JOB, STEP_A_M), JOB_SHA)):
        if sha(b) != want:
            gate("1. %s is %s, not the GO's %s" % (nm, sha(b), want))
    if re.findall(r"^SL_SHA=(\S*)$", con, re.M) != [sha(lb)] or re.findall(r"^SF_SHA=(\S*)$", con, re.M) != [sha(fb)]:
        gate("1. connect's SL_SHA/SF_SHA are not login's/fetch's shas")
    gt = ast.parse(show(GEN).decode())
    gv = {}
    for n in gt.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            try:
                gv[n.targets[0].id] = ast.literal_eval(n.value)
            except ValueError:
                pass
    stepa = gv.get("STEP_A_M")
    tier3 = None
    for n in gt.body:   # TIER3 holds one f-string; rebuild it from STEP4
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "TIER3" and isinstance(n.value, ast.List):
            tier3 = []
            for el in n.value.elts:
                if isinstance(el, ast.Constant):
                    tier3.append(el.value)
                elif isinstance(el, ast.JoinedStr) and ast.unparse(el) == "f'{STEP4}/t0-fix/ratio-relocation.json'":
                    tier3.append(gv["STEP4"] + "/t0-fix/ratio-relocation.json")
                else:
                    tier3 = None
                    break
    closure = gv.get("CLOSURE")
    if stepa != STEP_A_M or tier3 is None or not isinstance(closure, list):
        gate("1. make_t0_fleet.py at C: STEP_A_M %s, TIER3 %s, CLOSURE %s not as read" % (stepa, tier3 is not None, type(closure).__name__))
        return
    bound = tier3 + ["nd-unfolding/%s.py" % m for m in closure]
    if len(bound) != NB_WANT or len(set(bound)) != NB_WANT:
        gate("1. BOUND has %d entries (%d distinct), not %d" % (len(bound), len(set(bound)), NB_WANT))
    want_sums = "".join("%s  %s\n" % (sha(show(f, STEP_A_M)), f) for f in bound)
    a = login.find("cat > \"$T/bound.sha256\" <<'SUMS'\n")
    z = login.find("SUMS\nNB=")
    got = login[a + len("cat > \"$T/bound.sha256\" <<'SUMS'\n"):z] if a >= 0 and z > a else None
    if got != want_sums:
        gate("1. login's SUMS block is not BOUND's blobs at STEP_A_M in order")
    moved = [f for f in bound if show(f) != show(f, STEP_A_M)]
    if moved:   # rev 1.8: the launcher pins blobs at M, and the job runs the deploy at M; C's copy is not what runs
        note("1. %d bound files differ between C and STEP_A_M (expected: the launcher reads blobs at M): %s" % (len(moved), moved[:4]))
    print("1. connect %s login %s fetch %s job %s: GO shas %s; SUMS = %d bound blobs at STEP_A_M %s; moved at C %d (NOTE)"
          % (sha(cb)[:8], sha(lb)[:8], sha(fb)[:8], sha(jb)[:8],
             all(sha(b) == w for b, w in ((cb, CON_SHA), (lb, LOG_SHA), (fb, FET_SHA), (jb, JOB_SHA))),
             len(bound), got == want_sums, len(moved)))
    wt = os.path.join(tempfile.mkdtemp(prefix="ft0wt-", dir=HERE_DIR), "wt")
    try:
        subprocess.run(["git", "-C", REPO, "worktree", "add", "--quiet", "--detach", wt, C], check=True, capture_output=True)
        r = subprocess.run([PYGEN, "-I", "-B", os.path.join(wt, GEN), "--check"], capture_output=True, text=True, cwd=wt,
                           timeout=300, env={"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"], "LC_ALL": "C"})
        last = (r.stdout.strip().splitlines() or [""])[-1]
        print("1. make_t0_fleet.py --check at C: rc %d [%s]" % (r.returncode, last[:100]))
        if r.returncode != 0 or last != "make_t0_fleet --check: OK (%d bound files)" % NB_WANT:
            gate("1. make_t0_fleet.py --check at C: rc %d [%s] %s" % (r.returncode, last[:80], r.stderr.strip()[-200:]))
    finally:
        subprocess.run(["git", "-C", REPO, "worktree", "remove", "--force", wt], capture_output=True)
        subprocess.run(["/bin/rm", "-rf", "--", os.path.dirname(wt)])
        if os.path.exists(os.path.dirname(wt)):
            gate("1. the temp worktree dir %s could not be removed" % os.path.dirname(wt))

    # ---------------- 2. the fleet render (fence_f1copy rev 1, verbatim but PF_SITES)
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
    code = code_lines(out)
    cj = "\n".join(code)
    if [l for l in code if l.lstrip().startswith("RCMD=")] != RCMDS:
        gate("3. the RCMDs are not exactly the two stated")
    if [l for l in code if l.startswith("HOST_L=")] != ["HOST_L=saul.nersc.gov"] or [l for l in code if l.startswith("SSH=")] != ["SSH=/usr/bin/ssh"]:
        gate("3. HOST_L is not saul.nersc.gov or SSH is not /usr/bin/ssh")
    if [l for l in code if re.search(r"\bFAM=", l)] != MODE_LINES:
        gate("3. the mode -> FAM/JOBN lines are not exactly the six stated")
    if code.count(TOKEN_LINE) != 1 or len([l for l in code if "ACK-COV2D" in l]) != 1:
        gate("3. the token check is not exactly the one ^ACK-COV2D-FS4T0${FAM}-<UTC>$ line")
    i = [k_ for k_, l in enumerate(code) if l == FAM_LINES[0]]
    if len(i) != 1 or code[i[0]:i[0] + len(FAM_LINES)] != FAM_LINES or cj.count("launch_by_utc=([0-9]{4}") != 1 \
            or cj.count("\\nfamilies=(-|[a-z0-9_]+(,[a-z0-9_]+)*)$'") != 1:
        gate("3. the window gate is not the rev-13 7-line block with families '-' for JOBN '-' and naming JOBN otherwise")
    ssh_lines = [l for l in code if '"$SSH"' in l]
    if ssh_lines != ['[ -x "$SSH" ] || { echo "REFUSED: no $SSH"; exit 3; }', SSH_CALL[0]]:
        gate("3. the uses of $SSH are not exactly the -x check and the one perl-walled call")
    i = [k_ for k_, l in enumerate(code) if l == SSH_CALL[0]]
    if len(i) != 1 or code[i[0]:i[0] + len(SSH_CALL)] != SSH_CALL:
        gate("3. the ssh call is not exactly the stated 5 lines")
    if [l for l in code if re.match(r"\s*step ", l)] != [STEP_CALL]:
        gate("3. step is not called exactly once, as %s" % STEP_CALL)
    for l_ in SNAP_LINES:
        if code.count(l_) != 1:
            gate("3. the bytes sent are not the snapshot that is hashed: missing %s" % l_[:60])
    kg = [l for l in code if word("ssh-keygen", l)]
    if kg != ['  out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null) || { echo -1; return; }']:
        gate("3. ssh-keygen is not used exactly once, inside certleft (%d uses)" % len(kg))
    if re.search(r"(?<![\w-])(scp|sftp|rsync)(?![\w-])", cj) or len(re.findall(r"(?<![\w$./-])ssh(?![\w-])", cj)) != 0:
        gate("3. another transfer or a bare ssh call in the launcher")
    for w in ("sbatch", "srun", "salloc", "scancel", "squeue", "sacct", "scontrol"):
        if word(w, cj):
            gate("3. the launcher calls %s itself" % w)
    if lits(cj):
        gate("3. /global or /pscratch literals in the launcher: %d (%d relate to the 36)" % (len(lits(cj)), len(rel(prot, lits(cj)))))
    print("3. launcher: one ssh to saul, RCMDs exact, token FS4T0${FAM} per mode, rev-13 lock with families rule, snapshot "
          "hashed then sent, ssh-keygen in certleft only, no Slurm call, no NERSC literal")

    # ---------------- 4. the login and the fetch
    a, z = login.find(CONST_BEGIN), login.find(CONST_END)
    if a < 0 or z < a or login[a + len(CONST_BEGIN):z].splitlines() != CONSTS:
        gate("4. login's constants block is not exactly the design's 12 lines")
    lc = code_lines(login)
    lj = "\n".join(lc)
    if lc.count("D=$OUT-deploy") != 1 or len([l for l in lc if re.match(r"\s*D=", l)]) != 1:
        gate("4. D is not exactly $OUT-deploy")
    if [l for l in lc if word("sbatch", l)] != [SBATCH_LINE]:
        gate("4. sbatch is not called exactly once, in submit under env -i")
    subs = [k_ for k_, l in enumerate(lc) if re.match(r"\s*submit ", l)]
    if [tuple(lc[k_:k_ + 2]) for k_ in subs] != SUBMITS:
        gate("4. the submit calls are not exactly fs4_t0_smoke (gpu_debug, 2, 00:30:00) and fs4_t0_full (gpu_regular, 8, 01:10:00)")
    if lc.count(SB_LINE) != 1 or len([l for l in lc if l.startswith("SB=")]) != 1:
        gate("4. SB is not exactly the GPU bind")
    if [l for l in lc if word("squeue", l)] != SQUEUE_OK or "--all" in lj:
        gate("4. squeue is not used exactly as -j \"$id\" and --me")
    if [l for l in lc if word("scancel", l)] != [SCANCEL_OK]:
        gate("4. scancel is not used exactly once, on \"$id\"")
    i = [k_ for k_, l in enumerate(lc) if l == COV2D_LINES[0]]
    if len(i) != 1 or lc[i[0]:i[0] + 2] != COV2D_LINES[:2] or lc[i[0] + 3] != COV2D_LINES[2]:
        gate("4. the cov2d-unended lines are not the arrays-a/F0 three")
    py = [l for l in lc if "python3" in l]
    if py != ["NPY=/usr/bin/python3", QUEUE_PY] or [l for l in lc if '"$NPY"' in l] != NPY_CALLS:
        gate("4. python is not only env -i (queue) and \"$NPY\" -I (pins_ok, readback, quota_ok): %d python lines" % len(py))
    if "PYTHONPATH" in lj or "/global/cfs" in login:
        gate("4. login names PYTHONPATH or /global/cfs")
    if lits(lj) != sorted({NHOME, OUT, NPZ, BKG, F0B}):
        gate("4. login's NERSC literals are not exactly the constants (%d)" % len(lits(lj)))
    wr = [l for l in lc if re.search(r"(?<![\w$/.-])(rm|mv|cp|ln|chmod|chown|touch|tee|dd|truncate|mkdir)(?![\w-])", l)]
    if wr != TMP_LINES[1:] or lc.count(TMP_LINES[0]) != 1:
        gate("4. login write tools other than the temp dir's trap, or no single mktemp line: %d" % len(wr))
    if [l for l in lc if re.search(r"\bgit\b.*\b(clone|checkout)\b", l)] != [
            '  git clone -q "$URL" "$D" || stop 3 "git clone"',
            '  git -C "$D" -c advice.detachedHead=false checkout -q --detach "$M" || stop 3 "git checkout M"']:
        gate("4. git clone/checkout are not exactly the deploy's two lines (into D)")
    if re.findall(r'^case "\$MODE" in (.*)$', lj, re.M)[:1] != ['deploy|queue|smoke|full) ;; *) stop 2 "unknown mode [$MODE]" ;; esac']:
        gate("4. login's modes are not exactly deploy|queue|smoke|full")
    fc = code_lines(fetch)
    fj = "\n".join(fc)
    if lits(fj) != [OUT] or [l for l in fc if word("tar", l)] != [FETCH_TAR]:
        gate("4. the fetch's literals are not OUT alone or its tar is not the one stdout tar")
    for w in ("rm", "mv", "cp", "ln", "chmod", "mkdir", "touch", "tee", "sbatch", "scancel", "srun", "python3", "git"):
        if word(w, fj):
            gate("4. the fetch uses %s" % w)
    print("4. login: constants exact, D=$OUT-deploy, one sbatch (env -i) in 2 submits, SB exact, squeue -j/--me, scancel $id, "
          "cov2d lines, python env -i / -I only, literals = constants; fetch: OUT only, one stdout tar, no write tool")

    # ---------------- 5. the job script at STEP_A_M
    job = show(JOB, STEP_A_M).decode()
    jl = lits(job)
    if jl != [NHOME] or job.count(JOB_HOME + "\n") != 1:
        gate("5. the job script's NERSC literals are not exactly HOME's export (%d)" % len(jl))
    jc = "\n".join(code_lines(job))
    for w in ("sbatch", "scancel", "salloc", "ssh", "scp", "rsync"):
        if word(w, jc):
            gate("5. the job script calls %s" % w)
    print("5. job script at STEP_A_M: NERSC literal = HOME's export only; no sbatch/scancel/ssh")

    # ---------------- 6. paths vs the 36 and the union at C
    blits = set()
    for f in bound:
        blits.update(lits(show(f, STEP_A_M).decode("utf-8", "replace")))
    for f in git("ls-tree", "-r", "--name-only", C, PKG + "/").decode().split():
        if "/reads/" not in f:
            blits.update(lits(show(f).decode("utf-8", "replace")))
    blits = {x.rstrip("/.") for x in blits if x.rstrip("/.") not in ("/global", "/pscratch")}
    written = [OUT, D]
    read = sorted({NPZ, BKG, F0B} | blits - set(written))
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
    h_w = rel(allp, written)
    h_r = [x for x in rel(allp, read) if x[0] != "PROTECTED-UNDER"]
    h_a = [x for x in rel(allp, anc) if x[0] != "PROTECTED-UNDER"]
    h_wu = [x for x in rel(allp, written) if x[0] == "PROTECTED-UNDER"]
    for tag, hh in (("written", h_w), ("read", h_r), ("ancestors (at or under a protected path)", h_a)):
        if hh:
            gate("6. %s vs the 36 + union: %d %s" % (tag, len(hh), kinds(hh)))
    print("6. vs the 36 and the union at C (%d entries / %d files): written %d, read %d (incl. %d literals of bound/package files), "
          "ancestors %d: %s" % (len(union), len(files), len(written), len(read), len(blits), len(anc),
                                "none" if not (h_w or h_r or h_a) else "HITS"))
    r_above = [x for x in rel(allp, read) if x[0] == "PROTECTED-UNDER"]
    if r_above:
        note("6. read literals that are ancestors of a protected path (directory names in code, not reads of it): %d" % len(r_above))

    # ---------------- 7. atime-named files at C
    ls = git("ls-tree", "-r", C).decode()
    at = [(l.split()[2], l.split("\t", 1)[1]) for l in ls.splitlines() if "atime" in l.split("\t", 1)[1].lower()]
    toks = (("OUT", OUT), ("D", D), ("FS4", "fs4-20261210b"), ("F0B", F0B), ("NPZ", NPZ), ("BKG", BKG))
    hits = {}
    for bs, path in at:
        t = git("cat-file", "blob", bs).decode("utf-8", "replace")
        hit = tuple(sorted(k_ for k_, w in toks if names(w, t)))
        if hit:
            hits[path] = hit
    print("7. atime-named files at C: %d; naming a T0 token: %d (NAMED %d)" % (len(at), len(hits), len(set(hits) & set(NAMED))))
    for p_, hit in sorted(hits.items()):
        if p_ not in NAMED:
            gate("7. an atime-named file names a T0 token and is not NAMED: %s %s" % (p_, list(hit)))
        elif hit != tuple(sorted(NAMED[p_])):
            gate("7. a NAMED atime-named file names other than its tokens: %s %s, NAMED to %s" % (p_, list(hit), list(NAMED[p_])))
        else:
            print("   NAMED %s: %s" % (p_.rsplit("/", 2)[-2], list(hit)))
    for p_ in sorted(set(NAMED) - set(hits)):
        gate("7. a NAMED atime-named file names no T0 token at C (stale): %s" % p_)

    # ---------------- 8. the pair table
    r2 = [l.split("\t") for l in read_local(PAIRS).decode().splitlines() if "\tR2-LL5D-STAGE\t" in l]
    if len(r2) != 1 or r2[0][0] != R2_LEFT or not all(re.search(r2[0][1], j) for j in ("fs4_t0_smoke", "fs4_t0_full")) \
            or any(re.search(r2[0][0], j) for j in ("fs4_t0_smoke", "fs4_t0_full")):
        gate("8. R2-LL5D-STAGE is not one row with the LL5D left side and a right side matching fs4_t0_smoke/fs4_t0_full")
    else:
        print("8. pair table: R2-LL5D-STAGE holds fs4_t0_smoke/fs4_t0_full on its right against %s" % R2_LEFT)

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
    active = {}
    for name, rx, commit, dirs in MAPS:
        if not any(re.fullmatch(rx, fam) for _, fam in live):
            continue
        if not onmain(commit):
            gate("9. %s map: %s is not on origin/main" % (name, commit[:8]))
            continue
        pall = [x for d in dirs for x in git("ls-tree", "-r", "--name-only", commit, d + "/").decode().splitlines()
                if not re.search(r"/read-[^/]*/", x)]
        pf_ = [x for x in pall if not x.rsplit("/", 1)[-1].startswith(TESTPFX)]
        ptest = sorted(set(pall) - set(pf_))
        th = sum(1 for x in ptest if any(q in show(x, commit).decode("utf-8", "replace") for q in WTOK))
        if th:
            note("9. %s map: %d of %d test_/mutants_/plants_ files at %s name a T0 write token (not scanned: never run in a job)"
                 % (name, th, len(ptest), commit[:8]))
        texts = {x: show(x, commit).decode("utf-8", "replace") for x in pf_}
        wh = sorted({"%s: %s" % (os.path.basename(x), q) for x, t in texts.items() for q in WTOK if q in t})
        rh = sum(1 for t in texts.values() if any(q in t for q in RTOK))
        if not pf_ or wh:
            gate("9. %s map: the package at %s names a T0 write token (%d) or is empty (%d files): %s" % (name, commit[:8], len(wh), len(pf_), wh[:4]))
        else:
            active[name] = (rx, commit)
            print("9. %s map ACTIVE at %s: %d package files name no T0 write token; %d name a T0 read input (INFO: readers coexist)"
                  % (name, commit[:8], len(pf_), rh))
    for jid, fam in live:
        if re.search(R2_LEFT, fam):
            gate("9. live LL5D job %s (%s): R2, no T0 window while one is queued or running" % (jid, fam))
        elif fam.startswith("fs4_t0_"):
            gate("9. live T0 job %s (%s): end it (TERMINAL in the ledger) before this window" % (jid, fam))
        else:
            mp = [n for n, (rx, c) in active.items() if re.fullmatch(rx, fam)]
            if mp:
                print("9. live %s %s: %s mapped at %s" % (jid, fam, mp[0], active[mp[0]][1][:8]))
            else:
                gate("9. live job %s (%s) has no map in this fence" % (jid, fam))
    if MODE in ("smoke", "full"):
        note("FAMILIES fs4_t0_%s: the guard also pair-refuses R2 for this window" % MODE)
    else:
        note("FAMILIES '-': the window guard never pair-refuses '-'; this fence is the only live-job check for this window")


try:
    body()
except Exception as e:   # fail closed
    gate("fence error: %s: %s" % (type(e).__name__, str(e)[:300]))
if gates:
    print("RESULT: %sSTOP (%d gates)" % ("TRIAL " if TRIAL else "", len(gates)))
    sys.exit(1)
print("RESULT: %sCLEAR" % ("TRIAL " if TRIAL else ""))
sys.exit(0)
