#!/usr/bin/env python3
"""Build ``inputs-139-rebind.json``: the DEF=139 input manifest of the two rebind classes (laterals139, periods139),
from committed receipts only (DIR-RULING-INPUTS-139-REBIND-20261216; ENSEMBLE-DECLARATION §0.1's C-INPUT pin).

It is a separate declared C-INPUT pin. ``inputs-139.json`` stays byte-identical (``INPUTS139_SHA``: the build refuses
if it has changed), and each class pins this manifest's own sha256.

The 26 entries (``ensemble-inputs/1``: ``{name, sha256, receipt}``, ``name`` the path suffix C-INPUT matches below
``/pscratch/sd/j/josephrb/``, ``receipt`` a tracked file whose bytes hold the sha256, as ``check_receipts`` requires):
- the 13 patched signal dumps (10 laterals ``lat_<E>_v2.npz``, 3 periods ``b5_P?_v2.npz``), each at its path and pin
  in laterals139 stage 1's committed table (``tables/rebind139.json``, ``REBIND_TABLE_SHA``), whose generator admitted
  each one (binding 2's C-EXACT and check, or ERRATUM §10.11 for the MINOS bands; U-B lane 0's verify rows for the
  periods). The table's ``receipt`` (the job's ``steps.json``) holds the digest only for the periods, so each entry
  cites the committed record that HOLDS it, checked row by row (``patched_receipt``):
  - the 8 bands binding 2 admitted by C-EXACT: their job's ``SHA256SUMS`` beside that ``steps.json``, the row
    ``<sha256>  lat_<E>_v2.npz``;
  - the 2 MINOS bands: binding 2's ``release-ledger.txt`` (the approval authority, ERRATUM §10.11), the band's LAST
    row RELEASED at that digest;
  - the 3 periods: U-B lane 0's ``steps.json`` itself, a ``verify`` row of that path at that digest.
- the 13 rebound backgrounds ``<PW>/out/<E>/lat_<E>_bkg.npz``, each at the digest of stage 1's COMMITTED fetch
  (``--fetch``, by repo path and sha256), which is their receipt. Stage 1's README ("Stage 2's admission of this
  stage's outputs") lists what the fetch must show, and each is checked here before any digest is pinned:
  - the job in ``rebind.jobid`` is sacct COMPLETED 0:0 (every row but ``.extern``, which can lag);
  - ``out/run.json``: schema, pass ``run``, verdict PASS, ``wrapper_head`` = stage 1's M, ``tool_sha256`` = the
    rebind tool's blob, ``table_sha256`` = the stage-1 table, ``sums_sha256`` = the fetched SHA256SUMS;
  - each of the 13 endpoints, in table order, has the same path, size and digest in run.json, SHA256SUMS,
    ``records/<E>.json`` (rc 0), the tool's one-line ``rebind.out`` and the fetch's MANIFEST row;
  - the fetch ended ``rc=0`` and printed no FETCH-ERROR and no SKIPPED line.

    make_inputs_139_rebind.py --fetch REL --fetch-sha256 SHA --write   # writes inputs-139-rebind.json beside this file
    make_inputs_139_rebind.py --fetch REL --fetch-sha256 SHA --check   # exit 1 if the committed file differs
Every input is read as a COMMITTED blob at ``--rev`` (default HEAD); nothing on pscratch is opened.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "inputs-139-rebind.json"
ENS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
SELF_DIR = f"{ENS}/inputs-139-rebind-20261216"
INPUTS139 = f"{ENS}/inputs-139-20261211/inputs-139.json"
INPUTS139_SHA = "527d9cd223c5464cf30f7491bfce8520d98be5660af73967e66185e7bbc2db77"
STAGE1 = f"{ENS}/laterals139-rebind-20261215"
REBIND_TABLE = f"{STAGE1}/tables/rebind139.json"
REBIND_TABLE_SHA = "e5b6dce58ebd77d10e007de1b656ed054fae1ed41567a0fdc44633d68bf80488"
#: stage 1's M (DIR-GO-LATERALS139-STAGE1-20261216) and the rebind tool's blob (rebind_139.TOOL_SHA)
STAGE1_M = "9c6d41d925a720be222ed22503e3ec1559b7f700"
TOOL_SHA = "2398410e"            # a prefix here only for the docstring; the full digest is read from the driver
RUN_SCHEMA = "ensemble-rebind139-run/1"
PS = "/pscratch/sd/j/josephrb/"
PW_RE = re.compile(r"ensemble-rebind139-[0-9]{8}T[0-9]{6}Z")
FETCH_RE = re.compile(re.escape(STAGE1) + r"/fetch-[0-9]{8}T[0-9]{6}Z/s\.out")
FILE_HEAD = re.compile(rb"== FILE (\S+) sha256=([0-9a-f]{64}) bytes=([0-9]+)")
HEX64 = re.compile(r"[0-9a-f]{64}")
SCHEMA = "ensemble-inputs/1"
N_ENDPOINTS = 13


class Refused(Exception):
    pass


def git(*args, binary=False):
    r = subprocess.run(["git", "-C", str(HERE), *args], capture_output=True)      # this checkout, whatever the cwd
    if r.returncode != 0:
        raise Refused(f"git {' '.join(args)}: rc {r.returncode}: {r.stderr.decode(errors='replace').strip()}")
    return r.stdout if binary else r.stdout.decode()


def show(rev: str, rel: str, want: str | None = None) -> bytes:
    """A committed blob at ``rev`` (and at ``want``, if given)."""
    raw = git("show", f"{rev}:{rel}", binary=True)
    if want is not None and hashlib.sha256(raw).hexdigest() != want:
        raise Refused(f"{rel} at {rev} is not {want}")
    return raw


def tool_sha(rev: str) -> str:
    """The rebind tool's full blob digest, as stage 1's driver pins it (``TOOL_SHA = "<64 hex>"``)."""
    src = show(rev, f"{STAGE1}/rebind_139.py").decode()
    hits = re.findall(r'^TOOL_SHA = "([0-9a-f]{64})"', src, re.M)
    if len(hits) != 1 or not hits[0].startswith(TOOL_SHA):
        raise Refused(f"rebind_139.py at {rev} does not pin ONE tool digest {TOOL_SHA}…")
    return hits[0]


def parse_fetch(raw: bytes) -> tuple[list[str], dict[str, bytes], dict[str, tuple[str, int]], str]:
    """(the lines before the first FILE block, {PW-relative path: bytes}, MANIFEST {path: (sha256, size)}, the end
    line) of one fetch_rebind.sh output. Each FILE block must be its header's byte count, sha256 and newline; a path
    printed twice, a line between blocks, a FETCH-ERROR or a SKIPPED line refuses."""
    pre, blocks, man, i, region, end = [], {}, {}, 0, False, None
    while i < len(raw):
        j = raw.find(b"\n", i)
        nxt = len(raw) if j < 0 else j + 1
        line = raw[i:nxt].rstrip(b"\n")
        m = FILE_HEAD.fullmatch(line)
        if end is not None:
            raise Refused("a line after the fetch's end line")
        if line.startswith((b"FETCH-ERROR", b"== SKIPPED", b"SKIPPED\t")):
            raise Refused(f"the fetch printed {line[:80]!r}")
        if m and region != "manifest":
            region, path, n = "files", m[1].decode(), int(m[3])
            body = raw[nxt:nxt + n]
            if len(body) != n or raw[nxt + n:nxt + n + 1] != b"\n":
                raise Refused(f"the block {path} is not {n} bytes and the dump's newline")
            if hashlib.sha256(body).hexdigest() != m[2].decode():
                raise Refused(f"the block {path} does not hash to its header's sha256")
            if path in blocks:
                raise Refused(f"{path} is printed twice")
            blocks[path] = body
            i = nxt + n + 1
            continue
        text = line.decode(errors="replace")
        if line.startswith(b"== MANIFEST"):
            region = "manifest"
        elif re.fullmatch(r"end=\S+ rc=[0-9]+", text):
            end = text
        elif region == "manifest":
            f = text.split("\t")
            if len(f) != 3 or not HEX64.fullmatch(f[0]) or not f[1].isdigit() or f[2] in man:
                raise Refused(f"a malformed or repeated MANIFEST row {text[:120]!r}")
            man[f[2]] = (f[0], int(f[1]))
        elif region == "files":
            raise Refused(f"a line outside any block in the fetch's evidence region: {text[:80]!r}")
        else:
            pre.append(text)
        i = nxt
    if end is None:
        raise Refused("the fetch has no end line")
    return pre, blocks, man, end


def json_block(blocks: dict, rel: str) -> dict:
    try:
        doc = json.loads(blocks[rel])
    except KeyError:
        raise Refused(f"the fetch has no {rel}") from None
    except ValueError:
        raise Refused(f"{rel} is not JSON") from None
    if not isinstance(doc, dict):
        raise Refused(f"{rel} is not a JSON object")
    return doc


def sacct_pass(pre: list[str]) -> str:
    """The job id of ``rebind job <id>``, its sacct rows all COMPLETED 0:0 (``.extern`` excepted), one top row."""
    ids = [m[1] for m in (re.fullmatch(r"rebind job ([0-9]+)", l) for l in pre) if m]
    if len(ids) != 1:
        raise Refused("the fetch does not name ONE rebind job")
    jid = ids[0]
    try:
        k = pre.index(f"== sacct {jid}")
    except ValueError:
        raise Refused(f"the fetch has no '== sacct {jid}' block") from None
    head = pre[k + 1].split("|") if k + 1 < len(pre) else []
    if head[:4] != ["JobID", "JobName", "State", "ExitCode"]:
        raise Refused("the sacct header is not JobID|JobName|State|ExitCode|...")
    rows = [l.split("|") for l in pre[k + 2:] if l.strip()]
    if not rows or any(len(r) != len(head) or not re.fullmatch(rf"{jid}(\.[\w-]+)?", r[0]) for r in rows):
        raise Refused("a sacct row is not one of the rebind job's")
    top = [r for r in rows if r[0] == jid]
    if len(top) != 1 or top[0][1] != "ensrbd_lat":
        raise Refused(f"the sacct rows have no single top-level ensrbd_lat row for {jid}")
    bad = [r[0] for r in rows if not r[0].endswith(".extern") and (r[2], r[3]) != ("COMPLETED", "0:0")]
    if bad:
        raise Refused(f"sacct: {bad} not COMPLETED 0:0")
    return jid


def admit(raw: bytes, table: dict, table_sha: str, tool: str) -> tuple[str, dict[str, tuple[str, int]]]:
    """(the PW name, {endpoint: (rebound background's sha256, size)}) once every admission check above holds."""
    pre, blocks, man, end = parse_fetch(raw)
    m = re.fullmatch(r"host=\S+ start=\S+ PW=" + re.escape(PS) + r"(\S+)", pre[0] if pre else "")
    if not m or not PW_RE.fullmatch(m[1]):
        raise Refused("the fetch's first line names no rebind139 PW")
    pw = m[1]
    if end.split()[-1] != "rc=0":
        raise Refused(f"the fetch ended {end!r}, not rc=0")
    sacct_pass(pre)
    run = json_block(blocks, "out/run.json")
    sums = blocks.get("out/SHA256SUMS")
    if sums is None:
        raise Refused("the fetch has no out/SHA256SUMS")
    want = {"schema": RUN_SCHEMA, "pass": "run", "verdict": "PASS", "wrapper_head": STAGE1_M, "tool_sha256": tool,
            "table_sha256": table_sha, "sums_sha256": hashlib.sha256(sums).hexdigest()}
    if {k: run.get(k) for k in want} != want:
        raise Refused(f"out/run.json is not {want}")
    eps = table["endpoints"]
    rows = run.get("endpoints")
    if not isinstance(rows, list) or len(rows) != N_ENDPOINTS or len(eps) != N_ENDPOINTS:
        raise Refused(f"run.json lists {len(rows) if isinstance(rows, list) else rows!r} endpoints, not 13")
    lines = sums.decode().split("\n")
    if lines[-1] != "" or len(lines) != N_ENDPOINTS + 1:
        raise Refused("SHA256SUMS is not 13 LF-terminated lines")
    out = {}
    for ep, row, line in zip(eps, rows, lines):
        E, rel = ep["endpoint"], ep["out"]
        if not (isinstance(row, dict) and row.get("endpoint") == E and row.get("out") == rel):
            raise Refused(f"run.json's endpoint {row!r} is not the table's {E} at {rel}")
        sha, size = row.get("out_sha256"), row.get("bytes")
        if not HEX64.fullmatch(str(sha)) or not isinstance(size, int) or isinstance(size, bool) or size <= 0:
            raise Refused(f"{E}: run.json's digest or size is malformed")
        if line != f"{sha}  {rel}":
            raise Refused(f"{E}: SHA256SUMS's row is not run.json's {sha}  {rel}")
        rec = json_block(blocks, f"out/records/{E}.json")
        if (rec.get("endpoint"), rec.get("rc"), rec.get("out"), rec.get("out_sha256"), rec.get("bytes")) != \
                (E, 0, rel, sha, size):
            raise Refused(f"{E}: records/{E}.json is not rc 0 at run.json's path, digest and size")
        tout = blocks.get(f"out/{E}/rebind.out", b"").decode(errors="replace").split("\n")
        try:
            body = json.loads(tout[0]) if len(tout) == 2 and tout[1] == "" else None
        except ValueError:
            body = None
        if not isinstance(body, dict) or body != rec.get("tool") or body.get("out_sha256") != sha \
                or body.get("out") != f"{PS}{pw}/out/{rel}":
            raise Refused(f"{E}: the tool's rebind.out is not ONE line naming {pw}/out/{rel} at {sha}")
        if man.get(f"out/{rel}") != (sha, size):
            raise Refused(f"{E}: the fetch's MANIFEST row for out/{rel} is not {sha} {size}")
        out[E] = (sha, size)
    return pw, out


LEDGER = "docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/release-ledger.txt"
MINOS = ("Muon_Energy_MINOS_0", "Muon_Energy_MINOS_1")
PERIODS = ("PA", "PB", "PC")


def patched_receipt(rev: str, ep: dict) -> str:
    """The committed record that holds this endpoint's patched digest (above), its row checked."""
    E, path, sha = ep["endpoint"], ep["patched"]["path"], ep["patched"]["sha256"]
    if E in MINOS:
        last = {}
        for line in show(rev, LEDGER).decode().splitlines():
            if line and not line.startswith("#"):
                f = line.split()
                last[f[0]] = f[1:3]
        if last.get(E) != ["RELEASED", sha]:
            raise Refused(f"{E}: the release ledger's last row is {last.get(E)}, not RELEASED at {sha}")
        return LEDGER
    if E in PERIODS:
        steps = json.loads(show(rev, ep["receipt"]))
        rows = [s for s in steps if isinstance(s, dict) and s.get("kind") == "verify" and s.get("path") == path]
        if [(s.get("sha256"), s.get("expect")) for s in rows] != [(sha, sha)]:
            raise Refused(f"{E}: {ep['receipt']} does not verify {path} ONCE at {sha}")
        return ep["receipt"]
    if not ep["receipt"].endswith("/steps.json"):
        raise Refused(f"{E}: the table's receipt is not a binding job's steps.json")
    sums = ep["receipt"][:-len("steps.json")] + "SHA256SUMS"
    if f"{sha}  {Path(path).name}" not in show(rev, sums).decode().splitlines():
        raise Refused(f"{E}: {sums} has no row {sha}  {Path(path).name}")
    return sums


def build(rev: str, fetch: str, fetch_sha: str) -> dict:
    if not FETCH_RE.fullmatch(fetch) or not HEX64.fullmatch(fetch_sha):
        raise Refused(f"{fetch} is not a stage-1 fetch OUT's s.out at a sha256")
    show(rev, INPUTS139, INPUTS139_SHA)            # the ruling: inputs-139.json stays byte-identical
    table_raw = show(rev, REBIND_TABLE, REBIND_TABLE_SHA)
    table = json.loads(table_raw)
    pw, rebound = admit(show(rev, fetch, fetch_sha), table, REBIND_TABLE_SHA, tool_sha(rev))
    entries = []
    for ep in table["endpoints"]:
        p = ep["patched"]
        if not (isinstance(p.get("path"), str) and p["path"].startswith(PS) and HEX64.fullmatch(str(p.get("sha256")))):
            raise Refused(f"{ep['endpoint']}: the table's patched dump is not a pscratch path at a sha256")
        entries.append({"name": p["path"][len(PS):], "sha256": p["sha256"], "receipt": patched_receipt(rev, ep)})
        entries.append({"name": f"{pw}/out/{ep['out']}", "sha256": rebound[ep["endpoint"]][0], "receipt": fetch})
    names = [e["name"] for e in entries]
    if len(set(names)) != len(names):
        raise Refused("two entries share a name")
    for e in entries:                              # check_receipts, at rev: a committed blob whose bytes hold the pin
        if e["sha256"].encode() not in show(rev, e["receipt"]):
            raise Refused(f"{e['receipt']} does not hold {e['name']}'s {e['sha256']}")
    return {"definition": "139", "inputs": sorted(entries, key=lambda e: e["name"]), "schema": SCHEMA}


def dump(doc: dict) -> str:
    return json.dumps(doc, indent=1, sort_keys=True) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rev", default="HEAD")
    ap.add_argument("--fetch", required=True, help="stage 1's committed fetch s.out (repo path)")
    ap.add_argument("--fetch-sha256", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        text = dump(build(a.rev, a.fetch, a.fetch_sha256))
    except (Refused, KeyError, TypeError, ValueError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    if a.write:
        OUT.write_text(text)
        print(f"wrote {OUT.name} sha256={hashlib.sha256(text.encode()).hexdigest()}")
        return 0
    same = OUT.is_file() and OUT.read_text() == text
    print("CHECK OK" if same else "CHECK FAILED: the committed inputs-139-rebind.json is not the build")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
