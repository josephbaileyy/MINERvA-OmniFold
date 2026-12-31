#!/usr/bin/env python3
"""run_moved.py from the build to the comparison, with stand-ins for MINERvA's libraries (mock/) and for check_moved.py, which has its own tests.
Needs ROOT and a C++ compiler; without them the tests are skipped.   python -B test_run_moved.py"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = Path(os.environ.get("RUN_MOVED", HERE / "run_moved.py"))
CXX = shutil.which("x86_64-conda-linux-gnu-g++") or shutil.which("g++")
OLD = 10 ** 18
OURS = ("event/CVUniverse.h", "cuts/MaxPtMu.h")
THEIRS = ("event/MichelEvent.h", "systematics/Systematics.h", "cuts/MaxPzMu.h")
CHECK = '''import json, os, sys
json.dump([sys.argv[1:], os.environ.get("MPARAMFILES")], open(sys.argv[2], "x"))
sys.exit(int(os.environ.get("CHECK_RC", "0")))
'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


@unittest.skipUnless(CXX and shutil.which("root-config"), "needs ROOT and a C++ compiler")
class Run(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        code, self.src, self.prefix, self.work = self.d / "code", self.d / "src", self.d / "opt", self.d / "work"
        self.here = code / "nd-unfolding/moved_pass"
        self.here.mkdir(parents=True)
        for f in ("moved_dump.cpp",):
            shutil.copy(HERE / f, self.here)
        shutil.copy(SOURCE, self.here / "run_moved.py")
        (self.here / "check_moved.py").write_text(CHECK)
        ours = code / "MINERvA101/MINERvA-101-Cross-Section"
        for to, names in ((ours, OURS), (self.src, THEIRS), (self.prefix / "include", [f"PlotUtils/{p.name}" for p in (HERE / "mock/PlotUtils").iterdir()])):
            for n in names:
                (to / n).parent.mkdir(parents=True, exist_ok=True)
                (to / n).write_text('#include "mock.h"\n')
        shutil.copy(HERE / "mock/mock.h", self.prefix / "include")
        for n in OURS:                                           # the old folder has its own versions of these, which mustn't be used
            (self.src / n).parent.mkdir(exist_ok=True)
            (self.src / n).write_text("#error the old header\n")
        (self.prefix / "lib").mkdir()
        for n in ("MAT", "MAT-MINERvA"):
            (self.prefix / f"lib/lib{n}.a").write_bytes(b"!<arch>\n")
        lists = code / "2d-unfolding/playlist_manifests"
        lists.mkdir(parents=True)
        for p in ("1L", "1B"):
            (lists / f"{p}_MC.txt").write_text("a.root\nb.root\n")
        # the parameter folder is a link, as at NERSC
        real = self.d / "share/MParamFiles"
        (real / "data/FluxConstraints").mkdir(parents=True)
        (real / "data/Reweight").mkdir()
        (real / "top.txt").write_text("top")
        (real / "data/Reweight/a.root").write_text("reweight")
        (real / "data/FluxConstraints/other.txt").write_text("other")
        self.flux = real / "data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt"
        self.flux.write_text("flux")
        os.utime(self.flux, ns=(OLD, OLD))
        (self.prefix / "etc").mkdir()
        (self.prefix / "etc/MParamFiles").symlink_to(real)
        (self.work / "logs").mkdir(parents=True)
        self.cfg = {"periods": ["1L", "1B", "1C"], "prefix": str(self.prefix), "flux_sha256": sha(b"flux"),
                    "headers": {"folder": str(self.src), "sha256": {n: sha(b'#include "mock.h"\n') for n in THEIRS}}}

    def go(self, *periods, cfg=None, **env):
        (self.d / "config.json").write_text(json.dumps(self.cfg | (cfg or {})))
        base = {k: v for k, v in os.environ.items() if not k.startswith("MPARAM")}
        return subprocess.run([sys.executable, "-B", str(self.here / "run_moved.py"), str(self.d / "config.json"), str(self.work), *(periods or ("1L",))],
                              capture_output=True, text=True, timeout=300, env={**base, "CXX": CXX, "MINERVA_PREFIX": str(self.prefix), **env})

    def stops(self, why, *periods, made=(), **k):
        r = self.go(*periods, **k)
        self.assertEqual((r.returncode, why in r.stdout), (2, True), r.stdout[-1500:] + r.stderr[-800:])
        self.assertEqual(sorted(p.name for p in self.work.glob("*.root")), sorted(made))
        self.assertFalse((self.work / "check.json").exists())
        return r

    def test_two_periods(self):
        r = self.go("1L", "1B", MPARAMFILESROOT=str(self.d / "share/MParamFiles"))      # another spelling of the same folder
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        (argv, folder) = json.loads((self.work / "check.json").read_text())
        self.assertEqual(argv, [str(self.d / "config.json"), str(self.work / "check.json"), f"1L={self.work}/1L.root", f"1B={self.work}/1B.root"])
        records = json.loads((self.work / "records.json").read_text())
        self.assertEqual({p: (x["rc"], x["bytes"]) for p, x in records["periods"].items()}, {p: (0, (self.work / f"{p}.root").stat().st_size) for p in ("1L", "1B")})
        self.assertTrue(all(x["max_rss_kib"] > 1000 and x["cpu_seconds"] > 0 for x in records["periods"].values()))
        self.assertIn("moved_dump 1B entries 6000 read 6000 ", (self.work / "logs/1B.log").read_text())
        # the protected file: neither read in the ordinary way nor linked
        self.assertEqual((self.flux.stat().st_atime_ns, records["flux_times"]["before"], records["flux_times"]["after"]["atime_ns"]), (OLD, {"atime_ns": OLD, "mtime_ns": OLD, "size": 4}, OLD))
        mine = self.work / "MParamFiles"
        copy = mine / "data/FluxConstraints" / self.flux.name
        self.assertEqual((copy.read_text(), [x.is_symlink() for x in (mine, mine / "data", copy.parent, copy)]), ("flux", [False] * 4))
        self.assertTrue(all((mine / x).is_symlink() for x in ("top.txt", "data/Reweight", "data/FluxConstraints/other.txt")))
        self.assertEqual((mine / "data/Reweight/a.root").read_text(), "reweight")
        used = {ln.split("  ")[1]: ln.split("  ")[0] for ln in (self.work / "headers.sha256").read_text().splitlines()}
        self.assertTrue({str(self.src / n) for n in THEIRS} | {str(self.here.parents[1] / "MINERvA101/MINERvA-101-Cross-Section" / n) for n in OURS} <= set(used))
        self.assertEqual({p: sha(Path(p).read_bytes()) for p in used}, used)

    def test_the_comparison_decides(self):
        self.assertEqual(self.go(CHECK_RC="1").returncode, 1)

    def test_the_library_finds_the_private_folder(self):
        source = self.here / "moved_dump.cpp"                    # a program that opens the flux file as the library does
        source.write_text(source.read_text().replace("int main(", '''#include <cstdio>
static void readFlux() { for (const char* v : {"MPARAMFILES", "MPARAMFILESROOT"}) { std::string p = std::getenv(v); if (std::string(v) == "MPARAMFILESROOT") p += "/data";
  FILE* f = std::fopen((p + "/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt").c_str(), "r"); char b[9] = {0}; std::cout << v << " " << (f && std::fgets(b, 9, f) ? b : "NONE") << std::endl; } }
int main(''', 1).replace("std::vector<std::string> files;", "readFlux(); std::vector<std::string> files;", 1))
        self.assertEqual(self.go().returncode, 0)
        log = (self.work / "logs/1L.log").read_text()
        self.assertEqual(("MPARAMFILES flux" in log, "MPARAMFILESROOT flux" in log, self.flux.stat().st_atime_ns), (True, True, OLD), log)

    def test_a_program_that_reads_the_protected_file_fails_the_run(self):
        source = self.here / "moved_dump.cpp"
        source.write_text(source.read_text().replace("std::vector<std::string> files;", f'std::ifstream x("{self.flux}"); std::string y; x >> y; std::vector<std::string> files;', 1))
        os.utime(self.flux, ns=(OLD, 2 * OLD))                    # so that an ordinary read moves the access time
        self.stops("times moved: tell cov2d", made=["1L.root"])
        self.assertTrue((self.work / "records.json").exists())

    def test_what_stops_before_the_events(self):
        self.stops("isn't the pinned one", cfg={"flux_sha256": "0" * 64})

    def test_another_environment(self):
        self.stops("the environment is of", cfg={"prefix": "/elsewhere"})
        self.stops("another parameter folder", MPARAMFILESROOT=str(self.d))
        self.stops("the periods are", "1L", "1A")
        self.stops("usage", "1L", "1L")

    def test_other_headers(self):
        other = {**self.cfg["headers"]["sha256"], "cuts/MaxPzMu.h": "0" * 64}
        self.stops("other headers were used", cfg={"headers": {**self.cfg["headers"], "sha256": other}})

    def test_a_fourth_header_from_the_old_folder(self):
        (self.src / "event/CVUniverse.h").write_text('#include "mock.h"\n')
        (self.src / "event/MichelEvent.h").write_text('#include "CVUniverse.h"\n')      # it finds the old one beside itself
        same = {**self.cfg["headers"]["sha256"], "event/MichelEvent.h": sha(b'#include "CVUniverse.h"\n')}
        self.stops("other headers were used", cfg={"headers": {**self.cfg["headers"], "sha256": same}})

    def test_a_program_that_does_not_compile(self):
        (self.here / "moved_dump.cpp").write_text("nonsense\n")
        self.assertIn("protected flux file after: ", self.stops("doesn't compile").stdout)

    def test_periods_that_fail_at_once_are_recorded(self):
        source = self.here / "moved_dump.cpp"
        source.write_text(source.read_text().replace("  std::vector<std::string> files;", "  std::exit(7);\n  std::vector<std::string> files;", 1))
        shutil.copy(self.here.parents[1] / "2d-unfolding/playlist_manifests/1B_MC.txt", self.here.parents[1] / "2d-unfolding/playlist_manifests/1C_MC.txt")
        run = self.here / "run_moved.py"                         # each start takes long enough for the one before to end
        run.write_text(run.read_text().replace("            c = subprocess.Popen(", "            time.sleep(0.5)\n            c = subprocess.Popen(", 1))
        self.stops("moved_dump failed for ['1L', '1B', '1C']", "1L", "1B", "1C")
        self.assertEqual({p: x["rc"] for p, x in json.loads((self.work / "records.json").read_text())["periods"].items()}, {"1L": 7, "1B": 7, "1C": 7})

    def test_our_two_headers_are_used(self):
        for n in OURS:
            source = self.here / "moved_dump.cpp"
            text = source.read_text()
            self.assertEqual(text.count(f'#include "{n}"\n'), 1)
            source.write_text(text.replace(f'#include "{n}"\n', ""))
            self.stops(f"this repository's ['{n}'] weren't used")
            source.write_text(text)
            shutil.rmtree(self.work)
            (self.work / "logs").mkdir(parents=True)

    def test_a_period_that_fails(self):
        lists = self.here.parents[1] / "2d-unfolding/playlist_manifests"
        (lists / "1B_MC.txt").write_text("missing.root\n")
        self.stops("moved_dump failed for ['1B']", "1L", "1B", made=["1L.root"])


if __name__ == "__main__":
    unittest.main()
