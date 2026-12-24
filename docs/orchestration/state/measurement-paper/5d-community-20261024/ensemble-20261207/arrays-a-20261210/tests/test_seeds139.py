#!/usr/bin/env python3
"""Tests of class seeds139, the seeds' DEF 139 production (DIR-RULING-SEEDS135-RUN-1218,
DIR-RULING-SEEDS135-FETCH-B-1218; local, no NERSC). Run: python3 -B tests/test_seeds139.py

The class's table is COMMITTED (2026-12-19, from the read-only re-fetch of the seeds135 production PW at main
744d1fd7; class Landed regenerates it). As test_setA139.py does for set A, the other tests build the table from a SYNTHETIC seeds production PW (5 main and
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
import functools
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


@functools.lru_cache(maxsize=None)
def show(path, commit=BASE):
    """the repository's bytes at ``commit`` (cached: bytes are immutable; the fixtures read the same files per member)"""
    return tsa.show(path, commit)


def seeds_table():
    return json.loads(show(SEEDS_TABLE))


@functools.lru_cache(maxsize=None)
def _pins():
    return {m["name"]: [v for k, v in m["inputs_sha256"].items() if k.endswith(f"/tables/attempts/{m['name']}/argv.json")][0]
            for m in seeds_table()["members"]}


@functools.lru_cache(maxsize=None)
def _meta_code():
    return json.dumps(json.loads(str(np.load(io.BytesIO(show(member0()["reference"])), allow_pickle=False)["meta"]))["code_sha256"])


def member0():
    return seeds_table()["members"][0]


def kin():
    return f"{PWABS}/first/{seeds_table()['table']['path']}"


def argv_rel():
    return [k for k in member0()["inputs_sha256"] if k.endswith(f"/tables/attempts/{VAL}/argv.json")][0]


def digests():
    return json.loads(_digests())


@functools.lru_cache(maxsize=None)
def _digests():
    out = {Path(p).name: sha(show(p)) for p in ("nd-unfolding/ensemble/ensemble_data.py",
                                                "nd-unfolding/ensemble/ensemble_common.py")}
    names = subprocess.run(["git", "-C", str(REPO), "ls-tree", "--name-only", BASE, "nd-unfolding/ensemble/fixval/"],
                           capture_output=True, text=True, check=True).stdout.split()
    out.update({f"fixval/{Path(p).name}": sha(show(p)) for p in names
                if p.endswith(".py") and not Path(p).name.startswith("test_")})
    return json.dumps(out)


def executed_want():
    return dict(sorted({**member0()["code_sha256"], STAGE1: sha(show(STAGE1, PROD))}.items()))


def node(kind, t, i):
    return f"nid{(100 if kind == 'main' else 200) + 10 * t + i:03d}"


def argv_pin(name):
    return _pins()[name]


def group_of(name):
    i = NAMES.index(name)
    return i // PER, i % PER


def main_node(name):
    t, i = group_of(name)
    return node("main", t, i % 4)


def run_doc(name=VAL, **over):
    """a member's fix-validation run.json, its fields as ensemble_data / ens_data_fix write them (the cited member's
    as test_setA139.run_doc); its reference its own seeds table row's, its Slurm job its main element's"""
    fix = json.loads(show(mt.FIX_FILES))
    m = seeds_table()["members"][NAMES.index(name)]
    asha = argv_pin(name)
    bind = {"pass": True, "kind": "fix-validation",
            "fix": {"path": f"{PWABS}/deploy/wrapper/{mt.FIX_FILES}", "sha256": sha(show(mt.FIX_FILES)),
                    "pr": fix["pr"], "head": fix["head"], "files": fix["files"]},
            "completeness_check": {"argv_sha256": asha}}
    bind.update(over.pop("bind", {}))
    run = {"verdict": "PASS", "mode": "reproduction", "definition": "135", "writer": "s5p_numerics", "stem": name,
           "reference": f"{PWABS}/deploy/wrapper/{m['reference']}", "reference_sha256": m["reference_sha256"],
           "reference_code_sha256": json.loads(_meta_code()), "node": main_node(name), "table": kin(), "table_sha256": KS,
           "slurm_job": str(1000 + group_of(name)[0]),
           "data_classes": ["C_seed"], "task_argv": json.loads(show(argv_rel())), "task_argv_sha256": asha,
           "controls": {"C-BIND": bind, "C-PINS": {"pass": True}, "C-REHASH": {"pass": True}},
           "wrapper_code_sha256": digests(),
           "code": {f"{PWABS}/deploy/producer-{PROD}/{k}": v for k, v in executed_want().items()}}
    run.update(over)
    return run


KS = "d" * 64                                                 # the first step's kinematics table digest


def col(name):
    return f"product/ensemble-columns/{name}.w.npz"


def uni(name):
    return f"product/ensemble-union/{name}.union.npz"


def refs():
    table = show(SEEDS_TABLE)
    tref = {"path": f"{PWABS}/tables/arrays-a-seeds.json", "sha256": sha(table)}
    plan = {"path": f"{PWABS}/deploy/wrapper/{mt.HERE}/plan.json", "sha256": sha(show(f"{mt.HERE}/plan.json"))}
    return tref, plan


def preflight_doc():
    tref, plan = refs()
    return {"pass": "preflight", "pass_all": True, "table": tref, "plan": plan, "class": "seeds", "producer_commit": PROD,
            "deploy_commit": BASE,
            "gates": {"debug_run": {"pass": True, "path": "x/debug-run.json", "sha256": "e" * 64,
                                    "job": {"pass": True, "job": "99"}}}}


def dump(d):
    return d if isinstance(d, bytes) else json.dumps(d, indent=1, sort_keys=True).encode() + b"\n"


def pref(pf=None):
    return {"pass": True, "job": "99", "sha256": sha(dump(pf if pf is not None else preflight_doc()))}


def first_doc():
    tref, plan = refs()
    return {"pass": "first", "pass_all": True, "table": tref, "plan": plan, "preflight": pref(), "class": "seeds",
            "producer_commit": PROD, "deploy_commit": BASE, "slurm_job": "900",
            "table_step": {"rc": 0, "sha256": KS, "path": kin()}}


def element_recs():
    """{PW path: record} for main and repeat task-0..4, as run_arrays_a writes them"""
    tref, plan = refs()
    base = {"schema": "ensemble-arrays-a-run/1", "class": "seeds", "table": tref, "producer_commit": PROD,
            "deploy_commit": BASE, "plan": plan, "preflight": pref(),
            "kinematics_table": {"path": kin(), "sha256": KS}, "pass_all": True}
    row = {"rc": 0, "verdict": "PASS", "checks": {"pass": True}}
    out = {}
    for t in range(5):
        group = NAMES[t * PER:(t + 1) * PER]
        out[f"main/task-{t}/arrays-run.json"] = {
            **base, "task": t, "pass": "main", "node": "nid000", "members": group, "slurm_job": str(1000 + t),
            "array_job": "1100",
            "attempts": {n: {**row, "node": node("main", t, i % 4)} for i, n in enumerate(group)}}
        w = group[0]
        out[f"repeat/task-{t}/arrays-run.json"] = {
            **base, "task": t, "pass": "repeat", "node": "nid009", "members": [w], "slurm_job": str(2000 + t),
            "array_job": "2100",
            "attempts": {w: {**row, "node": node("repeat", t, 0)}},
            "c_repeat": {"pass": True, "attempts": {w: {
                "pass": True, "jobs": [str(1000 + t), str(2000 + t)], "steps": [[0, "PASS"], [0, "PASS"]],
                "nodes": [node("main", t, 0), node("repeat", t, 0)],
                "bitwise": {col(w): [sha(col(w)), sha(col(w))], uni(w): [sha(uni(w)), sha(uni(w))]},
                "products": {f"product/{w}.npz": {"pass": True, "members_equal": True}}}}}}
    return out


def member_files(name, run=None, done=None, sums=None):
    where = f"main/task-{group_of(name)[0]}/{name}"
    run_b = dump(run if run is not None else run_doc(name))
    listed = {f"product/{name}.npz": sha(name), col(name): sha(col(name)), uni(name): sha(uni(name)), "run.json": sha(run_b)}
    sums_b = sums if sums is not None else "".join(f"{v}  {k}\n" for k, v in sorted(listed.items())).encode()
    done_d = done if done is not None else {"schema": "ensemble-data/1", "verdict": "PASS", "products": listed,
                                            "sha256sums": "SHA256SUMS", "sha256sums_sha256": sha(sums_b)}
    return {f"{where}/run.json": run_b, f"{where}/SHA256SUMS": sums_b, f"{where}/ensemble_data.done": dump(done_d)}


def records(run=None, done=None, sums=None, elements=None, drop=(), runs=None, extra=None):
    """the PW's files; ``run``/``done``/``sums`` replace the cited member's, ``runs`` {member: run.json} others'"""
    files = {"tables/arrays-a-seeds.json": show(SEEDS_TABLE), "preflight/preflight.json": dump(preflight_doc()),
             "first/arrays-run.json": dump(first_doc()), "logs/ensarra_main_see_1_0.out": f"wave 1: {VAL}=rc0\n".encode()}
    for n in NAMES:
        if n == VAL:
            files.update(member_files(n, run, done, sums))
        else:
            files.update(member_files(n, (runs or {}).get(n)))
    files.update({k: dump(v) for k, v in (elements if elements is not None else element_recs()).items()})
    files.update(extra or {})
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


OLD_DEPLOY = "98b6082f2df8a69f44325faf926264c98471d47c"   # 12-11: the seeds' 16-wide plan, an EARLIER seeds table


def done_fail():
    f = member_files(VAL)
    done = json.loads(f[f"main/task-0/{VAL}/ensemble_data.done"])
    return {**done, "verdict": "FAIL"}


def no_union():
    """another member's SHA256SUMS without its union file, its marker's products and digest kept coherent"""
    name = NAMES[4 * PER + 7]
    where = f"main/task-4/{name}"
    files = records()
    run_b = files[f"{where}/run.json"]
    listed = {f"product/{name}.npz": sha(name), col(name): sha(col(name)), "run.json": sha(run_b)}
    sums_b = "".join(f"{v}  {k}\n" for k, v in sorted(listed.items())).encode()
    files[f"{where}/SHA256SUMS"] = sums_b
    files[f"{where}/ensemble_data.done"] = dump({"schema": "ensemble-data/1", "verdict": "PASS", "products": listed,
                                                "sha256sums": "SHA256SUMS", "sha256sums_sha256": sha(sums_b)})
    return files


def sums_with(name, extra=None, drop=None):
    """``name``'s SHA256SUMS with one file added or dropped, its marker's products and digest kept coherent"""
    where = f"main/task-{group_of(name)[0]}/{name}"
    files = records()
    listed = dict(json.loads(files[f"{where}/ensemble_data.done"])["products"])
    if extra:
        listed[extra] = sha(extra)
    listed.pop(drop, None)
    sums_b = "".join(f"{v}  {k}\n" for k, v in sorted(listed.items())).encode()
    files[f"{where}/SHA256SUMS"] = sums_b
    files[f"{where}/ensemble_data.done"] = dump({"schema": "ensemble-data/1", "verdict": "PASS", "products": listed,
                                                "sha256sums": "SHA256SUMS", "sha256sums_sha256": sha(sums_b)})
    return files


def gate_args():
    t = seeds_table()
    return dict(names=NAMES, per=PER, table_sha=sha(show(SEEDS_TABLE)), producer=PROD, fix_sha=sha(show(mt.FIX_FILES)),
                argv_pins=dict(_pins()), table_path=t["table"]["path"])


def on_deploy(deploy, tree=None):
    """every record at ``deploy``, on its plan (by sha256; read at ``tree`` when the deploy is a made-up commit), coherently"""
    plan = {**refs()[1], "sha256": sha(show(f"{mt.HERE}/plan.json", tree or deploy))}
    pf = {**preflight_doc(), "plan": plan, "deploy_commit": deploy}
    pr = {"pass": True, "job": "99", "sha256": sha(dump(pf))}
    return records(extra={"preflight/preflight.json": dump(pf),
                          "first/arrays-run.json": dump({**first_doc(), "plan": plan, "preflight": pr,
                                                         "deploy_commit": deploy})},
                   elements={k: {**v, "deploy_commit": deploy, "plan": plan, "preflight": pr}
                             for k, v in element_recs().items()})


def repo_blob(wrapper, commit, path):
    """run_arrays_a.deploy_blob on the repository (a Driver test's wrapper is a temp dir, not a clone)"""
    try:
        return show(path, commit)
    except subprocess.CalledProcessError:
        raise ra.cp.GateRefused(f"the deploy {commit} holds no readable {path}") from None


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

    def test_the_deploys_wrapper_must_be_this_commits_with_the_fix(self):
        """seeds139_validation reads the wrapper digests AT THE DEPLOY, a commit that is NOT the build's here (mutant
        XR2521-D6-seeds139-deploy-is-commit survived with both at BASE): the same wrapper at both passes; no fix wrapper
        there, any digest not the build commit's, or the fix wrapper missing from both, refuses."""
        real, real_show, deploy = mt.fixval_digests, mt.mpt.show, "d" * 40

        def show_deploy(repo, commit, path, binary=False):          # the deploy's tree is BASE's
            return real_show(repo, BASE if commit == deploy else commit, path, binary=binary)
        raw = fetched(on_deploy(deploy, tree=BASE))
        nofix = lambda d: {k: v for k, v in d.items() if k != "fixval/ens_data_fix.py"}  # noqa: E731
        for what, alter, both in (("the same wrapper at both", None, False),
                                  ("no fix wrapper at the deploy", nofix, False),
                                  ("a deploy digest not the commit's", lambda d: {**d, "ensemble_data.py": "0" * 64}, False),
                                  ("no fix wrapper at the deploy or the commit", nofix, True)):
            calls = []

            def fake(repo, commit, alter=alter, calls=calls, both=both):
                calls.append(commit)
                d = real(repo, BASE)
                return alter(d) if alter and (commit == deploy or both) else d
            with self.subTest(what=what), unittest.mock.patch.object(mt, "fixval_digests", fake), \
                    unittest.mock.patch.object(mt.mpt, "show", show_deploy):
                if alter is None:
                    build(raw)
                else:
                    self.refuses(raw, "wrapper digests are not")
                self.assertIn(deploy, calls)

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
        """condition (3): an incomplete PW is a STOP (the generator refuses), never a re-run; read 1 of the seeds139
        package: every element, every member's chain and every repeat's bitwise comparison is evidence (BLOCKER 2),
        the cited run is checked against what it binds (MAJOR 4); each case FOR its own check"""
        el = element_recs()
        m0, r2, r3 = (el[k] for k in ("main/task-0/arrays-run.json", "repeat/task-2/arrays-run.json",
                                       "repeat/task-3/arrays-run.json"))
        w2, w3, far = NAMES[2 * PER], NAMES[3 * PER], NAMES[4 * PER + 7]
        TASK = "is not a seeds PASS of the table"
        CR, BW_ = "is no C-REPEAT PASS", "did not compare its column and union files"

        def rep(r, w, **row):
            return {**r, "c_repeat": {"pass": True, "attempts": {w: {**r["c_repeat"]["attempts"][w], **row}}}}

        def with_el(k, rec):
            return records(elements=dict(el, **{k: rec}))
        no_rep = {k: v for k, v in el.items() if k != "repeat/task-4/arrays-run.json"}
        short = dict(el, **{"main/task-3/arrays-run.json": {**el["main/task-3/arrays-run.json"], "attempts": {
            k: v for k, v in list(el["main/task-3/arrays-run.json"]["attempts"].items())[:-1]}}})
        failed = copy.deepcopy(el)
        failed["main/task-1/arrays-run.json"]["attempts"][NAMES[PER + 5]]["verdict"] = "FAIL"
        pf_other = dict(preflight_doc(), pass_all=False)
        pf_cls, pf_dep = dict(preflight_doc(), **{"class": "setA"}), dict(preflight_doc(), deploy_commit=OLD_DEPLOY)
        ARR = "one main and one repeat array job"
        STRAY = "no record of a member of its element"
        SAME = "wrapper, executed code, controls or fix record is not"
        PROD_ = "no PASS comparison of exactly its product"
        cases = {
            "a repeat element missing": (records(elements=no_rep), "the element records are"),
            "a main element short one member": (records(elements=short), "attempted"),
            "a member not PASS": (records(elements=failed), "is not rc 0, PASS"),
            "main 0 not pass_all": (with_el("main/task-0/arrays-run.json", {**m0, "pass_all": False}), TASK),
            "repeat 2 another producer": (with_el("repeat/task-2/arrays-run.json", {**r2, "producer_commit": "e" * 40}), TASK),
            "repeat 2 in no Slurm job": (with_el("repeat/task-2/arrays-run.json", {**r2, "slurm_job": None}), TASK),
            "no preflight record": (records(drop=("preflight/preflight.json",)), "dumps no preflight/preflight.json"),
            "the preflight not PASS (every record its digest)": (
                records(extra={"preflight/preflight.json": dump(pf_other)},
                        elements={k: {**v, "preflight": pref(pf_other)} for k, v in el.items()}),
                "preflight/preflight.json is not a seeds PASS"),
            "every element on another preflight digest": (records(elements={k: {**v, "preflight": {**v["preflight"],
                "sha256": "0" * 64}} for k, v in el.items()}), TASK),
            "no first record": (records(drop=("first/arrays-run.json",)), "dumps no first/arrays-run.json"),
            "every element on a kinematics table the first step did not make": (records(elements={
                k: {**v, "kinematics_table": {"path": kin(), "sha256": "e" * 64}} for k, v in el.items()}), TASK),
            "repeat 2 C-REPEAT fail": (with_el("repeat/task-2/arrays-run.json", {**r2, "c_repeat": {**r2["c_repeat"],
                                                                                                    "pass": False}}), CR),
            "repeat 2 on main's node": (with_el("repeat/task-2/arrays-run.json", rep(
                {**r2, "attempts": {w2: {**r2["attempts"][w2], "node": node("main", 2, 0)}}}, w2,
                nodes=[node("main", 2, 0)] * 2)), CR),
            "repeat 2's C-REPEAT of other jobs": (with_el("repeat/task-2/arrays-run.json", rep(r2, w2, jobs=["1", "2"])), CR),
            "repeat 3 compared nothing": (with_el("repeat/task-3/arrays-run.json", rep(r3, w3, bitwise={})), BW_),
            "repeat 3 compared only its column": (with_el("repeat/task-3/arrays-run.json", rep(r3, w3, bitwise={
                col(w3): [sha(col(w3))] * 2})), BW_),
            "repeat 3 compared digests that are not its SHA256SUMS'": (with_el("repeat/task-3/arrays-run.json", rep(
                r3, w3, bitwise={col(w3): ["e" * 64] * 2, uni(w3): [sha(uni(w3))] * 2})), BW_),
            "no run.json": (records(drop=(f"main/task-0/{VAL}/run.json",)), "a fetch that dumps a seeds PW's member records"),
            "another member's run.json absent": (records(drop=(f"main/task-4/{far}/run.json",)), f"main/task-4/{far}/run.json"),
            "another member's run not PASS": (records(runs={far: run_doc(far, verdict="FAIL")}), "'verdict'"),
            "another member's run another stem": (records(runs={far: run_doc(far, stem=VAL)}), "'stem'"),
            "another member's argv not its table pin": (records(runs={far: run_doc(far, task_argv_sha256="b" * 64)}),
                                                        "'argv'"),
            "the cited run on other table bytes": (records(run=run_doc(table_sha256="e" * 64)), "'table'"),
            "the cited run with a failed control": (records(run=run_doc(controls={**run_doc()["controls"],
                                                                                  "C-REHASH": {"pass": False}})), "'controls'"),
            "the cited task argv not the committed argv (digests claimed)": (
                records(run=run_doc(task_argv=[*run_doc()["task_argv"], "--iters=1"])), "'task argv'"),
            "run.json definition 139": (records(run=run_doc(definition="139")), "'definition'"),
            "run.json another class": (records(run=run_doc(data_classes=["C_stat set A"])), "'class'"),
            "run.json another node": (records(run=run_doc(node="nid077")), "'node'"),
            "every run's wrapper not the deploy's": (records(
                run=run_doc(wrapper_code_sha256={**digests(), "ensemble_data.py": "0" * 64}),
                runs={n: run_doc(n, wrapper_code_sha256={**digests(), "ensemble_data.py": "0" * 64}) for n in NAMES[1:]}),
                "'wrapper'"),
            "done not PASS (its chain intact)": (records(done=done_fail()), "the done chain does not hold"),
            "another member's union product unlisted (its chain intact)": (no_union(), "is not exactly"),
            "another member's C-BIND not a fix validation": (records(runs={far: run_doc(far, bind={"kind": "c-bind"})}),
                                                             "'C-BIND'"),
            "the first step not pass_all": (records(extra={"first/arrays-run.json": dump({**first_doc(), "pass_all": False})}),
                                            "first/arrays-run.json is not a seeds PASS"),
            "the deploy holds another seeds table": (on_deploy(OLD_DEPLOY), "does not hold the committed seeds table"),
            "the records on a plan the deploy does not hold": (records(
                extra={"preflight/preflight.json": dump({**preflight_doc(), "plan": {**refs()[1], "sha256": "0" * 64}}),
                       "first/arrays-run.json": dump({**first_doc(), "plan": {**refs()[1], "sha256": "0" * 64},
                                                      "preflight": {**pref(), "sha256": sha(dump({**preflight_doc(),
                                                          "plan": {**refs()[1], "sha256": "0" * 64}}))}})},
                elements={k: {**v, "plan": {**refs()[1], "sha256": "0" * 64},
                              "preflight": {**pref(), "sha256": sha(dump({**preflight_doc(),
                                                                          "plan": {**refs()[1], "sha256": "0" * 64}}))}}
                          for k, v in el.items()}), "is not the one the records name"),
            "a production-named PW with the debug marker": (records(extra={"ENS-DEBUG-PW.json": b"{}\n"}), "debug PW"),
            # read 2 of the seeds139 package, finding 2: job and record identity
            "the preflight of another class (every record its digest)": (
                records(extra={"preflight/preflight.json": dump(pf_cls)},
                        elements={k: {**v, "preflight": pref(pf_cls)} for k, v in el.items()}),
                "preflight/preflight.json is not a seeds PASS"),
            "the preflight at another deploy (every record its digest)": (
                records(extra={"preflight/preflight.json": dump(pf_dep)},
                        elements={k: {**v, "preflight": pref(pf_dep)} for k, v in el.items()}),
                "preflight/preflight.json is not a seeds PASS"),
            "the first step at another producer": (records(extra={"first/arrays-run.json": dump(
                {**first_doc(), "producer_commit": "e" * 40})}), "first/arrays-run.json is not a seeds PASS"),
            "the first step in no Slurm job": (records(extra={"first/arrays-run.json": dump(
                {**first_doc(), "slurm_job": None})}), "first/arrays-run.json is not a seeds PASS"),
            "the first table step rc 1": (records(extra={"first/arrays-run.json": dump(
                {**first_doc(), "table_step": {**first_doc()["table_step"], "rc": 1}})}), "first's table step is not rc 0"),
            "the first table step made another file": (records(extra={"first/arrays-run.json": dump(
                {**first_doc(), "table_step": {**first_doc()["table_step"], "path": kin() + ".old"}})}),
                "first's table step is not rc 0"),
            "main 2 in another array job": (with_el("main/task-2/arrays-run.json", {**el["main/task-2/arrays-run.json"],
                                                                                    "array_job": "1199"}), ARR),
            "every repeat in no array job": (records(elements={k: ({**v, "array_job": None} if k.startswith("repeat/")
                                                                   else v) for k, v in el.items()}), TASK),
            "the first step in main 0's job": (records(extra={"first/arrays-run.json": dump(
                {**first_doc(), "slurm_job": "1000"})}), ARR),
            "another member's run.json in another Slurm job": (records(runs={far: run_doc(far, slurm_job="7")}), "'job'"),
            "task 1's member dumped under task 0": (records(extra={f"main/task-0/{NAMES[PER]}/run.json": b"{}\n"}), STRAY),
            # finding 4: products, controls, one wrapper / code / fix for every member
            "another member's SHA256SUMS with an extra file (its chain intact)": (sums_with(far, extra="product/x.npz"),
                                                                                  "is not exactly"),
            "another member's SHA256SUMS without its product (its chain intact)": (sums_with(far, drop=f"product/{far}.npz"),
                                                                                    "is not exactly"),
            "every member without C-PINS": (records(
                run=run_doc(controls={k: v for k, v in run_doc()["controls"].items() if k != "C-PINS"}),
                runs={n: run_doc(n, controls={k: v for k, v in run_doc(n)["controls"].items() if k != "C-PINS"})
                      for n in NAMES[1:]}), "'controls'"),
            "another member with an extra control": (records(runs={far: run_doc(far, controls={
                **run_doc(far)["controls"], "C-EXTRA": {"pass": True}})}), SAME),
            "another member's wrapper digests": (records(runs={far: run_doc(far, wrapper_code_sha256={
                **digests(), "ensemble_common.py": "0" * 64})}), SAME),
            "another member's executed code": (records(runs={far: run_doc(far, code={
                **run_doc(far)["code"], "x.py": "0" * 64})}), SAME),
            "another member's fix record (another head)": (records(runs={far: run_doc(far, bind={"fix": {
                **run_doc(far)["controls"]["C-BIND"]["fix"], "head": "0" * 40}})}), SAME),
            "another member's reference another row's": (records(runs={far: run_doc(far, reference=run_doc()["reference"],
                                                                                   reference_sha256=run_doc()["reference_sha256"])}),
                                                         "reference is not its seeds table row's"),
            "repeat 3 compared no product": (with_el("repeat/task-3/arrays-run.json", rep(r3, w3, products={})), PROD_),
            "repeat 3's product comparison failed": (with_el("repeat/task-3/arrays-run.json", rep(
                r3, w3, products={f"product/{w3}.npz": {"pass": False}})), PROD_),
        }
        for what, (files, why) in cases.items():
            with self.subTest(what=what):
                self.refuses(fetched(files), why)

    def test_the_executed_set_is_rehashed_at_the_producer(self):
        """read 1 MAJOR 6: one executed file whose bytes at the producer are not its pin refuses (the stage-1 inspect pin,
        which the frozen guard does not re-hash)"""
        real = mt.mpt.show

        def fake(repo, commit, path, binary=False):
            if path == FETCH:
                return self.raw if binary else self.raw.decode()
            if commit == PROD and path == STAGE1 and sys._getframe(1).f_code.co_name in ("seeds_validation", "<dictcomp>"):
                return b"not the pinned bytes\n" if binary else "not the pinned bytes\n"
            return real(repo, commit, path, binary=binary)
        with unittest.mock.patch.object(mt.mpt, "show", fake):
            with self.assertRaises(mt.Refused) as cm:
                mt.build_seeds139(str(REPO), BASE, PROD, validation_fetch=FETCH)
        self.assertIn(f"re-hashed at {PROD} is not its 11 pins", str(cm.exception))

    def test_the_fetch_must_end_with_a_manifest_of_its_evidence(self):
        """read 1 MINOR 7: a manifest that does not list a dumped block at its sha256, a tail-forged manifest header,
        or a missing footer refuses (cp.fetch_complete, which the class gate runs)"""
        raw = self.raw
        _, blocks, end = mt.cp.fetch_sections(raw)
        mt.cp.fetch_complete(raw, end, blocks)
        row = f"{sha(blocks[f'main/task-0/{VAL}/run.json'])}\t".encode()
        mrow = raw[raw.index(row):raw.index(b"\n", raw.index(row)) + 1]
        size = f"\t{len(blocks[f'main/task-0/{VAL}/run.json'])}\t".encode()
        head = raw.index(mt.cp.MANIFEST_HEAD)
        cases = {"a block's manifest row at another digest": raw.replace(row, b"0" * 64 + b"\t", 1),
                 "no footer": raw[:raw.rindex(b"end=")],
                 # seeds139 mutant run at f9cbde85: SD139-gate-complete-footer-any survived (a failed fetch passed)
                 "a failed fetch's footer (rc=1), every row intact": raw[:raw.rindex(b" rc=0\n")] + b" rc=1\n",
                 # read 2, finding 7
                 "a log tail between the evidence and the manifest": raw[:head] + b"== TAIL main/task-0/logs/x.out\nhi\n"
                 + raw[head:],
                 "a manifest row twice": raw.replace(mrow, mrow + mrow, 1),
                 "a block's manifest row at another size": raw.replace(mrow, mrow.replace(size, b"\t1\t"), 1),
                 "the debug marker listed only in the manifest": raw.replace(mrow, mrow + b"hard-linked-not-read\t3\t"
                                                                             b"ENS-DEBUG-PW.json\n", 1),
                 "cut right after the evidence region": raw[:end],
                 "a forged manifest header then a row-less tail": raw.replace(b"\nend=", b"\n== MANIFEST (every file under "
                                                                               b"PW except the deploy; forged)\nend=", 1)}
        whys = {"no footer": "did not end", "a failed fetch's footer (rc=1), every row intact": "did not end",
                "a log tail between the evidence and the manifest": "not followed at once by the manifest",
                "a manifest row twice": "twice", "a block's manifest row at another size": "sha256 and size",
                "the debug marker listed only in the manifest": "its manifest", "cut right after the evidence region":
                "did not end"}
        for what, bad in cases.items():
            with self.subTest(what=what):
                with self.assertRaises(mt.cp.GateRefused) as cm:
                    mt.cp.fetch_complete(bad, end, blocks)
                self.assertIn(whys.get(what, ""), str(cm.exception))
        self.refuses(cases["a block's manifest row at another digest"], "does not list")      # the gate runs it

    def test_the_width_is_the_productions_whatever_a_plan_says(self):
        """read 2, finding 3: the gate runs the seeds 80 at 16 a task (5 + 5 elements) whatever members_per_task it is
        given, and the deploy's plan must say 16"""
        mt.cp.seeds_class_gate(self.raw, **gate_args())
        with self.assertRaises(mt.cp.GateRefused) as cm:
            mt.cp.seeds_class_gate(self.raw, **{**gate_args(), "per": 80})
        self.assertIn("not the production's 80 at 16", str(cm.exception))
        plan = json.loads(show(f"{mt.HERE}/plan.json"))
        plan["classes"]["seeds"]["members_per_task"] = 80
        praw = json.dumps(plan).encode()
        blobs = {f"{mt.HERE}/plan.json": praw, SEEDS_TABLE: show(SEEDS_TABLE)}
        with self.assertRaises(mt.cp.GateRefused) as cm:
            mt.cp.seeds_deploy_check(lambda c, p: blobs[p], BASE, {"sha256": sha(praw)}, sha(show(SEEDS_TABLE)))
        self.assertIn("does not run the seeds 16 a task", str(cm.exception))

    def test_the_deploys_wrapper_must_be_this_commits_whole(self):
        """read 2, finding 4: the seeds135 deploy's wrapper digests are seeds139's commit's, with fixval/ens_data_fix.py"""
        real = mt.fixval_digests
        calls = []

        def later_differs(repo, commit):                # the second call (this commit's) one digest off
            calls.append(commit)
            d = real(repo, commit)
            return {**d, "ensemble_data.py": "0" * 64} if len(calls) == 2 else d

        def no_fix(repo, commit):
            return {k: v for k, v in real(repo, commit).items() if k != "fixval/ens_data_fix.py"}
        for what, fake in (("this commit's digests differ", later_differs), ("no ens_data_fix.py", no_fix)):
            with self.subTest(what=what):
                calls.clear()
                with unittest.mock.patch.object(mt, "fixval_digests", fake):
                    self.refuses(self.raw, "wrapper digests are not")

    def test_the_seeds_table_must_be_the_ordered_roster(self):
        """read 2, finding 3: the committed seeds table's members are S1seed{s}_b{b}_j{100+b} in the release order"""
        t = seeds_table()
        t["members"][1], t["members"][2] = t["members"][2], t["members"][1]
        swapped = json.dumps(t).encode()
        real = mt.mpt.show

        def fake(repo, commit, path, binary=False):
            if path == FETCH:
                return self.raw if binary else self.raw.decode()
            if path == SEEDS_TABLE and commit == BASE:
                return swapped if binary else swapped.decode()
            return real(repo, commit, path, binary=binary)
        with unittest.mock.patch.object(mt.mpt, "show", fake):
            with self.assertRaises(mt.Refused) as cm:
                mt.build_seeds139(str(REPO), BASE, PROD, validation_fetch=FETCH)
        self.assertIn("80-member seeds table", str(cm.exception))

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


#: KI-117 (#2371, codex-writer 0005): the ONE commit that changed nd-unfolding/s5n_pseudo.py between the seeds'
#: producer and main (writer temp names only). A recorded fact, never a pin (DIR-RULING-R44-5F-1219-AMEND-SEEDS139).
KI117 = "5b7cf6b216b105f6cda0c32fa050bc5f0d05799f"


def tracked(commit, base):
    """the paths tracked at ``commit`` whose basename is ``base`` (fixval_core.fix_code_guard's lookup at a deploy)"""
    out = subprocess.run(["git", "-C", str(REPO), "ls-tree", "-r", "--name-only", commit], capture_output=True,
                         text=True, check=True).stdout.split()
    return [q for q in out if q.rsplit("/", 1)[-1] == base]


class FixFiles(unittest.TestCase):
    """seeds139's fix record is checked where its members execute it: ens_data_fix.py --reference-free hashes the
    record's declared files at the PRODUCER checkout (fix_code_guard(..., producer_repo, ...), ens_data_fix.py:338),
    never at the wrapper's M (DIR-RULING-R44-5F-1219-AMEND-SEEDS139: 47e312ba stays; r4.4.1's 5f hashes PROD)."""

    def setUp(self):
        need_history(self)
        self.raw = (PKG_DIR / "fix-files-ki113.json").read_bytes()
        self.files = json.loads(self.raw)["files"]

    def test_the_record_is_the_classs_pin(self):
        self.assertEqual((f"{REL}/fix-files-ki113.json", hashlib.sha256(self.raw).hexdigest()), ra.SA139_FIX)
        self.assertEqual(sorted(self.files), ["fd_xcov.py", "s5c_pseudo.py", "s5c_unfold.py", "s5n_pseudo.py"])

    def test_every_declared_file_is_tracked_once_at_the_producer_at_its_digest(self):
        for base, want in sorted(self.files.items()):
            with self.subTest(base=base):
                [path] = tracked(PROD, base)
                self.assertEqual(sha(show(path, PROD)), want)

    def test_the_wrappers_s5n_pseudo_differs_from_the_producers_only_by_ki117(self):
        full = subprocess.run(["git", "-C", str(REPO), "rev-parse", f"{KI117}^{{commit}}"], capture_output=True,
                              text=True, check=True).stdout.strip()
        log = subprocess.run(["git", "-C", str(REPO), "log", "--format=%H", f"{PROD}..{full}", "--",
                              "nd-unfolding/s5n_pseudo.py"], capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(log, [full])
        self.assertEqual(sha(show("nd-unfolding/s5n_pseudo.py", f"{full}^")), self.files["s5n_pseudo.py"])
        self.assertNotEqual(sha(show("nd-unfolding/s5n_pseudo.py", full)), self.files["s5n_pseudo.py"])
        for base in ("fd_xcov.py", "s5c_pseudo.py", "s5c_unfold.py"):
            with self.subTest(base=base):
                self.assertEqual(sha(show(f"nd-unfolding/{base}", full)), self.files[base])

    def test_each_member_runs_the_fix_head_against_the_producer_checkout(self):
        head = ra.fixval_free_head({"fix": {"path": ra.SA139_FIX[0], "sha256": ra.SA139_FIX[1]}})
        self.assertEqual(head[:6], [f"{{W}}/{ra.FIXVAL}", "--reference-free", "--fix-files",
                                    f"{{W}}/{ra.SA139_FIX[0]}", "--expect-fix-files-sha256", ra.SA139_FIX[1]])
        src = (REPO / "nd-unfolding/ensemble/fixval/ens_data_fix.py").read_text()
        self.assertEqual(src.count("fv.fix_code_guard([ref_path], self.a.producer_repo, self.fix)"), 1)
        self.assertIn("--producer-repo", ra.SD139_TABLE_STEP["cmd"])


class Landed(unittest.TestCase):
    """The COMMITTED table (2026-12-19): the generator at the table's own commit (main 744d1fd7 plus the committed
    seeds135 re-fetch) regenerates every file byte for byte, and its validation is that re-fetch at the director's
    STOP digest (DIR-GO-SEEDS135-REFETCH-20261219: the done marker must be ff39c276..., as 2d4070f8 lists it)."""

    def setUp(self):
        self.table = json.loads((PKG_DIR / "tables" / f"arrays-a-{CLS}.json").read_bytes())
        if not has_commit(self.table["commit"]):
            self.skipTest(f"{REPO} lacks the table's commit {self.table['commit']}")

    def test_the_validation_is_the_committed_refetch_of_the_seeds135_pw(self):
        [v] = self.table["validations"].values()
        self.assertEqual(v["fetch"], f"{mt.ENS}/arrays-a-run-20261211/fetch-20261219T185937Z/s.out")
        self.assertEqual(sha(show(v["fetch"], self.table["commit"])), v["fetch_sha256"])
        self.assertEqual(v["done"], "/pscratch/sd/j/josephrb/ensemble-arraysa-seeds-20261219T135543Z/main/task-0/"
                                    "S1seed45_b1_j101/ensemble_data.done")
        self.assertEqual(v["sha256"], "ff39c276239f6ed66a4961419186ae9a423562a8c0e5f147b884dc55ed863406")
        self.assertEqual(self.table["producer_commit"], PROD)
        self.assertEqual((self.table["fix"]["path"], self.table["fix"]["sha256"]), ra.SA139_FIX)

    def test_the_table_regenerates_byte_for_byte(self):
        [v] = self.table["validations"].values()
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "tables"
            r = subprocess.run([sys.executable, "-I", "-B", str(PKG_DIR / "make_arrays_a_tables.py"), "--class", CLS,
                                "--repo", str(REPO), "--commit", self.table["commit"], "--producer", PROD,
                                "--out", str(out), "--validation-fetch", v["fetch"]], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            made = sorted(q.relative_to(out).as_posix() for q in out.rglob("*") if q.is_file())
            self.assertEqual(made, sorted([f"arrays-a-{CLS}.json", "rosters/seeds-139.tsv",
                                           *(f"attempts-seeds139/{n}/argv.json" for n in NAMES)]))
            for rel in made:
                with self.subTest(rel=rel):
                    self.assertEqual((out / rel).read_bytes(), (PKG_DIR / "tables" / rel).read_bytes())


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
        self.blob = unittest.mock.patch.object(ra, "deploy_blob", repo_blob)      # the wrapper clone's history
        self.blob.start()
        self.addCleanup(self.blob.stop)

    def write_wrapper(self):
        for rel, text in self.files.items():
            (self.w / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.w / rel).write_text(text)
        (self.w / FETCH).parent.mkdir(parents=True, exist_ok=True)
        (self.w / FETCH).write_bytes(self.raw)
        for rel in (INPUTS139, mt.FIX_FILES, SEEDS_TABLE, f"{REL}/tables/SHA256SUMS", f"{REL}/plan.json"):
            (self.w / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.w / rel).write_bytes(show(rel))

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_class_spec_and_its_job_names(self):
        self.assertEqual(ra.CLASSES[CLS], {"n_members": 80, "writer": "s5p_numerics", "roster_class": "C_seed",
                                           "definition": "139", "job_tag": "s39", "validations": ("seeds",),
                                           "fixval_free": True})
        self.assertNotIn(CLS, ra.PENDING_TABLES)       # LANDED 2026-12-19 from the seeds135 re-fetch at 744d1fd7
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

        def argv_copy(t):                               # read 1 MAJOR 5: the table step's canonical file left behind
            m0 = t["members"][0]
            src = f"{mt.ATT_SD139}/{m0['name']}/argv.json"
            dst = f"{mt.ATT_SD139}/copy/argv.json"
            (self.w / dst).parent.mkdir(parents=True, exist_ok=True)
            (self.w / dst).write_bytes((self.w / src).read_bytes())
            m0["cmd"][m0["cmd"].index(f"{{W}}/{src}")] = f"{{W}}/{dst}"
            m0["inputs_sha256"][dst] = m0["inputs_sha256"].pop(src)

        def producer_other(t):
            t["producer_commit"] = "e" * 40
            for m in ms(t):
                m["producer_commit"] = "e" * 40

        def dtype64(t):
            m0 = t["members"][0]
            m0["cmd"][m0["cmd"].index("--dtype") + 1] = "float64"

        def gate_fails(t):                              # the fetch re-made without repeat task 4, committed in its place
            raw = fetched(records(elements={k: v for k, v in element_recs().items()
                                            if k != "repeat/task-4/arrays-run.json"}))
            (self.w / FETCH).write_bytes(raw)
            t["validations"]["seeds"]["fetch_sha256"] = sha(raw)

        def no_make_table(t):
            t["table"]["cmd"] = [x for x in t["table"]["cmd"] if x != "--make-table"]

        def pair_other(t):                              # member 0 runs pair 2:102 (its template unchanged)
            self.repin(t, lambda n, a: [("--pairs=2:102" if x == "--pairs=1:101" else x) for x in a])

        def seed48_template(t):                         # read 1 MINOR 8: a valid template, but another seed's
            other = json.loads((self.w / f"{mt.ATT_SD139}/S1seed48_b1_j101/argv.json").read_text())
            self.repin(t, lambda n, a: [("--pairs=1:101" if x.startswith("--pairs=") else x) for x in other]
                       if n == VAL else a)

        def template_other(t):                          # every member's argv one token longer
            self.repin(t, lambda n, a: [*a, "--verbose"])

        def deploy_other(t):                            # read 2, finding 1: a coherent fetch on an earlier deploy
            raw = fetched(on_deploy(OLD_DEPLOY))
            (self.w / FETCH).write_bytes(raw)
            t["validations"]["seeds"]["fetch_sha256"] = sha(raw)

        def seeds_order(t):                             # read 2, finding 3: the committed seeds table reordered
            s = json.loads(show(SEEDS_TABLE))
            s["members"][1], s["members"][2] = s["members"][2], s["members"][1]
            raw = json.dumps(s).encode()
            (self.w / SEEDS_TABLE).write_bytes(raw)
            sums = self.w / f"{REL}/tables/SHA256SUMS"
            sums.write_text(sums.read_text().replace(sha(show(SEEDS_TABLE)), sha(raw)))

        def plan_dupkey(t):                             # read 2, finding 7: the plan with a repeated key
            raw = show(f"{REL}/plan.json")
            (self.w / f"{REL}/plan.json").write_bytes(raw.replace(b"{", b'{"classes": {}, ', 1))

        cases = {
            "a coherent fetch whose records name an earlier deploy": (deploy_other, "the seeds135 deploy"),
            "the committed seeds table reordered": (seeds_order, "committed seeds table's members are not"),
            "the plan with a repeated key": (plan_dupkey, "repeated JSON key"),
            "the code set short of the stage-1 pin": (code_short, "code set is not the seeds table's"),
            "the validation a setA PW's": (validation_to(
                f"/pscratch/sd/j/josephrb/ensemble-arraysa-setA-20261218T000000Z/main/task-0/{VAL}/ensemble_data.done"),
                "not a seeds production PW's main task-0"),
            "the validation another member": (validation_to(f"{PWABS}/main/task-1/S1seed48_b1_j101/ensemble_data.done"),
                                              "not a seeds production PW's main task-0"),
            "the validation another member of task 0": (validation_to(f"{PWABS}/main/task-0/S1seed45_b2_j102/ensemble_data.done"),
                                                        "not a seeds production PW's main task-0"),
            "member 0 on seed 48's template with its own pair (repinned)": (seed48_template, "frozen template"),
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
            "another writer in every cmd": (writer_other, "is not the class's exact command"),
            "member 0's argv a byte-identical copy elsewhere (repinned)": (argv_copy, "is not the class's exact command"),
            "member 0 at --dtype float64": (dtype64, "is not the class's exact command"),
            "the table and every member at another producer": (producer_other, "producer is not the seeds table's"),
            "a fetch whose class gate fails (repeat 4 missing), the cited marker unchanged": (
                gate_fails, "the seeds135 class gate"),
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
