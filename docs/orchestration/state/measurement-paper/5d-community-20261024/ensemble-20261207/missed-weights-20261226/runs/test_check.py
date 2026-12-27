#!/usr/bin/env python3
"""Tests of unpack.py and check_runs.py on made-up files of the trial's eight runs. Local: no NERSC, no real input, no unfolding.

    python3 -I -B test_check.py"""
import base64
import contextlib
import gzip
import io
import json
import shutil
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

PKG = Path(__file__).resolve().parent
sys.path.insert(0, str(PKG))
import check_runs as CR  # noqa: E402
import unpack  # noqa: E402

WANTED = CR.fv_batch.select(PKG / "runs.tsv", "first")


def npz(**a):
    b = io.BytesIO()
    np.savez(b, **a)
    return b.getvalue()


def run_files(r, xsec, change=None):
    """The files of one run as fv_member.py leaves them, with this package's keys, and its line in the table."""
    own = "a" * 64 if r["swap"] else "-"
    read = {n.rsplit("_", 1)[1].removesuffix(".npy"): s for n, _, s in r["own"] if not n.endswith("_denom_nd.npy")}
    if r["swap"]:
        read["wt"] = own
    if change == "other-weights":
        read["wr"] = "b" * 64
    if change == "not-swapped":
        own = read["wt"] = next(s for n, _, s in r["own"] if n.endswith("_wt.npy"))
    universe = r["argv"][-1] if r["own"] else None
    header = {"universe": "Flux:9" if change == "header" else universe, "bank_weight_sha256": read} if r["own"] else {"ratio_sha256": "0" if change == "header" else r["shared"][-1][2]}
    f = {"meta": np.array(json.dumps(header)), "xsec_flat": xsec}
    product = npz(**f)
    flux = int(universe.split(":")[1]) if r["own"] and universe.startswith("Flux:") else -1
    names = {"run": r["run"], "product_sha256": CR.sha(product), "weights_sha256": "e" * 64, "own_wt_sha256": read.get("wt", ""), "flux_universe": flux}
    if (change or "").startswith("names-"):
        names[change[6:]] = 7 if change == "names-flux_universe" else "S1_other"
    union = npz(union_xsec=xsec[:4], meta=np.array(json.dumps({"product_identity_sha256": CR.common.product_identity_sha256(f)})))
    sums = np.arange(272.0).reshape(17, 16)
    added = npz(**{k: np.array(v) for k, v in names.items()}, sum=sums, sum_stored=sums, sum_released=sums * (1 + (2e-12 if change == "added" else 0)))
    controls = {"product": {"pass": True}, "completeness": {"pass": True, "limit": r["limit"], "max_off_one": 2e-3 if change == "completeness" else 1e-7}}
    if r["known"]["weights"] and change != "released":
        controls["released"] = {"pass": True}
    rec = {"verdict": "FAIL" if change == "verdict" else "PASS", "variables": ["pt", "pz", "eavail", "q3", "W"], "writer": r["writer"], "controls": controls, "w_sha256": "c" * 64, "xsec_sha256": CR.sha(xsec.tobytes()),
           "product": {"sha256": CR.sha(product)}, "union": {"sha256": CR.sha(union)}, "added": {"sha256": CR.sha(added)}, "push_text": {"gives_every_push_weight": True, "sha256": "d" * 64},
           "bank_weight_sha256": read if r["own"] else None, "weights": {"path": f"/store/{r['class']}/{r['run']}.w.npz", "bytes": 130, "sha256": "e" * 64}}
    if change == "side":
        union = npz(union_xsec=xsec[:4] * 2, meta=np.array("{}"))
    line = [r["run"], r["class"], "PASS", "700", rec["w_sha256"], rec["xsec_sha256"], rec["weights"]["path"], "130", ("f" if change == "table" else "e") * 64, own]
    return {"record.json": json.dumps(rec).encode(), "product/p.npz": product, "record.union.npz": union, "record.added.npz": added, "log.txt": b"log"}, line


class Check(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.x = {r["run"]: np.arange(8.0) + i for i, r in enumerate(WANTED)}

    def go(self, run=None, change=None, drop=None, other=None, changed=5, equal=(), swap=(), log="a1" * 32):
        """Makes the trial's files, sends them through a made-up fetch and unpack.py, and checks them. The known answers are those of the made-up runs."""
        known = {n: CR.sha(x.tobytes()) for n, x in self.x.items()}
        (self.d / "report.json").write_text(json.dumps({"passed": True, "sha256": {"miss_map.npz": "a1" * 32}, "variations": {"Flux_0": {"missed_weights_changed": 7}, "MaRES_0": {"missed_weights_changed": changed}}}))
        wanted = [r | {"known": r["known"] | {"xsec": known[r["run"]] if r["known"]["xsec"] else None}} for r in WANTED]
        table = "run\txsec_sha256\n" + "".join(f"{r['run'].removeprefix('old_')}\t{r['known']['xsec']}\n" for r in wanted if r["known"]["xsec"])
        tar, lines = io.BytesIO(), [CR.fv_batch.HEAD]
        with tarfile.open(fileobj=tar, mode="w") as t:
            for r in wanted:
                if r["run"] == drop:
                    continue
                files, line = run_files(r, self.x[r["run"]] + (1e-9 if r["run"] == other else 0), change if r["run"] == run else None)
                if r["run"] in swap:                                                       # two runs with each other's sums
                    twin, = [w for w in wanted if w["run"] in swap and w is not r]
                    files["record.added.npz"] = run_files(twin, self.x[twin["run"]])[0]["record.added.npz"]
                    files["record.json"] = json.dumps(json.loads(files["record.json"]) | {"added": {"sha256": CR.sha(files["record.added.npz"])}}).encode()
                lines.append("\t".join(line) + "\n")
                for n, b in files.items():
                    info = tarfile.TarInfo(f"{r['run']}/{n}")
                    info.size = len(b)
                    t.addfile(info, io.BytesIO(b))
        sent = "".join(f"== gz64 run/part-0.{x} sha256={CR.sha(b)} bytes={len(b)}\n{base64.encodebytes(gzip.compress(b)).decode()}== END run/part-0.{x}\n"
                       for x, b in (("tsv", "".join(lines).encode()), ("tar", tar.getvalue())))
        line = f"job=5 part=0 of 1 node=n commit=c selection=first map={log} start=t\nmore"
        head = f"== cat logs/job-0.out sha256={CR.sha(line.encode())} bytes={len(line)}\n{line}== END logs/job-0.out\n"
        (self.d / "s.out").write_text("before\n" + head + sent + "end\n")
        home, out = self.d / "home", self.d / "members.tsv"
        shutil.rmtree(home, ignore_errors=True)
        out.unlink(missing_ok=True)
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(unpack.main([str(self.d / "s.out"), str(home), "1"]), 0)
            (self.d / "known.tsv").write_text(table)
            with mock.patch.object(CR.fv_batch, "select", lambda *a: wanted), mock.patch.object(CR.KA, "table", lambda *a: table), \
                 mock.patch.object(CR.KA, "product", lambda c, n: {"xsec_flat": self.x[n] + (n not in equal)}), \
                 mock.patch.object(CR.KA, "side_file", lambda c, n: {"union_xsec": self.x[n if n in self.x and n != "S1_Flux_0" else "old_" + n][:4]}), mock.patch.object(CR, "HERE", self.d):
                rc = CR.main(["--step", "trial", "--files", str(home), "--copies", str(self.d), "--match", str(self.d / "report.json"), "--out", str(out)])
        record = self.d / "members.tsv.check.json"
        self.assertEqual((out.exists(), record.exists()), (rc == 0, rc == 0))
        if rc == 0:
            self.assertEqual(json.loads(record.read_text()), {"pass": True, "step": "trial", "runs": 8, "members_sha256": CR.sha(out.read_bytes())})
            record.unlink()
        return rc, said.getvalue()

    def test_a_whole_trial(self):
        rc, said = self.go()
        self.assertEqual(rc, 0, said)
        self.assertIn("8 of 8 runs read; classifier as text for 8; largest |c - 1| of the 2 runs with a limit: 1e-07", said)
        self.assertEqual((said.count("the same numbers as version 2's"), said.count("DIFFERENT")), (6, 0))
        rows = [x.split("\t") for x in (self.d / "members.tsv").read_text().splitlines()]
        self.assertEqual((rows[0], len(rows)), (CR.HEAD, 9))
        row, = [dict(zip(rows[0], x)) for x in rows if x[0] == "S1_Flux_0"]
        self.assertEqual((row["own_wt_sha256"], row["weights_path"], row["push_text_sha256"]), ("a" * 64, "/store/own-weights/S1_Flux_0.w.npz", "d" * 64))

    def test_each_fault_is_seen(self):
        for run, change, why in (("S1_Flux_0", "verdict", "record FAIL"), ("S1_Flux_0", "completeness", "|c - 1| up to 0.002"), ("S1_MaRES_0", "not-swapped", "are the original ones, but the match changes 5"), ("S1_MaRES_0", "header", "names Flux:9"), ("ms139_nuwro", "header", "another starting shape"),
                                 *((run, f"names-{k}", "belong to another run") for run in ("S1_Flux_0", "S1_MaRES_0") for k in ("run", "product_sha256", "weights_sha256", "own_wt_sha256", "flux_universe")),
                                 ("S1_MaRES_0", "other-weights", "read other weights"), ("old_S1_Flux_0", "other-weights", "read other weights"), ("S1_GEANT_Neutron_0", "released", "event weights"),
                                 ("ms139_nuwro", "side", "a file isn't the one in the record"), ("ms139_nuwro", "table", "name other weights"), ("ms139_tune_v1", "added", "differ from the central")):
            rc, said = self.go(run, change)
            self.assertEqual((rc, said.count("FAULT")), (1, 2 if change in ("side", "table") else 1), change + said)
            self.assertIn(f"FAULT {run}: ", said)
            self.assertIn(why, said)

    def test_a_variation_that_the_match_leaves_as_it_was(self):
        rc, said = self.go("S1_MaRES_0", "not-swapped", changed=0, equal=("S1_MaRES_0",))
        self.assertEqual((rc, "leave as they were: MaRES_0\n" in said, "equals version 2's old one: 1 of 2: S1_MaRES_0\n" in said), (0, True, True), said)
        rc, said = self.go(changed=0)                                             # it changed although it must not
        self.assertEqual((rc, "are not the original ones, but the match changes 0" in said, "differs from version 2's old one" in said), (1, True, True), said)

    def test_a_report_of_another_map(self):
        for log in ("b2" * 32, "none"):
            with self.assertRaisesRegex(SystemExit, "^the report belongs to the map (a1){32}, but the job's parts ran with: \\['" + ("-" if log == "none" else log)):
                self.go(log=log)
            self.assertFalse((self.d / "members.tsv").exists())

    def test_an_old_product_under_a_new_name(self):
        rc, said = self.go(equal=("S1_Flux_0",))
        self.assertEqual((rc, "FAULT S1_Flux_0: its cross section equals version 2's old one" in said), (1, True), said)

    def test_two_runs_with_each_others_sums(self):
        for pair in (("S1_Flux_0", "S1_MaRES_0"), ("S1_MaRES_0", "S1_GEANT_Neutron_0")):
            rc, said = self.go(swap=pair)
            self.assertEqual((rc, [f"FAULT {r}: the sums of the events without a true q3 or W belong to another run" in said for r in pair]), (1, [True, True]), said)

    def test_a_missing_run_and_another_answer(self):
        rc, said = self.go(drop="S1_MaRES_0")
        self.assertEqual((rc, "FAULT S1_MaRES_0: missing" in said), (1, True))
        for run in ("ms139_gibuu", "old_S1_Flux_0", "S1_GEANT_Neutron_0"):
            rc, said = self.go(other=run)
            self.assertEqual((rc, f"FAULT {run}: not version 2's cross section" in said), (1, True), said)
        self.assertEqual(self.go(other="S1_Flux_0")[0], 0)                      # a new run has no known answer

    def test_the_unpacking_refuses(self):
        self.go()
        good = (self.d / "s.out").read_text()
        i = good.index("\n", good.index("== gz64 run/part-0.tsv")) + 30
        for bad in (good[:i] + ("A" if good[i] != "A" else "B") + good[i + 1:], good.replace("END run/part-0.tar", "END run/part-1.tar"), good[:i - 40] + good[i - 40:].replace("bytes=", "bytes=1", 1)):
            (self.d / "s.out").write_text(bad)
            with self.assertRaises(SystemExit):
                unpack.main([str(self.d / "s.out"), str(self.d / "home2"), "1"])
            self.assertFalse((self.d / "home2").exists())
        (self.d / "s.out").write_text(good.replace("a1" * 32, "b2" * 32))          # a log that changed on the way names no map
        with contextlib.redirect_stdout(io.StringIO()):
            unpack.main([str(self.d / "s.out"), str(self.d / "home2"), "1"])
        self.assertEqual((self.d / "home2/maps.tsv").read_text(), "0\t-\n")

    def test_the_list_of_runs(self):
        """The list and the known answers belong together, and each class has what RULES.md says."""
        known = {x.split("\t")[0]: x.split("\t")[1] for x in (PKG / "known.tsv").read_text().splitlines()[1:]}
        rest = CR.fv_batch.select(PKG / "runs.tsv", "rest")
        n = {}
        for r in [*WANTED, *rest]:
            n[r["class"]] = n.get(r["class"], 0) + 1
            is_new = r["class"] == "own-weights"
            self.assertEqual((r["swap"], r["limit"], r["known"]), (1, 1e-3, {"weights": False, "xsec": None}) if is_new else
                             (0, None, {"weights": r["class"] != "starting-shape", "xsec": known[r["run"].removeprefix("old_")]}), r["run"])
            self.assertEqual("/ensemble-refree-leg-20261211/main/r1/" in r["released"][0], not r["known"]["weights"])
            self.assertEqual(r["argv"][r["argv"].index("--iters") + 1], "5")
            self.assertTrue(all(len(s) == 64 and p.startswith("/pscratch/sd/j/josephrb/") for _, p, s in r["shared"] + r["own"]))
        self.assertEqual((n, len(WANTED), len(known)), ({"own-weights": 167, "old-weights": 1, "detector": 8, "starting-shape": 4}, 8, 13))
        self.assertEqual({r["class"] for r in WANTED}, set(n))


if __name__ == "__main__":
    unittest.main()
