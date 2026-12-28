"""The new statistical replicas at 139.57 MeV: stat139.py (list and runner), drive_stat139.py (node driver) and class_stat139.py (check and class verdict), over
made-up files. OmniFold isn't run: the real command line stops at the estimator's first step (ENS_DRY_RUN=1), and the driver starts a stand-in.

    python3 -B nd-unfolding/tests/test_stat139.py [List|RealCommand|Driver|Class ...]
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import signal
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_launch139 as tl139  # noqa: E402  (sets the import paths)
from test_launch139 import CODE, c139, ec, fake_member, sha  # noqa: E402

import bind139 as bd  # noqa: E402
import ens_capture as cap  # noqa: E402
import stat139 as st  # noqa: E402
import table139 as t139  # noqa: E402


def fake_call(out: Path, c: dict, t: dict, s: dict, node: str, job: str, *, value: float = 0.0, argv=None, rec=None, mine=None, meta=None, after=None, link=None, code=CODE) -> None:
    """The files of one finished call. A replica's made-up arrays depend on its name only (and ``value``), as fake_member's do."""
    (out / "ensemble-union").mkdir(parents=True)
    stem, files, side = f"RUN-{c['truth']}-stat-{job}-{os.getpid()}", {}, []
    for m in st.members(c):
        rng = np.random.default_rng(int(sha(m["name"].encode())[:8], 16))
        head = {**c139.expected_meta(m), "input_npz_sha256": t["input_npz_sha256"], "pins_sha256": t["world"]["pins"]["sha256"], "slurm_job": job, "seconds_unfold": rng.random(),
                **(meta or {})}
        arrays = {"hist": rng.random(16) + value, "meta": np.array(json.dumps(head))}
        np.savez(out / m["product"], **arrays)
        union = f"ensemble-union/{m['name']}.union.npz"
        np.savez(out / union, a=rng.random(9), meta=np.array(json.dumps({"definition": "139", "product_identity_sha256": link or ec.product_identity_sha256(arrays)})))
        side.append({"product": m["product"], "controls": {k: {"pass": True} for k in c139.RESULT}})
        files.update({f: ec.sha256_file(out / f) for f in (m["product"], union)})
    r = {"verdict": "PASS", "definition": "139", "refused": None, "writer_rc": 0, "route": "fix", "node": node, "slurm_job": job,
         "writer_argv": argv or t139.writer_argv(t["world"], st.as_member(c), out), "roster_sha256": s["roster_sha256"], "input_manifest_sha256": t["world"]["inputs"]["sha256"],
         "binding": {"definition": "139", "pins_file_sha256": t["pins"]["sha256"], "declaration_sha256": bd.DECLARATION_SHA256},
         "side_files": side, "a2": {"override": c["items"][0] > 50}, "stat_meta": {"pass": True}, **code, **(rec or {})}
    f = f"ensemble-union/{stem}.json"
    (out / f).write_text(json.dumps(r))
    files[f] = ec.sha256_file(out / f)
    done = out / f"{stem}.done"
    done.write_text(json.dumps({"verdict": "PASS", "products": files, "run_record": f}))
    (out / f"{stem}.l139-after.json").write_text(json.dumps({"pass": True, "done_sha256": ec.sha256_file(done), **(after or {})}))
    one = t139.writer_argv(t["world"], {"truth": c["truth"], "role": "stat", "item": "1"}, "/out")
    (out / f"{stem}.stat139.json").write_text(json.dumps({
        "schema": st.SCHEMA_RUN, "done": done.name, "done_sha256": ec.sha256_file(done), "items": c["items"], "base_roster_sha256": t["roster_sha256"],
        "reference_argv_sha256": cap.argv_sha256(one), "stat139_sha256": "c" * 64, **(mine or {})}))


def stand_in(argv: list[str]) -> int:
    """What the driver starts in place of ``python -B stat139.py ... run ...``."""
    t, s = (json.loads(Path(os.environ[k]).read_text()) for k in ("L139_TABLE", "L139_LIST"))
    w = argv[argv.index("--") + 1:]
    opt = lambda k: w[w.index(k) + 1]  # noqa: E731
    c = st.call(opt("--truth"), [int(x) for x in opt("--items").split(",")])
    what, _, whom = os.environ.get("L139_DO", "").partition("@")
    what = what if whom in ("", c["name"]) else ""
    if what == "dies":
        return 7
    if what == "hangs":                                                        # until the test's time limit, as a call in a part that is cut off
        time.sleep(60)
    fake_call(Path(opt("--out")), c, t, s, os.environ["SLURMD_NODENAME"], os.environ["SLURM_JOB_ID"], argv=w, value=1.0 if what == "differs" else 0.0)
    if what == "litter":
        for i in range(20):
            (Path(opt("--out")) / f"x{i}").write_text("x")
    return 9 if what == "rc" else 0


if sys.argv[1:2] == ["--stand-in-stat"]:
    sys.exit(stand_in(sys.argv[2:]))

import class_stat139 as cs  # noqa: E402
import drive_stat139 as ds  # noqa: E402
import test_ens_ll5d_139 as te  # noqa: E402

Refusal = (bd.Refusal, ec.Refused)


class Made(tl139.World):
    """The made-up table, its list of replicas, and the main run's eight replicas that the controls are compared with."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.s, cls.sroster = st.build(cls.t, cls.t_sha)
        d = cls.dir / "stat-tables"
        d.mkdir()
        cls.listf, cls.table = d / "stat139.json", cls.tables / "table139.json"
        cls.listf.write_text(json.dumps(cls.s))
        (d / st.ROSTER).write_bytes(cls.sroster)
        cls.s_sha = ec.sha256_file(cls.listf)
        cls.main = cls.dir / "main-run"
        (cls.main / "first").mkdir(parents=True)
        (cls.main / "first" / "launch-run.json").write_text("{}")
        old = {m["name"]: m for x in st.TUNES for m in st.members(st.call(x, st.CONTROLS))}
        for k, names in enumerate(cls.t["tasks"]):
            if not set(names) & set(old):
                continue
            root, rows = cls.main / "main" / f"task-{k}", {}
            for n in set(names) & set(old):
                fake_member(root / n, old[n], cls.t, f"n{k}", f"1{k}")
                rows[n] = {"product_sha256": ec.sha256_file(root / n / f"{n}.npz"), "union_sha256": ec.sha256_file(root / n / "ensemble-union" / f"{n}.union.npz")}
            (root / "launch-run.json").write_text(json.dumps({"schema": c139.SCHEMA_RUN, "pass": "main", "index": k, "table_sha256": cls.t_sha, "verdict": "PASS",
                                                              "node": f"n{k}", "slurm_job": f"1{k}", "members": rows}))


class List(Made):
    def test_every_replica_once_and_the_controls(self):
        got = {t: [] for t in st.TUNES}
        for c in [*self.s["trial"], *(c for x in self.s["tasks"] for c in x)]:
            got[c["truth"]] += c["items"]
        for t in st.TUNES:
            self.assertEqual(sorted(got[t]), sorted([1, 2, 3, 4, *range(51, 2001)]))
        self.assertEqual((len(self.s["trial"]), [len(x) for x in self.s["tasks"]]), (8, [65] * 8 + [64] * 4))
        self.assertLessEqual(max(len(c["items"]) for x in self.s["tasks"] for c in x), 5)

    def test_the_roster_has_each_calls_real_command(self):
        c = self.s["tasks"][3][1]
        want = cap.argv_sha256(t139.writer_argv(self.t["world"], st.as_member(c), "/another/folder"))
        for b in c["items"]:
            self.assertEqual(ec.roster_row(self.sroster, "139", "ll5d_b", f"ll5d_{c['truth']}_stat_{b}", want)["class"], "LL5D null roles")
        with self.assertRaises(ec.Refused):
            ec.roster_row(self.sroster, "139", "ll5d_b", f"ll5d_{c['truth']}_stat_1", want)

    def test_the_list_is_only_this_tables(self):
        self.assertEqual(st.read_list(self.listf, self.s_sha, self.t, self.t_sha), self.s)
        s = json.loads(self.listf.read_text())
        s["tasks"][0][0]["items"][0] = 77
        f = self.new() / "x.json"
        f.write_text(json.dumps(s))
        for args in ((f, ec.sha256_file(f), self.t, self.t_sha), (self.listf, "0" * 64, self.t, self.t_sha), (self.listf, self.s_sha, self.t, "0" * 64)):
            with self.assertRaises(bd.Refusal):
                st.read_list(*args)

    def test_the_reference_is_the_main_runs_replica_1(self):
        wargv = t139.writer_argv(self.t["world"], st.as_member(self.s["tasks"][0][0]), "/out")
        ref = st.reference(wargv, self.roster)
        self.assertEqual(ref[ref.index("--items") + 1], "1")
        bad = list(wargv)
        bad[bad.index("--threads") + 1] = "31"
        for x in (bad, [*wargv, "--items", "60"]):
            with self.assertRaises(Refusal):
                st.reference(x, self.roster)

    def test_the_command_line_writes_both_files_once(self):
        out = self.new() / "made"
        with contextlib.redirect_stdout(io.StringIO()) as o:
            rc = [st.main(["list", "--table", f"{self.table}:{self.t_sha}", "--out", str(out)]) for _ in range(2)]
        said = json.loads(o.getvalue().splitlines()[0])
        self.assertEqual((rc, said["replicas"], said["tasks"], said["list_sha256"]), ([0, 2], 3908, 12, ec.sha256_file(out / "stat139.json")))
        self.assertEqual((out / st.ROSTER).read_bytes(), self.sroster)


class RealCommand(te.CommandLine):
    """``stat139.py ... run ...`` in its own process, over LL5D's made-up world and a real producer checkout, up to the estimator."""

    @classmethod
    def setUpClass(cls):
        te.setUpModule()
        cls.addClassCleanup(te.tearDownModule)
        super().setUpClass()

    def argv(self, items, out, truth="g18", role="stat", first=None, **change):
        """The options of a call, with a roster of its own; and the made-up main run's roster, which has replica 1."""
        o = super().options(truth, role, items, out)
        w = o[o.index("--") + 1:]
        roster = self.tmp / f"r-{out.name}.tsv"
        head = f"# {ec.SCHEMA_ROSTER}\n" + "\t".join(ec.ROSTER_COLUMNS) + "\n"
        roster.write_text(head + "".join("\t".join(["139", "LL5D null roles", "ll5d_b", f"ll5d_{truth}_{role}_{b}", cap.argv_sha256(w)]) + "\n" for b in items.split(",")))
        o[o.index("--roster") + 1], o[o.index("--expect-roster-sha256") + 1] = str(roster), te.digest(roster)
        base = self.tmp / f"base-{out.name}.tsv"
        one = self.wargv(truth, "stat", "1", "/out")
        if first:
            one[one.index("--threads") + 1] = first
        base.write_text(head + "\t".join(["139", "LL5D null roles", "ll5d_b", f"ll5d_{truth}_stat_1", cap.argv_sha256(one)]) + "\n")
        return ["--base-roster", str(base), "--expect-base-roster-sha256", te.digest(base), *o]

    def dry(self, name, argv):
        return self.child(f"stat-{name}", argv, {te.cap.DRY_RUN_ENV: "1"}, module="stat139")

    def test_each_route_reaches_the_estimator_with_its_real_arguments(self):
        for truth, items in (("g18", "51,52,53"), ("ar23", "1993,1994,1995,1996,1997"), ("ar23", "1,2,3,4")):
            with self.subTest(items=items):
                first = items.split(",")[0]
                r = self.dry(first, self.argv(items, self.pw / f"s-{truth}-{first}", truth))
                self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-1500:])
                self.assertIn(f"DRY-RUN PASS reached-estimator writer=ll5d_b role=stat product=ll5d_{truth}_stat_{first}.npz", r.stdout)

    def test_refusals(self):
        for name, argv, why in (
                ("another-first", self.argv("51,52", self.pw / "no-1", first="2"), "roster"),
                ("above", self.argv("2000,2001", self.pw / "no-2"), "not a row of new ones"),
                ("gap", self.argv("51,53", self.pw / "no-3"), "not a row of new ones"),
                ("old", self.argv("49,50", self.pw / "no-4"), "not a row of new ones"),
                ("role", self.argv("T", self.pw / "no-5", role="central"), "ValueError|statistical")):
            with self.subTest(name=name):
                r = self.dry(name, argv)
                self.assertEqual(r.returncode, te.e139.RC_STOP, r.stdout + r.stderr)
                self.assertRegex(r.stdout, why)
                self.assertNotIn("reached-estimator", r.stdout)

    def test_without_this_program_the_writer_refuses_a_new_replica(self):
        a = self.argv("51,52", self.pw / "bare")
        r = self.child("stat-bare", a[4:], {te.cap.DRY_RUN_ENV: "1"})
        self.assertEqual(r.returncode, te.e139.RC_STOP)
        self.assertIn("stat-reference-argv", r.stdout)

    test_the_real_record_has_the_fields_that_the_class_check_reads = None
    test_the_options = None
    test_the_step_runner_binds_proves_and_leaves_its_receipt = None


class Driver(Made):
    def setUp(self):
        self.pw = self.new()
        self.python = self.dir / "python"
        self.python.write_text(f'#!/bin/sh\nshift\nexec "{sys.executable}" -B "{Path(__file__).resolve()}" --stand-in-stat "$@"\n')
        self.python.chmod(0o755)
        self.srun = self.dir / "srun"
        self.srun.write_text('#!/bin/sh\n[ "$1 $2" = "--exact --job-name" ] || exit 77\nshift 3\nexec "$@"\n')
        self.srun.chmod(0o755)

    def drive(self, step, part=0, what="", job="100", nodes=None, last="1000"):
        real, cwd, out = ds.parse, os.getcwd(), io.StringIO()

        def parse(argv):
            a = real(argv)
            a.srun, a.python, a.poll = [str(self.srun), "--exact"], str(self.python), 0.02
            return a
        env = {"SLURMD_NODENAME": "n1", "SLURM_JOB_ID": job, "L139_TABLE": str(self.table), "L139_LIST": str(self.listf), "L139_DO": what}
        argv = ["--step", step, "--part", str(part), "--pw", str(self.pw), "--wrapper", str(self.repo), "--producer", "/producer", "--main", str(self.main),
                "--table", f"{self.table}:{self.t_sha}", "--list", f"{self.listf}:{self.s_sha}", "--last-start", last, *(["--nodes", str(nodes)] if nodes else [])]
        try:
            with mock.patch.object(ds, "parse", parse), mock.patch.object(ds.d139, "deploy", lambda a: {"made-up": True}), mock.patch.dict(os.environ, env), \
                    contextlib.redirect_stdout(out):
                rc = ds.main(argv)
        finally:
            os.chdir(cwd)
        self.said = out.getvalue()
        return rc

    def rec(self, name):
        return json.loads((self.pw / "stat" / name / "launch-run.json").read_text())

    def test_the_trial_a_task_and_a_crash_at_the_end(self):
        self.assertEqual(self.drive("all"), 2)                                                 # no trial yet
        self.assertEqual(self.drive("trial"), 0, self.said)
        r = self.rec("trial-0")
        self.assertEqual((r["verdict"], sum(x["replicas"] for x in r["members"].values()), r["main_run"]), ("PASS", 32, self.main.name))
        self.assertEqual(self.drive("trial"), 2)                                               # once
        n = self.s["tasks"][11][1]["name"]
        self.assertEqual(self.drive("all", 11, what=f"rc@{n}"), 1)                             # it passed every check and then crashed: the others count, and go on
        r = self.rec("all-11")
        self.assertEqual({k: x["verdict"] for k, x in r["members"].items()}, {c["name"]: "FAIL" if c["name"] == n else "PASS" for c in self.s["tasks"][11]})
        head, rows = cs.rows_of(self.pw / "stat/all-11", "all", 11, self.t_sha, self.s_sha)
        self.assertEqual((head["node"], {k: x["verdict"] for k, x in rows.items()}), ("n1", {k: x["verdict"] for k, x in r["members"].items()}))
        self.assertEqual(self.drive("all", 12), 2)                                             # there is no such part
        for k in range(11):                                                                    # the other parts, by their lines alone
            self.lines(k, self.s["tasks"][k])
        self.assertEqual(self.drive("rest", nodes=2), 2)                                       # one call needs one node
        self.assertEqual(self.drive("rest", nodes=1), 0, self.said)
        self.assertEqual(list(self.rec("rest-0")["members"]), [n])
        self.assertEqual(self.drive("rest", nodes=1), 2)                                       # once

    def lines(self, k, calls, tail=""):
        d = self.pw / "stat" / f"all-{k}"
        d.mkdir()
        head = {"schema": c139.SCHEMA_RUN, "pass": "stat-all", "index": k, "table_sha256": self.t_sha, "list_sha256": self.s_sha}
        (d / "rows.jsonl").write_text("".join(json.dumps(x) + "\n" for x in (head, *({"name": c["name"], "verdict": "PASS"} for c in calls))) + tail)

    def test_the_calls_of_a_part_follow_each_other(self):
        self.assertEqual(self.drive("trial"), 0, self.said)
        most, real = [], ds.rp.launch

        def launch(*a, **k):
            most.append(sum(p.poll() is None for p in procs))
            x = real(*a, **k)
            procs.append(x[0])
            return x
        procs = []
        with mock.patch.object(ds.rp, "launch", launch):
            self.assertEqual(self.drive("all", 8), 0, self.said)
        self.assertEqual((len(most), max(most)), (64, 7))                                      # never more than eight at a time

    def test_nothing_starts_late_or_after_a_failure(self):
        self.assertEqual(self.drive("trial"), 0, self.said)
        self.assertEqual(self.drive("all", 9, last="-1"), 1)
        x = self.rec("all-9")["members"]
        self.assertEqual({(v["why"], v["may_run_again"]) for v in x.values()}, {("not started: no time left", True)})
        self.assertEqual(cs.rows_of(self.pw / "stat/all-9", "all", 9, self.t_sha, self.s_sha)[1], {})
        bad = self.s["tasks"][10][2]["name"]
        self.assertEqual(self.drive("all", 10, what=f"dies@{bad}"), 1)
        x = self.rec("all-10")["members"]
        self.assertFalse(x[bad]["may_run_again"])
        self.assertGreater(sum(v.get("why") == "not started: another call failed" for v in x.values()), 0)
        with self.assertRaisesRegex(bd.Refusal, "1 calls failed.*" + bad):
            ds.rest(self.pw, self.s, self.t_sha, self.s_sha, 1)

    def test_a_part_that_is_cut_off_keeps_what_had_ended(self):
        self.assertEqual(self.drive("trial"), 0, self.said)
        slow = self.s["tasks"][3][5]["name"]
        pid = os.fork()
        if not pid:                                                                            # the driver in a process of its own, which is killed as Slurm does it
            os.setsid()
            os._exit(self.drive("all", 3, what=f"hangs@{slow}"))
        f, t0 = self.pw / "stat/all-3/rows.jsonl", time.monotonic()
        while (not f.exists() or f.read_text().count("\n") < 65) and time.monotonic() - t0 < 50:
            time.sleep(0.1)
        os.killpg(pid, signal.SIGKILL)
        os.waitpid(pid, 0)
        self.assertFalse((self.pw / "stat/all-3/launch-run.json").exists())
        for k in set(range(12)) - {3, 7}:                                                      # part 7 never started
            self.lines(k, self.s["tasks"][k], tail='{"name": "cut sho')
        got = ds.rest(self.pw, self.s, self.t_sha, self.s_sha, 2)
        self.assertEqual(sorted(c["name"] for x in got for c in x), sorted([slow, *(c["name"] for c in self.s["tasks"][7])]))
        self.assertEqual([len(x) for x in got], [33, 33])
        with self.assertRaisesRegex(bd.Refusal, "66 calls are missing, which takes 2 nodes and not 1"):
            ds.rest(self.pw, self.s, self.t_sha, self.s_sha, 1)
        (self.pw / "stat/all-0/rows.jsonl").write_text((self.pw / "stat/all-1/rows.jsonl").read_text())
        with self.assertRaisesRegex(bd.Refusal, "another one's"):
            ds.rest(self.pw, self.s, self.t_sha, self.s_sha, 2)

    def test_a_control_that_differs_and_a_call_that_dies(self):
        self.assertEqual(self.drive("trial", what="differs@stat-g18-1-4"), 1)
        x = self.rec("trial-0")["members"]
        self.assertIn("differs from the main run", x["stat-g18-1-4"]["why"])
        self.assertEqual([k for k, v in x.items() if v["verdict"] != "PASS"], ["stat-g18-1-4"])
        self.assertEqual(self.drive("all"), 2)
        self.pw = self.new()
        self.assertEqual(self.drive("trial", what="dies@stat-ar23-51-54"), 1)
        self.assertFalse(self.rec("trial-0")["members"]["stat-ar23-51-54"]["may_run_again"])
        self.assertEqual(self.drive("rest", nodes=12), 2)

    def test_the_calls_go_through_the_check_of_protected_paths_first(self):
        with mock.patch.object(ds.d139, "no_blinded", side_effect=[None, bd.Refusal("a protected path")]) as f:      # the first pass, then the calls
            self.assertEqual(self.drive("trial"), 2)
        cmds, reads = f.call_args.args[:2]
        self.assertEqual(set(cmds), {c["name"] for c in self.s["trial"]})
        self.assertIn(str(self.main), reads)
        self.assertFalse((self.pw / "stat/trial-0/logs").exists())

    def test_too_many_files(self):
        self.assertEqual(self.drive("trial", what="litter"), 1)
        self.assertIn("over the cap", self.rec("trial-0")["why"])

    def test_the_trials_times_decide(self):
        self.assertEqual(self.drive("trial"), 0, self.said)
        f = self.pw / "stat/trial-0/launch-run.json"
        r = json.loads(f.read_text())
        for x in r["members"].values():
            x["seconds"] = 4 * 900.0
        f.write_text(json.dumps(r))
        self.assertEqual(ds.trial_ok(self.pw, self.t_sha, self.s_sha), (900, 900))
        ok = ["ok", "--pw", str(self.pw), "--table", f"{self.table}:{self.t_sha}", "--list", f"{self.listf}:{self.s_sha}"]
        with contextlib.redirect_stdout(io.StringIO()) as o:
            self.assertEqual((ds.main(ok), ds.main([*ok, "--nodes", "12"])), (0, 0))           # nothing of `all` is there
        self.assertIn("[65, 65, 65, 65, 65, 65, 65, 65, 64, 64, 64, 64] on 12 nodes", o.getvalue())
        for each, one, why in ((900, 1571, "1571 s in the slowest"), (1101, 1101, "1101 s on average")):       # the first with a mean far below its limit
            for x in r["members"].values():
                x["seconds"] = 4.0 * each
            r["members"]["stat-g18-51-54"]["seconds"] = 4.0 * one
            f.write_text(json.dumps(r))
            with contextlib.redirect_stdout(io.StringIO()) as o:
                self.assertEqual(ds.main(ok), 2)
            self.assertIn(why, o.getvalue())
        with self.assertRaises(bd.Refusal):
            ds.trial_ok(self.pw, self.t_sha, "0" * 64)


class Class(Made):
    """The check at home over a whole made-up run of 3,908 replicas, and one fault at a time."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.run_ = cls.dir / "whole"
        for step, k in [("trial", 0), *(("all", k) for k in range(len(cls.s["tasks"])))]:
            cls.node(cls.run_, step, k)
        cls.mainclass = cls.dir / "class.json"
        cls.mainclass.write_text(json.dumps({"schema": c139.SCHEMA, "verdict": "PASS", "table_sha256": cls.t_sha, "code": CODE}))

    @classmethod
    def node(cls, run, step, k, edit=lambda c: {}, calls=None):
        root, rows = run / "stat" / f"{step}-{k}", {}
        for c in calls or cs.calls_of(cls.s, step, k):
            fake_call(root / c["name"], c, cls.t, cls.s, f"n{step}{k}", f"7{k}", **edit(c))
            done = json.loads(next((root / c["name"]).glob("RUN-*.done")).read_text())["products"]
            of = lambda m, x: done[m["product"] if x == "products" else f"ensemble-union/{m['name']}.union.npz"]  # noqa: E731
            rows[c["name"]] = {"verdict": "PASS", **{x: {m["product"]: of(m, x) for m in st.members(c)} for x in ("products", "unions")}}
        head = {"schema": c139.SCHEMA_RUN, "pass": f"stat-{step}", "index": k, "table_sha256": cls.t_sha, "list_sha256": cls.s_sha, "node": f"n{step}{k}", "slurm_job": f"7{k}"}
        (root / "rows.jsonl").write_text("".join(json.dumps(x) + "\n" for x in (head, *({"name": n, **x} for n, x in rows.items()))))

    def check(self, run):
        d = self.new()
        argv = ["--run", str(run), "--table", f"{self.table}:{self.t_sha}", "--list", f"{self.listf}:{self.s_sha}", "--main-class", f"{self.mainclass}:{ec.sha256_file(self.mainclass)}",
                "--main-run", str(self.main), "--out", str(d / "v.json"), "--flat", str(d / "flat")]
        with contextlib.redirect_stdout(io.StringIO()):
            rc = cs.main(argv)
        return rc, json.loads((d / "v.json").read_text()), d / "flat"

    def test_the_whole_run(self):
        rc, v, flat = self.check(self.run_)
        self.assertEqual((rc, v["verdict"], v["failed"], len(v["products"]), v["controls_equal"]), (0, "PASS", [], 3900, 8))
        self.assertNotIn("ll5d_g18_stat_4.npz", v["products"])
        for d, key, end in (("unfolds", "products", ".npz"), ("unions", "unions", ".union.npz")):
            self.assertEqual({p.name for p in (flat / d).iterdir()}, {k[:-4] + end for k in v[key]})
            self.assertEqual(ec.sha256_file(flat / d / f"ll5d_ar23_stat_2000{end}"), v[key]["ll5d_ar23_stat_2000.npz"])
        self.assertEqual(len(cs.reads(self.t)), 16 + len({k for k, ns in enumerate(self.t["tasks"]) for n in ns if n in {f"ll5d_{t}_stat_{b}" for t in st.TUNES for b in (1, 2, 3, 4)}}))

    def test_each_fault_fails(self):
        def linked():
            """The whole run by links, but for part 11 and the trial, which each case makes itself."""
            run = self.new() / "run"
            shutil.copytree(self.run_, run, copy_function=os.link, ignore=lambda d, ns: [n for n in ns if n in ("trial-0", "all-11")])
            return run
        some = self.s["tasks"][11][0]["name"]
        only = lambda n, **k: (lambda c: k if c["name"] == n else {})  # noqa: E731
        for what, trial, last, why in (
                ("a control differs", only("stat-ar23-1-4", value=1.0), only(""), "the control ll5d_ar23_stat_1 differs"),
                ("another seed", only(""), only(some, meta={"stat_seed": 1}), "header has other values of .'stat_seed'"),
                ("another bootstrap", only(""), only(some, meta={"bootstrap_seed": 9}), "bootstrap_seed"),
                ("other code", only(""), only(some, code={**CODE, "code_sha256": {"a": "2"}}), "other code than the main run"),
                ("no override", only(""), only(some, rec={"a2": {"override": False}}), "numbers or seeds"),
                ("the plain route", only(""), only(some, rec={"route": "plain"}), "took the route"),
                ("another reference", only(""), only(some, mine={"reference_argv_sha256": "0" * 64}), "reference_argv_sha256"),
                ("other items", only(""), only(some, mine={"items": [1]}), "items"),
                ("another roster", only(""), only(some, rec={"roster_sha256": "0" * 64}), "another roster"),
                ("another node", only(""), only(some, rec={"node": "n9"}), "on another node"),
                ("seeds that failed in the run", only(""), only(some, rec={"stat_meta": {"pass": False}}), "numbers or seeds"),
                ("modules changed during the run", only(""), only(some, after={"pass": False}), "loaded modules after the run"),
                ("a side file of another product", only(""), only(some, link="0" * 64), some),
                ("another program", only(""), only(some, mine={"stat139_sha256": "d" * 64}), "different versions of stat139")):
            with self.subTest(what=what):
                run = linked()
                self.node(run, "trial", 0, trial)
                self.node(run, "all", 11, last)
                rc, v, flat = self.check(run)
                self.assertEqual((rc, v["verdict"], flat.exists()), (1, "FAIL", False))
                self.assertRegex(" ".join(v["failed"]), why)
        run = linked()
        self.node(run, "trial", 0)
        rc, v, _ = self.check(run)                                                             # part 11 never ran
        self.assertRegex(" ".join(v["failed"]), "^64 calls have not passed")
        self.node(run, "all", 11)
        root = run / "stat/all-11"
        rf = root / "rows.jsonl"
        kept = rf.read_text()
        head, first, second, *others = kept.splitlines(True)
        x = json.loads(first)
        self.assertEqual(x["name"], some)

        def says(text, why):
            rf.write_text(text)
            rc, v, _ = self.check(run)
            self.assertEqual(rc, 1)
            self.assertRegex(" ".join(v["failed"]), why)
        says(head + json.dumps({**x, "products": {**x["products"], next(iter(x["products"])): "0" * 64}}) + "\n" + second + "".join(others), "not the ones checked on the node")
        says(kept + first, "written down twice")
        says(kept + json.dumps({"name": self.s["tasks"][10][0]["name"], "verdict": "FAIL", "may_run_again": True}) + "\n", "all-11: Refusal: its calls are not this node's")
        says(head + json.dumps({**x, "verdict": "FAIL", "why": "it died", "may_run_again": False}) + "\n" + second + "".join(others), f"all-11 {some}: it died")
        says(json.dumps({**json.loads(head), "index": 10}) + "\n" + first + second + "".join(others), "all-11: Refusal: its record is another one's")
        says(head + second + "".join(others) + first[:-9], "^1 calls have not passed: .'" + some)     # cut off while it wrote its last line
        self.node(run, "rest", 0, calls=[self.s["tasks"][11][0]])                              # and made afterwards: all is there
        rc, v, flat = self.check(run)
        self.assertEqual((rc, v["failed"], len(v["products"])), (0, [], 3900))
        self.assertEqual(len(list((flat / "unfolds").iterdir())), 3900)
        says(kept, f"rest-0 {some}: Refusal: .*passed twice")
        shutil.rmtree(run / "stat/rest-0")
        rf.write_text(kept)
        (run / "stat/all-12").mkdir()
        f = next((root / some).glob("ll5d_*.npz"))
        f.write_bytes(f.read_bytes() + b"x")
        rc, v, _ = self.check(run)
        self.assertRegex(" ".join(v["failed"]), "not at the done marker's sha256.*doesn't know")


if __name__ == "__main__":
    unittest.main()
