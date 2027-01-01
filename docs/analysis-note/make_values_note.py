#!/usr/bin/env python3
"""The values of version 2 (139.57 MeV) that the note prints: values_note.tex, read by main_note.tex after values_fived16.tex.

    python3 make_values_note.py               write values_note.tex
    python3 make_values_note.py --check       it is a fresh generation, and every value the note prints is accounted for
    python3 make_values_note.py --self-test   made-up files only

values_fived16.tex keeps the values of the 135 MeV version, which the records documents print. This file holds every value of the note that
depends on the measurement, under the same names, so in the note it replaces them. A name that the note prints must be here, or in KEPT with
the reason why the older value still holds; otherwise --check fails. So the two versions cannot be mixed by omission. That covers all three ways in
which the note prints a value: \\fvval{name}, \\lrval{name}, and the commands that the other values files define.

The numbers come from committed files, pinned below by sha256, and from the readouts that make_values_projection.py pins."""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
import tempfile
from pathlib import Path

NOTE = Path(__file__).resolve().parent
ROOT = NOTE.parents[1]
if str(NOTE) not in sys.path:
    sys.path.insert(0, str(NOTE))
import make_values_projection as mvp  # noqa: E402

OUT = NOTE / "values_note.tex"
V2 = "docs/orchestration/state/v2-5d-own-weights-20261227/"
MUON = "docs/orchestration/state/v2-20261130/muon-only-20261231/"
PINS = {
    "dp": (V2 + "fd/with-vf/data-product/fd_data_product_vf.json", "a72401959aec3d5e81586671235e4acb650c6cc29ab48d624895a2cadd4b690e"),
    "g": (V2 + "fd/with-vf/readout/vf-with-E/fd_g_readout.json", "1a112f8ce61816ad95de113c9d62fe2afcceb41a5fa5723396db978b8c69f6e6"),
    # the same readout with NuWro run directly on hydrocarbon (Joseph, 2026-12-23); only NuWro is taken from it
    "gnuwro": (V2 + "fd/nuwro-ch-20261223/fd_g_readout.json", "1fe1594e796e73a64367b05ef59d519eb961b22cb8434a51c0f1d7c8d768aec1"),
    "s1": (V2 + "s1/readout/s1_assembly.json", "d47169f53193bf06afa9432cf8b2841e38efb0bbc0971bded8b1985760ab1870"),
    # the 135 MeV data product: only to see that the sixteen cells and their boxes are the same
    "dp135": ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-vf/data-product/fd_data_product_vf.json",
              "1a37b0820017f9e515f6e46dbf4009d0a76ef8f542975654d0c61e0a015d84e8"),
    # the sixteen cells with the prior and with the q3 tilt as the truth, at 139.57 MeV (GRADE-PRIOR-TILT)
    "tilt": ("docs/orchestration/state/v2-20261130/model-bias-cover-20261224/new-covariance-20261228/tilt.json.txt",
             "b77c12af943c2eacca29f9c7bf260b0a821d856410a3a21571a7ecb2452aeaf9"),
    # the four muon results compared two at a time (Table tab:muon-pairs)
    "pairs": (MUON + "pairs-new.json.txt", "505a80f5416f797f4d47074c982a082aa22c2e8f8b2eaf49edc1c0891f1a98a7"),
    # muon-only OmniFold at 139.57 MeV: its uncertainty by source, its two covariances, and its distance from Ref. [7]
    "muon": (MUON + "numbers.json.txt", "00f292fddfe6c346fb62f98383ce913428753c96454ec140a978ba73f31961c7"),
}
CELLS = [f"R{k:02d}" for k in range(16)]
TOTAL = mvp.REPORTED[0]
# names the note may still print from the older values files, and why: \fvval names as they are, the others as the note writes them
KEPT = {
    r"box-R\d\d-(pt|pz|eavail|q3|W)": "the cells' boundaries: the same in both versions (compared below)",
    r"h2-(edges-(W|eavail|q3)|mid-(pt|pz|eavail|q3|W)|nboxes|nmerge|nsupported|lowstab-(cells|max|min)|stab-rest-(max|min))":
        "how the cells were made, on the 135 MeV simulation: the cells did not change",
    r"cmodel-gibuu-enu|f1-tune-(ar23|g18)": "names and range of generator samples",
    r"c2c1-(der|dibu)": "the separate 2D result and the binned unfolding: neither uses E_avail",
    r"t2a-(bias|spread)-ndf-(ar23|g18)": "the joint test of the separate 2D result (App. A.5): it does not use E_avail",
    r"rp-pb-(reco|unf|unf-se)": "the run periods in the muon variables: these do not use E_avail",
    r"ll5d-(njoint-(max|min)|ntoys)|prr-rho-e-(gibuu|q3)|trig-[pz]": "tests on the 135 MeV version, which the text names, and their criteria",
    r"\\lrval\{(cov2d-ntoys|ibumse-(mse|sd)-pct|q-ncells)\}": "the separate 2D result, its tests and its bins: these do not use E_avail",
    r"\\jt(Alpha|Ncells|NcellsGiBUU|Ntests)": "the coarse-grid generator tests, on the 135 MeV version, which the text names",
    r"\\sigTwoDpaper|\\uqPaper(Integral)?|\\tuneVoneTot": "the published measurement and its prediction",
}
READERS = {"fvval", "lrval", "fpeval"}                                   # these print a value by its name, or compute with one


def load(root: Path, pins: dict) -> dict:
    d = {}
    for name, (path, sha) in pins.items():
        raw = (Path(root) / path).read_bytes()
        got = hashlib.sha256(raw).hexdigest()
        assert got.startswith(sha), f"{path} has sha256 {got}, pinned {sha}"
        d[name] = json.loads(raw)
    assert all(d[k]["inputs_sha256"]["s1_json"] == pins["s1"][1] for k in ("g", "gnuwro")), "a Stage G readout was made with another assembly"
    old, new = ({p["name"]: p for p in d[k]["predictions"]} for k in ("g", "gnuwro"))
    assert set(old) == set(new) and all(old[n]["g"] == new[n]["g"] for n in ("genie_cv", "genie_mec", "mnvtune_v1")), "the two Stage G readouts differ beyond NuWro"
    d["g"] = {**d["g"], "predictions": [new[n] if n == "nuwro" else p for n, p in old.items()]}
    return d


def cells(dp: dict, old: dict) -> dict:
    """The sixteen integrals, their reported uncertainties with the median, and each muon quadrant's sum, formatted as in make_values_fived16.py."""
    assert [c["cell"] for c in dp["cells"]] == CELLS, "the cells are not R00 to R15"
    assert [(c["cell"], c["box"]) for c in dp["cells"]] == [(c["cell"], c["box"]) for c in old["cells"]] and dp["h2"] == old["h2"], "the cells changed"
    f, C, rel = dp["f"], dp["matrices"][TOTAL], dp["relative_sigma"][TOTAL]
    assert len(f) == len(C) == len(rel) == 16 and min(f) > 0, "not sixteen filled cells"
    assert all(abs(math.sqrt(C[i][i]) / f[i] / rel[i] - 1) < 1e-10 for i in range(16)), "the uncertainties are not the matrix's"
    v = {"f-unit": r"10^{-40}"}
    for c, x, r in zip(CELLS, f, rel):
        v[f"f-{c}"], v[f"sig-reported-{c}"] = f"{x / 1e-40:#.3g}".rstrip("."), f"{100 * r:.2f}"
    mid = sorted(rel)[7:9]
    v["sigmed-reported"] = f"{50 * sum(mid):.2f}"
    for q, k in zip(("QA", "QB", "QC", "QD"), range(0, 16, 4)):
        v[f"cr-{q}-s16"] = f"{sum(f[k:k + 4]) / 1e-39:.4f}"
    return v


def closure(d: dict) -> dict:
    """Sec. 4.1 and App. A.5: the tilt's largest bias, in percent and in reported uncertainties.
    The sentences also say that the tilt is flagged with the uninflated covariance only, and that its largest bias is in R15."""
    t = {x["name"]: x for x in d["truths"]}
    z = {(n, g["matrix"]): g for n in t for g in t[n]["grades"] if g["left_out"] is None}
    assert set(z) == {(n, m) for n in ("nominal", "tilt") for m in ("with", "without")}, "not the two truths under the two covariances"
    assert all([c["name"] for c in x["cells"]] == CELLS for x in t.values()) and all(len(g["z"]) == 16 for g in z.values()), "not the sixteen cells"
    top = max(range(16), key=lambda i: abs(t["tilt"]["cells"][i]["mean"]))
    assert CELLS[top] == "R15" and all(max(range(16), key=lambda i: abs(z["tilt", m]["z"][i])) == top for m in ("with", "without")), "the tilt's largest bias is not R15's"
    assert (z["tilt", "without"]["verdict"], z["tilt", "with"]["verdict"]) == ("exceeds", "within"), "the tilt is not flagged with the uninflated covariance only"
    return {"tilt139-max-pct": f"{100 * abs(t['tilt']['cells'][top]['mean']):.1f}", "tilt139-max-z": f"{abs(z['tilt', 'with']['z'][top]):.1f}"}


def pairs(d: dict) -> dict:
    """Table tab:muon-pairs, with the scaling: the median and integral differences in percent, and the bins beyond once and twice our uncertainty."""
    assert d["schema"] == "muon-pairs/1" and len(d["with the scaling"]) == 6, "not the six pairs"
    v = {}
    for name, x in d["with the scaling"].items():
        v[f"pair-{name}-med"], v[f"pair-{name}-int"] = f"{x['median_pct']:.1f}", f"{abs(x['integral_pct']):.1f}"
        v[f"pair-{name}-n1"], v[f"pair-{name}-n2"] = map(str, x["beyond_ours"])
    return v


def muon(d: dict) -> dict:
    """Sec. 5.1 and App. A.5: the values mo-* of muon-only OmniFold, as its record prints them. Those of the table by source are rounded here again."""
    assert d["schema"].startswith("muon-only") and len(d["budget"]) == 11, "not the record of the muon-only result"
    v = d["macros"]
    assert all(re.fullmatch(r"mo-[a-z0-9-]+", k) and re.fullmatch(r"[0-9]+\.[0-9]+", x) for k, x in v.items()), "not only numbers under the names mo-*"
    again = {f"mo-med-{k}": f"{x['median_percent']:.2f}" for k, x in d["budget"].items()}
    again.update({f"mo-tr-{k}": f"{x['square_root_trace_1e-39']:.3f}" for k, x in d["budget"].items()})
    again["mo-dist-pub"] = f"{d['comparisons']['to_minerva']['new']['distance_per_bin']:.2f}"
    assert len(again) == 23 and all(v.get(k) == x for k, x in again.items()), "a printed value is not the record's"
    return dict(v)


def note_values(root: Path = ROOT, pins: dict | None = None, projection: dict | None = None) -> dict:
    d = load(root, PINS if pins is None else pins)
    v = cells(d["dp"], d["dp135"])
    more = mvp.from_committed(root, d["dp"], d["g"], d["s1"], v, projection)
    assert more, "no projected readout is pinned"
    return {**v, **more, **closure(d["tilt"]), **pairs(d["pairs"]), **muon(d["muon"])}


def render(v: dict) -> str:
    return "\n".join(["% Generated by make_values_note.py from the committed readouts it pins by sha256. Do not edit.",
                      "% absence-ok: a passage below that says something was not tested is tier3-design's wording for this analysis's own tests",
                      "% Version 2 (139.57 MeV), PRELIMINARY until the release. Read after values_fived16.tex, whose values of the same names it replaces.",
                      r"\makeatletter", *(rf"\@namedef{{fv@{k}}}{{{v[k]}}}" for k in sorted(v)), r"\makeatother"]) + "\n"


def printed(root_file: Path) -> dict:
    """Every value that ``root_file`` and the files it reads print, comments left out: {name: files}. An \\fvval name stands as it is, the others as
    \\lrval{name} and \\command. The commands are those that the values files define; from those files only the names are taken."""
    text, values, todo, seen = {}, [], [root_file], set()
    while todo:
        p = todo.pop()
        if p in seen or not p.exists():
            continue
        seen.add(p)
        if p.name.startswith("values"):
            values.append(p)
            continue
        text[p.name] = s = re.sub(r"(?<!\\)%.*", "", p.read_text(encoding="utf-8"))
        todo += [p.parent / (x if x.endswith(".tex") else x + ".tex") for x in re.findall(r"\\(?:input|include|subfile)\{([^}]+)\}", s)]
    commands = {c for p in values for c in re.findall(r"\\(?:(?:re)?newcommand|providecommand|def|gdef|edef|xdef|let)\s*\*?\s*\{?\s*\\([A-Za-z@]+)", p.read_text(encoding="utf-8"))} - READERS
    found = {}
    for name, s in text.items():
        for k in (*re.findall(r"\\fvval\{([^}]+)\}", s), *(rf"\lrval{{{x}}}" for x in re.findall(r"\\lrval\{([^}]+)\}", s)),
                  *("\\" + c for c in re.findall(r"\\([A-Za-z@]+)", s) if c in commands)):
            found.setdefault(k, set()).add(name)
    return found


def unaccounted(names, v: dict) -> list[str]:
    return sorted(k for k in names if k not in v and not any(re.fullmatch(r, k) for r in KEPT))


def order_problem(main: str) -> str | None:
    """main_note.tex must read values_note.tex once, and after every other values file."""
    got = re.findall(r"\\input\{(values\w*)\}", re.sub(r"(?<!\\)%.*", "", main))
    return None if got.count("values_note") == 1 and got[-1] == "values_note" else f"main_note.tex reads {got}: values_note must be last, once"


def self_test() -> int:
    ok = True

    def say(good: bool, what: str) -> None:
        nonlocal ok
        ok = ok and good
        print(f"  {'ok  ' if good else 'FAIL'} {what}")

    def refused(what: str, run) -> None:
        try:
            run()
            say(False, f"{what} was accepted")
        except AssertionError as exc:
            say(True, f"{what} is refused: {str(exc)[:90]}")

    def made_up_closure() -> dict:
        def one(name: str, mean: list, grades: list) -> dict:
            return {"name": name, "cells": [{"name": c, "mean": m} for c, m in zip(CELLS, mean)], "grades": [{"matrix": m, "left_out": None, "z": z, "verdict": w} for m, z, w in grades]}
        return {"truths": [one("nominal", [0.0002] * 16, [("without", [0.002] * 16, "within"), ("with", [0.001] * 15 + [-0.011], "within")]),
                           one("tilt", [0.01] * 15 + [-0.1234], [("without", [0.3] * 15 + [-1.7], "exceeds"), ("with", [0.2] * 15 + [-1.26], "within")])]}

    def made_up() -> tuple[dict, dict, dict]:
        dp, g, s1, _ = mvp.made_up_cells()
        return {**dp, "h2": {"boxes": 1}}, g, s1

    dp, _, _ = made_up()
    v = cells(dp, dp)
    say(v["f-R00"] == "2.00" and v["f-R02"] == "0.300" and v["f-R14"] == "8.00", "three significant figures")
    say(v["sig-reported-R07"] == "5.00" and v["sigmed-reported"] == "5.00", "uncertainties in percent, and their median")
    say(v["cr-QA-s16"] == "0.4500" and v["cr-QD-s16"] == "1.1000", "each quadrant's sum")
    wide = made_up()[0]
    for i, r in enumerate((0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.10, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2)):
        wide["relative_sigma"][TOTAL][i], wide["matrices"][TOTAL][i][i] = r, (r * wide["f"][i]) ** 2
    say(cells(wide, wide)["sigmed-reported"] == "9.00", "the median is the mean of the two middle cells")
    for what, plant in (("another cell boundary", lambda x: x["cells"][3]["box"].update(pt="other")), ("another box list", lambda x: x["h2"].update(boxes=2)),
                        ("cells in another order", lambda x: x["cells"].reverse()), ("an uncertainty that is not the matrix's", lambda x: x["relative_sigma"][TOTAL].__setitem__(4, 0.06))):
        bad = json.loads(json.dumps(dp))
        plant(bad)
        refused(what, lambda: cells(bad, dp))

    say(closure(made_up_closure()) == {"tilt139-max-pct": "12.3", "tilt139-max-z": "1.3"}, "the closure values: rounded")
    for what, plant in (("a larger bias in another cell", lambda x: x["truths"][1]["cells"][3].update(mean=0.2)), ("a larger z in another cell", lambda x: x["truths"][1]["grades"][1]["z"].__setitem__(4, 2.0)),
                        ("a tilt also flagged with the reported covariance", lambda x: x["truths"][1]["grades"][1].update(verdict="exceeds")),
                        ("a tilt that is not flagged", lambda x: x["truths"][1]["grades"][0].update(verdict="within")), ("a missing covariance", lambda x: x["truths"][0]["grades"].pop())):
        bad = made_up_closure()
        plant(bad)
        refused(what, lambda: closure(bad))

    six = {"schema": "muon-pairs/1", "with the scaling": {k: {"median_pct": 1.26, "integral_pct": -0.14, "beyond_ours": [11, 2]} for k in ("a-b", "a-c", "a-d", "b-c", "b-d", "c-d")}}
    say([pairs(six)[f"pair-a-b-{k}"] for k in ("med", "int", "n1", "n2")] == ["1.3", "0.1", "11", "2"], "a pair: rounded, the integral difference without its sign")
    refused("five pairs", lambda: pairs({**six, "with the scaling": dict(list(six["with the scaling"].items())[1:])}))

    def made_up_muon() -> dict:
        by = {k: {"median_percent": 1.234 + i, "square_root_trace_1e-39": 0.5678 + i} for i, k in enumerate("abcdefghijk")}
        return {"schema": "muon-only-made-up/1", "budget": by, "comparisons": {"to_minerva": {"new": {"distance_per_bin": 2.126}}},
                "macros": {**{f"mo-med-{k}": f"{x['median_percent']:.2f}" for k, x in by.items()}, **{f"mo-tr-{k}": f"{x['square_root_trace_1e-39']:.3f}" for k, x in by.items()},
                           "mo-dist-pub": "2.13"}}

    say(muon(made_up_muon())["mo-med-b"] == "2.23" and len(muon(made_up_muon())) == 23, "the muon-only values: as the record prints them")
    for what, plant in (("another median than the record's", lambda x: x["macros"].update({"mo-med-c": "3.24"})), ("another distance", lambda x: x["macros"].update({"mo-dist-pub": "2.12"})),
                        ("a source left out", lambda x: x["budget"].pop("k")), ("another name among the values", lambda x: x["macros"].update({"pair-a": "1.0"}))):
        bad = made_up_muon()
        plant(bad)
        refused(what, lambda: muon(bad))

    with tempfile.TemporaryDirectory() as folder:
        def put(name: str, doc: dict) -> tuple[str, str]:
            raw = json.dumps(doc).encode()
            (Path(folder) / name).write_bytes(raw)
            return name, hashlib.sha256(raw).hexdigest()
        dp, g, s1 = made_up()
        pins = {"dp": put("dp.json", dp), "s1": put("s1.json", s1), "dp135": put("old.json", dp), "tilt": put("tilt.json", made_up_closure()), "pairs": put("pairs.json", six), "muon": put("muon.json", made_up_muon())}
        g["inputs_sha256"] = {"s1_json": pins["s1"][1]}
        carbon = json.loads(json.dumps(g))                                # NuWro is a carbon prediction there, and lies above the data
        carbon["predictions"][3].update(label="NuWro 21.09; C12 target; no correction to CH applied; analysis definitions", g=[1.5 * x for x in dp["f"]])
        pins["g"], pins["gnuwro"] = put("g.json", carbon), put("gnuwro.json", g)
        proj, agr, comp = mvp.made_up()
        p = {"projection": put("projection.json", proj)}
        p["controls"] = put("controls.json", {"schema": "v2-projection-controls/1", "status": "PRELIMINARY", "pass": True, "failed": [],
                                              "outputs_sha256": {"projection.json": p["projection"][1]}})
        agr["controls_sha256"] = comp["controls_sha256"] = p["controls"][1]
        figs = mvp.made_up_figures(proj)
        figs["inputs_sha256"]["projection/controls.json"] = p["controls"][1]
        p.update(agreement=put("agreement.json", agr), comparison=put("comparison.json", comp), figures=put("figures.json", figs))
        got = note_values(Path(folder), pins, p)
        say(got["f-R00"] == "2.00" and any(k.startswith("vp-PASSAGE-r16") for k in got) and len(got) > 100, f"from files: {len(got)} values, the cells' and the projection's")
        refused("a file changed after it was pinned", lambda: note_values(Path(folder), {**pins, "dp": (pins["dp"][0], "0" * 64)}, p))
        refused("no projected readout", lambda: note_values(Path(folder), pins, {}))
        other = put("g2.json", {**g, "inputs_sha256": {"s1_json": "0" * 64}})
        say("All four" in got["vp-PASSAGE-r16-below-conclusions"], "NuWro is the hydrocarbon readout's")
        refused("NuWro on carbon in both readouts", lambda: note_values(Path(folder), {**pins, "gnuwro": pins["g"]}, p))
        moved = json.loads(json.dumps(g))
        moved["predictions"][0]["g"][3] *= 1.01
        moved = put("moved.json", moved)
        refused("a hydrocarbon readout with another GENIE prediction", lambda: note_values(Path(folder), {**pins, "gnuwro": moved}, p))
        refused("a Stage G readout of another assembly", lambda: note_values(Path(folder), {**pins, "g": other}, p))
        text = render(got)
        say(text.count("\\@namedef{fv@") == len(got) and "PRELIMINARY" in text, "one line for each value, labeled PRELIMINARY")

        (Path(folder) / "main.tex").write_text("\\input{values_x}\\fvval{a-1} % \\fvval{no}\n\\input{part}\n")
        (Path(folder) / "part.tex").write_text("5\\% \\fvval{b-2}\n")
        (Path(folder) / "values_x.tex").write_text("\\fvval{never}\n")
        say(printed(Path(folder) / "main.tex") == {"a-1": {"main.tex"}, "b-2": {"part.tex"}}, "the names a document prints: its parts too, no comments, no values file")
        def prints(body: str, defines: str = "") -> list[str]:
            (Path(folder) / "values_x.tex").write_text(defines)
            (Path(folder) / "main.tex").write_text("\\input{values_x}\n" + body)
            return unaccounted(printed(Path(folder) / "main.tex"), {})
        say(prints("\\lrval{q-ncells} and \\lrval{q-new}") == ["\\lrval{q-new}"], "an \\lrval name without a reason is reported, one with a reason is not")
        say(prints("\\fpeval{100*\\lrval{ibumse-sd-pct}+\\lrval{ibumse-new}}") == ["\\lrval{ibumse-new}"], "also inside a computation")
        for how in ("\\newcommand{\\sigNew}{1}", "\\newcommand*\\sigNew{1}", "\\providecommand{\\sigNew}{1}", "\\def\\sigNew{1}"):
            say(prints("\\tuneVoneTot{} \\sigNew{} \\alpha", "\\newcommand{\\tuneVoneTot}{1}\n" + how) == ["\\sigNew"], f"a new command is reported, one with a reason is not: {how}")
        say(prints("\\sigNewer", "\\newcommand{\\sigNew}{1}") == [] and prints("% \\sigNew \\lrval{x}", "\\newcommand{\\sigNew}{1}") == [], "a longer command name and a comment are not taken for it")
    say(unaccounted(["f-R00", "vf-phi-1", "box-R03-W", "h2-new"], {"f-R00": "1"}) == ["h2-new", "vf-phi-1"], "a name neither made here nor kept is reported")
    say(order_problem("\\input{values}\n\\input{values_note}\n") is None, "values_note last")
    say(all(order_problem(x) for x in ("\\input{values_note}\\input{values_fived16}", "\\input{values}", "\\input{values}%\\input{values_note}")), "values_note early, missing or commented out")
    print(f"VALUES-NOTE SELF-TEST :: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    if not (ROOT / "docs/orchestration").is_dir():
        print("VALUES-NOTE :: SKIP (no docs/orchestration: the standalone note repository; the canonical build enforces it)")
        return 0
    if argv == ["--self-test"]:
        return self_test()
    if argv not in ([], ["--check"]):
        print(__doc__)
        return 2
    v = note_values()
    text = render(v)
    if not argv:
        OUT.write_text(text, encoding="utf-8")
        print(f"wrote {OUT.name}: {len(v)} values")
        return 0
    names = printed(NOTE / "main_note.tex")
    bad = [f"printed, but neither made here nor kept: {k} ({', '.join(sorted(names[k]))})" for k in unaccounted(names, v)]
    bad += [x for x in [order_problem((NOTE / "main_note.tex").read_text(encoding="utf-8"))] if x]
    bad += [f"nothing the note prints is kept by {r}" for r in KEPT if not any(re.fullmatch(r, k) for k in names)]
    if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
        bad.append(f"{OUT.name} is not a fresh generation")
    if bad:
        sys.exit("VALUES-NOTE :: FAIL\n  " + "\n  ".join(bad))
    print(f"VALUES-NOTE :: PASS ({len(v)} values, {sum(k in v for k in names)} of the {len(names)} names the note prints from version 2, the others kept with a reason)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
