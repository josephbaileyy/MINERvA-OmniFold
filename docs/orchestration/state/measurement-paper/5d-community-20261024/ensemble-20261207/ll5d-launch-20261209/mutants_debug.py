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
 "D-other-switch-ok": ('        if os.environ.get(DRY_ENV, "1") != "1":', '        if False:'),
 "R-env-not-set": ('    os.environ[DRY_ENV] = "1"   ', '    pass  # '),
 "R-written-ok": ('res["verdict"] = "PASS" if rc == 0 and res["reached_estimator"] and res["nothing_written"] else "STOP"',
                  'res["verdict"] = "PASS" if rc == 0 and res["reached_estimator"] else "STOP"'),
 "R-rc-ignored": ('res["verdict"] = "PASS" if rc == 0 and res["reached_estimator"] and res["nothing_written"] else "STOP"',
                  'res["verdict"] = "PASS" if res["reached_estimator"] and res["nothing_written"] else "STOP"'),
 "R-line-any": ('"reached_estimator": len(lines) == 1 and lines[0] in want,', '"reached_estimator": bool(lines),'),
 "R-step-any": ('            for s in DRY_STEPS}', '            for s in (*DRY_STEPS, "fit")}'),
 "M-rerun-manifest-unchecked": ('    committed(wrapper, {"path": table["rerun_manifest"], "sha256": table["rerun_manifest_sha256"]}, "the rerun manifest")',
                                '    pass'),
 "A-receipt-any-dir": ('real.parent.name == "debug" and is_debug_pw(real.parent.parent)', 'real.parent.name == "debug"'),
 "A-receipt-symlink-unresolved": ('    real = Path(path).resolve(strict=True)', '    real = Path(path)'),
 "A-receipt-not-rehashed": ('    if hashlib.sha256(raw).hexdigest() != digest:\n        raise Refused(f"--debug-receipt', '    if False:\n        raise Refused(f"--debug-receipt'),
 "A-receipt-relative-ok": (' or not Path(path).is_absolute():', ':'),
 "A-plan-gates-any": ('    if set(plan.get("gates") or {}) != PLAN_GATES:', '    if False:'),
 "A-receipt-not-passed": ('check_plan(plan, a.set, table, table_ref, wrapper, a.debug_receipt)', 'check_plan(plan, a.set, table, table_ref, wrapper, None)'),
 "A-receipt-optional": ('    if (a.debug_receipt is None) != (a.which == "debug"):', '    if False:'),
 "R-role-unchecked": ('"reached_estimator": len(lines) == 1 and lines[0] in want,',
                      '"reached_estimator": len(lines) == 1 and re.sub(r"role=\\S+ ", "", lines[0]) in {re.sub(r"role=\\S+ ", "", w) for w in want},'),
}
base = subprocess.run([sys.executable, "-B", "test_ll5d_launch.py"], cwd=D, capture_output=True, text=True, timeout=600)
if base.returncode:
    sys.exit("BASELINE FAILS on the copy: no mutant is meaningful")
out = ["BASELINE PASS"]
try:
    for name, (old, new) in MUTANTS.items():
        n = ORIG.count(old)
        if n != 1:
            out.append(f"INVALID {name}: pattern occurs {n} times"); continue
        F.write_text(ORIG.replace(old, new))
        r = subprocess.run([sys.executable, "-B", "test_ll5d_launch.py"], cwd=D, capture_output=True, text=True, timeout=600)
        fails = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith(("FAIL:", "ERROR:"))]
        out.append(f"{'KILLED' if r.returncode else 'SURVIVED'} {name}: " + (fails[0] if fails else "tests passed"))
finally:
    F.write_text(ORIG)
print("\n".join(out))
