"""Tests of check_ms139_submit.py on the REAL committed MS139 records, plus planted failures. Each plant edits a copy
of a receipt and must FAIL its named criterion. Where a real failure would keep the receipt self-consistent, the plant
does too: an edited FILE body gets a re-hashed header and MANIFEST row.

The records come from git objects at RECORDS (limitation-resolver's verdict commit, 48514233), extracted with ONE
git archive per commit from this checkout (never a per-path git show). A checkout without that commit skips every test and says so.
usage: python3 -I -B test_check_ms139_submit.py [-v]"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path.insert(0, str(HERE))
import check_ms139_submit as K  # noqa: E402

RECORDS = "48514233a2e9ce37cbd65512faf376777abb601c"
FETCH_COMMIT = "d03b569a3f421d2fcb531cc0bae7ba56d6630974"
E = "docs/orchestration/state/measurement-paper/5d-community-20261024"
M = f"{E}/ensemble-20261207/model-spread-139-20261218/receipts"
SUBMIT_DIR, FETCH_DIR = f"{M}/submit-20261220T083646Z", f"{M}/fetch-submit-20261220T115041Z"
TREE = [f"{E}/ensemble-20261207/model-spread-139-20261218", f"{E}/ensemble-20261207/model-spread-b-20261211",
        f"{E}/release-finegrid-20261207/RELEASE-MANIFEST.tsv", "nd-unfolding/ensemble",
        "nd-unfolding/ess_e/ess_capture.py", "nd-unfolding/evw5d/evw5d.py"]
PW = K.PW
REC_MAIN_GM = "main/ms139_genie_mec/ensemble-union/RUN-pvl_unfold-L-5D-PV_e_genie_mec-63525711-2280932.json"


def git(*a, **kw):
    return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, check=True, **kw).stdout


def have_records():
    return subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", RECORDS + "^{commit}"],
                          capture_output=True).returncode == 0


def sha(b):
    return hashlib.sha256(b).hexdigest()


def edit_file(raw: bytes, rel: str, fn) -> bytes:
    """replace the FILE section of PW/rel by fn(old body), with its header and MANIFEST row re-hashed"""
    path = f"{PW}/{rel}".encode()
    m = re.search(rb"^== FILE " + re.escape(path) + rb" sha256=([0-9a-f]{64}) bytes=([0-9]+)\n", raw, re.M)
    assert m, rel
    start, size = m.end(), int(m.group(2))
    old = raw[start:start + size]
    new = fn(old)
    hdr = b"== FILE " + path + b" sha256=" + sha(new).encode() + b" bytes=" + str(len(new)).encode() + b"\n"
    raw = raw[:m.start()] + hdr + new + raw[start + size:]
    row_old = m.group(1) + b"\t" + m.group(2) + b"\t" + rel.encode() + b"\n"
    row_new = sha(new).encode() + b"\t" + str(len(new)).encode() + b"\t" + rel.encode() + b"\n"
    assert raw.count(row_old) == 1, rel
    return raw.replace(row_old, row_new)


def json_edit(fn):
    def f(body):
        d = json.loads(body)
        fn(d)
        return json.dumps(d, indent=1).encode()
    return f


def text_edit(old: bytes, new: bytes):
    def f(raw):
        assert raw.count(old) >= 1, old
        return raw.replace(old, new, 1)
    return f


def man_edit(rel: str, new_digest: str):
    def f(raw):
        m = re.search(rb"^([0-9a-f]{64})\t([0-9]+)\t" + re.escape(rel.encode()) + rb"\n", raw, re.M)
        assert m, rel
        return raw[:m.start()] + new_digest.encode() + raw[m.start() + 64:]
    return f


@unittest.skipUnless(have_records(), f"records commit {RECORDS} is not in this checkout")
class Real(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(dir=None))
        cls.base = cls.tmp / "base"
        # Every file comes out through ONE git archive per commit, never a per-path git show
        # (RULE RGS: no loop of git show over paths, 2026-12-20).
        (cls.base / "repo").mkdir(parents=True)
        tar = git("archive", RECORDS, *TREE, SUBMIT_DIR, FETCH_DIR)
        subprocess.run(["tar", "-x", "-C", str(cls.base / "repo")], input=tar, check=True)
        for d, src in (("submit", SUBMIT_DIR), ("fetch", FETCH_DIR)):
            (cls.base / d).mkdir()
            for f in ("s.out.txt", "s-rc.txt"):
                shutil.copyfile(cls.base / "repo" / src / f, cls.base / d / f)
        at_fetch = cls.tmp / "at-fetch-commit"
        at_fetch.mkdir()
        subprocess.run(["tar", "-x", "-C", str(at_fetch)], input=git("archive", FETCH_COMMIT, FETCH_DIR), check=True)
        assert (at_fetch / FETCH_DIR / "s.out.txt").read_bytes() == (cls.base / "fetch/s.out.txt").read_bytes()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def run_with(self, submit=None, fetch=None, rc_fetch=None, repo_edit=None):
        d = Path(tempfile.mkdtemp(dir=self.tmp))
        for sub in ("submit", "fetch"):
            shutil.copytree(self.base / sub, d / sub)
        repo = self.base / "repo"
        if repo_edit:
            shutil.copytree(self.base / "repo", d / "repo")
            repo = d / "repo"
            repo_edit(repo)
        if submit:
            p = d / "submit/s.out.txt"
            p.write_bytes(submit(p.read_bytes()))
        if fetch:
            p = d / "fetch/s.out.txt"
            p.write_bytes(fetch(p.read_bytes()))
        if rc_fetch is not None:
            (d / "fetch/s-rc.txt").write_text(rc_fetch)
        return K.check(d / "submit", d / "fetch", repo)

    def fails(self, crit, who=None, **kw):
        rc, lines = self.run_with(**kw)
        self.assertEqual(rc, 1, "\n".join(lines))
        self.assertEqual(lines[-1], "VERDICT FAIL")
        bad = [l for l in lines if l.startswith(f"FAIL {crit} " + (who or ""))]
        self.assertTrue(bad, "\n".join(l for l in lines if l.startswith("FAIL")) or "no FAIL line")

    def test_real_records_pass(self):
        rc, lines = self.run_with()
        self.assertEqual((rc, lines[-1]), (0, "VERDICT PASS"), "\n".join(lines))
        self.assertEqual(sum(l.startswith("PASS S-ROW ") for l in lines), 12)
        self.assertEqual(sum(l.startswith("PASS S-REPEAT ms139_") for l in lines), 6)
        self.assertFalse([l for l in lines if l.startswith("FAIL")])

    def test_fetch_rc_file(self):
        self.fails("S-FETCH", rc_fetch="1\n")

    def test_submit_ids_differ(self):
        self.fails("S-FETCH", submit=text_edit(b"repeat=63525712", b"repeat=63525713"))

    def test_fetch_end_rc(self):
        self.fails("S-FETCH", fetch=text_edit(b"end=2026-12-20T11:50:52Z rc=0", b"end=2026-12-20T11:50:52Z rc=3"))

    def test_step_failed(self):
        self.fails("S-SACCT", "repeat", fetch=text_edit(b"63525712.3|ms139_gibuu|COMPLETED|0:0",
                                                        b"63525712.3|ms139_gibuu|FAILED|1:0"))

    def test_step_missing(self):
        def drop(raw):
            return re.sub(rb"^63525711\.4\|ms139_nuwro\|[^\n]*\n", b"", raw, count=1, flags=re.M)
        self.fails("S-SACCT", "main", fetch=drop)

    def test_same_node(self):
        self.fails("S-SACCT", "nodes", fetch=lambda r: r.replace(
            b"63525712|enspilotn_repeat|COMPLETED|0:0|2026-12-20T02:49:48|2026-12-20T03:15:51|1563|nid003848|",
            b"63525712|enspilotn_repeat|COMPLETED|0:0|2026-12-20T02:49:48|2026-12-20T03:15:51|1563|nid002768|"))

    def test_record_verdict(self):
        self.fails("S-ROW", "main ms139_genie_mec",
                   fetch=lambda r: edit_file(r, REC_MAIN_GM, json_edit(lambda d: d.update(verdict="FAIL"))))

    def test_record_definition(self):
        self.fails("S-ROW", "main ms139_genie_mec",
                   fetch=lambda r: edit_file(r, REC_MAIN_GM, json_edit(lambda d: d.update(definition="135"))))

    def test_record_argv(self):
        def f(d):
            d["writer_argv"][d["writer_argv"].index("--iters") + 1] = "4"
        self.fails("S-ROW", "main ms139_genie_mec", fetch=lambda r: edit_file(r, REC_MAIN_GM, json_edit(f)))

    def test_record_code_digest(self):
        def f(d):
            d["code_sha256"]["evw5d.py"] = "0" * 64
        self.fails("S-ROW", "main ms139_genie_mec", fetch=lambda r: edit_file(r, REC_MAIN_GM, json_edit(f)))

    def test_record_wrong_job(self):
        self.fails("S-ROW", "main ms139_genie_mec",
                   fetch=lambda r: edit_file(r, REC_MAIN_GM, json_edit(lambda d: d.update(slurm_job="63525712"))))

    def test_record_validation(self):
        def f(d):
            d["validation"]["sha256"] = "1" * 64
        self.fails("S-ROW", "main ms139_genie_mec", fetch=lambda r: edit_file(r, REC_MAIN_GM, json_edit(f)))

    def test_record_bytes_not_rehashed(self):
        def f(raw):
            h = raw.index(b"== FILE " + f"{PW}/{REC_MAIN_GM}".encode())
            i = raw.index(b'"verdict": "PASS"', h)
            return raw[:i] + b'"verdict": "PAS5"' + raw[i + len(b'"verdict": "PASS"'):]
        self.fails("S-ROW", "main ms139_genie_mec", fetch=f)

    def test_union_digests_differ(self):
        self.fails("S-REPEAT", "ms139_gibuu",
                   fetch=man_edit("repeat/ms139_gibuu/ensemble-union/L-5D-PV_e_gibuu.union.npz", "2" * 64))

    def test_crepeat_same_node(self):
        def f(d):
            d["attempts"]["ms139_nuwro"]["nodes"] = ["nid002768", "nid002768"]
        self.fails("S-REPEAT", "ms139_nuwro", fetch=lambda r: edit_file(r, "repeat/c-repeat.json", json_edit(f)))

    def test_crepeat_members_differ(self):
        def f(d):
            d["attempts"]["ms139_tune_v1"]["products"]["L-5D-PV_e_tune_v1.npz"]["members_equal"] = False
        self.fails("S-REPEAT", "ms139_tune_v1", fetch=lambda r: edit_file(r, "repeat/c-repeat.json", json_edit(f)))

    def test_pilot_pass_all(self):
        self.fails("S-PILOT", "repeat", fetch=lambda r: edit_file(
            r, "repeat/pilot-run.json", json_edit(lambda d: d.update(pass_all=False))))

    def test_pilot_table_digest(self):
        def f(d):
            d["tables"][1]["sha256"] = "3" * 64
        self.fails("S-PILOT", "main", fetch=lambda r: edit_file(r, "main/pilot-run.json", json_edit(f)))

    def test_frozen_code_changed(self):
        def f(repo):
            p = repo / "nd-unfolding/evw5d/evw5d.py"
            p.write_bytes(p.read_bytes() + b"\n# changed\n")
        self.fails("S-ROW", repo_edit=f)

    def test_validation_receipt_pin(self):
        def f(repo):
            v = (repo / K.VALIDATION_135).read_text().strip()
            p = repo / v / "s.out"
            raw = p.read_bytes()
            d = b"e4b7a94b7b3b97ef0b81043c62269412b1c7d5194e1f13e5b9bd91d9e73faf43"
            p.write_bytes(raw.replace(d + b"\t", b"4" * 64 + b"\t", 1))
        self.fails("S-VALID", repo_edit=f)


class Units(unittest.TestCase):
    def test_writer_part_and_product(self):
        cmd = ["w", "run", "--x", "1", "--", "--npz", "/a.npz", "--expect-npz-sha256", "ab", "--out", "{OUT}/P.npz"]
        self.assertEqual(K.writer_part(cmd)[0], "--npz")
        self.assertEqual(K.product_of(cmd), "P.npz")
        self.assertEqual(K.expected_inputs(cmd), {"/a.npz": "ab"})
        self.assertEqual(K.opt(cmd, "--x"), "1")
        self.assertIsNone(K.opt(cmd, "--npz"))

    def test_text_lines_skip_file_bodies(self):
        raw = b"a\n== FILE /p sha256=" + b"0" * 64 + b" bytes=10\nend=x rc=0\nb\n"
        self.assertEqual(K.text_lines(raw), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
