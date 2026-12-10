#!/usr/bin/env python3
"""RC12's rename: the note's App. D.3 symbol pairs, the committed RENAMES.tsv, and byte-exact npz member renaming.

RC12 renames the deposit's arrays and files from the records' symbols to the note's (App. D.3,
docs/analysis-note/appD_reproducibility.tex, "Deposit notation"). Nothing else changes: a renamed array's .npy member
bytes and a renamed file's bytes are RC11's.

RENAMES.tsv has one row per renamed array or file, and one row with container "-" for each D.3 pair that names no
deposited array. Columns:
  d3_old     the records' symbol, as D.3 prints it (LaTeX, verbatim)
  d3_new     the note's symbol, as D.3 prints it (LaTeX, verbatim)
  symbol     the ASCII stem RC12 uses for d3_new
  container  "file" (a package file renamed), an npz path in the package ("pkg:<path>") or in the replay tarball
             ("replay:<member>"), or "-" (the pair names nothing in the deposit)
  old, new   the old and new file path or npz key ("-" when container is "-")
"""
from __future__ import annotations

import csv
import io
import re
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TABLE = HERE / "RENAMES.tsv"
APPD = "docs/analysis-note/appD_reproducibility.tex"
COLUMNS = ["d3_old", "d3_new", "symbol", "container", "old", "new"]
D3_OPEN, D3_CLOSE = "keep the earlier symbols: ", ". Their constructions"


def d3_pairs(tex: str) -> list[tuple[str, str]]:
    """The (old, new) pairs of D.3's "keep the earlier symbols: A is B, C is D, ..., and Y is Z." sentence, verbatim.

    Items are split at ", " and ", and " outside $...$ (a pair may hold a comma in math, e.g. C_{\\mathrm{PL,5D}}).
    Every item must be exactly "<old> is <new>"; anything else stops.
    """
    if tex.count(D3_OPEN) != 1:
        raise SystemExit(f"D.3: {D3_OPEN!r} occurs {tex.count(D3_OPEN)} times, not once")
    i = tex.index(D3_OPEN) + len(D3_OPEN)
    j = tex.index(D3_CLOSE, i)
    body = " ".join(tex[i:j].split())
    items, cur, math = [], "", False
    k = 0
    while k < len(body):
        c = body[k]
        if c == "$":
            math = not math
        if not math and body.startswith(", and ", k):
            items.append(cur); cur = ""; k += len(", and "); continue
        if not math and body.startswith(", ", k):
            items.append(cur); cur = ""; k += 2; continue
        cur += c
        k += 1
    items.append(cur)
    pairs = []
    for it in items:
        parts = it.split(" is ")
        if len(parts) != 2 or not parts[0] or not parts[1]:
            raise SystemExit(f"D.3: item {it!r} is not '<old> is <new>'")
        pairs.append((parts[0], parts[1]))
    return pairs


def read_table(path: Path = TABLE) -> list[dict[str, str]]:
    text = path.read_text()
    rows = list(csv.DictReader(io.StringIO(text), delimiter="\t"))
    if not rows or list(rows[0].keys()) != COLUMNS:
        raise SystemExit(f"{path.name}: the columns are not {COLUMNS}")
    for r in rows:
        if any(v is None or v == "" for v in r.values()) or None in r:
            raise SystemExit(f"{path.name}: a row has an empty or extra cell: {r}")
        if (r["container"] == "-") != (r["old"] == "-") or (r["old"] == "-") != (r["new"] == "-"):
            raise SystemExit(f"{path.name}: a row mixes '-' and names: {r}")
    return rows


def npz_members(blob: bytes) -> dict[str, tuple[bytes, int]]:
    """member name -> (its uncompressed bytes, its compress_type), in archive order."""
    out = {}
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for zi in z.infolist():
            if zi.filename in out:
                raise SystemExit(f"duplicate npz member {zi.filename}")
            out[zi.filename] = (z.read(zi), zi.compress_type)
    return out


def write_npz(members: dict[str, tuple[bytes, int]]) -> bytes:
    """An npz holding exactly these members' bytes, in this order; deterministic (numpy's fixed 1980 date)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", allowZip64=True) as z:
        for name, (data, ctype) in members.items():
            zi = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = ctype
            with z.open(zi, "w", force_zip64=True) as f:
                f.write(data)
    return buf.getvalue()


def rename_npz(blob: bytes, keymap: dict[str, str]) -> bytes:
    """The npz with each key in keymap renamed, every member's bytes and order kept. Stops on a key it lacks."""
    m = npz_members(blob)
    names = {n[:-4] for n in m}
    missing = sorted(set(keymap) - names)
    if missing:
        raise SystemExit(f"rename_npz: keys {missing} are not in the npz")
    new = {}
    for n, v in m.items():
        k = n[:-4]
        nn = keymap.get(k, k) + ".npy"
        if nn in new:
            raise SystemExit(f"rename_npz: {nn} would occur twice")
        new[nn] = v
    return write_npz(new)


def key_maps(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    """container -> {old key: new key} for the npz rows."""
    out: dict[str, dict[str, str]] = {}
    for r in rows:
        if r["container"] not in ("-", "file"):
            out.setdefault(r["container"], {})[r["old"]] = r["new"]
    return out


def file_map(rows: list[dict[str, str]]) -> dict[str, str]:
    return {r["old"]: r["new"] for r in rows if r["container"] == "file"}


OLD_NAME = re.compile(r"(^|/)(Q_R|C_rep|C_e|C_e_infl|C_model|C_resp|C_PL5D|C_eavailW|C_EW|C_Z|C_total)"
                      r"(_[A-Za-z_]+)?(\.npy|\.csv)?$")
