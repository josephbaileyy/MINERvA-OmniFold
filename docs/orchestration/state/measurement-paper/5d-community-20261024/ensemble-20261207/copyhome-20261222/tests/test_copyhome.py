#!/usr/bin/env python3
"""Tests of copyhome-20261222 (local; no NERSC, stdlib only).   python3 -B tests/test_copyhome.py [-v]

The remote script runs on synthetic files at the real relative paths, with only the /pscratch root and the pins rewritten."""
import hashlib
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
import unpack as U  # noqa: E402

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
        for w in ("ms139", "closure", "central", "pool", "ptruth", "carbon135", "period2d", "v2members", "v1replay", "v2added"):
            with self.subTest(w):
                r = self.fetch(w)
                self.assertEqual(r.returncode, 0, r.stderr[-800:])
                rc, log = self.unpack(w, name=w)
                self.assertEqual(rc, 0, log)
                want = {p: (self.root / p).read_bytes() for x, _, _, p in self.rows if x == w}
                got = {str(q.relative_to(self.d / w)): q.read_bytes() for q in (self.d / w).rglob("*") if q.is_file()}
                self.assertEqual(got, want)

    def test_the_partial_sets_round_trip_and_report_a_missing_file(self):
        for w in ("dnrepeat", "run5a"):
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
        for w in ("dnrepeat", "run5a"):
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
                  ("gencmpN", PW.replace("139", "H139"), "0" * 64), ("native", "x"), ("ptruth", "x"), ("carbon135", "x"), ("dnrepeat", "x"), ("run5a", "x"), ("period2d", "x"), ("v2members", "x"), ("v1replay", "x"), ("v2added", "x")):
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
    def setUp(self):
        self.d = Path(fts.mkdtemp("copyhome-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        src = (PKG / "connect_copyhome.sh").read_text()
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
        (self.pkg / "connect_copyhome.sh").write_text(self.head + (tail or self.tail))
        self.sha = sha((self.pkg / "connect_copyhome.sh").read_bytes())

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / "connect_copyhome.sh"), *args], capture_output=True, text=True, timeout=60,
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
        h = "a" * 64
        for bad in ((), ("fetch",), ("ms139", "x"), ("closure", "--check-only", "x"), ("gencmp",), ("gencmp", PW), ("gencmp", PW, "zz"),
                    ("gencmp", "x; id", h), ("gencmp", PW, h, "x"), ("gencmpH", PW, h), ("gencmpH", PW.replace("139", "H139"), "zz"),
                    ("gencmpN", PW.replace("139", "H139"), h), ("native", "x")):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        for good in (("ms139",), ("closure",), ("central",), ("pool",), ("gencmp", PW, h), ("gencmpH", PW.replace("139", "H139"), h),
                     ("gencmpN", PW.replace("139", "N139"), h), ("native",), ("ptruth",), ("carbon135",), ("dnrepeat",), ("run5a",), ("period2d",), ("v2members",), ("v1replay",), ("v2added",)):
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


if __name__ == "__main__":
    unittest.main()
