"""The whole chain on made-up files: the assembler's synthetic definition 139 ensemble -> v2_s1_assemble.py -> the converter
to version 1's layout -> v2_cresp.py -> v2_run_periods.py. No real data; it prints checks, not values.

    python3 trial_end_to_end.py CONVERTER.py WORK_DIRECTORY"""
import hashlib
import importlib.util
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[7]
ND = REPO / "nd-unfolding"
sys.path[:0] = [str(ND), str(ND / "tests")]
import test_v2_cresp as tc  # noqa: E402
import test_v2_run_periods as tr  # noqa: E402
import test_v2_s1_assemble as ta  # noqa: E402

sha = tr.sha


def load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def main() -> int:
    conv_path, work = Path(sys.argv[1]), Path(tempfile.mkdtemp(prefix="v2trial-", dir=sys.argv[2]))
    t0, conv = time.time(), load("converter", conv_path)
    flat, volume = ta.base_union, ta.uc.common.volume(ta.uc.UNION_EDGES)
    ta.base_union = lambda: flat() / volume                    # cells of comparable size: build_cresp wants C_total_resp of rank 16
    e = ta.Ensemble(work, definition="139")
    assert e.run(e.doc) == 0
    asm, js, inp = work / "out.npz", work / "out.json", work / "INPUTS.json"
    s1 = work / "s1_assembly.npz"
    conv.main(["convert", "--assembly", str(asm), "--assembly-sha256", sha(asm), "--readout", str(js), "--readout-sha256", sha(js),
               "--inputs", str(inp), "--definition-label", "139", "--definition", str(tr.tp.DEFINITION), "--out", str(s1)])
    print(f"converter {sha(conv_path)}: assembly converted, {time.time() - t0:.0f} s")

    # C_resp: its tests' made-up products and record, moved to the size of this ensemble's central value
    with np.load(next(work.rglob("data_b-_j-.npz"))) as z:
        central = np.asarray(z["xsec_flat"], float)
    tc.tb.base_x = lambda rng: central
    tc.World.setUpClass()
    w = tc.World("test_it_is_version_1s_result")
    w.setUp()
    pin = lambda p: {"path": str(p), "sha256": sha(p)}
    w.go(assembly=s1, source_assembly_sha256=sha(asm))
    cresp = w.d / "out/cresp.npz"
    with np.load(asm) as a, np.load(s1) as b, np.load(cresp) as c:
        print("C_total copied bit for bit:", np.array_equal(a["C_total"], b["C_total"]))
        print("C_total_resp = the assembly's C_total + C_resp:", np.array_equal(c["C_total_resp"], a["C_total"] + c["C_resp"]))
        U = b["U"].astype(float)
    t = tc.dp.report_table((w.d / "out/CRESP-TABLE.md").read_text())
    print("the data product's table reader finds", len(t["cells"]), "cells")

    tr.World.setUpClass()
    v = tr.World("test_it_is_version_1s_readout")
    v.setUp()
    o = v.go(assembly=pin(s1), source_assembly_sha256=sha(asm), cresp=pin(cresp), readout_5a=None)
    same = np.allclose(o["C_PL5D"]["C_PL5D_rel"], v.v1["C_PL5D"]["C_PL5D_rel"], rtol=0, atol=1e-15)
    print("the run-period block does not depend on the assembly:", same)
    print("its readout names this assembly and C_resp:", o["inputs_sha256"]["s1_npz"] == sha(s1) and o["inputs_sha256"]["cresp"] == sha(cresp))
    (v.d / "out.json").unlink()
    try:
        v.go(assembly=pin(v.s1), cresp=pin(cresp), readout_5a=None)
        raise AssertionError("a C_resp built on another assembly was accepted")
    except SystemExit as x:
        assert "C_total_resp" in str(x), x
        print("a C_resp built on another assembly is refused:", str(x)[:90])
    for f in ("v2_s1_assemble.py", "v2_cresp.py", "v2_run_periods.py"):
        print(f"{hashlib.sha256((ND / f).read_bytes()).hexdigest()}  {f}")
    print(f"{time.time() - t0:.0f} s; U is 16 x {U.shape[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
