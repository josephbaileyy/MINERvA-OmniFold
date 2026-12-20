#!/usr/bin/env python3
"""Exercise receipt edge cases using a synthetic checkout and working tree."""

import hashlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


CHECKER = Path(__file__).with_name("check_ms135_validation.py")
SPEC = importlib.util.spec_from_file_location("check_ms135_validation", CHECKER)
cv = importlib.util.module_from_spec(SPEC)
with patch.object(sys, "dont_write_bytecode", True):
    SPEC.loader.exec_module(cv)

STAMP = "20261218T190030Z"
EARLIER = "20261218T180000Z"
LATER = "20261218T200000Z"
JOB = "101"
DATA = "ms_genie_mec"


def digest(body):
    return hashlib.sha256(body).hexdigest()


def write_file(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)


def write_json(path, doc):
    write_file(path, (json.dumps(doc, indent=2) + "\n").encode())


class ReceiptFixture:
    def __init__(self, root):
        self.repo = root / "repo"
        self.pw = root / "working"
        self.receipt = root / "receipt"
        self.rerun = self.pw / "rerun" / STAMP
        self.run_records = {}
        code = {}
        for name, relative in cv.CODE.items():
            body = f"# Synthetic fixture for {name}\n".encode()
            write_file(self.repo / relative, body)
            code[name] = digest(body)

        attempts = []
        release = ["file_name\tsha256\tcontent\tensemble\n"]
        ratio_sha = digest(b"synthetic ratio")
        for attempt, role in cv.VALIDATIONS.items():
            product = f"{attempt}.npz"
            reference_sha = digest(f"reference {attempt}".encode())
            release.append(f"{product}\t{reference_sha}\tfine-grid unfold\tmodel spread\n")
            argv = ["--expect-ratio-sha256", ratio_sha, "--out", f"{{OUT}}/{product}"]
            if role == "closure":
                argv.append("--closure")
            attempts.append({"attempt": attempt, "product": product, "class": "model spread",
                             "reference_tape": {"sha256": reference_sha}, "cmd": ["--", *argv]})
            self.write_attempt(attempt, role, product, reference_sha, ratio_sha, argv, code)

        write_json(self.repo / cv.TABLE, {"attempts": attempts})
        release_body = "".join(release).encode()
        write_file(self.repo / cv.RELEASE, release_body)
        self.release_sha = digest(release_body)
        write_file(self.receipt / "s-rc.txt", b"0\n")

    def write_attempt(self, attempt, role, product, reference_sha, ratio_sha, argv, code):
        main = self.pw / "main" / attempt
        product_body = f"synthetic product {attempt}\n".encode()
        product_sha = digest(product_body)
        write_file(main / product, product_body)
        stem = f"RUN-pvl_unfold-{Path(product).stem}-{JOB}-1"
        write_file(main / f"{stem}.done", b"done\n")
        write_file(main / f"{stem}.SHA256SUMS", f"{product_sha}  {product}\n".encode())
        run_path = main / "ensemble-union" / f"{stem}.json"
        self.run_records[attempt] = run_path
        absolute_product = f"{cv.PW}/main/{attempt}/{product}"
        write_json(run_path, {
            "schema": "ensemble-run/1",
            "verdict": "PASS",
            "mode": "reproduction",
            "definition": "135",
            "writer": "pvl_unfold",
            "role": role,
            "class": "model spread",
            "refused": None,
            "writer_rc": 0,
            "slurm_job": JOB,
            "writer_argv": [absolute_product if arg == f"{{OUT}}/{product}" else arg for arg in argv],
            "code_sha256": code,
            "code_guard": {"pass": True, "rows": [{"pass": True, "reference": product, "files": code}]},
            "complete": {"pass": True, "n_expected": 1, "n_pass": 1, "unexpected_products": [],
                         "rows": [{"product": product, "pass": True}]},
            "side_files": [{"product": product, "product_sha256": product_sha}],
        })
        write_json(self.rerun / f"{attempt}.json", {
            "schema": "ensemble-rerun/1",
            "pass": True,
            "n_checked": 1,
            "member_set": {"missing": [], "extra": []},
            "rows": [{
                "product": product,
                "pass": True,
                "members_equal": True,
                "arrays": {"cells": True},
                "meta_equal_minus_per_run": True,
                "per_run_presence_differs": [],
                "path_content": {"ratio_file": {"pass": True, "sha256": ratio_sha, "remade_sha256": ratio_sha}},
                "a3": {},
                "saved_sha256": reference_sha,
                "remade_sha256": product_sha,
            }],
        })
        write_file(self.rerun / f"{attempt}.manifest", f"{product}\t{reference_sha}\n".encode())

    def render(self, stamps=(STAMP,), extra_sections=()):
        # Enumerate regular files without descending into directory symlinks.
        files = sorted(path for path in self.pw.rglob("*") if path.is_file() and not path.is_symlink())
        manifest = []
        sections = [f"main job {JOB}\n".encode()]
        sections.extend(f"== RERUN-CHECK {stamp}\n".encode() for stamp in stamps)
        sections.extend(f"rerun {attempt} rc=0\n".encode() for attempt in cv.VALIDATIONS)
        for path in files:
            body = path.read_bytes()
            rel = path.relative_to(self.pw).as_posix()
            manifest.append(f"{digest(body)}\t{len(body)}\t{rel}\n".encode())
        for path in (*files, *extra_sections):
            if path.suffix in {".json", ".manifest"}:
                body = path.read_bytes()
                rel = path.relative_to(self.pw).as_posix()
                sections.append(f"== FILE {cv.PW}/{rel} sha256={digest(body)} bytes={len(body)}\n".encode())
                sections.extend((body, b"\n"))
        sections.extend((cv.MAN_HDR + b"\n", *manifest, b"end=2026-12-18T19:01:00Z rc=0\n"))
        write_file(self.receipt / "s.out", b"".join(sections))

    def check(self, **render_options):
        self.render(**render_options)
        return cv.check(self.receipt, self.repo, release_sha=self.release_sha)


class EdgeCases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.fixture = ReceiptFixture(Path(tmp.name))

    def assert_verdict_fail(self, result, *diagnostics):
        rc, lines = result
        report = "\n".join(lines)
        self.assertEqual(rc, 1, report)
        self.assertIn("VERDICT FAIL (both validations and C-BIND-CLASS)", lines)
        self.assertNotIn("VERDICT PASS", report)
        for diagnostic in diagnostics:
            self.assertIn(diagnostic, report)

    def test_fixture_passes_before_mutation(self):
        rc, lines = self.fixture.check()
        self.assertEqual(rc, 0, "\n".join(lines))
        self.assertEqual(lines[-1], "VERDICT PASS (both validations and C-BIND-CLASS)")

    def test_stamp_selects_middle_directory_with_passes_on_both_sides(self):
        for stamp in (EARLIER, LATER):
            shutil.copytree(self.fixture.rerun, self.fixture.rerun.with_name(stamp))
        (self.fixture.rerun / f"{DATA}.json").unlink()
        self.assert_verdict_fail(
            self.fixture.check(),
            f"FAIL R-RERUNFILE {DATA} : no FILE section for rerun/{STAMP}/{DATA}.json",
        )

    def test_two_populated_directories_with_two_headers_fail(self):
        shutil.copytree(self.fixture.rerun, self.fixture.rerun.with_name(LATER))
        self.assert_verdict_fail(
            self.fixture.check(stamps=(STAMP, LATER)),
            "two RERUN-CHECK headers",
            f"FAIL R-RERUNFILE {DATA} : no FILE section for rerun/<no single stamped RERUN-CHECK>",
        )

    def test_malformed_utc_directory_name_fails(self):
        malformed = "20261218-190030"
        self.fixture.rerun.rename(self.fixture.rerun.with_name(malformed))
        self.assert_verdict_fail(self.fixture.check(stamps=(malformed,)), "without a UTC stamp")

    # Bug: stamp validation accepts impossible UTC calendar dates.
    @unittest.expectedFailure
    def test_impossible_utc_date_fails(self):
        impossible = "20260230T190030Z"
        self.fixture.rerun.rename(self.fixture.rerun.with_name(impossible))
        self.assert_verdict_fail(self.fixture.check(stamps=(impossible,)))

    def test_empty_stamped_directory_fails(self):
        for path in self.fixture.rerun.iterdir():
            path.unlink()
        self.assert_verdict_fail(
            self.fixture.check(),
            f"FAIL R-RERUNFILE {DATA} : no FILE section for rerun/{STAMP}/{DATA}.json",
            "FAIL C-BIND-CLASS run : 0/2 rows PASS",
        )

    def test_missing_receipt_status_file_is_refused(self):
        self.fixture.render()
        (self.fixture.receipt / "s-rc.txt").unlink()
        output = io.StringIO()
        with redirect_stdout(output):
            rc = cv.main(["--receipt", str(self.fixture.receipt), "--repo", str(self.fixture.repo)])
        report = output.getvalue()
        self.assertEqual(rc, 2, report)
        self.assertTrue(report.startswith("REFUSED cannot read the receipt:"), report)
        self.assertIn("s-rc.txt", report)
        self.assertNotIn("PASS", report)

    def test_symlinked_stamp_cannot_supply_manifest_rows(self):
        target = self.fixture.rerun.with_name(EARLIER)
        self.fixture.rerun.rename(target)
        self.fixture.rerun.symlink_to(target.name, target_is_directory=True)
        # A direct read can print FILE sections through the link, but the tree manifest omits them.
        self.assert_verdict_fail(
            self.fixture.check(extra_sections=sorted(self.fixture.rerun.iterdir())),
            f"FAIL R-RERUNFILE {DATA} : rerun/{STAMP}/{DATA}.json: FILE digest/size is not the MANIFEST row",
        )

    def test_extra_run_artifacts_fail_manifest_cardinality(self):
        record = self.fixture.run_records[DATA]
        for path in (record, record.parent.parent / f"{record.stem}.SHA256SUMS"):
            extra = path.with_name(path.name.replace(f"-{JOB}-1.", f"-{JOB}-2."))
            write_file(extra, path.read_bytes())
        self.assert_verdict_fail(
            self.fixture.check(),
            f"FAIL R-MANIFEST {DATA} : done 1, sums 2, record 2, stems 2",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
