#!/usr/bin/env python3
"""The coverage table from replay_login.py --all-cases --json <dir> reports.

Each gate of each package gets one status:

* COVERED: it PASSed in a positive case (a case whose name starts neither with plant- nor with skip-).
* COVERED-NEG: a plant- case expected it to refuse and it did, but no positive case reached it (an error branch).
* DIAG-ONLY: it was reached only in a skip- diagnostic case, which is downstream of a C gate faked for a known red.
* NOT-COVERED: no case reached it.
* LIVE: an L gate, which the replay never runs locally (it answers it, or the gate is terminal).

Output: a markdown table, all gates or only the committed-file gates that are not COVERED (--uncovered). Exit 1 if
any input report is not a replay report.

Usage: python3 -I coverage_table.py <dir> [--uncovered]
"""
from __future__ import annotations

import json
import os
import sys


def load(d):
    reps = []
    for top, dirs, files in sorted(os.walk(d)):  # --all-cases --json writes one dir per package
        dirs.sort()
        for n in sorted(files):
            if n.endswith(".json"):
                with open(os.path.join(top, n)) as f:
                    r = json.load(f)
                if "gates" not in r or "verdict" not in r:
                    raise SystemExit("not a replay report: %s" % n)
                reps.append(r)
    if not reps:
        raise SystemExit("no replay reports under %s" % d)
    return reps


def status(gate_runs):
    cls = gate_runs[0][1]["class"]
    if cls == "L":
        return "LIVE"
    pos = [o for case, g in gate_runs if not case.startswith(("plant-", "skip-")) for o in [g["outcome"]]]
    neg = [g["outcome"] for case, g in gate_runs if case.startswith("plant-")]
    diag = [g["outcome"] for case, g in gate_runs if case.startswith("skip-")]
    if "PASS" in pos:
        return "COVERED"
    if "STOP" in neg:
        return "COVERED-NEG"
    if "PASS" in diag:
        return "DIAG-ONLY"
    return "NOT-COVERED"


def main(argv):
    d = argv[1]
    only = "--uncovered" in argv
    reps = load(d)
    by_pkg = {}
    for r in reps:
        by_pkg.setdefault(r["package"], []).append(r)
    out = ["| package | gate | class | status | gate text | cases that ran it |", "|---|---|---|---|---|---|"]
    totals = {}
    for pkg, rs in sorted(by_pkg.items()):
        lines = sorted({g["line"] for r in rs for g in r["gates"]})
        for ln in lines:
            runs = [(r["case"], g) for r in rs for g in r["gates"] if g["line"] == ln]
            st = status(runs)
            cls = runs[0][1]["class"]
            totals.setdefault(pkg, {}).setdefault((cls, st), 0)
            totals[pkg][(cls, st)] += 1
            if only and (cls != "C" or st == "COVERED"):
                continue
            ran = ",".join(sorted({c for c, g in runs if g["outcome"] != "NOT-RUN"})) or "-"
            text = runs[0][1]["text"].replace("|", "\\|")[:90]
            out.append("| %s | L%d | %s | %s | `%s` | %s |" % (pkg, ln, cls, st, text, ran))
    print("\n".join(out))
    print()
    for pkg, t in sorted(totals.items()):
        print("- %s: " % pkg + ", ".join("%s %s=%d" % (c, s, n) for (c, s), n in sorted(t.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
