"""The run of V2-COVCMP's projection half on a small made-up world: every file in its real format, and no real result opened."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
import v2_covcmp as v  # noqa: E402
import v2_covcmp_run as R  # noqa: E402

s1, sha = v.s1, R.sha
BANDS = {s1.FLUX: 3, "MaRES": 2}
TOYS = {t: x[:7] for t, x in R.TOYS.items()}
N_STAT, N_OLD = 24, 20
PARENT = v.common.union_to_fine_pt(v.UNION, v.FINE)
FINE_VOL = v.common.volume(v.FINE)
FLUX = np.linspace(1, 2, 14)


def fine_of(u):
    """The fine histogram that a union histogram sums to."""
    out = np.zeros((14, *v.SHAPE[1:]))
    np.add.at(out, PARENT, u * v.VOLUME.reshape(v.SHAPE))
    return (out / FINE_VOL.reshape(out.shape)).ravel()


class Made:
    """Smooth made-up histograms: one template, times a factor per muon bin and one per hadronic bin and muon quarter."""

    def __init__(self, seed=1):
        self.rng = np.random.default_rng(seed)
        self.base = 1e-39 * np.exp(-np.add.outer(np.arange(17) / 9, np.arange(16) / 11))[..., None, None, None] * np.ones(v.SHAPE)
        self.base[:, :, 6, 0, :] = 0                           # some empty cells, in every histogram

    def __call__(self, width):
        by_pt = 1 + width * self.rng.normal(size=(14, 16))
        return self.base * by_pt[PARENT][..., None, None, None] * (1 + width * self.rng.normal(size=(2, 2, 7, 7, 6)))[np.ix_(PARENT // 7, np.arange(16) // 8)] * (1 + 0.01 * np.arange(17)[:, None, None, None, None])


def savez(path, **a):
    path.parent.mkdir(parents=True, exist_ok=True)
    b = io.BytesIO()
    np.savez(b, **a)
    path.write_bytes(b.getvalue())
    return sha(b.getvalue()), len(b.getvalue())


REAL_TASK = R._task


class KillAt:
    """A worker's task that ends its own process at one member, as the system does when memory runs out."""

    def __init__(self, victim):
        self.victim = victim

    def __call__(self, name):
        if name == self.victim:
            os._exit(9)
        return REAL_TASK(name)


class World(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.d)
        for p in (mock.patch.dict(s1.EXPECT, BANDS, clear=True), mock.patch.object(R, "TOYS", TOYS), mock.patch.object(R, "N_STAT", N_STAT),
                  mock.patch.object(R, "N_STAT_LL5D", N_OLD), mock.patch.object(R, "N_VECTORS", 3000)):
            cls.enterClassContext(p)
        cls.changed_files, real = [], R.git                      # these tests also run in a checkout that is being worked on
        cls.enterClassContext(mock.patch.object(R, "git", lambda *a: list(cls.changed_files) if a[0] == "status" else real(*a)))
        cls.pins, cls.half = dict(R.PINS), {}
        cls.rows, cls.hist, cls.draws = {"union": [], "product": []}, {}, {}
        made = Made()
        for name, says in R.expected().items():
            cls.member(name, says, made)
        for k in cls.rows:
            cls.write_table(k)
        cls.originals()
        cls.version_1()
        cls.two_d()
        cls.enterClassContext(mock.patch.object(R, "HALF2D", cls.half))
        cls.enterClassContext(mock.patch.object(R, "PINS", cls.pins))
        cls.readouts()

    @classmethod
    def member(cls, name, says, made):
        truth = says["schema"] == "ll5d-b/1" and says["role"] != "stat"
        same = name.replace("_seed_", "_central_")
        u = cls.hist[same]["X"] if same in cls.hist else made(0.02 if "_toy_" in name or "_stat_" in name else 0.01)
        arrays, side, cls.hist[name] = {"xsec_flat": fine_of(u), "shape": np.array([14, 16, 7, 7, 6])}, {"union_xsec": u}, {"X": u}
        if truth:
            T = cls.hist[same]["T"] if same != name else made(0.01)
            arrays["xtrue_flat"], side["union_xtrue"], cls.hist[name]["T"] = fine_of(T), T, T
        meta = {**says, "input_npz_sha256": sha(name.encode()) if name.startswith("lat_") else s1.INPUT_NPZ_SHA256}
        if "_toy_" in name:
            meta["draw"] = cls.draws[name] = {"lateral_s": {b: int(made.rng.choice([-1, 1])) for b in s1.LATERAL_BANDS}, "normalization_z": float(made.rng.normal())}
        cls.put(name, arrays, side, meta)

    @classmethod
    def put(cls, name, arrays, side, meta, into=None, **union_meta):
        stem = name.removesuffix(".union.npz")
        arrays = {**arrays, "meta": np.array(json.dumps(meta))}
        um = {"schema": "ensemble-union/1", "definition": "135", "product": stem + ".npz", "input_npz_sha256": meta["input_npz_sha256"],
              "product_identity_sha256": v.common.product_identity_sha256(arrays), "normalization": {"flux_cv_sha256": sha(FLUX.astype("<f8").tobytes())}, **union_meta}
        side = {**side, **{f"union_edges_{i}": e for i, e in enumerate(v.UNION)}, "meta": np.array(json.dumps(um))}
        for k, rel, a in (("product", f"run/{stem}/{stem}.npz", arrays), ("union", f"run/{stem}/ensemble-union/{stem}.union.npz", side)):
            s, n = savez(cls.d / "reruns" / rel, **a)
            source = next((x for x in ("laterals135", "datacentral135", "cmodel135") if stem.startswith({"l": "lat_", "d": "data", "c": "L-5D"}[x[0]])), "rerun")
            (cls.rows if into is None else into)[k].append([name, s, str(n), R.PS + rel, source])

    @classmethod
    def write_table(cls, k, rows=None, pins=None):
        text = "\n".join("\t".join(r) for r in [["member", "sha256", "bytes", "path", "source"], *(rows or cls.rows[k])]) + "\n"
        p = cls.d / f"{k}-{sha(text.encode())[:8]}.tsv"
        p.write_text(text)
        (cls.pins if pins is None else pins)[k] = (str(p), sha(text.encode()))

    @classmethod
    def originals(cls):
        """LL5D's files: the fine grid alone, with other values than the reruns."""
        made, cls.old, lines = Made(2), {}, ["sha256\tarchive\tname"]
        for name, says in R.expected().items():
            if not name.startswith("ll5d_") or (says["role"] == "stat" and int(says["item"]) > N_OLD):
                continue
            same = name.replace("_seed_", "_central_")
            a = dict(cls.old[same]) if same in cls.old else {"xsec_flat": fine_of(made(0.02))}
            if says["role"] == "toy":
                a["xtrue_flat"] = fine_of(made(0.02))
            cls.old[name] = a
            meta = {"draw": cls.draws[name]} if says["role"] == "toy" else {}
            s, _ = savez(cls.d / "originals" / f"{name}.npz", **a, meta=np.array(json.dumps(meta)))
            lines.append(f"{s}\ttoys.tar\t{name}.npz")
        (cls.d / "originals.tsv").write_text("\n".join(lines) + "\n")
        cls.pins["originals"] = (str(cls.d / "originals.tsv"), sha((cls.d / "originals.tsv").read_bytes()))

    @classmethod
    def version_1(cls):
        """A made-up assembly whose lateral vectors have the committed endpoints' differences, with a sign turned in one band."""
        s, _ = savez(cls.d / "minos.npz", scale=np.array([np.linspace(0.9, 1.1, 14), np.linspace(1.1, 0.95, 14)]), phi_cv=FLUX)
        cls.pins["minos"] = (str(cls.d / "minos.npz"), s)
        files = R.Files()
        cls.cells = R.reported(files)
        cls.place = R.Place(cls.cells, v.REPO / R.PINS["h2_definition"][0])
        with mock.patch.object(R, "PINS", cls.pins):
            cls.scale, _ = R.minos_scales(files)
            cls.delta = R.saved_differences(files, cls.place, cls.scale)
        S = np.asarray(json.loads((v.REPO / R.PINS["cmodel_5d"][0]).read_text())["S"], float)
        cls.one = {"f": 1e-39 * (2 + np.arange(16)), "C_model_frac": sum(np.outer(x, x) for x in S), "U": cls.place.U.astype(np.float32),
                   **{f"C_lat_{b}": np.outer(x, x) / 4 for b, x in cls.delta.items()}}
        s, _ = savez(cls.d / "s1.npz", **cls.one)
        cls.enterClassContext(mock.patch.object(R, "S1_ASSEMBLY", s))

    @classmethod
    def two_d(cls):
        rng = np.random.default_rng(3)
        for t, name in (("g18", "bins_G18.tsv"), ("ar23", "bins_AR23.tsv")):
            text = "cell\tpt_row\tpz_col\tbias\tbias_se\tspread\n" + "".join(
                f"{c}\t{c // 16}\t{c % 16}\t{rng.normal() * 0.01!r}\t0.001\t0.02\n" for c in cls.cells)
            (cls.d / name).write_text(text)
            cls.half[t] = (name, sha(text.encode()))

    @classmethod
    def readouts(cls):
        """The counts, by LL5D's own formula for chi2 and a plain sum of the blocks."""
        w = s1.flux_weights(v.REPO / R.PINS["flux_constraint"][0])
        w = w / w.sum()
        for t in v.TUNES:
            x = lambda name, k="xsec_flat": cls.place.U @ cls.old[f"ll5d_{t}_{name}"][k]  # noqa: B023,E731
            c, f = x("central_T"), cls.one["f"]
            C = cls.one["C_model_frac"] * np.outer(c, c) + 0.014 ** 2 * np.outer(c, c) + np.cov(np.array([x(f"stat_{b}") for b in range(1, N_OLD + 1)]).T, ddof=1)
            for b, n in BANDS.items():
                p, B = (w if b == s1.FLUX else np.full(n, 1 / n)), np.array([x(f"block_{b}_{i}") for i in range(n)])
                C = C + (B - p @ B).T @ np.diag(p) @ (B - p @ B)
            half = {}
            for b in s1.LATERAL_BANDS:
                k = int(np.argmax(np.abs(cls.delta[b])))
                half[b] = cls.delta[b] / 2 * np.sign(cls.delta[b][k])      # LL5D's vector is positive in its largest cell
                C = C + np.outer(half[b] * c / f, half[b] * c / f)
            E = []
            for s in TOYS[t]:
                d = cls.draws[f"ll5d_{t}_toy_all_{s}"]
                hat = x(f"toy_all_{s}") + sum(d["lateral_s"][b] * half[b] * c / f for b in s1.LATERAL_BANDS)
                E.append(hat * (1 + 0.014 * d["normalization_z"]) - x(f"toy_all_{s}", "xtrue_flat"))
            chi2, ndf = v.null.chi2_nonnull(np.array(E), C)
            assert ndf == 16
            grade = {"counts": [int(n) for n in (np.abs(E) <= np.sqrt(np.diag(C))).sum(0)], "joint_count": int((chi2 <= v.null.chi2_ppf(v.null.P0, 16)).sum())}
            cls.readout(t, grade, cls.pins)

    @classmethod
    def readout(cls, t, grade, pins):
        text = json.dumps({"evaluations": {f"{t}/all": {"grade": grade}}})
        p = cls.d / f"readout-{t}-{sha(text.encode())[:8]}.json"
        p.write_text(text)
        pins[f"readout_{t}"] = (str(p), sha(text.encode()))

    def go(self, out="stopped", jobs=1, pins=None, **where):
        a = {"reruns": self.d / "reruns", "originals": self.d / "originals", "s1-assembly": self.d / "s1.npz", "half2d": self.d, "out": self.d / out, **where}
        log = io.StringIO()
        with mock.patch.object(R, "PINS", {**self.pins, **(pins or {})}), contextlib.redirect_stdout(log):
            rc = R.main([x for k, p in a.items() for x in (f"--{k}", str(p))] + ["--jobs", str(jobs)])
        return rc, log.getvalue()

    def stops(self, word, **k):
        rc, log = self.go(**{"out": "stopped", **k})
        self.assertEqual((rc, log.count("\n")), (3, 1), log)
        self.assertRegex(log, "^STOP .*" + word)
        self.assertFalse((self.d / "stopped").exists())

    def changed(self, name, arrays=None, side=None, meta=None, **union_meta):
        """Pins for tables in which one member's files have other contents, at their right sha256s."""
        stem = name.removesuffix(".union.npz")
        with np.load(self.d / f"reruns/run/{stem}/{stem}.npz") as z:
            a = {k: z[k] for k in z.files}
        with np.load(self.d / f"reruns/run/{stem}/ensemble-union/{stem}.union.npz") as z:
            u = {k: z[k] for k in z.files if k.startswith("union_x")}
        m = {**json.loads(str(a.pop("meta"))), **(meta or {})}
        keep = {p: p.read_bytes() for p in (self.d / f"reruns/run/{stem}").rglob("*.npz")}
        self.addCleanup(lambda: [p.write_bytes(b) for p, b in keep.items()])
        new, pins = {"union": [], "product": []}, {}
        self.put(name, {**a, **(arrays or {})}, {**u, **(side or {})}, m, into=new, **union_meta)
        for k in new:
            self.write_table(k, [new[k][0] if r[0] == name else r for r in self.rows[k]], pins)
        return pins


class Run(World):
    def test_the_whole_run(self):
        rc, log = self.go("out", jobs=3)
        self.assertEqual(rc, 0, log)
        self.assertEqual(self.go("again")[0], 0)
        out = {p.name: p.read_text() for p in (self.d / "out").iterdir()}
        self.assertEqual(out, {p.name: p.read_text() for p in (self.d / "again").iterdir()})
        self.assertEqual(sorted(out), ["bins-own.tsv", "bins-published.tsv", "controls.json", "readout.json"])
        for name, text in out.items():
            self.assertIn(f"{sha(text.encode())}  {name}", log)
        numbers = [x for ln in out["bins-own.tsv"].splitlines()[1:] for x in ln.split("\t") if "." in x and len(x) > 8]
        self.assertFalse([x for x in numbers if x in log])                                # no value on standard output
        c = json.loads(out["controls.json"])
        self.assertEqual({k: x["pass"] for k, x in c["controls"].items() if k != "classes"}, dict.fromkeys("51234", True))
        self.assertEqual(c["controls"]["1"]["files"], 2 * len(R.expected()))
        seen = c["inputs_sha256"]
        rerun = {"reruns/" + r[3].removeprefix(R.PS): r[1] for k in self.rows for r in self.rows[k]}
        self.assertEqual({k: x for k, x in seen.items() if k.startswith("reruns/")}, rerun)
        self.assertEqual({k for k in seen if k.startswith("originals/")}, {f"originals/{n}.npz" for n in self.old})
        # and the pinned files of the repository, the six verdicts, the ten saved endpoints, version 1's assembly and the two 2D tables
        self.assertEqual(len(seen), len(rerun) + len(self.old) + len(R.PINS) + 6 + 10 + 1 + 2)
        self.assertIn(f"files read at their sha256: {len(seen)}\n", log)
        self.assertEqual(c["commit"], subprocess.run(["git", "-C", str(v.REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip())
        for name in ("nd-unfolding/v2_covcmp_run.py", "nd-unfolding/v2_covcmp.py", "nd-unfolding/s5p_stage1_inspect.py", "nd-unfolding/fd_1b_inv.py",
                     "nd-unfolding/ll5d.py", v.STATS, "2d-unfolding/uq/coverage_fixed_truth/score_coverage.py"):
            self.assertEqual(c["code_sha256"][name], sha((v.REPO / name).read_bytes()))
        r = json.loads(out["readout.json"])
        self.assertEqual((r["reading"]["joint_coverage"], r["joint"]["own"]["g18"]["conditioning"]["holds"]), ("not evaluated", False))      # 24 replicas

        # one tune by plain sums over the made-up histograms
        rows = {k: R.rows_of(out[f"bins-{k}.tsv"].encode()) for k in v.EDGE_SETS}
        w = s1.flux_weights(v.REPO / R.PINS["flux_constraint"][0])
        w = w / w.sum()
        two = R.rows_of((self.d / "bins_AR23.tsv").read_bytes())
        for edges, pt in (("own", v.FINE[0]), ("published", v.PUBLISHED_PT)):
            for i in (0, 60, 130, 204):
                row, (r0, q) = rows[edges][i], divmod(int(self.cells[i]), 16)
                at = [k for k in range(17) if pt[r0] <= v.UNION[0][k] < pt[r0 + 1]]
                vol = v.VOLUME.reshape(v.SHAPE)[at, q]

                def x(name, key="X"):
                    f = self.scale.get(name)
                    a = self.hist[name][key][at, q] * vol
                    return float(a.sum() if f is None else (a.sum(axis=(1, 2, 3)) * f[PARENT[at]]).sum())
                X, T = (np.array([x(f"ll5d_ar23_toy_all_{s}", k) for s in TOYS["ar23"]]) for k in "XT")
                c, F = x("ll5d_ar23_central_T"), x("data_b-_j-.union.npz")
                var = (0.014 * c) ** 2 + np.var([x(f"ll5d_ar23_stat_{b}") for b in range(1, N_STAT + 1)], ddof=1)
                var += sum((x(f"L-5D-PV_e_{g}.union.npz") / x("L-5D-PV_e_tune_v1.union.npz") - 1) ** 2 for g in R.VERTICES) * c ** 2
                for b, n in BANDS.items():
                    B, p = np.array([x(f"ll5d_ar23_block_{b}_{k}") for k in range(n)]), (w if b == s1.FLUX else np.full(n, 1 / n))
                    var += p @ (B - p @ B) ** 2
                shift = {}
                for b in s1.LATERAL_BANDS:
                    k = int(np.argmax(np.abs(self.delta[b])))
                    shift[b] = np.sign(self.delta[b][k]) * (x(f"lat_{b}_1_b-_j-.union.npz") - x(f"lat_{b}_0_b-_j-.union.npz")) / 2 * c / F
                    var += shift[b] ** 2
                d = [self.draws[f"ll5d_ar23_toy_all_{s}"] for s in TOYS["ar23"]]
                E = np.array([(a + sum(e["lateral_s"][b] * shift[b] for b in shift)) * (1 + 0.014 * e["normalization_z"]) for a, e in zip(X, d)]) - T
                want = {"bias": (X - T).mean() / T.mean(), "spread": E.std(ddof=1) / T.mean(), "sigma": var ** 0.5 / T.mean(),
                        "noise_free_bias": c / x("ll5d_ar23_central_T", "T") - 1, "covered": (np.abs(E) <= var ** 0.5).sum()}
                for k, y in want.items():
                    self.assertAlmostEqual(float(row[f"ar23_{k}"]), y, delta=1e-9 * abs(y) + 1e-13, msg=(edges, i, k))
                self.assertEqual(float(row["pt_low"]), pt[r0])
                if edges == "own":
                    self.assertEqual([row[f"ar23_2d_{k}"] for k in ("bias", "bias_se", "spread")], [repr(float(two[i][k])) for k in ("bias", "bias_se", "spread")])
        self.assertEqual(sum(r["judged"] == "no" for r in rows["own"]), 7)
        self.assertEqual({r["accuracy"] for r in rows["own"] if r["judged"] == "no"}, {"not judged"})
        self.assertNotIn("judged", rows["published"][0])
        with self.assertRaises(v.Stop):
            R.run(mock.Mock(out=self.d / "out"))               # one run into one directory

    def test_control_2_stops_before_a_rerun_is_read(self):
        for t in v.TUNES:
            good = json.loads(Path(self.pins[f"readout_{t}"][0]).read_text())["evaluations"][f"{t}/all"]["grade"]
            for change in ({"counts": [good["counts"][0] + 1, *good["counts"][1:]]}, {"joint_count": good["joint_count"] + 1}):
                pins = {}
                self.readout(t, {**good, **change}, pins)
                with mock.patch.object(R, "read_all", side_effect=AssertionError("a rerun was read")), mock.patch.object(R, "half_2d", side_effect=AssertionError("the 2D half was opened")):
                    self.stops(f"control 2: .* at {t}", pins=pins)

    def test_the_2d_half_is_opened_last(self):
        with mock.patch.object(v, "control4", side_effect=v.Stop("control 4: planted")), mock.patch.object(R, "half_2d", side_effect=AssertionError("opened")):
            self.stops("control 4")

    def test_a_changed_file_stops(self):
        for p in (self.d / "reruns/run/ll5d_g18_stat_3/ll5d_g18_stat_3.npz", self.d / "reruns/run/ll5d_ar23_block_Flux_1/ensemble-union/ll5d_ar23_block_Flux_1.union.npz",
                  self.d / "originals/ll5d_ar23_stat_2.npz", self.d / "s1.npz", self.d / "bins_G18.tsv"):
            keep = p.read_bytes()
            p.write_bytes(keep + b"x")
            self.stops("control 1: .* not at its sha256")
            p.unlink()
            self.stops("cannot be read", jobs=2)
            p.write_bytes(keep)

    def test_a_wrong_path_stops_at_the_start(self):
        with mock.patch.object(R, "reported", side_effect=AssertionError("something was read")):
            self.stops("no-folder is not a folder", out=self.d / "no-folder/out")
            for k in ("reruns", "originals", "s1-assembly", "half2d"):
                self.stops("cannot be read", **{k: self.d / "nowhere"})

    def test_the_checkout_is_checked_before_anything_is_read(self):
        with mock.patch.object(R, "reported", side_effect=AssertionError("something was read")):
            with mock.patch.object(type(self), "changed_files", [" M a.py", " M b.py"]):
                self.stops("2 tracked files of this checkout are changed")
            with mock.patch.object(R, "git", side_effect=subprocess.CalledProcessError(128, "git")):
                self.stops("CalledProcessError at mock.py")

    def test_a_failure_while_writing_leaves_no_output(self):
        real = open

        def full_disk(path, mode="r", *a, **k):
            if str(path).endswith("readout.json") and mode == "x":
                real(path, mode).close()
                raise OSError(28, "No space left on device")
            return real(path, mode, *a, **k)
        with mock.patch.object(R, "open", full_disk, create=True):
            self.stops("OSError at test_v2_covcmp_run.py")

    def test_a_killed_worker_stops_the_run(self):
        victim = f"ll5d_ar23_toy_all_{TOYS['ar23'][3]}"
        with mock.patch.object(R, "_task", KillAt(victim)):
            self.stops("BrokenProcessPool at ", jobs=2)

    def test_an_unexpected_error_is_one_stop_line_without_its_text(self):
        for e in (v.null.Refusal("secret 0.123"), SystemExit("secret 0.123"), ZeroDivisionError("secret 0.123")):
            with mock.patch.object(R, "reported", side_effect=e):
                rc, log = self.go("stopped")
            self.assertEqual((rc, log.count("\n")), (3, 1))
            self.assertRegex(log, f"^STOP {type(e).__name__} at mock.py:")
            self.assertNotIn("secret", log)
            self.assertFalse((self.d / "stopped").exists())

    def test_the_minos_factor_belongs_to_its_endpoint(self):
        for i, want in ((0, np.linspace(0.9, 1.1, 14)), (1, np.linspace(1.1, 0.95, 14))):
            np.testing.assert_array_equal(self.scale[f"lat_{s1.MINOS}_{i}_b-_j-.union.npz"], want)

    def test_a_file_that_is_not_the_member(self):
        toy = f"ll5d_g18_toy_all_{TOYS['g18'][2]}"
        x = self.hist["ll5d_g18_stat_2"]["X"].copy()
        x[3, 3, 3, 3, 3] *= 1 + 1e-9
        for name, change, word in (("ll5d_g18_stat_2", {"side": {"union_xsec": x}}, "control 3"), ("ll5d_g18_stat_2", {"meta": {"bootstrap_seed": 3}}, "bootstrap_seed"),
                                   (toy, {"meta": {"reading": "minus2"}}, "reading"), ("ll5d_ar23_seed_T", {"meta": {"estimator_seed": 42}}, "estimator_seed"),
                                   ("ll5d_g18_stat_2", {"definition": "139"}, "not of this product at 135"), ("ll5d_g18_stat_2", {"product": "other.npz"}, "not of this product"),
                                   ("ll5d_g18_stat_2", {"product_identity_sha256": "0" * 64}, "not made with this product"),
                                   ("ll5d_g18_stat_2", {"meta": {"input_npz_sha256": "b" * 64}}, "not made from the 135"),
                                   ("data_b-_j-.union.npz", {"meta": {"input_npz_sha256": "b" * 64}}, "data_.* not made from the 135"),
                                   ("L-5D-PV_e_gibuu.union.npz", {"meta": {"input_npz_sha256": "b" * 64}}, "gibuu.* not made from the 135"),
                                   ("lat_BeamAngleX_0_b-_j-.union.npz", {"meta": {"input_npz_sha256": s1.INPUT_NPZ_SHA256}}, "share an input"),
                                   ("lat_Muon_Energy_MINOS_1_b-_j-.union.npz", {"normalization": {"flux_cv_sha256": "0" * 64}}, "another flux"),
                                   (toy, {"meta": {"draw": {"lateral_s": {}, "normalization_z": 0.0}}}, "recorded draw"),
                                   ("ll5d_ar23_seed_T", {"arrays": {"xsec_flat": fine_of(self.hist["ll5d_g18_stat_2"]["X"])}, "side": {"union_xsec": self.hist["ll5d_g18_stat_2"]["X"]}}, "seeds 42 and 45")):
            with self.subTest(name, word=word):
                self.stops(word, pins=self.changed(name, **change))
                self.doCleanups()
        self.assertEqual(self.go("clean")[0], 0)

    def test_the_tables(self):
        for k in ("union", "product"):
            pins = {}
            self.write_table(k, self.rows[k][1:], pins)
            self.stops("exactly the members", pins=pins)
            self.write_table(k, [*self.rows[k][1:], self.rows[k][1]], pins)
            self.stops("exactly the members", pins=pins)
        rows = [list(r) for r in self.rows["product"]]
        rows[0][3], rows[1][3] = rows[1][3], rows[0][3]
        pins = {}
        self.write_table("product", rows, pins)
        self.stops("not a pair", pins=pins)
        # two members' rows exchanged in both tables
        pins, (a, b) = {}, (f"lat_BeamAngleX_{i}_b-_j-.union.npz" for i in (0, 1))
        for k in ("union", "product"):
            self.write_table(k, [[{a: b, b: a}.get(r[0], r[0]), *r[1:]] for r in self.rows[k]], pins)
        self.stops("another member's name", pins=pins)


class Joint(World):
    def test_enough_replicas_give_a_joint_coverage(self):
        """In memory, with 260 replicas: the joint counts are made, and rule (c) decides."""
        rng = np.random.default_rng(5)
        c16 = {w: np.ones(205 if w != "cells" else 16) for w in R.PLACES}
        with mock.patch.object(R, "N_STAT", 260):
            got = {}
            for name in R.expected():
                e = 0.05 * rng.normal(size=205)
                if "_seed_" in name:
                    e = got[name.replace("_seed_", "_central_")]["e"]
                place = lambda x: {w: c16[w] * (1 + x[:c16[w].size]) for w in R.PLACES}  # noqa: E731
                got[name] = {"e": e, "X": place(e), "T": place(np.zeros(205)), "draw": self.draws.get(name)}
            two = {t: {"bias": np.zeros(205), "bias_se": np.full(205, 0.001), "spread": np.ones(205)} for t in v.TUNES}
            m, _ = R.measure(got, np.ones(3), dict.fromkeys(s1.LATERAL_BANDS, 1), self.cells, lambda: two)
        own = m["bins"]["own"]["g18"]
        self.assertTrue(own["conditioning"]["holds"])
        self.assertIn(m["reading"]["joint_coverage"], ("low", "not low"))
        r = R.readout(m, self.cells)
        self.assertEqual((r["joint"]["published"]["ar23"]["seed"], r["joint"]["own"]["g18"]["vectors"]), (4_850_220, 3000))
        self.assertIsInstance(r["joint"]["own"]["g18"]["covered"], int)


class Rules(World):
    """The declared rules from end to end on planted biases, redone with scipy from the written tables alone."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        full = {t: range(x.start, x.start + v.N_PSEUDO) for t, x in TOYS.items()}
        for k, x in (("TOYS", full), ("N_STAT", 260)):
            cls.enterClassContext(mock.patch.object(R, k, x))

    def made(self, seed, size):
        """In memory: two sets of edges that differ in the 96 changed bins, and planted biases and widths that put many bins near the rules' limits."""
        rng, same = np.random.default_rng(seed), v.same_edges(self.cells)
        level = {"own": np.linspace(1, 3, 205), "cells": np.ones(16)}
        level["published"] = np.where(same, level["own"], 5.0)
        plant = {w: rng.normal(size=205) * 0.07 * size for w in ("own", "published")}
        plant["published"] = np.where(same, plant["own"], plant["published"])
        width, got = np.linspace(0.05, 0.3, 205) * size, {}
        if size == 1.0:
            width[~v.judged(self.cells)] = 2.0                  # the seven bins that are not judged cover far too little, and must not be named

        def places(error, bias=False, wide=1.0):
            e = {"own": error[0], "published": np.where(same, error[0], error[1])}
            out = {w: level[w] * (1 + wide * e[w] + bias * plant[w]) for w in e}
            return {**out, "cells": 1 + 0.05 * error[0][:16]}
        for name in R.expected():
            toy = "_toy_" in name
            e = got[name.replace("_seed_", "_central_")]["e"] if "_seed_" in name else rng.normal(size=(2, 205)) * (1 if toy else 0.05)
            draw = {"lateral_s": {b: int(rng.choice([-1, 1])) for b in s1.LATERAL_BANDS}, "normalization_z": float(rng.normal())} if toy else None
            got[name] = {"e": e, "X": places(e, toy, width if toy else 1.0), "T": places(0 * e), "draw": draw}
        two = {t: {"bias": plant["own"][::-1] + 0.005 * rng.normal(size=205), "bias_se": np.full(205, 0.004), "spread": np.full(205, 0.1)} for t in v.TUNES}
        m, _ = R.measure(got, np.ones(3), dict.fromkeys(s1.LATERAL_BANDS, 1), self.cells, lambda: two)
        return m, R.rows_of(R.table(m, self.cells, "own").encode()), R.readout(m, self.cells)

    def test_every_word_bin_and_verdict(self):
        from scipy.stats import binom
        m, rows, r = self.made(7, 1.0)
        x = lambda row, k: float(row[k])  # noqa: E731
        seven = [row for row in rows if row["judged"] == "no"]
        self.assertEqual(len(seven), 7)
        self.assertTrue(all(binom.cdf(int(row["g18_covered"]), 300, x(row, "g18_target_used")) < 0.025 / 198 for row in seven))
        want = {"less accurate": [], "more accurate": [], "low": []}
        size = {"less accurate": [], "more accurate": []}
        differs, fractions = 0, []
        for row in rows:
            if row["judged"] == "no":
                continue
            votes, low, plain_low = [], False, False
            for t in ("g18", "ar23"):
                d = abs(x(row, f"{t}_bias")) - abs(x(row, f"{t}_2d_bias"))
                limit = max(0.25 * x(row, f"{t}_sigma"), 3 * (x(row, f"{t}_bias_se") ** 2 + x(row, f"{t}_2d_bias_se") ** 2) ** 0.5)
                votes.append(1 if d > limit else -1 if -d > limit else 0)
                p, n = x(row, f"{t}_target"), int(row[f"{t}_covered"])
                self.assertAlmostEqual(x(row, f"{t}_target_used"), max(0, p - 3 * (p * (1 - p) / 3000) ** 0.5), delta=1e-12)
                low |= bool(binom.cdf(n, 300, x(row, f"{t}_target_used")) < 0.025 / 198)
                plain_low |= bool(binom.cdf(n, 300, p) < 0.025 / 198)
            word = {(1, 1): "less accurate", (-1, -1): "more accurate"}.get(tuple(votes), "no difference seen")
            self.assertEqual((row["accuracy"], row["coverage"]), (word, "low" if low else "not low"), row["cell"])
            differs += low != plain_low
            for k in size:
                if word == k:
                    want[k].append(int(row["cell"]))
                    size[k] += [abs(abs(x(row, f"{t}_bias")) - abs(x(row, f"{t}_2d_bias"))) for t in ("g18", "ar23")]
            if low:
                want["low"].append(int(row["cell"]))
                fractions += [int(row[f"{t}_covered"]) / 300 for t in ("g18", "ar23")]
        self.assertTrue(all(len(x) > 5 for x in want.values()) and differs > 0, (list(map(len, want.values())), differs))      # the test can see each outcome
        says = r["reading"]
        self.assertEqual((says["less_accurate"], says["more_accurate"], says["low_coverage"]), tuple(want.values()))
        self.assertAlmostEqual(says["largest_difference_less"], max(size["less accurate"]), delta=1e-15)
        self.assertAlmostEqual(says["largest_difference_more"], max(size["more accurate"]), delta=1e-15)
        self.assertEqual((says["more_than_one_fifth"], says["lowest_fraction"]), (len(want["less accurate"]) > 39, min(fractions)))

    def test_the_joint_verdict(self):
        from scipy.stats import binom
        seen = set()
        for size in (0.05, 1.0):
            _, _, r = self.made(8, size)
            j = r["joint"]["own"]
            low = any(binom.cdf(j[t]["covered"], 300, j[t]["target_used"]) < 0.025 for t in ("g18", "ar23"))
            self.assertEqual(r["reading"]["joint_coverage"], "low" if low else "not low")
            seen.add(low)
        self.assertEqual(seen, {True, False})
        with mock.patch.object(v, "rule_c", return_value="low") as rule:                 # and it gets our own bins' counts, and the target less three errors
            _, _, r = self.made(8, 0.12)
        j = r["joint"]["own"]
        self.assertNotEqual([j[t]["covered"] for t in v.TUNES], [r["joint"]["published"][t]["covered"] for t in v.TUNES])
        self.assertEqual([dict(x) for x in rule.call_args.args], [{t: j[t][k] for t in v.TUNES} for k in ("covered", "target_used")])
        self.assertTrue(all(j[t]["target_used"] < j[t]["target"] for t in v.TUNES))


class Pins(unittest.TestCase):
    def test_the_committed_files_and_the_real_members(self):
        """Every pinned file of the repository is at its sha256; the tables hold exactly the declared members; the classes are PASS."""
        files = R.Files()
        for k in R.PINS:
            files.repo(k)
        ms = R.members(files, Path("/x"))
        self.assertEqual((len(ms), len(R.expected())), (4969, 4969))
        self.assertEqual(ms["ll5d_g18_central_T"]["union"][0].count("/x/ensemble-ll5d-"), 1)
        self.assertEqual(set(R.check_verdicts(files)), {m["source"] for m in ms.values()} - {"rerun-supp", "new-supp"})
        listed = (v.REPO / R.PINS["file_list"][0]).read_text()
        for s in (R.S1_ASSEMBLY, *(R.PINS[k][1] for k in ("union", "product", "originals", "flux_constraint", "cmodel_5d", "h2_definition", "minos"))):
            self.assertIn(s, listed)
        names = {r["name"].removesuffix(".npz") for r in R.rows_of(files.repo("originals"))}
        want = {n for n, s in R.expected().items() if n.startswith("ll5d_") and (s["role"] != "stat" or int(s["item"]) <= R.N_STAT_LL5D)}
        self.assertEqual((len(names), names), (1054, want))
        readme = (v.REPO / R._HERE / "half2d/README.md").read_text()
        for name, s in R.HALF2D.values():
            self.assertIn(f"| `{name}` | `{s}` |", readme)
        for says in ({"verdict": "FAIL"}, ["main: FAIL"]):
            k = "rerun" if isinstance(says, dict) else "laterals135"
            with mock.patch.dict(R.VERDICTS, {k: (*R.VERDICTS[k][:2], says)}), self.assertRaisesRegex(v.Stop, "no PASS verdict"):
                R.check_verdicts(files)

    def test_the_declared_counts(self):
        self.assertEqual((R.N_VECTORS, {t: len(x) for t, x in R.TOYS.items()}), (2_000_000, dict.fromkeys(v.TUNES, v.N_PSEUDO)))


if __name__ == "__main__":
    unittest.main()
