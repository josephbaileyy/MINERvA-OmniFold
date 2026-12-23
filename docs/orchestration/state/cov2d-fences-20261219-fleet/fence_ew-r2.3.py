"""cov2d FENCE_OUT for tier3-design's E witness (fix-study step 4, e-witness/), DEPLOY, SUBMIT and FETCH modes.

REV 2.3 (2026-12-18, DIR-RULING-EWFETCH-DIAG-A-1218 (B); tier3 #2316, the srun fix, M a6f13082 on origin/main): job
63414737's first srun step started with an EMPTY environment (#SBATCH --export=NIL sets SLURM_EXPORT_ENV=NIL, which srun
reads as its own export mode); DIR-RULING-EW-SRUN-EXPORT-1218 puts --export=ALL on the SRUN array, and the deploy, stage
and W move to dated 20261218 names (the login refuses an existing deploy/stage, the job an existing W). Changes:
  - pins: connect/login/fetch at M and the job script (JOB_SHA); the login's branch and function pins are unchanged
    (their bytes did not move); ENV_BLOCK, D_EW, STAGE_EW, W_EW carry the 20261218 roots;
  - DEPLOY_M is M: a NEW deploy at M precedes the SUBMIT. Section 6 no longer names one receipt directory: it needs
    EXACTLY ONE committed receipts/deploy-*/s.out.txt at C whose DEPLOY-OK line is DEPLOY_M with this D and STAGE (with
    that directory's s-rc.txt 0), so --mode submit STOPs until the new deploy's receipt is committed;
  - section 9: the job's SRUN array must carry --export=ALL (named check), and its exact line follows the job at M;
  - section 13 is a function shared by SUBMIT and FETCH; E write tokens now name both the 20261215 and 20261218 roots;
  - NEW --mode fetch (families '-'; the connect's M argument is a job id, so C is the launcher's checkout): sections
    0-5 at C, then
     14. the connect's FETCH lines (FAM=FETCH, JOBN=-, the job-id regex, RCMD "exec timeout -k 10 900 nice -n 19 bash -s
         $JOB", families exactly '-') and its member check (MRE: the fixed list under W/STG, the fetch's own names; no
         ../ ./ ; every member a regular file; the pass-check line);
     15. the fetch body (fetch_e_witness.sh at C): one { ...; exit; } group with exec < /dev/null; the job-id regex, the
         inside-a-job refusal, sacct one record, name ew_witness and the ended check, in that order before the listing;
         the listing only `ls -laR "$W" "$STG"`; the tar only of the fixed list, each a regular non-link file; no
         rm/mv/cp/chmod/chown/mkdir/ln/touch/tee/dd/rsync/sbatch/srun/scancel/salloc/hsi/htar; every `>` redirect goes to
         a file descriptor (no write into the cluster tree); BASE/W/STG are the login's roots; its only /global|/pscratch
         literal is BASE;
     16. BASE/W/STG vs the 36 + the union: W and STG EQUAL/UNDER/ABOVE any entry is a gate (count only); BASE is a
         user root (ABOVE counted); the fetch text names no protected or union entry in either form (with or without the
         leading slash);
     13. live jobs, as for SUBMIT (an ew_witness job must be TERMINAL in the ledger before its FETCH window).
REV 2.2 (2026-12-18, DIR-RULING-EW-QOS-B-1218; tier3 lane/ew-qos-debug-20261218 882c409d): the 09:44Z SUBMIT was
refused at sbatch ("Job request does not match any supported policy"): the request was the job header's
`#SBATCH --qos=gpu_debug`, a name Perlmutter only READS BACK; a GPU debug job is requested as -C gpu -q debug. Fix (B):
the login's ONE submit call passes `-q debug` on the sbatch CLI before the script (the CLI overrides the header). The
login and connect are re-pinned (connect: SL_SHA only) and SUBMIT_BRANCH_SHA follows the new branch bytes (refs_ok,
submit(), none_queued unchanged). Section 8's exact submit call carries `-q debug`; its QOS field
'gpu_debug|gpu_debug_[a-z0-9]+' is the READBACK pattern only. Section 9 requires the SUBMITTABLE FORM: exactly one QOS
option on the submit call's sbatch CLI and it is `-q debug`; a QOS option naming gpu_debug (-q gpu_debug, --qos=gpu_debug,
...) is a gate; no CLI QOS option is a gate (the header's gpu_debug would be the request); the job header keeps
`#SBATCH --constraint=gpu` (checked by name) and no CLI -C/--constraint other than gpu. The header's
`#SBATCH --qos=gpu_debug` stays in the exact header list as reviewed bytes (the sbatch file is bound at DEPLOY_M and
unchanged), documented as OVERRIDDEN by the CLI, not as the request. NAMED_SPEC and every other section are unchanged.
Deploy mode: sections 0-5 now pin the 882c409d connect/login, so --mode deploy is rev 1's code with these two pins moved
(rev 1's byte-identical output holds only for the old login/connect, i.e. r2/r2.1).
REV 2.1 (2026-12-18, DIR-RULING-EW-NAMED-ATIME-1218): section 11's NAMED is filled for SUBMIT only, per the ruling
(DIR-RULING-FINALP-ATIME-LL5D-20261216 extended to EW SUBMIT; basis DIR-RULING-F0SMOKE-NAMED-20261217, REF-G1 reliance
closed): NAMED_SPEC names exactly 5 records, each with a placeholder list resolved AT RUN TIME from the job's own
candidates (pins.json at DEPLOY_M), never a literal, each placeholder to EXACTLY ONE candidate (0 or >1: a gate); a
NAMED record may name only its resolved list; a NAMED record naming none is stale (a gate); any other atime-named record
naming an E candidate still gates (MS r1.1's mechanism). --mode deploy is unchanged (rev 1's sections and lines). Per the
same ruling (a), the login's missing cov2d-unended sacct refusal stays a NOTE: the EW README's known-differences list
carries the gap (owner tier3-design).
REV 2 (2026-12-18, omni-fleet, cov2d DRAFT): `--mode deploy|submit`. --mode deploy is rev 1 (below) unchanged: the same
sections 0-5 and the same printed lines. --mode submit runs sections 0-5 at C (the launcher's checkout, origin/main) and
then 6-13 (the SUBMIT window: families ew_witness; one sbatch of the deploy's sbatch_e_witness.sh):
  6. the deploy: DEPLOY_M is the M the committed DEPLOY receipt at C names (DEPLOY-OK, s-rc 0), on origin/main (--trial:
     a TRIAL line) and an ancestor of C; it is the connect's M for SUBMIT (the login's bound_ok wants the deploy's HEAD);
     each bound row of the login is its blob at DEPLOY_M and at C;
  7. connect: the SUBMIT mode line (FAM=SUBMIT; JOBN=ew_witness), the families case (the window must name ew_witness);
     no sbatch/scancel/srun/salloc in the launcher's code;
  8. login: the submit branch and refs_ok/submit()/none_queued are the reviewed texts (pins) and, structurally: the
     order bound_ok, stage, W absent, refs_ok, none_queued, ONE submit, SUBMIT-OK; the branch names no write tool; the
     one submit call is ew_witness / gpu_debug ERE / 1 node / 00:30:00 / D's sbatch_e_witness.sh with no option; the
     sbatch (env -i), scancel ("$id") and squeue (-j "$id", --me) lines are exactly the reviewed ones; the readback test;
  9. the job script at DEPLOY_M: its sha; the #SBATCH lines exactly (m3246_g, gpu, gpu_debug, 1 node, exclusive,
     no-requeue, 0:30:00, ew_witness, export NIL, out/err in STAGE); the in-job guards; no sbatch/scancel/salloc; srun
     only the one SRUN array; rm only /dev/shm/ew-$JOB; mkdir only under W and /dev/shm/ew-; its /global|/pscratch
     literals exactly W, STAGE, the ROOT628 python, HOME, SCRATCH; W/STAGE/D equal the login's;
 10. paths vs the 36 + the union (cov2d_protected_paths in *.json at C): written (W, STAGE), read (D, the two reference
     deploys and roots of pins.json at DEPLOY_M, every /global|/pscratch literal of pins.json, the bound files at
     DEPLOY_M, the package at C, setup_salloc_env.sh at each reference pin) and every ancestor: EQUAL/UNDER STOPs;
 11. atime-named files at C naming an E candidate (W, STAGE, D, D0, D1, the roots, every pins.json literal; fence_t0's
     name matcher): rev 2 had NAMED EMPTY (every such file a gate); rev 2.1 NAMES the ruling's 5 records (above); the
     three LL5D pilot-part records are reported with the candidate labels each names;
 12. the pair table: R2-LL5D-STAGE's right side matches ew_witness, its left is the LL5D families;
 13. live jobs: fenced-jobs.tsv minus TERMINAL ledger rows; an LL5D (R2-left) or ew_witness job STOPs; any other needs
     one of fence_t0 rev 1.6's four maps whose package names no E write token (e-witness-20261215, ew_witness).
COUNT-ONLY: no protected or union entry is printed by sections 6-13 (relation counts; candidate LABELS in 11).

REV 1 (2026-12-15, omni-fleet). Scope: the DEPLOY window only (families '-', no Slurm). SUBMIT and FETCH need their own
fence revs (SUBMIT also waits for the R2-LL5D-STAGE pair row +ew_witness, the director 2026-12-15).
cov2d read connect_e_witness.sh (c1eef1a3) and login_e_witness.sh (0c8955cb) at 93b0d63f line by line on 2026-12-15;
the reviewed bytes are pinned below and every check is also structural, so a plant that moves a byte must trip a check
that names what moved:
  0. M is on origin/main (--trial: a TRIAL line; the last line then reads "RESULT: TRIAL ...");
  1. pins: the three scripts at M are the reviewed shas; connect's SL_SHA/SF_SHA are login's/fetch's; login-pins.txt at M
     lists connect_e_witness.sh ACTIVE exactly once; each bound row of the login is its blob at M (5 rows);
  2. connect: the fleet render undone (portability block = portable.sh at M, power block = power_linux.sh at M, the
     two call sites back, no pf_/pp_ left); then ONE ssh call carrying -F /dev/null and the fixed -o set; host saul;
     exactly the two fixed RCMDs; the deploy mode line (FAM=DEPLOY; JOBN=-); the EW token regex line; the lock gate (a
     regular non-link window.lock, exactly one block whose first line is token=, the 7-line rev-13 form, launch_by
     ahead, families exactly '-' for a no-job mode); certleft from `local out` on is F0's C10 body; one step;
  3. login: the environment block is the reviewed one (D, STAGE, W, URL, NHOME, JPATH, NPY); modes only deploy|submit;
     `exec < /dev/null` and the not-inside-a-job gate; the deploy branch and bound_ok are the reviewed text; the deploy
     branch refuses if D or STAGE exist, clones only into "$D", makes only "$STAGE", and names no sbatch/scancel/rm/
     hsi/chmod/mv/ln; the only rm in the login is the trap on its own mktemp dir;
  4. every NERSC path literal in the package's code (.sh/.py/pins.json; tests, mutants and receipts excluded) vs cov2d's
     36 protected paths: EQUAL/UNDER = STOP; ABOVE = listed;
  5. the portable block maps LOCK on Linux to exactly this guard's /home/agent/.cov2d/window.lock.
The last line is exactly one "RESULT: CLEAR" or "RESULT: STOP (n finding(s))"; rc 0 / 3; any exception fails closed
with one RESULT: STOP line (rc 2).

usage: python3 -I -B fence_ew-r2.py M --mode deploy|submit [--trial]      (SUBMIT: M is C, the launcher's checkout)
"""
import hashlib
import os
import re
import subprocess
import sys

REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
HERE_DIR = os.path.dirname(os.path.abspath(__file__))
PKG = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/"
       "e-witness")
PROT_FILE = os.path.join(HERE_DIR, "prot.txt")
PROT_SHA = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"
PIN = {"connect_e_witness.sh": "c270157797d17cb58a5162f28d8abe1b5dbc716facaf3f3c1f452965688a4a04",
       "login_e_witness.sh": "254eeb02ccdce472ba198b1e1b2db5c1bf30b436f02e1a5933ac9c16936c94bd",
       "fetch_e_witness.sh": "f50d96cfa1ab61a53aecb910451279e3cc2f6bb34fccbe54ea7a374685451f5a"}
LOGIN_PINS = "docs/orchestration/login-pins.txt"
USER_ROOTS = ("/pscratch/sd/j/josephrb", "/global/cfs/cdirs/m3246/josephrb", "/global/homes/j/josephrb", "/home/j/josephrb")
# fleet render (as fence_dc rev 2)
FP = "docs/orchestration/fleet-power"
PORT_SHA = "acc58daa4a6b8a8bdd72200d3b33f0e9664e3573433e020921a0639c621977cb"
POWER_SHA = "80966cfabac077300511384c3e11ea66407fcdbf87aab46c83560d7337c3c1e4"
PORT_BEGIN = "# >>> fleet portability: rendered from %s/portable.sh sha256 %s; do not hand-edit\n" % (FP, PORT_SHA)
PORT_END = "# <<< fleet portability\n"
POWER_BEGIN = "# >>> fleet power predicate: rendered from %s/power_linux.sh sha256 %s; do not hand-edit\n" % (FP, POWER_SHA)
POWER_END = "# <<< fleet power predicate\n"
POWER_HEAD = 'pp_os=$(/usr/bin/uname -s) || pp_os=\ncase "$pp_os" in\nDarwin)\n'
POWER_MID = ";;\nLinux)\nPP_REPO=$HERE\n"
POWER_TAIL = ';;\n*) echo "REFUSED: power: unsupported OS"; exit 3 ;;\nesac\n' + POWER_END
CALL_SITES = (('st=$(pf_stat_mp "$cur")', 'st=$("$STAT" -f \'%u %Mp%Lp\' "$cur")'),
              ('e=$(pf_epoch "$end" 2>/dev/null)', 'e=$(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s 2>/dev/null)'))
GUARD_LOCK = "/home/agent/.cov2d/window.lock"
LOCK_MAP = '[ "$LOCK" = /Users/josephbailey/.cov2d/window.lock ] && LOCK=' + GUARD_LOCK
# section 2: connect
F0_M = "6427c175d1b0b8db4ce791501e2c956cd30903ae"
F0_CON = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/stage/"
          "connect_f0_stage.sh")
SSH_TOKENS = ("-F /dev/null", "-T", "-o ControlPath=none", "-o BatchMode=yes", "-o ProxyJump=none",
              "-o ProxyCommand=none", "-o ForwardAgent=no", "-o IdentitiesOnly=yes", '-o User="$NUSER"',
              '-o IdentityFile="$KEY"', '-o CertificateFile="$CERT"')
RCMDS = ('    RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $MODE $M"',
         '    RCMD="exec timeout -k 10 900 nice -n 19 bash -s $JOB" ;;')
CON_LINES = (
    "      deploy) FAM=DEPLOY; JOBN=- ;;",
    '[[ "$TOKEN" =~ ^ACK-COV2D-EW${FAM}-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: the token is not a cov2d ACK-COV2D-EW${FAM}- token"; exit 2; }',
    '[ -f "$LOCK" ] && [ ! -L "$LOCK" ] || { echo "REFUSED: no held cov2d window with token $TOKEN (no window.lock)"; exit 3; }',
    "blk=$(/usr/bin/awk -v t=\"token=$TOKEN\" 'BEGIN { RS = \"\"; FS = \"\\n\" } $1 == t { n++; b = $0 } END { if (n != 1) exit 1; print b }' \"$LOCK\") \\",
    "LRE=$'^token=[^\\n]+\\nlane=[^\\n]*\\nissued_utc=[^\\n]*\\nlaunch_by_utc=([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)\\nreserve=[^\\n]*\\nfence=[^\\n]*\\nfamilies=(-|[a-z0-9_]+(,[a-z0-9_]+)*)$'",
    '[[ "$blk" =~ $LRE ]] || { echo "REFUSED: the window block for $TOKEN is not the 7-line rev-13 form"; exit 3; }',
    '[[ "$now" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] && [ "${lb//[!0-9]/}" -gt "${now//[!0-9]/}" ] || { echo "REFUSED: the window\'s launch_by_utc $lb is not ahead of $now"; exit 3; }',
    "if [ \"$JOBN\" = - ]; then",
    "  [ \"$fams\" = - ] || { echo \"REFUSED: this mode submits nothing, so the window's families must be '-', not $fams\"; exit 3; }",
)
# section 3: login (the reviewed text, 2026-12-15)
ENV_BLOCK = """# --- environment-bound constants (the test rewrites only this block)
D=/pscratch/sd/j/josephrb/e-witness-20261218-deploy
STAGE=/pscratch/sd/j/josephrb/e-witness-20261218-stage
W=/pscratch/sd/j/josephrb/e-witness-20261218
URL=https://github.com/josephbaileyy/MINERvA-OmniFold.git
NHOME=/global/homes/j/josephrb
JPATH=/usr/bin:/bin
NPY=/usr/bin/python3
# --- end of the block
"""
DEPLOY_BRANCH_SHA = "755a9ad6456d8663b8a0a044050cc2c977e4d8f4f37308518f7e9d14de0aa0e0"   # the deploy) ... ;; branch as reviewed at 93b0d63f
BOUND_OK_FN_SHA = "4311e4bd5d98532b90d1bdae66010a3a40acef714178ceee920c95d14e076bd2"     # bound_ok() as reviewed at 93b0d63f
DEPLOY_BANNED = re.compile(r"(?<![A-Za-z_./-])(sbatch|scancel|rm|hsi|htar|chmod|chown|mv|ln|cp|rsync|salloc|srun)(?=\s|$|;|\))")
LIT = re.compile(r"(/(?:pscratch|global|dvs_ro|home/j)[A-Za-z0-9._+/{}$-]*)")
findings = []


def bad(msg):
    findings.append(msg)
    print("FINDING:", msg)


def git(*a):
    return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, check=True).stdout


def sha(b):
    return hashlib.sha256(b).hexdigest()


def under(a, b):
    return a == b or a.startswith(b.rstrip("/") + "/")


def code_lines(sh):
    return [l for l in sh.splitlines() if l.strip() and not l.lstrip().startswith("#")]


def logical(sh):
    out, buf = [], ""
    for l_ in code_lines(sh):
        s = l_.rstrip()
        if s.endswith("\\"):
            buf += s[:-1] + " "
        else:
            out.append(buf + s)
            buf = ""
    if buf:
        out.append(buf)
    return out


def fn_body(sh, name):
    m = re.search(r"(?ms)^%s\(\) \{.*?^\}$" % re.escape(name), sh)
    return m.group(0) if m else None


def from_local_out(body):
    k = body.find("  local out\n") if body else -1
    return body[k:] if k >= 0 else None


def deploy_branch(lg):
    m = re.search(r"(?ms)^deploy\)\n.*?;;\n(?=submit\))", lg)
    return m.group(0) if m else None


def unrender(con, port, power):
    probs = []
    for tag, b, e in (("portability", PORT_BEGIN, PORT_END), ("power", POWER_BEGIN, POWER_END)):
        if con.count(b) != 1 or con.count(e) != 1:
            probs.append("2. the %s block's BEGIN/END lines occur %d/%d times, not once (or name another helper sha)"
                         % (tag, con.count(b), con.count(e)))
    if probs:
        return None, probs
    a, z = con.index(PORT_BEGIN), con.index(PORT_END)
    if not con[:a].endswith("\n# --- end of the block\n"):
        probs.append("2. the portability block is not right after `# --- end of the block`")
    if con[a + len(PORT_BEGIN):z] != port:
        probs.append("2. the portability block's body is not portable.sh at M byte for byte")
    con = con[:a] + con[z + len(PORT_END):]
    a = con.index(POWER_BEGIN)
    z = con.index(POWER_END) + len(POWER_END)
    blk = con[a:z]
    h = len(POWER_BEGIN) + len(POWER_HEAD)
    k = blk.find(POWER_MID, h)
    darwin = blk[h:k] if blk.startswith(POWER_BEGIN + POWER_HEAD) and k > 0 else None
    if darwin is None or blk != POWER_BEGIN + POWER_HEAD + darwin + POWER_MID + power + POWER_TAIL:
        probs.append("2. the power block is not BEGIN + the Darwin lines + power_linux.sh at M + the fixed tail")
        return None, probs
    con = con[:a] + darwin + con[z:]
    for new, old in CALL_SITES:
        if con.count(new) != 1:
            probs.append("2. call site %r occurs %d times, not once" % (new, con.count(new)))
        con = con.replace(new, old)
    left = re.findall(r"\bp[fp]_\w+", con)
    if left:
        probs.append("2. fleet names left after unrendering: %s" % sorted(set(left))[:5])
    return con, probs



# ======================================================================================================================
# REV 2: the SUBMIT mode (sections 6-13). Everything above is rev 1 byte for byte except the usage line and the mode
# switch in main(); --mode deploy runs exactly rev 1's sections 0-5 and prints exactly rev 1's lines.
# ======================================================================================================================
import json  # noqa: E402  (rev 2; rev 1's imports above are unchanged)
import shlex  # noqa: E402  (rev 2.2)

# 6. the deploy: the connect's M for SUBMIT is the M the DEPLOY cloned (login bound_ok: the deploy's HEAD == M)
DEPLOY_M = "a6f13082d3f939ca0d0ac0cc8d4d6092651d5f48"   # rev 2.3: the NEW deploy's M (tier3 #2316); its receipt must be committed at C
DEPLOY_RCPT_RE = re.compile(re.escape(PKG) + r"/receipts/deploy-[^/]+/s\.out\.txt")
D_EW = "/pscratch/sd/j/josephrb/e-witness-20261218-deploy"
STAGE_EW = "/pscratch/sd/j/josephrb/e-witness-20261218-stage"
W_EW = "/pscratch/sd/j/josephrb/e-witness-20261218"
NHOME_EW = "/global/homes/j/josephrb"
# 7. connect, the SUBMIT lines (the reviewed text, 2026-12-18)
CON_SUBMIT_LINES = (
    "      submit) FAM=SUBMIT; JOBN=ew_witness ;;",
    "lb=${BASH_REMATCH[1]}; fams=${BASH_REMATCH[2]}",
    "else",
    '  case ",$fams," in *",$JOBN,"*) ;; *) echo "REFUSED: the window\'s families ($fams) do not name $JOBN"; exit 3 ;; esac',
)
JOB_WORDS = ("sbatch", "scancel", "srun", "salloc")
# 8. login, the SUBMIT side (function and branch texts as reviewed at C 2026-12-18; generated pins)
SUBMIT_BRANCH_SHA = "7f7d144f43061576fbefe01653cb684823dfb8d14f248ad6ece6d402e0bc38ae"
REFS_OK_FN_SHA = "caec7f6e31f07ff78fd7c258c323efdb677f8cbbbee11798f8cee7487012a892"
SUBMIT_FN_SHA = "600103891aeb882b23ca9fbec79e9201228ae5fb562b1a3b9f90c15f444e8855"
NONE_QUEUED_FN_SHA = "ac5d29da680b18d5ba3f218fe4c3c826e70d4c1d76546c7e47caefaaa8fe7245"
# rev 2.2: -q debug on the sbatch CLI is the request; the QOS field is the READBACK pattern (Slurm reports gpu_debug)
SUBMIT_CALL = ("  submit ew_witness 'gpu_debug|gpu_debug_[a-z0-9]+' 1 00:30:00 -q debug "
               "\"$D/$PKG/sbatch_e_witness.sh\" \"$D\" \"$M\"")
QOS_OPT = re.compile(r"^(?:-q(?P<a>.*)|--qos(?:=(?P<b>.*))?)$")     # -q X, -qX, --qos X, --qos=X
CON_OPT = re.compile(r"^(?:-C(?P<a>.*)|--constraint(?:=(?P<b>.*))?)$")
SUBMIT_ORDER = ("  bound_ok",
                '  [ -d "$STAGE" ] && [ ! -L "$STAGE" ] || stop 3 "no stage $STAGE (deploy first)"',
                '  [ ! -e "$W" ] && [ ! -L "$W" ] || stop 3 "$W exists (a fresh witness root only)"',
                "  refs_ok", "  none_queued", SUBMIT_CALL, '  echo "SUBMIT-OK M=$M" ;;')
SUBMIT_BANNED = re.compile(r"(?<![A-Za-z_./-])(sbatch|scancel|srun|salloc|rm|hsi|htar|chmod|chown|mv|ln|cp|rsync|mkdir|"
                           r"git|touch|tee|dd)(?=\s|$|;|\))")
LG_SBATCH = ['  out=$(/usr/bin/env -i HOME="$NHOME" PATH="$JPATH" sbatch "$@" 2>&1); rc=$?']
LG_SCANCEL = ['  scancel "$id"; echo "scancel_rc=$?"']
LG_SQUEUE = ["  squeue -h -j \"$id\" -o '%i|%j|%T|%r|%S|%q|%l|%D'",
             "  q=$(squeue --me -h -o '%i %j' | awk '$2 == \"ew_witness\"') || stop 3 \"squeue\""]
LG_READBACK = ('  if [ "$rc" = 0 ] && [ "$i" = "$id" ] && [ "$j" = "$jn" ] && [[ $q =~ ^($qre)$ ]] && '
               '[[ $n =~ ^$nn(-$nn)?$ ]] && [ "$t" = "$tl" ]; then')
# 9. the job script (sbatch_e_witness.sh, a bound file: its bytes at DEPLOY_M are what the deploy runs)
JOB_REL = PKG + "/sbatch_e_witness.sh"
JOB_SHA = "5b714f213309f7cb9424cbc82bbdced8c2f0ac747adb6d0302d965f7e6bd0be7"
# rev 2.2: the header's --qos=gpu_debug is OVERRIDDEN by the login's CLI -q debug (section 9's submittable form); it
# stays in this exact list only because the bound sbatch bytes at DEPLOY_M carry it. The REQUEST is -C gpu + -q debug.
SBATCH_WANT = ["#SBATCH --account=m3246_g", "#SBATCH --constraint=gpu", "#SBATCH --qos=gpu_debug", "#SBATCH --nodes=1",
               "#SBATCH --exclusive", "#SBATCH --no-requeue", "#SBATCH --time=0:30:00", "#SBATCH --job-name=ew_witness",
               "#SBATCH --export=NIL", "#SBATCH --output=%s/slurm-%%j.out" % STAGE_EW,
               "#SBATCH --error=%s/slurm-%%j.err" % STAGE_EW]
JOB_GUARDS = (
    '    [ "${SLURM_JOB_NUM_NODES:-}" = 1 ] || { echo "[ew] STOP: not one node" >&2; exit 2; }',
    '    [ "${SLURM_JOB_NAME:-}" = ew_witness ] || { echo "[ew] STOP: job name ${SLURM_JOB_NAME:-}" >&2; exit 2; }',
    '    [[ "$q" = QOS=gpu_debug || "$q" =~ ^QOS=gpu_debug_ ]] || { echo "[ew] STOP: $q is not gpu_debug" >&2; exit 2; }',
    '    [ "$t" = TimeLimit=00:30:00 ] || { echo "[ew] STOP: $t is not 00:30:00" >&2; exit 2; }',
    '[ ! -e "$W" ] || { echo "[ew] STOP: $W exists (a fresh root only)" >&2; exit 2; }',
    "W_DECLARED=" + W_EW,
    "STAGE_DECLARED=" + STAGE_EW,
)
JOB_SRUN = '    SRUN=(srun --export=ALL --nodes=1 --ntasks=1 --cpus-per-task="$((LANES_N * THREADS))" --cpu-bind=none --exclusive --gres=none)'   # rev 2.3: --export=ALL (DIR-RULING-EW-SRUN-EXPORT-1218)
JOB_RM = ['wait; rm -rf "/dev/shm/ew-$JOB"\'']
JOB_LITS = sorted(["/global/*", NHOME_EW, NHOME_EW + "/.conda/envs/root_6_28/bin/python3", "/pscratch/*",
                   "/pscratch/sd/j/josephrb", W_EW, STAGE_EW, STAGE_EW + "/slurm-%j.err", STAGE_EW + "/slurm-%j.out"])
JOB_MKDIR_OK = re.compile(r'^"\$W(/(logs|argv|env))?"$|^"/dev/shm/ew-\$4"$')
# 10. paths: the union and the reference deploys' setup
SETUP = "setup_salloc_env.sh"
# 11. atime-named files. DIR-RULING-EW-NAMED-ATIME-1218 (the director, 2026-12-18): DIR-RULING-FINALP-ATIME-LL5D-20261216
# extended to EW SUBMIT only, for exactly these 5 records and lists (basis DIR-RULING-F0SMOKE-NAMED-20261217, REF-G1
# reliance closed). NAMED_SPEC: record -> (the modes it is NAMED for, placeholders). A placeholder BASE:<name> resolves at
# run time to the job's own pins.json candidate (section 11's P: set) whose last path component is <name>: EXACTLY ONE,
# else a gate. Any atime-named record outside NAMED_SPEC naming an E candidate gates. The three LL5D pilot-part records
# are reported by name either way.
_LL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
LL5D_RECORDS = (_LL + "ll5d-pilot-part-20261210/read-codex-school2-12-atime/prompt.txt",
                _LL + "ll5d-pilot-part-20261210/read-codex-school2-13-atime-last/report.txt",
                _LL + "ll5d-pilot-part-run-20261211/fetch-atimeread-20261211T231519Z/s.out")
_G1 = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ref-g1/atime/"
NAMED_SPEC = {
    LL5D_RECORDS[0]: (("submit",), ["BASE:of_inputs_5d.npz"]),
    LL5D_RECORDS[1]: (("submit",), ["BASE:of_inputs_5d.npz"]),
    LL5D_RECORDS[2]: (("submit",), ["BASE:bank", "BASE:bank_detector", "BASE:bkg_dump.npz", "BASE:of_inputs_5d.npz"]),
    _G1 + "atime_groups.txt": (("submit",), ["BASE:nuwro.json"]),
    _G1 + "stat-all-20261105T154245Z.txt": (("submit",), ["BASE:nuwro.json"]),
}


def resolve_named(mode, pcands):
    """NAMED for this mode: {record: [candidate path, ...]}, and the placeholders that did not resolve to exactly one
    (MS r1.1's resolve_named, with E's one placeholder kind). pcands: the job's own pins.json candidates."""
    out, unres = {}, []
    for path, (modes, phs) in NAMED_SPEC.items():
        if mode not in modes:
            continue
        lst = []
        for ph in phs:
            kind, _, nm = ph.partition(":")
            c = [x for x in pcands if x.rsplit("/", 1)[-1] == nm] if kind == "BASE" and nm else []
            if len(c) != 1:
                unres.append((path, ph, len(c)))
            else:
                lst.append(c[0])
        out[path] = lst
    return out, unres
# 12. the pair table
PAIRS = "/home/agent/cov2d-ops/rev11-installed/pair-exclusions.tsv"
R2_LEFT = r"^(enspilotps?|ensll5d|ensll5ddbg)_"
# 13. live jobs (fence_t0 rev 1.6's four maps, same commits and dirs)
FENCED, LEDGER = "/home/agent/.cov2d/fenced-jobs.tsv", "/home/agent/.cov2d/window-ledger.tsv"
MAPS = [
    ("RERUN", r"ensll5d_rerun_(first|main|repeat)", "7301ac57cea3cf137440b334c83d7453fadbb839", [_LL + "ll5d-launch-20261209"]),
    ("ARRAYSA", r"ensarra(dbg|_(first|main|rep))_[a-z0-9]{3}", "4f5e7267caa2aaef68fda991a94832ee77c5d12d",
     [_LL + "arrays-a-20261210", _LL + "pilot-c-20261209"]),
    ("REBIND", r"ensrbd_lat", "9c6d41d925a720be222ed22503e3ec1559b7f700", [_LL + "laterals139-rebind-20261215"]),
    ("FINALP", r"enspilotf(sp|o)_(main|repeat)", "9c6d41d925a720be222ed22503e3ec1559b7f700",
     [_LL + "final-members-20261210", _LL + "pilot-c-20261209"]),
]
WTOK = ["e-witness-20261215", "e-witness-20261218", "ew_witness"]   # E write tokens (rev 2.3: both roots): a mapped package naming one STOPs
TESTPFX = ("test_", "mutants_", "plants_")


def note(msg):
    print("NOTE:", msg)


def strip_c(l_):
    """l_ without a trailing shell comment (a # outside quotes, at the start or after whitespace)"""
    q = None
    for i, ch in enumerate(l_):
        if q:
            q = None if ch == q else q
        elif ch in "'\"":
            q = ch
        elif ch == "#" and (i == 0 or l_[i - 1] in " \t"):
            return l_[:i].rstrip()
    return l_


def code_lines2(text):
    """non-comment lines without trailing comments, the login's SUMS heredoc rows dropped (fence_t0's code_lines)"""
    out, skip = [], False
    for l_ in map(strip_c, text.splitlines()):
        if skip:
            skip = l_ != "SUMS"
            continue
        if l_ == "cat > \"$T/bound.sha256\" <<'SUMS'":
            out.append(l_)
            skip = True
            continue
        if l_.strip():
            out.append(l_)
    return out


def word(w, s):
    """w as a command word, outside double-quoted strings (messages)"""
    return re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(w), re.sub(r'"[^"]*"', '""', s)) is not None


def names(x, t):
    """t names x: x followed by no path-name character, nor by a period that continues a name (fence_t0 rev 1.1)"""
    return re.search(re.escape(x) + r"(?![A-Za-z0-9_+-])(?!\.[A-Za-z0-9_])", t) is not None


def lits2(text):
    return sorted(set(re.findall(r"/(?:global|pscratch)/[^\s\"'`)<>|;,]*", text)))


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


def submit_branch(lg):
    m = re.search(r"(?ms)^submit\)\n.*?;;\n(?=esac\n)", lg)
    return m.group(0) if m else None


def submit_sections(C, trial, showb, src, prot):
    show = lambda f, c=C: showb(c, f).decode("utf-8")
    con, lg = src["connect_e_witness.sh"], src["login_e_witness.sh"]
    DM = DEPLOY_M

    # ---------------- 6. the deploy (DM): the receipt at C, on origin/main, an ancestor of C, the bound rows at DM
    want_ok = "DEPLOY-OK M=%s deploy=%s stage=%s files=5" % (DM, D_EW, STAGE_EW)
    rcs = [n for n in git("ls-tree", "-r", "--name-only", C, "--", PKG + "/receipts/").decode().split()
           if DEPLOY_RCPT_RE.fullmatch(n)]
    mrc = [n for n in rcs if want_ok in show(n).splitlines()]
    ok_l = []
    if len(mrc) != 1:
        bad("6. the deploy receipts at C hold %d DEPLOY-OK line(s) for DEPLOY_M with this D and STAGE (want 1: the DEPLOY "
            "at DEPLOY_M and its committed receipt come first)" % len(mrc))
    else:
        ok_l = [l_ for l_ in show(mrc[0]).splitlines() if l_.startswith("DEPLOY-OK ")]
        if ok_l != [want_ok]:
            bad("6. the deploy receipt's DEPLOY-OK lines are not exactly the one for DEPLOY_M (%d line(s))" % len(ok_l))
        try:
            src_ = show(mrc[0][:-len("s.out.txt")] + "s-rc.txt").strip()
        except subprocess.CalledProcessError:
            src_ = None
        if src_ != "0":
            bad("6. the deploy receipt's s-rc is not 0")
    if not re.fullmatch(r"[0-9a-f]{40}", DM):
        bad("6. DEPLOY_M is not 40 hex")
    elif not onmain(DM):
        if trial:
            print("TRIAL: DEPLOY_M is not on origin/main")
        else:
            bad("6. DEPLOY_M is not on origin/main")
    if re.fullmatch(r"[0-9a-f]{40}", DM) and \
            subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", DM, C]).returncode != 0:
        bad("6. DEPLOY_M is not an ancestor of C")
    rows = re.findall(r"^([0-9a-f]{64})  (\S+)$", lg, re.M)
    nd = nc = 0
    for want, rel_ in rows:
        for cc, tag in ((DM, "DEPLOY_M"), (C, "C")):
            try:
                if sha(showb(cc, rel_)) != want:
                    bad("6. bound row %s is not its blob at %s" % (rel_, tag))
                elif cc == DM:
                    nd += 1
                else:
                    nc += 1
            except subprocess.CalledProcessError:
                bad("6. bound row %s is not a file at %s" % (rel_, tag))
    print("6. deploy: DEPLOY_M %s (deploy receipts at C %d, matching %d, DEPLOY-OK %d; the connect's M for SUBMIT); "
          "bound rows at DEPLOY_M %d/%d, at C %d/%d" % (DM[:8], len(rcs), len(mrc), len(ok_l), nd, len(rows), nc, len(rows)))

    # ---------------- 7. connect: the SUBMIT lines; families must name ew_witness; nothing submitted from the laptop
    for l_ in CON_SUBMIT_LINES:
        if con.count(l_ + "\n") != 1:
            bad("7. connect lacks the SUBMIT line: %s" % l_.strip()[:90])
    cw = sorted({w for l_ in code_lines2(con) for w in JOB_WORDS if word(w, l_)})
    if cw:
        bad("7. connect's code names %s (nothing is submitted from the launcher side)" % cw)
    print("7. connect: SUBMIT lines %d; launcher-side job words %d" % (len(CON_SUBMIT_LINES), len(cw)))

    # ---------------- 8. login: the SUBMIT branch and its functions
    sbr = submit_branch(lg)
    fns = {n: fn_body(lg, n) for n in ("refs_ok", "submit", "none_queued")}
    for tag, txt, want in (("submit branch", sbr, SUBMIT_BRANCH_SHA), ("refs_ok", fns["refs_ok"], REFS_OK_FN_SHA),
                           ("submit()", fns["submit"], SUBMIT_FN_SHA), ("none_queued", fns["none_queued"], NONE_QUEUED_FN_SHA)):
        if txt is None or sha(txt.encode()) != want:
            bad("8. login's %s is not the reviewed text (%s)" % (tag, sha(txt.encode())[:8] if txt else "absent"))
    lcl = code_lines2(lg)
    if sbr:
        bl = [strip_c(x) for x in sbr.splitlines()[1:] if strip_c(x).strip()]
        pos = [bl.index(x) if x in bl else -1 for x in SUBMIT_ORDER]
        if -1 in pos or pos != sorted(pos):
            bad("8. the submit branch is not bound_ok, stage, W absent, refs_ok, none_queued, the one submit, SUBMIT-OK in order")
        hits = sorted({m.group(1) for x in bl for m in SUBMIT_BANNED.finditer(re.sub(r'"[^"]*"', '""', x))})
        if hits:
            bad("8. the submit branch names %s" % hits)
    if [x for x in lcl if re.match(r"\s*submit\s", x)] != [SUBMIT_CALL]:
        bad("8. the login's submit calls are not exactly the one: ew_witness, gpu_debug, 1 node, 00:30:00, D's job, no option")
    for tag, w, want in (("sbatch", "sbatch", LG_SBATCH), ("scancel", "scancel", LG_SCANCEL), ("squeue", "squeue", LG_SQUEUE)):
        got_l = [x for x in lcl if word(w, x)]
        if got_l != want:
            bad("8. the login's %s lines are not the reviewed %d: %d %s" % (tag, len(want), len(got_l), [x.strip()[:50] for x in got_l][:3]))
    for w in ("srun", "salloc", "hsi", "htar"):
        if any(word(w, x) for x in lcl):
            bad("8. the login names %s" % w)
    if lcl.count(LG_READBACK) != 1:
        bad("8. the login's readback test is not the reviewed one (rc, id, name, QOS ERE, nodes, TimeLimit)")
    if "PYTHONPATH" in lg:
        bad("8. the login names PYTHONPATH")
    if not any(word("sacct", x) for x in lcl):
        note("8. the login has no cov2d-unended sacct refusal (the arrays-a/F0/T0 parity lines); reviewed as is, not a gate")
    print("8. login SUBMIT: branch %s, refs_ok/submit/none_queued pinned, one submit call, sbatch %d, scancel %d, squeue %d"
          % (sha(sbr.encode())[:8] if sbr else "-", sum(word("sbatch", x) for x in lcl), sum(word("scancel", x) for x in lcl),
             sum(word("squeue", x) for x in lcl)))

    # ---------------- 9. the job script at DEPLOY_M (the bytes the deploy runs)
    jb = showb(DM, JOB_REL)
    if sha(jb) != JOB_SHA:
        bad("9. sbatch_e_witness.sh at DEPLOY_M is %s, not the reviewed %s" % (sha(jb)[:8], JOB_SHA[:8]))
    jt = jb.decode("utf-8")
    sb = [l_.rstrip() for l_ in jt.splitlines() if l_.startswith("#SBATCH")]
    if sb != SBATCH_WANT:
        bad("9. the job's #SBATCH lines are not exactly m3246_g, gpu, gpu_debug, 1 node, exclusive, no-requeue, 0:30:00, "
            "ew_witness, export NIL, out/err in STAGE (%d lines)" % len(sb))
    # rev 2.2 (DIR-RULING-EW-QOS-B-1218): the SUBMITTABLE FORM, -C gpu (header) + -q debug (the submit call's CLI)
    if "#SBATCH --constraint=gpu" not in [l_.rstrip() for l_ in jt.splitlines()]:
        bad("9. the job header lacks #SBATCH --constraint=gpu (the submittable form is -C gpu + -q debug)")
    calls = [x for x in code_lines2(lg) if re.match(r"\s*submit\s", x)]
    qv, cv = [], []
    if len(calls) != 1:
        bad("9. no single submit call to check for the submittable form (%d)" % len(calls))
    else:
        tk = shlex.split(calls[0])
        sp = [i for i, x in enumerate(tk) if x.endswith("/sbatch_e_witness.sh")]
        opts = tk[5:sp[0]] if len(sp) == 1 and len(tk) > 5 else tk[5:]
        i = 0
        while i < len(opts):
            for rx_, acc in ((QOS_OPT, qv), (CON_OPT, cv)):
                m_ = rx_.match(opts[i])
                if m_:
                    v = m_.group("a") if m_.group("a") else m_.group("b")
                    if v is None:
                        i += 1
                        v = opts[i] if i < len(opts) else ""
                    acc.append(v)
                    break
            i += 1
        if any("gpu_debug" in v for v in qv):
            bad("9. the submit requests QOS gpu_debug by name on the sbatch CLI (Perlmutter refuses it; the request is -q debug)")
        if not qv:
            bad("9. the submit has no -q debug on the sbatch CLI (the header's --qos=gpu_debug, a readback name, would be the request)")
        elif qv != ["debug"]:
            bad("9. the submit's CLI QOS options are not exactly one -q debug: %s" % qv)
        if any(v != "gpu" for v in cv):
            bad("9. the submit's CLI names a constraint other than gpu: %s" % cv)
    print("9. submittable form: header --constraint=gpu %s; CLI QOS %s (the header's --qos=gpu_debug is overridden); CLI -C %s"
          % ("yes" if "#SBATCH --constraint=gpu" in jt.splitlines() else "NO", qv, cv or "none"))
    jl = jt.splitlines()
    for g_ in JOB_GUARDS:
        if jl.count(g_) != 1:
            bad("9. the job lacks the guard line: %s" % g_.strip()[:90])
    jcl = code_lines2(jt)
    for w in ("sbatch", "scancel", "salloc", "hsi", "htar"):
        if any(word(w, x) for x in jcl):
            bad("9. the job names %s" % w)
    sr = [x for x in jcl if word("srun", x)]
    if sr != [JOB_SRUN]:
        bad("9. the job's srun lines are not the one SRUN array (1 node, 1 task, --gres=none): %d" % len(sr))
    # rev 2.3 (DIR-RULING-EW-SRUN-EXPORT-1218): under #SBATCH --export=NIL each srun step starts EMPTY unless the step
    # says --export=ALL (job 63414737: "execve(): bash: No such file or directory")
    if "#SBATCH --export=NIL" in jt.splitlines() and not (len(sr) == 1 and "--export=ALL" in shlex.split(sr[0].split("=(", 1)[-1])):
        bad("9. the job's SRUN lacks --export=ALL (under #SBATCH --export=NIL the srun steps start with an empty environment)")
    rms = [x.strip() for x in jcl if re.search(r"(?<![A-Za-z_./-])rm\s", x)]
    if rms != JOB_RM:
        bad("9. the job's rm lines are not only the /dev/shm/ew-$JOB clean-up: %d" % len(rms))
    mk = [t_ for x in jcl for t_ in re.findall(r"(?<![\w-])mkdir\s+(?:-p\s+)?((?:\"[^\"]*\"\s*)+)", x)]
    mk_t = [y for m_ in mk for y in re.findall(r'"[^"]*"', m_)]
    if not mk_t or any(not JOB_MKDIR_OK.match(y) for y in mk_t):
        bad("9. the job makes a directory outside W and /dev/shm/ew-: %s" % [y for y in mk_t if not JOB_MKDIR_OK.match(y)][:4])
    jlits = lits2(jt)
    if jlits != JOB_LITS:
        bad("9. the job's /global|/pscratch literals are not exactly W, STAGE (+ slurm out/err), the ROOT628 python, HOME, "
            "SCRATCH and the local-test patterns: %d" % len(jlits))
    envb = dict(re.findall(r"^(D|STAGE|W|NHOME)=(\S+)$", lg, re.M))
    if (envb.get("W"), envb.get("STAGE"), envb.get("D")) != (W_EW, STAGE_EW, D_EW):
        bad("9. the login's W/STAGE/D are not the job's W_DECLARED/STAGE_DECLARED and the deploy")
    print("9. job at DEPLOY_M: %s; #SBATCH %d (gpu_debug, 1 node, 0:30:00, m3246_g, ew_witness); guards %d; srun %d; rm %d; "
          "mkdir targets %d; literals %d" % (sha(jb)[:8], len(sb), len(JOB_GUARDS), len(sr), len(rms), len(mk_t), len(jlits)))

    # ---------------- 10. paths vs the 36 and the union at C
    pins = json.loads(showb(DM, PKG + "/pins.json"))
    D0, D1 = pins["t0"]["deploy"], pins["e1"]["deploy"]
    R0, R1 = pins["t0"].get("root"), pins["e1"].get("root")
    plits = {x.rstrip("/.") for x in lits2(showb(DM, PKG + "/pins.json").decode())}
    blits = set()
    for _, rel_ in rows:
        blits.update(lits2(showb(DM, rel_).decode("utf-8", "replace")))
    for f in git("ls-tree", "-r", "--name-only", C, "--", PKG + "/").decode().split():
        blits.update(lits2(showb(C, f).decode("utf-8", "replace")))
    slits = set()
    for k_ in ("t0", "e1"):
        slits.update(lits2(showb(pins[k_]["pin"], SETUP).decode("utf-8", "replace")))
    allr = {x.rstrip("/.") for x in blits | slits | plits}
    allr = {x for x in allr if x not in ("/global", "/pscratch") and "*" not in x}
    written = [W_EW, STAGE_EW]
    read = sorted(({D_EW, D0, D1} | {x for x in (R0, R1) if isinstance(x, str)} | allr) - set(written))
    anc = sorted({"/" + "/".join(p.strip("/").split("/")[:i]) for p in written + read
                  for i in range(1, len(p.strip("/").split("/")))})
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
        bad("10. no file at C holds cov2d_protected_paths")
    if unparsed:
        bad("10. unparsed protected-path json at C: %d" % len(unparsed))
    allp = sorted(set(prot) | union)
    h_w = rel(allp, written)
    h_r = [x for x in rel(allp, read) if x[0] != "PROTECTED-UNDER"]
    h_a = [x for x in rel(allp, anc) if x[0] != "PROTECTED-UNDER"]
    for tag, hh in (("written", h_w), ("read", h_r), ("ancestors (at or under a protected path)", h_a)):
        if hh:
            bad("10. %s vs the 36 + union: %d %s" % (tag, len(hh), kinds(hh)))
    r_above = [x for x in rel(allp, read) if x[0] == "PROTECTED-UNDER"
               and not any(under(x[1], u) and x[1].count("/") <= u.count("/") for u in USER_ROOTS)]
    print("10. vs the 36 and the union at C (%d entries / %d files, |union - 36| = %d): written %d, read %d (pins %d, "
          "package/bound %d, the two setups %d), ancestors %d: %s" % (
              len(union), len(files), len(union - set(prot)), len(written), len(read), len(plits), len(blits), len(slits),
              len(anc), "none" if not (h_w or h_r or h_a) else "HITS"))
    if r_above:
        note("10. read paths that are ancestors of a protected path (not user roots): %d %s" % (len(r_above), kinds(r_above)))

    # ---------------- 11. atime-named files at C naming an E candidate (NAMED_SPEC, DIR-RULING-EW-NAMED-ATIME-1218)
    lab = {W_EW: "W", STAGE_EW: "STAGE", D_EW: "D", D0: "D0", D1: "D1"}
    if isinstance(R0, str):
        lab.setdefault(R0, "T0ROOT")
    if isinstance(R1, str):
        lab.setdefault(R1, "E1ROOT")
    for x in sorted(plits):   # the job's own inputs (pins.json at DEPLOY_M), not every literal of the package
        if x in lab or any(x == u or under(u, x) for u in USER_ROOTS) or "{" in x or "$" in x or "%" in x:
            continue
        lab[x] = "P:" + x.rsplit("/", 1)[-1]
    toks = sorted((v, k_) for k_, v in lab.items())
    pcands = sorted(k_ for k_, v in lab.items() if v.startswith("P:"))
    named, unres = resolve_named("submit", pcands)
    for path, ph, n in unres:
        bad("11. NAMED placeholder %s of %s resolves to %d candidates (want 1)" % (ph, path.rsplit("/", 2)[-2], n))
    print("11. NAMED for submit (DIR-RULING-EW-NAMED-ATIME-1218): %d record(s), %d resolved candidate(s), %d unresolved"
          % (len(named), sum(len(v) for v in named.values()), len(unres)))
    ls = git("ls-tree", "-r", C).decode()
    at = [(l_.split()[2], l_.split("\t", 1)[1]) for l_ in ls.splitlines() if "atime" in l_.split("\t", 1)[1].lower()]
    hits = {}   # record -> the candidate PATHS it names (printed only as labels)
    for bs, path in at:
        t = git("cat-file", "blob", bs).decode("utf-8", "replace")
        hit = sorted({w for lb_, w in toks if names(w, t)})
        if hit:
            hits[path] = hit
    labs = lambda xs: sorted({lab[x] for x in xs})
    print("11. atime-named files at C: %d; E candidates %d; naming one: %d (NAMED %d)" % (len(at), len(toks), len(hits), len(named)))
    for p_ in LL5D_RECORDS:
        tag = "/".join(p_.rsplit("/", 3)[-3:])
        print("   LL5D record %s: %s" % (tag, labs(hits.get(p_, ())) if p_ in dict((y, 1) for _, y in at) else "ABSENT at C"))
    for p_, hit in sorted(hits.items()):
        if p_ not in named:
            bad("11. an atime-named file names an E candidate and is not NAMED: %s %s" % (p_, labs(hit)))
        elif not set(hit) <= set(named[p_]):
            bad("11. NAMED record %s names beyond its list: %s" % (p_, labs(set(hit) - set(named[p_]))))
        else:
            print("   NAMED %s: names only its list (%d of %d)" % (p_.rsplit("/", 2)[-2], len(set(hit)), len(named[p_])))
    for p_ in sorted(set(named) - set(hits)):
        bad("11. a NAMED atime-named file names no E candidate at C (stale): %s" % p_)

    # ---------------- 12. the pair table
    r2 = [l_.split("\t") for l_ in open(PAIRS).read().splitlines() if "\tR2-LL5D-STAGE\t" in l_]
    if len(r2) != 1 or len(r2[0]) != 4 or r2[0][0] != R2_LEFT or not re.search(r2[0][1], "ew_witness") \
            or re.search(r2[0][0], "ew_witness"):
        bad("12. R2-LL5D-STAGE is not one row with the LL5D left side and a right side matching ew_witness")
    else:
        print("12. pair table: R2-LL5D-STAGE holds ew_witness on its right against %s" % R2_LEFT)

    # ---------------- 13. live jobs (rev 2.3: live_jobs(), shared with FETCH)
    live_jobs(showb, sorted({D0, D1} | {x for x in (R0, R1) if isinstance(x, str)}), "SUBMIT")
    note("FAMILIES ew_witness exactly (the connect needs a block naming ew_witness; the guard pair-refuses R2 against it); "
         "the connect's M for SUBMIT is DEPLOY_M %s, not C" % DM[:8])


def live_jobs(showb, rtok, window):
    """section 13 (rev 2.3: shared by SUBMIT and FETCH): fenced-jobs.tsv minus TERMINAL ledger rows; an LL5D (R2-left)
    or ew_witness job STOPs; any other needs one of the four maps whose package names no E write token"""
    term = set()
    for l_ in open(LEDGER).read().splitlines():
        f = l_.split("\t")
        if len(f) >= 2 and f[1] == "TERMINAL":
            mm = re.fullmatch(r"([0-9]+):\S+", f[3]) if len(f) == 4 and f[2] == "-" else None
            if not mm:
                bad("13. ledger TERMINAL row is not utc<TAB>TERMINAL<TAB>-<TAB>ID:NAME")
                continue
            term.add(mm.group(1))
    live = []
    for l_ in open(FENCED).read().splitlines():
        f = l_.split("\t")
        if len(f) >= 2 and re.fullmatch(r"[0-9]+", f[0]) and f[0] not in term:
            live.append((f[0], f[1]))
    print("13. live jobs (fenced-jobs.tsv minus TERMINAL ledger rows): %d %s" % (len(live), [n for _, n in live]))
    active = {}
    for name, rx, commit, dirs in MAPS:
        if not any(re.fullmatch(rx, fam) for _, fam in live):
            continue
        if not onmain(commit):
            bad("13. %s map: %s is not on origin/main" % (name, commit[:8]))
            continue
        pall = [x for d in dirs for x in git("ls-tree", "-r", "--name-only", commit, d + "/").decode().splitlines()
                if not re.search(r"/read-[^/]*/", x)]
        pf_ = [x for x in pall if not x.rsplit("/", 1)[-1].startswith(TESTPFX)]
        texts = {x: showb(commit, x).decode("utf-8", "replace") for x in pf_}
        wh = sorted({"%s: %s" % (os.path.basename(x), q) for x, t in texts.items() for q in WTOK if q in t})
        rh = sum(1 for t in texts.values() if any(names(q, t) for q in rtok))
        if not pf_ or wh:
            bad("13. %s map: the package at %s names an E write token (%d) or is empty (%d files)" % (name, commit[:8], len(wh), len(pf_)))
        else:
            active[name] = (rx, commit)
            print("13. %s map ACTIVE at %s: %d package files name no E write token; %d name an E read root (INFO)"
                  % (name, commit[:8], len(pf_), rh))
    for jid, fam in live:
        if re.search(R2_LEFT, fam):
            bad("13. live LL5D job %s (%s): R2, no E %s window while one is queued or running" % (jid, fam, window))
        elif fam == "ew_witness":
            bad("13. live E job %s: end it (TERMINAL in the ledger) before this %s window" % (jid, window))
        else:
            mp = [n for n, (rx, c) in active.items() if re.fullmatch(rx, fam)]
            if mp:
                print("13. live %s %s: %s mapped at %s" % (jid, fam, mp[0], active[mp[0]][1][:8]))
            else:
                bad("13. live job %s (%s) has no map in this fence" % (jid, fam))


# ======================================================================================================================
# REV 2.3: the FETCH mode (sections 14-16, then 13). The fetch's roots are the login's (W_EW, STAGE_EW) under BASE.
# ======================================================================================================================
BASE_EW = W_EW.rsplit("/", 1)[0]
W_NAME, STG_NAME = W_EW.rsplit("/", 1)[1], STAGE_EW.rsplit("/", 1)[1]
# 14. the connect's FETCH lines and its member check (the reviewed text at a6f13082)
CON_FETCH_LINES = (
    ("the FETCH mode line (JOBN=-, FAM=FETCH)", "    JOB=$4; FLAG=${5:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200; X=fetch; JOBN=-; FAM=FETCH"),
    ("the job-id regex", r"""    [[ "$JOB" =~ ^[1-9][0-9]{0,11}$ ]] || { echo "REFUSED: the job id is not a number"; exit 2; }"""),
    ("the fetch RCMD", '    RCMD="exec timeout -k 10 900 nice -n 19 bash -s $JOB" ;;'),
    ("the families '-' test", 'if [ "$JOBN" = - ]; then'),
    ("the families '-' refusal", r"""  [ "$fams" = - ] || { echo "REFUSED: this mode submits nothing, so the window's families must be '-', not $fams"; exit 3; }"""),
)
CON_MEMBER_LINES = (
    ("the pass check", r"""{ [ "$rc" = 0 ] && [ "$trc" = 0 ] && [ "$nl" = 1 ] && [ "$t0" = 1 ] && [[ "$said" =~ ^[0-9]+$ ]] && [ "$said" = "$nm" ] && [ "$nm" -gt 0 ]; } """ + "\\"),
    ("the fixed-list member regex (the fetch's W/STG)",
     (r"""MRE="^(%s/(status[.]json|pre[.]json|compare[.]json|node[.]txt|SHA256SUMS|logs/[A-Za-z0-9_.-]+|argv/[A-Za-z0-9_.-]+)|%s/slurm-$JOB[.](out|err))$""" + '"') % (W_NAME, STG_NAME)),
    ("the member test (MRE, no ../ or ./)", r"""  [[ "$mb" =~ $MRE ]] && case "/$mb/" in */../*|*/./*) false ;; *) true ;; esac || { echo "FETCH-FAIL: tar member [$mb] is not on the fixed list"; exit 9; }"""),
    ("the regular-file member test", r"""[ "$ty" = - ] || { echo "FETCH-FAIL: a tar member is not a regular file (types [$ty])"; exit 9; }"""),
)
# 15. the fetch body (fetch_e_witness.sh at C), in this order
FETCH_ORDER = (
    ("the job-id line", r"""[[ $JOB =~ ^[1-9][0-9]{0,11}$ ]] || stop 2 "the job id is not a number""" + '"'),
    ("the inside-a-job refusal", r"""[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job""" + '"'),
    ("the sacct call", r"""s=$(sacct -j "$JOB" -X -n -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NNodes) || stop 3 "sacct""" + '"'),
    ("the one-record check", r"""[ "$(printf '%s\n' "$s" | awk 'END { print NR }')" = 1 ] || stop 3 "sacct shows not exactly one record for $JOB""" + '"'),
    ("the job-name line (ew_witness)", r"""[ "$jid" = "$JOB" ] && [ "$jn" = ew_witness ] || stop 3 "job $JOB is [$jid $jn], not ew_witness""" + '"'),
    ("the ended check", r"""case "$state" in PENDING|RUNNING|REQUEUED|RESIZING|SUSPENDED|CONFIGURING|COMPLETING|"") stop 3 "job $JOB has not ended ($state)" ;; esac"""),
    ("the listing", r"""ls -laR "$W" "$STG" >&2"""),
    ("the fixed list", r"""for p in "$W/status.json" "$W/pre.json" "$W/compare.json" "$W/node.txt" "$W/SHA256SUMS" "$W"/logs/* "$W"/argv/* """ + "\\"),
    ("the fixed list (its stage files)", r"""         "$STG/slurm-$JOB.out" "$STG/slurm-$JOB.err"; do"""),
    ("the regular non-link test", r"""  [ -f "$p" ] && [ ! -L "$p" ] && f+=("$p")"""),
    ("the tar line", r"""tar -cf - "${f[@]}""" + '"'),
)
FETCH_BANNED = ("rm", "mv", "cp", "chmod", "chown", "mkdir", "ln", "touch", "tee", "dd", "rsync", "install", "truncate",
                "sbatch", "srun", "scancel", "salloc", "hsi", "htar")


def protected_union(C):
    """(the union of cov2d_protected_paths in *.json at C, the files holding it, the unparsed ones); section 10's walk"""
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
    return union, files, unparsed


def fetch_sections(C, trial, showb, src, prot):
    con, fet = src["connect_e_witness.sh"], src["fetch_e_witness.sh"]

    # ---------------- 14. connect: the FETCH lines and the member check
    cl = con.splitlines()
    for tag, l_ in CON_FETCH_LINES + CON_MEMBER_LINES:
        if cl.count(l_) != 1:
            bad("14. connect lacks the FETCH line (exactly once): %s" % tag)
    print("14. connect FETCH: mode/id/RCMD/families lines %d; member check lines %d (MRE on %s, %s)"
          % (len(CON_FETCH_LINES), len(CON_MEMBER_LINES), W_NAME, STG_NAME))

    # ---------------- 15. the fetch body
    fl = code_lines2(fet)
    if not fl or fl[0] != "{" or fl[-1] != "}" or fl[-2:-1] != ["exit"] or fl.count("{") != 1 or fl.count("}") != 1:
        bad("15. the fetch body is not one { ...; exit; } group")
    if fl.count("exec < /dev/null") != 1:
        bad("15. the fetch lacks exec < /dev/null (exactly once)")
    pos = []
    for tag, l_ in FETCH_ORDER:
        if fl.count(l_) != 1:
            bad("15. the fetch lacks %s (exactly once)" % tag)
            pos.append(None)
        else:
            pos.append(fl.index(l_))
    if None not in pos and (pos != sorted(pos) or ("exec < /dev/null" in fl and fl.index("exec < /dev/null") > pos[0])):
        bad("15. the fetch's checks are not in order (stdin, id, in-job, sacct, one record, name, ended, listing, list, tar)")
    if [x for x in fl if word("ls", x)] != [FETCH_ORDER[6][1]]:
        bad('15. the fetch\'s listing is not only ls -laR "$W" "$STG"')
    if [x for x in fl if word("tar", x)] != [FETCH_ORDER[10][1]]:
        bad("15. the fetch's tar line is not only tar -cf - of the fixed list")
    if [x for x in fl if "f+=" in x] != [FETCH_ORDER[9][1]] or fl.count("f=()") != 1:
        bad("15. the fetch's fixed list does not take only regular non-link files")
    fb = sorted({w for x in fl for w in FETCH_BANNED if word(w, x)})
    if fb:
        bad("15. the fetch names %s" % fb)
    rd = []
    for x in fl:
        s_ = re.sub(r"'[^']*'", "''", re.sub(r'"[^"]*"', '""', x))
        rd += [m_.group(3) for m_ in re.finditer(r"(?<![<>])(\d*)(>>?)(?!\()\s*(\S+)", s_) if not m_.group(3).startswith("&")]
    if rd:
        bad("15. the fetch redirects into a file (not a file descriptor): %d" % len(rd))
    for l_ in ("BASE=" + BASE_EW, "W=" + W_NAME, "STG=" + STG_NAME, 'cd "$BASE" || stop 3 "no $BASE"'):
        if fl.count(l_) != 1:
            bad("15. the fetch's BASE/W/STG are not the login's roots (%s)" % l_.split("=", 1)[0].split()[0])
    if lits2(fet) != [BASE_EW]:
        bad("15. the fetch's /global|/pscratch literals are not only BASE: %d" % len(lits2(fet)))
    print("15. fetch body: group %s; order lines %d; banned words %d; file redirects %d; BASE/W/STG %s/%s/%s"
          % ("OK" if fl[:1] == ["{"] and fl[-1:] == ["}"] else "BAD", len(FETCH_ORDER), len(fb), len(rd),
             "BASE", W_NAME, STG_NAME))

    # ---------------- 16. BASE/W/STG vs the 36 + the union (count only)
    union, files, unparsed = protected_union(C)
    if not files:
        bad("16. no file at C holds cov2d_protected_paths")
    if unparsed:
        bad("16. unparsed protected-path json at C: %d" % len(unparsed))
    allp = sorted(set(prot) | union)
    fv = {k_: v for k_, v in re.findall(r"^(BASE|W|STG)=(\S+)$", fet, re.M)}   # the fetch's OWN values (last wins)
    base_f = fv.get("BASE", "")
    wfull, sfull = base_f + "/" + fv.get("W", ""), base_f + "/" + fv.get("STG", "")
    if (wfull, sfull) != (W_EW, STAGE_EW):
        bad("16. the fetch's BASE/W/STG are not W_EW/STAGE_EW")
    h_ws = rel(allp, [wfull, sfull])
    h_b = [x for x in rel(allp, [base_f]) if x[0] != "PROTECTED-UNDER"]
    ab_b = [x for x in rel(allp, [base_f]) if x[0] == "PROTECTED-UNDER"]
    if h_ws:
        bad("16. W/STG vs the 36 + union: %d %s" % (len(h_ws), kinds(h_ws)))
    if h_b:
        bad("16. BASE vs the 36 + union: %d %s" % (len(h_b), kinds(h_b)))
    tx = [q for q in allp if not under(BASE_EW, q) and (q in fet or q.lstrip("/") in fet)]
    if tx:
        bad("16. the fetch text names %d protected/union entr(y/ies) (either form)" % len(tx))
    print("16. vs the 36 and the union at C (%d entries / %d files): W/STG hits %d; BASE EQUAL/UNDER %d, ABOVE %d (INFO: a "
          "user root); the fetch text, either form: %d" % (len(union), len(files), len(h_ws), len(h_b), len(ab_b), len(tx)))

    # ---------------- 13. live jobs (the fetched job must be TERMINAL in the ledger first)
    live_jobs(showb, [W_EW, STAGE_EW], "FETCH")
    note("FAMILIES '-' exactly (the connect refuses any other for fetch); the connect's argument is the job id, C is the "
         "launcher's checkout")


def main(argv):
    if argv[1:] not in [m_ + t_ for m_ in (["--mode", "deploy"], ["--mode", "submit"], ["--mode", "fetch"])
                        for t_ in ([], ["--trial"])] \
            or not argv or not re.fullmatch(r"[0-9a-f]{7,40}", argv[0]):
        print("RESULT: STOP (usage: fence_ew-r2.3.py M --mode deploy|submit|fetch [--trial])")
        return 2
    mode = argv[2]
    trial = argv[3:] == ["--trial"]
    M = git("rev-parse", "--verify", argv[0] + "^{commit}").decode().strip()
    raw = open(PROT_FILE, "rb").read()
    prot = [l.strip() for l in raw.decode().splitlines() if l.strip()]
    if sha(raw) != PROT_SHA or len(prot) != 36 or len(set(prot)) != 36:
        print("RESULT: STOP (prot.txt is not the 36 (%s, %d lines))" % (sha(raw)[:16], len(prot)))
        return 2
    showb = lambda c, f: git("show", "%s:%s" % (c, f))
    show = lambda f: showb(M, f).decode("utf-8")
    print("M", M, "| prot.txt", PROT_SHA[:16], "(36) | python %d.%d.%d" % sys.version_info[:3])

    # ---------------- 0. M on origin/main
    if subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", M, "origin/main"]).returncode != 0:
        if trial:
            print("TRIAL: M is not on origin/main (not a FENCE_OUT)")
        else:
            bad("0. M is not on origin/main")

    # ---------------- 1. pins
    src = {f: show(PKG + "/" + f) for f in PIN}
    got = {f: sha(v.encode()) for f, v in src.items()}
    for f, want in PIN.items():
        if got[f] != want:
            bad("1. %s at M is %s, not the reviewed %s" % (f, got[f][:8], want[:8]))
    con, lg = src["connect_e_witness.sh"], src["login_e_witness.sh"]
    pins = dict(re.findall(r"^(S[LF]_SHA)=([0-9a-f]{64})$", con, re.M))
    if pins != {"SL_SHA": got["login_e_witness.sh"], "SF_SHA": got["fetch_e_witness.sh"]}:
        bad("1. connect's SL_SHA/SF_SHA %s are not login/fetch at M" % {k: v[:8] for k, v in pins.items()})
    lp = [l_ for l_ in show(LOGIN_PINS).splitlines() if l_.split() == ["ACTIVE", PKG + "/connect_e_witness.sh"]]
    if len(lp) != 1:
        bad("1. login-pins.txt at M lists connect_e_witness.sh ACTIVE %d times, not once" % len(lp))
    rows = re.findall(r"^([0-9a-f]{64})  (\S+)$", lg, re.M)
    for want, rel in rows:
        try:
            if sha(showb(M, rel)) != want:
                bad("1. bound row %s is not its blob at M" % rel)
        except subprocess.CalledProcessError:
            bad("1. bound row %s is not a file at M" % rel)
    if len(rows) != 5:
        bad("1. the login binds %d files, not the reviewed 5" % len(rows))
    print("1. scripts %s; SL/SF pins; login-pins ACTIVE %d; bound rows %d"
          % ({f[:-3]: v[:8] for f, v in got.items()}, len(lp), len(rows)))

    # ---------------- 2. connect
    port_b, power_b = showb(M, FP + "/portable.sh"), showb(M, FP + "/power_linux.sh")
    if sha(port_b) != PORT_SHA or sha(power_b) != POWER_SHA:
        bad("2. portable.sh / power_linux.sh at M are %s / %s, not the pins" % (sha(port_b)[:8], sha(power_b)[:8]))
    unr, probs = unrender(con, port_b.decode(), power_b.decode())
    for p_ in probs:
        bad(p_)
    c = unr if unr is not None else con
    calls = [l_ for l_ in logical(c) if re.search(r'"\$SSH"\s+-', l_)]
    if len(calls) != 1:
        bad("2. connect has %d ssh calls, not one" % len(calls))
    sc = " ".join(calls[0].split()) if calls else ""
    for tok in SSH_TOKENS:
        if not re.search(r"(?<!\S)%s(?!\S)" % re.escape(tok), sc):
            bad("2. connect's ssh call lacks %s" % tok)
    if re.findall(r"^HOST_L=(\S+)$", c, re.M) != ["saul.nersc.gov"]:
        bad("2. connect's host is not saul.nersc.gov")
    for rc_ in RCMDS:
        if c.count(rc_ + "\n") != 1:
            bad("2. connect lacks the fixed %s" % rc_.strip())
    if len(re.findall(r'RCMD="', c)) != 2:
        bad("2. connect sets RCMD %d times, not 2" % len(re.findall(r'RCMD="', c)))
    for l_ in CON_LINES:
        if c.count(l_ + "\n") != 1:
            bad("2. connect lacks the gate line: %s" % l_.strip()[:90])
    body = fn_body(c, "certleft")
    f0 = from_local_out(fn_body(showb(F0_M, F0_CON).decode(), "certleft"))
    if not body or from_local_out(body) is None or from_local_out(body) != f0:
        bad("2. connect's certleft from `local out` on is not F0's C10 body at %s" % F0_M[:8])
    if re.search(r"ssh-keygen[^\n]*(?<!\|)\|(?!\|)", c):
        bad("2. connect pipes ssh-keygen")
    if [l_ for l_ in logical(c) if re.match(r"\s*step ", l_)] != ['step "$X" "$HOST_L" "$RCMD" "$SNAP" "$WALL"; rc=$?']:
        bad("2. connect does not make exactly the one step")
    print("2. connect: render %s, ssh calls %d, host saul, RCMDs 2, gate lines %d, certleft == F0 C10"
          % ("OK" if not probs else "BAD", len(calls), len(CON_LINES)))

    # ---------------- 3. login
    if lg.count(ENV_BLOCK) != 1:
        bad("3. login's environment block is not the reviewed one")
    if lg.count('case "$MODE" in deploy|submit) ;; *) stop 2 "unknown mode [$MODE]" ;; esac\n') != 1:
        bad("3. login's modes are not exactly deploy|submit")
    for l_ in ("exec < /dev/null\n", '[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"\n'):
        if lg.count(l_) != 1:
            bad("3. login lacks %s" % l_.strip())
    dbr, bok = deploy_branch(lg), fn_body(lg, "bound_ok")
    if dbr is None or sha(dbr.encode()) != DEPLOY_BRANCH_SHA:
        bad("3. login's deploy branch is not the reviewed text (%s)" % (sha(dbr.encode())[:8] if dbr else "absent"))
    if bok is None or sha(bok.encode()) != BOUND_OK_FN_SHA:
        bad("3. login's bound_ok is not the reviewed text")
    if dbr:
        code = "\n".join(re.sub(r"(^|\s)#.*$", "", l_) for l_ in dbr.splitlines())
        hits = sorted(set(m.group(1) for m in DEPLOY_BANNED.finditer(code)))
        if hits:
            bad("3. the deploy branch names %s" % hits)
        if 'for p in "$D" "$STAGE"; do [ ! -e "$p" ] && [ ! -L "$p" ] || stop 3 "$p exists"; done' not in dbr:
            bad("3. the deploy branch does not refuse an existing D or STAGE")
        if re.findall(r"git clone[^\n]*", dbr) != ['git clone -q "$URL" "$D" || stop 3 "git clone"']:
            bad("3. the deploy branch does not clone exactly once, into \"$D\"")
        if re.findall(r"mkdir[^\n]*", dbr) != ['mkdir -m 0755 "$STAGE" || stop 3 "mkdir $STAGE"']:
            bad("3. the deploy branch does not make exactly \"$STAGE\"")
    rms = [l_ for l_ in code_lines(lg) if re.search(r"(?<![A-Za-z_./-])rm\s", l_)]
    if rms != ["trap 'rm -rf -- \"${T:?}\"' EXIT"]:
        bad("3. login's rm lines are not only the trap on its mktemp dir: %s" % [x[:60] for x in rms])
    print("3. login: env block, modes, deploy branch %s, bound_ok, rm lines %d"
          % (sha(dbr.encode())[:8] if dbr else "-", len(rms)))

    # ---------------- 4. literals vs the 36
    names = git("ls-tree", "-r", "--name-only", M, "--", PKG + "/").decode().split()
    code_files = [n for n in names if re.search(r"\.(sh|py)$|/pins\.json$", n)
                  and not re.search(r"/(test_|mutants)[^/]*$", n)]
    lits = {}
    for n in code_files:
        for m in LIT.finditer(show(n)):
            lits.setdefault(m.group(1).rstrip("/.,;"), set()).add(n.rsplit("/", 1)[1])
    eq, ab = [], []
    for c_ in sorted(lits):
        for q in prot:
            if under(c_, q):
                eq.append((c_, q))
            elif under(q, c_) and not any(under(u, c_) for u in USER_ROOTS):
                ab.append((c_, q))
    for c_, q in eq:
        bad("4. %s (in %s) is EQUAL/UNDER protected %s" % (c_, sorted(lits[c_]), q))
    print("4. literals %d in %d code files; protected EQUAL/UNDER %d; ABOVE %d" % (len(lits), len(code_files), len(eq), len(ab)))
    for c_, q in ab:
        print("   ABOVE %s -> %s" % (c_, q))

    # ---------------- 5. LOCK mapping
    if port_b.decode().count(LOCK_MAP + "\n") != 1 or os.path.expanduser("~/.cov2d/window.lock") != GUARD_LOCK:
        bad("5. portable.sh does not map LOCK to this guard's %s exactly once" % GUARD_LOCK)
    print("5. LOCK -> %s" % GUARD_LOCK)

    if mode == "submit":
        submit_sections(M, trial, showb, src, prot)
    elif mode == "fetch":
        fetch_sections(M, trial, showb, src, prot)

    if trial:
        print("RESULT: TRIAL " + ("CLEAR" if not findings else "STOP (%d finding(s))" % len(findings)))
    else:
        print("RESULT: CLEAR" if not findings else "RESULT: STOP (%d finding(s))" % len(findings))
    return 0 if not findings else 3


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as exc:                            # fail closed: exactly one RESULT line
        import traceback
        print("".join("TRACE " + l_ + "\n" for l_ in traceback.format_exc().splitlines()[-6:]), end="")
        print("RESULT: STOP (fence error: %s: %s)" % (type(exc).__name__, exc))
        sys.exit(2)
