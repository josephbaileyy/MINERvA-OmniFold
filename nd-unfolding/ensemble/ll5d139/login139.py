#!/usr/bin/env python3
"""The decisions of LL5D-139's login step that need the records of an earlier folder. login139.sh calls it; it submits nothing.

    login139.py debug-ok  --receipt F:SHA --table F:SHA --head M     the debug run passed, on this table and this checkout
    login139.py pilot-ok  --pw DIR --table F:SHA                     all pilot tasks of that folder passed
    login139.py nodes     --pw DIR --table F:SHA [--jobs 0,5]        one line per repeat job: its number, and the nodes it must not run on
    login139.py set-aside --pw DIR --table F:SHA --tasks 3,9 | --jobs 0,5
                          moves the folders of tasks, or repeat jobs, that did not finish to DIR/set-aside/, so that they can run again

``set-aside`` refuses anything that passed, a repeat that finished and differs from its original (declaration section 7: a STOP), and a task whose
repeat already ran. It deletes nothing. Exit: 0, or 2 with the reason.
"""
from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _p in (_HERE, _HERE.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import bind139  # noqa: E402
import class139 as c139  # noqa: E402
import ensemble_common as ec  # noqa: E402


def need(ok, why: str) -> None:
    if not ok:
        raise bind139.Refusal(why)


def named(spec: str) -> tuple[Path, str]:
    path, _, sha = spec.rpartition(":")
    return Path(path), sha


def numbers(text: str | None, n: int) -> list[int]:
    if text is None:
        return list(range(n))
    out = [int(x) for x in text.split(",")]
    need(out == sorted(set(out)) and 0 <= out[0] and out[-1] < n, f"{text} is not an increasing list of numbers below {n}")
    return out


def debug_ok(receipt: tuple[Path, str], t_sha: str, head: str) -> None:
    path, want = receipt
    need(ec.sha256_file(path) == want, f"{path} is not at the sha256 given")
    r = json.loads(path.read_text())
    need((r.get("schema"), r.get("pass"), r.get("verdict"), r.get("table_sha256")) == (c139.SCHEMA_RUN, "debug", "PASS", t_sha), "the debug run is not a PASS on this table")
    need((r.get("deploy") or {}).get("wrapper_head") == head, "the debug run was at another commit")


def pilot_ok(pw: Path, t: dict, t_sha: str) -> None:
    for k in range(len(t["pilot"])):
        c139.record_of(pw / "pilot" / f"task-{k}", t_sha, "pilot", k)


def nodes(pw: Path, t: dict, t_sha: str, jobs: list[int]) -> list[tuple[int, list[str]]]:
    out = []
    for j in jobs:
        need(not (pw / "repeat" / f"job-{j}").exists(), f"repeat job {j} has a folder already")
        out.append((j, sorted({c139.record_of(pw / "main" / f"task-{k}", t_sha, "main", k)["node"] for k in t["repeats"][j]})))
    return out


def set_aside(pw: Path, t: dict, kind: str, which: list[int]) -> list[str]:
    """Every folder is checked before the first one moves."""
    moves, stamp = [], datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for i in which:
        d = pw / kind / f"{'task' if kind == 'main' else 'job'}-{i}"
        rec = json.loads((d / "launch-run.json").read_text()) if (d / "launch-run.json").exists() else {}
        need(rec.get("verdict") != "PASS", f"{d.name} passed: it is not run again")
        if kind == "repeat":
            need(not any(m.get("equal_to_the_original") is False for m in (rec.get("members") or {}).values()), f"STOP {d.name}: a finished repeat differs from its original")
        else:
            j = next(j for j, ks in enumerate(t["repeats"]) if i in ks)
            need(not (pw / "repeat" / f"job-{j}").exists(), f"{d.name}: its repeat, job {j}, has already run")
        if d.exists():
            moves.append((d, pw / "set-aside" / f"{kind}-{d.name}-{stamp}"))
    for a, b in moves:
        need(not b.exists(), f"{b} exists")
        b.parent.mkdir(exist_ok=True)
        a.rename(b)
    return [b.name for _, b in moves]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("what", choices=("debug-ok", "pilot-ok", "nodes", "set-aside"))
    p.add_argument("--table", type=named, required=True)
    p.add_argument("--pw", type=Path)
    p.add_argument("--receipt", type=named)
    p.add_argument("--head")
    p.add_argument("--jobs")
    p.add_argument("--tasks")
    a = p.parse_args(argv)
    try:
        t, t_sha = c139.load_table(*a.table), a.table[1]
        if a.what == "debug-ok":
            debug_ok(a.receipt, t_sha, a.head)
        elif a.what == "pilot-ok":
            pilot_ok(a.pw, t, t_sha)
        elif a.what == "nodes":
            for j, ns in nodes(a.pw, t, t_sha, numbers(a.jobs, len(t["repeats"]))):
                print(f"{j}\t{','.join(ns)}")
            return 0
        else:
            need((a.tasks is None) != (a.jobs is None), "set-aside takes --tasks or --jobs")
            kind, text, n = ("main", a.tasks, len(t["tasks"])) if a.tasks is not None else ("repeat", a.jobs, len(t["repeats"]))
            print(json.dumps({"set_aside": set_aside(a.pw, t, kind, numbers(text, n))}))
            return 0
    except (bind139.Refusal, OSError, ValueError, KeyError) as exc:
        print(f"STOP {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    print(f"{a.what} PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
