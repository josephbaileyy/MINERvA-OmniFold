#!/usr/bin/env python3
"""Tests of verify_f0_class.py on the F0 consumer's fixture (test_class_verify_f0.F0Fixture): gated members in the
gate's out-gpu-<m> layout under a PW named eav139-f0-submit-<UTC>, a fake F0 package tree (gate receipt, fetch and
submit s.out, f0_preverdict.py, f0-members.json) the module's pins are pointed at, and the consumer run in process."""
from __future__ import annotations

import io
import json
import os
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "class-verifier-20261209"))
import test_class_verify_f0 as TF  # noqa: E402

f, v, sha = TF.f, TF.v, TF.sha
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("verify_f0_class", HERE / "verify_f0_class.py")
vf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vf)

PWN = "eav139-f0-submit-20261219T010203Z"
GATE_DIR = "preverdict-run-20261219"
GD_GOOD = ("preverdict-run-20261220-b", "preverdict-run-20261220-a", "preverdict-run-20261220-z", GATE_DIR)
GD_BAD = ("preverdict-run-20261220-bb", "preverdict-run-20261220-B", "preverdict-run-20261220b",
          "preverdict-run-20261220-", "preverdict-run-20261220--b", "preverdict-run-20261220-1",
          "preverdict-run-20261220-b/", "preverdict-run-20261220-b;x", "preverdict-run-20261220-b ",
          "preverdict-run-20261220-b\n", "preverdict-run-20261220-\u00e9", "xpreverdict-run-20261220-b")
# DIR-RULING-F0-GATEDIR-SUFFIX-1220: at most one -<a-z> suffix; -bb, -B, a bare suffix, trailing text refused
NPZ = "/pscratch/stage/inputs/of_inputs_5d.npz"


class Case(unittest.TestCase):
    FX = {}                                         # extra F0Fixture options for a subclass (a real-shaped code set)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.fx = TF.F0Fixture(self.d, n=3, extra=1, **self.FX)
        self.pw = self.d / PWN
        self.fx.root.rename(self.pw)
        self.fx.root = self.pw
        self.f0 = self.d / "f0"
        (self.f0 / "gates" / "tables").mkdir(parents=True)
        (self.f0 / "gates" / "f0_preverdict.py").write_text("# the gate (fixture)\n")
        self.code = sha((self.f0 / "gates" / "f0_preverdict.py").read_bytes())
        self.fx.fetch = self.put("fetch-run-x/fetch-x/s.out", b"== FETCH s.out (fixture)\n")
        self.fx.anchor = self.put("fetch-run-y/fetch-y/s.out", b"== ANCHOR FETCH s.out (fixture)\n")
        self.fx.submit = self.put("submit-run-x/submit-x/s.out", f"SUBMITTED mode=submit PW={self.pw} census=c\n".encode())
        self.npz_sha = self.input_sha()
        self.members = self.members_json()
        self.samecode = self.fx.code_map()             # C-SAMECODE's reference, each (writer, role)'s validation

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, rel, raw):
        p = self.f0 / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)
        return p

    def input_sha(self):
        lines = self.fx.inputs_table.read_text().splitlines()[2:]
        shas = {line.split("\t")[1] for line in lines}
        self.assertEqual(len(shas), 1)
        return shas.pop()

    def members_json(self, changes=None):
        out = []
        for r in self.fx.rows:
            m = r["member"][:-4]
            x = {"name": m, "product": r["member"], "reference": {"sha256": r["reference_sha256"]},
                 "row": self.fx.row_of[m],
                 "argv": ["python3", "writer.py", "--", "--npz", NPZ, "--expect-npz-sha256", self.npz_sha, "--out", "x"],
                 "reads": [{"kind": "staged", "path": NPZ, "sha256": self.npz_sha, "original": "o"},
                           {"kind": "indirect", "path": "/elsewhere/num.root", "field": "numerator.path"}]}
            x.update((changes or {}).get(m, {}))
            out.append(x)
        p = self.f0 / "gates" / "tables" / "f0-members.json"
        p.write_text(json.dumps({"members": out}, indent=1) + "\n")
        return p

    def gate(self, **kw):
        g = self.fx.gate(code=kw.pop("code", self.code), **kw)
        dst = self.f0 / "gates" / GATE_DIR / "out.txt"
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(g.read_bytes())
        return dst

    def run_vf(self, gate_sha=None, pw=None, gate_dir=GATE_DIR, out=None, members_sha=None, samecode_sha="pin"):
        gate = self.f0 / "gates" / GATE_DIR / "out.txt"
        if not gate.exists():
            gate = self.gate()
        out = out or self.d / "vout"
        argv = ["--pw", str(pw or self.pw), "--gate-dir", gate_dir,
                "--expect-gate-sha256", gate_sha or sha(gate.read_bytes()), "--out", str(out)]
        o, e = io.StringIO(), io.StringIO()
        with mock.patch.object(vf, "F0", self.f0), mock.patch.object(vf, "REPO", self.d), \
                mock.patch.object(vf, "GATE_CODE", self.f0 / "gates" / "f0_preverdict.py"), \
                mock.patch.object(vf, "F0_MEMBERS", self.members), \
                mock.patch.object(vf, "F0_MEMBERS_SHA", members_sha or sha(self.members.read_bytes())), \
                mock.patch.object(vf, "SAMECODE", self.samecode), \
                mock.patch.object(vf, "SAMECODE_SHA", sha(self.samecode.read_bytes()) if samecode_sha == "pin"
                                  else samecode_sha), \
                mock.patch.object(vf, "load", lambda path, name: f), \
                mock.patch.object(v, "ROSTER", self.fx.roster), \
                mock.patch.object(v, "ROSTER_SHA", sha(self.fx.roster.read_bytes())), \
                redirect_stdout(o), redirect_stderr(e):
            rc = vf.main(argv)
        return rc, o.getvalue(), e.getvalue(), out

    def refused(self, needle, **kw):
        rc, o, e, out = self.run_vf(**kw)
        self.assertEqual(rc, 2, o + e)
        self.assertIn(needle, e)
        return out


class Pass(Case):
    def test_a_gated_pw_passes_scoped(self):
        rc, o, e, out = self.run_vf()
        self.assertEqual(rc, 0, o + e)
        rec = json.loads((out / "f0-class.json").read_text())
        self.assertEqual(rec["schema"], "ensemble-f0-class/1")
        self.assertEqual(rec["verdict"], "SCOPED_PASS")
        self.assertEqual(rec["claim"], "rows 1 (3 of 4)")
        self.assertEqual(rec["pw"], PWN)
        self.assertEqual(rec["n_members"], 3)
        self.assertEqual(rec["gate"]["code_sha256"], self.code)
        self.assertEqual(rec["gate"]["fetch"], "f0/fetch-run-x/fetch-x/s.out")
        self.assertEqual(rec["gate"]["anchor"], "f0/fetch-run-y/fetch-y/s.out")
        self.assertEqual(rec["gate"]["submit"], "f0/submit-run-x/submit-x/s.out")
        self.assertEqual(vf.WRITTEN, {"path": str(out / "f0-class.json"),
                                      "sha256": sha((out / "f0-class.json").read_bytes())})
        for name, key in (("class-manifest.tsv", "manifest_sha256"), ("class-inputs.tsv", "inputs_sha256"),
                          ("class-verify.json", "report_sha256")):
            self.assertEqual(rec[key], sha((out / name).read_bytes()))
        self.assertIn("verdict=SCOPED_PASS rows 1 (3 of 4)", o)
        self.assertEqual(rec["samecode_sha256"], sha(self.samecode.read_bytes()))
        self.assertIsNone(rec["code_error"])
        argv = json.loads((out / "class-verify.json").read_text())
        self.assertTrue(argv["code_uniform"])

    def test_the_manifest_is_built_from_the_pw(self):
        rc, o, e, out = self.run_vf()
        self.assertEqual(rc, 0, o + e)
        rows = v.manifest_rows((out / "class-manifest.tsv").read_bytes(), "B")
        self.assertEqual(sorted(rows), ["f0m0.npz", "f0m1.npz", "f0m2.npz"])
        for m, r in rows.items():
            self.assertEqual(r["attempt"], f"out-gpu-{m[:-4]}")
            self.assertEqual(r["product"], f"out-gpu-{m[:-4]}/{m}")
            self.assertTrue(r["side"].startswith(f"out-gpu-{m[:-4]}/ensemble-union/"))
            self.assertEqual(r["rerun_sha256"], sha((self.pw / f"rerun-gpu-{m[:-4]}.json").read_bytes()))
        table = v.inputs_rows((out / "class-inputs.tsv").read_bytes(), rows)
        self.assertEqual({t["input_npz_sha256"] for t in table.values()}, {self.npz_sha})
        self.assertEqual({t["rerun"] for t in table.values()}, {f"rerun-gpu-f0m{i}.json" for i in range(3)})

    def test_no_verdict_word_is_a_bare_pass(self):
        rc, o, e, out = self.run_vf()
        self.assertEqual(rc, 0, o + e)
        bare = re.compile(r"(?<![A-Za-z0-9_-])PASS(?![A-Za-z0-9_-])")
        self.assertIsNone(re.search(r"\bPASS\b", json.loads((out / "f0-class.json").read_text())["verdict"]))
        for line in o.splitlines():
            self.assertNotRegex(line, bare)


class Incomplete(Case):
    def test_a_product_moved_after_the_gate_is_incomplete(self):
        self.gate()
        r = self.fx.rows[1]
        p = self.pw / r["product"]
        p.write_bytes(p.read_bytes() + b"\0")
        rc, o, e, out = self.run_vf()
        self.assertEqual(rc, 3, o + e)
        rec = json.loads((out / "f0-class.json").read_text())
        self.assertEqual(rec["verdict"], "SCOPED_INCOMPLETE")
        self.assertFalse(rec["C-GATE"]["pass"])


class SameCode(Case):
    """the consumer's --expect-code-sha256 is the pinned per-(writer, role) map (DIR-RULING-F0-SAMECODE-REF-1220 (i))"""

    def test_no_pinned_map_refuses_before_writing(self):
        out = self.refused("no pinned per-(writer, role) validation code map (SAMECODE_SHA is None)", samecode_sha=None)
        self.assertFalse(os.path.lexists(out))

    def test_the_map_at_another_sha_refuses(self):
        self.refused("samecode-validation.json is", samecode_sha="0" * 64)

    def test_a_map_repeating_a_key_refuses(self):
        self.samecode.write_text('{"pvl_unfold": {"a.py": "%s"}, "pvl_unfold": {"a.py": "%s"}}\n' % ("0" * 64, "1" * 64))
        self.refused("samecode-validation.json repeats a key")

    def test_a_writer_off_its_validation_is_incomplete_and_says_why(self):
        self.samecode = self.fx.code_map({"pvl_unfold": {"ensemble_common.py": "9" * 64}})
        rc, o, e, out = self.run_vf()
        self.assertEqual(rc, 3, o + e)
        rec = json.loads((out / "f0-class.json").read_text())
        self.assertEqual(rec["verdict"], "SCOPED_INCOMPLETE")
        self.assertIn("is not that (writer, role)'s validation's", rec["code_error"])
        self.assertTrue(rec["C-GATE"]["pass"])

    def test_the_committed_pin_is_none_until_the_revalidation(self):
        """DIR-RULING-F0-SAMECODE-REF-1220: the map comes from the re-validation's PASS records; none is typed"""
        self.assertIsNone(vf.SAMECODE_SHA)
        self.assertFalse(vf.SAMECODE.exists())


class SameCodeEnsCapture(Case):
    """DIR-RULING-2452-ENSCAPTURE-TEST-1220 through the tool: the members record ens_capture.py at F0's 5bd80211; the
    pinned SAMECODE map at the final pilot's fde4651f is INCOMPLETE (exit 3), at 5bd80211 the scoped PASS"""
    FX = {"base": TF.REAL_SHAPE}

    def test_the_pinned_map_at_fde4651f_is_incomplete_naming_ens_capture(self):
        self.samecode = self.fx.code_map({"pvl_unfold": {"ens_capture.py": TF.ENS_CAPTURE_PILOT}})
        rc, o, e, out = self.run_vf()
        self.assertEqual(rc, 3, o + e)
        rec = json.loads((out / "f0-class.json").read_text())
        self.assertEqual(rec["verdict"], "SCOPED_INCOMPLETE")
        self.assertIn("is not that (writer, role)'s validation's", rec["code_error"])
        self.assertIn("ens_capture.py", rec["code_error"])
        self.assertTrue(rec["C-GATE"]["pass"])

    def test_control_the_pinned_map_at_5bd80211_passes(self):
        self.assertEqual(self.fx.writer_code["pvl_unfold"]["ens_capture.py"], TF.ENS_CAPTURE_F0)
        rc, o, e, out = self.run_vf()
        self.assertEqual(rc, 0, o + e)
        rec = json.loads((out / "f0-class.json").read_text())
        self.assertEqual(rec["verdict"], "SCOPED_PASS")
        self.assertIsNone(rec.get("code_error"))


class Refusals(Case):
    def test_another_pw_name(self):
        self.gate()
        other = self.d / "eav139-f0-smoke-20261219T010203Z"
        self.pw.rename(other)
        self.refused("is not an F0 production PW", pw=other)

    def test_a_debug_pw(self):
        (self.pw / "ENS-DEBUG-PW.json").write_text("{}\n")
        self.refused("is not an F0 production PW")

    def test_the_pw_given_as_a_symlink(self):
        link = self.d / "link"
        link.symlink_to(self.pw)
        self.refused("is a symlink", pw=link)

    def test_a_bad_gate_dir_or_sha(self):
        self.refused("--gate-dir is not", gate_dir="preverdict-run-2026121")
        self.refused("--gate-dir is not", gate_sha="A" * 64)

    def test_the_gate_dir_names(self):
        """D01 of DIR-RULING-F0-GATEDIR-SUFFIX-1220: GATE_DIR_RE has no ^/$ because run() applies it only by
        fullmatch. On every name, fullmatch here == the guard's F0_GATE_DIR_RE == bash `=~` with each verify
        script's own regex (read from the scripts, which must carry one and the same); a suffixed gate passes."""
        import subprocess
        va = HERE.parent / "verify-arrays-20261211"
        pats = {re.search(r'\[\[ "?\$GD"? =~ (\S+) \]\]', (va / s).read_text())[1]
                for s in ("connect_verify.sh", "login_verify.sh", "sbatch_verify.sh")}
        self.assertEqual(pats, {"^preverdict-run-[0-9]{8}(-[a-z])?$"})
        guard = re.search(r'^F0_GATE_DIR_RE = re\.compile\(r"([^"]+)"\)', (va / "verify_guard.py").read_text(), re.M)[1]
        self.assertEqual(guard, vf.GATE_DIR_RE.pattern)
        self.assertNotIn("GATE_DIR_RE.match(", (HERE / "verify_f0_class.py").read_text())
        self.assertNotIn("GATE_DIR_RE.search(", (HERE / "verify_f0_class.py").read_text())
        (pat,) = pats
        for gd in GD_GOOD + GD_BAD:
            with self.subTest(name=gd):
                sh = subprocess.run(["bash", "-c", f'[[ $1 =~ {pat} ]]', "_", gd]).returncode == 0
                self.assertEqual(sh, gd in GD_GOOD)
                self.assertEqual(bool(vf.GATE_DIR_RE.fullmatch(gd)), sh)
        for gd in GD_BAD:
            with self.subTest(bad=gd):
                self.refused("--gate-dir is not", gate_dir=gd)
        src = self.gate()
        dst = self.f0 / "gates" / "preverdict-run-20261220-b" / "out.txt"
        dst.parent.mkdir(parents=True)
        dst.write_bytes(src.read_bytes())
        rc, o, e, out = self.run_vf(gate_dir="preverdict-run-20261220-b")
        self.assertEqual(rc, 0, o + e)
        self.assertEqual(json.loads((out / "f0-class.json").read_text())["verdict"], "SCOPED_PASS")

    def test_the_receipt_at_another_sha(self):
        self.refused("not the GO's", gate_sha="0" * 64)

    def test_an_existing_out(self):
        (self.d / "vout").mkdir()
        self.refused("exists")

    def test_a_receipt_s_fetch_that_is_not_one_committed_s_out(self):
        self.gate(fetch="1" * 64)
        self.refused("fetch=" + "1" * 64 + " is 0 committed")
        self.put("fetch-run-z/fetch-z/s.out", self.fx.fetch.read_bytes())
        self.gate()
        self.refused("is 2 committed")

    def test_the_submit_receipt_must_name_this_pw(self):
        self.fx.submit.write_bytes(b"SUBMITTED mode=submit PW=/pscratch/elsewhere census=c\n")
        self.refused("does not name PW=")

    def test_f0_members_at_another_sha(self):
        self.refused("f0-members.json is", members_sha="2" * 64)

    def test_a_gate_member_outside_f0_members(self):
        self.members = self.members_json()
        doc = json.loads(self.members.read_text())
        doc["members"] = doc["members"][1:]
        self.members.write_text(json.dumps(doc))
        self.refused("not in f0-members.json")

    def test_the_input_npz_rule(self):
        cases = {
            "no --": {"argv": ["python3", "w.py", "--npz", NPZ]},
            "two --npz": {"argv": ["p", "--", "--npz", NPZ, "--npz", NPZ, "--expect-npz-sha256", "a" * 64]},
            "no value": {"argv": ["p", "--", "--expect-npz-sha256", "a" * 64, "--npz"]},
            "not staged": {"reads": [{"kind": "indirect", "path": NPZ, "sha256": None}]},
            "another digest": {"reads": [{"kind": "staged", "path": NPZ, "sha256": "b" * 64}]},
            "two reads": {"reads": [{"kind": "staged", "path": NPZ, "sha256": None}] * 2},
        }
        for what, change in cases.items():
            with self.subTest(what):
                if "reads" in change and change["reads"][0]["sha256"] is None:
                    change = {"reads": [dict(r, sha256=self.npz_sha) for r in change["reads"]]}
                self.members = self.members_json({"f0m1": change})
                rc, o, e, out = self.run_vf()
                self.assertEqual(rc, 2, what + o + e)
                self.assertIn("f0m1", e)

    def test_an_out_dir_that_is_not_the_five_files(self):
        r = self.fx.rows[0]
        d = self.pw / r["attempt"]
        (d / "extra.txt").write_text("x")
        self.refused("not exactly")
        (d / "extra.txt").unlink()
        (d / "ensemble-union" / "extra.json").write_text("x")
        self.refused("not exactly")

    def test_a_symlink_in_an_out_dir(self):
        r = self.fx.rows[0]
        d = self.pw / r["attempt"]
        side = self.pw / r["side"]
        target = self.d / "side-elsewhere.npz"
        side.rename(target)
        side.symlink_to(target)
        self.refused("neither a regular file nor a directory")

    def test_a_missing_rerun_result(self):
        self.gate()
        (self.pw / "rerun-gpu-f0m2.json").unlink()
        self.refused("rerun-gpu-f0m2.json")

    def test_a_gate_verdict_fail_is_refused_by_the_consumer(self):
        self.gate(verdict="FAIL")
        self.refused("the F0 consumer refused the receipt: the gate receipt")
        self.assertFalse((self.d / "vout").exists())


if __name__ == "__main__":
    unittest.main()
