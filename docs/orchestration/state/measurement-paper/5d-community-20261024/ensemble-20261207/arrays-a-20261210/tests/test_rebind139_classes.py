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
* Driver: check_table passes both tables. check_rebind139 refuses each class-defining value replaced, and
  fetch_block_once refuses a header printed twice, a forged header that swallows the real one, and a bad body.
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
           "reference_code_sha256": {}}
    doc.update(over)
    return doc


def p_files(run=None, done=None):
    run_b = json.dumps(p_run() if run is None else run, indent=1).encode()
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
        code[next(iter(code))] = "0" * 64
        cases["executed"] = p_run(code=code)
        for why, run in cases.items():
            with self.subTest(why=why), self.assertRaises(mt.Refused) as cm:
                build_per(p_fetched(p_files(run=run)))
            if why != "executed":
                self.assertIn(why, str(cm.exception))
        with self.assertRaises(mt.Refused):                     # a done marker that does not bind its run.json
            build_per(p_fetched(p_files(done={"schema": "ensemble-data/1", "verdict": "PASS", "products": {}})))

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
        swallowed = self.raw[:i] + fake + self.raw[i:j] + self.raw[i:j] + self.raw[j:]
        for why, raw in (("rc", failed), ("error", error), ("twice", twice), ("swallowed", swallowed)):
            with self.subTest(why=why), self.assertRaises(mt.Refused):
                build_per(raw)

    def test_the_tail_escapes_a_forged_header(self):
        self.assertIn(b"\n|== FILE a forged header in a log tail", self.raw)

    def test_the_validation_fetch_must_be_ps_committed_p_only_fetch(self):
        for vf in (None, f"{PFETCH}", f"{FM}/smoke-p-run/fetch-20261217T100000Z/s.out:{'0' * 64}"):
            with self.subTest(vf=vf), injected({}), self.assertRaisesRegex(mt.Refused, "--validation-fetch"):
                mt.build_periods139(str(REPO), BASE, PRODUCERS[1], vf)
        with self.assertRaises(mt.Refused):                     # the fetch's bytes are not the named sha256
            build_per(self.raw, fetch_sha="0" * 64)
        with injected({}), self.assertRaisesRegex(mt.Refused, "producer"):
            mt.build_periods139(str(REPO), BASE, PRODUCERS[0], f"{PFETCH}:{sha(self.raw)}")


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
        for rel, data in [*self.lat_files.items(), *self.per_files.items(), (mt.RB_INPUTS, MANIFEST),
                          (ti.FETCH, STAGE1_RAW), (PFETCH, self.praw), (mt.LAT_VAL_FETCH, show(mt.LAT_VAL_FETCH))]:
            (self.w / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.w / rel).write_bytes(data if isinstance(data, bytes) else data.encode())

    def tearDown(self):
        self.tmp.cleanup()

    def test_check_table_passes_both_tables(self):
        self.assertEqual([m["name"] for m in ra.check_table(copy.deepcopy(self.lat), "laterals139", self.w)],
                         [m["name"] for m in self.lat["members"]])
        self.assertEqual(sorted(m["name"] for m in ra.check_table(copy.deepcopy(self.per), "periods139", self.w)),
                         sorted(PERIOD_NAMES))

    def test_check_table_runs_the_class_check(self):
        for cls, t in (("laterals139", self.lat), ("periods139", self.per)):
            with self.subTest(cls=cls), unittest.mock.patch.object(ra, "check_rebind139",
                                                                   side_effect=ra.Refused("sentinel")):
                with self.assertRaisesRegex(ra.Refused, "sentinel"):
                    ra.check_table(copy.deepcopy(t), cls, self.w)

    def test_check_rebind139_refuses_each_class_value(self):
        def v(t):
            return next(iter(t["validations"].values()))
        cases = {
            "producer": lambda t: t.update(producer_commit="0" * 40),
            "roster": lambda t: t["roster"].update(path=t["roster"]["path"].replace("-139", "-135")),
            "manifest": lambda t: t["input_manifest"].update(path=ra.SA139_INPUTS),
            "done path": lambda t: v(t).update(done=v(t)["done"].replace("/main/", "/repeat/")),
            "done sha": lambda t: v(t).update(sha256="0" * 64),
            "fetch path": lambda t: v(t).update(fetch=v(t)["fetch"].replace("fetch-", "fetch-x")),
            "fetch sha": lambda t: v(t).update(fetch_sha256="0" * 64),
        }
        for cls, base in (("laterals139", self.lat), ("periods139", self.per)):
            ra.check_rebind139(copy.deepcopy(base), cls, self.w)
            for why, edit in cases.items():
                t = copy.deepcopy(base)
                edit(t)
                with self.subTest(cls=cls, why=why), self.assertRaises(ra.Refused):
                    ra.check_rebind139(t, cls, self.w)
        # the classes' values are not interchangeable
        with self.assertRaises(ra.Refused):
            ra.check_rebind139(copy.deepcopy(self.lat), "periods139", self.w)

    def test_another_fetch_holding_the_same_marker_refuses(self):
        """the pin (laterals: run 3's fetch at daa66887) and the path (periods: P's p-only fetch dir) are each the
        class's: the same done block in other bytes, or the same bytes elsewhere, refuses"""
        raw = show(mt.LAT_VAL_FETCH)
        other = raw.replace(b"== MANIFEST", b"== TAIL x\nhello\n== MANIFEST", 1)
        self.assertNotEqual(other, raw)
        (self.w / mt.LAT_VAL_FETCH).write_bytes(other)
        t = copy.deepcopy(self.lat)
        next(iter(t["validations"].values()))["fetch_sha256"] = sha(other)
        with self.assertRaisesRegex(ra.Refused, "names no committed fetch"):
            ra.check_rebind139(t, "laterals139", self.w)
        elsewhere = f"{FM}/smoke-p-run/fetch-20261217T100000Z/s.out"
        (self.w / elsewhere).parent.mkdir(parents=True, exist_ok=True)
        (self.w / elsewhere).write_bytes(self.praw)
        t = copy.deepcopy(self.per)
        next(iter(t["validations"].values()))["fetch"] = elsewhere
        with self.assertRaisesRegex(ra.Refused, "names no committed fetch"):
            ra.check_rebind139(t, "periods139", self.w)

    def test_a_fetch_error_line_in_the_committed_validation_fetch_refuses(self):
        raw = self.praw.replace(b"== MANIFEST", b"FETCH-ERROR stat x\n== MANIFEST", 1)
        self.assertNotEqual(raw, self.praw)
        (self.w / PFETCH).write_bytes(raw)
        t = copy.deepcopy(self.per)
        next(iter(t["validations"].values()))["fetch_sha256"] = sha(raw)
        with self.assertRaisesRegex(ra.Refused, "FETCH-ERROR"):
            ra.check_rebind139(t, "periods139", self.w)

    def test_a_failed_committed_validation_fetch_refuses(self):
        raw = self.praw.replace(b" rc=0\n", b" rc=3\n")
        self.assertNotEqual(raw, self.praw)
        (self.w / PFETCH).write_bytes(raw)
        t = copy.deepcopy(self.per)
        next(iter(t["validations"].values()))["fetch_sha256"] = sha(raw)
        with self.assertRaisesRegex(ra.Refused, "rc=0"):
            ra.check_rebind139(t, "periods139", self.w)

    def test_fetch_block_once(self):
        raw = show(mt.LAT_VAL_FETCH)
        [v] = self.lat["validations"].values()
        self.assertEqual(sha(ra.fetch_block_once(raw, LAT_DONE, "f")), v["sha256"])
        body = b'{"x": 1}'
        good = b"pre\n" + f"== FILE /p/a sha256={sha(body)} bytes={len(body)}\n".encode() + body + b"\nend\n"
        self.assertEqual(ra.fetch_block_once(good, "/p/a", "f"), body)
        rest = good[4:]
        swallow = rest + b"tail\n"                     # a forged header whose byte count covers the real block
        cases = {
            "twice": good + rest,
            "swallowed": b"pre\n" + f"== FILE /p/a sha256={sha(swallow)} bytes={len(swallow)}\n".encode() + swallow
                         + b"\nend\n",
            "mid-line": b"pre " + rest,
            "bad body": good.replace(b'"x": 1', b'"x": 3'),
            "short": good[:good.index(body) + 3],
            "absent": b"pre\nend\n",
        }
        for why, raw_ in cases.items():
            with self.subTest(why=why), self.assertRaises(ra.Refused):
                ra.fetch_block_once(raw_, "/p/a", "f")


if __name__ == "__main__":
    unittest.main()
