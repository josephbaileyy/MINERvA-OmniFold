#!/usr/bin/env python3
"""Tests for the F0 rows 1-4 gates package (eav139, 2026-12-13).  python3 -I test_f0_gates.py

They read the committed sources through git at HEAD (the generator) and build fixture roots in a private temp dir
(credit, census, postfetch, job). Nothing touches NERSC. numpy is used only to WRITE fixture npz files; the gates
read them without it."""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import f0_gates as g  # noqa: E402
import make_f0_tables as mk  # noqa: E402

REPO = os.environ.get("F0_REPO") or subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], check=True,
                                                   stdout=subprocess.PIPE).stdout.decode().strip()   # a mutant copy sets it
HEAD = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], check=True, stdout=subprocess.PIPE).stdout.decode().strip()
TABLE = os.path.join(HERE, "tables", "f0-members.json")
RECEIPT = os.path.join(HERE, "tables", "delete-receipt-1123db85.tsv")
PROT = g.load_prot()
SHOW = mk.show


def sha(b):
    return hashlib.sha256(b).hexdigest()


def table_sha():
    with open(TABLE, "rb") as fh:
        return sha(fh.read())


def tmpdir(prefix):
    base = os.environ.get("TMPDIR") or None
    return os.path.realpath(tempfile.mkdtemp(prefix=prefix, dir=base))


def patched_show(path_key, transform):
    """mk.show with the bytes of SRC[path_key] replaced by transform(bytes); the pins are relaxed for that key."""
    target = mk.SRC[path_key]

    def fake(repo, commit, path):
        raw = SHOW(repo, commit, path)
        return transform(raw) if path == target else raw
    return fake


def build_with(path_key, transform, unpin=True):
    pins = dict(mk.PINS)
    if unpin and path_key in pins:
        pins.pop(path_key)
    with mock.patch.object(mk, "show", patched_show(path_key, transform)), mock.patch.object(mk, "PINS", pins):
        return mk.build(REPO, HEAD)


class Generator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = mk.build(REPO, HEAD)
        cls.doc = json.loads(cls.files["f0-members.json"])

    def test_committed_tables_regenerate_byte_identical(self):
        for name, text in self.files.items():
            with open(os.path.join(HERE, "tables", name), encoding="utf-8") as fh:
                self.assertEqual(fh.read(), text, name)

    def test_counts_names_and_fence(self):
        ms = self.doc["members"]
        self.assertEqual(len(ms), 222)
        self.assertEqual({c: sum(m["class"] == c for m in ms) for c in g.CLASSES},
                         {"f0r1": 120, "f0r2": 20, "f0r3": 2, "f0r4": 80})
        self.assertEqual(len({m["name"] for m in ms}), 222)
        for m in ms:
            self.assertEqual(mk.fence(m["argv"], PROT), [], m["name"])
            self.assertIn("{OUT}", " ".join(m["argv"]))
            k = m["argv"].index("--pseudo-seeds") if "--pseudo-seeds" in m["argv"] else None
            if k is not None:
                a, b = m["argv"][k + 1].split(":")
                self.assertEqual(a, b, m["name"])
                self.assertTrue(m["product"].endswith(f"_s{a}.npz"), m["name"])

    def test_generator_fence_catches_every_plant_form(self):
        for form in PLANTS + ("{parent}",):
            tok = form.format(p=PROT[0], parent=os.path.dirname(PROT[0]))
            self.assertTrue(mk.fence(["--x", tok], PROT), form)
        self.assertEqual(mk.fence(["--x", "/pscratch/sd/j/josephrb/eav139-f0-stage-20261213/bank"], PROT), [])

    def test_opened_indirect_reads_are_the_four_rho(self):
        op = {(r["field"], r["path"]) for m in self.doc["members"] for r in m["reads"]
              if r["kind"] == "indirect" and r["opened"]}
        self.assertEqual({f for f, _ in op}, {"rho_npz.path"})
        self.assertEqual(len({p for _, p in op}), 4)
        lab = {r["field"] for m in self.doc["members"] for r in m["reads"] if r["kind"] == "indirect" and not r["opened"]}
        self.assertIn("control.s5n_ratio.path", lab)

    def test_every_member_passes_the_gate(self):
        t = g.load_table(TABLE, table_sha())
        for m in t["members"]:
            g.check_member(t, m["name"], m["class"], PROT)

    def test_threads_32_on_every_member(self):
        for m in self.doc["members"]:
            a = m["argv"]
            self.assertEqual(a.count("--threads"), 1, m["name"])
            self.assertEqual(a[a.index("--threads") + 1], "32", m["name"])

    def test_row4_threads_not_32_refused(self):
        def tr(raw):
            return raw.replace(b"--threads\t32", b"--threads\t16", 1)
        with self.assertRaisesRegex(mk.Refused, "--threads is not 32"):
            build_with("s3r_f4b", tr)

    def test_row1_line_with_threads_refused(self):
        def tr(raw):
            return raw.replace(b"--bkg-mode\tnegweight-refined", b"--threads\t8\t--bkg-mode\tnegweight-refined", 1)
        with self.assertRaisesRegex(mk.Refused, "sets --threads"):
            build_with("cand_assess", tr)

    def test_nuwro_precedence_s3v(self):
        nu = [m for m in self.doc["members"] if m["name"] in {f"f4_nuwro_cv_half_s{s}" for s in range(970000, 970004)}]
        self.assertEqual(len(nu), 4)
        for m in nu:
            self.assertEqual(m["source"]["table"], mk.SRC["s3v_f4"])
            self.assertEqual(m["source"]["also"], [mk.SRC["s3r_f4b"] + ":6"])
            self.assertEqual(m["source"]["options_differ"], ["--detector-dir"])
            self.assertNotIn("--detector-dir", m["argv"])
        others = [m for m in self.doc["members"] if m["source"]["also"]]
        self.assertEqual(sorted(m["name"] for m in others), sorted(m["name"] for m in nu))

    def test_two_lines_outside_row4_refused(self):
        def tr(raw):                                                   # line 3 (800005:800009) now also holds 800000-4
            return raw.replace(b"800005:800009", b"800000:800009", 1)
        with self.assertRaisesRegex(mk.Refused, "no rule picks one"):
            build_with("cand_assess", tr)

    def test_row2_ratio_from_committed_copy(self):
        r2 = [m for m in self.doc["members"] if m["class"] == "f0r2"]
        for m in r2:
            self.assertIn(mk.FLUXFIX_REPO, m["argv"])
            self.assertNotIn(mk.FLUXFIX_PSCRATCH, m["argv"])
            self.assertIn({"path": mk.FLUXFIX_REPO, "kind": "repo", "original": mk.FLUXFIX_PSCRATCH,
                           "sha256": mk.FLUXFIX_SHA}, m["reads"])

    def test_row2_ratio_pin_refused(self):
        with mock.patch.object(mk, "FLUXFIX_SHA", "0" * 64):
            with self.assertRaisesRegex(mk.Refused, "is not 00000000"):
                mk.build(REPO, HEAD)

    def test_unlisted_absolute_read_refused(self):
        def tr(raw):
            return raw.replace(b"/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz",
                               b"/pscratch/sd/j/josephrb/elsewhere/bkg_dump.npz", 1)
        with self.assertRaisesRegex(mk.Refused, "neither staged nor in place"):
            build_with("cand_assess", tr)

    def test_protected_path_in_a_json_read_refused(self):
        real = mk.show

        def fake(repo, commit, path):
            raw = real(repo, commit, path)
            if path.endswith("null-genie_cv-F.json"):
                d = json.loads(raw)
                d["extra"] = {"path": PROT[0]}
                return json.dumps(d).encode()
            return raw
        with mock.patch.object(mk, "show", fake):
            with self.assertRaisesRegex(mk.Refused, "names protected"):
                mk.build(REPO, HEAD)

    def test_pinned_source_change_refused(self):
        with self.assertRaisesRegex(mk.Refused, "re-scope"):
            build_with("read_set", lambda raw: raw + b"\n", unpin=False)

    def test_staged_reads_under_root_and_protected_originals_mapped(self):
        for m in self.doc["members"]:
            for r in m["reads"]:
                if r["kind"] in ("staged", "staged-dir"):
                    self.assertTrue(r["path"].startswith(mk.ROOT + "/"), r)
                    self.assertTrue(any(mk.under(r["original"], q) for q in PROT), r)
        kinds = {r["path"]: r["kind"] for m in self.doc["members"] for r in m["reads"]}
        self.assertEqual(kinds[mk.ROOT + "/bank"], "staged-dir")
        self.assertEqual(kinds[mk.ROOT + "/inputs/of_inputs_5d.npz"], "staged")

    def test_row3_argv_is_sbatch_pvl_command(self):
        m = [m for m in self.doc["members"] if m["name"] == "L-5D-PV_e_closure_tune_v1"][0]
        w = m["argv"][m["argv"].index("--") + 1:]
        self.assertEqual(w[:6], ["--rung", "L-5D-PV", "--arm", "e", "--features", "all"])
        self.assertEqual(w[w.index("--expect-ratio-sha256") + 1],
                         "13bb1eae4ce0db4023bb29a5b98ca8b7e1e22288a1547f6a31a735fa1445435b")
        self.assertIn("--closure", w)
        self.assertEqual(w[-2:], ["--out", "{OUT}/L-5D-PV_e_closure_tune_v1.npz"])


PLANTS = ("{p}", "--x={p}", "a,{p}/sub", "d1=eavail_shape:1.0:{p}", "'{p}'", " {p}")


def parent_plant():
    return os.path.dirname(PROT[0])


class Gates(unittest.TestCase):
    def setUp(self):
        self.t = g.load_table(TABLE, table_sha())

    def mutated(self, name, fn):
        t = json.loads(json.dumps(self.t))
        m = g.member(t, name)
        fn(m)
        return t, m

    def test_class_gate(self):
        with self.assertRaisesRegex(g.Refused, "is not one of"):
            g.check_member(self.t, "f4_genie_cv_half_s970000", "f0r5", PROT)
        with self.assertRaisesRegex(g.Refused, "is class f0r4, not f0r1"):
            g.check_member(self.t, "f4_genie_cv_half_s970000", "f0r1", PROT)
        with self.assertRaisesRegex(g.Refused, "0 members named"):
            g.check_member(self.t, "nobody", "f0r1", PROT)

    def test_read_back_plants_refused(self):
        for q in (PROT[0], [p for p in PROT if "bank_sweep_5d_bkgaware" in p][0]):
            for form in PLANTS:
                t, m = self.mutated("f4_genie_cv_half_s970000",
                                    lambda m: m["argv"].extend(["--extra", form.format(p=q)]))
                with self.assertRaisesRegex(g.Refused, "read-back fence", msg=form):
                    g.check_member(t, m["name"], m["class"], PROT)

    def test_parent_of_a_protected_path_refused(self):
        t, m = self.mutated("f4_genie_cv_half_s970000", lambda m: m["argv"].extend(["--extra", parent_plant()]))
        with self.assertRaisesRegex(g.Refused, "read-back fence"):
            g.check_member(t, m["name"], m["class"], PROT)

    def test_original_bank_in_place_of_staged_refused(self):
        def fn(m):
            k = m["argv"].index("--bank")
            m["argv"][k + 1] = mk.BANKDIR
        t, m = self.mutated("f4_genie_cv_half_s970000", fn)
        with self.assertRaisesRegex(g.Refused, "read-back fence"):
            g.check_member(t, m["name"], m["class"], PROT)

    def test_unrecorded_absolute_path_refused(self):
        t, m = self.mutated("f4_genie_cv_half_s970000",
                            lambda m: m["argv"].extend(["--extra", "/pscratch/sd/j/josephrb/other/x.npz"]))
        with self.assertRaisesRegex(g.Refused, "does not record"):
            g.check_member(t, m["name"], m["class"], PROT)

    def test_protected_read_record_refused(self):
        t, m = self.mutated("f4_genie_cv_half_s970000",
                            lambda m: m["reads"].append({"path": PROT[1], "kind": "indirect", "via": "x"}))
        with self.assertRaisesRegex(g.Refused, "read-back fence"):
            g.check_member(t, m["name"], m["class"], PROT)

    def test_wrapper_head_bound(self):
        for fn in (lambda m: m["argv"].__setitem__(2, "139"),
                   lambda m: m["argv"].__setitem__(8, "/pscratch/sd/j/josephrb/eav139-f0-stage-20261213/f0b/x.npz"),
                   lambda m: m["argv"].__setitem__(6, "universes")):
            t, m = self.mutated("f4_genie_cv_half_s970000", fn)
            with self.assertRaisesRegex(g.Refused, "reproduction head"):
                g.check_member(t, m["name"], m["class"], PROT)

    def test_reference_outside_f0b_refused(self):
        def fn(m):
            m["reference"]["staged"] = g.ROOT + "/inputs/x.npz"
        t, m = self.mutated("f4_genie_cv_half_s970000", fn)
        with self.assertRaisesRegex(g.Refused, "not under ROOT/f0b"):
            g.check_member(t, m["name"], m["class"], PROT)

    def test_concrete_argv(self):
        m = g.member(self.t, "f4_genie_cv_half_s970000")
        a = g.concrete_argv(m, "/pw/out", "/pw/prod")
        self.assertIn("/pw/out", a)
        self.assertIn("/pw/prod", a)
        self.assertFalse(any("{" in x for x in a))
        with self.assertRaises(g.Refused):
            g.concrete_argv(m, "relative", "/pw/prod")

    def test_table_pin_refused(self):
        with self.assertRaisesRegex(g.Refused, "is not 00000000"):
            g.load_table(TABLE, "0" * 64)


class Sbatch(unittest.TestCase):
    OK = ["sbatch", "-A", "m3246", "-C", "cpu", "-q", "debug", "-t", "00:15:00", "job.sh", "-C", "x"]

    def test_ok_forms(self):
        self.assertEqual(g.sbatch_ok(self.OK), "cpu")
        self.assertEqual(g.sbatch_ok(["sbatch", "--account=m3246_g", "--constraint=gpu", "--qos=debug",
                                      "--time=0:15:00", "j.sh"]), "gpu")
        self.assertEqual(g.sbatch_ok(["sbatch", "-Am3246", "-Ccpu", "-qdebug", "-t1", "j.sh"]), "cpu")

    def test_refusals(self):
        bad = {
            "no -C": ["sbatch", "-A", "m3246", "-q", "debug", "-t", "1", "j.sh"],
            "two -C": ["sbatch", "-A", "m3246", "-C", "cpu", "-C", "cpu", "-q", "debug", "-t", "1", "j.sh"],
            "gpu with cpu account": ["sbatch", "-A", "m3246", "-C", "gpu", "-q", "debug", "-t", "1", "j.sh"],
            "cpu with gpu account": ["sbatch", "-A", "m3246_g", "-C", "cpu", "-q", "debug", "-t", "1", "j.sh"],
            "other constraint": ["sbatch", "-A", "m3246", "-C", "knl", "-q", "debug", "-t", "1", "j.sh"],
            "compound": ["sbatch", "-A", "m3246_g", "-C", "gpu&hbm80g", "-q", "debug", "-t", "1", "j.sh"],
            "no qos": ["sbatch", "-A", "m3246", "-C", "cpu", "-t", "1", "j.sh"],
            "no time": ["sbatch", "-A", "m3246", "-C", "cpu", "-q", "debug", "j.sh"],
            "variable": ["sbatch", "-A", "m3246", "-C", "$POOL", "-q", "debug", "-t", "1", "j.sh"],
            "after the script": ["sbatch", "-A", "m3246", "-q", "debug", "-t", "1", "j.sh", "-C", "cpu"],
            "no account": ["sbatch", "-C", "cpu", "-q", "debug", "-t", "1", "j.sh"],
        }
        for why, a in bad.items():
            with self.assertRaises(g.Refused, msg=why):
                g.sbatch_ok(a)

    def test_scan(self):
        good = 'x=1\n# sbatch -A nothing here\nid=$(sbatch --parsable -A m3246 -C cpu -q debug -t 0:15:00 -o "$PW/l" j.sh "$PW")\n'
        self.assertEqual(g.scan(good, "good"), 1)
        for text in ('sbatch "${SB[@]}" -q debug -t 1 j.sh\n',
                     "sbatch -A m3246 -q debug -t 1 j.sh\n",
                     "sbatch -A m3246 -C 'cpu' -q debug -t 1 j.sh\n",
                     'sbatch -A m3246 -C cpu -q debug -t 1 j.sh\nsbatch -A m3246_g -q debug -t 1 j.sh\n'):
            with self.assertRaises(g.Refused, msg=text):
                g.scan(text, "bad")

    def test_package_shell_files_carry_explicit_C(self):
        for f in sorted(os.listdir(HERE)):
            if f.endswith(".sh"):
                with open(os.path.join(HERE, f), encoding="utf-8") as fh:
                    g.scan(fh.read(), f)

    def test_smoke_pair(self):
        s = g.smoke_lines(g.load_table(TABLE, table_sha()))
        self.assertEqual(s["member"], "f4_genie_cv_half_s970000")
        self.assertEqual(g.sbatch_ok(s["lines"]["cpu"]), "cpu")
        self.assertEqual(g.sbatch_ok(s["lines"]["gpu"]), "gpu")
        for pool, a in s["lines"].items():
            self.assertEqual(a[-2:], ["f4_genie_cv_half_s970000", pool])
            self.assertEqual(a[a.index("-t") + 1], "00:15:00")
            self.assertEqual(a[a.index("-N") + 1], "1")
        self.assertLessEqual(s["gpu_node_h_max"], 0.25)

    def test_policy_excerpt_states_separate_pools(self):
        with open(os.path.join(HERE, "nersc-policy-excerpt.txt"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("separate pools that can be used only on the respective resource", text)
        self.assertIn("https://docs.nersc.gov/jobs/policy/", text)


def write_npz(path, meta, extra_meta=False, obj=False):
    import numpy as np
    arrs = {"xsec_flat": np.zeros(3), "meta": np.array(json.dumps(meta, sort_keys=True))}
    if obj:
        arrs["meta"] = np.array([meta], dtype=object)
        np.savez(path, **arrs, allow_pickle=True) if False else np.savez(path, **arrs)
        return
    np.savez(path, **arrs)
    if extra_meta:
        with zipfile.ZipFile(path, "a") as z:
            z.writestr("meta", b"x")


class Fixture(unittest.TestCase):
    """A fixture ROOT: inputs/, bank/ (2 files), bank_detector/ (1), f0b/<one reference>, RECEIPT.json PASS."""

    def setUp(self):
        self.d = tmpdir("f0g-")
        self.root = os.path.join(self.d, "root")
        self.patch = mock.patch.object(g, "ROOT", self.root)
        self.patch.start()
        for sub in ("inputs", "bank", "bank_detector", "f0b/runs"):
            os.makedirs(os.path.join(self.root, sub))
        self.files = {}

        def put(rel, data):
            p = os.path.join(self.root, rel)
            with open(p, "wb") as fh:
                fh.write(data)
            os.chmod(p, 0o444)
            self.files[rel] = sha(data)
            return p
        self.put = put
        put("inputs/of.npz", b"of")
        put("bank/a.npy", b"a")
        put("bank/b.npy", b"b")
        put("bank_detector/d.npy", b"d")
        self.ref = os.path.join(self.root, "f0b/runs/f4_x_half_s970000.npz")
        write_npz(self.ref, {"code_sha256": {"s5p_nullexp.py": "1" * 64}, "hypothesis": {"path": "docs/x.json"},
                             "detector": "/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-x.npz"})
        os.chmod(self.ref, 0o444)
        with open(self.ref, "rb") as fh:
            self.files["f0b/runs/f4_x_half_s970000.npz"] = sha(fh.read())
        self.write_receipt("PASS")
        self.verdict = "line\nENS-STAGE-A DONE files=701 bytes=10 copied=2 resume_skips=0\n"

    def tearDown(self):
        self.patch.stop()
        for dp, dn, fn in os.walk(self.d):
            for x in dn + fn:
                try:
                    os.chmod(os.path.join(dp, x), 0o700)
                except OSError:
                    pass
        shutil.rmtree(self.d, ignore_errors=True)

    def write_receipt(self, verdict, mode=0o444, drop=None):
        p = os.path.join(self.root, "RECEIPT.json")
        if os.path.exists(p):
            os.chmod(p, 0o600)
            os.unlink(p)
        members = [{"dest": k, "sha256": v} for k, v in self.files.items() if not k.startswith("bank/") and k != drop]
        with open(p, "w") as fh:
            json.dump({"schema": "tapestage-receipt/1", "verdict": verdict, "dest_top": self.root,
                       "groups": {"all": {"members": members}}}, fh)
        os.chmod(p, mode)

    def path(self, rel):
        return os.path.join(self.root, rel)

    # ---- credit
    def test_credit_ok(self):
        for rel, s in self.files.items():
            self.assertTrue(g.credit(self.path(rel), s, self.root, bank_verdict=self.verdict))

    def test_credit_wrong_mode(self):
        os.chmod(self.path("inputs/of.npz"), 0o600)
        with self.assertRaisesRegex(g.Refused, "not 0444"):
            g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root)

    def test_credit_link(self):
        os.chmod(self.path("inputs"), 0o700)
        os.rename(self.path("inputs/of.npz"), self.path("inputs/real.npz"))
        os.symlink(self.path("inputs/real.npz"), self.path("inputs/of.npz"))
        with self.assertRaisesRegex(g.Refused, "not a regular file"):
            g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root)

    def test_credit_wrong_digest(self):
        with self.assertRaisesRegex(g.Refused, "does not list|hashes to"):
            g.credit(self.path("inputs/of.npz"), "2" * 64, self.root)

    def test_credit_bytes_differ_from_a_consistent_pin(self):
        self.files["inputs/of.npz"] = "3" * 64                 # receipt and caller agree; the bytes do not
        self.write_receipt("PASS")
        with self.assertRaisesRegex(g.Refused, "hashes to"):
            g.credit(self.path("inputs/of.npz"), "3" * 64, self.root)

    def test_credit_receipt_not_pass(self):
        self.write_receipt("STOP")
        with self.assertRaisesRegex(g.Refused, "not a PASS"):
            g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root)

    def test_credit_receipt_missing_or_open(self):
        self.write_receipt("PASS", mode=0o644)
        with self.assertRaisesRegex(g.Refused, "not 0444"):
            g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root)
        os.unlink(self.path("RECEIPT.json"))
        with self.assertRaises(FileNotFoundError):
            g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root)

    def test_credit_not_listed(self):
        self.write_receipt("PASS", drop="inputs/of.npz")
        with self.assertRaisesRegex(g.Refused, "does not list"):
            g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root)

    def test_credit_bank_needs_step_a_verdict(self):
        p, s = self.path("bank/a.npy"), self.files["bank/a.npy"]
        for v in (None, "", "ENS-STAGE-A FAIL x\n", "ENS-STAGE-A DONE files=700 bytes=1 copied=1 resume_skips=0\n",
                  "ENS-STAGE-A DONE files=701 bytes=1 copied=1 resume_skips=0\nlater line\n"):
            with self.assertRaisesRegex(g.Refused, "step a's verdict", msg=repr(v)):
                g.credit(p, s, self.root, bank_verdict=v)

    def test_credit_outside_root(self):
        with self.assertRaisesRegex(g.Refused, "is not under"):
            g.credit(self.d, "0" * 64, self.root)

    # ---- npz meta and postfetch
    def test_npz_meta_reads_without_numpy_pickle(self):
        m = g.npz_meta(self.ref)
        self.assertEqual(m["code_sha256"], {"s5p_nullexp.py": "1" * 64})

    def test_npz_meta_object_refused(self):
        import numpy as np
        p = os.path.join(self.d, "obj.npz")
        np.savez(p, meta=np.array([{"a": 1}], dtype=object))
        with self.assertRaisesRegex(g.Refused, "not a little-endian unicode scalar"):
            g.npz_meta(p)

    def test_npz_meta_two_members_refused(self):
        p = os.path.join(self.d, "two.npz")
        write_npz(p, {"a": 1}, extra_meta=True)
        with self.assertRaisesRegex(g.Refused, "2 meta members"):
            g.npz_meta(p)

    def test_path_verdicts(self):
        gone = [("/pscratch/sd/j/josephrb/a/deploy-1", "DELETED"), ("/pscratch/sd/j/josephrb/b", "INCOMPLETE")]
        self.assertEqual(g.path_verdict("/pscratch/sd/j/josephrb/a/deploy-1/x.py", gone), "deploy-dir")
        self.assertEqual(g.path_verdict("/pscratch/sd/j/josephrb/c/deploy/x.py", gone), "deploy-dir")
        self.assertTrue(g.path_verdict("/pscratch/sd/j/josephrb/b/x.npz", gone).startswith("incomplete:"))
        self.assertEqual(g.path_verdict("/pscratch/sd/j/josephrb/bc/x.npz", gone), "clear")
        self.assertEqual(g.path_verdict("/pscratch/sd/j/josephrb/deployed/x.npz", gone), "clear")

    def fixture_table(self):
        return {"members": [{"name": "f4_x_half_s970000", "class": "f0r4",
                             "reference": {"staged": self.ref, "sha256": self.files["f0b/runs/f4_x_half_s970000.npz"]},
                             "reads": [{"path": "/pscratch/sd/j/josephrb/gen5d/x.npz", "kind": "indirect", "via": "j",
                                        "field": "rho_npz.path", "opened": True},
                                       {"path": "/pscratch/sd/j/josephrb/lab/y.npz", "kind": "indirect", "via": "j",
                                        "field": "numerator.path", "opened": False}]}]}

    def test_postfetch_clear(self):
        ok, rows = g.postfetch(self.fixture_table(), self.root, [("/pscratch/sd/j/josephrb/zzz", "DELETED")])
        self.assertTrue(ok, rows)
        self.assertEqual(rows[0]["code_sha256"], {"s5p_nullexp.py": "1" * 64})
        self.assertEqual(len(rows[0]["paths"]), 3)

    def test_postfetch_label_under_deleted_root_is_noted_not_blocking(self):
        ok, rows = g.postfetch(self.fixture_table(), self.root, [("/pscratch/sd/j/josephrb/lab", "DELETED")])
        self.assertTrue(ok, rows)
        self.assertEqual([x["path"] for x in rows[0]["noted"]], ["/pscratch/sd/j/josephrb/lab/y.npz"])

    def test_postfetch_meta_path_under_deleted_root(self):
        ok, rows = g.postfetch(self.fixture_table(), self.root,
                               [("/pscratch/sd/j/josephrb/s5p-20260926/ratios", "DELETED")])
        self.assertFalse(ok)
        self.assertEqual([p["verdict"][:8] for p in rows[0]["paths"] if p["verdict"] != "clear"], ["deleted:"])

    def test_postfetch_indirect_path_incomplete(self):
        ok, rows = g.postfetch(self.fixture_table(), self.root, [("/pscratch/sd/j/josephrb/gen5d", "INCOMPLETE")])
        self.assertFalse(ok)

    def test_postfetch_meta_without_code_record(self):
        os.chmod(self.ref, 0o600)
        os.unlink(self.ref)
        write_npz(self.ref, {"hypothesis": {"path": "docs/x.json"}})
        os.chmod(self.ref, 0o444)
        with open(self.ref, "rb") as fh:
            self.files["f0b/runs/f4_x_half_s970000.npz"] = sha(fh.read())
        self.write_receipt("PASS")
        ok, rows = g.postfetch(self.fixture_table(), self.root, [])
        self.assertFalse(ok)
        self.assertIsNone(rows[0]["code_sha256"])

    def test_postfetch_uncredited_reference(self):
        os.chmod(self.ref, 0o600)
        ok, rows = g.postfetch(self.fixture_table(), self.root, [])
        self.assertFalse(ok)
        self.assertIn("not 0444", rows[0]["why"])

    def test_receipt_copy_and_load(self):
        gone = g.load_receipt(RECEIPT, g.RECEIPT_SHA)
        self.assertEqual(sorted({w for _, w in gone}), ["DELETED", "INCOMPLETE"])
        self.assertEqual(len(gone), 163)
        r = subprocess.run(["git", "-C", REPO, "cat-file", "-e", "1123db85e070c471f2c4968a6f728732b8f513d0"],
                           capture_output=True)
        if r.returncode == 0:
            raw = SHOW(REPO, "1123db85e070c471f2c4968a6f728732b8f513d0", "docs/orchestration/state/pscratch-listing-"
                       "20261212/delete-receipts/run-20261212T160424Z/delete/delete-receipt.tsv")
            with open(RECEIPT, "rb") as fh:
                self.assertEqual(fh.read(), raw)
        with self.assertRaisesRegex(g.Refused, "is not"):
            g.load_receipt(RECEIPT, "0" * 64)

    def test_real_table_reads_clear_of_deleted_roots(self):
        gone = g.load_receipt(RECEIPT, g.RECEIPT_SHA)
        with open(TABLE, encoding="utf-8") as fh:
            t = json.load(fh)
        noted = set()
        for m in t["members"]:
            for r in m["reads"]:
                if r["path"].startswith("/"):
                    v = g.path_verdict(r["path"], gone)
                    if r["kind"] == "indirect" and not r["opened"]:
                        if v != "clear":
                            noted.add((r["field"], r["path"], v))
                    else:
                        self.assertEqual(v, "clear", r["path"])
        # the one label under a deleted root: row 2's ratio JSON names its control's source in a removed deploy repo
        self.assertEqual(noted, {("control.s5n_ratio.path", "/pscratch/sd/j/josephrb/5d-stage0-20261023/repo/docs/"
                                  "orchestration/state/s5n/eavail-ratio-gibuu-over-genie.json",
                                  "deleted:/pscratch/sd/j/josephrb/5d-stage0-20261023/repo")})

    # ---- preflight, census, job
    def read_set(self):
        rows = [("/orig/" + rel, self.path(rel), s, str(os.path.getsize(self.path(rel))))
                for rel, s in self.files.items() if rel.split("/")[0] in ("inputs", "bank", "bank_detector")]
        return rows

    def member(self):
        return {"name": "f4_x_half_s970000", "class": "f0r4", "product": "f4_x_half_s970000.npz",
                "wrapper": "w.py",
                "argv": ["run", "--out", "{OUT}", "--producer-repo", "{PRODUCER}"],
                "reference": {"staged": self.ref, "sha256": self.files["f0b/runs/f4_x_half_s970000.npz"]},
                "reads": [{"path": self.path("inputs/of.npz"), "kind": "staged", "sha256": self.files["inputs/of.npz"]},
                          {"path": self.path("bank"), "kind": "staged-dir", "files": 2}]}

    def census(self):
        return g.preflight({"members": [self.member()]}, self.read_set(), self.root, self.verdict)

    def test_preflight_and_census(self):
        c = self.census()
        self.assertEqual(len(c["files"]), 5)
        self.assertEqual(g.census_check(c, self.member(), self.root), 4)

    def test_preflight_extra_name_in_bank(self):
        os.chmod(self.path("bank"), 0o700)
        with open(self.path("bank/extra.npy"), "wb") as fh:
            fh.write(b"x")
        with self.assertRaisesRegex(g.Refused, "other names"):
            self.census()

    def test_census_change_detected(self):
        c = self.census()
        os.utime(self.path("inputs/of.npz"), ns=(1, 1))
        with self.assertRaisesRegex(g.Refused, "changed since the census"):
            g.census_check(c, self.member(), self.root)

    def test_census_new_name_in_bank_detected(self):
        c = self.census()
        os.chmod(self.path("bank"), 0o700)
        with open(self.path("bank/extra.npy"), "wb") as fh:
            fh.write(b"x")
        with self.assertRaisesRegex(g.Refused, "lists other names"):
            g.census_check(c, self.member(), self.root)

    PC = "a" * 40

    def run_job(self, run, member=None, table_pc=PC, producer="/pw/producer-" + "a" * 40):
        m = member or self.member()
        with mock.patch.object(g, "check_member", lambda *a, **k: m):
            return g.job({"members": [m], "producer_commit": {"f0r4": table_pc}}, self.census(), m, "cpu", self.d,
                         self.d, producer, run=run)

    def test_job_needs_the_tables_producer(self):
        with self.assertRaisesRegex(g.Refused, "no producer commit"):
            self.run_job(self.fake_run(), table_pc=None)
        with self.assertRaisesRegex(g.Refused, "is not the table's"):
            self.run_job(self.fake_run(), producer="/pw/producer-" + "b" * 40)

    def fake_run(self, rc=0, rerun_rc=0, passed=True, n=1, schema="ensemble-rerun/1", touch=None):
        calls = []

        def run(cmd, cwd=None):
            calls.append(cmd)
            if "rerun-check" in cmd:
                out = cmd[cmd.index("--out") + 1]
                with open(out, "w") as fh:
                    json.dump({"schema": schema, "pass": passed, "n_checked": n}, fh)
                return mock.Mock(returncode=rerun_rc)
            if touch:
                touch()
            return mock.Mock(returncode=rc)
        run.calls = calls
        return run

    def test_job_pass(self):
        run = self.fake_run()
        res = self.run_job(run)
        self.assertEqual(res["rerun"], "PASS")
        self.assertEqual(run.calls[0][:8], g.SRUN)
        self.assertIn(os.path.join(self.d, "out-cpu-f4_x_half_s970000"), run.calls[0])
        self.assertIn("/pw/producer-" + "a" * 40, run.calls[0])
        rc = run.calls[1]
        self.assertEqual(rc[rc.index("--saved") + 1], os.path.dirname(self.ref))
        with open(rc[rc.index("--manifest") + 1]) as fh:
            self.assertEqual(fh.read(), f"f4_x_half_s970000.npz\t{self.files['f0b/runs/f4_x_half_s970000.npz']}\n")

    def test_job_fail_modes(self):
        for kw in ({"rc": 1}, {"rerun_rc": 1}, {"passed": False}, {"n": 0}, {"schema": "other/1"}):
            sub = tmpdir("f0gj-")
            self.d, keep = sub, self.d
            try:
                self.assertEqual(self.run_job(self.fake_run(**kw))["rerun"], "FAIL", kw)
            finally:
                self.d = keep
                shutil.rmtree(sub, ignore_errors=True)

    def test_job_out_must_be_fresh(self):
        os.mkdir(os.path.join(self.d, "out-cpu-f4_x_half_s970000"))
        with self.assertRaises(FileExistsError):
            self.run_job(self.fake_run())

    def test_job_input_changed_during_run_refused(self):
        def touch():
            os.utime(self.path("inputs/of.npz"), ns=(2, 2))
        with self.assertRaisesRegex(g.Refused, "changed since the census"):
            self.run_job(self.fake_run(touch=touch))

    def test_job_bad_pool(self):
        with mock.patch.object(g, "check_member", lambda *a, **k: None):
            with self.assertRaisesRegex(g.Refused, "pool"):
                g.job({}, {}, self.member(), "knl", self.d, self.d, "/p", run=self.fake_run())


class Producers(unittest.TestCase):
    """resolve_producers.py on row 1's committed reference metas (w_truth_meta.json, job 58891652)."""

    @classmethod
    def setUpClass(cls):
        import resolve_producers as rp
        cls.rp = rp
        with open(os.path.join(REPO, mk.THREADS_EVIDENCE), encoding="utf-8") as fh:
            d = json.load(fh)
        cls.lines = [json.dumps({"name": k, "class": "f0r1", "code_sha256": json.loads(v["meta"])["code_sha256"]})
                     for k, v in d.items()] + [json.dumps({"postfetch": "PASS"})]

    def test_row1_resolves_and_every_file_matches(self):
        recs = self.rp.class_records(self.lines)
        r = self.rp.resolve(REPO, "HEAD", recs["f0r1"])
        c = r["producer_commit"]
        names = SHOW(REPO, c, "").decode() if False else subprocess.run(
            ["git", "-C", REPO, "ls-tree", "-r", "--name-only", c], capture_output=True).stdout.decode().splitlines()
        for key, want in recs["f0r1"].items():
            hits = [n for n in names if n.rsplit("/", 1)[-1] == key]
            self.assertEqual(len(hits), 1, key)
            self.assertEqual(sha(SHOW(REPO, c, hits[0])), want, key)
        self.assertEqual(c, "700797e3623f85611975fe2e8981915ff22ddbf0")

    def test_refusals(self):
        bad_pf = self.lines[:-1] + [json.dumps({"postfetch": "FAIL"})]
        with self.assertRaisesRegex(self.rp.Refused, "not PASS"):
            self.rp.class_records(bad_pf)
        with self.assertRaisesRegex(self.rp.Refused, "no final verdict"):
            self.rp.class_records(self.lines[:-1])
        two = json.loads(self.lines[0])
        two["code_sha256"] = dict(two["code_sha256"], **{"s5n_pseudo.py": "0" * 64})
        with self.assertRaisesRegex(self.rp.Refused, "different code records"):
            self.rp.class_records([json.dumps(two)] + self.lines)
        with self.assertRaisesRegex(self.rp.Refused, "no first-parent commit"):
            self.rp.resolve(REPO, "HEAD", {"s5n_pseudo.py": "0" * 64})


if __name__ == "__main__":
    unittest.main(verbosity=1)
