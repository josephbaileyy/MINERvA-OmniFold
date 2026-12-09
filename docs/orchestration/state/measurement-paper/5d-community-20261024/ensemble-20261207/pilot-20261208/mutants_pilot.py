"""Mutants of the ENSEMBLE pilot package: each removes or weakens one guard; test_pilot.py must fail on every one.

    python3 -B mutants_pilot.py [--out mutants-pilot.txt]

It works on a MIRROR, never the live tree: a temp directory holding a copy of this package at its repo path, the
worktree's .git file, and symlinks to the repo's nd-unfolding and setup_salloc_env.sh. The BASELINE (the mirror
unmutated) must pass first. After each mutation fill_pins.py refills the mirror's pins, so a mutant is not killed by
the pin check alone, then test_pilot.py runs. A mutant SURVIVES if the tests pass.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO)

MUTANTS = [
    ("R1 repeat may run on the main node", "run_pilot.py",
     'if not main_rec.get("node") or main_rec["node"] == record["node"]:', 'if not main_rec.get("node"):'),
    ("R2 bitwise files not compared", "run_pilot.py", "if pair[0] != pair[1]:", "if False:"),
    ("R3 lane cap 5", "run_pilot.py", "LANES = 4", "LANES = 5"),
    ("R4 rc 0 with verdict FAIL passes", "run_pilot.py",
     'ok &= rc == 0 and row["verdict"] == "PASS"', "ok &= rc == 0"),
    ("R5 committed inputs not re-hashed", "run_pilot.py",
     "        if sha256_file(Path(wrapper) / rel) != digest:", "        if False:"),
    ("R6 table digest not checked", "run_pilot.py", "        if hashlib.sha256(raw).hexdigest() != digest:",
     "        if False:"),
    ("R7 deferred attempts run", "run_pilot.py",
     '            if att.get("deferred"):\n                row["deferred"] = att["deferred"]\n                continue\n', ""),
    ("R8 repeat uses a changed main table", "run_pilot.py",
     'if sha256_file(table) != main_rec["table"]["sha256"]:', "if False:"),
    ("R9 product check_rerun ignored", "run_pilot.py",
     'if not res.get("pass") or res.get("meta_equal_minus_per_run") is not True:', "if False:"),
    ("G1 no fence check", "make_pilot_tables.py", "            if fenced(path, roots):", "            if False:"),
    ("G2 flux receipt digest not checked", "make_pilot_tables.py",
     'if flux_row is None or flux_row["sha256"] != FLUX_SHA:', "if flux_row is None:"),
    ("G3 code digests not compared", "make_pilot_tables.py", "        if got[path] != digest:", "        if False:"),
    ("G4 receipt digest not compared", "make_pilot_tables.py",
     'if row is None or row["sha256"] != digest:', "if row is None:"),
    ("L1 no iris gate", "pilot_login.sh", "BEGIN{exit !(t <= b/2)}", "BEGIN{exit 0}"),
    ("L2 no quota gate", "pilot_login.sh", '[ "$head" -ge "$NEED_KIB" ] ||', "true ||"),
    ("L3 main not held", "pilot_login.sh", "--parsable --hold ", "--parsable "),
    ("L4 time limit not enforced", "pilot_login.sh", '[ "$tl" = "TimeLimit=$TL" ] ||', "true ||"),
    ("L5 bound blobs not checked", "pilot_login.sh", '(cd "$W" && sha256sum -c "$PW/bound.sha256") ||', "true ||"),
    ("L6 queued enspilot job ignored", "pilot_login.sh",
     '[ "$(printf \'%s\\n\' "$sq" | awk -v j="${J}_" \'index($2, j) == 1\' | wc -l | tr -d \' \')" = "0" ] ||', "true ||"),
    ("L7 a stop after sbatch cancels nothing", "pilot_login.sh",
     '{ scancel "${JOBS[@]}"; echo "cancelled ${JOBS[*]}"; }', '{ echo "cancelled ${JOBS[*]}"; }'),
    ("L9 main job id not persisted", "pilot_login.sh",
     'JOBS+=("$main"); echo "$main" > "$PW/main.jobid" || stop "main.jobid"', 'JOBS+=("$main")'),
    ("L10 sacct start is a fixed date", "pilot_login.sh", "sacct -X -n -P -S now-14days ", "sacct -X -n -P -S 2026-11-04 "),
    ("L8 flux file not checked", "pilot_login.sh",
     '[ "$f" = "$FLUX_SHA" ] || stop', "true || stop"),
    ("C1 snapshot pin not compared", "connect_pilot.sh", '[ "${s%% *}" = "$3" ] ||', "true ||"),
    ("C2 cert gate removed", "connect_pilot.sh", '[ "$left" -ge $(( WALL + 900 )) ] ||', "true ||"),
    ("R10 two table entries accepted", "run_pilot.py", "    if len(with_table) != 1:", "    if not with_table:"),
    ("P1 reference digest not checked", "pilot_refs.py",
     'if h.hexdigest() != ref["sha256"] or sha256_file(target) != ref["sha256"]:', "if False:"),
    ("P2 reference size not checked", "pilot_refs.py",
     'if not info.isfile() or info.size != ref["bytes"]:', "if not info.isfile():"),
    ("P4 conflicting entries accepted", "pilot_refs.py",
     'if prev and (prev["sha256"], prev["bytes"]) != (ref["sha256"], ref["bytes"]):', "if False:"),
    ("X1 unmapped placeholder accepted", "make_lr_tables.py", '            if "$" in tok:', "            if False:"),
    ("X2 staged read not receipted", "make_lr_tables.py",
     '                if row is None or row["sha256"] != read["sha256"]:', "                if False:"),
    ("X3 fenced read accepted", "make_lr_tables.py",
     "            if mpt.fenced(path, roots):", "            if False:"),
    ("R11 table path not checked", "run_pilot.py",
     'if not re.fullmatch(r"table/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*", rel):', "if False:"),
    ("B1 blinding not checked for attempts", "run_pilot.py",
     "        check_blinding(att[\"attempt\"], fill(att[\"cmd\"], {**BLIND_DUMMIES, **values}), list(filled.values()), wrapper)\n",
     ""),
    ("B2 blinding ignores symlinks", "run_pilot.py",
     "for cand in (os.path.normpath(v), os.path.realpath(v)):", "for cand in (os.path.normpath(v),):"),
    ("B3 blinding skips the JSON files a cmd names", "run_pilot.py",
     "                if names_tape(s):", "                if False:"),
    ("B4 blinding not checked for the table step", "run_pilot.py",
     '        check_blinding("table", fill(', '        (lambda *x: None)("table", fill('),
    ("B5 a .tape component accepted off the staged root", "run_pilot.py",
     "        if TAPE_COMPONENT.search(v):\n            return True\n", ""),
    ("C3 launcher ignores a .tape hit in a table", "connect_pilot.sh",
     '[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: $rel names', 'true || { echo "REFUSED: blinding: $rel names'),
    ("C4 launcher does not compare the table digests", "connect_pilot.sh",
     '[ "${s%% *}" = "$want" ] || { echo "REFUSED: blinding:', 'true || { echo "REFUSED: blinding:'),
    ("C5 launcher does not scan the snapshot", "connect_pilot.sh",
     '[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: the login snapshot', 'true || { echo "REFUSED: blinding: the login snapshot'),
    ("C6 launcher accepts a snapshot binding no tables", "connect_pilot.sh",
     '[ -n "$rows" ] || { echo "REFUSED: blinding:', 'true || { echo "REFUSED: blinding:'),
    ("J1 job runs on an unclean deploy", "sbatch_pilot.sh",
     '[ "$h" = "$M" ] && [ -z "$st" ] || stop "the wrapper is not clean at M"', "true"),
    ("R12 the repeat may reuse the main job", "run_pilot.py",
     "if not all(jobs) or jobs[0] == jobs[1]:", "if not all(jobs):"),
    ("X4 an argv without {OUT} accepted", "make_lr_tables.py",
     'if sum("{OUT}" in tok for tok in argv) != 1:', "if False:"),
]

#: Not a mutant, as it would be EQUIVALENT: pilot_refs' O_EXCL on each reference. --dest is created by mkdir, which
#: refuses an existing directory, and entries() keeps one entry per member path, so no target can exist when it is
#: opened; O_TRUNC in its place behaves identically. The guard is kept as defence in depth.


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
    t = subprocess.run([py, "-B", str(pkg / "test_pilot.py")], capture_output=True, text=True, timeout=1800)
    tail = [l for l in t.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:", "Ran ", "OK", "FAILED"))]
    return t.returncode == 0, "; ".join(tail[-6:])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=HERE / "mutants-pilot.txt")
    a = ap.parse_args(argv)
    head = subprocess.run(["git", "-C", str(HERE), "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
    st = subprocess.run(["git", "-C", str(HERE), "status", "--porcelain", "--", "."], capture_output=True, text=True,
                        check=True)
    lines, survived = [f"HEAD {head.stdout.strip()} package porcelain=[{st.stdout.strip()}]"], 0
    with tempfile.TemporaryDirectory(prefix="pilot-mut-") as tmp:
        base = mirror(Path(tmp) / "base")
        ok, info = run(base)
        lines.append(f"BASELINE {'PASS' if ok else 'FAIL'}  {info}")
        if not ok:
            print("\n".join(lines))
            return 2
        for i, (name, rel, old, new) in enumerate(MUTANTS):
            pkg = mirror(Path(tmp) / f"m{i}")
            f = pkg / rel
            src = f.read_text()
            if src.count(old) != 1:
                lines.append(f"{name}: NOT APPLIED ({src.count(old)} matches)")
                survived += 1
                continue
            f.write_text(src.replace(old, new))
            ok, info = run(pkg)
            survived += ok
            lines.append(f"{name}: {'SURVIVED' if ok else 'killed'}  {info}")
            print(lines[-1], flush=True)
            shutil.rmtree(Path(tmp) / f"m{i}")
    lines.append(f"mutants={len(MUTANTS)} survived_or_unapplied={survived}")
    a.out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines[-1:]))
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
