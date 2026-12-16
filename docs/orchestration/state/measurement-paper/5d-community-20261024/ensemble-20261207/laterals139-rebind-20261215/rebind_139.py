#!/usr/bin/env python3
"""laterals139 stage 1: the job driver. Two passes, each refusing (exit 2) before it writes anything wrong:

    rebind_139.py --pass preflight --wrapper W --table T:SHA --root PW/out     (login; lstat only, no input is opened)
    rebind_139.py --pass run       --wrapper W --table T:SHA --root PW/out     (the GPU job)

Both: the table is the committed one (its sha256, schema ensemble-rebind139/1, thirteen endpoints (ten laterals, then the run periods PA, PB, PC), each field well formed),
the rebind tool in the wrapper clone is the table's U-B blob (2398410e), and no path read or written lies under one of
the fence's 36 cov2d protected paths. preflight then lstats each input (a regular file with one link, every component
below / not a symlink) and requires ROOT to be absent. run makes ROOT (exclusive), then per endpoint, in table order:
- runs `python3 -I -B <W>/<tool> --bkg B --bkg-sha256 S1 --patched V --patched-sha256 S2 --source-sha256 S0
  --out ROOT/<E>/lat_<E>_bkg.npz` (the tool reads each input once through an O_NOFOLLOW fd at its pin and re-reads
  its output's arrays bit for bit; see its docstring), stdout and stderr to ROOT/<E>/rebind.{out,err};
- requires rc 0 and the tool's one JSON line to name exactly this endpoint's inputs and output;
- before the tool runs, re-checks at compute what preflight checked on the login (read 1): every input and the
  output's directory chain is plain (no symlink component, inputs one-link regular files), and the background it
  reads is read ONCE by the driver at its pin;
- reads the output ONCE and judges those bytes only: their sha256 must be the tool's out_sha256; they must hold
  exactly bkg_reco, bkg_w, bkg_nd and meta; the three arrays must equal the pinned background's (dtype, shape, bytes);
  and the meta must be EXACTLY the background's meta with npz_sha256 = the patched npz, eavail139_rebound_from = the
  background and eavail139_rebind_code_sha256 = the tool blob;
- writes ROOT/records/<E>.json.
The first failure stops the pass (later endpoints are not run). On success ROOT/SHA256SUMS lists the thirteen outputs
(paths relative to ROOT) and ROOT/run.json is written LAST with verdict PASS (written to run.json.partial and
published by link, so a reader never sees a partial run.json), with the interpreter, numpy and zlib versions. Stage 2 pins each output from the
fetched SHA256SUMS and run.json, never from a prediction (np.savez_compressed writes zip timestamps).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import stat
import subprocess
import sys
import time
import zlib
from pathlib import Path

SCHEMA = "ensemble-rebind139/1"
RUN_SCHEMA = "ensemble-rebind139-run/1"
TOOL = "docs/orchestration/state/v2-20261130/eavail139/binding-u1/eavail139_bkg_rebind.py"
TOOL_SHA = "2398410e6d29c8b282540e1694f581fea63de8fc8da2155b450ba6001c861207"
FENCE = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126/production-config.ready.json"
FENCE_SHA = "f92d034df0db5bf487f689b0efc1eb8862396303647fa1172ad5e6eaa3f4c47a"
LATERALS = tuple(f"{a}_{s}" for a in ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA",
                                      "Muon_Energy_MINOS") for s in (0, 1))
PERIODS = ("PA", "PB", "PC")                 # the run periods (the director's option A, 2026-12-16)
ENDPOINTS = LATERALS + PERIODS


def patched_name(E: str) -> str:
    """The patched npz's file name: binding 2's lat_<E>_v2.npz for a lateral, P rev 3's b5_<P>_v2.npz for a period."""
    return f"b5_{E}_v2.npz" if E in PERIODS else f"lat_{E}_v2.npz"
PS = "/pscratch/sd/j/josephrb/"
KEYS = ["bkg_reco", "bkg_nd", "bkg_w", "meta"]
HEX64 = re.compile(r"[0-9a-f]{64}")
#: the period rows, exactly as make_rebind_table admits them from U-B lane 0's pinned steps.json (README, "The run
#: periods"); the table's pin alone would let a coherently wrong, repinned period row through
_UB0 = "docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-20261213-ub/out/lane0/out/steps.json"
PERIOD_ROWS = {
    "PA": {"endpoint": "PA", "receipt": _UB0,
           "steps_sha256": "a212232679255e683d1da66e368ea9547d8c8df66d04211f53ffe3d1500632e5",
           "source_sha256": "b4e9704a00a454c2f41fe1b7804f8ced97679d04aebfeb917ae3a57d7bb7c4a3",
           "bkg": {"path": "/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/lat_PA_bkg.npz",
                   "sha256": "5742f52b42b3d215711602bc1a12703c924544d3f98eacb0908b38917fb54cc8"},
           "patched": {"path": "/pscratch/sd/j/josephrb/eav139-b3-p3/b5/out/b5_PA_v2.npz",
                       "sha256": "481518587f4e29c8a07af6245452f8f92560b14e12b65a6a42415076e3114263"},
           "out": "PA/lat_PA_bkg.npz"},
    "PB": {"endpoint": "PB", "receipt": _UB0,
           "steps_sha256": "a212232679255e683d1da66e368ea9547d8c8df66d04211f53ffe3d1500632e5",
           "source_sha256": "33c6f685e8bcace223953b0af11cab92fce7c89fbff82a5ae553bf98e078e09f",
           "bkg": {"path": "/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/lat_PB_bkg.npz",
                   "sha256": "842622acf2b399205f189e0ba3605cfac4ddcd889ecd081212115289a54736ca"},
           "patched": {"path": "/pscratch/sd/j/josephrb/eav139-b3-p3/b5/out/b5_PB_v2.npz",
                       "sha256": "30577b0c42cc862406f53806c9428642fb9767070e93edadbf2899fb10f622b9"},
           "out": "PB/lat_PB_bkg.npz"},
    "PC": {"endpoint": "PC", "receipt": _UB0,
           "steps_sha256": "a212232679255e683d1da66e368ea9547d8c8df66d04211f53ffe3d1500632e5",
           "source_sha256": "1ba4f4fe331f6d5565725114c53992b99507648731d00fb8534fe487a61b7eb2",
           "bkg": {"path": "/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/lat_PC_bkg.npz",
                   "sha256": "69c3114448d8e69dbe30915cbae3b98cb5aeb852e125018ed787af52e607e6d5"},
           "patched": {"path": "/pscratch/sd/j/josephrb/eav139-b3-p3/b5/out/b5_PC_v2.npz",
                       "sha256": "69764378107e187db7821f3087ffe7274a4fc157ad317b8499353cea550a5736"},
           "out": "PC/lat_PC_bkg.npz"},
}
TOOL_WALL_S = 600


class Refused(Exception):
    pass


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def plain_dir(p: str) -> None:
    """every component of an absolute directory path below / is a real directory (no symlink)"""
    if not p.startswith("/") or "//" in p or any(c in (".", "..") for c in p.split("/")):
        raise Refused(f"{p} is not a plain absolute path")
    cur = ""
    for part in p.split("/")[1:]:
        cur += "/" + part
        try:
            st = os.lstat(cur)
        except OSError as e:
            raise Refused(f"{cur}: {e}") from None
        if not stat.S_ISDIR(st.st_mode):
            raise Refused(f"{cur} is not a directory (a link?)")


def read_pinned(p: str, want: str) -> bytes:
    """one O_NOFOLLOW read of a plain one-link regular file at its pin (the tool reads its inputs the same way)"""
    plain_path(p)
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as e:
        raise Refused(f"{p}: {e}") from None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            raise Refused(f"{p} is not a regular file with one link")
        chunks = []
        while True:
            b = os.read(fd, 1 << 22)
            if not b:
                break
            chunks.append(b)
    finally:
        os.close(fd)
    data = b"".join(chunks)
    if hashlib.sha256(data).hexdigest() != want:
        raise Refused(f"{p} is {hashlib.sha256(data).hexdigest()}, not its pinned {want}")
    return data


def plain_path(p: str) -> None:
    """every component of an absolute path below / is a real directory or, last, a regular one-link file"""
    if not p.startswith("/") or "//" in p or any(c in (".", "..") for c in p.split("/")):
        raise Refused(f"{p} is not a plain absolute path")
    parts = p.split("/")[1:]
    cur = ""
    for i, part in enumerate(parts):
        cur += "/" + part
        try:
            st = os.lstat(cur)
        except OSError as e:
            raise Refused(f"{cur}: {e}") from None
        if i < len(parts) - 1:
            if not stat.S_ISDIR(st.st_mode):
                raise Refused(f"{cur} is not a directory (a link?)")
        elif not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            raise Refused(f"{cur} is not a regular file with one link")


def fence_roots(wrapper: Path) -> list[str]:
    raw = (wrapper / FENCE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != FENCE_SHA:
        raise Refused(f"{FENCE} is not the pinned fence")
    roots = json.loads(raw)["cov2d_protected_paths"]
    if len(roots) != 36:
        raise Refused(f"the fence lists {len(roots)} protected paths, not 36")
    return [r.rstrip("/") for r in roots]


def fenced(path: str, roots: list[str]) -> bool:
    path = path.rstrip("/")
    return any(path == r or path.startswith(r + "/") for r in roots)


def load_table(spec: str) -> tuple[dict, str]:
    path, _, want = spec.rpartition(":")
    if not path or not HEX64.fullmatch(want):
        raise Refused("--table is not <path>:<sha256>")
    try:
        raw = Path(path).read_bytes()
    except OSError as e:
        raise Refused(f"{path}: {e}") from None
    if hashlib.sha256(raw).hexdigest() != want:
        raise Refused(f"{path} is not the pinned table {want}")
    try:
        t = json.loads(raw)
    except ValueError:
        raise Refused(f"{path} is not JSON") from None
    if not isinstance(t, dict) or t.get("schema") != SCHEMA:
        raise Refused(f"{path} is not an {SCHEMA} table")
    if not (isinstance(t.get("commit"), str) and re.fullmatch(r"[0-9a-f]{40}", t["commit"])):
        raise Refused("the table names no 40-hex commit")
    if t.get("fence") != {"path": FENCE, "sha256": FENCE_SHA}:
        raise Refused("the table's fence is not the wrapper's pinned fence")
    if not isinstance(t.get("tool"), dict):
        raise Refused("the table names no tool")
    if t.get("tool") != {"path": TOOL, "sha256": TOOL_SHA, "ub_configs": t.get("tool", {}).get("ub_configs")}:
        raise Refused("the table's tool is not U-B's rebind blob")
    rows = t.get("endpoints")
    if not isinstance(rows, list) or [r.get("endpoint") if isinstance(r, dict) else None for r in rows] != list(ENDPOINTS):
        raise Refused("the table's endpoints are not the thirteen (ten laterals, then PA, PB, PC), in order")
    for r in rows:
        E = r["endpoint"]
        if set(r) != {"endpoint", "receipt", "steps_sha256", "source_sha256", "bkg", "patched", "out"}:
            raise Refused(f"{E}: a table row with fields {sorted(r)}")
        b, v = r.get("bkg"), r.get("patched")
        ok = (isinstance(b, dict) and isinstance(v, dict) and set(b) == {"path", "sha256"} and set(v) == {"path", "sha256"}
              and all(HEX64.fullmatch(str(x)) for x in (b["sha256"], v["sha256"], r.get("source_sha256")))
              and isinstance(b["path"], str) and b["path"].startswith(PS) and b["path"].endswith(f"/lat_{E}_bkg.npz")
              and isinstance(v["path"], str) and v["path"].startswith(PS) and v["path"].endswith(f"/{patched_name(E)}")
              and r.get("out") == f"{E}/lat_{E}_bkg.npz")
        if not ok:
            raise Refused(f"{E}: a malformed table row")
        if E in PERIODS and r != PERIOD_ROWS[E]:
            raise Refused(f"{E}: the table's period row is not the admitted one (U-B lane 0's steps.json)")
    return t, want


def check_common(a) -> tuple[dict, str, list[str]]:
    t, tsha = load_table(a.table)
    tool = a.wrapper / TOOL
    if sha_file(tool) != TOOL_SHA:
        raise Refused(f"{tool} is not U-B's rebind blob {TOOL_SHA}")
    roots = fence_roots(a.wrapper)
    for r in t["endpoints"]:
        for p in (r["bkg"]["path"], r["patched"]["path"], str(a.root / r["out"])):
            if fenced(p, roots):
                raise Refused(f"{r['endpoint']}: {p} lies under a cov2d protected path")
    return t, tsha, roots


def preflight(a) -> dict:
    t, tsha, _ = check_common(a)
    if os.path.lexists(a.root):
        raise Refused(f"{a.root} exists")
    for r in t["endpoints"]:
        for p in (r["bkg"]["path"], r["patched"]["path"]):
            plain_path(p)
    return {"pass": "preflight", "verdict": "PASS", "table_sha256": tsha, "endpoints": len(t["endpoints"])}


def check_output(out: Path, r: dict, body: dict, rc: int, bkg_bytes: bytes) -> str:
    E = r["endpoint"]
    if rc != 0:
        raise Refused(f"{E}: the rebind tool exited {rc}")
    want = {"mode": "bkg-rebind", "bkg": r["bkg"]["path"], "bkg_sha256": r["bkg"]["sha256"],
            "patched": r["patched"]["path"], "patched_sha256": r["patched"]["sha256"],
            "source_sha256": r["source_sha256"], "out": str(out),
            "arrays_byte_identical": ["bkg_reco", "bkg_w", "bkg_nd"]}
    got = {k: body.get(k) for k in want}
    if got != want or set(body) != set(want) | {"out_sha256"}:
        raise Refused(f"{E}: the tool's record is not this endpoint's: {body}")
    data = read_pinned(str(out), str(body.get("out_sha256")))          # ONE read; every check below is on these bytes
    import numpy as np                                           # the job's analysis environment; not at preflight
    try:
        with np.load(io.BytesIO(data), allow_pickle=False) as z, \
                np.load(io.BytesIO(bkg_bytes), allow_pickle=False) as b:
            if sorted(z.files) != sorted(KEYS):
                raise Refused(f"{E}: {out} holds {sorted(z.files)}")
            for k in ("bkg_reco", "bkg_w", "bkg_nd"):
                x, y = z[k], b[k]
                if x.dtype != y.dtype or x.shape != y.shape or x.tobytes() != y.tobytes():
                    raise Refused(f"{E}: {out}'s {k} is not the pinned background's")
            meta = json.loads(str(z["meta"].item()))
            meta0 = json.loads(str(b["meta"].item()))
    except (ValueError, KeyError, OSError) as e:
        raise Refused(f"{E}: {out} cannot be read as the rebound background: {e}") from None
    if not isinstance(meta0, dict) or meta != dict(meta0, npz_sha256=r["patched"]["sha256"],
                                                   eavail139_rebound_from=r["bkg"]["sha256"],
                                                   eavail139_rebind_code_sha256=TOOL_SHA):
        raise Refused(f"{E}: the rebound meta is not the background's with the three rebind fields")
    return hashlib.sha256(data).hexdigest()


def run(a) -> dict:
    t, tsha, _ = check_common(a)
    plain_dir(str(a.root.parent))                                # read 1: the output chain is plain at compute too
    try:
        a.root.mkdir(mode=0o700)                                 # exclusive: an existing ROOT refuses here
    except OSError as e:
        raise Refused(f"{a.root}: {e}") from None
    (a.root / "records").mkdir(mode=0o700)
    done = []
    for r in t["endpoints"]:
        E = r["endpoint"]
        d = a.root / E
        d.mkdir(mode=0o700)
        out = a.root / r["out"]
        plain_path(r["patched"]["path"])                         # read 1: re-checked at compute, not only at preflight
        bkg_bytes = read_pinned(r["bkg"]["path"], r["bkg"]["sha256"])
        argv = [sys.executable, "-I", "-B", str(a.wrapper / TOOL), "--bkg", r["bkg"]["path"],
                "--bkg-sha256", r["bkg"]["sha256"], "--patched", r["patched"]["path"],
                "--patched-sha256", r["patched"]["sha256"], "--source-sha256", r["source_sha256"], "--out", str(out)]
        t0 = time.time()
        with open(d / "rebind.out", "xb") as fo, open(d / "rebind.err", "xb") as fe:
            try:
                rc = subprocess.run(argv, stdout=fo, stderr=fe, stdin=subprocess.DEVNULL, timeout=TOOL_WALL_S,
                                    cwd=str(d), env={"PATH": "/usr/bin:/bin"}).returncode
            except subprocess.TimeoutExpired:
                raise Refused(f"{E}: the rebind tool ran past {TOOL_WALL_S} s") from None
        secs = round(time.time() - t0, 1)
        lines = (d / "rebind.out").read_text().splitlines()
        try:
            body = json.loads(lines[0]) if rc == 0 and len(lines) == 1 else {}
        except ValueError:
            body = {}
        digest = check_output(out, r, body if isinstance(body, dict) else {}, rc, bkg_bytes)
        rec = {"endpoint": E, "argv": argv[1:], "rc": rc, "seconds": secs, "out": r["out"], "out_sha256": digest,
               "bytes": out.stat().st_size, "tool": body}
        with open(a.root / "records" / f"{E}.json", "x") as f:
            f.write(json.dumps(rec, indent=1, sort_keys=True) + "\n")
        done.append(rec)
        print(f"{E}: rc 0, {secs} s, {digest}", flush=True)
    with open(a.root / "SHA256SUMS", "x") as f:
        f.write("".join(f"{x['out_sha256']}  {x['out']}\n" for x in done))
    import numpy as np
    result = {"schema": RUN_SCHEMA, "pass": "run", "verdict": "PASS", "table_sha256": tsha, "tool_sha256": TOOL_SHA,
              "wrapper_head": a.head, "slurm_job": os.environ.get("SLURM_JOB_ID", ""),
              "versions": {"python": sys.version.split()[0], "numpy": np.__version__, "zlib": zlib.ZLIB_RUNTIME_VERSION},
              "sums_sha256": sha_file(a.root / "SHA256SUMS"),
              "endpoints": [{k: x[k] for k in ("endpoint", "out", "out_sha256", "bytes", "seconds")} for x in done]}
    part = a.root / "run.json.partial"
    with open(part, "x") as f:                                   # LAST: run.json's presence means every endpoint passed
        f.write(json.dumps(result, indent=1, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.link(part, a.root / "run.json")                           # read 1: published whole, never partially visible
    os.unlink(part)
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pass", dest="mode", choices=("preflight", "run"), required=True)
    ap.add_argument("--wrapper", type=Path, required=True)
    ap.add_argument("--table", required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--head", default="", help="the wrapper clone's commit, recorded in run.json")
    a = ap.parse_args(argv)
    try:
        if not a.root.is_absolute() or not a.wrapper.is_absolute():
            raise Refused("--root and --wrapper must be absolute")
        res = preflight(a) if a.mode == "preflight" else run(a)
    except Refused as e:
        print(f"STOP {e}", flush=True)
        return 2
    print(f"{a.mode}: {res['verdict']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
