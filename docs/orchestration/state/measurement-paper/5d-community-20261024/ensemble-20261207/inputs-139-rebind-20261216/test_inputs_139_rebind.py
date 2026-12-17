"""Tests of make_inputs_139_rebind.py: stage 2's admission of stage 1's fetch, and the manifest it builds.

The stage-1 fetch is not committed yet, so the build is exercised on a SYNTHETIC fetch in fetch_rebind.sh's format,
made from the REAL committed stage-1 table; every receipt, the table and inputs-139.json are the committed blobs.

    python3 -m unittest test_inputs_139_rebind      (from this directory, inside the repository)
"""
import hashlib
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("make_inputs_139_rebind", HERE / "make_inputs_139_rebind.py")
mk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mk)
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True,
                           text=True, check=True).stdout.strip())
sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
import ensemble_common as common  # noqa: E402

PW = "ensemble-rebind139-20261217T061000Z"
FETCH = f"{mk.STAGE1}/fetch-20261217T084658Z/s.out"
JOB = "63400001"
#: the rebind tool's blob digest, as stage 1's driver pins it at its M (read 1 of the rebind classes: a literal here, not
#: the module under test's own reading)
TOOL_SHA = "2398410e6d29c8b282540e1694f581fea63de8fc8da2155b450ba6001c861207"


def table():
    return json.loads(mk.show("HEAD", mk.REBIND_TABLE, mk.REBIND_TABLE_SHA))


def fake_sha(E):
    return hashlib.sha256(f"rebound {E}".encode()).hexdigest()


def make_fetch(t, *, pw=PW, run_edit=None, sums_edit=None, rec_edit=None, tout_edit=None, man_edit=None,
               sacct=None, end="end=2026-12-17T07:00:09Z rc=0", extra_pre=(), extra_line=None, dup=False):
    """fetch_rebind.sh's output for a PASSING stage-1 run of table ``t``; each *_edit mutates one part."""
    eps = []
    for ep in t["endpoints"]:
        E = ep["endpoint"]
        eps.append({"endpoint": E, "out": ep["out"], "out_sha256": fake_sha(E), "bytes": 1000 + len(E), "seconds": 9.5})
    sums = "".join(f"{x['out_sha256']}  {x['out']}\n" for x in eps)
    if sums_edit:
        sums = sums_edit(sums)
    run = {"schema": mk.RUN_SCHEMA, "pass": "run", "verdict": "PASS", "table_sha256": mk.REBIND_TABLE_SHA,
           "tool_sha256": TOOL_SHA, "wrapper_head": mk.STAGE1_M, "slurm_job": JOB,
           "versions": {"python": "3.11.9", "numpy": "1.26.4", "zlib": "1.2.13"},
           "sums_sha256": hashlib.sha256(sums.encode()).hexdigest(), "endpoints": eps}
    if run_edit:
        run_edit(run)
    files = [("job-63400001.out", b"rebind job log\n"), ("login.log", b"login\n"),
             ("out/run.json", (json.dumps(run, indent=1, sort_keys=True) + "\n").encode()),
             ("out/SHA256SUMS", sums.encode())]
    man = {}
    for x in eps:
        E = x["endpoint"]
        body = {"out": f"{mk.PS}{pw}/out/{x['out']}", "out_sha256": x["out_sha256"], "bkg_sha256": "0" * 64}
        rec = {"endpoint": E, "argv": ["-I"], "rc": 0, "seconds": 9.5, "out": x["out"], "out_sha256": x["out_sha256"],
               "bytes": x["bytes"], "tool": dict(body)}
        tout = json.dumps(body) + "\n"
        if rec_edit:
            rec_edit(E, rec)
        if tout_edit:
            tout = tout_edit(E, tout)
        files.append((f"out/records/{E}.json", (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode()))
        files.append((f"out/{E}/rebind.out", tout.encode()))
        man[f"out/{x['out']}"] = (x["out_sha256"], x["bytes"])
    if man_edit:
        man_edit(man)
    if dup:
        files.append(files[2])
    lines = [f"host=login31 start=2026-12-17T07:00:00Z PW={mk.PS}{pw}", f"rebind job {JOB}", f"== sacct {JOB}",
             "JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES"]
    lines += sacct if sacct is not None else [
        f"{JOB}|ensrbd_lat|COMPLETED|0:0|2026-12-17T06:10:00|2026-12-17T06:14:00|240|nid001||billing=1",
        f"{JOB}.batch|batch|COMPLETED|0:0|2026-12-17T06:10:00|2026-12-17T06:14:00|240|nid001|1G|cpu=128",
        f"{JOB}.extern|extern|RUNNING|0:0|2026-12-17T06:10:00|Unknown|240|nid001||cpu=128"]
    lines += list(extra_pre)
    out = ("\n".join(lines) + "\n").encode()
    for rel, body in files:
        out += f"== FILE {rel} sha256={hashlib.sha256(body).hexdigest()} bytes={len(body)}\n".encode() + body + b"\n"
    if extra_line:
        out += extra_line.encode() + b"\n"
    out += b"== MANIFEST (every file under PW except deploy/; sha256 and size; the npz outputs by digest only)\n"
    for rel, (h, n) in sorted(man.items()):
        out += f"{h}\t{n}\t{rel}\n".encode()
    return out + end.encode() + b"\n"


def build_with(raw, overrides=None):
    """build() with the fetch blob (and any ``overrides`` {rel: bytes}) served in place of HEAD's."""
    real = mk.show
    blobs = {FETCH: raw, **(overrides or {})}

    def show(rev, rel, want=None):
        if rel in blobs:
            b = blobs[rel]
            if want is not None and hashlib.sha256(b).hexdigest() != want:
                raise mk.Refused(f"{rel} at {rev} is not {want}")
            return b
        return real(rev, rel, want)
    with mock.patch.object(mk, "show", show):
        return mk.build("HEAD", FETCH, hashlib.sha256(raw).hexdigest())


class Admission(unittest.TestCase):
    def setUp(self):
        self.t = table()

    def admit(self, raw):
        return mk.admit(raw, self.t, mk.REBIND_TABLE_SHA, TOOL_SHA)

    def refuses(self, raw, word):
        with self.assertRaises(mk.Refused) as cm:
            self.admit(raw)
        self.assertIn(word, str(cm.exception))

    def test_a_passing_fetch_gives_the_13_digests(self):
        pw, got = self.admit(make_fetch(self.t))
        self.assertEqual(pw, PW)
        self.assertEqual([*got], [ep["endpoint"] for ep in self.t["endpoints"]])
        self.assertEqual(got["PC"][0], fake_sha("PC"))

    def test_sacct_not_completed_refuses(self):
        rows = [f"{JOB}|ensrbd_lat|FAILED|1:0|a|b|1|n||x", f"{JOB}.batch|batch|FAILED|1:0|a|b|1|n|1G|x"]
        self.refuses(make_fetch(self.t, sacct=rows), "not COMPLETED 0:0")

    def test_a_failed_step_refuses_and_only_extern_may_lag(self):
        rows = [f"{JOB}|ensrbd_lat|COMPLETED|0:0|a|b|1|n||x", f"{JOB}.batch|batch|CANCELLED|0:15|a|b|1|n|1G|x"]
        self.refuses(make_fetch(self.t, sacct=rows), "not COMPLETED 0:0")

    def test_another_jobs_sacct_row_refuses(self):
        rows = [f"{JOB}|ensrbd_lat|COMPLETED|0:0|a|b|1|n||x", "99|other|COMPLETED|0:0|a|b|1|n||x"]
        self.refuses(make_fetch(self.t, sacct=rows), "not one of the rebind job's")

    def test_another_job_name_refuses(self):
        rows = [f"{JOB}|ensrbd_xxx|COMPLETED|0:0|a|b|1|n||x"]
        self.refuses(make_fetch(self.t, sacct=rows), "single top-level ensrbd_lat")

    def test_each_run_json_field_is_checked(self):
        for k, v in (("verdict", "FAIL"), ("pass", "preflight"), ("wrapper_head", "0" * 40), ("tool_sha256", "1" * 64),
                     ("table_sha256", "2" * 64), ("sums_sha256", "3" * 64), ("schema", "x/1")):
            with self.subTest(k=k):
                self.refuses(make_fetch(self.t, run_edit=lambda r, k=k, v=v: r.__setitem__(k, v)), "out/run.json")

    def test_run_json_endpoint_disagreeing_with_the_table_refuses(self):
        def edit(r):
            r["endpoints"][3]["out"] = "X/lat_X_bkg.npz"
        self.refuses(make_fetch(self.t, run_edit=edit), "not the table's")

    def test_a_sums_row_that_differs_refuses(self):
        def edit(s):
            rows = s.split("\n")
            rows[5] = "f" * 64 + rows[5][64:]
            return "\n".join(rows)
        self.refuses(make_fetch(self.t, sums_edit=edit), "SHA256SUMS's row")

    def test_a_record_not_rc0_refuses(self):
        self.refuses(make_fetch(self.t, rec_edit=lambda E, r: r.__setitem__("rc", 1) if E == "PB" else None),
                     "records/PB.json")

    def test_a_record_with_another_size_refuses(self):
        self.refuses(make_fetch(self.t, rec_edit=lambda E, r: r.__setitem__("bytes", 1) if E == "PA" else None),
                     "records/PA.json")

    def test_the_tool_output_must_be_one_line_naming_the_pw_path(self):
        cases = (lambda E, s: s + "{}\n", lambda E, s: s.replace(PW, "ensemble-rebind139-20991231T000000Z"),
                 lambda E, s: s.replace(fake_sha(E), "e" * 64))
        for i, f in enumerate(cases):
            with self.subTest(i=i):
                self.refuses(make_fetch(self.t, tout_edit=lambda E, s, f=f: f(E, s) if E == "MuonResolution_1" else s),
                             "rebind.out")

    def test_a_manifest_row_that_differs_refuses(self):
        def edit(m):
            k = sorted(m)[0]
            m[k] = (m[k][0], m[k][1] + 1)
        self.refuses(make_fetch(self.t, man_edit=edit), "MANIFEST row")

    def test_a_fetch_error_or_skip_or_bad_end_refuses(self):
        self.refuses(make_fetch(self.t, extra_line="FETCH-ERROR cat out/x"), "printed")
        self.refuses(make_fetch(self.t, extra_line="== SKIPPED out/x (not a plain file)"), "printed")
        self.refuses(make_fetch(self.t, end="end=2026-12-17T07:00:09Z rc=3"), "rc=0")

    def test_a_line_between_blocks_or_a_repeated_block_refuses(self):
        self.refuses(make_fetch(self.t, extra_line="stray"), "outside any block")
        self.refuses(make_fetch(self.t, dup=True), "printed twice")

    def test_a_pw_that_is_not_a_rebind_pw_refuses(self):
        self.refuses(make_fetch(self.t, pw="ensemble-arraysa-setA-20261217T061000Z"), "names no rebind139 PW")


class Build(unittest.TestCase):
    def setUp(self):
        self.raw = make_fetch(table())

    def test_the_tool_digest_is_the_one_stage_1s_driver_pins_at_its_m(self):
        self.assertEqual(mk.tool_sha(mk.STAGE1_M), TOOL_SHA)

    def test_the_manifest_has_26_entries_each_receipt_holding_its_sha(self):
        doc = build_with(self.raw)
        raw = mk.dump(doc).encode()
        entries = common.input_manifest(raw, "139")       # the wrapper's own reader accepts it
        self.assertEqual(len(entries), 26)
        for e in entries:                                 # the wrapper's check_receipts rule, on the committed blobs
            blob = self.raw if e["receipt"] == FETCH else mk.show("HEAD", e["receipt"])
            self.assertIn(e["sha256"].encode(), blob, e["name"])
        t = table()
        for ep in t["endpoints"]:
            mine = [e for e in entries if e["name"] == ep["patched"]["path"][len(mk.PS):]]
            self.assertEqual([e["sha256"] for e in mine], [ep["patched"]["sha256"]])
            want = (mk.LEDGER if ep["endpoint"] in mk.MINOS else ep["receipt"] if ep["endpoint"] in mk.PERIODS
                    else ep["receipt"].replace("/steps.json", "/SHA256SUMS"))
            self.assertEqual(mine[0]["receipt"], want)
            bkg = [e for e in entries if e["name"] == f"{PW}/out/{ep['out']}"]
            self.assertEqual([(e["sha256"], e["receipt"]) for e in bkg], [(fake_sha(ep["endpoint"]), FETCH)])

    def test_each_read_matches_exactly_one_entry(self):
        entries = build_with(self.raw)["inputs"]
        for e in entries:
            self.assertEqual(common.match_input(mk.PS + e["name"], entries), e)

    def test_a_receipt_that_does_not_hold_its_sha_refuses(self):
        """Each receipt kind: a binding-2 SHA256SUMS, the release ledger, U-B's steps.json, and the fetch."""
        t = {ep["endpoint"]: ep for ep in table()["endpoints"]}
        sums = t["BeamAngleY_0"]["receipt"].replace("/steps.json", "/SHA256SUMS")
        cases = {sums: t["BeamAngleY_0"]["patched"]["sha256"], mk.LEDGER: t["Muon_Energy_MINOS_1"]["patched"]["sha256"],
                 t["PB"]["receipt"]: t["PB"]["patched"]["sha256"]}
        for rel, sha in cases.items():
            with self.subTest(rel=rel):
                blob = mk.show("HEAD", rel).replace(sha.encode(), b"0" * 64)
                with self.assertRaises(mk.Refused):
                    build_with(self.raw, {rel: blob})

    def test_a_withheld_minos_band_refuses(self):
        blob = mk.show("HEAD", mk.LEDGER) + b"Muon_Energy_MINOS_0  WITHHELD  " + \
            table()["endpoints"][8]["patched"]["sha256"].encode() + b"  x  y\n"
        with self.assertRaises(mk.Refused) as cm:
            build_with(self.raw, {mk.LEDGER: blob})
        self.assertIn("not RELEASED", str(cm.exception))

    def test_a_fetch_digest_absent_from_its_receipt_refuses(self):
        """build() re-reads every receipt at the end (check_receipts): a fetch blob without a pin refuses."""
        real = mk.admit
        with mock.patch.object(mk, "admit", lambda *a: (lambda pw, d: (pw, {**d, "PA": ("9" * 64, 1)}))(*real(*a))):
            with self.assertRaises(mk.Refused) as cm:
                build_with(self.raw)
        self.assertIn("does not hold", str(cm.exception))

    def test_a_changed_inputs_139_refuses(self):
        blob = mk.show("HEAD", mk.INPUTS139) + b" "
        with self.assertRaises(mk.Refused) as cm:
            build_with(self.raw, {mk.INPUTS139: blob})
        self.assertIn("inputs-139.json", str(cm.exception))

    def test_inputs_139_is_byte_identical(self):
        """The ruling: inputs-139.json is unchanged (its committed bytes and the working copy are the pinned ones)."""
        self.assertEqual(hashlib.sha256((REPO / mk.INPUTS139).read_bytes()).hexdigest(), mk.INPUTS139_SHA)
        self.assertEqual(hashlib.sha256(mk.show("HEAD", mk.INPUTS139)).hexdigest(), mk.INPUTS139_SHA)

    def test_another_table_or_fetch_path_refuses(self):
        with self.assertRaises(mk.Refused):
            mk.build("HEAD", f"{mk.ENS}/arrays-a-20261210/x/s.out", "0" * 64)
        real = mk.show("HEAD", mk.REBIND_TABLE)
        with self.assertRaises(mk.Refused):
            build_with(self.raw, {mk.REBIND_TABLE: real + b"\n"})


#: stage 1's COMMITTED fetch (its repo path and sha256), the receipt of the 13 rebound backgrounds
LANDED_FETCH = f"{mk.STAGE1}/fetch-20261217T084658Z/s.out"
LANDED_FETCH_SHA256 = "e4fff98783dfd2d7f2f1aae01d16388ad643373dc437297de82e8bc96068af65"


class Landed(unittest.TestCase):
    def test_the_committed_manifest_is_the_build_of_the_committed_fetch(self):
        """The manifest is committed only with stage 1's fetch, and --check rebuilds it byte for byte at HEAD."""
        self.assertTrue(mk.OUT.exists())
        r = subprocess.run([sys.executable, "-B", str(HERE / "make_inputs_139_rebind.py"), "--fetch", LANDED_FETCH,
                            "--fetch-sha256", LANDED_FETCH_SHA256, "--check"], capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, cwd=HERE)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "CHECK OK"), r.stderr)


if __name__ == "__main__":
    unittest.main()
