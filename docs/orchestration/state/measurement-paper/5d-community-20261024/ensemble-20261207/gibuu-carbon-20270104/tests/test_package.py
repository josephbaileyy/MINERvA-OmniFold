#!/usr/bin/env python3
"""Tests of gibuu-carbon-20270104's submit, job, fetch and launcher (local: no NERSC, no ROOT, no GiBUU; needs numpy).

    python3 -B tests/test_package.py [-v]

The submit, rebuild and launcher tests are gencmp139-20261222's own, read from its file with this package's names put in. So this
package's shorter list of inputs is tested by the real rebuild too: a file it reads but doesn't list stops it. The job runs whole, with
a stand-in for GiBUU that writes made-up events, and the real card and balance programs."""
import base64
import os
import subprocess
import sys
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
sys.path[:0] = [str(HERE), str(PKG)]
import test_gibuu_carbon as GC  # noqa: E402

GH = "GH=/cvmfs/nova.opensciencegrid.org/externals/gibuu/v2019/Linux64bit+2.6-2.12-e15/GiBUU"


def adapted():
    src = (PKG.parent / "gencmp139-20261222/tests/test_gencmp139.py").read_text()
    for old, new, n in (("connect_gencmp139.sh", "connect_gibuuc.sh", 4), ("mk_gencmp139.py", "mk_gibuuc.py", 1), ("gencmp139-", "gibuuc-", None),
                        ("JobName=gencmp139 ", "JobName=gibuuc ", 1), ("5 gencmp139 RUNNING", "5 gibuuc RUNNING", 1), ("-n gencmp139", "-n gibuuc", 1),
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


MIRROR = "MINERvA-OmniFold/3d-unfolding/genie/buuinput_local"


def gibuu_there(case):
    exe, flux = case.d / "gh/bin/GiBUU.x", case.d / "gh/buuinput2019/neutrino/MINERvA_MEflux.dat"
    for f in (exe, flux):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x")
    exe.chmod(0o755)
    (case.d / "gh/buuinput2019/a b.dat.bz2").write_text("three")
    T.shutil.copytree(case.d / "gh/buuinput2019", case.ps / MIRROR)
    (case.ps / MIRROR / "unpacked.dat").write_text("more than GiBUU's own")
    (case.ps / "gbi").symlink_to(case.ps / MIRROR)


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
        (self.ps / "gbi").unlink()
        self.assertIn("gbi is missing", self.submit().stdout)
        self.assertEqual(self.calls(), [])

    def test_the_input_mirror_must_be_whole(self):
        r = self.submit()                                              # whole, with one file more than GiBUU's own folder
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn(f"input mirror: {self.ps}/{MIRROR}, 3 files; GiBUU's own folder has 2", r.stdout)
        self.log.unlink()
        f = self.ps / MIRROR / "a b.dat.bz2"
        for how, line in ((lambda: f.write_text("four"), "5 a b.dat.bz2"), (f.unlink, "5 a b.dat.bz2"),
                          (lambda: T.shutil.rmtree(self.ps / MIRROR / "neutrino"), "1 neutrino/MINERvA_MEflux.dat")):
            T.shutil.rmtree(self.pw())
            how()
            r = self.submit()
            self.assertEqual((r.returncode, self.calls()), (2, []), r.stdout)
            self.assertIn(f"\n{line}\n", r.stdout)
            self.assertIn("STOP the input mirror is not whole", r.stdout)

    def test_the_link_must_lead_to_the_known_folder(self):
        gbi, other = self.ps / "gbi", self.ps / "other"
        T.shutil.copytree(self.ps / MIRROR, other)                     # whole, but somewhere else
        for how in (lambda: gbi.symlink_to(other), lambda: T.shutil.copytree(other, gbi)):
            gbi.unlink()
            how()
            r = self.submit()
            self.assertEqual((r.returncode, self.calls()), (2, []), r.stdout)
            self.assertIn("not to the known folder", r.stdout)
            T.shutil.rmtree(self.pw())

    def test_a_folder_that_cannot_be_listed_stops(self):
        T.shutil.rmtree(self.d / "gh/buuinput2019/neutrino")
        (self.d / "gh/buuinput2019/a b.dat.bz2").unlink()
        self.assertEqual(self.submit(edit=(' && [ -r "$GH/buuinput2019/neutrino/MINERvA_MEflux.dat" ]', "")).returncode, 2)
        self.assertEqual(self.calls(), [])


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
    def job(self, name="gibuuc-20270104T010203Z", **env):
        pw = self.ps / name
        pw.mkdir()
        files = {n: (PKG / n).read_bytes() for n in ("cards139.py", "balance139.py", "shift139.py")}
        files["jobcard/gibuu_mefhc_numu.job"] = (T.REPO / "3d-unfolding/genie/work_gibuu/gibuu_mefhc_numu.job").read_bytes()
        files["setup_gibuu.sh"] = f"export GIBUU_BIN={self.d}/gibuu\necho set\n".encode()
        for n, b in files.items():
            (pw / n).parent.mkdir(exist_ok=True)
            (pw / n).write_bytes(b)
        (pw / "sent.sha256").write_text("".join(f"{T.sha(b)}  {n}\n" for n, b in files.items()))
        (self.d / "gibuu").write_text(FAKE_GIBUU.format(py=sys.executable, tests=str(HERE)))
        (self.d / "gibuu").chmod(0o755)
        (self.d / "local").mkdir(exist_ok=True)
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
                         ("LOCAL=/tmp\n", f"LOCAL={self.d}/local\n")):
            self.assertEqual(src.count(old), 1, old)
            src = src.replace(old, new)
        (self.d / "job.sh").write_text(src)
        self.log.unlink(missing_ok=True)
        r = subprocess.run(["bash", str(self.d / "job.sh"), str(pw)], capture_output=True, text=True, timeout=300, cwd=self.d,
                           env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})
        self.assertEqual(list((self.d / "local").iterdir()), [], "the node's folder is still there")
        return r, pw

    def test_a_good_run_then_its_fetch(self):
        r, pw = self.job()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        self.assertEqual(r.stdout.count(" rc=0 end="), 16 + 3)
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
        self.assertEqual(len(rows), 16 * 4 + 2 + 3)
        for h, p in rows:
            self.assertEqual(T.sha((pw / p).read_bytes()), h)
        cards = {(pw / f"gen/{n}/task.job").read_bytes() for n in (*range(2001, 2009), *range(2101, 2105), *range(2201, 2205))}
        self.assertEqual(len(cards), 16)
        (pw / "logs").mkdir()
        (pw / "job.jobid").write_text("777\n")
        for e in ("out", "err"):
            (pw / f"logs/job-777.{e}").write_text("log\n")
        src = (PKG / "fetch_remote.sh").read_text().replace("P=/pscratch/sd/j/josephrb\n", f"P={self.ps}\n")
        go = lambda *a: subprocess.run(["bash", "-s", *a], input=src, capture_output=True, text=True, timeout=60,  # noqa: E731
                                       env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d)})
        self.assertEqual(go("fetch", pw.name).returncode, 3)                              # sacct shows no ended job
        (self.d / "sa").write_text("RUNNING\n")
        self.assertIn("has not ended", go("fetch", pw.name).stdout)
        (self.d / "sa").write_text("COMPLETED\n")
        f = go("fetch", pw.name)
        self.assertEqual(f.returncode, 0, f.stdout + f.stderr)
        body = f.stdout.split("== FILE out/shift139.npz")[1].split("\n", 1)[1].split("== END")[0]
        self.assertEqual(base64.b64decode(body), b"z\n")
        self.assertEqual(f.stdout.count("end of the made-up run"), 16)
        for bad in (("fetch",), ("fetch", "../x"), ("submit", pw.name)):
            self.assertEqual(go(*bad).returncode, 2)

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


del GC.Shift, GC.Balance, GC.Draw
if __name__ == "__main__":
    unittest.main()
