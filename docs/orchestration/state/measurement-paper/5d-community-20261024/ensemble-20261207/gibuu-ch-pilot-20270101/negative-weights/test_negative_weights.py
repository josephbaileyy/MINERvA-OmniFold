"""Tests with invented events. They run the real sent script on a stand-in for /pscratch and /cvmfs; no connection. Needs numpy.

    python3 -B test_negative_weights.py            the tests
    python3 -B test_negative_weights.py --size DIR [EVENTS]  one run with files of the real size below DIR: time and memory
"""
import functools
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import build                                                            # noqa: E402
import test_connector                                                   # noqa: E402

END = build.END
PUT = re.compile(rf"^put (\S+) ([0-9a-f]{{64}}) <<'{END}'\n(.*?)^{END}\n", re.M | re.S)
DECEMBER = r'''
import sys
from unittest import mock
sys.dont_write_bytecode = True
pw, genie, mass = sys.argv[1:]
root = sys.modules["ROOT"] = mock.MagicMock(name="ROOT")
root.gROOT.GetVersion.return_value = "stub"
sys.path[:0] = [pw, pw + "/code/nd-unfolding"]
import rebuild139 as W
import fd_gencmp_rebuild as R
R.install_memroot = lambda *a: []
redirect = W.redirect
def there(gfr, *a):
    redirect(gfr, *a)
    gfr.DEFAULTS["genie_dir"] = genie
W.redirect = there
entries = R.gibuu_entries
def at_mass(g5, d):
    g5.gib3d.MASS_PI = float(mass)
    return entries(g5, d)
R.gibuu_entries = at_mass
R.Run.b0 = lambda self, *a: {"pass": True}
sys.exit(W.main(pw, nproc=4, samples="gibuu_C12"))
'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def events(seed, n, hydrogen=False, negative=.1):
    """One muon in every event, hadrons with its weight, a struck nucleon of weight 0; some events with a negative weight."""
    r = np.random.default_rng(seed)
    rows, neg = [], []
    for i in range(n):
        enu = r.uniform(2, 19)
        p = r.uniform(.5, .9*enu)
        th, ph = r.uniform(0, .5), r.uniform(0, 2*np.pi)
        w, channel = r.uniform(1e-5, 3e-4), 2
        if not hydrogen and r.random() < negative:
            w, channel = -w, 33
        mu = [1, i+1, 902, -1, w, 0, 0, 0, np.hypot(p, .105658), p*np.sin(th)*np.cos(ph), p*np.sin(th)*np.sin(ph), p*np.cos(th), 0,
              channel, enu]
        rows.append(mu)
        rows.append([1, i+1, 1, 1, 0, 0, 0, 0, .93, 0, 0, 0, 0, channel, enu])
        pions = 0
        for pid, ch, m in ((1, 1, .93827), (1, 0, .9396), (101, 1, .138), (101, -1, .138), (101, 0, .138), (1, 1, .93827)):
            if r.random() < .8:
                q = r.uniform(0, .6, 3)
                rows.append([1, i+1, pid, ch, w, 1, 2, 3, np.sqrt(m*m+q@q), *q, 2001001, channel, enu])
                pions += pid == 101 and ch != 0
        if w < 0:
            neg.append((mu, pions))
    text = "# header\n" + "".join("%7d%7d%7d%3d " % tuple(x[:4]) + "".join("%14.6E" % v for v in x[4:12]) + "%12d%4d%14.6E\n" % tuple(x[12:])
                                  for x in rows)
    return text, neg


class World:
    """The stand-in files, and the sent script with its places, sums and numbers on record."""

    def __init__(self, root, n=30, same=False, pools=(50,)*6):
        self.root, self.neg = Path(root), []
        self.sent = {a: c for a, b, c in PUT.findall((HERE/"read_remote.sh").read_text())}
        self.real = (HERE/"read_remote.sh").read_text()
        self.names = [x.split("  ", 1)[1] for x in self.sent["INPUTS.sha256"].splitlines()]
        r, total = np.random.default_rng(7), 0
        for i, name in enumerate(x for x in self.names if not x.startswith("@PW@")):
            p = self.at(name)
            p.parent.mkdir(parents=True, exist_ok=True)
            if name.endswith("FinalEvents.dat"):
                h = "/mp3c/prod/" in name
                old = getattr(self, f"one{h}", None)
                if same and old:
                    os.link(old, p)
                else:
                    text, neg = events(i, n, h)
                    p.write_text(text)
                    setattr(self, f"one{h}", p)
                    self.last = neg
                if not h:
                    self.neg.append((name, self.last))
                    total += n
            elif "pool_b" in name:
                a, f = r.uniform(0, 3e-3, pools[int(name[-5])]), r.uniform(0, 6.28, pools[int(name[-5])])
                np.save(p, np.column_stack([np.sin(a)*np.cos(f), np.sin(a)*np.sin(f), np.cos(a), r.uniform(.5, 2, len(a))]))
            elif name.endswith(".dat"):
                e = np.arange(.025, 20, .05)
                np.savetxt(p, np.column_stack([e, np.exp(-e/5)]))
            elif name.endswith("phi_t.npz"):
                e = np.arange(0, 100.5, .5)
                np.savez(p, edges=e, phi_t_density=np.exp(-e[:-1]/6), Phi_t=float((np.exp(-e[:-1]/6)*.5).sum()))
            else:
                np.savez(p, xsec_flat=np.zeros(3))
        self.order = sorted(x for x, _ in self.neg)
        neg = sum(len(x) for _, x in self.neg)
        first = next(x for name, x in self.neg if name.endswith("/task1/FinalEvents.dat"))
        self.record = dict(ON_RECORD=dict(events=total, positive=total-neg, hydrogen=80*n),
                           FIRST_FILE=dict(events=len(first), sum=float(np.sum([float("%.6E" % m[4]) for m, _ in first]))))
        self.now = self.december("0.13957")
        self.as_now = {k: [sha(a.tobytes()) for a in v] for k, v in self.now.items()}
        self.now135 = self.december("0.135")["gen"]
        for name, gen in ((build.AT_139, self.now["gen"]), (build.AT_135, self.now135)):
            np.savez(self.at(name), xsec_flat=gen[0], sumw2_flat=gen[1], nevt_flat=gen[2], meta_json=np.asarray("{}"))

    def at(self, name):
        return self.root/name.lstrip("/")

    def files(self, pw):
        """The sent files with this world's places and sums."""
        out = {}
        for name, body in self.sent.items():
            for top in ("/pscratch/", "/cvmfs/"):
                body = body.replace(top, f"{self.root}{top}")
            out[name] = body
        for key, value in self.record.items():
            out["negative_weights.py"], n = re.subn(rf"^{key} = dict\(.*?\)", f"{key} = {value!r}", out["negative_weights.py"], flags=re.M)
            assert n == 1
        out["AS-NOW.json"] = json.dumps(getattr(self, "as_now", {}))+"\n"
        rows = []
        for name in self.names:
            raw = self.at(name).read_bytes() if not name.startswith("@PW@/") else out[name[5:]].encode()
            rows.append(f"{sha(raw)}  {self.root if not name.startswith('@') else ''}{name}\n")
        out["INPUTS.sha256"] = "".join(rows)
        return out

    def december(self, mass):
        """Today's files by the program of 22 December itself, without this package's own file."""
        pw = self.root/f"december-{mass}"
        files = self.files(pw)
        del files["negative_weights.py"]
        files["INPUTS-139.sha256"] = files["INPUTS.sha256"]
        for name, body in files.items():
            (pw/name).parent.mkdir(parents=True, exist_ok=True)
            (pw/name).write_text(body)
        r = subprocess.run([sys.executable, "-s", "-E", "-B", "-c", DECEMBER, str(pw), str(self.at(build.ORIGINAL).parent), mass],
                           capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stdout[-2000:]+r.stderr[-3000:]
        now = {}
        for p in (pw/"out").glob("gibuu_C12_*.npz"):
            with np.load(p) as z:
                now[p.stem[10:]] = tuple(z[k] for k in ("xsec_flat", "sumw2_flat", "nevt_flat"))
        return now

    def script(self, edit=None, files=None):
        files = files or self.files(None)
        if edit:
            name, old, new = edit
            assert files[name].count(old) >= 1, old
            files[name] = files[name].replace(old, new)
            if f"@PW@/{name}" in files["INPUTS.sha256"]:
                files["INPUTS.sha256"] = re.sub(rf"^[0-9a-f]{{64}}(  @PW@/{re.escape(name)})$", sha(files[name].encode())+r"\1",
                                                files["INPUTS.sha256"], flags=re.M)
        s = PUT.sub(lambda m: f"put {m[1]} {sha(files[m[1]].encode())} <<'{END}'\n{files[m[1]]}{END}\n", self.real)
        for key, value in (("PY", sys.executable), ("TMP", self.root/"tmp")):
            s, n = re.subn(f"^{key}=.*$", lambda m: f"{key}={value}", s, flags=re.M)
            assert n == 1
        (self.root/"tmp").mkdir(exist_ok=True)
        return s

    def run(self, script, args=("read",)):
        r = subprocess.run(["bash", "-s", *args], input=script, capture_output=True, text=True, timeout=1700, cwd=self.root)
        d = None
        if "BEGIN NEGATIVE-WEIGHTS\n" in r.stdout:
            d = json.loads(r.stdout.split("BEGIN NEGATIVE-WEIGHTS\n")[1].split("\nEND NEGATIVE-WEIGHTS\n")[0])
        return r, d


@functools.lru_cache(None)
def world():
    d = tempfile.mkdtemp()
    unittest.addModuleCleanup(shutil.rmtree, d)
    return World(d)


class Reading(unittest.TestCase):
    def go(self, rc, edit=None, files=None, script=None):
        w = world()
        r, d = w.run(script or w.script(edit, files))
        self.assertEqual(r.returncode, rc, r.stdout[-1500:]+r.stderr[-3000:])
        self.assertEqual(list((w.root/"tmp").iterdir()), [], "its folder is still there")
        return r, d

    def test_good(self):
        w = world()
        script = w.script()
        paths = [w.at(x) for x in w.names if not x.startswith("@")]
        for p in paths:
            os.utime(p, (1_000_000_000, 1_100_000_000))                 # an ordinary read would move this access time
        before = [(p.stat().st_atime_ns, p.stat().st_mtime_ns, p.stat().st_ctime_ns) for p in paths]
        everything = {str(p) for p in w.root.rglob("*")}
        r, d = self.go(0, script=script)
        self.assertEqual([(p.stat().st_atime_ns, p.stat().st_mtime_ns, p.stat().st_ctime_ns) for p in paths], before)
        self.assertEqual({str(p) for p in w.root.rglob("*")}-{str(w.root/"tmp")}, everything-{str(w.root/"tmp")})
        self.assertTrue(r.stdout.endswith("\nread rc=0\n"))
        self.assertEqual((d["faults"], d["as_now"]), ([], w.as_now))
        self.assertEqual(len(d["negative"]), 9)
        self.assertEqual(d["hydrogen"], dict(files=80, muon_rows=2400, weight_zero=0, weight_negative=0))
        # the printed entries are the invented negative events, in the order of the files
        want = [(i, m, k) for i, name in enumerate(w.order) for m, k in dict(w.neg)[name]]
        self.assertEqual(len(d["entries"]), len(want))
        self.assertEqual(d["entry_columns"], ["file", "px", "py", "pz", "emu", "enu", "w", "eavail", "q3", "eavail_135"])
        for got, (i, m, k) in zip(d["entries"], want):
            self.assertEqual(got[0], i)
            self.assertAlmostEqual(got[9]-got[7], k*(.13957-.135), places=12)
            np.testing.assert_allclose(got[1:7], [m[9], m[10], m[11], m[8], m[14], m[4]], rtol=1e-6)
        # at 135 MeV: today's product, and the same events in cells that can differ only in E_avail
        a, n = d["at_135"]["as_now"], d["at_135"]["negative"]
        self.assertEqual(a["cell"], np.flatnonzero(w.now135[2]).tolist())
        self.assertEqual((a["xsec"], a["sumw2"]), tuple(x[a["cell"]].tolist() for x in w.now135[:2]))
        self.assertFalse(np.array_equal(w.now135[0], w.now["gen"][0]))
        place = [np.searchsorted([0, .1, .2, .4, .8, 1.5, 3, 100], [x[k] for x in d["entries"]], "right") for k in (7, 9)]
        self.assertGreater(np.count_nonzero(place[0] != place[1]), 0)
        self.assertNotEqual(n["cell"], d["negative"]["gen"]["cell"])
        self.assertLessEqual(abs(sum(n["events"])-sum(d["negative"]["gen"]["events"])), 5)
        # the cells, by an own calculation from the printed entries: muon bins only, generator definitions
        flux = np.loadtxt(w.at(next(x for x in w.names if x.endswith("MEflux.dat"))))
        with np.load(w.at(next(x for x in w.names if x.endswith("phi_t.npz")))) as z:
            phi, edges, total = z["phi_t_density"], z["edges"], float(z["Phi_t"])
        PT = [0, .07, .15, .25, .33, .4, .47, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5]
        PZ = [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60]
        high = [[0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100]]
        width = np.multiply.outer(np.multiply.outer(np.diff(high[0]), np.diff(high[1])), np.diff(high[2])).reshape(-1)
        mine, seen = np.zeros((14, 16)), np.zeros((14, 16))
        for _, px, py, pz, _, enu, wt, *_ in d["entries"]:
            pt = np.hypot(px, py)
            if pt <= 4.5 and 1.5 <= pz <= 60 and np.arctan2(pt, pz) < np.deg2rad(20):
                own = flux[int(enu/.05), 1]/(.05*flux[:, 1].sum())
                mine[np.searchsorted(PT, pt, "right")-1, np.searchsorted(PZ, pz, "right")-1] += wt*phi[int(enu/.5)]/total/own/80*1e-38
        g = d["negative"]["gen"]
        for c, x in zip(g["cell"], g["xsec"]):
            a, b = divmod(c//294, 16)
            seen[a, b] += x*width[c % 294]*np.diff(PT)[a]*np.diff(PZ)[b]
        self.assertGreater(np.count_nonzero(mine), 30)
        np.testing.assert_allclose(seen, mine, rtol=1e-9, atol=1e-60)
        self.assertEqual(sum(g["events"]), g["counts"]["n_kept"])

    def test_planted_changes_are_faults(self):
        nw = "negative_weights.py"
        record = world().record
        cases = [(("AS-NOW.json", world().as_now["ana_mn"][0], "0"*64), "ana_mn: not today's file"),
                 ((nw, '"MASS_PI", 0.135)', '"MASS_PI", 0.13957)'), "135 MeV: not today's product"),
                 ((nw, f"'positive': {record['ON_RECORD']['positive']}", "'positive': 1"), "other numbers of events"),
                 ((nw, f"'hydrogen': {record['ON_RECORD']['hydrogen']}", "'hydrogen': 1"), "hydrogen: other numbers"),
                 ((nw, f"'events': {record['FIRST_FILE']['events']}", "'events': 999"), "task1: other events"),
                 ((nw, 'extract = switched(g5.extract_gibuu, "!=")', "extract = g5.extract_gibuu"), ""),
                 ((nw, 'self.kept["!="].append((rec, entries["!="](g5, d)', 'self.kept["!="].append((rec, ent'), "")]
        for edit, text in cases:
            with self.subTest(edit[1]):
                r, d = self.go(3, edit)
                self.assertTrue(any(text in x for x in d["faults"]), d["faults"])
                self.assertTrue(r.stdout.endswith("\nread rc=3\n"))

    def test_changed_or_missing_file(self):
        w = world()
        for name in ("/task7/FinalEvents.dat", "pool_b3.npy", "phi_t.npz"):
            files = w.files(None)
            p = w.at(next(x for x in w.names if name in x and "/mp3c/" not in x))
            raw = p.read_bytes()
            try:
                for how in ("changed", "missing"):
                    with self.subTest(name=name, how=how):
                        p.unlink()
                        if how == "changed":
                            p.write_bytes(raw[:-1]+b"1")
                        r, d = self.go(3, files=dict(files))
                        self.assertEqual(r.stdout.count("MISSING"), int(how == "missing"))
                        if how == "missing":                            # it stops before it opens anything
                            self.assertIsNone(d)
                            p.write_bytes(raw)
                            continue
                        self.assertTrue(d["faults"])
                        if "pool" in name:                              # what needs no direction is there all the same
                            self.assertEqual(sorted(d["negative"]), ["gen", "wonly"])
                        p.unlink()
                        p.write_bytes(raw)
            finally:
                p.write_bytes(raw)

    def test_condition_and_arguments(self):
        import negative_weights as nw
        self.assertRaises(SystemExit, nw.switched, nw.digests, "<")
        w = world()
        for args in ((), ("read", "x"), ("go",)):
            r, d = w.run(w.script(), args)
            self.assertEqual((r.returncode, d), (2, None))
        s = w.script()
        r, d = w.run(s.replace("One process, one file", "One process, two files", 1))
        self.assertEqual((r.returncode, r.stdout.count("STOP negative_weights.py")), (2, 1))
        self.assertEqual(list((w.root/"tmp").iterdir()), [])

    def test_sent(self):
        """The code that is sent is the repository's, and the generated files are up to date."""
        sent = {a: c for a, b, c in PUT.findall((HERE/"read_remote.sh").read_text())}
        code = [x for x in sent if x.startswith(("code/", "tree139/"))]
        self.assertEqual(len(code), 22)
        found = 0
        for name in code:
            p = build.REPO/name.split("/", 1)[1]
            if p.is_file():                                             # a small checkout doesn't have them all
                found += 1
                self.assertEqual(p.read_text(), sent[name], name)
        self.assertGreater(found, 0)
        self.assertEqual(sent["rebuild139.py"], (build.GENCMP/"rebuild139.py").read_text())
        for name, raw in build.render().items():
            self.assertEqual((HERE/name).read_bytes(), raw, name)
        own = (HERE/"read_head.sh.in").read_text()+(HERE/"read_tail.sh.in").read_text()+sent["negative_weights.py"]
        for word in ("sbatch", "scancel", "scontrol", "squeue"):
            self.assertNotIn(word, own)


class Launcher(test_connector.Connector):
    """The small test's own harness: no connection is possible in it."""
    def setUp(self):
        self.old = test_connector.HERE
        fixture = tempfile.TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        f = Path(fixture.name)
        for new, name in (("connect_negw.sh", "connect_gibuuch.sh"), ("read_remote.sh", "submit_remote.sh")):
            (f/name).write_bytes((HERE/new).read_bytes())
        (f/"fetch_remote.sh").write_text("")
        test_connector.HERE = f
        self.addCleanup(setattr, test_connector, "HERE", self.old)
        super().setUp()
        (self.d/"read_remote.sh").write_bytes((HERE/"read_remote.sh").read_bytes())
        self.s = self.d/"read_remote.sh"

    def test_guards(self):
        for args, kw in [(("read",), dict(pin="0"*64)), (("read",), dict(token="ACK-COV2D-OTHER")), (("read", "x"), dict(rc=2)),
                         (("submit",), dict(rc=2)), (("fetch", "x"), dict(rc=2)), (("read",), dict(rc=4, END_DATE="2001-01-01T00:00:00")),
                         (("read", "--check-only"), dict(rc=0))]:
            with self.subTest(args=args, **kw):
                self.run_mock(*args, **kw)
        (self.d/"stop").touch()
        self.assertIn(b"no new NERSC step", self.run_mock("read"))
        (self.d/"stop").unlink()
        self.s.write_text("changed")
        self.assertIn(b"pinned", self.run_mock("read"))

    def test_snapshot(self):
        self.run_mock("read", rc=0)
        self.assertIn("bash -s read", (self.d/"args").read_text())
        self.assertEqual((self.d/"received").read_bytes(), self.s.read_bytes())


del test_connector.Connector                                         # its own tests run from its own file

if __name__ == "__main__":
    if sys.argv[1:2] == ["--size"]:
        w = World(sys.argv[2], n=int((sys.argv+[23767])[3]), same=True, pools=[x//32 for x in (75162272, 357617280, 824090624, 245415520, 66180736, 28529792)])
        r, d = w.run(w.script())
        print(r.returncode, r.stderr[-2000:], d and {k: d[k] for k in ("seconds", "maxrss_kb", "events", "faults", "sum_check")})
        print(len(r.stdout), "bytes printed;", sum(w.at(x).stat().st_size for x in w.order), "bytes of carbon files")
    else:
        unittest.main(verbosity=2)
