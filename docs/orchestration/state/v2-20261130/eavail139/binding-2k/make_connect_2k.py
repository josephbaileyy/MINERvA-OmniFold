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
showquota rule, the purge-age listing, the CPU-balance gate, the sacct registration and the remote stat + re-hash of
the products therefore stay order 3's reviewed code.

What the blocks change (BLOCKS below, in parent order):
  header     the usage text;
  constants  B (this package), the job root, name, limit, NEED_BYTES, the config, the env script, the pinned files;
  gates-echo the local-gates line names this job;
  paths      the canonical and purge-age path lists come from config-139.json (the inputs pvl_ratios.py reads: the
             npz, the recorded central value, the reference, the vertices) and the env script the job sources;
  jobscript  no job script is written: sbatch --test-only reads the committed launcher from stdin with the job's flags;
  deploy     the job root must NOT exist: mkdir under umask 077, then the deploy clone at M; binding-files.sha256 in;
  remote-sha every pinned file re-hashed in the deploy;
  cpu-nodes  the CPU gate reads the launcher's #SBATCH --nodes=<n> (cpu-arg names the launcher);
  submit     sbatch the deploy's launcher with <deploy> <M> <ROOT>/out;
  fetch-tar  the small files of <ROOT>/out only: prep/ JSONs, inventory/ JSONL, logs/;
  evidence   the prep's own lines, the ratio files against config-139.json and the job's sha256 listing.

The job is ratios only (DIR-RULING-2K-RATIOS-ONLY-20261214; make_prep139.py E6). It refuses unless config-139.json is
committed: that file exists only after order 3's FETCH commits its receipt.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
K = "docs/orchestration/state/v2-20261130/eavail139/binding-2k"
F0 = "docs/orchestration/state/v2-20261130/eavail139/binding-f0-ratios"
PARENT = "docs/orchestration/state/v2-20261130/eavail139/binding-order3/eav139_order3_connect.sh"
PARENT_SHA256 = "7afb77b66be0adc2bf26f936c9aff976b476f23c311bea60b2f84e2351ee7b2c"
OUT_NAME = "eav139_2k_prep_connect.sh"
CONFIG = f"{K}/config-139.json"
LAUNCHER = f"{K}/sbatch_pvl_prep139.sh"
ROOT = "/pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215"      # a label, not a date promise
NAME = "eav139_pvl139"
LIMIT, LIMIT_S = "00:20:00", "1200"
ENVSH = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/setup_salloc_env.sh"   # the launcher sources it (line 28)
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


def vertex_names(cfg: dict) -> list:
    v = cfg.get("vertices")
    if not isinstance(v, dict) or not v or not all(re.fullmatch(r"[a-z][a-z0-9_]*", n) for n in v):
        raise Stop("config-139.json has no plain vertices")
    return sorted(v)


HEADER = f"""# STEP 2k at DEF 139: the PV prep job's connects (binding-2k/README.md). One compute job, on one debug node for at most
# 20 min: pvl_ratios.py for rung {RUNG} (ratios only, DIR-RULING-2K-RATIOS-ONLY-20261214). GENERATED by make_connect_2k.py
# from order 3's generated job connect (../binding-order3/eav139_order3_connect.sh), by counted block replacements;
# every other line is that connect's. The job root is NEW: this connect makes it (refuse-if-exists).
#   submit OUT M   local gates; the cert; the fence (no job of ours pending or running; no unlogged eav139_ job);
#                  showquota (used + NEED_BYTES + one display unit must stay <= 90%); every input pvl_ratios.py reads
#                  (config-139.json) and the env script refused if missing or if any path component is a symlink; the
#                  PURGE-AGE listing (stat-only atimes; any within 7 days of the 56-day purge window refuses); sbatch
#                  --test-only; the job root made (it must not exist) and the deploy clone at M in it; every pinned file
#                  checked by sha256 on the remote; the CPU gate; one debug job, logged in EAV139_LOG, and its squeue row.
#   fetch JID OUT M  the job's sacct row (QOS debug) and its step rows; stdout and stderr; a tar of <ROOT>/out's small
#                  files (prep/*.json, inventory/*.jsonl, logs/*.log; never deploy/); every [STOP] line printed
#                  verbatim; the evidence: the config line at the committed config's sha256, prep rc=0, every ratio
#                  file the config implies and no other, each at the job's listed and the fetched sha256, ratios.json's
#                  inputs at the config's pins; then each product re-hashed on the remote.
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
ENVSH={ENVSH}
# every file this connect pins, with its sha256 (filled by make_connect_2k.py from the committed files)
FILES_SHA="{fs}"
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)
SBT=$B/sbatch_pvl_prep139.sh
# the job's sbatch flags (the launcher's usage line); --output/--error in the job root, which the deploy step makes
SBOPTS="--qos=debug --time=$LIMIT --job-name=$NAME --output=$ROOT/job-%j.out --error=$ROOT/job-%j.err"
"""


PATHS = r"""  # pscratch inputs only (no CFS path anywhere): what pvl_ratios.py reads (config-139.json) and the env script
  PATHS=$(cd "$R" && python3 -I -B -c '
import json, re, sys
d, rung = json.load(open(sys.argv[1])), sys.argv[3]
r = d["rungs"][rung]
ps = {"/pscratch/sd/j/josephrb", sys.argv[2], r["npz"]["path"], r["nc"]["e"]["path"], d["reference"]["path"]}
ps |= {v["path"] for v in d["vertices"].values()}
bad = [p for p in ps if not isinstance(p, str) or not p.startswith("/pscratch/") or not re.fullmatch(r"[A-Za-z0-9._/+-]+", p)
       or any(c in ("", ".", "..") for c in p[1:].split("/"))]      # plain: the list is word-split unquoted below
sys.exit("non-pscratch or non-canonical path %r" % bad[0]) if bad else print(" ".join(sorted(ps)))' "$CFG" "$ENVSH" "__RUNG__") \
      || refuse 3 "the path list"
  ssh_live "$HOST" "${RB[*]} \"for p in $PATHS; do q=; for c in \\\$(echo \\\$p | tr / ' '); do q=\\\$q/\\\$c; test -L \\\$q && { echo SYMLINK-COMPONENT \\\$q; exit 1; }; done; test -e \\\$p || { echo MISSING \\\$p; exit 1; }; done\"" \
      < /dev/null > "$OUT/canonical.txt" 2>&1 || refuse 7 "an input is missing or not canonical; see canonical.txt"
  # the purge-age listing: stat-only atimes (stat does not move atime) of every input and the env script
  REUSED=
  for p in $PATHS; do [ "$p" = /pscratch/sd/j/josephrb ] || REUSED="$REUSED${REUSED:+ }$p"; done
  [ -n "$REUSED" ] || refuse 3 "the reused list is empty"
""".replace("__RUNG__", RUNG)

JOBSCRIPT = r"""  printf '%s\n' "$FILES_SHA" | awk 'NF == 2 { print $1 "  " $2 }' > "$OUT/binding-files.sha256" || refuse 3 "binding-files.sha256"
  # no job script is written: the job runs the deploy's committed launcher (pinned above); --test-only reads it from stdin
  ssh_live "$HOST" "${RB[*]} \"sbatch --test-only $SBOPTS\"" < "$R/$SBT" > "$OUT/test-only.txt" 2>&1 \
      || refuse 6 "sbatch --test-only refused the job; see test-only.txt"
"""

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

CPU_NODES = r"""nodes = [l.split("=", 1)[1] for l in sb if l.startswith("#SBATCH --nodes=") and len(l.split()) == 2]
"""
CPU_MSG = r"""    sys.exit("the launcher has no single #SBATCH --nodes=<n> line")
"""
CPU_ARG = r"""      "$OUT/iris.txt" "$LIMIT_S" "$R/$SBT" > "$OUT/cpu-balance.txt" 2>&1 || refuse 7 "cpu balance: $(tail -1 "$OUT/cpu-balance.txt")"
"""
SUBMIT = r"""  raw=$(ssh_live "$HOST" "${RB[*]} \"sbatch --parsable $SBOPTS $ROOT/deploy/$SBT $ROOT/deploy $M $ROOT/out\"" < /dev/null 2> "$OUT/submit.err") \
"""

FETCH_TAR = r"""  # small files only, from <ROOT>/out: prep/ (*.json), inventory/ (*.jsonl) and logs/ (*.log); deploy/ is never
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
        # "./" + plain relative components that resolve under OUT/out (binding 3 M11, ported)
        n = m.name[2:] if m.name.startswith("./") else None
        if n is None or not m.isreg() or not n or os.path.isabs(n) or n.startswith(".") \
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

EVIDENCE = r"""  # the evidence: the launcher's config line at the COMMITTED config's sha256 and its prep rc=0 line, each exactly
  # once; no refusal or failed step; the ratio files are exactly tune_v1, each config vertex and its _sq fallback,
  # and ratios.json; each fetched file at the sha256 the job listed; ratios.json's inputs at config-139.json's pins and
  # each vertex row at its file; then every product re-hashed ON THE REMOTE against the fetched digests
  (cd "$R" && python3 -I -B -c '
import hashlib, json, os, re, sys
cfg_path, out, root, jout, plist, rung = sys.argv[1:7]
cb = open(cfg_path, "rb").read(); cfg = json.loads(cb)
H = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
bad = []
lines = open(jout).read().splitlines()
def one(rx):
    return len([l for l in lines if re.fullmatch(rx, l)]) == 1
U = r"20\d\d-[01]\d-[0-3]\dT[0-2]\d:[0-5]\d:[0-5]\dZ"
if not one(r"\[pvl\] config-139 sha256 %s" % hashlib.sha256(cb).hexdigest()):
    bad.append("no exact [pvl] config-139 sha256 line at the committed config")
if not one(r"\[pvl\] prep rc=0 end=" + U):
    bad.append("no exact [pvl] prep rc=0 line")
if any(l.startswith("[pvl] refusing") or re.fullmatch(r"\[pvl\] \S+ \S+ failed", l) for l in lines):
    bad.append("job.out holds a [pvl] refusing or failed line")
names = sorted(cfg["vertices"])
want = {"tune_v1.json", "ratios.json"} | {n + ".json" for n in names} | {n + "_sq.json" for n in names}
rd = os.path.join(out, "prep", "ratios", rung)
got_files = set()
for dp, _dn, fn in os.walk(os.path.join(out, "prep")):
    got_files |= {os.path.relpath(os.path.join(dp, f), os.path.join(out, "prep")) for f in fn}
if not all(re.fullmatch(r"[A-Za-z0-9._/-]+", f) for f in got_files):      # plain, before any path reaches a shell
    bad.append("a fetched file name is not plain")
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
try:
    R = json.load(open(os.path.join(rd, "ratios.json")))
except (OSError, ValueError):
    R = {}
rc = cfg["rungs"][rung]
pin = lambda s: {"path": s["path"], "sha256": s["sha256"]}
wi = {"npz": pin(rc["npz"]), "cv": pin(rc["nc"]["e"]), "reference": pin(cfg["reference"])}
wi.update({n: pin(cfg["vertices"][n]) for n in names})
if R.get("schema") != "pvl-ratios/1" or R.get("rung") != rung or R.get("inputs") != wi:
    bad.append("ratios.json: schema, rung or inputs are not the pins of config-139.json")
V = R.get("vertices") if isinstance(R.get("vertices"), dict) else {}
if set(V) != {"tune_v1"} | set(names) | {n + "_sq" for n in names}:
    bad.append("ratios.json names vertices %s" % sorted(V))
for v, row in V.items():
    f = "ratios/%s/%s" % (rung, row.get("ratio_file") if isinstance(row, dict) else None)
    if not isinstance(row, dict) or row.get("ratio_file") != v + ".json" or digest.get(f) != row.get("ratio_sha256"):
        bad.append("ratios.json row %s is not its fetched file" % v)
for n in names:
    try:
        r = json.load(open(os.path.join(rd, n + ".json")))
    except (OSError, ValueError):
        r = {}
    if r.get("schema") != "pvl-ratio/1" or r.get("vertex") != n or r.get("source") != wi[n] \
            or r.get("reference") != wi["reference"]:
        bad.append("%s.json is not the config vertex at its pins" % n)
with open(plist, "w") as fo:
    fo.write("".join("%s  out/prep/%s\n" % (digest[f], f) for f in sorted(digest)))
with open(plist + ".size", "w") as fo:
    fo.write("".join("%d out/prep/%s\n" % (os.path.getsize(os.path.join(out, "prep", f)), f) for f in sorted(digest)))
print("\n".join(bad) or "EVIDENCE OK: %d ratio files (%s + tune_v1 + ratios.json)" % (len(digest), " ".join(names)))
sys.exit(1 if bad else 0)' "$CFG" "$OUT/out" "$ROOT" "$OUT/job.out" "$OUT/products.sha256" "__RUNG__") \
      > "$OUT/evidence.txt" 2>&1 || refuse 7 "the evidence: $(head -3 "$OUT/evidence.txt")"
""".replace("__RUNG__", RUNG)

FINAL_ECHO = r"""  echo "$(cat "$OUT/evidence.txt"); remote re-hash of $(grep -c . "$OUT/products.sha256") ratio files OK"
"""

# (name, first parent line, last parent line, replacement): parent order; each line matched whole and exactly once
def blocks(fs: str, need: int):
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
        ("cpu-nodes", 'nodes = [l.split()[2] for l in sb if l.startswith("#SBATCH -N ") and len(l.split()) == 3]', None, CPU_NODES),
        ("cpu-msg", '    sys.exit("the job script has no single #SBATCH -N <n> line")', None, CPU_MSG),
        ("cpu-arg", """      "$OUT/iris.txt" "$LIMIT_S" "$OUT/$NAME.sbatch" > "$OUT/cpu-balance.txt" 2>&1 || refuse 7 "cpu balance: $(tail -1 "$OUT/cpu-balance.txt")\"""",
         None, CPU_ARG),
        ("submit", """  raw=$(ssh_live "$HOST" "${RB[*]} \\"sbatch --parsable $ROOT/$NAME.sbatch\\"" < /dev/null 2> "$OUT/submit.err") \\""",
         None, SUBMIT),
        ("fetch-tar", "  # small files only, from the job root: the verify and receipt records, the stage marker, and the regular files of",
         """                f.write(b)' "$OUT/out.tar" "$OUT/out" > "$OUT/extract.txt" 2>&1 || refuse 7 "extract: $(tail -1 "$OUT/extract.txt")\"""", FETCH_TAR),
        ("evidence", "  # the evidence (read 1, made strict): each PASS line once and with its exact fields; both verify records row-for-row",
         """      > "$OUT/evidence.txt" 2>&1 || refuse 7 "the evidence: $(head -3 "$OUT/evidence.txt")\"""", EVIDENCE),
        ("stat-comment", "  # every receipt product, and the phi_t.json copy, on the remote now (read 2): each a regular single-link file, not a",
         "  # link, of the receipt's size (stat -c, no -L), then re-hashed; the paths were checked plain above",
         "  # every ratio file on the remote now (read 2, order 3): each a regular single-link file, not a link, of its fetched\n"
         "  # size (stat -c, no -L), then re-hashed; the paths are the job's own plain listing, checked above\n"),
        ("rehash-msg", """  cmp -s "$OUT/products.sha256" "$OUT/products-remote.sha256" || refuse 7 "the remote products or phi_t.json differ from the pins\"""",
         None, """  cmp -s "$OUT/products.sha256" "$OUT/products-remote.sha256" || refuse 7 "the remote ratio files differ from the fetched digests"\n"""),
        ("final-echo", """  echo "$(cat "$OUT/evidence.txt"); remote re-hash of $(grep -c . "$OUT/products.sha256") files (products + phi_t.json) OK\"""",
         None, FINAL_ECHO),
    ]


def derive(parent: bytes, fs: str, need: int):
    """Returns (text, spans): spans = [(name, first index, last index)] in the parent's lines."""
    got = sha256(parent)
    if got != PARENT_SHA256:
        raise Stop(f"{PARENT} is {got}, not the pinned {PARENT_SHA256}: re-derive deliberately")
    lines = parent.decode().splitlines(keepends=True)
    bare = [ln.rstrip("\n") for ln in lines]
    spans, prev = [], -1
    for name, first, last, _new in blocks(fs, need):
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
    for (name, i, j), (_n, _f, _l, new) in zip(spans, blocks(fs, need)):
        out.extend(lines[k:i])
        out.append(new)
        k = j + 1
    out.extend(lines[k:])
    text = "".join(out)
    if "binding-order3" in text.replace("../binding-order3/eav139_order3_connect.sh", "") or "INPUTS" in text \
            or "STAGE-PASS" in text or "phi_t" in text:
        raise Stop("an order 3 name survives outside the named blocks")
    return text, spans


def render(repo: Path):
    parent = (repo / PARENT).read_bytes()
    fs = files_sha(repo)
    vertex_names(json.loads((repo / CONFIG).read_text()))
    need = deploy_bytes(DEPLOY_SIZE.read_text()) + OUT_BYTES
    return derive(parent, fs, need)[0]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", type=Path)
    g.add_argument("--check", type=Path)
    a = ap.parse_args(argv)
    try:
        text = render(REPO)
        if a.check is not None:
            if not a.check.is_file() or a.check.read_text() != text:
                print(f"[DRIFT] {a.check} is not the derivation", file=sys.stderr)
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
