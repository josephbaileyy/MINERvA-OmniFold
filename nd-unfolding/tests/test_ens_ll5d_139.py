"""LL5D-139's unfolding wrapper (ens_ll5d_139.py) and step runner's proof: the class verdicts, the routes, the run mode, and
the real command line against a real checkout of the producer commit M', over made-up files. OmniFold is not run: the
command line stops at the estimator's first step (ENS_DRY_RUN=1, the debug pass's own switch).

    python3 -B nd-unfolding/tests/test_ens_ll5d_139.py

The producer checkout is a sparse shared clone of this repository in a temporary directory, removed at the end.
"""
from __future__ import annotations

import contextlib
import copy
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

ND = Path(__file__).resolve().parents[1]
REPO = ND.parent
for _p in (ND / "ensemble" / "ll5d139", ND, Path(__file__).resolve().parent):
    sys.path.insert(1, str(_p))
import bind139 as bd  # noqa: E402
import ens_ll5d_139 as e139  # noqa: E402
import ens_capture as cap  # noqa: E402
import ens_ll5d_b as eb  # noqa: E402
import ens_ll5d_cbind as cb  # noqa: E402
import ensemble_common as ec  # noqa: E402
import ll5d  # noqa: E402
import ll5d_b  # noqa: E402
import s1_assemble as sa  # noqa: E402
import test_ll5d as tl  # noqa: E402
from test_ll5d import digest  # noqa: E402

SPARSE = REPO / ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/"
                 "sparse-required.txt")
KLASS = {"toy": "LL5D toys", "clipmean": "LL5D extras", "control": "LL5D extras"}
PRODUCER: Path | None = None
_TMP: Path | None = None


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout


def setUpModule():
    global PRODUCER, _TMP
    _TMP = Path(tempfile.mkdtemp(prefix="l139-producer-"))
    PRODUCER = _TMP / "producer"
    subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(REPO), str(PRODUCER)], check=True, capture_output=True)
    need = [x for x in SPARSE.read_text().splitlines() if x and not x.startswith("#")]     # what LL5D's launch puts there
    git(PRODUCER, "sparse-checkout", "set", "--no-cone", "/nd-unfolding/*.py", *(f"/{x}" for x in need))
    git(PRODUCER, "checkout", "-q", bd.MPRIME)


def tearDownModule():
    shutil.rmtree(_TMP)


class Proof(unittest.TestCase):
    def test_the_verdicts_and_a_clean_producer_pass(self):
        rec = e139.class_proof(PRODUCER)
        self.assertTrue(rec["pass"])
        self.assertEqual(len(rec["code"]), 12)
        self.assertEqual(rec["producer_commit"], cb.MPRIME)

    def copy(self) -> Path:
        d = Path(tempfile.mkdtemp(prefix="l139-repo-"))
        self.addCleanup(shutil.rmtree, d)
        for rel in [*(r for r, _ in e139.VERDICTS.values()), *e139.verdicts()["code"]]:
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / rel, d / rel)
        return d

    def test_each_recorded_file_is_compared(self):
        d = self.copy()
        e139.verdicts(d)
        for rel in e139.verdicts()["code"]:
            raw = (d / rel).read_bytes()
            (d / rel).write_bytes(raw + b"\n")
            with self.assertRaisesRegex(ec.Refused, Path(rel).name):
                e139.verdicts(d)
            (d / rel).write_bytes(raw)
        e139.verdicts(d)

    def test_a_verdict_that_is_not_a_pass_refuses(self):
        for name, (rel, _) in e139.VERDICTS.items():
            for edit in ({"verdict": "FAIL"}, {"failed": ["x"]}, {"n_members": 4}, {"producer_commit": "0" * 40},
                         {"code": {}}, {"cbind_sha256": ["0" * 64]}, {"set": "new"}):
                d = self.copy()
                raw = json.dumps({**json.loads((d / rel).read_text()), **edit}).encode()
                (d / rel).write_bytes(raw)
                with self.assertRaisesRegex(ec.Refused, "not the pinned bytes"):
                    e139.verdicts(d)
                with mock.patch.dict(e139.VERDICT_SHA256, {name: ec.sha256_bytes(raw)}), self.assertRaises(ec.Refused):
                    e139.verdicts(d)

    def test_a_changed_producer_refuses(self):
        p = PRODUCER / "nd-unfolding" / "s5p_numerics.py"            # a file that no verdict names
        raw = p.read_bytes()
        try:
            p.write_bytes(raw + b"\n")
            with self.assertRaisesRegex(ec.Refused, "uncommitted changes"):
                e139.class_proof(PRODUCER)
        finally:
            p.write_bytes(raw)
        with self.assertRaises(ec.Refused):
            e139.class_proof(REPO)                                     # this branch is not M'


class Routes(unittest.TestCase):
    def test_every_item_takes_its_135_route(self):
        fix = {"toy", "stat"}
        with bd.bound("walls"):
            its = [(r, i) for t in ll5d.TRUTHS for r, i in ll5d_b.items(t)]
        for role, item in its:
            self.assertEqual(e139.route_of(role, [item]), "fix" if role in fix else "plain", (role, item))
        self.assertEqual({c: e139.route_of("control", [c]) for c in ll5d_b.CONTROLS},
                         {"setA_b1": "fix", "MaRES_0": "plain", "Flux_0": "plain", "GEANT_Pion_0": "plain"})
        with self.assertRaisesRegex(ec.Refused, "one route"):
            e139.route_of("control", ["setA_b1", "Flux_0"])

    def test_the_swap_is_open_exactly_for_the_members_the_fix_reaches(self):
        seen = []

        @contextlib.contextmanager
        def swap(mods):
            seen.append("open")
            yield
            seen.append("closed")

        def run(argv, ref, mods, refs, producer, *, definition, mode):
            seen.append((definition, ll5d.STAT_SEED["g18"], sa.INPUT_NPZ_SHA256, ref, refs))
            return 0
        pins = bd.read_pins()
        for p in bd.RATIO_PINS:
            pins["pins"][p]["sha256"] = ec.sha256_bytes(p.encode())
        call = ("139", bd.STAT_SEED["g18"], pins["pins"]["input_npz"]["sha256"], None, [])
        for role, item, want in (("stat", "1", ["open", call, "closed"]), ("block", "Flux_0", [call]), ("central", "T", [call])):
            seen.clear()
            mode = mock.Mock(route=e139.route_of(role, [item]))
            with mock.patch.object(e139.fv, "forwarding", swap), mock.patch.object(eb, "run", run):
                argv = ["unfold", "--truth", "g18", "--role", role, "--items", item, "--out", "/x"]
                self.assertEqual(e139.execute(mode, argv, pins, {}, PRODUCER), 0)
            self.assertEqual(seen, want, role)
            self.assertEqual(mode.bound["step"], "unfold")


CHILD = """
import json, sys
cfg = json.load(open(sys.argv[1]))
sys.path.insert(0, cfg["here"])
import {module} as target, ens_ll5d_139 as e
real = e.load
def load(producer):
    out = real(producer)
    import fd_1b_inv, ll5d, s1_assemble, s5p_universe
    s1_assemble.CONSTRAINT_SHA256 = cfg["constraint"]
    s5p_universe.SENTINEL_ROWS = 20
    ll5d.TDW_REF_SHA256 = cfg["tdw"]
    return out
e.load = load
e.ec.check_receipts = lambda entries, repo: {{}}
sys.exit(target.main(cfg["argv"]))
"""


class CommandLine(unittest.TestCase):
    """``ens_ll5d_139.py run`` in its own process, over LL5D's made-up world, up to the estimator."""

    @classmethod
    def setUpClass(cls):
        cls.world = type("World", (tl.MatchedRows,), {})
        cls.world.setUpClass()
        cls.tmp, cls.w = cls.world.tmp, cls.world.w
        w, t = cls.w, cls.tmp
        cls.pw = t / "ensemble-debug-l139-test"
        cls.pw.mkdir()
        (cls.pw / cap.DEBUG_PW_MARKER).write_text(json.dumps({"schema": cap.DEBUG_PW_SCHEMA}))
        cls.pins = json.loads(bd.PINS.read_text())
        for k, p in (("input_npz", w.inputs), ("bkg_dump", w.bkg), ("ratio_g18", w.prep / "bridged/genie_v3_g18.json"),
                     ("ratio_ar23", w.prep / "bridged/genie_v3_ar23.json")):
            cls.pins["pins"][k].update(sha256=digest(p), path=str(p))
        cls.pinsf = t / "pins139.json"
        cls.pinsf.write_text(json.dumps(cls.pins))
        files = [w.inputs, w.bkg, w.pins, w.constraint, cls.world.flux_table, w.manifest]
        files += [p for d in (w.bank, w.det, w.prep) for p in sorted(d.rglob("*")) if p.is_file()]
        cls.inputs = t / "inputs.json"
        cls.inputs.write_text(json.dumps({"schema": ec.SCHEMA_INPUTS, "definition": "139", "inputs": [
            {"name": f"{t.name}/{p.relative_to(t)}", "sha256": digest(p), "receipt": "x"} for p in files]}))
        cls.census = t / "census.json"
        cap.dir_census("139", cls.inputs, digest(cls.inputs), {w.bank: "bank", w.det: "detector-dir", w.prep: "prep"}, cls.census)

    @classmethod
    def tearDownClass(cls):
        cls.world.tearDownClass()

    def wargv(self, truth, role, item, out):
        w = self.w
        return ["unfold", "--npz", str(w.inputs), "--bkg", str(w.bkg), "--bank", str(w.bank), "--detector-dir", str(w.det),
                "--pins", str(w.pins), "--expect-pins-sha256", digest(w.pins), "--flux-constraint", str(w.constraint),
                "--flux-table", str(self.world.flux_table), "--expect-flux-table-sha256", digest(self.world.flux_table),
                "--prep", str(w.prep), "--manifest", str(w.manifest), "--expect-manifest-sha256", digest(w.manifest),
                "--truth", truth, "--role", role, "--items", item, "--out", str(out), "--threads", "1"]

    def child(self, name, argv, env=None, module="ens_ll5d_139"):
        cfg = self.tmp / f"cfg-{name}.json"
        cfg.write_text(json.dumps({"here": str(ND / "ensemble/ll5d139"), "constraint": digest(self.w.constraint), "argv": argv,
                                   "tdw": digest(self.w.bank / "GEANT_Neutron_0_tdw.npy")}))
        e = {k: v for k, v in os.environ.items() if k != cap.DRY_RUN_ENV}
        return subprocess.run([sys.executable, "-B", "-c", CHILD.format(module=module), str(cfg)], capture_output=True, text=True,
                              env={**e, **(env or {})}, cwd=self.tmp)

    def options(self, truth, role, item, out, **change):
        wargv = self.wargv(truth, role, item, out)
        stem = ll5d_b.product_name(truth, role, item)[:-len(".npz")]
        roster = self.tmp / f"roster-{stem}.tsv"
        roster.write_text(f"# {ec.SCHEMA_ROSTER}\n" + "\t".join(ec.ROSTER_COLUMNS) + "\n" + "\t".join(
            ["139", KLASS.get(role, "LL5D null roles"), "ll5d_b", stem, cap.argv_sha256(wargv)]) + "\n")
        o = {"--producer-repo": str(PRODUCER), "--pins": str(self.pinsf), "--expect-pins-sha256": digest(self.pinsf),
             "--input-manifest": str(self.inputs), "--expect-input-manifest-sha256": digest(self.inputs),
             "--roster": str(roster), "--expect-roster-sha256": digest(roster), "--dir-census": str(self.census),
             "--expect-dir-census-sha256": digest(self.census), **change}
        return ["run", *(x for kv in o.items() for x in kv), "--", *wargv]

    def test_each_route_reaches_the_estimator_with_its_real_arguments(self):
        s0 = bd.TOY_SEEDS["g18"][0]
        for truth, role, item in (("g18", "central", "T"), ("ar23", "stat", "50"), ("g18", "toy", f"all_{s0}"),
                                  ("g18", "block", "GEANT_Proton_1"), ("data", "control", "setA_b1"), ("data", "control", "Flux_0")):
            with self.subTest(role=role, item=item):
                r = self.child(f"dry-{role}-{item}", self.options(truth, role, item, self.pw / f"out-{role}-{item}"), {cap.DRY_RUN_ENV: "1"})
                line = [x for x in r.stdout.splitlines() if x.startswith("DRY-RUN")]
                self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-1500:])
                self.assertEqual(len(line), 1)
                self.assertTrue(line[0].startswith(f"DRY-RUN PASS reached-estimator writer=ll5d_b role={role} product=ll5d_{truth}_{role}_{item}.npz"))

    def stop(self, name, argv, why):
        r = self.child(name, argv, {cap.DRY_RUN_ENV: "1"})
        self.assertEqual(r.returncode, e139.RC_STOP, r.stdout + r.stderr)
        self.assertRegex(r.stdout, why)

    def test_refusals(self):
        out = lambda n: self.pw / f"no-{n}"  # noqa: E731
        old = f"all_{ll5d.TOY_SEEDS['g18'][0]}"
        self.stop("old-seed", self.options("g18", "toy", old, out(1)), "declared seeds")
        self.stop("old-reading", self.options("g18", "toy", f"minus2_{bd.TOY_SEEDS['g18'][0]}", out(2)), "declared seeds")
        null = copy.deepcopy(self.pins)
        null["pins"]["ratio_g18"].update(sha256=None, path=None)
        nullf = self.tmp / "pins-null.json"
        nullf.write_text(json.dumps(null))
        self.stop("null-pin", self.options("g18", "central", "T", out(3), **{"--pins": str(nullf), "--expect-pins-sha256": digest(nullf)}),
                  "UNBOUND.*ratio_g18")
        a = self.options("g18", "central", "T", out(4))
        self.stop("argv-changed", [*a[:-1], "2"], "frozen roster")
        self.stop("not-the-producer", self.options("g18", "central", "T", out(5), **{"--producer-repo": str(REPO)}), "is not M'")

    def test_the_real_record_has_the_fields_that_the_class_check_reads(self):
        """class139.check_member compares the command, the roster and the input manifest: here with the wrapper's own record, not a made-up one."""
        opts, wargv = e139.split_args(self.options("g18", "central", "T", self.pw / "no-record")[1:])
        mode = e139.Mode139(opts, role="central")
        rec = mode.record()
        self.assertEqual((rec["roster_sha256"], rec["input_manifest_sha256"]), (opts["expect_roster_sha256"], opts["expect_input_manifest_sha256"]))
        self.assertTrue({"route", "binding"} <= set(rec))
        src = Path(e139.eb.__file__).read_text()                       # run() adds the writer's own command, as it was given
        self.assertEqual(src.count('"writer_argv": argv,'), 1)
        self.assertEqual(cap.argv_sha256(wargv), cap.argv_sha256([*wargv[:wargv.index("--out") + 1], "/another", *wargv[wargv.index("--out") + 2:]]))

    def test_the_options(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(e139.main(["run", "--", "unfold"]), 2)
            self.assertEqual(e139.main(["run", "--reference-free", "--"]), 2)
            self.assertEqual(e139.main([]), 2)
        with self.assertRaisesRegex(ValueError, "twice"):
            e139.split_args(["--pins", "a", "--pins", "b", "--"])

    def test_the_step_runner_binds_proves_and_leaves_its_receipt(self):
        """run139.py walls: a step that needs no pin, on a folder with no product, so LL5D's own program says REPRICE."""
        out = self.tmp / "walls" / "w.json"
        (self.tmp / "empty").mkdir()
        base = ["--producer-repo", str(PRODUCER), "--expect-pins-sha256", digest(bd.PINS)]
        argv = [*base, "walls", "--", "--unfolds", str(self.tmp / "empty"), "--out", str(out)]
        r = self.child("walls", argv, module="run139")
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        rec = json.loads((out.parent / "w.json.l139.json").read_text())
        self.assertTrue(rec["pass"])
        self.assertEqual((rec["rc"], rec["binding"]["definition"], rec["proof"]["producer_commit"]), (4, "139", bd.MPRIME))
        self.assertTrue(rec["loaded_after"]["pass"])
        r = self.child("walls-again", argv, module="run139")
        self.assertEqual(r.returncode, e139.RC_STOP)
        r = self.child("vicheck-null", [*base, "vicheck", "--", "--out", str(self.tmp / "c.json")], module="run139")
        self.assertEqual(r.returncode, e139.RC_STOP)
        self.assertIn("UNBOUND", r.stdout)


if __name__ == "__main__":
    unittest.main()
