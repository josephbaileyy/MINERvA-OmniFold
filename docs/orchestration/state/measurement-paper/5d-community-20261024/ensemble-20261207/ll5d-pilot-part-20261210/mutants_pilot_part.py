"""Mutants of the LL5D pilot part, on a COPY: one shared clone (``git clone --shared``) at a committed head, never
the live tree.

    python3 -I -B mutants_pilot_part.py --clone DIR --head SHA [--only ID,...]

Each mutant edits make_pilot_part.py (a change-class block or a table rule), regenerates the package in the clone
(``--write``) and runs test_pilot_part.py there. Mutating the generated files directly would only test the byte checks,
so the mutants live in the generator and reach the driver, the tables and the scripts through it. The baseline (no
mutant) must pass first. A mutant is KILLED when the tests fail. It is INVALID when the generator itself refuses, and
SURVIVED when the tests pass.
"""
import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO).as_posix()
GEN = "make_pilot_part.py"

#: (id, what it breaks, old, new): each old occurs exactly once in make_pilot_part.py
MUTANTS = [
    ("which", "S4: gates() called with which=main", 'which="debug", set="rerun"', 'which="main", set="rerun"'),
    ("set", "S4: gates() on set new", 'which="debug", set="rerun"', 'which="debug", set="new"'),
    ("cmd", "S4: the cmd check skipped", 'if x["cmd"] != want or x.get("repeat")', 'if False and x.get("repeat")'),
    ("rehash", "S4: an endpoint's re-hash ignored", 'if got != r["sha256"]:\n            raise Refused(f"endpoint',
     'if False:\n            raise Refused(f"endpoint'),
    ("link", "S4: a linked endpoint accepted", "        if p.is_symlink() or not p.is_file():\n            raise Refused(f\"endpoint",
     "        if not p.exists():\n            raise Refused(f\"endpoint"),
    ("fence", "S4: the endpoint fence check skipped", 'if not os.path.isabs(r["path"]) or fenced(r["path"], roots):',
     'if not os.path.isabs(r["path"]):'),
    ("count", "S4: a short endpoint list accepted",
     '            or len({r["path"] for r in rows}) != N_ENDPOINTS:\n        raise Refused(f"the endpoint manifest lists',
     '            or len({r["path"] for r in rows}) != N_ENDPOINTS:\n        pass  # (f"the endpoint manifest lists'),
    ("checks", "S5: member checks never run", "            if att.get(\"writer\") == rll.WRITER:\n                row[\"checks\"]",
     "            if False:\n                row[\"checks\"]"),
    ("stop", "S5: a failed member check left PASS",
     'if row["verdict"] == "PASS" and not row["checks"]["pass"]:\n                    row["verdict"] = "STOP"',
     'if row["verdict"] == "PASS" and not row["checks"]["pass"]:\n                    pass'),
    ("raise", "S5: a member check that raises counts as a pass", 'return {"pass": False, "error": f"{type(exc).__name__}: {exc}"}',
     'return {"pass": True, "error": f"{type(exc).__name__}: {exc}"}'),
    ("sealed", "S3: --sealed under --root accepted", 'ap.error("--sealed must be absolute and outside --root and --main-root',
     'print("--sealed must be absolute and outside --root and --main-root'),
    ("member", "tables: member 8 written as a string", 'picks = [(8, declared_member(8))', 'picks = [("8", declared_member(8))'),
    ("pairs", "tables: the central's pair moved", "[('\"--pairs=1:101\"', '\"--pairs=-:-\"', 1)], \"m1-float32/argv.json\")",
     "[('\"--pairs=1:101\"', '\"--pairs=1:-\"', 1)], \"m1-float32/argv.json\")"),
    ("mkseal", "login: the sealed directory not reserved", "'mkdir -m 0700 \"$SEALED\" || stop \"could not reserve $SEALED (exists?)\"\\n'",
     "''"),
    ("sumsck", "login: the pilot part's tables not checked", "'(cd \"$PW/tables/part\" && sha256sum -c \"$W/$HPP/tables/SHA256SUMS\")",
     "'(cd \"$PW/tables/part\" && true \"$W/$HPP/tables/SHA256SUMS\")"),
    ("specck", "sbatch: the table specs not checked", "|| stop \"$s is not <PW>/tables/...:<sha256>\"; done\\n'",
     "|| true; done\\n'"),
    ("xargs", "sbatch: the driver's options dropped", "('--roster \"$ROSTER\" \"${T[@]}\"\\n', '--roster \"$ROSTER\" \"${T[@]}\" \"${X[@]}\"\\n', 2)",
     "('--roster \"$ROSTER\" \"${T[@]}\"\\nfi', '--roster \"$ROSTER\" \"${T[@]}\"\\nfi', 1)"),
    # S7 (C-LAT and C-SURR): each through the fixture with the real bound modules, or the record/bound tests
    ("s7lat", "S7: C-LAT never run", '        c_lat[b] = lat.check_lat(b, du[b], UE, FE, ins["U16"], ins["delta16"][b])\n',
     '        c_lat[b] = {"band": b, "max_rel": 0.0, "rtol": 1e-12, "vanished": False, "pass": True}\n'),
    ("s7rtol", "S7: C-SURR's bound widened", "SURR_RTOL = 1e-12\n", "SURR_RTOL = 1e-6\n"),
    ("s7ref", "S7: the reference takes the endpoint-ordered Δ_b, not rm[\"deltas\"]",
     'reference = fs.surrogate(X_raw, [draw], rm_deltas, ins["s1"]["f"], X_T)',
     'reference = fs.surrogate(X_raw, [draw], ins["delta16"], ins["s1"]["f"], X_T)'),
    ("s7f", "S7: f^∪ swapped for x_T^∪", "x_T_u.ravel(), f_u.ravel(),", "x_T_u.ravel(), x_T_u.ravel(),"),
    ("s7seal", "S7: the arrays written beside the toy (a fetched root)", 'open(sealed / "c_surr.npz", "xb")',
     'open(toy.parent / "c_surr.npz", "xb")'),
    ("s7argmin", "S7: the mirror's pivot is the argmin", "k = int(np.argmax(np.diag(B)))", "k = int(np.argmin(np.diag(B)))"),
    ("s7sign", "S7: the mirror's endpoint order swapped (deltas negated)", "deltas[b] = 2 * v\n", "deltas[b] = -2 * v\n"),
    ("s7stop", "S7: a failed check is not a STOP", '"stop": not (ok and all(r["pass"] for r in c_lat.values())),',
     '"stop": False,'),
    ("s7catch", "S7: a SystemExit refusal escapes the step", "except (Exception, SystemExit) as exc:", "except Exception as exc:"),
    ("s7tar", "s7_refs: the tar's size and md5 not compared", '    if (size, h.hexdigest()) != (ref["tar_bytes"], ref["tar_md5"]):\n',
     "    if False:\n"),
    ("s7tarcall", "s7_refs: check_tar never called", "'                check_tar(tars[ref[\"hpss_tar\"]], ref)\\n'", "''"),
    ("s7fence", "S7: S1's staged file not fenced",
     "    if fenced(p, roots) or fenced(os.path.realpath(p), [*roots, *(os.path.realpath(x) for x in roots)]):\n",
     "    if False:\n"),
    ("s7origin", "S7: a module loaded from elsewhere accepted",
     '        if Path(m.__file__).resolve().parent not in (nd, nd / "ensemble"):\n', "        if False:\n"),
    ("s7pin", "S7: the bound sha256 not compared",
     '        if got != want:\n            raise Refused(f"S7: {n}.py is {got}, not the bound {want}")',
     '        if False:\n            raise Refused(f"S7: {n}.py is {got}, not the bound {want}")'),
    ("s7s1sha", "S7: S1's digest not compared", "    if got != want:\n        raise Refused(f\"S7: {p} is {got}, not S1's {want}\")",
     "    if False:\n        raise Refused(f\"S7: {p} is {got}, not S1's {want}\")"),
    ("s7skip", "S7: run after a failed attempt",
     '        if sorted(rows) != sorted(x["attempt"] for x in attempts) or not all(\n', "        if False and all(\n"),
    ("s7reread", "S7: an endpoint's re-read hash ignored", '        if got != r["sha256"]:\n            raise Refused(f"S7: endpoint',
     '        if False:\n            raise Refused(f"S7: endpoint'),
    ("s7call", "S7: called in every pass",
     '        if a.which == "main":\n            record["c_surr"] = c_surr_step(a, wrapper, attempts, root, record, fence)\n',
     '        if True:\n            record["c_surr"] = c_surr_step(a, wrapper, attempts, root, record, fence)\n'),
    ("s7rows", "S7: a missing roster row ignored", '        if sorted(rows) != sorted(x["attempt"] for x in attempts) or not all(\n',
     "        if not all(\n"),
    ("s7rc", "S7: a row's nonzero rc ignored", 'r.get("rc") == 0 and r.get("verdict") == "PASS" for r in rows.values()',
     'r.get("verdict") == "PASS" for r in rows.values()'),
    ("dataref", "the data central's {REF} not an ensemble_data root",
     '"--input-root", "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-flux", "--input-root", "{REF}"\', 1)',
     '"--input-root", "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-flux"\', 1)'),
    ('fetchpwlink', 'the fetch: a linked PW read through (read 5)',
     '[ -L "$PW" ] && { echo "STOP $PW is a link: nothing under it is read"; exit 2; }\n',
     ''),
    ('fetchjobid', 'the fetch: a job id read from a link, a second name or a non-file (reads 5-6)',
     '  one "$j" || { fail "$k.jobid',
     '  true || { fail "$k.jobid'),
    ('fetchjobnum', 'the fetch: a job id that is not one id passed on (read 6)',
     '  [[ $id =~ ^[0-9]+$ ]] || { fail',
     '  true || { fail'),
    ('fetchone', 'the fetch: one() does not require one name (read 6)',
     ' && n=$(find "$1" -maxdepth 0 -links 1 -print) && [ "$n" = "$1" ]; }',
     '; }'),
    ('fetchlink', "the fetch: the gate's refusal skipped (reads 3-6)",
     'if [ -n "$bad" ]; then\n  fail "links',
     'if false; then\n  fail "links'),
    ('fetchscan', 'the fetch: links inside the read set not scanned (read 4)',
     '\\( -type l -o \\(',
     '\\( -name NOMATCH -o \\('),
    ('fetchhard', 'the fetch: a second name in the read set not scanned (read 6)',
     '\\( ! -type d -links +1 \\)',
     '\\( ! -type d -links +99 \\)'),
    ('fetchcntrl', 'the fetch: a control-character name in the read set not scanned (read 6)',
     " -o -name '*[[:cntrl:]]*' \\)",
     ' \\)'),
    ('fetchnotdir', "the fetch: a file where a pass's logs directory must be (read 6)",
     '|| bad="$bad$PW/$q (not a directory)"',
     '|| true'),
    ('fetchshowtype', 'the fetch: show reads a non-regular present file (read 6)',
     '  one "$1" || { fail "$1 is not',
     '  true || { fail "$1 is not'),
    ('fetchshowhash', "the fetch: show's failed hash ignored (read 6)",
     '|| { fail "hash or size of $1"; return; }',
     '|| true'),
    ('fetchtlfail', 'the fetch: a failed tail ignored (reads 3, 6)',
     'tail -n "$1" "$2" || fail "tail $3"',
     'tail -n "$1" "$2"'),
    ('fetchtail', 'the fetch: an err without an attempt directory not tailed (smoke 1, (c))',
     '    tl 80 "$f" "$pass/logs/$a.err (no attempt directory)"\n',
     '    :\n'),
    ('fetchdup', "the fetch: an attempt's err tailed twice",
     '    [ -d "$PW/$pass/$a" ] && continue\n',
     ''),
    ('fetchunionparent', 'the fetch: a record parent that is not a directory skipped silently (read 7)',
     '|| fail "$pass/$a/$q is not a directory; its records are not read"',
     '|| true'),
    ('usedpw', "the smoke work dir restored to re-smoke 3's used PW (the director's PW rulings, 2026-12-11)",
     'PW_SUBMIT, PW_SMOKE = "ensemble-ll5d-pilot-part-20261210", "ensemble-ll5d-pilot-part-resmoke4-20261212"',
     'PW_SUBMIT, PW_SMOKE = "ensemble-ll5d-pilot-part-20261210", "ensemble-ll5d-pilot-part-resmoke3-20261211"'),
    ('usedpwbypass', "re-smoke 3's used PW restored AND dropped from USED_PW, so the generator does not refuse it",
     'PW_SUBMIT, PW_SMOKE = "ensemble-ll5d-pilot-part-20261210", "ensemble-ll5d-pilot-part-resmoke4-20261212"\n#: pscratch work dirs a pilot-part login already created: the login STOPs on an existing PW (login_part.sh "STOP $PW\n#: exists"), so a mode may never be given one of these again. Each is kept untouched as its run\'s evidence (pilot-c\'s\n#: USED_PW precedent, make_pilot_c.py).\nUSED_PW = {\n    # smoke 1, jobs 62995317/62995318 (FAILED 3:0): its fetch lists /pscratch/sd/j/josephrb/\n    # ensemble-ll5d-pilot-part-smoke-20261210/logs/enspilotps_main_62995317.out (ll5d-pilot-part-run-20261211/\n    # fetch-smoke-20261211T055152Z/s.out:21)\n    "ensemble-ll5d-pilot-part-smoke-20261210",\n    # the re-smoke at M 077bb060 (2026-12-11, no jobs: the login refused at its input-roots gate after creating PW): its\n    # OUT lists /pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke-20261211/tables/class/ll5d-launch.json\n    # (ll5d-pilot-part-run-20261211/smoke-20261211T111700Z/s.out:87)\n    "ensemble-ll5d-pilot-part-resmoke-20261211",\n    # re-smoke 2 at M e52c0a88, jobs 63020952 (FAILED 3:0, the atime class)/63020954 (CANCELLED): its OUT lists\n    # /pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/refs (ll5d-pilot-part-run-20261211/\n    # smoke-20261211T152229Z/s.out:90)\n    "ensemble-ll5d-pilot-part-resmoke2-20261211",\n    # re-smoke 3 at M c9e8e312, jobs 63030116 (FAILED 3:0, an atime move at the members\' start)/63030120: its OUT lists\n    # /pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke3-20261211/tables/class/ll5d-launch.json\n    # (ll5d-pilot-part-run-20261211/smoke-20261211T194944Z/s.out:87)\n    "ensemble-ll5d-pilot-part-resmoke3-20261211",\n}',
     'PW_SUBMIT, PW_SMOKE = "ensemble-ll5d-pilot-part-20261210", "ensemble-ll5d-pilot-part-resmoke3-20261211"\n#: pscratch work dirs a pilot-part login already created: the login STOPs on an existing PW (login_part.sh "STOP $PW\n#: exists"), so a mode may never be given one of these again. Each is kept untouched as its run\'s evidence (pilot-c\'s\n#: USED_PW precedent, make_pilot_c.py).\nUSED_PW = {\n    # smoke 1, jobs 62995317/62995318 (FAILED 3:0): its fetch lists /pscratch/sd/j/josephrb/\n    # ensemble-ll5d-pilot-part-smoke-20261210/logs/enspilotps_main_62995317.out (ll5d-pilot-part-run-20261211/\n    # fetch-smoke-20261211T055152Z/s.out:21)\n    "ensemble-ll5d-pilot-part-smoke-20261210",\n    # the re-smoke at M 077bb060 (2026-12-11, no jobs: the login refused at its input-roots gate after creating PW): its\n    # OUT lists /pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke-20261211/tables/class/ll5d-launch.json\n    # (ll5d-pilot-part-run-20261211/smoke-20261211T111700Z/s.out:87)\n    "ensemble-ll5d-pilot-part-resmoke-20261211",\n    # re-smoke 2 at M e52c0a88, jobs 63020952 (FAILED 3:0, the atime class)/63020954 (CANCELLED): its OUT lists\n    # /pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/refs (ll5d-pilot-part-run-20261211/\n    # smoke-20261211T152229Z/s.out:90)\n    "ensemble-ll5d-pilot-part-resmoke2-20261211",\n}'),
    ('refallow', "the checker drops the data central's {REF} root (the re-smoke's refusal back)",
     "         '        want = ROOTS + [ref_root]\\n'\n",
     "         '        want = ROOTS\\n'\n"),
    ('refexpand', 'the checker compares {REF} unexpanded',
     '         \'        roots = [ref_root if r == "{REF}" else r for r in roots]   # {REF} expanded as the login expands it\\n\'\n',
     "         '        roots = roots\\n'\n"),
    ('refanyrow', "the checker admits an optional {REF} root on any row, the central's two forms kept (read 9 M6)",
     '         \'    if attempt is not None and attempt.get("attempt") == REF_ATTEMPT:\\n\'\n',
     '         \'    if (attempt is not None and attempt.get("attempt") == REF_ATTEMPT) or "{REF}" in roots:\\n\'\n'),
    ('refslash', 'the checker accepts a // REF root (read 8 B2)',
     'and not ref_root.startswith("//") ',
     ''),
    ('refdup', 'the checker accepts two data-central entries (read 8 M5)',
     "         '    if centrals > 1:\\n'\n",
     "         '    if False:\\n'\n"),
    ('loginchecker', "the login runs pilot-c's checker again (the re-smoke's line)",
     '         f\'"$PYL" -I -B "$W/$HPP/check_input_roots_p.py" --ref-root "{REF_ROOT}" "${{TF[@]}}" \'\n',
     '         f\'"$PYL" -I -B "$W/$HC/check_input_roots.py" "${{TF[@]}}" \'\n'),
    ('refsame', "L3 stops requiring --ref-root, --refs and pilot_refs.py's --dest to be one directory",
     '        if not (len(ref_root) == len(pre_refs) == len(dest) == 1 and ref_root[0] == pre_refs[0] == dest[0]):\n',
     '        if False:\n'),
    ('gatejob', "L5 no longer replays the job script's lines (read 8 M4)",
     '\'stop() { echo "STOP $*"; exit 2; }; W=$1; PW=$2; HPP=$3\\n\' + job,',
     '\'stop() { echo "STOP $*"; exit 2; }; W=$1; PW=$2; HPP=$3\\n\' + "true",'),
    ('gateroster', "L6 no longer compares ROSTER with the tables' attempts (read 8 M4)",
     '        if sorted(roster) != sorted(attempts) or len(set(roster)) != len(roster):\n',
     '        if False:\n'),
    ('checkgates', '--check no longer runs the login gates',
     '                for line in login_gates(out):\n',
     '                for line in []:\n'),
    ('connectcheck', 'the connect ignores a failing generator check',
     '  [ "$rc" -eq 0 ] && [ "$last" = "CHECK PASS" ] || g9',
     '  true || g9'),
    ('connectclean', 'the connect runs the check on a dirty checkout (read 8 B1)',
     '  [ -z "$dirty" ] || g9',
     '  true || g9'),
    ('connectatm', 'the connect stops comparing the login, fetch and launcher at M with their pins (read 8 B1)',
     '    [ "${s%% *}" = "$want" ] || g9 "$f at M',
     '    true || g9 "$f at M'),
    ('connectbound', 'the connect stops hashing the bound rows in its checkout (read 8 B1)',
     '    [ "${s%% *}" = "$want" ] || g9 "$rel here',
     '    true || g9 "$rel here'),
    ('gateancestor', "L4 accepts a producer outside HEAD's history (read 9 B2)",
     '"merge-base", "--is-ancestor", commit, "HEAD"]',
     '"merge-base", "--is-ancestor", commit, commit]'),
    ('gatesentinel', 'a replay that STOPs in a subshell or never reaches its end passes (read 9 M4)',
     '        if stops or not lines_ or lines_[-1] != sentinel or lines_.count(sentinel) != 1:\n',
     '        if False:\n'),
    ('gateenv', "the replay inherits the caller's environment, BASH_ENV included (read 9 M4)",
     'capture_output=True, text=True, timeout=900, env=env)',
     'capture_output=True, text=True, timeout=900, env=dict(os.environ, **env))'),
    ('gaterootsline', 'a commented-out roots line counts as the roots line (read 9 M4)',
     '        roots = [l for l in lines if l.startswith(\'"$PYL" -I -B "$W/$HPP/check_input_roots_p.py" \') and "|| stop" in l]\n',
     '        roots = [l for l in lines if "check_input_roots_p.py" in l and "|| stop" in l]\n'),
    ('gatejobbounds', 'L5 accepts extra lines in the job block (read 9 M5)',
     '        if j1 != j0 + 3:\n',
     '        if False:\n'),
    ('connecthead', "the smoke's exit 9 runs on a checkout that is not at M (read 9 B1)",
     '  [ "$head" = "$M" ] || g9',
     '  true || g9'),
    ('connectsubmit', 'exit 9 also gates a submit (read 9 B1: the submit is bound by exit 8)',
     'CONNECT_GATE = r"""if [ "$MODE" = smoke ]; then',
     'CONNECT_GATE = r"""if [ "$MODE" != fetch ]; then'),
    ('gatefallback', "L4 refuses a producer on a published branch outside HEAD's history (read 10 #1)",
     '    if refs.returncode == 0 and refs.stdout.split():\n',
     '    if False:\n'),
    ('gatestderr', 'a STOP on stderr passes (read 10 #3)',
     '        stops = [l for l in lines_ + r.stderr.splitlines() if l.startswith("STOP")]',
     '        stops = [l for l in lines_ if l.startswith("STOP")]'),
    ('connectignored', "the smoke's exit 9 ignores ignored files under the inputs' root (read 10 #2)",
     '  [ -z "$ign" ] || g9',
     '  true || g9'),
    ('gaterc', 'a replay that reaches its sentinel and exits nonzero (an EXIT trap) passes (read 11 #3)',
     '        if r.returncode != 0:\n            refuse(f"{what}: rc {r.returncode}: {(r.stdout + r.stderr)[-600:]}")\n        got = r.stdout\n',
     '        if False:\n            refuse(f"{what}: rc {r.returncode}: {(r.stdout + r.stderr)[-600:]}")\n        got = r.stdout\n'),
    ('fetchmanhard', 'the manifest: a file with another name hashed (read 6)',
     'if [ "$n" != "$p" ]; then printf \'not-hashed',
     "if false; then printf 'not-hashed"),
    ('fetchmantab', 'the manifest: a control-character name hashed (read 5)',
     '      if [[ $rel == *[[:cntrl:]]* ]]; then',
     '      if false; then'),
    ('fetchmanstatus', 'the manifest: its status read from its text (read 6)',
     '  [ "${st[0]}${st[1]}${st[2]}" = 000 ]',
     '  true'),
    ("s7dotdot", "S7: a '..' in S1's path not refused", '    if ".." in Path(a.s1_npz).parts:',
     '    if False:'),
    ("s7realfence", "S7: S1's resolved path not fenced",
     " or fenced(os.path.realpath(p), [*roots, *(os.path.realpath(x) for x in roots)]):\n", ":\n"),
    ("realfence", "S4: an endpoint's resolved path not fenced", "        if fenced(os.path.realpath(p), real_roots):\n",
     "        if False:\n"),
    ("s7dedent", "S7: the mirror's last line dedented out of the loop", "        deltas[b] = 2 * v\n    return deltas",
     "    deltas[b] = 2 * v\n    return deltas"),
    ("s7U", "S7: U16 not compared with S1's U",
     '    if not np.array_equal(U16.astype(np.float32), np.asarray(s1["U"]).astype(np.float32)):', "    if False:"),
    ("s7zero", "S7: a zero reference accepted",
     "np.isfinite(ours).all() and np.isfinite(reference).all() and (reference != 0).all()):",
     "np.isfinite(ours).all() and np.isfinite(reference).all()):"),
    ("s7second", "S7: the bound verdict call dropped",
     "        g.surrogate_c16_check(ours, reference, rtol=SURR_RTOL)                    # the verdict, by the bound call\n",
     "        pass\n"),
    ("s7rehash", "S7: an endpoint changed during the read accepted", '        if sha256_file(Path(r["path"])) != got:\n',
     "        if False:\n"),
    ("s7recsha", "S7: a product or side file not its writer's recorded bytes",
     "        if p.is_symlink() or not p.is_file() or sha256_file(p) != h:\n",
     "        if p.is_symlink() or not p.is_file():\n"),
    ("s7changed", "S7: a product changed during S7 accepted", "        if changed:\n", "        if False:\n"),
    ("s7pre", "S7: its job-time input check skipped", "        pre = s7_preflight(a, wrapper, fence)\n", "        pre = {}\n"),
    ("s7dup", "S7: a second member 8 accepted", "any(len(v) != 1 or v[0]", "any(v[0]"),
    ("s7sealx", "S7: an existing sealed pass directory reused", "    sealed.mkdir(mode=0o700)\n",
     "    sealed.mkdir(mode=0o700, exist_ok=True)\n"),
    ("s7sealparent", "S7: a linked sealed parent accepted", "    if sealed.parent.is_symlink() or not sealed.parent.is_dir():\n",
     "    if False:\n"),
    ("sealedpw", "S3: --sealed elsewhere under <PW> accepted",
     "    fetched += [r.parent for r in fetched]              # <PW>/<pass>: the fetch lists all of <PW>\n", ""),
    ("sealedreal", "S3: --sealed compared lexically (an alias accepted)",
     "Path(os.path.realpath(a.sealed)).is_relative_to(os.path.realpath(r))",
     "Path(os.path.abspath(a.sealed)).is_relative_to(os.path.abspath(r))"),
    ("s7passall", "S7: its STOP moves pass_all", '            cs = record["c_surr"]\n',
     '            cs = record["c_surr"]\n            ok = ok and not cs["stop"]\n'),
    # the atime order (the director's ruling and rule L07, 2026-12-11): centralwave is INVALID by design (the
    # generator itself refuses the data central back in wave 1)
    ("centralwave", "atime: the data central back in wave 1", '"name": CENTRAL, "wave": 2,', '"name": CENTRAL, "wave": 1,'),
    ("atimecall", "atime: the order check never called",
     '    atime_order(doc["attempts"], doc["staging_root"], rll.WRITER, rll.WRAPPER)\n', ""),
    ("atimeorder", "atime: a shared plain reader accepted in any wave", '            if both and not x["wave"] > g["wave"]:',
     '            if False:'),
    ("atimesame", "atime: a shared plain reader accepted in the same wave", 'not x["wave"] > g["wave"]',
     'not x["wave"] >= g["wave"]'),
    ("atimeprefix", "atime: only identical paths shared (an --input-root over a guarded file missed)",
     '    return p == q or p.startswith(q + "/") or q.startswith(p + "/")', '    return p == q'),
    ("atimereads", "atime: recorded reads ignored", '    for field in ("reads", "reads_hashed", "reads_receipted"):',
     '    for field in ():'),
    ("atimeflag", "atime: a --flag=PATH value ignored",
     't.split("=", 1)[1] if t.startswith("--") and "=" in t else t for t in toks]', 't for t in toks]'),
    ("atimeslash", "atime: the path-separator boundary dropped (/s/inputs taken to hold /s/inputs-flux/...)",
     'p.startswith(q + "/") or q.startswith(p + "/")', 'p.startswith(q) or q.startswith(p)'),
    ("atimefirst", "atime: only the first guarded row checked", "    for g in rows:\n", "    for g in rows[:1]:\n"),
    ("atimerootself", "atime: the staging root itself not counted", 'return {k for k in keys if k == root or k.startswith(',
     'return {k for k in keys if k.startswith('),
    ("atimenorm", "atime: path spellings not normalized", 'posixpath.normpath(k).lstrip("/") for k in keys',
     'k.rstrip("/").lstrip("/") for k in keys'),
    ("atimelead", "atime: two leading slashes kept (normpath's POSIX rule; read 13 F1)",
     'keys = ["/" + posixpath.normpath(k).lstrip("/") for k in keys if k.startswith("/")]',
     'keys = [posixpath.normpath(k) for k in keys if k.startswith("/")]'),
    ("atimelabel", "atime: the writer label trusted without the cmd (read 13 F2)",
     '        if x.get("writer") == guarded and (not any(', '        if False and (not any('),
    ("atimeargv", "atime: the writer's producer_argv ignored", 'toks = [*att["cmd"], *(att.get("producer_argv") or ())]',
     'toks = [*att["cmd"]]'),
    ("atimevacuous", "atime: a guarded row with no staged path accepted",
     '        if not mine:\n            raise SystemExit(f"REFUSED: atime order: {g[\'attempt\']} names no path',
     '        if False:\n            raise SystemExit(f"REFUSED: atime order: {g[\'attempt\']} names no path'),
    ("atimenone", "atime: tables with no guarded row accepted",
     '    if not rows:\n        raise SystemExit("REFUSED: atime order: the tables have no atime-guarded row")',
     '    if False:\n        raise SystemExit("REFUSED: atime order: the tables have no atime-guarded row")'),
]


def sh(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, **kw)


def failed_tests(out):
    return sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", out, re.M)))


def run_tests(pkg, env, tests=()):
    t = time.monotonic()
    r = sh(["nice", "-n", "19", sys.executable, "-B", "test_pilot_part.py", *tests], pkg, env=env)
    return r.returncode, failed_tests(r.stdout + r.stderr), round(time.monotonic() - t, 1)


def reset(clone, head):
    for cmd in (["git", "checkout", "-q", "-f", "--detach", head], ["git", "clean", "-q", "-fdx", "--", REL]):
        r = sh(cmd, clone)
        if r.returncode:
            raise SystemExit(f"REFUSED: {' '.join(cmd)}: {r.stderr.strip()}")


_ids = [m[0] for m in MUTANTS]
assert len(_ids) == len(set(_ids)), sorted({i for i in _ids if _ids.count(i) > 1})   # read 9 M6: a duplicated row ran twice


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--clone", type=Path, required=True)
    ap.add_argument("--head", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--tests", default="", help="test classes to run (comma list; default all), baseline included")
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
    tests = tuple(x for x in a.tests.split(",") if x)
    reset(clone, a.head)
    rc, failed, secs = run_tests(pkg, env, tests)
    print(f"baseline head={a.head} tests={','.join(tests) or 'all'} rc={rc} failed={failed} seconds={secs}", flush=True)
    if rc != 0:
        print("BASELINE FAILED: no mutant is run")
        return 2
    killed = survived = invalid = 0
    for mid, what, old, new in MUTANTS:
        if only and mid not in only:
            continue
        reset(clone, a.head)
        gen = pkg / GEN
        src = gen.read_text()
        if src.count(old) != 1:
            print(f"{mid}\tINVALID\tits text occurs {src.count(old)} times in {GEN}\t{what}", flush=True)
            invalid += 1
            continue
        gen.write_text(src.replace(old, new))
        w = sh([sys.executable, "-I", "-B", GEN, "--write"], pkg, env=env)
        if w.returncode:
            print(f"{mid}\tINVALID\tthe generator refused (rc {w.returncode}): {w.stderr.strip()[-200:]}\t{what}", flush=True)
            invalid += 1
            continue
        rc, failed, secs = run_tests(pkg, env, tests)
        verdict = "KILLED" if rc else "SURVIVED"
        killed += rc != 0
        survived += rc == 0
        print(f"{mid}\t{verdict}\trc={rc} by={','.join(failed) or '-'} seconds={secs}\t{what}", flush=True)
    reset(clone, a.head)
    print(f"mutants: {killed} killed, {survived} survived, {invalid} invalid, of {killed + survived + invalid}")
    return 0 if survived == 0 and invalid == 0 else 3


if __name__ == "__main__":
    sys.exit(main())
