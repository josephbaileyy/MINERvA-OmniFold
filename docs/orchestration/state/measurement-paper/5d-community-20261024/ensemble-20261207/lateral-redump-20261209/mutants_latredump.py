"""Mutants of the §8 lateral re-dump package: each removes or weakens one guard; test_latredump.py must fail on every
one.

    python3 -B mutants_latredump.py [--out mutants-latredump.txt] [--jobs 1] [--only R8 G4 ...]

It works on MIRRORS, never the live tree: a temp directory holding a copy of this package at its repo path, the
worktree's .git file, and symlinks to the repo's nd-unfolding and setup_salloc_env.sh (the tests read every other
committed file through `git show` at the table's commit). The BASELINE (a mirror unmutated) must pass first. After
each mutation fill_pins.py refills the mirror's pins, so a mutant is not killed by the pin check alone, then
test_latredump.py runs. A mutant SURVIVES if the tests pass. Each line names the tests that failed.

Every launcher (C*) mutant is also killed by the names-only diff against the pilot's launcher; the line shows whether
a behaviour test failed besides it.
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
RUN, GEN, LOGIN, JOB, CONN, FETCH = ("run_latredump.py", "make_latredump_tables.py", "latredump_login.sh",
                                     "sbatch_latredump.sh", "connect_latredump.sh", "latredump_fetch.sh")
CHK = "check_packing.py"

MUTANTS = [
    # --- the driver
    ("R1 repeat may run on the main node", RUN,
     'if not main.get("node") or main["node"] == record["node"]:', 'if not main.get("node"):'),
    ("R2 bitwise files not compared", RUN, "if pair[0] != pair[1]:", "if False:"),
    ("R3 lane cap 5", RUN, "LANES = 4", "LANES = 5"),
    ("R4 table digest not checked", RUN, "    if hashlib.sha256(raw).hexdigest() != digest:", "    if False:"),
    ("R5 C-INPUT not enforced", RUN, 'if rec["input_sha256"][p["path"]] != p["sha256"]:', "if False:"),
    ("R6 (i) ignores the dumper's printed digests", RUN,
     '"pass": bool(rc == 0 and npz and bkg and said.get("npz_sha256") == npz\n'
     '                                      and said.get("bkg_sha256") == bkg)}',
     '"pass": bool(rc == 0 and npz and bkg)}'),
    ("R7 background meta not tied to the signal npz", RUN, 'if meta["npz_sha256"] != npz:', "if False:"),
    ("R8 dump pass ignores a FAIL record", RUN,
     'ok &= steps[e]["rc"] == 0 and row.get("verdict") == "PASS"', 'ok &= steps[e]["rc"] == 0'),
    ("R9 dumps not re-hashed", RUN, ' or sha256_file(name, path, roots) != want:', ":"),
    ("R10 main accepts a failed dump pass", RUN, ' or rec.get("pass_all") is not True:', ":"),
    ("R11 (iv) accepts any relaxed pin", RUN, "allowed = changes == expected", "allowed = True"),
    ("R12 (iv) ignores the remade digest", RUN, '"remade": new[k]} for k in old',
     '"remade": ((changes or {}).get(k) or {}).get("remade")} for k in old'),
    ("R13 (iv) ignores C-BIND", RUN, 'all(f is True for f in flags) and allowed', "allowed"),       # re-anchored (delta read)
    ("R14 (iv) ignores the verdict", RUN, 'rec.get("verdict") == "PASS" and all(', 'all('),      # re-anchored (delta read)
    ("R15 repeat does not re-hash the main inputs", RUN, 'if sha256_file(f"{e} {key}", real, roots) != row["sha256"]:',
     "if False:"),
    ("R16 product check_rerun ignored", RUN,
     'if not res.get("pass") or res.get("meta_equal_minus_per_run") is not True:', "if False:"),
    ("R17 no fence check", RUN, '    if v.startswith("/") and fenced(v, roots, real):', "    if False:"),
    ("R18 no .tape check", RUN,
     "if TAPE_COMPONENT.search(v) or (real and TAPE_COMPONENT.search(real)):", "if False:"),
    ("R19 dumper digest not checked", RUN,
     'if sha256_file("dumper", prod / table["dumper"]["path"], roots, lex) != table["dumper"]["sha256"]:', "if False:"),
    ("R20 producer code set not checked", RUN, "        if sha256_file(rel, prod / rel, roots, lex) != digest:",
     "        if False:"),
    ("R21 cv npz receipt not checked", RUN,
     'if (st.st_size, st.st_mtime_ns) != (cv["size"], cv["mtime_ns"]):', "if False:"),
    ("R22 reference digest not checked", RUN,
     'if sha256_file(name, wrapper / e["reference"]["path"], roots, lex) != e["reference"]["sha256"]:', "if False:"),
    ("R23 a pass root may be reused", RUN,
     '    if os.path.lexists(root):\n        raise Refused(f"{root} exists: a pass root is never reused")\n'
     '    root.mkdir(parents=True)\n    for sub in subdirs:\n        (root / sub).mkdir()',
     '    root.mkdir(parents=True, exist_ok=True)\n    for sub in subdirs:\n        (root / sub).mkdir(exist_ok=True)'),
    ("R24 endpoint order not checked", RUN, "if names != list(ENDPOINTS):", "if sorted(names) != sorted(ENDPOINTS):"),
    ("R25 the repeat may reuse the main job", RUN, "if not all(jobs) or jobs[0] == jobs[1]:", "if not all(jobs):"),
    ("R26 c_repeat accepts one wrapper node", RUN,
     'if not all(row["nodes"]) or row["nodes"][0] == row["nodes"][1]:', 'if not all(row["nodes"]):'),
    ("R27 source outside the CFS copy dir accepted", RUN,
     'if not e["source"]["path"].startswith(table["cfs_dir"] + "/"):', "if False:"),
    ("R28 a non-zero wrapper rc passes", RUN,
     'ok &= steps[e]["rc"] == 0 and row["test_iv"]["pass"]', 'ok &= row["test_iv"]["pass"]'),
    ("R29 a failed table step goes on", RUN,
     'if any(record["endpoints"][e]["table"]["sha256"] is None for e in ENDPOINTS):', "if False:"),
    ("R30 repeat accepts another pass's record", RUN,
     'if main.get("pass") != "main" or main.get("table") != ref:', "if False:"),
    ("R31 a fence of another size accepted", RUN,
     '    if len(roots) != 36:\n        raise Refused(f"the fence lists {len(roots)} protected paths, not 36")\n'
     '    return roots\n\n\ndef fenced', '    return roots\n\n\ndef fenced'),
    ("R32 (iv) takes the wrapper's word for the bits", RUN, ' and bits == {"xsec_flat": True, "shape": True})}', ")}"),
    ("R33 the dump argv is not checked against the pins", RUN, " or dict(zip(flags, values)) != want:", ":"),
    ("R34 a dump output may be a symlink", RUN, "if not stat.S_ISREG(st.st_mode):", "if False:"),
    ("R35 the repeat runs after a failed main", RUN, 'if main.get("pass_all") is not True or not all(', "if False and not all("),
    ("R36 the login preflight looks CFS up", RUN,
     '(walk(name, v, lexical, follow_last) if v.startswith("/") and not under(v, lexical)',
     '(walk(name, v, (), follow_last) if v.startswith("/")'),
    ("R37 dump_one skips the compute-node fence", RUN, "            check_path(a.endpoint, tok, roots)", "            pass"),
    ("R38 dump outputs are not fenced before hashing", RUN,
     "        return sha256_file(name, path, roots)", "        return " + 'hashlib.sha256(open(path, "rb").read()).hexdigest()'),
    ("R39 C-BIND shape flag not required", RUN, 'bind.get("captured_shape_equals_remade"))', 'True)'),
    # --- codex delta read (read-codex-school-2): its two BLOCKERs, the lesser fixes, and its missing mutant
    ("R40 login resolution follows a link into CFS", RUN,
     "(walk(name, v, lexical, follow_last) if", "((os.path.realpath(v), True) if"),       # re-anchored (cov2d review)
    ("R41 (iv) opens the product unfenced", RUN,
     "open_input(name, product, roots) as pf", 'open(product, "rb") as pf'),            # re-anchored (cov2d review)
    ("R42 C-BIND flags compared with ==", RUN, "all(f is True for f in flags)", "flags == (True, True, True)"),
    ("R43 dump outputs hashed before the rc", RUN, "    if rc != 0:\n        return None\n    try:", "    try:"),
    ("R44 same_bits is tolerant", RUN, "a.tobytes() == b.tobytes()", "bool(__import__('numpy').allclose(a, b))"),
    ("R45 C-REPEAT opens files unfenced", RUN,
     "pair = [sha256_file(name, first / rel, roots), sha256_file(name, again / rel, roots)]",
     "pair = [" + 'hashlib.sha256(open(first / rel, "rb").read()).hexdigest()' + ", " + 'hashlib.sha256(open(again / rel, "rb").read()).hexdigest()' + "]"),
    # --- cov2d's fence review of 34f8cf2d: the walk past a missing component; every open through open_input
    ("R46 the walk ends at a missing component", RUN, "            cur, exists = nxt, False\n            continue",
     "            return os.path.join(nxt, *todo), False"),
    ("R47 the checkouts resolved with resolve()", RUN,
     'wrapper, prod = (Path(walk(n, p, lex)[0]) for n, p in (("--wrapper", a.wrapper), ("--producer", a.producer)))',
     "wrapper, prod = Path(a.wrapper).resolve(), Path(a.producer).resolve()"),
    ("R48 a file read through a final link", RUN,
     'its lstat)."""\n    path = absolute(path)\n    real, exists = fence_one(name, path, roots, lexical, follow_last=False)',
     'its lstat)."""\n    path = absolute(path)\n    real, exists = fence_one(name, path, roots, lexical, follow_last=True)'),
    ("R49 the run record read through a linked <E>", RUN, '        d = checked_dir("run record", out, roots)',
     "        d = Path(out)"),
    ("R50 the repeat takes a record-named path outside the main root", RUN,
     "                if not under(real, [str(main_root)]):", "                if False:"),
    ("R51 the table read past open_input", RUN,
     '    raw = read_input("--table", real, (), CFS)         # hashed and parsed from the same bytes',
     "    raw = Path(real).read_bytes()"),
    ("R52 the DVS spelling of CFS dropped", RUN, 'CFS = ("/global/cfs", "/dvs_ro/cfs")', 'CFS = ("/global/cfs",)'),
    ("R53 a dump record read past open_input", RUN,
     '            row = json.loads(read_input(e, root / "records" / f"{e}.json", roots))',
     '            row = json.loads((root / "records" / f"{e}.json").read_text())'),
    # --- cov2d's re-review of 5bd6270b: '..' before the walk; a pattern's directory checked before it is listed
    ("R54 a '..' component walked by spelling", RUN, '    if ".." in Path(os.fspath(path)).parts:', "    if False:"),
    ("R55 a pattern's directory listed unchecked", RUN,
     "    d = checked_dir(name, base / dirpart, roots) if dirpart else base", "    d = base / dirpart if dirpart else base"),
    ("R56 a wildcard directory part accepted", RUN, '    if not leaf or any(ch in dirpart for ch in "*?["):',
     "    if not leaf:"),
    ("R57 an absolute pattern accepted", RUN, '    if pattern.startswith("/") or "**" in leaf:', '    if "**" in leaf:'),
    ("R58 a ** leaf accepted", RUN, '    if pattern.startswith("/") or "**" in leaf:', '    if pattern.startswith("/"):'),
    ("J9 a failed read-back's output trusted", JOB, '      if js=$(scontrol show job "$REPEAT"); then',
     '      if js=$(scontrol show job "$REPEAT"; true); then'),
    ("J10 hostnames' failed output trusted", JOB, '2>/dev/null) || exc=', '2>/dev/null) || true'),
    ("J11 main goes on after a failed cancel", JOB,
     'else stop "CANCEL FAILED rc=$? for $REPEAT: it could run on this node"; fi', 'else echo "CANCEL FAILED rc=$? for $REPEAT"; fi'),
    ("F3 fetch trusts a failed sha256sum's digest", FETCH, 'd=$(sha256sum "$PW/$rel") || d=FAILED; d=${d%% *}',
     'd=$(sha256sum "$PW/$rel"); d=${d%% *}'),
    ("F4 fetch ignores a failed sort", FETCH, '''sorted=$(printf '%s\\n' "$list" | sort) || { fail "sort rc $?"; sorted=; }''',
     '''sorted=$(printf '%s\\n' "$list" | sort)'''),
    # --- main 62943843 (2026-12-10): the wrapper's --input-root (RealWrapperRoots replays each argv through the real
    #     ensemble_data's allowed-roots check)
    ("IR1 the dumps are not an input root", RUN, '    roots = [Path(a.dumps).resolve() / "dumps"]', "    roots = []"),
    ("IR2 the repeat's argv.json root not declared", RUN, '    if a.which == "repeat":\n        roots.append(',
     '    if False:\n        roots.append('),
    ("IR3 no input root on the wrapper's command", RUN, '"--table", str(table_path), *input_roots(a)]',
     '"--table", str(table_path)]'),
    ("IR4 the repeat's input root names another directory", RUN,
     'roots.append(Path(a.main_root).resolve() / "inputs")', 'roots.append(Path(a.main_root).resolve() / "nonesuch")'),
    # --- the GPU step launcher (job 62951480: steps without --gres=none took all four GPUs and ran one at a time)
    ("P1 the default GPU launcher lacks --gres=none", RUN,
     'SRUN_GPU = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G", GRES_NONE]',
     'SRUN_GPU = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G"]'),
    ("P2 parse accepts a GPU launcher without --gres=none", RUN,
     "    if a.srun_gpu and GRES_NONE not in a.srun_gpu:", "    if False:"),
    # --- the fetch's packing check
    ("K1 a step holding GPUs passes", CHK, 'if "gres/gpu" in r["AllocTRES"]:', "if False:"),
    ("K2 tolerance 6 s", CHK, "TOL_S = 5", "TOL_S = 6"),
    ("K3 a partial wave passes", CHK, "if len(present) != len(members):", "if False:"),
    ("K4 a missing wave passes in an ended job", CHK, "if state not in LIVE:", "if False:"),
    ("K11 a partial wave in a live job always counts as starting", CHK,
     "if state in LIVE and all(young(steps[m]) for m in present):", "if state in LIVE:"),
    ("K12 a partial wave in an ended job counts as starting", CHK,
     "if state in LIVE and all(young(steps[m]) for m in present):", "if all(young(steps[m]) for m in present):"),
    ("K13 every step is young", CHK, 'return 0 <= int(row.get("ElapsedRaw", "")) <= TOL_S', "return True"),
    ("K14 a FAILED job's missing wave is not reached", CHK, 'LIVE = ("RUNNING", "COMPLETING",',
     'LIVE = ("FAILED", "RUNNING", "COMPLETING",'),
    ("J12 the job script empties the GPU launcher", JOB, '--pass main --wrapper "$W"',
     "--pass main --srun-gpu-json '[]' --wrapper \"$W\""),
    ("K5 nothing checked is a pass", CHK, "if ok and not checked:", "if False:"),
    ("K6 a foreign step passes", CHK, "for extra in sorted(set(steps) - expected):", "for extra in []:"),
    ("K7 lane count 5", CHK, "LANES = 4  ", "LANES = 5  "),
    ("K8 a spread equal to the tolerance fails", CHK, "good = spread <= TOL_S", "good = spread < TOL_S"),
    ("K9 a running job is skipped", CHK, 'PENDING = ("PENDING",)', 'PENDING = ("PENDING", "RUNNING")'),
    ("K10 the table steps are not checked", CHK, '"enslat_main": ("table-", "")', '"enslat_main": ("",)'),
    # --- the generator
    ("G1 no fence check", GEN, '            if path.startswith("/") and fenced(path, roots):', "            if False:"),
    ("G2 fence digest not checked", GEN, "if hashlib.sha256(raw).hexdigest() != FENCE_SHA:", "if False:"),
    ("G3 dump operands not compared", GEN, "    if ops != want:", "    if False:"),
    ("G4 unfold fixed operands not compared", GEN, "if tuple(fixed) != UNFOLD_FIXED:", "if False:"),
    ("G5 unfold not tied to its dump", GEN,
     'if (pairs["--npz"], pairs["--bkg"]) != (ops["--out"], ops["--out-bkg"]):', "if False:"),
    ("G6 CFS/merged/inventory sha256s not one value", GEN,
     "if sha is None or merged.get(base) != sha or inv_row is None or inv_row[5] != sha:", "if sha is None:"),
    ("G7 latunf pins not tied to the reference", GEN,
     'if (pins["--expect-npz-sha256"], pins["--expect-bkg-sha256"]) != (meta["input_npz_sha256"], meta["bkg_dump_sha256"]):',
     "if False:"),
    ("G8 roster row not required", GEN, "        if len(hit) != 1:", "        if False:"),
    ("G9 code digests not compared", GEN, "        if got[path] != digest:", "        if False:"),
    ("G10 wrapper ess pins not compared", GEN, "        if got[rel] != pins[rel]:", "        if False:"),
    ("G11 --mcfile default not tied to :202", GEN,
     "if len(hits) != 1 or cited is None or cited[1] != hits[0]:", "if len(hits) != 1:"),
    ("G12 INPUTS row not checked", GEN,
     'if row["input_path"] != default or row["producer_read"] != f"{DUMPER}:157" or not HEX64.fullmatch(row["sha256"]):',
     "if False:"),
    ("G13 cv receipt digest not compared", GEN, "if len(hits) != 1 or hits[0][4] != CV_SHA:", "if len(hits) != 1:"),
    ("G14 roster digest not checked", GEN, "if hashlib.sha256(raw).hexdigest() != ROSTER_SHA:", "if False:"),
    ("G15 copy.log match not required", GEN, 'if "SHA256 MATCH: 10 active + 2 npz" not in log:', "if False:"),
    ("G16 stage.json pins not compared", GEN,
     'and stage["pin"] == stage["copy_reread_sha256"] == stage["digest_through_noatime_open"] == row["sha256"]',
     "and True"),
    # --- the login step
    ("L1 no CPU reserve gate", LOGIN, "BEGIN{exit !(b - t >= r)}", "BEGIN{exit 0}"),
    ("L2 no GPU gate", LOGIN, "BEGIN{exit !(t <= b/2)}", "BEGIN{exit 0}"),
    ("L3 no quota gate", LOGIN, '[ "$head" -ge "$NEED_KIB" ] ||', "true ||"),
    ("L4 dump not held", LOGIN, "--parsable --hold ", "--parsable "),
    ("L5 time limit not enforced", LOGIN, '[ "$got" = "TimeLimit=$tl" ] ||', "true ||"),
    ("L6 bound blobs not checked", LOGIN, '(cd "$W" && sha256sum -c "$PW/bound.sha256") ||', "true ||"),
    ("L7 queued enslat job ignored", LOGIN,
     '[ "$nq" = "0" ] || stop "an ${J}_ job is queued or running"', 'true'),
    ("L8 a stop after sbatch cancels nothing", LOGIN,
     'if scancel "${JOBS[@]}"; then', 'if true; then'),
    ("L9 unended cov2d job ignored", LOGIN, '[ -z "$cv" ] ||', "true ||"),
    ("L10 preflight result ignored", LOGIN, '--table "$W/$TSPEC") || stop "the preflight"', '--table "$W/$TSPEC") || true'),
    ("L11 main not after the dump", LOGIN, '--dependency="afterany:$dump" ', ""),
    ("L12 repeat not after main", LOGIN, '--dependency="afterany:$main" ', ""),
    ("L13 table producer not compared", LOGIN, '[ "$tp" = "$PRODUCER" ] ||', "true ||"),
    ("L14 sacct start is a fixed date", LOGIN, "sacct -X -n -P -S now-14days ", "sacct -X -n -P -S 2026-11-04 "),
    ("L15 empty bound list accepted", LOGIN, '[ -s "$PW/bound.sha256" ] ||', "true ||"),
    ("L16 job script copy not checked", LOGIN,
     '[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$JOB" | cut -d\' \' -f1)" = "$want" ] ||', "true ||"),
    ("L17 table digest not checked at login", LOGIN,
     '[ "$(cd "$W" && sha256sum "${TSPEC%:*}" | cut -d\' \' -f1)" = "${TSPEC##*:}" ] ||', "true ||"),
    ("L18 dump never released", LOGIN, 'scontrol release "$dump" || stop "release $dump"', "true"),
    ("L19 dump job id not persisted", LOGIN,
     'JOBS+=("$dump"); echo "$dump" > "$PW/dump.jobid" || stop "dump.jobid"', 'JOBS+=("$dump")'),
    # --- the job script
    ("L20 a non-number charged field reads as 0", LOGIN, 'cbal=$(echo "$crow" | awk "NF>=5 && \\$4 ~ $NUM && ',
     'cbal=$(echo "$crow" | awk "NF>=5 && '),
    ("L21 the CPU balance is not validated", LOGIN,
     '[[ $cbal =~ ^-?[0-9]+\\.[0-9]$ ]] || stop "could not read the m3246 balance"', 'true'),
    ("L22 a failed cancel reads as cancelled", LOGIN,
     'else echo "CANCEL FAILED rc=$? for ${JOBS[*]}: check squeue by hand"; fi', 'fi'),
    ("J1 job runs on an unclean deploy", JOB, '[ "$h" = "$M" ] && [ -z "$st" ] || stop "the wrapper is not clean at M"',
     "true"),
    ("J2 dump pass without pyroot", JOB, "python3 -c 'import ROOT' > /dev/null 2>&1 || stop", "true || stop"),
    ("J3 two producer worktrees accepted", JOB, '[ "$n" -eq 1 ] ||', "true ||"),
    ("J4 job does not check the bound blobs", JOB, '(cd "$W" && sha256sum -c --quiet "$PW/bound.sha256") ||', "true ||"),
    ("J5 environment version not checked", JOB, 'case "$(python3 -V 2>&1)" in *3.11*) ;;',
     'case "$(python3 -V 2>&1)" in *) ;;'),
    ("J6 main runs with no repeat job id", JOB, 'stop "no repeat job id in $PW/repeat.jobid"', "true"),
    # --- the launcher
    ("J7 main goes on when the exclusion fails, repeat not cancelled", JOB,
     'if scancel "$REPEAT"; then echo "cancelled $REPEAT"', 'if true; then echo "cancelled $REPEAT"'),
    ("J8 exclusion not read back", JOB, '! printf \'%s\\n\' "$exc" | grep -qxF "$SLURMD_NODENAME"', 'false'),
    ("F1 fetch prints an empty manifest digest", FETCH,
     '[[ $d =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $rel"; continue; }', 'true'),
    ("F2 fetch prints an empty file digest", FETCH,
     '[[ $d =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $1"; d=UNREAD; }', 'true'),
    ("C1 snapshot pin not compared", CONN, '[ "${s%% *}" = "$3" ] ||', "true ||"),
    ("C2 cert gate removed", CONN, '[ "$left" -ge $(( WALL + 900 )) ] ||', "true ||"),
    ("C3 launcher ignores a .tape hit in a table", CONN,
     '[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: $rel names', 'true || { echo "REFUSED: blinding: $rel names'),
    ("C4 launcher does not compare the table digests", CONN,
     '[ "${s%% *}" = "$want" ] || { echo "REFUSED: blinding:', 'true || { echo "REFUSED: blinding:'),
    ("C5 launcher does not scan the snapshot", CONN,
     '[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: the login snapshot', 'true || { echo "REFUSED: blinding: the login snapshot'),
    ("C6 launcher accepts a snapshot binding no tables", CONN,
     '[ -n "$rows" ] || { echo "REFUSED: blinding:', 'true || { echo "REFUSED: blinding:'),
    ("C7 no AC power gate", CONN, '*) echo "REFUSED: not on AC power"; exit 3 ;;', "*) ;;"),
    ("C8 no cov2d token lock", CONN, '[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" ||', "true ||"),
    ("C9 launcher sha not compared to the GO", CONN, '[ "${l%% *}" = "$GOSHA" ] ||', "true ||"),
]

#: Not mutants, as each would be EQUIVALENT under the passes as launched: dump_one's C-FRESH check (its dumps dir is
#: made fresh by the dump pass's new_root, so no output can pre-exist) and the login's `[ -e "$PW" ]` refusal (the
#: exclusive `mkdir "$PW"` after the gates refuses the same case). Both are kept as defence in depth.


def mirror(root):
    dst = root / "repo"
    (dst / REL).parent.mkdir(parents=True)
    shutil.copytree(HERE, dst / REL, ignore=shutil.ignore_patterns("__pycache__", "mutants-*.txt"))
    shutil.copy(REPO / ".git", dst / ".git") if (REPO / ".git").is_file() else os.symlink(REPO / ".git", dst / ".git")
    for name in ("nd-unfolding", "setup_salloc_env.sh"):
        os.symlink(REPO / name, dst / name)
    return dst / REL


def run(pkg):
    py = sys.executable
    fill = subprocess.run([py, "-I", "-B", str(pkg / "fill_pins.py")], capture_output=True, text=True)
    if fill.returncode:
        return False, "fill_pins: " + fill.stdout + fill.stderr
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    t = subprocess.run(["nice", "-n", "19", py, "-B", str(pkg / "test_latredump.py")], capture_output=True, text=True,
                       timeout=1800, env=env)
    fails = [l.split(" (")[0] for l in t.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
    tail = [l for l in t.stderr.splitlines() if l.startswith(("Ran ", "OK", "FAILED"))]
    return t.returncode == 0, "; ".join(fails + tail[-2:])


def one(tmp, i, mutant):
    name, rel, old, new = mutant
    pkg = mirror(tmp / f"m{i}")
    try:
        f = pkg / rel
        src = f.read_text()
        if src.count(old) != 1:
            return name, None, f"NOT APPLIED ({src.count(old)} matches)"
        f.write_text(src.replace(old, new))
        ok, info = run(pkg)
        return name, ok, info
    finally:
        shutil.rmtree(tmp / f"m{i}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=HERE / "mutants-latredump.txt")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--only", nargs="+", help="run only the mutants with these ids (R8 G4 ...)")
    a = ap.parse_args(argv)
    chosen = [m for m in MUTANTS if not a.only or m[0].split()[0] in a.only]
    if a.only and len(chosen) != len(set(a.only)):
        ap.error("an --only id names no mutant")
    head = subprocess.run(["git", "-C", str(HERE), "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
    st = subprocess.run(["git", "-C", str(HERE), "status", "--porcelain", "--", "."], capture_output=True, text=True,
                        check=True)
    lines, survived = [f"HEAD {head.stdout.strip()} package porcelain=[{st.stdout.strip()}]"
                       + (f" only={' '.join(a.only)}" if a.only else "")], 0
    with tempfile.TemporaryDirectory(prefix="latredump-mut-") as tmp:
        tmp = Path(tmp)
        ok, info = run(mirror(tmp / "base"))
        lines.append(f"BASELINE {'PASS' if ok else 'FAIL'}  {info}")
        print(lines[-1], flush=True)
        if not ok:
            a.out.write_text("\n".join(lines) + "\n")
            return 2
        with ThreadPoolExecutor(a.jobs) as pool:
            for name, ok, info in pool.map(lambda im: one(tmp, *im), enumerate(chosen)):
                survived += ok is not False
                verdict = "NOT APPLIED" if ok is None else "SURVIVED" if ok else "killed"
                lines.append(f"{name}: {verdict}  {info}")
                print(lines[-1], flush=True)
    lines.append(f"mutants={len(chosen)} survived_or_unapplied={survived}")
    a.out.write_text("\n".join(lines) + "\n")
    print(lines[-1])
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
