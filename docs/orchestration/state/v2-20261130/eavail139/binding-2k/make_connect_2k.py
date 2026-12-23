#!/usr/bin/env python3
"""Step 2k at DEF 139: write the prep job's connect, eav139_2k_prep_connect.sh, from order 3's GENERATED job connect
(../binding-order3/eav139_order3_connect.sh, at PARENT_SHA256), by COUNTED block replacements. Every sha and size is
computed here from committed files; none is typed.

    python3 -I -B make_connect_2k.py --out eav139_2k_prep_connect.sh     write (refuses an existing file)
    python3 -I -B make_connect_2k.py --check eav139_2k_prep_connect.sh   exit 1 on any drift

Each replacement names a first and a last line of the parent, each matched EXACTLY once as a whole line (the last line
is the first match at or after the first), and the inclusive block between them is replaced. Every parent line outside
the named blocks is kept byte for byte, in order (test_connect_2k.py checks this). The local gates, the fleet power
predicate, the cert, the awake block, the EAV139_LOG, the squeue fence with its exemptions, the sacct fence, the
showquota rule, the purge-age listing, the m3246_g balance gate, the sacct registration and the remote stat + re-hash of
the products therefore stay order 3's reviewed code.

What the blocks change (BLOCKS below, in parent order):
  header     the usage text;
  constants  B (this package), the job root, name, limit, NEED_BYTES, the config, the pinned files;
  gates-echo the local-gates line names this job;
  paths      the canonical and purge-age path lists come from config-139.json (the inputs pvl_ratios.py reads: the
             npz, the recorded central value, the reference, the vertices), each a regular file (no env script: the
             launcher activates root_6_28 itself, make_prep139.py E7);
  jobscript  no job script is written: sbatch --test-only reads the committed launcher from stdin with the job's flags;
  deploy     the job root must NOT exist: mkdir under umask 077, then the deploy clone at M; binding-files.sha256 in;
  remote-sha every pinned file re-hashed in the deploy;
  gate-comment the gate's comment names the launcher's long forms;
  gate-binds the m3246_g gate wants the launcher's long forms #SBATCH --account=m3246_g and --constraint=gpu, each
             exactly once, and no -A/-C or other --account/--constraint line (12-15: the job is on one m3246_g gpu node);
  nodes      the gate reads the launcher's #SBATCH --nodes=<n> (gate-arg names the launcher);
  submit     sbatch the deploy's launcher with <deploy> <M> <ROOT>/out;
  fetch-tar  a listing of every entry of <ROOT>/out, then its small files only (prep/ JSONs, inventory/ JSONL,
             logs/), each member under 64 MiB;
  evidence   the prep's own lines in stdout and stderr, the listing against the fetch, the content of every ratio
             file (the rung grid from pvl_lib.py) against config-139.json and the job's sha256 listing;
  final-echo every input re-hashed on the remote at its config pin, after the job.

The job is ratios only (DIR-RULING-2K-RATIOS-ONLY-20261214; make_prep139.py E6). It refuses unless config-139.json is
committed and is make_pvl_config139.py's output on the tracked order 3 receipt it records: that file exists only after
order 3's FETCH commits its receipt. --check compares bytes and wants the exec bit.
"""
import argparse
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
K = "docs/orchestration/state/v2-20261130/eavail139/binding-2k"
F0 = "docs/orchestration/state/v2-20261130/eavail139/binding-f0-ratios"
PARENT = "docs/orchestration/state/v2-20261130/eavail139/binding-order3/eav139_order3_connect.sh"
PARENT_SHA256 = "b39bf579b9ec073310fe66561e49f389806583e018a450941bff3142b6a33fc0"   # 12-17: order3 rev 11 (C-NULL = C1 branches, read-1 fixes) merged under KI 122/123/129; was d73632b0 (12-16: KI 122/123/129 + their reads 1-2 (ssh_live supervision, rec records, [STOP] scan); was 521422ec (12-15, the m3246_g node))
OUT_NAME = "eav139_2k_prep_connect.sh"
CONFIG = f"{K}/config-139.json"
LAUNCHER = f"{K}/sbatch_pvl_prep139.sh"
ROOT = "/pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215"      # a label, not a date promise
NAME = "eav139_pvl139"
LIMIT, LIMIT_S = "00:20:00", "1200"
RUNG = "L-5D-PV"
DEPLOY_SIZE = HERE / "receipts/local-20261214/deploy-size.txt"
OUT_BYTES = 64 * 2 ** 20     # the prep's outputs: L-5D-PV's ratio files were 13.8 MB at 135 (pv-ladder RUN.md:104)
# the files the job runs from its deploy clone at M (the launcher, its config, C-DEF and its imports, the guard,
# pvl_ratios.py and its imports); the connect checks each one locally and on the remote
JOB_FILES = [LAUNCHER, CONFIG, f"{K}/check_def139_inputs.py", f"{F0}/f0_ratio139.py", f"{F0}/ratio_guard139.py",
             "nd-unfolding/s5e_deform.py", "nd-unfolding/mnv_guarded_run.py", "nd-unfolding/pv-ladder/pvl_ratios.py",
             "nd-unfolding/pv-ladder/pvl_lib.py", "3d-unfolding/genie/gen5d_to_rootpreds.py",
             "nd-unfolding/xsec_nd.py"]    # pvl_lib.py:248 imports it inside closure_inputs (not on the ratios path)


class Stop(Exception):
    pass


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def deploy_bytes(text: str) -> int:
    """make_connect_order3.deploy_bytes, on this package's own measurement."""
    kv = {}
    for line in text.splitlines():
        if line and not line.startswith("#"):
            k, v = line.replace(":", " ").split()[:2]
            kv[k] = int(v)
    return (kv["size-pack"] + kv["size"]) * 1024 + kv["tree_bytes"]


def files_sha(repo: Path) -> str:
    rows = []
    for rel in JOB_FILES:
        p = repo / rel
        if not p.is_file() or p.is_symlink():
            raise Stop(f"{rel}: not a regular committed file" + (" (config-139.json comes after order 3's FETCH)"
                                                                  if rel == CONFIG else ""))
        rows.append(f"{sha256(p.read_bytes())} {rel}")
    return "\n".join(rows)


def rung_grid(repo: Path):
    """(AXES, FINE) of the rung, read from pvl_lib.py's literals by ast (pvl_ratios.py writes axes = RUNGS[rung][1]
    and edges = FINE[axis]; row_weight wants one r per cell of FINE on those axes)."""
    tree = ast.parse((repo / "nd-unfolding/pv-ladder/pvl_lib.py").read_text())
    lit = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            lit[node.targets[0].id] = node.value
    fine = ast.literal_eval(lit["FINE"])
    axes5 = ast.literal_eval(lit["AXES5"])
    rungs = lit["RUNGS"]
    row = [v for k, v in zip(rungs.keys, rungs.values) if ast.literal_eval(k) == RUNG]
    if len(row) != 1 or not isinstance(row[0], ast.Tuple) or len(row[0].elts) != 3:
        raise Stop(f"pvl_lib.RUNGS has no single 3-tuple row {RUNG}")
    ax = row[0].elts[1]
    axes = axes5 if isinstance(ax, ast.Name) and ax.id == "AXES5" else ast.literal_eval(ax)
    return [str(a) for a in axes], {a: [float(x) for x in fine[a]] for a in axes}


def vertex_names(cfg: dict) -> list:
    v = cfg.get("vertices")
    if not isinstance(v, dict) or not v or not all(re.fullmatch(r"[a-z][a-z0-9_]*", n) for n in v):
        raise Stop("config-139.json has no plain vertices")
    return sorted(v)


HEADER = f"""# STEP 2k at DEF 139: the PV prep job's connects (binding-2k/README.md). One compute job, on one gpu debug node for at most
# 20 min: pvl_ratios.py for rung {RUNG} (ratios only, DIR-RULING-2K-RATIOS-ONLY-20261214). GENERATED by make_connect_2k.py
# from order 3's generated job connect (../binding-order3/eav139_order3_connect.sh), by counted block replacements;
# every other line is that connect's. The job root is NEW: this connect makes it (refuse-if-exists).
#   submit OUT M   local gates; the cert; the fence (no job of ours pending or running; no unlogged eav139_ job);
#                  showquota (used + NEED_BYTES + one display unit must stay <= 90%); every input pvl_ratios.py reads
#                  (config-139.json) refused if missing, not a regular file, or if any path component is a symlink; the
#                  PURGE-AGE listing (stat-only atimes; any within 7 days of the 56-day purge window refuses); sbatch
#                  --test-only; the job root made (it must not exist) and the deploy clone at M in it; every pinned file
#                  checked by sha256 on the remote; the m3246_g gate; one gpu debug job, logged in EAV139_LOG, and its squeue row.
#   fetch JID OUT M  the job's sacct row (QOS gpu_debug, account m3246_g) and its step rows; stdout and stderr; a listing of every entry of
#                  <ROOT>/out and a tar of its small files (prep/*.json, inventory/*.jsonl, logs/*.log; never deploy/);
#                  every [STOP] line printed verbatim; the evidence: one config line at the committed config's sha256
#                  and one prep rc=0 line, no refusal in stdout or stderr, both inventories, the listing equal to the
#                  fetch, every ratio file the config implies and no other, each a usable pvl-ratio/1 file at the job's
#                  listed and the fetched sha256, ratios.json at the config's and the connect's pins; then each product
#                  re-hashed on the remote, and every input re-hashed on the remote at the config's pin.
# Nothing outside the job root is written on NERSC. No CFS path is touched.
# Exit codes: 0 OK; 2 usage; 3 a local gate (incl. power, D1); 4 the cert; 5 the fence; 6 a connect; 7 a remote or local check;
#             8 fetch: the job STOPped (its lines are printed and saved in OUT/STOP-LINES.txt).
"""


def constants(fs: str, need: int) -> str:
    return f"""B={K}
ROOT={ROOT}
NAME={NAME}
LIMIT={LIMIT}
LIMIT_S={LIMIT_S}
NEED_BYTES={need}
PURGE_DAYS=56
PURGE_MARGIN_DAYS=7
CFG=$B/config-139.json
# every file this connect pins, with its sha256 (filled by make_connect_2k.py from the committed files)
FILES_SHA="{fs}"
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)
SBT=$B/sbatch_pvl_prep139.sh
# the job's sbatch flags (the launcher's usage line); --output/--error in the job root, which the deploy step makes
SBOPTS="--qos=debug --time=$LIMIT --job-name=$NAME --output=$ROOT/job-%j.out --error=$ROOT/job-%j.err"
"""


PATHS = r"""  # pscratch inputs only (no CFS path anywhere): what pvl_ratios.py reads (config-139.json); the launcher sources no env script (E7)
  PATHS=$(cd "$R" && python3 -I -B -c '
import json, re, sys
d, rung = json.load(open(sys.argv[1])), sys.argv[2]
r = d["rungs"][rung]
ps = {"/pscratch/sd/j/josephrb", r["npz"]["path"], r["nc"]["e"]["path"], d["reference"]["path"]}
ps |= {v["path"] for v in d["vertices"].values()}
bad = [p for p in ps if not isinstance(p, str) or not p.startswith("/pscratch/") or not re.fullmatch(r"[A-Za-z0-9._/+-]+", p)
       or any(c in ("", ".", "..") for c in p[1:].split("/"))]      # plain: the list is word-split unquoted below
sys.exit("non-pscratch or non-canonical path %r" % bad[0]) if bad else print(" ".join(sorted(ps)))' "$CFG" "__RUNG__") \
      || refuse 3 "the path list"
  # read 1 of stages 1+2: each input a REGULAR file (test -f), the scratch parent a directory
  ssh_live "$HOST" "${RB[*]} \"for p in $PATHS; do q=; for c in \\\$(echo \\\$p | tr / ' '); do q=\\\$q/\\\$c; test -L \\\$q && { echo SYMLINK-COMPONENT \\\$q; exit 1; }; done; test \\\$q = \\\$p || { echo WALK-FAILED \\\$p; exit 1; }; test -e \\\$p || { echo MISSING \\\$p; exit 1; }; { test \\\$p = /pscratch/sd/j/josephrb && test -d \\\$p || test -f \\\$p; } || { echo NOT-A-REGULAR-FILE \\\$p; exit 1; }; done\"" \
      < /dev/null > "$OUT/canonical.txt" 2>&1 || refuse 7 "an input is missing, not a regular file, or not canonical; see canonical.txt"
  # the purge-age listing: stat-only atimes (stat does not move atime) of every input
  REUSED=
  for p in $PATHS; do [ "$p" = /pscratch/sd/j/josephrb ] || REUSED="$REUSED${REUSED:+ }$p"; done
  [ -n "$REUSED" ] || refuse 3 "the reused list is empty"
""".replace("__RUNG__", RUNG)

# the config-139 input rows (path, pin) the job reads, one per line as sha256sum prints them; used before the job
# (JOBSCRIPT) and after it (FINAL_ECHO), so both re-hash the same list. Read 1: two pins for one path refuse.
INPUT_ROWS = r"""import json, re, sys
d, rung = json.load(open(sys.argv[1])), sys.argv[2]
r = d["rungs"][rung]
pairs = [(r["npz"]["path"], r["npz"]["sha256"]), (r["nc"]["e"]["path"], r["nc"]["e"]["sha256"]), (d["reference"]["path"], d["reference"]["sha256"])]
pairs += [(v["path"], v["sha256"]) for v in d["vertices"].values()]
rows = dict(pairs)
two = sorted(p for p in rows if len({s for q, s in pairs if q == p}) > 1)   # read 1: one path with two pins never collapses to one
two and sys.exit("an input path has two different pins: %r" % two[:1])
bad = [p for p in rows if not re.fullmatch(r"/pscratch/[A-Za-z0-9._/+-]+", p) or not re.fullmatch(r"[0-9a-f]{64}", rows[p])]
sys.exit("an input row is not plain %r" % bad[:1]) if bad else print("".join("%s  %s\n" % (rows[p], p) for p in sorted(rows)), end="")"""

JOBSCRIPT = r"""  # KI 129 (read 2's SUBMIT residual): every input at its config-139.json pin BEFORE the job, re-hashed on the remote after
  # the purge-age listing above (a read moves atime), so a wrong-bytes input refuses here, not in a debug allocation
  (cd "$R" && python3 -I -B -c '
__INPUT_ROWS__' \
      "$CFG" "__RUNG__") > "$OUT/inputs-pre.sha256" || refuse 3 "the input list"
  PRE=$(awk '{ printf "%s ", $2 }' "$OUT/inputs-pre.sha256")
  ssh_live "$HOST" "${RB[*]} \"sha256sum -- $PRE\"" \
      < /dev/null > "$OUT/inputs-pre-remote.sha256" 2> "$OUT/inputs-pre-remote.err" || refuse 6 "the remote input sha256 before the job failed; see inputs-pre-remote.err"
  cmp -s "$OUT/inputs-pre.sha256" "$OUT/inputs-pre-remote.sha256" || refuse 7 "an input is not at its config-139.json pin before the job"
  printf '%s\n' "$FILES_SHA" | awk 'NF == 2 { print $1 "  " $2 }' > "$OUT/binding-files.sha256" || refuse 3 "binding-files.sha256"
  # no job script is written: the job runs the deploy's committed launcher (pinned above); --test-only reads it from stdin
  ssh_live "$HOST" "${RB[*]} \"sbatch --test-only $SBOPTS\"" < "$R/$SBT" > "$OUT/test-only.txt" 2>&1 \
      || refuse 6 "sbatch --test-only refused the job; see test-only.txt"
""".replace("__RUNG__", RUNG).replace("__INPUT_ROWS__", INPUT_ROWS)

DEPLOY = r"""  # the job root must NOT exist (a fresh root per job): mkdir (never -p) under umask 077 in its existing, link-free
  # parent, then the deploy clone at M. Read 2 (order 3): each compound test carries its own `|| exit 9`
  ssh_live "$HOST" "${RB[*]} \"set -eC; umask 077; P=\\\$(dirname $ROOT); test -d \\\$P && test ! -L \\\$P || exit 9; \
      test ! -e $ROOT && test ! -L $ROOT || exit 9; mkdir $ROOT; \
      git clone -q https://github.com/josephbaileyy/MINERvA-OmniFold.git $ROOT/deploy; \
      git -C $ROOT/deploy -c advice.detachedHead=false checkout -q $M; \
      test \\\"\\\$(git -C $ROOT/deploy rev-parse HEAD)\\\" = $M; st=\\\$(git -C $ROOT/deploy status --porcelain); test -z \\\"\\\$st\\\"\"" \
      < /dev/null > "$OUT/deploy.txt" 2>&1 || refuse 6 "the job root exists, or its making or the deploy clone failed; see deploy.txt"
  ssh_live "$HOST" "${RB[*]} \"set -eC; test -d $ROOT && test ! -L $ROOT || exit 9; cat > $ROOT/binding-files.sha256\"" \
      < "$OUT/binding-files.sha256" > "$OUT/put-files.txt" 2>&1 || refuse 6 "writing binding-files.sha256 failed"
"""

REMOTE_SHA = r"""  ssh_live "$HOST" "${RB[*]} \"set -e; cd $ROOT/deploy; sha256sum $(printf '%s\n' "$FILES_SHA" | awk 'NF == 2 { printf "%s ", $2 }')\"" \
      < /dev/null > "$OUT/remote-sha.txt" 2>&1 || refuse 6 "the remote sha256 failed; see remote-sha.txt"
  python3 -I -B -c '
import sys
files, out = sys.argv[1:3]
want = {rel: sha for sha, rel in (l.split() for l in files.splitlines() if l.strip())}
got = dict(reversed(l.split("  ", 1)) for l in open(out).read().splitlines())
sys.exit(0 if got == want else "remote digests differ: %s" % sorted(set(got.items()) ^ set(want.items()))[:4])' \
      "$FILES_SHA" "$OUT/remote-sha.txt" > "$OUT/remote-sha-check.txt" 2>&1 || refuse 7 "$(tail -1 "$OUT/remote-sha-check.txt")"
"""

GATE_BINDS = r"""for want, short in (("#SBATCH --account=m3246_g", "#SBATCH -A"), ("#SBATCH --constraint=gpu", "#SBATCH -C")):
    if sb.count(want) != 1 or any((l.startswith(want.split("=", 1)[0]) or l.startswith(short)) and l != want for l in sb):
        sys.exit("the launcher does not bind exactly %r" % want)
"""
CPU_NODES = r"""nodes = [l.split("=", 1)[1] for l in sb if l.startswith("#SBATCH --nodes=") and len(l.split()) == 2]
"""
CPU_MSG = r"""    sys.exit("the launcher has no single #SBATCH --nodes=<n> line")
"""
CPU_ARG = r"""      "$OUT/iris.txt" "$LIMIT_S" "$R/$SBT" > "$OUT/gpu-balance.txt" 2>&1 || refuse 7 "gpu balance: $(tail -1 "$OUT/gpu-balance.txt")"
"""
SUBMIT = r"""  raw=$(ssh_live "$HOST" "${RB[*]} \"sbatch --parsable $SBOPTS $ROOT/deploy/$SBT $ROOT/deploy $M $ROOT/out\"" < /dev/null 2> "$OUT/submit.err") && s=0 || s=$?
"""

FETCH_TAR = r"""  # every entry of <ROOT>/out, of every type and size (read 1 of stages 1+2): the evidence compares it with the fetch
  ssh_live "$HOST" "${RB[*]} \"test -d $ROOT/out && test ! -L $ROOT/out || exit 1; cd $ROOT/out || exit 1; find . -mindepth 1 -printf '%y|%s|%P\\\\n'\"" \
      < /dev/null > "$OUT/out-listing.txt" 2> "$OUT/out-listing.err" || refuse 6 "the listing of the job's out/ failed; see out-listing.err"
  # small files only, from <ROOT>/out: prep/ (*.json), inventory/ (*.jsonl) and logs/ (*.log); deploy/ is never
  # listed. Every level checked not a link; every collection step's status kept (exit 9)
  ssh_live "$HOST" "${RB[*]} \"test -d $ROOT && test ! -L $ROOT || exit 1; test -d $ROOT/out && test ! -L $ROOT/out || exit 1; \
      cd $ROOT/out || exit 1; FL=\\\$(mktemp $ROOT/fetch-list.XXXXXX) || exit 9; \
      for d in prep inventory logs; do test ! -L \\\$d || exit 9; test -e \\\$d || continue; test -d \\\$d || exit 9; \
        find ./\\\$d -maxdepth 4 -type f \\\\( -name '*.json' -o -name '*.jsonl' -o -name '*.log' \\\\) -size -64M -print0 >> \\\$FL || exit 9; done; \
      tar --null --no-recursion -T \\\$FL -cf -; trc=\\\$?; rm -f -- \\\$FL; exit \\\$trc\"" \
      < /dev/null > "$OUT/out.tar" 2> "$OUT/tar.err" || refuse 6 "the tar failed; see tar.err"
  mkdir -m 700 "$OUT/out" || refuse 3 "OUT/out"
  python3 -I -B -c '
import os, sys, tarfile
dest = sys.argv[2]
DIRS = {"prep": (".json",), "inventory": (".jsonl",), "logs": (".log",)}
with tarfile.open(sys.argv[1]) as t:
    for m in t.getmembers():
        # "./" + plain relative components that resolve under OUT/out (binding 3 M11, ported); each member < 64 MiB
        n = m.name[2:] if m.name.startswith("./") else None
        if n is None or not m.isreg() or not n or os.path.isabs(n) or n.startswith(".") or m.size >= 64 << 20 \
                or any(c in ("", ".", "..") for c in n.split("/")) or n.count("/") > 4 or "/" not in n \
                or n.split("/")[0] not in DIRS or not n.endswith(DIRS[n.split("/")[0]]) \
                or not os.path.realpath(os.path.join(dest, n)).startswith(os.path.realpath(dest) + os.sep):
            sys.exit("REFUSED: tar member %r" % m.name)
        os.makedirs(os.path.join(dest, os.path.dirname(n)), mode=0o700, exist_ok=True)
        src = t.extractfile(m)
        fd = os.open(os.path.join(dest, n), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)
        with os.fdopen(fd, "wb") as f:
            while True:
                b = src.read(1 << 22)
                if not b:
                    break
                f.write(b)' "$OUT/out.tar" "$OUT/out" > "$OUT/extract.txt" 2>&1 || refuse 7 "extract: $(tail -1 "$OUT/extract.txt")"
"""

EVIDENCE = r"""  # the evidence (read 1 of stages 1+2, made strict): exactly ONE config line, at the COMMITTED config's sha256, and
  # ONE prep rc= line, rc=0, over stdout AND stderr; no refusal, failed step or [STOP] in either; both inventories; the
  # listing of <ROOT>/out equal to the fetch (files and sizes; no link or other type); the ratio files exactly tune_v1,
  # each config vertex, its _sq fallback and ratios.json, each fetched at the sha256 the job listed, each a usable
  # pvl-ratio/1 file (the axes, the edges and one finite positive r per cell: pvl_lib.row_weight's terms); ratios.json
  # at the config's input pins and the connect's code pins; then every product re-hashed ON THE REMOTE
  (cd "$R" && python3 -I -B -c '
import hashlib, json, math, os, re, sys
cfg_path, out, jout, jerr, plist, rung, listing, files_sha = sys.argv[1:9]
AXES, FINE = json.loads(sys.argv[9]), json.loads(sys.argv[10])
NC = 1
for a in AXES:
    NC *= len(FINE[a]) - 1
cb = open(cfg_path, "rb").read(); cfg = json.loads(cb)
pins = {rel: s for s, rel in (l.split() for l in files_sha.splitlines() if l.strip())}
H = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
bad = []
lines = open(jout).read().splitlines()
both = lines + open(jerr).read().splitlines()
U = r"20\d\d-[01]\d-[0-3]\dT[0-2]\d:[0-5]\d:[0-5]\dZ"
if [l for l in both if l.startswith("[pvl] config-139 sha256 ")] != ["[pvl] config-139 sha256 " + hashlib.sha256(cb).hexdigest()]:
    bad.append("not exactly one [pvl] config-139 sha256 line, at the committed config")
rl = [l for l in both if l.startswith("[pvl] prep rc=")]
if len(rl) != 1 or not re.fullmatch(r"\[pvl\] prep rc=0 end=" + U, rl[0]):
    bad.append("not exactly one [pvl] prep rc= line, or it is not rc=0")
if any(l.startswith("[pvl] refusing") or l.startswith("[STOP]") or re.fullmatch(r"\[pvl\] \S+ \S+ failed", l) for l in both):
    bad.append("job.out or job.err holds a [pvl] refusing, failed or [STOP] line")
fetched = set()
for dp, _dn, fn in os.walk(out):
    fetched |= {os.path.relpath(os.path.join(dp, f), out) for f in fn}
ent = {}
for l in open(listing).read().splitlines():
    f3 = l.split("|", 2)
    if len(f3) != 3 or not f3[1].isdigit() or f3[2] in ent:
        bad.append("a malformed or repeated listing row %r" % l)
        continue
    ent[f3[2]] = (f3[0], int(f3[1]))
top = {p for p in ent if "/" not in p}
if not top <= {"prep", "inventory", "logs", "tmp"} or any(ent[d][0] != "d" for d in top):
    bad.append("<ROOT>/out holds %s, not only the directories prep, inventory, logs and tmp" % sorted(top)[:6])
listed_files = set()
for p, (ty, size) in ent.items():
    if p.split("/")[0] == "tmp":
        continue
    if ty not in ("d", "f"):
        bad.append("<ROOT>/out/%s is of type %s, not a file or a directory" % (p, ty))
    elif ty == "f":
        listed_files.add(p)
        if p in fetched and os.path.getsize(os.path.join(out, p)) != size:
            bad.append("%s: fetched %d bytes, listed %d" % (p, os.path.getsize(os.path.join(out, p)), size))
if listed_files != fetched:
    bad.append("the fetch is not every file of <ROOT>/out: %s" % sorted(listed_files ^ fetched)[:4])
INV = {"inventory/prep-cdef.jsonl": ("pvl:prep-cdef", "__K__/check_def139_inputs.py", ("child-systemexit:0",)),
       "inventory/prep-ratios-%s.jsonl" % rung: ("pvl:prep-ratios-%s" % rung, "nd-unfolding/pv-ladder/pvl_ratios.py", ("child-systemexit:0",))}
for inv, (label, script, outcomes) in INV.items():
    if inv not in fetched or os.path.getsize(os.path.join(out, inv)) == 0:
        bad.append("no %s record" % inv)
        continue
    try:
        recs = [json.loads(l) for l in open(os.path.join(out, inv)).read().splitlines()]
    except ValueError:
        recs = []
    # read 2: ONE mnv_guard_inventory/1 record (one guarded process), its label, the pinned script, guard installed,
    # no refusal site, a success outcome (mnv_guarded_run.py: a failed append makes the step itself fail)
    if len(recs) != 1 or not isinstance(recs[0], dict) or recs[0].get("schema") != "mnv_guard_inventory/1" \
            or recs[0].get("label") != label or recs[0].get("script_sha256") != pins.get(script) \
            or recs[0].get("guard_installed") is not True or recs[0].get("refusal_site") is not None \
            or recs[0].get("outcome") not in outcomes:
        bad.append("%s is not one successful guarded %s record at the pinned script" % (inv, label))
got_files = {f[len("prep/"):] for f in fetched if f.startswith("prep/")}
if not all(re.fullmatch(r"[A-Za-z0-9._/-]+", f) for f in got_files):      # plain, before any path reaches a shell
    bad.append("a fetched file name is not plain")
names = sorted(cfg["vertices"])
want = {"tune_v1.json", "ratios.json"} | {n + ".json" for n in names} | {n + "_sq.json" for n in names}
if got_files != {"ratios/%s/%s" % (rung, f) for f in want}:
    bad.append("prep/ holds %s, not exactly the ratio files the config implies" % sorted(got_files)[:6])
listed = {}
for l in lines:
    m = re.fullmatch(r"([0-9a-f]{64})  \./(\S+)", l)
    if m:
        if m.group(2) in listed:
            bad.append("the job lists %s twice" % m.group(2))
        listed[m.group(2)] = m.group(1)
if set(listed) != got_files:
    bad.append("the job listing names %s, not the fetched files" % sorted(set(listed) ^ got_files)[:4])
digest = {}
for f in sorted(got_files):
    digest[f] = H(os.path.join(out, "prep", f))
    if listed.get(f) != digest[f]:
        bad.append("%s: fetched %s, the job listed %s" % (f, digest[f], listed.get(f)))
rd = os.path.join(out, "prep", "ratios", rung)
def load(f):
    try:
        d = json.load(open(os.path.join(rd, f)))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}
def usable(rec, name):          # pvl_lib.row_weight: the axes and one finite positive r per cell; pvl_ratios edges
    r = rec.get("r")
    return rec.get("schema") == "pvl-ratio/1" and rec.get("vertex") == name and rec.get("axes") == AXES \
        and rec.get("edges") == {a: FINE[a] for a in AXES} and isinstance(r, list) and len(r) == NC \
        and all(type(x) in (int, float) and math.isfinite(x) and x > 0 for x in r)
fin = lambda x: type(x) in (int, float) and math.isfinite(x) and x > 0
num = lambda x: type(x) in (int, float) and math.isfinite(x)
close = lambda a, b: abs(a - b) <= 1e-12 * max(1.0, abs(a), abs(b))
STRIDE = {}
_s = 1
for _a in reversed(AXES):
    STRIDE[_a] = _s
    _s *= len(FINE[_a]) - 1
def pz_hi(i):                   # the upper p_parallel edge of the cell (C order on AXES, pvl_lib.flat_index)
    return FINE["pz"][(i // STRIDE["pz"]) % (len(FINE["pz"]) - 1) + 1]
R = load("ratios.json")
rc = cfg["rungs"][rung]
pin = lambda s: {"path": s["path"], "sha256": s["sha256"]}
wi = {"npz": pin(rc["npz"]), "cv": pin(rc["nc"]["e"]), "reference": pin(cfg["reference"])}
wi.update({n: pin(cfg["vertices"][n]) for n in names})
code = {"pvl_ratios.py": pins.get("nd-unfolding/pv-ladder/pvl_ratios.py"), "pvl_lib.py": pins.get("nd-unfolding/pv-ladder/pvl_lib.py")}
if R.get("schema") != "pvl-ratios/1" or R.get("rung") != rung or R.get("inputs") != wi or R.get("axes") != AXES \
        or R.get("n_cells") != NC or R.get("code") != code:
    bad.append("ratios.json: schema, rung, axes, n_cells, inputs or code are not the pins of config-139.json and this connect")
V = R.get("vertices") if isinstance(R.get("vertices"), dict) else {}
if set(V) != {"tune_v1"} | set(names) | {n + "_sq" for n in names}:
    bad.append("ratios.json names vertices %s" % sorted(V))
for v, row in V.items():
    f = "ratios/%s/%s" % (rung, row.get("ratio_file") if isinstance(row, dict) else None)
    if not isinstance(row, dict) or row.get("ratio_file") != v + ".json" or digest.get(f) != row.get("ratio_sha256"):
        bad.append("ratios.json row %s is not its fetched file" % v)
t1 = load("tune_v1.json")
if not usable(t1, "tune_v1") or t1.get("identity") is not True or any(x != 1 for x in t1["r"]):
    bad.append("tune_v1.json is not the identity ratio on the rung grid")
P = R.get("prior_truth_weight")
if not (isinstance(P, list) and len(P) == NC and all(num(x) and x >= 0 for x in P)):
    bad.append("ratios.json has no prior_truth_weight on the rung grid")
    P = None
for n in names:
    r, s = load(n + ".json"), load(n + "_sq.json")
    if not usable(r, n) or r.get("source") != wi[n] or r.get("reference") != wi["reference"] or not fin(r.get("k")):
        bad.append("%s.json is not a usable ratio of the config vertex at its pins" % n)
    if not usable(s, n + "_sq") or s.get("fallback_of") != n or not fin(s.get("k")) \
            or s.get("base_ratio_sha256") != digest.get("ratios/%s/%s.json" % (rung, n)):
        bad.append("%s_sq.json is not a usable fallback of %s.json" % (n, n))
    # read 2 of stages 1+2: what row_weight and the (B) table read beyond the shape. pz is on the axes of this rung, so
    # pvl_ratios.py writes no truth_cut; a config pz_max is applied to cells (pz_max_cells) and every cell whose upper
    # p_parallel edge exceeds it is unassigned (r = 1). The row rho and label give r = rho*k, _sq r = rho^2*k2 on
    # the assigned (fine/coarse) cells and 1 elsewhere, and k, k2 keep the prior truth weight (pvl_lib.normalize).
    row = V.get(n) if isinstance(V.get(n), dict) else {}
    pzm = cfg["vertices"][n].get("pz_max")
    rho, lab = row.get("rho"), row.get("label")
    if any("truth_cut" in d for d in (r, s)) or ("pz_max_cells" in r) != (pzm is not None) \
            or (pzm is not None and r.get("pz_max_cells") != float(pzm)):
        bad.append("%s: a truth cut, or pz_max_cells not the config pz_max" % n)
    elif not (isinstance(rho, list) and isinstance(lab, list) and len(rho) == NC and len(lab) == NC
              and all(num(x) for x in rho) and set(lab) <= {"fine", "coarse", "noisy", "off"}) \
            or row.get("k") != r.get("k") or not (usable(r, n) and usable(s, n + "_sq") and fin(s.get("k"))):
        bad.append("ratios.json row %s: no rho/label on the grid, or k unlike its file" % n)
    else:
        A = [x in ("fine", "coarse") for x in lab]
        k, k2, rv, sv = r["k"], s["k"], r["r"], s["r"]
        if not all((close(rv[i], rho[i] * k) and close(sv[i], rho[i] ** 2 * k2)) if A[i] else (rv[i] == 1 and sv[i] == 1)
                   for i in range(NC)):
            bad.append("%s.json / %s_sq.json: r is not rho*k / rho^2*k2 on the assigned cells and 1 elsewhere" % (n, n))
        if pzm is not None and any(A[i] for i in range(NC) if pz_hi(i) > float(pzm)):
            bad.append("%s: a cell above pz_max %s is assigned" % (n, pzm))
        if P is not None:
            w = sum(P[i] for i in range(NC) if A[i])
            d1 = sum(P[i] * rho[i] for i in range(NC) if A[i])
            d2 = sum(P[i] * rho[i] ** 2 for i in range(NC) if A[i])
            if not (w > 0 and d1 > 0 and d2 > 0 and abs(k - w / d1) <= 1e-9 * k and abs(k2 - w / d2) <= 1e-9 * k2):
                bad.append("%s: k or k2 does not keep the prior truth weight" % n)
    fb = V.get(n, {}).get("fallback") if isinstance(V.get(n), dict) else None
    if not isinstance(fb, dict) or fb.get("ratio_file") != n + "_sq.json" or fb.get("ratio_sha256") != digest.get("ratios/%s/%s_sq.json" % (rung, n)):
        bad.append("ratios.json row %s does not name its fetched fallback" % n)
with open(plist, "w") as fo:
    fo.write("".join("%s  out/prep/%s\n" % (digest[f], f) for f in sorted(digest)))
with open(plist + ".size", "w") as fo:
    fo.write("".join("%d out/prep/%s\n" % (os.path.getsize(os.path.join(out, "prep", f)), f) for f in sorted(digest)))
print("\n".join(bad) or "EVIDENCE OK: %d ratio files (%s + tune_v1 + ratios.json), %d cells each" % (len(digest), " ".join(names), NC))
sys.exit(1 if bad else 0)' "$CFG" "$OUT/out" "$OUT/job.out" "$OUT/job.err" "$OUT/products.sha256" "__RUNG__" "$OUT/out-listing.txt" "$FILES_SHA" '__AXES__' '__FINE__') \
      > "$OUT/evidence.txt" 2>&1 || refuse 7 "the evidence: $(head -3 "$OUT/evidence.txt")"
"""

FINAL_ECHO = r"""  # every input pvl_ratios.py read, re-hashed ON THE REMOTE after the job, at config-139.json's pin (read 1 of stages 1+2:
  # pvl_ratios.py hashes a path and then reopens it; a replacement after the job's hash would show here)
  (cd "$R" && python3 -I -B -c '
__INPUT_ROWS__' \
      "$CFG" "__RUNG__") > "$OUT/inputs.sha256" || refuse 3 "the input list"
  IN=$(awk '{ printf "%s ", $2 }' "$OUT/inputs.sha256")
  # read 2: each input again walked for a symlinked component and tested a regular file, then hashed (not followed)
  ssh_live "$HOST" "${RB[*]} \"for p in $IN; do q=; for c in \\\$(echo \\\$p | tr / ' '); do q=\\\$q/\\\$c; test -L \\\$q && { echo INPUT-LINK \\\$q; exit 1; }; done; test \\\$q = \\\$p && test -f \\\$p || { echo INPUT-NOT-REGULAR \\\$p; exit 1; }; done; sha256sum -- $IN\"" \
      < /dev/null > "$OUT/inputs-remote.sha256" 2> "$OUT/inputs-remote.err" || refuse 6 "the remote input walk or sha256 failed; see inputs-remote.sha256 and .err"
  cmp -s "$OUT/inputs.sha256" "$OUT/inputs-remote.sha256" || refuse 7 "an input is not at its config-139.json pin after the job"
  echo "$(cat "$OUT/evidence.txt"); remote re-hash of $(grep -c . "$OUT/products.sha256") ratio files and $(grep -c . "$OUT/inputs.sha256") inputs OK"
""".replace("__RUNG__", RUNG).replace("__INPUT_ROWS__", INPUT_ROWS)


# (name, first parent line, last parent line, replacement): parent order; each line matched whole and exactly once
def blocks(fs: str, need: int, grid):
    return [
        ("header", "# EAVAIL139 order 3: the job's connects (ORDER3-BINDING.md). One compute job, on one debug node for at most 30 min:",
         "#             8 fetch: the job STOPped (its lines are printed and saved in OUT/STOP-LINES.txt).", HEADER),
        ("constants", "B=docs/orchestration/state/v2-20261130/eavail139/binding-order3",
         "SBT=$R/$B/eav139_order3.sbatch", constants(fs, need)),
        ("gates-echo", 'echo "local gates passed: order 3 job, $(printf \'%s\\n\' "$FILES_SHA" | grep -c .) pinned files at their shas, M $M, ack $ACK, GO $GO"',
         None, 'echo "local gates passed: 2k prep job, $(printf \'%s\\n\' "$FILES_SHA" | grep -c .) pinned files at their shas, M $M, ack $ACK, GO $GO"\n'),
        ("paths", "  # pscratch inputs only (no CFS path anywhere): the job root, its stage marker and staged/, and A1 (read in place)",
         """print(" ".join(sorted(ps)))' "$INPUTS" "$ROOT") || refuse 3 "the reused list\"""", PATHS),
        ("jobscript", """  printf '%s\\n' "$FILES_SHA" | awk 'NF == 2 { print $1 "  " $2 }' > "$OUT/binding-files.sha256" || refuse 3 "binding-files.sha256\"""",
         '      || refuse 6 "sbatch --test-only refused the job script; see test-only.txt"', JOBSCRIPT),
        ("deploy", "  # the job root was made by the stage connect: it must hold STAGE-PASS.txt and staged/, and no deploy/, inputs.json,",
         """      < "$R/$INPUTS" > "$OUT/put-inputs.txt" 2>&1 || refuse 6 "writing inputs.json failed; see put-inputs.txt\"""", DEPLOY),
        ("remote-sha", "  CODE=", """      > "$OUT/remote-sha-check.txt" 2>&1 || refuse 7 "$(tail -1 "$OUT/remote-sha-check.txt")\"""", REMOTE_SHA),
        ("gate-comment", "  # before sbatch; the job script must bind -A m3246_g and -C gpu, and its HELD node-h (LIMIT_S / 3600 x its #SBATCH -N)",
         None, "  # before sbatch; the launcher must bind --account=m3246_g and --constraint=gpu, and its HELD node-h (LIMIT_S / 3600\n"
               "  # x its #SBATCH --nodes)\n"),
        ("gate-binds", 'for want in ("#SBATCH -A m3246_g", "#SBATCH -C gpu"):',
         '        sys.exit("the job script does not bind exactly %r" % want)', GATE_BINDS),
        ("nodes", 'nodes = [l.split()[2] for l in sb if l.startswith("#SBATCH -N ") and len(l.split()) == 3]', None, CPU_NODES),
        ("nodes-msg", '    sys.exit("the job script has no single #SBATCH -N <n> line")', None, CPU_MSG),
        ("gate-arg", """      "$OUT/iris.txt" "$LIMIT_S" "$OUT/$NAME.sbatch" > "$OUT/gpu-balance.txt" 2>&1 || refuse 7 "gpu balance: $(tail -1 "$OUT/gpu-balance.txt")\"""",
         None, CPU_ARG),
        ("submit", """  raw=$(ssh_live "$HOST" "${RB[*]} \\"sbatch --parsable $ROOT/$NAME.sbatch\\"" < /dev/null 2> "$OUT/submit.err") && s=0 || s=$?""",
         None, SUBMIT),
        ("fetch-tar", "  # small files only, from the job root: the verify and receipt records, the stage marker, and the regular files of",
         """                f.write(b)' "$OUT/out.tar" "$OUT/out" > "$OUT/extract.txt" 2>&1 || refuse 7 "extract: $(tail -1 "$OUT/extract.txt")\"""", FETCH_TAR),
        ("evidence", "  # the evidence (read 1, made strict): each PASS line once and with its exact fields; both verify records row-for-row",
         """      > "$OUT/evidence.txt" 2>&1 || refuse 7 "the evidence: $(head -3 "$OUT/evidence.txt")\"""",
         EVIDENCE.replace("__RUNG__", RUNG).replace("__K__", K).replace("__AXES__", json.dumps(grid[0], separators=(",", ":")))
         .replace("__FINE__", json.dumps(grid[1], separators=(",", ":")))),
        ("stat-comment", "  # every receipt product, and the phi_t.json copy, on the remote now (read 2): each a regular single-link file, not a",
         "  # link, of the receipt's size (stat -c, no -L), then re-hashed; the paths were checked plain above",
         "  # every ratio file on the remote now (read 2, order 3): each a regular single-link file, not a link, of its fetched\n"
         "  # size (stat -c, no -L), then re-hashed; the paths are the job's own plain listing, checked above\n"),
        ("rehash-msg", """  cmp -s "$OUT/products.sha256" "$OUT/products-remote.sha256" || refuse 7 "the remote products or phi_t.json differ from the pins\"""",
         None, """  cmp -s "$OUT/products.sha256" "$OUT/products-remote.sha256" || refuse 7 "the remote ratio files differ from the fetched digests"\n"""),
        ("final-echo", """  echo "$(cat "$OUT/evidence.txt"); remote re-hash of $(grep -c . "$OUT/products.sha256") files (products + phi_t.json) OK\"""",
         None, FINAL_ECHO),
    ]


# RETIRED (the director, STOP-FILE-1223, 2026-12-23): the same line 2 as in order 3's connects (make_connect_order3.py).
# PARENT_SHA256 and the block spans hold the parent without it; the output gets it again.
RETIRED = 'echo "REFUSED: retired 2026-12-23, its work is done and nobody starts it again (the director, STOP-FILE-1223)"; exit 2\n'
SHEBANG = "#!/bin/bash\n"


def unretired(parent: bytes) -> bytes:
    head = (SHEBANG + RETIRED).encode()
    if not parent.startswith(head) or parent.count(RETIRED.encode()) != 1:
        raise Stop(f"{PARENT} does not carry the retirement line exactly once, on line 2")
    return SHEBANG.encode() + parent[len(head):]


def retire(text: str) -> str:
    if not text.startswith(SHEBANG) or RETIRED in text:
        raise Stop("no bash shebang on line 1, or already retired")
    return SHEBANG + RETIRED + text[len(SHEBANG):]


def derive(parent: bytes, fs: str, need: int, grid):
    """Returns (text, spans): spans = [(name, first index, last index)] in the parent's lines."""
    got = sha256(parent)
    if got != PARENT_SHA256:
        raise Stop(f"{PARENT} is {got}, not the pinned {PARENT_SHA256}: re-derive deliberately")
    lines = parent.decode().splitlines(keepends=True)
    bare = [ln.rstrip("\n") for ln in lines]
    spans, prev = [], -1
    for name, first, last, _new in blocks(fs, need, grid):
        hits = [i for i, ln in enumerate(bare) if ln == first]
        if len(hits) != 1:
            raise Stop(f"{name}: its first line occurs {len(hits)} times in the parent, not once")
        i = hits[0]
        if last is None:
            j = i
        else:
            if bare.count(last) != 1:
                raise Stop(f"{name}: its last line occurs {bare.count(last)} times in the parent, not once")
            j = bare.index(last)
            if j < i:
                raise Stop(f"{name}: its last line comes before its first")
        if i <= prev:
            raise Stop(f"{name}: out of parent order or overlapping the block before it")
        spans.append((name, i, j))
        prev = j
    out, k = [], 0
    for (name, i, j), (_n, _f, _l, new) in zip(spans, blocks(fs, need, grid)):
        out.extend(lines[k:i])
        out.append(new)
        k = j + 1
    out.extend(lines[k:])
    text = "".join(out)
    if "binding-order3" in text.replace("../binding-order3/eav139_order3_connect.sh", "") or "INPUTS" in text \
            or "STAGE-PASS" in text or "phi_t" in text:
        raise Stop("an order 3 name survives outside the named blocks")
    if "ENVSH" in text or "setup_salloc_env" in text or re.search(r"__[A-Z]+__", text):
        raise Stop("an env-script name or an unfilled placeholder survives")
    return text, spans


def config_is_derived(repo: Path):
    """config-139.json must be make_pvl_config139.py's output on the order 3 receipt it records, which must be a
    repo-relative path tracked at HEAD (read 1 of stages 1+2)."""
    cb = (repo / CONFIG).read_bytes()
    try:
        rp = json.loads(cb)["generated_by"]["sources"]["order3_receipt"]["path"]
    except (KeyError, TypeError, ValueError) as e:
        raise Stop(f"{CONFIG} records no order 3 receipt ({e})")
    if not isinstance(rp, str) or rp.startswith("/") or ".." in rp.split("/") or not (repo / rp).is_file() \
            or (repo / rp).is_symlink():
        raise Stop(f"{CONFIG}'s order 3 receipt {rp!r} is not a repo-relative regular file")
    # read 2 of stages 1+2: committed at HEAD (not only staged) and unchanged since, so it is the FETCH's commit
    tr = subprocess.run(["git", "-C", str(repo), "cat-file", "-e", f"HEAD:{rp}"], capture_output=True, text=True)
    td = subprocess.run(["git", "-C", str(repo), "diff", "--quiet", "HEAD", "--", rp], capture_output=True, text=True)
    if tr.returncode != 0 or td.returncode != 0:
        raise Stop(f"{CONFIG}'s order 3 receipt {rp} is not committed at HEAD with these bytes")
    gen = repo / K / "make_pvl_config139.py"
    with tempfile.TemporaryDirectory(prefix="k2-cfg-") as td_:
        fresh = Path(td_) / "config-139.json"
        r = subprocess.run([sys.executable, "-I", "-B", str(gen), "--receipt", str(repo / rp), "--out", str(fresh)],
                           capture_output=True, text=True, cwd=str(repo))
        if r.returncode != 0 or fresh.read_bytes() != (repo / CONFIG).read_bytes():
            raise Stop(f"{CONFIG} is not make_pvl_config139.py's output on {rp}: {(r.stdout + r.stderr).strip()[-200:]}")


def render(repo: Path):
    parent = unretired((repo / PARENT).read_bytes())
    fs = files_sha(repo)
    vertex_names(json.loads((repo / CONFIG).read_text()))
    config_is_derived(repo)
    need = deploy_bytes(DEPLOY_SIZE.read_text()) + OUT_BYTES
    return retire(derive(parent, fs, need, rung_grid(repo))[0])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", type=Path)
    g.add_argument("--check", type=Path)
    a = ap.parse_args(argv)
    try:
        text = render(REPO)
        if a.check is not None:
            if a.check.is_symlink() or not a.check.is_file() or a.check.read_bytes() != text.encode() \
                    or os.stat(a.check).st_mode & 0o111 != 0o111:
                print(f"[DRIFT] {a.check} is not the derivation (bytes, a regular file, the exec bit)", file=sys.stderr)
                return 1
            print(f"[OK] {a.check} is the derivation of {PARENT} @ {PARENT_SHA256[:16]}")
            return 0
        if a.out.exists() or a.out.is_symlink():
            raise Stop(f"{a.out} exists; refusing to overwrite")
        a.out.write_text(text)
        a.out.chmod(0o755)
        print(f"[OK] wrote {a.out} sha256 {sha256(text.encode())}")
        return 0
    except Stop as e:
        print(f"[STOP] {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
