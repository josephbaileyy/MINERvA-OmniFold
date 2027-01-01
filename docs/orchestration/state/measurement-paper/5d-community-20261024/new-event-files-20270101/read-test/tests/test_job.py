#!/usr/bin/env python3
"""Tests of the reading test's job (local; no NERSC, nothing from MINERvA).   NEWREAD_ROOT=<conda folder with ROOT 6.28, xrootd> NEWREAD_PY=<python with uproot, awkward> python3 -B tests/test_job.py

job.sh runs whole, with its constants block rewritten: real ROOT, a real xrootd server on this machine with made-up files, real git, a stand-in for cmake, make and the
event program.  Every case is one run of the job; they run side by side.  Without the two variables the tests are skipped, and say so."""
import contextlib
import hashlib
import io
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
REPO = Path(os.environ.get("NEWREAD_REPO") or Path(__file__).resolve().parents[8])
REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/new-event-files-20270101/read-test"
OCT = "docs/orchestration/state/data-survey-20261022/outputs/followup"
STORE = "pnfs/fnal.gov/usr/minerva/persistent/OpenData"
ROOT, PY = os.environ.get("NEWREAD_ROOT"), os.environ.get("NEWREAD_PY")
SRC = "MINERvA101/MINERvA-101-Cross-Section"
PINNED = "486e53e677eb64eb9d622ff6e5daecb3e62aab22"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
run = lambda *a, **k: subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True, **k)

CASES = {                                 # name: (settings for the event program, edits of the job's constants, something done before)
    "good": ({}, {}, None),
    "differs": ({"FAKE_DIFFERS": "1"}, {}, None),
    "value": ({"FAKE_VALUE": "1"}, {}, None),
    "unreached": ({}, {"DOORS": "closed"}, None),
    "second door": ({}, {"DOORS": "both"}, None),
    "other size": ({}, {}, "size"),
    "no build": ({"FAKE_BUILD": "1"}, {}, None),
    "no far slim": ({}, {"T_SLIM=1500": "T_SLIM=1500; FARFAIL=1"}, None),
    "signal": ({"FAKE_SLOW": "1"}, {}, "signal"),
    "changed file": ({}, {}, "package"),
    "flux moved": ({"FAKE_FLUX": "1"}, {}, None),
    "slim crash": ({"FAKE_CRASH": "1"}, {}, None),
    "one bad copy": ({}, {}, "size3"),
    "other columns": ({}, {}, "october"),
    "other commit": ({}, {}, "commit"),
    "other source": ({}, {}, "source"),
    "other patch": ({}, {"PATCHED=0d55": "PATCHED=1d55"}, None),
    "no room": ({}, {"NEED_SHM_KIB=1000": "NEED_SHM_KIB=999999999999"}, None),
    "not empty": ({}, {}, "used"),
    "not emptied": ({}, {"DOORS": "closed"}, "rm"),
}
if os.environ.get("NEWREAD_CASES"):                                # for the planted faults: only these cases run, and only they are checked
    CASES = {k: CASES[k] for k in os.environ["NEWREAD_CASES"].split(",")}


@unittest.skipUnless(ROOT and PY, "NEWREAD_ROOT and NEWREAD_PY are not set: no ROOT here")
class Job(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(dir="/dev/shm", prefix="newread-test-"))
        cls.addClassCleanup(shutil.rmtree, cls.d)
        cls.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "MNV101_", "GIT_", "PYTHON"))}, "PATH": f"{ROOT}/bin:{os.environ['PATH']}", "ROOTSYS": ROOT}
        run(f"{ROOT}/bin/python3", "-B", PKG / "tests/make_world.py", cls.d / "w", env=cls.env) if (cls.d / "w").mkdir() is None else None
        (cls.d / "root" / STORE).parent.mkdir(parents=True)
        (cls.d / "w/store").rename(cls.d / "root" / STORE)
        with socket.socket() as s, socket.socket() as s2:
            s.bind(("127.0.0.1", 0)); s2.bind(("127.0.0.1", 0))
            cls.port, cls.closed = s.getsockname()[1], s2.getsockname()[1]
        (cls.d / "x.cfg").write_text(f"all.export / r/o\noss.localroot {cls.d}/root\nxrootd.chksum adler32\nall.adminpath {cls.d}/adm\nall.pidpath {cls.d}/adm\n")
        cls.server = subprocess.Popen([f"{ROOT}/bin/xrootd", "-p", str(cls.port), "-c", str(cls.d / "x.cfg"), "-l", str(cls.d / "x.log"), "-I", "v4"], env=cls.env)
        cls.addClassCleanup(cls.server.wait)
        cls.addClassCleanup(cls.server.terminate)
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", cls.port), 1).close()
                break
            except OSError:
                time.sleep(0.1)
        with ThreadPoolExecutor(int(os.environ.get("NEWREAD_JOBS", "5"))) as ex:
            cls.got = dict(zip(CASES, ex.map(cls.case, CASES)))

    @classmethod
    def case(cls, name):
        extra, edits, before = CASES[name]
        d = cls.d / name.replace(" ", "-")
        code, ps, shm, canon = d / "code", d / "ps", d / "shm", d / "ps/MINERvA-OmniFold"
        # the code copy: this package with the made-up sizes, and "October's" lists of the made-up files
        shutil.copytree(PKG, code / REL, ignore=shutil.ignore_patterns("tests", "__pycache__"))
        (code / OCT).mkdir(parents=True)
        for k in ("mc", "data"):
            shutil.copy(cls.d / f"w/october_{k}.json", code / OCT / f"branches_fhc_{k}_1B.json")
        rows = [ln.split("\t") for ln in (PKG / "files.tsv").read_text().splitlines()]
        size = lambda k, p: (cls.d / "root" / STORE / p).stat().st_size + ((before, k) in (("size", "data"), ("size3", "mc3")))
        (code / REL / "files.tsv").write_text("".join(f"{k}\t{size(k, p)}\t{p}\n" for k, _, p in rows))
        # the cluster's folders
        src = canon / SRC
        pins = [ln.split() for ln in (PKG / "sources.sha256").read_text().splitlines()]
        for n, (h, f) in enumerate(pins):                         # the event program is the pinned one, from the commit that has it; the headers beside it are made up
            (src / f).parent.mkdir(parents=True, exist_ok=True)
            (src / f).write_bytes(subprocess.run(["git", "-C", str(REPO), "show", f"{PINNED}:{SRC}/{f}"], check=True, capture_output=True).stdout if n == 0 else b"made up")
            if n == 0:
                assert sha(src / f) == h, f
        (code / REL / "sources.sha256").write_text("".join(f"{sha(src / f)} {f}\n" for _, f in pins))
        if before == "source":
            (src / "CMakeLists.txt").write_text("another")
        if before == "october":
            o = code / OCT / "branches_fhc_mc_1B.json"
            j = json.loads(o.read_text())
            b = j["trees"]["Truth"]["branches"]
            b[:] = [["old_one", "Int_t", 1], ["mc_w", "Float_t", 1], *(x for x in b if x[0] not in ("mc_w", "unused"))]
            o.write_text(json.dumps(j))
        flux = canon / "MINERvA101/opt/etc/MParamFiles/data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt"
        flux.parent.mkdir(parents=True)
        flux.write_text("made up\n")
        (canon / "setup_salloc_env.sh").write_text(f"export PATH={d}/bin:{ROOT}/bin:$PATH ROOTSYS={ROOT} PYTHONPATH=\n")
        (d / "bin").mkdir()
        fake = PKG / "tests/fake_event_program.py"
        for n, b in {"cmake": 'exit "${FAKE_BUILD:-0}"', "make": f'(echo "#!{ROOT}/bin/python3 -B"; cat {fake}) > runEventLoopOmniFold; chmod 755 runEventLoopOmniFold; [ -z "${{FAKE_FLUX:-}}" ] || touch -a -d 2020-01-01 {flux}',
                     "py": f'case "$*" in *uproot.__version__*) echo python 3.10.19 numpy 2.2.6 uproot 5.6.9 awkward 2.8.11;; *) exec {PY} "$@";; esac'}.items():
            (d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (d / "bin" / n).chmod(0o755)
        shm.mkdir(); (ps / "newread-p1").mkdir()
        # the job with its constants
        t = (PKG / "job.sh").read_text()
        a, b = t.index("# --- environment-bound"), t.index("# --- end of the block")
        blk, up, down = t[a:b], f"root://127.0.0.1:{cls.port}/", f"root://127.0.0.1:{cls.closed}/"
        doors = {"closed": f"{down} {down}", "both": f"{down} {up}"}.get(edits.get("DOORS"), up)
        for k, v in {"P": ps, "HOME_N": d, "PY": d / "bin/py", "SHM": shm, "DOORS": f'"{doors}"', "FLUX_SHA": sha(flux), "SETUP_SHA": sha(canon / "setup_salloc_env.sh")}.items():
            blk, n = re.subn(rf"^{k}=(\"[^\"]*\"|\S+)", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        blk = blk.replace("NEED_SHM_KIB=104857600", "NEED_SHM_KIB=1000")
        for x, y in edits.items():
            if x != "DOORS":
                assert blk.count(x) == 1, x
                blk = blk.replace(x, y)
        t = t[:a] + blk + t[b:]
        if "FARFAIL" in blk:
            t = t.replace('slim() { bg', 'slim() { case "$1" in root:*) return 1;; esac; bg')
        t = t.replace("timeout 120 xrdfs", "timeout 5 xrdfs")
        if before == "rm":
            t = t.replace('rm -rf -- "${T:?}"', "false")
        (code / REL / "job.sh").write_text(t)
        q = code / REL / "reading.py"                              # made-up files are small: a total 1,000 times smaller gives hours like the real ones
        t = q.read_text()
        assert t.count('"mc": 10698265309826, "data": 993727282495') == 1
        q.write_text(t.replace('"mc": 10698265309826, "data": 993727282495', '"mc": 10698265309, "data": 993727282'))
        run("bash", code / REL / "pack.sh")
        if before == "package":
            (code / REL / "extra-columns.txt").write_text("*\n")
        g = lambda *a: run("git", "-C", code, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null", *a).stdout.strip()
        g("init", "-q"); g("add", "-A"); g("commit", "-q", "-m", "t")
        if before == "used":
            (ps / "newread-p1/x").write_text("")
        p = subprocess.Popen(["bash", str(code / REL / "job.sh"), str(code), g("rev-parse", "HEAD") if before != "commit" else "0" * 40], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             env={**cls.env, **extra, "SLURM_JOB_ID": "77"}, start_new_session=True)
        if before == "signal":
            while not (ps / "newread-p1/times.json").exists() and not (ps / "newread-p1/columns.json").exists() and p.poll() is None:
                time.sleep(0.2)
            p.send_signal(signal.SIGTERM)
        out = p.communicate(timeout=400)[0]
        left = [x.name for x in shm.iterdir()]
        alive = subprocess.run(["pgrep", "-g", str(p.pid)], capture_output=True, text=True).stdout.split()
        alive += subprocess.run(["pgrep", "-f", f"{shm}/"], capture_output=True, text=True).stdout.split()
        res = ps / "newread-p1/result.json"
        if os.environ.get("NEWREAD_KEEP"):
            Path(os.environ["NEWREAD_KEEP"], name.replace(" ", "-") + ".txt").write_text(out)
        return {"rc": p.returncode, "out": out, "left": left, "alive": alive, "res": json.loads(res.read_text()) if res.exists() else None, "w": ps / "newread-p1"}

    def check(self, name, rc, *lines, res=None):
        if name not in self.got and "NEWREAD_CASES" in os.environ:
            return None
        g = self.got[name]
        self.assertEqual(g["rc"], rc, g["out"][-3000:])
        for ln in lines:
            self.assertRegex(g["out"], ln)
        self.assertEqual((g["left"], g["alive"]), ([], []), "the memory folder is not empty, or a process is left")
        self.assertNotIn("4711", g["out"], "a count of the event program is in the job's log")
        self.assertRegex(g["out"].splitlines()[-1], rf"^NEWREAD rc={rc} ")
        self.assertEqual(None if g["res"] is None else (g["res"]["way"], g["res"]["same"]), res)
        return g

    def test_good(self):
        g = self.check("good", 0, r"(?m)^output central, whole and slim: SAME: 3 trees, 3 columns, 0 differ$", r"slim copies of mc0, from memory and from afar: SAME: 3 trees",
                       r"SPEED far: 5 files at once", r"left in the memory folder: 0 event files,", r'"what": "head".*"Truth": 2000', r"SPEED whole: 3 files at once", r"gone 0 \[\]; new 0 \[\]; another type 0",
                       res=("REMOTE", "yes"))
        if g is None:
            return
        self.assertEqual(len(re.findall(r"(?m)^output \S+, whole and slim: SAME", g["out"])), 8)
        c = json.loads((g["w"] / "columns.json").read_text())
        self.assertEqual(c["mc"]["Truth"], ["mc_w", "mc_wgt_GENIE"])
        self.assertEqual(c["mc"]["MasterAnaDev"], sorted(["vtx", "MasterAnaDev_E", "ev_run", "slice_numbers", "slice_numbers_sz", "hasMLPrediction",
                                                          *(f"need_{s}" for s in "BeamAngleX BeamAngleY MuonResolution Muon_Energy_MINERvA Muon_Energy_MINOS".split())]))
        self.assertEqual(sorted(p.name for p in g["w"].iterdir()), sorted(["build", "columns.json", "evlogs", "flux-times.json", "look-data.json", "look-mc0.json", "result.json", "times.json"]))

    def test_another_output_is_a_stop_verdict(self):
        self.check("differs", 0, "other objects", "same=no", res=("STOP", "no"))
        self.check("slim crash", 0, r"RUN slim-central rc=1", "Can't find branch made_up", "FAILED: slim-central", "same=no", res=("STOP", "no"))
        self.check("value", 0, "DIFFERS hasTruthOnlyMisses", "same=no", res=("STOP", "no"))

    def test_the_store(self):
        self.check("unreached", 4, r"NOT REACHED: [^\n]+\nprotected[^\n]+\nNEWREAD")
        self.check("second door", 0, "no answer from", res=("REMOTE", "yes"))
        self.check("other size", 2, "another size than in the list")
        g = self.check("one bad copy", 0, "THREE WHOLE COPIES AT ONCE FAILED", res=("REMOTE", "yes"))
        self.assertIsNone(g and g["res"]["memory_hours"])
        self.check("no far slim", 0, "SLIM FROM AFAR FAILED", res=("MEMORY", "yes"))

    def test_stops(self):
        self.check("no build", 2, "the build failed; no event was read")
        self.check("signal", 2, "STOP signal")
        self.check("other commit", 2, "not clean at 0000")
        self.check("other source", 2, "CMakeLists.txt isn't the pinned source")
        self.check("other patch", 2, "the patched program isn't the reviewed one", "the build failed")
        self.check("no room", 2, r"STOP only \[\d+\] KiB free")
        self.check("other columns", 0, r"(?m)^mc Truth: 3 columns, ours 3; gone 1 \['old_one'\]; new 1 \['unused'\]; another type 1 \['mc_w'\]$", res=("REMOTE", "yes"))
        g = self.got.get("not emptied")
        self.assertTrue(g is None and "NEWREAD_CASES" in os.environ or (g["rc"], g["left"], "MEMORY FOLDER STILL THERE: " in g["out"]) == (4, ["newread-77"], True))
        g = self.got.get("not empty")
        self.assertTrue(g is None and "NEWREAD_CASES" in os.environ or (g["rc"], g["left"], "not empty" in g["out"]) == (2, [], True))
        self.check("changed file", 2, "another sum")
        self.check("flux moved", 2, "times moved: tell cov2d", res=("REMOTE", "yes"))


def load():
    import importlib.util
    spec = importlib.util.spec_from_file_location("reading", PKG / "reading.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Reading(unittest.TestCase):
    """reading.py without ROOT: the rule at its limits, and lists that are cut off."""
    R = load()

    def way(self, same="yes", remote=None, memory=None):
        n = sum(self.R.TOTAL.values())
        t = {"same": same, **{k: h and {"full_bytes": 1e12, "seconds": h * 3600 * 1e12 / n} for k, h in (("remote", remote), ("memory", memory))}}
        with tempfile.TemporaryDirectory() as d:
            c, f, o = (Path(d, x) for x in "cfo")
            c.write_text('{"share": {"mc": 0.05, "data": 0.1}}')
            f.write_text(json.dumps(t))
            with contextlib.redirect_stdout(io.StringIO()):
                self.R.main(["verdict", str(c), str(f), str(o)])
            return json.loads(o.read_text())

    def test_the_rule(self):
        for want, kw in (("REMOTE", dict(remote=47.9, memory=10)), ("MEMORY", dict(remote=48.1, memory=10)), ("MEMORY", dict(memory=71.9)), ("STOP", dict(memory=72.1)), ("STOP", dict(remote=49, memory=73)),
                         ("STOP", {}), ("REMOTE", dict(remote=47.9)), ("STOP", dict(same="no", remote=1, memory=1))):
            with self.subTest(kw):
                self.assertEqual(self.way(**kw)["way"], want)
        g = self.way(remote=20.04, memory=30)
        self.assertEqual((g["remote_hours"], g["memory_hours"], g["slim_GB_all"]), (20.0, 30.0, {"mc": 534.9, "data": 99.4}))
        for bad in ("maybe", None):
            with self.assertRaises(SystemExit):
                self.way(same=bad)

    def test_columns_that_uproot_cannot_read(self):
        import numpy as np

        class Column:
            def __init__(self, *baskets):
                self.num_baskets, self.basket = len(baskets), lambda i: type("B", (), dict(data=np.array(baskets[i][0], "u1"), byte_offsets=baskets[i][1] and np.array(baskets[i][1], "i4")))

            def array(self, **_):
                raise ValueError("no reading")
        a = Column(([1, 2, 3], [0, 1, 3]))
        for want, b in ((True, Column(([1, 2, 3], [0, 1, 3]))), (False, Column(([1, 2, 4], [0, 1, 3]))), (False, Column(([1, 2, 3], [0, 2, 3]))), (False, Column(([1, 2, 3], None))), (False, Column(([1, 2, 3], [0, 1, 3]), ([], None))), (False, Column())):
            self.assertIs(self.R.equal(a, b), want)
        self.assertIs(self.R.equal(Column(), Column()), True)

    def test_the_total_is_that_of_the_list(self):
        self.assertEqual(sum(self.R.TOTAL.values()), 11691992592321)
        rows = [ln.split("\t") for ln in (PKG / "files.tsv").read_text().splitlines()]
        self.assertEqual([r[0] for r in rows], ["mc0", "mc1", "mc2", "mc3", "mc4", "mc5", "data"])
        self.assertTrue(all("Playlist1L/" in r[2] and ("/MC/" in r[2]) == (r[0] != "data") for r in rows))

    def test_the_lists_in_a_log(self):
        one = lambda w, *c: f"COLUMNS {w}\nNumber of branches: {len(c)}\nPrint list of branch names\n" + "".join(f"{i:10d}    {x}\n" for i, x in enumerate(c)) + "end of list\n"
        good = "text\n" + one("truth", "a") + one("mc", "a", "b") + one("data", "b")
        self.assertEqual(self.R.used(good), {"truth": {"a"}, "mc": {"a", "b"}, "data": {"b"}})
        for bad in (good.replace("branches: 2", "branches: 3"), good[:-12], good + one("mc", "a"), good.replace(one("truth", "a"), ""), good.replace(one("data", "b"), one("data"))):
            with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()):
                self.R.used(bad)


if __name__ == "__main__":
    unittest.main()
