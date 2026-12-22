"""tunes139.py on synthetic arrays, with the converter and the ratio step replaced by stand-ins. No real event is read."""
import contextlib
import hashlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

PKG = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("tunes139", PKG / "tunes139.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
N = int(np.prod(T.SHAPE))


def counts(seed):
    return np.random.default_rng(seed).integers(1, 9, T.SHAPE).astype(float)


def moved(n, up=False):
    m = n.copy()
    a, b = (0, 1) if up else (1, 0)
    m[3, 3, a] -= 1
    m[3, 3, b] += 1
    return m


def write(p, n, tune, ok=True):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    np.savez(p, xsec_flat=n.reshape(-1) * 1e-42, sumw2_flat=n.reshape(-1) * 1e-84, nevt_flat=n.reshape(-1),
             meta_json=np.asarray(json.dumps({"generator": f"genie_v3_{tune}", "sampling_test": {"pass": ok}})))


class Records(unittest.TestCase):
    def test_pins_and_trees_come_from_the_committed_records(self):
        self.assertEqual({n.split(".")[-1] for n in T.pins()}, {"root", "npz"})
        t = T.trees()
        self.assertEqual(set(t["135"]), set(t["139"]))
        self.assertEqual(len(t["135"]), 14)
        self.assertEqual({f for f in t["135"] if t["135"][f] != t["139"][f]} & set(T.EXTRA), set())
        for name in T.TUNES:
            self.assertEqual(hashlib.sha256(t["135"][f"{T.G}/gen_to_xsec5d.py"]).hexdigest(), T.recorded_converter(name))
        self.assertEqual(T.sha(T.CONFIG), T.CONFIG_SHA)


class Moves(unittest.TestCase):
    def test_only_a_downward_move_passes(self):
        n = counts(1)
        f = lambda m: T.only_eavail_moved({"nevt_flat": n.reshape(-1)}, {"nevt_flat": m.reshape(-1)}, "t")  # noqa: E731
        self.assertEqual(f(moved(n)), 6 * 7)
        other = n.copy()
        other[0, 0, 0, 0, 0] += 1
        for bad in (n, moved(n, up=True), other):
            with self.assertRaises(T.Stop):
                f(bad)


class Whole(unittest.TestCase):
    def go(self, change=None):
        """The whole driver. ``change`` may alter one stand-in: 'pin', '135', 'up', 'sampling', 'config', 'ratio'."""
        with tempfile.TemporaryDirectory() as t:
            ev, out = Path(t) / "events", Path(t) / "out"
            ev.mkdir()
            base = {k: counts(i) for i, k in enumerate(T.TUNES)}
            for k, tune in T.TUNES.items():
                write(ev / f"{k}_xsec5d.npz", base[k], tune)
                (ev / f"{k}_ALL.gst.root").write_text(k)
                (ev / f"graphs_{tune}.root").write_text(tune)
            (ev / "flux_phi_t_0_100.root").write_text("flux")
            pins = {p.name: (p.stat().st_size, T.sha(p)) for p in ev.iterdir()}
            if change == "pin":
                (ev / "flux_phi_t_0_100.root").write_text("fluX")
            calls = []

            def run(args):
                args = [str(x) for x in args]
                o = Path(args[args.index("--out") + 1])
                if args[1] == "convert":
                    d = "135" if "/tree135/" in args[0] else "139"
                    self.assertIn(f"MASS_PI_PM = {T.MASS[d]}", (Path(args[0]).parent / "genie_to_xsec3d.py").read_text())
                    k = o.name.removesuffix("_xsec5d.npz")
                    calls.append((d, k))
                    n = base[k] if d == "135" else moved(base[k], up=change == "up")
                    write(o, moved(base[k]) if change == "135" and d == "135" else n, args[args.index("--tune") + 1], change != "sampling")
                    return
                calls.append("prep")
                cfg = json.loads(Path(args[args.index("--pvl-config") + 1]).read_text())
                preds = [args[i + 1].split("=") for i, x in enumerate(args) if x == "--pred"]
                self.assertTrue(all("/gen5d139/" in p and T.sha(p) == s for _, p, s in preds))
                cfg["vertices"] = {n: {} for n, _, _ in preds}
                if change == "config":
                    cfg["reference"] = {}
                for sub in ("ratios/L-5D-PV", "bridged"):
                    (o / sub).mkdir(parents=True)
                    for n, _, _ in preds:
                        (o / sub / f"{n}.json").write_text(json.dumps({"shape_ratio": [0.0 if change == "ratio" else 1.0] * N}))
                (o / "config-f1.json").write_text(json.dumps(cfg))
            err = None
            with mock.patch.object(T, "run", run), mock.patch.object(T, "pins", lambda: pins), contextlib.redirect_stdout(io.StringIO()):
                try:
                    T.main(["--events", str(ev), "--out", str(out)])
                except T.Stop as e:
                    err = str(e)
            if err is None:
                rows = [ln.split("  ", 1) for ln in (out / "out.sha256").read_text().splitlines()]
                self.assertTrue(all(T.sha(out / p) == s for s, p in rows))
                self.assertIn("PRELIMINARY", json.loads((out / "tunes139.json").read_text())["label"])
            return err, calls

    def test_135_is_checked_before_each_139(self):
        err, calls = self.go()
        self.assertIsNone(err)
        self.assertEqual(calls, [(d, k) for k in T.TUNES for d in ("135", "139")] + ["prep"])

    def test_each_failure_stops_what_follows(self):
        for change, word, last in (("pin", "pinned file", None), ("135", "committed 135 arrays", ("135", "genie_v3_g18")),
                                   ("sampling", "sampling test", ("135", "genie_v3_g18")), ("up", "moved up", ("139", "genie_v3_g18")),
                                   ("config", "config-139", "prep"), ("ratio", "finite positive", "prep")):
            with self.subTest(change):
                err, calls = self.go(change)
                self.assertIn(word, err or "")
                self.assertEqual(calls[-1] if calls else None, last)


if __name__ == "__main__":
    unittest.main()
