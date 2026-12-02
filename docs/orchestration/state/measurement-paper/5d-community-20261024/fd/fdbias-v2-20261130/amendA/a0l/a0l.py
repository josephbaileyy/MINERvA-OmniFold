"""FDBIAS Amendment A rev 2 (bound 105d826a), step A0-L v2: the local truth-adapter schema check (read-only).

For each of the amendment's 11 build truths (section 2):
  - the truth's weight model and ratio pin, from fd_f0_regrade.TRUTHS / RATIO / HYP (the F0 regrade's own record);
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
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# A0L_REPO (mutant runner only) points a copy of this file, kept outside the repository, back at the repository.
REPO = Path(os.environ.get("A0L_REPO") or subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"],
                                                         capture_output=True, text=True, check=True).stdout.strip())
AMENDA = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA"
sys.path.insert(0, str(REPO / AMENDA / "manifest"))
import readset  # noqa: E402

AMENDMENT = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/AMENDMENT-A-DRAFT-20261202.md"
AMENDMENT_SHA256 = "105d826accfb0fdd53d9e4d7d89844d1ecc3e4af8b287eef4ce08cac851246ab"
MANIFEST_SHA256 = "c44a1d7544c0368dedbce48e031b10c3f201c0d3e88462680aaed5a6ef0b4f29"
SUMS = "nd-unfolding/pv-ladder/prep-SHA256SUMS"
CODE_PINS = {
    "nd-unfolding/fd_1b_toys.py": "869a65c3bcce1a3b56ecd197ecdf3b6cf2741e0611f91b582c3064f67967bc08",
    "nd-unfolding/s5n_pseudo.py": "8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6c",
    "nd-unfolding/fd_f0_regrade.py": "0dfa722c2b74abed09fb255ccb7c0e80e6c55eb922ea1326dd74e6c880697aa2",
    "nd-unfolding/s5e_candidate.py": "bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7",
    "nd-unfolding/s5e_deform.py": "6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f",
    SUMS: "29ac6b7ca0ffda2f6a433aa74d68481ed30ae3942fcf0d6e8f378e29a5f08403",
    f"{AMENDA}/manifest/readset.py": "c82a173a5f5a5b8fd24d445a2cba9c540eed3a840932032fddf7c0017fdac5e2",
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
            "head": rs.commit, "sums_text": text[SUMS]}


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


def sums_name(pin: str, sums_text: str) -> str | None:
    for line in sums_text.splitlines():
        sha, _, name = line.partition("  ")
        if sha == pin:
            return name.removeprefix("./")
    return None


def classify(model: str, schema: str | None, found: bool, pinned: bool = False) -> str:
    if model == "nominal":
        return "REJECTED" if pinned or found else "NATIVE"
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
            if pin is not None and name in manifest:
                rel, msha = manifest[name]
                if msha != pin:
                    raise Refusal(f"{name}: the manifest's sha256 {msha} is not fd_f0_regrade's pin {pin}")
                schema = json.loads(rs.read_pinned(rel, pin)).get("schema")
                paths = [rel]
            elif pin is None and manifest.get(name, (None, None)) != (None, None):
                raise Refusal(f"{name}: no pin in fd_f0_regrade, but a ratio in the manifest")
            verdict = classify(model, schema, bool(paths), pin is not None)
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
    manifest = rs.load_manifest(MANIFEST_SHA256)
    rec = survey(load_regrade(), rs, manifest, sums_text)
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
