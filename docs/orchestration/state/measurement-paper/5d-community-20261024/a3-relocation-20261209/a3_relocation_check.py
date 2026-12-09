#!/usr/bin/env python3
"""A3's relocation check (LL5D-AMENDMENT-A3-NEWPINS.md rev 4.2, section 6): the evidence behind C-RERUN's one
accepted pins_sha256 pair.

It authenticates its six inputs against the sha256s the binding names, then checks:
- the pins: schema fd-1b-pins/1; bank and detector_dir equal relocation.json's staged roots, which lie strictly under
  its stage root; exactly the old pinned files re-keyed (701 = 669 bank + 32 detector), each with the old sha256 and
  size; receipt_sha256 unchanged; the new manifest_sha256 equals the new manifest's sha256; the old pins'
  manifest_sha256 equals the old manifest's;
- the manifest: its bytes equal the old manifest's with only the old bank prefix replaced by the staged bank's (701
  lines), and the six GEANT tdw lines carry the bound tdw sha256 at their staged paths;
- the receipt: one RECEIPT row per path; for each pinned file the old and new sha256 and size equal its row's, and the
  new mtime_ns equals its row's; for each of the 32 listed-but-unpinned bank files the manifest's sha256 equals its
  row's; the rows under the two staged directories are exactly those 733 files;
- relocation.json: its old -> new map equals the re-keying of the pinned files, its unpinned map that of the 32
  listed-but-unpinned bank files, its roots are the old and staged roots, and its four sha256s equal the old and new
  pins' and manifests'.

MEASURES: byte and JSON equalities over committed records. CANNOT AUTHORIZE: a run, a staging step, or C-RERUN itself.
Exit 0 and verdict PASS only when every check holds; exit 3 with verdict FAIL and every problem listed otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "a3-relocation-check/1"
PINS_SCHEMA = "fd-1b-pins/1"
N_PINNED_BANK = 669
N_UNPINNED_BANK = 32
N_DETECTOR = 32
N_BANK = N_PINNED_BANK + N_UNPINNED_BANK
TDW_NAMES = tuple(f"GEANT_{p}_{i}_tdw.npy" for p in ("Neutron", "Pion", "Proton") for i in (0, 1))
INPUTS = ("old_pins", "old_manifest", "new_pins", "new_manifest", "receipt", "relocation")


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def strict_json(raw: bytes):
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise ValueError(f"duplicate key {k!r}")
            out[k] = v
        return out
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)


def parse_manifest(text: str) -> dict[str, str] | None:
    """`sha256  path` lines, path -> sha256; None on a malformed or duplicate line."""
    if not text.endswith("\n"):
        return None
    out: dict[str, str] = {}
    for line in text[:-1].split("\n"):
        h, sep, p = line.partition("  ")
        if not sep or len(h) != 64 or any(c not in "0123456789abcdef" for c in h) or not p or p in out:
            return None
        out[p] = h
    return out


def parse_receipt(text: str) -> tuple[dict[str, tuple[int, int, str]], list[str]]:
    """RECEIPT<TAB>path<TAB>size<TAB>mtime_ns<TAB>sha256 rows, path -> (size, mtime_ns, sha256). Other lines are the
    staging step's JSON log and are ignored. A malformed or duplicate RECEIPT row is a problem."""
    rows: dict[str, tuple[int, int, str]] = {}
    problems = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.startswith("RECEIPT"):
            continue
        f = line.split("\t")
        if len(f) != 5 or f[0] != "RECEIPT":
            problems.append(f"receipt line {n} is malformed")
            continue
        _, p, size, mt, h = f
        if not (size.isdigit() and mt.isdigit() and len(h) == 64):
            problems.append(f"receipt line {n} is malformed")
            continue
        if p in rows:
            problems.append(f"receipt path listed twice: {p}")
            continue
        rows[p] = (int(size), int(mt), h)
    return rows, problems


def _under(child: str, root: str) -> bool:
    return child.startswith(root.rstrip("/") + "/")


def check(raw: dict[str, bytes], want: dict[str, str], tdw_sha256: str) -> dict:
    problems: list[str] = []
    for k in INPUTS:
        got = sha256(raw[k])
        if got != want[k]:
            problems.append(f"{k}: sha256 {got} is not the bound {want[k]}")
    if problems:
        return {"schema": SCHEMA, "verdict": "FAIL", "problems": problems}
    try:
        op, np_, rel = (strict_json(raw[k]) for k in ("old_pins", "new_pins", "relocation"))
    except ValueError as e:
        return {"schema": SCHEMA, "verdict": "FAIL", "problems": [f"json: {e}"]}
    om_text, nm_text = raw["old_manifest"].decode("utf-8"), raw["new_manifest"].decode("utf-8")
    om, nm = parse_manifest(om_text), parse_manifest(nm_text)
    receipt, rp = parse_receipt(raw["receipt"].decode("utf-8"))
    problems += rp
    if om is None or nm is None:
        return {"schema": SCHEMA, "verdict": "FAIL", "problems": problems + ["a manifest is malformed"]}

    # roots, from relocation.json, checked against the pins on both sides
    try:
        (ob, nb), (od, nd) = rel["bank"], rel["detector_dir"]
        stage = rel["stage_root"]
    except (KeyError, TypeError, ValueError):
        return {"schema": SCHEMA, "verdict": "FAIL", "problems": problems + ["relocation.json lacks its roots"]}
    if (op.get("bank"), op.get("detector_dir")) != (ob, od):
        problems.append("old pins' roots are not relocation.json's old roots")
    if (np_.get("bank"), np_.get("detector_dir")) != (nb, nd):
        problems.append("new pins' roots are not relocation.json's staged roots")
    if not (_under(nb, stage) and _under(nd, stage)) or _under(nb, nd) or _under(nd, nb) or nb == nd:
        problems.append("staged roots are not disjoint and strictly under the stage root")
    if _under(stage, ob) or _under(ob, stage) or stage == ob or _under(stage, od) or _under(od, stage) or stage == od:
        problems.append("the stage root is not disjoint from the old roots")

    def rekey(p: str) -> str | None:
        if _under(p, ob):
            return nb.rstrip("/") + "/" + p[len(ob.rstrip("/")) + 1:]
        if _under(p, od):
            return nd.rstrip("/") + "/" + p[len(od.rstrip("/")) + 1:]
        return None

    # the pins
    if np_.get("schema") != PINS_SCHEMA or op.get("schema") != PINS_SCHEMA:
        problems.append(f"pins schema is not {PINS_SCHEMA}")
    if np_.get("receipt_sha256") != op.get("receipt_sha256"):
        problems.append("receipt_sha256 changed")
    if np_.get("manifest_sha256") != want["new_manifest"]:
        problems.append("new pins' manifest_sha256 is not the new manifest's")
    if op.get("manifest_sha256") != want["old_manifest"]:
        problems.append("old pins' manifest_sha256 is not the old manifest's")
    if set(np_) != set(op):
        problems.append("the pins' top-level keys differ")
    of, nf = op.get("files"), np_.get("files")
    if not isinstance(of, dict) or not isinstance(nf, dict):
        return {"schema": SCHEMA, "verdict": "FAIL", "problems": problems + ["pins files are not maps"]}
    mapping = {p: rekey(p) for p in of}
    n_bank = sum(_under(p, ob) for p in of)
    n_det = sum(_under(p, od) for p in of)
    if (n_bank, n_det, len(of)) != (N_PINNED_BANK, N_DETECTOR, N_PINNED_BANK + N_DETECTOR):
        problems.append(f"old pins hold {n_bank} bank + {n_det} detector of {len(of)}, not "
                        f"{N_PINNED_BANK} + {N_DETECTOR}")
    if None in mapping.values():
        problems.append("an old pinned path is under neither old root")
    if set(nf) != set(mapping.values()) or len(nf) != len(of):
        problems.append("the new pins are not exactly the old pinned files re-keyed")
    for p, q in mapping.items():
        a, b = of[p], nf.get(q)
        if not isinstance(a, dict) or not isinstance(b, dict):
            continue
        if set(a) != {"sha256", "size", "mtime_ns"} or set(b) != {"sha256", "size", "mtime_ns"}:
            problems.append(f"pin record keys differ: {q}")
        if (a.get("sha256"), a.get("size")) != (b.get("sha256"), b.get("size")):
            problems.append(f"sha256 or size changed: {q}")
        r = receipt.get(q)
        if r is None:
            problems.append(f"no receipt row: {q}")
        elif (r[0], r[2]) != (a.get("size"), a.get("sha256")) or r[1] != b.get("mtime_ns"):
            problems.append(f"receipt row differs from the pins: {q}")

    # the manifest
    old_bank_lines = [p for p in om if _under(p, ob)]
    if len(old_bank_lines) != N_BANK:
        problems.append(f"old manifest lists {len(old_bank_lines)} bank files, not {N_BANK}")
    expect_text = om_text.replace("  " + ob.rstrip("/") + "/", "  " + nb.rstrip("/") + "/")
    if nm_text != expect_text:
        problems.append("new manifest is not the old manifest with only the bank prefix replaced")
    for name in TDW_NAMES:
        if nm.get(nb.rstrip("/") + "/" + name) != tdw_sha256:
            problems.append(f"tdw line missing or wrong: {name}")
    unpinned = {p: rekey(p) for p in old_bank_lines if p not in of}
    if len(unpinned) != N_UNPINNED_BANK:
        problems.append(f"{len(unpinned)} listed-but-unpinned bank files, not {N_UNPINNED_BANK}")
    for p, q in unpinned.items():
        r = receipt.get(q)
        if r is None:
            problems.append(f"no receipt row: {q}")
        elif r[2] != om[p]:
            problems.append(f"receipt sha256 differs from the manifest: {q}")
    staged = {p for p in receipt if _under(p, nb) or _under(p, nd)}
    if staged != set(mapping.values()) | set(unpinned.values()):
        problems.append(f"the receipt's directory part holds {len(staged)} files, not exactly the "
                        f"{N_BANK + N_DETECTOR} pinned and listed files")

    # relocation.json
    for k, w in (("old_pins_sha256", want["old_pins"]), ("new_pins_sha256", want["new_pins"]),
                 ("old_manifest_sha256", want["old_manifest"]), ("new_manifest_sha256", want["new_manifest"])):
        if rel.get(k) != w:
            problems.append(f"relocation.json {k} is not the bound sha256")
    if rel.get("files") != mapping:
        problems.append("relocation.json's map is not the re-keying of the pinned files")
    if rel.get("staged_unpinned") != unpinned:
        problems.append("relocation.json's unpinned map is not the re-keying of the listed-but-unpinned files")
    if rel.get("receipt_file_sha256") != want["receipt"]:
        problems.append("relocation.json names another receipt")

    return {"schema": SCHEMA, "verdict": "FAIL" if problems else "PASS", "problems": problems,
            "inputs_sha256": dict(want), "tdw_sha256": tdw_sha256,
            "counts": {"pinned_bank": n_bank, "pinned_detector": n_det, "unpinned_bank": len(unpinned),
                       "manifest_lines": len(om), "receipt_rows": len(receipt)},
            "pins_pair": [want["old_pins"], want["new_pins"]]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for k in INPUTS:
        flag = k.replace("_", "-")
        ap.add_argument(f"--{flag}", type=Path, required=True)
        ap.add_argument(f"--{flag}-sha256", required=True)
    ap.add_argument("--tdw-sha256", required=True)
    a = ap.parse_args(argv)
    raw = {k: getattr(a, k).read_bytes() for k in INPUTS}
    want = {k: getattr(a, f"{k}_sha256") for k in INPUTS}
    out = check(raw, want, a.tdw_sha256)
    json.dump(out, sys.stdout, indent=1, sort_keys=True)
    sys.stdout.write("\n")
    return 0 if out["verdict"] == "PASS" else 3


if __name__ == "__main__":
    sys.exit(main())
