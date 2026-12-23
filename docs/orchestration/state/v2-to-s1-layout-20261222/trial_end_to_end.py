"""One end-to-end trial: ens-build's synthetic ensemble -> their assembler -> my converter, against version 1's own assembler."""
import sys, json, io, tempfile, shutil, unittest
from pathlib import Path
S = Path(sys.argv[1]); sys.path[:0] = [str(S/"nd-unfolding/tests"), str(S/"nd-unfolding")]
import numpy as np
import test_v2_s1_assemble as t, v2_to_s1_layout as c, s1_assemble as sa
class E(t.EndToEnd):
    def runTest(self): pass
E.setUpClass()
e = E(); d = e.tmp
e.test_every_block_is_version_1s_own_on_the_same_products()
c.main(["convert", "--assembly", str(d/"out.npz"), "--assembly-sha256", t.sha(d/"out.npz"), "--readout", str(d/"out.json"), "--readout-sha256", t.sha(d/"out.json"),
        "--inputs", str(d/"INPUTS.json"), "--definition-label", "135", "--definition", str(t.DEFINITION), "--out", str(d/"conv.npz")])
v1, mine = np.load(d/"v1.npz"), np.load(d/"conv.npz")
print("same arrays as version 1's file:", set(v1.files) == set(mine.files), "| same types and shapes:", all((v1[k].dtype, v1[k].shape) == (mine[k].dtype, mine[k].shape) for k in v1.files if k != "meta"))
print("U identical:", v1["U"].tobytes() == mine["U"].tobytes())
a, b = json.load(open(d/"v1.json")), json.load(open(d/"conv.json"))
print("readout keys equal:", set(a) == set(b), "| meta keys only in v1:", sorted(set(a["meta"]) - set(b["meta"])), "only in mine:", sorted(set(b["meta"]) - set(a["meta"])))
ia, ib = a["meta"]["inputs_sha256"], b["meta"]["inputs_sha256"]
print("input names equal:", set(ia) == set(ib), "| digests that differ:", [k for k in ia if ia[k] != ib.get(k)][:5])
print("blocks equal:", a["meta"]["blocks"] == b["meta"]["blocks"], "| seeds", a["meta"]["seeds"] == b["meta"]["seeds"])
print("largest relative difference of sigma:", max(float(np.max(np.abs(np.array(a["relative_sigma"][g]) / np.array(b["relative_sigma"][g]) - 1))) for g in a["relative_sigma"]))
E.doClassCleanups()
