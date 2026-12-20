#!/usr/bin/env python3
"""The T0 readout driver (fix-study step D, fs4-readout): the first results from a committed T0 fetch receipt.

    python3 -B t0_readout.py --receipt <repo path of the committed fetch OUT> --kind smoke|full
                             [--smoke-receipt <repo path of the committed smoke fetch OUT>]   (required for full)
                             [--repo DIR] [--m-src DIR] [--write | --check] [--out-dir DIR]

The receipt is the OUT that connect_fs4_t0.sh's `fetch <kind> <job>` wrote and that was then committed. Everything is
read from the repo's HEAD (committed bytes, as the launcher's full gate and reprice_t0_full.py read them), never from
the working tree. The driver computes no science: the job's own readout (nd-unfolding/fs4_readout.py at step-A's M,
run inside the job, AMENDMENT-1 §A(3)) wrote read/fs4-readout-<kind>.json. This driver checks that the receipt is
whole and consistent, ties that JSON to the bound code at M and to the run that made it, and copies its results into
one record. Fail closed: any check that cannot be made refuses (exit 3) and writes nothing.

Checks (each named in the record; any failure refuses):
  R01 the receipt is a plain repo path under docs/orchestration, and every committed file under it is a regular file
  R02 pass-check.txt passed (ssh rc 0, one tar_rc line, tar_rc=0, fetch count = tar members), and fetch-rc.txt is 0
  R03 root/ is exactly tar-list.txt's members, with *.out, *.err and *.log renamed to +.txt as root-renames.txt lists,
      and every member is a name on fetch_t0.sh's fixed list for this kind (read 1: a full receipt holding
      log-smoke/STOP, or a stray file or directory, passed before)
  R04 DONE is {"mode": <kind>, "tasks": N, "ended": N, "rc": 0, "job": J} with N the rows of the job's queue file at
      M: smoke.tsv (16) for the smoke; queue.tsv (117) for the full run, because sbatch_fs4_t0.sh counts queue.tsv's
      rows and finds the 16 smoke rows' ends in log-smoke/. The premise that queue.tsv is exactly the 8 shards (101,
      the rows this job runs) plus smoke.tsv, with no row in both, is checked here at M (smoke: smoke.tsv is exactly
      its 2 shards)
  R05 no STOP and no FAILED anywhere under root/log-<kind>/ (the top or any node)
  R06 the node directories are exactly node-0 .. node-<n-1> (smoke 2, full 8), each present
  R07 node k holds exactly one .start and one .end for each row of its shard at M (smoke-2-k.tsv, shard-8-k.tsv) and
      nothing else; each stamp is one epoch number, and end > start
  R08 the job's log fs4_t0_<kind>_<J>.out.txt (and no other job's), env.log.txt, readout.log.txt and SHA256SUMS are
      present; every SHA256SUMS line is `<64 hex>  runs/<path>.npz` with no . or .. segment; the smoke also has
      truth-control.json
  R09 READOUT is 0, 3 or 4
  R10 the manifest JSON has schema fs4-t0-manifest/1, this kind's mode, and fs4_manifest.py's sha256 at M
  R11 the readout JSON has schema fs4-t0-readout/1, this kind's mode, names the manifest by path and by the sha256 of
      the committed manifest bytes, and carries fs4_readout.py's and fs4_manifest.py's sha256 at M
  R12 the verdict is one fs4_readout.py can write in this mode (smoke: PASS, STOP, INCOMPLETE; t0: T0-READ,
      UNINFORMATIVE, INVALID, FALLBACK-REQUIRED, STOP, INCOMPLETE); READOUT agrees with it (0 exactly for the pass
      verdict, 3 for INCOMPLETE, 4 otherwise); and it agrees with the manifest as fs4_readout.manifest_gate makes it:
      INCOMPLETE only over an INCOMPLETE manifest, a manifest that is neither BUILT nor INCOMPLETE only under STOP, and
      an INCOMPLETE manifest only under INCOMPLETE or STOP (read 1 BLOCKER: any other string with READOUT 4 passed)
  R13 full only, product freshness (DIR-RULING-T0-FULL-NO-E-1218; #2308 section 5). The row writers at M skip an
      existing target (s5p_nullexp.py :312-314, s5n_pseudo.py :470/:484, s5p_numerics.py :180) and still write .end,
      so a stale product would pass R04-R08.
      (a) every row this job ran took at least MIN_ROW_S between its stamps (a skip ends at input load; the A2 smoke's
          rows took 935-1364 s);
      (b) SHA256SUMS lists each of those rows' products (products.tsv at M) exactly once;
      (c) none of them is in the smoke receipt's SHA256SUMS, the one committed record of this root before the FULL,
          so none existed before the FULL ran. The smoke receipt must pass R01-R12 as a smoke, with READOUT 0 (the
          FULL login requires that smoke's DONE and READOUT 0);
      (d) every smoke product is listed unchanged (path and sha256);
      (e) nothing else is under runs/.
      The sha comparison is to this root's receipt only, not to every committed receipt. The A2 smoke showed GPU == CPU
      bit for bit (DIR-RULING-T0-FULL-EWITNESS-1218), so a fresh product may equal a 12-10 CPU product of the same
      row, and that would not mean it is stale.
  JSON: NaN and Infinity refuse (R10/R11), and a readout result field of the wrong type refuses (R11) instead of a
  traceback.

EXIT: 0 the record (stdout; --write also writes it) for a pass verdict; 8 the receipt is whole and the job's readout
verdict is not the pass verdict (the record is still written with --write: the outcome returns to the director);
3 REFUSED (nothing written); 1 --check found a difference; 2 usage.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import re
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLEET = HERE.parents[2] / "fs4-t0-fleet-20261214"
_rp = importlib.util.spec_from_file_location("reprice_t0_full", FLEET / "reprice_t0_full.py")
rp = importlib.util.module_from_spec(_rp)
_rp.loader.exec_module(rp)   # its regenerate_queue (step-A's M, checked against fs4_t0_queue.sha256), PASS_RE, STAMP_RE
M = rp.M

SCHEMA = "fs4-t0-first-results/1"
KINDS = {  # kind -> (nodes, shard file pattern, queue file, readout mode, pass verdict)
    "smoke": (2, "smoke-2-{k}.tsv", "smoke.tsv", "smoke", "PASS"),
    "full": (8, "shard-8-{k}.tsv", "queue.tsv", "t0", "T0-READ"),
}
MANIFEST_SCHEMA = "fs4-t0-manifest/1"
READOUT_SCHEMA = "fs4-t0-readout/1"
RENAMED = re.compile(r".*\.(out|err|log)")          # connect_fs4_t0.sh: these members get .txt appended in root/
SUMS_LINE = re.compile(r"[0-9a-f]{64}  runs/(?!(?:.*/)?\.\.?(?:/|$))[A-Za-z0-9._/+-]+\.npz")
VERDICTS = {  # fs4_readout.py at M: manifest_gate, smoke(), t0(), and run()'s STOP on an exception
    "smoke": {"PASS", "STOP", "INCOMPLETE"},
    "full": {"T0-READ", "UNINFORMATIVE", "INVALID", "FALLBACK-REQUIRED", "STOP", "INCOMPLETE"},
}


def fixed_list(kind: str) -> re.Pattern:
    """fetch_t0.sh's fixed list (ccdfc32b :37-40) for this kind, as tar member names (before the +.txt renames)."""
    top = ["DONE", "STOP", "FAILED", "READOUT", "SHA256SUMS", "env\\.log", "readout\\.log"]
    if kind == "smoke":
        top += ["truth-control\\.json", "truth-control\\.fs4\\.json", "truth-control\\.log"]
    L = f"log-{kind}"
    return re.compile(rf"{L}/(?:{'|'.join(top)})|{L}/node-[^/]+/(?:STOP|[^/]+\.start|[^/]+\.end)"
                      rf"|read/fs4-(?:manifest|readout)-{kind}\.json|fs4_t0_{kind}_[1-9][0-9]{{0,11}}\.out")
RC_OK, RC_CHECK, RC_USAGE, RC_REFUSED, RC_OUTCOME = 0, 1, 2, 3, 8
MIN_ROW_S = 300   # R13 (a), #2308 section 5 as the director accepted it (2026-12-18)


class Refused(Exception):
    pass


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class Tree:
    """The committed files under one directory at HEAD: {path relative to it: bytes}, regular files only."""

    def __init__(self, repo: Path, rel: str):
        r = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "-z", "HEAD", "--", rel + "/"], capture_output=True)
        if r.returncode != 0:
            raise Refused(f"git ls-tree {rel}: {r.stderr.decode(errors='replace').strip()}")
        try:
            entries = [e for e in r.stdout.decode("utf-8", errors="strict").split("\0") if e]
        except UnicodeDecodeError:
            raise Refused(f"R01: a committed file name under {rel}/ is not UTF-8")
        if not entries:
            raise Refused(f"nothing is committed under {rel}/ at HEAD")
        self.files: dict[str, bytes] = {}
        oids = []
        for e in entries:
            meta, path = e.split("\t", 1)
            mode, typ, oid = meta.split()
            if typ != "blob" or mode not in ("100644", "100755"):
                raise Refused(f"R01: {path} is not a regular file at HEAD (mode {mode}, {typ})")
            oids.append((path[len(rel) + 1:], oid))
        cat = subprocess.run(["git", "-C", str(repo), "cat-file", "--batch"], capture_output=True,
                             input="".join(f"{o}\n" for _, o in oids).encode())
        if cat.returncode != 0:
            raise Refused("git cat-file --batch failed")
        buf, pos = cat.stdout, 0
        for name, oid in oids:
            nl = buf.index(b"\n", pos)
            hdr = buf[pos:nl].decode().split()
            if len(hdr) != 3 or hdr[0] != oid or hdr[1] != "blob":
                raise Refused(f"git cat-file: unexpected header for {name}: {hdr}")
            n = int(hdr[2])
            self.files[name] = buf[nl + 1:nl + 1 + n]
            pos = nl + 1 + n + 1
        tid = subprocess.run(["git", "-C", str(repo), "rev-parse", f"HEAD:{rel}"], capture_output=True, text=True)
        self.tree_id = tid.stdout.strip()

    def text(self, name: str) -> str | None:
        b = self.files.get(name)
        if b is None:
            return None
        try:
            return b.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            raise Refused(f"{name} is not UTF-8 text")


def load_json(tree: Tree, name: str, what: str) -> tuple[dict, bytes]:
    raw = tree.files.get(name)
    if raw is None:
        raise Refused(f"{what}: root/{name} is not in the receipt")
    def no_constant(c):
        raise ValueError(f"the non-JSON constant {c}")

    def finite(t):
        x = float(t)
        if not math.isfinite(x):
            raise ValueError(f"the number {t} overflows a double")
        return x

    try:
        doc = json.loads(raw, parse_constant=no_constant, parse_float=finite)
    except ValueError as e:
        raise Refused(f"{what}: root/{name} is not JSON ({e})")
    if not isinstance(doc, dict):
        raise Refused(f"{what}: root/{name} is not a JSON object")
    return doc, raw


def check_receipt(repo: Path, rel: str, kind: str, q: Path, nd: Path, smoke_rel: str | None = None) -> dict:
    nodes, shard_pat, queue_name, rmode, pass_verdict = KINDS[kind]
    checks = []
    if not re.fullmatch(r"docs/orchestration/[A-Za-z0-9._/-]+", rel) or re.search(r"(^|/)\.\.?(/|$)|//", rel):
        raise Refused(f"R01: the receipt [{rel}] is not a plain repo path under docs/orchestration")
    t = Tree(repo, rel)
    checks.append("R01")

    m = rp.PASS_RE.match((t.text("pass-check.txt") or "").rstrip("\n"))
    if not m or m.group(1) != m.group(2):
        raise Refused("R02: the committed pass-check.txt did not pass")
    if (t.text("fetch-rc.txt") or "").rstrip("\n") != "0":
        raise Refused("R02: fetch-rc.txt is not 0")
    checks.append("R02")

    members = (t.text("tar-list.txt") or "").splitlines()
    if len(members) != int(m.group(1)) or len(set(members)) != len(members):
        raise Refused(f"R03: tar-list.txt has {len(members)} members ({len(set(members))} distinct), "
                      f"not pass-check's {m.group(1)}")
    want = {f"root/{x}.txt" if RENAMED.fullmatch(x) else f"root/{x}" for x in members}
    have = {n for n in t.files if n.startswith("root/")}
    if want != have:
        raise Refused(f"R03: root/ is not tar-list.txt's members: missing {sorted(want - have)[:3]}, "
                      f"extra {sorted(have - want)[:3]}")
    fx = fixed_list(kind)
    off = [x for x in members if not fx.fullmatch(x)]
    if off:
        raise Refused(f"R03: tar-list.txt has members that are not on fetch_t0.sh's {kind} fixed list: {off[:3]}")
    renames = sorted(f"{x} -> {x}.txt" for x in members if RENAMED.fullmatch(x))
    if sorted((t.text("root-renames.txt") or "").splitlines()) != renames:
        raise Refused("R03: root-renames.txt is not the renamed members")
    checks.append("R03")

    L = f"root/log-{kind}/"

    def ids_of(name: str) -> list[str]:
        return [l.split("\t")[0] for l in (q / name).read_text().splitlines() if l and not l.startswith("#")]

    queue_rows = ids_of(queue_name)
    shard_rows = [i for k in range(nodes) for i in ids_of(shard_pat.format(k=k))]
    expect = shard_rows + (ids_of("smoke.tsv") if kind == "full" else [])
    if sorted(queue_rows) != sorted(expect) or len(set(expect)) != len(expect):
        raise Refused(f"R04: at M, {queue_name} is not exactly the shards{' plus smoke.tsv' if kind == 'full' else ''}, "
                      f"each row once ({len(queue_rows)} rows, {len(expect)} expected)")
    done = (t.text(L + "DONE") or "").rstrip("\n")
    dm = re.fullmatch(r'\{"mode": "(smoke|full)", "tasks": ([0-9]+), "ended": ([0-9]+), "rc": 0, '
                      r'"job": "([1-9][0-9]{0,11})"\}', done)
    if not dm or dm.group(1) != kind or not (int(dm.group(2)) == int(dm.group(3)) == len(queue_rows)):
        raise Refused(f"R04: DONE is not {kind}, {len(queue_rows)} of {len(queue_rows)} tasks ended, rc 0: [{done[:120]}]")
    job = dm.group(4)
    checks.append("R04")

    for n in t.files:
        if n.startswith(L) and re.search(r"(^|/)(STOP|FAILED)$", n[len(L):]):
            raise Refused(f"R05: the run left a STOP or FAILED: {n[5:]}")
    checks.append("R05")

    node_names = {n[len(L):].split("/")[0] for n in t.files if n.startswith(L) and "/" in n[len(L):]}
    node_names = {x for x in node_names if x.startswith("node")}
    if node_names != {f"node-{k}" for k in range(nodes)}:
        raise Refused(f"R06: the node directories are {sorted(node_names)}, not node-0..node-{nodes - 1}")
    checks.append("R06")

    run_facts, row_s = {}, {}
    for k in range(nodes):
        ids = [l.split("\t")[0] for l in (q / shard_pat.format(k=k)).read_text().splitlines() if l and not l.startswith("#")]
        pre = f"{L}node-{k}/"
        got = sorted(n[len(pre):] for n in t.files if n.startswith(pre))
        exp = sorted([f"{i}.start" for i in ids] + [f"{i}.end" for i in ids])
        if got != exp:
            raise Refused(f"R07: node-{k} does not hold exactly its shard's stamps: missing {sorted(set(exp) - set(got))[:3]}, "
                          f"extra {sorted(set(got) - set(exp))[:3]}")
        st, en = {}, {}
        for i in ids:
            for d, suf in ((st, "start"), (en, "end")):
                s = t.text(f"{pre}{i}.{suf}")
                if not rp.STAMP_RE.fullmatch(s):
                    raise Refused(f"R07: node-{k}/{i}.{suf} is not one epoch number: [{s[:40]!r}]")
                d[i] = float(s)
            if not en[i] > st[i]:
                raise Refused(f"R07: node-{k}/{i}: end {en[i]} is not after start {st[i]}")
        secs = [en[i] - st[i] for i in ids]
        row_s.update({i: en[i] - st[i] for i in ids})
        run_facts[f"node-{k}"] = {"tasks": len(ids), "first_start": min(st.values()), "last_end": max(en.values()),
                                  "span_s": round(max(en.values()) - min(st.values()), 3),
                                  "task_s_sum": round(sum(secs), 3), "task_s_max": round(max(secs), 3)}
    checks.append("R07")

    need = [f"root/fs4_t0_{kind}_{job}.out.txt", L + "env.log.txt", L + "readout.log.txt", L + "SHA256SUMS"]
    if kind == "smoke":
        need.append(L + "truth-control.json")
    miss = [n for n in need if n not in t.files]
    if miss:
        raise Refused(f"R08: the receipt lacks {miss}")
    outs = sorted(n for n in t.files if re.fullmatch(r"root/fs4_t0_[a-z]+_[0-9]+\.out\.txt", n))
    if outs != [f"root/fs4_t0_{kind}_{job}.out.txt"]:
        raise Refused(f"R08: the job logs are {outs}, not this job's alone")
    sums = t.text(L + "SHA256SUMS").splitlines()
    bad = [s for s in sums if not SUMS_LINE.fullmatch(s)]
    if bad or not sums:
        raise Refused(f"R08: SHA256SUMS is empty or has a line that is not `<sha256>  runs/<path>.npz`: {bad[:2]}")
    checks.append("R08")

    readout_rc = (t.text(L + "READOUT") or "").rstrip("\n")
    if readout_rc not in ("0", "3", "4"):
        raise Refused(f"R09: READOUT is [{readout_rc[:20]}], not 0, 3 or 4")
    checks.append("R09")

    at_m = {f: sha256((nd / f).read_bytes()) for f in ("fs4_readout.py", "fs4_manifest.py")}
    man, man_raw = load_json(t, f"root/read/fs4-manifest-{kind}.json", "R10")
    if man.get("schema") != MANIFEST_SCHEMA or man.get("mode") != kind:
        raise Refused(f"R10: the manifest is schema {man.get('schema')!r} mode {man.get('mode')!r}, not {MANIFEST_SCHEMA} {kind}")
    if man.get("code_sha256") != {"fs4_manifest.py": at_m["fs4_manifest.py"]}:
        raise Refused("R10: the manifest's code_sha256 is not fs4_manifest.py's sha256 at M")
    checks.append("R10")

    ro, ro_raw = load_json(t, f"root/read/fs4-readout-{kind}.json", "R11")
    if ro.get("schema") != READOUT_SCHEMA or ro.get("mode") != rmode:
        raise Refused(f"R11: the readout is schema {ro.get('schema')!r} mode {ro.get('mode')!r}, not {READOUT_SCHEMA} {rmode}")
    mref = ro.get("manifest")
    if not isinstance(mref, dict) or not isinstance(mref.get("path"), str) \
            or not mref["path"].endswith(f"/read/fs4-manifest-{kind}.json") or mref.get("sha256") != sha256(man_raw):
        raise Refused("R11: the readout does not name the committed manifest by path and sha256")
    if ro.get("code_sha256") != at_m:
        raise Refused("R11: the readout's code_sha256 is not fs4_readout.py's and fs4_manifest.py's sha256 at M")
    checks.append("R11")

    verdict = ro.get("verdict")
    if not isinstance(verdict, str) or verdict not in VERDICTS[kind]:
        raise Refused(f"R12: {verdict!r} is not a verdict fs4_readout.py writes in {rmode} mode")
    expect_rc = "0" if verdict == pass_verdict else "3" if verdict == "INCOMPLETE" else "4"
    if readout_rc != expect_rc:
        raise Refused(f"R12: READOUT {readout_rc} does not agree with the readout's verdict {verdict!r}")
    mv = man.get("verdict")
    if (verdict == "INCOMPLETE" and mv != "INCOMPLETE") or (mv == "INCOMPLETE" and verdict not in ("INCOMPLETE", "STOP")) \
            or (mv not in ("BUILT", "INCOMPLETE") and verdict != "STOP"):
        raise Refused(f"R12: the readout's verdict {verdict!r} is not what fs4_readout.manifest_gate makes of a "
                      f"manifest whose verdict is {mv!r}")
    checks.append("R12")

    fresh = None
    if kind == "full":
        fresh = freshness(repo, smoke_rel, q, nd, shard_rows, row_s, sums, L)
        checks.append("R13")

    return {"tree": t, "job": job, "checks": checks, "run": run_facts, "readout": ro, "readout_raw": ro_raw,
            "manifest": man, "manifest_raw": man_raw, "sums": sums, "readout_rc": readout_rc, "code_at_m": at_m,
            "queue_rows": len(queue_rows), "shard_rows": len(shard_rows), "pass_verdict": pass_verdict,
            "freshness": fresh}


def sums_map(lines: list[str], what: str) -> dict[str, str]:
    out = {}
    for s in lines:
        h, path = s.split("  ", 1)
        if path in out:
            raise Refused(f"R13: {what} lists {path} twice")
        out[path] = h
    return out


def freshness(repo: Path, smoke_rel: str | None, q: Path, nd: Path, shard_rows: list[str], row_s: dict,
              sums: list[str], L: str) -> dict:
    """R13 (the module docstring): the FULL's products were made by this job, not found on disk."""
    short = sorted(i for i in shard_rows if row_s[i] < MIN_ROW_S)
    if short:
        raise Refused(f"R13: {len(short)} row(s) took under {MIN_ROW_S} s between .start and .end, as a row that "
                      f"skipped an existing product would: {short[:3]}")
    if not smoke_rel:
        raise Refused("R13: a full readout needs --smoke-receipt (the committed smoke fetch of this root)")
    try:
        sm = check_receipt(repo, smoke_rel.rstrip("/"), "smoke", q, nd)
    except Refused as e:
        raise Refused(f"R13: the smoke receipt does not pass as a smoke: {e}")
    if sm["readout_rc"] != "0":
        raise Refused(f"R13: the smoke receipt's READOUT is {sm['readout_rc']}, not 0 (the FULL login requires 0)")
    prod = {}
    for l in (q / "products.tsv").read_text().splitlines():
        if l and not l.startswith("#"):
            c = l.split("\t")
            prod.setdefault(c[4], []).append(c[5])
    mine = [p for i in shard_rows for p in prod.get(i, [])]
    if len(mine) != len(shard_rows) or len(set(mine)) != len(mine):
        raise Refused(f"R13: at M, products.tsv does not give one product per row this job ran "
                      f"({len(mine)} products, {len(set(mine))} distinct, {len(shard_rows)} rows)")
    full = sums_map(sums, "SHA256SUMS")
    smoke = sums_map(sm["sums"], "the smoke's SHA256SUMS")
    missing = sorted(set(mine) - set(full))
    if missing:
        raise Refused(f"R13: SHA256SUMS lacks {len(missing)} product(s) of rows this job ran: {missing[:3]}")
    before = sorted(set(mine) & set(smoke))
    if before:
        raise Refused(f"R13: {len(before)} product(s) of rows this job ran were already in the smoke's SHA256SUMS, "
                      f"so they existed before the FULL: {before[:3]}")
    moved = sorted(p for p, h in smoke.items() if full.get(p) != h)
    if moved:
        raise Refused(f"R13: {len(moved)} smoke product(s) are not listed unchanged: {moved[:3]}")
    extra = sorted(set(full) - set(mine) - set(smoke))
    if extra:
        raise Refused(f"R13: SHA256SUMS lists {len(extra)} product(s) that no row made: {extra[:3]}")
    return {"min_row_s": MIN_ROW_S, "shortest_row_s": round(min(row_s[i] for i in shard_rows), 3),
            "products_made_by_this_job": len(mine), "smoke_products_unchanged": len(smoke),
            "smoke_receipt": smoke_rel.rstrip("/"), "smoke_job": sm["job"],
            "smoke_receipt_tree_at_head": sm["tree"].tree_id}


def abs_summary(v) -> dict:
    if not isinstance(v, list):
        raise TypeError(f"b_bkg holds a {type(v).__name__}, not a list")
    a = [abs(x) for x in v if isinstance(x, (int, float)) and not isinstance(x, bool)]
    return {"n": len(v), "n_numeric": len(a), "max_abs": max(a) if a else None,
            "median_abs": statistics.median(a) if a else None}


def field(d: dict, key: str, typ: type):
    """d[key] when it is a typ; an empty typ when it is absent or null; else TypeError (read 2: no `or {}` coercion)."""
    v = d.get(key)
    if v is None:
        return typ()
    if not isinstance(v, typ) or isinstance(v, bool):
        raise TypeError(f"{key} holds a {type(v).__name__}, not a {typ.__name__}")
    return v


def results(kind: str, ro: dict) -> dict:
    """The record's copy of the job's readout: verdicts and the T0 figures, as fs4_readout.py wrote them."""
    checks = field(ro, "checks", dict)
    out = {"verdict": ro.get("verdict"), "why": ro.get("why"),
           "failed_checks": sorted(k for k, c in checks.items() if isinstance(c, dict) and not c.get("pass")),
           "checks_passed": sorted(k for k, c in checks.items() if isinstance(c, dict) and c.get("pass")),
           "families": ro.get("families"), "families_not_credited": ro.get("families_not_credited"),
           "label": ro.get("label")}
    if kind == "full" and "g3b" in ro:   # t0()'s full return; its early FALLBACK/INVALID return has no figures
        g = field(ro, "g3b", dict)
        out["g3b"] = {k: g.get(k) for k in ("control_cell", "source", "informative", "stability", "bounds")}
        out["g3b"]["committed_fd_stab_control_max_abs_difference"] = field(g, "committed_fd_stab_control", dict).get("max_abs_difference")
        tb = field(ro, "t0b0_informativeness", dict)
        out["t0b0_reported_only"] = {k: tb.get(k) for k in ("fails_the_bars", "stability")}
        bb = field(ro, "b_bkg", dict)
        out["b_bkg_summary_by_this_driver"] = {c: abs_summary(field(bb, c, list)) for c in ("T0R", "T0B0")}
        out["b_bkg_E_bkg_products"] = bb.get("E_bkg_products")
        rc = field(ro, "repair_at_T0", dict)
        out["repair_at_T0"] = {v: {k: field(rc, v, dict).get(k) for k in ("n", "max", "median", "zero_denominator")}
                               for v in ("all_153", "union_22", "J85_J107_supported_11", "s5e_worst_12")}
        out["repair_at_T0"]["criterion"] = rc.get("criterion")
        sc = field(ro, "s_control", dict)
        out["s_control_T0R"] = sc.get("T0R")
        out["n_functionals"] = len(field(ro, "functional_names", list))
    return out


def build(repo: Path, rel: str, kind: str, m_src: Path, smoke_rel: str | None = None) -> tuple[dict, int]:
    with tempfile.TemporaryDirectory(prefix="t0ro-") as td:
        os.chmod(td, 0o700)
        nd, q = rp.regenerate_queue(m_src, Path(td))
        c = check_receipt(repo, rel, kind, q, nd, smoke_rel)
    ro = c["readout"]
    try:
        res = results(kind, ro)
    except (AttributeError, TypeError, OverflowError) as e:
        raise Refused(f"R11: a readout result field is not of the type fs4_readout.py writes ({type(e).__name__}: {e})")
    rec = {
        "schema": SCHEMA, "kind": kind, "receipt": rel, "receipt_tree_at_head": c["tree"].tree_id, "job": c["job"],
        "M": M, "code_sha256": {"t0_readout.py": sha256(Path(__file__).resolve().read_bytes()), **c["code_at_m"]},
        "receipt_checks_passed": c["checks"],
        "run": {"tasks_run_by_this_job": c["shard_rows"], "done_tasks_ended": c["queue_rows"], "nodes": c["run"],
                "lane_span_s": round(max(v["last_end"] for v in c["run"].values())
                                     - min(v["first_start"] for v in c["run"].values()), 3)},
        "products": {"SHA256SUMS_sha256": sha256(c["tree"].files[f"root/log-{kind}/SHA256SUMS"]), "npz": len(c["sums"])},
        "inputs": {"readout_json_sha256": sha256(c["readout_raw"]), "manifest_json_sha256": sha256(c["manifest_raw"]),
                   "manifest_verdict": c["manifest"].get("verdict"), "READOUT": c["readout_rc"],
                   "pins_read_by_the_readout": ro.get("pins")},
        "results": res,
    }
    if c["freshness"] is not None:
        rec["freshness"] = c["freshness"]
    rec["outcome"] = "PASS" if ro["verdict"] == c["pass_verdict"] else "RETURNS-TO-DIRECTOR"
    return rec, (RC_OK if rec["outcome"] == "PASS" else RC_OUTCOME)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False, description=__doc__.split("\n", 1)[0])
    ap.add_argument("--receipt", required=True)
    ap.add_argument("--kind", required=True, choices=sorted(KINDS))
    ap.add_argument("--smoke-receipt", default=None, help="full only: the committed smoke fetch OUT of the same root (R13)")
    ap.add_argument("--repo", type=Path, default=None, help="the checkout the receipt is committed in (default: this file's)")
    ap.add_argument("--m-src", type=Path, default=None, help="the repo to archive step-A's M from (default: --repo)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    ap.add_argument("--out-dir", type=Path, default=HERE, help="where --write writes the record (default: this package)")
    a = ap.parse_args(argv)
    if (a.kind == "full") != bool(a.smoke_receipt):
        ap.error("--smoke-receipt is required with --kind full and not allowed with --kind smoke (R13)")
    rel = a.receipt.rstrip("/")
    try:
        top = subprocess.run(["git", "-C", str((a.repo or HERE).resolve()), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True)
        if top.returncode != 0:
            raise Refused(f"--repo is not a git checkout: {top.stderr.strip()}")
        repo = Path(top.stdout.strip())
        rec, rc = build(repo, rel, a.kind, (a.m_src or repo).resolve(), a.smoke_receipt)
    except (Refused, rp.Refused) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return RC_REFUSED
    text = json.dumps(rec, indent=1, sort_keys=True, allow_nan=False) + "\n"
    name = f"first-results-{a.kind}-{rec['job']}.txt"
    sys.stdout.write(text)
    target = a.out_dir / name
    if a.check:
        t = subprocess.run(["git", "-C", str(a.out_dir), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        if t.returncode == 0:
            r = os.path.relpath(target.resolve(), t.stdout.strip())
            dirty = subprocess.run(["git", "-C", t.stdout.strip(), "status", "--porcelain", "--", r], capture_output=True, text=True).stdout
            got = None if dirty else subprocess.run(["git", "-C", t.stdout.strip(), "show", f"HEAD:{r}"], capture_output=True).stdout or None
        else:
            got = target.read_bytes() if target.is_file() else None
        if got != text.encode():
            print(f"CHECK FAIL: {target} is not what this receipt reads to", file=sys.stderr)
            return RC_CHECK
        print(f"CHECK OK: {name} is this receipt's record", file=sys.stderr)
        return rc
    if a.write:
        try:
            with open(target, "x") as f:
                f.write(text)
        except FileExistsError:
            print(f"REFUSED: {target} exists; the driver never overwrites a record", file=sys.stderr)
            return RC_REFUSED
    print(f"{rec['outcome']}: {a.kind} job {rec['job']} readout verdict {rec['results']['verdict']}"
          f"{' (record written: ' + str(target) + ')' if a.write else ''}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
