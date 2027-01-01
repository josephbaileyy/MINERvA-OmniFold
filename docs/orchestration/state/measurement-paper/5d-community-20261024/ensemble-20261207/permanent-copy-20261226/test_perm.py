#!/usr/bin/env python3
"""Tests of the permanent copies' scripts. Local: no NERSC, no real input.

    python3 -B test_perm.py

For each copy: the committed files are what mk_perm.py writes; the derived package passes the tests of the package it comes from, from the submit to the
fetch; the program that copies is byte for byte the one that copied the 62 input files; and the fetched reports fit the lists."""
import base64
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parent
REPO = str(PKG.parents[6])
sys.path.insert(0, str(PKG))
import check_report as CR  # noqa: E402
import mk_perm as MP  # noqa: E402

COPY_INPUTS = "f1a09193d2a62bac966cfe9c503b87a43483b904d9b09f999f5e74e4ce6604b2"
GOES_ON = "f5d0dfd00836a58039904722341d93019b2cfc3f71b273b3649160e1e2ddaa18"                   # the same with others_edits.py


class Perm(unittest.TestCase):
    def test_the_committed_files_and_the_derived_tests(self):
        self.assertEqual(sorted(p.name for p in PKG.iterdir() if p.is_dir() and p.name.startswith("permcopy")), sorted(MP.COPIES))
        with ThreadPoolExecutor(4) as pool:                                                    # each copy's own tests, side by side
            for copy, found in [(c, pool.submit(self.derived, c)) for c in MP.COPIES]:
                with self.subTest(copy=copy):
                    found.result()

    def derived(self, copy):
        with tempfile.TemporaryDirectory() as d:
            made = MP.package(REPO, copy)
            self.assertEqual(hashlib.sha256(made["copy_inputs.py"]).hexdigest(), GOES_ON if copy in ("permcopy6", "permcopy7") else COPY_INPUTS)
            for n in ("files.tsv", *["weights.tsv"][:copy in MP.WEIGHTS], "submit_remote.sh", "fetch_remote.sh", f"connect_{copy}.sh"):
                self.assertEqual((PKG / copy / n).read_bytes(), made[n], n)
            for n, b in made.items():
                (Path(d) / n).write_bytes(b)
            r = subprocess.run([sys.executable, "-B", f"{d}/test_launch.py"], capture_output=True, text=True, timeout=600, env={**os.environ, "IC_REPO": REPO})
            self.assertEqual(r.returncode, 0, r.stderr[-3000:])
            self.assertIn(f"Ran {7 + (copy in MP.WEIGHTS)} tests in ", r.stderr)

    def test_a_wrong_size_or_sum_stops_the_list(self):
        real = MP.show
        self.addCleanup(setattr, MP, "show", real)
        sha = b"587358a997860d61533dac0610c2098ad2e999b861858c8756714cdb440518d3"       # the first file of the set pool
        zero = b"0" * 64
        for copy, where, old, new in (
                ("permcopy1", "/pool-", b"75162272", b"75162273"), ("permcopy1", "/pool-", sha, zero), ("permcopy1", "copyhome-20261222/files.tsv", sha, zero),
                ("permcopy1", "/pool-", b"pool_b5.npy", b"pool_b6.npy"),
                ("permcopy2", "/fetch_v2batches.sh", b"f270f61dfa67711285816666d1ae7b4558f516b218b5ed77fa394de54c2b4a76", zero),
                ("permcopy2", "/v2b2-", b"b4a76 94055 ", b"b4a76 94056 "),
                ("permcopy2", "/gencmp-20261222T050823Z/s.err", b"150af9161bf79e442941271292fdc3b0d9237f19551c972eff53a49df6a6c267", zero),
                ("permcopy2", "/gencmp-20261222T050823Z/s.err", b" 3094 ", b" 3095 "),
                ("permcopy2", "/gencmpN-20261222T081524Z/remote-commands", b"826959222a5f2f5aaa50eb32cac801e34ffda269bbfb7375b58b845aa37ea3b9", zero),
                ("permcopy2", "/small139-20261223T070045Z/s.err", b"SIZE 95602 out/num/data_b-_j1.npz", b"SIZE 95603 out/num/data_b-_j1.npz"),
                ("permcopy2", "/purity139-20261223T065220Z/s.err", b"a6ee0b10dedbca661732182f4ce9763df167a9609079b9f263aeafb4b4ff051c", zero),
                ("permcopy2", "/fetch_events139.sh", b"3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f", zero),
                ("permcopy2", "/stage139.sh", b"aff31b77096f9e88870fa5dbfc303c9b7da4f3b01270112c0709d465580737e0", zero),
                ("permcopy2", "/stage-20261223T135807Z/s.err", b" 12926 ", b" 12927 "),
                ("permcopy3", "/config-p-b5.json", b"9fcc8dee823d901f94bcbb018b31f37a3b430fb056cbcd56eec75119a6218129", zero),
                ("permcopy3", "/inventory.jsonl", b"\"size\": 850424490", b"\"size\": 850424491"),
                ("permcopy4", "/trial-products.tsv", b"\t6225920\t", b"\t6225921\t"), ("permcopy4", "/all-products.tsv", b"/run/part-3.tar", b"/run/part-2.tar"),
                ("permcopy5", "/s1_npz_sha256.txt", b"bb333f5def7b92aa180eb88d15540ee66592d255e33bdfbb47d311bae414c248", zero),     # the job's list and its receipt
                ("permcopy5", "/s1_receipt.json", b"bb333f5def7b92aa180eb88d15540ee66592d255e33bdfbb47d311bae414c248", zero),       # are two records
                ("permcopy5", "/s1_receipt.json", b"572513768", b"572513769"), ("permcopy5", "/s1_npz_sha256.txt", b"  s1_1P.npz", b"  s1_1P.npy"),
                ("permcopy5", "/s1_receipt.json", b"/mp2/s1/s1_1P.npz", b"/mp2/s2/s1_1P.npz"),
                ("permcopy6", "/run_record.txt", b"  out/runEventLoopOmniFold_1P.root", b"  out/runEventLoopOmniFold_1Q.root"),
                ("permcopy6", "/s.out.txt", b"FILE\t283154109\t", b"FILE\t283154110\t"),
                ("permcopy6", "/s.out.txt", b"ibuchi-evloop-20261123/out/runEventLoopOmniFold_1P.root\tOK", b"ibuchi-evloop-20261123/out/runEventLoopOmniFold_1P.root\tMISSING"),
                ("permcopy7", "/ANATUPLE-SHA256.tsv", b"\t20379530036\t", b"\t20379530037\t"),                                       # two records of the size
                ("permcopy7", "/s.out.txt", b"FILE\t20379530036\t", b"FILE\t20379530037\t"),
                ("permcopy7", "/ANATUPLE-SHA256.tsv", b"MC/StandardMC/Playlist1L/MasterAnaDev_mc_AnaTuple_run00113000_", b"MC/StandardMC/Playlist1M/MasterAnaDev_mc_AnaTuple_run00113000_"),
                ("permcopy7", "/ANATUPLE-SHA256.tsv", b"AnaTuple_run00113000_", b"AnaTuple_run00113999_")):
            hits = []

            def changed(repo, path):
                b = real(repo, path)
                if where not in path:
                    return b
                hits.append(path)
                self.assertIn(old, b)
                return b.replace(old, new)
            MP.show = changed
            with self.subTest(copy=copy, where=where, old=old):
                self.assertRaises(SystemExit, MP.table, REPO, copy)
                self.assertTrue(hits)

    def test_the_look_is_taken_by_its_sum_and_only_one_copy_has_more_time(self):
        real = MP.LOOK_SHA
        self.addCleanup(setattr, MP, "LOOK_SHA", real)
        MP.LOOK_SHA = "0" * 64
        self.assertRaises(SystemExit, MP.table, REPO, "permcopy6")
        MP.LOOK_SHA = real
        limits = {c: re.findall(r"^J=(\w+); ACC=m3246; TL=(\S+)$", (PKG / c / "submit_remote.sh").read_text(), re.M) for c in MP.COPIES}
        self.assertEqual(limits, {c: [(v[1], "10:00:00" if c == "permcopy7" else "01:00:00")] for c, v in MP.COPIES.items()})

    def test_what_the_lists_name(self):
        rows = {c: [x.split("\t") for x in (PKG / c / "files.tsv").read_text().splitlines()[1:]] for c in MP.COPIES}
        paths = [r[2] for c in rows for r in rows[c]]
        self.assertEqual((len(paths), len(set(paths))), (49 + 5070 + 14 + 30 + 12 + 13 + 54,) * 2)      # no file is in two copies
        self.assertEqual([p for p in paths if p.startswith("ll5d139-staged-")], ["ll5d139-staged-20261224/s1/s1_assembly.npz", "ll5d139-staged-20261224/cresp.npz"])
        self.assertEqual([p for p in paths if p.startswith("s5p-20260926/")], ["s5p-20260926/gen5d/mnvtune_v1_xsec5d.npz"])
        self.assertFalse([p for p in paths if "_ALL_" in p])
        self.assertEqual([r[2] for r in rows["permcopy5"]], [f"measurement-paper/phase1/mp2/s1/s1_1{x}.npz" for x in "ABCDEFGLMNOP"])      # the twelve run periods
        self.assertEqual(sorted(r[2] for r in rows["permcopy6"]), sorted(f"ibuchi-evloop-20261123/out/runEventLoopOmniFold_{x}.root"
                                                                        for x in ["1" + c for c in "ABCDEFGLMNOP"] + ["MEFHC"]))
        events = {p: (s, n) for s, n, _, p in (x.split("\t") for x in MP.show(REPO, MP.EVSUMS).decode().splitlines()[1:])}      # every file of the four periods, each with
        self.assertEqual({r[2].removeprefix(MP.EVFOLDER): (r[4], r[3]) for r in rows["permcopy7"]},                            # the sum and size of October
                         {p: v for p, v in events.items() if p.startswith(tuple(f"MC/StandardMC/Playlist1{x}/" for x in "LBOP"))})
        weights = [x.split("\t")[0] for x in (PKG / "permcopy4/weights.tsv").read_text().splitlines()[1:]]
        runs = {p.split("/")[0] for p in weights}
        self.assertEqual((len(weights), runs), (360, {r[2].split("/")[0] for r in rows["permcopy4"]}))      # weights and products of the same runs
        self.assertFalse({r[2] for r in rows["permcopy4"]} & set(weights))                           # the weights are compared, not copied
        for i in (1, 2):                                                                       # names of jobs, folders and copies are all different
            self.assertEqual(len({v[i] for v in MP.COPIES.values()}), len(MP.COPIES))
        self.assertTrue(all(v[1].startswith("enscopy_") for v in MP.COPIES.values()))


class Report(unittest.TestCase):
    def test_the_fetched_reports_fit_the_lists_and_each_fault_is_noticed(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "check_report.py")], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, (PKG / "receipts/COMPARED.txt").read_text()), r.stderr)
        copy, raw = "permcopy3", (PKG / CR.FETCHES["permcopy3"] / "s.out.txt").read_bytes()
        listed, dest = (PKG / copy / "files.tsv").read_bytes(), CR.TARGET + MP.COPIES[copy][2]
        self.assertEqual(CR.problems(raw, b"0\n", listed, dest)[0], [])
        head, body = re.search(rb"== cat run/REPORT-63991164\.tsv sha256=(\w{64}) bytes=\d+\n", raw), CR.block(raw, b"run/REPORT-63991164.tsv")
        sums = body.splitlines()[5].split(b"\t")[6]

        def put(new):                                                     # another report, with the right size and sum of its own
            digest = hashlib.sha256(new).hexdigest().encode()
            line = b"== cat run/REPORT-63991164.tsv sha256=%s bytes=%d\n" % (digest, len(new))
            return raw[:head.start()] + line + new + raw[head.end() + len(body):]
        rows = body.splitlines(keepends=True)
        for why, out, code, want in (("a sum read at the source", put(body.replace(sums, b"0" * 64, 1)), b"0", "the sums differ"),
                                     ("a missing row", put(b"".join(rows[:-1])), b"0", "rows are not the list's"),
                                     ("a swapped pair", put(b"".join([*rows[:-2], rows[-1], rows[-2]])), b"0", "rows are not the list's"),
                                     ("another target", put(body.replace(b"\t/global/cfs", b"\t/global/xfs", 1)), b"0", "another source, target or result"),
                                     ("a moved access time", raw.replace(b"access_times_moved=0", b"access_times_moved=1"), b"0", None),
                                     ("a STOP file", raw.replace(b"== ABSENT run/STOP", b"== cat run/STOP"), b"0", "STOP file"),
                                     ("a failed job", raw.replace(b"|COMPLETED|0:0|", b"|FAILED|1:0|"), b"0", "COMPLETED"),
                                     ("a failed fetch", raw, b"3", "didn't end with 0")):
            with self.subTest(why):
                self.assertNotEqual((out, code), (raw, b"0"))
                try:
                    bad = CR.problems(out, code, listed, dest)[0]
                except ValueError as e:
                    bad = [str(e)]
                self.assertTrue(bad and (want is None or any(want in b for b in bad)), bad)
        self.assertTrue(CR.problems(raw, b"0", listed + b"\n", dest)[0])

    def test_the_weights_table_of_permcopy4(self):
        copy = "permcopy4"
        raw, listed, asked = (PKG / CR.FETCHES[copy] / "s.out.txt").read_bytes(), *((PKG / copy / n).read_bytes() for n in ("files.tsv", "weights.tsv"))
        dest = CR.TARGET + MP.COPIES[copy][2]
        self.assertEqual(CR.problems(raw, b"0\n", listed, dest, asked)[0], [])
        self.assertTrue(CR.problems(raw, b"0\n", listed, dest)[0])                               # without the second list the last line isn't the right one
        head, body = re.search(rb"== cat run/WEIGHTS-64033451\.tsv sha256=(\w{64}) bytes=\d+\n", raw), CR.block(raw, b"run/WEIGHTS-64033451.tsv")
        rows = body.splitlines(keepends=True)
        path, size, read, accepted, _ = rows[1].split(b"\t")

        def put(new):
            return raw[:head.start()] + b"== cat run/WEIGHTS-64033451.tsv sha256=%s bytes=%d\n" % (hashlib.sha256(new).hexdigest().encode(), len(new)) + new + raw[head.end() + len(body):]
        for why, new, want in (("another sum read", body.replace(b"\t" + read + b"\t", b"\t" + b"0" * 64 + b"\t", 1), "not the accepted weights"),
                               ("another size", body.replace(b"\t" + size + b"\t", b"\t1\t", 1), "not the accepted weights"),
                               ("a row that isn't right", body.replace(b"\tright\n", b"\tanother sha256\n", 1), "not the accepted weights"),
                               ("a missing row", b"".join(rows[:-1]), "rows are not the list's")):
            with self.subTest(why):
                self.assertNotEqual(new, body)
                bad = CR.problems(put(new), b"0\n", listed, dest, asked)[0]
                self.assertTrue(any(want in b for b in bad), bad)


class Sums(unittest.TestCase):
    """take_sums.py on a made-up fetch of the real form."""
    PW, STORE = "fv5d-trial-20261227T000000Z", "/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226/"

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.files = {"logs/job-0.out": b"a log with a line\n== cat x sha256=" + b"0" * 64 + b" bytes=3\n== SIZES\nend=x rc=0\n", "logs/job-0.err": b"", "run/log/DONE-0": b"ok\n",
                      "run/log/part-0/env.log": b"no newline at the end", "run/log/part-0/SHA256SUMS": b"s\n", "run/part-0.tsv": b"t\n", "run/part-0.tar": bytes(range(256)) * 40}
        rows = ["\t".join(("run", "class", "weights_path", "weights_bytes", "weights_sha256", "push_text_sha256"))]
        rows += [f"r{i}\tdetector\t{self.STORE}{self.PW}/detector/r{i}.w.npz\t{100 + i}\t{i:064x}\t{i + 99:064x}" for i in range(8)]
        self.members = ("\n".join(rows) + "\n").encode()

    def raw(self, sent=None):
        b = f"host=h start=s PW=/pscratch/sd/j/josephrb/{self.PW}\n1|job|\n".encode()
        for n in ("logs/job-0.out", "logs/job-0.err", None, "run/log/DONE-0", "run/log/part-0/env.log", "run/log/part-0/SHA256SUMS", "run/part-0.tsv", "run/part-0.tar"):
            if n is None:
                b += b"== ABSENT run/log/STOP-0\n"
                continue
            v, kind = self.files[n], "gz64" if n.startswith("run/part-") else "cat"
            b += f"== {kind} {n} sha256={hashlib.sha256(v).hexdigest()} bytes={len(v)}\n".encode() + (base64.encodebytes(gzip.compress(v)) if kind == "gz64" else v) + f"== END {n}\n".encode()
        return b + b"== SIZES\n12 job.jobid\n" + b"".join(f"{len(v)} {n}\n".encode() for n, v in sorted(self.files.items())) + b"end=e rc=0\n"

    def take(self, raw=None, members=None, ok=True):
        with tempfile.TemporaryDirectory(dir=self.d) as o:
            o = Path(o)
            (o / "s.out").write_bytes(raw or self.raw())
            (o / "m.tsv").write_bytes(members or self.members)
            (o / "m.tsv.check.json").write_text(json.dumps({"pass": ok, "step": "trial", "runs": 8, "members_sha256": hashlib.sha256(self.members).hexdigest()}))
            r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "take_sums.py"), "trial", str(o / "s.out"), str(o / "m.tsv"), str(o)], capture_output=True, text=True)
            return r, {p.name: p.read_text() for p in o.glob("trial-*.tsv")}

    def test_the_lists_and_what_stops_them(self):
        r, made = self.take()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(made["trial-products.tsv"], "path\tbytes\tsha256\n" + "".join(
            f"{self.PW}/{n}\t{len(v)}\t{hashlib.sha256(v).hexdigest()}\n" for n, v in sorted(self.files.items()) if v))
        w = made["trial-weights.tsv"].splitlines()
        self.assertEqual((len(w), w[1], w[2]), (17, f"{self.PW}/detector/r0.w.npz\t100\t{0:064x}", f"{self.PW}/detector/r0.push.txt\t-\t{99:064x}"))
        self.assertIn("not in the list: job.jobid, logs/job-0.err\n", r.stdout)
        raw, m = self.raw(), self.members
        for why, args in {"another archive": {"raw": raw.replace(hashlib.sha256(self.files["run/part-0.tar"]).hexdigest().encode(), b"0" * 64)},
                          "another log": {"raw": raw.replace(b"no newline", b"no Newline")}, "a longer log": {"raw": raw.replace(b"at the end==", b"at the end ==")},
                          "a missing file": {"raw": raw.replace(b"== cat run/log/DONE-0 sha256=" + hashlib.sha256(b"ok\n").hexdigest().encode() + b" bytes=3\nok\n== END run/log/DONE-0\n", b"")},
                          "a STOP": {"raw": raw.replace(b"== ABSENT run/log/STOP-0\n", b"")}, "a failed fetch": {"raw": raw.replace(b"end=e rc=0", b"end=e rc=3")},
                          "another step": {"raw": raw.replace(b"/fv5d-trial-", b"/fv5d-all-", 1)}, "another size": {"raw": raw.replace(b"\n10240 run/part-0.tar\n", b"\n10241 run/part-0.tar\n")},
                          "no PASS": {"ok": False}, "another members.tsv": {"members": m.replace(b"\t100\t", b"\t101\t")}}.items():
            with self.subTest(why):
                self.assertNotEqual(args.get("raw", b""), raw)
                r, made = self.take(**args)
                self.assertEqual((r.returncode, made), (1, {}), r.stdout)
                self.assertIn("STOP: ", r.stderr)
        for old, new in ((b"/detector/r3.w", b"/other/r3.w"), (b"/r3.w.npz", b"/r2.w.npz"), (self.PW.encode() + b"/detector/r5", b"fv5d-all-20261227T000000Z/detector/r5"), (b"\t104\t", b"\t0\t")):
            self.members = m.replace(old, new)                                                      # with a note that fits
            self.assertNotEqual(self.members, m)
            self.assertEqual(self.take()[0].returncode, 1, old)


if __name__ == "__main__":
    unittest.main()
