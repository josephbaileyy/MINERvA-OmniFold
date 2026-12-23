"""LL5D-139's job table, node driver and class check (table139, drive139, class139), over made-up members. No unfolding runs: a stand-in for Python
writes each member's files, so the driver's own processes, folders, records and refusals are the real ones.

    python3 -B nd-unfolding/tests/test_launch139.py
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
REPO = ND.parent
for _p in (ND / "ensemble" / "ll5d139", ND / "ensemble", ND):
    sys.path.insert(1, str(_p))
import bind139 as bd  # noqa: E402
import class139 as c139  # noqa: E402
import ens_capture as cap  # noqa: E402
import ensemble_common as ec  # noqa: E402

CODE = {"code_sha256": {"a": "1"}, "ll5d139_code_sha256": {"b": "2"}, "fixval_code_sha256": {"c": "3"}}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fake_member(out: Path, m: dict, t: dict, node: str, job: str, *, value: float = 0.0, code: dict = CODE) -> None:
    """The files of one finished member, with made-up arrays that depend on its name only (and ``value``)."""
    (out / "ensemble-union").mkdir(parents=True)
    rng = np.random.default_rng(int(sha(m["name"].encode())[:8], 16))
    meta = {**c139.expected_meta(m), "input_npz_sha256": t["input_npz_sha256"], "pins_sha256": t["world"]["pins"]["sha256"], "slurm_job": job,
            "seconds_unfold": rng.random()}
    arrays = {"hist": rng.random(16) + value, "meta": np.array(json.dumps(meta))}
    np.savez(out / m["product"], **arrays)
    side = {"definition": "139", "product_identity_sha256": ec.product_identity_sha256(arrays)}
    union = f"{m['name']}.union.npz"
    np.savez(out / "ensemble-union" / union, a=rng.random(9), meta=np.array(json.dumps(side)))
    names = [*c139.RESULT, *(c139.TRUTH if m["role"] in c139.WITH_TRUTH else ())]
    stem = f"RUN-{m['truth']}-{m['role']}-{job}-{os.getpid()}"
    rec = {"verdict": "PASS", "definition": "139", "refused": None, "writer_rc": 0, "route": m["route"], "node": node, "slurm_job": job,
           "binding": {"definition": "139", "pins_file_sha256": t["pins"]["sha256"], "declaration_sha256": bd.DECLARATION_SHA256},
           "side_files": [{"product": m["product"], "controls": {k: {"pass": True} for k in names}}], **code}
    (out / "ensemble-union" / f"{stem}.json").write_text(json.dumps(rec))
    files = {f: ec.sha256_file(out / f) for f in (m["product"], f"ensemble-union/{union}", f"ensemble-union/{stem}.json")}
    (out / f"{stem}.done").write_text(json.dumps({"verdict": "PASS", "products": files, "run_record": f"ensemble-union/{stem}.json"}))
    (out / f"{stem}.l139-after.json").write_text(json.dumps({"pass": True, "done_sha256": ec.sha256_file(out / f"{stem}.done")}))


def stand_in(argv: list[str]) -> int:
    """What the driver starts in place of ``python -B ens_ll5d_139.py run ...``."""
    t = json.loads(Path(os.environ["L139_TABLE"]).read_text())
    w = argv[argv.index("--") + 1:]
    opt = lambda k: w[w.index(k) + 1]  # noqa: E731
    m = next(x for x in t["members"] if (x["truth"], x["role"], x["item"]) == (opt("--truth"), opt("--role"), opt("--items")))
    what = os.environ.get("L139_DO", "")
    if os.environ.get(cap.DRY_RUN_ENV) == "1":
        print("DRY-RUN PASS reached-estimator writer=ll5d_b role=x " + ("" if what == "no-name" else f"product={m['product']} step=1"))
        return 0
    fake_member(Path(opt("--out")), m, t, os.environ["SLURMD_NODENAME"], os.environ["SLURM_JOB_ID"], value=1.0 if what == "differ" else 0.0)
    return 9 if what == "rc" else 0


if sys.argv[1:2] == ["--stand-in"]:
    sys.exit(stand_in(sys.argv[2:]))

import drive139 as d139  # noqa: E402
import read139 as r139  # noqa: E402
import table139 as t139  # noqa: E402


class World(unittest.TestCase):
    """A made-up repository and made-up input files, every pin filled, and the table built from them."""

    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp(prefix="l139-launch-"))
        cls.repo, data = cls.dir / "repo", cls.dir / "data"
        entries = []

        def put(path: Path, raw: bytes) -> dict:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            entries.append({"name": f"{path.parent.name}/{path.name}", "sha256": sha(raw), "receipt": "made/up"})
            return {"path": str(path), "sha256": sha(raw)}
        w = {"schema": t139.SCHEMA_WORLD, "threads": 32, "staged": str(data / "staged"), "cresp": str(data / "cresp.npz")}
        w["files"] = {f: put(data / "in" / f"{f.strip('-')}.bin", f.encode()) for f in t139.FILE_FLAGS}
        w["clip_prep"] = {x: put(data / "seal" / f"gate-{x}.clipprep.npz", x.encode()) for x in ("g18", "ar23")}
        for k in t139.DIRS:
            w[k] = str(data / f"dir_{k}")
            put(data / f"dir_{k}" / "one.bin", k.encode())
        for k in ("pins", "manifest"):
            f = put(cls.repo / "made" / f"{k}.json", b'{"made-up": "' + k.encode() + b'"}')
            w[k] = {"path": f"made/{k}.json", "sha256": f["sha256"]}
        raw = json.dumps({"schema": ec.SCHEMA_INPUTS, "definition": "139", "inputs": entries}).encode()
        (cls.repo / "made" / "inputs.json").write_bytes(raw)
        w["inputs"] = {"path": "made/inputs.json", "sha256": sha(raw)}
        (cls.repo / t139.FENCE).parent.mkdir(parents=True)
        shutil.copy(REPO / t139.FENCE, cls.repo / t139.FENCE)
        pins = json.loads((ND / "ensemble/ll5d139/pins139.json").read_text())
        for i, (k, p) in enumerate(pins["pins"].items()):
            p["sha256"] = p["sha256"] or sha(f"pin {i}".encode())
        for flag, k in (("--npz", "input_npz"), ("--bkg", "bkg_dump")):
            pins["pins"][k]["sha256"] = w["files"][flag]["sha256"]
        cls.pins, cls.world = cls.repo / "made" / "pins139.json", cls.dir / "world.json"
        cls.pins.write_text(json.dumps(pins))
        cls.world.write_text(json.dumps(w))
        cls.t, roster = t139.build(cls.world, cls.pins, cls.repo)
        cls.tables = cls.dir / "tables"
        cls.tables.mkdir()
        raw = json.dumps(cls.t, sort_keys=True).encode()
        (cls.tables / "table139.json").write_bytes(raw)
        (cls.tables / "roster139.tsv").write_bytes(roster)
        cls.t_sha, cls.roster = sha(raw), roster

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir)

    def new(self) -> Path:
        d = Path(tempfile.mkdtemp(prefix="run-", dir=self.dir))
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        return d

    def edited(self, **edit) -> Path:
        w = json.loads(self.world.read_text())
        for k, v in edit.items():
            w[k] = {**w[k], **v} if isinstance(v, dict) else v
        p = self.new() / "world.json"
        p.write_text(json.dumps(w))
        return p


class Table(World):
    def test_the_members_tasks_repeats_and_pilot(self):
        t, m = self.t, {x["name"]: x for x in self.t["members"]}
        self.assertEqual(len(m), 1060)
        flat = [n for task in t["tasks"] for n in task]
        self.assertEqual(flat, [x["name"] for x in t["members"]])
        self.assertEqual({len(x) for x in t["tasks"]}, {4})
        self.assertEqual(sorted(k for j in t["repeats"] for k in j), list(range(265)))
        self.assertEqual([len(j) for j in t["repeats"]], [1, 1] + [4] * 65 + [3])
        self.assertEqual([m[t["tasks"][j[0]][0]]["truth"] for j in t["repeats"][:2]], ["g18", "ar23"])
        with bd.bound("walls"):
            b = bd.modules()["ll5d_b"]
            self.assertEqual(sorted(x["product"] for x in t["members"]), sorted(r139.members(b)))
            self.assertEqual([n + ".npz" for w in t["pilot"] for n in w], [b.product_name(*p) for p in b.PILOT])
        self.assertEqual(sum(x["route"] == "fix" for x in m.values()), 2 * (300 + 50) + 1)

    def test_the_roster_has_every_members_real_command(self):
        for x in (self.t["members"][0], self.t["members"][-1], next(y for y in self.t["members"] if y["role"] == "clipmean")):
            cmd = t139.member_cmd(self.t, x, self.repo, Path("/producer"), self.tables, {"path": "c", "sha256": "d"}, "/some/other/out")
            argv = cmd[cmd.index("--") + 1:]
            row = ec.roster_row(self.roster, "139", "ll5d_b", x["name"], cap.argv_sha256(argv))
            self.assertEqual(row["class"], x["class"])
            self.assertEqual("--clip-prep" in argv, x["role"] == "clipmean")
            with self.assertRaises(ec.Refused):
                ec.roster_row(self.roster, "139", "ll5d_b", x["name"], cap.argv_sha256(argv + ["--threads", "1"]))

    def test_the_same_inputs_give_the_same_table(self):
        self.assertEqual(t139.build(self.world, self.pins, self.repo), (self.t, self.roster))

    def test_a_null_or_a_wrong_digest_refuses(self):
        for edit, why in (({"bank": None}, "UNBOUND"), ({"clip_prep": {"g18": None}}, "UNBOUND"), ({"files": {"--flux-table": None}}, "UNBOUND"),
                          ({"files": {"--npz": {"path": "/x/y", "sha256": "0" * 64}}}, "pinned input_npz"),
                          ({"pins": {"sha256": "0" * 64}}, "another digest"), ({"inputs": {"sha256": "0" * 64}}, "input manifest")):
            with self.subTest(edit=edit), self.assertRaisesRegex(bd.Refusal, why):
                t139.build(self.edited(**edit), self.pins, self.repo)
        with self.assertRaisesRegex(bd.Refusal, "UNBOUND"):
            t139.build(self.world, bd.PINS, REPO)                         # today's pins file has nulls
        with self.assertRaisesRegex(bd.Refusal, "UNBOUND"):
            t139.load_world(t139.WORLD, bd.read_pins(self.pins), clip_prep=False)

    def test_the_steps_commands(self):
        w = t139.load_world(self.world, bd.read_pins(self.pins), clip_prep=False)
        pins = {"path": "made/pins139.json", "sha256": "e" * 64}
        gate = t139.step_cmd(w, pins, "gate-ar23", self.repo, Path("/p"), Path("/o/g.json"), ("/c.json", "1" * 64, "2" * 64))
        i = gate.index("--")
        self.assertEqual(gate[i - 1], "gate")
        self.assertEqual(gate[gate.index("--cresp") + 1], w["cresp"])
        self.assertLess(gate.index("--cresp"), i)
        self.assertEqual(gate[gate.index("--truth") + 1], "ar23")
        import ll5d
        for step, cal in (("calib", None), ("vicheck", None), ("gate-g18", ("/c", "1", "2"))):
            cmd = t139.step_cmd(w, pins, step, self.repo, Path("/p"), self.new() / "o.json", cal)
            seen = {}
            with mock.patch.object(ll5d, "calib_main", lambda a: seen.update(vars(a)) or {"verdict": "PASS", "atime": {"moved": []}}), \
                    mock.patch.object(ll5d, "vicheck_main", ll5d.calib_main), mock.patch.object(ll5d, "gate_main", ll5d.calib_main), \
                    contextlib.redirect_stdout(io.StringIO()):
                for name in ("calib_main", "vicheck_main", "gate_main"):
                    setattr(ll5d, name, lambda a: seen.update(vars(a)) or {"verdict": "PASS", "atime": {"moved": []}})
                j = cmd.index("--")
                ll5d.main([cmd[j - 1], *cmd[j + 1:]])                       # LL5D's own parser takes every argument
            self.assertEqual(seen["cmd"], step.split("-")[0])
        for step, cal in (("calib", ("a", "b", "c")), ("gate-g18", None), ("readout", None)):
            with self.assertRaises(bd.Refusal):
                t139.step_cmd(w, pins, step, self.repo, Path("/p"), Path("/o"), cal)


class Driver(World):
    def setUp(self):
        self.pw = self.new()
        self.python = self.dir / "python"
        if not self.python.exists():
            self.python.write_text(f'#!/bin/sh\nshift\nexec "{sys.executable}" -B "{Path(__file__).resolve()}" --stand-in "$@"\n')
            self.python.chmod(0o755)
        self.srun = self.dir / "srun"
        if not self.srun.exists():                                     # drops its own three arguments, then runs the step
            self.srun.write_text('#!/bin/sh\n[ "$1 $2" = "--gres=none --job-name" ] || exit 77\nshift 3\nexec "$@"\n')
            self.srun.chmod(0o755)
        self.table = self.tables / "table139.json"

    def drive(self, which, index=0, *, node="n1", job="100", do="", pw=None, **env):
        real = d139.parse

        def parse(argv):
            a = real(argv)
            a.srun, a.python = [str(self.srun), "--gres=none"], str(self.python)
            return a
        env = {"SLURMD_NODENAME": node, "SLURM_JOB_ID": job, "L139_TABLE": str(self.table), "L139_DO": do, **env}
        cwd = os.getcwd()
        out = io.StringIO()
        try:
            with mock.patch.object(d139, "parse", parse), mock.patch.object(d139, "deploy", lambda a: {"made-up": True}), mock.patch.dict(os.environ, env), \
                    contextlib.redirect_stdout(out):
                rc = d139.main(["--pass", which, "--index", str(index), "--pw", str(pw or self.pw), "--wrapper", str(self.repo), "--producer", "/producer",
                                "--table", f"{self.table}:{self.t_sha}"])
        finally:
            os.chdir(cwd)
        self.said = out.getvalue()
        return rc, self.said

    def rec(self, *parts):
        return json.loads(self.pw.joinpath(*parts, "launch-run.json").read_text())

    def test_first_main_and_a_repeat(self):
        self.assertEqual(self.drive("first")[0], 0)
        alone = self.t["repeats"][0]
        self.assertEqual(self.drive("main", alone[0], node="n1", job="101")[0], 0)
        r = self.rec("main", f"task-{alone[0]}")
        self.assertEqual((len(r["members"]), r["node"], r["verdict"]), (4, "n1", "PASS"))
        rc, out = self.drive("repeat", 0, node="n1", job="102")
        self.assertEqual(rc, d139.RC_SAME_NODE)
        self.assertIn('"written": "nothing"', out)
        self.assertFalse((self.pw / "repeat").exists())
        self.assertEqual(self.drive("repeat", 0, node="n2", job="101")[0], 2)                  # the original's own job
        self.assertFalse((self.pw / "repeat").exists())
        self.assertEqual(self.drive("repeat", 0, node="n2", job="102")[0], 0)
        r = self.rec("repeat", "job-0")
        self.assertTrue(r["alone_on_the_node"] and all(x["equal_to_the_original"] for x in r["members"].values()))
        self.assertEqual(self.drive("repeat", 0, node="n3", job="103")[0], 2)                  # its folder exists

    def test_a_repeat_of_four_avoids_all_four_nodes(self):
        self.drive("first")
        ks = self.t["repeats"][2]
        for i, k in enumerate(ks):
            if i == 3:                                                                         # one original is not there yet
                self.assertEqual(self.drive("repeat", 2, node="n9", job="900")[0], 2)
            self.assertEqual(self.drive("main", k, node=f"n{i}", job=str(200 + i))[0], 0)
        for i in range(4):
            self.assertEqual(self.drive("repeat", 2, node=f"n{i}", job="900")[0], d139.RC_SAME_NODE)
        self.assertEqual(self.drive("repeat", 2, node="n9", job="900")[0], 0)
        self.assertEqual(len(self.rec("repeat", "job-2")["members"]), 4)

    def test_a_repeat_that_differs_and_a_member_that_fails(self):
        self.drive("first")
        k = self.t["repeats"][0][0]
        self.assertEqual(self.drive("main", k + 1, do="rc")[0], 1)
        self.assertEqual(self.rec("main", f"task-{k + 1}")["verdict"], "FAIL")
        self.assertEqual(self.drive("main", k)[0], 0)
        self.assertEqual(self.drive("repeat", 0, node="n2", job="102", do="differ")[0], 1)
        self.assertFalse(next(iter(self.rec("repeat", "job-0")["members"].values()))["equal_to_the_original"])

    def test_refusals_before_anything_runs(self):
        self.assertEqual(self.drive("main", 0)[0], 2)                                         # no census yet
        self.drive("first")
        for rc_out in (self.drive("main", 265), self.drive("pilot", 3), self.drive("repeat", 68), self.drive("main", 0, ENS_DRY_RUN="1"),
                       self.drive("main", 0, node=""), self.drive("debug")):
            self.assertEqual(rc_out[0], 2, rc_out[1])
        self.assertFalse((self.pw / "main").exists())
        census = self.pw / "first" / "census.json"
        census.write_bytes(census.read_bytes() + b"\n")
        self.assertEqual(self.drive("main", 0)[0], 2)

    def test_an_input_that_is_not_the_manifests_fails_the_first_pass(self):
        extra = Path(self.t["world"]["bank"]) / "extra.bin"
        extra.write_bytes(b"x")
        self.addCleanup(extra.unlink)
        self.assertEqual(self.drive("first")[0], 1)
        self.assertIn("file set", self.rec("first")["why"])
        self.assertEqual(self.drive("main", 0)[0], 2)

    def test_the_debug_pass(self):
        pw = self.new() / "ensemble-debug-l139"
        pw.mkdir()
        self.assertEqual(self.drive("debug", pw=pw)[0], 2)                                    # no marker
        (pw / cap.DEBUG_PW_MARKER).write_text(json.dumps({"schema": cap.DEBUG_PW_SCHEMA}))
        self.assertEqual(self.drive("main", 0, pw=pw)[0], 2)                                  # production never runs there
        self.assertEqual(self.drive("debug", pw=pw)[0], 0)
        r = json.loads((pw / "debug" / "launch-run.json").read_text())
        self.assertEqual((len(r["members"]), r["verdict"]), (10, "PASS"))
        self.assertEqual(list(pw.rglob("*.npz")), [])
        self.assertNotIn(cap.DRY_RUN_ENV, os.environ)

    def test_a_debug_member_without_its_line_fails(self):
        pw = self.new() / "ensemble-debug-l139"
        pw.mkdir()
        (pw / cap.DEBUG_PW_MARKER).write_text(json.dumps({"schema": cap.DEBUG_PW_SCHEMA}))
        self.assertEqual(self.drive("debug", pw=pw, do="no-name")[0], 1)

    def test_a_protected_path_or_a_tape_folder_refuses(self):
        root = d139.rp.fence_roots(self.repo, self.t["fence"])[0]
        for r in (root, root + "/x", str(Path(root).parent), "/a/.tape/b"):
            with self.subTest(r=r), self.assertRaises(d139.STOPS):
                d139.no_blinded({"m": ["x"]}, [r], self.t["fence"], self.repo)


class ClassCheck(World):
    def small(self) -> dict:
        """Two tasks and a control's task, with one repeat job each and one of two."""
        t = copy.deepcopy(self.t)
        tasks = [t["tasks"][k] for k in (0, 132, 264, 60)]
        keep = {n for x in tasks for n in x}
        t.update(tasks=tasks, members=[m for m in t["members"] if m["name"] in keep], repeats=[[0], [1], [2, 3]])
        return t

    def fill(self, run: Path, t: dict, t_sha: str = "T"):
        m = {x["name"]: x for x in t["members"]}

        def one(root, kind, i, names, node, job):
            for n in names:
                fake_member(root / n, m[n], t, node, job)
            (root / "launch-run.json").write_text(json.dumps({"schema": c139.SCHEMA_RUN, "pass": kind, "index": i, "table_sha256": t_sha, "verdict": "PASS",
                                                              "node": node, "slurm_job": job}))
        for k, names in enumerate(t["tasks"]):
            one(run / "main" / f"task-{k}", "main", k, names, f"n{k}", f"1{k}")
        for j, ks in enumerate(t["repeats"]):
            one(run / "repeat" / f"job-{j}", "repeat", j, [t["tasks"][k][0] for k in ks], f"r{j}", f"2{j}")

    def test_the_whole_set_passes_and_the_reading_program_takes_it(self):
        run, flat = self.new(), self.new() / "flat"
        self.fill(run, self.t, self.t_sha)
        out = self.new() / "v.json"
        with contextlib.redirect_stdout(io.StringIO()):
            rc = c139.main(["--run", str(run), "--table", str(self.tables / "table139.json"), "--expect-table-sha256", self.t_sha, "--out", str(out), "--flat", str(flat)])
        v = json.loads(out.read_text())
        self.assertEqual((rc, v["failed"], v["n_members"], v["n_repeats"]), (0, [], 1060, 265))
        with bd.bound("walls"):
            r139.class_checked(flat / "unfolds", out, ec.sha256_file(out), bd.modules()["ll5d_b"])
        for p, want in v["unions"].items():
            self.assertEqual(ec.sha256_file(flat / "unions" / p.replace(".npz", ".union.npz")), want)

    def test_each_fault_fails(self):
        t = self.small()
        good = self.new()
        self.fill(good, t)
        self.assertEqual(c139.verify(good, t, "T")["failed"], [])
        name = t["tasks"][1][0]
        m = {x["name"]: x for x in t["members"]}[name]
        main, again = f"main/task-1/{name}", f"repeat/job-1/{name}"

        def js(path: Path, **edit):
            path.write_text(json.dumps({**json.loads(path.read_text()), **edit}))

        def redo(run, where, node, job, **k):
            shutil.rmtree(run / where)
            fake_member(run / where, m, t, node, job, **k)

        def other_member(run):
            shutil.rmtree(run / main)
            x = {**m, "item": "other"}
            fake_member(run / main, x, t, "n1", "11")
        faults = {
            "a missing member": lambda r: shutil.rmtree(r / main),
            "a missing task record": lambda r: (r / "main/task-1/launch-run.json").unlink(),
            "a task that failed": lambda r: js(r / "main/task-1/launch-run.json", verdict="FAIL"),
            "another table": lambda r: js(r / "main/task-1/launch-run.json", table_sha256="U"),
            "a changed product": lambda r: (r / main / m["product"]).write_bytes((r / main / m["product"]).read_bytes() + b"x"),
            "an extra product": lambda r: shutil.copy(r / main / m["product"], r / main / "x.npz"),
            "another member's product": other_member,
            "a member on another node": lambda r: redo(r, main, "n7", "11"),
            "a repeat that differs": lambda r: redo(r, again, "r1", "21", value=1.0),
            "a repeat on its original's node": lambda r: (redo(r, again, "n1", "21"), js(r / "repeat/job-1/launch-run.json", node="n1")),
            "a repeat in its original's job": lambda r: (redo(r, again, "r1", "11"), js(r / "repeat/job-1/launch-run.json", slurm_job="11")),
            "a missing repeat": lambda r: shutil.rmtree(r / again),
            "other code": lambda r: redo(r, main, "n1", "11", code={**CODE, "code_sha256": {"a": "9"}}),
            "a folder the table doesn't have": lambda r: (r / "main/task-9").mkdir(),
            "no check after the run": lambda r: next((r / main).glob("*.l139-after.json")).unlink(),
        }
        for what, do in faults.items():
            run = self.new() / "run"
            shutil.copytree(good, run)
            do(run)
            with self.subTest(what=what):
                v = c139.verify(run, t, "T")
                self.assertEqual(v["verdict"], "FAIL")
                self.assertTrue(v["failed"])
                if "node" in what and "repeat" in what:
                    self.assertTrue(any(x.startswith("STOP repeat 1") for x in v["failed"]), v["failed"])

    def test_the_records_own_faults(self):
        t = self.small()
        m = t["members"][0]
        for edit in ({"verdict": "FAIL"}, {"definition": "135"}, {"writer_rc": 8}, {"refused": "x"}, {"route": "fix"}, {"binding": {}}, {"side_files": []},
                     {"side_files": [{"product": m["product"], "controls": {}}]}):
            d = self.new() / "m"
            fake_member(d, m, t, "n", "1")
            self.assertEqual(c139.check_member(d, m, t)["node"], "n")
            f = next((d / "ensemble-union").glob("RUN-*.json"))
            f.write_text(json.dumps({**json.loads(f.read_text()), **edit}))
            done = next(d.glob("*.done"))
            dd = json.loads(done.read_text())
            dd["products"][f"ensemble-union/{f.name}"] = ec.sha256_file(f)
            done.write_text(json.dumps(dd))
            after = next(d.glob("*.l139-after.json"))
            after.write_text(json.dumps({"pass": True, "done_sha256": ec.sha256_file(done)}))
            with self.subTest(edit=edit), self.assertRaises(bd.Refusal):
                c139.check_member(d, m, t)


if __name__ == "__main__":
    unittest.main()
