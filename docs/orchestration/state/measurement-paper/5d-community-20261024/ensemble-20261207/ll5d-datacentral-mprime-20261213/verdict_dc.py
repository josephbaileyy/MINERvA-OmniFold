"""The LL5D data-central M' check's verdict, read from the committed fetch OUT (fs4-readout; README.md "Verdict").

    python3 -I -B verdict_dc.py OUT

OUT is what ``connect_dc.sh ... fetch run`` printed (fetch_dc.sh: each record as ``== FILE <path> sha256=<h>
bytes=<n>`` followed by its bytes; each npz as a ``<sha256>  <path>`` line). Every record block is checked against
the sha256 and size its header prints. PASS needs, for main AND repeat, the data central's:

* run.json: verdict PASS; ``controls["C-DELTA-VERDICT"]`` passing, with (i) the arrays identity equal, (ii) the
  normalized identity equal to the committed table's RS4 identity, (iii) the raw identity equal to the record's
  ``product_identity_sha256`` and different from RS4's, and the normalization passing; ``code_delta`` naming this
  package's committed table (its sha256), its five files and M';
* ensemble_data.done: verdict PASS, its ``run.json`` digest the run.json block's, its product digests the npz lines
  the OUT prints for the same paths (each path's lines agreeing), and its SHA256SUMS digest the SHA256SUMS block's;

and pilot-c's repeat ``c-repeat.json`` passing, with main's and repeat's normalized and raw identities equal.
Exit 0 PASS, 1 FAIL, 2 refused (an unreadable OUT, a block off its header, a record missing or twice).
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TABLE = HERE / "tables/code-delta.json"
PW = "/pscratch/sd/j/josephrb/ensemble-ll5d-datacentral-mprime-20261213"
MODE = "cbind-code-delta-data"
HEAD = re.compile(r"^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n$")
NPZ = re.compile(r"^([0-9a-f]{64})  (/\S+\.npz)$", re.M)


class Refused(Exception):
    pass


def blocks(raw: bytes) -> dict:
    """path -> bytes for every ``== FILE`` block, each checked against its header; a path printed twice must print
    the same bytes."""
    out, at = {}, 0
    lines = raw.splitlines(keepends=True)
    offsets = []
    for line in lines:
        offsets.append(at)
        at += len(line)
    for i, line in enumerate(lines):
        m = HEAD.match(line.decode("utf-8", "replace"))
        if not m:
            continue
        start = offsets[i] + len(line)
        body = raw[start:start + int(m[3])]
        if len(body) != int(m[3]) or hashlib.sha256(body).hexdigest() != m[2]:
            raise Refused(f"line {i + 1}: the block of {m[1]} is not its header's sha256 and size")
        if out.get(m[1], body) != body:
            raise Refused(f"{m[1]} is printed twice with different bytes")
        out[m[1]] = body
    return out


def npz_lines(text: str) -> dict:
    """path -> the one sha256 every ``<sha256>  <path>.npz`` line of the OUT gives it"""
    seen = {}
    for digest, path in NPZ.findall(text):
        seen.setdefault(path, set()).add(digest)
    split = {p: sorted(d) for p, d in seen.items() if len(d) != 1}
    if split:
        raise Refused(f"npz paths printed with different sha256: {split}")
    return {p: next(iter(d)) for p, d in seen.items()}


def one(files: dict, path: str) -> bytes:
    if path not in files:
        raise Refused(f"the OUT prints no block {path}")
    return files[path]


def check(out_raw: bytes, table_raw: bytes, pw: str = PW) -> tuple[bool, list]:
    table = json.loads(table_raw)
    rs4 = table["rs4"]["product_identity_sha256"]
    table_sha = hashlib.sha256(table_raw).hexdigest()
    files, npz = blocks(out_raw), npz_lines(out_raw.decode("utf-8", "replace"))
    rows, ids = [], {}

    def row(name, ok, detail=""):
        rows.append((name, bool(ok), detail))

    for pas in ("main", "repeat"):
        base = f"{pw}/{pas}/data-central"
        run_raw = one(files, f"{base}/run.json")
        run, done = json.loads(run_raw), json.loads(one(files, f"{base}/ensemble_data.done"))
        sums_raw = one(files, f"{base}/SHA256SUMS")
        v = (run.get("controls") or {}).get("C-DELTA-VERDICT") or {}
        i, ii, iii = (v.get(k) or {} for k in ("i_arrays_identity", "ii_normalized_identity", "iii_raw_identity"))
        cd = run.get("code_delta") or {}
        row(f"{pas} run.json verdict PASS", run.get("verdict") == "PASS", run.get("verdict"))
        row(f"{pas} C-DELTA-VERDICT pass", v.get("pass") is True)
        row(f"{pas} (i) arrays identity equal", i.get("pass") is True and i.get("remade") == i.get("reference"),
            f"{i.get('remade')} vs {i.get('reference')}")
        row(f"{pas} (ii) normalized identity is RS4's", ii.get("pass") is True and ii.get("remade") == rs4
            and ii.get("expected") == rs4, f"{ii.get('remade')} vs {rs4}")
        row(f"{pas} (iii) raw identity is the record's and not RS4's",
            iii.get("remade") == run.get("product_identity_sha256") and iii.get("remade") != rs4
            and iii.get("differs_from_expected") is True, str(iii.get("remade")))
        row(f"{pas} normalization pass", (v.get("normalization") or {}).get("pass") is True)
        row(f"{pas} code_delta is this package's table at M'",
            cd.get("mode") == MODE and cd.get("table_sha256") == table_sha and cd.get("files") == table["files"]
            and cd.get("new_commit") == table["new_commit"] and cd.get("old_commit") == table["old_commit"])
        prods = done.get("products") or {}
        sums = dict(reversed(l.split("  ", 1)) for l in sums_raw.decode().splitlines() if l)
        row(f"{pas} ensemble_data.done verdict PASS, run.json and SHA256SUMS are the blocks",
            done.get("verdict") == "PASS" and prods.get("run.json") == hashlib.sha256(run_raw).hexdigest()
            and done.get("sha256sums_sha256") == hashlib.sha256(sums_raw).hexdigest() and sums == prods)
        published = {rel: d for rel, d in prods.items() if rel.endswith(".npz")}
        mism = {rel: (d, npz.get(f"{base}/{rel}")) for rel, d in published.items() if npz.get(f"{base}/{rel}") != d}
        row(f"{pas} published npz digests are the OUT's npz lines", published and not mism
            and run.get("product_sha256") in published.values(), json.dumps(mism) if mism else f"{len(published)}")
        ids[pas] = (ii.get("remade"), iii.get("remade"))
    rep = json.loads(one(files, f"{pw}/repeat/c-repeat.json"))
    row("C-REPEAT pass (pilot-c)", rep.get("pass") is True)
    row("main and repeat identities equal (normalized, raw)", ids["main"] == ids["repeat"] and None not in ids["main"],
        json.dumps(ids))
    return all(ok for _, ok, _ in rows), rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out", type=Path)
    a = ap.parse_args(argv)
    try:
        ok, rows = check(a.out.read_bytes(), TABLE.read_bytes())
    except (Refused, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"DC-VERDICT REFUSED: {exc}")
        return 2
    for name, good, detail in rows:
        print(f"{'PASS' if good else 'FAIL'}  {name}{'  [' + detail + ']' if detail else ''}")
    print(f"DC-VERDICT {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
