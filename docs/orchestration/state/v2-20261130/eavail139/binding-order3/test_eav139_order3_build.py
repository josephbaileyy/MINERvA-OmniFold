"""Tests of eav139_order3_build.py and eav139_order3.sbatch (laptop; no pscratch; ROOT only for the one test
that needs it, skipped without it).

    python3 -I -B test_eav139_order3_build.py

The fluxfix modules are the repository's own files, imported for real (they need only numpy at import), so the
redirect and the reweight argv are tested against the code the job runs, not against a stand-in.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
GENIE = REPO / "3d-unfolding/genie"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B = load("eav139_order3_build_under_test", HERE / "eav139_order3_build.py")
MI = load("make_inputs_order3_under_test", HERE / "make_inputs_order3.py")
NEW = "/pscratch/sd/j/josephrb/eav139-order3-20261214"
TREE = f"{NEW}/deploy"
ORIGINAL_ROOTS = ("/pscratch/sd/j/josephrb/MINERvA-OmniFold", "/pscratch/sd/j/josephrb/s5p-20260926",
                  "/pscratch/sd/j/josephrb/s5p-parallel-reproduction")


def real_doc():
    """The generated inputs.json, built in memory from the committed records (no file is written)."""
    return json.loads(MI.build()["inputs.json"])


def doc_with(tmp, n=3):
    """A small schema-2 inputs.json: n staged inputs under tmp, one in-place file, two C-NULL refs."""
    inputs = []
    for i in range(n):
        p = Path(tmp) / "staged" / f"in{i}.bin"
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(f"input {i}\n".encode())
        inputs.append({"role": f"r{i}", "stage": "hpss", "at": f"staged/in{i}.bin",
                       "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
    q = Path(tmp) / "inplace.bin"
    q.write_bytes(b"in place\n")
    inputs.append({"role": "ip", "stage": "in-place", "at": str(q), "sha256": hashlib.sha256(q.read_bytes()).hexdigest()})
    cnull = {}
    for k in ("p1", "supp"):
        c = Path(tmp) / "staged" / f"cnull_{k}.root"
        c.write_bytes(k.encode())
        cnull[k] = {"role": k, "stage": "hpss", "at": f"staged/cnull_{k}.root", "sha256": hashlib.sha256(c.read_bytes()).hexdigest()}
    return {"schema": "eav139-order3-inputs/2", "inputs": inputs, "cnull": cnull}


@contextlib.contextmanager
def real_modules():
    saved = list(sys.path)
    for m in ("gen5d_flux_reweight", "gen5d_flux_supplement"):
        sys.modules.pop(m, None)
    sys.path.insert(0, str(GENIE))
    try:
        import gen5d_flux_reweight as gfr        # noqa: E402
        import gen5d_flux_supplement as sup      # noqa: E402
        yield gfr, sup
    finally:
        sys.path[:] = saved
        for m in ("gen5d_flux_reweight", "gen5d_flux_supplement"):
            sys.modules.pop(m, None)


def path_strings(obj):
    if isinstance(obj, str):
        return [obj] if obj.startswith("/") else []
    if isinstance(obj, (list, tuple)):
        return [p for x in obj for p in path_strings(x)]
    return []


class Inputs(unittest.TestCase):
    def setUp(self):
        self.doc = real_doc()

    def test_every_job_read_is_staged_deployed_or_one_of_two_in_place(self):
        stages = {}
        for x in self.doc["inputs"]:
            stages.setdefault(x["stage"], []).append(x)
        self.assertEqual(sorted(stages), ["deploy", "hpss", "in-place", "scratch"])
        self.assertEqual(sorted(x["role"] for x in stages["in-place"]), ["A1 (Tune v1 input)", "GiBUU flux (CVMFS)"])
        self.assertEqual(len(stages["scratch"]), 8)
        for x in stages["hpss"] + stages["scratch"]:
            self.assertTrue(x["at"].startswith("staged/"), x)
        for x in stages["deploy"]:
            self.assertTrue(x["at"].startswith("deploy/"), x)

    def test_the_tar_is_the_a9_archive(self):
        self.assertEqual(self.doc["tar"]["hpss_path"],
                         "/home/j/josephrb/mnv-eav139-a9-hpss-20261206/eav139-a9-raw-20261206d.tar")
        text = MI.HPSS.read_text()
        self.assertIn(f"(a) the read-back stream equals the put stream: {self.doc['tar']['sha256']}", text)

    def test_the_stage_lists_cover_exactly_the_hpss_entries(self):
        out = MI.build()
        mem = out["stage-members.txt"].decode().splitlines()
        every = self.doc["inputs"] + list(self.doc["cnull"].values())
        self.assertEqual(mem, sorted(x["at"][len("staged/"):] for x in every if x["stage"] == "hpss"))
        self.assertEqual(len(out["stage-hpss.sha256"].decode().splitlines()), len(mem))
        self.assertEqual(len(out["stage-scratch.tsv"].decode().splitlines()), 8)

    def test_every_reference_has_both_fallbacks(self):
        for x in self.doc["inputs"]:
            if x["stage"] == "scratch":
                self.assertEqual(len(x["fallbacks"]), 2, x["role"])


class Plan(unittest.TestCase):
    def setUp(self):
        self.doc = real_doc()
        self.steps = B.plan(self.doc, NEW, TREE)
        self.names = [s[0] for s in self.steps]

    def test_phi_t_is_never_rebuilt(self):
        for name, kind, payload, _ in self.steps:
            if kind == "cmd":
                self.assertNotIn("phi-t", payload[1], name)
        self.assertEqual([s for s in self.steps if s[1] == "copy"][0][2][1], f"{NEW}/gen5d_fluxfix/phi_t.npz")

    def test_every_output_is_under_new(self):
        for name, _k, _p, outs in self.steps:
            self.assertTrue(outs, name)
            for o in outs:
                self.assertTrue(o.startswith(NEW + "/"), (name, o))

    def test_c_originals_static_every_plan_path_is_under_new_or_a_named_in_place_file(self):
        allowed = set(B.in_place(self.doc))
        for name, kind, payload, outs in self.steps:
            for p in path_strings(payload) + outs:
                ok = p.startswith(NEW + "/") or p in allowed
                self.assertTrue(ok, (name, p))
                for r in ORIGINAL_ROOTS:
                    self.assertFalse(p.startswith(r + "/"), (name, p))

    def test_order(self):
        idx = {n: i for i, n in enumerate(self.names)}
        builds = [idx[f"build {g}"] for g in B.GENS]
        self.assertLess(max(builds), idx["tune_v1"])
        self.assertLess(idx["tune_v1"], idx["copy phi_t.npz"])    # the supplements read mnvtune_v1 (sup :299)
        self.assertLess(idx["copy phi_t.json"], min(idx[f"reweight {g}"] for g in B.REWEIGHT))
        self.assertLess(max(idx[f"reweight {g}"] for g in B.REWEIGHT), min(idx[f"supplement {g}"] for g in B.REWEIGHT))
        self.assertEqual(self.names[-1], "gibuu")

    def test_builds_read_the_staged_genie_dir(self):
        for g in B.GENS:
            args = dict((s[0], s[2]) for s in self.steps)[f"build {g}"][1]
            self.assertEqual(args[args.index("--genie-dir") + 1], f"{NEW}/staged/{B.G_REL}")

    def test_nuwro_build_reads_the_reflattened_files(self):
        args = dict((s[0], s[2]) for s in self.steps)["build nuwro"][1]
        self.assertEqual(args[args.index("--nuwro-flat5d-glob") + 1], f"{NEW}/gen5d/nuwro_flat5d/nuwro_flat5d_p*.root")
        self.assertEqual(args[args.index("--nuwro-raw-glob") + 1], f"{NEW}/staged/{B.G_REL}/work_nuwro_p*/nuwro_p*.root")

    def test_tune_v1_pins_a1(self):
        args = dict((s[0], s[2]) for s in self.steps)["tune_v1"][1]
        a1 = B.entry(self.doc, "A1 (Tune v1 input)")
        self.assertEqual(args[args.index("--expect-npz-sha256") + 1], a1["sha256"])
        self.assertEqual(args[args.index("--npz") + 1], "/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz")

    def test_code_comes_from_the_deploy_clone(self):
        for name, kind, payload, _ in self.steps:
            if kind == "cmd":
                self.assertTrue(payload[0].startswith(TREE + "/"), name)
                self.assertTrue((REPO / payload[0][len(TREE) + 1:]).is_file(), name)

    def test_the_reweight_argv_parses_in_the_real_cli(self):
        with real_modules() as (gfr, _sup):
            got = {}
            gfr.cmd_reweight = lambda args: got.update(vars(args))
            for name, kind, payload, _ in self.steps:
                if not name.startswith("reweight"):
                    continue
                saved = sys.argv
                sys.argv = ["gen5d_flux_reweight.py", *payload[1]]
                with tempfile.TemporaryDirectory() as d:
                    sys.argv[sys.argv.index("--out-dir") + 1] = d     # main() makes the out dir
                    try:
                        gfr.main()
                    finally:
                        sys.argv = saved
                self.assertEqual((got["gen5d_dir"], got["gen5d_tree"], got["genie_dir"]),
                                 (f"{NEW}/gen5d", TREE, f"{NEW}/staged/{B.G_REL}"), name)
                self.assertEqual(got["generator"], name.split()[1])


class Redirect(unittest.TestCase):
    def test_the_real_modules_read_only_staged_copies(self):
        doc = real_doc()
        with real_modules() as (gfr, sup):
            try:
                B.redirect(gfr, sup, doc, NEW, TREE)
            except B.Stop as e:                              # a FAIL, not an ERROR (mutant scoring)
                self.fail(f"redirect refused the real modules: {e}")
            self.assertEqual(sup.OUT, f"{NEW}/gen5d_fluxfix")
            self.assertEqual(gfr.DEFAULTS["gen5d_dir"], f"{NEW}/gen5d")
            self.assertEqual(gfr.DEFAULTS["out_dir"], f"{NEW}/gen5d_fluxfix")
            self.assertEqual(gfr.DEFAULTS["gen5d_tree"], TREE)
            self.assertEqual(gfr.DEFAULTS["genie_dir"], f"{NEW}/staged/{B.G_REL}")
            self.assertEqual(gfr.DEFAULTS["gibuu_jobcard"], f"{NEW}/deploy/3d-unfolding/genie/work_gibuu/gibuu_mefhc_numu.job")
            self.assertEqual(sup.SUPP_FILES["nuwro"], f"{NEW}/gen5d_fluxfix/supp/nuwro/nuwro_supp_flat5d.root")
            for p in B.module_paths(gfr, sup):              # C-ORIGINALS, static: what ROOT's C++ will open
                self.assertTrue(p.startswith(NEW + "/") or p.startswith("/cvmfs/"), p)
            self.assertIn("load_phi_t(OUT)", (GENIE / "gen5d_flux_supplement.py").read_text())

    def test_unredirected_the_modules_name_the_originals(self):
        with real_modules() as (gfr, sup):
            self.assertEqual(sup.OUT, "/pscratch/sd/j/josephrb/s5p-20260926/gen5d_fluxfix")
            self.assertTrue(gfr.DEFAULTS["genie_dir"].startswith(ORIGINAL_ROOTS[0]))

    def test_a_module_path_left_on_an_original_stops(self):
        """redirect() re-checks every module path after it rewrites them: one it did not rewrite STOPs the job"""
        doc = real_doc()
        with real_modules() as (gfr, sup):
            gfr.DEFAULTS["a_new_input"] = "/pscratch/sd/j/josephrb/s5p-20260926/gen5d_fluxfix/x.root"
            with self.assertRaises(B.Stop) as cm:
                B.redirect(gfr, sup, doc, NEW, TREE)
            self.assertIn("outside the job root", str(cm.exception))

    def test_a_new_module_path_global_would_be_seen(self):
        """module_paths() lists every str global of sup that names a file; a new one must be added to it."""
        with real_modules() as (gfr, sup):
            names = sorted(k for k, v in vars(sup).items() if isinstance(v, str) and v.startswith("/") and not k.startswith("__"))
            self.assertEqual(names, ["FLUX_SUPP", "GRAPHS_100", "GRAPHS_50", "OUT", "S5P", "SUPP"])
            gnames = sorted(k for k, v in vars(gfr).items() if isinstance(v, str) and v.startswith("/") and not k.startswith("__"))
            self.assertEqual(gnames, ["REPO", "S5P"])

    def test_a_wrong_cvmfs_flux_refuses(self):
        doc = real_doc()
        B.entry(doc, "GiBUU flux (CVMFS)")["at"] = "/cvmfs/elsewhere.dat"
        with real_modules() as (gfr, sup), self.assertRaises(B.Stop):
            B.redirect(gfr, sup, doc, NEW, TREE)


class Guard(unittest.TestCase):
    """guard() is permanent for a process, so each case runs in a fresh interpreter."""

    def run_guarded(self, prefix, new, allow, target):
        code = ("import sys, importlib.util as u\n"
                f"s = u.spec_from_file_location('b', {str(HERE / 'eav139_order3_build.py')!r}); b = u.module_from_spec(s); s.loader.exec_module(b)\n"
                f"b.guard({new!r}, {allow!r}, prefix={prefix!r})\n"
                "try:\n"
                f"    open({target!r}, 'rb').close(); print('OPENED')\n"
                "except PermissionError as e:\n"
                "    print('REFUSED', e)\n")
        import subprocess
        return subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True).stdout

    def world(self, d):
        pre = Path(d, "ps")
        new = pre / "eav139-order3-20261214"
        orig = pre / "s5p-20260926/gen5d_fluxfix/phi_t.npz"
        a1 = pre / "eav139-b1-run2/out/of_inputs_5d_v2.npz"
        for p in (new / "staged/x.npz", orig, a1, Path(d, "outside.txt")):
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"x")
        return pre, new, orig, a1

    def test_an_original_is_refused_and_staged_a1_and_outside_files_open(self):
        with tempfile.TemporaryDirectory() as d:
            pre, new, orig, a1 = self.world(d)
            self.assertTrue(self.run_guarded(str(pre), str(new), [str(a1)], str(orig)).startswith("REFUSED C-ORIGINALS"))
            self.assertEqual(self.run_guarded(str(pre), str(new), [str(a1)], str(new / "staged/x.npz")).strip(), "OPENED")
            self.assertEqual(self.run_guarded(str(pre), str(new), [str(a1)], str(a1)).strip(), "OPENED")
            self.assertEqual(self.run_guarded(str(pre), str(new), [str(a1)], str(Path(d, "outside.txt"))).strip(), "OPENED")

    def test_a_symlink_inside_new_to_an_original_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            pre, new, orig, a1 = self.world(d)
            os.symlink(orig, new / "staged/link.npz")
            self.assertTrue(self.run_guarded(str(pre), str(new), [], str(new / "staged/link.npz")).startswith("REFUSED"))

    def test_a1_is_allowed_only_when_named(self):
        with tempfile.TemporaryDirectory() as d:
            pre, new, orig, a1 = self.world(d)
            self.assertTrue(self.run_guarded(str(pre), str(new), [], str(a1)).startswith("REFUSED"))

    def test_exec_mode_runs_a_script_under_the_guard(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            pre, new, orig, a1 = self.world(d)
            s = Path(d, "probe.py")
            s.write_text(f"import glob, sys\nprint(sys.argv[1:])\nopen({str(orig)!r}).close()\n")
            code = ("import sys, importlib.util as u\n"
                    f"s = u.spec_from_file_location('b', {str(HERE / 'eav139_order3_build.py')!r}); b = u.module_from_spec(s); s.loader.exec_module(b)\n"
                    f"b.P = {str(pre)!r}\n"
                    f"b.guard.__defaults__ = ((), {str(pre)!r})\n"
                    f"sys.exit(b.main(['exec', '--new', {str(new)!r}, '--', {str(s)!r}, 'a1', '--x']))\n")
            p = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
            self.assertIn("['a1', '--x']", p.stdout)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("C-ORIGINALS", p.stderr)


    def run_code(self, d, body):
        import subprocess
        pre, new, orig, a1 = self.world(d)
        code = ("import os, subprocess, sys, importlib.util as u\n"
                f"s = u.spec_from_file_location('b', {str(HERE / 'eav139_order3_build.py')!r}); b = u.module_from_spec(s); s.loader.exec_module(b)\n"
                f"b.guard({str(new)!r}, [], prefix={str(pre)!r})\n"
                f"ORIG, NEW = {str(orig)!r}, {str(new)!r}\n"
                "try:\n" + "".join("    " + l + "\n" for l in body.splitlines()) +
                "    print('DONE')\n"
                "except PermissionError as e:\n"
                "    print('REFUSED', e)\n")
        return subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True).stdout

    def test_a_hard_link_to_an_original_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            out = self.run_code(d, "os.link(ORIG, NEW + '/staged/hl.npz')")
            self.assertTrue(out.startswith("REFUSED C-ORIGINALS: os.link"), out)

    def test_a_child_whose_argv_names_an_original_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            for body in ("subprocess.run(['cat', ORIG])", "subprocess.run(['cmd', '--in=' + ORIG])",
                         "os.system('cat ' + ORIG)"):
                out = self.run_code(d, body)
                self.assertTrue(out.startswith("REFUSED C-ORIGINALS"), (body, out))
            out = self.run_code(d, "subprocess.run(['true', NEW + '/staged/x.npz'])")
            self.assertEqual(out.strip(), "DONE")


class Verify(unittest.TestCase):
    def test_all_good(self):
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            self.assertEqual(B.verify(doc, "before", d), 6)
            self.assertEqual(json.loads((Path(d) / "verify-before.json").read_text())["bad"], [])

    def test_a_changed_staged_file_stops(self):
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            Path(d, doc["inputs"][0]["at"]).write_bytes(b"changed\n")
            with self.assertRaises(B.Stop):
                B.verify(doc, "after", d)

    def test_a_changed_cnull_ref_stops(self):
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            Path(d, doc["cnull"]["supp"]["at"]).write_bytes(b"changed\n")
            with self.assertRaises(B.Stop):
                B.verify(doc, "before", d)

    def test_a_missing_in_place_input_stops(self):
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            os.unlink(doc["inputs"][-1]["at"])
            with self.assertRaises(B.Stop):
                B.verify(doc, "before", d)

    def test_schema_1_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "inputs.json")
            p.write_text(json.dumps({"schema": "eav139-order3-inputs/1"}))
            with self.assertRaises(B.Stop):
                B.load_inputs(p)


    def test_an_extra_staged_file_stops(self):
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            Path(d, "staged", "task81").mkdir()
            Path(d, "staged", "task81", "FinalEvents.dat").write_bytes(b"extra\n")
            with self.assertRaises(B.Stop) as cm:
                B.verify(doc, "before", d)
            self.assertIn("1 file(s)", str(cm.exception))
            self.assertIn("extra " + str(Path(d, "staged/task81/FinalEvents.dat")),
                          json.loads(Path(d, "verify-before.json").read_text())["bad"])

    def test_a_symlinked_staged_top_stops(self):
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            os.rename(Path(d, "staged"), Path(d, "real"))
            os.symlink(Path(d, "real"), Path(d, "staged"))
            with self.assertRaises(B.Stop) as cm:
                B.verify(doc, "before", d)
            self.assertIn("is not a directory", str(cm.exception))
            self.assertFalse(Path(d, "verify-before.json").exists())

    def test_a_missing_staged_file_is_named(self):
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            Path(d, doc["inputs"][1]["at"]).unlink()
            with self.assertRaises(B.Stop):
                B.verify(doc, "before", d)
            self.assertIn("missing " + str(Path(d, doc["inputs"][1]["at"])),
                          json.loads(Path(d, "verify-before.json").read_text())["bad"])

    def test_an_unreadable_staged_dir_stops(self):
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            sub = Path(d, "staged", "locked")
            sub.mkdir()
            sub.chmod(0)
            try:
                with self.assertRaises(B.Stop) as cm:
                    B.verify(doc, "before", d)
                self.assertIn("walk", str(cm.exception))
            finally:
                sub.chmod(0o700)

    def test_a_hard_linked_staged_file_stops(self):
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            os.link(Path(d, doc["inputs"][0]["at"]), Path(d, "hl.bin"))
            with self.assertRaises(B.Stop):
                B.verify(doc, "before", d)
            self.assertIn("not a single-link regular file " + str(Path(d, doc["inputs"][0]["at"])),
                          json.loads(Path(d, "verify-before.json").read_text())["bad"])

    def test_no_input_is_hashed_through_a_symlinked_staged_dir(self):
        # read 3: a stale staged/sub symlink put sub's leaves in `missing`, yet verify hashed them through the link
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            sub = Path(d, "staged", "sub")
            sub.mkdir()
            (sub / "leaf.bin").write_bytes(b"leaf\n")
            doc["inputs"].append({"role": "leaf", "stage": "hpss", "at": "staged/sub/leaf.bin",
                                  "sha256": hashlib.sha256(b"leaf\n").hexdigest()})
            self.assertEqual(B.verify(doc, "before", d), 7)
            Path(d, "verify-before.json").unlink()
            os.rename(sub, Path(d, "elsewhere"))
            os.symlink(Path(d, "elsewhere"), sub)
            hashed, real = [], B.sha256
            B.sha256 = lambda p: hashed.append(p) or real(p)
            try:
                with self.assertRaises(B.Stop):
                    B.verify(doc, "before", d)
            finally:
                B.sha256 = real
            leaf = str(sub / "leaf.bin")
            self.assertNotIn(leaf, hashed)
            self.assertIn(f"missing {leaf}", json.loads(Path(d, "verify-before.json").read_text())["bad"])

    def test_a_staged_symlink_stops(self):
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            os.symlink("/etc/hosts", Path(d, "staged", "lnk"))
            with self.assertRaises(B.Stop):
                B.verify(doc, "before", d)

    def test_the_originals_atime_is_recorded_and_a_move_is_reported(self):
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            o = Path(d, "orig.bin")
            o.write_bytes(b"o")
            os.utime(o, ns=(10**18, 10**18))
            doc["inputs"][0]["path"] = str(o)
            B.verify(doc, "before", d)
            rec = json.loads(Path(d, "verify-before.json").read_text())
            self.assertEqual(rec["originals_atime_ns"], {str(o): 10**18})
            os.utime(o, ns=(10**18 + 5, 10**18))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                B.verify(doc, "after", d)
            self.assertEqual(json.loads(Path(d, "verify-after.json").read_text())["originals_atime_moved"], [str(o)])
            self.assertIn("NOTE originals_atime_moved 1", buf.getvalue())


class Build(unittest.TestCase):
    def run_build(self, d, steps, rc=0, write=None):
        saved_plan = B.plan
        B.plan = lambda doc, new, tree: steps

        def runner(script, args):
            if (rc == 0) if write is None else write:
                Path(args[-1]).write_bytes(b"x")
            return rc
        try:
            return B.build({"inputs": []}, d, f"{d}/tree", log=lambda *a: None, runner=runner, install_guard=False)
        finally:
            B.plan = saved_plan

    def test_runs_and_writes_a_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "gen5d").mkdir()
            rec = self.run_build(d, [("s", "cmd", ("x.py", [f"{d}/gen5d/a.npz"]), [f"{d}/gen5d/a.npz"])])
            self.assertEqual([p["path"] for p in rec["products"]], [f"{d}/gen5d/a.npz"])
            self.assertTrue((Path(d) / "order3-receipt.json").exists())

    def test_the_receipt_omits_staged_npz(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "gen5d").mkdir()
            Path(d, "staged").mkdir()
            Path(d, "staged/phi_t.npz").write_bytes(b"s")
            rec = self.run_build(d, [("s", "cmd", ("x.py", [f"{d}/gen5d/a.npz"]), [f"{d}/gen5d/a.npz"])])
            self.assertEqual(len(rec["products"]), 1)

    def test_a_nonzero_rc_stops(self):
        # the step WROTE its output and still failed: only the rc can stop it (mutant r1 RC_OFF survived without this)
        with tempfile.TemporaryDirectory() as d, self.assertRaises(B.Stop):
            self.run_build(d, [("s", "cmd", ("x.py", [f"{d}/a.npz"]), [f"{d}/a.npz"])], rc=2, write=True)

    def test_an_existing_output_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(B.Stop):
            Path(d, "a.npz").write_bytes(b"old")
            self.run_build(d, [("s", "cmd", ("x.py", [f"{d}/a.npz"]), [f"{d}/a.npz"])])

    def test_an_output_outside_new_stops(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as e, self.assertRaises(B.Stop):
            self.run_build(d, [("s", "cmd", ("x.py", [f"{e}/a.npz"]), [f"{e}/a.npz"])])

    def test_a_missing_output_stops(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(B.Stop):
            self.run_build(d, [("s", "cmd", ("x.py", [f"{d}/other.npz"]), [f"{d}/a.npz"])])

    def test_the_default_runner_goes_through_exec_mode(self):
        import inspect
        src = inspect.getsource(B.guarded_runner)
        self.assertIn('"exec", "--new", new', src)
        self.assertIn('argv += ["--allow", a]', src)



class Main(unittest.TestCase):
    def test_new_must_be_an_order3_dir(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = B.main(["verify", "--inputs", "x", "--new", "/tmp", "--tree", "t", "--tag", "before"])
        self.assertEqual((rc, out.getvalue().startswith("[STOP] ")), (B.EXIT_STOP, True))
        # a directory INSIDE an order 3 root is not one (existing dirs, so only the name rule can refuse)
        saved = B.P
        with tempfile.TemporaryDirectory() as d:
            top = Path(d, "eav139-order3-20261214")
            (top / "sub").mkdir(parents=True)
            (Path(d) / "other").mkdir()
            try:
                B.P = d
                self.assertTrue(B.check_new(str(top)))
                self.assertFalse(B.check_new(str(top / "sub")))
                self.assertFalse(B.check_new(str(Path(d) / "other")))
            finally:
                B.P = saved


class FakeTree:
    def __init__(self, names):
        self.names = names

    def GetListOfBranches(self):
        return [types.SimpleNamespace(GetName=(lambda n=n: n)) for n in self.names]


def fake_root(files, calls=None):
    """A stand-in for PyROOT's TFile.Open / Get / RDataFrame.AsNumpy over {path: (names, arrays, nTotal)}. It models
    the interface converter_control uses; it is NOT evidence that real files behave so (no real pair is reachable)."""
    calls = [] if calls is None else calls

    class F:
        def __init__(self, path):
            self.path, self.spec = path, files.get(path)

        def IsZombie(self):
            return self.spec is None

        def Get(self, name):
            names, _, nt = self.spec
            if name == "nuwro_obs":
                return FakeTree(names) if names is not None else None
            if name == "nTotal":
                return types.SimpleNamespace(GetVal=lambda: nt) if nt is not None else None
            return None

        def Close(self):
            pass

    def open_(path):
        calls.append(("open", path))
        if files.get(path) == "raise":            # PyROOT 6.28 raises OSError on a failed open
            raise OSError(f"Failed to open file {path}")
        return F(path)

    def as_numpy(path, cols):
        arrays = files[path][1]
        miss = [c for c in cols if c not in arrays]
        if miss:                                  # RDataFrame raises on an unknown column
            raise RuntimeError(f"Unknown column: {miss[0]}")
        return {c: arrays[c] for c in cols}

    def rdf(tree, path):
        calls.append(("rdf", tree, path))
        return types.SimpleNamespace(AsNumpy=lambda cols: as_numpy(path, cols))

    return types.SimpleNamespace(TFile=types.SimpleNamespace(Open=open_), RDataFrame=rdf,
                                 gROOT=types.SimpleNamespace(SetBatch=lambda b: None))


class CNull(unittest.TestCase):
    """rev 11: C-NULL is MP-3b's C1 (branches + nTotal) on the fresh file, and a whole-file digest on the frozen one."""

    def setUp(self):
        import numpy
        self.np = numpy
        self._td = tempfile.TemporaryDirectory()
        self.d = self._td.name
        self.doc = doc_with(self.d)
        Path(self.d, "cnull").mkdir()
        self.files = {}
        for k in ("p1", "supp"):
            fresh = Path(self.d, "cnull", f"cnull_{k}.root")
            fresh.write_bytes(b"fresh bytes differ from the frozen file " + k.encode())   # as on NERSC (bfb84479)
            frozen = os.path.join(self.d, self.doc["cnull"][k]["at"])
            for path in (str(fresh), frozen):
                self.files[path] = (sorted(B.C1_BRANCHES), self.arrays(), 250000.0)

    def tearDown(self):
        self._td.cleanup()

    def arrays(self, n=5):
        np = self.np
        a = {k: np.arange(n, dtype=np.float64) * 0.5 for k in B.C1_BRANCHES}
        for k in ("cc", "dyn", "hitnuc"):
            a[k] = np.arange(n, dtype=np.int32)
        a["weight"][1] = np.nan                    # equal_nan, as converter_control
        return a

    def fresh(self, k="p1"):
        return str(Path(self.d, "cnull", f"cnull_{k}.root"))

    def run_cnull(self, calls=None):
        return B.cnull(self.doc, self.d, ROOT=fake_root(self.files, calls), np=self.np)

    def record(self):
        return json.loads(Path(self.d, "cnull", "cnull.json").read_text())

    def stop_of(self, fn):
        """The Stop message fn raises; any other exception is a test FAILURE, not an ERROR (read 1 of rev 11: an
        unwrapped PyROOT exception must fail a test, so its mutant is killed rather than invalid)."""
        err = None
        try:
            fn()
        except B.Stop as e:
            return str(e)
        except Exception as e:                           # noqa: BLE001 -- the point of the helper
            err = repr(e)
        # fail OUTSIDE the except: a chained traceback would start a line with the original exception's name, which
        # the mutant runner's BROKEN pattern reads as a broken module (CNULL_IMPORT_UNWRAPPED, slot run at 67df89cf)
        self.fail(f"not a Stop: {err}" if err else "no Stop")

    def passing(self):
        """run_cnull() where a pass is expected: any exception, a Stop included, is a test FAILURE."""
        err = None
        try:
            return self.run_cnull()
        except Exception as e:                           # noqa: BLE001
            err = repr(e)
        self.fail(f"C-NULL did not pass: {err}")         # outside the except, as in stop_of

    def test_c1_branches_are_the_mp3b_c1_record_and_the_135_macro(self):
        import re
        rec = json.loads((REPO / "docs/orchestration/state/measurement-paper/phase1/mp3b/runA/out_r2/build_k0/"
                          "mp3b_build.json").read_text())
        for k in ("C12_p1", "C12_supp"):
            self.assertEqual(list(rec["stages"]["C1_converter"][k]["branches_bitwise_equal"]), list(B.C1_BRANCHES))
        mac = subprocess.run(["git", "-C", str(REPO), "show", "2953727fc^:3d-unfolding/genie/nuwro_to_flat_5d.C"],
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(tuple(re.findall(r'o->Branch\("(\w+)"', mac)), B.C1_BRANCHES)
        self.assertIn('new TTree("nuwro_obs"', mac)
        self.assertIn('TParameter<double>("nTotal"', mac)
        src = (REPO / "measurement-paper/phase1/mp3b/mp3b_build.py").read_text()
        self.assertIn("FLAT_BRANCHES = " + json.dumps(list(B.C1_BRANCHES)) + "\n", src)

    def test_equal_trees_pass_although_the_file_bytes_differ(self):
        rec = self.passing()
        self.assertTrue(rec["pass"])
        got = self.record()
        self.assertEqual(got, rec)
        self.assertEqual(sorted(got["files"]), ["p1", "supp"])
        for k in ("p1", "supp"):
            r = got["files"][k]
            self.assertTrue(r["pass"])
            self.assertNotEqual(r["fresh_sha256"], r["frozen_sha256"])
            self.assertEqual(r["frozen_sha256"], self.doc["cnull"][k]["sha256"])
            self.assertEqual(sorted(r["branches_bitwise_equal"]), sorted(B.C1_BRANCHES))
        self.assertEqual(got["branches"], list(B.C1_BRANCHES))

    def test_one_changed_value_in_any_branch_stops(self):
        for b in B.C1_BRANCHES:
            with self.subTest(branch=b):
                self.tearDown()
                self.setUp()
                a = self.arrays()
                a[b] = a[b].copy()
                a[b][3] = a[b][3] + 1
                self.files[self.fresh()] = (sorted(B.C1_BRANCHES), a, 250000.0)
                with self.assertRaises(B.Stop) as e:
                    self.run_cnull()
                self.assertIn(f"C-NULL FAIL p1: branches differ ['{b}']", str(e.exception))
                self.assertFalse(self.record()["pass"])

    def test_a_dtype_change_stops(self):
        a = self.arrays()
        a["cc"] = a["cc"].astype(self.np.int64)          # the same values, another type
        self.files[self.fresh()] = (sorted(B.C1_BRANCHES), a, 250000.0)
        with self.assertRaisesRegex(B.Stop, r"branches differ \['cc'\]"):
            self.run_cnull()

    def test_ntotal_entries_and_branch_names_each_stop(self):
        np = self.np
        short = {k: v[:4] for k, v in self.arrays().items()}
        empty = {k: v[:0] for k, v in self.arrays().items()}
        cases = {"nTotal": (sorted(B.C1_BRANCHES), self.arrays(), 249999.0),
                 "entries": (sorted(B.C1_BRANCHES), short, 250000.0),
                 "missing name": (sorted(B.C1_BRANCHES[1:]), self.arrays(), 250000.0)}
        for name, spec in cases.items():
            with self.subTest(case=name):
                self.tearDown()
                self.setUp()
                self.files[self.fresh()] = spec
                with self.assertRaisesRegex(B.Stop, r"^C-NULL FAIL p1: "):
                    self.run_cnull()
        with self.subTest(case="both empty"):     # equal but empty is not a pass
            self.tearDown()
            self.setUp()
            for path in list(self.files):
                self.files[path] = (sorted(B.C1_BRANCHES), empty, 0.0)
            with self.assertRaisesRegex(B.Stop, r"^C-NULL FAIL p1: "):
                self.run_cnull()
        self.assertTrue(np)

    def test_a_missing_c1_branch_names_itself(self):
        self.files[self.fresh()] = (sorted(B.C1_BRANCHES[1:]), self.arrays(), 250000.0)
        calls = []
        with self.assertRaisesRegex(B.Stop, r"^C-NULL FAIL p1: .*cnull_p1.root lacks the C1 branch\(es\) \['cc'\]$"):
            self.run_cnull(calls)
        self.assertNotIn("rdf", [c[0] for c in calls])

    def test_extra_branches_are_recorded_not_gated(self):
        # read 1 of rev 11: C1 proved the twelve; a further branch in either file is recorded, not a failure
        self.files[self.fresh()] = (sorted(B.C1_BRANCHES + ("extra",)), self.arrays(), 250000.0)
        frozen = os.path.join(self.d, self.doc["cnull"]["supp"]["at"])
        self.files[frozen] = (sorted(B.C1_BRANCHES + ("zz", "aa")), self.arrays(), 250000.0)
        rec = self.passing()
        self.assertTrue(rec["pass"])
        got = self.record()["files"]
        self.assertEqual(sorted(got), ["p1", "supp"])
        self.assertEqual((got["p1"]["branches_extra_fresh"], got["p1"]["branches_extra_frozen"]), (["extra"], []))
        self.assertEqual((got["supp"]["branches_extra_fresh"], got["supp"]["branches_extra_frozen"]), ([], ["aa", "zz"]))

    def test_a_supp_failure_after_a_p1_pass_stops(self):
        a = self.arrays()
        a["Q2"] = a["Q2"] * 2
        self.files[self.fresh("supp")] = (sorted(B.C1_BRANCHES), a, 250000.0)
        with self.assertRaisesRegex(B.Stop, r"^C-NULL FAIL supp: branches differ \['Q2'\]"):
            self.run_cnull()
        got = self.record()
        self.assertEqual((got["files"]["p1"]["pass"], got["files"]["supp"]["pass"], got["pass"]), (True, False, False))

    def test_the_frozen_reference_keeps_its_whole_file_digest(self):
        Path(self.d, self.doc["cnull"]["p1"]["at"]).write_bytes(b"changed\n")
        calls = []
        with self.assertRaisesRegex(B.Stop, r"^C-NULL FAIL p1: the frozen reference .* is [0-9a-f]{64}, not "):
            self.run_cnull(calls)
        self.assertEqual(calls, [])                     # refused before ROOT opened anything
        self.assertFalse(Path(self.d, "cnull", "cnull.json").exists())

    def test_a_missing_or_linked_fresh_file_stops(self):
        os.remove(self.fresh())
        with self.assertRaisesRegex(B.Stop, r"^C-NULL FAIL p1: no fresh "):
            self.run_cnull()
        os.symlink(os.path.join(self.d, self.doc["cnull"]["p1"]["at"]), self.fresh())
        with self.assertRaisesRegex(B.Stop, r"^C-NULL FAIL p1: no fresh "):
            self.run_cnull()

    def test_an_unreadable_file_tree_or_ntotal_stops(self):
        no_q2 = {k: v for k, v in self.arrays().items() if k != "Q2"}
        for name, spec, rx in (("zombie", None, "ROOT cannot open .*cnull_p1.root$"),
                               ("open raises", "raise", "ROOT cannot open .*cnull_p1.root: Failed to open file"),
                               ("no tree", (None, {}, 1.0), ".*cnull_p1.root has no nuwro_obs tree$"),
                               ("no nTotal", (sorted(B.C1_BRANCHES), self.arrays(), None), ".*cnull_p1.root has no nTotal$"),
                               ("AsNumpy raises", (sorted(B.C1_BRANCHES), no_q2, 250000.0),
                                "cannot read the C1 branches of .*cnull_p1.root: Unknown column: Q2$")):
            with self.subTest(case=name):
                self.tearDown()
                self.setUp()
                self.files[self.fresh()] = spec
                self.assertRegex(self.stop_of(self.run_cnull), "^C-NULL FAIL p1: " + rx)
                self.assertFalse(Path(self.d, "cnull", "cnull.json").exists())

    def test_a_pyroot_import_failure_is_a_stop(self):
        saved = sys.modules.get("ROOT", "absent")
        sys.modules["ROOT"] = None                       # makes `import ROOT` raise ImportError
        try:
            msg = self.stop_of(lambda: B.cnull(self.doc, self.d, np=self.np))
            self.assertRegex(msg, r"^C-NULL: PyROOT is not usable in this environment: (ImportError|ModuleNotFoundError)\(")
        finally:
            if saved == "absent":
                del sys.modules["ROOT"]
            else:
                sys.modules["ROOT"] = saved
        self.assertFalse(Path(self.d, "cnull", "cnull.json").exists())

    def test_an_existing_record_is_never_overwritten(self):
        Path(self.d, "cnull", "cnull.json").write_text("{}\n")
        calls = []
        with self.assertRaisesRegex(B.Stop, r"cnull.json exists; refusing to overwrite$"):
            self.run_cnull(calls)
        self.assertEqual(calls, [])                      # refused before ROOT opened anything
        self.assertEqual(Path(self.d, "cnull", "cnull.json").read_text(), "{}\n")

    def test_a_record_that_appears_during_the_compare_is_a_stop_not_overwritten(self):
        out = Path(self.d, "cnull", "cnull.json")
        root = fake_root(self.files)
        rdf = root.RDataFrame

        def racing_rdf(tree, path):                      # another writer lands the record mid-compare
            if not out.exists():
                out.write_text("{\"other\": 1}\n")
            return rdf(tree, path)
        root.RDataFrame = racing_rdf
        msg = self.stop_of(lambda: B.cnull(self.doc, self.d, ROOT=root, np=self.np))
        self.assertRegex(msg, r"cnull.json exists; refusing to overwrite \(O_EXCL\)$")
        self.assertEqual(out.read_text(), "{\"other\": 1}\n")

    def run_main(self, change=None):
        """main(['cnull', ...]) in a child (guard() is permanent), with a fake ROOT module in sys.modules."""
        new = Path(self.d, "eav139-order3-20261214")
        new.mkdir()
        doc = doc_with(str(new))
        Path(new, "cnull").mkdir()
        for k in ("p1", "supp"):
            Path(new, "cnull", f"cnull_{k}.root").write_bytes(b"fresh " + k.encode())
        Path(new, "inputs.json").write_text(json.dumps(doc))
        code = ("import importlib.util as u, sys, types, numpy as np\n"
                f"sys.path.insert(0, {str(HERE)!r})\n"
                f"s = u.spec_from_file_location('b', {str(HERE / 'eav139_order3_build.py')!r}); b = u.module_from_spec(s)\n"
                "s.loader.exec_module(b)\n"
                f"t = u.spec_from_file_location('t', {str(Path(__file__).resolve())!r}); tm = u.module_from_spec(t)\n"
                "t.loader.exec_module(tm)\n"
                f"b.P = {self.d!r}; new = {str(new)!r}\n"
                "def arr():\n"
                "    a = {k: np.arange(5, dtype=np.float64) for k in b.C1_BRANCHES}\n"
                "    return a\n"
                "files = {}\n"
                "for k in ('p1', 'supp'):\n"
                "    for p in (new + '/cnull/cnull_' + k + '.root', new + '/staged/cnull_' + k + '.root'):\n"
                "        files[p] = (sorted(b.C1_BRANCHES), arr(), 7.0)\n"
                + (change or "") +
                "sys.modules['ROOT'] = tm.fake_root(files)\n"
                "sys.exit(b.main(['cnull', '--inputs', new + '/inputs.json', '--new', new, '--tree', new + '/deploy']))\n")
        p = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
        return p.returncode, p.stdout, p.stderr, doc

    def test_main_prints_the_exact_line_the_fetch_requires(self):
        import re
        rc, out, err, doc = self.run_main()
        self.assertEqual(rc, 0, out + err)
        u = r"20\d\d-[01]\d-[0-3]\dT[0-2]\d:[0-5]\d:[0-5]\dZ"       # the fetch's U (eav139_order3_connect.sh)
        rx = r"C-NULL PASS p1 %s supp %s %s" % (doc["cnull"]["p1"]["sha256"], doc["cnull"]["supp"]["sha256"], u)
        self.assertEqual([ln for ln in out.splitlines() if re.fullmatch(rx, ln)], out.splitlines())
        self.assertEqual(len(out.splitlines()), 1)
        conn = (HERE / "eav139_order3_connect.sh").read_text()
        self.assertEqual(re.findall(r'^U = r"([^"]+)"$', conn, re.M), [u])
        self.assertIn('if not one(r"C-NULL PASS p1 %s supp %s %s" % (c["p1"]["sha256"], c["supp"]["sha256"], U)):', conn)

    def test_main_stops_with_rc_3_and_no_pass_line(self):
        rc, out, err, _ = self.run_main("files[new + '/cnull/cnull_supp.root'][1]['pt'][2] = 9.0\n")
        self.assertEqual(rc, B.EXIT_STOP, out + err)
        self.assertEqual(out.splitlines(), [l for l in out.splitlines() if l.startswith("[STOP] C-NULL FAIL supp: ")])
        self.assertNotIn("C-NULL PASS", out)


class Label(unittest.TestCase):
    """The product meta's E_avail label states the charged-pion mass the code computes with (the director, 12-12):
    read from the sources' syntax trees, because genie_to_xsec3d imports ROOT."""

    @staticmethod
    def constants():
        import ast
        tree = ast.parse((GENIE / "genie_to_xsec3d.py").read_text())
        out = {}
        for n in tree.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                if n.targets[0].id in ("MASS_PI_PM", "MASS_P"):
                    out[n.targets[0].id] = ast.literal_eval(n.value)
        return out

    def label(self):
        import ast
        tree = ast.parse((GENIE / "gen_to_xsec5d.py").read_text())
        vals = [v for n in ast.walk(tree) if isinstance(n, ast.Dict)
                for k, v in zip(n.keys, n.values) if isinstance(k, ast.Constant) and k.value == "eavail"]
        defs = [v for v in vals if "GetEAvailableTrue" in ast.unparse(v)]     # the definitions entry, not the edges
        self.assertEqual(len(defs), 1)
        node = defs[0]
        self.assertIsInstance(node, ast.BinOp)
        self.assertIsInstance(node.op, ast.Mod)
        args = [ast.unparse(x) for x in node.right.elts]
        self.assertEqual(args, ["g3d.MASS_PI_PM", "g3d.MASS_P"])        # the computing constants, never a literal
        c = self.constants()
        return ast.literal_eval(node.left) % (c["MASS_PI_PM"], c["MASS_P"])

    def test_the_label_carries_the_computing_pion_mass(self):
        c = self.constants()
        self.assertEqual(c["MASS_PI_PM"], 0.13957)
        lab = self.label()
        self.assertIn("pi+- +E-0.13957,", lab)
        self.assertNotIn("0.135,", lab)

    def test_the_root_expression_uses_the_same_constant(self):
        src = (GENIE / "gen_to_xsec5d.py").read_text()
        self.assertIn('""" % (g3d.MASS_PI_PM, g3d.MASS_P)', src)
        self.assertNotIn("0.135", src)


class SBatch(unittest.TestCase):
    SRC = (HERE / "eav139_order3.sbatch").read_text()
    CODE = "".join(ln for ln in SRC.splitlines(keepends=True) if not ln.lstrip().startswith("#"))

    def git_blob_sha(self, rev):
        import subprocess
        b = subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:3d-unfolding/genie/nuwro_to_flat_5d.C"],
                           capture_output=True, check=True).stdout
        return hashlib.sha256(b).hexdigest()

    def test_home_and_conda_are_explicit_and_verified(self):
        self.assertIn("\nexport HOME=/global/homes/j/josephrb\n", self.SRC)
        self.assertIn("\nENV_PREFIX=/global/homes/j/josephrb/.conda/envs/root_6_28\n", self.SRC)
        self.assertIn('[ "${CONDA_PREFIX:-}" = "$ENV_PREFIX" ] ||', self.SRC)
        self.assertIn('[ "$(command -v python3)" = "$ENV_PREFIX/bin/python3" ] ||', self.SRC)
        self.assertEqual(self.SRC.count("( conda_on || exit 3\n"), 3)       # rev 11: verify before, C-NULL (2b), build+after
        self.assertNotIn("$HOME/.conda", self.SRC)
        # rev 7: the string alone locked in job 63095589's defect (an empty shim dir); the shim tests below check that
        # the dir is filled with the pinned libraries before either source of setup_nuwro.sh
        self.assertEqual(self.CODE.count("GENIE_COMPAT=$NEW/env/genie_compat"), 3)     # rev 11: probe, 135, 139
        self.assertIn('source "$NEW/env/nuwro/setup_nuwro.sh" > "$NEW/env/nuwro/setup.log" 2>&1 || {', self.SRC)
        for src in ('source "$NEW/env/probe/setup_nuwro.sh"', 'source "$NEW/env/nuwro/setup_nuwro.sh"',
                    'source "$NEW/env/nuwro139/setup_nuwro.sh"'):
            self.assertLess(self.at(self.SRC, "\nshim libssl.so.10 "), self.at(self.SRC, src), src)

    def test_conda_on_fails_closed_on_a_wrong_env(self):
        import subprocess
        fn = self.SRC[self.SRC.index("conda_on() {"):self.SRC.index("\n}\n", self.SRC.index("conda_on() {")) + 3]
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d, "conda")
            fake.write_text("#!/bin/bash\necho 'conda() { export CONDA_PREFIX=/wrong; }'\n")
            fake.chmod(0o755)
            body = fn.replace("/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda", str(fake))
            p = subprocess.run(["bash", "-c", f"NEW={d}; ENV_PREFIX=/env; {body}\nconda_on; echo rc=$?"],
                               capture_output=True, text=True)
            self.assertIn("rc=1", p.stdout)
            self.assertIn("CONDA_PREFIX is '/wrong'", p.stdout)

    def sbatch_lines(self, first, last):
        """the job script's lines from the one starting `first` through the next one starting `last`, verbatim"""
        lines = self.SRC.split("\n")
        i = [k for k, ln in enumerate(lines) if ln.startswith(first)]
        self.assertEqual(len(i), 1, first)
        j = next((k for k in range(i[0], len(lines)) if lines[k].startswith(last)), None)
        self.assertIsNotNone(j, last)
        return "\n".join(lines[i[0]:j + 1]) + "\n"

    def run_bash(self, code, env):
        p = subprocess.run(["bash", "-c", code], capture_output=True, text=True, env={"PATH": os.environ["PATH"], **env})
        return p.returncode, p.stdout + p.stderr

    def test_m_and_the_inputs_digest_are_checked_before_any_read(self):
        keys = ('[ "$(git -C "$T" rev-parse HEAD)" = "$M" ]', '[ "$(sha256sum "$NEW/inputs.json" | cut -c1-64)" = "$INPUTS_SHA" ]',
                '"${DRV[@]}" verify')
        self.assertEqual([self.SRC.count(k) for k in keys], [1, 1, 2])
        i_m, i_in, i_first_read = (self.SRC.find(k) for k in keys)
        self.assertLess(max(i_m, i_in), i_first_read)
        self.assertIn("\nINPUTS_SHA=__INPUTS_SHA__\nM=__M__\n", self.SRC)
        # executed: the two gate lines, verbatim, on a real git clone and a real inputs.json
        code = self.sbatch_lines('[ "$(git -C "$T" rev-parse HEAD)" = "$M" ]', '[ "$(sha256sum "$NEW/inputs.json"')
        with tempfile.TemporaryDirectory() as d:
            t, new = Path(d, "deploy"), Path(d, "new")
            new.mkdir()
            git = ["git", "-C", str(t), "-c", "user.name=t", "-c", "user.email=t@invalid", "-c", "core.hooksPath=/dev/null"]
            subprocess.run(["git", "init", "-q", str(t)], check=True)
            subprocess.run(git + ["commit", "-q", "--allow-empty", "-m", "x"], check=True)
            m = subprocess.run(["git", "-C", str(t), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
            (new / "inputs.json").write_text("{}\n")
            ish = hashlib.sha256(b"{}\n").hexdigest()
            good = {"T": str(t), "NEW": str(new), "M": m, "INPUTS_SHA": ish}
            self.assertEqual(self.run_bash(code, good)[0], 0)
            rc, out = self.run_bash(code, {**good, "M": "0" * 40})
            self.assertEqual((rc, "[STOP] deploy is not at" in out), (2, True), out)
            rc, out = self.run_bash(code, {**good, "INPUTS_SHA": "0" * 64})
            self.assertEqual((rc, "[STOP] inputs.json is not" in out), (2, True), out)

    def test_umask_and_fresh_job_dirs(self):
        self.assertIn("\numask 077\n", self.SRC)
        self.assertNotIn("mkdir -p", self.SRC)
        # executed: the loop, verbatim; an existing dir or a link is REFUSED by name (not merely a failed mkdir)
        code = self.sbatch_lines("for d in code env tmp gen5d gen5d_fluxfix cnull; do", "done")
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_bash(code, {"NEW": d})[0], 0)
            self.assertEqual(sorted(os.listdir(d)), ["cnull", "code", "env", "gen5d", "gen5d_fluxfix", "tmp"])
        for pre in ("code", "cnull", "link"):
            with tempfile.TemporaryDirectory() as d:
                if pre == "link":
                    os.symlink(os.path.join(d, "nowhere"), os.path.join(d, "env"))
                    name = "env"
                else:
                    os.mkdir(os.path.join(d, pre))
                    name = pre
                rc, out = self.run_bash(code, {"NEW": d})
                self.assertEqual(rc, 2, out)
                self.assertIn(f"[STOP] {d}/{name} exists", out)

    def test_syntax(self):
        import subprocess
        filled = self.SRC.replace("__ROOT__", "/pscratch/sd/j/josephrb/eav139-order3-20261214").replace(
            "__M__", "a" * 40).replace("__INPUTS_SHA__", "b" * 64)
        self.assertNotIn("__", "".join(ln for ln in filled.splitlines() if not ln.startswith("#") or ln.startswith("#SBATCH")))
        self.assertEqual(subprocess.run(["bash", "-n"], input=filled.encode()).returncode, 0)

    def test_the_job_name_is_seen_by_the_eav139_fence(self):
        self.assertIn("\n#SBATCH -J eav139_order3\n", self.SRC)
        for line in ("#SBATCH -o __ROOT__/job-%j.out", "#SBATCH -e __ROOT__/job-%j.err", "#SBATCH --licenses=scratch",
                     "#SBATCH --no-requeue"):
            self.assertIn("\n" + line + "\n", self.SRC)
        self.assertNotIn('echo "STOP', self.CODE)          # the fetch greps ^[STOP]
        self.assertIn("\nNEW=__ROOT__\n", self.SRC)

    def test_macro_pins_are_the_git_blobs(self):
        import re
        self.assertIn(f"\nMACRO135_SHA={self.git_blob_sha('2953727fc^')}\n", self.SRC)
        self.assertIn(f"\nMACRO139_SHA={self.git_blob_sha('HEAD')}\n", self.SRC)
        self.assertIn("git -C \"$T\" show 2953727fc^:3d-unfolding/genie/nuwro_to_flat_5d.C", self.SRC)
        self.assertEqual(len(re.findall(r'\[ "\$got13[59]" = "\$MACRO13[59]_SHA" \]', self.SRC)), 2)

    def test_the_stage_marker_must_be_exact_bytes(self):
        # executed (read 2): grep -qx accepted extra lines or a missing newline; cmp takes only the exact bytes
        code = self.sbatch_lines("printf 'STAGE PASS\\n' | cmp -s -", "printf 'STAGE PASS\\n' | cmp -s -")
        for body, rc in ((b"STAGE PASS\n", 0), (b"STAGE PASS", 2), (b"STAGE PASS\nSTAGE PASS\n", 2),
                         (b"x\nSTAGE PASS\n", 2), (b"STAGE PASS \n", 2), (None, 2)):
            with tempfile.TemporaryDirectory() as d:
                if body is not None:
                    Path(d, "STAGE-PASS.txt").write_bytes(body)
                self.assertEqual(self.run_bash(code, {"NEW": d})[0], rc, body)

    def test_the_job_records_must_not_exist_yet(self):
        # executed (read 2): a preexisting verify-before.json (or a link there) would be written through
        code = self.sbatch_lines("for f in verify-before.json verify-after.json order3-receipt.json; do", "done")
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_bash(code, {"NEW": d})[0], 0)
        for name in ("verify-before.json", "verify-after.json", "order3-receipt.json"):
            for link in (False, True):
                with tempfile.TemporaryDirectory() as d:
                    if link:
                        os.symlink(os.path.join(d, "nowhere"), os.path.join(d, name))
                    else:
                        Path(d, name).write_text("{}")
                    rc, out = self.run_bash(code, {"NEW": d})
                    self.assertEqual(rc, 2, out)
                    self.assertIn(f"[STOP] {d}/{name} exists", out)
        self.assertLess(self.SRC.index("for f in verify-before.json"), self.SRC.index('"${DRV[@]}" verify'))

    def test_conda_on_checks_the_interpreter_it_runs(self):
        self.assertEqual(self.SRC.count('DRV=(python3 -s -B "$T/'), 1)          # read 3: no user site for the driver
        for k in ('[ -z "${PYTHONHOME:-}" ]', "[ \"$(python3 -I -c 'import sys; print(sys.prefix)')\" = \"$ENV_PREFIX\" ]"):
            self.assertEqual(self.SRC.count(k), 1, k)

    def test_cnull_is_the_drivers_c1_between_the_135_and_the_139_flattens(self):
        # rev 11 (job 63352965): no whole-file digest of a FRESH flat file is compared anywhere in the job script
        for gone in ("sha256sum cnull_p1.root", "sha256sum cnull_supp.root", "REF_P1", "REF_SUPP", "cnull/refs.txt"):
            self.assertNotIn(gone, self.CODE, gone)
        call = '  "${DRV[@]}" cnull --inputs "$NEW/inputs.json" --new "$NEW" --tree "$T" || exit 5\n'
        self.assertEqual(self.CODE.count(call), 1)
        sub = '( conda_on || exit 3\n' + call + '); rc=$?\n' \
              '[ "$rc" = 0 ] || { echo "[STOP] C-NULL (rc=$rc: 3 = conda, 5 = C1 failed; cnull/cnull.json)"; exit 3; }\n'
        self.assertEqual(self.CODE.count(sub), 1)
        supp135 = self.CODE.index('flat "$FLAT135" "$SS/gen5d_fluxfix/supp/nuwro/nuwro_supp.root" cnull_supp.root')
        self.assertLess(supp135, self.CODE.index(call))
        for later in ('source "$NEW/env/nuwro139/setup_nuwro.sh"', "for i in 1 2 3 4 5 6 7 8"):
            self.assertLess(self.CODE.index(call), self.CODE.find(later), later)      # find: absent is -1, a FAIL
        self.assertNotIn("C-NULL PASS", self.CODE)              # the driver prints it, only after C1 passed

    def test_the_139_step_sources_its_own_env_copy(self):
        # read 6: a copy of setup_nuwro.sh is sourced once; the 139 step gets env/nuwro139, made with the others
        self.assertEqual(self.CODE.count('cp "$T/3d-unfolding/genie/setup_nuwro.sh" "$NEW/env/nuwro139/setup_nuwro.sh"'), 1)
        self.assertEqual(self.CODE.count('source "$NEW/env/nuwro139/setup_nuwro.sh"'), 1)
        self.assertIn('"$NEW/env/nuwro" "$NEW/env/nuwro139" "$NEW/env/probe"', self.CODE)

    def run_step2(self, drv_rc, flat_rc=0):
        """Steps 2, 2b and 2c verbatim, with flat(), conda_on, the driver and root stubbed; returns (rc, out, flat log)."""
        sec = self.sbatch_lines("# 2. UPS env:", '[ "$rc" = 0 ] || { echo "[STOP] the UPS 139 step')
        with tempfile.TemporaryDirectory() as d:
            new = Path(d, "new")
            for sub in ("env/nuwro", "env/nuwro139", "tmp", "cnull", "gen5d/nuwro_flat5d", "gen5d_fluxfix/supp/nuwro",
                        "deploy/3d-unfolding/genie"):
                Path(new, sub).mkdir(parents=True)
            Path(new, "deploy/3d-unfolding/genie/setup_nuwro.sh").write_text("true\n")
            Path(d, "bin").mkdir()
            Path(d, "bin", "root").write_text("#!/bin/bash\nexit 0\n")
            Path(d, "bin", "root").chmod(0o755)
            Path(d, "drv").write_text(f"#!/bin/bash\necho \"drv $*\" >> {d}/flat.log\nexit {drv_rc}\n")
            Path(d, "drv").chmod(0o755)
            pre = (f'NEW={new}; T={new}/deploy; GS=/g; SS=/s; FLAT135=/m135.C; FLAT139=/m139.C\n'
                   f'flat() {{ echo "flat $1 $3" >> {d}/flat.log; return {flat_rc}; }}\n'
                   f'conda_on() {{ :; }}\nDRV=({d}/drv)\n')
            p = subprocess.run(["bash", "-c", pre + sec + "echo REACHED-END\n"], capture_output=True, text=True,
                               env={"PATH": f"{d}/bin:{os.environ['PATH']}", "HOME": d})
            log = Path(d, "flat.log").read_text() if Path(d, "flat.log").exists() else ""
            return p.returncode, p.stdout + p.stderr, log

    def test_a_c1_failure_stops_before_any_139_work(self):
        rc, out, log = self.run_step2(drv_rc=3)
        self.assertEqual(rc, 3, out)
        self.assertIn("[STOP] C-NULL (rc=5: 3 = conda, 5 = C1 failed; cnull/cnull.json)", out)
        self.assertNotIn("REACHED-END", out)
        self.assertEqual([ln.split()[:2] for ln in log.splitlines()],
                         [["flat", "/m135.C"], ["flat", "/m135.C"], ["drv", "cnull"]])
        self.assertNotIn("/m139.C", log)

    def test_a_c1_pass_runs_the_nine_139_flattens(self):
        rc, out, log = self.run_step2(drv_rc=0)
        self.assertEqual(rc, 0, out)
        self.assertIn("FLATTEN 139 OK ", out)
        self.assertIn("REACHED-END", out)
        rows = [ln.split()[1] for ln in log.splitlines()]
        self.assertEqual(rows, ["/m135.C", "/m135.C", "cnull"] + ["/m139.C"] * 9)

    def test_a_135_flatten_failure_stops_before_c1(self):
        rc, out, log = self.run_step2(drv_rc=0, flat_rc=1)
        self.assertEqual(rc, 3, out)
        self.assertIn("[STOP] the UPS 135 step (rc=4: 2 = env, 4 = C-NULL macro failed)", out)
        self.assertNotIn("drv", log)

    def test_the_job_is_one_debug_node_for_30_min(self):
        # 12-15: one m3246_g gpu debug node (the director: the critical-path jobs leave the m3246 CPU allocation)
        for line in ("#SBATCH -q debug", "#SBATCH -N 1", "#SBATCH -t 00:30:00", "#SBATCH -A m3246_g", "#SBATCH -C gpu",
                     "#SBATCH --gpus-per-node=4", "#SBATCH --exclusive"):
            self.assertIn(line + "\n", self.SRC)

    def test_the_driver_runs_verify_before_build_verify_after(self):
        keys = ("--tag before", "\"${DRV[@]}\" build", "--tag after")
        self.assertEqual([self.CODE.count(k) for k in keys], [1, 1, 1])     # a FAIL, not an ERROR, if one is gone
        i = [self.CODE.find(k) for k in keys]
        self.assertEqual(i, sorted(i))

    def test_c_originals_the_job_names_no_original_root(self):
        for r in ORIGINAL_ROOTS:
            self.assertNotIn(r, self.CODE)
        self.assertNotIn("$G/", self.CODE)
        self.assertNotIn("$S5P", self.CODE)
        self.assertIn("GS=$NEW/staged/MINERvA-OmniFold/3d-unfolding/genie\n", self.CODE)
        self.assertIn("printf 'STAGE PASS\\n' | cmp -s - \"$NEW/STAGE-PASS.txt\"", self.CODE)
        self.assertIn('cp "$T/3d-unfolding/genie/setup_nuwro.sh"', self.CODE)

    def test_writes_stay_under_the_job_root(self):
        import re
        for m in re.finditer(r"(?<![0-9&])>\s*\"?([^\s\"|;)]+)", self.CODE):
            tgt = m.group(1)
            if tgt in ("/dev/null", "&1", "&2") or tgt.startswith("&"):
                continue
            self.assertTrue(tgt.startswith("$NEW") or "/" not in tgt, tgt)

    # rev 6 (job 63062532): `root -q 'X.C(args)'` calls the function named X. The 135 macro was staged as
    # nuwro_to_flat_5d_135.C, so ROOT warned "Failed to call", fell back to `.L`, exited 0 and wrote nothing.
    def staged_basename(self, var):
        import re
        m = re.findall(rf"^{var}=(\S+)", self.SRC, re.M)
        self.assertEqual(len(m), 1, var)
        return m[0].rsplit("/", 1)[1][:-len(".C")]

    def test_each_macro_is_staged_under_its_own_functions_name(self):
        b135 = subprocess.run(["git", "-C", str(REPO), "show", "2953727fc^:3d-unfolding/genie/nuwro_to_flat_5d.C"],
                              capture_output=True, text=True, check=True).stdout
        b139 = (GENIE / "nuwro_to_flat_5d.C").read_text()
        for var, src in (("FLAT135", b135), ("FLAT139", b139)):
            fn = self.staged_basename(var)
            self.assertIn(f"\nvoid {fn}(const char* fin, const char* fout) {{\n", src, var)

    def test_the_basename_guard_refuses_a_renamed_macro(self):
        code = self.sbatch_lines('for mac in "$FLAT135" "$FLAT139"; do', "done")
        b135 = subprocess.run(["git", "-C", str(REPO), "show", "2953727fc^:3d-unfolding/genie/nuwro_to_flat_5d.C"],
                              capture_output=True, check=True).stdout
        with tempfile.TemporaryDirectory() as d:
            Path(d, "135").mkdir()
            good = Path(d, "135", "nuwro_to_flat_5d.C")
            good.write_bytes(b135)
            bad = Path(d, "nuwro_to_flat_5d_135.C")
            bad.write_bytes(b135)
            f139 = str(GENIE / "nuwro_to_flat_5d.C")
            self.assertEqual(self.run_bash(code, {"FLAT135": str(good), "FLAT139": f139}), (0, ""))
            rc, out = self.run_bash(code, {"FLAT135": str(bad), "FLAT139": f139})
            self.assertEqual(rc, 2, out)
            self.assertIn(f"[STOP] {bad} defines no nuwro_to_flat_5d_135(fin, fout)", out)

    def flat_fn(self):
        i = self.SRC.index("flat() {")
        return self.SRC[i:self.SRC.index("\n}\n", i) + 3]

    def test_every_root_call_goes_through_flat(self):
        import re
        # rev 7: two root invocations, flat()'s and the env probe's (judged by its own log checks)
        self.assertEqual(self.CODE.count("root -n -l -b -q"), 2)
        # read 1 (finding 5): ANY root invocation, whatever its flags, sits in flat() or the probe only
        self.assertEqual(len(re.findall(r"(?:^|[;&|(`]|\$\()\s*root\s+[-\"'$]", self.CODE, re.M)), 2)
        self.assertEqual(self.CODE.count('  root -n -l -b -q "$NEW/tmp/probe_ttree.C" > "$NEW/env/probe/probe.log" 2>&1 || exit 1\n'), 1)
        self.assertIn('  root -n -l -b -q "$1(\\"$2\\",\\"$3\\")" > "$4" 2>&1 ||', self.flat_fn())
        self.assertEqual(self.CODE.count('flat "$FLAT135" '), 2)
        self.assertEqual(self.CODE.count('flat "$FLAT139" '), 2)
        calls = re.findall(r'^\s*flat "\$FLAT13([59])" .*\|\| exit ([0-9])$', self.CODE, re.M)
        self.assertEqual(sorted(calls), [("5", "4"), ("5", "4"), ("9", "6"), ("9", "6")])
        self.assertLess(self.SRC.index("flat() {"), self.SRC.index("# 2. UPS env"))

    def run_flat(self, d, root_body):
        stub = Path(d, "bin", "root")
        stub.parent.mkdir(exist_ok=True)
        stub.write_text("#!/bin/bash\n" + root_body)
        stub.chmod(0o755)
        code = self.flat_fn() + '\ncd "$W" && flat "$W/m/x.C" in.root out.root out.log\n'
        Path(d, "w").mkdir(exist_ok=True)
        p = subprocess.run(["bash", "-c", code], capture_output=True, text=True,
                           env={"PATH": f"{stub.parent}:{os.environ['PATH']}", "W": str(Path(d, "w"))})
        return p.returncode, p.stdout + p.stderr

    def test_flat_decides_by_the_log_and_the_output_not_the_rc(self):
        fail = "warning: Failed to call `x(\"in.root\",\"out.root\")` to execute the macro.\n" \
               "Add this function or rename the macro. Falling back to `.L`.\n"
        cases = (("echo ok > out.root\n", 0, None),
                 ("exit 0\n", 1, "[STOP] root wrote no out.root"),
                 (": > out.root\n", 1, "[STOP] root wrote no out.root"),
                 (f"printf '%s' '{fail}'\n", 1, "[STOP] root did not call x in "),
                 (f"printf '%s' '{fail}'; echo ok > out.root\n", 1, "[STOP] root did not call x in "),
                 ("echo ok > out.root; exit 3\n", 1, "[STOP] root rc=3 on "),
                 # read 1 (finding 3): a no-op root must not pass on an output that was already there, an unreadable log
                 # is not a clean log, and a link is not an output
                 ("exit 0\n", 1, "[STOP] out.root exists before root", "pre"),
                 ("echo ok > out.root; chmod 000 out.log\n", 1, "grep rc=2"),
                 ("echo ok > real.root; ln -s real.root out.root\n", 1, "[STOP] root wrote no out.root"))
        for body, rc, msg, *pre in cases:
            with tempfile.TemporaryDirectory() as d:
                if pre:
                    Path(d, "w").mkdir()
                    Path(d, "w", "out.root").write_text("old\n")
                got, out = self.run_flat(d, body)
                self.assertEqual(got, rc, (body, out))
                if msg:
                    self.assertIn(msg, out, body)

    @unittest.skipUnless(__import__("shutil").which("root"), "no ROOT on PATH")
    def test_real_root_only_loads_a_renamed_macro_and_flat_refuses_it(self):
        # the real ROOT dispatch rule, through flat() verbatim: the same function body, staged under its own name and
        # under the rev-5 name (the NuWro macros need event1.h and NuWro's library, so a stand-in body is used here;
        # the real macros' names are checked by test_each_macro_is_staged_under_its_own_functions_name)
        body = 'void nuwro_to_flat_5d(const char* fin, const char* fout) { TFile o(fout, "RECREATE"); o.Close(); }\n'
        for name, rc in (("nuwro_to_flat_5d", 0), ("nuwro_to_flat_5d_135", 1)):
            with tempfile.TemporaryDirectory() as d:
                Path(d, "w").mkdir()
                mac = Path(d, f"{name}.C")
                mac.write_text(body)
                code = self.flat_fn() + '\ncd "$W" && flat "$MAC" in.root out.root out.log\n'
                p = subprocess.run(["bash", "-c", code], capture_output=True, text=True,
                                   env={**os.environ, "W": str(Path(d, "w")), "MAC": str(mac)})
                log = Path(d, "w", "out.log").read_text()
                self.assertEqual(p.returncode, rc, (name, p.stdout, log))
                self.assertEqual("Failed to call" in log, rc == 1, log)
                self.assertEqual(Path(d, "w", "out.root").exists(), rc == 0)

    # ---- rev 7 (job 63095589): the SL6 compat shim and the real-env probe ----
    def at(self, s, sub):
        """s.index(sub), but a missing anchor is a FAIL, not an ERROR (a mutant that removes it is a kill)."""
        self.assertIn(sub, s)
        return s.index(sub)

    def shim_section(self):
        i = self.at(self.SRC, "\nMC=/cvmfs/")
        return self.SRC[i + 1:self.SRC.index("\n", self.at(self.SRC, 'echo "ENV PROBE OK')) + 1]

    def test_shim_pins_are_pg_pins_compat_libs_and_setup_genies_pcre(self):
        import re
        pins = json.loads((GENIE / "pg_pins.json").read_text())["compat_libs"]["libs"]
        sec = self.shim_section()
        mc = re.search(r"^MC=(\S+)$", sec, re.M).group(1)
        for name in ("libssl.so.10", "libcrypto.so.10"):
            m = re.search(rf'^shim {re.escape(name)} "\$MC/(\S+)" ([0-9a-f]{{64}}) \|\| exit 2$', sec, re.M)
            self.assertIsNotNone(m, name)
            self.assertEqual(f"{mc}/{m.group(1)}", pins[name]["real"])
            self.assertEqual(m.group(2), pins[name]["sha256"])
        genie = (GENIE / "setup_genie.sh").read_text()
        self.assertIn(f"MINERVA_CONTAINER={mc}\n", genie)
        pcre = re.search(r"^for l in (usr/lib64/libpcreposix\S+ \S+) \\\n\s+(\S+ \S+) \\\n", genie, re.M)
        self.assertIsNotNone(pcre)
        self.assertIn("for l in " + pcre.group(1) + " " + pcre.group(2) + "; do\n", sec)
        # libxxhash.so.0 is setup_nuwro.sh's own link (setup_nuwro.sh:33-34)
        self.assertIn('ln -sf "$HOME/.conda/envs/root_6_28/lib/libxxhash.so.0" "$GENIE_COMPAT/libxxhash.so.0"',
                      (GENIE / "setup_nuwro.sh").read_text())

    def test_shim_and_probe_come_before_any_staging_work(self):
        src = self.SRC
        shim = self.at(src, "\nshim libssl.so.10 ")
        probe = self.at(src, '  root -n -l -b -q "$NEW/tmp/probe_ttree.C"')
        self.assertLess(self.at(src, 'mkdir "$NEW/code/135" '), shim)
        self.assertLess(shim, self.at(src, "\nshim libcrypto.so.10 "))
        self.assertLess(self.at(src, "\nshim libcrypto.so.10 "), probe)
        for later in ('git -C "$T" show 2953727fc^:', "# 1. C-INPUT", "# 2. UPS env", 'flat "$FLAT135" '):
            self.assertLess(probe, self.at(src, later), later)
        self.assertIn(') || { echo "[STOP] the UPS ROOT env probe failed (env/probe/probe.log, env/probe/setup.log)"; exit 3; }\n', src)
        # read 6: the probe sources its own copy (env/probe), so the UPS step's copy and its links are made once
        self.assertEqual(self.CODE.count('cp "$T/3d-unfolding/genie/setup_nuwro.sh" "$NEW/env/nuwro/setup_nuwro.sh"'), 1)
        self.assertEqual(self.CODE.count('cp "$T/3d-unfolding/genie/setup_nuwro.sh" "$NEW/env/probe/setup_nuwro.sh"'), 1)
        self.assertEqual(self.CODE.count('source "$NEW/env/nuwro/setup_nuwro.sh"'), 1)
        self.assertEqual(self.CODE.count('source "$NEW/env/probe/setup_nuwro.sh"'), 1)

    def run_section(self, d, root_body, drop=(), sha=None, missing=()):
        """The shim + probe section verbatim, with MC pointed at a fake container and the two pins at its files."""
        import re
        mc = Path(d, "mc")
        for rel in ("usr/lib64/libssl.so.1.0.1e", "usr/lib64/libcrypto.so.1.0.1e", "usr/lib64/libpcreposix.so.0",
                    "lib64/libpcre.so.0"):
            if rel in missing:
                continue
            Path(mc, rel).parent.mkdir(parents=True, exist_ok=True)
            Path(mc, rel).write_text(rel + "\n")
        sec = self.shim_section()
        sec = re.sub(r"^MC=\S+$", f"MC={mc}", sec, flags=re.M)
        for name, rel in (("libssl.so.10", "usr/lib64/libssl.so.1.0.1e"), ("libcrypto.so.10", "usr/lib64/libcrypto.so.1.0.1e")):
            want = (sha or {}).get(name) or (hashlib.sha256((rel + "\n").encode()).hexdigest())
            sec = re.sub(rf"^(shim {re.escape(name)} \S+) [0-9a-f]{{64}}", rf"\1 {want}", sec, flags=re.M)
        for prefix in drop:   # drop every line that starts with the prefix (after the pins are substituted)
            kept = [ln for ln in sec.splitlines(keepends=True) if not ln.startswith(prefix)]
            self.assertLess(len(kept), len(sec.splitlines(keepends=True)), prefix)
            sec = "".join(kept)
        new = Path(d, "new")
        for sub in ("env/nuwro", "env/probe", "env/genie_compat", "tmp", "deploy/3d-unfolding/genie", "home"):
            Path(new, sub).mkdir(parents=True, exist_ok=True)
        Path(new, "deploy/3d-unfolding/genie/setup_nuwro.sh").write_text("true\n")
        stub = Path(d, "bin", "root")
        stub.parent.mkdir(exist_ok=True)
        stub.write_text("#!/bin/bash\n" + root_body)
        stub.chmod(0o755)
        p = subprocess.run(["bash", "-c", sec], capture_output=True, text=True,
                           env={"PATH": f"{stub.parent}:{os.environ['PATH']}", "NEW": str(new), "T": str(new / "deploy"),
                                "HOME": str(new / "home")})   # an empty home: no ~/.genie_compatlibs to fall back on
        return p.returncode, p.stdout + p.stderr, new

    # the stub root behaves like the UPS ROOT: it fails to load libTree unless the shim resolves libssl.so.10
    ROOT_NEEDS_SHIM = ('[ -e "$GENIE_COMPAT/libssl.so.10" ] || { echo "cling::DynamicLibraryManager::loadLibrary(): '
                       'libssl.so.10: cannot open shared object file: No such file or directory"; exit 1; }\n'
                       'echo "PROBE TTREE OK"\n')

    def test_shim_fills_the_dir_and_the_probe_passes(self):
        rc, out, new = self.run_section(tempfile.mkdtemp(dir=self.tmp), self.ROOT_NEEDS_SHIM)
        self.assertEqual(rc, 0, out)
        self.assertIn("ENV PROBE OK", out)
        links = sorted(x.name for x in Path(new, "env/genie_compat").iterdir())
        self.assertEqual(links, ["libcrypto.so.10", "libpcre.so.0", "libpcreposix.so.0", "libssl.so.10"])
        self.assertTrue(all(Path(new, "env/genie_compat", n).is_symlink() for n in links))
        self.assertIn("skipped, as setup_genie.sh does", out)   # the two absent pcre names

    def test_an_empty_or_unpinned_shim_stops_before_the_c_null_root_call(self):
        bad = "0" * 64
        cases = (
            # job 63095589 exactly: no shim lines, so the probe meets the empty dir
            (dict(drop=("shim libssl.so.10 ", "shim libcrypto.so.10 "),
                  missing=("usr/lib64/libpcreposix.so.0", "lib64/libpcre.so.0")), None, 3,
             "[STOP] the UPS ROOT env probe failed"),
            (dict(drop=("shim libssl.so.10 ",)), None, 3, "[STOP] the UPS ROOT env probe failed"),
            (dict(sha={"libssl.so.10": bad}), None, 2, "[STOP] shim target "),
            (dict(sha={"libcrypto.so.10": bad}), None, 2, "[STOP] shim target "),
            (dict(missing=("usr/lib64/libssl.so.1.0.1e",)), None, 2, "is not a regular file"),
            # the probe judges the log and its own marker, not root's rc
            ({}, 'echo "Failed to load library /x/libTree.so"; echo "PROBE TTREE OK"\n', 3, "env probe failed"),
            ({}, "exit 0\n", 3, "env probe failed"),
            ({}, 'echo "PROBE TTREE OK"; exit 1\n', 3, "env probe failed"),
            # read 6: the marker is an exact line, and an unreadable log is not a clean scan
            ({}, 'echo "XPROBE TTREE OK"\n', 3, "env probe failed"),
            ({}, 'echo "PROBE TTREE OK"; chmod 000 "$NEW/env/probe/probe.log"\n', 3, "env probe failed"),
        )
        for kw, body, rc, msg in cases:
            d = tempfile.mkdtemp(dir=self.tmp)
            got, out, _ = self.run_section(d, body or self.ROOT_NEEDS_SHIM, **kw)
            self.assertEqual(got, rc, (kw, body, out))
            self.assertIn(msg, out, (kw, body))

    def test_a_link_target_or_an_existing_shim_is_refused(self):
        d = tempfile.mkdtemp(dir=self.tmp)
        real = Path(d, "mc", "usr/lib64/real.so")
        real.parent.mkdir(parents=True)
        real.write_text("usr/lib64/libssl.so.1.0.1e\n")
        Path(d, "mc", "usr/lib64/libssl.so.1.0.1e").symlink_to(real)
        rc, out, _ = self.run_section(d, self.ROOT_NEEDS_SHIM)
        self.assertEqual(rc, 2, out)
        self.assertIn("is not a regular file", out)
        d = tempfile.mkdtemp(dir=self.tmp)
        Path(d, "new", "env", "genie_compat").mkdir(parents=True)
        Path(d, "new", "env", "genie_compat", "libssl.so.10").write_text("planted\n")
        rc, out, _ = self.run_section(d, self.ROOT_NEEDS_SHIM)
        self.assertEqual(rc, 2, out)
        self.assertIn("[STOP] shim libssl.so.10 exists", out)
        # read 6: a planted DIRECTORY at the shim name (ln -s would link inside it and succeed)
        d = tempfile.mkdtemp(dir=self.tmp)
        Path(d, "new", "env", "genie_compat", "libssl.so.10").mkdir(parents=True)
        rc, out, _ = self.run_section(d, self.ROOT_NEEDS_SHIM)
        self.assertEqual(rc, 2, out)

    @unittest.skipUnless(__import__("shutil").which("root"), "no ROOT on PATH")
    def test_real_root_runs_the_probe_macro(self):
        # the macro text the sbatch writes, under the laptop's ROOT (the node's UPS ROOT is what the probe itself checks)
        import re
        line = re.search(r"^printf '%s\\n' 'void probe_ttree\(\) \{'.*?probe_ttree\.C\" \|\| exit 2$", self.SRC, re.M | re.S).group(0)
        d = tempfile.mkdtemp(dir=self.tmp)
        Path(d, "tmp").mkdir()
        p = subprocess.run(["bash", "-c", line.replace(" || exit 2", "") + '\ncd "$NEW/tmp" && root -n -l -b -q "$NEW/tmp/probe_ttree.C"'],
                           capture_output=True, text=True, env={**os.environ, "NEW": d})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("PROBE TTREE OK\n", p.stdout)

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = self._td.name

    def tearDown(self):
        self._td.cleanup()

if __name__ == "__main__":
    unittest.main(verbosity=1)
