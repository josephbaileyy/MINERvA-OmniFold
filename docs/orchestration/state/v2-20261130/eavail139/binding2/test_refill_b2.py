#!/usr/bin/env python3
"""The config refill, ready for section 8's records (the director, 2026-12-10: pre-build and test it against the
record SHAPE so it runs as soon as the records land).

The chain under test: section 8's fetch stream -> extract_s8_records.py -> <E>.json committed in REPO ->
make_config_b2.py pilot|prod REPO S8_RECORDS OUTDIR (its own main(), with every bind-time check) -> ten configs the
driver's load_config accepts.

- REAL INPUT: the committed pilot fetch (pilot-run-20261208/fetch-20261209T101112Z/s.out) was printed by the same
  show() as latredump_fetch.sh; every one of its blocks must cut byte-exact against its printed sha256.
- SHAPE: every field make_config_b2.s8_records reads must be one section 8's dump_one writes (read from
  run_latredump.py's source), the table must name the outputs make_config_b2 expects, and section 8's dump directory
  (sbatch --root $PW/dump, run_latredump dumps = root/dumps, run 1's PW: the login at run 1's submit M, which
  section 8's README names, since its run 2 moved to a new PW) must be make_config_b2.S8_DUMPS, and each committed
  record's dumper must have written into it.
- END TO END: synthetic records in that shape (real latunf pins) printed as show() prints them, among other
  blocks, cut, committed into a minimal git repo, and refilled into ten configs.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import b2_fixture  # noqa: E402
import extract_s8_records as ex  # noqa: E402
import make_config_b2 as mk  # noqa: E402

WT = Path(os.environ.get("B2_SRC_REPO") or subprocess.run(
    ["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())
S8 = WT / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/lateral-redump-20261209"
PILOT_FETCH = WT / ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
                    "pilot-run-20261208/fetch-20261209T101112Z/s.out")
REL = "s8rec"


def show(path, body):
    """latredump_fetch.sh's show(): header, the bytes (cat), one newline (echo)."""
    return (f"== FILE {path} sha256={hashlib.sha256(body).hexdigest()} bytes={len(body)}\n").encode() + body + b"\n"


def record_bytes(e, ref, **change):
    r = b2_fixture.s8_record(e, ref[e], hashlib.sha256(f"bkg-{e}".encode()).hexdigest())
    for k, v in change.items():
        r[k] = v
    return (json.dumps(r, indent=1, sort_keys=True) + "\n").encode()        # run_latredump.write_x's form


def stream(recs, extra=b""):
    s = b"host=nid001 start=2026-12-10T00:00:00Z\ndump job 1\n== sacct 1\nJobID|State\n1|COMPLETED\n"
    s += show("/pscratch/sd/j/josephrb/ensemble-latredump-20261209/logs/x.out", b"log line\n== FILE not a header\n")
    for e, b in recs.items():
        s += show(f"{ex.RECORDS}{e}.json", b)
    return s + extra + b"== TAIL dump/logs/x.err\nsome tail\n"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = mk.latunf_refs(str(WT))

    def setUp(self):
        self.td = Path(tempfile.mkdtemp(prefix="e139-refill-"))
        self.addCleanup(shutil.rmtree, self.td, ignore_errors=True)

    def extract(self, data):
        src = self.td / "s.out"
        src.write_bytes(data)
        out = self.td / "recs"
        p = subprocess.run([sys.executable, "-B", str(HERE / "extract_s8_records.py"), str(src), str(out)],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL)
        return p, out

    def good(self):
        return {e: record_bytes(e, self.ref) for e in mk.ENDPOINTS}


class TestRealFetchFormat(Base):
    def test_every_block_of_the_committed_pilot_fetch_cuts_byte_exact(self):
        data = PILOT_FETCH.read_bytes()
        got = ex.blocks(data, "/pscratch/sd/j/josephrb/ensemble-pilot-20261208/")
        self.assertEqual(len(got), data.count(b"\n== FILE ") + data.startswith(b"== FILE "))
        self.assertGreaterEqual(len(got), 6)
        i = data.index(got[0][1]) + 3                       # one byte inside the first block's body
        bad = data[:i] + bytes([data[i] ^ 1]) + data[i + 1:]
        with self.assertRaises(ex.Refused):
            ex.blocks(bad, "/pscratch/sd/j/josephrb/ensemble-pilot-20261208/")


class TestSection8Shape(Base):
    def test_every_field_the_refill_reads_is_one_section_8_writes(self):
        src = (S8 / "run_latredump.py").read_text()
        top = set(re.findall(r'rec\["(\w+)"\]\s*=', src)) | set(re.findall(r'rec\.update\((\w+)=', src))
        top |= set(re.findall(r'"(\w+)":', src[src.index("    rec = {"):src.index("    record = root")]))
        self.assertLessEqual({"endpoint", "verdict", "outputs_sha256", "test_i", "test_ii", "cmd"}, top)
        t1 = src[src.index('rec["test_i"] = {'):src.index('rec["test_ii"] = {')]
        t2 = src[src.index('rec["test_ii"] = {'):src.index('rec["test_iii"] = {')]
        self.assertIn('"pass":', t1)
        self.assertLessEqual({"pin", "new", "equal"}, set(re.findall(r'"(\w+)":', t2)))
        self.assertIn('rec["verdict"] = "PASS" if', src)
        self.assertIn('"--out": str(Path(dumps) / e["dump"]["outputs"][0]), "--out-bkg": str(Path(dumps) / '
                      'e["dump"]["outputs"][1])', src)

    def test_the_table_names_the_outputs_and_pins_the_refill_expects(self):
        t = json.loads((S8 / "tables/latredump.json").read_text())
        self.assertEqual(sorted(x["endpoint"] for x in t["endpoints"]), sorted(mk.ENDPOINTS))
        for x in t["endpoints"]:
            e = x["endpoint"]
            self.assertEqual(x["dump"]["outputs"], [f"lat_{e}.npz", f"lat_{e}_bkg.npz"])
            self.assertEqual(x["dump"]["old_npz_sha256"], self.ref[e], e)    # test_ii's pin is the C-NULL ref

    def test_section_8s_dump_directory_is_make_config_b2s(self):
        src = (S8 / "run_latredump.py").read_text()
        self.assertIn('dumps, logs = root / "dumps", root / "logs"', src)
        self.assertIn('record = root / "records" / f"{a.endpoint}.json"', src)
        sb = (S8 / "sbatch_latredump.sh").read_text()
        self.assertRegex(sb, r'--pass dump [^\n]*--root "\$PW/dump"')
        # Binding 2 reads RUN 1's dumps. Section 8's run 2 moved its login to a new PW (its README, the director's
        # option A) and left the run-1 PW untouched for binding 2. So the PW is run 1's: the login and fetch at run 1's
        # submit M, which the README names, not section 8's current login.
        readme = (S8 / "README.md").read_text()
        m = re.findall(r"^\*\*Run 1\*\* was submitted at M `([0-9a-f]{7,40})`, with `PW=…/([^`/]+)`", readme, re.M)
        self.assertEqual(len(m), 1, "section 8's README must name run 1's submit M and PW exactly once")
        m1, pw1 = m[0]
        rel = S8.relative_to(WT).as_posix()

        def at_m1(name):
            r = subprocess.run(["git", "-C", str(WT), "show", f"{m1}:{rel}/{name}"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            return r.stdout
        login = at_m1("latredump_login.sh")
        pw = re.search(r"^PW=\$P/(\S+)$", login, re.M).group(1)
        p = re.search(r"^P=(\S+)$", login, re.M).group(1)
        self.assertEqual(pw, pw1)
        self.assertEqual(f"{p}/{pw}/dump/dumps", mk.S8_DUMPS)
        fetch = at_m1("latredump_fetch.sh")
        self.assertIn(f"PW={p}/{pw}\n", fetch)
        self.assertIn('"$PW"/dump/records/*.json', fetch)
        self.assertEqual(ex.RECORDS, f"{p}/{pw}/dump/records/")

    def test_the_committed_records_are_run_1s_dumps_in_s8_dumps(self):
        # the checkout's committed records (the mutant runner's copy has none)
        recs = sorted((WT / "docs/orchestration/state/v2-20261130/eavail139/binding2/s8-records").glob("*.json"))
        self.assertEqual(sorted(r.stem for r in recs), sorted(mk.ENDPOINTS))
        for r in recs:
            cmd = json.loads(r.read_text())["cmd"]
            e = r.stem
            for flag, name in (("--out", f"lat_{e}.npz"), ("--out-bkg", f"lat_{e}_bkg.npz")):
                self.assertEqual(cmd.count(flag), 1, (e, flag))
                self.assertEqual(cmd[cmd.index(flag) + 1], f"{mk.S8_DUMPS}/{name}", (e, flag))


class TestExtract(Base):
    def test_ten_records_cut_byte_exact_among_other_blocks(self):
        recs = self.good()
        p, out = self.extract(stream(recs))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(sorted(os.listdir(out)), sorted(f"{e}.json" for e in mk.ENDPOINTS))
        for e in mk.ENDPOINTS:
            self.assertEqual((out / f"{e}.json").read_bytes(), recs[e])

    def assertRefusedNothingWritten(self, data):
        p, out = self.extract(data)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("REFUSED", p.stderr)
        self.assertFalse(os.path.lexists(out))

    def test_a_body_other_than_its_printed_sha_refuses(self):
        recs = self.good()
        data = stream(recs)
        i = data.index(recs[mk.PILOT]) + 5
        self.assertRefusedNothingWritten(data[:i] + bytes([data[i] ^ 1]) + data[i + 1:])

    def test_a_block_without_its_closing_newline_refuses(self):
        recs = self.good()
        e = mk.ENDPOINTS[-1]          # the last block, so the next header still starts a line and is still cut
        blk = show(f"{ex.RECORDS}{e}.json", recs[e])
        data = stream(recs).replace(blk, blk[:-1] + b"X")
        self.assertRefusedNothingWritten(data)

    def test_a_missing_endpoint_refuses(self):
        recs = self.good()
        del recs[mk.ENDPOINTS[-1]]
        self.assertRefusedNothingWritten(stream(recs))

    def test_a_duplicate_record_refuses(self):
        recs = self.good()
        e = mk.ENDPOINTS[0]
        self.assertRefusedNothingWritten(stream(recs, show(f"{ex.RECORDS}{e}.json", recs[e])))

    def test_a_record_for_another_endpoint_refuses(self):
        self.assertRefusedNothingWritten(stream(self.good(), show(f"{ex.RECORDS}Other_0.json", b"{}\n")))

    def test_an_unread_record_refuses(self):
        recs = self.good()
        del recs[mk.PILOT]
        self.assertRefusedNothingWritten(stream(recs, f"== FILE {ex.RECORDS}{mk.PILOT}.json sha256=UNREAD bytes=3\n"
                                                      f"{{}}\n\n".encode()))

    def test_a_fetch_error_on_a_record_refuses(self):
        self.assertRefusedNothingWritten(stream(self.good(), f"FETCH-ERROR cat {ex.RECORDS}{mk.PILOT}.json\n".encode()))


class TestRefill(Base):
    """make_config_b2.py's own main() on the cut records, committed in a minimal git repo."""

    def repo_with(self, recs):
        repo = self.td / "repo"
        files = [mk.PROTECTED_JSON, mk.ACTIVE, mk.LATUNF, mk.STEP0, mk.MP2] + mk.closure(str(WT), mk.ROOTS_M)
        for rel in files:
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(WT / rel, repo / rel)
        p, out = self.extract(stream(recs))
        self.assertEqual(p.returncode, 0, p.stderr)
        shutil.copytree(out, repo / REL)
        g = ["git", "-c", "user.name=t", "-c", "user.email=t@t.invalid", "-C", str(repo)]
        for c in (["init", "-q"], ["add", "-A"], ["commit", "-q", "--no-verify", "-m", "fixture"]):
            subprocess.run(g + c, check=True, capture_output=True)
        return repo

    def make(self, repo, mode):
        out = self.td / f"cfg-{mode}"
        p = subprocess.run([sys.executable, "-B", str(HERE / "make_config_b2.py"), mode, str(repo), REL, str(out)],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL)
        return p, out

    def test_the_cut_records_refill_ten_configs_the_driver_loads(self):
        recs = self.good()
        repo = self.repo_with(recs)
        import eavail139_b2_job as job
        n = 0
        for mode in ("pilot", "prod"):
            p, out = self.make(repo, mode)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            for f in sorted(out.glob("config-*.json")):
                cfg = job.load_config(str(f))
                e = cfg["endpoint"]
                st = {s["name"]: s for s in cfg["steps"]}
                r = json.loads(recs[e])
                self.assertEqual(st[f"consume-npz-{e}"]["sha256"], r["outputs_sha256"][f"lat_{e}.npz"])
                self.assertEqual(st[f"consume-bkg-{e}"]["sha256"], r["outputs_sha256"][f"lat_{e}_bkg.npz"])
                self.assertEqual(st[f"cnull-{e}"]["expect_sha256"], self.ref[e])
                self.assertEqual(cfg["records"]["s8"], {f"{REL}/{e}.json": hashlib.sha256(recs[e]).hexdigest()})
                self.assertNotIn("deploy_hist", cfg)
                self.assertEqual(st[f"consume-npz-{e}"]["src"], f"{mk.S8_DUMPS}/lat_{e}.npz")
                n += 1
        self.assertEqual(n, 10)

    def test_a_cut_record_that_fails_the_bind_time_c_null_refuses_the_refill(self):
        recs = self.good()
        e = mk.ENDPOINTS[2]
        r = json.loads(recs[e])
        r["test_ii"]["equal"] = False
        recs[e] = (json.dumps(r, indent=1, sort_keys=True) + "\n").encode()
        repo = self.repo_with(recs)
        p, out = self.make(repo, "prod")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("BIND-TIME C-NULL", p.stdout + p.stderr)
        self.assertFalse(os.path.lexists(out))


if __name__ == "__main__":
    unittest.main()
