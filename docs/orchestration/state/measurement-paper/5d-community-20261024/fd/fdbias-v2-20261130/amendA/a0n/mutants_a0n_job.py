#!/usr/bin/env python3
"""Mutant receipt for a0n_job.py: each mutant is one textual change (every occurrence) to a COPY in a temporary
directory, never the live tree. The copy directory also holds the driver's support files (recompute.py, a0n_truth.py,
the fine map and volumes), since the driver loads them from its own directory. test_a0n_job.py runs against the copy
with A0N_JOB_PATH. The unmutated copy runs first and must pass.

Run: python3 -I -B mutants_a0n_job.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUPPORT = ("recompute.py", "a0n_truth.py", "fine_map_int32le.bin", "fine_volume_f64le.bin")
SRC = (HERE / "a0n_job.py").read_text()
MUTANTS = [
    ("threads-env-gone", '    os.environ[_k] = "1"\n', "    pass\n"),
    ("start-method-spawn", 'mp.set_start_method("fork")', 'mp.set_start_method("spawn")'),
    ("fence-allows-all", "        if not self.allowed(path, write):\n", "        if False:\n"),
    ("fence-write-as-read", "        if write:\n            return False\n", ""),
    ("fence-flags-ignored", " or bool((flags or 0) & WRITE_FLAGS)", ""),
    ("fence-listdir-ignored", 'elif event in ("os.listdir", "os.scandir"):', "elif False:"),
    ("fence-live-without-hook", "    except OSError:\n        return False\n", "    except OSError:\n        return True\n"),
    ("child-live-check-gone", "    if not fence_live():\n        os.write(ctx", "    if False:\n        os.write(ctx"),
    ("inputs-nlink-gone", "    if not stat.S_ISREG(st0.st_mode) or st0.st_nlink != 1:", "    if not stat.S_ISREG(st0.st_mode):"),
    ("inputs-noatime-optional", "    if require_noatime and not noatime:\n", "    if False:\n"),
    ("inputs-fstat-gone", "        if _ident(os.fstat(f.fileno())) != _ident(st0):\n", "        if False:\n"),
    ("inputs-pin-gone", "        if h.hexdigest() != pin:\n", "        if False:\n"),
    ("inputs-objects-gone", "        if not set(objects) <= OBJECT_OK:\n", "        if False:\n"),
    ("inputs-missing-gone", "        if missing:\n", "        if False:\n"),
    ("inputs-after-gone", "    if not (_ident(st1) == _ident(st0) == _ident(st2)) or st2.st_nlink != 1:\n", "    if False:\n"),
    ("ident-no-ctime", '"st_mtime_ns", "st_ctime_ns")', '"st_mtime_ns")'),
    ("plan-inputs-pin-gone", ' or inputs_rows[0]["sha256"] != replay["input_npz_sha256"]', ""),
    ("plan-role-any", '            raise Refusal("readset role %r" % r["role"])\n', "            pass\n"),
    ("plan-truth-any", '                raise Refusal("readset truth %r is not in replay" % r["truth"])\n',
     "                continue\n"),
    ("plan-order-gone", "            if None in seeds or seeds != sorted(seeds) or len(set(seeds)) != len(seeds):\n",
     "            if False:\n"),
    ("canary-is-last", "        canary[t] = ps[0]\n        rest = ps[1:]\n", "        canary[t] = ps[-1]\n        rest = ps[:-1]\n"),
    ("nominal-not-split", '        if t == "nominal" and len(rest) > 1:\n', "        if False:\n"),
    ("canary-stop-ignored", "        elif RC.canary_stop(verdicts):\n", "        elif False:\n"),
    ("wall-ignored", '        elif wall:\n            result = "wall-stop"\n        elif RC.canary_stop',
     "        elif False:\n            pass\n        elif RC.canary_stop"),
    # fence-stop labelling: all three checks (after each phase, and the final one) removed together. Removing ONE alone
    # is an equivalent mutant (mutants-a0n-job-2: both single removals survived): the after-phase checks stop the run
    # before the full phase and the final check labels a trip from any stage, so each covers the other; and every trip
    # also raises in the child, so its product is not PASS. Only the combined removal changes a reachable outcome.
    ("fence-stop-all-gone", "if os.fstat(trip_fd).st_size:", "if False:"),
    ("strict-ignored", 'row["read_mode"] == "strict-A"', "False"),
    ("truth-pass-loose", '"verdict": "PASS" if n_pass == len(xs) and result is None', '"verdict": "PASS" if result is None'),
    ("missing-as-pass", '            rec["verdict"], rec["reason"] = "MISSING", "absent"', '            rec["verdict"], rec["reason"] = "PASS", "absent"'),
]


def run_tests(d: Path):
    env = dict(os.environ, A0N_JOB_PATH=str(d / "a0n_job.py"), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "test_a0n_job.py")], capture_output=True, text=True,
                       env=env, cwd=str(HERE), timeout=1800)
    return p.returncode, sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", p.stderr, re.M)))


def main() -> int:
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        for f in SUPPORT:
            shutil.copyfile(HERE / f, d / f)
        (d / "a0n_job.py").write_text(SRC)
        rc, failed = run_tests(d)
        print("baseline: rc=%d failed=%s" % (rc, failed), flush=True)
        if rc != 0:
            print("RC=2 (the unmutated copy must pass)")
            return 2
        killed = 0
        for name, old, new in MUTANTS:
            n = SRC.count(old)
            if n == 0:
                print("%s: NOT APPLIED (text absent)" % name, flush=True)
                continue
            (d / "a0n_job.py").write_text(SRC.replace(old, new))
            rc, failed = run_tests(d)
            ok = rc != 0
            killed += ok
            print("%s: %s rc=%d occurrences=%d by=%s" % (name, "KILLED" if ok else "SURVIVED", rc, n, failed),
                  flush=True)
        print("TALLY killed=%d survived=%d of %d" % (killed, len(MUTANTS) - killed, len(MUTANTS)))
        return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
