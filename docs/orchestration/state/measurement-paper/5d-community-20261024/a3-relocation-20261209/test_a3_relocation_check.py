#!/usr/bin/env python3
"""Tests for a3_relocation_check: a synthetic relocation with every harm refused, and the real committed records."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("A3_REPO_ROOT", str(HERE.parents[5])))
sys.path.insert(0, str(HERE))

import a3_relocation_check as rc  # noqa: E402

TDW = "c0ae3c18b7dde9261509e4b6f1007d7578f028e9bee4fc3619291565b601524b"
PROT = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"
OB, OD = "/old/nd-unfolding/bank", "/old/s5p/bank_detector"
STAGE = "/scratch/stage-x"
NB, ND = STAGE + "/bank", STAGE + "/bank_detector"


def h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def fixture(swap: bool = False, od: str = OD):
    """669 + 32 pinned bank files (6 of them tdw), 32 detector files, 32 listed-but-unpinned bank files. ``swap``:
    the manifest omits one pinned bank file and lists one more unpinned file instead (701 lines, 33 unpinned)."""
    names = [f"u{i}_wt.npy" for i in range(rc.N_PINNED_BANK - 6)] + list(rc.TDW_NAMES)
    unp = [f"x{i}_wr.npy" for i in range(rc.N_UNPINNED_BANK)] + (["x_extra.npy"] if swap else [])
    det = [f"d{i}.npy" for i in range(rc.N_DETECTOR)]
    sha = {n: (TDW if n in rc.TDW_NAMES else h(n)) for n in names + unp + det}
    size = {n: 1000 + i for i, n in enumerate(names + unp + det)}
    of = {f"{OB}/{n}": {"mtime_ns": 1, "sha256": sha[n], "size": size[n]} for n in names}
    of.update({f"{od}/{n}": {"mtime_ns": 1, "sha256": sha[n], "size": size[n]} for n in det})
    listed = (names[1:] if swap else names) + unp
    lines = [f"{h('other')}  /old/of_inputs.npz"] + [f"{sha[n]}  {OB}/{n}" for n in listed]
    om = "\n".join(lines) + "\n"
    nm = om.replace("  " + OB + "/", "  " + NB + "/")
    op = {"bank": OB, "detector_dir": od, "files": of, "manifest_sha256": h(om), "receipt_sha256": h("receipt"),
          "schema": rc.PINS_SCHEMA}
    rk = lambda p: (NB + p[len(OB):]) if p.startswith(OB + "/") else (ND + p[len(od):])
    nf = {rk(p): {"mtime_ns": 7, "sha256": v["sha256"], "size": v["size"]} for p, v in of.items()}
    np_ = {**op, "bank": NB, "detector_dir": ND, "files": nf, "manifest_sha256": h(nm)}
    rows = ['{"step": "start"}']
    rows += [f"RECEIPT\t{rk(p)}\t{v['size']}\t7\t{v['sha256']}" for p, v in of.items()]
    rows += [f"RECEIPT\t{NB}/{n}\t{size[n]}\t7\t{sha[n]}" for n in unp]
    inputs = [f"{STAGE}/inputs/in{i}.npz" for i in range(rc.N_INPUTS_PART)]
    rows += [f"RECEIPT\t{q}\t5\t7\t{h(q)}" for q in inputs]
    receipt = "\n".join(rows) + "\n"
    return {"op": op, "np": np_, "om": om, "nm": nm, "receipt": receipt, "rk": rk, "unp": unp, "inputs": inputs,
            "od": od}


def build(f, rel_edit=None):
    op_raw = json.dumps(f["op"]).encode()
    np_raw = json.dumps(f["np"]).encode()
    rel = {"bank": [OB, NB], "detector_dir": [f["od"], ND], "stage_root": STAGE,
           "files": {p: f["rk"](p) for p in f["op"]["files"]},
           "staged_unpinned": {f"{OB}/{n}": f"{NB}/{n}" for n in f["unp"]},
           "old_pins_sha256": hashlib.sha256(op_raw).hexdigest(), "new_pins_sha256": hashlib.sha256(np_raw).hexdigest(),
           "old_manifest_sha256": h(f["om"]), "new_manifest_sha256": h(f["nm"]),
           "receipt_file_sha256": h(f["receipt"]), "receipt_inputs_part": list(f["inputs"]), "protected_sha256": PROT}
    if rel_edit:
        rel_edit(rel)
    raw = {"old_pins": op_raw, "old_manifest": f["om"].encode(), "new_pins": np_raw, "new_manifest": f["nm"].encode(),
           "receipt": f["receipt"].encode(), "relocation": json.dumps(rel).encode()}
    want = {k: hashlib.sha256(v).hexdigest() for k, v in raw.items()}
    return raw, want


def run(f, rel_edit=None, want_edit=None, tdw=TDW, prot=PROT):
    raw, want = build(f, rel_edit)
    if want_edit:
        want_edit(want)
    return rc.check(raw, want, tdw, prot)


class Synthetic(unittest.TestCase):
    def test_clean_passes(self):
        out = run(fixture())
        self.assertEqual(out["verdict"], "PASS", out["problems"])
        self.assertEqual(out["counts"]["pinned_bank"], rc.N_PINNED_BANK)

    def assertFails(self, out, words):
        self.assertEqual(out["verdict"], "FAIL")
        self.assertTrue(any(words in p for p in out["problems"]), out["problems"])

    def test_authentication(self):
        for k in rc.INPUTS:
            with self.subTest(k):
                self.assertFails(run(fixture(), want_edit=lambda w, k=k: w.__setitem__(k, "0" * 64)),
                                 f"{k}: sha256")

    def test_pins_harms(self):
        def changed_sha(f):
            q = next(iter(f["np"]["files"])); f["np"]["files"][q]["sha256"] = "e" * 64
        def changed_size(f):
            q = next(iter(f["np"]["files"])); f["np"]["files"][q]["size"] += 1
        def dropped(f):
            f["np"]["files"].pop(next(iter(f["np"]["files"])))
        def added(f):
            f["np"]["files"][NB + "/new.npy"] = {"mtime_ns": 7, "sha256": "a" * 64, "size": 1}
        def receipt_sha(f):
            f["np"]["receipt_sha256"] = "s" * 64
        def schema(f):
            f["np"]["schema"] = "fd-1b-pins/2"
        def man_sha(f):
            f["np"]["manifest_sha256"] = "m" * 64
        def bank_root(f):
            f["np"]["bank"] = STAGE + "/other"
        def extra_key(f):
            f["np"]["note"] = "x"
        def mtime(f):
            q = next(iter(f["np"]["files"])); f["np"]["files"][q]["mtime_ns"] = 8
        cases = {"sha256 or size changed": [changed_sha, changed_size],
                 "not exactly the old pinned files": [dropped, added],
                 "receipt_sha256 changed": [receipt_sha], "pins schema": [schema],
                 "new pins' manifest_sha256": [man_sha], "staged roots": [bank_root],
                 "top-level keys": [extra_key], "receipt row differs": [mtime]}
        for words, harms in cases.items():
            for harm in harms:
                with self.subTest(harm.__name__):
                    f = fixture(); harm(f)
                    self.assertFails(run(f), words)

    def test_old_pins_counts(self):
        f = fixture()
        p = next(iter(f["op"]["files"]))
        f["op"]["files"].pop(p)
        f["np"]["files"].pop(f["rk"](p))
        self.assertFails(run(f), "old pins hold")

    def test_manifest_harms(self):
        f = fixture(); f["nm"] = f["nm"].replace(h("other"), "f" * 64)
        self.assertFails(run(f), "only the bank prefix")
        f = fixture(); f["nm"] = f["nm"].replace(TDW, "f" * 64, 1)
        self.assertFails(run(f), "tdw line")
        self.assertFails(run(fixture(), tdw="0" * 64), "tdw line")
        f = fixture(); f["nm"] = f["nm"] + f["nm"].splitlines()[1] + "\n"
        self.assertFails(run(f), "a manifest is malformed")

    def test_receipt_harms(self):
        f = fixture(); f["receipt"] = f["receipt"].replace("\t7\t" + h("x0_wr.npy"), "\t7\t" + "c" * 64)
        self.assertFails(run(f), "receipt sha256 differs from the manifest")
        f = fixture(); f["receipt"] = f["receipt"] + f"RECEIPT\t{NB}/stray.npy\t1\t7\t{'b' * 64}\n"
        self.assertFails(run(f), "directory part")
        f = fixture(); f["receipt"] = "\n".join(l for l in f["receipt"].splitlines() if "x3_wr" not in l) + "\n"
        self.assertFails(run(f), "no receipt row")
        f = fixture(); line = next(l for l in f["receipt"].splitlines() if l.startswith("RECEIPT"))
        f["receipt"] += line + "\n"
        self.assertFails(run(f), "listed twice")
        f = fixture(); f["receipt"] += "RECEIPT\tbad\n"
        self.assertFails(run(f), "malformed")
        f = fixture(); q = f["rk"](next(iter(f["op"]["files"])))
        f["receipt"] = f["receipt"].replace(f"RECEIPT\t{q}\t", f"RECEIPT\t{q}\t9", 1)
        self.assertFails(run(f), "receipt row differs")

    def test_relocation_harms(self):
        def bad_map(r):
            k = next(iter(r["files"])); r["files"][k] = NB + "/elsewhere.npy"
        def bad_unp(r):
            r["staged_unpinned"].pop(next(iter(r["staged_unpinned"])))
        def bad_sha(r):
            r["new_pins_sha256"] = "0" * 64
        def bad_receipt(r):
            r["receipt_file_sha256"] = "0" * 64
        def bad_root(r):
            r["bank"] = [OB, ND]
        def stage_in_old(r):
            r["stage_root"] = OB + "/x"
        for harm, words in ((bad_map, "re-keying of the pinned"), (bad_unp, "unpinned map"),
                            (bad_sha, "new_pins_sha256"), (bad_receipt, "another receipt"),
                            (bad_root, "relocation.json's staged roots"), (stage_in_old, "stage root")):
            with self.subTest(harm.__name__):
                self.assertFails(run(fixture(), rel_edit=harm), words)

    def test_separating_cases(self):
        f = fixture(); f["op"]["bank"] = "/old/elsewhere"
        self.assertFails(run(f), "old pins' roots")
        self.assertFails(run(fixture(), rel_edit=lambda r: r.__setitem__("stage_root", "/scratch/other")),
                         "staged roots are not disjoint and inside the stage root")
        out = run(fixture(od=STAGE + "/olddet"))
        self.assertFails(out, "disjoint from the old roots")
        self.assertEqual(len(out["problems"]), 1, out["problems"])
        f = fixture(); f["op"]["manifest_sha256"] = "m" * 64
        self.assertFails(run(f), "old pins' manifest_sha256")
        f = fixture(); q = next(iter(f["np"]["files"])); f["np"]["files"][q]["owner"] = 1
        self.assertFails(run(f), "pin record keys")
        out = run(fixture(swap=True))
        self.assertFails(out, "listed-but-unpinned bank files, not")
        self.assertEqual(len(out["problems"]), 1, out["problems"])

    def test_duplicate_json_key(self):
        f = fixture()
        raw, want = build(f)
        raw["new_pins"] = raw["new_pins"][:-1] + b', "schema": "x"}'
        want["new_pins"] = hashlib.sha256(raw["new_pins"]).hexdigest()
        out = rc.check(raw, want, TDW, PROT)
        self.assertFails(out, "duplicate key")

    def test_read_r1_cases(self):
        """The rev 4.2 delta read's reproductions, each refused with its own diagnostic."""
        def rec(f, side, val):
            q = next(iter(f[side]["files"])); f[side]["files"][q] = val
        f = fixture(); rec(f, "np", None)
        self.assertFails(run(f), "pin record is not a map")
        f = fixture(); rec(f, "op", [1, 2])
        self.assertFails(run(f), "pin record is not a map")
        f = fixture(); f["op"].pop("receipt_sha256"); f["np"].pop("receipt_sha256")
        self.assertFails(run(f), "receipt_sha256 changed or is not a sha256")
        f = fixture(); f["op"]["receipt_sha256"] = None; f["np"]["receipt_sha256"] = None
        self.assertFails(run(f), "receipt_sha256 changed or is not a sha256")
        f = fixture(); f["op"]["note"] = "a"; f["np"]["note"] = "b"
        self.assertFails(run(f), "exactly the fd-1b-pins/1 keys")
        f = fixture(); q = next(iter(f["np"]["files"])); f["np"]["files"][q]["mtime_ns"] = "7"
        self.assertFails(run(f), "pin record values malformed")
        self.assertFails(run(fixture(), rel_edit=lambda r: r.__setitem__("stage_root", "scratch/stage-x")),
                         "canonical absolute path")
        self.assertFails(run(fixture(), rel_edit=lambda r: r.__setitem__("stage_root", "/old/nd-unfolding/bank/..")),
                         "canonical absolute path")
        f = fixture(); f["receipt"] += f"RECEIPT\t/elsewhere/x.npz\t1\t7\t{'b' * 64}\n"
        self.assertFails(run(f), "not strictly under the stage root")
        f = fixture(); f["receipt"] += f"RECEIPT\t{STAGE}\t1\t7\t{'b' * 64}\n"
        self.assertFails(run(f), "not strictly under the stage root")
        f = fixture(); f["receipt"] += f"RECEIPT\t\t1\t7\t{'b' * 64}\n"
        self.assertFails(run(f), "malformed")
        f = fixture(); f["receipt"] += f"RECEIPT\t{STAGE}/inputs/z.npz\t1\t7\t{'G' * 64}\n"
        self.assertFails(run(f), "malformed")
        f = fixture(); f["receipt"] = "\n".join(l for l in f["receipt"].splitlines() if "/inputs/" not in l) + "\n"
        self.assertFails(run(f), "inputs part")
        self.assertFails(run(fixture(), rel_edit=lambda r: r["receipt_inputs_part"].pop()), "inputs part")
        self.assertFails(run(fixture(), rel_edit=lambda r: r["receipt_inputs_part"].append(r["receipt_inputs_part"][0])),
                         "inputs part")
        f = fixture(); lines = f["nm"].splitlines(True); lines[1], lines[2] = lines[2], lines[1]; f["nm"] = "".join(lines)
        out = run(f)
        self.assertFails(out, "only the bank prefix replaced")
        f = fixture(); f["nm"] += f"{'a' * 64}  /extra/line.npz\n"
        self.assertFails(run(f), "only the bank prefix replaced")
        f = fixture()
        sent = f"{'a' * 64}  /unrelated  {OB}/sentinel.npy\n"
        f["om"] += sent; f["nm"] += sent.replace("  " + OB + "/", "  " + NB + "/")
        self.assertFails(run(f), "only the bank prefix replaced")
        f = fixture(); f["om"] += f"{'a' * 64}  rel/path.npz\n"; f["nm"] += f"{'a' * 64}  rel/path.npz\n"
        self.assertFails(run(f), "a manifest is malformed")
        self.assertFails(run(fixture(), tdw=None), "not 64 lowercase hex")
        self.assertFails(run(fixture(), prot=None), "not 64 lowercase hex")
        f = fixture(); f["nm"] = "".join(l for l in f["nm"].splitlines(True) if "_tdw.npy" not in l)
        f["om"] = "".join(l for l in f["om"].splitlines(True) if "_tdw.npy" not in l)
        out = run(f)
        self.assertFails(out, "tdw line missing or wrong")
        self.assertFails(run(fixture(), prot="1" * 64), "another protected-path inventory")

    def test_verify_verdict(self):
        old, new = "a" * 64, "b" * 64
        good = {"schema": rc.SCHEMA, "verdict": "PASS", "problems": [], "pins_pair": [old, new]}
        raw = json.dumps(good).encode()
        self.assertEqual(rc.verify_verdict(raw, hashlib.sha256(raw).hexdigest(), old, new), [])
        self.assertIn("is not the bound", rc.verify_verdict(raw, "0" * 64, old, new)[0])
        for k, v, words in (("verdict", "FAIL", "not PASS"), ("problems", ["x"], "not empty"),
                            ("pins_pair", [old, "c" * 64], "not the bound pair"), ("schema", "x", "not a")):
            bad = json.dumps({**good, k: v}).encode()
            probs = rc.verify_verdict(bad, hashlib.sha256(bad).hexdigest(), old, new)
            self.assertTrue(any(words in p for p in probs), (k, probs))
        bad = json.dumps({k: v for k, v in good.items() if k != "problems"}).encode()
        self.assertTrue(rc.verify_verdict(bad, hashlib.sha256(bad).hexdigest(), old, new))
        self.assertTrue(rc.verify_verdict(raw, hashlib.sha256(raw).hexdigest(), old, None))


class RealRecords(unittest.TestCase):
    """Mandatory: the committed records pass through the command line, and the bound tdw sha256 is ll5d's."""
    S = ROOT / "docs/orchestration/state/measurement-paper/5d-community-20261024"
    N = S / "ensemble-20261207/ll5d-package/newpins-20261208"
    PATHS = {"old_pins": S / "fd/receipts-1b/stage2/pins.json",
             "old_manifest": ROOT / "docs/orchestration/state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt",
             "new_pins": N / "pins.json", "new_manifest": N / "inputs-sha256.txt",
             "receipt": S / "ensemble-20261207/staging-20261208/run-20261208T094415Z/c.out",
             "relocation": N / "relocation.json"}
    BOUND = {"old_pins": "5adcd576eb46f443fe4133b05044cd315c0eeb0f281e21acee5f2318b4bab248",
             "old_manifest": "3a50f502b5a425bc4d116245c36f79bbc279cbd876b87aa72bd0298b001b5031",
             "new_pins": "0eff51c02a8c9aa62b512d28483b859b2f47c114d562c166f33803746cbf499a",
             "new_manifest": "a9d08d4445218038d459299103109a77532bd4de2766480749e1f41c631e8de3",
             "receipt": "c77784f85ce809a2d6cde012cbd69c243ade5ef2b03c92fc1ca95fc63f6ee326",
             "relocation": "b66bc9c208d0be22cb4b8b96067d83ffad450ad4fecd31659b56f19aab23435e"}

    def argv(self, override=None):
        b = {**self.BOUND, **(override or {})}
        out = [sys.executable, "-I", str(HERE / "a3_relocation_check.py"), "--tdw-sha256", TDW, "--protected-sha256", PROT]
        for k in rc.INPUTS:
            out += [f"--{k.replace('_', '-')}", str(self.PATHS[k]), f"--{k.replace('_', '-')}-sha256", b[k]]
        return out

    def test_tdw_is_ll5ds(self):
        text = (ROOT / "nd-unfolding/ll5d.py").read_text()
        self.assertIn(f'TDW_REF_SHA256 = "{TDW}"', text)

    def test_real_records_pass(self):
        r = subprocess.run(self.argv(), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["verdict"], "PASS")
        self.assertEqual(out["pins_pair"], [self.BOUND["old_pins"], self.BOUND["new_pins"]])
        self.assertEqual(out["counts"], {"manifest_lines": 783, "pinned_bank": 669, "pinned_detector": 32,
                                         "receipt_rows": 751, "unpinned_bank": 32})

    def test_real_records_refuse_another_binding(self):
        r = subprocess.run(self.argv({"new_pins": "0" * 64}), capture_output=True, text=True)
        self.assertEqual(r.returncode, 3)
        self.assertEqual(json.loads(r.stdout)["verdict"], "FAIL")

    def test_real_records_refuse_a_receipt_of_pinned_files_only(self):
        raw = {k: p.read_bytes() for k, p in self.PATHS.items()}
        rel = json.loads(raw["relocation"])
        keep = set(rel["files"].values())
        lines = [l for l in raw["receipt"].decode().splitlines()
                 if not (l.startswith("RECEIPT\t" + rel["bank"][1] + "/") and l.split("\t")[1] not in keep)]
        raw["receipt"] = ("\n".join(lines) + "\n").encode()
        rel["receipt_file_sha256"] = hashlib.sha256(raw["receipt"]).hexdigest()
        raw["relocation"] = json.dumps(rel).encode()
        want = {k: hashlib.sha256(v).hexdigest() for k, v in raw.items()}
        out = rc.check(raw, want, TDW, PROT)
        self.assertEqual(out["verdict"], "FAIL")
        self.assertEqual(sum("no receipt row" in p for p in out["problems"]), rc.N_UNPINNED_BANK, out["problems"])
        self.assertTrue(any("directory part" in p for p in out["problems"]), out["problems"])
        self.assertFalse(any("another receipt" in p for p in out["problems"]), out["problems"])


if __name__ == "__main__":
    unittest.main()
