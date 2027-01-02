"""Plants one fault at a time in a copy of this folder; the named test of test_launch.py has to notice it. python3 faults.py [words of a fault]... (WG_REPO as there)"""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
J, S, F, G = "job.sh", "submit.tmpl.sh", "fetch_remote.sh", "gibuu_column.py"
CHAIN, CONTROL, STOPS, OPEN, BEFORE, SUB, LIST, COUNTS, OTHERS = ("test_from_the_submit_to_the_fetch", "test_the_control_stops_everything", "test_the_job_stops", "test_only_the_checksums_are_open",
    "test_before_the_submission", "test_the_submission", "test_the_list", "test_the_counts", "test_only_gibuu_changed")
FAULTS = [
    ("a failed step goes on", J, '"$PY" -s -B "$@" > "$log" 2>&1 || end STOP', '"$PY" -s -B "$@" > "$log" 2>&1 || echo', CONTROL),
    ("no control", J, 'run control.log "$C/gibuu_column.py" control', 'true "$C/gibuu_column.py" control', CONTROL),
    ("a differing repeat accepted", G, "    if n:\n", "    if n > 1:\n", CONTROL),
    ("the repeat's checksum not compared", G, 'stop("the repeated run\'s file has another checksum")', "pass", CONTROL),
    ("the repeat's event table not compared", G, 'if m["table_sha256"] != table:', "if False:", CONTROL),
    ("the packed files not at their sums", J, 'run used.log "$C/check_sums.py"', 'true "$C/check_sums.py"', STOPS),
    ("the old part among the new ones", J, '[ "${p##*/}" = "$F.npz" ] ||', "", CHAIN),
    ("no reading back", J, 'run verify.log "$C/pack_weights.py"', 'true "$C/pack_weights.py"', CHAIN),
    ("the old list used", J, 'pack "$W/list.tsv"', 'pack "$STORE/list.tsv"', CHAIN),
    ("the other columns not compared", J, 'run others.log "$C/gibuu_column.py"', 'true "$C/gibuu_column.py"', CHAIN),
    ("an existing new folder is written into", J, 'mkdir "$NEW" && mkdir', 'mkdir -p "$NEW" && mkdir', STOPS),
    ("the new files not read again", J, 'run new-sums.log "$C/check_sums.py"', 'true "$C/check_sums.py"', CHAIN),
    ("the new files stay writable", J, "-exec chmod 0440", "-exec chmod 0640", CHAIN),
    ("the check uses the old factors", J, '"$NEW/factors.h5" "$C/constants.json"', '"$STORE/factors.h5" "$C/constants.json"', CHAIN),
    ("the check uses the old starting shapes", J, 'ln -s "$NEW/weights/$F" "$R/pkg/weights/"', 'ln -s "$STORE/weights/$F" "$R/pkg/weights/"', CHAIN),
    ("other files in the packing job's folder", J, '|| end STOP "the folder holds other files than the packing job left"', "|| true", STOPS),
    ("the checksums at the end not compared", J, '|| end STOP "$OPEN$(tail -n 1 "$R/sums.log")"', "|| true", OPEN),
    ("the job can run twice", J, '|| end STOP "this job has run already"', "|| true", CHAIN),
    ("a second submission", S, '[ -z "$old" ] || stop', '[ -z "$old" ] || echo', CHAIN),
    ("the new folder is there at the submit", S, '[ ! -e "$NEW" ] && [ ! -L "$NEW" ] || stop', "true || stop", BEFORE),
    ("a missing input accepted", S, '|| stop "no input $f"', "|| true", BEFORE),
    ("the room in the project space", S, "$3 - $2 >= g && ", "", BEFORE),
    ("the files in the project space", S, " && $6 - $5 >= f", "", BEFORE),
    ("scratch over its limit in bytes", S, "MAX_KIB=19756849561", "MAX_KIB=19956849561", BEFORE),
    ("scratch over its limit in files", S, "MAX_INODES=9200000", "MAX_INODES=9900000", BEFORE),
    ("another SHA256SUMS at the submit", S, '[ "${x%% *}" = "$STORE_SUMS" ]', "true", BEFORE),
    ("its own job in the queue", S, "weights_check weights_gibuu", "weights_check", BEFORE),
    ("a file that arrived changed", S, "sha256sum -c --strict SHA256SUMS || stop", "sha256sum -c --strict SHA256SUMS || echo", BEFORE),
    ("a job on two nodes accepted", S, "NumNodes=1(-1)?", "NumNodes=[12](-[12])?", SUB),
    ("a broken submit leaves its job", S, 'timeout 20 scancel "$JOB"', "true", SUB),
    ("results sent while the job runs", F, '! grep -qx "$id" <<< "$q"', "true", CHAIN),
    ("the new sums don't come home", F, " run/new.sha256", "", CHAIN),
    ("open checksums look passed", F, '[ "$RC" -ne 0 ] || RC=5', "true", OPEN),
    ("a row for another table", G, "was[c] != now[c] for c in KEPT", "was[c] != now[c] for c in KEPT[:3]", LIST),
    ("a row with an old file", G, "was[c] == now[c] for c in COLUMNS if c not in KEPT", "False for c in COLUMNS", LIST),
    ("negative sums not counted", G, "np.sum(sums < 0)", "np.sum(sums < -np.inf)", COUNTS),
    ("weights that aren't finite not counted", G, "np.sum(~good)", "0", COUNTS),
    ("another column changed", G, "if n != NAME and not (same", "if False and not (same", OTHERS),
    ("gibuu is still the old one", G, "if n == NAME and (same or ", "if n == NAME and (", OTHERS),
    ("another unfolding's factors changed", G, "if changed != [NAME]:", "if NAME not in changed:", OTHERS),
    ("names in another order", G, "if names != again or", "if sorted(names) != sorted(again) or", OTHERS),
]


def noticed(fault):
    what, name, old, new, test = fault
    with tempfile.TemporaryDirectory() as t:
        for p in ("weights-pack-20261228", "weights-check-20261228"):
            os.symlink((HERE.parent / p).resolve(), Path(t) / p)
        p = Path(t) / HERE.name
        shutil.copytree(HERE, p)
        s = (p / name).read_text()
        if s.count(old) != 1:
            return False, f"this fault can't be planted: {s.count(old)} places"
        (p / name).write_text(s.replace(old, new))
        r = subprocess.run([sys.executable, "-B", str(p / "test_launch.py"), f"Launch.{test}"], capture_output=True, text=True,
                           env={"WG_REPO": str(HERE.parents[6]) if len(HERE.parents) > 6 else "", **os.environ, "TMPDIR": t})
        return r.returncode != 0 and "FAIL" in r.stderr, r.stderr.strip().splitlines()[-1]


def main(words):
    todo = [f for f in FAULTS if not words or any(w in f[0] for w in words)]
    with ThreadPoolExecutor(6) as pool:
        got = []
        for f, (ok, said) in zip(todo, pool.map(noticed, todo)):
            print("noticed" if ok else "MISSED ", f[0], "|", said, flush=True)
            got.append(ok)
    print(f"{sum(got)} of {len(todo)} faults noticed")
    return int(not all(got))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
