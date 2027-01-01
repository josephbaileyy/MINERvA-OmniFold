#!/usr/bin/env python3
"""The note's coverage numbers at 139.57 MeV against their record (docs/orchestration/state/v2-20261130/coverage139-record-20270103).

Two kinds of rows, called by check_sec4_receipts.py:
  COV-T  every cell of the eight hadronic coverage tables of App. A.4 follows from the record by rounding
         (after tier3-design's comparison program of 1 January 2027);
  COV-n  a sentence is written out here with the record's numbers and must stand in the text exactly once.
Bounds are rounded away from zero. The wording of these sentences is tier3-design's. This file only fills in numbers.
"""
from __future__ import annotations

import csv
import functools
import hashlib
import re
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from pathlib import Path

REC = Path(__file__).resolve().parents[1] / "orchestration/state/v2-20261130/coverage139-record-20270103/hadronic"
PINS = {
    "joint-tests.tsv": "e6f84216a2852bac62962cd6be1df94ddf07a76c64ba235f6a86564c8290292d",
    "single-bins.tsv": "b686fea561772d188419596996a94d700a831c2c30c44f4b1f3ac7ef3a6650d3",
    "sixteen-regions.tsv": "3af35f7165108d8322b424ea627df15215c5a40d377461c44248d13291925035",
    "sums-and-shares.tsv": "a24e4f34b5f875a7b21960782b8ac7ca5edaf983723f89d8ba1f5b34a8c33be5",
    "text-numbers.tsv": "4bb1f48ecbd2e741234dee893d6d7e9a0aa8b491b629d7e45d8c42f50ef41b4f",
    "three-uncertainties.tsv": "805969a5e817a34a2ddc46c34dd6aab50ddfc3e5d0acabd606fec0d2aae5cebb",
}
S4, AP = "sec4_closure.tex", "appD_reproducibility.tex"
EA = r"E_{\mathrm{avail}}"
OVERRIDE: dict = {}  # the self-test plants altered values here: key -> (value, limit)
USED: set = set()


@functools.lru_cache(maxsize=1)
def _record() -> dict:
    out: dict = {}
    for name, sha in PINS.items():
        raw = (REC / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError(f"coverage record: pin moved: {name}")
        for r in csv.DictReader(raw.decode().splitlines(), delimiter="\t"):
            k = (r["id"], r["tune"], r["object"], r["reading"], r["quantity"])
            if k in out:
                raise ValueError(f"coverage record: twice: {k}")
            out[k] = (r["value"], r["limit"])
    return out


def rec(*k: str) -> tuple[str, str]:
    USED.add(k)
    return OVERRIDE[k] if k in OVERRIDE else _record()[k]


def val(*k: str) -> Decimal:
    return Decimal(rec(*k)[0])


def _n(*k: str) -> int:
    return int(rec(*k)[0])


def rd(x, d: int = 0) -> str:
    return str(Decimal(x).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP))


def up(x, d: int = 0) -> str:
    return str(Decimal(x).quantize(Decimal(1).scaleb(-d), rounding=ROUND_CEILING))


TWO = ("AR23", "G18")  # SuSAv2, Valencia
SPEC = {EA: "eavail", "q_3": "q3", "W": "w", f"({EA},q_3)": "eavail_q3", f"({EA},W)": "eavail_w"}
LETTERS = {"a": "eavail: E_avail 0.4 to 0.8 GeV", "b": "q3: q3 0 to 0.2 GeV/c", "c": "q3: q3 0.4 to 0.6 GeV/c", "d": "w: W 3 to 100 GeV",
           "e": "w: W 1.8 to 2.2 GeV", "f": "eavail_q3: E_avail 0.2 to 0.4 GeV, q3 1.2 to 2 GeV/c", "g": "eavail_w: E_avail 0.2 to 0.4 GeV, W 3 to 100 GeV"}
SUMS = ("A1 low recoil (E_avail < 0.4, q3 0.4 to 1.2), share", "A2 high E_avail and W (E_avail >= 1.5, W >= 1.8), share", "A3 E_avail 0.4 to 0.8, share",
        "A4 q3 0.8 to 1.2, share", "A5 W 1.4 to 1.8, share", "A5 W 3 to 100, share", "A4 q3 0 to 0.2, share", "B2 E_avail < 0.4",
        "B3 low-recoil 1 (E_avail < 0.4, q3 0.4 to 0.6, p_par < 20)", "B4 low-recoil 2 (E_avail < 0.4, q3 0.6 to 1.2, p_par < 20)")
COLS = [(t, r) for t in TWO for r in "TSF"]
NCELLS = 807  # comparisons made in the eight tables; fewer means that a table was not read whole. The columns "135" have another record


def _plain(c: str) -> str:
    return re.sub(r"\$\^\{\w\}\$", "", re.sub(r"\\text(?:bf|it)\{([^}]*)\}", r"\1", c)).strip().replace("$", "")


def _rows(src: str, label: str) -> list[list[str]]:
    lines = [x for x in src.split("\n") if not x.lstrip().startswith("%")]
    i = next(k for k, x in enumerate(lines) if "\\label{tab:" + label + "}" in x)
    j = next(k for k in range(i, len(lines)) if "\\bottomrule" in lines[k])
    return [x.strip().rstrip("\\").strip().split("&") for x in lines[i:j] if "&" in x and "multicolumn" not in x and "begin" not in x]


def _object(a: str, b: str) -> str:
    e = "E_avail " + a.replace("--", " to ") + " GeV"
    if b.startswith("q_3"):
        return f"eavail_q3: {e}, q3 {b[4:].strip().replace('--', ' to ')} GeV/c"
    return f"eavail_w: {e}, W {b[2:].strip().replace('--', ' to ')} GeV"


def tables(src: str) -> tuple[int, list[str]]:
    """(number of comparisons, what differs) for the eight hadronic tables."""
    n, bad = 0, []

    def same(what, printed, got):
        nonlocal n
        n += 1
        if printed != got:
            bad.append(f"{what}: note {printed}, record {got}")

    def bias(w, cell, *k):
        b = val(*k, "bias, relative to the mean truth") * 100
        same((*w, "bias"), _plain(cell), ("+" if b > 0 else "") + rd(b, 1) + "\\pm" + rd(val(*k, "standard error of the bias") * 100, 1))

    def chance(k, unit, d):
        return [rd(val(*k, f"chance of a false too low, {x} replica noise") * unit, d) for x in ("without", "with")]

    for c in _rows(src, "hadronic-coverage139-joint"):
        name = _plain(c[0])
        if name.startswith("Spectrum") or "tested" in "&".join(c):
            continue
        again, s = "2000" in name, SPEC[name.split(", 2000")[0]]
        r = "T, 2,000 replicas, repeated beside the test" if again else "T, 50 replicas" if s in ("eavail", "q3", "w") else "T, 2,000 replicas"
        for t, o in zip(TWO, (2, 8)):
            k, w = ("joint", t, s + ", joint region", r), ("joint", s, t, again)
            cnt, lim = rec(*k, "count")
            same((*w, "count"), _plain(c[o]), cnt)
            same((*w, "limit"), _plain(c[o + 2]), lim)
            same((*w, "target"), _plain(c[o + 1]), rd(val(*k, "target") * 100, 1))
            same((*w, "bold"), "textbf" in c[o], int(cnt) <= int(lim))
            same((*w, "chance"), _plain(c[o + 3]), "/".join(chance(k, 100, 2)))
            if not again:
                same((*w, "bins"), _plain(c[1]), rec(*k, "bins tested")[0])
                same((*w, "low"), _plain(c[o + 4]), rec("joint", t, s + ", single bins", "T, 50 replicas", "single bins at or below their limit")[0])
    i = 0
    for c in _rows(src, "hadronic-coverage139-bins"):
        if "Count" in "&".join(c):
            continue
        i += 1
        t, o = TWO[i > 10], _object(_plain(c[0]), _plain(c[1]))
        k, w = ("bins", t, o, "T, 50 replicas"), ("bins", t, o)
        cnt, lim = rec(*k, "count")
        low = int(cnt) <= int(lim)
        same((*w, "count"), _plain(c[2]), cnt)
        same((*w, "limit"), _plain(c[4]), lim)
        same((*w, "bold"), "textbf" in c[2], low)
        same((*w, "target"), _plain(c[3]), rd(val(*k, "target") * 100, 1))
        same((*w, "P"), _plain(c[5]), "/".join(dict.fromkeys(chance(k, 10000, 1))) if low else "--")
        bias(w, c[6], *k)
        same((*w, "ratio"), _plain(c[7]), rd(abs(val(*k, "bias over the tested uncertainty")), 2))
    for c in _rows(src, "hadronic-coverage139-single"):
        if "Count" in "&".join(c):
            continue
        s, t = SPEC[_plain(c[0])], _plain(c[1])
        u = {"eavail": ("E_avail ", " GeV"), "q3": ("q3 ", " GeV/c"), "w": ("W ", " GeV")}[s]
        for b, part in ((_plain(c[2]), 0), (_plain(c[6]), 1)):
            o = s + ": " + u[0] + b.replace("--", " to ") + u[1]
            k, w = ("single", t, o, "T, 50 replicas"), ("single", t, o)
            if part == 0:
                cnt, lim = rec(*k, "count")
                same((*w, "count"), _plain(c[3]), cnt)
                same((*w, "limit"), _plain(c[5]), lim)
                same((*w, "target"), _plain(c[4]), rd(val(*k, "target") * 100, 1))
            else:
                bias(w, c[7], *k)
                same((*w, "ratio"), _plain(c[8]), rd(abs(val(*k, "bias over the tested uncertainty")), 2))

    def six(cells, idn, objs):
        for c, (t, r), o in zip(cells, COLS, objs):
            same((idn, t, r, o), _plain(c), f"{rec(idn, t, o, r, 'count')[0]} ({rd(val(idn, t, o, r, 'expected count'))})")

    s = ""
    for c in _rows(src, "hadronic-coverage139-full"):
        if "Tested" in "&".join(c):
            continue
        s = SPEC[_plain(c[0])] if _plain(c[0]) else s
        six(c[2:], "full", [s + ", joint region"] * 6 if "Joint" in c[1] else [LETTERS[re.search(r"\{(\w)\}", x)[1]] + ", smallest count" for x in c[2:]])
    for c in _rows(src, "hadronic-coverage139-full-bins"):
        if "Tested" in "&".join(c) or "mathrm{avail}" in c[0]:
            continue
        o = _object(_plain(c[0]), _plain(c[1]))
        six(c[2:], "full-bins", [o] * 6)
        for x, (t, r) in zip(c[2:], COLS):
            same(("italic", t, r, o), "yes" if "textit" in x else "no", rec("full-bins", t, o, r, "low by the 2.5% standard")[0])
    for lab in ("sixteen-coverage139", "sixteen-coverage139-scaled"):
        sc = lab.endswith("scaled")
        for c in _rows(src, lab):
            name = _plain(c[0])
            if name == "Region":
                continue
            o = J16 if name == "Joint" else "region " + name
            for t, a in zip(TWO, (1, 3 if sc else 6)):
                k, w = (("regions-scaled", t, o, "S") if sc else ("regions", t, o, "T")), (lab, t, name)
                cnt, lim = rec(*k, "count")
                same((*w, "count"), _plain(c[a]), cnt)
                same((*w, "target"), _plain(c[a + 1]), rd(val(*k, "target") * 100, 1))
                if not sc:
                    same((*w, "limit"), _plain(c[a + 2]), lim)
                    same((*w, "bold"), "textbf" in c[a], int(cnt) <= int(lim))
                    if name != "Joint":
                        b = val(*k, "bias over the tested uncertainty")
                        same((*w, "bias"), _plain(c[a + 3]), ("+" if b > 0 else "") + rd(b, 2))
    got = [c for c in _rows(src, "sums-coverage139") if "Tested" not in "&".join(c)]
    same(("sums", "rows"), len(got), len(SUMS))
    for c, o in zip(got, SUMS):
        six(c[1:], "sums", [o] * 6)
    return n, bad


WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
OFF = "chance of a count this low with a fixed offset"
WORST = LETTERS["f"]
J16 = "joint region of the sixteen"
ALL96, ALL192 = "all 96 single bins", "all 192 single-bin counts"
T50, T2000, FIX = "T, 50 replicas", "T, 2,000 replicas", "T, fixed offset"


def _need(*facts: bool) -> None:
    if not all(facts):
        raise ValueError("a fact that the sentence rests on does not hold")


def _offset() -> tuple[list[Decimal], list[Decimal], set]:
    """Every chance of the bins that an offset could explain (above 2.5% at every tune where the bin is low), of the others, and the others' names."""
    by: dict = {}
    for k in _record():
        if k[0] == "offset-low-bins" and k[1] in TWO and k[4] == OFF:
            by.setdefault(k[2], []).append(val(*k))
    could = {o for o, v in by.items() if min(v) > Decimal("0.025")}
    _need(len(by) == 10, len(could) == 5)
    return [x for o in could for x in by[o]], [x for o in by if o not in could for x in by[o]], set(by) - could


def _low(s: str) -> tuple[int, int]:
    return _n("low-per-spectrum", "one or both tunes", s, T50, "single bins at or below their limit"), _n("low-per-spectrum", "both tunes", s, T50, "single bins tested")


def _j16(r: str, q: str) -> list[Decimal]:
    return [val("regions-joint", t, J16, r, q) for t in TWO]


def c1() -> str:
    lo, hi = (val("expected-single", "both tunes", ALL96, "T", f"expected count, {x}") for x in ("smallest", "largest"))
    _need(lo < 205 < hi)
    return "with 300 pseudo-experiments at each held-out tune, where about 205 should contain it"


def c2() -> str:
    a, b = _low("eavail_q3"), _low("eavail_w")
    _need(all(_n("low-per-spectrum", "one or both tunes", s, T50, "single bins at or below their limit") == 0 for s in ("eavail", "q3", "w")))
    return (rf"One bin at a time, ${EA}$, $q_3$, and $W$ alone show no sign of coverage that is too low. The two-dimensional spectra do worse: {WORDS[a[0]]} of {a[1]} bins in "
            rf"$({EA},q_3)$ and {WORDS[b[0]]} of {b[1]} in $({EA},W)$ contain the truth too rarely at one or both tunes.")


def c3() -> str:
    x = [_n("lowest-of-all", t, WORST, T50, "count") for t in TWO]
    return rf"At worst, at $0.2<{EA}<0.4~\mathrm{{GeV}}$ and $1.2<q_3<2~\mathrm{{GeV}}/c$, only {x[0]} and {x[1]} do at the two tunes"


def c4() -> str:
    q = [rec("joint", t, "q3, joint region", T50, "count") for t in TWO]
    _need(all(_n("joint", t, s + ", joint region", T2000, "count") == 0 for t in TWO for s in ("eavail_q3", "eavail_w")), all(int(a) <= int(b) for a, b in q))
    return f"Jointly, both two-dimensional spectra never contain it, and $q_3$ does so only {q[0][0]} and {q[1][0]} times."


def c5() -> str:
    a = _n("low-with-scaling", "one or both tunes", ALL96, "S", "low by the 2.5% standard with S, but above the limit with T at both tunes")
    b = _n("low-with-scaling", "one or both tunes", ALL96, "F", "of these, also low by the 2.5% standard with F")
    return f"{WORDS[a].capitalize()} other bins are also lower than expected with the scaling, {WORDS[b]} of them with the full uncertainty too."


def c6() -> str:
    others, cnt = _offset()[2], {}
    for k in _record():
        if k[0] == "bins" and k[4] == "count":
            cnt[k[2]] = min(cnt.get(k[2], 999), _n(*k))
    _need(set(sorted(cnt, key=cnt.get)[:3]) <= others,
          all(val("offset-joint", t, s + ", joint region", FIX, OFF) < Decimal("0.025") for t in TWO for s in ("eavail_q3", "eavail_w")))
    return "An offset allowed by our uncertainty could explain five of the ten low bins, but hardly the other five, including the three worst, or the joint regions that never contain the truth."


def c7() -> str:
    n = _n("regions-above", "both tunes", "the sixteen regions", "T", "regions above their limit at both tunes")
    a, b, c = (rec("regions-low", t, r, "T", "count") for t, r in (("AR23", "region R07"), ("G18", "region R11"), ("G18", "region R07")))
    ea, eb = (rd(val("regions-low", t, r, "T", "expected count")) for t, r in (("AR23", "region R07"), ("G18", "region R11")))
    _need(0 <= int(c[1]) - int(c[0]) <= 1)
    return (rf"{n} of the 16 show no sign of coverage that is too low. The other two contain the truth too rarely: one at low $p_T$ and $q_3$ and high $p_\parallel$, ${EA}$, and $W$, with {a[0]} of the 300 "
            rf"at the tune with SuSAv2, and one at high $p_T$, ${EA}$, and $q_3$ and low $p_\parallel$ and $W$, with {b[0]} at the tune with Valencia, where about {ea} and {eb} are expected. "
            "At the Valencia tune, the count of the first is also too low, but only just")


def c8() -> str:
    k = ("regions-low-bias", "both tunes", "the regions at or below their limit, at that tune", "T")
    a, b = (rd(val(*k, f"size of the bias over the tested uncertainty, {x}"), 1) for x in ("smallest", "largest"))
    r7, r11 = _n("regions-low-scaled", "AR23", "region R07", "S", "count"), _n("regions-low-scaled", "G18", "region R11", "S", "count")
    t7, t11 = _n("regions-low", "AR23", "region R07", "T", "count"), _n("regions-low", "G18", "region R11", "T", "count")
    return (f"In both, the unfolded cross section is too low on average, by ${a}$ to ${b}$ times the tested uncertainty. With the scaling, the first region's {t7} rises to {r7} and the second region's "
            f"{t11} to {r11}, still fewer than expected")


def c9() -> str:
    a, b = _j16("T", "count")
    e = {rd(x) for x in _j16("T", "expected count")}
    _need(len(e) == 1)
    return f"the joint region contains the truth in only {a} of the 300 at the tune with SuSAv2 and {b} at the one with Valencia, where about {e.pop()} are expected."


def c10() -> str:
    a, b = _j16("S", "count")
    return f"With the scaling, the reported counts rise to {a} and {b}, still far below"


def c11() -> str:
    x = [rd(val("lowest-of-all", t, WORST, T50, "bias, relative to the mean truth") * 100) for t in TWO]
    _need(all(Decimal("1.5") < val("bins", t, WORST, T50, "bias over the tested uncertainty") < Decimal("2.5") for t in TWO))
    return (rf"The lowest count is {_n('lowest-of-all', 'G18', WORST, T50, 'count')} of 300, at $0.2\leq {EA}<0.4~\mathrm{{GeV}}$ and $1.2\leq q_3<2~\mathrm{{GeV}}/c$, where the unfolded "
            rf"cross section is too high by ${x[0]}\%$ and ${x[1]}\%$ at the two tunes, about twice the tested uncertainty.")


def c12() -> str:
    a, b, c = (rd(val("sensitivity", "either tune", o, T50, "chance that a true coverage of 60% is called too low") * 100)
               for o in ("joint region of a spectrum in one observable", "one bin of a spectrum in one observable", "one bin of a two-dimensional spectrum"))
    return rf"we would notice with a probability of ${a}\%$ in a joint region of ${EA}$, $q_3$, or $W$, ${b}\%$ in one of their bins, and ${c}\%$ in a bin of a two-dimensional spectrum."


def c13() -> str:
    x = {rd(val("offset-share", t, "median of the 76 two-dimensional bins", "T", "share of the starting-shape term in the variance") * 100) for t in TWO}
    _need(len(x) == 1)
    return rf"The starting-shape term is about ${x.pop()}\%$ of the variance in the median bin of the two-dimensional spectra."


def c14() -> str:
    q = [{rd(val("offset-bins", t, ALL96, FIX, "bins at or below their limit if the uncertainty is right, " + x)) for t in TWO} for x in ("mean", "5% quantile", "95% quantile")]
    f = [_n("offset-bins", t, ALL96, T50, "bins at or below their limit, found") for t in TWO]
    _need(all(len(x) == 1 for x in q))
    m, lo, hi = (x.pop() for x in q)
    return rf"such an offset would on average put about {m} of the 96 bins below our limits at one tune ({lo} to {hi} in $90\%$ of cases), and we find {f[0]} and {f[1]}."


def c15() -> str:
    a, b, others = _offset()
    _need(LETTERS["g"] not in others)
    return (rf"It could explain five of the ten low bins of Table~\ref{{tab:hadronic-coverage139-bins}} (${rd(min(a) * 100)}\%$ to ${rd(max(a) * 100)}\%$), among them the one at "
            rf"$0.2\leq {EA}<0.4~\mathrm{{GeV}}$ and $W>3~\mathrm{{GeV}}$, but hardly the other five (at most ${up(max(b) * 100)}\%$).")


def c16() -> str:
    def o(i, t, x):
        return val(i, t, x, FIX, OFF) * 100
    q = [rd(o("offset-joint", t, "q3, joint region")) for t in TWO]
    r = [o("offset-regions", t, x) for t, x in (("AR23", "region R07"), ("G18", "region R07"), ("G18", "region R11"))]
    d = max(o("offset-joint", t, s + ", joint region") for t in TWO for s in ("eavail_q3", "eavail_w"))
    s = [rd(o("offset-joint", t, J16), 1) for t in TWO]
    return (rf"It could explain the joint region of $q_3$ (${q[0]}\%$ and ${q[1]}\%$) and the two single regions of Sec.~\ref{{sec:5d}} (${rd(min(r))}\%$ to ${rd(max(r))}\%$), but hardly the joint regions of the "
            rf"two-dimensional spectra (at most ${up(d, 2)}\%$) or of the sixteen regions (${s[0]}\%$ and ${s[1]}\%$).")


def c17() -> str:
    b = val("offset-largest-mean", "either tune", ALL96, "T, S or F, fixed offset", "bins whose chance with a fixed offset is at most 2.5% if the uncertainty is right, mean, upper bound")
    return f"since even with correct uncertainties, on average up to {up(b, 1)} of the 96 bins at each tune would have one."


def c18() -> str:
    g = {k[4]: _n(*k) for k in _record() if k[0] == "signs-number"}
    e, r = (rec(i, "G18", o, "T, other random signs", "count, on the other side of its limit") for i, o in (("signs-joint", "eavail, joint region"), ("signs-regions", "region R07")))
    _need(int(e[0]) <= int(e[1]), int(r[0]) > int(r[1]))
    return (f"moves {WORDS[g['tests on the other side of their limit']]} of {g['tests']} tests across their limit, both at the Valencia tune: the joint region of ${EA}$ becomes too low ({e[0]}, with a limit of {e[1]}), "
            rf"and the first region of Sec.~\ref{{sec:5d}} no longer is ({r[0]}, with a limit of {r[1]}).")


def c19() -> str:
    a, b = (rd(val("tune-over-data", "both tunes", ALL96, "all", f"cross section at the tune over that in the data, {x}"), 2) for x in ("smallest", "largest"))
    return f"the cross sections at the two tunes are ${a}$ to ${b}$ times those in the data"


def c20() -> str:
    def get(x, r, q):
        return [val("full", t, LETTERS[x] + ", smallest count", r, q) for t in TWO]
    for x, r, e in (("f", "S", 204), ("f", "F", 211), ("g", "T", 205), ("g", "S", 205), ("g", "F", 205)):
        _need(all(abs(v - e) < 1 for v in get(x, r, "expected count")))
    s, f, gt, gs, gf = (get(x, r, "count") for x, r in (("f", "S"), ("f", "F"), ("g", "T"), ("g", "S"), ("g", "F")))
    return (rf"The lowest counts in $({EA},q_3)$ are {s[0]} and {s[1]} with the scaling, where about 204 are expected, and {f[0]} and {f[1]} with the full uncertainty, where about 211 are. In $({EA},W)$, they are "
            f"{gt[0]} and {gt[1]} with the tested uncertainty, {gs[0]} and {gs[1]} with the scaling, and {gf[0]} and {gf[1]} with the full one, where about 205 are expected each time.")


def c21() -> str:
    z = [val(*k) for k in _record() if k[0] == "offset-size"]
    _need(len(z) == 3, min(z) > 2)
    return rf"To explain the three bins at ${EA}<0.4~\mathrm{{GeV}}$ and $1.2\leq q_3<2~\mathrm{{GeV}}/c$, a fixed offset would have to be more than twice our starting-shape uncertainty."


def c22() -> str:
    def g(r, q):
        return val("of-192", "both tunes", ALL192, r, q + " by the 2.5% standard" if q in ("low", "high") else q)
    low, mean = {rd(g(r, "low")) for r in "TSF"}, {rd(g(r, "low by the 2.5% standard, expected if every term varies")) for r in "TSF"}
    high = [int(g(r, "high")) for r in "TSF"]
    _need(len(low) == 1, len(mean) == 1, all(abs(g(f"{r}, fixed offset", "low by the 2.5% standard, expected with a fixed offset") - 50) < 1 for r in "TSF"),
          all(abs(g(f"{r}, fixed offset", "high by the 2.5% standard, expected with a fixed offset") - 84) < 1 for r in "TSF"))
    return (f"For each of the three uncertainties, {low.pop()} of 192 counts are low, all in the two-dimensional spectra, and {min(high)} to {max(high)} are high by the same standard. If every uncertainty were right "
            f"and every term varied, about {mean.pop()} would be low on average. With the starting-shape term fixed, it would be about 50 low and 84 high, with a wide spread.")


def c23() -> str:
    t, s, f = ([val("full", x, "q3, joint region", r, "chance of a count this low if every term varies") * 100 for x in TWO] for r in "TSF")
    _need(max(t) < Decimal("0.0001"))
    return (rf"is below $0.0001\%$ at both tunes with the tested uncertainty, ${rd(s[0], 1)}\%$ and ${rd(s[1], 3)}\%$ with the scaling, and ${rd(f[0])}\%$ and ${rd(f[1])}\%$ with the full one.")


def c24() -> str:
    def g(r, q):
        return _n("sums-low-high", "both tunes", "the 25 sums and shares at two tunes", r, f"{q} by the 2.5% standard")
    h = [g(r, "high") for r in "TSF"]
    _need(all(g(r, "low") == 0 for r in "TSF"))
    return f"For none of the three is one of these 50 counts low by the standard above, while {min(h)} to {max(h)} are high."


def c25() -> str:
    a, b = _j16("S", "count")
    e = {rd(x) for x in _j16("S", "expected count")}
    _need(len(e) == 1)
    return f"With the scaling, it contains the truth {a} and {b} times in 300, where about {e.pop()} are expected."


def c26() -> str:
    def f(i, q):
        return val("factors", "both tunes", f"scaling factor, ranks {i}", "S", q)
    k = ("1-4", "5-8", "9-16")
    u, m, e = ([rd(f(i, q), 2) for i in k] for q in ("in use", "measured again", "standard error"))
    _need(all(f(i, "measured again less in use, in standard errors") <= 3 for i in k))
    return (f"The scaling multiplies three groups of eigenvalues by ${u[0]}$, ${u[1]}$, and ${u[2]}$. Measured again in the pseudo-experiments of the reported version, these factors are "
            rf"${m[0]}\pm{e[0]}$, ${m[1]}\pm{e[1]}$, and ${m[2]}\pm{e[2]}$. By a rule fixed beforehand, a factor is too small if the new value exceeds it by more than three standard errors. None is")


SENTENCES = (
    (S4, c1, "Sec. 4.2: the expected count"), (S4, c2, "Sec. 4.2: single bins at or below their limits"), (S4, c3, "Sec. 4.2: the lowest count"),
    (S4, c4, "Sec. 4.2: the joint counts"), (S4, c5, "Sec. 4.2: bins low with the scaling and with the full uncertainty"), (S4, c6, "Sec. 4.2: what a fixed offset could explain"),
    (S4, c7, "Sec. 4.3: two regions and their counts"), (S4, c8, "Sec. 4.3: their offsets, and their counts with the scaling"), (S4, c9, "Sec. 4.3: the joint counts"),
    (S4, c10, "Sec. 4.3: the joint counts with the scaling"), (AP, c11, "App. A.4: the lowest count and its offset"), (AP, c12, "App. A.4: what the tests can miss"),
    (AP, c13, "App. A.4: the starting-shape term's share"), (AP, c14, "App. A.4: bins below the limits with a fixed offset"), (AP, c15, "App. A.4: the ten low bins and a fixed offset"),
    (AP, c16, "App. A.4: the joint regions and a fixed offset"), (AP, c17, "App. A.4: the bound on the mean of 96"), (AP, c18, "App. A.4: the other choice of signs"),
    (AP, c19, "App. A.4: the tunes' cross sections over the data's"), (AP, c20, "App. A.4: the lowest counts for three uncertainties"), (AP, c21, "App. A.4: the size of an offset"),
    (AP, c22, "App. A.4: low and high among 192"), (AP, c23, "App. A.4: the chances of q3's joint region"), (AP, c24, "App. A.4: low and high among the sums and shares"),
    (AP, c25, "App. A.4: the sixteen regions jointly, with the scaling"), (AP, c26, "App. A.4: the scaling factors measured again"))


def claims(sources: dict[str, str], text, only: str = "") -> list[tuple[str, bool, str]]:
    """The rows; `only` names one of them (the self-test needs one at a time)."""
    out = []
    if only in ("", "COV-T"):
        try:
            n, bad = tables(sources[AP])
        except (KeyError, ValueError, StopIteration, IndexError, TypeError) as e:
            n, bad = 0, [repr(e)[:160]]
        out.append(("COV-T App. A.4: every cell of the eight hadronic coverage tables (coverage139-record-20270103/hadronic)", n == NCELLS and not bad, f"{n} comparisons, {len(bad)} differ {bad[:2]}"))
    for i, (f, fn, what) in enumerate(SENTENCES, 1):
        if only not in ("", f"COV-{i}"):
            continue
        try:
            k, info = text(f, sources).count(fn()), ""
        except (KeyError, ValueError, IndexError) as e:
            k, info = -1, " " + repr(e)[:160]
        out.append((f"COV-{i} {what} (coverage139-record-20270103/hadronic)", k == 1, f"the sentence with the record's numbers found {k} time(s){info}"))
    return out


TABLES = {"hadronic-coverage139-joint": 2, "hadronic-coverage139-bins": 2, "hadronic-coverage139-single": 3, "hadronic-coverage139-full": 2, "hadronic-coverage139-full-bins": 2,
          "sixteen-coverage139": 1, "sixteen-coverage139-scaled": 1, "sums-coverage139": 1}  # table: a column with the tested counts


def self_test(base: dict[str, str], text) -> tuple[int, bool]:
    """Every number of every sentence moved by one, every table with one cell moved and with one row gone, and a value of the record under every sentence and
    table moved: each must fail its row."""
    caught, ok = 0, True

    def judge(desc: str, src: dict[str, str], row: str) -> None:
        nonlocal caught, ok
        if all(g for _, g, _ in claims(src, text, row)):
            ok = False
            print(f"  NOT CAUGHT  {row}: {desc}")
        else:
            caught += 1

    USED.clear()
    if not all(g for _, g, _ in claims(base, text)):
        print("  BASE FAILS  COV")
        return 0, False
    for i, (f, fn, _) in enumerate(SENTENCES, 1):
        s, t = fn(), text(f, base)
        for m in re.finditer(r"(?<![\w.:-])\d+(?:\.\d+)?(?![\w:-])", s):
            moved = s[:m.start()] + m[0][:-1] + str((int(m[0][-1]) + 1) % 10) + s[m.end():]
            judge(f"{m[0]} moved in the text", {**base, f: t.replace(s, moved)}, f"COV-{i}")
    a = base[AP]
    for lab, col in TABLES.items():
        i = a.index("\\midrule", a.index("\\label{tab:" + lab + "}"))
        j = a.index("\\bottomrule", i)
        starts = [m.start() for m in re.finditer(r"(?m)^[^\n%]*&[^\n]*", a[i:j]) if "multicolumn" not in m[0] and re.search(r"\d", m[0].split("&")[col])]
        for q in (starts[0], starts[len(starts) // 2], starts[-1]):
            e = a.index("\n", i + q)
            cells = a[i + q:e].split("&")
            m = re.search(r"\d+", cells[col])
            cells[col] = cells[col][:m.start()] + str(int(m[0]) + 1) + cells[col][m.end():]
            judge(f"table {lab}, {m[0]} moved", {**base, AP: a[:i + q] + "&".join(cells) + a[e:]}, "COV-T")
            judge(f"table {lab}, the row with {m[0]} gone", {**base, AP: a[:i + q] + a[e:]}, "COV-T")
    for row in ["COV-T"] + [f"COV-{i}" for i in range(1, len(SENTENCES) + 1)]:
        USED.clear()
        claims(base, text, row)
        keys = [k for k in sorted(USED) if re.fullmatch(r"-?\d+(\.\d+)?(e-?\d+)?", _record()[k][0], re.I)]
        hit = 0
        for k in keys[::max(1, len(keys) // 12)]:
            v, lim = _record()[k]
            x = Decimal(v)
            whole = x == x.to_integral_value() and "." not in v
            try:
                for y in (x + 30, x - 30) if whole else (x * 3 + Decimal("0.3"), x / 3 - Decimal("0.3"), x + 30):  # a limit can only be broken on one side
                    OVERRIDE[k] = (str(y), lim)
                    if not all(g for _, g, _ in claims(base, text, row)):
                        hit += 1
                        break
                else:
                    if row != "COV-6":  # prints no number of the record: it rests on limits that one value alone need not break
                        print(f"  NOT CAUGHT  {row}: the record's {k} moved")
                        ok = False
            finally:
                OVERRIDE.pop(k, None)
        caught += hit
        if not hit:
            ok = False
            print(f"  NOT CAUGHT  {row}: no value of the record moves it")
    print(f"  caught      COV: {caught} planted changes")
    return caught, ok
