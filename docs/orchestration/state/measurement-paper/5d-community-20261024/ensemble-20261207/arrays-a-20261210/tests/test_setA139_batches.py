"""setA139b2, setA139b3 and setA139b4: set A's added replicas b51-b2000 (DIR-RULING SETA139-BATCHES-1222; local, no NERSC).
Run: python3 -B tests/test_setA139_batches.py

As test_setA139.py: the tables are built from its SYNTHETIC setA fetch (none is committed before the real PASS), every
other input from the repository's history. The rosters and the argv template are the committed files of this checkout."""
import copy
import hashlib
import json
import math
import sys
import tempfile
import types
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import make_setA139_batch_tables as mb  # noqa: E402
import test_setA139 as ts  # noqa: E402

mt, mr, ra, sha = mb.mt, mb.mr, mb.ra, ts.sha
PKG_DIR, REL, FETCH = ts.PKG_DIR, ts.REL, ts.FETCH
SPAN = {"setA139b2": (51, 690), "setA139b3": (691, 1330), "setA139b4": (1331, 2000)}
TAGS = {"setA139b2": "a39b2", "setA139b3": "a39b3", "setA139b4": "a39b4"}
ROSTER = {c: f"{REL}/tables/rosters/setA-139-{c[-2:]}.tsv" for c in SPAN}
TEMPLATE = f"{REL}/tables/setA-139-argv-template.json"
ROOT = PKG_DIR.parents[6]
MINE = {p: (ROOT / p).read_bytes() for p in [*ROSTER.values(), TEMPLATE]}


def shown(raw, **over):
    real = mt.mpt.show

    def fake(repo, commit, path, binary=False):
        b = {FETCH: raw, **MINE, **over}.get(path)
        return real(repo, commit, path, binary=binary) if b is None else (b if binary else b.decode())
    return unittest.mock.patch.object(mt.mpt, "show", fake)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if ts.MISSING:
            return
        cls.raw = ts.fetched()
        with shown(cls.raw):
            cls.one, _ = mt.build_setA139(str(ts.REPO), ts.BASE, ts.P2, validation_fetch=FETCH)
            with unittest.mock.patch.object(mt, "build_setA139", lambda *a, **k: (copy.deepcopy(cls.one), {})):
                cls.tables = {c: mb.build_batch(c, str(ts.REPO), ts.BASE, ts.P2, FETCH) for c in SPAN}

    def setUp(self):
        ts.need_history(self)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.w = Path(self.tmp.name).resolve() / "W"
        for rel, b in {**MINE, FETCH: self.raw, **{r: ts.show(r) for r in (
                ts.INPUTS139, mt.FIX_FILES, ts.SETA_TABLE, f"{REL}/tables/SHA256SUMS")}}.items():
            (self.w / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.w / rel).write_bytes(b)


class Tables(Base):
    def test_the_template_file_is_the_generated_one_at_the_drivers_digest(self):
        self.assertEqual(sha(MINE[TEMPLATE]), ra.SA139_ARGV_TEMPLATE)
        self.assertEqual(mb.template_text(str(ts.REPO), ts.BASE).encode(), MINE[TEMPLATE])
        self.assertEqual((ra.SA139_TEMPLATE, mb.TEMPLATE_REL), (TEMPLATE, TEMPLATE))

    def test_the_drivers_ranges_and_rosters_are_the_frozen_ones(self):
        self.assertEqual({c: v[:3] for c, v in ra.SA139_BATCHES.items() if c != "setA139"},
                         {c: (*SPAN[c], ROSTER[c]) for c in SPAN})
        for c in SPAN:
            self.assertEqual(ra.SA139_BATCHES[c][3], sha(MINE[ROSTER[c]]))
            self.assertEqual(mr.BATCHES[c], (*SPAN[c], Path(ROSTER[c]).name))
        self.assertEqual(ra.SA139_BATCHES["setA139"], (1, 50, mt.ROSTER_SA139, None))

    def test_a_batch_differs_from_setA139_in_the_named_fields_only(self):
        """each member's cmd is setA139's first member's but for the argv file, the roster path and its digest"""
        for c, t in self.tables.items():
            with self.subTest(c):
                self.assertEqual({k for k in t if t[k] != self.one.get(k)},
                                 {"class", "roster", "members", "argv_template", "table"})
                self.assertEqual(set(self.one) - set(t), set())
                m0 = self.one["members"][0]
                for b, m in zip(range(SPAN[c][0], SPAN[c][1] + 1), t["members"], strict=True):
                    name = f"data_b{b}_j{100 + b}"
                    self.assertEqual((m["name"], m["stem"], m["pair"]), (name, name, f"{b}:{100 + b}"))
                    self.assertEqual([(x, y) for x, y in zip(m0["cmd"], m["cmd"], strict=True) if x != y],
                                     [(f"{{W}}/{mt.ATT_SA139}/data_b1_j101/argv.json", f"{{ARGV}}/{name}.argv.json"),
                                      (f"{{W}}/{mt.ROSTER_SA139}", f"{{W}}/{ROSTER[c]}"),
                                      (self.one["roster"]["sha256"], sha(MINE[ROSTER[c]]))])
                    self.assertEqual(m["inputs_sha256"], {
                        ROSTER[c]: sha(MINE[ROSTER[c]]), TEMPLATE: ra.SA139_ARGV_TEMPLATE,
                        ts.INPUTS139: m0["inputs_sha256"][ts.INPUTS139], mt.FIX_FILES: m0["inputs_sha256"][mt.FIX_FILES]})
                    same = set(m0) - {"name", "stem", "pair", "cmd", "inputs_sha256", "task_argv_sha256", "producer_argv",
                                      "task_line"}
                    self.assertEqual({k: m[k] for k in same}, {k: m0[k] for k in same})
                    self.assertEqual(set(m) - set(m0), set())

    def test_a_roster_or_template_that_is_not_the_generated_one_refuses(self):
        for what, over in (("roster", {ROSTER["setA139b2"]: MINE[ROSTER["setA139b2"]].replace(b"data_b51_", b"data_b50_")}),
                           ("template", {TEMPLATE: MINE[TEMPLATE] + b"\n"})):
            with self.subTest(what), shown(self.raw, **over), \
                    unittest.mock.patch.object(mt, "build_setA139", lambda *a, **k: (copy.deepcopy(self.one), {})), \
                    self.assertRaisesRegex(mt.Refused, "is not (setA139b2's generated roster|the template)"):
                mb.build_batch("setA139b2", str(ts.REPO), ts.BASE, ts.P2, FETCH)

    def test_a_setA139_table_without_its_argv_file_or_pins_once_refuses(self):
        def pins(t):
            t["members"][0]["inputs_sha256"].pop(mt.ROSTER_SA139)

        def twice(t):
            t["members"][0]["cmd"].append(t["members"][0]["cmd"][t["members"][0]["cmd"].index("--argv-json") + 1])
        for fn, why in ((pins, "does not pin its argv.json and roster"), (twice, "occurs 2 times")):
            t = copy.deepcopy(self.one)
            fn(t)
            with self.subTest(why), shown(self.raw), unittest.mock.patch.object(mt, "build_setA139", lambda *a, **k: (t, {})), \
                    self.assertRaisesRegex(mt.Refused, why):
                mb.build_batch("setA139b2", str(ts.REPO), ts.BASE, ts.P2, FETCH)

    def test_the_generator_refuses_another_template_a_broken_split_or_a_short_commit(self):
        with unittest.mock.patch.object(mr, "template", lambda *a: ["--pairs={PAIR}"]), \
                self.assertRaisesRegex(mt.Refused, "not at the digest the driver binds"):
            mb.template_text(str(ts.REPO), ts.BASE)
        gap = {**mr.BATCHES, "setA139b3": (692, *mr.BATCHES["setA139b3"][1:])}
        with shown(self.raw), unittest.mock.patch.object(mr, "BATCHES", gap), \
                unittest.mock.patch.object(mt, "build_setA139", lambda *a, **k: (copy.deepcopy(self.one), {})), \
                self.assertRaises(mt.Refused):
            mb.build_batch("setA139b2", str(ts.REPO), ts.BASE, ts.P2, FETCH)
        for argv in (["--commit", "abc", "--template"],
                     ["--commit", ts.BASE, "--class", "setA139b2", "--producer", "abc", "--validation-fetch", FETCH]):
            with self.subTest(argv), self.assertRaisesRegex(SystemExit, "abc is not a 40-hex commit"):
                mb.main(["--repo", str(ts.REPO), "--out", self.tmp.name, *argv])

    def test_the_cli_needs_the_producer_and_fetch_with_a_class_only(self):
        base = ["--repo", str(ts.REPO), "--commit", ts.BASE, "--out", self.tmp.name]
        for argv in (["--class", "setA139b2"], ["--class", "setA139b2", "--producer", ts.P2],
                     ["--template", "--producer", ts.P2], ["--template", "--validation-fetch", FETCH]):
            with self.subTest(argv), self.assertRaisesRegex(SystemExit, "are required for, and only for, --class"):
                mb.main([*base, *argv])


class Driver(Base):
    def test_the_specs_tags_debug_members_and_plan(self):
        plan = json.loads((PKG_DIR / "plan.json").read_text())["classes"]
        for c, (lo, hi) in SPAN.items():
            with self.subTest(c):
                n = hi - lo + 1
                self.assertEqual(ra.CLASSES[c], {**ra.CLASSES["setA139"], "n_members": n, "job_tag": TAGS[c],
                                                 "argv_rule": True})
                self.assertEqual(ra.DEBUG_MEMBERS[c], (f"data_b{lo}_j{100 + lo}",))
                self.assertIn(c, ra.PENDING_TABLES)
                self.assertEqual(set(ra.job_names(c).values()),
                                 {f"ensarradbg_{TAGS[c]}", *(f"ensarra_{k}_{TAGS[c]}" for k in ("first", "main", "rep"))})
                p, one = plan[c], plan["setA139"]
                tasks = math.ceil(n / 16)
                self.assertEqual({k for k in p if p[k] != one[k]},
                                 {"run_tag", "array_max_concurrent", "reservation_node_h", "cap_node_h", "scratch_need_kib"})
                self.assertEqual((p["run_tag"], p["array_max_concurrent"], p["members_per_task"]), (TAGS[c], 20, 16))
                held = ra.cap.cap_gate(tasks, p["time_limit"], p["repeat_time_limit"], p["first_time_limit"],
                                       p["reservation_node_h"], p["cap_node_h"])
                self.assertAlmostEqual(held, 0.25 + 1.75 * tasks)
                self.assertLessEqual(p["cap_node_h"] - held, 0.25)
                # universes139's basis: 1.25 x (every output, main and repeat, + the deploy and tables)
                self.assertEqual(p["scratch_need_kib"],
                                 math.ceil(1.25 * ((n + tasks) * 132154086 + 1215420643 + 4135148544) / 1024))
        tags = [ra.CLASSES[c].get("job_tag", c[:3]) for c in ra.CLASSES]
        self.assertEqual(len(tags), len(set(tags)))

    def test_check_table_passes_each_batch(self):
        for c, t in self.tables.items():
            got = ra.check_table(copy.deepcopy(t), c, self.w)
            self.assertEqual([m["name"] for m in got], [f"data_b{b}_j{100 + b}" for b in range(SPAN[c][0], SPAN[c][1] + 1)])

    def test_check_table_refuses(self):
        c = "setA139b2"
        m0 = lambda t: t["members"][0]                                              # noqa: E731

        def argv_of(t, value):
            cmd = m0(t)["cmd"]
            cmd[cmd.index("--argv-json") + 1] = value

        def refrozen(t):                       # a roster changed with every digest that names it
            raw = MINE[ROSTER[c]].decode().split("\n")
            raw[2], raw[3] = raw[3], raw[2]
            new = "\n".join(raw)
            (self.w / ROSTER[c]).write_text(new)
            old, t["roster"]["sha256"] = t["roster"]["sha256"], sha(new)
            for m in t["members"]:
                m["cmd"][m["cmd"].index(old)] = sha(new)
                m["inputs_sha256"][ROSTER[c]] = sha(new)

        def template_other(t):                 # another template under the committed name
            (self.w / TEMPLATE).write_bytes(MINE[TEMPLATE].replace(b'"--iters","5"', b'"--iters","1"'))

        def roster_path(t):                    # the same roster bytes at another path, in every place that names it
            new = ROSTER[c].replace(".tsv", "-copy.tsv")
            (self.w / new).write_bytes(MINE[ROSTER[c]])
            t["roster"]["path"] = new
            for m in t["members"]:
                m["cmd"][m["cmd"].index(f"{{W}}/{ROSTER[c]}")] = f"{{W}}/{new}"
        far, EXACT = lambda t: t["members"][5], "data_b56_j156: its cmd is not the class's exact command"   # noqa: E731

        def digest(t):                         # a roster row's digest that is not its argv's, frozen pin set aside
            text = MINE[ROSTER[c]].decode()
            new = text.replace(m0(t)["task_argv_sha256"], "0" * 64)
            m0(t)["task_argv_sha256"] = "0" * 64
            (self.w / ROSTER[c]).write_text(new)
            old, t["roster"]["sha256"] = t["roster"]["sha256"], sha(new)
            for m in t["members"]:
                m["cmd"][m["cmd"].index(old)] = sha(new)
        self.assertIn(b'"--iters","5"', MINE[TEMPLATE])
        cases = {
            "another member's argv file": (lambda t: argv_of(t, "{ARGV}/data_b52_j152.argv.json"), "is not the derived"),
            "a committed argv file": (lambda t: argv_of(t, f"{{W}}/{mt.ATT_SA139}/data_b1_j101/argv.json"), "is not the derived"),
            "an argv file pinned beside it": (lambda t: m0(t)["inputs_sha256"].update({"x/argv.json": "0" * 64}),
                                              "is not the derived"),
            "a digest that is not the derived argv's": (digest, "derived argv.json is not the roster's task argv"),
            "a task digest off the roster": (lambda t: m0(t).update(task_argv_sha256="0" * 64), "are not the frozen roster's"),
            "a roster refrozen coherently": (refrozen, "roster is not the frozen one"),
            "another template": (template_other, "set A 139's argv template"),
            "the table step on another member": (lambda t: t["table"].update(cmd=[x.replace("data_b51_j151", "data_b52_j152")
                                                                                  for x in t["table"]["cmd"]]),
                                                 "table step is not the class's exact command"),
            "the table step on setA139's argv": (lambda t: t.update(table=copy.deepcopy(self.one["table"])),
                                                 "table step is not the class's exact command"),
            "members out of order": (lambda t: t["members"].reverse(), "b = 51..690, in order"),
            "a member short": (lambda t: t["members"].pop(), "has 639 members"),
            "another code set": (lambda t: m0(t).update(code_sha256={}), "code set is not its validation's"),
            "the roster at another path": (roster_path, "roster or input manifest is not the class's"),
            # review of #2560, driver 1: one member's cmd, and every member's, against the class's exact command
            "a repeated --dtype": (lambda t: far(t)["cmd"].extend(["--dtype", "float32"]), EXACT),
            "a second --out": (lambda t: far(t)["cmd"].extend(["--out", "{OUT}"]), EXACT),
            "an extra option": (lambda t: far(t)["cmd"].append("--no-union"), EXACT),
            "an option missing": (lambda t: [far(t)["cmd"].pop(far(t)["cmd"].index("--dtype")) for _ in range(1)], EXACT),
            "another --dtype": (lambda t: far(t)["cmd"].__setitem__(far(t)["cmd"].index("--dtype") + 1, "float64"), EXACT),
            "every member's --dtype": (lambda t: [m["cmd"].__setitem__(m["cmd"].index("--dtype") + 1, "float64")
                                                  for m in t["members"]], EXACT.replace("data_b56_j156", "data_b51_j151")),
            "a member's stem": (lambda t: far(t).update(stem="data_b51_j151"), "are not its name's"),
            "a member's pair": (lambda t: far(t).update(pair="51:151"), "are not its name's"),
            "a member's other field": (lambda t: far(t).update(dtype="float64"), "members differ in more than"),
            "a member's new field": (lambda t: far(t).update(x=1), "members differ in more than"),
        }
        for what, (fn, why) in cases.items():
            with self.subTest(what):
                for rel, b in MINE.items():
                    (self.w / rel).write_bytes(b)
                t = copy.deepcopy(self.tables[c])
                fn(t)
                with self.assertRaises(ra.Refused) as cm:
                    ra.check_table(t, c, self.w)
                self.assertIn(why, str(cm.exception))
        with self.assertRaisesRegex(ra.Refused, "the table is class 'setA139b2'"):
            ra.check_table(copy.deepcopy(self.tables[c]), "setA139b3", self.w)

    def test_the_derived_arguments_are_scanned_before_any_job(self):
        """check_reads tests every string of every derived argv, as it does a committed argv.json's"""
        c = "setA139b2"
        t = copy.deepcopy(self.tables[c])
        t["members"] = t["members"][:3]
        prod = self.w.parent / "producer-x"
        prod.mkdir()
        with unittest.mock.patch.object(ra.rp, "fence_roots", lambda *a: ["/global/cfs/protected"]):
            self.assertEqual(ra.check_reads(t, t["members"], self.w, prod, c), 0)
            good = ra.rule_argvs(c, self.w)
            for what, path, why in (("blinded", "/pscratch/x/.tape/a.npz", "blinded staged path"),
                                    ("fenced", "/global/cfs/protected/a.npz", "cov2d protected path")):
                for name in ("data_b51_j151", "data_b53_j153"):
                    bad = {**good, name: json.dumps([path]).encode()}
                    with self.subTest(what, name=name), unittest.mock.patch.object(ra, "rule_argvs", lambda *a: bad), \
                            self.assertRaisesRegex(ra.Refused, why):
                        ra.check_reads(t, t["members"], self.w, prod, c)
            t["members"][1]["cmd"][-1] = "/ARGV/data_b9999_j10099.argv.json"
            with self.assertRaisesRegex(ra.Refused, "not an absolute plain file of the deploy"):
                ra.check_reads(t, t["members"], self.w, prod, c)

    def commit(self, c, t):
        """table ``t`` committed in the wrapper as class ``c``'s, with its SHA256SUMS line"""
        text = json.dumps(t)
        (self.w / REL / "tables" / ra.table_name(c)).write_text(text)
        sums = self.w / REL / "tables" / "SHA256SUMS"
        kept = [ln for ln in sums.read_text().splitlines() if not ln.endswith(f"  {ra.table_name(c)}")]
        sums.write_text("\n".join([*kept, f"{sha(text)}  {ra.table_name(c)}"]) + "\n")
        return sha(text)

    def test_batches_3_and_4_take_batch_2s_debug_smoke_and_only_for_an_equal_table(self):
        self.assertEqual(ra.DEBUG_OF, {"setA139b3": "setA139b2", "setA139b4": "setA139b2"})
        mine = {"path": "T", "sha256": "1" * 64}
        for c in ("setA139", "setA139b2"):
            t = self.one if c == "setA139" else self.tables[c]
            self.assertEqual(ra.debug_twin(t, mine, c, self.w), (c, t, mine))
        two = self.tables["setA139b2"]
        with self.assertRaisesRegex(ra.Refused, "does not name arrays-a-setA139b2.json"):
            ra.debug_twin(self.tables["setA139b3"], mine, "setA139b3", self.w)
        digest = self.commit("setA139b2", two)
        for c in ("setA139b3", "setA139b4"):
            self.assertEqual(ra.debug_twin(self.tables[c], mine, c, self.w), ("setA139b2", two, {"sha256": digest}))

        def last(k, v):
            return lambda t: t["members"][-1].__setitem__(k, v)
        for what, fn in (("a fix", lambda t: t["fix"].update(sha256="0" * 64)),
                         ("a producer", lambda t: t.update(producer_commit="0" * 40)),
                         ("the table step", lambda t: t["table"]["cmd"].append("--x")),
                         ("a root", lambda t: t["input_roots"].reverse()),
                         ("the last member's reads", last("reads", {})), ("its code", last("code_sha256", {})),
                         ("its cmd", lambda t: t["members"][-1]["cmd"].append("--x")),
                         ("its dtype", last("dtype", "float64")),
                         ("every member's dtype", lambda t: [m.update(dtype="float64") for m in t["members"]]),
                         ("a new field", last("x", 1)),
                         ("its argv another's", lambda t: t["members"][-1].update(cmd=t["members"][0]["cmd"]))):
            t = copy.deepcopy(self.tables["setA139b3"])
            fn(t)
            with self.subTest(what), self.assertRaisesRegex(ra.Refused, "in more than its member range and roster"):
                ra.debug_twin(t, mine, "setA139b3", self.w)
        odd = {c: copy.deepcopy(self.tables[c]) for c in ("setA139b2", "setA139b3")}       # one odd member in BOTH tables
        for t in odd.values():
            t["members"][-1]["dtype"] = "float64"
        self.commit("setA139b2", odd["setA139b2"])
        with self.assertRaisesRegex(ra.Refused, "in more than its member range and roster"):
            ra.debug_twin(odd["setA139b3"], mine, "setA139b3", self.w)
        self.commit("setA139b2", {**two, "class": "setA139b4"})
        with self.assertRaisesRegex(ra.Refused, "in more than its member range and roster"):
            ra.debug_twin(self.tables["setA139b3"], mine, "setA139b3", self.w)

    def test_the_submit_gate_reads_the_twins_receipt(self):
        """debug_gate for setA139b3: batch 2's receipt, table digest, member and job, at this deploy, code and plan"""
        two, three = self.tables["setA139b2"], self.tables["setA139b3"]
        digest = self.commit("setA139b2", two)
        good = {"schema": ra.DEBUG_RECEIPT, "class": "setA139b2", "pass_all": True, "table": {"sha256": digest},
                "producer_commit": ts.P2, "code": {"c": "1"}, "deploy_commit": "a" * 40, "table_step": {"rc": 0},
                "attempts": {"data_b51_j151": {"rc": 0, "verdict": "PASS", "seconds": 700.0}},
                "committed_plan": {"sha256": "5" * 64}}
        asked = []

        def run(d, cls="setA139b3", table=three):
            def receipt(spec, c, scratch):
                asked.append(("receipt", c))
                return json.dumps(d).encode(), {"path": "/r", "sha256": "2" * 64}

            def job(path, doc, c, wrapper):
                asked.append(("job", c))
                return {"pass": True}
            with unittest.mock.patch.multiple(ra, debug_receipt_bytes=receipt, debug_job_gate=job,
                                              code_digests=lambda w: {"c": "1"}, deploy_head=lambda w: "a" * 40):
                return ra.debug_gate("x", self.w, cls, table["members"], table, {"sha256": "3" * 64},
                                     scratch=Path("/s"), slurm=True, plan_sha256="5" * 64)
        self.assertTrue(run(good)["pass"])
        self.assertEqual(asked, [("receipt", "setA139b2"), ("job", "setA139b2")])
        for k, v in (("class", "setA139b3"), ("table", {"sha256": "3" * 64}), ("deploy_commit", "b" * 40), ("code", {}),
                     ("committed_plan", {}), ("attempts", {"data_b691_j791": good["attempts"]["data_b51_j151"]})):
            with self.subTest(k), self.assertRaisesRegex(ra.Refused, "debug_run.setA139b2: the receipt is not a PASS"):
                run({**good, k: v})
        with self.assertRaisesRegex(ra.Refused, "debug_run.setA139b2"):        # batch 2 itself: its own table's digest
            run(good, "setA139b2", two)

    def g(self, c):
        return {"table": self.tables[c], "wrapper": self.w, "members": self.tables[c]["members"], "anchors": [],
                "table_ref": {"path": "T", "sha256": "1" * 64}, "plan_ref": {"path": "P", "sha256": "2" * 64},
                "debug_plan": {}, "n_reads": 0, "census": None}

    def test_place_argvs_writes_the_roster_bytes_once(self):
        for c, (lo, _) in SPAN.items():
            root = Path(self.tmp.name) / c
            root.mkdir()
            names = [f"data_b{b}_j{100 + b}" for b in (lo, lo + 7)]
            ra.place_argvs(self.g(c), c, root, [names[0], *names])
            rows = dict(ln.split("\t")[3:] for ln in MINE[ROSTER[c]].decode().split("\n")[2:-1])
            self.assertEqual({p.name: sha(p.read_bytes()) for p in (root / "argv").iterdir()},
                             {f"{n}.argv.json": rows[n] for n in names})
            with self.assertRaises(FileExistsError):
                ra.place_argvs(self.g(c), c, root, names)

    def test_place_argvs_refuses_bytes_that_are_not_the_rosters(self):
        root = Path(self.tmp.name) / "r"
        root.mkdir()
        bad = {**ra.rule_argvs("setA139b2", self.w), "data_b51_j151": b"[]\n"}
        with unittest.mock.patch.object(ra, "rule_argvs", lambda *a: bad), \
                self.assertRaisesRegex(ra.Refused, "is not the roster's task argv"):
            ra.place_argvs(self.g("setA139b2"), "setA139b2", root, ["data_b51_j151"])

    def test_place_argvs_needs_a_new_directory_new_files_and_no_link(self):
        c, name = "setA139b2", "data_b51_j151"
        root = Path(self.tmp.name) / "n"
        (root / "argv").mkdir(parents=True)
        with self.assertRaises(FileExistsError):                        # an EMPTY argv/ that this pass did not make
            ra.place_argvs(self.g(c), c, root, [name])
        (root / "argv" / f"{name}.argv.json").write_bytes(ra.rule_argvs(c, self.w)[name])
        with unittest.mock.patch.object(Path, "mkdir"), self.assertRaises(FileExistsError):
            ra.place_argvs(self.g(c), c, root, [name])
        (root / "argv" / f"{name}.argv.json").unlink()
        (root / "argv").rmdir()
        with unittest.mock.patch.object(ra, "regular", lambda *a: None), \
                self.assertRaisesRegex(ra.Refused, "is not the roster's task argv"):
            ra.place_argvs(self.g(c), c, root, [name])

    def test_a_plan_class_carries_its_own_tag(self):
        """Review of #2560, driver 2: b3 on b4's plan entry."""
        plan = json.loads((ra.HERE / "plan.json").read_text())
        for c in (*SPAN, "setA139", "seeds", "cresp139"):
            self.assertEqual(plan["classes"][c]["run_tag"], ra.job_names(c)["main"].removeprefix("ensarra_main_"))
        plan["classes"]["setA139b3"]["run_tag"] = "a39b4"
        with self.assertRaisesRegex(ra.Refused, "run_tag 'a39b4' is not the class's own tag"):
            ra.plan_fields(plan, "setA139b3", 640, ts.REPO)

    def test_place_argvs_writes_nothing_for_setA139(self):
        root = Path(self.tmp.name) / "s"
        root.mkdir()
        ra.place_argvs({"table": self.one, "wrapper": self.w, "members": self.one["members"]}, "setA139", root, ["data_b1_j101"])
        self.assertEqual(list(root.iterdir()), [])

    def test_the_frozen_wrapper_reads_the_placed_file(self):
        """the REAL ensemble_data on a member's filled cmd: its cli parses, its path check admits the file under
        --out-root and every path in it, and its own reader gives the roster's digest"""
        sys.path.insert(0, str(ROOT / "nd-unfolding" / "ensemble"))
        import ensemble_data as ed
        c, root = "setA139b2", Path(self.tmp.name).resolve() / "task-0"
        root.mkdir()
        m = self.tables[c]["members"][4]
        ra.place_argvs(self.g(c), c, root, [m["name"]])
        prod = Path("/pscratch/sd/j/josephrb/pw/deploy/producer-x")
        cmd = ra.step_cmd(m, self.w, prod, root / "t.npz", root / m["name"], root)
        a = ed.parse_cli(cmd[cmd.index("--") + 1:])
        self.assertEqual(a.argv_json, root / "argv" / f"{m['name']}.argv.json")
        roots = [(Path(p), Path(p)) for p in (root, self.w, prod, *a.input_root, a.validation.parent)]
        ed.check_reads_within(a, roots, ())
        with self.assertRaises(ed.Stop):                       # the same file is refused when its root is not allowed
            ed.check_reads_within(a, roots[1:], ())
        self.assertEqual(sha(a.argv_json.read_bytes()), m["task_argv_sha256"])

    def test_every_pass_places_its_files_before_its_first_step(self):
        c = "setA139b2"
        names = [m["name"] for m in self.tables[c]["members"]]
        plan = {"members_per_task": 16, "n_members": 640, "n_tasks": 40, "held_node_h": 70.25, "gates": {}}
        for which, task, want in (("debug", None, names[:1]), ("first", None, names[:1]), ("main", 2, names[32:48]),
                                  ("repeat", 2, names[32:33])):
            with self.subTest(which):
                pw = Path(self.tmp.name) / f"pw-{which}"
                pw.mkdir()
                seen = []
                look = lambda root: sorted(p.name for p in (root / "argv").iterdir())           # noqa: E731
                if which == "repeat":
                    (pw / "main/task-2").mkdir(parents=True)
                    (pw / "main/task-2/arrays-run.json").write_text(json.dumps({
                        "pass": "main", "table": self.g(c)["table_ref"], "plan": self.g(c)["plan_ref"], "task": 2,
                        "preflight": 1, "kinematics_table": 2}))
                    (pw / "repeat").mkdir()
                a = types.SimpleNamespace(pw=pw, which=which, task=task, cls=c)

                def record(g, a):
                    return {"preflight": 1, "kinematics_table": 2}

                def table_step(g, a, root, record, mine=None):
                    seen.append(look(root))
                    return root / "t.npz"

                def run_members(g, a, root, members, table, record):
                    seen.append(look(root))
                    return True
                with unittest.mock.patch.multiple(ra, parse=lambda _: a, mode_guard=lambda _: None,
                                                  gates=lambda _: {**self.g(c), "plan": plan}, base_record=record,
                                                  first_table=lambda *_: Path("t"), witness_gate=lambda *_: None,
                                                  table_step=table_step, run_members=run_members), \
                        unittest.mock.patch.object(ra.rp, "c_repeat", lambda *_: ({}, True)), \
                        unittest.mock.patch.dict(sys.modules, ensemble_common=types.ModuleType("ensemble_common")):
                    self.assertEqual(ra.main([]), 0)
                self.assertEqual(seen, [sorted(f"{n}.argv.json" for n in want)] * (2 if which == "debug" else 1))


if __name__ == "__main__":
    unittest.main()
