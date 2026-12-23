#!/usr/bin/env python3
"""Tests of class setA139, set A's DEF 139 production (DIR-RULING-SETA139-SCOPE-20261215 (a); local, no NERSC).
Run: python3 -B tests/test_setA139.py

The class's table is COMMITTED (2026-12-22, from the setA fix validation's production fetch; class Landed regenerates
it). Every other test here builds the table from a SYNTHETIC setA production PW, put through the REAL
fetch_arrays_a.sh (read 1 of #2202, BLOCKER: the fixture is in the fetch's real format, not one the test invents), and
the fetch's output is injected where the generator reads the committed fetch (``mpt.show`` for that one path). Only
the fetch's ``PW=`` line is moved from the temporary scratch root to /pscratch/sd/j/josephrb, where the PW will live.
Every other input is the REAL repository's history (ARRAYSA_TABLES_REPO, else this checkout's top level) at BASE, as
test_universes139.py reads it. Expected values are computed here from committed records, independently of the code
under test:

* Members: the 50 C_stat set A rows of the frozen release manifest, data_b{b}_j{100+b}, each from s2-num-tasks line
  6 + (b - 1) // 5, its argv the line's with --pairs cut to b:100+b and every input re-pointed to the ONE v2 npz and the
  ONE designated dump, pinned at inputs-139.json's entries (looked up here by name).
* Roster: one ensemble-roster/1 row per member, (139, C_stat set A, s5p_numerics, name, sha256 of its argv.json).
* Cmd: ens_data_fix.py --reference-free on fix-files-ki113.json at its sha256, then ensemble_data at DEF 139,
  reference-free on inputs-139, the roster and the validation's done marker at its digest; code_sha256 is the
  validation's executed set: the committed setA table's code set plus the stage-1 inspect pin (ensemble_data.py:545-546).
* Validation: the PW, task 0's main and repeat records, the done chain and each run.json field the wrapper's
  validation_code and ens_data_fix's swap 6 read; one wrong field refuses.
* Driver: check_table passes the built table and refuses each class-defining value replaced.
"""
import copy
import hashlib
import io
import json
import os
import re
import shutil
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
import test_arrays_a_scripts as tas  # noqa: E402  (the Fetch tests' find/stat shims)

CLS = "setA139"
P2 = "1a08792570e688c0ff428a5d0c57848559b49531"            # P'' (PTAG producer-abdc88c5-ki113)
BASE = "106687a61144ac7f0d430f88d4745fda12db5364"          # #2190's head: inputs-139, fix record, task lines, roster
_ENV = os.environ.get("ARRAYSA_TABLES_REPO")
REPO = Path(_ENV) if _ENV else Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=PKG_DIR,
                                                   capture_output=True, text=True).stdout.strip() or ".")
REL = PKG_DIR.relative_to(PKG_DIR.parents[6]).as_posix()
FETCH = f"{mt.ENS}/arrays-a-run-20261215/fetch-20261215T000000Z/s.out"     # a SYNTHETIC fetch at a production fetch path
PWNAME = "ensemble-arraysa-setA-20261215T000000Z"
PWABS = f"/pscratch/sd/j/josephrb/{PWNAME}"
VAL_DIR = f"{PWABS}/main/task-0/data_b1_j101"
SETA_TABLE = f"{REL}/tables/arrays-a-setA.json"
STAGE1 = "nd-unfolding/s5p_stage1_inspect.py"
NUM_TASKS = "docs/orchestration/state/s5p/s2-num-tasks.tsv"
INPUTS139 = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-139-20261211/inputs-139.json"
RELEASE = "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207/RELEASE-MANIFEST.tsv"


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def has_commit(c):
    return subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", f"{c}^{{commit}}"],
                          capture_output=True).returncode == 0


MISSING = [c for c in (BASE, P2) if not has_commit(c)]


def need_history(case):
    if MISSING and _ENV:
        case.fail(f"ARRAYSA_TABLES_REPO={_ENV} lacks {MISSING}")
    if MISSING:
        case.skipTest(f"{REPO} lacks {MISSING}")


def show(path, commit=BASE):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{commit}:{path}"], capture_output=True, check=True).stdout


def fix_doc():
    raw = show(mt.FIX_FILES)
    return json.loads(raw), sha(raw)


def seta_member():
    return json.loads(show(SETA_TABLE))["members"][0]


def digests():
    """ens_data_fix's wrapper_code_digests at BASE, computed here from the committed files."""
    out = {Path(p).name: sha(show(p)) for p in ("nd-unfolding/ensemble/ensemble_data.py",
                                                "nd-unfolding/ensemble/ensemble_common.py")}
    names = subprocess.run(["git", "-C", str(REPO), "ls-tree", "--name-only", BASE, "nd-unfolding/ensemble/fixval/"],
                           capture_output=True, text=True, check=True).stdout.split()
    out.update({f"fixval/{Path(p).name}": sha(show(p)) for p in names
                if p.endswith(".py") and not Path(p).name.startswith("test_")})
    return out


def executed_want():
    """The committed setA table's code set plus the stage-1 pin at P''."""
    return dict(sorted({**seta_member()["code_sha256"], STAGE1: sha(show(STAGE1, P2))}.items()))


BITWISE = "product/ensemble-columns/data_b1_j101.w.npz"     # one C-REPEAT bitwise product (run_pilot.c_repeat)
BW = "c" * 64
KIN = f"{PWABS}/first/table/of_inputs_5d.table.npz"          # the first step's kinematics table (setA's table path)
KIN_SHA = "d" * 64                                            # its sha256, in the records and run.json (KI 155)
PRODUCT = "product/data_b1_j101.npz"                         # the four files a PASS writes (member_chain; KI 155)
UNION = "product/ensemble-union/data_b1_j101.union.npz"
JOBS = {"main": "102", "repeat": "103"}                      # the main and repeat Slurm jobs
NODES = ("nid001", "nid002")
DEPLOY = "d" * 40                                            # a deploy commit that is not the build's (review D6)


def argv_rel():
    return [k for k in seta_member()["inputs_sha256"] if k.endswith("/attempts-setA/data_b1_j101/argv.json")][0]


def run_doc(**over):
    """A setA fix validation run.json, its fields as ensemble_data.reference_run / ens_data_fix write them; ``over``
    replaces top-level fields, ``bind`` C-BIND fields."""
    fix, fsha = fix_doc()
    m = seta_member()
    prod = f"{PWABS}/deploy/producer-{P2}"
    argv_sha = m["inputs_sha256"][argv_rel()]
    meta = json.loads(str(np.load(io.BytesIO(show(m["reference"])), allow_pickle=False)["meta"]))
    bind = {"pass": True, "kind": "fix-validation",
            "fix": {"path": f"{PWABS}/deploy/wrapper/{mt.FIX_FILES}", "sha256": fsha, "pr": fix["pr"],
                    "head": fix["head"], "files": fix["files"]},
            "completeness_check": {"argv_sha256": argv_sha}}
    bind.update(over.pop("bind", {}))
    run = {"verdict": "PASS", "mode": "reproduction", "definition": "135", "writer": "s5p_numerics",
           "reference": f"{PWABS}/deploy/wrapper/{m['reference']}", "reference_sha256": m["reference_sha256"],
           "reference_code_sha256": meta["code_sha256"], "node": NODES[0], "table": KIN,
           "data_classes": ["C_stat set A"], "task_argv": json.loads(show(argv_rel())), "task_argv_sha256": argv_sha,
           "controls": {"C-BIND": bind, "C-PINS": {"pass": True}, "C-REHASH": {"pass": True}},
           "wrapper_code_sha256": digests(), "stem": "data_b1_j101", "slurm_job": JOBS["main"],
           "table_sha256": KIN_SHA,
           "code": {f"{prod}/{k}": v for k, v in executed_want().items()}}
    run.update(over)
    return run


def task_recs():
    """task 0's main and repeat arrays-run.json, as run_arrays_a writes them (the committed universes fetch's shapes)."""
    table = show(SETA_TABLE)
    rec = {"schema": "ensemble-arrays-a-run/1", "class": "setA", "task": 0,
           "table": {"path": f"{PWABS}/tables/arrays-a-setA.json", "sha256": sha(table)}, "producer_commit": P2,
           "deploy_commit": BASE,
           "plan": {"path": f"{PWABS}/deploy/wrapper/{mt.HERE}/plan.json", "sha256": sha(show(f"{mt.HERE}/plan.json"))},
           "preflight": {"job": "100", "pass": True}, "kinematics_table": {"path": KIN, "sha256": KIN_SHA},
           "pass_all": True}
    row = {"rc": 0, "verdict": "PASS", "checks": {"pass": True}}
    main = {**rec, "pass": "main", "node": "nid000", "members": ["data_b1_j101"], "slurm_job": JOBS["main"],
            "attempts": {"data_b1_j101": {**row, "node": NODES[0]}}}
    rep = {**rec, "pass": "repeat", "node": "nid009", "members": ["data_b1_j101"], "slurm_job": JOBS["repeat"],
           "attempts": {"data_b1_j101": {**row, "node": NODES[1]}},
           "c_repeat": {"pass": True, "attempts": {"data_b1_j101": {"pass": True, "nodes": list(NODES),
                                                                    "bitwise": {BITWISE: [BW, BW], UNION: ["b" * 64] * 2},
                                                                    "products": {PRODUCT: {"pass": True}}}}}}
    return main, rep


def records(run=None, done=None, sums=None, main=None, repeat=None):
    """The PW's files {PW-relative path: bytes}; each argument replaces its record (a dict is JSON-dumped)."""
    table = show(SETA_TABLE)
    run_b = run if isinstance(run, bytes) else json.dumps(run if run is not None else run_doc(), indent=1,
                                                          sort_keys=True).encode() + b"\n"
    listed = {BITWISE: BW, PRODUCT: "a" * 64, UNION: "b" * 64, "run.json": sha(run_b)}
    sums_b = sums if sums is not None else "".join(f"{v}  {k}\n" for k, v in sorted(listed.items())).encode()
    done_d = done if done is not None else {"schema": "ensemble-data/1", "verdict": "PASS", "products": listed,
                                            "sha256sums": "SHA256SUMS", "sha256sums_sha256": sha(sums_b)}
    m0, r0 = task_recs()
    dump = lambda d: d if isinstance(d, bytes) else json.dumps(d, indent=1, sort_keys=True).encode() + b"\n"  # noqa: E731
    return {"tables/arrays-a-setA.json": table, "main/task-0/arrays-run.json": dump(main if main is not None else m0),
            "repeat/task-0/arrays-run.json": dump(repeat if repeat is not None else r0),
            "main/task-0/data_b1_j101/run.json": run_b,
            "main/task-0/data_b1_j101/SHA256SUMS": sums_b, "main/task-0/data_b1_j101/ensemble_data.done": dump(done_d),
            "logs/ensarra_main_set_1_0.out": b"wave 1: data_b1_j101=rc0\n"}


def fetched(files=None, pwname=PWNAME):
    """The REAL fetch_arrays_a.sh run on a PW holding ``files``; its PW= line moved to /pscratch/sd/j/josephrb."""
    files = records() if files is None else files
    d = Path(tempfile.mkdtemp(prefix="sa139-fetch-")).resolve()
    try:
        src = (PKG_DIR / "fetch_arrays_a.sh").read_text()
        for old, new in (("PS=/pscratch/sd/j/josephrb\n", f"PS={d}/ps\n"),
                         ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={sys.executable}")):
            assert src.count(old) == 1, old
            src = src.replace(old, new)
        (d / "fetch.sh").write_text(src)
        (d / "find.py").write_text(tas.FIND_SHIM)
        tas.fake_bin(d, "find", f'exec {sys.executable} {d}/find.py "$@"')
        tas.fake_bin(d, "stat", '/usr/bin/stat --version >/dev/null 2>&1 && exec /usr/bin/stat "$@"\n'
                                '[ "$1" = -c ] && [ "$2" = %s ] && exec /usr/bin/stat -f %z "$3"\n'
                                '[ "$1" = -c ] && [ "$2" = %h ] && exec /usr/bin/stat -f %l "$3"; exit 1')
        tas.fake_bin(d, "sacct", 'echo "sacct $*"')
        tas.fake_bin(d, "hostname", "echo login01")
        pw = d / "ps" / pwname
        for rel, b in files.items():
            (pw / rel).parent.mkdir(parents=True, exist_ok=True)
            (pw / rel).write_bytes(b)
        (pw / "main.jobid").write_text("102\n")
        r = subprocess.run(["bash", str(d / "fetch.sh"), "fetch", pwname], capture_output=True,
                           env=dict(os.environ, PATH=f"{d}/bin:/usr/bin:/bin:/sbin"), timeout=60, stdin=subprocess.DEVNULL)
        assert r.returncode == 0, r.stdout[-800:] + r.stderr
        out = r.stdout
        line = f" PW={d}/ps/{pwname}\n".encode()
        assert out.count(line) == 1
        return out.replace(line, f" PW=/pscratch/sd/j/josephrb/{pwname}\n".encode())
    finally:
        shutil.rmtree(d)


def build(raw=None):
    real = mt.mpt.show
    raw = fetched() if raw is None else raw

    def fake(repo, commit, path, binary=False):
        if path == FETCH:
            return raw if binary else raw.decode()
        return real(repo, commit, path, binary=binary)
    with unittest.mock.patch.object(mt.mpt, "show", fake):
        return mt.build_setA139(str(REPO), BASE, P2, validation_fetch=FETCH)


class Builder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not MISSING:
            cls.raw = fetched()
            cls.table, cls.files = build(cls.raw)

    def setUp(self):
        need_history(self)

    def test_the_members_are_the_50_set_A_rows_from_their_task_lines(self):
        release = sorted(l.split("\t")[4] for l in show(RELEASE).decode().splitlines()[1:]
                         if l.split("\t")[0] == "C_stat set A" and l.split("\t")[3] == "fine-grid unfold")
        names = [m["name"] for m in self.table["members"]]
        self.assertEqual(names, [f"data_b{b}_j{100 + b}" for b in range(1, 51)])
        self.assertEqual(sorted(f"{n}.npz" for n in names), release)
        self.assertNotIn("data_b-_j-", names)                       # the central is a separate item
        entries = {e["name"]: e["sha256"] for e in json.loads(show(INPUTS139))["inputs"]}
        lines = show(NUM_TASKS).decode().splitlines()
        for b, m in enumerate(self.table["members"], start=1):
            with self.subTest(member=m["name"]):
                line = lines[6 + (b - 1) // 5 - 1].split("\t")
                self.assertIn(f"{b}:{100 + b}", [t for t in line if t.startswith("--pairs=")][0][8:].split(","))
                argv = m["producer_argv"]
                self.assertEqual(argv[argv.index("--npz") + 1],
                                 "/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz")
                self.assertEqual(argv[argv.index("--bkg") + 1],
                                 "/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz")
                self.assertEqual([t for t in argv if t.startswith("--pairs=")], [f"--pairs={b}:{100 + b}"])
                self.assertEqual(argv[argv.index("--construction") + 1], "data")
                self.assertEqual(m["reads"], {argv[argv.index("--npz") + 1]: argv[argv.index("--expect-npz-sha256") + 1],
                                              argv[argv.index("--bkg") + 1]: argv[argv.index("--expect-bkg-sha256") + 1]})
                self.assertEqual(argv[argv.index("--expect-npz-sha256") + 1],
                                 entries["eav139-b1-run2/out/of_inputs_5d_v2.npz"])
                self.assertEqual(argv[argv.index("--expect-bkg-sha256") + 1],               # D:163's designated dump
                                 entries["eav139-u1a/lane4/out/bkg/bkg_dump.npz"])
                self.assertEqual(m["validation"], "setA")
                self.assertEqual(m["task_line"], f"{NUM_TASKS}:{6 + (b - 1) // 5}")

    def test_the_roster_is_one_row_per_member_at_its_argv_digest(self):
        want = "# ensemble-roster/1\ndefinition\tclass\twriter\tstem\ttask_argv_sha256\n" + "".join(
            f"139\tC_stat set A\ts5p_numerics\t{m['name']}\t{sha(self.files[mt.ATT_SA139 + '/' + m['name'] + '/argv.json'])}\n"
            for m in self.table["members"])
        self.assertEqual(self.files[mt.ROSTER_SA139], want)
        self.assertEqual(self.table["roster"], {"path": mt.ROSTER_SA139, "sha256": sha(want)})

    def test_the_fetch_dumps_the_member_records_only_for_a_setA_production_pw(self):
        for p in ("main/task-0/data_b1_j101/ensemble_data.done", "main/task-0/data_b1_j101/SHA256SUMS",
                  "main/task-0/data_b1_j101/run.json", "main/task-0/arrays-run.json", "repeat/task-0/arrays-run.json"):
            self.assertIn(f"\n== FILE {p} sha256=".encode(), self.raw)
        # a seeds production PW dumps them too (seeds139's package, DIR-RULING-SEEDS135-FETCH-B-1218); a seeds139 or
        # a setA139 production PW does not
        self.assertIn(b"== FILE main/task-0/data_b1_j101/run.json", fetched(pwname="ensemble-arraysa-seeds-20261215T000000Z"))
        for name in ("ensemble-arraysa-seeds139-20261215T000000Z", "ensemble-arraysa-setA139-20261215T000000Z"):
            other = fetched(pwname=name)
            self.assertNotIn(b"== FILE main/task-0/data_b1_j101/run.json", other)
            self.assertIn(b"== FILE main/task-0/arrays-run.json", other)

    def test_each_cmd_runs_the_fix_reference_free_head_then_def_139(self):
        fix_raw = show(mt.FIX_FILES)
        done = records()["main/task-0/data_b1_j101/ensemble_data.done"]
        for m in self.table["members"]:
            with self.subTest(member=m["name"]):
                cmd = m["cmd"]
                head = [f"{{W}}/{mt.FIXVAL}", "--reference-free", "--fix-files", f"{{W}}/{mt.FIX_FILES}",
                        "--expect-fix-files-sha256", sha(fix_raw), "--"]
                self.assertEqual(cmd[:7], head)
                tail = cmd[7:]
                self.assertEqual(tail[:2], ["--writer", "s5p_numerics"])     # ensemble_data's argv, no wrapper path
                self.assertNotIn("--", tail)
                self.assertEqual(tail.count("--reference-free"), 1)
                self.assertEqual(tail[tail.index("--definition") + 1], "139")
                self.assertEqual(tail[tail.index("--validation") + 1], f"{VAL_DIR}/ensemble_data.done")
                self.assertEqual(tail[tail.index("--expect-validation-sha256") + 1], sha(done))
                self.assertEqual(tail[tail.index("--roster") + 1], f"{{W}}/{mt.ROSTER_SA139}")
                self.assertEqual(tail[tail.index("--input-manifest") + 1], f"{{W}}/{INPUTS139}")
                self.assertNotIn("--reference", tail)
                self.assertEqual(m["inputs_sha256"][mt.FIX_FILES], sha(fix_raw))
                self.assertEqual(m["code_sha256"], self.table["validations"]["setA"]["executed"])
                self.assertEqual(ra.cmd_roots(cmd), list(mt.SA139_INPUT_ROOTS))

    def test_the_executed_set_is_the_setA_tables_plus_the_stage1_pin(self):
        ex = self.table["validations"]["setA"]["executed"]
        self.assertEqual(ex, executed_want())
        self.assertEqual(len(ex), 11)
        self.assertEqual(ex[STAGE1], "26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71")  # evw.ess.CODE_SHA
        for path, digest in ex.items():
            self.assertEqual(sha(show(path, P2)), digest)

    def refuses(self, raw, why):
        """build refuses ``raw`` FOR ``why`` (a fragment of the refusal: each case fails on its own check)."""
        with self.assertRaises(mt.Refused) as cm:
            build(raw)
        self.assertIn(why, str(cm.exception))

    def test_each_wrong_run_field_refuses(self):
        good = run_doc()
        code = good["code"]
        prod = f"{PWABS}/deploy/producer-{P2}/"
        F = lambda k: f"'{k}'"                                                    # noqa: E731  (the failed-check list)
        CODE = "executed set is not swap 6's M' code pins"
        REF = "reference_code_sha256 is not its committed reference's"
        run_b = records()["main/task-0/data_b1_j101/run.json"]
        cases = {
            "verdict": (run_doc(verdict="FAIL"), F("verdict")), "mode": (run_doc(mode="reference-free"), F("mode")),
            "definition": (run_doc(definition="139"), F("definition")),
            "writer": (run_doc(writer="s5p_universe"), F("writer")),
            "class": (run_doc(data_classes=["C_seed"]), F("class")),
            "class list": (run_doc(data_classes=["C_stat set A", "C_seed"]), F("class")),
            "C-BIND": (run_doc(bind={"pass": False}), F("controls")),
            "kind": (run_doc(bind={"kind": "c-bind"}), F("C-BIND")),
            "fix digest": (run_doc(bind={"fix": {**good["controls"]["C-BIND"]["fix"], "sha256": "0" * 64}}), F("C-BIND")),
            "fix files": (run_doc(bind={"fix": {**good["controls"]["C-BIND"]["fix"], "files": {}}}), F("fix")),
            "argv snapshot another": (run_doc(bind={"completeness_check": {"argv_sha256": "b" * 64}}), F("argv")),
            "argv both another (self-consistent)": (run_doc(bind={"completeness_check": {"argv_sha256": "b" * 64}},
                                                            task_argv_sha256="b" * 64), F("argv")),
            "no argv snapshot": (run_doc(bind={"completeness_check": {}}, task_argv_sha256=None), F("argv")),
            "no task argv digest (the snapshot kept)": (run_doc(task_argv_sha256=None), F("argv")),
            "another stem": (run_doc(stem="data_b2_j102"), F("stem")),
            "a failed C-PINS": (run_doc(controls={**good["controls"], "C-PINS": {"pass": False}}), F("controls")),
            "no C-REHASH": (run_doc(controls={k: v for k, v in good["controls"].items() if k != "C-REHASH"}),
                            F("controls")),
            "a failed control outside the three": (run_doc(controls={**good["controls"], "C-X": {"pass": False}}),
                                                   F("controls")),
            "another Slurm job": (run_doc(slurm_job="999"), F("job")),
            "the kinematics table at another digest": (run_doc(table_sha256="0" * 64), F("table")),
            "no kinematics table digest": (run_doc(table_sha256=None), F("table")),
            "task argv not the committed argv (digests claimed)": (run_doc(task_argv=[*good["task_argv"], "--iters=1"]),
                                                                   F("task argv")),
            "wrapper": (run_doc(wrapper_code_sha256={**digests(), "ensemble_data.py": "0" * 64}), F("wrapper")),
            "no fixval wrapper": (run_doc(wrapper_code_sha256={k: v for k, v in digests().items()
                                                               if not k.startswith("fixval/")}), F("wrapper")),
            "another reference": (run_doc(reference=f"{PWABS}/deploy/wrapper/x/data_b2_j102.npz"), F("reference")),
            "the reference under another PW": (run_doc(reference=good["reference"].replace("20261215T000000Z",
                                                                                           "20261214T000000Z")),
                                               F("reference")),
            "the reference at another digest": (run_doc(reference_sha256="0" * 64), F("reference")),
            "another node": (run_doc(node="nid077"), F("node")),
            "another kinematics table": (run_doc(table=KIN.replace("/first/", "/main/")), F("table")),
            "an executed digest not M''s": (run_doc(code={**code, next(iter(code)): "0" * 64}), CODE),
            "no executed set": (run_doc(code={}), CODE),
            "no stage-1 pin": (run_doc(code={k: v for k, v in code.items() if not k.endswith(STAGE1)}), CODE),
            "an executed subset": (run_doc(code={k: v for k, v in code.items() if not k.endswith("xsec_nd.py")}), CODE),
            "an extra executed file at P''": (run_doc(code={**code, f"{prod}nd-unfolding/uq_math.py":
                                                            sha(show("nd-unfolding/uq_math.py", P2))}), CODE),
            "the code under another PW's producer": (run_doc(code={k.replace("20261215T000000Z", "20261214T000000Z"): v
                                                                   for k, v in code.items()}), CODE),
            "no reference code set": (run_doc(reference_code_sha256={}), REF),
            "an extra reference module with a hyphen (review D5)": (run_doc(reference_code_sha256={
                **good["reference_code_sha256"], "extra-module.py": "0" * 64}), REF),
            "an altered reference code digest": (run_doc(reference_code_sha256={**good["reference_code_sha256"],
                                                                                "s5p_numerics.py": "0" * 64}), REF),
            "reference code under paths only": (run_doc(reference_code_sha256={"nd-unfolding/s5p_numerics.py": "0" * 64}),
                                                REF),
            "a repeated JSON key in a writer-shaped run.json": (b'{\n "verdict": "PASS",' + run_b[1:], "a repeated JSON key"),
            "NaN in a writer-shaped run.json": (b'{\n "peak_rss_kib": NaN,' + run_b[1:], "the JSON constant NaN"),
        }
        for what, (run, why) in cases.items():
            with self.subTest(what=what):
                self.refuses(fetched(records(run=run)), why)

    def test_the_chain_records_and_pw_refuse(self):
        good = records()
        run_b = good["main/task-0/data_b1_j101/run.json"]
        sums_b = good["main/task-0/data_b1_j101/SHA256SUMS"]
        done = json.loads(good["main/task-0/data_b1_j101/ensemble_data.done"])
        main, rep = task_recs()
        att, ratt = main["attempts"]["data_b1_j101"], rep["attempts"]["data_b1_j101"]
        crep = rep["c_repeat"]["attempts"]["data_b1_j101"]
        drop = lambda rel: {k: v for k, v in records().items() if k != rel}  # noqa: E731
        both = lambda **kv: dict(main={**main, **kv}, repeat={**rep, **kv})  # noqa: E731
        crepeat = lambda **kv: records(repeat={**rep, "c_repeat": {"pass": True, "attempts": {  # noqa: E731
            "data_b1_j101": {**crep, **kv}}}})
        DONE, TASK, BITW = ("the done chain does not hold", "is not a PASS of the committed setA table",
                            "does not list the bitwise digests")
        three = {k: v for k, v in done["products"].items() if k != UNION}       # KI 155: no union file, self-consistent
        sums3 = "".join(f"{v}  {k}\n" for k, v in sorted(three.items())).encode()
        cases = {
            "done not PASS": (records(done={**done, "verdict": "FAIL"}), DONE),
            "done schema": (records(done={**done, "schema": "x"}), DONE),
            "done names another run.json": (records(done={**done, "products": {**done["products"], "run.json": "0" * 64}}),
                                            DONE),
            "SHA256SUMS not at the marker's digest": (records(done={**done, "sha256sums_sha256": "0" * 64}), DONE),
            "SHA256SUMS lists another product set (at the marker's digest)": (
                records(sums=sums_b + f"{'0' * 64}  zz.npz\n".encode()), DONE),
            "SHA256SUMS malformed": (records(sums=f"{sha(run_b)} run.json\n".encode()), "is malformed or repeated"),
            "a self-consistent chain without the union file": (
                records(sums=sums3, done={**done, "products": three, "sha256sums_sha256": sha(sums3)}),
                "SHA256SUMS is not exactly"),
            "records naming no Slurm job": (records(**both(slurm_job=None)), TASK),
            "another sums file name": (records(done={**done, "sha256sums": "SUMS2"}), DONE),
            "run.json not the bytes its SHA256SUMS and marker name": (records(run=run_b + b" \n", sums=sums_b, done=done),
                                                                      DONE),
            "no run.json": (drop("main/task-0/data_b1_j101/run.json"), "dumps no main/task-0/data_b1_j101/run.json"),
            "no SHA256SUMS": (drop("main/task-0/data_b1_j101/SHA256SUMS"), "dumps no main/task-0/data_b1_j101/SHA256SUMS"),
            "no done marker": (drop("main/task-0/data_b1_j101/ensemble_data.done"), "dumps no main/task-0/data_b1_j101/ensemble_data.done"),
            "no repeat record": (drop("repeat/task-0/arrays-run.json"), "the task records are"),
            "main not pass_all": (records(main={**main, "pass_all": False}), TASK),
            "main another table digest": (records(main={**main, "table": {**main["table"], "sha256": "0" * 64}}), TASK),
            "main another table path": (records(main={**main, "table": {**main["table"], "path": "/pscratch/x/t.json"}}), TASK),
            "main another producer": (records(main={**main, "producer_commit": "e" * 40}), TASK),
            "main another class": (records(main={**main, "class": "seeds"}), TASK),
            "no plan in either record": (records(**both(plan=None)), TASK),
            "both on another plan digest": (records(**both(plan={**main["plan"], "sha256": "0" * 64})), TASK),
            "both on a plan under another PW": (records(**both(plan={**main["plan"], "path": main["plan"]["path"].replace(
                "20261215T000000Z", "20261214T000000Z")})), TASK),
            "repeat another deploy commit": (records(repeat={**rep, "deploy_commit": P2}), TASK),
            "no deploy commit": (records(**both(deploy_commit=None)), "names no deploy commit"),
            "a deploy commit not in the repository": (records(**both(deploy_commit="f" * 40)), "not readable at the deploy commit"),
            "repeat another preflight": (records(repeat={**rep, "preflight": {"job": "101", "pass": True}}), TASK),
            "both preflight not PASS": (records(**both(preflight={"job": "100", "pass": False})), TASK),
            "repeat another kinematics table": (records(repeat={**rep, "kinematics_table": {"path": KIN, "sha256": "e" * 64}}),
                                                TASK),
            "both on a kinematics table elsewhere": (records(**both(kinematics_table={"path": KIN + "x", "sha256": "d" * 64})),
                                                     TASK),
            "main attempt rc 1": (records(main={**main, "attempts": {"data_b1_j101": {**att, "rc": 1}}}), "main attempt is not"),
            "main attempt checks fail": (records(main={**main, "attempts": {"data_b1_j101": {**att, "checks": {"pass": False}}}}),
                                         "main attempt is not"),
            "main a second attempt": (records(main={**main, "attempts": {"data_b1_j101": att, "data_b2_j102": att}}),
                                      "main attempt is not"),
            "repeat no attempt row": (records(repeat={**rep, "attempts": {}}), "repeat attempt is not"),
            "repeat attempt rc 1": (records(repeat={**rep, "attempts": {"data_b1_j101": {**ratt, "rc": 1}}}),
                                    "repeat attempt is not"),
            "repeat attempt unnamed node": (records(repeat={**rep, "attempts": {"data_b1_j101": {**ratt, "node": None}}}),
                                            "repeat attempt is not"),
            "repeat C-REPEAT fail": (records(repeat={**rep, "c_repeat": {**rep["c_repeat"], "pass": False}}), "C-REPEAT PASS"),
            "C-REPEAT's member row not PASS (the top-level pass kept)": (records(repeat={**rep, "c_repeat": {
                "pass": True, "attempts": {"data_b1_j101": {**crep, "pass": False}}}}), "C-REPEAT PASS"),
            "C-REPEAT of other nodes": (records(repeat={**rep, "c_repeat": {"pass": True, "attempts": {"data_b1_j101": {
                **crep, "nodes": ["nid005", NODES[1]]}}}}), "C-REPEAT PASS"),
            "both attempts on one node": (records(main={**main, "attempts": {"data_b1_j101": {**att, "node": NODES[1]}}},
                                                  repeat={**rep, "c_repeat": {"pass": True, "attempts": {"data_b1_j101": {
                                                      **crep, "nodes": [NODES[1], NODES[1]]}}}}),
                                          "C-REPEAT PASS"),
            "C-REPEAT compared no bitwise product": (records(repeat={**rep, "c_repeat": {"pass": True, "attempts": {
                "data_b1_j101": {**crep, "bitwise": {}}}}}), BITW),
            "C-REPEAT's bitwise digest not the member's": (records(repeat={**rep, "c_repeat": {"pass": True, "attempts": {
                "data_b1_j101": {**crep, "bitwise": {**crep["bitwise"], BITWISE: ["e" * 64, "e" * 64]}}}}}), BITW),
            # the outside review of #2521: D1 (each alone keeps every other digest true), D3, D4, D8
            "C-REPEAT compared an unlisted file with no digests (D1)": (crepeat(bitwise={
                **crep["bitwise"], "unlisted.npz": [None, None]}), BITW),
            "C-REPEAT compared run.json alone (D1)": (crepeat(bitwise={"run.json": [sha(run_b)] * 2}), BITW),
            "C-REPEAT compared no union file (D1)": (crepeat(bitwise={BITWISE: [BW, BW]}), BITW),
            "C-REPEAT compared no column file (D1)": (crepeat(bitwise={UNION: ["b" * 64] * 2}), BITW),
            "C-REPEAT's two digests differ (D1)": (crepeat(bitwise={**crep["bitwise"], BITWISE: [BW, "e" * 64]}), BITW),
            "C-REPEAT compared no product (D1)": (crepeat(products={}), "no PASS comparison of exactly the product"),
            "C-REPEAT's product comparison failed (D1)": (crepeat(products={PRODUCT: {"pass": False}}),
                                                          "no PASS comparison of exactly the product"),
            "C-REPEAT compared a second product (D1)": (crepeat(products={PRODUCT: {"pass": True}, "x.npz": {"pass": True}}),
                                                        "no PASS comparison of exactly the product"),
            "a number as the repeat's node (D3)": (records(repeat={
                **rep, "attempts": {"data_b1_j101": {**ratt, "node": 7}}, "c_repeat": {"pass": True, "attempts": {
                    "data_b1_j101": {**crep, "nodes": [NODES[0], 7]}}}}), "repeat attempt is not"),
            "an empty node (D3)": (records(repeat={
                **rep, "attempts": {"data_b1_j101": {**ratt, "node": ""}}, "c_repeat": {"pass": True, "attempts": {
                    "data_b1_j101": {**crep, "nodes": [NODES[0], ""]}}}}), "repeat attempt is not"),
            "only the repeat naming no Slurm job (D8)": (records(repeat={**rep, "slurm_job": None}), TASK),
            "only the repeat's Slurm job not decimal (D8)": (records(repeat={**rep, "slurm_job": "103x"}), TASK),
            "only main naming no Slurm job (D8)": (records(main={**main, "slurm_job": None}), TASK),
        }
        two = records()
        two["main/task-1/arrays-run.json"] = two["main/task-0/arrays-run.json"]
        cases["a second task"] = (two, "the task records are")
        for what, (files, why) in cases.items():
            with self.subTest(what=what):
                self.refuses(fetched(files), why)

    def test_attempts_that_are_no_object_refuse_and_do_not_crash(self):
        """the outside review of #2521, D4. fetch_arrays_a.sh itself fails on such a record, so the block is changed in a
        whole fetch, its header and its manifest row made true again."""
        raw, rel = fetched(), "main/task-0/arrays-run.json"
        old = mt.cp.fetch_sections(raw)[1][rel]
        for bad in (7, [["data_b1_j101"]], "data_b1_j101", None):
            new = json.dumps({**json.loads(old), "attempts": bad}).encode()
            out = raw
            for a, b in ((f"== FILE {rel} sha256={sha(old)} bytes={len(old)}\n".encode() + old,
                          f"== FILE {rel} sha256={sha(new)} bytes={len(new)}\n".encode() + new),
                         (f"{sha(old)}\t{len(old)}\t{rel}\n".encode(), f"{sha(new)}\t{len(new)}\t{rel}\n".encode())):
                self.assertEqual(out.count(a), 1)
                out = out.replace(a, b)
            with self.subTest(attempts=bad):
                self.refuses(out, "main attempt is not")

    def test_the_fetch_is_read_at_its_top_level(self):
        """read 2 of setA139, M2: the PW is the first line's, the evidence ends at the first TAIL or MANIFEST, and the
        fetch must end with its manifest and an rc=0 last line"""
        raw = fetched()
        head = b"== FILE main/task-0/data_b1_j101/run.json"
        man = raw.index(b"\n== MANIFEST") + 1
        _, blocks, _ = mt.cp.fetch_sections(raw)
        body = blocks["main/task-0/data_b1_j101/run.json"]
        blk = raw[raw.index(head):raw.index(head) + raw[raw.index(head):].index(b"\n") + 1 + len(body) + 1]
        lines = raw.split(b"\n")
        cases = {
            "a smoke PW": (raw.replace(PWABS.encode(), PWABS.replace("arraysa-setA", "debug-arraysa-setA").encode(), 1),
                           "first line is not the PW line"),
            "a seeds PW": (raw.replace(PWABS.encode(), PWABS.replace("arraysa-setA", "arraysa-seeds").encode(), 1),
                           "first line is not the PW line"),
            "a tampered block": (raw.replace(b'"verdict": "PASS"', b'"verdict": "PASS" ', 1), "does not hash"),
            "a block printed twice in the evidence": (raw[:man] + blk + raw[man:], "printed twice"),
            "a stray line in the evidence": (raw[:man] + b"stray\n" + raw[man:], "a line outside any block"),
            "a truncated block": (raw[:raw.index(head) + len(head) + 120], "bytes and the dump's newline"),
            "no rc=0 last line": (b"\n".join(lines[:-2]) + b"\n", "not a whole fetch"),
            "an rc=3 last line": (raw.replace(lines[-2], lines[-2].replace(b"rc=0", b"rc=3")), "not a whole fetch"),
            "text after the last line": (raw + b"x\n", "not a whole fetch"),
            "no manifest (a tail, then the footer)": (raw[:man] + b"== TAIL main/task-0/logs/x.out\nlog\n" + lines[-2] + b"\n",
                                                      "not a whole fetch"),
            # the outside review of #2521, D2: the word MANIFEST inside a log line, then the footer
            "the word MANIFEST in a log line is no manifest": (
                raw[:man] + b"== TAIL main/task-0/logs/x.out\nlog mentions == MANIFEST here\n" + lines[-2] + b"\n",
                "not a whole fetch"),
            "a manifest header with no rows": (raw[:raw.index(b"\n", man) + 1] + lines[-2] + b"\n", "not a whole fetch"),
            "the real block moved into an unframed tail": (
                raw[:man].replace(blk, b"") + b"== TAIL main/task-0/logs/data_b1_j101.out\n" + blk + raw[man:],
                "dumps no main/task-0/data_b1_j101/run.json"),
        }
        for what, (bad, why) in cases.items():
            with self.subTest(what=what):
                self.refuses(bad, why)

    def test_log_text_never_selects_evidence(self):
        """a framed log holding a second PW line or a forged block is its bytes; a forged block in an unframed tail is
        not evidence: the build is the clean one"""
        files = records()
        forged = records(run=run_doc(verdict="FAIL"))["main/task-0/data_b1_j101/run.json"]
        fhead = f"== FILE main/task-0/data_b1_j101/run.json sha256={sha(forged)} bytes={len(forged)}\n".encode()
        files["logs/ensarra_main_set_1_0.out"] = (b"host=x start=y PW=/pscratch/sd/j/josephrb/"
                                                  b"ensemble-arraysa-setA-20261201T000000Z\n" + fhead + forged)
        raw = fetched(files)
        man = raw.index(b"\n== MANIFEST") + 1
        tailed = raw[:man] + b"== TAIL main/task-0/logs/data_b1_j101.out\n" + fhead + forged + raw[man:]
        clean, _ = build(fetched())
        for what, r in (("framed", raw), ("framed and an unframed tail", tailed)):
            with self.subTest(what=what):
                table, _ = build(r)
                self.assertEqual(table["validations"]["setA"]["done"], f"{VAL_DIR}/ensemble_data.done")
                self.assertEqual({k: v for k, v in table["validations"]["setA"].items() if k != "fetch_sha256"},
                                 {k: v for k, v in clean["validations"]["setA"].items() if k != "fetch_sha256"})

    def test_the_real_universes_fetch_parses_at_its_top_level(self):
        """the committed universes production fetch (arrays-a-run-20261211): every block at its header's bytes and sha,
        the evidence ending at its MANIFEST"""
        rel = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-run-20261211/"
               "fetch-20261211T051000Z/s.out")
        try:
            raw = show(rel)
        except subprocess.CalledProcessError:
            self.skipTest(f"{rel} is not at {BASE}")
        pre, blocks, end = mt.cp.fetch_sections(raw)
        self.assertEqual(len(blocks), raw.count(b"\n== FILE "))
        self.assertIn("main/task-0/arrays-run.json", blocks)
        self.assertTrue(pre[0].startswith(b"host=") and raw[end:].startswith(b"== MANIFEST"))

    def test_the_frozen_guard_runs_the_commit_bytes_hermetically(self):
        """the director's M3 condition: the child refuses when a materialized file is not --commit's blob, or one is
        added; it runs python -I -B under env -i with an explicit PATH and a temp cwd"""
        real = mt._materialize

        def flip(repo, commit, dest):
            blobs = real(repo, commit, dest)
            p = dest / "nd-unfolding/ensemble/fixval/fixval_core.py"
            p.write_bytes(p.read_bytes().replace(b"def fix_code_guard(", b"def fix_code_guard( ", 1))
            return blobs

        def extra(repo, commit, dest):
            blobs = real(repo, commit, dest)
            (dest / "nd-unfolding/ensemble/sitecustomize.py").write_text("raise SystemExit(0)\n")
            return blobs
        for what, fn, why in (("a changed byte", flip, "is not --commit's blob"),
                              ("an added file", extra, "not exactly --commit's files")):
            with self.subTest(what=what):
                with unittest.mock.patch.object(mt, "_materialize", fn):
                    self.refuses(self.raw, why)
        calls = []
        real_run = subprocess.run

        def spy(cmd, *a, **k):
            if "-c" in cmd and mt._FROZEN_CHILD in cmd:
                cwd = Path(k.get("cwd")).resolve()
                calls.append((cmd, cwd, cwd.is_dir() and not any(cwd.iterdir())))
            return real_run(cmd, *a, **k)
        with unittest.mock.patch.object(mt.subprocess, "run", spy):
            build(self.raw)
        [(cmd, cwd, empty)] = calls
        self.assertEqual(cmd[:5], ["/usr/bin/env", "-i", "PATH=/usr/bin:/bin", sys.executable, "-I"])
        self.assertIn("-B", cmd)
        self.assertTrue(empty, cwd)                                         # a fresh empty dir, nothing to import
        self.assertFalse(cwd.is_relative_to(Path(REPO).resolve()), cwd)
        self.assertNotEqual(cwd, Path.cwd().resolve())

    def test_the_setA_tables_code_must_be_the_guards_pins(self):
        """M3: when the guard's pins hold a file the setA table's code set lacks (and run.json's code matches them), the
        table check alone refuses"""
        real = mt.frozen_guard
        extra = "nd-unfolding/uq_math.py"
        digest = sha(show(extra, P2))

        def more(*a, **k):
            g = real(*a, **k)
            return {**g, "pins": {**g["pins"], extra: digest}}
        code = {**run_doc()["code"], f"{PWABS}/deploy/producer-{P2}/{extra}": digest}
        with unittest.mock.patch.object(mt, "frozen_guard", more):
            self.refuses(fetched(records(run=run_doc(code=code))), "code set plus nd-unfolding/s5p_stage1_inspect.py is not")

    def test_the_pilot_c_fetch_is_read_at_its_pin_byte_exactly(self):
        """D01: pilot-c's committed fetch is read only at its pinned bytes, each block byte-exactly, a path once"""
        raw = show(mt.PILOT_C_FETCH)
        files = mt.fetch_files(raw)
        self.assertTrue(files)
        with self.assertRaises(mt.Refused) as cm:
            mt.fetch_files(raw + b"\n")
        self.assertIn("is not its pinned bytes", str(cm.exception))
        head = next(l for l in raw.split(b"\n") if l.startswith(b"== FILE "))
        i = raw.index(head + b"\n")
        n = int(head.rsplit(b"bytes=", 1)[1])
        blk = raw[i:i + len(head) + 1 + n + 1]
        body = blk[len(head) + 1:-1]
        flipped = bytes([body[0] ^ 1]) + body[1:]
        for what, bad, why in (("a block printed twice", raw + blk, "printed twice"),
                               ("a block not at its sha256", raw.replace(blk, blk[:len(head) + 1] + flipped + b"\n", 1),
                                "is not its header's bytes, sha256 and newline")):
            with self.subTest(what=what):
                with unittest.mock.patch.object(mt, "PILOT_C_FETCH_SHA", sha(bad)):
                    with self.assertRaises(mt.Refused) as cm:
                        mt.fetch_files(bad)
                self.assertIn(why, str(cm.exception))

    def test_the_frozen_guard_refuses_a_producer_the_runtime_refuses(self):
        """M3: a producer whose declared file is not at its declared digest, or not tracked, or tracked twice, refuses
        even when the run's executed set would match"""
        fix, _ = fix_doc()
        base = sorted(fix["files"])[0]
        rel = [p for p in subprocess.run(["git", "-C", str(REPO), "ls-tree", "-r", "--name-only", P2], capture_output=True,
                                         text=True, check=True).stdout.splitlines() if Path(p).name == base][0]
        real_show, real_git = mt.mpt.show, mt.mpt.git

        def show_changed(repo, commit, path, binary=False):
            out = real_show(repo, commit, path, binary=binary)
            if commit == P2 and path == rel:
                return out + (b"\n" if binary else "\n")
            return out

        def tracked(n):
            def git(repo, *args, binary=False):
                out = real_git(repo, *args, binary=binary)
                if args[:3] == ("ls-tree", "-r", "--name-only") and args[3:] == (P2,):
                    keep = [p for p in out.splitlines() if Path(p).name != base]
                    out = "\n".join(keep + [rel] * n) + "\n"
                return out
            return git
        for what, patch, why in (("changed", ("show", show_changed), "not the fix's declared"),
                                 ("not tracked", ("git", tracked(0)), "tracked 0 times"),
                                 ("tracked twice", ("git", tracked(2)), "tracked 2 times")):
            with self.subTest(what=what):
                with unittest.mock.patch.object(mt.mpt, *patch):
                    self.refuses(self.raw, why)

    def test_the_wrapper_digests_leave_out_fixval_tests_as_the_runtime_does(self):
        """swap 3: fixval_core.fixval_code_digests skips test_*.py; a test file in fixval/ at --commit is not a digest"""
        real_git, real_show = mt.mpt.git, mt.mpt.show
        fdir = str(Path(mt.FIXVAL).parent)
        planted = f"{fdir}/test_fixval_core.py"

        def git(repo, *args, binary=False):
            out = real_git(repo, *args, binary=binary)
            return out + planted + "\n" if args[:3] == ("ls-tree", "-r", "--name-only") and args[-1] == fdir + "/" else out

        def show(repo, commit, path, binary=False):
            if path == planted:
                return b"import unittest\n" if binary else "import unittest\n"
            return real_show(repo, commit, path, binary=binary)
        with unittest.mock.patch.object(mt.mpt, "git", git), unittest.mock.patch.object(mt.mpt, "show", show):
            got = mt.fixval_digests(str(REPO), BASE)
        self.assertNotIn("fixval/test_fixval_core.py", got)
        self.assertEqual(got, digests())
        self.assertEqual(sorted(k for k in got if k.startswith("fixval/")),
                         sorted(f"fixval/{Path(p).name}" for p in real_git(str(REPO), "ls-tree", "-r", "--name-only", BASE,
                                                                          fdir + "/").split() if p.endswith(".py")))

    def test_the_deploys_wrapper_must_be_this_commits_with_the_fix(self):
        """KI 155 (read-seeds139-1 finding 4): setA_validation reads the wrapper digests AT THE DEPLOY, a commit that is
        NOT the build's here (the outside review of #2521, D6: with both at BASE, reading the build's twice passed): no fix
        wrapper there, or any digest not the build commit's, refuses; so does the fix wrapper missing from both."""
        real, real_show = mt.fixval_digests, mt.mpt.show
        main, rep = task_recs()
        raw = fetched(records(main={**main, "deploy_commit": DEPLOY}, repeat={**rep, "deploy_commit": DEPLOY}))
        nofix = lambda d: {k: v for k, v in d.items() if k != "fixval/ens_data_fix.py"}  # noqa: E731
        same = lambda d: d  # noqa: E731

        def show_deploy(repo, commit, path, binary=False):          # the deploy's tree is BASE's
            return real_show(repo, BASE if commit == DEPLOY else commit, path, binary=binary)
        for what, alter, both in (("the same wrapper at both", same, True),
                                  ("no fix wrapper at the deploy", nofix, False),
                                  ("a deploy digest not the commit's", lambda d: {**d, "ensemble_data.py": "0" * 64}, False),
                                  ("no fix wrapper at the deploy or the commit", nofix, True)):
            calls = []

            def fake(repo, commit, alter=alter, calls=calls, both=both):
                calls.append(commit)
                d = real(repo, BASE)
                return alter(d) if commit == DEPLOY or both else d
            with self.subTest(what=what), unittest.mock.patch.object(mt, "fixval_digests", fake), \
                    unittest.mock.patch.object(mt.mpt, "show", show_deploy):
                if alter is same:
                    build(raw)
                else:
                    self.refuses(raw, "wrapper digests are not")
                self.assertEqual(calls[:2], [DEPLOY, BASE])

    def test_every_executed_file_is_rehashed_at_the_producer(self):
        """KI 155 (read-seeds139-1 finding 6): all 11 executed files re-hashed AT --producer. The frozen guard's own
        result is held fixed, so each of the 11 altered there is seen by the re-hash alone (the review's D7)."""
        real, raw = mt.mpt.show, fetched()
        kept = []
        guard = mt.frozen_guard

        def keep(*a, **kw):
            kept.append(guard(*a, **kw))
            return kept[-1]
        with unittest.mock.patch.object(mt, "frozen_guard", keep):
            build(raw)
        pins = sorted(kept[0]["pins"])
        self.assertEqual((len(kept), len(pins)), (1, 11))
        self.assertIn(STAGE1, pins)
        for altered in pins:
            def fake(repo, commit, path, binary=False, altered=altered):
                if path == FETCH:
                    return raw if binary else raw.decode()
                if commit == P2 and path == altered:
                    return b"# altered\n" if binary else "# altered\n"
                return real(repo, commit, path, binary=binary)
            with self.subTest(altered=altered), unittest.mock.patch.object(mt.mpt, "show", fake), \
                    unittest.mock.patch.object(mt, "frozen_guard", lambda *a, **kw: kept[0]), \
                    self.assertRaises(mt.Refused) as cm:
                mt.build_setA139(str(REPO), BASE, P2, validation_fetch=FETCH)
            self.assertIn(f"re-hashed at {P2} is not its 11 pins: ['{altered}']", str(cm.exception))

    def test_a_task_line_missing_a_pair_refuses(self):
        """the task lines' pairs must be exactly the release's 50 rows: line 6 without 1:101 refuses"""
        real = mt.mpt.show
        raw = fetched()

        def fake(repo, commit, path, binary=False):
            if path == FETCH:
                return raw if binary else raw.decode()
            out = real(repo, commit, path, binary=binary)
            if path == NUM_TASKS:
                lines = (out.decode() if binary else out).split("\n")
                lines[5] = lines[5].replace("--pairs=1:101,", "--pairs=")
                assert "1:101" not in lines[5]
                out = "\n".join(lines)
                return out.encode() if binary else out
            return out
        with unittest.mock.patch.object(mt.mpt, "show", fake):
            with self.assertRaises(mt.Refused) as cm:
                mt.build_setA139(str(REPO), BASE, P2, validation_fetch=FETCH)
        self.assertIn("pairs are not the frozen roster's 50 set A rows", str(cm.exception))

    def test_the_builder_refuses_without_a_validation_fetch(self):
        with self.assertRaises(mt.Refused) as cm:
            mt.build_setA139(str(REPO), BASE, P2)
        self.assertIn("needs --validation-fetch", str(cm.exception))

    def test_the_cli_takes_the_validation_fetch_for_and_only_for_setA139(self):
        with tempfile.TemporaryDirectory() as d:
            for argv, want in ((["--class", CLS], "required for, and only for"),
                               (["--class", "setA", "--validation-fetch", FETCH], "required for, and only for")):
                with self.subTest(argv=argv):
                    with self.assertRaises(SystemExit) as cm:
                        mt.main([*argv, "--repo", str(REPO), "--commit", BASE, "--producer", P2, "--out", d])
                    self.assertIn(want, str(cm.exception))


class Landed(unittest.TestCase):
    """The COMMITTED table (2026-12-22): the generator at the table's own commit (main e1b19869 plus the fetch's bytes at
    s.out) regenerates every file byte for byte; its validation is the setA production PW the director accepted
    (SETA-ACCEPT-1222); and the driver's check_table passes it on this checkout's own files."""

    def setUp(self):
        self.table = json.loads((PKG_DIR / "tables" / f"arrays-a-{CLS}.json").read_bytes())
        if not has_commit(self.table["commit"]):
            self.skipTest(f"{REPO} lacks the table's commit {self.table['commit']}")

    def test_the_validation_is_the_accepted_setA_production(self):
        [v] = self.table["validations"].values()
        self.assertEqual(v["fetch"], f"{mt.ENS}/arrays-a-run-20261211/fetch-20261222T052153Z/s.out")
        self.assertTrue(ra.SA139_FETCH.fullmatch(v["fetch"]))
        self.assertEqual(v["fetch_sha256"], "b63e5b2b6d96b0798f97e656e1a54df0dd00b09e5b7906af8f9cc8ac46bb5dee")
        self.assertEqual(sha(show(v["fetch"], self.table["commit"])), v["fetch_sha256"])
        self.assertEqual(show(v["fetch"] + ".txt", self.table["commit"]), show(v["fetch"], self.table["commit"]))
        self.assertEqual(v["done"], "/pscratch/sd/j/josephrb/ensemble-arraysa-setA-20261222T043847Z/main/task-0/"
                                    "data_b1_j101/ensemble_data.done")
        self.assertEqual(v["sha256"], "96cd725ef4de270a63981773419a2ff4c44cbc5ef9d28180094865cd7a372cc3")
        self.assertEqual(self.table["producer_commit"], P2)
        self.assertEqual((self.table["fix"]["path"], self.table["fix"]["sha256"]), ra.SA139_FIX)

    def test_the_driver_passes_the_committed_table_on_the_committed_files(self):
        self.assertNotIn(CLS, ra.PENDING_TABLES)
        members = ra.check_table(copy.deepcopy(self.table), CLS, PKG_DIR.parents[6])
        self.assertEqual([m["name"] for m in members], [f"data_b{b}_j{100 + b}" for b in range(1, 51)])

    def test_the_table_regenerates_byte_for_byte(self):
        [v] = self.table["validations"].values()
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "tables"
            r = subprocess.run([sys.executable, "-I", "-B", str(PKG_DIR / "make_arrays_a_tables.py"), "--class", CLS,
                                "--repo", str(REPO), "--commit", self.table["commit"], "--producer", P2,
                                "--out", str(out), "--validation-fetch", v["fetch"]], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            made = sorted(q.relative_to(out).as_posix() for q in out.rglob("*") if q.is_file())
            self.assertEqual(made, sorted([f"arrays-a-{CLS}.json", "rosters/setA-139.tsv",
                                           *(f"attempts-setA139/data_b{b}_j{100 + b}/argv.json" for b in range(1, 51))]))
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
        for rel, text in self.files.items():
            (self.w / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.w / rel).write_text(text)
        (self.w / FETCH).parent.mkdir(parents=True, exist_ok=True)
        (self.w / FETCH).write_bytes(self.raw)                      # the committed validation fetch the table names
        for rel in (INPUTS139, mt.FIX_FILES, SETA_TABLE, f"{REL}/tables/SHA256SUMS"):
            (self.w / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.w / rel).write_bytes(show(rel))

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_class_spec_and_its_job_names(self):
        self.assertEqual(ra.CLASSES[CLS], {"n_members": 50, "writer": "s5p_numerics", "roster_class": "C_stat set A",
                                           "definition": "139", "job_tag": "a39", "validations": ("setA",),
                                           "fixval_free": True})
        self.assertTrue(ra.reference_free(CLS))
        names = ra.job_names(CLS)
        self.assertEqual(set(names.values()), {"ensarradbg_a39", "ensarra_first_a39", "ensarra_main_a39", "ensarra_rep_a39"})
        others = {n for c in ra.CLASSES if c != CLS for n in ra.job_names(c).values()}
        self.assertFalse(set(names.values()) & others)
        self.assertEqual(ra.table_anchors(self.table, CLS), [])

    def test_the_plan_renders_four_tasks_at_throttle_four(self):
        """read 1 MINOR: 50 members at 16 per task are 4 tasks (16, 16, 16, 2); the throttle is 4, not 5, so the login
        renders --array=0-3%4 (its ARR line) and holds 0.25 + 4 x (1.25 + 0.5) = 7.25 node-h under the 7.5 cap"""
        plan = json.loads((PKG_DIR / "plan.json").read_text())["classes"][CLS]
        n_tasks = -(-ra.CLASSES[CLS]["n_members"] // plan["members_per_task"])
        self.assertEqual((n_tasks, plan["array_max_concurrent"]), (4, 4))
        self.assertEqual([len(ra.task_members(list(range(50)), plan["members_per_task"], k)) for k in range(n_tasks)],
                         [16, 16, 16, 2])
        login = (PKG_DIR / "login_arrays_a.sh").read_text()
        self.assertEqual(re.findall(r"^ARR=(.*)$", login, re.M), ["0-$((NT - 1))%$CONC"])
        self.assertEqual(f"0-{n_tasks - 1}%{plan['array_max_concurrent']}", "0-3%4")
        held = ra.cap.cap_gate(n_tasks, plan["time_limit"], plan["repeat_time_limit"], plan["first_time_limit"],
                               plan["reservation_node_h"], plan["cap_node_h"])
        self.assertAlmostEqual(held, 7.25)

    def test_check_table_passes_the_built_table(self):
        members = ra.check_table(copy.deepcopy(self.table), CLS, self.w)
        self.assertEqual([m["name"] for m in members], [f"data_b{b}_j{100 + b}" for b in range(1, 51)])

    def repin(self, t, edit):
        """``edit(b, argv) -> argv`` on every member's argv.json, each rewritten in the wrapper and repinned COHERENTLY:
        the member's argv digest and producer_argv, the roster's row, the roster's digest in the table and every cmd"""
        rows = []
        for b, m in enumerate(t["members"], start=1):
            rel = f"{mt.ATT_SA139}/{m['name']}/argv.json"
            argv = edit(b, json.loads((self.w / rel).read_text()))
            text = mt.dump(argv)
            (self.w / rel).write_text(text)
            m.update(producer_argv=argv, task_argv_sha256=sha(text))
            m["inputs_sha256"][rel] = sha(text)
            rows.append(("139", "C_stat set A", "s5p_numerics", m["name"], sha(text)))
        roster = mt.roster_text(rows)
        (self.w / mt.ROSTER_SA139).write_text(roster)
        old = t["roster"]["sha256"]
        t["roster"]["sha256"] = sha(roster)
        for m in t["members"]:
            m["inputs_sha256"][mt.ROSTER_SA139] = sha(roster)
            m["cmd"][m["cmd"].index(old)] = sha(roster)

    def test_check_table_refuses(self):
        """each case FOR its own check (the refusal names it); the coherent ones change every dependent pin together"""
        def bad(fn):
            for rel, text in self.files.items():            # a fresh wrapper per case: a repin rewrites its files
                (self.w / rel).write_text(text)
            t = copy.deepcopy(self.table)
            fn(t)
            return t
        m0 = lambda t: t["members"][0]                                              # noqa: E731
        ms = lambda t: t["members"]                                                 # noqa: E731
        other_fix = "{W}/" + mt.FIX_FILES.replace("fix-files-ki113", "fix-files-other")

        def every(t, f):
            for m in ms(t):
                f(m)

        def fix_moved(t):                               # the fix path and digest replaced coherently everywhere
            t["fix"] = {"path": other_fix[4:], "sha256": "f" * 64}
            for m in ms(t):
                m["cmd"][3], m["cmd"][5] = other_fix, "f" * 64
                m["inputs_sha256"].pop(mt.FIX_FILES)
                m["inputs_sha256"][other_fix[4:]] = "f" * 64

        def code_short(t):                              # a code set shortened in the members and the validation together
            ex = {k: v for k, v in t["validations"]["setA"]["executed"].items() if k != STAGE1}
            t["validations"]["setA"]["executed"] = ex
            every(t, lambda m: m.update(code_sha256=dict(ex)))

        def validation_to(done, digest):                # another done marker and digest, in the table and every cmd
            def fn(t):
                v = t["validations"]["setA"]
                old_d, old_s = v["done"], v["sha256"]
                v.update(done=done, sha256=digest)
                for m in ms(t):
                    m["cmd"][m["cmd"].index(old_d)] = done
                    m["cmd"][m["cmd"].index(old_s)] = digest
            return fn
        other_pw = "/pscratch/sd/j/josephrb/ensemble-arraysa-setA-20261216T000000Z/main/task-0/data_b1_j101/ensemble_data.done"

        def extra_read(t):
            every(t, lambda m: m["reads"].update({"/pscratch/sd/j/josephrb/eav139-b1-run2/out/extra.npy": "0" * 64}))

        def writer_other(t):
            every(t, lambda m: m["cmd"].__setitem__(m["cmd"].index("--writer") + 1, "s5p_universe"))

        def roots_coherent(t):                          # a third root in the table and every cmd (the shared check passes)
            x = "/pscratch/sd/j/josephrb/eav139-b1-run2/x"
            t["input_roots"] = [*t["input_roots"], x]
            for m in ms(t):
                i = m["cmd"].index("--producer-repo")
                m["cmd"][i:i] = ["--input-root", x]

        def iters_one(t):                               # read 2's reproduction: --iters 5 -> 1, every argv and pin coherent
            self.repin(t, lambda b, a: [("1" if a[i - 1] == "--iters" else x) for i, x in enumerate(a)])

        def one_pair_repinned(t):                       # member 5 runs member 6's pair, its argv and the roster repinned
            self.repin(t, lambda b, a: [("--pairs=6:106" if b == 5 and x.startswith("--pairs=") else x) for x in a])

        def table_argv_other(t):                        # read 2's: the table step's --argv-json another member's file
            c = t["table"]["cmd"]
            c[c.index("--argv-json") + 1] = c[c.index("--argv-json") + 1].replace("data_b1_j101", "data_b2_j102")

        def fetch_other_bytes(t):                       # the fetch path at another sha (the committed bytes differ)
            t["validations"]["setA"]["fetch_sha256"] = "0" * 64

        fake = f"{mt.ENS}/arrays-a-run-20261215/fetch-20261215T000001Z/s.out"
        forged = self.raw.replace(b"PW=/pscratch/sd/j/josephrb/ensemble-arraysa-setA-20261215T000000Z",
                                  b"PW=/pscratch/sd/j/josephrb/ensemble-arraysa-setA-20261216T000000Z", 1)
        (self.w / fake).parent.mkdir(parents=True, exist_ok=True)
        (self.w / fake).write_bytes(forged)

        def fetch_of_another_pw(t):                     # a committed fetch of another PW, and the table's marker kept
            t["validations"]["setA"].update(fetch=fake, fetch_sha256=sha(forged))
        elsewhere = f"{REL}/s.out"                      # the fetch's own bytes, committed outside any production fetch dir
        (self.w / elsewhere).write_bytes(self.raw)

        def fetch_elsewhere(t):
            t["validations"]["setA"].update(fetch=elsewhere)

        HEAD, VSET = "is not ens_data_fix.py --reference-free", "validations are not exactly"
        RF = "is not reference-free on the table's manifest, roster and validation"
        cases = {
            "a plain ensemble_data cmd": (lambda t: m0(t).update(cmd=[f"{{W}}/{mt.mpt.WRAPPER}", *m0(t)["cmd"][7:]]), HEAD),
            "the fix-validation head": (lambda t: m0(t)["cmd"].__setitem__(1, "--fix-validation"), HEAD),
            "another fix digest": (lambda t: m0(t)["cmd"].__setitem__(5, "0" * 64), HEAD),
            "another fix path": (lambda t: m0(t)["cmd"].__setitem__(3, "{W}/other.json"), HEAD),
            "a second --": (lambda t: m0(t)["cmd"].extend(["--", "--writer"]), HEAD),
            "the wrapper path after the head": (lambda t: m0(t)["cmd"].insert(7, f"{{W}}/{mt.mpt.WRAPPER}"), HEAD),
            "the fix record unpinned": (lambda t: m0(t)["inputs_sha256"].pop(mt.FIX_FILES), HEAD),
            "the table's fix record dropped": (lambda t: t.pop("fix"), "names no fix record"),
            "the fix replaced coherently": (fix_moved, "fix record is not"),
            "anchors": (lambda t: t.update(anchors={"members": [], "roster": {}}), "names anchors"),
            "another validation set": (lambda t: t["validations"].update(flux=t["validations"]["setA"]), VSET),
            "a member on another validation": (lambda t: m0(t).update(validation="flux"), RF),
            "the validation in another PW kind, coherently": (validation_to(
                other_pw.replace("arraysa-setA", "arraysa-seeds"), "e" * 64), "is not a setA production PW's"),
            "the validation another setA PW's, coherently (read 2)": (validation_to(other_pw, "e" * 64),
                                                                     "is not the done marker"),
            "the validation digest another, coherently": (validation_to(VAL_DIR + "/ensemble_data.done", "e" * 64),
                                                          "is not the done marker"),
            "the fetch at another sha": (fetch_other_bytes, "the setA validation's fetch"),
            "a committed fetch of another PW, the marker kept": (fetch_of_another_pw, "is not the done marker"),
            "the fetch named nowhere": (lambda t: t["validations"]["setA"].pop("fetch"), "names no committed"),
            "the fetch's bytes outside a production fetch dir": (fetch_elsewhere, "names no committed"),
            "another code set": (lambda t: m0(t).update(code_sha256={**m0(t)["code_sha256"], "nd-unfolding/x.py": "0" * 64}),
                                 "code set is not its validation's executed set"),
            "the code set shortened coherently": (code_short, "code set is not the setA table's"),
            "a reference": (lambda t: m0(t).update(reference="/pscratch/x.npz", reference_sha256="0" * 64),
                            "carries a reference"),
            "49 members": (lambda t: t["members"].pop(), "has 49 members"),
            "members out of order": (lambda t: t["members"].reverse(), "are not data_b{b}_j{100+b}"),
            "another validation digest in a cmd": (lambda t: m0(t)["cmd"].__setitem__(
                m0(t)["cmd"].index("--expect-validation-sha256") + 1, "0" * 64), RF),
            "every --writer another": (writer_other, "its cmd is not the class's exact command"),
            "one member's extra option": (lambda t: t["members"][-1]["cmd"].extend(["--dtype", "float32"]),
                                          "its cmd is not the class's exact command"),
            "one member's pair": (lambda t: t["members"][-1].update(pair="1:101"), "are not its name's"),
            "an extra read under an allowed root": (extra_read, "reads are not exactly"),
            "another input root list, coherently": (roots_coherent, "input_roots are not"),
            "the table step without --make-table": (lambda t: t["table"]["cmd"].remove("--make-table"),
                                                    "is not a DEF 139 s5p_numerics --make-table"),
            "the table step on another argv (read 2)": (table_argv_other, "table step is not the class's exact command"),
            "--iters 1 in all 50 argv files, repinned (read 2)": (iters_one, "frozen template"),
            "one member on another pair, repinned": (one_pair_repinned, "is not the one pair 5:105"),
        }
        other = f"{REL}/tables/rosters/setA-139-other.tsv"           # the same roster bytes at another path
        (self.w / other).write_bytes((self.w / mt.ROSTER_SA139).read_bytes())

        def roster_moved(t):
            t["roster"]["path"] = other
            for m in ms(t):
                m["cmd"][m["cmd"].index(f"{{W}}/{mt.ROSTER_SA139}")] = f"{{W}}/{other}"
                m["inputs_sha256"][other] = m["inputs_sha256"].pop(mt.ROSTER_SA139)
        cases["the roster moved coherently"] = (roster_moved, "roster or input manifest is not the class's")
        for what, (fn, why) in cases.items():
            with self.subTest(what=what):
                with self.assertRaises(ra.Refused) as cm:
                    ra.check_table(bad(fn), CLS, self.w)
                self.assertIn(why, str(cm.exception))

    def test_the_argv_template_pin_is_the_generators(self):
        """M4: run_arrays_a's frozen template digest and table step are make_arrays_a_tables' output (a generator change
        must re-pin both)"""
        tm = {json.dumps(["--pairs={PAIR}" if str(x).startswith("--pairs=") else x for x in m["producer_argv"]],
                         separators=(",", ":")) for m in self.table["members"]}
        self.assertEqual(len(tm), 1)
        self.assertEqual(sha(tm.pop()), ra.SA139_ARGV_TEMPLATE)
        self.assertEqual(self.table["table"], ra.SA139_TABLE_STEP)
        self.assertEqual(ra.SA139_ATT, mt.ATT_SA139)
        self.assertTrue(ra.SA139_FETCH.fullmatch(FETCH))

    def test_a_malformed_fix_record_refuses_at_the_head(self):
        """fixval_free_head: a fix record that is not a .json at a sha256 refuses, even when every cmd matches it"""
        for what, path, digest in (("not hex", mt.FIX_FILES, "Z" * 64), ("not json", mt.FIX_FILES[:-5] + ".txt", "f" * 64)):
            with self.subTest(what=what):
                t = copy.deepcopy(self.table)
                t["fix"] = {"path": path, "sha256": digest}
                for m in t["members"]:
                    m["cmd"][3], m["cmd"][5] = f"{{W}}/{path}", digest
                    m["inputs_sha256"][path] = digest
                with self.assertRaises(ra.Refused) as cm:
                    ra.check_table(t, CLS, self.w)
                self.assertIn("names no fix record", str(cm.exception))

    def test_census_pins_the_validation_marker_and_both_reads(self):
        pins = ra.census_pins(self.table["members"], [], self.table["validations"])
        v = self.table["validations"]["setA"]
        self.assertEqual(pins.pop(v["done"]), v["sha256"])
        self.assertEqual(pins, self.table["members"][0]["reads"])


if __name__ == "__main__":
    unittest.main()
