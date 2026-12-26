#!/usr/bin/env python3
"""With all five variables, does the changed s5c_unfold.py give the same output as the unchanged one, bit for bit?

  same_output.py run --s5c FILE --label before|after|before_again --sim DIR --out DIR
  same_output.py check --out DIR
`run` unfolds the simulated files in all five variables with the given copy of s5c_unfold.py, every other file from this
checkout, and stores the cross section and the weight of every simulated event. The changed file goes through its own
select_variables with all five variables. `check` compares bytes: PASS or FAIL. Its controls: the unchanged file run
twice gives the same bytes, and another small shift of the coordinates gives other bytes."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def one(run: dict, st: dict, repo: Path, sim: Path, changed: bool) -> dict:
    import numpy as np
    import programs
    import s5c_unfold
    import s5p_numerics
    exp = programs.experiment(run, st, repo, sim, s5c_unfold.VARIABLES if changed else None)
    kept, loop = [], s5c_unfold.onc.omnifold_loop

    def recorder(*a, **k):
        out = loop(*a, **k)
        kept.append(np.asarray(out[1]))
        return out

    s5c_unfold.onc.omnifold_loop = recorder
    try:
        with s5c_unfold.completeness_forwarding():
            xs, _ = s5p_numerics.unfold_one(exp, programs.precision(run), run["seed"], st["unfold"]["threads"], st["unfold"]["iters"])
    finally:
        s5c_unfold.onc.omnifold_loop = loop
    if len(kept) != 1:
        raise RuntimeError(f"the loop ran {len(kept)} times")
    if xs.ndim != 5:
        raise RuntimeError("this test needs all five variables")
    return {n: {"dtype": str(x.dtype), "shape": list(x.shape), "sum": float(x.sum()), "sha256": sha(x.tobytes())}
            for n, x in (("cross section", np.ascontiguousarray(xs)), ("event weights", np.ascontiguousarray(kept[0])))}


def check(rec: dict, cases, differ, agree) -> tuple[bool, list]:
    lines, ok = [], True
    for c in cases:
        same = rec["before"][c] == rec["after"][c]
        ok &= same
        lines.append(f"{c}: {'the same bytes' if same else 'DIFFERENT'}")
    again = rec["before"]["central"] == rec["before_again"]["central"]
    other = all(rec["before"]["central"][n]["sha256"] != rec["before"][d][n]["sha256"]
                for d in differ for n in rec["before"]["central"])
    lines += [f"control, unchanged file twice: {'the same bytes' if again else 'DIFFERENT'}",
              f"control, another shift of the coordinates: {'other bytes' if other else 'THE SAME BYTES'}"]
    for d in agree:                                  # known of this configuration; recorded, no part of the verdict
        lines.append(f"for the record, {d}: "
                     f"{'the same bytes' if rec['before'][d] == rec['before']['central'] else 'other bytes'}")
    return bool(ok and again and other), lines


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--settings", type=Path, default=HERE / "settings.json")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--s5c", type=Path, required=True)
    r.add_argument("--label", choices=("before", "after", "before_again"), required=True)
    r.add_argument("--sim", type=Path, required=True)
    r.add_argument("--out", type=Path, required=True)
    c = sub.add_parser("check")
    c.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    st = json.loads(a.settings.read_text())
    so = st["same_output"]
    if a.cmd == "check":
        rec = {}
        for label in ("before", "after", "before_again"):
            rec[label] = {}
            for p in sorted(a.out.glob(f"{label}--*.json")):
                d = json.loads(p.read_text())
                want = st["code"]["F"]["sha256"] if label == "after" else so["before"]["sha256"]
                if d["s5c_sha256"] != want:
                    raise RuntimeError(f"{p.name} was made with another s5c_unfold.py")
                rec[label][d["case"]] = d["output"]
        ok, lines = check(rec, so["cases"], so["must_differ"], so["must_agree"])
        print("\n".join(lines))
        print("PASS" if ok else "FAIL")
        return 0 if ok else 1
    repo, changed = HERE.parents[1], a.label == "after"
    got, want = sha(a.s5c.read_bytes()), (st["code"]["F"]["sha256"] if changed else so["before"]["sha256"])
    if got != want:
        print(f"STOP: {a.s5c} is {got}, not the declared {want}", file=sys.stderr)
        return 4
    for p in (str(HERE), str(repo / "2d-unfolding"), str(repo / "nd-unfolding")):
        sys.path.insert(0, p)
    import programs
    why = programs.sim_problem(a.sim, a.settings)
    if why:
        print(f"STOP: {why}", file=sys.stderr)
        return 4
    os.environ.update(programs.thread_env(str(st["unfold"]["threads"])))      # before numpy is loaded
    spec = importlib.util.spec_from_file_location("s5c_unfold", a.s5c.resolve())
    mod = importlib.util.module_from_spec(spec)
    sys.modules["s5c_unfold"] = mod
    spec.loader.exec_module(mod)
    a.out.mkdir(parents=True, exist_ok=True)
    cases = {"central": so["cases"]["central"]} if a.label == "before_again" else dict(so["cases"])
    if a.label == "before":
        cases.update(so["must_differ"], **so["must_agree"])
    for name, run in cases.items():
        target = a.out / f"{a.label}--{name.replace(' ', '-')}.json"
        if target.exists():
            continue
        rec = {"schema": "one-program-same/1", "label": a.label, "case": name, "s5c_sha256": got,
               "output": one(run, st, repo, a.sim, changed)}
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(rec, indent=1) + "\n")
        tmp.rename(target)
        print(f"{a.label}, {name}: done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
