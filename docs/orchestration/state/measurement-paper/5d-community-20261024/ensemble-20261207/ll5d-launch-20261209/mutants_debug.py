"""Mutants of the ll5d_b driver's debug pass, its submit gate (the --debug-receipt argument), the plan's gate set and
the rerun-manifest pin, run on a COPY (argv[1] = the
copy's ll5d-launch dir, beside a copy of pilot-20261208; never the live tree). Baseline: the tests pass on the copy. Each mutant is an exact
one-occurrence substitution in run_ll5d_launch.py; the test file must FAIL for it to count as killed."""
import shutil, subprocess, sys
from pathlib import Path
D = Path(sys.argv[1]); F = D / "run_ll5d_launch.py"; ORIG = F.read_text()
MUTANTS = {
 "G-table-unchecked": ('"table": (d.get("table") or {}).get("sha256") == table_ref["sha256"],', '"table": True,'),
 "G-producer-unchecked": ('"producer": d.get("producer_commit") == table["producer_commit"],', '"producer": True,'),
 "G-code-unchecked": ('"code": d.get("code") == code_digests(wrapper),', '"code": True,'),
 "G-deploy-unchecked": ('"deploy": d.get("deploy_commit") == deploy_head(wrapper),', '"deploy": True,'),
 "H-dirty-deploy-ok": ('or not re.fullmatch(r"[0-9a-f]{40}", sha) or dirty.stdout.strip():', 'or not re.fullmatch(r"[0-9a-f]{40}", sha):'),
 "G-roles-unchecked": ('"roles": {r.get("role") for r in rows.values()} == roles and len(rows) == len(roles),', '"roles": True,'),
 "G-set-unchecked": ('"set": d.get("set") == which,', '"set": True,'),
 "G-not-wired-in-plan": ('    out["debug_run"] = debug_gate(', '    out["debug_run"] = {"pass": True} or debug_gate('),
 "P-env-not-refused": ('    if DRY_ENV in os.environ:\n        raise', '    if False:\n        raise'),
 "P-debug-pw-not-refused": ('    if DEBUG_PW.fullmatch(a.pw.name) or (a.pw / DEBUG_MARKER).exists():', '    if False:'),
 "D-name-only": ('    if not (DEBUG_PW.fullmatch(pw.name) and m.is_file() and not m.is_symlink()):\n        return False',
                 '    if not DEBUG_PW.fullmatch(pw.name):\n        return False\n    return True'),
 "D-other-switch-ok": ('        if DRY_ENV in os.environ:                   #', '        if False:                   #'),
 "R-env-not-set": ('    os.environ[DRY_ENV] = "1"   ', '    pass  # '),
 "R-written-ok": ('res["verdict"] = "PASS" if rc == 0 and res["reached_estimator"] and res["nothing_written"] else "STOP"',
                  'res["verdict"] = "PASS" if rc == 0 and res["reached_estimator"] else "STOP"'),
 "R-rc-ignored": ('res["verdict"] = "PASS" if rc == 0 and res["reached_estimator"] and res["nothing_written"] else "STOP"',
                  'res["verdict"] = "PASS" if res["reached_estimator"] and res["nothing_written"] else "STOP"'),
 "R-line-any": ('"reached_estimator": len(lines) == 1 and lines[0] in want,', '"reached_estimator": bool(lines),'),
 "R-step-any": ('            for s in DRY_STEPS}', '            for s in (*DRY_STEPS, "fit")}'),
 "M-rerun-manifest-unchecked": ('    committed(wrapper, {"path": table["rerun_manifest"], "sha256": table["rerun_manifest_sha256"]}, "the rerun manifest")',
                                '    pass'),
 "A-receipt-any-dir": ('real.parent.name == "debug"\n            and is_debug_pw(real.parent.parent)', 'real.parent.name == "debug"'),
 "A-receipt-symlink-unresolved": ('    real = Path(path).resolve(strict=True)', '    real = Path(path)'),
 "A-receipt-not-rehashed": ('    if hashlib.sha256(raw).hexdigest() != digest:\n        raise Refused(f"--debug-receipt', '    if False:\n        raise Refused(f"--debug-receipt'),
 "A-receipt-relative-ok": (' or not Path(path).is_absolute():', ':'),
 "A-plan-gates-any": ('    if set(plan.get("gates") or {}) != PLAN_GATES:', '    if False:'),
 "A-receipt-not-passed": ('wrapper, a.debug_receipt, scratch=a.pw.parent,', 'wrapper, None, scratch=a.pw.parent,'),
 "A-receipt-optional": ('    if (a.debug_receipt is None) != (a.which == "debug"):', '    if False:'),
 "R-role-unchecked": ('"reached_estimator": len(lines) == 1 and lines[0] in want,',
                      '"reached_estimator": len(lines) == 1 and re.sub(r"role=\\S+ ", "", lines[0]) in {re.sub(r"role=\\S+ ", "", w) for w in want},'),
 # #1916 read 1: BLOCKER 2 (the receipt bound to its Slurm job), Q3, MAJORs 5, 6, 8
 "B2-no-sacct": ('    if slurm:\n        out["job"] = debug_job_gate(', '    if False:\n        out["job"] = debug_job_gate('),
 "B2-sacct-at-no-pass": ('slurm=a.which == "preflight")', 'slurm=False)'),
 "B2-rows-any": ('    if len(rows) != 1 or len(rows[0]) != len(SACCT_FIELDS):', '    if not rows:'),
 "B2-jobname-any": ('"JobName": row["JobName"] == f"ensll5ddbg_{which}",', '"JobName": True,'),
 "B2-account-any": ('"Account": row["Account"] == "m3246_g",', '"Account": True,'),
 "B2-qos-any": ('"QOS": row["QOS"] in DEBUG_QOS,', '"QOS": True,'),
 "B2-tl-any": ('0 < int(row["TimelimitRaw"]) <= 30', '0 < int(row["TimelimitRaw"])'),
 "B2-state-any": ('"State": row["State"] == "COMPLETED",', '"State": True,'),
 "B2-exit-any": ('"ExitCode": row["ExitCode"] == "0:0",', '"ExitCode": True,'),
 "B2-node-any": ('"NodeList": bool(d.get("node")) and row["NodeList"] == d.get("node"),', '"NodeList": True,'),
 "B2-jobid-any": ('"JobID": row["JobID"] == jid,', '"JobID": True,'),
 "B2-receipt-job-any": ('str(d.get("slurm_job")) != jid or', 'False or'),
 "B2-array-ok": (' or d.get("array_job") not in (None, ""):', ':'),
 "B2-job-copy-any": ('if job.is_symlink() or rp.sha256_file(job) != rp.sha256_file(wrapper / PKG / "sbatch_ll5d.sh"):', 'if False:'),
 "B2-sacct-rc-ignored": ('    if r.returncode:\n        raise Refused(f"sacct -j', '    if False:\n        raise Refused(f"sacct -j'),
 "B2-first-no-preflight": ('        record["preflight"] = preflight_gate(a, g)     # every pass after the preflight: none runs without it, and\n', ''),
 "B2-preflight-receipt-any": ('and (theirs.get("path"), theirs.get("sha256")) == (mine.get("path"), mine.get("sha256"))', 'and True'),
 "B2-preflight-job-any": ('and isinstance(theirs.get("job"), dict) and theirs["job"].get("pass") is True)', ')'),
 "B2-preflight-pass-any": ('ok = (pre.get("pass") == "preflight" and pre.get("pass_all") is True', 'ok = (pre.get("pass_all") is True'),
 "Q3-symlink-ok": ('    if not (real == Path(path) and real.name', '    if not (real.name'),
 "Q3-name-any": ('not (re.fullmatch(rf"ensemble-debug-ll5d-{which}-\\d{{8}}T\\d{{6}}Z", pw.name)', 'not (True'),
 "Q3-scratch-any": ('and scratch is not None and pw.parent == Path(scratch).resolve())', ')'),
 "M5-step-flag-always-0": ('"--dry-run", "1" if dry else "0"', '"--dry-run", "0"'),
 "M5-debug-step-not-dry": ('stat_ref, dry=True)', 'stat_ref)'),
 "M6-witness-none-node": (' or not record.get("node") or main_rec', ' or main_rec'),
 "M6-witness-not-called": ('            witness_gate(main_rec, record, a.task)\n', ''),
 "M8-table-any": ('    if len(want) != 1 or table_ref["sha256"] != want[0]:', '    if False:'),
 "M8-table-not-called": ('    committed_table(wrapper, table_ref)\n', ''),
 # #1916 delta read (codex-school 2), BLOCKER 3: the smoke's submit line, and the preflight through main and repeat
 "D2-submitline-any": ('"SubmitLine": smoke_submit_line_ok(row["SubmitLine"], pw, d, which)}', '"SubmitLine": True}'),
 "D2-submitline-tail-any": (' and toks[-len(tail):] == tail and', ' and'),
 "D2-submitline-qos-any": (' and ("-q", "debug") in pairs\n', '\n'),
 "D2-submitline-name-any": ('\n            and ("-J", f"ensll5ddbg_{which}") in pairs)', ')'),
 "D2-submitline-not-sbatch": ('toks[:1] == ["sbatch"] and ', ''),
 "D2-sacct-split-any": ('line.split("|", len(SACCT_FIELDS) - 1)', 'line.split("|")'),
 "D2-first-preflight-any": ('\n                and first.get("preflight") == record["preflight"]):', '):'),
 "D2-main-preflight-any": ('\n                    and main_rec.get("preflight") == record["preflight"]):', '):'),
 "D2-preflight-only-first": ('        record["preflight"] = preflight_gate(a, g)     # every',
                             '        record["preflight"] = preflight_gate(a, g) if a.which == "first" else {"pass": True, "job": "201"}  # every'),
 # the step (ll5d_step.py): its own environment against its pass
 "S-env-unchecked": ('    if (env != "1") if dry else ("ENS_DRY_RUN" in os.environ):', '    if False:', "ll5d_step.py"),
 "S-dry-env-any": ('(env != "1") if dry else', 'False if dry else', "ll5d_step.py"),
 "S-flag-optional": ('len(head) != 8 or set(opts) != {"--producer", "--cv", "--cv-sha256", "--dry-run"}',
                     'len(head) not in (6, 8) or not set(opts) <= {"--producer", "--cv", "--cv-sha256", "--dry-run"}', "ll5d_step.py"),
}
base = subprocess.run([sys.executable, "-B", "test_ll5d_launch.py"], cwd=D, capture_output=True, text=True, timeout=600)
if base.returncode:
    sys.exit("BASELINE FAILS on the copy: no mutant is meaningful")
out = ["BASELINE PASS"]
for name, (old, new, *fname) in MUTANTS.items():          # a third field names another file (default the driver)
    f = D / (fname[0] if fname else "run_ll5d_launch.py")
    orig = f.read_text()
    n = orig.count(old)
    if n != 1:
        out.append(f"INVALID {name}: pattern occurs {n} times in {f.name}"); continue
    try:
        f.write_text(orig.replace(old, new))
        r = subprocess.run([sys.executable, "-B", "test_ll5d_launch.py"], cwd=D, capture_output=True, text=True, timeout=600)
    finally:
        f.write_text(orig)
    fails = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith(("FAIL:", "ERROR:"))]
    out.append(f"{'KILLED' if r.returncode else 'SURVIVED'} {name} [{f.name}]: " + (fails[0] if fails else "tests passed"))
print("\n".join(out))
print(f"killed {sum(l.startswith('KILLED') for l in out)} of {len(MUTANTS)}")
