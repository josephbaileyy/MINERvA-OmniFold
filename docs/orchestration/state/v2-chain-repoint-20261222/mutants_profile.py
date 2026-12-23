#!/usr/bin/env python3
"""Mutants of fd_chain_profile.py, fd_chain_omit.py and fd_chain_compare.py, and one of a tool, each run against tests/test_fd_chain_profile.py;
and of --without-f0b in the figure tool, its checker and the chains, each run against the test classes named with it.

Run in a scratch clone, never in a working tree: it writes the mutated file there and puts it back.
    python3 -I -B mutants_profile.py --clone DIR     (DIR/.scratch-clone must exist)
Exit 0 when the unmutated tests pass before and after and every mutant is killed."""
import argparse
import signal
import subprocess
import sys
import time
from pathlib import Path

P, C, O, F = "fd_chain_profile.py", "fd_chain_compare.py", "fd_chain_omit.py", "fd_chain_first.py"
GRADE = "    import fd_f0_regrade as F\n    dp = json.loads("
MUTANTS = [
    ("the values are never set", P, "            setattr(M, k, new[id(v)])\n", "            pass\n"),
    ("bound defaults keep the old value", P, "tuple(new.get(id(d), d) for d in fn.__defaults__)", "fn.__defaults__"),
    ("a pinned step runs without the profile", P, "[*cmd[:3], *head, *cmd[3:]]", "[*cmd[:3], *(head if cmd[3] != '-c' else []), *cmd[3:]]"),
    ("a script step runs without the profile", P, "    install(load(Path(path), sha))\n", "    if cmd[0] == '-c':\n        install(load(Path(path), sha))\n"),
    ("the inline inputs stay v1's", P, "            if out[i] in prof[\"flags\"]:", "            if False:"),
    ("the path inputs stay v1's", P, "            setattr(self, k, rooted(v, self))", "            pass"),
    ("half-changed copies pass", P, "if len(v) > 1 and k not in split]", "if False]"),
    ("$todo passes", P, "        todo.append(at)\n", "        pass\n"),
    ("the running machine is not checked", P, 'else ("runs_on", "upstream_made_on"):', 'else ("upstream_made_on",):'),
    ("the upstream's machine is not checked", P, 'else ("runs_on", "upstream_made_on"):', 'else ("runs_on",):'),
    ("a short digest passes", P, "HEX.fullmatch(new) and len(new) == len(base)", "HEX.fullmatch(new)"),
    ("the profile's digest is not checked", P, "if want_sha is not None and h != want_sha:", "if False:"),
    ("an unnamed pin passes", P, "if set(have) != set(want):", "if set(want) - set(have):"),
    ("a script step loses its argv[0]", P, "    sys.argv = list(argv)\n", "    sys.argv = list(argv[1:])\n"),
    ("an early import passes", P, "    if early:\n", "    if False:\n"),
    ("another length passes", P, "        if len(new) != len(base):", "        if False:"),
    ("a split needs no reason", P, "isinstance(v, str) and v.strip() for v", "True for v"),
    ("a stale split passes", P, "for k in unused]", "for k in ()]"),
    ("numbers are compared to 6 decimals", C, "            if a == b:\n",
     "            if re.sub(rb'(\\.\\d{6})\\d+', rb'\\1', a) == re.sub(rb'(\\.\\d{6})\\d+', rb'\\1', b):\n"),
    ("digests of different files are replaced too", C, "    todo = sorted(set(old) & set(new))\n",
     "    todo = sorted(set(old) & set(new))\n    SEED = {sha(new[n]): (sha(old[n]), n) for n in todo}\n"),
    ("a longer directory name is replaced", C, 'END = rb"(?![A-Za-z0-9._+-])"', 'END = rb""'),
    ("times are left out everywhere", C, "                if name in times:\n", "                if True:\n"),
    ("times cover every number", C, '("wall_s": )', '("[a-z_]+": )'),
    ("a missing file passes", C, 'len(rep["missing"]) + ', ""),
    ("a missing file is not reported", C, "sorted(set(old) - set(new))", "[]"),
    ("an extra file is not reported", C, "sorted(set(new) - set(old) - NEW_ONLY)", "[]"),
    ("a new run that names the old directory passes", C, "re.search(re.escape(o) + END, b)", "False"),
    ("the old run's list is not checked", C, "        if sha(out[name]) != h:", "        if False:"),
    ("an input written in a function is not set", P, "                fn.__code__ = recoded(fn.__code__, values, f)\n",
     "                pass\n"),
    ("a tool gains an input written in a function", "prior_retention/prr_read.py", GRADE,
     GRADE.replace("    dp", '    _ = "docs/new/input.json"\n    dp')),
    ("a literal a function lost passes", P, "    if left:\n", "    if False:\n"),
    ("a replaced file can be opened", P, "            if p in replaced:", "            if False:"),
    ("changed bytes can be opened", P, "            if p in want and not sha256(p)", "            if False and not sha256(p)"),
    ("the base's inline literals count as named", P, 'if k != "inline"} | {"inline": [list(d.values()) for d in prof["inline"].values()]}',
     "}"),
    ("a function no command runs still runs", P, '            setattr(M, f, stopped(f"{name}.{f}"))\n', "            pass\n"),
    ("two spellings of one path may differ", P, "else (place(b), place(n))", "else (b, n)"),
    ("a wrong omit passes", P, '        bad += omitted.problems(prof.setdefault("omit", {}))\n', ""),
    ("nothing is left out", P, '        omitted.apply(name, M, self.prof["omit"])\n', ""),
    ("PROFILE.json does not say what was left out", P, ' "omit": prof["omit"],', ""),
    ("a short phase 2 run passes", P, '        omitted.check_p2(M, args, prof["omit"])\n', "        pass\n"),
    ("a step is left out without a reason", O, "isinstance(v, str) and v.strip()", "True"),
    ("half the closure grades are left out", O, "CLOSURE & set(omit) and not CLOSURE <= set(omit)", "False"),
    ("the readers of F0b and F1 stay without them", O, '"f0b" in omit and left', "False"),
    ("vatlas stays without F0b", O, 'READ_CLOSURE = ("vatlas", "prr", "rsn")', 'READ_CLOSURE = ("prr", "rsn")'),
    ("eav can't be left out", O, '"figures", "vatlas", "eav", "e2"', '"figures", "vatlas", "e2"'),
    ("PROFILE.json does not name the code that makes the edits", P, '"omit_sha256": sha256(omitted.__file__), ', ""),
    ("PROFILE.json does not name the base profile", P, 'sha256(omitted.__file__), "base_sha256": BASE_SHA256,',
     "sha256(omitted.__file__),"),
    ("phase 2 runs on v1's records", P, "        if old:\n", "        if False:\n"),
    ("a phase 2 record is not checked", O, '"gdefs": ("GDEFS", "E1_VF", ', '"gdefs": ("GDEFS", '),
    ("an edit that finds no text passes", O, "            if text.count(old) != 1:", "            if False:"),
    ("an edit takes control S with it", O, '        check_s(cS, arm, out["g"], None, blk, side)\n', ""),
    ("an edit takes the chdefs readouts' control R with it", O, """            if side == "with":
                check_r_figures(cE, f"E {arm}", D, res["fig"])
\'\'\', "")""", """            for k in E_STEPS:
                check_r(cE, f"E {arm} {k}", D, *OLD_E[side][k], res["out"][k], strings=(side == "with"))
            if side == "with":
                check_r_figures(cE, f"E {arm}", D, res["fig"])
\'\'\', "")"""),
    ("cr keeps an outcome", O, '                d["outcome"] = None\n', "                pass\n"),
    ("a changed binary passes", C, "            if a == b:\n", "            if a == b or Path(name).suffix not in TEXT:\n"),
]
FIG, CHK, NEW = "fd_g_figures.py", "fd_g_figures_check.py", ("test_fd_g_figures.py", "WithoutF0b")
OLD = ("test_fd_g_figures.py", "Controls", "EndToEnd", "Check", "Invocation")
CHAINS, ALL = ("test_fd_chain_profile.py", "Omit"), ("test_fd_chain_profile.py",)
NEW, ZEN = ("test_fd_chain_profile.py", "Later", "First"), ("test_fd_chain_profile.py", "Machine")
MUTANTS += [
    ("control S doesn't run", FIG, 's_files = {} if without_f0b(a) is None else control_s(a, r["g_readout"])', "s_files = {}", NEW),
    ("control S reads any files", FIG, 'report("S", f"{k} is the file Stage G ran on", got == want[k],', 'report("S", f"{k} is the file Stage G ran on", True,', NEW),
    ("control S leaves out the block", FIG, "sig = np.sqrt(np.diag(Ct + X)) / f", "sig = np.sqrt(np.diag(Ct)) / f", NEW),
    ("control S leaves out C_total", FIG, "sig = np.sqrt(np.diag(Ct + X)) / f", "sig = np.sqrt(np.diag(X)) / f", NEW),
    ("control S is loose", FIG, 'rel(p["sigma_total_over_f"], sig[cell_index(p["cells"])]) <= EXACT', 'rel(p["sigma_total_over_f"], sig[cell_index(p["cells"])]) <= 1e-6', NEW),
    ("control S reads one prediction", FIG, """    for p in g["predictions"]:
        report("S",""", """    for p in g["predictions"][:1]:
        report("S",""", NEW),
    ("control S doesn't read the block's own sigma", FIG, 'rel(xb["relative_sigma"], np.sqrt(np.diag(X)) / f) <= EXACT', "True", NEW),
    ("control S takes any shape", FIG, "(f.shape, Ct.shape, X.shape) == ((n,), (n, n), (n, n))", "True", NEW),
    ("control S takes another matrix of the file", FIG, 'z[xb["key"]]', 'z["C_resp"]', NEW),
    ("the sidecar doesn't say why", FIG, '"reason": why, ', '"reason": "", ', NEW),
    ("the sidecar doesn't name control S", FIG, '"K1", *(["S"] if s_files else []), ', '"K1", ', NEW),
    ("the sidecar doesn't name the two files", FIG, "**s_files}, ", "}, ", NEW),
    ("F0b is still read when left out", FIG, "return INPUTS if without_f0b(a) is None else", "return INPUTS if True else", NEW),
    ("F0b can be missing without a reason", FIG, "if a.without_f0b is None and (a.f0b_readout is None or any(s_files)):", "if False:", NEW),
    ("F0b can be given and left out", FIG, "a.without_f0b is not None and (a.f0b_readout is not None or ", "a.without_f0b is not None and (", NEW),
    ("a blank reason passes", FIG, " or not a.without_f0b.strip()):", "):", NEW),
    ("with F0b, its block isn't checked", FIG, '(b is None or b["extra_block"]["sha256"] == xb["sha256"])', "True", OLD),
    ("with F0b, its sigma isn't checked", FIG, "    if b is not None:\n", "    if False:\n", OLD),
    ("with F0b, its definition isn't checked", FIG, "for k in INPUTS[:5] if k in r}", "for k in INPUTS[:4] if k in r}", OLD),
    ("the checker takes any reason", CHK, 's["options"].get("without_f0b", {}).get("reason") == a.without_f0b', "True", NEW),
    ("the checker doesn't ask for control S", CHK, '("S" in s["controls_passed"]) == left_out', "True", NEW),
    ("the checker takes files Stage G didn't use", CHK, """[digests["s1_npz"], digests["extra_block_npz"]]
           == [g["inputs_sha256"]["s1_npz"], g["extra_block"]["sha256"]])""", "True)", NEW),
    ("the checker takes half the option", CHK, "    if {left_out} != {", "    if False and {left_out} != {", NEW),
    ("a chain gives the figures another block", O, 'str(p.s1_npz), "--extra-block-npz", xb[1],', 'str(p.s1_npz), "--extra-block-npz", str(p.cresp),', CHAINS),
    ("a chain gives the figures no reason of the profile's", O, 'M.WITHOUT_F0B = omit["f0b"]', 'M.WITHOUT_F0B = "left out"', CHAINS),
    ("the C_PL5D chain's figure pins still name an F0b", O, """pins={"definition": pins_of("fd_g_figures", "PINS")["definition"], "g_readout\"""", """pins={**pins_of("fd_g_figures", "PINS"), "g_readout\"""", CHAINS),
    ("the V_F chain's figure pins still name an F0b", O, """'pins={"definition": FG.PINS["definition"], "g_readout"'""", """'pins={**FG.PINS, "g_readout"'""", CHAINS),
    ("the figures' edits are made when the figures go too", O, 'if "f0b" in omit and "figures" not in omit else', 'if "f0b" in omit else', CHAINS),
    ("e2 can't be left out", O, '"eav", "e2", "e2sens"', '"eav", "e2sens"', CHAINS),
    ("a left-out readout's record must still be new", O, "for k, names in RECORDS.items() if k not in omit for c in names", "for k, names in RECORDS.items() for c in names", CHAINS),
    ("the driver doesn't pass what is left out", P, """digests,
                                  prof["omit"])""", "digests)", CHAINS),
]
LATE, FIRSTS = ("test_fd_chain_profile.py", "Later"), ("test_fd_chain_profile.py", "First")
SET, FIVE = ("test_fd_chain_profile.py", "Base", "Set"), ("test_fd_chain_profile.py", "Predictions")
MUTANTS += [
    ("the default deposit keeps v1's labels", P, "dataclasses.replace(new[id(v)], **same)", "new[id(v)]", SET),
    ("the reference file's label isn't a setting", P, '("REFERENCE_LABEL", "STATUS", "LABELS")', '("STATUS", "LABELS")', SET),
    ("the final deposit's chi2 sentence isn't a setting", P, """,
                                       f"). The paper's {CHI2_LABEL}"),""", "),", SET),
    ("the deposit's files aren't compared", P, '        got[what] = read(what,', '        got[what] = want if what == "deposit" else read(what,', FIVE),
    ("only the deposit and the figure are compared, not the profile", P, "    bad += [f\"the {k} has", '    want = got["deposit"]\n    bad += [f"the {k} has', FIVE),
    ("a shorter list passes", P, "for k, v in got.items() if len(v) != len(want)]", "for k, v in got.items() if len(v) > len(want)]", FIVE),
    ("a figure from another readout passes", P, "or source not in inputs:", "or False:", FIVE),
    ("a longer list passes", P, "for k, v in got.items() if len(v) != len(want)]", "for k, v in got.items() if len(v) < len(want)]", FIVE),
    ("names aren't compared", P, "for g, w in zip(v, want) if g != w]", "for g, w in zip(v, want) if g[1:] != w[1:]]", FIVE),
    ("paths aren't compared", P, "for g, w in zip(v, want) if g != w]", "for g, w in zip(v, want) if g[::2] != w[::2]]", FIVE),
    ("the order isn't compared", P, "for g, w in zip(v, want) if g != w]", "for g, w in zip(sorted(v), sorted(want)) if g != w]", FIVE),
    ("a missing digest is a match", P, "not isinstance(source, str) or len(source) != 64 or ", "", FIVE),
    ("a pin stated for the default deposit is overridden", P, 'if f.name not in want[k]["$fields"]\n                        and ', "if ", SET),
    ("the two copies of the status may differ", P, 'if dc["LABELS"]["status"] != dc["STATUS"]:', "if False:", ("test_fd_chain_profile.py", "Load")),
    ("a missing inline value is carried", P, "    if isinstance(base, dict) and isinstance(new, dict):\n",
     '    if isinstance(base, dict) and isinstance(new, dict):\n        new = {k: new.get(k, "$carry") for k in base} if "inline" in at else new\n',
     ("test_fd_chain_profile.py", "Load")),
]
MUTANTS += [
    ("cr can't be left out", O, '"xk", "cr", "cr-verdict"', '"xk", "cr-verdict"', CHAINS),
    ("cr goes and xk still makes it", O, 'if "cr" in omit and ("xk" not in omit or', 'if "cr" in omit and (', CHAINS),
    ("cr goes and its verdict is left out too", O, ' or "cr-verdict" in omit):', "):", CHAINS),
    ("a later digest is the base's", P, "return UNMADE[:len(base)]", "return base", NEW),
    ("a path or a label can be later", P, "if new == LATER and isinstance(base, str) and HEX.fullmatch(base):", "if new == LATER:", NEW),
    ("a run that writes the stand-in passes", P, "        rc = rc or int(bool(bad))\n", "", NEW),
    ("PROFILE.json does not say what was later", P, '"later": prof["_later"]', '"later": []', NEW),
    ("fill takes the base's own file", P, 'committed(n) if b != n else (None, f"{n} is still the base\'s file")', "committed(n)", NEW),
    ("fill picks one of two files", P, "if not why and len({h for h, _ in found.values()}) > 1:", "if False:", NEW),
    ("fill forgets the files at fixed places", P, "for m, rels in UNDER_FD.items() for rel in rels]\n    pairs = {",
     "for m, rels in () for rel in rels]\n    pairs = {", NEW),
    ("a first run needs the machine of readouts it doesn't reproduce", P, 'if command in FIRST else ("runs_on", "upstream_made_on")',
     'if False else ("runs_on", "upstream_made_on")', NEW),
    ("a first run is not told what is left out", P, 'M.main(sys.argv[1:], prof["omit"])', "M.main(sys.argv[1:], {})", NEW),
    ("a first readout is pinned to v1's upstream", F, "pins=E.step_pins(k, H, base))", "pins={**E.step_pins(k, H, base), **"
     "({'g_readout': A.COMMITTED['g'][1]} if k == 'g_sens2' else {})})", NEW),
    ("another block in a first readout passes", F, 'set(have["block"]) == {block}', "True", NEW),
    ("another upstream in a first readout passes", F, 'and have["upstream"] == {f: H[u] for f, u in A.UPSTREAM.get(k, {}).items()}', "", NEW),
    ("the first data product is pinned to v1's Stage G", F, '{**DP.PINS, "g_readout": H["g"]}', "DP.PINS", NEW),
    ("control S is not run without C_PL5D", F, '    V.check_s(c, arm, out["g"], ', '    (lambda *x: None)(c, arm, out["g"], ', NEW),
    ("control S is not run on the CH set", F, '        V.check_s(c, f"chdefs {side}", out["g"], None, blk, side)\n', "", NEW),
    ("control S takes one arm's covariance for both", F, 'V.WITHOUT_F: np.array(d["matrices"][A.WITHOUT])}\n    for',
     'V.WITHOUT_F: np.array(d["matrices"][A.REPORTED])}\n    for', NEW),
    ("other CH predictions pass", F, "A.sha256(p.s5p_sums) == V.CHDEFS_SUMS, str", "True, str", NEW),
    ("the CH readouts are pinned to the first set's manifest", F, '{"s5p_sums": V.CHDEFS_SUMS})', "{})", NEW),
    ("a used directory passes", F, "not BA.exists() or not any(BA.iterdir())", "True", NEW),
    ("figures that need F0b pass", F, '"f0b" in omit)', "True)", NEW),
    ("figures are drawn though left out", F, '    if "figures" in omit:\n        return\n', "", NEW),
    ("the CH figures don't name their block and set", F, '(c.p, "figures", xb, xb, out, fig, "without"), *extra]', '(c.p, "figures", xb, xb, out, fig, "without")]', NEW),
    ("the CH figures' check is not told the set", F, 'if x in ("--prediction-set", "gencmp-chdefs")', "if False", NEW),
    ("a step is not started on Zen", P, 'if prof.get("_zen") else []', "if False else []", ZEN),
    ("every step is started on Zen", P, 'm["runs_on"]["core"] == "Zen"', "True", ZEN),
    ("the core is not looked at", P, '"core": core()}', '"core": "Zen"}', ZEN),
    ("the run-period block's labels aren't a setting", P, '"fd_cpl_addition": ("LABELS",), ', "", SET),
    ("V_F's labels aren't a setting", P, ', "fd_vf_addition": ("LABELS",)}', "}", SET),
    ("fill takes a file that isn't committed", P, 'return (h, "") if Path(p).is_file() and sha256(p) == h else (None, f"{p} is not the committed file")', 'return sha256(p), ""', LATE),
    ("fill gives an uncommitted file git's empty answer", P, "    if r.returncode:\n", "    if False:\n", LATE),
    ("fill takes a file outside the repository", P, '    if not p.startswith(f"{REPO}/"):', "    if False:", LATE),
    ("fill takes the base's bytes at a new place", P, "if h == old[b] else (h, why)", "if False else (h, why)", LATE),
    ("fill forgets a new file that isn't there yet", P, "            why = [w for h, w in found.values() if h is None]\n",
     "            found, why = {n: hw for n, hw in found.items() if hw[0]}, []\n", LATE),
    ("fill doesn't look at the file beside the digest", P, "found = {n: found[n] for n in beside if n in found} or found", "found = dict(found)", LATE),
    ("$later passes where the base has no digest", P, "    elif isinstance(new, str):\n", "    elif isinstance(new, str) and base is not None:\n", LATE),
    ("the driver writes into a used directory", P, "    if out.exists() and (not out.is_dir() or any(out.iterdir())):", "    if False:", FIRSTS),
    ("a first run without figures doesn't say F0b is missing", F, '"f0b" in omit)', '"figures" in omit or "f0b" in omit)', FIRSTS),
    ("the driver's own threads aren't checked before", P, '        on_zen("before")\n', "        pass\n", ZEN),
    ("the driver's own threads aren't checked after", P, '            on_zen("after") ', "            pass ", ZEN),
    ("the record keeps the exit code from before that check", P, "            rc = e.code\n", "            sys.exit(e.code)\n", ZEN),
    ("without figures the chain still asks for their matplotlib", O, '        ("figures", "        check_renderer(cS, D)\\n", ""),\n', ""),
    ("the figures' folder is looked for though they are left out", P, 'if rel != "fd/figures" or "figures" not in prof["omit"]]', "]", CHAINS),
]
MUTANTS = [m if len(m) > 4 or m[1] != O else (*m, CHAINS) for m in MUTANTS]          # Omit holds the tests of fd_chain_omit.py
PERIOD = ("test_fd_chain_profile.py", "Set.test_the_v_f_product_and_deposit_can_carry_the_period_blocks_labels", "Set.test_a_tool_that_writes_the_period_blocks_labels_itself_stops")
MUTANTS += [
    ("the setting does nothing", P, "            period_labels(M)\n", "            pass\n", PERIOD),
    ("every new profile gets the labels", P, 'if name == "fd_vf_addition" and self.prof.get("period_labels_in_vf"):', 'if name == "fd_vf_addition" and not self.prof["_base"]:', PERIOD),
    ("the product doesn't get them", P, "lambda dp: added(product(dp)), deposit_variant\n", "product, deposit_variant\n", PERIOD),
    ("the deposit doesn't get them", P, "lambda dp: added(product(dp)), deposit_variant\n", "lambda dp: added(product(dp)), variant\n", PERIOD),
    ("one of the five labels is missing", P, '"context_5a_5b", "not_citable_for")', '"context_5a_5b")', PERIOD),
    ("a setting that isn't true or false passes", P, 'if type(prof.get("period_labels_in_vf", False)) is not bool:', "if False:", PERIOD),
    ("a label the tool wrote itself is written over", P, '        if "run_period_block" in labels:\n', "        if False:\n", PERIOD),
]
ALONE = ("test_fd_chain_profile.py", "First.test_it_asks_only_for_the_machine_it_runs_on", "First.test_the_run_period_block_alone")
MUTANTS += [
    ("the run-period block alone asks for the machine of readouts it doesn't reproduce", P, "if command in FRESH else", "if command in FIRST else", ALONE),
    ("the template asks for it too", P, "if c in FRESH else", "if c in FIRST else", ALONE),
    ("its output directory isn't found", P, 'if command in ("cpl-block", "vf-block", "p2") else', 'if command in ("vf-block", "p2") else', ALONE),
    ("the C_PL chain is started for it", P, '"cpl-block": ("fd_cpl_addition", ["block"])', '"cpl-block": ("fd_cpl_addition", ["chain"])', ALONE),
]
MUTANTS += [("a shortened option names another directory", P, "        return None                                         # the tools' parsers", "        pass                                                # the tools' parsers", ALONE)]
NOTES = ("test_fd_chain_profile.py", "Set.test_the_data_products_can_carry_dated_notes_beside_two_texts", "Set.test_a_tool_that_writes_a_note_itself_stops")
MUTANTS += [
    ("the notes aren't set", P, '            product_notes(name, M, self.prof["_notes"])\n', "            pass\n", NOTES),
    ("the V_F product gets no note", P, 'NOTED = ("fd_data_product", "fd_cpl_addition", "fd_vf_addition")', 'NOTED = ("fd_data_product", "fd_cpl_addition")', NOTES),
    ("the first product gets one note", P, "added(M.LABELS, PRODUCT_NOTES)", 'added(M.LABELS, ("cells_note",))', NOTES),
    ("the later products get both", P, 'added(product(dp), ("cells_note",))', "added(product(dp), PRODUCT_NOTES)", NOTES),
    ("another file of notes passes", P, ' or hashlib.sha256(raw).hexdigest() != named["sha256"]:', ":", NOTES),
    ("a third text passes", P, "sorted(notes) != sorted(PRODUCT_NOTES)", "not set(PRODUCT_NOTES) <= set(notes)", NOTES),
    ("an empty note passes", P, "isinstance(x, str) and x.strip() for x in notes", "isinstance(x, str) for x in notes", NOTES),
    ("a note the tool wrote itself is written over", P, "        if set(keys) & set(labels):\n", "        if False:\n", NOTES),
    ("what is wrong with the file isn't said", P, '        bad.append(f"product_notes: {type(e).__name__} {e}")\n', "        pass\n", NOTES),
]
SECOND = {"digests of different files are replaced too": ("equal, digests, replaced = {}, {}, {}", "equal, digests, replaced = {}, dict(SEED), {}")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clone", type=Path, required=True)
    ap.add_argument("--first", type=int, default=1, help="start at this mutant, to finish a run that was stopped")
    ap.add_argument("--changed", action="store_true", help="only fd_chain_omit.py's mutants and those from 55 on")
    ap.add_argument("--only", type=int, nargs="+", help="only these, by number")
    args = ap.parse_args()
    nd = args.clone.resolve() / "nd-unfolding"
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("STOP: SIGTERM"))    # so a stopped run puts the file back
    if not (nd.parent / ".scratch-clone").is_file():
        sys.exit("STOP: not a scratch clone")

    def tests(which=ALL) -> tuple:
        t = time.time()
        r = subprocess.run([sys.executable, "-B", f"tests/{which[0]}", "-f", *which[1:]], cwd=nd, capture_output=True, text=True,
                           timeout=300)
        last = [ln for ln in r.stderr.splitlines() if ln.startswith(("FAIL:", "ERROR:", "Ran", "OK"))]
        return r.returncode, " | ".join(last)[:200], time.time() - t
    bad, run = 0, [(i, m) for i, m in enumerate(MUTANTS, 1) if i >= args.first and (args.only is None or i in args.only) and (not args.changed or i > 54 or m[1] == O)]
    suites = list(dict.fromkeys(m[4:] or (ALL,) for _, m in run))
    for which in suites:
        rc, last, s = tests(*which)
        print(f"unmutated {' '.join(*which)}: rc {rc}, {last}, {s:.0f} s", flush=True)
        if rc:
            return 1
    for i, (name, f, a, b, *which) in run:
        src = (nd / f).read_text()
        new = src
        for x, y in ((a, b), *([SECOND[name]] if name in SECOND else [])):
            if new.count(x) != 1:
                sys.exit(f"STOP: mutant {i} {name}: its text is in {f} {new.count(x)} times")
            new = new.replace(x, y)
        try:
            (nd / f).write_text(new)
            rc, last, s = tests(*which)
        finally:
            (nd / f).write_text(src)
        bad += rc == 0
        print(f"{i:2d} {'KILLED  ' if rc else 'SURVIVED'} {name}: {last}, {s:.0f} s", flush=True)
    rc = 0
    for which in suites:
        one, last, s = tests(*which)
        rc |= one
        print(f"unmutated again {' '.join(*which)}: rc {one}, {last}, {s:.0f} s")
    print(f"{len(run) - bad} of {len(run)} killed: {' '.join(str(i) for i, _ in run)}")
    return 1 if bad or rc else 0


if __name__ == "__main__":
    sys.exit(main())
