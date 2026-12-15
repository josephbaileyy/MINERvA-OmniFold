#!/usr/bin/env python3
"""Tests of class setA139, set A's DEF 139 production (DIR-RULING-SETA139-SCOPE-20261215 (a); local, no NERSC).
Run: python3 -B tests/test_setA139.py

The class has NO committed table: it waits on the committed fetch of the setA fix validation's PASS (the director,
2026-12-15). So every test here builds the table from a SYNTHETIC setA production PW, put through the REAL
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
FETCH = f"{REL}/tables/validation-fetch-SYNTHETIC.txt"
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


def run_doc(**over):
    """A setA fix validation run.json, its fields as ensemble_data.reference_run / ens_data_fix write them; ``over``
    replaces top-level fields, ``bind`` C-BIND fields."""
    fix, fsha = fix_doc()
    m = seta_member()
    deploy = f"{PWABS}/deploy/producer-{P2}"
    argv_sha = [v for k, v in m["inputs_sha256"].items() if k.endswith("/attempts-setA/data_b1_j101/argv.json")][0]
    meta = json.loads(str(np.load(io.BytesIO(show(m["reference"])), allow_pickle=False)["meta"]))
    bind = {"pass": True, "kind": "fix-validation",
            "fix": {"path": f"{deploy}/{mt.FIX_FILES}", "sha256": fsha, "pr": fix["pr"], "head": fix["head"],
                    "files": fix["files"]},
            "completeness_check": {"argv_sha256": argv_sha}}
    bind.update(over.pop("bind", {}))
    run = {"verdict": "PASS", "mode": "reproduction", "definition": "135", "writer": "s5p_numerics",
           "reference": f"{deploy}/{m['reference']}", "reference_sha256": m["reference_sha256"],
           "reference_code_sha256": meta["code_sha256"],
           "data_classes": ["C_stat set A"], "task_argv_sha256": argv_sha, "controls": {"C-BIND": bind},
           "wrapper_code_sha256": digests(), "code": {f"{deploy}/{k}": v for k, v in executed_want().items()}}
    run.update(over)
    return run


def records(run=None, done=None, sums=None, main=None, repeat=None):
    """The PW's files {PW-relative path: bytes}; each argument replaces its record (a dict is JSON-dumped)."""
    table = show(SETA_TABLE)
    run_b = run if isinstance(run, bytes) else json.dumps(run if run is not None else run_doc(), indent=1,
                                                          sort_keys=True).encode() + b"\n"
    sums_b = sums if sums is not None else f"{sha(run_b)}  run.json\n".encode()
    done_d = done if done is not None else {"schema": "ensemble-data/1", "verdict": "PASS",
                                            "products": {"run.json": sha(run_b)}, "sha256sums": "SHA256SUMS",
                                            "sha256sums_sha256": sha(sums_b)}
    ref = {"path": f"{PWABS}/tables/arrays-a-setA.json", "sha256": sha(table)}
    rec = {"schema": "ensemble-arrays-a-run/1", "class": "setA", "task": 0, "table": ref, "producer_commit": P2,
           "plan": {"path": "/x/plan.json", "sha256": "p" * 64}, "pass_all": True}
    main_d = main if main is not None else {**rec, "pass": "main", "members": ["data_b1_j101"],
                                            "attempts": {"data_b1_j101": {"rc": 0, "verdict": "PASS",
                                                                          "checks": {"pass": True}}}}
    rep_d = repeat if repeat is not None else {**rec, "pass": "repeat", "c_repeat": {"pass": True}}
    dump = lambda d: d if isinstance(d, bytes) else json.dumps(d, indent=1, sort_keys=True).encode() + b"\n"  # noqa: E731
    return {"tables/arrays-a-setA.json": table, "main/task-0/arrays-run.json": dump(main_d),
            "repeat/task-0/arrays-run.json": dump(rep_d), "main/task-0/data_b1_j101/run.json": run_b,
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
        other = fetched(pwname="ensemble-arraysa-seeds-20261215T000000Z")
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

    def test_each_wrong_run_field_refuses(self):
        good = run_doc()
        code = good["code"]
        cases = {
            "verdict": run_doc(verdict="FAIL"), "mode": run_doc(mode="reference-free"),
            "definition": run_doc(definition="139"), "writer": run_doc(writer="s5p_universe"),
            "class": run_doc(data_classes=["C_seed"]), "class list": run_doc(data_classes=["C_stat set A", "C_seed"]),
            "C-BIND": run_doc(bind={"pass": False}), "kind": run_doc(bind={"kind": "c-bind"}),
            "fix digest": run_doc(bind={"fix": {**good["controls"]["C-BIND"]["fix"], "sha256": "0" * 64}}),
            "fix files": run_doc(bind={"fix": {**good["controls"]["C-BIND"]["fix"], "files": {}}}),
            "argv snapshot another": run_doc(bind={"completeness_check": {"argv_sha256": "b" * 64}}),
            "argv both another (self-consistent)": run_doc(bind={"completeness_check": {"argv_sha256": "b" * 64}},
                                                           task_argv_sha256="b" * 64),
            "no argv snapshot": run_doc(bind={"completeness_check": {}}, task_argv_sha256=None),
            "wrapper": run_doc(wrapper_code_sha256={**digests(), "ensemble_data.py": "0" * 64}),
            "no fixval wrapper": run_doc(wrapper_code_sha256={k: v for k, v in digests().items()
                                                              if not k.startswith("fixval/")}),
            "an executed digest not P''s": run_doc(code={**code, next(iter(code)): "0" * 64}),
            "no executed set": run_doc(code={}),
            "no stage-1 pin": run_doc(code={k: v for k, v in code.items() if not k.endswith(STAGE1)}),
            "an executed subset at P'' digests": run_doc(code={k: v for k, v in code.items()
                                                               if not k.endswith("xsec_nd.py")}),
            "an extra executed file at P''": run_doc(code={**code, f"{PWABS}/deploy/x/nd-unfolding/uq_math.py":
                                                           sha(show("nd-unfolding/uq_math.py", P2))}),
            "another reference": run_doc(reference="/pscratch/x/data_b2_j102.npz"),
            "the reference at another digest": run_doc(reference_sha256="0" * 64),
            "no reference": run_doc(reference=None),
            "no reference code set": run_doc(reference_code_sha256={}),
            "an altered reference code digest": run_doc(reference_code_sha256={**good["reference_code_sha256"],
                                                                               "s5p_numerics.py": "0" * 64}),
            "reference code under paths only": run_doc(reference_code_sha256={"nd-unfolding/s5p_numerics.py": "0" * 64}),
        }
        for what, run in cases.items():
            with self.subTest(what=what):
                with self.assertRaises(mt.Refused):
                    build(fetched(records(run=run)))

    def test_the_chain_records_and_pw_refuse(self):
        run_b = records()["main/task-0/data_b1_j101/run.json"]
        good = records()
        done = json.loads(good["main/task-0/data_b1_j101/ensemble_data.done"])
        main = json.loads(good["main/task-0/arrays-run.json"])
        rep = json.loads(good["repeat/task-0/arrays-run.json"])
        att = main["attempts"]["data_b1_j101"]
        drop = lambda rel: {k: v for k, v in records().items() if k != rel}  # noqa: E731
        cases = {
            "done not PASS": records(done={**done, "verdict": "FAIL"}),
            "done schema": records(done={**done, "schema": "x"}),
            "done names another run.json": records(done={**done, "products": {"run.json": "0" * 64}}),
            "SHA256SUMS not at the marker's digest": records(done={**done, "sha256sums_sha256": "0" * 64}),
            "SHA256SUMS lists another product set": records(sums=f"{sha(run_b)}  run.json\n{'0' * 64}  x.npz\n".encode()),
            "SHA256SUMS unsorted or malformed": records(sums=f"{sha(run_b)} run.json\n".encode()),
            "another sums file name": records(done={**done, "sha256sums": "SUMS2"}),
            "a repeated JSON key in run.json": records(run=b'{"verdict": "PASS", "verdict": "PASS"}\n'),
            "no run.json": drop("main/task-0/data_b1_j101/run.json"),
            "no SHA256SUMS": drop("main/task-0/data_b1_j101/SHA256SUMS"),
            "no done marker": drop("main/task-0/data_b1_j101/ensemble_data.done"),
            "no repeat record": drop("repeat/task-0/arrays-run.json"),
            "main not pass_all": records(main={**main, "pass_all": False}),
            "main another table digest": records(main={**main, "table": {**main["table"], "sha256": "0" * 64}}),
            "main another table path": records(main={**main, "table": {**main["table"], "path": "/pscratch/x/t.json"}}),
            "main another producer": records(main={**main, "producer_commit": "e" * 40}),
            "main another class": records(main={**main, "class": "seeds"}),
            "main attempt rc 1": records(main={**main, "attempts": {"data_b1_j101": {**att, "rc": 1}}}),
            "main attempt checks fail": records(main={**main, "attempts": {"data_b1_j101": {**att, "checks": {"pass": False}}}}),
            "main a second attempt": records(main={**main, "attempts": {"data_b1_j101": att, "data_b2_j102": att}}),
            "repeat C-REPEAT fail": records(repeat={**rep, "c_repeat": {"pass": False}}),
            "repeat another plan": records(repeat={**rep, "plan": {"path": "/y", "sha256": "q" * 64}}),
        }
        two = records()
        two["main/task-1/arrays-run.json"] = two["main/task-0/arrays-run.json"]
        cases["a second task"] = two
        for what, files in cases.items():
            with self.subTest(what=what):
                with self.assertRaises(mt.Refused):
                    build(fetched(files))
        raw = fetched()
        for what, bad in {"a smoke PW": raw.replace(PWABS.encode(), PWABS.replace("arraysa-setA", "debug-arraysa-setA").encode()),
                          "a tampered block": raw.replace(b'"verdict": "PASS"', b'"verdict": "PASS" ', 1),
                          "a block printed twice": raw + raw[raw.index(b"== FILE main/task-0/arrays-run.json"):],
                          "a second PW line": raw + b"host=x start=y PW=" + PWABS.encode() + b"\n",
                          "a truncated block": raw[:raw.index(b"== FILE main/task-0/data_b1_j101/run.json") + 120]}.items():
            with self.subTest(what=what):
                with self.assertRaises(mt.Refused):
                    build(bad)

    def test_a_forged_header_inside_a_dumped_file_is_its_bytes_not_a_block(self):
        files = records()
        forged = records(run=run_doc(verdict="FAIL"))["main/task-0/data_b1_j101/run.json"]
        files["logs/ensarra_main_set_1_0.out"] = (f"== FILE main/task-0/data_b1_j101/run.json sha256={sha(forged)} "
                                                  f"bytes={len(forged)}\n").encode() + forged
        table, _ = build(fetched(files))
        self.assertEqual(table["validations"]["setA"]["done"], f"{VAL_DIR}/ensemble_data.done")

    def test_the_real_universes_fetch_parses_byte_exactly(self):
        """the committed universes production fetch (arrays-a-run-20261211): every block at its header's bytes and sha"""
        rel = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-run-20261211/"
               "fetch-20261211T051000Z/s.out")
        try:
            raw = show(rel)
        except subprocess.CalledProcessError:
            self.skipTest(f"{rel} is not at {BASE}")
        blocks = mt.fetch_blocks(raw, rel)
        self.assertEqual(len(blocks), raw.count(b"\n== FILE "))
        self.assertIn("main/task-0/arrays-run.json", blocks)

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


class Driver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not MISSING:
            cls.table, cls.files = build()

    def setUp(self):
        need_history(self)
        self.tmp = tempfile.TemporaryDirectory()
        self.w = Path(self.tmp.name)
        for rel, text in self.files.items():
            (self.w / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.w / rel).write_text(text)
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

    def test_check_table_refuses(self):
        def bad(fn):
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

        def validation_moved(t):                        # another PW's done marker, coherently
            d = "/pscratch/sd/j/josephrb/ensemble-other-20261215T000000Z/main/task-0/data_b1_j101/ensemble_data.done"
            old = t["validations"]["setA"]["done"]
            t["validations"]["setA"]["done"] = d
            every(t, lambda m: m["cmd"].__setitem__(m["cmd"].index(old), d))

        def extra_read(t):
            every(t, lambda m: m["reads"].update({"/pscratch/sd/j/josephrb/eav139-b1-run2/out/extra.npy": "0" * 64}))

        def writer_other(t):
            every(t, lambda m: m["cmd"].__setitem__(m["cmd"].index("--writer") + 1, "s5p_universe"))

        cases = {
            "a plain ensemble_data cmd": lambda t: m0(t).update(cmd=[f"{{W}}/{mt.mpt.WRAPPER}", *m0(t)["cmd"][7:]]),
            "the fix-validation head": lambda t: m0(t)["cmd"].__setitem__(1, "--fix-validation"),
            "another fix digest": lambda t: m0(t)["cmd"].__setitem__(5, "0" * 64),
            "another fix path": lambda t: m0(t)["cmd"].__setitem__(3, "{W}/other.json"),
            "a second --": lambda t: m0(t)["cmd"].extend(["--", "--writer"]),
            "the wrapper path after the head": lambda t: m0(t)["cmd"].insert(7, f"{{W}}/{mt.mpt.WRAPPER}"),
            "the fix record unpinned": lambda t: m0(t)["inputs_sha256"].pop(mt.FIX_FILES),
            "the table's fix record dropped": lambda t: t.pop("fix"),
            "the fix replaced coherently": fix_moved,
            "anchors": lambda t: t.update(anchors={"members": [], "roster": {}}),
            "another validation set": lambda t: t["validations"].update(flux=t["validations"]["setA"]),
            "a member on another validation": lambda t: m0(t).update(validation="flux"),
            "the validation moved coherently": validation_moved,
            "another code set": lambda t: m0(t).update(code_sha256={**m0(t)["code_sha256"], "nd-unfolding/x.py": "0" * 64}),
            "the code set shortened coherently": code_short,
            "a reference": lambda t: m0(t).update(reference="/pscratch/x.npz", reference_sha256="0" * 64),
            "49 members": lambda t: t["members"].pop(),
            "members out of order": lambda t: t["members"].reverse(),
            "another validation digest in a cmd": lambda t: m0(t)["cmd"].__setitem__(
                m0(t)["cmd"].index("--expect-validation-sha256") + 1, "0" * 64),
            "every --writer another": writer_other,
            "an extra read under an allowed root": extra_read,
            "another input root list": lambda t: t.update(input_roots=[*t["input_roots"], "/pscratch/sd/j/josephrb/x"]),
            "the table step without --make-table": lambda t: t["table"]["cmd"].remove("--make-table"),
        }
        other = f"{REL}/tables/rosters/setA-139-other.tsv"           # the same roster bytes at another path
        (self.w / other).write_bytes((self.w / mt.ROSTER_SA139).read_bytes())

        def roster_moved(t):
            t["roster"]["path"] = other
            for m in ms(t):
                m["cmd"][m["cmd"].index(f"{{W}}/{mt.ROSTER_SA139}")] = f"{{W}}/{other}"
                m["inputs_sha256"][other] = m["inputs_sha256"].pop(mt.ROSTER_SA139)
        cases["the roster moved coherently"] = roster_moved
        for what, fn in cases.items():
            with self.subTest(what=what):
                with self.assertRaises(ra.Refused):
                    ra.check_table(bad(fn), CLS, self.w)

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
