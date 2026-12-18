#!/usr/bin/env python3
"""E, the node-class witness: the job's pre-step and compare (STEP4-T1-INTERFACE-SPEC-ERRATUM-3.md; LR 2026-12-15).

Run as ``python3 -I e_witness.py <command> --nd <M checkout>/nd-unfolding ...``. Isolated mode puts neither this file's
directory nor any deploy on sys.path; ``--nd`` is inserted alone, so ``fs4_manifest`` and ``fs4t1_manifest`` come from
the pinned compare checkout and from nowhere else (LR's condition), and their sha256 must equal the pins.

    pre      --nd ND --pins PINS --deploy-t0 D0 --deploy-e1 D1 --record OUT.json
    compare  --nd ND --pins PINS --witness W --record OUT.json
    argv     --pins PINS --row ID --witness W --shm S     (NUL-separated argv on stdout; no --nd, no record)

``argv`` gives a row's committed argv with ONLY its output moved under the witness root: a T0 row's one ``--out``
(which must sit under the T0 root) becomes ``W/<the same path below the root>``; E1's ``{W}`` and ``{SHM}`` placeholders
are filled. Nothing else in the argv changes (``--tag`` included: it names the product and is in meta).

``pre`` checks, in LR's order, and stops at the first failure (exit 3, the record says which):
  1. each deploy is at its pin and clean (git, without refreshing the index), and the compare files are their pins;
  2. each reference's bytes have the pinned sha256 (its run's SHA256SUMS line);
  3. erratum 3's code identity: every digest in the reference's ``code_sha256``, ``fs4.code_sha256`` and
     ``stability_probe.code_sha256`` equals that file's bytes at the row's deploy (a key with no declared file stops);
  4. the root-leaf check: flatten each reference's meta with ``fs4_manifest._flatten``, drop EXCLUDED, and list every
     leaf whose value holds a run root; inside a leaf, an index-aware walk names each place the root occurs. E1's places
     must be exactly the four forcedbins paths; C3's and closure's must be none;
  5. the 13 edges files E1 reads in place have their pinned sha256;
  6. RECORD ONLY, never a stop (LR's owner read, MINOR 3): every input file a row names that no pin covers (absolute
     paths in its pinned argv, its reference's ``fs4.opened``, ``hypothesis.path`` and ``alternative.path``; none under
     a run root or /dev/shm), each with its stat identity and, up to INPUT_SHA_MAX bytes, its sha256.
A run root is matched as a whole path (``names_root``): followed by the end of the string or by a character that cannot
continue a path name, so ``.../fs4-20261210-deploy`` does not name the root ``.../fs4-20261210`` (LR, MINOR 2).
``compare`` runs ``fs4t1_manifest.compare_witness`` unchanged on each (witness product, reference) pair.

MEASURES: identity and equality of bytes. CANNOT AUTHORIZE: a binding (the compute-director accepts the witness).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOTS = ("/pscratch/sd/j/josephrb/pfbs-20261210", "/pscratch/sd/j/josephrb/fs4-20261210")
E1_PLACES = ("estimator_params[0].forcedbins_filename", "estimator_params[1].forcedbins_filename",
             "estimator_params[2].forcedbins_filename", "refinement.classifier_params.forcedbins_filename")
FACTOR_KEYS = ("candidate", "candidate_refine_override")  # cell factors stored in code_sha256, not digests
_HEX64 = frozenset("0123456789abcdef")


class Stop(Exception):
    pass


def load_compare(nd: str, pins: dict):
    nd_path = Path(nd).resolve()
    for rel, want in pins["compare"]["sha256"].items():
        got = hashlib.sha256((nd_path.parent / rel).read_bytes()).hexdigest()
        if got != want:
            raise Stop(f"compare file {rel} is {got}, not its pin {want}")
    sys.path.insert(0, str(nd_path))
    import fs4_manifest as M  # noqa: E402
    import fs4t1_manifest as T  # noqa: E402
    for mod in (M, T):
        if Path(mod.__file__).resolve().parent != nd_path:
            raise Stop(f"{mod.__name__} was imported from {mod.__file__}, not from {nd_path}")
    return M, T


def git_state(d: str) -> tuple[str, str]:
    def run(*a):
        r = subprocess.run(["git", "-C", d, "-c", "core.fsmonitor=false", *a], capture_output=True, text=True,
                           check=False)
        if r.returncode != 0:
            raise Stop(f"git {' '.join(a)} in {d}: rc {r.returncode}")
        return r.stdout
    return run("rev-parse", "HEAD").strip(), run("--no-optional-locks", "status", "--porcelain")


def is_digest(v) -> bool:
    return isinstance(v, str) and len(v) == 64 and set(v) <= _HEX64


def code_files(meta: dict) -> dict:
    """{key: digest} of every code digest a reference records; anything else in those blocks stops."""
    out = {}
    for where, block in (("code_sha256", meta.get("code_sha256")), ("fs4.code_sha256", (meta.get("fs4") or {}).get(
            "code_sha256"))):
        if block is None:
            continue
        if not isinstance(block, dict) or not block:
            raise Stop(f"meta.{where} is not a non-empty object")
        for k, v in block.items():
            if where == "code_sha256" and k in FACTOR_KEYS:
                continue
            if not is_digest(v):
                raise Stop(f"meta.{where}.{k} is not a sha256: {v!r}")
            if k in out and out[k] != v:
                raise Stop(f"{k} has two different digests in one reference")
            out[k] = v
    sp = (meta.get("stability_probe") or {}).get("code_sha256")
    if sp is not None:
        if not is_digest(sp):
            raise Stop(f"meta.stability_probe.code_sha256 is not a sha256: {sp!r}")
        out["stability_probe.code_sha256"] = sp
    if not out:
        raise Stop("the reference records no code digest")
    return out


def names_root(s: str, root: str) -> bool:
    """``root`` occurs in ``s`` as a whole path: followed by the end, "/" or any character that cannot continue a name."""
    return re.search(re.escape(root) + r"(?![A-Za-z0-9_.-])", s) is not None


def places(value, root: str, prefix: str) -> list[str]:
    """Every place inside one leaf's value whose string names ``root``, named with list indices."""
    if isinstance(value, dict):
        return [p for k, v in value.items() for p in places(v, root, f"{prefix}.{k}")]
    if isinstance(value, list):
        return [p for i, v in enumerate(value) for p in places(v, root, f"{prefix}[{i}]")]
    return [prefix] if isinstance(value, str) and names_root(value, root) else []


def root_places(M, meta: dict) -> list[dict]:
    out = []
    for path, value in M._flatten(meta).items():
        if M._excluded(path):
            continue
        for root in ROOTS:
            if root in json.dumps(value):
                out += [{"leaf": ".".join(path), "place": p, "root": root} for p in places(value, root, ".".join(path))]
    return out


def check_roots(found: dict) -> None:
    """LR: E1's root places are exactly the four forcedbins paths; every other row's are none."""
    if set(found) != {"E1_-", "fs4_T0B0_C3_s800008", "fs4_T0B0_B_closure_nuwro"}:
        raise Stop(f"the root-leaf check saw rows {sorted(found)}, not the three")
    for tid, lst in found.items():
        got = sorted(x["place"] for x in lst)
        want = sorted(E1_PLACES) if tid == "E1_-" else []
        if got != want:
            raise Stop(f"{tid}: the run root occurs at {got}, not exactly at {want}")


def sha_file(M, path: str) -> str:
    return hashlib.sha256(M.read_bytes(path)).hexdigest()


INPUT_SHA_MAX = 64 << 20


def input_paths(rows: dict, metas: dict) -> dict:
    """Per row, the absolute input paths it names that no pin covers (step 6)."""
    out = {}
    for tid, r in rows.items():
        m = metas[tid]
        cand = [x for x in r["argv"] if isinstance(x, str)]
        cand += [x for x in ((m.get("fs4") or {}).get("opened") or []) if isinstance(x, str)]
        cand += [(m.get(k) or {}).get("path") for k in ("hypothesis", "alternative")]
        out[tid] = sorted({x for x in cand if isinstance(x, str) and x.startswith("/") and not x.startswith("/dev/shm/")
                           and not any(names_root(x, root) for root in ROOTS)})
    return out


def file_identity(M, path: str) -> dict:
    """stat identity, and the sha256 of a regular file of at most INPUT_SHA_MAX bytes; an error is recorded, never raised."""
    try:
        st = os.stat(path)
    except OSError as e:
        return {"path": path, "error": e.strerror or str(e)}
    rec = {"path": path, "size": st.st_size, "mtime_ns": st.st_mtime_ns, "dev": st.st_dev, "ino": st.st_ino,
           "link": os.path.islink(path)}
    if not os.path.isfile(path):
        rec["kind"] = "not a regular file"
    elif st.st_size > INPUT_SHA_MAX:
        rec["sha256"] = None
        rec["sha256_skipped"] = f"larger than {INPUT_SHA_MAX} bytes"
    else:
        try:
            rec["sha256"] = sha_file(M, path)
        except OSError as e:
            rec["error"] = e.strerror or str(e)
    return rec


def pre(a, pins: dict, rec: dict) -> dict:
    """Fills ``rec`` step by step, so a stop keeps the steps that passed (and step 4's places when it fails)."""
    rec["steps"] = []
    M, _ = load_compare(a.nd, pins)
    rows = {**{tid: {**r, "deploy": a.deploy_t0, "deploy_pin": pins["t0"]["pin"]} for tid, r in pins["t0"]["rows"].items()},
            "E1_-": {**pins["e1"], "deploy": a.deploy_e1, "deploy_pin": pins["e1"]["pin"]}}
    # 1. deploys
    for d, pin in ((a.deploy_t0, pins["t0"]["pin"]), (a.deploy_e1, pins["e1"]["pin"])):
        if os.path.islink(d) or not os.path.isdir(d):
            raise Stop(f"deploy {d} is not a directory (or is a link)")
        head, st = git_state(d)
        if head != pin or st:
            raise Stop(f"deploy {d} is at {head} (pin {pin}), status {st[:300]!r}")
    rec["steps"].append({"step": 1, "ok": True, "deploys": {a.deploy_t0: pins["t0"]["pin"], a.deploy_e1: pins["e1"]["pin"]}})
    # 2. references
    metas = {}
    for tid, r in rows.items():
        got = sha_file(M, r["reference"])
        if got != r["reference_sha256"]:
            raise Stop(f"{tid}: reference {r['reference']} is {got}, not its SHA256SUMS line {r['reference_sha256']}")
        metas[tid] = M.read_product(r["reference"])["meta"]
    rec["steps"].append({"step": 2, "ok": True, "references": {t: r["reference_sha256"] for t, r in rows.items()}})
    # 3. code identity
    ident = {}
    for tid, r in rows.items():
        files = r["code_files"]
        matched = {}
        for key, digest in code_files(metas[tid]).items():
            rel = files.get(key)
            if rel is None:
                raise Stop(f"{tid}: the reference records {key}, which the pins map to no file")
            got = hashlib.sha256((Path(r["deploy"]) / rel).read_bytes()).hexdigest()
            if got != digest:
                raise Stop(f"{tid}: {rel} at {r['deploy']} is {got}, the reference recorded {digest}")
            # the deploy is at deploy_pin (step 1), so the pair pins a git object: with `revision` the repo's
            # hash-binding check verifies it by `git show <revision>:<file>`, not against today's worktree (the
            # 2026-12-18 fetch's pre.json, OMITTED.txt; DIR-RULING-EW-SRUN-EXPORT-1218 (5))
            matched[key] = {"file": rel, "sha256": digest, "revision": r["deploy_pin"]}
        ident[tid] = matched
    rec["steps"].append({"step": 3, "ok": True, "code_identity": ident})
    # 4. root leaves
    found = {tid: root_places(M, metas[tid]) for tid in rows}
    try:
        check_roots(found)
    except Stop:
        rec["steps"].append({"step": 4, "ok": False, "root_places": found})
        raise
    rec["steps"].append({"step": 4, "ok": True, "root_places": found})
    # 5. edges in place
    for name, digest in pins["e1"]["edges_sha256"].items():
        got = sha_file(M, f"{pins['e1']['edges_dir']}/{name}")
        if got != digest:
            raise Stop(f"edges/{name} is {got}, not its committed {digest}")
    rec["steps"].append({"step": 5, "ok": True, "edges": len(pins["e1"]["edges_sha256"])})
    # 6. inputs no pin covers: recorded, never a stop
    rec["steps"].append({"step": 6, "ok": True, "record_only": True,
                         "inputs": {tid: [file_identity(M, x) for x in xs] for tid, xs in input_paths(rows, metas).items()}})
    rec["ok"] = True
    return rec


def compare(a, pins: dict, out: dict) -> dict:
    """Fills ``out`` row by row, so a stop keeps the rows already compared."""
    out["rows"] = {}
    M, T = load_compare(a.nd, pins)
    pairs = {tid: (f"{a.witness}/{r['out_rel']}", r["reference"]) for tid, r in pins["t0"]["rows"].items()}
    pairs["E1_-"] = (f"{a.witness}/{pins['e1']['out_rel']}", pins["e1"]["reference"])
    for tid, (new, old) in pairs.items():
        n, o = M.read_product(new), M.read_product(old)
        res = T.compare_witness(n, o)
        out["rows"][tid] = {"witness": new, "witness_sha256": n["sha256"], "reference": old,
                            "reference_sha256": o["sha256"], **res}
    out["equal"] = all(r["equal"] for r in out["rows"].values())
    return out


def row_argv(pins: dict, row: str, witness: str, shm: str) -> list[str]:
    if not witness.startswith("/") or witness.rstrip("/") != witness or not shm.startswith("/dev/shm/"):
        raise Stop("the witness root must be absolute (no trailing /) and the workdir under /dev/shm/")
    if any(witness == r or witness.startswith(r + "/") or r.startswith(witness + "/") for r in ROOTS):
        raise Stop(f"the witness root {witness} overlaps a reference root")
    if row == "E1_-":
        argv = list(pins["e1"]["argv"])
        if argv.count("{SHM}") != 1 or sum(x.count("{W}") for x in argv) != 1 or argv[argv.index("--out") + 1] \
                != "{W}/runs/E1":
            raise Stop("E1's pinned argv does not hold exactly one {SHM} and one {W}, at --out")
        if argv[0] != "nd-unfolding/fb_pilot_s.py":
            raise Stop("E1's pinned argv does not start with nd-unfolding/fb_pilot_s.py")
        return [x.replace("{W}", witness) if x.startswith("{W}") else (shm if x == "{SHM}" else x) for x in argv]
    r = pins["t0"]["rows"].get(row)
    if r is None:
        raise Stop(f"unknown row {row!r}")
    argv, root = list(r["argv"]), pins["t0"]["root"]
    if argv.count("--out") != 1:
        raise Stop(f"{row}: not exactly one --out")
    i = argv.index("--out") + 1
    if argv[i] != f"{root}/{r['out_dir_rel']}":
        raise Stop(f"{row}: --out {argv[i]} is not {root}/{r['out_dir_rel']}")
    argv[i] = f"{witness}/{r['out_dir_rel']}"
    if any(names_root(x, root) for j, x in enumerate(argv) if j != i):
        raise Stop(f"{row}: the T0 root appears in the argv outside --out")
    if "/" in argv[0]:
        raise Stop(f"{row}: the queue's script column {argv[0]!r} is not a bare name")
    return [f"nd-unfolding/{argv[0]}", *argv[1:]]  # the parent runs python3 "nd-unfolding/${cols[2]}" from the deploy


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("command", choices=("pre", "compare", "argv"))
    ap.add_argument("--nd")
    ap.add_argument("--pins", required=True)
    ap.add_argument("--record")
    ap.add_argument("--deploy-t0")
    ap.add_argument("--deploy-e1")
    ap.add_argument("--witness")
    ap.add_argument("--row")
    ap.add_argument("--shm")
    a = ap.parse_args(argv)
    if a.command == "argv":
        try:
            out = row_argv(json.loads(Path(a.pins).read_text()), a.row or "", a.witness or "", a.shm or "")
        except Stop as exc:
            print(f"STOP: {exc}", file=sys.stderr)
            return 3
        sys.stdout.write("".join(x + "\0" for x in out))
        return 0
    if not a.nd or not a.record:
        print("STOP: pre and compare need --nd and --record", file=sys.stderr)
        return 3
    if Path(a.record).exists():
        print(f"STOP: {a.record} exists", file=sys.stderr)
        return 3
    pins = json.loads(Path(a.pins).read_text())
    rec = {"schema": f"e-witness-{a.command}/1"}
    try:
        if a.command == "pre":
            if not (a.deploy_t0 and a.deploy_e1):
                raise Stop("pre needs --deploy-t0 and --deploy-e1")
            pre(a, pins, rec)
        else:
            if not a.witness:
                raise Stop("compare needs --witness")
            compare(a, pins, rec)
    except Stop as exc:
        rec.update(ok=False, stop=str(exc))
    except Exception as exc:  # any other failure is a stop too, recorded
        rec.update(ok=False, stop=f"{type(exc).__name__}: {exc}")
    fd = os.open(a.record, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o644)
    with os.fdopen(fd, "w") as fh:
        fh.write(json.dumps(rec, indent=1, sort_keys=True, default=str) + "\n")
    if rec.get("ok") is False:
        print(f"STOP: {rec['stop']}", file=sys.stderr)
        return 3
    if a.command == "compare" and not rec["equal"]:
        print("DIFFERENT: at least one row is not bit-equal", file=sys.stderr)
        return 4
    print(f"OK: {a.command}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
