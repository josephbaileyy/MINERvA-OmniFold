"""Tests of v2_run_periods. The reference is version 1's own reader, fd_ct_periods.run_periods, run on its own synthetic
directory; the same unfolds and truths are then given to this program as a version-2 class. No real product is read.

    python3 -I -B nd-unfolding/tests/test_v2_run_periods.py"""
import copy
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ND), str(ND / "tests")]
import test_fd_ct_periods as tp  # noqa: E402  (version 1's synthetic run directory)
import v2_run_periods as vp  # noqa: E402

E = ND.parent / "docs/orchestration/state/measurement-paper/5d-community-20261024"
TABLE = E / "ensemble-20261207/arrays-a-20261210/tables/arrays-a-periods139.json"
ROSTER = E / "ensemble-20261207/arrays-a-20261210/tables/rosters/periods-139.tsv"
READOUT_135 = E / "fd/readout/fd_ct_5b_periods.json"

SOURCE = "5" * 64


def sha(b) -> str:
    return hashlib.sha256(b if isinstance(b, bytes) else Path(b).read_bytes()).hexdigest()


class World(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="v2per-")).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.tmp)
        v1 = tp.Periods()
        v1.tmp = cls.tmp / "v1"
        (v1.tmp / "out").mkdir(parents=True)
        cls.t = v1.tree().write()
        g5a = {P: np.random.default_rng(5).normal(0, 0.01, 16).tolist() for P in vp.PER}
        p5a = cls.t.with_5a(g5a)
        assert v1.control(cls.t) == 0, v1.stderr
        cls.t.write_periods()
        assert v1.periods(cls.t, p5a) == 0, v1.stderr
        cls.v1 = v1.readout(cls.t)
        with np.load(cls.t.t.s1) as z:                          # version 1's assembly, marked as the converter marks it
            a = {k: z[k] for k in z.files if k != "meta"}
        cls.arrays = a
        cls.s1 = cls.assembly(cls.tmp / "s1.npz")
        cls.rows, cls.members = [], []
        for P in vp.PER:
            lat, bkg = cls.t.dumps[P]
            for b in (None, *vp.cp.BOOT[P]):
                src = vp.cp.unf_path(cls.t.B, P, b)
                cls.rows.append({**{c: "-" for c in vp.va.MANIFEST_COLUMNS}, "member": src.name, "product": f"{P}/{src.name}",
                                 "product_sha256": sha(src), "side": f"{P}/x.union.npz", "side_sha256": "e" * 64})
                cls.members.append({"name": src.name.removesuffix(".npz"),
                                    "producer_argv": ["--expect-npz-sha256", sha(lat), "--expect-bkg-sha256", sha(bkg)]})

    @classmethod
    def assembly(cls, path, **meta):
        np.savez(path, **cls.arrays, meta=json.dumps({
            "schema": "s1-assembly/1", "definition": "139", "converted_from": {"schema": "v2-s1-assembly/1", "npz_sha256": SOURCE}, **meta}))
        return path

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="t-", dir=self.tmp))

    def put(self, name, raw) -> dict:
        (self.d / name).write_bytes(raw if isinstance(raw, bytes) else json.dumps(raw).encode())
        return {"path": name, "sha256": sha(self.d / name)}

    def go(self, rows=None, members=None, stems=None, report=None, exposure=None, truths=None, **change):
        rows, cols = self.rows if rows is None else rows, vp.va.MANIFEST_COLUMNS
        man = self.put("m.tsv", "\n".join([vp.va.MANIFEST_HEADER, "\t".join(cols), *("\t".join(r[c] for c in cols) for r in rows), ""]).encode())
        stems = [m["name"] for m in self.members] if stems is None else stems
        roster = self.put("r.tsv", "\n".join([vp.va.ROSTER_HEADER, "\t".join(vp.va.ROSTER_COLUMNS),
                                              *(f"139\tC_PL,5D\ts5p_numerics\t{s}\t{'a' * 64}" for s in stems), ""]).encode())
        rep = {"schema": "ensemble-class-verify/1", "C-COMPLETE": {"pass": True}, "C-REPEAT": {"pass": True},
               "manifest": {"sha256": man["sha256"]}, **(report or {})}
        pin = lambda p: {"path": str(p), "sha256": sha(p)}
        doc = {"schema": "v2-run-periods-inputs/1", "definition": "139", "h2_definition": pin(tp.DEFINITION), "assembly": pin(self.s1), "source_assembly_sha256": SOURCE,
               "cresp": pin(self.t.t.cresp), "rosters": [roster], "manifest": man, "report": self.put("report.json", rep),
               "members_table": self.put("table.json", {"schema": "ensemble-arrays-a/1", "class": "periods139",
                                                         "members": self.members if members is None else members}),
               "root": str(self.t.B / "unf"), "truths": truths or {P: pin(self.t.B / f"truth/truth_{P}.npz") for P in vp.PER},
               "exposure": self.put("e.json", exposure or {"schema": "fd-ct-5b-periods/1", "constants": {
                   "exposure_share": self.v1["constants"]["exposure_share"]}}), "readout_5a": pin(self.t.readout_5a), **change}
        inp = self.put("in.json", {k: v for k, v in doc.items() if v != "DROP"})
        vp.run(self.d / "in.json", inp["sha256"], self.d / "out.json")
        return json.loads((self.d / "out.json").read_text())

    def refused(self, text, **kw):
        with self.assertRaises(SystemExit) as c:
            self.go(**kw)
        self.assertIn(text, str(c.exception))
        self.assertFalse((self.d / "out.json").exists())

    def close(self, a, b, at=""):
        self.assertEqual(type(a), type(b), at)
        if isinstance(a, dict):
            self.assertEqual(set(a), set(b), at)
            for k in a:
                self.close(a[k], b[k], f"{at}/{k}")
        elif isinstance(a, list):
            self.assertEqual(len(a), len(b), at)
            for i, (x, y) in enumerate(zip(a, b)):
                self.close(x, y, f"{at}[{i}]")
        elif isinstance(a, float):
            self.assertLessEqual(abs(a - b), 1e-12 * max(1, abs(b)), at)
        else:
            self.assertEqual(a, b, at)

    def test_it_is_version_1s_readout(self):
        o = self.go()
        self.assertEqual(o["schema"], self.v1["schema"])
        for k in ("cells", "cell_sets", "comparisons", "C_PL5D", "g_vs_5A", "sigma_rel_M"):
            self.close(o[k], self.v1[k], k)
        for k in set(self.v1["constants"]) - {"metric", "noise"}:
            self.close(o["constants"][k], self.v1["constants"][k], k)
        for k in ("s1_npz", "cresp", "definition", "readout_5a"):
            self.assertEqual(o["inputs_sha256"][k], {**self.v1["inputs_sha256"], "readout_5a": sha(self.t.readout_5a),
                                                     "s1_npz": sha(self.s1), "cresp": sha(self.t.t.cresp)}[k])
        self.assertEqual(o["inputs_sha256"]["unfolds"], {P: self.v1["inputs_sha256"]["unfolds"][P] for P in vp.PER})
        self.assertEqual((o["status"], o["definition"], o["C_PL5D"]["rank"]), ("PRELIMINARY", "139", 2))
        self.assertGreater(np.max(np.abs(o["C_PL5D"]["C_PL5D_rel"])), 1e-6)

    def test_without_5a_only_the_comparison_with_it_is_missing(self):
        o = self.go(readout_5a=None)
        self.assertIsNone(o["inputs_sha256"]["readout_5a"])
        for P in vp.PER:
            self.assertEqual(set(o["g_vs_5A"]["periods"][P]), {"g_5b", "g_5b_noise_sigma"})
            self.close(o["g_vs_5A"]["periods"][P]["g_5b"], self.v1["g_vs_5A"]["periods"][P]["g_5b"])
        self.close(o["C_PL5D"], self.v1["C_PL5D"])

    def test_the_class(self):
        self.refused("are not the 33 period members", rows=self.rows[:-1])
        self.refused("are not the 33 period members", stems=[m["name"] for m in self.members[1:]])
        self.refused("are not the 33 period members", members=self.members[1:])
        self.refused("did not pass this manifest", report={"C-REPEAT": {"pass": False}})
        self.refused("did not pass this manifest", report={"manifest": {"sha256": "0" * 64}})
        two = [dict(r) for r in self.rows]
        two[4]["product_sha256"] = two[3]["product_sha256"]
        self.refused("have the same product", rows=two)
        bad = [dict(r) for r in self.rows]
        bad[4]["product_sha256"] = "b" * 64
        self.refused("5b_PA_b1004_j-", rows=bad)

    def test_the_inputs_of_the_members(self):
        m = copy.deepcopy(self.members)
        m[1]["producer_argv"][1] = "c" * 64
        self.refused("made from two input files", members=m)
        m = copy.deepcopy(self.members)
        for x in m[11:22]:
            x["producer_argv"][3] = "c" * 64
        self.refused("bkg_dump_sha256", members=m)
        m = copy.deepcopy(self.members)                        # PA's and PB's inputs exchanged in the table
        for x in m[:22]:
            x["producer_argv"] = self.members[11 if x["name"].startswith("5b_PA") else 0]["producer_argv"]
        self.refused("input_npz_sha256", members=m)

    def test_a_replica_under_another_name(self):
        rows = [dict(r) for r in self.rows]                    # b1001 and b1002 exchanged, file names as declared
        alt = self.d / "alt"
        shutil.copytree(self.t.B / "unf", alt)
        a, b = alt / rows[1]["product"], alt / rows[2]["product"]
        x, y = a.read_bytes(), b.read_bytes()
        a.write_bytes(y), b.write_bytes(x)
        rows[1]["product_sha256"], rows[2]["product_sha256"] = sha(y), sha(x)
        self.refused("bootstrap_seed", rows=rows, root=str(alt))

    def test_the_truths(self):
        pin = lambda P: {"path": str(self.t.B / f"truth/truth_{P}.npz"), "sha256": sha(self.t.B / f"truth/truth_{P}.npz")}
        good = {P: pin(P) for P in vp.PER}
        self.refused("inputs: truths has keys", truths={k: good[k] for k in ("PA", "PB")})
        self.refused("cannot read", truths={**good, "PC": {"path": "absent.npz", "sha256": "0" * 64}})
        self.refused("PA's MC truth was not made from the input", truths={**good, "PA": good["PB"], "PB": good["PA"]})
        with np.load(self.t.B / "truth/truth_PB.npz") as z:
            a = {k: z[k] for k in z.files}

        def other(**kw):
            np.savez(self.d / "o.npz", **{**a, **kw})
            return {**good, "PB": {"path": "o.npz", "sha256": sha(self.d / "o.npz")}}
        m = json.loads(str(a["meta_json"]))
        self.refused("was not made by this checkout's", truths=other(meta_json=json.dumps({**m, "code_sha256": "0" * 64})))
        self.refused("was not made from the input", truths=other(meta_json=json.dumps({**m, "schema": "x"})))
        self.refused("a non-finite value", truths=other(xsec_flat=np.where(np.arange(65856) == 9, np.nan, a["xsec_flat"])))
        self.refused("has shape", truths=other(xsec_flat=a["xsec_flat"][:-1]))
        self.refused("is not positive", truths=other(xsec_flat=-a["xsec_flat"]))

    def test_the_exposure(self):
        e = self.v1["constants"]["exposure_share"]
        bad = lambda **k: {"schema": "fd-ct-5b-periods/1", "constants": {"exposure_share": {**e, **k}}}
        self.refused("three shares that sum to 1", exposure=bad(PA=e["PA"] + 1e-9))
        self.refused("three shares that sum to 1", exposure=bad(PD=0.1))
        other = {"PA": e["PA"], "PB": e["PB"], "PD": e["PC"]}
        self.refused("three shares that sum to 1", exposure={**bad(), "constants": {"exposure_share": other}})
        self.refused("three shares that sum to 1", exposure={**bad(), "schema": "x"})

    def test_the_inputs_file(self):
        self.refused("the inputs file has keys", extra=1)
        self.refused("the inputs file has keys", truths="DROP")
        self.refused("definition '135'", definition="135")
        self.refused("rosters is not a list", rosters=[])
        self.refused("not the definition of the 16 cells", h2_definition={"path": "e.json", "sha256": "0" * 64})
        self.refused("the assembly", assembly={"path": str(self.t.t.cresp), "sha256": sha(self.s1)})
        for bad in ({"definition": "135"}, {"converted_from": {"schema": "v2-s1-assembly/1", "npz_sha256": "6" * 64}}):
            p = self.assembly(self.d / "bad.npz", **bad)
            self.refused("not definition 139's, converted from", assembly={"path": str(p), "sha256": sha(p)})
        self.go()
        with self.assertRaises(SystemExit) as c:
            self.go()
        self.assertIn("exists", str(c.exception))

    def test_the_real_table_roster_and_shares(self):
        """Definition 139's 33 members: names, one input per period, and the committed exposure shares."""
        pins = vp.vc.table_pins(TABLE.read_bytes(), "periods139")
        want = {vp.stem(P, b) for P in vp.PER for b in (None, *vp.cp.BOOT[P])}
        rows = vp.va.tsv(ROSTER.read_bytes(), vp.va.ROSTER_HEADER, vp.va.ROSTER_COLUMNS, "roster")
        self.assertEqual((set(pins), {r["stem"] for r in rows}, {r["definition"] for r in rows}), (want, want, {"139"}))
        self.assertEqual([len({v for k, v in pins.items() if k.startswith(f"5b_{P}")}) for P in vp.PER], [1, 1, 1])
        e = vp.exposure_shares(READOUT_135.read_bytes())
        self.assertEqual([round(e[P], 5) for P in vp.PER], [0.53338, 0.29454, 0.17208])


if __name__ == "__main__":
    unittest.main()
