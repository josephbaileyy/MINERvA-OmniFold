#!/usr/bin/env python3
"""laterals139 stage 1: the rebind table (ten laterals and three run periods), generated from committed records only.

    python3 -I make_rebind_table.py --repo <checkout> --commit <40-hex main commit> --out tables

The laterals' DEF 139 inputs are binding 2's ten `lat_<E>_v2.npz` (EAVAIL139-BINDING-2.md section 1). Each one's
background dump, `lat_<E>_bkg.npz`, is still paired with the 135 dump the patch was made from (its meta.npz_sha256),
so every s5p_numerics pin would refuse it. Stage 1 re-pairs each background with binding-u1's
`eavail139_bkg_rebind.py`, the blob U-B executed (config-ub-lane*.json `code`, 2398410e), arrays byte-identical.
Its output's sha256 cannot be known before it runs (np.savez_compressed writes zip timestamps), so stage 2 pins each
rebound background from stage 1's FETCH, never a prediction (the director, 2026-12-15).

Every value comes from a file committed at --commit (`git show <commit>:<path>`):
- per endpoint, the binding-2 job record that made it (steps.json, pinned here by sha256): the consumed 135 dump
  (consume-npz: sha256 equal to its read-back, read back by us), the consumed background (consume-bkg, likewise),
  C-NULL (cnull: the dump's sha256 equal to its expectation), the patch (rc 0);
- the 135 dump's sha256 must also be the laterals' 135 task line's --expect-npz-sha256 (state/s5p/s3-latunfold-tasks.tsv
  lines 2-11): the very dumps the 135 laterals class unfolded;
- the kept v2 npz: for the eight bands that passed C-EXACT, the job's own SHA256SUMS row, with the job's C-EXACT and
  check steps at rc 0 (prod: the driver's RESULT ok line; BeamAngleX_1: pilot 2, COMPLETED 0:0); for the two MINOS
  bands (C-EXACT DIFFER, ERRATUM section 10.11), the release ledger's LAST row for the band (RELEASED) and the
  release-phase pins-check record that verified that same file at that same sha256 (MINOS_1: the release job,
  MINOS_0: its rerun);
- the three run periods PA, PB, PC (the director's option A, 2026-12-16: U-B re-paired only ALL, so the 33 period
  members need these three backgrounds re-paired too): every pin comes from U-B lane 0's job record (fetch-20261213-ub,
  steps.json pinned here): the verify rows of the patched b5_<P>_v2.npz, the 135 dump lat_<P>.npz and its background
  lat_<P>_bkg.npz (each sha256 equal to its expectation); those three digests must be the ones U-B's own check_v2 step
  for the period was given (config-ub-lane0.json rerun-check_<P>: --patched, --source-sha256, --lat-bkg-sha256) and
  that step must be rc 0; the 135 dump and background must be the 135 period class's (fd/receipts-ct/5b/run/inputs/
  check_<P>.json lat_npz, lat_bkg); and the U-B fetch must be a PASS (rc 0, job COMPLETED 0:0, no STOP line, lane 0's
  evidence and SHA256SUMS checks OK);
- the rebind tool: its blob at --commit must be the digest every U-B config records for it;
- the fence: no path stage 1 reads or writes lies under one of the 36 cov2d protected paths.

Writes `<out>/rebind139.json` (schema `ensemble-rebind139/1`); refuses, writing nothing, on any mismatch.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import shlex
import sys
from pathlib import Path

HERE_DIR = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("make_pilot_tables", HERE_DIR.parent / "pilot-20261208" / "make_pilot_tables.py")
mpt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mpt)
Refused = mpt.Refused

SCHEMA = "ensemble-rebind139/1"
HERE = f"{mpt.ENS}/laterals139-rebind-20261215"
B2 = "docs/orchestration/state/v2-20261130/eavail139/binding2/receipts"
PROD = f"{B2}/prod-fetchend-20261210T235317Z"
PILOT2 = f"{B2}/pilot2-fetch-20261210T161657Z"
RELEASE = f"{B2}/release-fetch-20261211T102940Z"
RERUN = f"{B2}/rerun-fetch-20261211T154408Z"
LEDGER = f"{B2}/release-ledger.txt"
LATUNF = "docs/orchestration/state/s5p/s3-latunfold-tasks.tsv"
LATUNF_LINES = range(2, 12)
PS = "/pscratch/sd/j/josephrb"
DUMPS = f"{PS}/ensemble-latredump-20261209/dump/dumps"          # what binding 2 consumed (latredump run 1's dumps)
UB = "docs/orchestration/state/v2-20261130/eavail139/binding-u1"
TOOL = f"{UB}/eavail139_bkg_rebind.py"
TOOL_SHA = "2398410e6d29c8b282540e1694f581fea63de8fc8da2155b450ba6001c861207"
UB_DEPLOY_TOOL = f"{PS}/eav139-u1b/deploy/{TOOL}"
UB_CONFIGS = tuple(f"{UB}/config-ub-lane{n}.json" for n in range(8))
LATERALS = tuple(f"{a}_{s}" for a in ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA",
                                      "Muon_Energy_MINOS") for s in (0, 1))
PERIODS = ("PA", "PB", "PC")
ENDPOINTS = LATERALS + PERIODS
UB_FETCH = f"{UB}/receipts/fetch-20261213-ub"
UB_JOB = "63090886"
UB_STEPS0 = f"{UB_FETCH}/out/lane0/out/steps.json"
UB_STEPS0_SHA = "a212232679255e683d1da66e368ea9547d8c8df66d04211f53ffe3d1500632e5"
UB_CONFIG0 = f"{UB}/config-ub-lane0.json"
CT5B_INPUTS = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ct/5b/run/inputs"
CT5B_DUMPS = f"{PS}/fd-ct-5b-20261030/dumps"
B5_OUT = f"{PS}/eav139-b3-p3/b5/out"
MINOS = {"Muon_Energy_MINOS_0": RERUN, "Muon_Energy_MINOS_1": RELEASE}
#: each endpoint's job record (fetch dir, pscratch namespace) and its steps.json, pinned
JOBS = {E: (PILOT2 if E == "BeamAngleX_1" else PROD, f"{PS}/eav139-b2-{'pilot2' if E == 'BeamAngleX_1' else 'prod'}")
        for E in LATERALS}
STEPS_SHA = {
    "BeamAngleX_0": "c0093d8209b8f5b70b38d2da3332c0255f9c889ae3319f4165ef9de82f100dde",
    "BeamAngleX_1": "f24789d8f188144f4d3013bf78e58b0ba89bf5a23a46ffd07e02d23d8e726646",
    "BeamAngleY_0": "c8bf3608ba35c27e205e05847f45ac84cf716b06e40f6845cc511142c360f1d0",
    "BeamAngleY_1": "5efef3a7de229a39a06f00e132e8396a88bb41c56a589f3cb109eed9613cc2bc",
    "MuonResolution_0": "45a44dfa91bf32d87b9ddba153b2e7cad90faa0dd92da575f4f6c5e289059ab1",
    "MuonResolution_1": "fe05b287dd9fc5472c825fac07796a845273e2eb836538bc2c806f1e2fb6c1b0",
    "Muon_Energy_MINERvA_0": "3430d6f9c8cadbeabe1ef5e8c66cd2d7af2eea4589e8da4a8a43df256d849251",
    "Muon_Energy_MINERvA_1": "8e56bb541e97b0fdc725e5fd6c1123807f095a9cdfc9bf387ecf5e3749828246",
    "Muon_Energy_MINOS_0": "f7095142f33ef23064eb3c2801a74998d1762f8d6ec22d08cad7e2df241b7c99",
    "Muon_Energy_MINOS_1": "dda7bce8732d6954c8e6c683efac3475f45c15465432006c23cd9578d5fdeee2",
}
HEX64 = re.compile(r"[0-9a-f]{64}")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def steps(repo, commit, E) -> dict[str, dict]:
    raw = mpt.show(repo, commit, f"{JOBS[E][0]}/out/{E}/out/steps.json", binary=True)
    if sha(raw) != STEPS_SHA[E]:
        raise Refused(f"{E}: steps.json is {sha(raw)}, not the pinned {STEPS_SHA[E]}")
    rows = json.loads(raw)
    if not isinstance(rows, list) or not all(isinstance(s, dict) and isinstance(s.get("step"), str) for s in rows):
        raise Refused(f"{E}: steps.json is not a list of step objects")
    names = [s["step"] for s in rows]
    if len(set(names)) != len(names):
        raise Refused(f"{E}: steps.json repeats a step")
    return {s["step"]: s for s in rows}


def consumed(st: dict, E: str, kind: str, src: str) -> str:
    s = st.get(f"consume-{kind}-{E}")
    if not (isinstance(s, dict) and s.get("kind") == "consume" and s.get("source") == src
            and HEX64.fullmatch(str(s.get("sha256"))) and s.get("readback_sha256") == s.get("sha256")
            and s.get("readback_is_ours") is True):
        raise Refused(f"{E}: consume-{kind} is not a read-back copy of {src}")
    return s["sha256"]


def latunf_expect(repo, commit) -> dict[str, str]:
    """{endpoint: --expect-npz-sha256} of the laterals' 135 task lines (the 135 laterals class's inputs)."""
    lines = mpt.show(repo, commit, LATUNF).splitlines()
    out = {}
    for n in LATUNF_LINES:
        toks = shlex.split(lines[n - 1])
        m = re.fullmatch(r"latunf_([A-Za-z_]+_[01])", toks[0])
        if m is None or m.group(1) in out or toks[1] != "s5p_numerics.py":
            raise Refused(f"{LATUNF}:{n} is not one lateral s5p_numerics line")
        if any(x.startswith("--expect-npz-sha256=") for x in toks):          # read 1: the other spelling refuses
            raise Refused(f"{LATUNF}:{n} spells --expect-npz-sha256 with '='")
        out[m.group(1)] = mpt.option(toks[2:], "--expect-npz-sha256")       # exactly once (mpt.option)
    if set(out) != set(LATERALS):
        raise Refused(f"{LATUNF}:2-11 name {sorted(out)}, not the ten lateral endpoints")
    return out


def sums(repo, commit, E) -> dict[str, str]:
    out = {}
    for line in mpt.show(repo, commit, f"{JOBS[E][0]}/out/{E}/out/SHA256SUMS").splitlines():
        f = line.split()
        if len(f) != 2 or not HEX64.fullmatch(f[0]) or f[1] in out:
            raise Refused(f"{E}: a malformed or repeated SHA256SUMS line {line!r}")
        out[f[1]] = f[0]
    return out


def ledger(repo, commit) -> dict[str, list]:
    """{band: [state, kept-v2 sha256]} of each band's LAST release-ledger row (the ledger is append-only)."""
    out = {}
    for line in mpt.show(repo, commit, LEDGER).splitlines():
        if not line or line.startswith("#"):
            continue
        f = line.split()
        if len(f) < 3 or f[1] not in ("RELEASED", "WITHHELD") or not HEX64.fullmatch(f[2]):
            raise Refused(f"{LEDGER}: a malformed row {line!r}")
        out[f[0]] = [f[1], f[2]]
    return out


def kept_v2(repo, commit, E, st, v2_path) -> str:
    if E in MINOS:
        state = ledger(repo, commit).get(E)
        if state is None or state[0] != "RELEASED":
            raise Refused(f"{E}: the release ledger's last row is {state}, not RELEASED")
        ce = st.get(f"cexact-{E}")
        if not (isinstance(ce, dict) and ce.get("rc") == 3):
            raise Refused(f"{E}: its C-EXACT is not the recorded DIFFER (rc 3) that the section 10.11 erratum releases")
        pins = json.loads(mpt.show(repo, commit, f"{MINOS[E]}/out/{E}/out/pins-check.json"))
        if pins != {v2_path: state[1]}:
            raise Refused(f"{E}: the release-phase pins-check is not exactly {v2_path} at the ledger's {state[1]}")
        return state[1]
    for k in (f"cexact-{E}", "check"):
        if not (isinstance(st.get(k), dict) and st[k].get("rc") == 0):
            raise Refused(f"{E}: its {k} step is not rc 0")
    if JOBS[E][0] == PROD:
        log = mpt.show(repo, commit, f"{PROD}/out/driver-config-prod-{E}.log").splitlines()
        res = [l for l in log if l.startswith("RESULT ")]               # read 1: ONE unambiguous result
        if len(res) != 1 or not res[0].startswith(f"RESULT ok verify-{E} "):
            raise Refused(f"{E}: the prod driver log has no RESULT ok line (or more than one RESULT line)")
    else:
        rows = mpt.show(repo, commit, f"{PILOT2}/sacct-job.txt").strip().splitlines()
        job = rows[0].split("|") if len(rows) == 1 else []              # read 1: ONE well-formed record
        if len(job) < 4 or not job[0].isdigit() or job[1:4] != ["eav139_b2pil", "COMPLETED", "0:0"]:
            raise Refused(f"{E}: pilot 2's job is not eav139_b2pil COMPLETED 0:0: {job[:4]}")
    return sums(repo, commit, E)[f"lat_{E}_v2.npz"]


def tool(repo, commit) -> dict:
    raw = mpt.show(repo, commit, TOOL, binary=True)
    if sha(raw) != TOOL_SHA:
        raise Refused(f"{TOOL} at {commit} is {sha(raw)}, not U-B's {TOOL_SHA}")
    for cfg in UB_CONFIGS:
        code = json.loads(mpt.show(repo, commit, cfg)).get("code")
        if not isinstance(code, dict) or code.get(UB_DEPLOY_TOOL) != TOOL_SHA:
            raise Refused(f"{cfg}: U-B's code record does not name {UB_DEPLOY_TOOL} at {TOOL_SHA}")
    return {"path": TOOL, "sha256": TOOL_SHA, "ub_configs": list(UB_CONFIGS)}


def ub_fetch_pass(repo, commit) -> None:
    """U-B's fetch is a PASS on lane 0: rc 0, job COMPLETED 0:0, no STOP line, lane 0's evidence and sums OK."""
    if mpt.show(repo, commit, f"{UB_FETCH}/rc.txt") != "0\n":
        raise Refused(f"{UB_FETCH}/rc.txt is not 0")
    acct = mpt.show(repo, commit, f"{UB_FETCH}/sacct-job.txt").strip().splitlines()
    ubjob = acct[0].split("|") if len(acct) == 1 else []
    if ubjob[:4] != [UB_JOB, "eav139_u1b", "COMPLETED", "0:0"]:
        raise Refused(f"U-B's job is not {UB_JOB} eav139_u1b COMPLETED 0:0: {ubjob[:4]}")
    if mpt.show(repo, commit, f"{UB_FETCH}/STOP-LINES.txt") != "":
        raise Refused(f"{UB_FETCH}/STOP-LINES.txt is not empty")
    if mpt.show(repo, commit, f"{UB_FETCH}/evidence-lane0.txt") != "EVIDENCE OK\n":
        raise Refused("U-B lane 0: its evidence is not exactly EVIDENCE OK")
    if not re.fullmatch(r"SUMS OK \([0-9]+ verified\)\n", mpt.show(repo, commit, f"{UB_FETCH}/sums-check-lane0.txt")):
        raise Refused("U-B lane 0: its SHA256SUMS check is not OK")


def ub_steps0(repo, commit) -> list[dict]:
    raw = mpt.show(repo, commit, UB_STEPS0, binary=True)
    if sha(raw) != UB_STEPS0_SHA:
        raise Refused(f"{UB_STEPS0} is {sha(raw)}, not the pinned {UB_STEPS0_SHA}")
    rows = json.loads(raw)
    if not isinstance(rows, list) or not all(isinstance(s, dict) and isinstance(s.get("step"), str) for s in rows):
        raise Refused(f"{UB_STEPS0} is not a list of step objects")
    if len({s["step"] for s in rows}) != len(rows):
        raise Refused(f"{UB_STEPS0} repeats a step")
    return rows


def ub_verified(rows, path) -> str:
    """The sha256 of U-B lane 0's ONE verify row for ``path``, which must equal its expectation."""
    v = [s for s in rows if s.get("kind") == "verify" and s.get("path") == path]
    if len(v) != 1 or not HEX64.fullmatch(str(v[0].get("sha256"))) or v[0].get("sha256") != v[0].get("expect"):
        raise Refused(f"U-B lane 0 verifies {path} {len(v)} time(s), or not at its expectation")
    return v[0]["sha256"]


def period_row(repo, commit, P, rows, config) -> dict:
    src_path, bkg_path, v2_path = f"{CT5B_DUMPS}/lat_{P}.npz", f"{CT5B_DUMPS}/lat_{P}_bkg.npz", f"{B5_OUT}/b5_{P}_v2.npz"
    src, bkg, v2 = (ub_verified(rows, x) for x in (src_path, bkg_path, v2_path))
    chk = [s for s in rows if s.get("step") == f"rerun-check_{P}"]
    if len(chk) != 1 or chk[0].get("kind") != "rerun" or chk[0].get("rc") != 0:
        raise Refused(f"{P}: U-B's check_v2 step rerun-check_{P} is not one rc-0 rerun")
    st = [s for s in config.get("steps") or [] if s.get("name") == f"rerun-check_{P}"]
    argv = list(st[0].get("argv") or []) if len(st) == 1 else []
    if (mpt.option(argv, "--patched"), mpt.option(argv, "--source"), mpt.option(argv, "--lat-bkg"),
            mpt.option(argv, "--source-sha256"), mpt.option(argv, "--lat-bkg-sha256")) != (v2_path, src_path, bkg_path, src, bkg):
        raise Refused(f"{P}: U-B's rerun-check_{P} argv was not given these three inputs at these digests")
    ct = json.loads(mpt.show(repo, commit, f"{CT5B_INPUTS}/check_{P}.json"))
    files = ct.get("files") if isinstance(ct, dict) else None
    if ct.get("period") != P or not isinstance(files, dict) \
            or files.get("lat_npz") != [src_path, src] or files.get("lat_bkg") != [bkg_path, bkg]:
        raise Refused(f"{P}: the 135 period receipt check_{P}.json does not hold lat_{P}.npz and its background at these digests")
    return {"endpoint": P, "receipt": UB_STEPS0, "steps_sha256": UB_STEPS0_SHA, "source_sha256": src,
            "bkg": {"path": bkg_path, "sha256": bkg}, "patched": {"path": v2_path, "sha256": v2},
            "out": f"{P}/lat_{P}_bkg.npz"}


def build(repo, commit) -> dict:
    roots = mpt.fence(repo, commit)
    expect = latunf_expect(repo, commit)
    rows = []
    for E in LATERALS:
        fetch, ns = JOBS[E]
        out = f"{ns}/{E}/out"
        st = steps(repo, commit, E)
        src = consumed(st, E, "npz", f"{DUMPS}/lat_{E}.npz")
        bkg = consumed(st, E, "bkg", f"{DUMPS}/lat_{E}_bkg.npz")
        cn = st.get(f"cnull-{E}")
        if not (isinstance(cn, dict) and cn.get("sha256") == cn.get("expect") == src):
            raise Refused(f"{E}: its C-NULL does not pass on the consumed dump {src}")
        if src != expect[E]:
            raise Refused(f"{E}: the consumed dump {src} is not the 135 task line's {expect[E]}")
        if not (isinstance(st.get(f"patch-{E}"), dict) and st[f"patch-{E}"].get("rc") == 0):
            raise Refused(f"{E}: its patch step is not rc 0")
        v2_path = f"{out}/lat_{E}_v2.npz"
        v2 = kept_v2(repo, commit, E, st, v2_path)
        if E not in MINOS:
            s = sums(repo, commit, E)
            if (s.get(f"lat_{E}.npz"), s.get(f"lat_{E}_bkg.npz")) != (src, bkg):
                raise Refused(f"{E}: the job's SHA256SUMS does not hold the consumed dump and background")
        row = {"endpoint": E, "receipt": f"{fetch}/out/{E}/out/steps.json", "steps_sha256": STEPS_SHA[E],
               "source_sha256": src,
               "bkg": {"path": f"{out}/lat_{E}_bkg.npz", "sha256": bkg},
               "patched": {"path": v2_path, "sha256": v2},
               "out": f"{E}/lat_{E}_bkg.npz"}
        for p in (row["bkg"]["path"], v2_path, out):
            if mpt.fenced(p, roots):
                raise Refused(f"{E}: {p} lies under a cov2d protected path")
        rows.append(row)
    ub_fetch_pass(repo, commit)
    ub_rows, config = ub_steps0(repo, commit), json.loads(mpt.show(repo, commit, UB_CONFIG0))
    for P in PERIODS:
        row = period_row(repo, commit, P, ub_rows, config)
        for q in (row["bkg"]["path"], row["patched"]["path"]):
            if mpt.fenced(q, roots):
                raise Refused(f"{P}: {q} lies under a cov2d protected path")
        rows.append(row)
    if len({r["patched"]["sha256"] for r in rows}) != len(rows) or len({r["bkg"]["sha256"] for r in rows}) != len(rows):
        raise Refused("two endpoints share an input digest")
    return {"schema": SCHEMA, "commit": commit, "tool": tool(repo, commit),
            "fence": {"path": mpt.FENCE, "sha256": mpt.FENCE_SHA},
            "latunf": {"path": LATUNF, "lines": [LATUNF_LINES.start, LATUNF_LINES.stop - 1]},
            "periods": {"ub_steps": UB_STEPS0, "ub_config": UB_CONFIG0, "ct5b_inputs": CT5B_INPUTS},
            "endpoints": rows}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", a.commit):
        raise SystemExit(f"REFUSED: {a.commit} is not a 40-hex commit")
    target = a.out / "rebind139.json"
    if target.exists():
        raise SystemExit(f"REFUSED: {target} exists")
    try:
        table = build(a.repo, a.commit)
    except Refused as exc:
        raise SystemExit(f"REFUSED: {exc}")
    data = json.dumps(table, indent=1, sort_keys=True) + "\n"
    a.out.mkdir(parents=True, exist_ok=True)
    with open(target, "x") as fh:
        fh.write(data)
    print(f"{sha(data.encode())}  {target}  endpoints={len(table['endpoints'])}")


if __name__ == "__main__":
    sys.exit(main())
