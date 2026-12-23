#!/usr/bin/env python3
"""Tests of classes laterals139 and periods139, the rebind classes (DIR-RULING-INPUTS-139-REBIND-20261216,
DIR-RULING-PERIODS-P-VALIDATION-20261216; local, no NERSC). Run: python3 -B tests/test_rebind139_classes.py

Neither class has a committed table: each waits on the committed stage-1 fetch (its inputs-139-rebind.json), and
periods139 also on P's committed p-only fetch. So the tests build each table from:

* a SYNTHETIC inputs-139-rebind.json, built by the REAL make_inputs_139_rebind.py over the synthetic stage-1 fetch
  that test_inputs_139_rebind.py makes from the real stage-1 table;
* for periods, a SYNTHETIC P p-only PW put through the REAL fetch_f.sh. Only the PW is moved from a temporary root
  to /pscratch/sd/j/josephrb, in the FILE header lines, where the PW will live.

Both are injected where the generator reads the committed files (``mpt.show`` for those paths only). Every other
input is the REAL repository's history at BASE (main at the stage-1 GO). laterals' validation is section 8 run 3's
COMMITTED fetch, read at its pin. Expected values are computed here from committed records, independently of the code
under test:

* laterals139: the 10 members are the task lines s3-latunfold-tasks.tsv:2-11, each named <tag>_b-_j-. Each argv is
  the task line's, with --npz and --bkg re-pointed to the manifest's patched v2 npz and rebound background, both at
  their manifest pins, and --out at $OUT/product. The code set is run 3's executed set, and the validation is the done
  marker run 3's fetch dumps for BeamAngleX_0.
* periods139: the 33 members are the C_PL,5D fine-grid rows except 5b_ALL (PA, PB and PC, each the period plus 10
  bootstraps), in one table group per period. The one anchor is 5b_ALL on U-B lane 0's dump and background, C-BIND
  against U-B's 1065176a. The validation is P's mP marker, and one wrong run.json field refuses.
* Driver: check_table passes both tables, naming the independently listed members. check_rebind139 refuses each
  class-defining value replaced: the validation's fetch, done marker, run.json fields, executed and reference code;
  the rebind manifest (26 entries, ONE PW, stage 1's pins, receipts, inputs-139.json unchanged); each member's
  re-pointed pair, reads, --out, template (every other argv token, pinned by a digest this file recomputes from the
  task lines and from final-members' mP argv), cmd, code set and input_roots; periods139's anchor. dump_tables_139
  and check_anchors_139 refuse their forgeries on these classes' tables.
* EvidenceBlock: check_packing's evidence_block reads both real fetches and refuses a header printed twice, a forged
  header for another path that swallows the real one, a mid-line header, a bad body, a header forged in an unescaped
  tail for a file the PW lacks, and a MANIFEST row that is absent, repeated or at another digest.
"""
import copy
import hashlib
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

PKG_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PKG_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(PKG_DIR.parent / "inputs-139-rebind-20261216"))
import make_arrays_a_tables as mt  # noqa: E402
import run_arrays_a as ra  # noqa: E402
import test_arrays_a_scripts as tas  # noqa: E402  (find/stat shims)
import test_inputs_139_rebind as ti  # noqa: E402  (the synthetic stage-1 fetch and manifest)

BASE = "9c6d41d925a720be222ed22503e3ec1559b7f700"          # #2226's merge: the stage-1 GO's M
PRODUCERS = ("c1cba7bfb214a82abde5580c72c9ef3c4704e73f", "2c96065956d59b29a1ec0e7c611d52536f92a785")
_ENV = os.environ.get("ARRAYSA_TABLES_REPO")
REPO = Path(_ENV) if _ENV else Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=PKG_DIR,
                                                   capture_output=True, text=True).stdout.strip() or ".")
PS = "/pscratch/sd/j/josephrb/"
# the manifest builder reads committed blobs with `git -C <its dir>`: point it at the REAL repository's copy of its dir,
# as the generator's reads are, so a mutant copy (one commit, no binding-2 receipts) builds the same manifest
ti.mk.HERE = REPO / f"{mt.ENS}/inputs-139-rebind-20261216"
FM = f"{mt.ENS}/final-members-20261210"
PFETCH = f"{FM}/p-only-run/fetch-20261217T100000Z/s.out"   # a SYNTHETIC fetch at P's p-only fetch path
PW_P = "ensemble-final-ponly-20261211"
VAL_P = f"{PS}{PW_P}/main/mP"
LAT_DONE = f"{PS}ensemble-latredump-20261210b/main/BeamAngleX_0/ensemble_data.done"
#: U-B lane 0's C-ANCHOR values (its steps.json verify row, rerun-bkg_ALL output and RESULTS manifest row)
UB_NPZ = (f"{PS}eav139-b3-p3/b5/out/b5_ALL_v2.npz", "68635d041220c3e910f5ff191f85467d2a3fefe584aac170686ff369a2400aad")
UB_BKG = (f"{PS}eav139-u1b/lane0/out/bkg_ALL/lat_ALL_bkg.npz",
          "44af64c8927a4f7d7dae64b4afadeddc101fcd70b40c2fbeec36557a9f6243df")
UB_REF = (f"{PS}eav139-u1b/lane0/out/unf_ALL/5b_ALL_b-_j-.npz",
          "1065176a8241d47d76551157d79d9847c4e8889770770b69901dc22453a27e58")
PERIOD_NAMES = [f"5b_{P}_b{b}_j-" for k, P in enumerate(("PA", "PB", "PC"), start=1)
                for b in ["-", *(str(1000 * k + i) for i in range(1, 11))]]


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def has_commit(c):
    return subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", f"{c}^{{commit}}"],
                          capture_output=True).returncode == 0


MISSING = [c for c in (BASE, *PRODUCERS) if not has_commit(c)]


def need_history(case):
    if MISSING and _ENV:
        case.fail(f"ARRAYSA_TABLES_REPO={_ENV} lacks {MISSING}")
    if MISSING:
        case.skipTest(f"{REPO} lacks {MISSING}")


def show(path, commit=BASE):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{commit}:{path}"], capture_output=True, check=True).stdout


def header_block(raw, path):
    """The test's own reader: the ONE ``== FILE <path> sha256= bytes=`` line and the bytes it announces."""
    heads = [m for m in re.finditer(rb"(?m)^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=([0-9]+)\n", raw)
             if m[1].decode() == path]
    assert len(heads) == 1, (path, len(heads))
    body = raw[heads[0].end():heads[0].end() + int(heads[0][3])]
    assert sha(body) == heads[0][2].decode()
    return body


def rebind_manifest():
    raw = ti.make_fetch(ti.table())
    return raw, ti.mk.dump(ti.build_with(raw)).encode()


STAGE1_RAW, MANIFEST = (None, None) if MISSING else rebind_manifest()
ENTRIES = {} if MISSING else {e["name"]: e for e in json.loads(MANIFEST)["inputs"]}


def entry(suffix):
    [hit] = [e for n, e in ENTRIES.items() if n.endswith(suffix)]
    return PS + hit["name"] if not hit["name"].startswith("/") else hit["name"], hit["sha256"]


def p_code():
    """P's executed code set: final-members' committed period attempt mP, at the 5B deploy."""
    return json.loads(show(f"{FM}/tables/period-members.json"))["attempts"][0]["code_sha256"]


def p_run(**over):
    wrap = {Path(p).name: sha(show(p)) for p in (mt.mpt.WRAPPER, mt.COMMON)}
    doc = {"verdict": "PASS", "mode": "reproduction", "controls": {"C-BIND": {"pass": True}}, "definition": "135",
           "writer": "s5p_numerics", "data_classes": ["C_PL,5D"], "wrapper_code_sha256": wrap,
           "code": {f"{PS}{PW_P}/deploy/producer-{PRODUCERS[1]}/{k}": v for k, v in p_code().items()},
           # as a real record holds it (run 3's): the reference code by .py basename, plus non-code candidate keys
           "reference_code_sha256": {"candidate": "R", **{Path(k).name: v for k, v in p_code().items()
                                                           if k.endswith(".py")}}}
    doc.update(over)
    return doc


def p_files(run=None, done=None):
    run_b = run if isinstance(run, bytes) else json.dumps(p_run() if run is None else run, indent=1).encode()
    done_doc = {"schema": "ensemble-data/1", "verdict": "PASS", "products": {"run.json": sha(run_b)}}
    done_b = json.dumps(done_doc if done is None else done).encode()
    return {"main/mP/run.json": run_b, "main/mP/ensemble_data.done": done_b,
            "main/mP/SHA256SUMS": f"{sha(run_b)}  run.json\n".encode(),
            "main/logs/mP.err": b"== FILE a forged header in a log tail sha256=0 bytes=1\nok\n"}


def p_fetched(files=None):
    """The REAL fetch_f.sh, kind p-only, on a PW holding ``files``; its PW moved to /pscratch/sd/j/josephrb."""
    files = p_files() if files is None else files
    d = Path(tempfile.mkdtemp(prefix="per139-fetch-")).resolve()
    try:
        src = (REPO / FM / "fetch_f.sh").read_text()
        old = f"p-only) PW={PS}{PW_P} ;;"
        assert src.count(old) == 1
        (d / "fetch.sh").write_text(src.replace(old, f"p-only) PW={d}/ps/{PW_P} ;;"))
        (d / "find.py").write_text(tas.FIND_SHIM)
        tas.fake_bin(d, "find", f'exec {sys.executable} {d}/find.py "$@"')
        tas.fake_bin(d, "stat", '/usr/bin/stat --version >/dev/null 2>&1 && exec /usr/bin/stat "$@"\n'
                                '[ "$1" = -c ] && [ "$2" = %s ] && exec /usr/bin/stat -f %z "$3"\n'
                                '[ "$1" = -c ] && [ "$2" = %h ] && exec /usr/bin/stat -f %l "$3"; exit 1')
        tas.fake_bin(d, "sacct", 'echo "JobID|JobName|State"; echo "102|enspilotfo_main|COMPLETED"')
        tas.fake_bin(d, "hostname", "echo login01")
        pw = d / "ps" / PW_P
        for rel, b in files.items():
            (pw / rel).parent.mkdir(parents=True, exist_ok=True)
            (pw / rel).write_bytes(b)
        (pw / "main.jobid").write_text("102\n")
        r = subprocess.run(["bash", str(d / "fetch.sh"), "fetch", "p-only"], capture_output=True,
                           env=dict(os.environ, PATH=f"{d}/bin:/usr/bin:/bin:/sbin"), timeout=60, stdin=subprocess.DEVNULL)
        assert r.returncode == 0, r.stdout[-800:] + r.stderr
        tmp = f"== FILE {d}/ps/".encode()
        assert r.stdout.count(tmp) == 3
        return r.stdout.replace(tmp, f"== FILE {PS}".encode())
    finally:
        shutil.rmtree(d)


def injected(extra):
    real = mt.mpt.show

    def fake(repo, commit, path, binary=False):
        d = {mt.RB_INPUTS: MANIFEST, ti.FETCH: STAGE1_RAW, **extra}.get(path)
        if d is not None:
            return d if binary else d.decode()
        return real(repo, commit, path, binary=binary)
    return unittest.mock.patch.object(mt.mpt, "show", fake)


def build_lat():
    with injected({}):
        return mt.build_laterals139(str(REPO), BASE, PRODUCERS[0])


def build_per(raw=None, fetch=PFETCH, fetch_sha=None):
    raw = p_fetched() if raw is None else raw
    with injected({fetch: raw}):
        return mt.build_periods139(str(REPO), BASE, PRODUCERS[1],
                                   f"{fetch}:{sha(raw) if fetch_sha is None else fetch_sha}")


class Laterals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not MISSING:
            cls.table, cls.files = build_lat()

    def setUp(self):
        need_history(self)

    def test_the_members_are_the_135_task_lines_re_pointed_to_the_rebind_manifest(self):
        lines = show(mt.LAT_TASKS).decode().splitlines()[1:11]
        self.assertEqual(len(self.table["members"]), 10)
        for line, m in zip(lines, self.table["members"]):
            toks = line.split("\t")
            argv = toks[2:]
            tag = argv[argv.index("--tag") + 1]
            E = tag[len("lat_"):]
            self.assertEqual(m["name"], f"{tag}_b-_j-")
            npz, bkg = entry(f"/lat_{E}_v2.npz"), entry(f"/out/{E}/lat_{E}_bkg.npz")
            self.assertTrue(bkg[0].startswith(PS + ti.PW + "/out/"), bkg)
            want = list(argv)
            for opt, val in (("--npz", npz[0]), ("--bkg", bkg[0]), ("--expect-npz-sha256", npz[1]),
                             ("--expect-bkg-sha256", bkg[1]), ("--out", "$OUT/product")):
                want[want.index(opt) + 1] = val
            self.assertEqual(m["producer_argv"], want)
            self.assertEqual(m["reads"], {npz[0]: npz[1], bkg[0]: bkg[1]})
            self.assertEqual(m["producer_commit"], PRODUCERS[0])
            argv_rel = f"{mt.ATT_LAT139}/{m['name']}/argv.json"
            self.assertEqual(json.loads(self.files[argv_rel]), want)

    def test_the_roster_is_one_row_per_member_at_its_argv_digest(self):
        rows = self.files[mt.ROSTER_LAT139].splitlines()
        want = [("139", "laterals", "s5p_numerics", m["name"], sha(self.files[f"{mt.ATT_LAT139}/{m['name']}/argv.json"]))
                for m in self.table["members"]]
        self.assertEqual(rows[:2], ["# ensemble-roster/1", "definition\tclass\twriter\tstem\ttask_argv_sha256"])
        self.assertEqual([tuple(r.split("\t")) for r in rows[2:]], want)
        self.assertEqual(self.table["roster"]["sha256"], sha(self.files[mt.ROSTER_LAT139]))

    def test_the_validation_and_code_set_are_section_8_run_3s(self):
        raw = show(mt.LAT_VAL_FETCH)
        self.assertEqual(sha(raw), "daa668879b02ea9785b41ed28bd2b646dbe8f1f7ae2fe05ed99e79a347174015")
        done = header_block(raw, LAT_DONE)
        run = json.loads(header_block(raw, LAT_DONE.replace("ensemble_data.done", "run.json")))
        code = {re.sub(r"^/pscratch/\S+/deploy/producer-[0-9a-f]{40}/", "", k): v for k, v in run["code"].items()}
        [v] = self.table["validations"].values()
        self.assertEqual((v["done"], v["sha256"], v["fetch"]), (LAT_DONE, sha(done), mt.LAT_VAL_FETCH))
        self.assertEqual(v["executed"], code)
        for m in self.table["members"]:
            self.assertEqual(m["code_sha256"], code)

    def test_one_table_group_per_member_on_its_own_npz(self):
        groups = self.table["tables"]
        self.assertEqual([g["members"] for g in groups], [[m["name"]] for m in self.table["members"]])
        self.assertEqual(len({g["path"] for g in groups}), 10)

    def test_the_builder_refuses_another_producer(self):
        with injected({}), self.assertRaisesRegex(mt.Refused, "producer"):
            mt.build_laterals139(str(REPO), BASE, PRODUCERS[1])

    def test_a_task_line_whose_tag_is_not_its_endpoints_refuses(self):
        lines = show(mt.LAT_TASKS).decode().split("\n")
        assert "\t--tag\tlat_BeamAngleX_0\t" in lines[1]
        lines[1] = lines[1].replace("\t--tag\tlat_BeamAngleX_0\t", "\t--tag\tlat_BeamAngleX_9\t")
        with injected({mt.LAT_TASKS: "\n".join(lines).encode()}), \
                self.assertRaisesRegex(mt.Refused, "central unfold"):
            mt.build_laterals139(str(REPO), BASE, PRODUCERS[0])

    def test_the_manifest_must_hold_the_stage1_tables_pins_and_receipts(self):
        doc = json.loads(MANIFEST)
        patched = next(e for e in doc["inputs"] if not e["name"].startswith(ti.PW + "/"))
        rebound = next(e for e in doc["inputs"] if e["name"].startswith(ti.PW + "/"))

        def edited(entry, **over):
            d = copy.deepcopy(doc)
            next(e for e in d["inputs"] if e["name"] == entry["name"]).update(over)
            return ti.mk.dump(d).encode()
        cases = {   # an entry off the stage-1 table's pin, with a receipt that holds the off-pin digest
                 "at the table's pin": ({mt.RB_INPUTS: edited(patched, sha256="1" * 64, receipt="fake/r1.txt"),
                                          "fake/r1.txt": b"1" * 64 + b"\n"}),
                 # an entry whose receipt does not hold its digest
                 "does not hold": ({mt.RB_INPUTS: edited(rebound, receipt="fake/r2.txt"), "fake/r2.txt": b"nothing\n"}),
                 # the stage-1 table at other bytes
                 "is not the stage-1 table": ({mt.RB_TABLE: show(mt.RB_TABLE) + b"\n"})}
        for why, extra in cases.items():
            with self.subTest(why=why), injected(extra), self.assertRaisesRegex(mt.Refused, why):
                mt.build_laterals139(str(REPO), BASE, PRODUCERS[0])

    def test_repoint_changes_only_the_five_options(self):
        argv = ["--tag", "t", "--npz", "a", "--expect-npz-sha256", "b", "--bkg", "c", "--expect-bkg-sha256", "d",
                "--out", "e", "--iters", "5"]
        self.assertEqual(mt.repoint(argv, ("A", "B"), ("C", "D"), "w"),
                         ["--tag", "t", "--npz", "A", "--expect-npz-sha256", "B", "--bkg", "C", "--expect-bkg-sha256",
                          "D", "--out", "$OUT/product", "--iters", "5"])
        real = mt.set_option

        def also_tag(a, name, value):                   # a re-point that also touches another option's value
            real(a, name, value)
            a[1] = "t2"
        with unittest.mock.patch.object(mt, "set_option", also_tag), self.assertRaisesRegex(mt.Refused, "--tag"):
            mt.repoint(argv, ("A", "B"), ("C", "D"), "w")

    def test_the_plans_hold_under_their_caps(self):
        plan = json.loads((PKG_DIR / "plan.json").read_text())["classes"]
        for cls, n, per, conc, held, cap_h in (("laterals139", 10, 4, 3, 2.25, 2.5), ("periods139", 33, 11, 3, 3.9, 4.0)):
            p = plan[cls]
            n_tasks = -(-ra.CLASSES[cls]["n_members"] // p["members_per_task"])
            self.assertEqual((ra.CLASSES[cls]["n_members"], p["members_per_task"], n_tasks, p["array_max_concurrent"]),
                             (n, per, 3, conc))
            got = ra.cap.cap_gate(n_tasks, p["time_limit"], p["repeat_time_limit"], p["first_time_limit"],
                                  p["reservation_node_h"], p["cap_node_h"])
            self.assertAlmostEqual(got, held)
            self.assertEqual((p["cap_node_h"], p["reservation_node_h"]), (cap_h, cap_h))
        self.assertEqual(plan["laterals139"]["basis"], {"path": mt.LAT_VAL_FETCH, "sha256": sha(show(mt.LAT_VAL_FETCH))})


class Periods(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not MISSING:
            cls.raw = p_fetched()
            cls.table, cls.files = build_per(cls.raw)

    def setUp(self):
        need_history(self)

    def test_the_members_are_the_33_period_rows_in_one_group_per_period(self):
        names = [m["name"] for m in self.table["members"]]
        self.assertEqual(sorted(names), sorted(PERIOD_NAMES))
        groups = {g["member"]: g["members"] for g in self.table["tables"]}
        self.assertEqual(set(groups), {"b5_PA_v2", "b5_PB_v2", "b5_PC_v2", "b5_ALL_v2"})
        for P in ("PA", "PB", "PC"):
            self.assertEqual(sorted(groups[f"b5_{P}_v2"]), sorted(n for n in PERIOD_NAMES if n.startswith(f"5b_{P}_")))
        self.assertEqual(groups["b5_ALL_v2"], ["5b_ALL_b-_j-"])

    def test_each_member_reads_its_patched_v2_and_its_rebound_background(self):
        for m in self.table["members"]:
            P = m["name"].split("_")[1]
            npz, bkg = entry(f"/b5_{P}_v2.npz"), entry(f"/out/{P}/lat_{P}_bkg.npz")
            self.assertEqual(npz[0], f"{PS}eav139-b3-p3/b5/out/b5_{P}_v2.npz")
            self.assertEqual(m["reads"], {npz[0]: npz[1], bkg[0]: bkg[1]})
            argv = m["producer_argv"]
            self.assertEqual([argv[argv.index(o) + 1] for o in ("--npz", "--bkg", "--out")],
                             [npz[0], bkg[0], "$OUT/product"])
            self.assertEqual(m["producer_commit"], PRODUCERS[1])
            self.assertEqual(m["code_sha256"], p_code())

    def test_the_one_anchor_is_5b_ALL_on_ub_lane_0s_inputs_against_its_product(self):
        [a] = self.table["anchors"]["members"]
        argv = a["producer_argv"]
        self.assertEqual((a["name"], a["reference"], a["reference_sha256"]), ("5b_ALL_b-_j-", *UB_REF))
        self.assertEqual([argv[argv.index(o) + 1] for o in ("--npz", "--expect-npz-sha256", "--bkg",
                                                             "--expect-bkg-sha256", "--out")],
                         [*UB_NPZ, *UB_BKG, "$OUT/product"])
        self.assertEqual(a["read_pins"], {})

    def test_the_validation_is_ps_mP_marker_from_the_committed_fetch(self):
        [v] = self.table["validations"].values()
        self.assertEqual((v["done"], v["sha256"], v["fetch"], v["fetch_sha256"]),
                         (f"{VAL_P}/ensemble_data.done", sha(header_block(self.raw, f"{VAL_P}/ensemble_data.done")),
                          PFETCH, sha(self.raw)))
        self.assertEqual(v["executed"], p_code())

    def test_each_wrong_validation_field_refuses(self):
        cases = {"verdict": p_run(verdict="FAIL"), "mode": p_run(mode="production"),
                 "C-BIND": p_run(controls={"C-BIND": {"pass": False}}), "definition": p_run(definition="139"),
                 "writer": p_run(writer="s5p_universe"), "class": p_run(data_classes=["laterals"]),
                 "wrapper": p_run(wrapper_code_sha256={"ensemble_data.py": "0" * 64, "ensemble_common.py": "0" * 64})}
        code = dict(p_run()["code"])
        k = next(iter(code))
        code[k] = "0" * 64                  # the record agrees with itself; the producer's file is not that digest
        cases["executed"] = p_run(code=code, reference_code_sha256={**p_run()["reference_code_sha256"],
                                                                    Path(k).name: "0" * 64})
        for why, run in cases.items():
            with self.subTest(why=why), self.assertRaisesRegex(mt.Refused, "is not the executed" if why == "executed"
                                                               else f"'{why}'"):
                build_per(p_fetched(p_files(run=run)))
        with self.assertRaisesRegex(mt.Refused, "'done'"):      # a done marker that does not bind its run.json
            build_per(p_fetched(p_files(done={"schema": "ensemble-data/1", "verdict": "PASS", "products": {}})))
        with self.assertRaisesRegex(mt.Refused, "reference_code_sha256"):   # read 1 MINOR: the runtime's code pins
            build_per(p_fetched(p_files(run=p_run(reference_code_sha256={"candidate": "R"}))))
        partial = {k: v for k, v in p_run()["reference_code_sha256"].items() if k != "s5e_trace.py"}
        with self.assertRaisesRegex(mt.Refused, "code_pins module"):        # read 2: every module code_pins requires
            build_per(p_fetched(p_files(run=p_run(reference_code_sha256=partial))))
        with self.assertRaisesRegex(mt.Refused, "Expecting|JSON|decode"):   # read 2: a malformed record refuses
            build_per(p_fetched(p_files(run=b"{not json")))

    def test_a_fetch_that_failed_or_prints_a_header_twice_refuses(self):
        end = self.raw.rstrip(b"\n").rsplit(b"\n", 1)[-1]
        failed = self.raw[:len(self.raw.rstrip(b"\n")) - len(end)] + end.replace(b"rc=0", b"rc=3") + b"\n"
        error = self.raw.replace(b"== MANIFEST", b"FETCH-ERROR stat x\n== MANIFEST", 1)
        done = header_block(self.raw, f"{VAL_P}/ensemble_data.done")
        twice = self.raw.replace(b"== MANIFEST", f"== FILE {VAL_P}/ensemble_data.done sha256={sha(done)} bytes="
                                 f"{len(done)}\n".encode() + done + b"\n== MANIFEST", 1)
        # a header for another path whose byte count swallows the real marker, then a second marker after it
        head = f"== FILE {VAL_P}/ensemble_data.done sha256=".encode()
        i = self.raw.index(head)
        j = self.raw.index(b"\n", i) + 1 + len(done) + 1                # the real block, its trailing newline included
        inner = self.raw[i:j - 1]
        fake = f"== FILE {VAL_P}/notes.txt sha256={sha(inner)} bytes={len(inner)}\n".encode()
        swallowed = self.raw[:i] + fake + self.raw[i:j] + self.raw[j:]      # read 2: ONE copy, so the walk refuses
        for why, raw in (("rc=0", failed), ("FETCH-ERROR", error), ("not exactly one line", twice),
                         ("top-level blocks", swallowed)):
            with self.subTest(why=why), self.assertRaisesRegex(mt.Refused, why):
                build_per(raw)

    def test_the_tail_escapes_a_forged_header(self):
        self.assertIn(b"\n|== FILE a forged header in a log tail", self.raw)

    def test_the_validation_fetch_must_be_ps_committed_p_only_fetch(self):
        for vf in (None, f"{PFETCH}", f"{FM}/smoke-p-run/fetch-20261217T100000Z/s.out:{'0' * 64}"):
            with self.subTest(vf=vf), injected({}), self.assertRaisesRegex(mt.Refused, "--validation-fetch"):
                mt.build_periods139(str(REPO), BASE, PRODUCERS[1], vf)
        with self.assertRaisesRegex(mt.Refused, "is not 0{64}"):   # the fetch's bytes are not the named sha256
            build_per(self.raw, fetch_sha="0" * 64)
        with injected({}), self.assertRaisesRegex(mt.Refused, "producer"):
            mt.build_periods139(str(REPO), BASE, PRODUCERS[0], f"{PFETCH}:{sha(self.raw)}")


#: run 3's validation blocks, measured once from its committed fetch (daa66887) and pinned here
LAT_DONE_SHA = "95bb2a43e794c8c201ab56cb45dac22ed3c4e010c1fd096282d7397a7adf2d17"
LAT_RUN_SHA = "685dc45f9a804313ef29677aa539f89fe3f2f68d69e70561488ad2e78d9324e7"


def independent_template_sha(argvs):
    """The test's own templating of the four re-pointed values (as ra.argv_templates is specified)."""
    out = {}
    for name, argv in argvs.items():
        a = list(argv)
        for k in ("--npz", "--expect-npz-sha256", "--bkg", "--expect-bkg-sha256"):
            a[a.index(k) + 1] = "{" + k + "}"
        out[name] = a
    return sha(json.dumps(out, sort_keys=True, separators=(",", ":")))


def period_argv(name, npz, bkg):
    """A periods139 argv computed from final-members' committed mP argv (5b_ALL's own 135 argv): its --tag the
    period's, its --pairs the bootstrap's, its four input values the given pair."""
    P, b = re.fullmatch(r"5b_(P[ABC]|ALL)_b(-|[0-9]+)_j-", name).groups()
    argv = list(json.loads(show(f"{FM}/tables/period-members.json"))["attempts"][0]["producer_argv"])
    for k, val in (("--npz", npz[0]), ("--expect-npz-sha256", npz[1]), ("--bkg", bkg[0]),
                   ("--expect-bkg-sha256", bkg[1]), ("--tag", f"5b_{P}")):
        argv[argv.index(k) + 1] = val
    [i] = [i for i, t in enumerate(argv) if t.startswith("--pairs=")]
    argv[i] = "--pairs=-:-" if b == "-" else f"--pairs={b}:-"
    return argv


def obj_anchors(t):
    return t.get("anchors", {}).get("members", [])


class Driver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not MISSING:
            cls.lat, cls.lat_files = build_lat()
            cls.praw = p_fetched()
            cls.per, cls.per_files = build_per(cls.praw)

    def setUp(self):
        need_history(self)
        self.tmp = tempfile.TemporaryDirectory()
        self.w = Path(self.tmp.name)
        receipts = {e["receipt"] for e in ENTRIES.values()} - {ti.FETCH}
        files = [*self.lat_files.items(), *self.per_files.items(), (mt.RB_INPUTS, MANIFEST), (ti.FETCH, STAGE1_RAW),
                 (PFETCH, self.praw), (mt.LAT_VAL_FETCH, show(mt.LAT_VAL_FETCH)),
                 *((p, show(p)) for p in (mt.mpt.WRAPPER, mt.COMMON, mt.RB_TABLE, ra.REBIND139_INPUTS139["path"],
                                          *receipts))]
        for rel, data in files:
            (self.w / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.w / rel).write_bytes(data if isinstance(data, bytes) else data.encode())

    def tearDown(self):
        self.tmp.cleanup()

    def refuses(self, t, cls, why):
        with self.assertRaisesRegex(ra.Refused, why):
            ra.check_rebind139(t, cls, self.w)

    def test_check_table_passes_both_tables(self):
        self.assertEqual([m["name"] for m in ra.check_table(copy.deepcopy(self.lat), "laterals139", self.w)],
                         [m["name"] for m in self.lat["members"]])
        self.assertEqual(sorted(m["name"] for m in ra.check_table(copy.deepcopy(self.per), "periods139", self.w)),
                         sorted(PERIOD_NAMES))

    def test_check_table_names_the_independent_member_lists(self):
        lines = show(mt.LAT_TASKS).decode().splitlines()[1:11]
        tags = [l.split("\t")[l.split("\t").index("--tag") + 1] for l in lines]
        self.assertEqual([m["name"] for m in ra.check_table(copy.deepcopy(self.lat), "laterals139", self.w)],
                         [f"{t}_b-_j-" for t in tags])

    def test_the_debug_job_builds_the_steps_its_members_read_keyed_by_dump(self):
        """read 1 BLOCKER 1: debug_gate compares the receipt's table_steps with these keys, never member names"""
        self.assertEqual(ra.debug_table_steps(self.lat, "laterals139"),
                         {"lat_Muon_Energy_MINOS_1_v2", "lat_BeamAngleX_1_v2"})
        self.assertEqual(ra.debug_table_steps(self.per, "periods139"), {"b5_PA_v2", "b5_PB_v2", "b5_PC_v2"})

    def test_check_table_runs_the_class_check(self):
        for cls, t in (("laterals139", self.lat), ("periods139", self.per)):
            with self.subTest(cls=cls), unittest.mock.patch.object(ra, "check_rebind139",
                                                                   side_effect=ra.Refused("sentinel")):
                with self.assertRaisesRegex(ra.Refused, "sentinel"):
                    ra.check_table(copy.deepcopy(t), cls, self.w)

    def test_the_template_pins_are_the_135_argv_computed_independently(self):
        """laterals: the task lines' argv; periods: final-members' mP argv with each row's --tag and --pairs, plus the
        anchor at U-B lane 0's values (read 1 MAJOR tests: computed here, not from the code under test)"""
        lat = {}
        for line in show(mt.LAT_TASKS).decode().splitlines()[1:11]:
            argv = line.split("\t")[2:]
            argv[argv.index("--out") + 1] = "$OUT/product"
            lat[f"{argv[argv.index('--tag') + 1]}_b-_j-"] = argv
        self.assertEqual(independent_template_sha(lat), ra.REBIND139["laterals139"]["argv_template_sha256"])
        dummy = (("/n", "0" * 64), ("/b", "1" * 64))
        per = {n: period_argv(n, *dummy) for n in PERIOD_NAMES}
        per["anchor:5b_ALL_b-_j-"] = period_argv("5b_ALL_b-_j-", UB_NPZ, UB_BKG)
        self.assertEqual(independent_template_sha(per), ra.REBIND139["periods139"]["argv_template_sha256"])

    def test_the_periods_argv_are_the_mP_argv_re_pointed(self):
        for m in self.per["members"]:
            P = m["name"].split("_")[1]
            npz, bkg = entry(f"/b5_{P}_v2.npz"), entry(f"/out/{P}/lat_{P}_bkg.npz")
            self.assertEqual(m["producer_argv"], period_argv(m["name"], npz, bkg), m["name"])
        [a] = self.per["anchors"]["members"]
        self.assertEqual(a["producer_argv"], period_argv(a["name"], UB_NPZ, UB_BKG))

    def test_the_periods_rosters(self):
        rows = self.per_files[mt.ROSTER_PER139].splitlines()
        self.assertEqual(rows[:2], ["# ensemble-roster/1", "definition\tclass\twriter\tstem\ttask_argv_sha256"])
        self.assertEqual(sorted(tuple(r.split("\t")) for r in rows[2:]),
                         sorted(("139", "C_PL,5D", "s5p_numerics", n,
                                 sha(self.per_files[f"{mt.ATT_PER139}/{n}/argv.json"])) for n in PERIOD_NAMES))
        arows = self.per_files[mt.ANCHOR_PER139].splitlines()
        self.assertEqual(len(arows), 2)
        self.assertEqual(dict(zip(arows[0].split("\t"), arows[1].split("\t")))["sha256"], UB_REF[1])

    def test_check_rebind139_refuses_each_class_value(self):
        def v(t):
            return next(iter(t["validations"].values()))
        cases = {
            "producer": lambda t: t.update(producer_commit="0" * 40),
            "roster or input manifest": lambda t: t["roster"].update(path=t["roster"]["path"].replace("-139", "-135")),
            "roster or input manifest ": lambda t: t["input_manifest"].update(path=ra.SA139_INPUTS),
            "is not the done marker": lambda t: v(t).update(done=v(t)["done"].replace("/main/", "/repeat/")),
            "is not the done marker ": lambda t: v(t).update(sha256="0" * 64),
            "names no committed fetch": lambda t: v(t).update(fetch=v(t)["fetch"].replace("fetch-", "fetch-x")),
            "fetch": lambda t: v(t).update(fetch_sha256="0" * 64),
            "validations are not exactly": lambda t: t.update(validations={"other": v(t)}),
            "executed code": lambda t: v(t).update(executed={**v(t)["executed"], "x.py": "0" * 64}),
        }
        for cls, base in (("laterals139", self.lat), ("periods139", self.per)):
            ra.check_rebind139(copy.deepcopy(base), cls, self.w)
            for why, edit in cases.items():
                t = copy.deepcopy(base)
                edit(t)
                with self.subTest(cls=cls, why=why):
                    self.refuses(t, cls, why.strip())
        with self.assertRaisesRegex(ra.Refused, "producer"):        # the classes' values are not interchangeable
            ra.check_rebind139(copy.deepcopy(self.lat), "periods139", self.w)

    def with_fetch(self, raw):
        """self.per bound to the p-only fetch ``raw`` at PFETCH (its pin and its done block's digest)."""
        (self.w / PFETCH).write_bytes(raw)
        t = copy.deepcopy(self.per)
        v = next(iter(t["validations"].values()))
        v["fetch_sha256"] = sha(raw)
        v["sha256"] = sha(header_block(raw, f"{VAL_P}/ensemble_data.done"))
        return t

    def test_each_wrong_validation_record_field_refuses(self):
        """read 1 BLOCKER 3: the driver reads done and run.json itself (rebind_validation)"""
        cases = {"verdict": p_run(verdict="FAIL"), "mode": p_run(mode="production"),
                 "C-BIND": p_run(controls={"C-BIND": {"pass": False}}), "definition": p_run(definition="139"),
                 "writer": p_run(writer="s5p_universe"), "class": p_run(data_classes=["laterals"]),
                 "wrapper": p_run(wrapper_code_sha256={"ensemble_data.py": "0" * 64, "ensemble_common.py": "0" * 64})}
        for why, run in cases.items():
            with self.subTest(why=why):
                self.refuses(self.with_fetch(p_fetched(p_files(run=run))), "periods139", f"'{why}'")
        unbound = {"schema": "ensemble-data/1", "verdict": "PASS", "products": {}}
        self.refuses(self.with_fetch(p_fetched(p_files(done=unbound))), "periods139", "'done'")
        partial = {k: v for k, v in p_run()["reference_code_sha256"].items() if k != "xsec_nd.py"}
        for why, run in (("empty", p_run(reference_code_sha256={"candidate": "R"})),
                         ("other digest", p_run(reference_code_sha256={**p_run()["reference_code_sha256"],
                                                                       "s5p_numerics.py": "0" * 64})),
                         ("a code_pins module missing (read 2)", p_run(reference_code_sha256=partial))):
            with self.subTest(why=why):
                self.refuses(self.with_fetch(p_fetched(p_files(run=run))), "periods139", "reference_code_sha256")
        code = dict(p_run()["code"])
        code[next(iter(code))] = "0" * 64                       # run.json's code is not the table's executed set
        self.refuses(self.with_fetch(p_fetched(p_files(run=p_run(code=code)))), "periods139", "executed code")
        self.assertEqual(len(self.with_fetch(self.praw)["members"]), 33)
        ra.check_rebind139(self.with_fetch(self.praw), "periods139", self.w)

    def test_the_rebind_manifest_and_its_pins(self):
        """read 1 MAJOR rule 2: the driver parses the manifest against stage 1's table, its receipts and inputs-139"""
        pw, pairs = ra.rebind_pairs(self.w)
        self.assertEqual((pw, len(pairs)), (ti.PW, 13))
        self.assertEqual(pairs["PA"]["npz"], entry("/b5_PA_v2.npz"))
        doc = json.loads(MANIFEST)

        def put(rel, data):
            (self.w / rel).write_bytes(data)
        cases = [
            ("inputs-139.json", lambda: put(ra.REBIND139_INPUTS139["path"], show(ra.REBIND139_INPUTS139["path"]) + b" ")),
            ("stage 1's table", lambda: put(mt.RB_TABLE, show(mt.RB_TABLE) + b"\n")),
            ("26 ensemble-inputs", lambda: put(mt.RB_INPUTS, json.dumps({**doc, "inputs": doc["inputs"][1:]}).encode())),
            ("26 ensemble-inputs", lambda: put(mt.RB_INPUTS, json.dumps({**doc, "definition": "135"}).encode())),
            ("ONE stage-1 PW", lambda: put(mt.RB_INPUTS, json.dumps({**doc, "inputs": [
                {**e, "name": e["name"].replace(ti.PW, "ensemble-rebind139-20261218T000000Z")} if i == 0
                and e["name"].startswith(ti.PW) else e for i, e in enumerate(sorted(
                    doc["inputs"], key=lambda e: not e["name"].startswith(ti.PW)))]}).encode())),
            ("at stage 1's pin", lambda: put(mt.RB_INPUTS, json.dumps({**doc, "inputs": [
                {**e, "sha256": "1" * 64} if e["name"].endswith("b5_PA_v2.npz") else e for e in doc["inputs"]]}).encode())),
            ("does not hold", lambda: put(mt.RB_INPUTS, json.dumps({**doc, "inputs": [
                {**e, "receipt": mt.RB_TABLE} if e["name"].startswith(ti.PW) else e for e in doc["inputs"]]}).encode())),
            # read 2 MINOR: a missing, symlinked or directory receipt, or a repeated key, refuses (never a crash)
            ("unreadable.*not a regular file", lambda: put(mt.RB_INPUTS, json.dumps({**doc, "inputs": [
                {**e, "receipt": "no/such/receipt.txt"} if i == 0 else e for i, e in enumerate(doc["inputs"])]}).encode())),
            ("unreadable.*not a regular file", lambda: put(mt.RB_INPUTS, json.dumps({**doc, "inputs": [
                {**e, "receipt": ra.PKG} if i == 0 else e for i, e in enumerate(doc["inputs"])]}).encode())),
            ("unreadable.*symlink", lambda: (os.symlink(self.w / mt.RB_TABLE, self.w / "link.json"),
                                             put(mt.RB_INPUTS, json.dumps({**doc, "inputs": [
                                                 {**e, "receipt": "link.json"} if i == 0 else e
                                                 for i, e in enumerate(doc["inputs"])]}).encode()))),
            ("unreadable.*repeated JSON keys", lambda: put(mt.RB_INPUTS, MANIFEST.rstrip()[:-1].rstrip()
                                                          + b', "schema": "ensemble-inputs/1"}\n')),
            ("unreadable", lambda: put(mt.RB_INPUTS, b"{not json")),
        ]
        for why, edit in cases:
            with self.subTest(why=why):
                self.tearDown()                         # a fresh W per case
                self.setUp()
                edit()
                with self.assertRaisesRegex(ra.Refused, why):
                    ra.rebind_pairs(self.w)

    def edit_argv(self, t, cls, name, fn):
        """Rewrite member ``name``'s committed argv file by ``fn`` and re-pin it in the table, as a regenerated table
        would: only the class checks can refuse it."""
        m = next(m for m in t["members"] if m["name"] == name)
        rel = f"{ra.REBIND139[cls]['attempts']}/{name}/argv.json"
        argv = json.loads((self.w / rel).read_bytes())
        fn(argv)
        raw = mt.dump(argv).encode()
        (self.w / rel).write_bytes(raw)
        m["task_argv_sha256"] = sha(raw)
        m["producer_argv"] = argv                       # the table carries the same argv (read 2 MAJOR)
        return argv

    def test_each_member_is_its_endpoints_pair_and_the_template(self):
        """read 1 BLOCKER 2: argv re-pointed values, reads, --out, every other token, the name, cmd, code, roots"""
        name = "lat_BeamAngleX_1_b-_j-"
        other = entry("/lat_BeamAngleY_0_v2.npz")

        def opt(k, val):
            return lambda a: a.__setitem__(a.index(k) + 1, val)
        argv_cases = {"manifest pair": [opt("--npz", other[0]), opt("--expect-npz-sha256", other[1]),
                                        opt("--expect-bkg-sha256", "2" * 64), opt("--out", "$OUT/x")],
                      "argv are not the class's": [opt("--iters", "6")]}
        for why, edits in argv_cases.items():
            for fn in edits:
                with self.subTest(why=why):
                    self.tearDown()                     # a fresh W per case
                    self.setUp()
                    t = copy.deepcopy(self.lat)
                    self.edit_argv(t, "laterals139", name, fn)
                    self.refuses(t, "laterals139", why)
        self.tearDown()
        self.setUp()

        def mem(t, n=name):
            return next(m for m in t["members"] if m["name"] == n)
        cases = {
            "manifest pair": lambda t: mem(t).update(reads={**mem(t)["reads"], "/pscratch/x": "0" * 64}),
            "exact reference-free cmd": lambda t: mem(t)["cmd"].__setitem__(mem(t)["cmd"].index("float32"), "float64"),
            "exact reference-free cmd ": lambda t: mem(t).update(code_sha256={**mem(t)["code_sha256"], "y.py": "0" * 64}),
            "input_roots": lambda t: t.update(input_roots=sorted(t["input_roots"] + [PS + "extra"])),
            "not a laterals139 member": lambda t: mem(t).update(name="lat_Nowhere_b-_j-"),
            # read 2 MAJOR: the census and the runs read producer_argv and read_pins from the table itself
            "producer_argv is not its committed argv.json": lambda t: mem(t)["producer_argv"].__setitem__(
                mem(t)["producer_argv"].index("--iters") + 1, "6"),
            "producer_argv is not its committed argv.json ": lambda t: mem(t).pop("producer_argv"),
            "producer_argv is not its committed argv.json  ": lambda t: mem(t).update(read_pins={"/pscratch/x": "0" * 64}),
        }
        for why, edit in cases.items():
            t = copy.deepcopy(self.lat)
            edit(t)
            with self.subTest(why=why):
                self.refuses(t, "laterals139", why.strip())
        t = copy.deepcopy(self.per)
        self.edit_argv(t, "periods139", "5b_PB_b2003_j-", lambda a: a.__setitem__(a.index("--tag") + 1, "5b_PC"))
        self.refuses(t, "periods139", "argv are not the class's")

    def test_the_periods_anchor(self):
        """read 1 MAJOR rule 5: 5b_ALL's name, roster, argv inputs, reference, code and exact cmd"""
        def a(t):
            return t["anchors"]["members"][0]
        cases = {
            "exactly 5b_ALL": lambda t: a(t).update(name="5b_ALL_b1_j-"),
            "exactly 5b_ALL ": lambda t: t["anchors"]["roster"].update(path=ra.REBIND139["periods139"]["roster"]),
            "U-B lane 0": lambda t: a(t).update(reference_sha256="0" * 64),
            "U-B lane 0 ": lambda t: a(t).update(code_sha256={}),
            "exact C-BIND cmd": lambda t: a(t)["cmd"].__setitem__(a(t)["cmd"].index("--producer-repo") - 1,
                                                                  PS + "eav139-u1b/lane0/out/bkg_PA"),
            "producer_argv is not its committed argv.json": lambda t: a(t)["producer_argv"].__setitem__(
                a(t)["producer_argv"].index("--npz") + 1, PS + "other/x.npz"),
            "producer_argv is not its committed argv.json ": lambda t: a(t).update(read_pins={PS + "other/y.npz": "0" * 64}),
        }
        for why, edit in cases.items():
            t = copy.deepcopy(self.per)
            edit(t)
            with self.subTest(why=why):
                self.refuses(t, "periods139", why.strip())
        t = copy.deepcopy(self.per)
        rel = f"{mt.ATT_PER139}/anchor-5b_ALL_b-_j-/argv.json"
        argv = json.loads((self.w / rel).read_bytes())
        argv[argv.index("--expect-bkg-sha256") + 1] = "3" * 64
        (self.w / rel).write_bytes(mt.dump(argv).encode())
        a(t)["inputs_sha256"][rel] = sha(mt.dump(argv))
        self.refuses(t, "periods139", "U-B lane 0")

    def test_the_per_dump_table_steps_refuse(self):
        """read 1 MAJOR tests: dump_tables_139 on these classes' steps"""
        def steps(t):
            return t["tables"]
        cases = {
            "exactly once": lambda t: steps(t).pop(),
            "exactly once ": lambda t: steps(t)[1]["members"].append(steps(t)[0]["members"][0]),
            "is not the DEF 139 --make-table": lambda t: steps(t)[0]["cmd"].__setitem__(-1, "{W}"),
            "distinct table": lambda t: steps(t)[1].update(path=steps(t)[0]["path"]),
            "no shared table": lambda t: t.update(table=steps(t)[0]),
        }
        for cls, base in (("laterals139", self.lat), ("periods139", self.per)):
            for why, edit in cases.items():
                t = copy.deepcopy(base)
                edit(t)
                with self.subTest(cls=cls, why=why), self.assertRaisesRegex(ra.Refused, why.strip()):
                    ra.dump_tables_139(t, ra.CLASSES[cls], t["members"], obj_anchors(t), self.w)
        t = copy.deepcopy(self.per)                   # a member moved to another period's step: not ONE dump
        a, b = steps(t)[0], steps(t)[1]
        b["members"].append(a["members"].pop())
        next(m for m in t["members"] if m["name"] == b["members"][-1])["table"] = b["path"]
        with self.assertRaisesRegex(ra.Refused, "ONE pinned dump"):
            ra.dump_tables_139(t, ra.CLASSES["periods139"], t["members"], obj_anchors(t), self.w)

    def test_the_anchor_roster_check_refuses(self):
        """read 1 MAJOR tests: check_anchors_139 on periods139's anchor"""
        def a(t):
            return t["anchors"]["members"][0]
        cases = {
            "anchor roster's U-A products": lambda t: a(t).update(reference_sha256="0" * 64),
            "C-BIND": lambda t: a(t)["cmd"].append("--reference-free"),
            "inputs_sha256": lambda t: a(t)["inputs_sha256"].update(extra="0" * 64),
            "committed files of W": lambda t: a(t)["cmd"].extend(["--read-pins", "{W}/x.json"]),
        }
        for why, edit in cases.items():
            t = copy.deepcopy(self.per)
            edit(t)
            with self.subTest(why=why), self.assertRaisesRegex(ra.Refused, why):
                ra.check_anchors_139(t, ra.CLASSES["periods139"], t["anchors"]["members"], self.w)

    def test_another_fetch_holding_the_same_marker_refuses(self):
        """the pin (laterals: run 3's fetch at daa66887) and the path (periods: P's p-only fetch dir) are each the
        class's: the same done block in other bytes, or the same bytes elsewhere, refuses"""
        raw = show(mt.LAT_VAL_FETCH)
        other = raw.replace(b"== MANIFEST", b"== TAIL x\nhello\n== MANIFEST", 1)
        self.assertNotEqual(other, raw)
        (self.w / mt.LAT_VAL_FETCH).write_bytes(other)
        t = copy.deepcopy(self.lat)
        next(iter(t["validations"].values()))["fetch_sha256"] = sha(other)
        self.refuses(t, "laterals139", "names no committed fetch")
        elsewhere = f"{FM}/smoke-p-run/fetch-20261217T100000Z/s.out"
        (self.w / elsewhere).parent.mkdir(parents=True, exist_ok=True)
        (self.w / elsewhere).write_bytes(self.praw)
        t = copy.deepcopy(self.per)
        next(iter(t["validations"].values()))["fetch"] = elsewhere
        self.refuses(t, "periods139", "names no committed fetch")

    def test_a_fetch_error_line_in_the_committed_validation_fetch_refuses(self):
        raw = self.praw.replace(b"== MANIFEST", b"FETCH-ERROR stat x\n== MANIFEST", 1)
        self.assertNotEqual(raw, self.praw)
        self.refuses(self.with_fetch(raw), "periods139", "FETCH-ERROR")

    def test_a_failed_committed_validation_fetch_refuses(self):
        raw = self.praw.replace(b" rc=0\n", b" rc=3\n")
        self.assertNotEqual(raw, self.praw)
        self.refuses(self.with_fetch(raw), "periods139", "rc=0")


class EvidenceBlock(unittest.TestCase):
    """check_packing's evidence_block, which both the generator and the driver read the validation through (read 1
    MAJOR B): top-level walk, line-anchored header, and the fetch's MANIFEST row must agree."""
    PW = "/p"

    @staticmethod
    def block(path, body):
        return f"== FILE {path} sha256={sha(body)} bytes={len(body)}\n".encode() + body + b"\n"

    def fetch(self, *parts, rows=None):
        body = b'{"x": 1}'
        rows = [(sha(body), len(body), "a")] if rows is None else rows
        man = b"== MANIFEST (every file under PW except the deploy)\n" + b"".join(
            f"{s}\t{n}\t{r}\n".encode() for s, n, r in rows)
        return b"host=h start=s\n" + b"".join(parts) + man + b"end=e rc=0\n"

    def test_the_real_fetches_read(self):
        need_history(self)
        raw = show(mt.LAT_VAL_FETCH)
        pw = f"{PS}ensemble-latredump-20261210b"
        self.assertEqual(sha(ra.cp.evidence_block(raw, LAT_DONE, pw)), LAT_DONE_SHA)
        self.assertEqual(sha(ra.cp.evidence_block(raw, LAT_DONE.replace("ensemble_data.done", "run.json"), pw)),
                         LAT_RUN_SHA)
        praw = p_fetched()                                  # fetch_f's escaped tail (|== FILE) is not counted
        self.assertIn(b"\n|== FILE a forged header in a log tail", praw)
        ra.cp.evidence_block(praw, f"{VAL_P}/ensemble_data.done", f"{PS}{PW_P}")

    def test_each_forgery_refuses(self):
        body = b'{"x": 1}'
        real = self.block("/p/a", body)
        self.assertEqual(ra.cp.evidence_block(self.fetch(real), "/p/a", self.PW), body)
        inner = real + b"tail\n"
        cases = {
            "not exactly one line": self.fetch(real, real),
            # a block for ANOTHER path whose byte count swallows the real header: one line begins it, no top-level block
            "top-level blocks": self.fetch(self.block("/p/notes.txt", inner[:-1])),
            "not exactly one line ": self.fetch(b"pre " + real),
            "bytes, sha256 and newline": self.fetch(real.replace(b'"x": 1', b'"x": 3')),
            # a header forged in an unescaped tail, the real file absent from the PW: MANIFEST does not list it
            "MANIFEST does not list": self.fetch(b"== TAIL log\n" + real, rows=[]),
            "MANIFEST does not list ": self.fetch(real, rows=[("0" * 64, len(body), "a")]),
            "MANIFEST does not list  ": self.fetch(real, rows=[(sha(body), len(body), "a")] * 2),
            "not exactly one line  ": self.fetch(b"nothing\n"),
            # a MANIFEST section forged in an unescaped tail, listing the forged block; the real (last) one does not
            "MANIFEST does not list   ": self.fetch(b"== TAIL log\n== MANIFEST forged\n" + f"{sha(body)}\t{len(body)}\ta\n"
                                                    .encode() + b"\n" + real, rows=[]),
        }
        for why, raw in cases.items():
            with self.subTest(why=why), self.assertRaisesRegex(ra.cp.Unreadable, why.strip()):
                ra.cp.evidence_block(raw, "/p/a", self.PW)
        with self.assertRaisesRegex(ra.cp.Unreadable, "not under"):
            ra.cp.evidence_block(self.fetch(real), "/p/a", "/q")


if __name__ == "__main__":
    unittest.main()
