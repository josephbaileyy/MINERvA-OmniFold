#!/usr/bin/env python3
"""Tests of steps 0 and A's job (local; no NERSC, nothing from MINERvA).   STEPA_ROOT=<conda folder with ROOT 6.28, xrootd> STEPA_PY=<python with uproot, awkward> python3 -B tests/test_job.py

job.sh runs whole, with its constants block rewritten and two periods with few files: real ROOT, a real xrootd server with made-up files, real git, the real StepATables.h, patches, and
access-time helper. The event program around StepATables.h is a stand-in (fake_event_program.cpp). Every case is one run; they run side by side. Without the two variables: skipped."""
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
READ = Path(os.environ.get("STEPA_READ") or PKG.parent / "read-test")
REPO = Path(os.environ.get("STEPA_REPO") or Path(__file__).resolve().parents[8])
REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/new-event-files-20270101"
STORE = "pnfs/fnal.gov/usr/minerva/persistent/OpenData"
ROOT, PY = os.environ.get("STEPA_ROOT"), os.environ.get("STEPA_PY")
SRC = "MINERvA101/MINERvA-101-Cross-Section"
PINNED = "486e53e677eb64eb9d622ff6e5daecb3e62aab22"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
run = lambda *a, **k: subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True, **k)
KEEP = {"old_data_1L_0", "old_data_1L_1", "old_data_1L_2", "new_data_1L_0", "new_data_1L_1", "new_data_1L_2", "old_mc_1L_0", "old_mc_1L_1", "new_mc_1L_0", "new_mc_1L_1",
        "old_data_1L_14", "old_data_1A_8",      # these two have no exposure, the first one no rows either
        "old_data_1A_0", "old_data_1A_1", "old_data_1A_7", "new_data_1A_0", "new_data_1A_1", "old_mc_1A_0", "new_mc_1A_0"}

REST = "1B 1C 1D 1E 1F 1G 1M 1N 1O 1P".split()
MORE = {f"{v}_{s}_{p}_0" for v in ("old", "new") for s in ("data", "mc") for p in REST}      # only in the case "all periods"; there the two files without events are left out
NOT_THERE = {"old_data_1A_1", "new_data_1A_1"}

CASES = {                                 # name: (settings for the event program, edits of the job, something done before)
    "good": ({}, {}, None),
    "all periods": ({}, {}, None),
    "weight": ({"FAKE_WEIGHT": "1"}, {}, None),
    "truth": ({"FAKE_TRUTH": "1"}, {}, None),
    "data": ({"FAKE_DATA": "1"}, {}, None),
    "cut": ({"FAKE_CUT": "1"}, {}, None),
    "background": ({"FAKE_BKG": "1"}, {}, None),
    "modes": ({"FAKE_MODES": "1"}, {}, None),
    "loud": ({}, {' LD_PRELOAD="$T/noatime.so"': ""}, None),
    "bad exposure": ({}, {}, "meta"),
    "no exposure in A": ({}, {}, "use"),
    "no room": ({}, {'timeout -k 10 $T_RUN "$BIN"': """bash -c 'trap "" XFSZ; ulimit -f 40; exec "$@"' x timeout -k 10 $T_RUN "$BIN\""""}, None),
    "no room for copies": ({}, {'timeout -k 10 $T_SLIM python3': """bash -c 'trap "" XFSZ; ulimit -f 40; exec "$@"' x timeout -k 10 $T_SLIM python3"""}, None),
    "no weight": ({"FAKE_NOWEIGHT": "1"}, {}, None),
    "crash": ({"FAKE_CRASH": "Playlist1A"}, {}, None),
    "late column": ({"FAKE_LATE": "Playlist1A"}, {}, None),
    "atime": ({}, {'STEPA_NOATIME="$OURS"': 'STEPA_NOATIME='}, None),
    "flux moved": ({"FAKE_FLUX": "1"}, {}, None),
    "unreached": ({}, {"DOORS": "closed"}, None),
    "other size": ({}, {}, "size"),
    "broken file": ({}, {}, "broken"),
    "no build": ({"FAKE_BUILD": "1"}, {}, None),
    "other patch": ({}, {"PATCHED=0": "PATCHED=5"}, None),
    "changed file": ({}, {}, "package"),
    "missing old": ({}, {}, "missing"),
    "signal": ({"FAKE_SLOW": "1"}, {}, "signal"),
    "rows": ({}, {}, ("tables.py", "if t.num_entries != end[-1]:", "if True:")),                                                                    # three messages with numbers of rows in them
    "raw error": ({}, {}, ("tables.py", "                agree(rec)\n", "                raise ValueError(f'shape 4711, {len(rec[chr(114) + chr(117) + chr(110)])} rows')\n")),
    "slim rows": ({}, {}, ("../read-test/rootio.py", "if new.GetEntries() != tree.GetEntries():", "if True:")),
    "late atime": ({}, {'say "4 period 1L done, and the same as version 2"': 'export LATE=1', 'STEPA_NOATIME="$OURS"': 'STEPA_NOATIME="${LATE:-$OURS}"'}, None),
}
if os.environ.get("STEPA_CASES"):                                  # for the planted faults: only these cases run, and only they are checked
    CASES = {k: CASES[k] for k in os.environ["STEPA_CASES"].split(",")}


@unittest.skipUnless(ROOT and PY, "STEPA_ROOT and STEPA_PY are not set: no ROOT here")
class Job(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(dir="/dev/shm", prefix="stepa-test-"))
        cls.addClassCleanup(shutil.rmtree, cls.d)
        cls.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "MNV101_", "GIT_", "PYTHON", "FAKE_"))}, "PATH": f"{ROOT}/bin:{os.environ['PATH']}", "ROOTSYS": ROOT}
        cls.rows = [ln.split("\t") for ln in (PKG / "files.tsv").read_text().splitlines() if ln.split("\t")[0] in KEEP | MORE]
        cls.old = "/pscratch/sd/j/josephrb"
        (cls.d / "files.tsv").write_text("".join("\t".join([*r[:6], r[6].replace(cls.old, "") if r[1] == "old" else r[6], r[7]]) + "\n" for r in cls.rows))
        (cls.d / "root").mkdir()
        run(f"{ROOT}/bin/python3", "-B", PKG / "tests/make_world.py", cls.d / "files.tsv", cls.d / "ours", cls.d / "root", cls.d / "columns.json", env=cls.env)
        inc = cls.d / "inc/event"
        inc.mkdir(parents=True)
        shutil.copy(PKG / "StepATables.h", inc)
        r = subprocess.run(f"/usr/bin/g++ -std=c++17 -O1 -Wall -Wextra -Werror -isystem {ROOT}/include -I{inc.parent} {PKG}/tests/fake_event_program.cpp -o {cls.d}/program -L{ROOT}/lib -Wl,-rpath,{ROOT}/lib "
                           "-lCore -lRIO -lTree -lNet -lCling -Wl,--allow-shlib-undefined -Wl,--no-as-needed", shell=True, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-3000:]
        with socket.socket() as s, socket.socket() as s2:
            s.bind(("127.0.0.1", 0)); s2.bind(("127.0.0.1", 0))
            cls.port, cls.closed = s.getsockname()[1], s2.getsockname()[1]
        (cls.d / "x.cfg").write_text(f"all.export / r/o\noss.localroot {cls.d}/root\nall.adminpath {cls.d}/adm\nall.pidpath {cls.d}/adm\n")
        cls.server = subprocess.Popen([f"{ROOT}/bin/xrootd", "-p", str(cls.port), "-c", str(cls.d / "x.cfg"), "-l", str(cls.d / "x.log"), "-I", "v4"], env=cls.env)
        cls.addClassCleanup(cls.server.wait)
        cls.addClassCleanup(cls.server.terminate)
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", cls.port), 1).close()
                break
            except OSError:
                time.sleep(0.1)
        with ThreadPoolExecutor(int(os.environ.get("STEPA_JOBS", "5"))) as ex:
            cls.got = dict(zip(CASES, ex.map(cls.case, CASES)))

    @classmethod
    def case(cls, name):
        extra, edits, before = CASES[name]
        d = cls.d / name.replace(" ", "-")
        code, ps, shm, canon = d / "code", d / "ps", d / "shm", d / "ps/MINERvA-OmniFold"
        pkg, read = code / REL / "step-a", code / REL / "read-test"
        shutil.copytree(PKG, pkg, ignore=shutil.ignore_patterns("tests", "__pycache__"))
        shutil.copytree(READ, read, ignore=shutil.ignore_patterns("tests", "__pycache__"))
        ps.mkdir(parents=True)
        ours = ps / "minerva"
        shutil.copytree(cls.d / "ours/minerva", ours)
        for p in ours.rglob("*.root"):                             # an access time older than the change time: an ordinary opening would move it
            os.utime(p, (1e9, 1.1e9))
        if before == "meta":
            p = next(ours.rglob(next(r[6].rsplit("/", 1)[1] for r in cls.rows if r[0] == "old_mc_1L_0")))
            with open(p, "r+b") as fh:
                fh.seek(int((cls.d / "ours/second-pot").read_text()))
                fh.write(b"\0" * 40)
            os.utime(p, (1e9, 1.1e9))
        if before == "missing":
            next(ours.rglob(next(r[6].rsplit("/", 1)[1] for r in cls.rows if r[0] == "old_data_1A_7"))).unlink()
        size = lambda p: (cls.d / f"root{p}").stat().st_size
        out, every = [], name == "all periods"
        for r in cls.rows:
            if r[0] in (NOT_THERE if every else MORE):
                continue
            if r[1] == "old":
                r = [*r[:6], r[6].replace(cls.old, str(ps)), r[7]]
            else:
                r = [*r[:5], str(size(r[6]) + (before == "size" and r[0] == "new_data_1A_0")), r[6], r[7]]
            if before == "use" and r[0] == "old_data_1L_14":
                r = [*r[:7], "A"]
            out.append(r)
        if before == "broken":
            b = next(r for r in out if r[0] == "new_data_1A_0")
            other = Path(cls.d / f"root{b[6]}.broken")
            other.write_bytes(b"x" * 500)
            b[5], b[6] = "500", b[6] + ".broken"
        (pkg / "files.tsv").write_text("".join("\t".join(r) + "\n" for r in out))
        shutil.copy(cls.d / "columns.json", pkg / "columns.json")
        src = canon / SRC
        pins = [ln.split() for ln in (PKG / "sources.sha256").read_text().splitlines()]
        for n, (h, f) in enumerate(pins):                         # the event program is the pinned one, from the commit that has it; the headers beside it are made up
            (src / f).parent.mkdir(parents=True, exist_ok=True)
            (src / f).write_bytes(subprocess.run(["git", "-C", str(REPO), "show", f"{PINNED}:{SRC}/{f}"], check=True, capture_output=True).stdout if n == 0 else b"made up")
            if n == 0:
                assert sha(src / f) == h, f
        (pkg / "sources.sha256").write_text("".join(f"{sha(src / f)} {f}\n" for _, f in pins))
        flux = canon / "MINERvA101/opt/etc/MParamFiles/data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt"
        flux.parent.mkdir(parents=True)
        flux.write_text("made up\n")
        (canon / "setup_salloc_env.sh").write_text(f"export PATH={d}/bin:{ROOT}/bin:$PATH ROOTSYS={ROOT} PYTHONPATH=\n")
        (d / "bin").mkdir()
        slow = '[ -z "${FAKE_SLOW:-}" ] || sleep 600; '
        for n, b in {"cmake": 'exit "${FAKE_BUILD:-0}"', "gcc": 'exec /usr/bin/gcc "$@"',
                     "make": f'cmp ../src/event/StepATables.h {PKG}/StepATables.h && (echo "#!/bin/bash"; echo \'{slow}exec {cls.d}/program "$@"\') > runEventLoopOmniFold; chmod 755 runEventLoopOmniFold; '
                             f'[ -z "${{FAKE_FLUX:-}}" ] || touch -a -d 2020-01-01 {flux}',
                     "py": f'case "$*" in *uproot.__version__*) echo python 3.10.19 numpy 2.2.6 uproot 5.6.9 awkward 2.8.11;; *) exec {PY} "$@";; esac'}.items():
            (d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (d / "bin" / n).chmod(0o755)
        shm.mkdir(); (ps / "stepa-t2").mkdir()
        t = (PKG / "job.sh").read_text()
        a, b = t.index("# --- environment-bound"), t.index("# --- end of the block")
        blk, up, down = t[a:b], f"root://127.0.0.1:{cls.port}/", f"root://127.0.0.1:{cls.closed}/"
        for k, v in {"P": ps, "HOME_N": d, "PY": d / "bin/py", "SHM": shm, "DOORS": f'"{down}"' if edits.get("DOORS") else f'"{down} {up}"', "FLUX_SHA": sha(flux), "SETUP_SHA": sha(canon / "setup_salloc_env.sh"),
                     "NEED_SHM_KIB": 1000}.items():
            blk, n = re.subn(rf"^{k}=(\"[^\"]*\"|\S+)", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        t = t[:a] + blk + t[b:]
        for x, y in {**edits, **({} if every else {'REST="1A 1B 1C 1D 1E 1F 1G 1M 1N 1O 1P"': 'REST="1A"'}), "timeout 120 xrdfs \"${d%/}\"": "timeout 5 xrdfs \"${d%/}\""}.items():
            if x != "DOORS":
                assert t.count(x) == 1, (x, t.count(x))
                t = t.replace(x, y)
        (pkg / "job.sh").write_text(t)
        run("bash", pkg / "pack.sh")
        if isinstance(before, tuple):
            s = (pkg / before[0]).read_text()
            assert s.count(before[1]) == 1, before
            (pkg / before[0]).write_text(s.replace(before[1], before[2]))
            run("bash", pkg / "pack.sh")
        if before == "package":
            (pkg / "tables.py").write_text((pkg / "tables.py").read_text() + "\n")
        g = lambda *a: run("git", "-C", code, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null", *a).stdout.strip()
        g("init", "-q"); g("add", "-A"); g("commit", "-q", "-m", "t")
        p = subprocess.Popen(["bash", str(pkg / "job.sh"), str(code), g("rev-parse", "HEAD")], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             env={**cls.env, **extra, "SLURM_JOB_ID": "77"}, start_new_session=True)
        if before == "signal":
            while not (ps / "stepa-t2/evlogs/old-1L.log").exists() and p.poll() is None:
                time.sleep(0.2)
            p.send_signal(signal.SIGTERM)
        try:
            text = p.communicate(timeout=60 if before == "signal" else 400)[0]
        except subprocess.TimeoutExpired:                          # the job didn't end its own children
            os.killpg(p.pid, signal.SIGKILL)
            subprocess.run(["pkill", "-f", f"{shm}/"])
            text = p.communicate()[0] + "\nthe job did not end"
        left = [x.name for x in shm.iterdir()]
        alive = subprocess.run(["pgrep", "-g", str(p.pid)], capture_output=True, text=True).stdout.split()
        alive += subprocess.run(["pgrep", "-f", f"{shm}/"], capture_output=True, text=True).stdout.split()
        if os.environ.get("STEPA_KEEP"):
            Path(os.environ["STEPA_KEEP"], name.replace(" ", "-") + ".txt").write_text(text)
        return {"rc": p.returncode, "out": text, "left": left, "alive": alive, "w": ps / "stepa-t2", "ours": ours}

    def check(self, name, rc, *lines):
        if name not in self.got and "STEPA_CASES" in os.environ:
            return None
        g = self.got[name]
        self.assertEqual(g["rc"], rc, g["out"][-3000:])
        for ln in lines:
            self.assertRegex(g["out"], ln)
        self.assertEqual((g["left"], g["alive"]), ([], []), "the memory folder is not empty, or a process is left")
        self.assertNotIn("4711", g["out"], "a count of the event program is in the job's log")
        self.assertRegex(g["out"].splitlines()[-1], rf"^STEPA rc={rc} ")
        self.assertEqual("TABLES COMPLETE" in g["out"], rc == 0 or name in ("late atime", "flux moved"))
        return g

    def test_good(self):
        g = self.check("good", 0, r"(?m)^SAME AS VERSION 2: (old|new) 1L\n(.*\n)*SAME AS VERSION 2: (old|new) 1L\n", r"no answer from", r"SLIM: 8 new files there\n", r"(?m)^NO TABLE old_data_1A_8: no exposure, with rows\nNO TABLE old_data_1L_14: no exposure, no rows\nTABLES COMPLETE: 17 of 19\n", r"times of 11 of our event files unchanged",
                       r"COLUMNS truth: 2 used in a whole file, not in the slim copies' list: \['mc_rare'\]", r"RUN weights rc=0")
        if g is None:
            return
        self.assertNotRegex(g["out"], r"\b\d+ rows|events: \d|KiB|seconds")
        self.assertEqual(set(re.findall(r"(?m)^CODE .*", g["out"])), {"CODE runs-not-the-file-names in new-1A-make", "CODE runs-not-the-file-names in old-1A-make",
                         "CODE old-file-without-exposure-no-rows in old-1L-make", "CODE old-file-without-exposure-with-rows in old-1A-make"})      # planted in the made-up files
        self.assertEqual(g["out"].count("of our event files unchanged"), 2, "after 1L and at the end")
        self.assertEqual({p.stat().st_atime for p in g["ours"].rglob("*.root")}, {1e9})
        r = subprocess.run([PY, "-B", str(PKG / "tests/check_tables.py"), str(g["w"]), str(self.d / "good/code" / REL / "step-a/files.tsv"), str(self.d / "root")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])

    def test_all_periods_and_the_reading_programs(self):
        """Both versions, all twelve periods, gates with two rows. With STEPA_READERS="<compare.py> <second.py>" the two comparison programs, which aren't in this package, read these tables. Made-up
        events pass none of their limits, so there is no verdict. But a table that they refuse makes every number null, and here the counts of events have to be there, the same from both."""
        g = self.check("all periods", 0, r"TABLES COMPLETE: 55 of 57\n", *(f"TABLES {v} {p}: all written" for v in ("old", "new") for p in ("1L", "1A", *REST)))
        if g is None:
            return
        made, twice = g["w"] / "tables/A", 0
        with tempfile.TemporaryDirectory(dir=self.d) as tmp:
            tmp = Path(tmp)
            (tmp / "tables").mkdir()
            for p in made.iterdir():
                shutil.copy(p, tmp / "tables")
            r = subprocess.run([PY, "-c", "import json, sys, numpy as np\nfrom pathlib import Path\nn = 0\nfor p in Path(sys.argv[1]).glob('*_data_*.npz'):\n    z = np.load(p); m = json.loads(str(z['meta']))\n"
                                "    assert m['rows_read'] == m['rows_written'] and all('rec_cut_' + c in z for c in m['cuts'])\n    n += len(z['rec_run']) > len(z['ref_run'])\nprint(n)", str(tmp / "tables")], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            self.assertEqual(int(r.stdout), len(list((tmp / "tables").glob("*_data_*"))), "a data file without a gate that has two rows")
            if not os.environ.get("STEPA_READERS"):
                return
            run(sys.executable, "-B", PKG / "choose.py", self.d / "all-periods/code" / REL / "step-a/files.tsv", tmp / "expected.json", tmp / "step0.json")
            e = [0, 1, 20.0]
            (tmp / "u.json").write_text(json.dumps({"muon": {"pt_edges": e, "pz_edges": e, "cells": [0, 1, 2, 3], "u": [0.1] * 4}, "scale": {"muon_p": 0.1, "recoil": 0.1}, **{k: {"edges": e, "u": [0.1] * 2} for k in ("eavail", "q3", "w_had")}}))
            got = []
            for k, program in enumerate(os.environ["STEPA_READERS"].split()):
                r = subprocess.run([PY, "-B", program, str(tmp / "tables"), str(tmp / "expected.json"), str(tmp / "u.json"), str(tmp / f"out{k}")], capture_output=True, text=True)
                self.assertIn(r.returncode, (0, 1), r.stderr[-2000:])
                got.append(json.loads((tmp / f"out{k}/numbers.json").read_text()))
                if os.environ.get("STEPA_KEEP"):
                    shutil.copytree(tmp / f"out{k}", Path(os.environ["STEPA_KEEP"], f"reader{k}"), dirs_exist_ok=True)
            self.assertEqual(len(got), 2)
            for n in got:
                for p in ("1L", "1A", *REST):
                    self.assertTrue(any(v is not None for k, v in n.items() if k.startswith(p + "/")), f"{p}: every number is null, so the tables were refused")
            self.assertEqual({k for k, v in got[0].items() if v is None}, {k for k, v in got[1].items() if v is None})

    def test_another_answer_than_version_2(self):
        self.check("weight", 2, r"(?m)^CODE simulated-signal-rows-differ in (old|new)-1L-same$", "STOP period 1L; the others weren't started")
        self.check("background", 2, r"(?m)^CODE simulated-background-rows-differ in (old|new)-1L-same$", "STOP period 1L")
        self.check("modes", 2, "CODE its log says: STEP A, in old-1L", "STOP period 1L")
        self.check("truth", 2, "CODE true-events-differ in ", "STOP period 1L")
        self.check("data", 2, "CODE data-rows-differ in ", "STOP period 1L")
        self.check("no weight", 2, "CODE weight-not-a-number in old-1L-make", "STOP period 1L")
        self.check("cut", 2, "CODE cuts-differ-from-version-two in ", "STOP period 1L")

    def test_numbers_of_events_stay_on_scratch(self):
        for name, code, raw in (("rows", "CODE number-of-rows in old-1L-make", r"STOP \w+: \d+ rows, the files have \d+"), ("raw error", "CODE no-code-word in old-1L-make", r"ValueError: shape 4711, \d+ rows"),
                                ("slim rows", r"SLIM new_\w+, try 2, failed: number-of-rows", r"\d+ rows, not \d+")):
            g = self.check(name, 2, code)
            if g:
                self.assertNotRegex(g["out"], r"\d+ rows|rows, |Traceback|ValueError")
                self.assertTrue(any(re.search(raw, p.read_text()) for p in (g["w"] / "why").iterdir()), "the whole message is on scratch")

    def test_reading_and_writing(self):
        for name, log, what in (("loud", "old-1L.log", "is open without O_NOATIME"), ("bad exposure", "old-1L.log", "POT_Used can't be read in"), ("no room", "old-1L.log", "")):
            g = self.check(name, 2, r"RUN old-1L rc=[1-9]", "STOP period 1L")
            self.assertTrue(g is None or what in (g["w"] / "evlogs" / log).read_text())
        self.check("no room for copies", 2, r"SLIM new_\w+, try 2, failed: (writing|other|number-of-rows)", "STOP a slim copy")

    def test_stops(self):
        self.check("crash", 2, "RUN old-1A rc=1", "CODE its log says: Error, in old-1A", "FAILED: old-1A", "STOP a period")
        self.check("late column", 2, "RUN old-1A rc=0", "CODE its log says: Can't find, in old-1A", "FAILED: old-1A", "STOP a period")
        g = self.check("atime", 2, r"STOP the times of \d+ of our event files moved", "STOP period 1L moved a time of our event files; the others weren't started")
        self.assertTrue(g is None or "RUN old-1A" not in g["out"])
        self.check("late atime", 2, "-- 5 all periods done", r"TABLES COMPLETE: 17 of 19\n(.*\n)*STOP the times of \d+ of our event files moved")
        self.check("flux moved", 2, "times moved: tell cov2d")
        self.check("unreached", 4, "NOT REACHED")
        self.check("other size", 2, r"SLIM new_data_1A_0: the store says \[\d+\] bytes", "STOP a slim copy")
        self.check("broken file", 2, "SLIM new_data_1A_0, try 2, failed: other", "STOP a slim copy")
        self.check("no build", 2, "the build failed; no event was read")
        self.check("other patch", 2, "the patched program isn't the reviewed one")
        self.check("changed file", 2, "another sum")
        self.check("signal", 2, "STOP signal")
        self.check("no exposure in A", 2, "CODE no-exposure in old-1L-make", "STOP period 1L; the others")
        self.check("missing old", 2, "one of our event files isn't there")


@unittest.skipUnless(PY, "STEPA_PY is not set")
class Small(unittest.TestCase):
    """Single functions of tables.py, for what the made-up files can't show."""
    def call(self, code, *a):
        r = subprocess.run([PY, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1])\nimport numpy as np, tables as t\n" + code, str(PKG), *map(str, a)], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_sound(self):
        cols = ("c = {k: np.ones(2, v) for k, v in {**t.TYPES, **t.MC_TYPES}.items()}; c['frag_pot'] = np.array([1e15, 2e15]); pot = 3e15; s = 'mc'\n")
        data = "s = 'data'; c = {k: v for k, v in c.items() if k in t.TYPES}; "
        for change, want in {"": None, data: None, "pot *= 1 + 9e-5": None, "pot *= 1 + 2e-4": "sum of its parts", "pot *= 1 - 2e-4": "sum of its parts", "pot *= 2; c['frag_pot'][:] = np.nan": None, "pot = 0.": "no exposure",
                             "pot = np.nan": "no exposure", "c['rec_w'][0] = np.nan": "a weight in rec_w", "c['ref_w_truth'][0] = np.inf": "a weight in ref_w_truth", "c['rec_w_minos'][0] = np.nan": None,
                             "c['rec_eavail'] = np.ones(2, np.float32)": "rec_eavail has", "c['rec_eavail'] = np.ones(2, int)": "rec_eavail has", "c['rec_cut_apothem'] = np.ones(2)": "rec_cut_apothem has",
                             "c['frag_run'] = np.ones(2)": "frag_run has", "del c['rec_ann_z']": "['rec_ann_z']", "c['rec_more'] = np.ones(2)": "['rec_more']", "s = 'data'": "missing or unknown", data + "s = 'mc'": "missing or unknown",
                             "c['rec_q3'] = np.ones(3)": "differ in length", "c['ref_true_w'] = np.ones(3)": "differ in length", "c['rec_use'][0] = 0": "doesn't fit", "c['rec_use'][0] = 4": None, "c['rec_use'][0] = 5": "doesn't fit",
                             "c['rec_use'][0] = -1": "doesn't fit", "c['rec_selected'][0] = False; c['rec_use'][0] = -1": "doesn't fit", data + "c['rec_use'][0] = 2": "doesn't fit", "c['rec_selected'][0] = False": "doesn't fit", "c['rec_selected'][0] = False; c['rec_use'][0] = 0": None,
                             "c['rec_slice'][0] = -1": None, "c['rec_slice'][1] = -2": "slice below -1", data + "c['rec_slice'][0] = -1": None, data + "c['rec_slice'][1] = -2": "slice below -1"}.items():
            rc, text = self.call(cols + change + "\nt.sound('x', s, c, pot)")
            self.assertEqual(rc, 2 if want else 0, change + text)
            self.assertIn(want or "", text)
        rc, text = self.call("t.make('no', 'no', 'old', '1_L', 'no', 'no', 'no')")
        self.assertEqual(rc, 2, text)
        self.assertIn("a period's name", text)

    def test_sums(self):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            d = Path(d)
            (d / "f.tsv").write_text("a\told\tdata\t1L\t1\t5\t/x/a.root\tA\nb\told\tdata\t1L\t2\t5\t/x/b.root\tA\n")
            (d / "o/A").mkdir(parents=True)
            (d / "no-exposure").mkdir()
            (d / "o/A/a.npz").write_bytes(b"1")
            go = lambda to: self.call("t.sums(*sys.argv[2:])", d / "o", d / "f.tsv", d / to)
            self.assertIn("tables missing: ['A/b.npz']", go("1")[1])
            (d / "o/A/b.npz").write_bytes(b"2")
            self.assertEqual(go("2"), (0, "TABLES COMPLETE: 2 of 2\n"))
            (d / "o/A/c.npz").write_bytes(b"3")
            self.assertIn("too many: ['A/c.npz']", go("3")[1])
            (d / "o/A/c.npz").unlink()
            none = lambda n, **more: (d / f"no-exposure/{n}.json").write_text(json.dumps({"no_table": n, "rows": 0, **more}))
            line = "{}\t{}\t{}\t1L\t3\t5\t/x/c.root\t{}\n"
            first = (d / "f.tsv").read_text()
            for k, (version, sample, use, good) in enumerate([("old", "data", "step0", True), ("old", "data", "A", False), ("new", "data", "step0", False), ("old", "mc", "step0", False)]):
                (d / "f.tsv").write_text(first + line.format("c", version, sample, use))
                none("c")
                rc, text = go(f"4{k}")
                self.assertEqual((rc, text if good else "named without exposure, but not an old data file of step 0 alone: ['c']" in text), (0, "NO TABLE c: no exposure, no rows\nTABLES COMPLETE: 2 of 3\n") if good else (2, True), text)
            (d / "f.tsv").write_text(first + line.format("c", "old", "data", "step0"))
            none("c", rows=4711)
            self.assertEqual(go("5"), (0, "NO TABLE c: no exposure, with rows\nTABLES COMPLETE: 2 of 3\n"))
            (d / "o/step0").mkdir()
            (d / "o/step0/c.npz").write_bytes(b"3")                # a table and a name for the same file
            self.assertIn("too many: ['step0/c.npz']", go("6")[1])
            (d / "o/step0/c.npz").unlink()
            none("c", no_table="a")
            self.assertEqual(go("7")[0], 2)
            none("c"), none("z")
            self.assertIn("alone: ['z']", go("8")[1])

    def test_the_empty_run_goes_out_in_both_versions(self):
        rows = [ln.split("\t") for ln in (PKG / "files.tsv").read_text().splitlines()]
        self.assertEqual([(r[1], r[2], r[3], r[7]) for r in rows if r[4] == "19169"], [("old", "data", "1L", "step0")])
        self.assertEqual([sum(r[1] == v and r[7] == u for r in rows) for v, u in (("old", "A"), ("new", "A"), ("old", "step0"), ("new", "step0"))], [86, 86, 1749, 0])
        self.assertTrue(all(int(r[5]) > 1e6 for r in rows if r[1] == "new"), "no new file has the size of an empty run")

    def test_slim_looks_at_its_copy(self):
        stub = """import os
W = os.environ.get("WRONG", "")
class ROOT:
    class TFile: kWriteError, kRecovered = 1, 2
class Tree:
    def GetEntries(self): return 4 if W == "rows" else 5
    def GetEntry(self, k): assert k == 4; return 0 if W == "last" else 8
class File:
    def TestBit(self, b): return W == {1: "write", 2: "recovered"}[b]
    def Get(self, n): return None if W == "tree" else Tree()
    def Close(self): pass
def stop(why): print("STOP", why); raise SystemExit(2)
created = lambda to, like: File()
opened = lambda name: File()
def slim(name, columns, kind, to): created(to, None); return {"rows": {"Meta": 5}}
"""
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            Path(d, "rootio.py").write_text(stub)
            for wrong, want in {"": "WHOLE ", "write": "a write failed", "recovered": "closed in the ordinary way", "tree": "Meta isn't whole", "rows": "Meta isn't whole", "last": "Meta isn't whole"}.items():
                r = subprocess.run([PY, "-B", str(PKG / "slim.py"), f"{d}/rootio.py", "a", "b", "mc", "c"], capture_output=True, text=True, env={**os.environ, "WRONG": wrong})
                self.assertEqual((r.returncode, want in r.stdout), (2 if wrong else 0, True), r.stdout + r.stderr)

    def test_choose_refuses_two_files_of_one_run(self):
        line = lambda run, more="": f"/p/Data/Playlist1A{more}/MasterAnaDev_data_AnaTuple_run{run:08d}_Playlist.root"
        new = lambda run, folder="x": f"{folder}\tMinervaOpenDataTuple_P9_MediumEnergy_FHC_Data_StandardData_Run{run:08d}_Playlist1A.root\t5\n"
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            for old, news, want in (([1, 2], new(1) + new(2), "STOP 2 old and 2 new files"), ([1, 1], new(1), "STOP two files of"), ([1, 2], new(1) + new(2) + new(1, "y"), "STOP two files of")):
                Path(d, "o").write_text("".join(line(r) + "\n" for r in old))
                Path(d, "n").write_text("folder\tfile\tbytes\n" + news)
                r = subprocess.run([PY, "-B", str(PKG / "choose.py"), f"{d}/o", f"{d}/n", f"{d}/f.tsv"], capture_output=True, text=True)
                self.assertEqual((r.returncode, want in r.stderr), (1, True), r.stderr)


if __name__ == "__main__":
    unittest.main()
