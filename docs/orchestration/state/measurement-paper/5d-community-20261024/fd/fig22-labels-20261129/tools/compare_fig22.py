#!/usr/bin/env python3
"""The modes figure's sidecars against the NERSC render's (889e175b): the director's criteria of 2026-11-29.

usage: python3 -I compare_fig22.py <NERSC sidecar> <arm 0 sidecar> <arm 1 sidecar>

  arm 0 (fd_g_figures unchanged, drawn locally): equal to the NERSC sidecar in every field but the provenance ones
        (argv, code, versions, pdf_sha256, pdf_bytes) -- the plotted model, the inputs' digests, the options, the
        labels, the controls;
  arm 1 (the label change): equal to the NERSC sidecar in every field but those, and in the plotted model every item
        equal but exactly these strings: three modes:<n>:label texts, each the declared short form (EXPECTED_LABELS;
        the fourth, MINERvA Tune v1's, already reads its short form and must be unchanged and equal to it),
        and each modes:<n>:<k>:text1 that prints a negative distance, whose new text is the old one with its "-" set
        as U+2212. Every number (bar heights, positions, panels' sigma/projection/distance/chi2/fraction, axes) is
        compared exactly, as JSON values. Any other difference fails, and every difference is listed.
Exit 0 only if both arms meet their criterion.
"""
import json
import sys

PROVENANCE = {"argv", "code", "versions", "pdf_sha256", "pdf_bytes"}
EXPECTED_LABELS = {"modes:genie_cv:label": "GENIE", "modes:genie_mec:label": "GENIE + MEC",
                   "modes:nuwro:label": "NuWro: CH",
                   "modes:mnvtune_v1:label": "MINERvA Tune v1: prior (not an independent prediction)"}
MINUS = "\u2212"
CHANGED = 3   # labels that change; MINERvA Tune v1's row already read "MINERvA Tune v1: prior (...)"


def diff(a, b, path=""):
    if type(a) is not type(b):
        return [(path, a, b)]
    if isinstance(a, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            out += diff(a.get(k, "<absent>"), b.get(k, "<absent>"), f"{path}.{k}" if path else k)
        return out
    if isinstance(a, list):
        if len(a) != len(b):
            return [(path + "[len]", len(a), len(b))]
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in diff(x, y, f"{path}[{i}]")]
    return [] if a == b else [(path, a, b)]


nersc, arm0, arm1 = (json.load(open(p)) for p in sys.argv[1:4])
ok = True


def top(s):
    return {k: v for k, v in s.items() if k not in PROVENANCE}


print("== arm 0 (unchanged code) against NERSC, provenance fields excepted")
d0 = diff(top(nersc), top(arm0))
for p, a, b in d0:
    print(f"  DIFF {p}: {a!r} -> {b!r}")
print(f"  {'EQUAL' if not d0 else 'FAIL'}: {len(d0)} differing fields; provenance: argv, code, versions, pdf digest "
      f"(NERSC pdf {nersc['pdf_sha256'][:12]}, arm 0 {arm0['pdf_sha256'][:12]})")
ok &= not d0

print("== arm 1 (label change) against NERSC")
d1 = diff({k: v for k, v in top(nersc).items() if k != "plotted"}, {k: v for k, v in top(arm1).items() if k != "plotted"})
for p, a, b in d1:
    print(f"  DIFF (outside the plotted model) {p}: {a!r} -> {b!r}")
ok &= not d1
I0 = {it["gid"]: it for it in nersc["plotted"]["items"]}
I1 = {it["gid"]: it for it in arm1["plotted"]["items"]}
rest0 = {k: v for k, v in nersc["plotted"].items() if k != "items"}
rest1 = {k: v for k, v in arm1["plotted"].items() if k != "items"}
dr = diff(rest0, rest1, "plotted")
for p, a, b in dr:
    print(f"  DIFF {p}: {a!r} -> {b!r}")
ok &= not dr
if [it["gid"] for it in nersc["plotted"]["items"]] != [it["gid"] for it in arm1["plotted"]["items"]]:
    print("  FAIL the items are not the same gids in the same order")
    ok = False
nlab = nneg = 0
for gid, a in I0.items():
    b = I1.get(gid)
    if b is None:
        continue
    for p, x, y in diff(a, b, gid):
        if gid in EXPECTED_LABELS and p == f"{gid}.text" and y == EXPECTED_LABELS[gid]:
            nlab += 1
            print(f"  label {gid}: {x!r} -> {y!r}")
        elif gid.endswith(":text1") and p == f"{gid}.text" and "-" in x and y == x.replace("-", MINUS):
            nneg += 1
            print(f"  minus {gid}: {x!r} -> {y!r}")
        else:
            print(f"  FAIL undeclared difference {p}: {x!r} -> {y!r}")
            ok = False
neg_expected = sum(1 for gid, it in I0.items() if gid.endswith(":text1") and "-" in it["text"])
print(f"  {nlab} of {CHANGED} labels changed as declared; {nneg} of {neg_expected} negative distances set "
      f"with U+2212; {len(I0)} items compared")
same = [g for g in EXPECTED_LABELS if I0[g]["text"] == EXPECTED_LABELS[g]]
print(f"  labels already in their short form, unchanged: {same}; every label now as declared: "
      f"{all(I1[g]['text'] == t for g, t in EXPECTED_LABELS.items())}")
ok &= (nlab == CHANGED and same == ["modes:mnvtune_v1:label"] and nneg == neg_expected == 6
       and all(I1[g]["text"] == t for g, t in EXPECTED_LABELS.items()))
print(f"COMPARE :: {'PASS' if ok else 'FAIL'}")
sys.exit(0 if ok else 1)
