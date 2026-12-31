#!/usr/bin/env python3
"""Plants one fault at a time in copies of the package's scripts and runs its tests; every fault must be noticed.   python3 -B tests/mutants_cover139.py [-j N] [numbers]"""
import os
import queue
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
ROOT = PKG.parents[6]
JOB, MK, UN, FE = "sbatch_cover139.sh", "mk_cover139.py", "unpack_cover139.py", "fetch_tail.sh"
FAULTS = [
    (JOB, "a changed clone runs", '[ "$h" = "$C" ] && [ -z "$st" ]', '[ "$h" = "$C" ]', "Stops"),
    (JOB, "another Python runs", '[ "$env" = "$ENV_WANT" ]', 'true', "Stops"),
    (JOB, "another number of threads than REF-G1-139's units", "OMP_NUM_THREADS=4", "OMP_NUM_THREADS=1", "Way"),
    (JOB, "a fenced job isn't seen", '! grep -q "^$n" <<< "$sq"', 'true', "Stops"),
    (JOB, "both parts are on one node", '-N "$NN" -n "$NN" --ntasks-per-node=1', '-N 1 -n "$NN"', "Way"),
    (JOB, "a part that failed counts as done", '[ "$rc" -eq 0 ] || bad="a part ended with $rc; "', ':', "Stops"),
    (JOB, "a part's own last line isn't asked for", 'grep -qx "DONE $STEP part $i" "$L/part-$i.log" && ', '', "Stops"),
    (JOB, "a repeat on the first run's node passes", '-eq $(( NN + 1 )) ]', '-ge 1 ]', "Stops"),
    (JOB, "the trial's node isn't compared", """"$nodes"$'\\n'"$NODE1" | wc -l)" -eq $(( NN + 1 ))""", '"$nodes" | wc -l)" -eq "$NN"', "Stops"),
    (JOB, "the files stay in the node's memory", "trap '[[ $MEM == \"$SHM\"/cover139.* ]] && rm -rf -- \"$MEM\"' EXIT", ':', "Way"),
    (MK, "the main job may get the trial's node", '--exclude="$NODE1" ', '', "Way"),
    (MK, "the trial's node may be anything", '&& [[ $NODE1 =~ ^nid[0-9]{6}$ ]] ', '', "Stops"),
    (MK, "one node for the main job", '"-C cpu -N 1 ", \'-C cpu -N 2 ', '"-C cpu -N 1 ", \'-C cpu -N 1 ', "Way"),
    (MK, "another number of nodes passes", r'r"\ NumNodes=2(-2)?\ "', r'r"\ NumNodes=[0-9-]*\ "', "Stops"),
    (MK, "a missing input isn't seen", '[ -f "$f" ] && [ ! -L "$f" ] || stop "no input $f"; n', 'n', "Stops"),
    (MK, "a program isn't in the clone", "nd-unfolding/ensemble/ll5d139/own139.py\n", "", "Lists"),
    (MK, "the list of weights isn't in the clone", 'docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-launch-20261223/inputs/weights139.json\n', '', "Lists"),
    (MK, "the clipping files aren't listed", '    rows += [(v["sha256"], v["path"]) for v in json.loads((ROOT / WORLD).read_text())["clip_prep"].values()]\n', '', "Lists"),
    (MK, "the backgrounds of the shifted runs aren't listed", ', (r["background_sha256"], r["background"])]', ']', "Lists"),
    (MK, "a queued job of this test isn't seen", "'met_ ll5d139 ibu2d_ ibu5d_ cover139_\"'", "'met_ ll5d139 ibu2d_ ibu5d_\"'", "Stops"),
    (MK, "a queued job of OmniFold's test isn't seen by the login step", "'met_ ll5d139 ibu2d_", "'met_ ibu2d_", "Stops"),
    (JOB, "a queued job of OmniFold's test isn't seen by the job", "met_ ll5d139 ibu2d_", "met_ ibu2d_", "Stops"),
    (MK, "a fetch's results go to the open folder", '> "$SOUT/$x.out" 2>', '> "$OUT/$x.out" 2>', "Lists"),
    (MK, "a longer trial", '"00:30:00", "0.5"', '"01:30:00", "0.5"', "Stops"),
    (MK, "fewer tests than there are", "test_run_cover139.py:15", "test_run_cover139.py:14", "Lists"),
    (FE, "files of a failed job are fetched", '[ "$state" = "COMPLETED|0:0" ] && ', '', "Stops"),
    (FE, "a job that isn't done is fetched", ' && [ -f run/log/DONE-0 ]; then', '; then', "Stops"),
    (FE, "a changed archive is fetched", '[ "${s%% *}" = "$want" ]', 'true', "Stops"),
    (FE, "any size is fetched", '[ "$sum" -le "$MAX_BYTES" ]', 'true', "Stops"),
    (FE, "a running job is fetched", '! grep -qx "$id" <<< "$sq"', 'true', "Stops"),
    (UN, "a changed archive is unpacked", 'need(hashlib.sha256(raw).hexdigest() == want.pop(m.name),', 'need(want.pop(m.name),', "Way"),
    (UN, "a part that is missing isn't named", 'need(not want,', 'need(True,', "Way"),
    (UN, "a file replaces another", 'need(not set(got) & {*files, *old},', 'need(True,', "Way"),
    (UN, "a repeat from its first run's node", 'or every[first] != node,', 'or True,', "Way"),
    (UN, "an open folder", 'stat.S_IMODE(st.st_mode) == 0o700,', 'True,', "Way"),
    (UN, "the list inside an archive isn't compared", '== [tuple(r) for r in rows]', '!= []', "Way"),
]


def main():
    argv = sys.argv[1:]
    jobs = int(argv[argv.index("-j") + 1]) if "-j" in argv else 4
    only = [int(x) for x in (argv[:argv.index("-j")] + argv[argv.index("-j") + 2:] if "-j" in argv else argv)]
    missed, trees = [], queue.Queue()
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
    with tempfile.TemporaryDirectory(dir=ROOT.parent, prefix="mutants-cover139-") as t:
        for k in range(jobs):                                     # each worker has its own copy: links, so that nothing is copied but a changed file
            shutil.copytree(ROOT, Path(t) / f"repo{k}", copy_function=os.link, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", "receipts", ".git"))
            (Path(t) / f"repo{k}/.git").symlink_to(ROOT / ".git")  # the tests read pinned bytes from it
            trees.put(Path(t) / f"repo{k}" / PKG.relative_to(ROOT))

        def put(p, text):
            p.unlink()
            p.write_text(text)

        def one(i):
            file, name, old, new, group = FAULTS[i - 1]
            text = (PKG / file).read_text()
            if text.count(old) != 1:
                return i, name, None, f"its place is there {text.count(old)} times"
            here = trees.get()
            try:
                put(here / file, text.replace(old, new))
                if file == JOB:                                   # after the commit is pinned the job script comes from there: plant it in the tests' view, too
                    put(here / MK, (PKG / MK).read_text().replace('\nC = "', '\nC = "0" * 40  # was "'))
                r = subprocess.run([sys.executable, "-B", str(here / "tests/test_cover139.py"), group], capture_output=True, text=True, timeout=600, env=env)
                failed = sorted({x.split()[1] for x in r.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:"))} - ({"test_the_files_are_the_generators"} if file != UN else set()))
                return i, name, failed, "" if "Ran " in r.stderr else r.stderr[-500:]
            finally:
                for f in {file, MK}:
                    put(here / f, (PKG / f).read_text())
                trees.put(here)

        with ThreadPoolExecutor(jobs) as pool:
            for i, name, failed, why in pool.map(one, only or range(1, len(FAULTS) + 1)):
                print(f"{i:3d} {'noticed' if failed else 'NOT NOTICED'}  {name}  {failed} {why}", flush=True)
                if not failed:
                    missed.append(i)
    print(f"{len(only or FAULTS)} planted, {len(missed)} not noticed: {missed}")
    return int(bool(missed))


if __name__ == "__main__":
    sys.exit(main())
