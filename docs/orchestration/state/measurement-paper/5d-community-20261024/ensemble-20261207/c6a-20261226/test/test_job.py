#!/usr/bin/env python3
"""Runs launch/job.sh itself in a made-up scratch folder: real pins, patch, Python and order of steps. Only MINERvA's software is replaced: cmake and make
by stand-ins, and the event program by a script that writes the made-up ROOT files of test_c6a_columns.py. Sources: test/prod/ holds the two production
files that the pins name and that are in git (runEventLoopOmniFold.cpp, CVUniverse.h); for the other four the box writes its own pins."""
import hashlib, os, re, shutil, stat, subprocess, sys, unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_c6a_columns as M  # noqa: E402

C, PACK = M.C, os.path.join(HERE, "..")
PW = "c6a-20270101T000000Z"
GEANT = "\n".join(f'  ret[std::string("GEANT_{n}")].push_back(new GeantHadronUniverse<T>(chain, {s}, {p} ));'
                  for n, p in (("Proton", 2212), ("Neutron", 2112), ("Pion", 211)) for s in ("1.", "-1."))
PROGRAM = """#!/bin/bash
p=$(basename "$2" _MC.txt); [ "$(basename "$1")" = ${p}_Data.txt ] || exit 9
[ "$(compgen -e | grep ^MNV101_ | sort | tr '\\n' ' ')" = "MNV101_C6A MNV101_DISABLE_TRUTH_MISSES MNV101_DUMP_UNIVERSES " ] || exit 8
[ "$MNV101_DUMP_UNIVERSES" = GEANT_Neutron ] || exit 8
echo $p >> @D@/started; [ ! -e @D@/crash-$p ] || { echo 'made-up crash'; exit 134; }
cp @D@/$p.root runEventLoopOmniFold.root
"""


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


class Job(M.Case):
    N = 120

    def write(self, path, text, x=False):
        f = self.path(path)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w") as h:
            h.write(text)
        if x:
            os.chmod(f, 0o755)
        return f

    def setUp(self):
        super().setUp()
        canon, src = "MINERvA-OmniFold/", "MINERvA-OmniFold/MINERvA101/MINERvA-101-Cross-Section/"
        pins = []
        for ln in open(os.path.join(PACK, "launch/sources.sha256")):
            want, f = ln.split()
            real = os.path.join(HERE, "prod", os.path.basename(f))
            path = self.write(src + f, open(real).read() if os.path.exists(real) else "// made up\n")
            if os.path.exists(real):
                self.assertEqual(sha(path), want)
            pins.append(f"{sha(path)} {f}\n")
        for p in C.PLAYLISTS:
            for k in ("Data", "MC"):
                self.write(f"{canon}2d-unfolding/playlist_manifests/{p}_{k}.txt", self.write(f"files/{p}_{k}.root", "x") + "\n")
        self.write("software/universes/GeantHadronSystematics.cxx", GEANT)
        self.write("software/data/mhrwKineRenorm/a.root", "x")
        self.write("software/data/hadronReweight/new_geant4_xsec.root", "x")
        self.write("bin/cmake", "#!/bin/bash\ngrep -q MNV101_C6A ../src/runEventLoopOmniFold.cpp && [ -f ../src/event/C6aColumns.h ]\n", True)
        self.write("bin/make", f"#!/bin/bash\n[ ! -e {self.d}/no-build ] || {{ echo 'error: made up'; exit 2; }}\ncp {self.d}/program runEventLoopOmniFold\n", True)
        self.write("program", PROGRAM.replace("@D@", self.d), True)
        self.write(canon + "setup_salloc_env.sh", f"export PLOTUTILSROOT={self.d}/software PATH={self.d}/bin:$PATH TMPDIR=/nowhere MNV101_SKIP_SYST=1\n")
        os.makedirs(self.path(canon + "MINERvA101/opt/lib/cmake"))
        v = subprocess.run([sys.executable, "-I", "-c", "import sys, numpy, uproot, awkward; print('python', sys.version.split()[0], 'numpy', numpy.__version__, "
                            "'uproot', uproot.__version__, 'awkward', awkward.__version__)"], capture_output=True, text=True, check=True).stdout.strip()
        job = open(os.path.join(PACK, "launch/job.sh")).read()
        for a, b in (("P=/pscratch/sd/j/josephrb", f"P={self.d}"), ("PY=/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python3", f"PY={sys.executable}"),
                     ("HOME_N=/global/homes/j/josephrb", f"HOME_N={self.d}"), ('PY_WANT="python 3.10.19 numpy 2.2.6 uproot 5.6.9 awkward 2.8.11"', f'PY_WANT="{v}"')):
            self.assertEqual(len(re.findall("^" + re.escape(a) + "$", job, re.M)), 1, a)
            job = re.sub("^" + re.escape(a) + "$", lambda _: b, job, flags=re.M)
        self.write(PW + "/job.sh", job)
        self.write(PW + "/sources.sha256", "".join(pins))
        shutil.copy(os.path.join(PACK, "src/event/C6aColumns.h"), self.path(PW))
        shutil.copy(os.path.join(PACK, "src/runEventLoopOmniFold-c6a.patch"), self.path(PW, "c6a.patch"))
        shutil.copy(os.path.join(PACK, "py/c6a_columns.py"), self.path(PW))
        self.seal()

    def seal(self):
        self.write(PW + "/inputs.sha256", "".join(f"{sha(self.path(f))} {self.path(f)}\n" for f in ("events.npz", "bkg.npz")))
        self.write(PW + "/sent.sha256", "".join(f"{sha(self.path(PW, f))}  {f}\n" for f in ("job.sh", "sources.sha256", "inputs.sha256", "C6aColumns.h", "c6a.patch", "c6a_columns.py")))

    def job(self):
        r = subprocess.run(["bash", self.path(PW, "job.sh"), self.path(PW)], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"}, timeout=300)
        started = self.path("started")
        return r.returncode, r.stdout + r.stderr, open(started).read().split() if os.path.exists(started) else []

    def stops(self, why, started=0):
        rc, log, n = self.job()
        self.assertEqual(rc, 2, log)
        self.assertRegex(log, "STOP .*" + why)
        self.assertIn("C6A rc=2", log)
        self.assertEqual(len(n), started, log)
        self.assertFalse(os.path.exists(self.path(PW, "products.sha256")))
        self.assertFalse(os.path.exists(self.path(PW, "out/c6a-receipt.json")))
        return log


class Passes(Job):
    def test_whole_job(self):
        rc, log, started = self.job()
        self.assertEqual(rc, 0, log)
        self.assertEqual([started[0], sorted(started)], ["1L", C.PLAYLISTS])
        self.assertIn("C6A rc=0", log)
        r = subprocess.run(["sha256sum", "-c", "--quiet", "../products.sha256"], cwd=self.path(PW, "out"))
        self.assertEqual(r.returncode, 0)
        self.assertEqual(sorted(os.listdir(self.path(PW, "roots"))), sorted(p + ".root" for p in C.PLAYLISTS))


class Stops(Job):
    def test_sent_file(self):
        open(self.path(PW, "c6a.patch"), "a").write("\n")
        rc, log, n = self.job()
        self.assertEqual([rc, n], [2, []])

    def test_source(self):
        open(self.path("MINERvA-OmniFold/MINERvA101/MINERvA-101-Cross-Section/cuts/MaxPtMu.h"), "a").write("\n")
        self.stops("MaxPtMu.h isn't the pinned source")

    def test_event_file_gone(self):
        os.remove(self.path("files/1P_MC.root"))
        self.stops("a file of 1P_MC.txt is missing")

    def test_no_neutron_files(self):
        os.remove(self.path("software/data/mhrwKineRenorm/a.root"))
        self.stops("no files in data/mhrwKineRenorm")

    def test_no_cross_sections(self):
        os.remove(self.path("software/data/hadronReweight/new_geant4_xsec.root"))
        self.stops("no data/hadronReweight/new_geant4_xsec.root")

    def test_order_of_weights(self):
        lines = GEANT.split("\n")
        self.write("software/universes/GeantHadronSystematics.cxx", "\n".join([lines[0], lines[1], lines[3], lines[2], *lines[4:]]))
        self.stops("another order")

    def test_build(self):
        self.write("no-build", "")
        self.stops("not compiled: the build failed; no event was read")
        self.assertEqual([os.listdir(self.path(PW, d)) for d in ("out", "roots")], [[], []])

    def test_another_c1_file(self):
        with open(self.path("bkg.npz"), "ab") as f:
            f.write(b"x")
        self.stops("aren't the pinned ones")

    def test_first_playlist_crashes(self):
        self.write("crash-1L", "")
        self.assertIn("made-up crash", self.stops("the other 11 weren't started", 1))

    def test_first_playlist_fails_a_check(self):
        self.trees["1L"]["signal"]["c6a_dev_P"][self.kept["1L"]["signal"][3]] = 1e-3
        self.root("1L")
        log = self.stops("the other 11 weren't started", 1)
        self.assertIn('"signal: events"', log)                            # the record of the check, whole
        self.assertIn('"background: columns filled"', log)

    def test_later_playlists_fail(self):
        self.write("crash-1E", "")
        self.trees["1O"]["background"]["c6a_dev_ecal"][self.kept["1O"]["background"][3]] = 1e-3
        self.root("1O")
        self.stops("didn't pass: 1E 1O", 12)

    def test_joined_file_fails(self):
        self.c1(lambda x, w: (x.update(signal=np.vstack([x["signal"], x["signal"][:1]])), w.update(signal=np.append(w["signal"], 1.0))))
        self.seal()
        rc, log, n = self.job()
        self.assertEqual([rc, len(n)], [2, 12], log)
        self.assertIn("the joined file didn't pass", log)
        self.assertFalse(os.path.exists(self.path(PW, "products.sha256")))


if __name__ == "__main__":
    unittest.main()
