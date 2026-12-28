"""Plants one fault at a time in a copy of the launch files; the named test of test_launch.py has to notice it. python3 faults.py [words of a fault]... (WC_REPO as there)"""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
J, S, F, K, U = "job.sh", "submit.tmpl.sh", "fetch_remote.sh", "check_factors.py", "check_sums.py"
CHAIN, STOPS, BEFORE, DIFF, OTHER, SUB = ("test_from_the_submit_to_the_fetch", "test_the_job_stops", "test_before_the_submission", "test_a_difference_is_named_and_comes_home",
                                          "test_other_versions_or_counts", "test_the_submission")
FACTORS, SUMSTEST, OPEN = "test_the_factors", "test_the_sums", "test_only_the_checksums_are_open"
FAULTS = [
    ("the packed files aren't compared with their sums", J, '|| end STOP "$OPEN$(tail -n 1 "$R/sums.log")"', "|| true", OPEN),
    ("other files in the packing job's folder", J, '|| end STOP "the folder holds other files than the packing job left"', "|| true", STOPS),
    ("another SHA256SUMS in the folder", J, "|| end STOP \"the folder's SHA256SUMS is not the one that came home\"", "|| true", STOPS),
    ("the package's own files unchecked", J, '|| end STOP "a file of the package differs"', "|| true", STOPS),
    ("the job doesn't compare its own list", J, '|| end STOP "code/SHA256SUMS is not the submitted one"', "|| true", STOPS),
    ("a failed newbins.py goes unnoticed", J, '  return "$rc"\n', "  return 0\n", STOPS),
    ("a differing file accepted", U, "return 0 if good else 2", "return 0", OPEN),
    ("a differing file not seen", U, '"OK" if got == want[n] else "DIFFERS"', '"OK"', OPEN),
    ("only the first piece of a file read", U, "while b := os.read(fd, PIECE):", "for b in [os.read(fd, PIECE)]:", SUMSTEST),
    ("a file left out of the sums", U, "if os.path.exists(path[n]) else 0), n))", "if os.path.exists(path[n]) else 0), n))[1:]", SUMSTEST),
    ("a list with a name twice", U, " or len({m[2] for m in rows}) != len(rows)", "", SUMSTEST),
    ("an unreadable line in the list", U, " or None in rows", "", SUMSTEST),
    ("a hanging file has no limit", U, "if time.monotonic() - t > limit]", "if False]", SUMSTEST),
    ("a hanging file isn't counted", U, 'good = count["OK"] == len(want)', 'good = count["DIFFERS"] == 0', SUMSTEST),
    ("the program waits for a hanging file", U, "daemon=True).start()", "daemon=False).start()", SUMSTEST),
    ("an unreadable file ends the check", U, "except OSError as x:", "except ZeroDivisionError as x:", SUMSTEST),
    ("a signal during the checksums looks like another stop", J, '"${OPEN}signal"', '"signal"', OPEN),
    ("the job says too early that the results are complete", J, 'OPEN="checksums: "; t0=$SECONDS', "t0=$SECONDS", OPEN),
    ("no results after a cut-off", F, 'OPEN="checksums: the job was cut off"', "return 1", OPEN),
    ("open checksums look passed", F, '[ "$RC" -ne 0 ] || RC=5', "true", OPEN),
    ("open checksums aren't named", F, 'echo "CHECKSUMS OPEN: ${OPEN#checksums: }"', "true", OPEN),
    ("results after another stop", F, "! grep -qv '^checksums: ' <<< \"$OPEN\"", "true", OPEN),
    ("the first try's folder stops the second", S, ' | grep -vxF "$P/$FIRST/job.jobid"', "", BEFORE),
    ("any earlier folder accepted", S, 'grep -vxF "$P/$FIRST/job.jobid"', 'grep -vF "$P/"', BEFORE),
    ("a balance for one node-hour only", S, "NODE_H=4", "NODE_H=1", BEFORE),
    ("a difference isn't named", J, '1) different+=" $b" ;;', "1) ;;", DIFF),
    ("a difference stops the job", J, '1) different+=" $b" ;;', '1) end STOP "$b" ;;', DIFF),
    ("another Python accepted", J, '|| end STOP "the Python is [$have], not [$WANT]"', "|| true", OTHER),
    ("a missing unfolding accepted", J, ' --unfoldings "$UNFOLDINGS"', "", OTHER),
    ("the unpacked wheel stays", J, 'rm -rf -- "${LIB:?}"', "true", CHAIN),
    ("the job can run twice", J, '|| end STOP "this job has run already"', "|| true", CHAIN),
    ("a second submission", S, '[ -z "$old" ] || stop', '[ -z "$old" ] || echo', CHAIN),
    ("the packing job still in the queue", S, 'FENCE="cov2d weights_pack weights_check"', 'FENCE="cov2d weights_check"', BEFORE),
    ("another SHA256SUMS at the submit", S, '[ "${x%% *}" = "$STORE_SUMS" ]', "true", BEFORE),
    ("scratch over its limit", S, "MAX_INODES=9200000", "MAX_INODES=9900000", BEFORE),
    ("a file that arrived changed", S, 'sha256sum -c --strict SHA256SUMS || stop', "sha256sum -c --strict SHA256SUMS || echo", BEFORE),
    ("a job on two nodes accepted", S, "NumNodes=1(-1)?", "NumNodes=[12](-1)?", SUB),
    ("a broken submit leaves its job", S, 'timeout 20 scancel "$JOB"', "true", SUB),
    ("results sent while the job runs", F, '! grep -qx "$id" <<< "$q"', "true", CHAIN),
    ("results sent before the job is that far", F, '[ -f "$PW/run/RESULTS" ] ||', "true ||", OPEN),
    ("wrong factors don't stop the job", J, '|| end STOP "check_factors.py"', "|| true", FACTORS),
    ("the factors' log stays there", F, " run/factors.log", "", CHAIN),
    ("differing factors accepted", K, "if full.tobytes() != x.tobytes():", "if False:", FACTORS),
    ("differing factors accepted up to rounding", K, "if full.tobytes() != x.tobytes():", "if not np.allclose(full, x, rtol=1e-12, atol=0):", FACTORS),
    ("only the listed cells compared", K, "if full.tobytes() != x.tobytes():", "if full[cells].tobytes() != x[cells].tobytes():", FACTORS),
    ("rows taken by their place", K, "phi[row[n]]", "phi[len(seen) - 1]", FACTORS),
    ("any list of cells", K, "if not np.array_equal(np.flatnonzero(used), cells):", "if False:", FACTORS),
    ("cells in any order", K, "np.any(np.diff(cells.astype(np.int64)) <= 0)", "False", FACTORS),
    ("a missing part accepted", K, "if len(parts) != files:", "if False:", FACTORS),
    ("an unfolding in no part", K, "if len(seen) != want:", "if False:", FACTORS),
    ("an unfolding in two parts", K, " or n in seen:", ":", FACTORS),
    ("a name twice in factors.h5", K, " or len(set(names)) != want", "", FACTORS),
    ("single precision accepted", K, " or phi.dtype != np.float64", "", FACTORS),
    ("a changed result is sent", F, '( cd "$PW/run" && sha256sum -c --quiet --strict products.sha256 )', "true", CHAIN),
]


def noticed(fault):
    what, name, old, new, test = fault
    with tempfile.TemporaryDirectory() as t:
        for p in ("weights-pack-20261228", "weights-user-20261227"):
            os.symlink((HERE.parent / p).resolve(), Path(t) / p)
        p = Path(t) / HERE.name
        shutil.copytree(HERE, p)
        s = (p / name).read_text()
        if s.count(old) != 1:
            return False, "this fault can't be planted"
        (p / name).write_text(s.replace(old, new))
        r = subprocess.run([sys.executable, "-B", str(p / "test_launch.py"), f"Launch.{test}"], capture_output=True, text=True,
                           env={"WC_REPO": str(HERE.parents[6]) if len(HERE.parents) > 6 else "", **os.environ, "TMPDIR": t})
        return r.returncode != 0, r.stderr.strip().splitlines()[-1]


def main(words):
    todo = [f for f in FAULTS if not words or any(w in f[0] for w in words)]
    with ThreadPoolExecutor(3) as pool:
        got = []
        for f, (ok, said) in zip(todo, pool.map(noticed, todo)):
            print("noticed" if ok else "MISSED ", f[0], "|", said, flush=True)
            got.append(ok)
    print(f"{sum(got)} of {len(todo)} faults noticed")
    return int(not all(got))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
