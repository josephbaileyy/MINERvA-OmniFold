#!/usr/bin/env python3
"""Tests of noatime139.py: the programs' real commands on small made-up files, traced, with every opening of an input file looked at.

    python3 -B nd-unfolding/joint139/test_noatime139.py [-v]

The commands are those of setupjobs139.py's own list, and one of rounds139.py's, run as child processes. Only the constants that name the real files, and
LightGBM where it isn't installed, are replaced (``SITE``).
"""
import inspect
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import freeze139 as F  # noqa: E402
import noatime139 as A  # noqa: E402
import rounds139 as Q  # noqa: E402
import runfile139 as M  # noqa: E402
import setupjobs139 as P  # noqa: E402
import test_joint139 as J  # noqa: E402
import test_nullexp139 as X  # noqa: E402
from test_setup139 import Binned  # noqa: E402

R = X.R
STRACE = shutil.which("strace")
# Python reads this file at its start, before the program. PLANT: one ordinary read of the event file, by Python or by a shell command.
SITE = '''
import importlib.util, json, os, pathlib, sys, types
c = json.load(open(os.environ["J139_TEST"]))
sys.path[:0] = c["path"]
import noatime139
if c["plant"] == "off":
    noatime139.install = lambda: None
import ratios139, s1_assemble, s5p_universe, s5c_unfold
from unittest import mock
import numpy as np
BINNED
if not importlib.util.find_spec("ROOT"):
    sys.modules["ROOT"] = mock.MagicMock()
if not importlib.util.find_spec("lightgbm"):
    sys.modules["lightgbm"] = types.SimpleNamespace(LGBMClassifier=Binned, LGBMRegressor=Binned, __version__="none")
ratios139.EVENTS_SHA, s1_assemble.CONSTRAINT_SHA256, s5p_universe.SENTINEL_ROWS = c["events_sha"], c["weights_sha"], 0
ratios139.RECEIPT, ratios139.RECEIPT_SHA = pathlib.Path(c["receipt"]), c["receipt_sha"]
real = s5c_unfold.load_inputs
def load_inputs(path):
    if c["plant"] == "python":
        os.close(os.open(path, os.O_RDONLY))
    if c["plant"] == "shell":
        os.system(f"sha256sum '{path}' > /dev/null")
    return real(path)
s5c_unfold.load_inputs = load_inputs
'''


def tracer(out: Path) -> list:
    """What goes before a command so that every opening of a file, by any of its processes, is written to ``out``.<process number>. Nothing without strace."""
    return [STRACE, "-ff", "-qq", "-s", "4096", "-e", "trace=open,openat,openat2", "-o", str(out)] if STRACE else []


def openings(traces: list, folder: Path) -> list:
    """[(file, was it O_NOATIME)] for every successful opening of a file in the folder, by any process. A folder that is only listed isn't a file."""
    out = []
    for line in "".join(t.read_text() for t in traces).splitlines():
        m = re.search(r'\bopen(?:at2?)?\((?:[^"]*, )?"([^"]*)"(\.\.\.)?, (.*)\) = \d+', line)
        if m and m[2]:
            raise AssertionError(f"a name was cut off: {line}")
        if m and "O_DIRECTORY" not in m[3] and Path(m[1]).is_relative_to(folder):
            out.append((str(Path(m[1]).relative_to(folder)), "O_NOATIME" in m[3]))
        elif not m and str(folder) in line and re.search(r"\bopen(at2?)?\(", line) and " = -1 " not in line:
            raise AssertionError(f"not understood: {line}")
    return out


def timeless(record):
    """A record without how long things took, and without the files' times and numbers in start.json, which run_all itself changes."""
    if isinstance(record, dict):
        return {k: timeless(v) for k, v in record.items() if not k.startswith("seconds") and k != "seen"}
    return record


class Programs(X.Run):
    """The inherited tests are not repeated."""

    def setUp(self):
        pinned = M.pinned(json.loads((M.REPO / M.INPUTS).read_text()))              # the two folders of universes get every file of the real ones
        unread = M.unread(json.loads((M.REPO / M.BANK).read_text()), pinned)
        self.bands = F.model_bands()
        super().setUp()                                                            # from here on the event file is a made-up one
        self.folder = f = self.d / "inputs"
        f.mkdir()
        z = {k: v for k, v in self.inputs.items() if k != "edges"} | {"nedges": 5, "measured_weights": np.ones(3)} | {f"edges_{i}": e for i, e in enumerate(J.EDGES)}
        np.savez(f / "events.npz", **z)
        sha = J.sha(f / "events.npz")
        m = mock.patch.object(R, "EVENTS_SHA", sha)
        m.start()
        self.addCleanup(m.stop)
        np.savez(f / "bkg.npz", **self.bkg, meta=json.dumps({"npz_sha256": sha}))
        np.savez(self.bank / "cv.npz", **{k: z[k] for k in ("MCgen", "MCreco", "pass_reco", "pass_truth", "measured")}, bkg_cols=self.bkg["bkg_reco"])
        for u in range(100):                                                       # close to the central weights, or the flux check stops
            for key, k in (("wt", "w_truth"), ("wr", "w_reco")):
                np.save(self.bank / f"Flux_{u}_{key}.npy", self.inputs[k] * (1 + 0.001 * (u % 3)))
        size, there = {"wt": self.inputs["w_truth"], "wr": self.inputs["w_reco"], "bkgw": self.bkg["bkg_w"], "tdw": np.ones(4), "nd": np.ones(4)}, {}
        for p in [*pinned, *(p for g in unread for p in g["files"])]:
            if Path(p).parent.name in M.FOLDERS:
                q = {"bank_v2": self.bank, "bank_detector_v2": self.det}[Path(p).parent.name] / Path(p).name
                there[q] = True
                if not q.exists():
                    np.save(q, size[q.stem.rsplit("_", 1)[1]] * (1 + 0.0001 * (len(there) % 50)))
        for p in {*self.bank.iterdir(), *self.det.iterdir()} - set(there):
            p.unlink()
        self.write(R.MNVTUNE, {"schema": "s5p-mc-truth-pred/1", "npz_sha256": sha})
        self.bind()
        reco, truth = P.cells139.counts(P.cells139.Simulation(f / "events.npz"), P.cells139.J_EDGES)
        cells = [int(c) for c in np.flatnonzero((reco > 0) & (truth > 0))][:60]
        self.cells.write_text(json.dumps(self.cell_doc | {"events_sha256": sha, "supported_cells": cells, "per_cell": {"expected_reco_signal": reco.tolist(), "truth": truth.tolist()}}))
        ratios, changed = self.d / "ratios", self.d / "ratios-for-r"
        changed.mkdir()
        ratios.mkdir()
        for name, row in R.FILES.items():
            p = R.build(name, self.grids, ratios, self.cells if row[0] in ("coarse", "fine") else None)
            (changed / f"{name}-for-r-139.json").write_text(json.dumps(json.loads(p.read_text()) | {R.FOR_R: {}}))
        for p in ratios.glob("rho-*.npz"):
            shutil.copy(p, changed)
        for p in (self.bank, self.det, self.grids):
            shutil.move(p, f / p.name)
        self.unread = [g | {"files": [str(f / "bank" / Path(p).name) for p in g["files"]]} for g in unread]
        self.files = sorted({p for p in f.rglob("*") if p.is_file()} - {Path(p) for g in self.unread for p in g["files"]})
        self.c = {"schema": P.SCHEMA, "root": str(self.d / "run"), "pinned": {str(p): J.sha(p) for p in self.files}, "folders": [str(f / "bank"), str(f / "det")], "unread": self.unread, "cells": str(self.cells),
                  "ratios": str(ratios), "ratios_for_r": str(changed), "for_r": ["nuwro_cv"], "queue": {}, "step_memory_gb": 1,
                  "inputs": {"npz": str(f / "events.npz"), "bkg": str(f / "bkg.npz"), "bkg_sha256": J.sha(f / "bkg.npz"), "bank": str(f / "bank"), "detector_dir": str(f / "det"),
                             "flux_weights": str(self.weights)}}
        (self.d / "setup.json").write_text(json.dumps(self.c))
        (self.d / "site").mkdir()
        (self.d / "site/sitecustomize.py").write_text(SITE.replace("BINNED", inspect.getsource(Binned)))

    def commands(self) -> list:
        """One step of each kind of setup job, as the list has it, but with one experiment a step. The last goes through rounds139.py, as in the main run, with an alternative."""
        slots = P.Setup(self.d / "setup.json").slots()
        out = [slots[n][1][0][k]["command"] for n, k in (("start", 0), ("flux", 0), ("pilot-1", 0), ("pairs-1", 0), ("pairs-1", 4), ("fits-1", 0), ("rfits-1", 1))]
        self.assertEqual([("--development" in c, "half" in c, "quarter" in c, "--for-r" in c) for c in out[3:]],
                         [(True, True, False, False), (True, False, True, False), (False,) * 4, (False, False, False, True)])
        out = [[re.sub(r"^(\d+):\d+$", r"\1:\1", w) for w in c] for c in out]
        out = [[w if w != str(P.THREADS) else "1" for w in c] for c in out]
        more = [w.replace("/pilot", "/main") for w in out[2]] + ["--alternative", str(self.d / "ratios/P1-139.json")]
        return out + [[sys.executable, "-B", str(HERE / "rounds139.py"), "step", json.dumps([more])]]

    def run_all(self, plant="", only=None) -> tuple[list, dict]:
        """Run the commands. Returns the openings of input files, and the products."""
        root = self.d / "run"
        shutil.rmtree(root, ignore_errors=True)
        for p in self.d.glob("trace-*"):
            p.unlink()
        for k in ("", "fits", "fits-for-r"):
            (root / k).mkdir()
        for p in self.files:
            os.utime(p, ns=(10 ** 18, p.stat().st_mtime_ns))                      # long ago, so that the next ordinary read moves it
        (self.d / "t.json").write_text(json.dumps({"path": [str(HERE), str(HERE.parent)], "plant": plant, "events_sha": R.EVENTS_SHA, "weights_sha": J.sha(self.weights),
                                                  "receipt": str(self.receipt), "receipt_sha": J.sha(self.receipt)}))
        env = os.environ | {"J139_TEST": str(self.d / "t.json"), "PYTHONPATH": str(self.d / "site"), "OPENBLAS_NUM_THREADS": "1"}
        found = []
        for k, c in enumerate(self.commands()):
            if only is None or k in only:
                trace = self.d / f"trace-{k}"
                r = subprocess.run(tracer(trace) + c, capture_output=True, text=True, env=env)
                self.assertEqual(r.returncode, 0, f"{c[2:5]} {r.stderr[-3000:]} {r.stdout[-500:]}")
                found += openings(sorted(self.d.glob(f"trace-{k}.*")), self.folder) if STRACE else []
        products = {}
        for p in sorted(root.rglob("*")):
            if p.suffix == ".npz":
                with np.load(p, allow_pickle=False) as z:
                    products[str(p.relative_to(root))] = {n: z[n] for n in z.files}
            elif p.suffix == ".json":
                products[str(p.relative_to(root))] = json.loads(p.read_text())
        return found, products

    def forms(self, products: dict) -> None:
        """The pilot's product and the main run's pass the form check of the design, which is made from the pilot and expects the 33 bands of version 2's covariance."""
        size, pilot = Q.s5p_form.N_FINE, next(p for p in products if p.startswith("pilot/") and p.endswith(".npz"))
        with mock.patch.object(P.setup139.nullexp139.s1_assemble, "CONSTRAINT_SHA256", J.sha(self.weights)):                          # as in the programs' own processes (SITE)
            form = P.setup139.product_form(J.sha(self.folder / "bkg.npz"), P.setup139.code_of(json.loads(str(products[pilot]["meta"]))), self.bands)
        self.assertEqual(len(form["nuisance"]["model"]), 33)
        for name, alternative in ((pilot, None), (pilot.replace("pilot/", "main/"), J.sha(self.d / "ratios/P1-139.json"))):
            own = P.setup139.own_form(P.PILOT_SEED, J.sha(self.d / "ratios/J-mnvtune_v1-139.json"), alternative)["equal"]
            mine = form | {"equal": form["equal"] | own}
            self.assertEqual(Q.s5p_form.problem(self.d / "run" / name, mine, size), (P.PILOT_SEED, None))
            more = mine | {"nuisance": form["nuisance"] | {"model": [*form["nuisance"]["model"], "Rvp1pi"]}}
            self.assertEqual(Q.s5p_form.problem(self.d / "run" / name, more, size), (P.PILOT_SEED, "other nuisance bands than declared"))

    def moved(self) -> list:
        return [str(p.relative_to(self.folder)) for p in self.files if p.stat().st_atime_ns != 10 ** 18]

    def test_no_program_moves_an_access_time_and_no_number_changes(self):
        found, new = self.run_all()
        self.assertEqual(self.moved(), [])
        if STRACE:
            self.assertEqual([f for f, quiet in found if not quiet], [])
            self.assertEqual({f for f, _ in found}, {str(p.relative_to(self.folder)) for p in self.files})      # the first job reads every one, and nobody an unread one
            self.assertGreater(sum(f == "events.npz" for f, _ in found), 8)
        self.assertEqual(len([p for p in new if p.endswith(".npz")]), 6)
        self.forms(new)
        found, old = self.run_all("off")
        self.assertEqual(len(self.moved()), len(self.files))                      # so the check above can fail
        if STRACE:
            self.assertFalse(any(quiet for _, quiet in found))
        self.assertEqual(list(new), list(old))
        self.assertEqual({k: len(v) for k, v in new["start.json"].items() if set(v) != {"sha256", "bytes", "seen"}}, {})
        for name in new:
            self.assertEqual(list(new[name]), list(old[name]))
            for k in new[name]:
                a, b = timeless(new[name][k]), timeless(old[name][k])
                if k in ("meta", "meta_json"):
                    a, b = (timeless(json.loads(str(x))) for x in (a, b))
                np.testing.assert_equal(a, b, f"{name} {k}")

    def test_one_ordinary_read_is_found(self):
        for plant in ("python", "shell"):
            found, _ = self.run_all(plant, only=(2,))
            if plant == "shell":                                                  # Python's planted opening reads nothing, so only the trace shows it
                self.assertEqual(self.moved(), ["events.npz"])
            if STRACE:
                self.assertEqual([f for f, quiet in found if not quiet], ["events.npz"])


for _n in [n for n in dir(X.Run) if n.startswith("test_")]:
    setattr(Programs, _n, None)


class Trace(unittest.TestCase):
    @unittest.skipUnless(STRACE, "strace is not installed: here and in Programs, the single openings of the input files are not checked, only their access times")
    def test_the_trace_shows_each_opening(self):
        """What Programs relies on. The skip above is the only line that tells a reader that its checks of the trace were left out."""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td) / "in"
            d.mkdir()
            for n in ("plain", "quiet", "child"):
                (d / n).write_text("x")
            code = "import os, sys; d = sys.argv[1]; os.open(d + '/plain', os.O_RDONLY); os.open(d + '/quiet', os.O_RDONLY | os.O_NOATIME); os.system(f'cat {d}/child')"
            r = subprocess.run(tracer(Path(td) / "t") + [sys.executable, "-B", "-c", code, str(d)], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout), (0, "x"), r.stderr[-500:])
            self.assertEqual(sorted(openings(sorted(Path(td).glob("t.*")), d)), [("child", False), ("plain", False), ("quiet", True)])


class Opening(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d = Path(td.name)
        self.f = self.d / "a.npy"
        np.save(self.f, np.arange(5000.0))
        self.addCleanup(A.install())
        self.flags = []
        real = os.open
        m = mock.patch.object(os, "open", lambda p, flags, *a, **k: (self.flags.append((str(p), flags)), real(p, flags, *a, **k))[1])
        m.start()
        self.addCleanup(m.stop)

    def test_every_way_of_reading(self):
        for read in (lambda: open(self.f, "rb").close(), lambda: open(str(self.f)).close(), lambda: open(os.fsencode(self.f), "rb").close(), lambda: self.f.read_bytes(), lambda: np.load(self.f),
                     lambda: float(np.load(self.f, mmap_mode="r").sum()), lambda: self.f.open("rb").close(), lambda: Q.hash_all([self.f])):
            self.flags.clear()
            read()
            self.assertTrue(self.flags)
            self.assertTrue(all(flags & os.O_NOATIME for _, flags in self.flags))

    def test_no_fallback(self):
        with mock.patch.object(os, "open", side_effect=PermissionError(1, "Operation not permitted")) as called:
            for read in (self.f.read_bytes, lambda: np.load(self.f, mmap_mode="r"), lambda: Q.hash_all([self.f])):
                called.reset_mock()
                self.assertRaises(PermissionError, read)
                self.assertEqual(called.call_count, 1)

    def test_a_system_without_it_stops(self):
        with mock.patch.object(A.os, "O_NOATIME", create=True):
            del A.os.O_NOATIME
            self.assertRaisesRegex(SystemExit, "no O_NOATIME", A.install)

    def test_only_the_systems_folders_are_left_out(self):
        self.assertEqual(A.SYSTEM, ("/proc/", "/sys/", "/dev/", "/etc/", "/usr/"))
        Path("/proc/self/status").read_text()
        self.assertFalse(self.flags[-1][1] & os.O_NOATIME)
        there = self.d / "usr"
        there.mkdir()
        (there / "x").write_text("1")
        (there / "x").read_text()
        self.assertTrue(self.flags[-1][1] & os.O_NOATIME)

    def test_writing_stays_as_it_was(self):
        for mode in ("w", "a", "r+", "xb"):
            self.flags.clear()
            p = self.d / ("new" if "x" in mode else "b.txt")
            with open(p, mode) as f:
                f.write(b"1" if "b" in mode else "1")
            self.assertEqual(self.flags, [])
        self.assertEqual((self.d / "b.txt").read_text(), "11")

    def test_undone(self):
        self.doCleanups()
        self.assertIs(open, io.open)
        self.assertEqual(open.__module__, "_io")


class Wiring(unittest.TestCase):
    def test_each_program_begins_with_it(self):
        for name in ("rounds139", "setupjobs139", "setup139", "nullexp139", "fit139"):
            self.assertRegex((HERE / f"{name}.py").read_text(), r'\nif __name__ == "__main__":\n    noatime139\.install\(\) .*\n    (sys\.exit|raise SystemExit)\(main\(\)\)\n\Z')


if __name__ == "__main__":
    unittest.main()
