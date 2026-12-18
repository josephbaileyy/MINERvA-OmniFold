"""Mutation harness for verify_ll5d_class_new.py (the LL5D set-new (B) caller). Each mutant is applied to a COPY of the
tool in a fresh temporary mirror of the repository: this package directory holds copies of the tool, its tests and the
rerun caller it imports (verify_ll5d_class.py); every other entry of ensemble-20261207/ is a symlink to this checkout,
read only (the class verifier, the launch package and its committed chain). The tests must pass on the unmutated copy
and fail on every mutant. Each pattern must occur exactly once in the tool. Derived from mutants_verify_ll5d_class.py.

Run: python3 -I -B mutants_verify_ll5d_class_new.py   (exit 0 iff the baseline passes and every mutant is killed)"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]
TOOL, TESTS, RERUN = "verify_ll5d_class_new.py", "test_verify_ll5d_class_new.py", "verify_ll5d_class.py"
EXPECTED_TESTS = 98

MUTANTS = (
    ("plan sha not the GO's", "    if pre[\"plan\"][\"sha256\"] != expect_plan_sha256:\n", "    if False:\n"),
    ("preflight not checked", "    if not (pre.get(\"schema\") == rc.RUN_SCHEMA and pre.get(\"pass\") == \"preflight\" and pre.get(\"set\") == SET\n",
     "    if False and not (pre.get(\"schema\") == rc.RUN_SCHEMA and pre.get(\"pass\") == \"preflight\" and pre.get(\"set\") == SET\n"),
    ("members_per_task guessed", "    if not (isinstance(per, int) and not isinstance(per, bool) and per >= 1):\n",
     "    if not isinstance(per, int):\n        per = 1\n    if False:\n"),
    ("preflight n_tasks unchecked", "    if rc.obj(pre.get(\"plan_summary\")).get(\"n_tasks\") != n_tasks:\n", "    if False:\n"),
    ("pw name unchecked", "    if PW_RE.fullmatch(pw.name) is None or os.path.lexists(pw / \"ENS-DEBUG-PW.json\"):",
     "    if os.path.lexists(pw / \"ENS-DEBUG-PW.json\"):"),
    ("debug marker unchecked", "    if PW_RE.fullmatch(pw.name) is None or os.path.lexists(pw / \"ENS-DEBUG-PW.json\"):",
     "    if PW_RE.fullmatch(pw.name) is None:"),
    ("relative out accepted", "    if not out.is_absolute():\n", "    if False:\n"),
    ("main leaves out relative", "Path(os.path.abspath(a.out))", "a.out"),
    ("out exists accepted", "    if os.path.lexists(out):\n        raise Refused(f\"{out} exists\")\n", ""),
    ("member not a roster row", "        if product not in roster:\n", "        if False:\n"),
    ("reference tape allowed", "        if m.get(\"reference_tape\") is not None:\n", "        if False:\n"),
    ("duplicate members allowed", "    if len(set(names)) != len(names):\n", "    if False:\n"),
    ("main identity unchecked", "        rc.check_identity(rec, want, f\"main task {k}\")\n", ""),
    ("main array job unchecked", "        if rec.get(\"array_job\") != ids[\"main\"]:\n", "        if False:\n"),
    ("main members not the slice", "        if rec.get(\"members\") != names[k * per:(k + 1) * per]:\n",
     "        if not rec.get(\"members\"):\n"),
    ("pass_all contradiction allowed", "        if rec.get(\"pass_all\") is not driver_ok:\n", "        if False:\n"),
    ("rc not checked", "    if row.get(\"rc\") != 0:\n", "    if False:\n"),
    ("pins_sha256 not checked", "    if c.get(\"pins_sha256\") is not True:\n", "    if False:\n"),
    ("rerun/zip_members allowed", "    if \"rerun\" in c or \"zip_members\" in c:", "    if False:"),
    ("side controls unchecked", "    if not (sc.get(\"pass\") is True and sc.get(\"required\") == want and sc.get(\"failed_or_missing\") == []):\n",
     "    if False:\n"),
    ("missing repeat allowed", "        if not os.path.lexists(rep_path):\n            raise Refused(f\"main task {k} has no repeat record: C-REPEAT is incomplete\")\n",
     "        if not os.path.lexists(rep_path):\n            continue\n"),
    ("repeat identity unchecked", "        rc.check_identity(rep, want, f\"repeat task {k}\")\n", ""),
    ("repeat jobs unchecked", "and crow.get(\"jobs\") == [rec.get(\"slurm_job\"), rep.get(\"slurm_job\")]", ""),
    ("repeat array job unchecked", " and rep.get(\"array_job\") == ids[\"repeat\"]):", "):"),
    ("validation verdict not PASS accepted", "verdict.get(\"set\") == \"validation\" and verdict.get(\"verdict\") == \"PASS\"",
     "verdict.get(\"set\") == \"validation\""),
    ("fixval outside the validation PW", "    if not (isinstance(pw, str) and fixval[\"path\"].startswith(pw.rstrip(\"/\") + \"/\")):\n",
     "    if not isinstance(pw, str):\n"),
    ("two FILE blocks accepted", "    if len(hits) != 1:\n", "    if not hits:\n"),
    ("repo file digest unchecked", "    if rc.sha256_bytes(raw) != digest:\n        raise Refused(f\"{what} {rel} is",
     "    if False:\n        raise Refused(f\"{what} {rel} is"),
    ("verifier loaded from any file", "    if Path(getattr(mod, \"__file__\", \"\") or \"\").resolve() != VERIFIER.resolve():\n",
     "    if False:\n"),
    ("write_x leaves a partial file", "    except BaseException:\n        os.unlink(path)\n        raise\n",
     "    except BaseException:\n        raise\n"),
    ("verifier refusal not a refusal", "    if code_rc == 2 or not (d / \"class-verify.json\").is_file():\n",
     "    if not (d / \"class-verify.json\").is_file():\n"),
    ("missing members read as FAIL", "    return \"INCOMPLETE\" if not failed and cc[\"n_missing\"] else \"FAIL\"", "    return \"FAIL\""),
    ("driver failures ignored", "    failed = (cc[\"n_failed\"] or b[\"driver_failed\"] or", "    failed = (cc[\"n_failed\"] or"),
    ("witness count unchecked", " or len(cr[\"witnesses\"]) != b[\"n_witnesses\"]", ""),
    ("exit 0 on a non-PASS", "    return (0 if verdict == \"PASS\" else 3), rec", "    return 0, rec"),
    ("scope limit left out of the record", "           \"scope_limit\": SCOPE_LIMIT}", "           }"),
    ("input manifest not read through repo_file", "    repo_file(pins[\"inputs\"][\"path\"], pins[\"inputs\"][\"sha256\"], \"the new_set input manifest\")", "    pass"),
    ("code_error ignored", "\n              or (\"code_error\" in report and cc[\"n_verified\"]))", ")"),
    ("code_error fails even with nothing verified", "or (\"code_error\" in report and cc[\"n_verified\"]))", "or \"code_error\" in report)"),
    ("PASS despite a missing task", " and not b[\"tasks_missing\"]\n", "\n"),
    ("PASS despite a short census", "\n            and cc[\"n_verified\"] == b[\"n_members\"] == cc[\"n_roster\"]):",
     "\n            and b[\"n_members\"] == cc[\"n_roster\"]):"),
    ("FILE block length unchecked", "    if len(body) != int(hits[0].group(2)):\n", "    if False:\n"),
    ("header-only roster unguarded", "    if len(lines) < 2 or lines[0] != \"# ensemble-roster/1\":", "    if not lines or lines[0] != \"# ensemble-roster/1\":"),
    ("dotdot validation marker accepted", " and \"..\" not in path.parts and re.fullmatch(", " and re.fullmatch("),
    ("symlinked PW accepted", "        if os.path.islink(a.pw):                      # as the rerun CLI", "        if False:                      # as the rerun CLI"),
    ("verifier dir left where it is on the path", "    sys.path[:] = [x for x in sys.path if x != str(VERIFIER.parent)]\n    sys.path.insert(0, str(VERIFIER.parent))",
     "    if str(VERIFIER.parent) not in sys.path:\n        sys.path.insert(0, str(VERIFIER.parent))"),
    ("code maps not re-hashed after the verifier", "        if after[key] != p[key]:\n", "        if False:\n"),
    ("fixval map not re-hashed after the verifier", "    for key, path in ((\"code_json_sha256\", code), (\"fixval_json_sha256\", fixval)):",
     "    for key, path in ((\"code_json_sha256\", code),):"),
    ("re-hash left out of the record", "\"code_maps_after_verifier\": after, ", ""),
    ("validation run_record: the old basename rule (read 4 BLOCKER)",
     "    if not (rc.NAME_RE.fullmatch(stem) and name == f\"ensemble-union/{stem}.json\"\n            and rc.HEX.fullmatch(str(products.get(name)))):",
     "    if not (isinstance(name, str) and rc.NAME_RE.fullmatch(name) and rc.HEX.fullmatch(str(products.get(name)))):"),
    ("validation run_record: any listed name accepted", " and name == f\"ensemble-union/{stem}.json\"\n", " and isinstance(name, str)\n"),
    ("validation run record read beside the marker", "    rraw = rc.read_regular(path.parent / \"ensemble-union\" / f\"{stem}.json\")",
     "    rraw = rc.read_regular(path.parent / f\"{stem}.json\")"),
    ("PASS despite a contradictory roster census", " == b[\"n_members\"] == cc[\"n_roster\"]):", " == b[\"n_members\"]):"),
)


def mirror(tmp: Path, text: str) -> Path:
    ens = tmp / ENS.relative_to(REPO)
    ens.mkdir(parents=True)
    for child in ENS.iterdir():
        if child.name != HERE.name:
            os.symlink(child, ens / child.name)
    pkg = ens / HERE.name
    pkg.mkdir()
    shutil.copy2(HERE / TESTS, pkg / TESTS)
    shutil.copy2(HERE / RERUN, pkg / RERUN)
    (pkg / TOOL).write_text(text)
    return pkg


def trial(text: str) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as t:
        pkg = mirror(Path(t), text)
        p = subprocess.run([sys.executable, "-I", "-B", TESTS], cwd=pkg, capture_output=True, text=True, timeout=900)
        return p.returncode, p.stderr


def main() -> int:
    src = (HERE / TOOL).read_text()
    rc, err = trial(src)
    ran = [ln for ln in err.splitlines() if ln.startswith("Ran ")]
    if rc != 0 or len(ran) != 1 or not ran[0].startswith(f"Ran {EXPECTED_TESTS} tests ") or "skipped" in err:
        print(f"BASELINE FAIL rc={rc} {ran}\n{err[-2000:]}")
        return 1
    print(f"baseline: rc=0 {ran[0]}, no skip")
    survivors = []
    for name, old, new in MUTANTS:
        if src.count(old) != 1:
            print(f"PATTERN {name}: occurs {src.count(old)} times")
            return 1
        rc, _ = trial(src.replace(old, new))
        print(f"{'KILLED ' if rc != 0 else 'SURVIVED'} {name}")
        if rc == 0:
            survivors.append(name)
    print(f"{len(MUTANTS) - len(survivors)} of {len(MUTANTS)} killed")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
