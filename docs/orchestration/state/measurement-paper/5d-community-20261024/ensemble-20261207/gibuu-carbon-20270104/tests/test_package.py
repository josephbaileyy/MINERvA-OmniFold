#!/usr/bin/env python3
"""Tests of gibuu-carbon-20270104's submit, job, fetch and launcher (local: no NERSC, no ROOT, no GiBUU; needs numpy).

    python3 -B tests/test_package.py [-v]

The submit, rebuild and launcher tests are gencmp139-20261222's own, read from its file with this package's names put in. So this
package's shorter list of inputs is tested by the real rebuild too: a file it reads but doesn't list stops it. The job runs whole, with
a stand-in for GiBUU that writes made-up events, and the real card and balance programs."""
import contextlib
import io
import os
import subprocess
import sys
import types
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
sys.path[:0] = [str(HERE), str(PKG)]
import evaluate139 as EV  # noqa: E402
import inputs139 as I  # noqa: E402
import test_gibuu_carbon as GC  # noqa: E402

GH = "GH=/cvmfs/nova.opensciencegrid.org/externals/gibuu/v2019/Linux64bit+2.6-2.12-e15/GiBUU"


def adapted():
    src = (PKG.parent / "gencmp139-20261222/tests/test_gencmp139.py").read_text()
    for old, new, n in (("connect_gencmp139.sh", "connect_gibuuc.sh", 4), ("mk_gencmp139.py", "mk_gibuuc.py", 1), ("gencmp139-", "gibuuc-", None),
                        ("JobName=gencmp139 ", "JobName=gibuuc ", 1), ("5 gencmp139 RUNNING", "5 gibuuc RUNNING", 1), ("-n gencmp139", "-n gibuuc", 1), ("m3246_g", "m5425", 3), ("QOS=gpu_debug", "QOS=debug", 1),
                        ("124 listed", "102 listed", 1), ("OUTROOT=f\"{self.d}/out\"", "STOPFILE=f\"{self.d}/NERSC-STOP\", OUTROOT=f\"{self.d}/out\"", 1), ("        assert tail != rest[i:]\n",
                         f"        assert tail != rest[i:]\n        assert tail.count({GH!r}) == 1\n        tail = tail.replace({GH!r}, f'GH={{self.d}}/gh')\n", 1),
                        ('        (self.d / "flux.dat").write_text("x")\n', '        (self.d / "flux.dat").write_text("x")\n        gibuu_there(self)\n', 1)):
        if n is not None and src.count(old) != n:
            raise SystemExit(f"{old!r} found {src.count(old)} times, not {n}")
        src = src.replace(old, new)
    m = types.ModuleType("adapted")
    m.__file__ = str(HERE / "adapted.py")
    m.gibuu_there = gibuu_there
    exec(compile(src, "test_gencmp139.py (adapted)", "exec"), m.__dict__)
    return m


def gibuu_there(case):
    """GiBUU's own folder: 238 input files, 12 of them packed, and none of them read before."""
    exe, own = case.d / "gh/bin/GiBUU.x", case.d / "gh/buuinput2019"
    names = ["neutrino/MINERvA_MEflux.dat", *(f"electronNucleon/pi {i}.out.bz2" for i in range(12)), *(f"part{i % 5}/t{i}.dat" for i in range(225))]
    for f in (exe, *(own / n for n in names)):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f"made up: {f.name}")
    exe.chmod(0o755)


T = adapted()


class Submit(T.Submit):
    def test_without_gibuu_nothing_is_submitted(self):
        for gone in (self.d / "gh/bin/GiBUU.x", self.d / "gh/buuinput2019/neutrino/MINERvA_MEflux.dat"):
            with self.subTest(gone.name):
                gone.rename(self.d / "away")
                r = self.submit()
                self.assertEqual((r.returncode, self.calls()), (2, []))
                self.assertIn("STOP GiBUU is not on CVMFS here", r.stdout)
                (self.d / "away").rename(gone)
                T.shutil.rmtree(self.pw())

    def test_another_number_of_input_files_stops(self):
        extra = self.d / "gh/buuinput2019/one more.dat"
        for make in (lambda: extra.write_text("x"), lambda: (extra.unlink(), T.shutil.rmtree(self.d / "gh/buuinput2019/part0"))):
            make()
            r = self.submit()
            self.assertEqual((r.returncode, self.calls()), (2, []), r.stdout)
            self.assertRegex(r.stdout, "STOP GiBUU's own input folder has (239|193) files, not 238")
            T.shutil.rmtree(self.pw())

    def test_the_old_copy_is_not_used(self):
        for f in ("submit_remote.sh", "job.sh", "cards139.py", "inputs139.py", "fetch_remote.sh"):       # the frozen jobcard that is sent still names it; the cards don't
            self.assertNotIn("josephrb/gbi", (PKG / f).read_text().rsplit("@@END-OF-SENT-FILE@@", 1)[-1], f)


class Rebuild(T.Rebuild):
    test_redirect_refuses_a_path_left_at_its_135_place = None          # it is about gencmp139's four samples


class Launcher(T.Launcher):
    def test_the_stop_file(self):
        (self.d / "NERSC-STOP").write_text("")
        for x in ("submit",), ("fetch", "gibuuc-20270104T010203Z"):
            r = self.go(self.sha, T.TOKEN, *x)
            self.assertEqual((r.returncode, "no new NERSC step" in r.stdout), (3, True), r.stdout)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")


class Generated(unittest.TestCase):
    def test_generated_files_match_and_only_the_nodes_own_folder_is_removed(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "mk_gibuuc.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        own = [ln for f in ("job.sh", "fetch_remote.sh") for ln in (PKG / f).read_text().splitlines()
               if T.re.search(r"^[^#]*\b(rm|rmdir|mv|chmod|git)\b", ln)]
        self.assertEqual(own, ["trap 'rm -rf -- \"${L:?}\"' EXIT"])


FAKE_GIBUU = '''#!/bin/bash
exec {py} -B -c '
import os, sys
sys.path.insert(0, "{tests}")
import numpy as np
import test_gibuu_carbon as G
card = sys.stdin.read()
seed = int(card.split("SEED=")[1].split()[0]); task = (seed - 12345) // 7919
assert "numTimeSteps=0" in card
folder = card.split("path_to_input='\"'\"'")[1].split("'\"'\"'")[0]
open(folder + "/electronNucleon/pi 3.out.bz2").read(); open(folder + "/part1/t1.dat").read()
if os.environ.get("SPOIL") == str(task): open(folder + "/part2/t2.dat", "a").write("x")
if task == 2000: print("reading pi 3.out.bz2 with bzip2")
if os.environ.get("FAIL") == str(task): sys.exit(1)
if os.environ.get("EMPTY") == str(task): sys.exit(0)
bad = os.environ.get("BADH") and task > 2100
ev, ir = G.made_pair(seed=task, n=600, dis_loss=0.08 if bad else 0.045, **({{}} if task > 2100 else G.IN_CARBON))
np.savetxt("FinalEvents.dat", ev)
if "printParticleVectors=.true." in card and os.environ.get("NOINIT") != str(task):
    G.write_init_pair(".", ir)
print("end of the made-up run")
'
'''


class Job(T.Case):
    def job(self, name="gibuuc-20270104T010203Z", edit=(), pinned=None, **env):
        gibuu_there(self)
        pw = self.ps / name
        pw.mkdir()
        files = {n: (PKG / n).read_bytes() for n in ("inputs139.py", "cards139.py", "balance139.py", "shift139.py")}
        files["jobcard/gibuu_mefhc_numu.job"] = (T.REPO / "3d-unfolding/genie/work_gibuu/gibuu_mefhc_numu.job").read_bytes()
        files["setup_gibuu.sh"] = f"export GIBUU_BIN={self.d}/gibuu\necho set\n".encode()
        for n, b in files.items():
            (pw / n).parent.mkdir(exist_ok=True)
            (pw / n).write_bytes(b)
        (self.ps / "event file.dat").write_text("80 of these")
        files["INPUTS-139.sha256"] = f"{pinned or T.sha(b'80 of these')}  {self.ps}/event file.dat\n{T.sha(files['jobcard/gibuu_mefhc_numu.job'])}  @PW@/jobcard/gibuu_mefhc_numu.job\n".encode()
        (pw / "INPUTS-139.sha256").write_bytes(files["INPUTS-139.sha256"])
        (pw / "sent.sha256").write_text("".join(f"{T.sha(b)}  {n}\n" for n, b in files.items()))
        (self.d / "gibuu").write_text(FAKE_GIBUU.format(py=sys.executable, tests=str(HERE)))
        (self.d / "gibuu").chmod(0o755)
        self.local = Path(T.tempfile.mkdtemp(prefix="g", dir="/tmp"))        # short: the input folder may have 27 characters
        self.addCleanup(T.shutil.rmtree, self.local, ignore_errors=True)
        T.fake_bin(self.d, "conda", "echo 'conda() { :; }'")
        # the shift itself needs ROOT's stand-in (test_gibuu_carbon runs it): here, what it demands and leaves behind
        T.fake_bin(self.d, "python3", f'''case "$*" in *sys.prefix*) echo "$T/env"; exit 0 ;; esac
[ "$2" != balance139.py ] || echo "$*" > "$T/balance-call"
if [ "$2" = shift139.py ]; then
  [ ! -e "$3/out" ] || {{ echo "REFUSED: $3/out exists"; exit 2; }}
  [ -s "$4" ] || exit 2
  mkdir -p "$3/out/frozen_tree"; echo z > "$3/out/shift139.npz"; echo '{{}}' > "$3/out/shift139.json"; echo '{{}}' > "$3/out/rebuild.json"
  echo ran >> "$T/calls"; [ -z "$TOUCH" ] || echo x >> "$3/cards139.py"; exit ${{SH:-0}}
fi
exec {sys.executable} "$@"''')
        src = (PKG / "job.sh").read_text()
        for old, new in (("/pscratch/sd/j/josephrb", str(self.ps)), ("ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28", f"ENVP={self.d}/env"),
                         ("CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda", f"CONDA={self.d}/bin/conda"),
                         ("LOCAL=/tmp\n", f"LOCAL={self.local}\n"), (GH + "\n", f"GH={self.d}/gh\n"), ("ROOM=20971520 ", "ROOM=1024 "), ("gibuuc-XXXXXXXX", "XXXXXXXX"), *edit):
            self.assertEqual(src.count(old), 1, old)
            src = src.replace(old, new)
        (self.d / "job.sh").write_text(src)
        self.log.unlink(missing_ok=True)
        r = subprocess.run(["bash", str(self.d / "job.sh"), str(pw)], capture_output=True, text=True, timeout=300, cwd=self.d,
                           env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "SLURM_JOB_ID": "777", **env})
        self.assertEqual(list(self.local.iterdir()), [], "the node's folder is still there")
        return r, pw

    def test_a_good_run_then_its_fetch(self):
        r, pw = self.job()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        self.assertEqual(r.stdout.count(" rc=0 end="), 1 + 16 + 3)
        # carbon, carbon init dirs, hydrogen, hydrogen init dirs, then hydrogen with the old settings
        c, h, o = (" ".join(f"gen/{n}/FinalEvents.dat" for n in range(a, b)) for a, b in ((2001, 2009), (2101, 2105), (2201, 2205)))
        call_txt = (self.d / "balance-call").read_text().strip()
        self.assertIn(f"-B balance139.py bal/balance.json bal/losses.npz {c} -- ", call_txt)
        parts = call_txt.split(" -- ")
        self.assertEqual(len(parts), 5)
        self.assertEqual([len(p.split()) for p in parts[1:4]], [8, 4, 4])
        self.assertEqual(parts[2], h)
        self.assertEqual(parts[4], o)
        self.assertTrue(all(p.endswith(f"/{n}") for p, n in zip(parts[1].split(), range(2001, 2009))))
        self.assertTrue(all(p.endswith(f"/{n}") for p, n in zip(parts[3].split(), range(2101, 2105))))
        b = T.json.loads((pw / "bal/balance.json").read_text())
        self.assertTrue(b["controls_pass"])
        self.assertEqual(b["question1"]["answer"], "YES")
        rows = [ln.split("  ") for ln in (pw / "products.sha256").read_text().splitlines()]
        self.assertEqual(len(rows), 1 + 17 * 4 + 2 + 3)
        for h, p in rows:
            self.assertEqual(T.sha((pw / p).read_bytes()), h)
        cards = {(pw / f"gen/{n}/task.job").read_bytes() for n in (*range(2000, 2009), *range(2101, 2105), *range(2201, 2205))}
        self.assertEqual(len(cards), 17)
        self.inputs_were_checked(r.stdout)
        (pw / "logs").mkdir()
        (pw / "job.jobid").write_text("777\n")
        for e in ("out", "err"):
            (pw / f"logs/job-777.{e}").write_text(r.stdout if e == "out" else "")
        src = (PKG / "fetch_remote.sh").read_text().replace("P=/pscratch/sd/j/josephrb\n", f"P={self.ps}\n")
        go = lambda *a: subprocess.run(["bash", "-s", *a], input=src, capture_output=True, text=True, timeout=60,  # noqa: E731
                                       env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d)})
        T.fake_bin(self.d, "sacct", 'case "$*" in "-X "*) echo "$ST" ;; *) echo "JobID|JobName|State|ExitCode|Start"; echo "777|gibuuc|$ST|${CODE:-0:0}|x"; echo "777.batch|batch|$ST|0:0|x" ;; esac')
        for st in ("", "RUNNING", "SUSPENDED", "REQUEUED", "COMPLETING", "STOPPED"):
            with unittest.mock.patch.dict(os.environ, ST=st):
                self.assertIn("has not ended", go("fetch", pw.name).stdout, st)
        for st in ("COMPLETED", "FAILED", "TIMEOUT", "CANCELLED by 5", "OUT_OF_MEMORY", "NODE_FAIL"):
            with unittest.mock.patch.dict(os.environ, ST=st):
                f = go("fetch", pw.name)
                self.assertEqual(f.returncode, 0, f.stdout + f.stderr)
                if st != "COMPLETED":
                    with self.assertRaisesRegex(EV.ControlFailed, "Slurm says"):
                        EV.fetched(f.stdout.encode())
        with unittest.mock.patch.dict(os.environ, ST="COMPLETED"):
            f = go("fetch", pw.name)
        self.evaluation_takes_only_this(f.stdout, pw)
        self.assertEqual(f.stdout.count("end of the made-up run"), 17)
        for bad in (("fetch",), ("fetch", "../x"), ("submit", pw.name)):
            self.assertEqual(go(*bad).returncode, 2)

    def inputs_were_checked(self, log):
        order = ["free in the node's", "pinned inputs: all 2 sums agree", "238 copied from", "CHECKED end=", "TASK 2000 rc=0", "reading pi 3.out.bz2 with bzip2", "GENERATED bad=0"]
        self.assertEqual(sorted(order, key=log.index), order)
        self.assertEqual(log.count("PACKED opened     electronNucleon/pi 3.out.bz2\n"), 2)
        self.assertEqual(log.count("PACKED not opened electronNucleon/pi 4.out.bz2\n"), 2)
        self.assertEqual(log.count("PACKED 1 of the .bz2 files and 2 of all 238 input files were opened so far"), 2)

    def evaluation_takes_only_this(self, out, pw):
        files, job = EV.fetched(out.encode())
        self.assertEqual((files["out/shift139.npz"], job), (b"z\n", {"job": "777", "folder": str(pw)}))
        self.assertEqual(files["bal/balance.json"], (pw / "bal/balance.json").read_bytes())
        balance = "  bal/balance.json\n"
        i = out.index(balance)
        other = out[:i - 64] + "0" * 64 + out[i:]                                       # the job wrote another balance: also a new sum for the list itself
        a = other.index("== FILE products.sha256 sha256=") + len("== FILE products.sha256 sha256=")
        body = other[other.index("\n", a) + 1:other.index("\n== END products.sha256")]
        other = other[:a] + T.sha(body.encode()) + other[a + 64:]
        for bad, why in ((other, "isn't the file that job 777 wrote"), (out.replace('"controls_pass": true', '"controls_pass": True'), "isn't the file whose sum"),
                         (out.replace("|0:0|", "|1:0|"), "Slurm says"), (out.replace("777|gibuuc|", "778|gibuuc|"), "another job or folder"),
                         (out[:len(out) // 2], "cut off|didn't end"), (out[:-2] + "3\n", "didn't end with rc=0"), ("", "holds no file")):
            with self.subTest(why), self.assertRaisesRegex(EV.ControlFailed, why):
                EV.fetched(bad.encode())
        log = (pw / "logs/job-777.out").read_bytes()
        for new, why in ((log.replace(b"GIBUUC rc=0", b"GIBUUC rc=9"), "doesn't end with rc=0"), (log.replace(b" PW=", b" PW=/other"), "another job or folder")):
            s = out.replace(f"job-777.out sha256={T.sha(log)} bytes={len(log)}", f"job-777.out sha256={T.sha(new)} bytes={len(new)}").replace(log.decode(), new.decode())
            with self.subTest(why), self.assertRaisesRegex(EV.ControlFailed, why):
                EV.fetched(s.encode())

    def test_nothing_is_generated_with_wrong_inputs(self):
        gone = f"GH={self.d}/nowhere\n"
        for i, (kw, text) in enumerate(((dict(pinned="0" * 64), "STOP a pinned input; no event was made"),
                                        (dict(edit=((f"GH={self.d}/gh\n", gone),)), "STOP this node can't read GiBUU on /cvmfs"),
                                        (dict(edit=(("ROOM=1024 ", "ROOM=99999999999 "),)), "STOP the node's"),
                                        (dict(FAIL="2000"), "STOP the small first run failed; the sixteen tasks weren't started"))):
            with self.subTest(text):
                r, pw = self.job(f"gibuuc-20270104T01030{i}Z", **kw)
                self.assertEqual(r.returncode, 4 if "FAIL" in kw else 2, r.stdout + r.stderr)
                self.assertIn(text, r.stdout)
                self.assertNotIn("TASK 2001", r.stdout)

    def test_an_input_file_that_changes_during_the_run(self):
        r, _ = self.job(SPOIL="2003")
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("STOP the copy of GiBUU's input files changed: ['part2/t2.dat']", r.stdout)
        self.assertEqual(self.calls(), [])

    def test_a_failed_task_or_control_stops_before_the_shift(self):
        for i, (kw, rc, text) in enumerate(((dict(FAIL="2003"), 4, "TASK 2003 FAILED rc=1"), (dict(EMPTY="2102"), 4, "TASK 2102 FAILED rc=0"),
                                            (dict(NOINIT="2004"), 4, "TASK 2004 FAILED missing PertParticles_Init"),
                                            (dict(BADH="1"), 3, "controls_pass False"))):
            with self.subTest(text):
                r, pw = self.job(f"gibuuc-20270104T01020{i}Z", **kw)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
                self.assertIn(text, r.stdout)
                self.assertEqual(self.calls(), [])
                self.assertTrue((pw / "products.sha256").stat().st_size)

    def test_the_shifts_own_failure_and_a_changed_file(self):
        self.assertEqual(self.job("gibuuc-20270104T010210Z", SH="3")[0].returncode, 3)
        self.assertEqual(self.job("gibuuc-20270104T010211Z", TOUCH="1")[0].returncode, 9)


class Inputs(T.Case):
    def setUp(self):
        super().setUp()
        gibuu_there(self)
        self.new = Path(T.tempfile.mkdtemp(prefix="g", dir="/tmp"))
        self.addCleanup(T.shutil.rmtree, self.new, ignore_errors=True)

    def copy(self):
        T.shutil.rmtree(self.new / "in", ignore_errors=True)
        (self.d / "list").unlink(missing_ok=True)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            try:
                I.copy(self.d / "gh/buuinput2019", self.new / "in", self.d / "list")
            except SystemExit as e:
                self.assertEqual(e.code, 3)
                return out.getvalue()
        return "ok"

    def test_the_copy(self):
        self.assertEqual(self.copy(), "ok")
        I.check(self.new / "in", self.d / "list")
        (self.new / "in/part1/t1.dat").write_text("made up: t1.daX")                     # the same size
        with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()):
            I.check(self.new / "in", self.d / "list")
        real = I.listing
        with unittest.mock.patch.object(I, "listing", lambda f: {**real(f), **({"part1/t1.dat": 1} if str(f).endswith("/in") else {})}):
            self.assertIn("other names or sizes", self.copy())
        with unittest.mock.patch.object(I, "MAX_PATH", 5):
            self.assertIn("longer than 5", self.copy())
        (self.d / "gh/buuinput2019/electronNucleon/pi 3.out.bz2").rename(self.d / "gh/buuinput2019/electronNucleon/pi 3.out")
        self.assertIn("11 of them .bz2, not 238 and 12", self.copy())

    def test_pins_leave_the_access_time_alone_on_scratch(self):
        f = self.d / "x"
        f.write_text("x")
        for quiet in (True, False):
            os.utime(f, (1e9, 1.1e9))
            self.assertEqual(I.digest(f, noatime=quiet), T.sha(b"x"))
            self.assertEqual(f.stat().st_atime == 1e9, quiet)


del GC.Shift, GC.Balance, GC.Draw
if __name__ == "__main__":
    unittest.main()
