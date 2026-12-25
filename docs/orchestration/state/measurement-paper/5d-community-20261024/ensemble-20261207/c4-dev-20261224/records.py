#!/usr/bin/env python3
"""C4's development runs: which rows are to run, and what may be read of them before K1 is complete (tier3-design, 2026-12-23).

    records.py todo ROOT STAGE RESERVES   writes STAGE/todo.tsv (row, product, seconds before the limit after which it doesn't start), the slowest class
                                      first: the smoke's rows, or all without a result. RESERVES: one number per class, in the order of ORDER
    records.py end ROOT STAGE NODES   writes STAGE/records.json, and k1/SHA256SUMS once all rows have a result
    records.py plan RECORDS [EARLIER ...]   from the smoke's records.json, and for a redo those of the stages since: lanes, reserves, price check

A record has a row's exit code, seconds, peak memory, CPUs and whether it recorded a refusal. No product and no loss file is opened, except for its sha256.
A network's result is its product and its loss file together. A product alone is `half` a result: its row was ended between the two. No job starts while
there is one. Exit codes of `end`: 0 every row of the stage has a result, 1 not every row of the stage or of the whole queue, 3 a STOP.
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

LIKE = {"h3_w128": "h3_w128", "h3_w64": "h3_w128", "h2_w128": "h2_w128", "h2_w64": "h2_w128", "h3_w32": "h3_w32", "h2_w32": "h3_w32", "B0": "B0"}
ORDER = tuple(LIKE)                         # slowest first. LIKE: the class in the smoke whose time a class takes (clarification 8, section 5)
SMOKE = tuple(dict.fromkeys(LIKE.values()))
N_ROWS = {g: 19 if g in SMOKE else 20 for g in ORDER}      # the 140 rows without the smoke's four
NODE_GIB, MAX_LANES, MAX_PEAK = 192.0, 8, 48.0
BUDGET = 8.0                                # node-hours, with the smoke: clarification 8, 1.5 times the declared price of 140 rows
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
    return re.match(r"(h[23]_w(?:32|64|128)|B0)_", row)[1]


def result(row: str, product: str):
    """'product', 'refused', 'half' or None."""
    has, refused, loss = (Path(product + x).is_file() for x in ("", ".refused.json", ".loss.json"))
    if refused and (has or loss) or loss and (group(row) == "B0" or not has):
        raise SystemExit(f"STOP {product} has files that don't belong together")
    return "refused" if refused else None if not has else "product" if loss or group(row) == "B0" else "half"


def todo(root: Path, stage: str, reserves: str) -> int:
    spare = dict(zip(ORDER, reserves.split(","), strict=True))
    todo_ = [r for r in rows(root / "queue" / ("smoke.tsv" if stage == "smoke" else "queue.tsv")) if result(*r) not in ("product", "refused")]
    half = [r[0] for r in todo_ if result(*r)]
    if half:
        raise SystemExit(f"STOP to the director and tier3-design: a product without its loss file: {' '.join(half)}")
    todo_.sort(key=lambda r: ORDER.index(group(r[0])))
    (root / stage / "todo.tsv").write_text("".join(f"{a}\t{b}\t{spare[group(a)]}\n" for a, b in todo_))
    print(f"{len(todo_)} rows to run")
    return 0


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
        a, b, rc, res = read("start"), read("end"), read("rc"), result(row, product)
        cut = bool(a) and not b                              # ended by the job before its limit: its time so far is a lower bound
        out[row] = {"started": True, "cut_off": cut, "exit_code": None if rc is None else int(rc), "result": None if res == "half" else res, "half": res == "half", "cpus": read("cpus"),
                    "seconds": int(b or time.time()) - int(a) if a else None, "peak_gib": round(int(peak[1]) / 2**20, 2) if peak else None}
    stop = (s / "STOP").read_text().splitlines() if (s / "STOP").exists() else []
    done = [r for r, d in out.items() if d.get("result")]
    charged = (time.time() - int((s / "began").read_text())) * nodes / 3600     # without the few seconds before and after
    (s / "records.json").write_text(json.dumps({"schema": "c4-dev-records/1", "stage": stage, "stop": stop, "node_hours": round(charged, 3), "software": (s / "software").read_text().strip(), "rows": out}, indent=1, sort_keys=True) + "\n")
    print(f"{len(done)} of {len(out)} rows have a result, {sum(d['started'] for d in out.values()) - len(done)} were cut off or failed, "
          f"{sum(not d['started'] for d in out.values())} did not start")
    half = [r for r, d in out.items() if d.get("half")]
    if half:
        print(f"TO THE DIRECTOR AND tier3-design: a product without its loss file: {' '.join(half)}")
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
        kinds = {(r, p): result(r, p) for r, p in rows(root / "queue/queue.tsv")}
        missing = sum(k not in ("product", "refused") for k in kinds.values())
        if missing:                                         # todo.tsv held every row without a result, so one has gone since
            print(f"K1 NOT COMPLETE: {missing} rows of the queue have no result")
            return 1
        files = [p + x for (r, p), kind in kinds.items() for x in ((".refused.json",) if kind == "refused" else ("",) if group(r) == "B0" else ("", ".loss.json"))]
        (root / "k1").mkdir(exist_ok=True)
        (root / "k1/part").write_text("".join(f"{hashlib.sha256(Path(f).read_bytes()).hexdigest()}  {Path(f).relative_to(root)}\n" for f in sorted(files)))
        os.replace(root / "k1/part", root / "k1/SHA256SUMS")
        print(f"K1 COMPLETE: {len(kinds)} rows, {len(files)} files")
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
    if doc["stage"] != "smoke" or doc["stop"] or sorted(seen) != sorted(SMOKE) or len(doc["rows"]) != len(SMOKE) or not all(
            d.get("result") and not d["cut_off"] and d["seconds"] and d["peak_gib"] for d in seen.values()):    # a cut-off time is a lower bound
        raise SystemExit("STOP the smoke is not complete")
    first = {g: seen[LIKE[g]]["seconds"] for g in ORDER}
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
    price = sum(PRICE * first[g] * n for g, n in n_rows.items()) / lanes / 3600
    if price + before > budget:
        raise SystemExit(f"STOP to the director: {price + before:.2f} node-hours with the jobs before it, more than {budget}")
    reserve = {g: max(math.ceil(SLOWEST * first[g]), 2 * longest[g], 240) for g in ORDER}       # the job ends its rows 120 s before the limit
    usable = {g: limit_s - 120 - reserve[g] for g in ORDER}  # about two minutes until the first row starts
    start = {f: can_start({g: f * first[g] for g in ORDER}, n_rows, lanes * nodes, usable) for f in (1, 2, SLOWER, SLOWEST)}
    return {"rows": sum(n_rows.values()), "lanes": lanes, "reserve_s": ",".join(str(reserve[g]) for g in ORDER), "rows_that_can_start_if_so_many_times_slower": {f"{f:g}": n for f, n in start.items()}, "all_can_start": start[SLOWER] == sum(n_rows.values()),
            "price_node_h": round(price, 2), "largest_peak_gib": peak}


def main(argv) -> int:
    if argv[0] == "plan":
        print(json.dumps(plan(json.loads(Path(argv[1]).read_text()), N_ROWS,
                              [json.loads(Path(p).read_text()) for p in argv[2:]])))
        return 0
    if argv[0] == "todo":
        return todo(Path(argv[1]), argv[2], argv[3])
    return end(Path(argv[1]), argv[2], int(argv[3]))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
