"""Mutation harness for verify_ll5d_class.py. Each mutant is applied to a COPY of the tool and its tests in a fresh
temporary mirror of the repository (the package files are copied; the class verifier, the launch and pilot packages
and nd-unfolding are symlinks to this checkout, read only). The tests must pass on the unmutated copy and fail on every
mutant. Each pattern must occur exactly once in the tool.

Run: python3 -I -B mutants_verify_ll5d_class.py   (exit 0 iff the baseline passes and every mutant is killed)"""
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
TOOL, TESTS = "verify_ll5d_class.py", "test_verify_ll5d_class.py"
LINKED = ("class-verifier-20261209", "ll5d-launch-20261209", "pilot-20261208")
EXPECTED_TESTS = 101

MUTANTS = (
    ("plan sha not the GO's", '    if pre["plan"]["sha256"] != expect_plan_sha256:\n', "    if False:\n"),
    ("null members_per_task guessed",
     '    if not (isinstance(per, int) and not isinstance(per, bool) and per >= 1):\n        raise Refused(f"n_tasks unknown',
     '    if not isinstance(per, int):\n        per = 1\n    if False:\n        raise Refused(f"n_tasks unknown'),
    ("preflight n_tasks unchecked", '    if obj(pre.get("plan_summary")).get("n_tasks") != n_tasks:\n', "    if False:\n"),
    ("pw name unchecked", "    if PW_RE.fullmatch(pw.name) is None or os.path.lexists(pw / \"ENS-DEBUG-PW.json\"):",
     "    if os.path.lexists(pw / \"ENS-DEBUG-PW.json\"):"),
    ("debug marker unchecked", "    if PW_RE.fullmatch(pw.name) is None or os.path.lexists(pw / \"ENS-DEBUG-PW.json\"):",
     "    if PW_RE.fullmatch(pw.name) is None:"),
    ("identity unchecked", "    bad = sorted(k for k in want if rec.get(k) != want[k])\n", "    bad = []\n"),
    ("main members not the slice", "        if rec.get(\"members\") != names[k * per:(k + 1) * per]:\n",
     "        if not rec.get(\"members\"):\n"),
    ("relocation verdict unchecked", '    if want["relocation_verdict"] != "PASS":\n', "    if False:\n"),
    ("producer commit unchecked", '    if want["producer_commit"] != table.get("producer_commit"):\n', "    if False:\n"),
    ("first step unchecked", '    if not (first.get("pass") == "first" and first.get("pass_all") is True):\n', "    if False:\n"),
    ("first identity unchecked", '    check_identity(first, want, "first")\n', ""),
    ("debug job unchecked", '    if not (job.get("pass") is True and isinstance(job.get("job"), str) and job["job"]):\n',
     "    if False:\n"),
    ("deploy commit unchecked",
     '    if not (isinstance(want["deploy_commit"], str) and re.fullmatch(r"[0-9a-f]{40}", want["deploy_commit"])):\n',
     "    if False:\n"),
    ("preflight set unchecked", 'and pre.get("set") == SET\n', "\n"),
    ("driver rc unchecked", '    if row.get("rc") != 0:\n', "    if False:\n"),
    ("driver verdict unchecked", '    if row.get("verdict") != "PASS":\n', "    if False:\n"),
    ("driver checks.pass unchecked", '    if c.get("pass") is not True:\n        bad.append("checks.pass', '    if False:\n        bad.append("checks.pass'),
    ("exact_products unchecked", '    for key in ("exact_products", "zip_members"):', '    for key in ("zip_members",):'),
    ("zip_members unchecked", '    for key in ("exact_products", "zip_members"):', '    for key in ("exact_products",):'),
    ("driver rerun n_checked unchecked", 'rr.get("rc") == 0 and rr.get("n_checked") == 1):', 'rr.get("rc") == 0):'),
    ("driver rerun rc unchecked", 'rr.get("pass") is True and rr.get("rc") == 0 and', 'rr.get("pass") is True and'),
    ("truth controls never required", "(TRUTH_CONTROLS if role in XTRUE_ROLES else ())]", "()]"),
    ("truth controls always required", "(TRUTH_CONTROLS if role in XTRUE_ROLES else ())]", "TRUTH_CONTROLS]"),
    ("failed_or_missing unchecked", ' and sc.get("failed_or_missing") == []', ""),
    ("side controls pass unchecked", 'if not (sc.get("pass") is True and sc.get("required") == want', 'if not (sc.get("required") == want'),
    ("rerun schema/pass unchecked",
     '    if (doc.get("schema") not in RERUN_SCHEMAS or doc.get("pass") is not True\n',
     '    if (doc.get("schema") not in RERUN_SCHEMAS\n'),
    ("rerun schema unchecked", '    if (doc.get("schema") not in RERUN_SCHEMAS or doc.get("pass") is not True\n',
     '    if (doc.get("pass") is not True\n'),
    ("rerun n_checked type unchecked", '            or type(doc.get("n_checked")) is not int or doc.get("n_checked") != 1):',
     '            or doc.get("n_checked") != 1):'),
    ("rerun n_checked value unchecked", '            or type(doc.get("n_checked")) is not int or doc.get("n_checked") != 1):',
     '            or type(doc.get("n_checked")) is not int):'),
    ("rerun schemas only ensemble-rerun/1",
     'RERUN_SCHEMAS = ("ensemble-rerun/1", "ensemble-fixval/1", "ensemble-cbind/1")', 'RERUN_SCHEMAS = ("ensemble-rerun/1",)'),
    # DIR-RULING-RELEASE-B-GAP-1218: the (B) input table this caller pins, and the table receipt it binds to
    ("input table not passed", '                "--input-table", str(d / INPUTS_FILE), "--expect-input-table-sha256", its,\n', ""),
    ("input digest another", 'INPUT_NPZ_SHA256 = "07fccc1a', 'INPUT_NPZ_SHA256 = "17fccc1a'),
    ("npz receipt unchecked", '    if got != INPUT_NPZ_SHA256:             # the input table', '    if False:             # the input table'),
    ("input rows from every class",
     '                  for r in b["rows"][slug]]', '                  for rows in b["rows"].values() for r in rows]'),
    ("input rerun path of task 0", '"rerun": f"main/task-{k}/rerun/{name}.json"})', '"rerun": f"main/task-0/rerun/{name}.json"})'),
    ("input rerun column blank", '"input_npz_sha256": INPUT_NPZ_SHA256, "rerun": r["rerun"]}', '"input_npz_sha256": INPUT_NPZ_SHA256, "rerun": "-"}'),
    ("inputs sha not recorded", '"repeats_sha256": rs, "inputs_sha256": its,', '"repeats_sha256": rs,'),
    # the ReadOne root cause (5f512095): side code is compared on the files directly in nd-unfolding/ensemble/ only
    ("launch code of any depth compared (the pre-fix by-name map)",
     '    by_base = {p[len(ENSEMBLE_DIR):]: d for p, d in launch_code.items()\n'
     '               if p.startswith(ENSEMBLE_DIR) and "/" not in p[len(ENSEMBLE_DIR):]}',
     '    by_base = {p.rsplit("/", 1)[1]: d for p, d in launch_code.items() if p.startswith(ENSEMBLE_DIR)}'),
    ("rerun member set unchecked", '    if ms.get("missing") != [] or ms.get("extra") != []:\n', "    if False:\n"),
    ("rerun row product unchecked", '        if r.get("product") != product or r.get("pass") is not True:\n',
     '        if r.get("pass") is not True:\n'),
    ("rerun saved sha unchecked", '        if r.get("saved_sha256") != reference:\n', "        if False:\n"),
    ("rerun remade sha unchecked", '        if r.get("remade_sha256") != product_sha:\n', "        if False:\n"),
    ("dropped witness not a failure", 'b["member_refused"] or b["witness_dropped"]\n', 'b["member_refused"]\n'),
    ("missing repeat record ignored", '        if not os.path.lexists(rep_path):\n            raise Refused',
     '        if not os.path.lexists(rep_path):\n            continue\n            raise Refused'),
    ("c_repeat pass unchecked", ' and cr.get("pass") is True and', " and"),
    ("repeat pass_all unchecked", ' and rep.get("pass_all") is True and cr.get', " and cr.get"),
    ("c_repeat attempts unchecked", ' and sorted(obj(cr.get("attempts"))) == [first]\n', "\n"),
    ("repeat attempts not only the witness", "and sorted(ratt) == [first] and", "and first in ratt and"),
    ("repeat attempt not attested", " and not attested(ratt[first], m) and", " and"),
    ("repeat array unchecked", ' and rep.get("array_job") == ids["repeat"]):', "):"),
    ("repeat witness member unchecked", ' and rep.get("members") == [first]\n', "\n"),
    ("repeat identity unchecked", '        check_identity(rep, want, f"repeat task {k}")\n', ""),
    ("witness count unchecked", '              or n_wit != b["n_witnesses"]', ""),
    ("shared files agreement unchecked",
     '    same["pass"] = same["side_code_uniform"] and same["side_files_complete"] and same["shared_files_agree"]',
     '    same["pass"] = same["side_code_uniform"] and same["side_files_complete"]'),
    ("side files completeness unchecked",
     '    same["pass"] = same["side_code_uniform"] and same["side_files_complete"] and same["shared_files_agree"]',
     '    same["pass"] = same["side_code_uniform"] and same["shared_files_agree"]'),
    ("shared floor dropped", 'side_code is not None and set(SHARED_REQUIRED) <= set(shared)', "side_code is not None"),
    ("side floor dropped", 'side_code is not None and set(SIDE_REQUIRED) <= set(side_code)', "side_code is not None"),
    ("side code uniformity unchecked",
     '    same["pass"] = same["side_code_uniform"] and same["side_files_complete"] and same["shared_files_agree"]',
     '    same["pass"] = same["side_files_complete"] and same["shared_files_agree"]'),
    ("zero members read as a code FAIL", '(not same["pass"] and not no_side_evidence)', 'not same["pass"]'),
    ("product in two classes allowed", '            if name in out:\n                raise Refused', '            if False:\n                raise Refused'),
    ("table reference unchecked", '        if ref != classes[product][1]:\n', "        if False:\n"),
    ("product outside the roster allowed", '        if product not in classes:\n            raise Refused',
     '        if product not in classes:\n            continue\n            raise Refused'),
    ("symlink leaf followed", "os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)",
     "os.open(path, os.O_RDONLY | os.O_NONBLOCK)"),
    ("fifo open blocks", "os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)",
     "os.open(path, os.O_RDONLY | os.O_NOFOLLOW)"),
    ("symlinked parent followed", '        if stat.S_ISLNK(st.st_mode):\n            raise Refused(f"{q} is a symlink")',
     '        if False:\n            raise Refused(f"{q} is a symlink")'),
    ("dotdot allowed", 'or ".." in Path(path).parts or', "or"),
    ("path outside the pw allowed", " or not norm.is_relative_to(pw) or norm == pw:", " or norm == pw:"),
    ("symlinked pw leaf followed", "        if os.path.islink(a.pw):", "        if False:"),
    ("pw not canonical in main", "run(Path(os.path.realpath(a.pw)),", "run(Path(os.path.abspath(a.pw)),"),
    ("written record not kept", "    WRITTEN.update(path=str(out / \"ll5d-class.json\"),\n", "    dict(path=str(out / \"ll5d-class.json\"),\n"),
    ("c_repeat row pass unchecked", '                and crow.get("pass") is True and crow.get("jobs")',
     '                and crow.get("jobs")'),
    ("c_repeat row jobs unchecked",
     ' and crow.get("jobs") == [rec.get("slurm_job"), rep.get("slurm_job")]\n', "\n"),
    ("jobid not decimal allowed", '        if not re.fullmatch(r"[0-9]+", raw):\n', "        if not raw:\n"),
    ("jobids not distinct allowed", "    if len(set(ids.values())) != len(JOBS):\n", "    if False:\n"),
    ("first slurm job unchecked", '    if first.get("slurm_job") != ids["first"]:\n', "    if False:\n"),
    ("main array unchecked", '        if rec.get("array_job") != ids["main"]:\n', "        if False:\n"),
    ("main attempts not its members", 'if sorted(attempts) != sorted(rec["members"]) or any(', "if any("),
    ("main attempt member unchecked",
     ' or any(obj(attempts[n]).get("member") != n for n in attempts):', ":"),
    ("main pass_all contradiction allowed", '        if rec.get("pass_all") is not driver_ok:\n', "        if False:\n"),
    ("two done markers allowed", '    if len(markers) != 1:\n        raise Refused(f"{attempt} holds',
     '    if not markers:\n        raise Refused(f"{attempt} holds'),
    ("duplicate table names allowed", '    if len(set(names)) != len(names):\n', "    if False:\n"),
    ("scope limit left out of the record", '"C-SAMECODE": same, "scope_limit": SCOPE_LIMIT}', '"C-SAMECODE": same}'),
    ("missing members read as FAIL", 'return ("INCOMPLETE" if not failed and n_missing else "FAIL"), same',
     'return "FAIL", same'),
    ("exit 0 on a non-PASS", '    return (0 if verdict == "PASS" else 3), rec', "    return 0, rec"),
    ("tasks-missing clause always printed", "        if rec[key]:\n            extra.append(f\"{len(rec[key])} {what}\")",
     "        extra.append(f\"{len(rec[key])} {what}\")"),
    ("member refusal ignored", '                out["member_refused"][m["product"]] = str(exc)\n                continue',
     '                continue'),
)


def mirror(tmp: Path, text: str) -> Path:
    pkg = tmp / HERE.relative_to(REPO)
    pkg.mkdir(parents=True)
    for name in LINKED:
        os.symlink(ENS / name, pkg.parent / name)
    os.symlink(REPO / "nd-unfolding", tmp / "nd-unfolding")
    shutil.copy2(HERE / TESTS, pkg / TESTS)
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
    if rc != 0 or len(ran) != 1 or not ran[0].startswith(f"Ran {EXPECTED_TESTS} tests "):
        print(f"BASELINE FAIL rc={rc} {ran}\n{err[-2000:]}")
        return 1
    print(f"baseline: rc=0 {ran[0]}")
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
