#!/usr/bin/env python3
"""Planted faults for ref_g1_139_own.py: each must make test_ref_g1_139_own.py fail. The program itself isn't touched: each fault is in a copy
beside it, which is removed again. usage: python3 -B ref_g1_139_own_mutation.py"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE / "ref_g1_139_own.py").read_text()
FAULTS = [
    ("no change of the weights", "got = fv_batch.swap(folder, name, self.map)", "got = self.columns[tag]"),
    ("the sum isn't compared", "if got != self.columns[tag]:", "if False:"),
    ("the old sum is recorded", "run.staged.sha[source] = got\n", "\n"),
    ("the change comes after the read", "                return read(folder, name, *a, **k)\n", "                return early\n"),
    ("detector universes are changed too", 'if band == "CV" or band in s1_assemble.DETECTOR_BANDS:', 'if band == "CV":'),
    ("the CV universe is changed too", 'if band == "CV" or band in s1_assemble.DETECTOR_BANDS:', "if band in s1_assemble.DETECTOR_BANDS:"),
    ("weight-only universes go to the driver unchanged", 'if band == "CV" or band in s1_assemble.DETECTOR_BANDS:', "if True:"),
    ("a driver that reads other weights", "if (Path(folder), name, before) != (run.staged.root / tag, tag, []):", "if False:"),
    ("a driver that reads no weights", "if len(before) != 1 or", "if"),
    ("the map is read again for each unit", "if self.map is None:", "if True:"),
    ("the map's sum isn't its pin", 'Path(self.pins["map"]), self.pins["map_sha256"]', 'Path(self.pins["map"]), G.sha256(Path(self.pins["map"]))'),
    ("the record lacks the map", '"map_sha256": self.pins["map_sha256"], "wt', '"wt'),
    ("the record names the new sum as the old one", "before.append(run.staged.sha[source])", "before.append(got)"),
    ("a pin isn't compared", "    if G.sha256(G.REPO / rel) != digest:\n", "    if False:\n"),
    ("an open pin is accepted", 'if not SHA.fullmatch(digest or ""):', "if False:"),
    ("an open pin of the map is accepted", 'if not SHA.fullmatch(self.pins["map_sha256"] or ""):', "if False:"),
    ("the programs aren't the pinned two", 'if {G.REPO / rel for rel in self.pins["code_sha256"]} != {Path(__file__).resolve(), Path(fv_batch.__file__).resolve()}:', "if False:"),
    ("the amendment isn't checked", '{**self.pins["code_sha256"], self.pins["amendment"]: self.pins["amendment_sha256"]}', 'self.pins["code_sha256"]'),
    ("the control run with old weights counts", 'if r["class"] != "own-weights":', 'if r["class"] == "detector":'),
    ("a run twice", "name in out or name not in want", "name not in want"),
    ("an unknown run", "name in out or name not in want or r", "name in out or r"),
    ("another product than the listing's", 'r["product_sha256"] != products[name]', "False"),
    ("a run without a sum", ' or not SHA.fullmatch(r["own_wt_sha256"])', ""),
    ("a missing universe", "if set(out) != want:", "if False:"),
    ("detector universes are wanted too", 'not in s1_assemble.DETECTOR_BANDS}', 'not in ()}'),
    ("only the first list is read", 'for f in self.pins["columns"]:', 'for f in self.pins["columns"][:1]:'),
    ("another configuration can be chosen", '[*argv, "--config", "v2"]', '["--config", "v2", *argv]'),
    ("the driver starts without the change", 'with mock.patch.object(G.Run, "universe", own.wrap(G.Run.universe)):', "if True:"),
    ("a refusal doesn't stop", "        return G.RC_GATE\n", "        own = None\n"),
]


def main():
    bad = 0
    for n, (name, a, b) in enumerate(FAULTS, 1):
        if SRC.count(a) != 1:
            print(f"{n:2d} NOT PLANTED ({SRC.count(a)} places)  {name}")
            bad += 1
            continue
        text = SRC.replace(a, b)
        if "return early" in text:
            text = text.replace("                got = fv_batch.swap(", "                early = read(folder, name, *a, **k)\n                got = fv_batch.swap(")
        p = HERE / "ref_g1_139_own_fault.py"
        t = HERE / "test_ref_g1_139_own_fault.py"
        try:
            p.write_text(text)
            t.write_text((HERE / "test_ref_g1_139_own.py").read_text().replace("import ref_g1_139_own as O", "import ref_g1_139_own_fault as O"))
            # not WholePath: it uses the committed pins, so it would refuse any copy
            r = subprocess.run([sys.executable, "-B", str(t), "Weights", "Pins"], capture_output=True, text=True, timeout=120)
        finally:
            p.unlink(missing_ok=True)
            t.unlink(missing_ok=True)
        by = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", r.stderr, re.M)))
        found = r.returncode != 0 and bool(by)
        bad += not found
        print(f"{n:2d} {'found' if found else 'NOT FOUND'}  {name}: {', '.join(by) or r.stderr[-200:]}", flush=True)
    print(f"{len(FAULTS) - bad} of {len(FAULTS)} found")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
