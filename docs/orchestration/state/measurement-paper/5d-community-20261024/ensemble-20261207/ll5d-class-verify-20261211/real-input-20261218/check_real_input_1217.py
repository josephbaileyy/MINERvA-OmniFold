#!/usr/bin/env python3
"""verify_ll5d_class's C-RERUN check (``rerun_result``) on REAL rerun-check results: the LL5D rerun set's 12-17
production fetch (KI 157).

    python3 -I -B check_real_input_1217.py > real-input-1217.txt

The source is ``ll5d-launch-run-20261217/fetch-20261217T182611Z/s.out`` (PW ``ensemble-ll5d-rerun-20261217T142204Z``).
Each ``== FILE <path> sha256=<h> bytes=<n>`` block named ``main/task-K/rerun/<name>.json`` is recovered byte-exact
(the bytes must hash to <h> and to the fetch's own MANIFEST row, or this refuses, exit 2) and written to a temporary
directory laid out as the PW. The members are the ones the fetch holds; none is named here.

For each, this runs ``rerun_result`` imported unchanged from ``../verify_ll5d_class.py``, with the frozen roster's
reference (``roster_classes`` of the class verifier's pinned roster) and the product sha256 the fetch MANIFEST prints for
``main/task-K/<name>/<name>.npz``. Expected: no finding, and the digest equals the file's sha256. Three mutants of each
real call must each be caught: a wrong reference, a wrong product sha256, and the bare name in place of the product
file name. The fetch must hold both LL5D checker schemas (``ensemble-fixval/1``, ``ensemble-cbind/1``): before KI 157's
fix every one of these members failed C-RERUN on the schema alone.

Not exercised: the run records (the fetch lists ``RUN-*.json`` by hash only) and the class verifier's (B) bindings,
which the production verify run checks on NERSC (DIR-RULING-LL5D-RUNREC-FIELDS-1218).
Exit 0 if every expectation holds; 1 if one fails; 2 if the inputs refuse.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parents[1]
SOUT = ENS / "ll5d-launch-run-20261217" / "fetch-20261217T182611Z" / "s.out"
VERIFY = HERE.parent / "verify_ll5d_class.py"
FILE_RE = re.compile(rb"^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n", re.M)
RERUN_RE = re.compile(r"main/task-(\d+)/rerun/([A-Za-z0-9_.+-]+)\.json")
MANIFEST = b"\n== MANIFEST "
WANT_SCHEMAS = {"ensemble-fixval/1", "ensemble-cbind/1"}


class Refused(Exception):
    pass


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def manifest_of(raw: bytes) -> dict:
    """The fetch's own trailer MANIFEST (the LAST one): path -> sha256 (None for a size-only row)."""
    k = raw.rfind(MANIFEST)
    if k < 0:
        raise Refused("the fetch has no MANIFEST")
    out = {}
    for line in raw[raw.index(b"\n", k + 1) + 1:].decode(errors="replace").splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            out[parts[2]] = parts[0] if re.fullmatch(r"[0-9a-f]{64}", parts[0]) else None
    return out


def recover(raw: bytes, manifest: dict, pw: Path) -> dict:
    """{(task, name): (path under pw, sha256)} of every rerun-check block, byte-exact and MANIFEST-bound."""
    out = {}
    for m in FILE_RE.finditer(raw[:raw.rfind(MANIFEST)]):
        rel, want, n = m[1].decode(), m[2].decode(), int(m[3])
        hit = RERUN_RE.fullmatch(rel)
        if not hit:
            continue
        body = raw[m.end():m.end() + n]
        if hashlib.sha256(body).hexdigest() != want or manifest.get(rel) != want:
            raise Refused(f"{rel}: the block does not re-hash to its header and MANIFEST sha256")
        key = (int(hit[1]), hit[2])
        if key in out and out[key][1] != want:
            raise Refused(f"{rel}: two different blocks")
        p = pw / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body)
        out[key] = (p, want)
    return out


def main() -> int:
    try:
        raw = SOUT.read_bytes()
        v = load(VERIFY, "verify_ll5d_class")
        classes = v.roster_classes(v.load_verifier())
        manifest = manifest_of(raw)
        with tempfile.TemporaryDirectory() as t:
            pw = Path(t) / "ensemble-ll5d-rerun-20261217T142204Z"
            got = recover(raw, manifest, pw)
            if not got:
                raise Refused("the fetch holds no rerun-check block")
            print(f"source {SOUT.relative_to(ENS)} sha256 {hashlib.sha256(raw).hexdigest()}")
            print(f"verifier {VERIFY.name} sha256 {hashlib.sha256(VERIFY.read_bytes()).hexdigest()}")
            print(f"rerun-check results: {len(got)} distinct")
            ok, schemas = True, set()
            for (k, name), (path, digest) in sorted(got.items()):
                product = f"{name}.npz"
                if product not in classes:
                    raise Refused(f"task {k}: {product} is in no LL5D roster class")
                slug, ref = classes[product]
                psha = manifest.get(f"main/task-{k}/{name}/{product}")
                if psha is None:
                    raise Refused(f"task {k}: the MANIFEST holds no sha256 for the product")
                schema = json.loads(path.read_bytes()).get("schema")
                schemas.add(schema)
                d, bad = v.rerun_result(path, product, ref, psha, pw)
                caught = [bool(v.rerun_result(path, product, "0" * 64, psha, pw)[1]),
                          bool(v.rerun_result(path, product, ref, "0" * 64, pw)[1]),
                          bool(v.rerun_result(path, name, ref, psha, pw)[1])]
                this = not bad and d == digest and all(caught)
                ok &= this
                print(f"task {k} class {slug} schema {schema}: findings {bad}, digest {d[:12]} == file "
                      f"{digest[:12]}, mutants caught {caught} -> {'OK' if this else 'UNEXPECTED'}")
            both = WANT_SCHEMAS <= schemas
            ok &= both
            print(f"schemas {sorted(schemas)}: both LL5D checker schemas present -> {'OK' if both else 'UNEXPECTED'}")
    except (Refused, OSError, ValueError, KeyError) as exc:
        print(f"REFUSED: {type(exc).__name__}: {exc}")
        return 2
    print("RESULT: " + ("every expectation holds" if ok else "an expectation FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
