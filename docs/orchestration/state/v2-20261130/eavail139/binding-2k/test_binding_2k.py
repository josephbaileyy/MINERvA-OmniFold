#!/usr/bin/env python3
"""Tests for step 2k's prep package: the 139 config generator, the prep job's derivation, its launcher refusals before
any deploy, and C-DEF on the node. Expected values come from records OTHER than the ones the generator reads."""
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "nd-unfolding" / "pv-ladder"))
import check_def139_inputs as C  # noqa: E402
import make_prep139 as MP  # noqa: E402
import make_pvl_config139 as G  # noqa: E402

ENS = REPO / G.ENS
NEW = "/pscratch/sd/j/josephrb/eav139-order3-20261215"
SLOT_FILES = ["genie_cv_xsec5d_full.npz", "genie_mec_xsec5d_full.npz", "nuwro_cv_xsec5d_full.npz",
              "gibuu_cv_xsec5d_fluxfix.npz"]


def fake_sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def receipt(tmp, products=None, schema="eav139-order3-receipt/2", tree=None, nbytes=1):
    if products is None:
        products = [f"{NEW}/gen5d_fluxfix/{n}" for n in SLOT_FILES] + [f"{NEW}/gen5d/genie_cv_xsec5d.npz",
                                                                       f"{NEW}/gen5d_fluxfix/genie_cv_xsec5d.npz"]
    p = Path(tmp) / "order3-receipt.json"
    p.write_text(json.dumps({"schema": schema, "tree": NEW + "/deploy" if tree is None else tree, "products": [
        {"path": x, "sha256": fake_sha(x), "bytes": nbytes} for x in products]}))
    return p


def run(fn, argv):
    rc, out, err = run3(fn, argv)
    return rc, out + err


def run3(fn, argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = fn(argv)
    return rc, out.getvalue(), err.getvalue()


class Config(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_slots_equal_independent_records(self):
        cfg = G.build(receipt(self.d))
        r = cfg["rungs"]["L-5D-PV"]
        # A1: the arrays-a 139 table's producer argv (not inputs-139.json, which the generator reads)
        argv = json.loads((ENS / "arrays-a-20261210/tables/arrays-a-universes139.json").read_text())
        s = json.dumps(argv)
        self.assertIn(f'"--expect-npz-sha256", "{r["npz"]["sha256"]}"', s)
        self.assertIn(f'"--npz", "{r["npz"]["path"]}"', s)
        # the dump: U-A's fetch manifest line for lane 4 (not inputs-139.json)
        ua = (REPO / G.UA_MANIFEST).read_text()
        self.assertIn(f'{r["bkg"]["sha256"]}  16017221  ./out/lane4/out/bkg/bkg_dump.npz', ua)
        self.assertEqual(r["bkg"]["path"], "/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz")
        # nc.e: the same manifest's central line, and the path BINDING-3 names (O5)
        self.assertIn(f'{r["nc"]["e"]["sha256"]}  95589  ./out/lane4/out/o5/data_b-_j-.npz', ua)
        self.assertEqual(r["nc"]["e"]["path"], "/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/o5/data_b-_j-.npz")
        self.assertEqual(list(cfg["rungs"]), ["L-5D-PV"])

    def test_reference_and_vertices_are_receipt_products(self):
        cfg = G.build(receipt(self.d))
        want = {"reference": "genie_cv_xsec5d_full.npz", "genie_mec": "genie_mec_xsec5d_full.npz",
                "nuwro": "nuwro_cv_xsec5d_full.npz", "gibuu": "gibuu_cv_xsec5d_fluxfix.npz"}
        got = {"reference": cfg["reference"], **cfg["vertices"]}
        for k, fn in want.items():
            with self.subTest(slot=k):
                self.assertEqual(got[k]["path"], f"{NEW}/gen5d_fluxfix/{fn}")
                self.assertEqual(got[k]["sha256"], fake_sha(f"{NEW}/gen5d_fluxfix/{fn}"))
                self.assertIn("DEF 139", got[k]["label"])
        base = json.loads((REPO / G.BASE).read_text())
        self.assertEqual(cfg["vertices"]["gibuu"]["pz_max"], base["vertices"]["gibuu"]["pz_max"])
        self.assertNotIn("pz_max", cfg["vertices"]["nuwro"])
        self.assertEqual(cfg["ratio"], base["ratio"])
        self.assertEqual(cfg["pc_vertex"], base["pc_vertex"])
        self.assertEqual(cfg["eavail_definition"], {"name": "139", "mass_pi_pm_gev": 0.13957})

    def test_consumers_find_their_keys(self):
        """pvl_cells.py and pvl_ratios.py read rungs[rung].npz/.nc.e, ratio.stat_max, reference, vertices.*."""
        import pvl_lib
        cfg = G.build(receipt(self.d))
        self.assertIn("L-5D-PV", pvl_lib.RUNGS)
        rc = cfg["rungs"]["L-5D-PV"]
        for spec in (rc["npz"], rc["bkg"], rc["nc"]["e"], cfg["reference"], *cfg["vertices"].values()):
            self.assertRegex(spec["sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(spec["path"].startswith("/pscratch/sd/j/josephrb/"))
        float(cfg["ratio"]["stat_max"])

    def test_write_then_check_then_drift(self):
        rp = receipt(self.d)
        out = self.d / "config-139.json"
        self.assertEqual(run(G.main, ["--receipt", str(rp), "--out", str(out)])[0], 0)
        self.assertEqual(run(G.main, ["--receipt", str(rp), "--check", str(out)])[0], 0)
        rc, text = run(G.main, ["--receipt", str(rp), "--out", str(out)])
        self.assertEqual(rc, 2)
        self.assertIn("exists", text)
        out.write_text(out.read_text().replace("L-5D-PV", "L-5D-PW", 1))
        self.assertEqual(run(G.main, ["--receipt", str(rp), "--check", str(out)])[0], 1)

    def test_receipt_refusals(self):
        full = [f"{NEW}/gen5d_fluxfix/{n}" for n in SLOT_FILES]
        cases = {
            "no gen5d_fluxfix product": (full[:-1], "eav139-order3-receipt/2"),
            "schema": (full, "eav139-order3-receipt/1"),
            "roots, not one": (full + ["/pscratch/sd/j/josephrb/eav139-order3-20261216/gen5d/x.npz"],
                               "eav139-order3-receipt/2"),
            "is not under": ([p.replace("eav139-order3-20261215", "eav139-order3-x") for p in full],
                             "eav139-order3-receipt/2"),
        }
        for want, (prods, schema) in cases.items():
            with self.subTest(case=want):
                rc, text = run(G.main, ["--receipt", str(receipt(self.d, prods, schema)),
                                        "--out", str(self.d / "never.json")])
                self.assertEqual(rc, 2, text)
                self.assertIn(want, text)
                self.assertFalse((self.d / "never.json").exists())
        # read 1 of stages 1+2: the receipt's tree, each row's bytes, nested and non-gen5d products
        more = {
            "the receipt's tree": dict(tree="t"),
            "not /pscratch/sd/j/josephrb/eav139-order3-20261215/deploy": dict(tree="/pscratch/sd/j/josephrb/eav139-order3-20261216/deploy"),
            "no positive bytes": dict(nbytes=0),
            "no positive bytes ": dict(nbytes="5"),
            "is not under  ": dict(products=full + [f"{NEW}/elsewhere/x.npz"]),
            "lists no products": dict(products=[]),
        }
        for want, kw in more.items():
            with self.subTest(case=want):
                rc, text = run(G.main, ["--receipt", str(receipt(self.d, **kw)), "--out", str(self.d / "never.json")])
                self.assertEqual(rc, 2, text)
                self.assertIn(want.strip(), text)
                self.assertFalse((self.d / "never.json").exists())

    def test_nested_products_are_not_slots(self):
        """read 2 of stages 1+2: order 3's FETCH accepts nested products (its writer lists both trees recursively);
        they are never slots, and the slots stay the direct gen5d_fluxfix children."""
        full = [f"{NEW}/gen5d_fluxfix/{n}" for n in SLOT_FILES]
        nested = [f"{NEW}/gen5d_fluxfix/diagnostics/{SLOT_FILES[0]}", f"{NEW}/gen5d/diagnostics/x.npz"]
        try:
            cfg = G.build(receipt(self.d, products=full + nested))
        except G.Stop as e:
            self.fail(f"a nested product refused the receipt: {e}")
        self.assertEqual(cfg["reference"]["path"], f"{NEW}/gen5d_fluxfix/{SLOT_FILES[0]}")
        self.assertNotIn("/diagnostics/", json.dumps(cfg))

    def test_duplicate_and_malformed_products(self):
        p = Path(self.d) / "r.json"
        rows = [{"path": f"{NEW}/gen5d_fluxfix/{n}", "sha256": fake_sha(n), "bytes": 1} for n in SLOT_FILES]
        tree = NEW + "/deploy"
        p.write_text(json.dumps({"schema": "eav139-order3-receipt/2", "tree": tree, "products": rows + rows[:1]}))
        rc, text = run(G.main, ["--receipt", str(p), "--out", str(self.d / "n.json")])
        self.assertEqual(rc, 2)
        self.assertIn("twice", text)
        rows[0]["sha256"] = "abc"
        p.write_text(json.dumps({"schema": "eav139-order3-receipt/2", "tree": tree, "products": rows}))
        rc, text = run(G.main, ["--receipt", str(p), "--out", str(self.d / "n.json")])
        self.assertEqual(rc, 2)
        self.assertIn("no sha256", text)
        p.write_text("not json")
        self.assertEqual(run(G.main, ["--receipt", str(p), "--out", str(self.d / "n.json")])[0], 2)

    def test_central_cross_check_refuses_a_mismatch(self):
        anchor = (REPO / G.ANCHOR).read_text()
        ua = (REPO / G.UA_MANIFEST).read_text()
        self.assertEqual(G.central(anchor, ua)["sha256"][:8], "5beac1b5")
        with self.assertRaises(G.Stop):
            G.central(anchor, ua.replace("5beac1b5", "00000000"))
        with self.assertRaises(G.Stop):
            G.central(anchor.replace("central (139, U-A)", "central (139, U-B)"), ua)


class PrepDerivation(unittest.TestCase):
    def test_committed_launcher_is_the_derivation(self):
        rc, text = run(MP.main, ["--check", str(HERE / "sbatch_pvl_prep139.sh")])
        self.assertEqual(rc, 0, text)

    def test_parent_pin_is_the_live_parent(self):
        self.assertEqual(hashlib.sha256((REPO / MP.PARENT).read_bytes()).hexdigest(), MP.PARENT_SHA256)

    def test_parent_drift_refuses(self):
        with self.assertRaises(MP.Stop):
            MP.derive((REPO / MP.PARENT).read_bytes() + b"\n")

    def test_only_the_table_changes(self):
        parent = (REPO / MP.PARENT).read_text().splitlines()
        child = (HERE / "sbatch_pvl_prep139.sh").read_text().splitlines()
        removed = [ln.strip() for ln in parent if ln not in child]       # anchors are substrings: compare stripped
        added = [ln.strip() for ln in child if ln not in parent]
        olds = {ln.strip() for ln in "".join(o for _, o, _ in MP.EDITS).splitlines()}
        news = {ln.strip() for ln in "".join(n for _, _, n in MP.EDITS).splitlines()}
        self.assertTrue(removed and set(removed) <= olds, sorted(set(removed) - olds))
        self.assertTrue(added and set(added) <= news, sorted(set(added) - news))
        for must in ('--config "$CFG"', "check_def139_inputs.py", "set -- L-5D-PV"):
            self.assertIn(must, "\n".join(child))

    def test_check_wants_bytes_regular_file_and_exec_bit(self):
        with tempfile.TemporaryDirectory() as td:
            good = Path(td) / "l.sh"
            good.write_bytes((HERE / "sbatch_pvl_prep139.sh").read_bytes())
            good.chmod(0o755)
            self.assertEqual(run(MP.main, ["--check", str(good)])[0], 0)
            crlf = Path(td) / "crlf.sh"
            crlf.write_bytes(good.read_bytes().replace(b"\n", b"\r\n"))
            crlf.chmod(0o755)
            link = Path(td) / "link.sh"
            link.symlink_to(good)
            noexec = Path(td) / "noexec.sh"
            noexec.write_bytes(good.read_bytes())
            noexec.chmod(0o644)
            for bad in (crlf, link, noexec):
                with self.subTest(case=bad.name):
                    self.assertEqual(run(MP.main, ["--check", str(bad)])[0], 1)

    def test_the_job_is_one_m3246_g_gpu_node(self):
        """E9 (the director, 2026-12-15): one m3246_g gpu node, requested as every m3246_g job here is."""
        child = (HERE / "sbatch_pvl_prep139.sh").read_text().splitlines()
        sb = [ln for ln in child if ln.startswith("#SBATCH")]
        for must in ("#SBATCH --account=m3246_g", "#SBATCH --constraint=gpu", "#SBATCH --nodes=1",
                     "#SBATCH --gpus-per-node=4", "#SBATCH --exclusive"):
            self.assertEqual(sb.count(must), 1, must)
        self.assertEqual([ln for ln in sb if ln.startswith(("#SBATCH --account", "#SBATCH -A", "#SBATCH --constraint",
                                                            "#SBATCH -C", "#SBATCH --nodes", "#SBATCH -N"))],
                         ["#SBATCH --account=m3246_g", "#SBATCH --constraint=gpu", "#SBATCH --nodes=1"])

    def test_ratios_only(self):
        """E6 (DIR-RULING-2K-RATIOS-ONLY-20261214): the one step loop runs ratios and never cells."""
        child = (HERE / "sbatch_pvl_prep139.sh").read_text().splitlines()
        loops = [ln.split("#")[0].split() for ln in child if ln.strip().startswith("for step in")]
        self.assertEqual(loops, [["for", "step", "in", "ratios;", "do"]])


class LauncherRefusals(unittest.TestCase):
    """Refusals that fire before any deploy is read: failing inputs only, never passing ones."""

    def sh(self, *args, env=None):
        with tempfile.TemporaryDirectory() as t:
            p = subprocess.run(["bash", str(HERE / "sbatch_pvl_prep139.sh"), *args], capture_output=True, text=True,
                               cwd=t, env={"PATH": "/usr/bin:/bin", "HOME": t, **(env or {})}, timeout=60)
            made = sorted(os.listdir(t))
        return p.returncode, p.stdout + p.stderr, made

    def test_a_rung_list_is_refused(self):
        rc, text, made = self.sh("/nonexistent-zz", "0" * 40, "zz-out", "L-5D-PV")
        self.assertEqual(rc, 2)
        self.assertIn("takes no rung list", text)
        self.assertEqual(made, [])

    def test_a_wrong_deploy_is_refused(self):
        rc, text, made = self.sh("/nonexistent-zz", "0" * 40, "zz-out")
        self.assertEqual(rc, 2)
        self.assertIn("refusing: deploy HEAD", text)
        self.assertEqual(made, [])

    @staticmethod
    def deploy(t):
        """A clean one-commit git tree; returns (path, its HEAD). Its HEAD is the pin the tests pass."""
        d = Path(t) / "zz-deploy"
        d.mkdir()
        env = {"PATH": "/usr/bin:/bin", "HOME": t, "GIT_CONFIG_NOSYSTEM": "1"}
        g = lambda *a: subprocess.run(["git", "-C", str(d), *a], check=True, capture_output=True, text=True, env=env)
        g("init", "-q")
        (d / "f.txt").write_text("x\n")
        g("add", "f.txt")
        g("-c", "user.name=zz", "-c", "user.email=zz@zz.invalid", "commit", "-q", "-m", "zz")
        return d, g("rev-parse", "HEAD").stdout.strip()

    def test_a_failed_git_status_counts_as_dirty(self):
        """E8: a deploy whose HEAD resolves but whose status fails (a corrupt index) is refused, not counted clean."""
        with tempfile.TemporaryDirectory() as t:
            d, pin = self.deploy(t)
            (d / ".git" / "index").write_bytes(b"zz-not-an-index")
            rc, text, made = self.sh(str(d), pin, "zz-out")
        self.assertEqual(rc, 2, text)
        self.assertIn("git status failed in the deploy", text)
        self.assertIn("refusing: deploy HEAD", text)
        self.assertEqual(made, [])

    def test_a_failed_activation_is_refused(self):
        """E7: a clean deploy at its pin, on a host without the conda 24.10.0 hook: the activation refuses (exit 2)
        before C-DEF or any prep step, and no config line is printed."""
        if Path("/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda").exists():
            self.skipTest("this host has the NERSC conda hook")
        with tempfile.TemporaryDirectory() as t:
            d, pin = self.deploy(t)
            out = Path(t) / "zz-out"
            p = subprocess.run(["bash", str(HERE / "sbatch_pvl_prep139.sh"), str(d), pin, str(out)],
                               capture_output=True, text=True, cwd=t, env={"PATH": "/usr/bin:/bin", "HOME": t},
                               timeout=60)
            inv = sorted(os.listdir(out / "inventory"))
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("refusing: conda activation of", p.stderr)
        self.assertNotIn("[pvl] config-139 sha256", p.stdout + p.stderr)
        self.assertEqual(inv, [])

    def test_assume_unchanged_or_skip_worktree_counts_as_dirty(self):
        """E8 (KI 129): an edit hidden behind assume-unchanged or skip-worktree is refused, though git status is empty."""
        for flag in ("--assume-unchanged", "--skip-worktree"):
            with self.subTest(flag=flag), tempfile.TemporaryDirectory() as t:
                d, pin = self.deploy(t)
                env = {"PATH": "/usr/bin:/bin", "HOME": t, "GIT_CONFIG_NOSYSTEM": "1"}
                subprocess.run(["git", "-C", str(d), "update-index", flag, "f.txt"], check=True, env=env)
                (d / "f.txt").write_text("edited\n")
                st = subprocess.run(["git", "-C", str(d), "status", "--porcelain"], capture_output=True, text=True, env=env)
                self.assertEqual(st.stdout, "", "the edit must be invisible to git status for this case to mean anything")
                rc, text, made = self.sh(str(d), pin, "zz-out")
                self.assertEqual(rc, 2, text)
                self.assertIn("assume-unchanged or skip-worktree entries", text)
                self.assertIn("refusing: deploy HEAD", text)
                self.assertEqual(made, [])

    def test_a_clean_deploy_passes_e8(self):
        """The control for E8: a clean deploy at its pin is not refused by the deploy check; it reaches E7 (read 1 #16:
        the control must show the later step, not only an absent diagnostic)."""
        if Path("/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda").exists():
            self.skipTest("this host has the NERSC conda hook")
        with tempfile.TemporaryDirectory() as t:
            d, pin = self.deploy(t)
            rc, text, _ = self.sh(str(d), pin, str(Path(t) / "zz-out"))
        self.assertNotIn("refusing: deploy HEAD", text)
        self.assertNotIn("assume-unchanged", text)
        self.assertIn("refusing: conda activation of", text)

    def test_nocasematch_does_not_hide_an_assume_unchanged_entry(self):
        """E8 (read 1 #14): an inherited nocasematch (here from BASH_ENV) would read the tag h as H; the check unsets it."""
        with tempfile.TemporaryDirectory() as t:
            d, pin = self.deploy(t)
            env = {"PATH": "/usr/bin:/bin", "HOME": t, "GIT_CONFIG_NOSYSTEM": "1"}
            subprocess.run(["git", "-C", str(d), "update-index", "--assume-unchanged", "f.txt"], check=True, env=env)
            (d / "f.txt").write_text("edited\n")
            be = Path(t) / "bash_env"
            be.write_text("shopt -s nocasematch\n")
            rc, text, made = self.sh(str(d), pin, "zz-out", env={"BASH_ENV": str(be)})
        self.assertEqual(rc, 2, text)
        self.assertIn("assume-unchanged or skip-worktree entries", text)
        self.assertEqual(made, [])

    def test_a_failed_ls_files_counts_as_dirty(self):
        """E8: a git whose ls-files fails (status still works) is refused as dirty, not counted clean."""
        real = shutil.which("git", path="/usr/bin:/bin")
        self.assertIsNotNone(real)
        with tempfile.TemporaryDirectory() as t:
            d, pin = self.deploy(t)
            sd = Path(t) / "stub"
            sd.mkdir()
            (sd / "git").write_text(f'#!/bin/bash\nfor a; do [ "$a" = ls-files ] && exit 128; done\nexec {real} "$@"\n')
            (sd / "git").chmod(0o755)
            rc, text, made = self.sh(str(d), pin, "zz-out", env={"PATH": f"{sd}:/usr/bin:/bin"})
        self.assertEqual(rc, 2, text)
        self.assertIn("git status failed in the deploy", text)
        self.assertIn("refusing: deploy HEAD", text)
        self.assertEqual(made, [])


class EnvChecks(unittest.TestCase):
    """E7 + E10 (KI 129): the launcher's own python checks, taken from the committed launcher and run with a stand-in
    python first on PATH (the conda hook itself is NERSC-only). Failing stand-ins only refuse; one good one passes."""

    def block(self):
        lines = (HERE / "sbatch_pvl_prep139.sh").read_text().split("\n")
        i = [k for k, l in enumerate(lines) if l.startswith("# order 3's conda_on checks")]
        j = [k for k, l in enumerate(lines) if l.startswith('    || { echo "[pvl] refusing: environment did not activate')]
        self.assertEqual((len(i), len(j)), (1, 1))
        return "\n".join(lines[i[0]:j[0] + 1])

    def run_checks(self, prefix_out, prefix_rc=0, version="Python 3.11.9", version_rc=0, prefix_ok=True):
        with tempfile.TemporaryDirectory() as t:
            env_prefix = Path(t) / "env"
            (env_prefix / "bin").mkdir(parents=True)
            py = env_prefix / "bin" / "python"
            out = str(env_prefix) if prefix_out is None else prefix_out
            py.write_text(f"""#!/bin/bash
case "$1 $2" in
  "-I -c") echo '{out}'; exit {prefix_rc} ;;
  "-V ") echo '{version}'; exit {version_rc} ;;
esac
exit 9
""")
            py.chmod(0o755)
            script = Path(t) / "c.sh"
            script.write_text(f"#!/bin/bash\nENV_PREFIX={env_prefix}\nexport CONDA_PREFIX={env_prefix if prefix_ok else '/zz'}\n"
                              f"{self.block()}\necho CHECKS-PASSED\n")
            p = subprocess.run(["bash", str(script)], capture_output=True, text=True, timeout=30,
                               env={"PATH": f"{env_prefix}/bin:/usr/bin:/bin", "HOME": t})
        return p.returncode, p.stdout + p.stderr

    def test_the_good_environment_passes(self):
        rc, out = self.run_checks(None)
        self.assertEqual((rc, out.strip()), (0, "CHECKS-PASSED"))

    def test_a_prefix_probe_that_prints_the_prefix_and_fails_is_refused(self):
        rc, out = self.run_checks(None, prefix_rc=1)
        self.assertEqual(rc, 2, out)
        self.assertIn("the running python is not the one in", out)
        self.assertNotIn("CHECKS-PASSED", out)

    def test_a_wrong_prefix_is_refused(self):
        rc, out = self.run_checks("/zz/other")
        self.assertEqual(rc, 2, out)
        self.assertIn("the running python is not the one in", out)

    def test_the_version_must_be_exactly_3_11(self):
        for version, vrc in (("Python 3.11.9", 1), ("Python 3.12.1 (built against 3.11)", 0), ("Python 3.110.0", 0),
                             ("Python 3.11", 0), ("python 3.11.9", 0), ("Python 3.11.9 extra", 0)):
            with self.subTest(version=version, rc=vrc):
                rc, out = self.run_checks(None, version=version, version_rc=vrc)
                self.assertEqual(rc, 2, out)
                self.assertIn("environment did not activate (python -V:", out)
                self.assertNotIn("CHECKS-PASSED", out)


class CDef(unittest.TestCase):
    EDGES = [np.array([0.0, 0.2, 0.5]), np.array([1.5, 4.0]), np.array([0.0, 0.1, 0.25]), np.array([0.0, 0.4]),
             np.array([0.0, 1.0])]
    LABEL = ("CVUniverse::GetEAvailableTrue (CVUniverse.h:361-374): gamma +E, pi+- +E-%r, pi0 +E, p +E-%r GeV over "
             "final-state particles")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def pred(self, name, label):
        import f0_ratio139 as F
        p = self.d / name
        with open(p, "wb") as fh:
            np.savez(fh, xsec_flat=np.ones(4), sumw2_flat=np.zeros(4),
                     **{f"edges_{a}": e for a, e in zip(F.AXES, self.EDGES)},
                     shape=np.asarray([len(e) - 1 for e in self.EDGES]),
                     meta_json=np.asarray(json.dumps({"definitions": {"eavail": label}})))
        return {"label": name, "path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}

    def cfg(self, **over):
        good = self.LABEL % (0.13957, 0.93827)
        c = {"eavail_definition": {"name": "139"}, "reference": self.pred("ref.npz", good),
             "vertices": {v: self.pred(f"{v}.npz", good) for v in ("genie_mec", "nuwro", "gibuu")}}
        c.update(over)
        p = self.d / "config-139.json"
        p.write_text(json.dumps(c))
        return p

    def test_all_139_passes(self):
        rc, text = run(C.main, ["--config", str(self.cfg())])
        self.assertEqual(rc, 0, text)
        self.assertIn("PASS: 4 predictions", text)

    def test_a_135_vertex_is_refused(self):
        bad = self.pred("nuwro135.npz", self.LABEL % (0.135, 0.93827))
        c = self.cfg()
        d = json.loads(c.read_text())
        d["vertices"]["nuwro"] = bad
        c.write_text(json.dumps(d))
        rc, text = run(C.main, ["--config", str(c)])
        self.assertEqual(rc, 3)
        self.assertIn("m_pi = 0.135", text)

    def test_unlabeled_sha_and_definition_refusals(self):
        c = self.cfg(reference=self.pred("nolabel.npz", "no pion clause here"))
        self.assertEqual(run(C.main, ["--config", str(c)])[0], 3)
        c = self.cfg()
        d = json.loads(c.read_text())
        d["vertices"]["gibuu"]["sha256"] = "0" * 64
        c.write_text(json.dumps(d))
        rc, text = run(C.main, ["--config", str(c)])
        self.assertEqual(rc, 3)
        self.assertIn("sha256", text)
        c = self.cfg(eavail_definition={"name": "135"})
        rc, text = run(C.main, ["--config", str(c)])
        self.assertEqual(rc, 3)
        self.assertIn("not 139", text)



class CDefProvenance(unittest.TestCase):
    """DIR-RULING-2K-CDEF-PROVENANCE-1218: an unlabeled product passes only through its recorded, re-hashed,
    one-mass 0.13957 pre-fix product. Planted fixtures; the real metas are in RealInputs below."""
    EDGES, LABEL = CDef.EDGES, CDef.LABEL
    GOOD = CDef.LABEL % (0.13957, 0.93827)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(os.path.realpath(self.tmp.name))   # no link in the fixture paths (macOS /var -> /private/var)

    def tearDown(self):
        self.tmp.cleanup()

    def npz(self, name, meta):
        import f0_ratio139 as F
        p = self.d / name
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "wb") as fh:
            np.savez(fh, xsec_flat=np.ones(4), sumw2_flat=np.zeros(4),
                     **{f"edges_{a}": e for a, e in zip(F.AXES, self.EDGES)},
                     shape=np.asarray([len(e) - 1 for e in self.EDGES]), meta_json=np.asarray(json.dumps(meta)))
        return p

    def slot(self, p):
        return {"label": p.name, "path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}

    NO = object()

    def prefix(self, pre_label=GOOD, where="gen5d/gibuu_pre.npz"):
        meta = {"generator": "gibuu"} if pre_label is self.NO else {"definitions": {"eavail": pre_label}, "generator": "gibuu"}
        return self.npz(where, meta)

    def record(self, p):
        return {"path": str(p), "sha256": hashlib.sha256(Path(p).read_bytes()).hexdigest()}

    def fluxfix(self, pre_label=GOOD, pf="auto", schema=C.FLUXFIX_SCHEMA, own=NO):
        pre = self.prefix(pre_label)
        if pf == "auto":
            pf = self.record(pre)
        meta = {"schema": schema, "generator": "gibuu_cv"}
        if pf is not None:
            meta["pre_fix_product"] = pf
        if own is not self.NO:
            meta["definitions"] = own
        return self.npz("gen5d_fluxfix/gibuu_fluxfix.npz", meta)

    def cfg(self, gibuu):
        c = {"eavail_definition": {"name": "139"},
             "reference": self.slot(self.npz("gen5d_fluxfix/ref.npz", {"definitions": {"eavail": self.GOOD}})),
             "vertices": {v: self.slot(self.npz(f"gen5d_fluxfix/{v}.npz", {"definitions": {"eavail": self.GOOD}}))
                          for v in ("genie_mec", "nuwro")}}
        c["vertices"]["gibuu"] = self.slot(gibuu)
        p = self.d / "config-139.json"
        p.write_text(json.dumps(c))
        return p

    def refuses(self, gibuu, must):
        rc, text = run(C.main, ["--config", str(self.cfg(gibuu))])
        self.assertEqual(rc, 3, text)
        self.assertIn(must, text)
        self.assertNotIn("PASS", text)

    def test_the_provenance_route_passes_and_is_logged(self):
        ff = self.fluxfix()
        rc, out, err = run3(C.main, ["--config", str(self.cfg(ff))])
        self.assertEqual(rc, 0, out + err)
        self.assertIn("PASS: 4 predictions", out)
        line = [x for x in out.splitlines() if x.startswith("[C-DEF] vertex gibuu:")]   # stdout: the job.out line
        self.assertEqual(len(line), 1, out)
        self.assertIn("m_pi 0.13957 GeV", line[0])
        self.assertIn("by provenance, DIR-RULING-2K-CDEF-PROVENANCE-1218", line[0])
        self.assertIn(str(self.d / "gen5d" / "gibuu_pre.npz"), line[0])
        self.assertEqual(sum("by provenance" in x for x in out.splitlines()), 1, out)
        self.assertNotIn("provenance", err)

    def test_pre_fix_product_missing(self):
        self.refuses(self.fluxfix(pf=None), "pre_fix_product is not")

    def test_pre_fix_product_malformed(self):
        """Each record names a REAL pre-fix file with its true digest, but in a form the route refuses."""
        pre = self.prefix()
        good = self.record(pre)
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(self.d)   # the relative path resolves to the real file from here
        for pf in ({"path": "gen5d/gibuu_pre.npz", "sha256": good["sha256"]},
                   {"path": good["path"], "sha256": good["sha256"].upper()},
                   {"path": good["path"]}, {"path": good["path"], "sha256": None}, "not a dict"):
            with self.subTest(pf=pf):
                self.refuses(self.fluxfix(pf=pf), "pre_fix_product is not")

    def test_sha_mismatch(self):
        self.refuses(self.fluxfix(pf={"path": str(self.d / "gen5d" / "gibuu_pre.npz"), "sha256": "0" * 64}),
                     "not the recorded " + "0" * 64)

    def test_pre_fix_file_absent(self):
        self.refuses(self.fluxfix(pf={"path": str(self.d / "gen5d" / "absent.npz"), "sha256": "0" * 64}), "unreadable")

    def test_pre_fix_outside_the_products_root(self):
        for where in ("other/gibuu_pre.npz", "gen5d_fluxfix/gibuu_pre.npz", "x/gen5d/gibuu_pre.npz"):
            with self.subTest(where=where):
                self.refuses(self.fluxfix(pf=self.record(self.prefix(where=where))), "is not in its own root's gen5d/")
        self.refuses(self.fluxfix(pf={"path": "/proc/self/fd/0", "sha256": "0" * 64}), "is not in its own root's gen5d/")

    def test_pre_fix_symlink_is_refused(self):
        real = self.prefix(where="store/gibuu_pre.npz")
        link = self.d / "gen5d" / "gibuu_link.npz"
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(real)
        self.refuses(self.fluxfix(pf={"path": str(link), "sha256": self.record(real)["sha256"]}),
                     "is not a regular file (or is a link)")

    def test_pre_fix_fifo_is_refused_without_hanging(self):
        """A writerless FIFO must be refused by type, and must never block the check (read r2 MINOR)."""
        import signal
        real = self.prefix(where="store/gibuu_pre.npz")
        fifo = self.d / "gen5d" / "gibuu_fifo.npz"
        fifo.parent.mkdir(parents=True, exist_ok=True)
        os.mkfifo(fifo)

        def hung(*_):
            raise AssertionError("C-DEF blocked on a FIFO")
        old = signal.signal(signal.SIGALRM, hung)
        signal.alarm(10)
        try:
            self.refuses(self.fluxfix(pf={"path": str(fifo), "sha256": self.record(real)["sha256"]}),
                         "is not a regular file (or is a link)")
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old)

    def swapper(self, which):
        """(config, recorded file, patch): a 135 pre-fix at the path; the recorded bytes are a 139 one. `which` swaps
        the 139 file in just before os.open ('open'), or swaps the 135 back in just before os.close ('close')."""
        from unittest import mock
        p135 = self.prefix(pre_label=self.LABEL % (0.135, 0.93827))
        p139 = self.prefix(where="gen5d/gibuu_pre139.npz")
        keep135 = self.d / "gen5d" / "keep135.npz"
        keep135.write_bytes(p135.read_bytes())
        rec = self.record(p139)
        meta = {"schema": C.FLUXFIX_SCHEMA, "generator": "gibuu_cv",
                "pre_fix_product": {"path": str(p135), "sha256": rec["sha256"]}}
        cfg = self.cfg(self.npz("gen5d_fluxfix/gibuu_fluxfix.npz", meta))
        if which == "open":
            real_open = os.open

            def op(path, *a, **k):
                if str(path) == str(p135) and p139.exists():
                    os.replace(p139, p135)
                return real_open(path, *a, **k)
            return cfg, mock.patch.object(C.os, "open", side_effect=op)
        real_close = os.close

        def cl(fd):
            real_close(fd)
            if keep135.exists():
                os.replace(keep135, p135)
        os.replace(p139, p135)   # the 139 bytes are at the path when lstat and open look
        return cfg, mock.patch.object(C.os, "close", side_effect=cl)

    def test_a_swap_between_lstat_and_open_is_refused(self):
        """The fstat check refuses BEFORE any byte of the swapped-in file is read (KI-153 (4): the later lstat checks
        also catch this swap, so the diagnostic alone was what killed CDEF_OPENED_NOT_CHECKED)."""
        from unittest import mock
        cfg, patch = self.swapper("open")
        real_fdopen = os.fdopen
        reads = []

        def fd_open(*a, **k):
            reads.append(a)
            return real_fdopen(*a, **k)
        with patch, mock.patch.object(C.os, "fdopen", side_effect=fd_open):
            rc, text = run(C.main, ["--config", str(cfg)])
        self.assertEqual(reads, [], "the swapped-in file was read before the refusal")   # first: the behaviour kills
        self.assertEqual(rc, 3, text)
        self.assertIn("changed between lstat and open", text)

    def test_an_in_place_rewrite_during_the_read_is_refused(self):
        """Read r3 BLOCKER: the recorded 139 pre-fix is rewritten IN PLACE (same inode) with 135 bytes after the
        descriptor's last fstat and before C-DEF's last lstat; it must refuse, not PASS on the stale bytes."""
        from unittest import mock
        p139 = self.prefix()
        p135 = self.prefix(pre_label=self.LABEL % (0.135, 0.93827), where="store/gibuu_pre135.npz")
        cfg = self.cfg(self.fluxfix(pf={"path": str(p139), "sha256": self.record(p139)["sha256"]}))
        ino = os.lstat(p139).st_ino
        real_close = os.close
        done = []

        def cl(fd):
            real_close(fd)
            if not done:
                done.append(1)
                before = os.lstat(p139)
                with open(p139, "r+b") as fh:   # same inode: truncate and write
                    fh.truncate(0)
                    fh.write(p135.read_bytes())
                os.utime(p139, ns=(before.st_atime_ns, before.st_mtime_ns + 5_000_000_000))
        with mock.patch.object(C.os, "close", side_effect=cl):
            rc, text = run(C.main, ["--config", str(cfg)])
        self.assertTrue(done, "the rewrite never ran")
        self.assertEqual(os.lstat(p139).st_ino, ino, "the fixture must keep the inode")
        self.assertEqual(rc, 3, text)
        self.assertIn("was rewritten in place while it was read", text)
        self.assertNotIn("PASS", text)

    def test_a_replacement_during_the_read_is_refused(self):
        cfg, patch = self.swapper("close")
        with patch:
            rc, text = run(C.main, ["--config", str(cfg)])
        self.assertEqual(rc, 3, text)
        self.assertIn("was replaced while it was read", text)

    def test_a_non_canonical_pre_fix_path_is_refused_by_name(self):
        pre = self.prefix()
        for spelled in (str(self.d / "gen5d") + "/./gibuu_pre.npz", str(self.d / "gen5d") + "//gibuu_pre.npz",
                        str(self.d / "x") + "/../gen5d/gibuu_pre.npz"):
            with self.subTest(path=spelled):
                self.refuses(self.fluxfix(pf={"path": spelled, "sha256": self.record(pre)["sha256"]}),
                             "pre_fix_product is not")

    def test_a_relative_slot_path_finds_its_root(self):
        ff = self.fluxfix()
        c = json.loads(self.cfg(ff).read_text())
        c["vertices"]["gibuu"]["path"] = "gen5d_fluxfix/gibuu_fluxfix.npz"
        cp = self.d / "config-rel.json"
        cp.write_text(json.dumps(c))
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(self.d)
        rc, text = run(C.main, ["--config", str(cp)])
        self.assertEqual(rc, 0, text)
        self.assertIn("by provenance", text)

    def test_malformed_npz_never_escapes(self):
        """Read r2 MAJOR: an inf in the route's shape (OverflowError), and a bad CRC in a labelled slot's member that
        read_prediction alone would not catch (BadZipFile), each refuse 3; an escape FAILs this test, never ERRORs it."""
        import zipfile
        import f0_ratio139 as F
        ff = self.fluxfix()
        z = dict(np.load(ff))
        z["shape"] = np.asarray([np.inf, 1, 1, 1, 1])
        bad_shape = self.d / "gen5d_fluxfix" / "inf.npz"
        with open(bad_shape, "wb") as fh:
            np.savez(fh, **z)
        crc = self.npz("gen5d_fluxfix/crc.npz", {"definitions": {"eavail": self.GOOD}})
        with zipfile.ZipFile(crc) as zf:
            info = zf.getinfo("xsec_flat.npy")
        raw = bytearray(crc.read_bytes())
        start = info.header_offset + 30 + len(info.filename.encode()) + len(info.extra)
        raw[start + info.compress_size - 1] ^= 0xFF
        crc.write_bytes(bytes(raw))
        self.assertTrue(F.AXES)
        for case, cfg in (("inf shape", self.cfg(bad_shape)), ("bad CRC", self.cfg(crc))):
            with self.subTest(case=case):
                try:
                    rc, text = run(C.main, ["--config", str(cfg)])
                except Exception as e:   # noqa: BLE001
                    self.fail(f"{case}: escaped C-DEF's exit-3 handler: {e!r}")
                self.assertEqual(rc, 3, text)
                self.assertNotIn("PASS", text)

    def test_bytes_parser_agrees_with_read_prediction(self):
        """prediction_from (the pre-fix parse on hashed bytes) == f0_ratio139.read_prediction, label by label."""
        import f0_ratio139 as F
        for lab in (self.GOOD, self.LABEL % (0.135, 0.93827), "pi+- +E-0.13957, pi+- +E-0.135,", "", None, self.NO):
            with self.subTest(label=lab):
                p = self.prefix(pre_label=lab, where="gen5d/parity.npz")
                try:
                    want = F.read_prediction(p)["mass_text"]
                except F.Stop:
                    want = "Stop"
                try:
                    got = C.prediction_from(p.read_bytes(), str(p))["mass_text"]
                except F.Stop:
                    got = "Stop"
                self.assertEqual(got, want)

    def test_a_zero_extent_shape_is_stricter_than_read_prediction(self):
        """KI-153 (3), a recorded asymmetry: prediction_from refuses a zero-extent axis (structure: n <= 0) that
        f0_ratio139.read_prediction accepts. C-DEF is stricter, never looser; the code is pinned and not aligned."""
        import f0_ratio139 as F
        edges = [np.array([0.0])] + list(self.EDGES[1:])   # axis 0 has one edge: zero bins
        p = self.d / "gen5d" / "zero.npz"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "wb") as fh:
            np.savez(fh, xsec_flat=np.ones(0), sumw2_flat=np.zeros(0),
                     **{f"edges_{a}": e for a, e in zip(F.AXES, edges)},
                     shape=np.asarray([len(e) - 1 for e in edges]),
                     meta_json=np.asarray(json.dumps({"definitions": {"eavail": self.GOOD}})))
        self.assertEqual(F.read_prediction(p)["mass_text"], "0.13957")
        with self.assertRaises(F.Stop) as cm:
            C.prediction_from(p.read_bytes(), str(p))
        self.assertIn("does not match its edges", str(cm.exception))

    def test_a_linked_directory_in_the_pre_fix_path_is_refused(self):
        pre = self.npz("elsewhere/gibuu_pre.npz", {"definitions": {"eavail": self.GOOD}, "generator": "gibuu"})
        (self.d / "gen5d").symlink_to(self.d / "elsewhere", target_is_directory=True)
        meta = {"schema": C.FLUXFIX_SCHEMA, "generator": "gibuu_cv",
                "pre_fix_product": {"path": str(self.d / "gen5d" / "gibuu_pre.npz"), "sha256": self.record(pre)["sha256"]}}
        self.refuses(self.npz("gen5d_fluxfix/gibuu_fluxfix.npz", meta), "has a link in its path")

    def test_pre_fix_label_135(self):
        self.refuses(self.fluxfix(pre_label=self.LABEL % (0.135, 0.93827)), "m_pi = 0.135 GeV")

    def test_pre_fix_label_two_masses(self):
        two = "gamma +E, pi+- +E-0.13957, pi+- +E-0.135, p +E-0.93827 GeV"
        self.refuses(self.fluxfix(pre_label=two), "not exactly one")

    def test_pre_fix_label_empty_or_absent(self):
        for lab in ("", None, self.NO):
            with self.subTest(label=lab):
                self.refuses(self.fluxfix(pre_label=lab), "not exactly one")

    def test_other_schema_has_no_route(self):
        self.refuses(self.fluxfix(schema="gen5d/v1"), "no provenance route")
        self.refuses(self.npz("plain.npz", {"generator": "nuwro_cv"}), "no provenance route")

    def test_an_own_label_is_never_rerouted(self):
        """Any `definitions` key is the product's own: a null, empty, malformed or 135 label, an object without
        eavail, or a non-object, refuses 3 without the route (read r1 BLOCKER 1; the director's null item)."""
        for own in ({"eavail": ""}, {"eavail": "no pion clause"}, {"eavail": self.LABEL % (0.135, 0.93827)},
                    {"eavail": None}, {}, None, ["bad"], [{"eavail": "pi+- +E-0.13957,"}], "text"):
            with self.subTest(own=own):
                rc, text = run(C.main, ["--config", str(self.cfg(self.fluxfix(own=own)))])
                self.assertEqual(rc, 3, text)
                self.assertNotIn("provenance", text)
                self.assertNotIn("PASS", text)

    def test_a_non_object_definitions_on_a_labelled_slot_refuses_3(self):
        p = self.npz("gen5d_fluxfix/odd.npz", {"definitions": ["bad"]})
        rc, text = run(C.main, ["--config", str(self.cfg(p))])
        self.assertEqual(rc, 3, text)
        self.assertIn("is not an object", text)

    def test_a_pre_fix_with_non_object_definitions_refuses_3(self):
        pre = self.npz("gen5d/gibuu_pre.npz", {"definitions": ["bad"], "generator": "gibuu"})
        meta = {"schema": C.FLUXFIX_SCHEMA, "generator": "gibuu_cv", "pre_fix_product": self.record(pre)}
        cfg = self.cfg(self.npz("gen5d_fluxfix/gibuu_fluxfix.npz", meta))
        try:   # an escaped exception must FAIL this test, never ERROR it (the mutant runner scores FAIL only)
            rc, text = run(C.main, ["--config", str(cfg)])
        except Exception as e:   # noqa: BLE001
            self.fail(f"the exception escaped C-DEF's exit-3 handler: {e!r}")
        self.assertEqual(rc, 3, text)
        self.assertIn("is not an object", text)   # refused by name, not by the catch-all (read r2)

    def test_a_broken_product_is_refused_on_the_route(self):
        ff = self.fluxfix()
        import f0_ratio139 as F
        z = dict(np.load(ff))
        z["xsec_flat"] = np.array([1.0, np.nan, 1.0, 1.0])
        with open(ff, "wb") as fh:
            np.savez(fh, **z)
        self.refuses(ff, "not finite")
        z["xsec_flat"] = np.ones(3)
        with open(ff, "wb") as fh:
            np.savez(fh, **z)
        self.refuses(ff, "does not match")
        z = dict(np.load(ff))   # read r1 MINOR: a non-positive shape whose product is still the flat size
        z["shape"] = np.asarray([-1, -1, 1, 1, 1])
        z["edges_" + F.AXES[0]] = np.asarray([], float)
        z["edges_" + F.AXES[1]] = np.asarray([], float)
        z["xsec_flat"], z["sumw2_flat"] = np.ones(1), np.zeros(1)
        for a in F.AXES[2:]:
            z["edges_" + a] = np.asarray([0.0, 1.0])
        with open(ff, "wb") as fh:
            np.savez(fh, **z)
        self.refuses(ff, "does not match")


class RealInputs(unittest.TestCase):
    """L01 pre-flight (DIR-RULING-2K-CDEF-PROVENANCE-1218): C-DEF's label rule on the COMMITTED order 3 r11 metas for
    all four slots of the committed config-139, before any job. Slot -> meta via config-139's own receipt record."""

    def setUp(self):
        self.cfg = json.loads((HERE / "config-139.json").read_text())
        rec = self.cfg["generated_by"]["sources"]["order3_receipt"]
        self.rpath = REPO / rec["path"]
        self.assertEqual(hashlib.sha256(self.rpath.read_bytes()).hexdigest(), rec["sha256"])
        self.receipt = json.loads(self.rpath.read_text())
        self.out = self.rpath.parent
        self.root = Path(self.receipt["tree"]).parent

    def meta(self, path):
        rel = Path(path).relative_to(self.root)
        m = self.out / rel.parent / (rel.name[:-len(".npz")] + ".meta.json.txt")
        self.assertTrue(m.is_file(), m)
        return json.loads(m.read_text())

    def slots(self):
        return {"reference": self.cfg["reference"], **{f"vertex {k}": v for k, v in self.cfg["vertices"].items()}}

    def test_four_slots_each_pass_by_label_or_by_provenance(self):
        import ratio_guard139
        want = [C.WANT]
        shas = {p["path"]: p["sha256"] for p in self.receipt["products"]}
        routes = {}
        slots = self.slots()
        self.assertEqual(len(slots), 4)
        for name, spec in slots.items():
            self.assertEqual(shas[spec["path"]], spec["sha256"], name)
            m = self.meta(spec["path"])
            if not C.unlabeled(m):
                self.assertEqual(ratio_guard139.label_masses(m["definitions"]["eavail"]), want, name)
                routes[name] = "label"
                continue
            self.assertEqual(m.get("schema"), C.FLUXFIX_SCHEMA, name)
            pf = m["pre_fix_product"]
            self.assertRegex(pf["sha256"], r"^[0-9a-f]{64}$", name)
            self.assertIn(pf["path"], shas, f"{name}: the pre-fix product is not a product of order 3's receipt")
            self.assertEqual(shas[pf["path"]], pf["sha256"], f"{name}: pre-fix sha vs order 3's receipt")
            self.assertEqual((Path(pf["path"]).parent.name, Path(pf["path"]).parent.parent),
                             ("gen5d", Path(spec["path"]).parent.parent), f"{name}: the pre-fix is not in its root's gen5d/")
            pm = self.meta(pf["path"])
            self.assertFalse(C.unlabeled(pm), f"{name}: the pre-fix has no label")
            self.assertEqual(ratio_guard139.label_masses(pm["definitions"]["eavail"]), want, name)
            routes[name] = "provenance"
        self.assertEqual(routes, {"reference": "label", "vertex genie_mec": "label", "vertex nuwro": "label",
                                  "vertex gibuu": "provenance"})

    def test_c_def_end_to_end_on_the_real_metas(self):
        """The real metas in planted arrays: only the paths and digests that need NERSC's bytes are rewritten."""
        import f0_ratio139 as F
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(os.path.realpath(tmp.name))
        edges = CDef.EDGES
        shas = {p["path"]: p["sha256"] for p in self.receipt["products"]}

        def write(name, meta):
            p = d / name
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "wb") as fh:
                np.savez(fh, xsec_flat=np.ones(4), sumw2_flat=np.zeros(4),
                         **{f"edges_{a}": e for a, e in zip(F.AXES, edges)},
                         shape=np.asarray([len(e) - 1 for e in edges]), meta_json=np.asarray(json.dumps(meta)))
            return p

        c = {"eavail_definition": self.cfg["eavail_definition"], "vertices": {}}
        for name, spec in self.slots().items():
            m = self.meta(spec["path"])
            if C.unlabeled(m):
                rec = m["pre_fix_product"]
                self.assertEqual(shas.get(rec["path"]), rec["sha256"])   # the real record, before it is rewritten
                self.assertRegex(rec["sha256"], r"^[0-9a-f]{64}$")
                pre = write("gen5d/" + Path(rec["path"]).name, self.meta(rec["path"]))
                m = {**m, "pre_fix_product": {**rec, "path": str(pre),
                                              "sha256": hashlib.sha256(pre.read_bytes()).hexdigest()}}
            p = write("gen5d_fluxfix/" + Path(spec["path"]).name, m)
            s = {"label": spec["label"], "path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
            if name == "reference":
                c["reference"] = s
            else:
                c["vertices"][name.split(" ", 1)[1]] = s
        cp = d / "config-139.json"
        cp.write_text(json.dumps(c))
        rc, text = run(C.main, ["--config", str(cp)])
        self.assertEqual(rc, 0, text)
        self.assertIn("PASS: 4 predictions", text)
        self.assertEqual([x.split(":")[0] for x in text.splitlines() if "by provenance" in x], ["[C-DEF] vertex gibuu"])


if __name__ == "__main__":
    unittest.main()
