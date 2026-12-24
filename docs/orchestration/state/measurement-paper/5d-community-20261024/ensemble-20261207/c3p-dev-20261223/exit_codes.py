#!/usr/bin/env python3
"""C3P's development runs K1: which rows have a product although their exit code isn't 0, or is missing?

    python3 -I -B exit_codes.py FETCHED [FETCHED ...]

FETCHED: what each stage's fetch printed (its s.out), one file per stage, in order: smoke, main, redo1, ... The rows are those of queue/queue.tsv.
The list goes into the form for "products": that form isn't signed, and smooth_rest.py select doesn't run, until the list is empty or the
director and tier3-design have cleared each row. job.sh and records.py don't show this: a row that ends in a job's last 120 s writes no
STOP, every product counts as a result, and a redo leaves out a row that has one.

Also listed: a refusal whose exit code isn't 1, a row with a result in two stages, and a row without a result in any stage's record.
Exit codes: 0 nothing listed, 1 rows listed, 2 the input can't be used. Only records.json is read, which holds no number of a result.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

QUEUE = Path(__file__).resolve().parent / "queue/queue.tsv"
N_ROWS = 120
WANT = {"product": 0, "refused": 1}


class Unusable(Exception):
    pass


def record(raw: bytes, stage: str) -> tuple:
    """records.json of one stage as its fetch printed it, checked against the sha256 printed with it: (sha256, rows)."""
    heads = list(re.finditer(rb"^== FILE (\S+)/records\.json sha256=([0-9a-f]{64}) bytes=(\d+)\n", raw, re.M))
    if len(heads) != 1:
        raise Unusable(f"{stage}: {len(heads)} records.json in the fetch's output, not one")
    name, want, size = (g.decode() for g in heads[0].groups())
    body = raw[heads[0].end():][:int(size)]
    if hashlib.sha256(body).hexdigest() != want:
        raise Unusable(f"{stage}: records.json isn't at the sha256 that the fetch printed")
    doc = json.loads(body)
    if doc.get("schema") != "c3p-dev-records/1" or not name == doc.get("stage") == stage:
        raise Unusable(f"these are the records of {name} ({doc.get('stage')}), and {stage} was expected")
    for row, d in doc["rows"].items():
        if d.get("started") is False and set(d) == {"started"}:
            continue
        if d["started"] is not True or d["result"] not in (None, *WANT) or not (d["exit_code"] is None or type(d["exit_code"]) is int):
            raise Unusable(f"{stage}: the record of {row} isn't one that records.py writes")
    return want, doc["rows"]


def odd(queue: list, stages: dict) -> list:
    """(row, stage, why) for every row that has to be cleared; stages: {stage: rows of its records.json}."""
    out, seen = [], {}
    for stage, rows in stages.items():
        for row, d in rows.items():
            if row not in queue:
                raise Unusable(f"{stage}: {row} isn't in the queue")
            kind = d.get("result")
            if kind is None:
                continue
            code = d["exit_code"]
            if code != WANT[kind]:
                out.append((row, stage, f"{kind}, exit code {'missing' if code is None else code}"))
            if row in seen:
                out.append((row, stage, f"a result here and in {seen[row]}"))
            seen[row] = stage
    return out + [(row, "-", "no result in any stage's record") for row in queue if row not in seen]


def main(argv, queue_path=QUEUE) -> int:
    try:
        raw = queue_path.read_bytes()
        queue = [line.split("\t")[0] for line in raw.decode().splitlines()]
        if not len(queue) == len(set(queue)) == N_ROWS:
            raise Unusable(f"the queue doesn't hold {N_ROWS} different rows")
        if not argv:
            raise Unusable("usage: exit_codes.py FETCHED [FETCHED ...]")
        print(f"queue {hashlib.sha256(raw).hexdigest()}")
        stages = {}
        for i, path in enumerate(argv):
            stage = ("smoke", "main")[i] if i < 2 else f"redo{i - 1}"
            digest, stages[stage] = record(Path(path).read_bytes(), stage)
            kinds = [d.get("result") for d in stages[stage].values()]
            print(f"{stage} {digest}: {len(kinds)} rows, {kinds.count('product')} products, {kinds.count('refused')} refusals, {kinds.count(None)} without a result")
        found = odd(queue, stages)
    except (Unusable, OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"UNUSABLE {type(e).__name__}: {e}")
        return 2
    for row, stage, why in found:
        print(f"TO CLEAR {row} {stage}: {why}")
    print(f"{len(found)} TO CLEAR" if found else f"NOTHING TO CLEAR: each of the {N_ROWS} rows has one result; every product ended with 0, every refusal with 1")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
