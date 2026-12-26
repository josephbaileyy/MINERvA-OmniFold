"""Planted faults in this package: each must make the named test fail. python3 -B tests/mutants.py [first last] > tests/mutants.txt
Each fault goes into its own copy of the package beside it, which is removed again. Tracked files stay as they are."""
import shutil
import subprocess
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
R, J, F, M = "run_inputs.py", "job.sh", "fetch_remote.sh", "mk_inputs2d.py"
MUTS = [
    (R, "s.st_size == (f[\"bytes\"] or s.st_size)", "True", "test_a_missing_or_changed_event_file_stops_before_any_task"),
    (R, "s.st_size > 0 and", "", "test_a_missing_or_changed_event_file_stops_before_any_task"),
    (R, "    if bad:\n        raise Stop(3", "    if False:\n        raise Stop(3", "test_a_missing_or_changed_event_file_stops_before_any_task"),
    (R, '[*(x["root"] | {"name": x["name"]} for x in listing["files"]), ', '[*(x["root"] | {"name": x["name"]} for x in listing["files"][:20]), ', "test_a_missing_or_changed_event_file_stops_before_any_task"),
    (R, "        if rc:\n            raise Stop(4", "        if False:\n            raise Stop(4", "test_a_task_that_fails_stops_everything"),
    (R, "        if wrong:\n", "        if False:\n", "test_a_task_that_fails_stops_everything"),
    (R, '"not_finite_or_negative": []}, None)', '}, None)', "test_a_task_that_fails_stops_everything"),
    (R, "            lanes.reap()\n        rest = ", "            lanes.reap()\n            lanes.done += [x for x in FIRST if lanes.age() > 1 and x not in lanes.done]\n        rest = ", "test_the_trial_and_the_plan_are_over_their_time"),
    (R, "            if lanes.age() > TRIAL_S:", "            if False:", "test_the_trial_and_the_plan_are_over_their_time"),
    (R, "    if ends > STOP_S:", "    if False:", "test_the_trial_and_the_plan_are_over_their_time"),
    (R, "* SLOWER * max", "* max", "test_the_trial_and_the_plan_are_over_their_time"),
    (R, "    if n < 1:", "    if False:", "test_the_trial_and_the_plan_are_over_their_time"),
    (R, "SPARE * free / peak", "free / peak", "test_only_as_many_tasks_as_the_memory_allows"),
    (R, "len(lanes.running) < n", "True", "test_a_task_that_fails_stops_everything test_only_as_many_tasks_as_the_memory_allows"),
    (R, "if todo[x][2] is None or todo[x][2] in lanes.done", "", "test_only_as_many_tasks_as_the_memory_allows"),
    (R, "            if lanes.age() > STOP_S:\n", "            if lanes.age() > 20:\n", "test_the_job_stops_itself_and_keeps_what_is_done"),
    (R, "                p.kill()\n", "                continue\n", "test_the_job_stops_itself_and_keeps_what_is_done"),
    (R, "    return rc\n\n\ndef main", "    return 0\n\n\ndef main", "test_a_task_that_fails_stops_everything"),
    (R, 'f["part"], out)', "False, out)", "test_the_list_of_tasks"),
    (R, "CV, CV_BKG, False, node)", "CV, CV_BKG, False, out)", "test_the_list_of_tasks"),
    (R, "universes[k::CHUNKS]", "universes[k::CHUNKS + 1]", "test_the_list_of_tasks"),
    (R, '"--bank", f"{out}/detector"', '"--bank", BANK', "test_submit_job_and_fetch"),
    (R, '(out / "central.done").write_bytes(c.read_bytes())', "pass", "test_submit_job_and_fetch"),
    (R, '"kind": "weights", "universes": len(part)', '"kind": "weights", "variations": len(part)', "test_the_real_program_runs_in_the_clone_and_moves_no_access_time"),
    ("one_task.py", "noatime139.install()\n", "", "test_the_real_program_runs_in_the_clone_and_moves_no_access_time"),
    ("cone.txt", "/2d-unfolding/*.py\n", "", "test_the_real_program_runs_in_the_clone_and_moves_no_access_time"),
    ("cone.txt", "/nd-unfolding/joint139/noatime139.py\n", "", "test_the_real_program_runs_in_the_clone_and_moves_no_access_time"),
    (J, 'same || rc=9\n', "", "test_a_code_copy_that_changes_during_the_job_fails_it"),
    (J, 'same || exit 2\n', "same\n", "test_what_the_job_refuses"),
    (J, '[ "$env" = "$ENV_WANT" ] ||', "true ||", "test_what_the_job_refuses"),
    (J, '&& [ "$room" -ge "$ROOM_KIB" ]', "", "test_what_the_job_refuses"),
    (J, 'exit "$rc"\n', "exit 0\n", "test_a_task_that_fails_stops_everything"),
    (J, """trap 'rm -rf -- "${NODE:?}"' EXIT""", ":", "test_submit_job_and_fetch"),
    (J, "OMP_NUM_THREADS=4", "OMP_NUM_THREADS=64", "test_submit_job_and_fetch"),
    (F, """! grep -qx "$id" <<< "$sq" ||""", "true ||", "test_the_fetch"),
    (F, '-gt 1048576', '-gt 1048577', "test_the_fetch"),
    (F, '[ ! -f "$f" ] || [ -L "$f" ]', '[ ! -f "$f" ]', "test_the_fetch"),
    (M, 'size in ("-", str(s.st_size))', "True", "test_what_the_login_step_refuses"),
    (M, "os.lstat(path)", "os.stat(path)", "test_what_the_login_step_refuses"),
    (M, "sys.exit(bool(wrong) or len(rows) != 415)", "sys.exit(0)", "test_what_the_login_step_refuses"),
    (M, "NEED_KIB=62914560", "NEED_KIB=2097152", "test_what_the_login_step_refuses"),
    (M, "TL=02:00:00", "TL=03:00:00", "test_submit_job_and_fetch"),
    (M, '[ -z "$old" ] ||', "true ||", "test_submit_job_and_fetch"),
    (M, ' && $4 != "0"', "", "test_submit_job_and_fetch"),
]


def one(k, item):
    d = PKG.parent / f"inputs2d-fault-{k}"
    shutil.copytree(PKG, d, ignore=shutil.ignore_patterns("__pycache__"))
    try:
        if item:
            name, a, b, _ = item
            text = (d / name).read_text()
            assert text.count(a) == 1, f"{k}: found {text.count(a)} times: {a!r}"
            (d / name).write_text(text.replace(a, b))
        tests = [f"Remote.{t}" for t in item[3].split()] if item else []
        r = subprocess.run([sys.executable, "-B", str(d / "tests/test_inputs2d.py"), "-f", *tests], capture_output=True, text=True)
        return r.returncode, (r.stderr.strip().splitlines() or ["?"])[-1]
    finally:
        shutil.rmtree(d)


def main():
    first, end = (int(x) for x in sys.argv[1:3]) if sys.argv[1:] else (1, len(MUTS))
    if first == 1:
        rc, last = one(0, None)
        print(f"BASELINE rc {rc}: {last}", flush=True)
        if rc:
            return 1
    killed = 0
    part = [(k, item) for k, item in enumerate(MUTS, 1) if first <= k <= end]
    for k, item in part:
        rc, last = one(k, item)
        killed += rc == 1
        print(f"{'KILLED' if rc == 1 else 'MISSED'} {k} {item[0]}: {item[1].strip()[:70]!r} -> {item[2].strip()[:50]!r}: {last}", flush=True)
    print(f"killed {killed} of {len(part)}, faults {first} to {end} of {len(MUTS)}")
    return int(killed != len(part))


if __name__ == "__main__":
    sys.exit(main())
