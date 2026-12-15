"""Mutants of the LL5D data-central M' check, on a COPY: one shared clone (``git clone --shared``) at a committed head,
never the live tree (the pilot part's runner, mutants_pilot_part.py, with two target files).

    python3 -I -B mutants_dc.py --clone DIR --head SHA [--only ID,...] [--baseline-only]

Each mutant edits ens_data_delta.py, make_dc.py or verdict_dc.py in the clone, regenerates the package there (``make_dc.py --write``,
so a changed entrypoint's sha256 reaches the tables and the scripts, and only behaviour can kill it) and runs
test_dc.py. The baseline (no mutant) must pass first. A mutant is KILLED when the tests fail, INVALID when its text
does not occur exactly once or the generator refuses, and SURVIVED when the tests pass. Exit 0 only if every mutant is
killed.

The baseline also refuses (DIR-RULING-POWER-SKIP-20261214, fs4 2026-12-14) when the direct run of test_dc.py runs a
different number of tests than unittest's loader finds, or when the clone's skips (test id and reason) differ from the
live tree's, or when any test skips on the fleet power predicate: a skipped test passes, so such a baseline proves
nothing. --baseline-only stops after the baseline (exit 0 on PASS), so a baseline can be shown without a mutant.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO).as_posix()
E, G, V = "ens_data_delta.py", "make_dc.py", "verdict_dc.py"

#: (id, file, what it breaks, old, new): each old occurs exactly once in its file
MUTANTS = [
    # the code pins (ensemble_data.code_pins wrapped; verify_pins is the real one)
    ("keyset", E, "a sixth code key in the reference accepted", "        if py_keys(code) != want:\n",
     "        if False:\n"),
    ("oldsha", E, "a reference off the delta's old sha accepted", '            if pins[path] != r["old_sha256"]:\n',
     "            if False:\n"),
    ("symlink", E, "a symlinked delta file accepted", "            if path.is_symlink() or not path.is_file():\n",
     "            if not path.exists():\n"),
    ("dropdelta", E, "a delta file's pin dropped (its deploy bytes unchecked)", '            pins[path] = r["new_sha256"]\n',
     '            del pins[path]\n'),
    ("dropunch", E, "the unchanged files' pins dropped (their deploy bytes unchecked)",
     '                              f"{r[\'old_sha256\']}")\n        return pins\n',
     '                              f"{r[\'old_sha256\']}")\n            pins.pop(path)\n        return pins\n'),
    ("repin", E, "the delta files left at their old pins", '            pins[path] = r["new_sha256"]\n',
     "            pins[path] = pins[path]\n"),
    ("unchanged", E, "an unchanged file off the table accepted",
     '            if pins.get(path) != r["old_sha256"]:\n                raise ed.Stop(f"C-DELTA: the reference records',
     '            if False:\n                raise ed.Stop(f"C-DELTA: the reference records'),
    ("tablesha", E, "a code-delta table of other bytes accepted",
     "    if hashlib.sha256(raw).hexdigest() != expect_sha256:\n", "    if False:\n"),
    ("equalrow", E, "a delta row with equal shas accepted", '                or r["old_sha256"] == r["new_sha256"]:\n',
     "                or False:\n"),
    # the normalization (fixval_core._meta_code_normalized wrapped; ensemble_data.check_binding is the real one)
    ("nkeys", E, "the key sets not compared",
     "    same_keys = isinstance(rc, dict) and isinstance(sc, dict) and set(rc) == set(sc)\n",
     "    same_keys = True\n"),
    ("nold", E, "a reference not at the old shas accepted",
     '    old_ok = isinstance(sc, dict) and all(sc.get(Path(r["path"]).name) == r["old_sha256"] for r in delta["files"])\n',
     "    old_ok = True\n"),
    ("nignored", E, "a failed normalization ignored by C-BIND",
     '        result["pass"] = bool(result["pass"] and norm["pass"])\n', '        result["pass"] = bool(result["pass"])\n'),
    ("nskip", E, "no normalization: the raw remade product to C-BIND",
     '        normalized = {**remade, "meta": ed.meta_array(rmeta)}\n', "        normalized = remade\n"),
    ("nwide", E, "the unchanged files normalized too",
     '        norm = fv._meta_code_normalized(rmeta, smeta, {"files": {Path(r["path"]).name: r["new_sha256"]\n'
     '                                                                 for r in delta["files"]}})\n',
     '        norm = fv._meta_code_normalized(rmeta, smeta, {"files": {Path(r["path"]).name: r["new_sha256"]\n'
     '                                                                 for r in [*delta["files"], *delta["unchanged"]]}})\n'),
    # the verdict
    ("iwithmeta", E, "line (i) computed with the meta",
     '    return ec.product_identity_sha256({k: v for k, v in arrays.items() if k != "meta"})\n',
     "    return ec.product_identity_sha256(arrays)\n"),
    ("iipass", E, "line (ii) always passes", '"pass": ii_have == expect_identity},', '"pass": True},'),
    ("ionly", E, "PASS on line (ii) alone",
     '    out["pass"] = bool(out["i_arrays_identity"]["pass"] and out["ii_normalized_identity"]["pass"]\n',
     '    out["pass"] = bool(out["ii_normalized_identity"]["pass"]\n'),
    ("vnorm", E, "the verdict ignores a failed normalization (a key off its M' sha)",
     '\n                       and (state.get("normalization") or {}).get("pass"))\n', ')\n'),
    ("stopdigests", E, "the C-BIND result (STOP.json) loses the three digests",
     '        result["code_delta_verdict"] = state["verdict"]\n', ''),
    ("final", E, "the final line PASS whatever the record says",
     '    ok = verdict == "PASS" and rc == 0 and bool(v.get("pass"))\n', '    ok = True\n'),
    ("keepverdict", E, "a failing C-DELTA-VERDICT left PASS", '        if not v["pass"]:\n            verdict = "FAIL"\n',
     '        if False:\n            verdict = "FAIL"\n'),
    ("rawcheck", E, "a raw identity other than the record's accepted",
     '        if v["pass"] and raw != record.get("product_identity_sha256"):\n', "        if False:\n"),
    # the entry
    ("modegate", E, "the entrypoint's mode gate removed (read 2 finding 15: ensemble_data's parser alone)",
     '    if inner.reference is None or inner.reference_free or inner.make_table:\n', '    if False:\n'),
    ("pinsha", E, "an --expect-code-delta-sha256 other than the pinned TABLE_SHA256 accepted",
     '        if a.expect_code_delta_sha256 != TABLE_SHA256:\n', '        if False:\n'),
    ("literal", E, "the HEAD check reads the first literal --producer-repo, not ensemble_data's value",
     '        prod = inner.producer_repo\n', '        prod = Path(rest[rest.index("--producer-repo") + 1])\n'),
    ("nrows", E, "a table of other than five delta rows accepted", '    if len(files) != N_DELTA:\n', '    if False:\n'),
    ("identbind", E, "an --expect-identity other than the table's RS4 identity accepted",
     '        if a.expect_identity != delta["rs4"]["product_identity_sha256"]:\n', '        if False:\n'),
    ("tablepath", E, "a table outside this package accepted", '        if a.code_delta.resolve() != TABLE.resolve():\n',
     '        if False:\n'),
    ("fence", E, "the producer path not vetted before git",
     '    ed.check_paths([repo], protected)\n', ''),
    ("dotgit", E, "a producer path whose .git is a directory or a symlink accepted",
     '    if dotgit.is_symlink() or not dotgit.is_file():\n', '    if not dotgit.exists():\n'),
    ("layout", E, "a git directory outside the wrapper's worktrees accepted",
     '    if gitdir.is_symlink() or not gitdir.is_dir() or gitdir.resolve().parent != wrapper_git.resolve() / "worktrees":\n',
     '    if gitdir.is_symlink() or not gitdir.is_dir():\n'),
    ("commondir", E, "a commondir outside the deploy wrapper accepted",
     '    if link_target(gitdir / "commondir", "", protected).resolve() != wrapper_git.resolve():\n', '    if False:\n'),
    ("backlink", E, "a copied .git file in another directory accepted (no gitdir backlink check)",
     '    if link_target(gitdir / "gitdir", "", protected).resolve() != dotgit.resolve():\n', '    if False:\n'),
    ("refbind", E, "a reference or roster other than RS4's accepted",
     '        if inner.expect_reference_sha256 != rs4["reference_sha256"] or inner.expect_roster_sha256 != rs4["roster_sha256"]:\n',
     '        if False:\n'),
    ("hardlink", E, "a hard-linked metadata file read", '    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:\n',
     '    if not stat.S_ISREG(st.st_mode):\n'),
    ("targetfence", E, "a link target spelled inside the fence resolved",
     '    ed.check_paths([target], protected)   # as spelled', '    pass   # as spelled'),
    ("linkfile", E, "a symlinked metadata file followed (stat, not lstat)", '        st = os.lstat(path)\n',
     '        st = os.stat(path)\n'),
    ("headref", E, "a symbolic HEAD accepted as a commit (the helper's contract)",
     '    m = re.fullmatch(r"([0-9a-f]{40})\\n?", metadata_text(gitdir / "HEAD", protected))\n',
     '    m = re.fullmatch(r"(.+)\\n?", metadata_text(gitdir / "HEAD", protected))\n'),
    ("capture", E, "C-BIND's capture replaced by the normalized file's arrays",
     '        result = ORIGINAL["check_binding"](writer, normalized, saved, captured, relocation, lateral=lateral)\n',
     '        result = ORIGINAL["check_binding"](writer, normalized, saved, normalized["xsec_flat"].reshape('
     'tuple(normalized["shape"])), relocation, lateral=lateral)\n'),
    ("head", E, "a producer not at M' accepted", '        if head != delta["new_commit"]:\n', "        if False:\n"),
    ("install", E, "check_binding not replaced", "    ed.check_binding = make_check_binding(delta, state, expect_identity)\n",
     "    pass\n"),
    # the generator: the row, the roots checker, the scripts
    ("argv", G, "the row's ensemble_data argv loses a token", '             "--", *row["cmd"][1:]],\n',
     '             "--", *row["cmd"][2:]],\n'),
    ("prodold", G, "the row stays at the old producer", '        producer_commit=delta["new_commit"],\n',
     '        producer_commit=delta["old_commit"],\n'),
    ("codeold", G, "the row's code_sha256 at the old producer",
     '        code_sha256={k: sha(git_show(delta["new_commit"], k)) for k in keys},\n',
     '        code_sha256={k: sha(git_show(delta["old_commit"], k)) for k in keys},\n'),
    ("inputs", G, "the entrypoint not bound in inputs_sha256",
     '        inputs_sha256={**row["inputs_sha256"], entry: sha((HERE / ENTRY).read_bytes()),\n',
     '        inputs_sha256={**row["inputs_sha256"],\n'),
    ("ident", G, "the expected identity is not RS4's",
     '"--expect-identity", delta["rs4"]["product_identity_sha256"],', '"--expect-identity", delta_sha,'),
    ("sep", G, "the roots checker accepts two separators", "'    if cmd.count(\"--\") != 1:\\n'",
     "'    if cmd.count(\"--\") < 1:\\n'"),
    ("sumsck", G, "login: the regenerated table not checked",
     "'(cd \"$PW/tables/dc\" && sha256sum -c \"$W/$HDC/tables/SHA256SUMS\")", "'(cd \"$PW/tables/dc\" && true \"$W/$HDC/tables/SHA256SUMS\")"),
    ("specck", G, "sbatch: the table specs not checked", "        ('for s in \"$CT\" \"$EP\" \"$@\"; do', 'for s in \"$@\"; do', 1),\n",
     "        ('for s in \"$CT\" \"$EP\" \"$@\"; do [[ $s == \"$PW\"/tables/* && ${s##*:} =~ ^[0-9a-f]{64}$ ]] || "
     "stop \"$s is not <PW>/tables/...:<sha256>\"; done', 'for s in \"$@\"; do true; done', 1),\n"),
    ("tl", G, "the job's TL moved", 'TL = "00:45:00"', 'TL = "01:45:00"'),
    ("fixval", G, "fixval/*.py not bound", '("nd-unfolding/ensemble", "nd-unfolding/ensemble/fixval")',
     '("nd-unfolding/ensemble",)'),
    ("queue", G, "the queue gate on enspilot only", "QUEUE_AWK = f\"awk 'index($2, \\\"{JOB}\\\") == 1 || ",
     "QUEUE_AWK = f\"awk 'index($2, \\\"enspilot\\\") == 1 || "),
    ("queuepilot", G, "the queue gate drops a pilot's jobs", " || index($2, \\\"enspilot\\\") == 1'\"\n", "'\"\n"),
    ("tableprod", G, "login: the table step's producer not listed",
     "                'c |= {x[\"table\"][\"producer_commit\"] for x in d if x.get(\"table\")}\\n')", "                '')"),
    ("tpfn", G, "L7's expected set drops the table producer",
     '    return {a["producer_commit"] for a in attempts if not a.get("deferred")} | {spec["producer_commit"]}\n',
     '    return {a["producer_commit"] for a in attempts if not a.get("deferred")}\n'),
    ("queuefail", G, "login: a failing queue filter read as an empty queue",
     ' || stop \\"the queue filter failed\\"\\n"', '\\n"'),
    ("rtcheck", G, "L2 does not check RT", '        if rt != ["--tables", f"{tf[0]}:{sha(Path(tf[0]).read_bytes())}"]:\n',
     '        if False:\n'),
    ("frozen", G, "ensemble_data/ensemble_common not checked against RS4's digests",
     '        if sha(read(f"nd-unfolding/ensemble/{name}")) != digest:\n', '        if False:\n'),
    ("frozenentry", G, "the entrypoint's TABLE_SHA256 not checked against the generated table",
     '        if found != [entry[1]]:\n', '        if False:\n'),
    ("rs4pin", G, "an edited RS4 fetch accepted", '    if sha(raw_all) != RS4_SHA256:\n', '    if False:\n'),
    ("wrapkeys", G, "a frozen wrapper map naming one file accepted",
     ' or sorted(frozen[0]) != ["ensemble_common.py", "ensemble_data.py"]:\n', ':\n'),
    ("callsites", G, "L2 does not check the RT/TABLES lines", '        if (named != RT_TABLES_LINES\n',
     '        if (False\n'),
    ("cvfail", G, "login: a failing cov2d filter read as no cov2d job",
     ' || stop \\"the cov2d filter failed\\"\\n"\n', '\\n"\n'),
    ("tailframe", G, "fetch: tails not framed by their byte count", '        (TAIL_OLD, TAIL_NEW, 1),\n', ''),
    ("gate7", G, "L7 not enforced", "        if set(listed) != need or len(listed) != len(need):\n", "        if False:\n"),
    ("gatesrun", G, "--check does not run the login gates", "                for line in login_gates(out):\n",
     "                for line in []:\n"),
    ("preflight", G, "the preflight still run_pilot_part's",
     "         '(cd \"$PW\" && \"$PYL\" -I -B \"$W/$HC/run_pilot_c.py\" --pass preflight",
     "         '(cd \"$PW\" && \"$PYL\" -I -B \"$W/$HPP/run_pilot_part.py\" --pass preflight"),
    # the verdict reader of the fetch OUT
    ("vii", V, "(ii) not compared with RS4's identity", 'ii.get("pass") is True and ii.get("remade") == rs4\n',
     'ii.get("pass") is True\n'),
    ("vall", V, "PASS whatever the rows", "    return all(ok for _, ok, _ in rows), rows\n", "    return True, rows\n"),
    ("vsums", V, "SHA256SUMS not compared with the done products", " and sums == prods)", ")"),
    ("vtable", V, "another table accepted", 'cd.get("table_sha256") == table_sha and ', ''),
    ("vnormrow", V, "the normalization row ignores the record's pass",
     '            norm.get("pass") is True and set(nfiles) == set(want_norm)\n', '            set(nfiles) == set(want_norm)\n'),
    ("vnpzman", V, "the npz not compared with the fetch-time MANIFEST",
     'if man.get(f"{rel0}/{rel}", ("-",))[0] != d or logs.get(f"{base}/{rel}") != d}',
     'if logs.get(f"{base}/{rel}") != d}'),
    ("vnpzlog", V, "the npz not compared with the job log",
     'if man.get(f"{rel0}/{rel}", ("-",))[0] != d or logs.get(f"{base}/{rel}") != d}',
     'if man.get(f"{rel0}/{rel}", ("-",))[0] != d}'),
    ("vrep", V, "C-REPEAT's pass not read", 'rep.get("pass") is True and dc.get("pass") is True and ', ''),
    ("vrepjobs", V, "C-REPEAT's jobs not the records'", 'dc.get("jobs") == jobs and ', ''),
    ("vids", V, "main and repeat identities not compared", 'ids["main"] == ids["repeat"] and hexok(*ids["main"])',
     'hexok(*ids["main"])'),
    ("vraw", V, "the raw identity not tied to the record",
     'hexok(iii.get("remade")) and iii.get("remade") == run.get("product_identity_sha256")\n',
     'hexok(iii.get("remade"))\n'),
    ("vfinal", V, "any one DELTA-VERDICT line accepted", 'final == [want]', 'len(final) == 1'),
    ("vhdr", V, "a block not checked against its header's sha256",
     '            if len(body) != n or (m and hashlib.sha256(body).hexdigest() != m[2].decode()):\n',
     '            if len(body) != n:\n'),
    ("vtailframe", V, "framed tails not read (their text scanned as framing)",
     '        m, t = HEAD.match(line), TAILH.match(line) if framed_tails else None\n', '        m, t = HEAD.match(line), None\n'),
    ("vspace", V, "a file name with a space not framed", r'HEAD = re.compile(rb"^== FILE (.+) sha256=',
     r'HEAD = re.compile(rb"^== FILE (\S+) sha256='),
    ("vpartial", V, "a partial submit accepted", ' or "none recorded" in l]', ']'),
    ("vinv", V, "the data central's inventory not compared with the MANIFEST",
     '            inv == sorted(["run.json", "ensemble_data.done", "SHA256SUMS", *NPZ]), ', '            True, '),
    ("vjobs", V, "the job ids not tied to the fetch's job lines and logs",
     'top_jobs.get(pas) == jid == [str(run.get("slurm_job"))] and ', ''),
    ("vnodes", V, "an empty node accepted", '        and all(isinstance(n, str) and n for n in nodes),', ','),
    ("vnormflags", V, "the normalization's own flags not read",
     '            and all(norm.get(f) is True for f in ("key_sets_equal", "reference_holds_old", "all_delta_keys"))\n', ''),
    ("vnormdig", V, "the normalization's reference and remade digests not compared with the table",
     ' and r.get("remade") == want_norm[k] and r.get("reference") == want_old[k]\n', '\n'),
    ("vsumsdup", V, "a duplicate SHA256SUMS row accepted", '            if not sm or sm[2] in sums:\n', '            if not sm:\n'),
    ("vcrepman", V, "c-repeat.json not compared with its MANIFEST row",
     'man.get("repeat/c-repeat.json") == (hashlib.sha256(rep_raw).hexdigest(), len(rep_raw))\n        and ', ''),
    ("vcrepbit", V, "c-repeat's bitwise pairs not the members' published digests",
     '        and dc.get("bitwise") == want_bit and ', '        and '),
    ("vcrepsteps", V, "c-repeat's steps not read", ' and dc.get("steps") == [[0, "PASS"], [0, "PASS"]]', ''),
    ("vpin", V, "a table other than the entrypoint's pin accepted",
     '    if expect_table_sha is not None and table_sha != expect_table_sha:\n', '    if False:\n'),
    ("vsacct", V, "sacct's state and exit code not read",
     '            len(acct) == 1 and acct[0][1:4] == [f"{job}_{pas}", "COMPLETED", "0:0"]\n            and ', '            '),
    ("vrcline", V, "the job log's run_pilot_c rc not read",
     '\n            and re.findall(rb"^run_pilot_c rc=(\\S+)$", log, re.M) == [b"0"], ', ', '),
    ("vreclog", V, "the records not compared with the job log's lines",
     '\n                and logs.get(f"{base}/{f}") == hashlib.sha256(b).hexdigest() for f, b in recs.items())',
     ' for f, b in recs.items())'),
    ("vframed", V, "a framed record outside the three accepted", '\n            and framed == sorted(recs), ', ', '),
    ("vcbind", V, "C-BIND's own pass and capture flags not read",
     '            cb.get("pass") is True and cb.get("captured_equals_remade") is True\n', '            True\n'),
    ("vrefrun", V, "the record's reference and roster not RS4's",
     '            and run.get("reference_sha256") == table["rs4"].get("reference_sha256")\n', '\n'),
    ("vcreplog", V, "c-repeat.json not compared with the repeat job log's line",
     '        and job_log_hashes(files, pw, job, "repeat").get(f"{pw}/repeat/c-repeat.json") == hashlib.sha256(rep_raw).hexdigest()\n',
     ''),
    ("vmetaeq", V, "c-repeat's meta equality not read", '\n        and unfold.get("meta_equal_minus_per_run") is True', ''),
    ("vrecs", V, "the record blocks not compared with their MANIFEST rows",
     '            all(man.get(f"{rel0}/{f}") == (hashlib.sha256(b).hexdigest(), len(b))\n', '            all(True\n'),
    ("vexit", V, "exit 0 on FAIL", "    return 0 if ok else 1\n", "    return 0\n"),
    ("acpower", G, "connect: battery power accepted",
     '''POWER_NEW = """case "$batt" in "Now drawing from 'AC Power'"*) power=AC ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac''',
     '''POWER_NEW = """case "$batt" in "Now drawing from 'AC Power'"*|"Now drawing from 'Battery Power'"*) power=AC ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac'''),
    ("certpipe", G, "connect: certleft pipes ssh-keygen (its rc no longer gates)",
     '''  out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null) || { echo -1; return; }''',
     '''  out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null | cat) || { echo -1; return; }'''),
    ("certonce", G, "connect: certleft takes a second Valid: line",
     '''  [[ "${out#*Valid:}" != "$out" && "${out#*Valid:*Valid:}" == "$out" ]] || { echo -1; return; }''',
     '''  [[ "${out#*Valid:}" != "$out" ]] || { echo -1; return; }'''),
    ("certfrom", G, "connect: certleft takes any from field (pre-C10)",
     "Valid: from [0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2} to (", "Valid: from [^[:space:]]+ to ("),
    ("sqall", G, "login: squeue without --all (a hidden partition's job unseen)",
     "SQ_NEW = \"sq=$(squeue --all --me -h", "SQ_NEW = \"sq=$(squeue --me -h"),
    ("connectchk", G, "connect: the generator check is the pilot part's",
     "         '  gc=$(\"$PYC\" -I -B \"$HERE/make_dc.py\" --check 2>&1); rc=$?\\n', 1),",
     "         '  gc=$(\"$PYC\" -I -B \"$HERE/make_pilot_part.py\" --check 2>&1); rc=$?\\n', 1),"),
]


def sh(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, **kw)


def failed_tests(out):
    return sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", out, re.M)))


def run_tests(pkg, env, out=None):
    t = time.monotonic()
    r = sh(["nice", "-n", "19", sys.executable, "-B", "test_dc.py"], pkg, env=env)
    if out is not None:
        out.append(r.stdout + r.stderr)
    return r.returncode, failed_tests(r.stdout + r.stderr), round(time.monotonic() - t, 1)


POWER_SKIP = "power predicate refuses"
CENSUS_CODE = """
import json, os, sys, unittest
sys.path.insert(0, sys.argv[1])
import test_dc as t
def flat(x):
    return [x] if isinstance(x, unittest.TestCase) else [c for y in x for c in flat(y)]
suite = unittest.defaultTestLoader.loadTestsFromModule(t)
n = len(flat(suite))
with open(os.devnull, "w") as dn:
    sys.stdout = dn
    r = unittest.TextTestRunner(stream=dn, verbosity=0).run(suite)
    sys.stdout = sys.__stdout__
print(json.dumps({"loader": n, "skipped": sorted([c.id(), str(m)] for c, m in r.skipped), "ok": r.wasSuccessful()}))
"""


def census(pkg, env):
    """{"loader": N, "skipped": {(test id, reason)}} for test_dc.py in pkg, or None if it failed."""
    r = sh(["nice", "-n", "19", sys.executable, "-I", "-B", "-c", CENSUS_CODE, str(pkg)], pkg, env=env)
    try:
        d = json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return None
    if r.returncode or not d["ok"]:
        return None
    return {"loader": d["loader"], "skipped": {tuple(x) for x in d["skipped"]}}


def baseline_gate(direct_out, copy, live):
    """None when the baseline is a real one; else why it is BAD."""
    if copy is None or live is None:
        return f"the census failed (clone {copy is not None}, live {live is not None})"
    ran = re.findall(r"(?m)^Ran (\d+) tests? in ", direct_out)
    if len(ran) != 1 or int(ran[0]) != copy["loader"]:
        return f"the direct run ran {ran} tests, the loader finds {copy['loader']}"
    power = sorted(t for t, m in copy["skipped"] | live["skipped"] if POWER_SKIP in m)
    if power:
        return f"{len(power)} test(s) skip on the power predicate: {power[:3]}"
    if copy["skipped"] != live["skipped"]:
        return (f"the clone's skips differ from the live tree's: extra {sorted(copy['skipped'] - live['skipped'])[:3]}, "
                f"missing {sorted(live['skipped'] - copy['skipped'])[:3]}")
    return None


def reset(clone, head):
    for cmd in (["git", "checkout", "-q", "-f", "--detach", head], ["git", "clean", "-q", "-fdx", "--", REL]):
        r = sh(cmd, clone)
        if r.returncode:
            raise SystemExit(f"REFUSED: {' '.join(cmd)}: {r.stderr.strip()}")


_ids = [m[0] for m in MUTANTS]
assert len(_ids) == len(set(_ids)), sorted({i for i in _ids if _ids.count(i) > 1})


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--clone", type=Path, required=True)
    ap.add_argument("--head", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--baseline-only", action="store_true")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", a.head):
        raise SystemExit("REFUSED: --head is not a 40-hex commit")
    clone = a.clone.resolve()
    if clone == REPO or REPO in clone.parents or clone in REPO.parents:
        raise SystemExit("REFUSED: the clone must be outside the live tree")
    if not clone.exists():
        r = sh(["git", "clone", "-q", "--shared", "--no-checkout", str(REPO), str(clone)], REPO.parent)
        if r.returncode:
            raise SystemExit(f"REFUSED: clone: {r.stderr.strip()}")
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "PYTHONDONTWRITEBYTECODE": "1"}
    pkg = clone / REL
    only = {x for x in a.only.split(",") if x}
    unknown = only - set(_ids)
    if unknown:
        raise SystemExit(f"REFUSED: unknown mutant ids {sorted(unknown)}")
    reset(clone, a.head)
    out = []
    rc, failed, secs = run_tests(pkg, env, out)
    print(f"baseline head={a.head} rc={rc} failed={failed} seconds={secs}", flush=True)
    if rc != 0:
        print("BASELINE FAILED: no mutant is run")
        return 2
    live, copy = census(HERE, env), census(pkg, env)
    print(f"baseline census: clone {None if copy is None else (copy['loader'], sorted(copy['skipped']))}, "
          f"live {None if live is None else (live['loader'], sorted(live['skipped']))}", flush=True)
    bad = baseline_gate(out[0], copy, live)
    if bad:
        print(f"BASELINE BAD: {bad}: no mutant is run")
        return 2
    print("BASELINE PASS", flush=True)
    if a.baseline_only:
        reset(clone, a.head)
        return 0
    killed = survived = invalid = 0
    for mid, target, what, old, new in MUTANTS:
        if only and mid not in only:
            continue
        reset(clone, a.head)
        f = pkg / target
        src = f.read_text()
        if src.count(old) != 1:
            print(f"{mid}\tINVALID\tits text occurs {src.count(old)} times in {target}\t{what}", flush=True)
            invalid += 1
            continue
        f.write_text(src.replace(old, new))
        w = sh([sys.executable, "-I", "-B", G, "--write"], pkg, env=env)
        if w.returncode:
            print(f"{mid}\tINVALID\tthe generator refused (rc {w.returncode}): {w.stderr.strip()[-200:]}\t{what}",
                  flush=True)
            invalid += 1
            continue
        rc, failed, secs = run_tests(pkg, env)
        verdict = "KILLED" if rc else "SURVIVED"
        killed += rc != 0
        survived += rc == 0
        print(f"{mid}\t{verdict}\trc={rc} by={','.join(failed) or '-'} seconds={secs}\t{target}: {what}", flush=True)
    reset(clone, a.head)
    print(f"mutants: {killed} killed, {survived} survived, {invalid} invalid, of {killed + survived + invalid}")
    return 0 if survived == 0 and invalid == 0 else 3


if __name__ == "__main__":
    sys.exit(main())
