"""Offline tests with invented events and logs: the real script under a stand-in for sacct, the evaluation, the launcher's gates."""
import contextlib
import functools
import hashlib
import io
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import hc_combine                                                    # noqa: E402
import test_connector                                                # noqa: E402
sys.path.insert(0, str(HERE))
import importlib.util                                                # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(f"ws_{name}", HERE/f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


build, ws, jr = load("build"), load("window_sums"), load("jump_ratio")
PW = "gibuuch-20270101T212331Z"
STAMP = "STOP: 01.01.2027  13:34:00"
RUNS = [n for n, step in ws.TASKS]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


@functools.lru_cache(maxsize=None)
def sample(seed, hydrogen, jump=1.0, n=5000):
    """Rows as in FinalEvents.dat: 15 columns, the muon in any row of its event. Cross section ~ E, times jump above 20 GeV.
    Above 10 GeV ten times as many events with a tenth of the weight, for a small error."""
    rng = random.Random(seed)
    d = json.loads((HERE.parent/"flux_phi_t.json").read_text())
    bins = list(zip(d["edges"], d["edges"][1:], d["content"]))
    picks = rng.choices(bins, weights=[v*(10 if a >= 10 else 1) for a, b, v in bins], k=n)
    rows, scale = ["# Run Event ID Charge perweight x y z E px py pz history production enu"], (2 if hydrogen else 3)/n/6
    for i, (a, b, v) in enumerate(picks, 1):
        e = min(rng.uniform(a, b), 99.99)
        w = scale*e/(10 if a >= 10 else 1)*(jump if e >= 20 else 1)*rng.uniform(.5, 1.5)
        event = [(902, -1, w), (1, 1, 0 if hydrogen else w), (101, 1, w)]
        rng.shuffle(event)
        channel = 34 if hydrogen or i % 3 else (1, 35, 34)[i // 3 % 3]
        rows += [f"  1  {i}  {p}  {q}  {x:.12E}  0.0 0.0 9.0  1.2  0.1 0.1 0.9  0  {channel}  {e:.9E}" for p, q, x in event]
    return "\n".join(rows) + "\n"


def row(event, pid, q, w, channel=34, e=7.5):
    return f"  1  {event}  {pid}  {q}  {w:.12E}  0.0 0.0 9.0  1.2  0.1 0.1 0.9  0  {channel}  {e:.9E}\n"


class Reading(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.d = Path(temp.name)
        self.w = self.d/"scratch"/PW
        self.old = self.d/"older.dat"
        (self.d/"bin").mkdir()
        self.state("FAILED")

    def state(self, text):
        p = self.d/"bin/sacct"
        p.write_text(f"#!/bin/bash\necho '{text}'\n")
        p.chmod(0o755)

    def make(self, jump=1.0, plant=None, extra="", old=""):
        """A finished run; pilot.json is made by the job's own functions. extra: rows added to both carbon files."""
        (self.w/"gen").mkdir(parents=True)
        (self.w/"job.jobid").write_text("123\n")
        grids = {}
        for n in RUNS:
            g = self.w/f"gen/{n}"
            g.mkdir()
            (g/"FinalEvents.dat").write_text(sample(n, n > 3100, jump) + (extra if n < 3100 else ""))
            lines = [f" line {i} of the run" for i in range(2000)] + ["### BUU simulation: finished", "", STAMP, ""]
            if plant and plant[0] == n:
                lines[1000] = plant[1]
            (g/"gibuu.log").write_text("\n".join(lines) + "\n")
            (g/"rc").write_text("0\n")
        here = os.getcwd()
        try:
            os.chdir(self.w)
            for k, n in ((1, 3001), (5, 3002)):
                grids[str(k/10)] = dict(C=hc_combine.task(n, k), H=hc_combine.task(n+100, k))
        finally:
            os.chdir(here)
        (self.w/"pilot.json").write_text(json.dumps(dict(grids=grids)))
        self.old.write_text(sample(3001, False, n=300) + old)
        self.pins = {name: sha(self.old if name == ws.OLD else self.w/name) for name in ws.SUMS}
        return grids

    def listing(self):
        files = list(self.w.rglob("*")) + [self.old]
        return {str(p): (p.lstat().st_atime_ns, p.lstat().st_mtime_ns, p.lstat().st_ctime_ns, p.lstat().st_size) for p in files}

    def script(self):
        """The real script with this fixture's two folders, python, sums and size."""
        s = (HERE/"read_remote.sh").read_text()
        for key, value in (("P", self.d/"scratch"), ("PY", sys.executable), ("OLD", f'"{self.old}"'),
                           ("OLD_SIZE", self.old.stat().st_size)):
            s, n = re.subn(f"^{key} ?= ?.*$", f"{key}={value}", s, flags=re.M)
            self.assertEqual(n, 1, key)
        for name, pin in ws.SUMS.items():
            self.assertEqual(s.count(pin), 1)
            s = s.replace(pin, self.pins[name])
        return s

    def run_script(self, rc=0, name=PW, script=None):
        s = script or self.script()
        for p in self.w.rglob("*"):                      # an old access time, so that any ordinary read would move it
            if p.is_file() and not p.is_symlink():
                os.utime(p, (1_000_000_000, 1_100_000_000))
        os.utime(self.old, (1_000_000_000, 1_100_000_000))
        before = self.listing()
        r = subprocess.run(["/bin/bash", "-s", "read", name], input=s, text=True, capture_output=True, cwd=self.d, timeout=60,
                           env=dict(PATH=f"{self.d}/bin:/usr/bin:/bin", TMPDIR=str(self.d)))
        self.assertEqual(r.returncode, rc, (r.stdout[-2000:], r.stderr))
        after = self.listing()
        job = str(self.w/"job.jobid")                    # the script's own cat
        self.assertEqual({**before, job: 0}, {**after, job: 0}, "the reading changed a file or an access time")
        out = self.d/"s.out"
        out.write_text(r.stdout)
        return out

    def result(self, out):
        return json.loads(out.read_text().split("BEGIN WINDOW-SUMS\n")[1].split("END WINDOW-SUMS")[0])

    def ratio(self, out, rc):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            try:
                got = jr.main(out)
            except ValueError as exc:
                got = 3
                print(exc)
        self.assertEqual(got, rc, said.getvalue())
        return said.getvalue()

    def test_good_run(self):
        grids = self.make()
        out = self.run_script()
        d = self.result(out)
        self.assertEqual(d["faults"], [])
        self.assertEqual((d["older_carbon_sample"]["events"], d["older_carbon_sample"]["left_out"]), (300, 0))
        for n in RUNS:
            run = d["runs"][str(n)]
            self.assertEqual(run["log"]["FATAL"]["first"], [dict(line_number=2003, line=STAMP)])      # the normal end
            self.assertEqual((run["log"]["last_line"]["line"], run["log"]["finished_lines"]), (STAMP, [2001]))
            self.assertEqual(run["log"]["NOTICE"]["lines"], 1)                # the same line
            self.assertEqual(run["events"]["left_out"], 0)
            own = grids["0.1" if n in (3001, 3101) else "0.5"]["H" if n > 3100 else "C"]
            for t in ("T2", "T3", "T4", "T5", "T6", "T7"):
                want = {k: v for k, v in json.loads(json.dumps(own[t])).items() if k != "ok"}
                self.assertEqual(run["events"]["T"][t], want)
            mu = [next(r for r in rows if r[2] == 902) for rows in hc_combine.events(self.w/f"gen/{n}/FinalEvents.dat").values()]
            for lo, hi in ws.WINDOWS:
                w = [r[4] for r in mu if lo <= r[14] < hi]
                got = run["events"]["sums"][f"{lo}-{hi}"]
                self.assertEqual(got["muons"], len(w))
                self.assertAlmostEqual(got["sum_w"], sum(w), places=12)
                self.assertAlmostEqual(got["sum_w2"], sum(x*x for x in w), places=14)
        said = self.ratio(out, 0)
        r, err = map(float, re.search(r"^R = (\S+) \+- (\S+)", said, re.M).groups())
        self.assertLess(abs(r-1), 4*err)
        self.assertLess(err, .05)

    def test_odd_events(self):
        """One planted event of each kind and more: none stops the reading, each is counted once, the sums don't move."""
        b = 900000
        odd = (row(b+1, 1, 1, .5, 1) + row(b+1, 101, 1, .5, 1)                                        # no muon
               + row(b+2, 902, -1, .4, 2) + row(b+2, 902, -1, .3, 2)                                  # two muons
               + row(b+3, 902, -1, 0, 35) + row(b+3, 1, 1, 0, 35)                                     # weight zero
               + row(b+4, 902, -1, 0, 1) + row(b+4, 1, 1, .2, 1)                                      # zero, its proton not
               + row(b+5, 902, -1, -.1, 34) + row(b+5, 1, 0, -.1, 34)                                 # negative
               + "  1  2  3\n" + "what is this\n" + row(b+6, 1, 1, .1).replace("7.5", "nan"))        # unreadable
        other = row(b+7, 901, -1, 1e-9) + row(b+8, 902, -1, 1e-9) + row(b+8, 1, 1, 1e-9, 2)           # other: stay in the sums
        self.make(extra=odd+other, old=odd)
        out = self.run_script()
        d = self.result(out)
        for name, e, total in [("3001", d["runs"]["3001"]["events"], 5007), ("3002", d["runs"]["3002"]["events"], 5007),
                               ("old", d["older_carbon_sample"], 305)]:
            with self.subTest(name):
                k = e["kinds"]
                self.assertEqual({x: k[x]["events"] for x in k}, dict(no_muon=1, several_muons=1, weight_zero=2, weight_negative=1,
                                                                      other=0 if name == "old" else 2))
                self.assertEqual((e["events"], e["left_out"], e["unreadable_rows"]["rows"]), (total, 5, 3))
                z, neg = k["weight_zero"], k["weight_negative"]
                self.assertEqual(z["by_channel"], {"35": 1, "1": 1})
                self.assertEqual((z["muon_weight"]["exactly_zero"], z["muon_weight"]["smallest"], z["muon_weight"]["largest"]), (2, 0, 0))
                self.assertEqual((z["events_with_another_weighted_row"], z["other_rows_weight"]["largest"]), (1, .2))
                self.assertEqual((neg["muon_weight"]["negative"], neg["muon_weight"]["sum"]), (1, -.1))
                self.assertEqual(k["several_muons"]["muon_weight"]["rows"], 2)
                share = neg["muon_weight"]["sum_over_all_events_sum"]
                self.assertAlmostEqual(share*(e["sums"]["all"]["sum_w"]+.4+.3-.1), -.1, places=9)
                self.assertEqual(z["first"][0]["first_rows"][0][:5], [1, b+3, 902, -1, 0])
        self.assertEqual(d["runs"]["3101"]["events"]["left_out"], 0)
        self.assertIn("after leaving out 5 events", d["runs"]["3001"]["events"]["information"])
        self.assertIsNotNone(d["runs"]["3001"]["events"]["T"]["T5"]["sigma"])
        self.assertNotIn('"ok"', json.dumps(d["runs"]))
        said = self.ratio(out, 0)
        self.assertIn("run 3001: 5007 events, 5 left out, 3 unreadable rows", said)
        sums = d["runs"]["3001"]["events"]["sums"]["all"]["sum_w"]
        clean = sum(r[4] for r in (next(x for x in rows if x[2] == 902) for rows in self.clean(3001).values()))
        self.assertAlmostEqual(sums, clean+2e-9, places=12)

    def clean(self, n):
        p = self.d/"clean.dat"
        p.write_text(sample(n, n > 3100))
        return hc_combine.events(p)

    def test_only_first_five(self):
        self.make(old="".join(row(900000+i, 902, -1, 0) for i in range(9)))
        k = self.result(self.run_script())["older_carbon_sample"]["kinds"]["weight_zero"]
        self.assertEqual((k["events"], len(k["first"])), (9, 5))

    def test_planted_jump(self):
        for jump in (.6, 1.5):
            with self.subTest(jump):
                self.make(jump)
                self.assertIn("A JUMP", self.ratio(self.run_script(), 4))
                self.w.rename(self.d/f"old{jump}")

    def test_planted_error_line(self):
        cases = [(3001, "forrtl: severe (24): end-of-file", "FATAL", 2), (3102, " STOP: nothing to do", "FATAL", 2),
                 (3002, "energy below the bound", "NOTICE", 2), (3101, "a small stop: here", "NOTICE", 2)]
        for n, text, name, lines in cases:
            with self.subTest(text):
                self.make(plant=(n, text))
                out = self.run_script()
                log = self.result(out)["runs"][str(n)]["log"]
                self.assertEqual(log[name]["lines"], lines)
                self.assertEqual(log[name]["first"][0], dict(line_number=1001, line=text))
                self.assertIn(text if name == "FATAL" else "NOTICE 2", self.ratio(out, 0))
                self.w.rename(self.d/f"old{n}")

    def test_faults_are_told(self):
        """A changed or missing file isn't counted, the others are; without the small test's files there is no ratio."""
        self.make()
        script = self.script()                           # made before any file is touched
        for name, ratio in [("gen/3001/gibuu.log", 3), ("gen/3101/FinalEvents.dat", 3), ("pilot.json", 3), (ws.OLD, 0)]:
            p = self.old if name == ws.OLD else self.w/name
            raw = p.read_bytes()
            (self.d/"elsewhere").write_bytes(raw)
            for how in ("changed", "missing", "link"):
                with self.subTest(name=name, how=how):
                    p.unlink()
                    if how == "changed":
                        p.write_bytes(raw[:-2] + b"1\n")
                    if how == "link":
                        p.symlink_to(self.d/"elsewhere")
                    r = subprocess.run(["/bin/bash", "-s", "read", PW], input=script, text=True, capture_output=True, cwd=self.d,
                                       timeout=60, env=dict(PATH=f"{self.d}/bin:/usr/bin:/bin", TMPDIR=str(self.d)))
                    self.assertEqual(r.returncode, 3, (r.stdout[-2000:], r.stderr))
                    out = self.d/"s.out"
                    out.write_text(r.stdout)
                    d = self.result(out)
                    # without pilot.json neither hydrogen run can be compared
                    self.assertEqual(len(d["faults"]), 3 if name == "pilot.json" else 1, d["faults"])
                    self.ratio(out, ratio)
                    if name == "gen/3101/FinalEvents.dat":
                        self.assertIsNone(d["runs"]["3101"]["events"])
                    self.assertIsNotNone(d["runs"]["3102"]["events"])
                    p.unlink(missing_ok=True)
                    p.write_bytes(raw)

    def test_hydrogen_must_agree_with_the_job(self):
        self.make()
        p = self.w/"pilot.json"
        d = json.loads(p.read_text())
        d["grids"]["0.5"]["H"]["T5"]["sigma"] *= 1.001
        p.write_text(json.dumps(d))
        self.pins["pilot.json"] = sha(p)
        out = self.run_script(rc=3)
        self.assertEqual(self.result(out)["faults"], ["run 3102: T2 to T7 missing or not as in pilot.json"])
        self.ratio(out, 3)
        good = p.read_bytes()
        for t in ws.CHECKS:                              # one number missing in pilot.json
            with self.subTest(t):
                d = json.loads(good)
                d["grids"]["0.5"]["H"]["T5"]["sigma"] /= 1.001
                d["grids"]["0.1"]["H"][t] = None
                p.write_text(json.dumps(d))
                self.pins["pilot.json"] = sha(p)
                self.assertIn("run 3101: T2 to T7 missing or not as in pilot.json", self.result(self.run_script(rc=3))["faults"])

    def test_hydrogen_without_usable_events(self):
        self.make()
        p = self.w/"gen/3102/FinalEvents.dat"
        raw = p.read_bytes()
        for text in (row(1, 902, -1, 0).encode(), b"", raw+row(900000, 902, -1, 0).encode()+row(900001, 902, -1, 1e-9).encode()):
            with self.subTest(len(text)):
                p.write_bytes(text)
                self.pins["gen/3102/FinalEvents.dat"] = sha(p)
                out = self.run_script(rc=3)
                self.assertEqual(self.result(out)["faults"], ["run 3102: T2 to T7 missing or not as in pilot.json"])
                self.ratio(out, 3)

    def test_channels_and_huge_numbers(self):
        b = 900000
        pair = [row(b+1, 902, -1, .4, 34), row(b+1, 902, -1, .3, 1)]
        huge = row(b+2, 902, -1, 1).replace("1.000000000000E+00", "1e308") + row(b+3, 902, -1, 1).replace("1.000000000000E+00", "1e308")
        self.assertEqual(huge.count("1e308"), 2)
        for rows in (pair, pair[::-1]):
            e = ws.events((sample(3001, False, n=50) + "".join(rows) + huge).encode(), hc_combine)
            self.assertEqual(e["kinds"]["several_muons"]["by_channel"], {"1+34": 1})
            self.assertEqual((e["events"], e["unreadable_rows"]["rows"]), (51, 2))

    def test_no_reading_without_noatime(self):
        self.make()
        s = self.script()
        self.assertEqual(s.count("os.O_NOATIME"), 1)
        bad = s.replace("with open(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME)", "raise OSError(1, 'no')\n    with open(os.open(path, 0)")
        d = self.result(self.run_script(rc=3, script=bad))
        self.assertEqual(len(d["faults"]), 10)

    def test_script_stops(self):
        self.make()
        for name in ("gibuuch-1", PW+"/../x", "gibuuch-20270101T212332Z"):
            self.run_script(rc=2, name=name)
        for state in ("RUNNING", "PENDING", "SUSPENDED", ""):
            self.state(state)
            self.assertNotIn("WINDOW-SUMS", self.run_script(rc=2).read_text())

    def test_limits_and_flux(self):
        integral = jr.energy_flux()
        d = json.loads(jr.FLUX.read_text())
        brute = sum(v*(a+b)/2 for a, b, v in zip(d["edges"], d["edges"][1:], d["content"]) if 20 <= a < 30)
        self.assertAlmostEqual(integral["20-30"]/brute, 1, places=12)

        def runs(r):
            one = {w: dict(sum_w=integral[w], sum_w2=1e-20, muons=9) for w in integral}
            one["20-30"] = dict(one["20-30"], sum_w=integral["20-30"]*r)
            return {str(n): dict(log=dict(FATAL=None, NOTICE=None, all_lines=1, last_line=None),
                                 events=dict(events=9, left_out=0, unreadable_rows=dict(rows=0),
                                             sums=dict(one, all=dict(sum_w=2.0, sum_w2=1, muons=9)))) for n in RUNS}
        out = self.d/"x"
        for r, rc in ((.849, 4), (.851, 0), (.97, 0), (1.099, 0), (1.101, 4)):
            out.write_text("BEGIN WINDOW-SUMS\n"+json.dumps(dict(faults=[], runs=runs(r)))+"\nEND WINDOW-SUMS\nread rc=0\n")
            self.ratio(out, rc)
        # a target with a larger cross section weighs no more than the other
        two = json.loads(json.dumps(runs(1)))             # no rows shared between runs
        for n in ("3001", "3002"):
            for w in two[n]["events"]["sums"].values():
                w["sum_w"] *= 5
            two[n]["events"]["sums"]["20-30"]["sum_w"] *= 1.2
        self.assertAlmostEqual(jr.ratio(two, integral, list(two))[0], 1.1, places=12)
        # compute-prep's case: dividing each run by its own total instead of its target's mean gives 1.3431, a jump
        flat = {w: 1.0 for w in integral}
        odd = json.loads(json.dumps(runs(1)))
        for n, (total, low, high) in zip(("3001", "3002", "3101", "3102"), ((10, 1, 3), (30, 3, 2), (50, 2, 2), (50, 3, 2))):
            s = odd[n]["events"]["sums"]
            s["all"]["sum_w"], s["15-20"]["sum_w"], s["20-30"]["sum_w"] = total, low, high
        want = (5/20+4/50)/(4/20+5/50)
        self.assertAlmostEqual(jr.ratio(odd, flat, list(odd))[0], want, places=12)
        # an empty window that is only information doesn't take the answer away
        empty = json.loads(json.dumps(runs(1)))
        for n in RUNS:
            empty[str(n)]["events"]["sums"]["30-50"]["sum_w"] = 0
        out.write_text("BEGIN WINDOW-SUMS\n"+json.dumps(dict(faults=[], runs=empty))+"\nEND WINDOW-SUMS\nread rc=0\n")
        self.assertIn("no events in 30-50", self.ratio(out, 0))

    def test_carried_and_generated(self):
        sent = (HERE/"read_remote.sh").read_text()
        for name in ("hc_flux", "hc_combine"):
            self.assertEqual(sent.count((HERE.parent/f"{name}.py").read_text()), 1)
        self.assertEqual(ws.LEPTONS, hc_combine.LEPTONS)
        self.assertEqual(jr.WINDOWS, ws.WINDOWS)
        self.assertEqual(jr.FLUX_SHA, hc_combine.hc_flux.SOURCE)
        for name, raw in build.render(HERE).items():
            self.assertEqual((HERE/name).read_bytes(), raw, name)
        own = (HERE/"window_sums.py").read_text() + (HERE/"read_head.sh.in").read_text() + (HERE/"read_tail.sh.in").read_text()
        for word in ("sbatch", "scancel", "scontrol", "mkdir", "rm ", "mv ", "'w'", '"w"', ".write(", "O_WRONLY", "O_RDWR", "O_CREAT"):
            self.assertNotIn(word, own)


class Launcher(test_connector.Connector):
    """The small test's own harness: no connection is possible in it."""
    def setUp(self):
        # build the harness's fixture from this folder's two files
        self.old = test_connector.HERE
        fixture = tempfile.TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        f = Path(fixture.name)
        for new, name in (("connect_gibuuchsums.sh", "connect_gibuuch.sh"), ("read_remote.sh", "submit_remote.sh")):
            (f/name).write_bytes((HERE/new).read_bytes())
        (f/"fetch_remote.sh").write_text("")
        test_connector.HERE = f
        self.addCleanup(setattr, test_connector, "HERE", self.old)
        super().setUp()
        (self.d/"read_remote.sh").write_bytes((HERE/"read_remote.sh").read_bytes())
        self.s = self.d/"read_remote.sh"

    def test_guards(self):
        for args, kw in [(("read", PW), dict(pin="0"*64)), (("read", PW), dict(token="ACK-COV2D-OTHER")),
                         (("read", PW+"/bad"), dict(rc=2)), (("read",), dict(rc=2)), (("submit",), dict(rc=2)),
                         (("fetch", PW), dict(rc=2)), (("read", PW), dict(rc=4, END_DATE="2001-01-01T00:00:00")),
                         (("read", PW, "--check-only"), dict(rc=0))]:
            with self.subTest(args=args, **kw):
                self.run_mock(*args, **kw)
        (self.d/"stop").touch()
        self.assertIn(b"no new NERSC step", self.run_mock("read", PW))
        (self.d/"stop").unlink()
        self.s.write_text("changed")
        self.assertIn(b"pinned", self.run_mock("read", PW))

    def test_snapshot(self):
        self.run_mock("read", PW, rc=0)
        self.assertIn(f"bash -s read {PW}", (self.d/"args").read_text())
        self.assertEqual((self.d/"received").read_bytes(), self.s.read_bytes())


del test_connector.Connector                                         # its own tests run from its own file

if __name__ == "__main__":
    unittest.main(verbosity=2)
