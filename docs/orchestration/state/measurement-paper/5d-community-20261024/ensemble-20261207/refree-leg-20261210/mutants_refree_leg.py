"""Mutants of the reference-free pilot leg's NEW logic, run on a MIRROR worktree, never the live tree.

Each mutant edits make_refree_leg.py (the source of every generated file) by an exact substitution (its count
asserted), regenerates the package in the mirror (so the generated files ARE the mutant, and the generator's --check
cannot be what kills it), runs test_refree_leg.py, and resets the mirror to its base. Nothing is committed. A mutant of
a bound file always fails the HEAD-pin test, so that test does not count: a mutant is KILLED only if another test
fails. A mutant the generator refuses to build is reported but NOT counted as killed (no behavioural test ran). The baseline runs first and must pass. The log names every failing test.

    python3 -B mutants_refree_leg.py <mirror worktree, clean, detached> <output file> [--only PREFIX,PREFIX,...]
"""
import os
import re
import subprocess
import sys
from pathlib import Path

PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/refree-leg-20261210"
GEN = f"{PKG}/make_refree_leg.py"
CAP = f"{PKG}/capgate.py"
PCCONNECT = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-20261209/connect_c.sh"

MUTANTS = [
    # the cap gate
    ("CA the gate ignores a pass that overruns its limit", CAP,
     "        fits = all(v <= limit for v in passes.values()) and", "        fits = True and"),
    ("CB the reserve is not compared with the login's THIS", CAP,
     "        ok &= fits and float(this) == reserve\n", "        ok &= fits\n"),
    ("CC an unlabelled wave line is not carried to its pass", CAP,
     "        pass_ = word or pass_ ", "        pass_ = word or \"repeat\" "),
    # check_resolved (the director, 2026-12-10)
    ("RA a resolved read outside the declared roots passes", GEN,
     '        if not any(real == r or real.startswith(r + "/") for r in role):\n',
     "        if False:\n"),
    ("RB the declared roots are not resolved", GEN,
     "    inputs, checked = [os.path.realpath(r) for r in inputs], {*filled.values(), *hashed}\n",
     "    inputs, checked = list(inputs), {*filled.values(), *hashed}\n"),
    ("RC a read compared as written, not resolved", GEN,
     "    for path in sorted(checked):\n        real = os.path.realpath(path)\n",
     "    for path in sorted(checked):\n        real = os.path.abspath(path)\n"),
    ("RE a pinned read's digest is not compared", GEN,
     "        if got != digest:\n", "        if False:\n"),
    ("RF the preflight never runs check_resolved", GEN,
     r'"        checked += check_resolved(att, filled, roots, values)\n"' + "\n" +
     r'     "        for path, row in sorted(reads.items()):\n            st = os.lstat(filled[path])\n", 1),',
     r'"        for path, row in sorted(reads.items()):\n            st = os.lstat(filled[path])\n", 1),'),
    ("SA the table steps' reads are not checked", GEN,
     "            checked += check_step_reads(s, values, fence_roots(wrapper, fence))\n", ""),
    ("SB an argv's --npz/--bkg need not be declared", GEN,
     "            if not named or not named <= checked:\n", "            if False:\n"),
    ("SC a table step's receipted read is not compared", GEN,
     "            raise Refused(f\"{att['attempt']}: {path} is not the receipted file (size or mtime_ns differs)\")\n"
     "        checked += 1\n    return checked\n",
     "            pass\n        checked += 1\n    return checked\n"),
    ("SD a member's reads are lstat'ed before they are resolved", GEN,
     r'''    ("        for path, row in sorted(reads.items()):\n            st = os.lstat(filled[path])\n",
     "        checked += check_resolved(att, filled, roots, values)\n"
     "        for path, row in sorted(reads.items()):\n            st = os.lstat(filled[path])\n", 1),''',
     r'''    ("            checked += 1\n    return checked\n",
     "            checked += 1\n        checked += check_resolved(att, filled, roots, values)\n    return checked\n", 1),'''),
    ("SE a table step's reads are lstat-only, never resolved", GEN,
     "    checked = check_resolved(att, {p: p for p in receipted}, fence, values)\n"
     "    for path, row in sorted(receipted.items()):\n        st = os.lstat(path)\n",
     "    checked = 0\n    for path, row in sorted(receipted.items()):\n        st = os.lstat(path)\n"
     "        checked += check_resolved(att, {path: path}, fence, values) if False else 0\n"),
    # second read 2 (codex-school2, 2026-12-11)
    ("SG an argv's --opt=value read is not seen", GEN,
     '        k, eq, v = str(u).partition("=")\n', '        k, eq, v = str(u), "", ""\n'),
    ("SH a read may resolve into any role's root", GEN,
     "        role = [os.path.realpath(d) for d in vroots] if os.path.dirname(path) in vdirs else inputs\n",
     "        role = [*inputs, *(os.path.realpath(d) for d in vroots)]\n"),
    ("SI the deploy paths are not resolved", GEN, "    check_deploy(att, cmd, values, fence)\n", ""),
    ("SJ a deploy path may hold '..'", GEN,
     '                if ".." in Path(tok).parts or not real.startswith(base + "/"):\n',
     '                if not real.startswith(base + "/"):\n'),
    ("SK a read on a .tape path passes", GEN,
     "        if names_tape(path) or names_tape(real):\n", "        if False:\n"),
    ("SL the validation records lose their role", GEN,
     '    vdirs = {os.path.dirname(cmd[i + 1]) for i, t in enumerate(cmd[:-1]) if t == "--validation"}\n',
     "    vdirs = set()\n"),
    ("SM the repeat reads a main table without resolving it", GEN,
     '                table = check_main_table(a.main_root / s["path"], a.main_root, fence_list)\n',
     '                table = a.main_root / s["path"]\n'),
    ("SN the cap gate keeps a repeated wave line", CAP,
     "        if pass_ is None or (pass_, int(w)) in waves:\n", "        if pass_ is None:\n"),
    ("SO the cap gate budgets the repeat from the main pass", CAP,
     '                "repeat": m["repeat_overhead_s"] + HASH_S', '                "repeat": m["overhead_s"] + HASH_S'),
    ("SP the connect script's tape scan is gone", PCCONNECT,
     '    [ "$rc" -eq 1 ] || { echo "REFUSED: blinding: $rel names a .tape path or cannot be scanned (grep rc $rc): ${hit:0:300}"; exit 6; }\n',
     "    :\n"),
    ("SF the committed table steps declare no reads", GEN,
     '        step["reads_receipted"] = {k: v for k, v in rows[src]["reads_receipted"].items() if k in named}\n',
     '        step["reads_receipted"] = {}\n'),
    ("RG the validation's directory is not a declared root", GEN,
     '    roots += [os.path.dirname(cmd[i + 1]) for i, t in enumerate(cmd[:-1]) if t == "--validation"]\n', ""),
    # closure read 3 (codex-school, 2026-12-11)
    ("SR the hash cache is keyed by the resolved path alone", GEN,
     "        key = (real, st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)", "        key = real"),
    ("SS a definition-139 argv read needs no pin", GEN,
     '            if str(definition) == "139" and not named <= set(hashed):\n',
     "            if False:\n"),
    ("ST a root may be a link to elsewhere in the scratch tree", GEN,
     '            or real != base + path[len(SCRATCH.rstrip("/")):]):\n', '            or not real.startswith(base + "/")):\n'),
    ("SU the launch directories are not authorized", GEN,
     '    wrapper, prods = inside_scratch(a.wrapper, "--wrapper"), inside_scratch(a.producers, "--producers")\n',
     "    return os.path.realpath(a.wrapper)\n"),
    ("SW a --tables file may lie outside the wrapper", GEN,
     '        if not os.path.realpath(path).startswith(wrapper + "/"):\n', "        if False:\n"),
    ("SX a retargeted link does not fail the pass", GEN,
     '"        ok &= not changed\\n", 1),', '"\\n", 1),'),
    ("SY MAIN_ROOT/table may be a link", GEN,
     '    if base != os.path.join(os.path.realpath(main_root), "table"):\n', "    if False:\n"),
    ("SZ the repeat's members read the unresolved table path", GEN,
     '                table = checked_tables[key]', '                table = a.main_root / s["path"]'),
    ("TA a receipted read may be a link", GEN,
     "        if path in receipted and (os.path.islink(path) or not os.path.isfile(path)):\n",
     "        if path in receipted and not os.path.isfile(path):\n"),
    ("CD the cap gate accepts a wave missing a member", CAP,
     "        if len(names) != min(attempts):\n", "        if False:\n"),
    ("CE the cap gate accepts a wave 3", CAP,
     '    for word, w, body in re.findall(r"^  (main|repeat)? *wave ([0-9]+): (.*)$", text, re.M):',
     '    for word, w, body in re.findall(r"^  (main|repeat)? *wave ([12]): (.*)$", text, re.M):'),
    ("CF the cap gate ignores the clock times", CAP,
     "        if (hms(end) - hms(start)) % 86400 != int(secs):\n", "        if False:\n"),
    # read 4 (codex-school, high, 2026-12-11)
    ("TB one path may resolve to two targets", GEN,
     "    if RESOLVED.setdefault(path, real) != real:\n", "    if RESOLVED.setdefault(path, real) != real and False:\n"),
    ("TC a root may contain a protected path", GEN,
     '        if fenced(real, fence) or holds(real, fence):\n            raise Refused(f"{att',
     '        if fenced(real, fence):\n            raise Refused(f"{att'),
    ("TD a parsed option may be written --opt=VALUE", GEN,
     '        if "=" in tok and tok.split("=", 1)[0] in PARSED_OPTIONS:\n', "        if False:\n"),
    ("TE the row's definition may differ from the cmd's", GEN,
     '    if len(defs) > 1 or (defs and att.get("definition") not in (None, defs[0])):\n', "    if False:\n"),
    ("TF the hash cache key omits the ctime", GEN,
     "st.st_size, st.st_mtime_ns, st.st_ctime_ns)", "st.st_size, st.st_mtime_ns)"),
    ("TG the preflight does not end with the recheck", GEN,
     '     "            raise Refused(f\\"resolved paths changed during the preflight: {changed}\\")\\n"\n',
     '     "            pass\\n"\n'),
    ("TH the repeat accepts a main pass that did not pass", GEN,
     '            if main_rec.get("pass_all") is not True or (main_rec.get("resolved_after") or {}).get("pass") is not True:\n',
     "            if False:\n"),
    ("TI the repeat compares products it did not locate", GEN,
     '     "                    row[\\"resolved\\"][\\"files\\"][rel] = [str(check_inside(first / rel, first)),\\n"\n     "                                                       str(check_inside(again / rel, again))]   # read 4, A4\\n"\n     "                    _, a1 = common',
     '     "                    _, a1 = common'),
    ("TP the repeat compares bitwise files it did not locate", GEN,
     '     "                    row[\\"resolved\\"][\\"files\\"][rel] = [str(check_inside(first / rel, first)),\\n"\n     "                                                       str(check_inside(again / rel, again))]   # read 4, A4\\n"\n     "                    pair = [sha256_file',
     '     "                    pair = [sha256_file'),
    ("TJ a main table may resolve onto .tape", GEN,
     "            or names_tape(real)):\n        raise Refused(f\"the main pass's table", "            or False):\n        raise Refused(f\"the main pass's table"),
    ("TK the repeat does not re-hash its tables at its end", GEN,
     '"                if sha256_file(t) != made[k][\\"sha256\\"]:\\n"', '"                if False:\\n"'),
    ("TL a link in the deploy may leave it", GEN,
     '                if not os.path.realpath(p).startswith(top + "/"):\n', "                if False:\n"),
    ("TN the main pass's record is read without locating it", GEN,
     """'            main_rec = json.loads(check_inside(a.main_root / "pilot-run.json", a.main_root).read_text())\\n', 1),""",
     """'            main_rec = json.loads((a.main_root / "pilot-run.json").read_text())\\n', 1),"""),
    ("CG the cap gate reads an unpinned verdict", CAP,
     "    if hashlib.sha256(raw).hexdigest() != VERDICT_SHA256:\n", "    if False:\n"),
    ("CH the cap gate skips a timing line it cannot parse", CAP,
     '        if re.match(r"^\\s*(main|repeat)?\\s*wave\\b", line) and not re.fullmatch(', "        if False and not re.fullmatch("),
    ("CI the cap gate accepts any clock digits", CAP,
     '    m = re.fullmatch(r"([01][0-9]|2[0-3]):([0-5][0-9]):([0-5][0-9])", tl)',
     '    m = re.fullmatch(r"([0-9]+):([0-9]+):([0-9]+)", tl)'),
    ("CJ the cap gate sees only 0-deferred preflight lines", CAP,
     'r"preflight: ([0-9]+) attempts, ([0-9]+) deferred"', 'r"preflight: ([0-9]+) attempts, (0) deferred"'),
    # the two table steps
    ("RH the repeat does not re-hash the main pass's tables", GEN,
     '                if sha256_file(table) != made[s["key"]]["sha256"]:\n',
     "                if False:\n"),
    ("RI only the first table step is built", GEN,
     '        for s in spec:\n            key = s["key"]\n', '        for s in spec[:1]:\n            key = s["key"]\n'),
    ("RJ two table steps may share a key", GEN,
     "    if not keys or len(keys) != len(set(keys)) or not all(", "    if not keys or not all("),
    ("RK an attempt may name a table no step makes", GEN,
     "    if not used <= set(keys):\n", "    if False:\n"),
    ("RL the 139 table step is made without --definition 139", GEN,
     '"--out-root", "{ROOT}", "--definition", definition, *roots_of(definition), "--producer-repo", "{PROD}"]\n\n\ndef attempt_row',
     '"--out-root", "{ROOT}", *roots_of(definition), "--producer-repo", "{PROD}"]\n\n\ndef attempt_row'),
    # check_roots_refree.py
    ("RM a 139 entry may carry the 135 roots", GEN,
     r"""'    roots = option_values(cmd, "--input-root")\n    if roots != want:\n'""",
     r"""'    roots = option_values(cmd, "--input-root")\n    if roots not in ROOTS_BY_DEFINITION.values():\n'"""),
    ("RN the --reference is not checked", GEN,
     r'''"    paths = list(option_values(cmd, \"--reference\"))\n    for argv in argvs:\n", 1),''',
     r'''"    paths = []\n    for argv in argvs:\n", 1),'''),
    ("RO the --validation is not checked", GEN,
     r"""'    if option_values(cmd, "--validation") not in ([], [VALIDATION]):\n'""",
     r"""'    if False:\n'"""),
    ("RP the table steps are not checked", GEN,
     r"""'        rows += [(s["cmd"], f"{Path(f).name}: the table step {s.get(\'key\')}", None) for s in doc["tables"]]\n', 1),""",
     r"""'        rows += []\n', 1),"""),
    # the login
    ("RQ the squeue gate sees only enspilot* jobs", GEN,
     """awk 'index($2, \\"enspilot\\") == 1 || index($2, \\"ensrefree\\") == 1'""",
     """awk 'index($2, \\"enspilot\\") == 1'"""),
    ("RR the smoke runs on the regular QOS", GEN,
     "QOS=debug; THIS={THIS_SMOKE}", "QOS=regular; THIS={THIS_SMOKE}"),
    # the members and their pins
    ("RS r1 reads another lane's dump", GEN,
     '    "r1": ("139", "reproduction", "data_b-_j-", NPZ139, DUMP[4], "-:-"),\n',
     '    "r1": ("139", "reproduction", "data_b-_j-", NPZ139, DUMP[0], "-:-"),\n'),
    ("RT r3 reads a dump other than the designated one", GEN,
     '    "r3": ("139", "reference-free", "data_b51_j151", NPZ139, DUMP[4], "51:151"),\n',
     '    "r3": ("139", "reference-free", "data_b51_j151", NPZ139, DUMP[0], "51:151"),\n'),
    ("RU the validation's records are not hashed at login", GEN,
     "        hashed.update(VALIDATION)\n", ""),
    ("RV the 139 inputs are lstat-only, not hashed", GEN,
     '    hashed = {npz[0]: npz[1], bkg[0]: bkg[1]} if definition == "139" else {}\n', "    hashed = {}\n"),
    ("RW the U-A reference is not hashed at login", GEN,
     "        hashed[ref] = ref_sha\n", ""),
    ("RX r2's anchor row names the central class", GEN,
     '            (CLASS, "b1-b50 (139, U-A)", "b1", "r2")]', '            ("central (CV) result", "b1-b50 (139, U-A)", "b1", "r2")]'),
    ("RY the validation pin is the repeat pass's marker", GEN,
     'VALIDATION = {f"{VAL_DIR}/ensemble_data.done": "93d219d9f3e7d880b560ba64623089b39871abf2da5f922adacfb308048ccc8f",',
     'VALIDATION = {f"{VAL_DIR}/ensemble_data.done": "b649cfc62cc8e33f943c34bf265e33f97e76d986a106e2bbd7de6aa61d89fd19",'),
    ("RZ r4 is not the stat replica beyond b50", GEN,
     '    "r4": ("135", "reference-free", "data_b51_j151", NPZ135, BKG135, "51:151"),\n',
     '    "r4": ("135", "reference-free", "data_b10_j110", NPZ135, BKG135, "10:110"),\n'),
    # read 5 (codex-school, high, 2026-12-11)
    ("TO a value token may hold an '='", GEN,
     '        if not tok.startswith("--") and "=" in tok:\n            raise Refused(f"{att[\'attempt\']}: the value',
     '        if False:\n            raise Refused(f"{att[\'attempt\']}: the value'),
    ("TQ C-REPEAT does not locate its attempt directories", GEN,
     '[check_attempt_dir(first, main_root), check_attempt_dir(again, root)]', '[str(first), str(again)]'),
    ("TR an attempt directory may resolve elsewhere", GEN,
     "    if real != os.path.join(os.path.realpath(base), Path(path).name) or names_tape(real) or not",
     "    if False or names_tape(real) or not"),
    ("TS an attempt directory may lie on .tape", GEN,
     "Path(path).name) or names_tape(real) or not os.path.isdir(real):\n", "Path(path).name) or not os.path.isdir(real):\n"),
    ("TT an attempt directory may be a file or absent", GEN,
     "Path(path).name) or names_tape(real) or not os.path.isdir(real):\n", "Path(path).name) or names_tape(real):\n"),
    ("TU the launch directories are not checked against the fence", GEN,
     '"    roots = fence_roots(wrapper, fence)\\n    check_launch_fence(a, roots)                     # read 5, D1\\n"',
     '"    roots = fence_roots(wrapper, fence)\\n"'),
    ("TV a launch directory may contain a protected path", GEN,
     '            if fenced(real, fence) or holds(real, fence):\n                raise Refused(f"--{opt',
     '            if fenced(real, fence):\n                raise Refused(f"--{opt'),
    ("TW the launch check takes the fence as written, not resolved", GEN,
     'link in the deploy resolves inside it)."""\n    fence = [*fence, *(os.path.realpath(r) for r in fence)]\n',
     'link in the deploy resolves inside it)."""\n'),
    ("TX the deploy's links are not inventoried", GEN,
     '                print(f"resolved {what}: link {p} -> {os.path.realpath(p)}", flush=True)\n', ""),
    # read 6 (codex-school, high, 2026-12-11)
    ("TY a link below an attempt directory may leave it", GEN,
     '    walk_links(real, "the attempt directory")', "    0"),
    ("TZ a link in a producer clone may leave it", GEN,
     'links += walk_links(os.path.realpath(d), "the producer clone")', "links += 0"),
    ("UA the job script follows a link under <PW>", GEN,
     '[ ! -L "$f" ] || stop "$f is a link"', ":"),
    ("UB the receipt omits the resolved paths", GEN,
     ',\\n"\n     "                                    \\"resolved\\": {str(k): v for k, v in sorted(RESOLVED.items())}}   # read 6, D9\\n"',
     '}\\n"'),
    ("CK the cap gate parses only indented wave lines", CAP,
     '        if re.match(r"^\\s*(main|repeat)?\\s*wave\\b", line)', '        if re.match(r"^ +(main|repeat)? *wave\\b", line)'),
    ("CL the repeat's projection omits its table hashes", CAP,
     "HASH_S + TABLE_HASH_S + member}", "HASH_S + member}"),
    # read 7 (codex-school, high, 2026-12-11)
    ("UC the deploy and producer clones are not walked", GEN,
     '     "    walk_launch(a, wrapper)                          # read 7, D1: no tree is listed before the fence check\\n"\n', ""),
    ("UD the trees are walked before the fence check", GEN,
     '"    roots = fence_roots(wrapper, fence)\\n    check_launch_fence(a, roots)                     # read 5, D1\\n"\n'
     '     "    walk_launch(a, wrapper)                          # read 7, D1: no tree is listed before the fence check\\n"\n',
     '"    roots = fence_roots(wrapper, fence)\\n    walk_launch(a, wrapper)\\n    check_launch_fence(a, roots)\\n"\n'),
    ("UE the walks skip .git", GEN,
     "    for d, dirs, files in os.walk(top):\n        for name in [*dirs, *files]:",
     "    for d, dirs, files in os.walk(top):\n        dirs[:] = [x for x in dirs if x != \".git\"]\n        for name in [*dirs, *files]:"),
    ("UF the fence file is read without locating it", GEN,
     """'    raw = check_inside(Path(wrapper) / fence["path"], wrapper).read_bytes()""",
     """'    raw = (Path(wrapper) / fence["path"]).read_bytes()"""),
    ("UG the job script lets git read through a linked producer directory", GEN,
     '[ ! -L "$d" ] && [ -f "$d/.git" ]', '[ -f "$d/.git" ]'),
    # read 8 (codex-school, high, 2026-12-11)
    ("UH a producer's gitfile may point outside the wrapper's worktrees", GEN,
     '''  case "$rg/" in "$WG/worktrees/"?*) ;;''', "  case x in *) ;;"),
    ("UI the receipt may hash a <PW>/<pass> this job did not create", GEN,
     '''[ ! -e "$PW/$PASS" ] && [ ! -L "$PW/$PASS" ] || stop "$PW/$PASS exists"''', ":"),
    ("UJ the guard's own list holds a glob", GEN,
     '''"$PW/bound.sha256" "$PW/repeat.jobid" "$PW/logs"; do''', '''"$PW/bound.sha256" "$PW/repeat.jobid" "$PW/logs" "$DD"/producer-*; do'''),
    # read 9 (codex-school, high, 2026-12-11)
    ("UL a producer's commondir may name another git directory", GEN,
     '''[ "$(realpath "$cd_" 2>/dev/null)" = "$WG" ] || stop''', ": || stop"),
    ("UM the wrapper's git may borrow objects", GEN,
     '''[ ! -e "$WG/commondir" ] && [ ! -e "$WG/objects/info/alternates" ] || stop''', '''[ ! -e "$WG/commondir" ] || stop'''),
    ("UP the wrapper's git may name a common directory", GEN,
     '''[ ! -e "$WG/commondir" ] && [ ! -e "$WG/objects/info/alternates" ] || stop''', '''[ ! -e "$WG/objects/info/alternates" ] || stop'''),
    # read 10 (codex-school, medium, 2026-12-11)
    ("UQ the wrapper's config.worktree is not checked", GEN,
     '''[ ! -e "$WG/config.worktree" ] && [ ! -L "$WG/config.worktree" ] || stop "$WG/config.worktree exists"''', ":"),
    ("UR <PW> itself is not checked against the fence", GEN,
     '''    dirs["launch directory"] = os.path.dirname(os.path.realpath(a.producers))\n''', ""),
    ("UN the wrapper's git config may include another file", GEN,
     '''! grep -qiE ''', "true || grep -qiE "),
    ("UO a relative gitfile is resolved from the job's directory", GEN,
     '''case "$g" in /*) ;; *) g=$d/$g ;; esac''', "true"),
    # read 11 (codex-school2, high, 2026-12-11)
    ("US the job script's git reads the account's config", GEN,
     '''    GIT_CONFIG_GLOBAL=/dev/null git "$@" ); }''', '''    GIT_CONFIG_GLOBAL=/dev/null git "$@" ); }; bgit() { git "$@"; }'''),
    ("UT the job script's git keeps inherited GIT_* variables", GEN,
     '''for v in $(compgen -e GIT_); do unset "$v"; done''', ":"),
    # read 12 (codex-school2, high, 2026-12-11)
    ("UU the environment's startup files are not checked against the fence", GEN,
     "            if fenced(real, fence):\n", "            if False:\n"),
    ("UV the wrapper's config may set a key a fresh clone does not write", GEN,
     '''[[ $k =~ $ok ]] || stop''', "true || stop"),
    ("UW the ROOT probe reads PYTHONPATH before the runner's check", GEN,
     "python3 -I -c 'import ROOT'", "python3 -c 'import ROOT'"),
    ("UX a PYTHONPATH entry is not made absolute and normalized as CPython does", GEN,
     "real = os.path.realpath(os.path.abspath(p))", "real = os.path.realpath(p)"),
    # read 13 (codex-school2, medium, 2026-12-11)
    ("VA BASH_ENV and ENV may be expanded or relative", GEN,
     '''if value and (not value.startswith("/") or any(''', '''if False and (not value.startswith("/") or any('''),
    ("VB a PYTHONPATH entry may contain a protected path", GEN,
     '''if fenced(real, fence) or holds(real, fence):   # so none contains a protected''',
     "if fenced(real, fence):   # so none contains a protected"),
    ("VC a link below a PYTHONPATH entry is not checked", GEN,
     "if os.path.islink(q) and (fenced(t, fence)", "if False and (fenced(t, fence)"),
    ("VD the login's clone takes the account's template", GEN,
     '''git clone --quiet --template= "$URL"''', '''git clone --quiet "$URL"'''),
    ("VE the login's git status reads the account's config", GEN,
     '''st=$(bgit -C "$W" status --porcelain) || stop "git status"; h=$(bgit''',
     '''st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(bgit'''),
    # read 14 (codex-school2, medium, 2026-12-11; stopped by the provider's filter, see read-14/)
    ("VF a link below a PYTHONPATH entry is not receipted", GEN,
     "                        note(q, t)                   # is in the receipt", "                        pass                         # is in the receipt"),
    # read 14 retry (codex-school2, medium, 2026-12-11)
    ("VG the login's clone keeps inherited GIT_* variables", GEN,
     '''for g in $(compgen -e GIT_); do unset "$g"; done''', ":"),
    ("VH a linked directory below a PYTHONPATH entry is not walked", GEN,
     "                        if os.path.isdir(t):\n                            tops.append(t)\n", ""),
    # read 16 (codex-school2, medium, 2026-12-11)
    ('VI holds() misses that / is above every root', GEN,
     'base = str(path).rstrip("/") + "/"', 'base = str(path) + "/"'),
    ('VJ a PYTHONPATH entry may lie outside the declared roots', GEN,
     'if not any(real == r or real.startswith(r + "/") for r in declared):', 'if False:'),
    # read 17 (codex-school2, medium, 2026-12-11)
    ("VL an empty PYTHONPATH value is read as the working directory", GEN,
     "for p in (pythonpath.split(os.pathsep) if pythonpath else []):", "for p in pythonpath.split(os.pathsep):"),
    # read 18 (codex-school2, medium, 2026-12-11)
    ("VM the receipt holds a PYTHONPATH entry's raw spelling, not the normalized one python searches", GEN,
     '''env.append(("PYTHONPATH", os.path.abspath(p)))''', '''env.append(("PYTHONPATH", p))'''),
    ('VK a link below a PYTHONPATH entry may leave the declared roots', GEN,
     'if os.path.islink(q) and not any(t == r or t.startswith(r + "/") for r in declared):', 'if False:'),
    ("UK the producers directory is listed before the fence check", GEN,
     '    for spec in a.tables:\n        path = spec.rpartition(":")[0]\n',
     '    sorted(Path(a.producers).glob("producer-*"))\n    for spec in a.tables:\n        path = spec.rpartition(":")[0]\n'),
    # the director, 2026-12-11: the first smoke STOPped at its preflight on NERSC's PYTHONPATH=/opt/nersc/pymon;
    # KEEP the gate, CLEAR the variable, and a new smoke work dir (change-only mutants)
    ("VN the login does not clear PYTHONPATH before its first python", GEN,
     r'''pid=$$"\n' + unset_pythonpath(UNSET_LOGIN), 1),''', r'''pid=$$"\n', 1),'''),
    ("VO the job script does not clear PYTHONPATH after its environment, before its first python", GEN,
     r'''     + unset_pythonpath(UNSET_AFTER_ENV), 1),''', r'''     , 1),'''),
    ("VP the job script's environment activation (conda, a python) runs with PYTHONPATH set", GEN,
     r'''     unset_pythonpath(UNSET_BEFORE_ENV) + 'source''', r'''     'source'''),
    ("VQ the unset text prints the receipt but leaves PYTHONPATH set", GEN,
     r'''            "unset PYTHONPATH\n")''', r'''            "\n")'''),
    ("VR the receipt line does not name the value removed", GEN,
     r'''printf \'PYTHONPATH removed {where}: [%s]\\n\' "$PYTHONPATH"''', r'''printf \'PYTHONPATH removed {where}\\n\''''),
    # read 19 (codex-school, medium, 2026-12-11): the one-line regression the reader found no test for
    ("VT an exported empty PYTHONPATH is receipted as none", GEN,
     r'''if [ -n "${{PYTHONPATH+x}}" ]''', r'''if [ -n "${{PYTHONPATH:-}}" ]'''),
    ("VS the first smoke's work dir is not recorded as used", GEN,
     '''"ensemble-refree-smoke-20261211"}''', '''}'''),
    ("CM the main pass's projection omits its second table's hashes", CAP,
     "HASH_S + MAIN_TABLE_HASH_S + member,", "HASH_S + member,"),
]


def git(mirror, *args):
    return subprocess.run(["git", "-C", str(mirror), *args], capture_output=True, text=True)


def run_tests(mirror):
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    r = subprocess.run([sys.executable, "-B", "test_refree_leg.py"], cwd=mirror / PKG, capture_output=True, text=True,
                       env=env, timeout=900)
    failed = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+) \(", r.stderr, re.M)))
    summary = (r.stderr.strip().splitlines() or ["(no output)"])[-1]
    return r.returncode, summary, failed


PIN_TEST = "test_every_inner_pin_is_the_blob_at_head"
#: a mutant removes its own anchor, so this test fails under every mutant: no kill counts by it
ANCHOR_TEST = "test_every_mutant_anchor_matches_once"


def regenerate(mirror):
    g = subprocess.run([sys.executable, "-I", "make_refree_leg.py"], cwd=mirror / PKG, capture_output=True, text=True)
    return None if g.returncode == 0 else f"generator refused: {(g.stdout + g.stderr).strip().splitlines()[-1]}"


def main():
    mirror, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    only = sys.argv[4].split(",") if len(sys.argv) == 5 and sys.argv[3] == "--only" else None
    if len(sys.argv) not in (3, 5) or (len(sys.argv) == 5 and only is None):
        raise SystemExit("usage: mutants_refree_leg.py <mirror> <out> [--only PREFIX,...]")
    chosen = [m for m in MUTANTS if only is None or any(m[0].startswith(p) for p in only)]
    if not chosen:
        raise SystemExit("REFUSED: --only selects no mutant")
    base = git(mirror, "rev-parse", "HEAD").stdout.strip()
    if git(mirror, "status", "--porcelain").stdout.strip():
        raise SystemExit("REFUSED: the mirror is not clean")
    lines = [f"mirror {mirror} base {base}; mutants: {len(chosen)} of {len(MUTANTS)}"
             + (f" (--only {','.join(only)})" if only else "")]
    rc, summary, failed = run_tests(mirror)
    lines.append(f"BASELINE rc={rc} {summary}")
    if rc != 0:
        out.write_text("\n".join(lines) + "\n")
        raise SystemExit("REFUSED: the baseline fails")
    killed = 0
    try:
        for name, rel, old, new in chosen:
            f = mirror / rel
            src = f.read_text()
            if src.count(old) != 1:
                lines.append(f"{name}: ANCHOR NOT FOUND ({src.count(old)} matches)")
                continue
            f.write_text(src.replace(old, new))
            err = regenerate(mirror)
            if err:                          # a refusal by the generator is not a behavioural kill (second read 2)
                lines.append(f"{name}: REFUSED AT GENERATION, NOT COUNTED ({err})")
            else:
                rc, summary, failed = run_tests(mirror)
                hit = [t for t in failed if t not in (PIN_TEST, ANCHOR_TEST)]
                killed += bool(hit)
                lines.append(f"{name}: {'KILLED' if hit else 'SURVIVED'} (rc={rc}; {summary}; failed: {', '.join(failed) or '-'})")
            git(mirror, "reset", "-q", "--hard", base)
            git(mirror, "clean", "-qfd", PKG)
    finally:
        git(mirror, "reset", "-q", "--hard", base)
    restored = git(mirror, "rev-parse", "HEAD").stdout.strip()
    clean = not git(mirror, "status", "--porcelain").stdout.strip()
    lines.append(f"SUMMARY {killed}/{len(chosen)} killed; mirror restored to {restored} clean={clean}")
    out.write_text("\n".join(lines) + "\n")
    print(lines[-1])
    return 0 if killed == len(chosen) and restored == base and clean else 1


if __name__ == "__main__":
    sys.exit(main())
