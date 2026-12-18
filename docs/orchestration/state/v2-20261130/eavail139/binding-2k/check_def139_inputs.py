#!/usr/bin/env python3
"""Step 2k, C-DEF on the node: before the PV prep reads them, every 5D prediction the 139 config names (the reference
and each vertex) must carry ONE E_avail pion mass in its own label, DEF 139's 0.13957, and the config's sha256.

The label is read exactly as f0_ratio139.read_prediction reads it (meta_json definitions.eavail, through
ratio_guard139.label_masses), so the two 139 packages share one reading. A 135 product (label 0.135), an unlabeled
product or a sha256 other than the config's is a refusal (exit 3), and nothing after it runs.

One narrow exception (DIR-RULING-2K-CDEF-PROVENANCE-1218): order 3's flux-fixed GiBUU product
(gen5d_flux_supplement.py cmd_gibuu, schema gen5d-fluxfix-gibuu/v1) carries no `definitions` key in its meta. A product
whose meta has NO `definitions` key passes only if ALL hold: its meta is that schema; it names pre_fix_product {absolute
path, 64-hex sha256} in canonical form; that path is in the product's own root's gen5d/ (where order 3 wrote it), a
regular file with no link in its path; it is opened ONCE (no follow, no block) and the opened file must be that same
regular file (fstat dev/ino == lstat), unchanged while read and still at the path after; THOSE bytes re-hash to the
sha256 and are parsed exactly as f0_ratio139.read_prediction parses a prediction, whose own label must name exactly one
mass, 0.13957. Anything else, including any exception, refuses 3 (read r2, 2026-12-18). The route is printed (stdout, job.out) for
each such slot. A product WITH a `definitions` key is read as before: a null, empty, malformed, 135 or two-mass label of
its own, or a `definitions` that is not an object, is never sent this way (read r1, 2026-12-18).

  check_def139_inputs.py --config config-139.json
"""
import argparse
import hashlib
import io
import json
import math
import os
import re
import stat
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "binding-f0-ratios"))
import f0_ratio139  # noqa: E402
import ratio_guard139  # noqa: E402

WANT = ratio_guard139.MASS_TEXT["139"]
FLUXFIX_SCHEMA = "gen5d-fluxfix-gibuu/v1"   # the one producer whose meta omits definitions (KNOWN_ISSUES, LR)
Stop = f0_ratio139.Stop


def load(path: Path):
    """(npz, meta, sha256) of one prediction's bytes, as f0_ratio139.read_prediction parses them."""
    data, digest = f0_ratio139.read_bytes(path)
    try:
        z = np.load(io.BytesIO(data), allow_pickle=False)
        meta = json.loads(str(z["meta_json"]))
    except Exception as e:   # noqa: BLE001  any parse failure is a refusal (read r2: BadZipFile, OverflowError)
        raise Stop(f"{path}: not a 5D prediction ({e!r})")
    if not isinstance(meta, dict):
        raise Stop(f"{path}: its meta_json is not an object")
    return z, meta, digest


def structure(where, z):
    """read_prediction's structural checks (f0_ratio139.py:148-158), plus a positive shape: (shape, edges, x, w2)."""
    try:
        shape = tuple(int(v) for v in z["shape"])
        edges = [np.asarray(z[f"edges_{a}"], float) for a in f0_ratio139.AXES]
        x = np.asarray(z["xsec_flat"], float)
        w2 = np.asarray(z["sumw2_flat"], float)
    except Exception as e:   # noqa: BLE001  (read r2: an inf in shape raised OverflowError)
        raise Stop(f"{where}: not a 5D prediction ({e!r})")
    if len(shape) != 5 or any(n <= 0 for n in shape) or tuple(len(e) - 1 for e in edges) != shape \
            or x.size != math.prod(shape) or w2.size != x.size:
        raise Stop(f"{where}: shape {shape} does not match its edges, xsec_flat or sumw2_flat")
    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(w2)) and np.all(w2 >= 0)):
        raise Stop(f"{where}: xsec_flat or sumw2_flat is not finite (or sumw2 < 0)")
    return shape, edges, x, w2


def prediction_from(data: bytes, where: str) -> dict:
    """f0_ratio139.read_prediction (f0_ratio139.py:143-164) on bytes already read and hashed: the structure, then its
    own label, which must name exactly one mass (test_binding_2k CDefProvenance checks the two agree)."""
    try:
        z = np.load(io.BytesIO(data), allow_pickle=False)
        meta = json.loads(str(z["meta_json"]))
    except Exception as e:   # noqa: BLE001
        raise Stop(f"{where}: not a 5D prediction ({e!r})")
    structure(where, z)
    d = meta.get("definitions") if isinstance(meta, dict) else None
    if d is not None and not isinstance(d, dict):
        raise Stop(f"{where}: its `definitions` is not an object: {d!r}")
    label = (d or {}).get("eavail")
    found = ratio_guard139.label_masses(label)
    if len(found) != 1:
        raise Stop(f"{where}: the E_avail label names pion masses {found}, not exactly one: {label!r}")
    return {"mass_text": found[0]}


def unlabeled(meta: dict) -> bool:
    """True only if the meta has no `definitions` key at all (order 3's GiBUU flux-fix meta). A `definitions` that is
    present (null, a non-object, or an object with a null or missing eavail) is the product's own and is read."""
    return "definitions" not in meta


def read_pre(name: str, path: Path, pre: str) -> bytes:
    """The pre-fix product's bytes: a regular file in the product's own root's gen5d/, with no link in its path, opened
    once; the file opened must be the file checked, unchanged while read and still at the path after, the same file
    with the same size, mtime and ctime (reads r2-r3). A change after this last lstat is outside any check; the job
    never reads the pre-fix's bytes, only C-DEF does, for its label."""
    p = Path(pre)
    root = Path(os.path.abspath(path)).parent.parent
    if p.parent.name != "gen5d" or p.parent.parent != root:
        raise Stop(f"{name} {path}: its pre-fix product {pre} is not in its own root's gen5d/ ({root}/gen5d)")
    try:
        st = os.lstat(p)
        real = os.path.realpath(p)
    except OSError as e:
        raise Stop(f"{name} {path}: its pre-fix product {pre} is unreadable ({e})")
    if not stat.S_ISREG(st.st_mode):
        raise Stop(f"{name} {path}: its pre-fix product {pre} is not a regular file (or is a link)")
    if real != pre:
        raise Stop(f"{name} {path}: its pre-fix product {pre} has a link in its path (it resolves to {real})")
    try:
        fd = os.open(pre, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0))
    except OSError as e:
        raise Stop(f"{name} {path}: its pre-fix product {pre} is unreadable ({e})")
    try:
        fst = os.fstat(fd)
        if not stat.S_ISREG(fst.st_mode) or (fst.st_dev, fst.st_ino) != (st.st_dev, st.st_ino):
            raise Stop(f"{name} {path}: the file opened at {pre} is not the regular file checked there "
                       "(it changed between lstat and open)")
        with os.fdopen(fd, "rb", closefd=False) as fh:
            data = fh.read()
        end = os.fstat(fd)
    finally:
        os.close(fd)
    if len(data) != fst.st_size or (end.st_size, end.st_mtime_ns) != (fst.st_size, fst.st_mtime_ns):
        raise Stop(f"{name} {path}: its pre-fix product {pre} changed while it was read")
    try:
        after = os.lstat(p)
    except OSError as e:
        raise Stop(f"{name} {path}: its pre-fix product {pre} vanished while it was read ({e})")
    if (after.st_dev, after.st_ino) != (st.st_dev, st.st_ino):
        raise Stop(f"{name} {path}: its pre-fix product {pre} was replaced while it was read")
    if (after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (fst.st_size, fst.st_mtime_ns, fst.st_ctime_ns):
        raise Stop(f"{name} {path}: its pre-fix product {pre} was rewritten in place while it was read")
    return data


def by_provenance(name: str, path: Path) -> dict:
    """A product with no label of its own: its pre-fix product's label, under every condition of the ruling."""
    z, meta, digest = load(path)
    if not unlabeled(meta):
        raise Stop(f"{name} {path}: has a `definitions` of its own, which is read and never rerouted: no provenance route")
    structure(path, z)
    if meta.get("schema") != FLUXFIX_SCHEMA:
        raise Stop(f"{name} {path}: the E_avail label names pion masses [], not exactly one: None "
                   f"(schema {meta.get('schema')!r} is not {FLUXFIX_SCHEMA}: no provenance route)")
    pf = meta.get("pre_fix_product")
    if not (isinstance(pf, dict) and isinstance(pf.get("path"), str) and pf["path"].startswith("/")
            and os.path.normpath(pf["path"]) == pf["path"]
            and isinstance(pf.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", pf["sha256"])):
        raise Stop(f"{name} {path}: no E_avail label, and pre_fix_product is not {{canonical absolute path, 64-hex "
                   f"sha256}}: {pf!r}")
    data = read_pre(name, path, pf["path"])
    digest_pre = hashlib.sha256(data).hexdigest()
    if digest_pre != pf["sha256"]:
        raise Stop(f"{name} {path}: its pre-fix product {pf['path']} hashes to {digest_pre} on disk, "
                   f"not the recorded {pf['sha256']}")
    pre = prediction_from(data, pf["path"])   # the pre-fix label: exactly one mass, or Stop
    return {"sha256": digest, "mass_text": pre["mass_text"],
            "via": f" (no label of its own; by provenance, DIR-RULING-2K-CDEF-PROVENANCE-1218: pre-fix product "
                   f"{pf['path']} sha256 {digest_pre})"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--config", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        cfg = json.loads(a.config.read_text())
        if (cfg.get("eavail_definition") or {}).get("name") != "139":
            raise f0_ratio139.Stop(f"{a.config}: eavail_definition is not 139")
        slots = {"reference": cfg["reference"], **{f"vertex {k}": v for k, v in cfg["vertices"].items()}}
        for name, spec in slots.items():
            path = Path(spec["path"])
            meta = load(path)[1]
            if not unlabeled(meta) and not isinstance(meta["definitions"], dict):
                raise f0_ratio139.Stop(f"{name} {path}: its `definitions` is not an object: {meta['definitions']!r}")
            pred = (by_provenance(name, path) if unlabeled(meta)
                    else {**f0_ratio139.read_prediction(path), "via": ""})
            if pred["sha256"] != spec["sha256"]:
                raise f0_ratio139.Stop(f"{name} {spec['path']}: sha256 {pred['sha256']} != the config's {spec['sha256']}")
            if pred["mass_text"] != WANT:
                raise f0_ratio139.Stop(f"{name} {spec['path']}: its E_avail label names m_pi = {pred['mass_text']} GeV, "
                                       f"not DEF 139's {WANT}")
            print(f"[C-DEF] {name}: m_pi {pred['mass_text']} GeV, sha256 {pred['sha256']}{pred['via']}")
    except Exception as e:   # noqa: BLE001  every failure is exit 3, never a traceback's exit 1 (reads r1-r2)
        print(f"[C-DEF] REFUSED: {e}" if isinstance(e, f0_ratio139.Stop) else f"[C-DEF] REFUSED: {type(e).__name__}: {e}",
              file=sys.stderr)
        return 3
    print(f"[C-DEF] PASS: {len(slots)} predictions at DEF 139")
    return 0


if __name__ == "__main__":
    sys.exit(main())
