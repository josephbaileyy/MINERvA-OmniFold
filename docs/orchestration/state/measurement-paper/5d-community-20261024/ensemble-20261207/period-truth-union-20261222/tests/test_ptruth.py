#!/usr/bin/env python3
"""Tests of period-truth-union-20261222 (local; no NERSC).   python3 -B tests/test_ptruth.py [-v]

The remote script runs on synthetic inputs at the real relative paths, with only the /pscratch root, the interpreter and the
pins rewritten. The fine truths are made by the real s5p_mc_truth_pred.py; the expected side files by the ensemble's own
union_histogram and by np.histogramdd, not by this package's code."""
import ast
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import types
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
REPO = PKG.parents[6]
sys.path[:0] = [str(PKG), str(REPO / "docs/orchestration/fleet-power"), str(REPO / "nd-unfolding")]
try:
    import omnifold_nn_core  # noqa: F401
except ImportError:                                  # the truth tool only needs its loader, not the estimators
    sys.modules["omnifold_nn_core"] = types.ModuleType("omnifold_nn_core")
import build_ptruth as B  # noqa: E402
import fleet_test_support as fts  # noqa: E402
import remote_ptruth as R  # noqa: E402
import s5p_mc_truth_pred as tool  # noqa: E402

TOKEN = "ACK-COV2D-T1"
EDGES = [np.array(R.OUR_PT), np.array([1.5, 4, 10, 60]), np.array([0, 0.2, 1, 5]), np.array([0, 0.5, 2, 30]), np.array([0, 1.2, 40])]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def flat_index_of_record():
    """s5e_trace.flat_index itself, compiled alone: the module imports the estimators."""
    src = (REPO / "nd-unfolding/s5e_trace.py").read_text()
    fn = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "flat_index"]
    ns = {"np": np}
    exec(compile(ast.Module(fn, []), "s5e_trace.py", "exec"), ns)
    return ns["flat_index"]


flat_index_of_record = flat_index_of_record()


def inputs(seed, n=6000, pot=1e20, denom=None):
    """An unfolding input: rows inside and outside the grid, some not truth-passing, some exactly on edges."""
    g = np.random.default_rng(seed)
    x = np.column_stack([g.uniform(0, 4.8, n), g.uniform(1, 65, n), g.uniform(-0.1, 6, n), g.uniform(0, 32, n), g.uniform(0, 42, n)])
    x[:n // 2, 0] = g.uniform(0, 0.6, n // 2)          # most rows near the cut cells
    x[:8, 0] = (0.075, 0.325, 0.475, 0.07, 0.33, 0.47, 4.5, 0.0)
    x[:8, 1:] = (5.0, 0.5, 1.0, 3.0)
    x[8:10, 3] = -9999.0
    ok = g.uniform(size=n) > 0.1
    ok[:8] = True
    w = g.uniform(0.2, 2, n)
    d = dict(MCgen=x, MCreco=x, measured=x[:5], pass_reco=ok, pass_truth=ok, w_truth=w, w_reco=w, measured_weights=w[:5],
             denom_nd=np.histogramdd(x[ok], bins=EDGES, weights=w[ok])[0] if denom is None else denom, flux=np.full(14, 3e-4 * (1 + seed / 100)),
             data_pot=pot, n_nucleons=3.2e30, nedges=5)
    d.update({f"edges_{i}": e for i, e in enumerate(EDGES)})
    return d


class World(unittest.TestCase):
    """Synthetic /pscratch, the real remote script on it, and a copy of the package pinned to it."""

    @classmethod
    def setUpClass(cls):
        cls.base = Path(fts.mkdtemp("ptruth-")).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)
        cls.world(cls.base)

    @classmethod
    def world(cls, d, change=None):
        root = d / "scratch"
        rows = [ln.split("\t") for ln in (PKG / "pins.tsv").read_text().splitlines()]
        arr = {}
        for k, (name, role, _, path) in enumerate(rows):
            if role == "npz" and path not in arr:
                arr[path] = inputs(k, pot=1e20 * (k + 1))
        pa, pb, pc, al = [r[3] for r in rows[:4]]
        arr[al]["flux"], arr[al]["data_pot"] = np.full(14, 3e-4), sum(arr[p]["data_pot"] * arr[p]["flux"][0] for p in (pa, pb, pc)) / 3e-4
        cen = arr[rows[4][3]]
        g, ok = np.random.default_rng(5), cen["pass_truth"]
        for name, role, _, path in rows:
            if role == "wt":
                arr[path] = cen["w_truth"] * (1 if name == "detector" else g.uniform(0.5, 1.5, ok.size))
                if name == "bank":
                    arr[path][20] = np.nan
                    bank = np.nan_to_num(arr[path])
            elif role == "denom_nd":
                arr[path] = cen["denom_nd"]
            elif role == "tdw":
                arr[path] = bank[ok]
            elif role == "cv":
                arr[path] = {k: cen["MCgen"][ok, i] for i, k in enumerate(("td_pt", "td_pz", "td_ea", "td_q3", "td_w"))}
        if change:
            change(arr, rows)
        dig = {}
        for path, a in arr.items():
            p = root / path
            p.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(p, **a) if isinstance(a, dict) else np.save(p, a)
            dig[path] = sha(p.read_bytes())
        ps = "/pscratch/sd/j/josephrb/"
        pin = "".join(f"{n}\t{r}\t{dig[p]}\t{p}\n" for n, r, _, p in rows)
        code = (PKG / "fetch_ptruth.sh").read_text()
        assert code.count((PKG / "pins.tsv").read_text()) == code.count(f'ROOT = "{ps}"') == 1
        code = code.replace((PKG / "pins.tsv").read_text(), pin).replace(f'ROOT = "{ps}"', f'ROOT = "{root}/"')
        code, n = re.subn(r"^PY=.*$", f"PY={sys.executable}", code, flags=re.M)
        assert n == 1
        pkg = d / "pkg"
        pkg.mkdir()
        (pkg / "pins.tsv").write_text(pin)
        (pkg / "fetch_ptruth.sh").write_text(code)
        (d / "truth").mkdir()
        rowst = []
        for x, (_, _, _, path) in zip(B.PERIODS, rows[:4]):
            t = d / "truth" / f"truth_{x}.npz"
            with redirect_stdout(io.StringIO()):
                tool.main(["--npz", str(root / path), "--expect-npz-sha256", dig[path], "--out", str(t)])
            rowst.append(f"{x}\t{sha(t.read_bytes())}\t{t.stat().st_size}\n")
        (pkg / "truths.tsv").write_text("".join(rowst))
        r = subprocess.run(["bash", "-s", "ptruth"], input=code.encode(), capture_output=True, timeout=300)
        (d / "s.out").write_bytes(r.stdout)
        cls.arr, cls.rows, cls.rc, cls.err, cls.root = arr, rows, r.returncode, r.stderr.decode(), root
        return arr, r

    def build(self, d=None, tar=None, truth=None, out=None):
        d = d or self.base
        o = out or Path(fts.mkdtemp("ptruth-o-")).resolve() / "out"
        self.addCleanup(shutil.rmtree, o.parent, True)
        buf = io.StringIO()
        with mock.patch.object(B, "HERE", d / "pkg"), mock.patch.object(B, "ROOT", f"{self.root}/"), redirect_stdout(buf):
            rc = B.main([str(tar or d / "s.out"), str(truth or d / "truth"), str(o)])
        self.assertEqual([p.name for p in o.parent.glob("*.partial-*")], [])
        self.assertEqual(o.exists(), rc in (0, 1), buf.getvalue())
        return rc, buf.getvalue(), o

    def retar(self, edit):
        """The base fetch with its members edited: edit(dict name -> bytes)."""
        with tarfile.open(self.base / "s.out", "r|") as t:
            got = {m.name: t.extractfile(m).read() for m in t}
        edit(got)
        p = Path(fts.mkdtemp("ptruth-t-")) / "s.out"
        self.addCleanup(shutil.rmtree, p.parent)
        with tarfile.open(p, "w", format=tarfile.USTAR_FORMAT) as t:
            for n, raw in got.items():
                i = tarfile.TarInfo(n)
                i.size = len(raw)
                t.addfile(i, io.BytesIO(raw))
        return p


class Pins(unittest.TestCase):
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "mk_ptruth.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_grid_is_the_ensembles(self):
        self.assertEqual((R.OUR_PT, R.UNION_PT), (B.common.OUR_PT, B.common.UNION_PT))

    def test_no_writing_command(self):
        code = (PKG / "remote_ptruth.py").read_text()
        for bad in ('"wb"', "O_WRONLY", "O_RDWR", "O_CREAT", "unlink", "rename", "mkdir", "subprocess", "os.system", "sbatch"):
            self.assertNotIn(bad, code)


class Stream(unittest.TestCase):
    def test_a_member_is_out_whole_before_the_next_starts(self):
        for n in (1, 512, 513, 100000):
            raw = io.BytesIO()
            raw.close = lambda: None
            w = io.BufferedWriter(raw, 1 << 20)
            R.add(w, "a", b"x" * n)
            self.assertEqual(len(raw.getvalue()), 512 + (n + 511) // 512 * 512)
            with tarfile.open(fileobj=io.BytesIO(raw.getvalue() + b"\0" * 1024)) as t:
                self.assertEqual(t.extractfile("a").read(), b"x" * n)


class WrongExposure(World):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(fts.mkdtemp("ptruth-")).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)

        def change(arr, rows):
            arr[rows[3][3]]["data_pot"] *= 1 + 1e-6
        cls.world(cls.base, change)

    def test_the_periods_must_add_up_to_all(self):
        rc, text, out = self.build()
        self.assertEqual((rc, out.exists()), (3, False), text)
        self.assertIn("exposures sum", text)


class RoundTrip(World):
    def test_fetch(self):
        self.assertEqual(self.rc, 0, self.err)
        self.assertEqual(self.err.count("\nOK "), 13)
        with tarfile.open(self.base / "s.out", "r|") as t:
            names = [m.name for m in t]
        self.assertEqual(names, [f"period_{p}.npz" for p in B.PERIODS] + ["truths.json", "detector.npz", "bank.npz", "lateral.npz",
                                                                          "cresp.npz", "result.json"])

    def test_the_union_truths_are_the_ensembles_own(self):
        rc, text, out = self.build()
        self.assertEqual(rc, 0, text)
        for p, (_, _, _, path) in zip(B.PERIODS, self.rows):
            a = self.arr[path]
            m = a["pass_truth"]
            with np.load(self.base / "truth" / f"truth_{p}.npz") as z:
                t = {k: z[k] for k in z.files}
            fi = flat_index_of_record(a["MCgen"][m], EDGES)
            H, ue = B.common.union_histogram(a["MCgen"][m], a["w_truth"][m], fi, t["xsec_flat"], EDGES, flat_index_of_record)
            with np.load(out / f"truth_{p}.union.npz") as z:
                self.assertEqual(sorted(z.files), sorted(["meta", "union_xsec"] + [f"union_edges_{i}" for i in range(5)]))
                np.testing.assert_allclose(z["union_xsec"], H, rtol=1e-12, atol=0)
                self.assertEqual(z["union_xsec"].dtype, np.float64)
                for i in range(5):
                    np.testing.assert_array_equal(z[f"union_edges_{i}"], ue[i])
                meta = json.loads(str(z["meta"]))
            self.assertEqual((meta["schema"], meta["definition"], meta["period"]), ("ensemble-union/1", "139", p))
            self.assertEqual(meta["product_identity_sha256"], B.common.product_identity_sha256(t, "meta_json"))
            # c = 1 here, so the density is the plain weighted histogram over flux, nucleons, exposure and volume
            h = np.histogramdd(a["MCgen"][m], bins=ue, weights=a["w_truth"][m])[0] / B.common.volume(ue)
            np.testing.assert_allclose(H, h * 1e4 / (a["flux"][0] * a["n_nucleons"] * a["data_pot"]), rtol=1e-12, atol=0)

    def test_no_value_is_printed(self):
        rc, text, _ = self.build()
        self.assertNotIn("e-39", text + self.err)
        self.assertNotIn("total", text + self.err)

    def test_access_times_stay(self):
        p = self.root / self.rows[0][3]
        os.utime(p, ns=(10**18, p.stat().st_mtime_ns))
        self.assertEqual(subprocess.run(["bash", "-s", "ptruth"], input=(self.base / "pkg/fetch_ptruth.sh").read_bytes(), capture_output=True).returncode, 0)
        self.assertEqual(p.stat().st_atime_ns, 10**18)

    def test_a_stop_after_the_periods_still_gives_the_truths(self):
        raw = (self.base / "s.out").read_bytes()
        with tarfile.open(self.base / "s.out") as t:
            at = t.getmember("bank.npz").offset
        for cut in (at, at + 700):
            p = Path(fts.mkdtemp("ptruth-c-")) / "s.out"
            self.addCleanup(shutil.rmtree, p.parent)
            p.write_bytes(raw[:cut])
            rc, text, out = self.build(tar=p)
            self.assertEqual(rc, 1, text)
            self.assertTrue((out / "truth_PC.union.npz").is_file())
            self.assertIn("not measured=['detector', 'bank', 'lateral', 'cresp']", text)

    def test_a_stop_inside_the_periods_gives_nothing(self):
        p = self.retar(lambda g: [g.pop(k) for k in ("truths.json", "result.json")])
        rc, text, out = self.build(tar=p)
        self.assertEqual((rc, out.exists()), (3, False), text)

    def edit(self, name, f, record=True):
        def go(got):
            with np.load(io.BytesIO(got[name + ".npz"])) as z:
                a = {k: z[k] for k in z.files}
            f(a)
            b = io.BytesIO()
            np.savez(b, **a)
            got[name + ".npz"] = b.getvalue()
            if record:
                for j in ("truths.json", "result.json"):
                    r = json.loads(got[j])
                    if name in r["members"]:
                        r["members"][name]["sha256"] = sha(b.getvalue())
                    got[j] = json.dumps(r).encode()
        return self.retar(go)

    def test_bad_fetches_refuse(self):
        def scale(k, f):
            def go(a):
                a[k] = a[k] * f
            return go

        def move(a):      # one row moved between the halves of a cut cell and out of the pair: the re-sum breaks
            i = tuple(np.argwhere(a["union_n"][0] > 0)[0])
            a["union_n"][(0, *i)] -= 1

        def both(a):      # weight changed on both grids alike: only the committed truth can tell
            a["fine_sumw"], a["union_sumw"] = a["fine_sumw"] * 1.002, a["union_sumw"] * 1.002

        for what, tar in (("other bytes than recorded", self.edit("period_PB", scale("flux", 1.0), record=False)),
                          ("union", self.edit("period_PB", scale("union_sumw", 1 + 1e-9))),
                          ("union n", self.edit("period_PB", move)),
                          ("flux", self.edit("period_PB", scale("flux", 1 + 1e-9))),
                          ("exposure", self.edit("period_PB", scale("data_pot", 1 + 1e-9))),
                          ("rows", self.edit("period_PA", lambda a: a.update(fine_n=a["fine_n"] * 2, union_n=a["union_n"] * 2)))):
            with self.subTest(what):
                rc, text, out = self.build(tar=tar)
                self.assertEqual((rc, out.exists()), (3, False), text)
        # completeness divides the weight out again, so this one passes the value control and must show as c
        rc, text, _ = self.build(tar=self.edit("period_PB", both))
        self.assertEqual(rc, 1, text)
        self.assertIn("over=['period_PB']", text)

    def test_wrong_truths_refuse(self):
        t = Path(fts.mkdtemp("ptruth-w-")) / "truth"
        self.addCleanup(shutil.rmtree, t.parent)
        shutil.copytree(self.base / "truth", t)
        shutil.copy(t / "truth_PA.npz", t / "truth_PB.npz")
        self.assertEqual(self.build(truth=t)[0], 3)
        shutil.copy(self.base / "truth/truth_PB.npz", t)
        with open(t / "truth_PB.npz", "ab") as fh:     # the same arrays, other bytes
            fh.write(b"x")
        rc, text, _ = self.build(truth=t)
        self.assertEqual(rc, 3)
        self.assertIn("not the committed file", text)
        shutil.copy(t / "truth_PA.npz", t / "truth_PB.npz")
        d = t.parent / "w"                             # pinned as such, but made from another period's input
        shutil.copytree(self.base / "pkg", d / "pkg")
        rows = (d / "pkg/truths.tsv").read_text().splitlines()
        rows[1] = "PB\t" + rows[0].split("\t", 1)[1]
        (d / "pkg/truths.tsv").write_text("\n".join(rows) + "\n")
        rc, text, _ = self.build(d=d, tar=self.base / "s.out", truth=t)
        self.assertEqual(rc, 3)
        self.assertIn("not this npz's", text)

    def test_any_other_failure_is_a_stop_that_leaves_nothing(self):
        t = Path(fts.mkdtemp("ptruth-x-")) / "truth"
        self.addCleanup(shutil.rmtree, t.parent)
        shutil.copytree(self.base / "truth", t)
        (t / "truth_PC.npz").unlink()
        self.assertEqual(self.build(truth=t)[0], 3)                                # a missing fine truth
        self.assertEqual(self.build(tar=self.base / "none.out")[0], 3)              # no tar
        self.assertEqual(self.build(tar=self.edit("period_PC", lambda a: a.pop("flux")))[0], 3)      # a missing key
        self.assertEqual(self.build(tar=self.retar(lambda g: g.update({"truths.json": b"{"})))[0], 3)

    def test_a_control_that_fails_after_writing_leaves_nothing(self):
        for name, bad in (("check_union", lambda *a: {"pass": False, "max_rel": 1.0}), ("write_json_atomic", mock.Mock(side_effect=OSError("full")))):
            with mock.patch.object(B.common, name, bad):
                self.assertEqual(self.build()[0], 3, name)

    def test_an_existing_output_is_not_touched(self):
        o = Path(fts.mkdtemp("ptruth-e-")).resolve() / "out"
        self.addCleanup(shutil.rmtree, o.parent)
        o.mkdir()
        (o / "keep").write_text("x")
        with redirect_stdout(io.StringIO()), mock.patch.object(B, "HERE", self.base / "pkg"), mock.patch.object(B, "ROOT", f"{self.root}/"):
            with mock.patch.object(B, "build") as work:
                self.assertEqual(B.main([str(self.base / "s.out"), str(self.base / "truth"), str(o)]), 3)
            work.assert_not_called()                                                 # stopped before any work
            self.assertEqual(B.main([]), 2)
        self.assertEqual([p.name for p in o.parent.rglob("*")], ["out", "keep"])

    def test_the_limit_and_a_missing_denominator(self):
        n = np.array([1.0, 2.0, 0.0])
        for d, ok in (([1.0009, 2, 0], True), ([1.0011, 2, 0], False), ([0.0, 2, 0], False), ([1.0, 2, 5], False)):
            c = B.completeness({"fine_sumw": n, "denom_nd": np.array(d)})
            self.assertEqual(c["within_limit"], ok, (d, c))


class OneBadInput(World):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(fts.mkdtemp("ptruth-")).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)

        def change(arr, rows):
            by = {(n, r): p for n, r, _, p in rows}
            arr[by["bank", "tdw"]] = arr[by["bank", "tdw"]][:-1]                               # fails on NERSC
            arr[by["lateral", "npz"]]["denom_nd"] = arr[by["lateral", "npz"]]["denom_nd"] * 1.002   # over the limit
        cls.world(cls.base, change)

    def test_the_rest_goes_on(self):
        self.assertEqual(self.rc, 4, self.err)
        self.assertIn("FETCH-ERROR bank", self.err)
        rc, text, out = self.build()
        self.assertEqual(rc, 1, text)
        self.assertIn("over=['lateral'] not measured=['bank']", text)
        self.assertEqual(len(list(out.glob("truth_*.union.npz"))), 4)

    def test_a_changed_period_input_is_never_filled(self):
        p = self.root / self.rows[1][3]
        raw = p.read_bytes()
        p.write_bytes(raw + b"x")
        r = subprocess.run(["bash", "-s", "ptruth"], input=(self.base / "pkg/fetch_ptruth.sh").read_bytes(), capture_output=True)
        p.write_bytes(raw)
        self.assertEqual(r.returncode, 3)
        self.assertIn(b"FETCH-ERROR period_PB: RuntimeError: " + self.rows[1][3].encode() + b": sha256", r.stderr)
        t = self.base / "bad.out"
        t.write_bytes(r.stdout)
        self.assertEqual(self.build(tar=t)[0], 3)

    def test_usage(self):
        for a in ([], ["x"], ["ptruth", "x"]):
            self.assertEqual(subprocess.run(["bash", str(PKG / "fetch_ptruth.sh"), *a], capture_output=True).returncode, 2)


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("ptruth-l-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "fetch_ptruth.sh", self.pkg)
        src = (PKG / "connect_ptruth.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.head, self.tail = src[:b0] + blk, src[b1:]
        self.install()
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def install(self, tail=None):
        (self.pkg / "connect_ptruth.sh").write_text(self.head + (tail or self.tail))
        self.sha = sha((self.pkg / "connect_ptruth.sh").read_bytes())

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / "connect_ptruth.sh"), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def refused(self, rc, *args, **env):
        r = self.go(*args, **env)
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_gates(self):
        self.refused(3, "0" * 64, TOKEN, "ptruth")
        self.refused(2, self.sha, "nope", "ptruth")
        self.refused(3, self.sha, "ACK-COV2D-T2", "ptruth")
        self.refused(4, self.sha, TOKEN, "ptruth", T_CERT="4400")
        for bad in ((), ("ms139",), ("central",), ("ptruth", "x"), ("ptruth", "--check-only", "x")):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        self.refused(0, self.sha, TOKEN, "ptruth", "--check-only")

    def test_a_changed_remote_script_or_a_tape_path_refuses(self):
        p = self.pkg / "fetch_ptruth.sh"
        old = sha(p.read_bytes())
        p.write_text(p.read_text() + "# x/.tape/y\n")
        self.refused(3, self.sha, TOKEN, "ptruth")
        self.install(self.tail.replace(old, sha(p.read_bytes())))
        self.refused(6, self.sha, TOKEN, "ptruth")

    def test_one_connect_sends_the_pinned_script_and_keeps_the_out(self):
        r = self.go(self.sha, TOKEN, "ptruth", T_RC="4")
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        log = (self.d / "ssh.log").read_text().splitlines()
        self.assertEqual(len(log), 1)
        self.assertTrue(log[0].endswith("saul.nersc.gov exec timeout -k 10 3300 nice -n 19 bash -s ptruth"), log[0])
        self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "fetch_ptruth.sh").read_bytes())
        out = next((self.d / "out").iterdir())
        self.assertRegex(out.name, r"^ptruth-\d{8}T\d{6}Z$")
        self.assertEqual((out / "s.out").read_text(), "remote\n")


if __name__ == "__main__":
    unittest.main()
