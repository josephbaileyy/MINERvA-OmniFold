"""cov2d fence of fs4-readout's stage0fetch package (stage0fetch-20261212: the KI-113 rebuild's inputs), at a commit C.

Usage: fence_stage0fetch.py C [--trial]
  C        the commit to fence: the merged main M for the real FENCE_OUT; a branch head with --trial.
  --trial  turns ONLY the "C is on origin/main" gate into a TRIAL line; the last line then reads
           "RESULT: TRIAL CLEAR" or "RESULT: TRIAL STOP (...)", so a trial can never be a FENCE_OUT.
Every package file and record is read with `git show C:path` (the repo is never written). The behaviour probes run the
stager's, the receiver's and the sender's bytes at C, and the connect's destination gate, on synthetic inputs in a
private temp dir beside this file (removed after). Prints GATE: lines and EXACTLY ONE final RESULT line; fails closed.
Based on fence_tapestage.py (f3044157). Sections:
 1. pins: the stated shas of every run file; the connect's SL/SF/SS/SR/TABLE_SPEC pins; hosts, lock, RCMDs, modes, the
    one step s and the one step t; the login's bound rows and table spec; the table re-derived from its records (s0 from
    the 5D Stage 0 INVENTORY + RELEASE-MANIFEST/pscr/shared_inputs-htar sizes + preserve.log/report/post-run; a3 from
    a3_rounding_shifts.json "inputs"); the records at C are origin/main's; NEED_KIB; group (c);
 2. the protected set (36) vs every path; the HARD ITEM (of_inputs_5d.npz's pscratch original is never an input) and
    the BKG ITEM (the same for s5c-20260924/runs/p2/bkg_dump.npz, the 53rd s0 row);
    no /global/cfs, no .tape; read bans; the top is fresh; the login writes only under the top;
 3. HPSS verbs: one `hsi -q "get - : <tar>"`, stdin null; no htar; hsi only in the job lookup; TAR_PATH; precedent;
 4. stager fail-closed points + probes; step t: the sender's properties (TAR_OPTIONS cleared, cd TOP, exactly the
    SHA256SUMS files, no dot-led/'..'/absolute row, no link, no linked dir) + probes; the receiver (physical dests,
    .partial then link at the pin, SHA256SUMS == the received set, a cut stream keeps its record) + probes; an
    end-to-end stager -> send -> recv; and the connect's destination gate run on temp dirs;
 5. registration: the id|name line after the release; the installed release's word match;
 6. L08 own (atime tokens vs the plain a3 opens) and L07/L08 vs the LIVE jobs' code (RS4 repeat, eav139 b3p);
 7. the job: enss0_fetch, ONE held xfer sbatch, no array/srun, scancel/scontrol scope, squeue gate, pair exclusions;
 8. atime-named files at C holding the new top or the family."""
import ast
import hashlib
import io
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import time
import sys
import tarfile
import tempfile
import tokenize

REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
HERE_DIR = os.path.dirname(os.path.abspath(__file__))
_A = sys.argv[2:]
JOBS_SNAPSHOT = None
if _A[-2:-1] == ["--jobs-snapshot"]:
    JOBS_SNAPSHOT, _A = _A[-1], _A[:-2]
if len(sys.argv) < 2 or _A not in ([], ["--trial"]) or not re.fullmatch(r"[0-9a-f]{40}", sys.argv[1]):
    print("RESULT: STOP (usage: fence_stage0fetch.py C [--trial] [--jobs-snapshot STATUS_TXT])")
    sys.exit(2)
C = sys.argv[1]
if sys.version_info[:2] != (3, 14):   # ast.unparse text differs by version (3.12 nests quotes): 74 gates compare it
    print("RESULT: STOP (interpreter %s: run this fence with /opt/homebrew/bin/python3 3.14, the reviewed one)" % sys.version.split()[0])
    sys.exit(1)
TRIAL = _A == ["--trial"]
# --jobs-snapshot (the director, 2026-12-12 ~22:5xZ; the PLANT run only): the live-job list is read from ONE committed
# cov2d status pass (status/cov2d_status.sh status.txt: its "status host= utc=" capture line, squeue --me and sacct, each
# rc 0) instead of ~/.cov2d. Every RESULT line then carries "SNAPSHOT <sha256> captured <utc>", which is never the
# exact line "RESULT: CLEAR", so a snapshot run can never be a FENCE_OUT (the guard takes only that line). The GO-time
# fence reads the LIVE list (no flag) and STOPs on any unmapped job.
SNAP = None
if JOBS_SNAPSHOT is not None:
    def _snap_stop(why):
        print("RESULT: %sSNAPSHOT STOP (jobs-snapshot %s: %s)" % ("TRIAL " if TRIAL else "", JOBS_SNAPSHOT, why))
        sys.exit(1)
    if not os.path.isfile(JOBS_SNAPSHOT) or os.path.islink(JOBS_SNAPSHOT):
        _snap_stop("not a regular file")
    _sb = open(JOBS_SNAPSHOT, "rb").read()
    try:
        _st = _sb.decode("ascii")
    except UnicodeDecodeError:
        _snap_stop("not ASCII")
    _cap = re.findall(r"^status host=(\S+) utc=(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ) ids=\S+ qos=[01]$", _st, re.M)
    _sec = {}
    for _name, _hdr in (("sacct", "JobID|JobName|Partition|QOS|State|ExitCode|Submit|Start|End|Elapsed|Timelimit|Reason"),
                        ("squeue --me", "JOBID|NAME|PARTITION|QOS|STATE|REASON|START_TIME|TIME|TIME_LIMIT")):
        _m = re.findall(r"^== %s\n%s\n((?:[^=\n][^\n]*\n)*)== rc (\d+)$" % (re.escape(_name), re.escape(_hdr)), _st, re.M)
        if len(_m) != 1 or _m[0][1] != "0":
            _snap_stop("the %s section is not exactly one block with its header and rc 0" % _name)
        _sec[_name] = [l.split("|") for l in _m[0][0].splitlines()]
    if len(_cap) != 1 or _st.count("\n== end\n") != 1 or not re.search(r"^connect rc 0; local end \S+Z$", _st, re.M):
        _snap_stop("no single capture line / == end / connect rc 0")
    _rows = [(r[0], r[1], r[4]) for r in _sec["sacct"]] + [(r[0], r[1], r[4]) for r in _sec["squeue --me"]]
    if any(len(r) != 12 for r in _sec["sacct"]) or any(len(r) != 9 for r in _sec["squeue --me"]) \
            or any(not re.fullmatch(r"\d+(_[0-9\[\],-]+)?", j) or not re.fullmatch(r"[A-Za-z0-9_.-]+", n) for j, n, _ in _rows):
        _snap_stop("a malformed row")
    _TERMS = ("COMPLETED", "FAILED", "CANCELLED", "TIMEOUT", "OUT_OF_MEMORY", "NODE_FAIL", "PREEMPTED", "BOOT_FAIL", "DEADLINE")
    _live = {}
    for j, n, stt in _rows:   # every squeue row is live; a sacct row is live unless its State is terminal (unknown = live)
        if (j, n, stt) in [(r[0], r[1], r[4]) for r in _sec["sacct"]] and stt.split()[0] in _TERMS:
            continue
        _live[j] = n
    SNAP = {"sha": hashlib.sha256(_sb).hexdigest(), "captured": _cap[0][1], "host": _cap[0][0],
            "fj": [[j, n] for j, n in sorted(_live.items())], "term": set()}
    print("0. jobs-snapshot %s sha256 %s captured %s on %s: live %s" % (JOBS_SNAPSHOT, SNAP["sha"], SNAP["captured"], SNAP["host"], SNAP["fj"]))
SNAPTAG = ("SNAPSHOT %s captured %s " % (SNAP["sha"], SNAP["captured"])) if SNAP else ""
B = "docs/orchestration/state/measurement-paper/5d-community-20261024"
ENS = B + "/ensemble-20261207"
PKG = ENS + "/stage0fetch-20261212"
CON, LOG, SBA, STG, TAB, FET = (PKG + "/connect_tapestage.sh", PKG + "/login_tapestage.sh", PKG + "/sbatch_tapestage.sh",
                                PKG + "/stage_tape.py", PKG + "/tables/stage.json", PKG + "/fetch_tapestage.sh")
SND, RCV, MK, RDM = PKG + "/send_stage0.sh", PKG + "/recv_stage0.py", PKG + "/make_tapestage.py", PKG + "/README.md"
TAB2 = PKG + "/tables/stage2.json"                        # run 2 (groups rpd, rb)
STATED = {CON: "77a11071ea86193933b0654a6b29fb6d931e39c992196ea194c659e0f6535060",
          LOG: "b68c7978ccdd7c4bc79df4904cc1f4d61cb11ab06f5b184ea296f8c82008b5f2",
          SBA: "b02c026085cf3e84043501efd011f07081ad2dd0e6da237a64b66a04e754c949",
          STG: "18b525b2921616cf364af7a1c7622a8867b455a1c80763de25394bfcbe660d6d",
          TAB: "70764a1cf085004dab9fbf352bfcfa939e50075ba413ae91158ffdb0bd9efd5f",
          FET: "943b64d5555d638f84b67b1d4d3d4f7fe6c05740c9f1955a1e85da7e007b6e71",
          SND: "516b575c5c7541a79b86a63d29f2f9242e8bff8b64d3b8ff3cb9ad2114709884",
          RCV: "86b530df0cb5c857bd6c0986c01a34d4582cca0bb865d0364ec77168c6eed58d",
          MK: "e9286421ca11b9f8ccded297ff3144323900049a857abed240e2b6036bb70278",
          TAB2: "a415b7cc89afc3fb9e745230c429f81030939051b7f8fa53a5b7d7e1d361b304"}
RUN = (CON, LOG, SBA, STG, TAB, TAB2, FET, SND, RCV)          # the files that run (laptop or NERSC) or are read by them
PROT_SHA = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"
P = "/pscratch/sd/j/josephrb"
TOP = P + "/ensemble-stage0fetch-20261212"
TOP2 = P + "/ensemble-stage0fetch2-20261212"                # run 2's TOP
# run 1 ended (fetch receipts 20261212T110816Z): its TOP is named by cov2d's run-1 fence record and the pscratch listing
RUN1_TOP_NAMED_BY = ("docs/orchestration/state/cov2d-fences-20261212/stage0fetch-f67ff013/fence_stage0fetch.py",
                     "docs/orchestration/state/cov2d-fences-20261212/stage0fetch-f67ff013/plants_stage0fetch.py",
                     "docs/orchestration/state/pscratch-listing-20261212/listing-20261212T111213Z/listing.json",
                     "docs/orchestration/state/pscratch-listing-20261212/listing-20261212T111213Z/listing.txt")
SLOCK = P + "/ensemble-stage0fetch-submit.lock"             # run 2's package submit lock (read 4/5)
J = "enss0_fetch"
FAM_RE = r"[a-z0-9_]+"
TCMD_WANT = "exec /usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/timeout -k 10 1500 /usr/bin/nice -n 19 /bin/bash --noprofile --norc -s $SEND"
HPSS_TAR = "/home/j/josephrb/mnv-5d-stage0-inputs-20261023/stage0-inputs.tar"
TAR_SHA, TAR_BYTES = "5bd51c146f59356335b5213818ace82dc6d393b4e07a24ced10369a5e5d85f26", 3303587840   # the directive's
D5 = "docs/orchestration/state/measurement-paper/5d-design-20261023"
INV, INV_SHA = D5 + "/stage0/INVENTORY.sha256", "267c6c7cd2ad22bb857e024c382a75b29d1079845cbf692c97ff6e315ab85666"
PLOG, POSTRUN, REPORT = D5 + "/stage0/receipts-P/preserve.log", D5 + "/stage0/receipts-P/post-run.txt", D5 + "/STAGE0-PRESERVE-REPORT.md"
MANIFEST = B + "/release-finegrid-20261207/RELEASE-MANIFEST.tsv"
PSCR = "docs/orchestration/state/2d-closeout/stageF/methods/methods-short-20261109/pscr-20261112/session/fetch.out.txt"
A3REC = "docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109/cluster/a3_rounding_shifts.json"
A3_DIR = P + "/s5e-20260925/runs/cand/assess/data/"
DATA = P + "/s5p-20260926/runs/s2/num/data/"
OFIN = P + "/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz"
CENTRAL_SHA = "fb5cc6798b97b5902ad8f0fecbc49990271f7772f98d3063c1dc8596340e680c"
OFIN_SHA = "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f"
# the 53rd s0 row (REF-G1 p2): INVENTORY line 425; its pscratch original is an EXACT member of the 36
BKG = P + "/s5c-20260924/runs/p2/bkg_dump.npz"
BKG_SHA, BKG_LINE = "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955", 425
HTARLOG = B + "/fd/retention-20261110/hpss-20261111/cluster/logs/htar-shared_inputs.log.txt"
HSUMS = B + "/fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.shared_inputs"
DEST_S0 = "/Users/josephbailey/ibu-chi-data/ki113-rebuild/stage0"
DEST_A3 = "/Users/josephbailey/ibu-chi-data/ki113-rebuild/a3"
DEST_RPD = "/Users/josephbailey/ibu-chi-data/ki113-rebuild/rpd"
DEST_RB = "/Users/josephbailey/ibu-chi-data/ki113-rebuild/rb"
PINS_FILE = "docs/orchestration/login-pins.txt"
PRECEDENT = ENS + "/copy-20261209/ensemble_hpss.sh"
RELEASE = "/Users/josephbailey/cov2d-ops/rev11-installed/cov2d-window-release.sh"
PAIRS = "/Users/josephbailey/cov2d-ops/rev11-installed/pair-exclusions.tsv"
OWN_PAIR = ("^enss0_unlock_?", "^enss0_fetch", "R3-UNLOCK-FETCH")   # the ONE pair row the family may sit under (R3, 2026-12-12)
ATIME_TOK = re.compile(r"atime|ATIME|DEVIATION|NOATIME")
BAN = re.compile(r"(?i)cov2d|(?<![0-9a-f])t2a(?![0-9a-f])|g2r|regrade|ibu-coverage-[pf]|ibucov-data|(pr|#)-?1470")
# the code map of registered jobs that may be live: job, family, commit, the file that names what they run or read.
# The live set is re-read at each run: cov2d's fenced-jobs.tsv minus the jobs the window ledger records TERMINAL.
FENCED, LEDGER = "/Users/josephbailey/.cov2d/fenced-jobs.tsv", "/Users/josephbailey/.cov2d/window-ledger.tsv"
LIVE_MAP = [("63050573", "enspilotps_repeat", "d61c76fdec3dddfbbdc6824d84bb736f33e544e9",
         ENS + "/ll5d-pilot-part-20261210/login_part.sh"),
        ("63052658", "eav139_b3p", "985a981b55ffede92c33337608e8b37db9dc11fe",
         "docs/orchestration/state/v2-20261130/eavail139/binding3/config-p-cv.json"),
        # eav139 U-B (registered 22:23:52Z under ACK-COV2D-UBSUBMIT-20261212T221709Z, GO DIR-GO-UB-SUBMIT-20261212 at M 80583841)
        ("63090886", "eav139_u1b", "805838413065e371c18283ea04e6ea75a4c8e34d",
         "docs/orchestration/state/v2-20261130/eavail139/binding-u1/config-ub-lane0.json")]
# family maps (the job id is not known before submit): family, commit, anchor, job-id floor (exclusive). The floor is
# above every older job of the family (eav139_order3 63062532, terminal; U-B 63090886 was submitted before order3 rev 6).
O3_DIR = "docs/orchestration/state/v2-20261130/eavail139/binding-order3"
LIVE_FAM = [("eav139_order3", "2e6cc2ae8fcd00af3f982717f2277c75676c2c65", O3_DIR + "/eav139_order3.sbatch", 63090886)]
O3_CODE = ["3d-unfolding/genie/gen_to_xsec5d.py", "3d-unfolding/genie/gen5d_flux_reweight.py", "3d-unfolding/genie/gen5d_flux_supplement.py",
           "3d-unfolding/genie/nuwro_to_flat_5d.C", "3d-unfolding/genie/setup_nuwro.sh", "nd-unfolding/s5p_mc_truth_pred.py"]
O3_135 = "aae9cf152cc1878dd66da73d5c25a9933d8956f1"     # 2953727fc^: the job stages the 135 macro from it
UB_DIR = "docs/orchestration/state/v2-20261130/eavail139/binding-u1"
UB_ROOT = P + "/eav139-u1b"
EAV_CFG = ["docs/orchestration/state/v2-20261130/eavail139/binding3/config-p-%s.json" % f for f in ("cv", "mp1", "b5")]
# an a3 path, the a3 dir, one of its ancestors below P (ending at a component boundary), the new top or the family
LIVE_TOK = re.compile(r"cand/assess/data|s5e-20260925(/runs(/cand(/assess)?)?)?(?![A-Za-z0-9_/.-])|ensemble-stage0fetch|enss0_"
                      r"|mnv-5d-stage0-inputs"
                      r"|fd-rpd-20261103|nd-unfolding/boot_nd_5d")      # run 2's pscratch sources (rpd, rb)
# reviewed hits that are not reads, each re-verified by exempt_ok at every run
LIVE_EXEMPT = {("63050573", "nd-unfolding/s5p_stage1_inspect.py"):
               "the glob of cand/assess/data/boot is inside main(); the LL5D job imports the module for its grid only, and "
               "no bound file passes --s5e-runs or calls its main"}


def data_root_ok(f, t):
    """U-B (eav139_u1b): unfold_nd_omnifold_unbinned.py's _DATA_ROOT = the shared checkout literal is used ONLY to build
    _DATA_2D, and _DATA_2D ONLY in f"{_DATA_2D}/baseline_flux/..." defaults; the file never names boot_nd_5d, rb or
    res_boot, and the literal appears once. Then it is not a read of run 2's rb members (which sit under that root)."""
    if not f.endswith("nd-unfolding/unfold_nd_omnifold_unbinned.py"):
        return False
    lit_n = len(re.findall(r'"/pscratch/sd/j/josephrb/MINERvA-OmniFold"', t))
    root_uses = re.findall(r"\b_DATA_ROOT\b.*", t)
    d2 = re.findall(r"\b_DATA_2D\b[^\n]*", t)
    return lit_n == 1 and t.count("/pscratch/sd/j/josephrb/MINERvA-OmniFold") == 1 \
        and root_uses == ['_DATA_ROOT = "/pscratch/sd/j/josephrb/MINERvA-OmniFold"', '_DATA_ROOT}/2d-unfolding"'] \
        and len(d2) >= 1 and d2[0] == '_DATA_2D = f"{_DATA_ROOT}/2d-unfolding"' \
        and all(x.startswith("_DATA_2D}/baseline_flux/") for x in d2[1:]) \
        and not re.search(r"boot_nd|res_boot|/rb/", t)


def o3_repo_ok(f, t, drv):
    """order3 (eav139_order3): gen5d_flux_reweight.py's REPO = the shared checkout literal (once) feeds ONLY f"{REPO}/..."
    defaults under 3d-unfolding/genie, 2d-unfolding/baseline_flux and MINERvA101/opt/lib (never boot_nd_5d / rb), AND the
    job's driver (same commit) rebinds gfr.REPO to its staged copy and Stops on any module path outside the job root
    and /cvmfs (module_paths includes gfr.REPO and every DEFAULTS string). Then it is not a read of run 2's rb members."""
    if not f.endswith("3d-unfolding/genie/gen5d_flux_reweight.py"):
        return False
    uses = re.findall(r"\{REPO\}/([^\"]*)\"", t)
    if drv is None:          # the driver as THIS live scan read it (listed before the module in the order3 file list)
        return False
    return t.count("/pscratch/sd/j/josephrb/MINERvA-OmniFold") == 1 and 'REPO = "/pscratch/sd/j/josephrb/MINERvA-OmniFold"\n' in t \
        and len(re.findall(r"\bREPO\b", t)) == 1 + len(uses) and uses \
        and all(u.startswith(("3d-unfolding/genie", "2d-unfolding/baseline_flux", "MINERvA101/opt/lib")) for u in uses) \
        and not re.search(r"boot_nd|res_boot|/rb/", t) \
        and drv.count('    gfr.S5P, gfr.REPO = S, f"{new}/staged/MINERvA-OmniFold"\n') == 1 \
        and drv.count('    out = [v for v in gfr.DEFAULTS.values() if isinstance(v, str)] + [gfr.S5P, gfr.REPO]\n') == 1 \
        and drv.count('        if not (under(p, new) or p.startswith("/cvmfs/")):\n            raise Stop(f"a redirected module path {p} is outside the job root and /cvmfs")\n') == 1


def exempt_ok(job, f, n, t, texts, files, commit):
    """The hit line lies inside def main of f; no other bound file of the job names --s5e-runs/s5e_runs or calls
    <alias>.main( on f's module or runs f as a script."""
    mod = f.rsplit("/", 1)[1][:-3]
    fn = [x for x in ast.parse(t).body if isinstance(x, ast.FunctionDef) and x.name == "main"]
    if len(fn) != 1 or not (fn[0].lineno <= n <= fn[0].end_lineno):
        return False
    aliases = {mod}
    for g_ in files:
        tg = texts.get(g_)
        if tg is None:
            try:
                tg = texts[g_] = git("show", "%s:%s" % (commit, g_)).decode("utf-8", "replace")
            except subprocess.CalledProcessError:
                return False
        aliases |= set(re.findall(r"import %s as (\w+)" % mod, tg)) | set(re.findall(r"(\w+) = importlib\.import_module\(\"%s\"\)" % mod, tg))
    for g_ in files:
        if g_ == f:
            continue
        tg = texts[g_]
        if re.search(r"--s5e-runs|s5e_runs", tg) or any(re.search(r"\b%s\.main\(" % a_, tg) for a_ in aliases) \
                or re.search(r"%s\.py\"?\s*,\s*\"--|-m\"?\s*,\s*\"?%s" % (mod, mod), tg):
            return False
    return True

gates = []
notes = []


def gate(m):
    gates.append(m)
    print("GATE:", m)


def note(m):
    notes.append(m)
    print("NOTE:", m)


def git(*a):
    return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, check=True).stdout


def show(p):
    return git("show", "%s:%s" % (C, p))


def text(p):
    return show(p).decode("utf-8")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def under(a, b):
    return a == b or a.startswith(b.rstrip("/") + "/")


OPEN_ROOT_REVIEWED = 'def open_root():\n    """A directory fd for A3_ROOT (read 3): its real path must be one of A3_ROOT_REAL, and that real path is walked\n    from / one component at a time, O_DIRECTORY|O_NOFOLLOW, so no link at or above A3_ROOT can lead anywhere else."""\n    real = os.path.realpath(A3_ROOT)\n    if real not in A3_ROOT_REAL:\n        raise Refused(f"BAD: {A3_ROOT} resolves to {real}, not one of {\', \'.join(A3_ROOT_REAL)}")\n    cur = os.open(\'/\', os.O_RDONLY | os.O_DIRECTORY)\n    try:\n        for part in real.strip(\'/\').split(\'/\'):\n            nxt = os.open(part, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY, dir_fd=cur)\n            os.close(cur)\n            cur = nxt\n    except BaseException:\n        os.close(cur)\n        raise\n    return cur'


def walk_check(stg, am, prot):
    """The a3 walk (open_a3) vs atime and the 36: (a) its directory fds are used ONLY as the next openat's dir_fd and
    closed (no listing, read, fstat or fdopen of a directory fd; no listdir/scandir/walk/glob anywhere in the stager);
    (b) the components it opens are an a3 table path's, and none of those dirs/files is in or over/under the 36 (A3_ROOT
    itself excepted: the start, opened only); (c) each directory fd is closed (in the loop, and in a finally)."""
    ok = True
    t = ast.parse(stg)
    fns = [nd for nd in ast.walk(t) if isinstance(nd, ast.FunctionDef) and nd.name == "open_a3"]
    if len(fns) != 1:
        gate("WALK: not exactly one open_a3")
        return False
    fn = fns[0]
    par = {}
    for nd in ast.walk(fn):
        for ch in ast.iter_child_nodes(nd):
            par[ch] = nd
    dirfds = set()
    for nd in ast.walk(fn):
        if isinstance(nd, ast.Assign) and isinstance(nd.value, ast.Call) and ast.unparse(nd.value.func) == "os.open" \
                and "O_DIRECTORY" in ast.unparse(nd.value):
            dirfds |= {x.id for x in nd.targets if isinstance(x, ast.Name)}
        if isinstance(nd, ast.Assign) and isinstance(nd.value, ast.Call) and ast.unparse(nd.value) == "open_root()":
            dirfds |= {x.id for x in nd.targets if isinstance(x, ast.Name)}
        if isinstance(nd, ast.Assign) and isinstance(nd.value, ast.Name) and nd.value.id in dirfds:
            dirfds |= {x.id for x in nd.targets if isinstance(x, ast.Name)}
    bad_use = []
    for nd in ast.walk(fn):
        if isinstance(nd, ast.Name) and nd.id in dirfds and isinstance(nd.ctx, ast.Load):
            p_ = par.get(nd)
            if isinstance(p_, ast.keyword) and p_.arg == "dir_fd":
                continue
            if isinstance(p_, ast.Call) and ast.unparse(p_.func) == "os.close" and p_.args == [nd]:
                continue
            if isinstance(p_, ast.Assign) and p_.value is nd and all(isinstance(x, ast.Name) and x.id in dirfds for x in p_.targets):
                continue
            bad_use.append("%d: %s" % (nd.lineno, ast.unparse(p_)[:70]))
    lists = sorted("%d: %s" % (nd.lineno, ast.unparse(nd)[:60]) for nd in ast.walk(t) if isinstance(nd, ast.Call)
                   and re.search(r"(^|\.)(listdir|scandir|walk|fwalk|glob|iglob|fdopendir|getdents|iterdir|rglob)$", ast.unparse(nd.func)))
    print("2. WALK (a): directory fds %s; uses other than dir_fd/close/rebind %d; listings in the stager %d"
          % (sorted(dirfds), len(bad_use), len(lists)))
    if dirfds != {"cur", "nxt"} or bad_use or lists:
        ok = False
        gate("WALK (a): a walk directory fd is used beyond dir_fd/close, or the stager lists a directory: %r %r" % (bad_use, lists))
    oc = [ast.unparse(nd) for nd in ast.walk(fn) if isinstance(nd, ast.Call) and ast.unparse(nd.func) == "os.open"]
    want_oc = sorted(["os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=cur)",
                      "os.open(parts[-1], os.O_NONBLOCK | os.O_RDONLY | os.O_NOFOLLOW, dir_fd=cur)"])
    loops = [nd for nd in ast.walk(fn) if isinstance(nd, ast.For)]
    tries = [nd for nd in fn.body if isinstance(nd, ast.Try)]
    comp_ok = len(loops) == 1 and ast.unparse(loops[0].iter) == "parts[:-1]" and ast.unparse(loops[0].target) == "part" \
        and "parts = path[len(A3_ROOT):].split('/')" in [ast.unparse(x) for x in fn.body] \
        and sum(isinstance(nd, ast.Name) and nd.id == "path" for nd in ast.walk(fn)) == 3 \
        and "cur = open_root()" in [ast.unparse(x) for x in fn.body]
    # run 2 (read 3): A3_ROOT is reached by open_root's walk from / (the reviewed function, verbatim by AST)
    ors = [nd for nd in ast.walk(t) if isinstance(nd, ast.FunctionDef) and nd.name == "open_root"]
    root_fn_ok = len(ors) == 1 and ast.unparse(ors[0]) == OPEN_ROOT_REVIEWED \
        and sum(isinstance(nd, ast.Call) and ast.unparse(nd.func) == "open_root" for nd in ast.walk(t)) == 1 \
        and re.search(r'^A3_ROOT_REAL = \("/pscratch/sd/j/josephrb",\)$', stg, re.M) is not None
    print("2. WALK: open_root is the reviewed walk from / (O_DIRECTORY|O_NOFOLLOW, A3_ROOT_REAL a 1-tuple): %s" % root_fn_ok)
    if not root_fn_ok:
        ok = False
        gate("WALK (root): open_root is not the reviewed walk from / to A3_ROOT_REAL (a 1-tuple), called once from open_a3")
    pres = [ast.unparse(nd) for nd in sorted((nd for nd in ast.walk(fn) if isinstance(nd, ast.Call) and ast.unparse(nd.func) in ("os.stat", "os.lstat", "os.fstat")),
                                             key=lambda x: (x.lineno, x.col_offset))]
    if pres != ["os.stat(parts[-1], dir_fd=cur, follow_symlinks=False)", "os.fstat(fd)"]:
        ok = False
        gate("WALK (b): open_a3's stats are not the reviewed lstat-by-name then fstat: %r" % pres)
    if sorted(oc) != want_oc or not comp_ok:
        ok = False
        gate("WALK (b): open_a3's opens / components are not the reviewed walk over the member path: %r" % oc)
    close_ok = len(tries) == 1 and [ast.unparse(x) for x in tries[0].finalbody] == ["os.close(cur)"] and len(loops) == 1 \
        and [ast.unparse(x) for x in loops[0].body] == ["nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=cur)",
                                                        "os.close(cur)", "cur = nxt"] \
        and loops[0] in list(ast.walk(tries[0]))
    print("2. WALK (c): every directory fd closed (in the loop, and in a finally): %s" % close_ok)
    if not close_ok:
        ok = False
        gate("WALK (c): the walk's directory fds are not all closed (loop close + finally)")
    # (b) the directories and files the walk opens, from the table's a3 members
    root = "/pscratch/sd/j/josephrb"
    opened = set()
    for m in am:
        rel = m["member"][len(root) + 1:].split("/")
        if not m["member"].startswith(root + "/") or any(not re.fullmatch(r"[A-Za-z0-9_.+-]+", c) or c in (".", "..") for c in rel):
            ok = False
            gate("WALK (b): a3 member %s is not a clean path below %s" % (m["member"], root))
            continue
        for i in range(1, len(rel) + 1):
            opened.add(root + "/" + "/".join(rel[:i]))
    clash = sorted((x, q) for x in opened for q in prot if under(x, q))
    over = sorted({x for x in opened for q in prot if under(q, x) and q != x})
    print("2. WALK (b): walked directories that are ancestors of a protected path (opened O_DIRECTORY only, never listed): %s" % over)
    for x in over:
        if x in {m["member"] for m in am}:
            ok = False
            gate("WALK (b): a staged FILE %s is an ancestor of a protected path?" % x)
    under_root = [q for q in prot if under(q, root) and q != root]
    print("2. WALK (b): %d dirs/files opened below A3_ROOT; overlaps with the 36: %d; the start A3_ROOT is over %d of the 36 (opened only)"
          % (len(opened), len(clash), len(under_root)))
    for x, q in clash:
        ok = False
        gate("WALK (b): the walk opens %s, over/under the protected %s" % (x, q))
    return ok


def ctext(t):
    """A shell file's code: full-line comments dropped (a needle or an order must be met by code, not a comment)."""
    return "\n".join(line for n, line, u in code_lines(t)) + "\n"


def pycode(t):
    """A Python file with every comment removed (tokenize), lines kept: needles are counted in code only."""
    cuts = {}
    for tok in tokenize.generate_tokens(io.StringIO(t).readline):
        if tok.type == tokenize.COMMENT:
            cuts[tok.start[0]] = tok.start[1]
    out = []
    for i, l in enumerate(t.splitlines(keepends=True), 1):
        if i in cuts:
            l = l[:cuts[i]].rstrip() + ("\n" if l.endswith("\n") else "")
        out.append(l)
    return "".join(out)


PARENTS = {}


def ancestors(tree, nd):
    if id(tree) not in PARENTS:
        PARENTS[id(tree)] = {ch: x for x in ast.walk(tree) for ch in ast.iter_child_nodes(x)}
    par, out = PARENTS[id(tree)], []
    while nd in par:
        nd = par[nd]
        out.append(nd)
    return out


LOOPS = (ast.For, ast.AsyncFor, ast.While, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.Lambda)


def enclosing(tree, nd):
    """(the function a node is in, the loops between it and that function)."""
    anc = ancestors(tree, nd)
    fn = next((a for a in anc if isinstance(a, (ast.FunctionDef, ast.AsyncFunctionDef))), None)
    return fn, [a for a in (anc[:anc.index(fn)] if fn else anc) if isinstance(a, LOOPS)]


def hsi_once(tree, popen):
    """D01: a site count misses one site run twice. The Popen must sit in no loop of its function (open_source), which
    is called once, from no loop, in stage_group; stage_group is called once, in main's `for g in GROUPS` (a3, s0), in
    the else of `if g == 'a3'`: so one hsi invocation per run. Neither function is referenced other than by that call."""
    path, ok = [], True
    fn, loops = enclosing(tree, popen)
    path.append("Popen in %s (loops %d)" % (fn.name if fn else None, len(loops)))
    ok = ok and fn is not None and fn.name == "open_source" and not loops
    for want_caller in ("stage_group", "main"):
        if not ok:
            break
        calls_ = [x for x in ast.walk(tree) if isinstance(x, ast.Call) and ast.unparse(x.func) == fn.name]
        refs = [x for x in ast.walk(tree) if isinstance(x, ast.Name) and x.id == fn.name]
        if len(calls_) != 1 or len(refs) != 1:
            path.append("%s called %d x, referenced %d x" % (fn.name, len(calls_), len(refs)))
            ok = False
            break
        caller, loops = enclosing(tree, calls_[0])
        path.append("%s() once in %s (loops %s)" % (fn.name, caller.name if caller else None,
                                                    [ast.unparse(l_.target) + " in " + ast.unparse(l_.iter) for l_ in loops if isinstance(l_, ast.For)] or len(loops)))
        if caller is None or caller.name != want_caller:
            ok = False
        elif want_caller == "stage_group":
            ok = not loops
        else:
            branch = [a for a in ancestors(tree, calls_[0]) if isinstance(a, ast.If) and ast.unparse(a.test) == "g == 'a3'"]
            in_else = len(branch) == 1 and any(calls_[0] is x for st in branch[0].orelse for x in ast.walk(st))
            ps = [a for a in ancestors(tree, calls_[0]) if isinstance(a, ast.If) and ast.unparse(a.test) == "g in PS_DIRS"]
            in_else = in_else and len(ps) == 1 and any(calls_[0] is x for st in ps[0].orelse for x in ast.walk(st))
            ok = len(loops) == 1 and isinstance(loops[0], ast.For) and ast.unparse(loops[0].target) == "g" \
                and ast.unparse(loops[0].iter) == "run" and in_else
            path.append("else of `if g == 'a3'`: %s" % in_else)
        fn = caller
    print("3. HSI ONCE (AST path): %s -> %s" % (" <- ".join(path), "one invocation per run" if ok else "NOT shown once"))
    if not ok:
        gate("HSI ONCE: the hsi Popen may run more than once per run (a loop, a second caller, or an alias): %s" % " <- ".join(path))


def promo_order(tree):
    """D01: the stager's order by code, not by comment: in main's try, the staging loop (for g in GROUPS: a3 via
    stage_files, s0 via stage_group), then the one promote loop, then SHA256SUMS."""
    mains = [x for x in ast.walk(tree) if isinstance(x, ast.FunctionDef) and x.name == "main"]
    tries = [t_ for t_ in ast.walk(mains[0]) if isinstance(t_, ast.Try)
             and any(isinstance(x, ast.For) and ast.unparse(x.iter) == "run" for x in t_.body)] if len(mains) == 1 else []
    body = [ast.unparse(x) for x in tries[0].body] if len(tries) == 1 else []
    st = [i for i, x in enumerate(tries[0].body) if isinstance(x, ast.For) and ast.unparse(x.iter) == "run"] if body else []
    pr = [i for i, x in enumerate(body) if "promote(" in x]
    sm = [i for i, x in enumerate(body) if "write_ro(os.path.join(top, 'SHA256SUMS')" in x]
    allp = [x for x in ast.walk(tree) if isinstance(x, ast.Call) and ast.unparse(x.func) == "promote"]
    stage_in = len(st) == 1 and "stage_files(" in body[st[0]] and "stage_group(" in body[st[0]] and "promote(" not in body[st[0]]
    print("4. stager order (AST, main's try): staging loop %s, promote %s, SHA256SUMS %s; promote calls %d"
          % (st, pr, sm, len(allp)))
    if not (len(st) == 1 and len(pr) == 1 and len(sm) == 1 and st[0] < pr[0] < sm[0] and len(allp) == 1 and stage_in):
        gate("STAGER ORDER: a3+s0 staged, then the one promote loop, then SHA256SUMS: not so in code (AST)")


def s0_order(tree):
    """D01 (B): in stage_group's `for info in tf` loop, every check on a member precedes the first statement that writes
    or reads its bytes, by AST statement position: lookup, link/symlink, special file, unlisted skip, twice, size, then
    the write. And the write path is built from the table's dest only, never from the tar member's name."""
    sg = [x for x in ast.walk(tree) if isinstance(x, ast.FunctionDef) and x.name == "stage_group"]
    lp = [x for x in ast.walk(sg[0]) if isinstance(x, ast.For) and ast.unparse(x.iter) == "tf" and ast.unparse(x.target) == "info"] if len(sg) == 1 else []
    if len(lp) != 1:
        gate("S0 ORDER: not exactly one `for info in tf` loop in stage_group")
        return
    body = lp[0].body
    src_ = [ast.unparse(x) for x in body]
    def one(pred):
        ix = [i for i, x in enumerate(body) if pred(x)]
        return ix[0] if len(ix) == 1 else -1
    ifs = lambda t_: (lambda x: isinstance(x, ast.If) and ast.unparse(x.test) == t_)
    pos = {"lookup": one(lambda x: ast.unparse(x) == "m = want.get(info.name)"),
           "link": one(ifs("info.islnk() or info.issym()")),
           "special": one(ifs("not (info.isfile() or info.isdir())")),
           "unlisted": one(lambda x: ifs("m is None")(x) and [ast.unparse(y) for y in x.body] == ["continue"] and not x.orelse),
           "twice": one(ifs("info.name in seen")),
           "size": one(lambda x: isinstance(x, ast.If) and ast.unparse(x.test).startswith("not info.isfile() or ")),
           "write": next((i for i, x in enumerate(src_) if re.search(r"os\.open\(|extractfile\(|\.write\(|partials\.append|\.read\(", x)), -1)}
    lk = body[pos["link"]] if pos["link"] >= 0 else None
    link_ok = lk is not None and [ast.unparse(y) for y in lk.body][-1:] == ["continue"] and isinstance(lk.body[0], ast.If) \
        and ast.unparse(lk.body[0].test) == "m is not None" and isinstance(lk.body[0].body[0], ast.Raise)
    sp_ok = pos["special"] >= 0 and isinstance(body[pos["special"]].body[0], ast.Raise)
    order = [pos[k] for k in ("lookup", "link", "special", "unlisted", "twice", "size", "write")]
    print("4. s0 member loop (AST statement positions): %s; link block refuses/skips %s; special refuses %s"
          % (pos, link_ok, sp_ok))
    if min(order) < 0 or order != sorted(order) or len(set(order)) != len(order) or not link_ok or not sp_ok:
        gate("S0 ORDER: a member check is missing or after the first write/read of its bytes (AST order %s)" % pos)
    wp = [ast.unparse(x) for x in ast.walk(sg[0]) if isinstance(x, ast.Assign) and ast.unparse(x.targets[0]) == "part"]
    named = [ast.unparse(x)[:70] for x in ast.walk(sg[0]) if isinstance(x, ast.Call) and re.match(r"(os\.|open$)", ast.unparse(x.func))
             and "info." in " ".join(ast.unparse(a) for a in x.args)]
    if wp != ["part = os.path.join(top, m['dest'] + '.partial')"] or named:
        gate("S0 ORDER: an s0 write path is built other than from the table's dest (or from the tar member's name): %r %r" % (wp, named))


GLOBAL_PY = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
NAMEC = "A-Za-z0-9_.+-"


def global_scan(files):
    """D01 (3): /global, CFS and lookalike paths, per OCCURRENCE (not per line, not by a component class), in the whole
    text (comments too) of every run file. Allowed: /global only as the reviewed python (sbatch) or GIT_CONFIG_GLOBAL;
    no cfs/dvs token at all; no scratch component other than pscratch; a pscratch/ path only under /pscratch/sd/j/josephrb
    followed by a non-name char; /home/ only as /home/j/josephrb/ (HPSS); josephrb never followed by a name char."""
    bad = []
    for p, t in files:
        f = os.path.basename(p)
        def hit(kind, m):
            ls_ = t.rfind("\n", 0, m.start()) + 1
            pre = t[ls_:m.start()]
            kind += " (in a comment)" if re.search(r"(^|\s)#", re.sub(r'"[^"]*"|\'[^\']*\'', "", pre)) else ""
            bad.append("GLOBAL/CFS [%s] %s:%d %r" % (kind, f, t.count("\n", 0, m.start()) + 1,
                                                     t[max(0, m.start() - 30):m.end() + 30].replace("\n", "|")))
        for m in re.finditer(r"(?i)global", t):
            i = m.start()
            ok_py = p == SBA and t.startswith(GLOBAL_PY, i - 1) and not re.match("[%s/]" % NAMEC, t[i - 1 + len(GLOBAL_PY):][:1] or " ")
            ok_git = t.startswith("GIT_CONFIG_GLOBAL=/dev/null", i - len("GIT_CONFIG_")) and not re.match("[A-Za-z0-9_]", t[i - len("GIT_CONFIG_") - 1:i - len("GIT_CONFIG_")] or " ")
            if not (ok_py or ok_git):
                hit("global", m)
        for m in re.finditer(r"(?i)(?<![A-Za-z0-9])(?:cfs|dvs)", t):
            hit("cfs", m)
        for m in re.finditer(r"(?i)(?<![A-Za-z0-9])scratch", t):
            if not (p == LOG and t.startswith("--licenses=SCRATCH ", m.start() - len("--licenses="))):   # the xfer job's license
                hit("scratch", m)
        for m in re.finditer(r"(?i)pscratch(?=/)", t):
            if not re.match(r"/sd/j/josephrb(?![%s])" % NAMEC, t[m.end():]):
                hit("pscratch", m)
        for m in re.finditer(r"(?i)/home/", t):
            if not t.startswith("j/josephrb/", m.end()):
                hit("home", m)
        for m in re.finditer(r"(?i)josephrb", t):
            if re.match("[%s]" % NAMEC, t[m.end():][:1] or " "):
                hit("lookalike", m)
    print("2. /global, CFS and lookalike scan: %d run files, %d occurrences" % (len(files), len(bad)))
    for b in bad:
        gate(b)


def code_lines(t):
    """Shell lines with full-line comments dropped and quoted strings and trailing comments removed."""
    out = []
    for n, line in enumerate(t.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        u = re.sub(r"'[^']*'", "''", re.sub(r'"(?:[^"\\]|\\.)*"', '""', line))
        u = re.sub(r"(^|\s)#.*$", "", u)
        out.append((n, line, u))
    return out


# ====================================================================== RUN 2 (groups rpd, rb; modes submit2/fetch2)
RB_DIR_ = P + "/MINERvA-OmniFold/nd-unfolding/boot_nd_5d/"
RPD_DIR_ = P + "/fd-rpd-20261103/"
PLAYL = ["1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P"]
BUDGET = 2147483648
UNLOCK_BLK = 'if [ "$MODE" = unlock ]; then\n  EP=${3:-}\n  [[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M is not 40 hex"; exit 2; }\n  [[ $EP =~ ^[0-9]{9,11}$ ]] || { echo "STOP usage: <M> unlock <owner epoch>"; exit 2; }\n  echo "cleared:${cleared:- none}"\n  echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=unlock epoch=$EP"\n  lockparent\n  [ -d "$LOCK" ] && [ ! -L "$LOCK" ] || { echo "STOP no lock directory at $LOCK (nothing to remove), or it is a link"; exit 2; }\n  same() {   # the lock is still the one checked: its owner\'s ONE epoch line is EP, or it is ownerless and mtime EP\n    if ownerless; then\n      [ "$(date -u -r "$LOCK" +%s)" = "$EP" ]\n    else\n      [ -f "$LOCK/owner" ] && [ ! -L "$LOCK/owner" ] && [ "$(grep -c \'^epoch=\' "$LOCK/owner")" = 1 ] && grep -qx "epoch=$EP" "$LOCK/owner"\n    fi\n  }\n  if ownerless; then\n    echo "owner: none (absent or empty); lock mtime $(date -u -r "$LOCK" +%s)"; nj=0\n  else\n    [ -f "$LOCK/owner" ] && [ ! -L "$LOCK/owner" ] || { echo "STOP $LOCK/owner is not a regular file, or a link"; exit 2; }\n    echo "owner: [$(tr \'\\n\' \';\' < "$LOCK/owner")]"\n    nj=$(grep -c \'^jobid=\' "$LOCK/owner")\n  fi\n  same || { echo "STOP the owner\'s epoch (or, with no owner, the lock\'s mtime) is not $EP: the lock stays"; exit 2; }\n  sq=$(sqall) || { echo "STOP squeue failed: the lock stays"; exit 2; }\n  echo "squeue: [$(printf \'%s\' "$sq" | tr \'\\n\' \';\')]"\n  live=$(unended "$sq" -)\n  [ -z "$live" ] || { echo "STOP an enss0_* job is not ended: $live: the lock stays"; exit 2; }\n  if [ "$nj" != 0 ]; then                                               # (a)\n    jid=$(sed -n \'s/^jobid=//p\' "$LOCK/owner")\n    [ "$nj" = 1 ] && [[ $jid =~ ^[0-9]+$ ]] || { echo "STOP the owner\'s jobid line is not one job id: the lock stays"; exit 2; }\n    sa=$(sacct -X -n -P -j "$jid" -o State) || { echo "STOP sacct of job $jid failed: the lock stays"; exit 2; }\n    echo "sacct $jid: [$(printf \'%s\' "$sa" | tr \'\\n\' \';\')]"\n    [[ $sa =~ ^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)( by [0-9]+)?$ ]] \\\n      || { echo "STOP job $jid is not in one terminal state in sacct: the lock stays"; exit 2; }\n    printf \'%s\\n\' "$sq" | awk -v j="$jid" \'{sub(/^[ \\t]+/, "")} $1 == j {f = 1} END {exit !f}\' \\\n      && { echo "STOP squeue still shows job $jid: the lock stays"; exit 2; }\n  else                                                                  # (b)\n    now=$(date -u +%s)\n    [ $(( now - EP )) -gt "$AGE_MIN" ] || { echo "STOP no job is named and the epoch $EP is not more than $AGE_MIN s old (now $now): its submit may be live; the lock stays"; exit 2; }\n  fi\n  same || { echo "STOP the lock changed while it was checked: the lock stays"; exit 2; }\n  { [ -d "$LOCK" ] && [ ! -L "$LOCK" ] && [ ! -L "$LOCK/owner" ] && rm -f -- "$LOCK/owner" && rmdir -- "$LOCK"; } \\\n    || { echo "STOP could not remove $LOCK"; exit 2; }\n  echo "UNLOCKED $LOCK (epoch $EP)"; echo "end=$(date -u +%FT%TZ)"; exit 0\nfi\n'
OWNERLESS_BLK = 'ownerless() {   # read 6: no owner file, or an EMPTY regular one (a submit killed between its creation and its write)\n  { [ ! -e "$LOCK/owner" ] && [ ! -L "$LOCK/owner" ]; } || { [ -f "$LOCK/owner" ] && [ ! -L "$LOCK/owner" ] && [ ! -s "$LOCK/owner" ]; }\n}\n'
CLEAR_FN = 'clear_slurm_env() {   # read 6 (D01): the package\'s ONE clearing of the Slurm client environment, the same text in each script\n  cleared=\n  for v in $(compgen -e SBATCH_) $(compgen -e SLURM_) $(compgen -e SQUEUE_) $(compgen -e SACCT_) $(compgen -e SCANCEL_) $(compgen -e SCONTROL_); do\n    cleared="$cleared $v"; unset "$v"\n  done\n}\n'
PYCLEAR = 'def clear_slurm_env():\n    """Read 6 (D01): the scripts\' clear_slurm_env, in Python: no Slurm client variable reaches hsi or anything else."""\n    gone = sorted((k for k in os.environ if k.startswith(SLURM_ENV_PREFIXES)))\n    for k in gone:\n        del os.environ[k]\n    return gone'
LOGIN_TRAPS = ['[ "$c" = 0 ] || { trap - EXIT; echo "lock kept: scancel failed, the held job may remain"; }', 'trap droplock EXIT', 'trap \'stop "signal before the handoff"\' TERM HUP INT                  # a signal cancels the held job, then drops the lock', "trap 'SIG=1' TERM HUP INT                             # read 6: a signal while sbatch runs waits until its job is registered", 'trap \'stop "signal before the handoff"\' TERM HUP INT', "trap '' TERM HUP INT                                                   # the handoff: no signal runs any trap from here", 'trap - EXIT                                                            # and this login never removes the lock again']
GUARD_MUT = None   # plants only: a mutation of the guard COPY
AGE_MIN = 7200
LOCKPARENT_BLK = 'lockparent() {   # read 5 (iii): the directory the lock goes in, with every link resolved, is one of LOCK_PARENTS\n  local p; p=$(cd -P -- "${LOCK%/*}" 2>/dev/null && pwd -P && printf x) || { echo "STOP cannot resolve ${LOCK%/*}"; exit 2; }\n  p=${p%x}; [ "${p: -1}" = $\'\\n\' ] || { echo "STOP cannot resolve ${LOCK%/*}"; exit 2; }; p=${p%?}\n  case " $LOCK_PARENTS " in *" $p "*) ;; *) echo "STOP ${LOCK%/*} resolves to $p, not one of: $LOCK_PARENTS"; exit 2 ;; esac\n}\n'
DROP = '[ -d "$LOCK" ] && [ ! -L "$LOCK" ] && [ ! -L "$LOCK/owner" ] && rm -f -- "$LOCK/owner" && rmdir -- "$LOCK"'
TERMINAL = "COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE"


def run2_table(blob, login, prot_txt=None):
    """R2 + the table: stage2.json re-derived independently: exact names (NAMES re-written here, not imported), the
    pins against their records at C, NEED_KIB_SUBMIT2, the login's run-2 table spec and bound rows."""
    global T2M
    t = json.loads(blob[TAB2])
    top = {k: v for k, v in t.items() if k != "groups"}
    if top != {"dest_top": TOP2, "quota_factor": 1.5, "schema": "stage0fetch-run2/1", "unpinned_budget": BUDGET} \
            or sorted(t.get("groups", {})) != ["rb", "rpd"]:
        gate("RUN2 table: top-level %r / groups %r are not TOP2, 1.5, stage0fetch-run2/1, 2 GiB / rb,rpd" % (top, sorted(t.get("groups", {}))))
        return t
    rb, rpd = t["groups"]["rb"], t["groups"]["rpd"]
    rpdrec = [PKG.rsplit("/", 1)[0] + "/setA-completeness-20261212/rebuild/fetch-group-c-rpd.tsv",
              B + "/fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.rpd_dumps",
              B + "/fd/retention-20261110/hpss-20261111/cluster/logs/htar-rpd_dumps.log.txt"]
    rbrec = ["docs/orchestration/state/oi160-reproduction-20261029/stored.sha256", "docs/orchestration/state/oi160-reproduction-20261029/DECLARATION.md"]
    if rb["source"] != {"kind": "pscratch-files", "records": rbrec} or rpd["source"] != {"kind": "pscratch-files", "records": rpdrec}:
        gate("RUN2 table: a source is not pscratch-files with its reviewed records")
    want_rb = [RB_DIR_ + "res_boot_%d.npz" % i for i in range(1, 101)]
    if [m["member"] for m in rb["members"]] != want_rb or [m["dest"] for m in rb["members"]] != ["rb/res_boot_%d.npz" % i for i in range(1, 101)]:
        gate("RUN2 rb: the members are not exactly res_boot_1..100.npz under boot_nd_5d/, dest rb/<name>")
    namere = re.compile(re.escape(RPD_DIR_) + r"(dumps/lat_(%s)\.npz|truth/truth_(%s)\.npz|unf/(%s)/rpd_(\S+)_b(-|[0-9]{4})_j-\.npz)"
                        % (("|".join(PLAYL),) * 3))
    kinds = {"dumps": 0, "truth": 0, "unf": 0}
    for m in rpd["members"]:
        mm = namere.fullmatch(m["member"])
        if not mm or (mm.group(4) and mm.group(5) != mm.group(4)) or m["dest"] != "rpd/" + m["member"][len(RPD_DIR_):]:
            gate("RUN2 rpd: %s is not an exact rpd name (or its dest is not rpd/<rel>)" % m["member"])
            continue
        kinds[m["member"][len(RPD_DIR_):].split("/")[0]] += 1
    if kinds != {"dumps": 12, "truth": 12, "unf": 372} or len(rpd["members"]) != 396 \
            or len({m["member"] for m in rpd["members"]}) != 396:
        gate("RUN2 rpd: %r members, not 12 lat + 12 truth + 372 unf, distinct" % kinds)
    # pins: rb res_boot_1 and the 12 lat only; every other member unpinned (sha256 and bytes null)
    pinned = [m for m in rb["members"] + rpd["members"] if m["sha256"] is not None]
    unp = [m for m in rb["members"] + rpd["members"] if m["sha256"] is None]
    if sorted(m["member"] for m in pinned) != sorted([want_rb[0]] + [RPD_DIR_ + "dumps/lat_%s.npz" % x for x in PLAYL]) \
            or any(m["bytes"] is not None for m in unp) or any(not (isinstance(m["bytes"], int) and m["bytes"] > 0) for m in pinned) \
            or any(set(m) != {"bytes", "dest", "member", "pin", "sha256"} for m in rb["members"] + rpd["members"]):
        gate("RUN2: the pinned set is not res_boot_1 + the 12 lat files, or an unpinned row carries bytes, or a row has other keys")
    st = text(rbrec[0]).splitlines()
    dl = text(rbrec[1]).splitlines()
    rb1 = rb["members"][0]
    if not st or st[0] != "%s  boot_nd_5d/res_boot_1.npz" % rb1["sha256"] or len(dl) < 62 \
            or not re.search(r"`boot_nd_5d/res_boot_1\.npz` \| 92,051 \| .*`%s…`" % rb1["sha256"][:16], dl[61]) or rb1["bytes"] != 92051:
        gate("RUN2 rb: res_boot_1's pin is not stored.sha256:1 / DECLARATION.md:62 (92,051 B)")
    tsv = show(rpdrec[0])
    sums = text(rpdrec[1])
    hl = text(rpdrec[2])
    if sha(tsv) != "bec325c8b088f66e992dede2d2e14803824223f0681b84d34da7e0a8c5a35d53":
        gate("RUN2 rpd: the rows TSV is not bec325c8")
    tsvrows = {l.split("\t")[2]: l.split("\t")[1] for l in tsv.decode().splitlines()[1:] if l.count("\t") == 2}
    for m in rpd["members"]:
        if m["member"] not in tsvrows:
            gate("RUN2 rpd: %s is not a row of the TSV" % m["member"])
        if m["sha256"] is not None:
            vb = re.findall(r"^HTAR: v %s, (\d+) bytes," % re.escape(m["member"][1:]), hl, re.M)
            if tsvrows.get(m["member"]) != m["sha256"] or sums.count("%s  %s\n" % (m["sha256"], m["member"])) != 1 or vb != [str(m["bytes"])]:
                gate("RUN2 rpd: lat pin %s is not its TSV row, its SHA256SUMS.rpd_dumps row and its htar verify bytes" % m["member"])
    if len(tsvrows) != 396:
        gate("RUN2 rpd: the TSV has %d rows, not 396" % len(tsvrows))
    need2 = math.ceil(1.5 * (sum(m["bytes"] for m in pinned) + BUDGET) / 1024)
    got2 = re.findall(r"^NEED_KIB_SUBMIT2=(\d+)$", login, re.M)
    print("1. RUN2: rb %d, rpd %d (%r), pinned %d (%d B), NEED_KIB_SUBMIT2 computed %d, login %s"
          % (len(rb["members"]), len(rpd["members"]), kinds, len(pinned), sum(m["bytes"] for m in pinned), need2, got2))
    if got2 != [str(need2)]:
        gate("RUN2: login NEED_KIB_SUBMIT2 is not ceil(1.5 x (pinned + 2 GiB) / 1024) = %d" % need2)
    if re.findall(r'^TABLE2="([^"]*)"$', login, re.M) != ["%s:%s" % (TAB2, sha(blob[TAB2]))]:
        gate("RUN2: login TABLE2 is not stage2.json at its blob")
    # #2139: ONE bound block for both runs (write_bound, 4 rows); write_bound2 must be gone, exactly one SUMS heredoc
    if "write_bound2" in login or login.count("<<'SUMS'") != 1 or login.count("write_bound() {\ncat > \"$1\" <<'SUMS'\n") != 1:
        gate("RUN2: the login does not hold exactly ONE bound block write_bound (write_bound2 x%d, SUMS heredocs x%d)"
             % (login.count("write_bound2"), login.count("<<'SUMS'")))
    narrow_check(login, blob)
    T2M = rb["members"] + rpd["members"]
    return t


def narrow_check(login, blob):
    """#2139: the login checks ALL 4 rows of the ONE bound block (sha256sum -c), then narrows the job's bound.sha256 to
    this run's 3 rows (the stager, the job script, this run's table) and refuses unless exactly 3 remain. Text: the five
    reviewed lines, once each, contiguous, after the wrapper check and before the table check and private(). Behaviour:
    the login's own write_bound + narrowing lines run in bash for TABLE and TABLE2 (want exactly that run's 3 rows at
    their blobs) and for a table path not in the block (want the 3-row stop)."""
    nl = ('write_bound "$WK/bound.sha256" || stop "bound.sha256"\n'
          '(cd "$W" && sha256sum -c "$WK/bound.sha256") || stop "bound blobs differ"          # all 4 rows: both runs\' tables\n'
          '# the job\'s bound.sha256 is exactly this run\'s rows (the stager, the job script, this run\'s table): drop the other table\n')
    nar = ('awk -v t="${TBL%:*}" \'index($2, "/tables/") == 0 || $2 == t\' "$WK/bound.sha256" > "$WK/bound.run" \\\n'
           '  && mv -f -- "$WK/bound.run" "$WK/bound.sha256" || stop "bound.sha256 (this run\'s rows)"\n'
           '[ "$(wc -l < "$WK/bound.sha256")" -eq 3 ] || stop "bound.sha256 does not hold exactly this run\'s 3 rows"\n')
    i, j = login.find(nl + nar), login.find('[ "$(cd "$W" && sha256sum "${TBL%:*}" | cut -d\' \' -f1)" = "${TBL##*:}" ]')
    k, w = login.find("\nprivate() {"), login.find('[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"')
    ok_text = login.count(nl + nar) == 1 and login.count("awk -v t=") == 1 and login.count('"$WK/bound.run"') == 2 \
        and 0 < w < i < j < k and login.count("sha256sum -c") == 1
    print("2. NARROW (text): ONE block checked whole, then narrowed to 3 rows, before the table check and private(): %s" % ok_text)
    if not ok_text:
        gate("NARROW: the login's all-4 check + narrowing to this run's 3 rows is not the reviewed five lines, once, in place")
    a0 = login.find("\nawk -v t=")
    a1 = login.find("\n", login.find('[ "$(wc -l < "$WK/bound.sha256")"', a0 + 1) + 1) if a0 >= 0 else -1
    if a0 < 0 or a1 <= a0 or "write_bound() {\n" not in login:
        gate("NARROW: the login's narrowing lines (awk -v t= ... wc -l) / write_bound cannot be found for the probe")
        return
    nar = login[a0 + 1:a1 + 1]          # the package's own lines, not this fence's copy
    wb = login.split("write_bound() {\n", 1)[1].split("\n}\n", 1)[0]
    tabs = {"TABLE": re.findall(r'^TABLE="([^"]*)"$', login, re.M), "TABLE2": re.findall(r'^TABLE2="([^"]*)"$', login, re.M)}
    if [len(v) for v in tabs.values()] != [1, 1]:
        gate("NARROW: the login does not set TABLE and TABLE2 once each")
        return
    want = {"TABLE": [(sha(blob[STG]), STG), (sha(blob[SBA]), SBA), (sha(blob[TAB]), TAB)],
            "TABLE2": [(sha(blob[STG]), STG), (sha(blob[SBA]), SBA), (sha(blob[TAB2]), TAB2)]}
    cases = [(k_, tabs[k_][0], 0, want[k_]) for k_ in ("TABLE", "TABLE2")] \
        + [("a table not in the block", PKG + "/tables/stage3.json:" + "0" * 64, 3, None),
           ("the other run's table name spelled with a prefix", "x" + TAB2 + ":" + "0" * 64, 3, None)]
    res = []
    for what, tbl, rc_want, rows_want in cases:
        with tempfile.TemporaryDirectory() as d:
            scr = ('stop() { echo "STOP $*"; exit 3; }\nwrite_bound() {\n' + wb + '\n}\nWK=' + shlex.quote(d) + '\nTBL='
                   + shlex.quote(tbl) + '\nwrite_bound "$WK/bound.sha256" || stop "bound.sha256"\n' + nar + 'echo NARROWED\n')
            r = subprocess.run(["/bin/bash", "--noprofile", "--norc", "-c", scr], capture_output=True, text=True,
                               env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
            got = re.findall(r"^([0-9a-f]{64})  (\S+)$", open(os.path.join(d, "bound.sha256")).read(), re.M) \
                if os.path.exists(os.path.join(d, "bound.sha256")) else None
        good = r.returncode == rc_want and (rows_want is None or got == rows_want) and ((rc_want == 0) == ("NARROWED" in r.stdout))
        res.append(good)
        print("2. NARROW probe %-48s rc=%d rows=%s %s" % (what, r.returncode, [os.path.basename(x[1]) for x in got or []],
                                                          "ok" if good else "WRONG"))
        if not good:
            gate("NARROW probe (%s): rc %d (want %d), rows %r" % (what, r.returncode, rc_want, got))


def connect_blind_check(con, login, blob):
    """#2139: the connect reads ONE block (BLOCK=write_bound) for both runs: its blinding scan must hash + .tape-scan BOTH
    tables and its pins check must cover all 4 rows. Text: the bound_rows awk and the tables/ row filter, once each.
    Behaviour: the connect's own bound_rows + filter run in bash on the login at C: all = the 4 rows, rows = the 2 tables."""
    br = re.findall(r"^bound_rows\(\) \{ .*\n.*; \}$", con, re.M)
    fl = ("  rows=$(printf '%s\\n' \"$all\" | /usr/bin/awk 'index($2, \"/stage0fetch-20261212/tables/\")') || "
          "{ echo \"REFUSED: blinding: awk failed\"; exit 6; }\n")
    ok_t = len(br) == 1 and con.count(fl) == 1 and con.count("bound_rows)") == 2 and con.count("$(bound_rows)") == 2
    print("2. BLIND (text): connect bound_rows + the tables/ filter once each: %s" % ok_t)
    if not ok_t:
        gate("BLIND: the connect's bound_rows / blinding table filter is not the reviewed text, once")
    fls = [l for l in con.splitlines() if l.startswith("  rows=$(printf ")]
    if len(br) != 1 or len(fls) != 1:
        gate("BLIND: the connect's bound_rows / rows= line cannot be found once for the probe")
        return
    fl = fls[0] + "\n"                 # the package's own line, not this fence's copy
    with tempfile.TemporaryDirectory() as d:
        snap = os.path.join(d, "login.sh")
        open(snap, "wb").write(login.encode())
        scr = ("SNAP=" + shlex.quote(snap) + "\nBLOCK=write_bound\n" + br[0] + "\n"
               "all=$(bound_rows) || exit 9\n" + fl.strip() + "\n"
               "printf '%s\\n' \"$all\" > " + shlex.quote(d + "/all") + "\nprintf '%s\\n' \"$rows\" > " + shlex.quote(d + "/rows") + "\n")
        r = subprocess.run(["/bin/bash", "--noprofile", "--norc", "-c", scr], capture_output=True, text=True,
                           env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        rd_ = lambda n: re.findall(r"^([0-9a-f]{64})  (\S+)$", open(os.path.join(d, n)).read(), re.M) if os.path.exists(os.path.join(d, n)) else None
        a_, t_ = rd_("all"), rd_("rows")
    want_a = [(sha(blob[x]), x) for x in (STG, SBA, TAB, TAB2)]
    good = r.returncode == 0 and a_ == want_a and t_ == want_a[2:]
    print("2. BLIND probe: rc=%d pins rows %d, blinded tables %s %s" % (r.returncode, len(a_ or []),
          [os.path.basename(x[1]) for x in t_ or []], "ok" if good else "WRONG"))
    if not good:
        gate("BLIND probe: the connect's bound rows %r / blinded tables %r are not the 4 rows / both tables" % (a_, t_))


def shblank(t):
    """The whole shell text with quoted content (across lines) replaced by x and comments by spaces, same length."""
    o, i, st, n = [], 0, None, len(t)
    while i < n:
        c = t[i]
        if st is None:
            if c == "\\" and i + 1 < n:
                o.append(c + t[i + 1]); i += 2; continue
            if c == "#" and (i == 0 or t[i - 1] in " \t\n;|&("):
                j = t.find("\n", i)
                j = n if j < 0 else j
                o.append(" " * (j - i)); i = j; continue
            if c in "'\"":
                st = c
            o.append(c)
        elif st == "'":
            if c == "'":
                st = None; o.append(c)
            else:
                o.append(c if c == "\n" else "x")
        else:
            if c == "\\" and i + 1 < n:
                o.append("xx" if t[i + 1] != "\n" else "x\n"); i += 2; continue
            if c == '"':
                st = None; o.append(c)
            else:
                o.append(c if c == "\n" else "x")
        i += 1
    return "".join(o)


def shcode(t):
    """(line no, raw line, code with quoted text blanked (multi-line quotes too) and comments cut)."""
    bl = shblank(t).split("\n")
    out = []
    for n, line in enumerate(t.split("\n"), 1):
        b = bl[n - 1]
        if not b.strip():
            continue
        out.append((n, line, b))
    return out


def run2_static(blob, prot):
    login, sba, fet, snd, stg, con = (blob[x].decode() for x in (LOG, SBA, FET, SND, STG, CON))
    nersc = ((LOG, login), (SBA, sba), (FET, fet), (SND, snd))
    # ---- R1: no directory enumeration in the stager or the sender (and none outside TOP anywhere at NERSC)
    st = ast.parse(stg)
    enum = sorted("%d: %s" % (nd.lineno, ast.unparse(nd)[:60]) for nd in ast.walk(st)
                  if isinstance(nd, (ast.Attribute, ast.Name)) and re.fullmatch(r"listdir|scandir|walk|fwalk|glob|iglob|rglob|iterdir|fdopendir|getdents|getdents64|opendir|readdir",
                                                                   nd.attr if isinstance(nd, ast.Attribute) else nd.id))
    imps = sorted("%d: %s" % (nd.lineno, ast.unparse(nd)) for nd in ast.walk(st) if isinstance(nd, (ast.Import, ast.ImportFrom))
                  and any(a.name.split(".")[0] in ("glob", "fnmatch", "pathlib", "shutil", "ctypes") for a in nd.names)
                  or isinstance(nd, ast.ImportFrom) and (nd.module or "").split(".")[0] in ("glob", "fnmatch", "pathlib", "shutil", "ctypes"))
    pl = [nd for nd in st.body if isinstance(nd, ast.Assign) and [ast.unparse(x) for x in nd.targets] == ["PLAYLISTS"]]
    pl_ok = len(pl) == 1 and isinstance(pl[0].value, ast.Constant) and pl[0].value.value == "(%s)" % "|".join(PLAYL) \
        and sum(isinstance(nd, ast.Name) and nd.id == "PLAYLISTS" and isinstance(nd.ctx, ast.Store) for nd in ast.walk(st)) == 1
    nm = [nd for nd in st.body if isinstance(nd, ast.Assign) and [ast.unparse(x) for x in nd.targets] == ["NAMES"]]
    nm_ok = len(nm) == 1 and sum(isinstance(nd, ast.Name) and nd.id == "NAMES" and isinstance(nd.ctx, ast.Store) for nd in ast.walk(st)) == 1 \
        and not [x for x in ast.walk(nm[0].value) if isinstance(x, ast.Call)] \
        and {ast.unparse(x) for x in ast.walk(nm[0].value) if isinstance(x, ast.Name)} <= {"PLAYLISTS"}
    dyn = sorted("%d: %s" % (nd.lineno, ast.unparse(nd)[:60]) for nd in ast.walk(st) if isinstance(nd, ast.Call)
                 and ast.unparse(nd.func) in ("getattr", "__import__", "importlib.import_module", "eval", "exec", "compile", "vars", "globals"))
    enum += ["dynamic " + x for x in dyn]
    print("2. R1: stager enumeration names %s; imports %s; PLAYLISTS a constant %s; NAMES from constants %s" % (enum, imps, pl_ok, nm_ok))
    if enum or imps:
        gate("R1: the stager names a directory-enumeration call or module: %r %r" % (enum, imps))
    if not (pl_ok and nm_ok):
        gate("R1: the playlist list / NAMES is not fixed in code (a constant, assigned once, no call)")
    for p_, t_ in nersc:
        for n, line, b in shcode(t_):
            bb = re.sub(r"\$\{[^}]*\}|\$[?#*@$!0-9-]", "", b)
            bb = re.sub(r"^\s*\*\)", "", bb)                       # a case's default arm
            words = re.search(r"(^|[\s;|&(`])(ls|find|compgen\s+-[fdG]|du|tree|stat\s+-f\s+--format)(\s|$)", bb)
            glob_ = re.search(r"[*?]|\[[^\] ]+\]", re.sub(r"\[\[? .*? \]\]?", "", bb))
            if not (words or glob_):
                continue
            ok_ = p_ == FET and line.strip() in (
                'for f in "$WK"/logs/*.out "$WK"/logs/*.err "$WK"/logs/*.log "$TOP"/RECEIPT.json "$TOP"/SHA256SUMS "$TOP"/logs-stage/*.err; do',
                "list=$(find \"$TOP\" -path \"$WK/deploy\" -prune -o ! -type d -printf '%M\\t%s\\t%P\\n') || fail \"find rc $?\"",
                "find \"$TOP\" -path \"$WK/deploy\" -prune -o -type d -printf '%M\\t%P\\n' | sort -t$'\\t' -k2 || fail \"find dirs\"")
            ok_ = ok_ or (p_ in (LOG, SBA) and re.search(r"=~|grep|awk|sed|case|\[\[", line) and not words)
            if not ok_:
                gate("R1: %s:%d enumerates a directory (ls/find/glob) outside the fetch's TOP listing: %s" % (os.path.basename(p_), n, line.strip()[:100]))
    # ---- R3: the deploy clone
    lc = ctext(login)
    if re.findall(r"^URL=(\S+)$", login, re.M) != ["https://github.com/josephbaileyy/MINERvA-OmniFold"] or lc.count("$URL") != 1:
        gate("R3: login URL is not exactly https://github.com/josephbaileyy/MINERvA-OmniFold, used once")
    gits = []
    for p_, t_ in ((LOG, login), (SBA, sba), (FET, fet), (SND, snd)):
        for n, line, b in shcode(t_):
            for m_ in re.finditer(r"(?<![A-Za-z0-9_-])(b?git)\b", b):
                gits.append((os.path.basename(p_), n, m_.group(1), line[m_.start():].strip()[:60]))
    bad_g = []
    for f_, n, w, rest in gits:
        if w == "bgit" and (rest.startswith("bgit() {") or rest.startswith('bgit -C "$W" ')):
            continue
        if w == "git" and rest.startswith('git "$@" ); }'):
            continue
        if w == "git" and f_ == "login_tapestage.sh" and rest.startswith('git clone --quiet --template= "$URL" "$W" )'):
            continue
        bad_g.append("%s:%d %s" % (f_, n, rest))
    nclone = sum(1 for f_, n, w, rest in gits if rest.startswith("git clone"))
    print("2. R3: git/bgit uses %d; outside bgit -C \"$W\" / the one clone: %r" % (len(gits), bad_g))
    if bad_g or nclone != 1:
        gate("R3: a git call is not bgit -C \"$W\" (or the one clone of $URL into $W): %r" % bad_g)
    for p_, t_, want in ((LOG, login, ["WK=$TOP/work; DD=$WK/deploy; W=$DD/wrapper"]), (SBA, sba, ["WK=$TOP/work; W=$WK/deploy/wrapper"])):
        if [l.strip() for l in t_.splitlines() if re.match(r"\s*(WK|W|DD)=", l)] != want or len(re.findall(r"(^|[\s;])(W|WK|DD)=", ctext(t_))) != len(want[0].split(";")):
            gate("R3: %s sets W/WK/DD other than %r" % (os.path.basename(p_), want))
    if login.count('  submit2) NEED_KIB=$NEED_KIB_SUBMIT2; TOP=$TOP2; TBL=$TABLE2; TN=stage2 ;;\n') != 1 \
            or login.count('  submit) NEED_KIB=$NEED_KIB_SUBMIT; TBL=$TABLE; TN=stage ;;\n') != 1 or "WB=" in login \
            or re.findall(r"^TOP2=(\S+)$", login, re.M) != [TOP2] or len(re.findall(r"\bTOP=", lc)) != 2:
        gate("R3: login's TOP2 / submit2 branch is not exactly TOP=$TOP2 with TOP2 %s" % TOP2)
    mk = [l.strip() for n, l, b in shcode(login) if re.search(r"(^|[\s;&|(])mkdir\b", b)]
    if mk != ['if ! mkdir -m 0700 "$LOCK" 2>/dev/null; then', 'mkdir -m 0700 "$TOP" || stop "could not create $TOP (exists?)"',
              'mkdir "$WK" "$WK/logs" "$DD" || stop "mkdir under $WK"'] or any(re.search(r"mkdir\s[^|;&]*-p", b) for _, _, b in shcode(sba) + shcode(fet) + shcode(snd)):
        gate("R3/R4: the login's mkdirs are not exactly the lock, TOP (exclusive, 0700) and WK/logs/DD: %r" % mk)
    if not (0 < lc.find('mkdir -m 0700 "$TOP" ||') < lc.find("git clone --quiet --template=")):
        gate("R3: TOP is not created (exclusively) before the clone")
    # ---- R4: the package submit lock (the director's SIMPLIFY ruling, d977a69f): the login alone, two removal sites
    if [l.split("#")[0].strip() for l in login.splitlines() if re.match(r"\s*LOCK=", l)] != ["LOCK=" + SLOCK] \
            or len(re.findall(r"(^|[\s;])LOCK=", lc)) != 1:
        gate("R4: login's LOCK is not exactly %s, set once" % SLOCK)
    sbl = [(n, l.strip()) for n, l, b in shcode(sba) + shcode(fet) + shcode(snd) if re.search(r"LOCK|submit\.lock", b) or "submit.lock" in l]
    print("2. R4: the job script / fetch / sender name the lock in code: %r" % sbl)
    if sbl or "submit.lock" in stg or re.search(r"\bLOCK\b", pycode(stg)):
        gate("R4 (4b): a NERSC file other than the login names the lock in code (the job must not touch it): %r" % sbl)
    if lc.count('if ! mkdir -m 0700 "$LOCK" 2>/dev/null; then\n') != 1:
        gate("R4 (4a): the lock is not made by one exact-name mkdir -m 0700")
    own = "( set -C; printf 'host=%s\\npid=%s\\nepoch=%s\\nmode=%s\\nM=%s\\n' \"$(hostname)\" \"$$\" \"$(date -u +%s)\" \"$MODE\" \"$M\" > \"$LOCK/owner\" ) \\\n"
    app = "{ [ -f \"$LOCK/owner\" ] && [ ! -L \"$LOCK/owner\" ] && printf 'jobid=%s\\n' \"$id\" >> \"$LOCK/owner\"; } \\\n"
    allc = "".join(ctext(t_) for _, t_ in nersc)
    w1 = len(re.findall(r'(?<![>&])>\s*"\$LOCK/owner"', allc))
    w2 = len(re.findall(r'>>\s*"\$LOCK/owner"', allc))
    if lc.count(own) != 1 or lc.count(app) != 1 or w1 != 1 or w2 != 1:
        gate("R4 (4a): the owner is not written once with set -C and one '>', and appended once ('>>') only after [ ! -L owner ] (> %d, >> %d)" % (w1, w2))
    # (4a) the handoff, by code position: trap '' TERM HUP INT, trap - EXIT, the jobid append, the release
    hp = [(lambda m_: m_.start() if m_ else -1)(re.search(x, lc, re.M)) for x in (r"^trap droplock EXIT(\s+#.*)?$", re.escape(own), re.escape("sq=$(sqall) || stop"),
          r"^trap '' TERM HUP INT(\s+#.*)?$", r"^trap - EXIT(\s+#.*)?$", re.escape(app), re.escape('scontrol release "$id"'))]
    traps = [l.strip() for n, l, b in shcode(login) if re.search(r"(^|[\s;&|(])trap\b", b)]
    print("2. R4 (4a): handoff positions %r; trap lines %r" % (hp, traps))
    if not (0 <= hp[0] < hp[1] < hp[2] < hp[3] < hp[4] < hp[5] < hp[6]) \
            or traps != LOGIN_TRAPS:
        gate("R4 (4a): the handoff is not: trap droplock EXIT, the owner, squeue ... trap '' TERM HUP INT, trap - EXIT, the jobid append, the release (in code order), "
             "with no other trap")
    dp = [(lambda m_: m_.start() if m_ else -1)(re.search(x, lc, re.M)) for x in (r"^SIG=$", r"^trap 'SIG=1' TERM HUP INT(\s+#.*)?$", r"^id=\$\(sbatch ",
          re.escape('[[ $id =~ ^[0-9]+$ ]] && JOBS+=("$id")'), r"^trap 'stop \"signal before the handoff\"' TERM HUP INT$",
          re.escape('[ -z "$SIG" ] || stop "signal while sbatch ran"'), r"^printf '%s\\n' \"\$id\" > \"\$WK/job.jobid\"")]
    stopf = re.search(r"^stop\(\) \{.*?^\}$", lc, re.M | re.S)
    print("2. R4 (4a): sbatch deferral positions %r" % dp)
    if not (0 <= dp[0] < dp[1] < dp[2] < dp[3] < dp[4] < dp[5] < dp[6]) or lc.count("SIG=1") != 1 \
            or not stopf or '    [ "$c" = 0 ] || { trap - EXIT; echo "lock kept: scancel failed, the held job may remain"; }' not in stopf.group(0) \
            or 'scancel "${JOBS[@]}"; local c=$?' not in stopf.group(0):
        gate("R4 (4a): a signal during sbatch is not deferred until the job is recorded (SIG=, trap SIG=1, sbatch, JOBS+=, the stop trap, the SIG check), "
             "or stop() does not keep the lock when scancel fails")
    after = lc[lc.find('scontrol release "$id"'):] if 'scontrol release "$id"' in lc else lc
    if re.search(r"\b(droplock|rm|rmdir|unlink|trap)\b", re.sub(r"'[^']*'|\"[^\"]*\"", "", after)) or lc.count("droplock") != 2:
        gate("R4 (4a): something after the release can remove the lock (droplock / rm / rmdir / trap), or droplock is named other than at its def and its EXIT trap")
    rms = []
    for p_, t_ in nersc:
        for n, line, b in shcode(t_):
            if re.search(r"(^|[\s;&|(])(rm|rmdir|unlink)\b", b):
                rms.append((os.path.basename(p_), n, line.strip()))
    drops = [(f_, l_) for f_, n, l_ in rms if DROP in l_]
    print("2. R4 (4b): rm/rmdir code lines at NERSC %d: %r" % (len(rms), [(f_, n) for f_, n, _ in rms]))
    if len(rms) != 2 or len(drops) != 2 or {f_ for f_, _ in drops} != {"login_tapestage.sh"} \
            or lc.count("droplock() { %s; }\n" % DROP) != 1 or lc.count(UNLOCK_BLK) != 1 \
            or UNLOCK_BLK.count("  { %s; } \\\n    || { echo \"STOP could not remove $LOCK\"; exit 2; }" % DROP) != 1:
        gate("R4 (4b): the lock's removal sites are not exactly two (the login's droplock and the unlock), each the exact guarded form: %r" % rms)
    if re.search(r"\brm\s+-[A-Za-z]*[rR]|\brm\s+--recursive|\$LOCK\"?/?\*|\$\{LOCK\}", allc) \
            or set(re.findall(r"\$LOCK/[A-Za-z0-9_.*-]*", allc)) - {"$LOCK/owner"}:
        gate("R4 (4b): a recursive rm, a glob, or a path under LOCK other than LOCK/owner")
    # (4d) the unlock mode: the reviewed block, verbatim, and its properties named
    ub = UNLOCK_BLK
    need4d = ['echo "cleared:${cleared:- none}"',
              'sq=$(sqall) || { echo "STOP squeue failed: the lock stays"; exit 2; }',
              'live=$(unended "$sq" -)', '[ -z "$live" ] || { echo "STOP an enss0_* job is not ended: $live: the lock stays"; exit 2; }',
              '[ "$nj" = 1 ] && [[ $jid =~ ^[0-9]+$ ]] ||',
              'sa=$(sacct -X -n -P -j "$jid" -o State) || { echo "STOP sacct of job $jid failed: the lock stays"; exit 2; }',
              "[[ $sa =~ ^(%s)( by [0-9]+)?$ ]] \\" % TERMINAL,
              """printf '%s\\n' "$sq" | awk -v j="$jid" '{sub(/^[ \\t]+/, "")} $1 == j {f = 1} END {exit !f}' \\""",
              '&& { echo "STOP squeue still shows job $jid: the lock stays"; exit 2; }',
              '[ $(( now - EP )) -gt "$AGE_MIN" ] || {',
              """[ -f "$LOCK/owner" ] && [ ! -L "$LOCK/owner" ] && [ "$(grep -c '^epoch=' "$LOCK/owner")" = 1 ] && grep -qx "epoch=$EP" "$LOCK/owner\"""",
              '[ "$(date -u -r "$LOCK" +%s)" = "$EP" ]',
              'same || { echo "STOP the lock changed while it was checked: the lock stays"; exit 2; }']
    miss4d = [x for x in need4d if ub.count(x) != 1]
    pos = [ub.find(x) for x in ('echo "cleared:', "\n  same || {", "sq=$(sqall)", "sacct -X", 'now=$(date -u +%s)', "same || { echo \"STOP the lock changed", "rm -f --")]
    reads = sorted(set(re.findall(r'"\$LOCK[^"]*"', ub)))
    paths = sorted(set(re.findall(r"(?<![\w$}/.])/[A-Za-z][\w./-]*", shblank(ub))))
    print("2. R4 (4d): unlock reads %r; other path literals in its code %r; order %r" % (reads, paths, pos))
    if miss4d or lc.count(UNLOCK_BLK) != 1 or not all(0 <= x for x in pos) or pos != sorted(pos) or ub.count("same ||") != 2 \
            or reads != ['"$LOCK"', '"$LOCK/owner"'] or paths or re.findall(r"^AGE_MIN=(\S+)", login, re.M) != [str(AGE_MIN)] \
            or lc.count(OWNERLESS_BLK) != 1 or lc.find(OWNERLESS_BLK) > lc.find(UNLOCK_BLK) or ub.count("if ownerless; then") != 2 \
            or len(re.findall(r"(^|[\s;])AGE_MIN=", lc)) != 1:
        gate("R4 (4d): the unlock mode is not the reviewed block (SQUEUE_/SACCT_ unset, the epoch, squeue --all, (a) one sacct-terminal "
             "job absent from squeue, (b) > AGE_MIN=7200 s old (ownerless = no owner or an EMPTY one), the re-read before the rm; reads only LOCK and LOCK/owner): %r" % miss4d)
    if 'unended() {' not in lc or "$1 != me && index(n, \"enss0_\") == 1 && s !~ /^(%s)$/'" % TERMINAL not in login:
        gate("R4/R5: unended() is not the reviewed enss0_* / non-terminal filter")
    if lc.count(LOCKPARENT_BLK) != 1:
        gate("R4: lockparent is not the reviewed resolved-parent check")
    lockv = sorted({re.sub(r"\s+#.*$", "", l).strip()[len("LOCK="):] for _, t_ in ((LOG, login), (SBA, sba)) for l in t_.splitlines()
                    if re.match(r"\s*LOCK=", l)})
    hits = [(lv, q) for lv in lockv for q in prot if under(q, lv) or under(lv, q)]
    print("2. R4 (4e): the lock(s) %r vs the 36: %d overlaps" % (lockv, len(hits)))
    if hits or not lockv:
        gate("R4 (4e): the lock is in, under or over a protected path: %r" % hits)
    # ---- R5: every squeue carries --all
    sq = [(os.path.basename(p_), n, line.strip()) for p_, t_ in ((LOG, login), (SBA, sba), (FET, fet), (SND, snd), (CON, con))
          for n, line, b in shcode(t_) if re.search(r"(?<![A-Za-z0-9_-])squeue\b", b)]
    sqpy = [nd.lineno for nd in ast.walk(st) if isinstance(nd, ast.Constant) and isinstance(nd.value, str) and "squeue" in nd.value]
    print("2. R5: squeue calls %r; in the stager %r" % (sq, sqpy))
    if [x for x in sq if "--all" not in x[2].split()] or len(sq) != 1 or sq[0][2] != "sqall() { squeue --all --me -h -t all -o '%i %T %j'; }   # --all: hidden partitions too (read 4); the name last" \
            or sqpy or lc.count("$(sqall)") != 3:
        gate("R5: a squeue call lacks --all, or squeue is called other than through the one sqall (3 reads): %r" % sq)


SLURM_VERB = re.compile(r"(^|[\s;&|(`])(squeue|sacct|sbatch|scontrol|scancel|srun|salloc|sinfo|sstat|sprio|sshare|sacctmgr|strigger)\b")
SLURM_PFX = ["SBATCH_", "SLURM_", "SQUEUE_", "SACCT_", "SCANCEL_", "SCONTROL_"]


def slurm_clear_check(blob):
    """Read 6 (cov2d D01): every NERSC script clears the Slurm client environment (all 6 prefixes) with the ONE reviewed
    clear_slurm_env, called once at top level BEFORE its first Slurm verb (code position, quotes and comments blanked);
    none re-exports a prefixed variable; the stager does the same in Python as main's first statement."""
    for p_ in (LOG, SBA, FET, SND):
        t_ = blob[p_].decode()
        f_ = os.path.basename(p_)
        bl = shblank(t_)
        fn = re.search(r"^clear_slurm_env\(\) \{.*?^\}\n", t_, re.M | re.S)
        pfx = re.findall(r"\$\(compgen -e ([A-Z]+_)\)", fn.group(0)) if fn else []
        calls = [m_.start() for m_ in re.finditer(r"^clear_slurm_env$", bl, re.M)]
        uses = len(re.findall(r"\bclear_slurm_env\b", bl))
        verbs = [m_ for m_ in SLURM_VERB.finditer(bl) if not (fn and fn.start() <= m_.start() < fn.end())]
        first = verbs[0].start() if verbs else None
        reexp = [l.strip() for n, l, b in shcode(t_) if re.search(r"(^|[\s;&|(])(export\s+|declare\s+-x\s+|readonly\s+)?(SBATCH|SLURM|SQUEUE|SACCT|SCANCEL|SCONTROL)_[A-Za-z0-9_]*=", b)
                 or re.search(r"\bexport\s+(SBATCH|SLURM|SQUEUE|SACCT|SCANCEL|SCONTROL)_", b)]
        print("2. SLURM-ENV %s: fn reviewed %s, prefixes %s, call at %s, first Slurm verb at %s (%s), re-exports %s"
              % (f_, bool(fn) and t_.count(CLEAR_FN) == 1, pfx, calls, first, verbs[0].group(2) if verbs else "-", reexp))
        if not fn or t_.count(CLEAR_FN) != 1 or sorted(pfx) != sorted(SLURM_PFX) or len(calls) != 1 or uses != 2 \
                or (first is not None and not calls[0] < first) or reexp or (fn and calls and not fn.end() <= calls[0]):
            gate("SLURM-ENV %s: clear_slurm_env is not the reviewed function (all 6 prefixes) called once at top level before the "
                 "first Slurm verb, or a prefixed variable is set/exported: prefixes %r, calls %r, first verb %r, %r" % (f_, pfx, calls, first, reexp))
    cb = shblank(blob[CON].decode())
    if SLURM_VERB.search(cb):
        gate("SLURM-ENV connect_tapestage.sh runs a Slurm verb on the laptop")
    st = ast.parse(blob[STG].decode())
    pf = [n for n in st.body if isinstance(n, ast.Assign) and [ast.unparse(x) for x in n.targets] == ["SLURM_ENV_PREFIXES"]]
    fns = [ast.unparse(n) for n in st.body if isinstance(n, ast.FunctionDef) and n.name == "clear_slurm_env"]
    mains = [n for n in st.body if isinstance(n, ast.FunctionDef) and n.name == "main"]
    ncall = sum(isinstance(n, ast.Call) and ast.unparse(n.func) == "clear_slurm_env" for n in ast.walk(st))
    first_ok = bool(mains) and ast.unparse(mains[0].body[0]) == "clear_slurm_env()"
    pval = ast.literal_eval(pf[0].value) if len(pf) == 1 else None
    print("2. SLURM-ENV stage_tape.py: prefixes %r, fn reviewed %s, calls %d, main's first statement %s" % (pval, fns == [PYCLEAR], ncall, first_ok))
    if pval is None or sorted(pval) != sorted(SLURM_PFX) or fns != [PYCLEAR] or ncall != 1 or not first_ok \
            or sum(isinstance(n, ast.Name) and n.id == "SLURM_ENV_PREFIXES" and isinstance(n.ctx, ast.Store) for n in ast.walk(st)) != 1:
        gate("SLURM-ENV stage_tape.py: SLURM_ENV_PREFIXES is not the 6 prefixes, or clear_slurm_env is not the reviewed function called once as main's first statement")


def slurm_clear_probes(base, blob):
    """Behaviour: each script's own clear_slurm_env text (the function and its call, sliced verbatim, exactly once) run
    by bash with a variable of every prefix (SLURM_CONF among them) exported: none survives, an unrelated one does; the
    stager's function the same in Python."""
    env = {"PATH": "/usr/bin:/bin", "KEEP_ME": "1", "SLURM_CONF": "/probe/other-cluster.conf", "SBATCH_ACCOUNT": "x", "SQUEUE_ALL": "",
           "SQUEUE_FORMAT": "%i", "SACCT_FEDERATION": "1", "SCANCEL_CTLD_TIMEOUT": "1", "SCONTROL_CLUSTER": "other", "SLURM_CLUSTERS": "other"}
    pat = r"^(SBATCH|SLURM|SQUEUE|SACCT|SCANCEL|SCONTROL)_"
    for p_ in (LOG, SBA, FET, SND):
        t_ = blob[p_].decode()
        fn = re.search(r"^clear_slurm_env\(\) \{.*?^\}\nclear_slurm_env\n", t_, re.M | re.S)
        n_ = len(re.findall(r"^clear_slurm_env\(\) \{", t_, re.M))
        if not fn or n_ != 1:
            gate("PROBE-REWRITE SLURM-ENV %s: the function + call block is not found exactly once (%d defs)" % (os.path.basename(p_), n_))
            continue
        r = subprocess.run(["/bin/bash", "-c", fn.group(0) + "env\n"], capture_output=True, text=True, env=env, timeout=30)
        left = [l for l in r.stdout.splitlines() if re.match(pat, l)]
        ok = r.returncode == 0 and not left and "KEEP_ME=1" in r.stdout.splitlines()
        print("4. SLURM-ENV probe %-22s rc=%s left %r %s" % (os.path.basename(p_), r.returncode, left, "ok" if ok else "WRONG"))
        if not ok:
            gate("SLURM-ENV probe %s: after clear_slurm_env these survive: %r (rc %s)" % (os.path.basename(p_), left, r.returncode))
    st = ast.parse(blob[STG].decode())
    src = "\n".join(ast.unparse(n) for n in st.body if (isinstance(n, ast.Assign) and [ast.unparse(x) for x in n.targets] == ["SLURM_ENV_PREFIXES"])
                    or (isinstance(n, ast.FunctionDef) and n.name == "clear_slurm_env"))
    r = subprocess.run(["/usr/bin/python3", "-I", "-B", "-c", "import os\n" + src + "\nclear_slurm_env()\nprint('\\n'.join(sorted(os.environ)))"],
                       capture_output=True, text=True, env=env, timeout=30)
    left = [l for l in r.stdout.splitlines() if re.match(pat, l)]
    ok = r.returncode == 0 and not left and "KEEP_ME" in r.stdout.splitlines()
    print("4. SLURM-ENV probe %-22s rc=%s left %r %s" % ("stage_tape.py", r.returncode, left, "ok" if ok else "WRONG"))
    if not ok:
        gate("SLURM-ENV probe stage_tape.py: after clear_slurm_env these survive: %r (rc %s) %s" % (left, r.returncode, r.stderr[-200:]))


GUARD_DIR = "/Users/josephbailey/cov2d-ops/rev11-installed"                       # the INSTALLED guard (R3 installed 2026-12-12)
GUARD_PREV = "/Users/josephbailey/cov2d-ops/scratchpad-20261212/guard-r3/prev-installed"   # the PRE-R3 bytes, for case (v)
GUARD_PIN = {  # the installed rev-13 + R3 files, and the pre-R3 copies (case v; prev-installed holds no guard-main.sh: the
               # installed one, the same bytes ff39c267 the pre-R3 guard pinned, is copied beside them)
    (GUARD_DIR, "cov2d-window-guard.sh"): "37fe653c19c34bcd71033f7318fb45f629937f05cae7c34cb889360cee67754c",
    (GUARD_DIR, "pair-exclusions.tsv"): "fa53b4a7f09151b070ff68160a226cec2a4d02e858e9065a2f44323b0633d995",
    (GUARD_DIR, "guard-main.sh"): "ff39c2675f7c0cb8b27b01839c46493cf056dcbba564a0a404085d4678c7ee4b",
    (GUARD_DIR, "cov2d-window-release.sh"): "805003e2bb59caae450f5a0b3f4bee27af5d1b87ebb19ceb433f9362bea8ff47",
    (GUARD_PREV, "cov2d-window-guard.sh"): "100db63a0d897a38927e4f1747aa58d1ed9ef798c1bd9a8676829ebcdd11d8b4",
    (GUARD_PREV, "pair-exclusions.tsv"): "c5fe9da3a6d2f0bd84e2016274e26446fea72573615e17ef68c7a4f5861ec45c",
}
PAIRX_MUT = None   # plants only: (mutation of the R3 pair-exclusions COPY, re-pin the guard copy's PAIRX_SHA to it?)
GSTUB = r'''#!/bin/bash
# the probe's stand-in for the guard's ssh (COV2D_TEST_GUARD): logs its run, prints a CLEAR guard report
d=$(cd "$(dirname "$0")" && pwd)
cat > /dev/null
printf 'run args=[%s] [%s]\n' "$1" "$2" >> "$d/stub.log"
st=$(cat "$d/stub.state")
echo "guard host=probe utc=$(date -u +%FT%TZ) stub"
echo "GUARD CLEAR"
echo "resource cpu=1000 gpu=0 pscratch_gib=100000 cfs_gib=100000 cfs_quota_gib=200000"
for e in $2; do echo "sacct exempt: ${e%%:*}|${e#*:}|$st"; done
exit 0
'''


def guard_probe(base):
    """The director's ruling (2026-12-12): an unlock window (FAMILIES enss0_unlock) refuses while an enss0_fetch window
    is held or an enss0_fetch job is unended (pair row R3 of the INSTALLED pair-exclusions.tsv, installed 2026-12-12).
    Each case runs a temp COPY of the installed guard in its own COV2D_TEST harness
    (COV2D_TEST=1; COV2D_TEST_HOME a temp state dir; COV2D_TEST_GUARD a stub that logs each run in place of the ssh)
    under sandbox-exec with the network denied and writes to ~/.cov2d, rev11-installed and guard-r3 denied; PATH fakes
    for ssh/scp/rsync/sftp log any call. Refusal must be the R3 conflict itself (rc 3, the conflict line), with no
    ack: no WINDOW HELD, no HELD ledger row, its block removed (the lock's bytes as before). Case (v) runs the
    PRE-R3 copies (guard-r3/prev-installed) and must NOT refuse (i): the R3 row is what enforces it. The release copy then
    releases an enss0_unlock block plainly."""
    for (dd, f_), want in GUARD_PIN.items():
        try:
            got = hashlib.sha256(open(os.path.join(dd, f_), "rb").read()).hexdigest()
        except OSError as e:
            got = "unreadable (%s)" % e
        if got != want:
            gate("GUARD probe: %s/%s sha %s is not the pinned %s" % (dd, f_, got, want))
            return
    d = tempfile.mkdtemp(prefix="G", dir=base)
    fb, home, tmp = (os.path.join(d, x) for x in ("bin", "home", "tmp"))
    for x in (fb, home, tmp):
        os.mkdir(x, 0o700)
    trees = {}
    for tag, srcs in (("new", [(GUARD_DIR, f_) for f_ in ("cov2d-window-guard.sh", "guard-main.sh", "pair-exclusions.tsv", "cov2d-window-release.sh")]),
                      ("prev", [(GUARD_PREV, "cov2d-window-guard.sh"), (GUARD_PREV, "pair-exclusions.tsv"), (GUARD_DIR, "guard-main.sh")])):
        gd = os.path.join(d, tag)
        os.mkdir(gd, 0o700)
        for src, f_ in srcs:
            shutil.copyfile(os.path.join(src, f_), os.path.join(gd, f_))
            os.chmod(os.path.join(gd, f_), 0o700)
        trees[tag] = gd
    gp = os.path.join(trees["new"], "cov2d-window-guard.sh")
    gtxt = open(gp).read()
    if PAIRX_MUT is not None:
        px = os.path.join(trees["new"], "pair-exclusions.tsv")
        p0 = open(px).read()
        p1 = PAIRX_MUT[0](p0)
        assert p1 != p0, "PAIRX_MUT changed nothing"
        open(px, "w").write(p1)
        if PAIRX_MUT[1]:
            g1 = re.sub(r"(?m)^PAIRX_SHA=[0-9a-f]{64}$", "PAIRX_SHA=" + hashlib.sha256(p1.encode()).hexdigest(), gtxt)
            assert g1 != gtxt, "PAIRX_MUT re-pin changed nothing"
            gtxt = g1
    if GUARD_MUT is not None:
        g2 = GUARD_MUT(gtxt)
        assert g2 != gtxt, "GUARD_MUT changed nothing"
        gtxt = g2
    open(gp, "w").write(gtxt)
    for t_ in (gtxt, open(os.path.join(trees["prev"], "cov2d-window-guard.sh")).read()):
        if re.findall(r"(?m)^\s*(?:source|\.)\s+\S+", t_):
            gate("GUARD probe: a guard copy sources files this probe does not copy")
            return
        if t_.count('if [ "$TEST" = 1 ]; then\n  bash "$STUB" "" "$REG" < "$GUARD" >&7 2>&1 &\n') != 1:
            gate("GUARD probe: a guard copy has no single test-mode stub branch in place of its ssh")
            return
    log = os.path.join(d, "calls.log")
    for k in ("ssh", "scp", "rsync", "sftp"):
        open(os.path.join(fb, k), "w").write('#!/bin/sh\necho "%s $*" >> "%s"\nexit 99\n' % (k, log))
        os.chmod(os.path.join(fb, k), 0o700)
    fence_out = os.path.join(d, "fence-out.txt")
    open(fence_out, "w").write("GATE-FREE\nRESULT: CLEAR\n")
    now_ = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    later = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 3600))
    held = ("token=ACK-COV2D-PROBE-HELD-1\nlane=cov2d\nissued_utc=%s\nlaunch_by_utc=%s\nreserve=cpu=0.05 gpu=0 pscratch=0 cfs=0\n"
            "fence=%s\nfamilies=%%s\n" % (now_, later, "a" * 64))
    regrow = "900001\tenss0_fetch\tACK-COV2D-PROBE-REG-1\t%s\t%s:x/out.txt\tcpu=0.05 gpu=0 pscratch=0 cfs=0\t%s\t/x/fence.txt\n" % ("b" * 64, "c" * 40, now_)
    deny = "".join('(deny file-write* (subpath "%s"))' % p_ for p_ in (os.path.expanduser("~/.cov2d"), GUARD_DIR, os.path.dirname(GUARD_PREV)))
    prof = "(version 1)(allow default)(deny network*)" + deny
    R3 = "conflict R3-UNLOCK-FETCH: "
    cases = [  # key, guard tree, token, families, lock families or None, registry row?, stub state, want: refuse (R3 conflict text) or held
        ("(i)", "held enss0_fetch window; unlock window enss0_unlock", "new", "UNLOCK-1", "enss0_unlock", "enss0_fetch", False, "RUNNING",
         R3 + "enss0_unlock (this window) vs enss0_fetch (block ACK-COV2D-PROBE-HELD-1)"),
        ("(ii)", "unended enss0_fetch job in the registry; unlock window", "new", "UNLOCK-2", "enss0_unlock", None, True, "RUNNING",
         R3 + "enss0_unlock (this window) vs enss0_fetch (job 900001:enss0_fetch)"),
        ("(ii-c)", "control: that registry job ENDED (sacct COMPLETED)", "new", "UNLOCK-3", "enss0_unlock", None, True, "COMPLETED", "HELD"),
        ("(iii)", "neither; unlock window", "new", "UNLOCK-4", "enss0_unlock", None, False, "RUNNING", "HELD"),
        ("(iv)", "held enss0_fetch window; a '-' window", "new", "DASH-1", "-", "enss0_fetch", False, "RUNNING", "HELD"),
        ("(vi)", "symmetric: held enss0_unlock window; fetch window", "new", "FETCH-1", "enss0_fetch", "enss0_unlock", False, "RUNNING",
         R3 + "enss0_fetch (this window) vs enss0_unlock (block ACK-COV2D-PROBE-HELD-1)"),
        ("(v)", "PRE-R3 copies (prev-installed), case (i)", "prev", "UNLOCK-5", "enss0_unlock", "enss0_fetch", False, "RUNNING", "HELD"),
    ]
    for key, name, tree, tok, fam, lockfam, reg, st, want in cases:
        cd_ = os.path.join(d, "c" + re.sub(r"\W", "", key))
        sd = os.path.join(cd_, "state")
        os.makedirs(sd, 0o700)
        stub = os.path.join(cd_, "stub.sh")
        open(stub, "w").write(GSTUB)
        open(os.path.join(cd_, "stub.state"), "w").write(st)
        open(log, "w").close()
        lb = os.path.join(sd, "window.lock")
        if lockfam:
            open(lb, "w").write(held % lockfam)
        if reg:
            open(os.path.join(sd, "fenced-jobs.tsv"), "w").write(regrow)
        before = open(lb, "rb").read() if os.path.exists(lb) else None
        tokf = "ACK-COV2D-PROBE-" + tok
        out_f = os.path.join(cd_, "out.txt")
        env = {"PATH": fb + ":/usr/bin:/bin", "HOME": home, "TMPDIR": tmp, "LC_ALL": "C", "COV2D_TEST": "1",
               "COV2D_TEST_HOME": sd, "COV2D_TEST_GUARD": stub, "COV2D_TEST_WAIT": "0", "COV2D_TEST_POLL": "1",
               "COV2D_TEST_MUTEX_TRIES": "4"}
        try:
            r = subprocess.run(["/usr/bin/sandbox-exec", "-p", prof, "/bin/bash", os.path.join(trees[tree], "cov2d-window-guard.sh"),
                                tokf, "cov2d", out_f, later, "cpu=0 gpu=0 pscratch=0 cfs=0", fence_out, fam],
                               capture_output=True, text=True, env=env, timeout=200)
            rc, out = r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired:
            rc, out = "timeout", ""
        calls = open(log).read().splitlines()
        sl = os.path.join(cd_, "stub.log")
        runs = len(open(sl).read().splitlines()) if os.path.exists(sl) else 0
        after = open(lb, "rb").read() if os.path.exists(lb) else None
        led = open(os.path.join(sd, "window-ledger.tsv")).read().splitlines() if os.path.exists(os.path.join(sd, "window-ledger.tsv")) else []
        lt = [l.split("\t")[1] for l in led if l.split("\t")[2:3] == [tokf]]
        olines = out.splitlines()
        if want == "HELD":
            ok = (rc == 0 and sum(l.startswith("WINDOW HELD: token %s " % tokf) for l in olines) == 1 and lt == ["OPEN", "HELD"]
                  and after is not None and ("token=%s\n" % tokf).encode() in after and ("families=%s\n" % fam).encode() in after
                  and runs == 1 and not calls and not any(l.startswith("conflict ") for l in olines))
            what = "HELD"
        else:
            ok = (rc == 3 and olines.count(want) == 1 and sum(l.startswith("conflict ") for l in olines) == 1
                  and any(l.startswith("WINDOW GUARD: family-pair exclusion (rules ") for l in olines)
                  and not any(l.startswith("WINDOW HELD") for l in olines) and lt == ["OPEN", "DROPPED"] and after == before
                  and runs == 1 and not calls)
            what = "REFUSED by R3"
        print("4. GUARD probe %-7s %-52s want %-13s rc=%s stub-runs=%d ssh-calls=%d ledger=%s lock-as-before=%s %s"
              % (key, name, what, rc, runs, len(calls), "+".join(lt) or "-", after == before, "ok" if ok else "WRONG"))
        for l in olines:
            if l.startswith(("conflict ", "WINDOW GUARD: family-pair", "WINDOW GUARD REFUSED", "WINDOW HELD", "family-pair exclusions: ")):
                print("     %s" % l)
        if not ok:
            gate("GUARD probe %s %s: want %s; rc %s, stub runs %d (want 1), ssh calls %d (want 0), ledger %s; last: %s"
                 % (key, name, what, rc, runs, len(calls), lt, [l for l in olines if "REFUSED" in l or "no ack" in l or l.startswith(("conflict", "WINDOW"))][-2:]
                    or olines[-1:]))
        if key == "(iii)" and ok:   # the release copy: a plain release of the enss0_unlock block
            renv = {k: v for k, v in env.items() if k not in ("COV2D_TEST_GUARD", "COV2D_TEST_WAIT", "COV2D_TEST_POLL")}
            r = subprocess.run(["/usr/bin/sandbox-exec", "-p", prof, "/bin/bash", os.path.join(trees["new"], "cov2d-window-release.sh"), tokf],
                               capture_output=True, text=True, env=renv, timeout=100)
            led = open(os.path.join(sd, "window-ledger.tsv")).read().splitlines()
            lt = [l.split("\t")[1] for l in led if l.split("\t")[2:3] == [tokf]]
            rok = r.returncode == 0 and not os.path.exists(lb) and lt == ["OPEN", "HELD", "RELEASE"] and not open(log).read()
            print("4. GUARD probe %-7s %-52s want %-13s rc=%s lock-gone=%s ledger=%s %s" % ("(rel)", "release copy: plain release of the enss0_unlock block",
                  "released", r.returncode, not os.path.exists(lb), "+".join(lt), "ok" if rok else "WRONG"))
            if not rok:
                gate("GUARD probe release: plain release of an enss0_unlock block: rc %s, ledger %s; %s" % (r.returncode, lt, (r.stdout + r.stderr).strip().splitlines()[-1:]))


def r45_probes(base, login_bytes):
    """R4/R5 behaviour: the login's own bytes (LOCK, LOCK_PARENTS, TOP, TOP2 rewritten, each exactly once) run under
    fake squeue/sacct/lfs/sbatch: a live enss0_* job in a hidden partition (shown ONLY with --all) must refuse both
    the submit and the unlock; the unlock removes only a stale lock whose epoch matches and whose job is terminal."""
    d = tempfile.mkdtemp(prefix="L", dir=base)
    fb, lp = os.path.join(d, "bin"), os.path.join(d, "lp")
    os.mkdir(fb)
    os.mkdir(lp, 0o700)
    lock, top, top2 = os.path.join(lp, "ensemble-stage0fetch-submit.lock"), os.path.join(d, "top"), os.path.join(d, "top2")
    lb = login_bytes.decode()
    for a_, b_ in (("\nLOCK=%s   #" % SLOCK, "\nLOCK=%s   #" % lock), ('\nLOCK_PARENTS="%s"   #' % P, '\nLOCK_PARENTS="%s"   #' % os.path.realpath(lp)),
                   ("\nTOP=%s\n" % TOP, "\nTOP=%s\n" % top), ("\nTOP2=%s\n" % TOP2, "\nTOP2=%s\n" % top2)):
        lb = rewrite_once("R4/R5 login", lb, a_, b_)
        if lb is None:
            return
    if "/pscratch/sd/" in "".join(l for l in lb.splitlines(keepends=True) if not l.lstrip().startswith("#")):
        gate("PROBE-REWRITE R4/R5 login: a /pscratch/sd path is left in the probed login's code")
        return
    lpath = os.path.join(d, "login.sh")
    open(lpath, "w").write(lb)
    log = os.path.join(d, "calls.log")
    fakes = {"squeue": 'echo "squeue $*" >> "$FAKE_LOG"; env | grep -qE "^(SBATCH|SLURM|SQUEUE|SACCT|SCANCEL|SCONTROL)_" && echo "squeue-env" >> "$FAKE_LOG"\n'
                       '[ -n "${SLURM_CONF:-}" ] && exit 0\n'
                       'case " $* " in *" --all "*) [ -n "$FAKE_HIDDEN" ] && printf "99001 PENDING enss0_fetch\\n"\n'
                       '  [ -n "$FAKE_HIDDEN_ROW" ] && printf "%s\\n" "$FAKE_HIDDEN_ROW" ;; esac\n'
                       '[ -n "$FAKE_TOUCH_LOCK" ] && touch "$FAKE_TOUCH_LOCK"\n'
                       '[ -n "$FAKE_VISIBLE" ] && printf "%s\\n" "$FAKE_VISIBLE"; exit 0\n',
             "sacct": 'echo "sacct $*" >> "$FAKE_LOG"; env | grep -qE "^(SBATCH|SLURM|SQUEUE|SACCT|SCANCEL|SCONTROL)_" && echo "sacct-env" >> "$FAKE_LOG"\n'
                      '[ -n "$FAKE_TOUCH_OWNER" ] && printf "host=y\\nepoch=1765500009\\njobid=123\\n" > "$FAKE_TOUCH_OWNER"\n'
                      'case "$FAKE_SACCT" in FAIL) exit 1 ;; EMPTY) exit 0 ;; TWO) printf "COMPLETED\\nCOMPLETED\\n" ;; *) printf "%s\\n" "$FAKE_SACCT" ;; esac\n',
             "lfs": 'echo "lfs $*" >> "$FAKE_LOG"; exit 1\n', "sbatch": 'echo "sbatch $*" >> "$FAKE_LOG"; exit 99\n',
             "scontrol": 'echo "scontrol $*" >> "$FAKE_LOG"; exit 99\n', "scancel": 'echo "scancel $*" >> "$FAKE_LOG"; exit 99\n',
             "git": 'echo "git $*" >> "$FAKE_LOG"; exit 99\n'}
    for k, v in fakes.items():
        open(os.path.join(fb, k), "w").write("#!/bin/sh\n" + v)
        os.chmod(os.path.join(fb, k), 0o700)
    M = "a" * 40
    EP = "1765500000"                                     # old: far more than AGE_MIN before now
    NEW_ = str(int(time.time()) - 3600)                   # an hour ago: within AGE_MIN (7200), past the old 1800
    owner0 = "host=x\npid=1\nepoch=%s\nmode=submit2\nM=%s\n" % (EP, M)
    ownerN = "host=x\npid=1\nepoch=%s\nmode=submit2\nM=%s\n" % (NEW_, M)
    J = owner0 + "jobid=123\n"
    own_ = os.path.join(lock, "owner")
    cases = [  # name, mode args, owner text (None: no lock), how, env, want rc, lock remains, output needle
        ("unlock: (a) job COMPLETED, not in squeue", [M, "unlock", EP], J, None, {"FAKE_SACCT": "COMPLETED"}, 0, False, "UNLOCKED"),
        ("unlock: (a) CANCELLED by uid", [M, "unlock", EP], J, None, {"FAKE_SACCT": "CANCELLED by 501"}, 0, False, "UNLOCKED"),
        ("unlock: (a) a recent epoch, the job terminal", [M, "unlock", NEW_], ownerN + "jobid=123\n", None, {"FAKE_SACCT": "COMPLETED"}, 0, False, "UNLOCKED"),
        ("unlock: (a) the job terminal in sacct but shown by squeue --all only", [M, "unlock", EP], J, None,
         {"FAKE_SACCT": "COMPLETED", "FAKE_HIDDEN_ROW": "123 COMPLETED enss0_fetch"}, 2, True, "still shows"),
        ("unlock: (b) no job named, old epoch", [M, "unlock", EP], owner0, None, {}, 0, False, "UNLOCKED"),
        ("unlock: (b) no job named, epoch within 7200 s", [M, "unlock", NEW_], ownerN, None, {}, 2, True, "not more than"),
        ("unlock: (b) no owner file, old mtime", [M, "unlock", EP], "", "noowner:" + EP, {}, 0, False, "UNLOCKED"),
        ("unlock: (b) no owner file, mtime within 7200 s", [M, "unlock", NEW_], "", "noowner:" + NEW_, {}, 2, True, "not more than"),
        ("unlock: (b) no owner file, mtime not the epoch", [M, "unlock", EP], "", "noowner:1765500050", {}, 2, True, "mtime"),
        ("unlock: re-read: the owner changes during the check", [M, "unlock", EP], J, None, {"FAKE_SACCT": "COMPLETED", "FAKE_TOUCH_OWNER": own_},
         2, True, "changed"),
        ("unlock: re-read: the lock mtime changes during the check", [M, "unlock", EP], "", "noowner:" + EP, {"FAKE_TOUCH_LOCK": lock}, 2, True, "changed"),
        ("unlock: epoch a prefix of the owner's", [M, "unlock", "176550000"], J, None, {"FAKE_SACCT": "COMPLETED"}, 2, True, "epoch"),
        ("unlock: epoch mismatch", [M, "unlock", "1765500001"], J, None, {"FAKE_SACCT": "COMPLETED"}, 2, True, "epoch"),
        ("unlock: two epoch lines", [M, "unlock", EP], J + "epoch=1765500001\n", None, {"FAKE_SACCT": "COMPLETED"}, 2, True, "epoch"),
        ("unlock: live job in a hidden partition (--all only)", [M, "unlock", EP], J, None,
         {"FAKE_SACCT": "COMPLETED", "FAKE_HIDDEN": "1"}, 2, True, "not ended"),
        ("unlock: a visible PENDING enss0_ job", [M, "unlock", EP], owner0, None, {"FAKE_VISIBLE": "77 PENDING enss0_fetch"}, 2, True, "not ended"),
        ("unlock: job RUNNING in sacct", [M, "unlock", EP], J, None, {"FAKE_SACCT": "RUNNING"}, 2, True, "terminal"),
        ("unlock: two sacct rows", [M, "unlock", EP], J, None, {"FAKE_SACCT": "TWO"}, 2, True, "terminal"),
        ("unlock: sacct prints nothing", [M, "unlock", EP], J, None, {"FAKE_SACCT": "EMPTY"}, 2, True, "terminal"),
        ("unlock: sacct fails", [M, "unlock", EP], J, None, {"FAKE_SACCT": "FAIL"}, 2, True, "sacct"),
        ("unlock: two jobid lines", [M, "unlock", EP], J + "jobid=124\n", None, {"FAKE_SACCT": "COMPLETED"}, 2, True, "jobid"),
        ("unlock: owner is a link", [M, "unlock", EP], owner0, "ownerlink", {"FAKE_SACCT": "COMPLETED"}, 2, True, "link"),
        ("unlock: the lock is a link", [M, "unlock", EP], owner0, "locklink", {}, 2, True, "link"),
        ("unlock: SACCT_/SQUEUE_ inherited are unset", [M, "unlock", EP], J, None,
         {"FAKE_SACCT": "COMPLETED", "SACCT_FEDERATION": "1", "SQUEUE_ALL": "", "SQUEUE_FORMAT": "%i"}, 0, False, "UNLOCKED"),
        ("unlock: SLURM_CONF exported (another cluster) hides a live job", [M, "unlock", EP], J, None,
         {"FAKE_SACCT": "COMPLETED", "FAKE_HIDDEN": "1", "SLURM_CONF": "/probe/other-cluster.conf", "SCONTROL_CLUSTER": "x"}, 2, True, "not ended"),
        ("submit2: SLURM_CONF exported (another cluster) hides a live job", [M, "submit2"], None, None,
         {"FAKE_HIDDEN": "1", "SLURM_CONF": "/probe/other-cluster.conf"}, 2, False, "not ended"),
        ("unlock: (b) an EMPTY owner file, old mtime", [M, "unlock", EP], "", "emptyowner:" + EP, {}, 0, False, "UNLOCKED"),
        ("unlock: (b) an EMPTY owner file, mtime within 7200 s", [M, "unlock", NEW_], "", "emptyowner:" + NEW_, {}, 2, True, "not more than"),
        ("unlock: an extra file in the lock", [M, "unlock", EP], J, "extra", {"FAKE_SACCT": "COMPLETED"}, 2, True, "could not remove"),
        ("submit2: live job in a hidden partition (--all only)", [M, "submit2"], None, None, {"FAKE_HIDDEN": "1"}, 2, False, "not ended"),
        ("submit2: lock exists (another's)", [M, "submit2"], J, None, {}, 2, True, "exists"),
        ("submit2: nothing live, then lfs fails", [M, "submit2"], None, None, {}, 2, False, "lfs quota failed"),
    ]
    for name, args, owner, how, env_x, want_rc, remains, needle in cases:
        for x in (os.path.join(lock, "owner"), os.path.join(lock, "extra"), os.path.join(d, "elsewhere-owner")):
            if os.path.lexists(x):
                os.unlink(x)
        if os.path.islink(lock):
            os.unlink(lock)
        elif os.path.isdir(lock):
            os.rmdir(lock)
        if os.path.isdir(os.path.join(d, "elsewhere-lock")):
            shutil.rmtree(os.path.join(d, "elsewhere-lock"))
        open(log, "w").close()
        if owner is not None:
            if how == "locklink":
                os.mkdir(os.path.join(d, "elsewhere-lock"), 0o700)
                open(os.path.join(d, "elsewhere-lock", "owner"), "w").write(owner)
                os.symlink(os.path.join(d, "elsewhere-lock"), lock)
            else:
                os.mkdir(lock, 0o700)
                if how == "ownerlink":
                    open(os.path.join(d, "elsewhere-owner"), "w").write(owner)
                    os.symlink(os.path.join(d, "elsewhere-owner"), os.path.join(lock, "owner"))
                elif not (how or "").startswith("noowner"):
                    open(os.path.join(lock, "owner"), "w").write(owner)
                if (how or "").startswith(("noowner", "emptyowner")):
                    os.utime(lock, (int(how.split(":")[1]), int(how.split(":")[1])))
                if how == "extra":
                    open(os.path.join(lock, "extra"), "w").write("x")
        env = {"PATH": fb + ":/usr/bin:/bin", "FAKE_LOG": log, "HOME": d}
        env.update(env_x)
        try:
            r = subprocess.run(["/bin/bash", lpath] + args, capture_output=True, text=True, env=env, timeout=60)
            rc, out = r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired:
            rc, out = "timeout", ""
        calls = open(log).read()
        sqs = [l for l in calls.splitlines() if l.startswith("squeue ")]
        left = os.path.lexists(lock)
        tgt_ok = not (how == "ownerlink" and not os.path.exists(os.path.join(d, "elsewhere-owner"))) \
            and not (how == "locklink" and not os.path.exists(os.path.join(d, "elsewhere-lock", "owner")))
        ok = rc == want_rc and left == remains and needle in out and tgt_ok and all(" --all " in " %s " % l for l in sqs) \
            and "squeue-env" not in calls and "sacct-env" not in calls and not re.search(r"^(sbatch|scontrol|scancel|git) ", calls, re.M)
        if name.startswith("submit2") and name != "submit2: lock exists (another's)":
            ok = ok and len(sqs) == 1
        print("4. R4/R5 login probe %-52s rc=%s lock-left=%s squeue=%d %s" % (name, rc, left, len(sqs), "ok" if ok else "WRONG"))
        if not ok:
            gate("R4/R5 login probe %s: rc %s (want %s), lock left %s (want %s), squeue calls %r, %s" % (
                name, rc, want_rc, left, remains, sqs, out.strip().splitlines()[-1:] if out.strip() else "<no output>"))


def body():
    print("C %s | trial %s" % (C, TRIAL))
    # ------------------------------------------------------------------ 1. pins
    print("== 1. pins")
    on_main = subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", C, "origin/main"]).returncode == 0
    on_remote = bool(subprocess.run(["git", "-C", REPO, "branch", "-r", "--contains", C], capture_output=True,
                                    text=True).stdout.strip())
    print("1. C on origin/main: %s | on a remote-tracking ref: %s" % (on_main, on_remote))
    if not on_remote:
        gate("C %s is on no remote-tracking ref" % C[:8])
    if not on_main:
        if TRIAL:
            print("TRIAL: C is not on origin/main (a trial can never be a FENCE_OUT)")
        else:
            gate("C %s is not on origin/main (the real fence runs at the merged M)" % C[:8])
    blob = {}
    for p, want in STATED.items():
        blob[p] = show(p)
        got = sha(blob[p])
        print("1. %s %s (stated %s)" % (p.rsplit("/", 1)[1], got[:16], want[:16]))
        if got != want:
            gate("%s is %s, not the stated %s" % (p, got[:16], want[:16]))
    con, login, sba, stg, fet, snd, rcv, mk = (blob[x].decode() for x in (CON, LOG, SBA, STG, FET, SND, RCV, MK))
    pins = dict(re.findall(r"^(SL_SHA|SF_SHA|SS_SHA|SR_SHA)=([0-9a-f]{64})$", con, re.M))
    for k, p in (("SL_SHA", LOG), ("SF_SHA", FET), ("SS_SHA", SND), ("SR_SHA", RCV)):
        if pins.get(k) != sha(blob[p]):
            gate("connect %s %s is not the blob of %s %s" % (k, pins.get(k), p.rsplit("/", 1)[1], sha(blob[p])[:16]))
    if len(re.findall(r"^S[LFSR]_SHA=", con, re.M)) != 4:
        gate("connect does not hold exactly one SL_SHA, SF_SHA, SS_SHA and SR_SHA line")
    if re.findall(r'^TABLE_SPEC="([^"]*)"$', con, re.M) != ["%s:%s" % (TAB, sha(blob[TAB]))]:
        gate("connect TABLE_SPEC is not the table at its blob")
    if re.findall(r'^TABLE_SPEC2="([^"]*)"$', con, re.M) != ["%s:%s" % (TAB2, sha(blob[TAB2]))]:
        gate("connect TABLE_SPEC2 is not the run-2 table at its blob")
    for k, v in (("HOST_L", "saul.nersc.gov"), ("LOCK", "/Users/josephbailey/.cov2d/window.lock"), ("NUSER", "josephrb"),
                 ("SSH", "/usr/bin/ssh"), ("SL", "$HERE/login_tapestage.sh"), ("SF", "$HERE/fetch_tapestage.sh"),
                 ("SS", "$HERE/send_stage0.sh"), ("SR", "$HERE/recv_stage0.py"), ("DEST_S0", DEST_S0), ("DEST_A3", DEST_A3), ("DEST_RPD", DEST_RPD), ("DEST_RB", DEST_RB),
                 ("PY", "/Users/josephbailey/miniconda3/bin/python3")):
        if re.findall(r"^%s=(.*)$" % k, con, re.M) != [v]:
            gate("connect %s is not exactly %s" % (k, v))
    rcmds = re.findall(r'RCMD="([^"]*)"', con)
    want_r = ["exec timeout -k 10 1500 nice -n 19 bash -s $M $MODE", "exec timeout -k 10 900 nice -n 19 bash -s $MODE",
              "exec timeout -k 10 300 nice -n 19 bash -s $M unlock $EP"]
    if rcmds != want_r:
        gate("connect RCMDs are %r, not %r" % (rcmds, want_r))
    mcases = [c_.split("\nesac\n", 1)[0] for c_ in con.split('case "$MODE" in')[1:]]
    labels = [re.findall(r"^  ([a-z0-9|*-]+)\)", c_, re.M) for c_ in mcases]
    print("1. connect mode cases %r" % labels)
    if labels != [["submit|submit2", "fetch|fetch2", "unlock", "*"], ["submit|fetch", "*"]] \
            or len(re.findall(r"KIND=fetch", mcases[0] if mcases else "")) != 1 \
            or not re.search(r"^  fetch\|fetch2\)\n.*KIND=fetch$", mcases[0] if mcases else "", re.M | re.S) \
            or [l_.strip() for l_ in mcases[1].splitlines()[1:]] != [
                'submit|fetch) TSPEC=$TABLE_SPEC; DESTS=("$DEST_S0" "$DEST_A3"); RARGS=(--dest-s0 "$DEST_S0" --dest-a3 "$DEST_A3"); SEND=send ;;',
                '*) TSPEC=$TABLE_SPEC2; DESTS=("$DEST_RPD" "$DEST_RB"); RARGS=(--dest-rpd "$DEST_RPD" --dest-rb "$DEST_RB"); SEND=send2 ;;'] \
            or re.findall(r"(?<![^\s;])BLOCK=\S*", ctext(con)) != ["BLOCK=write_bound"] \
            or con.count('\nBLOCK=write_bound   # the login\'s ONE bound block, both runs') != 1 \
            or not (0 < con.find('\nBLOCK=write_bound ') < con.find('case "$MODE" in   # the run\'s table')):
        gate("connect modes are not exactly submit|submit2, fetch|fetch2 (KIND=fetch), unlock and the refusing *, with the "
             "reviewed per-run block/table/dests/send map")
    steps = [l for n, l, u in code_lines(con) if re.match(r"\s*step\s", u)]
    if len(steps) != 1 or not steps[0].strip().startswith('step s "$HOST_L" "$RCMD" "$SNAP" "$WALL"'):
        gate("connect does not make exactly ONE step s to $HOST_L with the snapshot: %r" % steps)
    if con.count('"$SSH" -F /dev/null') != 2:
        gate("connect does not make exactly two ssh calls with -F /dev/null (step s, step t)")
    t_need = [("step t remote command is TCMD, env -i", 'TCMD="%s"\n' % TCMD_WANT),
              ("step t command recorded as run", 'printf \'t %s %s\\n\' "$HOST_L" "$TCMD" >> "$OUT/remote-commands.txt"'),
              ("fetch: cert re-check before step s needs WALL+300+1800+300",
               '  if ! { [[ $lft =~ ^[0-9]{1,9}$ ]] && [ "$lft" -ge $(( WALL + 300 + 1800 + 300 )) ]; }; then\n'
               '    echo 4 > "$OUT/s-rc.txt"; echo "cert $lft s < $(( WALL + 300 + 1800 + 300 ))" > "$OUT/s-stop.txt"; echo "STOP before step s: cert ${lft}s, too little for step t"; exit 4\n'
               '  fi\nfi\nstep s "$HOST_L" "$RCMD" "$SNAP" "$WALL" || exit $?\n'),
              ("the re-check is fetch-only and reads certleft",
               'if [ "$KIND" = fetch ]; then\n  lft=$(certleft)\n  if ! { [[ $lft =~ ^[0-9]{1,9}$ ]] && [ "$lft" -ge $(( WALL + 300 + 1800 + 300 )) ]; }; then\n'),
              ('step t remote command and sender snapshot',
               '    "$TCMD" < "$SNAPDIR/send.sh" 2> "$OUT/t.err" \\\n'
               '    | "$PY" -I -B "$SNAPDIR/recv.py" --table "$RROOT/$TSPEC" "${RARGS[@]}" --out "$OUT" > "$OUT/r.out" 2> "$OUT/r.err"\n'),
              ("step t only in fetch, after step s", 'step s "$HOST_L" "$RCMD" "$SNAP" "$WALL" || exit $?\nif [ "$KIND" = fetch ]; then\n'),
              ("step t both rcs 0 else exit 5",
               '[ "${st[0]}" = 0 ] && [ "${st[1]}" = 0 ] || { echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"; exit 5; }'),
              ("sender snapshot pinned", 'snapcheck "$SS" "$SNAPDIR/send.sh" "$SS_SHA" || exit 3'),
              ("receiver snapshot pinned", 'snapcheck "$SR" "$SNAPDIR/recv.py" "$SR_SHA" || exit 3'),
              ("table digest before connect", '[ "${t%% *}" = "${TSPEC##*:}" ] || { echo "REFUSED: the table is ${t%% *}, not the pinned ${TSPEC##*:}"; exit 3; }'),
              ("dest + parent plain dirs of ours", '[ -d "$c" ] && [ ! -L "$c" ] || { echo "REFUSED: $c is not a directory, or is a link"; exit 3; }'),
              ("dest parent 0700", '[ $(( 8#${BASH_REMATCH[2]} & 8#077 )) -eq 0 ] || { echo "REFUSED: ${d%/*} has group/other access (not owner-only)"; exit 3; }'),
              ("dest + parent physical paths", '[ "$(cd "$c" && pwd -P)" = "$c" ] || { echo "REFUSED: $c is not its own physical path (a link on it)"; exit 3; }'),
              ("dest listing status checked", 'lst=$(/bin/ls -A "$d") || { echo "REFUSED: cannot list $d"; exit 3; }'),
              ("dest empty", '[ -z "$lst" ] || { echo "REFUSED: $d is not empty"; exit 3; }'),
              ("cert need covers step t", '[ "$KIND" = fetch ] && NEED=$(( WALL + 1800 + 900 ))'),
              ("cert gate reads NEED", '[[ $left =~ ^[0-9]{1,9}$ ]] && [ "$left" -ge "$NEED" ] || { echo "REFUSED: the NERSC cert has $left s left, under $NEED"; exit 4; }')]
    cc = ctext(con)
    for what, s_ in t_need:
        if cc.count(s_) != 1:
            gate("connect: %s (%d x %r)" % (what, cc.count(s_), s_[:70]))
    if len(re.findall(r"^\s*TCMD=", con, re.M)) != 1 or len(re.findall(r'"\$TCMD"', con)) != 2 \
            or any("bash -s send" in u.replace(TCMD_WANT, "") or "-s send" in u.replace(TCMD_WANT, "") or "-s $SEND" in u.replace(TCMD_WANT, "")
                   for n, l, u in code_lines(con)) or len(re.findall(r"(^|[^A-Z_])SEND=", ctext(con))) != 2:
        gate("connect: TCMD is not set once and used exactly by the step-t ssh and its remote-commands record")
    i_rc = cc.find('if [ "$KIND" = fetch ]; then\n  lft=$(certleft)\n  if ! { [[ $lft =~ ^[0-9]{1,9}$ ]] && [ "$lft" -ge $(( WALL + 300 + 1800 + 300 ))')
    rc_blk = cc[i_rc:cc.find('\nstep s "$HOST_L"')]
    if "$SSH" in rc_blk or "lft=$(certleft)" not in rc_blk or not (0 < cc.find('[ "$FLAG" = --check-only ]') < i_rc < cc.find('\nstep s "$HOST_L"')):
        gate("connect: the fetch cert re-check is not between the gates and step s, or connects")
    i_dest, i_chk, i_step = cc.find('for d in "${DESTS[@]}"; do'), cc.find('[ "$FLAG" = --check-only ]'), cc.find('\nstep s "$HOST_L"')
    if not (0 < i_dest < i_chk < i_step):
        gate("connect: the destination gate is not before --check-only and before any connect")
    if "token=$TOKEN" not in con or "^ACK-COV2D-[A-Z0-9-]+$" not in con:
        gate("connect does not bind the window lock's token line")
    rows = re.findall(r"^([0-9a-f]{64})  (\S+)$", login.split("cat > \"$1\" <<'SUMS'", 1)[-1].split("\nSUMS\n", 1)[0], re.M)
    if [r[1] for r in rows] != [STG, SBA, TAB, TAB2]:
        gate("login bound rows are %r, not the stager, the job script, stage.json and stage2.json" % [r[1] for r in rows])
    for s_, p in rows:
        if p in blob and s_ != sha(blob[p]):
            gate("login bound row %s is %s, not its blob %s" % (p, s_[:16], sha(blob[p])[:16]))
    connect_blind_check(con, login, blob)
    ts = re.findall(r'^TABLE="([^"]*)"$', login, re.M)
    if ts != ["%s:%s" % (TAB, sha(blob[TAB]))]:
        gate("login TABLE spec %r is not the table at its blob" % ts)
    for k, v in (("TOP", TOP), ("HC", PKG)):
        if re.findall(r"^%s=(\S*)$" % k, login, re.M) != [v]:
            gate("login %s is not %s" % (k, v))
    if re.findall(r"^J=(\S+); TL=(\S+)$", login, re.M) != [(J, "01:00:00")]:
        gate("login J/TL are not %s / 01:00:00" % J)
    if re.findall(r'^ +\[ "\$TOP" = (\S+) \]', sba, re.M) != [TOP, TOP2] or re.findall(r"^TOP=(\S+)$", fet, re.M) != [TOP] \
            or re.findall(r"^TOP=(\S+)$", snd, re.M) != [TOP] or re.findall(r"^TOP2=(\S+)$", fet, re.M) != [TOP2] \
            or re.findall(r"^TOP2=(\S+)$", snd, re.M) != [TOP2] \
            or re.findall(r"\bTOP=\S+", ctext(fet)) != ["TOP=" + TOP, "TOP=$TOP2"] or re.findall(r"\bTOP=\S+", ctext(snd)) != ["TOP=" + TOP, "TOP=$TOP2;"] \
            or 'case "$1" in\n  fetch) ;;\n  fetch2) TOP=$TOP2 ;;\n  *) echo "STOP usage: fetch | fetch2"; exit 2 ;;\nesac\n' not in fet:
        gate("the job script's, the fetch's or the sender's TOP / TOP2 are not %s / %s (run 2 by mode only)" % (TOP, TOP2))
    if re.findall(r"^  (submit2?)\) GROUPS_ARG=(\S+); TN=(\S+)$", sba, re.M) != [("submit", "s0,a3", "stage"), ("submit2", "rb,rpd", "stage2")] \
            or len(re.findall(r"^  [a-z0-9*|]+\)", sba, re.M)) != 3:
        gate("the job script's groups are not submit -> s0,a3 (stage), submit2 -> rb,rpd (stage2), else STOP")
    table = json.loads(blob[TAB])
    if table.get("dest_top") != TOP or table.get("schema") != "stage0fetch/1" or set(table.get("groups", {})) != {"s0", "a3"} \
            or table.get("quota_factor") != 1.5:
        gate("table dest_top/schema/groups/quota_factor are not %s / stage0fetch/1 / a3,s0 / 1.5" % TOP)
    g = table["groups"]
    # the records at C are origin/main's (no record edited on the branch)
    for r in (INV, PLOG, POSTRUN, REPORT, MANIFEST, PSCR, A3REC, HTARLOG, HSUMS):
        if git("rev-parse", "%s:%s" % (C, r)) != git("rev-parse", "origin/main:%s" % r):
            gate("record %s at C differs from origin/main's" % r)
    # s0 re-derived: the 53 INVENTORY rows (independent selection), sizes from records of the same sha256
    raw_inv = show(INV)
    inv = [l.split("  ", 1) for l in raw_inv.decode().splitlines()]
    print("1. INVENTORY %s rows %d" % (sha(raw_inv)[:16], len(inv)))
    if sha(raw_inv) != INV_SHA or len(inv) != 425 or not all(len(r) == 2 for r in inv):
        gate("INVENTORY.sha256 is not %s with 425 '<sha256>  <path>' rows" % INV_SHA[:16])
    setA = [(n, r) for n, r in enumerate(inv, 1) if re.search(r"s5p-20260926/runs/s2/num/data/data_b[0-9]+_j1[0-9][0-9]\.npz$", r[1])]
    if len(setA) != 50 or any(not re.fullmatch(re.escape(DATA) + r"data_b(\d+)_j(\d+)\.npz", r[1]) for n, r in setA) \
            or sorted(int(re.search(r"_b(\d+)_j", r[1])[1]) for n, r in setA) != list(range(1, 51)) \
            or any(int(re.search(r"_j(\d+)\.npz", r[1])[1]) != 100 + int(re.search(r"_b(\d+)_j", r[1])[1]) for n, r in setA):
        gate("set A in INVENTORY is not 50 rows data_b<b>_j<100+b>.npz, b = 1..50, under %s" % DATA)
    sel = setA + [(n, r) for n, r in enumerate(inv, 1) if r[1] in (DATA + "data_b-_j-.npz", OFIN, BKG)]
    sel.sort()
    extra = {r[1]: r[0] for n, r in sel if r[1] in (DATA + "data_b-_j-.npz", OFIN, BKG)}
    if extra != {DATA + "data_b-_j-.npz": CENTRAL_SHA, OFIN: OFIN_SHA, BKG: BKG_SHA}:
        gate("INVENTORY's central / of_inputs / bkg_dump rows are not the stated shas: %r" % extra)
    if [n for n, r in sel if r[1] == BKG] != [BKG_LINE]:
        gate("BKG ITEM: bkg_dump.npz is not INVENTORY line %d (once)" % BKG_LINE)
    man = text(MANIFEST).splitlines()
    hdr = man[0].split("\t")
    col = {k: hdr.index(k) for k in ("sha256", "bytes")}
    msize = {}
    for l in man[1:]:
        f = l.split("\t")
        msize.setdefault(f[col["sha256"]], set()).add(int(f[col["bytes"]]))
    pscr = re.findall(r"^FILE %s bytes=(\d+) sha256=([0-9a-f]{64}) " % re.escape(OFIN), text(PSCR), re.M)
    # bkg_dump.npz's bytes: the 2026-11-11 shared_inputs htar VERIFY line, joined by path to SHA256SUMS.shared_inputs
    hv = re.findall(r"^HTAR: v (\S+), (\d+) bytes, \d+ media blocks$", text(HTARLOG), re.M)
    hs = re.findall(r"^([0-9a-f]{64})  (\S+)$", text(HSUMS), re.M)
    hv_bkg = [int(x) for r, x in hv if "/" + r == BKG]
    hs_bkg = [h for h, q in hs if q == BKG]
    hv_of = [int(x) for r, x in hv if "/" + r == OFIN]
    print("1. bkg_dump: htar verify bytes %s; SHA256SUMS.shared_inputs sha %s; of_inputs htar %s vs pscr %s"
          % (hv_bkg, [h[:16] for h in hs_bkg], hv_of, sorted({int(x) for x, h in pscr if h == OFIN_SHA})))
    if len(hv_bkg) != 1 or hs_bkg != [BKG_SHA] or len(hv_of) != 1 or {int(x) for x, h in pscr if h == OFIN_SHA} != set(hv_of):
        gate("BKG ITEM: bkg_dump.npz's htar verify line / SHA256SUMS row is not exactly one, of its sha, agreeing with the pscr record")
    ms = g["s0"]["members"]
    print("1. s0: %d table members, %d INVENTORY rows selected" % (len(ms), len(sel)))
    if len(ms) != 53 or len(sel) != 53:
        gate("s0: %d members / %d selected rows, not 53" % (len(ms), len(sel)))
    for m, (n, (s_, pth)) in zip(ms, sel):
        size = {int(x) for x, h in pscr if h == s_} if pth == OFIN else \
            (set(hv_bkg) if hs_bkg == [s_] else set()) if pth == BKG else msize.get(s_, set())
        if len(size) != 1:
            gate("s0 %s: not exactly one recorded size for its sha256 (%r)" % (pth, sorted(size)))
        want = {"member": pth[1:], "dest": "s0/" + pth.rsplit("/", 1)[1], "sha256": s_, "pin": "%s:%d" % (INV, n),
                "bytes": next(iter(size)) if len(size) == 1 else None}
        if m != want:
            gate("s0 member %s is not INVENTORY line %d with its recorded size: %r" % (m.get("member"), n, m))
    s0b = sum(m["bytes"] for m in ms if isinstance(m.get("bytes"), int))
    print("1. s0 staged bytes %d (all rows sized: %s)" % (s0b, all(isinstance(m.get("bytes"), int) for m in ms)))
    src = g["s0"]["source"]
    pl = text(PLOG)
    t5 = re.findall(r"^\[P\] \S+ tar ([0-9a-f]{64})  /pscratch/\S+/stage0-inputs\.tar bytes=(\d+)$", pl, re.M)
    md5 = re.findall(r"^([0-9a-f]{32}) \(md5\) %s$" % re.escape(HPSS_TAR), pl, re.M)
    rep = text(REPORT)
    rep_ok = ("sha256 `%s`, 3,303,587,840 bytes, 425 members" % TAR_SHA) in rep and ("md5 `%s`" % (md5[0] if md5 else "?")) in rep
    hls = re.findall(r"^\S+\s+\d+\s+\S+\s+\S+\s+(\d+)\s.*\sstage0-inputs\.tar$", text(POSTRUN), re.M)
    print("1. s0 tar: preserve.log %r md5 %r | report %s | post-run hsi ls %r" % (t5, md5, rep_ok, hls))
    if len(t5) != 1 or len(md5) != 1 or not rep_ok or hls != [str(TAR_BYTES)] \
            or (t5[0][0], int(t5[0][1])) != (TAR_SHA, TAR_BYTES) \
            or src != {"hpss": HPSS_TAR, "bytes": TAR_BYTES, "md5": md5[0], "sha256": TAR_SHA, "pscratch_copy": None,
                       "records": [PLOG]}:
        gate("s0 source is not the preserve.log / STAGE0-PRESERVE-REPORT / post-run record (or names a copy): %r" % src)
    # a3 re-derived from a3_rounding_shifts.json "inputs"
    a3in = json.loads(text(A3REC))["inputs"]
    am = g["a3"]["members"]
    print("1. a3: %d table members, %d record inputs" % (len(am), len(a3in)))
    if g["a3"]["source"] != {"kind": "pscratch-files", "records": [A3REC]} or len(am) != 103 or len(a3in) != 103:
        gate("a3: source or count is not a3_rounding_shifts.json's 103 inputs")
    if sorted(m["member"] for m in am) != sorted(a3in):
        gate("a3: the member set is not the record's inputs")
    for m in am:
        r = a3in.get(m["member"], {})
        sb, sa = r.get("stat_before", {}), r.get("stat_after", {})
        want = {"member": m["member"], "dest": "a3/" + m["member"][len(A3_DIR):], "sha256": r.get("sha256"),
                "bytes": r.get("bytes"), "pin": A3REC + ":inputs"}
        if not m["member"].startswith(A3_DIR) or m != want:
            gate("a3 member %s is not its record row: %r" % (m["member"], m))
        if not (sb.get("size") == sa.get("size") == r.get("bytes") and sb.get("ino") == sa.get("ino")
                and sb.get("mtime_ns") == sa.get("mtime_ns")):
            gate("a3 %s: the record's own size/stat before and after disagree" % m["member"])
    a3b = sum(m["bytes"] for m in am)
    print("1. a3 bytes %d" % a3b)
    need = math.ceil(1.5 * (src["bytes"] + a3b) / 1024)
    got = re.findall(r"^NEED_KIB_SUBMIT=(\d+)$", login, re.M)
    print("1. NEED_KIB computed %d, login %s" % (need, got))
    if got != [str(need)]:
        gate("login NEED_KIB_SUBMIT is not ceil(1.5 x (tar + a3 bytes) / 1024) = %d" % need)
    pins_txt = text(PINS_FILE)
    if not re.search(r"^ACTIVE %s$" % re.escape(CON), pins_txt, re.M):
        gate("the connect is not listed ACTIVE in login-pins.txt")
    t2 = run2_table(blob, login, prot_txt=None)
    # ------------------------------------------------------------------ 2. protected set, destination
    print("== 2. protected set and destination")
    praw = open(os.path.join(HERE_DIR, "prot.txt"), "rb").read()
    prot = [l.strip() for l in praw.decode().splitlines() if l.strip()]
    if sha(praw) != PROT_SHA or len(set(prot)) != 36 or len(prot) != 36:
        gate("the 36 file does not hold 36 distinct paths at sha %s" % PROT_SHA[:16])
    paths = {TOP, TOP + "/work", TOP + "/logs-stage", TOP + "/SHA256SUMS", TOP + "/RECEIPT.json", HPSS_TAR, A3_DIR.rstrip("/")}
    for grp_ in g.values():
        if grp_["source"].get("hpss"):
            paths.add(grp_["source"]["hpss"])
        for m in grp_["members"]:
            d = TOP + "/" + m["dest"]
            paths |= {d, d + ".partial", d + ".REFUSED", os.path.dirname(d)}
    for m in am + T2M:
        paths.add(m["member"])                             # the a3 / rpd / rb originals ARE read (R2: none in the 36)
    lit = re.compile(r"/(?:pscratch|global|home|opt|tmp|var|usr)/[A-Za-z0-9_.+/%$@{}-]*")
    for p in RUN:
        for x in lit.findall(blob[p].decode()):
            paths.add(re.sub(r"[$%{].*$", "", x).rstrip("/") or x)
    # the A3_ROOT literal is the a3 walk's start: opened O_RDONLY|O_DIRECTORY (an open does not touch a directory's
    # atime; a listing would), used only as the dir_fd of the next openat. Excused only while it is that one line of
    # the stager, A3_ROOT's code uses are exactly the walk's, and the walk check (a)(b)(c) holds
    root, rootline = "/pscratch/sd/j/josephrb", 'A3_ROOT = "/pscratch/sd/j/josephrb/"'
    bare = re.compile(re.escape(root) + r"/?(?![A-Za-z0-9_.+%$@{}/-])")
    bare_where = [(p, l) for p in RUN for l in blob[p].decode().splitlines() if bare.search(l)]
    slines = blob[STG].decode().splitlines()
    root_uses = sorted(slines[nd.lineno - 1].strip() for nd in ast.walk(ast.parse(blob[STG].decode()))
                       if isinstance(nd, ast.Name) and nd.id == "A3_ROOT" and isinstance(nd.ctx, ast.Load))
    want_uses = sorted(['if not path.startswith(A3_ROOT):                          # load_table: every member lies under A3_DIR, in A3_ROOT', 'parts = path[len(A3_ROOT):].split("/")', 'raise Refused(f"BAD: a link on its path below {A3_ROOT}: {exc}") from None', 'raise Refused(f"BAD: {A3_ROOT} resolves to {real}, not one of {\', \'.join(A3_ROOT_REAL)}")', 'raise Refused(f"BAD: {path} is not under {A3_ROOT}")', 'real = os.path.realpath(A3_ROOT)', 'receipt["a3_root_real"] = os.path.realpath(A3_ROOT)   # read 3: the namespace this node walked'])
    walk_ok = walk_check(blob[STG].decode(), am + T2M, prot)
    run2_static(blob, prot)
    slurm_clear_check(blob)
    bare_ok = sorted((os.path.basename(p_), l_.split("#")[0].strip()) for p_, l_ in bare_where) == sorted([
        ("stage_tape.py", 'A3_ROOT = "/pscratch/sd/j/josephrb/"'), ("stage_tape.py", 'A3_ROOT_REAL = ("/pscratch/sd/j/josephrb",)'),
        ("login_tapestage.sh", 'LOCK_PARENTS="/pscratch/sd/j/josephrb"')]) \
        and [x_ for x_ in (re.sub(r"\s+#\s.*$", "", l_.strip()) for l_ in blob[LOG].decode().splitlines() if not l_.lstrip().startswith("#")) if "LOCK_PARENTS" in x_] == [
            'LOCK_PARENTS="/pscratch/sd/j/josephrb"',
            'case " $LOCK_PARENTS " in *" $p "*) ;; *) echo "STOP ${LOCK%/*} resolves to $p, not one of: $LOCK_PARENTS"; exit 2 ;; esac']
    root_ok = bare_ok \
        and root_uses == want_uses and walk_ok \
        and not any(re.search(r"\bA3_ROOT\b", blob[p].decode()) for p in RUN if p != STG)
    print("2. the A3_ROOT literal %s: %d bare-root lines in the run files, A3_ROOT code uses %s; walk check %s -> %s"
          % (root, len(bare_where), "as reviewed" if root_uses == want_uses else root_uses, walk_ok,
             "excused (the walk's start: opened, never listed)" if root_ok else "NOT excused"))
    if not root_ok and root in paths:
        gate("the bare root %s is named outside the one A3_ROOT line / A3_ROOT is used beyond the walk: %r %r"
             % (root, [(os.path.basename(p), l[:80]) for p, l in bare_where], root_uses))
    hits = [(x, q) for x in sorted(paths) for q in prot if x and (under(x, q) or under(q, x))
            and not (root_ok and x == root)]
    print("2. %d paths held against the 36: %d overlaps" % (len(paths), len(hits)))
    for x, q in hits:
        gate("protected overlap: %s vs %s" % (x, q))
    a3hits = [(m["member"], q) for m in am for q in prot if under(m["member"], q) or under(q, m["member"])]
    print("2. a3 originals vs the 36: %d overlaps" % len(a3hits))
    s0hits = sorted({"/" + m["member"] for m in ms for q in prot if under("/" + m["member"], q) or under(q, "/" + m["member"])})
    print("2. s0 tar-member names whose pscratch original is under/over the 36: %s" % s0hits)
    if s0hits != sorted([OFIN, BKG]) or OFIN not in prot or BKG not in prot:
        gate("s0 names vs the 36 are %r, not exactly the protected of_inputs_5d.npz and bkg_dump.npz (exact members of the 36)" % s0hits)
    # BKG ITEM: bkg_dump.npz's pscratch original is never named, opened, stat'd, listed or globbed: the table's tar member
    # string (and its dest) only; no other run file names bkg_dump, s5c or its tree
    bkg_bad = False
    for p in RUN:
        t = blob[p].decode()
        nb, n5 = t.count("bkg_dump"), t.count("s5c")
        if p == TAB:
            ok = nb == 2 and n5 == 1 and BKG not in t \
                and sum(m["member"] == BKG[1:] and m["dest"] == "s0/bkg_dump.npz" for m in ms) == 1 \
                and not any("bkg_dump" in m["member"] or "s5c" in m["member"] for m in am)
        else:
            ok = nb == 0 and n5 == 0
        if not ok:
            bkg_bad = True
            gate("BKG ITEM: %s names bkg_dump/s5c otherwise than as the one s0 tar member (bkg_dump %d x, s5c %d x)"
                 % (p.rsplit("/", 1)[1], nb, n5))
    print("2. BKG ITEM: bkg_dump.npz named only as the table's s0 tar member and dest; no run file names s5c")
    # HARD ITEM: of_inputs_5d.npz's pscratch original is never opened, stat'd or named as an input
    for p in RUN:
        t = blob[p].decode()
        n_of = t.count("of_inputs_5d")
        if p == TAB:
            ok = n_of == 2 and sum(m["member"] == OFIN[1:] and m["dest"] == "s0/of_inputs_5d.npz" for m in ms) == 1 \
                and OFIN not in t and not any(m["member"].endswith("of_inputs_5d.npz") for m in am)
        else:
            ok = n_of == 0 and "nd-unfolding/of_inputs" not in t
        if not ok:
            gate("HARD ITEM: %s names of_inputs_5d otherwise than as the s0 tar member (%d x)" % (p.rsplit("/", 1)[1], n_of))
    mtree = ast.parse(mk)
    ofin_uses = set()
    for fn in ast.walk(mtree):
        if isinstance(fn, ast.FunctionDef):
            for nd in ast.walk(fn):
                if isinstance(nd, ast.Name) and nd.id == "OFIN":
                    ofin_uses.add(fn.name)
    bkg_uses = set()
    for fn in ast.walk(mtree):
        if isinstance(fn, ast.FunctionDef):
            for nd in ast.walk(fn):
                if isinstance(nd, ast.Name) and nd.id == "BKG":
                    bkg_uses.add(fn.name)
    print("2. make_tapestage BKG used in %s" % sorted(bkg_uses))
    if bkg_uses != {"selected"}:
        gate("BKG ITEM: make_tapestage uses BKG beyond the selection's string match: %s" % sorted(bkg_uses))
    mk_io = re.findall(r"\b(open\(|os\.stat|os\.open|os\.lstat|Path\(OFIN|subprocess|\.exists\(\)|read_bytes\(\))", mk)
    print("2. make_tapestage OFIN used in %s; io calls %s" % (sorted(ofin_uses), mk_io))
    if ofin_uses != {"selected", "known_bytes"} or any(x in ("open(", "os.stat", "os.open", "os.lstat", "Path(OFIN", "subprocess")
                                                        for x in mk_io) \
            or "def text(rel):\n    return (REPO / rel).read_bytes().decode()" not in mk:
        gate("HARD ITEM: make_tapestage uses OFIN beyond matching strings, or reads other than committed files")
    stree = ast.parse(stg)
    sf_calls = []
    for nd in ast.walk(stree):
        if isinstance(nd, ast.If) and ast.unparse(nd.test) in ("g == 'a3'", "g in PS_DIRS"):
            sf_calls += [c for c in ast.walk(ast.Module(body=nd.body, type_ignores=[])) if isinstance(c, ast.Call)
                         and ast.unparse(c.func) == "stage_files"]
    all_sf = [nd for nd in ast.walk(stree) if isinstance(nd, ast.Call) and ast.unparse(nd.func) == "stage_files"]
    oa3 = sorted(ast.unparse(nd.args[0]) for nd in ast.walk(stree) if isinstance(nd, ast.Call)
                 and ast.unparse(nd.func) == "open_a3")
    onf = sorted(ast.unparse(nd.args[0]) for nd in ast.walk(stree) if isinstance(nd, ast.Call)
                 and ast.unparse(nd.func) == "open_nofollow")
    print("2. stage_files calls %d (under g == 'a3': %d); open_nofollow args %s" % (len(all_sf), len(sf_calls), onf))
    print("2. open_a3 args %s" % oa3)
    if len(all_sf) != 2 or len(sf_calls) != 2 or onf != ["part", "s['partial']"] or oa3 != ["m['member']"]:
        gate("HARD ITEM: the stager's member-path opener is not stage_files alone, called only for a3 and the PS_DIRS groups")
    # no filesystem call on a member path outside stage_files (the a3 copier): s0 members are tar-name strings only
    io_re = re.compile(r"^(os\.|open$|io\.|glob\.|shutil\.|pathlib\.|Path$|subprocess\.|open_nofollow$|tarfile\.open$)")
    mem_io = []
    for fn in [nd for nd in ast.walk(stree) if isinstance(nd, ast.FunctionDef) and nd.name != "stage_files"]:
        for c in ast.walk(fn):
            if isinstance(c, ast.Call) and io_re.match(ast.unparse(c.func)) \
                    and re.search(r"member|pscratch|s5c|bkg_dump|of_inputs", " ".join(ast.unparse(a) for a in c.args + [k.value for k in c.keywords])):
                mem_io.append("%s:%d %s" % (fn.name, c.lineno, ast.unparse(c)[:70]))
    print("2. stager filesystem calls on a member/pscratch path outside stage_files: %d" % len(mem_io))
    for x in mem_io:
        gate("HARD/BKG ITEM: the stager touches a member path outside the a3 copier: %s" % x)
    if stg.count('if src.get("pscratch_copy") is not None:') != 1 or g["s0"]["source"].get("pscratch_copy") is not None:
        gate("HARD ITEM: the s0 pscratch_copy is not refused / not null")
    for p in (CON, LOG, SBA, STG, FET, SND, RCV, TAB):
        if "/global/cfs" in blob[p].decode():
            gate("%s names /global/cfs (login x CFS banned)" % p)
    global_scan([(p, blob[p].decode()) for p in RUN])
    tape = re.compile(r"(^|/)\.tape(/|$)")
    tp = [x for x in paths if tape.search(x)] + [v for v in json.dumps(table).split('"') if tape.search(v)]
    for x in tp:
        gate("a .tape component: %s" % x)
    # read bans: every name the table holds, the top, the dests, every path literal
    names = [TOP, DEST_S0, DEST_A3, HPSS_TAR] + sorted(paths)
    for grp_ in g.values():
        names += grp_["source"].get("records", [])
        for m in grp_["members"]:
            names += [m["member"], m["dest"], m["pin"]]
    bans = sorted({x for x in names if BAN.search(x)})
    print("2. read-ban scan: %d names, %d hits" % (len(names), len(bans)))
    for x in bans:
        gate("read-ban token in a name: %s" % x)
    for top_, allowed in ((TOP2, ()), (TOP, RUN1_TOP_NAMED_BY)):
        gr = subprocess.run(["git", "-C", REPO, "grep", "-l", "-F", "-e", top_.rsplit("/", 1)[1], C, "--"],
                            capture_output=True, text=True)
        if gr.returncode not in (0, 1):
            gate("the top grep failed rc %d" % gr.returncode)
        outside = [l.split(":", 1)[1] for l in gr.stdout.splitlines() if not l.split(":", 1)[1].startswith(PKG + "/")]
        print("2. files naming %s outside the package: %d (%d of them the reviewed run-1 records)"
              % (top_, len(outside), sum(f in allowed for f in outside)))
        for f in outside:
            if f not in allowed:
                gate("the top %s is named outside the package (not a fresh top / an unreviewed user of run 1's top): %s" % (top_, f))
    for n, line, u in code_lines(login):
        l1 = re.sub(r"\s#\s.*$", "", re.sub(r"'[^']*'", "''", line))
        l1 = re.sub(r'(\becho\s+)"(?:[^"\\]|\\.)*"', r'\1""', l1)
        if line.strip().startswith(("( set -C; printf 'host=", '{ [ -f "$LOCK/owner" ] && [ ! -L "$LOCK/owner" ] && printf \'jobid=')):
            l1 = l1.replace('>> "$LOCK/owner"', "").replace('> "$LOCK/owner"', "")   # R4 (4a) gates these two exactly
        tg = re.findall(r'(?<![<>&0-9])>>?\s*(?![&(>\s])("?[^ ;|)]+)', l1) + re.findall(r'tee -a\s+("?[^ ;|)]+)', l1)
        mkd = re.search(r'(?:^|[;&|{(]\s*)mkdir((?:\s+"[^"]*"|\s+-m\s+[0-7]+)+)', l1)
        if mkd:
            tg += re.findall(r'"[^"]*"', mkd.group(1))
        cpm = re.search(r'(?:^|[;&|{(]\s*)cp\s+"[^"]*"\s+("[^"]*")', l1)
        if cpm:
            tg.append(cpm.group(1))
        for tgt in tg:
            if not re.match(r'"?\$(TOP|WK|DD|W)\b|"?\$\{?WK|"\$1"|/dev/null', tgt):
                gate("login line %d writes outside the top: %s" % (n, line.strip()[:100]))
    if not re.search(r'^\[ -e "\$TOP" \] \|\| \[ -L "\$TOP" \] && \{ echo "STOP \$TOP exists"; exit 2; \}$', login, re.M) \
            or 'mkdir -m 0700 "$TOP" ||' not in login or "\numask 077\n" not in login:
        gate("login does not refuse an existing top and create it exclusively 0700 under umask 077")
    # step t, sender side: reads only under TOP, sends exactly the files SHA256SUMS lists (properties, then probes)
    scode = code_lines(snd)
    cl = [l.strip() for n, l, u in scode]
    tar_l = [l for l in cl if re.match(r"tar\s", l)]
    print("2. send: tar lines %r" % tar_l)
    if tar_l != ['tar -cf - --format=pax RECEIPT.json SHA256SUMS "${files[@]}"']:
        gate("send_stage0.sh's stream is not exactly `tar -cf - --format=pax RECEIPT.json SHA256SUMS \"${files[@]}\"`")
    s_need = [
        ("TAR_OPTIONS cleared, a failed unset STOPs", 'unset TAR_OPTIONS 2>/dev/null || { echo "STOP TAR_OPTIONS cannot be unset (readonly)" >&2; exit 2; }'),
        ("no \\u escape in the receipt (grep -F, rc must be 1)", "grep -q -F '\\u' \"$TOP/RECEIPT.json\"; rc=$?\n"
         '[ "$rc" -eq 1 ] || { echo "STOP the receipt holds a \\\\u escape (grep rc $rc)" >&2; exit 2; }'),
        ("SHA256SUMS read once", 'sums=$(cat SHA256SUMS) || { echo "STOP cannot read SHA256SUMS" >&2; exit 2; }'),
        ("cd TOP first", 'cd "$TOP" || { echo "STOP cd $TOP" >&2; exit 2; }'),
        ("physical TOP", 'PTOP=$(pwd -P) || { echo "STOP pwd" >&2; exit 2; }'),
        ("an empty SHA256SUMS only as 0 bytes under PARTIAL (read 3)",
         'if [ -z "$sums" ]; then\n  [ ! -s SHA256SUMS ] || { echo "STOP SHA256SUMS holds only blank lines" >&2; exit 2; }\n'
         """  grep -q -x -E ' "verdict": "PARTIAL",?' RECEIPT.json || { echo "STOP SHA256SUMS is empty and the receipt is not PARTIAL" >&2; exit 2; }\nelse\n"""),
        ("rows (from $sums): 64 hex, ($G1|$G2)/, no dot-led component",
         "printf '%s\\n' \"$sums\" | grep -q -v -x -E \"[0-9a-f]{64}  ($G1|$G2)/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*(/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*)*\"; rc=$?"),
        ("groups per mode: send s0,a3 at TOP; send2 rpd,rb at TOP2",
         'case "$1" in\n  send) G1=s0; G2=a3 ;;\n  send2) TOP=$TOP2; G1=rpd; G2=rb ;;\n  *) echo "STOP usage: send | send2" >&2; exit 2 ;;\nesac\n'),
        ("one argument", '[ "$#" -eq 1 ] || { echo "STOP usage: send | send2" >&2; exit 2; }'),
        ("malformed row refuses", '[ "$rc" -eq 1 ] || { echo "STOP SHA256SUMS has a malformed row (grep rc $rc)" >&2; exit 2; }'),
        ("the list is the same $sums's paths", 'list=$(printf \'%s\\n\' "$sums" | cut -c67-) || { echo "STOP cut" >&2; exit 2; }'),
        ("each a regular file, not a link", '[ -f "$f" ] && [ ! -L "$f" ] || { echo "STOP $f is not a regular file, or is a link" >&2; exit 2; }'),
        ("no linked dir on its path", '[ "$(cd "${f%/*}" && pwd -P)" = "$PTOP/${f%/*}" ] || { echo "STOP a link on the path of $f" >&2; exit 2; }'),
        ("files only from the list", 'files+=("$f")'),
        ("one verdict line", '[ "$rc" -eq 0 ] && [ "$nv" = 1 ] || { echo "STOP the receipt has $nv \\"verdict\\" lines, not 1 (grep rc $rc)" >&2; exit 2; }'),
        ("PASS/PARTIAL receipt", """grep -q -x -E ' "verdict": "(PASS|PARTIAL)",?' "$TOP/RECEIPT.json" ||"""),
        ("top-level links refused", '[ -e "$TOP/$f" ] && [ ! -L "$TOP/$f" ] ||'),
    ]
    sc = ctext(snd)
    for what, s_ in s_need:
        if sc.count(s_) != 1:
            gate("send_stage0.sh lacks: %s (%d x %r)" % (what, sc.count(s_), s_[:60]))
    order = [sc.find(x) for x in ("unset TAR_OPTIONS", 'cd "$TOP" ||', "sums=$(cat SHA256SUMS)", "list=$(printf '%s\\n' \"$sums\" | cut -c67-)", "tar -cf -")]
    if not (0 < order[0] < order[1] < order[2] < order[3] < order[4]):
        gate("send_stage0.sh: TAR_OPTIONS cleared, cd TOP, SHA256SUMS read, the list, then tar: not in that order")
    sums_reads = [l for l in cl if "SHA256SUMS" in l and not l.startswith(("echo", "[ -n", "[ \"$rc\"", "#"))]
    print("2. send: code lines naming SHA256SUMS %r" % sums_reads)
    if sums_reads != ['for f in RECEIPT.json SHA256SUMS "$G1" "$G2"; do', 'sums=$(cat SHA256SUMS) || { echo "STOP cannot read SHA256SUMS" >&2; exit 2; }',
                      '[ ! -s SHA256SUMS ] || { echo "STOP SHA256SUMS holds only blank lines" >&2; exit 2; }',
                      """grep -q -x -E ' "verdict": "PARTIAL",?' RECEIPT.json || { echo "STOP SHA256SUMS is empty and the receipt is not PARTIAL" >&2; exit 2; }""",
                      'tar -cf - --format=pax RECEIPT.json SHA256SUMS "${files[@]}"']:
        gate("send_stage0.sh reads SHA256SUMS other than once into $sums (validation and list must use that copy)")
    if len([l for l in cl if re.search(r'files\+=|files=\(', l)]) != 2:
        gate("send_stage0.sh: the files array is filled other than from the SHA256SUMS loop")
    for n, line, u in scode:
        if "..." not in line and ".." in line or (line.strip().startswith("tar ") and re.search(r"(^|\s)(-C|-T|--files-from|--absolute-names|--dereference|-h|-P|-L)(\s|$)", line)) \
                or (re.search(r"(?<![A-Za-z0-9_.+$}-])/(?!dev/(null|stdin|stdout|stderr)(?![A-Za-z0-9_.+/-]))[A-Za-z0-9_.+-]", line)
                    and line not in ("TOP=" + TOP, "TOP2=" + TOP2)):
            gate("send_stage0.sh:%d may read outside TOP (absolute path, '..' or a tar path option): %s" % (n, line.strip()[:100]))
    # ------------------------------------------------------------------ 3. HPSS verbs
    print("== 3. HPSS verbs")
    for p, t in ((CON, con), (LOG, login), (FET, fet), (SBA, sba), (SND, snd)):
        for n, line, u in code_lines(t):
            if re.search(r"\bhtar\b", u):
                gate("%s:%d runs htar: %s" % (p.rsplit("/", 1)[1], n, line.strip()[:100]))
            if re.search(r"\bhsi\b", u) and not (p == SBA and line.strip() in (
                    'HSI=$(command -v hsi) || stop "no hsi on this node"',
                    '"$PY" -I -B -u "$WK/stage_tape.py" --table "$W/$TS" --groups "$GROUPS_ARG" --dest-top "$TOP" --hsi "$HSI"')):
                gate("%s:%d names hsi outside the job's lookup: %s" % (p.rsplit("/", 1)[1], n, line.strip()[:100]))
    if re.search(r"subprocess|os\.system|\bhsi\b|htar", rcv):
        gate("recv_stage0.py runs a subprocess or names hsi/htar")
    docs = set()
    for nd in ast.walk(stree):
        if isinstance(nd, (ast.Module, ast.FunctionDef, ast.ClassDef)) and ast.get_docstring(nd, clean=False):
            docs.add(id(nd.body[0].value))
    calls = []
    for nd in ast.walk(stree):
        if isinstance(nd, ast.Call):
            fn = ast.unparse(nd.func)
            if fn.startswith(("subprocess.", "os.system", "os.popen", "os.exec", "os.spawn", "pty.", "shutil.")):
                calls.append((nd.lineno, fn, nd))
        if isinstance(nd, ast.Constant) and isinstance(nd.value, str) and id(nd) not in docs and "htar" in nd.value:
            gate("stage_tape.py:%d has a string naming htar outside a docstring" % nd.lineno)
    if not re.search(r"^import subprocess$", stg, re.M) or re.search(r"^(from|import) (pty|shlex|sh)\b", stg, re.M):
        gate("stage_tape.py imports differ from the expected (subprocess only)")
    print("3. stage_tape subprocess-like calls: %s" % [(l, f) for l, f, _ in calls])
    if len(calls) != 1 or calls[0][1] != "subprocess.Popen":
        gate("stage_tape.py does not make exactly ONE subprocess call (Popen): %r" % [(l, f) for l, f, _ in calls])
    else:
        nd = calls[0][2]
        a0 = ast.unparse(nd.args[0]) if nd.args else ""
        kw = {k.arg: ast.unparse(k.value) for k in nd.keywords}
        print("3. Popen %s %s" % (a0, kw))
        if a0 != "[hsi, '-q', f\"get - : {src['hpss']}\"]" or kw.get("stdin") != "subprocess.DEVNULL" or "shell" in kw \
                or len(nd.args) != 1:
            gate("the stager's hsi call is not [hsi, '-q', \"get - : <hpss tar>\"] with stdin null and no shell")
        hsi_once(stree, nd)
    if 'TAR_PATH = re.compile(r"(/[A-Za-z0-9_.+-]+)+\\.tar")' not in stg:
        gate("stage_tape.py TAR_PATH is not (/[A-Za-z0-9_.+-]+)+\\.tar")
    if 'COMPONENT = re.compile(r"[A-Za-z0-9_.+-]+")' not in stg or 'COMPONENT = re.compile(r"[A-Za-z0-9_.+-]+")' not in rcv:
        gate("stage_tape.py / recv_stage0.py COMPONENT is not [A-Za-z0-9_.+-]+")
    if src["hpss"] != HPSS_TAR or not re.fullmatch(r"(/[A-Za-z0-9_+-]+)+\.tar", HPSS_TAR):
        gate("s0 tar path is not %s" % HPSS_TAR)
    if not re.search(r'^\s*hsi -q "get - : \$TARP"', text(PRECEDENT), re.M):
        gate("the precedent form hsi -q \"get - : $TARP\" is not in copy-20261209/ensemble_hpss.sh")
    # ------------------------------------------------------------------ 4. fail-closed points
    print("== 4. stager, receiver: fail-closed points and probes")
    need_s = [
        ("table hashed and parsed from the same bytes", "raw = fh.read()", 1),
        ("table digest compared", "hashlib.sha256(raw).hexdigest() != digest", 1),
        ("partials O_EXCL|O_NOFOLLOW", "fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)", 2),
        ("a listed link refuses", 'raise Refused(f"{group}: listed member {info.name!r} is a link (type {info.type!r})")', 1),
        ("unlisted links counted", "links_skipped += 1", 1),
        ("special member refuses", "if not (info.isfile() or info.isdir()):", 1),
        ("listed member twice refuses", "if info.name in seen:", 1),
        ("hsi rc refuses", 'raise Refused(f"{group}: hsi exited {rc}")', 1),
        ("stream bytes/md5/sha checked", 'if (reader.n, stream["md5"], stream["sha256"]) != (src["bytes"], src["md5"], src["sha256"]):', 1),
        ("source sha256 required", 'HEX64.fullmatch(str(src.get("sha256")))', 1),
        ("missing listed member refuses", "missing = sorted(set(want) - set(seen))", 1),
        ("re-read bound to the inode", 'if os.fstat(f.fileno())[1:3] != s["ident"]:', 1),
        ("s0 sha written+re-read", 'if s["sha256"] != m["sha256"] or h.hexdigest() != m["sha256"] \\', 1),
        ("partials re-read O_RDONLY|O_NOFOLLOW", 'return os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb")', 1),
        ("a3 opened by the walk", 'src = open_a3(m["member"])', 1),
        ("walk: a link (ELOOP/ENOTDIR) unstages as BAD, before UNREADABLE",
         '            except OSError as exc:\n                if exc.errno in (errno.ELOOP, errno.ENOTDIR):\n'
         '                    raise Refused(f"BAD: a link on its path below {A3_ROOT}: {exc}") from None\n'
         '                raise Refused(f"UNREADABLE: {exc}") from None\n', 1),
        ("walk: missing unstages", '            except FileNotFoundError:\n                raise Refused("MISSING: not on pscratch") from None\n', 1),
        ("walk: under A3_ROOT", 'if not path.startswith(A3_ROOT):', 1),
        ("walk: start at A3_ROOT by open_root's walk from /", "cur = open_root()", 1),
        ("walk: a hard link refused from its lstat, before the open", 'if stat.S_ISREG(pre.st_mode) and pre.st_nlink != 1:', 1),
        ("walk: the opened file is that inode, one name", 'if (post.st_ino, post.st_dev) != (pre.st_ino, pre.st_dev) or (stat.S_ISREG(post.st_mode) and post.st_nlink != 1):', 1),
        ("walk: each dir O_RDONLY|O_DIRECTORY|O_NOFOLLOW at its parent's fd", "nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=cur)", 1),
        ("walk: the file O_NONBLOCK|O_RDONLY|O_NOFOLLOW at its dir's fd", "fd = os.open(parts[-1], os.O_NONBLOCK | os.O_RDONLY | os.O_NOFOLLOW, dir_fd=cur)", 1),
        ("walk: components from the member path below A3_ROOT", 'parts = path[len(A3_ROOT):].split("/")', 1),
        ("a3: any OSError unstages", "except (Refused, OSError) as exc:", 1),
        ("pinned: regular of its size", 'if pinned and (not stat.S_ISREG(st_.st_mode) or st_.st_size != m["bytes"]):', 1),
        ("pinned: sha written+re-read+size", 'if pinned and (h.hexdigest() != m["sha256"] or r.hexdigest() != m["sha256"] or n != m["bytes"]):', 1),
        ("pinned = a sha256 in the table", 'pinned = m["sha256"] is not None', 1),
        ("a3/rpd/rb under its group's dir", 'gdir = A3_DIR if g == "a3" else PS_DIRS[g]', 1),
        ("... checked", 'if not (isinstance(m["member"], str) and m["member"].startswith(gdir)):', 1),
        ("run 2: exact names (NAMES, fullmatch below the group's dir)", 'if g in NAMES and not re.fullmatch(re.escape(gdir) + NAMES[g], m["member"]):', 1),
        ("run 2: RPD_DIR", 'RPD_DIR = "/pscratch/sd/j/josephrb/fd-rpd-20261103/"', 1),
        ("run 2: RB_DIR", 'RB_DIR = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/boot_nd_5d/"', 1),
        ("run 2: PS_DIRS", 'PS_DIRS = {"rpd": RPD_DIR, "rb": RB_DIR}', 1),
        ("run 2: the playlists fixed in code", 'PLAYLISTS = "(1A|1B|1C|1D|1E|1F|1G|1L|1M|1N|1O|1P)"', 1),
        ("run 2: NAMES rpd", 'NAMES = {\n    "rpd": rf"(dumps/lat_{PLAYLISTS}\\.npz|truth/truth_{PLAYLISTS}\\.npz"\n'
         '           rf"|unf/(?P<x>{PLAYLISTS})/rpd_(?P=x)_b(-|[0-9]{{4}})_j-\\.npz)",\n', 1),
        ("run 2: NAMES rb", '    "rb": r"res_boot_([1-9][0-9]?|100)\\.npz",\n}\n', 1),
        ("run 2: unpinned only in rb, rpd", 'UNPINNED_GROUPS = ("rb", "rpd")', 1),
        ("run 2: MAX_UNPINNED_FILE 64 MiB", "MAX_UNPINNED_FILE = 67108864", 1),
        ("run 2: UNPINNED_BUDGET 2 GiB", "UNPINNED_BUDGET = 2147483648", 1),
        ("run 2: unpinned regular, at most 64 MiB", 'if not stat.S_ISREG(st_.st_mode) or st_.st_size > MAX_UNPINNED_FILE:', 1),
        ("run 2: unpinned within the budget left", 'if st_.st_size > budget["left"]:', 1),
        ("run 2: no byte past fstat's size, checked before the write", 'if n + len(block) > limit:', 1),
        ("run 2: the schema -> groups map", 'RUNS = {"stage0fetch/1": GROUPS, "stage0fetch-run2/1": ("rb", "rpd")}', 1),
        ("a3 dir constant", 'A3_DIR = "%s"' % A3_DIR, 1),
        ("A3_ROOT is exactly /pscratch/sd/j/josephrb/", 'A3_ROOT = "/pscratch/sd/j/josephrb/"', 1),
        ("a3_dir_real recorded", '"unstaged": unstaged, "a3_dir_real": os.path.realpath(A3_DIR)}', 1),
        ("logs-stage exclusive", "os.mkdir(logdir, 0o755)", 1),
        ("umask 077", "os.umask(0o077)", 1),
        ("groups exactly the table schema's", "if sorted(groups) != sorted(run):", 1),
        ("... from RUNS", 'run = RUNS[table["schema"]]', 1),
        ("GROUPS", 'GROUPS = ("a3", "s0")', 1),
        ("promotion link refuses an existing name", "os.link(part, final, follow_symlinks=False)", 1),
        ("rollback on STOP", 'receipt.update(verdict="STOP", reason=str(exc), cleanup_errors=errors, end=utc())', 1),
        ("dest_top must be the table's", 'if top != table["dest_top"]:', 1),
        ("no .tape component rule", 'if ".tape" in str(path).split("/"):', 1),
        ("PARTIAL only on a3 unstaged", 'receipt.update(verdict="PARTIAL" if unstaged else "PASS"', 1),
    ]
    stc = pycode(stg)
    for what, s_, k in need_s:
        if stc.count(s_) != k:
            gate("stage_tape.py: %s (%d x, want %d: %r)" % (what, stc.count(s_), k, s_[:60]))
    promo_order(stree)
    s0_order(stree)
    need_r = [
        ("table digest compared", "hashlib.sha256(raw).hexdigest() != digest", 1),
        ("schema -> groups: stage0fetch/1 s0,a3; stage0fetch-run2/1 rpd,rb", 'RUNS = {"stage0fetch/1": ("s0", "a3"), "stage0fetch-run2/1": ("rpd", "rb")}', 1),
        ("the table's groups are its schema's", 'groups = RUNS.get(table.get("schema"))\n    if groups is None or set(table.get("groups", {})) != set(groups):', 1),
        ("safe relative names", 'return not name.startswith("/") and all(COMPONENT.fullmatch(c) and c not in (".", "..") for c in parts)', 1),
        ("a link or special entry refuses", "if not info.isfile():", 1),
        ("only table dests", "if name not in pins:", 1),
        ("a dest twice refuses", 'if name in got or any(b["dest"] == name for b in bad):', 1),
        ("written O_EXCL|O_NOFOLLOW as .partial at the dir fd", 'fd = os.open(base + ".partial", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600,\n                             dir_fd=dfd)', 1),
        ("linked to its final name only at its pin, at the dir fd", 'os.link(base + ".partial", base, src_dir_fd=dfd, dst_dir_fd=dfd, follow_symlinks=False)', 1),
        ("0444 by fchmod, only at its pin", "                    if ok:\n                        os.fchmod(fh.fileno(), 0o444)\n", 1),
        ("a bad file set aside .REFUSED at the dir fd", 'os.link(base + ".partial", base + ".REFUSED", src_dir_fd=dfd, dst_dir_fd=dfd,', 1),
        ("dest opened once O_DIRECTORY|O_NOFOLLOW", "        fd = os.open(d, DIRFLAGS)\n", 1),
        ("DIRFLAGS", "DIRFLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW", 1),
        ("dest checks on the fd", "    st_ = os.fstat(fd)\n", 1),
        ("check_dest returns the fd", "        raise Refused(f\"{d} is not empty\")\n    return fd\n", 1),
        ("exactly the table's dests given", "if sorted(g for g, d in given.items() if d is not None) != sorted(groups):", 1),
        ("both dests checked into fds", 'fds = {g: check_dest(dests[g]) for g in groups}', 1),
        ("one dir fd per subdirectory, from the dest fd", "dfd = make_dirs(fds[g], os.path.dirname(rel))", 1),
        ("subdirs made at the parent's fd", "os.mkdir(part, 0o700, dir_fd=cur)", 1),
        ("subdirs opened O_DIRECTORY|O_NOFOLLOW at the parent's fd", "nxt = os.open(part, DIRFLAGS, dir_fd=cur)", 1),
        ("dest is its own physical path", "if not os.path.isabs(d) or os.path.realpath(d) != d:", 1),
        ("dest parent ours, no group/other access", "if not stat.S_ISDIR(pst.st_mode) or pst.st_uid != os.getuid() or pst.st_mode & 0o077:", 1),
        ("SHA256SUMS required", 'if "RECEIPT.json" not in remote or "SHA256SUMS" not in remote:', 1),
        ("SHA256SUMS == the received set", 'if rows != {(d, x["sha256"]) for d, x in got.items()}:', 1),
        ("SHA256SUMS checked", 'check_sums(remote["SHA256SUMS"], got)', 1),
        ("a cut stream keeps its record", 'rec["incomplete"] = state["incomplete"]', 1),
        ("table dests never .partial/.REFUSED", 'or d.endswith((".partial", ".REFUSED")):', 1),
        ("small files O_EXCL|O_NOFOLLOW", "fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)", 1),
        ("digest+size gate", "                    ok = (h.hexdigest(), n) == (want, nbytes)\n", 1),
        ("linked only when ok", "                if ok:\n                    os.link(base + \".partial\", base, ", 1),
        ("dest a plain dir of ours w/o g/o write", "if not stat.S_ISDIR(st_.st_mode) or st_.st_uid != os.getuid() or st_.st_mode & 0o022:", 1),
        ("dest empty (listed through its fd)", "if os.listdir(fd):", 1),
        ("s0 strict", 'STRICT = ("s0",)', 1),
        ("s0 complete, nothing bad", 'strict_missing = sum(len(miss[g]) for g in groups if g in STRICT)\n        if strict_missing or bad:', 1),
        ("each loose group's missing == the stager's unstaged", "for g in loose:\n            if miss[g] != unstaged[g]:", 1),
        ("the stager's verdict matches", 'if r.get("verdict") != ("PARTIAL" if flat else "PASS"):', 1),
        ("exit 0 only on PASS/PARTIAL", 'return 0 if rec["verdict"] in ("PASS", "PARTIAL") else 2', 1),
        ("umask 077", "os.umask(0o077)", 1),
    ]
    rcc = pycode(rcv)
    for what, s_, k in need_r:
        if rcc.count(s_) != k:
            gate("recv_stage0.py: %s (%d x, want %d: %r)" % (what, rcc.count(s_), k, s_[:60]))
    rtree = ast.parse(rcv)
    ropen = sorted(ast.unparse(nd) for nd in ast.walk(rtree) if isinstance(nd, ast.Call)
                   and ast.unparse(nd.func) in ("open", "os.open", "io.open", "os.mkdir", "os.link", "os.unlink", "os.rename",
                                                "os.replace", "os.chmod", "os.symlink", "shutil.copy", "shutil.move"))
    print("4. recv fs calls: %s" % ropen)
    want_ro = sorted(["open(path, 'rb')", "os.open(d, DIRFLAGS)", "os.mkdir(part, 448, dir_fd=cur)", "os.open(part, DIRFLAGS, dir_fd=cur)",
                      "os.open(base + '.partial', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 384, dir_fd=dfd)",
                      "os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 420)",
                      "os.link(base + '.partial', base, src_dir_fd=dfd, dst_dir_fd=dfd, follow_symlinks=False)",
                      "os.link(base + '.partial', base + '.REFUSED', src_dir_fd=dfd, dst_dir_fd=dfd, follow_symlinks=False)",
                      "os.unlink(base + '.partial', dir_fd=dfd)", "os.unlink(base + '.partial', dir_fd=dfd)"])
    if ropen != want_ro:
        gate("recv_stage0.py's filesystem calls are not exactly the expected set: %r" % ropen)
    # every dest write goes through a dir fd; the dest paths are kept for the record only
    rfs = [nd for nd in ast.walk(rtree) if isinstance(nd, ast.Call) and re.match(r"(os\.(?!path\.join$|path\.dirname$|path\.basename$)|open$|io\.|shutil\.)", ast.unparse(nd.func))]
    by_path = sorted(ast.unparse(nd)[:80] for nd in rfs if re.search(r"\b(final|dests)\b", " ".join(ast.unparse(a_) for a_ in nd.args)))
    fns_ = {nd.name: nd for nd in ast.walk(rtree) if isinstance(nd, ast.FunctionDef)}
    no_dirfd = sorted(ast.unparse(nd)[:80] for f_ in ("receive", "make_dirs", "exists_at") for nd in ast.walk(fns_.get(f_, ast.Module(body=[], type_ignores=[])))
                      if isinstance(nd, ast.Call) and ast.unparse(nd.func) in ("os.open", "os.mkdir", "os.link", "os.unlink", "os.stat", "os.rename", "os.chmod", "os.replace")
                      and not {k.arg for k in nd.keywords} & {"dir_fd", "src_dir_fd", "dst_dir_fd"})
    d_uses = sorted(ast.unparse(nd)[:80] for nd in ast.walk(fns_.get("check_dest", ast.Module(body=[], type_ignores=[]))) if isinstance(nd, ast.Call)
                    and re.match(r"os\.", ast.unparse(nd.func)) and any(re.search(r"\bd\b", ast.unparse(a_)) for a_ in nd.args))
    print("4. recv: fs calls on a dest path %d; dest writes without a dir fd %d; check_dest's path calls %s" % (len(by_path), len(no_dirfd), d_uses))
    if by_path or no_dirfd or d_uses != sorted(["os.path.isabs(d)", "os.path.realpath(d)", "os.lstat(os.path.dirname(d))", "os.path.dirname(d)", "os.open(d, DIRFLAGS)"]):
        gate("recv_stage0.py: a destination write not through a dir fd, or a call on a dest path beyond check_dest's: %r %r %r" % (by_path, no_dirfd, d_uses))
    cdf = [nd for nd in ast.walk(rtree) if isinstance(nd, ast.FunctionDef) and nd.name == "check_dest"]
    cdb = [ast.unparse(x) for x in cdf[0].body] if len(cdf) == 1 else []
    def at_(pred):
        ix = [i for i, x in enumerate(cdb) if pred(x)]
        return ix[0] if len(ix) == 1 else -1
    i_phys = at_(lambda x: x.startswith("if not os.path.isabs(d) or os.path.realpath(d) != d:"))
    i_pst = at_(lambda x: x == "pst = os.lstat(os.path.dirname(d))")
    i_pchk = at_(lambda x: x.startswith("if not stat.S_ISDIR(pst.st_mode) or pst.st_uid != os.getuid() or pst.st_mode & 63:"))
    i_open = at_(lambda x: "os.open(d, DIRFLAGS)" in x)
    print("4. recv check_dest statement order (AST): physical %d, parent lstat %d, parent check %d, open %d" % (i_phys, i_pst, i_pchk, i_open))
    if not (0 <= i_phys < i_pst < i_pchk < i_open) or sum("os.open(d, DIRFLAGS)" in x for x in cdb) != 1:
        gate("recv_stage0.py: check_dest does not check the physical path and the parent before it opens the dest (AST order)")
    global LOGIN_BYTES, BLOB_ALL
    LOGIN_BYTES = blob[LOG]
    BLOB_ALL = blob
    probes(blob[STG], blob[RCV], blob[SND], con)
    # ------------------------------------------------------------------ 5. registration line
    print("== 5. registration (id|name line)")
    lines = login.splitlines()
    for l_ in ('scontrol release "$id" || stop "release $id (cancelled; the lock stays, naming job $id)"', 'echo "end=$(date -u +%FT%TZ)"',
               'scontrol show job -o "$id" || echo "scontrol show job -o $id failed (rc $?): register needs a line naming $id and $J"'):
        if lines.count(l_) != 1:
            gate("login: the release / scontrol -o / end lines are not as stated (%d x %r; want once)" % (lines.count(l_), l_[:40]))
    try:
        i_rel = lines.index('scontrol release "$id" || stop "release $id (cancelled; the lock stays, naming job $id)"')
        i_o = lines.index('scontrol show job -o "$id" || echo "scontrol show job -o $id failed (rc $?): register needs a line naming $id and $J"')
        i_end = lines.index('echo "end=$(date -u +%FT%TZ)"', i_rel)
    except ValueError as e:
        gate("login: the release / scontrol -o / end lines are not as stated (%s)" % e)
        i_rel = i_o = i_end = -1
    if i_rel >= 0:
        bu = [u for n, l, u in code_lines("\n".join(lines[i_rel + 1:i_end]))]
        if not (i_rel < i_o < i_end) or any(re.search(r"(^|[;|&{]\s*)(exit|stop|return)\b", u) for u in bu):
            gate("login: the -o line is not reached unconditionally after the release")
        print("5. after the release: %r" % [l for l in lines[i_rel + 1:i_end] if l.strip() and not l.strip().startswith("#")])
    rel = open(RELEASE).read()
    m_awk = re.search(r"awk -v i=\"\$id\" -v n=\"\$nm\" '\n(.*?)' \|\| die", rel, re.S)
    if len(re.findall(r"awk -v i=\"\$id\" -v n=\"\$nm\" '\n(.*?)' \|\| die", rel, re.S)) != 1:
        gate("PROBE-REWRITE release: the register awk program is not found exactly once")
    elif not m_awk:
        gate("the installed release script's register match was not found")
    else:
        prog = m_awk.group(1)
        fake = "63099999"
        cases = {"scontrol -o record": "JobId=%s JobName=%s UserId=josephrb(1) GroupId=x JobState=PENDING Reason=None" % (fake, J),
                 "the failure echo": "scontrol show job -o %s failed (rc 1): register needs a line naming %s and %s" % (fake, fake, J)}
        for k, line in cases.items():
            r = subprocess.run(["/usr/bin/awk", "-v", "i=" + fake, "-v", "n=" + J, prog], input=line + "\n",
                               capture_output=True, text=True)
            print("5. release match on %s: rc %d" % (k, r.returncode))
            if r.returncode != 0:
                gate("the release's register match refuses the %s" % k)
        r = subprocess.run(["/usr/bin/awk", "-v", "i=" + fake, "-v", "n=" + J, prog],
                           input="SUBMITTED mode=submit job=%s_0 %sx\n" % (fake, J), capture_output=True, text=True)
        if r.returncode == 0:
            gate("the release's register match accepts a non-word-bounded line (control case)")
    if not re.fullmatch(FAM_RE, J):
        gate("family %s does not match %s" % (J, FAM_RE))
    # ------------------------------------------------------------------ 6. L08 / L07
    print("== 6. L08: plain opens vs atime guards (own and live jobs)")
    own = []
    for p, t in ((STG, stg), (SBA, sba), (LOG, login), (CON, con), (FET, fet), (SND, snd), (RCV, rcv)):
        for n, l in enumerate(t.splitlines(), 1):
            if ATIME_TOK.search(l):
                own.append("%s:%d %s" % (p.rsplit("/", 1)[1], n, l.strip()[:90]))
    print("6. atime tokens in the job's code: %d" % len(own))
    for o in own:
        gate("L08 BLOCKER candidate: an atime guard token in the job's own code (overlap with plain opens): %s" % o)
    opens = sorted((nd.lineno, ast.unparse(nd)) for nd in ast.walk(stree) if isinstance(nd, ast.Call)
                   and ast.unparse(nd.func) in ("open", "os.open", "io.open"))
    for l, s_ in opens:
        print("6. stage_tape open at %d: %s" % (l, s_[:110]))
    if [s_ for l, s_ in opens if "parts[-1]" in s_] != ["os.open(parts[-1], os.O_NONBLOCK | os.O_RDONLY | os.O_NOFOLLOW, dir_fd=cur)"]:
        gate("the a3 file opener is not exactly os.open(parts[-1], os.O_NONBLOCK | os.O_RDONLY | os.O_NOFOLLOW, dir_fd=cur)")
    print("6. a3 originals opened PLAIN (O_NONBLOCK|O_RDONLY|O_NOFOLLOW at the walk's dir fd, no O_NOATIME): 103 files under %s (director: allowed)" % A3_DIR)
    # L07/L08 vs the live jobs: their bound code + configs at their commits
    fj = [l.split("\t") for l in open(FENCED).read().splitlines() if l.strip()] if SNAP is None else SNAP["fj"]
    term = set(re.findall(r"^\S+\tTERMINAL\t\S+\t(\d+):", open(LEDGER).read(), re.M)) if SNAP is None else SNAP["term"]
    live_ids = [(f[0], f[1]) for f in fj if f[0] not in term]
    print("6. live jobs (%s): %s" % ("fenced-jobs.tsv minus TERMINAL ledger rows" if SNAP is None else
                                     "jobs-snapshot %s captured %s" % (SNAP["sha"][:16], SNAP["captured"]), live_ids))
    known = {x[0]: x for x in LIVE_MAP}
    LIVE = []
    for jid, fam in live_ids:
        fm = [x for x in LIVE_FAM if x[0] == fam]
        if jid in known and known[jid][1] == fam:
            LIVE.append(known[jid])
        elif len(fm) == 1 and re.fullmatch(r"\d+", jid) and int(jid) > fm[0][3]:
            LIVE.append((jid, fam, fm[0][1], fm[0][2]))     # a family map: any id above the floor (Slurm ids only grow)
        else:
            gate("live job %s (%s) has no code map in this fence: map what it reads before a real run" % (jid, fam))
    for job, fam, commit, anchor in LIVE:
        files = []
        if fam == "enspilotps_repeat":
            lp = git("show", "%s:%s" % (commit, anchor)).decode()
            files = [anchor] + re.findall(r"^[0-9a-f]{64}  (\S+)$", lp.split("cat > \"$1\" <<'SUMS'", 1)[-1].split("\nSUMS\n", 1)[0], re.M)
        elif fam == "eav139_order3":
            files = ["%s/%s" % (O3_DIR, x) for x in ("eav139_order3.sbatch", "eav139_order3_build.py", "inputs.json")] + O3_CODE \
                + ["%s:3d-unfolding/genie/nuwro_to_flat_5d.C" % O3_135]
        elif fam == "eav139_u1b":
            cfgs = ["%s/config-ub-lane%d.json" % (UB_DIR, k) for k in range(8)]
            files = cfgs + ["%s/%s" % (UB_DIR, x) for x in ("eavail139_u1_job.py", "eavail139_bkg_rebind.py",
                                                         "eavail139_u1.sbatch.template", "eavail139_u1_connect_ub.sh")]
            for cfgp in cfgs:
                cfg = json.loads(git("show", "%s:%s" % (commit, cfgp)))
                hp = cfg.get("hist_pins", {})
                for k in cfg["code"]:
                    if not k.startswith(UB_ROOT + "/deploy"):
                        gate("live %s: code entry %s is not under %s/deploy*" % (job, k, UB_ROOT))
                        continue
                    tree_, rel = k[len(UB_ROOT) + 1:].split("/", 1)
                    if tree_ == "deploy":
                        files.append(rel)
                    elif UB_ROOT + "/" + tree_ in hp and re.fullmatch(r"[0-9a-f]{40}", hp[UB_ROOT + "/" + tree_]):
                        files.append("%s:%s" % (hp[UB_ROOT + "/" + tree_], rel))   # a hist tree: the file at its pin
                    else:
                        gate("live %s: code entry %s has no 40-hex hist pin" % (job, k))
            files = sorted(set(files))
        else:
            files = list(EAV_CFG)
            for cfgp in EAV_CFG:
                cfg = json.loads(git("show", "%s:%s" % (commit, cfgp)))
                files += [k.split("/deploy/", 1)[1] for k in cfg["code"] if "/deploy/" in k]
            files = sorted(set(files))
        tok_hits, lit_hits, texts = [], [], {}
        for f in files:
            try:
                t = git("show", f if re.match(r"[0-9a-f]{40}:", f) else "%s:%s" % (commit, f)).decode("utf-8", "replace")
            except subprocess.CalledProcessError:
                gate("live %s: cannot read %s at %s" % (job, f, commit[:8]))
                continue
            texts[f] = t
            for n, l in enumerate(t.splitlines(), 1):
                if LIVE_TOK.search(l):
                    if (job, f) in LIVE_EXEMPT and exempt_ok(job, f, n, t, texts, files, commit):
                        print("6. live %s: %s:%d is the reviewed non-read (%s)" % (job, f.rsplit("/", 1)[1], n, LIVE_EXEMPT[(job, f)]))
                        continue
                    tok_hits.append("%s:%d" % (f.rsplit("/", 1)[1], n))
            for x in lit.findall(t):
                x = re.sub(r"[$%{].*$", "", x).rstrip("/")
                if x.count("/") <= P.count("/"):
                    continue                                   # pscratch_root and its ancestors: no per-file guard
                if fam == "eav139_order3" and x == P + "/MINERvA-OmniFold" and o3_repo_ok(f, t, texts.get(O3_DIR + "/eav139_order3_build.py")):
                    print("6. live %s: %s names %s only as REPO -> genie/baseline_flux/mat_lib/gibuu defaults, rebound to the job root by the driver (reviewed non-read of rb)"
                          % (job, f.rsplit("/", 1)[1], x))
                    continue
                if fam == "eav139_u1b" and x == P + "/MINERvA-OmniFold" and data_root_ok(f, t):
                    print("6. live %s: %s names %s only as _DATA_ROOT -> _DATA_2D/baseline_flux argparse defaults (reviewed non-read of rb)"
                          % (job, f.rsplit("/", 1)[1], x))
                    continue
                for y in [TOP, TOP2] + [m["member"] for m in am] + [m["member"] for m in T2M]:
                    if under(x, y) or under(y, x):
                        lit_hits.append("%s vs %s" % (x, y))
        bkg_hits = ["%s:%d" % (f.rsplit("/", 1)[1], n) for f, t in texts.items() for n, l in enumerate(t.splitlines(), 1)
                    if re.search(r"s5c-20260924/runs/p2|bkg_dump|s5c-20260924(/runs)?(?![A-Za-z0-9_/.-])", l)]
        print("6. live %s %s @%s: %d files; tokens %d; path overlaps %d; s5c p2 / bkg_dump lines %d" % (
            job, fam, commit[:8], len(files), len(tok_hits), len(lit_hits), len(bkg_hits)))
        # a live job that names bkg_dump.npz shares nothing with this job while the BKG ITEM holds (this job never
        # names, opens or stats the pscratch original: its bytes come from the HPSS tar only); a config that lists it
        # only under "protected" refuses it. Any other mention is a NOTE; with the BKG ITEM broken it is a gate.
        prot_only = set()
        if fam == "eav139_b3p":
            for cfgp in EAV_CFG:
                cfg = json.loads(git("show", "%s:%s" % (commit, cfgp)))
                if BKG in cfg.get("protected", []) and json.dumps(cfg).count("bkg_dump") == 1:
                    prot_only.add(cfgp.rsplit("/", 1)[1])
        for h in bkg_hits:
            if h.split(":")[0] in prot_only:
                print("6. live %s: %s names bkg_dump.npz only in its \"protected\" (refused) list" % (job, h))
            elif bkg_bad:
                gate("BKG ITEM broken AND live job %s (%s) names s5c-20260924/runs/p2 or bkg_dump: %s" % (job, fam, h))
            else:
                note("live job %s (%s) names bkg_dump.npz / s5c p2 at %s; this job never touches the original (BKG ITEM)"
                     % (job, fam, h))
        for h in tok_hits + sorted(set(lit_hits)):
            gate("L07/L08: live job %s (%s) names an a3 original, the s5e tree or the new top: %s" % (job, fam, h))
    a3at = subprocess.run(["git", "-C", REPO, "grep", "-l", "-F", "-e", A3_DIR.rstrip("/"), C, "--", ":(glob,icase)**/*atime*"],
                          capture_output=True, text=True)
    if a3at.returncode not in (0, 1):
        gate("the atime-file grep for the a3 dir failed rc %d" % a3at.returncode)
    print("6. atime-named files at C naming the a3 dir: %d (history; none in a live package)" % len(a3at.stdout.splitlines()))
    for l in a3at.stdout.splitlines():
        f = l.split(":", 1)[1]
        if any(f.startswith(a.rsplit("/", 1)[0] + "/") for _, _, _, a in LIVE_MAP):
            gate("an atime-named file in a live package names the a3 dir: %s" % f)
    # ------------------------------------------------------------------ 7. the job
    print("== 7. job name and the one sbatch")
    sb = [(n, line) for n, line, u in code_lines(login) if re.search(r"(^|[(\s])sbatch\s", u)]
    if len(sb) != 1:
        gate("login has %d sbatch command lines, not 1" % len(sb))
    else:
        n, line = sb[0]
        full = line + "\n" + lines[n] if line.rstrip().endswith("\\") else line
        for tok in ("--parsable", "--hold", "-A m3246", "-q xfer", "--licenses=SCRATCH", "--no-requeue", '-t "$TL"',
                    '-J "$J"', '"$JOB"'):
            if tok not in full:
                gate("the sbatch lacks %s" % tok)
        if re.search(r"--array|\s-a\s|--dependency|--wrap|-N\s|--nodes|--qos(?!=?xfer)", full):
            gate("the sbatch carries an array/dependency/wrap/node option: %s" % full.strip()[:160])
    for p, t in ((SBA, sba), (CON, con), (FET, fet), (SND, snd)):
        for n, line, u in code_lines(t):
            if re.search(r"(^|[(\s;|&])(sbatch|srun|salloc|scancel|scontrol)\s", u):
                gate("%s:%d runs a Slurm write verb: %s" % (p.rsplit("/", 1)[1], n, line.strip()[:100]))
    for n, line, u in code_lines(login):
        if re.search(r"(^|[(\s;|&])scancel\s", u) and not re.search(
                r'scancel "\$\{JOBS\[@\]\}"|scancel -M "\$\{BASH_REMATCH\[2\]\}" "\$\{BASH_REMATCH\[1\]\}"', line):
            gate("login:%d scancel outside its own job: %s" % (n, line.strip()[:100]))
        if re.search(r"(^|[(\s;|&])scontrol\s", u) and not re.search(r'scontrol (show job( -o)?|release) "\$id"', line):
            gate("login:%d scontrol outside show/release of its job: %s" % (n, line.strip()[:100]))
        if re.search(r"(^|[(\s;|&])srun\s", u):
            gate("login:%d runs srun" % n)
    if 'index(n, "enss0_") == 1' not in login or "squeue --all --me -h -t all" not in login:
        gate("login's squeue family gate is not enss0_* over all states")
    for kv in ('"JobName=$J"', '"QOS=xfer"', '"TimeLimit=$TL"', '"Reason=JobHeldUser"'):
        if kv not in login:
            gate("login's record read-back lacks %s" % kv)
    if not re.search(r'^"\$PY" -I -B -u "\$WK/stage_tape.py" --table "\$W/\$TS" --groups "\$GROUPS_ARG" --dest-top "\$TOP" --hsi "\$HSI"$', sba, re.M) \
            or len([l for n, l, u in code_lines(sba) if "stage_tape.py" in l and l.strip().startswith('"$PY"')]) != 1:
        gate("the job script does not make exactly one stager call")
    own = 0
    for l in open(PAIRS).read().splitlines():
        f = l.split("\t")
        if len(f) >= 3 and not l.startswith("#"):
            if tuple(f[:3]) == OWN_PAIR:   # the director's ruling 2026-12-12: this package's own unlock vs its fetch
                own += 1
                continue
            for side in f[:2]:
                if re.match(side, J):
                    gate("the family %s falls under pair exclusion %s (%s)" % (J, f[2], side))
    if own != 1:
        gate("the installed pair file holds the R3-UNLOCK-FETCH row (%s) %d times (want 1: the director's ruling 2026-12-12)" % ("  ".join(OWN_PAIR), own))
    print("7. family %s: in no pair-exclusion row but R3-UNLOCK-FETCH (its own unlock enss0_unlock vs fetch, %d row)" % (J, own))
    # ------------------------------------------------------------------ 8. atime-named files
    print("== 8. atime-named files vs the new top and the family")
    at = subprocess.run(["git", "-C", REPO, "grep", "-l", "-F", "-e", TOP.rsplit("/", 1)[1], "-e", "enss0_", C, "--",
                         ":(glob,icase)**/*atime*"], capture_output=True, text=True)
    if at.returncode not in (0, 1):
        gate("the atime-file grep failed rc %d" % at.returncode)
    print("8. atime-named files holding the top/family: %d" % len(at.stdout.splitlines()))
    for l in at.stdout.splitlines():
        gate("atime-named files hold this package's tokens: %s" % l)
    # ------------------------------------------------------------------ notes
    rd = text(RDM)
    if "Stage 0 tar holds hard links" in rd or "STAGE0-PRESERVE-REPORT.md:52" not in rd \
            or "there is no evidence of a hard link" not in rep.splitlines()[51]:
        note("README does not cite STAGE0-PRESERVE-REPORT.md:52's correction (no evidence of a hard link)")
    else:
        print("8. README cites STAGE0-PRESERVE-REPORT.md:52 (no evidence of a hard link); report line 52 says so")


# ---------------------------------------------------------------------------------------------------- probes
def mk_tar(path, entries):
    with tarfile.open(path, "w", format=tarfile.GNU_FORMAT) as tf:
        for name, kind, data in entries:
            ti = tarfile.TarInfo(name)
            if kind == "file":
                ti.size = len(data)
                tf.addfile(ti, io.BytesIO(data))
            elif kind in ("sym", "lnk"):
                ti.type = tarfile.SYMTYPE if kind == "sym" else tarfile.LNKTYPE
                ti.linkname = data
                tf.addfile(ti)
            else:
                ti.type = tarfile.CHRTYPE if kind == "chr" else tarfile.FIFOTYPE
                tf.addfile(ti)


S_PROBES = [("pass", "PASS"), ("unlisted hard link skipped", "PASS-L1"), ("unlisted symlink skipped", "PASS-L1"),
            ("listed member is a hard link", "STOP"), ("listed member is a symlink", "STOP"), ("char device member", "STOP"),
            ("fifo member", "STOP"), ("s0 member sha pin wrong", "STOP"), ("stream md5 wrong", "STOP"),
            ("stream sha256 wrong", "STOP"), ("hsi rc 1", "STOP"), ("listed member missing", "STOP"),
            ("member twice", "STOP"), ("s0 STOP promotes no a3", "STOP"), ("table digest wrong", "REFUSE-EARLY"),
            ("dest with .tape", "REFUSE-EARLY"), ("s0 pscratch_copy set", "REFUSE-EARLY"),
            ("a3 path outside A3_DIR", "REFUSE-EARLY"), ("second run on the top", "REFUSE-EARLY"),
            ("a3 file missing", "PARTIAL"), ("a3 file is a symlink", "PARTIAL"), ("a3 file size wrong", "PARTIAL"),
            ("a3 file sha wrong", "PARTIAL-R"), ("a3 intermediate dir is a symlink", "PARTIAL"), ("a3 file is a fifo", "PARTIAL"),
            ("A3_DIR is a link outside the root", "PARTIAL-ALL"), ("A3_DIR resolves to a root-prefix sibling", "PARTIAL-ALL")]
A3REAL = {}
T2M = []
LOGIN_BYTES = b""
BLOB_ALL = {}                                                  # run 2's rb + rpd members (set by run2_table)
HSILOG = {}
BAD_MEMBER = {"listed member is a hard link": "s0/data_b-_j-.npz", "listed member is a symlink": "s0/data_b-_j-.npz",
              "char device member": "null", "fifo member": "fifo"}


def rewrite_once(site, text, anchor, new, k=1):
    """PROBE-REWRITE (D01): every probe-only text rewrite counts its anchor BEFORE replacing; a wrong count, or a rewrite
    that changes nothing, is a GATE (never a silent skip that would leave the probe testing unrewritten code)."""
    n = text.count(anchor)
    if n != k:
        gate("PROBE-REWRITE %s: the anchor occurs %d x (want %d): %r" % (site, n, k, anchor[:70]))
        return None
    out = text.replace(anchor, new)
    if out == text or out.count(new) < k:
        gate("PROBE-REWRITE %s: the rewrite did not take: %r" % (site, anchor[:70]))
        return None
    return out


def send_top(site, sb, top, top2=None):
    """The sender's bytes with TOP and TOP2 pointed at probe tops: in CODE, TOP is assigned exactly twice (the TOP= line
    and the send2 arm's TOP=$TOP2) and TOP2 once (no +=, :=, read, for, declare ...); each line is rewritten exactly once,
    and neither real top nor /pscratch/ is named anywhere in the result."""
    cb = ctext(sb)
    sets = re.findall(r"\bTOP2?(?:\+|:)?=\S*", cb) + re.findall(r"\b(?:read|for|getopts|mapfile|readarray|declare|typeset|export|readonly|local|unset)\b[^\n;|&]*\bTOP2?\b", cb) \
        + re.findall(r"printf\s+-v\s+TOP2?\b", cb)
    if sets != ["TOP=" + TOP, "TOP2=" + TOP2, "TOP=$TOP2;"] or cb.count("  send2) TOP=$TOP2; G1=rpd; G2=rb ;;\n") != 1:
        gate("PROBE-REWRITE %s: TOP/TOP2 are set in the sender's code as %r (want the TOP= line, the TOP2= line, the send2 arm)" % (site, sets[:5]))
        return None
    out = rewrite_once(site, sb, "\nTOP=%s\n" % TOP, "\nTOP=%s\n" % top)
    out = out and rewrite_once(site + " (TOP2)", out, "\nTOP2=%s\n" % TOP2, "\nTOP2=%s\n" % (top2 or top + "-run2"))
    if out is not None and (TOP in out or TOP2 in out or "/pscratch/" in out):
        gate("PROBE-REWRITE %s: the rewritten sender still names the real top / pscratch" % site)
        return None
    return out


A3RW = {}


def a3_rewrite(sb, a3src, rootreal):
    """The stager's bytes with A3_DIR -> a3src/ and A3_ROOT's /pscratch/sd/j/josephrb prefix -> rootreal. Returns
    (text, None) or (None, why). Each anchor once (by line), A3_DIR/A3_ROOT assigned once each at module level and
    nowhere else, and after the rewrite no /pscratch/ is left and the parsed values are the probe's."""
    try:
        t = ast.parse(sb)
    except SyntaxError as e:
        return None, "the stager does not parse: %s" % e
    names = ("A3_DIR", "A3_ROOT")
    stores = sorted(x.id for x in ast.walk(t) if isinstance(x, ast.Name) and x.id in names and not isinstance(x.ctx, ast.Load))
    glob = [x.lineno for x in ast.walk(t) if isinstance(x, (ast.Global, ast.Nonlocal)) and set(x.names) & set(names)]
    dyn = [x.lineno for x in ast.walk(t) if isinstance(x, ast.Call) and ast.unparse(x.func) in ("globals", "vars", "setattr", "exec", "eval", "locals")]
    if stores != list(names) or glob or dyn:
        return None, "A3_DIR/A3_ROOT stores %s, global %s, dynamic %s (want one store each)" % (stores, glob, dyn)
    a3line = '\nA3_DIR = "%s"' % A3_DIR
    rootre = re.compile(r'^A3_ROOT = "/pscratch/sd/j/josephrb(/?)"', re.M)
    if sb.count(a3line) != 1 or len(rootre.findall(sb)) != 1:
        return None, "A3_DIR line %d x, A3_ROOT line %d x (want 1 each, at a line start)" % (sb.count(a3line), len(rootre.findall(sb)))
    out, n = rootre.subn(lambda m_: 'A3_ROOT = "%s%s"' % (rootreal, m_[1]), sb.replace(a3line, '\nA3_DIR = "%s/"' % a3src))
    for a_, b_ in (('\nRPD_DIR = "%s"\n' % RPD_DIR_, '\nRPD_DIR = "%s/fd-rpd-20261103/"\n' % rootreal),
                   ('\nRB_DIR = "%s"\n' % RB_DIR_, '\nRB_DIR = "%s/MINERvA-OmniFold/nd-unfolding/boot_nd_5d/"\n' % rootreal),
                   ('\nA3_ROOT_REAL = ("/pscratch/sd/j/josephrb",)\n', '\nA3_ROOT_REAL = ("%s",)\n' % rootreal)):
        if out.count(a_) != 1 or len(re.findall(r"^%s\b" % a_.split()[0], out, re.M)) != 1:
            return None, "the %s line is %d x (want 1, assigned once)" % (a_.split()[0], out.count(a_))
        out = out.replace(a_, b_)
    if n != 1 or "/pscratch/" in out:
        return None, "after the rewrite: %d A3_ROOT substitutions, /pscratch/ left: %s" % (n, "/pscratch/" in out)
    vals = {x.targets[0].id: x.value.value for x in ast.parse(out).body if isinstance(x, ast.Assign) and len(x.targets) == 1
            and isinstance(x.targets[0], ast.Name) and x.targets[0].id in names and isinstance(x.value, ast.Constant)}
    if vals.get("A3_DIR") != a3src + "/" or not str(vals.get("A3_ROOT", "")).startswith(rootreal):
        return None, "the rewritten module-level values are not the probe's: %r" % vals
    return out, None


def tcmd_local(con):
    """The connect's step-t remote command, run locally with stdin = the sender: its own TCMD string with ONE probe-only
    insertion, COPYFILE_DISABLE=1 after env -i's PATH (macOS bsdtar would add AppleDouble entries; GNU tar adds none)."""
    m_ = re.findall(r'^TCMD="([^"]*)"$', con, re.M)
    toks = [l for n, l, u in code_lines(con) if re.search(r"\bTCMD\b", l)]
    sets = [l for l in toks if re.search(r"\bTCMD(\+|:)?=|\b(read|for|declare|typeset|export|readonly|local|unset|printf\s+-v)\b[^;|&]*\bTCMD\b", l)]
    if len(m_) != 1 or len(toks) != 3 or len(sets) != 1:
        gate("PROBE-REWRITE TCMD: TCMD=\"...\" lines %d (want 1), code lines naming TCMD %d (want 3: set, record, ssh), "
             "lines setting it %d (want 1)" % (len(m_), len(toks), len(sets)))
        return None
    t_ = rewrite_once("TCMD COPYFILE_DISABLE", m_[0], "PATH=/usr/bin:/bin ", "PATH=/usr/bin:/bin COPYFILE_DISABLE=1 ")
    return t_ and rewrite_once("TCMD $SEND -> send", t_, " -s $SEND", " -s send")


def probes(stager_bytes, recv_bytes, send_bytes, con):
    base = tempfile.mkdtemp(prefix="probe", dir=HERE_DIR)
    os.chmod(base, 0o700)
    try:
        hsi = os.path.join(base, "fakehsi")
        open(hsi, "w").write('#!/bin/sh\necho "$*" >> "$FENCE_HSI_LOG"\np="${2##*: }"\ncat "$FENCE_TARDIR/${p##*/}" || exit 9\nexit "${FENCE_HSI_RC:-0}"\n')
        os.chmod(hsi, 0o700)
        recv = os.path.join(base, "recv.py")
        open(recv, "wb").write(recv_bytes)
        send = os.path.join(base, "send.sh")
        keep = {}
        tc = tcmd_local(con)
        if tc is None:
            gate("PROBE-REWRITE probes: the connect's TCMD line was not found once (no probe ran)")
            return
        if a3_rewrite(stager_bytes.decode(), "/probe-a3src", "/probe-root")[1]:
            gate("PROBE-REWRITE stager A3_DIR/A3_ROOT: %s (no stager probe ran)" % a3_rewrite(stager_bytes.decode(), "/probe-a3src", "/probe-root")[1])
            stager_bytes = None
        for name, want in (S_PROBES if stager_bytes is not None else []):
            rc, top, msg, tspec = s_case(base, stager_bytes, hsi, name)
            files = sorted(os.path.relpath(os.path.join(d, f), top) for d, _, fs in os.walk(top) for f in fs) if top else []
            final = [f for f in files if f.startswith(("s0/", "a3/")) and not f.endswith((".partial", ".REFUSED"))]
            rec = json.load(open(os.path.join(top, "RECEIPT.json"))) if top and "RECEIPT.json" in files else {}
            ls = rec.get("groups", {}).get("s0", {}).get("source", {}).get("links_skipped")
            un = rec.get("groups", {}).get("a3", {}).get("unstaged", [])
            if want.startswith("PASS"):
                ok = rc == 0 and len(final) == 5 and "SHA256SUMS" in files and rec.get("verdict") == "PASS" \
                    and all(os.stat(os.path.join(top, f)).st_mode & 0o777 == 0o444 for f in final) \
                    and not any("unlisted" in f or f.endswith(".REFUSED") for f in files) \
                    and ls == (1 if want == "PASS-L1" else 0) \
                    and rec.get("groups", {}).get("a3", {}).get("a3_dir_real") == A3REAL.get(top)
            elif want == "PARTIAL-ALL":
                ok = rc == 0 and rec.get("verdict") == "PARTIAL" and len(un) == 2 and len(final) == 3 \
                    and all(u.get("reason", "").startswith("BAD: a link on its path below") for u in un) \
                    and all(f.startswith("s0/") for f in final) and not any(f.endswith(".REFUSED") for f in files) \
                    and rec["groups"]["a3"].get("a3_dir_real") == A3REAL.get(top) != os.path.join(os.path.realpath(os.path.join(os.path.dirname(top), "root")), "a3src")
            elif want.startswith("PARTIAL"):
                refused = [f for f in files if f.endswith(".REFUSED")]
                why = {"a3 file missing": "MISSING", "a3 file is a symlink": "BAD: a link on its path below", "a3 file size wrong": "BAD: not a regular",
                       "a3 file sha wrong": "BAD: hashes", "a3 intermediate dir is a symlink": "BAD: a link on its path below",
                       "a3 file is a fifo": "BAD: not a regular"}[name]
                ok = rc == 0 and rec.get("verdict") == "PARTIAL" and len(un) == 1 and len(final) == 4 \
                    and un[0].get("reason", "").startswith(why) \
                    and "s0/of_inputs_5d.npz" in final and len(refused) == (1 if want == "PARTIAL-R" else 0)
            elif want == "REFUSE-EARLY":
                ok = rc == 2 and not final and "RECEIPT.json" not in files
            else:
                ok = rc == 2 and not final and "SHA256SUMS" not in files and rec.get("verdict") == "STOP"
            print("4. stager probe %-32s rc=%s final=%d links_skipped=%s unstaged=%s %s" % (name, rc, len(final), ls,
                                                                                         [u.get("reason", "")[:24] for u in un],
                                                                                         "ok" if ok else "WRONG"))
            if not ok:
                gate("stager probe %s: rc %s, %d final files (want %s) %s" % (name, rc, len(final), want, msg[-200:]))
            lg = HSILOG.get(name)
            n_hsi = len(open(lg).read().splitlines()) if lg and os.path.exists(lg) else 0
            want_hsi = 1 if (want.startswith(("PASS", "PARTIAL", "STOP")) or name == "second run on the top") else 0
            if n_hsi != want_hsi:
                gate("stager probe %s: hsi invoked %d times (want %d)" % (name, n_hsi, want_hsi))
            if name in BAD_MEMBER and any(BAD_MEMBER[name] in f for f in files):
                gate("stager probe %s: bytes of a bad member landed under TOP: %r" % (name, [f for f in files if BAD_MEMBER[name] in f]))
            if name in ("pass", "a3 file missing", "a3 file sha wrong") and top:
                keep[name] = (top, tspec)
        # step t end to end: the sender's bytes (TOP rewritten to the probe top) -> the receiver's bytes
        for name, want in (("pass", "PASS"), ("a3 file missing", "PARTIAL"), ("a3 file sha wrong", "PARTIAL")):
            if name not in keep:
                gate("e2e %s: no stager top to send" % name)
                continue
            top, tspec = keep[name]
            sw = send_top("e2e %s sender TOP" % name, send_bytes.decode(), top)
            if sw is None:
                continue
            open(send, "w").write(sw)
            rc, res, outside, _ = recv_run(base, recv, tspec, stream_cmd=["/bin/sh", "-c", tc], stream_stdin=send)
            print("4. e2e send->recv %-18s recv rc=%s verdict=%s outside-writes=%d" % (name, rc, res.get("verdict"), len(outside)))
            if res.get("verdict") != want or (rc == 0) != (want != "STOP") or outside:
                gate("e2e %s: recv rc %s verdict %s (want %s); writes outside its dests: %r" % (name, rc, res.get("verdict"), want, outside[:3]))
        if keep.get("a3 file sha wrong") and not any(f.endswith(".REFUSED") for _, _, fs in os.walk(keep["a3 file sha wrong"][0]) for f in fs):
            gate("e2e a3 file sha wrong: no .REFUSED set-aside under the top (the case did not test what it names)")
        send_probes(base, send_bytes, send, tc)
        r45_probes(base, LOGIN_BYTES)
        slurm_clear_probes(base, BLOB_ALL)
        guard_probe(base)
        recv_probes(base, recv)
        dest_gate_probes(base, con)
    finally:
        for dp, dn, fn in os.walk(base):
            for x in dn:
                try:
                    os.chmod(os.path.join(dp, x), 0o700, follow_symlinks=False)
                except (OSError, NotImplementedError):
                    pass
        shutil.rmtree(base)


def s_case(base, stager_bytes, hsi, name):
    d = tempfile.mkdtemp(prefix="c", dir=base)
    tars, top, a3src = os.path.join(d, "tars"), os.path.join(d, "top"), os.path.join(d, "root", "a3src")
    os.mkdir(tars)
    os.mkdir(top, 0o700)
    os.makedirs(os.path.join(a3src, "boot"))
    stager = os.path.join(d, "stage_tape.py")
    # the probe-only changes: A3_DIR -> <d>/root/a3src/, and the /pscratch/sd/j/josephrb prefix of A3_ROOT -> <d>/root
    sw, why = a3_rewrite(stager_bytes.decode(), a3src, os.path.realpath(os.path.join(d, "root")))
    if sw is None:
        gate("PROBE-REWRITE stager probe %s: %s" % (name, why))
        return "PROBE-REWRITE", None, why, None
    open(stager, "w").write(sw)
    a, c, o, z = b"A" * 1500, b"C" * 700, b"O" * 2100, b"Z" * 300
    r1, r2 = b"R" * 900, b"Q" * 400
    s0e = [("pscratch/x/data/data_b21_j121.npz", "file", a), ("pscratch/x/data/unlisted.npz", "file", z),
           ("pscratch/x/data/data_b-_j-.npz", "file", c), ("pscratch/x/nd/of_inputs_5d.npz", "file", o)]
    if name == "unlisted hard link skipped":
        s0e.append(("pscratch/x/data/unlisted_link.npz", "lnk", "pscratch/x/data/unlisted.npz"))
    if name == "unlisted symlink skipped":
        s0e.append(("pscratch/x/data/unlisted_sym.npz", "sym", "/etc/passwd"))
    if name == "listed member is a hard link":
        s0e[2] = ("pscratch/x/data/data_b-_j-.npz", "lnk", "pscratch/x/data/unlisted.npz")
    if name == "listed member is a symlink":
        s0e[2] = ("pscratch/x/data/data_b-_j-.npz", "sym", "/etc/passwd")
    if name == "char device member":
        s0e.append(("pscratch/x/dev/null", "chr", None))
    if name == "fifo member":
        s0e.append(("pscratch/x/fifo", "fifo", None))
    if name == "listed member missing":
        s0e = [e for e in s0e if not e[0].endswith("data_b-_j-.npz")]
    if name == "member twice":
        s0e.append(("pscratch/x/data/data_b21_j121.npz", "file", a))
    mk_tar(os.path.join(tars, "stage0-inputs.tar"), s0e)
    open(os.path.join(a3src, "data_R_x.npz"), "wb").write(r1)
    open(os.path.join(a3src, "boot", "boot_b1.npz"), "wb").write(r2)
    if name == "a3 file missing":
        os.unlink(os.path.join(a3src, "boot", "boot_b1.npz"))
    if name == "a3 file is a symlink":
        os.unlink(os.path.join(a3src, "boot", "boot_b1.npz"))
        open(os.path.join(d, "elsewhere.npz"), "wb").write(r2)
        os.symlink(os.path.join(d, "elsewhere.npz"), os.path.join(a3src, "boot", "boot_b1.npz"))
    if name == "a3 file size wrong":
        open(os.path.join(a3src, "boot", "boot_b1.npz"), "ab").write(b"x")
    if name == "a3 file sha wrong":
        open(os.path.join(a3src, "boot", "boot_b1.npz"), "wb").write(b"q" * 400)
    if name == "a3 intermediate dir is a symlink":       # the right bytes, reached through a linked directory
        os.rename(os.path.join(a3src, "boot"), os.path.join(d, "boot-elsewhere"))
        os.symlink(os.path.join(d, "boot-elsewhere"), os.path.join(a3src, "boot"))
    if name == "a3 file is a fifo":
        os.unlink(os.path.join(a3src, "boot", "boot_b1.npz"))
        os.mkfifo(os.path.join(a3src, "boot", "boot_b1.npz"), 0o600)
    if name == "A3_DIR is a link outside the root":
        out = tempfile.mkdtemp(prefix="out", dir=base)
        os.rename(a3src, os.path.join(out, "a3src"))
        os.symlink(os.path.join(out, "a3src"), a3src)
    if name == "A3_DIR resolves to a root-prefix sibling":       # <d>/rootX: passes a startswith without the "/"
        os.makedirs(os.path.join(d, "rootX"))
        os.rename(a3src, os.path.join(d, "rootX", "a3src"))
        os.symlink(os.path.join(d, "rootX", "a3src"), a3src)
    A3REAL[top] = os.path.realpath(a3src)
    raw = open(os.path.join(tars, "stage0-inputs.tar"), "rb").read()

    def mem(member, dest, data):
        return {"member": member, "dest": dest, "sha256": sha(data), "bytes": len(data), "pin": "probe"}
    table = {"schema": "stage0fetch/1", "dest_top": top, "quota_factor": 1.5, "groups": {
        "s0": {"source": {"hpss": "/home/j/fake/stage0-inputs.tar", "bytes": len(raw), "md5": hashlib.md5(raw).hexdigest(),
                          "sha256": sha(raw), "pscratch_copy": None, "records": ["probe"]},
               "members": [mem("pscratch/x/data/data_b21_j121.npz", "s0/data_b21_j121.npz", a),
                           mem("pscratch/x/data/data_b-_j-.npz", "s0/data_b-_j-.npz", c),
                           mem("pscratch/x/nd/of_inputs_5d.npz", "s0/of_inputs_5d.npz", o)]},
        "a3": {"source": {"kind": "pscratch-files", "records": ["probe"]},
               "members": [mem(a3src + "/data_R_x.npz", "a3/data_R_x.npz", r1),
                           mem(a3src + "/boot/boot_b1.npz", "a3/boot/boot_b1.npz", r2)]}}}
    env = {"PATH": "/usr/bin:/bin", "FENCE_TARDIR": tars, "FENCE_HSI_LOG": os.path.join(d, "hsi.log")}
    HSILOG[name] = os.path.join(d, "hsi.log")
    if name in ("s0 member sha pin wrong", "s0 STOP promotes no a3"):
        table["groups"]["s0"]["members"][1]["sha256"] = "0" * 64
    if name == "stream md5 wrong":
        table["groups"]["s0"]["source"]["md5"] = "0" * 32
    if name == "stream sha256 wrong":
        table["groups"]["s0"]["source"]["sha256"] = "0" * 64
    if name == "hsi rc 1":
        env["FENCE_HSI_RC"] = "1"
    if name == "dest with .tape":
        table["groups"]["s0"]["members"][0]["dest"] = "s0/.tape/data_b21_j121.npz"
    if name == "s0 pscratch_copy set":
        table["groups"]["s0"]["source"]["pscratch_copy"] = os.path.join(tars, "stage0-inputs.tar")
    if name == "a3 path outside A3_DIR":
        table["groups"]["a3"]["members"][0]["member"] = d + "/elsewhere/data_R_x.npz"
    tb = json.dumps(table, indent=1).encode()
    tpath = os.path.join(d, "stage.json")
    open(tpath, "wb").write(tb)
    tspec = "%s:%s" % (tpath, sha(tb))
    digest = "f" * 64 if name == "table digest wrong" else sha(tb)
    argv = ["/usr/bin/nice", "-n", "19", "/usr/bin/python3", "-I", "-B", stager, "--table", "%s:%s" % (tpath, digest),
            "--groups", "s0,a3", "--dest-top", top, "--hsi", hsi]
    if name == "second run on the top":
        first = subprocess.run(argv, capture_output=True, text=True, env=env, timeout=120)
        if first.returncode != 0:
            return "first-run-rc-%d" % first.returncode, top, first.stderr, tspec
        before = sorted(os.listdir(top))
        r = subprocess.run(argv, capture_output=True, text=True, env=env, timeout=120)
        if sorted(os.listdir(top)) != before:
            return "top-changed", top, r.stderr, tspec
        return r.returncode, None, r.stderr, tspec
    try:
        r = subprocess.run(argv, capture_output=True, text=True, env=env, timeout=60)
    except subprocess.TimeoutExpired:
        return "timeout-60s", top, "the stager did not finish in 60 s (blocked?)", tspec
    return r.returncode, top, r.stdout + r.stderr, tspec


def tree(root):
    out = set()
    for dp, dn, fn in os.walk(root):
        for x in dn + fn:
            out.add(os.path.join(dp, x))
    return out


def recv_run(base, recv, tspec, stream_cmd=None, stream_bytes=None, setup=None, stream_stdin=None):
    """Runs the receiver's bytes; returns (rc, recv.json or {}, paths created outside its dests and OUT, the files under
    the dests as (relpath, mode)). setup(d0, d3, d) may return (d0 arg, d3 arg) to pass other paths."""
    d = tempfile.mkdtemp(prefix="r", dir=base)
    parent = os.path.join(d, "ki113-rebuild")
    os.mkdir(parent, 0o700)
    d0, d3, out = os.path.join(parent, "stage0"), os.path.join(parent, "a3"), os.path.join(d, "OUT")
    for x in (d0, d3, out):
        os.mkdir(x, 0o700)
    a0, a3 = d0, d3
    if setup:
        r_ = setup(d0, d3, d)
        if r_:
            a0, a3 = r_
    before = tree(base)
    env = {"PATH": "/usr/bin:/bin", "COPYFILE_DISABLE": "1"}   # macOS tar: no AppleDouble entries (GNU tar has none)
    argv = ["/usr/bin/python3", "-I", "-B", recv, "--table", tspec, "--dest-s0", a0, "--dest-a3", a3, "--out", out]
    if stream_cmd:
        sp = subprocess.Popen(stream_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                              stdin=open(stream_stdin, "rb") if stream_stdin else subprocess.DEVNULL)
        r = subprocess.run(argv, stdin=sp.stdout, capture_output=True, env=env, timeout=120)
        sp.stdout.close()
        sp.wait(timeout=60)
    else:
        r = subprocess.run(argv, input=stream_bytes, capture_output=True, env=env, timeout=120)
    after = tree(base)
    outside = sorted(x for x in after - before if not (under(x, d0) or under(x, d3) or under(x, out)))
    rj = os.path.join(out, "recv.json")
    res = json.load(open(rj)) if os.path.exists(rj) else {}
    files = sorted((os.path.relpath(os.path.join(dp, f), parent), os.lstat(os.path.join(dp, f)).st_mode & 0o777)
                   for root in (d0, d3) if os.path.isdir(root) and not os.path.islink(root)
                   for dp, _, fs in os.walk(root) for f in fs)
    return r.returncode, res, outside, files


def recv_probes(base, recv):
    d = tempfile.mkdtemp(prefix="rp", dir=base)
    s1, a1 = b"S" * 1000, b"T" * 500
    table = {"schema": "stage0fetch/1", "dest_top": "/x", "groups": {
        "s0": {"members": [{"dest": "s0/f.npz", "sha256": sha(s1), "bytes": len(s1), "member": "m"}]},
        "a3": {"members": [{"dest": "a3/boot/b1.npz", "sha256": sha(a1), "bytes": len(a1), "member": "/m"}]}}}
    tb = json.dumps(table).encode()
    tpath = os.path.join(d, "t.json")
    open(tpath, "wb").write(tb)
    tspec = "%s:%s" % (tpath, sha(tb))
    rec_pass = json.dumps({"verdict": "PASS", "groups": {"a3": {"unstaged": []}}}).encode()
    rec_part = json.dumps({"verdict": "PARTIAL", "groups": {"a3": {"unstaged": [{"dest": "a3/boot/b1.npz"}]}}}).encode()
    sums_s0 = ("%s  s0/f.npz\n" % sha(s1)).encode()
    sums = sums_s0 + ("%s  a3/boot/b1.npz\n" % sha(a1)).encode()

    def stream(entries, receipt=rec_pass, sums_=sums):
        bio = io.BytesIO()
        head = [("RECEIPT.json", "file", receipt)] + ([("SHA256SUMS", "file", sums_)] if sums_ is not None else [])
        with tarfile.open(fileobj=bio, mode="w", format=tarfile.PAX_FORMAT) as tf:
            for name, kind, data in head + entries:
                ti = tarfile.TarInfo(name)
                if kind == "file":
                    ti.size = len(data)
                    tf.addfile(ti, io.BytesIO(data))
                elif kind == "dir":
                    ti.type = tarfile.DIRTYPE
                    tf.addfile(ti)
                else:
                    ti.type = tarfile.SYMTYPE if kind == "sym" else tarfile.LNKTYPE
                    ti.linkname = data
                    tf.addfile(ti)
        return bio.getvalue()
    good = [("s0", "dir", None), ("s0/f.npz", "file", s1), ("a3", "dir", None), ("a3/boot", "dir", None),
            ("a3/boot/b1.npz", "file", a1)]
    full = stream(good)
    cut = full[:full.find(s1) + 500]

    def mode(p, m):
        return lambda d0, d3, dd: os.chmod({"s0": d0, "a3": d3, "parent": os.path.dirname(d0)}[p], m)

    def nonempty(d0, d3, dd):
        open(os.path.join(d0, "old"), "w").write("x")

    def linkdest(d0, d3, dd):
        os.rmdir(d0)
        os.mkdir(os.path.join(dd, "real"), 0o700)
        os.symlink(os.path.join(dd, "real"), d0)

    def linkparent(d0, d3, dd):
        os.symlink(os.path.dirname(d0), os.path.join(dd, "lnk"))
        return os.path.join(dd, "lnk", "stage0"), os.path.join(dd, "lnk", "a3")
    cases = [
        ("pass", full, None, "PASS"),
        ("partial, a3 file unstaged", stream(good[:2], rec_part, sums_s0), None, "PARTIAL"),
        ("'..' name", stream(good + [("s0/../../evil.npz", "file", s1)]), None, "STOP"),
        ("absolute name", stream(good + [("/tmp/evil.npz", "file", s1)]), None, "STOP"),
        ("symlink entry", stream([("s0/f.npz", "sym", "/etc/passwd")] + good[2:]), None, "STOP"),
        ("hard-link entry", stream(good + [("a3/x.npz", "lnk", "s0/f.npz")]), None, "STOP"),
        ("unlisted name", stream(good + [("s0/zz.npz", "file", s1)]), None, "STOP"),
        ("a .REFUSED name", stream(good + [("a3/boot/b1.npz.REFUSED", "file", a1)]), None, "STOP"),
        ("file twice", stream(good + [("s0/f.npz", "file", s1)]), None, "STOP"),
        ("digest wrong", stream([("s0", "dir", None), ("s0/f.npz", "file", b"s" * 1000)] + good[2:]), None, "STOP"),
        ("s0 file missing", stream(good[2:]), None, "STOP"),
        ("a3 missing, not unstaged", stream(good[:2], rec_pass, sums_s0), None, "STOP"),
        ("SHA256SUMS missing", stream(good, rec_pass, None), None, "STOP"),
        ("SHA256SUMS lists an extra file", stream(good, rec_pass, sums + ("%s  a3/boot/b2.npz\n" % sha(a1)).encode()), None, "STOP"),
        ("SHA256SUMS sha differs", stream(good, rec_pass, sums_s0 + ("%s  a3/boot/b1.npz\n" % ("0" * 64)).encode()), None, "STOP"),
        ("receipt over 1 MiB", stream(good, b"{" + b" " * (1 << 20) + b"}"), None, "STOP"),
        ("cut stream", cut, None, "STOP-CUT"),
        ("dest not empty", full, nonempty, "STOP"),
        ("dest group-writable", full, mode("s0", 0o770), "STOP"),
        ("dest parent group-readable", full, mode("parent", 0o750), "STOP"),
        ("dest is a symlink", full, linkdest, "STOP"),
        ("dests through a linked parent", full, linkparent, "STOP"),
        ("table digest wrong", full, None, "STOP-T"),
    ]
    for name, data, setup, want in cases:
        ts = tspec if want != "STOP-T" else "%s:%s" % (tpath, "f" * 64)
        rc, res, outside, files = recv_run(base, recv, ts, stream_bytes=data, setup=setup)
        v = res.get("verdict")
        finals = [f for f, m_ in files if not f.endswith((".partial", ".REFUSED"))]
        if want == "PASS":
            ok = rc == 0 and v == "PASS" and files == [("a3/boot/b1.npz", 0o444), ("stage0/f.npz", 0o444)]
        elif want == "PARTIAL":
            ok = rc == 0 and v == "PARTIAL" and files == [("stage0/f.npz", 0o444)]
        elif want == "STOP-CUT":
            ok = rc == 2 and v == "STOP" and str(res.get("incomplete", "")).endswith("stage0/f.npz.partial") and not finals
        else:
            ok = rc == 2 and v == "STOP"
        if name == "digest wrong":
            ok = ok and "stage0/f.npz" not in finals and any(x.get("dest") == "s0/f.npz" for x in res.get("bad", []))
        ok = ok and not outside
        print("4. recv probe %-30s rc=%s verdict=%s outside-writes=%d %s" % (name, rc, v, len(outside), "ok" if ok else "WRONG"))
        if not ok:
            gate("recv probe %s: rc %s verdict %s (want %s); outside writes %r; files %r" % (name, rc, v, want, outside[:3], files[:4]))
    for which in ("dest", "parent"):
        recv_toctou(base, recv, tspec, full, which)


TOCTOU_WRAP = """import os, sys
recv, which, d0, parent, evil = sys.argv[1:6]
g = {"__name__": "recv_under_probe", "__file__": recv}
exec(compile(open(recv, "rb").read(), recv, "exec"), g)
orig, n = g["check_dest"], [0]
def check_dest(x):
    fd = orig(x)
    n[0] += 1
    if n[0] == 2:                     # both destinations checked and opened: swap the path for a link, before any write
        if which == "dest":
            os.rename(d0, d0 + ".moved")
            os.symlink(os.path.join(evil, "stage0"), d0)
        else:
            os.rename(parent, parent + ".moved")
            os.symlink(evil, parent)
    return fd
g["check_dest"] = check_dest
try:
    rc = g["main"](sys.argv[6:])
finally:
    sys.stderr.write(" WRAP-CALLS=%d " % n[0])
sys.exit(rc)
"""


def recv_toctou(base, recv, tspec, data, which):
    """The receiver's bytes, unmodified, with check_dest wrapped (probe only): after both dests are checked the dest
    (or its parent) is renamed away and a link to another directory put in its place. Every write must land in the
    directory the fd was opened on, none under the link's target."""
    d = tempfile.mkdtemp(prefix="rt", dir=base)
    parent = os.path.join(d, "ki113-rebuild")
    os.mkdir(parent, 0o700)
    d0, d3, out, evil = os.path.join(parent, "stage0"), os.path.join(parent, "a3"), os.path.join(d, "OUT"), os.path.join(d, "evil")
    for x in (d0, d3, out, evil, os.path.join(evil, "stage0"), os.path.join(evil, "a3")):
        os.mkdir(x, 0o700)
    wrap = os.path.join(d, "wrap.py")
    open(wrap, "w").write(TOCTOU_WRAP)
    env = {"PATH": "/usr/bin:/bin"}
    r = subprocess.run(["/usr/bin/python3", "-I", "-B", wrap, recv, which, d0, parent, evil, "--table", tspec, "--dest-s0", d0,
                        "--dest-a3", d3, "--out", out], input=data, capture_output=True, env=env, timeout=120)
    rj = os.path.join(out, "recv.json")
    res = json.load(open(rj)) if os.path.exists(rj) else {}
    in_evil = sorted(os.path.relpath(os.path.join(dp, f), evil) for dp, _, fs in os.walk(evil) for f in fs)
    real = parent + ".moved" if which == "parent" else parent
    got = sorted((os.path.relpath(os.path.join(dp, f), real), os.lstat(os.path.join(dp, f)).st_mode & 0o777)
                 for dp, _, fs in os.walk(real) for f in fs)
    swapped = os.path.islink(d0 if which == "dest" else parent)
    want_files = [("a3/boot/b1.npz", 0o444), ("stage0.moved/f.npz", 0o444)] if which == "dest" else \
        [("a3/boot/b1.npz", 0o444), ("stage0/f.npz", 0o444)]
    calls = re.findall(r"WRAP-CALLS=(\d+)", r.stderr.decode())
    if calls != ["2"]:
        gate("PROBE-REWRITE recv TOCTOU %s: the check_dest wrapper ran %s times (want 2: the wrap did not take)" % (which, calls))
    ok = r.returncode == 0 and res.get("verdict") == "PASS" and swapped and not in_evil and got == want_files and calls == ["2"]
    print("4. recv probe TOCTOU: %-6s swapped for a link after check_dest rc=%s verdict=%s files-under-link-target=%d files=%s %s"
          % (which, r.returncode, res.get("verdict"), len(in_evil), got, "ok" if ok else "WRONG"))
    if not ok:
        gate("recv probe TOCTOU %s: rc %s verdict %s swapped=%s; under the link's target %r; in the fd's directory %r %s"
             % (which, r.returncode, res.get("verdict"), swapped, in_evil, got, r.stderr.decode()[-200:]))


def send_probes(base, send_bytes, send, tc):
    """Runs the sender's bytes (TOP rewritten) on synthetic tops; each case's rc and the stream's member list."""
    sb = send_bytes.decode()
    if send_top("send probes sender TOP", sb, "/probe-top") is None:
        return
    s1, a1 = b"S" * 100, b"T" * 50
    good_sums = "%s  s0/f.npz\n%s  a3/boot/b1.npz\n" % (sha(s1), sha(a1))
    rec = '{\n "groups": {},\n "verdict": "PASS",\n "x": 1\n}\n'
    cases = [("ok", None, 0), ("a .REFUSED set-aside present", "refused", 0), ("dot-led row", "dotrow", 2), ("'..' row", "dotdot", 2),
             ("absolute row", "abs", 2), ("listed file is a symlink", "symfile", 2), ("linked dir on the path", "symdir", 2),
             ("two verdict lines", "twov", 2), ("verdict STOP", "stopv", 2), ("SHA256SUMS empty", "empty", 2),
             ("receipt holds a \\u escape", "uesc", 2), ("escaped verdict key hides a STOP", "uvkey", 2),
             ("TAR_OPTIONS readonly", "ro", 2), ("TAR_OPTIONS=-h, no env -i", "tarenv", 0)]
    for name, how, want in cases:
        d = tempfile.mkdtemp(prefix="s", dir=base)
        top = os.path.join(d, "top")
        os.makedirs(os.path.join(top, "s0"))
        os.makedirs(os.path.join(top, "a3", "boot"))
        open(os.path.join(top, "s0", "f.npz"), "wb").write(s1)
        open(os.path.join(top, "a3", "boot", "b1.npz"), "wb").write(a1)
        sums, r_ = good_sums, rec
        if how == "refused":
            open(os.path.join(top, "a3", "boot", "b2.npz.REFUSED"), "wb").write(b"x")
        if how == "dotrow":
            open(os.path.join(top, "a3", ".h.npz"), "wb").write(b"x")
            sums += "%s  a3/.h.npz\n" % sha(b"x")
        if how == "dotdot":
            sums += "%s  a3/../../outside.npz\n" % sha(b"x")
        if how == "abs":
            sums += "%s  /etc/hosts\n" % sha(b"x")
        if how == "symfile":
            os.symlink(os.path.join(top, "s0", "f.npz"), os.path.join(top, "a3", "l.npz"))
            sums += "%s  a3/l.npz\n" % sha(s1)
        if how == "symdir":
            os.makedirs(os.path.join(d, "else"))
            open(os.path.join(d, "else", "o.npz"), "wb").write(b"o")
            os.symlink(os.path.join(d, "else"), os.path.join(top, "a3", "ln"))
            sums += "%s  a3/ln/o.npz\n" % sha(b"o")
        if how == "twov":
            r_ = rec + ' "verdict": "PASS",\n'
        if how == "stopv":
            r_ = rewrite_once("send probe receipt", rec, '"PASS"', '"STOP"')
        if how == "empty":
            sums = ""
        if how == "uesc":
            r_ = rewrite_once("send probe receipt", rec, '"x": 1', '"x": "\\u00e9"')
        if how == "uvkey":
            r_ = rewrite_once("send probe receipt", rec, '"x": 1', '"\\u0076erdict": "STOP"')
        sw = send_top("send probe %s sender TOP" % name, sb, top)
        if r_ is None or sw is None:
            continue
        open(os.path.join(top, "RECEIPT.json"), "w").write(r_)
        open(os.path.join(top, "SHA256SUMS"), "w").write(sums)
        sp = os.path.join(d, "send.sh")
        open(sp, "w").write(sw)
        env = {"PATH": "/usr/bin:/bin", "COPYFILE_DISABLE": "1", "TAR_OPTIONS": "-h"}
        if how == "ro":
            r = subprocess.run(["/bin/bash", "-c", 'declare -rx TAR_OPTIONS=-h; set -- send; . "$0"', sp], capture_output=True, env=env, timeout=60)
        elif how == "tarenv":
            r = subprocess.run(["/bin/bash", sp, "send"], capture_output=True, env=env, timeout=60)
        else:
            with open(sp, "rb") as fin:
                r = subprocess.run(["/bin/sh", "-c", tc], stdin=fin, capture_output=True, env=env, timeout=60)
        names = []
        if r.returncode == 0:
            try:
                names = [i.name for i in tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r|")]
            except tarfile.TarError:
                names = ["<unreadable>"]
        ok = r.returncode == want and (want != 0 or names == ["RECEIPT.json", "SHA256SUMS", "s0/f.npz", "a3/boot/b1.npz"])
        if how in ("uesc", "uvkey"):
            ok = ok and b"\\u escape" in r.stderr
        if how == "ro":
            ok = ok and b"cannot be unset" in r.stderr
        print("4. send probe %-30s rc=%s members=%s %s" % (name, r.returncode, names, "ok" if ok else "WRONG"))
        if not ok:
            gate("send probe %s: rc %s (want %s), members %r %s" % (name, r.returncode, want, names, r.stderr.decode()[-150:]))


def dest_gate_probes(base, con):
    """Runs the connect's own destination gate (its for-loop, verbatim) on temp directories."""
    st = con.find('  for d in "${DESTS[@]}"; do\n')
    en = con.find("\n  done\n", st)
    if st < 0 or en < 0 or con.count('  for d in "${DESTS[@]}"; do\n') != 1 or len(re.findall(r'\bfor d in ', con)) != 1:
        gate("PROBE-REWRITE dest gate: the connect's destination gate block was not found exactly once (%d x)"
             % con.count('  for d in "${DESTS[@]}"; do\n'))
        return
    block = con[st:en + len("\n  done\n")]
    cases = [("parent 0700, empty dests", None, 0), ("parent 0755", ("parent", 0o755), 3), ("parent 0770", ("parent", 0o770), 3),
             ("dest 0775", ("s0", 0o775), 3), ("dest not empty", "nonempty", 3), ("dest a symlink", "link", 3),
             ("dest missing", "missing", 3), ("parent group-readable 0750", ("parent", 0o750), 3),
             ("dests through a linked parent", "linkparent", 3), ("dest unlistable 0300", ("s0", 0o300), 3)]
    for name, how, want in cases:
        d = tempfile.mkdtemp(prefix="g", dir=base)
        parent = os.path.join(d, "ki113-rebuild")
        os.mkdir(parent, 0o700)
        d0, d3 = os.path.join(parent, "stage0"), os.path.join(parent, "a3")
        os.mkdir(d0, 0o700)
        os.mkdir(d3, 0o700)
        if isinstance(how, tuple):
            os.chmod({"parent": parent, "s0": d0}[how[0]], how[1])
        elif how == "nonempty":
            open(os.path.join(d3, "x"), "w").write("x")
        elif how == "link":
            os.rmdir(d0)
            os.mkdir(os.path.join(d, "real"), 0o700)
            os.symlink(os.path.join(d, "real"), d0)
        elif how == "missing":
            os.rmdir(d3)
        a0, a3 = d0, d3
        if how == "linkparent":
            os.symlink(parent, os.path.join(d, "lnk"))
            a0, a3 = os.path.join(d, "lnk", "stage0"), os.path.join(d, "lnk", "a3")
        script = 'ME=$(/usr/bin/id -u); STAT=/usr/bin/stat; DESTS=(%s %s)\n%secho GATE-PASSED\n' % (a0, a3, block)
        r = subprocess.run(["/bin/bash", "-c", script], capture_output=True, text=True, timeout=30)
        ok = r.returncode == want and (("GATE-PASSED" in r.stdout) == (want == 0))
        print("4. connect dest gate %-26s rc=%s %s" % (name, r.returncode, "ok" if ok else "WRONG"))
        if not ok:
            gate("connect destination gate %s: rc %s (want %s) %s" % (name, r.returncode, want, r.stdout.strip()[-120:]))


try:
    body()
except Exception as e:   # fail closed: one RESULT line
    print("RESULT: %s%sSTOP (exception %s: %s)" % ("TRIAL " if TRIAL else "", SNAPTAG, type(e).__name__, str(e)[:300]))
    sys.exit(1)
if TRIAL:
    print("RESULT: TRIAL %s%s" % (SNAPTAG, "CLEAR" if not gates else "STOP (%d gates)" % len(gates)))
else:
    print("RESULT: %s%s" % (SNAPTAG, "CLEAR" if not gates else "STOP (%d gates)" % len(gates)))
sys.exit(0 if not gates else 1)
