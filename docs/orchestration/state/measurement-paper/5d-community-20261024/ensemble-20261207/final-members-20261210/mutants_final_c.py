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
EXPECTED_TESTS = 122
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

SC = "check_smoke_receipt_f.py"
# (label, file, old, new, the test that must fail); file "gen" (or a pinned checker) regenerates after the edit
MUTATIONS = [
    # the sparse deploy (DIR-RULING-F0-REVAL-INODES-1220 (B)): one per guard of sparse_login; a cone line removed is
    # sparse-deploy-20261220/mutants_sparse.py's cone-final-wrapper-drop-release (T1 there; here the login runs at HEAD)
    ("the inode cap is not checked", "gen",
     """'[ "$ni" -le "$DEPLOY_INODE_CAP" ] || stop "the deploy holds""", """'true || stop "the deploy holds""",
     "SparseDeploy.test_a_deploy_over_the_cap_stops_before_the_presubmit_and_sbatch"),
    ("the wrapper's cone is set without --no-sparse-index", "gen",
     'git -C "$W" sparse-checkout set $HOW --no-sparse-index --stdin < "$SET"',
     'git -C "$W" sparse-checkout set $HOW --stdin < "$SET"',
     "SparseDeploy.test_the_sparse_deploy_passes_under_the_cap_and_reaches_sbatch"),
    ("the wrapper is a full clone, not --no-checkout", "gen",
     """'git clone --quiet --no-checkout "$URL" "$W\"""", """'git clone --quiet "$URL" "$W\"""",
     "SparseDeploy.test_the_sparse_deploy_passes_under_the_cap_and_reaches_sbatch"),
    ("each producer gets the wrapper's cone", "gen",
     '"$DD/producer-$c" sparse-checkout set $HOW --no-sparse-index --stdin < "$SET"',
     '"$DD/producer-$c" sparse-checkout set $HOW --no-sparse-index --stdin < "$PW/cone-wrapper.txt"',
     "SparseDeploy.test_the_sparse_deploy_passes_under_the_cap_and_reaches_sbatch"),
    # smoke-r's and submit-r's exact copy, and submit-r's wait for smoke-r's result (the director, 2026-12-24)
    ("a needed file may be missing from its copy", "gen", '[ -z "$miss" ] || stop "needed', 'true || stop "needed',
     "ExactCopy.test_a_needed_file_left_out_stops_with_its_name"),
    ("a link counts as a needed file", "gen", '[ -f "$d/$f" ] && [ ! -L "$d/$f" ] ||', '[ -f "$d/$f" ] ||',
     "ExactCopy.test_a_link_in_place_of_a_needed_file_stops"),
    ("the wrapper's needed files are looked up in a producer", "gen", '; [ "$c" = wrapper ] && d=$W', "",
     "ExactCopy.test_the_sparse_deploy_passes_under_the_cap_and_reaches_sbatch"),
    ("the PATTERNS block is not compared with the clone's file", "gen",
     'cmp -s "$PW/exact-patterns.tsv" "$W/$HF/deploy-exact-patterns.tsv" ||', "true ||",
     "ExactCopy.test_patterns_that_are_not_the_committed_ones_stop"),
    ("the list of needed files may lack a producer", "gen",
     r"""[ "$(cut -f1 "$need" | sort -u)" = "$(printf \'%s\\n\' $PRODUCERS wrapper | sort -u)" ] ||""", "true ||",
     "ExactCopy.test_a_producer_without_patterns_or_needs_stops"),
    ("a copy without patterns is made whole or empty", "gen", '[ -s "$SET" ] || stop', "true || stop",
     "ExactCopy.test_a_producer_without_patterns_or_needs_stops"),
    ("submit-r copies by folders", "gen", 'EXACT_MODES, EXACT_CAP = ("smoke-r", "submit-r"), 2033', 'EXACT_MODES, EXACT_CAP = ("smoke-r",), 2033',
     "ExactCopy.test_the_cone_blocks_are_the_bound_cone_files_and_the_cap_the_measured_one"),
    ("the exact copy keeps the folder modes' cap", "gen", "EXACT=1; DEPLOY_INODE_CAP={EXACT_CAP} ;;", "EXACT=1 ;;",
     "ExactCopy.test_the_sparse_deploy_passes_under_the_cap_and_reaches_sbatch"),
    ("submit-r ignores smoke-r's result", "gen", '/usr/bin/python3 -I -B "$CR" "$SNAPDIR/blob" smoke-r "$M" ||', "true ||",
     "SmokeGate.test_submit_r_needs_smoke_rs_result"),
    ("the pass rule's sha is not checked", "gen", '[ "${cr%% *}" = @CR_SHA@ ] ||', "true ||",
     "SmokeGate.test_submit_r_needs_smoke_rs_result"),
    ("the launcher runs on while the stop file is there", "gen", '[ ! -e "$STOPFILE" ] && [ ! -L "$STOPFILE" ] ||', "true ||",
     "DerivedDiffs.test_the_launcher_refuses_while_the_stop_file_is_there"),
    ("a stop file that is a dangling link counts as none", "gen", ' && [ ! -L "$STOPFILE" ]', "",
     "DerivedDiffs.test_the_launcher_refuses_while_the_stop_file_is_there"),
    ("the CONE blocks are not compared with the clone's cone files", "gen",
     """'cmp -s "$PW/cone-wrapper.txt" "$W/$HF/deploy-cone-wrapper.txt" && cmp -s "$PW/cone-producer.txt" "$W/$HF/deploy-cone-producer.txt\"""",
     """'true""", "SparseDeploy.test_a_cone_block_that_is_not_the_committed_cone_stops"),
    ("the git gate admits 2.35", "gen", '[ "${BASH_REMATCH[2]}" -ge 36 ]', '[ "${BASH_REMATCH[2]}" -ge 35 ]',
     "SparseDeploy.test_an_old_or_unreadable_git_stops_before_the_clone"),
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
    ("submit-r needs no smoke-r (DIR-RULING-F0-SAMECODE-REF-1220)", "gen",
     '"01:00:00", ("smoke-r",)),', '"01:00:00", ()),', "Generator.test_rosters_are_the_directors"),
    ("the re-validation takes m7g for m7", "gen", 'REVAL_ROSTER = ("m5", "m6", "m7", "m4e")',
     'REVAL_ROSTER = ("m5", "m6", "m7g", "m4e")', "Generator.test_the_revalidation_modes_are_new_and_take_the_reval_table"),
    # DIR-RULING-F0-ROLE-1220: m4e, row 4's s5p_nullexp member in role expectation
    ("m4e runs in role null (--expectation dropped)", "gen",
     'ROW4_FLAGS = ("--no-nuisance", "--expectation", "--mc-fraction", "half")',
     'ROW4_FLAGS = ("--no-nuisance", "--mc-fraction", "half")',
     "Generator.test_m4e_is_f0_row_4s_expectation_member_in_m5s_shape"),
    ("m4e keeps m5's producer commit", "gen",
     'a.update(attempt="m4e", member="4e", product=r["product"], producer_commit=f0["producer_commit"][ROW4_PKEY],',
     'a.update(attempt="m4e", member="4e", product=r["product"],',
     "Generator.test_m4e_is_f0_row_4s_expectation_member_in_m5s_shape"),
    ("m4e's reference is not checked against SHA256SUMS.f0b", "gen",
     """    if lines[ROW4_F0B_LINE - 1] != f"{ref['sha256']}  {ref['original']}":""",
     """    if False:""",
     "Generator.test_m4e_refuses_off_its_sources"),
    ("m4e takes F0's options unchecked against m5's", "gen",
     """        if bv == mv:""", """        if True:""",
     "Generator.test_m4e_refuses_off_its_sources"),
    # DIR-RULING-M4E-HYPOTHESIS-ROOT-1220: each member's paths resolve at their own base
    ("m4e reads the hypothesis in its producer, as #2452 did", "gen",
     """        cmd[cmd.index(name) + 1] = new""", """        cmd[cmd.index(name) + 1] = old""",
     "ResolutionBase.test_the_live_revalidation_table_resolves_at_its_bases"),
    ("a non-m4e member (m5) runs at m4e's producer", "gen",
     """    doc["attempts"].append(row4(doc["attempts"][0]))""",
     """    doc["attempts"].append(row4(doc["attempts"][0])); doc["attempts"][0]["producer_commit"] = doc["attempts"][-1]["producer_commit"]""",
     "ResolutionBase.test_the_live_revalidation_table_resolves_at_its_bases"),
    ("the re-validation reuses the final pilot's PW", "gen", '"ensemble-final-reval-20261220"', '"ensemble-final-20261211"',
     "Generator.test_work_dirs_and_prefixes_are_fresh_and_distinct"),
    ("p-only needs no smoke", "gen", '"2.0", "01:00:00", ("smoke-p",)),', '"2.0", "01:00:00", ()),',
     "SmokeGate.test_each_submit_needs_its_smokes"),
    # the director's ruling on read 1 (2), and delta read 2 (1): the pinned receipt checker binds each verdict to its job
    ("the gate does not check the checker's pin", "gen", '  [ "${sc%% *}" = @SC_SHA@ ] ||', "  true ||",
     "SmokeGate.test_a_checker_off_its_pin_refuses"),
    ("two lines for one kind are accepted", SC, "if len(mine) != 1 or not re.fullmatch(pat, mine[0]):", "if len(mine) < 1:",
     "SmokeGate.test_another_m_or_uncommitted_refuses"),
    ("the receipt is read from the working tree", SC, 'blob = git(top, "cat-file", "blob", f"{commit}:{rp}")',
     'blob = open(f"{top}/{rp}", "rb").read()', "SmokeGate.test_the_receipt_must_be_the_cited_blob_of_head"),
    ("a receipt off the cited sha is accepted", SC, "if hashlib.sha256(blob).hexdigest() != want:", "if False:",
     "SmokeGate.test_the_receipt_must_be_the_cited_blob_of_head"),
    ("the fetch's rc is not checked", SC, 'line(items, len(items) - 1, r"end=\\S+ rc=0",', 'line(items, len(items) - 1, r"end=\\S+ rc=\\d+",', "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("payload text becomes framing", SC, "        m = FILE_HDR.fullmatch(blob[i:nl])\n", "        m = None\n",
     "SmokeGate.test_payload_text_is_not_framing"),
    ("a non-row line in the sacct section is accepted", SC,
     "if len(r) != 10 or not re.fullmatch(rf\"({ids['main']}|{ids['repeat']})(\\.[\\w-]+)?\", r[0]):", "if False:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a FILE need not be in the MANIFEST", SC, "if manifest.get(path[len(pw) + 1:]) != (h, len(body)):", "if False:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a required FILE may come after a TAIL", SC, "        if path not in lead:", "        if path not in files:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    # (no mutant for the distinct-ids check: one sacct row per id, under that pass's job name, already implies it;
    # the "one job id for both" case refuses either way. The check stays for its message.)
    ("the sacct row's job and state are not checked", SC,
     'if len(top) != 1 or top[0][1:4] != [f"{prefix}_{p}", "COMPLETED", "0:0"]:', "if len(top) != 1:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a FILE section's sha is not checked", SC, "    if hashlib.sha256(body).hexdigest() != h:", "    if False:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a log need not open with its own job", SC, 'if len(log) < 2 or not re.match(rf"host=\\S+ node=\\S+ job={jid} pass={p} ", log[0]):',
     "if len(log) < 2:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("the head need not be the second line at M", SC, 'if log[1] != f"wrapper head={m} porcelain=[]" or ', "if ", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a second head line is accepted", SC, ' or sum(x.startswith("wrapper head=") for x in log) != 1:', ":", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("C-REPEAT may sit in the main log", SC, '*(["C-REPEAT PASS"] if p == "repeat" else [])', '*([] if p == "repeat" else [])', "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a nonzero run_pilot rc is accepted", SC, 'if rcs != ["run_pilot rc=0"]:', "if False:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a FAIL verdict is accepted", SC, 'if any(re.search(r"\\bFAIL\\b", x) for x in log if re.match(r"(pilot |C-REPEAT)", x)):',
     "if False:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a wave token need not be exactly =rc0", SC, 'if any(not re.fullmatch(r"[A-Za-z0-9_.+-]+=rc0", t) for t in toks) or ', "if ", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("the waves need not be the roster", SC, ' or sorted(t[:-4] for t in toks) != names:', ":", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("the run record's job is not checked", SC, 'str(run.get("slurm_job")) != jid', "False", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("pass_all need only be truthy", SC, 'run.get("pass_all") is not True', 'not run.get("pass_all")', "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("the run record's tables are not checked", SC, " or got_tables != want_tables:", ":", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("an attempt's rc in the run record is not checked", SC, 'type(r.get("rc")) is int and r["rc"] == 0', "True", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("an attempt's verdict in the run record is not checked", SC, '\n                                                 and r.get("verdict") == "PASS")]', ")]", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a C-REPEAT attempt need not pass", SC, 'isinstance(r, dict) and r.get("pass") is True', "isinstance(r, dict)", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a C-REPEAT attempt need not be of the two jobs", SC, '\n                                             and r.get("jobs") == [ids["main"], ids["repeat"]]', "", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("the C-REPEAT record is not checked", SC, '    if rep.get("pass") is not True or ', "    if False and ", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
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
     "pins = (sha(login), sha(fetch), tables_doc)", "pins = (sha(fetch), sha(fetch), tables_doc)",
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
    ("the presubmit fences only the declared spelling", "check_presubmit_f.py",
     "for spelled in (os.path.abspath(path), os.path.realpath(path)):", "for spelled in (os.path.abspath(path),):",
     "Presubmit.test_a_path_resolving_into_the_fence_refuses"),
    ("the presubmit does not fence reads", "check_presubmit_f.py", 'if outside(path, f"{a[\'attempt\']}: read") and not os.path.isfile(path):',
     "if not os.path.isfile(path):", "Presubmit.test_a_path_resolving_into_the_fence_refuses"),
    ("a missing root passes the presubmit", "check_presubmit_f.py", 'if outside(root, "input root") and not os.path.isdir(root):', "if False:",
     "Presubmit.test_links_missing_and_non_files_refuse"),
    ("a directory or dangling link passes as a read", "check_presubmit_f.py", "and not os.path.isfile(path):", "and not os.path.lexists(path):",
     "Presubmit.test_links_missing_and_non_files_refuse"),
    ("an alias root is refused", "check_presubmit_f.py", 'and not os.path.isdir(root):', "and not (os.path.isdir(root) and os.path.realpath(root) == root):",
     "Presubmit.test_alias_spellings_pass"),
    ("a leaf link to a file is refused", "check_presubmit_f.py", "and not os.path.isfile(path):", "and not (os.path.isfile(path) and not os.path.islink(path)):",
     "Presubmit.test_alias_spellings_pass"),
    ("only the fenced table is checked", "check_presubmit_f.py", "    for doc in docs:\n", "    for doc in docs[-1:]:\n",
     "Presubmit.test_the_jobs_one_fence_covers_every_table"),
    # delta read 5
    ("a failed step row is accepted", SC, 'if r[2:4] != ["COMPLETED", "0:0"] and not r[0].endswith(".extern"):', "if False:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a C-REPEAT step need not PASS", SC, '\n                                             and json.dumps(r.get("steps")) == \'[[0, "PASS"], [0, "PASS"]]\')]', ")]", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a C-REPEAT step rc need only equal 0", SC, 'json.dumps(r.get("steps")) == \'[[0, "PASS"], [0, "PASS"]]\'', 'r.get("steps") == [[0, "PASS"], [0, "PASS"]]', "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a lagging extern step refuses", SC, ' and not r[0].endswith(".extern"):', ":", "SmokeGate.test_a_lagging_extern_step_passes"),
    ("two MANIFEST headers are accepted", SC, "    if len(heads) != 1:", "    if not heads:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("the presubmit runs after the preflight", "gen", '        # before the preflight, which lstats reads fenced by their declared spelling only (delta read 6, finding 3)\n        (\'(cd "$PW" && "$PYL" -I -B "$W/$HC/run_pilot_c.py" --pass preflight \',\n         \'"$PYL" -I -B "$W/$HF/check_presubmit_f.py" "$W" "$W/$HC/run_pilot_c.py" "$ROSTER" "${TF[@]}" || stop "a declared root or read is missing, not a directory or file, or resolves into the fence"\\n\'\n         \'(cd "$PW" && "$PYL" -I -B "$W/$HC/run_pilot_c.py" --pass preflight \', 1),',
     '        (\'  --refs "$PW/refs" "${RT[@]}") || stop "the preflight"\\n\',\n         \'  --refs "$PW/refs" "${RT[@]}") || stop "the preflight"\\n\'\n         \'"$PYL" -I -B "$W/$HF/check_presubmit_f.py" "$W" "$W/$HC/run_pilot_c.py" "$ROSTER" "${TF[@]}" || stop "a declared root or read is missing, not a directory or file, or resolves into the fence"\\n\', 1),',
     "Presubmit.test_the_login_runs_it_before_the_preflight_and_binds_it"),
    ("a MANIFEST row may repeat", SC, "        if mm.group(3) in manifest:", "        if False:", "SmokeGate.test_the_receipt_binds_each_verdict_to_its_job"),
    ("a TAIL without a final newline hides the MANIFEST", SC, "isinstance(it, str) and it.endswith(MANIFEST_HDR)", "it == MANIFEST_HDR",
     "SmokeGate.test_payload_text_is_not_framing"),
    ("one job may serve two kinds", "gen", 'SEEN="$SEEN $x"', 'SEEN=""', "SmokeGate.test_one_job_cannot_serve_two_kinds"),
    ("a fence root counts only as spelled", "check_presubmit_f.py", "fence = sorted(set(fence) | {os.path.realpath(r) for r in fence})",
     "fence = sorted(set(fence))", "Presubmit.test_a_fence_root_that_is_an_alias"),
    ("--input-root=PATH is not read", "check_presubmit_f.py", 'roots += [c.split("=", 1)[1] for c in cmd if c.startswith("--input-root=")]',
     "roots += []", "Presubmit.test_the_equals_spelling_of_input_root"),
    ("a bound blob may drift unnamed", "gen", "        if sha(REPO / path) != digest:\n            raise SystemExit(f\"REFUSED: pilot-c's bound",
     "        if False:\n            raise SystemExit(f\"REFUSED: pilot-c's bound", "Generator.test_only_the_named_bound_blob_moved"),
    ("the presubmit counts unscheduled attempts", "check_presubmit_f.py",
     'if a["attempt"] in names and not a.get("deferred")]', 'if not a.get("deferred")]',
     "Presubmit.test_only_the_scheduled_roster"),
    ("the login does not run the presubmit", "gen", """'"$PYL" -I -B "$W/$HF/check_presubmit_f.py" "$W" "$W/$HC/run_pilot_c.py" "$ROSTER" "${TF[@]}" || stop""",
     """'true || stop""", "Presubmit.test_the_login_runs_it_before_the_preflight_and_binds_it"),
    ("the presubmit is not bound", "gen", "    files[rel(PRESUB)] = sha(PRESUB)\n", "\n",
     "Presubmit.test_the_login_runs_it_before_the_preflight_and_binds_it"),
    ("submit-p after submit is admitted", "gen", """'[ "$MODE" = submit-p ] && [ -e "$P/' + SUBMIT_PW""", """'[ "$MODE" = submit-p ] && [ -f "$P/' + SUBMIT_PW""",
     "SubmitPAfterSubmit.test_submit_p_after_submit_refuses"),
    ("a bound row is stale", "login_f.sh", "  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/final-members-20261210/check_input_roots_f.py\n",
     "  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/final-members-20261210/check_input_roots_f.py\n",
     "DerivedDiffs.test_bound_rows_are_the_files"),
    # the director's (c), 2026-12-11: the change only, reverted
    ("the fetch tails no err outside the attempt loop", "gen", """'  for f in "$PW/$pass"/logs/*.err; do\\n'""",
     """'  for f in "$PW/$pass"/logs/none-*.err; do\\n'""", "FetchTails.test_an_err_without_an_attempt_directory_is_tailed_once"),
    ("the attempt loop's tails are not recorded", "gen", '{ TAILED="$TAILED$pass/$a"$\\\'\\\\n\\\'; echo', '{ echo',
     "FetchTails.test_an_err_without_an_attempt_directory_is_tailed_once"),
    # tier3's F4 and its delta read, 2026-12-11: each fail-closed line, reverted (fetch_f.sh regenerated from the mutated generator)
    ('a file where ensemble-union/ or product/ is expected is not reported', "gen",
     '\'      [ -L "$d$u" ] || { [ -e "$d$u" ] && [ ! -d "$d$u" ]; } && fail',
     "'      false && fail",
     'FetchFailClosed.test_a_link_or_file_where_a_directory_is_expected'),
    ('a link where ensemble-union/ or product/ is expected is not reported', "gen",
     '\'      [ -L "$d$u" ] || {',
     "'      false || {",
     'FetchFailClosed.test_a_link_or_file_where_a_directory_is_expected'),
    ('a pass path that is not a directory is not reported', "gen",
     '\'  [ -L "$PW/$pass" ] || { [ -e "$PW/$pass" ] && [ ! -d "$PW/$pass" ]; } && fail',
     "'  false && fail",
     'FetchFailClosed.test_a_link_or_file_where_a_directory_is_expected'),
    ('a symbolic link is shown as a FILE', "gen",
     '         \'  [ -L "$1" ] && { fail "$1 is a symbolic link"; return; }\\n\'\n',
     '',
     'FetchFailClosed.test_a_symbolic_link_on_a_file_sections_path'),
    ('a FILE reached through a linked directory is shown', "gen",
     '[ "$(cd -P -- "$d" && pwd -P)" = "$PWP${d#"$PW"}" ] ||',
     'true ||',
     'FetchFailClosed.test_a_symbolic_link_on_a_file_sections_path'),
    ('a linked attempt directory is walked', "gen",
     '         \'    [ -L "${d%/}" ] && { fail "$pass/$a is a symbolic link"; continue; }\\n\'\n',
     '',
     'FetchFailClosed.test_a_symbolic_link_on_a_file_sections_path'),
    ('a FILE header prints a control character', "gen",
     '         \'  badname "$1" && return\\n\'\n',
     '',
     'FetchFailClosed.test_a_control_character_in_a_name_is_escaped_never_printed'),
    ('a MANIFEST row prints a control character', "gen",
     '         \'  badname "$rel" && continue\\n\'\n',
     '',
     'FetchFailClosed.test_a_control_character_in_a_name_is_escaped_never_printed'),
    ("an attempt's name reaches the reports raw", "gen",
     '         "    a=${d%/}; a=${a##*/}\\n"\n         \'    badname "$a" && continue\\n\', 1),',
     '         "    a=${d%/}; a=${a##*/}\\n", 1),',
     'FetchFailClosed.test_a_control_character_in_a_name_is_escaped_never_printed'),
    ("an err's name reaches its TAIL header raw", "gen",
     'a=${a%.err}\\n"\n         \'    badname "$a" && continue\\n\', 1),',
     'a=${a%.err}\\n", 1),',
     'FetchFailClosed.test_a_control_character_in_a_name_is_escaped_never_printed'),
    ('the name check follows the login locale', "gen",
     "'badname() { local LC_ALL=C; case",
     "'badname() { case",
     'FetchFailClosed.test_the_name_check_is_ascii_in_any_locale'),
    ('a FILE header takes a digest from a failed sha256sum', "gen",
     '\'  d=$(sha256sum < "$1") || { fail "sha256sum $1"; return; }\\n\'',
     '\'  d=$(sha256sum < "$1")\\n\'',
     'FetchFailClosed.test_a_digest_that_cannot_be_measured'),
    ('a MANIFEST row takes a digest from a failed sha256sum', "gen",
     '\'  d=$(sha256sum < "$PW/$rel") || { fail "sha256sum $rel"; continue; }\\n\'',
     '\'  d=$(sha256sum < "$PW/$rel")\\n\'',
     'FetchFailClosed.test_a_digest_that_cannot_be_measured'),
    ('a FILE header takes an empty digest', "gen",
     '[[ $d =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $1 printed',
     'true || { fail "sha256sum $1 printed',
     'FetchFailClosed.test_a_digest_that_cannot_be_measured'),
    ('a MANIFEST row takes an empty digest', "gen",
     '[[ $d =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $rel printed',
     'true || { fail "sha256sum $rel printed',
     'FetchFailClosed.test_a_digest_that_cannot_be_measured'),
    ('a FILE header takes a size from a failed stat', "gen",
     '\'  b=$(stat -c %s "$1") || { fail "stat $1"; return; }\\n\'',
     '\'  b=$(stat -c %s "$1")\\n\'',
     'FetchFailClosed.test_a_size_that_cannot_be_measured'),
    ('a FILE header takes an empty size', "gen",
     "'  [[ $b =~ ^[0-9]+$ ]] || {",
     "'  true || {",
     'FetchFailClosed.test_a_size_that_cannot_be_measured'),
    ('a MANIFEST record without a size is printed', "gen",
     "[[ $rec == *$'\\\\t'* && $size =~ ^[0-9]+$ ]] ||",
     'true ||',
     'FetchFailClosed.test_a_find_record_without_a_size'),
    ("find's and sort's rcs are not checked", "gen",
     '[ "$rec" = "//rc 0 0" ] || fail',
     'true || fail',
     'FetchFailClosed.test_a_failed_find_or_sort'),
    ("sort's rc is not carried", "gen",
     '\\"${PIPESTATUS[0]}\\" \\"${PIPESTATUS[1]}\\")',
     '\\"${PIPESTATUS[0]}\\" 0)',
     'FetchFailClosed.test_a_failed_find_or_sort'),
    ('a TAIL without a final newline runs into the next header', "gen",
     '[ ! -s "$2" ] || [ "${lb// /}" = 0a ] || echo; }',
     'true; }',
     'FetchFailClosed.test_a_tail_ends_on_a_newline'),
    ('a failed tail is not reported', "gen",
     '[ "${s[0]}" = 0 ] && [ "${s[1]}" = 0 ] || { echo; fail "tail $2 | sed"; };',
     '[ "${s[1]}" = 0 ] || { echo; fail "tail $2 | sed"; };',
     'FetchFailClosed.test_a_failed_tail'),
    ('TAILED matches a name inside another', "gen",
     '*$\\\'\\\\n\\\'"$pass/$a"$\\\'\\\\n\\\'*)',
     '*"$pass/$a"*)',
     'FetchFailClosed.test_a_pipe_in_a_name_hides_no_other_tail'),
    ("rev 1's rule is back: an attempt without a nested RUN or STOP is a FETCH-ERROR", "gen",
     '         \'    for f in "$d"ensemble-union/RUN-*.json "$d"ensemble-union/STOP-*.json "$d"product/ensemble-union/STOP-*.json; do { [ -e "$f" ] || [ -L "$f" ]; } && show "$f"; done\\n\', 1),',
     '         \'    n=0; for f in "$d"ensemble-union/RUN-*.json "$d"ensemble-union/STOP-*.json "$d"product/ensemble-union/STOP-*.json; do { [ -e "$f" ] || [ -L "$f" ]; } && { show "$f"; n=$((n+1)); }; done; [ "$n" -gt 0 ] || fail "$pass/$a has no nested RUN or STOP"\\n\', 1),',
     'FetchRealPLayout.test_the_pilot_c_submit_fetch_layout_fetches_clean'),
    # the HIGH read (rev 2), 2026-12-11: each rev 3 fix, reverted
    ('a linked PW is fetched', "gen",
     '\'[ -d "$PW" ] && [ ! -L "$PW" ] ||',
     '\'[ -d "$PW" ] ||',
     'FetchFailClosed.test_pw_itself_a_link_stops'),
    ("the login's xpg_echo reaches the fetch", "gen",
     '"shopt -u xpg_echo nocasematch\\n"',
     '"shopt -u nocasematch\\n"',
     'FetchFailClosed.test_echo_and_case_ignore_the_login_options'),
    ("the login's nocasematch reaches the fetch", "gen",
     '"shopt -u xpg_echo nocasematch\\n"',
     '"shopt -u xpg_echo\\n"',
     'FetchFailClosed.test_echo_and_case_ignore_the_login_options'),
    ("a TAIL's last byte is read through $( ), which drops a NUL", "gen",
     '[ "${lb// /}" = 0a ]',
     '[ -z "$(tail -c 1 "$2")" ]',
     'FetchFailClosed.test_a_tail_ending_in_nul_and_a_failed_last_byte_probe'),
    ("a failed tail -c 1 is not reported", "gen",
     '[ "${s[0]}" = 0 ] && [ "${s[1]}" = 0 ]) ||',
     '[ "${s[1]}" = 0 ]) ||',
     'FetchFailClosed.test_a_tail_ending_in_nul_and_a_failed_last_byte_probe'),
    ('a dangling link at a FILE candidate is skipped', "gen",
     '\'  { [ -e "$f" ] || [ -L "$f" ]; } && show "$f"\\n\', 1),',
     '\'  [ -f "$f" ] && show "$f"\\n\', 1),',
     'FetchFailClosed.test_a_linked_pass_and_a_dangling_file_candidate'),
    ('a linked pass is walked', "gen",
     '\'  [ -L "$PW/$pass" ] || {',
     "'  false || {",
     'FetchFailClosed.test_a_linked_pass_and_a_dangling_file_candidate'),
    ('a linked table/ is a false FETCH-ERROR', "gen",
     '         \'    [ "$a" = table ] && continue\\n\'\n',
     '',
     'FetchFailClosed.test_a_linked_reserved_directory_is_not_an_attempt'),
    # the gap-closure read (rev 3), 2026-12-11: each rev 4 fix, reverted
    ('a linked logs-table/ is skipped, not reported', "gen",
     '         \'    [ -L "${d%/}" ] && { fail "$pass/$a is a symbolic link"; continue; }\\n\'\n'
     '         \'    case "$a" in logs|logs-table|table) continue ;; esac\\n\', 1),',
     '         \'    case "$a" in logs|logs-table|table) continue ;; esac\\n\'\n'
     '         \'    [ -L "${d%/}" ] && { fail "$pass/$a is a symbolic link"; continue; }\\n\', 1),',
     'FetchFailClosed.test_a_linked_log_directory_is_reported'),
    ("od's status is not checked", "gen",
     '[ "${s[0]}" = 0 ] && [ "${s[1]}" = 0 ]) ||',
     '[ "${s[0]}" = 0 ]) ||',
     'FetchFailClosed.test_a_failed_od_is_reported'),
    ("a failed probe's error joins the TAIL's last line", "gen",
     '|| { echo; fail "tail -c 1 $2 | od"; return; };',
     '|| { fail "tail -c 1 $2 | od"; return; };',
     'FetchFailClosed.test_a_failed_probe_after_an_unterminated_tail_starts_a_line'),
    ("the kind is matched before the option reset", "gen",
     '         "shopt -u xpg_echo nocasematch\\n"\n'
     '         \'[ "$1" = fetch ] || { echo "STOP mode must be fetch"; exit 2; }\\n\', 1),\n'
     '        (\'[ -d "$PW" ] || { echo "STOP no $PW"; exit 2; }\\n\',\n',
     '         \'[ "$1" = fetch ] || { echo "STOP mode must be fetch"; exit 2; }\\n\', 1),\n'
     '        (\'[ -d "$PW" ] || { echo "STOP no $PW"; exit 2; }\\n\',\n'
     '         "shopt -u xpg_echo nocasematch\\n"\n',
     'FetchFailClosed.test_echo_and_case_ignore_the_login_options'),
    ('a jobid with a NUL names another job', "gen",
     "    else fail \"$k.jobid is not one job id and a newline (an empty file is a failed write)\"; fi",
     "    else :; fi",
     'FetchFailClosed.test_a_jobid_with_a_nul_names_no_job'),
    ('a lost rc record is not reported', "gen",
     '\'[ -n "$seen" ] || fail',
     "'true || fail",
     'FetchFailClosed.test_a_lost_rc_record_is_reported'),
    # the HIGH read (rev 4), 2026-12-11: each rev 5 fix, reverted
    ('a linked .jobid is read', "gen",
     '\'  if [ -L "$f" ] || { [ -e "$f" ] && [ ! -f "$f" ]; }; then fail',
     "'  if false; then fail",
     'FetchFailClosed.test_a_linked_or_two_line_jobid_names_no_job'),
    ('a .jobid of two ids is read as one', "gen",
     '[[ $hx =~ ^(3[0-9])+(0a)?$ ]]',
     '[[ $hx =~ ^(3[0-9]|0a)+$ ]]',
     'FetchFailClosed.test_a_linked_or_two_line_jobid_names_no_job'),
    ("od's status on a .jobid is not read", "gen",
     'hx=$(od -An -tx1 -v "$f") || { fail "od $k.jobid"; hx=; }',
     'hx=$(od -An -tx1 -v "$f")',
     'FetchFailClosed.test_a_partial_jobid_read_names_no_job'),
    ('a linked TAIL leaf is printed', "gen",
     '[ -L "$2" ] && { fail "$2 is a symbolic link"; return; }; tail -n',
     'tail -n',
     'FetchFailClosed.test_a_linked_tail_leaf_is_reported'),
    ('a TAIL line can make a section header', "gen",
     '| sed \\\'s/^==/|==/\\\';',
     '| cat;',
     'FetchFailClosed.test_a_tail_line_cannot_make_a_section_header'),
    ("sed's status is not read", "gen",
     '[ "${s[0]}" = 0 ] && [ "${s[1]}" = 0 ] || { echo; fail "tail $2 | sed"; };',
     '[ "${s[0]}" = 0 ] || { echo; fail "tail $2 | sed"; };',
     'FetchFailClosed.test_a_failed_sed_is_reported'),
    ('show takes an expected record that is not a regular file', "gen",
     '         \'  [ -f "$1" ] || { fail "$1 is not a regular file"; return; }\\n\'\n',
     '',
     'FetchFailClosed.test_an_expected_record_that_is_not_a_regular_file'),
    ("an attempt's record that is not a regular file is skipped", "gen",
     '\'do { [ -e "$d$f" ] || [ -L "$d$f" ]; } && show "$d$f"; done\', 1),',
     '\'do [ -f "$d$f" ] && show "$d$f"; done\', 1),',
     'FetchFailClosed.test_an_expected_record_that_is_not_a_regular_file'),
    ('a name with a space is printed', "gen",
     'case "$1" in *[[:cntrl:]\\\\ ]*)',
     'case "$1" in *[[:cntrl:]]*)',
     'FetchFailClosed.test_a_name_with_a_space_is_reported'),
    ("a partial sacct row runs into its FETCH-ERROR", "gen",
     "'|| { r=$?; echo; fail \"sacct rc $r\"; }\\n'",
     "'|| { r=$?; fail \"sacct rc $r\"; }\\n'",
     'FetchFailClosed.test_a_partial_sacct_or_cat_output_ends_its_line'),
    ("a partial FILE body runs into its FETCH-ERROR", "gen",
     'cat "$1" || { echo; fail "cat $1"; }; echo',
     'cat "$1" || fail "cat $1"; echo',
     'FetchFailClosed.test_a_partial_sacct_or_cat_output_ends_its_line'),
    # the last read (read 5, rev 5), 2026-12-11: the class (i) fix, reverted
    ('an empty .jobid reads as a partial submit', "gen",
     "    else fail \"$k.jobid is not one job id and a newline (an empty file is a failed write)\"; fi",
     "    elif [ -n \"$hx\" ]; then fail \"$k.jobid is not one job id and a newline\"; fi",
     'FetchFailClosed.test_an_empty_jobid_is_a_failed_write_not_a_partial_submit'),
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
