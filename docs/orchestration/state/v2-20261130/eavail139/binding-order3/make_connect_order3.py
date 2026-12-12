#!/usr/bin/env python3
"""EAVAIL139 order 3: write the two connects from binding 3's reviewed connect template, by COUNTED block
replacements. Every sha and size is computed here from committed files; none is typed.

    python3 -I -B make_connect_order3.py [--check]

Writes, next to this file:
* eav139_order3_stage_connect.sh: ``stage OUT M [--check-only]``. It runs the stage (eav139_order3_stage.sh) on a
  Perlmutter login node, under its own GO (the director, 2026-12-12, condition (3));
* eav139_order3_connect.sh: ``submit OUT M`` / ``fetch JID OUT M`` for the one order 3 job, under a second GO.

The template is ../binding3/eavail139_b3p_connect.template.sh. Each replacement names a first and a last line of the
template, each matched EXACTLY once as a whole line (the last line is the first match at or after the first), and
the inclusive block between them is replaced. Every template line outside the named blocks is kept byte for byte,
in order (the test checks this). Blocks shared by the two connects (the local gates, power, cert, caffeinate and the
showquota rule) therefore stay the reviewed binding 3 code.

The job root is fixed here, ROOT=/pscratch/sd/j/josephrb/eav139-order3-20261213. It is a label, not a date
promise: the stage connect makes it (refuse-if-exists) and the job connect requires it.
"""
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
B = "docs/orchestration/state/v2-20261130/eavail139/binding-order3"
TEMPLATE = HERE.parent / "binding3/eavail139_b3p_connect.template.sh"
ROOT = "/pscratch/sd/j/josephrb/eav139-order3-20261213"
JOB_NAME, STAGE_NAME = "eav139_order3", "eav139_order3_stage"
LIMIT, LIMIT_S = "00:30:00", "1800"
ATIME = HERE.parent / "scoping-order3/receipts/atime-20261206/atime.jsonl"
HPSS = HERE.parent / "scoping-order3/hpss/receipts/hpss-20261206d/hpss-stdout.txt"
DEPLOY_SIZE = HERE / "receipts/local-20261212/deploy-size.txt"
# the files the job reads from its deploy clone at M; the connect checks each one locally and on the remote
JOB_FILES = [f"{B}/eav139_order3_build.py", f"{B}/eav139_order3.sbatch", f"{B}/inputs.json",
             "3d-unfolding/genie/gen_to_xsec5d.py", "3d-unfolding/genie/gen5d_flux_reweight.py",
             "3d-unfolding/genie/gen5d_flux_supplement.py", "3d-unfolding/genie/run_gen5d_supplement.sh",
             "3d-unfolding/genie/nuwro_to_flat_5d.C", "3d-unfolding/genie/setup_nuwro.sh",
             "3d-unfolding/genie/work_gibuu/gibuu_mefhc_numu.job", "nd-unfolding/s5p_mc_truth_pred.py"]
STAGE_FILES = [f"{B}/eav139_order3_stage.sh", f"{B}/stage-members.txt", f"{B}/stage-hpss.sha256",
               f"{B}/stage-scratch.tsv", f"{B}/inputs.json"]


class Refused(Exception):
    pass


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def gen_to_xsec5d_imports():
    """The local modules gen_to_xsec5d.py imports (its g5.u3d, g3d, gew, ... in gen5d_flux_reweight.code_files_of):
    their files must be at M too. Read from the import lines, not typed."""
    src = (REPO / "3d-unfolding/genie/gen_to_xsec5d.py").read_text()
    mods = set(re.findall(r"^\s*import (\w+)(?: as \w+)?\s*(?:#.*)?$", src, re.M))
    mods |= set(re.findall(r"^\s*from (\w+) import", src, re.M))
    out = []
    for m in sorted(mods):
        for d in ("3d-unfolding/genie", "3d-unfolding", "2d-unfolding"):
            if (REPO / d / f"{m}.py").is_file():
                out.append(f"{d}/{m}.py")
                break
    return out


def files_sha(files):
    missing = [f for f in files if not (REPO / f).is_file()]
    if missing:
        raise Refused(f"missing files: {missing}")
    return "\n".join(f"{sha256(REPO / f)} {f}" for f in files)


def deploy_bytes():
    kv = {}
    for line in DEPLOY_SIZE.read_text().splitlines():
        if line and not line.startswith("#"):
            k, v = line.replace(":", " ").split()[:2]
            kv[k] = int(v)
    return (kv["size-pack"] + kv["size"]) * 1024 + kv["tree_bytes"]


def atime_bytes(root):
    d = json.loads(ATIME.read_text())
    return d["roots"][root]["bytes_reg"]


def tar_bytes():
    text = HPSS.read_text()
    sec = text.split("\n===== hsi-ls-after.txt\n", 1)[1].split("\n=====", 1)[0]
    rows = [l.split() for l in sec.splitlines() if l.rstrip().endswith(" eav139-a9-raw-20261206d.tar")]
    if len(rows) != 1:
        raise Refused("hsi-ls-after.txt does not list the archive once")
    m = re.search(r"\nfiles: (\d+); bytes: (\d+)\n", text)
    return int(rows[0][4]), int(m[2])


def need_job():
    """A DERIVED BOUND: twice the 135 products' directories (s5p gen5d + gen5d_fluxfix, the 12-06 stat listing), for
    the job's gen5d/ + gen5d_fluxfix/ + cnull/, plus the deploy clone (deploy-size.txt)."""
    s5p = "/pscratch/sd/j/josephrb/s5p-20260926"
    return 2 * (atime_bytes(f"{s5p}/gen5d") + atime_bytes(f"{s5p}/gen5d_fluxfix")) + deploy_bytes()


def need_stage():
    """A DERIVED BOUND: the fetched tar (hsi ls) + every byte the tar holds (an upper bound on the extracted members)
    + 1 MiB for the 8 validation references and the stage's records."""
    tb, members = tar_bytes()
    return tb + members + 2 ** 20


def template_block(first, last):
    tmpl = TEMPLATE.read_text().split("\n")
    hits = [i for i, l in enumerate(tmpl) if l == first]
    if len(hits) != 1:
        raise Refused(f"anchor found {len(hits)} times: {first!r}")
    j = next(k for k in range(hits[0], len(tmpl)) if tmpl[k] == last)
    return "\n".join(tmpl[hits[0]:j + 1])


# ---------------------------------------------------------------------------------------------------------------
# the blocks both connects replace in the same way
COMMON = [
    ("B=docs/orchestration/state/v2-20261130/eavail139/binding3", "B=docs/orchestration/state/v2-20261130/eavail139/binding3",
     f"B={B}"),
    ("ROOT=/pscratch/sd/j/josephrb/eav139-b3-p2", "ROOT=/pscratch/sd/j/josephrb/eav139-b3-p2", f"ROOT={ROOT}"),
    ('CONFIGS="__CONFIGS__"', 'CONFIGS="__CONFIGS__"', "INPUTS=$B/inputs.json"),
    ("# every binding file the job reads, with its sha256 (filled by fill_connect_b2.py from the committed files)",
     "# every binding file the job reads, with its sha256 (filled by fill_connect_b2.py from the committed files)",
     "# every file this connect pins, with its sha256 (filled by make_connect_order3.py from the committed files)"),
]

JOB_HEADER = r"""#!/bin/bash
# EAVAIL139 order 3: the job's connects (ORDER3-BINDING.md). One compute job, on one debug node for at most 30 min:
# the declared deviation from the declaration's "login, 0 node-h". GENERATED by make_connect_order3.py from binding 3's
# reviewed connect template (../binding3/eavail139_b3p_connect.template.sh), by counted block replacements; every other
# line is the template's. The inputs were STAGED first, by eav139_order3_stage_connect.sh under its own GO (the
# director, 2026-12-12). This connect needs the job root that the stage made, holding STAGE-PASS.txt and staged/.
#   submit OUT M   local gates; the cert; the fence (no job of ours pending or running; no unlogged eav139_ job);
#                  showquota (used + NEED_BYTES + one display unit must stay <= 90%); the job root, its STAGE-PASS.txt,
#                  staged/ and A1 refused if any path component is a symlink; the PURGE-AGE listing (stat-only atimes
#                  of A1 and of every staged copy; any within 7 days of the 56-day purge window refuses); sbatch
#                  --test-only; the deploy clone at M in the existing job root; inputs.json copied in; every pinned file
#                  checked by sha256 on the remote; the CPU gate; one debug job, logged in EAV139_LOG, and its squeue row.
#   fetch JID OUT M  the job's sacct row (QOS debug) and its step rows; stdout and stderr; a tar of the job root's small
#                  files (no *.npz, *.root or *.tar payload; never staged/ or deploy/); every [STOP] line printed
#                  verbatim; the evidence: each PASS line once, both verify records clean over every input, and every
#                  planned product in the receipt with a digest, the phi_t copy at its recorded one.
# Nothing outside the job root is written on NERSC. No CFS path is touched.
# Exit codes: 0 OK; 2 usage; 3 a local gate (incl. power, D1); 4 the cert; 5 the fence; 6 a connect; 7 a remote or local check;
#             8 fetch: the job STOPped (its lines are printed and saved in OUT/STOP-LINES.txt)."""

STAGE_HEADER = r"""#!/bin/bash
# EAVAIL139 order 3: the STAGE connect (the director, 2026-12-12, conditions (1)-(3)). It submits no job. GENERATED by
# make_connect_order3.py from binding 3's reviewed connect template (../binding3/eavail139_b3p_connect.template.sh), by
# counted block replacements; every other line is the template's.
#   stage OUT M   local gates (every pinned file at its sha, M on origin/main, a clean checkout, the cov2d ack, the
#                 director's GO, power); the cert; caffeinate; a preflight that writes nothing: the host is a login node
#                 with hsi, GNU tar, sha256sum, stat, find, readlink and /usr/bin/python3, the HPSS archive lists once
#                 at its recorded size, and the job root does not exist; showquota (used + NEED_BYTES + one display unit
#                 must stay <= 90%); the NEW job root (mkdir, never -p, umask 077) and stage-in/ with the three committed
#                 lists; then eav139_order3_stage.sh by `bash -s`, in the login environment (hsi reads its token from
#                 ~/.netrc). Its STAGE PASS line must appear once and STAGE-PASS.txt must say STAGE PASS. Its refs.json
#                 (the 8 validation references' stat and source) and stage.log are fetched into OUT.
# The host is a login node through saul.nersc.gov, not dtn01: the RSN kit's DTN probe (2026-11-12) found no hsi there.
# Nothing outside the new job root is written on NERSC. No CFS path is touched.
# Exit codes: 0 OK; 2 usage; 3 a local gate (incl. power, D1); 4 the cert; 6 a connect; 7 a remote or local check;
#             8 the stage STOPped (its [STOP] lines are printed and saved in OUT/STOP-LINES.txt)."""

JOB_PATHS = r"""  # pscratch inputs only (no CFS path anywhere): the job root, its stage marker and staged/, and A1 (read in place)
  PATHS=$(cd "$R" && python3 -I -B -c '
import json, sys
d, root = json.load(open(sys.argv[1])), sys.argv[2]
ps = {"/pscratch/sd/j/josephrb", root, root + "/STAGE-PASS.txt", root + "/staged"}
ps |= {x["at"] for x in d["inputs"] if x["stage"] == "in-place" and x["at"].startswith("/pscratch/")}
bad = [p for p in ps if not p.startswith("/pscratch/") or any(c in ("", ".", "..") for c in p[1:].split("/"))]
sys.exit("non-pscratch or non-canonical path %r" % bad[0]) if bad else print(" ".join(sorted(ps)))' "$INPUTS" "$ROOT") \
      || refuse 3 "the path list"
"""[:-1]

JOB_REUSED = r"""  # the purge-age listing: stat-only atimes (stat does not move atime) of A1, read in place, and of every staged copy
  REUSED=$(cd "$R" && python3 -I -B -c '
import json, sys
d, root = json.load(open(sys.argv[1])), sys.argv[2]
ps = {x["at"] for x in d["inputs"] if x["stage"] == "in-place" and x["at"].startswith("/pscratch/")}
ps |= {root + "/" + x["at"] for x in d["inputs"] + list(d["cnull"].values()) if x["stage"] in ("hpss", "scratch")}
print(" ".join(sorted(ps)))' "$INPUTS" "$ROOT") || refuse 3 "the reused list"
"""[:-1]

JOB_SED = r"""  sed -e "s|__ROOT__|$ROOT|g" "$SBT" > "$OUT/$NAME.sbatch" || refuse 3 "the job script"
"""[:-1]

JOB_DEPLOY = r"""  # the job root was made by the stage connect: it must hold STAGE-PASS.txt and staged/, and no deploy/, inputs.json,
  # job script or job output yet
  ssh_live "$HOST" "${RB[*]} \"set -eC; test -d $ROOT && test ! -L $ROOT; grep -qx 'STAGE PASS' $ROOT/STAGE-PASS.txt; \
      test -d $ROOT/staged && test ! -L $ROOT/staged; for x in deploy inputs.json gen5d gen5d_fluxfix $NAME.sbatch; do test ! -e $ROOT/\\\$x; done; \
      git clone -q https://github.com/josephbaileyy/MINERvA-OmniFold.git $ROOT/deploy; \
      git -C $ROOT/deploy -c advice.detachedHead=false checkout -q $M; \
      test \\\"\\\$(git -C $ROOT/deploy rev-parse HEAD)\\\" = $M; st=\\\$(git -C $ROOT/deploy status --porcelain); test -z \\\"\\\$st\\\"\"" \
      < /dev/null > "$OUT/deploy.txt" 2>&1 || refuse 6 "the job root check or the deploy clone failed; see deploy.txt"
"""[:-1]

JOB_CODE = r"""  ssh_live "$HOST" "${RB[*]} \"set -eC; test -d $ROOT && test ! -L $ROOT; test ! -e $ROOT/inputs.json; cat > $ROOT/inputs.json\"" \
      < "$R/$INPUTS" > "$OUT/put-inputs.txt" 2>&1 || refuse 6 "writing inputs.json failed; see put-inputs.txt"
  IN_SHA=$(shasum -a 256 < "$R/$INPUTS") || refuse 3 "inputs.json's sha256"; IN_SHA=${IN_SHA%% *}
  CODE="""

JOB_REMOTE_SHA = r"""  ssh_live "$HOST" "${RB[*]} \"set -e; cd $ROOT/deploy; sha256sum $(printf '%s\n' "$FILES_SHA" | awk 'NF == 2 { printf "%s ", $2 }') $CODE $ROOT/$NAME.sbatch $ROOT/inputs.json\"" \
"""[:-1]

JOB_REMOTE_CHECK = r"""  (cd "$R" && python3 -I -B -c '
import sys
files, out, sb, sbsha, inp, insha = sys.argv[1:7]
want = {rel: sha for sha, rel in (l.split() for l in files.splitlines() if l.strip())}
want[sb] = sbsha
want[inp] = insha
got = dict(reversed(l.split("  ", 1)) for l in open(out).read().splitlines())
sys.exit(0 if got == want else "remote digests differ: %s" % sorted(set(got.items()) ^ set(want.items()))[:4])' \
      "$FILES_SHA" "$OUT/remote-sha.txt" "$ROOT/$NAME.sbatch" "$SB_SHA" "$ROOT/inputs.json" "$IN_SHA") \
      > "$OUT/remote-sha-check.txt" 2>&1 || refuse 7 "$(tail -1 "$OUT/remote-sha-check.txt")"
"""[:-1]

JOB_SUBMITTED = r"""  echo "$jid" > "$OUT/jobid.txt"
  # cov2d's rev 13 release (2026-12-12): one squeue line naming both the job id and its name
  ssh_live "$HOST" "${RB[*]} \"squeue -h -j $jid -o '%i|%j|%T'\"" < /dev/null > "$OUT/squeue-submitted.txt" 2>&1 \
      || echo "WARNING: squeue -j $jid failed (see squeue-submitted.txt); the job is submitted and logged"
  echo "SUBMITTED-ROW $(head -1 "$OUT/squeue-submitted.txt")"
"""[:-1]

JOB_FETCH_TAR = r"""  # small files only, from the job root: the verify and receipt records, the stage marker, and the regular files of
  # stage/, cnull/, env/, gen5d/ and gen5d_fluxfix/ except *.npz/*.root/*.tar payloads; staged/ and deploy/ are never
  # listed. Every level checked not a link; every collection step's status kept (exit 9)
  ssh_live "$HOST" "${RB[*]} \"test -d $ROOT && test ! -L $ROOT || exit 1; cd $ROOT || exit 1; : > $ROOT/fetch-list-$JID || exit 9; \
      for f in verify-before.json verify-after.json order3-receipt.json STAGE-PASS.txt; do test ! -L \\\$f || exit 9; test -e \\\$f || continue; test -f \\\$f || exit 9; printf '%s\\\\0' ./\\\$f >> $ROOT/fetch-list-$JID || exit 9; done; \
      for d in stage cnull env gen5d gen5d_fluxfix; do test ! -L \\\$d || exit 9; test -e \\\$d || continue; test -d \\\$d || exit 9; \
        find ./\\\$d -maxdepth 4 -type f ! -name '*.npz' ! -name '*.root' ! -name '*.tar' -size -64M -print0 >> $ROOT/fetch-list-$JID || exit 9; done; \
      tar --null --no-recursion -T $ROOT/fetch-list-$JID -cf -; trc=\\\$?; rm -f $ROOT/fetch-list-$JID; exit \\\$trc\"" \
      < /dev/null > "$OUT/out.tar" 2> "$OUT/tar.err" || refuse 6 "the tar failed; see tar.err"
  mkdir -m 700 "$OUT/out" || refuse 3 "OUT/out"
  python3 -I -B -c '
import os, sys, tarfile
dest = sys.argv[2]
TOP = {"verify-before.json", "verify-after.json", "order3-receipt.json", "STAGE-PASS.txt"}
DIRS = {"stage", "cnull", "env", "gen5d", "gen5d_fluxfix"}
with tarfile.open(sys.argv[1]) as t:
    for m in t.getmembers():
        # "./" + plain relative components that resolve under OUT/out (binding 3 M11, ported)
        n = m.name[2:] if m.name.startswith("./") else None
        if n is None or not m.isreg() or not n or os.path.isabs(n) or n.startswith(".") \
                or any(c in ("", ".", "..") for c in n.split("/")) or n.count("/") > 4 \
                or n.endswith(".npz") or n.endswith(".root") or n.endswith(".tar") \
                or not (n in TOP if "/" not in n else n.split("/")[0] in DIRS) \
                or not os.path.realpath(os.path.join(dest, n)).startswith(os.path.realpath(dest) + os.sep):
            sys.exit("REFUSED: tar member %r" % m.name)
        if "/" in n:
            os.makedirs(os.path.join(dest, os.path.dirname(n)), mode=0o700, exist_ok=True)
        src = t.extractfile(m)
        fd = os.open(os.path.join(dest, n), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)
        with os.fdopen(fd, "wb") as f:
            while True:
                b = src.read(1 << 22)
                if not b:
                    break
                f.write(b)' "$OUT/out.tar" "$OUT/out" > "$OUT/extract.txt" 2>&1 || refuse 7 "extract: $(tail -1 "$OUT/extract.txt")"
"""[:-1]

JOB_QOS = r"""    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] == "debug" and rows[0][7] == "m3246"
sys.exit(0 if ok else 1)' "$OUT/sacct-job.txt" "$JID" "$NAME" || refuse 7 "job $JID is not one COMPLETED 0:0 debug m3246 $NAME row: $(head -3 "$OUT/sacct-job.txt")"
"""[:-1]

JOB_EVIDENCE = r"""  # the evidence: each of the job's PASS lines once; both verify records clean over every input; the receipt names every
  # .npz output of the driver's plan() with a digest; the phi_t copy is at its recorded digest
  for l in "^VERIFY before OK n=" "^C-NULL PASS " "^FLATTEN 139 OK " "^BUILD OK products=" "^VERIFY after OK n=" "^ORDER3 PASS "; do
    [ "$(grep -c "$l" "$OUT/job.out")" = 1 ] || refuse 7 "job.out does not hold exactly one line matching $l"
  done
  (cd "$R" && python3 -I -B -c '
import importlib.util, json, os, re, sys
d = json.load(open(sys.argv[1])); out, root, drv = sys.argv[2], sys.argv[3], sys.argv[4]
s = importlib.util.spec_from_file_location("drv", drv); b = importlib.util.module_from_spec(s); s.loader.exec_module(b)
bad = []
n = len(d["inputs"]) + len(d["cnull"])
for tag in ("before", "after"):
    try:
        v = json.load(open(os.path.join(out, "verify-%s.json" % tag)))
    except (OSError, ValueError):
        bad.append("verify-%s.json missing or unreadable" % tag)
        continue
    if not isinstance(v, dict) or v.get("bad") != [] or v.get("n") != n or len(v.get("rows", [])) != n \
            or any(r.get("got") != r.get("want") for r in v["rows"]):
        bad.append("verify-%s.json is not clean over all %d inputs" % (tag, n))
try:
    rec = json.load(open(os.path.join(out, "order3-receipt.json")))
except (OSError, ValueError):
    rec = {}
prods = {p.get("path"): p.get("sha256") for p in (rec.get("products") or []) if isinstance(p, dict)}
want = sorted(o for _n, _k, _p, outs in b.plan(d, root, root + "/deploy") for o in outs if o.endswith(".npz"))
miss = [w for w in want if not re.fullmatch(r"[0-9a-f]{64}", str(prods.get(w)))]
if miss:
    bad.append("the receipt lacks %d planned product(s), first %s" % (len(miss), miss[0]))
phi = b.entry(d, "phi_t (recorded; copied, never rebuilt)")["sha256"]
if prods.get(root + "/gen5d_fluxfix/phi_t.npz") != phi:
    bad.append("the phi_t copy is not at the recorded digest")
extra = sorted(set(prods) - set(want))
print("\n".join(bad) or "EVIDENCE OK: %d products, %d planned%s" % (len(prods), len(want), ("; extra: " + " ".join(extra)) if extra else ""))
sys.exit(1 if bad else 0)' "$INPUTS" "$OUT/out" "$ROOT" "$B/eav139_order3_build.py") > "$OUT/evidence.txt" 2>&1 \
      || refuse 7 "the evidence: $(head -3 "$OUT/evidence.txt")"
  echo "$(cat "$OUT/evidence.txt")"
"""[:-1]


def job_blocks():
    files = JOB_FILES + [f for f in gen_to_xsec5d_imports() if f not in JOB_FILES]
    return [
        ("#!/bin/bash", "#             8 fetch: the job STOPped (its lines are printed and saved in OUT/STOP-LINES.txt).", JOB_HEADER),
        *COMMON,
        ("NAME=__NAME__", "NEED_BYTES=__NEED_BYTES__",
         f"NAME={JOB_NAME}\nLIMIT={LIMIT}\nLIMIT_S={LIMIT_S}\nNEED_BYTES={need_job()}"),
        ('FILES_SHA="__FILES_SHA__"', 'FILES_SHA="__FILES_SHA__"', f'FILES_SHA="{files_sha(files)}"'),
        ("SBT=$R/$B/eavail139_b3p.sbatch.template", "SBT=$R/$B/eavail139_b3p.sbatch.template", "SBT=$R/$B/eav139_order3.sbatch"),
        ("""echo "local gates passed: P job, $(printf '%s\\n' "$FILES_SHA" | grep -c .) binding files at their shas, M $M, ack $ACK, GO $GO"
"""[:-1],
         """echo "local gates passed: P job, $(printf '%s\\n' "$FILES_SHA" | grep -c .) binding files at their shas, M $M, ack $ACK, GO $GO"
"""[:-1],
         """echo "local gates passed: order 3 job, $(printf '%s\\n' "$FILES_SHA" | grep -c .) pinned files at their shas, M $M, ack $ACK, GO $GO"
"""[:-1]),
        ("  # pscratch inputs only: every CFS source is excluded here and opened by literal path on compute (AMENDMENT 1)",
         '      || refuse 3 "the path list"', JOB_PATHS),
        ("  # the purge-age listing (binding 3 condition (b)): stat-only atimes of every REUSED input (stat does not move atime)",
         """print(" ".join(sorted(ps)))' $(for c in $CONFIGS; do echo "$B/$c"; done)) || refuse 3 "the reused list"
"""[:-1], JOB_REUSED),
        ('  sed -e "s|__FILES_LIST_SHA__|$FL_SHA|g" -e "s|__NAME__|$NAME|g" -e "s|__LIMIT__|$LIMIT|g" -e "s|__ROOT__|$ROOT|g" -e "s|__M__|$M|g" \\',
         '      -e "s|__PYTHON__|$PYTHON|g" "$SBT" > "$OUT/$NAME.sbatch" || refuse 3 "the job script"', JOB_SED),
        ("""  EPS=$(cd "$R" && python3 -I -B -c '""",
         '      < /dev/null > "$OUT/deploy.txt" 2>&1 || refuse 6 "the job root or a deploy clone failed; see deploy.txt"', JOB_DEPLOY),
        ("""  CODE=$(cd "$R" && python3 -I -B -c '""",
         """print(" ".join(sorted(code)))' $(for c in $CONFIGS; do echo "$B/$c"; done)) || refuse 3 "the code list"
"""[:-1], JOB_CODE),
        ("""  ssh_live "$HOST" "${RB[*]} \\"set -e; cd $ROOT/deploy; sha256sum $(printf '%s\\n' "$FILES_SHA" | awk 'NF == 2 { printf "%s ", $2 }') $CODE $ROOT/$NAME.sbatch\\"" \\""",
         """  ssh_live "$HOST" "${RB[*]} \\"set -e; cd $ROOT/deploy; sha256sum $(printf '%s\\n' "$FILES_SHA" | awk 'NF == 2 { printf "%s ", $2 }') $CODE $ROOT/$NAME.sbatch\\"" \\""",
         JOB_REMOTE_SHA),
        (("files, out, sb, sbsha = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]", -2),
         '      > "$OUT/remote-sha-check.txt" 2>&1 || refuse 7 "$(tail -1 "$OUT/remote-sha-check.txt")"', JOB_REMOTE_CHECK),
        ('  echo "$jid" > "$OUT/jobid.txt"', '  echo "$jid" > "$OUT/jobid.txt"', JOB_SUBMITTED),
        ("  # small files only: each family's out/ and stage/ regular files except *.npz/*.root, and the driver logs.",
         """                f.write(b)' "$OUT/out.tar" "$OUT/out" "$FAMS" > "$OUT/extract.txt" 2>&1 || refuse 7 "extract: $(tail -1 "$OUT/extract.txt")"
"""[:-1],
         JOB_FETCH_TAR),
        ('    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] in ("regular", "regular_1") and rows[0][7] == "m3246"',
         """sys.exit(0 if ok else 1)' "$OUT/sacct-job.txt" "$JID" "$NAME" || refuse 7 "job $JID is not one COMPLETED 0:0 regular m3246 $NAME row: $(head -3 "$OUT/sacct-job.txt")"
"""[:-1],
         JOB_QOS),
        ("  for c in $CONFIGS; do", "  done", JOB_EVIDENCE),
    ]


STAGE_ARGS = r"""case "$MODE" in
stage) [ "$#" -eq 3 ] || [ "$#" -eq 4 ] || { echo "REFUSED: usage: stage OUT M [--check-only]"; exit 2; }
       JID=; OUT=$2; M=$3; FLAG=${4:-} ;;
*) echo "REFUSED: unknown mode '$MODE'"; exit 2 ;;
esac"""


def stage_body():
    quota = template_block("""  ssh_live "$HOST" 'showquota' < /dev/null > "$OUT/showquota.txt" 2>&1 || refuse 6 "showquota failed"
"""[:-1],
                           '  echo "$(cat "$OUT/quota.txt")"')
    return r"""# --- the stage: the tar record from inputs.json; the preflight (writes nothing); showquota; the new job root and its three
# lists; the stage script by bash -s in the login environment; its STAGE PASS line and records
TR=$(cd "$R" && python3 -I -B -c 'import json,sys; t=json.load(open(sys.argv[1]))["tar"]; print(t["sha256"], t["hpss_path"])' "$INPUTS") \
    || refuse 3 "the tar record in inputs.json"
read -r TAR_SHA HTAR <<< "$TR"
[[ "$TAR_SHA" =~ ^[0-9a-f]{64}$ ]] && [[ "$HTAR" =~ ^/home/j/josephrb/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+\.tar$ ]] \
    || refuse 3 "the tar record '$TR'"
fsha() { local s; s=$(shasum -a 256 < "$R/$B/$1") || refuse 3 "sha256 of $1"; echo "${s%% *}"; }
MEM_SHA=$(fsha stage-members.txt); SUMS_SHA=$(fsha stage-hpss.sha256); SCR_SHA=$(fsha stage-scratch.tsv)
ssh_live "$HOST" "hostname -s; for t in hsi tar sha256sum stat find readlink /usr/bin/python3; do command -v \$t || { echo NO-TOOL \$t; exit 1; }; done; \
    hsi -q 'ls -l $HTAR' 2>&1; test ! -e $ROOT && test ! -L $ROOT || { echo ROOT-EXISTS; exit 1; }" \
    < /dev/null > "$OUT/preflight.txt" 2>&1 || refuse 6 "the preflight failed; see preflight.txt"
python3 -I -B -c '
import re, sys
t = open(sys.argv[1]).read().splitlines()
host = [l.strip() for l in t if re.fullmatch(r"login\d\d", l.strip())]
if len(host) != 1 or any(l.startswith(("NO-TOOL", "ROOT-EXISTS")) for l in t):
    sys.exit("the preflight names no single login node, or a tool is missing: %r" % t[:4])
name = sys.argv[2].rsplit("/", 1)[1]
row = [l.split() for l in t if l.rstrip().endswith(" " + name) and len(l.split()) >= 5]
if len(row) != 1 or row[0][4] != sys.argv[3]:
    sys.exit("hsi ls does not list %s once at %s bytes: %r" % (name, sys.argv[3], row))
print("preflight: %s; the archive lists at %s bytes; the job root does not exist" % (host[0], sys.argv[3]))' \
    "$OUT/preflight.txt" "$HTAR" "$TAR_BYTES" > "$OUT/preflight-check.txt" 2>&1 \
    || refuse 7 "preflight: $(tail -1 "$OUT/preflight-check.txt")"
echo "$(cat "$OUT/preflight-check.txt")"
# binding 3's showquota block, verbatim (its "P job" is this stage; NEED_BYTES is the stage's bound)
""" + quota + r"""
ssh_live "$HOST" "${RB[*]} \"set -eC; umask 077; test ! -e $ROOT; mkdir -m 700 $ROOT; test ! -L $ROOT; mkdir -m 700 $ROOT/stage-in\"" \
    < /dev/null > "$OUT/mkroot.txt" 2>&1 || refuse 6 "making the job root failed; see mkroot.txt"
for f in members.txt:stage-members.txt sums.sha256:stage-hpss.sha256 scratch.tsv:stage-scratch.tsv; do
  ssh_live "$HOST" "${RB[*]} \"set -eC; umask 077; test -d $ROOT/stage-in && test ! -L $ROOT/stage-in; cat > $ROOT/stage-in/${f%%:*}\"" \
      < "$R/$B/${f#*:}" > "$OUT/put-${f%%:*}.txt" 2>&1 || refuse 6 "writing stage-in/${f%%:*} failed"
done
kill -0 "$CAF" 2>/dev/null || refuse 3 "caffeinate (pid $CAF) is no longer running"
echo "stage start $(date -u +%T)Z"
ssh_live "$HOST" "bash -s -- $ROOT $MEM_SHA $SUMS_SHA $SCR_SHA $TAR_SHA $HTAR" < "$STAGE" > "$OUT/stage.out" 2> "$OUT/stage.err"
src=$?
echo "stage rc=$src $(date -u +%T)Z"
grep '^\[STOP\]' "$OUT/stage.out" > "$OUT/STOP-LINES.txt"
for f in refs.json stage.log; do
  ssh_live "$HOST" "${RB[*]} \"test -f $ROOT/stage/$f && test ! -L $ROOT/stage/$f || exit 1; cat $ROOT/stage/$f\"" \
      < /dev/null > "$OUT/$f" 2> "$OUT/get-$f.err" || echo "WARNING: $ROOT/stage/$f could not be read (see get-$f.err)"
done
if [ -s "$OUT/STOP-LINES.txt" ] || [ "$src" != 0 ]; then
  echo "=== [STOP] lines for cov2d and the director, verbatim ==="; cat "$OUT/STOP-LINES.txt"
  date -u +%FT%TZ > "$OUT/end_utc.txt"
  refuse 8 "the stage STOPped (rc $src); send OUT/STOP-LINES.txt to cov2d and the director now, verbatim, and touch nothing on NERSC"
fi
[ "$(grep -c '^STAGE PASS ' "$OUT/stage.out")" = 1 ] || refuse 7 "stage.out does not hold exactly one STAGE PASS line"
ssh_live "$HOST" "${RB[*]} \"grep -qx 'STAGE PASS' $ROOT/STAGE-PASS.txt\"" < /dev/null > "$OUT/pass-check.txt" 2>&1 \
    || refuse 7 "STAGE-PASS.txt does not say STAGE PASS"
python3 -I -B -c '
import json, sys
r = json.load(open(sys.argv[1]))
rows = r["refs"]
ok = len(rows) == 8 and all("copied_from" in x for x in rows)
for x in rows:
    t = [y for y in x["tried"] if y.get("result") == "copied"]
    print("%s  from %s  atime age %s d" % (x["at"].rsplit("/", 1)[1], x.get("copied_from"), t[0].get("atime_age_days") if t else None))
sys.exit(0 if ok else "refs.json does not record 8 copied references")' "$OUT/refs.json" > "$OUT/refs-check.txt" 2>&1 \
    || refuse 7 "refs: $(tail -1 "$OUT/refs-check.txt")"
cat "$OUT/refs-check.txt"
echo "$(grep '^STAGE PASS ' "$OUT/stage.out")"
"""[:-1]


def stage_blocks():
    tb, _ = tar_bytes()
    return [
        ("#!/bin/bash", "#             8 fetch: the job STOPped (its lines are printed and saved in OUT/STOP-LINES.txt).", STAGE_HEADER),
        ('case "$MODE" in', "esac", STAGE_ARGS),
        *COMMON,
        ("NAME=__NAME__", "NEED_BYTES=__NEED_BYTES__", f"NAME={STAGE_NAME}\nNEED_BYTES={need_stage()}\nTAR_BYTES={tb}"),
        ('FILES_SHA="__FILES_SHA__"', 'FILES_SHA="__FILES_SHA__"', f'FILES_SHA="{files_sha(STAGE_FILES)}"'),
        ("SBT=$R/$B/eavail139_b3p.sbatch.template", "SBT=$R/$B/eavail139_b3p.sbatch.template", "STAGE=$R/$B/eav139_order3_stage.sh"),
        ("LOG=${EAV139_LOG:?EAV139_LOG (the submission log) is required}",
         "LOG=${EAV139_LOG:?EAV139_LOG (the submission log) is required}",
         "# no submission log: the stage submits no job"),
        ('[ ! -L "$LOG" ] || refuse 3 "the submission log is a symlink"', "fi", ""),
        ("""echo "local gates passed: P job, $(printf '%s\\n' "$FILES_SHA" | grep -c .) binding files at their shas, M $M, ack $ACK, GO $GO"
"""[:-1],
         """echo "local gates passed: P job, $(printf '%s\\n' "$FILES_SHA" | grep -c .) binding files at their shas, M $M, ack $ACK, GO $GO"
"""[:-1],
         """echo "local gates passed: order 3 stage, $(printf '%s\\n' "$FILES_SHA" | grep -c .) pinned files at their shas, M $M, ack $ACK, GO $GO"
"""[:-1]),
        ('NEED=1800; [ "$MODE" = submit ] && NEED=7200', 'NEED=1800; [ "$MODE" = submit ] && NEED=7200',
         'NEED=7200                     # the stage fetches and checks a 7.5 GB archive: two hours of cert'),
        ("submit)", "esac", stage_body()),     # the body's case: resolved by build_one() from its unique submit) line
    ]


def build_one(blocks):
    tmpl = TEMPLATE.read_text().split("\n")
    # the template has two `case "$MODE" in` lines (argument parsing and the body): resolve the body's by its next line
    fixed = []
    for first, last, new in blocks:
        if isinstance(first, tuple):            # (a unique line, an offset): the block starts that many lines from it
            hits = [k for k, l in enumerate(tmpl) if l == first[0]]
            if len(hits) != 1:
                raise Refused(f"offset anchor found {len(hits)} times: {first[0]!r}")
            fixed.append((tmpl[hits[0] + first[1]], last, new, hits[0] + first[1]))
            continue
        if first == "submit)":
            i = [k for k, l in enumerate(tmpl) if l == "submit)"]
            if len(i) != 1:
                raise Refused("the body's submit) line is not unique")
            fixed.append(("case \"$MODE\" in#BODY", last, new, i[0] - 1))
        else:
            fixed.append((first, last, new, None))
    spans = []
    for first, last, new, at in fixed:
        if at is None:
            hits = [k for k, l in enumerate(tmpl) if l == first]
            if len(hits) != 1:
                if first == 'case "$MODE" in':
                    hits = hits[:1]          # argument parsing: the FIRST of the two (the body's is replaced as #BODY)
                else:
                    raise Refused(f"first anchor found {len(hits)} times: {first!r}")
            i = hits[0]
        else:
            i = at
            if first.endswith("#BODY") and tmpl[i] != 'case "$MODE" in':
                raise Refused("the line before submit) is not the body's case")
        j = next((k for k in range(i, len(tmpl)) if tmpl[k] == last), None)
        if j is None:
            raise Refused(f"last anchor not found after {first!r}: {last!r}")
        spans.append((i, j, new))
    spans.sort()
    for (a, b, _), (c, d, _) in zip(spans, spans[1:]):
        if c <= b:
            raise Refused(f"two blocks overlap at template lines {a + 1}-{b + 1} and {c + 1}-{d + 1}")
    out = list(tmpl)
    for i, j, new in reversed(spans):
        out[i:j + 1] = new.split("\n") if new != "" else []
    text = "\n".join(out)
    if re.search(r"__[A-Z_]+__", "\n".join(l for l in text.split("\n") if "s|__ROOT__|" not in l)):
        raise Refused("a placeholder is left")
    if re.search(r"\$CONFIGS|\$FAMS|\$EPS|\$PAR\b|eav139-b3-p2|binding3", text.replace("../binding3/eavail139_b3p_connect.template.sh", "")):
        raise Refused("a binding-3-only name is left: " + re.search(r"\$CONFIGS|\$FAMS|\$EPS|\$PAR\b|eav139-b3-p2|binding3",
                      text.replace("../binding3/eavail139_b3p_connect.template.sh", ""))[0])
    return text, [(i, j) for i, j, _ in spans]


OUTPUTS = {"eav139_order3_connect.sh": job_blocks, "eav139_order3_stage_connect.sh": stage_blocks}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    check = argv == ["--check"]
    if argv not in ([], ["--check"]):
        print(__doc__)
        return 2
    bad = []
    for name, blocks in OUTPUTS.items():
        try:
            text, _ = build_one(blocks())
        except Refused as e:
            print(f"REFUSED {name}: {e}")
            return 2
        dst = HERE / name
        if check:
            if not dst.is_file() or dst.read_text() != text:
                bad.append(name)
            continue
        dst.write_text(text)
        os.chmod(dst, 0o755)
        print(f"{hashlib.sha256(text.encode()).hexdigest()}  {name}")
    if check:
        print("connects: " + ("OK" if not bad else "DRIFT " + " ".join(bad)))
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
