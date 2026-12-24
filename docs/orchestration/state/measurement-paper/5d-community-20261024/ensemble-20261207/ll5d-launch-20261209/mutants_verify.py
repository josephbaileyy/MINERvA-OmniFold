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
    "V-debug-pw-ok": ('re.fullmatch(rf"ensemble-ll5d-{which}-\\d{{8}}T\\d{{6}}Z", name)', 're.fullmatch(rf"ensemble-(debug-)?ll5d-{which}-\\d{{8}}T\\d{{6}}Z", name)'),
    "V-sup-debug-pw-ok": ('re.fullmatch(rf"ensemble-ll5d-{which}-\\d{{8}}T\\d{{6}}Z", spw.rsplit("/", 1)[-1])', 're.fullmatch(rf"ensemble-(debug-)?ll5d-{which}-\\d{{8}}T\\d{{6}}Z", spw.rsplit("/", 1)[-1])'),
    "V-end-rc-ignored": ("need(end_rc == 0,", "need(True,"),
    "V-preflight-unchecked": ('need(bound(pre, "preflight"),', "need(True,"),
    "V-per-task-any": ("need(per == 1,", "need(True,"),
    "V-first-unchecked": ('need(bound(first, "first") and first.get("plan") == plan,', "need(True,"),
    "V-table-unchecked": ('and (rec.get("table") or {}).get("sha256") == table_sha and rec.get("plan")', 'and rec.get("plan")'),
    "V-bound-any-table": ('                and (rec.get("table") or {}).get("sha256") == table_sha)', '                and True)'),
    "V-producer-unchecked": ('rec.get("producer_commit") == table.get("producer_commit") and isinstance', "True and isinstance"),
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
    # the director's ruling (A), 2026-12-16: --supplement replaces exactly the main fetch's failed tasks
    "V-sup-validation-ok": ('        if which == "validation":\n            raise Refused("--supplement is not', '        if False:\n            raise Refused("--supplement is not'),
    "V-sup-list-unsorted-ok": ("if not listed or listed != sorted(set(listed)) or len(listed) > 8", "if not listed or len(listed) > 8"),
    "V-sup-list-long-ok": ("listed != sorted(set(listed)) or len(listed) > 8 or", "listed != sorted(set(listed)) or"),
    "V-sup-list-str-ok": (" or not all(isinstance(k, int) for k in listed):", ":"),
    "V-sup-range-ok": ("        if out_of:", "        if False:"),
    "V-sup-listed-passed-ok": ("        if passed:", "        if False:"),
    "V-sup-unlisted-ok": ("        if unlisted:", "        if False:"),
    "V-sup-pw-any-set": ('        if not re.fullmatch(rf"ensemble-ll5d-{which}-\\d{{8}}T\\d{{6}}Z", spw.rsplit', '        if False and re.fullmatch(rf"ensemble-ll5d-{which}-\\d{{8}}T\\d{{6}}Z", spw.rsplit'),
    "V-sup-same-pw-ok": ('        if spw == pw or spw.rsplit("/", 1)[-1] == name:', "        if False:"),
    "V-sup-pw-basename-ok": (' or spw.rsplit("/", 1)[-1] == name:', ":"),
    "V-sup-extra-task-ok": ("        if extra:", "        if False:"),
    "V-sup-task-dirs-unscanned": ("        tasks_seen = {int(m[1]) for rel in named if (m := TASK_PATH.search(rel))}", "        tasks_seen = set()"),
    "V-sup-array-logs-unscanned": ("        tasks_seen |= {int(m[1]) for rel in named if (m := ARRAY_LOG.search(rel))}", "        pass"),
    "V-sup-sacct-unscanned": ('        tasks_seen |= {int(m[1]) for j in sacct if (m := re.fullmatch(', '        tasks_seen |= set() or {int(m[1]) for j in () if (m := re.fullmatch('),
    "V-sup-skipped-unscanned": ('HEADER_PATH = re.compile(r"^== (?:FILE|SKIPPED|TAIL|HEAD) ([^\\s:]+)", re.M)', 'HEADER_PATH = re.compile(r"^== (?:FILE|TAIL|HEAD) ([^\\s:]+)", re.M)'),
    "V-sup-end-rc-ignored": ("need(send == 0,", "need(True,"),
    "V-sup-sacct-absent-ok": ('need(sacct, "supplement:', 'need(True, "supplement:'),
    "V-sup-preflight-unbound": ('need(bound(spre, "preflight"), "supplement:', 'need(True, "supplement:'),
    "V-sup-preflight-any-plan": ('need(isinstance(splan, dict) and plan_sha is not None and splan.get("sha256") == plan_sha,', "need(True,"),
    "V-sup-preflight-any-ntasks": ('need(ssum.get("n_tasks") == n_tasks,', "need(True,"),
    "V-sup-preflight-any-per": ('need(ssum.get("members_per_task") == per,', "need(True,"),
    "V-sup-preflight-any-nmembers": ('need(ssum.get("n_members") == len(members),\n             f"supplement:', 'need(True,\n             f"supplement:'),
    "V-sup-first-unchecked": ('need(bound(sfirst, "first") and sfirst.get("plan") == splan,', "need(True,"),
    "V-sup-first-job-unchecked": ('             and fa.get("State", "").split()[:1] == ["COMPLETED"] and fa.get("ExitCode") == "0:0"\n', '\n'),
    "V-sup-prelude-code-any": ('need(rec.get("code") == mcode and rec.get("producer_commit")', 'need(True and rec.get("producer_commit")'),
    "V-sup-prelude-producer-any": ('and rec.get("producer_commit") == table.get("producer_commit"),\n                 f"supplement: {what}', ',\n                 f"supplement: {what}'),
    "V-sup-task-code-unbound": ('need(all(c == mcode for c in ct["codes"]),', "need(True,"),
    "V-sup-records-on-main-plan": ('"acct": sacct, "plan": splan, "argv": sbuild}', '"acct": sacct, "plan": plan, "argv": sbuild}'),
    "V-sup-reads-main-files": ('S2 = {"pw": spw, "files": sfiles, "manifest": smanifest,', 'S2 = {"pw": spw, "files": files, "manifest": smanifest,'),
    "V-sup-reads-main-sacct": ('"manifest": smanifest, "acct": sacct, "plan"', '"manifest": smanifest, "acct": acct, "plan"'),
    "V-sup-not-replaced": ('            per_task[k] = ([f"supplement: {f}" for f in tf], ct)', '            per_task[k] = per_task[k]'),
    "V-sup-unprefixed": ('[f"supplement: {f}" for f in tf]', "tf"),
    "V-sup-field-absent": ('        out["supplement"] = sup', "        pass"),
    "V-sup-tasks-format-any": ('            if not re.fullmatch(r"(0|[1-9][0-9]{0,3})(,(0|[1-9][0-9]{0,3})){0,7}", a.supplement_tasks):', "            if False:"),
    "V-sup-tasks-alone-ok": ("        if (a.supplement is None) != (a.supplement_tasks is None):", "        if False:"),
    "V-sup-not-rehashed": ('            spath, sraw, ssha = read_spec(a.supplement, "supplement")', '            spath = Path(a.supplement.rpartition(":")[0]); sraw = spath.read_bytes(); ssha = a.supplement.rpartition(":")[2]'),
    # read r1, blocker 4: the main path too: each record's Slurm row is its own role's array
    # the delta read r2 (2026-12-16)
    "V-sup-pending-range-unscanned": ('            if m := re.fullmatch(r"\\d+_\\[([^\\]]*)\\](?:\\..*)?", j):', '            if m := None:'),
    "V-sup-range-unreadable-ok": ('                    if not (a.isdigit() and (b == "" or b.isdigit())):', '                    if False:'),
    "V-sup-env-logs-unchecked": ("        if stray:", "        if False:"),
    "V-sup-sacct-whole-fetch": ("check_packing.sacct_rows(region)}", "check_packing.sacct_rows(stext)}"),
    "V-sup-first-id-unbound": (' and sfirst_id == [fid]\n', '\n'),
    # V-sup-first-step-ok RETIRED 12-16 (VM campaign ensbuild-sub-mut: SURVIVED): EQUIVALENT. sfirst_id holds only
    # "^first job ([0-9]+)$" matches, so sfirst_id == [fid] already refuses a non-digit fid (a step id 251.0); the
    # digits clause is a second guard that no input can reach alone. V-sup-first-id-unbound kills the binding.
    "V-sup-main-code-unbound": ('need(first.get("code") == mcode and all(c == mcode for _, ct in per_task for c in ct["codes"]),', "need(True,"),
    "V-sup-main-code-absent-ok": ('need(isinstance(mcode, dict) and mcode, "supplement:', 'need(True, "supplement:'),
    "V-nondict-preflight-crashes": ('    pre = pre if isinstance(pre, dict) else {}', '    pre = pre if pre is not None else {}'),
    "V-sup-nondict-first-crashes": ('            return d if isinstance(d, dict) else {}', '            return d if d is not None else {}'),
    "V-jobname-unchecked": ('            need(not sa or sa.get("JobName") == f"ensll5d_{which}_{role}",', '            need(True,'),
    # set new's argv check (DIR-RULING-LL5D-ARGV-1219)
    "A-argv-unchecked": ('need(exp is not None and row.get("member") == n and row.get("argv") == exp,', "need(True,"),
    "A-argv-unbuilt-ok": ('exp is not None and row.get("member") == n and row.get("argv") == exp,',
                          'row.get("member") == n and (exp is None or row.get("argv") == exp),'),
    "A-member-unchecked": ('exp is not None and row.get("member") == n and row.get("argv") == exp,',
                           'exp is not None and row.get("argv") == exp,'),
    "A-problem-unflagged": ('need(problem is None, f"set new\'s argv check: {problem}")', 'need(True, "")'),
    "A-sup-problem-unflagged": ('need(sproblem is None,', "need(True,"),
    "A-sup-main-builder": ('"plan": splan, "argv": sbuild}', '"plan": splan, "argv": build}'),
    "A-census-any-path": (' and c.get("path") == census["path"]\n', '\n'),
    "A-census-pass-unchecked": ('if not (isinstance(c, dict) and c.get("pass") is True and', 'if not (isinstance(c, dict) and'),
    "A-fixv-unflagged": ('    elif not (isinstance(fixv, dict) and isinstance(fixv.get("done"), dict)', '    elif False and (isinstance(fixv, dict) and isinstance(fixv.get("done"), dict)'),
    "A-role-ignored": ('        root = base / role / f"task-{k}"', '        root = base / "main" / f"task-{k}"'),
    "A-stat-ref-self": ('            ref = every[m["stat_reference"]]["name"]', '            ref = m["name"]'),
    "A-producer-other": ('    producer = base / "deploy" / f"producer-{table.get(\'producer_commit\')}"', '    producer = base / "deploy" / "producer"'),
    "A-launcher-no-gres": ('        return [*rll.SRUN, "--job-name"', '        return [*[x for x in rll.SRUN if x != "--gres=none"], "--job-name"'),
    "A-validation-checked-too": ('    if which != "new":\n        return (lambda role, k, m: None), None', '    if which == "validation":\n        return (lambda role, k, m: None), None'),
    "A-two-py-lines-ok": ("    if len(hits) != 1:\n        raise Refused(f\"sbatch_ll5d.sh names", "    if not hits:\n        raise Refused(f\"sbatch_ll5d.sh names"),
    "A-code-first-unbound": ('stale = sorted({*code_mismatch(first.get("code"), local), *code_mismatch', 'stale = sorted({*code_mismatch'),
    "A-code-pre-unbound": (', *code_mismatch((pre or {}).get("code"), local)})', '})'),
    # reverts read 1's BLOCKER 1 fix: the fix validation read from the plan's EMBEDDED copy again (the preflight's
    # code map kept, so only the fix-validation source changes)
    "A-fixv-from-plan-copy": ('build, problem = argv_builder(which, table, pre, pw, first, python)',
                              'build, problem = argv_builder(which, table, {**pre, "gates": (plan_doc or {}).get("gates")}, pw, first, python)'),
    "A-extra-attempts-ok": ('need(isinstance(atts, dict) and isinstance(got, list) and sorted(atts) == sorted(got),', 'need(True,'),
    "A-sup-main-preflight": ('argv_builder(which, table, spre, spw, sfirst, python)', 'argv_builder(which, table, pre, spw, sfirst, python)'),
    "A-code-rec-unbound": ('need(not stale, f"{rel}: its code digest map', 'need(True, f"{rel}: its code digest map'),
    "A-code-rec-stale-builds": ('exp = argv_of(role, k, by_name.get(n)) if not stale else None', 'exp = argv_of(role, k, by_name.get(n))'),
    "A-derive-no-run-pilot": ('(rll.mlt, "/make_launch_tables.py"), (rll.rp, "/run_pilot.py")):', '(rll.mlt, "/make_launch_tables.py")):'),
    "A-code-mismatch-never": ('    return sorted(f for f, d in local.items() if code.get(f) != d)', '    return []'),
    "A-relative-py-ok": ('re.findall(r"^PY=(/\\S+)(?:\\s|$)"', 're.findall(r"^PY=(\\S+)(?:\\s|$)"'),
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
