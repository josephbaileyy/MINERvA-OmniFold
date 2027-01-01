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
 "M5-debug-step-not-dry": ('stat_ref, dry=True, free=g.get("free"))', 'stat_ref, free=g.get("free"))'),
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

 # 2026-12-10, the director: --gres=none on every member step (pilot-c 62927881, §8 run 2 62951480) and the fetch's
 # packing check
 "GN1-default-lacks-gres-none": ('SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G", GRES_NONE]',
                                 'SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G"]'),
 "GN2-launch-no-refusal": ('    if GRES_NONE not in srun:\n        raise Refused(f"{name}', '    if False:\n        raise Refused(f"{name}'),
 "GN3-parse-no-refusal": ('    if GRES_NONE not in a.srun:\n        ap.error', '    if False:\n        ap.error'),
 "GN4-members-bypass-launch": ('before = cbind_digest(g, m)     # ruling (B): the module this member runs, sampled BEFORE its launch\n            proc, argv, files = launch(',
                               'before = cbind_digest(g, m)     # ruling (B): the module this member runs, sampled BEFORE its launch\n            proc, argv, files = rp.launch('),
 "GN5-debug-bypasses-launch": ('before = cbind_digest(g, m)     # ruling (B), ll5d-repin-r3: the module each debug cbind member runs\n            proc, argv, files = launch(',
                               'before = cbind_digest(g, m)     # ruling (B), ll5d-repin-r3: the module each debug cbind member runs\n            proc, argv, files = rp.launch('),
 "GN6-job-script-empties-the-launcher": ('A=(--pass "$PASS" --set', "A=(--srun-json '[]' --pass \"$PASS\" --set", "sbatch_ll5d.sh"),
 "PK1-gpu-step-passes": ('            if "gres/gpu" in r["AllocTRES"]:', '            if False:', "check_packing.py"),
 "PK2-tolerance-6": ("TOL_S = 5", "TOL_S = 6", "check_packing.py"),
 "PK3-spread-strict": ("good = spread <= TOL_S", "good = spread < TOL_S", "check_packing.py"),
 "PK4-partial-wave-passes": ("            elif size is not None and len(group) < size:", "            elif False:", "check_packing.py"),
 "PK5-ended-missing-wave-passes": ("                if live:\n                    lines.append(f\"--   {label}: not reached",
                                   "                if True:\n                    lines.append(f\"--   {label}: not reached", "check_packing.py"),
 "PK6-no-record-needed": ("        if not live and rec is None:", "        if False:", "check_packing.py"),
 "PK7-record-names-unchecked": ("                if not set(got) <= want or len(set(got)) != len(got):", "                if False:", "check_packing.py"),
 "PK8-extra-steps-pass": ("        if count is not None and len(steps) > count:", "        if False:", "check_packing.py"),
 "PK9-every-step-young": ('        return 0 <= int(row.get("ElapsedRaw", "")) <= TOL_S', "        return True", "check_packing.py"),
 "PK10-failed-is-live": ('LIVE = ("RUNNING", "COMPLETING",', 'LIVE = ("FAILED", "RUNNING", "COMPLETING",', "check_packing.py"),
 "PK11-nothing-checked-passes": ("    if ok and not checked:", "    if False:", "check_packing.py"),
 "PK12-lanes-5": ("LANES = 4  ", "LANES = 5  ", "check_packing.py"),
 "PK13-repeat-counts-as-main": ('count = 1 if kind == "repeat" else', 'count =', "check_packing.py"),
 "PK14-record-waves-unchecked": ("        if waves != want:", "        if False:", "check_packing.py"),
 "PK15-young-in-ended-job": ("                if live and all(young(r) for r in group):", "                if all(young(r) for r in group):", "check_packing.py"),
 # the LL5D pilot-part smoke 62995317 (proposal for LR, 2026-12-11): rerun-check gets the member's own manifest row
 "C-rerun-whole-class-manifest": ('"cbind-check", "--remade", str(out), "--saved", str(saved),\n                         "--manifest", str(one),',
                                  '"cbind-check", "--remade", str(out), "--saved", str(saved),\n                         "--manifest", str(wrapper / table["rerun_manifest"]),'),
 "C-rerun-row-count-any": ("        if len(rows) != 1:      # a failed member", "        if not rows:      # a failed member"),
 # the KNOWN_ISSUES 113 re-pin (the director, 2026-12-12): sparse deploy, sets and routes, fixval-check, RS5's gates
 "Q-sparse-not-called": ('    check_sparse(wrapper, a.producer)\n', ''),
 "Q-sparse-missing-ok": ('    if missing:\n        raise Refused(f"the sparse deploy lacks', '    if False:\n        raise Refused(f"the sparse deploy lacks'),
 "Q-sparse-symlink-ok": ('ok = stat.S_ISREG(os.lstat(root / rel).st_mode)', 'ok = (root / rel).exists()'),
 "Q-sparse-abs-ok": ('        if rel.startswith("/") or ".." in Path(rel).parts:', '        if False:'),
 "S-refree-any-set": ('    if (member["route"] == "refree") != (member["set"] == "new"):', '    if False:'),
 "S-validation-any": ('    if which == "validation" and ({m["product"]: m["route"] for m in out} != mlt.VALIDATION_SET', '    if False and ({m["product"]: m["route"] for m in out} != mlt.VALIDATION_SET'),
 "S-route-any": ('    if any(m["route"] not in mlt.SET_ROUTES[which] for m in out):', '    if False:'),
 "S-unknown-route-ok": ('    if member["route"] not in ("cbind", "refree", *mlt.FIXED_ROUTES):', '    if False:'),
 "S-no-class": ('        cmd += ["--class", member["klass"], "--fix-files"', '        cmd += ["--fix-files"'),
 "S-fix-cbind-wrapper": ('str(wrapper / (FIX_WRAPPER if fixed else CBIND_WRAPPER))', 'str(wrapper / CBIND_WRAPPER)'),
 "C-fix-uses-cbind-check": ('            if member["route"] == "cbind":\n                pre = cbind_digest(g, member)\n                check = [str(wrapper / CBIND_WRAPPER), "cbind-check"',
                            '            if True:\n                pre = cbind_digest(g, member)\n                check = [str(wrapper / CBIND_WRAPPER), "cbind-check"'),
 "C-fixval-wrong-npz-sha": ('"--expect-npz-sha256", table["reads_receipted"][files["--npz"]]["sha256"]',
                            '"--expect-npz-sha256", table["reads_receipted"][files["--bkg"]]["sha256"]'),
 "C-checks-serial": ('checks = list(pool.map(one, running))', 'checks = [one(r) for r in running]'),
 "V-not-wired": ('    if which != "validation":                   # production needs', '    if False:                   # production needs'),
 "V-purge-never": ('scratch=scratch if slurm else None)', 'scratch=None)'),
 "V-set-any": ('and v.get("set") == "validation" and v.get("verdict") == "PASS"', 'and v.get("verdict") == "PASS"'),
 "V-products-any": ('    if sorted(products) != names:', '    if False:'),
 "V-records-any": ('    if roles != {(n, role) for n in names for role in ("main", "repeat")} or len(records) != 2 * len(names):', '    if False:'),
 "V-purge-hash-skip": ('if not regular or rp.sha256_file(path) != f["sha256"]:', 'if not regular:'),
 "V-purge-any-dir": ('            if pw is None or not re.fullmatch(r"ensemble-ll5d-validation-\\d{8}T\\d{6}Z", pw.name) \\',
                     '            if False \\'),
 "T-step-any-wrapper": ('rest[0].endswith(("/ensemble/fixval/ens_ll5d_cbind.py", "/ensemble/fixval/ens_ll5d_fix.py"))', 'rest[0].endswith(".py")', "ll5d_step.py"),
 "P-validation-job-unknown": ('dbg_(?P<dset>rerun|new|validation)|_(?P<set>rerun|new|validation)_', 'dbg_(?P<dset>rerun|new)|_(?P<set>rerun|new)_', "check_packing.py"),
 "Q-sparse-wrapper-unchecked": ("for listed, root in ((SPARSE_REQUIRED, producer), (SPARSE_WRAPPER, wrapper)):",
                                 "for listed, root in ((SPARSE_REQUIRED, producer),):"),
 "Q-sparse-wrapper-in-producer": ("(SPARSE_WRAPPER, wrapper)):", "(SPARSE_WRAPPER, producer)):"),
 'G-validation-plan-copy-unchecked': ('        raise Refused("validation_pass: the plan\'s fix_validation is not the verdict\'s (set new\'s passes read the plan\'s copy)")', '        pass'),   # KNOWN_ISSUES 121
 'G-validation-not-canonical': ('raise Refused("validation_pass: a product or record is not at its canonical path in the verdict\'s PW")', 'pass'),
 'G-validation-any-pw': ('raise Refused(f"validation_pass: the verdict\'s PW {pw!r} is not an ensemble-ll5d-validation-<UTC> path")', 'pass'),
 'P-validation-dup-row': ('                                  or len(out) != len(mlt.VALIDATION_SET)):', '                                  or False):'),
 'W-check-exception-escapes': ('            except Exception as exc:                                    # noqa: BLE001 (recorded, then FAIL)', '            except ZeroDivisionError as exc:'),
 'W-check-concurrency-ignored': ('ThreadPoolExecutor(max_workers=g["plan"]["check_concurrency"])', 'ThreadPoolExecutor(max_workers=rp.LANES)'),
 'W-check-concurrency-unbounded': ('            and 1 <= s["check_concurrency"] <= rp.LANES\n', '            and 1 <= s["check_concurrency"]\n'),
 # set new in the re-pin (the director, 2026-12-12): repeat floor, census first (D03 b), refree argv, repo-relative
 # roster argv (D03 a), the step's deploy root, RS5's stat-1 fix validation
 "RT-floor-2nTL": ('need = n_tasks * (tl_hours(s["time_limit"]) + tl_hours(s["repeat_time_limit"]))', 'need = n_tasks * (tl_hours(s["time_limit"]) + tl_hours(s["time_limit"]))'),
 "RT-floor-no-repeat": ('need = n_tasks * (tl_hours(s["time_limit"]) + tl_hours(s["repeat_time_limit"]))', 'need = n_tasks * (tl_hours(s["time_limit"]))'),
 "CE-first-census-not-checked": ('            g["free"] = {"census": first_census(a, first), "validation"', '            g["free"] = {"census": (first.get("dir_census") or {}), "validation"'),
 "CE-census-failed-ok": ('    if not (isinstance(c, dict) and c.get("pass") is True and c.get("path") == str(path)', '    if not (isinstance(c, dict) and c.get("path") == str(path)'),
 "CE-census-other-path-ok": ('c.get("pass") is True and c.get("path") == str(path)', 'c.get("pass") is True'),
 "CE-census-bytes-unchecked": ('    if got != c["sha256"]:\n        raise Refused(f"set new: the directory census', '    if False:\n        raise Refused(f"set new: the directory census'),
 "CE-census-symlink-ok": ('got = rp.sha256_file(path) if stat.S_ISREG(os.lstat(path).st_mode) else None', 'got = rp.sha256_file(path)'),
 "CE-first-no-census": ('    if a.set == "new":\n        rec["dir_census"] = run_census(g, root / CENSUS)\n', '    if False:\n        rec["dir_census"] = run_census(g, root / CENSUS)\n'),
 "CE-census-not-in-pass-all": ('        rec["checks"]["dir_census"] = rec["dir_census"]["pass"]', '        pass'),
 "CE-census-error-passes": ('        return {"pass": False, "path": str(out), "error"', '        return {"pass": True, "path": str(out), "error"'),
 "CE-debug-census-fail-runs": ('        if not record["dir_census"]["pass"]:\n            print(f"debug: the directory census FAILED', '        if False:\n            print(f"debug: the directory census FAILED'),
 "RF-no-dir-census": ('                "--dir-census", census["path"], "--expect-dir-census-sha256", census["sha256"],\n', ''),
 "RF-no-roster": ('                "--roster", str(wrapper / ns["roster"]["path"]), "--expect-roster-sha256", ns["roster"]["sha256"],\n', ''),
 "RF-no-validation-rerun": ('                "--validation-rerun", val["fixval"]["path"],\n                "--expect-validation-rerun-sha256", val["fixval"]["sha256"],\n', ''),
 "RF-absolute-writer-argv": ('        return [*cmd, "--", *writer_argv(table, None, member, out)]', '        return [*cmd, "--", *writer_argv(table, wrapper, member, out)]'),
 "RF-no-free-ok": ('        if not free or stat_ref is None:', '        if False:'),
 "RF-stat-ref-absolute": ('    return None if member["set"] == "new" else wrapper', '    return wrapper', "make_launch_tables.py"),
 "RO-roster-absolute": ('                                 cap.argv_sha256(writer_argv(table, None, m, "/out")))))', '                                 cap.argv_sha256(writer_argv(table, "/deploy", m, "/out")))))', "make_launch_tables.py"),
 "RO-out-dependence-unchecked": ('        raise Refused("a roster argv sha depends on --out")', '        pass', "make_launch_tables.py"),
 "RO-roster-class-any": ('    if val.get("set") != "validation" or val.get("route") != "validation" or not klass:', '    if not klass:', "make_launch_tables.py"),
 "DR-no-chdir": ('    os.chdir(root)\n', '', "ll5d_step.py"),
 "DR-any-root": ('    if not p.is_absolute() or root is None or p.parents[up - 1] != root / "nd-unfolding" \\', '    if root is None \\', "ll5d_step.py"),
 "FV-member-any": ('    if val_m is None or fv.get("member") != val_m["name"] or not all(', '    if val_m is None or not all('),
 "FV-path-any": ('    if not (str(done.get("path")).startswith(f"{base}/{val_m[\'name\']}/")', '    if False and (str(done.get("path")).startswith(f"{base}/{val_m[\'name\']}/")'),
 "FV-not-purge-checked": ('    files += [done, fixval]\n', ''),
 "FV-plan-validation-unused": ('"validation": g["plan"]["gates"]["validation_pass"]["fix_validation"]}', '"validation": {"done": {"path": "/x", "sha256": "0" * 64}, "fixval": {"path": "/x", "sha256": "0" * 64}}}'),
 # route cbind: tier3's CBindMode (the director's option A, 2026-12-12)
 "CB-no-class": ('        cmd += ["--class", member["klass"]]\n', '        pass\n'),
 "CB-no-class-ok": ('        if not member.get("klass"):\n            raise Refused(f"{member[\'name\']}: a cbind member with no release class")', '        if False:\n            raise Refused(f"{member[\'name\']}: a cbind member with no release class")'),
 "CB-run-plain-wrapper": ('str(wrapper / (FIX_WRAPPER if fixed else CBIND_WRAPPER))', 'str(wrapper / (FIX_WRAPPER if fixed else "nd-unfolding/ensemble/ens_ll5d_b.py"))'),
 "CB-check-plain-rerun": ('check = [str(wrapper / CBIND_WRAPPER), "cbind-check"', 'check = [str(wrapper / "nd-unfolding/ensemble/ens_ll5d_b.py"), "rerun-check"'),
 "CB-step-plain-b-ok": ('rest[0].endswith(("/ensemble/fixval/ens_ll5d_cbind.py", "/ensemble/fixval/ens_ll5d_fix.py"))', 'rest[0].endswith(("/ensemble/ens_ll5d_b.py", "/ensemble/fixval/ens_ll5d_cbind.py", "/ensemble/fixval/ens_ll5d_fix.py"))', "ll5d_step.py"),
 "CB-table-no-class": ('        if m["route"] in (*FIXED_ROUTES, "cbind"):', '        if m["route"] in FIXED_ROUTES:', "make_launch_tables.py"),
 "PC-not-called": ('    check_producer_commit(table, a.producer)\n', ''),
 "PC-head-any": ('    if head.returncode != 0 or head.stdout.strip() != table["producer_commit"]:', '    if head.returncode != 0:'),
 "PC-dirty-ok": ('    if dirty.returncode != 0 or dirty.stdout.strip():', '    if dirty.returncode != 0:'),
 "PC-untracked-dirty": ('"--untracked-files=no", "--no-renames")', '"--untracked-files=all", "--no-renames")'),
 "PC-parent-unchecked": ('    if git("cat-file", "-e", f"{table[\'producer_commit\']}^1^{{commit}}").returncode != 0:', '    if False:'),
 # ll5d-repin-r2 BLOCKER B2: the first step's census is read under launch-run.json["first"]
 "CE-census-top-level": ('    c = (first.get("first") if isinstance(first.get("first"), dict) else {}).get("dir_census")',
                         '    c = first.get("dir_census")'),
 "CE-census-either-level": ('    c = (first.get("first") if isinstance(first.get("first"), dict) else {}).get("dir_census")',
                            '    c = (first.get("first") if isinstance(first.get("first"), dict) else {}).get("dir_census") or first.get("dir_census")'),
 # ruling (B): ens_ll5d_cbind.py out of CODE_FILES; its digest a row of the plan's cbind_allow, per cbind member
 "AL-module-in-code-files": ('              "nd-unfolding/ensemble/fixval/ens_identity.py",\n',
                             '              "nd-unfolding/ensemble/fixval/ens_identity.py", "nd-unfolding/ensemble/fixval/ens_ll5d_cbind.py",\n'),
 "AL-gate-not-called": ('    cbind_sha = cbind_gate(plan if plan_ref else json.loads((wrapper / PKG / "plan.json").read_bytes()), wrapper,\n                           members)',
                        '    cbind_sha = None'),
 "AL-debug-uses-no-plan": ('    cbind_sha = cbind_gate(plan if plan_ref else json.loads((wrapper / PKG / "plan.json").read_bytes()), wrapper,',
                           '    cbind_sha = cbind_gate(plan if plan_ref else {"cbind_allow": ["COMMITTED"]}, wrapper,'),
 "AL-any-digest": ('    if digest not in cbind_allow(plan, wrapper):', '    if not cbind_allow(plan, wrapper):'),
 "AL-every-set": ('    if not any(m["route"] == "cbind" for m in members):\n        return None\n    digest',
                  '    if False:\n        return None\n    digest'),
 "AL-empty-ok": ('    if not (isinstance(rows, list) and rows):\n        raise Refused(f"UNBOUND: plan {CBIND_ALLOW}',
                 '    if not isinstance(rows, list):\n        raise Refused(f"UNBOUND: plan {CBIND_ALLOW}'),
 "AL-pr-bool-ok": ('and isinstance(r.get("pr"), int) and not isinstance(r.get("pr"), bool) and r["pr"] > 0',
                   'and isinstance(r.get("pr"), int) and r["pr"] > 0'),
 "AL-pr-unchecked": ('                and isinstance(r.get("pr"), int) and not isinstance(r.get("pr"), bool) and r["pr"] > 0\n', '\n'),
 "AL-merge-unchecked": ('                and re.fullmatch(r"[0-9a-f]{40}", str(r.get("merge_commit")))):', '                ):'),
 "AL-read-unchecked": ('        committed(wrapper, r.get("read"), f"plan {CBIND_ALLOW} {r[\'sha256\'][:12]} read")\n', ''),
 "AL-duplicate-ok": ('    if len(out) != len(rows):\n        raise Refused(f"plan {CBIND_ALLOW} names a digest twice")', '    pass'),
 "AL-digest-not-recorded": ('            if before is not None:\n                record["attempts"][m["name"]]["cbind_sha256"] = before\n            running.append((m, out, proc, files, time.monotonic()))\n        for m, out, proc, files, started in running:\n            code = proc.wait()\n            for fh in files:\n                fh.close()\n            row = record["attempts"][m["name"]]\n            row.update(rc=code,',
                            '            if False:\n                record["attempts"][m["name"]]["cbind_sha256"] = before\n            running.append((m, out, proc, files, time.monotonic()))\n        for m, out, proc, files, started in running:\n            code = proc.wait()\n            for fh in files:\n                fh.close()\n            row = record["attempts"][m["name"]]\n            row.update(rc=code,'),
 "AL-recorded-from-gate": ('            before = cbind_digest(g, m)     # ruling (B): the module this member runs, sampled BEFORE its launch',
                           '            before = g.get("cbind_sha256") if m["route"] == "cbind" else None'),
 "AL-check-not-failing": ('                chk["pass"] = chk.get("pass") is True and chk["cbind_sha256"]', '                pass'),
 # ll5d-repin-r2 MAJOR: deploy_delta parity, the deploy's own ens_ll5d_cbind.deploy_delta run on the producer
 "DD-not-called": ('    delta = check_deploy_delta(wrapper, a.producer, a.python, members)\n', '    delta = None\n'),
 "DD-every-set": ('    if not any(m["route"] == "cbind" for m in members):\n        return None\n    r = subprocess',
                  '    if False:\n        return None\n    r = subprocess'),
 "DD-rc-ignored": ('json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else None',
                   'json.loads(r.stdout.strip().splitlines()[-1])'),
 "DD-pass-truthy": ('    if not (isinstance(out, dict) and out.get("pass") is True):\n        last',
                    '    if not (isinstance(out, dict) and out.get("pass")):\n        last'),
 "DD-any-dict": ('    if not (isinstance(out, dict) and out.get("pass") is True):\n        last', '    if not isinstance(out, dict):\n        last'),
 "DD-on-the-wrapper": ('str((wrapper / CBIND_WRAPPER).parent), str(producer)]', 'str((wrapper / CBIND_WRAPPER).parent), str(wrapper)]'),
 # ll5d-repin-r3 BLOCKER: the module sampled before launch, after the step, around cbind-check; the debug receipt bound
 "R3-run-after-not-sampled": ('            if m["route"] == "cbind":       # and again after its step ended\n                row["cbind_sha256_after"] = cbind_digest(g, m)',
                              '            if m["route"] == "cbind":       # and again after its step ended\n                row["cbind_sha256_after"] = row.get("cbind_sha256")'),
 "R3-after-not-compared": ('                chk["cbind_sha256"] = (cbind_same(g, row.get("cbind_sha256"), row.get("cbind_sha256_after"))',
                           '                chk["cbind_sha256"] = (cbind_same(g, row.get("cbind_sha256"))'),
 "R3-at-check-ignored": ('                                       and chk.get("cbind_sha256_at_check") is True)', '                                       )'),
 "R3-check-not-resampled": ('                res["cbind_sha256_at_check"] = cbind_same(g, pre, cbind_digest(g, member))',
                            '                res["cbind_sha256_at_check"] = cbind_same(g, pre)'),
 "R3-same-any": ('    return bool(g.get("cbind_sha256")) and all(d == g["cbind_sha256"] for d in digests)',
                 '    return bool(g.get("cbind_sha256")) and len(set(digests)) == 1'),
 "R3-debug-after-not-compared": ('                row["cbind_ok"] = cbind_same(g, row["cbind_sha256"], row["cbind_sha256_after"])',
                                 '                row["cbind_ok"] = cbind_same(g, row["cbind_sha256"])'),
 "R3-debug-stop-skipped": ('                if not row["cbind_ok"]:\n                    row["verdict"] = "STOP"', '                if False:\n                    row["verdict"] = "STOP"'),
 "R3-gate-receipt-digest-any": ('    checks["cbind"] = (d.get("cbind_sha256") == want\n', '    checks["cbind"] = (True\n'),
 "R3-gate-attempts-unchecked": ('                       and all(r.get("cbind_sha256") == want and r.get("cbind_sha256_after") == want\n                               and r.get("cbind_ok") is True for r in rows.values() if "cbind_sha256" in r))',
                                '                       )'),
 "R3-gate-attempt-after-unchecked": ('and r.get("cbind_sha256_after") == want\n', '\n'),
 "R3-gate-cbind-not-failing": ('    checks["cbind"] = (', '    _unused = ('),
 # ll5d-repin-r3 MAJOR: the allow-list before the gate child imports the module
 "R3-delta-before-allow": ('    cbind_sha = cbind_gate(plan if plan_ref else json.loads((wrapper / PKG / "plan.json").read_bytes()), wrapper,\n                           members)\n    delta = check_deploy_delta(wrapper, a.producer, a.python, members)\n',
                           '    delta = check_deploy_delta(wrapper, a.producer, a.python, members)\n    cbind_sha = cbind_gate(plan if plan_ref else json.loads((wrapper / PKG / "plan.json").read_bytes()), wrapper,\n                           members)\n'),
 # the end-of-pass deploy re-check
 "R3-deploy-recheck-any": ('    return record["deploy_commit_after"] == record.get("deploy_commit")', '    return True'),
 "R3-deploy-recheck-not-called-main": ('        ok &= deploy_unchanged(g, record)\n', ''),
 "R3-deploy-recheck-not-called-debug": ('            record["pass_all"] &= deploy_unchanged(g, record)\n', ''),
 # the director's FOLD (2026-12-13): #2140's row in the committed plan.json
 "FOLD-2140-digest-one-hex": ('"sha256": "4b5dc7a6f9ab96169ad44c00f3c9c078e1889107fe9a22d73837ebcc99bdf613"',
                              '"sha256": "4b5dc7a6f9ab96169ad44c00f3c9c078e1889107fe9a22d73837ebcc99bdf614"', "plan.json"),
 "FOLD-2140-row-for-2131s": ('"pr": 2140, "merge_commit"', '"pr": 2131, "merge_commit"', "plan.json"),
}
# KNOWN_ISSUES 121: the fix changes code_digests, so until the NERSC re-validation lands, exactly these two tests
# refuse the COMMITTED verdict on C-SAMECODE. With --known-samecode (opt-in, first argument after the copy) the
# baseline must fail with exactly these two ERRORs, each a C-SAMECODE refusal, and a mutant is KILLED only when its
# FAIL/ERROR set differs from them (a mutant that makes them pass is killed too). Without the flag nothing changes.
KNOWN_SAMECODE = frozenset({
    "ERROR: test_the_committed_rerun_class_pass_holds_on_the_committed_verdict "
    "(__main__.PilotPartGate.test_the_committed_rerun_class_pass_holds_on_the_committed_verdict)",
    "ERROR: test_the_committed_validation_pass_holds_on_the_committed_verdict "
    "(__main__.PilotPartGate.test_the_committed_validation_pass_holds_on_the_committed_verdict)"})
SAMECODE_REFUSALS = ("rerun_class_pass: not a PASS of set rerun on this table, producer and code (C-SAMECODE)",
                     "validation_pass: not a PASS of set validation on this table, producer and code (C-SAMECODE)")
args = sys.argv[2:]
KNOWN = bool(args) and args[0] == "--known-samecode"
ONLY = set(args[1:] if KNOWN else args)                   # optional: run only these mutants (the baseline always runs)
if ONLY - set(MUTANTS):
    sys.exit(f"unknown mutants: {sorted(ONLY - set(MUTANTS))}")
EXPECTED = KNOWN_SAMECODE if KNOWN else frozenset()


def fail_set(r):
    return frozenset(l for l in (r.stdout + r.stderr).splitlines() if l.startswith(("FAIL:", "ERROR:")))


base = subprocess.run([sys.executable, "-B", "test_ll5d_launch.py"], cwd=D, capture_output=True, text=True, timeout=600)
if KNOWN:
    if fail_set(base) != EXPECTED or not base.returncode or not all(m in base.stderr for m in SAMECODE_REFUSALS):
        sys.exit("BASELINE FAILS on the copy: not exactly the two KNOWN_ISSUES 121 C-SAMECODE errors\n"
                 + "\n".join(sorted(fail_set(base))))
elif base.returncode:
    sys.exit("BASELINE FAILS on the copy: no mutant is meaningful")
out = ["BASELINE PASS (exactly the two KNOWN_ISSUES 121 C-SAMECODE errors)" if KNOWN else "BASELINE PASS"]
for name, (old, new, *fname) in MUTANTS.items():          # a third field names another file (default the driver)
    if ONLY and name not in ONLY:
        continue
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
    killed = fail_set(r) != EXPECTED if KNOWN else bool(r.returncode)
    shown = sorted(fail_set(r) ^ EXPECTED) if KNOWN else fails
    out.append(f"{'KILLED' if killed else 'SURVIVED'} {name} [{f.name}]: " + (shown[0] if shown else "tests passed"))
print("\n".join(out))
print(f"killed {sum(l.startswith('KILLED') for l in out)} of {len(ONLY) if ONLY else len(MUTANTS)}")
