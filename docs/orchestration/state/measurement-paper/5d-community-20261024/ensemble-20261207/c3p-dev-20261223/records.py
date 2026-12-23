#!/usr/bin/env python3
"""C3P's development runs: which rows are to run, and what may be read of them before K1 is complete (tier3-design, 2026-12-23).

    records.py todo ROOT STAGE RESERVES   writes STAGE/todo.tsv (row, product, seconds before the limit after which it doesn't start), the slowest class
                                      first: the smoke's rows, or all without a result. RESERVES: one number per class, in the order of ORDER
    records.py end ROOT STAGE NODES   writes STAGE/records.json, and k1/SHA256SUMS once all rows have a result
    records.py plan RECORDS [EARLIER ...]   from the smoke's records.json, and for a redo those of the stages since: lanes, reserves, price check

A record has a row's exit code, seconds, peak memory, CPUs, whether it recorded a refusal, and which overlap test its fit took. Of a product
only that one word is read. Exit codes of `end`: 0 every row of the stage has a result, 1 not every row of the stage
or of the whole queue, 3 a STOP.
"""
import hashlib
import heapq
import json
import math
import os
import re
import sys
import time
from pathlib import Path

ORDER = ("c1e-06", "c1e-05", "c0.0001", "c0.001", "c0.01", "B0")      # slowest first: a smaller c needs more iterations
NODE_GIB, MAX_LANES, MAX_PEAK = 192.0, 8, 48.0
BUDGET = 6.8                                # node-hours, with the smoke: amendment 3, 1.5 times the declared price of 120 rows
PRICE = 3                                   # the price check takes three times the smoke's time: clarification 9
SLOWER, SLOWEST = 2.5, 3.5                  # a row in main against its class in the smoke, for the planning: C2's rows took 2.48 times as long on average, 3.40 at most


def rows(path: Path) -> list:
    """(row id, product) in the queue's order."""
    out = []
    for line in path.read_text().splitlines():
        cols = line.split("\t")
        out.append((cols[0], cols[cols.index("--out") + 1]))
    return out


def group(row: str) -> str:
    return re.match(r"(c1e-06|c1e-05|c0\.0001|c0\.001|c0\.01|B0)_", row)[1]


def result(product: str):
    """'product', 'refused' or None. Both at once is an error."""
    has, refused = Path(product).is_file(), Path(f"{product}.refused.json").is_file()
    if has and refused:
        raise SystemExit(f"STOP {product} has a product and a refusal")
    return "product" if has else "refused" if refused else None


def todo(root: Path, stage: str, reserves: str) -> int:
    spare = dict(zip(ORDER, reserves.split(","), strict=True))
    todo_ = [r for r in rows(root / "queue" / ("smoke.tsv" if stage == "smoke" else "queue.tsv")) if not result(r[1])]
    todo_.sort(key=lambda r: ORDER.index(group(r[0])))
    (root / stage / "todo.tsv").write_text("".join(f"{a}\t{b}\t{spare[group(a)]}\n" for a, b in todo_))
    print(f"{len(todo_)} rows to run")
    return 0


def overlap(product: str):
    import numpy as np
    with np.load(product, allow_pickle=False) as z:
        ref = json.loads(str(z["meta"])).get("refinement") or {}
    return (ref.get("identity") or {}).get("overlap_path")


def largest(rows_: dict, what: str = "peak_gib"):
    return max((d.get(what) or 0 for d in rows_.values()), default=0)


def end(root: Path, stage: str, nodes: int) -> int:
    s, out = root / stage, {}
    for row, product, _ in (x.split("\t") for x in (s / "todo.tsv").read_text().splitlines()):
        r = s / "rows" / row
        if not r.exists():
            out[row] = {"started": False}
            continue
        read = lambda n: (r / n).read_text().strip() if (r / n).exists() else None  # noqa: E731
        peak = re.search(r"Maximum resident set size \(kbytes\): (\d+)", read("time") or "")
        a, b, rc, res = read("start"), read("end"), read("rc"), result(product)
        cut = bool(a) and not b                              # ended by the job before its limit: its time so far is a lower bound
        out[row] = {"started": True, "cut_off": cut, "exit_code": None if rc is None else int(rc), "result": res, "cpus": read("cpus"),
                    "seconds": int(b or time.time()) - int(a) if a else None, "peak_gib": round(int(peak[1]) / 2**20, 2) if peak else None,
                    "overlap_path": overlap(product) if res == "product" else None}
    stop = (s / "STOP").read_text().splitlines() if (s / "STOP").exists() else []
    done = [r for r, d in out.items() if d.get("result")]
    charged = (time.time() - int((s / "began").read_text())) * nodes / 3600     # without the few seconds before and after
    (s / "records.json").write_text(json.dumps({"schema": "c3p-dev-records/1", "stage": stage, "stop": stop, "node_hours": round(charged, 3), "rows": out}, indent=1, sort_keys=True) + "\n")
    print(f"{len(done)} of {len(out)} rows have a result, {sum(d['started'] for d in out.values()) - len(done)} were cut off or failed, "
          f"{sum(not d['started'] for d in out.values())} did not start")
    peak = largest(out)
    if peak:
        smoke = peak if stage == "smoke" else largest(json.loads((root / "smoke/records.json").read_text())["rows"])
        print(f"largest peak {peak} GiB" + (f", ABOVE the smoke's {smoke} GiB, from which the lanes were computed" if peak > smoke else ""))
    for line in stop:
        print("STOP", line)
    if stop:
        return 3
    if len(done) < len(out):
        return 1
    if stage != "smoke":
        kinds = {p: result(p) for _, p in rows(root / "queue/queue.tsv")}
        if None in kinds.values():                          # todo.tsv held every row without a result, so one has gone since
            print(f"K1 NOT COMPLETE: {list(kinds.values()).count(None)} rows of the queue have no result")
            return 1
        files = [p + {"product": "", "refused": ".refused.json"}[kind] for p, kind in kinds.items()]
        (root / "k1").mkdir(exist_ok=True)
        (root / "k1/part").write_text("".join(f"{hashlib.sha256(Path(f).read_bytes()).hexdigest()}  {Path(f).relative_to(root)}\n" for f in sorted(files)))
        os.replace(root / "k1/part", root / "k1/SHA256SUMS")
        print(f"K1 COMPLETE: {len(files)} rows")
    return 0


def can_start(seconds: dict, n_rows: dict, lanes: int, usable: dict) -> int:
    """How many rows start in time, the slowest class first, each lane taking the next one when it is free. usable: per class, the last start."""
    free, n = [0.0] * lanes, 0
    for g in ORDER:
        for _ in range(n_rows[g]):
            if free[0] > usable[g]:
                break                                        # too late for this class; the next one is shorter
            heapq.heappush(free, heapq.heappop(free) + seconds[g])
            n += 1
    return n


def plan(doc: dict, n_rows: dict, earlier=(), nodes: int = 1, limit_s: int = 3600, used=None, budget: float = BUDGET, fewer=None) -> dict:
    """tier3-design's rules for the other rows. Raises SystemExit for what goes to the director first. For a redo: earlier holds the records of
    the stages since the smoke, its rows are those without a result in the last one, and used is what all jobs were charged so far. budget: another one only by the director's ruling. fewer: lanes, if fewer than the rule gives."""
    if earlier:
        left = [group(r) for r, d in earlier[-1]["rows"].items() if not d.get("result")]
        n_rows = {g: left.count(g) for g in ORDER}
    seen = {group(r): d for r, d in doc["rows"].items()}
    if doc["stage"] != "smoke" or doc["stop"] or sorted(seen) != sorted(ORDER) or len(doc["rows"]) != len(ORDER) or not all(
            d.get("result") and not d["cut_off"] and d["seconds"] and d["peak_gib"] for d in seen.values()):    # a cut-off time is a lower bound
        raise SystemExit("STOP the smoke is not complete")
    every = {f"{i} {r}": d for i, e in enumerate((doc, *earlier)) for r, d in e["rows"].items()}      # a redo: the largest seen in any stage
    peak = largest(every)
    longest = {g: largest({k: d for k, d in every.items() if group(k.split()[1]) == g}, "seconds") for g in ORDER}
    if peak > MAX_PEAK:
        raise SystemExit(f"STOP to the director: a row needs {peak} GiB, more than {MAX_PEAK:g}")
    lanes = min(MAX_LANES, int(NODE_GIB // peak))
    if fewer and fewer > lanes:
        raise SystemExit(f"the rule gives {lanes} lanes")
    lanes = fewer or lanes
    before = doc["node_hours"] if used is None else used
    price = sum(PRICE * seen[g]["seconds"] * n for g, n in n_rows.items()) / lanes / 3600
    if price + before > budget:
        raise SystemExit(f"STOP to the director: {price + before:.2f} node-hours with the jobs before it, more than {budget}")
    reserve = {g: max(math.ceil(SLOWEST * seen[g]["seconds"]), 2 * longest[g], 240) for g in ORDER}       # the job ends its rows 120 s before the limit
    usable = {g: limit_s - 120 - reserve[g] for g in ORDER}  # about two minutes until the first row starts
    start = {f: can_start({g: f * seen[g]["seconds"] for g in ORDER}, n_rows, lanes * nodes, usable) for f in (1, 2, SLOWER, SLOWEST)}
    return {"rows": sum(n_rows.values()), "lanes": lanes, "reserve_s": ",".join(str(reserve[g]) for g in ORDER), "rows_that_can_start_if_so_many_times_slower": {f"{f:g}": n for f, n in start.items()}, "all_can_start": start[SLOWER] == sum(n_rows.values()),
            "price_node_h": round(price, 2), "largest_peak_gib": peak,
            "overlap_paths": sorted({str(d["overlap_path"]) for g, d in seen.items() if g != "B0"})}


def main(argv) -> int:
    if argv[0] == "plan":
        print(json.dumps(plan(json.loads(Path(argv[1]).read_text()), {g: 19 for g in ORDER},
                              [json.loads(Path(p).read_text()) for p in argv[2:]])))
        return 0
    if argv[0] == "todo":
        return todo(Path(argv[1]), argv[2], argv[3])
    return end(Path(argv[1]), argv[2], int(argv[3]))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
