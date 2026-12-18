#!/usr/bin/env python3
"""Tests of class seeds139, the seeds' DEF 139 production (DIR-RULING-SEEDS135-RUN-1218,
DIR-RULING-SEEDS135-FETCH-B-1218; local, no NERSC). Run: python3 -B tests/test_seeds139.py

The class has NO committed table: it waits on the committed read-only (re-)fetch of the seeds135 production PW. So,
as test_setA139.py does for set A, every test here builds the table from a SYNTHETIC seeds production PW (5 main and
5 repeat elements of the committed seeds table, 16 members each, and the cited member's three records), put through
the REAL fetch_arrays_a.sh, whose output is injected where the generator reads the committed fetch. Every other input
is the REAL repository's history at BASE. Expected values are computed here from committed records:

* Members: the 80 C_seed rows of the frozen release manifest, S1seed{s}_b{b}_j{100+b} (s = 45, 48, 51, 54; b = 1..20),
  each argv its seed's task line's with --pairs cut to b:100+b and every input re-pointed to setA139's two reads.
* Cmd: ens_data_fix.py --reference-free on fix-files-ki113.json, then ensemble_data at DEF 139, reference-free on
  inputs-139, the roster and the validation's done marker; code_sha256 the committed seeds table's code set plus the
  stage-1 pin at the seeds' producer.
* Validation: the class gate over every element record (an incomplete PW refuses: condition (3) of
  DIR-RULING-SEEDS135-FETCH-B-1218 is a STOP, never a re-run), the cited member's done chain and run.json fields.
* Driver: check_table passes the built table and refuses each class-defining value replaced; the argv template pins
  and the table step are the generator's.
"""
import copy
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import numpy as np

PKG_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PKG_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_arrays_a_tables as mt  # noqa: E402
import run_arrays_a as ra  # noqa: E402
import test_setA139 as tsa  # noqa: E402  (the REAL-fetch runner and the repository helpers)

CLS = "seeds139"
PROD = "a4fde1d9cae498d39161dd0478de95258db36c69"          # the seeds' M' (login_arrays_a.sh, the seeds table)
BASE = "68273e627981993d03c901b6ed918719edbe2532"          # #2283's merge: the seeds table, inputs-139, task lines
REPO = tsa.REPO
REL = tsa.REL
FETCH = f"{mt.ENS}/arrays-a-run-20261218/fetch-20261218T000000Z/s.out"   # a SYNTHETIC fetch at a production path
PWNAME = "ensemble-arraysa-seeds-20261218T000000Z"
PWABS = f"/pscratch/sd/j/josephrb/{PWNAME}"
VAL = "S1seed45_b1_j101"
VAL_DIR = f"{PWABS}/main/task-0/{VAL}"
SEEDS_TABLE = f"{REL}/tables/arrays-a-seeds.json"
STAGE1 = tsa.STAGE1
INPUTS139 = tsa.INPUTS139
RELEASE = tsa.RELEASE
PER = 16
BITWISE = f"product/ensemble-columns/{VAL}.w.npz"
BW = "c" * 64
NAMES = [f"S1seed{s}_b{b}_j{100 + b}" for s in (45, 48, 51, 54) for b in range(1, 21)]
sha = tsa.sha


def has_commit(c):
    return subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", f"{c}^{{commit}}"],
                          capture_output=True).returncode == 0


MISSING = [c for c in (BASE, PROD) if not has_commit(c)]


def need_history(case):
    if MISSING:
        case.skipTest(f"{REPO} lacks {MISSING}")


def show(path, commit=BASE):
    return tsa.show(path, commit)


def seeds_table():
    return json.loads(show(SEEDS_TABLE))


def member0():
    return seeds_table()["members"][0]


def kin():
    return f"{PWABS}/first/{seeds_table()['table']['path']}"


def argv_rel():
    return [k for k in member0()["inputs_sha256"] if k.endswith(f"/tables/attempts/{VAL}/argv.json")][0]


def digests():
    out = {Path(p).name: sha(show(p)) for p in ("nd-unfolding/ensemble/ensemble_data.py",
                                                "nd-unfolding/ensemble/ensemble_common.py")}
    names = subprocess.run(["git", "-C", str(REPO), "ls-tree", "--name-only", BASE, "nd-unfolding/ensemble/fixval/"],
                           capture_output=True, text=True, check=True).stdout.split()
    out.update({f"fixval/{Path(p).name}": sha(show(p)) for p in names
                if p.endswith(".py") and not Path(p).name.startswith("test_")})
    return out


def executed_want():
    return dict(sorted({**member0()["code_sha256"], STAGE1: sha(show(STAGE1, PROD))}.items()))


def node(kind, t, i):
    return f"nid{(100 if kind == 'main' else 200) + 10 * t + i:03d}"


def run_doc(**over):
    """the cited member's fix-validation run.json (as test_setA139.run_doc, for the seeds' first member)"""
    fix = json.loads(show(mt.FIX_FILES))
    m = member0()
    asha = m["inputs_sha256"][argv_rel()]
    meta = json.loads(str(np.load(io.BytesIO(show(m["reference"])), allow_pickle=False)["meta"]))
    bind = {"pass": True, "kind": "fix-validation",
            "fix": {"path": f"{PWABS}/deploy/wrapper/{mt.FIX_FILES}", "sha256": sha(show(mt.FIX_FILES)),
                    "pr": fix["pr"], "head": fix["head"], "files": fix["files"]},
            "completeness_check": {"argv_sha256": asha}}
    bind.update(over.pop("bind", {}))
    run = {"verdict": "PASS", "mode": "reproduction", "definition": "135", "writer": "s5p_numerics",
           "reference": f"{PWABS}/deploy/wrapper/{m['reference']}", "reference_sha256": m["reference_sha256"],
           "reference_code_sha256": meta["code_sha256"], "node": node("main", 0, 0), "table": kin(),
           "data_classes": ["C_seed"], "task_argv": json.loads(show(argv_rel())), "task_argv_sha256": asha,
           "controls": {"C-BIND": bind}, "wrapper_code_sha256": digests(),
           "code": {f"{PWABS}/deploy/producer-{PROD}/{k}": v for k, v in executed_want().items()}}
    run.update(over)
    return run


def element_recs():
    """{PW path: record} for main and repeat task-0..4, as run_arrays_a writes them"""
    table = show(SEEDS_TABLE)
    base = {"schema": "ensemble-arrays-a-run/1", "class": "seeds",
            "table": {"path": f"{PWABS}/tables/arrays-a-seeds.json", "sha256": sha(table)}, "producer_commit": PROD,
            "deploy_commit": BASE,
            "plan": {"path": f"{PWABS}/deploy/wrapper/{mt.HERE}/plan.json", "sha256": sha(show(f"{mt.HERE}/plan.json"))},
            "preflight": {"job": "100", "pass": True}, "kinematics_table": {"path": kin(), "sha256": "d" * 64},
            "pass_all": True}
    row = {"rc": 0, "verdict": "PASS", "checks": {"pass": True}}
    out = {}
    for t in range(5):
        group = NAMES[t * PER:(t + 1) * PER]
        out[f"main/task-{t}/arrays-run.json"] = {
            **base, "task": t, "pass": "main", "node": "nid000", "members": group,
            "attempts": {n: {**row, "node": node("main", t, i % 4)} for i, n in enumerate(group)}}
        w = group[0]
        out[f"repeat/task-{t}/arrays-run.json"] = {
            **base, "task": t, "pass": "repeat", "node": "nid009", "members": [w],
            "attempts": {w: {**row, "node": node("repeat", t, 0)}},
            "c_repeat": {"pass": True, "attempts": {w: {"pass": True, "nodes": [node("main", t, 0), node("repeat", t, 0)],
                                                        "bitwise": {f"product/ensemble-columns/{w}.w.npz": [BW, BW]}}}}}
    return out


def records(run=None, done=None, sums=None, elements=None, drop=()):
    dump = lambda d: d if isinstance(d, bytes) else json.dumps(d, indent=1, sort_keys=True).encode() + b"\n"  # noqa: E731
    run_b = dump(run if run is not None else run_doc())
    listed = {BITWISE: BW, "run.json": sha(run_b)}
    sums_b = sums if sums is not None else "".join(f"{v}  {k}\n" for k, v in sorted(listed.items())).encode()
    done_d = done if done is not None else {"schema": "ensemble-data/1", "verdict": "PASS", "products": listed,
                                            "sha256sums": "SHA256SUMS", "sha256sums_sha256": sha(sums_b)}
    files = {"tables/arrays-a-seeds.json": show(SEEDS_TABLE), f"main/task-0/{VAL}/run.json": run_b,
             f"main/task-0/{VAL}/SHA256SUMS": sums_b, f"main/task-0/{VAL}/ensemble_data.done": dump(done_d),
             "logs/ensarra_main_see_1_0.out": f"wave 1: {VAL}=rc0\n".encode()}
    files.update({k: dump(v) for k, v in (elements if elements is not None else element_recs()).items()})
    return {k: v for k, v in files.items() if k not in drop}


def fetched(files=None, pwname=PWNAME):
    return tsa.fetched(records() if files is None else files, pwname=pwname)


def build(raw=None):
    real = mt.mpt.show
    raw = fetched() if raw is None else raw

    def fake(repo, commit, path, binary=False):
        if path == FETCH:
            return raw if binary else raw.decode()
        return real(repo, commit, path, binary=binary)
    with unittest.mock.patch.object(mt.mpt, "show", fake):
        return mt.build_seeds139(str(REPO), BASE, PROD, validation_fetch=FETCH)


class Builder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not MISSING:
            cls.raw = fetched()
            cls.table, cls.files = build(cls.raw)

    def setUp(self):
        need_history(self)

    def refuses(self, raw, why):
        with self.assertRaises(mt.Refused) as cm:
            build(raw)
        self.assertIn(why, str(cm.exception))

    def test_the_members_are_the_80_seed_rows(self):
        release = sorted(l.split("\t")[4] for l in show(RELEASE).decode().splitlines()[1:]
                         if l.split("\t")[0] == "C_seed")
        names = [m["name"] for m in self.table["members"]]
        self.assertEqual(names, NAMES)
        self.assertEqual(sorted(f"{n}.npz" for n in names), release)
        entries = {e["name"]: e["sha256"] for e in json.loads(show(INPUTS139))["inputs"]}
        for m in self.table["members"]:
            with self.subTest(member=m["name"]):
                b = int(m["name"].split("_b")[1].split("_j")[0])
                argv = m["producer_argv"]
                self.assertEqual([t for t in argv if t.startswith("--pairs=")], [f"--pairs={b}:{100 + b}"])
                self.assertEqual(argv[argv.index("--tag") + 1], m["name"].split("_")[0])
                self.assertEqual(argv[argv.index("--npz") + 1], tsa.mt.SA139_INPUT_ROOTS[0] + "/of_inputs_5d_v2.npz")
                self.assertEqual(argv[argv.index("--bkg") + 1], tsa.mt.SA139_INPUT_ROOTS[1] + "/bkg_dump.npz")
                self.assertEqual(argv[argv.index("--expect-npz-sha256") + 1], entries["eav139-b1-run2/out/of_inputs_5d_v2.npz"])
                self.assertEqual(argv[argv.index("--expect-bkg-sha256") + 1], entries["eav139-u1a/lane4/out/bkg/bkg_dump.npz"])
                self.assertEqual(m["validation"], "seeds")
                self.assertEqual(m["producer_commit"], PROD)

    def test_the_roster_is_one_row_per_member_at_its_argv_digest(self):
        want = "# ensemble-roster/1\ndefinition\tclass\twriter\tstem\ttask_argv_sha256\n" + "".join(
            f"139\tC_seed\ts5p_numerics\t{m['name']}\t{sha(self.files[mt.ATT_SD139 + '/' + m['name'] + '/argv.json'])}\n"
            for m in self.table["members"])
        self.assertEqual(self.files[mt.ROSTER_SD139], want)
        self.assertEqual(self.table["roster"], {"path": mt.ROSTER_SD139, "sha256": sha(want)})

    def test_each_cmd_runs_the_fix_reference_free_head_then_def_139(self):
        fix_raw = show(mt.FIX_FILES)
        done = records()[f"main/task-0/{VAL}/ensemble_data.done"]
        for m in self.table["members"]:
            with self.subTest(member=m["name"]):
                cmd = m["cmd"]
                self.assertEqual(cmd[:7], [f"{{W}}/{mt.FIXVAL}", "--reference-free", "--fix-files", f"{{W}}/{mt.FIX_FILES}",
                                           "--expect-fix-files-sha256", sha(fix_raw), "--"])
                tail = cmd[7:]
                self.assertEqual(tail[:2], ["--writer", "s5p_numerics"])
                self.assertEqual(tail[tail.index("--definition") + 1], "139")
                self.assertEqual(tail[tail.index("--validation") + 1], f"{VAL_DIR}/ensemble_data.done")
                self.assertEqual(tail[tail.index("--expect-validation-sha256") + 1], sha(done))
                self.assertEqual(tail[tail.index("--roster") + 1], f"{{W}}/{mt.ROSTER_SD139}")
                self.assertNotIn("--reference", tail)
                self.assertEqual(m["code_sha256"], self.table["validations"]["seeds"]["executed"])

    def test_the_executed_set_is_the_seeds_tables_plus_the_stage1_pin(self):
        ex = self.table["validations"]["seeds"]["executed"]
        self.assertEqual(ex, executed_want())
        self.assertEqual(len(ex), 11)
        for path, digest in ex.items():
            self.assertEqual(sha(show(path, PROD)), digest)
        self.assertEqual(self.table["validations"]["seeds"]["fetch"], FETCH)
        self.assertEqual(self.table["validations"]["seeds"]["fetch_sha256"], sha(self.raw))

    def test_an_incomplete_or_wrong_pw_refuses(self):
        """condition (3): an incomplete PW is a STOP (the generator refuses), never a re-run"""
        el = element_recs()
        m0, r2 = el["main/task-0/arrays-run.json"], el["repeat/task-2/arrays-run.json"]
        TASK = "is not a seeds PASS of"
        no_rep = {k: v for k, v in el.items() if k != "repeat/task-4/arrays-run.json"}
        short = dict(el, **{"main/task-3/arrays-run.json": {**el["main/task-3/arrays-run.json"], "attempts": {
            k: v for k, v in list(el["main/task-3/arrays-run.json"]["attempts"].items())[:-1]}}})
        failed = copy.deepcopy(el)
        failed["main/task-1/arrays-run.json"]["attempts"][NAMES[PER + 5]]["verdict"] = "FAIL"
        cases = {
            "a repeat element missing": (records(elements=no_rep), "its element records are"),
            "a main element short one member": (records(elements=short), "attempted"),
            "a member not PASS": (records(elements=failed), "is not rc 0, PASS"),
            "main 0 not pass_all": (records(elements=dict(el, **{"main/task-0/arrays-run.json": {**m0, "pass_all": False}})),
                                    TASK),
            "repeat 2 another producer": (records(elements=dict(el, **{"repeat/task-2/arrays-run.json": {
                **r2, "producer_commit": "e" * 40}})), TASK),
            "repeat 2 C-REPEAT fail": (records(elements=dict(el, **{"repeat/task-2/arrays-run.json": {
                **r2, "c_repeat": {**r2["c_repeat"], "pass": False}}})), "C-REPEAT PASS"),
            "repeat 2 on main's node": (records(elements=dict(el, **{"repeat/task-2/arrays-run.json": {
                **r2, "attempts": {NAMES[2 * PER]: {**r2["attempts"][NAMES[2 * PER]], "node": node("main", 2, 0)}},
                "c_repeat": {"pass": True, "attempts": {NAMES[2 * PER]: {
                    **r2["c_repeat"]["attempts"][NAMES[2 * PER]], "nodes": [node("main", 2, 0)] * 2}}}}})),
                "C-REPEAT PASS"),
            "no run.json": (records(drop=(f"main/task-0/{VAL}/run.json",)), "a fetch that dumps a seeds PW's member records"),
            "run.json definition 139": (records(run=run_doc(definition="139")), "'definition'"),
            "run.json another class": (records(run=run_doc(data_classes=["C_stat set A"])), "'class'"),
            "run.json another node": (records(run=run_doc(node="nid077")), "'node'"),
            "done not PASS": (records(done={"schema": "ensemble-data/1", "verdict": "FAIL"}), "'done chain'"),
        }
        for what, (files, why) in cases.items():
            with self.subTest(what=what):
                self.refuses(fetched(files), why)

    def test_a_setA_pw_is_not_a_seeds_validation(self):
        self.refuses(fetched(pwname="ensemble-arraysa-setA-20261218T000000Z"), "names no seeds production PW")

    def test_the_builder_refuses_without_a_validation_fetch(self):
        with self.assertRaises(mt.Refused) as cm:
            mt.build_seeds139(str(REPO), BASE, PROD)
        self.assertIn("needs --validation-fetch", str(cm.exception))

    def test_the_cli_takes_the_validation_fetch_for_seeds139(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit) as cm:
                mt.main(["--class", CLS, "--repo", str(REPO), "--commit", BASE, "--producer", PROD, "--out", d])
            self.assertIn("required for, and only for", str(cm.exception))


class Driver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not MISSING:
            cls.raw = fetched()
            cls.table, cls.files = build(cls.raw)

    def setUp(self):
        need_history(self)
        self.tmp = tempfile.TemporaryDirectory()
        self.w = Path(self.tmp.name)
        self.write_wrapper()

    def write_wrapper(self):
        for rel, text in self.files.items():
            (self.w / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.w / rel).write_text(text)
        (self.w / FETCH).parent.mkdir(parents=True, exist_ok=True)
        (self.w / FETCH).write_bytes(self.raw)
        for rel in (INPUTS139, mt.FIX_FILES, SEEDS_TABLE, f"{REL}/tables/SHA256SUMS"):
            (self.w / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.w / rel).write_bytes(show(rel))

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_class_spec_and_its_job_names(self):
        self.assertEqual(ra.CLASSES[CLS], {"n_members": 80, "writer": "s5p_numerics", "roster_class": "C_seed",
                                           "definition": "139", "job_tag": "s39", "validations": ("seeds",),
                                           "fixval_free": True})
        self.assertIn(CLS, ra.PENDING_TABLES)
        names = ra.job_names(CLS)
        self.assertEqual(set(names.values()), {"ensarradbg_s39", "ensarra_first_s39", "ensarra_main_s39", "ensarra_rep_s39"})
        others = {n for c in ra.CLASSES if c != CLS for n in ra.job_names(c).values()}
        self.assertFalse(set(names.values()) & others)

    def test_the_plan_is_the_seeds_at_its_own_tag(self):
        plan = json.loads((PKG_DIR / "plan.json").read_text())["classes"]
        self.assertEqual({k: v for k, v in plan[CLS].items() if k != "run_tag"},
                         {k: v for k, v in plan["seeds"].items() if k != "run_tag"})
        self.assertEqual(plan[CLS]["run_tag"], "s39")
        n_tasks = -(-80 // plan[CLS]["members_per_task"])
        self.assertEqual((n_tasks, plan[CLS]["array_max_concurrent"]), (5, 5))
        p = plan[CLS]
        held = ra.cap.cap_gate(n_tasks, p["time_limit"], p["repeat_time_limit"], p["first_time_limit"],
                               p["reservation_node_h"], p["cap_node_h"])
        self.assertAlmostEqual(held, 9.0)

    def test_check_table_passes_the_built_table(self):
        members = ra.check_table(copy.deepcopy(self.table), CLS, self.w)
        self.assertEqual([m["name"] for m in members], NAMES)

    def repin(self, t, edit):
        """``edit(name, argv) -> argv`` on every member's argv.json, rewritten in the wrapper and repinned COHERENTLY:
        the member's argv digest and producer_argv, the roster's row, the roster's digest in the table and every cmd"""
        rows = []
        for m in t["members"]:
            rel = f"{mt.ATT_SD139}/{m['name']}/argv.json"
            argv = edit(m["name"], json.loads((self.w / rel).read_text()))
            text = mt.dump(argv)
            (self.w / rel).write_text(text)
            m.update(producer_argv=argv, task_argv_sha256=sha(text))
            m["inputs_sha256"][rel] = sha(text)
            rows.append(("139", "C_seed", "s5p_numerics", m["name"], sha(text)))
        roster = mt.roster_text(rows)
        (self.w / mt.ROSTER_SD139).write_text(roster)
        old = t["roster"]["sha256"]
        t["roster"]["sha256"] = sha(roster)
        for m in t["members"]:
            m["inputs_sha256"][mt.ROSTER_SD139] = sha(roster)
            m["cmd"][m["cmd"].index(old)] = sha(roster)

    def test_check_table_refuses(self):
        def bad(fn):
            self.write_wrapper()
            t = copy.deepcopy(self.table)
            fn(t)
            return t
        ms = lambda t: t["members"]                                                 # noqa: E731

        def code_short(t):
            ex = {k: v for k, v in t["validations"]["seeds"]["executed"].items() if k != STAGE1}
            t["validations"]["seeds"]["executed"] = ex
            for m in ms(t):
                m["code_sha256"] = dict(ex)

        def validation_to(done):
            def fn(t):
                v = t["validations"]["seeds"]
                old = v["done"]
                v["done"] = done
                for m in ms(t):
                    m["cmd"][m["cmd"].index(old)] = done
            return fn

        def swap_two(t):
            t["members"][0], t["members"][1] = t["members"][1], t["members"][0]

        def fetch_other(t):
            t["validations"]["seeds"]["fetch"] = f"{mt.ENS}/elsewhere/s.out"

        def marker_digest(t):
            v = t["validations"]["seeds"]
            old = v["sha256"]
            v["sha256"] = "0" * 64
            for m in ms(t):
                m["cmd"][m["cmd"].index(old)] = "0" * 64

        def table_step(t):
            t["table"]["cmd"] = [*t["table"]["cmd"], "--dtype", "float64"]

        def roots(t):                                   # reversed in the table, every cmd and the table step
            r0, r1 = t["input_roots"]
            t["input_roots"] = [r1, r0]
            for cmd in [m["cmd"] for m in ms(t)] + [t["table"]["cmd"]]:
                i, j = cmd.index(r0), cmd.index(r1)
                cmd[i], cmd[j] = r1, r0

        other_fix = "{W}/" + mt.FIX_FILES.replace("fix-files-ki113", "fix-files-other")

        def fix_moved(t):
            t["fix"] = {"path": other_fix[4:], "sha256": "f" * 64}
            for m in ms(t):
                m["cmd"][3], m["cmd"][5] = other_fix, "f" * 64
                m["inputs_sha256"].pop(mt.FIX_FILES)
                m["inputs_sha256"][other_fix[4:]] = "f" * 64

        other_roster = mt.ROSTER_SD139.replace("seeds-139", "seeds-139b")

        def roster_moved(t):
            (self.w / other_roster).write_bytes((self.w / mt.ROSTER_SD139).read_bytes())
            t["roster"]["path"] = other_roster
            for m in ms(t):
                m["cmd"][m["cmd"].index(f"{{W}}/{mt.ROSTER_SD139}")] = f"{{W}}/{other_roster}"
                m["inputs_sha256"][other_roster] = m["inputs_sha256"].pop(mt.ROSTER_SD139)

        def extra_read(t):
            for m in ms(t):
                m["reads"][mt.SA139_INPUT_ROOTS[0] + "/extra.npy"] = "0" * 64

        def writer_other(t):
            for m in ms(t):
                m["cmd"][m["cmd"].index("--writer") + 1] = "s5p_universe"

        def no_make_table(t):
            t["table"]["cmd"] = [x for x in t["table"]["cmd"] if x != "--make-table"]

        def pair_other(t):                              # member 0 runs pair 2:102 (its template unchanged)
            self.repin(t, lambda n, a: [("--pairs=2:102" if x == "--pairs=1:101" else x) for x in a])

        def template_other(t):                          # every member's argv one token longer
            self.repin(t, lambda n, a: [*a, "--verbose"])

        cases = {
            "the code set short of the stage-1 pin": (code_short, "code set is not the seeds table's"),
            "the validation a setA PW's": (validation_to(
                f"/pscratch/sd/j/josephrb/ensemble-arraysa-setA-20261218T000000Z/main/task-0/{VAL}/ensemble_data.done"),
                "not a seeds production PW's main task-0"),
            "the validation another member": (validation_to(f"{PWABS}/main/task-1/S1seed48_b1_j101/ensemble_data.done"),
                                              "not a seeds production PW's main task-0"),
            "the validation under another seeds PW": (validation_to(
                f"/pscratch/sd/j/josephrb/ensemble-arraysa-seeds-20261217T000000Z/main/task-0/{VAL}/ensemble_data.done"),
                "not the done marker"),
            "the marker at another digest": (marker_digest, "not the done marker"),
            "the fetch not a production fetch path": (fetch_other, "names no committed arrays-a production fetch"),
            "two members swapped": (swap_two, "members are not S1seed"),
            "the table step changed": (table_step, "table step"),
            "the roots reordered coherently": (roots, "input_roots are not"),
            "the fix record moved coherently": (fix_moved, "fix record is not"),
            "the roster moved coherently": (roster_moved, "roster or input manifest is not the class's"),
            "an extra read under the roots": (extra_read, "reads are not exactly"),
            "another writer in every cmd": (writer_other, "--writer is not s5p_numerics"),
            "the table step without --make-table": (no_make_table, "--make-table"),
            "member 0 another pair, repinned": (pair_other, "is not the one pair 1:101"),
            "every argv off its template, repinned": (template_other, "frozen template"),
        }
        for what, (fn, why) in cases.items():
            with self.subTest(what=what):
                with self.assertRaises(ra.Refused) as cm:
                    ra.check_table(bad(fn), CLS, self.w)
                self.assertIn(why, str(cm.exception))

    def test_the_argv_template_pins_are_the_generators(self):
        by_seed = {}
        for m in self.table["members"]:
            t = json.dumps(["--pairs={PAIR}" if str(x).startswith("--pairs=") else x for x in m["producer_argv"]],
                           separators=(",", ":"))
            by_seed.setdefault(int(re.match(r"S1seed(\d+)_", m["name"])[1]), set()).add(sha(t))
        self.assertEqual({s: d.pop() for s, d in by_seed.items() if len(d) == 1}, ra.SD139_ARGV_TEMPLATES)
        self.assertEqual(self.table["table"], ra.SD139_TABLE_STEP)
        self.assertEqual(ra.SD139_ATT, mt.ATT_SD139)
        self.assertEqual(ra.SD139_ROSTER, mt.ROSTER_SD139)
        self.assertEqual(ra.SD139_NAMES, NAMES)
        self.assertTrue(ra.SA139_FETCH.fullmatch(FETCH))

    def test_census_pins_the_validation_marker_and_both_reads(self):
        pins = ra.census_pins(self.table["members"], [], self.table["validations"])
        v = self.table["validations"]["seeds"]
        self.assertEqual(pins.pop(v["done"]), v["sha256"])
        self.assertEqual(pins, self.table["members"][0]["reads"])


if __name__ == "__main__":
    unittest.main()
