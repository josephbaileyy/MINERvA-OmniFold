#!/usr/bin/env python3
"""The check of one step at home, from its unpacked files: is every run there, is it whole, and are the known answers right? Runs on omni-fleet only.

    python3 -I -B check_runs.py --step trial|all --files <folder from unpack.py> --copies <the folder with version 2's copies at home>
                                  --match <the match's report.json> --out <new members.tsv>

It repeats at home what the job said about itself, with the arrays it reads from the archives: every file's sha256, the cross section's sum, the 13 known
answers (RULES.md, section 3), the weights each run read, |c - 1|, and the link between product and side file. For Tune v1 the sums of the events without a
true q3 or W must equal those of version 2's central weights, to 1e-12. It prints names, sums, counts and verdicts, and no cross section.
The file with the sums of the events without a true q3 or W names its run, its product, its weight files and its flux universe. All five are compared with the
list and with the product's own header, so that two swapped files can't pass. A new product that equals version 2's old one is a fault, too, unless nothing changes in it:
The match's report must be the one of the map that every part of the job ran with (maps.tsv from unpack.py), because its counts decide what may be equal.
In some variations a missed event's own weight is the central one, so nothing changes. Which ones these are says the match's report, made before any of these runs:
missed_weights_changed is 0. Only there may the truth weights be the original file, bit for bit, and there they must be.
members.tsv lists every run's files with their sha256. Beside it goes <its name>.check.json with pass, step, runs and members_sha256, the sum of that list.
Exit 0: everything is right. 1: something isn't, and then neither file is written."""
import argparse
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[7] / "nd-unfolding/few_vars"), str(HERE.parents[7] / "nd-unfolding/ensemble")]
import ensemble_common as common  # noqa: E402
import fv_batch  # noqa: E402
import known_answers as KA  # noqa: E402
import mk_steps  # noqa: E402

HEAD = ["run", "class", "weights_path", "weights_bytes", "weights_sha256", "w_sha256", "own_wt_sha256", "product_sha256", "xsec_sha256", "side_sha256", "added_sha256", "push_text_sha256", "max_off_one"]
ADDED_RTOL = 1e-12


def sha(b):
    return hashlib.sha256(b).hexdigest()


def arrays(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return {k: np.array(z[k]) for k in z.files}


def members(folder, parts):
    """{run: its line of the table} and {run: {file name: bytes}} of all parts. A run that is there twice stops the check."""
    lines, files = {}, {}
    for k in range(parts):
        text = (folder / f"part-{k}.tsv").read_text()
        if not text.startswith(fv_batch.HEAD):
            raise SystemExit(f"part-{k}.tsv has another head")
        for x in text.splitlines()[1:]:
            r = dict(zip(fv_batch.HEAD.rstrip("\n").split("\t"), x.split("\t"), strict=True))
            if r["run"] in lines:
                raise SystemExit(f"{r['run']} is there twice")
            lines[r["run"]] = r
        with tarfile.open(folder / f"part-{k}.tar") as t:
            for m in t:
                if m.isfile():
                    run, name = m.name.split("/", 1)
                    if name in files.setdefault(run, {}):
                        raise SystemExit(f"{m.name} is there twice")
                    files[run][name] = t.extractfile(m).read()
    return lines, files


def check(want, line, files, known, changed, old):
    """The faults of one run, and its row of members.tsv."""
    bad, rec = [], json.loads(files["record.json"])
    need = lambda ok, why: None if ok else bad.append(why)
    product, = [n for n in files if n.startswith("product/") and n.endswith(".npz")]
    data, side, added = (arrays(files[n]) for n in (product, "record.union.npz", "record.added.npz"))
    xsec, w = sha(np.ascontiguousarray(data["xsec_flat"]).tobytes()), rec["weights"] or {}
    need(line["state"] == "PASS" and rec["verdict"] == "PASS" and all(c["pass"] is True for c in rec["controls"].values()), f"state {line['state']}, record {rec['verdict']}")
    need((line["class"], rec["writer"], ",".join(rec["variables"])) == (want["class"], want["writer"], want["variables"]), "another class, writer or set of variables")
    need(xsec == rec["xsec_sha256"] == line["xsec_sha256"], "the cross section isn't the one in the record")
    need((sha(files[product]), sha(files["record.union.npz"]), sha(files["record.added.npz"])) == tuple(rec[k]["sha256"] for k in ("product", "union", "added")), "a file isn't the one in the record")
    read, header = (rec["bank_weight_sha256"] or {}).get("wt", ""), json.loads(str(data["meta"]))
    universe = want["argv"][want["argv"].index("--universes") + 1] if "--universes" in want["argv"] else None
    names = [str(added[k]) for k in ("run", "product_sha256", "weights_sha256", "own_wt_sha256", "flux_universe")]
    need(names == [want["run"], sha(files[product]), line["weights_sha256"], read, universe.split(":")[1] if (universe or "").startswith("Flux:") else "-1"],
         "the sums of the events without a true q3 or W belong to another run")
    if universe:
        need(header.get("universe") == universe, f"its product's header names {header.get('universe')}")
        need((header.get("bank_weight_sha256") or {}).get("wt") == read, "its product's header names other truth weights")
    else:
        need(header.get("ratio_sha256") == next(s for n, _, s in want["shared"] if n == "--ratio"), "its product's header names another starting shape")
    need(json.loads(str(side["meta"])).get("product_identity_sha256") == common.product_identity_sha256(data), "the side file belongs to another product")
    need((line["w_sha256"], line["weights_path"], line["weights_bytes"], line["weights_sha256"]) == (rec["w_sha256"], w.get("path"), str(w.get("bytes")), w.get("sha256")), "the table and the record name other weights")
    need(want["known"]["xsec"] is None or xsec == want["known"]["xsec"] == known[want["run"].removeprefix("old_")], "not version 2's cross section")
    need(not want["known"]["weights"] or rec["controls"].get("released", {}).get("pass") is True, "not version 2's event weights")
    if want["own"]:
        listed = {n.rsplit("_", 1)[1].removesuffix(".npy"): s for n, _, s in want["own"] if not n.endswith("_denom_nd.npy")}
        if want["swap"]:
            n = changed[want["run"].removeprefix("S1_")]
            need(line["own_wt_sha256"] != "-" and (line["own_wt_sha256"] == listed["wt"]) == (n == 0), f"its truth weights are {'the' if line['own_wt_sha256'] == listed['wt'] else 'not the'} "
                 f"original ones, but the match changes {n} of them")
            need((xsec == old) == (n == 0), f"its cross section {'equals' if xsec == old else 'differs from'} version 2's old one, but the match changes {n} of its weights")
            listed["wt"] = line["own_wt_sha256"]
        need(all((rec["bank_weight_sha256"] or {}).get(k) == s for k, s in listed.items()), "the run read other weights than the list names")
    c = rec["controls"]["completeness"]
    need(want["limit"] is None or (c["limit"] == want["limit"] and c["max_off_one"] <= want["limit"]), f"|c - 1| up to {c['max_off_one']}")
    if want["run"] == "ms139_tune_v1":
        a, b = added["sum_stored"], added["sum_released"]
        need(a.shape == b.shape == (17, 16) and b.any() and bool(np.all(np.abs(a - b) <= ADDED_RTOL * np.abs(b))), "the events without a true q3 or W differ from the central value's")
    return bad, [want["run"], want["class"], w.get("path"), w.get("bytes"), w.get("sha256"), rec["w_sha256"], read or "-", sha(files[product]), xsec, rec["union"]["sha256"],
                 rec["added"]["sha256"], rec["push_text"].get("sha256", "-"), repr(c["max_off_one"])], side


def main(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--step", choices=mk_steps.STEPS, required=True)
    ap.add_argument("--files", type=Path, required=True)
    ap.add_argument("--copies", type=Path, required=True)
    ap.add_argument("--match", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    selection, parts, *_ = mk_steps.STEPS[a.step]
    wanted = fv_batch.select(HERE / "runs.tsv", selection)
    known = {x.split("\t")[0]: x.split("\t")[1] for x in (HERE / "known.tsv").read_text().splitlines()[1:]}
    if KA.table(a.copies) != (HERE / "known.tsv").read_text():
        raise SystemExit("known.tsv isn't what version 2's copies give")
    match = json.loads(a.match.read_text())
    if match["passed"] is not True:
        raise SystemExit("the match didn't pass")
    used, want = (a.files / "maps.tsv").read_text(), match["sha256"]["miss_map.npz"]
    if used != "".join(f"{k}\t{want}\n" for k in range(parts)):
        raise SystemExit(f"the report belongs to the map {want}, but the job's parts ran with: {used.split()[1::2]}")
    changed = {k: v["missed_weights_changed"] for k, v in match["variations"].items()}
    print("variations that the missed events' own weights leave as they were:", " ".join(sorted(k for k, n in changed.items() if n == 0)) or "none")
    lines, files = members(a.files, parts)
    faults, rows, texts, off, equal = [], [], 0, [0.0], []
    for r in wanted:
        if r["run"] not in lines or "record.json" not in files.get(r["run"], {}):
            faults.append(f"{r['run']}: {lines.get(r['run'], {}).get('state', 'missing')}")
            continue
        old = sha(np.ascontiguousarray(KA.product(a.copies, r["run"])["xsec_flat"]).tobytes()) if r["swap"] else None
        bad, row, side = check(r, lines[r["run"]], files[r["run"]], known, changed, old)
        equal += [r["run"]] if row[HEAD.index("xsec_sha256")] == old else []
        faults += [f"{r['run']}: {x}" for x in bad]
        rows.append(row)
        texts += row[-2] != "-"
        off += [float(row[-1])] if r["limit"] is not None else []
        if r["run"].removeprefix("old_") in known and r["known"]["xsec"]:
            old = KA.side_file(a.copies, r["run"].removeprefix("old_"))
            print(f"{r['run']}: known cross section; side file, for information: {'the same numbers as' if np.array_equal(side['union_xsec'], old['union_xsec']) else 'DIFFERENT from'} version 2's")
    if extra := set(lines) - {r["run"] for r in wanted}:
        faults.append(f"runs that aren't in the list: {sorted(extra)}")
    print(f"{len(rows)} of {len(wanted)} runs read; classifier as text for {texts}; largest |c - 1| of the {len(off) - 1} runs with a limit: {max(off)}")
    print(f"new runs whose cross section equals version 2's old one: {len(equal)} of {sum(r['swap'] for r in wanted)}: {' '.join(equal) or 'none'}")
    for x in faults:
        print("FAULT", x)
    if faults:
        print("FAIL: no list written")
        return 1
    text = "".join("\t".join(map(str, x)) + "\n" for x in [HEAD, *rows])
    with open(a.out, "x") as f:
        f.write(text)
    with open(a.out.with_name(a.out.name + ".check.json"), "x") as f:
        f.write(json.dumps({"pass": True, "step": a.step, "runs": len(rows), "members_sha256": sha(text.encode())}) + "\n")
    print("PASS", a.out, sha(text.encode()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
