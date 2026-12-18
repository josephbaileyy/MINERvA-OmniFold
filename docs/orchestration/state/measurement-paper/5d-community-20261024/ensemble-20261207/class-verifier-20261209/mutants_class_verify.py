"""Mutants of the class verifier: each removes or weakens one check; test_ensemble_class_verify.py must fail on every
one.

    python3 -B mutants_class_verify.py [--out mutants-class-verify.txt] [--jobs 1] [--only V19 V35 ...]

It works on MIRRORS, never the live tree: a temp directory holding a copy of this package at its repo path, the
worktree's .git file (the roster test reads the roster with `git show HEAD:`), and a symlink to the repo's
nd-unfolding. The BASELINE (a mirror unmutated) must pass first. A mutant SURVIVES if the tests pass. Each line names
the tests that failed.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO)
V = "ensemble_class_verify.py"
R = "class_verify_roster139.py"
TESTS = ("test_ensemble_class_verify.py", "test_class_verify_roster139.py")

# V92 moves C-REPEAT ahead of the one-run check: the block as the verifier has it, and reordered.
V92_BLOCK = '        # One run, one member: no two members may count the same product, side file, column or product identity\n        # (#1899 read 2, BLOCKER 1). Every member sharing one fails.\n        shared = {}\n        for name, row in rows.items():\n            for key in ("product_sha256", "side_sha256", "column_sha256"):\n                if row[key] != "-":\n                    shared.setdefault((key, row[key]), []).append(name)\n        for name, m in report["members"].items():\n            shared.setdefault(("product_identity_sha256", m["product_identity_sha256"]), []).append(name)\n        for (key, _), names in sorted(shared.items()):\n            if len(set(names)) > 1:\n                for name in sorted(set(names)):\n                    report["members"].pop(name, None)\n                    report["failed"].setdefault(name, f"its {key} is also member(s) {sorted(set(names) - {name})}\'s")\n        repeat = c_repeat(root, a, kind, rows, report, cache)    # only members that survived the one-run check\n'
V92_MOVED = '        repeat = c_repeat(root, a, kind, rows, report, cache)    # only members that survived the one-run check\n        # One run, one member: no two members may count the same product, side file, column or product identity\n        # (#1899 read 2, BLOCKER 1). Every member sharing one fails.\n        shared = {}\n        for name, row in rows.items():\n            for key in ("product_sha256", "side_sha256", "column_sha256"):\n                if row[key] != "-":\n                    shared.setdefault((key, row[key]), []).append(name)\n        for name, m in report["members"].items():\n            shared.setdefault(("product_identity_sha256", m["product_identity_sha256"]), []).append(name)\n        for (key, _), names in sorted(shared.items()):\n            if len(set(names)) > 1:\n                for name in sorted(set(names)):\n                    report["members"].pop(name, None)\n                    report["failed"].setdefault(name, f"its {key} is also member(s) {sorted(set(names) - {name})}\'s")\n'

R63_BLOCK = '        # One run, one member (the release verifier\'s rule): every member sharing a digest or an identity fails.\n        shared = {}\n        for name, row in rows.items():\n            for key in ("product_sha256", "side_sha256", "column_sha256"):\n                if row[key] != "-":                   # a (B) member has no column (the release verifier\'s rule)\n                    shared.setdefault((key, row[key]), []).append(name)\n        for name, m in report["members"].items():\n            shared.setdefault(("product_identity_sha256", m["product_identity_sha256"]), []).append(name)\n        for (key, _), names in sorted(shared.items()):\n            if len(set(names)) > 1:\n                for name in sorted(set(names)):\n                    report["members"].pop(name, None)\n                    report["failed"].setdefault(name, f"its {key} is also member(s) {sorted(set(names) - {name})}\'s")\n        repeat = c_repeat(root, a, kind, rows, report, cache, members)\n'
R63_MOVED = '        repeat = c_repeat(root, a, kind, rows, report, cache, members)\n        # One run, one member (the release verifier\'s rule): every member sharing a digest or an identity fails.\n        shared = {}\n        for name, row in rows.items():\n            for key in ("product_sha256", "side_sha256", "column_sha256"):\n                if row[key] != "-":                   # a (B) member has no column (the release verifier\'s rule)\n                    shared.setdefault((key, row[key]), []).append(name)\n        for name, m in report["members"].items():\n            shared.setdefault(("product_identity_sha256", m["product_identity_sha256"]), []).append(name)\n        for (key, _), names in sorted(shared.items()):\n            if len(set(names)) > 1:\n                for name in sorted(set(names)):\n                    report["members"].pop(name, None)\n                    report["failed"].setdefault(name, f"its {key} is also member(s) {sorted(set(names) - {name})}\'s")\n'

MUTANTS = [
    ("V1 a member outside the roster accepted", V,
     'outside = sorted(m for m in rows if members.get(m) != rows[m]["reference_sha256"])', "outside = []"),
    ("V2 missing members not reported", V, '"missing": sorted(set(members) - set(rows))', '"missing": []'),
    ("V3 file digests not compared", V, "    if got != digest:\n        raise Incomplete(",
     "    if False:\n        raise Incomplete("),
    ("V4 roster and manifest pins not compared", V, "    if got != digest:\n        raise Refused(",
     "    if False:\n        raise Refused("),
    ("V5 done verdict ignored", V, ' or done.get("verdict") != "PASS":', ":"),
    ("V6 done schema ignored", V, 'if done.get("schema") != DONE_SCHEMA[kind] or ', "if "),
    ("V7 SHA256SUMS not compared with the done marker", V, "    if common_parse_sums(sums) != products:",
     "    if False:"),
    ("V8 the done marker's list not checked", V, 'if products.get(rels[k][len(prefix):]) != row[f"{k}_sha256"]:',
     "if False:"),
    ("V9 run record fields not checked", V, "if entry.get(key) != value:", "if False:"),
    ("V10 a null node accepted", V, 'if not isinstance(run.get("node"), str) or not run["node"]:', "if False:"),
    ("V11 side file C-LINK skipped", V, "        common.check_product_link(side_meta, product)", "        pass"),
    ("V12 column C-LINK skipped", V, 'if col_meta.get("product_identity_sha256") != identity:', "if False:"),
    ("V13 column dtype not checked", V,
     'if w.ndim != 1 or w.dtype.name != col_meta.get("dtype") or w.size != col_meta.get("n_rows"):', "if False:"),
    ("V14 symlinks followed", V, "        if path.is_symlink():", "        if False:"),
    ("V15 dotted paths accepted", V, 'part in ("", ".", "..") for part in rel.split("/")):',
     'part in ("",) for part in rel.split("/")):'),
    ("V16 an (A) member without a column accepted", V,
     'if kind == "A" and not HEX64.fullmatch(row["column_sha256"]):', "if False:"),
    ("V17 a (B) member with a column accepted", V,
     'if kind == "B" and (row["column"], row["column_sha256"]) != ("-", "-"):', "if False:"),
    ("V18 a repeated manifest member accepted", V, '        if row["member"] in rows:', "        if False:"),
    ("V19 the report may be overwritten", V, "        if os.path.lexists(a.report):", "        if False:"),
    ("V20 the manifest header not checked", V, 'if lines[1] != "\\t".join(MANIFEST_COLUMNS):', "if False:"),
    ("V21 side file schema not checked", V,
     'if side_meta.get("schema") != common.SCHEMA_UNION or "union_xsec" not in side:', "if False:"),
    ("V22 column schema not checked", V,
     'if col_meta.get("schema") != common.SCHEMA_COLUMN or set(col) != {"w", "meta"}:', "if False:"),
    ("V23 column and side file may disagree", V, "            if col_meta.get(key) != side_meta.get(key):",
     "            if False:"),
    ("V24 a repeated roster row accepted", V, '        if r["file_name"] in members:', "        if False:"),
    ("V25 laterals treated as (B)", V, '"universes": "A", "laterals": "A",', '"universes": "A", "laterals": "B",'),
    ("V26 a product outside the done marker's directory accepted", V,
     "        if not rels[k].startswith(prefix):", "        if False:"),
    ("V27 roster rows of other content counted", V,
     '        if r["content"] != ROSTER_CONTENT or r["ensemble"] != klass:', '        if r["ensemble"] != klass:'),
    ("V28 the manifest's line endings not checked", V,
     'if not text.endswith("\\n") or "\\r" in text or lines[0] != f"# {MANIFEST_SCHEMA}":',
     'if lines[0] != f"# {MANIFEST_SCHEMA}":'),
    ("V29 a non-uniform code set accepted", V, '    if report["members"] and not report["code_uniform"]:',
     "    if False:"),
    ("V30 --expect-code-sha256 not compared", V, '    elif expect_code is not None and report["code_sha256"] != expect_code:',
     "    elif False:"),
    ("V31 the done marker's schema not per kind", V, 'if done.get("schema") != DONE_SCHEMA[kind] or ',
     'if done.get("schema") not in DONE_SCHEMA.values() or '),
    ("V32 a side file with no code set accepted", V,
     '    if not isinstance(code, dict) or not code or not all(isinstance(v, str) and HEX64.fullmatch(v) for v in code.values()):',
     "    if False:"),
    # #1899 read 1 (codex-school, at 49b14367)
    ("V33 a row's product not bound to its member", V, 'if rels["product"].rsplit("/", 1)[-1] != member:', "if False:"),
    ("V34 the (B) layout not checked", V, "    if got != want:\n        raise Incomplete(f\"the (B) marker",
     "    if False:\n        raise Incomplete(f\"the (B) marker"),
    ("V35 the (A) marker name not checked", V, "        if name != A_DONE:", "        if False:"),
    ("V36 listed files not opened", V, '            load_hashed(root, full, digest, "a listed file", cache)',
     "            pass"),
    ("V37 a repeated JSON key accepted", V, "        if len(keys) != len(set(keys)):", "        if False:"),
    ("V38 a non-object marker accepted", V, '    if not isinstance(doc, dict):\n        raise Incomplete(f"{what} is not',
     '    if False:\n        raise Incomplete(f"{what} is not'),
    ("V39 a non-npz product accepted", V, "    if not isinstance(z, np.lib.npyio.NpzFile):", "    if False:"),
    ("V40 a 0-d product array accepted", V, "    if zero_d:", "    if False:"),
    ("V41 a (B) record naming its member twice accepted", V, "        if len(entries) != 1:", "        if not entries:"),
    ("V42 the (B) record's side file not checked", V,
     '        if (entry.get("side"), entry.get("side_sha256")) != (side_name, row["side_sha256"]):', "        if False:"),
    ("V43 the (B) record's complete not checked", V,
     '        if not (isinstance(run.get("complete"), dict) and run["complete"].get("pass") is True):', "        if False:"),
    ("V44 directories followed by the read", V,
     'DIR_FLAGS = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_DIRECTORY", 0)',
     'DIR_FLAGS = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)'),
    ("V45 the leaf followed by the read", V,
     'leaf = os.open(parts[-1], os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=fd)',
     "leaf = os.open(parts[-1], os.O_RDONLY, dir_fd=fd)"),
    ("V46 the roster header not checked", V, 'if tuple(lines[0].split("\\t")) != ROSTER_COLUMNS:', "if False:"),
    ("V47 a roster file name not checked", V, 'if "/" in r["file_name"] or not r["file_name"].endswith(".npz"):',
     "if False:"),
    ("V48 the roster's line ends not checked", V, '    if "\\r" in text or not text.endswith("\\n"):\n        raise Refused("the roster',
     '    if False:\n        raise Refused("the roster'),
    # #1899 read 2 (the delta read)
    ("V49 one product counted by two members", V, "        if len(set(names)) > 1:\n", "        if False:\n"),
    ("V50 the product identity not in the one-run check", V,
     '        shared.setdefault(("product_identity_sha256", m["product_identity_sha256"]), []).append(name)\n',
     "        pass\n"),
    ("V51 an (A) run's reference not the member's", V,
     'if run.get("reference_sha256") != row["reference_sha256"]:', "if False:"),
    ("V52 the run record parsed from a second open", V,
     'run = strict_json(load_hashed(root, under(record_name), products[record_name], "the run record"), "the run record")',
     'run = strict_json(read_inside(root, under(record_name)), "the run record")'),
    ("V53 a (B) product in another directory accepted", V,
     'if (rels["product"], rels["side"]) != (prefix + member, f"{prefix}{B_SIDE_DIR}/{side_name}"):', "if False:"),
    ("V54 a malformed zip escapes the member", V,
     "MEMBER_ERRORS = (Incomplete, OSError, ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError,\n"
     "                 zipfile.BadZipFile, EOFError)",
     "MEMBER_ERRORS = (Incomplete, OSError, ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError)"),
    ("V55 a failed report write leaves its file", V, "                os.unlink(a.report)\n", ""),
    ("V56 a --root symlink followed", V, '        if self.path.is_symlink():\n            raise Refused(',
     '        if False:\n            raise Refused('),
    ("V57 the side digest not in the one-run check", V, 'for key in ("product_sha256", "side_sha256", "column_sha256"):',
     'for key in ("product_sha256", "column_sha256"):'),
    ("V58 the column digest not in the one-run check", V, 'for key in ("product_sha256", "side_sha256", "column_sha256"):',
     'for key in ("product_sha256", "side_sha256"):'),
    # ensemble-class-manifest/2 and C-REPEAT (the V2-F2D pin-manifest schema rev 3, (1) and (2))
    ("V59 the attempt not the done marker's directory", V,
     '    if plain_id(row["attempt"], what) != attempt_of(row["done"], what):\n        raise Refused(f"{what}: attempt',
     '    if False:\n        raise Refused(f"{what}: attempt'),
    ("V60 a done marker outside an attempt directory accepted", V, '    if not isinstance(done, str) or "/" not in done:',
     "    if False:"),
    ("V61 a rejected attempt id not checked", V, "    for rel in rejected:\n        plain_id(rel, what)",
     "    for rel in rejected:\n        pass"),
    ("V62 a rejected attempt named twice accepted", V, "    if len(set(rejected)) != len(rejected):", "    if False:"),
    ("V63 the accepted attempt also rejected", V, '    if row["attempt"] in rejected:', "    if False:"),
    ("V64 another member's accepted attempt rejected", V, 'both = sorted(accepted & set(row["rejected"]))', "both = []"),
    ("V65 rerun_sha256's form not checked", V,
     'if row["rerun_sha256"] != "-" and not HEX64.fullmatch(row["rerun_sha256"]):', "if False:"),
    ("V66 the run record's mode not checked", V, '    if run.get("mode") not in MODES:', "    if False:"),
    ("V67 rerun_sha256 not tied to kind and mode", V,
     '    if want_rerun != bool(HEX64.fullmatch(row["rerun_sha256"])):', "    if False:"),
    ("V68 rejected attempts not checked on disk", V,
     'result["rejected"] = {rel: check_rejected(root, rel, kind) for rel in rows[name]["rejected"]}',
     'result["rejected"] = {}'),
    ("V69 a rejected attempt with a PASS marker accepted", V, "    if passed:\n        raise Incomplete(",
     "    if False:\n        raise Incomplete("),
    ("V70 a rejected attempt with no evidence accepted", V, '    if not entries.get("STOP.json") and not verdicts:',
     "    if False:"),
    ("V71 a linked file in a rejected attempt counted", V,
     "stat.S_ISREG(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode)", "True"),
    ("V72 a linked rejected marker not refused", V,
     '        if not entries[name]:\n            raise Incomplete(f"rejected attempt',
     '        if False:\n            raise Incomplete(f"rejected attempt'),
    ("V73 a rejected attempt's directories followed", V,
     "            try:\n                nxt = os.open(part, DIR_FLAGS, dir_fd=fd)",
     '            try:\n                nxt = os.open(part, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0), dir_fd=fd)'),
    ("V74 --repeats without its pin", V, "    if (a.repeats is None) != (a.expect_repeats_sha256 is None):",
     "    if False:"),
    ("V75 the repeats table's pin not compared", V,
     'pinned(a.repeats, a.expect_repeats_sha256, "the repeats table")', "Path(a.repeats).read_bytes()"),
    ("V76 the repeats table's header not checked", V, 'if lines[1] != "\\t".join(REPEATS_COLUMNS):', "if False:"),
    ("V77 the repeats table's line ends not checked", V,
     'if not text.endswith("\\n") or "\\r" in text or lines[0] != f"# {REPEATS_SCHEMA}":',
     'if lines[0] != f"# {REPEATS_SCHEMA}":'),
    ("V78 a witness of no manifest member accepted", V, '        if row["member"] not in rows:', "        if False:"),
    ("V79 a witness at a manifest row's own attempt", V, '        if row["attempt"] in taken:', "        if False:"),
    ("V80 a witness listed twice accepted", V, '        if (row["member"], row["attempt"]) in seen:', "        if False:"),
    ("V81 a witness's digests' form not checked", V,
     '        for key in ("done_sha256", "product_sha256", "side_sha256"):\n            if not HEX64.fullmatch(row[key]):\n'
     '                raise Refused(f"{what}',
     '        for key in ():\n            if not HEX64.fullmatch(row[key]):\n                raise Refused(f"{what}'),
    ("V82 a witness's column rule not checked", V,
     'if (kind == "A") != bool(HEX64.fullmatch(row["column_sha256"])) or (kind == "B" and row["column_sha256"] != "-"):',
     "if False:"),
    ("V83 a witness on the member's own node", V, '    if got["node"] == member["node"]:', "    if False:"),
    ("V84 a witness by another writer or mode", V,
     '    if (got["writer"], got["mode"]) != (member["writer"], member["mode"]):', "    if False:"),
    ("V85 check_rerun skipped", V, '    if not rerun["pass"]:', "    if False:"),
    ("V86 the witness's side file and column not the member's", V,
     '    if (rep["side_sha256"], rep["column_sha256"]) != (member_row["side_sha256"], member_row["column_sha256"]):',
     "    if False:"),
    ("V87 nodes not covered", V, 'out["missing_nodes"] = sorted(', 'out["missing_nodes"] = [] and sorted('),
    ("V88 writers not covered", V, 'out["missing_writers"] = sorted(', 'out["missing_writers"] = [] and sorted('),
    ("V89 a saved-reference witness covers a node", V,
     'covered = [w for w in out["witnesses"] if w["member"] in free]', 'covered = out["witnesses"]'),
    ("V90 a failed witness passes C-REPEAT", V, 'out["pass"] = not out["failed"] and ', 'out["pass"] = '),
    ("V91 the exit code ignores C-REPEAT", V, 'return 0 if c["pass"] and r["pass"] else 3', 'return 0 if c["pass"] else 3'),
    ("V92 C-REPEAT before the one-run check", V, V92_BLOCK, V92_MOVED),
    # the director's ruling on #1918: one invocation per --out
    ("V93 two invocations in one attempt accepted", V, "    if len(markers) > 1:\n        raise Refused(",
     "    if False:\n        raise Refused("),
    ("V94 an accepted attempt's markers not counted", V,
     "    one_invocation(sorted(n for n in list_inside(root, ddir) if is_marker(n, kind)), ddir)\n", ""),
    ("V95 a rejected attempt's markers not counted", V, "    one_invocation(markers, rel)\n", ""),
    # the reference-free roster mode (class_verify_roster139.py)
    ('R1 a roster stem not checked', R,
     'if not stem or "/" in stem or stem.startswith("."):',
     'if False:'),
    ('R2 a stem listed twice in the class accepted', R,
     '        if name in members:\n            raise Refused(f"the 139 roster lists',
     '        if False:\n            raise Refused(f"the 139 roster lists'),
    ('R3 roster_row not read (form, argv, one row)', R,
     'members[name] = common.roster_row(raw, definition, row["writer"], stem, row["task_argv_sha256"])',
     'members[name] = row'),
    ('R4 rows of another definition selected', R,
     'if (row["definition"], row["class"]) != (definition, klass):',
     'if row["class"] != klass:'),
    ('R5 rows of another class selected', R,
     'if (row["definition"], row["class"]) != (definition, klass):',
     'if row["definition"] != definition:'),
    ('R6 a roster with no rows of the class accepted', R,
     '    if not members:\n        raise Refused(f"the 139 roster has no rows',
     '    if False:\n        raise Refused(f"the 139 roster has no rows'),
    ('R7 the roster read through links (not walked from the checkout)', R,
     '        raw = v.read_inside(root, rel)',
     '        raw = path.read_bytes()'),
    ('R8 the roster pin not compared', R,
     '    if got != digest:\n        raise Refused(f"the 139 roster',
     '    if False:\n        raise Refused(f"the 139 roster'),
    ('R9 C-PINS: the blob not compared', R,
     'if mode not in ("100644", "100755") or stage != "0" or sha1 != blob:',
     'if mode not in ("100644", "100755") or stage != "0":'),
    ('R10 a row stem with a saved reference accepted', R,
     'saved = sorted({f"{stem}.npz" for stem in roster_stems(raw)} & release_names(release))',
     'saved = []'),
    ('R11 a manifest row with a reference accepted', R,
     '            if cells[col] != "-":',
     '            if False:'),
    ('R12 rows keep the stand-in reference', R,
     '        row["reference_sha256"] = None',
     '        pass'),
    ("R13 the record's mode not checked", R,
     '"""A 139 roster member\'s run record: ensemble_data\'s reference-free record of THIS roster row."""\n    if run.get("mode") != "reference-free":',
     '"""A 139 roster member\'s run record: ensemble_data\'s reference-free record of THIS roster row."""\n    if False:'),
    ('R14 a record naming a reference accepted', R,
     '    if "reference_sha256" in run:',
     '    if False:'),
    ("R15 the record's definition not checked", R,
     '    want = (("definition", roster_row["definition"]),\n            ("roster_sha256"',
     '    want = (("roster_sha256"'),
    ("R16 the record's roster_sha256 not checked", R,
     '            ("roster_sha256", a.expect_roster_sha256),\n            ("roster_row", roster_row),\n',
     '            ("roster_row", roster_row),\n'),
    ("R17 the record's roster_row not checked", R,
     '            ("roster_row", roster_row),\n',
     ''),
    ("R18 the record's task_argv_sha256 not checked", R,
     '            ("task_argv_sha256", roster_row["task_argv_sha256"]),\n',
     ''),
    ("R19 the record's writer not checked", R,
     '            ("writer", roster_row["writer"]),\n            ("input_manifest_sha256", a.expect_input_manifest_sha256))',
     '            ("input_manifest_sha256", a.expect_input_manifest_sha256))'),
    ("R20 the record's input_manifest_sha256 not checked", R,
     '            ("writer", roster_row["writer"]),\n            ("input_manifest_sha256", a.expect_input_manifest_sha256))',
     '            ("writer", roster_row["writer"]))'),
    ("R21 the record's data_classes not checked", R,
     '    if not isinstance(classes, list) or roster_row["class"] not in classes:',
     '    if False:'),
    ('R22 data_classes as a string accepted', R,
     '    if not isinstance(classes, list) or roster_row["class"] not in classes:',
     '    if roster_row["class"] not in classes:'),
    ("R23 members' records not checked", R,
     '                    check_free(record_of(root, result["attempt"], result["run_record_sha256"], "the run record"),\n                               members[name], a)',
     '                    pass'),
    ("R24 witnesses' records not checked", R,
     '            check_free(run, members[w["member"]], a, "the witness\'s run record")',
     '            pass'),
    ('R25 witnesses failing the 139 checks still listed', R,
     '    out["witnesses"] = kept\n',
     ''),
    ('R26 coverage not recomputed', R,
     '    coverage(out, report)\n    return out',
     '    return out'),
    ('R27 the record read without its digest', R,
     'return v.strict_json(v.load_hashed(root, f"{attempt}/{name}" if attempt else name, digest, what), what)',
     'return v.strict_json(v.read_inside(root, f"{attempt}/{name}" if attempt else name), what)'),
    ('R28 a definition other than 139 accepted', R,
     '    if a.definition != DEFINITION:',
     '    if False:'),
    ('R29 a (B) class accepted', R,
     '    if a.kind is None and kind != "A":',
     '    if False:'),
    ("R30 the pins' form not checked", R,
     '        if not v.HEX64.fullmatch(getattr(a, opt)):',
     '        if False:'),
    ("R31 the release roster's form not checked", R,
     "    release_rows = v.roster_members(release, a.klass)                # the release roster's form\n",
     '    release_rows = {}\n'),
    ("R32 the release roster's pin not compared", R,
     'release = v.pinned(v.ROSTER, v.ROSTER_SHA, "the release roster")',
     'release = Path(v.ROSTER).read_bytes()'),
    ('R33 a member outside the roster accepted', R,
     'outside = sorted(set(rows) - set(members))',
     'outside = []'),
    ('R34 missing members not reported', R,
     '"missing": sorted(set(members) - set(rows))',
     '"missing": []'),
    ('R35 one run counted by two members', R,
     '            if len(set(names)) > 1:\n',
     '            if False:\n'),
    ('R36 the identity not in the one-run check', R,
     '            shared.setdefault(("product_identity_sha256", m["product_identity_sha256"]), []).append(name)\n',
     '            pass\n'),
    ('R37 the side digest not in the one-run check', R,
     '            for key in ("product_sha256", "side_sha256", "column_sha256"):',
     '            for key in ("product_sha256", "column_sha256"):'),
    ('R38 the column digest not in the one-run check', R,
     '            for key in ("product_sha256", "side_sha256", "column_sha256"):',
     '            for key in ("product_sha256", "side_sha256"):'),
    ('R39 a non-uniform code set accepted', R,
     '    if report["members"] and not report["code_uniform"]:',
     '    if False:'),
    ('R40 --expect-code-sha256 not compared', R,
     '    elif expect_code is not None and report["code_sha256"] != expect_code:',
     '    elif False:'),
    ("R41 --expect-code-sha256's form not checked", R,
     '        if not isinstance(expect_code, dict) or not expect_code or not all(',
     '        if False and not all('),
    ('R42 --repeats without its pin', R,
     '    if (a.repeats is None) != (a.expect_repeats_sha256 is None):',
     '    if False:'),
    ('R43 rejected attempts not checked', R,
     'result["rejected"] = {rel: v.check_rejected(root, rel, kind) for rel in rows[name]["rejected"]}',
     'result["rejected"] = {}'),
    ('R44 the report may be overwritten', R,
     '        if os.path.lexists(a.report):',
     '        if False:'),
    ('R45 a failed report write leaves its file', R,
     '                os.unlink(a.report)\n',
     ''),
    ('R46 the exit code ignores C-REPEAT', R,
     'return 0 if c["pass"] and r["pass"] else 3',
     'return 0 if c["pass"] else 3'),
    ('R47 a failed member passes C-COMPLETE', R,
     '"pass": not report["missing"] and not report["failed"] and "code_error" not in report',
     '"pass": not report["missing"] and "code_error" not in report'),
    ('R48 only the selected rows checked for a saved reference', R,
     'saved = sorted({f"{stem}.npz" for stem in roster_stems(raw)} & release_names(release))',
     'saved = sorted(set(members) & release_names(release))'),
    ('R49 C-PINS: the blob of a second read', R,
     'blob = hashlib.sha1(b"blob %d\\0" % len(raw) + raw).hexdigest()',
     'blob = hashlib.sha1(b"blob %d\\0" % len(path.read_bytes()) + path.read_bytes()).hexdigest()'),
    ('R50 C-PINS: an index entry of another path (a descendant) accepted', R,
     '        if sep and name == rel:',
     '        if sep:'),
    ('R51 C-PINS: a non-regular index entry accepted', R,
     'if mode not in ("100644", "100755") or stage != "0" or sha1 != blob:',
     'if stage != "0" or sha1 != blob:'),
    ("R54 the artifacts' meta not checked", R,
     '                check_artifacts(root, rows[name], a)\n',
     ''),
    ("R55 the side file's meta not checked", R,
     '    for key in ("side", "column"):\n        meta = v.meta_of(',
     '    for key in ("column",):\n        meta = v.meta_of('),
    ("R56 the column's meta not checked", R,
     '    for key in ("side", "column"):\n        meta = v.meta_of(',
     '    for key in ("side",):\n        meta = v.meta_of('),
    ("R57 the artifacts' definition not checked", R,
     '        for field, want in (("definition", a.definition), ("input_manifest_sha256", a.expect_input_manifest_sha256)):',
     '        for field, want in (("input_manifest_sha256", a.expect_input_manifest_sha256),):'),
    ("R58 the artifacts' input pin not checked", R,
     '        for field, want in (("definition", a.definition), ("input_manifest_sha256", a.expect_input_manifest_sha256)):',
     '        for field, want in (("definition", a.definition),):'),
    ('R59 the witness marker read without its digest', R,
     '            done = v.strict_json(v.load_hashed(root, rep["done"], rep["done_sha256"], "the witness\'s done marker"),',
     '            done = v.strict_json(v.read_inside(root, rep["done"]),'),
    ('R60 writers not covered after the 139 post-check', R,
     '    out["missing_writers"] = sorted({str(m["writer"]) for m in free.values()}',
     '    out["missing_writers"] = [] and sorted({str(m["writer"]) for m in free.values()}'),
    ('R61 nodes not covered after the 139 post-check', R,
     '    out["missing_nodes"] = sorted({m["node"] for m in free.values()} - {w["node"] for w in covered})',
     '    out["missing_nodes"] = []'),
    ('R62 the report opened non-exclusively', R,
     '        with open(a.report, "x") as fh:',
     '        with open(a.report, "w") as fh:'),
    ('R63 C-REPEAT before the one-run check', R, R63_BLOCK, R63_MOVED),
    ('R64 C-PINS: an unmerged index entry accepted', R,
     'if mode not in ("100644", "100755") or stage != "0" or sha1 != blob:',
     'if mode not in ("100644", "100755") or sha1 != blob:'),
    ('R65 the witness run record read without its digest', R,
     '            run = record_of(root, rep["attempt"], done["products"]["run.json"], "the witness\'s run record")',
     '            run = v.strict_json(v.read_inside(root, f"{rep[\'attempt\']}/run.json"), "the witness\'s run record")'),
    ('R66 the product digest not in the one-run check', R,
     '            for key in ("product_sha256", "side_sha256", "column_sha256"):',
     '            for key in ("side_sha256", "column_sha256"):'),
    # the (B) path (DIR-GO-MS139-CLASSVERIFY-B-1218: D02 R0-R6; DIR-RULING-MS139-NO-RENAME-1218)
    ('B1 R0: a --kind other than the declaration accepted', R,
     '    if a.kind is not None and a.kind != kind:',
     '    if False:'),
    ('B2 R0: --kind B without its options accepted', R,
     '    if kind == "B" and None in b_opts:',
     '    if False:'),
    ('B3 R0: (B) options on an (A) class accepted', R,
     '    if kind == "A" and b_opts != (None, None):',
     '    if False:'),
    ("B4 the validation pin's form not checked", R,
     '(("expect_validation_sha256",)\n',
     '(()\n'),
    ('B5 R4: the input manifest not parsed (any definition)', R,
     '            entries = common.input_manifest(raw_inputs, a.definition)',
     '            entries = json.loads(raw_inputs)["inputs"]'),
    ("B6 R4: the input manifest's pin not compared", R,
     'v.pinned(a.input_manifest, a.expect_input_manifest_sha256, "the input manifest")',
     'Path(a.input_manifest).read_bytes()'),
    ("B7 R1: another class's or definition's row of a member stem not refused", R,
     '\n                                                and not other_rows_named(raw, n, a.definition, a.klass)))',
     '))'),
    ('B8 R1: a release name of another class only accepted', R,
     'n in members and a.klass in index.get(n, (set(),))[0]',
     'n in members'),
    ('B9 R1: one release name at two digests accepted', R,
     '        if digest != r["sha256"]:\n            raise Refused(f"the release roster names',
     '        if False:\n            raise Refused(f"the release roster names'),
    ('B10 the (A) rule used for a (B) class', R,
     '    members = roster_139(a, release, kind)',
     '    members = roster_139(a, release)'),
    ("B11 a (B) member checked on the (A) path", R,
     '                if kind == "B":\n                    run = b_record(',
     '                if False:\n                    run = b_record('),
    ("B12 a (B) member's record not checked", R,
     '                    check_free_b(run, members[name], a, a._inputs)\n',
     ''),
    ("B13 a (B) witness's record not checked", R,
     '                check_free_b(run, members[w["member"]], a, a._inputs, "the witness\'s run record")\n',
     ''),
    ("B14 a (B) member's artifacts not checked", R,
     '                    check_artifacts_b(root, rows[name], a, release_rows.get(name))\n',
     ''),
    ('B15 R4: the release 135 digest not compared', R,
     '    if row["product_sha256"] == release_digest:',
     '    if False:'),
    ("B16 R4: the product meta's definition not checked", R,
     '    if "definition" in pmeta and pmeta["definition"] != a.definition:',
     '    if False:'),
    ("B17 R3: the side meta's definition not checked", R,
     '\n    for field, want in (("definition", a.definition), ("input_manifest_sha256", a.expect_input_manifest_sha256)):',
     '\n    for field, want in (("input_manifest_sha256", a.expect_input_manifest_sha256),):'),
    ("B18 R3: the side meta's input pin not checked", R,
     '\n    for field, want in (("definition", a.definition), ("input_manifest_sha256", a.expect_input_manifest_sha256)):',
     '\n    for field, want in (("definition", a.definition),):'),
    ("B19 R2: the (B) record's mode not checked", R,
     '    if run.get("mode") != "reference-free":\n        raise Incomplete(f"{what}\'s mode is {run.get(\'mode\')!r}, not \'reference-free\'")\n    entries',
     '    if False:\n        raise Incomplete(f"{what}\'s mode is {run.get(\'mode\')!r}, not \'reference-free\'")\n    entries'),
    ('B20 R2: a side_files entry naming a reference accepted', R,
     'any(isinstance(e, dict) and "reference_sha256" in e for e in entries)',
     'False'),
    ("B21 R3: the (B) record's definition not checked", R,
     '    want = (("definition", roster_row["definition"]),\n            ("class", a.klass),',
     '    want = (("class", a.klass),'),
    ("B22 R3: the (B) record's class not checked", R,
     '            ("class", a.klass),\n',
     ''),
    ("B23 R3: the (B) record's writer not checked", R,
     '            ("writer", roster_row["writer"]),\n            ("roster_sha256"',
     '            ("roster_sha256"'),
    ("B24 R3: the (B) record's roster_sha256 not checked", R,
     '            ("roster_sha256", a.expect_roster_sha256),\n            ("input_manifest_sha256"',
     '            ("input_manifest_sha256"'),
    ("B25 R3: the (B) record's input_manifest_sha256 not checked", R,
     '            ("input_manifest_sha256", a.expect_input_manifest_sha256),\n            ("roster_rows"',
     '            ("roster_rows"'),
    ("B26 R3: the (B) record's roster_rows not checked", R,
     '            ("roster_rows", [roster_row]))',
     ')'),
    ("B27 R3: writer_argv's form not checked", R,
     '    if not isinstance(argv, list) or not all(isinstance(x, str) for x in argv):',
     '    if False:'),
    ('B28 R3: the argv digest not compared with the row', R,
     '    if got != roster_row["task_argv_sha256"]:',
     '    if False:'),
    ('B29 R5: code_guard not checked', R,
     '    if not isinstance(guard, dict) or guard.get("pass") is not True:',
     '    if False:'),
    ("B30 R5: validation not code_guard's", R,
     'val != guard.get("validation") or ',
     ''),
    ('B31 R5: validation not at the pin', R,
     ' or val.get("sha256") != a.expect_validation_sha256:',
     ':'),
    ('B32 R4: a record matching no inputs accepted', R,
     '    if not isinstance(matched, dict) or not matched:',
     '    if not isinstance(matched, dict):'),
    ('B33 R4: inputs outside the manifest accepted', R,
     'for d in matched.values() if d not in inputs)',
     'for d in matched.values() if False)'),
    ('B34 R4: inputs_after not checked', R,
     '    if not isinstance(after, dict) or after.get("pass") is not True:',
     '    if False:'),
    ("B35 the (B) done marker read without its digest", R,
     'done = v.strict_json(v.load_hashed(root, done_rel, done_sha256, f"{what}\'s done marker"), f"{what}\'s done marker")',
     'done = v.strict_json(v.read_inside(root, done_rel), f"{what}\'s done marker")'),
    ("B36 the (B) run record read without its digest", R,
     '    return record_of(root, attempt, products[name], what, name)',
     '    return v.strict_json(v.read_inside(root, f"{attempt}/{name}" if attempt else name), what)'),
    ("B37 a done marker not listing its run record accepted", R,
     'if not isinstance(name, str) or not isinstance(products, dict) or not isinstance(products.get(name), str):',
     'if False:'),
    ('B38 (B) rows sharing the "-" column counted as one run', R,
     '                if row[key] != "-":                   # a (B) member',
     '                if True:                   # a (B) member'),
]


def mirror(root):
    dst = root / "repo"
    (dst / REL).parent.mkdir(parents=True)
    shutil.copytree(HERE, dst / REL, ignore=shutil.ignore_patterns("__pycache__", "mutants-*.txt"))
    shutil.copy(REPO / ".git", dst / ".git") if (REPO / ".git").is_file() else os.symlink(REPO / ".git", dst / ".git")
    os.symlink(REPO / "nd-unfolding", dst / "nd-unfolding")
    return dst / REL


def run(pkg, mutant=True):
    """Both test files; the mutant is killed if either fails. CLASSVER_MUTANT=1 (mutants only, never the baseline)
    skips the 139 suite's source-pin assertion, which any changed byte of ensemble_class_verify.py would trip
    (read 1 of the 139 mode: it credited every V mutant)."""
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    env.pop("CLASSVER_MUTANT", None)                   # never inherited by the baseline (read 2)
    if mutant:
        env["CLASSVER_MUTANT"] = "1"
    ok, info = True, []
    for tests in TESTS:
        t = subprocess.run(["nice", "-n", "19", sys.executable, "-B", str(pkg / tests)],
                           capture_output=True, text=True, timeout=1800, env=env)
        fails = [l.split(" (")[0] for l in t.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
        tail = [l for l in t.stderr.splitlines() if l.startswith(("Ran ", "OK", "FAILED"))]
        ok = ok and t.returncode == 0
        info.append(f"{tests}: " + "; ".join(fails + tail[-2:]))
    return ok, " | ".join(info)


def one(tmp, i, mutant):
    name, rel, old, new = mutant
    pkg = mirror(tmp / f"m{i}")
    try:
        f = pkg / rel
        src = f.read_text()
        if src.count(old) != 1:
            return name, None, f"NOT APPLIED ({src.count(old)} matches)"
        f.write_text(src.replace(old, new))
        return (name, *run(pkg))
    finally:
        shutil.rmtree(tmp / f"m{i}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=HERE / "mutants-class-verify.txt")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--only", nargs="+", help="run only these mutants (their first token, e.g. V19)")
    a = ap.parse_args(argv)
    chosen = [m for m in MUTANTS if not a.only or m[0].split()[0] in a.only]
    if a.only and len(chosen) != len(set(a.only)):
        ap.error(f"--only names {sorted(set(a.only) - {m[0].split()[0] for m in chosen})}, which are not mutants")
    head = subprocess.run(["git", "-C", str(HERE), "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
    st = subprocess.run(["git", "-C", str(HERE), "status", "--porcelain", "--", "."], capture_output=True, text=True,
                        check=True)
    only = f" only={' '.join(a.only)}" if a.only else ""
    lines, survived = [f"HEAD {head.stdout.strip()} package porcelain=[{st.stdout.strip()}]{only}"], 0
    with tempfile.TemporaryDirectory(prefix="classver-mut-") as tmp:
        tmp = Path(tmp)
        ok, info = run(mirror(tmp / "base"), mutant=False)
        lines.append(f"BASELINE {'PASS' if ok else 'FAIL'}  {info}")
        print(lines[-1], flush=True)
        if not ok:
            a.out.write_text("\n".join(lines) + "\n")
            return 2
        with ThreadPoolExecutor(a.jobs) as pool:
            for name, ok, info in pool.map(lambda im: one(tmp, *im), enumerate(chosen)):
                survived += ok is not False
                lines.append(f"{name}: {'NOT APPLIED' if ok is None else 'SURVIVED' if ok else 'killed'}  {info}")
                print(lines[-1], flush=True)
    lines.append(f"mutants={len(chosen)} survived_or_unapplied={survived}")
    a.out.write_text("\n".join(lines) + "\n")
    print(lines[-1])
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
