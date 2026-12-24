#!/usr/bin/env python3
"""Tests of gates/rows56_gates.py and gates/resolve_rows56.py: python3 -I tests/test_rows56_gates.py (numpy is not needed)."""
import ast
import contextlib
import copy
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rows56_fixture as X  # noqa: E402
import resolve_rows56 as V  # noqa: E402

G, F, PKG = X.G, X.G.F, X.PKG
TMP = tempfile.TemporaryDirectory(prefix="r56g-")
SUMS = X.tables(TMP.name + "/tables")
TABLE = G.load(TMP.name + "/tables", SUMS)
PROT = F.load_prot()


def refused(case, text, fn, *a, **k):
    with case.assertRaisesRegex(G.Refused, text):
        fn(*a, **k)


def cli(*a):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = G.main(list(a))
    return rc, out.getvalue(), err.getvalue()


class Load(unittest.TestCase):
    def test_all_members_and_the_pins(self):
        self.assertEqual((len(TABLE["members"]), set(TABLE["producer_commit"].values())), (8323, {G.PRODUCER}))
        with tempfile.TemporaryDirectory() as d:
            s = X.tables(d)
            refused(self, "is not", G.load, d, "0" * 64)
            for name in ("rows56-members.tsv", "rows56-groups.json"):
                good = Path(d, name).read_bytes()
                Path(d, name).write_bytes(good + b"\n")
                refused(self, "is not", G.load, d, s)
                Path(d, name).write_bytes(good)
            q = Path(d, "SHA256SUMS")
            good = q.read_text()
            q.write_text(good.replace("rows56-groups.json", "other.json"))
            refused(self, "does not name the two tables", G.load, d, X.sha(q.read_text()))
            q.write_text(good)
            for old, new, text in ((G.REFROOT, G.F.ROOT, "two stage roots"), ("f0-rows56-groups/1", "f0-rows56-groups/2", "two stage roots")):
                g = Path(d, "rows56-groups.json")
                good, sums = g.read_text(), Path(d, "SHA256SUMS").read_text()
                g.write_text(good.replace(old, new))
                Path(d, "SHA256SUMS").write_text(sums.replace(X.sha(good), X.sha(g.read_text())))
                refused(self, text, G.load, d, X.sha(Path(d, "SHA256SUMS").read_text()))
                g.write_text(good)
                Path(d, "SHA256SUMS").write_text(sums)

    def test_a_member_twice_or_missing(self):
        with tempfile.TemporaryDirectory() as d:
            X.tables(d)
            p = Path(d, "rows56-members.tsv")
            good, sums = p.read_text(), Path(d, "SHA256SUMS").read_text()
            lines = good.splitlines(True)
            for bad, text in ((lines[:-1], "does not have"), (lines[:-1] + [lines[-2]], "8,323 distinct")):
                p.write_text("".join(bad))
                Path(d, "SHA256SUMS").write_text(sums.replace(X.sha(good), X.sha(p.read_text())))
                refused(self, text, G.load, d, X.sha(Path(d, "SHA256SUMS").read_text()))

    def test_the_committed_tables_have_no_producer_yet_and_start_nothing(self):
        t = G.load(str(PKG / "tables"), X.sha((PKG / "tables/SHA256SUMS").read_text()))
        if set(t["producer_commit"].values()) == {None}:
            refused(self, "resolve_rows56.py", G.packsmoke, t)
            refused(self, "resolve_rows56.py", G.waves, t, "000", G.PRODUCER)
        else:
            self.assertEqual(set(t["producer_commit"].values()), {G.PRODUCER})


class Member(unittest.TestCase):
    def test_every_member_passes(self):
        for m in TABLE["members"]:
            G.check_member(TABLE, m["name"], m["class"], PROT)

    def test_plants(self):
        m0 = next(m for m in TABLE["members"] if m["class"] == "f0r6")
        at = m0["argv"].index("--bank") + 1
        rel = m0["reference"]["staged"][len(G.REFROOT):]

        def argv(i, v):
            return lambda m: m["argv"].__setitem__(i, v)

        def ref(v):
            def fn(m):
                m["argv"][m["argv"].index("--code-reference") + 1] = m["reference"]["staged"] = v
            return fn
        for plant, text in ((argv(at, PROT[0]), "not a normal path that the table records"),
                            (argv(at, F.ROOT + "/bank/../bank"), "not a normal path"), (argv(-1, "{OUT}/../x"), "not inside OUT"),
                            (argv(2, "139"), "wrapper head"), (lambda m: m["argv"].insert(0, "x"), "wrapper head"),
                            (ref(F.ROOT + "/f0b" + rel), "not a normal path under"), (ref(G.REFROOT + "/f0b/../x.npz"), "not a normal path under"),
                            (lambda m: m["reads"].append({"kind": "inplace", "path": PROT[1] + "/x"}), "protected"),
                            (lambda m: m["reads"].append({"kind": "indirect", "path": PROT[1]}), "protected"),
                            (lambda m: m["reads"].append({"kind": "staged", "path": "/pscratch/x"}), "not under ROOT"),
                            (lambda m: m["reads"].append({"kind": "indirect", "path": "/a/../b"}), "not a normal path")):
            m = copy.deepcopy(m0)
            plant(m)
            t = TABLE | {"by_name": {m["name"]: m}}
            refused(self, text, G.check_member, t, m["name"], "f0r6", PROT)
        refused(self, "is class", G.check_member, TABLE, m0["name"], "f0r5", PROT)
        refused(self, "no member", G.check_member, TABLE, "x", "f0r5", PROT)

    def test_the_job_runs_this_tables_checks(self):
        """f0_gates.job, in this module's instance, must call this file's member and producer rules; the shared module stays as it was."""
        self.assertIs(F.job.__globals__["check_member"], G.check_member)
        self.assertIs(F.job.__globals__["producer_of"], G.producer_of)
        import f0_gates
        self.assertIsNot(f0_gates, F)
        self.assertIsNot(f0_gates.check_member, G.check_member)
        self.assertNotIn("--array", f0_gates.SB_EQ)
        m = TABLE["members"][0]
        t = TABLE | {"producer_commit": {"f0r5": "a" * 40, "f0r6": "a" * 40}}
        refused(self, "not " + G.PRODUCER, F.job, t, {}, m, "gpu", "/pw", "/w", "/x/producer-" + "a" * 40)


class Tasks(unittest.TestCase):
    def test_the_521_tasks(self):
        ts = G.tasks(TABLE)
        self.assertEqual([m["name"] for m in TABLE["members"]], [n for t in ts for n in t])
        self.assertEqual((len(ts), {len(t) for t in ts}, len(ts[448]), len(ts[520])), (521, {16, 8, 11}, 8, 11))
        self.assertTrue(all(n.startswith("cal_") for t in ts[:449] for n in t) and all(n.startswith("pow_") for t in ts[449:] for n in t))

    def test_waves(self):
        ts = G.tasks(TABLE)
        for task, sizes in (("000", [4] * 4), ("448", [4, 4]), ("520", [4, 4, 3])):
            w = G.waves(TABLE, task, G.PRODUCER)
            self.assertEqual(([len(x) for x in w], [n for x in w for n in x]), (sizes, ts[int(task)]))
        for bad in ("521", "0", "x", "-01", "0001"):
            refused(self, "no task", G.waves, TABLE, bad, G.PRODUCER)
        refused(self, "is not the producer", G.waves, TABLE, "000", "a" * 40)
        with mock.patch.object(G, "tasks", lambda t: [[ts[0][0], ts[520][0]]]):
            refused(self, "mixes the two rows", G.waves, TABLE, "000", G.PRODUCER)

    def test_a_table_whose_tasks_do_not_cover_every_member_once(self):
        ms = TABLE["members"]
        for bad in (ms[:-11], ms[:-1], [*ms[:-1], ms[-2]], [*ms, ms[-1]]):
            refused(self, "cover every member once", G.tasks, TABLE | {"members": bad})

    def test_the_smoke_has_two_waves_of_both_rows_and_eight_commands(self):
        w = G.waves(TABLE, "smoke", G.PRODUCER)
        self.assertEqual([[TABLE["by_name"][n]["class"] for n in x] for x in w], [["f0r5", "f0r5", "f0r6", "f0r6"]] * 2)
        self.assertEqual(len({n.rsplit("_s", 1)[0] for x in w for n in x}), 8)
        self.assertEqual(w[0][0], "cal_GENIE_2_12_10_CV_s1220000")       # the pilot's member
        with mock.patch.object(G, "SMOKE_WAVES", (("cal_MnvTune_v1",) * 4,)):
            refused(self, "two members of each row", G.smoke_members, TABLE)


class Smoke(unittest.TestCase):
    PLAN = G.smoke_members(TABLE)

    def test_times(self):
        slow = self.PLAN[1][2]
        t = G.smoke_times(X.fetch(self.PLAN, {slow: 620, self.PLAN[0][0]: 510}), self.PLAN)
        self.assertEqual((t["walls_s"][slow], t["walls_s"][self.PLAN[0][0]], t["outside_s"], t["rss_kib_max"], len(t["walls_s"])), (620, 510, 60, 26950000, 8))

    def test_the_directors_limits(self):
        m = self.PLAN[0][3]
        self.assertEqual(G.smoke_times(X.fetch(self.PLAN, {m: 751}), self.PLAN)["walls_s"][m], 751)
        refused(self, "752 s, over 751: back to the director", G.smoke_times, X.fetch(self.PLAN, {m: 752}), self.PLAN)
        G.smoke_times(X.fetch(self.PLAN, rss="56G"), self.PLAN)
        refused(self, "KiB, over", G.smoke_times, X.fetch(self.PLAN, rss="58720257K"), self.PLAN)
        refused(self, "is not a size", G.smoke_times, X.fetch(self.PLAN, rss=""), self.PLAN)
        for zero in ("0", "0K"):
            refused(self, "without a measured MaxRSS", G.smoke_times, X.fetch(self.PLAN, rss=zero), self.PLAN)
            one = X.fetch(self.PLAN).replace(b"7001.5|python3|COMPLETED|0:0|s|e|1|nid001|26950000K|", f"7001.5|python3|COMPLETED|0:0|s|e|1|nid001|{zero}|".encode())
            self.assertNotEqual(one, X.fetch(self.PLAN))
            refused(self, "without a measured MaxRSS", G.smoke_times, one, self.PLAN)

    def test_kib(self):
        self.assertEqual([G.kib(x) for x in ("2048", "5K", "1.5M", "2G")], [2, 5, 1536, 2097152])

    def test_a_fetch_that_is_not_whole_and_clean(self):
        good = X.fetch(self.PLAN)
        G.smoke_times(good, self.PLAN)
        for old, new, text in ((b"packsmoke-2026", b"submit-2026", "not of a packed smoke"), (b"end=x rc=0", b"end=x rc=3", "did not end clean"),
                               (b"== MANIFEST x", b"FETCH-ERROR x", "did not end clean"), (b"job 7001 eav", b"job x eav", "binds 0"),
                               (b"bound to this PW\n", b"bound to this PW\njob 7002 eav139_f0k56 bound to this PW\n", "binds 2"),
                               (b"7001|eav139_f0k56|COMPLETED", b"7001|eav139_f0k56|FAILED", "sacct row"), (b"7001.3|", b"7001.x|", "8 completed member steps"),
                               (b"7001.3|python3|COMPLETED|0:0", b"7001.3|python3|FAILED|3:0", "8 completed member steps"),
                               (b"logs/eav139_f0k56_7001.out", b"logs/x.out", "no stdout"), (b"\n\n== MANIFEST", b"\n== MANIFEST", "cut")):
            self.assertIn(old, good)
            refused(self, text, G.smoke_times, good.replace(old, new, 1), self.PLAN)

    def test_a_job_that_did_other_things(self):
        first = self.PLAN[0][0]

        def sub(old, new):
            def fn(t, s):
                assert old in t
                return t.replace(old, new, 1), s
            return fn
        for old, new in ((f"member={first} rc=0", f"member={first} rc=3"), ("wave=2 rc=0", "wave=2 rc=1"), ("tar rc=0", "tar rc=4"), ("task rc=0", "task rc=1"),
                         ("task=smoke", "task=000"), (f"members={first} ", "members="), ("TAR x", "wave=3 members=x start=2026-12-29T10:00:00Z"),
                         ("TAR x", "member=x rc=0 end=2026-12-29T10:00:00Z"), ("job=7001", "job=7002")):
            refused(self, "stdout has|other waves", G.smoke_times, X.fetch(self.PLAN, edit=sub(old, new)), self.PLAN)
        refused(self, "stdout has", G.smoke_times, X.fetch(self.PLAN[::-1]), self.PLAN)
        for x in ("tar rc=0 end=2026-12-29T11:00:00Z", "task rc=0 end=2026-12-29T11:00:00Z"):
            refused(self, "has 2 lines", G.smoke_times, X.fetch(self.PLAN, edit=lambda t, s, x=x: (t + x + "\n", s)), self.PLAN)
        refused(self, "before its wave started", G.smoke_times, X.fetch(self.PLAN, {first: 0}), self.PLAN)


class Plans(unittest.TestCase):
    FETCH = X.fetch(Smoke.PLAN, {Smoke.PLAN[0][0]: 600})

    def params(self, **k):
        p = {"schema": "f0-rows56-params/1", "time_limit": "01:02:00", "throttle": 40, "need_kib": 2 * 10 ** 7, "need_inodes": 30000, "tasks": "0-520", "earlier": [],
             "smoke_fetch": "a" * 40 + ":docs/orchestration/state/x/s.out.txt", "smoke_fetch_sha256": X.sha(self.FETCH)} | k
        p = {a: b for a, b in p.items() if b != "DROP"}
        f = Path(TMP.name, "params.json")
        f.write_text(json.dumps(p))
        return G.load_params(str(f), X.sha(f.read_text()))

    def test_packsmoke_line(self):
        p = G.packsmoke(TABLE)
        self.assertEqual((p["node_h_exact"], p["producer_commit"], p["waves"]), ("1800/3600", G.PRODUCER, Smoke.PLAN))
        a = p["line"]
        self.assertEqual(a[a.index("-q") + 1], "debug")
        self.assertEqual(a[-5:], ["{PW}/job/sbatch_rows56.sh", "{PW}", "{M}", "{PRODUCER_COMMIT}", "smoke"])
        self.assertNotIn("--array", " ".join(a))

    def test_production_line(self):
        p = G.production(TABLE, self.params(), self.FETCH)
        a = p["line"]
        self.assertEqual((p["n_tasks"], p["node_h_exact"], p["tasks"], p["throttle"]), (521, f"{521 * 3720}/3600", "0-520", 40))
        self.assertIn("--array=0-520%40", a)
        self.assertEqual(a[:14], ["sbatch", "--parsable", "--hold", "-A", "m3246_g", "-C", "gpu", "-q", "regular", "-t", "01:02:00", "-N", "1", "--exclusive"])
        self.assertEqual(a[-1], "array")

    def test_the_time_limit_covers_the_smoke(self):
        """1.5 x (60 s outside + 4 x 600 s) = 3690 s, so 01:02:00 is the least whole minute."""
        for tl, ok in (("01:02:00", True), ("01:01:00", False), ("01:02:30", False), ("0:62:00", False)):
            p = self.params(time_limit=tl)
            if ok:
                G.production(TABLE, p, self.FETCH)
            else:
                refused(self, "time limit", G.production, TABLE, p, self.FETCH)
        refused(self, "not the file PARAMS pins", G.production, TABLE, self.params(), self.FETCH + b"\n")

    def test_space_and_inodes_cover_what_the_run_writes(self):
        self.assertEqual(G.space_floor(TABLE, list(range(521)), 40), (-(-(8323 + 640) * 1488943 // 1024), 4 * 521 + 11 * 640))
        self.assertEqual(G.space_floor(TABLE, [448, 520], 40), (-(-(8 + 11 + 32) * 1488943 // 1024), 8 + 11 * 32))
        kib, inodes = G.space_floor(TABLE, list(range(521)), 40)
        G.production(TABLE, self.params(need_kib=kib, need_inodes=inodes), self.FETCH)
        for bad in (dict(need_kib=kib - 1), dict(need_inodes=inodes - 1), dict(need_kib=1), dict(need_inodes=1)):
            refused(self, "that this run writes", G.production, TABLE, self.params(**bad), self.FETCH)

    def test_params(self):
        pw = "eav139-f0r56-submit-20261230T000000Z"
        for k, text in ((dict(throttle=0), "positive"), (dict(throttle=100), "under 100"), (dict(need_kib=1.5), "positive"), (dict(need_inodes=True), "positive"),
                        (dict(schema="x"), "not exactly"), (dict(extra=1), "not exactly"), (dict(tasks="DROP"), "not exactly"),
                        (dict(tasks="0-521"), "below 521"), (dict(tasks="3,3", earlier=[pw]), "increasing"), (dict(tasks="5-3", earlier=[pw]), "increasing"),
                        (dict(tasks="1;2", earlier=[pw]), "not an array list"), (dict(tasks="4"), "a partial run must"), (dict(tasks=",".join(map(str, range(100, 115))), earlier=[pw]), "59 characters"),
                        (dict(tasks="4", earlier=["x"]), "submit folders"), (dict(tasks="4", earlier=[pw, pw]), "submit folders"),
                        (dict(smoke_fetch="docs/x"), "smoke_fetch"), (dict(smoke_fetch="a" * 40 + ":docs/orchestration/state/../x"), "smoke_fetch")):
            refused(self, text, self.params, **k)
        p = G.production(TABLE, self.params(tasks="4,7-9", earlier=[pw], throttle=2), self.FETCH)
        self.assertIn("--array=4,7-9%2", p["line"])
        self.assertEqual((p["n_tasks"], p["earlier"]), (4, [pw]))

    def test_earlier_runs(self):
        a, b, me = (f"eav139-f0r56-submit-202612{d}T000000Z" for d in (29, 30, 31))
        with tempfile.TemporaryDirectory() as d:
            refused(self, "not a submit folder", G.earlier, self.params(), d, me)
            os.mkdir(f"{d}/{me}")
            os.mkdir(d + "/eav139-f0r56-packsmoke-20261230T000000Z")
            self.assertEqual(G.earlier(self.params(), d, me), 0)
            os.makedirs(f"{d}/{a}/tars")
            Path(d, a, "tars/task-003.tar").write_text("x")
            refused(self, "PARAMS names", G.earlier, self.params(), d, me)
            refused(self, "PARAMS names", G.earlier, self.params(tasks="4", earlier=[a, b]), d, me)
            refused(self, "PARAMS names", G.earlier, self.params(tasks="4", earlier=[a, me]), d, me)
            self.assertEqual(G.earlier(self.params(tasks="4", earlier=[a]), d, me), 1)
            refused(self, "task 3 has finished", G.earlier, self.params(earlier=[a]), d, me)
            os.rename(f"{d}/{a}/tars", f"{d}/x")                 # a submit that stopped before its job: a full run may follow it
            self.assertEqual(G.earlier(self.params(earlier=[a]), d, me), 1)
            os.rename(f"{d}/x", f"{d}/{a}/tars")
            refused(self, "task 3 has finished", G.earlier, self.params(tasks="2-4", earlier=[a]), d, me)

    def test_lines_the_parser_must_refuse(self):
        a = G.line("submit", "01:00:00", "0-520%40")
        for old, new in (("m3246_g", "m3246"), ("gpu", "cpu"), ("--array=0-520%40", "--array=0-520"), ("--array=0-520%40", "--array=0-520%0"), ("--no-requeue", "--requeue")):
            refused(self, "", F.sbatch_parse, [new if x == old else x for x in a])


class Stage(unittest.TestCase):
    """postrefs and preflight on small roots with real npz records, credited by f0_gates's own rules."""

    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="r56s-"))
        self.addCleanup(self.clean)
        self.root, self.ref = self.d + "/root", self.d + "/refs"
        self.members = []
        for i, m in enumerate((TABLE["members"][0], TABLE["members"][1], TABLE["members"][-1])):
            m = copy.deepcopy(m)
            p = f"{self.ref}/f0b/r{i}.npz"
            self.npz(p, {"code_sha256": {"s5p_nullexp.py": "7" * 64, "note": "x"}, "bank": "/pscratch/sd/j/josephrb/somewhere/bank"})
            m["reference"] = {"original": m["reference"]["original"], "staged": p, "sha256": X.sha(Path(p).read_bytes()), "bytes": os.path.getsize(p)}
            self.members.append(m)
        self.receipt()

    def clean(self):
        subprocess.run(["chmod", "-R", "u+rwX", self.d], check=True)
        shutil.rmtree(self.d)

    def npz(self, p, meta):
        text = json.dumps(meta)
        head = f"{{'descr': '<U{len(text)}', 'fortran_order': False, 'shape': (), }}".encode()
        head += b" " * (-(len(head) + 11) % 64) + b"\n"
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("meta.npy", b"\x93NUMPY\x01\x00" + len(head).to_bytes(2, "little") + head + text.encode("utf-32-le"))
        os.chmod(p, 0o444)

    def receipt(self, root=None, files=None, verdict="PASS"):
        root = root or self.ref
        files = files if files is not None else {m["reference"]["staged"][len(root) + 1:]: m["reference"]["sha256"] for m in self.members}
        p = Path(root, "RECEIPT.json")
        p.unlink(missing_ok=True)
        p.write_text(json.dumps({"schema": "tapestage-receipt/1", "verdict": verdict, "dest_top": root,
                                 "groups": {"f0b": {"members": [{"dest": a, "sha256": b} for a, b in files.items()]}}}))
        p.chmod(0o444)

    def redo(self, i, meta):
        m = self.members[i]["reference"]
        os.unlink(m["staged"])
        self.npz(m["staged"], meta)
        m["sha256"] = X.sha(Path(m["staged"]).read_bytes())
        self.receipt()

    def post(self, gone=()):
        ok, lines = G.postrefs({"members": self.members}, list(gone), self.ref)
        return ok, lines, json.loads(lines[-1])

    def test_postrefs(self):
        ok, lines, v = self.post()
        self.assertEqual((ok, v["postrefs"], v["n"], v["failed"], v["records"]), (True, "PASS", 3, 0, 1))
        self.assertEqual(lines[1:4], [f"{m['name']}\t{m['class']}\tr1" for m in self.members])
        self.redo(2, {"code_sha256": {"s5p_nullexp.py": "8" * 64}})
        ok, lines, v = self.post()
        self.assertEqual((ok, v["records"], lines[-2].split("\t")[2]), (True, 2, "r2"))

    def test_postrefs_failures(self):
        ok, lines, v = self.post(gone=[("/pscratch/sd/j/josephrb/somewhere", "DELETED")])
        self.assertEqual((ok, v["postrefs"], v["failed"]), (False, "FAIL", 3))
        self.redo(1, {"code_sha256": {}})
        ok, lines, v = self.post()
        self.assertEqual((ok, v["failed"], json.loads(lines[-3])["failed"]), (False, 1, self.members[1]["name"]))
        self.receipt(verdict="STOP")
        refused(self, "not a PASS", self.post)

    def preflight(self):
        rows = [["", self.root + "/inputs/a", X.sha(b"a"), "1"]]
        return G.preflight({"members": self.members}, rows, "ENS-STAGE-A DONE files=701 bytes=71581937610 copied=701 resume_skips=0", self.root, self.ref)

    def inputs(self):
        for sub in ("inputs", "bank", "bank_detector"):
            os.makedirs(f"{self.root}/{sub}")
        Path(self.root, "inputs/a").write_bytes(b"a")
        os.chmod(self.root + "/inputs/a", 0o444)
        self.receipt(self.root, {"inputs/a": X.sha(b"a")})
        Path(self.d, "rho").write_bytes(b"rho")
        for m in self.members:
            m["reads"] = [{"kind": "staged", "path": self.root + "/inputs/a", "sha256": X.sha(b"a")}, {"kind": "indirect", "path": "/x", "opened": False},
                          {"kind": "indirect", "opened": True, "path": self.d + "/rho", "sha256": X.sha(b"rho")}, {"kind": "repo", "path": "docs/x", "sha256": "0"}]

    def test_preflight_and_census(self):
        self.inputs()
        doc = self.preflight()
        self.assertEqual(set(doc["files"]), {self.root + "/inputs/a", self.d + "/rho", *(m["reference"]["staged"] for m in self.members)})
        self.assertEqual((doc["schema"], F.census_check(doc, self.members[0], self.root)), ("f0-census/1", 3))
        os.utime(self.members[0]["reference"]["staged"], (1, 1))
        refused(self, "changed since the census", F.census_check, doc, self.members[0], self.root)

    def test_preflight_plants(self):
        self.inputs()
        m = self.members[1]
        for field, bad, text in (("bytes", 1, "is not 1 bytes"), ("sha256", "0" * 64, "does not list")):
            good, m["reference"][field] = m["reference"][field], bad
            refused(self, text, self.preflight)
            m["reference"][field] = good
        for i, bad, text in ((0, {"sha256": "0" * 64}, "disagree"), (2, {"sha256": "0" * 64}, "disagree")):
            good, m["reads"][i] = m["reads"][i], m["reads"][i] | bad
            refused(self, text, self.preflight)
            m["reads"][i] = good
        real = F.sha256_file

        def touch(p, **k):
            h = real(p, **k)
            if p == self.d + "/rho":
                os.utime(p, (1, 1))
            return h
        with mock.patch.object(F, "sha256_file", touch):
            refused(self, "changed while it was hashed", self.preflight)
        os.rename(self.d + "/rho", self.d + "/rho2")
        os.symlink(self.d + "/rho2", self.d + "/rho")
        refused(self, "not a regular file", self.preflight)
        os.unlink(self.d + "/rho")
        os.rename(self.d + "/rho2", self.d + "/rho")
        os.chmod(m["reference"]["staged"], 0o644)
        refused(self, "not 0444", self.preflight)


class Resolve(unittest.TestCase):
    ROWS = G.M.read_members((PKG / "tables/rows56-members.tsv").read_text())
    REPO = subprocess.run(["git", "-C", str(PKG), "rev-parse", "--show-toplevel"], stdout=subprocess.PIPE, text=True, check=True).stdout.strip()

    @classmethod
    def setUpClass(cls):
        """A record as s5p_nullexp.py writes it at PRODUCER: nine real files and two settings."""
        cls.rec = {"candidate": "R", "candidate_refine_override": {"n_estimators": 400, "num_leaves": 31}}
        for n in sorted(V.FILES):
            p = f"{'2d-unfolding' if n.startswith('unfold_2d') else 'nd-unfolding'}/{n}"
            cls.rec[n] = X.sha(subprocess.run(["git", "-C", cls.REPO, "show", f"{G.PRODUCER}:{p}"], stdout=subprocess.PIPE, check=True).stdout)

    def text(self, recs=None, lines=None, verdict=None, rc=0):
        recs = recs or {"r1": self.rec}
        lines = lines or [f"{r['name']}\t{'f0r5' if r['name'].startswith('cal_') else 'f0r6'}\tr1" for r in self.ROWS]
        v = {"postrefs": "PASS", "n": 8323, "failed": 0, "records": len(recs), "noted": []} | (verdict or {})
        return "\n".join(["host=x", "== postrefs", *(json.dumps({"record": k, "code_sha256": c}) for k, c in recs.items()), *lines, json.dumps(v),
                          f"postrefs rc={rc}", "POSTREFS PASS"]) + "\n"

    def run_v(self, text):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            Path(d, "in").write_text(text)
            rc = V.main(["--repo", self.REPO, "--postrefs", d + "/in", "--out", d + "/out"])
            return rc, err.getvalue(), Path(d, "out").read_text() if rc == 0 else None

    def test_one_record_gives_the_producer_and_the_tables_take_it(self):
        self.assertIn("s5p_nullexp.py", self.rec)
        rc, err, out = self.run_v(self.text())
        self.assertEqual(rc, 0, err)
        self.assertEqual(G.M.producers(out.encode()), {"f0r5": G.PRODUCER, "f0r6": G.PRODUCER})
        for old, new in ((G.PRODUCER, "a" * 40), ('"n_members": 7176', '"n_members": 7175'), ("f0-rows56-producers/1", "x"), ('"f0r6"', '"f0r7"')):
            self.assertIn(old, out)
            refused(self, "", G.M.producers, out.replace(old, new, 1).encode())

    def test_the_candidate_is_the_tables_and_the_producers(self):
        argvs = [g["argv"] for g in json.loads((PKG / "tables/rows56-groups.json").read_text())["groups"].values()]
        self.assertEqual({(a.count("--config"), a[a.index("--config") + 1]) for a in argvs}, {(1, V.SETTINGS["candidate"])})
        src = subprocess.run(["git", "-C", self.REPO, "show", f"{G.PRODUCER}:nd-unfolding/s5e_candidate.py"], stdout=subprocess.PIPE, check=True, text=True).stdout
        cands, = [ast.literal_eval(n.value) for n in ast.parse(src).body if isinstance(n, ast.Assign) and n.targets[0].id == "CANDIDATES"]
        self.assertEqual(V.SETTINGS["candidate_refine_override"], cands[V.SETTINGS["candidate"]])
        for bad in ({"candidate": "B0", "candidate_refine_override": cands["B0"]}, {"candidate": "B0"}, {"candidate_refine_override": cands["B0"]},
                    {"candidate_refine_override": {"n_estimators": 400, "num_leaves": 32}}):
            rc, err, _ = self.run_v(self.text({"r1": self.rec | bad}))
            self.assertEqual(rc, 2)
            self.assertIn("of another candidate", err)

    def test_refusals(self):
        lines = self.text().splitlines()[3:-3]
        two = {"r1": self.rec, "r2": self.rec | {"extra": "note"}}
        wrong = {"r1": self.rec | {"s5p_nullexp.py": "0" * 64}}
        for n in ("s5p_nullexp.py", "xsec_nd.py"):
            short = {k: v for k, v in self.rec.items() if k != n}
            for rec, why in ((short, "exactly the nine files"), (self.rec | {n: None}, "no full sha256"), (self.rec | {n: self.rec[n][:63]}, "no full sha256"),
                             (self.rec | {"other.py": "0" * 64}, "exactly the nine files")):
                rc, err, _ = self.run_v(self.text({"r1": rec}))
                self.assertEqual(rc, 2, why)
                self.assertIn(why, err)
        for text, why in ((self.text(two, [lines[0][:-1] + "2", *lines[1:]]), "2 different code records"), (self.text(two), "no member carries"),
                          (self.text(wrong), "does not hold"), (self.text({"r1": {"note": "x"}}), "exactly the nine files"), (self.text({"r1": ["x"]}), "exactly the nine files"),
                          (self.text(lines=lines[:-1]), "each once and in order"), (self.text(lines=[lines[1], *lines[1:]]), "each once and in order"),
                          (self.text(lines=[lines[0].replace("f0r5", "f0r6"), *lines[1:]]), "each once and in order"),
                          (self.text(lines=[lines[0][:-1] + "9", *lines[1:]]), "a printed record"), (self.text(verdict={"postrefs": "FAIL"}), "not a PASS"),
                          (self.text(verdict={"failed": 1}), "not a PASS"), (self.text(verdict={"n": 8322}), "not a PASS"), (self.text(rc=3), "ended rc=0"),
                          (self.text() + self.text(), "one postrefs block"), (self.text(lines=['{"failed": "x"}', *lines]), "not one new code record")):
            rc, err, _ = self.run_v(text)
            self.assertEqual(rc, 2, why)
            self.assertIn(why, err)


class Cli(unittest.TestCase):
    T = ["--tables", TMP.name + "/tables", "--expect-sums-sha256", SUMS]

    def test_commands(self):
        rc, out, _ = cli("members", *self.T, "--task", "449", "--producer-commit", G.PRODUCER)
        self.assertEqual((rc, [x.split() for x in out.splitlines()]), (0, G.waves(TABLE, "449", G.PRODUCER)))
        rc, out, _ = cli("packsmoke", *self.T)
        self.assertEqual((rc, json.loads(out)), (0, G.packsmoke(TABLE)))
        with tempfile.TemporaryDirectory() as d:
            Path(d, "f").write_bytes(Plans.FETCH)
            p = Plans().params()
            Path(d, "p").write_text(json.dumps(p))
            h = X.sha(Path(d, "p").read_text())
            rc, out, err = cli("production", *self.T, "--params", d + "/p", "--expect-params-sha256", h, "--smoke-fetch", d + "/f")
            self.assertEqual((rc, json.loads(out or "0")), (0, G.production(TABLE, p, Plans.FETCH)), err)
            me = "eav139-f0r56-submit-20261231T000000Z"
            os.mkdir(f"{d}/{me}")
            for sha, want in ((h, (0, '{"earlier": 0}\n')), ("0" * 64, (2, ""))):
                self.assertEqual(cli("earlier", *self.T, "--params", d + "/p", "--expect-params-sha256", sha, "--pscratch", d, "--this", me)[:2], want)
        self.assertEqual(cli("sbatch", "--", *G.packsmoke(TABLE)["line"])[0], 0)
        rc, out, err = cli("members", *self.T, "--task", "600", "--producer-commit", G.PRODUCER)
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("REFUSED: no task", err)

    def test_postrefs_exit(self):
        gone = str(PKG.parent / "f0-20261213/gates/tables/delete-receipt-1123db85.tsv")
        for ok, want in ((True, 0), (False, 3)):
            with mock.patch.object(G, "postrefs", lambda t, g, ok=ok: (ok, ["x"])):
                self.assertEqual(cli("postrefs", *self.T, "--receipt", gone)[:2], (want, "x\n"))

    def test_job_exit(self):
        census = Path(TMP.name, "census.json")
        census.write_text(json.dumps({"schema": "f0-census/1", "root": F.ROOT}))
        a = ["job", *self.T, "--census", str(census), "--expect-census-sha256", X.sha(census.read_text()), "--name", TABLE["members"][0]["name"], "--pw", "/pw",
             "--wrapper-root", "/w", "--producer", "/p"]
        for verdict, want in (("PASS", 0), ("FAIL", 3)):
            with mock.patch.object(F, "job", return_value={"rerun": verdict}) as j:
                self.assertEqual(cli(*a)[0], want)
            self.assertEqual((j.call_args.args[2]["name"], j.call_args.args[3:], j.call_args.kwargs), (TABLE["members"][0]["name"], ("gpu", "/pw", "/w", "/p"), {"in_step": True}))
        census.write_text(json.dumps({"schema": "f0-census/1", "root": "/x"}))
        a[a.index("--expect-census-sha256") + 1] = X.sha(census.read_text())
        rc, _, err = cli(*a)
        self.assertEqual(rc, 2)
        self.assertIn("not an f0-census/1 at ROOT", err)


if __name__ == "__main__":
    unittest.main()
