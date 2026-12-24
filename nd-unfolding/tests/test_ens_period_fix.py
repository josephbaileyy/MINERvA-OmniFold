"""ens_period_fix: ens_data_fix at its pinned bytes with ONE lookup replaced, for the run periods' KI-113 rerun
(DIR-RULING PERIODFIX-WRAPPER-1222). RealRecord runs the two code checks (swaps 4 and 6) on the reference's REAL
recorded meta, from cov2d's committed staging receipt, against the fixed producer's real files."""
from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

_ND = Path(__file__).resolve().parent.parent
for _p in (_ND / "ensemble" / "periodfix", _ND / "ensemble" / "fixval", _ND / "ensemble"):
    sys.path.insert(0, str(_p))
import ens_data_fix as edf  # noqa: E402
import ens_period_fix as epf  # noqa: E402
import ensemble_data as ed  # noqa: E402

fv, Refused = edf.fv, edf.fv.ec.Refused
REPO = _ND.parent
ENS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
STAGE_OUT = f"{ENS}/p139fix-stage-20261222/receipts/stage-20261222T060818Z/s.out.txt"
STAGE_COMMIT = "96c7481561bb9635248dfeb410afa862f9822e66"
FIX_FILES = f"{ENS}/arrays-a-20261210/fix-files-ki113.json"
PRODUCER = "a4fde1d9cae498d39161dd0478de95258db36c69"            # seeds135's validated fixed producer
REF_SHA = "dc2e887f5dc2bf58162c93db26d7e9b92f6d53e596dde6eb365d64969eb23ba3"
H = lambda b: hashlib.sha256(b).hexdigest()      # noqa: E731


def show(rev, path) -> bytes:
    return subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:{path}"], capture_output=True, check=True).stdout


def argv_doc(tag="5b_PC", pairs="3001:-"):
    return ["--npz", "/x/in.npz", "--bkg", "/x/b.npz", "--expect-npz-sha256", "1" * 64, "--expect-bkg-sha256", "2" * 64,
            "--construction", "data", f"--pairs={pairs}", "--tag", tag, "--out", "/o"]


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        real = tempfile.mkdtemp

        def mkdtemp(suffix=None, prefix=None, dir=None):
            """The real one; the lookup's private copies (edf-ref-*) are removed after the test."""
            d = real(suffix, prefix, dir)
            if prefix == "edf-ref-":
                self.addCleanup(shutil.rmtree, d, ignore_errors=True)
            return d
        p = mock.patch.object(tempfile, "mkdtemp", mkdtemp)
        p.start()
        self.addCleanup(p.stop)

    def argv_file(self, **kw):
        p = self.root / "argv.json"
        p.write_text(json.dumps(argv_doc(**kw)))
        return p

    def swapper(self, kind, fix=None, **kw):
        a = {"argv_json": self.argv_file(**{k: kw.pop(k) for k in ("tag", "pairs") if k in kw}),
             "reference": Path(epf.STAGED) if kind == fv.MODE else None,
             "definition": "135" if kind == fv.MODE else "139", **kw}
        return epf.PeriodSwapper(kind, fix or {"files": {}}, types.SimpleNamespace(**a))


class Pins(Base):
    def test_the_route_runs_the_pinned_ens_data_fix(self):
        self.assertEqual(H((_ND / "ensemble/fixval/ens_data_fix.py").read_bytes()), epf.EDF_SHA256)
        epf.check_edf()
        with mock.patch.object(epf, "EDF_SHA256", "0" * 64), self.assertRaisesRegex(Refused, "not fixval/ens_data_fix"):
            epf.check_edf()
        for name in ("committed_reference", "Swapper"):
            with self.subTest(name), mock.patch.object(edf, name, object()), \
                    self.assertRaisesRegex(Refused, "already replaced"):
                epf.check_edf()
        with mock.patch.object(edf, "__file__", str(self.copy_of_edf())), self.assertRaisesRegex(Refused, "not fixval/"):
            epf.check_edf()

    def copy_of_edf(self):
        p = self.root / "ens_data_fix.py"
        p.write_bytes(Path(edf.__file__).read_bytes())
        return p

    def test_fixval_holds_no_new_module_and_its_digests_have_no_period_key(self):
        """setA139's and seeds139's validations bind fixval/'s digests: this route lives outside it."""
        self.assertEqual(set(fv.fixval_code_digests()), {"ens_data_fix.py", "ens_identity.py", "ens_ll5d_cbind.py",
                                                         "ens_ll5d_fix.py", "fixval_core.py"})

    def test_the_wrapper_digests_gain_exactly_this_file(self):
        plain = edf.Swapper("reference-free", {"files": {}}, types.SimpleNamespace(argv_json=None)).wrapper_code_digests()
        mine = self.swapper("reference-free").wrapper_code_digests()
        self.assertEqual(mine, {**plain, "periodfix/ens_period_fix.py": H(Path(epf.__file__).read_bytes())})
        self.assertNotIn(epf.KEY, plain)

    def test_the_subclass_changes_only_two_methods(self):
        """Condition 1 as amended: everything else in Swapper is ens_data_fix's own."""
        own = {k for k in vars(epf.PeriodSwapper) if k not in ("__module__", "__doc__", "__firstlineno__",
                                                                "__static_attributes__")}
        self.assertEqual((epf.PeriodSwapper.__bases__, own), ((epf._SWAPPER,), {"__init__", "wrapper_code_digests"}))


class Members(Base):
    def test_the_30_are_the_release_s_bootstrap_period_products(self):
        rows = list(csv.DictReader(io.StringIO(Path(fv.cap.RELEASE).read_text()), delimiter="\t"))
        want = {r["file_name"][:-4] for r in rows if r["ensemble"] == "C_PL,5D"
                and r["content"] == fv.cap.RELEASE_CONTENT and "_b-_" not in r["file_name"]}
        self.assertEqual((len(want), set(epf.MEMBERS)), (30, want))

    def test_every_member_is_accepted_reference_free(self):
        for name in sorted(epf.MEMBERS):
            tag, b = name[:5], name.split("_b")[1].split("_")[0]
            self.swapper("reference-free", tag=tag, pairs=f"{b}:-")

    def test_another_class_or_product_refuses(self):
        for kw in (dict(tag="data", pairs="3001:-"), dict(tag="data", pairs="3:103"), dict(pairs="-:-"),
                   dict(tag="5b_ALL", pairs="-:-"), dict(pairs="3011:-"), dict(pairs="3000:-"), dict(pairs="3001:7"),
                   dict(tag="5b_PA", pairs="3001:-"), dict(pairs="3001:-,3002:-"), dict(tag="S1seed45", pairs="1:101")):
            for kind in (fv.MODE, "reference-free"):
                with self.subTest(kind=kind, **kw), self.assertRaisesRegex(Refused, "30 bootstrap products"):
                    self.swapper(kind, **kw)

    def test_the_fix_validation_is_the_one_staged_member_at_135(self):
        self.swapper(fv.MODE)
        for kw in (dict(pairs="3002:-"), dict(reference=Path("/elsewhere/" + epf.REFERENCE)), dict(definition="139")):
            with self.subTest(**kw), self.assertRaisesRegex(Refused, "the fix validation is"):
                self.swapper(fv.MODE, **kw)

    def test_a_reference_free_member_is_def_139(self):
        with self.assertRaisesRegex(Refused, "runs at DEF 139"):
            self.swapper("reference-free", definition="135")

    def test_no_argv_refuses(self):
        with self.assertRaisesRegex(Refused, "names no --argv-json"):
            epf.PeriodSwapper("reference-free", {"files": {}}, types.SimpleNamespace(argv_json=None, definition="139"))


class Reference(Base):
    """staged_reference: the release manifest's own digest and tape location, and the staged bytes read once."""

    def staged(self, raw=b"the reference's bytes"):
        d = self.root / "stage"
        d.mkdir(exist_ok=True)
        p = d / epf.REFERENCE
        p.write_bytes(raw)
        return p, H(raw)

    def call(self, path, sha, row=None, **val):
        with mock.patch.object(epf, "STAGED", str(path)), mock.patch.object(epf, "release_row", lambda: row or sha):
            return epf.staged_reference({"reference": str(path), "reference_sha256": sha, **val})

    def test_the_release_row(self):
        self.assertEqual(epf.release_row(), REF_SHA)

    def test_a_release_without_exactly_that_tape_row_refuses(self):
        raw = Path(fv.cap.RELEASE).read_text()
        row = next(ln for ln in raw.splitlines(keepends=True) if f"\t{epf.REFERENCE}\t" in ln)
        loc = next(f for f in row.split("\t") if f.startswith("hpss:"))
        for why, text in {"absent": raw.replace(row, ""), "twice": raw + row,
                          "another class": raw.replace(row, row.replace("C_PL,5D\t", "C_seed\t", 1)),
                          "in git": raw.replace(row, row.replace(loc, "repo:x/" + epf.REFERENCE)),
                          "another tape file": raw.replace(row, row.replace(loc, "hpss:/t.tar#/x/other.npz"))}.items():
            self.assertNotEqual(text, raw)
            rel = self.root / "release.tsv"
            rel.write_text(text)
            with self.subTest(why), mock.patch.object(fv.cap, "RELEASE", rel), \
                    mock.patch.object(fv.cap, "RELEASE_SHA", H(rel.read_bytes())), \
                    self.assertRaisesRegex(Refused, "not one C_PL,5D product on tape"):
                epf.release_row()

    def test_the_staged_bytes_become_a_private_copy_read_once(self):
        path, sha = self.staged()
        reads, real = [], os.open

        def counting(p, *a, **k):
            reads.append(str(p))
            return real(p, *a, **k)
        with mock.patch.object(epf.os, "open", counting):
            copy = self.call(path, sha)
        path.write_bytes(b"rewritten after the hash")
        self.assertEqual((copy.name, H(copy.read_bytes()), reads.count(str(path))), (epf.REFERENCE, sha, 1))
        self.assertFalse(copy.resolve().is_relative_to(self.root))

    def test_refusals(self):
        path, sha = self.staged()
        with self.assertRaisesRegex(Refused, "the validation's reference '/x/"):
            self.call(path, sha, reference="/x/" + epf.REFERENCE)
        with self.assertRaisesRegex(Refused, "reference_sha256 is not the release's"):
            self.call(path, sha, reference_sha256="0" * 64)
        with self.assertRaisesRegex(Refused, "reference_sha256 is not the release's"):
            self.call(path, sha, row="0" * 64)
        path.write_bytes(b"other bytes")
        with self.assertRaisesRegex(Refused, "stage/.* is not the release's"):
            self.call(path, sha)
        path.unlink()
        with self.assertRaisesRegex(Refused, "No such file"):
            self.call(path, sha)

    def test_a_symlink_or_a_non_file_refuses(self):
        path, sha = self.staged()
        real = self.root / "real.npz"
        path.rename(real)
        path.symlink_to(real)
        with self.assertRaisesRegex(Refused, "stage/"):
            self.call(path, sha)
        path.unlink()
        path.mkdir()
        with self.assertRaisesRegex(Refused, "not a regular file"):
            self.call(path, sha)
        path.rmdir()
        real.rename(path)
        link = self.root / "link"
        link.symlink_to(path.parent)
        with self.assertRaisesRegex(Refused, "not a directory"):
            self.call(link / epf.REFERENCE, sha)


@unittest.skipUnless(hasattr(os, "O_NOATIME"), "no os.O_NOATIME on this platform")
class Guarded(Base):
    """staged_reference as a periods139r member calls it: after ensemble_data.main has installed its REAL read guard and
    cov2d fence, with the member's own roots. /pscratch is a folder here: every path of the member is moved under it."""

    PW, VPW = "/pscratch/sd/j/josephrb/ensemble-arraysa-periods139r-T", "/pscratch/sd/j/josephrb/ensemble-arraysa-periodsfix-T"

    def here(self, path) -> Path:
        return self.root / str(path).lstrip("/")

    def roots(self, m):
        """ensemble_data.main's own allowed_roots for this member: --out-root, the wrapper's and the producer's checkout,
        each --input-root, the kinematics table's folder and the validation's (periods139r changes only the last)."""
        opts = [b for a, b in zip(m["cmd"], m["cmd"][1:]) if a == "--input-root"]
        self.assertTrue(opts)
        out, prod, w = f"{self.PW}/main/task-0", f"{self.PW}/deploy/producer-{PRODUCER}", f"{self.PW}/deploy/wrapper"
        rest = [*opts, f"{self.PW}/first/table", f"{self.VPW}/main/task-0/{epf.REFERENCE[:-4]}"]
        for p in (out, prod, w, *rest):
            self.here(p).mkdir(parents=True, exist_ok=True)
        with mock.patch.object(ed, "REPO", self.here(w)), mock.patch.object(ed.evw.ess, "PROTECTED", (str(self.here("/pscratch")),)):
            return ed.allowed_roots(self.here(out), self.here(prod), [self.here(p) for p in rest], self.fenced)

    @contextlib.contextmanager
    def guarded(self, m):
        ess, saved = ed.evw.ess, ed.evw.ess._GUARD.copy()
        self.fenced = tuple(self.here(p) for p in json.loads(Path(ed.FENCE).read_text())["cov2d_protected_paths"])
        roots = self.roots(m)
        try:
            ess.install_guard((str(self.here("/pscratch")),), [str(real) for _, real in roots], os.O_NOATIME)
            ed.install_fence(self.fenced)
            yield
        finally:
            ess._GUARD.clear()
            ess._GUARD.update(saved)
            ed._FENCE.update(active=False, fenced=())

    def setUp(self):
        super().setUp()
        table = json.loads((REPO / ENS / "arrays-a-20261210/tables/arrays-a-periods139.json").read_text())
        self.members = [m for m in table["members"] if m["name"] in epf.MEMBERS]
        self.assertEqual(len(self.members), 30)
        self.staged = self.here(epf.STAGED)
        self.staged.parent.mkdir(parents=True)
        self.staged.write_bytes(b"the reference's bytes")
        self.sha = H(b"the reference's bytes")
        for name, value in (("STAGED", str(self.staged)), ("release_row", lambda: self.sha)):
            p = mock.patch.object(epf, name, value)
            p.start()
            self.addCleanup(p.stop)

    def lookup(self):
        return epf.staged_reference({"reference": str(self.staged), "reference_sha256": self.sha})

    def test_every_replica_reads_the_reference_under_the_guard(self):
        for m in self.members:
            with self.subTest(m["name"]), self.guarded(m):
                self.assertEqual(H(self.lookup().read_bytes()), self.sha)

    def test_without_the_flag_the_guard_refuses(self):
        real = os.open
        with self.guarded(self.members[0]):
            with self.assertRaisesRegex(PermissionError, "a plain read of"):
                self.staged.read_bytes()                                  # the stage is not one of the member's roots
            with mock.patch.object(epf.os, "open", lambda p, f, *a, **k: real(p, f & ~os.O_NOATIME, *a, **k)), \
                    self.assertRaisesRegex(Refused, "a plain read of"):
                self.lookup()

    def test_the_fence_still_refuses_a_cov2d_path(self):
        with self.guarded(self.members[0]):
            ed.install_fence((self.staged.parent,))
            with self.assertRaisesRegex(Refused, "cov2d protected path"):
                self.lookup()

    def test_a_platform_without_the_flag_refuses(self):
        with mock.patch.object(epf, "NOATIME", None), self.assertRaisesRegex(Refused, "no os.O_NOATIME here"):
            self.lookup()


class RealRecord(Base):
    """Condition 5: the reference's real meta and the fixed producer's real files, through swaps 4 and 6."""

    @classmethod
    def setUpClass(cls):
        out = show(STAGE_COMMIT, STAGE_OUT).decode()
        metas = [ln[5:] for ln in out.splitlines() if ln.startswith("META\t")]
        assert len(metas) == 1
        cls.meta = json.loads(metas[0])
        fix_raw = (REPO / FIX_FILES).read_bytes()
        cls.fix = {**json.loads(fix_raw), "path": FIX_FILES, "sha256": H(fix_raw)}
        cls.fix.pop("schema")
        cls.py = {k: v for k, v in cls.meta["code_sha256"].items() if k.endswith(".py")}
        cls.src = {}
        for name in {*cls.py, *cls.fix["files"], "s5p_stage1_inspect.py"}:
            d = "2d-unfolding" if name == "unfold_2d_omnifold_unbinned.py" else "nd-unfolding"
            cls.src[f"{d}/{name}"] = show(PRODUCER, f"{d}/{name}")

    def setUp(self):
        super().setUp()
        self.deploy = self.root / "deploy"
        self.deploy.mkdir()
        subprocess.run(["git", "init", "-q", str(self.deploy)], check=True)
        for path, raw in self.src.items():
            (self.deploy / path).parent.mkdir(exist_ok=True)
            (self.deploy / path).write_bytes(raw)
        subprocess.run(["git", "-C", str(self.deploy), "add", "."], check=True)
        # the stored reference's own bytes are on scratch only: a stand-in npz that carries its real meta
        self.ref = self.root / "stage" / epf.REFERENCE
        self.ref.parent.mkdir()
        np.savez(self.ref, xsec_flat=np.zeros(3), meta=np.array(json.dumps(self.meta)))
        for name, value in (("STAGED", str(self.ref)), ("release_row", lambda: H(self.ref.read_bytes()))):
            p = mock.patch.object(epf, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.mprime = {k: self.fix["files"].get(k, v) for k, v in self.py.items()}

    def pins(self):
        sw = self.swapper(fv.MODE, self.fix, reference=self.ref, producer_repo=self.deploy)
        return sw, sw.code_pins(self.meta, self.deploy, "s5p_numerics")

    def test_the_validation_pins_the_fixed_code_set(self):
        _, pins = self.pins()
        got = {p.name: d for p, d in pins.items() if p.name != "s5p_stage1_inspect.py"}
        self.assertEqual(got, self.mprime)
        self.assertEqual({k for k in self.py if self.mprime[k] != self.py[k]},
                         {"s5c_pseudo.py", "s5c_unfold.py", "s5n_pseudo.py"} & set(self.py))
        ed.verify_pins(pins)

    def val(self):
        sw, pins = self.pins()
        return {"verdict": "PASS", "mode": "reproduction", "definition": "135", "writer": "s5p_numerics",
                "wrapper_code_sha256": sw.wrapper_code_digests(), "reference": str(self.ref),
                "reference_sha256": H(self.ref.read_bytes()), "task_argv_sha256": sw.argv_sha256,
                "reference_code_sha256": self.meta["code_sha256"], "code": {str(p): d for p, d in pins.items()},
                "controls": {"C-BIND": {"pass": True, "kind": fv.MODE,
                                        "fix": {k: self.fix[k] for k in ("path", "sha256", "pr", "head", "files")},
                                        "completeness_check": {"argv_sha256": sw.argv_sha256}}}}

    def cite(self, val, lookup=None):
        sw = self.swapper("reference-free", self.fix, producer_repo=self.deploy, tag="5b_PA", pairs="1004:-")
        with mock.patch.object(ed, "wrapper_code_digests", sw.wrapper_code_digests), \
                mock.patch.object(edf, "committed_reference", lookup or epf.staged_reference):
            return sw.validation_code(val, "s5p_numerics")

    def test_a_replica_accepts_the_validation(self):
        self.assertEqual(self.cite(self.val()), self.mprime)

    def test_the_frozen_lookup_refuses_the_same_validation(self):
        """Why this route exists: ens_data_fix's own lookup on the same record."""
        val = {**self.val(), "reference_sha256": REF_SHA}
        with self.assertRaisesRegex(Refused, "is not the release's committed bytes"):
            self.cite(val, lookup=epf._LOOKUP)

    def test_a_validation_that_did_not_run_through_this_route_refuses(self):
        val = self.val()
        val["wrapper_code_sha256"].pop(epf.KEY)
        with self.assertRaisesRegex(ed.Stop, "wrapper sha256"):
            self.cite(val)

    def test_the_unfixed_code_set_refuses(self):
        val = self.val()
        val["code"] = {k: self.py.get(Path(k).name, d) for k, d in val["code"].items()}
        with self.assertRaisesRegex(Refused, "is not the M' set"):
            self.cite(val)


class Main(Base):
    def argv(self, kind, **kw):
        fp = self.root / "fix.json"
        fp.write_text(json.dumps({"schema": fv.SCHEMA_FIX_FILES, "pr": 1, "head": "c" * 40,
                                  "files": {"s5c_unfold.py": "1" * 64}}))
        rest = ["--writer", "s5p_numerics", "--argv-json", str(self.argv_file(**kw)), "--table", str(self.root / "t.npz"),
                "--out", str(Path(tempfile.mkdtemp(dir=self.root)) / "out"), "--out-root", str(self.root)]
        if kind == "--fix-validation":
            rest += ["--reference", epf.STAGED, "--expect-reference-sha256", REF_SHA]
        else:
            rest += ["--reference-free", "--definition", "139", "--input-manifest", str(self.root / "m.json"),
                     "--expect-input-manifest-sha256", "c" * 64, "--validation", str(self.root / "v.done"),
                     "--expect-validation-sha256", "d" * 64, "--roster", str(self.root / "ro.tsv"),
                     "--expect-roster-sha256", "b" * 64, "--producer-repo", str(self.root)]
        return [kind, "--fix-files", str(fp), "--expect-fix-files-sha256", H(fp.read_bytes()), "--", *rest]

    def run_main(self, argv, boom=False):
        seen = []

        def fake(rest):
            seen.append((edf.committed_reference, sorted(k for k in ed.wrapper_code_digests() if "/" in k)))
            if boom:
                raise RuntimeError("the runner died")
            out = Path(rest[rest.index("--out") + 1])
            out.mkdir()
            task = H(Path(rest[rest.index("--argv-json") + 1]).read_bytes())
            (out / "run.json").write_text(json.dumps({"task_argv_sha256": task}))
            return 0
        with mock.patch.object(edf, "run_frozen", fake), contextlib.redirect_stdout(io.StringIO()) as buf:
            try:
                rc = epf.main(argv)
            finally:
                self.assertIs(edf.committed_reference, epf._LOOKUP)
                self.assertIs(edf.Swapper, epf._SWAPPER)
        return rc, seen, buf.getvalue()

    def test_both_modes_run_with_the_lookup_and_digest_then_restore(self):
        for kind, kw in (("--fix-validation", {}), ("--reference-free", dict(tag="5b_PB", pairs="2010:-"))):
            with self.subTest(kind):
                rc, seen, text = self.run_main(self.argv(kind, **kw))
                self.assertEqual((rc, len(seen)), (0, 1), text)
                self.assertIs(seen[0][0], epf.staged_reference)
                self.assertIn(epf.KEY, seen[0][1])

    def test_a_runner_that_dies_still_restores(self):
        with self.assertRaisesRegex(RuntimeError, "the runner died"):
            self.run_main(self.argv("--fix-validation"), boom=True)

    def test_another_class_stops_before_the_runner(self):
        for kind in ("--fix-validation", "--reference-free"):
            with self.subTest(kind):
                rc, seen, text = self.run_main(self.argv(kind, tag="data", pairs="3:103"))
                self.assertEqual((rc, seen), (edf.RC_STOP, []))
                self.assertIn("30 bootstrap products", text)

    def test_other_ens_data_fix_bytes_stop(self):
        with mock.patch.object(epf, "EDF_SHA256", "0" * 64):
            rc, seen, text = self.run_main(self.argv("--fix-validation"))
        self.assertEqual((rc, seen), (edf.RC_STOP, []))
        self.assertIn("STOP", text)


if __name__ == "__main__":
    unittest.main()
