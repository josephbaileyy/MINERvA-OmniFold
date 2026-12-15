#!/usr/bin/env python3
"""Tests of class setA139, set A's DEF 139 production (DIR-RULING-SETA139-SCOPE-20261215 (a); local, no NERSC).
Run: python3 -B tests/test_setA139.py

The class has NO committed table: it waits on the committed fetch of the setA fix validation's PASS (the director,
2026-12-15). So every test here builds the table from a SYNTHETIC validation fetch, injected where the generator reads
the fetch (``mpt.show`` for that one path); every other input is the REAL repository's history (ARRAYSA_TABLES_REPO, else
this checkout's top level) at BASE, as test_universes139.py reads it. Expected values are computed here from committed
records, independently of the code under test:

* Members: the 50 C_stat set A rows of the frozen release manifest, data_b{b}_j{100+b}, each from s2-num-tasks line
  6 + (b - 1) // 5, its argv the line's with --pairs cut to b:100+b and every input re-pointed to the ONE v2 npz and the
  ONE designated dump, pinned at inputs-139.json's entries (looked up here by name).
* Roster: one ensemble-roster/1 row per member, (139, C_stat set A, s5p_numerics, name, sha256 of its argv.json).
* Cmd: ens_data_fix.py --reference-free on fix-files-ki113.json at its sha256, then ensemble_data at DEF 139,
  reference-free on inputs-139, the roster and the validation's done marker at its digest; code_sha256 is the
  validation's executed set.
* Validation: each field the wrapper's validation_code and ens_data_fix's swap 6 read is checked; one wrong field refuses.
* Driver: check_table passes the built table and refuses a cmd without the fix head, with another fix digest, with a
  second "--", a table with anchors, another validation set, a member on another validation or code set.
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
from contextlib import redirect_stdout
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PKG_DIR))
import make_arrays_a_tables as mt  # noqa: E402
import run_arrays_a as ra  # noqa: E402

CLS = "setA139"
P2 = "1a08792570e688c0ff428a5d0c57848559b49531"            # P'' (PTAG producer-abdc88c5-ki113)
BASE = "106687a61144ac7f0d430f88d4745fda12db5364"          # #2190's head: inputs-139, fix record, task lines, roster
_ENV = os.environ.get("ARRAYSA_TABLES_REPO")
REPO = Path(_ENV) if _ENV else Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=PKG_DIR,
                                                   capture_output=True, text=True).stdout.strip() or ".")
REL = PKG_DIR.relative_to(PKG_DIR.parents[6]).as_posix()
FETCH = f"{REL}/tables/validation-fetch-SYNTHETIC.txt"
VAL_DIR = "/pscratch/sd/j/josephrb/ensemble-arraysa-setA-20261215T000000Z/main/data_b1_j101"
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


def run_doc(**over):
    """A setA fix validation run.json as ens_data_fix writes one; ``over`` replaces top-level or C-BIND fields."""
    fix, fsha = fix_doc()
    setA = json.loads((PKG_DIR / "tables" / "arrays-a-setA.json").read_text())["members"][0]
    deploy = "/pscratch/sd/j/josephrb/ensemble-arraysa-setA-20261215T000000Z/deploy/producer-" + P2
    code = {f"{deploy}/{k}": v for k, v in setA["code_sha256"].items()}
    bind = {"pass": True, "kind": "fix-validation",
            "fix": {"sha256": fsha, "pr": fix["pr"], "head": fix["head"], "files": fix["files"]},
            "completeness_check": {"argv_sha256": "a" * 64}}
    bind.update(over.pop("bind", {}))
    release = [l.split("\t") for l in show(RELEASE).decode().splitlines()]
    col = {k: release[0].index(k) for k in ("file_name", "content", "sha256", "location")}
    [ref] = [r for r in release[1:] if r[col["file_name"]] == "data_b1_j101.npz" and r[col["content"]] == "fine-grid unfold"]
    run = {"verdict": "PASS", "mode": "reproduction", "definition": "135", "writer": "s5p_numerics",
           "reference": "/pscratch/sd/j/josephrb/x/stage/" + ref[col["file_name"]], "reference_sha256": ref[col["sha256"]],
           "reference_code_sha256": {Path(k).name: v for k, v in code.items()},
           "data_classes": ["C_stat set A"], "task_argv_sha256": "a" * 64, "controls": {"C-BIND": bind},
           "wrapper_code_sha256": digests(), "code": code}
    run.update(over)
    return run


def digests():
    """ens_data_fix's wrapper_code_digests at BASE, computed here from the committed files."""
    out = {Path(p).name: sha(show(p)) for p in ("nd-unfolding/ensemble/ensemble_data.py",
                                                "nd-unfolding/ensemble/ensemble_common.py")}
    names = subprocess.run(["git", "-C", str(REPO), "ls-tree", "--name-only", BASE, "nd-unfolding/ensemble/fixval/"],
                           capture_output=True, text=True, check=True).stdout.split()
    out.update({f"fixval/{Path(p).name}": sha(show(p)) for p in names if p.endswith(".py")})
    return out


def fetch_text(run=None, done=None, extra=""):
    run_t = json.dumps(run if run is not None else run_doc(), indent=1, sort_keys=True)
    done_t = json.dumps(done if done is not None else
                        {"schema": "ensemble-data/1", "verdict": "PASS", "products": {"run.json": sha(run_t)}},
                        indent=1, sort_keys=True)
    blocks = [(f"{VAL_DIR}/ensemble_data.done", done_t), (f"{VAL_DIR}/run.json", run_t)]
    return "".join(f"== FILE {p} sha256={sha(t)} bytes={len(t.encode())}\n{t}\n" for p, t in blocks) + extra


def build(text=None):
    real = mt.mpt.show

    def fake(repo, commit, path, binary=False):
        if path == FETCH:
            t = text if text is not None else fetch_text()
            return t.encode() if binary else t
        return real(repo, commit, path, binary=binary)
    with unittest.mock.patch.object(mt.mpt, "show", fake):
        return mt.build_setA139(str(REPO), BASE, P2, validation_fetch=FETCH)


class Builder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not MISSING:
            cls.table, cls.files = build()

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

    def test_the_roster_is_one_row_per_member_at_its_argv_digest(self):
        want = "# ensemble-roster/1\ndefinition\tclass\twriter\tstem\ttask_argv_sha256\n" + "".join(
            f"139\tC_stat set A\ts5p_numerics\t{m['name']}\t{sha(self.files[mt.ATT_SA139 + '/' + m['name'] + '/argv.json'])}\n"
            for m in self.table["members"])
        self.assertEqual(self.files[mt.ROSTER_SA139], want)
        self.assertEqual(self.table["roster"], {"path": mt.ROSTER_SA139, "sha256": sha(want)})

    def test_each_cmd_runs_the_fix_reference_free_head_then_def_139(self):
        fix_raw = show(mt.FIX_FILES)
        run = run_doc()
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
                done_t = json.dumps({"schema": "ensemble-data/1", "verdict": "PASS",
                                     "products": {"run.json": sha(json.dumps(run, indent=1, sort_keys=True))}},
                                    indent=1, sort_keys=True)
                self.assertEqual(tail[tail.index("--expect-validation-sha256") + 1], sha(done_t))
                self.assertEqual(tail[tail.index("--roster") + 1], f"{{W}}/{mt.ROSTER_SA139}")
                self.assertEqual(tail[tail.index("--input-manifest") + 1], f"{{W}}/{INPUTS139}")
                self.assertNotIn("--reference", tail)
                self.assertEqual(m["inputs_sha256"][mt.FIX_FILES], sha(fix_raw))
                self.assertEqual(m["code_sha256"], self.table["validations"]["setA"]["executed"])
                self.assertEqual(ra.cmd_roots(cmd), list(mt.SA139_INPUT_ROOTS))

    def test_the_executed_set_is_repo_relative_and_P2s(self):
        ex = self.table["validations"]["setA"]["executed"]
        setA = json.loads((PKG_DIR / "tables" / "arrays-a-setA.json").read_text())["members"][0]["code_sha256"]
        self.assertEqual(ex, dict(sorted(setA.items())))
        for path, digest in ex.items():
            self.assertEqual(sha(show(path, P2)), digest)

    def test_each_wrong_validation_field_refuses(self):
        fix, _ = fix_doc()
        cases = {
            "verdict": run_doc(verdict="FAIL"), "mode": run_doc(mode="reference-free"),
            "definition": run_doc(definition="139"), "writer": run_doc(writer="s5p_universe"),
            "class": run_doc(data_classes=["C_seed"]), "class list": run_doc(data_classes=["C_stat set A", "C_seed"]),
            "C-BIND": run_doc(bind={"pass": False}), "kind": run_doc(bind={"kind": "c-bind"}),
            "fix digest": run_doc(bind={"fix": {**run_doc()["controls"]["C-BIND"]["fix"], "sha256": "0" * 64}}),
            "fix files": run_doc(bind={"fix": {**run_doc()["controls"]["C-BIND"]["fix"], "files": {}}}),
            "argv snapshot": run_doc(bind={"completeness_check": {"argv_sha256": "b" * 64}}),
            "no argv snapshot": run_doc(bind={"completeness_check": {}}, task_argv_sha256=None),
            "wrapper": run_doc(wrapper_code_sha256={**digests(), "ensemble_data.py": "0" * 64}),
            "no fixval wrapper": run_doc(wrapper_code_sha256={k: v for k, v in digests().items()
                                                              if not k.startswith("fixval/")}),
            "executed not P2's": run_doc(code={**run_doc()["code"],
                                               next(iter(run_doc()["code"])): "0" * 64}),
            "no executed set": run_doc(code={}),
            "another reference": run_doc(reference="/pscratch/x/data_b2_j102.npz"),
            "the reference at another digest": run_doc(reference_sha256="0" * 64),
            "no reference": run_doc(reference=None),
            "no reference code set": run_doc(reference_code_sha256={}),
            "a reference code digest not hex": run_doc(reference_code_sha256={"s5p_numerics.py": "x"}),
            "reference code under paths only": run_doc(reference_code_sha256={"nd-unfolding/s5p_numerics.py": "0" * 64}),
        }
        for what, run in cases.items():
            with self.subTest(what=what):
                with self.assertRaises(mt.Refused):
                    build(fetch_text(run=run))

    def test_the_done_marker_and_fetch_shape_refuse(self):
        run = run_doc()
        run_t = json.dumps(run, indent=1, sort_keys=True)
        cases = {
            "done not PASS": fetch_text(done={"schema": "ensemble-data/1", "verdict": "FAIL",
                                              "products": {"run.json": sha(run_t)}}),
            "done names another run.json": fetch_text(done={"schema": "ensemble-data/1", "verdict": "PASS",
                                                            "products": {"run.json": "0" * 64}}),
            "done schema": fetch_text(done={"schema": "x", "verdict": "PASS", "products": {"run.json": sha(run_t)}}),
            "a second main marker": fetch_text(extra=fetch_text().replace(VAL_DIR, VAL_DIR.replace("T000000Z", "T000001Z"))),
            "no marker": "",
            "a repeat marker only": fetch_text().replace("/main/", "/repeat/"),
            "a tampered block": fetch_text().replace('"verdict": "PASS"', '"verdict": "PASS" ', 1),
        }
        for what, text in cases.items():
            with self.subTest(what=what):
                with self.assertRaises(mt.Refused):
                    build(text)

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
        for rel in (INPUTS139, mt.FIX_FILES):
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

    def test_check_table_passes_the_built_table(self):
        members = ra.check_table(copy.deepcopy(self.table), CLS, self.w)
        self.assertEqual([m["name"] for m in members], [f"data_b{b}_j{100 + b}" for b in range(1, 51)])

    def test_check_table_refuses(self):
        def bad(fn):
            t = copy.deepcopy(self.table)
            fn(t)
            return t
        m0 = lambda t: t["members"][0]                                              # noqa: E731
        cases = {
            "a plain ensemble_data cmd": lambda t: m0(t).update(cmd=[f"{{W}}/{mt.mpt.WRAPPER}", *m0(t)["cmd"][7:]]),
            "the fix-validation head": lambda t: m0(t)["cmd"].__setitem__(1, "--fix-validation"),
            "another fix digest": lambda t: m0(t)["cmd"].__setitem__(5, "0" * 64),
            "another fix path": lambda t: m0(t)["cmd"].__setitem__(3, "{W}/other.json"),
            "a second --": lambda t: m0(t)["cmd"].extend(["--", "--writer"]),
            "the wrapper path after the head": lambda t: m0(t)["cmd"].insert(7, f"{{W}}/{mt.mpt.WRAPPER}"),
            "the fix record unpinned": lambda t: m0(t)["inputs_sha256"].pop(mt.FIX_FILES),
            "the table's fix record dropped": lambda t: t.pop("fix"),
            "anchors": lambda t: t.update(anchors={"members": [], "roster": {}}),
            "another validation set": lambda t: t["validations"].update(flux=t["validations"]["setA"]),
            "a member on another validation": lambda t: m0(t).update(validation="flux"),
            "another code set": lambda t: m0(t).update(code_sha256={**m0(t)["code_sha256"], "nd-unfolding/x.py": "0" * 64}),
            "a reference": lambda t: m0(t).update(reference="/pscratch/x.npz", reference_sha256="0" * 64),
            "49 members": lambda t: t["members"].pop(),
            "another validation digest in a cmd": lambda t: m0(t)["cmd"].__setitem__(
                m0(t)["cmd"].index("--expect-validation-sha256") + 1, "0" * 64),
        }
        for what, fn in cases.items():
            with self.subTest(what=what):
                with self.assertRaises(ra.Refused):
                    ra.check_table(bad(fn), CLS, self.w)

    def test_census_pins_the_validation_marker_and_both_reads(self):
        pins = ra.census_pins(self.table["members"], [], self.table["validations"])
        v = self.table["validations"]["setA"]
        self.assertEqual(pins.pop(v["done"]), v["sha256"])
        self.assertEqual(pins, self.table["members"][0]["reads"])


if __name__ == "__main__":
    unittest.main()
