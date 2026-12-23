#!/usr/bin/env python3
"""LL5D-139: the coverage test's constants at the pion mass 139.57 MeV, installed into the 135 code for one call.

The declaration is docs/orchestration/state/v2-20261130/ll5d-139-20261222/DECLARATION.md (``DECLARATION_SHA256``). LL5D's
own modules (ll5d.py, ll5d_b.py, ll5d_ctl.py) stay byte for byte: their digests are in every product, and the class
verdicts at producer commit M' prove them. They read their constants as module globals at call time, so ``bound`` sets
the 139 values, runs the caller, and restores the 135 ones whatever happens.

Three things are checked, each a refusal:
* before: every constant to be replaced still holds its 135 value (so the binder is not nested, and the module is the
  one this table was written for);
* the digests: a step names the pins it needs, and a null pin refuses. A pin that the step did not name is installed as
  ``UNBOUND``, or as a function that refuses, so a step that reads it anyway stops. It never falls back to 135;
* after: no replaced constant still holds a 135 value.

One reading (declaration section 1): ``all``. The 135 null, readout and removal control are defined on both readings and
refuse here; read139.py holds this test's own.

MEASURES nothing. CANNOT AUTHORIZE: a job, an unfold, a coverage statement.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import re
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PINS = HERE / "pins139.json"
SCHEMA_PINS = "ll5d139-pins/1"
DECLARATION_SHA256 = "a362b254a72d4a14cc29178b649ab27cc26f45e5514c4e919261aa0734d25bfd"
#: the producer commit of the KNOWN_ISSUES 113 fix, at which both class verdicts passed (declaration section 1)
MPRIME = "a4fde1d9cae498d39161dd0478de95258db36c69"

READINGS = ("all",)
EVALUATIONS = ("g18/all", "ar23/all")
#: declaration section 2
TOY_SEEDS = {"g18": range(4_821_000, 4_821_300), "ar23": range(4_831_000, 4_831_300)}
STAT_SEED = {"g18": 4_840_100, "ar23": 4_840_200}
NULL_SEED = {"g18/all": 4_840_320, "ar23/all": 4_840_420}          # grade A
NULL_SEED_B = {"g18/all": 4_840_330, "ar23/all": 4_840_430}        # grade B, beside the test
CAL_SEED = {"g18": 4_840_500, "ar23": 4_840_600}

UNBOUND = "UNBOUND-139"
#: every pin of pins139.json; the ratios and the control references are one pin per item
PIN_NAMES = ("input_npz", "bkg_dump", "ratio_g18", "ratio_ar23", "assembly", "cresp", "cmodel_json",
             "control_setA_b1", "control_MaRES_0", "control_Flux_0", "control_GEANT_Pion_0")
CONTROL_PINS = ("control_setA_b1", "control_MaRES_0", "control_Flux_0", "control_GEANT_Pion_0")
INPUT_PINS = ("input_npz", "bkg_dump")
RATIO_PINS = ("ratio_g18", "ratio_ar23")
#: what each step needs, and no more: an unfold runs before version 2's assembly may be opened
NEEDS = {
    "calib": INPUT_PINS + RATIO_PINS,
    "vicheck": INPUT_PINS + RATIO_PINS + ("assembly", "cresp"),
    "gate": INPUT_PINS + RATIO_PINS + ("assembly", "cresp"),
    "gate-merge": (),
    "unfold": INPUT_PINS + RATIO_PINS,
    "unfold-control": INPUT_PINS,
    "walls": (),
    "clipcheck": ("assembly", "cresp"),
    "controls": CONTROL_PINS,
    "null": ("assembly", "cmodel_json"),
    "readout": INPUT_PINS + ("assembly", "cmodel_json"),
    "muon": INPUT_PINS + ("assembly",),
}
_HEX64 = re.compile(r"[0-9a-f]{64}")
_MISSING = object()


class Refusal(RuntimeError):
    """A constant or a pin is not what this test is defined on: nothing runs."""


# ------------------------------------------------------------------------------------------------- the pins


def read_pins(path: Path = PINS) -> dict:
    """The pins file: exactly ``PIN_NAMES``, each {sha256, path, source}; sha256 is null until the file exists."""
    raw = Path(path).read_bytes()
    d = json.loads(raw)
    if d.get("schema") != SCHEMA_PINS or d.get("declaration_sha256") != DECLARATION_SHA256:
        raise Refusal(f"{path}: not {SCHEMA_PINS} of the bound declaration")
    pins = d.get("pins")
    if not isinstance(pins, dict) or sorted(pins) != sorted(PIN_NAMES):
        raise Refusal(f"{path}: the pins are not exactly {sorted(PIN_NAMES)}")
    for k, p in pins.items():
        if not isinstance(p, dict) or set(p) != {"sha256", "path", "source"}:
            raise Refusal(f"{path}: {k} is not {{sha256, path, source}}")
        if p["sha256"] is not None and not _HEX64.fullmatch(str(p["sha256"])):
            raise Refusal(f"{path}: {k}'s sha256 is neither null nor 64 hex")
        if p["sha256"] is None and p["path"] is not None:
            raise Refusal(f"{path}: {k} names a path with no sha256")
        if not isinstance(p["source"], str) or not p["source"]:
            raise Refusal(f"{path}: {k} names no source")
    full = [p["sha256"] for p in pins.values() if p["sha256"] is not None]
    if len(set(full)) != len(full):
        raise Refusal(f"{path}: two pins hold the same sha256")
    return {"pins": pins, "sha256": hashlib.sha256(raw).hexdigest(), "path": str(path)}


def require(pins: dict, names) -> dict[str, str]:
    """The named pins' digests; an unknown name or a null one refuses."""
    out = {}
    for n in names:
        if n not in PIN_NAMES:
            raise Refusal(f"{n!r} is not a pin")
        out[n] = pins["pins"][n]["sha256"]
    null = [n for n, v in out.items() if v is None]
    if null:
        raise Refusal(f"UNBOUND: {null} have no digest in {pins['path']} yet")
    return out


# --------------------------------------------------------------------------------------------- the modules


def modules() -> dict:
    """LL5D's modules, from wherever the caller's path has them (the producer checkout in a job)."""
    import fd_1b_mc
    import fd_1b_score
    import fd_1b_toys
    import ll5d
    import ll5d_b
    import ll5d_ctl
    import s1_assemble
    if ll5d_b.ll5d is not ll5d or ll5d.mc is not fd_1b_mc or ll5d_b.fs is not fd_1b_score or fd_1b_mc.sa is not s1_assemble \
            or fd_1b_mc.toys is not fd_1b_toys or ll5d_ctl.ll5d_b is not ll5d_b:
        raise Refusal("LL5D's modules were imported twice: a constant set on one would not reach the other")
    return {"ll5d": ll5d, "ll5d_b": ll5d_b, "ll5d_ctl": ll5d_ctl, "mc": fd_1b_mc, "fs": fd_1b_score, "toys": fd_1b_toys,
            "sa": s1_assemble}


#: the 135 values, by module and name: what must be there before, and must be gone after
V135 = {
    ("ll5d", "READINGS"): ("minus2", "all"),
    ("ll5d", "EVALUATIONS"): ("g18/minus2", "g18/all", "ar23/minus2", "ar23/all"),
    ("ll5d_b", "READINGS"): ("minus2", "all"),
    ("ll5d_b", "EVALUATIONS"): ("g18/minus2", "g18/all", "ar23/minus2", "ar23/all"),
    ("sa", "INPUT_NPZ_SHA256"): "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f",
    ("sa", "BKG_SHA256"): "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955",
    ("sa", "CENTRAL_SHA256"): "fb5cc6798b97b5902ad8f0fecbc49990271f7772f98d3063c1dc8596340e680c",
    ("fs", "S1_NPZ_SHA256"): "db000707780d4d6da65389be9adedfd9a3ba6552a255f6ce81ccbdd0b8eb72a4",
    ("fs", "DATA_PRODUCT_SHA256"): "b79556f0538c81942c0ddd3770ae55e5c6fe9ad53df47e470d306f727d7e7072",
}
#: LL5D's own seeds, by ``seeds_sha256`` and never by number: LL5D's census (test_ll5d.py, Seeds) lets no other file name one
V135_SEEDS = {
    ("ll5d", "TOY_SEEDS"): "24ede813ef4f1d777bf542c0779c0b73050eac4788e3517f34a4eac06c6ddd4d",
    ("ll5d", "STAT_SEED"): "3dc326e04915f2f5809fad13b87bdab33e02bc8cb097fe46730d956031bb9eaa",
    ("ll5d", "NULL_SEED"): "8e11e1c2a7b6850b112f16e376a208ed7e4ce22b7e8dd1db3ba66f856679875d",
    ("ll5d", "CAL_SEED"): "35102b2afcc4786291388aac0ef337f1ef80171a8a832217d268ce2278d706dc",
}
KEYS_135 = (*V135, *V135_SEEDS)


def seeds_sha256(seeds: dict) -> str:
    return hashlib.sha256(repr(sorted(seeds.items())).encode()).hexdigest()


def is_135(key: tuple[str, str], value) -> bool:
    """Is this the constant's 135 value?"""
    if key in V135_SEEDS:
        return isinstance(value, dict) and seeds_sha256(value) == V135_SEEDS[key]
    return value == V135[key]


def pilot(controls, truths) -> list[tuple[str, str, str]]:
    """Declaration section 1's ten: the four controls, each tune's central and clipmean, one G18 pseudo-experiment and
    AR23's first statistical replica."""
    return ([("data", "control", c) for c in controls] + [(t, "central", "T") for t in truths]
            + [(t, "clipmean", "all") for t in truths] + [("g18", "toy", f"all_{TOY_SEEDS['g18'][0]}"),
                                                          ("ar23", "stat", "1")])


def yardstick(m: dict, path: Path | None, want: str, assembly: str):
    """``fd_1b_score.reported_matrix`` at 139, the yardstick of the checks before the bulk only (the gate and
    clipcheck; tier3-design, 2026-12-23): C_e + C_model + C_resp, which version 2's response file holds as
    ``C_total_resp``. Neither the fluctuation term nor the run-period term is in it (the declaration's section 1)."""
    def reported_matrix(s1: dict) -> np.ndarray:
        if path is None:
            raise Refusal("the yardstick needs the response file's path (--cresp)")
        raw = Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != want:
            raise Refusal(f"{path}: not the pinned response file")
        with np.load(io.BytesIO(raw), allow_pickle=False) as z:
            C, meta = np.asarray(z["C_total_resp"], float), json.loads(str(z["meta"]))
        if (meta.get("inputs_sha256") or {}).get("s1_assembly") != assembly:
            raise Refusal(f"{path}: the response file was not built on the pinned assembly")
        n = m["sa"].N_CELLS
        if C.shape != (n, n) or not np.all(np.isfinite(C)) or not np.array_equal(C, C.T) or np.any(np.diag(C) <= 0):
            raise Refusal(f"{path}: C_total_resp is not a finite symmetric {n} x {n} covariance")
        sys_only = C - s1["C_e"]
        if np.any(np.diag(sys_only) < 0):
            raise Refusal(f"{path}: C_total_resp is smaller than the assembly's C_e")
        return C
    return reported_matrix


def _refuser(what: str):
    def refuse(*a, **k):
        raise Refusal(what)
    return refuse


def table(m: dict, got: dict[str, str], cresp: Path | None) -> dict[tuple[str, str], object]:
    """Every replaced attribute and its value at 139. ``got``: the needed pins' digests."""
    ll5d, ll5d_b, toys = m["ll5d"], m["ll5d_b"], m["toys"]
    names = {t: m["mc"].TRUTHS[t] for t in ll5d.TRUTHS}
    ratios = {names[t]: got.get(f"ratio_{t}") for t in ll5d.TRUTHS}

    def committed_ratio_sha256(truth: str) -> str:
        if truth not in ratios:
            raise Refusal(f"{truth} is not one of this test's two truths")
        if ratios[truth] is None:
            raise Refusal(f"UNBOUND: this step did not bind {truth}'s ratio")
        return ratios[truth]

    code_135, clip_135 = ll5d.code_digests, ll5d_b.clipcheck

    def code_digests() -> dict:
        out = code_135()
        out["bind139.py"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        return out

    def clipcheck(a) -> dict:
        used = {t: {role: hashlib.sha256((Path(a.unfolds) / ll5d_b.product_name(t, role, item)).read_bytes()).hexdigest()
                    for role, item in (("central", "T"), ("clipmean", "all"))} for t in ll5d.TRUTHS}
        return dict(clip_135(a), definition="139", products_sha256=used, sigma="version 2's C_e + C_model + C_resp, without the fluctuation and run-period "
                                       "terms: a proxy for C_T, for the checks before the bulk only")

    report = (yardstick(m, cresp, got["cresp"], got["assembly"]) if {"cresp", "assembly"} <= set(got)
              else _refuser("UNBOUND: this step did not bind the yardstick"))
    refs = {}
    for c in m["ll5d_ctl"].REFERENCES:
        refs[c] = got.get(f"control_{c}")
    both = "the 135 step reads two readings; this test has one (read139.py)"
    return {
        ("ll5d", "READINGS"): READINGS, ("ll5d", "EVALUATIONS"): EVALUATIONS, ("ll5d", "TOY_SEEDS"): dict(TOY_SEEDS),
        ("ll5d", "STAT_SEED"): dict(STAT_SEED), ("ll5d", "NULL_SEED"): dict(NULL_SEED),
        ("ll5d", "CAL_SEED"): dict(CAL_SEED), ("ll5d", "code_digests"): code_digests,
        ("ll5d_b", "READINGS"): READINGS, ("ll5d_b", "EVALUATIONS"): EVALUATIONS,
        ("ll5d_b", "PILOT"): pilot(ll5d_b.CONTROLS, ll5d.TRUTHS), ("ll5d_b", "clipcheck"): clipcheck,
        ("ll5d_b", "null_step"): _refuser(both), ("ll5d_b", "readout"): _refuser(both),
        ("ll5d_b", "removal_control"): _refuser(both),
        ("sa", "INPUT_NPZ_SHA256"): got.get("input_npz", UNBOUND), ("sa", "BKG_SHA256"): got.get("bkg_dump", UNBOUND),
        ("sa", "CENTRAL_SHA256"): UNBOUND,
        ("fs", "S1_NPZ_SHA256"): got.get("assembly", UNBOUND), ("fs", "DATA_PRODUCT_SHA256"): UNBOUND,
        ("fs", "reported_matrix"): report,
        ("toys", "committed_ratio_sha256"): committed_ratio_sha256,
        ("ll5d_ctl", "REFERENCES"): refs,
    }


@contextlib.contextmanager
def bound(step: str, pins: dict | None = None, *, cresp: Path | None = None, controls: dict | None = None):
    """The 139 constants for one step of ``NEEDS``, restored on the way out. Yields a record for the step's receipt.

    ``controls``: for the step ``controls`` only, each control's reference path; its digest is the pin's."""
    if step not in NEEDS:
        raise Refusal(f"{step!r} is not a step of this test")
    pins = pins or read_pins()
    got = require(pins, NEEDS[step])
    m = modules()
    differ = [f"{k[0]}.{k[1]}" for k in KEYS_135 if not is_135(k, getattr(m[k[0]], k[1], _MISSING))]
    if differ:
        raise Refusal(f"these constants do not hold their 135 values before the binding: {differ}")
    new = table(m, got, cresp)
    if step == "controls":
        want = tuple(m["ll5d_ctl"].REFERENCES)
        if not isinstance(controls, dict) or set(controls) != set(want):
            raise Refusal(f"the controls need one reference path for each of {want}")
        new[("ll5d_ctl", "REFERENCES")] = {c: (str(Path(controls[c]).resolve()), got[f"control_{c}"]) for c in want}
    if not set(KEYS_135) <= set(new):
        raise Refusal("a 135 constant has no 139 value")
    before = {k: getattr(m[k[0]], k[1]) for k in new}
    try:
        for (mod, name), v in new.items():
            setattr(m[mod], name, v)
        left = [f"{k[0]}.{k[1]}" for k in KEYS_135 if is_135(k, getattr(m[k[0]], k[1]))]
        if left:
            raise Refusal(f"135 values are left after the binding: {left}")
        yield {"definition": "139", "declaration_sha256": DECLARATION_SHA256, "step": step, "pins_file_sha256": pins["sha256"],
               "pins": got, "bind139_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    finally:
        for (mod, name), v in before.items():
            setattr(m[mod], name, v)
