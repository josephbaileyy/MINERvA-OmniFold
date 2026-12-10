"""The COMBINED re-pilot (the director's binding list, 2026-12-09, after #1913): the pilot's members 1-7 again, main
pass and repeat pass, at one M, preceded by a debug-QOS smoke at the SAME M. What runs on the node is the pilot
package's code (``../pilot-20261208/run_pilot.py``, ``sbatch_pilot.sh``, ``pilot_refs.py``), with limitation-resolver's
rows ``../pilot-20261208/tables/lr-members.json``, except where generated below. This generator writes only what must
differ, each file derived from the pilot's by exact substitutions whose counts are asserted:

* ``run_pilot_c.py`` from ``run_pilot.py``: SRUN ends in ``--gres=none``, and launch() refuses (STOP) a step launcher
  without it. The smoke of 2026-12-09 (job 62927881) found that a step with no GRES option takes all the job's four
  GPUs (sacct AllocTRES gres/gpu=4 on every step), so srun held each step of a wave until the previous one ended
  ("step creation temporarily disabled ... Requested nodes are busy"); the packing the timing study measured
  (gpu-timing-20261023 tools/sbatch_timing_packed.sh) passes ``--gres=none`` to each step. No member uses a GPU
  (gpu-free.txt, from gpu_free.py);
* ``sbatch_c.sh`` from ``sbatch_pilot.sh``: RUN is run_pilot_c.py; the login copies and binds this job script;
* ``tables/smoke-lr-members.json``: ``lr-members.json`` with m7 (pvl_unfold, the one member with no measured time) moved
  to wave 1, beside m1-float32, so the smoke's two waves are {m1-float32, m7} then {m5, m6} (the director's ruling,
  2026-12-09); the submit keeps the pilot's ``lr-members.json`` unchanged;

* ``tables/pilot-members.json``: the pilot's table, with the four stage --input-root pairs (``check_input_roots.ROOTS``)
  inserted before --producer-repo in the table step and in every ensemble_data attempt (codex lane B, REPORT-11);
* ``tables/smoke-members.json``: the same table step and fence, with attempt m1-float32 only. With
  ``smoke-lr-members.json`` (m5, m6, m7) it is the smoke's roster: the table step and one member per wrapper kind;
* ``login_c.sh`` from ``pilot_login.sh``: two modes, ``submit`` (roster m1-m7, regular QOS, TL 1:30) and ``smoke``
  (roster m1-float32,m5,m6,m7, debug QOS, TL 0:30), each with its own PW and job prefix; the squeue gate refuses any
  queued ``enspilot*`` job; the --input-root check at login, before the preflight; the bound heredoc at THIS checkout
  (REPORT-12: a fresh login at M); the start estimate after the release;
* ``fetch_c.sh`` from ``pilot_fetch.sh``: ``fetch submit|smoke`` selects the PW;
* ``connect_c.sh`` from ``connect_pilot.sh``: the modes; both cert gates pass only a whole number of at most 9 digits
  that compares as enough (the director, 2026-12-09; read 1 B3); before any connect, M must be a commit object and
  every bound row of the login snapshot must hash to its pin from ``git cat-file blob M:<path>`` in this checkout,
  each command's status checked (REPORT-12; read 1 B4); ``submit`` needs the committed ``smoke-pass.txt`` whose first
  line is ``smoke PASS M=<the same M>`` (read 1 B2); the blinding scan covers this package's tables.

``--check`` writes nothing and exits 1 if any file would change.

    python3 -I -B make_pilot_c.py [--check]
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PILOT = HERE.parent / "pilot-20261208"
REPO = HERE.parents[6]
REL, PREL = HERE.relative_to(REPO).as_posix(), PILOT.relative_to(REPO).as_posix()
ENTRY = "{W}/nd-unfolding/ensemble/ensemble_data.py"
ROSTER_SUBMIT = "m1-float32,m1-float64,m2-float32,m3-float32,m4-float32,m5,m6,m7"
ROSTER_SMOKE = "m1-float32,m5,m6,m7"
PW_SUBMIT, PW_SMOKE = "ensemble-pilot-c-20261209", "ensemble-pilot-c-resmoke-20261210"
#: pscratch work dirs a pilot-c login already created: the login STOPs on an existing PW (login_c.sh "STOP $PW exists"),
#: so a mode may never be given one of these again. Each is kept untouched as its run's evidence.
USED_PW = {
    # smoke 62927881/62927882 (2026-12-09, FAIL): its fetch lists /pscratch/sd/j/josephrb/ensemble-pilot-c-smoke-20261209/
    # logs/enspilotcs_main_62927881.out (receipts/pilot-c-smoke-20261209 @ 2c663f18,
    # pilot-c-run-20261209/fetch-smoke-20261209T205425Z/s.out)
    "ensemble-pilot-c-smoke-20261209",
    # re-smoke 62939309/62939311 (2026-12-10, FAIL on m7's origins_after): its fetch lists
    # /pscratch/sd/j/josephrb/ensemble-pilot-c-smoke-20261210/logs/enspilotcs_main_62939309.out (receipts/pilot-c-smoke-20261209
    # @ 6dd9dc35, pilot-c-run-20261209/refetch-20261210T015702Z/s.out)
    "ensemble-pilot-c-smoke-20261210",
}
J_SUBMIT, J_SMOKE = "enspilotc", "enspilotcs"
OUTROOT = "/Users/josephbailey/ibu-chi-data/ensemble-pilot-c"
FULL, SMOKE = HERE / "tables/pilot-members.json", HERE / "tables/smoke-members.json"
LR_ROWS = PILOT / "tables/lr-members.json"
RUN_C, SBATCH_C, SMOKE_LR = HERE / "run_pilot_c.py", HERE / "sbatch_c.sh", HERE / "tables/smoke-lr-members.json"
GRES_NONE = "--gres=none"
LOGIN, FETCH, LAUNCHER = HERE / "login_c.sh", HERE / "fetch_c.sh", HERE / "connect_c.sh"
SQUEUE_START = ("# the start estimate, into the OUT (as the LR re-pilot's); the jobs exist now, so a failure is reported, not a STOP\n"
                "sqs=$(squeue -j \"$main,$rep\" --start -o '%i %T %r %S' 2>&1); sqrc=$?\n"
                "echo \"squeue-start rc=$sqrc: [$(printf '%s' \"$sqs\" | tr '\\n' ';')]\"\n")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pilot_fill = load("pilot_fill_pins", PILOT / "fill_pins.py")
roots_check = load("pilot_c_check_input_roots", HERE / "check_input_roots.py")


def sha(path_or_bytes):
    b = path_or_bytes if isinstance(path_or_bytes, bytes) else Path(path_or_bytes).read_bytes()
    return hashlib.sha256(b).hexdigest()


def subst(src, pairs, name):
    for old, new, count in pairs:
        n = src.count(old)
        if n != count:
            raise SystemExit(f"REFUSED: {name}: {old!r} occurs {n} times, not {count}")
        src = src.replace(old, new)
    return src


def with_roots(cmd, label):
    if cmd[0] != ENTRY or cmd.count("--producer-repo") != 1 or any(t.startswith("--input-root") for t in cmd):
        raise SystemExit(f"REFUSED: {label}: not an ensemble_data command with one --producer-repo and no --input-root")
    i = cmd.index("--producer-repo")
    return cmd[:i] + [x for r in roots_check.ROOTS for x in ("--input-root", r)] + cmd[i:]


def dump(doc):
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


def tables():
    pm = json.loads((PILOT / "tables/pilot-members.json").read_text())
    if pm.get("schema") != "ensemble-pilot-tables/1" or not pm.get("table") or not pm.get("fence"):
        raise SystemExit("REFUSED: pilot-members.json has no table entry or fence")
    full = copy.deepcopy(pm)
    full["table"]["cmd"] = with_roots(pm["table"]["cmd"], "the table step")
    changed = 0
    for a in full["attempts"]:
        if a["cmd"][0] == ENTRY:
            a["cmd"] = with_roots(a["cmd"], a["attempt"])
            changed += 1
    if changed != 5 or len(full["attempts"]) != 5:
        raise SystemExit(f"REFUSED: {changed} of {len(full['attempts'])} pilot attempts are ensemble_data's, not 5 of 5")
    full["note"] = (f"GENERATED by {REL}/make_pilot_c.py from {PREL}/tables/pilot-members.json: the four stage "
                    "--input-root pairs inserted before --producer-repo in the table step and each attempt; "
                    "nothing else differs.")
    smoke = copy.deepcopy(full)
    smoke["attempts"] = [a for a in full["attempts"] if a["attempt"] == "m1-float32"]
    smoke["note"] = (f"GENERATED by {REL}/make_pilot_c.py: tables/pilot-members.json's table step and fence with "
                     "attempt m1-float32 only, the smoke's ensemble_data member.")
    rows = json.loads(LR_ROWS.read_text())
    if sorted(a["attempt"] for a in rows["attempts"]) != ["m5", "m6", "m7"] or rows.get("table") or rows.get("fence"):
        raise SystemExit("REFUSED: lr-members.json is not m5-m7 without a table entry or fence")
    if [a["wave"] for a in rows["attempts"]] != [2, 2, 2] or [a["wave"] for a in full["attempts"]
                                                               if a["attempt"] == "m1-float32"] != [1]:
        raise SystemExit("REFUSED: lr-members.json's m5-m7 are not all wave 2, or m1-float32 is not wave 1")
    slr = copy.deepcopy(rows)
    for a in slr["attempts"]:
        if a["attempt"] == "m7":
            a["wave"] = 1
    slr["note"] = (f"GENERATED by {REL}/make_pilot_c.py from {PREL}/tables/lr-members.json: m7 moved from wave 2 to "
                   "wave 1 (beside m1-float32), the smoke's only change; nothing else differs.")
    return dump(full), dump(smoke), dump(slr)


def flux_scheduled(*docs):
    return int(any(a.get("gate") == "flux-addendum" and not a.get("deferred") for d in docs for a in d["attempts"]))


def run_src():
    return subst((PILOT / "run_pilot.py").read_text(), [
        ('"""The ENSEMBLE pilot\'s job driver: runs every',
         '"""GENERATED by pilot-c-20261209/make_pilot_c.py from pilot-20261208/run_pilot.py. It differs only in SRUN\'s\n'
         '--gres=none and launch()\'s refusal of a step launcher without it: a step with no GRES option takes all the job\'s\n'
         'GPUs, so srun ran the smoke\'s waves one step at a time (job 62927881, 2026-12-09). No member uses a GPU.\n\n'
         'The ENSEMBLE pilot\'s job driver: runs every', 1),
        ('SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G"]\n',
         f'SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G", "{GRES_NONE}"]\n', 1),
        ('def launch(cmd, log, srun, python, name):\n    argv = ',
         'def launch(cmd, log, srun, python, name):\n'
         f'    if "{GRES_NONE}" not in srun:\n'
         '        # without it the step takes ALL the job\'s GPUs and the wave\'s steps wait for one another (62927881)\n'
         f'        raise Refused(f"{{name}}: the step launcher {{srun}} lacks {GRES_NONE}")\n'
         '    argv = ', 1),
    ], "run_pilot.py")


def sbatch_src():
    return subst((PILOT / "sbatch_pilot.sh").read_text(), [
        ("# The ENSEMBLE pilot's job script (one GPU node, m3246_g). Submitted twice by pilot_login.sh: the main pass, then\n",
         "# The COMBINED re-pilot's job script, GENERATED by pilot-c-20261209/make_pilot_c.py from pilot-20261208/sbatch_pilot.sh:\n"
         "# only RUN (run_pilot_c.py) and these comments differ. One GPU node, m3246_g. Submitted twice by login_c.sh: the main pass, then\n", 1),
        ("`srun --exact -n1 -c 32 --mem 56G` steps", f"`srun --exact -n1 -c 32 --mem 56G {GRES_NONE}` steps", 1),
        ("#   sbatch ... sbatch_pilot.sh <PW>", "#   sbatch ... sbatch_c.sh <PW>", 1),
        ("(written by pilot_login.sh before", "(written by login_c.sh before", 1),
        (f"\nRUN={PREL}/run_pilot.py\n", f"\nRUN={REL}/run_pilot_c.py\n", 1),
    ], "sbatch_pilot.sh")


def login_src(full, smoke, slr):
    lr = json.loads(LR_ROWS.read_text())
    fs_submit = flux_scheduled(json.loads(full), lr)
    fs_smoke = flux_scheduled(json.loads(smoke), json.loads(slr))
    if (fs_submit, fs_smoke) != (1, 0):
        raise SystemExit(f"REFUSED: FLUX_SCHEDULED submit={fs_submit} smoke={fs_smoke}, not 1 and 0")
    lrspec = f"{PREL}/tables/lr-members.json:{sha(LR_ROWS)}"
    slrspec = f"{REL}/tables/smoke-lr-members.json:{sha(slr)}"
    modes = (
        'case "$MODE" in\n'
        f'  submit) J={J_SUBMIT}; PW=$P/{PW_SUBMIT}; ROSTER={ROSTER_SUBMIT}\n'
        '          TABLES=$TABLES_SUBMIT; FLUX_SCHEDULED=$FLUX_SUBMIT; QOS=regular; THIS=3.0; TL=01:30:00 ;;\n'
        f'  smoke)  J={J_SMOKE}; PW=$P/{PW_SMOKE}; ROSTER={ROSTER_SMOKE}\n'
        '          TABLES=$TABLES_SMOKE; FLUX_SCHEDULED=$FLUX_SMOKE; QOS=debug; THIS=1.0; TL=00:30:00 ;;\n'
        '  *) echo "STOP mode must be submit or smoke"; exit 2 ;;\n'
        'esac\n'
        'DD=$PW/deploy; W=$DD/wrapper\n')
    src = subst((PILOT / "pilot_login.sh").read_text(), [
        ("# The ENSEMBLE pilot's login step (saul), sent on stdin by connect_pilot.sh as `bash -s <M> submit`.\n"
         "# M is the commit that merges this package (named in the director's GO). In order, each refusing with STOP, and every\n",
         "# The COMBINED re-pilot's login step (saul), sent on stdin by connect_c.sh as `bash -s <M> submit|smoke`.\n"
         "# GENERATED by pilot-c-20261209/make_pilot_c.py from pilot-20261208/pilot_login.sh. The modes differ\n"
         "# only in PW, job prefix, roster, tables, QOS, reservation and time limit (the smoke: debug QOS, TL 0:30, the table\n"
         "# step and one member per wrapper kind). The committed tables' --input-root pairs are checked (check_input_roots.py)\n"
         "# before the preflight. M is the commit that merges this package (named in the director's GO). In order, each refusing\n"
         "# with STOP, and every\n", 1),
        ("no enspilot_ job is queued", "no enspilot* job (any pilot's, either mode's) is queued", 1),
        ("\nJ=enspilot\n", "\n", 1),
        ("\nPW=$P/ensemble-pilot-20261208\nDD=$PW/deploy; W=$DD/wrapper\n", "\n", 1),
        ("\nROSTER=m1-float32,m1-float64,m2-float32,m3-float32,m4-float32,m5,m6,m7   # declaration §6: members 1-7\n", "\n", 1),
        ("\nTHIS=3.0; TL=01:30:00\n", "\n", 1),
        ('[ "$MODE" = submit ] || { echo "STOP mode must be submit"; exit 2; }\n', modes, 1),
        ("awk -v j=\"${J}_\" 'index($2, j) == 1'", "awk -v j=enspilot 'index($2, j) == 1'", 1),
        ('|| stop "an ${J}_ job is queued or running"', '|| stop "an enspilot* job is queued or running"', 1),
        ("\nPRODUCERS=$(", '\n"$PYL" -I -B "$W/$HC/check_input_roots.py" "${TF[@]}" || stop "the committed tables\' --input-root pairs"\nPRODUCERS=$(', 1),
        ("SB=(-A m3246_g -q regular ", 'SB=(-A m3246_g -q "$QOS" ', 1),
        ('\necho "SUBMITTED main=$main repeat=$rep"\n', "\n" + SQUEUE_START + 'echo "SUBMITTED mode=$MODE main=$main repeat=$rep"\n', 1),
        ("\nHERE=" + PREL + "\n", "\nHERE=" + PREL + "\nHC=" + REL + "\n", 1),
        ('"$PYL" -I -B "$W/$HERE/run_pilot.py" --pass preflight', '"$PYL" -I -B "$W/$HC/run_pilot_c.py" --pass preflight', 1),
        ("\nJOB=$PW/job/sbatch_pilot.sh\n", "\nJOB=$PW/job/sbatch_c.sh\n", 1),
        ('cp "$W/$HERE/sbatch_pilot.sh" "$JOB"', 'cp "$W/$HC/sbatch_c.sh" "$JOB"', 1),
        ("awk -v f=\"$HERE/sbatch_pilot.sh\"", "awk -v f=\"$HC/sbatch_c.sh\"", 1),
    ], "pilot_login.sh")
    block = (f'TABLES_SUBMIT="{lrspec} {REL}/tables/pilot-members.json:{sha(full)}"\nFLUX_SUBMIT={fs_submit}\n'
             f'TABLES_SMOKE="{slrspec} {REL}/tables/smoke-members.json:{sha(smoke)}"\nFLUX_SMOKE={fs_smoke}\n')
    src, n = re.subn(r"(# --- TABLES)[^\n]*\n.*?(# --- end TABLES\n)",
                     lambda m: m[1] + " (written by make_pilot_c.py; its --check fails on any drift)\n" + block + m[2],
                     src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: no TABLES block")
    src = subst(src, [('[[ $FLUX_SCHEDULED =~ ^[01]$ ]] || { echo "STOP FLUX_SCHEDULED is not filled"; exit 2; }',
                       '[[ $FLUX_SCHEDULED =~ ^[01]$ ]] || { echo "STOP FLUX_SCHEDULED is not filled"; exit 2; }', 1)],
                "login (the mode block precedes the FLUX check)")
    if src.index('case "$MODE" in') > src.index("[[ $FLUX_SCHEDULED =~"):
        raise SystemExit("REFUSED: the mode block does not precede the FLUX_SCHEDULED check")
    generated = {f"{REL}/tables/pilot-members.json": sha(full), f"{REL}/tables/smoke-members.json": sha(smoke),
                 f"{REL}/tables/smoke-lr-members.json": sha(slr), f"{REL}/run_pilot_c.py": sha(run_src().encode()),
                 f"{REL}/sbatch_c.sh": sha(sbatch_src().encode())}
    files = sorted(set(pilot_fill.bound_files()) | set(generated) | {f"{REL}/check_input_roots.py"})
    sums = "".join(f"{generated.get(f) or sha(REPO / f)}  {f}\n" for f in files)
    src, n = re.subn(r"(<<'SUMS'\n).*?(\nSUMS\n)", lambda m: m[1] + sums.rstrip("\n") + m[2], src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: no SUMS heredoc")
    return src


def fetch_src():
    return subst((PILOT / "pilot_fetch.sh").read_text(), [
        ("# The ENSEMBLE pilot's fetch (saul), sent on stdin by connect_pilot.sh as `bash -s fetch`.",
         "# The COMBINED re-pilot's fetch (saul), sent on stdin by connect_c.sh as `bash -s fetch submit|smoke`. GENERATED\n"
         "# by pilot-c-20261209/make_pilot_c.py from pilot-20261208/pilot_fetch.sh: only the choice of PW differs.", 1),
        ("\nPW=/pscratch/sd/j/josephrb/ensemble-pilot-20261208\n[ \"$1\" = fetch ] || { echo \"STOP mode must be fetch\"; exit 2; }\n",
         "\n[ \"$1\" = fetch ] || { echo \"STOP mode must be fetch\"; exit 2; }\n"
         "case \"$2\" in\n"
         f"  submit) PW=/pscratch/sd/j/josephrb/{PW_SUBMIT} ;;\n"
         f"  smoke)  PW=/pscratch/sd/j/josephrb/{PW_SMOKE} ;;\n"
         "  *) echo \"STOP the kind must be submit or smoke\"; exit 2 ;;\n"
         "esac\n", 1),
    ], "pilot_fetch.sh")


#: The director (2026-12-09): AC, or battery at 25% or more; caffeinate -is still runs the step (-i holds off idle
#: sleep on battery too; -s applies on AC). An unreadable source or percentage refuses.
POWER_GATE = r"""case "$batt" in
  "Now drawing from 'AC Power'"*) power=AC ;;
  "Now drawing from 'Battery Power'"*)
    pct=$(printf '%s\n' "$batt" | /usr/bin/sed -n 's/.*[[:space:]]\([0-9]\{1,3\}\)%;.*/\1/p' | /usr/bin/head -n 1)
    { [[ $pct =~ ^[0-9]{1,3}$ ]] && [ "$pct" -ge 25 ] && [ "$pct" -le 100 ]; } || { echo "REFUSED: on battery at [$pct]%, not 25-100%"; exit 3; }
    power="battery $pct%" ;;
  *) echo "REFUSED: the power source is unreadable"; exit 3 ;;
esac
"""


PIN_CHECK = r'''if [ "$MODE" != fetch ]; then
  # REPORT-12: every bound row of the login snapshot must be M's blob, in this checkout, BEFORE any connect
  ty=$("$GIT" -C "$ROOT" cat-file -t "$M" 2>/dev/null) || { echo "REFUSED: pins: $M is not an object in $ROOT (fetch it first)"; exit 7; }
  [ "$ty" = commit ] || { echo "REFUSED: pins: $M is a $ty, not a commit"; exit 7; }
  sums=$(/usr/bin/awk '/^cat > .*bound[.]sha256.* <<.SUMS.$/ {on=1; next} /^SUMS$/ {on=0} on' "$SNAP") || { echo "REFUSED: pins: awk failed"; exit 7; }
  np=0
  while read -r want rel; do
    [[ $want =~ ^[0-9a-f]{64}$ ]] && [ -n "$rel" ] || { echo "REFUSED: pins: a malformed bound row [$want $rel]"; exit 7; }
    "$GIT" -C "$ROOT" cat-file blob "$M:$rel" >| "$SNAPDIR/blob" || { echo "REFUSED: pins: $rel is not a file at M"; exit 7; }
    b=$(shasum -a 256 "$SNAPDIR/blob") || { echo "REFUSED: pins: cannot hash $rel at M"; exit 7; }
    [ "${b%% *}" = "$want" ] || { echo "REFUSED: pins: $rel at M is ${b%% *}, not the bound $want"; exit 7; }
    np=$((np + 1))
  done <<< "$sums"
  [ "$np" -gt 0 ] || { echo "REFUSED: pins: the login snapshot binds no file"; exit 7; }
  echo "pins: the $np bound files are their blobs at M"
fi
if [ "$MODE" = submit ]; then
  # read 1 B2: the submit only after a passing smoke at the SAME M, recorded in a committed file of this checkout
  SP=$HERE/smoke-pass.txt
  "$GIT" -C "$HERE" ls-files --error-unmatch smoke-pass.txt > /dev/null 2>&1 || { echo "REFUSED: no committed smoke-pass.txt"; exit 8; }
  dirty=$("$GIT" -C "$HERE" status --porcelain -- smoke-pass.txt) || { echo "REFUSED: git status smoke-pass.txt"; exit 8; }
  [ -z "$dirty" ] || { echo "REFUSED: smoke-pass.txt has an uncommitted change"; exit 8; }
  first=$(/usr/bin/head -n 1 "$SP") || { echo "REFUSED: cannot read smoke-pass.txt"; exit 8; }
  [ "$first" = "smoke PASS M=$M" ] || { echo "REFUSED: smoke-pass.txt says [$first], not [smoke PASS M=$M]"; exit 8; }
  echo "smoke: passed at this M (smoke-pass.txt)"
fi
'''


def launcher_src(login_sha, fetch_sha):
    src = subst((PILOT / "connect_pilot.sh").read_text(), [
        ("# The ENSEMBLE pilot's laptop launcher: ONE attached connect to saul per call.\n"
         "#   connect_pilot.sh <sha256 of this file named in the GO> <cov2d window token> submit <M> [--check-only]\n"
         "#   connect_pilot.sh <sha256 of this file named in the GO> <cov2d window token> fetch [--check-only]\n"
         "# submit sends pilot_login.sh as `bash -s <M> submit` (the deploy at M, the gates, the two sbatch jobs); fetch sends\n"
         "# pilot_fetch.sh as `bash -s fetch` (read-only: records, logs, sacct, a manifest; no npz).",
         "# The COMBINED re-pilot's laptop launcher: ONE attached connect to saul per call. GENERATED by\n"
         "# pilot-c-20261209/make_pilot_c.py from pilot-20261208/connect_pilot.sh.\n"
         "#   connect_c.sh <sha256 of this file named in the GO> <cov2d window token> submit|smoke <M> [--check-only]\n"
         "#   connect_c.sh <sha256 of this file named in the GO> <cov2d window token> fetch submit|smoke [--check-only]\n"
         "# submit|smoke sends login_c.sh as `bash -s <M> submit|smoke` (the deploy at M, the gates, the two sbatch jobs); fetch\n"
         "# sends fetch_c.sh as `bash -s fetch submit|smoke` (read-only: records, logs, sacct, a manifest; no npz). Before a\n"
         "# submit or smoke connects, M must be a commit and every bound row of the login snapshot must be M's blob in this\n"
         "# checkout (exit 7); a submit needs the committed smoke-pass.txt naming the same M (exit 8). Both cert gates pass\n"
         "# only a whole number of at most 9 digits that is enough (exit 4). Power: AC, or battery at 25% or more (exit 3).", 1),
        ("\nOUTROOT=/Users/josephbailey/ibu-chi-data/ensemble-pilot\n", f"\nOUTROOT={OUTROOT}\nGIT=/usr/bin/git\n", 1),
        ("\nSL=$HERE/pilot_login.sh\nSF=$HERE/pilot_fetch.sh\n", "\nSL=$HERE/login_c.sh\nSF=$HERE/fetch_c.sh\n", 1),
        ('  submit) [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> submit <M> [--check-only]"; exit 2; }',
         '  submit|smoke) [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> submit|smoke <M> [--check-only]"; exit 2; }', 1),
        ('RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $M submit" ;;', 'RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $M $MODE" ;;', 1),
        ('  fetch)  [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> fetch [--check-only]"; exit 2; }\n'
         '          FLAG=${4:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200\n'
         '          RCMD="exec timeout -k 10 900 nice -n 19 bash -s fetch" ;;',
         '  fetch)  [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> fetch submit|smoke [--check-only]"; exit 2; }\n'
         '          KIND=$4; FLAG=${5:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200\n'
         '          case "$KIND" in submit|smoke) ;; *) echo "REFUSED: the fetch kind must be submit or smoke"; exit 2 ;; esac\n'
         '          RCMD="exec timeout -k 10 900 nice -n 19 bash -s fetch $KIND" ;;', 1),
        ('*) echo "REFUSED: usage: <sha> <token> submit <M> | fetch [--check-only]"; exit 2 ;;',
         '*) echo "REFUSED: usage: <sha> <token> submit|smoke <M> | fetch submit|smoke [--check-only]"; exit 2 ;;', 1),
        ("""case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac\n""",
         POWER_GATE, 1),
        ('token $TOKEN, AC, cert ${left}s"', 'token $TOKEN, $power, cert ${left}s"', 1),
        ('[ "$left" -ge $(( WALL + 900 )) ] || {',
         '[[ $left =~ ^[0-9]{1,9}$ ]] && [ "$left" -ge $(( WALL + 900 )) ] || {', 1),
        ('  if [ "$lft" -lt $(( wall + 300 )) ]; then',
         '  if ! { [[ $lft =~ ^[0-9]{1,9}$ ]] && [ "$lft" -ge $(( wall + 300 )) ]; }; then', 1),
        ("trap '[ -n \"$SNAPDIR\" ] && { rm -f -- \"$SNAPDIR/s.sh\"; rmdir -- \"$SNAPDIR\"; }' EXIT",
         "trap '[ -n \"$SNAPDIR\" ] && { rm -f -- \"$SNAPDIR/s.sh\" \"$SNAPDIR/blob\"; rmdir -- \"$SNAPDIR\"; }' EXIT", 1),
        ('if [ "$MODE" = submit ]; then\n  ROOT=$(cd "$REPOROOT" && pwd -P)',
         'if [ "$MODE" != fetch ]; then\n  ROOT=$(cd "$REPOROOT" && pwd -P)', 1),
        ('on && (index($2, "/pilot-20261208/tables/") || index($2, "/pilot-20261208/lr/"))',
         'on && (index($2, "/pilot-20261208/tables/") || index($2, "/pilot-20261208/lr/") || index($2, "/pilot-c-20261209/tables/"))', 1),
        ('  echo "blinding: $nt bound table files and the login snapshot name no .tape path"\nfi\n',
         '  echo "blinding: $nt bound table files and the login snapshot name no .tape path"\nfi\n' + PIN_CHECK, 1),
    ], "connect_pilot.sh")
    for key, value in (("SL_SHA", login_sha), ("SF_SHA", fetch_sha)):
        src, n = re.subn(rf"^{key}=.*$", f"{key}={value}", src, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f"REFUSED: no {key}= line")
    return src


def build():
    used = sorted({PW_SUBMIT, PW_SMOKE} & USED_PW)
    if used or PW_SUBMIT == PW_SMOKE:
        raise SystemExit(f"REFUSED: work dir {used or PW_SMOKE} already exists on pscratch or is shared by both modes")
    full, smoke, slr = tables()
    login = login_src(full, smoke, slr).encode()
    fetch = fetch_src().encode()
    launcher = launcher_src(sha(login), sha(fetch)).encode()
    return {FULL: full, SMOKE: smoke, SMOKE_LR: slr, RUN_C: run_src().encode(), SBATCH_C: sbatch_src().encode(),
            LOGIN: login, FETCH: fetch, LAUNCHER: launcher}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    out = build()
    drift = [p.relative_to(HERE).as_posix() for p, b in out.items() if not p.exists() or p.read_bytes() != b]
    if a.check:
        print("pilot-c: " + ("DRIFT in " + ", ".join(drift) if drift else "OK"))
        return 1 if drift else 0
    for p, b in out.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
        if p.suffix == ".sh":
            p.chmod(0o755)
    for p in out:
        print(f"{sha(p)}  {p.relative_to(HERE).as_posix()}")
    print(f"changed: {', '.join(drift) or 'nothing'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
