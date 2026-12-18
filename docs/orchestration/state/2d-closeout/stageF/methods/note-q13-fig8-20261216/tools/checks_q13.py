#!/usr/bin/env python3
"""Q13's separate checks of the delivered Fig. 8 (note-exec, 2026-12-16).

usage: python3 -I checks_q13.py values <worktree> <fig8_ratio_data.json>
       python3 -I checks_q13.py caption <worktree> <fig8_ratio_data.json>
  Re-reads f_redraw3d.log (opened only at its pinned sha256) with code separate from the producer's, and checks:
  - the record's bins are the log's six bins below 3 GeV;
  - its refined 3D, GENIE CV and Valencia MEC values round to the log's modedecomp and mec tables;
  - each plotted ratio is the record's value divided by the record's denominator, bit for bit;
  - the two plotted series are exactly the computed ratios.
  It also recomputes the dip closure (E_avail <= 0.4 GeV) from the plotted denominator and prints it next to the log's
  own line, which uses mec_tot.
caption: the note's Fig. 8 caption (the figure environment that includes the installed file) must carry the lower
  panel's sentence and, for labels B (no unit on the axis), the unit the producer replaced (the record's caption_unit),
  and that unit's 10^-38 scale must put the plotted cross sections between 0.1 and 10.
"""
import hashlib
import json
import sys
from pathlib import Path

LOG = "docs/orchestration/state/2d-closeout/stageF/methods/re1/run2/f/new/f_redraw3d.log"
LOG_SHA = "d6a6fafbbe546226086bcb3b090f4cbf1c61213d04e4aaf870e4108edf84df57"


def table(text, head):
    rows = []
    for ln in text.split(head, 1)[1].splitlines()[3:]:
        if not ln.strip() or ln.startswith("["):
            break
        rows.append(ln.replace("[", " [ ").replace(",", " , ").replace(")", " ) ").split())
    return rows


TEX = "docs/analysis-note/sec5_xsec.tex"
FIGFILE = "figures/mode_decomp_mec_eavail_central.pdf"
LOWER = "Lower panel: the refined 3D result divided by each prediction."


def caption(repo, rec):
    tex = (repo / TEX).read_text()
    envs = [e.split(r"\end{figure}", 1)[0] for e in tex.split(r"\begin{figure}")[1:]]
    hit = [e for e in envs if FIGFILE in e]
    ok = len(hit) == 1 and hit[0].count(r"\caption{") == 1
    print(f"  {'OK  ' if ok else 'FAIL'} {TEX}: one figure environment includes {FIGFILE}, with one caption")
    if not ok:
        return False
    cap = hit[0].split(r"\caption{", 1)[1]
    checks = [(LOWER in cap, f"the caption has {LOWER!r}")]
    if rec["labels"] == "B":
        unit = rec["caption_unit"]
        checks.append((bool(unit) and unit in cap, f"the caption has the replaced axis unit {unit!r}"))
        checks.append(("10^{-38}" in (unit or "") and all(0.1 < v / 1e-38 < 10 for v in rec["refined3d"] + rec["genie_cv"]),
                       "the plotted cross sections are between 0.1 and 10 in that unit"))
    for good, what in checks:
        print(f"  {'OK  ' if good else 'FAIL'} {what}")
    return all(g for g, _ in checks)


def main():
    if len(sys.argv) != 4 or sys.argv[1] not in ("values", "caption"):
        raise SystemExit(__doc__)
    repo, rec = Path(sys.argv[2]), json.loads(Path(sys.argv[3]).read_text())
    if sys.argv[1] == "caption":
        good = caption(repo, rec)
        print(f"CAPTION :: {'PASS' if good else 'FAIL'}")
        raise SystemExit(0 if good else 1)
    raw = (repo / LOG).read_bytes()
    ok = True

    def say(good, what):
        nonlocal ok
        print(f"  {'OK  ' if good else 'FAIL'} {what}")
        ok &= bool(good)
    say(hashlib.sha256(raw).hexdigest() == LOG_SHA, f"{LOG}: sha256 {LOG_SHA[:12]} (pinned)")
    text = raw.decode()
    md, mc = table(text, "===== modedecomp ====="), table(text, "===== mec =====")
    six = [(float(r[2]), float(r[4])) for r in md if float(r[4]) <= 3.0]
    say([tuple(b) for b in rec["bins"]] == six, f"bins {six}")
    n = len(six)
    for i in range(n):
        d, c = md[i][6], md[i][7]
        d2, c2, m2 = mc[i][6], mc[i][7], mc[i][9]
        y, cv, mec = rec["refined3d"][i], rec["genie_cv"][i], rec["valencia_mec"][i]
        say(f"{y:.3e}" == d and f"{cv:.3e}" == c and f"{y:.2e}" == d2 and f"{cv:.2e}" == c2 and f"{mec:.1e}" == m2,
            f"bin {i}: refined 3D {y:.4e}, CV {cv:.4e}, MEC {mec:.2e} round to the log ({d}, {c}; {d2}, {c2}, {m2})")
    rg = [rec["refined3d"][i] / rec["genie_cv"][i] for i in range(n)]
    rm = [rec["refined3d"][i] / (rec["genie_cv"][i] + rec["valencia_mec"][i]) for i in range(n)]
    say(rec["ratio_genie"] == rg and rec["plotted_ratio_genie"] == rg, "refined 3D / GENIE: plotted = computed, bit for bit")
    say(rec["ratio_genie_mec"] == rm and rec["plotted_ratio_genie_mec"] == rm,
        "refined 3D / (GENIE + MEC): plotted = computed, bit for bit")
    dip = [i for i in range(n) if rec["bins"][i][1] <= 0.4]
    closed = sum(rec["valencia_mec"][i] for i in dip) / sum(rec["refined3d"][i] - rec["genie_cv"][i] for i in dip)
    logline = [ln.strip() for ln in text.splitlines() if "MEC fills" in ln]
    print(f"  info dip closure with the plotted denominator (CV + mec_only, bins {dip}): {100 * closed:.1f}%; "
          f"the log (mec_tot): {logline}")
    print(f"VALUES :: {'PASS' if ok else 'FAIL'}")
    raise SystemExit(0 if ok else 1)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
