"""Mutation check of test_final_c.py: one planted defect per rule of make_final_c.py and the files it writes.

Each mutation edits make_final_c.py (or a written file) IN PLACE, regenerates the package with the mutated generator
where the defect lives there (a generation that refuses is recorded and the named test still runs), and runs the ONE
named test, which must fail. Every file of this directory is snapshotted first and restored byte for byte after each
mutation, and again at exit. The run ends by checking every file against the snapshot and running ``make_final_c.py
--check``. Exit 0 only if the unmutated suite runs all EXPECTED_TESTS and passes, every mutation is killed by its
named test, and the package is restored. Run from the repository checkout:

    python3 -I -B mutants_final_c.py
"""
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GEN, TEST = HERE / "make_final_c.py", HERE / "test_final_c.py"
EXPECTED_TESTS = 46
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

SC = "check_smoke_receipt_f.py"
# (label, file, old, new, the test that must fail); file "gen" (or a pinned checker) regenerates after the edit
MUTATIONS = [
    ("the carrier lacks the fifth root", "gen",
     'return cmd[:i] + ["--input-root", PERIODS_ROOT] + cmd[i:]', "return cmd",
     "InputRoots.test_carrier_carries_the_five"),
    ("the derived root check keeps pilot-c's four roots", "gen",
     """f"{STAGE}/inputs-flux", f"{STAGE}/inputs-periods"]\\n', 1),""", """f"{STAGE}/inputs-flux"]\\n', 1),""",
     "InputRoots.test_five_roots_refuse_pilot_cs_four"),
    ("the login calls pilot-c's four-root check", "gen",
     """'"$PYL" -I -B "$W/$HF/check_input_roots_f.py" "${TF[@]}"', 1),""", """'"$PYL" -I -B "$W/$HC/check_input_roots.py" "${TF[@]}"', 1),""",
     "DerivedDiffs.test_node_code_is_pilot_cs"),
    ("the table producers are not deployed", "gen",
     """         'c |= {t["table"]["producer_commit"] for t in d if t.get("table")}\\n', 1),""", "         '', 1),",
     "Producers.test_table_producer_is_deployed"),
    ("submit-p needs only the smoke", "gen",
     '"2.0", "01:00:00", ("smoke", "smoke-p")),', '"2.0", "01:00:00", ("smoke",)),',
     "SmokeGate.test_each_submit_needs_its_smokes"),
    ("p-only needs no smoke", "gen", '"2.0", "01:00:00", ("smoke-p",)),', '"2.0", "01:00:00", ()),',
     "SmokeGate.test_each_submit_needs_its_smokes"),
    # the director's ruling on read 1 (2), and delta read 2 (1): the pinned receipt checker binds each verdict to its job
    ("the gate does not check the checker's pin", "gen", '  [ "${sc%% *}" = @SC_SHA@ ] ||', "  true ||",
     "SmokeGate.test_a_checker_off_its_pin_refuses"),
    ("two lines for one kind are accepted", SC, "if len(mine) != 1 or len(lines) != 1:", "if len(lines) < 1:",
     "SmokeGate.test_another_m_or_uncommitted_refuses"),
    ("the receipt is read from the working tree", SC, 'blob = git(top, "cat-file", "blob", f"{head}:{rp}")',
     'blob = open(f"{top}/{rp}", "rb").read()', "SmokeGate.test_the_receipt_must_be_the_cited_blob_of_head"),
    ("a receipt off the cited sha is accepted", SC, "if hashlib.sha256(blob).hexdigest() != want:", "if False:",
     "SmokeGate.test_the_receipt_must_be_the_cited_blob_of_head"),
    ("a FETCH-ERROR is accepted", SC, 'if "FETCH-ERROR" in text:', "if False:",
     "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("the fetch's rc is not checked", SC, 'if not re.fullmatch(r"end=\\S+ rc=0", text.rstrip(', 'if False and not re.fullmatch(r"end=\\S+ rc=0", text.rstrip(',
     "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("one job id may serve both passes", SC, ' or ids["main"] == ids["repeat"]:', ":",
     "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("the sacct row is not checked", SC, 'if not re.search(rf"^{jid}\\|{re.escape(prefix)}_{p}\\|COMPLETED\\|0:0\\|", text, flags=re.M):',
     "if False:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a log section's sha and size are not checked", SC, "if hashlib.sha256(content).hexdigest() != h or len(content) != int(n):",
     "if False:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a log need not open with its own job", SC, 'if not log_lines or not re.match(rf"host=\\S+ node=\\S+ job={jid} pass={p} ", log_lines[0]):',
     "if not log_lines:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a log need not be at M", SC, 'for want_line in (f"wrapper head={m} porcelain=[]", ', 'for want_line in (',
     "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("C-REPEAT may sit in the main log", SC, '*(["C-REPEAT PASS"] if p == "repeat" else [])', '*([] if p == "repeat" else [])',
     "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a FAIL or nonzero rc in a log is accepted", SC,
     'if any(re.match(r"(pilot (main|repeat)|C-REPEAT): FAIL|C-REPEAT FAIL|run_pilot rc=(?!0$)", x) for x in log_lines):',
     "if False:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("the waves need not be the roster", SC, 'if got != sorted(roster.split(",")) or any(', "if any(",
     "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("the carrier keeps pilot-c's attempts", "gen", '    doc["attempts"] = []\n', "\n",
     "Separable.test_carrier_has_no_attempts"),
    ("the smoke is two waves", "gen", '            a["wave"] = 2\n', '            a["wave"] = 3\n',
     "Separable.test_smoke_is_one_wave"),
    ("the P modes do not stop without a receipt", "gen",
     """             '[ -n "$TABLES" ] || { echo "STOP mode $MODE has no tables (P is not staged: no committed stage receipt at generation)"; exit 2; }\\n')""",
     "             '')", "Separable.test_p_modes_stop_without_a_receipt"),
    ("submit has no carrier", "gen", '"SUBMIT": f"{final} {spec(CARRIER)}",', '"SUBMIT": f"{final}",',
     "Separable.test_submit_and_smoke_load_without_p"),
    ("p-only carries two table entries", "gen", '"PONLY": per or "",', '"PONLY": f"{per} {spec(CARRIER)}" if per else "",',
     "PeriodTables.test_every_roster_loads"),
    ("P's --out is not re-pointed", "gen", 'out: "$OUT/product"}', 'out: out}',
     "PeriodTables.test_p_argv_is_the_launchers_child"),
    ("P's background is staged under another name", "gen",
     '"lat_bkg": f"{PERIODS_ROOT}/lat_ALL_bkg.npz",', '"lat_bkg": f"{PERIODS_ROOT}/lat_zero_bkg.npz",',
     "PeriodTables.test_p_argv_is_the_launchers_child"),
    ("C-PINS against the meta is not checked", "gen",
     'if pins != (meta.get("input_npz_sha256"), meta.get("bkg_dump_sha256")):', "if False:",
     "PeriodTables.test_input_pins_off_the_meta_refuse"),
    ("P's code digests are not checked at the deploy", "gen",
     "if path not in files or sha(git_show(P_PRODUCER, path)) != digest:", "if path not in files:",
     "PeriodTables.test_code_digest_off_the_deploy_refuses"),
    ("a staged digest off the spec is accepted", "gen", 'if rows[path]["sha256"] != STAGED_SHA[key]:', "if False:",
     "PeriodTables.test_a_staged_digest_off_the_spec_refuses"),
    ("P's table step runs at m1's producer", "gen",
     '"table": {"path": "table/lat_ALL.table.npz", "producer_commit": P_PRODUCER,',
     '"table": {"path": "table/lat_ALL.table.npz", "producer_commit": pc["table"]["producer_commit"],',
     "PeriodTables.test_p_reads_and_reference_are_inside_the_fifth_root"),
    ("a mode reuses pilot-c's work dir", "gen", '"ensemble-final-20261211",', '"ensemble-pilot-c-20261209",',
     "Generator.test_work_dirs_and_prefixes_are_fresh_and_distinct"),
    ("a smoke runs on regular QOS", "gen", '"debug",   "1.0", "00:30:00", ()),\n    "smoke-p"', '"regular", "1.0", "00:30:00", ()),\n    "smoke-p"',
     "Generator.test_rosters_are_the_directors"),
    ("the fetch forgets a kind", "gen",
     'cases = "".join(f"  {mode}) PW=/pscratch/sd/j/josephrb/{pw} ;;\\n" for mode, (_, pw, *_r) in MODES.items())',
     'cases = "".join(f"  {mode}) PW=/pscratch/sd/j/josephrb/{pw} ;;\\n" for mode, (_, pw, *_r) in list(MODES.items())[:-1])',
     "DerivedDiffs.test_fetch_and_login_know_every_mode"),
    ("an unlisted change in the launcher", "connect_f.sh", "WALL=1800", "WALL=1900",
     "DerivedDiffs.test_only_allowlisted_lines_differ"),
    ("the launcher pins the fetch as the login", "gen",
     'out.update({LOGIN: login, FETCH: fetch, LAUNCHER: launcher_src(sha(login), sha(fetch)).encode()})',
     'out.update({LOGIN: login, FETCH: fetch, LAUNCHER: launcher_src(sha(fetch), sha(fetch)).encode()})',
     "DerivedDiffs.test_launcher_pins_the_login_and_fetch"),
    # codex-school read 1's fixes
    ("the receipt's digest is not checked against the pin", "gen", "if sha(blob) != P_RECEIPT_SHA:", "if False:",
     "Receipt.test_a_receipt_off_the_pin_refuses"),
    ("the receipt is not bound in the login's SUMS", "gen",
     "        files[P_RECEIPT_REL] = P_RECEIPT_SHA     # the login verifies the receipt's blob at M (read 1, finding 4)\n",
     "        pass\n", "Receipt.test_the_committed_receipt_is_the_approved_blob_and_bound"),
    ("P's argv is not compared with the B-roster", "gen", "    if argv != b_roster_argv():", "    if False:",
     "Receipt.test_an_argv_off_the_b_roster_refuses"),
    ("the launcher is read from the working tree", "gen",
     '(tmp / "fd_ct_period_inputs.py").write_bytes(git_show(P_PRODUCER, LAUNCHER_REL))',
     '(tmp / "fd_ct_period_inputs.py").write_bytes((ND / "fd_ct_period_inputs.py").read_bytes())',
     "Receipt.test_the_launcher_is_the_deploys_blob_not_the_working_tree"),
    ("the table-step code pins are not checked", "gen", "    table_code_pins()\n    argv = p_argv()", "    argv = p_argv()",
     "Receipt.test_a_table_code_pin_off_the_wrapper_refuses"),
    ("a flux row is admitted", "gen", "    if pc_make.flux_scheduled(*docs):", "    if False:",
     "Receipt.test_a_flux_row_refuses"),
    ("P's wrapper opens a reference outside the fifth root", "gen",
     '"--reference", STAGED_P["reference"], "--expect-reference-sha256"', '"--reference", "{W}/refs/5b_ALL_b-_j-.npz", "--expect-reference-sha256"',
     "PeriodTables.test_p_reads_and_reference_are_inside_the_fifth_root"),
    # codex-school delta read 1's fixes
    ("the step row is not pinned", "gen", "    if sha(row.encode()) != STEP_ROW_SHA:", "    if False:",
     "Receipt.test_each_anchor_is_pinned_on_its_own"),
    ("the B-roster line is not pinned", "gen", "    if sha(line.encode()) != B_ROSTER_LINE_SHA:", "    if False:",
     "Receipt.test_each_anchor_is_pinned_on_its_own"),
    ("P's producer parameters are not checked against META", "gen", "    for flag, key in META_PARAMS.items():",
     "    for flag, key in {}.items():", "PeriodTables.test_a_producer_parameter_off_the_meta_refuses"),
    ("a linked read passes the presubmit", "check_presubmit_f.py",
     "ok = stat.S_ISREG(os.lstat(path).st_mode) and stat.S_ISREG(os.stat(path).st_mode)",
     "ok = stat.S_ISREG(os.stat(path).st_mode)", "Presubmit.test_links_missing_and_non_files_refuse"),
    ("a missing root passes the presubmit", "check_presubmit_f.py", "if not os.path.isdir(root):", "if False:",
     "Presubmit.test_links_missing_and_non_files_refuse"),
    ("an alias root is refused", "check_presubmit_f.py", "if not os.path.isdir(root):",
     "if not os.path.isdir(root) or os.path.realpath(root) != root:", "Presubmit.test_alias_spellings_of_ancestors_pass"),
    ("the presubmit counts unscheduled attempts", "check_presubmit_f.py",
     'if a["attempt"] in names and not a.get("deferred")]', 'if not a.get("deferred")]',
     "Presubmit.test_only_the_scheduled_roster"),
    ("the login does not run the presubmit", "gen", """'"$PYL" -I -B "$W/$HF/check_presubmit_f.py" "$ROSTER" "${TF[@]}" || stop""",
     """'true || stop""", "Presubmit.test_the_login_runs_it_after_the_preflight_and_binds_it"),
    ("the presubmit is not bound", "gen", "    files[rel(PRESUB)] = sha(PRESUB)\n", "\n",
     "Presubmit.test_the_login_runs_it_after_the_preflight_and_binds_it"),
    ("submit-p after submit is admitted", "gen", """'[ "$MODE" = submit-p ] && [ -e "$P/' + SUBMIT_PW""", """'[ "$MODE" = submit-p ] && [ -f "$P/' + SUBMIT_PW""",
     "SubmitPAfterSubmit.test_submit_p_after_submit_refuses"),
    ("a bound row is stale", "login_f.sh", "  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/final-members-20261210/check_input_roots_f.py\n",
     "  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/final-members-20261210/check_input_roots_f.py\n",
     "DerivedDiffs.test_bound_rows_are_the_files"),
]


def snapshot():
    return {p: p.read_bytes() for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts}


def restore(snap):
    for p in [p for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p not in snap]:
        p.unlink()
    for p, b in snap.items():
        if not p.exists() or p.read_bytes() != b:
            p.write_bytes(b)


def run(*args):
    return subprocess.run([sys.executable, "-I", "-B", *map(str, args)], capture_output=True, text=True, env=ENV,
                          cwd=HERE, timeout=900)


def stale_row(src):
    """The 'a bound row is stale' mutant: the bound digest of check_input_roots_f.py set to zeros."""
    return re.sub(r"^[0-9a-f]{64}(  \S*/final-members-20261210/check_input_roots_f\.py)$", "0" * 64 + r"\1", src,
                  count=1, flags=re.M)


def main():
    snap = snapshot()
    ok = True
    try:
        r = run(TEST)
        m = re.search(r"^Ran (\d+) tests?", r.stderr, re.M)
        n = int(m.group(1)) if m else -1
        base = r.returncode == 0 and n == EXPECTED_TESTS and "\nOK" in r.stderr
        print(f"BASELINE {'PASS' if base else 'FAIL'}: rc={r.returncode}, ran {n} of {EXPECTED_TESTS}")
        ok &= base
        killed = 0
        for label, where, old, new, name in MUTATIONS:
            try:
                path = GEN if where == "gen" else HERE / where
                src = path.read_text()
                if label == "a bound row is stale":
                    mutated = stale_row(src)
                    if mutated == src:
                        raise SystemExit(f"mutation anchor not found: {label}")
                else:
                    if src.count(old) != 1:
                        raise SystemExit(f"mutation anchor found {src.count(old)} times, not once: {label}: {old!r}")
                    mutated = src.replace(old, new)
                path.write_text(mutated)
                note = ""
                if where in ("gen", "check_smoke_receipt_f.py", "check_presubmit_f.py"):   # the scripts pin their shas
                    g = run(GEN)
                    note = "" if g.returncode == 0 else " (generation refused)"
                t = run(TEST, name)
                dead = t.returncode != 0 and re.search(r"^Ran 1 test", t.stderr, re.M) is not None
                how = "FAIL" if re.search(r"^FAILED \(failures=1\)", t.stderr, re.M) else "ERROR"
            finally:
                restore(snap)
            killed += dead
            ok &= dead
            print(f"{'KILLED  ' if dead else 'SURVIVED'} {how if dead else '':5} {label}{note}  [{name}]")
        print(f"MUTANTS {killed}/{len(MUTATIONS)} killed by their named tests")
    finally:
        restore(snap)
    same = all(p.read_bytes() == b for p, b in snap.items())
    chk = run(GEN, "--check")
    print(f"RESTORED {'OK' if same else 'DIFFERS'}; make_final_c --check: {chk.stdout.strip()}")
    return 0 if ok and same and chk.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
