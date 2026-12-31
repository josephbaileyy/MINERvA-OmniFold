#!/usr/bin/env python3
"""Plants one fault at a time in a copy of ibu2.py or ibu2_pairs.py and runs the tests; every fault must be noticed.   python3 -B mutants_ibu2.py [FIRST LAST]"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
A = [("the last edge of a measured value is inside", "b[~window(np.asarray(x, float), pub)] = -1", "pass"),
     ("a failed reconstruction is used", "measured(exp[\"MCreco\"], np.asarray(exp[\"pass_reco\"], bool))", "measured(exp[\"MCreco\"])"),
     ("our bins for the published ones", "np.searchsorted(PUB, SIDE[:-1], side=\"right\")", "np.searchsorted(OWN, SIDE[:-1], side=\"right\")"),
     ("the published bins for ours", "np.searchsorted(OWN, SIDE[:-1], side=\"right\")", "np.searchsorted(PUB, SIDE[:-1], side=\"right\")"),
     ("the known part is left out", "known = total(b.known_bin, np.asarray(exp[\"w_reco\"])[b.known], b.n_pub)", "known = np.zeros(b.n_pub)"),
     ("the prior from the reconstructed weights", "np.asarray(exp[\"w_truth\"])[b.seen]", "np.asarray(exp[\"w_reco\"])[b.seen]"),
     ("the response from the true weights", "np.asarray(exp[\"w_reco\"])[b.both]", "np.asarray(exp[\"w_truth\"])[b.both]"),
     ("bins below zero stay", "np.maximum(0.0, data - background)", "data - background"),
     ("the background isn't subtracted", "np.maximum(0.0, data - background)", "np.maximum(0.0, data)"),
     ("the background isn't added", "(data, known + background)", "(data, known)"),
     ("the two ways exchanged", "WAYS = (5, 10), (\"subtracted\", \"added\")", "WAYS = (5, 10), (\"added\", \"subtracted\")"),
     ("another number of iterations", "KS, WAYS = (5, 10)", "KS, WAYS = (5, 9)"),
     ("five iterations decide", "out[\"xsec\"][0, -1]", "out[\"xsec\"][0, 0]"),
     ("the added background decides", "out[\"xsec\"][0, -1]", "out[\"xsec\"][1, -1]"),
     ("a replica's completeness from its own draw", "np.asarray(driver.completeness_weights(exp))", "np.asarray(exp[\"w_truth\"])"),
     ("completeness one", "c = np.divide(own, m, out=np.zeros_like(own), where=m > 0)", "c = np.ones_like(own)"),
     ("shared by area", "share = np.divide(side, prior[b.pub_of_side]", "side = b.area; share = np.divide(side, np.bincount(b.pub_of_side, weights=b.area)[b.pub_of_side]"),
     ("the bin's area forgotten", "factor.ravel()[b.own_of_side] / b.area", "factor.ravel()[b.own_of_side]"),
     ("a bin without truth weight accepted", " and not np.any(N[:, prior <= 0])", ""),
     ("a wide limit for the closure", "CLOSES, SAME = 1e-10", "CLOSES, SAME = 1e-6"),
     ("the closure isn't looked at", "\"pass\": off <= CLOSES", "\"pass\": True"),
     ("a failed check still gives files", "if not all(c[\"pass\"] for c in record[\"controls\"].values()):", "if False:"),
     ("the sum of the bins below zero", "(data - background)[below].sum()", "(data - background).sum()"),
     ("a replica in run", "pseudo.bootstrap_replica = reached, refuse, refuse", "pseudo.bootstrap_replica = reached, refuse, draw"),
     ("another number of rows accepted", "\"pass\": n == a.rows and names == fv.MUON", "\"pass\": True"),
     ("five variables with --rows accepted", "n == a.rows and names == fv.MUON", "n == a.rows"),
     ("more variables accepted", "need(tuple(a.variables.split(\",\")) == fv.MUON, \"only pT and p-parallel\")", "pass"),
     ("the generator's rule left out", "if writer == \"pvl_unfold\" else", "if False else"),
     ("the weight files' sums left out", "return {k: common.sha256_file(d / f\"{tag}_{k}.npy\") for k in universe.weight_keys(d, tag)}", "return None"),
     ("the next replica's numbers", "s[\"paired\"].replica(s[\"exp\"], b, s[\"rows\"])", "s[\"paired\"].replica(s[\"exp\"], b + 1, s[\"rows\"])"),
     ("a central value in every part", "([0] if first == 1 else [])", "[0]"),
     ("no central value", "([0] if first == 1 else [])", "[]"),
     ("replica 0 accepted", "need(1 <= first", "need(0 <= first"),
     ("a failed replica is called good", "good += state == \"PASS\"", "good += 1"),
     ("one failure ends the others", "except Exception as exc:", "except KeyError as exc:"),
     ("the words on the rounding left out", ", \"rounding_shift\": \"not used: the coordinates are the stored ones\"", ""),
     ("the arrays in the workers' folder stay", "        shutil.rmtree(base)\n    print(f\"{label}", "        pass\n    print(f\"{label}")]
B = [("missing runs accepted", "if r not in ibu or r not in omnifold]", "if False]"),
     ("only OmniFold's missing runs", "if r not in ibu or r not in omnifold]", "if r not in omnifold]"),
     ("other events accepted", "event_file(ibu[r]) != event_file(omnifold[r])", "False"),
     ("the background file isn't compared", "(\"npz\", \"bkg\", \"ratio\")", "(\"npz\", \"ratio\")"),
     ("the number of events isn't compared", "rec[\"n_rows\"], ", ""),
     ("the weight files aren't compared", ", rec.get(\"bank_weight_sha256\")", ""),
     ("the numbers aren't compared", ", \"numbers_sha256\")", ")"),
     ("the seeds aren't compared", "\"seeds\", ", ""),
     ("the rows aren't compared", "\"rows\", ", ""),
     ("unpaired on both sides accepted", " or drawn(ibu[r])[\"paired_with_five_variables\"] is not True", ""),
     ("the response isn't looked at", "len(response) != RESPONSE or len({ibu[r][\"xsec_sha256\"] for r in response if r in ibu}) != 1", "False"),
     ("the generator's file isn't compared", "(\"npz\", \"bkg\", \"ratio\")", "(\"npz\", \"bkg\")"),
     ("IBU's failed runs accepted", "for side in (ibu, omnifold))", "for side in (omnifold,))"),
     ("OmniFold's failed runs accepted", "for side in (ibu, omnifold))", "for side in (ibu,))"),
     ("no central value accepted", "CENTRAL not in ibu or TUNE not in ibu or", "CENTRAL in ibu and"),
     ("a failed central value accepted", "ibu[CENTRAL].get(\"verdict\") != \"PASS\" or ", ""),
     ("Tune v1 may differ", " or ibu[TUNE][\"xsec_sha256\"] != ibu[CENTRAL][\"xsec_sha256\"]", ""),
     ("a run that is there twice accepted", "if run in got:", "if False:"),
     ("always the same", "return int(not ok)", "return 0")]
FAULTS = [("ibu2.py", "test_ibu2.py", *f) for f in A] + [("ibu2_pairs.py", "test_ibu2_pairs.py", *f) for f in B]


def main(argv):
    first, last = (int(x) for x in argv) if argv else (1, len(FAULTS))
    missed = []
    with tempfile.TemporaryDirectory() as t:
        copy = Path(t) / "repo"
        shutil.copytree(REPO, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", "receipts"))
        here = copy / HERE.relative_to(REPO)
        for i, (program, test, name, old, new) in enumerate(FAULTS, 1):
            if not first <= i <= last:
                continue
            text = (HERE / program).read_text()
            if text.count(old) != 1:
                raise SystemExit(f"{name}: its place is there {text.count(old)} times")
            (here / program).write_text(text.replace(old, new))
            r = subprocess.run([sys.executable, "-I", "-B", str(here / test)], capture_output=True, text=True, env={**os.environ, "OMP_NUM_THREADS": "1"}, timeout=300)
            (here / program).write_text(text)
            print(f"{i:3d} {'noticed' if r.returncode else 'NOT NOTICED'}  {name}", flush=True)
            if not r.returncode:
                missed.append(name)
    print(f"{last - first + 1} planted, {len(missed)} not noticed: {missed}")
    return int(bool(missed))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
