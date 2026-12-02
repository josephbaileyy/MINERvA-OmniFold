"""FDBIAS Amendment A rev 2 (bound 105d826a), step A0-L v2: the local truth-adapter schema check (read-only).

For each of the amendment's 11 build truths (section 2):
  - the truth's weight model and ratio pin, from fd_f0_regrade's TRUTHS / RATIO / HYP, evaluated by a fail-closed AST
    evaluator from the bytes C-PIN hashed (fd_f0_regrade is never imported, so none of its imports run);
  - the ratio file named for it in the pinned ratio manifest (amendA/manifest/ratio_manifest.tsv), read with
    ``git show <HEAD>:<path>``, whose sha256 must equal the pin; its "schema" is parsed from those same bytes;
  - a verdict against what fd_1b_toys runs (A1 rule) under its native install (s5e_candidate.install ->
    s5e_deform.install_ratio_truth, which adds ratio_nd for schema s5e-shape-ratio/1), all at pinned shas:
      NATIVE                 nominal with no ratio pin, or model ratio_nd with schema s5e-shape-ratio/1;
      ADAPTER-I              model eavail_shape with schema s5n-eavail-ratio/1 (s5n_pseudo.truth_weight's branch;
                             fd_1b_toys's truth_model does not route it);
      ADAPTER-II             an A7 truth (row 4) whose hypothesis file has schema s5p-coarse-ratio/1 or s5p-fine-ratio/1;
      UNKNOWN-NOT-COMMITTED  the truth is not in the manifest (its name is resolved from the pinned prep sums file);
      REJECTED               anything else, including a nominal entry that carries a ratio pin.
Every file it reads goes through amendA/manifest/readset.py: one fixed commit, an allowlist (the pinned files below,
the manifest and the manifest's ratio paths) and a denylist. The record lists the read set. It opens no other file:
no residual, no xsec array, no NERSC path. v1 (run b5d82620) hashed every tracked JSON under two roots instead; see
run/ERRATUM.md. Per the director's ruling of 2026-12-02 (option b), A0-L binds no retained set: it reports per family
what survives without adapters, and the verdict is HELD until the adapter package returns to the director.

Usage: python3 -I a0l.py --out <record.json>     (run from anywhere inside the repository, on a clean tree)
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# A0L_REPO (mutant runner only) points a copy of this file, kept outside the repository, back at the repository.
REPO = Path(os.environ.get("A0L_REPO") or subprocess.run(
    ["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True,
    env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")}).stdout.strip())
AMENDA = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA"
sys.path.insert(0, str(REPO / AMENDA / "manifest"))
import readset  # noqa: E402

AMENDMENT = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/AMENDMENT-A-DRAFT-20261202.md"
AMENDMENT_SHA256 = "105d826accfb0fdd53d9e4d7d89844d1ecc3e4af8b287eef4ce08cac851246ab"
MANIFEST_SHA256 = "c44a1d7544c0368dedbce48e031b10c3f201c0d3e88462680aaed5a6ef0b4f29"
SUMS = "nd-unfolding/pv-ladder/prep-SHA256SUMS"
REGRADE = "nd-unfolding/fd_f0_regrade.py"
CODE_PINS = {
    "nd-unfolding/fd_1b_toys.py": "869a65c3bcce1a3b56ecd197ecdf3b6cf2741e0611f91b582c3064f67967bc08",
    "nd-unfolding/s5n_pseudo.py": "8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6c",
    "nd-unfolding/fd_f0_regrade.py": "0dfa722c2b74abed09fb255ccb7c0e80e6c55eb922ea1326dd74e6c880697aa2",
    "nd-unfolding/s5e_candidate.py": "bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7",
    "nd-unfolding/s5e_deform.py": "6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f",
    SUMS: "29ac6b7ca0ffda2f6a433aa74d68481ed30ae3942fcf0d6e8f378e29a5f08403",
    f"{AMENDA}/manifest/readset.py": "6586e7c85dda6cd8e1eabc8e2e7b9c2eaf7dc0595781913c9944e7a26bd4f27d",
}
# the capability facts the verdicts rest on, checked in the pinned bytes (C-CAP)
CAPABILITY = {
    "nd-unfolding/fd_1b_toys.py": ('TRUTHS = {"nominal": None, "genie_v3_g18": "bridged/genie_v3_g18.json", '
                                   '"genie_v3_ar23": "bridged/genie_v3_ar23.json"}',
                                   'if ratio.get("schema") != "s5e-shape-ratio/1":',
                                   'return ("nominal", 0.0) if truth == "nominal" else ("ratio_nd", 1.0)',
                                   '    s5e_candidate.install(CONFIG)'),
    "nd-unfolding/s5n_pseudo.py": ('if name == "eavail_shape":',),
    "nd-unfolding/s5e_candidate.py": ('    s5e_deform.install_ratio_truth(s5n_pseudo)',),
    "nd-unfolding/s5e_deform.py": ('def install_ratio_truth(s5n_pseudo) -> None:',
                                   '        if name == "ratio_nd":',
                                   'if r is None or r.get("schema") != "s5e-shape-ratio/1":'),
}
STATIC_ALLOW = frozenset({AMENDMENT, readset.MANIFEST_REL, *CODE_PINS})
BUILD = {"GENIE": ("nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv"),
         "NuWro": ("W1", "W3", "A7_nuwro", "closure_nuwro"),
         "GiBUU": ("stage0c_gibuu", "A7_gibuu")}
NATIVE_SCHEMA = "s5e-shape-ratio/1"
ADAPTER_I = ("eavail_shape", "s5n-eavail-ratio/1")
ADAPTER_II_SCHEMAS = ("s5p-coarse-ratio/1", "s5p-fine-ratio/1")
Refusal = readset.Refusal


def controls(rs: readset.ReadSet) -> dict:
    """C-CLEAN, C-BLIND, C-PIN and C-CAP, all on bytes read from rs's one commit. Refuse unless each is the bound one."""
    if not readset.clean(REPO):
        raise Refusal("C-CLEAN: the tree has uncommitted changes to tracked files")
    try:
        rs.read_pinned(AMENDMENT, AMENDMENT_SHA256)
    except Refusal as e:
        raise Refusal(f"C-BLIND: {e}") from None
    text = {}
    for rel, want in CODE_PINS.items():
        try:
            text[rel] = rs.read_pinned(rel, want).decode()
        except Refusal as e:
            raise Refusal(f"C-PIN: {e}") from None
    for rel, needles in CAPABILITY.items():
        for n in needles:
            if n not in text[rel]:
                raise Refusal(f"C-CAP: {rel} lacks {n!r}")
    return {"amendment_sha256": AMENDMENT_SHA256, "code_pins": CODE_PINS, "manifest_sha256": MANIFEST_SHA256,
            "head": rs.commit, "sums_text": text[SUMS], "regrade_text": text[REGRADE]}


# The evaluator below (REGRADE_NAMES, Regrade, _changes, _ast_value, regrade_values) is self-contained: it uses only
# `ast` and `Refusal`. The adapter core compiles exactly these definitions from a0l.py's verified bytes (EVALUATOR).
REGRADE_NAMES = ("HYP", "RATIO", "TRUTHS")
EVALUATOR = ("REGRADE_NAMES", "Regrade", "_changes", "_ast_value", "regrade_values")


class Regrade:
    """fd_f0_regrade's TRUTHS, RATIO and HYP, evaluated from its verified bytes (never imported)."""

    def __init__(self, truths, ratio, hyp):
        self.TRUTHS, self.RATIO, self.HYP = truths, ratio, hyp


def _changes(stmt) -> str | None:
    """The name in REGRADE_NAMES that a top-level statement (other than that name's one plain assignment) rebinds,
    deletes, item- or attribute-assigns, declares global, or calls a method on at module level; None if it touches none.
    A function's body may read the names (and call their methods) freely: it does not run when the module is evaluated."""
    def walk(n, in_function: bool):
        if isinstance(n, ast.Name) and n.id in REGRADE_NAMES and isinstance(n.ctx, (ast.Store, ast.Del)):
            return n.id
        if isinstance(n, (ast.Subscript, ast.Attribute)) and isinstance(n.ctx, (ast.Store, ast.Del)) \
                and isinstance(n.value, ast.Name) and n.value.id in REGRADE_NAMES:
            return n.value.id
        if isinstance(n, (ast.Global, ast.Nonlocal)) and set(n.names) & set(REGRADE_NAMES):
            return sorted(set(n.names) & set(REGRADE_NAMES))[0]
        if not in_function and isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                and isinstance(n.func.value, ast.Name) and n.func.value.id in REGRADE_NAMES:
            return n.func.value.id
        inner = in_function or isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))
        for c in ast.iter_child_nodes(n):
            hit = walk(c, inner)
            if hit:
                return hit
        return None
    return walk(stmt, False)


def _ast_value(n, env: dict, where: str):
    """A fail-closed evaluator for exactly the node kinds fd_f0_regrade's three constants use (measured 2026-12-02):
    Constant, Tuple, Dict, dict(...) with keyword literals only, and RATIO[<str constant>]. Anything else refuses."""
    if isinstance(n, ast.Constant) and isinstance(n.value, (str, int, float, bool, type(None))):
        return n.value
    if isinstance(n, ast.Tuple):
        return tuple(_ast_value(e, env, where) for e in n.elts)
    if isinstance(n, ast.Dict):
        if any(k is None for k in n.keys):
            raise Refusal(f"regrade AST ({where}): dict unpacking at line {n.lineno} is outside the allowlist")
        out = {}
        for k, v in zip(n.keys, n.values):
            key = _ast_value(k, env, where)
            try:
                hash(key)
            except TypeError:
                raise Refusal(f"regrade AST ({where}): an unhashable dict key at line {n.lineno}") from None
            out[key] = _ast_value(v, env, where)
        return out
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "dict" and not n.args \
            and all(kw.arg is not None for kw in n.keywords):
        return {kw.arg: _ast_value(kw.value, env, where) for kw in n.keywords}
    if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and n.value.id == "RATIO" and "RATIO" in env \
            and isinstance(n.slice, ast.Constant) and isinstance(n.slice.value, str):
        if not isinstance(env["RATIO"], dict) or n.slice.value not in env["RATIO"]:
            raise Refusal(f"regrade AST ({where}): RATIO[{n.slice.value!r}] at line {n.lineno} is not defined")
        return env["RATIO"][n.slice.value]
    raise Refusal(f"regrade AST ({where}): {type(n).__name__} at line {getattr(n, 'lineno', '?')} is outside the allowlist")


def regrade_values(src: str) -> Regrade:
    """Evaluate HYP, RATIO and TRUTHS from fd_f0_regrade's source text without executing it. Each must have exactly one
    plain top-level assignment, RATIO's before TRUTHS's, and no other top-level statement may change it."""
    found = {}
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id in REGRADE_NAMES:
            if node.targets[0].id in found:
                raise Refusal(f"regrade AST: {node.targets[0].id} is assigned twice")
            found[node.targets[0].id] = node.value
            who = _changes(node.value)
        else:
            who = _changes(node)
        if who:
            raise Refusal(f"regrade AST: {who} is changed at line {node.lineno}, outside its one plain assignment")
    missing = set(REGRADE_NAMES) - set(found)
    if missing:
        raise Refusal(f"regrade AST: {sorted(missing)} not found")
    if found["RATIO"].lineno > found["TRUTHS"].lineno:
        raise Refusal("regrade AST: TRUTHS is assigned before RATIO, which it reads")
    hyp = _ast_value(found["HYP"], {}, "HYP")
    ratio = _ast_value(found["RATIO"], {}, "RATIO")
    truths = _ast_value(found["TRUTHS"], {"RATIO": ratio}, "TRUTHS")
    return Regrade(truths, ratio, hyp)


def spec_of(entry: dict, ratio: dict, hyp: dict) -> tuple[str, str | None]:
    """(model, pin) for one fd_f0_regrade.TRUTHS entry: rows 1-2 carry ident; row 3 is the closure; row 4 an A7 d16."""
    if "ident" in entry:
        return entry["ident"]["truth"], entry["ident"]["eavail_ratio_sha256"]
    if "product" in entry:
        return "closure", ratio[entry["name"]]
    if "d16" in entry:
        return "f4", hyp[entry["d16"]]
    raise Refusal(f"no model for {entry.get('name')}")


def sums_name(pin: str, sums_text: str) -> str | None:
    for line in sums_text.splitlines():
        sha, _, name = line.partition("  ")
        if sha == pin:
            return name.removeprefix("./")
    return None


def classify(name: str, model: str, schema: str | None, found: bool, pinned: bool = False) -> str:
    if name == "nominal" or model == "nominal":
        ok = name == "nominal" and model == "nominal" and not pinned and not found
        return "NATIVE" if ok else "REJECTED"
    if not found:
        return "UNKNOWN-NOT-COMMITTED"
    if model == "ratio_nd" and schema == NATIVE_SCHEMA:
        return "NATIVE"
    if (model, schema) == ADAPTER_I:
        return "ADAPTER-I"
    if model == "f4" and schema in ADAPTER_II_SCHEMAS:
        return "ADAPTER-II"
    return "REJECTED"


def family_status(verdicts: dict[str, str]) -> str:
    v = list(verdicts.values())
    if "NATIVE" in v:
        return "HAS-NATIVE-MEMBER"
    if "UNKNOWN-NOT-COMMITTED" in v:
        return "NO-NATIVE-MEMBER-UNLESS-UNKNOWN-RESOLVES"
    return "EMPTY-WITHOUT-ADAPTERS"


def survey(regrade, rs: readset.ReadSet, manifest: dict, sums_text: str) -> dict:
    by_name = {t["name"]: t for t in regrade.TRUTHS}
    truths, families = {}, {}
    for fam, members in BUILD.items():
        fv = {}
        for name in members:
            model, pin = spec_of(by_name[name], regrade.RATIO, regrade.HYP)
            paths, schema = [], None
            if name == "nominal" or model == "nominal":
                pass  # judged by label, model and pin together in classify(); never read
            elif pin is not None and name in manifest:
                rel, msha = manifest[name]
                if msha != pin:
                    raise Refusal(f"{name}: the manifest's sha256 {msha} is not fd_f0_regrade's pin {pin}")
                schema = json.loads(rs.read_pinned(rel, pin)).get("schema")
                paths = [rel]
            elif pin is None and manifest.get(name, (None, None)) != (None, None):
                raise Refusal(f"{name}: no pin in fd_f0_regrade, but a ratio in the manifest")
            if name == "nominal" and manifest.get(name, (None, None)) != (None, None):
                pin = pin or manifest[name][1]
            verdict = classify(name, model, schema, bool(paths), pin is not None)
            truths[name] = {"family": fam, "model": model, "pin_sha256": pin, "committed_paths": paths,
                            "schema": schema, "sums_name": sums_name(pin, sums_text) if pin and not paths else None,
                            "verdict": verdict}
            fv[name] = verdict
        families[fam] = {"members": fv, "status": family_status(fv)}
    return {"truths": truths, "families": families}


def run() -> dict:
    """The whole check; the read set must be exactly the allowlist, and the tree must not change during the run."""
    rs = readset.ReadSet(REPO, readset.head(REPO), STATIC_ALLOW)
    ctl = controls(rs)
    sums_text = ctl.pop("sums_text")
    regrade = regrade_values(ctl.pop("regrade_text"))
    manifest = rs.load_manifest(MANIFEST_SHA256)
    rec = survey(regrade, rs, manifest, sums_text)
    if set(rs.log) != rs.allow or len(rs.log) != len(set(rs.log)):
        raise Refusal(f"the read set {sorted(rs.log)} is not the allowlist {sorted(rs.allow)}, each read once")
    if not readset.clean(REPO) or readset.head(REPO) != rs.commit:
        raise Refusal("C-CLEAN: the tree or HEAD changed during the run")
    empty = [f for f, s in rec["families"].items() if s["status"] != "HAS-NATIVE-MEMBER"]
    rec.update({"schema": "fdbias-a0l/2", "controls": ctl, "read_set": list(rs.log),
                "deny_source": readset.DENY_SOURCE, "families_without_native_member": empty,
                "verdict": "HELD: no retained set is bound (the director's ruling of 2026-12-02, option b)"})
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        rec = run()
    except Refusal as e:
        print(f"A0-L REFUSED: {e}")
        return 2
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    for name, t in rec["truths"].items():
        print(f"{t['family']:6s} {name:14s} {t['model']:13s} {t['schema'] or '-':20s} {t['verdict']}")
    for f, s in rec["families"].items():
        print(f"family {f}: {s['status']}")
    print(f"A0-L read {len(rec['read_set'])} files, all allowlisted, from {rec['controls']['head']}")
    print(f"A0-L {rec['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
