"""Makes ibu-2d.json.txt: from read2-1.json (science's comparison), the errors of both methods in every bin, for the four generators."""
import hashlib, json, sys
raw = open(sys.argv[1], "rb").read()
assert hashlib.sha256(raw).hexdigest() == "0f1f8543784ac7099fe765eadabcca8c94d1c5f51e643062188db1a70ab587a8"
d = json.loads(raw); f = lambda v: [float(f"{x:.6g}") for x in v]; W = ("first", "second")
out = {"what": "signed relative error per bin (mean over 16 simulated experiments); sigma: version 2's relative uncertainty. first: unfolded / truth - 1. second: 1 - truth / unfolded. ours: five iterations. PRELIMINARY",
       "source": hashlib.sha256(raw).hexdigest(), "files": d["files"], "spectra": {}}
for s, x in d["spectra"].items():
    out["spectra"][s] = {"bins": x["bins"], "sigma": f(x["sigma"]), "truths": {
        t: {"ours": {w: f(x["truths"][t]["ours"][w]["errors"]) for w in W},
            "ibu": {k: {w: f(x["truths"][t]["ibu"][k][w]["errors"]) for w in W} for k in ("3", "4", "5", "7", "10", "20", "30", "50")}}
        for t in ("A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu")}}
open(sys.argv[2], "w").write(json.dumps(out, separators=(",", ":")) + "\n")
