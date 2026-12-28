"""The runs that explain the coverage test at 139.57 MeV: why139.py (list and runner), drive_why139.py (node driver) and class_why139.py (check and class verdict),
over made-up files. The unfolding itself runs only in RealWriter, which needs ROOT and LightGBM and is skipped without them.

    python3 -B nd-unfolding/tests/test_why139.py [Changes|AccessTimes|RealCommand|RealWriter|List|Driver|Class ...]
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_ens_ll5d_139 as te  # noqa: E402  (sets the import paths)
import test_fd_1b as t1b  # noqa: E402
import test_ll5d139 as t5  # noqa: E402
import test_ll5d as tl  # noqa: E402
import test_ll5d_b as tb  # noqa: E402
import test_launch139 as tl139  # noqa: E402
from test_launch139 import CODE, c139, fake_member, sha  # noqa: E402
from test_ll5d139 import bd, ll5d, ll5d_b, mc, toys  # noqa: E402

import ens_capture as cap  # noqa: E402
import ensemble_common as ec  # noqa: E402
import s5e_candidate  # noqa: E402
import s5p_numerics  # noqa: E402
import table139 as t139  # noqa: E402
import why139 as w  # noqa: E402

MODS = {"ll5d_b": ll5d_b, "mc": mc}
TOY = f"all_{bd.TOY_SEEDS['g18'][0]}"


def fake_call(out: Path, c: dict, t: dict, s: dict, node: str, job: str, *, value: float = 0.0, argv=None, rec=None, mine=None, meta=None, after=None, link=None, code=CODE) -> None:
    """The files of one finished call. A product's made-up arrays depend on its name only (and ``value``), as fake_member's do."""
    (out / "ensemble-union").mkdir(parents=True)
    stem, files, side = f"RUN-{c['truth']}-{c['role']}-{job}-{os.getpid()}", {}, []
    for m in w.members(c):
        rng = np.random.default_rng(int(sha(m["name"].encode())[:8], 16))
        head = {**c139.expected_meta(m), "input_npz_sha256": t["input_npz_sha256"], "pins_sha256": t["world"]["pins"]["sha256"], "slurm_job": job, "seconds_unfold": rng.random(),
                "iters": int(c["kind"]) if c["kind"].isdigit() else 5, **({} if c["kind"] == "same" else {"why139": c["kind"]}), **({"C": {"draw": {"flux": 1}}, "A": {"universes": []}}.get(c["kind"], {})),
                **(meta or {})}
        arrays = {"hist": rng.random(16) + value, "meta": np.array(json.dumps(head))}
        np.savez(out / m["product"], **arrays)
        union = f"ensemble-union/{m['name']}.union.npz"
        np.savez(out / union, a=rng.random(9), meta=np.array(json.dumps({"definition": "139", "product_identity_sha256": link or ec.product_identity_sha256(arrays)})))
        side.append({"product": m["product"], "controls": {k: {"pass": True} for k in (*c139.RESULT, *c139.TRUTH)}})
        files.update({f: ec.sha256_file(out / f) for f in (m["product"], union)})
    r = {"verdict": "PASS", "definition": "139", "refused": None, "writer_rc": 0, "route": c["route"], "node": node, "slurm_job": job,
         "writer_argv": argv or t139.writer_argv(t["world"], w.as_member(c), out), "roster_sha256": s["roster_sha256"], "input_manifest_sha256": t["world"]["inputs"]["sha256"],
         "binding": {"definition": "139", "pins_file_sha256": t["pins"]["sha256"], "declaration_sha256": bd.DECLARATION_SHA256}, "side_files": side, **code, **(rec or {})}
    f = f"ensemble-union/{stem}.json"
    (out / f).write_text(json.dumps(r))
    files[f] = ec.sha256_file(out / f)
    done = out / f"{stem}.done"
    done.write_text(json.dumps({"verdict": "PASS", "products": files, "run_record": f}))
    (out / f"{stem}.l139-after.json").write_text(json.dumps({"pass": True, "done_sha256": ec.sha256_file(done), **(after or {})}))
    (out / f"{stem}.why139.json").write_text(json.dumps({
        "schema": w.SCHEMA_RUN, "done": done.name, "done_sha256": ec.sha256_file(done), "kind": c["kind"], "items": c["items"], "why139_sha256": "c" * 64, **(mine or {})}))


def stand_in(argv: list[str]) -> int:
    """What the driver starts in place of ``python -B why139.py --kind ... run ...``."""
    t, s = (json.loads(Path(os.environ[k]).read_text()) for k in ("L139_TABLE", "L139_LIST"))
    wargv = argv[argv.index("--") + 1:]
    opt = lambda k: wargv[wargv.index(k) + 1]  # noqa: E731
    c = w.call(argv[argv.index("--kind") + 1], opt("--truth"), opt("--role"), opt("--items").split(","))
    what, _, whom = os.environ.get("L139_DO", "").partition("@")
    what = what if whom in ("", c["name"]) else ""
    if what == "dies":
        return 7
    fake_call(Path(opt("--out")), c, t, s, os.environ["SLURMD_NODENAME"], os.environ["SLURM_JOB_ID"], argv=wargv, value=1.0 if what == "differs" else 0.0)
    if what == "litter":
        for i in range(20):
            (Path(opt("--out")) / f"x{i}").write_text("x")
    return 9 if what == "rc" else 0


if sys.argv[1:2] == ["--stand-in-why"]:
    sys.exit(stand_in(sys.argv[2:]))

import class_why139 as cw  # noqa: E402
import drive_why139 as dw  # noqa: E402


class Changes(t5.Chain139):
    """Each kind against the writer's own product and experiment, in LL5D's made-up world."""

    def make(self, kind, role, item, name, fold=None):
        """(product's arrays, header, the experiment that was unfolded)"""
        out, seen = self.d139 / f"why-{name}", []

        def keep(exp, *a, **k):
            seen.append(exp)
            return (fold or tb.fake_unfold)(exp, *a, **k)
        a = self.args(truth="g18", role=role, items=item, out=out, threads=1, clip_prep=None, expect_clip_prep_sha256=None)
        with self.bound("unfold"), tl.pristine_s5n(), contextlib.redirect_stdout(io.StringIO()), (w.changed(MODS, kind) if kind else contextlib.nullcontext()):
            self.assertEqual(ll5d_b.run_unfold(a, unfold_fn=keep), 0)
        z = np.load(out / ll5d_b.product_name("g18", role, item))
        return {k: z[k] for k in z.files if k != "meta"}, json.loads(str(z["meta"])), seen[0]

    def equal(self, a, b, keys, yes=True):
        for k in keys:
            self.assertEqual(np.array_equal(np.asarray(a[k]), np.asarray(b[k])), yes, k)

    def test_same_changes_nothing(self):
        for role, item in (("central", "T"), ("toy", TOY)):
            a, ma, _ = self.make(None, role, item, f"plain-{role}")
            b, mb, _ = self.make("same", role, item, f"same-{role}")
            self.assertEqual(set(a), set(b))
            self.equal(a, b, a)
            own = {"slurm_job", "seconds_unfold", "peak_rss_kib", "seconds_load"}
            self.assertEqual({k: v for k, v in ma.items() if k not in own}, {k: v for k, v in mb.items() if k not in own})

    def test_only_the_number_of_iterations(self):
        for kind, want in (("10", 10), ("20", 20), ("same", 5)):
            got = []

            def one(exp, dtype, seed, threads, iters, unfold_fn=None):
                got.append(iters)
                return tb.fake_unfold(exp, threads)
            with mock.patch.object(s5p_numerics, "unfold_one", one):
                _, m, exp = self.make(kind, "central", "T", f"it-{kind}", fold=lambda exp, threads, seed=42: mc._unfold_s1(exp, threads, seed))
            self.assertEqual((got, m["iters"], m.get("why139")), ([want], want, None if kind == "same" else kind))
            self.equal(exp, self.make(None, "central", "T", f"it-plain-{kind}")[2], ("obs", "obs_counts", "w_truth", "w_reco", "denom_nd", "tmpl_w"))
        self.assertEqual(toys.ITERS, 5)

    def test_the_self_start_gives_the_truth_if_no_weight_changes(self):
        plain, _, before = self.make(None, "central", "T", "self-plain")
        got, m, exp = self.make("self", "central", "T", "self")
        self.assertEqual(m["why139"], "self")
        np.testing.assert_array_equal(got["xtrue_flat"], plain["xtrue_flat"])
        self.equal(exp, before, ("obs", "obs_counts", "tmpl_w", "MCgen", "MCreco", "pass_reco", "pass_truth", "flux"))
        self.equal(exp, before, ("w_truth", "w_reco"), False)
        ok = np.asarray(exp["pass_reco"], bool)                                # the data are this simulation's own events
        kept = mc.s5n_pseudo.fid_mask(np.asarray(exp["MCreco"])[ok], exp["edges"])
        np.testing.assert_allclose(np.asarray(exp["w_reco"])[ok][kept].sum(), exp["obs_counts"].sum() - self.background(before), rtol=1e-9)
        for e, want in ((exp, True), (before, False)):                         # s5c_unfold.unfold with a loop that changes no weight
            d = dict(e, measured=np.zeros((1, 5)), measured_weights=np.ones(1))
            s5c = mc.s5c_unfold
            rec = lambda kind, n, seed=None: None  # noqa: E731
            with mock.patch.object(s5c.onc, "omnifold_loop", lambda *a, **k: (None, np.ones(int(np.sum(e["pass_truth"]))))), \
                    mock.patch.object(s5c, "estimator_config", lambda extra, record: contextlib.nullcontext(record.append([])) ):
                xs, _ = s5c.unfold(d, "production", 42, 1, 5)
            self.assertEqual(np.allclose(xs.ravel(), plain["xtrue_flat"], rtol=1e-12, atol=0), want)

    def background(self, exp):
        """The background part of the noise-free data in the window: its template, which has the same weights."""
        return float(np.sum(exp["tmpl_w"]))

    def test_A_has_the_noise_and_no_variations(self):
        full, mf, ef = self.make(None, "toy", TOY, "A-plain")
        cent, _, _ = self.make(None, "central", "T", "A-central")
        got, m, exp = self.make("A", "toy", TOY, "A")
        self.assertEqual((m["why139"], m["reading"], m.get("draw"), m["universes"]), ("A", "all", None, []))
        x = cap.extraction_of("ll5d_b", {"role": "toy", "item": TOY, **m})     # what the capture reads from the header after the unfolding
        self.assertEqual((x["universes"], x["flux_universe"]), ([], None))
        np.testing.assert_array_equal(got["xtrue_flat"], cent["xtrue_flat"])
        self.assertFalse(np.array_equal(full["xtrue_flat"], cent["xtrue_flat"]))
        self.equal(exp, ef, ("w_truth", "w_reco", "denom_nd", "tmpl_w", "flux"))   # the same random weights of the simulated events
        self.assertTrue(np.array_equal(exp["obs_counts"], np.round(exp["obs_counts"])))
        with self.bound("unfold"), tl.pristine_s5n():
            s5e_candidate.install(toys.CONFIG)                                 # as ll5d_b.run_unfold does
            a = self.args(truth="g18", role="toy", items=TOY, out=self.d139, threads=1)
            world, _ = ll5d.load_world(a)
            want = toys.build_full(world["inputs"], world["bkg"], ll5d.truths_r(world, a.prep, ["g18"])[0]["g18"], np.ones(len(world["inputs"]["w_reco"])),
                                   np.ones(len(world["bkg"]["bkg_w"])), int(TOY[4:]), expectation=False)[0]
        self.equal(exp, want, ("obs", "obs_counts"))                           # the unvaried nature, with this pseudo-experiment's own random numbers

    def test_C_has_the_variations_and_no_noise(self):
        full, mf, ef = self.make(None, "toy", TOY, "C-plain")
        _, _, ec_ = self.make(None, "central", "T", "C-central")
        got, m, exp = self.make("C", "toy", TOY, "C")
        self.assertEqual((m["why139"], m["draw"], m["universes"], m["nature"]), ("C", mf["draw"], mf["universes"], mf["nature"]))
        self.equal(got, full, [k for k in full if k != "xsec_flat"])           # the same truth, and the same cut weights
        self.equal(exp, ec_, ("w_truth", "w_reco", "denom_nd", "tmpl_w", "flux"))  # the simulation without random weights
        self.assertFalse(np.array_equal(exp["obs_counts"], np.round(exp["obs_counts"])))
        self.assertFalse(exp["obs_counts"].shape == ec_["obs_counts"].shape and np.array_equal(exp["obs_counts"], ec_["obs_counts"]))
        self.assertLess(abs(exp["obs_counts"].sum() / ef["obs_counts"].sum() - 1), 5 / np.sqrt(ef["obs_counts"].sum()))

    def test_everything_is_put_back_after_an_error(self):
        real = ll5d_b.run_item
        with self.assertRaises(ZeroDivisionError), w.changed(MODS, "20"):
            self.assertEqual(toys.ITERS, 20)
            1 / 0
        self.assertEqual((toys.ITERS, ll5d_b.run_item is real), (5, True))
        with mock.patch.object(toys, "ITERS", 6), self.assertRaises(bd.Refusal), w.changed(MODS, "10"):
            pass
        with w.changed(MODS, "self"), self.assertRaises(bd.Refusal):
            ll5d_b.run_item(None, None, "toy", TOY)


class AccessTimes(unittest.TestCase):
    def test_a_plain_open_of_an_input_raises(self):
        """In a process of its own, because a hook can't be taken away again."""
        d = Path(os.path.realpath(te.tempfile.mkdtemp(prefix="why139-")))
        self.addCleanup(te.shutil.rmtree, d)
        (d / "in").mkdir()
        (d / "in/a.npy").write_bytes(b"x")
        (d / "one").write_bytes(b"x")
        (d / "other").write_bytes(b"x")
        (d / "link").symlink_to(d / "in")
        code = f"""
import os, sys
sys.path.insert(0, {str(Path(w.__file__).parent)!r})
import why139 as w, ens_capture as cap
from pathlib import Path
d = Path({str(d)!r})
w.guard([d / "link", d / "one"])
for p in ("in/a.npy", "link/a.npy", "one"):
    for f in (lambda q: open(q, "rb"), lambda q: q.read_bytes(), lambda q: os.open(q, os.O_RDONLY), lambda q: open(os.fsencode(q))):
        try:
            f(d / p)
        except w.bind139.Refusal as e:
            assert str(d) not in str(e)
        else:
            sys.exit("opened " + p)
    assert cap.read_bytes_noatime(d / p) == b"x"
assert (d / "other").read_bytes() == b"x"
print("GOOD")"""
        r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True)
        self.assertEqual(r.stdout, "GOOD\n", r.stderr[-2000:])


class RealCommand(te.CommandLine):
    """``why139.py --kind ... run ...`` in its own process, over LL5D's made-up world and a real producer checkout, up to the estimator."""

    @classmethod
    def setUpClass(cls):
        te.setUpModule()
        cls.addClassCleanup(te.tearDownModule)
        super().setUpClass()

    def argv(self, kind, role, items, out):
        o = super().options("g18", role, items, out)
        wargv = o[o.index("--") + 1:]
        roster = self.tmp / f"r-{out.name}.tsv"
        roster.write_text(f"# {ec.SCHEMA_ROSTER}\n" + "\t".join(ec.ROSTER_COLUMNS) + "\n" + "".join(
            "\t".join(["139", te.KLASS.get(role, "LL5D null roles"), "ll5d_b", f"ll5d_g18_{role}_{i}", cap.argv_sha256(wargv)]) + "\n" for i in items.split(",")))
        o[o.index("--roster") + 1], o[o.index("--expect-roster-sha256") + 1] = str(roster), te.digest(roster)
        return ["--kind", kind, *o]

    def dry(self, name, argv):
        return self.child(f"why-{name}", argv, {cap.DRY_RUN_ENV: "1"}, module="why139")

    def test_each_route_reaches_the_estimator_with_its_real_arguments(self):
        two = ",".join(f"all_{s}" for s in list(bd.TOY_SEEDS["g18"])[:2])
        for kind, role, items in (("same", "central", "T"), ("20", "central", "T"), ("self", "central", "T"), ("same", "toy", TOY), ("A", "toy", two), ("C", "toy", two)):
            with self.subTest(kind=kind, role=role):
                r = self.dry(f"{kind}-{role}", self.argv(kind, role, items, self.pw / f"w-{kind}-{role}"))
                self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-1500:])
                self.assertIn(f"DRY-RUN PASS reached-estimator writer=ll5d_b role={role} product=ll5d_g18_{role}_{items.split(',')[0]}.npz", r.stdout)

    def test_refusals(self):
        for name, argv, why in (("kind", self.argv("30", "central", "T", self.pw / "n1"), "usage"), ("role", self.argv("A", "central", "T", self.pw / "n2"), "not made from"),
                                ("role2", self.argv("self", "toy", TOY, self.pw / "n3"), "not made from"), ("stat", self.argv("same", "stat", "1", self.pw / "n4"), "not made from")):
            with self.subTest(name=name):
                r = self.dry(name, argv)
                self.assertEqual(r.returncode, te.e139.RC_STOP, r.stdout + r.stderr)
                self.assertRegex(r.stdout, why)
                self.assertNotIn("reached-estimator", r.stdout)

    test_the_real_record_has_the_fields_that_the_class_check_reads = None
    test_the_options = None
    test_the_step_runner_binds_proves_and_leaves_its_receipt = None


def has(*names) -> bool:
    return subprocess.run([sys.executable, "-c", "; ".join(f"import {x}" for x in names)], capture_output=True).returncode == 0


@unittest.skipUnless(has("ROOT", "lightgbm"), "needs ROOT and LightGBM")
class RealWriter(RealCommand):
    """Every kind once through its real command to the end: LL5D's writer, LightGBM, the capture with ROOT, and then the class check on what it left. The world is
    RealCommand's with our pT edges, which the capture asks for. After review's program of 28 December 2026, which found that A's products had no ``universes``."""

    @classmethod
    def setUpClass(cls):
        edges = [np.array(ec.OUR_PT), *t1b.EDGES[1:]]
        n = len(edges[0]) - 1

        def world(root):
            with mock.patch.multiple(t1b, EDGES=edges, SHAPE=(n, *t1b.SHAPE[1:])):
                x = t1b.World(root)
            z = dict(np.load(x.inputs))
            np.savez(x.inputs, **{**z, "flux": np.linspace(1e-4, 2e-4, n)})     # RealChain puts the background's link to this file right afterwards
            return x
        with mock.patch.object(tl, "ToyWorld", world):
            super().setUpClass()
        toy = [f"all_{s}" for s in list(bd.TOY_SEEDS["g18"])[:2]]
        cls.items = {"central": ["T"], "toy": toy}
        (cls.tmp / "real").mkdir()

    def one(self, kind, role, items):
        """(folder, arguments) of one finished call. No kind: LL5D's own launcher, as in the main run."""
        name = f"real-{kind or 'main'}-{role}"
        out = self.tmp / "real" / name                                          # not under the folder for dry runs
        a = self.argv(kind or "same", role, ",".join(items), out)
        r = self.child(name, a if kind else a[2:], module="why139" if kind else "ens_ll5d_139")
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-1500:])
        return out, a

    def test_every_kind_passes_to_the_end(self):
        load = lambda p: {k: v for k, v in np.load(p, allow_pickle=False).items()}  # noqa: E731
        main = {role: self.one(None, role, self.items[role][:1])[0] for role in ("central", "toy")}
        true = load(main["central"] / "ll5d_g18_central_T.npz")["xtrue_flat"]
        real = c139.expected_meta
        for kind, role in ((k, r) for k, roles in w.KINDS.items() for r in roles):
            with self.subTest(kind=kind, role=role):
                items = self.items[role][:1] if kind == "same" else self.items[role]
                out, a = self.one(kind, role, items)
                c, opt, wargv = w.call(kind, "g18", role, items), lambda o: a[a.index(o) + 1], a[a.index("--") + 1:]  # noqa: E731,B023
                p = {i: load(out / f"ll5d_g18_{role}_{i}.npz") for i in items}
                m = {i: json.loads(str(z["meta"])) for i, z in p.items()}
                h = m[items[0]]
                t = {"pins": {"sha256": opt("--expect-pins-sha256")}, "input_npz_sha256": h["input_npz_sha256"],
                     "world": {"pins": {"sha256": h["pins_sha256"]}, "inputs": {"sha256": opt("--expect-input-manifest-sha256")}}}
                with mock.patch.object(t139, "writer_argv", lambda *k: wargv), mock.patch.object(c139, "expected_meta", lambda x: {**real(x), "threads": 1}), \
                     mock.patch.object(cw.co, "original", lambda *k: (main[role], None)):                    # noqa: B023
                    got = cw.check_call(out, c, t, {"roster_sha256": opt("--expect-roster-sha256")}, "t", None)       # "same" is compared bit for bit here
                self.assertEqual(len(got["products"]), len(items))
                if kind == "A":
                    for i in items:
                        np.testing.assert_array_equal(p[i]["xtrue_flat"], true)
                        u = json.loads(str(load(out / f"ensemble-union/ll5d_g18_toy_{i}.union.npz")["meta"]))["normalization"]["extraction"]
                        self.assertEqual((u["source"], u["universes"], u["flux_universe"]), ("product-meta", [], None))

    test_each_route_reaches_the_estimator_with_its_real_arguments = None
    test_refusals = None


TABLE_SHA = "0a4f41762a11d5e14485d5b866e47c87fc5d24e922c41f4d73fdcd70bc009f20"      # the main run's


def real_table() -> dict:
    """The main run's own table, made again from the committed files. Its sum says that it is the same."""
    raw = (json.dumps(t139.build(t139.WORLD, bd.PINS)[0], indent=1, sort_keys=True) + "\n").encode()
    assert sha(raw) == TABLE_SHA, sha(raw)
    return json.loads(raw)


class Made(tl139.World):
    """The made-up table, its list, and the main run's four members that the controls are compared with."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.s, cls.sroster = w.build(cls.t, cls.t_sha)
        d = cls.dir / "why-tables"
        d.mkdir()
        cls.listf, cls.table = d / "why139.json", cls.tables / "table139.json"
        cls.listf.write_text(json.dumps(cls.s))
        (d / w.ROSTER).write_bytes(cls.sroster)
        cls.s_sha = ec.sha256_file(cls.listf)
        cls.main = cls.dir / "main-run"
        cls.main_run(cls.main, cls.s, cls.t, cls.t_sha)

    @staticmethod
    def main_run(main, s, t, t_sha):
        (main / "first").mkdir(parents=True)
        (main / "first" / "launch-run.json").write_text("{}")
        old = {m["name"]: m for c in cw.controls(s) for m in w.members(c)}
        real = c139.expected_meta
        for k, names in enumerate(t["tasks"]):
            if not set(names) & set(old):
                continue
            root, rows = main / "main" / f"task-{k}", {}
            for n in set(names) & set(old):
                with mock.patch.object(c139, "expected_meta", lambda m: {**real(m), "iters": 5}):        # as LL5D's writer says it
                    fake_member(root / n, old[n], t, f"n{k}", f"1{k}")
                rows[n] = {"product_sha256": ec.sha256_file(root / n / f"{n}.npz"), "union_sha256": ec.sha256_file(root / n / "ensemble-union" / f"{n}.union.npz")}
            (root / "launch-run.json").write_text(json.dumps({"schema": c139.SCHEMA_RUN, "pass": "main", "index": k, "table_sha256": t_sha, "verdict": "PASS",
                                                              "node": f"n{k}", "slurm_job": f"1{k}", "members": rows}))


class List(Made):
    def test_the_runs(self):
        r = self.s["runs"]
        self.assertEqual({k: [len(p) for p in v] for k, v in r.items()}, {"D": [10], "A": [8] * 5, "C": [8] * 5, **{f"{k}-{x}-more": [7, 7, 6] for k in "AC" for x in w.TUNES}})
        self.assertEqual([(c["kind"], c["truth"], c["role"]) for c in r["D"][0]],
                         [(k, x, "central") for k in ("20", "10", "self", "same") for x in w.TUNES] + [("same", x, "toy") for x in w.TUNES])
        for k in "AC":
            for x in w.TUNES:
                seeds = list(bd.TOY_SEEDS[x])
                got = lambda name: sorted(i for p in r[name] for c in p if c["truth"] == x for i in c["items"])  # noqa: E731,B023
                self.assertEqual(got(k), [f"all_{q}" for q in seeds[:100]])
                self.assertEqual(got(f"{k}-{x}-more"), [f"all_{q}" for q in seeds[100:200]])
                self.assertEqual({c["kind"] for p in r[k] for c in p}, {k})
        self.assertEqual(r["D"][0][-1]["items"], [f"all_{bd.TOY_SEEDS['ar23'][299]}"])

    def test_the_roster_has_each_calls_real_command(self):
        for c in (c for v in self.s["runs"].values() for p in v for c in p):
            want = cap.argv_sha256(t139.writer_argv(self.t["world"], w.as_member(c), "/another/folder"))
            for m in w.members(c):
                self.assertEqual(ec.roster_row(self.sroster, "139", "ll5d_b", m["name"], want)["class"], m["class"])

    def test_the_list_is_only_this_tables(self):
        self.assertEqual(w.read_list(self.listf, self.s_sha, self.t, self.t_sha), self.s)
        s = json.loads(self.listf.read_text())
        s["runs"]["A"][0][0]["kind"] = "C"
        f = self.new() / "x.json"
        f.write_text(json.dumps(s))
        for args in ((f, ec.sha256_file(f), self.t, self.t_sha), (self.listf, "0" * 64, self.t, self.t_sha), (self.listf, self.s_sha, self.t, "0" * 64)):
            with self.assertRaises(bd.Refusal):
                w.read_list(*args)

    def test_the_command_line_writes_both_files_once(self):
        out = self.new() / "made"
        with contextlib.redirect_stdout(io.StringIO()) as o:
            rc = [w.main(["list", "--table", f"{self.table}:{self.t_sha}", "--out", str(out)]) for _ in range(2)]
        said = json.loads(o.getvalue().splitlines()[0])
        self.assertEqual((rc, said["products"]["D"], said["products"]["A"], said["list_sha256"]), ([0, 2], 10, 200, ec.sha256_file(out / "why139.json")))
        self.assertEqual((out / w.ROSTER).read_bytes(), self.sroster)


class Driver(Made):
    def setUp(self):
        self.pw = self.new()
        self.python = self.dir / "python"
        self.python.write_text(f'#!/bin/sh\nshift\nexec "{sys.executable}" -B "{Path(__file__).resolve()}" --stand-in-why "$@"\n')
        self.python.chmod(0o755)
        self.srun = self.dir / "srun"
        self.srun.write_text('#!/bin/sh\n[ "$1 $2" = "--exact --job-name" ] || exit 77\nshift 3\nexec "$@"\n')
        self.srun.chmod(0o755)

    def drive(self, name, part=0, what="", rest=None, last="1000"):
        real, cwd, out = dw.parse, os.getcwd(), io.StringIO()

        def parse(argv):
            a = real(argv)
            a.srun, a.python, a.poll = [str(self.srun), "--exact"], str(self.python), 0.02
            return a
        env = {"SLURMD_NODENAME": "n1", "SLURM_JOB_ID": "100", "L139_TABLE": str(self.table), "L139_LIST": str(self.listf), "L139_DO": what}
        argv = ["--name", name, "--part", str(part), "--pw", str(self.pw), "--wrapper", str(self.repo), "--producer", "/producer", "--main", str(self.main),
                "--table", f"{self.table}:{self.t_sha}", "--list", f"{self.listf}:{self.s_sha}", "--last-start", last, *(["--rest", str(rest)] if rest else [])]
        try:
            with mock.patch.object(dw, "parse", parse), mock.patch.object(dw.d139, "deploy", lambda a: {"made-up": True}), mock.patch.dict(os.environ, env), \
                    contextlib.redirect_stdout(out):
                rc = dw.main(argv)
        finally:
            os.chdir(cwd)
            w._GUARDED.clear()
        self.said = out.getvalue()
        return rc

    def rec(self, name):
        return json.loads((self.pw / "why" / name / "launch-run.json").read_text())

    def test_D_then_a_part_of_A_a_crash_and_the_rest(self):
        self.assertEqual(self.drive("A"), 2)                                                   # no controls yet
        self.assertIn("controls of D are not good", self.said)
        self.assertEqual(self.drive("D"), 0, self.said)
        r = self.rec("D-0")
        self.assertEqual((r["verdict"], len(r["members"]), r["main_run"]), ("PASS", 10, self.main.name))
        self.assertEqual(self.drive("D"), 2)                                                   # once
        self.assertEqual(self.drive("A", 5), 2)                                                # there is no such part
        self.assertEqual(self.drive("A", rest=5), 2)
        self.assertIn("A has not run", self.said)
        n = self.s["runs"]["A"][3][2]["name"]
        self.assertEqual(self.drive("A", 3, what=f"rc@{n}"), 1)                                # it passed every check and then crashed: the others count
        self.assertEqual([k for k, x in self.rec("A-3")["members"].items() if x["verdict"] != "PASS"], [n])
        for k in (0, 1, 2):
            self.assertEqual(self.drive("A", k), 0, self.said)
        self.assertEqual(self.drive("A", rest=1), 2)                                           # part 4 never started: nine calls, two nodes
        self.assertIn("take 2 nodes and not 1", self.said)
        self.assertEqual([self.drive("A", k, rest=2) for k in (0, 1)], [0, 0], self.said)
        self.assertEqual({x for k in (0, 1) for x in self.rec(f"A-rest-{k}")["members"]}, {n, *(c["name"] for c in self.s["runs"]["A"][4])})
        self.assertEqual(self.drive("A", 0, rest=2), 2)                                        # once
        done, failed = cw.verify(self.pw, "A", self.main, self.t, self.t_sha, self.s, self.s_sha, {k: CODE[k] for k in CODE})
        self.assertEqual((len(done), failed), (44, []))

    def test_a_control_that_differs_stops_the_other_runs(self):
        self.assertEqual(self.drive("D", what="differs@same-g18"), 1)
        x = self.rec("D-0")["members"]
        self.assertIn("differs from the main run", x["same-g18"]["why"])
        for name in ("A", "C", "A-g18-more"):
            self.assertEqual(self.drive(name), 2)
            self.assertIn("['same-g18'", self.said)

    def test_nothing_starts_late_or_after_a_failure(self):
        self.assertEqual(self.drive("D", last="-1"), 1)
        self.assertEqual({(v["why"], v["may_run_again"]) for v in self.rec("D-0")["members"].values()}, {("not started: no time left", True)})
        self.pw = self.new()
        self.assertEqual(self.drive("D", what="dies@self-g18"), 1)
        self.assertFalse(self.rec("D-0")["members"]["self-g18"]["may_run_again"])
        self.assertEqual(self.drive("D", rest=1), 2)
        self.assertIn("Stop and ask the director", self.said)

    def test_the_inputs_are_read_without_moving_their_access_times(self):
        """Every open of an input in the driver's own process has O_NOATIME, and drive139's first pass would be stopped."""
        seen, real = [], os.open
        inputs = [os.path.realpath(p) for p in w.inputs_of(self.t["world"])]

        def watch(path, flags, *a, **k):
            if any(os.path.realpath(path).startswith(i) for i in inputs):
                seen.append(bool(flags & os.O_NOATIME))
            return real(path, flags, *a, **k)
        with mock.patch.object(os, "open", watch):
            self.assertEqual(self.drive("D"), 0, self.said)
        self.assertGreaterEqual(len(seen), 7)
        self.assertTrue(all(seen))
        self.pw = self.new()
        with mock.patch.object(dw, "first", dw.d139.first):
            self.assertNotEqual(self.drive("D"), 0)
        self.assertIn("moves its access time", (self.pw / "first/launch-run.json").read_text())

    def test_the_calls_go_through_the_check_of_protected_paths_first(self):
        with mock.patch.object(dw.d139, "no_blinded", side_effect=bd.Refusal("a protected path")) as f:
            self.assertEqual(self.drive("D"), 2)
        cmds, reads = f.call_args.args[:2]
        self.assertEqual(set(cmds), {c["name"] for c in self.s["runs"]["D"][0]})
        self.assertIn(str(self.main), reads)
        self.assertFalse((self.pw / "why/D-0/logs").exists())

    def test_too_many_files(self):
        self.assertEqual(self.drive("D", what="litter"), 1)
        self.assertIn("over the cap", self.rec("D-0")["why"])

    def test_the_login_asks_the_same(self):
        self.assertEqual(self.drive("D"), 0, self.said)
        self.assertEqual(self.drive("A", 0), 0, self.said)
        o = ["--pw", str(self.pw), "--table", f"{self.table}:{self.t_sha}", "--list", f"{self.listf}:{self.s_sha}"]
        for name, more, rc, said in (("A", [], 0, "[8, 8, 8, 8, 8]"), ("A", ["--rest", "4"], 0, "[8, 8, 8, 8]"), ("A", ["--rest", "3"], 2, "take 4 nodes and not 3"),
                                     ("C", ["--rest", "5"], 2, "C has not run"), ("B", [], 2, "no run B")):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(dw.main(["ok", "--name", name, *o, *more]), rc)
            self.assertIn(said, out.getvalue())


class Class(Made):
    """The check at home over made-up runs D and C, and one fault at a time."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.run_ = cls.dir / "whole"
        cls.node(cls.run_, "D", 0)
        for k in range(5):
            cls.node(cls.run_, "C", k)
        cls.mainclass = cls.dir / "class.json"
        cls.mainclass.write_text(json.dumps({"schema": c139.SCHEMA, "verdict": "PASS", "table_sha256": cls.t_sha, "code": CODE}))

    @classmethod
    def node(cls, run, name, k, edit=lambda c: {}, calls=None):
        root, rows = run / "why" / f"{name}-{k}", {}
        for c in calls or cls.s["runs"][name][k]:
            fake_call(root / c["name"], c, cls.t, cls.s, f"n{name}{k}", f"7{k}", **edit(c))
            done = json.loads(next((root / c["name"]).glob("RUN-*.done")).read_text())["products"]
            of = lambda m, x: done[m["product"] if x == "products" else f"ensemble-union/{m['name']}.union.npz"]  # noqa: E731
            rows[c["name"]] = {"verdict": "PASS", **{x: {m["product"]: of(m, x) for m in w.members(c)} for x in ("products", "unions")}}
        head = {"schema": c139.SCHEMA_RUN, "pass": f"why-{name}", "index": k, "table_sha256": cls.t_sha, "list_sha256": cls.s_sha, "node": f"n{name}{k}", "slurm_job": f"7{k}"}
        (root / "rows.jsonl").write_text("".join(json.dumps(x) + "\n" for x in (head, *({"name": n, **x} for n, x in rows.items()))))

    def check(self, run, name):
        d = self.new()
        argv = ["--run", str(run), "--name", name, "--table", f"{self.table}:{self.t_sha}", "--list", f"{self.listf}:{self.s_sha}",
                "--main-class", f"{self.mainclass}:{ec.sha256_file(self.mainclass)}", "--main-run", str(self.main), "--out", str(d / "v.json")]
        with contextlib.redirect_stdout(io.StringIO()):
            rc = cw.main(argv)
        return rc, json.loads((d / "v.json").read_text()) if (d / "v.json").exists() else None

    def test_whole_runs(self):
        for name, calls, products in (("D", 10, 10), ("C", 44, 204)):
            rc, v = self.check(self.run_, name)
            self.assertEqual((rc, v["verdict"], v["failed"], len(v["calls"]), sum(len(c["products"]) for c in v["calls"].values()), v["controls_equal"]),
                             (0, "PASS", [], calls, products, 4))
            for n, c in v["calls"].items():
                for p, x in c["products"].items():
                    self.assertEqual(ec.sha256_file(self.run_ / c["folder"] / p), x)
        self.assertEqual(self.check(self.run_, "A")[1]["failed"][-1][:31], "40 calls have not passed: ['A-g")
        self.assertEqual(self.check(self.run_, "B"), (2, None))
        self.assertEqual(len(cw.reads(self.t, self.s)), 8 + len({k for k, ns in enumerate(self.t["tasks"]) for c in cw.controls(self.s) for m in w.members(c) if m["name"] in ns}))

    def test_each_fault_fails(self):
        only = lambda n, **k: (lambda c: k if c["name"] == n else {})  # noqa: E731
        some = self.s["runs"]["C"][2][1]["name"]
        for what, name, k, edit, why in (
                ("a control differs", "D", 0, only("same-ar23", value=1.0), "the control ll5d_ar23_central_T differs"),
                ("five iterations", "D", 0, only("20-g18", meta={"iters": 5}), "header has other values of .'iters'"),
                ("not marked", "D", 0, only("self-g18", meta={"why139": None}), "'why139'"),
                ("a changed control", "D", 0, only("same-g18", meta={"why139": "self"}), "'why139'"),
                ("another kind", "C", 2, only(some, meta={"why139": "A"}), "'why139'"),
                ("another kind in the record", "C", 2, only(some, mine={"kind": "A"}), "own record has other values of .'kind'"),
                ("other code", "C", 2, only(some, code={**CODE, "code_sha256": {"a": "2"}}), "other code than the main run"),
                ("the plain route", "C", 2, only(some, rec={"route": "plain"}), "took the route"),
                ("other items", "C", 2, only(some, mine={"items": ["all_1"]}), "items"),
                ("another roster", "C", 2, only(some, rec={"roster_sha256": "0" * 64}), "another roster"),
                ("another node", "C", 2, only(some, rec={"node": "n9"}), "on another node"),
                ("modules changed during the run", "C", 2, only(some, after={"pass": False}), "loaded modules after the run"),
                ("a side file of another product", "C", 2, only(some, link="0" * 64), some),
                ("another program", "C", 2, only(some, mine={"why139_sha256": "d" * 64}), "different versions of why139")):
            with self.subTest(what=what):
                run = self.new() / "run"
                shutil.copytree(self.run_, run, copy_function=os.link, ignore=lambda d, ns: [n for n in ns if n == f"{name}-{k}"])  # noqa: B023
                self.node(run, name, k, edit)
                rc, v = self.check(run, "C" if name == "C" or what == "a control differs" else "D")
                self.assertEqual((rc, v["verdict"]), (1, "FAIL"))
                self.assertRegex(" ".join(v["failed"]), why)

    def test_A_has_no_draw(self):
        run = self.new() / "run"
        self.node(run, "D", 0)
        one, two, three = (c["name"] for c in self.s["runs"]["A"][0][:3])
        faults = {one: {"draw": {"flux": 1}}, two: {"universes": ["Flux_1"]}, three: {"universes": None}}
        self.node(run, "A", 0, lambda c: {"meta": faults[c["name"]]} if c["name"] in faults else {})
        failed = " ".join(self.check(run, "A")[1]["failed"])
        for name, key in ((one, "draw"), (two, "universes"), (three, "universes")):
            self.assertRegex(failed, f"A-0 {name}: [^:]*: [^:]*: the product's header has other values of ..{key}")

    def test_the_lines(self):
        run = self.new() / "run"
        shutil.copytree(self.run_, run)
        rf = run / "why/C-1/rows.jsonl"
        kept = rf.read_text()
        head, one, two, *others = kept.splitlines(True)
        x = json.loads(one)
        for text, why in ((kept + one, "written down twice"), (json.dumps({**json.loads(head), "index": 0}) + "\n" + one, "another one's"),
                          (head + json.dumps({**x, "products": {**x["products"], next(iter(x["products"])): "0" * 64}}) + "\n" + two + "".join(others), "not the ones checked on the node"),
                          (head + json.dumps({**x, "verdict": "FAIL", "why": "it died", "may_run_again": False}) + "\n" + two + "".join(others), "it died"),
                          (kept + json.dumps({"name": "A-g18-1", "verdict": "PASS"}) + "\n", "isn't one of the calls"),
                          (head + two + "".join(others) + one[:-9], "^1 calls have not passed: .'" + x["name"])):
            rf.write_text(text)
            rc, v = self.check(run, "C")
            self.assertEqual(rc, 1)
            self.assertRegex(" ".join(v["failed"]), why)
        self.node(run, "C-rest", 0, calls=[next(c for c in self.s["runs"]["C"][1] if c["name"] == x["name"])])
        self.assertEqual(self.check(run, "C")[1]["failed"], [])                                # cut off, and made afterwards
        rf.write_text(kept)
        self.assertRegex(" ".join(self.check(run, "C")[1]["failed"]), "passed twice")


if __name__ == "__main__":
    unittest.main()
