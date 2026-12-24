#!/usr/bin/env python3
"""Broken copies of v2_period_offsets.py and v2_period_audit.py, each run against its own tests.

    python3 -I -B mutants_v2_periods.py --clone DIR [--jobs N] [--only PROGRAM.py]     (DIR/.scratch-clone must exist; DIR itself is not changed)
Each copy runs from a temporary folder of links to DIR's files with the one changed file beside them. A copy counts as caught only
when a named test fails; a time limit, or tests that don't start, is INCONCLUSIVE. Exit 0 when all are caught."""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

O, A = "v2_period_offsets.py", "v2_period_audit.py"
TESTS = {O: "test_v2_period_offsets.py", A: "test_v2_period_audit.py"}
M = [
    ("a prior from any program passes", O, 'if m.get("code_sha256") != sa.sha256(_ND / "s5p_mc_truth_pred.py"):', "if False:"),
    ("a prior without its input's digest passes", O, 'or not is_sha256(m.get("npz_sha256")):', "or False:"),
    ("the prior is always called the central's", O, 'm["npz_sha256"] == central_npz}', "True}"),
    ("other 2D offsets pass", O, 'if {k: d[k]["sha256"] for k in PLAYLIST} != PLAYLIST:', "if False:"),
    ("version 1's input passes", O, ' or made["input_npz_sha256"] == sa.INPUT_NPZ_SHA256:', ":"),
    ("the assembly is not checked", O, "    vc.check_assembly(d, base)\n", ""),
    ("the central's input digest is not set", O, 'mock.patch.object(sa, "INPUT_NPZ_SHA256", made["input_npz_sha256"])', "contextlib.nullcontext()"),
    ("the central's background digest is not set", O, 'mock.patch.object(sa, "BKG_SHA256", made["bkg_dump_sha256"])', "contextlib.nullcontext()"),
    ("the label doesn't say where the offsets come from", O, '    doc["labels"]["offsets_from"] = OFFSETS_FROM\n', ""),
    ("the reader's text is printed", O, "contextlib.redirect_stdout(said), ", ""),
    ("the definition is not checked", O, ' or d["definition"] != "139":', ":"),
    ("a failed reader passes", O, "if rc != 0 or not made_at.is_file():", "if False:"),
    ("an existing output is replaced", O, "    if out.exists() or out.is_symlink():\n        refuse(f\"{out} exists\")\n", "    out.unlink(missing_ok=True)\n"),
    ("a file's bytes are not checked", A, "if hashlib.sha256(raw).hexdigest() != sha256:", "if False:"),
    ("a readout of another manifest passes", A, 'd["readout_5a"]["sha256"], manifests,', 'd["readout_5a"]["sha256"], pins["manifest"],'),
    ("a readout of another 5A passes", A, 'd["cresp"]["sha256"], d["readout_5a"]["sha256"],', 'd["cresp"]["sha256"], pins["readout_5a"],'),
    ("the unfolds' digests are not the readout's", A, ' == pins["unfolds"]\n', ' != {}\n'),
    ("an extra unfold passes", A, "all(set(part[k]) == {", "all(set(part[k]) >= {"),
    ("a member from the other part's manifest passes", A,
     'all(set(part[k]) == {n for (_, b), n in name.items() if (b == "None") == (k == "centrals")} for k in PARTS)', "set(have) == set(name.values())"),
    ("the replicas are read under the centrals' folder", A, 'full({"path": d["manifests"][k]["root"]})', 'full({"path": d["manifests"]["centrals"]["root"]})'),
    ("a replica without the completeness fix passes", A, 'if b != "None" and {k:', "if False and {k:"),
    ("one of the fixed files is not pinned", A, """                "s5c_pseudo.py": "b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c",\n""", ""),
    ("malformed manifests pass", A, 'if set(d["manifests"]) != set(PARTS) or any(', "if False and any("),
    ("another seed passes", A, 'str(m["bootstrap_seed"])) \\', "b) \\"),
    ("another period's input passes", A, '{P: {npz for npz, _ in v} for P, v in made.items()} == {P: {npz} for P, npz in pins["input_npz"].items()}', "True"),
    ("two background files pass", A, "len(set.union(*made.values())) == len(PER)", "True"),
    ("another period's truth passes", A, '(m["schema"], m["npz_sha256"], m["code_sha256"],', '(m["schema"], pins["input_npz"][P], m["code_sha256"],'),
    ("the shares are the readout's own", A, 'e = {P: float(np.mean(pl[f"e_{P}"])) for P in PER}', 'e = dict(ro["constants"]["exposure_share"])'),
    ("the block is the readout's own", A, '    C = k * np.einsum("p,pi,pj->ij", w, off, off)\n', '    C = np.asarray(ro["C_PL5D"]["C_PL5D_rel"], float)\n'),
    ("the floor is not compared", A, 'near(np.sqrt(np.diag(Cn)), said["noise_floor_sigma_rel"])', "True"),
    ("sigma_M is not compared", A, 'near(np.sqrt(np.diag(M)), ro["sigma_rel_M"])', "True"),
    ("the offsets are not compared", A, 'near(off[i], gv[P]["g_5b"], 0, TOL)', "True"),
    ("the offsets' noise is not compared", A, 'near(g_sig[i], gv[P]["g_5b_noise_sigma"])', "True"),
    ("the noise forgets the common part", A, 'gn = D - np.einsum("p,pbi->bi", w, D)[None]', "gn = D"),
    ("another 2D file passes", A, "    if bad:\n", "    if False:\n"),
    ("version 1's input passes the audit", A, "            or d[\"central_made_from\"][\"input_npz_sha256\"] == sa.INPUT_NPZ_SHA256:", "            or False:"),
    ("the audit's assembly is not checked", A, '    if meta.get("definition") != "139" or', "    if False and"),
    ("version 1's own first step runs", A, 'mock.patch.object(au, "load_5b", lambda a, U, S: load(d, full, U, S)),', ""),
    ("the 2D unfolds' digests are not checked", A, 'lambda p: sha256(to(p))', 'lambda p: next((v["sha256"] for k, v in json.loads(full(d["analysis_2d"]).read_text())["_runs"].items() if k == str(p)), None) or sha256(p)'),
    ("the 2D unfolds are read at their old paths", A, "return Path(where[\"here\"]) / p.relative_to(where[\"recorded\"]) if p.is_relative_to(where[\"recorded\"]) else p", "return p"),
    ("the 2D truth forgets the bin widths", A, " * nucleons * pot * width\n", " * nucleons * pot\n"),
    ("the 2D grid is not checked", A, "    if not all(a.shape == np.shape(b)", "    if False and not all(a.shape == np.shape(b)"),
    ("a 2D cell without flux gets a number", A, ' & (h["hFlux_pt"][:, None] > 0))', ")"),
    ("a relative folder passes", A, "isinstance(v, str) and Path(v).is_absolute()", "isinstance(v, str)"),
    ("the replicas are in another order", A, '"D": {P: list(D[i]) for', '"D": {P: list(D[i][::-1]) if i else list(D[i]) for'),
    ("the ratios handed on are the offsets", A, '"r": by(ratio)', '"r": by(1 + 2 * off)'),
]


def one(job):
    nd, i, (name, f, a, b) = job
    src = (nd / f).read_text()
    with tempfile.TemporaryDirectory() as t:
        new = Path(t) / "nd-unfolding"
        (new / "tests").mkdir(parents=True)
        os.symlink(nd.parent / "docs", Path(t) / "docs")
        for p in nd.iterdir():
            if p.name not in ("tests", "__pycache__", f):
                (new / p.name).write_bytes(p.read_bytes()) if p.suffix == ".py" else os.symlink(p, new / p.name)
        for p in (nd / "tests").glob("*.py"):
            (new / "tests" / p.name).write_bytes(p.read_bytes())
        (new / f).write_text(src.replace(a, b))
        (Path(t) / "tmp").mkdir()
        try:
            r = subprocess.run([sys.executable, "-B", f"tests/{TESTS[f]}", "-f"], cwd=new, capture_output=True, text=True, timeout=120,
                               env={**os.environ, "TMPDIR": f"{t}/tmp"})
        except subprocess.TimeoutExpired:
            return i, name, "INCONCLUSIVE", "time limit"
    hit = re.search(r"^(?:FAIL|ERROR): (test_\w+)", r.stderr, re.M)
    if r.returncode == 0:
        return i, name, "SURVIVED", ""
    return (i, name, "CAUGHT", hit[1]) if hit else (i, name, "INCONCLUSIVE", r.stderr.strip()[-150:])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clone", type=Path, required=True)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--only", choices=sorted(TESTS))
    a = ap.parse_args()
    todo = [m for m in M if a.only in (None, m[1])]
    nd = a.clone.resolve() / "nd-unfolding"
    if not (nd.parent / ".scratch-clone").is_file():
        sys.exit("STOP: not a scratch clone")
    for name, f, x, _ in todo:
        if (nd / f).read_text().count(x) != 1:
            sys.exit(f"STOP: {name}: its text is in {f} {(nd / f).read_text().count(x)} times")
    # the unchanged files must pass in the same layout
    for f in TESTS if a.only is None else [a.only]:
        r = one((nd, 0, ("unchanged", f, "", "")))
        print(f"unchanged {f}: {'pass' if r[2] == 'SURVIVED' else r}", flush=True)
        if r[2] != "SURVIVED":
            return 1
    with ThreadPoolExecutor(a.jobs) as ex:
        out = []
        for r in ex.map(one, [(nd, i, m) for i, m in enumerate(todo, 1)]):
            out.append(r)
            print(f"{r[0]:2d} {r[2]:12s} {r[1]}: {r[3]}", flush=True)
    n = sum(r[2] == "CAUGHT" for r in out)
    print(f"{n} of {len(todo)} caught")
    return 0 if n == len(todo) else 1


if __name__ == "__main__":
    sys.exit(main())
