"""Tests of the LL5D data-central M' check (README.md): the generator and its derived files, and ens_data_delta.py
against the REAL ensemble_data functions it wraps (code_pins, verify_pins, check_binding, publish_verdict), on the
producer's real bytes at both commits (git show). Expected values are computed here independently of make_dc.py.

    python3 -B -m unittest test_dc
"""
import contextlib
import copy
import hashlib
import io
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
ENS_DIR = HERE.parent
REL = HERE.relative_to(REPO).as_posix()
sys.path.insert(0, str(HERE))
import ens_data_delta as dd  # noqa: E402
import make_dc  # noqa: E402

ed, ec = dd.ed, dd.ec
DELTA_RAW = (HERE / "tables/code-delta.json").read_bytes()
DELTA = json.loads(DELTA_RAW)
DELTA_SHA = hashlib.sha256(DELTA_RAW).hexdigest()
RS4 = ENS_DIR / "ll5d-pilot-part-run-20261211/fetch-smoke-20261212T054149Z/s.out"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def show(commit, path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{commit}:{path}"], capture_output=True, check=True).stdout


def flip(hexsha):
    """The same sha256 with its last hex digit changed: a one-character variant."""
    return hexsha[:-1] + ("0" if hexsha[-1] != "0" else "1")


_BUILD = None


def build():
    global _BUILD
    if _BUILD is None:
        _BUILD = make_dc.build()
    return _BUILD


class Generator(unittest.TestCase):
    def test_the_committed_files_are_this_generation(self):
        out = build()
        for rel in make_dc.COMMITTED:
            self.assertEqual((HERE / rel).read_bytes(), out[rel], rel)

    def test_the_regenerated_table_is_its_sha256sums_row(self):
        out = build()
        self.assertEqual((HERE / "tables/SHA256SUMS").read_text(),
                         f"{sha(out['tables/dc-members.json'])}  dc-members.json\n")
        self.assertFalse((HERE / "tables/dc-members.json").exists(), "the regenerated table must not be committed")

    def test_the_delta_rows_are_git_show_at_both_commits(self):
        self.assertEqual(len(DELTA["files"]), 5)
        for r in DELTA["files"]:
            self.assertEqual(r["old_sha256"], sha(show(DELTA["old_commit"], r["path"])), r["path"])
            self.assertEqual(r["new_sha256"], sha(show(DELTA["new_commit"], r["path"])), r["path"])
            self.assertNotEqual(r["old_sha256"], r["new_sha256"])
        for r in DELTA["unchanged"]:
            self.assertEqual(r["old_sha256"], sha(show(DELTA["old_commit"], r["path"])), r["path"])
            self.assertEqual(r["new_sha256"], sha(show(DELTA["new_commit"], r["path"])), r["path"])

    def test_the_old_shas_are_rs4s_recorded_reference_code(self):
        text = RS4.read_text()
        for r in [*DELTA["files"], *DELTA["unchanged"]]:
            old = r["old_sha256"]
            self.assertEqual(len(re.findall(rf'^  "{re.escape(Path(r["path"]).name)}": "{old}",?$', text, re.M)), 2,
                             f"{r['path']} at {old} is not RS4's recorded reference code in both run.json blocks")

    def test_the_commits_are_the_rs4_producer_and_m_prime(self):
        pc = json.loads((ENS_DIR / "pilot-c-20261209/tables/pilot-members.json").read_text())
        self.assertEqual(DELTA["old_commit"], [a for a in pc["attempts"] if a["attempt"] == "m1-float32"][0]
                         ["producer_commit"])
        merge = subprocess.run(["git", "-C", str(REPO), "log", "-1", "--format=%s", DELTA["new_commit"]],
                               capture_output=True, text=True, check=True).stdout
        self.assertIn("#2116", merge, "M' is the KNOWN_ISSUES 113 fix's merge (#2116)")

    def test_the_identity_is_rs4s_at_both_cited_lines(self):
        lines = RS4.read_text().splitlines()
        ident = DELTA["rs4"]["product_identity_sha256"]
        for n in (DELTA["rs4"]["main_line"], DELTA["rs4"]["repeat_line"]):
            self.assertEqual(lines[n - 1], f' "product_identity_sha256": "{ident}",')
        for n, kind in ((DELTA["rs4"]["main_line"], "main"), (DELTA["rs4"]["repeat_line"], "repeat")):
            heads = [i for i in range(n) if lines[i].startswith("== FILE ")]
            self.assertTrue(lines[heads[-1]].split()[2].endswith(f"/{kind}/data-central/run.json"), lines[heads[-1]])

    def test_the_row_is_the_pilot_parts_with_the_listed_changes_only(self):
        doc = json.loads(build()["tables/dc-members.json"])
        self.assertEqual([a["attempt"] for a in doc["attempts"]], ["data-central"])
        row = doc["attempts"][0]
        pp = make_dc.pp
        base = pp.central_row(f"{pp.REL}/tables/central/argv.json", sha(pp.central_argv()), pp.central_reference())
        at = row["cmd"].index("--")
        self.assertEqual(row["cmd"][:at], ["{W}/" + f"{REL}/ens_data_delta.py", "--code-delta",
                                           f"{{W}}/{REL}/tables/code-delta.json", "--expect-code-delta-sha256",
                                           DELTA_SHA, "--expect-identity", DELTA["rs4"]["product_identity_sha256"]])
        self.assertEqual(row["cmd"][at + 1:], base["cmd"][1:], "the ensemble_data argv is the pilot part's, unchanged")
        self.assertEqual(base["cmd"][0], "{W}/nd-unfolding/ensemble/ensemble_data.py")
        self.assertEqual(row["producer_commit"], DELTA["new_commit"])
        self.assertEqual(row["code_sha256"], {k: sha(show(DELTA["new_commit"], k)) for k in base["code_sha256"]})
        changed = {k for k in set(row) | set(base) if row.get(k) != base.get(k)}
        self.assertEqual(changed, {"cmd", "producer_commit", "code_sha256", "inputs_sha256", "note"})
        self.assertEqual(row["inputs_sha256"], {**base["inputs_sha256"],
                                                f"{REL}/ens_data_delta.py": sha((HERE / "ens_data_delta.py").read_bytes()),
                                                f"{REL}/tables/code-delta.json": DELTA_SHA})
        for k in ("table", "fence", "staging_root", "receipt", "commit", "flux_addendum"):
            self.assertEqual(doc[k], json.loads((ENS_DIR / "pilot-c-20261209/tables/pilot-members.json")
                                                .read_text())[k], k)

    def test_the_table_schedules_one_data_central_row(self):
        doc = json.loads(build()["tables/dc-members.json"])
        self.assertEqual([(a["attempt"], bool(a.get("deferred"))) for a in doc["attempts"]], [("data-central", False)])
        self.assertTrue(doc["table"]["producer_commit"])

    def test_the_argv_file_is_the_pilot_parts_committed_one(self):
        row = json.loads(build()["tables/dc-members.json"])["attempts"][0]
        argv = row["cmd"][row["cmd"].index("--argv-json") + 1]
        self.assertEqual(argv, "{W}/" + f"{make_dc.pp.REL}/tables/central/argv.json")

    def test_the_real_pilot_c_driver_loads_the_table(self):
        spec = importlib.util.spec_from_file_location("run_pilot_c", ENS_DIR / "pilot-c-20261209/run_pilot_c.py")
        rpc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rpc)
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp) / "dc-members.json"
            raw = build()["tables/dc-members.json"]
            t.write_bytes(raw)
            got = rpc.load_tables([f"{t}:{sha(raw)}"], ["data-central"])
            attempts = got[0] if isinstance(got, tuple) else got
            self.assertIn("data-central", json.dumps(attempts, default=str))
            with self.assertRaises(rpc.Refused):
                rpc.load_tables([f"{t}:{flip(sha(raw))}"], ["data-central"])


class Scripts(unittest.TestCase):
    def test_each_script_parses(self):
        for f in ("sbatch_dc.sh", "login_dc.sh", "fetch_dc.sh", "connect_dc.sh"):
            r = subprocess.run(["bash", "-n", str(HERE / f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{f}: {r.stderr}")

    def test_nothing_of_the_ll5d_b_classes_is_left(self):
        for f in ("sbatch_dc.sh", "login_dc.sh"):
            text = (HERE / f).read_text()
            for gone in ("$CT", "$EP", "SEALED", ".sealed", "s7_refs", "run_pilot_part", "make_launch_tables",
                         "S1NPZ", "--class-table", "--endpoints", "enspilotp", "HPP=", "COMMIT=", "PRODUCER="):
                self.assertNotIn(gone, text.split("\nM=$1", 1)[-1] if f == "login_dc.sh" else text, f"{f}: {gone}")

    def test_the_table_and_spec_gates_are_in_place(self):
        login, sb = (HERE / "login_dc.sh").read_text(), (HERE / "sbatch_dc.sh").read_text()
        for line in ('"$PYL" -I -B "$W/$HDC/make_dc.py" --out "$PW/tables/dc" || stop "the data-central table"\n',
                     '(cd "$PW/tables/dc" && sha256sum -c "$W/$HDC/tables/SHA256SUMS") || stop ',
                     '[[ $msha =~ ^[0-9a-f]{64}$ ]] || stop ',
                     '"$PYL" -I -B "$W/$HDC/check_input_roots_dc.py" --ref-root "$PW/refs" "${TF[@]}" || stop ',
                     '(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"\n'):
            self.assertEqual(login.count(line), 1, line)
        self.assertEqual(sb.count('for s in "$@"; do [[ $s == "$PW"/tables/* && ${s##*:} =~ ^[0-9a-f]{64}$ ]] || '
                                  'stop "$s is not <PW>/tables/...:<sha256>"; done\n'), 1)

    def test_the_job_is_one_gpu_node_for_45_minutes(self):
        text = (HERE / "login_dc.sh").read_text()
        self.assertEqual(re.findall(r"^  run\) J=(\w+); PW=(\S+); QOS=(\w+); THIS=([\d.]+); TL=([\d:]+) ;;$", text, re.M),
                         [("ensdcm", make_dc.PW, "regular", "1.5", "00:45:00")])
        self.assertIn('SB=(-A m3246_g -q "$QOS" -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -t "$TL")', text)

    def test_the_driver_is_pilot_c_frozen_and_bound(self):
        rows = dict(reversed(l.split("  ", 1)) for l in
                    (HERE / "login_dc.sh").read_text().split("<<'SUMS'\n", 1)[1].split("\nSUMS\n", 1)[0].splitlines())
        for rel in (f"{REL}/ens_data_delta.py", f"{REL}/make_dc.py", f"{REL}/tables/code-delta.json",
                    f"{REL}/sbatch_dc.sh", f"{REL}/check_input_roots_dc.py", f"{REL}/tables/SHA256SUMS",
                    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-20261209/run_pilot_c.py",
                    "nd-unfolding/ensemble/ensemble_data.py", "nd-unfolding/ensemble/fixval/fixval_core.py"):
            self.assertIn(rel, rows)
        for rel, digest in rows.items():
            self.assertEqual(sha((REPO / rel).read_bytes()), digest, rel)
        self.assertIn("RUN=" + "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
                      "pilot-c-20261209/run_pilot_c.py\n", (HERE / "sbatch_dc.sh").read_text())

    def test_the_queue_gate_refuses_this_checks_and_a_pilots_jobs(self):
        gate = [l for l in (HERE / "login_dc.sh").read_text().splitlines()
                if l.startswith('[ "$(printf \'%s\\n\' "$sq" | awk ')]
        self.assertEqual(len(gate), 1)
        for sq, ok in (("1 ensdcm_main PENDING 45:00 1", False), ("2 enspilotp_main RUNNING 1:30:00 1", False),
                       ("3 enspilotps_repeat PENDING 1:00:00 1", False), ("4 ensll5d_x RUNNING 1:00 1", True),
                       ("", True)):
            r = subprocess.run(["/bin/bash", "-c", 'stop() { echo "STOP $*"; exit 2; }; sq=$1\n' + gate[0], "g", sq],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode == 0, ok, (sq, r.stdout))

    def test_the_login_lists_the_table_steps_producer(self):
        doc = json.loads(build()["tables/dc-members.json"])
        self.assertNotEqual(doc["table"]["producer_commit"], doc["attempts"][0]["producer_commit"])
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp) / "dc-members.json"
            t.write_bytes(build()["tables/dc-members.json"])
            listed = make_dc.table_producers([str(t)])
        self.assertEqual(listed, {doc["table"]["producer_commit"], doc["attempts"][0]["producer_commit"]})

    def test_the_login_gates_pass(self):
        lines = make_dc.login_gates(build())
        self.assertEqual([l.split(" ", 3)[2] for l in lines], ["L1", "L2", "L3", "L4", "L5", "L6", "L7"])
        self.assertTrue(all(l.endswith(": PASS") for l in lines))

    def test_check_runs_the_seven_login_gates(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = make_dc.main(["--check"])
        lines = out.getvalue().splitlines()
        self.assertEqual(rc, 0, out.getvalue()[-600:])
        self.assertEqual(sum(1 for l in lines if re.fullmatch(r"login gate L[1-7] .*: PASS", l)), 7)
        self.assertEqual(lines[-1], "CHECK PASS")

    def test_l7_refuses_a_login_that_lists_only_the_attempts_producer(self):
        out = dict(build())
        old = ('c = {a["producer_commit"] for t in sys.argv[1:] for a in json.load(open(t))["attempts"] '
               'if not a.get("deferred")}\n')
        login = out["login_dc.sh"].decode()
        self.assertEqual(login.count(make_dc.PRODUCERS_PY), 1)
        out["login_dc.sh"] = login.replace(make_dc.PRODUCERS_PY, old).encode()
        with self.assertRaisesRegex(SystemExit, "L7"):
            make_dc.login_gates(out)

    def test_the_connect_pins_the_login_and_fetch_it_sends(self):
        text = (HERE / "connect_dc.sh").read_text()
        self.assertIn(f"SL_SHA={sha((HERE / 'login_dc.sh').read_bytes())}\n", text)
        self.assertIn(f"SF_SHA={sha((HERE / 'fetch_dc.sh').read_bytes())}\n", text)
        self.assertNotIn("SP=$HERE/smoke-pass.txt", text)
        self.assertNotIn('if [ "$MODE" = submit ]', text)
        self.assertIn('"$HERE/make_dc.py" --check', text)


class Roots(unittest.TestCase):
    def run_check(self, doc, ref="/pscratch/sd/j/josephrb/ensemble-ll5d-datacentral-mprime-20261213/refs"):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp) / "t.json"
            t.write_text(json.dumps(doc))
            return subprocess.run([sys.executable, "-I", "-B", str(HERE / "check_input_roots_dc.py"), "--ref-root", ref,
                                   str(t)], capture_output=True, text=True)

    def test_the_table_passes_with_the_central_checked(self):
        r = self.run_check(json.loads(build()["tables/dc-members.json"]))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("input roots: 2 ensemble_data entries", r.stdout)

    def test_a_second_separator_is_refused(self):
        doc = json.loads(build()["tables/dc-members.json"])
        doc["attempts"][0]["cmd"].append("--")
        r = self.run_check(doc)
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_a_missing_ref_root_is_refused(self):
        doc = json.loads(build()["tables/dc-members.json"])
        cmd = doc["attempts"][0]["cmd"]
        i = cmd.index("{REF}")
        del cmd[i - 1:i + 1]
        r = self.run_check(doc)
        self.assertEqual(r.returncode, 1, r.stdout)


def producer_tree(tmp, commit):
    """A producer checkout's code files at ``commit`` (git show), plus s5p_stage1_inspect.py, which code_pins pins."""
    root = Path(tmp) / "prod"
    for r in [*DELTA["files"], *DELTA["unchanged"], {"path": "nd-unfolding/s5p_stage1_inspect.py"}]:
        p = root / r["path"]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(show(commit, r["path"]))
    return root


def ref_meta():
    code = {Path(r["path"]).name: r["old_sha256"] for r in DELTA["files"]}
    code.update({Path(r["path"]).name: r["old_sha256"] for r in DELTA["unchanged"]})
    code.update({"candidate": "R", "candidate_refine_override": {"n_estimators": 400, "num_leaves": 31}})
    return {"code_sha256": code}


class CodePins(unittest.TestCase):
    """make_code_pins around the REAL ensemble_data.code_pins, then the REAL verify_pins on M' bytes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = producer_tree(self.tmp.name, DELTA["new_commit"])

    def tearDown(self):
        self.tmp.cleanup()

    def pins(self, delta=DELTA, meta=None):
        return dd.make_code_pins(delta)(meta or ref_meta(), self.repo, "s5p_numerics")

    def test_the_m_prime_deploy_passes_with_the_delta_at_its_new_shas(self):
        pins = self.pins()
        for r in DELTA["files"]:
            self.assertEqual(pins[self.repo / r["path"]], r["new_sha256"])
        for r in DELTA["unchanged"]:
            self.assertEqual(pins[self.repo / r["path"]], r["new_sha256"])
        ed.verify_pins(pins)

    def test_the_original_refuses_the_m_prime_deploy(self):
        with self.assertRaises(ed.Stop):
            ed.verify_pins(dd.ORIGINAL["code_pins"](ref_meta(), self.repo, "s5p_numerics"))

    def test_a_sixth_changed_module_one_byte_is_refused(self):
        p = self.repo / DELTA["unchanged"][0]["path"]
        p.write_bytes(p.read_bytes() + b"\n")
        with self.assertRaises(ed.Stop):
            ed.verify_pins(self.pins())

    def test_a_delta_file_one_byte_off_its_m_prime_sha_is_refused(self):
        p = self.repo / DELTA["files"][0]["path"]
        raw = bytearray(p.read_bytes())
        raw[-2] ^= 1
        p.write_bytes(bytes(raw))
        with self.assertRaises(ed.Stop):
            ed.verify_pins(self.pins())

    def test_a_table_with_a_wrong_m_prime_sha_is_refused(self):
        bad = copy.deepcopy(DELTA)
        bad["files"][1]["new_sha256"] = flip(bad["files"][1]["new_sha256"])
        with self.assertRaises(ed.Stop):
            ed.verify_pins(self.pins(delta=bad))

    def test_a_reference_off_the_old_sha_is_refused(self):
        meta = ref_meta()
        name = Path(DELTA["files"][2]["path"]).name
        meta["code_sha256"][name] = flip(meta["code_sha256"][name])
        with self.assertRaises(ed.Stop):
            self.pins(meta=meta)

    def test_a_reference_off_an_unchanged_sha_is_refused_before_any_hash(self):
        meta = ref_meta()
        name = Path(DELTA["unchanged"][0]["path"]).name
        meta["code_sha256"][name] = flip(meta["code_sha256"][name])
        with self.assertRaises(ed.Stop):
            self.pins(meta=meta)

    def test_a_sixth_code_key_in_the_reference_is_refused(self):
        meta = ref_meta()
        meta["code_sha256"]["s5p_truths.py"] = "0" * 64
        with self.assertRaises(ed.Stop):
            self.pins(meta=meta)

    def test_a_reference_missing_a_delta_key_is_refused(self):
        meta = ref_meta()
        del meta["code_sha256"][Path(DELTA["files"][0]["path"]).name]
        with self.assertRaises(ed.Stop):
            self.pins(meta=meta)

    def test_a_missing_delta_file_is_refused(self):
        (self.repo / DELTA["files"][3]["path"]).unlink()
        with self.assertRaises(ed.Stop):
            self.pins()

    def test_a_symlinked_delta_file_is_refused(self):
        p = self.repo / DELTA["files"][3]["path"]
        real = p.with_name("real.py")
        p.rename(real)
        p.symlink_to(real)
        with self.assertRaises(ed.Stop):
            self.pins()


class LoadDelta(unittest.TestCase):
    def write(self, doc):
        f = Path(self.tmp.name) / "d.json"
        raw = json.dumps(doc).encode()
        f.write_bytes(raw)
        return f, sha(raw)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_committed_table_loads(self):
        self.assertEqual(dd.load_delta(HERE / "tables/code-delta.json", DELTA_SHA)["files"], DELTA["files"])

    def test_other_bytes_are_refused(self):
        with self.assertRaises(ed.Stop):
            dd.load_delta(HERE / "tables/code-delta.json", flip(DELTA_SHA))

    def test_a_row_with_equal_shas_is_refused(self):
        bad = copy.deepcopy(DELTA)
        bad["files"][0]["new_sha256"] = bad["files"][0]["old_sha256"]
        with self.assertRaises(ed.Stop):
            dd.load_delta(*self.write(bad))

    def test_a_sixth_delta_row_is_refused(self):
        bad = copy.deepcopy(DELTA)
        moved = bad["unchanged"].pop(0)
        bad["files"].append({**moved, "new_sha256": flip(moved["old_sha256"])})
        with self.assertRaisesRegex(ed.Stop, "6 changed files"):
            dd.load_delta(*self.write(bad))

    def test_four_delta_rows_are_refused(self):
        bad = copy.deepcopy(DELTA)
        bad["files"].pop()
        with self.assertRaisesRegex(ed.Stop, "4 changed files"):
            dd.load_delta(*self.write(bad))

    def test_a_basename_twice_is_refused(self):
        bad = copy.deepcopy(DELTA)
        bad["unchanged"].append({"path": "2d-unfolding/s5c_unfold.py", "old_sha256": "0" * 64, "new_sha256": "0" * 64})
        with self.assertRaises(ed.Stop):
            dd.load_delta(*self.write(bad))


def products(rng_seed=7):
    """A saved (reference) product and its remade twin at M': the same arrays; the remade meta has the delta's keys at
    their new shas and other per-run values."""
    rng = np.random.default_rng(rng_seed)
    xs = rng.random(24).astype(np.float32)
    smeta = {"schema": "s5p-numerics/1", "config": "R", "iters": 5, "construction": "data", "threads": 32,
             "input_npz_sha256": "a" * 64, "bkg_dump_sha256": "b" * 64, **ref_meta(),
             "slurm_job": "1", "slurm_step": "0", "seconds_load": 1.0, "seconds_unfold": 2.0}
    rmeta = copy.deepcopy(smeta)
    rmeta.update(slurm_job="2", slurm_step="4", seconds_load=3.0, seconds_unfold=4.0)
    for r in DELTA["files"]:
        rmeta["code_sha256"][Path(r["path"]).name] = r["new_sha256"]
    shape = np.array([4, 6])
    saved = {"xsec_flat": xs, "shape": shape, "meta": ed.meta_array(smeta)}
    remade = {"xsec_flat": xs.copy(), "shape": shape.copy(), "meta": ed.meta_array(rmeta)}
    return saved, remade, smeta, rmeta


class Binding(unittest.TestCase):
    """make_check_binding around the REAL ensemble_data.check_binding (ensemble_common.check_rerun)."""

    def run_binding(self, saved, remade, expect=None):
        state = {}
        expect = expect or ec.product_identity_sha256(saved)
        cb = dd.make_check_binding(DELTA, state, expect)
        captured = remade["xsec_flat"].reshape(tuple(remade["shape"]))
        res = cb("s5p_numerics", remade, saved, captured, {})
        return res, state

    def test_the_same_arrays_at_m_prime_pass_all_three_lines(self):
        saved, remade, *_ = products()
        res, state = self.run_binding(saved, remade)
        self.assertTrue(res["pass"], res)
        v = state["verdict"]
        self.assertTrue(v["pass"])
        self.assertTrue(v["i_arrays_identity"]["pass"])
        self.assertTrue(v["ii_normalized_identity"]["pass"])
        self.assertTrue(v["iii_raw_identity"]["differs_from_expected"])
        self.assertEqual(v["iii_raw_identity"]["remade"], ec.product_identity_sha256(remade))

    def test_the_original_c_bind_fails_the_same_arrays_at_m_prime(self):
        saved, remade, *_ = products()
        captured = remade["xsec_flat"].reshape(4, 6)
        self.assertFalse(dd.ORIGINAL["check_binding"]("s5p_numerics", remade, saved, captured, {})["pass"])

    def test_one_ulp_in_one_array_element_fails_c_bind_and_line_i(self):
        saved, remade, *_ = products()
        x = remade["xsec_flat"].copy()
        x[5] = np.nextafter(x[5], np.float32(2), dtype=np.float32)
        remade["xsec_flat"] = x
        res, state = self.run_binding(saved, remade)
        self.assertFalse(res["pass"])
        self.assertFalse(state["verdict"]["i_arrays_identity"]["pass"])
        self.assertFalse(state["verdict"]["pass"])

    def test_a_non_code_meta_field_changed_fails(self):
        saved, _, _, rmeta = products()
        rmeta["iters"] = 6
        remade = {**saved, "meta": ed.meta_array(rmeta)}
        res, state = self.run_binding(saved, remade)
        self.assertFalse(res["pass"])
        self.assertFalse(state["verdict"]["ii_normalized_identity"]["pass"])
        self.assertTrue(state["verdict"]["i_arrays_identity"]["pass"])

    def test_a_normalized_key_off_its_m_prime_sha_fails(self):
        saved, _, _, rmeta = products()
        name = Path(DELTA["files"][4]["path"]).name
        rmeta["code_sha256"][name] = flip(rmeta["code_sha256"][name])
        remade = {**saved, "meta": ed.meta_array(rmeta)}
        res, state = self.run_binding(saved, remade)
        self.assertFalse(res["pass"])
        self.assertFalse(res["code_delta_normalization"]["pass"])

    def test_a_sixth_code_key_in_the_remade_meta_fails(self):
        saved, _, _, rmeta = products()
        rmeta["code_sha256"]["s5p_truths.py"] = "c" * 64
        remade = {**saved, "meta": ed.meta_array(rmeta)}
        res, state = self.run_binding(saved, remade)
        self.assertFalse(res["pass"])
        self.assertFalse(res["code_delta_normalization"]["key_sets_equal"])

    def test_an_unchanged_code_key_moved_fails(self):
        saved, _, _, rmeta = products()
        name = Path(DELTA["unchanged"][0]["path"]).name
        rmeta["code_sha256"][name] = flip(rmeta["code_sha256"][name])
        remade = {**saved, "meta": ed.meta_array(rmeta)}
        res, _ = self.run_binding(saved, remade)
        self.assertFalse(res["pass"])

    def test_a_reference_not_at_the_old_shas_fails(self):
        saved, remade, smeta, _ = products()
        name = Path(DELTA["files"][0]["path"]).name
        smeta["code_sha256"][name] = DELTA["files"][0]["new_sha256"]
        saved = {**saved, "meta": ed.meta_array(smeta)}
        res, _ = self.run_binding(saved, remade)
        self.assertFalse(res["pass"])
        self.assertFalse(res["code_delta_normalization"]["reference_holds_old"])

    def test_line_ii_passing_without_line_i_fails_the_verdict(self):
        saved, remade, *_ = products()
        x = remade["xsec_flat"].copy()
        x[0] = np.nextafter(x[0], np.float32(2), dtype=np.float32)
        remade["xsec_flat"] = x
        rmeta, _ = dd.normalized_meta(ed.metadata(remade), ed.metadata(saved), DELTA)
        expect = ec.product_identity_sha256({**remade, "meta": ed.meta_array(rmeta)})
        _, state = self.run_binding(saved, remade, expect=expect)
        self.assertTrue(state["verdict"]["ii_normalized_identity"]["pass"])
        self.assertFalse(state["verdict"]["i_arrays_identity"]["pass"])
        self.assertFalse(state["verdict"]["pass"])

    def test_a_key_off_its_m_prime_sha_fails_the_verdict_although_ii_matches(self):
        saved, _, _, rmeta = products()
        name = Path(DELTA["files"][1]["path"]).name
        rmeta["code_sha256"][name] = flip(rmeta["code_sha256"][name])
        remade = {**saved, "meta": ed.meta_array(rmeta)}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            res, state = self.run_binding(saved, remade)
        self.assertTrue(state["verdict"]["i_arrays_identity"]["pass"])
        self.assertTrue(state["verdict"]["ii_normalized_identity"]["pass"])
        self.assertFalse(state["verdict"]["pass"])
        self.assertIn("DELTA-PRODUCT FAIL", out.getvalue())
        self.assertFalse([l for l in out.getvalue().splitlines() if l.startswith("DELTA-VERDICT")])

    def test_the_c_bind_result_carries_the_three_digests(self):
        saved, remade, *_ = products()
        x = remade["xsec_flat"].copy()
        x[3] = np.nextafter(x[3], np.float32(2), dtype=np.float32)
        remade["xsec_flat"] = x
        res, _ = self.run_binding(saved, remade)
        v = res["code_delta_verdict"]
        self.assertFalse(res["pass"])
        self.assertEqual(v["i_arrays_identity"]["reference"], dd.arrays_identity(saved))
        self.assertEqual(v["iii_raw_identity"]["remade"], ec.product_identity_sha256(remade))
        self.assertRegex(v["ii_normalized_identity"]["remade"], r"^[0-9a-f]{64}$")

    def test_a_wrong_expected_identity_fails_line_ii_only(self):
        saved, remade, *_ = products()
        res, state = self.run_binding(saved, remade, expect=flip(ec.product_identity_sha256(saved)))
        self.assertTrue(res["pass"])
        self.assertFalse(state["verdict"]["ii_normalized_identity"]["pass"])
        self.assertFalse(state["verdict"]["pass"])

    def test_the_normalization_touches_only_the_delta_keys(self):
        _, _, smeta, rmeta = products()
        out, rec = dd.normalized_meta(rmeta, smeta, DELTA)
        self.assertTrue(rec["pass"])
        self.assertEqual({k for k in out if out[k] != rmeta[k]}, {"code_sha256"})
        moved = {k for k in out["code_sha256"] if out["code_sha256"][k] != rmeta["code_sha256"][k]}
        self.assertEqual(moved, {Path(r["path"]).name for r in DELTA["files"]})
        self.assertEqual(out["code_sha256"], smeta["code_sha256"])


class Publish(unittest.TestCase):
    """make_publish_verdict around the REAL ensemble_data.publish_verdict, writing to a temporary directory."""

    def publish(self, state, raw, verdict="PASS"):
        with tempfile.TemporaryDirectory() as tmp:
            pv = dd.make_publish_verdict(DELTA, state, {"table": "t", "table_sha256": DELTA_SHA})
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = pv(Path(tmp), {"product_identity_sha256": raw, "controls": {}}, {}, verdict)
            self.printed = out.getvalue()
            return rc, json.loads((Path(tmp) / "run.json").read_text())

    def passing_state(self):
        saved, remade, *_ = products()
        state = {}
        dd.make_check_binding(DELTA, state, ec.product_identity_sha256(saved))(
            "s5p_numerics", remade, saved, remade["xsec_flat"].reshape(4, 6), {})
        return state, ec.product_identity_sha256(remade)

    def test_a_passing_verdict_is_recorded_and_kept(self):
        state, raw = self.passing_state()
        rc, run = self.publish(state, raw)
        self.assertEqual((rc, run["verdict"]), (0, "PASS"))
        self.assertTrue(run["controls"]["C-DELTA-VERDICT"]["pass"])
        self.assertEqual(self.printed.count("DELTA-VERDICT PASS record=PASS rc=0"), 1)
        self.assertEqual(run["code_delta"]["files"], DELTA["files"])

    def test_no_c_bind_state_fails(self):
        rc, run = self.publish({}, "0" * 64)
        self.assertEqual((rc, run["verdict"]), (ed.RC_FAIL, "FAIL"))

    def test_a_failing_line_fails_the_verdict(self):
        state, raw = self.passing_state()
        state["verdict"] = {**state["verdict"], "pass": False}
        rc, run = self.publish(state, raw)
        self.assertEqual(run["verdict"], "FAIL")

    def test_a_failing_original_verdict_prints_a_failing_final_line(self):
        state, raw = self.passing_state()
        rc, run = self.publish(state, raw, verdict="FAIL")
        self.assertEqual((rc, run["verdict"]), (ed.RC_FAIL, "FAIL"))
        self.assertIn("DELTA-VERDICT FAIL record=FAIL", self.printed)
        self.assertNotIn("DELTA-VERDICT PASS", self.printed)

    def test_a_raw_identity_other_than_the_records_fails(self):
        state, raw = self.passing_state()
        rc, run = self.publish(state, flip(raw))
        self.assertEqual(run["verdict"], "FAIL")


class Install(unittest.TestCase):
    def tearDown(self):
        for k, f in dd.ORIGINAL.items():
            setattr(ed, k, f)

    def test_the_wrapped_functions_are_what_ensemble_data_calls(self):
        dd.install(DELTA, "0" * 64, {"table": "t", "table_sha256": DELTA_SHA})
        g = ed.run_member.__globals__
        self.assertIs(g, vars(ed))
        self.assertIs(ed.prepare_attempt.__globals__["code_pins"], ed.code_pins)
        self.assertEqual(ed.code_pins.__qualname__, "make_code_pins.<locals>.code_pins")
        self.assertEqual(g["check_binding"].__qualname__, "make_check_binding.<locals>.check_binding")
        self.assertEqual(g["publish_verdict"].__qualname__, "make_publish_verdict.<locals>.publish_verdict")

    def test_ensemble_data_is_not_modified(self):
        """against a FROZEN digest: the pilot part's bound row (the bytes RS4 ran), not HEAD (read 1 finding 8)"""
        login = (ENS_DIR / "ll5d-pilot-part-20261210/login_part.sh").read_text()
        pinned = re.findall(r"^([0-9a-f]{64})  nd-unfolding/ensemble/ensemble_data\.py$", login, re.M)
        self.assertEqual(len(pinned), 1)
        self.assertEqual(sha(Path(ed.__file__).read_bytes()), pinned[0])


def inner_argv(prod="/pscratch/x/deploy/producer-p"):
    """the generated row's ensemble_data argv, its placeholders filled with absolute dummies"""
    cmd = json.loads(build()["tables/dc-members.json"])["attempts"][0]["cmd"]
    fill = {"{W}": "/w", "{REF}": "/refs", "{TABLE}": "/t/table.npz", "{OUT}": "/o/out", "{ROOT}": "/o", "{PROD}": prod}
    out = []
    for tok in cmd[cmd.index("--") + 1:]:
        for k, v in fill.items():
            tok = tok.replace(k, v)
        out.append(tok)
    return out


class Cli(unittest.TestCase):
    BASE = ["--code-delta", str(HERE / "tables/code-delta.json"), "--expect-code-delta-sha256", DELTA_SHA,
            "--expect-identity", DELTA["rs4"]["product_identity_sha256"], "--"]

    def tearDown(self):
        for k, f in dd.ORIGINAL.items():
            setattr(ed, k, f)

    def test_c_bind_mode_parses(self):
        a, rest, inner = dd.parse(self.BASE + inner_argv())
        self.assertEqual(rest, inner_argv())
        self.assertEqual(inner.producer_repo, Path("/pscratch/x/deploy/producer-p"))

    def test_the_effective_producer_repo_is_ensemble_datas(self):
        _, _, inner = dd.parse(self.BASE + inner_argv("/a") + ["--producer-repo=/b"])
        self.assertEqual(inner.producer_repo, Path("/b"))

    def test_other_modes_are_refused(self):
        argv = inner_argv()
        for bad in (argv + ["--reference-free"], argv + ["--make-table"],
                    [x for i, x in enumerate(argv) if "--reference" not in argv[max(i - 1, 0):i + 1]]):
            with self.assertRaises(SystemExit):
                dd.parse(self.BASE + bad)
        with self.assertRaises(SystemExit):
            dd.parse(self.BASE[:-1] + argv)

    def run_main(self, argv):
        calls = []
        real = ed.main
        ed.main = lambda rest: calls.append(rest) or 0
        try:
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rc = dd.main(argv)
        finally:
            ed.main = real
        return rc, calls, err.getvalue()

    def git_repo(self, tmp):
        subprocess.run(["git", "init", "-q", tmp], check=True)
        subprocess.run(["git", "-C", tmp, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty",
                        "-m", "x"], check=True)
        return tmp

    def test_a_producer_not_at_m_prime_stops_before_ensemble_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            rc, calls, err = self.run_main(self.BASE + inner_argv(self.git_repo(tmp)))
        self.assertEqual((rc, calls), (ed.RC_STOP, []))
        self.assertIn("not M'", err)
        self.assertIs(ed.code_pins, dd.ORIGINAL["code_pins"], "nothing is installed after a STOP")

    def test_the_head_check_reads_the_producer_ensemble_data_will_use(self):
        with tempfile.TemporaryDirectory() as tmp:
            rc, calls, err = self.run_main(self.BASE + inner_argv(self.git_repo(tmp))
                                           + ["--producer-repo=/nonexistent-dc-producer"])
        self.assertEqual((rc, calls), (ed.RC_STOP, []))
        self.assertIn("/nonexistent-dc-producer", err)
        self.assertNotIn("not M'", err)

    def test_a_relative_producer_path_stops_before_git(self):
        rc, calls, err = self.run_main(self.BASE + inner_argv("relative/producer"))
        self.assertEqual((rc, calls), (ed.RC_STOP, []))
        self.assertIn("must be absolute", err)

    def test_a_copy_of_the_table_elsewhere_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp) / "code-delta.json"
            t.write_bytes(DELTA_RAW)
            argv = ["--code-delta", str(t), *self.BASE[2:]] + inner_argv(self.git_repo(tmp))
            rc, calls, err = self.run_main(argv)
        self.assertEqual((rc, calls), (ed.RC_STOP, []))
        self.assertIn("not this package's committed table", err)

    def test_an_identity_other_than_the_tables_stops(self):
        argv = list(self.BASE)
        argv[5] = flip(argv[5])
        with tempfile.TemporaryDirectory() as tmp:
            rc, calls, err = self.run_main(argv + inner_argv(self.git_repo(tmp)))
        self.assertEqual((rc, calls), (ed.RC_STOP, []))
        self.assertIn("not the table's RS4 identity", err)



import verdict_dc as vd  # noqa: E402

RS4_PW = "/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke4-20261212"


def synth_out(edit=None):
    """A fetch OUT for this package's PW: per pass a run.json carrying a passing C-DELTA-VERDICT and code_delta, its
    ensemble_data.done and SHA256SUMS, the npz lines; pilot-c's c-repeat.json. ``edit(parts)`` may change the parts
    before the blocks are written (each header is computed from the bytes written)."""
    raw_id, rs4 = "e" * 64, DELTA["rs4"]["product_identity_sha256"]
    parts = {}
    for pas in ("main", "repeat"):
        npz = {"product/data_b-_j-.npz": "1" * 64, "product/ensemble-columns/data_b-_j-.w.npz": "2" * 64,
               "product/ensemble-union/data_b-_j-.union.npz": "3" * 64}
        v = {"pass": True, "i_arrays_identity": {"remade": "4" * 64, "reference": "4" * 64, "pass": True},
             "ii_normalized_identity": {"remade": rs4, "expected": rs4, "pass": True},
             "iii_raw_identity": {"remade": raw_id, "differs_from_expected": True},
             "normalization": {"pass": True}}
        run = {"verdict": "PASS", "product_sha256": "1" * 64, "product_identity_sha256": raw_id,
               "controls": {"C-DELTA-VERDICT": v},
               "code_delta": {"mode": dd.MODE, "table": "t", "table_sha256": DELTA_SHA, "files": DELTA["files"],
                              "old_commit": DELTA["old_commit"], "new_commit": DELTA["new_commit"]}}
        parts[pas] = {"run": run, "npz": npz, "npz_lines": dict(npz)}
    parts["c-repeat"] = {"pass": True}
    if edit:
        edit(parts)
    out = []

    def put(path, raw):
        out.append(f"== FILE {path} sha256={sha(raw)} bytes={len(raw)}\n".encode() + raw + b"\n")

    for pas in ("main", "repeat"):
        base = f"{vd.PW}/{pas}/data-central"
        run_raw = json.dumps(parts[pas]["run"], indent=1).encode()
        prods = {**parts[pas]["npz"], "run.json": sha(run_raw)}
        sums = "".join(f"{d}  {rel}\n" for rel, d in sorted(prods.items())).encode()
        done = {"products": prods, "schema": "ensemble-data/1", "sha256sums_sha256": sha(sums), "verdict": "PASS"}
        done.update(parts[pas].get("done", {}))
        out.append("".join(f"{d}  {base}/{rel}\n" for rel, d in parts[pas]["npz_lines"].items()).encode())
        put(f"{base}/run.json", run_raw)
        put(f"{base}/ensemble_data.done", json.dumps(done, indent=1).encode())
        put(f"{base}/SHA256SUMS", sums)
    put(f"{vd.PW}/repeat/c-repeat.json", json.dumps(parts["c-repeat"]).encode())
    return b"".join(out)


class Verdict(unittest.TestCase):
    """verdict_dc.py on a synthetic OUT and on RS4's real fetch (the same fetch format)."""

    def verdict(self, edit=None):
        return vd.check(synth_out(edit), DELTA_RAW)

    def failing(self, edit):
        ok, rows = self.verdict(edit)
        self.assertFalse(ok)
        return {name for name, good, _ in rows if not good}

    def test_a_passing_out_passes(self):
        ok, rows = self.verdict()
        self.assertTrue(ok, [r for r in rows if not r[1]])
        self.assertEqual(len(rows), 20)

    def test_rs4s_real_fetch_parses_its_chain_and_fails_the_delta(self):
        raw = RS4.read_bytes()
        ok, rows = vd.check(raw, DELTA_RAW, pw=RS4_PW)
        good = {name for name, g, _ in rows if g}
        self.assertFalse(ok)
        self.assertEqual(good, {f"{p} {n}" for p in ("main", "repeat") for n in (
            "run.json verdict PASS", "ensemble_data.done verdict PASS, run.json and SHA256SUMS are the blocks",
            "published npz digests are the OUT's npz lines")} | {"C-REPEAT pass (pilot-c)"})

    def test_a_normalized_identity_off_rs4s_fails(self):
        def e(p):
            p["repeat"]["run"]["controls"]["C-DELTA-VERDICT"]["ii_normalized_identity"]["remade"] = flip(
                DELTA["rs4"]["product_identity_sha256"])
        self.assertIn("repeat (ii) normalized identity is RS4's", self.failing(e))

    def test_a_failed_normalization_fails(self):
        def e(p):
            p["main"]["run"]["controls"]["C-DELTA-VERDICT"]["normalization"]["pass"] = False
        self.assertEqual(self.failing(e), {"main normalization pass"})

    def test_arrays_identity_off_fails(self):
        def e(p):
            p["main"]["run"]["controls"]["C-DELTA-VERDICT"]["i_arrays_identity"]["remade"] = "5" * 64
        self.assertEqual(self.failing(e), {"main (i) arrays identity equal"})

    def test_a_raw_identity_equal_to_rs4s_or_off_the_record_fails(self):
        def e(p):
            p["main"]["run"]["controls"]["C-DELTA-VERDICT"]["iii_raw_identity"]["remade"] = "f" * 64
        self.assertIn("main (iii) raw identity is the record's and not RS4's", self.failing(e))

    def test_an_npz_line_other_than_the_published_digest_fails(self):
        def e(p):
            p["repeat"]["npz_lines"]["product/data_b-_j-.npz"] = "9" * 64
        self.assertEqual(self.failing(e), {"repeat published npz digests are the OUT's npz lines"})

    def test_a_done_run_digest_off_fails(self):
        def e(p):
            p["main"]["done"] = {"verdict": "FAIL"}
        self.assertIn("main ensemble_data.done verdict PASS, run.json and SHA256SUMS are the blocks", self.failing(e))

    def test_a_failed_c_repeat_fails(self):
        def e(p):
            p["c-repeat"]["pass"] = False
        self.assertEqual(self.failing(e), {"C-REPEAT pass (pilot-c)"})

    def test_main_and_repeat_raw_identities_differing_fails(self):
        def e(p):
            p["repeat"]["run"]["product_identity_sha256"] = "d" * 64
            p["repeat"]["run"]["controls"]["C-DELTA-VERDICT"]["iii_raw_identity"]["remade"] = "d" * 64
        self.assertEqual(self.failing(e), {"main and repeat identities equal (normalized, raw)"})

    def test_another_table_fails(self):
        def e(p):
            p["main"]["run"]["code_delta"]["table_sha256"] = flip(DELTA_SHA)
        self.assertEqual(self.failing(e), {"main code_delta is this package's table at M'"})

    def test_a_record_verdict_fail_fails(self):
        def e(p):
            p["repeat"]["run"]["verdict"] = "FAIL"
        self.assertEqual(self.failing(e), {"repeat run.json verdict PASS"})

    def test_a_block_off_its_header_or_missing_is_refused(self):
        raw = synth_out()
        with self.assertRaises(vd.Refused):
            vd.check(raw.replace(b'"verdict": "PASS"', b'"verdict": "PASs"', 1), DELTA_RAW)
        cut = raw[:raw.index(f"== FILE {vd.PW}/repeat/c-repeat.json".encode())]
        with self.assertRaisesRegex(vd.Refused, "c-repeat"):
            vd.check(cut, DELTA_RAW)

    def test_the_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "out.txt"
            for raw, want in ((synth_out(), 0), (synth_out(lambda p: p["c-repeat"].update({"pass": False})), 1),
                              (b"== FILE /x sha256=" + b"0" * 64 + b" bytes=3\nabc\n", 2)):
                f.write_bytes(raw)
                r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "verdict_dc.py"), str(f)],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, want, r.stdout)


if __name__ == "__main__":
    unittest.main()
