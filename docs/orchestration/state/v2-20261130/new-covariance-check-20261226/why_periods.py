"""Is run-periods.json's matrix C_PL5D_rel the run-period block as a fraction of f? Diagonal only, from public files and version 2's open
assembly: version 2's total minus its other parts must be this matrix's diagonal, times f^2 if it is a fraction. Pass or FAIL only."""
import json, sys
import numpy as np
sys.path.insert(0, sys.argv[1])
import v2_newcov_check as N
W = "/home/agent/lr-data/newcov-work/"
M = np.array(json.load(open(W + "public/run-periods.json"))["C_PL5D"]["C_PL5D_rel"])
s = np.array(json.load(open(W + "public/cresp.json"))["relative_sigma"]["C_resp"])
a = np.load("/home/agent/ens-build-data/v2-assembly/real-2/assembly.npz"); total = np.diag(np.load(W + "trial2/projection.npz")["C16_total"])
rest = total - np.diag(N.inflate(a["C_e"])[0]) - np.diag(a["C_model_abs"]) - (s * a["f"]) ** 2
for what, c in (("as it is", np.diag(M)), ("times f^2", np.diag(M) * a["f"] ** 2)):
    w = np.max(np.abs(rest - c) / (1e-10 * total))
    print(f"the 16 diagonal elements {what}: {'pass' if w <= 1 else 'FAIL'}, {w:.2g} times the limit")
