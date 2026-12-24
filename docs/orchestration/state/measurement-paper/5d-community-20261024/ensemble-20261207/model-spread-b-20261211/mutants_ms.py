"""Mutation check of test_ms.py: one planted defect per derivation or refusal line of make_ms.py.

Each mutation edits make_ms.py IN PLACE (one or more exact, once-only anchors), regenerates the package with the
mutated generator (a generation that refuses is recorded, and the suite still runs), then runs the WHOLE suite,
``test_ms.py``. Its exit status alone decides the case: KILLED if it is nonzero, SURVIVED if it is zero. A mutated
source that does not compile is INVALID. Every file of this directory is snapshotted first and restored byte for byte
after each mutation, and again at exit. Exit 0 only if:
* the unmutated suite runs EXPECTED_TESTS tests and passes (the baseline);
* every mutation is killed;
* the package is restored, and ``make_ms.py --check`` is OK.

Run it in a disposable checkout (the hub VM's detached worktree), never in the live tree:

    python3 -I -B mutants_ms.py

Lines left out, with the reason:
* ``derive``'s reads-carry-over refusal (``a["reads"][rd_new] != sha_new or len(...)``) cannot fire once the
  ratio-read refusal above it has passed. A mutant there is equivalent.
* ``main``'s "wrote a period table" refusal: final-members' build writes no period table when PERIOD does not exist,
  so a mutant there is equivalent.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GEN, TEST = HERE / "make_ms.py", HERE / "test_ms.py"
EXPECTED_TESTS = 36
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

# (label, [(old, new), ...]) on make_ms.py; every old must occur exactly once in the source as the edits stand
MUTATIONS = [
    ("tasks.tsv arm/rung/features unchecked",
     [('if (rung, arm, features) != ("L-5D-PV", "e", "all") or mode not in TEMPLATE', "if mode not in TEMPLATE")]),
    ("tasks.tsv job unchecked", [(' or job not in ("J1", "J5"):', ":")]),
    ("tasks.tsv name-vs-vertex unchecked",
     [("""if task != f"L-5D-PV_e_{'closure_' if mode == 'closure' else ''}{vertex}":""", "if False:")]),
    ("tasks.tsv order unchecked", [("if tuple(r[0] for r in rows) != TASKS:", "if False:")]),
    ("template producer unchecked", [(' or a["producer_commit"] != PRODUCER', "")]),
    ("template class unchecked", [('or doc["classes"].get(att) != CLASS or a["cmd"]', 'or a["cmd"]')]),
    ("no --closure check anywhere",
     [(' or a["cmd"].count("--closure") != (mode == "closure")\n', "\n"),
      ('if cmd.count("--closure") != (mode == "closure"):', "if False:")]),
    ("template ratio read not tied to prep",
     [('if len(rd_old) != 1 or tpl["reads"][rd_old[0]] != prep[f"./ratios/L-5D-PV/{tpl_vertex}.json"]:',
       "if len(rd_old) != 1:")]),
    ("the new ratio path keeps the template's vertex",
     [('rd_new = rd_old[: -len(f"{tpl_vertex}.json")] + f"{vertex}.json"', "rd_new = rd_old")]),
    ("the new ratio digest is the template's vertex's",
     [('prep[f"./ratios/L-5D-PV/{vertex}.json"]\n    cmd = list', 'prep[f"./ratios/L-5D-PV/{tpl_vertex}.json"]\n    cmd = list')]),
    ("cmd token counts unchecked", [("if mft.count(cmd, old) != n:", "if False:")]),
    ("the task name is not replaced in cmd", [("t.replace(tpl_task, task) if tpl_task in t else", "t if tpl_task in t else")]),
    ("the reference size is off by one", [("int(pvl[1][key])", "int(pvl[1][key]) + 1")]),
    ("the fence check is skipped", [("if mft.mpt.fenced(path, roots):", "if False:")]),
    ("the new ratio read is not fence-tested", [("for path in (rd_new, mft.PVL_TAR):", "for path in (mft.PVL_TAR,):")]),
    ("the attempt name keeps the prefix", [('name = "ms_" + task.removeprefix("L-5D-PV_e_")', 'name = "ms_" + task')]),
    ("every row in wave 2", [("wave=WAVE[mode],", "wave=2,")]),
    ("the stop file keeps the template's task", [('stop_file=tpl["stop_file"].replace(tpl_task, task),', 'stop_file=tpl["stop_file"],')]),
    ("the repeat record keeps the template's task",
     [('"record": tpl["repeat"]["record"].replace(tpl_task, task)', '"record": tpl["repeat"]["record"]')]),
    ("the reference member keeps its leading slash", [('"member": key.lstrip("/")', '"member": key')]),
    ("the roster's sha unchecked", [("if sha(raw) != ROSTER_SHA:", "if False:")]),
    ("the roster's content filter dropped",
     [('if r["ensemble"] == CLASS and r["content"] == "fine-grid unfold"]', 'if r["ensemble"] == CLASS]')]),
    ("the roster's names unchecked",
     [('if len(out) != len(rows) or sorted(out) != sorted(f"{t}.npz" for t in TASKS):', "if len(out) != len(rows):")]),
    ("the archive log unchecked", [('raise Refused(f"the archive log does not name {mft.PVL_TAR}")', "pass")]),
    ("the archive-vs-template cross-check skipped",
     [('if pvl[0][mft.PRODUCTS + task + ".npz"] != by[att]["reference_tape"]["sha256"]:', "if False:")]),
    ("the table is not compared with the roster", [("if got != want:", "if False:")]),
    ("the lanes are not checked", [('if sum(a["wave"] == wave for a in attempts) > LANES:', "if False:")]),
    ("the smoke runs in wave 3", [('a["wave"] = 2', 'a["wave"] = 3')]),
    ("the smoke takes the closures too",
     [('if a["attempt"] in SMOKE_ROSTER]', 'if a["attempt"] in SMOKE_ROSTER or a["wave"] == 3]')]),
    ("the smoke roster order unchecked", [('if [a["attempt"] for a in smoke["attempts"]] != list(SMOKE_ROSTER):', "if False:")]),
    ("a submit needs no smoke", [('"SUBMIT", "regular", "2.0", "01:00:00", ("smoke",)),', '"SUBMIT", "regular", "2.0", "01:00:00", ()),')]),
    ("the smoke runs on regular", [('"SMOKE", "debug", "1.0", "00:30:00"', '"SMOKE", "regular", "1.0", "00:30:00"')]),
    ("a reused work dir is accepted", [("if set(pws) & (FM_PWS |", "if False and set(pws) & (FM_PWS |")]),
    ("the period TABLES lines need not be empty",
     [("""if len(lines) != 3 or any(ln.split("=", 1)[1] != '""\\n' for ln in lines):""", "if len(lines) != 3:")]),
    ("the submit-p line need not exist", [("if len(sp) != 1:", "if False:")]),
    ("the period TABLES lines are kept", [('*((ln, "", 1) for ln in lines + sp),', '*((ln, "", 1) for ln in sp),')]),
    ("the launcher sends final-members' fetch",
     [('"\\nSL=$HERE/login_ms.sh\\nSF=$HERE/fetch_ms.sh\\n", 1),', '"\\nSL=$HERE/login_ms.sh\\nSF=$HERE/fetch_f.sh\\n", 1),')]),
    ("the blinding scan omits this package's tables",
     [("""         f'|| index($2, "/{REL.split("/")[-1]}/tables/"))', 1),""", """         ')', 1),""")]),
    ("--check ignores a drifted table or copy", [("if a.check and drift:", "if False:")]),
]


def run(*args):
    return subprocess.run([sys.executable, "-I", "-B", *map(str, args)], capture_output=True, text=True, cwd=HERE,
                          env=ENV)


def snapshot():
    return {p: p.read_bytes() for p in sorted(HERE.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def restore(snap):
    for p in sorted(HERE.rglob("*"), reverse=True):
        if p.is_file() and p not in snap and "__pycache__" not in p.parts:
            p.unlink()
    for p, b in snap.items():
        if not p.exists() or p.read_bytes() != b:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b)


def ran(stderr):
    m = re.search(r"^Ran (\d+) tests? in ", stderr, re.M)
    return int(m[1]) if m else None


def main():
    snap = snapshot()
    src = GEN.read_text()
    ok = True
    counts = {"KILLED": 0, "SURVIVED": 0, "INVALID": 0}
    try:
        base = run(TEST)
        n = ran(base.stderr)
        base_ok = base.returncode == 0 and n == EXPECTED_TESTS
        print(f"BASELINE {'PASS' if base_ok else 'FAIL'} rc={base.returncode} ran={n} expected={EXPECTED_TESTS}")
        if not base_ok:
            print(base.stderr[-3000:])
            return 1
        for label, edits in MUTATIONS:
            mutated = src
            for old, new in edits:
                if mutated.count(old) != 1:
                    raise SystemExit(f"mutation anchor found {mutated.count(old)} times, not once: {label}: {old!r}")
                mutated = mutated.replace(old, new)
            try:
                compile(mutated, str(GEN), "exec")
            except SyntaxError as e:
                counts["INVALID"] += 1
                ok = False
                print(f"INVALID  {label}  ({e})")
                continue
            try:
                GEN.write_text(mutated)
                g = run(GEN)
                note = "" if g.returncode == 0 else " (generation refused)"
                t = run(TEST)
            finally:
                restore(snap)
            verdict = "KILLED" if t.returncode != 0 else "SURVIVED"
            counts[verdict] += 1
            ok &= verdict == "KILLED"
            print(f"{verdict:8} rc={t.returncode} ran={ran(t.stderr)} {label}{note}")
        print(f"MUTANTS killed={counts['KILLED']} survived={counts['SURVIVED']} invalid={counts['INVALID']} "
              f"of {len(MUTATIONS)}")
    finally:
        restore(snap)
    same = snapshot() == snap
    chk = run(GEN, "--check")
    print(f"RESTORED {'OK' if same else 'DIFFERS'}; make_ms --check: {chk.stdout.strip()}")
    return 0 if ok and same and chk.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
