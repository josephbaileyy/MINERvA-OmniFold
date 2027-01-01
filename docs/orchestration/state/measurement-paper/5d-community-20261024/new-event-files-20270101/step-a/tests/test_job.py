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
        "old_data_1A_0", "old_data_1A_1", "old_data_1A_7", "new_data_1A_0", "new_data_1A_1", "old_mc_1A_0", "new_mc_1A_0"}

CASES = {                                 # name: (settings for the event program, edits of the job, something done before)
    "good": ({}, {}, None),
    "weight": ({"FAKE_WEIGHT": "1"}, {}, None),
    "truth": ({"FAKE_TRUTH": "1"}, {}, None),
    "data": ({"FAKE_DATA": "1"}, {}, None),
    "cut": ({"FAKE_CUT": "1"}, {}, None),
    "no weight": ({"FAKE_NOWEIGHT": "1"}, {}, None),
    "crash": ({"FAKE_CRASH": "Playlist1A"}, {}, None),
    "atime": ({}, {'STEPA_NOATIME="$OURS"': 'STEPA_NOATIME='}, None),
    "flux moved": ({"FAKE_FLUX": "1"}, {}, None),
    "unreached": ({}, {"DOORS": "closed"}, None),
    "other size": ({}, {}, "size"),
    "broken file": ({}, {}, "broken"),
    "no build": ({"FAKE_BUILD": "1"}, {}, None),
    "other patch": ({}, {"PATCHED=4": "PATCHED=5"}, None),
    "changed file": ({}, {}, "package"),
    "missing old": ({}, {}, "missing"),
    "signal": ({"FAKE_SLOW": "1"}, {}, "signal"),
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
        cls.rows = [ln.split("\t") for ln in (PKG / "files.tsv").read_text().splitlines() if ln.split("\t")[0] in KEEP]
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
        if before == "missing":
            next(ours.rglob(next(r[6].rsplit("/", 1)[1] for r in cls.rows if r[0] == "old_data_1A_7"))).unlink()
        size = lambda p: (cls.d / f"root{p}").stat().st_size
        out = []
        for r in cls.rows:
            if r[1] == "old":
                r = [*r[:6], r[6].replace(cls.old, str(ps)), r[7]]
            else:
                r = [*r[:5], str(size(r[6]) + (before == "size" and r[0] == "new_data_1A_0")), r[6], r[7]]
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
        shm.mkdir(); (ps / "stepa-t1").mkdir()
        t = (PKG / "job.sh").read_text()
        a, b = t.index("# --- environment-bound"), t.index("# --- end of the block")
        blk, up, down = t[a:b], f"root://127.0.0.1:{cls.port}/", f"root://127.0.0.1:{cls.closed}/"
        for k, v in {"P": ps, "HOME_N": d, "PY": d / "bin/py", "SHM": shm, "DOORS": f'"{down}"' if edits.get("DOORS") else f'"{down} {up}"', "FLUX_SHA": sha(flux), "SETUP_SHA": sha(canon / "setup_salloc_env.sh"),
                     "NEED_SHM_KIB": 1000}.items():
            blk, n = re.subn(rf"^{k}=(\"[^\"]*\"|\S+)", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        t = t[:a] + blk + t[b:]
        for x, y in {**edits, 'REST="1A 1B 1C 1D 1E 1F 1G 1M 1N 1O 1P"': 'REST="1A"', "timeout 120 xrdfs \"${d%/}\"": "timeout 5 xrdfs \"${d%/}\""}.items():
            if x != "DOORS":
                assert t.count(x) == 1, (x, t.count(x))
                t = t.replace(x, y)
        (pkg / "job.sh").write_text(t)
        run("bash", pkg / "pack.sh")
        if before == "package":
            (pkg / "tables.py").write_text((pkg / "tables.py").read_text() + "\n")
        g = lambda *a: run("git", "-C", code, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null", *a).stdout.strip()
        g("init", "-q"); g("add", "-A"); g("commit", "-q", "-m", "t")
        p = subprocess.Popen(["bash", str(pkg / "job.sh"), str(code), g("rev-parse", "HEAD")], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             env={**cls.env, **extra, "SLURM_JOB_ID": "77"}, start_new_session=True)
        if before == "signal":
            while not (ps / "stepa-t1/evlogs/old-1L.log").exists() and p.poll() is None:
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
        return {"rc": p.returncode, "out": text, "left": left, "alive": alive, "w": ps / "stepa-t1", "ours": ours}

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
        self.assertEqual("TABLES COMPLETE" in g["out"], rc == 0 or name in ("atime", "flux moved"))
        return g

    def test_good(self):
        g = self.check("good", 0, r"(?m)^SAME AS VERSION 2: [^\n]+\n(.*\n)*SAME AS VERSION 2: ", r"no answer from", r"SLIM: 8 new files", r"TABLES COMPLETE: 17\n", r"times of 9 of our event files unchanged",
                       r"COLUMNS truth: 2 used in a whole file, not in the slim copies' list: \['mc_rare'\]", r"RUN weights rc=0")
        if g is None:
            return
        self.assertNotRegex(g["out"], r"\b\d+ rows|events: \d")
        self.assertEqual({p.stat().st_atime for p in g["ours"].rglob("*.root")}, {1e9})
        r = subprocess.run([PY, "-B", str(PKG / "tests/check_tables.py"), str(g["w"]), str(self.d / "good/code" / REL / "step-a/files.tsv"), str(self.d / "root")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])

    def test_another_answer_than_version_2(self):
        self.check("weight", 2, "a selected row of version 2 isn't in the table", "STOP period 1L; the others weren't started")
        self.check("truth", 2, "the signal rows aren't version 2's", "STOP period 1L")
        self.check("data", 2, "data: the selected rows aren't version 2's", "STOP period 1L")
        self.check("no weight", 2, r"STOP old_mc_1L_0: a weight in rec_w|STOP old_mc_1L_0: a weight in ref_w_truth", "STOP period 1L")
        self.check("cut", 2, r"another answer than version 2's in \d+ rows", "STOP period 1L")

    def test_stops(self):
        self.check("crash", 2, "RUN old-1A rc=1", "Error: made-up crash", "FAILED: old-1A", "STOP a period")
        self.check("atime", 2, r"STOP the times of \d+ of our event files moved")
        self.check("flux moved", 2, "times moved: tell cov2d")
        self.check("unreached", 4, "NOT REACHED")
        self.check("other size", 2, r"SLIM new_data_1A_0: the store says \[\d+\] bytes", "STOP a slim copy")
        self.check("broken file", 2, "SLIM new_data_1A_0, try 2, failed", "STOP a slim copy")
        self.check("no build", 2, "the build failed; no event was read")
        self.check("other patch", 2, "the patched program isn't the reviewed one")
        self.check("changed file", 2, "another sum")
        self.check("signal", 2, "STOP signal")
        self.check("missing old", 2, "one of our event files isn't there")


@unittest.skipUnless(PY, "STEPA_PY is not set")
class Small(unittest.TestCase):
    """Single functions of tables.py, for what the made-up files can't show."""
    def call(self, code, *a):
        r = subprocess.run([PY, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1])\nimport numpy as np, tables as t\n" + code, str(PKG), *map(str, a)], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_sound(self):
        cols = ("c = {'frag_run': np.array([1, 1]), 'frag_subrun': np.array([1, 2]), 'frag_pot': np.array([1e15, 2e15]), 'ref_run': np.array([1]), 'ref_is_signal': np.array([True]), 'ref_w_truth': np.ones(1), "
                "'rec_w': np.ones(1), 'rec_cut_apothem': np.array([True]), 'rec_eavail': np.array([np.nan])}; pot = 3e15\n")
        for change, want in {"": None, "pot *= 1 + 9e-5": None, "pot *= 1 + 2e-4": "sum of its parts", "pot *= 1 - 2e-4": "sum of its parts", "pot *= 2; c['frag_pot'][:] = np.nan": None, "pot = 0.": "no exposure",
                             "pot = np.nan": "no exposure", "c['rec_w'][0] = np.nan": "a weight in rec_w", "c['ref_w_truth'][0] = np.inf": "a weight in ref_w_truth", "c['rec_eavail'] = np.ones(1, np.float32)": "rec_eavail has",
                             "c['rec_eavail'] = np.ones(1, int)": "rec_eavail has", "c['rec_cut_apothem'] = np.ones(1)": "rec_cut_apothem has", "c['frag_run'] = np.ones(2)": "frag_run has"}.items():
            rc, text = self.call(cols + change + "\nt.sound('x', c, pot)")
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
            (d / "o/A/a.npz").write_bytes(b"1")
            go = lambda to: self.call("t.sums(*sys.argv[2:])", d / "o", d / "f.tsv", d / to)
            self.assertIn("tables missing: ['A/b.npz']", go("1")[1])
            (d / "o/A/b.npz").write_bytes(b"2")
            self.assertEqual(go("2"), (0, "TABLES COMPLETE: 2\n"))
            (d / "o/A/c.npz").write_bytes(b"3")
            self.assertIn("too many: ['A/c.npz']", go("3")[1])


if __name__ == "__main__":
    unittest.main()
