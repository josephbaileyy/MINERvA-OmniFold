#!/usr/bin/env python3
"""Build the committed U-C fetch receipt from the fetch connect's OUT directory, before anything in it is read.

Usage: uc_receipt.py --out OUT --launcher-dir DIR --stem STEM --receipt REPO_REL_DIR

U-A's receipt (binding-u1/receipts/fetch-ua-20261206, commit 827d2f1d) was assembled by hand at commit time; this
does the same mechanically, so that the 2b gate's inputs come from a tested tool:

* every regular file under OUT is copied byte for byte to the receipt at its OUT path, except the fetched products
  (``*.npz``) and the small-files tar (``out.tar``), which are not committed;
* a name ending ``.err``, ``.log`` or ``.out`` gets ``.txt`` appended (those suffixes are gitignored), bytes unchanged;
* ``npz.manifest.txt`` lists every product as ``sha256  bytes  ./path`` under U-A's header, sorted by path, and
  ``out.tar.manifest.txt`` gives out.tar's sha256;
* ``rc.txt`` comes from the launcher's ``STEM.rc.txt`` (exactly ``rc=N``); the launcher's ``fetch-start-utc.txt``,
  ``fetch-end-utc.txt``, ``STEM.driver.txt`` and ``STEM.driver.err.txt`` are copied as ``launcher-start_utc.txt``,
  ``launcher-end_utc.txt``, ``launcher-driver.txt`` and ``launcher-driver.err.txt``. The connect's own
  ``start_utc.txt`` and ``end_utc.txt`` (written into OUT on every fetch, and on a STOP) are kept as they are.

Hashing a product is not reading it: no product is opened as data. REFUSES (exit 1, nothing left behind) if the
receipt exists, OUT holds a symlink (to a file or a directory) or a non-product file over 5 MiB (U-A's largest
receipt file is 14 KB), a name would land on another, or any name contains "atime" (such files join cov2d's fence
and are committed only on its ruling).

MEASURES: nothing. CANNOT AUTHORIZE: anything.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
HEADER = "the fetched U products (*.npz, not committed; the connect checked each against steps.json): sha256, bytes, path"
RENAME = (".err", ".log", ".out")
LAUNCHER = {"fetch-start-utc.txt": "launcher-start_utc.txt", "fetch-end-utc.txt": "launcher-end_utc.txt",
            "{stem}.driver.txt": "launcher-driver.txt", "{stem}.driver.err.txt": "launcher-driver.err.txt"}
RESERVED = ("npz.manifest.txt", "out.tar.manifest.txt", "rc.txt", *LAUNCHER.values())
MAX_BYTES = 5 * 1024 * 1024
RECEIPT_RE = re.compile(r"docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-uc-\d{8}")


class Refused(Exception):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def build(out: Path, launcher: Path, stem: str, dest: Path) -> dict:
    """Write the receipt into ``dest`` (an empty directory). Returns counts."""
    rc = (launcher / f"{stem}.rc.txt").read_text().strip()
    m = re.fullmatch(r"rc=(\d+)", rc)
    if not m:
        raise Refused(f"{stem}.rc.txt is {rc!r}, not rc=N")
    entries = sorted(out.rglob("*"))
    links = [p for p in entries if p.is_symlink()]
    if links:                              # rglob lists a directory symlink without entering it (read r1 MINOR 1)
        raise Refused(f"OUT holds a symlink: {links[0].relative_to(out)}")
    products, written = [], {}
    for p in entries:
        rel = p.relative_to(out)
        if p.is_dir():
            continue
        if not p.is_file():
            raise Refused(f"OUT holds a special file: {rel}")
        if "atime" in str(rel).lower():
            raise Refused(f"OUT holds an atime-named file {rel}: cov2d's ruling first")
        if p.suffix == ".npz":
            products.append((rel, p))
            continue
        if str(rel) == "out.tar":
            continue
        if p.stat().st_size > MAX_BYTES:
            raise Refused(f"{rel} is {p.stat().st_size} bytes, over {MAX_BYTES}: not a receipt file")
        name = str(rel) + ".txt" if rel.suffix in RENAME else str(rel)
        if name in written or name in RESERVED:
            raise Refused(f"{rel} would land on {name}, which is already taken")
        written[name] = p
    if not products:
        raise Refused("OUT holds no *.npz product")
    for name, p in written.items():
        (dest / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, dest / name)
    rows = [HEADER] + [f"{sha256(p)}  {p.stat().st_size}  ./{rel}" for rel, p in products]
    (dest / "npz.manifest.txt").write_text("\n".join(rows) + "\n")
    tar = out / "out.tar"
    (dest / "out.tar.manifest.txt").write_text(
        "out.tar (not committed: the fetched small-files tar, extracted into out/ by the connect)\n"
        + (f"{sha256(tar)}  out.tar\n" if tar.is_file() else "absent\n"))
    (dest / "rc.txt").write_text(m.group(1) + "\n")
    for src, name in LAUNCHER.items():
        shutil.copyfile(launcher / src.format(stem=stem), dest / name)
    return {"copied": len(written), "products": len(products), "rc": int(m.group(1))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, required=True, help="the fetch connect's OUT directory")
    ap.add_argument("--launcher-dir", type=Path, required=True, help="where fetch-uc.sh wrote its rc, UTC and driver files")
    ap.add_argument("--stem", required=True, help="the launcher's file stem, e.g. fetch-20261209")
    ap.add_argument("--receipt", required=True, help="binding-u1/receipts/fetch-uc-YYYYMMDD, repository-relative")
    a = ap.parse_args(argv)
    try:
        if not RECEIPT_RE.fullmatch(a.receipt):
            raise Refused(f"--receipt {a.receipt!r} is not binding-u1/receipts/fetch-uc-YYYYMMDD")
        dest = REPO / a.receipt
        if dest.exists() or dest.is_symlink():
            raise Refused(f"{a.receipt} exists")
        if not a.out.is_dir() or a.out.is_symlink():
            raise Refused(f"OUT {a.out} is not a directory")
        tmp = Path(tempfile.mkdtemp(prefix=".uc-receipt-", dir=dest.parent))
        try:
            got = build(a.out, a.launcher_dir, a.stem, tmp)
            tmp.rename(dest)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)   # gone already after the rename
    except (Refused, OSError) as e:
        print(f"REFUSED {e}", flush=True)
        return 1
    print(f"WROTE {a.receipt}: {got['copied']} files copied, {got['products']} products listed, fetch rc {got['rc']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
