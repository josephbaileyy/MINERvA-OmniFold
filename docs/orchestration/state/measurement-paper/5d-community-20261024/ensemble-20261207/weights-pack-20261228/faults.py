"""Plants one fault at a time in a copy of the programs; the tests must notice each, and pass on the unchanged programs.
python3 faults.py [program or words of a fault]... (WP_REPO and NDU as for the tests). A fault of the launch names the test case that has to notice it."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = os.environ.get("WP_REPO") or str(HERE.parents[6])
NB = [
    ("the 2,801 events left out", "        f = every\n", "        f = every - extra\n"),
    ("the 2,801 events put in, uncertainty not scaled", "V = {t: m if own and t in OWN_TERMS else m * np.outer(s, s) for t, m in V.items()}", "V = dict(V)"),
    ("muon bins summed with the fine cells' factors", "        f = every\n", "        f = g_b + extra\n"),
    ("flux mean without its weights", 'k["flux_weights"] if term == "flux" else None', "None"),
    ("a period not divided by its own truth", 'x[f"truth_{p}"], out=', 'x["truth_PA"], out='),
    ("scaling left out of the total", 'total = base + V["scaling"]', "total = 1 * base"),
    ("scaling added twice", 'total = base + V["scaling"]', 'total = base + 2 * V["scaling"]'),
    ("W from a variation", 'V["scaling"], whole_cells, outside = scaling(region, number, n, value, k)',
     'V["scaling"], whole_cells, outside = scaling(region, number, n, value * (1 + .05 * ev["pt"][:]), k)'),
    ("W not divided by the whole cell", "W = part / whole", "W = part / part.sum(axis=0)"),
    ("W divided by the bin", "W = part / whole", "W = part / part.sum(axis=1, keepdims=True)"),
    ("D left out of W D W^T", '@ np.array(k["scaling_16"]) @', "@"),
    ("muon-only step left out", "    if muon_only:\n        f = every\n", "    if False:\n        f = every\n"),
    ("muon-only step in bins that use eavail", "muon = set(edges) <= MUON_AXES", 'muon = set(edges) <= MUON_AXES | {"eavail"}'),
    ("muon-only step in all bins", "muon = set(edges) <= MUON_AXES", "muon = True"),
    ("own weights without q3 or W left out", "            if name in own:\n", "            if False:\n"),
    ("own weights with the central factor", "np.array(own[name])[row_off]", 'np.array(own["MaRES_0"])[row_off]'),
    ("own weights and the bin's factor too", "m if own and t in OWN_TERMS else m * np.outer(s, s)", "m * np.outer(s, s)"),
    ("own weights added for all unfoldings that have none", "if own and t in OWN_TERMS else", "if t in OWN_TERMS else"),
    ("falls back to the old way in muon bins", '        if "own_factor_by_pt" not in k:', '        k.setdefault("own_factor_by_pt")\n        if False:'),
    ("the old way isn't called a trial", 'print("TRIAL: ', 'print("'),
    ("own factors for some unfoldings accepted", "    if own and set(own) != {", "    if False and set(own) != {"),
    ("bin numbers for events without q3 or W accepted", "not muon_only and inside:", "False:"),
    ("no limit on the share outside the cells", "outside > OUTSIDE_MAX", "outside > 2"),
    ("untested quantity not named", 'else f"; {UNTESTED}"', 'else ""'),
    ("every bin called ours", "if whole_cells[i] and share[i] == 0", "if True"),
    ("muon bins of whole cells called ours", "if whole_cells[i] and share[i] == 0", "if whole_cells[i]"),
    ("replicas with 1/N", "ddof=1", "ddof=0"),
    ("weighted spread around the plain mean", "z = x - (w[:, None] * x).sum(axis=0) / w.sum()", "z = x - x.mean(axis=0)"),
    ("run periods without the factor for their number", "v2 / (1 - v2) *", "v2 *"),
    ("starting shape against the central value", 'x[g["shape_reference"]], out', 'x["truth_PA"], out'),
    ("negative weights cut off", "weights=w * phi[c], minlength=n)", "weights=np.maximum(w, 0) * phi[c], minlength=n)"),
    ("last edge outside", "i[x == e[-1]] = e.size - 2", "pass"),
    ("no warning for a ratio to nothing", "np.flatnonzero((x[n] <= 0) & (f > 0))", "()"),
    ("missing unfoldings accepted", "if need - set(held):", "if False:"),
    ("empty bins get numbers", "empty, alone = g_b <= 0", "empty, alone = g_b < 0"),
]
PW = [
    ("checksum of a source not compared", "if hashlib.sha256(raw).hexdigest() != digest:", "if False:"),
    ("the access time moves", "flags | keep", "flags"),
    ("the access time kept everywhere", "if file.startswith(SCRATCH) else 0", "if True else 0"),
    ("the access time kept nowhere", "if file.startswith(SCRATCH) else 0", "if False else 0"),
    ("a column with too few rows accepted", "        if w.size != n:", "        if False:"),
    ("weights of another central table accepted", 'if r["table_sha256"] != central[0]:', "if False:"),
    ("the events of a weight file not compared", 'if m["entry_sha256"] != central[1]:', "if False:"),
    ("an own table's column read in the central order", "    full[rows] = w\n", "    full[: w.size] = w\n"),
    ("the MINOS scale left out", "phi = phi * np.repeat(c, volume.size // c.size)", "pass"),
    ("the MINOS scale divided", "phi = phi * np.repeat(c, volume.size // c.size)", "phi = phi / np.repeat(c, volume.size // c.size)"),
    ("rows in another order accepted", "and not np.any(np.diff(rows) <= 0)", ""),
    ("the usual rows taken without comparing them", "        if not same_rows(central, t, got):", '        if got.size != t["entry"].size:'),
    ("a missing event of the fine grid becomes zero", "        if lacks.any():", "        if False:"),
    ("missing events without q3 or W become zero", "np.where(cell >= 0, 0, np.nan)", "np.where(cell >= 0, 0, 0.0)"),
    ("the weight file's table not compared", 'or m["table_sha256"] != r["table_sha256"]', ""),
    ("the bin volume left out", 'np.float64) * volume.ravel()', "np.float64) * np.ones(volume.size)"),
    ("an own table that lacks a usual event accepted", "            if gone.any():", "            if False:"),
    ("the factors aren't read back", "if factor(r, w, cell, volume).tobytes() != given.tobytes():", "if False:"),
    ("a line and its end written apart", 'sys.stdout.write(line + "\\n")', 'print(line)'),
    ("reading back compares nothing", "or d[:].tobytes() != w.tobytes()", ""),
    ("one unfolding packed twice accepted", "if len(set(once)) != len(once):", "if False:"),
    ("two files of one name in an archive accepted", "if len(found) != 1 or not found[0].isfile():", "if not found:"),
    ("overwrites", "    if os.path.lexists(path):", "    if False:"),
    ("negative weights accepted in every column", '        if r["name"] not in NEGATIVE:', "        if False:"),
    ("negative weights accepted in both members of the two pairs", 'r["name"] not in NEGATIVE', 'r["name"][:-2] not in ("HighQ2", "LowQ2")'),
    ("negative weights refused in HighQ2_1", '("HighQ2_1", "LowQ2_1"), 1e-4', '("LowQ2_1",), 1e-4'),
    ("negative weights refused in LowQ2_1", '("HighQ2_1", "LowQ2_1"), 1e-4', '("HighQ2_1",), 1e-4'),
    ("negative weights cut off", '        if r["name"] not in NEGATIVE:', '        w = np.maximum(w, 0)\n        if r["name"] not in NEGATIVE:'),
    ("any share of negative weights accepted", "if not amount <= NEGATIVE_MAX * total:", "if False:"),
    ("a larger share of negative weights accepted", '"LowQ2_1"), 1e-4', '"LowQ2_1"), 1.3e-4'),
    ("a column with a negative sum accepted", "NEGATIVE_MAX * total:", "NEGATIVE_MAX * total and amount < abs(total):"),
    ("a weight that isn't finite accepted", "    if not np.all(np.isfinite(w)):", "    if False:"),
    ("a cell with a cross section and a sum of zero accepted", "if np.any((x != 0) & (s == 0)):", "if False:"),
    ("a cell with opposite signs accepted", "if np.any((x != 0) & (np.sign(x) != np.sign(s))):", "if False:"),
    ("no factor in a cell with a negative sum", "where=x != 0)", "where=s > 0)"),
    ("cells with a negative sum aren't reported", "    if np.any(s < 0):", "    if False:"),
]
LA = [  # (what, file, old, new, test case)
    ("a node reads its own files back", "job.sh", "half=$((1 - N))", "half=$N", "from_the_submit_to_the_fetch"),
    ("a target folder that exists is used", "job.sh", 'mkdir "$STORE" ||', 'mkdir -p "$STORE" ||', "from_the_submit_to_the_fetch"),
    ("another list of sums accepted", "job.sh", '[ "${s%% *}" = "$SUMS" ] ||', "true ||", "the_job_stops"),
    ("changed files accepted by the job", "job.sh", "sha256sum -c --quiet --strict SHA256SUMS)", "true)", "the_job_stops"),
    ("another Python accepted", "job.sh", '[ "$have" = "$WANT" ] ||', "true ||", "another_python"),
    ("a failed task counts as good", "job.sh", 'exit "$rc"', "exit 0", "the_job_stops"),
    ("packed files stay writable", "job.sh", "-exec chmod 0440 {} +", "-exec true {} +", "from_the_submit_to_the_fetch"),
    ("the unpacked wheel stays in memory", "job.sh", """trap 'rm -rf -- "${LIB:?}"' EXIT\n""", "", "from_the_submit_to_the_fetch"),
    ("another wheel accepted", "submit.tmpl.sh", "sha256sum -c --strict SHA256SUMS ||", "true ||", "the_files_sent_and_their_tests"),
    ("a wheel that is cut short accepted", "submit.tmpl.sh", '&& [ "$(stat -c %s h5py.whl)" = "$WHEEL_BYTES" ] ', "", "the_files_sent_and_their_tests"),
    ("the script reads its own lines as the wheel", "submit.tmpl.sh", "\n{\nP=", "\nP=", "from_the_submit_to_the_fetch"),
    ("the launcher doesn't compare the wheel", "mk_launch.py", '[ "${w%% *}" = "$WHEEL_SHA" ] ||', "true ||", "the_launcher_sends_the_wheel_after_the_script"),
    ("a missing input accepted", "submit.tmpl.sh", '[ -f "$f" ] && [ -r "$f" ] || stop "no input $f"; ', "", "the_files_sent_and_their_tests"),
    ("a missing archive accepted", "submit.tmpl.sh", 'sub(/!.*/, "", $8); print $8;', 'if ($8 !~ /!/) print $8;', "the_files_sent_and_their_tests"),
    ("failed tests accepted", "submit.tmpl.sh", '[ "$rc" -eq 0 ] && grep -q "^Ran $NTESTS tests " "$PW/logs/tests.log" && ', "", "the_files_sent_and_their_tests"),
    ("the queue looked at only once", "submit.tmpl.sh", "TT=\nfenced\nSENT=1\n", "TT=\nSENT=1\n", "the_queue_the_quotas_and_the_room"),
    ("a full project space accepted", "submit.tmpl.sh", "$3 - $2 >= g && ", "", "the_queue_the_quotas_and_the_room"),
    ("too few free files in the project space accepted", "submit.tmpl.sh", " && $6 - $5 >= f", "", "the_queue_the_quotas_and_the_room"),
    ("half the balance not compared", "submit.tmpl.sh", " && n <= ($5 - $4) / 2", "", "the_queue_the_quotas_and_the_room"),
    ("a target folder that exists is accepted at the login", "submit.tmpl.sh", '[ ! -e "$STORE" ] && [ ! -L "$STORE" ] ||', "true ||", "the_queue_the_quotas_and_the_room"),
    ("the first try's folder stops the new one", "submit.tmpl.sh", ' | grep -vxF "$P/$ENDED/job.jobid"', "", "from_the_submit_to_the_fetch"),
    ("submitted twice", "submit.tmpl.sh", '[ -z "$old" ] ||', "true ||", "from_the_submit_to_the_fetch"),
    ("no cancel after a failed sbatch", "submit.tmpl.sh", "\nSENT=1\n", "\nSENT=\n", "the_submission"),
    ("a job on one node accepted", "submit.tmpl.sh", "[[ $kv =~ \\ NumNodes=2(-2)?\\  ]] && ", "", "the_submission"),
    ("a job that isn't held accepted", "submit.tmpl.sh", "[[ $kv =~ \\ Reason=JobHeld(User)?\\  ]] && ", "", "the_submission"),
]


def launch(job):
    """A fault of the launch: planted, the scripts written again, and then the one test case."""
    what, name, old, new, case = job
    with tempfile.TemporaryDirectory() as t:
        d = Path(t, "p"); d.mkdir()
        for p in HERE.iterdir():
            if p.is_file():
                shutil.copy(p, d)
        s = (d / name).read_text()
        if s.count(old) != 1:
            return what, f"NOT PLANTED: {s.count(old)} places"
        (d / name).write_text(s.replace(old, new))
        env = {**os.environ, "TMPDIR": t, "WP_REPO": REPO}
        r = subprocess.run([sys.executable, "-B", str(d / "mk_launch.py"), "--repo", REPO], capture_output=True, text=True, env=env, timeout=60)
        if r.returncode:
            return what, "NOT WRITTEN"
        r = subprocess.run([sys.executable, "-B", str(d / "test_launch.py"), f"{'Committed' if 'wheel_after' in case else 'Launch'}.test_{case}"], cwd=t, capture_output=True, text=True, env=env, timeout=300)
        return what, "noticed" if r.returncode == 1 and "FAILED (failures=" in r.stderr else "MISSED"


def one(job):
    if len(job) == 5:
        return launch(job)
    program, test, (what, old, new) = job
    with tempfile.TemporaryDirectory() as t:
        if old is None:
            r = subprocess.run([sys.executable, "-B", str(HERE / test)], cwd=t, capture_output=True, text=True, env={**os.environ, "TMPDIR": t}, timeout=300)
            return what, "passes" if r.returncode == 0 and r.stderr.rstrip().endswith("OK") else "BROKEN"
        for name in ("newbins.py", "made_up.py", "pack_weights.py", test):
            shutil.copy(HERE / name, t)
        p = Path(t, program)
        s = p.read_text()
        if s.count(old) != 1:
            return what, f"NOT PLANTED: {s.count(old)} places"
        p.write_text(s.replace(old, new))
        r = subprocess.run([sys.executable, test], cwd=t, capture_output=True, text=True, env={**os.environ, "TMPDIR": t}, timeout=300)
        return what, "noticed" if r.returncode == 1 and "FAILED (" in r.stderr else "MISSED"


if __name__ == "__main__":
    only = sys.argv[1:]
    jobs = [("newbins.py", "test_newbins.py", f) for f in NB] + [("pack_weights.py", "test_pack.py", f) for f in PW]
    jobs = [j for j in jobs if not only or any(o in j[2][0] or o == j[0] for o in only)]
    launches = [j for j in LA if not only or any(o in j[0] or o == j[1] for o in only)]
    unchanged = [(p, t, (f"unchanged {p}", None, None)) for p, t in dict.fromkeys(j[:2] for j in jobs)]
    with ThreadPoolExecutor(3) as pool:
        got = list(pool.map(one, unchanged + jobs + launches))
    for what, answer in got:
        print(f"{answer:12s} {what}")
    print(sum(a == "noticed" for _, a in got), "of", len(jobs) + len(launches), "noticed")
    sys.exit(any(a not in ("noticed", "passes") for _, a in got))
