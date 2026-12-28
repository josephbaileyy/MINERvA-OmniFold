#!/usr/bin/env python3
"""The one read of the test without W: sections 3 and 4 of the note (``wf_design.NOTE_SHA256``). It unfolds nothing.

    wf_read.py --run-dir RUN --uncertainty FILE --loop-read RESULT.json --out DIR

RUN is this test's fetched folder; the reader opens no folder of the loop tests. ``--loop-read`` is ``result.json`` of their one
read: this read comes after it, because it shows today's errors at the same truths, and the six reference runs must be the
files that read has listed.
It refuses unless the job has finished, both reading programs are the ones the manifest named before the first product, and every
file is the one the job listed. It repeats all controls: with a failed control or a lost run there is "no result", and no number
is shown. DIR gets ``result.json`` (every number) and ``result.txt``; a second read into the same DIR is refused.
MEASURES: the note's three outcomes. CANNOT AUTHORIZE: a change of the method or of the note's text.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import wf_design as W  # noqa: E402
import wf_probe as WP  # noqa: E402
import wf_rules as WR  # noqa: E402
import lp_rules as R  # noqa: E402
import lt_read as LT  # noqa: E402  (the uncertainties and the spectra's projection, as the larger-tree test reads them)

Refused, Task = WP.Refused, W.Task
SCHEMA, LOOP_SCHEMA = "w-first-fit-read/1", "loop-tests-read/1"
SPECTRA = ("E_avail,W", "E_avail,q3")
NAMES = {"q3": "tilt", "gibuu": "GiBUU", "nuwro": "NuWro"}
LIMITS = """What this can't show:
- Whether W is useless in the other two fits. They use true W, and this test leaves that in.
- That measured W carries no information. The test asks whether today's small trees make use of having it ready-made.
- Anything about noise, real data, larger trees or networks."""


# ------------------------------------------------------------------------------------------- the files
def listed(run: Path) -> dict[str, str]:
    """The job's list, complete and without anything else: path in the folder -> sha256."""
    if WP.read_json(run / "manifest.json").get("readers") != {n: WP.sha256_path(HERE / n) for n in WP.READERS}:
        raise Refused("the reading programs are not the ones in the manifest: ask the director")
    log = run / WP.LOG
    if not (log / "DONE").exists():
        raise Refused("the job has not finished: without all sixteen runs there is no result")
    if WP.read_json(log / "DONE").get("note_sha256") != W.NOTE_SHA256:
        raise Refused("the job's receipt names another note")
    want = {str(f.relative_to(run)) for f in (*(WP.product_path(run / "runs", t) for t in W.tasks()),
                                              *(WP.ref_path(run, t) for t in W.references()))}
    out = {}
    for ln in (log / "SHA256SUMS").read_text().splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (\S+)", ln)
        if not m or m[2] not in want or m[2] in out:
            raise Refused("the job's list has a line that is not one of its files")
        out[m[2]] = m[1]
    if set(out) != want:
        raise Refused(f"the job's list misses {len(want - set(out))} files")
    return out


def check_loop_read(path: Path, run: Path, sums: dict) -> str:
    """The loop tests' read is done, and today's six runs are the same files there and here. -> that file's sha256"""
    raw = path.read_bytes()
    doc = json.loads(raw)
    if doc.get("schema") != LOOP_SCHEMA or doc.get("declaration_sha256") != W.D.DECLARATION_SHA256:
        raise Refused(f"{path} is not the result of the loop tests' read")
    for t in W.references():
        here = sums[str(WP.ref_path(run, t).relative_to(run))]
        if doc.get("product_sha256", {}).get(str(WP.product_path(Path("runs"), t))) != here:
            raise Refused(f"{t.tid} is not the file that the loop tests' read has listed")
    return hashlib.sha256(raw).hexdigest()


def load(run: Path, f: Path, sums: dict) -> dict:
    raw = f.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sums[str(f.relative_to(run))]:
        raise Refused(f"{f.name} is not the file the job listed")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return {k: z[k] for k in ("xsec_flat", "xtrue_flat")}


# ------------------------------------------------------------------------------------------- the numbers
def numbers(run: Path, sums: dict, cells: dict, spectra: dict) -> dict:
    M16 = WP.T._cell_matrix()

    def sets(flat) -> dict:
        h = LT.project(flat)
        return {"cells": M16 @ flat, **{s: h[s][np.array(spectra[s]["cells"])] for s in SPECTRA}}

    def of(kind, truth, seed) -> dict:
        return sets(load(run, WP.product_path(run / "runs", Task(kind, truth, seed)), sums)["xsec_flat"])

    shift, rounding, errors = {}, {}, {}
    for k in W.SPLITS:
        shift[k], rounding[k], errors[k] = {}, {}, {}
        for t in W.TRUTHS:
            sigma = {"cells": LT.sigma_of(cells, t), **{s: np.array(spectra[s]["rel_sigma"], float) for s in SPECTRA}}
            base = load(run, WP.ref_path(run, Task("today", t, k)), sums)
            today, new = sets(base["xsec_flat"]), of("wless", t, k)
            shift[k][t] = WR.shifts(new, today, sigma)
            errors[k][t] = R.errors(new, today, sets(base["xtrue_flat"]), sigma)
            rounding[k][t] = {c["jitter"]: WR.shifts(of(kind, t, k), today, sigma)
                              for kind, c in W.CHANGES.items() if c["jitter"] and Task(kind, t, k) in W.tasks()}
    out = WR.judge(shift, rounding, errors)
    if out["outcome"] is None:
        return out
    return {**out, "means": WR.MEANS[out["outcome"]], "printed": printed(shift, rounding, errors)}


def _largest(rows: list) -> dict | None:
    """``rows``: (where, z). The bin with the largest shift, with its sign."""
    rows = [(w, z) for w, z in rows if z is not None]
    if not rows:
        return None
    w, z = max(rows, key=lambda x: np.max(np.abs(x[1])))
    i = int(np.argmax(np.abs(z)))
    return {**w, "bin": i, "shift": float(z[i])}


def printed(shift: dict, rounding: dict, errors: dict) -> dict:
    """Without a rule: each truth, split and set by itself."""
    each, between = {}, {}
    for k in W.SPLITS:
        for t in W.TRUTHS:
            e, row = errors[k][t], {}
            whole = all(e[s]["new"] is not None for s in WR.SETS)
            q = R.gain({k: {t: e}}, [t])["sets"] if whole else dict.fromkeys(WR.SETS)
            for s in WR.SETS:
                z = shift[k][t][s]["z"]
                row[s] = {"S": None if z is None else R.rms(z), "S_round": {j: R.rms(x[s]["z"]) for j, x in rounding[k][t].items()}, "Q": q[s],
                          "error_without_W": e[s]["new"], "error_today": e[s]["ref"], "bins_without_value": shift[k][t][s]["bad_new"]}
            each[f"{t}, {k}"] = row
    one, two = W.SPLITS
    for t in W.TRUTHS:
        between[t] = {s: {n: None if None in (a := [errors[k][t][s][key] for k in (one, two)]) else a[0] - a[1]
                          for n, key in (("without W", "new"), ("today", "ref"))} for s in WR.SETS}
    at = [(k, t) for k in W.SPLITS for t in W.TRUTHS]
    return {"each": each, "error at the first split minus the second": between,
            "largest shift of a bin": {
                "without W": {s: _largest([({"truth": t, "split": k}, shift[k][t][s]["z"]) for k, t in at]) for s in WR.SETS},
                "rounding": {s: _largest([({"truth": t, "split": k, "seed": j}, x[s]["z"]) for k, t in at for j, x in rounding[k][t].items()])
                             for s in WR.SETS}}}


def read(run: Path, cells: dict, spectra: dict, loop_read: Path) -> dict:
    sums = listed(run)
    loop_sha = check_loop_read(loop_read, run, sums)
    res = WP.controls(run)
    failed = [n for n, c in res["controls"].items() if not c["pass"]]
    if failed or res["pass"] is not True:  # no number is shown
        out = {"outcome": None, "verdict": WR.NONE, "why": f"failed controls: {', '.join(failed)}"}
    else:
        out = numbers(run, sums, cells, spectra)
    return {"schema": SCHEMA, "note_sha256": W.NOTE_SHA256, **out, "controls": res["controls"], "product_sha256": sums,
            "loop_read_sha256": loop_sha, "sigma_sha256": {"cells": LT.UNCERTAINTY_SHA256, "spectra": LT.SPECTRA_SHA256}}


# ------------------------------------------------------------------------------------------- the page
def _n(x, form=".3f") -> str:
    return "none" if x is None else format(x, form)


def _where(x: dict) -> str:
    return f"{x['shift']:+.3f} ({NAMES[x['truth']]}, split {x['split']}, bin {x['bin']})"


def text(res: dict) -> str:
    out = ["Is anything lost if measured W is left out of the first fit?", ""]
    out.append((f"Outcome {res['outcome']}: " if res["outcome"] else "") + res["verdict"].upper() + (f" ({res['why']})" if res.get("why") else ""))
    if res["outcome"]:
        out += [res["means"], ""]
    if "S" in res:
        out += ["S: shift of the result without W, in units of the uncertainty (rms). S_round: the same for rounding alone.",
                "Q: error without W over today's error; above 1 it is larger.", "",
                f"{'set':<12}{'S':>8}{'S_round':>9}{'Q':>8}"]
        out += [f"{s:<12}{res['S'][s]:>8.4f}{res['S_round'][s]:>9.4f}{res['Q'][s]:>8.3f}" for s in WR.SETS]
        out += [f"Largest S: {max(res['S'].values()):.3f}. Limits: 1: S at most {WR.ROUNDING} S_round; 2: S at most {WR.SMALL} and Q from "
                f"{WR.Q_RANGE[0]} to {WR.Q_RANGE[1]}; each in every set.", ""]
    if "printed" in res:
        p = res["printed"]
        out += ["Printed without a rule", f"{'truth, split':<16}{'set':<12}{'S':>8}  {'S_round':<16}{'Q':>7}{'error without W':>17}{'today':>8}"]
        for name, row in p["each"].items():
            t, k = name.split(", ")
            for s, x in row.items():
                r = ", ".join(f"{v:.4f}" for v in x["S_round"].values())
                out.append(f"{NAMES[t] + ', ' + k:<16}{s:<12}{_n(x['S'], '.4f'):>8}  {r:<16}{_n(x['Q']):>7}{_n(x['error_without_W']):>17}{_n(x['error_today']):>8}")
        out += ["", "Largest shift of a single bin:"]
        for s in WR.SETS:
            a, b = (p["largest shift of a bin"][n][s] for n in ("without W", "rounding"))
            out.append(f"  {s}: without W {_where(a) if a else 'none'}; rounding {_where(b)}")
        out += ["", "Error at the first split minus the second (without W / today):"]
        for t, row in p["error at the first split minus the second"].items():
            out.append(f"  {NAMES[t]}: " + "; ".join(f"{s} {_n(x['without W'], '+.3f')} / {_n(x['today'], '+.3f')}" for s, x in row.items()))
        out.append("")
    bad = [k for k, c in res["controls"].items() if not c["pass"]]
    out += [f"Controls that failed: {', '.join(bad) or 'none'}. Uncertainties: 135 MeV for the sixteen cells, version 2's preliminary ones for the two "
            "spectra. Simulated truths only.", "", LIMITS]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for name in ("run-dir", "uncertainty", "loop-read", "out"):
        ap.add_argument(f"--{name}", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.out.exists():
            raise Refused(f"{a.out} exists: there is one read")
        res = read(a.run_dir, LT.read_uncertainty(a.uncertainty), LT.read_spectra_sigma(), a.loop_read)
        page = text(res)
        a.out.mkdir(parents=True)
        WP.M._write_new(a.out / "result.json", json.dumps(LT.plain(res), indent=1) + "\n")
        WP.M._write_new(a.out / "result.txt", page)
    except (Refused, R.RuleError, OSError, KeyError, ValueError) as e:
        print(f"refusing: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(f"read: {a.out}/result.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
