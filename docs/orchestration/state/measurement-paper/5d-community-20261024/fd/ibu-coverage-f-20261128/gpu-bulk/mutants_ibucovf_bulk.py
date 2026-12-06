"""Mutation run for IBUCOV-F's bulk package (BINDING-3 amendment 5): each mutant must make the bulk test suite fail.

Each mutant is applied to a COPY laid out at the repository depth (nothing here is edited): this directory's files,
the bound package files, the stage receipt, the CPU pilot's verdict, the two recorded central_G18 products (which
test_ibucovf_gpu, imported by the bulk tests, reads), and links to the repository's nd-unfolding and 2d-unfolding. A
template mutant re-renders the bulk driver in the copy. The runner refuses (exit 7, CLASS-LIST) unless the test file's
TestCase classes are CLASSES.
usage: OMP_NUM_THREADS=1 nice -n 10 python3 -I -B mutants_ibucovf_bulk.py [NAME ...]
"""
import ast
import re
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
ROOT = PKG.parents[6]
CLASSES = ("Bulk", "BulkRev2", "BulkDriver", "BulkRev43")
OWN = ("ibucovf_gpu.py", "ibucovf_bulk.py", "bulk-plan-gpu.json", "bulk-plan-cpu.json",
       "ibucovf_bulk_connect.template.sh", "ibucovf_bulk_connect.sh", "make_bulk_driver.py", "test_ibucovf_bulk.py",
       "test_ibucovf_gpu.py", "ibucovf_gpu_connect.template.sh", "make_gpu_driver.py")
BOUND = ("ibucov_f_decide.py", "ibucov_f_jobs.py", "ibucov_f_remote.py", "config.json", "ibucov_f_unit.py",
         "ibucov_f_readout.py", "ibucov_f_core.py")
RECORDED = ("receipts/connects-20261202/fetch-pilot-20261203T041251Z/pilot-verdict.txt",
            "receipts/connects-20261202/fetch-pilot-20261203T041251Z/pilot/central_G18.npz",
            "receipts/connects-20261202/fetch-pilot-20261203T041251Z/pilot/central_G18.done",
            "receipts/connects-20261204/fetch-repro-20261204T002721Z/gpu/central_G18.npz",
            "receipts/connects-20261204/fetch-repro-20261204T002721Z/gpu/central_G18.done")
STAGE = "receipts/connects-20261202/stage-20261202T130521Z"
B, T = "ibucovf_bulk.py", "ibucovf_bulk_connect.template.sh"

MUTANTS = [
    # ibucovf_bulk.py: the plan
    ("b-verdict-sha-off", B, "    if sha(raw) != VERDICT_SHA:\n", "    if False:\n"),
    # REMOVED b-verdict-go-off: the verdict is pinned by VERDICT_SHA, so its GO line cannot differ (equivalent).
    # REMOVED b-units-count-off: the declared units come from the bound jobs.tune_units over cov2d's pinned bands; no input can make the count or distinctness differ, so the check cannot change an outcome (equivalent; kept as defence).
    ("b-route-off", B, '    if route not in ROUTES:\n        raise ValueError("route %r is not gpu or cpu" % route)\n', ""),
    ("b-lanes-gpu-as-cpu", B, 'lanes = gpu.lanes_allowed_gpu(rss) if route == "gpu" else jobs.lanes_allowed(rss)',
     "lanes = jobs.lanes_allowed(rss)"),
    # REMOVED b-plan-once-off: the bound jobs.pack deals every unit to exactly one lane, so the packed plan always holds each unit once (equivalent; kept as defence).
    ("b-load-schema-off", B, 'if p.get("schema") != "ibucovf-bulk-plan/1" or p.get("route") not in ROUTES or p.get("n_units") != N_UNITS:',
     "if False:"),
    # REMOVED b-load-distinct-off: the declared-unit equality just below implies 1132 distinct units (equivalent).
    ("b-load-units-off", B, "    if sorted(flat) != sorted(declared_units()):\n", "    if False:\n"),
    ("b-load-limit-off", B, ' and j["limit"] == jobs.hms(j["limit_s"])):', "):"),
    ("b-load-names-off", B, 'if names != ["%s%d" % (fam, i) for i in range(1, len(names) + 1)]:', "if False:"),
    # REMOVED b-job-of-off: load_plan admits only plans whose job names are distinct, so job_of never sees a repeated name on a plan the driver uses (equivalent there; the hand-made plan in test_rev3_helpers shows the check itself).
    ("b-sbatch-deploy-off", B, '        raise ValueError("DEPLOY must be a full 40-hex commit")\n    if qos not in CHARGE_FACTOR',
     '        pass\n    if qos not in CHARGE_FACTOR'),
    ("b-sbatch-route", B, 'if p["route"] == "gpu":\n        text = gpu.sbatch_gpu', 'if p["route"] != "cpu-never":\n        text = gpu.sbatch_gpu'),
    ("b-sbatch-python-off", B, "    return gpu._with_python(text)\n\n\ndef charged_limit_s", "    return text\n\n\ndef charged_limit_s"),
    ("b-out-dir", B, 'OUT_DIR = "out-bulk"', 'OUT_DIR = "out"'),
    ("b-smoke-lanes-one", B, 'SMOKE_LANES = [["rep_G18_s48_1"], ["rep_G18_s51_1"]]', 'SMOKE_LANES = [["rep_G18_s48_1", "rep_G18_s51_1"]]'),
    ("b-smoke-out", B, 'SMOKE_OUT = "out-smoke"', 'SMOKE_OUT = "out-bulk"'),
    # the smoke's steps
    ("b-steps-count-off", B, "        if len(hit) != 1 or len(hit[0]) != 7:\n", "        if not hit or len(hit[0]) != 7:\n"),
    ("b-steps-fields", B, "_j, _name, state, code, start, end, _elapsed = hit[0]", "_j, state, code, start, end, _name, _elapsed = hit[0]"),
    ("b-steps-state-off", B, 'if state != "COMPLETED" or code != "0:0":', 'if state != "COMPLETED":'),
    # REMOVED b-steps-order-off: the overlap inequality alone already rejects a reversed or empty interval (equivalent).
    ("b-steps-overlap-off", B, 'if not bad and not max(iv["0"][0], iv["1"][0]) < min(iv["0"][1], iv["1"][1]):', "if False:"),
    ("b-steps-touch", B, 'not max(iv["0"][0], iv["1"][0]) < min(iv["0"][1], iv["1"][1])',
     'not max(iv["0"][0], iv["1"][0]) <= min(iv["0"][1], iv["1"][1])'),
    # the stage receipt
    ("b-staged-format-off", B, 'if len(f) != 5 or f[0] != "STAGED" or not f[4].isdigit():', "if False:"),
    ("b-remap-format-off", B, 'if len(rm) != 1 or len(rm[0]) != 7 or rm[0][0] != "REMAPPED" or not rm[0][3].startswith("/"):',
     "if False:"),
    ("b-staged-missing-off", B, 'bad = ["%s missing from the stat" % p for p in sorted(set(want) - set(got))]', "bad = []"),
    ("b-staged-extra-off", B, 'bad += ["%s is not in the staged set" % p for p in sorted(set(got) - set(want))]', "pass"),
    ("b-staged-size-off", B, 'elif (kind, size) != ("file", str(s)):', 'elif kind != "file":'),
    ("b-remap-nonempty-off", B, 'if kind != "file" or not size.isdigit() or int(size) <= 0:', 'if kind != "file":'),
    ("b-staged-plan-sha-off", B, '    if sha(sums_raw) != sums_sha:\n        raise ValueError("the stage receipt\'s SHA256SUMS is not %s" % sums_sha)\n    want = {}',
     '    if False:\n        raise ValueError("the stage receipt\'s SHA256SUMS is not %s" % sums_sha)\n    want = {}'),
    ("b-staged-plan-digest-off", B, '        if want.get("./" + n) != sha(b):\n', "        if False:\n"),
    ("b-staged-path-off", B, 'if not (SAFE_PATH.fullmatch(path) and path.startswith(STAGE_PREFIX) and "/../" not in path):', "if False:"),
    # the merge
    ("b-merge-jobmap-off", B, 'if sorted(jobmap) != sorted(j["name"] for j in p["jobs"]) or len(set(jobmap.values())) != len(jobmap):',
     "if False:"),
    ("b-merge-set-off", B, "        if set(node) != want or present != want:\n", "        if set(node) != want:\n"),
    # REMOVED b-merge-dup-off: on a validated plan each product belongs to one job, and the O_EXCL write refuses a
    # second copy anyway (equivalent). REMOVED b-merge-count-off: the per-job exact product sets of a validated plan
    # already make the count 1132 (equivalent).
    ("b-merge-digest-off", B, "            if sha(b) != node[n]:\n", "            if False:\n"),
    # premium
    ("b-qos-swap-off", B, '    if qos == "premium":\n        text = gpu._swap(text, "#SBATCH -q regular\\n", "#SBATCH -q premium\\n")\n', ""),
    ("b-qos-route-off", B, 'if qos not in CHARGE_FACTOR or (qos == "premium" and p["route"] != "gpu"):', "if qos not in CHARGE_FACTOR:"),
    ("b-charge-factor", B, 'CHARGE_FACTOR = {"premium": 2, "regular": 1}', 'CHARGE_FACTOR = {"premium": 1, "regular": 1}'),
    ("b-charged-factor-off", B, 'return sum(j["limit_s"] for j in p["jobs"]) * CHARGE_FACTOR[qos]', 'return sum(j["limit_s"] for j in p["jobs"])'),
    ("b-charged-qos-off", B, '    if qos not in CHARGE_FACTOR:\n        raise ValueError("qos %r" % qos)\n', ""),
    ("b-qos-path-strict", B, 'if raw == (q + "\\n").encode():', "if raw.strip() == q.encode():"),
    ("b-qos-pin-premium", B, 'QOS_PIN = {"premium": "gpu_premium"', 'QOS_PIN = {"premium": "gpu_regular"'),
    # rev 2: the log, intent, append
    ("b-log-newline-off", B, '    if raw and not raw.endswith(b"\\n"):\n        raise ValueError("the submission log does not end',
     '    if False:\n        raise ValueError("the submission log does not end'),
    ("b-log-dup-off", B, "        if jid in seen:\n", "        if False:\n"),
    ("b-log-limit-off", B, "        if not 0 < lim <= LOG_MAX_LIMIT_S:\n", "        if False:\n"),   # rev 4.3: re-anchored
    ("b-log-regex-wide", B, 'LOG_LINE = re.compile(r"([1-9][0-9]*) ([0-9]+) (ibucovf_[a-z0-9_]+)")',
     'LOG_LINE = re.compile(r"([0-9]+) +(-?[0-9]+) (\\S+)")'),
    ("b-log-leading-zero", B, 'LOG_LINE = re.compile(r"([1-9][0-9]*) ', 'LOG_LINE = re.compile(r"([0-9]+) '),
    ("b-log-snapshot-sha-off", B, "    if want_sha is not None and sha(raw) != want_sha:\n", "    if False:\n"),
    ("b-log-find-once", B, '    if len(hits) != 1:\n        raise ValueError("%s is logged', '    if not hits:\n        raise ValueError("%s is logged'),
    ("b-names-exact", B, "    return sorted(set(names) & got)", "    return sorted(n for n in names if any(n in g for g in got))"),
    ("b-intent-off", B, "        if sum(1 for _j, l, nn in rows if nn == n and l == lim) < k:", "        if False:"),
    ("b-intent-multi", B, "if nn == n and l == lim) < k:", "if nn == n and l == lim) < 1:"),
    ("b-intent-limit", B, "if nn == n and l == lim) < k:", "if nn == n) < k:"),
    ("b-append-newline-off", B, '    if raw and not raw.endswith(b"\\n"):\n        raise ValueError("%s does not end',
     '    if False:\n        raise ValueError("%s does not end'),
    # rev 2: squeue, cancel, the CPU gate, the verdict, the pairs, the record
    ("b-squeue-name", B, "rows[0][0] == jid and rows[0][1] == name", "rows[0][0] == jid"),
    ("b-squeue-account", B, "and rows[0][2] == ACCOUNT[route]", "and True"),
    ("b-squeue-qos", B, "and rows[0][3] in SCHED_QOS[(route, qos)]", "and True"),
    ("b-squeue-limit", B, "and rows[0][4] == squeue_limit(limit_s) and", "and"),
    ("b-squeue-nodes", B, 'and rows[0][5] == "1" and', "and"),
    ("b-squeue-gres", B, "and rows[0][6] in SCHED_GRES[route])", ")"),
    ("b-cancel-state", B, 're.fullmatch(r"CANCELLED( by [0-9]+)?", rows[-1][1]) is not None)', 'rows[-1][1].startswith("CANCELLED"))'),
    ("b-cpu-gate-keep", B, "keep = lambda name: not name.lower().startswith(gpu.GPU_FAMILY)", "keep = lambda name: True"),
    ("b-verdict-jid", B, '(("smoke_jid", jid), ', "("),
    ("b-verdict-deploy", B, '("deploy_head", deploy),', ""),
    ("b-verdict-plan", B, '("plan_sha256", plan_sha)):', "):"),
    ("b-verdict-qos-off", B, '    if v.get("qos_path") not in CHARGE_FACTOR:\n', "    if False:\n"),
    # REMOVED b-pairs-dup: log ids are unique and each pair must be a logged row, so a repeated id is caught there (equivalent).
    ("b-pairs-logged", B, "or (f[0], f[1]) not in logged:", ":"),
    ("b-record-qos-one", B, "if seen != pairs or len(qs) != 1:", "if seen != pairs:"),
    # rev 3: receipt, log, probe, verdict, record, pairs, markers, manifest, polls
    ("b-receipt-pin", B, '    if sha(sums_raw) != sums_sha:\n        raise ValueError("the stage receipt\'s SHA256SUMS is not %s" % sums_sha)\n    raw = {}',
     '    if False:\n        raise ValueError("the stage receipt\'s SHA256SUMS is not %s" % sums_sha)\n    raw = {}'),
    ("b-receipt-digest", B, '        b = read_regular(stage / n[2:])\n        if sha(b) != d:\n', '        b = read_regular(stage / n[2:])\n        if False:\n'),
    ("b-receipt-go-staged", B, 'if raw.get("./staged-check.txt") != b"GO: 18 copies staged at their digests\\n":', "if False:"),
    ("b-receipt-go-remap", B, 'if not raw.get("./remap-check.txt", b"").startswith(b"GO: "):', "if False:"),
    ("b-read-regular", B, "    if not stat.S_ISREG(st_.st_mode):\n", "    if False:\n"),
    ("b-log-append-dup", B, 'if not re.fullmatch(r"[1-9][0-9]*", jid) or any(j == jid for j, _l, _n in rows):', 'if not re.fullmatch(r"[1-9][0-9]*", jid):'),
    ("b-limit-minute", B, " and j[\"limit_s\"] % 60 == 0\n", "\n"),
    ("b-probe-rc", B, 'return "premium" if rc_raw == b"0\\n" and b"to start at" in out_raw else "regular"',
     'return "premium" if b"to start at" in out_raw else "regular"'),
    ("b-probe-phrase", B, 'return "premium" if rc_raw == b"0\\n" and b"to start at" in out_raw else "regular"',
     'return "premium" if rc_raw == b"0\\n" else "regular"'),
    ("b-verdict-steps-off", B, "            steps_overlap((\"\\n\".join(steps) + \"\\n\").encode(), jid):", "            False:"),
    ("b-record-verified", B, ' or f[5] != "1"\n                or f[6] != "verified" or', ' or f[5] != "1"\n                or'),
    ("b-record-account", B, "or f[1] in seen or f[2] != ACCOUNT[route] or", "or f[1] in seen or"),
    ("b-record-limit", B, " or (limits is not None and f[4] != squeue_limit(limits[f[1]]))):", "):"),
    ("b-pairs-once", B, "        if sum(1 for _j, _l, n in rows if n == name) != 1:\n", "        if False:\n"),
    ("b-markers-job", B, ' or str(d.get("job")) != jid\n', "\n"),
    # REMOVED b-markers-deploy: read_unit (run on every marker right after) refuses a marker whose deploy_head is not the bound deploy (equivalent).
    ("b-manifest-dup", B, "    if len(names) != len(set(names)):\n", "    if False:\n"),
    ("b-polls-rc", B, "seen = next((t for k, rc, t in out if rc == 0 and t), None)", "seen = next((t for k, rc, t in out if t), None)"),
    ("t-smoke-unit", T, 'if not isinstance(d, dict) or d.get("unit") != u or', 'if not isinstance(d, dict) or'),
    ("t-smoke-sizes", T, ' or any(int(sizes[n]) != len(got[n]) for n in man):', ":"),
    ("t-smoke-node-names", T, 'if set(node) != {u + "." + e for u in units for e in ("done", "npz", "root")}:', "if False:"),
    ("t-smoke-dupkey", T, "    d = json.loads(b, object_pairs_hook=nodupes)", "    d = json.loads(b)"),
    ("t-fetch-smoke-record", T, '[ "$(blob "$SD" submit-record.tsv)" = "$(printf', '[ -n "$(printf'),
    ("t-fetch-smoke-probe", T, 'QP=$(python3 -I -B "$BULK" probe-qos <(blob "$SD" test-only-premium.rc) <(blob "$SD" test-only-premium.txt))',
     'QP=$(python3 -I -B "$BULK" qos-path "$SD/qos-path.txt" | cut -d" " -f1)'),
    ("t-manifest-off", T, '|| refuse 7 "the fetch of $name: $(tail -1 "$OUT/manifest-$jid.txt")"', "|| true"),
    ("t-markers-off", T, '|| refuse 7 "the markers: $(tail -1 "$OUT/markers.txt")"', "|| true"),
    ("t-checkonly-log", T, 'if [ "$MODE" != smoke ]; then [ -f "$LOG" ] || refuse 3 "no submission log"; fi',
     'if [ "$MODE" = smoke ] && [ ! -e "$LOG" ]; then : > "$LOG"; fi; if [ "$MODE" != smoke ]; then [ -f "$LOG" ] || refuse 3 "no submission log"; fi'),
    # rev 4: probe provenance, live smoke, lock, polls, cancel order, fetch inputs, merge
    ("b-probe-shas", B, '        if v.get("probe_rc_sha256") != sha(probe_rc) or v.get("probe_out_sha256") != sha(probe_out):\n', "        if False:\n"),
    ("b-probe-derive", B, '        if qos_from_probe(probe_rc, probe_out) != v["qos_path"]:\n', "        if False:\n"),
    ("b-verdict-write-probe", B, " or qos_from_probe(probe_rc, probe_out) != qos:", ":"),
    ("b-polls-order", B, "            if int(m.group(1)) != len(polls) + 1:\n", "            if False:\n"),
    ("b-pairs-limit", B, "        if [l for j, l, n in rows if n == name] != [plan_lim[name]]:\n", "        if False:\n"),
    ("t-lock-off", T, 'mkdir "$LOG.lock" 2>/dev/null || refuse 3', "true || refuse 3"),
    ("t-lock-release", T, "  trap 'rmdir \"$LOG.lock\" 2>/dev/null' EXIT\n", ""),
    ("t-live-smoke-row", T, '|| refuse 5 "the smoke $SJ is not, live,', '|| echo "the smoke $SJ is not, live,'),
    ("t-live-smoke-steps", T, '|| refuse 7 "the smoke, live:', '|| echo "the smoke, live:'),
    ("t-cpu-record-qos", T, '|| refuse 5 "job $jid: the submit record\'s QOS is not sacct\'s"', "|| true"),
    ("t-merge-off", T, '|| refuse 7 "merge: $(tail -1 "$OUT/merge.txt")"', "|| true"),
    # the bulk driver template: routes, pins, receipt, log
    ("t-route-off", T, 'case "$ROUTE" in gpu|cpu) ;; *) echo "REFUSED: IBUCOVF_ROUTE must be gpu or cpu"; exit 2 ;; esac', ":"),
    ("t-smoke-cpu-off", T, '[ "$ROUTE" = gpu ] || { echo "REFUSED: $MODE is for the gpu route only"; exit 2; }', "true"),
    ("t-plan-pin-off", T, 'if [ "$ROUTE" = gpu ]; then pin "$PLAN" "$PLAN_GPU_SHA";', 'if [ "$ROUTE" = gpu ]; then :;'),
    # REMOVED t-stage-sums-pin-off: the shell pin is gone; the receipt is read once in receipt-check (b-receipt-pin).
    # REMOVED t-stage-verify-off: the shell shasum -c is gone; receipt-check verifies each digest (b-receipt-digest).
    # REMOVED t-stage-go-staged: the GO lines are checked on the hashed bytes in receipt-check (b-receipt-go-staged).
    # REMOVED t-stage-go-remap: as above (b-receipt-go-remap).
    ("t-log-check-off", T, 'LOGSHA=$(python3 -I -B "$BULK" log-check "$LOG") || refuse 3', 'LOGSHA=$(shasum -a 256 "$LOG" | cut -c1-64) || refuse 3'),
    ("t-intent-check-off", T, 'IC=$(python3 -I -B "$BULK" intent-check "$INTENT" "$LOG" "$LOGSHA") || refuse 3', "IC=ok || refuse 3"),
    ("t-cert-budget", T, '[ "$left" -ge "$NEED" ] 2>/dev/null', '[ "$left" -gt 1800 ] 2>/dev/null'),
    # the verdict and the handoffs
    # REMOVED t-qos-path-env-off: the gate is gone. bulk and fetch-bulk no longer read qos-path.txt from IBUCOVF_SMOKE_DIR;
    # the QOS path now comes only from the committed smoke verdict (t-verdict-tracked-off, t-verdict-clean-off,
    # t-verdict-check-off; b-verdict-qos-off).
    # REMOVED t-qos-path-read-off: the gate is gone, as above; the verdict's qos_path is validated by verdict-check
    # (t-verdict-check-off, b-verdict-qos-off). fetch-smoke still reads the smoke OUT's qos-path.txt (b-qos-path-strict).
    # REMOVED t-smoke-dir-off: the smoke-verdict.txt "SMOKE PASS <jid>" check is gone; the JSON verdict replaces it
    # (t-verdict-check-off; b-verdict-jid, b-verdict-deploy, b-verdict-plan).
    # REMOVED t-smoke-dir-env-off: IBUCOVF_SMOKE_DIR is gone; IBUCOVF_SMOKE_VERDICT replaces it, and a missing or empty
    # verdict path is refused by the committed-file check (t-verdict-tracked-off).
    # REMOVED t-smoke-logged-off: the awk lookup is rewritten as log-find on the strict log snapshot; its
    # exactly-once rule is covered by b-log-find-once (and the strict parse by b-log-dup-off, b-log-regex-wide).
    # REMOVED t-smoke-pass-off: the one PASS condition is split into four, covered by t-smoke-pass-verdict,
    # t-smoke-marker-job and t-smoke-marker-deploy; the unit-name condition is t-smoke-unit (a .done whose JSON names
    # another unit than its member name: test_smoke_unit_and_sums_rules). (Rev 2 called it unreachable: that was wrong.)
    # REMOVED t-fetch-logged-off: the per-name awk count is rewritten as pairs-check against the log snapshot
    # (b-pairs-logged, b-record-qos-one; the log's own uniqueness by b-log-dup-off).
    ("t-verdict-tracked-off", T, '  committed "$VD" smoke-verdict.json test-only-premium.rc test-only-premium.txt \\\n', '  true \\\n'),
    ("t-committed-bd-off", T, '  committed "$BD" exempt-pairs.txt submit-record.tsv ||', '  true ||'),
    ("t-committed-sd-off", T, '  committed "$SD" exempt-pairs.txt submit-record.tsv test-only-premium.rc test-only-premium.txt \\\n', '  true \\\n'),
    ("t-verdict-check-off", T, 'QP=$(python3 -I -B "$BULK" verdict-check <(blob "$VD" smoke-verdict.json)', 'QP=premium; : $(python3 -I -B "$BULK" verdict-check <(blob "$VD" smoke-verdict.json)'),
    ("t-smoke-out-pairs-off", T, '[ "$(blob "$SD" exempt-pairs.txt)" = "$SJ $SMOKE" ] || refuse 3', "true || refuse 3"),
    # REMOVED t-smoke-out-env-off: an empty IBUCOVF_SMOKE_SUBMIT_DIR fails the exempt-pairs read just after (equivalent).
    ("t-record-qos-off", T, 'RQ=$(python3 -I -B "$BULK" record-qos "$OUT/submit-record.tsv" "$OUT/jobmap.tsv" "$ROUTE" "$PLAN") || refuse 3',
     'RQ=$PIN || refuse 3'),
    # the fence and gates
    ("t-fence-off", T, '|| refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"', "|| true"),
    ("t-smoke-once-off", T, '[ "$g" = 0 ] || refuse 5 "a smoke job exists already', 'true || refuse 5 "a smoke job exists already'),
    ("t-bulk-again-off", T, '[ "$g" = 0 ] || refuse 5 "a plan job exists already', 'true || refuse 5 "a plan job exists already'),
    ("t-smoke-gate-off", T, '|| refuse 5 "the GPU gate (smoke): $(tail -1 "$OUT/gate.txt")"', "|| true"),
    ("t-bulk-gate-off", T, '|| refuse 5 "the GPU gate: $(tail -1 "$OUT/gate.txt")"', "|| true"),
    ("t-gate-charged", T, 'CHARGED=$(python3 -I -B "$BULK" charged "$PLAN" "$QP")', "CHARGED=$NJ"),
    ("t-cpu-gate-off", T, '|| refuse 5 "the CPU gate: $(tail -1 "$OUT/gate.txt")"', "|| true"),
    ("t-staged-off", T, '|| refuse 7 "the staged copies: $(head -3 "$OUT/staged-check.txt")"', "|| true"),
    ("t-deploy-off", T, '|| refuse 7 "the deploy is not M, clean, with the bound unit and config"', "|| true"),
    ("t-fetch-deploy-off", T, '  done < "$OUT/jobmap.tsv"\n  deploy_check\n', '  done < "$OUT/jobmap.tsv"\n'),
    # REMOVED t-mkdir-exist-off and t-mkdir-p: a plain mkdir fails on an existing path, and the existence test precedes
    # it, so either change alone leaves the refusal (equivalent).
    # the premium probe
    # REMOVED t-premium-probe-grep: the probe is decided in probe-qos from the recorded rc and output (b-probe-phrase, b-probe-rc).
    # REMOVED t-premium-probe-always: QP is reassigned from probe-qos right after the probe, so its initial value never reaches an outcome (equivalent).
    # the submit
    ("t-bulk-qos-arg", T, '"$CONFIG" "$M" "$QP" > "$OUT/$name.sbatch"', '"$CONFIG" "$M" > "$OUT/$name.sbatch"'),
    ("t-submit-qos-arg", T, 'submit_one "$name" "$lim" "$OUT/$name.sbatch" "$QP"', 'submit_one "$name" "$lim" "$OUT/$name.sbatch" regular'),
    ("t-opts-account", T, 'printf \'%s\' "--account=m3246 --qos=', 'printf \'%s\' "--account=m3246_g --qos='),
    ("t-opts-time", T, '--account=m3246_g --qos=$3 --time=$(( $2 / 60 ))', '--account=m3246_g --qos=$3 --time=$(( $2 / 60 + 1 ))'),
    ("t-opts-gpus", T, ' -C gpu --gpus-per-node=4"', ' -C gpu"'),
    ("t-opts-nodes", T, '--job-name=$1 -N 1 --exclusive --no-requeue -C gpu', '--job-name=$1 --exclusive --no-requeue -C gpu'),
    ("t-opts-off", T, "sbatch --parsable $opts \\$c", "sbatch --parsable \\$c"),
    # rev 4.1 (the director's closure ruling of 2026-12-05)
    ("t41-jobf-link-off", T, "test ! -L $jobf; test ! -L $NS/jobs; ", "test ! -L $NS/jobs; "),
    ("t41-realpath-off", T, 'python3 -I -B "$BULK" staged-real-check', ': python3 -I -B "$BULK" staged-real-check'),
    ("b41-real-equal", B, 'for p, r in zip(paths, got) if r != p]', 'for p, r in zip(paths, got) if False]'),
    ("t41-inv-since-off", T, 'cat "$OUT/sacct-gpu.txt" "$OUT/sacct.txt" > "$OUT/sacct-all.txt"', 'cat "$OUT/sacct.txt" > "$OUT/sacct-all.txt"'),
    ("t41-presubmit-since", T, "--name=$name -S $GPU_SINCE)", "--name=$name -S now-14days)"),
    ("t-sha-check-off", T, 'echo \\"$ssha  \\$c\\" | sha256sum -c --status -; ', ""),
    ("t-unset-off", T, 'UNSETENV="vs=', 'UNSETENV="true; : vs='),
    ("t-inv-squeue-rc", T, "q=\\$(squeue --me -h --name=$name) || exit 1;", "q=\\$(squeue --me -h --name=$name) || true;"),
    ("t-inv-sacct-rc", T, "q=\\$(sacct -X -n --name=$name -S $GPU_SINCE) || exit 1;", "q=\\$(sacct -X -n --name=$name -S $GPU_SINCE) || true;"),   # rev 4.1: re-anchored
    ("t-inv-squeue-empty", T, '--name=$name) || exit 1; test -z \\"\\$q\\"; q=', '--name=$name) || exit 1; q='),
    ("t-inv-sacct-empty", T, '-S $GPU_SINCE) || exit 1; test -z \\"\\$q\\"; test -f', '-S $GPU_SINCE) || exit 1; test -f'),   # rev 4.1: re-anchored
    # REMOVED t-name-squeue-off: rewritten as the checked query; see t-inv-squeue-rc and t-inv-squeue-empty.
    # REMOVED t-name-sacct-off: rewritten as the checked query; see t-inv-sacct-rc and t-inv-sacct-empty.
    ("t-intent-append-off", T, 'python3 -I -B "$BULK" append "$INTENT" "pending $name $lim" || refuse 3', "true || refuse 3"),
    ("t-log-off", T, 'python3 -I -B "$BULK" log-append "$LOG" "$jid" "$lim" "$name" || refuse 7', "true || refuse 7"),
    ("t-submit-fail-off", T, '|| refuse 6 "submitting $name failed', '|| echo "submitting $name failed'),
    ("t-jid-regex", T, '[[ "$raw" =~ ^[1-9][0-9]*$ ]]', '[[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]]'),
    ("t-poll-count", T, '"$UNSETENV for k in 1 2 3; do o=', '"$UNSETENV for k in 1; do o='),
    ("t-polls-transport", T, '  if [ "$src" = 0 ]; then', "  if true; then"),
    ("t-unseen-proceeds", T, 'if python3 -I -B "$BULK" squeue-check "$OUT/seen-$name.txt"', 'if [ ! -s "$OUT/seen-$name.txt" ] || python3 -I -B "$BULK" squeue-check "$OUT/seen-$name.txt"'),
    ("t-pair-before-verify", T, '    printf \'%s\\t%s\\t%s\\tverified\\n\'', '    echo "$jid $name" >> "$OUT/exempt-pairs.txt"; printf \'%s\\t%s\\t%s\\tverified\\n\''),
    # (t-submit-fail-off, removed in rev 2 as equivalent, was restored in rev 3 with a distinguishing test; see its entry.)
    ("t-pairs-off", T, 'echo "$jid $name" >> "$OUT/exempt-pairs.txt" || refuse 7', "true || refuse 7"),
    ("t-squeue-check-off", T, 'if python3 -I -B "$BULK" squeue-check', 'if true || python3 -I -B "$BULK" squeue-check'),
    ("t-cancel-target", T, '"$HOST" "$UNSETENV scancel $jid"; crc=$?', '"$HOST" "$UNSETENV scancel 1"; crc=$?'),
    ("t-cancel-rc", T, 'if [ "$crc" = 0 ] && [ "$frc" = 0 ] && python3', 'if [ "$frc" = 0 ] && python3'),
    ("t-cancel-confirm", T, 'python3 -I -B "$BULK" cancelled "$OUT/confirm-$name.txt" "$jid" > /dev/null; then', "true; then"),
    ("t-cancel-stop", T, '    refuse 6 "job $jid ($name) did not match the plan or was never seen; it is cancelled',
     '    return 0; refuse 6 "job $jid ($name) did not match the plan or was never seen; it is cancelled'),
    # the sacct rows
    ("t-gpu-qos-any", T, 'and rows[0][5] == sys.argv[5] \\', 'and rows[0][5].endswith(sys.argv[5][-7:]) \\'),
    # REMOVED t-qos-pin-set: every caller passes gpu_regular or gpu_premium (equivalent).
    ("t-gpu-gres-off", T, '\n        and "gres/gpu=4" in rows[0][7].split(",")', ""),
    ("t-gpu-account", T, 'and rows[0][6] == "m3246_g" \\', 'and rows[0][6] in ("m3246_g", "m3246") \\'),
    ("t-row-state-off", T, 'and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0"\nif ok and role', "and True\nif ok and role"),
    ("t-smoke-row-off", T, '|| refuse 5 "job $SJ is not one COMPLETED 0:0 $SMOKE row', '|| echo "job $SJ is not one COMPLETED 0:0 $SMOKE row'),
    ("t-smoke-row-pin", T, '  row_ok "$OUT/sacct-smoke.txt" "$SJ" "$SMOKE" gpu gpu_regular \\\n      || refuse 5 "job $SJ',
     '  row_ok "$OUT/sacct-smoke.txt" "$SJ" "$SMOKE" gpu gpu_premium \\\n      || refuse 5 "job $SJ'),
    ("t-fetch-row-off", T, '|| refuse 5 "job $jid is not one COMPLETED 0:0 $name row for the $ROUTE route', '|| echo "job $jid'),
    ("t-fetch-pin", T, 'then rok=(gpu "$PIN");', "then rok=(gpu gpu_regular);"),
    # the smoke fetch
    ("t-steps-off", T, "|| refuse 7 \"$(grep -h '^STOP' \"$OUT/steps.txt\" || head -2 \"$OUT/steps.txt\")\"", "|| true"),
    ("t-smoke-pass-verdict", T, 'd.get("verdict") != "PASS" or ', ""),
    ("t-smoke-marker-job", T, ' or str(d.get("job")) != jid', ""),
    ("t-smoke-marker-deploy", T, ' or d.get("deploy_head") != deploy:', ":"),
    ("t-smoke-digest-off", T, '    if man.get(u + ".done") != h or node.get(u + ".done") != h:', "    if False:"),
    ("t-smoke-table-dup", T, "if not m or m.group(key) in out:", "if not m:"),
    # REMOVED t-qos-carry-off: fetch-smoke's qos-path.txt is informational; the bulk reads the QOS path from the committed verdict (equivalent).
    # the bulk fetch
    ("t-fetch-done-off", T, '[ "$(tail -n 1 "$OUT/fetch-$jid.err")" = "FETCH-DONE $n files" ] || refuse 7', "true || refuse 7"),
    ("t-extract-off", T, '|| refuse 7 "extract of $name: $(tail -1 "$OUT/extract-$jid.txt")"', "|| true"),
    # (t-merge-off was removed in rev 3 as unreachable; rev 4 restores it: a self-consistent renamed tar reaches merge.)
    ("t-bound-deploy", T, 'json.dump({"jobs": sorted(m.values()), "deploy_head": sys.argv[2]}',
     'json.dump({"jobs": sorted(m.values()), "deploy_head": "0" * 40}'),
    # rev 4.3: the logged-row cap and the append cap
    ("a43-log-cap", B, "LOG_MAX_LIMIT_S = 172800 ", "LOG_MAX_LIMIT_S = 43200 "),
    ("a43-append-cap", B, 'or not 0 < lim <= MAX_LIMIT_S:\n        raise ValueError("log row',
     'or not 0 < lim <= LOG_MAX_LIMIT_S:\n        raise ValueError("log row'),
]


def test_classes(path: Path) -> tuple:
    tree = ast.parse(path.read_text())
    local = {n.name: [getattr(b, "id", getattr(b, "attr", "")) for b in n.bases]
             for n in tree.body if isinstance(n, ast.ClassDef)}

    def is_case(name, seen=()):
        return name not in seen and any(b == "TestCase" or (b in local and is_case(b, seen + (name,)))
                                        for b in local.get(name, []))
    return tuple(n for n in local if is_case(n))


def mirror(td):
    root = Path(td)
    pkg = root / PKG.relative_to(ROOT)
    d = pkg / HERE.name
    d.mkdir(parents=True)
    for f in OWN:
        shutil.copy2(HERE / f, d)
    for f in BOUND:
        shutil.copy2(PKG / f, pkg)
    for f in RECORDED:
        (pkg / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PKG / f, pkg / f)
    shutil.copytree(PKG / STAGE, pkg / STAGE)
    for link in ("nd-unfolding", "2d-unfolding"):
        os.symlink(ROOT / link, root / link)
    return d


def n_tests(path: Path) -> int:
    """The test methods of CLASSES in the test file (what a full run must report)."""
    tree = ast.parse(path.read_text())
    return sum(1 for n in tree.body if isinstance(n, ast.ClassDef) and n.name in CLASSES
               for f in n.body if isinstance(f, ast.FunctionDef) and f.name.startswith("test_"))


def run_suite(d):
    """(rc, ran, skipped, tail): the suite's exit, its "Ran N tests" count and whether anything was skipped."""
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               VECLIB_MAXIMUM_THREADS="1")
    try:
        r = subprocess.run([sys.executable, "-I", "-B", str(d / "test_ibucovf_bulk.py"), *CLASSES], cwd=d, env=env,
                           capture_output=True, timeout=3600)
    except subprocess.TimeoutExpired:
        return 124, -1, False, "the suite timed out (3600 s)"
    err = r.stderr.decode()
    m = re.search(r"^Ran (\d+) tests? in ", err, re.M)
    return r.returncode, int(m.group(1)) if m else -1, "skipped=" in err, r.stdout.decode()[-300:] + err[-600:]


def main(argv):
    got = test_classes(HERE / "test_ibucovf_bulk.py")
    if set(got) != set(CLASSES):
        print("CLASS-LIST: the test file defines %s, the runner runs %s" % (sorted(got), sorted(CLASSES)))
        return 7
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names):
        print("REFUSED: duplicate mutant names")
        return 2
    chosen = [m for m in MUTANTS if not argv or m[0] in argv]
    if argv and len(chosen) != len(set(argv)):
        print("REFUSED: unknown mutant names %s" % sorted(set(argv) - {m[0] for m in chosen}))
        return 2
    want = n_tests(HERE / "test_ibucovf_bulk.py")
    with tempfile.TemporaryDirectory() as td:
        rc, ran, skipped, tail = run_suite(mirror(td))
    if rc != 0 or ran != want or skipped:
        print("REFUSED: the unmutated suite fails, ran %d of %d tests, or skipped some:\n%s" % (ran, want, tail))
        return 7
    print("baseline suite passes (%s, %d tests, none skipped); %d mutants; start %s" % (", ".join(CLASSES), want, len(chosen),
                                                                 time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
          flush=True)
    survivors, broken = [], []
    for name, f, old, new in chosen:
        with tempfile.TemporaryDirectory() as td:
            try:
                d = mirror(td)
            except (OSError, shutil.Error) as e:          # a mirror failure says nothing about the mutant: BROKEN
                print("%-26s BROKEN (mirror: %s)" % (name, e), flush=True)
                broken.append(name)
                continue
            text = (d / f).read_text()
            if text.count(old) != 1:
                print("REFUSED: %s: the target occurs %d times in %s" % (name, text.count(old), f))
                return 2
            (d / f).write_text(text.replace(old, new))
            r = subprocess.run([sys.executable, "-I", "-B", str(d / "make_bulk_driver.py"), str(d)], capture_output=True)
            if r.returncode != 0:
                print("REFUSED: %s: the driver did not re-render" % name)
                return 2
            rc, ran, skipped, tail = run_suite(d)
        # a kill counts only when every test ran (none skipped) and some failed; an import or setup error is BROKEN
        if rc == 0:
            verdict = "SURVIVED"
            survivors.append(name)
        elif ran == want and not skipped:
            verdict = "killed"
        else:
            verdict = "BROKEN (ran %d of %d)" % (ran, want)
            broken.append(name)
        print("%-26s %s" % (name, verdict), flush=True)
    killed = len(chosen) - len(survivors) - len(broken)
    print("end %s: %d/%d killed%s%s" % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), killed, len(chosen),
                                       "" if not survivors else "; survivors: " + ", ".join(survivors),
                                       "" if not broken else "; broken (not counted as killed): " + ", ".join(broken)))
    return 0 if not survivors and not broken else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
