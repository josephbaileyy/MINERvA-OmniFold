#!/usr/bin/env python3
"""Mutants of the §7 (A) array driver (run_arrays_a.py) and its cap gate (cap_arrays_a.py), run on a COPY, never the
live tree. Run: python3 -B tests/mutants_arrays_a.py [--rev REV] [--baseline-only [--plant-uncommitted-mirror] | NAME ...]

The copy is ``git archive REV`` of the package, run_pilot's package, the frozen roster (RELEASE-MANIFEST.tsv), the
pilot-c verdict and the s1 references, into a fresh temporary directory, in the repository's layout (the tests re-read
the real table there). REV defaults to HEAD; the working tree's uncommitted edits are NOT in the copy.

BASELINE: both test files run on the unmutated copy; the FAIL/ERROR lines they print are the baseline (at 66732ff3 the
five subtests of findings F1-F3 fail by design). Each mutant is an exact one-occurrence substitution; it is KILLED only
if a test file prints a FAIL/ERROR line the baseline did not, or does not reach its "Ran N tests" line. A pattern that
does not occur exactly once is INVALID (a mutant that cannot be applied is never scored killed).

SKIP GATE (DIR-RULING-POWER-SKIP-20261214): every test runs with -v, and each baseline selection runs twice, on the
copy and on the live tree (which must be a clean checkout at REV). Skips are counted BY REASON from the -v lines, in
either quoting unittest uses, and cross-checked against the summary's "skipped=N". The gate is BAD, and no mutant
runs (exit 3), if the copy has any skip naming the power predicate, if its skip total differs from the live tree's, or
if a count does not parse. The copy is committed (in the copy only) so fleet_test_support finds fleet-hosts.txt at its
HEAD: without a commit every Launcher test skipped on Linux. --plant-uncommitted-mirror (with --baseline-only) leaves
the copy uncommitted, to show the gate going BAD.
"""
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210"
COPY_PATHS = [
    PKG,
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208",
    # the class verifier the hook's tests parse their TSVs with (test_class_manifest_arrays_a)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/class-verifier-20261209",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207/RELEASE-MANIFEST.tsv",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-run-20261209/"
    "submit-verdict-20261210.txt",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly",
    # cresp135's committed MP-1 S1 reference (read-cresp-1: the CrespTable fixtures name it)
    "docs/orchestration/state/measurement-paper/phase1/mp1/s1-receipts/verify/mp1s1_zero_b-_j-.npz",
    # the real table's fence (Reads.test_the_real_table_names_no_protected_path)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126/production-config.ready.json",
    # universes139's committed input manifest (check_table_139 reads it; tests/test_universes139*.py)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-139-20261211",
    # the login's BOUND files outside the package (the script tests' fake clone copies them)
    "nd-unfolding/ensemble", "nd-unfolding/ess_e/ess_capture.py", "nd-unfolding/evw5d/evw5d.py", "setup_salloc_env.sh",
    # the one non-.sh file Pins.test_the_diff_against_ll5d_is_the_committed_one diffs (ll5d's .sh come with every .sh)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/check_packing.py",
    # #2170 (fleet portability): the scripts tests import fleet_test_support.py, fill_arrays_a_pins imports
    # render_power.py, and the connect's power predicate reads fleet-hosts.txt; the directory goes in WHOLE
    # (DIR-RULING-MIRROR-FLEETPOWER-20261214), proven by --baseline-only on the fleet
    "docs/orchestration/fleet-power", "docs/orchestration/fleet-hosts.txt",
    # cresp139's plan basis (lane 5's steps.json) and pins (the U-B fetch): debug_plan and the generator read them
    "docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-20261213-ub",
    # the rebind classes: test_rebind139_classes imports the manifest builder's tests (their blobs are read from the
    # REAL repository, ARRAYSA_TABLES_REPO, like the generator's)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-139-rebind-20261216",
    # laterals139's committed plan basis: debug_plan reads it and the login's fake clone tars every plan basis; without
    # it the copy's baseline had 9 FAIL/ERROR lines the live tree lacks (fleet run at 2da6ba94, 2026-12-16)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/lateral-redump-20261209/"
    "run3-fetch-20261210T204139Z/s.out",
    # laterals139 stage 1's committed fetch: the landed inputs-139-rebind.json is built from it, and the builder's
    # Landed test (imported by test_rebind139_classes) re-runs --check on it
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/laterals139-rebind-20261215/"
    "fetch-20261217T084658Z/s.out",
    # periods139's validation: P's committed p-only fetch (check_table_139 reads it at its pin; --validation-fetch)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/final-members-20261210/"
    "p-only-run/fetch-20261217T235701Z/s.out",
    # seeds139's validation: the committed read-only re-fetch of the seeds135 production PW (check_seeds139 reads it at
    # its pin through plain_committed; --validation-fetch)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-run-20261211/"
    "fetch-20261219T185937Z/s.out",
    # setA139's validation: the setA fix validation's production fetch, and its .txt name (test_setA139 Landed)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-run-20261211/"
    "fetch-20261222T052153Z",
    # the run periods' rerun: its test driver table names l39rb's committed table and an F0 receipt (test_periods_fix);
    # without them a copy's baseline had 7 FAIL/ERROR lines the live tree lacks, which hid its mutants' kills
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/laterals139-rebind-20261215/"
    "tables/rebind139.json",
    "docs/orchestration/state/v2-20261130/eavail139/binding2/receipts",
    # periods139r's validation: the accepted periodsfix fetch (check_periods139r reads it at its pin; test_periods_fix
    # Landed). Without it the copy's baseline had an ERROR the live tree lacks (review of #2638, D7)
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-run-20261211/"
    "periodsfix-fetch-20261222T135445Z/s.out"]
TESTS = ("tests/test_run_arrays_a.py", "tests/test_cap_arrays_a.py", "tests/test_universes139_refusals.py",
         ["tests/test_universes139.py", "Driver"], "tests/test_setA139.py", "tests/test_rebind139_classes.py",
         "tests/test_seeds139.py", "tests/test_setA139_batches.py", "tests/test_periods_fix.py")          # (a list: a test file and the classes it runs)
D, C = "run_arrays_a.py", "cap_arrays_a.py"
SB, LG, CN, FT = "sbatch_arrays_a.sh", "login_arrays_a.sh", "connect_arrays_a.sh", "fetch_arrays_a.sh"
SCRIPTS = "tests/test_arrays_a_scripts.py"
#: a script mutant runs only the test class that drives that script: every changed pinned script fails Pins (and a changed
#: login/fetch fails the launcher's own pins), which would score it killed for no behavioural reason
SCRIPT_CLASSES = {SB: ("JobScript",), LG: ("Login",), CN: ("Launcher",), FT: ("Fetch",)}
#: the packing check and the class-manifest hook: each runs only its own test file
CK, CM = "check_packing_arrays_a.py", "class_manifest_arrays_a.py"
#: the class-table generator: its tests read the REAL repository's history (git show), named by ARRAYSA_TABLES_REPO
MT = "make_arrays_a_tables.py"
FILL = "fill_arrays_a_pins.py"
#: set A's batches: the roster rule and the batch tables
BR, BT = "make_setA139_rosters.py", "make_setA139_batch_tables.py"
PF = "make_periods_fix_table.py"             # the run periods' fix validation and rerun tables
FILE_TESTS = {CK: [["tests/test_check_packing_arrays_a.py"], ["tests/test_setA139.py", "Builder"],
                   ["tests/test_rebind139_classes.py"], ["tests/test_seeds139.py", "Builder"]],
              CM: [["tests/test_class_manifest_arrays_a.py"]],
              MT: [["tests/test_make_arrays_a_tables.py"], ["tests/test_setA139.py", "Builder"],
                   ["tests/test_rebind139_classes.py"], ["tests/test_seeds139.py", "Builder"],
                   ["tests/test_periods_fix.py"]],
              PF: [["tests/test_periods_fix.py"]],
              FILL: [[SCRIPTS, "Pins"]], BR: [["tests/test_setA139_rosters.py"]],
              BT: [["tests/test_setA139_batches.py", "Tables"]]}

MUTANTS = {
    # --- the cap gate (eav139's file)
    "C-held-no-first": ("held = tl_hours(tl_first) + n_tasks * (tl_hours(tl_main) + tl_hours(tl_repeat))",
                        "held = n_tasks * (tl_hours(tl_main) + tl_hours(tl_repeat))", C),
    "C-held-no-repeat": ("held = tl_hours(tl_first) + n_tasks * (tl_hours(tl_main) + tl_hours(tl_repeat))",
                         "held = tl_hours(tl_first) + n_tasks * tl_hours(tl_main)", C),
    "C-held-one-task": ("held = tl_hours(tl_first) + n_tasks * (tl_hours(tl_main) + tl_hours(tl_repeat))",
                        "held = tl_hours(tl_first) + (tl_hours(tl_main) + tl_hours(tl_repeat))", C),
    "C-reservation-unchecked": ("    if held > res + 1e-9:", "    if False:", C),
    "C-cap-unchecked": ("    if held > cap + 1e-9:", "    if False:", C),
    "C-cap-slack-1e-3": ("held > cap + 1e-9", "held > cap + 1e-3", C),
    "C-iris-unchecked": ("if iris_balance is not None and held >", "if False and held >", C),
    "C-iris-full-balance": ("/ 2 + 1e-9", "+ 1e-9", C),
    "C-tl-any-digits": ('TL = re.compile(r"(\\d{1,2}):([0-5]\\d):([0-5]\\d)")', 'TL = re.compile(r"(\\d+):(\\d+):(\\d+)")', C),
    "C-tl-prefix-match": ("m = TL.fullmatch(str(s))", "m = TL.match(str(s))", C),
    "C-tl-zero-ok": ("    if h <= 0:", "    if h < 0:", C),
    "C-ntasks-bool-ok": ("isinstance(n_tasks, bool) or ", "", C),
    "C-ntasks-zero-ok": ("n_tasks < 1", "n_tasks < 0", C),
    "C-positive-nan-ok": ("not math.isfinite(x) or ", "", C),
    "C-positive-zero-ok": ("or x <= 0:", "or x < 0:", C),
    "C-positive-bool-ok": ("if isinstance(x, bool) or not isinstance(x, (int, float))", "if not isinstance(x, (int, float))", C),
    # --- the committed table and its roster
    "T-sums-unchecked": ('    if table_ref["sha256"] != want:', "    if False:", D),
    # read 2 of #2202 NIT: named for what it now does (it let a missing SHA256SUMS entry through; once "-first-line")
    "T-sums-missing-ok": ('    if want is None:                                    # read 2 of setA139', '    if False:                                    # read 2 of setA139', D),
    "T-load-unhashed": ('    if hashlib.sha256(raw).hexdigest() != digest:\n        raise Refused(f"{path} is not {digest}")',
                        '    if False:\n        raise Refused(f"{path} is not {digest}")', D),
    "T-load-schema-any": ('    if doc.get("schema") != schema:', "    if False:", D),
    "T-class-any": ('if table.get("class") != cls or table.get("writer") != spec["writer"]:', "if False:", D),
    "T-count-any": ('or len(members) != spec["n_members"]:\n        raise Refused(f"the table has {len(members) if isinstance(members, list) else members!r} members, not "\n                      f"{spec[\'n_members\']}")\n    names = [m.get("name") for m in members]\n', ':\n        raise Refused(f"the table has {len(members) if isinstance(members, list) else members!r} members, not "\n                      f"{spec[\'n_members\']}")\n    names = [m.get("name") for m in members]\n', D),
    "T-repeat-ok": ("if len(set(names)) != len(names) or not all(", "if not all(", D),
    "T-unsafe-name-ok": ('re.fullmatch(r"[A-Za-z0-9_.+-]+", n)\n                                                for n in names)', 're.fullmatch(r".+", n)\n                                                for n in names)', D),
    "T-roster-any": ("    if got != roster:", "    if False:", D),
    "T-member-producer-any": ('    for m in members:\n        if m.get("producer_commit") != table["producer_commit"] or m.get("writer") != spec["writer"]:', '    for m in members:\n        if False:', D),
    "T-producer-hex-any": ('{cls} rows")\n    if not rp.HEX40.fullmatch(str(table.get("producer_commit"))):', '{cls} rows")\n    if False:', D),
    "T-cmd-any": ('if not (isinstance(m.get("cmd"), list) and m["cmd"] and all(isinstance(t, str) for t in m["cmd"])):\n            raise Refused(f"{m[\'name\']}: cmd must be a non-empty list of strings")\n        if f"{m[\'name\']}.npz" != Path(m["reference"]).name:', 'if False:\n            raise Refused(f"{m[\'name\']}: cmd must be a non-empty list of strings")\n        if f"{m[\'name\']}.npz" != Path(m["reference"]).name:', D),
    "T-reference-name-any": ("""if f"{m['name']}.npz" != Path(m["reference"]).name:""", "if False:", D),
    "T-table-path-any": ('TABLE_REL = re.compile(r"table/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*")', 'TABLE_REL = re.compile(r"table/.*")', D),
    "T-committed-unhashed": ("""    if hashlib.sha256(raw).hexdigest() != ref["sha256"]:""", "    if False:", D),
    "T-committed-absolute-ok": ('    if p.is_absolute() or ".." in p.parts:', "    if False:", D),
    "T-committed-unbound-ok": ('if not (isinstance(ref, dict) and isinstance(ref.get("path"), str) and HEX64.fullmatch(str(ref.get("sha256")))):',
                               'if not isinstance(ref, dict):', D),
    # --- inputs, producer, reads
    "I-inputs-unchecked": ("""raise Refused(f"{m['name']}: {rel} in the wrapper checkout is not {digest}")""", "pass", D),
    "I-reference-unchecked": (' or rp.sha256_file(wrapper / m["reference"]) != m["reference_sha256"]:', ":", D),
    "I-input-regular-off": ("            if regular(wrapper, rel) is None:            # by path",
                            "            if False:            # by path", D),
    "I-reference-regular-off": ('if regular(wrapper, m["reference"]) is None or ', "if ", D),
    "P-two-digests-ok": ("if seen.setdefault(rel, digest) != digest:", "if seen.setdefault(rel, digest) != digest and False:", D),
    "P-no-pins-ok": ('    if not seen:\n        raise Refused("no member pins', '    if False:\n        raise Refused("no member pins', D),
    "P-clone-unchecked": ("        if rp.sha256_file(producer / rel) != digest:", "        if False:", D),
    "R-fence-off": ('            if fence_hit(p, roots):\n                raise Refused(f"{m[\'name\']}', '            if False:\n                raise Refused(f"{m[\'name\']}', D),
    "FH-value-off": ('{tok, tok.split("=", 1)[-1]}', "{tok}", D),
    "FH-embedded-off": ("if end == len(tok) or tok[end]", "if False and tok[end]", D),
    "FH-no-boundary": ("or tok[end] not in NAME_CHARS:", "or True:", D),
    "FH-slash-only": ("or tok[end] not in NAME_CHARS:", 'or tok[end] == "/":', D),
    "FH-first-only": ("k = tok.find(r, k + 1)", "k = -1", D),
    "FH-end-only": ("if end == len(tok) or tok[end]", "if end == len(tok) or False and tok[end]", D),
    "NC-dot-ends": ('0123456789._+~-")', '0123456789_+~-")', D),
    "NC-dash-ends": ('0123456789._+~-")', '0123456789._+~")', D),
    "JN-reloc-keys": ("out.extend(x for v in doc.values() for x in v.values())",
                      "out.extend(x for v in doc.values() for x in v)", D),
    "JN-reloc-shape-off": ("if not (isinstance(doc, dict) and all(", "if False and (isinstance(doc, dict) and all(", D),
    "JN-reloc-all-strings": ('if p.name == "relocation.json":', 'if False:', D),
    "FH-under-off": ('    if any(v.startswith("/") and rp.fenced(v, roots) for v in {tok, tok.split("=", 1)[-1]}):',
                     "    if False:", D),
    "R-lstat-off": ('            if (st.st_size, st.st_mtime_ns) != (row["size"], row["mtime_ns"]):', "            if False:", D),
    "R-mtime-unchecked": ('(st.st_size, st.st_mtime_ns) != (row["size"], row["mtime_ns"])', 'st.st_size != row["size"]', D),
    "R-blind-member-off": ('        rp.check_blinding(m["name"], cmd, [*reads, *plain], wrapper)', '        pass', D),
    # --- the plan and its gates
    "PL-null-ok": ('    if missing:\n        raise Refused(f"UNBOUND: plan class', '    if False:\n        raise Refused(f"UNBOUND: plan class', D),
    "PC-plan-keys-off": ('    if set(plan) != {"schema", "classes", "gates", "note"}:', "    if False:", D),
    "PC-extra-field-ok": ("    if set(s) != set(SET_FIELDS):", "    if not set(SET_FIELDS) <= set(s):", D),
    "PC-missing-field-ok": ("    if set(s) != set(SET_FIELDS):", "    if not set(s) <= set(SET_FIELDS):", D),
    "DP-schema-off": ('    if plan.get("schema") != PLAN_SCHEMA:\n        raise Refused(f"{path}: schema',
                      '    if False:\n        raise Refused(f"{path}: schema', D),
    "DP-ntasks-floor": ('n_tasks = math.ceil(n_members / s["members_per_task"])', 'n_tasks = n_members // s["members_per_task"]', D),
    "DP-cap-unwired": ('math.ceil(n_members / s["members_per_task"])\n    held = cap.cap_gate(',
                       'math.ceil(n_members / s["members_per_task"])\n    held = 19.5 or cap.cap_gate(', D),
    "DP-sha-other": ('"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "n_tasks": n_tasks',
                     '"sha256": "0" * 64, "n_tasks": n_tasks', D),
    "PL-ints-bool-ok": (" and not isinstance(s[k], bool)", "", D),
    "PL-ints-zero-ok": ("s[k] >= 1 for k in ints", "s[k] >= 0 for k in ints", D),
    "PL-ints-any-type": ("all(isinstance(s[k], int) and", "all(", D),
    "PL-mpt-unchecked": ('ints = ("members_per_task", "array_max_concurrent", "scratch_need_kib")',
                         'ints = ("array_max_concurrent", "scratch_need_kib")', D),
    "PL-amc-unchecked": ('ints = ("members_per_task", "array_max_concurrent", "scratch_need_kib")',
                         'ints = ("members_per_task", "scratch_need_kib")', D),
    "PL-kib-unchecked": ('ints = ("members_per_task", "array_max_concurrent", "scratch_need_kib")',
                         'ints = ("members_per_task", "array_max_concurrent")', D),
    "PL-basis-unchecked": ('    committed(wrapper, s["basis"], f"plan class {cls!r} basis")\n', "", D),
    "PL-debug-unwired": ('"debug_run": debug_gate(debug_receipt, wrapper,', '"debug_run": {"pass": True} or debug_gate(debug_receipt, wrapper,', D),
    "PV-any-line": ('    first = text.splitlines()[0] if text else ""', "    first = text", D),
    "GT-receipt-not-passed": ("check_plan(plan, a.cls, members, table_ref, table, wrapper, a.debug_receipt,",
                              "check_plan(plan, a.cls, members, table_ref, table, wrapper, None,", D),
    "GT-sacct-every-pass": ('slurm=a.which == "preflight", plan_sha256', "slurm=True, plan_sha256", D),
    "GT-sacct-no-pass": ('slurm=a.which == "preflight", plan_sha256', "slurm=False, plan_sha256", D),
    "GT-plan-sha-dropped": ('plan_sha256=plan_ref["sha256"])', "plan_sha256=None)", D),
    "GT-debug-plan-off": ("        dplan = debug_plan(wrapper, a.cls, len(members))", "        dplan = None", D),
    "MN-committed-plan-dropped": ('            record["committed_plan"] = g["debug_plan"]\n', "", D),
    "DG-member-time-off": ('"member_time": bool(rows) and all(', '"member_time": True or all(', D),
    "DG-budget-inclusive": ('0 < r["seconds"] < member_budget_s(cls)', '0 < r["seconds"] <= member_budget_s(cls)', D),
    "DG-zero-ok": ('0 < r["seconds"] < member_budget_s(cls)', '0 <= r["seconds"] < member_budget_s(cls)', D),
    "DG-bool-ok": ('                                                and not isinstance(r.get("seconds"), bool)\n', "", D),
    "DG-budget-other": ("MEMBER_BUDGET_S = 999", "MEMBER_BUDGET_S = 1200", D),
    "DG-plan-off": ('"plan": plan_sha256 is None or', '"plan": True or', D),
    "GT-table-not-committed": ("    committed_table(wrapper, table_ref, a.cls)\n", "", D),
    # --- the debug receipt and its Slurm job
    "G-schema-unchecked": ('"schema": d.get("schema") == DEBUG_RECEIPT,', '"schema": True,', D),
    "G-class-unchecked": ('"class": d.get("class") == cls,', '"class": True,', D),
    "G-pass-all-unchecked": ('"pass_all": d.get("pass_all") is True,', '"pass_all": True,', D),
    "G-producer-unchecked": ('"producer": d.get("producer_commit") == table["producer_commit"],', '"producer": True,', D),
    "G-code-unchecked": ('"code": d.get("code") == code_digests(wrapper),', '"code": True,', D),
    "G-deploy-unchecked": ('"deploy": d.get("deploy_commit") == deploy_head(wrapper),', '"deploy": True,', D),
    "G-members-set-any": ('"members": set(rows) == want and all(', '"members": set(rows) >= want and all(', D),
    "G-members-rc-any": ('r.get("rc") == 0 and r.get("verdict") == "PASS"', 'r.get("verdict") == "PASS"', D),
    "G-members-verdict-any": ('r.get("rc") == 0 and r.get("verdict") == "PASS"', 'r.get("rc") == 0', D),
    "A-receipt-any-dir": ('real.parent.name == "debug"\n            and is_debug_pw(real.parent.parent)', 'real.parent.name == "debug"', D),
    "A-receipt-any-name": ('real.name == "debug-run.json" and ', "", D),
    "A-receipt-symlink-unresolved": ("    real = Path(path).resolve(strict=True)", "    real = Path(path)", D),
    "A-receipt-symlink-ok": ("    if not (real == Path(path) and real.name", "    if not (real.name", D),
    "A-receipt-not-rehashed": ('    if hashlib.sha256(raw).hexdigest() != digest:\n        raise Refused(f"--debug-receipt',
                               '    if False:\n        raise Refused(f"--debug-receipt', D),
    "A-receipt-relative-ok": (" or not Path(path).is_absolute():", ":", D),
    "A-receipt-class-any": ('not (pw.name.startswith(f"ensemble-debug-arraysa-{cls}-")', "not (True", D),
    "A-receipt-scratch-any": ("and scratch is not None and pw.parent == Path(scratch).resolve())", ")", D),
    "B2-no-sacct": ('    if slurm:\n        out["job"] = debug_job_gate(', '    if False:\n        out["job"] = debug_job_gate(', D),
    "B2-rows-any": ("    if len(rows) != 1 or len(rows[0]) != len(SACCT_FIELDS):", "    if not rows:", D),
    "B2-jobid-any": ('"JobID": row["JobID"] == jid,', '"JobID": True,', D),
    "B2-jobname-any": ('"JobName": row["JobName"] == job_names(cls)["debug"],', '"JobName": True,', D),
    "B2-account-any": ('"Account": row["Account"] == "m3246_g",', '"Account": True,', D),
    "B2-qos-any": ('"QOS": row["QOS"] in DEBUG_QOS,', '"QOS": True,', D),
    "B2-tl-any": ('0 < int(row["TimelimitRaw"]) <= 30', '0 < int(row["TimelimitRaw"])', D),
    "B2-state-any": ('"State": row["State"] == "COMPLETED",', '"State": True,', D),
    "B2-exit-any": ('"ExitCode": row["ExitCode"] == "0:0",', '"ExitCode": True,', D),
    "B2-node-any": ('"NodeList": bool(d.get("node")) and row["NodeList"] == d.get("node"),', '"NodeList": True,', D),
    "B2-receipt-job-any": ('str(d.get("slurm_job")) != jid or', "False or", D),
    "B2-array-ok": (' or d.get("array_job") not in (None, ""):', ":", D),
    "B2-jobid-form-any": ('if not re.fullmatch(r"\\d+", jid) or ', "if ", D),
    "B2-job-copy-any": ('if job.is_symlink() or rp.sha256_file(job) != rp.sha256_file(wrapper / PKG / "sbatch_arrays_a.sh"):',
                        "if False:", D),
    "D2-submitline-any": ('"SubmitLine": smoke_submit_line_ok(row["SubmitLine"], pw, d, cls)}', '"SubmitLine": True}', D),
    "D2-submitline-tail-any": (" and toks[-len(tail):] == tail and", " and", D),
    "D2-submitline-qos-any": (' and ("-q", "debug") in pairs\n', "\n", D),
    "D2-submitline-name-any": ('\n            and ("-J", job_names(cls)["debug"]) in pairs)', ")", D),
    "D2-submitline-not-sbatch": ('toks[:1] == ["sbatch"] and ', "", D),
    # --- the PW kinds and the dry-run switch
    "M-env-not-refused": ("    if DRY_ENV in os.environ:\n        raise", "    if False:\n        raise", D),
    "M-debug-pw-not-checked": ("        if not (is_debug_pw(a.pw) and a.pw.name", "        if not (True and a.pw.name", D),
    "M-production-takes-debug-pw": ('    if a.pw.name.startswith("ensemble-debug-") or (a.pw / DEBUG_MARKER).exists():', "    if False:", D),
    "M-production-name-only": (' or (a.pw / DEBUG_MARKER).exists():\n        raise Refused(f"{a.pw} is a debug PW', ':\n        raise Refused(f"{a.pw} is a debug PW', D),
    "M-production-marker-only": ('    if a.pw.name.startswith("ensemble-debug-") or (a.pw / DEBUG_MARKER).exists():',
                                 "    if (a.pw / DEBUG_MARKER).exists():", D),
    "W-name-only": ("    if not (DEBUG_PW.fullmatch(pw.name) and m.is_file() and not m.is_symlink()):\n        return False",
                    "    if not DEBUG_PW.fullmatch(pw.name):\n        return False\n    return True", D),
    "W-marker-symlink-ok": (" and m.is_file() and not m.is_symlink()):", " and m.is_file()):", D),
    "W-marker-schema-any": ('return json.loads(m.read_text()).get("schema") == "ensemble-debug-pw/1"', "return True", D),
    "W-pattern-search": ("if not (DEBUG_PW.fullmatch(pw.name)", "if not (DEBUG_PW.match(pw.name)", D),
    # --- parse
    "A-plan-optional": ('    if (a.plan is None) != (a.which == "debug"):', "    if False:", D),
    "A-receipt-optional": ('    if (a.debug_receipt is None) != (a.which == "debug"):', "    if False:", D),
    "A-task-anywhere": ('    if a.which in ("preflight", "first", "debug") and a.task is not None:', "    if False:", D),
    "A-array-id-signed": ("        if not env.isdigit():", '        if not env.lstrip("-").isdigit():', D),
    "A-abbrev": ("ap = argparse.ArgumentParser(allow_abbrev=False)", "ap = argparse.ArgumentParser()", D),
    # --- tasks, members, the step launcher
    "K-bound-any": ("    if not (isinstance(k, int) and 0 <= k and k * n < len(members)):", "    if False:", D),
    "K-negative-ok": ("isinstance(k, int) and 0 <= k and k * n", "isinstance(k, int) and k * n", D),
    "MC-done-unchecked": ("    done = regular(out, DONE_MARKER)\n", "    done = out / DONE_MARKER\n", D),
    # --- 97cc04d2 (read 2)
    "R-blind-table-off": ('    rp.check_blinding("table", tcmd, [], wrapper)', "    pass", D),
    "JN-not-regular-ok": ('or regular(wrapper, p.relative_to(wrapper).as_posix()) is None:', "or False:", D),
    "PL-pilot-unwired": ('    pilot = pilot_gate(plan["gates"].get("pilot_pass"), wrapper)',
                         '    pilot = {"pass": True, "path": "basis.txt"}', D),
    "PL-pilot-record-other": ('out = {"pilot_pass": pilot,', 'out = {"pilot_pass": {"pass": True},', D),
    "DP-plan-regular-off": ('    if regular(wrapper, f"{PKG}/plan.json") is None:\n        raise Refused(f"{path} is not a plain',
                            '    if False:\n        raise Refused(f"{path} is not a plain', D),
    "GT-table-regular-off": ('regular(a.pw, f"tables/{tn}") is None', "False", D),
    "GT-table-path-off": ('Path(str(a.table).rpartition(":")[0]).resolve() != a.pw / "tables" / tn', "False", D),
    "GT-plan-regular-off": ('a.plan is not None and (regular(wrapper, f"{PKG}/plan.json") is None', "a.plan is not None and (False", D),
    "GT-plan-path-off": ('Path(str(a.plan).rpartition(":")[0]).resolve() != wrapper / PKG / "plan.json"', "False", D),
    "GT-plan-skip": ('    if a.plan is not None and (', "    if False and (", D),
    "MC-exact-any": ('res["exact_product"] = f"product/{ref}" in prods', 'res["exact_product"] = True', D),
    "MC-column-many": ("len(cols) == 1, len(unions) == 1", "len(cols) >= 1, len(unions) == 1", D),
    "MC-union-many": ("len(cols) == 1, len(unions) == 1", "len(cols) == 1, len(unions) >= 1", D),
    "MC-listing-off": ('res["listing"] = set(prods) == listed and', 'res["listing"] = True or set(prods) == listed and', D),
    "MC-tree-unchecked": (' and tree == listed - {"run.json"}', "", D),
    "MC-listing-subset": ('res["listing"] = set(prods) == listed and', 'res["listing"] = set(prods) >= listed and', D),
    "MC-done-schema-off": ('marker.get("schema") == DONE_SCHEMA and ', "", D),
    "MC-done-verdict-off": ('and marker.get("verdict") == "PASS"\n', "and True\n", D),
    "MC-done-hex-off": ("\n                   and all(isinstance(v, str) and HEX64.fullmatch(v) for v in prods.values()))",
                        ")", D),
    # --- check_packing_arrays_a (its own tests only)
    "CK-gpu-off": ('            if "gres/gpu" in r["AllocTRES"]:', "            if False:", CK),
    "CK-step-any-suffix": (r'rf"{re.escape(job)}\.\d+"', r'rf"{re.escape(job)}\..+"', CK),
    "CK-table-among-ok": ("        if any(r[\"JobName\"] == TABLE_STEP for r in steps):", "        if False:", CK),
    "CK-table-first-not-required": ('        elif kind in ("debug", "first") and state not in LIVE:', '        elif False:', CK),
    "CK-spread-off": ("            good = spread <= TOL_S", "            good = True", CK),
    "CK-spread-strict": ("            good = spread <= TOL_S", "            good = spread < TOL_S", CK),
    "CK-tol-wider": ("TOL_S = 5", "TOL_S = 6", CK),
    "CK-lanes": ("LANES = 4 ", "LANES = 5 ", CK),
    "CK-overlap-off": ("            if early is not None and prev_end is not None and early < prev_end:", "            if False:", CK),
    "CK-prev-unknown-off": ('            if early is not None and prev_end == "unknown":', "            if False:", CK),
    "CK-young-any": ('        return 0 <= int(row.get("ElapsedRaw", "")) <= TOL_S', "        return True", CK),
    "CK-young-strict": ('int(row.get("ElapsedRaw", "")) <= TOL_S', 'int(row.get("ElapsedRaw", "")) < TOL_S', CK),
    "CK-bracket-any-state": ('        if any(r["State"] != "PENDING" for r in brackets) or', "        if False or", CK),
    "CK-bracket-outside-plan": (" or not pending <= set(range(n_tasks)):", ":", CK),
    "CK-pending-first-only": ("out |= set(range(int(a), int(b or a) + 1))", "out |= {int(a)}", CK),
    "CK-missing-task-ok": ("                    ok = False\n                    lines.append(f\"FAIL {kind} {a_id}_{k}: the plan's task",
                           "                    lines.append(f\"FAIL {kind} {a_id}_{k}: the plan's task", CK),
    "CK-missing-array-ok": ("            if isinstance(n_tasks, int):\n                ok = False",
                            "            if False:\n                ok = False", CK),
    "CK-record-not-required": ("        if not live and rec is None:", "        if False:", CK),
    "CK-extra-steps-ok": ("        if count is not None and len(steps) > count:", "        if False:", CK),
    "CK-wave-names-off": ("                if not set(got) <= want or len(set(got)) != len(got):", "                if False:", CK),
    "CK-record-waves-off": ("        if waves != want:", "        if False:", CK),
    "CK-slice-off": ("        elif names != roster_slice(job_id, kind, files):", "        elif False:", CK),
    "CK-slice-range-off": ("    if not 0 <= k < tasks:                                 # never an empty slice",
                           "    if False:                                 # never an empty slice", CK),
    "CK-unknown-drops-start": ("                except ValueError:\n                    pass\n            early = min(parsed) if parsed else None",
                               "                except ValueError:\n                    parsed = []\n                    break\n            early = min(parsed) if parsed else None", CK),
    "CK-past-rows-off": ("        if past:                                            # whatever its state",
                         "        if False:                                            # whatever its state", CK),
    "CK-repeat-whole-slice": ('    return names[:1] if kind == "repeat" else names', "    return names", CK),
    "CK-debug-names-off": ("            if set(names) != DEBUG_NAMES.get(tag, set()) or len(names) != len(set(names)):",
                           "            if False:", CK),
    "CK-debug-dup-ok": (" or len(names) != len(set(names)):\n                raise Unreadable(f\"{path}: the smoke ran",
                        ":\n                raise Unreadable(f\"{path}: the smoke ran", CK),
    "CK-preflight-summary-off": ("    if pre is not None and (", "    if False and (", CK),
    "CK-not-checked-off": ("    if ok and not checked:", "    if False:", CK),
    "CK-rc-fail-0": ("    return 0 if ok else 1", "    return 0", CK),
    # --- class_manifest_arrays_a (its own tests only; lines ibu-chi's F5 fix does not touch: re-checked at each merge)
    "CM-debug-pw-ok": ('        if name.startswith("ensemble-debug-") or (pw / "ENS-DEBUG-PW.json").exists():', "        if False:", CM),
    "CM-debug-marker-ok": (' or (pw / "ENS-DEBUG-PW.json").exists():', ":", CM),
    "CM-load-symlink-ok": ('def load(path: Path) -> dict:\n    if path.is_symlink() or not path.is_file():', 'def load(path: Path) -> dict:\n    if not path.is_file():', CM),
    "CM-one-many-ok": ("    if len(hits) != 1:", "    if not hits:", CM),
    "CM-identity-off": ("    if got != want:", "    if False:", CM),
    "CM-slice-off": ("        if rec.get(\"members\") != roster[k * per:(k + 1) * per]:", "        if False:", CM),
    "CM-kin-hash-off": (' or sha256(kpath) != ts["sha256"]:', ":", CM),
    "CM-kin-symlink-ok": ("    if kpath.is_symlink() or not kpath.is_file()", "    if not kpath.is_file()", CM),
    "CM-first-pass-off": ('    if not (first.get("pass_all") is True and first.get("table") == pre["table"] and first.get("plan") == pre["plan"]\n            and first.get("preflight") == pf and HEX.fullmatch', '    if not (first.get("table") == pre["table"] and first.get("plan") == pre["plan"]\n            and first.get("preflight") == pf and HEX.fullmatch', CM),
    "CM-bound-hash-off": ('\n                and sha256(Path(ref["path"])) == ref["sha256"]):', "):", CM),
    "CM-preflight-class-any": (' or pre.get("class") != cls:', ":", CM),
    "CM-repeat-missing-ok": ("        if not rep_path.exists():\n            raise Refused(",
                             "        if not rep_path.exists():\n            continue\n            raise Refused(", CM),
    "CM-witness-any": (" and wit == [first]", "", CM),
    "CM-repeat-pass-all-off": (' and rep.get("pass_all") is True', "", CM),
    "CM-missing-task-refused": ("            continue                                   # a missing task",
                                "            raise Refused('x')                         # a missing task", CM),
    "CM-tab-ok": ('        if any("\\t" in str(r[c]) or "\\n" in str(r[c]) for c in columns):', "        if False:", CM),
    "CM-out-overwrite": ('fh = path.open("x", encoding="ascii")', 'fh = path.open("w", encoding="ascii")', CM),
    # KI 159 / D01 (2026-12-18): no partial file, no half pair
    "CM-partial-kept": ("    except BaseException:\n        path.unlink(missing_ok=True)\n        raise",
                        "    except BaseException:\n        raise", CM),
    "CM-half-pair-kept": ("        for path in done:\n            path.unlink(missing_ok=True)\n", "        pass\n", CM),
    # read r139-1 (the roster-139 verify rev): the hook's roster pins, before any write, and its stricter checks
    "CM-pins-after-write": ("pins = roster_pins(pw, a.cls) if a.cls in ROSTER_CLASSES else None", "pins = None", CM),
    "CM-roster-parts-dropped": ('\n            and all(p not in ("", ".", "..") for p in rel.split("/"))):', "):", CM),
    "CM-roster-sha-type": ("isinstance(rsha, str) and HEX.fullmatch(rsha) and isinstance(isha, str) and HEX.fullmatch(isha)",
                           "HEX.fullmatch(str(rsha)) and HEX.fullmatch(str(isha))", CM),
    "CM-close-outside": ("        try:\n            fh.write(text)\n        finally:\n            fh.close()\n",
                         "        fh.write(text)\n    finally:\n        pass\n    fh.close()\n    try:\n        pass\n", CM),
    # --- a799b536 (read 3)
    "R-pins-unchecked": ('for p in [*reads, *plain, *pins, *ref, *cmd, *mjson]:', 'for p in [*reads, *plain, *ref, *cmd, *mjson]:', D),
    "R-cmd-unchecked": ('for p in [*reads, *plain, *pins, *ref, *cmd, *mjson]:', 'for p in [*reads, *plain, *pins, *ref, *mjson]:', D),
    "R-json-unchecked": ('for p in [*reads, *plain, *pins, *ref, *cmd, *mjson]:', 'for p in [*reads, *plain, *pins, *ref, *cmd]:', D),
    "R-reads-unchecked": ('for p in [*reads, *plain, *pins, *ref, *cmd, *mjson]:', 'for p in [*plain, *pins, *ref, *cmd, *mjson]:', D),
    "R-pins-type-ok": ("        if not isinstance(pins, dict):", "        if False:", D),
    "R-table-fence-off": ("    for p in [*tcmd, *tjson]:", "    for p in []:", D),
    "R-table-json-off": ("    for p in [*tcmd, *tjson]:", "    for p in [*tcmd]:", D),
    "JN-no-opt-value": ('named.append(tok.split("=", 1)[-1])', "named.append(tok)", D),
    "JN-opt-space-dropped": ("named.append(val if eq else cmd[i + 1])", "named.append(val)", D),
    "JN-outside-ok": ("if not (p.is_absolute() and p.is_relative_to(wrapper)) or regular(", "if not p.is_absolute() or regular(", D),
    "JN-eq-takes-next": ("            if not eq:\n                taken.add(i + 1)", "            if True:\n                taken.add(i + 1)", D),
    "R-tape-member-off": ("            if rp.names_tape(p):\n                raise Refused(f\"{m['name']}", "            if False:\n                raise Refused(f\"{m['name']}", D),
    "JN-unique-keys-off": ("json.loads(p.read_bytes(), object_pairs_hook=unique_keys)", "json.loads(p.read_bytes())", D),
    "OBJ-any": ("    return x if isinstance(x, dict) else {}", "    return x if x else {}", D),
    "PL-gates-any": ('    if set(obj(plan.get("gates"))) != PLAN_GATES:', "    if False:", D),
    "PL-tag-any": ('re.fullmatch(r"[a-z0-9]{1,16}", s["run_tag"])', "True", D),
    "PL-schema-any": (' and plan.get("schema") == PLAN_SCHEMA', "", D),
    "PL-note-any": ('isinstance(plan.get("note"), str) and ', "", D),
    "PL-exact-off": ("    if Fraction(secs, 3600) != Fraction(str(held)):", "    if False:", D),
    "PV-words-any": ("    if not PILOT_PASS_LINE.fullmatch(first):", "    if False:", D),
    "PV-search": ("PILOT_PASS_LINE.fullmatch(first)", "PILOT_PASS_LINE.search(first)", D),
    "G-table-unchecked": ('"table": obj(d.get("table")).get("sha256") == table_ref["sha256"],', '"table": True,', D),
    "G-table-step-unchecked": ('if CLASSES[cls].get("per_member_tables") else obj(d.get("table_step")).get("rc") == 0,', 'if CLASSES[cls].get("per_member_tables") else True,', D),
    "MC-sums-off": ('res["sums"] = (sums is not None and', 'res["sums"] = (True or sums is not None and', D),
    "MC-sums-content-off": ("sums is not None and sums.read_bytes() == want", "sums is not None", D),
    "MC-sums-sha-off": ('\n                       and hashlib.sha256(want).hexdigest() == marker.get("sha256sums_sha256"))', ")", D),
    "MC-sums-not-regular": ('sums = regular(out, "SHA256SUMS")', 'sums = out / "SHA256SUMS"', D),
    "MC-run-json-off": ('res["run_json"] = rec.get("verdict") == "PASS"', 'res["run_json"] = True', D),
    "MC-run-not-regular": ('run = files.get("run.json")', 'run = out / "run.json"', D),
    "MC-files-not-regular": ("files = {k: regular(out, k) for k in prods}", "files = {k: out / k for k in prods}", D),
    "MC-digests-off": ("res[\"digests\"] = all(f is not None and", "res[\"digests\"] = True or all(f is not None and", D),
    "MC-digest-value-off": ("rp.sha256_file(f) == prods[k]", "True", D),
    "RG-symlink-ok": ("        if stat.S_ISLNK(st.st_mode):\n            return None", "        if False:\n            return None", D),
    "RG-nlink-ok": ("stat.S_ISREG(st.st_mode) and st.st_nlink == 1 else None", "stat.S_ISREG(st.st_mode) else None", D),
    "RG-dots-ok": ('any(c in ("", ".", "..") for c in rel.split("/"))', "False", D),
    "RM-checks-ignored": ('            if row.get("verdict") == "PASS" and not row["checks"]["pass"]:', "            if False:", D),
    "RM-rc-ignored": ('ok &= code == 0 and row.get("verdict") == "PASS"', 'ok &= row.get("verdict") == "PASS"', D),
    "RM-waves-skip": ("    for w0 in range(0, len(members), rp.LANES):", "    for w0 in range(0, len(members), 2 * rp.LANES):", D),
    "GN1-default-lacks-gres-none": ("SRUN = [*rp.SRUN, GRES_NONE]", "SRUN = [*rp.SRUN]", D),
    "GN2-launch-no-refusal": ('    if GRES_NONE not in srun:\n        raise Refused(f"{name}', '    if False:\n        raise Refused(f"{name}', D),
    "GN3-parse-no-refusal": ("    if GRES_NONE not in a.srun:\n        ap.error", "    if False:\n        ap.error", D),
    "GN4-members-bypass-launch": ('            proc, argv, files = launch(cmd, logs / m["name"], a.srun, a.python, m["name"])',
                                  '            proc, argv, files = rp.launch(cmd, logs / m["name"], a.srun, a.python, m["name"])', D),
    # --- the chain and the witness
    "CH-preflight-pass-any": ('    if not (pre.get("pass") == "preflight" and pre.get("pass_all") is True', '    if not (pre.get("pass_all") is True', D),
    "CH-preflight-table-any": ('and pre.get("pass_all") is True and pre.get("table") == g["table_ref"]', 'and pre.get("pass_all") is True', D),
    "CH-preflight-receipt-any": ('and (theirs.get("path"), theirs.get("sha256")) == (mine.get("path"), mine.get("sha256"))', "and True", D),
    "CH-preflight-job-any": ('and isinstance(theirs.get("job"), dict) and theirs["job"].get("pass") is True):', "):", D),
    "CH-first-preflight-any": ('\n            and first.get("preflight") == record["preflight"]):', '):', D),
    "CH-first-plan-any": ('and first.get("plan") == g["plan_ref"]\n', "\n", D),
    "CH-table-not-rehashed": ('    if rp.sha256_file(path) != ts["sha256"]:', "    if False:", D),
    "WT-none-node": (' or not record.get("node") or main_rec', " or main_rec", D),
    "WT-same-node": ('main_rec["node"] == record["node"]', "False", D),
    # --- the seeds delta (976e58e0/e5b00ae7): the driver
    "SD-table-name-fixed": ('return f"arrays-a-{cls}.json"', 'return "arrays-a-universes.json"', D),
    "SD-seeds-n": ('"seeds": {"n_members": 80,', '"seeds": {"n_members": 81,', D),
    "SD-seeds-writer": ('"n_members": 80, "writer": "s5p_numerics"', '"n_members": 80, "writer": "s5p_universe"', D),
    "SD-seeds-ensemble": ('"manifest_ensemble": "C_seed", "fixval": True}', '"manifest_ensemble": "universes", "fixval": True}', D),
    "SD-debug-seeds-member": ('"S1seed54_b20_j120"),', '"S1seed54_b21_j121"),', D),
    "SD-sums-class-fixed": ("committed_sums(wrapper).get(table_name(cls))", 'committed_sums(wrapper).get(table_name("universes"))', D),
    "SD-gates-tn-fixed": ("    tn = table_name(a.cls)\n", '    tn = table_name("universes")\n', D),
    "SD-gates-committed-fixed": ("committed_table(wrapper, table_ref, a.cls)", 'committed_table(wrapper, table_ref, "universes")', D),
    "SD-smoke-line-fixed": ('f"{pw}/tables/{table_name(cls)}:', """f"{pw}/tables/{table_name('universes')}:""", D),
    # --- the packing check
    "CK-see-debug-dropped": ('\n               "see": {"S1seed45_b1_j101", "S1seed48_b11_j111", "S1seed51_b10_j110", "S1seed54_b20_j120"},', '', CK),
    "CK-fetched-class-unchecked": ('    if not (isinstance(cls, str) and cls in json.loads((here / "plan.json").read_bytes())["classes"]):',
                                   "    if False:", CK),
    "CK-fetched-class-fixed": ("    return cls\n\n\ndef bound_names", '    return "universes"\n\n\ndef bound_names', CK),
    "CK-plan-class-fixed": ('["classes"][cls]', '["classes"]["universes"]', CK),
    "CK-table-class-fixed": ('names = [m["name"] for m in json.loads((here / "tables" / f"arrays-a-{cls}.json")', 'names = [m["name"] for m in json.loads((here / "tables" / "arrays-a-universes.json")', CK),
    "CK-plan-names-fixed": ("n, names = bound_names(fetched_class(files))", 'n, names = bound_names("universes")', CK),
    "CK-slice-names-fixed": ("names = bound_names(fetched_class(files))[1]", 'names = bound_names("universes")[1]', CK),
    # --- the class-manifest hook
    "CM-seeds-choice-dropped": ('choices=("universes", "seeds", "universes139", "cresp135", "setA", "cresp139", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139")', 'choices=("universes", "universes139", "cresp135", "setA", "cresp139", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139")', CM),
    # --- the table generator (seeds)
    "MT-one-pair-multi-ok": ('if len(hits) != 1 or "--pairs" in argv:', 'if not hits or "--pairs" in argv:', MT),
    "MT-one-pair-bare-ok": ('if len(hits) != 1 or "--pairs" in argv:', "if len(hits) != 1:", MT),
    "MT-one-pair-keeps-all": ('return [*argv[:hits[0]], f"--pairs={pair}", *argv[hits[0] + 1:]]', "return list(argv)", MT),
    "MT-seed-tag-any": ('re.fullmatch(r"S1seed[0-9]+", tag)', 're.fullmatch(r"S1seed.*", tag)', MT),
    "MT-seed-construction-any": (' or mpt.option(argv, "--construction") != "data":', ":", MT),
    "MT-seed-pairs-count": ('        if len(pairs) != 1:\n            raise Refused(f"{SEED_TASKS}:{line}: --pairs=',
                            '        if not pairs:\n            raise Refused(f"{SEED_TASKS}:{line}: --pairs=', MT),
    "MT-seed-repeat-ok": ("if name is None or name in seen:", "if name is None:", MT),
    "MT-seed-pair-prefix": ('m = re.fullmatch(r"([0-9]+):([0-9]+)", pair)', 'm = re.match(r"([0-9]+):([0-9]+)", pair)', MT),
    "MT-seed-roster-unchecked": ("""        if roster.get(f"{name}.npz") != ref_sha:\n            raise Refused(f"{name}: not a {SEEDS['ensemble']}""",
                                 """        if False:\n            raise Refused(f"{name}: not a {SEEDS['ensemble']}""", MT),
    "MT-seed-pins-unchecked": ('argv = mpt.restage(one_pair(line_argv, pair))\n'
                               '        npz_pin, bkg_pin = mpt.option(argv, "--expect-npz-sha256"), mpt.option(argv, "--expect-bkg-sha256")\n'
                               '        if (npz_pin, bkg_pin) != (meta["input_npz_sha256"], meta["bkg_dump_sha256"]):',
                               'argv = mpt.restage(one_pair(line_argv, pair))\n'
                               '        npz_pin, bkg_pin = mpt.option(argv, "--expect-npz-sha256"), mpt.option(argv, "--expect-bkg-sha256")\n'
                               '        if False:', MT),
    "MT-seed-fence-off": ('mpt.option(argv, "--bkg"): bkg_pin}\n        for p in [*reads, *(t for t in argv if t.startswith("/"))]:\n            if mpt.fenced(p, roots):', 'mpt.option(argv, "--bkg"): bkg_pin}\n        for p in [*reads, *(t for t in argv if t.startswith("/"))]:\n            if False:', MT),
    "MT-seed-receipt-off": ('raise Refused(f"{name}: {p} is not a staging RECEIPT row with sha256 {digest}")\n'
                            '        code = mprime_code(repo, commit, producer, meta, fix)\n        base = f"{HERE}/tables/attempts/{name}"\n'
                            '        inputs = {f"{base}/argv.json": argv}',
                            'pass\n        code = mprime_code(repo, commit, producer, meta, fix)\n        base = f"{HERE}/tables/attempts/{name}"\n'
                            '        inputs = {f"{base}/argv.json": argv}', MT),
    "MT-seed-roster-set-off": ("""    if sorted(f"{m['name']}.npz" for m in members) != sorted(roster):\n        raise Refused("the task lines' members""",
                               """    if False:\n        raise Refused("the task lines' members""", MT),
    "MT-seed-lines": ("SEED_LINES = range(2, 10)", "SEED_LINES = range(2, 9)", MT),
    "MT-seed-ensemble": ('"ensemble": "C_seed"}', '"ensemble": "universes"}', MT),
    "MT-builders-seeds": ('BUILDERS = {"universes": build, "seeds": build_seeds, U139:',
        'BUILDERS = {"universes": build, "seeds": build, U139:', MT),
    # --- read 1 of the seeds widening (98b6082f/ae67c15c)
    "SD-sums-shape-ok": ("if not lines or not all(sums) or len(", "if not lines or len(", D),
    "SD-sums-dup-ok": (" or len({m[2] for m in sums}) != len(sums):", ":", D),
    "SD-sums-empty-ok": ("if not lines or not all(sums)", "if not all(sums)", D),
    "SD-sums-loose-line": ('SUMS_LINE = re.compile(r"([0-9a-f]{64})  ([A-Za-z0-9_.+-]+)")',
                           'SUMS_LINE = re.compile(r"([0-9a-fA-F]{64})\\s+(\\S+)")', D),
    "CK-one-class-uncalled": ("    one_class(rows, files)\n", "", CK),
    "CK-class-type-off": ("    if not all(isinstance(c, str) for c in named):", "    if False:", CK),
    "CK-classes-many-ok": ("if len(classes) > 1 or not classes <= set(CLASS_TAGS):", "if not classes <= set(CLASS_TAGS):", CK),
    "CK-class-unknown-ok": ("if len(classes) > 1 or not classes <= set(CLASS_TAGS):", "if len(classes) > 1:", CK),
    "CK-tags-many-ok": ("if len(tags) > 1 or (want and tags - want):", "if want and tags - want:", CK),
    "CK-tags-want-off": ("if len(tags) > 1 or (want and tags - want):", "if len(tags) > 1:", CK),
    "CK-class-tag-wrong": ('CLASS_TAGS = {"universes": "uni", "seeds": "see", "universes139": "u39", "cresp135": "cre", "setA": "set", "cresp139": "c39", "setA139": "a39", "setA139b2": "a39b2", "setA139b3": "a39b3", "setA139b4": "a39b4", "laterals139": "l39", "periods139": "p39", "periods139r": "p39r", "periodsfix": "pfx", "seeds139": "s39"}', 'CLASS_TAGS = {"universes": "uni", "seeds": "sed", "universes139": "u39", "cresp135": "cre", "setA": "set", "cresp139": "c39", "setA139": "a39", "setA139b2": "a39b2", "setA139b3": "a39b3", "setA139b4": "a39b4", "laterals139": "l39", "periods139": "p39", "periods139r": "p39r", "periodsfix": "pfx", "seeds139": "s39"}', CK),
    "CK-anyjob-no-dbg": ('ANY_JOB = re.compile(r"ensarra(?:dbg_|_(?:first|main|rep)_)', 'ANY_JOB = re.compile(r"ensarra(?:_(?:first|main|rep)_)', CK),
    "MT-seed-opts-repeat-ok": ('        if "--" in opts or len(opts) != len(set(opts)):\n            raise Refused(f"{SEED_TASKS}', '        if "--" in opts:\n            raise Refused(f"{SEED_TASKS}', MT),
    "MT-seed-dashdash-ok": ('        if "--" in opts or len(opts) != len(set(opts)):\n            raise Refused(f"{SEED_TASKS}', '        if len(opts) != len(set(opts)):\n            raise Refused(f"{SEED_TASKS}', MT),
    "MT-seed-opt-eq-kept": ('opts = [t.partition("=")[0] for t in argv if t.startswith("--")]', 'opts = [t for t in argv if t.startswith("--")]', MT),
    "MT-seed-tag-seed-off": ("""        if tag != f"S1seed{mpt.option(argv, '--estimator-seed')}":""", "        if False:", MT),
    "MT-seed-input-roots": ('SEED_INPUT_ROOTS = (f"{mpt.S}/inputs",)', "SEED_INPUT_ROOTS = INPUT_ROOTS", MT),
}


#: a temporary path in a FAIL line (a subtest's parameters) differs run to run; it is masked so the baseline's red lines
#: match the same lines under a mutant (unmasked, every mutant would score killed by the baseline's own reds)
TMP_RE = re.compile("(?:/private)?(?:" + "|".join(re.escape(p) for p in sorted({tempfile.gettempdir().removeprefix("/private"),
                                                                                  "/tmp"})) + r")/[^/\s'\"]+")
#: controls: no-op substitutions that MUST survive (a scorer that kills them is broken)
CONTROLS = {
    "Z-control-noop-driver": ("Refused = rp.Refused\n", "Refused = rp.Refused  # control\n", "run_arrays_a.py"),
    "Z-control-noop-cap": ("from run_pilot import Refused  # noqa: E402", "from run_pilot import Refused  # noqa: E402 control",
                           "cap_arrays_a.py"),
    "Z-control-noop-login": ("# --- end BOUND\n", "# --- end BOUND\n# control\n", "login_arrays_a.sh"),
}


SCRIPT_MUTANTS = {
    # --- the job script
    "SB-dry-off": ('[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set in the job', '[ -z "${ENS_DRY_RUN:-}" ] || stop "ENS_DRY_RUN is set in the job', SB),
    "SB-dry-after-off": ('[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set after', 'true || stop "ENS_DRY_RUN is set after', SB),
    "SB-argc-debug": ('debug) [ "$#" -eq 5 ]', 'debug) [ "$#" -ge 5 ]', SB),
    "SB-argc-prod": ('first|main|repeat) [ "$#" -eq 7 ]', 'first|main|repeat) [ "$#" -ge 6 ]', SB),
    "SB-debug-pw-name-only": ('{ [[ $name == ensemble-debug-* ]] || [ -e "$PW/ENS-DEBUG-PW.json" ]; } && stop',
                              '{ [[ $name == ensemble-debug-* ]]; } && stop', SB),
    "SB-bound-off": ('(cd "$W" && sha256sum -c --quiet "$PW/bound.sha256") || stop', 'true || stop', SB),
    "SB-one-producer-off": ('[ "${#PRODS[@]}" -eq 1 ] && [ -d "${PRODS[0]}" ] || stop', '[ -d "${PRODS[0]}" ] || stop', SB),
    "SB-repeat-id-off": ('[[ $REPEAT =~ ^[0-9]+$ ]] || stop', 'true || stop', SB),
    "SB-array-off": ('[[ $SLURM_ARRAY_TASK_ID =~ ^[0-9]+$ ]] || stop', 'true || stop', SB),
    "SB-python-path-off": ('[ -n "$p3" ] && [ "$p3" = "$want" ] || stop', 'true || stop', SB),
    "SB-python-version-off": ('[ "$pv" = 3.11 ] || stop', 'true || stop', SB),
    "SB-root-off": ("python3 -c 'import ROOT' > /dev/null 2>&1 || stop", "true || stop", SB),
    # --- the login
    "LG-dry-empty-ok": ('[ -z "${ENS_DRY_RUN+x}" ] || { echo "STOP ENS_DRY_RUN is set in the login',
                        '[ -z "${ENS_DRY_RUN:-}" ] || { echo "STOP ENS_DRY_RUN is set in the login', LG),
    "LG-debug-tl-off": ("exit !(a[1]*3600 + a[2]*60 + a[3] <= 1800)", "exit 0", LG),
    # the live-job rule (DIR-RULING ENSARRA-OVERLAP-1222): one per stop, the prefix case, and the reading of squeue
    "LG-overlap-same-class-off": ('[ "$t" != "$TAG" ] || stop', 'true || stop', LG),
    "LG-overlap-name-off": ('[[ $n =~ $NAME_RE ]] || stop "a live', '[[ $n =~ $NAME_RE ]] || true "a live', LG),
    "LG-overlap-live-list-off": ('for x in "$t" "$TAG"; do', 'for x in "$TAG"; do', LG),
    "LG-overlap-own-list-off": ('for x in "$t" "$TAG"; do', 'for x in "$t"; do', LG),
    "LG-overlap-tag-prefix": ('[ "$t" != "$TAG" ] || stop', '[[ $t != "$TAG"* ]] || stop', LG),
    "LG-overlap-unreadable-off": ('(NF == 5 ? $2 : "(unreadable)")', '$2', LG),
    "LG-overlap-second-word": ('index(" " $0, j) {', 'index(" " $2, j) == 1 {', LG),
    "LG-overlap-list-wider": ("OVERLAP='c39 p39 a39 a39b2 a39b3 a39b4 pfx p39r'", "OVERLAP='c39 p39 a39 a39b2 a39b3 a39b4 pfx p39r set'", LG),
    "LG-ahead-list-no-pfx": ("a39b4 pfx p39r'", "a39b4 p39r'", LG),
    "LG-ahead-list-no-p39r": ("a39b4 pfx p39r'", "a39b4 pfx'", LG),
    "LG-ahead-name-no-pfx": ("|p39|pfx|p39r|s39)$'", "|p39|p39r|s39)$'", LG),
    "LG-ahead-name-no-p39r": ("|p39|pfx|p39r|s39)$'", "|p39|pfx|s39)$'", LG),
    "LG-ahead-tag-prefix": ('[ "$t" != "$TAG" ] || stop', '[[ $TAG != "$t"* && $t != "$TAG"* ]] || stop', LG),
    "LG-overlap-first-only": ('done <<< "$live"', 'done <<< "${live%%$\'\\n\'*}"', LG),
    # the review of #2560: the second read, what it compares, the balance, the filters, the anchored name
    "LG-overlap-recheck-off": ('overlap_gate\nfor t in $LIVE_TAGS', 'for t in $LIVE_TAGS', LG),
    "LG-overlap-new-live-off": ('*) stop "class tag $t went live', '*) true "class tag $t went live', LG),
    "LG-overlap-recheck-after-names": ('overlap_gate\nfor t in $LIVE_TAGS', 'NAMES=("${J}_main_$TAG"); overlap_gate\nfor t in $LIVE_TAGS', LG),
    "LG-overlap-others-uncounted": ('Fraction(sys.argv[1]) + Fraction(sys.argv[2]) <= b / 2', 'Fraction(sys.argv[1]) <= b / 2', LG),
    "LG-overlap-tag-counted-twice": ('case " $LIVE_TAGS " in *" $t "*) ;; *) LIVE', 'case "" in *" $t "*) ;; *) LIVE', LG),
    "LG-overlap-filters-kept": ('(unset here)"; unset "$v" ;;', '(unset here)" ;;', LG),
    "LG-overlap-squeue-kept": ('  SQUEUE_*|SACCT_*', '  SACCT_*', LG),
    "LG-overlap-sacct-kept": ('|SACCT_*|SCANCEL_*', '|SCANCEL_*', LG),
    "LG-overlap-scancel-kept": ('|SCANCEL_*|SCONTROL_*', '|SCONTROL_*', LG),
    "LG-overlap-scontrol-kept": ('|SCONTROL_*|SLURM_CLUSTERS', '|SLURM_CLUSTERS', LG),
    "LG-overlap-clusters-kept": ('|SLURM_CLUSTERS|SLURM_BITSTR_LEN', '|SLURM_BITSTR_LEN', LG),
    "LG-overlap-bitstr-kept": ('|SLURM_BITSTR_LEN|SLURM_TIME_FORMAT)', '|SLURM_TIME_FORMAT)', LG),
    "LG-overlap-timefmt-kept": ('|SLURM_TIME_FORMAT) echo', ') echo', LG),
    "LG-overlap-name-unanchored": ("NAME_RE='^ensarra", "NAME_RE='ensarra", LG),
    "LG-overlap-cancel-by-prefix": ('timeout 20 scancel -u josephrb -n "$n" || rc=1', 'timeout 20 scancel -u josephrb || rc=1', LG),
    "LG-cov2d-off": ('[ -z "$cv" ] || stop', 'true || stop', LG),
    "LG-bound-off": ('(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"', 'true || stop "bound blobs differ"', LG),
    "LG-table-sums-off": ("""(cd "$PW/tables" && printf '%s  %s\\n' "$tsha" "$TN" | sha256sum -c -) || stop""", 'true || stop', LG),
    "LG-producer-off": ('[ "$tp" = "$PRODUCER" ] || stop', 'true || stop', LG),
    "LG-headroom-off": ('[ "$head" -ge "$NEED_KIB" ] || stop', 'true || stop', LG),
    "LG-jobcopy-off": ('[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$JOB" | cut -d\' \' -f1)" = "$want" ] || stop', 'true || stop', LG),
    "LG-records-off": ('[ "$#" -eq 6 ] || [ "${#RECS[@]}" = 1 ] || stop', 'true || stop', LG),
    # --- Slurm's split of a waiting aftercorr array (2026-12-22)
    "LG-split-refused": ('[ "$#" -eq 6 ] || [ "${#RECS[@]}" = 1 ] || stop', '[ "${#RECS[@]}" = 1 ] || stop', LG),
    "LG-split-none-ok": ('[ "${#RECS[@]}" -gt 0 ] || stop', 'true || stop', LG),
    "LG-split-first-record-only": ('for kv in "${RECS[@]}"; do\n    [[ $kv == *" TimeLimit', 'for kv in "${RECS[0]}"; do\n    [[ $kv == *" TimeLimit', LG),
    "LG-split-state-off": ('[[ $kv == *" JobState=PENDING "* ]] || stop "array', 'true || stop "array', LG),
    "LG-split-array-id-off": ('[[ $kv == *" ArrayJobId=$1 "* ]] || stop', 'true || stop', LG),
    "LG-split-form-off": ('|| stop "array $1\'s ArrayTaskId [$t] is not', '|| true "array $1\'s ArrayTaskId [$t] is not', LG),
    "LG-split-twice-ok": ('"${ids[@]}" | sort -n |', '"${ids[@]}" | sort -nu |', LG),
    "LG-split-throttles-kept": ('t=${BASH_REMATCH[1]}; th=()', 't=${BASH_REMATCH[1]}', LG),
    "LG-split-dep-first-only": ('for kv in "${RECS[@]}"; do\n    [ "$(grep', 'for kv in "${RECS[0]}"; do\n    [ "$(grep', LG),
    "LG-split-dep-differs-ok": ('[ -z "$one" ] || [ "$dep" = "$one" ] || stop', 'true || stop', LG),
    "LG-tl-off": ('[[ $kv == *" TimeLimit=$3 "* ]] || stop', 'true || stop', LG),
    "LG-qos-off": ('[[ $kv == *" QOS=$2 "* || $kv == *" QOS=gpu_$2 "* ]] || stop', 'true || stop', LG),
    "LG-name-off": ('[[ $kv == *" JobName=$4 "* && $kv == *" Account=m3246_g "* ]] || stop', 'true || stop', LG),
    "LG-nodes-off": ("[[ $kv =~ \\ NumNodes=1(-1)?\\  ]] || stop", "true || stop", LG),
    "LG-nodes-any-range": ("NumNodes=1(-1)?\\ ", "NumNodes=1(-[0-9]+)?\\ ", LG),
    "LG-tasks-off": ('[ "$got" = "$want" ] || stop', 'true || stop', LG),
    "LG-throttle-off": ('for x in "${th[@]}"; do [ "$x" = "$6" ] || stop', 'for x in "${th[@]}"; do true || stop', LG),
    "LG-depcheck-main-off": ('depcheck "$main" afterok "$first"\n', "", LG),
    "LG-depcheck-rep-off": ('depcheck "$rep" aftercorr "$main"\n', "", LG),
    "LG-held-off": ('[[ $fk == *" JobState=PENDING "* && $fk =~ \\ Reason=Job(Held|HeldUser)\\  ]] || stop', "true || stop", LG),
    "LG-held-state-only": ('[[ $fk == *" JobState=PENDING "* && $fk =~ \\ Reason=Job(Held|HeldUser)\\  ]]', '[[ $fk == *" JobState=PENDING "* ]]', LG),
    "LG-no-hold": ("first=$(sbatch --parsable --hold ", "first=$(sbatch --parsable ", LG),
    "LG-main-afterany": ('--dependency="afterok:$first"', '--dependency="afterany:$first"', LG),
    "LG-name-re-wide": ("NAME_RE='^ensarra(dbg|_(first|main|rep))_(uni|see|u39|cre|set|c39|a39|a39b2|a39b3|a39b4|l39|p39|pfx|p39r|s39)$'", "NAME_RE='^ensarra'", LG),
    "LG-cancel-by-name-off": ('    timeout 20 scancel -u josephrb -n "$n" || rc=1\n', "", LG),
    # --- 97cc04d2 (read 2)
    "SB-pyvars-kept": ('  unset "$v"\n', "", SB),
    "LG-debug-plan-off": ('"$W/$HERE" "$W" "$CLS") || { echo "$dp"; stop "the plan committed',
                          '"$W/$HERE" "$W" "$CLS") || { echo "$dp"; true "the plan committed', LG),
    "LG-iris-first-row": ("assert len(rows) == 1 and", "assert len(rows) >= 1 and", LG),
    "LG-iris-any-number": ('dec = re.compile(r"\\d+(\\.\\d+)?")', 'dec = re.compile(r"[-+0-9.eEaNn]+")', LG),
    "LG-iris-rc-ignored": ('[ "$brc" = 0 ] || stop "iris:', 'true || stop "iris:', LG),
    "LG-dep-unanchored": ("(\\((unfulfilled|fulfilled)\\))?$ ]]", "(\\((unfulfilled|fulfilled)\\))? ]]", LG),
    "LG-dep-failed-ok": ("(unfulfilled|fulfilled)", "(unfulfilled|fulfilled|failed)", LG),
    "LG-dep-element-ok": ("^$2:$3(_\\*)?", "^$2:$3(_[0-9*]+)?", LG),
    "LG-tee-rc-unwritten": ('; echo "$?" > "$PW/logs/tee.rc") 2>&1', ") 2>&1", LG),
    # --- a799b536 (read 3)
    "SB-hooks-off": ('[ -z "$hooks" ] || stop', 'true || stop', SB),
    "SB-hooks-rc-ignored": ('''print(f"user-site {f}")') || stop "the startup-hook check did not run"''',
                            '''print(f"user-site {f}")') || true''', SB),
    "SB-hooks-pythonpath-off": ('''path = [p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p] + [us] + sys.path''',
                                "path = [us] + sys.path", SB),
    "SB-hooks-usersite-off": ("path = [p for p in os.environ.get(\"PYTHONPATH\", \"\").split(os.pathsep) if p] + [us] + sys.path",
                              "path = [p for p in os.environ.get(\"PYTHONPATH\", \"\").split(os.pathsep) if p] + sys.path", SB),
    "SB-hooks-pth-off": ('''            print(f"user-site {f}")')''', '''            pass')''', SB),
    "SB-pypath-empty-kept": ('  for e in "${pp[@]}"; do [ -n "$e" ] && cl=${cl:+$cl:}$e; done',
                             '  for e in "${pp[@]}"; do cl=${cl:+$cl:}$e; done', SB),
    "SB-pypath-clean-dropped": ('  if [ -n "$cl" ]; then PYTHONPATH=$cl; else unset PYTHONPATH; fi', "  :", SB),
    "SB-pypath-exported": ('  if [ -n "$cl" ]; then PYTHONPATH=$cl; else unset PYTHONPATH; fi',
                           '  if [ -n "$cl" ]; then export PYTHONPATH=$cl; else unset PYTHONPATH; fi', SB),
    "LG-half-off": ("sys.exit(0 if Fraction(sys.argv[1]) + Fraction(sys.argv[2]) <= b / 2 else 3)", "sys.exit(0)", LG),
    "LG-half-rounded": ("b = Fraction(rows[0][4]) - Fraction(rows[0][3])",
                        "b = Fraction(str(round(float(rows[0][4]) - float(rows[0][3]), 1)))", LG),
    "LG-half-strict": ("Fraction(sys.argv[1]) + Fraction(sys.argv[2]) <= b / 2", "Fraction(sys.argv[1]) + Fraction(sys.argv[2]) < b / 2", LG),
    "LG-publish-debug-off": ('  publish "SUBMITTED debug=$dbg', '  echo "SUBMITTED debug=$dbg', LG),
    "LG-publish-submit-off": ('publish "SUBMITTED first=', 'echo "SUBMITTED first=', LG),
    "LG-finish-tee-ignored": ('  [ "$TRC" = 0 ] && exit 0', "  exit 0", LG),
    "LG-dep-count-off": ('''[ "$(grep -o ' Dependency=' <<< "$kv" | wc -l)" -eq 1 ] || stop''', "true || stop", LG),
    # --- the launcher
    "CN-dry-off": ('[ -z "${ENS_DRY_RUN+x}" ] || { echo "REFUSED: ENS_DRY_RUN', 'true || { echo "REFUSED: ENS_DRY_RUN', CN),
    "CN-dry-empty-ok": ('[ -z "${ENS_DRY_RUN+x}" ] || { echo "REFUSED: ENS_DRY_RUN', '[ -z "${ENS_DRY_RUN:-}" ] || { echo "REFUSED: ENS_DRY_RUN', CN),
    "CN-self-sha-off": ('[ "${l%% *}" = "$GOSHA" ] || {', 'true || {', CN),
    "CN-snapcheck-off": ('snapcheck "$SCRIPT" "$SNAP" "$PIN" || exit 3', 'snapcheck "$SCRIPT" "$SNAP" "$PIN" || true', CN),
    "CN-lock-off": ('[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || {', 'true || {', CN),
    "CN-blind-sha-off": ('[ "${s%% *}" = "$want" ] || { echo "REFUSED: blinding:', 'true || { echo "REFUSED: blinding:', CN),
    "CN-tape-off": ('[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: $rel names', 'true || { echo "REFUSED: blinding: $rel names', CN),
    # --- the fetch
    "FT-jobid-plain-off": ('plain "$PW/$k.jobid" || {', 'true || {', FT),
    "FT-plain-link-ok": ('for part in "${parts[@]}"; do cur=$cur/$part; [ ! -L "$cur" ] || return 1; done',
                         'for part in "${parts[@]}"; do cur=$cur/$part; done', FT),
    "FT-plain-hardlink-ok": ('[ -f "$cur" ] && [ "$(stat -c %h "$cur")" = 1 ]', '[ -f "$cur" ]', FT),
    "FT-hardlink-read": ('if [ "$links" != 1 ]; then', 'if false; then', FT),
    "FT-hash-fail-ok": ('echo "FETCH-ERROR sha256sum $rel"; d=error; lrc=3', 'echo "FETCH-ERROR sha256sum $rel"; d=error', FT),
    "FT-hash-form-ok": ('[[ $d =~ ^[0-9a-f]{64}$ ]] || {', 'true || {', FT),
    "FT-loop-rc-ignored": ('[ "${ps[2]}" = 0 ] || fail', 'true || fail', FT),
    # --- the seeds delta (976e58e0/e5b00ae7): the scripts
    "SB-seeds-class-dropped": ('case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) stop', 'case "$CLS" in universes|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) stop', SB),
    "LG-seeds-class-dropped": ('case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) echo "STOP class', 'case "$CLS" in universes|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) echo "STOP class', LG),
    "LG-name-re-uni-only": ("_(uni|see|u39|cre|set|c39|a39|a39b2|a39b3|a39b4|l39|p39|pfx|p39r|s39)$'", "_(uni|u39|cre|set|c39|a39|a39b2|a39b3|a39b4|l39|p39|pfx|p39r|s39)$'", LG),
    "LG-sums-count-off": ("""[ "$(awk -v t="$TN" '$2 == t' "$SUMS" | wc -l)" -eq 1 ] || stop""", "true || stop", LG),
    "LG-sums-whole-file": ("""printf '%s  %s\\n' "$tsha" "$TN" | sha256sum -c -""", 'sha256sum -c "$W/$HERE/tables/SHA256SUMS"', LG),
    "LG-receipt-any-class": ("^$P/ensemble-debug-arraysa-$DCLS-", "^$P/ensemble-debug-arraysa-[a-z]+-", LG),
    "CN-debug-seeds-dropped": ('^(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)$ ]] || { echo "REFUSED: class must be universes, seeds, universes139, cresp135, setA, cresp139, setA139, setA139b2, setA139b3, setA139b4, laterals139, periods139, periods139r, periodsfix or seeds139"; exit 2; }\n          RCMD="exec timeout -k 150 3000 nice -n 19 bash -s $M debug', '^(universes|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)$ ]] || { echo "REFUSED: class must be universes, seeds, universes139, cresp135, setA, cresp139, setA139, setA139b2, setA139b3, setA139b4, laterals139, periods139, periods139r, periodsfix or seeds139"; exit 2; }\n          RCMD="exec timeout -k 150 3000 nice -n 19 bash -s $M debug', CN),
    "CN-submit-seeds-dropped": ('^(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)$ ]] || { echo "REFUSED: class must be universes, seeds, universes139, cresp135, setA, cresp139, setA139, setA139b2, setA139b3, setA139b4, laterals139, periods139, periods139r, periodsfix or seeds139"; exit 2; }\n          [[ "$REC"', '^(universes|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)$ ]] || { echo "REFUSED: class must be universes, seeds, universes139, cresp135, setA, cresp139, setA139, setA139b2, setA139b3, setA139b4, laterals139, periods139, periods139r, periodsfix or seeds139"; exit 2; }\n          [[ "$REC"', CN),
    "CN-fetch-seeds-dropped": ('arraysa-(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not an arrays-a PW name"', 'arraysa-(universes|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not an arrays-a PW name"', CN),
    "CN-receipt-any-class": ("ensemble-debug-arraysa-$DCLS-[0-9]{8}", "ensemble-debug-arraysa-[a-z]+-[0-9]{8}", CN),
    "LG-sums-shape-off": ("""[ -s "$SUMS" ] && ! grep -q -v -E -x '[0-9a-f]{64}  [A-Za-z0-9_.+-]+' "$SUMS" \\""", '[ -s "$SUMS" ] && true \\', LG),
    "LG-sums-dup-off": ("""&& [ -z "$(cut -c67- "$SUMS" | sort | uniq -d)" ] ||""", "&& true ||", LG),
    "LG-sums-unanchored": ("grep -q -v -E -x '[0-9a-f]{64}", "grep -q -v -E '[0-9a-f]{64}", LG),
    "FT-seeds-dropped": ('arraysa-(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an arrays-a PW name', 'arraysa-(universes|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an arrays-a PW name', FT),
}

# equivalent mutants (VM run seeds-mut at fda47cdb, 2026-12-11): each survives because another check refuses the
# same input; counted as expected, not killed
EXPECTED_SURVIVORS = {
    "XR2521-D1-hex-any": "equivalent: listed.get(r) == v[0] already needs 64 hex, since member_chain's SHA256SUMS lists "
                         "both compared files (exactly the four a PASS writes) and parse_sums takes 64-hex digests only",
    "MT-seed-pairs-count": "equivalent: two --pairs= tokens are a repeated option, which roster_seeds refuses first",
    "SD-sums-empty-ok": "equivalent: an empty SHA256SUMS has no line for the class, so the one-line want check refuses it",
    "CK-plan-class-fixed": "equivalent at the committed plan: universes and seeds both pack 16 members per task, the "
                           "one plan field bound_names reads",
    "FV-route-refree-ok": "equivalent since LANE 2 read 3 (VM arraysa-l2-b067343a): check_table's cmd binding refuses "
                          "--reference-free in every referenced member before fixval_route runs",
    "CR-hook-coverage-unchecked": "equivalent (VM cresp135-mut-8c78c9e2): a validation class refuses a missing main "
                                  "record and a record that is not its exact roster slice, so every table member is "
                                  "seen before the coverage check; it is a second guard, never the first refusal",
    "CR-census-argv-outside-w-ok": "equivalent since the #2154 union (VM arraysa-l2-888a2c7c): check_table's LANE 2 "
                                   "binding refuses every referenced member (cresp135 included) whose --argv-json, in "
                                   "either spelling, is not exactly {W}/<its attempt argv>, before the census runs",
    "CR139-roster-ref-unchecked": "equivalent since the merge with #2153 (fleet cresp139 at 6908a5c9; KILLED at 4415dc04): "
                                  "check_table's cmd binding wants --reference == m['reference'] for a roster139 class "
                                  "(producer_option: once, either spelling, else None or Refused), and cbind_roster_139 "
                                  "has already bound m['reference'] to its row's location, so every member is refused "
                                  "for the same cmds; it is a second guard, never the first refusal",
}


# universes139, the DEF 139 production mode (ibu-chi 9af47d80; tier3 tests, 2026-12-12)
U139_MUTANTS = {
    "U-roster-unchecked": ('    if {m["name"]: m.get("task_argv_sha256") for m in members} != rows:', "    if False:", D),
    "U-validation-unchecked": ('"--validation": v.get("done"), "--expect-validation-sha256": v.get("sha256")}', "}", D),
    "U-reference-allowed": ('for k in ("--reference", "--relocation", "--read-pins"))', 'for k in ("--relocation", "--read-pins"))', D),
    "U-reference-free-count-loose": ('cmd.count("--reference-free") != 1', 'cmd.count("--reference-free") < 1', D),
    "U-code-unchecked": ('        if m.get("code_sha256") != v.get("executed") or not v:', "        if False:", D),
    "U-argv-unchecked": ('obj(m.get("inputs_sha256")).get(argv_rel[4:]) != m["task_argv_sha256"]', "False", D),
    "U-reads-relative-ok": ('reads and all(isinstance(p, str) and p.startswith("/")', "reads and all(isinstance(p, str)", D),
    "U-definition-unchecked": ('        if option_once(m["cmd"], "--definition") != "139":', "        if False:", D),
    "U-anchor-count-loose": ('not isinstance(anchors, list) or len(anchors) != n_anchors:', 'not isinstance(anchors, list) or (n_anchors and len(anchors) < 1):', D),
    "U-anchor-roster-unchecked": ("""{f"{a['name']}.npz": a.get("reference_sha256") for a in anchors} != arows""", "False", D),
    "U-anchor-pscratch-unchecked": ('a["reference"].startswith("/pscratch/")', "True", D),
    "U-anchor-reffree-ok": (' or "--reference-free" in a["cmd"] or', " or", D),
    "U-census-pin-unchecked": ('            if sha != d:\n                raise Refused(f"{p} re-hashes to',
                               '            if False:\n                raise Refused(f"{p} re-hashes to', D),
    "U-hash-regular-unchecked": ('        if not stat.S_ISREG(st.st_mode):\n            raise Refused(f"{path} is not a regular file")\n        h = hashlib.sha256()',
                                 '        if False:\n            raise Refused(f"{path} is not a regular file")\n        h = hashlib.sha256()', D),
    "U-census-set-unchecked": ("    if set(cen) != set(want):", "    if False:", D),
    "U-census-size-mtime-unchecked": ('(st.st_size, st.st_mtime_ns) != (row.get("size"), row.get("mtime_ns"))', "False", D),
    "U-census-later-regular-unchecked": ('        if not stat.S_ISREG(st.st_mode) or row.get("sha256") != d or \\',
                                         '        if row.get("sha256") != d or \\', D),
    "U-census-later-pin-unchecked": ('or row.get("sha256") != d or \\', 'or False or \\', D),
    "U-debug-hashes-all": ('        want = {p: want[p] for m in members if m["name"] in names for p in m["reads"]}', "        want = want", D),
    "U-member-reads-unchecked": ('res["reads"] = isinstance(rec, dict) and rec.get("reads") == member["reads"]', 'res["reads"] = True', D),
    "U-anchor-verdict-ignored": ('                ok = run_members(g, a, root, g["anchors"], made, record)',
                                 '                run_members(g, a, root, g["anchors"], made, record)', D),
    "U-anchors-skipped": ('            if ok and g.get("anchors"):', "            if False:", D),
    # --- read 1 of universes139's refusals (ibu-chi 8ec41bf1), tier3's Read1Refusals and U139Anchors tests
    "U-validations-set-unchecked": ('    if set(vals) != set(want_vals) or not all(', '    if (set(vals) != set(want_vals) and "validations" in spec) or not all(', D),
    "U-validation-done-pscratch-ok": ('and obj(v)["done"].startswith("/pscratch/")', "", D),
    "U-validation-done-marker-ok": ('and obj(v)["done"].endswith("/ensemble_data.done")', "", D),
    "U-validation-sha-unchecked": ('and HEX64.fullmatch(str(obj(v).get("sha256")))', "", D),
    "U-validation-executed-empty-ok": ('and isinstance(obj(v).get("executed"), dict) and obj(v)["executed"]',
                                       'and isinstance(obj(v).get("executed"), dict)', D),
    "U-validation-executed-hex-unchecked": ('and all(HEX64.fullmatch(str(d)) for d in obj(v)["executed"].values()) for v',
                                            "for v", D),
    "U-roots-empty-ok": ("    if not (isinstance(roots, list) and roots and all(", "    if not (isinstance(roots, list) and all(", D),
    "U-roots-pscratch-ok": ('r.startswith("/pscratch/")\n', "True\n", D),
    "U-roots-slash-ok": ('                                                       and not r.endswith("/") for r in roots)):',
                         "                                                       for r in roots)):", D),
    "U-shape-unchecked": ('        shape = shape_139(argv) if "validations" not in spec else spec["validations"][0]', '        shape = m.get("validation") if "validations" not in spec else spec["validations"][0]', D),
    "U-shape-flux-prefix": ('"flux" if u.startswith("Flux:")', '"flux" if "Flux:" in u', D),
    "U-shape-detector-dropped": ('else "detector" if producer_option(argv, "--weights-dir") else "plain"', 'else "plain"', D),
    "U-shape-order-swapped": ('return "flux" if u.startswith("Flux:") else "detector" if producer_option(argv, "--weights-dir") else "plain"',
                              'return "detector" if producer_option(argv, "--weights-dir") else "flux" if u.startswith("Flux:") else "plain"', D),
    "U-reads-argv-pins-unchecked": ('            if not producer_option(argv, path) or not HEX64.fullmatch(str(want)) or \\\n                    reads.get(producer_option(argv, path)) != want:', '            if False:', D),
    "U-reads-bkg-pin-unchecked": ('(("--npz", "--expect-npz-sha256"), ("--bkg", "--expect-bkg-sha256")):\n            want = producer_option(argv, pin)', '(("--npz", "--expect-npz-sha256"),):\n            want = producer_option(argv, pin)', D),
    "U-reads-under-roots-unchecked": ('if any(not any(p.startswith(r + "/") for r in roots) or p in roots for p in reads):',
                                      "if any(p in roots for p in reads):", D),
    "U-reads-root-itself-ok": ('if any(not any(p.startswith(r + "/") for r in roots) or p in roots for p in reads):',
                               'if any(not any(p.startswith(r + "/") for r in roots) for p in reads):', D),
    "U-reads-prefix-no-slash": ('p.startswith(r + "/") for r in roots', "p.startswith(r) for r in roots", D),
    "U-input-root-unchecked": ('        if cmd_roots(cmd) != roots:', '        if False:', D),
    "U-input-root-set-compare": ('        if cmd_roots(cmd) != roots:', '        if not set(cmd_roots(cmd)) <= set(roots):', D),
    "U-reference-sha-field-ok": ('        if "reference" in m or "reference_sha256" in m:', '        if "reference" in m:', D),
    "U-anchor-inputs-named-unchecked": (' and set(a["inputs_sha256"]) == named\n                and len(named) == 2 + (given[1] is not None)', '\n                and len(named) == 2 + (given[1] is not None)', D),
    "U-anchor-three-named-unchecked": ('\n                and len(named) == 2 + (given[1] is not None)', '', D),
    "U-anchor-roster-digest-unchecked": ('                and a["inputs_sha256"].get(aroster.get("path")) == aroster.get("sha256")):',
                                         "                ):", D),
    "U-anchor-inputs-unchecked": ('        if not (isinstance(a.get("inputs_sha256"), dict) and set(a["inputs_sha256"]) == named',
                                  "        if False and (isinstance(a.get(\"inputs_sha256\"), dict) and set(a[\"inputs_sha256\"]) == named", D),
    "U-census-roots-skipped": ("    else:\n        census_roots(members, anchors)\n", "", D),
    "U-census-roots-debug-all": ('        census_roots([m for m in members if m["name"] in names], [])', "        census_roots(members, anchors)", D),
    "U-census-roots-debug-none": ('        census_roots([m for m in members if m["name"] in names], [])', "        pass", D),
    "U-census-roots-oserror-escapes": ('        except OSError as e:\n            raise Refused(f"the input root {r} is not there: {e}") from None',
                                       "        except FileNotFoundError as e:\n            raise Refused(f\"the input root {r} is not there: {e}\") from None", D),
    "U-census-roots-realpath-ok": ("        if os.path.realpath(r) != r or not is_dir:", "        if not is_dir:", D),
    "U-census-roots-dir-ok": ("        if os.path.realpath(r) != r or not is_dir:", "        if os.path.realpath(r) != r:", D),
    "U-census-roots-anchors-skipped": ('roots = sorted({r for m in [*members, *anchors] for r in cmd_roots(m["cmd"])})', 'roots = sorted({r for m in members for r in cmd_roots(m["cmd"])})', D),
    "U-census-realpath-unchecked": ("        if os.path.realpath(p) != p:\n            raise Refused(f\"{p} has a symlink on its path\")",
                                    "        if False:\n            raise Refused(f\"{p} has a symlink on its path\")", D),
    "U-first-preflight-sha-dropped": ('record["preflight"] = {"pass": True, "job": theirs["job"]["job"], "sha256": hashlib.sha256(raw).hexdigest()}',
                                      'record["preflight"] = {"pass": True, "job": theirs["job"]["job"]}', D),
    "U-first-preflight-unbound": ('\n            and first.get("preflight") == record["preflight"]):', '):', D),
    "CK-first-job-required-dropped": ("        if len(firsts) != 1:", "        if len(firsts) > 1:", CK),
    "CK-first-job-count-unchecked": ("        if len(firsts) != 1:", "        if False:", CK),
    "CK-table-end-ignored": ("        prev_end = table_end ", "        prev_end = None ", CK),
    "CK-table-end-unknown-ok": ('                table_end = "unknown"', "                table_end = None", CK),
    # --- read 2 of universes139 (ibu-chi eb0b9dd4): tier3's Read2Refusals, the Fetch first/ tail, ibu-chi's tests
    "U-popt-eq-form-dropped": ('t == name or (isinstance(t, str) and t.startswith(name + "="))', "t == name", D),
    "U-popt-repeat-ok": ("    if len(hits) > 1:\n        raise Refused(f\"the producer argv gives", "    if False:\n        raise Refused(f\"the producer argv gives", D),
    "U-popt-no-value-escapes": ('(argv[i + 1] if i + 1 < len(argv) else "")', "argv[i + 1]", D),
    "U-popt-eq-value-whole": ("    value = t[len(name) + 1:] if t != name", "    value = t if t != name", D),
    "U-popt-empty-ok": ("if not isinstance(value, str) or not value or (t == name", "if not isinstance(value, str) or (t == name", D),
    "U-popt-flag-value-ok": (' or (t == name and value.startswith("--")):', ":", D),
    "U-popt-eq-flag-refused": ('(t == name and value.startswith("--"))', 'value.startswith("--")', D),
    "U-plain-path-shape-unchecked": ('    if p.is_absolute() or ".." in p.parts or not p.parts:', "    if not p.parts:", D),
    "U-plain-dir-nofollow-dropped": ('    dflags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW\n    fds = [', '    dflags = os.O_RDONLY | os.O_DIRECTORY\n    fds = [', D),
    "U-plain-walk-not-relative": ("            fds.append(os.open(part, dflags, dir_fd=fds[-1]))", "            pass", D),
    "U-plain-nofollow-dropped": ("        fd = os.open(p.parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fds[-1])",
                                 "        fd = os.open(p.parts[-1], os.O_RDONLY | os.O_NONBLOCK, dir_fd=fds[-1])", D),
    "U-plain-regular-unchecked": ("        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:", "        if st.st_nlink != 1:", D),
    "U-plain-nlink-unchecked": ("        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:", "        if not stat.S_ISREG(st.st_mode):", D),
    "U-plain-sha-unchecked": ("    if hashlib.sha256(raw).hexdigest() != digest:\n        raise Refused(f\"{what}: {rel} is not {digest}\")",
                              "    if False:\n        raise Refused(f\"{what}: {rel} is not {digest}\")", D),
    "U-argv-oserror-escapes": ("        except OSError as e:\n            raise Refused(f\"{m['name']}: its argv.json is unreadable",
                               "        except ValueError as e:\n            raise Refused(f\"{m['name']}: its argv.json is unreadable", D),
    "U-chain-sums-unchecked": ('and marker.get("sha256sums_sha256") == sums_sha', "", D),
    "U-chain-run-json-unchecked": ('                and obj(marker.get("products")).get("run.json") == run_sha):', "                ):", D),
    "U-chain-object-unchecked": ('        if not (isinstance(marker, dict) and marker.get(', '        if not (marker.get(', D),
    "U-chain-oserror-escapes": ("        except (OSError, ValueError) as e:\n            raise Refused(f\"validation {shape}",
                                "        except ValueError as e:\n            raise Refused(f\"validation {shape}", D),
    "U-chain-valueerror-escapes": ("        except (OSError, ValueError) as e:\n            raise Refused(f\"validation {shape}",
                                   "        except OSError as e:\n            raise Refused(f\"validation {shape}", D),
    "U-chain-not-called": ('        if a.which == "preflight":                          # after every path, the markers included, is checked\n            validation_chains(validations)\n', "", D),
    "U-chain-called-always": ('        if a.which == "preflight":                          # after every path, the markers included, is checked\n            validation_chains(validations)\n',
                              "        validation_chains(validations)\n", D),
    "U-chain-before-census": ("            sha, size, mtime = hash_plain(p)\n", "            validation_chains(validations) if a.which == 'preflight' else None\n            sha, size, mtime = hash_plain(p)\n", D),
    "U-chain-canonical-unchecked": ("            if not done.is_absolute() or os.path.realpath(done) != str(done):", "            if False:", D),
    "U-chain-realpath-unchecked": ("            if not done.is_absolute() or os.path.realpath(done) != str(done):", "            if not done.is_absolute():", D),
    "U-chain-marker-pin-unchecked": ('            if hashlib.sha256(raw).hexdigest() != obj(v).get("sha256"):', "            if False:", D),
    "U-rpb-changed-unchecked": ('    if (st2.st_size, st2.st_mtime_ns) != (st.st_size, st.st_mtime_ns):\n        raise Refused(f"{name} changed while it was read")', '    if False:\n        raise Refused(f"{name} changed while it was read")', D),
    "U-rpb-nofollow-dropped": ("fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd)",
                               "fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK, dir_fd=dfd)", D),
    "U-table-step-roots-unchecked": ('    if not isinstance(tcmd, list) or cmd_roots(tcmd) != roots:', '    if not isinstance(tcmd, list):', D),
    "U-census-anchor-popt": ("            add(producer_option(argv, path), producer_option(argv, pin), an[\"name\"])",
                             "            add(option_once(argv, path), option_once(argv, pin), an[\"name\"])", D),
    "U-census-hash-oserror-escapes": ("            except OSError as e:\n                raise Refused(f\"{p} is unreadable",
                                      "            except ValueError as e:\n                raise Refused(f\"{p} is unreadable", D),
    "U-census-lstat-oserror-escapes": ("        except OSError as e:\n            raise Refused(f\"{p} is unreadable: {e}\") from None\n        if not stat.S_ISREG",
                                       "        except ValueError as e:\n            raise Refused(f\"{p} is unreadable: {e}\") from None\n        if not stat.S_ISREG", D),
    "CM-139-preflight-sha-dropped": ('pf = {"pass": True, "job": job["job"], "sha256": pre_sha}', 'pf = {"pass": True, "job": job["job"]}', CM),
    "CM-load-hashed-symlink-ok": ('    if path.is_symlink() or not path.is_file():\n        raise Refused(f"{path} is not a regular file")\n    raw = path.read_bytes()',
                                  '    if not path.is_file():\n        raise Refused(f"{path} is not a regular file")\n    raw = path.read_bytes()', CM),
    "CM-load-hashed-object-ok": ('    if not isinstance(d, dict):\n        raise Refused(f"{path} is not a JSON object")\n    return d, hashlib',
                                 '    if False:\n        raise Refused(f"{path} is not a JSON object")\n    return d, hashlib', CM),
    "CM-load-hashed-other-digest": ("    return d, hashlib.sha256(raw).hexdigest()", '    return d, hashlib.sha256(raw + b" ").hexdigest()', CM),
    "CK-preflight-table-unbound": ('    if not isinstance(tref, dict) or tref.get("sha256") != hashlib.sha256(', '    if not isinstance(tref, dict) or False and tref.get("sha256") != hashlib.sha256(', CK),
    "CK-preflight-table-shape-ok": ('    if not isinstance(tref, dict) or tref.get("sha256") != hashlib.sha256(', '    if isinstance(tref, dict) and tref.get("sha256") != hashlib.sha256(', CK),
    "CK-first-pending-record-unchecked": ('        if kind == "first":                                 # its present record is checked even while it pends (read 3)\n            expected(job, kind, files)',
                                          '        if False:\n            expected(job, kind, files)', CK),
    "FT-pass-rc-unchecked": (' or row.get("rc") != 0:', ":", FT),
    "CK-first-slurm-job-unbound": ('            if str(rec.get("slurm_job")) != job_id or \\', "            if False or \\", CK),
    "CK-first-table-unbound": ('(rec.get("table") or {}).get("sha256") != hashlib.sha256(here.read_bytes()).hexdigest():', "False:", CK),
    "CK-member-steps-no-table-ok": ('        elif kind in ("debug", "first") and steps:\n            ok = False ',
                                    '        elif False:\n            ok = False ', CK),
    "FT-first-record-glob-dropped": ('*pw.glob("first/arrays-run.json"), ', "", FT),
    "FT-first-root-glob-dropped": ('[*pw.glob("first"), *pw.glob("main/task-*")', '[*pw.glob("main/task-*")', FT),
    # --- read 4 of universes139 (ibu-chi 0d06daf8)
    "U-reads-want-hex-unchecked": (' or not HEX64.fullmatch(str(want)) or \\\n', ' or \\\n', D),
    "U-cmd-roots-eq-form-dropped": ('        elif isinstance(t, str) and t.startswith("--input-root="):', '        elif False:', D),
    "U-cmd-roots-no-value-ok": ('            if i + 1 >= len(cmd) or not isinstance(cmd[i + 1], str) or not cmd[i + 1] or cmd[i + 1].startswith("--"):', '            if False:', D),
    "U-cmd-roots-flag-value-ok": (' or not cmd[i + 1] or cmd[i + 1].startswith("--"):', ' or not cmd[i + 1]:', D),
    "U-cmd-roots-empty-value-ok": (' or not cmd[i + 1] or cmd[i + 1].startswith("--"):', ' or cmd[i + 1].startswith("--"):', D),
    "U-cmd-roots-empty-eq-ok": ('            if not t[len("--input-root="):]:\n                raise Refused', '            if False:\n                raise Refused', D),
    "U-odn-nofollow-dropped": ('    dflags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW\n    fd = os.open("/", dflags)', '    dflags = os.O_RDONLY | os.O_DIRECTORY\n    fd = os.open("/", dflags)', D),
    "U-odn-not-relative": ('            nxt = os.open(part, dflags, dir_fd=fd)', '            nxt = os.open(str(Path(path)), dflags)', D),
    "CK-first-kind-dropped": ('KIND = {"main": "main", "rep": "repeat", "first": "first"}', 'KIND = {"main": "main", "rep": "repeat"}', CK),
    "CK-first-table-step-kept": ('if kind in ("debug", "first") and len(steps) >= n_tables \\', 'if kind in ("debug",) and len(steps) >= n_tables \\', CK),
    "CK-first-record-anchors-unchecked": ("            if names != bound_anchors(files):", "            if False:", CK),
    "CK-first-want-empty": ('want = bound_anchors(files) if kind == "first" else', 'want = [] if kind == "first" else', CK),
    "CM-139-reference-sha": ('return m["reference_sha256"] if "reference" in m else "-"', 'return m.get("reference_sha256", "0" * 64)', CM),
    "CM-139-product-stem": ("""else f"{m['name']}.npz\"""", "else m['name']", CM),
    "CM-139-verifier-print": ('ROSTER_CLASSES = {"universes139": "universes", "setA139"', 'ROSTER_CLASSES = {"setA139"', CM),
    "LG-u39-tag-dropped": ('case "$CLS" in universes139) TAG=u39 ;; cresp139) TAG=c39 ;; setA139) TAG=a39 ;; setA139b[234]) TAG=a39${CLS#setA139} ;; laterals139) TAG=l39 ;; periods139) TAG=p39 ;; periods139r) TAG=p39r ;; periodsfix) TAG=pfx ;; seeds139) TAG=s39 ;; *) TAG=${CLS:0:3} ;; esac', 'case "$CLS" in cresp139) TAG=c39 ;; setA139) TAG=a39 ;; setA139b[234]) TAG=a39${CLS#setA139} ;; laterals139) TAG=l39 ;; periods139) TAG=p39 ;; periods139r) TAG=p39r ;; periodsfix) TAG=pfx ;; seeds139) TAG=s39 ;; *) TAG=${CLS:0:3} ;; esac', LG),
    "LG-u39-class-dropped": ('case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) echo "STOP class must be', 'case "$CLS" in universes|seeds|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) echo "STOP class must be', LG),
    "SB-u39-class-dropped": ('case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) stop', 'case "$CLS" in universes|seeds|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) stop', SB),
    "FT-u39-dropped": ('arraysa-(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an arrays-a PW name', 'arraysa-(universes|seeds|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an arrays-a PW name', FT),
}
#: the KI-113 fix validation of the seeds (tier3-design 2026-12-12, the director's ruling (5))
FV_MUTANTS = {
    "FV-route-unchecked": ('    if spec.get("fixval"):\n        fixval_route(table, members, spec.get("fix_route", FIXVAL))',
                           '    if False:\n        fixval_route(table, members, spec.get("fix_route", FIXVAL))', D),
    "FV-route-prefix-unchecked": ("if cmd[:len(head)] != head or ", "if ", D),
    "FV-route-pin-unchecked": (' \\\n                or obj(m.get("inputs_sha256")).get(path) != sha:', ":", D),
    "FV-route-refree-ok": (' or "--reference-free" in cmd \\\n', ' \\\n', D),
    "FV-route-second-dash-ok": (' or "--" in cmd[len(head):]', "", D),
    "FV-route-no-record-ok": ('    if not (isinstance(path, str) and path.endswith(".json") and HEX64.fullmatch(str(sha))):\n'
                              '        raise Refused("a fix-validated class',
                              '    if False:\n        raise Refused("a fix-validated class', D),
    "FV-class-flag-off": ('"manifest_ensemble": "C_seed", "fixval": True}', '"manifest_ensemble": "C_seed", "fixval": False}', D),
    "FV-code-files-no-fixval": ('(wrapper / "nd-unfolding" / "ensemble" / "fixval").glob("*.py")',
                                '(wrapper / "nd-unfolding" / "ensemble" / "no-fixval").glob("*.py")', D),
    "FV-gen-mprime-is-v1": ('    want = {k: fix["files"].get(k, v) for k, v in ref.items()}\n    if want == ref:',
                            '    want = dict(ref)\n    if False:', MT),
    "FV-gen-no-delta-ok": ("    if want == ref:\n", "    if False:\n", MT),
    "FV-gen-cmd-plain": ('    return [f"{{W}}/{FIXVAL}", "--fix-validation"', '    return cmd\n    return [f"{{W}}/{FIXVAL}", "--fix-validation"', MT),
    "FV-gen-cmd-any-script": ('    if not cmd or cmd[0] != f"{{W}}/{mpt.WRAPPER}":', "    if not cmd:", MT),
    "FV-gen-record-extra-key": ('set(doc) != {"schema", "pr", "head", "files"} or doc["schema"] != FIX_SCHEMA',
                                'doc["schema"] != FIX_SCHEMA', MT),
    "FV-gen-record-not-pinned": ('                              FIX_FILES: fix_sha},', "},", MT),
    "FV-bound-no-fixval": ('(REPO / "nd-unfolding/ensemble/fixval").glob("*.py")', '(REPO / "nd-unfolding/ensemble/no-fixval").glob("*.py")', FILL),
    "FV-bound-no-record": ('    own.append(f"{PKG}/fix-files-ki113.json")\n', "", FILL),
}
MUTANTS.update(FV_MUTANTS)
#: LANE 2's read 1 (tier3-design 2026-12-13): the setA debug PW name, and the cmd bound to what check_table checked
L2_MUTANTS = {
    "L2-debug-pw-lowercase-only": (r'r"ensemble-debug-arraysa-(?:" + "|".join(map(re.escape, CLASSES)) + r")-\d{8}T\d{6}Z"',
                                   r'r"ensemble-debug-arraysa-[a-z0-9]+-\d{8}T\d{6}Z"', D),
    "L2-cmd-writer-unbound": ('want = {"--writer": spec["writer"], "--reference"', 'want = {"--reference"', D),
    "L2-cmd-reference-unbound": ('"--reference": ref_want,\n                "--expect-reference-sha256"',
                                 '"--expect-reference-sha256"', D),
    # the merge with cresp139 (2026-12-14): a DEF 139 class wants its absolute roster location, every other {W}/<ref>
    "L2-cmd-ref-absolute-always": ('ref_want = m["reference"] if spec.get("roster139") or staged else f"{{W}}/{m[\'reference\']}"',
                                   'ref_want = m["reference"]', D),
    "CR139-cmd-ref-139-ignored": ('ref_want = m["reference"] if spec.get("roster139") or staged else f"{{W}}/{m[\'reference\']}"',
                                  'ref_want = f"{{W}}/{m[\'reference\']}"', D),
    "L2-cmd-digest-unbound": ('"--expect-reference-sha256": m["reference_sha256"], "--producer-repo"', '"--producer-repo"', D),
    "L2-cmd-producer-unbound": (', "--producer-repo": "{PROD}"}', "}", D),
    "L2-cmd-refree-ok": (' != want or "--reference-free" in cmd:', " != want:", D),
    "L2-argv-suffix-only": ('if producer_option(cmd, "--argv-json") != f"{{W}}/{argv_want}"',
                            'if not (producer_option(cmd, "--argv-json") or "").endswith(f"/{m[\'name\']}/argv.json")', D),
    "L2-argv-unpinned": (' \\\n                or not HEX64.fullmatch(str(obj(m.get("inputs_sha256")).get(argv_want))):', ":", D),
    "L2-argv-attempts-shared": ("spec.get('attempts', 'attempts')", "'attempts'", D),
    "L2-debug-guard-any-class": (' and a.pw.name.startswith(f"ensemble-debug-arraysa-{a.cls}-")', "", D),
}
MUTANTS.update(L2_MUTANTS)
L2_MUTANTS_SETA = {           # the setA class (83bcda64) in each gate: dropping it must break a test
    "L2-run-setA-roster-gate-off": ('"roster_members": ("data_b1_j101.npz",), "attempts": "attempts-setA"',
        '"attempts": "attempts-setA"', D),
    "L2-cm-setA-choice-dropped": ('choices=("universes", "seeds", "universes139", "cresp135", "setA", "cresp139", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139")', 'choices=("universes", "seeds", "universes139", "cresp135", "cresp139", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139")', CM),
    "L2-mt-builders-setA": ('"setA": build_setA, CRESP139', '"setA": build_seeds, CRESP139', MT),
    "L2-ck-setA-tag-wrong": ('"setA": "set", "cresp139": "c39", "setA139": "a39", "setA139b2": "a39b2", "setA139b3": "a39b3", "setA139b4": "a39b4", "laterals139": "l39", "periods139": "p39", "periods139r": "p39r", "periodsfix": "pfx", "seeds139": "s39"}', '"setA": "seta", "cresp139": "c39", "setA139": "a39", "setA139b2": "a39b2", "setA139b3": "a39b3", "setA139b4": "a39b4", "laterals139": "l39", "periods139": "p39", "periods139r": "p39r", "periodsfix": "pfx", "seeds139": "s39"}', CK),
    "L2-fill-setA-table-unbound": ('CLASSES = ("universes", "seeds", "universes139", "cresp135", "setA", "cresp139", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139")', 'CLASSES = ("universes", "seeds", "universes139", "cresp135", "cresp139", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139")', FILL),
}
MUTANTS.update(L2_MUTANTS_SETA)
L2_SCRIPT_MUTANTS = {
    "L2-lg-setA-producer-dropped": ('if [ "$CLS" = setA ]; then PRODUCER=', 'if false; then PRODUCER=', LG),
    "L2-lg-setA-tag-unchecked": ('[ "$tc" = "$PRODUCER" ] || stop "tag $PTAG is $tc', 'true || stop "tag $PTAG is $tc', LG),
    "L2-lg-setA-tag-skipped": ('if [ -n "$PTAG" ]; then', 'if false; then', LG),
    "L2-lg-setA-class-dropped": ('case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) echo "STOP class', 'case "$CLS" in universes|seeds|universes139|cresp135|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) echo "STOP class', LG),
    "L2-lg-name-re-no-set": ("_(uni|see|u39|cre|set|c39|a39|a39b2|a39b3|a39b4|l39|p39|pfx|p39r|s39)$'", "_(uni|see|u39|cre|c39|a39|a39b2|a39b3|a39b4|l39|p39|pfx|p39r|s39)$'", LG),
    "L2-sb-setA-class-dropped": ('case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) stop', 'case "$CLS" in universes|seeds|universes139|cresp135|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) stop', SB),
    "L2-ft-setA-dropped": ('arraysa-(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an arrays-a PW name', 'arraysa-(universes|seeds|universes139|cresp135|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an arrays-a PW name', FT),
    "L2-cn-debug-setA-dropped": ('^(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)$ ]] || { echo "REFUSED: class must be universes, seeds, universes139, cresp135, setA, cresp139, setA139, setA139b2, setA139b3, setA139b4, laterals139, periods139, periods139r, periodsfix or seeds139"; exit 2; }\n          RCMD="exec timeout -k 150 3000 nice -n 19 bash -s $M debug', '^(universes|seeds|universes139|cresp135|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)$ ]] || { echo "REFUSED: class must be universes, seeds, universes139, cresp135, setA, cresp139, setA139, setA139b2, setA139b3, setA139b4, laterals139, periods139, periods139r, periodsfix or seeds139"; exit 2; }\n          RCMD="exec timeout -k 150 3000 nice -n 19 bash -s $M debug', CN),
    "L2-cn-submit-setA-dropped": ('^(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)$ ]] || { echo "REFUSED: class must be universes, seeds, universes139, cresp135, setA, cresp139, setA139, setA139b2, setA139b3, setA139b4, laterals139, periods139, periods139r, periodsfix or seeds139"; exit 2; }\n          [[ "$REC"', '^(universes|seeds|universes139|cresp135|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)$ ]] || { echo "REFUSED: class must be universes, seeds, universes139, cresp135, setA, cresp139, setA139, setA139b2, setA139b3, setA139b4, laterals139, periods139, periods139r, periodsfix or seeds139"; exit 2; }\n          [[ "$REC"', CN),
    "L2-cn-fetch-setA-dropped": ('arraysa-(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not an arrays-a PW name"', 'arraysa-(universes|seeds|universes139|cresp135|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not an arrays-a PW name"', CN),
}
FV_SCRIPT_MUTANTS = {
    "FV-login-seeds-producer-dropped": ('if [ "$CLS" = seeds ]; then PRODUCER=', 'if false; then PRODUCER=', LG),
}
SCRIPT_MUTANTS.update(FV_SCRIPT_MUTANTS)
SCRIPT_MUTANTS.update(L2_SCRIPT_MUTANTS)
SCRIPT_MUTANTS.update({k: v for k, v in U139_MUTANTS.items() if v[2] in SCRIPT_CLASSES})
MUTANTS.update({k: v for k, v in U139_MUTANTS.items() if v[2] not in SCRIPT_CLASSES})
#: C_resp's DEF 135 validation, cresp135 (ibu-chi 2026-12-12)
CR_MUTANTS = {
    # the driver
    "CR-census-flag-off": ('"cresp135": {"n_members": 1, "writer": "s5p_numerics", "manifest_ensemble": "C_resp", "census": True,', '"cresp135": {"n_members": 1, "writer": "s5p_numerics", "manifest_ensemble": "C_resp", "census": False,', D),
    "CR-census-class-ignores-flag": ('    return reference_free(cls) or CLASSES[cls].get("census") is True',
                                     "    return reference_free(cls)", D),
    "CR-gates-census-139-only": ("if census_class(a.cls) else None", "if reference_free(a.cls) else None", D),
    "CR-subset-unchecked": ('        if len(subset) != spec["n_members"] or not set(subset) <= set(roster):', "        if False:", D),
    "CR-subset-len-unchecked": ('if len(subset) != spec["n_members"] or not set(subset)', "if not set(subset)", D),
    "CR-subset-ignored": ("        roster = {k: roster[k] for k in subset}", "        pass", D),
    "CR-reads-unchecked": ('        if spec.get("census") is True:           # the census', "        if False:  # the census", D),
    "CR-reads-receipted-ok": (' and not m.get("reads_receipted")', "", D),
    "CR-reads-relative-ok": ('all(isinstance(p, str) and p.startswith("/") and HEX64', "all(isinstance(p, str) and HEX64", D),
    "CR-reads-empty-ok": ("if not (isinstance(reads, dict) and reads and not", "if not (isinstance(reads, dict) and not", D),
    "CR-reads-digest-any": ('p.startswith("/") and HEX64.fullmatch(str(d))\n', 'p.startswith("/")\n', D),
    # the generator
    "CR-gen-receipt-unpinned": ("    if hashlib.sha256(raw).hexdigest() != CRESP_RECEIPT_SHA:", "    if False:", MT),
    "CR-gen-receipt-verdict-any": ('(doc.get("schema"), doc.get("verdict"), doc.get("dest_top")) != ("tapestage-receipt/1", "PASS", CRESP_TOP)',
                                   "False", MT),
    "CR-gen-receipt-count-any": ("    if len(rows) != 33:", "    if False:", MT),
    "CR-gen-receipt-repeat-ok": ("        if path in rows or not mpt.HEX64", "        if not mpt.HEX64", MT),
    "CR-gen-receipt-bytes-any": (' or not isinstance(size, int) \\\n                or isinstance(size, bool) or size <= 0:', ":", MT),
    "CR-gen-receipt-bytes-bool-ok": ("                or isinstance(size, bool) or size <= 0:", "                or size <= 0:", MT),
    "CR-gen-receipt-composition-any": ('    if set(rows) != want or any(', "    if False and any(", MT),
    "CR-gen-receipt-unf-digest-any": ('    if set(rows) != want or any(rows[f"{CRESP_TOP}/cresp/unf/{f}"]["sha256"] != roster[f][0] for f in roster):',
                                      "    if set(rows) != want:", MT),
    "CR-gen-roster-unpinned": ('    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA:\n        raise Refused(f"{MANIFEST} at {commit} is not the frozen roster")\n'
                               '    lines = raw.decode().splitlines()\n    head = lines[0].split("\\t")\n'
                               '    col = {k: head.index(k) for k in ("ensemble", "content", "file_name", "sha256", "location")}',
                               '    lines = raw.decode().splitlines()\n    head = lines[0].split("\\t")\n'
                               '    col = {k: head.index(k) for k in ("ensemble", "content", "file_name", "sha256", "location")}', MT),
    "CR-gen-roster-count-any": ("    if len(out) != 11:", "    if False:", MT),
    "CR-gen-roster-loc-any": ('            if not loc.startswith("repo:") or f[col["file_name"]] in out:',
                              '            if f[col["file_name"]] in out:', MT),
    "CR-gen-member-any": ('        if m is None or f"{name}.npz" not in roster:', "        if m is None:", MT),
    "CR-gen-ref-digest-unchecked": ("        if hashlib.sha256(raw).hexdigest() != ref_sha:", "        if False:", MT),
    "CR-gen-read-pin-unchecked": ('            if obj(rows.get(p)).get("sha256") != digest:', "            if False:", MT),
    "CR-gen-read-fence-unchecked": ("with the reference's pin {digest}\")\n            if mpt.fenced(p, roots):",
                                    "with the reference's pin {digest}\")\n            if False:", MT),
    "CR-gen-code-set-unchecked": ('        code = mpt.code_set(repo, commit, producer, meta)\n        base = f"{CRESP_ATT}/{name}"',
                                  '        code = {}\n        base = f"{CRESP_ATT}/{name}"', MT),
    # the hook, the packing check, the pins
    "CR-hook-verifier-printed": ('        if a.cls in VALIDATION_CLASSES:\n            print(f"VALIDATION PASS', "        if False:\n            print(f\"VALIDATION PASS", CM),
    "CR-hook-missing-task-ok": ('            if validation:                             # no verifier', "            if False:  # no verifier", CM),
    "CR-hook-main-fail-ok": ('        if validation and rec.get("pass_all") is not True:', "        if False:", CM),
    "CR-hook-same-node-ok": ('and rec["node"] != rep["node"]):', "):", CM),
    "CR-hook-coverage-unchecked": ('    if cls in VALIDATION_CLASSES and seen != set(roster):', "    if False:", CM),
    "CR-certify-bind-unchecked": ('            and obj(controls.get("C-BIND")).get("pass") is True):', "            ):", CM),
    "CR-certify-controls-any": ('            and all(isinstance(c, dict) and c.get("pass") is True for c in controls.values())\n', "", CM),
    # the census set is the argv's (read-cresp-1 MAJOR)
    "CR-census-argv-unchecked": ('        census_reads_are_the_argv(table, members, wrapper, per_member=spec.get("per_member_tables") is True)\n', '        pass\n', D),
    "CR-census-argv-subset-ok": ("len(want) != 2 or want != m[\"reads\"]:", "len(want) != 2 or not set(m[\"reads\"].items()) <= set(want.items()):", D),
    "CR-census-table-roots-any": ('    if targ not in files or {tuple(sorted(cmd_roots(tcmd)))} != {tuple(sorted(cmd_roots(m["cmd"]))) for m in members}:',
                                  "    if targ not in files:", D),
    # read-cresp-2 (the LAST read): the hook binds each attempt and its witness, reads each file once
    "CR-hook-row-unbound": ('    if (row["done_sha256"], row["product_sha256"]', '    if False and (row["done_sha256"], row["product_sha256"]', CM),
    "CR-hook-witness-unmatched": ("            witness_matches(certs[wit[0]], bound_row(cert, row, attempt), attempt)\n", "            bound_row(cert, row, attempt)\n", CM),
    "CR-hook-members-fixed-any": ('    if cls in VALIDATION_CLASSES and {m.get("name")', '    if False and {m.get("name")', CM),
    "CR-hook-members-len-any": ('            or cls in VALIDATION_CLASSES and len(table["members"]) != len(VALIDATION_MEMBERS[cls]):', "            or False:", CM),
    "CR-hook-members-real-changed": ('VALIDATION_MEMBERS = {"cresp135": {"mp1s1_zero_b-_j-": "', 'VALIDATION_MEMBERS = {"cresp135": {"mp1s1_zero_b1_j101": "', CM),
    "CR-certify-fail-marker-ok": ('and marker.get("verdict") == "PASS" and isinstance(products, dict)', "and isinstance(products, dict)", CM),
    "CR-certify-sums-unchecked": ('    if hashlib.sha256(sums).hexdigest() != marker.get("sha256sums_sha256") or parse_sums', "    if parse_sums", CM),
    "CR-certify-sums-listing-any": (" or parse_sums(sums, attempt) != products:", ":", CM),
    "CR-certify-sums-unsorted-ok": ("    if list(out) != sorted(out):", "    if False:", CM),
    "CR-certify-file-digest-unchecked": ("        if hashlib.sha256(got).hexdigest() != digest:", "        if False:", CM),
    "CR-certify-symlink-ok": (" or any(q.is_symlink() for q in (f, *f.parents) if pw in q.parents)", "", CM),
    "CR-certify-link-file-only": ("for q in (f, *f.parents) if pw in q.parents", "for q in (f,) if pw in q.parents", CM),
    "CR-certify-dot-ok": ('not {".", ".."} & set(rel.split("/"))', 'not {".."} & set(rel.split("/"))', CM),
    "CR-certify-run-verdict-any": ('and run.get("verdict") == "PASS" and isinstance(controls', "and isinstance(controls", CM),
    "CR-certify-stem-any": ('    want = {"stem": name, "reference_sha256"', '    want = {"reference_sha256"', CM),
    "CR-certify-reference-any": ('"reference_sha256": reference_sha256, "product_sha256": products.get(product),', '"product_sha256": products.get(product),', CM),
    "CR-certify-product-any": ('"product_sha256": products.get(product),\n            "node": node}', '\n            "node": node}', CM),
    "CR-certify-node-any": ('"product_sha256": products.get(product),\n            "node": node}', '"product_sha256": products.get(product)}', CM),
    "CR-certify-job-any": ('    if not (isinstance(run.get("slurm_job"), str) and run["slurm_job"]\n            and HEX', "    if not (HEX", CM),
    "CR-witness-job-ok": ('    if w["slurm_job"] == m["slurm_job"] or w["node"] == m["node"]:', '    if w["node"] == m["node"]:', CM),
    "CR-witness-identity-ok": ('    for key in ("writer", "mode", "product_identity_sha256"):', '    for key in ("writer", "mode"):', CM),
    "CR-witness-writer-ok": ('    for key in ("writer", "mode", "product_identity_sha256"):', '    for key in ("mode", "product_identity_sha256"):', CM),
    "CR-witness-bitwise-ok": ('        if one(wit["products"], pat, "files", attempt)[1] != one(main["products"], pat, "files", attempt)[1]:', "        if False:", CM),
    # read-cresp-2: the census argv
    "CR-census-argv-not-producer-ok": (' or argv != m.get("producer_argv"):', ":", D),
    "CR-census-argv-pin-unchecked": ('json.loads(plain_committed(wrapper, rel[len("{W}/"):], pins[rel[len("{W}/"):]], m["name"]))', 'json.loads((wrapper / rel[len("{W}/"):]).read_bytes())', D),
    "CR-census-one-option-split-only": ('    hits = [t for t in cmd if t == name or t.startswith(name + "=")]', "    hits = [t for t in cmd if t == name]", D),
    "CR-census-argv-extra-ok": ('    extra = sorted({x.split("=", 1)[0] for x in argv if x.startswith("-")} - set(CENSUS_ARGV_OPTIONS))', "    extra = []", D),
    "CR-census-argv-outside-w-ok": ('        if not (rel.startswith("{W}/") and isinstance(pins, dict) and', "        if not (isinstance(pins, dict) and", D),
    "CR-census-table-cmd-shape-any": ("    if not (isinstance(tcmd, list) and all(isinstance(x, str) for x in tcmd)):", "    if False:", D),
    # read-cresp-2: the generator
    "CR-gen-meta-any": ("        bad = sorted(k for k, v in CRESP_META.items() if k not in meta or type(meta[k]) is not type(v) or meta[k] != v)", "        bad = []", MT),
    "CR-gen-meta-type-any": (" or type(meta[k]) is not type(v) or meta[k] != v)", " or meta[k] != v)", MT),
    "CR-gen-meta-absent-ok": ("if k not in meta or type(meta[k]) is not type(v) or meta[k] != v)", "if type(meta.get(k)) is not type(v) or meta.get(k) != v)", MT),
    "CR-gen-meta-seed-dropped": ('"threads": 32, "estimator_seed": 42, "capacity": None,', '"threads": 32, "capacity": None,', MT),
    "CR-gen-receipt-row-shape-any": ("    if not isinstance(members, list) or not all(isinstance(r, dict) for r in members):", "    if not isinstance(members, list):", MT),
    "CR-pack-tag-dropped": ('"cresp135": "cre", "setA"',
        '"setA"', CK),
    "CR-bound-no-table": ('"universes139", "cresp135", "setA", "cresp139", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139")', '"universes139", "setA", "cresp139", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139")', FILL),
}
CR_SCRIPT_MUTANTS = {
    "CR-login-producer-dropped": ('if [ "$CLS" = cresp135 ]; then PRODUCER=', "if false; then PRODUCER=", LG),
    "CR-login-class-dropped": ('universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) echo "STOP class must be', 'universes|seeds|universes139|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) echo "STOP class must be', LG),
    "CR-login-namere-dropped": ("_(uni|see|u39|cre|set|c39|a39|a39b2|a39b3|a39b4|l39|p39|pfx|p39r|s39)$'", "_(uni|see|u39|set|c39|a39|a39b2|a39b3|a39b4|l39|p39|pfx|p39r|s39)$'", LG),
    "CR-sb-class-dropped": ('universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) stop', 'universes|seeds|universes139|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) stop', SB),
    "CR-ft-dropped": ('arraysa-(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-', 'arraysa-(universes|seeds|universes139|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-', FT),
    "CR-cn-debug-dropped": ('          M=$4; CLS=$5; FLAG=${6:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=3300\n          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }\n          [[ "$CLS" =~ ^(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)$ ]]', '          M=$4; CLS=$5; FLAG=${6:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=3300\n          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }\n          [[ "$CLS" =~ ^(universes|seeds|universes139|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)$ ]]', CN),
    "CR-cn-submit-dropped": ('          M=$4; CLS=$5; REC=$6; FLAG=${7:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=3300\n          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }\n          [[ "$CLS" =~ ^(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)$ ]]', '          M=$4; CLS=$5; REC=$6; FLAG=${7:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=3300\n          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }\n          [[ "$CLS" =~ ^(universes|seeds|universes139|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)$ ]]', CN),
    "CR-cn-fetch-dropped": ('arraysa-(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}', 'arraysa-(universes|seeds|universes139|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}', CN),
}
MUTANTS.update(CR_MUTANTS)
SCRIPT_MUTANTS.update(CR_SCRIPT_MUTANTS)
#: C_resp's DEF 139 array, cresp139 (ibu-chi 2026-12-14): C-BIND against the committed 139 roster, one table per dump
CR139_MUTANTS = {
    'CR139-census-flag-off': ('"cresp139": {"n_members": 11, "writer": "s5p_numerics", "manifest_ensemble": "C_resp", "census": True,', '"cresp139": {"n_members": 11, "writer": "s5p_numerics", "manifest_ensemble": "C_resp", "census": False,', D),
    'CR139-roster139-flag-off': ('"roster139": True, "per_member_tables": True', '"roster139": False, "per_member_tables": True', D),
    'CR139-per-member-flag-off': ('"per_member_tables": True, "job_tag": "c39"', '"per_member_tables": False, "job_tag": "c39"', D),
    'CR139-budget-class-ignored': ('    return CLASSES[cls].get("member_budget_s", MEMBER_BUDGET_S)', '    return MEMBER_BUDGET_S', D),
    'CR139-budget-widened': ('"member_budget_s": 1292,', '"member_budget_s": 1293,', D),
    "CR139-debug-member-changed": ('"cresp139": ("mp1s1_other_p1_b-_j-",),', '"cresp139": ("mp1s1_zero_b-_j-",),', D),
    'CR139-roster-call-skipped': ('        roster = cbind_roster_139(table, members, wrapper, roster)', '        pass', D),
    'CR139-roster-header-any': ('    if not lines or lines[0] != "ensemble\\tset\\tcontent\\tfile_name\\tsha256\\tlocation":', '    if not lines:', D),
    'CR139-roster-ensemble-any': ('if len(f) != 6 or f[0] != "C_resp" or f[2]', 'if len(f) != 6 or f[2]', D),
    'CR139-roster-loc-any': ('                or not f[5].startswith("pscratch:/") or f[3] in rows:', '                or f[3] in rows:', D),
    'CR139-roster-repeat-ok': ('or not f[5].startswith("pscratch:/") or f[3] in rows:', 'or not f[5].startswith("pscratch:/"):', D),
    'CR139-roster-names-any': ('    if set(rows) != set(roster135):', '    if False:', D),
    'CR139-roster-member-row-any': ('if row is None or (m.get("reference_sha256"), m.get("reference")) != row:', 'if row is None:', D),
    'CR139-roster-cmd-unchecked': ('\n            raise Refused(f"{m[\'name\']}: its cmd does not run DEF 139 C-BIND on the committed roster and its row")', '\n            pass', D),
    'CR139-roster-def-unchecked': ('        if (one_option(cmd, "--definition", m["name"]), one_option(cmd, "--roster", m["name"]),', '        if ("139", one_option(cmd, "--roster", m["name"]),', D),
    'CR139-roster-ref-unchecked': ('one_option(cmd, "--reference", m["name"]),\n', 'row[1],\n', D),
    'CR139-roster-sha-unchecked': ('                one_option(cmd, "--expect-roster-sha256", m["name"]),', '                ref["sha256"],', D),
    'CR139-pm-call-skipped': ('    if spec.get("per_member_tables"):\n        per_member_tables(table, members)', '    if spec.get("per_member_tables"):\n        pass', D),
    'CR139-pm-shared-table-ok': ('    if "table" in table or not isinstance(specs, list) or len(specs) != len(members)', '    if not isinstance(specs, list) or len(specs) != len(members)', D),
    'CR139-pm-count-any': (' or len(specs) != len(members) \\', ' \\', D),
    'CR139-pm-paths-distinct-any': ('    paths = [t["path"] for t in specs]\n    if len(set(map(str, paths))) != len(paths) or not all(', '    paths = [t["path"] for t in specs]\n    if not all(', D),
    'CR139-pm-member-any': ('        if t["member"] != m["name"] or m.get("table") != t["path"]:', '        if m.get("table") != t["path"]:', D),
    'CR139-pm-path-any': ('        if t["member"] != m["name"] or m.get("table") != t["path"]:', '        if t["member"] != m["name"]:', D),
    'CR139-pm-make-table-any': (' or cmd.count("--make-table") != 1:', ':', D),
    'CR139-pm-argv-any': ('(one_option(m["cmd"], "--argv-json", m["name"]), "139")', '(one_option(cmd, "--argv-json", m["name"]), "139")', D),
    'CR139-pm-def-any': ('(one_option(cmd, "--argv-json", m["name"]), one_option(cmd, "--definition", m["name"])) != \\', '(one_option(cmd, "--argv-json", m["name"]), "139") != \\', D),
    'CR139-pm-roots-any': ('"139") \\\n                or sorted(cmd_roots(cmd)) != sorted(cmd_roots(m["cmd"])):', '"139"):', D),
    'CR139-census-per-member-always': ('per_member=spec.get("per_member_tables") is True)', 'per_member=True)', D),
    'CR139-specs-first-only': ('        return list(table["tables"])', '        return list(table["tables"])[:1]', D),
    'CR139-step-filter-ignored': ('        if want is None or want & set(spec_members(t)):', '        if True:', D),
    'CR139-step-fail-continues': ('            if not record["table_steps"][t["member"]]["sha256"]:\n                return None', '            if not record["table_steps"][t["member"]]["sha256"]:\n                pass', D),
    'CR139-first-member-set-any': ('        if set(steps) != {t["member"] for t in specs}:', '        if False:', D),
    'CR139-first-digest-any': (' \\\n                    or rp.sha256_file(path) != digest:', ':', D),
    'CR139-dg-table-steps-set-any': ('"table_step": (set(obj(d.get("table_steps"))) == want_steps and bool(want_steps)\n', '"table_step": (True\n', D),
    'CR139-dg-table-steps-rc-any': ('all(obj(s).get("rc") == 0 and HEX64.fullmatch(str(obj(s).get("sha256")))', 'all(HEX64.fullmatch(str(obj(s).get("sha256")))', D),
    'CR139-dg-per-member-ignored': ('if CLASSES[cls].get("per_member_tables") else obj(d.get("table_step")).get("rc") == 0,', 'if False else obj(d.get("table_step")).get("rc") == 0,', D),
    'CR139-gen-fetch-skipped': ('    ub_fetch_pass(repo, commit)\n    roster = cresp_roster', '    roster = cresp_roster', MT),
    'CR139-gen-fetch-rc-any': ('    if mpt.show(repo, commit, UB_FETCH + "rc.txt").strip() != "0":', '    if False:', MT),
    'CR139-gen-fetch-job-any': ('    if job[:4] != [UB_JOB, "eav139_u1b", "COMPLETED", "0:0"]:', '    if False:', MT),
    'CR139-gen-fetch-stop-any': ('    if mpt.show(repo, commit, UB_FETCH + "STOP-LINES.txt") != "":', '    if False:', MT),
    'CR139-gen-fetch-evidence-any': ('        if mpt.show(repo, commit, f"{UB_FETCH}evidence-lane{lane}.txt") != "EVIDENCE OK\\n":', '        if False:', MT),
    'CR139-gen-fetch-sums-any': ('        if not re.fullmatch(r"SUMS OK', '        if False and not re.fullmatch(r"SUMS OK', MT),
    'CR139-gen-manifest-unpinned': ('    if hashlib.sha256(raw).hexdigest() != UB_MANIFEST_SHA:', '    if False:', MT),
    'CR139-gen-manifest-shape-any': ('        if len(f) != 3 or not re.fullmatch(r"[0-9a-f]{64}", f[0]) or not f[1].isdigit() or f[2] in out:', '        if f[2] in out:', MT),
    'CR139-gen-manifest-repeat-ok': (' or not f[1].isdigit() or f[2] in out:', ' or not f[1].isdigit():', MT),
    'CR139-gen-steps-unpinned': ('    if hashlib.sha256(raw).hexdigest() != UB_STEPS_SHA[lane]:', '    if False:', MT),
    'CR139-gen-steps-repeat-ok': ('    if len(set(names)) != len(names):\n        raise Refused(f"U-B lane', '    if False:\n        raise Refused(f"U-B lane', MT),
    'CR139-gen-code-unchecked': ('        ub_code(repo, producer, config, lane)\n', '', MT),
    'CR139-gen-code-numerics-absent-ok': ('    if "nd-unfolding/s5p_numerics.py" not in mine:', '    if False:', MT),
    'CR139-gen-code-diff-any': ('            if (got, digest) != UB_CODE_DIFF[rel]:', '            if False:', MT),
    'CR139-gen-code-other-any': ('        elif got != digest:\n            raise Refused(f"U-B lane', '        elif False:\n            raise Refused(f"U-B lane', MT),
    'CR139-gen-variant-repeat-ok': ('            if m is None or m.group(1) in found:', '            if m is None:', MT),
    'CR139-gen-variants-any': ('    if None in want or set(found) != {v.group(1) for v in want}:', '    if None in want:', MT),
    'CR139-gen-verify-digest-any': ('        if len(verify) != 1 or verify[0].get("sha256") != verify[0].get("expect") \\', '        if len(verify) != 1 \\', MT),
    'CR139-gen-verify-count-any': ('        if len(verify) != 1 or verify[0].get("sha256")', '        if not verify or verify[0].get("sha256")', MT),
    'CR139-gen-bkg-any': (' and rb.get("rc") == 0 and rb.get("outputs") == {bkg: bkg_sha}', '', MT),
    'CR139-gen-ref-any': (' and run.get("rc") == 0 and run.get("outputs") == {ref: ref_sha}', '', MT),
    'CR139-gen-argv-reads-any': ('        if mpt.option(argv, "--npz") != npz or mpt.option(argv, "--bkg") != bkg \\', '        if False \\', MT),
    'CR139-gen-argv-line-any': ('        if argv != cresp_argv(variant, npz, bkg, npz_sha, bkg_sha):', '        if False:', MT),
    'CR139-gen-fence-unchecked': ('        for p in (npz, bkg, ref, *mroots):\n            if mpt.fenced(p, roots):', '        for p in (npz, bkg, ref, *mroots):\n            if False:', MT),
    'CR139-gen-ref135-digest-any': ('        if hashlib.sha256(raw).hexdigest() != ref135_sha:', '        if False:', MT),
    'CR139-gen-roster-row-135': ('f"{name}.npz", ref_sha, f"pscratch:{ref}"))', 'f"{name}.npz", ref135_sha, f"pscratch:{ref}"))', MT),
    'CR139-gen-table-shared': ('"table": f"table/{Path(npz).stem}.table.npz",', '"table": "table/cresp139.table.npz",', MT),
    'CR139-gen-cmd-roster-sha-any': ('f"{{W}}/{CRESP139_ROSTER}", "--expect-roster-sha256", roster_sha,', 'f"{{W}}/{CRESP139_ROSTER}", "--expect-roster-sha256", MANIFEST_SHA,', MT),
    'CR139-gen-table-cmd-def-dropped': ('"{TABLE}", "--make-table", "--out-root", "{ROOT}", "--definition", "139",\n                               *in_roots', '"{TABLE}", "--make-table", "--out-root", "{ROOT}",\n                               *in_roots', MT),
    "CR139-gen-builder-dropped": (', CRESP139["class"]: build_cresp139, SA139', ', SA139', MT),
    'CR139-hook-validation-dropped': ('VALIDATION_CLASSES = ("cresp135", "cresp139")', 'VALIDATION_CLASSES = ("cresp135",)', CM),
    'CR139-hook-members-changed': ('"mp1s1_other_p1_b-_j-": "be57da2a', '"mp1s1_other_p1_b-_j-": "ae57da2a', CM),
    'CR139-hook-per-member-dropped': ('PER_MEMBER_TABLES = ("cresp139", "laterals139", "periods139", "periods139r")', 'PER_MEMBER_TABLES = ( "laterals139", "periods139")', CM),
    "CR139-hook-choice-dropped": ('choices=("universes", "seeds", "universes139", "cresp135", "setA", "cresp139", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139")', 'choices=("universes", "seeds", "universes139", "cresp135", "setA", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139")', CM),
    'CR139-hook-first-pass-off': ('    if not (first.get("pass_all") is True and first.get("table") == pre["table"] and first.get("plan") == pre["plan"]\n            and first.get("preflight") == pf and isinstance(specs', '    if not (first.get("table") == pre["table"] and first.get("plan") == pre["plan"]\n            and first.get("preflight") == pf and isinstance(specs', CM),
    'CR139-hook-pm-step-set-any': (' and set(steps) == {t["member"] for t in specs} and len(steps) == len(specs)):', '):', CM),
    'CR139-hook-pm-digest-any': (' or not kpath.is_file() or sha256(kpath) != digest:\n            raise Refused(f"{kpath} is not the kinematics table the first step recorded for', ' or not kpath.is_file():\n            raise Refused(f"{kpath} is not the kinematics table the first step recorded for', CM),
    'CR139-hook-pm-symlink-ok': ('or not HEX.fullmatch(str(digest)) or kpath.is_symlink() or not kpath.is_file()', 'or not HEX.fullmatch(str(digest)) or not kpath.is_file()', CM),
    "CR139-pack-tag-dropped": (', "cresp139": "c39", "setA139": "a39", "setA139b2": "a39b2", "setA139b3": "a39b3", "setA139b4": "a39b4", "laterals139": "l39", "periods139": "p39", "periods139r": "p39r", "periodsfix": "pfx", "seeds139": "s39"}', ', "setA139": "a39", "setA139b2": "a39b2", "setA139b3": "a39b3", "setA139b4": "a39b4", "laterals139": "l39", "periods139": "p39", "periods139r": "p39r", "periodsfix": "pfx", "seeds139": "s39"}', CK),
    'CR139-pack-debug-name-changed': ('"c39": {"mp1s1_other_p1_b-_j-"}', '"c39": {"mp1s1_zero_b-_j-"}', CK),
    "CR139-bound-no-table": ('"setA", "cresp139", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139")', '"setA", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139")', FILL),
    'CR139-census-ref-dropped': ('        if str(m.get("reference", "")).startswith("/"):   # an in-place C-BIND reference', '        if False:   # an in-place C-BIND reference', D),
    'CR139-first-rc-any': ('            if obj(steps[t["member"]]).get("rc") != 0 or not HEX64.fullmatch(str(digest)) \\', '            if not HEX64.fullmatch(str(digest)) \\', D),
    'CR139-roster-lf-any': ('    if not raw.endswith("\\n") or "\\r" in raw:', '    if False:', D),
    'CR139-hook-pm-rc-any': ('        if obj(steps[t["member"]]).get("rc") != 0 or not HEX.fullmatch(str(digest)) or kpath.is_symlink()', '        if not HEX.fullmatch(str(digest)) or kpath.is_symlink()', CM),
}
CR139_SCRIPT_MUTANTS = {
    'CR139-login-producer-dropped': ('if [ "$CLS" = cresp139 ]; then PRODUCER=', 'if false; then PRODUCER=', LG),
    "CR139-login-class-dropped": ('case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) echo "STOP class', 'case "$CLS" in universes|seeds|universes139|cresp135|setA|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) echo "STOP class', LG),
    "CR139-login-namere-dropped": ("_(uni|see|u39|cre|set|c39|a39|a39b2|a39b3|a39b4|l39|p39|pfx|p39r|s39)$'", "_(uni|see|u39|cre|set|a39|a39b2|a39b3|a39b4|l39|p39|pfx|p39r|s39)$'", LG),
    'CR139-login-tag-dropped': ('cresp139) TAG=c39 ;; ', '', LG),
    "CR139-sb-class-dropped": ('case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) stop', 'case "$CLS" in universes|seeds|universes139|cresp135|setA|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) stop', SB),
    "CR139-ft-dropped": ('arraysa-(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an arrays-a PW name', 'arraysa-(universes|seeds|universes139|cresp135|setA|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an arrays-a PW name', FT),
    "CR139-cn-debug-dropped": ('          M=$4; CLS=$5; FLAG=${6:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=3300\n          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }\n          [[ "$CLS" =~ ^(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)', '          M=$4; CLS=$5; FLAG=${6:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=3300\n          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }\n          [[ "$CLS" =~ ^(universes|seeds|universes139|cresp135|setA|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)', CN),
    "CR139-cn-submit-dropped": ('          M=$4; CLS=$5; REC=$6; FLAG=${7:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=3300\n          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }\n          [[ "$CLS" =~ ^(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)', '          M=$4; CLS=$5; REC=$6; FLAG=${7:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=3300\n          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }\n          [[ "$CLS" =~ ^(universes|seeds|universes139|cresp135|setA|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)', CN),
    "CR139-cn-fetch-dropped": ('arraysa-(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not an arrays-a PW name"', 'arraysa-(universes|seeds|universes139|cresp135|setA|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not an arrays-a PW name"', CN),
    'CR139-ft-table-logs-dropped': ('         "$PW"/debug/logs-table/make-table-*.* "$PW"/first/logs-table/make-table-*.*; do', '         ; do', FT),
}
MUTANTS.update(CR139_MUTANTS)
SCRIPT_MUTANTS.update(CR139_SCRIPT_MUTANTS)
# setA139 (set A's DEF 139 production; DIR-RULING-SETA139-SCOPE-20261215 (a)): the driver's fixval_free head and
# no-anchor rule, the generator's validation checks and cmd, and the class in each script and hook
SA139_MUTANTS = {
    "SA139-anchors-allowed": ('    if not n_anchors and "anchors" in table:', '    if False and "anchors" in table:', D),
    "SA139-head-prefix-any": ('        if head and (full[:len(head)] != head or ', '        if head and (', D),
    "SA139-head-second-dashdash-ok": (' or "--" in full[len(head):] or full[len(head):len(head) + 1]', ' or full[len(head):len(head) + 1]', D),
    "SA139-head-writer-first-any": (' or full[len(head):len(head) + 1] != ["--writer"]', '', D),
    "SA139-head-fix-pin-any": ('\n                     or obj(m.get("inputs_sha256")).get(obj(table.get("fix")).get("path")) != obj(table.get("fix")).get("sha256")):', '):', D),
    "SA139-head-not-sliced": ('        cmd = full[len(head):]', '        cmd = full', D),
    "SA139-head-off": ('    head = fixval_free_head(table, spec.get("fix_route", FIXVAL)) if spec.get("fixval_free") else []', '    head = []', D),
    "SA139-fix-record-any": ('    if not (isinstance(path, str) and path.endswith(".json") and HEX64.fullmatch(str(sha))):\n        raise Refused("a fixval_free', '    if False:\n        raise Refused("a fixval_free', D),
    "SA139-want-vals-default": ('    want_vals = spec.get("validations", SHAPES_139)', '    want_vals = SHAPES_139', D),
    "SA139-table-anchors-any": ('if reference_free(cls) and CLASSES[cls].get("n_anchors") else []', 'if reference_free(cls) else []', D),
    "SA139-tag-shared": ('"job_tag": "a39", "validations": ("setA",)', '"job_tag": "c39", "validations": ("setA",)', D),
    "SA139-fixval-free-off": ('"validations": ("setA",), "fixval_free": True}', '"validations": ("setA",)}', D),
    "SA139-pending-back": ('PENDING_TABLES = ()', 'PENDING_TABLES = ("setA139",)', D),
    "SA139-debug-member-changed": ('"setA139": ("data_b1_j101",),', '"setA139": ("data_b2_j102",),', D),
    "SA139-gen-fetch-optional": ('    if not validation_fetch:\n        raise Refused("setA139 needs', '    if False:\n        raise Refused("setA139 needs', MT),
    "SA139-gen-chk-fix": ('"fix": {k: fixrec.get(k) for k in want_fix} == want_fix,', '"fix": True,', MT),
    "SA139-gen-chk-reference-digest-any": ('\n              and run.get("reference_sha256") == ref_sha,', ',', MT),
    "SA139-gen-fixval-digests-dropped": ('                for p in names})\n    return out', '                for p in []})\n    return out', MT),
    "SA139-gen-cmd-fix-sha-other": ('"--expect-fix-files-sha256", fix_sha, "--", *ed[1:]]', '"--expect-fix-files-sha256", inputs_sha, "--", *ed[1:]]', MT),
    "SA139-gen-cmd-dashdash-dropped": ('fix_sha, "--", *ed[1:]]', 'fix_sha, *ed[1:]]', MT),
    "SA139-gen-cmd-wrapper-kept": ('"--", *ed[1:]]', '"--", *ed]', MT),
    "SA139-gen-cmd-plain": ('        m["cmd"] = [f"{{W}}/{FIXVAL}", "--reference-free", "--fix-files", f"{{W}}/{FIX_FILES}",\n                    "--expect-fix-files-sha256", fix_sha, "--", *ed[1:]]', '        m["cmd"] = ed', MT),
    "SA139-gen-inputs-fix-dropped": ('INPUTS139: inputs_sha,\n                              FIX_FILES: fix_sha}', 'INPUTS139: inputs_sha}', MT),
    "SA139-gen-code-empty": ('                            "code_sha256": val["executed"],\n                            "repeat"', '                            "code_sha256": {},\n                            "repeat"', MT),
    "SA139-gen-validation-other": ('"task_argv_sha256": argv_sha, "validation": "setA", "reads": reads,', '"task_argv_sha256": argv_sha, "validation": "flux", "reads": reads,', MT),
    "SA139-gen-roster-def-135": ('rows.append(("139", SA139["ensemble"], writer, name, argv_sha))', 'rows.append(("135", SA139["ensemble"], writer, name, argv_sha))', MT),
    "SA139-gen-builder-dropped": (', SA139["class"]: build_setA139,', ',', MT),
    "SA139-gen-release-all-any": ('    if sorted(f"{m[\'name\']}.npz" for m in members) != sorted(release):', '    if False:', MT),
    "SA139-hook-choice-dropped": ('"cresp139", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139"))', '"cresp139", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139"))', CM),
    "SA139-hook-verifier-print": ('"setA139": "C_stat set A", "setA139b2": "C_stat set A", "setA139b3": "C_stat set A",\n                  "setA139b4": "C_stat set A", ', '', CM),
    "SA139-pack-tag-dropped": (', "setA139": "a39", "setA139b2": "a39b2", "setA139b3": "a39b3", "setA139b4": "a39b4", "laterals139": "l39", "periods139": "p39", "periods139r": "p39r", "periodsfix": "pfx", "seeds139": "s39"}', ', "laterals139": "l39", "periods139": "p39", "periods139r": "p39r", "periodsfix": "pfx", "seeds139": "s39"}', CK),
    "SA139-pack-debug-name-changed": ('"a39": {"data_b1_j101"}', '"a39": {"data_b2_j102"}', CK),
    "SA139-fill-pending-back": ('PENDING = ()', 'PENDING = ("setA139",)', FILL),
    "SA139-fill-landed-ok": ('    if landed:\n', '    if False:\n', FILL),
}
SA139_SCRIPT_MUTANTS = {
    "SA139-login-producer-dropped": ('if [ "$CLS" = setA139 ]; then PRODUCER=', 'if false; then PRODUCER=', LG),
    "SA139-login-class-dropped": ('|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) echo "STOP class', '|setA|cresp139|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) echo "STOP class', LG),
    "SA139-login-namere-dropped": ("|c39|a39|a39b2|a39b3|a39b4|l39|p39|pfx|p39r|s39)$'", "|c39|l39|p39|pfx|p39r|s39)$'", LG),
    "SA139-login-tag-dropped": (' setA139) TAG=a39 ;;', '', LG),
    "SA139-sb-class-dropped": ('|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) stop', '|cresp139|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) stop', SB),
    "SA139-ft-dropped": ('|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an arrays-a PW name', '|cresp139|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an arrays-a PW name', FT),
    "SA139-cn-debug-dropped": ('          M=$4; CLS=$5; FLAG=${6:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=3300\n          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }\n          [[ "$CLS" =~ ^(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)', '          M=$4; CLS=$5; FLAG=${6:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=3300\n          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }\n          [[ "$CLS" =~ ^(universes|seeds|universes139|cresp135|setA|cresp139|laterals139|periods139|periods139r|periodsfix|seeds139)', CN),
    "SA139-cn-submit-dropped": ('          M=$4; CLS=$5; REC=$6; FLAG=${7:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=3300\n          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }\n          [[ "$CLS" =~ ^(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)', '          M=$4; CLS=$5; REC=$6; FLAG=${7:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=3300\n          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }\n          [[ "$CLS" =~ ^(universes|seeds|universes139|cresp135|setA|cresp139|laterals139|periods139|periods139r|periodsfix|seeds139)', CN),
    "SA139-cn-fetch-dropped": ('arraysa-(universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not an arrays-a PW name"', 'arraysa-(universes|seeds|universes139|cresp135|setA|cresp139|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not an arrays-a PW name"', CN),
}
MUTANTS.update(SA139_MUTANTS)
SCRIPT_MUTANTS.update(SA139_SCRIPT_MUTANTS)
# read 1 of #2202: the generator's fetch binding, done chain and exact code set; check_setA139's class values; the
# setA fetch's member records
SA139R1_MUTANTS = {
    "SA139-gen-json-dup-ok": ('        if len(keys) != len(set(keys)):\n            raise Refused(f"{what}: a repeated JSON key")', '        if False:\n            raise Refused(f"{what}: a repeated JSON key")', MT),
    "SA139-gen-tasks-any": ('    if tasks != ["main/task-0/arrays-run.json", "repeat/task-0/arrays-run.json"]:', '    if "main/task-0/arrays-run.json" not in tasks or "repeat/task-0/arrays-run.json" not in tasks:', MT),
    "SA139-gen-rec-table-any": (' and rec.get("table") == want_table and', ' and', MT),
    "SA139-gen-rec-producer-any": (' and rec.get("producer_commit") == producer\n', '\n', MT),
    "SA139-gen-rec-class-any": (' and rec.get("class") == cls\n', '\n', MT),
    "SA139-gen-attempt-rc-any": ('row.get("rc") != 0 \\\n', 'False \\\n', MT),
    "SA139-gen-attempt-only-any": ('        if list(obj(att)) != [vm] or not isinstance(row, dict)', '        if not isinstance(row, dict)', MT),
    "SA139-gen-digests-tests-in": (' and not Path(p).name.startswith("test_"))', ')', MT),
    "SA139-chk-off": ('    if cls in SA139_BATCHES:\n        check_setA139(table, members, wrapper)', '    if False:\n        check_setA139(table, members, wrapper)', D),
    "SA139-chk-fix-any": ('    if (fix.get("path"), fix.get("sha256")) != SA139_FIX:', '    if False:', D),
    "SA139-chk-roster-any": ('    if obj(table.get("roster")).get("path") != roster or obj(table.get("input_manifest")).get("path") != SA139_INPUTS:', '    if obj(table.get("input_manifest")).get("path") != SA139_INPUTS:', D),
    "SA139-chk-roots-any": ('    if table.get("input_roots") != SA139_ROOTS:', '    if False:', D),
    "SA139-chk-validation-any": ('    if not SA139_VALIDATION.fullmatch(str(obj(v).get("done"))):', '    if False:', D),
    "SA139-chk-stems-any": ('    if [m.get("name") for m in members] != [f"data_b{b}_j{100 + b}" for b in range(lo, hi + 1)]:', '    if False:', D),
    "SA139-chk-cmd-any": ('        if cmd != want_cmd:\n            raise Refused(f"{name}: its cmd is not', '        if False:\n            raise Refused(f"{name}: its cmd is not', D),
    "SA139-chk-cmd-prefix": ('        if cmd != want_cmd:\n            raise Refused(f"{name}: its cmd is not', '        if cmd[:len(want_cmd)] != want_cmd:\n            raise Refused(f"{name}: its cmd is not', D),
    "SA139-chk-cmd-first-only": ('        if cmd != want_cmd:\n            raise Refused(f"{name}: its cmd is not', '        if b == lo and cmd != want_cmd:\n            raise Refused(f"{name}: its cmd is not', D),
    "SA139-chk-stem-any": ('        if (m.get("stem"), m.get("pair")) != (name, f"{b}:{100 + b}"):', '        if m.get("pair") != f"{b}:{100 + b}":', D),
    "SA139-chk-pair-any": ('        if (m.get("stem"), m.get("pair")) != (name, f"{b}:{100 + b}"):', '        if m.get("stem") != name:', D),
    "SA139-chk-pairs-any": ('        if [t for t in argv if str(t).startswith("--pairs")] != [f"--pairs={b}:{100 + b}"]:', '        if False:', D),
    "SA139-chk-reads-any": ('        if sorted(m.get("reads", {})) != sorted(SA139_READS) or \\\n', '        if False and \\\n', D),
    "SA139-chk-code-any": ('        if m.get("code_sha256") != want_code:', '        if False:', D),
    "SA139-chk-stage1-dropped": ('    want_code = {**obj(obj((seta.get("members") or [{}])[0]).get("code_sha256")), SA139_STAGE1[0]: SA139_STAGE1[1]}', '    want_code = {**obj(obj((seta.get("members") or [{}])[0]).get("code_sha256"))}', D),
    "SA139-chk-make-table-any": ('    if not isinstance(tcmd, list) or tcmd.count("--make-table") != 1 or', '    if not isinstance(tcmd, list) or', D),
}
SA139R1_SCRIPT_MUTANTS = {
    "SA139-ft-mrec-dropped": ('[[ $2 =~ ^ensemble-arraysa-(setA|seeds|periodsfix)-[0-9]{8}T[0-9]{6}Z$ ]] && mrec=', '[[ $2 =~ ^NEVER$ ]] && mrec=', FT),
    "SA139-ft-mrec-every-pw": ('[[ $2 =~ ^ensemble-arraysa-(setA|seeds|periodsfix)-[0-9]{8}T[0-9]{6}Z$ ]] && mrec=', '[[ $2 =~ ^ensemble- ]] && mrec=', FT),
    "SA139-ft-mrec-run-dropped": (' "$PW"/main/task-*/*/SHA256SUMS "$PW"/main/task-*/*/run.json)', ' "$PW"/main/task-*/*/SHA256SUMS)', FT),
}
SA139R1_MUTANTS["SA139-plan-throttle-5"] = ('"setA139": {\n   "array_max_concurrent": 4,', '"setA139": {\n   "array_max_concurrent": 5,', "plan.json")
MUTANTS.update(SA139R1_MUTANTS)
SCRIPT_MUTANTS.update(SA139R1_SCRIPT_MUTANTS)
# read 2 of #2202 (M1-M4, the director's D01 and M3 conditions): the top-level fetch reader (check_packing's
# fetch_sections, shared by the generator and check_setA139), pilot-c's pinned byte-exact reader, the task records bound
# to the attempt, the frozen guard's hermetic child, and check_setA139's fetch, template and table-step pins. Retired
# by this round (their code is gone; each replacement is named in the README): SA139-gen-chk-reference-any,
# -chk-refcode-any, -chk-refcode-hex-any, -executed-producer-any, -pw-any, -pw-count-any, -block-twice-ok, -block-sha-any,
# -block-len-any, -rec-passall-any, -rec-plan-any, -attempt-checks-any, -repeat-any, -refcode-meta-any,
# -executed-exact-any, -stage1-dropped
SA139R2_MUTANTS = {
    # check_packing_arrays_a.fetch_sections (CK: its own tests and test_setA139 Builder)
    "SA139-cp-len-any": ('            if len(body) != n or raw[nxt + n:nxt + n + 1] != b"\\n":\n                raise Unreadable', '            if False:\n                raise Unreadable', CK),
    "SA139-cp-sha-any": ('            if hashlib.sha256(body).hexdigest() != m[2].decode():', '            if False:', CK),
    "SA139-cp-dup-ok": ('            if path in blocks:\n                raise Unreadable', '            if False:\n                raise Unreadable', CK),
    "SA139-cp-region-unended": ('        if line.startswith((b"== TAIL ", b"== MANIFEST")):\n            return pre, blocks, i', '        if False:\n            return pre, blocks, i', CK),
    "SA139-cp-stray-ok": ('        if region and not line.startswith((b"== SKIPPED ", b"FETCH-ERROR ")):', '        if False:', CK),
    "SA139-cp-sacct-whole-text": ('"\\n".join(l.decode() for l in pre) + "\\n",', 'text,', CK),
    "SA139-cp-files-whole-text": ('    for rel, body in fetch_sections(text.encode())[1].items():', '    for rel, body in ((m[1], m[2].encode()) for m in re.finditer(r"^== FILE (\\S+) sha256=[0-9a-f]{64} bytes=\\d+\\n(.*?)(?=^== |\\Z)", text, re.S | re.M)):', CK),
    # the generator: pilot-c's reader and the setA fetch
    "SA139-gen-pilotc-pin-any": ('    if hashlib.sha256(raw).hexdigest() != PILOT_C_FETCH_SHA:', '    if False:', MT),
    "SA139-gen-pilotc-dup-ok": ('        if path in out:\n            raise Refused(f"{PILOT_C_FETCH}: {path} is printed twice")', '        if False:\n            raise Refused(f"{PILOT_C_FETCH}: {path} is printed twice")', MT),
    "SA139-gen-pilotc-sha-any": (' or hashlib.sha256(body).hexdigest() != sha:\n            raise Refused(f"{PILOT_C_FETCH}', ':\n            raise Refused(f"{PILOT_C_FETCH}', MT),
    "SA139-gen-pw-prod-any": ('    if not m or not pw_re.fullmatch(m[1].decode()):', '    if not m:', MT),
    "SA139-gen-pw-any-line": ('    m = _PW_LINE.fullmatch(pre[0]) if pre else None', '    m = next(filter(None, (_PW_LINE.fullmatch(l) for l in raw.split(b"\\n")[::-1])), None)', MT),
    "SA139-gen-reader-whole-text": ('        pre, blocks, end = cp.fetch_sections(raw)', '        pre, blocks, end = cp.fetch_sections(raw)\n        blocks = {**blocks, **{m[1].decode(): raw[m.end() + 1:m.end() + 1 + int(m[3])] for m in cp.FILE_HEAD.finditer(raw)}}', MT),
    # M1: the task records bound to the attempt
    "SA139-gen-rec-passall-any-r2": (' and rec.get("pass_all") is True and rec.get("deploy_commit") == deploy', ' and rec.get("deploy_commit") == deploy', MT),
    "SA139-gen-rec-deploy-any": (' and rec.get("deploy_commit") == deploy and rec.get("plan")', ' and rec.get("plan")', MT),
    "SA139-gen-rec-plan-any-r2": (' and rec.get("plan") == want_plan\n', '\n', MT),
    "SA139-gen-pre-pass-any": ('                and pre.get("pass") is True and isinstance', '                and isinstance', MT),
    "SA139-gen-pre-shared-any": (' and pre == obj(main.get("preflight"))\n', '\n', MT),
    "SA139-gen-kin-path-any": (' and kin.get("path") == want_kin["path"]\n', '\n', MT),
    "SA139-gen-kin-shared-any": (' and kin == obj(main.get("kinematics_table"))\n', '\n', MT),
    "SA139-gen-attempt-checks-any-r2": (' or obj(row.get("checks")).get("pass") is not True \\\n                or not (isinstance(row.get("node"), str)', ' \\\n                or not (isinstance(row.get("node"), str)', MT),
    "SA139-gen-attempt-node-any": (' is not True \\\n                or not (isinstance(row.get("node"), str) and row["node"]):', ' is not True:', MT),
    "SA139-gen-repeat-top-any": ('    if obj(rep.get("c_repeat")).get("pass") is not True or crep.get("pass") is not True', '    if crep.get("pass") is not True', MT),
    "SA139-gen-repeat-row-any": (' or crep.get("pass") is not True \\\n', ' \\\n', MT),
    "SA139-gen-repeat-nodes-any": ('            or crep.get("nodes") != [rows["main"]["node"], rows["repeat"]["node"]] \\\n', '', MT),
    "SA139-gen-repeat-same-node-ok": (' \\\n            or rows["main"]["node"] == rows["repeat"]["node"]:', ':', MT),
    "SA139-gen-bitwise-empty-ok": ('    if set(bitwise) != want_bw or not all(', '    if not all(', MT),
    "SA139-gen-bitwise-listed-any": ('\n            and listed.get(r) == v[0] for r, v in bitwise.items()):', ' for r, v in bitwise.items()):', MT),
    "SA139-gen-chk-task-argv": ('"task argv": task_argv is not None and run.get("task_argv") == task_argv,', '"task argv": True,', MT),
    "SA139-gen-chk-reference-path-any": ('"reference": run.get("reference") == nref.replace("{PW}", pw)\n              and ', '"reference": ', MT),
    "SA139-gen-json-nan-ok": ('        raise Refused(f"{what}: the JSON constant {c}")', '        return float(c)', MT),
    # M3: the frozen guard (its child, its isolation and its comparisons)
    "SA139-gen-fg-blob-any": ('    if hashlib.sha1(b"blob %d\\0" % len(data) + data).hexdigest() != blob:', '    if False:', MT),
    "SA139-gen-fg-fileset-any": ('if have != sorted(cfg["blobs"]):', 'if False:', MT),
    "SA139-gen-fg-env-kept": ('["/usr/bin/env", "-i", "PATH=/usr/bin:/bin", sys.executable, "-I", "-B",', '[sys.executable, "-I", "-B",', MT),
    "SA139-gen-fg-isolated-off": ('sys.executable, "-I", "-B", "-c", _FROZEN_CHILD,', 'sys.executable, "-B", "-c", _FROZEN_CHILD,', MT),
    "SA139-gen-fg-cwd-repo": ('cwd=t / "cwd", capture_output=True', 'cwd=str(repo), capture_output=True', MT),
    "SA139-gen-fg-refused-any": ('    if r.returncode != 0 or "refused" in out:', '    if False:', MT),
    "SA139-gen-fg-declared-dropped": ('        for base in {*fix["files"], *recorded}:', '        for base in recorded:', MT),
    "SA139-gen-refcode-any-r2": ('    if py(run.get("reference_code_sha256")) != py(g["reference_files"]) or not py(g["reference_files"]):', '    if False:', MT),
    "SA139-gen-code-any": ('    if code != want_run:', '    if False:', MT),
    "SA139-gen-code-root-any": ('    if code != want_run:', '    if {Path(k).name: v for k, v in code.items()} != {Path(k).name: v for k, v in want_run.items()}:', MT),
    "SA139-gen-table-code-any": ('    if want_table_code != g["pins"]:', '    if False:', MT),
    "SA139-gen-stage1-dropped-r2": ('    want_table_code = {**member.get("code_sha256", {}), SA139_STAGE1: g["pins"].get(SA139_STAGE1)}', '    want_table_code = {**member.get("code_sha256", {})}', MT),
    "SA139-gen-executed-table": ('"executed": dict(sorted(g["pins"].items())), "fetch": fetch,', '"executed": dict(sorted(member.get("code_sha256", {}).items())), "fetch": fetch,', MT),
    # M4: check_setA139's fetch binding, argv template and table step
    "SA139-chk-fetch-path-any": ('    if not SA139_FETCH.fullmatch(fetch) or not HEX64.fullmatch(', '    if not HEX64.fullmatch(', D),
    "SA139-chk-fetch-pw-any": (' v["done"] != f"{m[1]}/main/task-0/data_b1_j101/ensemble_data.done" or', ' False or', D),
    "SA139-chk-fetch-marker-any": (' \\\n            or hashlib.sha256(marker).hexdigest() != v.get("sha256"):', ':', D),
    "SA139-chk-template-any": ('        if hashlib.sha256(json.dumps(template, separators=(",", ":")).encode()).hexdigest() != SA139_ARGV_TEMPLATE:', '        if False:', D),
    "SA139-chk-table-step-any": ('    if table.get("table") != step:', '    if False:', D),
}
MUTANTS.update(SA139R2_MUTANTS)
# laterals139 / periods139 (read 1 of the rebind classes, fixed): the driver's check_rebind139 and its helpers (the
# validation read through check_packing's evidence_block, the rebind manifest's pairs, each member's pair, template, cmd,
# code and roots, periods' anchor), the generator's class_validation, rebind_inputs, repoint and builders, the hook's
# per-member tables, the checker's debug names and the plan. Left out as equivalent: evidence_block's top-level count
# above one (each top-level header begins a line, so the line-anchored count already refuses two), argv_templates'
# --x=v branch (no 135 argv spells a re-pointed option so; the template pin would refuse a re-spelled one anyway), U-B
# lane 0's verify and output tests (steps.json is pinned by sha256), and the 135 child's pin test (run_unfold builds
# the child from that same receipt)
RB139_MUTANTS = {
    "RB139-chk-off": ('    if cls in REBIND139:\n        check_rebind139(table, cls, wrapper)', '    if False:\n        check_rebind139(table, cls, wrapper)', D),
    "RB139-chk-producer-any": ('    if table.get("producer_commit") != want["producer"]:', '    if False:', D),
    "RB139-chk-roster-any": ('    if obj(table.get("roster")).get("path") != want["roster"] or \\\n', '    if False or \\\n', D),
    "RB139-chk-manifest-any": ('            obj(table.get("input_manifest")).get("path") != REBIND139_INPUTS:', '            False:', D),
    "RB139-chk-vals-any": ('    if list(vals) != [want["validation"]]:', '    if False:', D),
    "RB139-chk-fetch-path-any": ('    if not want["fetch"].fullmatch(fetch) or not HEX64.fullmatch(fsha) or \\\n', '    if not HEX64.fullmatch(fsha) or \\\n', D),
    "RB139-chk-fetch-pin-any": ('            (want["fetch_sha256"] is not None and fsha != want["fetch_sha256"]):', '            False:', D),
    "RB139-chk-done-path-any": ('    if v.get("done") != want["done"]:', '    if False:', D),
    "RB139-chk-done-sha-any": ('    if hashlib.sha256(marker).hexdigest() != v.get("sha256"):\n        raise Refused(f"the {cls} validation is not the done marker', '    if False:\n        raise Refused(f"the {cls} validation is not the done marker', D),
    "RB139-chk-rc-any": ('        raise Refused(f"the {cls} validation\'s fetch {fetch} does not end', '        pass  # raise Refused(f"the {cls} validation\'s fetch {fetch} does not end', D),
    "RB139-chk-fetcherror-any": ('            re.search(rb"(?m)^FETCH-ERROR", raw):\n        raise Refused(f"the {cls} validation', '            False:\n        raise Refused(f"the {cls} validation', D),
    "RB139-chk-executed-any": ('    if v.get("executed") != executed or not REF_CODE_REQUIRED <= set(ref_code) or \\\n', '    if not REF_CODE_REQUIRED <= set(ref_code) or \\\n', D),
    "RB139-chk-refcode-empty-ok": ('    if v.get("executed") != executed or not REF_CODE_REQUIRED <= set(ref_code) or \\\n', '    if v.get("executed") != executed or not ref_code or \\\n', D),
    "RB139-chk-refcode-digest-any": ('any(by_base.get(k) != d for k, d in ref_code.items()):\n        raise Refused(f"the {cls} validation\'s executed', 'False:\n        raise Refused(f"the {cls} validation\'s executed', D),
    "RB139-rv-wrapper-any": ('              "wrapper": obj(run).get("wrapper_code_sha256") == wrap}', '              "wrapper": True}', D),
    "RB139-rv-class-any": ('              "class": obj(run).get("data_classes") == [want["data_class"]],', '              "class": True,', D),
    "RB139-rv-done-binds-any": ('              and obj(obj(done).get("products")).get("run.json") == hashlib.sha256(run_b).hexdigest(),\n              "verdict": obj(run)', ',\n              "verdict": obj(run)', D),
    "RB139-rv-mode-any": ('"mode": obj(run).get("mode") == "reproduction",', '"mode": True,', D),
    "RB139-pairs-inputs139-off": ('    committed(wrapper, REBIND139_INPUTS139, "inputs-139.json (unchanged by the rebind manifest)")', '    pass', D),
    "RB139-pairs-table-unpinned": ('    stage1 = json.loads(committed(wrapper, REBIND139_STAGE1, "laterals139 stage 1\'s table"))', '    stage1 = json.loads((wrapper / REBIND139_STAGE1["path"]).read_bytes())', D),
    "RB139-pairs-definition-any": ('            doc.get("definition") != "139" or not isinstance(entries, list)', '            not isinstance(entries, list)', D),
    "RB139-pairs-pw-any": ('    if len(pws) != 1:\n        raise Refused(f"the rebind manifest names', '    if not pws:\n        raise Refused(f"the rebind manifest names', D),
    "RB139-pairs-pin-any": ('                obj(by_name.get(npz)).get("sha256") != ep["patched"]["sha256"] or bkg not in by_name:', '                npz not in by_name or bkg not in by_name:', D),
    "RB139-pairs-receipt-any": ('        if e["sha256"].encode() not in regular_bytes(wrapper, e["receipt"]):', '        if False:', D),
    "RB139-mem-pair-any": ('        if got != (npz[0], npz[1], bkg[0], bkg[1], "$OUT/product") or m.get("reads") != dict(sorted((npz, bkg))):', '        if m.get("reads") != dict(sorted((npz, bkg))):', D),
    "RB139-mem-reads-any": ('        if got != (npz[0], npz[1], bkg[0], bkg[1], "$OUT/product") or m.get("reads") != dict(sorted((npz, bkg))):', '        if got != (npz[0], npz[1], bkg[0], bkg[1], "$OUT/product"):', D),
    "RB139-roots-any": ('    if table.get("input_roots") != roots:', '    if False:', D),
    "RB139-cmd-any": ('        if m["cmd"] != rebind_member_cmd(cls, m["name"], table, v, roots) or m.get("code_sha256") != executed:', '        if m.get("code_sha256") != executed:', D),
    "RB139-code-any": ('        if m["cmd"] != rebind_member_cmd(cls, m["name"], table, v, roots) or m.get("code_sha256") != executed:', '        if m["cmd"] != rebind_member_cmd(cls, m["name"], table, v, roots):', D),
    "RB139-template-any": ('    if argv_templates(argvs) != want["argv_template_sha256"]:', '    if False:', D),
    "RB139-anchor-off": ('        argvs.update(check_rebind_anchor(table, executed, wrapper))', '        pass', D),
    "RB139-anchor-ref-any": ('            (a.get("reference"), a.get("reference_sha256")) != a_spec["reference"] or a.get("code_sha256") != executed:', '            a.get("code_sha256") != executed:', D),
    "RB139-anchor-cmd-any": ('    if a.get("cmd") != want_cmd:', '    if False:', D),
    "RB139-debug-steps-names": ('    return {t["member"] for t in table_specs(table, cls) if want & set(spec_members(t))}', '    return {n for t in table_specs(table, cls) for n in spec_members(t) if n in want}', D),
    "RB139-spec-anchor-pins-required": ('"n_anchors": 1, "anchor_read_pins": False,', '"n_anchors": 1, "anchor_read_pins": True,', D),
    "RB139-spec-lat-validation-shape": ('"job_tag": "l39", "validations": ("laterals",),', '"job_tag": "l39", "validations": ("periodP",),', D),
    "RB139-ev-line-count-ge1": ('    if len(re.findall(rb"(?m)^" + key, raw)) != 1:', '    if len(re.findall(rb"(?m)^" + key, raw)) < 1:', CK),
    "RB139-ev-line-anchor-dropped": ('    if len(re.findall(rb"(?m)^" + key, raw)) != 1:', '    if len(re.findall(key, raw)) != 1:', CK),
    "RB139-ev-top-none-ok": ('    if len(top) != 1:\n        raise Unreadable', '    if len(top) > 1:\n        raise Unreadable', CK),
    "RB139-ev-sha-any": (' or hashlib.sha256(body).hexdigest() != m[2].decode():\n                raise Unreadable', ':\n                raise Unreadable', CK),
    "RB139-ev-manifest-any": ('    if rows != [(hashlib.sha256(top[0]).hexdigest(), str(len(top[0])))]:', '    if False:', CK),
    "RB139-ev-manifest-dup-ok": ('    if rows != [(hashlib.sha256(top[0]).hexdigest(), str(len(top[0])))]:', '    if rows[:1] != [(hashlib.sha256(top[0]).hexdigest(), str(len(top[0])))]:', CK),
    "RB139-ev-manifest-first": ('    for line in raw[heads[-1]:].split(b"\\n"):', '    for line in raw[heads[0]:].split(b"\\n"):', CK),
    "RB139-gen-cv-fetch-sha-any": ('    if hashlib.sha256(raw).hexdigest() != fetch_sha:\n        raise Refused(f"{fetch} is not {fetch_sha}")', '    if False:\n        raise Refused(f"{fetch} is not {fetch_sha}")', MT),
    "RB139-gen-cv-rc-any": ('        raise Refused(f"{fetch} does not end [end=... rc=0], or prints a FETCH-ERROR")', '        pass', MT),
    "RB139-gen-cv-evidence-weak": ('        done_b, run_b = (cp.evidence_block(raw, f"{vdir}/{n}", pw) for n in ("ensemble_data.done", "run.json"))', '        done_b, run_b = (fetch_blocks(raw, fetch)[f"{vdir}/{n}"] for n in ("ensemble_data.done", "run.json"))', MT),
    "RB139-gen-cv-done-binds-any": ('              and obj(obj(done).get("products")).get("run.json") == hashlib.sha256(run_b).hexdigest(),', ',', MT),
    "RB139-gen-cv-class-any": ('"class": run.get("data_classes") == [klass],', '"class": True,', MT),
    "RB139-gen-cv-wrapper-any": ('              "wrapper": run.get("wrapper_code_sha256") == wrapper}', '              "wrapper": True}', MT),
    "RB139-gen-cv-definition-any": ('"definition": run.get("definition") == "135",\n              "writer": run.get("writer") == "s5p_numerics", "class"', '"definition": True,\n              "writer": run.get("writer") == "s5p_numerics", "class"', MT),
    "RB139-gen-cv-refcode-any": ('    if not REF_CODE_REQUIRED <= set(ref_code) or any(by_name.get(k) != v for k, v in ref_code.items()):', '    if False:', MT),
    "RB139-gen-cv-executed-any": ('        if hashlib.sha256(mpt.show(repo, producer, path, binary=True)).hexdigest() != digest:\n            raise Refused(f"the {klass} validation', '        if False:\n            raise Refused(f"the {klass} validation', MT),
    "RB139-gen-repoint-extra-ok": ('    if not changed <= keep or len(out) != len(argv):', '    if len(out) != len(argv):', MT),
    "RB139-gen-repoint-out-kept": ('                        ("--expect-bkg-sha256", bkg[1]), ("--out", "$OUT/product")):', '                        ("--expect-bkg-sha256", bkg[1])):', MT),
    "RB139-gen-rb-pin-any": ('        if obj(by_name.get(npz)).get("sha256") != ep["patched"]["sha256"] or bkg not in by_name:', '        if npz not in by_name or bkg not in by_name:', MT),
    "RB139-gen-rb-receipt-any": ('        if e["sha256"].encode() not in mpt.show(repo, commit, e["receipt"], binary=True):\n            raise Refused(f"{RB_INPUTS}: the receipt', '        if False:\n            raise Refused(f"{RB_INPUTS}: the receipt', MT),
    "RB139-gen-rb-table-pin-any": ('    if hashlib.sha256(table_raw).hexdigest() != RB_TABLE_SHA:\n        raise Refused(f"{RB_TABLE}', '    if False:\n        raise Refused(f"{RB_TABLE}', MT),
    "RB139-gen-lat-producer-any": ('    if producer != LAT139_PRODUCER:', '    if False:', MT),
    "RB139-gen-per-producer-any": ('    if producer != PER139_PRODUCER:', '    if False:', MT),
    "RB139-gen-per-vf-path-any": ('    if vf is None or not PER_VAL_FETCH.fullmatch(vf[1]):', '    if vf is None:', MT),
    "RB139-gen-lat-tag-any": (' or mpt.option(argv, "--tag") != f"lat_{E}" or pairs_of(argv, name) != "-:-":', ' or pairs_of(argv, name) != "-:-":', MT),
    "RB139-cm-per-member-tables-dropped": ('PER_MEMBER_TABLES = ("cresp139", "laterals139", "periods139", "periods139r")', 'PER_MEMBER_TABLES = ("cresp139", "laterals139")', CM),
    "RB139-ck-p39-debug-dropped": ('               "p39": {"5b_PA_b-_j-", "5b_PB_b2001_j-", "5b_PC_b3010_j-"},', '               "p39": {"5b_PA_b-_j-", "5b_PB_b2001_j-"},', CK),
    # read 2 of the rebind classes (the delta read): producer_argv/read_pins, safe reads, packing table steps
    "RB139-mem-producer-argv-any": ('        if m.get("producer_argv") != argv or m.get("read_pins"):', '        if m.get("read_pins"):', D),
    "RB139-mem-read-pins-ok": ('        if m.get("producer_argv") != argv or m.get("read_pins"):', '        if m.get("producer_argv") != argv:', D),
    "RB139-anchor-producer-argv-any": ('    if a.get("producer_argv") != argv or a.get("read_pins"):', '    if a.get("read_pins"):', D),
    "RB139-anchor-read-pins-ok": ('    if a.get("producer_argv") != argv or a.get("read_pins"):', '    if a.get("producer_argv") != argv:', D),
    "RB139-regular-symlink-ok": ('        if cur.is_symlink():\n            raise ValueError(f"{rel} has a symlink', '        if False:\n            raise ValueError(f"{rel} has a symlink', D),
    "RB139-regular-file-ok": ('    if not cur.is_file():\n        raise ValueError(f"{rel} is not a regular file")', '    if not cur.exists():\n        raise ValueError(f"{rel} is not a regular file")', D),
    "RB139-pairs-unique-keys-off": ('    doc = json.loads(raw, object_pairs_hook=unique_pairs)', '    doc = json.loads(raw)', D),
    "RB139-pairs-errors-escape": ('        return _rebind_pairs(wrapper)\n    except (OSError, ValueError) as exc:', '        return _rebind_pairs(wrapper)\n    except OSError as exc:', D),
    "RB139-ck-table-steps-l39-dropped": ('TABLE_STEPS: dict = {"l39": {"debug": 2}, ', 'TABLE_STEPS: dict = {', CK),
    "RB139-ck-table-steps-p39-first-dropped": ('"p39": {"debug": 3, "first": 4}, ', '"p39": {"debug": 3}, ', CK),
    "RB139-gen-cv-valueerror-escapes": ('    except (cp.Unreadable, ValueError) as exc:       # read 2', '    except cp.Unreadable as exc:       # read 2', MT),
    "RB139-plan-lat-throttle-4": ('"laterals139": {\n   "array_max_concurrent": 3,', '"laterals139": {\n   "array_max_concurrent": 4,', "plan.json"),
}
MUTANTS.update(RB139_MUTANTS)
#: the laterals139 landing (2026-12-17): the class leaves PENDING once its table, built from stage 1's committed fetch,
#: is in tables/; each mutant undoes one landing fact
L139_MUTANTS = {
    "L139-pending-back": ('PENDING_TABLES = ()', 'PENDING_TABLES = ("laterals139",)', D),
    "L139-fill-pending-back": ('PENDING = ()', 'PENDING = ("laterals139",)', FILL),
    "L139-sums-row-dropped": ("d1ca64f3e7e7caffc2fdcf9e4b114ecde0f19f5778dee87cf425e578429eed69  arrays-a-laterals139.json\n", "", "tables/SHA256SUMS"),
    "L139-n-members-changed": ('"laterals139": {"n_members": 10,', '"laterals139": {"n_members": 11,', D),
    "L139-debug-member-dropped": ('"laterals139": ("lat_Muon_Energy_MINOS_1_b-_j-", "lat_BeamAngleX_1_b-_j-"),', '"laterals139": ("lat_Muon_Energy_MINOS_1_b-_j-",),', D),
}
MUTANTS.update(L139_MUTANTS)
#: the periods139 landing (2026-12-18): the class leaves PENDING once its table, built with P's committed p-only fetch as
#: its validation, is in tables/; each mutant undoes one landing fact
P139_MUTANTS = {
    "P139-pending-back": ('PENDING_TABLES = ()', 'PENDING_TABLES = ("periods139",)', D),
    "P139-fill-pending-back": ('PENDING = ()', 'PENDING = ("periods139",)', FILL),
    "P139-sums-row-dropped": ("d11ecd0035251c0322fefffd2bfc1847544fb8d000f28de43a3469101cc17a74  arrays-a-periods139.json\n", "", "tables/SHA256SUMS"),
    "P139-n-members-changed": ('"periods139": {"n_members": 33,', '"periods139": {"n_members": 34,', D),
    "P139-debug-member-dropped": ('"periods139": ("5b_PA_b-_j-", "5b_PB_b2001_j-", "5b_PC_b3010_j-"),', '"periods139": ("5b_PA_b-_j-", "5b_PB_b2001_j-"),', D),
}
MUTANTS.update(P139_MUTANTS)
#: the seeds139 landing (2026-12-19): the class leaves PENDING once its table, built with the committed read-only
#: re-fetch of the seeds135 production PW (fetch-20261219T185937Z, at main 744d1fd7) as its validation, is in tables/;
#: each mutant undoes one landing fact (with SD139-pending-back and SD139-fill-pending-back above)
SD139L_MUTANTS = {
    "SD139L-sums-row-dropped": ("7ef52e5a53d806cb56ed9b43dc743136463921b98a96494c2465c20d2f935c98  arrays-a-seeds139.json\n", "", "tables/SHA256SUMS"),
    "SD139L-n-members-changed": ('"seeds139": {"writer": "s5p_numerics", "n_members": 80,', '"seeds139": {"writer": "s5p_numerics", "n_members": 81,', D),
    "SD139L-debug-member-dropped": ('"seeds139": ("S1seed45_b1_j101", "S1seed48_b11_j111", "S1seed51_b10_j110", "S1seed54_b20_j120")}', '"seeds139": ("S1seed45_b1_j101", "S1seed48_b11_j111", "S1seed51_b10_j110")}', D),
}
MUTANTS.update(SD139L_MUTANTS)
#: the setA139 landing (2026-12-22): the class leaves PENDING once its table, built with the setA fix validation's
#: committed production fetch (fetch-20261222T052153Z) as its validation, is in tables/; each mutant undoes one landing
#: fact (with SA139-pending-back and SA139-fill-pending-back above)
SA139L_MUTANTS = {
    "SA139L-sums-row-dropped": ("560eba115a7230d15d333d5441a6415f75d859c359cd5a314dd9b6c04d37fbb2  arrays-a-setA139.json\n", "", "tables/SHA256SUMS"),
    "SA139L-n-members-changed": ('"setA139": {"n_members": 50,', '"setA139": {"n_members": 51,', D),
}
MUTANTS.update(SA139L_MUTANTS)
#: the three batches' landing (2026-12-22), built at main fc2064ca with setA139's own validation fetch
B139L_MUTANTS = {
    "B139L-pending-back": ('PENDING_TABLES = ()', 'PENDING_TABLES = ("setA139b2",)', D),
    "B139L-fill-pending-back": ('PENDING = ()', 'PENDING = ("setA139b2",)', FILL),
    "B139L-b2-sums-row-dropped": ("32fb996a69739c89f1b4786d0ef57a372fb41027d084b3cadeaf5499b5bbe05c  arrays-a-setA139b2.json\n", "", "tables/SHA256SUMS"),
    "B139L-b3-sums-row-dropped": ("b93149fcdf0b48fddd8faf7304edc0cfcdae8e72f493e13891d096eae3259d41  arrays-a-setA139b3.json\n", "", "tables/SHA256SUMS"),
    "B139L-b4-sums-row-dropped": ("f0a429cec2dc040f54b9d6ba36ad0a59f5685534a1f198b957b4c1eabb456d80  arrays-a-setA139b4.json\n", "", "tables/SHA256SUMS"),
}
MUTANTS.update(B139L_MUTANTS)
#: periods139r's landing (2026-12-22), built with periodsfix's production fetch
P139RL_MUTANTS = {
    "P139RL-pending-back": ('PENDING_TABLES = ()', 'PENDING_TABLES = ("periods139r",)', D),
    "P139RL-fill-pending-back": ('PENDING = ()', 'PENDING = ("periods139r",)', FILL),
    "P139RL-sums-row-dropped": ("73f5119af093ef8766f3731e3c05e7c0e40dd38484f10d69ed645ea76e8b1a93  arrays-a-periods139r.json\n", "", "tables/SHA256SUMS"),
}
MUTANTS.update(P139RL_MUTANTS)

#: seeds139 (2026-12-18; DIR-RULING-SEEDS135-RUN-1218, DIR-RULING-SEEDS135-FETCH-B-1218): the class, its driver check
#: (check_seeds139), the seeds validation analog (seeds_validation) and the fetch's seeds member-record dump
SD139_MUTANTS = {
    "SD139-pending-back": ('PENDING_TABLES = ()', 'PENDING_TABLES = ("seeds139",)', D),
    "SD139-fill-pending-back": ('PENDING = ()', 'PENDING = ("seeds139",)', FILL),
    "SD139-chk-dispatch-dropped": ('    if cls == "seeds139":\n        check_seeds139(table, members, wrapper)\n', '', D),
    "SD139-chk-fix-any": ('    if SA139_FIX != (fix.get("path"), fix.get("sha256")):', '    if False:', D),
    "SD139-chk-roster-any": ('    if obj(table.get("roster")).get("path") != SD139_ROSTER or', '    if False or', D),
    "SD139-chk-roots-any": ('    if SA139_ROOTS != table.get("input_roots"):', '    if False:', D),
    "SD139-chk-validation-any-member": (r'r"S1seed45_b1_j101/ensemble_data\.done")', r'r"[A-Za-z0-9_]+/ensemble_data\.done")', D),
    "SD139-chk-fetch-path-any": ('    if not (SA139_FETCH.fullmatch(fetch) and HEX64.fullmatch(str(obj(v).get("fetch_sha256")))):',
                                 '    if not HEX64.fullmatch(str(obj(v).get("fetch_sha256"))):', D),
    "SD139-chk-pw-any": ('    if not m or v["done"] != f"{m[1]}/main/task-0/S1seed45_b1_j101/ensemble_data.done" or marker is None',
                         '    if not m or marker is None', D),
    "SD139-chk-marker-any": (' \\\n            or v.get("sha256") != hashlib.sha256(marker).hexdigest():', ':', D),
    "SD139-chk-names-any": ('    if [m.get("name") for m in members] != SD139_NAMES:', '    if len(members) != len(SD139_NAMES):', D),
    "SD139-chk-pairs-any": ('        if [f"--pairs={b}:{100 + b}"] != [t for t in argv if str(t).startswith("--pairs")]:', '        if False:', D),
    "SD139-chk-template-any": ('!= SD139_ARGV_TEMPLATES[seed]:', 'not in SD139_ARGV_TEMPLATES.values():', D),
    "SD139-chk-reads-any": ('        if sorted(SA139_READS) != sorted(m.get("reads", {})) or \\\n', '        if False and \\\n', D),
    "SD139-chk-code-any": ('        if want_code != m.get("code_sha256"):', '        if False:', D),
    "SD139-chk-make-table-any": ('    if not isinstance(tcmd, list) or 1 != tcmd.count("--make-table") or', '    if not isinstance(tcmd, list) or', D),
    "SD139-chk-table-step-any": ('    if table.get("table") != SD139_TABLE_STEP:', '    if False:', D),
    "SD139-gen-deploy-plan-any": ('    if hashlib.sha256(praw).hexdigest() != plan.get("sha256"):', '    if False:', CK),
    "SD139-gen-deploy-table-any": ('    if hashlib.sha256(show(deploy, f"{PKG_REL}/tables/arrays-a-seeds.json")).hexdigest() != table_sha:', '    if False:', CK),
    "SD139-gen-rehash-any": ('    if rehash != guard["pins"] or len(rehash) != 11:', '    if False:', MT),
    "SD139-gen-wrapper-any": ('"wrapper": dep_w == run.get("wrapper_code_sha256")}', '"wrapper": True}', MT),
    "SD139-gen-task-argv-any": ('"task argv": targv is not None and run.get("task_argv") == targv,', '"task argv": True,', MT),
    "SD139-gate-pw-any": ('    if not SEEDS_PW_RE.fullmatch(pw):', '    if not pw:', CK),
    "SD139-gate-complete-dropped": ('    fetch_complete(raw, end, blocks)\n    if "ENS-DEBUG-PW.json" in blocks:', '    if "ENS-DEBUG-PW.json" in blocks:', CK),
    "SD139-gate-complete-rows-any": ('    bad = sorted(p for p, b in blocks.items() if rows.get(p) != (hashlib.sha256(b).hexdigest(), len(b)))', '    bad = []', CK),
    "SD139-gate-complete-footer-any": ('    if len(lines) < 2 or not FOOTER.fullmatch(lines[-1]):', '    if len(lines) < 2:', CK),
    "SD139-gate-debug-marker-any": ('    if "ENS-DEBUG-PW.json" in blocks:', '    if False:', CK),
    "SD139-gate-elements-any": ('    if got != expect:', '    if not got:', CK),
    "SD139-gate-preflight-any": ('    if not (pf.get("pass") == "preflight" and pf.get("pass_all") is True and pf.get("table") == tref', '    if not (pf.get("pass") == "preflight" and pf.get("table") == tref', CK),
    "SD139-gate-first-any": ('    if not (first.get("pass_all") is True and first.get("table") == tref', '    if not (first.get("table") == tref', CK),
    "SD139-gate-pref-any": ('and rec.get("preflight") == pref and rec.get("kinematics_table") == kin', 'and rec.get("kinematics_table") == kin', CK),
    "SD139-gate-kin-any": ('and rec.get("preflight") == pref and rec.get("kinematics_table") == kin', 'and rec.get("preflight") == pref', CK),
    "SD139-gate-job-any": ('\n                and re.fullmatch(r"[0-9]+", str(rec.get("slurm_job"))) and ', '\n                and ', CK),
    "SD139-gate-producer-any": (' and rec.get("producer_commit") == producer\n', '\n', CK),
    "SD139-gate-pass-all-any": ('and rec.get("deploy_commit") == deploy and rec.get("pass_all") is True', 'and rec.get("deploy_commit") == deploy', CK),
    "SD139-gate-attempts-any": ('        if not isinstance(att, dict) or sorted(att) != sorted(want):', '        if not isinstance(att, dict):', CK),
    "SD139-gate-row-any": ('            if not (row.get("rc") == 0 and row.get("verdict") == "PASS" and chk.get("pass") is True', '            if not (row.get("rc") == 0 and chk.get("pass") is True', CK),
    "SD139-gate-crepeat-any": ('        if not (cr.get("pass") is True and one.get("pass") is True', '        if not (one.get("pass") is True', CK),
    "SD139-gate-crepeat-node-any": ('\n                and n_main != n_rep and one.get("steps")', ' and one.get("steps")', CK),
    "SD139-gate-crepeat-jobs-any": (' and one.get("jobs") == [jobs[("main", t)], jobs[("repeat", t)]]', '', CK),
    "SD139-gate-bitwise-empty": ('        if not cols or not unis or len(cols)', '        if len(cols)', CK),
    "SD139-gate-bitwise-digest-any": (' and sums[w].get(r) == v[0] for r, v in bw.items()):', ' for r, v in bw.items()):', CK),
    "SD139-gate-done-verdict-any": ('done.get("schema") == "ensemble-data/1" and done.get("verdict") == "PASS"', 'done.get("schema") == "ensemble-data/1"', CK),
    "SD139-gate-records-optional": ('    if missing:\n        raise GateRefused(f"the fetch has no {missing[0]}', '    if False:\n        raise GateRefused(f"the fetch has no {missing[0]}', CK),
    "SD139-gate-chk-verdict": ('checks = {"verdict": run.get("verdict") == "PASS",', 'checks = {"verdict": True,', CK),
    "SD139-gate-chk-definition": ('"definition": run.get("definition") == "135",', '"definition": True,', CK),
    "SD139-gate-chk-class": ('"class": run.get("data_classes") == [klass],', '"class": True,', CK),
    # KI 155 (BLOCKERS.tsv:14; read-seeds139-1 findings 4 and 6): setA_validation on check_packing's member_chain,
    # the deploy's wrapper digests, the 11-file producer rehash. Retired (their checks moved into member_chain,
    # whose SD139-gate mutants run test_setA139 Builder as well, FILE_TESTS[CK]): SA139-gen-chk-done,
    # -chk-done-run-any, -chk-verdict, -chk-mode, -chk-cbind, -chk-kind, -chk-argv, -chk-argv-none-ok,
    # -chk-definition, -chk-writer, -chk-class, -chain-sums-sha-any, -chain-products-any, -chain-sums-name-any,
    # -argv-table-any, -chk-node, -chk-table, -chk-wrapper (now KI155-wrapper-run-commit)
    "KI155-chain-class-seeds": ('                                      klass=val["ensemble"])', '                                      klass="C_seed")', MT),
    "KI155-chain-refusal-swallowed": ('    except cp.GateRefused as exc:\n        raise Refused(f"{fetch}: {exc}") from None\n    # the seeds\' rule', '    except cp.GateRefused as exc:\n        run, listed = {}, {}\n    # the seeds\' rule', MT),
    "KI155-slurm-job-any": ('                and re.fullmatch(r"[0-9]+", str(rec.get("slurm_job")))):\n            raise Refused(f"{fetch}: {k}/task-0/arrays-run.json', '                and True):\n            raise Refused(f"{fetch}: {k}/task-0/arrays-run.json', MT),
    "KI155-wrapper-deploy-any": ('    if dep_w != fixval_digests(repo, commit) or "fixval/ens_data_fix.py" not in dep_w or route(deploy) != route(commit):', '    if "fixval/ens_data_fix.py" not in dep_w:', MT),
    "KI155-ensdatafix-any": ('    if dep_w != fixval_digests(repo, commit) or "fixval/ens_data_fix.py" not in dep_w or route(deploy) != route(commit):', '    if dep_w != fixval_digests(repo, commit) or route(deploy) != route(commit):', MT),
    "KI155-wrapper-run-commit": ('"wrapper": run.get("wrapper_code_sha256") == dep_w}', '"wrapper": True}', MT),
    "KI155-rehash-any": ('    if rehash != g["pins"] or len(rehash) != 11:', '    if False:', MT),
    # the outside review of #2521 (xreview-PR2521-setA-20261222T010526Z): one per finding, D1-D8
    "XR2521-D1-files-any": ('    if set(bitwise) != want_bw or not all(', '    if not bitwise or not all(', MT),
    "XR2521-D1-hex-any": (' and isinstance(v[0], str) and HEX64_RE.fullmatch(v[0]) and v[0] == v[1]\n            and listed', ' and v[0] == v[1]\n            and listed', MT),
    "XR2521-D1-product-any": ('    if list(prods) != [want_prod] or obj(prods[want_prod]).get("pass") is not True:', '    if False:', MT),
    "XR2521-D1-product-extra-ok": ('    if list(prods) != [want_prod] or obj(prods[want_prod])', '    if want_prod not in prods or obj(prods[want_prod])', MT),
    "XR2521-D2-manifest-any": ('        cp.fetch_complete(raw, man or len(raw), blocks)\n', '        pass\n', MT),
    "XR2521-D3-node-any": ('                or not (isinstance(row.get("node"), str) and row["node"]):', '                or not row.get("node"):', MT),
    "XR2521-D4-attempts-crash": ('        if list(obj(att)) != [vm]', '        if list(att or {}) != [vm]', MT),
    "XR2521-D5-py-spelling": ('if k.endswith(".py")} if isinstance(d, dict) else {}  # noqa: E731', 'if re.fullmatch(r"[a-zA-Z0-9_]+\\.py", k)} if isinstance(d, dict) else {}  # noqa: E731', MT),
    "XR2521-D6-deploy-is-commit": ('    dep_w = fixval_digests(repo, deploy)\n    if dep_w !=', '    dep_w = fixval_digests(repo, commit)\n    if dep_w !=', MT),
    "XR2521-D6-seeds139-deploy-is-commit": ('    dep_w = fixval_digests(repo, deploy)\n    if "fixval', '    dep_w = fixval_digests(repo, commit)\n    if "fixval', MT),
    "XR2521-D7-rehash-stage1-only": ('    rehash = {rel: hashlib.sha256(mpt.show(repo, producer, rel, binary=True)).hexdigest() for rel in g["pins"]}', '    rehash = {**g["pins"], SA139_STAGE1: hashlib.sha256(mpt.show(repo, producer, SA139_STAGE1, binary=True)).hexdigest()}', MT),
    "XR2521-D8-job-main-only": ('                and re.fullmatch(r"[0-9]+", str(rec.get("slurm_job")))):\n            raise Refused(f"{fetch}: {k}/task-0/arrays-run.json', '                and (k != "main" or re.fullmatch(r"[0-9]+", str(rec.get("slurm_job"))))):\n            raise Refused(f"{fetch}: {k}/task-0/arrays-run.json', MT),
    "SD139-gate-chk-stem": ('"stem": run.get("stem") == name,', '"stem": True,', CK),
    "SD139-gate-chk-controls": ('\n              and all(isinstance(c, dict) and c.get("pass") is True for c in controls.values()),', ',', CK),
    "SD139-gate-chk-cbind": ('"C-BIND": cbind.get("kind") == "fix-validation" and fix.get("sha256") == fix_sha,', '"C-BIND": True,', CK),
    "SD139-gate-chk-argv": ('"argv": comp.get("argv_sha256") == argv_sha and run.get("task_argv_sha256") == argv_sha,', '"argv": True,', CK),
    "SD139-gate-chk-node": ('"node": run.get("node") == node,', '"node": True,', CK),
    "SD139-gate-chk-table-sha": (' and run.get("table_sha256") == kin["sha256"]}', '}', CK),
    "SD139-chk-gate-dropped": ('        gate = cp.seeds_class_gate(', '        gate = {"pw": m[1]} or cp.seeds_class_gate(', D),
    "SD139-chk-exact-cmd-any": ('        if mem.get("cmd") != want_cmd:', '        if False:', D),
    "SD139-chk-producer-any": ('    if table.get("producer_commit") != seeds.get("producer_commit"):', '    if False:', D),
    "SD139-gen-fetch-optional": ('    if not validation_fetch:\n        raise Refused("seeds139 needs', '    if False:\n        raise Refused("seeds139 needs', MT),
    "SD139-gen-code-empty": ('"validation": "seeds", "reads": reads, "code_sha256": val["executed"],', '"validation": "seeds", "reads": reads, "code_sha256": {},', MT),
    "SD139-gen-validation-other": ('"validation": "seeds", "reads": reads,', '"validation": "setA", "reads": reads,', MT),
    "SD139-gen-roster-def-135": ('rows.append(("139", SD139["ensemble"], writer, name, asha))', 'rows.append(("135", SD139["ensemble"], writer, name, asha))', MT),
    # read 2 of the seeds139 package: each finding's checks, each killed by its own STOP test (names file)
    "SD139-gate-width-any": ('    if per != SEEDS_PER or len(names) != SEEDS_N:', '    if False:', CK),
    "SD139-deploy-width-any": ('    if not isinstance(seeds, dict) or seeds.get("members_per_task") != SEEDS_PER:', '    if not isinstance(seeds, dict):', CK),
    "SD139-gate-stray-any": ('    if stray:\n', '    if False:\n', CK),
    "SD139-gate-pf-class-any": (' and pf.get("class") == "seeds" and pf.get("producer_commit")', ' and pf.get("producer_commit")', CK),
    "SD139-gate-pf-deploy-any": (' and pf.get("deploy_commit") == deploy\n', '\n', CK),
    "SD139-gate-first-identity-any": ('            and first.get("class") == "seeds" and first.get("producer_commit") == producer\n', '', CK),
    "SD139-gate-first-job-any": (' and re.fullmatch(r"[0-9]+", str(first.get("slurm_job")))', '', CK),
    "SD139-gate-tstep-rc-any": ('    if not (ts.get("rc") == 0 and ts.get("path") == kin["path"]):', '    if not (ts.get("path") == kin["path"]):', CK),
    "SD139-gate-tstep-path-any": ('    if not (ts.get("rc") == 0 and ts.get("path") == kin["path"]):', '    if not (ts.get("rc") == 0):', CK),
    "SD139-gate-arrays-any": ('    if len(arrays.get("main", ())) != 1 or len(arrays.get("repeat", ())) != 1 or arrays["main"] == arrays["repeat"] \\\n            or len(set(every)) != len(every):', '    if len(set(every)) != len(every):', CK),
    "SD139-gate-own-job-any": (' \\\n            or len(set(every)) != len(every):', ':', CK),
    "SD139-gate-array-job-num-any": (' and re.fullmatch(r"[0-9]+", str(rec.get("array_job")))', '', CK),
    "SD139-gate-member-job-any": ('"job": run.get("slurm_job") == job,', '"job": True,', CK),
    "SD139-gate-sums-exact-any": ('    if sorted(s) != sorted([f"product/{name}.npz",', '    if False and sorted(s) != sorted([f"product/{name}.npz",', CK),
    "SD139-gate-controls-req-any": ('"controls": all(c in controls for c in SEEDS_CONTROLS)\n', '"controls": True\n', CK),
    "SD139-gate-same-any": ('    if odd:\n', '    if False:\n', CK),
    "SD139-gate-rep-products-any": ('        if list(prods) != [f"product/{w}.npz"] or not', '        if False and not', CK),
    "SD139-gate-rep-products-pass-any": (' and prods[f"product/{w}.npz"].get("pass") is True):', '):', CK),
    "SD139-fc-tail-any": ('    if not lines[0].startswith(MANIFEST_HEAD):', '    lines = lines[max(i for i, l in enumerate(lines) if l.startswith(MANIFEST_HEAD)):]\n    if not lines[0].startswith(MANIFEST_HEAD):', CK),
    "SD139-fc-dup-any": ('        if path in rows:\n', '        if False:\n', CK),
    "SD139-fc-size-any": ('        rows[path] = (m[1].decode(), int(m[2]))', '        rows[path] = (m[1].decode(), len(blocks.get(path, b"")))', CK),
    "SD139-fc-debug-row-any": ('    if "ENS-DEBUG-PW.json" in rows:', '    if False:', CK),
    "SD139-fc-short-any": ('    if len(lines) < 2 or not FOOTER.fullmatch(lines[-1]):', '    if not FOOTER.fullmatch(lines[-1]):', CK),
    "SD139-gen-roster-order-any": ('\n            or names != SD139_STEMS):', '):', MT),
    "SD139-gen-deploy-check-dropped": ('        cp.seeds_deploy_check(show_deploy, deploy, g["plan"], tsha)', '        pass', MT),
    "SD139-gen-wrapper-deploy-any": ('    if "fixval/ens_data_fix.py" not in dep_w or dep_w != fixval_digests(repo, commit):', '    if "fixval/ens_data_fix.py" not in dep_w:', MT),
    "SD139-gen-ensdatafix-any": ('    if "fixval/ens_data_fix.py" not in dep_w or dep_w != fixval_digests(repo, commit):', '    if dep_w != fixval_digests(repo, commit):', MT),
    "SD139-gen-reference-any": ('    if wrong:\n        raise Refused(f"{fetch}: {wrong[0]}', '    if False:\n        raise Refused(f"{fetch}: {wrong[0]}', MT),
    "SD139-chk-deploy-dropped": ('        cp.seeds_deploy_check(lambda c, path: deploy_blob(wrapper, c, path), gate["deploy"], gate["plan"], tsha)', '        pass', D),
    "SD139-chk-seeds-order-any": ('    if snames != SD139_NAMES:', '    if False:', D),
    "SD139-chk-strict-any": ('        plan = cp.strict_json((wrapper / PKG / "plan.json").read_bytes(), "plan.json")', '        plan = json.loads((wrapper / PKG / "plan.json").read_bytes())', D),
}
SD139_SCRIPT_MUTANTS = {
    "SD139-ft-mrec-seeds-dropped": ('^ensemble-arraysa-(setA|seeds|periodsfix)-[0-9]{8}T[0-9]{6}Z$ ]] && mrec=', '^ensemble-arraysa-(setA)-[0-9]{8}T[0-9]{6}Z$ ]] && mrec=', FT),
    "SD139-ft-class-dropped": ('|laterals139|periods139|periods139r|periodsfix|seeds139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an arrays-a PW name', '|laterals139|periods139)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not an arrays-a PW name', FT),
    "SD139-login-class-dropped": ('case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) echo "STOP',
                                  'case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139) ;; *) echo "STOP', LG),
    "SD139-login-tag-dropped": (' seeds139) TAG=s39 ;;', '', LG),
    "SD139-login-producer-default": ('if [ "$CLS" = seeds139 ]; then PRODUCER=a4fde1d9cae498d39161dd0478de95258db36c69; fi\n', '', LG),
    "SD139-login-namere-dropped": ('|l39|p39|pfx|p39r|s39)$\'', '|l39|p39)$\'', LG),
    "SD139-ft-debug-marker-dropped": ('[ -e "$PW/ENS-DEBUG-PW.json" ] || [ -L "$PW/ENS-DEBUG-PW.json" ] && mrec=()\n', '', FT),
    "SD139-sb-class-dropped": ('case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) stop',
                               'case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139) ;; *) stop', SB),
}
MUTANTS.update(SD139_MUTANTS)
SCRIPT_MUTANTS.update(SD139_SCRIPT_MUTANTS)

SKIP_LINE = re.compile(r"""(?: \.\.\. |^)skipped (?:'(.*)'|"(.*)")$""", re.M)
SUMMARY = re.compile(r"^(?:OK|FAILED) \((.*)\)$", re.M)
POWER = "power predicate"


#: set A's batches b51-b2000 (DIR-RULING SETA139-BATCHES-1222): the derived argv files, the frozen rosters, the one debug
#: smoke, the class in every script and both generators
B139_MUTANTS = {
    "B139-argv-file-any": ('    if raw is None or rel != argv_token(m["name"]) or pinned:', '    if raw is None or pinned:', D),
    "B139-argv-pin-ok": ('    if raw is None or rel != argv_token(m["name"]) or pinned:', '    if raw is None or rel != argv_token(m["name"]):', D),
    "B139-argv-digest-any": ('    if hashlib.sha256(raw).hexdigest() != want:\n        raise Refused(f"{m[\'name\']}: its derived', '    if False:\n        raise Refused(f"{m[\'name\']}: its derived', D),
    "B139-template-any": ('plain_committed(wrapper, SA139_TEMPLATE, SA139_ARGV_TEMPLATE, "set A 139\'s argv template")', '(wrapper / SA139_TEMPLATE).read_bytes()', D),
    "B139-roster-any": ('    if roster_sha is not None and table["roster"].get("sha256") != roster_sha:', '    if False:', D),
    "B139-shapes-any": ('    if argvs is not None and len(batch_shape(table)[1]) != 1: ', '    if False: ', D),
    "B139-plan-tag-any": ('    if s["run_tag"] != CLASSES[cls].get("job_tag", cls[:3]):', '    if False:', D),
    "B139-place-dir-reused": ('    (root / "argv").mkdir()\n', '    (root / "argv").mkdir(exist_ok=True)\n', D),
    "B139-place-file-reused": ('        with open(path, "xb") as fh:\n            fh.write(argvs[name])', '        with open(path, "wb") as fh:\n            fh.write(argvs[name])', D),
    "B139-place-link-ok": ('        if regular(root, f"argv/{path.name}") is None or rp', '        if rp', D),
    "B139-tab-digest-any": ('    if hashlib.sha256(text.encode()).hexdigest() != ra.SA139_ARGV_TEMPLATE:\n        raise mt.Refused("the template', '    if False:\n        raise mt.Refused("the template', BT),
    "B139-tab-split-any": ('    mr.check_batches(mr.BATCHES)\n    base', '    base', BT),
    "B139-tab-commit-any": ('        if not re.fullmatch(r"[0-9a-f]{40}", c):', '        if False:', BT),
    "B139-range-off-by-one": ('for b in range(lo, hi + 1)}', 'for b in range(lo, hi)}', D),
    "B139-table-step-setA139s": ('    step = SA139_TABLE_STEP if argvs is None else {', '    step = table.get("table") if argvs is not None else SA139_TABLE_STEP if argvs is None else {', D),
    "B139-scan-off": ('            out.extend(rp.json_strings(json.loads(derived[v], object_pairs_hook=unique_keys)))\n            continue', '            continue', D),
    "B139-place-unverified": ('        if regular(root, f"argv/{path.name}") is None or rp.sha256_file(path) != want[name]:', '        if False:', D),
    "B139-place-first-off": ('place_argvs(g, a.cls, root, [], table=True)', 'place_argvs(g, a.cls, root, [])', D),
    "B139-place-debug-off": ('            place_argvs(g, a.cls, root, record["members"], table=True)\n', '', D),
    "B139-place-main-off": ('            place_argvs(g, a.cls, root, record["members"])\n            ok = run_members(g, a, root, mine', '            ok = run_members(g, a, root, mine', D),
    "B139-place-repeat-off": ('            place_argvs(g, a.cls, root, record["members"])\n            ok = run_members(g, a, root, witness', '            ok = run_members(g, a, root, witness', D),
    "B139-place-every-class": ('    if not CLASSES[cls].get("argv_rule"):\n        return', '    if False:\n        return', D),
    "B139-twin-off": ('    cls, table, table_ref = debug_twin(table, table_ref, cls, wrapper)\n', '', D),
    "B139-twin-b4-dropped": ('"setA139b3": "setA139b2", "setA139b4": "setA139b2"}', '"setA139b3": "setA139b2"}', D),
    "B139-twin-shape-any": ('or batch_shape(other) != batch_shape(table) or', 'or', D),
    "B139-twin-class-any": ('    if other.get("class") != twin or batch_shape', '    if batch_shape', D),
    "B139-twin-odd-member-ok": (' or len(batch_shape(table)[1]) != 1:', ':', D),
    "B139-shape-first-member-only": ('    for m in table["members"]:\n        s = blank(', '    for m in table["members"][:1]:\n        s = blank(', D),
    "B139-debug-member-changed": ('"setA139b3": ("data_b691_j791",)', '"setA139b3": ("data_b692_j792",)', D),
    "B139-rost-gap-ok": ('        if lo != nxt or hi < lo:', '        if hi < lo:', BR),
    "B139-rost-short-ok": ('    if nxt != LAST + 1 or len(', '    if len(', BR),
    "B139-rost-file-shared-ok": (' or len({f for _, _, f in batches.values()}) != len(batches):', ':', BR),
    "B139-rost-template-any": ('    if hashlib.sha256(text.encode()).hexdigest() != ra.SA139_ARGV_TEMPLATE:', '    if False:', BR),
    "B139-rost-lines-any": ('    if len(got) != 1:', '    if False:', BR),
    "B139-rost-j-off": ('f"--pairs={b}:{100 + b}" if t == PAIR', 'f"--pairs={b}:{101 + b}" if t == PAIR', BR),
    "B139-tab-template-any": ('    if mt.mpt.show(repo, commit, TEMPLATE_REL, binary=True) != text.encode():', '    if False:', BT),
    "B139-tab-roster-any": ('    if raw != mt.roster_text(rows).encode():', '    if False:', BT),
    "B139-tab-swap-any": ('    if tokens.count(old) != 1:', '    if False:', BT),
    "B139-tab-pins-any": ('    if len(pins) != len(model["inputs_sha256"]) - 2:', '    if False:', BT),
    "B139-tab-producer-argv-kept": ('        del m["producer_argv"], m["task_line"] ', '        del m["task_line"] ', BT),
    "B139-tab-cli-any": ('    if a.template == bool(a.producer or a.validation_fetch) or (a.cls and not (a.producer and a.validation_fetch)):', '    if False:', BT),
    "B139-ck-tag-dropped": ('"setA139b3": "a39b3", ', '', CK),
    "B139-ck-debug-name-wrong": ('"a39b4": {"data_b1331_j1431"}', '"a39b4": {"data_b1332_j1432"}', CK),
    "B139-cm-class-wrong": ('"setA139b4": "C_stat set A"', '"setA139b4": "C_seed"', CM),
}
B139_SCRIPT_MUTANTS = {
    "B139-lg-class-dropped": ('case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|', 'case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|', LG),
    "B139-lg-producer-default": ('if [[ "$CLS" =~ ^setA139b[234]$ ]]; then PRODUCER=', 'if [[ "$CLS" =~ ^setA139b[23]$ ]]; then PRODUCER=', LG),
    "B139-lg-twin-off": ('case "$CLS" in setA139b[34]) DCLS=setA139b2 ;; esac', 'case "$CLS" in setA139b3) DCLS=setA139b2 ;; esac', LG),
    "B139-lg-cancel-names": ('|a39|a39b2|a39b3|a39b4|l39|', '|a39|a39b2|a39b3|l39|', LG),
    "B139-cn-twin-off": ('case "$5" in setA139b[34]) DCLS=setA139b2 ;; esac', 'case "$5" in setA139b3) DCLS=setA139b2 ;; esac', CN),
    "B139-sb-class-dropped": ('setA139b2|setA139b3|setA139b4|laterals139', 'setA139b2|setA139b3|laterals139', SB),
    "B139-ft-class-dropped": ('setA139b2|setA139b3|setA139b4|laterals139', 'setA139b2|setA139b3|laterals139', FT),
}
MUTANTS.update(B139_MUTANTS)
SCRIPT_MUTANTS.update(B139_SCRIPT_MUTANTS)


#: periodsfix and periods139r (DIR-RULING PERIODS139-RERUN-1222): the taped reference, the periods route, the validation
#: read at this class, and the 30 replicas as the committed periods139 table's
P139R_MUTANTS = {
    "P139R-staged-any": ('if staged is not None and (m["reference"] != staged or', 'if staged is not None and (', D),
    "P139R-staged-unreceipted-ok": (' or staged not in obj(m.get("reads_receipted"))):', '):', D),
    "P139R-validation-route-plain": ('fixval_route(table, members, spec.get("fix_route", FIXVAL))', 'fixval_route(table, members, FIXVAL)', D),
    "P139R-rerun-route-plain": ('fixval_free_head(table, spec.get("fix_route", FIXVAL)) if', 'fixval_free_head(table) if', D),
    "P139R-roster-all": ('    if "roster_only" in spec: ', '    if False: ', D),
    "P139R-chk-off": ('    if cls == "periods139r":\n', '    if False:\n', D),
    "P139R-chk-producer-any": ('    if table.get("producer_commit") != P139R_PRODUCER or \\\n', '    if \\\n', D),
    "P139R-chk-done-form-any": ('    if not P139R_VALIDATION.fullmatch(v["done"]) or (fetch', '    if (fetch', D),
    "P139R-chk-marker-pw-any": ('v["done"] != f"{m[1]}/{rel}" or rel not in', 'rel not in', D),
    "P139R-chk-marker-sha-any": (' or hashlib.sha256(blocks[rel]).hexdigest() != v["sha256"]:', ':', D),
    "P139R-chk-code-any": ('    if v["executed"] != {**ref["code_sha256"], SA139_STAGE1[0]: SA139_STAGE1[1]}:', '    if False:', D),
    "P139R-chk-members-any": ('!= (table["members"], table.get("tables")):', '!= (members_tables[0], table.get("tables")):', D),
    "P139R-chk-tables-any": ('!= (table["members"], table.get("tables")):', '!= (table["members"], members_tables[1]):', D),
    "P139R-rerun-old-marker": ('(("--validation", val["done"]), ("--expect', '(("--expect', D),
    "P139R-rerun-table-of-the-central": ('c.replace(f"/{t[\'members\'][0]}/argv.json", f"/{left[0]}/argv.json")', 'c', D),
    "P139R-plan-reserves-more": ('"reservation_node_h": 3.75', '"reservation_node_h": 4.25', "plan.json"),
    "P139R-gen-route-unread": ('    dep_w = {**dep_w, **route(commit)}', '    dep_w = {**dep_w}', MT),
    "P139R-gen-receipt-any": ('    if hashlib.sha256(raw).hexdigest() != STAGE_OUT_SHA:', '    if False:', PF),
    "P139R-gen-files-any": ('    if set(rows) != {f"{STAGE}/{n}"', '    if False and set(rows) != {f"{STAGE}/{n}"', PF),
    "P139R-gen-metas-any": ('    if len(metas) != 1:', '    if not metas:', PF),
    "P139R-gen-input-pins-any": ('            pins != (meta.get("input_npz_sha256"), meta.get("bkg_dump_sha256")):', '            False:', PF),
    "P139R-gen-seed-any": ('!= (3001, None, "data"):', '!= (meta.get("bootstrap_seed"), None, "data"):', PF),
    "P139R-gen-release-any": ('.get(f"{NAME}.npz") != ref_sha:', '.get(f"{NAME}.npz") is None:', PF),
    "P139R-gen-fence-any": ('        if mpt.fenced(p, fenced):', '        if False:', PF),
    "P139R-gen-ref-any": ('    if ref != f"{STAGE}/{NAME}.npz":', '    if False:', PF),
    "P139R-gen-producer-any": ('    if producer != ra.P139R_PRODUCER:', '    if False:', PF),
    "P139R-gen-source-any": ('arrays-a-periods139.json" not in sums:', 'arrays-a-periods139.json" == sums:', PF),
    "P139R-superseded-runs": ('    if a.cls in SUPERSEDED:', '    if False:', D),
    "P139R-chk-fix-any": ('            (obj(table.get("fix")).get("path"), obj(table.get("fix")).get("sha256")) != SA139_FIX:', '            False:', D),
    "P139R-chk-source-unchecked": ('    check_table(src, "periods139", wrapper)\n', '', D),
    "P139R-chk-validation-table-unchecked": ('    [ref] = check_table(one, "periodsfix", wrapper)', '    [ref] = one["members"]', D),
    "P139R-chk-fetch-path-any": ('(fetch, v.get("fetch_sha256")) != (P139R_FETCH, P139R_FETCH_SHA):', 'v.get("fetch_sha256") != P139R_FETCH_SHA:', D),
    "P139R-chk-fetch-bytes-any": ('(fetch, v.get("fetch_sha256")) != (P139R_FETCH, P139R_FETCH_SHA):', 'fetch != P139R_FETCH:', D),
    "P139R-chk-shared-any": ('    if any(table.get(k) != src[k] for k in ("dtype", "roster", "input_manifest", "input_roots", "fence", "stage1", "manifest")):', '    if False:', D),
    "P139R-gen-deploy-route-any": (' not in dep_w or route(deploy) != route(commit):', ' not in dep_w:', MT),
    "P139R-gen-ref-digest-any": (' != ref_sha or nsha != ref_sha:', ' != ref_sha:', MT),
    "P139R-gen-step-any": ('    if period != PERIOD or f"', '    if f"', PF),
    "P139R-gen-step-name-any": (""".replace(':', '_j')}" != NAME:""", """.replace(':', '_j')}" == "":""", PF),
    "P139R-gen-record-pins-any": ('    if pins != (rec["files"]["lat_npz"][1], rec["files"]["lat_bkg"][1]) or \\', '    if False or \\', PF),
    "P139R-gen-argv-pins-any": ('            pins != (mpt.option(child, "--expect-npz-sha256"), mpt.option(child, "--expect-bkg-sha256")) or \\', '            False or \\', PF),
    "P139R-gen-pw-any": ('ensemble-arraysa-periodsfix-[0-9]{8}T[0-9]{6}Z"),', 'ensemble-.*"),', PF),
    "P139R-fill-route-unbound": ('    wrappers.append("nd-unfolding/ensemble/periodfix/ens_period_fix.py")\n', '', FILL),
    "P139R-cm-ensemble-dropped": (', "periods139r": "C_PL,5D"', '', CM),
    "P139R-ck-table-steps-dropped": (', "p39r": {"debug": 3}}', '}', CK),
    # the review of #2581: the fetch's manifest (D2), the hook (D5), the dtype (D14), the route of every other class (D18)
    "P139R-chk-dtype-any": ('for k in ("dtype", "roster",', 'for k in ("roster",', D),
    "P139R-route-any-class": ('    if "fix_route" not in CLASSES[cls] and Path', '    if False and Path', D),
    "P139R-cm-validation-taken": ('        if a.cls in NO_VERIFIER:', '        if False:', CM),
    "P139R-gen-fetch-path-any": ('    if validation_fetch != ra.P139R_FETCH: ', '    if False: ', PF),
    "P139R-gen-fetch-bytes-any": ('    if hashlib.sha256(out).hexdigest() != ra.P139R_FETCH_SHA:', '    if False:', PF),
    "P139R-gen-fetch-missing-crashes": ('    except subprocess.CalledProcessError:\n        raise Refused(f"{validation_fetch} is not', '    except KeyError:\n        raise Refused(f"{validation_fetch} is not', PF),
    "P139R-gen-replicas-any": ('    if [m["name"] for m in members] != REPLICAS or ', '    if ', PF),
    "P139R-gen-step-replicas-any": (' or [n for t in tables for n in t["members"]] != REPLICAS:', ':', PF),
    "P139R-cm-looks-first": ('        if a.cls in NO_VERIFIER: ', '        if a.cls in NO_VERIFIER and not (a.pw / "ENS-DEBUG-PW.json").exists(): ', CM),
    "P139R-cm-printed-class": ('"--class", ROSTER_CLASSES[cls],', '"--class", cls,', CM),
    "P139R-cm-printed-verifier": ('return ["python3", "-I", "-B", str(ROSTER_VERIFIER),', 'return ["python3", "-I", "-B", str(VERIFIER),', CM),
    "P139R-ck-first-one-step": ('"p39": {"debug": 3, "first": 4}', '"p39": {"debug": 3}', CK),
    "KI152-unchecked": ('    check_truths(table.get("producer_commit"), a.producer)\n', '', D),
    "KI152-producer-any": ('    if commit not in TRUTHS_SHA:', '    if False:', D),
    "KI152-bytes-any": ('    elif regular(producer, TRUTHS) is None or rp.sha256_file(path) != want:', '    elif regular(producer, TRUTHS) is None:', D),
    "KI152-link-ok": ('    elif regular(producer, TRUTHS) is None or rp.sha256_file(path) != want:', '    elif not path.exists() or rp.sha256_file(path) != want:', D),
    "KI152-extra-file-ok": ('        if os.path.lexists(path):', '        if False:', D),
    "KI152-one-digest": ('"6c6dbc052785fbcbb37f0a1475d6222ed264fd67a3f7741df45c5233a34d0632"', '"40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913"', D),
    "KI152-wrapper-untracked-hidden": ('st=$(git -C "$W" status --porcelain --untracked-files=all)', 'st=$(git -C "$W" status --porcelain)', SB),
    "KI152-producer-untracked-hidden": ('st=$(git -C "$PROD" status --porcelain --untracked-files=all)', 'st=$(git -C "$PROD" status --porcelain)', SB),
    "D13-producer-dirty-ok": ('[ -z "$st" ] && [ "$h" = "$PRODUCER" ] || stop "producer', '[ "$h" = "$PRODUCER" ] || stop "producer', LG),
    "D13-producer-head-any": ('[ -z "$st" ] && [ "$h" = "$PRODUCER" ] || stop "producer', '[ -z "$st" ] || stop "producer', LG),
    "P139R-gen-files-unread": ('    whole_files(out, validation_fetch)\n', '', PF),
    "P139R-gen-files-empty-ok": ('            if size[k, f] <= 0:', '            if got == "absent":', PF),
    "P139R-gen-files-repeat-any": ('{**dict.fromkeys(main), **bitwise}', 'dict.fromkeys(main)', PF),
    "P139R-gen-files-main-any": ('for k, want in (("main", main),', 'for k, want in (("main", dict.fromkeys(main)),', PF),
    "P139R-gen-files-kind-any": ('            if not re.fullmatch(r"[0-9a-f]{64}", got) or sha not in (None, got):', '            if sha not in (None, got):', PF),
    "P139R-gen-files-small-size-only": (' and f == column and size[k, f] >= SIZE_ONLY:', ' and f == column:', PF),
    "P139R-gen-files-union-size-only": (' and f == column and size[k, f] >= SIZE_ONLY:', ' and size[k, f] >= SIZE_ONLY:', PF),
    "P139R-gen-files-column-size-any": ('    if size["main", column] != size["repeat", column]:', '    if False:', PF),
    "P139R-ck-debug-short": ('"p39r": {"5b_PA_b1001_j-", ', '"p39r": {', CK),
}
P139R_SCRIPT_MUTANTS = {
    "P139R-lg-producer-one-class": ('^periods(fix|139r)$', '^periodsfix$', LG),
    "P139R-lg-superseded-runs": ('[ "$CLS" != periods139 ] || { echo "STOP periods139 is superseded', 'true || { echo "STOP periods139 is superseded', LG),
    "P139R-lg-tag-dropped": ('periods139r) TAG=p39r ;; ', '', LG),
    "P139R-lg-tag-fix-dropped": ('periodsfix) TAG=pfx ;; ', '', LG),
    "P139R-ft-mrec-dropped": ('arraysa-(setA|seeds|periodsfix)-', 'arraysa-(setA|seeds)-', FT),
}
MUTANTS.update(P139R_MUTANTS)
SCRIPT_MUTANTS.update(P139R_SCRIPT_MUTANTS)


def skips(text: str) -> tuple[dict, int]:
    """(reason -> count) from unittest's -v lines, and the summary lines' total "skipped=N"."""
    out = {}
    for a, b in SKIP_LINE.findall(text):
        out[a or b] = out.get(a or b, 0) + 1
    return out, sum(int(x) for g in SUMMARY.findall(text) for x in re.findall(r"skipped=(\d+)", g))


def skip_census(text: str) -> tuple[dict, list]:
    by, summ = skips(text)
    bad = [] if sum(by.values()) == summ else [f"skip reasons parsed {sum(by.values())} != summary skipped={summ}"]
    return by, bad


def failures(text: str) -> set:
    return {TMP_RE.sub("<TMP>", l) for l in text.splitlines() if l.startswith(("FAIL:", "ERROR:"))}


def run_tests(pkg: Path, tests=None) -> tuple[set, bool, str]:
    fails, ran, out = set(), True, ""
    for t in tests or [x if isinstance(x, list) else [x] for x in TESTS]:
        r = subprocess.run([sys.executable, "-B", t[0], "-v", *t[1:]], cwd=pkg, capture_output=True, text=True, timeout=900,
                           stdin=subprocess.DEVNULL)
        t = " ".join(t)
        text = r.stdout + r.stderr
        fails |= {f"{t}: {l}" for l in failures(text)}
        ran &= bool(re.search(r"^Ran \d+ tests? in", text, re.M))
        out += text
    return fails, ran, out


def main(argv: list[str]) -> int:
    rev = "HEAD"
    if argv[:1] == ["--rev"]:
        rev, argv = argv[1], argv[2:]
    # --baseline-only (DIR-RULING-MIRROR-FLEETPOWER-20261214): build the mirror at REV and run every baseline
    # selection on it, no mutant and no control. PASS = every selection reached its "Ran N tests" line with 0
    # FAIL/ERROR lines; anything else is a non-zero exit, so a mirror missing a file the tests need cannot pass.
    baseline_only = argv[:1] == ["--baseline-only"]
    plant = False
    if baseline_only:
        argv = argv[1:]
        plant = argv == ["--plant-uncommitted-mirror"]
        if plant:
            argv = []
        if argv:
            sys.exit("--baseline-only takes no mutant names")
    only = set(argv)
    ALL = {**MUTANTS, **SCRIPT_MUTANTS}
    same = sorted(k for k, (old, new, _) in ALL.items() if old == new)
    if same:
        sys.exit(f"mutants that change nothing: {same}")
    if only - set(ALL):
        sys.exit(f"unknown mutants: {sorted(only - set(ALL))}")
    repo = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=Path(__file__).resolve().parent,
                               capture_output=True, text=True, check=True).stdout.strip())
    sha = subprocess.run(["git", "-C", str(repo), "rev-parse", rev], capture_output=True, text=True,
                         check=True).stdout.strip()
    os.environ["ARRAYSA_TABLES_REPO"] = str(repo)
    with tempfile.TemporaryDirectory(prefix="arraysa-mut-") as tmp:
        tar = Path(tmp) / "copy.tar"
        # every tracked shell script too: the scripts tests read other lanes' job names (cancel-name test)
        shells = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "--name-only", sha], capture_output=True,
                                text=True, check=True).stdout.split("\n")
        shells = [x for x in shells if x.endswith(".sh") and not any(x.startswith(c + "/") or x == c for c in COPY_PATHS)]
        subprocess.run(["git", "-C", str(repo), "archive", "-o", str(tar), sha, *COPY_PATHS, *shells], check=True)
        copy = Path(tmp) / "repo"
        with tarfile.open(tar) as tf:
            tf.extractall(copy, filter="data")
        pkg = copy / PKG
        # an index, so the scripts tests' `git ls-files` sees the copy (no commit: nothing is written to the real repo)
        subprocess.run(["git", "init", "-q", str(copy)], check=True)
        subprocess.run(["git", "-C", str(copy), "add", "-A"], check=True)
        if not plant:   # a HEAD in the copy, for fleet_test_support's fleet-hosts.txt read (the SKIP GATE above)
            subprocess.run(["git", "-c", "user.name=mutant-mirror", "-c", "user.email=mutant-mirror@invalid", "-C",
                            str(copy), "commit", "-q", "--no-gpg-sign", "-m", "mutant mirror"], check=True)
        selections = {None: None, **{f: [[SCRIPTS, *cls]] for f, cls in SCRIPT_CLASSES.items()}, **FILE_TESTS}
        live_head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True,
                                   check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True,
                               check=True).stdout.strip()
        if live_head != sha or dirty:
            sys.exit(f"SKIP-GATE :: BAD :: the live tree must be a clean checkout at {sha} (HEAD {live_head}, "
                     f"{'dirty' if dirty else 'clean'}): its skips are the reference")
        bases, census, gate = {}, [], []
        for f, sel in selections.items():
            bases[f], ran, text = run_tests(pkg, sel)
            if not ran:
                print(text[-3000:])
                sys.exit(f"BASELINE {f or 'python'} did not run at {sha}: no mutant is meaningful")
            _, live_ran, live_text = run_tests(repo / PKG, sel)
            (cby, cbad), (lby, lbad) = skip_census(text), skip_census(live_text)
            gate += [f"{f or 'python'} copy: {b}" for b in cbad] + [f"{f or 'python'} live: {b}" for b in lbad]
            if not live_ran:
                gate.append(f"{f or 'python'}: the live tree's run did not reach its Ran line")
            power = sum(n for r, n in cby.items() if POWER in r)
            if power:
                gate.append(f"{f or 'python'}: {power} power-predicate skip(s) in the copy")
            if sum(cby.values()) != sum(lby.values()):
                gate.append(f"{f or 'python'}: copy skipped {sum(cby.values())}, live tree {sum(lby.values())}")
            census.append(f"SKIPS {f or 'python'} :: copy {sum(cby.values())} :: live {sum(lby.values())}")
            census += [f"  copy skip {n}x: {r[:160]}" for r, n in sorted(cby.items())]
            census += [f"  live skip {n}x: {r[:160]}" for r, n in sorted(lby.items())]
        copy_total = sum(int(l.split(" :: ")[1].split()[1]) for l in census if l.startswith("SKIPS "))
        live_total = sum(int(l.split(" :: ")[2].split()[1]) for l in census if l.startswith("SKIPS "))
        print("\n".join(census))
        print(f"SKIP-GATE :: {'BAD' if gate else 'OK'} :: rev {sha} :: mirror {'uncommitted (PLANT)' if plant else 'committed'} "
              f":: copy skips {copy_total} :: live skips {live_total}")
        for g in gate:
            print(f"  BAD: {g}")
        if gate:
            print("no mutant runs: the copy does not exercise what the live tree does")
            return 3
        out = [f"rev {sha}", *(f"BASELINE {f or 'python'} ran; {len(b)} baseline FAIL/ERROR line(s)" for f, b in bases.items()),
               *sorted(f"  {l}" for b in bases.values() for l in b)]
        if baseline_only:
            red = sum(len(b) for b in bases.values())
            print("\n".join(out))
            print(f"BASELINE-ONLY :: {'PASS' if red == 0 else 'RED'} :: rev {sha} :: selections {len(bases)} :: "
                  f"FAIL/ERROR lines {red}")
            return 0 if red == 0 else 1
        for name, (old, new, fname) in {**CONTROLS, **ALL}.items():
            if only and name not in only and name not in CONTROLS:
                continue
            sel_key = fname if fname in selections else None
            base = bases[sel_key]
            f = pkg / fname
            orig = f.read_text()
            n = orig.count(old)
            if n != 1:
                out.append(f"INVALID {name} [{fname}]: pattern occurs {n} times")
                continue
            try:
                f.write_text(orig.replace(old, new))
                try:
                    fails, ran, _ = run_tests(pkg, selections[sel_key])
                except subprocess.TimeoutExpired:
                    fails, ran = {"TIMEOUT"}, False
            finally:
                f.write_text(orig)
            new_fails = sorted(fails - base)
            killed = bool(new_fails) or not ran
            why = new_fails[0] if new_fails else ("the tests did not run to their end" if not ran else "no new failure")
            if not killed and name in EXPECTED_SURVIVORS:
                out.append(f"SURVIVED-EXPECTED {name} [{fname}]: {EXPECTED_SURVIVORS[name]}")
            else:
                out.append(f"{'KILLED' if killed else 'SURVIVED'} {name} [{fname}]: {why}")
        print("\n".join(out))
        bad_controls = [l for l in out if l.split(" ", 2)[1:2] and l.split(" ", 2)[1] in CONTROLS
                        and not l.startswith("SURVIVED")]
        if bad_controls:
            print("CONTROL FAILED (a no-op mutant did not survive): the scoring is broken")
            return 2
        total = len(only) if only else len(ALL)
        killed = sum(l.startswith("KILLED") and l.split(" ", 2)[1] not in CONTROLS for l in out)
        expected = sum(l.startswith("SURVIVED-EXPECTED ") for l in out)
        print(f"controls survived {len(CONTROLS)} of {len(CONTROLS)}; killed {killed} of {total}; "
              f"expected survivors {expected}")
        return 0 if killed + expected == total else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
