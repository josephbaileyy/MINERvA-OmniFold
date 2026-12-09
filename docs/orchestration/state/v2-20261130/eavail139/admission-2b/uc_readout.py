#!/usr/bin/env python3
"""U-C (2b) readout: the job's cost, wall time, memory and per-unit step times, read from the committed fetch receipt
and set against the readings pre-registered in ADMISSION-2B.md section 4 before the fetch landed.

Usage: uc_readout.py --receipt docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-uc-YYYYMMDD

These are READINGS, not gates: each line says WITHIN or OUTSIDE its pre-registered range, and an OUTSIDE reading is
reported to the director with its cause, never re-run or re-binned here. The admission is eavail139_2b_gates.py's.
No product is opened and no cross-section value is formed. The last line is a JSON object of every reading.

Exit 0 once every reading is formed; 1 (REFUSED) if a receipt is missing, uncommitted or malformed.

MEASURES: U-C's sacct rows and steps.json timings. CANNOT AUTHORIZE: anything.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import eavail139_2b_gates as g  # noqa: E402

_BU = g.REPO / g.BU
if str(_BU) not in sys.path:
    sys.path.insert(0, str(_BU))
import uc_schedule  # noqa: E402

Refused = g.Refused
NAME = "eav139_u1c"
# The pre-registered ranges (ADMISSION-2B.md section 4; sources in EAVAIL139-BINDING-U1.md section 9). M = measured,
# D = derived.
LIMIT_S = 43_200                    # the connect's LIMIT_S (12:00:00)
EXPECT_S = (21_600, 26_280)         # D: 6-7.3 h, three ~2 h historical waves to U-A's slower means
SCHEDULE_S = 32_650                 # D: uc_schedule.py's makespan at U-A's maxima, before the 15 % headroom
CAP_NODE_H = 15.0                   # v1-declaration/EAVAIL139-V1-DECLARATION.md:67, row 2b
HIST_NODE_H = 5.841                 # M: the 135 S1 jobs P1 + P2 + seed (s1/LEDGER.tsv:3-5)
NODE_KB = 487_802 * 1024            # M: the node's mem=487802M (U-A sacct-job.txt)
RSS_BOUND_KB = 8 * 23_515_276       # D: 8 seed lanes at the historical seed line's MaxRSS, ~188 GB
# U-A's eight steps.json, whose maxima uc_schedule.caps reads (shasum -a 256 at 6ed069ba; lanes 6-7 equal the 2a
# gate's pins), so that R6-R7's thresholds cannot move under an unchanged U-C receipt (read r1 MINOR 2)
UA_STEPS_SHA256 = {
    0: "32001112ce9e866004abb606bec411ecafa45684a1dd123e81380b3fa8bedac9",
    1: "68a1d9e24239144f543148892d83e853696d1f8133608045d91728ad3358bac4",
    2: "6330ae04b77a51a808707a7ae2d260296de407226c307475b064d91c047a7cf1",
    3: "d15c89948a8b440938eff0a60e1b814787ccb67e0d125c047596b3bf128d1611",
    4: "f3b2bcfd6f71bf00ceb7013aa1c46b7d1da9b7557849fce163407262a537b7b1",
    5: "746140d9bc8c4879da4821f9f27c2163728b31d388383edc614785df371b436e",
    6: "2b1208b9efcf7f419feafdb4800d5da71d05cbf68189e22662d82b954eee796b",
    7: "3f1171c5452174b5986aa79e3f37fd53eddfafac466d89dfca904967cd96eccd",
}
HIST_PER_UNIVERSE_S = 690           # M: about 7,232 s / ~10.5 universes per 135 production line
UA_MEAN_UNIVERSE_S = 826            # M: U-A's mean per bank universe (EAVAIL139-BINDING-U1.md section 9)


def sacct_rows(text: str) -> list[list[str]]:
    return [line.split("|") for line in text.splitlines() if line.strip()]


def kb(field: str) -> int:
    """sacct's MaxRSS (``163070064K``, ``155G``) in KiB."""
    units = {"K": 1, "M": 1024, "G": 1024 ** 2, "T": 1024 ** 3}
    if not field or field[-1] not in units:
        raise Refused(f"MaxRSS {field!r} has no unit")
    return int(float(field[:-1]) * units[field[-1]])


def job(receipt: str) -> dict:
    rows = sacct_rows(g.committed(f"{receipt}/sacct-job.txt"))
    if len(rows) != 1 or len(rows[0]) < 6 or rows[0][1] != NAME:
        raise Refused(f"sacct-job.txt is not one {NAME} row: {rows[:2]}")
    jid, _, state, code, elapsed, tres = rows[0][:6]
    tr = dict(t.split("=", 1) for t in tres.split(",") if "=" in t)
    if not (elapsed.isdigit() and tr.get("node", "").isdigit()):
        raise Refused(f"sacct-job.txt row has no ElapsedRaw or node count: {rows[0]}")
    steps = sacct_rows(g.committed(f"{receipt}/sacct-steps.txt"))
    batch = [r for r in steps if r[0] == f"{jid}.batch"]
    if len(batch) != 1 or len(batch[0]) < 2:
        raise Refused(f"sacct-steps.txt has no single {jid}.batch row")
    return {"jobid": jid, "state": state, "exit_code": code, "elapsed_s": int(elapsed), "nodes": int(tr["node"]),
            "batch_maxrss_kb": kb(batch[0][1])}


def units(receipt: str) -> dict:
    """Per lane: the producer step's seconds per unit (universe or unfold) and the lane's summed step seconds."""
    out = {}
    for lp in g.plan_lanes():
        log = json.loads(g.committed(f"{receipt}/out/lane{lp['k']}/out/steps.json"))
        st = [s for s in log if s.get("step") == lp["step"]]
        if len(st) != 1 or not isinstance(st[0].get("seconds"), (int, float)):
            raise Refused(f"lane {lp['k']}: steps.json has no single timed {lp['step']}")
        out[lp["k"]] = {"kind": "universe" if lp["k"] in g.PROD_LANES else "unfold", "n": len(lp["products"]),
                        "per_unit_s": st[0]["seconds"] / len(lp["products"]),
                        "lane_s": sum(s.get("seconds", 0) for s in log)}
    return out


def line(name: str, value, lo, hi, note: str, digits: int = 3) -> str:
    """The verdict on the unrounded value; the value is printed rounded (read r1 MINOR 2)."""
    shown = round(value, digits) if isinstance(value, float) else value
    return f"{'WITHIN' if lo <= value <= hi else 'OUTSIDE'} {name} {shown} in [{lo}, {hi}] ({note})"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--receipt", required=True)
    a = ap.parse_args(argv)
    try:
        if not g.RECEIPT_RE.fullmatch(a.receipt):
            raise Refused(f"--receipt {a.receipt!r} is not {g.BU}/receipts/fetch-uc-YYYYMMDD")
        j = job(a.receipt)
        u = units(a.receipt)
        for k, want in UA_STEPS_SHA256.items():
            rel = f"{g.BU}/{uc_schedule.UA}/lane{k}/out/steps.json"
            if g.g2a.sha256(g.REPO / rel) != want:
                raise Refused(f"record {rel}: sha256 is not {want}")
        uni_cap, unf_cap, _, _ = uc_schedule.caps(str(g.REPO / g.BU))
    except Refused as e:
        print(f"REFUSED {e}", flush=True)
        return 1
    except (Exception, SystemExit) as e:
        print(f"REFUSED {type(e).__name__}: {e}", flush=True)
        return 1
    node_h = j["elapsed_s"] * j["nodes"] / 3600
    per = {kind: max(v["per_unit_s"] for v in u.values() if v["kind"] == kind) for kind in ("universe", "unfold")}
    mean_uni = sum(v["per_unit_s"] * v["n"] for v in u.values() if v["kind"] == "universe") / sum(
        v["n"] for v in u.values() if v["kind"] == "universe")
    out = [
        line("R1_state", int(j["state"] == "COMPLETED" and j["exit_code"] == "0:0"), 1, 1, f"{j['state']} {j['exit_code']}"),
        line("R2_elapsed_s", j["elapsed_s"], *EXPECT_S, f"D 6-7.3 h; schedule worst case {SCHEDULE_S}; limit {LIMIT_S}"),
        line("R3_node_h", node_h, EXPECT_S[0] / 3600, EXPECT_S[1] / 3600, f"cap {CAP_NODE_H}; 135 M {HIST_NODE_H}"),
        line("R4_node_h_under_cap", node_h, 0, CAP_NODE_H, "the declaration's 2b cap"),
        line("R5_batch_maxrss_kb", j["batch_maxrss_kb"], 0, RSS_BOUND_KB, f"D bound ~188 GB; node {NODE_KB} KiB"),
        line("R6_max_lane_mean_s_per_universe", per["universe"], 0, uni_cap,
             "the slowest lane's mean, vs U-A's longest universe, the schedule's cap", 1),
        line("R7_max_lane_mean_s_per_unfold", per["unfold"], 0, unf_cap,
             "the slowest lane's mean, vs U-A's longest unfold, the schedule's cap", 1),
        line("R8_mean_s_per_universe", mean_uni, HIST_PER_UNIVERSE_S, UA_MEAN_UNIVERSE_S,
             f"135 ~{HIST_PER_UNIVERSE_S} (wall time / universes, approximate) to U-A's bank mean "
             f"{UA_MEAN_UNIVERSE_S}, the basis of R2", 1),
    ]
    print("\n".join(out))
    print(json.dumps({"job": j, "node_h": node_h, "lanes": u, "caps_s": {"universe": uni_cap, "unfold": unf_cap},
                      "mean_s_per_universe": mean_uni}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
