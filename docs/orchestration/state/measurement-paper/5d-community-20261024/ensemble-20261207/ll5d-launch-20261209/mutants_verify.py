"""Mutants of verify_ll5d_class.py, run on a COPY: argv[1] = the copy's ll5d-launch-20261209 dir (in a clone of the
commit; never the live tree); optional further arguments run only those mutants. Baseline: test_verify_ll5d_class.py
passes on the copy. Each mutant is an exact one-occurrence substitution, killed only if the suite then fails.

    python3 -B mutants_verify.py <this directory in a clone of the commit> > mutants-verify.txt
"""
import subprocess
import sys
from pathlib import Path

D = Path(sys.argv[1])
F = "verify_ll5d_class.py"
MUTANTS = {
    "V-manifest-unchecked": (" and manifest.get(rel) == digest):", "):"),
    "V-block-not-rehashed": ("hashlib.sha256(content).hexdigest() == digest", "True"),
    "V-first-manifest": ("k = raw.rfind(MANIFEST)", "k = raw.find(MANIFEST)"),
    "V-header-anywhere": ('HEAD.fullmatch(raw.split(b"\\n", 1)[0].decode(errors="replace"))',
                          'HEAD.search(raw.decode(errors="replace"))'),
    "V-debug-pw-ok": ('rf"ensemble-ll5d-{which}-', 'rf"ensemble-(debug-)?ll5d-{which}-'),
    "V-end-rc-ignored": ("need(end_rc == 0,", "need(True,"),
    "V-preflight-unchecked": ('need(bound(pre, "preflight"),', "need(True,"),
    "V-per-task-any": ("need(per == 1,", "need(True,"),
    "V-first-unchecked": ('need(bound(first, "first") and first.get("plan") == plan,', "need(True,"),
    "V-table-unchecked": ('and (rec.get("table") or {}).get("sha256") == table_sha and rec.get("plan")', 'and rec.get("plan")'),
    "V-bound-any-table": ('                and (rec.get("table") or {}).get("sha256") == table_sha)', '                and True)'),
    "V-producer-unchecked": ('rec.get("producer_commit") == table.get("producer_commit")', "True"),
    "V-plan-unchecked": ("== table_sha and rec.get(\"plan\") == plan\n", "== table_sha\n"),
    "V-members-unchecked": ('need(got == (want if role == "main" else want[:1]),', "need(True,"),
    "V-rc-unchecked": ('need(row.get("rc") == 0 and row.get("verdict") == "PASS" and chk.get("pass") is True\n                     and (chk', 'need(row.get("verdict") == "PASS" and chk.get("pass") is True\n                     and (chk'),
    "V-new-rc-unchecked": ('need(row.get("rc") == 0 and row.get("verdict") == "PASS" and chk.get("pass") is True\n                         and chk.get("pins_sha256")', 'need(row.get("verdict") == "PASS" and chk.get("pass") is True\n                         and chk.get("pins_sha256")'),
    "V-new-pins-unchecked": ('                         and chk.get("pins_sha256") is True and "rerun" not in chk,', '                         and "rerun" not in chk,'),
    "V-fv-two-dones-ok": ('    ok = need(len(dones) == 1 and manifest.get(dones[0]) is not None,', '    ok = need(len(dones) >= 1 and manifest.get(dones[0]) is not None,'),
    "V-fv-record-unchecked": ('    ok &= need(manifest.get(crel) is not None, f"{crel}: not in the fetch', '    ok &= need(True, f"{crel}: not in the fetch'),
    "V-fv-product-any": ('    hits = [(k, m) for k, m in enumerate(members) if m["product"] == want]', '    hits = [(k, m) for k, m in enumerate(members)][:1]'),
    "V-n-checked-any": (' and (chk.get("rerun") or {}).get("n_checked") == 1,', ","),
    "V-c-repeat-unchecked": ('need(rep.get("pass") is True and', "need(True or"),
    "V-products-from-repeat": ('prel = f"main/task-{k}/', 'prel = f"repeat/task-{k}/'),
    "V-product-absent-ok": ("need(d is not None,", "need(True,"),
    "V-every-member-unchecked": ("need(sorted(seen) == sorted(by_name) and all(v == 1 for v in seen.values()),",
                                 "need(True,"),
    "V-code-maps-unchecked": ("all(c == code for c in codes)", "True"),
    "V-verdict-always-pass": ('"verdict": "FAIL" if fails else "PASS"', '"verdict": "PASS"'),
    "V-rc-always-0": ('return 0 if v["verdict"] == "PASS" else 1', "return 0"),
    "V-out-overwrites": ('with open(a.out, "x") as fh:', 'with open(a.out, "w") as fh:'),
 'V-witness-row-unchecked': ('need(rep.get("pass") is True and w.get("pass") is True', 'need(rep.get("pass") is True'),
 'V-witness-same-node-ok': ('and jobs.get("main", (None, None))[1] != rec.get("node"),', ','),
 'V-checker-output-unchecked': ('need(c.get("pass") is True and c.get("n_checked") == 1', 'need(True or c.get("pass") is True and c.get("n_checked") == 1'),
 'V-remade-unbound': ('and rows[0].get("remade_sha256") == manifest.get(prel),', ','),
 'V-sacct-unchecked': ('need(sa.get("State", "").split()[:1] == ["COMPLETED"] and sa.get("ExitCode") == "0:0",', 'need(True,'),
 'V-first-any-table': ('need(bound(first, "first") and first.get("plan") == plan,', 'need(first.get("pass_all") is True and first.get("plan") == plan,'),
    # ruling (B): each cbind member's ens_ll5d_cbind.py digest is a plan cbind_allow row; the plan is the run's
    "V-cbind-unchecked": ('                if (by_name.get(n) or {}).get("route") == "cbind":\n                    need(', '                if (by_name.get(n) or {}).get("route") == "cbind":\n                    (lambda *x: None)('),
    "V-cbind-any-digest": ('need(row.get("cbind_sha256") in allow and chk.get("cbind_sha256") is True,', 'need(chk.get("cbind_sha256") is True,'),
    "V-cbind-check-ignored": ('need(row.get("cbind_sha256") in allow and chk.get("cbind_sha256") is True,', 'need(row.get("cbind_sha256") in allow,'),
    "V-cbind-route-any": ('                if (by_name.get(n) or {}).get("route") == "cbind":', '                if (by_name.get(n) or {}).get("route") in ("cbind", "fixval", "validation"):'),
    "V-plan-not-the-runs": ('    need(plan_sha is not None and isinstance(plan, dict) and plan.get("sha256") == plan_sha,', '    need(True,'),
    "V-plan-schema-any": ('        if plan_doc.get("schema") != "ensemble-ll5d-plan/1":', '        if False:'),
    "V-plan-not-rehashed": ('        _, praw, psha = read_spec(a.plan, "plan")', '        praw = Path(a.plan.rpartition(":")[0]).read_bytes(); psha = a.plan.rpartition(":")[2]'),
}


def run():
    return subprocess.run([sys.executable, "-B", "test_verify_ll5d_class.py"], cwd=D, capture_output=True, text=True,
                          timeout=1800)


ONLY = set(sys.argv[2:])
if ONLY - set(MUTANTS):
    sys.exit(f"unknown mutants: {sorted(ONLY - set(MUTANTS))}")
base = run()
if base.returncode:
    sys.exit("BASELINE FAILS on the copy: no mutant is meaningful\n" + base.stdout[-2000:] + base.stderr[-2000:])
out = ["BASELINE PASS"]
for name, (old, new) in MUTANTS.items():
    if ONLY and name not in ONLY:
        continue
    f = D / F
    orig = f.read_text()
    n = orig.count(old)
    if n != 1:
        out.append(f"INVALID {name}: pattern occurs {n} times in {F}")
        continue
    try:
        f.write_text(orig.replace(old, new))
        r = run()
    finally:
        f.write_text(orig)
    fails = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith(("FAIL:", "ERROR:"))]
    out.append(f"{'KILLED' if r.returncode else 'SURVIVED'} {name}: " + (fails[0] if fails else "tests passed"))
print("\n".join(out))
print(f"killed {sum(l.startswith('KILLED') for l in out)} of {len(ONLY or MUTANTS)}")
