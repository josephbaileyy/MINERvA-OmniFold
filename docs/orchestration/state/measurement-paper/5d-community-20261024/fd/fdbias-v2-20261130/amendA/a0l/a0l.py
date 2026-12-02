"""FDBIAS Amendment A rev 2 (bound 105d826a), step A0-L: the local truth-adapter schema check (read-only).

For each of the amendment's 11 build truths (section 2), from committed inputs only:
  - the truth's weight model and ratio pin, read from fd_f0_regrade.TRUTHS / RATIO / HYP (the F0 regrade's own record);
  - the committed file whose sha256 equals the pin, found by hashing tracked JSON files (none is assumed by name);
  - that file's "schema" field;
  - a verdict against what fd_1b_toys runs unchanged (A1 rule) at its pinned sha:
      NATIVE                 nominal (r = 1), or model ratio_nd with schema s5e-shape-ratio/1
                             (fd_1b_toys.py: TRUTHS, truth_ratio's schema check, truth_model's ("ratio_nd", 1.0));
      ADAPTER-I              model eavail_shape with schema s5n-eavail-ratio/1 (s5n_pseudo.truth_weight's branch;
                             fd_1b_toys's truth_model does not route it);
      ADAPTER-II             an A7 truth (row 4) whose hypothesis file has schema s5p-coarse-ratio/1 or s5p-fine-ratio/1;
      UNKNOWN-NOT-COMMITTED  no tracked file carries the pin (its name is resolved from a committed sums file if listed);
      REJECTED               anything else.
It opens no residual, no xsec array and no NERSC path. Per the director's ruling of 2026-12-02 (option b), A0-L binds no
retained set: it reports per family what survives without adapters, and the verdict is HELD until the adapter package
returns to the director.

Usage: python3 -I a0l.py --out <record.json>     (run from anywhere inside the repository, on a clean tree)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# A0L_REPO (mutant runner only) points a copy of this file, kept outside the repository, back at the repository.
REPO = Path(os.environ.get("A0L_REPO") or subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"],
                                                         capture_output=True, text=True, check=True).stdout.strip())
AMENDMENT = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/AMENDMENT-A-DRAFT-20261202.md"
AMENDMENT_SHA256 = "105d826accfb0fdd53d9e4d7d89844d1ecc3e4af8b287eef4ce08cac851246ab"
CODE_PINS = {
    "nd-unfolding/fd_1b_toys.py": "869a65c3bcce1a3b56ecd197ecdf3b6cf2741e0611f91b582c3064f67967bc08",
    "nd-unfolding/s5n_pseudo.py": "8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6c",
    "nd-unfolding/fd_f0_regrade.py": "0dfa722c2b74abed09fb255ccb7c0e80e6c55eb922ea1326dd74e6c880697aa2",
    "nd-unfolding/pv-ladder/prep-SHA256SUMS": "29ac6b7ca0ffda2f6a433aa74d68481ed30ae3942fcf0d6e8f378e29a5f08403",
}
# the capability facts the verdicts rest on, checked in the pinned sources (C-CAP)
CAPABILITY = {
    "nd-unfolding/fd_1b_toys.py": ('TRUTHS = {"nominal": None, "genie_v3_g18": "bridged/genie_v3_g18.json", '
                                   '"genie_v3_ar23": "bridged/genie_v3_ar23.json"}',
                                   'if ratio.get("schema") != "s5e-shape-ratio/1":',
                                   'return ("nominal", 0.0) if truth == "nominal" else ("ratio_nd", 1.0)'),
    "nd-unfolding/s5n_pseudo.py": ('if name == "eavail_shape":',),
}
BUILD = {"GENIE": ("nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv"),
         "NuWro": ("W1", "W3", "A7_nuwro", "closure_nuwro"),
         "GiBUU": ("stage0c_gibuu", "A7_gibuu")}
NATIVE_SCHEMA = "s5e-shape-ratio/1"
ADAPTER_I = ("eavail_shape", "s5n-eavail-ratio/1")
ADAPTER_II_SCHEMAS = ("s5p-coarse-ratio/1", "s5p-fine-ratio/1")
SEARCH_ROOTS = ("docs/orchestration/state", "nd-unfolding")


class Refusal(Exception):
    pass


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, check=True).stdout


def controls() -> dict:
    """C-CLEAN, C-BLIND, C-PIN and C-CAP: refuse unless every pinned input is the bound one."""
    if git("status", "--porcelain", "--untracked-files=no").strip():
        raise Refusal("the tree has uncommitted changes to tracked files")
    got = sha256_bytes((REPO / AMENDMENT).read_bytes())
    if got != AMENDMENT_SHA256:
        raise Refusal(f"C-BLIND: {AMENDMENT} is {got}, not the bound {AMENDMENT_SHA256}")
    for rel, want in CODE_PINS.items():
        got = sha256_bytes((REPO / rel).read_bytes())
        if got != want:
            raise Refusal(f"C-PIN: {rel} is {got}, not {want}")
    for rel, needles in CAPABILITY.items():
        text = (REPO / rel).read_text()
        for n in needles:
            if n not in text:
                raise Refusal(f"C-CAP: {rel} lacks {n!r}")
    return {"amendment_sha256": AMENDMENT_SHA256, "code_pins": CODE_PINS, "head": git("rev-parse", "HEAD").strip()}


def load_regrade():
    sys.path.insert(0, str(REPO / "nd-unfolding"))
    try:
        import fd_f0_regrade
    finally:
        sys.path.pop(0)
    return fd_f0_regrade


def spec_of(entry: dict, ratio: dict, hyp: dict) -> tuple[str, str | None]:
    """(model, pin) for one fd_f0_regrade.TRUTHS entry: rows 1-2 carry ident; row 3 is the closure; row 4 an A7 d16."""
    if "ident" in entry:
        return entry["ident"]["truth"], entry["ident"]["eavail_ratio_sha256"]
    if "product" in entry:
        return "closure", ratio[entry["name"]]
    if "d16" in entry:
        return "f4", hyp[entry["d16"]]
    raise Refusal(f"no model for {entry.get('name')}")


def committed_index(roots=SEARCH_ROOTS) -> dict[str, list[str]]:
    """sha256 -> tracked JSON paths, over every tracked *.json under the roots (read from the clean tree)."""
    idx: dict[str, list[str]] = {}
    for rel in git("ls-files", "-z", "--", *[f"{r}/*.json" for r in roots]).split("\0"):
        if rel:
            idx.setdefault(sha256_bytes((REPO / rel).read_bytes()), []).append(rel)
    return idx


def sums_name(pin: str, sums_rel: str = "nd-unfolding/pv-ladder/prep-SHA256SUMS") -> str | None:
    for line in (REPO / sums_rel).read_text().splitlines():
        sha, _, name = line.partition("  ")
        if sha == pin:
            return name.removeprefix("./")
    return None


def classify(model: str, schema: str | None, found: bool) -> str:
    if model == "nominal":
        return "NATIVE"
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


def survey(regrade, index: dict[str, list[str]]) -> dict:
    by_name = {t["name"]: t for t in regrade.TRUTHS}
    truths, families = {}, {}
    for fam, members in BUILD.items():
        fv = {}
        for name in members:
            model, pin = spec_of(by_name[name], regrade.RATIO, regrade.HYP)
            paths = sorted(index.get(pin, [])) if pin else []
            schema = None
            if paths:
                schema = json.loads((REPO / paths[0]).read_text()).get("schema")
            verdict = classify(model, schema, bool(paths))
            truths[name] = {"family": fam, "model": model, "pin_sha256": pin, "committed_paths": paths,
                            "schema": schema, "sums_name": sums_name(pin) if pin and not paths else None,
                            "verdict": verdict}
            fv[name] = verdict
        families[fam] = {"members": fv, "status": family_status(fv)}
    return {"truths": truths, "families": families}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        ctl = controls()
        rec = survey(load_regrade(), committed_index())
    except Refusal as e:
        print(f"A0-L REFUSED: {e}")
        return 2
    empty = [f for f, s in rec["families"].items() if s["status"] != "HAS-NATIVE-MEMBER"]
    rec.update({"schema": "fdbias-a0l/1", "controls": ctl, "families_without_native_member": empty,
                "verdict": "HELD: no retained set is bound (the director's ruling of 2026-12-02, option b)"})
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    for name, t in rec["truths"].items():
        print(f"{t['family']:6s} {name:14s} {t['model']:13s} {t['schema'] or '-':20s} {t['verdict']}")
    for f, s in rec["families"].items():
        print(f"family {f}: {s['status']}")
    print(f"A0-L {rec['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
