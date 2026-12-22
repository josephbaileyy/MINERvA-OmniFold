#!/usr/bin/env python3
"""Fill version 2's audit numbers into the run-period block's label texts and put them into a chain profile. Nobody types a number.

    v2_period_labels.py --audit AUDIT.json SHA256 --profile IN.json --out OUT.json

The texts, with named blanks, are director-note's (checked by tier3-design), committed as TEXT. OUT is IN with modules.fd_cpl_addition.LABELS
filled; IN must still have "$todo" there. The C_PL chain's own control L then compares the numbers with the audit again.

The texts state things that the audit has to confirm. So this stops, and writes nothing, unless the audit is version 2's, made by the
v2_period_audit.py that is here, and
* its stop condition did not fire, with version 1's four thresholds ("the condition did not fire", "the same stop condition and thresholds");
* the block's rank is 2 ("Rank 2");
* there is a best pair of two different modes, with two amplitudes in every group ("13 degrees of freedom").

If the condition fired, the block isn't added under these words: that goes to the director.
MEASURES: nothing. CANNOT AUTHORIZE: the block's addition, a reading or a claim.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import math
import os
import string
import sys
from pathlib import Path
from unittest import mock

ND = Path(__file__).resolve().parent
if str(ND) not in sys.path:
    sys.path.insert(0, str(ND))
import fd_chain_profile as P  # noqa: E402  (dump: a profile's one way of being written)
import fd_cpl_addition as A  # noqa: E402  (check_labels: control L)
import fd_ct_readers as ct  # noqa: E402  (the pin of the 2D run-period term)

TEXT = ND / "v2_period_labels_text.json"
TEXT_SHA256 = "0893c3941b55156bf654cebfe4130da52365bd86872c622951fbe7c8a0f18c0e"
THRESHOLDS = {"O_E": 0.5, "O_abs_a": 2.0, "N_s_med": 0.5, "R_median": 0.5}          # version 1's, as its declaration fixed them
REPORTS = {"block_report": "V2-RUN-PERIOD-BLOCK-REPORT.md", "audit_report": "V2-RUN-PERIOD-AUDIT-REPORT.md"}
PERIODS = ("PA", "PB", "PC")
AUDITOR = ND / "v2_period_audit.py"
TODO = "$todo"


def need(ok, why):
    if not ok:
        raise SystemExit(f"STOP v2_period_labels: {why}")


def pinned(path: Path, want: str) -> bytes:
    raw = Path(path).read_bytes()
    need(hashlib.sha256(raw).hexdigest() == want, f"{path} is not the pinned file")
    return raw


def confirmed(au: dict) -> None:
    """Everything that the texts say without a blank."""
    need(au.get("schema") == "fd-ct-5b-audit/1" and au.get("definition") == "139"
         and au["code_sha256"].get(AUDITOR.name) == hashlib.sha256(AUDITOR.read_bytes()).hexdigest(), "this is not version 2's audit, made by the program that is here")
    sc = au["stop_condition"]
    need(sc["stop"] is False and sc["which"] == [], "the audit's stop condition fired: this goes to the director")
    need(sc["thresholds"] == THRESHOLDS, "the audit's thresholds are not version 1's")
    need(au["item4_rank_two"]["rank"] == 2, "the block's rank is not 2")
    pair = au["item1_overlap"]["identification"]["best_pair_in_DR"]
    need(pair is not None and len(pair["candidates"]) == len(set(pair["candidates"])) == 2 and all(len(pair[X]["a"]) == 2 for X in PERIODS), "no best pair of two different modes with two amplitudes in every group")
    need(au["inputs_sha256"]["playlist_npz"] == ct.PINS["playlist_npz"], "the audit read another 2D run-period term")


def values(au: dict) -> dict[str, str]:
    """Each blank's text, with the source and the format that the text file's ``sources`` gives."""
    i2, pair, i3 = au["item2_stability"], au["item1_overlap"]["identification"]["best_pair_in_DR"], au["item3_5a_vs_5b"]["periods"]
    low, high = i2["three_periods"]["sigma_ratio_68"]

    def num(x, form):
        need(type(x) is float and math.isfinite(x), f"{x!r} is not a finite number")
        return format(x, form)
    return {**REPORTS, "ratio_low": num(low, ".2f"), "ratio_high": num(high, ".2f"),
            "noise_cells": ", ".join(i2["noise_dominated_cells"]) or "none",
            "pair_1": pair["candidates"][0], "pair_2": pair["candidates"][1],
            **{f"E_{X}": num(pair[X]["E"], ".3f") for X in PERIODS},
            "a_max": max((num(abs(a), ".2f") for X in PERIODS for a in pair[X]["a"]), key=float),
            **{f"res_{X}": num(pair[X]["chi2_res"], ".1f") for X in PERIODS},
            **{f"{X}_{k}": num(100 * i3[X]["mean_offset"][k], "+.3f") + "%" for X in ("PB", "PC") for k in ("5B", "5A")},
            **{f"sum_{X}": num(i3[X]["difference_chi2_combined_diagonal"], ".1f") for X in ("PB", "PC")},
            "playlist_sha8": au["inputs_sha256"]["playlist_npz"][:8]}


def blanks(x) -> set:
    return {f for t in (x if isinstance(x, list) else [x]) for _, f, _, _ in string.Formatter().parse(t) if f is not None}


def fill(text: dict, au: dict) -> dict:
    confirmed(au)
    v = values(au)
    need(set(v) == set(text["sources"]) == set().union(*map(blanks, text["labels"].values())), "the text's blanks are not the ones this program fills")
    out = {k: [t.format_map(v) for t in x] if isinstance(x, list) else x.format_map(v) for k, x in text["labels"].items()}
    need({k: type(x) for k, x in out.items()} == {k: type(x) for k, x in A.LABELS.items()}, "the labels are not the ones fd_cpl_addition has")
    try:
        with mock.patch.dict(A.LABELS, out), contextlib.redirect_stdout(io.StringIO()):       # the control prints the numbers
            A.check_labels(out, au)
    except A.Stop as e:
        need(False, f"the chain's control would refuse these labels: {e}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], allow_abbrev=False)
    ap.add_argument("--audit", nargs=2, required=True, metavar=("JSON", "SHA256"))
    ap.add_argument("--profile", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    need(not os.path.lexists(a.out), f"{a.out} exists already")
    prof = json.loads(a.profile.read_bytes())
    now = prof["modules"]["fd_cpl_addition"].get("LABELS")
    need(now == TODO or now == {k: TODO for k in A.LABELS}, "the profile's fd_cpl_addition.LABELS is not all $todo")
    prof["modules"]["fd_cpl_addition"]["LABELS"] = fill(json.loads(pinned(TEXT, TEXT_SHA256)), json.loads(pinned(*a.audit)))
    raw = P.dump(prof).encode()
    part = a.out.with_name(a.out.name + ".part")
    try:
        with open(part, "xb") as fh:
            fh.write(raw)
        os.link(part, a.out)                                # the whole file or none, and never over another
    finally:
        part.unlink(missing_ok=True)
    print(f"PASS v2_period_labels: wrote {a.out} {hashlib.sha256(raw).hexdigest()}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
