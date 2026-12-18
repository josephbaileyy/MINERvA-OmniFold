"""Tests of the MODEL SPREAD (B) 139 package (make_ms139.py and what it writes).

    python3 -I -B test_ms139.py

The expected values are re-derived here from the committed records (inputs-139.json, config-139.json, the 2k fetch
receipt, the 135 table), not taken from make_ms139.py; the wrapper's own readers (ensemble_common.input_manifest,
roster_row, match_input, check_receipts; ens_capture.split_run_args, argv_sha256, RunMode) judge what it wrote.

Two states. PR 1 (no validation-135.txt): only the input manifest and the roster exist, and nothing can launch.
PR 2 (the committed 135 fetch receipt named): GeneratedWithValidation builds the package from a synthetic receipt.
It writes the files into this directory, reads them, and removes every file it created; it refuses to start if any
job file already exists.
"""
import contextlib
import copy
import difflib
import hashlib
import importlib.util
import io
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]
MS = ENS / "model-spread-b-20261211"
T135 = MS / "tables/model-spread.json"
PW135 = "/pscratch/sd/j/josephrb/ensemble-ms-20261212"
STAGE = "/pscratch/sd/j/josephrb/"
RECEIPT_2K = "docs/orchestration/state/v2-20261130/eavail139/binding-2k/receipts/fetch-20261218T071243Z/products.sha256"
JOB_FILES = ("tables/model-spread-139.json", "tables/smoke-ms139.json", "tables/carrier-members.json",
             "login_ms.sh", "fetch_ms.sh", "connect_ms.sh", "check_input_roots_f.py", "check_presubmit_f.py",
             "check_smoke_receipt_f.py")
sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
import ens_capture as cap  # noqa: E402
import ensemble_common as ec  # noqa: E402


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load_139():
    spec = importlib.util.spec_from_file_location("make_ms139_under_test", HERE / "make_ms139.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rows135():
    return json.loads(T135.read_text())["attempts"]


def expected_inputs():
    """{npz|bkg: (path, sha256, receipt)} from inputs-139.json + config-139.json; {vertex: (path, sha256)} from
    the 2k receipt."""
    inp = {e["name"]: e for e in json.loads((ENS / "inputs-139-20261211/inputs-139.json").read_text())["inputs"]}
    cfg = json.loads((REPO / "docs/orchestration/state/v2-20261130/eavail139/binding-2k/config-139.json")
                     .read_text())["rungs"]["L-5D-PV"]
    files = {}
    for role in ("npz", "bkg"):
        name = cfg[role]["path"].removeprefix(STAGE)
        assert inp[name]["sha256"] == cfg[role]["sha256"], role
        files[role] = (cfg[role]["path"], cfg[role]["sha256"], inp[name]["receipt"])
    ratios = {}
    for line in (REPO / RECEIPT_2K).read_text().splitlines():
        digest, rel = line.split("  ")
        ratios[Path(rel).stem] = (f"{STAGE}eav139-2k-pvl139-20261215/{rel}", digest)
    return files, ratios


def writer_argv_139(a, files, ratios):
    """The 135 writer argv with its npz, bkg and ratio paths and pins replaced, computed here."""
    w = a["cmd"][a["cmd"].index("--") + 1:]
    vertex = Path(w[w.index("--ratio") + 1]).stem
    new = {"--npz": files["npz"][0], "--expect-npz-sha256": files["npz"][1], "--bkg": files["bkg"][0],
           "--expect-bkg-sha256": files["bkg"][1], "--ratio": ratios[vertex][0],
           "--expect-ratio-sha256": ratios[vertex][1]}
    out = list(w)
    for k, v in new.items():
        out[out.index(k) + 1] = v
    return out, vertex


class PR1State(unittest.TestCase):
    """No validation-135.txt: the input manifest and the roster only."""

    def setUp(self):
        if (HERE / "validation-135.txt").exists():
            self.skipTest("validation-135.txt exists (PR 2)")

    def test_check_is_clean_and_nothing_can_launch(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "make_ms139.py"), "--check"], capture_output=True,
                           text=True, cwd=REPO)
        self.assertEqual((r.returncode, r.stdout), (0, "model-spread-139: OK (no validation-135.txt: the input "
                                                       "manifest and roster only; nothing can launch)\n"), r.stderr)
        self.assertEqual([n for n in JOB_FILES if (HERE / n).exists()], [])

    def test_a_job_file_without_validation_is_refused(self):
        p = HERE / "login_ms.sh"
        self.assertFalse(p.exists())
        p.write_text("#\n")
        try:
            r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "make_ms139.py"), "--check"],
                               capture_output=True, text=True, cwd=REPO)
        finally:
            p.unlink()
        self.assertEqual(r.returncode, 2)
        self.assertIn("REFUSED: no validation-135.txt, but ['login_ms.sh'] exist", r.stdout)


class Inputs(unittest.TestCase):

    def test_the_manifest_is_the_six_139_inputs_the_records_pin(self):
        raw = (HERE / "ms139-inputs.json").read_bytes()
        entries = ec.input_manifest(raw, "139")
        files, ratios = expected_inputs()
        want = {files[r][0].removeprefix(STAGE): (files[r][1], files[r][2]) for r in ("npz", "bkg")}
        verts = sorted({writer_argv_139(a, files, ratios)[1] for a in rows135()})
        self.assertEqual(verts, ["genie_mec", "gibuu", "nuwro", "tune_v1"])
        want.update({ratios[v][0].removeprefix(STAGE): (ratios[v][1], RECEIPT_2K) for v in verts})
        self.assertEqual({e["name"]: (e["sha256"], e["receipt"]) for e in entries}, want)
        self.assertEqual(ec.check_receipts(entries, REPO), {e["name"]: e["receipt"] for e in entries})
        with self.assertRaises(ec.Refused):
            ec.input_manifest(raw, "135")

    def test_the_2k_receipts_agree(self):
        self.assertEqual((REPO / RECEIPT_2K).read_bytes(),
                         (REPO / RECEIPT_2K.replace("products.sha256", "products-remote.sha256")).read_bytes())

    def test_the_roster_binds_each_member_by_the_wrappers_own_digest(self):
        raw = (HERE / "rosters/model-spread-139.tsv").read_bytes()
        files, ratios = expected_inputs()
        n = 0
        for a in rows135():
            w, _ = writer_argv_139(a, files, ratios)
            row = ec.roster_row(raw, "139", "pvl_unfold", a["product"][:-4], cap.argv_sha256(w))
            self.assertEqual(row["class"], "model spread")
            n += 1
        self.assertEqual((n, len(raw.decode().splitlines())), (6, 8))
        with self.assertRaises(ec.Refused):        # the 135 argv is not the roster's
            a = rows135()[0]
            ec.roster_row(raw, "139", "pvl_unfold", a["product"][:-4], cap.argv_sha256(a["cmd"][a["cmd"].index("--") + 1:]))


class InputRefusals(unittest.TestCase):
    """make_ms139's own cross-checks of the records it reads, each on one edited record."""

    def patched(self, rel, edit):
        mod = load_139()
        orig = mod.git_blob

        def git_blob(r):
            b = orig(r)
            return edit(b) if r == rel else b
        mod.git_blob = git_blob
        return mod

    def test_a_config_that_names_another_npz_digest(self):
        rel = "docs/orchestration/state/v2-20261130/eavail139/binding-2k/config-139.json"
        mod = self.patched(rel, lambda b: b.replace(b"3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f",
                                                    b"0" * 64, 1))
        with self.assertRaises(mod.Refused) as cm:
            mod.inputs()
        self.assertIn("eav139-b1-run2/out/of_inputs_5d_v2.npz: inputs-139.json and config-139.json", str(cm.exception))

    def test_ratio_receipts_that_differ(self):
        mod = self.patched(RECEIPT_2K.replace("products.sha256", "products-remote.sha256"),
                           lambda b: b.replace(b"ed06b388", b"ed06b389", 1))
        with self.assertRaises(mod.Refused) as cm:
            mod.inputs()
        self.assertIn("products.sha256 and products-remote.sha256 differ", str(cm.exception))

    def test_a_135_row_whose_reference_is_another_product(self):
        mod = load_139()
        files, ratios = mod.inputs()
        a = copy.deepcopy(rows135()[1])
        k = a["cmd"].index("--code-reference") + 1
        a["cmd"][k] = a["cmd"][k].replace("genie_mec", "gibuu")
        with self.assertRaises(mod.Refused) as cm:
            mod.writer_argv(a, files, ratios["genie_mec"])
        self.assertIn("not the 135 reproduction head of its own reference", str(cm.exception))

    def test_a_135_row_whose_read_is_not_at_its_pin(self):
        mod = load_139()
        files, ratios = mod.inputs()
        a = copy.deepcopy(rows135()[1])
        npz = a["cmd"][a["cmd"].index("--npz") + 1]
        a["reads"][npz] = "0" * 64
        with self.assertRaises(mod.Refused) as cm:
            mod.writer_argv(a, files, ratios["genie_mec"])
        self.assertIn(f"--npz {npz} is not one 135 read at its pin", str(cm.exception))

    def test_a_135_row_with_a_second_input_in_the_equals_form(self):
        mod = load_139()
        files, ratios = mod.inputs()
        a = copy.deepcopy(rows135()[1])
        k = a["cmd"].index("--")
        a["cmd"].insert(k + 1, "--bkg=" + a["cmd"][a["cmd"].index("--npz") + 1])
        with self.assertRaises(mod.Refused) as cm:
            mod.writer_argv(a, files, ratios["genie_mec"])
        self.assertIn("in the --opt=value form", str(cm.exception))

    def test_a_135_row_naming_an_input_digest_twice(self):
        mod = load_139()
        files, ratios = mod.inputs()
        a = copy.deepcopy(rows135()[1])
        npz_pin = a["cmd"][a["cmd"].index("--expect-npz-sha256") + 1]
        a["cmd"] += ["--note", "x" + npz_pin]
        with self.assertRaises(mod.Refused) as cm:
            mod.writer_argv(a, files, ratios["genie_mec"])
        self.assertIn("is not one 135 read at its pin", str(cm.exception))

    def test_a_work_dir_of_the_135_package(self):
        mod = with_fixture(load_139(), fixture_s_out(load_139()))
        mod.MODES = dict(mod.MODES, smoke=("enspilotns", "ensemble-ms-smoke-20261212", *mod.MODES["smoke"][2:]))
        with self.assertRaises(Exception) as cm:      # make_ms139's OWN guard, not a later one (read r2, MAJOR)
            mod.build()
        self.assertIsInstance(cm.exception, mod.Refused)
        self.assertIn("a 139 work dir or job prefix is the 135 package's", str(cm.exception))


def receipt_model():
    """A 135 submit fetch as data, rendered by ``render`` in fetch_ms.sh's order: the header (main and repeat job), the
    per-attempt FILE sections (each row's run record, printed ONCE, there: fetch_ms.sh:78), a TAIL, then the
    RERUN-CHECK section (per row: its done marker FILE section, then its ``rerun <att> rc=`` line; then each rerun
    record's FILE section), then the MANIFEST and end=. Every row has all of them (C-BIND-CLASS). Records are written
    WITHOUT a final newline unless ``nl`` (read r2, B1). Mutant run 3 at fefc1625 found this model printing the run
    record in the RERUN-CHECK section only, where the real fetch printed it twice: ``RealFetch`` now feeds the
    validator what the REAL fetch prints, so the model cannot drift from it unseen."""
    model = {"job": "64000001", "repeat_job": "64000002", "stamp": "20261218T190000Z",
             "start": "2026-12-18T18:58:00Z", "end": "2026-12-18T19:00:00Z", "rc": "0", "nl": False,
             "rows": {}, "extra": [], "logs": [], "tail_lines": [], "edit": None}
    for i, a in enumerate(rows135()):
        att = a["attempt"]
        stem = a["product"][:-4]
        name = f"RUN-pvl_unfold-{stem}-64000001-{100 + i}"
        rec = f"ensemble-union/{name}.json"
        prod_sha = sha(f"product {att}".encode())
        model["rows"][att] = {
            "product": a["product"], "product_sha": prod_sha, "record": rec, "done": f"{name}.done",
            "rc_line": f"rerun {att} rc=0",
            "run": {"schema": "ensemble-run/1", "slurm_job": "64000001", "verdict": "PASS"},
            "marker": {"schema": "ensemble-capture/1", "verdict": "PASS", "run_record": rec,
                       "products": {a["product"]: prod_sha, rec: "AUTO"}, "sha256sums": "x", "sha256sums_sha256": "0" * 64},
            "rerun": {"schema": "ensemble-rerun/1", "pass": True, "n_checked": 1,
                      "member_set": {"missing": [], "extra": []},
                      "rows": [{"product": a["product"], "pass": True, "saved_sha256": a["reference_tape"]["sha256"],
                                "remade_sha256": prod_sha, "members_equal": True, "arrays": {"x": True},
                                "meta_equal_minus_per_run": True, "per_run_presence_differs": [],
                                "path_content": {"ratio_file": {"pass": True}}, "a3": {}}]}}
    return model


def file_text(path, b):
    return f"== FILE {path} sha256={sha(b)} bytes={len(b)}\n{b.decode()}\n"


def render(model):
    """The s.out text, and {relative path: digest} of what its MANIFEST lists."""
    nl = "\n" if model["nl"] else ""
    manifest = [list(x) for x in model["extra"]]
    files, lines = [], []
    for path, b in model["logs"]:
        manifest.append([sha(b), len(b), path])
        lines.append(file_text(f"{PW135}/{path}", b))
    for att, r in model["rows"].items():          # the per-attempt loop's run record (fetch_ms.sh:78)
        rb = (json.dumps(r["run"], indent=1) + nl).encode()
        lines += [file_text(f"{PW135}/main/{att}/{r['record']}", rb)] * int(r.get("run_printed", 1))
    lines += [ln + "\n" for ln in model["tail_lines"]]
    for att, r in model["rows"].items():
        manifest.append([r["product_sha"], 99, f"main/{att}/{r['product']}"])
        rb = (json.dumps(r["run"], indent=1) + nl).encode()
        manifest.append([sha(rb), len(rb), f"main/{att}/{r['record']}"])
        if r["marker"] is not None:
            mk = json.loads(json.dumps(r["marker"]))
            if mk.get("products", {}).get(r["record"]) == "AUTO":
                mk["products"][r["record"]] = sha(rb)
            mb = (json.dumps(mk, indent=1) + nl).encode()
            manifest.append([sha(mb), len(mb), f"main/{att}/{r['done']}"])
            files.append(file_text(f"{PW135}/main/{att}/{r['done']}", mb))
        if r["rc_line"] is not None:
            files.append(r["rc_line"] + "\n")
    for att, r in model["rows"].items():
        if r["rerun"] is not None:
            rb = (json.dumps(r["rerun"], indent=1) + nl).encode()
            rel = f"rerun/{model['stamp']}/{att}.json"
            manifest.append([sha(rb), len(rb), rel])
            files.append(file_text(f"{PW135}/{rel}", rb))
    text = (f"host=login01 start={model['start']}\nmain job {model['job']}\nrepeat job {model['repeat_job']}\n"
            "== sacct 64000001,64000002\nJobID|State\n" + "".join(lines)
            + f"== RERUN-CHECK {model['stamp']}\n" + "".join(files)
            + "== MANIFEST (every file under PW except the deploy)\n"
            + "".join(f"{d}\t{n}\t{p}\n" for d, n, p in sorted(manifest, key=lambda r: r[2]))
            + f"end={model['end']} rc={model['rc']}\n")
    text = model["edit"](text) if model["edit"] else text
    return text, {p: d for d, n, p in manifest}


def fixture_s_out(mod=None, mutate=None):
    model = receipt_model()
    if mutate:
        mutate(model)
    return render(model)[0]


def with_fixture(mod, s_out):
    src = "docs/orchestration/state/FIXTURE-135-fetch"
    orig = mod.git_blob
    vrel = mod.VALIDATION_SOURCE.relative_to(REPO).as_posix()

    def git_blob(rel):
        if rel == vrel:
            return (src + "\n").encode()
        if rel == src + "/s.out":
            return s_out.encode()
        return orig(rel)
    mod.git_blob = git_blob
    mod.VALIDATION_SOURCE = type("V", (), {"exists": lambda s: True, "relative_to": lambda s, r: Path(vrel),
                                           "name": "validation-135.txt"})()
    return mod


class Validation(unittest.TestCase):
    """make_ms139.validation() on synthetic receipts in fetch order: what it takes, and each refusal (reads r1, r2)."""

    def val(self, mutate=None):
        mod = with_fixture(load_139(), fixture_s_out(None, mutate))
        try:                               # a refusal of a good receipt is this test's FAIL, never an ERROR
            return mod.validation(rows135()), mod
        except mod.Refused as exc:
            self.fail(f"a good receipt was refused: {exc}")

    def refuses(self, mutate, text):
        mod = with_fixture(load_139(), fixture_s_out(None, mutate))
        with self.assertRaises(mod.Refused) as cm:
            mod.validation(rows135())
        self.assertIn(text, str(cm.exception))

    def set(self, att, key, value):
        def f(m):
            m["rows"][att][key] = value
        return f

    def rerun_row(self, att, key, value):
        def f(m):
            if value is KeyError:
                del m["rows"][att]["rerun"]["rows"][0][key]
            else:
                m["rows"][att]["rerun"]["rows"][0][key] = value
        return f

    # --- what it takes
    def test_reads_the_done_markers_and_rerun_checks(self):
        val, _ = self.val()
        _, listed = render(receipt_model())
        self.assertEqual(sorted(val), ["closure", "data"])
        done = "main/ms_genie_mec/RUN-pvl_unfold-L-5D-PV_e_genie_mec-64000001-101.done"
        self.assertEqual(val["data"][:2], (f"{PW135}/{done}", listed[done]))
        rr = "rerun/20261218T190000Z/ms_closure_nuwro.json"
        self.assertEqual(val["closure"][2:], (f"{PW135}/{rr}", listed[rr]))

    def test_records_ending_in_a_newline_are_read_too(self):
        self.val(lambda m: m.__setitem__("nl", True))

    def test_a_main_job_line_inside_a_tail_is_not_the_fetchs(self):
        self.val(lambda m: m["tail_lines"].extend(["== TAIL main/logs/x.err", "main job 64000002"]))

    def test_a_printed_log_holding_fetch_lines_is_consumed_whole(self):
        forged = "== RERUN-CHECK 20261218T185900Z\nrerun ms_gibuu rc=0\nmain job 64000002\n"
        self.val(lambda m: m["logs"].append(("logs/x.out", forged.encode())))

    # --- the fetch
    def test_a_fetch_that_did_not_end_rc0(self):
        self.refuses(lambda m: m.__setitem__("rc", "3"), "did not end rc=0")

    def test_two_rerun_check_sections(self):
        self.refuses(lambda m: m["tail_lines"].append("== RERUN-CHECK 20261218T185900Z"), "1 MANIFEST sections, not one each")

    def test_a_rerun_dir_of_an_earlier_fetch(self):
        self.refuses(lambda m: m.__setitem__("stamp", "20261218T180000Z"), "is not of this fetch")

    def test_a_failed_rerun_line_beside_pass_evidence(self):
        self.refuses(self.set("ms_gibuu", "rc_line", "rerun ms_gibuu rc=9"), "are not exactly `rerun <att> rc=0`")

    def test_a_row_without_its_rerun_line(self):
        self.refuses(self.set("ms_nuwro", "rc_line", None), "are not exactly `rerun <att> rc=0`")

    # --- each row's rerun-check (C-BIND-CLASS)
    def test_a_rerun_that_failed(self):
        self.refuses(lambda m: m["rows"]["ms_genie_mec"]["rerun"].__setitem__("pass", False), "is not a PASS ensemble-rerun/1")

    def test_a_rerun_that_checked_nothing(self):
        self.refuses(lambda m: m["rows"]["ms_gibuu"]["rerun"].__setitem__("n_checked", 0), "ms_gibuu.json is not a PASS")

    def test_a_rerun_against_another_reference(self):
        self.refuses(self.rerun_row("ms_closure_nuwro", "saved_sha256", "0" * 64), "is not a PASS ensemble-rerun/1")

    def test_a_rerun_with_a_missing_member(self):
        self.refuses(lambda m: m["rows"]["ms_genie_mec"]["rerun"].__setitem__(
            "member_set", {"missing": ["x.npz"], "extra": []}), "is not a PASS ensemble-rerun/1")

    def test_a_rerun_of_another_product_than_the_listed_one(self):
        self.refuses(self.rerun_row("ms_gibuu", "remade_sha256", "c" * 64), "rerun/20261218T190000Z/ms_gibuu.json is not")

    def test_a_rerun_without_remade_digest(self):
        self.refuses(self.rerun_row("ms_nuwro", "remade_sha256", KeyError), "ms_nuwro.json is not a PASS")

    def test_a_rerun_whose_members_differ(self):
        self.refuses(self.rerun_row("ms_gibuu", "members_equal", False), "ms_gibuu.json is not a PASS")

    def test_a_rerun_whose_array_differs(self):
        self.refuses(self.rerun_row("ms_gibuu", "arrays", {"x": False}), "ms_gibuu.json is not a PASS")

    def test_a_rerun_that_compared_no_array(self):
        self.refuses(self.rerun_row("ms_gibuu", "arrays", {}), "ms_gibuu.json is not a PASS")

    def test_a_rerun_whose_meta_differs(self):
        self.refuses(self.rerun_row("ms_tune_v1", "meta_equal_minus_per_run", None), "ms_tune_v1.json is not a PASS")

    def test_a_rerun_whose_per_run_presence_differs(self):
        self.refuses(self.rerun_row("ms_tune_v1", "per_run_presence_differs", ["node"]), "ms_tune_v1.json is not a PASS")

    def test_a_rerun_whose_path_content_failed(self):
        self.refuses(self.rerun_row("ms_nuwro", "path_content", {"ratio_file": {"pass": False}}), "ms_nuwro.json is not a PASS")

    def test_a_rerun_whose_comparator_rule_failed(self):
        self.refuses(self.rerun_row("ms_nuwro", "a3", {"per_run_symmetric": {"pass": False}}), "ms_nuwro.json is not a PASS")

    def test_a_rerun_without_a_comparator_record(self):
        self.refuses(self.rerun_row("ms_tune_v1", "a3", KeyError), "ms_tune_v1.json is not a PASS")

    def test_a_rerun_that_accepted_a_pins_relocation(self):
        self.refuses(self.rerun_row("ms_genie_mec", "a3", {"pins_pair": {"pass": True}}), "ms_genie_mec.json is not a PASS")

    def test_a_non_validation_row_that_did_not_reproduce(self):
        self.refuses(lambda m: m["rows"]["ms_gibuu"]["rerun"].__setitem__("pass", False),
                     "rerun/20261218T190000Z/ms_gibuu.json is not a PASS ensemble-rerun/1")

    def test_a_non_validation_row_without_a_rerun_check(self):
        self.refuses(self.set("ms_tune_v1", "rerun", None), "lists no rerun/20261218T190000Z/ms_tune_v1.json")

    def test_no_rerun_check(self):
        self.refuses(self.set("ms_closure_nuwro", "rerun", None), "lists no rerun/20261218T190000Z/ms_closure_nuwro.json")

    # --- FILE sections
    def test_a_file_section_whose_bytes_are_not_its_digest(self):
        self.refuses(lambda m: m.__setitem__("edit", lambda t: t.replace('"n_checked": 1', '"n_checked": 2', 1)),
                     "does not hash to its digest")

    def test_a_manifest_digest_no_file_section_carries(self):
        def bad(m):
            m["rows"]["ms_genie_mec"]["rerun"] = None
            m["extra"].append(["b" * 64, 5, "rerun/20261218T190000Z/ms_genie_mec.json"])
        self.refuses(bad, "not one FILE section of rerun/20261218T190000Z/ms_genie_mec.json")

    def test_a_file_header_digest_that_is_not_the_manifests(self):
        def bad(m):
            m["edit"] = lambda t: re.sub(r"(== FILE \S+/rerun/20261218T190000Z/ms_gibuu\.json sha256=)[0-9a-f]{64}",
                                         lambda x: x.group(1) + "d" * 64, t)
        self.refuses(bad, "not one FILE section of rerun/20261218T190000Z/ms_gibuu.json at its MANIFEST digest and size")

    def test_a_file_section_shorter_than_its_declared_size(self):
        def bad(m):
            m["edit"] = lambda t: re.sub(r"(== FILE \S+/rerun/20261218T190000Z/ms_gibuu\.json sha256=[0-9a-f]{64} bytes=)([0-9]+)",
                                         lambda x: x.group(1) + str(int(x.group(2)) + 3), t)
        self.refuses(bad, "is not its declared")

    def test_a_malformed_file_header(self):
        self.refuses(lambda m: m["tail_lines"].append("== FILE x sha256=zz bytes=1"), "malformed FILE header")

    # --- the validations' done markers and run records
    def test_two_done_markers(self):
        self.refuses(lambda m: m["extra"].append(["a" * 64, 3, "main/ms_genie_mec/RUN-pvl_unfold-L-5D-PV_e_genie_mec-64000001-9.done"]),
                     "not exactly one main-pass done marker of ms_genie_mec")

    def test_a_done_marker_beside_another_main_marker(self):
        self.refuses(lambda m: m["extra"].append(["a" * 64, 3, "main/ms_genie_mec/RUN-pvl_unfold-other-64000001-9.done"]),
                     "not exactly one main-pass done marker of ms_genie_mec")

    def test_a_done_marker_of_the_repeat_job(self):
        self.refuses(self.set("ms_genie_mec", "done", "RUN-pvl_unfold-L-5D-PV_e_genie_mec-64000002-101.done"),
                     "not exactly one main-pass done marker of ms_genie_mec, of main job 64000001")

    def test_a_repeat_pass_done_marker_is_not_the_validation(self):
        def repeat(m):
            m["edit"] = lambda t: t.replace("main/ms_genie_mec/RUN-pvl_unfold-L-5D-PV_e_genie_mec-64000001-101.done",
                                            "repeat/ms_genie_mec/RUN-pvl_unfold-L-5D-PV_e_genie_mec-64000001-101.done")
        self.refuses(repeat, "not exactly one main-pass done marker of ms_genie_mec")

    def test_a_done_marker_no_file_section_carries(self):
        def bad(m):
            m["rows"]["ms_closure_nuwro"]["marker"] = None
            m["extra"].append(["e" * 64, 9, "main/ms_closure_nuwro/" + m["rows"]["ms_closure_nuwro"]["done"]])
        self.refuses(bad, "not one FILE section of main/ms_closure_nuwro/")

    def test_a_done_marker_printed_only_inside_a_log(self):
        def bad(m):
            r = m["rows"]["ms_closure_nuwro"]
            mb = json.dumps(r["marker"], indent=1).encode()
            r["marker"] = None
            m["extra"].append([sha(mb), len(mb), f"main/ms_closure_nuwro/{r['done']}"])
            m["logs"].append(("logs/y.out", file_text(f"{PW135}/main/ms_closure_nuwro/{r['done']}", mb).encode()))
        self.refuses(bad, "not one FILE section of main/ms_closure_nuwro/")

    def test_a_done_marker_whose_verdict_is_fail(self):
        self.refuses(lambda m: m["rows"]["ms_genie_mec"]["marker"].__setitem__("verdict", "FAIL"), "is not a PASS done marker")

    def test_a_done_marker_of_another_product(self):
        self.refuses(lambda m: m["rows"]["ms_closure_nuwro"]["marker"]["products"].__setitem__(
            "L-5D-PV_e_closure_nuwro.npz", "f" * 64), "is not a PASS done marker")

    def test_a_done_marker_of_another_run_record(self):
        def bad(m):
            r = m["rows"]["ms_genie_mec"]
            r["marker"]["products"][r["record"]] = "f" * 64
        self.refuses(bad, "is not a PASS done marker")

    def test_a_done_marker_naming_another_run_record(self):
        self.refuses(lambda m: m["rows"]["ms_genie_mec"]["marker"].__setitem__("run_record", "ensemble-union/RUN-x.json"),
                     "is not a PASS done marker")

    def test_a_done_marker_and_manifest_without_the_record_digest(self):
        def bad(m):
            r = m["rows"]["ms_genie_mec"]
            del r["marker"]["products"][r["record"]]
            m["edit"] = lambda t: re.sub(r"(?m)^[0-9a-f]{64}\t[0-9]+\tmain/ms_genie_mec/ensemble-union/\S+\n", "", t)
        self.refuses(bad, "is not a PASS done marker")

    def test_a_run_record_of_the_repeat_job(self):
        self.refuses(lambda m: m["rows"]["ms_genie_mec"]["run"].__setitem__("slurm_job", "64000002"),
                     "is not a PASS run record of main job 64000001")

    def test_a_run_record_whose_verdict_is_fail(self):
        self.refuses(lambda m: m["rows"]["ms_closure_nuwro"]["run"].__setitem__("verdict", "FAIL"),
                     "is not a PASS run record of main job 64000001")

    def test_a_run_record_not_printed(self):
        self.refuses(self.set("ms_closure_nuwro", "run_printed", False), "not one FILE section of main/ms_closure_nuwro/ensemble-union/")

    def test_a_run_record_printed_twice(self):
        """Two sections of one path are refused, so the fetch must print each record ONCE (test_ms's smoke test)."""
        self.refuses(self.set("ms_closure_nuwro", "run_printed", 2), "not one FILE section of main/ms_closure_nuwro/ensemble-union/")


class GeneratedWithValidation(unittest.TestCase):
    """PR 2's build from a synthetic receipt: the files are written here, read, and removed."""

    @classmethod
    def setUpClass(cls):
        present = [n for n in JOB_FILES if (HERE / n).exists()]
        if present or (HERE / "validation-135.txt").exists():
            raise unittest.SkipTest(f"job files or validation-135.txt exist: {present}")
        mod = with_fixture(load_139(), fixture_s_out(load_139()))
        cls.val = mod.validation(rows135())
        created, saved = [], {}         # every file written here is removed or restored (read r1: never left changed)
        try:
            pending, fm_build = mod.build()
            for p, b in pending.items():
                if p.exists():
                    saved[p] = p.read_bytes()
                else:
                    created.append(p)
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b)
            out = fm_build()
            cls.out = {p.relative_to(HERE).as_posix(): b for p, b in {**pending, **out}.items()}
        finally:
            for p in created:
                p.unlink()
            for p, b in saved.items():
                p.write_bytes(b)
            if (HERE / "tables").exists() and not any((HERE / "tables").iterdir()):
                (HERE / "tables").rmdir()
        cls.table = json.loads(cls.out["tables/model-spread-139.json"])
        cls.smoke = json.loads(cls.out["tables/smoke-ms139.json"])

    def test_it_writes_the_job_files_and_leaves_none(self):
        self.assertEqual(sorted(self.out), sorted([*JOB_FILES, "ms139-inputs.json", "rosters/model-spread-139.tsv"]))
        self.assertEqual([n for n in JOB_FILES if (HERE / n).exists()], [])
        self.assertEqual(self.out["ms139-inputs.json"], (HERE / "ms139-inputs.json").read_bytes())
        self.assertEqual(self.out["rosters/model-spread-139.tsv"], (HERE / "rosters/model-spread-139.tsv").read_bytes())

    def test_each_row_differs_from_its_135_row_only_where_allowed(self):
        files, ratios = expected_inputs()
        im, ro = HERE / "ms139-inputs.json", HERE / "rosters/model-spread-139.tsv"
        im_rel, ro_rel = im.relative_to(REPO).as_posix(), ro.relative_to(REPO).as_posix()
        self.assertEqual(len(self.table["attempts"]), 6)
        for a, b in zip(rows135(), self.table["attempts"]):
            w, v = writer_argv_139(a, files, ratios)
            role = "closure" if "--closure" in w else "data"
            done, dsha, rr, rsha = self.val[role]
            head = ["{W}/nd-unfolding/ensemble/ens_pvl_unfold.py", "run", "--reference-free", "--definition", "139",
                    "--producer-repo", "{PROD}", "--input-manifest", "{W}/" + im_rel,
                    "--expect-input-manifest-sha256", sha(im.read_bytes()), "--validation", done,
                    "--expect-validation-sha256", dsha, "--validation-rerun", rr, "--expect-validation-rerun-sha256",
                    rsha, "--roster", "{W}/" + ro_rel, "--expect-roster-sha256", sha(ro.read_bytes()), "--"]
            self.assertEqual(b["cmd"], head + w, a["attempt"])
            self.assertEqual(b["attempt"], "ms139_" + a["attempt"].removeprefix("ms_"))
            self.assertEqual(b["reads"], {files["npz"][0]: files["npz"][1], files["bkg"][0]: files["bkg"][1],
                                          ratios[v][0]: ratios[v][1], done: dsha, rr: rsha})
            self.assertEqual(b["inputs_sha256"], {im_rel: sha(im.read_bytes()), ro_rel: sha(ro.read_bytes())})
            same = {k: v2 for k, v2 in a.items() if k not in ("attempt", "member", "cmd", "reads", "inputs_sha256",
                                                              "note", "reference_tape")}
            self.assertEqual({k: b[k] for k in same}, same)
            self.assertEqual(set(b), set(a) - {"reference_tape"})
            self.assertEqual(b["producer_commit"], "ee299e106ca0a79fc5710666a9bcb3a9587f4677")
        self.assertEqual(self.val["data"][2], f"{PW135}/rerun/20261218T190000Z/ms_genie_mec.json")

    def test_the_wrapper_accepts_each_rows_head_manifest_roster_and_inputs(self):
        for b in self.table["attempts"]:
            try:                           # a wrapper refusal is this test's FAIL, never an ERROR (read r1, major)
                self.accepted(b)
            except (ec.Refused, ValueError) as exc:
                self.fail(f"{b['attempt']}: {type(exc).__name__}: {exc}")

    def accepted(self, b):
        cmd = [t.replace("{W}", str(REPO)).replace("{PROD}", "/P").replace("{OUT}", "/O/" + b["attempt"]) for t in b["cmd"]]
        refs, w, opts = cap.split_run_args(cmd[2:])
        self.assertEqual((refs, opts["reference_free"], opts["definition"]), ([], True, "139"))
        role = "closure" if "--closure" in w else "data"
        mode = cap.RunMode(opts, refs, writer="pvl_unfold", role=role)    # parses the pinned input manifest
        raw = cap._pinned(opts["roster"], opts["expect_roster_sha256"], "the frozen roster")
        row = ec.roster_row(raw, "139", "pvl_unfold", b["product"][:-4], cap.argv_sha256(w))
        self.assertEqual(row["class"], "model spread")
        cap.check_class(row["class"], "pvl_unfold")
        used = []
        for opt in ("--npz", "--bkg", "--ratio"):
            e = ec.match_input(w[w.index(opt) + 1], mode.entries)
            self.assertEqual(e["sha256"], w[w.index("--expect-" + opt.lstrip("-") + "-sha256") + 1])
            used.append(e)
        self.assertEqual(len(ec.check_receipts(used, REPO)), 3)

    def test_smoke_is_the_two_tune_v1_rows_in_one_wave(self):
        self.assertEqual([a["attempt"] for a in self.smoke["attempts"]], ["ms139_tune_v1", "ms139_closure_tune_v1"])
        self.assertEqual({a["wave"] for a in self.smoke["attempts"]}, {2})
        by = {a["attempt"]: a for a in self.table["attempts"]}
        for a in self.smoke["attempts"]:
            self.assertEqual({k: v for k, v in a.items() if k != "wave"},
                             {k: v for k, v in by[a["attempt"]].items() if k != "wave"})

    def test_job_files_differ_from_the_135_packages_only_in_allowed_lines(self):
        allow = {
            "login_ms.sh": [r"# model-spread-139-20261218/make_ms139\.py through model-spread-b-20261211/make_ms\.py "
                            r"and final-members-20261210/make_final_c\.py's login_src \(the period modes",
                            r"HF=docs/.*/model-spread-139-20261218",
                            r'TABLES_(SUBMIT|SMOKE)="docs/.*/model-spread-139-20261218/tables/(model-spread-139|'
                            r'smoke-ms139)\.json:[0-9a-f]{64} .*"',
                            r"  submit\) J=enspilotn; PW=\$P/ensemble-ms139-20261218; ROSTER=ms139_tune_v1,ms139_genie_mec,"
                            r"ms139_nuwro,ms139_gibuu,ms139_closure_tune_v1,ms139_closure_nuwro",
                            r"  smoke\) J=enspilotns; PW=\$P/ensemble-ms139-smoke-20261218; ROSTER=ms139_tune_v1,"
                            r"ms139_closure_tune_v1",
                            r"[0-9a-f]{64}  docs/.*/model-spread-139-20261218/(check_input_roots_f\.py|check_presubmit_f\.py|"
                            r"tables/(carrier-members|model-spread-139|smoke-ms139)\.json)"],
            "fetch_ms.sh": [r"# The MODEL SPREAD \(B\) 139 job's fetch .*",
                            r"# model-spread-139-20261218/make_ms139\.py through .*",
                            r"# \(no RERUN-CHECK: a 139 row has no reference\)\. Below, final-members':",
                            r"  submit\) PW=/pscratch/sd/j/josephrb/ensemble-ms139-20261218 ;;",
                            r"  smoke\) PW=/pscratch/sd/j/josephrb/ensemble-ms139-smoke-20261218 ;;"],
            "connect_ms.sh": [r"# model-spread-139-20261218/make_ms139\.py through model-spread-b-20261211/make_ms\.py and "
                              r"final-members-20261210/make_final_c\.py's launcher_src \(modes submit, smoke;",
                              r"OUTROOT=/Users/josephbailey/lr-data/ensemble-ms139", r"S[LF]_SHA=[0-9a-f]{64}",
                              r'.*\|\| index\(\$2, "/model-spread-139-20261218/tables/"\)\)\' "\$SNAP"\).*',
                              r"      smoke\) KJ=enspilotns; KPW=/pscratch/sd/j/josephrb/ensemble-ms139-smoke-20261218; "
                              r"KROSTER=ms139_tune_v1,ms139_closure_tune_v1",
                              r'        KTABLES="docs/.*/model-spread-139-20261218/tables/smoke-ms139\.json:[0-9a-f]{64} docs/.*/model-spread-139-20261218/'
                              r'tables/carrier-members\.json:[0-9a-f]{64}" ;;'],
            "check_input_roots_f.py": [r'"""GENERATED by model-spread-139-20261218/make_ms139\.py through '
                                       r"model-spread-b-20261211/make_ms\.py and final-members-20261210/"
                                       r"make_final_c\.py's roots_src, from"],
        }
        for name, pats in allow.items():
            old = (MS / name).read_text()
            if name == "fetch_ms.sh":          # the 135 fetch's RERUN-CHECK section is absent here
                k = old.index("\n# == RERUN-CHECK")
                old = old[:k + 1] + old[old.index('\necho "== MANIFEST') + 1:]
            new = self.out[name].decode()
            changed = [ln[2:] for ln in difflib.ndiff(old.splitlines(), new.splitlines()) if ln[:2] in ("- ", "+ ")]
            added = [ln[2:] for ln in difflib.ndiff(old.splitlines(), new.splitlines()) if ln[:2] == "+ "]
            self.assertTrue(added, name)
            self.assertEqual([ln for ln in added if not any(re.fullmatch(p, ln) for p in pats)], [], name)
            self.assertLessEqual(len(changed), 2 * len(added) + 2, name)
        self.assertNotIn("RERUN-CHECK\"", self.out["fetch_ms.sh"].decode())
        self.assertNotIn("rerun-check", self.out["fetch_ms.sh"].decode())
        for name in ("check_presubmit_f.py", "check_smoke_receipt_f.py"):
            self.assertEqual(self.out[name], (MS / name).read_bytes())

    def test_shell_syntax(self):
        for name in ("login_ms.sh", "fetch_ms.sh", "connect_ms.sh"):
            r = subprocess.run(["bash", "-n"], input=self.out[name], capture_output=True)
            self.assertEqual(r.returncode, 0, (name, r.stderr))

    def test_the_launcher_pins_the_login_and_fetch_it_was_built_with(self):
        src = self.out["connect_ms.sh"].decode()
        self.assertIn(f"\nSL_SHA={sha(self.out['login_ms.sh'])}\n", src)
        self.assertIn(f"\nSF_SHA={sha(self.out['fetch_ms.sh'])}\n", src)

    def test_no_work_dir_or_prefix_is_the_135_packages(self):
        for name in ("login_ms.sh", "fetch_ms.sh", "connect_ms.sh"):
            src = self.out[name].decode()
            self.assertNotRegex(src, r"ensemble-ms-(smoke-)?20261212\b", name)
            self.assertNotRegex(src, r"J=enspilotms?;", name)


#: DIR-RULING-MS139-VALIDATION-1218 (b): the wrapper set frozen from the 135 run's M to the 139 run's M. C-SAMECODE
#: refuses a 139 row unless the validation's run.code_sha256 equals this run's code_digests, so a changed byte here
#: voids the 135 validation. Lift this pin only with the director's word, after the 139 run.
FROZEN = {
    "ens_capture.py": "5bd80211121a10fcd62bb0040da802c672e95a380351636064ea078900b78b1f",
    "ensemble_common.py": "6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70",
    "ensemble_data.py": "cbf4d99c61b1dd98540723129a087766350d3ca06bc4b97e2bf7108c75a7eac6",
    "evw5d.py": "f6f5bbb5ea1c0c7a704dfcd64e1f214c587db1e64db3d9c9ae4e943ac01ad990",
    "ess_capture.py": "4755681f6ba8bd5060fe6ed4902e940b71e3b641d87c978a1f8016faaec468da",
    "ens_pvl_unfold.py": "4acaf5d7b410a4df1271b1e63ac6b11e212bd2a76f64d9da65b0e727d296ff0b",
}


class Freeze(unittest.TestCase):

    def test_the_wrapper_code_set_is_the_frozen_one(self):
        got = cap.code_digests({"ens_pvl_unfold.py": (REPO / "nd-unfolding/ensemble/ens_pvl_unfold.py").resolve()})
        self.assertEqual(got, FROZEN)

    def test_both_tables_pin_the_producer(self):
        for a in rows135():
            self.assertEqual(a["producer_commit"], "ee299e106ca0a79fc5710666a9bcb3a9587f4677")
        src = (HERE / "make_ms139.py").read_text()
        self.assertNotIn("producer_commit=", src)      # the 139 rows carry the 135 row's producer, never another


@unittest.skipUnless(Path("/home/agent/miniconda3/bin/python3").exists(), "needs the fleet's numpy interpreter")
class RealFetch(unittest.TestCase):
    """validation() on what the REAL fetch_ms.sh prints (mutant run 3 at fefc1625: RR_RECORD_NOT_SHOWN survived
    because the fetch printed each run record twice, and this file's hand-rendered model once). A fake 135 submit PW
    from test_ms.RerunFetch.make_pw (the fetch with only its PW, interpreter and wrapper root rewritten; the real
    ``ens_pvl_unfold.py rerun-check``), whose attempts hold what the producer ``ens_capture.finish_run`` writes: the
    run record, SHA256SUMS and done marker, beside a ``<stem>.union.npz`` side file, as a real pvl_unfold attempt
    (final-members-run-20261211/fetch-20261211T094714Z). Only the references are this fixture's: its tapes are
    synthetic, so each row's reference digest is its staged tape's."""

    def fetched(self):
        spec = importlib.util.spec_from_file_location("test_ms_for_139", MS / "test_ms.py")
        tm = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tm)
        rf = tm.RerunFetch("test_submit_reruns_all_six")
        self.addCleanup(rf.doCleanups)
        pw, script = rf.make_pw("submit")
        rows = copy.deepcopy(rows135())
        saved = pw / "refs/pscratch/sd/j/josephrb/pv-ladder-20261024/products"
        job = "64000001"
        (pw / "main.jobid").write_text(job + "\n")
        (pw / "repeat.jobid").write_text("64000002\n")
        for i, a in enumerate(rows):
            a["reference_tape"]["sha256"] = sha((saved / a["product"]).read_bytes())
            where, stem = pw / "main" / a["attempt"], a["product"][:-4]
            (where / "ensemble-union").mkdir()
            side = where / "ensemble-union" / f"{stem}.union.npz"
            side.write_bytes(b"side " + stem.encode())
            rec = {"schema": "ensemble-run/1", "writer": "pvl_unfold", "slurm_job": job, "complete": {"pass": True},
                   "side_files": [{"product": a["product"], "product_sha256": sha((where / a["product"]).read_bytes()),
                                   "side": side.name, "side_sha256": sha(side.read_bytes()), "stem": stem}]}
            self.assertTrue(cap.finish_run(where, f"RUN-pvl_unfold-{stem}-{job}-{100 + i}.json", rec, True, [a["product"]]))
        stub = pw.parent / "bin"
        stub.mkdir()
        (stub / "sacct").write_text("#!/bin/bash\necho 'JobID|JobName|State'\n")
        (stub / "sacct").chmod(0o755)
        r = rf.fetch(script, "submit", path=f"{stub}:/usr/bin:/bin")
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-2000:])
        self.assertNotIn("FETCH-ERROR", r.stdout)
        mod = with_fixture(load_139(), r.stdout)
        mod.PW135 = str(pw)
        return mod, rows, pw, r.stdout

    def test_the_real_fetch_of_a_good_135_run_is_accepted(self):
        mod, rows, pw, out = self.fetched()
        try:
            val = mod.validation(rows)
        except mod.Refused as exc:
            self.fail(f"the real fetch of a good 135 run was refused: {exc}")
        self.assertEqual(sorted(val), ["closure", "data"])
        for role, att in mod.VALIDATION.items():
            done, dsha, rr, rsha = val[role]
            self.assertRegex(done, rf"^{re.escape(str(pw))}/main/{att}/RUN-pvl_unfold-\S+-64000001-[0-9]+\.done$")
            self.assertEqual(dsha, sha(Path(done).read_bytes()))
            self.assertRegex(rr, rf"^{re.escape(str(pw))}/rerun/[0-9]{{8}}T[0-9]{{6}}Z/{att}\.json$")
            self.assertEqual(rsha, sha(Path(rr).read_bytes()))
        for a in rows:                      # each record of every row: ONE FILE section in the real fetch
            for f in (pw / "main" / a["attempt"]).rglob("RUN-*"):
                if f.suffix in (".json", ".done"):
                    self.assertEqual(out.count(f"== FILE {f} sha256="), 1, f)

    def test_the_real_fetch_of_a_run_whose_rerun_differs_is_refused(self):
        mod, rows, pw, out = self.fetched()
        rows[0]["reference_tape"]["sha256"] = "0" * 64     # the rerun compared against a reference that is not the row's
        with self.assertRaises(mod.Refused) as cm:
            mod.validation(rows)
        self.assertIn(f"is not a PASS ensemble-rerun/1 of the listed main/{rows[0]['attempt']}/", str(cm.exception))


class CheckMode(unittest.TestCase):

    def test_check_writes_nothing(self):
        before = {p: p.read_bytes() for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
        with contextlib.redirect_stdout(io.StringIO()):
            load_139().main(["--check"])
        self.assertEqual({p: p.read_bytes() for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts},
                         before)


if __name__ == "__main__":
    unittest.main(verbosity=1)
