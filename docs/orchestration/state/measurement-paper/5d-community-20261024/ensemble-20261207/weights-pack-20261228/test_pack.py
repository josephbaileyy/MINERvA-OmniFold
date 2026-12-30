"""pack_weights.py on made-up source files, and then newbins.py on what it packed. python3 test_pack.py"""
import contextlib, csv, hashlib, io, json, os, sys, tarfile, tempfile, unittest
from pathlib import Path
from unittest import mock
try:
    import h5py
except ImportError:                                          # the hosted runner has none; the login step counts the tests that ran
    if __name__ == "__main__":
        class NoH5py(unittest.TestCase):
            def test_skipped(self):
                self.skipTest("h5py isn't installed here")
        unittest.main()
    raise
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import made_up, newbins, pack_weights as pw  # noqa: E402

LONG = {v: k for k, v in pw.SHORT.items()}
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
entries = lambda n: hashlib.sha256(np.arange(n, dtype="<u4").tobytes()).hexdigest()      # of the made-up tables' entry column


def sources(d: Path, period_order=None) -> dict:
    """The made-up package taken apart into files like the unfoldings' own."""
    pk = d / "wanted"
    made_up.make(pk)
    src = d / "src"; src.mkdir()
    with h5py.File(pk / "events.h5") as f:
        ev = {k: f[k][:] for k in f}
    with h5py.File(pk / "factors.h5") as f:
        names, cells, phi = [s.decode() for s in f["names"][:]], f["cells"][:], f["phi"][:]
        size = int(f.attrs["fine_cells"])
    cols, where = {}, {}
    for p in sorted((pk / "weights").iterdir()):
        with h5py.File(p) as f:
            for m in f:
                cols[m], where[m] = f[m][:], p.name
    n = ev["cell"].size
    r = np.random.default_rng(5)
    own = {}
    def table(name, rows, prior):
        t = {"entry": np.arange(rows.size, dtype=np.uint32), **{LONG[a]: ev[a][rows] for a in made_up.AX}, "w_prior": prior[rows],
             "fine_index": ev["cell"][rows], "reco_partner": np.ones(rows.size, bool), "meta": np.array(json.dumps({"input_npz_sha256": "0" * 64}))}
        np.savez(src / f"{name}.table.npz", **t)
        return str(src / f"{name}.table.npz"), sha(src / f"{name}.table.npz"), rows
    central = table("central", np.arange(n), ev["w_prior"])
    good = np.flatnonzero(ev["cell"] >= 0)
    for name in names:
        if name.startswith(("lat_", "proton", "em_")):
            own[name] = table(name, good, ev["w_prior"])
        elif name.startswith("truth_"):
            rows = good[cols[name][good] > 0]
            own[name] = own["period_" + name[-2:]] = table(name, rows if period_order is None else rows[::-1], np.nan_to_num(cols[name]).astype(np.float64))
    vol = pw.fine_volume(made_up.EDGES.values())
    np.savez(src / "edges.npz", **{f"edges_{i}": np.array(e, float) for i, e in enumerate(made_up.EDGES.values())})
    scale = np.linspace(.98, 1.02, made_up.SHAPE[0]); np.save(src / "scale.npy", scale)
    rows = []
    for i, name in enumerate(names):
        t = own.get(name, central)
        w = cols[name][t[2]]
        if name.startswith("truth_"):
            w = np.load(t[0])["w_prior"]
            path, digest = t[0], t[1]
        else:
            path = str(src / f"{name}.w.npz")
            np.savez(path, w=w.astype(np.float32), meta=np.array(json.dumps({"n_rows": int(w.size), "table_sha256": t[1], "entry_sha256": entries(w.size)})))
            digest = sha(path)
        use = ev["cell"][t[2]] >= 0
        full = np.zeros(size); full[cells] = phi[i]
        s = np.bincount(ev["cell"][t[2]][use], weights=w[use].astype(float), minlength=size)
        x = full * s / vol.ravel()
        sc = ("-", "-")
        if name == "lat_BeamAngleX_1":
            x = x / np.repeat(scale, size // scale.size); sc = (str(src / "scale.npy"), sha(src / "scale.npy"))
        prod = str(src / f"{name}.npz"); np.savez(prod, xsec_flat=x); digest_p = sha(prod)
        if name.startswith(("Flux_", "MaRES_")):                     # these results lie in an archive, as those of the new runs do
            with tarfile.open(src / "part-0.tar", "a") as a:
                a.add(prod, f"S1_{name}/product/{name}.npz")
            Path(prod).unlink(); prod = f"{src / 'part-0.tar'}!S1_{name}/product/{name}.npz"
        rows.append(dict(zip(pw.COLUMNS, (name, where[name], "truth" if name.startswith("truth_") else "w", path, digest, "central" if t is central else t[0], t[1], prod, digest_p, *sc))))
    write(d / "list.tsv", rows)
    return {"rows": rows, "central": central, "src": src, "wanted": pk}


def write(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, pw.COLUMNS, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)


class Lines(io.StringIO):
    def write(self, s):
        assert s.endswith("\n") and s.count("\n") == 1, f"not one whole line at once: {s!r}"       # else the lines of 21 processes mix
        return super().write(s)


def call(*a) -> str:
    said = Lines()
    with contextlib.redirect_stdout(said):
        pw.main([str(v) for v in a])
    return said.getvalue()


class Test(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.d = Path(self.t.name); self.addCleanup(self.t.cleanup)
        self.s = sources(self.d); self.out = self.d / "out"; self.out.mkdir()
        (self.out / "edges.npz").write_bytes((self.s["src"] / "edges.npz").read_bytes())
        self.L = self.d / "list.tsv"

    def clean(self):
        for p in [*self.out.glob("weights/*"), *self.out.glob("factor-parts/*")]:
            p.unlink()

    def other_events(self, r):
        """The same weights with a header that names another list of events."""
        with np.load(r["path"]) as z:
            np.savez(self.d / "e.w.npz", w=z["w"], meta=np.array(json.dumps({"n_rows": int(z["w"].size), "table_sha256": r["table_sha256"], "entry_sha256": "1" * 64})))
        return {"path": str(self.d / "e.w.npz"), "sha256": sha(self.d / "e.w.npz")}

    def other_table(self, r):
        """The same weights with a header, and a list, that name another central table."""
        with np.load(r["path"]) as z:
            np.savez(self.d / "o.w.npz", w=z["w"], meta=np.array(json.dumps({"n_rows": int(z["w"].size), "table_sha256": "1" * 64, "entry_sha256": entries(z["w"].size)})))
        return {"path": str(self.d / "o.w.npz"), "sha256": sha(self.d / "o.w.npz"), "table_sha256": "1" * 64}

    def twice(self, r):
        """The same archive with a second member of the same name."""
        tar, member = r["product"].split("!")
        (self.d / "two.tar").write_bytes(Path(tar).read_bytes())
        with tarfile.open(self.d / "two.tar", "a") as a:
            a.addfile(tarfile.TarInfo(member))
        return {"product": f"{self.d / 'two.tar'}!{member}"}

    def one_row_less(self, r):
        with np.load(r["path"]) as z:
            np.savez(self.d / "l.w.npz", w=z["w"][1:], meta=np.array(json.dumps({"n_rows": int(z["w"].size - 1), "table_sha256": r["table_sha256"], "entry_sha256": entries(z["w"].size)})))
        return {"path": str(self.d / "l.w.npz"), "sha256": sha(self.d / "l.w.npz")}

    def ready(self):
        call("events", self.s["central"][0], self.s["central"][1], self.out)
        return call("rows", self.L, *self.s["central"][:2], self.out)

    def test_whole_way(self):
        said = self.ready()
        with self.assertRaises(SystemExit) as e:
            call("rows", self.L, self.s["central"][0], "0" * 64, self.d / "out2")
        self.assertIn("another checksum", str(e.exception))
        self.assertEqual(said.count("exactly the ones without a true q3 or W: True"), 6)
        self.assertEqual(said.count("the central rows, missing"), 9)
        for f in ("w0.h5", "w1.h5", "w2.h5"):
            call("pack", self.L, self.out, f)
            self.assertTrue(call("verify", self.L, self.out, f).splitlines()[-1].startswith("SAME"))
        call("factors", self.L, self.out)
        (self.out / "constants.json").write_bytes((self.s["wanted"] / "constants.json").read_bytes())
        (self.d / "b.json").write_text(json.dumps({"pt": [0, .075, .325, .7, 4.5], "pz": [1.5, 5, 20, 60]}))
        got = []
        for p in (self.s["wanted"], self.out):
            o = self.d / f"{p.name}.npz"
            with contextlib.redirect_stdout(io.StringIO()):
                newbins.main([str(p), "--edges", str(self.d / "b.json"), "--out", str(o), "--processes", "2"])
            got.append(np.load(o))
        self.assertEqual(sorted(got[0].files), sorted(got[1].files))
        for k in got[0].files:
            if k in ("labels", "quantity"):
                self.assertEqual(got[0][k].tolist(), got[1][k].tolist())
            elif k != "names":
                np.testing.assert_allclose(got[1][k], got[0][k], rtol=1e-6 if k.startswith("V") else 1e-7, atol=1e-9 * np.nanmax(np.abs(got[0][k])), err_msg=k)
        with self.assertRaises(SystemExit):
            call("pack", self.L, self.out, "w0.h5")                 # nothing is overwritten

    def test_the_access_time_stays_on_scratch(self):
        on_scratch = mock.patch.object(pw, "SCRATCH", f"{self.d}/")
        on_scratch.start(); self.addCleanup(on_scratch.stop)
        r = self.s["rows"][0]
        os.utime(r["path"], (10 ** 9, 10 ** 9))
        pw.pinned(r["path"], r["sha256"])["w"]
        self.assertEqual(os.stat(r["path"]).st_atime, 10 ** 9)
        r = next(r for r in self.s["rows"] if "!" in r["product"])
        tar = r["product"].split("!")[0]
        os.utime(tar, (10 ** 9, 10 ** 9))
        pw.pinned(r["product"], r["product_sha256"])["xsec_flat"]
        self.assertEqual(os.stat(tar).st_atime, 10 ** 9)

    def test_a_file_elsewhere_is_opened_as_usual(self):
        """A stand-in for a project space that refuses to keep the access time."""
        real = os.open
        def refuses(path, flags, *a, **k):
            if flags & os.O_NOATIME:
                raise PermissionError(1, "Operation not permitted", path)
            return real(path, flags, *a, **k)
        r = next(r for r in self.s["rows"] if "!" in r["product"])
        with mock.patch.object(pw, "SCRATCH", f"{self.d}/other/"), mock.patch.object(os, "open", refuses):
            pw.pinned(r["path"], r["sha256"])["w"]
            pw.pinned(r["product"], r["product_sha256"])["xsec_flat"]

    def test_another_order_is_noticed(self):
        self.t.cleanup(); self.d.mkdir(); self.s = sources(self.d, "back"); self.out.mkdir()
        with self.assertRaises(SystemExit) as e:
            call("rows", self.L, *self.s["central"][:2], self.out)
        self.assertIn("3 tables", str(e.exception))

    def test_faults(self):
        self.ready()
        rows = self.s["rows"]
        i = [r["name"] for r in rows].index
        a, b, pa = rows[i("MaRES_0")], rows[i("MaRES_1")], rows[i("truth_PA")]
        for why, name, k in (                                       # each case may stop for its own reason only
                ("MaRES_1.w.npz: another checksum", "MaRES_0", {"path": b["path"]}),
                ("MaRES_1.npz: another checksum", "MaRES_0", {"product": b["product"]}),
                ("holds 0 such files", "MaRES_0", {"product": a["product"] + "x"}),
                ("holds 2 such files", "MaRES_0", self.twice(a)),
                ("one checksum stands for two", "MaRES_0", {"path": b["path"], "sha256": b["sha256"]}),
                ("isn't the one of events.h5", "lat_BeamAngleX_0", {"table": "central"}),
                ("39999 rows, not 40000", "MaRES_0", self.one_row_less(a)),
                ("scale.npy: another checksum", "lat_BeamAngleX_1", {"scale_sha256": "0" * 64}),
                ("its events aren't those of events.h5", "MaRES_0", self.other_events(a)),
                ("isn't a full path", "MaRES_0", {"path": "x.npz"}),
                ("isn't the one of events.h5", "MaRES_0", self.other_table(a)),
                ("column of the listed table", "MaRES_0", {"table_sha256": "0" * 64}),
                ("column of the listed table", "lat_BeamAngleX_0", {n: pa[n] for n in ("table", "table_sha256")}),
                ("prior weight of its own table", "truth_PA", {"path": rows[i("truth_PB")]["path"], "sha256": rows[i("truth_PB")]["sha256"], "name": "truth_PX"})):
            c = [dict(r) for r in rows]
            if name == "truth_PA":                                  # else the same checksum stands there twice
                c = [r for r in c if r["name"] != "truth_PB"]
            c[[r["name"] for r in c].index(name)].update(k)
            write(self.d / "bad.tsv", c)
            with self.assertRaises(SystemExit) as e:
                call("pack", self.d / "bad.tsv", self.out, "w0.h5")
            self.assertIn(why, str(e.exception))
            self.clean()
        call("pack", self.L, self.out, "w0.h5")
        with h5py.File(self.out / "weights/w0.h5", "a") as f:       # two columns exchanged after packing
            x, y = f["MaRES_0"][:], f["MaRES_1"][:]
            f["MaRES_0"][:], f["MaRES_1"][:] = y, x
        with self.assertRaises(SystemExit):
            call("verify", self.L, self.out, "w0.h5")
        with h5py.File(self.out / "weights/w0.h5", "a") as f:
            f["MaRES_0"][:], f["MaRES_1"][:] = x, y
            f["MaRES_0"][7] = np.nextafter(x[7], np.float32(9))     # one last bit
        with self.assertRaises(SystemExit):
            call("verify", self.L, self.out, "w0.h5")
        with h5py.File(self.out / "weights/w0.h5", "a") as f:
            f["MaRES_0"][7] = x[7]
        self.assertTrue(call("verify", self.L, self.out, "w0.h5").splitlines()[-1].startswith("SAME"))
        part = self.out / "factor-parts/w0.h5.npz"
        with np.load(part) as z:
            names, phi = z["names"], z["phi"]
        at = tuple(np.argwhere(phi > 0)[0])
        phi[at] = np.nextafter(phi[at], 1)
        for n, why in ((names, "other factors than its source gives"), (names[::-1], "factors are for other unfoldings")):
            np.savez_compressed(part, names=n, phi=phi)
            with self.assertRaises(SystemExit) as e:
                call("verify", self.L, self.out, "w0.h5")
            self.assertIn(why, str(e.exception))

    def test_negative_weights(self):
        """Kept as they are in HighQ2_1 and LowQ2_1, up to a share of 1e-4; in any other column they stop the program, and so does a cell
        that has a cross section and a sum of zero or of the other sign. A weight that isn't finite stops it everywhere, in words of its own."""
        self.ready()
        rows = [dict(r) for r in self.s["rows"] if r["name"] in ("HighQ2_0", "HighQ2_1", "LowQ2_0", "LowQ2_1", "MaRES_0")]
        cell = np.load(self.s["central"][0])["fine_index"]
        size = int(np.prod(made_up.SHAPE)); vol = pw.fine_volume(made_up.EDGES.values()).ravel()
        weights = {r["name"]: np.load(r["path"])["w"] for r in rows}
        total = lambda w: np.bincount(cell[cell >= 0], weights=w[cell >= 0].astype(float), minlength=size)
        low = weights["LowQ2_1"]
        sums = total(low)
        self.assertEqual(((low < 0).sum(), (weights["HighQ2_1"] < 0).sum(), (sums < 0).sum()), (6, 4, 1))
        write(self.d / "few.tsv", rows)
        for step in ("pack", "verify"):
            said = call(step, self.d / "few.tsv", self.out, "w0.h5")
            self.assertRegex(said, r"(?m)^HighQ2_1: 4 negative weights, \d\.\de-0[56] of the column's sum$")
            self.assertRegex(said, r"(?m)^LowQ2_1: 6 negative weights, \d\.\de-0[56] of the column's sum$")
            self.assertRegex(said, r"(?m)^LowQ2_1: 1 fine cells with a negative sum of weights$")
            self.assertEqual(said.count("negative"), 3)
        with h5py.File(self.out / "weights/w0.h5") as f, np.load(self.out / "factor-parts/w0.h5.npz") as z:
            for n, w in weights.items():
                self.assertEqual(f[n][:].tobytes(), w.tobytes(), n)
            phi = dict(zip(z["names"].tolist(), z["phi"]))
        self.assertTrue(all((p >= 0).all() and not np.signbit(p).any() for p in phi.values()))
        with np.load(next(r["product"] for r in rows if r["name"] == "LowQ2_1")) as z:
            x = z["xsec_flat"] * vol
        self.assertTrue((x[sums < 0] < 0).all() and (phi["LowQ2_1"][sums < 0] > 0).all())
        np.testing.assert_allclose(phi["LowQ2_1"] * sums, x, rtol=1e-12)

        def packs(name, w=None, x=None, why=None):
            """Packs `name` with other weights or another result (x: its sums per cell); it has to stop with `why`, or not at all."""
            c = [dict(r) for r in rows if r["name"] == name]
            if w is not None:
                np.savez(self.d / "n.w.npz", w=w.astype(np.float32), meta=np.array(json.dumps({"n_rows": int(w.size), "table_sha256": c[0]["table_sha256"], "entry_sha256": entries(w.size)})))
                c[0].update(path=str(self.d / "n.w.npz"), sha256=sha(self.d / "n.w.npz"))
            np.savez(self.d / "n.npz", xsec_flat=(total(w if w is not None else weights[name]) if x is None else x) * 1e-42 / vol)
            c[0].update(product=str(self.d / "n.npz"), product_sha256=sha(self.d / "n.npz"))
            write(self.d / "one.tsv", c); self.clean()
            if why is None:
                return call("pack", self.d / "one.tsv", self.out, "w0.h5")
            with self.assertRaises(SystemExit, msg=(name, why)) as e, np.errstate(invalid="ignore"):
                call("pack", self.d / "one.tsv", self.out, "w0.h5")
            self.assertIn(f"pack_weights: {name}: {why}", str(e.exception))

        for name in ("HighQ2_1", "LowQ2_1"):
            packs(name, low)
        for name in ("HighQ2_0", "LowQ2_0", "MaRES_0"):
            packs(name)
            packs(name, low, why="6 negative weights, in a column that has none")
        some = np.flatnonzero(cell == np.bincount(cell[cell >= 0]).argmax())[-1]
        for share, why in ((.9e-4, None), (1.1e-4, "its negative weights are more than 0.0001 of the column's sum")):
            w = np.abs(low).astype(float)
            w[some] = 0
            w[some] = -share * w.sum() / (1 + share)
            packs("LowQ2_1", w, why=why)
        packs("LowQ2_1", -np.abs(low), why="its negative weights are more than")          # the sum is negative too
        for name in ("LowQ2_1", "MaRES_0"):
            for value in (np.nan, np.inf, -np.inf):
                w = np.abs(low)
                w[some] = value
                packs(name, w, x=sums, why="a weight isn't finite")
        packs("LowQ2_1", x=np.abs(sums), why="a cell whose cross section and sum of weights have opposite signs")
        packs("MaRES_0", x=np.where(np.arange(size) == cell[some], -1, 1) * total(weights["MaRES_0"]), why="a cell whose cross section and sum of weights have opposite signs")
        w = np.abs(low)
        a, b = np.flatnonzero(cell == np.flatnonzero(sums < 0)[0])
        w[a], w[b] = .25, -.25
        packs("LowQ2_1", w)                                                                # a sum of zero and no cross section
        packs("LowQ2_1", w, x=np.abs(sums), why="a cell with a cross section and no weight")

    def test_events_without_a_row(self):
        """Without a true q3 or W: not a number. Of another period: zero. Any other missing event: stop."""
        self.ready()
        call("pack", self.L, self.out, "w0.h5")
        with h5py.File(self.out / "events.h5") as f, h5py.File(self.out / "weights/w0.h5") as g:
            odd = f["cell"][:] < 0
            self.assertGreater(odd.sum(), 0)
            for name in ("lat_BeamAngleX_0", "proton_m1", "period_PA", "truth_PA"):
                np.testing.assert_array_equal(np.isnan(g[name][:]), odd, err_msg=name)
            self.assertFalse(np.isnan(g["central"][:]).any())
            entry = {v.tobytes(): k for k, v in enumerate(np.array([f[a][:] for a in made_up.AX]).T.copy())}
            own = np.load(next(r["table"] for r in self.s["rows"] if r["name"] == "truth_PA"))
            there = np.zeros(odd.size, bool)
            there[[entry[v.tobytes()] for v in np.array([own[LONG[a]] for a in made_up.AX]).T.copy()]] = True
            self.assertGreater((~there & ~odd).sum(), 0)
            self.assertTrue(np.all(g["truth_PA"][:][~there & ~odd] == 0) and np.all(g["truth_PA"][:][there] > 0))
        self.clean()
        rows = [dict(r) for r in self.s["rows"]]
        r = next(r for r in rows if r["name"] == "lat_BeamAngleX_0")
        keep = np.delete(np.arange(np.load(r["path"])["w"].size), 11)
        old = np.load(r["table"], allow_pickle=False)
        r["table"] = str(self.d / "short.table.npz"); np.savez(r["table"], **{k: old[k] if k == "meta" else old[k][keep] for k in old.files})
        r["table_sha256"] = sha(r["table"])
        w = np.load(r["path"])["w"][keep]
        r["path"] = str(self.d / "short.w.npz"); np.savez(r["path"], w=w, meta=np.array(json.dumps({"n_rows": int(w.size), "table_sha256": r["table_sha256"]})))
        r["sha256"] = sha(r["path"])
        r["file"] = "w9.h5"; write(self.d / "short.tsv", [r])
        with self.assertRaises(SystemExit) as e:
            call("rows", self.d / "short.tsv", *self.s["central"][:2], self.out)
        self.assertIn("short.table.npz: 1 events with a true q3 and W have no row", str(e.exception))
        write(self.d / "period.tsv", [{**r, "name": "period_PX"}])                  # a run period may lack them; then the packing itself has to stop
        self.assertIn("ones without a true q3 or W: False", call("rows", self.d / "period.tsv", *self.s["central"][:2], self.out))
        with self.assertRaises(SystemExit) as e:
            call("pack", self.d / "short.tsv", self.out, "w9.h5")
        self.assertIn("1 events of the fine grid have no row", str(e.exception))
        # as many rows as the usual table, but another event is missing: one without a true q3 or W is there instead
        c = np.load(self.s["central"][0], allow_pickle=False)
        good, odd = np.flatnonzero(c["fine_index"] >= 0), np.flatnonzero(c["fine_index"] < 0)
        keep = np.sort(np.append(np.delete(good, 11), odd[0]))
        r["table"] = str(self.d / "swap.table.npz"); np.savez(r["table"], **{k: c[k] if k == "meta" else c[k][keep] for k in c.files})
        r["table_sha256"] = sha(r["table"]); write(self.d / "swap.tsv", [{**r, "name": "period_PX"}])
        said = call("rows", self.d / "swap.tsv", *self.s["central"][:2], self.out)
        self.assertIn(f"{good.size} rows, the central rows, missing {odd.size}, exactly the ones without a true q3 or W: False", said)
        np.testing.assert_array_equal(np.load(self.out / "rows" / f"swap.table.npz.{r['table_sha256'][:12]}.npy"), keep)


if __name__ == "__main__":
    unittest.main(verbosity=1)
