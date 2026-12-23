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
TABLE_R = TABLE.with_name("arrays-a-periods139r.json")          # the 30 replicas again, with the fix of KNOWN_ISSUES 113
ROSTER = E / "ensemble-20261207/arrays-a-20261210/tables/rosters/periods-139.tsv"
READOUT_135 = E / "fd/readout/fd_ct_5b_periods.json"

SOURCE = "5" * 64
FIXED = ("s5n_pseudo.py", "s5c_pseudo.py", "s5c_unfold.py")     # what the fix of KNOWN_ISSUES 113 changed


def sha(b) -> str:
    return hashlib.sha256(b if isinstance(b, bytes) else Path(b).read_bytes()).hexdigest()


def code(part) -> dict:
    """What a product of this part records as its code: ten files' digests and the estimator, as the real ones do."""
    return {**{k: sha(ND / k) if k == "s5p_numerics.py" else sha((k + part * (k in FIXED)).encode()) for k in vp.PRODUCT_CODE},
            "candidate": "R", "candidate_refine_override": {"n_estimators": 400, "num_leaves": 31}}


def files(part) -> dict:
    """Of those, what the part's table names: the files."""
    return {k: v for k, v in code(part).items() if k.endswith(".py")}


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
        cls.t.meta_over = {(P, b): {"code_sha256": code("centrals" if b is None else "replicas")}
                           for P in vp.PER for b in (None, *vp.cp.BOOT[P])}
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

    def part(self, part, rows, members, root, **table) -> dict:
        """One part's manifest and table. The centrals' table holds the 30 superseded replicas too, as the real one does."""
        klass, producer = vp.PARTS[part]
        rows, cols = [r for r in rows if ("_b-_" in r["member"]) == (part == "centrals")], vp.va.MANIFEST_COLUMNS
        members = [{"producer_commit": producer, "code_sha256": {f"nd-unfolding/{k}": v for k, v in files(part).items()}, **m}
                   for m in members if part == "centrals" or "_b-_" not in m["name"]]
        manifest = self.put(f"{part}.tsv", "\n".join([vp.va.MANIFEST_HEADER, "\t".join(cols),
                                                      *("\t".join(r[c] for c in cols) for r in rows), ""]).encode())
        return {"manifest": manifest, "report": self.report(part, manifest["sha256"]), "members_table": self.put(f"{part}.json", {"schema": "ensemble-arrays-a/1", "class": klass,
                                                           "producer_commit": producer, "members": members, **table}),
                "root": root}

    def report(self, part, digest, **change) -> dict:
        return self.put(f"{part}-report.json", {"schema": "ensemble-class-verify-part/1", "C-COMPLETE": {"pass": True},
                                                "C-REPEAT": {"pass": True}, "manifest": {"sha256": digest}, **change})

    def go(self, rows=None, members=None, stems=None, verdict=None, exposure=None, truths=None, root=None, table=None, edit=None, **change):
        rows, members = self.rows if rows is None else rows, self.members if members is None else members
        parts = {k: self.part(k, rows, members, root or str(self.t.B / "unf"), **((table or {}).get(k) or {})) for k in vp.PARTS}
        if edit:
            edit(parts)
        stems = [m["name"] for m in self.members] if stems is None else stems
        roster = self.put("r.tsv", "\n".join([vp.va.ROSTER_HEADER, "\t".join(vp.va.ROSTER_COLUMNS),
                                              *(f"139\tC_PL,5D\ts5p_numerics\t{s}\t{'a' * 64}" for s in stems), ""]).encode())
        said = {"schema": "ensemble-class-join-verdict/1", "class": "C_PL,5D", "definition": "139", "pass": True, "n_members": 33,
                "parts": [{"report": p["report"], "producer_commit": vp.PARTS[k][1]} for k, p in parts.items()], **(verdict or {})}
        pin = lambda p: {"path": str(p), "sha256": sha(p)}
        doc = {"schema": "v2-run-periods-inputs/1", "definition": "139", "h2_definition": pin(tp.DEFINITION), "assembly": pin(self.s1), "source_assembly_sha256": SOURCE,
               "cresp": pin(self.t.t.cresp), "rosters": [roster], "parts": parts, "verdict": self.put("verdict.json", said),
               "truths": truths or {P: pin(self.t.B / f"truth/truth_{P}.npz") for P in vp.PER},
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
        self.assertEqual(o["constants"]["classes"], {k: {"class": c, "producer_commit": p} for k, (c, p) in vp.PARTS.items()})
        self.assertGreater(np.max(np.abs(o["C_PL5D"]["C_PL5D_rel"])), 1e-6)

    def test_without_5a_only_the_comparison_with_it_is_missing(self):
        o = self.go(readout_5a=None)
        self.assertIsNone(o["inputs_sha256"]["readout_5a"])
        for P in vp.PER:
            self.assertEqual(set(o["g_vs_5A"]["periods"][P]), {"g_5b", "g_5b_noise_sigma"})
            self.close(o["g_vs_5A"]["periods"][P]["g_5b"], self.v1["g_vs_5A"]["periods"][P]["g_5b"])
        self.close(o["C_PL5D"], self.v1["C_PL5D"])

    def test_the_class(self):
        self.refused("not those of the 30 replicas", rows=self.rows[:-1])
        self.refused("not those of the 3 centrals", rows=self.rows[1:])
        self.refused("not those of the 3 centrals", stems=[m["name"] for m in self.members[1:]])
        self.refused("not those of the 3 centrals", members=self.members[1:])
        self.refused("not those of the 30 replicas", edit=lambda p: p["replicas"].update(members_table=self.put("r.json", {
            **json.loads((self.d / "replicas.json").read_text()), "members": json.loads((self.d / "replicas.json").read_text())["members"][1:]})))
        whole = {"n_members": 30}, {"pass": False}, {"class": "C_seed"}, {"definition": "135"}, {"schema": "ensemble-class-verify/1"}
        for bad in whole:
            self.refused("not a pass of the whole run-period class", verdict=bad)
        said = [{"report": {"sha256": sha(self.d / f"{k}-report.json")}, "producer_commit": c} for k, (_, c) in vp.PARTS.items()]
        old = {**said[1], "producer_commit": vp.PARTS["centrals"][1]}
        for bad in ([said[0], old], said[:1], said[1:], [said[0], {**said[1], "report": {"sha256": "0" * 64}}], said + said[1:]):
            self.refused("the verdict's parts are not these two reports", verdict={"parts": bad})
        for k in vp.PARTS:
            for bad in ({"C-REPEAT": {"pass": False}}, {"C-COMPLETE": {"pass": False}}, {"C-COMPLETE": None},
                        {"schema": "ensemble-class-verify/1"}, {"manifest": {"sha256": "0" * 64}}):
                self.refused(f"the {k}' report did not pass this manifest",
                             edit=lambda p: p[k].update(report=self.report(k, p[k]["manifest"]["sha256"], **bad)))
        two = [dict(r) for r in self.rows]
        two[4]["product_sha256"] = two[3]["product_sha256"]
        self.refused("have the same product", rows=two)
        bad = [dict(r) for r in self.rows]
        bad[4]["product_sha256"] = "b" * 64
        self.refused("5b_PA_b1004_j-", rows=bad)

    def test_the_superseded_replicas(self):
        """periods139's own 30 replicas were made without the fix. They are refused by their table, by their producer, and,
        under the new table, by the code digests inside the products."""
        def old_table(p):
            p["replicas"]["members_table"] = p["centrals"]["members_table"]
        self.refused("of class 'periods139', not periods139r's", edit=old_table)
        old = vp.PARTS["centrals"][1]
        self.refused("the replicas' table is not all at producer a4fde1d9", table={"replicas": {"producer_commit": old}})
        m = [{**x, "producer_commit": old} if x["name"] == "5b_PB_b2004_j-" else x for x in self.members]
        self.refused("the replicas' table is not all at producer a4fde1d9", members=m)
        self.refused("the centrals' table is not all at producer 2c960659", table={"centrals": {"producer_commit": vp.PARTS["replicas"][1]}})
        alt = self.d / "alt"
        shutil.copytree(self.t.B / "unf", alt)
        for i in (1, 14, 32):                                  # one old replica of each period, in the new class's place
            rows = [dict(r) for r in self.rows]
            f = alt / rows[i]["product"]
            keep = f.read_bytes()
            with np.load(f) as z:
                a = {k: z[k] for k in z.files}
            r = code("replicas")
            for changed in (code("centrals"), {k: v for k, v in r.items() if k != "s5n_pseudo.py"}, {k: v for k, v in r.items() if k != "candidate"},
                            {**r, "candidate": "B0", "candidate_refine_override": {}}, {**r, "s5e_deform.py": "0" * 64}, {**r, "more.py": "0" * 64}):
                np.savez(f, **{**a, "meta": json.dumps({**json.loads(str(a["meta"])), "code_sha256": changed})})
                rows[i]["product_sha256"] = sha(f)
                self.refused(f"{rows[i]['member']}: code_sha256", rows=rows, root=str(alt))
            f.write_bytes(keep)
        drop = copy.deepcopy(self.members)
        drop[5]["code_sha256"] = {f"nd-unfolding/{k}": v for k, v in files("replicas").items() if k != "s5c_unfold.py"}
        self.refused("does not name each producer file once", members=drop)
        drop[5]["code_sha256"] = {f"{d}/{k}": v for k, v in files("replicas").items() for d in ("nd-unfolding", "2d-unfolding")}
        self.refused("does not name each producer file once", members=drop)

    def test_the_inputs_of_the_members(self):
        m = copy.deepcopy(self.members)
        m[1]["producer_argv"][1] = "c" * 64
        self.refused("made from two input files", members=m)
        m = copy.deepcopy(self.members)
        for x in m[11:22]:
            x["producer_argv"][3] = "c" * 64
        self.refused("bkg_dump_sha256", members=m)
        m = copy.deepcopy(self.members)
        m[1]["producer_argv"][3] = "c" * 64
        self.refused("or two backgrounds", members=m)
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
        self.refused("inputs: parts has keys", edit=lambda p: p.pop("centrals"))
        self.refused("inputs: the replicas has keys", edit=lambda p: p["replicas"].update(verdict=None))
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
        """Definition 139's 33 members: names, one input per period, and the committed exposure shares. periods139's table is
        the centrals', periods139r's the replicas'. The replicas have the same inputs in both, and other producer files."""
        pins, old = vp.part_table(TABLE.read_bytes(), "centrals")
        pins_r, new = vp.part_table(TABLE_R.read_bytes(), "replicas")
        self.assertEqual(pins_r, {vp.stem(P, b): pins[vp.stem(P, b)] for P in vp.PER for b in vp.cp.BOOT[P]})
        for table, part, said in ((TABLE, "replicas", "'ensemble-arrays-a/1' of class 'periods139', not periods139r's"),
                                  (TABLE_R, "centrals", "'ensemble-arrays-a/1' of class 'periods139r', not periods139's")):
            with self.assertRaises(SystemExit) as c:
                vp.part_table(table.read_bytes(), part)
            self.assertIn(said, str(c.exception))
        a, b = {json.dumps(x, sort_keys=True) for x in old.values()}, {json.dumps(x, sort_keys=True) for x in new.values()}
        self.assertEqual((len(a), len(b)), (1, 1))
        a, b = json.loads(a.pop()), json.loads(b.pop())
        # what the real products of each part record: sha256 of their code_sha256 with sorted keys, read from all 33 on 2026-12-23
        self.assertEqual([sha(json.dumps(x, sort_keys=True).encode()) for x in (a, b)],
                         ["255c74c25d044f79c4695f50191897adb1cec05204225aff4da4c38d039a0b58",
                          "57855b62b553045a0b2e6d36ccd24f4b9366dff09ec2622935b16f3b574c26ef"])
        self.assertEqual({k for k in a if a[k] != b[k]}, set(FIXED))
        # and no other producer file that the tables name, whether the program compares it or not
        a, b = ({(k, v) for m in json.loads(t.read_bytes())["members"] for k, v in m["code_sha256"].items()} for t in (TABLE, TABLE_R))
        self.assertEqual({Path(k).name for k, _ in a ^ b}, set(FIXED))
        want = {vp.stem(P, b) for P in vp.PER for b in (None, *vp.cp.BOOT[P])}
        rows = vp.va.tsv(ROSTER.read_bytes(), vp.va.ROSTER_HEADER, vp.va.ROSTER_COLUMNS, "roster")
        self.assertEqual((set(pins), {r["stem"] for r in rows}, {r["definition"] for r in rows}), (want, want, {"139"}))
        self.assertEqual([len({v for k, v in pins.items() if k.startswith(f"5b_{P}")}) for P in vp.PER], [1, 1, 1])
        e = vp.exposure_shares(READOUT_135.read_bytes())
        self.assertEqual([round(e[P], 5) for P in vp.PER], [0.53338, 0.29454, 0.17208])


if __name__ == "__main__":
    unittest.main()
