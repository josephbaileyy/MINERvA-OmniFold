"""Mutation run of v2_cresp.py and v2_run_periods.py: each mutant is one change in a temporary copy of the module, run
against that module's own test file.

    python3 mutants_v2_added_blocks.py [PART OF | NAME]      # 1 3: the first third; NAME: the mutants whose name holds it

Exit 0: the baselines pass and every mutant of the part was killed."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[7]
ND = REPO / "nd-unfolding"
C, P = "v2_cresp.py", "v2_run_periods.py"
MUTANTS = [
    ("manifest bytes unchecked", C, "if hashlib.sha256(body).hexdigest() != digest:", "if False:"),
    ("two manifests accepted", C, "if len(hit) != 1:", "if not hit:"),
    ("certificate not needed", C, 'if len(good) != 1 or good[0] == 0 or "== HOOK RC 0" not in lines[good[0]:]:', "good = good or [1]\n    if False:"),
    ("hook exit code ignored", C, ' or "== HOOK RC 0" not in lines[good[0]:]:', ":"),
    ("certificate of another class", C, 'ln.startswith(f"CERTIFIED: {klass}, {n} of {n} ")', 'ln.startswith("CERTIFIED: ") and f", {n} of {n} " in ln'),
    ("certificate of another manifest", C, ' or str(says.get("manifest")).rpartition(":")[2] != digest:', ":"),
    ("certificate's member count", C, ' or says.get("members") != n or', " or"),
    ("table of another class", C, ' or t.get("class") != klass:', ":"),
    ("a member twice in the table", C, 'if m["name"] in out or not all(', "if not all("),
    ("input digests missing", C, "or not all(map(is_sha256, pair)):", "or False:"),
    ("table members unchecked", C, " or set(inputs_of) != set(want) or", " or"),
    ("manifest members unchecked", C, "if sorted(names) != sorted(want) or set(inputs_of)", "if not set(names) <= set(want) or set(inputs_of)"),
    ("product under another name", C, 'if Path(r["product"]).name != r["member"] or', "if"),
    ("shared products allowed", C, "if len({p[0] for p in pins.values()}) != len(pins) or", "if"),
    ("npz and bkg digests swapped", C, "(r[\"product_sha256\"], *inputs_of[name])", "(r[\"product_sha256\"], *inputs_of[name][::-1])"),
    ("assembly definition", C, '(m.get("schema"), m.get("definition")) != ("s1-assembly/1", d["definition"])', 'm.get("schema") != "s1-assembly/1"'),
    ("assembly source", C, '(c.get("schema"), c.get("npz_sha256")) != ("v2-s1-assembly/1", d["source_assembly_sha256"])', 'c.get("schema") != "v2-s1-assembly/1"'),
    ("assembly source schema", C, '(c.get("schema"), c.get("npz_sha256")) != ("v2-s1-assembly/1", d["source_assembly_sha256"])', 'c.get("npz_sha256") != d["source_assembly_sha256"]'),
    ("H2 definition unchecked", C, 'if d["h2_definition"]["sha256"] != bc.sa.DEFINITION_SHA256:', "if False:"),
    ("table column", C, '"C_resp": "C_resp",', '"C_resp": "C_total",'),
    ("table not in percent", C, "f\"{100 * r['relative_sigma'][k][i]:.2f}\"", "f\"{r['relative_sigma'][k][i]:.2f}\""),
    ("overwrite", C, "if out.exists() or out.is_symlink():", "if False:"),
    ("temporary directory left", C, "        shutil.rmtree(tmp, ignore_errors=True)\n", ""),
    ("not labelled preliminary", C, 'STATUS = "PRELIMINARY"', 'STATUS = "FINAL"'),
    ("periods: parts, members unchecked", P, "if set(got) != names or stems", "if stems"),
    ("periods: parts, roster unchecked", P, "or stems != set(want) or", "or"),
    ("periods: parts, table unchecked", P, ' or set(table) != (set(want) if part == "centrals" else names):', ":"),
    ("periods: parts, verdict ignored", P, "    check_verdict(d, base)\n", ""),
    ("periods: parts, a failed verdict", P, 'v.get("pass"), v.get("n_members")) != (', 'True, v.get("n_members")) != ('),
    ("periods: parts, a verdict of fewer members", P, 'v.get("pass"), v.get("n_members")) != (', 'v.get("pass"), len(PER) * (1 + cp.N_BOOT)) != ('),
    ("periods: parts, another class's verdict", P, 'v.get("class"), v.get("definition"), v', '"C_PL,5D", v.get("definition"), v'),
    ("periods: parts, a verdict at 135", P, 'v.get("class"), v.get("definition"), v', 'v.get("class"), d["definition"], v'),
    ("periods: parts, the verdict's reports", P, 'said = sorted((p["report"]["sha256"], p["producer_commit"]) for p in v["parts"])',
     'said = sorted((d["parts"]["centrals" if p["producer_commit"] == PARTS["centrals"][1] else "replicas"]["report"]["sha256"], p["producer_commit"]) for p in v["parts"])'),
    ("periods: parts, the verdict's producers", P, 'said = sorted((p["report"]["sha256"], p["producer_commit"]) for p in v["parts"])',
     'said = sorted((p["report"]["sha256"], next((c for k, (_, c) in PARTS.items() if d["parts"][k]["report"]["sha256"] == p["report"]["sha256"]), "")) for p in v["parts"])'),
    ("periods: parts, C-REPEAT ignored", P, 'for c in ("C-COMPLETE", "C-REPEAT"))', 'for c in ("C-COMPLETE",))'),
    ("periods: parts, C-COMPLETE ignored", P, 'for c in ("C-COMPLETE", "C-REPEAT"))', 'for c in ("C-REPEAT",))'),
    ("periods: parts, report of another kind", P, 'if r.get("schema") != "ensemble-class-verify-part/1" \\\n                or not', "if not"),
    ("periods: parts, report of another manifest", P, 'or (r.get("manifest") or {}).get("sha256") != d["parts"][k]["manifest"]["sha256"]:', "or False:"),
    ("periods: parts, table of the old class", P, "vc.table_pins(raw, klass)", 'vc.table_pins(raw, strict_json(raw, "t")["class"])'),
    ("periods: parts, table at another producer", P, 'if any(x.get("producer_commit") != producer for x in (t, *t["members"])):', "if False:"),
    ("periods: parts, a member at another producer", P, 'for x in (t, *t["members"])):', "for x in (t,)):"),
    ("periods: parts, table's own producer", P, 'for x in (t, *t["members"])):', 'for x in t["members"]):'),
    ("periods: parts, old products accepted", P, '{"code_sha256": code[name], "construction"', '{"construction"'),
    ("periods: parts, a producer file not named", P, " or not set(PRODUCT_CODE) <= set(named):", ":"),
    ("periods: parts, the estimator left out", P, "{**{k: named[k] for k in PRODUCT_CODE}, **PRODUCT_CANDIDATE}", "{k: named[k] for k in PRODUCT_CODE}"),
    ("periods: parts, another estimator expected", P, '"num_leaves": 31}}', '"num_leaves": 30}}'),
    ("periods: parts, two producer files left out", P, '"unfold_2d_omnifold_unbinned.py", "s5e_candidate.py", "s5e_deform.py")', '"unfold_2d_omnifold_unbinned.py")'),
    ("periods: parts, a producer file named twice", P, 'if len(named) != len(m["code_sha256"]) or', "if"),
    ("periods: shared products allowed", P, 'if len({m["product_sha256"] for m in members.values()}) != len(want):', "if False:"),
    ("periods: parts, two inputs in one period", P, "if source.setdefault(P, pins[name]) != pins[name]:", "source.setdefault(P, pins[name])\n        if False:"),
    ("periods: parts, two backgrounds in one period", P, "if source.setdefault(P, pins[name]) != pins[name]:", "if source.setdefault(P, pins[name])[0] != pins[name][0]:"),
    ("periods: replica number unchecked", P, '"bootstrap_seed": b, ', ""),
    ("periods: input npz unchecked", P, '"input_npz_sha256": pins[name][0], ', ""),
    ("periods: background unchecked", P, ', "bkg_dump_sha256": pins[name][1]}', "}"),
    ("periods: truth of another period", P, '(m.get("schema"), m.get("npz_sha256")) != ("s5p-mc-truth-pred/1", source[P])', 'm.get("schema") != "s5p-mc-truth-pred/1"'),
    ("periods: truth schema", P, '(m.get("schema"), m.get("npz_sha256")) != ("s5p-mc-truth-pred/1", source[P])', 'm.get("npz_sha256") != source[P]'),
    ("periods: truth by another tool", P, 'if m.get("code_sha256") != sa.sha256(_ND / "s5p_mc_truth_pred.py"):', "if False:"),
    ("periods: a truth may be missing", P, '    exact_keys(d["truths"], PER, "inputs: truths")\n', ""),
    ("periods: non-finite values", P, " or not np.all(np.isfinite(x)):", ":"),
    ("periods: shares need not sum to 1", P, " or abs(sum(e.values()) - 1) > 1e-12:", ":"),
    ("periods: share names", P, " or set(e) != set(PER) \\\n", " \\\n"),
    ("periods: negative integrals", P, " or not all(np.all(T[P] > 0) for P in PER):", ":"),
    ("periods: truth not divided out", P, "{P: x[P] / T[P] for P in PER}", "{P: x[P] / x['PA'] for P in PER}"),
    ("periods: noise about another mean", P, "D[P][i] - sum(e[Y] * D[Y][i] for Y in PER)", "D[P][i]"),
    ("periods: metric without C_resp", P, 'S["M"] / S["ff"]', 'S["C_total"] / S["ff"]'),
    ("periods: replica over the truth", P, "D = {P: [U @ xs[P][b] / x[P] - 1.0", "D = {P: [U @ xs[P][b] / T[P] - 1.0"),
    ("periods: k", P, "k = au.kfac(e)", "k = 1.0"),
    ("periods: assembly unchecked", P, "    vc.check_assembly(d, base)\n", ""),
    ("periods: H2 definition unchecked", P, 'if d["h2_definition"]["sha256"] != sa.DEFINITION_SHA256:', "if False:"),
    ("periods: definition 135 accepted", P, ' or d["definition"] != "139":', ":"),
    ("periods: not labelled preliminary", P, 'STATUS = "PRELIMINARY"', 'STATUS = "FINAL"'),
]


def tests(module: str, text: str) -> tuple[int, str]:
    """The module's test file, run in a tree of links whose only real copy is the changed module."""
    with tempfile.TemporaryDirectory(prefix="v2mut-") as t:
        root = Path(t) / "repo"
        nd = root / "nd-unfolding"
        nd.mkdir(parents=True)
        for p in REPO.iterdir():
            if p.name not in ("nd-unfolding", ".git"):
                (root / p.name).symlink_to(p)
        for p in ND.iterdir():
            if p.name != "tests" and p.suffix != ".py":
                (nd / p.name).symlink_to(p)
            elif p.suffix == ".py":
                shutil.copy(p, nd / p.name)
        shutil.copytree(ND / "tests", nd / "tests", ignore=lambda d, names: [n for n in names if not n.endswith(".py")])
        (nd / module).write_text(text)
        env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "TMPDIR": t}
        r = subprocess.run([sys.executable, "-I", "-B", str(nd / f"tests/test_{module}"), "-f"], capture_output=True, text=True, env=env)
    said = [x for x in r.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:", "Ran ", "OK", "FAILED"))]
    return (r.returncode if said else 99), " | ".join(said) or r.stderr[-200:]


def main() -> int:
    part, of = map(int, sys.argv[1:3]) if len(sys.argv) == 3 else (1, 1)
    alive = 0
    for m in (C, P):
        for f in (ND / m, ND / f"tests/test_{m}"):
            print(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  nd-unfolding/{f.relative_to(ND)}")
        rc, said = tests(m, (ND / m).read_text())
        print(f"BASELINE {m} rc {rc}: {said}", flush=True)
        if rc:
            return 1
    chosen = [x for x in MUTANTS if len(sys.argv) != 2 or sys.argv[1] in x[0]][part - 1::of]
    if not chosen:
        raise SystemExit("no such mutant")
    for name, module, old, new in chosen:
        text = (ND / module).read_text()
        if text.count(old) != 1:
            alive += 1
            print(f"BAD MUTANT {name}: the pattern occurs {text.count(old)} times", flush=True)
            continue
        rc, said = tests(module, text.replace(old, new))
        alive += rc in (0, 99)
        print(f"{ {0: 'SURVIVED', 99: 'BAD MUTANT'}.get(rc, 'KILLED')} {name}: {said}", flush=True)
    print(f"part {part} of {of}: {len(chosen) - alive} of {len(chosen)} mutants killed")
    return 1 if alive else 0


if __name__ == "__main__":
    raise SystemExit(main())
