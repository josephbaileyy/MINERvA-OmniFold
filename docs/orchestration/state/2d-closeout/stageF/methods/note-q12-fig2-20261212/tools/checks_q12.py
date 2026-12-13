#!/usr/bin/env python3
"""Q12 (note-exec, 2026-12-12): the comparisons run.sh makes. Each subcommand prints one line per check, "  OK   ..."
or "  FAIL ...", and exits 1 on any FAIL.

  pdftext <pdf> [allowed pair ...]
      text spans of the delivered PDF (PyMuPDF): no two spans of different texts intersect by more than 0.3 pt in both
      directions (note-q11a-panels-20261212/tools/checks_q11a.py pdftext, unchanged). An allowed pair is
      "text 1|text 2".
  values <repo> <fig2_heatmaps_data.json> <fig2_cells_data.json>
      every drawn heatmap value and strip point, re-read by this separately written code from the three receipts
      (sha256 checked here too): equal bit for bit, by functional name; the final arm's bold cells are exactly its
      |t| > 3.6 cells among the 42; each refinement marker is filled exactly when its |t| > 3.6.
"""
import hashlib
import json
import sys
from pathlib import Path

bad = 0
RECEIPTS = {
    "purity": ("docs/orchestration/state/s5c/d1/d1_summary.json",
               "f5c802e37bf196ed0c1ecbf2414decb7fa0f2bbc0459ca3422c191c26f4a3c44"),
    "lowcap": ("docs/orchestration/state/s5n/stage1/dev_receipt.json",
               "1ef4096c39e2cfb2ded7d7e70c649eebcea09fbd0b31dca97e7b9d16c9878526"),
    "final": ("docs/orchestration/state/s5e/cand/assess_receipt.json",
              "84266e309d1aae0d2db1db315750b8164413a7d0125fcaa4a6c9b25834261a2c"),
}


def check(ok, msg):
    global bad
    print(("  OK   " if ok else "  FAIL ") + msg)
    bad += not ok


def pdftext(pdf, *allowed):
    import pymupdf
    ok_pairs = {tuple(a.split("|")) for a in allowed}
    page = pymupdf.open(pdf)[0]
    spans = [(s["text"], pymupdf.Rect(s["bbox"])) for b in page.get_text("dict")["blocks"] for ln in b.get("lines", [])
             for s in ln["spans"] if s["text"].strip()]
    over, seen = [], []
    for i, (ta, a) in enumerate(spans):
        for tb, b in spans[i + 1:]:
            r = a & b
            if not r.is_empty and r.width > 0.3 and r.height > 0.3:
                ((seen if (ta, tb) in ok_pairs or (tb, ta) in ok_pairs else over)).append((ta, tb))
    check(not over, f"{Path(pdf).name}: {len(spans)} text spans, none intersecting another "
                    f"({len(seen)} allowed pairs; offending: {over[:8]})")


def values(repo, heat_json, cells_json):
    repo = Path(repo)
    arms = {}
    for k, (rel, want) in RECEIPTS.items():
        b = (repo / rel).read_bytes()
        got = hashlib.sha256(b).hexdigest()
        check(got == want, f"{rel}: sha256 {got[:12]} (pinned {want[:12]})")
        d = json.loads(b)
        if k == "purity":
            g = d["groups"]["split_F2"]
            arms[k] = (d["functional_names"], g["mean_rel"], g["se_rel"], g["n_experiments"])
        elif k == "lowcap":
            g = d["grid"]["C3_nominal"]
            arms[k] = (d["functional_names"], g["per_functional"]["mean_rel"], g["per_functional"]["se_rel"],
                       g["n_experiments"])
        else:
            g = d["points"]["nominal"]
            arms[k] = (d["functional_names"], g["per_functional"]["mean_rel"], g["per_functional"]["se_rel"], g["n"])
    names = arms["purity"][0]
    check(all(a[0] == names for a in arms.values()), "the three receipts list the same 153 functionals in one order")
    check([a[3] for a in arms.values()] == [9, 60, 40], f"ensemble sizes {[a[3] for a in arms.values()]} = [9, 60, 40]")
    val = {k: {n: 100.0 * m for n, m in zip(names, a[1])} for k, a in arms.items()}
    se = {k: {n: 100.0 * s for n, s in zip(names, a[2])} for k, a in arms.items()}
    fail = {k: {n: abs(m / s) > 3.6 for n, m, s in zip(names, a[1], a[2])} for k, a in arms.items() if k != "purity"}
    h = json.loads(Path(heat_json).read_text())
    for k in ("purity", "final"):
        cells = h["heatmaps"][k]
        check(sorted(c["name"] for c in cells) == sorted(f"EW{i}" for i in range(42)), f"heatmap {k}: the 42 EW cells")
        check(all(c["value"] == val[k][c["name"]] and c["err"] == se[k][c["name"]] for c in cells),
              f"heatmap {k}: every value and error equals the receipt's, bit for bit")
    nb = [c["name"] for c in h["heatmaps"]["final"] if c["bold"]]
    nf = [f"EW{i}" for i in range(42) if fail["final"][f"EW{i}"]]
    check(nb == nf, f"heatmap final: bold cells {nb} are its |t| > 3.6 cells {nf}")
    check(not any(c["bold"] for c in h["heatmaps"]["purity"]), "heatmap purity: no bold cell (as installed)")
    c = json.loads(Path(cells_json).read_text())
    want = sorted([n for n in names if n.startswith("J")] + ["total_integrated"])
    for k in ("purity", "lowcap", "final"):
        pts = [(s["filled"], p) for s in c["series"] if s["series"] == k for p in s["points"]]
        check(sorted(p["name"] for _, p in pts) == want, f"strip {k}: the 109 J cells and the total, once each")
        check(all(p["y"] == val[k][p["name"]] and p["err"] == se[k][p["name"]] for _, p in pts),
              f"strip {k}: every point and bar equals the receipt's, bit for bit")
        if k != "purity":
            nfill = sum(f for f, _ in pts)
            check(all(f == fail[k][p["name"]] for f, p in pts), f"strip {k}: filled exactly where |t| > 3.6 ({nfill})")


if __name__ == "__main__":
    {"pdftext": pdftext, "values": values}[sys.argv[1]](*sys.argv[2:])
    sys.exit(1 if bad else 0)
