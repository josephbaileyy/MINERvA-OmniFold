"""LL5D-139's repeated blocks with the missed events' own weights: own139.py (the swap), drive_own139.py (the node driver) and class_own139.py (the check and
the merged class verdict), over made-up files. OmniFold isn't run: the real command line stops at the estimator's first step (ENS_DRY_RUN=1), and the driver
starts a stand-in that writes each run's files.

    python3 -B nd-unfolding/tests/test_own139.py [Swap|RealCommand|Driver|Merge ...]
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_launch139 as tl139  # noqa: E402  (sets the import paths)
from test_launch139 import ND, REPO, c139, ec, fake_member, sha  # noqa: E402

import own139  # noqa: E402

MAP_SHA = "a" * 64


def made_list(tags_detector, tags_same, tags_own, wt=lambda t: sha(t.encode()), own=lambda t: sha(b"own " + t.encode()), the_map=None) -> dict:
    u = {t: {"kind": "detector", "wt_sha256": wt(t), "own_wt_sha256": None} for t in tags_detector}
    u.update({t: {"kind": "same", "wt_sha256": wt(t), "own_wt_sha256": wt(t)} for t in tags_same})
    u.update({t: {"kind": "own", "wt_sha256": wt(t), "own_wt_sha256": own(t)} for t in tags_own})
    return {"schema": own139.SCHEMA, "map": the_map or {"path": "/made/up/miss_map.npz", "sha256": MAP_SHA}, "universes": u}


def real_kinds() -> dict:
    d = json.loads((REPO / PACKAGE / "own139.json").read_text())["universes"]
    return {k: [t for t, x in d.items() if x["kind"] == k] for k in own139.KINDS}


PACKAGE = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-own-20261227"


def stand_in(argv: list[str]) -> int:
    """What the driver starts in place of ``python -B own139.py ... run ...``."""
    t = json.loads(Path(os.environ["L139_TABLE"]).read_text())
    head, w = argv[:argv.index("run")], argv[argv.index("--") + 1:]
    o = dict(zip(head[1::2], head[2::2]))
    opt = lambda k: w[w.index(k) + 1]  # noqa: E731
    m = next(x for x in t["members"] if (x["truth"], x["role"], x["item"]) == (opt("--truth"), opt("--role"), opt("--items")))
    what, _, whom = os.environ.get("L139_DO", "").partition("@")
    what = what if whom in ("", m["name"]) else ""
    own = json.loads(Path(o["--own"]).read_text())
    x = own["universes"][m["item"]]
    if what == "dies":
        return 7
    out = Path(opt("--out"))
    fake_own(out, m, t, own, o["--expect-own-sha256"], os.environ["SLURMD_NODENAME"], os.environ["SLURM_JOB_ID"], argv=w,
             changed=(x["kind"] == "own") != (what == "wrong"))
    return 9 if what == "rc" else 0


def fake_own(out: Path, m: dict, t: dict, own: dict, own_sha: str, node: str, job: str, *, argv=None, changed=None, **edit) -> None:
    x = own["universes"][m["item"]]
    fake_member(out, m, t, node, job, value=1.0 if (x["kind"] == "own" if changed is None else changed) else 0.0, argv=argv)
    done = next(out.glob("RUN-*.done"))
    done.with_name(done.name[:-len(".done")] + ".own139.json").write_text(json.dumps({
        "schema": own139.SCHEMA_RUN, "done": done.name, "done_sha256": ec.sha256_file(done), "list_sha256": own_sha, "map_sha256": own["map"]["sha256"],
        "universe": m["item"], **x, "changed_events": 5 if x["kind"] == "own" else 0, "own139_sha256": "c" * 64, **edit}))


if sys.argv[1:2] == ["--stand-in-own"]:
    sys.exit(stand_in(sys.argv[2:]))

import class_own139 as co  # noqa: E402
import drive_own139 as do  # noqa: E402
import test_ens_ll5d_139 as te  # noqa: E402


class Swap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ND / "few_vars"))
        import fv_batch
        import ll5d
        cls.fv, cls.ll5d = fv_batch, ll5d
        rng = np.random.default_rng(3)
        cls.n = 400
        cls.missed = rng.random(cls.n) < 0.3
        cls.row = np.where(cls.missed, rng.permutation(cls.n), -1)
        cls.wt, cls.tdw = rng.random(cls.n).astype(np.float32), rng.random(cls.n).astype(np.float32)
        cls.wt[5], cls.tdw[7] = np.nan, np.inf

    def setUp(self):
        import tempfile
        self.dir = Path(tempfile.mkdtemp(prefix="own139-"))
        self.addCleanup(shutil.rmtree, self.dir)

    def world(self, tag="Flux_3", same=False):
        """A universe's files, the map, the pins that LL5D reads, and the list entry with the sum that ens-build's own swap gives."""
        d = self.dir / "bank"
        d.mkdir(exist_ok=True)
        wt, tdw = self.wt.copy(), self.tdw.copy()
        at = np.flatnonzero(self.missed)
        if same:
            wt[at] = tdw[self.row[at]]
        for k, a in (("wt", wt), ("wr", wt[::-1]), ("tdw", tdw), ("bkgw", tdw[:9])):
            np.save(d / f"{tag}_{k}.npy", a)
        np.savez(self.dir / "map.npz", truth_row=self.row, missed=self.missed)
        the_map = own139.read_map(self.dir / "map.npz", ec.sha256_file(self.dir / "map.npz"))
        copy = self.dir / "copy"
        shutil.copytree(d, copy)
        want = self.fv.swap(copy, tag, the_map)                            # ens-build's program, on a copy of the files
        pins = {"files": {str(p): {"sha256": ec.sha256_file(p)} for f in (d, copy) for p in f.iterdir()}}
        entry = {"kind": "same" if same else "own", "wt_sha256": ec.sha256_file(d / f"{tag}_wt.npy"), "own_wt_sha256": want}
        return {"pins": pins}, the_map, {tag: entry}, copy

    def load(self, world, the_map, listed, tag="Flux_3", item="Flux_3", seen=None):
        a = mock.Mock(bank=self.dir / "bank", detector_dir=self.dir / "bank")
        seen = [] if seen is None else seen
        f = own139.swapped_loader(self.ll5d.verified_weights, listed, the_map, item, seen, lambda a, t: a.bank)
        return f(world, a, tag), seen

    def test_the_run_gets_what_ens_builds_corrected_file_gives(self):
        for same in (False, True):
            with self.subTest(same=same):
                world, the_map, listed, copy = self.world(same=same)
                (keep, zero), seen = self.load(world, the_map, listed)
                keep2, zero2 = self.ll5d.verified_weights(world, mock.Mock(bank=copy, detector_dir=copy), "Flux_3")
                for a, b in ((keep, keep2), (zero, zero2)):
                    self.assertEqual(set(a), set(b))
                    for k in a:
                        self.assertEqual((a[k].dtype, a[k].tobytes()), (b[k].dtype, b[k].tobytes()), k)
                self.assertEqual(listed["Flux_3"]["own_wt_sha256"] == listed["Flux_3"]["wt_sha256"], same)
                self.assertEqual(seen[0]["changed_events"] == 0, same)
                shutil.rmtree(copy)

    def test_refusals(self):
        world, the_map, listed, _ = self.world()
        x = listed["Flux_3"]
        for edit, why in (({"own_wt_sha256": "0" * 64}, "not the ones that ens-build"), ({"wt_sha256": "0" * 64}, "another weight file"),
                          ({"kind": "same"}, "events changed")):
            with self.subTest(edit=edit), self.assertRaisesRegex(own139.bind139.Refusal, why):
                self.load(world, the_map, {"Flux_3": {**x, **edit}})
        with self.assertRaisesRegex(own139.bind139.Refusal, "it is the run of Flux_4 alone"):
            self.load(world, the_map, listed, item="Flux_4")
        _, seen = self.load(world, the_map, listed)
        with self.assertRaisesRegex(own139.bind139.Refusal, "after"):
            self.load(world, the_map, listed, seen=seen)
        with self.assertRaisesRegex(own139.bind139.Refusal, "sha256"):
            own139.read_map(self.dir / "map.npz", "0" * 64)
        n, at, row = the_map
        with self.assertRaisesRegex(own139.bind139.Refusal, "don't fit"):
            own139.corrected(np.zeros(n - 1), np.zeros(n), the_map)
        with self.assertRaisesRegex(own139.bind139.Refusal, "don't fit"):
            own139.corrected(np.zeros(n), np.zeros(row.max()), the_map)

    def test_a_detector_variation_is_left_alone(self):
        world, the_map, listed, _ = self.world()
        entry = {"Flux_3": {**listed["Flux_3"], "kind": "detector", "own_wt_sha256": None}}
        (keep, _), seen = self.load(world, the_map, entry)
        self.assertEqual(np.nan_to_num(keep["wt"]).tobytes(), np.nan_to_num(self.wt.astype(float)).tobytes())
        self.assertEqual(seen[0]["changed_events"], 0)

    def test_the_list(self):
        kinds = real_kinds()
        self.assertEqual({k: len(v) for k, v in kinds.items()}, own139.KINDS)
        self.assertEqual({t.rpartition("_")[0] for t in kinds["same"]}, {"EtaNCEL", "MaNCEL", "NormDISCC", "NormNCRES"})
        good = made_list(kinds["detector"], kinds["same"], kinds["own"])
        read = lambda d: own139.read_list(json.dumps(d).encode(), sha(json.dumps(d).encode()))  # noqa: E731
        read(good)
        t = kinds["own"][0]
        for bad in ({**good["universes"][t], "own_wt_sha256": good["universes"][t]["wt_sha256"]}, {**good["universes"][t], "own_wt_sha256": None},
                    {**good["universes"][t], "kind": "detector"}):
            with self.assertRaises(own139.bind139.Refusal):
                read({**good, "universes": {**good["universes"], t: bad}})
        with self.assertRaisesRegex(own139.bind139.Refusal, "sha256"):
            own139.read_list(b"{}", "0" * 64)

    def test_the_options(self):
        head = ["--own", "a", "--expect-own-sha256", "b", "--map", "c"]
        self.assertEqual(own139.split([*head, "run", "x"]), ({"--own": "a", "--expect-own-sha256": "b", "--map": "c"}, ["x"]))
        for bad in ([*head, "x"], [*head[2:], "run"], [*head, "--own", "d", "run"], [*head[:4], "--own", "d", "run"]):
            with self.assertRaises(own139.bind139.Refusal):
                own139.split(bad)


class RealCommand(te.CommandLine):
    """``own139.py ... run ...`` in its own process, over LL5D's made-up world and a real producer checkout, up to the estimator."""

    @classmethod
    def setUpClass(cls):
        te.setUpModule()
        cls.addClassCleanup(te.tearDownModule)
        super().setUpClass()
        w = cls.w
        z = np.load(w.inputs)
        n, rng = z["pass_reco"].size, np.random.default_rng(8)
        missed = ~np.asarray(z["pass_reco"], bool)
        cls.map = cls.tmp / "miss_map.npz"
        k = np.load(w.bank / "Flux_3_tdw.npy").size
        np.savez(cls.map, truth_row=np.where(missed, rng.integers(0, k, n), -1), missed=missed)
        cls.the_map = own139.read_map(cls.map, digest(cls.map))
        kinds = real_kinds()
        at = {t: (w.det if t in kinds["detector"] else w.bank) for v in kinds.values() for t in v}
        wt = lambda t: digest(at[t] / f"{t}_wt.npy")  # noqa: E731

        def own(t):
            a, b = (np.load(at[t] / f"{t}_{x}.npy") for x in ("wt", "tdw"))
            return own139.npy_sha256(own139.corrected(a.astype(float), b.astype(float), cls.the_map).astype(a.dtype))
        d = made_list(kinds["detector"], kinds["same"], kinds["own"], wt, own, {"path": str(cls.map), "sha256": digest(cls.map)})
        cls.own = cls.tmp / "own139.json"
        cls.own.write_text(json.dumps(d))

    def argv(self, item, out, own=None, role="block"):
        own = own or self.own
        return ["--own", str(own), "--expect-own-sha256", digest(own), "--map", str(self.map), *self.options("g18", role, item, out)]

    def test_each_route_reaches_the_estimator_with_its_real_arguments(self):
        for item, kind in (("Flux_3", "own"), ("GEANT_Proton_1", "detector")):
            with self.subTest(item=item):
                r = self.child(f"own-{item}", self.argv(item, self.pw / f"own-{item}"), {te.cap.DRY_RUN_ENV: "1"}, module="own139")
                self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-1500:])
                self.assertIn("DRY-RUN PASS reached-estimator writer=ll5d_b role=block", r.stdout)
                said = json.loads(r.stdout.strip().splitlines()[-1])
                self.assertEqual((said["own139"], said["universe"], said["kind"]), ("PASS", item, kind))
                self.assertEqual(said["changed_events"] > 0, kind == "own")

    def test_a_run_that_loads_no_weights_is_a_stop(self):
        with mock.patch.object(own139.e139, "run_main", lambda rest: 0), contextlib.redirect_stdout(io.StringIO()) as o:
            rc = own139.main(self.argv("Flux_3", self.pw / "none"))
        self.assertEqual(rc, te.e139.RC_STOP)
        self.assertIn("loaded 0 variations' weights", o.getvalue())

    def test_refusals(self):
        d = json.loads(self.own.read_text())
        d["universes"]["Flux_3"]["own_wt_sha256"] = "0" * 64
        bad = self.tmp / "bad.json"
        bad.write_text(json.dumps(d))
        for name, argv, why in (("sum", self.argv("Flux_3", self.pw / "no-sum", bad), "not the ones that ens-build"),
                                ("role", self.argv("T", self.pw / "no-role", role="central"), "one block at a time")):
            with self.subTest(name=name):
                r = self.child(f"own-{name}", argv, {te.cap.DRY_RUN_ENV: "1"}, module="own139")
                self.assertEqual(r.returncode, te.e139.RC_STOP, r.stdout + r.stderr)
                self.assertRegex(r.stdout, why)
                self.assertNotIn("reached-estimator", r.stdout)

    test_the_real_record_has_the_fields_that_the_class_check_reads = None
    test_the_options = None
    test_the_step_runner_binds_proves_and_leaves_its_receipt = None


digest = te.digest


class Blocks(tl139.World):
    """The made-up table, the main run's 350 blocks, and the list."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        kinds = real_kinds()
        cls.list = made_list(kinds["detector"], kinds["same"], kinds["own"])
        cls.listf = cls.dir / "own139.json"
        cls.listf.write_text(json.dumps(cls.list))
        cls.list_sha = ec.sha256_file(cls.listf)
        cls.blocks = {m["name"]: m for m in cls.t["members"] if m["role"] == "block"}
        cls.main = cls.dir / "main-run"
        (cls.main / "first").mkdir(parents=True)
        (cls.main / "first" / "launch-run.json").write_text("{}")
        members = {m["name"]: m for m in cls.t["members"]}
        for k, names in enumerate(cls.t["tasks"]):
            root, rows = cls.main / "main" / f"task-{k}", {}
            for n in names:
                if n in cls.blocks:
                    fake_member(root / n, members[n], cls.t, f"n{k}", f"1{k}")
                    rows[n] = {"product_sha256": ec.sha256_file(root / n / f"{n}.npz"), "union_sha256": ec.sha256_file(root / n / "ensemble-union" / f"{n}.union.npz")}
            root.mkdir(parents=True, exist_ok=True)
            (root / "launch-run.json").write_text(json.dumps({"schema": c139.SCHEMA_RUN, "pass": "main", "index": k, "table_sha256": cls.t_sha, "verdict": "PASS",
                                                              "node": f"n{k}", "slurm_job": f"1{k}", "members": rows}))
        cls.table = cls.tables / "table139.json"


class Driver(Blocks):
    def setUp(self):
        self.pw = self.new()
        self.python = self.dir / "python"
        self.python.write_text(f'#!/bin/sh\nshift\nexec "{sys.executable}" -B "{Path(__file__).resolve()}" --stand-in-own "$@"\n')
        self.python.chmod(0o755)
        self.srun = self.dir / "srun"
        self.srun.write_text('#!/bin/sh\n[ "$1 $2" = "--exact --job-name" ] || exit 77\nshift 3\nexec "$@"\n')
        self.srun.chmod(0o755)

    def drive(self, step, part=0, what="", node="n1", job="100", only=None, last=1000):
        real, cwd, out = do.parse, os.getcwd(), io.StringIO()

        def parse(argv):
            a = real(argv)
            a.srun, a.python, a.poll = [str(self.srun), "--exact"], str(self.python), 0.02
            return a
        env = {"SLURMD_NODENAME": node, "SLURM_JOB_ID": job, "L139_TABLE": str(self.table), "L139_DO": what}
        argv = ["--step", step, "--part", str(part), "--pw", str(self.pw), "--wrapper", str(self.repo), "--producer", "/producer", "--main", str(self.main),
                "--table", f"{self.table}:{self.t_sha}", "--own", f"{self.listf}:{self.list_sha}", "--last-start", str(last), *(["--only", only] if only else [])]
        try:
            with mock.patch.object(do, "parse", parse), mock.patch.object(do.d139, "deploy", lambda a: {"made-up": True}), mock.patch.dict(os.environ, env), \
                    contextlib.redirect_stdout(out):
                rc = do.main(argv)
        finally:
            os.chdir(cwd)
        self.said = out.getvalue()
        return rc

    def rec(self, name):
        return json.loads((self.pw / "own" / name / "launch-run.json").read_text())

    def test_the_trial_then_one_part_and_a_crash_at_the_end(self):
        self.assertEqual(self.drive("all"), 2)                                                 # no trial yet
        self.assertEqual(self.drive("trial"), 0, self.said)
        r = self.rec("trial-0")
        self.assertEqual((r["verdict"], sorted(r["members"]), r["main_run"]), ("PASS", sorted(co.TRIAL), self.main.name))
        self.assertEqual({x["kind"] for x in r["members"].values()}, {"own", "same", "detector"})
        self.assertEqual(self.drive("trial"), 2)                                               # once
        few = co.share(self.t, self.list, "all", 0)[:10]
        with mock.patch.object(co, "share", lambda *a: few):
            self.assertEqual(self.drive("all", what=f"rc@{few[2]}"), 1)                        # it passed every check and then crashed: the others go on
        r = self.rec("all-0")
        self.assertEqual({n: x["verdict"] for n, x in r["members"].items()}, {n: "FAIL" if n == few[2] else "PASS" for n in few})
        self.assertTrue(r["members"][few[2]]["may_run_again"])
        self.assertEqual(self.drive("again", only=few[3]), 2)
        self.assertEqual(self.drive("again", only=f"{few[2]},{few[2]}"), 2)
        self.assertEqual(self.drive("again", only=few[2]), 0, self.said)
        self.assertEqual(self.drive("again", only=few[2]), 2)

    def test_a_control_that_differs_stops_the_node(self):
        with mock.patch.object(do, "LANES", 2):
            self.assertEqual(self.drive("trial", what=f"wrong@{co.TRIAL[1]}"), 1)
        rows = self.rec("trial-0")["members"]
        self.assertRegex(rows[co.TRIAL[1]]["why"], "a control differs from the main run")
        self.assertFalse(rows[co.TRIAL[1]]["may_run_again"])
        self.assertRegex(rows[co.TRIAL[-1]]["why"], "not started: another run failed")
        self.assertEqual(self.drive("all"), 2)

    def test_an_unchanged_result_and_a_dead_run_fail(self):
        self.assertEqual(self.drive("trial", what=f"wrong@{co.TRIAL[0]}"), 1)
        self.assertRegex(self.rec("trial-0")["members"][co.TRIAL[0]]["why"], "the weights changed and the result is the main run's")
        self.pw = self.new()
        self.assertEqual(self.drive("trial", what=f"dies@{co.TRIAL[0]}"), 1)
        self.assertFalse(self.rec("trial-0")["members"][co.TRIAL[0]]["may_run_again"])

    def test_nothing_starts_late(self):
        self.assertEqual(self.drive("trial", last=-1), 1)
        self.assertEqual({x["why"] for x in self.rec("trial-0")["members"].values()}, {"not started: no time left"})

    def test_the_command_is_the_members_own(self):
        a = mock.Mock(wrapper=self.repo, producer=Path("/p"), table=(self.table, self.t_sha), own=(self.listf, self.list_sha))
        m = self.blocks[co.TRIAL[0]]
        census = {"path": "c", "sha256": "d"}
        cmd = do.command(a, self.t, self.list, m, census, Path("/o"))
        old = do.t139.member_cmd(self.t, m, self.repo, Path("/p"), self.tables, census, Path("/o"))
        self.assertEqual(cmd[cmd.index("run"):], old[1:])
        self.assertEqual(cmd[:cmd.index("run")], [str(self.repo / "nd-unfolding/ensemble/ll5d139/own139.py"), "--own", str(self.listf), "--expect-own-sha256", self.list_sha,
                                                  "--map", self.list["map"]["path"]])

    def test_the_listed_files_of_the_main_run_are_enough(self):
        few = self.new() / "main-run"
        listed = co.reads(self.t, self.list)
        self.assertEqual(len([x for x in listed if x.endswith(".npz")]), 700)
        for rel in ["first/launch-run.json", *listed]:
            (few / rel).parent.mkdir(parents=True, exist_ok=True)
            os.link(self.main / rel, few / rel)
        with mock.patch.object(type(self), "main", few):
            self.assertEqual(self.drive("trial"), 0, self.said)
            (few / "first/launch-run.json").unlink()
            self.pw = self.new()
            self.assertEqual(self.drive("trial"), 2)
        with mock.patch.object(type(self), "main", self.pw):
            self.assertEqual(self.drive("trial"), 2)

    def test_a_slow_trial_stops_the_rest(self):
        self.assertEqual(self.drive("trial"), 0, self.said)
        with mock.patch.object(do, "MEAN_MAX", 0.0):
            self.assertEqual(self.drive("all"), 2)
        self.assertIn("Stop and ask the director", self.said)

    def test_the_parts_are_all_runs_once(self):
        names = [n for s, k in [("trial", 0), *(("all", k) for k in range(4))] for n in co.share(self.t, self.list, s, k)]
        self.assertEqual((len(names), set(names)), (350, set(self.blocks)))
        self.assertEqual([len(co.share(self.t, self.list, "all", k)) for k in range(4)], [86, 86, 85, 85])


class Merge(Blocks):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.done_run = cls.dir / "own-run"
        for step, k in [("trial", 0), *(("all", k) for k in range(4))]:
            cls.part(cls.done_run, step, k, co.share(cls.t, cls.list, step, k))
        cls.old_flat = cls.dir / "old-flat"
        products, unions = {}, {}
        for d in ("unfolds", "unions"):
            (cls.old_flat / d).mkdir(parents=True)
        where = {n: cls.main / "main" / f"task-{k}" / n for k, ns in enumerate(cls.t["tasks"]) for n in ns}
        for m in cls.t["members"]:
            n = m["name"]
            f, u = cls.old_flat / "unfolds" / f"{n}.npz", cls.old_flat / "unions" / f"{n}.union.npz"
            if n in cls.blocks:
                os.link(where[n] / f"{n}.npz", f)
                os.link(where[n] / "ensemble-union" / f"{n}.union.npz", u)
            else:
                f.write_bytes(n.encode())
                u.write_bytes(b"u" + n.encode())
            products[f"{n}.npz"], unions[f"{n}.npz"] = ec.sha256_file(f), ec.sha256_file(u)
        cls.old = cls.dir / "class.json"
        cls.old.write_text(json.dumps({"schema": c139.SCHEMA, "definition": "139", "declaration_sha256": tl139.bd.DECLARATION_SHA256, "verdict": "PASS", "failed": [],
                                       "table_sha256": cls.t_sha, "n_members": 1060, "n_repeats": 265, "products": products, "unions": unions, "code": tl139.CODE,
                                       "verifier_sha256": "v"}))

    @classmethod
    def part(cls, run, step, k, names, **row):
        root, rows = run / "own" / f"{step}-{k}", {}
        for n in names:
            fake_own(root / n, cls.blocks[n], cls.t, cls.list, cls.list_sha, f"c{k}", f"9{k}{step}")
            rows[n] = {"verdict": "PASS", "product_sha256": ec.sha256_file(root / n / f"{n}.npz"), "union_sha256": ec.sha256_file(root / n / "ensemble-union" / f"{n}.union.npz"), **row}
        (root / "launch-run.json").write_text(json.dumps({"schema": c139.SCHEMA_RUN, "pass": f"own-{step}", "index": k, "table_sha256": cls.t_sha,
                                                          "own_sha256": cls.list_sha, "node": f"c{k}", "slurm_job": f"9{k}{step}", "members": rows}))

    def verify(self, run):
        return co.verify(run, self.main, self.t, self.t_sha, self.list, self.list_sha, tl139.CODE)

    def test_the_merged_verdict_serves_the_grading_programs(self):
        out, flat = self.new() / "class-own.json", self.new() / "flat"
        with contextlib.redirect_stdout(io.StringIO()) as o:
            rc = co.main(["--run", str(self.done_run), "--table", f"{self.tables / 'table139.json'}:{self.t_sha}", "--own", f"{self.listf}:{self.list_sha}",
                          "--old-class", f"{self.old}:{ec.sha256_file(self.old)}", "--old-run", str(self.main), "--old-flat", str(self.old_flat),
                          "--out", str(out), "--flat", str(flat)])
        v = json.loads(out.read_text())
        self.assertEqual((rc, v["failed"]), (0, []), o.getvalue())
        self.assertEqual((v["own_weights"]["replaced"], v["own_weights"]["controls_equal"]), (334, 32))
        with tl139.bd.bound("walls"):
            tl139.r139.class_checked(flat / "unfolds", out, ec.sha256_file(out), tl139.bd.modules()["ll5d_b"])
        old = json.loads(self.old.read_text())
        changed = {n[:-len(".npz")] for n, s in v["products"].items() if s != old["products"][n]}
        self.assertEqual(changed, {n for n, m in self.blocks.items() if self.list["universes"][m["item"]]["kind"] != "detector"})       # the 16 with central
        self.assertEqual(len(changed), 334)                                          # weights hold the same numbers, but name their own job

    def test_each_fault_fails(self):
        n = co.share(self.t, self.list, "all", 1)[0]
        control = next(x for x in co.share(self.t, self.list, "all", 1) if self.list["universes"][self.blocks[x]["item"]]["kind"] == "detector")

        def edit(p, **kw):
            p.write_text(json.dumps({**json.loads(p.read_text()), **kw}))

        def again(run, may):
            f = run / "own/all-1/launch-run.json"
            d = json.loads(f.read_text())
            d["members"][n].update(verdict="FAIL", why="rc 129", may_run_again=may)
            f.write_text(json.dumps(d))

        def redo(run, name, **kw):
            shutil.rmtree(run / "own/all-1" / name)
            fake_own(run / "own/all-1" / name, self.blocks[name], self.t, self.list, self.list_sha, "c1", "91all", **kw)
        side = lambda run: next((run / "own/all-1" / n).glob("*.own139.json"))  # noqa: E731
        faults = {
            "a missing run": (lambda r: shutil.rmtree(r / "own/all-1" / n), "."),
            "a missing part": (lambda r: shutil.rmtree(r / "own/all-2"), "all-2"),
            "no record of the weights": (lambda r: side(r).unlink(), "records of the weights"),
            "another list": (lambda r: edit(side(r), list_sha256="0"), "list_sha256"),
            "another map": (lambda r: edit(side(r), map_sha256="0"), "map_sha256"),
            "no event changed": (lambda r: edit(side(r), changed_events=0), "changed_events"),
            "a control that differs": (lambda r: redo(r, control, changed=True), "a control differs"),
            "an old result": (lambda r: redo(r, n, changed=False), "the result is the main run's"),
            "a changed product": (lambda r: edit(r / "own/all-1/launch-run.json", node="c9"), "another node"),
            "an unknown folder": (lambda r: (r / "own/all-7").mkdir(), "doesn't know"),
            "a crash that hasn't run again": (lambda r: again(r, True), "no passed run"),
            "a failure that may not run again": (lambda r: again(r, False), "rc 129"),
        }
        for what, (do_it, why) in faults.items():
            run = self.new() / "run"
            shutil.copytree(self.done_run, run, copy_function=os.link)
            for f in [run / "own/all-1/launch-run.json", side(run)]:                              # a link's text must not be changed in place
                raw = f.read_bytes()
                f.unlink()
                f.write_bytes(raw)
            do_it(run)
            with self.subTest(what=what):
                self.assertRegex(" | ".join(self.verify(run)[1]), why)
        # one product's sum in the node's record; one run with another own139.py; other code; a changed file of the main run
        run = self.new() / "run"
        shutil.copytree(self.done_run, run)
        f = run / "own/all-1/launch-run.json"
        d = json.loads(f.read_text())
        d["members"][n]["product_sha256"] = "0" * 64
        f.write_text(json.dumps(d))
        self.assertRegex(" | ".join(self.verify(run)[1]), "not the ones checked on the node")
        run = self.new() / "run"
        shutil.copytree(self.done_run, run)
        edit(side(run), own139_sha256="d" * 64)
        self.assertRegex(" | ".join(self.verify(run)[1]), "different versions of own139.py")
        self.assertRegex(" | ".join(co.verify(self.done_run, self.main, self.t, self.t_sha, self.list, self.list_sha, {"x": "0"})[1]), "other code than the main run")
        old = self.new() / "main-run"
        shutil.copytree(self.main, old)
        k = next(i for i, ns in enumerate(self.t["tasks"]) if n in ns)
        with open(old / "main" / f"task-{k}" / n / f"{n}.npz", "ab") as fh:
            fh.write(b"x")
        self.assertRegex(" | ".join(co.verify(self.done_run, old, self.t, self.t_sha, self.list, self.list_sha, tl139.CODE)[1]), "not at its record's sha256")
        run = self.new() / "run"
        shutil.copytree(self.done_run, run)
        again(run, True)
        self.part(run, "again", 0, [n])
        done, failed = self.verify(run)
        self.assertEqual((failed, len(done), done[n]["root"].name), ([], 350, "again-0"))


def setUpModule():
    pass


if __name__ == "__main__":
    unittest.main()
