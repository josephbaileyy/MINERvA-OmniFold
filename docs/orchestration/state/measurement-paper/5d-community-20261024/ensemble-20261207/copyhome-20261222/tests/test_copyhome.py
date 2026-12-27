#!/usr/bin/env python3
"""Tests of copyhome-20261222 (local; no NERSC; one test needs numpy and is skipped without it).   python3 -B tests/test_copyhome.py [-v]

The remote script runs on synthetic files at the real relative paths, with only the /pscratch root and the pins rewritten."""
import ast
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
REPO = PKG.parents[6]
sys.path[:0] = [str(PKG), str(REPO / "docs/orchestration/fleet-power")]
import fleet_test_support as fts  # noqa: E402
import mk_grid_edges as G  # noqa: E402
import unpack as U  # noqa: E402
import unpack_calib4 as C  # noqa: E402
import unpack_covcmptape as T  # noqa: E402
import unpack_events139 as E  # noqa: E402
import unpack_results139 as R  # noqa: E402

TOKEN = "ACK-COV2D-T1"
PW = "gencmp139-20261222T060000Z"


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Pins(unittest.TestCase):
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "mk_copyhome.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_sets(self):
        rows = [ln.split("\t") for ln in (PKG / "files.tsv").read_text().splitlines()]
        n = {w: (sum(r[0] == w for r in rows), sum(int(r[2]) for r in rows if r[0] == w)) for w in ("ms139", "closure", "central", "pool", "native", "ptruth", "carbon135")}
        self.assertEqual((n["ms139"], n["closure"][0], n["central"]), ((36, 5942216), 224, (3, 131399136 + 1215420643 + 646600)))
        self.assertEqual(n["pool"], (6, 1596996224))
        self.assertEqual(n["native"], (276, 2898698925))
        self.assertEqual(n["ptruth"], (4, 224605 + 217872 + 212053 + 205048))
        self.assertEqual(n["carbon135"], (5, 3 * 1587288 + 1587280 + 1587284))
        second = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/gencmp-e/INPUTS.sha256"
        listed = {p: s for s, p in (ln.split("  ", 1) for ln in second.read_text().splitlines() if "/b/out/nuwro_C12_ana_s" in ln)}
        self.assertEqual({f"/pscratch/sd/j/josephrb/{r[3]}": r[1] for r in rows if r[0] == "carbon135"}, listed)      # a second record of the pins
        self.assertEqual({Path(r[3]).name: r[1][:8] for r in rows if r[0] == "ptruth"},
                         {"truth_ALL.npz": "31f7fb97", "truth_PA.npz": "6db8c577", "truth_PB.npz": "29db5375", "truth_PC.npz": "80a9412f"})
        self.assertEqual({(r[0], Path(r[3]).name) for r in rows if r[1] == "-"}, {("native", "nuwro.root")})      # no other file goes without a sha256
        self.assertEqual(sum(r[1] == "-" for r in rows), 138)
        self.assertEqual({(r[0], Path(r[3]).name) for r in rows if r[2] == "-"}, {("run5a", "playlist_term.npz"), ("period2d", "xsec.root")})      # no other file goes without a size
        new = {w: [(r[3], r[1][:8], r[2]) for r in rows if r[0] == w] for w in ("dnrepeat", "run5a")}
        self.assertEqual(new["dnrepeat"], [("ibu1-20261022/run/products/D_N.npz", "a160dbea", "17305"),
                                           ("ensemble-refree-leg-20261211/repeat/r1/product/data_b-_j-.npz", "a6ddba5b", "95584")])
        self.assertEqual(new["run5a"], [("ensemble-refree-leg-20261211/main/r1/product/data_b-_j-.npz", "91a5ae1c", "95589"),
                                        ("tmp-playlist-term-20261016/out/playlist_term.npz", "c1723cb5", "-"), ("s1-20261024/s1_assembly.npz", "db000707", "119273"),
                                        ("cresp-20261026/out/cresp.npz", "4d8b5797", "12952"), ("s5p-20260926/gen5d/mnvtune_v1_xsec5d.npz", "bf7bd278", "224713")])
        second = json.loads((REPO / "docs/orchestration/state/2d-closeout/playlist-term/recompute/runs_sha.json").read_text())      # a second record of the pins
        p2 = {f"/pscratch/sd/j/josephrb/{r[3]}": r[1] for r in rows if r[0] == "period2d"}
        self.assertEqual((len(p2), p2), (36, {p: second[p] for p in p2}))
        v2 = [r for r in rows if r[0] == "v2members"]
        self.assertEqual((len(v2), sum(int(r[2]) for r in v2)), (630, 234040188))
        for cls, n, size, fetch in (("setA139", 50, 37146418, "setA139-fetch-20261222T104103Z/s.out"), ("universes139", 175, 130031560, "fetch-20261221T172333Z/s.out.txt"),
                                    ("seeds139", 80, 59436930, "fetch-20261220T020920Z/s.out"), ("laterals139", 10, 7425280, "fetch-20261218T152426Z/s.out")):
            r = [x for x in v2 if x[3].startswith(f"ensemble-arraysa-{cls}-")]
            stems = {Path(x[3]).name.removesuffix(".npz").removesuffix(".union") for x in r}
            self.assertEqual((len(r), len(stems), sum(int(x[2]) for x in r)), (2 * n, n, size))
            self.assertTrue(all("/main/task-" in x[3] and "/ensemble-columns/" not in x[3] for x in r))
            log = (PKG.parent / "arrays-a-run-20261211" / fetch).read_text().split("\n== MANIFEST ")[0]     # a second record: the jobs hashed their own files
            second = {p: s for s, p in re.findall(r"^([0-9a-f]{64})  /pscratch/sd/j/josephrb/(\S+)$", log, re.M)}
            self.assertEqual({x[3]: x[1] for x in r}, {x[3]: second.get(x[3]) for x in r})
        v2a = [r for r in rows if r[0] == "v2added"]
        self.assertEqual(len(v2a), 28)
        run = PKG.parent / "arrays-a-run-20261211"
        for cls, n, fetch in (("cresp139", 11, "fetch-20261222T065228Z/s.out.txt"), ("periods139", 3, "fetch-20261219T130251Z/s.out")):
            r = {x[3]: x[1] for x in v2a if x[3].startswith(f"ensemble-arraysa-{cls}-")}
            log = (run / fetch).read_text().split("\n== MANIFEST ")[0]             # the jobs hashed their own files
            second = {p: s for s, p in re.findall(r"^([0-9a-f]{64})  /pscratch/sd/j/josephrb/(\S+)$", log, re.M)}
            self.assertEqual((len(r), r), (2 * n, {p: second.get(p) for p in r}))
            self.assertTrue(all("/main/task-" in p and "_b-_j-/product/" in p and "/ensemble-columns/" not in p for p in r))
        record = (PKG.parent / "cresp-hook-20261222/out/cresp139-hook-20261222T070426Z/s.out.txt").read_text()
        head, *body = [ln.split("\t") for ln in record[record.index("# ensemble-class-manifest/2\n"):].splitlines()[1:13]]
        third = {m[head.index(k)]: m[head.index(k + "_sha256")] for m in body for k in ("product", "side")}      # the accepted class's manifest
        self.assertEqual({x[3].split("/", 1)[1]: x[1] for x in v2a if "-cresp139-" in x[3]}, third)
        declared = (REPO / "docs/orchestration/state/v2-20261130/v2-projection-20261222/DECLARATION.md").read_text()      # the projection's own pins
        v1 = {Path(r[3]).name: (r[1], int(r[2])) for r in rows if r[0] == "v1replay"}
        self.assertEqual({k: n for k, (_, n) in v1.items()}, {"weights.npz": 1741008257, "constants.npz": 2971114, "constants.json": 2603})
        for name, (s, _) in v1.items():
            self.assertIn(f"`{name}` `{s}`", declared)
        self.assertTrue(all(r[3].startswith("evw5d-20261125-r2/evw5d/") for r in rows if r[0] == "v1replay"))
        uc = [r for r in rows if r[0] == "u1c"]
        self.assertEqual((len(uc), sum(int(r[2]) for r in uc), len({r[3].split("/")[1] for r in uc})), (272, 408081137, 24))
        rec = REPO / "docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-uc-20261209"
        self.assertEqual({f"{r[1]}  {r[2]}  ./out/{r[3].removeprefix('eav139-u1c/')}" for r in uc}, set((rec / "npz.manifest.txt").read_text().splitlines()[1:]))
        o3 = {r[3]: (r[1], int(r[2])) for r in rows if r[0] == "order3"}
        self.assertEqual((len(o3), sum(n for _, n in o3.values())), (14, 18425382 + 21414 + 23748))
        # a second record: order 3's own receipt
        rec = (REPO / "docs/orchestration/state/v2-20261130/eavail139/binding-order3/receipts/fetch-r11-20261217T182447Z/out/order3-receipt.json.txt").read_text()
        own = {x["path"].removeprefix("/pscratch/sd/j/josephrb/"): (x["sha256"], x["bytes"]) for x in json.loads(rec)["products"]}
        self.assertEqual({p: v for p, v in o3.items() if not p.endswith("/phi_t.json")}, own)      # it lists no phi_t.json
        rep = {r[3]: r[1] for r in rows if r[0] == "periods139r"}
        self.assertEqual({Path(p).name for p in rep}, {f"5b_{P}_b{b}_j-.npz" for P, first in (("PA", 1001), ("PB", 2001), ("PC", 3001)) for b in range(first, first + 10)})      # fd_ct_periods.BOOT
        self.assertTrue(all(p.startswith("ensemble-arraysa-periods139r-20261222T215543Z/main/task-") and "/ensemble-" not in p.split("/", 1)[1] for p in rep))
        log = (run / "periods139r-fetch-20261222T224350Z/s.out").read_text().split("\n== MANIFEST ")[0]             # the jobs hashed their own files
        second = {p: s for s, p in re.findall(r"^([0-9a-f]{64})  /pscratch/sd/j/josephrb/(\S+)$", log, re.M)}
        self.assertEqual((len(rep), rep), (30, {p: second.get(p) for p in rep}))
        self.assertEqual([r[1:] for r in rows if r[0] == "tunes139"], [                             # the two digests that the coverage programs pin
            ["dd07a7fbc601d548f9712c14d63851ec5f4e31edc2bbe389adff769d526030ea", "541906", "tunes139-20261223T022822Z/out/prep/bridged/genie_v3_ar23.json"],
            ["c38a853aeb1fbed00d345e399df5f23557c79cca78611feb13bfe9e52ec6b0e1", "543993", "tunes139-20261223T022822Z/out/prep/bridged/genie_v3_g18.json"]])
        jan = {r[3]: (r[1], int(r[2])) for r in rows if r[0] == "jan4"}
        run = json.loads((REPO / "docs/orchestration/state/2d-closeout/evw2d-20261124/receipts/run-20261126/post/out/run.json").read_text())      # second records of the pins
        config = (REPO / "nd-unfolding/pv-ladder/config.json").read_text()
        self.assertEqual([(p, n) for p, (_, n) in jan.items()], [("evw2d-20261126/out/weights.npz", 1182583158), *(
            (f"s5p-20260926/gen5d_fluxfix/{x}", n) for x, n in (("genie_mec_xsec5d_full.npz", 1632624), ("nuwro_cv_xsec5d_full.npz", 1637412), ("gibuu_cv_xsec5d_fluxfix.npz", 1720180)))])
        self.assertIn(f'"weights.npz": "{jan["evw2d-20261126/out/weights.npz"][0]}"', json.dumps(run))
        self.assertTrue(all(s in config for p, (s, _) in jan.items() if "gen5d_fluxfix" in p))
        c = {Path(r[3]).name: r[1][:8] for r in rows if r[0] == "central"}
        self.assertEqual(c, {"data_b-_j-.w.npz": "db5882b8", "of_inputs_5d_v2.table.npz": "a207d63b", "data_b-_j-.union.npz": "72568b59"})


class Copy(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.root = self.d / "ps"
        self.src = (PKG / "fetch_remote.sh").read_text().replace("P=/pscratch/sd/j/josephrb\n", f"P={self.root}\n")
        out = []
        for i, ln in enumerate((PKG / "files.tsv").read_text().splitlines()):
            w, s, n, p = ln.split("\t")
            body = b"file %d" % i
            self.put(p, body)
            new = "\t".join((w, "-" if s == "-" else sha(body), "-" if n == "-" else str(len(body)), p))
            assert self.src.count(ln + "\n") == 1
            self.src = self.src.replace(ln + "\n", new + "\n")
            out.append(new)
        self.rows = [ln.split("\t") for ln in out]
        (self.d / "pkg").mkdir()
        (self.d / "pkg/files.tsv").write_text("\n".join(out) + "\n")
        p = mock.patch.object(U, "HERE", self.d / "pkg")
        p.start()
        self.addCleanup(p.stop)

    def put(self, p, body):
        (self.root / p).parent.mkdir(parents=True, exist_ok=True)
        (self.root / p).write_bytes(body)

    def job(self, n=33):
        names = [f"a{i}.npz" for i in range(n)] + ["rebuild.json"]
        for x in names:
            self.put(f"{PW}/out/{x}", x.encode())
        text = "".join(f"{sha(x.encode())}  {x}\n" for x in names)
        self.put(f"{PW}/out.sha256", text.encode())
        return sha(text.encode())

    def fetch(self, *argv):
        before = {q: q.lstat().st_mtime_ns for q in self.root.rglob("*")}
        r = subprocess.run(["bash", "-s", *argv], input=self.src.encode(), capture_output=True, timeout=300)
        self.assertEqual({q: q.lstat().st_mtime_ns for q in self.root.rglob("*")}, before, "the copy changed something")
        (self.d / "s.out").write_bytes(r.stdout)
        (self.d / "s.err").write_bytes(r.stderr)
        return r

    def unpack(self, which, *extra, name="new"):
        log = io.StringIO()
        with redirect_stdout(log):
            rc = U.main([which, str(self.d / "s.out"), str(self.d / name), *extra])
        return rc, log.getvalue()

    def test_each_listed_set_round_trips(self):
        for w in ("ms139", "closure", "central", "pool", "ptruth", "carbon135", "period2d", "v2members", "v1replay", "v2added", "u1c", "order3", "periods139r", "tunes139"):
            with self.subTest(w):
                r = self.fetch(w)
                self.assertEqual(r.returncode, 0, r.stderr[-800:])
                rc, log = self.unpack(w, name=w)
                self.assertEqual(rc, 0, log)
                want = {p: (self.root / p).read_bytes() for x, _, _, p in self.rows if x == w}
                got = {str(q.relative_to(self.d / w)): q.read_bytes() for q in (self.d / w).rglob("*") if q.is_file()}
                self.assertEqual(got, want)

    def test_the_partial_sets_round_trip_and_report_a_missing_file(self):
        for w in ("dnrepeat", "run5a", "jan4"):
            paths = [p for x, _, _, p in self.rows if x == w]
            keep = {p: (self.root / p).read_bytes() for p in paths}
            err = str(self.d / "s.err")
            for gone in ([], *[[p] for p in paths], paths):
                with self.subTest(w, gone=gone):
                    for p in gone:
                        (self.root / p).unlink()
                    r = self.fetch(w)
                    self.assertEqual(re.findall(r"(?m)^MISSING (\S+)$", r.stderr.decode()), gone)
                    name = f"{w}{paths.index(gone[0]) if gone else ''}{len(gone)}"
                    if gone == paths:
                        self.assertEqual((r.returncode, r.stdout), (3, b""))
                        self.assertEqual(self.unpack(w, err, name=name)[0], 2)
                    else:
                        self.assertEqual(r.returncode, 4 if gone else 0, r.stderr)
                        rc, log = self.unpack(w, err, name=name)
                        self.assertEqual((rc, log.split(",")[0].split()[0]), (4, "PARTIAL") if gone else (0, "PASS"), log)
                        got = {str(q.relative_to(self.d / name)): q.read_bytes() for q in (self.d / name).rglob("*") if q.is_file()}
                        self.assertEqual(got, {p: b for p, b in keep.items() if p not in gone})
                    if len(gone) == 1:      # a file that is absent from the tar without a MISSING line refuses
                        (self.d / "s.err").write_text("")
                        self.assertEqual(self.unpack(w, err, name=name + "x")[0], 2)
                    for p in gone:
                        self.put(p, keep[p])

    def test_a_partial_set_still_stops_on_a_changed_file_or_a_link(self):
        (self.d / "t").write_bytes(b"x")
        for w in ("dnrepeat", "run5a", "jan4"):
            for p in [p for x, _, _, p in self.rows if x == w]:
                q, keep = self.root / p, (self.root / p).read_bytes()
                for f in (lambda: q.write_bytes(b"changed"), lambda: (q.unlink(), q.symlink_to(self.d / "t")), lambda: (q.unlink(), q.symlink_to(self.d / "nowhere"))):
                    with self.subTest(p):
                        f()
                        r = self.fetch(w)
                        self.assertEqual((r.returncode, r.stdout), (3, b""))
                        q.unlink()
                        q.write_bytes(keep)

    def test_period2d_adds_up_the_sizes_first_and_is_all_or_nothing(self):
        rows = [(p, len((self.root / p).read_bytes())) for x, _, _, p in self.rows if x == "period2d"]
        total = sum(n for _, n in rows)
        log = self.fetch("period2d").stderr.decode()
        self.assertEqual([(p, int(n)) for n, p in re.findall(r"(?m)^SIZE (\d+) (\S+)$", log)], rows)
        self.assertLess(log.index(f"\nSIZE-TOTAL {total}\n"), log.index("\nOK "))
        keep = self.src
        for limit, rc in ((total, 0), (total - 1, 3)):
            self.assertEqual(keep.count("-le 500000000 ]"), 1)
            self.src = keep.replace("-le 500000000 ]", f"-le {limit} ]")
            r = self.fetch("period2d")
            self.assertEqual((r.returncode, bool(r.stdout), b"\nOK " in r.stderr), (rc, rc == 0, rc == 0))
        self.src = keep
        gone = [rows[0][0], rows[35][0]]
        for p in gone:
            (self.root / p).unlink()
        r = self.fetch("period2d")
        self.assertEqual((r.returncode, r.stdout, b"\nOK " in r.stderr), (3, b"", False))
        self.assertEqual(re.findall(r"(?m)^FETCH-ERROR (\S+): missing$", r.stderr.decode()), gone)
        for p in gone:
            self.put(p, b"other bytes")
        r = self.fetch("period2d")
        self.assertEqual((r.returncode, r.stdout, r.stderr.count(b"FETCH-ERROR")), (3, b"", 2))

    def test_native_round_trips_and_says_what_was_checked_by_size_only(self):
        r = self.fetch("native")
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        log = r.stderr.decode()
        self.assertEqual((len(re.findall(r"(?m)^SIZE-ONLY [0-9a-f]{64} \d+ \S+/nuwro\.root$", log)), len(re.findall(r"(?m)^OK [0-9a-f]{64} \d+ \S+/flat5d\.root$", log))), (138, 138))
        err = str(self.d / "s.err")
        rc, out = self.unpack("native", err)
        self.assertEqual(rc, 0, out)
        self.assertIn("PASS native: 276 files", out)
        self.assertIn("138 event files checked by SIZE ONLY", out)
        want = {p: (self.root / p).read_bytes() for x, _, _, p in self.rows if x == "native"}
        self.assertEqual({str(q.relative_to(self.d / "new")): q.read_bytes() for q in (self.d / "new").rglob("*") if q.is_file()}, want)
        raw = next(p for p in want if p.endswith("nuwro.root"))
        (self.d / "s.err").write_text(re.sub(rf"SIZE-ONLY [0-9a-f]{{64}} (\d+) {re.escape(raw)}\n", rf"SIZE-ONLY {'0' * 64} \1 {raw}\n", log))
        self.assertIn(f"STOP {raw}: differs", self.unpack("native", err, name="b")[1])            # not the bytes read on NERSC
        (self.d / "s.err").write_text(log.replace(raw, "x"))
        self.assertIn("not in the copy's log", self.unpack("native", err, name="c")[1])
        self.assertEqual(self.unpack("native", name="d")[0], 2)                                    # the log is required

    def test_native_refuses_a_wrong_size_and_a_changed_flat_file(self):
        rows = {Path(p).name: (self.root / p, p) for w, _, _, p in self.rows if w == "native"}
        for name, body, word in (("nuwro.root", b"longer than before", b"bytes, not"), ("flat5d.root", None, b"sha256")):
            f, p = rows[name]
            keep = f.read_bytes()
            f.write_bytes(body or b"X" * len(keep))
            r = self.fetch("native")
            self.assertEqual((r.returncode, r.stdout), (3, b""))
            self.assertRegex(r.stderr, b"FETCH-ERROR " + re.escape(p).encode() + b": [^\n]*" + word)
            f.write_bytes(keep)

    def test_the_job_arrays_round_trip(self):
        h = self.job()
        r = self.fetch("gencmp", PW, h)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.unpack("gencmp", PW, h)[0], 0)
        self.assertEqual((self.d / "new" / PW / "out/a7.npz").read_bytes(), b"a7.npz")
        self.assertEqual(self.unpack("gencmp", PW, "0" * 64, name="other")[0], 2)

    def test_the_hydrogen_arrays_round_trip_with_and_without_a_skipped_step(self):
        for i, names in enumerate((["out/flats.json", "out/h139/a_gen.npz", "out/genie135/b.npz"], ["out/flats.json", "out/h139/a_gen.npz"])):
            with self.subTest(names):
                pw = f"gencmpH139-20261222T06000{i}Z"
                for x in names:
                    self.put(f"{pw}/{x}", x.encode())
                self.put(f"{pw}/out/h139/unlisted.py", b"x")
                text = "".join(f"{sha(x.encode())}  {x}\n" for x in names).encode()
                self.put(f"{pw}/out.sha256", text)
                r = self.fetch("gencmpH", pw, sha(text))
                self.assertEqual(r.returncode, 0, r.stderr)
                rc, log = self.unpack("gencmpH", pw, sha(text), name=pw)
                self.assertEqual(rc, 0, log)
                got = {str(q.relative_to(self.d / pw / pw)) for q in (self.d / pw).rglob("*") if q.is_file()}
                self.assertEqual(got, {*names, "out.sha256"})
                self.assertEqual(self.fetch("gencmpH", pw, "0" * 64).stdout, b"")
                (self.root / pw / names[1]).write_bytes(b"changed")
                r = self.fetch("gencmpH", pw, sha(text))
                self.assertEqual((r.returncode, r.stdout), (3, b""))
        for row in ("out/../x", "/etc/hosts", "out/a/b/c", "stage/x", "out/.x"):
            with self.subTest(row):
                text = f"{sha(b'x')}  {row}\n".encode()
                self.put(f"{pw}/out.sha256", text)
                r = self.fetch("gencmpH", pw, sha(text))
                self.assertEqual((r.returncode, r.stdout), (3, b""))
                self.assertIn(b"a bad row", r.stderr)
                with self.assertRaises(ValueError):
                    U.pins("gencmpH", text, [pw, sha(text)])
        self.put(f"{pw}/out.sha256", b"")
        self.assertEqual(self.fetch("gencmpH", pw, sha(b"")).stdout, b"")

    def test_the_native_jobs_arrays_round_trip(self):
        pw, names = "gencmpN139-20261222T060000Z", ["out/flats135.json", "out/n135/a_gen.npz", "out/n139/a_gen.npz", "out/n139/rebuild.json"]
        for x in names:
            self.put(f"{pw}/{x}", x.encode())
        text = "".join(f"{sha(x.encode())}  {x}\n" for x in names).encode()
        self.put(f"{pw}/out.sha256", text)
        self.assertEqual(self.fetch("gencmpN", pw, sha(text)).returncode, 0)
        self.assertEqual(self.unpack("gencmpN", pw, sha(text))[0], 0)
        self.assertEqual({str(q.relative_to(self.d / "new" / pw)) for q in (self.d / "new").rglob("*") if q.is_file()}, {*names, "out.sha256"})
        (self.root / pw / names[1]).write_bytes(b"changed")
        self.assertEqual(self.fetch("gencmpN", pw, sha(text)).stdout, b"")

    def test_one_bad_file_sends_nothing(self):
        p = self.root / self.rows[0][3]
        keep = p.read_bytes()

        def link():
            (self.d / "t").write_bytes(keep)
            p.unlink()
            p.symlink_to(self.d / "t")
        for name, f in {"changed": lambda: p.write_bytes(b"file X"), "gone": p.unlink, "link": link}.items():
            with self.subTest(name):
                f()
                r = self.fetch("ms139")
                self.assertEqual((r.returncode, r.stdout), (3, b""))
                self.assertIn(b"FETCH-ERROR " + self.rows[0][3].encode(), r.stderr)
                p.unlink(missing_ok=True)
                p.write_bytes(keep)

    def test_a_wrong_size_pin_sends_nothing(self):
        w, s, n, p = self.rows[0]
        self.src = self.src.replace(f"{s}\t{n}\t{p}", f"{s}\t{int(n) + 1}\t{p}")
        r = self.fetch("ms139")
        self.assertEqual((r.returncode, r.stdout), (3, b""))

    def test_a_bad_job_sends_nothing(self):
        h = self.job()
        self.assertEqual(self.fetch("gencmp", PW, "0" * 64).stdout, b"")
        (self.root / PW / "out/a3.npz").write_bytes(b"x")
        r = self.fetch("gencmp", PW, h)
        self.assertEqual((r.returncode, r.stdout), (3, b""))
        r = self.fetch("gencmp", PW, self.job(32))
        self.assertEqual((r.returncode, r.stdout), (3, b""))
        self.put(f"{PW}/out.sha256", f"{sha(b'x')}  ../x\n".encode())
        r = self.fetch("gencmp", PW, sha((self.root / PW / "out.sha256").read_bytes()))
        self.assertEqual((r.returncode, r.stdout), (3, b""))

    def test_the_copy_leaves_access_times_alone(self):
        paths = [self.root / p for w, _, _, p in self.rows if w == "pool"]
        for p in paths:
            os.utime(p, (1_700_000_000, 1_750_000_000))     # older than the mtime: a plain read would update it (relatime)
        r = self.fetch("pool")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual({p.stat().st_atime for p in paths}, {1_700_000_000})

    def test_usage(self):
        for a in ((), ("x",), ("ms139", "x"), ("gencmp",), ("gencmp", "../x", "0" * 64), ("gencmp", PW, "zz"),
                  ("gencmpH", PW, "0" * 64), ("gencmp", PW.replace("139", "H139"), "0" * 64), ("gencmpH", PW.replace("139", "H139")),
                  ("gencmpN", PW.replace("139", "H139"), "0" * 64), ("native", "x"), ("ptruth", "x"), ("carbon135", "x"), ("dnrepeat", "x"), ("run5a", "x"), ("period2d", "x"), ("v2members", "x"), ("v1replay", "x"), ("v2added", "x"), ("u1c", "x"), ("periods139r", "x"), ("tunes139", "x"), ("covcmp", "x"), ("v2b2", "x"), ("v2b3", "x"), ("v2b4", "x"), ("v2b5",), ("v2b",)):
            with self.subTest(a):
                r = self.fetch(*a)
                self.assertEqual((r.returncode, r.stdout), (2, b""))

    def test_unpack_refuses_a_tar_that_is_not_the_set(self):
        self.fetch("ms139")
        good = (self.d / "s.out").read_bytes()

        def remake(change):
            with tarfile.open(fileobj=io.BytesIO(good)) as t:
                m = [(i, t.extractfile(i).read()) for i in t]
            with tarfile.open(self.d / "s.out", "w") as t:
                for i, b in change(m):
                    i.size = len(b)
                    t.addfile(i, io.BytesIO(b))

        def link(m):
            m[0][0].type = tarfile.SYMTYPE
            m[0][0].linkname = "/etc/hosts"
            return [(m[0][0], b"")] + m[1:]

        def climb(m):
            m[0][0].name = "../x"
            return m
        for name, f in {"missing": lambda m: m[1:], "twice": lambda m: m + m[:1], "bytes": lambda m: [(m[0][0], b"file X")] + m[1:],
                        "link": link, "climb": climb}.items():
            with self.subTest(name):
                remake(f)
                self.assertEqual(self.unpack("ms139")[0], 2)
                self.assertFalse((self.d / "new").exists())
        (self.d / "s.out").write_bytes(good[:len(good) // 2])
        self.assertEqual(self.unpack("ms139")[0], 2)

    def test_no_writing_command(self):
        code = "\n".join(ln for ln in (PKG / "remote_head.sh").read_text().splitlines() if not ln.startswith("#"))
        self.assertIsNone(re.search(r"\b(sbatch|srun|salloc|scancel|scontrol|chmod|mv|cp|ln|touch|rm|rmdir|mkdir|git|tee)\b", code))
        self.assertEqual(re.findall(r">(?!&2)[^\n]*", re.sub(r"\s#.*", "", code)), [])


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Launcher(unittest.TestCase):
    NAME = "connect_copyhome.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("copyhome-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        shutil.copy(PKG / "fetch_covcmp.sh", self.pkg)
        shutil.copy(PKG / "fetch_v2batches.sh", self.pkg)
        shutil.copy(PKG / "fetch_covcmptape.sh", self.pkg)
        shutil.copy(PKG / "fetch_results139.sh", self.pkg)
        shutil.copy(PKG / "fetch_events139.sh", self.pkg)
        shutil.copy(PKG / "fetch_calib4.sh", self.pkg)
        src = (PKG / self.NAME).read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.head, self.tail = src[:b0] + blk, src[b1:]
        self.install()
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def install(self, tail=None):
        (self.pkg / self.NAME).write_text(self.head + (tail or self.tail))
        self.sha = sha((self.pkg / self.NAME).read_bytes())

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def refused(self, rc, *args, **env):
        r = self.go(*args, **env)
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_gates(self):
        self.refused(3, "0" * 64, TOKEN, "ms139")
        self.refused(2, self.sha, "nope", "ms139")
        self.refused(3, self.sha, "ACK-COV2D-T2", "ms139")
        self.refused(4, self.sha, TOKEN, "ms139", T_CERT="2000")
        self.refused(4, self.sha, TOKEN, "central", T_CERT="4000")
        self.refused(4, self.sha, TOKEN, "pool", T_CERT="4000")
        self.refused(4, self.sha, TOKEN, "native", T_CERT="4000")
        self.refused(4, self.sha, TOKEN, "covcmp", T_CERT="4000")
        self.refused(2, self.sha, TOKEN, "v2b5")          # no such set
        h = "a" * 64
        for bad in ((), ("fetch",), ("ms139", "x"), ("closure", "--check-only", "x"), ("gencmp",), ("gencmp", PW), ("gencmp", PW, "zz"),
                    ("gencmp", "x; id", h), ("gencmp", PW, h, "x"), ("gencmpH", PW, h), ("gencmpH", PW.replace("139", "H139"), "zz"),
                    ("gencmpN", PW.replace("139", "H139"), h), ("native", "x")):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        for good in (("ms139",), ("closure",), ("central",), ("pool",), ("gencmp", PW, h), ("gencmpH", PW.replace("139", "H139"), h),
                     ("gencmpN", PW.replace("139", "N139"), h), ("native",), ("ptruth",), ("carbon135",), ("dnrepeat",), ("run5a",), ("period2d",), ("v2members",), ("v1replay",), ("v2added",), ("u1c",), ("order3",), ("periods139r",), ("tunes139",), ("covcmp",), ("v2b2",), ("v2b3",), ("v2b4",)):
            with self.subTest(good):
                self.refused(0, self.sha, TOKEN, *good, "--check-only")

    def test_a_changed_remote_script_or_a_tape_path_refuses(self):
        p = self.pkg / "fetch_remote.sh"
        old = sha(p.read_bytes())
        p.write_text(p.read_text() + "# x/.tape/y\n")
        self.refused(3, self.sha, TOKEN, "ms139")
        self.install(self.tail.replace(old, sha(p.read_bytes())))
        self.refused(6, self.sha, TOKEN, "ms139")

    def test_one_connect_sends_the_pinned_script_and_keeps_the_out(self):
        r = self.go(self.sha, TOKEN, "gencmp", PW, "a" * 64, T_RC="3")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        log = (self.d / "ssh.log").read_text().splitlines()
        self.assertEqual(len(log), 1)
        self.assertTrue(log[0].endswith(f"saul.nersc.gov exec timeout -k 10 1500 nice -n 19 bash -s gencmp {PW} " + "a" * 64), log[0])
        self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "fetch_remote.sh").read_bytes())
        out = next((self.d / "out").iterdir())
        self.assertRegex(out.name, r"^gencmp-\d{8}T\d{6}Z$")
        self.assertEqual((out / "s.out").read_text(), "remote\n")

    def test_the_large_sets_send_their_own_pinned_scripts(self):
        for w, script, limit in (("covcmp", "fetch_covcmp.sh", 3300), ("v2b2", "fetch_v2batches.sh", 1500), ("v2b3", "fetch_v2batches.sh", 1500), ("v2b4", "fetch_v2batches.sh", 1500)):
            shutil.copy(PKG / script, self.pkg)
            r = self.go(self.sha, TOKEN, w)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue((self.d / "ssh.log").read_text().endswith(f"saul.nersc.gov exec timeout -k 10 {limit} nice -n 19 bash -s {w}\n"))
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / script).read_bytes())
            (self.d / "ssh.log").unlink()
            with open(self.pkg / script, "a") as fh:
                fh.write("# changed\n")
            self.refused(3, self.sha, TOKEN, w)


class TapeLauncher(Launcher):
    """The tape launcher has the same gates; only its script and its one mode differ."""
    NAME, REMOTE = "connect_covcmptape.sh", "fetch_covcmptape.sh"
    test_the_large_sets_send_their_own_pinned_scripts = None

    def test_the_gates(self):
        self.refused(3, "0" * 64, TOKEN, "covcmptape")
        self.refused(2, self.sha, "nope", "covcmptape")
        self.refused(3, self.sha, "ACK-COV2D-T2", "covcmptape")
        self.refused(4, self.sha, TOKEN, "covcmptape", T_CERT="4000")
        for bad in ((), ("covcmp",), ("ms139",), ("covcmptape", "x"), ("covcmptape", "--check-only", "x")):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        self.refused(0, self.sha, TOKEN, "covcmptape", "--check-only")

    def test_a_changed_remote_script_or_a_tape_path_refuses(self):
        p = self.pkg / self.REMOTE
        old = sha(p.read_bytes())
        p.write_text(p.read_text() + "# x/.tape/y\n")
        self.refused(3, self.sha, TOKEN, "covcmptape")
        self.install(self.tail.replace(old, sha(p.read_bytes())))
        self.refused(6, self.sha, TOKEN, "covcmptape")

    def test_one_connect_sends_the_pinned_script_and_keeps_the_out(self):
        r = self.go(self.sha, TOKEN, "covcmptape", T_RC="3")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        log = (self.d / "ssh.log").read_text().splitlines()
        self.assertEqual(len(log), 1)
        self.assertTrue(log[0].endswith("saul.nersc.gov exec timeout -k 10 3300 nice -n 19 bash -s covcmptape"), log[0])
        self.assertEqual((self.d / "stdin").read_bytes(), (PKG / self.REMOTE).read_bytes())
        out = next((self.d / "out").iterdir())
        self.assertRegex(out.name, r"^covcmptape-\d{8}T\d{6}Z$")
        self.assertEqual((out / "s.out").read_text(), "remote\n")


S139, P139 = "small139-20261223T030000Z", "purity139-20261223T031000Z"


class ResultsLauncher(TapeLauncher):
    """The launcher for the results of small139 and purity139."""
    NAME, REMOTE = "connect_results139.sh", "fetch_results139.sh"

    def test_the_gates(self):
        a, b = "a" * 64, "b" * 64
        good = (("small139", S139, a), ("purity139", P139, a, b), ("purity139", P139, a, "none"))
        self.refused(3, "0" * 64, TOKEN, *good[0])
        self.refused(2, self.sha, "nope", *good[0])
        self.refused(3, self.sha, "ACK-COV2D-T2", *good[0])
        self.refused(4, self.sha, TOKEN, *good[0], T_CERT="2000")
        for bad in ((), ("small139",), ("small139", S139), ("small139", P139, a), ("small139", S139, "zz"), ("small139", S139, a, b), ("small139", S139 + "; id", a),
                    ("purity139", P139, a), ("purity139", S139, a, b), ("purity139", P139, a, "x"), ("purity139", P139, a, "--check-only"), ("purity139", P139, a, b, "x"),
                    ("small139", S139, a, "--check-only", "x"), ("order3",), ("covcmptape",)):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        for g in good:
            with self.subTest(g):
                self.refused(0, self.sha, TOKEN, *g, "--check-only")

    def test_a_changed_remote_script_or_a_tape_path_refuses(self):
        p, args = self.pkg / self.REMOTE, ("small139", S139, "a" * 64)
        old = sha(p.read_bytes())
        p.write_text(p.read_text() + "# x/.tape/y\n")
        self.refused(3, self.sha, TOKEN, *args)
        self.install(self.tail.replace(old, sha(p.read_bytes())))
        self.refused(6, self.sha, TOKEN, *args)

    def test_one_connect_sends_the_pinned_script_and_keeps_the_out(self):
        for args in (("small139", S139, "a" * 64), ("purity139", P139, "a" * 64, "none")):
            r = self.go(self.sha, TOKEN, *args, T_RC="3")
            self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual(len(log), 1)
            self.assertTrue(log[0].endswith("saul.nersc.gov exec timeout -k 10 1500 nice -n 19 bash -s " + " ".join(args)), log[0])
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / self.REMOTE).read_bytes())
            out, = (self.d / "out").glob(args[0] + "-*")
            self.assertEqual((out / "s.out").read_text(), "remote\n")
            (self.d / "ssh.log").unlink()


class EventsLauncher(TapeLauncher):
    """The launcher for the 139.57 MeV event file."""
    NAME, REMOTE = "connect_events139.sh", "fetch_events139.sh"

    def setUp(self):
        super().setUp()
        self.df("50000000")

    def df(self, kb):
        fake_bin(self.d, "df", f"printf 'Filesystem 1024-blocks Used Available Capacity Mounted\\n/dev/x 1 1 {kb} 1% /\\n'")

    def test_the_gates(self):
        self.refused(3, "0" * 64, TOKEN, "events139")
        self.refused(2, self.sha, "nope", "events139")
        self.refused(3, self.sha, "ACK-COV2D-T2", "events139")
        self.refused(4, self.sha, TOKEN, "events139", T_CERT="4000")
        for bad in ((), ("covcmptape",), ("order3",), ("events139", "x"), ("events139", "--check-only", "x")):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        self.refused(0, self.sha, TOKEN, "events139", "--check-only")

    def test_a_full_disk_refuses(self):
        for kb, rc in (("11999999", 3), ("", 3), ("x", 3), ("12000000", 0)):
            with self.subTest(kb):
                self.df(kb)
                self.refused(rc, self.sha, TOKEN, "events139", "--check-only")

    def test_a_changed_remote_script_or_a_tape_path_refuses(self):
        p = self.pkg / self.REMOTE
        old = sha(p.read_bytes())
        p.write_text(p.read_text() + "# x/.tape/y\n")
        self.refused(3, self.sha, TOKEN, "events139")
        self.install(self.tail.replace(old, sha(p.read_bytes())))
        self.refused(6, self.sha, TOKEN, "events139")

    def test_one_connect_sends_the_pinned_script_and_keeps_the_out(self):
        r = self.go(self.sha, TOKEN, "events139", T_RC="3")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        log, = (self.d / "ssh.log").read_text().splitlines()
        self.assertTrue(log.endswith("saul.nersc.gov exec timeout -k 10 3300 nice -n 19 bash -s events139"), log)
        self.assertEqual((self.d / "stdin").read_bytes(), (PKG / self.REMOTE).read_bytes())
        out, = (self.d / "out").glob("events139-*")
        self.assertEqual((out / "s.out").read_text(), "remote\n")


class Events(unittest.TestCase):
    """fetch_events139.sh and unpack_events139.py on a made-up file: random bytes, so nothing here could open it as an archive."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="copyhome-"))
        self.addCleanup(shutil.rmtree, self.d)
        self.f = self.d / "ps/eav139-b1-run2/out/of_inputs_5d_v2.npz"
        self.f.parent.mkdir(parents=True)
        self.body = os.urandom(9_000_001)
        self.f.write_bytes(self.body)
        self.out = self.d / "s.out"

    def fetch(self, *args, limit=6000000000):
        src = (PKG / "fetch_events139.sh").read_text()
        for old, new in (("/pscratch/sd/j/josephrb", str(self.d / "ps")), (E.SHA, sha(self.body)), ("MAX=6000000000", f"MAX={limit}")):
            self.assertEqual(src.count(old), 1, old)
            src = src.replace(old, new)
        return subprocess.run(["bash", "-s", *(args or ("events139",))], input=src.encode(), capture_output=True, timeout=60)

    def unpack(self, name="new"):
        out = io.StringIO()
        with mock.patch.object(E, "SHA", sha(self.body)), redirect_stdout(out):
            return E.main([str(self.out), str(self.d / name)]), out.getvalue()

    def nothing(self, rc, *args, **kw):
        r = self.fetch(*args, **kw)
        self.assertEqual((r.returncode, r.stdout), (rc, b""), r.stderr)

    def test_the_pin_is_the_committed_record(self):
        rec = REPO / "docs/orchestration/state/v2-20261130/eavail139/binding-2k/receipts/fetch-20261218T071243Z/inputs-remote.sha256"      # measured on NERSC
        path = "/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz"
        self.assertIn(f"{E.SHA}  {path}\n", rec.read_text())
        self.assertIn(f"\nF={path}\nSHA={E.SHA}\n", (PKG / "fetch_events139.sh").read_text())

    def test_it_round_trips_and_the_disk_holds_the_bytes_once(self):
        r = self.fetch()
        self.assertEqual((r.returncode, r.stdout == self.body), (0, True), r.stderr)
        self.assertIn(f"SIZE {len(self.body)}\nOK {sha(self.body)}\n", r.stderr.decode())
        self.out.write_bytes(r.stdout)
        rc, text = self.unpack()
        self.assertEqual(rc, 0, text)
        new = self.d / "new/of_inputs_5d_v2.npz"
        self.assertEqual((new.read_bytes() == self.body, new.samefile(self.out), new.stat().st_nlink, new.stat().st_mode & 0o777), (True, True, 2, 0o444))
        self.assertEqual(self.unpack()[0], 2)                    # the folder is there already

    def test_another_file_sends_nothing(self):
        self.nothing(3, limit=len(self.body) - 1)
        self.f.write_bytes(self.body[:-1] + bytes([self.body[-1] ^ 1]))
        self.nothing(3)
        self.f.rename(self.d / "real.npz")
        self.nothing(3)
        (self.d / "real.npz").write_bytes(self.body)
        self.f.symlink_to(self.d / "real.npz")                   # a link to the right bytes
        self.nothing(3)
        for args in (("x",), ("events139", "x")):
            self.nothing(2, *args)

    def test_the_limit_itself_passes(self):
        self.assertEqual(self.fetch(limit=len(self.body)).returncode, 0)

    def test_unpack_refuses_anything_else(self):
        for body in (self.body[:-1], self.body + b"x", b"", self.body[1:] + self.body[:1]):
            self.out.write_bytes(body)
            self.assertEqual(self.unpack()[0], 2)
        self.out.write_bytes(self.body)
        with mock.patch.object(E, "MAX", len(self.body) - 1):
            self.assertEqual(self.unpack()[0], 2)
        self.out.rename(self.d / "real")
        self.out.symlink_to(self.d / "real")
        self.assertEqual(self.unpack()[0], 2)
        self.assertFalse((self.d / "new").exists())

    def test_the_access_time_stays_and_nothing_is_written(self):
        os.utime(self.f, (1, 1))
        before = sorted(self.d.rglob("*"))
        self.assertEqual(self.fetch().returncode, 0)
        self.assertEqual((self.f.stat().st_atime, sorted(self.d.rglob("*"))), (1, before))
        code = "\n".join(ln for ln in (PKG / "fetch_events139.sh").read_text().splitlines() if not ln.startswith("#"))
        self.assertIsNone(re.search(r"\b(sbatch|srun|salloc|scancel|scontrol|chmod|mv|cp|ln|touch|rm|rmdir|mkdir|git|tee|tar)\b", code))

    def test_nothing_opens_the_archive(self):
        """The file also holds the data events. The two programs of this copy only hash and link it; they have no reader for an archive."""
        text = (PKG / "unpack_events139.py").read_text()
        self.assertEqual(re.findall(r"^(?:import|from) (\w+)", text, re.M), ["hashlib", "os", "sys", "pathlib"])


class CalibLauncher(TapeLauncher):
    """The launcher for MINERvA's 38 small files."""
    NAME, REMOTE = "connect_calib4.sh", "fetch_calib4.sh"

    def test_the_gates(self):
        self.refused(3, "0" * 64, TOKEN, "calib4")
        self.refused(2, self.sha, "nope", "calib4")
        self.refused(3, self.sha, "ACK-COV2D-T2", "calib4")
        self.refused(4, self.sha, TOKEN, "calib4", T_CERT="2600")
        for bad in ((), ("events139",), ("order3",), ("calib4", "x"), ("calib4", "--check-only", "x")):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        self.refused(0, self.sha, TOKEN, "calib4", "--check-only")

    def test_a_changed_remote_script_or_a_tape_path_refuses(self):
        p = self.pkg / self.REMOTE
        old = sha(p.read_bytes())
        p.write_text(p.read_text() + "# x/.tape/y\n")
        self.refused(3, self.sha, TOKEN, "calib4")
        self.install(self.tail.replace(old, sha(p.read_bytes())))
        self.refused(6, self.sha, TOKEN, "calib4")

    def test_one_connect_sends_the_pinned_script_and_keeps_the_out(self):
        r = self.go(self.sha, TOKEN, "calib4", T_RC="3")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        log, = (self.d / "ssh.log").read_text().splitlines()
        self.assertTrue(log.endswith("saul.nersc.gov exec timeout -k 10 1500 nice -n 19 bash -s calib4"), log)
        self.assertEqual((self.d / "stdin").read_bytes(), (PKG / self.REMOTE).read_bytes())
        out, = (self.d / "out").glob("calib4-*")
        self.assertEqual((out / "s.out").read_text(), "remote\n")


class Calib(unittest.TestCase):
    """fetch_calib4.sh and unpack_calib4.py on a made-up archive with files of the recorded names and sizes, but other contents."""
    FOLDER = "./MParamFiles/data/Calibrations/energy_calib/"
    NEUTRON = "./MATFluxAndReweightFiles/neutronInelasticReweight/"
    HADRON = "./MATFluxAndReweightFiles/hadronReweight/"

    def at(self, name):
        folder, = (d for d, names in C.SETS.items() if name in names)
        return f"./{folder}/{name}"

    REAL = "/pscratch/sd/j/josephrb/data-survey-20261022/FluxAndReweightFiles_Tarred_Feb_20_2026_1145_FNALTime.tgz"

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="copyhome-"))
        self.addCleanup(shutil.rmtree, self.d)
        self.f = self.d / "a.tgz"
        self.body = {n: os.urandom(k) for n, k in C.WANT.items()}
        self.rows = [("./other/big.root", os.urandom(300_000)), (self.FOLDER + "PolyLineWeightCalorimeterConstantsBySubdet.txt", b"x" * 628),
                     *((self.at(n), b) for n, b in self.body.items()), ("./copy/EMTunings.txt", b"y" * 510),
                     (self.FOLDER + "Bp.csv", b"y" * 393), (self.NEUTRON + "EMTunings.txt", b"y" * 510), (self.NEUTRON + "CVS/Bnp.csv", b"y" * 224),
                     (self.HADRON + "Bp.csv", b"y" * 393), (self.NEUTRON + "new_geant4_xsec.root", b"y" * 22307), ("./last.root", os.urandom(300_000))]
        self.pack(self.rows)
        self.pin()

    def pack(self, rows, kind=tarfile.REGTYPE):
        with tarfile.open(self.f, "w:gz") as tar:
            for n, b in rows:
                m = tarfile.TarInfo(n)
                m.size = len(b)
                if n.endswith("/EMTunings.txt") and kind != tarfile.REGTYPE:
                    m.type, m.size, m.linkname = kind, 0, "/etc/hostname"
                tar.addfile(m, io.BytesIO(b))

    def pin(self):
        b = self.f.read_bytes()
        self.size, self.sha = len(b), sha(b)

    def fetch(self, *args):
        src = (PKG / "fetch_calib4.sh").read_text()
        for pat, new in ((r'^F = ".*"$', f'F = "{self.f}"'), (r"^SIZE = \d+$", f"SIZE = {self.size}"), (r'^SHA = "[0-9a-f]{64}"$', f'SHA = "{self.sha}"'),
                         (r"^PY=.*$", f"PY={sys.executable}")):
            src, n = re.subn(pat, lambda _: new, src, flags=re.M)
            self.assertEqual(n, 1, pat)
        return subprocess.run(["bash", "-s", *(args or ("calib4",))], input=src.encode(), capture_output=True, timeout=60)

    def nothing(self, text, rc=3, *args):
        r = self.fetch(*args)
        self.assertEqual((r.returncode, r.stdout), (rc, b""), r.stderr)
        self.assertIn(text, r.stderr.decode())
        self.assertNotIn("Traceback", r.stderr.decode())
        return r.stderr.decode()

    def home(self, r, name="OUT"):
        o = self.d / name
        o.mkdir()
        (o / "s.out").write_bytes(r.stdout)
        (o / "s.err").write_bytes(r.stderr)
        (o / "s-rc.txt").write_text(f"{r.returncode}\n")
        return o

    def unpack(self, out, name="new"):
        text = io.StringIO()
        with redirect_stdout(text):
            return C.main([str(out), str(self.d / name)]), text.getvalue()

    def test_the_pins_are_the_committed_records(self):
        rec = REPO / "docs/orchestration/state/data-survey-20261022/outputs"
        src = (PKG / "fetch_calib4.sh").read_text()
        name = Path(self.REAL).name
        digest = (rec / "followup/tarball.sha256").read_text().split()
        self.assertEqual(digest[1], name)
        self.assertIn(f'\nF = "{self.REAL}"\n', src)
        self.assertIn(f'\nSHA = "{digest[0]}"\n', src)
        size, = re.findall(rf" (\d+) \S+/{re.escape(name)}$", (rec / "xrdfs/ls_FluxAndReweightFiles.txt").read_text(), re.M)
        self.assertIn(f"\nSIZE = {size}\n", src)
        listing = (rec / "followup/tarball_listing.txt").read_text()
        for n, k in C.WANT.items():
            self.assertEqual(re.findall(rf"^-\S+ \S+ +(\d+) \S+ \S+ {re.escape(self.at(n))}$", listing, re.M), [str(k)])
        sets = [ast.literal_eval(re.search(r"^SETS = (\{.*?^\})$", (PKG / f).read_text(), re.M | re.S).group(1)) for f in ("fetch_calib4.sh", "unpack_calib4.py")]
        self.assertEqual(sets[0], sets[1])
        self.assertEqual([len(s) for s in sets[0].values()], [4, 8, 14, 12])
        self.assertEqual((len(C.WANT), sum(C.WANT.values())), (38, 9411375))       # no name is in two folders

    def test_it_round_trips(self):
        r = self.fetch()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLess(len(r.stdout), 10_000_000)
        rc, text = self.unpack(self.home(r))
        self.assertEqual(rc, 0, text)
        new = self.d / "new"
        self.assertEqual({p.name: p.read_bytes() for p in new.iterdir()}, self.body)
        self.assertEqual((new.stat().st_mode & 0o777, {p.stat().st_mode & 0o777 for p in new.iterdir()}), (0o700, {0o400}))
        self.assertEqual(self.unpack(self.d / "OUT")[0], 2)      # the folder is there already

    def test_a_missing_or_another_archive_stops_before_reading(self):
        self.nothing("usage", 2, "x")
        self.size += 1
        self.assertNotIn("OK", self.nothing(f"has {self.size - 1} bytes, not {self.size}"))
        self.size -= 1
        real = self.f.rename(self.d / "real.tgz")
        self.nothing("the archive is missing")
        self.f.symlink_to(real)
        self.nothing("not a regular file")

    def test_a_changed_archive_sends_nothing(self):
        good = self.f.read_bytes()
        for at in (len(good) // 2, len(good) - 1):               # in the middle, and in the last byte, behind the 38 files
            self.f.write_bytes(good[:at] + bytes([good[at] ^ 1]) + good[at + 1:])
            self.nothing("STOP")
        self.f.write_bytes(good)
        self.sha = "0" * 64
        self.nothing("with sha256")
        self.f.write_bytes(b"no archive" * 1000)                 # the right size and sha256, but not readable as an archive
        self.pin()
        self.nothing("STOP ")

    def test_the_whole_file_is_read_and_hashed(self):
        with open(self.f, "ab") as f:
            f.write(bytes(5_000_000))                            # far behind the archive's end, where the unpacking has stopped reading
        self.pin()
        self.assertEqual(self.fetch().returncode, 0)

    def test_a_missing_doubled_changed_or_linked_file_sends_nothing(self):
        em = self.FOLDER + "EMTunings.txt"
        for rows, text in (([r for r in self.rows if r[0] != em], "not in the archive: ['EMTunings.txt']"), (self.rows + [(em, b"z" * 510)], "there twice"),
                           ([(n, b + b"x" if n == em else b) for n, b in self.rows], "511 bytes, not 510")):
            self.pack(rows)
            self.pin()
            self.nothing(text)
        self.pack(self.rows, tarfile.SYMTYPE)
        self.pin()
        self.nothing("not a regular file")

    def test_the_access_time_stays_nothing_is_written_and_no_content_is_shown(self):
        os.utime(self.f, (1, 1))
        before = sorted(self.d.rglob("*"))
        r = self.fetch()
        self.assertEqual((r.returncode, self.f.stat().st_atime, sorted(self.d.rglob("*"))), (0, 1, before))
        self.assertRegex(r.stderr.decode(), r"\Ahost=\S+ start=\S+ set=calib4\nSIZE \d+\nOK archive [0-9a-f]{64}\n(OK [0-9a-f]{64} \d+ \S+\n){38}end=\S+ files=38 rc=0\n\Z")
        code = "\n".join(ln for ln in (PKG / "fetch_calib4.sh").read_text().splitlines() if not ln.startswith("#"))
        self.assertIsNone(re.search(r"\b(sbatch|srun|salloc|scancel|scontrol|chmod|mv|cp|ln|touch|rm|rmdir|mkdir|git|tee|extractall|unlink|O_WRONLY|O_CREAT)\b", code))

    def test_unpack_refuses_anything_else(self):
        r = self.fetch()
        o = self.home(r)
        good = {n: (o / n).read_bytes() for n in ("s.out", "s.err", "s-rc.txt")}
        one = self.body["EMTunings.txt"]
        for n, body in (("s-rc.txt", b"3\n"), ("s.out", b""), ("s.out", good["s.out"].replace(one, one[:-1] + bytes([one[-1] ^ 1]))), ("s.out", good["s.out"] + bytes(10_000_001)),
                        ("s.out", good["s.out"].replace(b"EMTunings.txt", b"XMTunings.txt")), ("s.err", good["s.err"].replace(b" 510 ", b" 511 ")),
                        ("s.err", good["s.err"].replace(sha(one).encode(), b"0" * 64)), ("s.err", b"")):
            with self.subTest(n, size=len(body)):
                self.assertNotEqual(body, good[n])
                (o / n).write_bytes(body)
                self.assertEqual(self.unpack(o)[0], 2)
                (o / n).write_bytes(good[n])
        with tarfile.open(o / "s.out", "w") as tar:              # tar and log agree, but only on 37 files
            for n, b in list(self.body.items())[:-1]:
                m = tarfile.TarInfo(n)
                m.size = len(b)
                tar.addfile(m, io.BytesIO(b))
        last = list(self.body)[-1]
        (o / "s.err").write_text("".join(ln for ln in good["s.err"].decode().splitlines(True) if last not in ln))
        self.assertEqual(self.unpack(o)[0], 2)
        for n in ("s.out", "s.err"):
            (o / n).write_bytes(good[n])
        self.assertFalse((self.d / "new").exists())
        self.assertEqual(self.unpack(o)[0], 0)


class Results(unittest.TestCase):
    """fetch_results139.sh and unpack_results139.py on a synthetic job folder with the real names."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.root = self.d / "ps"
        text = (PKG / "fetch_results139.sh").read_text()
        self.assertEqual(text.count("P=/pscratch/sd/j/josephrb\n"), 1)
        self.src = text.replace("P=/pscratch/sd/j/josephrb\n", f"P={self.root}\n")

    def job(self, which):
        """A complete job; returns the copy's arguments."""
        pw = {"small139": S139, "purity139": P139}[which]
        shutil.rmtree(self.root, ignore_errors=True)
        for p in R.NAMES[which] + [R.SHARE] * (which == "purity139"):
            f = self.root / pw / p
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"content of " + p.encode())
        (self.root / pw / "out/extra.npz").write_bytes(b"not a result")
        self.pw = self.root / pw
        return self.listing(which, R.NAMES[which])

    def listing(self, which, names, text=None):
        body = text if text is not None else "".join(f"{sha((self.pw / p).read_bytes())}  {p}\n" for p in names)
        (self.pw / "products.sha256").write_text(body)
        return [which, self.pw.name, sha(body.encode())] + ([sha((self.pw / R.SHARE).read_bytes())] if which == "purity139" else [])

    def fetch(self, *args):
        with open(self.d / "s.out", "wb") as fh:
            r = subprocess.run(["bash", "-s", *args], input=self.src.encode(), stdout=fh, stderr=subprocess.PIPE, timeout=120)
        self.log = r.stderr.decode()
        return r.returncode

    def unpack(self, args, name="new"):
        b = io.StringIO()
        with redirect_stdout(b):
            rc = R.main([args[0], str(self.d / "s.out"), str(self.d / name), *args[1:]])
        return rc, b.getvalue()

    def nothing(self, *args):
        self.assertEqual(self.fetch(*args), 3, self.log)
        self.assertEqual((self.d / "s.out").stat().st_size, 0)
        self.assertIn("STOP nothing sent", self.log)

    def test_the_names_are_those_the_jobs_own_checks_expect(self):
        for which, script, args in (("small139", "check139.py", ()), ("purity139", "check_purity139.py", ("x",))):
            pkg = PKG.parent / f"{which}-20261222"
            spec = importlib.util.spec_from_file_location(f"check_{which}", pkg / script)
            m = importlib.util.module_from_spec(spec)
            with mock.patch.dict(sys.modules, {"numpy": mock.Mock()}), mock.patch.object(sys, "dont_write_bytecode", True):      # expected() does not use it
                spec.loader.exec_module(m)
            want = [str(r[1]) for r in m.expected((pkg / "tasks-139.tsv").read_text().replace("@PW@/", ""), *args)]
            self.assertEqual((sorted(R.NAMES[which]), len(set(want))), (sorted(want), {"small139": 81, "purity139": 14}[which]))
        self.assertIn(R.SHARE, (PKG.parent / "purity139-20261222/background_share.py").read_text())

    def test_it_round_trips(self):
        for which, n in (("small139", 82), ("purity139", 16)):
            args = self.job(which)
            self.assertEqual(self.fetch(*args), 0, self.log)
            self.assertNotIn("content of", self.log)
            rc, text = self.unpack(args, which)
            self.assertEqual(rc, 0, text)
            self.assertIn(f"PASS {which}: {n} files", text)
            got = {str(p.relative_to(self.d / which / self.pw.name)): p.read_bytes() for p in (self.d / which).rglob("*") if p.is_file()}
            self.assertEqual(set(got), {"products.sha256", *R.NAMES[which], *([R.SHARE] if n == 16 else [])})
            self.assertTrue(all(b == (self.pw / p).read_bytes() for p, b in got.items()))
        (self.pw / R.SHARE).unlink()                                    # the share failed: the 14 fits alone
        self.nothing(*args)
        args[3] = "none"
        self.assertEqual(self.fetch(*args), 0, self.log)
        self.assertIn("15 files", self.unpack(args, "noshare")[1])

    def test_an_incomplete_or_changed_job_sends_nothing(self):
        for which in R.NAMES:
            names = R.NAMES[which]
            self.job(which)
            row = f"{sha((self.pw / names[0]).read_bytes())}  {names[0]}\n"
            rows = "".join(f"{sha((self.pw / p).read_bytes())}  {p}\n" for p in names)
            for label, text in (("one less", rows.replace(row, "")), ("one twice", rows + row), ("one more", rows + f"{sha(b'not a result')}  out/extra.npz\n"),
                                ("empty", ""), ("climbs", rows.replace(names[0], "out/../../x")), ("no digest", rows.replace(row, f"zz  {names[0]}\n"))):
                with self.subTest(f"{which} {label}"):
                    self.nothing(*self.listing(which, names, text))
            args = self.listing(which, names)
            self.nothing(args[0], args[1], "0" * 64, *args[3:])         # another list than the one that was named
            for label, change in (("changed", lambda f: f.write_bytes(b"x")), ("gone", Path.unlink), ("a link to the right content", lambda f: (f.rename(self.d / "elsewhere"), f.symlink_to(self.d / "elsewhere")))):
                with self.subTest(f"{which} {label}"):
                    args = self.job(which)
                    change(self.pw / names[-1])
                    self.nothing(*args)
        args = self.job("purity139")
        self.nothing(*args[:3], "0" * 64)                               # another share
        with open(self.pw / "out/data/data.npz", "r+b") as fh:          # over 500 MB in all; a sparse file
            fh.truncate(500000001)
        self.nothing(*args)
        self.assertIn("the total is over", self.log)
        self.assertNotIn("OK " + sha(b"content of out/bkg/bkg_s73001.npz"), self.log)      # stopped before it read a result

    def test_unpack_refuses_anything_else(self):
        args = self.job("small139")
        self.assertEqual(self.fetch(*args), 0, self.log)
        good = (self.d / "s.out").read_bytes()
        name = f"{S139}/{R.NAMES['small139'][5]}"

        def remake(change):
            with tarfile.open(fileobj=io.BytesIO(good)) as a, tarfile.open(self.d / "s.out", "w", format=tarfile.USTAR_FORMAT) as b:
                for m in a:
                    for m2, body in change(m, a.extractfile(m).read()):
                        m2.size = len(body)
                        b.addfile(m2, io.BytesIO(body))

        def renamed(m, to):
            new = tarfile.TarInfo(to)
            return new
        for label, change in (("changed", lambda m, b: [(m, b + b"x" if m.name == name else b)]), ("missing", lambda m, b: [] if m.name == name else [(m, b)]),
                              ("twice", lambda m, b: [(m, b)] * (1 + (m.name == name))), ("extra", lambda m, b: [(m, b)] + ([(renamed(m, "x"), b"x")] if m.name == name else [])),
                              ("climbs", lambda m, b: [(renamed(m, "../x") if m.name == name else m, b)]), ("no list", lambda m, b: [] if m.name.endswith("products.sha256") else [(m, b)])):
            with self.subTest(label):
                remake(change)
                self.assertEqual(self.unpack(args)[0], 2)
                self.assertFalse((self.d / "new").exists())
        (self.d / "s.out").write_bytes(good)
        self.assertEqual(self.unpack([*args[:2], "0" * 64])[0], 2)
        self.assertEqual(self.unpack([args[0], P139, args[2]])[0], 2)
        self.assertFalse((self.d / "new").exists())
        self.assertEqual(self.unpack(args)[0], 0)
        self.assertEqual(self.unpack(args)[0], 2)                       # never over an existing directory

    def test_usage(self):
        self.job("small139")
        a = "a" * 64
        for bad in ((), ("small139",), ("small139", S139, "zz"), ("small139", P139, a), ("small139", S139, a, a), ("purity139", P139, a), ("purity139", P139, a, "x"),
                    ("purity139", S139, a, a), ("order3",), ("small139", f"../{S139}", a)):
            with self.subTest(bad):
                self.assertEqual(self.fetch(*bad), 2, self.log)
                self.assertEqual((self.d / "s.out").stat().st_size, 0)

    def test_the_copy_leaves_access_times_alone_and_writes_nothing(self):
        args = self.job("small139")
        files = [p for p in self.root.rglob("*") if p.is_file()]
        for p in files:
            os.utime(p, ns=(10**18, 2 * 10**18))
        before = sorted(map(str, self.root.rglob("*")))
        self.assertEqual(self.fetch(*args), 0, self.log)
        self.assertEqual({p.stat().st_atime_ns for p in files}, {10**18})
        self.assertEqual(before, sorted(map(str, self.root.rglob("*"))))
        code = re.sub(r"(^|\s)#.*", "", (PKG / "fetch_results139.sh").read_text(), flags=re.M)
        self.assertIsNone(re.search(r"\b(rm|mv|cp|mkdir|touch|tee|sbatch|scancel|chmod|ln|truncate|install)\b", code))
        self.assertEqual(re.findall(r"(?<!<)>(?!&2|\()[^\n]*", re.sub(r"\[\[.*?\]\]|<\(.*", "", code)), [])


class Covcmp(unittest.TestCase):
    """fetch_covcmp.sh on 60 of its 9,938 rows, the 18 without a size among them."""
    WHICH, SCRIPT = "covcmp", "fetch_covcmp.sh"

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.root = self.d / "ps"
        text = (PKG / self.SCRIPT).read_text()
        a, b = text.index("\ncat <<'@@END'\n") + len("\ncat <<'@@END'\n"), text.index("\n@@END\n")
        self.all = [ln.split("\t") for ln in text[a:b].splitlines()]
        few = self.few()
        self.rows = []
        for i, (w, _, n, p) in enumerate(few):
            body = b"file %d" % i
            (self.root / p).parent.mkdir(parents=True, exist_ok=True)
            (self.root / p).write_bytes(body)
            self.rows.append((w, sha(body), "-" if n == "-" else str(len(body)), p))
        self.src = (text[:a] + "\n".join(map("\t".join, self.rows)) + text[b:]).replace("P=/pscratch/sd/j/josephrb\n", f"P={self.root}\n")
        (self.d / "pkg").mkdir()
        (self.d / "pkg" / self.SCRIPT).write_text(self.src)
        p = mock.patch.object(U, "HERE", self.d / "pkg")
        p.start()
        self.addCleanup(p.stop)

    def few(self):
        return [r for r in self.all if r[2] == "-"] + self.all[:21] + self.all[-21:]

    def fetch(self, which=None):
        r = subprocess.run(["bash", "-s", which or self.WHICH], input=self.src.encode(), capture_output=True, timeout=100)
        (self.d / "s.out").write_bytes(r.stdout)
        return r

    def test_the_list(self):
        self.assertEqual((len(self.all), {r[0] for r in self.all}, sum(r[2] == "-" for r in self.all)), (9938, {"covcmp"}, 18))
        u = [r for r in self.all if "/ensemble-union/" in r[3]]
        prod = {r[3] for r in self.all} - {r[3] for r in u}
        self.assertEqual({r[3].replace("/ensemble-union/", "/").replace(".union.npz", ".npz") for r in u}, prod)
        self.assertEqual((len(u), len(prod)), (4969, 4969))
        self.assertEqual(sum(int(r[2]) for r in self.all if r[3] in prod), 656473828)
        self.assertNotIn("covcmp\t", (PKG / "files.tsv").read_text())

    def test_it_round_trips(self):
        r = self.fetch()
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        log = io.StringIO()
        with redirect_stdout(log):
            rc = U.main([self.WHICH, str(self.d / "s.out"), str(self.d / "new")])
        self.assertEqual(rc, 0, log.getvalue())
        self.assertIn(f"PASS {self.WHICH}: {len(self.rows)} files", log.getvalue())
        got = {str(q.relative_to(self.d / "new")): q.read_bytes() for q in (self.d / "new").rglob("*") if q.is_file()}
        self.assertEqual(got, {p: (self.root / p).read_bytes() for _, _, _, p in self.rows})

    def test_one_bad_file_sends_nothing(self):
        for i in (0, 30, len(self.rows) - 1):                                  # without a size, a union histogram, a product
            f = self.root / self.rows[i][3]
            keep = f.read_bytes()
            for change in (lambda: f.write_bytes(b"other"), f.unlink):
                change()
                r = self.fetch()
                self.assertEqual((r.returncode, r.stdout), (3, b""))
                self.assertIn(b"FETCH-ERROR " + self.rows[i][3].encode(), r.stderr)
                f.write_bytes(keep)


class V2batches(Covcmp):
    """fetch_v2batches.sh on 63 of its rows, 21 from each set; and its whole list against the records."""
    WHICH, SCRIPT = "v2b2", "fetch_v2batches.sh"
    BATCHES = (("v2b2", "setA139b2", "20261222T150600Z", 51, 690, 475485736, "setA139b2-fetch-20261222T190926Z"),
               ("v2b3", "setA139b3", "20261222T165400Z", 691, 1330, 475493711, "setA139b3-fetch-20261222T192011Z"),
               ("v2b4", "setA139b4", "20261222T200502Z", 1331, 2000, 497775239, "setA139b4-fetch-20261222T232917Z"))

    def few(self):
        return [r for b in self.BATCHES for r in [x for x in self.all if x[0] == b[0]][:21]]

    def test_the_list(self):
        self.assertEqual({r[0] for r in self.all}, {b[0] for b in self.BATCHES})
        self.assertEqual(len({r[1] for r in self.all}), len(self.all), "two files with one digest")
        seen = 0
        for which, cls, utc, first, last, size, fetch in self.BATCHES:
            pw = f"ensemble-arraysa-{cls}-{utc}/"
            r = [x for x in self.all if x[0] == which]
            seen += len(r)
            self.assertEqual(sum(int(x[2]) for x in r), size)
            want = {(b, side) for b in range(first, last + 1) for side in ("", ".union")}
            got = [re.fullmatch(re.escape(pw) + r"main/task-\d+/(data_b(\d+)_j(\d+))/product/(?:\1|ensemble-union/\1(\.union))\.npz", x[3]) for x in r]
            self.assertTrue(all(got) and all(int(m[3]) == int(m[2]) + 100 for m in got))
            self.assertEqual((len(r), {(int(m[2]), m[4] or "") for m in got}), (len(want), want))
            log = (PKG.parent / "arrays-a-run-20261211" / fetch / "s.out").read_text().split("\n== MANIFEST ")[0]     # the jobs hashed their own files
            second = {p: s for s, p in re.findall(r"^([0-9a-f]{64})  /pscratch/sd/j/josephrb/(\S+)$", log, re.M)}
            self.assertEqual({x[3]: x[1] for x in r}, {x[3]: second.get(x[3]) for x in r})
        self.assertEqual(seen, len(self.all))                  # so nothing comes from another folder, batch 3's stopped first try among them
        self.assertNotIn("\nv2b", (PKG / "files.tsv").read_text())

    def test_it_round_trips(self):
        for w in ("v2b2", "v2b3", "v2b4"):
            with self.subTest(w):
                r = self.fetch(w)
                self.assertEqual(r.returncode, 0, r.stderr[-800:])
                with redirect_stdout(io.StringIO()) as log:
                    self.assertEqual(U.main([w, str(self.d / "s.out"), str(self.d / w)]), 0, log.getvalue())
                    self.assertEqual(U.main(["v2b2" if w != "v2b2" else "v2b4", str(self.d / "s.out"), str(self.d / "other")]), 2)
                got = {str(q.relative_to(self.d / w)): q.read_bytes() for q in (self.d / w).rglob("*") if q.is_file()}
                self.assertEqual((len(got), got), (21, {p: (self.root / p).read_bytes() for x, _, _, p in self.rows if x == w}))

    def test_one_bad_file_sends_nothing(self):
        """And it leaves the other batches alone."""
        for i, w, other in ((0, "v2b2", "v2b3"), (1, "v2b2", "v2b4"), (41, "v2b3", "v2b2"), (62, "v2b4", "v2b3")):
            f = self.root / self.rows[i][3]
            keep = f.read_bytes()
            for change in (lambda: f.write_bytes(b"other"), f.unlink):
                change()
                r = self.fetch(w)
                self.assertEqual((r.returncode, r.stdout), (3, b""))
                self.assertIn(b"FETCH-ERROR " + self.rows[i][3].encode(), r.stderr)
                self.assertEqual(self.fetch(other).returncode, 0)
                f.write_bytes(keep)


class Tape(unittest.TestCase):
    """fetch_covcmptape.sh with a made-up hsi, and unpack_covcmptape.py on made-up archives."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        rows, archives, self.kept = ["sha256\tarchive\tname"], [], {}
        for tar, n in (("toys.tar", 5), ("null_roles.tar", 3)):
            with tarfile.open(self.d / tar, "w", format=tarfile.USTAR_FORMAT) as t:
                for i in range(n + 2):                         # the last two are not on the list
                    name, body = f"{tar[:4]}_{i}.npz", f"{tar} {i}".encode() * 99
                    m = tarfile.TarInfo(T.BELOW + name if i <= n else "SHA256SUMS." + tar)
                    m.size = len(body)
                    t.addfile(m, io.BytesIO(body))
                    if i < n:
                        rows.append(f"{sha(body)}\t{tar}\t{name}")
                        self.kept[name] = body
            raw = (self.d / tar).read_bytes()
            archives.append((tar, len(raw), hashlib.md5(raw).hexdigest(), n))
        self.list = self.d / "list.tsv"
        self.list.write_text("\n".join(rows) + "\n")
        self.archives = archives
        for k, v in dict(LIST=self.list, LIST_SHA=sha(self.list.read_bytes()), ARCHIVES=tuple(archives)).items():
            p = mock.patch.object(T, k, v)
            p.start()
            self.addCleanup(p.stop)
        self.src = (PKG / "fetch_covcmptape.sh").read_text()
        for tar, size, _, _ in T.ARCHIVES:
            real = {"toys.tar": "423021056", "null_roles.tar": "76614656"}[tar]
            self.assertEqual(self.src.count(f'"{tar} {real}"'), 1)
            self.src = self.src.replace(f"{tar} {real}", f"{tar} {size}")
        self.listing = "/home/j/x:\n" + "".join(f"-rw-r-----    1 josephrb  josephrb  {s} Nov 16 05:51 {t}\n-rw-r-----    1 josephrb  josephrb  99 Nov 16 05:51 {t}.idx\n"
                                                for t, s, _, _ in archives)
        fake_bin(self.d, "hsi", f"""printf '%s\\n' "$*" >> {self.d}/hsi.log; [ -z "$(cat)" ] || echo "read the script" >&2
[ "$1" = -q ] || exit 9
case "$2" in "ls -l "*) cat {self.d}/listing; exit ${{T_LS:-0}} ;; "get - : "*) f=${{2##*/}}; cat "{self.d}/$f"; [ "$f" != "${{T_BAD:-}}" ] ;; *) exit 9 ;; esac""")

    def fetch(self, *args, listing=None, **env):
        (self.d / "listing").write_text(listing or self.listing)
        r = subprocess.run(["bash", "-s", *(args or ("covcmptape",))], input=self.src.encode(), capture_output=True, timeout=60,
                           env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})
        (self.d / "s.out").write_bytes(r.stdout)
        return r

    def unpack(self, name="new"):
        log = io.StringIO()
        with redirect_stdout(log):
            rc = T.main([str(self.d / "s.out"), str(self.d / name)])
        return rc, log.getvalue()

    def test_the_pins_are_the_committed_records(self):
        L = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ll5d/hpss-u/run/cluster"
        listing = (L / "logs/hsi-ls-after.txt").read_text()
        src = (PKG / "unpack_covcmptape.py").read_text()
        rows = [ln.split("\t") for ln in (REPO / "docs/orchestration/state/v2-20261130/v2-covcmp-20261222/projection/COVCMP-ORIGINALS.tsv").read_text().splitlines()[1:]]
        self.assertEqual(len(rows), 1054)
        for tar, real, n in (("toys", 423021056, 600), ("null_roles", 76614656, 454)):
            md5 = re.fullmatch(rf"([0-9a-f]{{32}}) \(md5\) /home/j/josephrb/mnv-ll5d-unfolds-r2-20261116/{tar}.tar\n", (L / f"logs/hashcreate-{tar}.log.txt").read_text())[1]
            self.assertRegex(listing, rf"(?m) {real} .* {tar}\.tar$")
            self.assertIn(f'("{tar}.tar", {real}, "{md5}", {n})', src)
            sums = dict(ln.split("  ")[::-1] for ln in (L / f"manifests/SHA256SUMS.{tar}").read_text().splitlines())
            mine = {f"/{T.BELOW}{r[2]}": r[0] for r in rows if r[1] == f"{tar}.tar"}
            self.assertEqual(mine, {k: sums.get(k) for k in mine})
            self.assertIn(T.BELOW + next(r[2] for r in rows if r[1] == f"{tar}.tar") + "\n", (L / f"logs/htar-{tar}.log.txt").read_text())      # the names inside

    def test_it_round_trips(self):
        r = self.fetch()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn(b"read the script", r.stderr)
        self.assertEqual([ln.rsplit("/", 1)[1] for ln in (self.d / "hsi.log").read_text().splitlines()], ["mnv-ll5d-unfolds-r2-20261116", "toys.tar", "null_roles.tar"])
        self.assertEqual(r.stdout, (self.d / "toys.tar").read_bytes() + (self.d / "null_roles.tar").read_bytes())
        rc, log = self.unpack()
        self.assertEqual(rc, 0, log)
        self.assertEqual({q.name: q.read_bytes() for q in (self.d / "new").iterdir()}, self.kept)
        self.assertEqual(self.unpack()[0], 2)                  # the directory exists

    def test_it_sends_nothing_unless_both_archives_are_listed_at_their_sizes(self):
        lines = self.listing.splitlines()
        for i in (1, 3):
            for new in (None, lines[i].replace(f" {self.archives[i // 2][1]} ", " 7 "), lines[i] + "\n" + lines[i]):
                r = self.fetch(listing="\n".join(lines[:i] + ([new] if new else []) + lines[i + 1:]) + "\n")
                self.assertEqual((r.returncode, r.stdout), (3, b""), new)
        self.assertEqual((self.fetch(T_LS="1").returncode, self.fetch(T_LS="1").stdout), (3, b""))
        for a in (("x",), ("covcmptape", "x")):
            self.assertEqual((self.fetch(*a).returncode, self.fetch(*a).stdout), (2, b""))

    def test_a_failed_get_stops(self):
        for f in ("toys.tar", "null_roles.tar"):
            self.assertEqual(self.fetch(T_BAD=f).returncode, 3)
        self.fetch(T_BAD="toys.tar")
        self.assertEqual(self.unpack()[0], 2)

    def test_unpack_refuses_anything_else(self):
        self.fetch()
        good = (self.d / "s.out").read_bytes()
        toys = self.archives[0][1]
        for name, raw, word in (("short", good[:-1], "bytes, not"), ("long", good + b"x", "bytes, not"), ("a byte", good[:600] + b"X" + good[601:], "md5"),
                                ("the second one", good[:toys + 600] + b"X" + good[toys + 601:], "md5"),
                                ("swapped", good[toys:] + good[:toys], "md5")):
            with self.subTest(name):
                (self.d / "s.out").write_bytes(raw)
                rc, log = self.unpack()
                self.assertEqual(rc, 2)
                self.assertIn(word, log)
        (self.d / "s.out").write_bytes(good)
        text = self.list.read_text()
        first = text.splitlines()[1]
        for new, word in (("0" * 64 + first[64:], "differs from its pin"), (first.replace("toys_0", "toys_9"), "1 listed files are not in it")):
            self.list.write_text(text.replace(first, new))
            self.assertIn("not at its pin", self.unpack()[1])
            with mock.patch.object(T, "LIST_SHA", sha(self.list.read_bytes())):
                self.assertIn(word, self.unpack()[1])
        self.assertFalse((self.d / "new").exists())

    def test_no_writing_command(self):
        code = "\n".join(ln for ln in (PKG / "fetch_covcmptape.sh").read_text().splitlines() if not ln.startswith("#"))
        self.assertIsNone(re.search(r"\b(sbatch|srun|salloc|scancel|scontrol|chmod|mv|cp|ln|touch|rm|rmdir|mkdir|git|tee|put)\b", code))
        self.assertEqual(re.findall(r">(?!&2)[^\n]*", code.replace("2>&1", "")), [])


class GridEdges(unittest.TestCase):
    def test_the_edges_equal_the_committed_records(self):
        self.assertEqual([len(e) - 1 for e in G.edges()], [14, 16, 7, 7, 6])

    def test_one_other_edge_in_any_source_stops(self):
        def moved(d, a):
            return {**d, a: d[a][:2] + [d[a][2] + 0.01] + d[a][3:]}
        conv, rel, ev = G.converter(), G.release(), G.from_event_file()
        for a in G.AXES:
            for f, v in (("converter", moved(conv, a)), ("release", moved(rel, a))):
                with self.subTest(source=f, axis=a), mock.patch.object(G, f, return_value=v), self.assertRaisesRegex(SystemExit, f"STOP .* {a} edges"):
                    G.edges()
        for i, (a, e) in enumerate(ev):
            v = ev[:i] + [(a, e[:-1] + [e[-1] + 1])] + ev[i + 1:]
            with self.subTest(source="ratio file", axis=a), mock.patch.object(G, "from_event_file", return_value=v), self.assertRaisesRegex(SystemExit, f"a 135 ratio file has other {a} edges"):
                G.edges()
        with mock.patch.object(G, "release", return_value={a: e for a, e in rel.items() if a != "q3"}), self.assertRaisesRegex(SystemExit, "q3"):
            G.edges()

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "numpy is not installed")
    def test_the_ratio_builder_reads_the_file(self):
        code = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import f0_ratio139 as f\n"
                "e, s = f.grid_edges(Path(sys.argv[2])); print(s, [x.tolist() for x in e], sep='\\n')")
        builder = REPO / "docs/orchestration/state/v2-20261130/eavail139/binding-f0-ratios"
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "edges.npz"
            for want in (0, 1):   # the second time the file is there, and it must not be overwritten
                r = subprocess.run([sys.executable, "-B", str(PKG / "mk_grid_edges.py"), str(out)], capture_output=True, text=True)
                self.assertEqual(r.returncode, want, r.stdout + r.stderr)
            r = subprocess.run([sys.executable, "-B", "-c", code, str(builder), str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.splitlines(), [sha(out.read_bytes()), str(G.edges())])


if __name__ == "__main__":
    unittest.main()
