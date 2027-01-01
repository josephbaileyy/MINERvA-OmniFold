"""Offline fault tests. No scheduler, credential, data or network required."""
import json
from concurrent.futures import ThreadPoolExecutor
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import build
import hc_cards as cards
import hc_flux as flux
import hc_combine as diag


class Unit(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.d = Path(self.temp.name)
        flux.write_grids(self.d)

    def test_frozen_inputs_and_package(self):
        for name, raw in build.render(ROOT).items():
            self.assertEqual((ROOT/name).read_bytes(), raw)
        for name in ("job.sh", "inputs.py", "hc_cards.py", "fetch_remote.sh"):
            self.assertNotIn("/gbi", (ROOT/name).read_text())
        for name in ("job.sh", "fetch_remote.sh"):
            lines = [line for line in (ROOT/name).read_text().splitlines() if "rm -rf " in line]
            self.assertEqual(lines, ['trap \'rm -rf -- "${L:?}"\' EXIT'] if name=="job.sh" else [])
        (self.d/"frozen.job").write_bytes((ROOT/"frozen.job").read_bytes()+b" ")
        (self.d/"flux_phi_t.json").write_text("0 20 20")
        try:
            os.chdir(self.d)
            with self.assertRaises(ValueError):
                cards.reference()
            with self.assertRaises(ValueError):
                flux.source()
        finally:
            os.chdir(ROOT)

    def test_flux_and_weight(self):
        t = flux.checked(self.d)
        self.assertEqual([t[k][0]["original_or_merged_checked"] for k in (1, 5)], [128, 60])
        narrow = t[5][0]["narrow_bins"]
        self.assertEqual(len(narrow), 85)
        self.assertAlmostEqual(narrow[9]["difference"], -1.04374665874862e-6, places=17)
        for a, b, v in flux.source():
            corrected = math.fsum(flux.production_weight(i/10, t)*t[5][1][i//5]/10
                                  for i in range(a, b))
            self.assertTrue(math.isclose(corrected, v, rel_tol=1e-12, abs_tol=0))
        self.assertNotEqual(flux.production_weight(1.55, t), 1)
        self.assertEqual(flux.production_weight(100, t), 1)
        for e in [-.01, 100.01, math.nan]:
            with self.assertRaises(ValueError):
                flux.production_weight(e, t)

    def test_flux_faults(self):
        for k, name in flux.FILES.items():
            p = self.d/name
            lines = p.read_text().splitlines(True)
            for i, value in [(0, ""), (3, "0.777 1\n"), (-1, "0"), (4, "nan"),
                             (5, str(float(lines[5].split()[1])*k/10))]:
                new = lines.copy()
                new[i] = value if i in (0, 3) else new[i].split()[0]+" "+value+"\n"
                p.write_text("".join(new))
                with self.assertRaises(ValueError):
                    flux.verify(p, k, flux.source())
            p.write_text("0 20 20\n")
            with self.assertRaises(ValueError):
                flux.verify(p, k, flux.source())
            p.write_text("".join(lines))

    def test_cards(self):
        local = Path("/tmp/chABCDEFGH")
        for n in cards.TASKS:
            s = cards.make(n, local)
            cards.check(n, local, s.encode())
            self.assertNotIn("/gbi'", s)
            self.assertIn("SEED="+str(n*7919+12345), s)
            for a, b in [("minimumEnergy=0.005", "minimumEnergy=0.0"), ("SEED=", "SEED=1"),
                         ("100.0", "20.0"), ("include2p2hQE   = F", "include2p2hQE   = T"),
                         ("/in'", "/old'"), (".dat'", ".txt'")]:
                if a in s:
                    with self.assertRaises(ValueError):
                        cards.check(n, local, s.replace(a, b).encode())
            if n in (3101, 3102):
                for token in ("include2p2hQE   = F", "target_A=1\n", "target_Z=1\n", "numEnsembles=48000"):
                    self.assertIn(token, s)
            if n != 3000:
                self.assertIn("Enu_upper_cut    = 100.0", s)
        with self.assertRaises(ValueError):
            cards.make(3001, Path("/tmp/chBAD'PATH"))

    def test_event_limits(self):
        def sample(high=90, tail=.05, h=False, channels=(1, 36, 34), total=3):
            rows = {}
            for i, (e, w) in enumerate([(20, .5), (8, .5-tail), (high, tail)]):
                def row(pid, q, pw):
                    return (1, i, pid, q, pw, 0, 0, 0, .92, 0, 0, 0, 0, channels[i], e)
                rows[1, i] = [row(902, -1, total*w), row(1, 1, 0)]
            return rows

        def check(**kwargs):
            return diag.evaluate(sample(**kwargs), kwargs.get("h", False), 1)

        for tail in (.02, .12):
            self.assertTrue(check(tail=tail, total=4)["T2"]["ok"])
        for opts in (dict(high=80), dict(tail=.019), dict(tail=.121)):
            self.assertFalse(check(**opts)["T2"]["ok"])
        for high in (100.0000001, -1):
            self.assertFalse(check(high=high)["T3"]["ok"])
        self.assertTrue(check(high=100)["T3"]["ok"])
        for channels in [(2, 35, 34), (1, 2, 34), (1, 36, 2)]:
            self.assertFalse(check(channels=channels)["T4"]["ok"])
        for forbidden in (1, 35, 36):
            self.assertFalse(check(h=True, channels=(2, forbidden, 34))["T4"]["ok"])
        for h, lo, hi in [(False, 2.5, 5), (True, 1.5, 3.5)]:
            for v in (lo, hi, lo-.01, hi+.01):
                self.assertEqual(check(h=h, total=v)["T5"]["ok"], lo <= v <= hi)
        for more in (False, True):
            g = sample(channels=(2, 2, 34))
            r = g[1, 0]
            if more:
                r.append(r[-1])
            else:
                r.pop()
            self.assertFalse(diag.evaluate(g, True, 5)["T4"]["ok"])
            r.append(r[0]) if more else r.clear()
            with self.assertRaises(ValueError):
                diag.evaluate(g, True, 5)
        g = sample()
        r = g[1, 0]
        r.extend([r[1][:4]+(1.5,)+r[1][5:-1]+(101,)]*2)
        ev = diag.evaluate(g, False, 1)
        self.assertFalse(ev["T3"]["ok"])
        for key in ("inner_C", "low_N", "negative_Eavail"):
            self.assertEqual(ev["T6"][key]["sigma_share"], .5)
        self.assertEqual(ev["T6"]["low_N"]["rows"], 2)
        self.assertEqual(ev["T6"]["low_N"]["events"], 1)

    def test_slope_and_log(self):
        for k in (1, 5):
            slope = diag.slope([1.49]*50+[20]*25+[19.99]*24, k)
            self.assertEqual((slope["chi2_per_ndf"], slope["ndf"]), (25, 4))
            self.assertEqual(slope["above20"][0], 25)
            self.assertEqual(slope["below20"][-1], 24)
        (self.d/"rc").write_text("0")
        (self.d/"FinalEvents.dat").write_text("x")
        for msg in ("ERROR opening", "STOP: nLine", "Fortran runtime error", "forrtl: severe (408)"):
            (self.d/"gibuu.log").write_text(msg)
            self.assertFalse(diag.runtime(self.d)["ok"])
            self.assertTrue(diag.runtime(self.d, probe=True)["ok"])
        for msg in ("bound nucleon below upper bound", "bounds check", "stop:", "STOP :",
                    "ERROR  opening", "Index above upper bound", "fortran runtime error"):
            (self.d/"gibuu.log").write_text("first\n"+msg+"\n")
            result = diag.runtime(self.d)
            self.assertTrue(result["ok"])
            self.assertEqual(result["log_findings"], [
                dict(file=str(self.d/"gibuu.log"), line_number=2, line=msg)])
        (self.d/"gibuu.log").write_text("bounds check\n"*21+"STOP: nLine\n")
        result = diag.runtime(self.d)
        self.assertEqual(len(result["log_findings"]), 20)
        self.assertEqual(result["log_error"], "STOP:")
        self.assertFalse(result["ok"])
        (self.d/"FinalEvents.dat").unlink()
        self.assertFalse(diag.runtime(self.d, probe=True)["ok"])


GH = "/cvmfs/nova.opensciencegrid.org/externals/gibuu/v2019/Linux64bit+2.6-2.12-e15/GiBUU"
P = "/pscratch/sd/j/josephrb"
HELD = ("JobId=42 JobName=gibuuch JobState=PENDING Reason=JobHeldUser Priority=0 "
        "Account=m5425 TimeLimit=00:30:00 NumNodes=1 QOS=debug")
FAKE = r'''
from pathlib import Path
import sys, os, time
n = int(Path.cwd().name)
card = sys.stdin.read()
assert "SEED="+str(7919*n+12345)+"\n" in card
folder = Path.cwd().parent
assert str(folder/"in") in card
k = "p" if n == 3000 else "f" if n % 2 else "c"
assert str(folder/("in/neutrino/MINERvA_MEflux.dat" if n == 3000 else k+".dat")) in card
if n != 3000:
    assert len((folder/(k+".dat")).read_text().splitlines()) == (1000 if k=="f" else 200)
    # All four have to reach the same barrier before any can finish.
    for _ in range(200):
        if all((folder/str(i)/"ready").exists() for i in [3001,3002,3101,3102]):
            break
        (Path.cwd()/"ready").touch()
        time.sleep(.01)
    else:
        sys.exit(7)
h = n >= 3100
fault = os.environ.get("FAULT", "")
print("fake", n, flush=True)
if fault == "notices":
    print("bound nucleon below upper bound")
    print("stop: example")
    if n == 3000:
        print("STOP: example")
    if n == 3101:
        print("forrtl: severe (408)")
if n == 3000 and fault == "probe":
    sys.exit(3)
if (k == "f" and fault == "fine") or (k == "c" and fault == "coarse"):
    print("STOP: refused flux")
    sys.exit(0)
if n == 3101 and fault == "missing":
    sys.exit(0)
if n == 3001:
    if fault == "changed":
        (folder/"in/part0").write_text("changed")
    if fault == "sent":
        Path(os.environ["PW"], "frozen.job").write_text("changed")
    if fault == "flux":
        (folder/"f.dat").write_text("changed")
    if fault == "exit":
        sys.exit(9)
with open("FinalEvents.dat","w") as f:
    for i in range(100):
        e = 88 if i >= 95 else 1.55
        c = 34 if h else (1,35,34)[i%3]
        run = 1
        w = .02 if h else .035
        if fault=="draft":
            e, c, w = 25, 2, .03
        if fault=="runs" and i==1:
            run=2
        if fault=="above" and i==1:
            e=100.1
        if fault=="bad ratio":
            w=.03
        if fault=="ratio endpoints":
            w=(.02 if k=="f" else .032) if h else .04
        def row(pid, charge, weight, energy):
            print(run,i,pid,charge,weight,0,0,0,energy,0,0,0,0,c,e,file=f)
        row(902,-1,w,1)
        row(1,1,0,1)
        if not h and i < 2:
            row(1,1,w,.93)
'''


class EndToEnd(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        d = self.d = Path(t.name)
        self.scratch = d/"scratch"
        self.local = d/"node"
        self.bin = d/"bin"
        self.gh = d/"gh"
        self.own = self.gh/"buuinput2019"
        for p in [self.local, self.scratch, self.bin, self.gh/"bin", self.own/"neutrino"]:
            p.mkdir(parents=True)
        self.exe = self.gh/"bin/GiBUU.x"
        self.exe.write_text("#!"+sys.executable+"\n"+FAKE)
        self.exe.chmod(0o700)
        shipped = self.own/"neutrino/MINERvA_MEflux.dat"
        shipped.write_bytes(b"1"*5188)
        for i in range(237):
            (self.own/(f"p {i}.bz2" if i >= 225 else f"part{i}")).write_text(str(i))
        self.env = dict(PATH=f"{self.bin}:/usr/bin:/bin", HOME=str(d), TMPDIR=str(d),
                        CALLS=str(d/"calls"), FIELD=HELD, STATE="COMPLETED")
        (self.bin/"python3").write_text(f'#!/bin/bash\nexec "{sys.executable}" "$@"\n')
        (self.bin/"python3").chmod(0o700)
        for name, body in {
            "conda": "echo 'conda() { :; }'",
            "df": 'echo header; echo "disk 0 0 ${ROOM:-40000000}"',
            "squeue": 'echo "$QUEUE"',
            "sacct": '''case "$*" in
  *"-S "*)
    start=$(echo "$*" | awk '{for(i=1;i<NF;i++) if($i=="-S") print $(i+1)}')
    if [[ $start =~ ^now-([0-9]+)days$ ]]; then
      days=${BASH_REMATCH[1]}
    else
      when=$(date -u -d "$start" +%s) || exit 2
      days=$(( ($(date -u -d 2027-01-01 +%s) - when) / 86400 ))
    fi
    if (( days > 30 )); then echo "Too wide of a date range in query" >&2; exit 1; fi
    echo "$RECENT";;
  *"-o State") echo "$STATE";;
esac''',
            "iris": 'echo "m5425 0 0 0 ${BALANCE:-2}"',
            "lfs": 'echo "disk 0 ${SPACE:-6000000} 0"',
            "sbatch": 'echo "$0 $*" >> "$CALLS"; echo "$@" > args; echo "${ID:-42;perlmutter}"',
            "scancel": 'echo "cancel $*" >> "$CALLS"',
            "scontrol": '''echo "$*" >> "$CALLS"
if [ "$1" = release ]; then exit "${FAIL_RELEASE:-0}"; fi
if [ -n "$RACE" ]; then
    touch "$RACE/$ID"
    for i in {1..500}; do
        if [ -f "$RACE/42" ] && [ -f "$RACE/43" ]; then break; fi
        sleep .01
    done
    [ -f "$RACE/42" ] && [ -f "$RACE/43" ] || exit 4
fi
if [ -n "$SIGNAL" ]; then kill -TERM "$PPID"; fi
if [ -n "$DRIFT" ]; then echo changed > sent.sha256; fi
echo "$FIELD"''',
        }.items():
            f = self.bin/name
            f.write_text("#!/bin/bash\n"+body+"\n")
            f.chmod(0o700)
        # Adapt copies only, then regenerate all pins. No test switch in the job.
        for name in (*build.SENT, "submit_head.sh.in", "submit_tail.sh.in", "fetch_remote.sh", "connect.sh.in"):
            s = (ROOT/name).read_text()
            if name != "frozen.job":
                s = s.replace(P, str(self.scratch)).replace(GH, str(self.gh))
            if name == "job.sh":
                s = s.replace("LOCAL=/tmp", f"LOCAL={self.local}")
                s = s.replace("CONDA=/global", f"CONDA={self.bin}/conda\n# /global")
                s = s.replace("/global/homes/j/josephrb/.conda/envs/root_6_28", sys.prefix)
                s = s.replace("export HOME=/global/homes/j/josephrb", "export PW")
            if name == "hc_cards.py":
                s = s.replace("/tmp/ch", str(self.local)+"/ch")
            if name == "inputs.py":
                s = s.replace("MAX_PATH = 27", "MAX_PATH = 512")
                s = s.replace("37b56a0a0f12d33a5100cd4a3896c09b9ab745a7d57d4118bafb66aec0f4dc95",
                              build.sha(shipped.read_bytes()))
            (d/name).write_text(s)
        self.payload = build.render(d)["submit_remote.sh"]

    def shell(self, body, *args, **env):
        return subprocess.run(["/bin/bash", "-s", *args], input=body, cwd=self.d,
                              env={**self.env, **env}, capture_output=True, timeout=25)

    def submit(self, **env):
        return self.shell(self.payload, "submit", **env)

    def calls(self):
        p = self.d/"calls"
        return p.read_text() if p.exists() else ""

    def start(self):
        r = self.submit()
        self.assertEqual(r.returncode, 0, (r.stdout, r.stderr))
        self.pw, = self.scratch.glob("gibuuch-*")
        args = (self.pw/"args").read_text().split()
        for flag in ("--hold", "--exclusive", "--mem=0", "--no-requeue", "cpu", "debug"):
            self.assertIn(flag, args)
        self.assertIn("release 42", self.calls())
        self.pin = args[-1]

    def job(self, fault="", **env):
        r = self.shell((self.pw/"job.sh").read_bytes(), str(self.pw), self.pin, FAULT=fault, **env)
        (self.pw/"logs/job-42.out").write_bytes(r.stdout)
        (self.pw/"logs/job-42.err").write_bytes(r.stderr)
        self.assertFalse(list(self.local.iterdir()))
        return r

    def fetch(self, state="COMPLETED"):
        return self.shell((self.d/"fetch_remote.sh").read_bytes(), "fetch", self.pw.name, STATE=state)

    def test_full(self):
        self.start()
        for name in build.SENT:
            self.assertEqual((self.pw/name).read_bytes(), (self.d/name).read_bytes())
        self.assertNotEqual(self.submit().returncode, 0)
        self.assertEqual(self.calls().count("/sbatch"), 1)
        r = self.job()
        self.assertEqual(r.returncode, 0, (r.stdout[-700:], r.stderr[-500:]))
        self.assertEqual(r.stdout.count(b"--- frozen.job"), 5)
        result = json.loads((self.pw/"pilot.json").read_text())
        self.assertEqual(result["selected_step_GeV"], .1)
        self.assertTrue(result["T6_to_director"])
        self.assertTrue(all(x["pass_T1_T5"] for x in result["grids"].values()))
        self.assertFalse(result["production_weights_applied"])
        self.assertNotEqual(self.fetch("RUNNING").returncode, 0)
        r = self.fetch()
        self.assertEqual(r.returncode, 0, (r.stdout[-300:], r.stderr))
        self.assertIn(b"== FILE pilot.json", r.stdout)
        (self.pw/"gen/3001/FinalEvents.dat").write_text("changed")
        self.assertNotEqual(self.fetch().returncode, 0)

    def test_notices(self):
        self.start()
        r = self.job("notices")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads((self.pw/"pilot.json").read_text())
        self.assertEqual(out["selected_step_GeV"], .5)
        self.assertTrue(out["probe"]["ok"])
        self.assertEqual(out["probe"]["log_findings"][-1],
                         dict(file="gen/3000/gibuu.log", line_number=4, line="STOP: example"))
        for grid in out["grids"].values():
            for target in ("C", "H"):
                t = grid[target]
                log = t["T1"]
                self.assertEqual(log["ok"], t["task"] != 3101)
                self.assertEqual(log["log_findings"][1], dict(file=f"gen/{t['task']}/gibuu.log",
                                                            line_number=3, line="stop: example"))

    def test_accounting_window(self):
        for start in (b"2021-01-01", b"now-31days"):
            bad = self.payload.replace(b"now-14days", start)
            r = self.shell(bad, "submit")
            self.assertEqual(r.returncode, 2)
            self.assertIn(b"Too wide of a date range", r.stderr)
            self.assertFalse(self.calls())
        self.start()

    def test_login_stops(self):
        for env in [dict(QUEUE="7 gibuuch RUNNING"), dict(QUEUE="7 gibuuch PENDING"),
                    dict(RECENT="7|cov2dtest|RUNNING|0"), dict(RECENT="7|gibuuch|RUNNING|0"),
                    dict(RECENT="7|gibuuch|CANCELLED|1"), dict(RECENT="7|gibuuch|COMPLETED|1"),
                    dict(RECENT="7|gibuuch|CANCELLED|bad"), dict(BALANCE="0.99"),
                    dict(SPACE="5242879"), dict(SBATCH_ACCOUNT="wrong"), dict(SLURM_JOB_ID="8")]:
            self.assertEqual(self.submit(**env).returncode, 2, env)
        self.exe.chmod(0o600)
        self.assertIn(b"STOP CVMFS", self.submit().stdout)
        self.exe.chmod(0o700)
        more = self.own/"extra"
        more.touch()
        self.assertIn(b"file count 239", self.submit().stdout)
        more.unlink()
        (self.own/"part1").unlink()
        self.assertIn(b"file count 237", self.submit().stdout)
        (self.own/"part1").touch()
        prior = self.scratch/"gibuuch-20261231T235959Z"
        prior.mkdir()
        (prior/"job.jobid").write_text("17")
        (self.scratch/".gibuuch-registered").mkdir()
        self.assertIn(b"already reserved", self.submit().stdout)
        self.assertFalse(self.calls())

    def test_held_cancellation_then_corrected_submit(self):
        r = self.submit(FIELD=HELD.replace("m5425", "wrong"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("cancel 42", self.calls())
        self.assertFalse((self.scratch/".gibuuch-registered").exists())
        prior, = self.scratch.glob("gibuuch-*")
        self.assertTrue((prior/"job.jobid").exists())
        prior.rename(self.scratch/"gibuuch-20261231T235959Z")
        r = self.submit(RECENT="42|gibuuch|CANCELLED by 5|0", ID="43",
                        FIELD=HELD.replace("Id=42", "Id=43"))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("release 43", self.calls())

    def test_simultaneous_holds(self):
        # Distinct UTC scratch names and both held before either can reserve.
        def launch(job):
            body = self.payload.replace(b"$(date -u +%Y%m%dT%H%M%SZ)",
                                        f"20270101T0000{job}Z".encode())
            return self.shell(body, "submit", ID=str(job), RACE=str(self.d),
                              FIELD=HELD.replace("Id=42", f"Id={job}"))
        with ThreadPoolExecutor(2) as pool:
            a, b = pool.map(launch, [42, 43])
        self.assertEqual(sorted([a.returncode, b.returncode]), [0, 2])
        winner, loser = (42, 43) if not a.returncode else (43, 42)
        calls = self.calls()
        self.assertEqual(calls.count("/sbatch"), 2)
        self.assertEqual(calls.count("release "), 1)
        self.assertIn(f"release {winner}", calls)
        self.assertIn(f"cancel {loser}", calls)
        self.assertTrue((self.scratch/".gibuuch-registered/path").read_text().strip().endswith(f"{winner}Z"))

    def test_held(self):
        for old, new in (("m5425", "other"), ("00:30:00", "00:40:00"), ("NumNodes=1", "NumNodes=2"),
                         ("debug", "shared"), ("JobHeldUser", "Resources"), ("PENDING", "RUNNING"),
                         ("gibuuch", "different"), ("Priority=0", "Priority=1"), ("JobId=42", "JobId=21"),
                         ("Account=m5425", "Account=m5425 Account=other")):
            field = HELD.replace(old, new)
            r = self.submit(FIELD=field)
            self.assertEqual(r.returncode, 2)
            self.assertIn(field.encode(), r.stdout)
            self.assertIn("cancel 42", self.calls())
            self.assertNotIn("release", self.calls())
            self.assertFalse((self.scratch/".gibuuch-registered").exists())
            self.reset_scheduler()
        for env in [dict(ID="malformed"), dict(SIGNAL="1"), dict(DRIFT="1"), dict(FAIL_RELEASE="1")]:
            r = self.submit(**env)
            self.assertEqual(r.returncode, 2, env)
            self.assertIn("cancel -u josephrb -n gibuuch" if "ID" in env else "cancel 42", self.calls())
            self.reset_scheduler()

    def reset_scheduler(self):
        shutil.rmtree(self.scratch)
        self.scratch.mkdir()
        (self.d/"calls").unlink()

    def test_broken_payload(self):
        self.payload = self.payload.replace(b"SEED=", b"SEXD=", 1)
        self.assertIn(b"STOP digest", self.submit().stdout)
        self.assertFalse(self.calls())

    def test_invalid_input(self):
        self.start()
        for name, err in (("room", b"node room"), ("ship", b"startup flux pin"),
                          ("packed", b".bz2"), ("missing", b"237 files"),
                          ("pin", b"sent files"), ("source", b"sent files"), ("link", b"link or invalid")):
            f = self.own/"neutrino/MINERvA_MEflux.dat"
            if name == "ship":
                f.write_bytes(b"2"*5188)
            if name == "packed":
                (self.own/"p 225.bz2").rename(self.own/"p 225")
            if name == "missing":
                (self.own/"part0").unlink()
            if name == "source":
                (self.pw/"flux_phi_t.json").write_text("0 20 20")
            if name == "pin":
                self.pin = "a"*64
            if name == "link":
                (self.own/"part0").unlink()
                (self.own/"part0").symlink_to(f)
            r = self.job(ROOM="1" if name == "room" else "40000000")
            self.assertEqual(r.returncode, 2, name)
            self.assertIn(err, r.stdout)
            self.assertFalse(list((self.pw/"gen").iterdir()))
            if name == "packed":
                (self.own/"p 225").rename(self.own/"p 225.bz2")
            if name == "missing":
                (self.own/"part0").touch()
            f.write_bytes(b"1"*5188)
            self.reset_scheduler()
            self.start()

    def test_outcomes(self):
        for fault, step, fail in [("fine", .5, 1), ("coarse", .1, 1), ("missing", .5, 1),
                                  ("exit", .5, 1), ("runs", None, 4), ("above", None, 3),
                                  ("draft", None, 2), ("bad ratio", None, 5), ("ratio endpoints", .1, 0)]:
            self.start()
            r = self.job(fault)
            self.assertEqual(r.returncode, 4 if step is None else 0, (fault, r.stderr[-400:]))
            out = json.loads((self.pw/"pilot.json").read_text())
            self.assertEqual(out["selected_step_GeV"], step, fault)
            g = out["grids"]["0.5" if fault == "coarse" else "0.1"]
            if fail in (1, 2, 3, 4):
                self.assertFalse(g["H" if fault=="missing" else "C"][f"T{fail}"]["ok"])
            if fail == 5 or fault == "draft":
                self.assertFalse(g["ratio_ok"])
            if fault == "draft":
                self.assertFalse(g["C"]["T4"]["ok"])
            if fault == "fine":
                self.assertEqual(self.fetch().returncode, 0)
            if fault == "ratio endpoints":
                self.assertTrue(all(p["ratio_ok"] for p in out["grids"].values()))
            self.reset_scheduler()

    def test_infrastructure(self):
        for fault, reason in [("probe", "startup"), ("sent", "sent files"),
                              ("changed", "inputs changed"), ("flux", "card or flux changed")]:
            self.start()
            r = self.job(fault)
            self.assertEqual(r.returncode, 2, fault)
            self.assertIn(("STOP "+reason).encode(), r.stdout)
            if fault == "probe":
                self.assertFalse((self.pw/"gen/3001/gibuu.log").exists())
                result = json.loads((self.pw/"pilot.json").read_text())
                self.assertFalse(result["probe"]["ok"])
                self.assertEqual(result["grids"], {})
            else:
                self.assertFalse((self.pw/"pilot.json").exists())
            self.reset_scheduler()


if __name__ == "__main__":
    os.chdir(ROOT)
    unittest.main(verbosity=2)
