"""Tests with invented events. They run the real sent script on a stand-in for /pscratch and /cvmfs; no connection. Needs numpy.

    python3 -B test_negative_weights.py            the tests
    python3 -B test_negative_weights.py --size DIR [EVENTS]  one run with files of the real size below DIR: time and memory
"""
import functools
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zlib

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import build                                                            # noqa: E402
import test_connector                                                   # noqa: E402

END = build.END
PUT = re.compile(rf"^put (\S+) ([0-9a-f]{{64}}) <<'{END}'\n(.*?)^{END}\n", re.M | re.S)
SEEDS = (202611011, 202611012, 202611013, 202611014, 202611015)
MIXED = (1.5*.93956536+.938272013)/2.5
EDGES = ([0, .07, .15, .25, .33, .4, .47, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5], [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60],
         [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100])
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
        pions, seen = 0, 0.
        for pid, ch, m in ((1, 1, .93827), (1, 0, .9396), (101, 1, .138), (101, -1, .138), (101, 0, .138), (1, 1, .93827)):
            if r.random() < .8:
                q = r.uniform(0, .6, 3)
                rows.append([1, i+1, pid, ch, w, 1, 2, 3, np.sqrt(m*m+q@q), *q, 2001001, channel, enu])
                pions += pid == 101 and ch != 0
                e = float("%.6E" % rows[-1][8])
                seen += {(1, 1): e-.93827, (1, 0): 0, (101, 0): e}.get((pid, ch), e-.13957)
        if w < 0:
            neg.append((mu, pions, seen))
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
                           FIRST_FILE=dict(events=len(first), sum=float(np.sum([float("%.6E" % m[4]) for m, *_ in first]))))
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


    def own(self):
        """The negative events' cells in the nine variants, from the invented events alone: {variant: {cell: [x, v, n]}}."""
        ev = [e for name in self.order for e in dict(self.neg)[name]]
        m = np.array([[float("%.6E" % x) for x in e[0]] for e in ev])
        weight, emu, p, enu, seen = m[:, 4], m[:, 8], m[:, 9:12], m[:, 14], np.array([e[2] for e in ev])
        flux = np.loadtxt(self.at(next(x for x in self.names if x.endswith("MEflux.dat"))))
        with np.load(self.at(next(x for x in self.names if x.endswith("phi_t.npz")))) as z:
            phi, total = z["phi_t_density"], float(z["Phi_t"])
        weight = weight*phi[(enu/.5).astype(int)]/total/(flux[(enu/.05).astype(int), 1]/(.05*flux[:, 1].sum()))/80*1e-38
        q3 = np.sqrt(p[:, 0]**2+p[:, 1]**2+(enu-p[:, 2])**2)
        pools = [np.load(self.at(next(x for x in self.names if f"pool_b{b}" in x))) for b in range(6)]
        out = {}
        for name, seed, mass in [("gen", None, 0), ("wonly", None, MIXED), ("axisonly", SEEDS[0], 0), ("ana_mn", SEEDS[0], .93956536),
                                 *((f"ana_s{s}", s, MIXED) for s in SEEDS)]:
            q = p.copy()
            if seed:                                                    # turn the z axis onto a direction drawn from the pool
                u = np.random.default_rng(np.random.SeedSequence([seed, zlib.crc32(b"gibuu_C12_negative:main")])).random(len(ev))
                for i, e in enumerate(enu):
                    pool = pools[int(np.searchsorted([3, 5, 8, 15, 30], e, "right"))]
                    c = np.cumsum(pool[:, 3])
                    nx, ny, nz = pool[np.count_nonzero(c/c[-1] <= u[i]), :3]
                    k = np.array([[0, 0, nx], [0, 0, ny], [-nx, -ny, 0]])
                    q[i] = (np.eye(3)+k+k@k/(1+nz))@p[i]
            pt, pz = np.hypot(q[:, 0], q[:, 1]), q[:, 2]
            cos = pz/(np.sqrt((q**2).sum(1)) if mass else np.sqrt(emu**2-.105658**2))
            M = mass or .939565
            w2 = M*M+2*(enu-emu)*M-2*enu*emu*(1-np.minimum(cos, 1))
            ok = (pt <= 4.5) & (pz >= 1.5) & (pz <= 60) & (np.arctan2(pt, pz) < np.deg2rad(20)) & ((w2 >= 0) | (mass == 0))
            cells = out[name] = {}
            for row, wt in zip(np.column_stack([pt, pz, seen, q3, np.sqrt(np.maximum(w2, 0))])[ok], weight[ok]):
                k = [int(np.searchsorted(e, x, "right"))-1 for e, x in zip(EDGES, row)]
                if all(0 <= a < len(e)-1 for a, e in zip(k, EDGES)):
                    v = np.prod([e[a+1]-e[a] for a, e in zip(k, EDGES)])
                    c = cells.setdefault(int(np.ravel_multi_index(k, [len(e)-1 for e in EDGES])), [0, 0, 0])
                    c[0] += wt/v
                    c[1] += (wt/v)**2
                    c[2] += 1
        return out

    def differing(self, d):
        """The variants in which the step's negative part isn't the own calculation's."""
        bad = []
        for name, cells in self.own().items():
            g, k = d["negative"][name], sorted(cells)
            if g["cell"] != k or g["events"] != [cells[c][2] for c in k] or not all(
                    np.allclose(g[key], [cells[c][i] for c in k], rtol=1e-9, atol=0) for i, key in enumerate(("xsec", "sumw2"))):
                bad.append(name)
        return bad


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
        self.assertEqual((d["faults"], d["as_now"], d["as_without_direction"]), ([], w.as_now, []))
        self.assertEqual(len(d["negative"]), 9)
        self.assertEqual(d["hydrogen"], dict(files=80, muon_rows=2400, weight_zero=0, weight_negative=0))
        # the printed entries are the invented negative events, in the order of the files
        want = [(i, m, k) for i, name in enumerate(w.order) for m, k, _ in dict(w.neg)[name]]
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
        # every cell of the nine variants, by an own calculation from the invented events
        self.assertEqual(w.differing(d), [])
        self.assertGreater(len(d["negative"]["gen"]["cell"]), 50)
        self.assertEqual(sorted(d["sum_check"]), ["gen", "gen at 135", "wonly"])

    def test_random_directions(self):
        """The negative events have their own random numbers; today's numbers or no direction at all give other cells."""
        w, seven = world(), {f"ana_s{s}" for s in SEEDS} | {"axisonly", "ana_mn"}
        nw = "negative_weights.py"
        _, d = self.go(0, (nw, 'NEGATIVE = "gibuu_C12_negative"', 'NEGATIVE = "gibuu_C12"'))
        self.assertEqual(set(w.differing(d)), seven)
        _, d = self.go(0, (nw, 'made("<", var, pools, NEGATIVE)', 'made("<", var if var.seed is None else gen, pools, NEGATIVE)'))
        self.assertEqual(set(w.differing(d)), seven)
        self.assertEqual(d["as_without_direction"], ["axisonly"])

    def test_planted_changes_are_faults(self):
        nw = "negative_weights.py"
        record = world().record
        cases = [(("AS-NOW.json", world().as_now["ana_mn"][0], "0"*64), "ana_mn: not today's file"),
                 ((nw, '"MASS_PI", 0.135)', '"MASS_PI", 0.13957)'), "135 MeV: not today's product"),
                 ((nw, f"'positive': {record['ON_RECORD']['positive']}", "'positive': 1"), "other numbers of events"),
                 ((nw, f"'hydrogen': {record['ON_RECORD']['hydrogen']}", "'hydrogen': 1"), "hydrogen: other numbers"),
                 ((nw, f"'events': {record['FIRST_FILE']['events']}", "'events': 999"), "task1: other events"),
                 ((nw, 'else "< at 135", gen)', 'else "> at 135", gen)'), "135 MeV, negative: a cell with the wrong sign"),
                 ((nw, 'made("!= at 135", gen)', 'made("> at 135", gen)'), "135 MeV: all events aren't the sum"),
                 ((nw, 'self.kept["< at 135"].append((rec, entries["<"](g5, d), ref))',
                   'self.kept["< at 135"].append((rec, {k: v[:-1] if np.ndim(v) else v for k, v in entries["<"](g5, d).items()}, ref))'),
                  "135 MeV, negative: other events than at 139.57 MeV"),
                 ((nw, 'self.kept["!="].append((rec, entries', 'self.kept["!="].insert(0, (rec, entries'), "carbon: not all 80 files"),
                 ((nw, '"--out", f"{folder}/out"', '"--out", folder'), "no record"),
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
                        self.assertIn(name, d["faults"][0])             # the first fault is the cause
                        self.assertEqual(d["hydrogen"], dict(files=80, muon_rows=2400, weight_zero=0, weight_negative=0))
                        parts = {"at_135", "entries", "events", "negative", "sum_check"}
                        self.assertEqual(parts & set(d), parts if "pool" in name else set())
                        if "pool" in name:                              # what needs no direction is there all the same
                            self.assertEqual((sorted(d["negative"]), sorted(d["at_135"])), (["gen", "wonly"], ["as_now", "negative"]))
                        p.unlink()
                        p.write_bytes(raw)
            finally:
                p.write_bytes(raw)

    def test_reference_and_rows(self):
        """Another reference takes nothing else with it; rows that the readers would take silently are faults."""
        w = world()
        def reference(raw):
            f = io.BytesIO()
            np.savez(f, xsec_flat=np.ones(65856), sumw2_flat=np.ones(65856), meta_json=np.asarray("{}"))
            return f.getvalue()
        def second(raw):                                                # a second muon row in the last event
            row = next(x for x in reversed(raw.decode().splitlines()) if int(x[14:21]) == 902)
            return raw+row.encode()+b"\n"
        def nan(raw):
            x = raw.decode().splitlines()
            k = next(i for i, row in enumerate(x) if row[14:21].strip() == "902")
            x[k] = x[k][:25]+"%14s" % "NaN"+x[k][39:]
            return ("\n".join(x)+"\n").encode()
        def field(pid, column, value, charge=None, sign="-"):            # one number in a row; sign "-" is an event of negative weight
            def change(raw):
                x = raw.decode().splitlines()
                k = next(i for i, r in enumerate(x) if r[14:21].strip() == pid and r.split()[3] == (charge or r.split()[3])
                         and (r.split()[4][0] == "-") == (sign == "-") and (sign != "0" or float(r.split()[4]) == 0))
                old = list(re.finditer(r"\S+", x[k]))[column]
                x[k] = x[k][:old.start()]+value.rjust(old.end()-old.start())+x[k][old.end():]
                return ("\n".join(x)+"\n").encode()
            return change
        carbon, one = "work_gibuu_arr/task7/FinalEvents.dat", "carbon: 0 muon rows too many in an event, 1 numbers"
        some = [field("902", 14, "nan")]                                # no direction can be drawn without the neutrino's energy
        for name, change, text in ((carbon, field("101", 8, "inf"), one), (carbon, field("1", 8, "nan", "1"), one), (carbon, field("101", 4, "-inf"), one),
                                   (carbon, some[0], one), (build.AT_135, reference, "135 MeV: not today's product"), (build.AT_139, reference, "B0 failed"),
                                   ("work_gibuu_arr/task7/FinalEvents.dat", second, "carbon: 1 muon rows too many"),
                                   ("work_gibuu_arr/task7/FinalEvents.dat", nan, "carbon: 0 muon rows too many in an event, 1 numbers"),
                                   ("/mp3c/prod/", second, "hydrogen: 1 muon rows too many"),
                                   ("/mp3c/prod/", nan, "hydrogen: 0 muon rows too many in an event, 1 numbers")):
            p = w.at(next(x for x in w.names if name in x))
            raw = p.read_bytes()
            try:
                p.unlink()
                p.write_bytes(change(raw))
                with self.subTest(name, text=text):
                    _, d = self.go(3)
                    self.assertTrue(any(text in x for x in d["faults"]), d["faults"])
                    self.assertEqual((len(d["negative"]), len(d["at_135"]), "entries" in d, "hydrogen" in d), (2 if change in some else 9, 2, True, True))
                    if change is reference:
                        self.assertEqual(w.differing(d), [])
            finally:
                p.unlink()
                p.write_bytes(raw)

        # numbers that nobody uses may be anything: a neutron's energy, the struck nucleon's, a hadron's momentum and place
        p = w.at(next(x for x in w.names if carbon in x))
        raw = p.read_bytes()
        try:
            p.unlink()
            p.write_bytes(functools.reduce(lambda x, f: f(x), (field("1", 8, "nan", "0"), field("1", 8, "nan", "1", "0"), field("101", 9, "inf"),
                                                               field("101", 5, "nan"), field("101", 14, "nan")), raw))
            _, d = self.go(0)
            self.assertEqual(w.differing(d), [])
        finally:
            p.unlink()
            p.write_bytes(raw)

    def test_folder_that_stays(self):
        w = world()
        r, d = w.run(w.script().replace("#!/bin/bash\n", "#!/bin/bash\nrm() { return 1; }\n", 1))
        self.assertEqual((r.returncode, d["faults"]), (3, []))
        self.assertIn("FAULT: the folder", r.stdout)
        self.assertTrue(r.stdout.endswith("\nread rc=3\n"))
        for p in (w.root/"tmp").iterdir():
            shutil.rmtree(p)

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
