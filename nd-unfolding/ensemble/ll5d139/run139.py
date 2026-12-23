#!/usr/bin/env python3
"""LL5D-139's steps that are not unfolds: LL5D's own programs, with the 139 constants installed.

    run139.py --producer-repo M' [--pins F] --expect-pins-sha256 H [--cresp F] [--control NAME=PATH]... STEP -- <args>

STEP and the 135 program it runs, unchanged, with <args> after its subcommand:
    calib, vicheck, gate, gate-merge    ll5d.py
    walls, clipcheck                    ll5d_b.py
    controls                            ll5d_ctl.py (<args>: --unfolds DIR --out F; the references come from --control)
    null, readout, muon                 read139.py and muon139.py, this folder's own: LL5D's null and readout need two readings

The producer checkout must pass ens_ll5d_139.class_proof, and every module loaded from it must be M's own before and after
the step. ``<out>.l139.json``, written beside the step's own output, holds the binding, that proof, and the step's rc. A step whose
output has no such file, or one that does not say ``pass``, did not run under this program.

If a module changed under the step, its output is renamed to ``<out>.refused``.

Exit: the step's own code. 9 when the binding or the proof refuses, or when a module changed under the step.

MEASURES, when run: what the named 135 step measures, at 139. CANNOT AUTHORIZE: a job, an unfold, a coverage statement.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import bind139  # noqa: E402
import ens_ll5d_139 as e139  # noqa: E402
import muon139  # noqa: E402
import read139  # noqa: E402

SCHEMA = "ll5d139-step/1"
LL5D, LL5D_B = ("calib", "vicheck", "gate", "gate-merge"), ("walls", "clipcheck")
READ = ("null", "readout", "muon")
STEPS = (*LL5D, *LL5D_B, "controls", *READ)
RC_STOP = e139.RC_STOP


def out_of(args: list[str]) -> Path:
    """The step's one --out."""
    hits = [args[i + 1] for i, x in enumerate(args[:-1]) if x == "--out"] + [x[len("--out="):] for x in args
                                                                          if x.startswith("--out=")]
    if len(hits) != 1:
        raise bind139.Refusal(f"the step's arguments name --out {len(hits)} times, not once")
    return Path(hits[0])


def code_digests() -> dict:
    return {**e139.code_digests(), **{p.name: e139.ec.sha256_file(p) for p in (Path(x).resolve() for x in (__file__, read139.__file__, muon139.__file__))}}


def receipt(out: Path) -> Path:
    return out.with_name(out.name + ".l139.json")


def dispatch(step: str, args: list[str], pins: dict | None = None) -> int:
    """The step's program. Called inside ``bind139.bound(step)`` only; ``pins``: that binding's digests."""
    if step in READ:
        return muon139.main(args) if step == "muon" else read139.main(step, args, pins or {})
    m = bind139.modules()
    if step in LL5D:
        return m["ll5d"].main([step, *args])
    if step in LL5D_B:
        return m["ll5d_b"].main([step, *args])
    if any(x == "--repo" or x.startswith("--repo=") for x in args):
        raise bind139.Refusal("the controls' references come from --control, never from --repo")
    return m["ll5d_ctl"].main([*args, "--repo", "/"])           # the references are absolute paths


def parse(argv) -> tuple[argparse.Namespace, list[str]]:
    argv = list(argv)
    if "--" not in argv:
        raise SystemExit("usage: run139.py --producer-repo DIR [options] STEP -- <args>")
    k = argv.index("--")
    p = argparse.ArgumentParser(prog="run139.py", allow_abbrev=False)
    p.add_argument("--producer-repo", type=Path, required=True)
    p.add_argument("--pins", type=Path, default=bind139.PINS)
    p.add_argument("--expect-pins-sha256", required=True)
    p.add_argument("--cresp", type=Path, default=None)
    p.add_argument("--control", action="append", default=[], metavar="NAME=PATH")
    p.add_argument("step", choices=STEPS)
    return p.parse_args(argv[:k]), argv[k + 1:]


def main(argv=None) -> int:
    a, args = parse(sys.argv[1:] if argv is None else argv)
    try:
        out = out_of(args)
        if receipt(out).exists() or out.exists():
            raise bind139.Refusal(f"{out} or its receipt exists")
        pins = bind139.read_pins(a.pins)
        if pins["sha256"] != a.expect_pins_sha256:
            raise bind139.Refusal(f"{a.pins} is not the pins file given")
        controls = dict(c.split("=", 1) for c in a.control if "=" in c)
        if len(controls) != len(a.control) or bool(controls) != (a.step == "controls"):
            raise bind139.Refusal("--control NAME=PATH, each once, for the step controls and only it")
        bind139.require(pins, bind139.NEEDS[a.step])        # before any producer import
        proof = e139.class_proof(a.producer_repo)
        mods, before = e139.load(a.producer_repo)
        with bind139.bound(a.step, pins, cresp=a.cresp, controls=controls or None) as rec:
            rc = dispatch(a.step, args, rec["pins"])
        after = e139.loaded(mods)
    except e139.STOPS as exc:
        print(json.dumps({"run139": "STOP", "step": a.step, "refused": f"{type(exc).__name__}: {exc}"}), flush=True)
        return RC_STOP
    ok = before["pass"] and after["pass"]
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(receipt(out), "x") as fh:
        json.dump({"schema": SCHEMA, "step": a.step, "args": args, "rc": rc, "pass": bool(ok), "binding": rec, "proof": proof,
                   "loaded_before": before, "loaded_after": after, "code_sha256": code_digests()}, fh, indent=1,
                  sort_keys=True)
        fh.write("\n")
    if not ok:
        if out.exists():                                    # nothing may read it as this step's output
            out.rename(out.with_name(out.name + ".refused"))
        print(json.dumps({"run139": "STOP", "step": a.step, "loaded_after": after}), flush=True)
        return RC_STOP
    return rc


if __name__ == "__main__":
    sys.exit(main())
