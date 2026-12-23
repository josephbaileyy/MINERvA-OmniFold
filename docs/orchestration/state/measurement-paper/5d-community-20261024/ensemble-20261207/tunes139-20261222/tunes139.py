#!/usr/bin/env python3
"""The two GENIE v3 tunes' (G18, AR23) truth ratios at DEF 139, from the committed 135 events (tunes139-20261222).

    tunes139.py --events <the 2026-12-17 copy's directory> --out <new directory>      (in root_6_28)

1. The nine copied files (events, sigma graphs, flux, the two 135 predictions and their records) are checked against the copy package's pins.
2. Two code trees are written under --out: the 135 converters (gencmpH139's def135/ where today's file
   differs, each checked against its 135 pin; gen_to_xsec5d.py must be the file the 135 record names) and this checkout's 139 ones.
3. Per tune, gen5d_v3.py convert at 135 must give the committed 135 arrays bit for bit. Only then is it run at 139, where
   only the available energy may move, and only downwards (a heavier pion mass is subtracted).
4. fd_f1_prep.py, unchanged, on step 2k's committed config-139.json gives each tune's ratio to GENIE CV at 139, as F1's was made.
Writes tunes139.json and out.sha256. Refuses an existing --out. Any failure stops everything after it.

NOT CHECKED: F1's own 135 ratio files are not reproduced (their other inputs are 135 files this step does not read).
MEASURES: two truths' reweights. CANNOT AUTHORIZE: an unfold, a coverage statement, anything else.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
ENS = HERE.parent
G = "3d-unfolding/genie"
EXTRA = (f"{G}/gen5d_v3.py", f"{G}/gen5d_flux_reweight.py")
PINS135 = ENS.parent / "fd/gencmp/INPUTS.sha256"
CONFIG = REPO / "docs/orchestration/state/v2-20261130/eavail139/binding-2k/config-139.json"
CONFIG_SHA = "85e5d561e5442948786d4c9d8d68b8ee7b849c76d77253fe4d842fcf474f907f"
TUNES = {"genie_v3_g18": "G18_10a_02_11b", "genie_v3_ar23": "AR23_20i_00_000"}
KEYS = ("xsec_flat", "sumw2_flat", "nevt_flat")
SHAPE, EAVAIL = (14, 16, 7, 7, 6), 2
MASS = {"135": "0.135", "139": "0.13957"}


class Stop(SystemExit):
    def __init__(self, msg):
        super().__init__(f"STOP {msg}")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""):
            h.update(b)
    return h.hexdigest()


def pins():
    """{file name: (bytes, sha256)} from the committed copy package, whose test holds each row to F1's own records."""
    text = (ENS.parent / "fd/f1-copy-20261215/f1_copy.py").read_text()
    rows = re.findall(r"^    \('(f1a|f1b3/gst|f1b3/gen5d)', '([\w.]+)', (\d+), '([0-9a-f]{64})'\),$", text, re.M)
    out = {n: (int(b), s) for _, n, b, s in rows}
    if len(rows) != 9 or len(out) != 9:
        raise Stop(f"{len(rows)} copied files in f1_copy.py, not 9")
    return out


def trees():
    """{'135'|'139': {path: bytes}}; the mass each tree subtracts is read from its own source."""
    t135 = {}
    for h, rel in re.findall(r"^([0-9a-f]{64})  \S+/s5p-20260926/gen5d/code/tree/(\S+\.py)$", PINS135.read_text(), re.M):
        p = ENS / "gencmpH139-20261222/def135" / f"{rel}.txt"
        t135[rel] = (p if p.is_file() else REPO / rel).read_bytes()
        if hashlib.sha256(t135[rel]).hexdigest() != h:
            raise Stop(f"{rel} is not the pinned 135 converter")
    if len(t135) != 12:
        raise Stop(f"{len(t135)} converters, not 12")
    extra = {f: (REPO / f).read_bytes() for f in EXTRA}
    t = {"135": {**t135, **extra}, "139": {**{f: (REPO / f).read_bytes() for f in t135}, **extra}}
    for d, files in t.items():
        got = re.findall(r"^MASS_PI_PM = (\S+)", files[f"{G}/genie_to_xsec3d.py"].decode(), re.M)
        if got != [MASS[d]]:
            raise Stop(f"the {d} tree's pion mass is {got}")
    return t


def recorded_converter(events, tune):
    meta = json.loads((events / f"{tune}_xsec5d.meta.json").read_text())
    return {Path(f["path"]).name: f["sha256"] for f in meta["code"]["files"]}["gen_to_xsec5d.py"]


def run(args):
    subprocess.run([sys.executable, "-B", *map(str, args)], check=True, cwd=os.environ.get("TMPDIR") or None)


def arrays(p):
    with np.load(p, allow_pickle=False) as z:
        a = {k: np.asarray(z[k]) for k in KEYS}
        meta = json.loads(str(z["meta_json"]))
    if any(v.shape != (int(np.prod(SHAPE)),) or not np.isfinite(v).all() for v in a.values()):
        raise Stop(f"{p}: an array has the wrong size or a non-finite value")
    return a, meta


def same(got, want, what):
    bad = [k for k in KEYS if got[k].dtype != want[k].dtype or not np.array_equal(got[k], want[k])]
    if bad:
        raise Stop(f"{what}: {bad} are not the committed 135 arrays")


def only_eavail_moved(a135, a139, what):
    """The least number of events that changed E_avail bin. Every other axis keeps its counts, and events only move down."""
    x, y = (np.asarray(a["nevt_flat"], float).reshape(SHAPE) for a in (a135, a139))
    if not np.array_equal(x.sum(EAVAIL), y.sum(EAVAIL)):
        raise Stop(f"{what}: counts changed outside the available energy")
    up = np.cumsum(y, EAVAIL) - np.cumsum(x, EAVAIL)
    if (up < 0).any():
        raise Stop(f"{what}: events moved up in available energy")
    n = int(np.abs(x - y).sum() / 2)
    if not n:
        raise Stop(f"{what}: nothing moved, so this is not a 139 conversion")
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--events", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists():
        raise Stop(f"{a.out} exists")
    if sha(CONFIG) != CONFIG_SHA:
        raise Stop("config-139.json is not the pinned one")
    P, T = pins(), trees()
    for n, (size, s) in P.items():
        f = a.events / n
        if not f.is_file() or f.stat().st_size != size or sha(f) != s:
            raise Stop(f"{f} is missing or not the pinned file")
    for t in TUNES:
        if hashlib.sha256(T["135"][f"{G}/gen_to_xsec5d.py"]).hexdigest() != recorded_converter(a.events, t):
            raise Stop(f"{t}: the 135 converter is not the one its record names")
    print(f"INPUTS OK {len(P)} files", flush=True)
    a.out.mkdir(parents=True)
    out = a.out.resolve()
    for d, files in T.items():
        for rel, body in files.items():
            p = out / f"tree{d}" / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(body)
    rec = {"schema": "tunes139/1", "label": "PRELIMINARY (not released): DEF 139 truth ratios", "tunes": {},
           "config_139_sha256": CONFIG_SHA, "inputs": {n: s for n, (_, s) in P.items()}}
    preds = []
    for t, tune in TUNES.items():
        got = {}
        for d in ("135", "139"):
            o = out / f"gen5d{d}/{t}_xsec5d.npz"
            run([out / f"tree{d}/{G}/gen5d_v3.py", "convert", "--tune", tune, "--gst", a.events.resolve() / f"{t}_ALL.gst.root",
                 "--graphs", a.events.resolve() / f"graphs_{tune}.root", "--flux", a.events.resolve() / "flux_phi_t_0_100.root", "--out", o])
            got[d], meta = arrays(o)
            if meta["generator"] != f"genie_v3_{tune}" or not meta["sampling_test"]["pass"]:
                raise Stop(f"{o}: another tune, or its sampling test failed")
            if d == "135":
                same(got[d], arrays(a.events / f"{t}_xsec5d.npz")[0], t)
                print(f"135 {t} OK: bit for bit the committed prediction", flush=True)
        n = only_eavail_moved(got["135"], got["139"], t)
        rec["tunes"][t] = {"npz_139_sha256": sha(o), "events_in_grid": int(got["139"]["nevt_flat"].sum()), "least_events_moved_in_eavail": n}
        print(f"139 {t} OK: only E_avail moved, downwards", flush=True)
        preds += ["--pred", f"{t}={o}={sha(o)}"]
    run([REPO / "nd-unfolding/fd_f1_prep.py", "--pvl-config", CONFIG, *preds, "--out", out / "prep"])
    base, used = json.loads(CONFIG.read_text()), json.loads((out / "prep/config-f1.json").read_text())
    if any(used[k] != base[k] for k in ("rungs", "reference", "ratio", "eavail_definition")) or set(used["vertices"]) != set(TUNES):
        raise Stop("the ratios were not made from config-139.json and these two tunes")
    for t in TUNES:
        r = json.loads((out / f"prep/bridged/{t}.json").read_text())["shape_ratio"]
        if len(r) != int(np.prod(SHAPE)) or not all(np.isfinite(r)) or min(r) <= 0:
            raise Stop(f"{t}: the ratio is not {np.prod(SHAPE)} finite positive values")
        rec["tunes"][t].update(ratio_sha256=sha(out / f"prep/ratios/L-5D-PV/{t}.json"), bridged_sha256=sha(out / f"prep/bridged/{t}.json"))
    (out / "tunes139.json").write_text(json.dumps(rec, indent=1) + "\n")
    files = sorted(p for d in ("gen5d135", "gen5d139", "prep") for p in (out / d).rglob("*") if p.is_file()) + [out / "tunes139.json"]
    (out / "out.sha256").write_text("".join(f"{sha(p)}  {p.relative_to(out)}\n" for p in files))
    print(f"TUNES139 OK {len(files)} files", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
