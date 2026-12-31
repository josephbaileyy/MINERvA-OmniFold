#!/usr/bin/env python3
"""Plants one fault at a time in a copy of ibu2r.py or moved_rows.py and runs test_ibu2r.py; every fault must be noticed.   python3 -B mutants_ibu2r.py [-j N] [FIRST LAST]
0 is the untouched copy, which must pass."""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
A = [("another table accepted", 'need(self.sha256 == digest, f"{path} isn\'t the table', 'need(True, f"{path} isn\'t the table'),
     ("no table needed", 'need(path and digest, "IBU2R', 'need(True, "IBU2R'),
     ("an older table accepted", 'need(meta["schema"] == SCHEMA', 'need(True'),
     ("another number of rows accepted", 'need(self.targets[bkg_sha]["rows"] == n', 'need(True'),
     ("a file without a table: nothing moves", 'need(bkg_sha in self.targets, f"no table for the background file {bkg_sha}")', 'if bkg_sha not in self.targets: return np.full((n, 2), np.nan)'),
     ("the true muon in our bins only", "[ibu2.SIDE, self.own_edges[1]])", "[ibu2.OWN, self.own_edges[1]])"),
     ("a moved event at its measured bin", "self.pub_of_side[at]]", "self.background[self.moved]]"),
     ("measured and true exchanged", "self.background[self.moved] * self.n_pub + self.pub_of_side[at]", "self.pub_of_side[at] * self.n_pub + self.background[self.moved]"),
     ("moved events stay in the background, too", "self.background = self.background[self.stays]", "self.stays = np.arange(self.background.size)"),
     ("moved events are dropped", "w[b.moved] * ratio])", "w[b.moved] * 0])"),
     ("moved events without their weight", "w[b.moved] * ratio])", "np.ones(b.moved.size) * ratio])"),
     ("the ratio isn't used", "1.0 if ratio is None else ratio[b.moved]", "1.0"),
     ("the ratio 1 isn't 1", "one = plain(given(exp, b), b)", "one = plain(given(exp, b, ratio[b.moved]), b)"),
     ("the ratio 1 isn't kept", 'out["xsec_ratio_1"] = one[0]["xsec"]', "pass"),
     ("the second calculation isn't checked", "for k, v in one[1].items()}", "for k, v in ()}"),
     ("only the second calculation is checked", 'checks |= {f"ratio 1 for', 'checks = {f"ratio 1 for'),
     ("the moved weight in the record", '"weight": float(w[b.moved].sum()), "background', '"weight": float(w.sum()), "background'),
     ("the rest in the record", "float(w[b.stays].sum())", "float(w.sum())"),
     ("weights of zero aren't counted", "low = w <= 0", "low = w < 0"),
     ("the mean ratio unweighted", "np.average(ratio[b.moved], weights=w[b.moved])", "np.average(ratio[b.moved])"),
     ("the averages in the wrong order", "found.append(filled[len(gen):])", "found.append(filled[len(gen):][::-1])"),
     ("the moved events in the rule's counts", "return alone, own", "return alone, facts"),
     ("bins without another event aren't counted", 'facts["no other event in the bin, ratio 1"] - own', '0 * facts["no other event in the bin, ratio 1"] + own'),
     ("the rows aren't cut like the background", 'out["tmpl_true"] = true[inside]', 'out["tmpl_true"] = true[:int(inside.sum())]'),
     ("the ratios aren't cut like the background", 'out["tmpl_ratio"] = ratio[inside]', 'out["tmpl_ratio"] = ratio[:int(inside.sum())]'),
     ("the stream that is named isn't varied", "if stream not in self.vary:", "if stream in self.vary:"),
     ("everything is varied", "if stream not in self.vary:", "if False:"),
     ("the streams aren't in the record", '{**facts, "varied": self.vary}', "facts"),
     ("the table isn't in the record", '"moved_rows_sha256": table.sha256', '"moved_rows_sha256": None'),
     ("the counting isn't in the record", '"counting": COUNTING, ', '"counting": None, '),
     ("--vary isn't used", "s if vary is None else", "s if True else"),
     ("--vary for one run accepted", 'need(a.vary is None or rest[:1] == ["replicas"]', "need(True"),
     ("unknown streams aren't refused at once", 'importlib.import_module("part_replica").names(a.vary.split(","))', "pass"),
     ("ibu2.py stays changed", "        for n in names:\n            setattr(ibu2, n, old[n])", "        pass")]
B = [("the upper edge belongs to the range", '(t[f"true_{a}"] < hi)', '(t[f"true_{a}"] <= hi)'),
     ("the lower edge doesn't", '(t[f"true_{a}"] >= lo) & (t[f"true_{a}"] < hi)', '(t[f"true_{a}"] > lo) & (t[f"true_{a}"] < hi)'),
     ("antineutrinos count", '(t["nu_pdg"] == 14)', '(abs(t["nu_pdg"]) == 14)'),
     ("electron neutrinos count", '(t["nu_pdg"] == 14)', '(t["nu_pdg"] > 0)'),
     ("neutral currents count", ' & (t["current"] == 1)', ""),
     ("events without a measured E_avail are always kept", "for a in cm.AXES[:axes]])).all(1)", "for a in cm.AXES[:2]])).all(1)"),
     ("weights below zero are kept", '& (t["w_reco"] >= 0) ', ""),
     ("weights of zero aren't", '(t["w_reco"] >= 0)', '(t["w_reco"] > 0)'),
     ("huge weights are kept", ' & (t["w_reco"] < 1e6)', ""),
     ("the window's last edge is cut", '(t[f"reco_{a}"] <= hi)', '(t[f"reco_{a}"] < hi)'),
     ("the window isn't cut", 'ok &= (t[f"reco_{a}"] >= lo) & (t[f"reco_{a}"] <= hi)', "pass"),
     ("the new rows are always rounded", ".astype(reco.dtype)", ".astype(np.float32)"),
     ("both sides are rounded", "reco[at:at + len(x)], x)", "reco[at:at + len(x)].astype(np.float32), x.astype(np.float32))"),
     ("only the number of rows is compared", "np.array_equal(reco[at:at + len(x)], x)", "len(reco[at:at + len(x)]) == len(x)"),
     ("other weights accepted", "if not f.max() - f.min() <= SAME * f.max():", "if False:"),
     ("a wide limit for the weights", "1e-12", "1e-6"),
     ("a missing weight accepted", "if not np.array_equal(mine > 0, w > 0) or not (mine > 0).any():", "if False:"),
     ("the periods in the order of the call", "return order, float(np.median(f))", "return sorted(order), float(np.median(f))"),
     ("the exposure forgotten", "return order, float(np.median(f))", "return order, 1.0"),
     ("the signal's weight", "float(w[rows].sum())", "float(w.sum())"),
     ("a report that failed", 'report.get("pass") is not True or ', ""),
     ("a report on some periods only", ' or report.get("partial") is not False', ""),
     ("another list of periods", 'if set(files) != set(report["bkg"]["first_row"]) or', "if"),
     ("a target twice", ' or len({t["sha256"] for t in targets}) != len(targets) or len({t["name"] for t in targets}) != len(targets)', ""),
     ("other columns", "list(targets[0]) != COLUMNS", "set(targets[0]) != set(COLUMNS)"),
     ("the counting files aren't compared", 'cm.read(path, sums, report["sha256"])', "sums[path] = report['sha256'][path]"),
     ("a target isn't compared", '{t["path"]: t["sha256"]}), allow', '{t["path"]: cm.hashlib.sha256(open(t["path"], "rb").read()).hexdigest()}), allow'),
     ("always the first shifted version", 't["u"] == names.index(version)', 't["u"] == 0'),
     ("an unknown version is taken for central", 'if trees[t["version"]] is None:\n            cm.stop(f"the counting files have no version {t[\'version\']}")', 'if trees[t["version"]] is None:\n            trees[t["version"]] = trees["central"]'),
     ("the files without a table aren't named", '"without_table": missing', '"without_table": []'),
     ("always the same end", "return int(bool(missing))", "return 0")]
FAULTS = [("ibu2r.py", *f) for f in A] + [("moved_rows.py", *f) for f in B]


def one(base, i):
    here = base / f"r{i}"
    shutil.copytree(base / "repo", here, copy_function=os.link)
    folder = here / HERE.relative_to(REPO)
    name = "the untouched programs"
    if i:
        program, name, old, new = FAULTS[i - 1]
        text = (HERE / program).read_text()
        if text.count(old) != 1:
            return i, f"its place is there {text.count(old)} times", name
        (folder / program).unlink()                                  # a link to the copy's file: replace it, don't write into it
        (folder / program).write_text(text.replace(old, new))
    r = subprocess.run([sys.executable, "-I", "-B", str(folder / "test_ibu2r.py")], capture_output=True, text=True, env={**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}, timeout=300)
    shutil.rmtree(here)
    good = (r.returncode != 0) == bool(i)
    return i, ("noticed" if i else "passes") if good else ("NOT NOTICED" if i else "FAILS"), name


def main(argv):
    n = int(argv.pop(argv.index("-j") + 1)) if "-j" in argv else 1
    span = [int(x) for x in argv if x != "-j"] or [0, len(FAULTS)]
    with tempfile.TemporaryDirectory() as t, ThreadPoolExecutor(n) as pool:
        shutil.copytree(REPO, Path(t) / "repo", ignore=shutil.ignore_patterns(".git", "__pycache__", "receipts"))
        bad = []
        for i, state, name in pool.map(lambda i: one(Path(t), i), range(span[0], span[-1] + 1)):
            print(f"{i:3d} {state}  {name}", flush=True)
            if state not in ("noticed", "passes"):
                bad.append(name)
    print(f"{span[-1] - span[0] + 1} run, {len(bad)} not as they should be: {bad}")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
