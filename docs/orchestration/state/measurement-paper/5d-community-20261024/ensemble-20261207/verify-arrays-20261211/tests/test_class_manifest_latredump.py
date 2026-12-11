#!/usr/bin/env python3
"""Tests of the laterals hook, class_manifest_latredump.py (local; no NERSC). Run: python3 -B tests/test_class_manifest_latredump.py

The PW is §8 run 3's, rebuilt from REAL bytes: the three pinned run records and the twenty done markers come out of
the committed run-3 fetch (lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out; each '== FILE' block is
re-hashed against its header), and the table is the committed lateral-redump-20261209/tables/latredump.json. Products
are not in the fetch, and the hook never reads them (it reads only records and done markers).

* Real: the hook writes ten members and ten witnesses whose (member, reference sha256) pairs ARE the frozen roster's
  laterals rows (RELEASE-MANIFEST.tsv), each attempt main/<E> and each witness repeat/<E>.
* Pins (95243b1c): each pinned file (3 records, the table, and a sample of the 60 endpoint files) changed by one byte,
  replaced by a symlink, a FIFO or a second hard link, or missing refuses (rc 2) without hanging; a symlinked directory
  below the PW refuses; a PW that is not PW_PATH, and another class, refuse. Each test points PW_PATH at its fixture.
* Past the pins: every check of build() gets one corrupted real record, with the hook's pin moved to the corrupted
  bytes (mock), so the refusal comes from that check and not from the pin.
Expected values are computed here from the fetch and the roster, apart from the code under test.
"""
import contextlib
import copy
import csv
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PKG = Path(__file__).resolve().parent.parent
ENS = PKG.parent
sys.path.insert(0, str(PKG))
import class_manifest_latredump as lm  # noqa: E402

LAT = ENS / "lateral-redump-20261209"
FETCH = LAT / "run3-fetch-20261210T204139Z" / "s.out"
TABLE = LAT / "tables" / "latredump.json"
ROSTER = ENS.parent / "release-finegrid-20261207" / "RELEASE-MANIFEST.tsv"
PWN = "ensemble-latredump-20261210b"
PSCRATCH = f"/pscratch/sd/j/josephrb/{PWN}/"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fetch_files() -> dict:
    """rel path in the PW -> bytes, for every '== FILE' block of the run-3 fetch (each re-hashed)."""
    raw = FETCH.read_bytes()
    out = {}
    for m in re.finditer(rb"^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n", raw, re.M):
        b = raw[m.end():m.end() + int(m[3])]
        assert sha(b) == m[2].decode(), m[1]
        p = m[1].decode()
        assert p.startswith(PSCRATCH), p
        out[p[len(PSCRATCH):]] = b
    return out


FILES = fetch_files()
TABLE_BYTES = TABLE.read_bytes()
ENDPOINTS = [e["endpoint"] for e in json.loads(TABLE_BYTES)["endpoints"]]


def roster_laterals() -> dict:
    rows = list(csv.DictReader(io.StringIO(ROSTER.read_text()), delimiter="\t"))
    return {r["file_name"]: r["sha256"] for r in rows if r["ensemble"] == "laterals" and r["content"] == "fine-grid unfold"}


def build_pw(root: Path, edits: dict | None = None) -> Path:
    """Run 3's PW under root: the pinned records, the done markers, the table; edits: rel -> bytes (None drops)."""
    pw = root / PWN
    files = {k: v for k, v in FILES.items() if k in lm.RECORDS or k in lm.ENDPOINT_FILES}
    files[lm.TABLE_REL] = TABLE_BYTES
    for k, v in (edits or {}).items():
        if v is None:
            files.pop(k)
        else:
            files[k] = v
    for rel, b in files.items():
        (pw / rel).parent.mkdir(parents=True, exist_ok=True)
        (pw / rel).write_bytes(b)
    return pw


def run(pw: Path, out: Path, cls="laterals", pw_path=None):
    """the hook on pw, with PW_PATH pointed at pw (the fixture's run-3 PW) unless pw_path names another"""
    so, se = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se), \
            mock.patch.object(lm, "PW_PATH", str(pw_path or pw.resolve())):
        try:
            rc = lm.main(["--pw", str(pw), "--class", cls, "--out", str(out)])
        except SystemExit as e:
            rc = e.code
    return rc, so.getvalue(), se.getvalue()


def tsv_rows(path: Path) -> list:
    lines = [l for l in path.read_text().splitlines() if not l.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


class Constants(unittest.TestCase):
    def test_the_pins_are_the_fetchs_and_the_logins(self):
        heads = dict(re.findall(rf"^== FILE {re.escape(PSCRATCH)}(\S+) sha256=([0-9a-f]{{64}})", FETCH.read_text(), re.M))
        self.assertEqual(lm.RECORDS, {k: heads[k] for k in lm.RECORDS})
        self.assertEqual(lm.TABLE_SHA, sha(TABLE_BYTES))
        login = (LAT / "latredump_login.sh").read_text()
        self.assertIn(lm.TABLE_SHA, login)
        self.assertTrue(lm.TABLE_REL.endswith(TABLE.relative_to(ENS.parents[3]).as_posix()), lm.TABLE_REL)
        self.assertEqual((lm.PW_NAME, lm.CLASS, lm.N_ENDPOINTS), (PWN, "laterals", 10))
        self.assertEqual(len(roster_laterals()), lm.N_ENDPOINTS)
        ends = {k: heads[k] for k in heads if re.fullmatch(r"(main|repeat)/[A-Za-z0-9_]+/(ensemble_data\.done|SHA256SUMS|run\.json)", k)}
        self.assertEqual(len(ends), 60)
        self.assertEqual(lm.ENDPOINT_FILES, ends)
        sacct = FETCH.read_text().split("== sacct ", 1)[1].split("\n== ", 1)[0]
        ids = {r.split("|")[1]: r.split("|")[0] for r in sacct.splitlines() if r.count("|") > 3 and "." not in r.split("|")[0]}
        self.assertEqual(lm.JOBS, (ids["enslat_main"], ids["enslat_repeat"]))
        self.assertEqual(lm.PW_PATH, lm.RECORD_PW)
        self.assertEqual(lm.RECORD_PW, PSCRATCH.rstrip("/"))


class Hook(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name).resolve()
        self.out = self.t / "out"

    def tearDown(self):
        self.tmp.cleanup()

    def test_run_3_gives_the_frozen_roster(self):
        pw = build_pw(self.t)
        rc, so, se = run(pw, self.out)
        self.assertEqual(rc, 0, se)
        man, rep = tsv_rows(self.out / "class-manifest.tsv"), tsv_rows(self.out / "class-repeats.tsv")
        self.assertEqual({r["member"]: r["reference_sha256"] for r in man}, roster_laterals())
        self.assertEqual(len(man), 10)
        table = {e["reference"]["name"]: e["endpoint"] for e in json.loads(TABLE_BYTES)["endpoints"]}
        for r in man:
            e = table[r["member"]]
            self.assertEqual((r["attempt"], r["rejected_attempts"], r["rerun_sha256"]), (f"main/{e}", "-", "-"))
            done = FILES[f"main/{e}/ensemble_data.done"]
            self.assertEqual(r["done_sha256"], sha(done))
            prods = json.loads(done)["products"]
            self.assertEqual(r["product"], f"main/{e}/product/{r['member']}")
            self.assertEqual(r["product_sha256"], prods[f"product/{r['member']}"])
        self.assertEqual(sorted(r["member"] for r in rep), sorted(r["member"] for r in man))
        for r in rep:
            self.assertEqual(r["attempt"], f"repeat/{table[r['member']]}")
        line1, line2 = so.strip().splitlines()
        info = json.loads(line1)
        self.assertEqual((info["members"], info["witnesses"]), (10, 10))
        argv = line2.split()
        self.assertEqual(argv[argv.index("--class") + 1], "laterals")
        self.assertEqual(argv[argv.index("--root") + 1], str(pw))
        self.assertEqual(argv[argv.index("--expect-manifest-sha256") + 1], sha((self.out / "class-manifest.tsv").read_bytes()))

    def test_pinned_files_changed_linked_or_missing_refuse(self):
        sample = [f"main/{ENDPOINTS[0]}/ensemble_data.done", f"repeat/{ENDPOINTS[9]}/run.json",
                  f"main/{ENDPOINTS[4]}/SHA256SUMS"]
        for rel in [*lm.RECORDS, lm.TABLE_REL, *sample]:
            for how in ("byte", "link", "missing", "fifo", "hardlink"):
                with self.subTest(rel=rel, how=how), tempfile.TemporaryDirectory() as d:
                    d = Path(d)
                    real = FILES.get(rel, TABLE_BYTES)
                    if how == "byte":
                        pw = build_pw(d, {rel: real[:-1] + (b" " if real[-1:] != b" " else b"\n")})
                    elif how == "missing":
                        pw = build_pw(d, {rel: None})
                    elif how == "fifo":
                        pw = build_pw(d, {rel: None})
                        (pw / rel).parent.mkdir(parents=True, exist_ok=True)
                        import os
                        os.mkfifo(pw / rel)
                    elif how == "hardlink":
                        pw = build_pw(d)
                        import os
                        os.link(pw / rel, d / "second-link")
                    else:
                        pw = build_pw(d, {rel: None})
                        (d / "copy").write_bytes(real)
                        (pw / rel).parent.mkdir(parents=True, exist_ok=True)
                        (pw / rel).symlink_to(d / "copy")
                    rc, so, se = run(pw, d / "out")
                    self.assertEqual(rc, 2, se)
                    self.assertTrue(se.startswith("STOP"), se)
                    self.assertFalse((d / "out" / "class-manifest.tsv").exists())

    def test_a_symlinked_directory_below_the_pw_refuses(self):
        for top in ("main", "repeat", f"main/{ENDPOINTS[2]}", "deploy"):
            with self.subTest(top=top), tempfile.TemporaryDirectory() as d:
                d = Path(d)
                pw = build_pw(d)
                moved = d / "elsewhere"
                (pw / top).rename(moved)
                (pw / top).symlink_to(moved)
                rc, _, se = run(pw, d / "out")
                self.assertEqual(rc, 2, se)

    def test_a_directory_swapped_for_a_symlink_after_the_pw_opens_refuses(self):
        """ibu-chi read 2 (56350cc6): a parent directory replaced by a symlink to an identical copy AFTER the walk
        began (just before its own open) refuses with rc 2: the component is opened O_NOFOLLOW relative to its
        parent's descriptor, so the identical bytes behind the link are never read. Control: the same wrapper with
        no swap passes."""
        e = ENDPOINTS[3]
        for comp, rel in (("main", "main/main-run.json"), ("repeat", "repeat/c-repeat.json"),
                          (e, f"main/{e}/ensemble_data.done")):
            for swap in (False, True):
                with self.subTest(comp=comp, swap=swap), tempfile.TemporaryDirectory() as d:
                    d = Path(d)
                    pw = build_pw(d)
                    real_open, done = os.open, []

                    def racing_open(path, flags, *a, dir_fd=None, **kw):
                        if swap and not done and path == comp and dir_fd is not None:
                            parent = pw / rel.rsplit("/", 1)[0].rsplit(comp, 1)[0]
                            (parent / comp).rename(d / "copy")
                            (parent / comp).symlink_to(d / "copy")
                            done.append(comp)
                        return real_open(path, flags, *a, dir_fd=dir_fd, **kw)

                    with mock.patch.object(lm.os, "open", racing_open):
                        rc, _, se = run(pw, d / "out")
                    if swap:
                        self.assertEqual(done, [comp])
                        self.assertEqual(rc, 2, se)
                        self.assertTrue(se.startswith("STOP"), se)
                        with mock.patch.object(lm.os, "open", real_open), self.assertRaises(OSError):
                            lm.read_pinned(pw, rel, sha((d / "copy" / rel.split(comp + "/", 1)[1]).read_bytes()))
                    else:
                        self.assertEqual(rc, 0, se)

    def test_a_pw_that_is_not_pw_path_refuses(self):
        pw = build_pw(self.t)
        rc, _, se = run(pw, self.out, pw_path=lm.RECORD_PW)            # the shipped constant: not this fixture
        self.assertEqual(rc, 2, se)
        other = pw.rename(self.t / "ensemble-latredump-20261210a")
        rc, _, se = run(other, self.out, pw_path=pw)
        self.assertEqual(rc, 2, se)
        other.rename(pw)
        for cls in ("universes", "seeds", "Laterals"):
            with self.subTest(cls=cls), mock.patch("sys.stderr", io.StringIO()):
                rc, _, _ = run(pw, self.out, cls)
                self.assertEqual(rc, 2)
        self.assertFalse(self.out.exists())

    def test_an_existing_output_refuses(self):
        pw = build_pw(self.t)
        self.out.mkdir()
        (self.out / "class-manifest.tsv").write_text("x")
        rc, _, se = run(pw, self.out)
        self.assertEqual(rc, 2, se)
        self.assertEqual((self.out / "class-manifest.tsv").read_text(), "x")


def record(rel: str) -> dict:
    return json.loads(FILES[rel])


def dump(d: dict) -> bytes:
    return (json.dumps(d, indent=1, sort_keys=True) + "\n").encode()


class PastThePins(unittest.TestCase):
    """Each build() check, reached with the pin moved to the corrupted record's bytes."""

    def refuses(self, edits: dict):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            raw = {rel: (dump(v) if isinstance(v, dict) else v) for rel, v in edits.items()}
            pw = build_pw(d, raw)
            pins = {rel: sha(b) for rel, b in raw.items() if rel in lm.RECORDS and b is not None}
            epins = {rel: sha(b) for rel, b in raw.items() if rel in lm.ENDPOINT_FILES and b is not None}
            tsha = sha(raw[lm.TABLE_REL]) if lm.TABLE_REL in raw else lm.TABLE_SHA
            with mock.patch.dict(lm.RECORDS, pins), mock.patch.dict(lm.ENDPOINT_FILES, epins), \
                    mock.patch.object(lm, "TABLE_SHA", tsha):
                rc, so, se = run(pw, d / "out")
            self.assertEqual(rc, 2, f"rc {rc}: {se}")
            self.assertTrue(se.startswith("STOP"), se)
            self.assertNotIn("Traceback", se)

    def test_a_reserialised_record_still_passes(self):
        """the control: the same content, new bytes, pins moved: the hook passes (so the refusals below are content)"""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            raw = {rel: dump(record(rel)) for rel in lm.RECORDS}
            raw[lm.TABLE_REL] = dump(json.loads(TABLE_BYTES))
            pw = build_pw(d, raw)
            with mock.patch.dict(lm.RECORDS, {r: sha(raw[r]) for r in lm.RECORDS}), \
                    mock.patch.object(lm, "TABLE_SHA", sha(raw[lm.TABLE_REL])):
                rc, so, se = run(pw, d / "out")
            self.assertEqual(rc, 0, se)

    def test_record_level_refusals(self):
        M, R, C = "main/main-run.json", "repeat/repeat-run.json", "repeat/c-repeat.json"

        def with_(rel, fn):
            d = copy.deepcopy(record(rel))
            fn(d)
            return {rel: d}
        cases = {
            "main pass_all false": with_(M, lambda d: d.update(pass_all=False)),
            "main pass_all truthy 1": with_(M, lambda d: d.update(pass_all=1)),
            "main named repeat": with_(M, lambda d: d.update({"pass": "repeat"})),
            "repeat named main": with_(R, lambda d: d.update({"pass": "main"})),
            "main schema": with_(M, lambda d: d.update(schema="ensemble-arrays-a-run/1")),
            "repeat over another table": with_(R, lambda d: d["table"].update(sha256="0" * 64)),
            "main table path": with_(M, lambda d: d["table"].update(path=d["table"]["path"] + "x")),
            "c-repeat fails": with_(C, lambda d: d.update({"pass": False})),
            "c-repeat schema": with_(C, lambda d: d.update(schema="ensemble-latredump-run/1")),
            "main lacks an endpoint": with_(M, lambda d: d["endpoints"].pop(ENDPOINTS[0])),
            "repeat has an extra endpoint": with_(R, lambda d: d["endpoints"].update(
                X_0=d["endpoints"][ENDPOINTS[0]])),
            "c-repeat lacks an endpoint": with_(C, lambda d: d["endpoints"].pop(ENDPOINTS[-1])),
            "one Slurm job": with_(R, lambda d: d.update(slurm_job=record(M)["slurm_job"])),
            "an unnamed job": with_(M, lambda d: d.update(slurm_job="")),
            "a job not a string": with_(M, lambda d: d.update(slurm_job=62963095)),
            "main names the repeat job": with_(M, lambda d: d.update(slurm_job=lm.JOBS[1])),
            "c-repeat row has no bitwise": with_(C, lambda d: d["endpoints"][ENDPOINTS[1]].pop("bitwise")),
        }
        e = ENDPOINTS[3]
        for rel, key, val in ((M, "step", {"rc": 1}), (R, "step", {"rc": None}), (M, "test_iv", {"pass": False}),
                              (R, "test_iv", {"pass": "true"}), (M, "node", ""), (R, "node", None)):
            cases[f"{rel} {e} {key}={val!r}"] = with_(rel, lambda d, k=key, v=val: d["endpoints"][e].update(
                {k: {**d["endpoints"][e].get(k, {}), **v} if isinstance(v, dict) else v}))
        cases["same node twice"] = with_(R, lambda d: d["endpoints"][e].update(node=record(M)["endpoints"][e]["node"]))
        cases["c-repeat row fails"] = with_(C, lambda d: d["endpoints"][e].update({"pass": False}))
        cases["c-repeat row nodes swapped"] = with_(C, lambda d: d["endpoints"][e].update(nodes=d["endpoints"][e]["nodes"][::-1]))
        cases["c-repeat row jobs differ"] = with_(C, lambda d: d["endpoints"][e].update(jobs=["1", "2"]))
        for what, edits in cases.items():
            with self.subTest(what):
                self.refuses(edits)

    def test_table_level_refusals(self):
        t = json.loads(TABLE_BYTES)

        def tab(fn):
            d = copy.deepcopy(t)
            fn(d)
            return {lm.TABLE_REL: dump(d)}
        cases = {
            "nine endpoints": tab(lambda d: d["endpoints"].pop()),
            "a repeated endpoint": tab(lambda d: d["endpoints"].__setitem__(1, d["endpoints"][0])),
            "an unsafe endpoint name": tab(lambda d: d["endpoints"][0].update(endpoint="../x")),
            "endpoints not a list": tab(lambda d: d.update(endpoints={})),
            "a reference not .npz": tab(lambda d: d["endpoints"][2]["reference"].update(
                name=d["endpoints"][2]["reference"]["name"][:-4] + ".npy")),
            "a reference sha not hex": tab(lambda d: d["endpoints"][2]["reference"].update(sha256="z" * 64)),
            "a reference name unsafe": tab(lambda d: d["endpoints"][2]["reference"].update(name="a/b.npz")),
        }
        for what, edits in cases.items():
            with self.subTest(what):
                self.refuses(edits)

    def test_endpoint_file_refusals(self):
        e = ENDPOINTS[6]

        def js(rel, fn):
            d = json.loads(FILES[rel])
            fn(d)
            return {rel: dump(d)}
        side = lambda d: next(k for k in d["products"] if "ensemble-union" in k)
        col = lambda d: next(k for k in d["products"] if "ensemble-columns" in k)
        cases = {
            "repeat run.json names the main job": js(f"repeat/{e}/run.json", lambda d: d.update(slurm_job=lm.JOBS[0])),
            "main run.json names another node": js(f"main/{e}/run.json", lambda d: d.update(node="nid000001")),
            "main union digest edited": js(f"main/{e}/ensemble_data.done",
                                           lambda d: d["products"].update({side(d): "0" * 64})),
            "repeat column digest edited": js(f"repeat/{e}/ensemble_data.done",
                                              lambda d: d["products"].update({col(d): "1" * 64})),
            "a done marker from another endpoint": {f"main/{e}/ensemble_data.done": FILES[f"main/{ENDPOINTS[7]}/ensemble_data.done"]},
        }
        for what, edits in cases.items():
            with self.subTest(what):
                self.refuses(edits)

    @unittest.expectedFailure
    def test_a_marker_must_name_its_own_run_json_and_sums(self):
        """GAP (reported to ibu-chi, MINOR): a done marker's products["run.json"] and sha256sums_sha256 are not tied to
        the pinned run.json and SHA256SUMS of its own directory, so main's and repeat's markers swapped (pins moved
        with them) pass: C-REPEAT's union/column digests are the same in both passes. Unreachable while the pins are
        the fetch's; this test turns into an unexpected success when the cross-check lands."""
        e = ENDPOINTS[6]
        self.refuses({f"main/{e}/ensemble_data.done": FILES[f"repeat/{e}/ensemble_data.done"],
                      f"repeat/{e}/ensemble_data.done": FILES[f"main/{e}/ensemble_data.done"]})

    def test_a_done_marker_without_one_column_refuses(self):
        rel = f"main/{ENDPOINTS[5]}/ensemble_data.done"
        d = json.loads(FILES[rel])
        d["products"] = {k: v for k, v in d["products"].items() if "ensemble-columns" not in k}
        self.refuses({rel: dump(d)})
        rel = f"repeat/{ENDPOINTS[5]}/ensemble_data.done"
        self.refuses({rel: None})


if __name__ == "__main__":
    unittest.main()
