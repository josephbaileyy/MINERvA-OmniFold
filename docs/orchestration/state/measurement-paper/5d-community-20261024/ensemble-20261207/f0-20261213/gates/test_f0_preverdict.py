"""Tests for f0_preverdict.py (D02). The base case is the REAL committed production fetch and submit receipts; every
other case edits a copy of that fetch (a FILE body with its header and MANIFEST row kept consistent, or one line), so
each refusal is the real format with one defect. Run: python3 -I -B -m unittest discover -s <gates> -p
test_f0_preverdict.py"""
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import f0_preverdict as pv  # noqa: E402

REPO = Path(os.environ.get("F0_REPO") or HERE.parents[7]).resolve()   # the mutant copy sets F0_REPO
PKG = REPO / pv.PKG
FETCH = PKG / "fetch-run-20261218/fetch-20261218T232159Z"
SUBMIT = PKG / "submit-run-20261218/submit-20261218T203233Z"
FETCH_SHA = "81677b60286f4e1c07d0b50afc9724289ff0154d9718892303ca0399be6c9c17"   # 33cea318, read 12-19
SUBMIT_SHA = "6408b54680704184bace297aa323a0a1fafd195c6812269eed51fcbf6ba536f6"  # 7c0e5028
RUN_CRITS = ("R-RUN", "R-ARGV", "R-CODE", "R-PRODUCT")
S5N, S5P, PVL = "nominal_a0_s800000", "f4_genie_cv_half_s970000", "L-5D-PV_e_closure_nuwro"
RAW = (FETCH / "s.out").read_bytes()
MEMBERS = json.loads((REPO / pv.MEMBERS).read_text())


def run(raw=RAW, rc_txt=b"0\n", submit=None, repo=REPO):
    d = Path(tempfile.mkdtemp(prefix="f0pv-"))
    try:
        (d / "s.out").write_bytes(raw)
        (d / "s-rc.txt").write_bytes(rc_txt)
        return pv.check(d, pv.sha(raw), submit or SUBMIT, SUBMIT_SHA, repo)
    finally:
        shutil.rmtree(d)


def crits(lines, verdict="FAIL"):
    """{criterion: count} of the lines with this verdict."""
    out = {}
    for ln in lines:
        if ln.startswith(verdict + " "):
            c = ln.split(" ", 2)[1]
            out[c] = out.get(c, 0) + 1
    return out


def member_lines(lines, name):
    return [ln for ln in lines if re.match(rf"(PASS|FAIL) \S+ {re.escape(name)}( |$)", ln)]


def set_file(raw: bytes, rel: str, body: bytes) -> bytes:
    """Replace FILE rel's body, its header digest/size and its MANIFEST row (the real format, consistent)."""
    m = re.search(rb"^== FILE " + re.escape(rel.encode()) + rb" sha256=([0-9a-f]{64}) bytes=([0-9]+)\n", raw, re.M)
    assert m, rel
    start, size = m.end(), int(m.group(2))
    new_hdr = f"== FILE {rel} sha256={pv.sha(body)} bytes={len(body)}\n".encode()
    raw = raw[:m.start()] + new_hdr + body + raw[start + size:]
    return set_man(raw, rel, pv.sha(body), len(body))


def set_man(raw: bytes, rel: str, digest: str, size: int) -> bytes:
    rx = re.compile(rb"^([0-9a-f]{64}|size-only)\t[0-9]+\t" + re.escape(rel.encode()) + rb"$", re.M)
    assert len(rx.findall(raw)) == 1, rel
    return rx.sub(f"{digest}\t{size}\t{rel}".encode(), raw)


def add_file(raw: bytes, rel: str, body: bytes) -> bytes:
    """Add a FILE section before the MANIFEST header and set rel's MANIFEST row to its digest."""
    i = raw.index(pv.MAN_HDR)
    raw = raw[:i] + f"== FILE {rel} sha256={pv.sha(body)} bytes={len(body)}\n".encode() + body + b"\n" + raw[i:]
    return set_man(raw, rel, pv.sha(body), len(body))


def file_body(raw: bytes, rel: str) -> bytes:
    m = re.search(rb"^== FILE " + re.escape(rel.encode()) + rb" sha256=[0-9a-f]{64} bytes=([0-9]+)\n", raw, re.M)
    return raw[m.end():m.end() + int(m.group(1))]


def edit_json(raw: bytes, rel: str, fn) -> bytes:
    d = json.loads(file_body(raw, rel))
    fn(d)
    return set_file(raw, rel, (json.dumps(d, indent=1, sort_keys=True) + "\n").encode())


def man_row(raw: bytes, rel: str):
    m = re.search(rb"^([0-9a-f]{64})\t([0-9]+)\t" + re.escape(rel.encode()) + rb"$", raw, re.M)
    return m.group(1).decode(), int(m.group(2))


def stem_of(raw: bytes, name: str) -> str:
    m = re.search(rb"\tout-gpu-" + re.escape(name.encode()) + rb"/ensemble-union/(RUN-[^\t\n]+)\.json$", raw, re.M)
    return m.group(1).decode()


def job_of(stem: str) -> str:
    return stem.rsplit("-", 2)[1]


def good_record(raw: bytes, name: str, **over) -> dict:
    """A run record that meets R-RUN..R-PRODUCT for this member (synthetic; the R-ARGV/R-CODE forms are the gate's
    PROVISIONAL ones)."""
    x = next(m for m in MEMBERS["members"] if m["name"] == name)
    st = stem_of(raw, name)
    a = x["argv"]
    wargv = a[len(a) - a[::-1].index("--"):]
    out = f"/pscratch/sd/j/josephrb/eav139-f0-submit-20261218T203236Z/out-gpu-{name}"
    wargv = [out if t == "{OUT}" else t.replace("{OUT}/", out + "/", 1) for t in wargv]
    rec = {"schema": "ensemble-run/1", "verdict": "PASS", "mode": "reproduction", "definition": "135",
           "writer": x["writer"], "class": MEMBERS["class_name"], "refused": None, "writer_rc": 0,
           "complete": {"pass": True, "n_expected": 1, "n_pass": 1, "unexpected_products": [],
                        "rows": [{"product": x["product"], "pass": True}]},
           "slurm_job": job_of(st), "writer_argv": wargv,
           "code_sha256": {"ensemble_common.py": "a" * 64},
           "code_guard": {"pass": True, "rows": [{"pass": True, "files": {"ensemble_common.py": "a" * 64},
                                                  "reference": x["reference"]["staged"]}]},
           "side_files": [{"product": x["product"],
                           "product_sha256": man_row(raw, f"out-gpu-{name}/{x['product']}")[0]}]}
    rec.update(over)
    return rec


def with_record(raw: bytes, name: str, rec: dict) -> bytes:
    rel = f"out-gpu-{name}/ensemble-union/{stem_of(raw, name)}.json"
    return add_file(raw, rel, (json.dumps(rec, sort_keys=True) + "\n").encode())


class RealReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rc, cls.lines = run()

    def test_pins_are_the_committed_receipts(self):
        self.assertEqual(pv.sha(RAW), FETCH_SHA)
        self.assertEqual(pv.sha((SUBMIT / "s.out").read_bytes()), SUBMIT_SHA)

    def test_fail_only_on_the_run_records(self):
        self.assertEqual(self.rc, 1)
        self.assertEqual(crits(self.lines), {c: 222 for c in RUN_CRITS})
        self.assertTrue(all("run record not in the fetch" in ln for ln in self.lines
                            if ln.startswith("FAIL ") and ln.split(" ")[1] in RUN_CRITS))
        self.assertEqual(crits(self.lines, "PASS"), {"R-FETCH": 1, "R-ROSTER": 1, "C-BIND-CLASS": 1, "R-JOB": 222,
                                                     "R-STATUS": 222, "R-LOG": 222, "R-MANIFEST": 222,
                                                     "R-RERUNFILE": 222, "C-BIND": 222})
        self.assertEqual(self.lines[-1], "VERDICT FAIL (0/222 members; R-FETCH, R-ROSTER, C-BIND-CLASS)")

    def test_all_three_writers_bind(self):
        for name in (S5N, S5P, PVL):
            self.assertIn(f"PASS C-BIND {name}", "\n".join(member_lines(self.lines, name)))


class RunRecords(unittest.TestCase):
    """The checks the 20261218 fetch cannot reach: a planted run record per writer."""

    def test_a_good_record_passes_the_member(self):
        for name in (S5N, S5P, PVL):
            rc, lines = run(with_record(RAW, name, good_record(RAW, name)))
            self.assertEqual([ln.split(" ")[0] for ln in member_lines(lines, name)], ["PASS"] * 10, name)
            self.assertIn(f"MEMBER {name} PASS (10/10 criteria)", lines)
            self.assertEqual(rc, 1)   # the other 221 still lack records

    def test_red_definition_139_fails(self):
        # D02 / a65ed7de: a product made at definition 139 must not pass
        rc, lines = run(with_record(RAW, S5N, good_record(RAW, S5N, definition="139")))
        self.assertIn("FAIL R-RUN " + S5N + " : failed: ['definition']", lines)

    def test_red_other_input_fails(self):
        rec = good_record(RAW, S5N)
        i = rec["writer_argv"].index("--expect-npz-sha256")
        rec["writer_argv"][i + 1] = "f" * 64
        rc, lines = run(with_record(RAW, S5N, rec))
        self.assertTrue(any(ln.startswith("FAIL R-ARGV " + S5N) for ln in lines))

    def test_each_run_field_is_checked(self):
        for k, v in (("schema", "ensemble-run/0"), ("verdict", "FAIL"), ("mode", "fresh"), ("writer", "s5p_nullexp"),
                     ("class", "seeds"), ("refused", "x"), ("writer_rc", 1), ("slurm_job", "1")):
            rc, lines = run(with_record(RAW, S5N, good_record(RAW, S5N, **{k: v})))
            self.assertTrue(any(ln.startswith("FAIL R-RUN " + S5N) for ln in lines), k)
        rec = good_record(RAW, S5N)
        del rec["refused"]
        rc, lines = run(with_record(RAW, S5N, rec))
        self.assertTrue(any(ln.startswith("FAIL R-RUN " + S5N) for ln in lines), "refused absent")

    def test_unexpected_products_fails(self):
        rec = good_record(RAW, S5N)
        rec["complete"]["unexpected_products"] = ["x.npz"]
        rc, lines = run(with_record(RAW, S5N, rec))
        self.assertTrue(any(ln.startswith("FAIL R-RUN " + S5N) for ln in lines))

    def test_complete_two_products_fails(self):
        rec = good_record(RAW, S5N)
        rec["complete"]["rows"].append({"product": "x.npz", "pass": True})
        rc, lines = run(with_record(RAW, S5N, rec))
        self.assertTrue(any(ln.startswith("FAIL R-RUN " + S5N) for ln in lines))

    def test_side_row_at_another_digest_fails(self):
        rec = good_record(RAW, S5N)
        rec["side_files"][0]["product_sha256"] = "0" * 64
        rc, lines = run(with_record(RAW, S5N, rec))
        self.assertTrue(any(ln.startswith("FAIL R-PRODUCT " + S5N) for ln in lines))

    def test_code_guard_failed_fails(self):
        rec = good_record(RAW, S5N)
        rec["code_guard"]["rows"][0]["pass"] = False
        rc, lines = run(with_record(RAW, S5N, rec))
        self.assertTrue(any(ln.startswith("FAIL R-CODE " + S5N) for ln in lines))

    def test_a_record_off_its_manifest_row_fails(self):
        raw = with_record(RAW, S5N, good_record(RAW, S5N))
        rel = f"out-gpu-{S5N}/ensemble-union/{stem_of(RAW, S5N)}.json"
        raw = set_man(raw, rel, "0" * 64, 5)
        rc, lines = run(raw)
        self.assertTrue(all(ln.startswith("FAIL") for ln in member_lines(lines, S5N) if ln.split(" ")[1] in RUN_CRITS))

    def test_the_b_fetch_run_records_line_is_read(self):
        # fetch_f0.sh (B) prints "== RUN RECORDS files=N bytes=B (...)" before the FILE sections: not a problem
        i = RAW.index(b"== FILE logs/")
        line = b"== RUN RECORDS files=0 bytes=0 (bound members' RUN-*.done, RUN-*.SHA256SUMS, ensemble-union/RUN-*.json; plain, under 64 KiB)\n"
        rc, lines = run(RAW[:i] + line + RAW[i:])
        self.assertTrue(lines[4].startswith("PASS R-FETCH run"), lines[4])
        rc, lines = run(RAW[:i] + line + line + RAW[i:])
        self.assertTrue(lines[4].startswith("FAIL R-FETCH run"))

    def test_a_record_not_strict_json_fails(self):
        rel = f"out-gpu-{S5N}/ensemble-union/{stem_of(RAW, S5N)}.json"
        rc, lines = run(add_file(RAW, rel, b'{"a": 1, "a": 2}\n'))
        self.assertTrue(any("not strict JSON" in ln for ln in member_lines(lines, S5N)))


class CBind(unittest.TestCase):
    def rerun(self, name, fn):
        return run(edit_json(RAW, f"rerun-gpu-{name}.json", fn))

    def assertFails(self, rc_lines, crit, name):
        rc, lines = rc_lines
        self.assertTrue(any(ln.startswith(f"FAIL {crit} {name}") for ln in lines), crit)
        self.assertTrue(any(ln.startswith("FAIL C-BIND-CLASS") for ln in lines) or crit != "C-BIND")

    def test_saved_not_the_reference(self):
        self.assertFails(self.rerun(S5N, lambda d: d["rows"][0].update(saved_sha256="0" * 64)), "C-BIND", S5N)

    def test_remade_not_the_product(self):
        self.assertFails(self.rerun(S5N, lambda d: d["rows"][0].update(remade_sha256="0" * 64)), "C-BIND", S5N)

    def test_each_flag(self):
        for edit in (lambda d: d.update({"pass": False}),
                     lambda d: d.update(n_checked=2), lambda d: d.update(schema="ensemble-rerun/0"),
                     lambda d: d["member_set"].update(missing=["x"]), lambda d: d["rows"][0].update({"pass": False}),
                     lambda d: d["rows"][0].update(members_equal=False),
                     lambda d: d["rows"][0]["arrays"].update(xsec_flat=False),
                     lambda d: d["rows"][0].update(arrays={}),
                     lambda d: d["rows"][0].update(meta_equal_minus_per_run=False),
                     lambda d: d["rows"][0].update(per_run_presence_differs=["slurm_job"]),
                     lambda d: d["rows"][0].update(a3={"x": 1}),
                     lambda d: d["rows"][0].update(product="other.npz"),
                     lambda d: d["rows"].append(dict(d["rows"][0]))):
            self.assertFails(self.rerun(S5N, edit), "C-BIND", S5N)

    def test_path_content_s5p_hypothesis_other_digest(self):
        def e(d):
            h = d["rows"][0]["path_content"]["hypothesis.path"]
            h["sha256"] = h["remade_sha256"] = "0" * 64
        self.assertFails(self.rerun(S5P, e), "C-BIND", S5P)

    def test_path_content_extra_or_missing_field(self):
        self.assertFails(self.rerun(S5N, lambda d: d["rows"][0]["path_content"].update(x={"pass": True})),
                         "C-BIND", S5N)
        self.assertFails(self.rerun(S5P, lambda d: d["rows"][0]["path_content"].pop("alternative.path")),
                         "C-BIND", S5P)

    def test_path_content_saved_path_differs(self):
        # V34: remade is the member's read, but the reference saved another path
        self.assertFails(self.rerun(PVL, lambda d: d["rows"][0]["path_content"]["ratio_file"].update(
            saved_path="/elsewhere/nuwro.json")), "C-BIND", PVL)

    def test_path_content_pvl_ratio_moved(self):
        self.assertFails(self.rerun(PVL, lambda d: d["rows"][0]["path_content"]["ratio_file"].update(
            remade_path="/elsewhere/nuwro.json")), "C-BIND", PVL)

    def test_references_table_disagrees(self):
        d = Path(tempfile.mkdtemp(prefix="f0pv-repo-"))
        try:
            for rel in (pv.MEMBERS, pv.REFS):
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO / rel, d / rel)
            x = next(m for m in MEMBERS["members"] if m["name"] == S5N)
            t = (d / pv.REFS).read_text()
            self.assertEqual(t.count(x["reference"]["sha256"]), 1)
            (d / pv.REFS).write_text(t.replace(x["reference"]["sha256"], "0" * 64))
            rc, lines = run(repo=d)
            self.assertTrue(any(ln.startswith(f"FAIL C-BIND {S5N}") for ln in lines))
        finally:
            shutil.rmtree(d)

    def test_manifest_tsv_other_reference(self):
        x = next(m for m in MEMBERS["members"] if m["name"] == S5N)
        rc, lines = run(set_file(RAW, f"manifest-gpu-{S5N}.tsv", f"{x['product']}\t{'0' * 64}\n".encode()))
        self.assertTrue(any(ln.startswith(f"FAIL R-RERUNFILE {S5N}") for ln in lines))

    def test_rerun_off_its_manifest_row(self):
        rel = f"rerun-gpu-{S5N}.json"
        rc, lines = run(set_man(RAW, rel, "0" * 64, 592))
        self.assertTrue(any(ln.startswith(f"FAIL R-RERUNFILE {S5N}") for ln in lines))


class MemberEvidence(unittest.TestCase):
    def test_status_not_rc0(self):
        rel = f"status/member-gpu-{S5N}.rc"
        body = file_body(RAW, rel).replace(b"rc=0", b"rc=1")
        rc, lines = run(set_file(RAW, rel, body))
        self.assertTrue(any(ln.startswith(f"FAIL R-STATUS {S5N}") for ln in lines))

    def test_log_rerun_fail_and_run_rc(self):
        rel = f"logs/member-gpu-{S5N}.log"
        for a, b in ((b'"run_rc": 0', b'"run_rc": 1'), (b'{"rerun": "PASS", "n_checked": 1}',
                                                       b'{"rerun": "FAIL", "n_checked": 1}'),
                     (b'"writer_rc": 0', b'"writer_rc": 2'), (b'"rc": 0,', b'"rc": 1,')):
            body = file_body(RAW, rel)
            self.assertIn(a, body)
            rc, lines = run(set_file(RAW, rel, body.replace(a, b, 1)))
            self.assertTrue(any(ln.startswith(f"FAIL R-LOG {S5N}") for ln in lines), a)

    def test_log_summary_other_out_dir(self):
        rel = f"logs/member-gpu-{S5N}.log"
        a = f'"out": "/pscratch/sd/j/josephrb/eav139-f0-submit-20261218T203236Z/out-gpu-{S5N}"'.encode()
        body = file_body(RAW, rel)
        self.assertEqual(body.count(a), 1)
        rc, lines = run(set_file(RAW, rel, body.replace(a, a.replace(b"/out-gpu-", b"/out-cpu-"))))
        self.assertTrue(any(ln.startswith(f"FAIL R-LOG {S5N}") for ln in lines))

    def test_members_swapped_between_jobs(self):
        # each member's out dir names its own job's run stem: binding it to another job is an R-MANIFEST failure
        rx = re.compile(rb"^(job [0-9]+ eav139_f0p_gpu_00[01] bound to this PW \(members )([^)]*)\)$", re.M)
        ms = rx.findall(RAW)
        self.assertEqual(len(ms), 2)
        it = iter([ms[1][1], ms[0][1]])
        raw = rx.sub(lambda m: m.group(1) + next(it) + b")", RAW)
        rc, lines = run(raw)
        name = ms[0][1].split(b" ")[0].split(b":")[1].decode()
        self.assertTrue(any(ln.startswith(f"FAIL R-MANIFEST {name}") for ln in lines))
        self.assertTrue(any("is not the bound job" in ln for ln in member_lines(lines, name)))

    def test_sacct_step_failed(self):
        st = stem_of(RAW, S5N)
        job = job_of(st)
        rx = re.compile(rb"^(" + job.encode() + rb"\.batch\|[^|]*\|)COMPLETED\|0:0\|", re.M)
        self.assertEqual(len(rx.findall(RAW)), 1)
        rc, lines = run(rx.sub(rb"\1FAILED|1:0|", RAW))
        self.assertTrue(any(ln.startswith(f"FAIL R-JOB {S5N}") for ln in lines))

    def test_extra_file_in_the_out_dir(self):
        i = RAW.index(b"end=", RAW.index(pv.MAN_HDR))
        row = f"{'0' * 64}\t5\tout-gpu-{S5N}/extra.txt\n".encode()
        rc, lines = run(RAW[:i] + row + RAW[i:])
        self.assertTrue(any(ln.startswith(f"FAIL R-MANIFEST {S5N}") for ln in lines))

    def test_product_missing(self):
        x = next(m for m in MEMBERS["members"] if m["name"] == S5N)
        rx = re.compile(rb"^[0-9a-f]{64}\t[0-9]+\tout-gpu-" + re.escape(S5N.encode()) + rb"/"
                        + re.escape(x["product"].encode()) + rb"\n", re.M)
        self.assertEqual(len(rx.findall(RAW)), 1)
        rc, lines = run(rx.sub(b"", RAW))
        bad = {ln.split(" ")[1] for ln in member_lines(lines, S5N) if ln.startswith("FAIL")}
        self.assertTrue({"R-MANIFEST", "C-BIND"} <= bad)


class RunLevel(unittest.TestCase):
    def test_rc_file_nonzero(self):
        rc, lines = run(rc_txt=b"3\n")
        self.assertTrue(lines[4].startswith("FAIL R-FETCH run"))

    def test_fetch_error_line(self):
        i = RAW.index(pv.MAN_HDR)
        rc, lines = run(RAW[:i] + b"FETCH-ERROR planted\n" + RAW[i:])
        self.assertTrue(lines[4].startswith("FAIL R-FETCH run"))

    def test_an_unparsed_line(self):
        i = RAW.index(pv.MAN_HDR)
        rc, lines = run(RAW[:i] + b"something else\n" + RAW[i:])
        self.assertTrue(lines[4].startswith("FAIL R-FETCH run"))

    def test_end_rc_nonzero(self):
        raw = re.sub(rb"rc=0\n$", b"rc=3\n", RAW)
        self.assertNotEqual(raw, RAW)
        rc, lines = run(raw)
        self.assertTrue(lines[4].startswith("FAIL R-FETCH run"))

    def test_a_bound_line_missing(self):
        m = re.search(rb"^job [0-9]+ eav139_f0p_gpu_000 bound to this PW \([^)]*\)\n", RAW, re.M)
        rc, lines = run(RAW[:m.start()] + RAW[m.end():])
        self.assertTrue(lines[5].startswith("FAIL R-ROSTER run"))
        self.assertEqual(rc, 1)

    def test_a_non_roster_member_with_the_pairs_intact(self):
        # V9: the job pairs match the submit, but one bound line names a member the roster lacks in place of its own
        m = re.search(rb"^(job [0-9]+ eav139_f0p_gpu_000 bound to this PW \(members gpu:)(\S+)( [^)]*\))\n", RAW, re.M)
        rc, lines = run(RAW[:m.start()] + m.group(1) + b"not_a_member" + m.group(3) + b"\n" + RAW[m.end():])
        self.assertTrue(lines[5].startswith("FAIL R-ROSTER run"), lines[5])
        self.assertIn("1 not in the roster", lines[5])

    def test_a_member_bound_twice(self):
        m = re.search(rb"^(job [0-9]+ eav139_f0p_gpu_000 bound to this PW \(members )([^)]*)\)\n", RAW, re.M)
        other = re.search(rb"^job [0-9]+ eav139_f0p_gpu_001 bound to this PW \(members (\S+)", RAW, re.M).group(1)
        line = m.group(1) + m.group(2) + b" " + other + b")\n"
        rc, lines = run(RAW[:m.start()] + line + RAW[m.end():])
        self.assertTrue(lines[5].startswith("FAIL R-ROSTER run"))

    def test_jobids_not_the_submit(self):
        d = Path(tempfile.mkdtemp(prefix="f0pv-sub-"))
        try:
            s = (SUBMIT / "s.out").read_bytes()
            s2 = s.replace(b"EAV139-LOG 63442439 1800 eav139_f0p_gpu_000", b"EAV139-LOG 63442438 1800 eav139_f0p_gpu_000")
            self.assertNotEqual(s, s2)
            (d / "s.out").write_bytes(s2)
            fd = Path(tempfile.mkdtemp(prefix="f0pv-"))
            (fd / "s.out").write_bytes(RAW)
            (fd / "s-rc.txt").write_bytes(b"0\n")
            rc, lines = pv.check(fd, FETCH_SHA, d, pv.sha(s2), REPO)
            shutil.rmtree(fd)
            self.assertTrue(lines[4].startswith("FAIL R-FETCH run"))
            mem = re.search(rb"^job 63442439 eav139_f0p_gpu_000 bound to this PW \(members gpu:(\S+)", RAW, re.M)
            self.assertTrue(any(ln.startswith(f"FAIL R-JOB {mem.group(1).decode()} : job 63442439 is not a "
                                              "submitted pair") for ln in lines))
        finally:
            shutil.rmtree(d)


class Refusals(unittest.TestCase):
    def test_wrong_pins(self):
        d = Path(tempfile.mkdtemp(prefix="f0pv-"))
        try:
            (d / "s.out").write_bytes(RAW)
            (d / "s-rc.txt").write_bytes(b"0\n")
            with self.assertRaises(pv.Refused):
                pv.check(d, "0" * 64, SUBMIT, SUBMIT_SHA, REPO)
            with self.assertRaises(pv.Refused):
                pv.check(d, FETCH_SHA, SUBMIT, "0" * 64, REPO)
        finally:
            shutil.rmtree(d)

    def test_members_table_not_the_submits(self):
        d = Path(tempfile.mkdtemp(prefix="f0pv-repo-"))
        try:
            for rel in (pv.MEMBERS, pv.REFS):
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO / rel, d / rel)
            (d / pv.MEMBERS).write_bytes((d / pv.MEMBERS).read_bytes() + b"\n")
            with self.assertRaises(pv.Refused):
                run(repo=d)
        finally:
            shutil.rmtree(d)

    def test_cli_rc(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self._cli()

    def _cli(self):
        self.assertEqual(pv.main(["--fetch", str(FETCH), "--expect-fetch-sha256", "x", "--submit", str(SUBMIT),
                                  "--expect-submit-sha256", SUBMIT_SHA]), 2)
        self.assertEqual(pv.main(["--fetch", str(FETCH), "--expect-fetch-sha256", "0" * 64, "--submit", str(SUBMIT),
                                  "--expect-submit-sha256", SUBMIT_SHA]), 2)
        self.assertEqual(pv.main(["--fetch", str(FETCH), "--expect-fetch-sha256", FETCH_SHA, "--submit", str(SUBMIT),
                                  "--expect-submit-sha256", SUBMIT_SHA, "--repo", str(REPO)]), 1)


class Pins(unittest.TestCase):
    def test_path_fields_are_the_wrappers(self):
        for w, fields in pv.PATH_FIELDS.items():
            src = (REPO / f"nd-unfolding/ensemble/ens_{w}.py").read_text()
            m = re.search(r"^PATH_FIELDS = (\(.*\))", src, re.M)
            got = tuple(p for p, _ in eval(m.group(1), {})) if m else ()   # noqa: S307 (a tuple literal)
            self.assertEqual(got, fields, w)

    def test_writers_are_the_tables(self):
        self.assertEqual({m["writer"] for m in MEMBERS["members"]}, set(pv.PATH_FIELDS))

    def test_default_repo_is_the_checkout_root(self):
        f = Path(pv.__file__).resolve()
        self.assertEqual(f.relative_to(f.parents[8]).as_posix(), f"{pv.PKG}/gates/f0_preverdict.py")
        self.assertTrue((REPO / pv.MEMBERS).is_file())


if __name__ == "__main__":
    unittest.main()
