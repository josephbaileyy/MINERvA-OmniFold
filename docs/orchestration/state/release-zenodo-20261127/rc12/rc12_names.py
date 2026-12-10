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
    """The npz with each key in keymap renamed, every member's bytes and order kept. Stops on a key it lacks.

    The uncompressed member bytes, the member order and each member's compression method are kept; the compressed
    stream is re-encoded (zlib), so the npz file's own bytes may differ from RC11's.
    """
    m = npz_members(blob)
    if any(not n.endswith(".npy") for n in m):
        raise SystemExit(f"rename_npz: members {sorted(n for n in m if not n.endswith('.npy'))} are not .npy")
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


# The 11 D.3 decisions, by D.3's old symbol: (the ASCII stem RC11 used for it, or None if RC11 never named it; the
# ASCII stem RC12 uses, RENAMES.tsv's "symbol"). A row's old name must have its pair's old stem as its longest stem,
# and its new name must be the pair's symbol with the same suffix, so a row cannot move to another pair or swap.
PAIR_STEMS = {
    "$Q_R$": ("Q_R", "V_2D"),
    "$C_{\\mathrm{rep}}$": ("C_rep", "V_5D"),
    "``the baseline covariance''": (None, "V_0_5D"),
    "$C_e$": ("C_e", "V_stat_syst"),
    "$C_e^{\\mathrm{infl}}$": ("C_e_infl", "V_stat_syst_infl"),
    "$C_{\\mathrm{total}}$": ("C_total", "V_stat_syst+V_prior"),
    "$C_{\\mathrm{model}}$": ("C_model", "V_prior"),
    "$C_{\\mathrm{resp}}$": ("C_resp", "V_resp"),
    "$C_{\\mathrm{PL,5D}}$": ("C_PL5D", "V_run_5D"),
    "$C_Z$": ("C_Z", "V_Z"),
    "$C_{EW}$": ("C_eavailW", "V_EW"),
}
OLD_STEMS = sorted({o for o, _ in PAIR_STEMS.values() if o} | {"C_EW"}, key=len, reverse=True)


def base(name: str) -> tuple[str, str]:
    """(directory part with its slash, the name without its directory and .csv/.npy extension)."""
    d, _, b = name.rpartition("/")
    for ext in (".csv", ".npy"):
        if b.endswith(ext):
            b = b[:-len(ext)]
    return (d + "/" if d else ""), b


def stem_of(name: str) -> str | None:
    """The longest old stem that name's base is, or starts with followed by "_" (C_e_infl is C_e_infl's, not C_e's)."""
    b = base(name)[1]
    for st in OLD_STEMS:
        if b == st or b.startswith(st + "_"):
            return st
    return None


def check_rows(rows: list[dict[str, str]]) -> list[str]:
    """Each row bound to its D.3 pair: the pinned symbol; old name of the pair's stem; new = symbol + the same suffix,
    same directory and extension; no (container, old) and no (container, new) twice. Returns the failures."""
    fails, seen_old, seen_new = [], set(), set()
    for r in rows:
        tag = f"{r['container']} {r['old']}"
        if r["d3_old"] not in PAIR_STEMS:
            fails.append(f"row {tag}: D.3 symbol {r['d3_old']} has no pinned stems")
            continue
        ost, sym = PAIR_STEMS[r["d3_old"]]
        if r["symbol"] != sym:
            fails.append(f"row {tag}: symbol {r['symbol']} is not {sym}, {r['d3_old']}'s")
        if r["container"] == "-":
            continue
        if (r["container"], r["old"]) in seen_old or (r["container"], r["new"]) in seen_new:
            fails.append(f"row {tag}: the old or new name occurs twice in its container")
        seen_old.add((r["container"], r["old"])); seen_new.add((r["container"], r["new"]))
        if stem_of(r["old"]) != ost or ost is None:
            fails.append(f"row {tag}: its stem {stem_of(r['old'])} is not {ost}, {r['d3_old']}'s")
            continue
        (do, bo), (dn, bn) = base(r["old"]), base(r["new"])
        ext = r["old"][len(do) + len(bo):]
        if r["new"] != dn + bn + ext or dn != do or bn != sym + bo[len(ost):]:
            fails.append(f"row {tag}: new name {r['new']} is not {do}{sym}{bo[len(ost):]}{ext}")
    return fails


OLD_NAME = re.compile(r"(^|/)(Q_R|C_rep|C_e|C_e_infl|C_model|C_resp|C_PL5D|C_eavailW|C_EW|C_Z|C_total)"
                      r"(_[A-Za-z0-9_]+)?(\.npy|\.csv)?$")  # any suffix stem_of accepts

MACRO = re.compile(r"\\newcommand\{\\(\w+)\}\{([^}]*)\}")
DEFINER = re.compile(r"\\(newcommand|renewcommand|providecommand|def|let|DeclareRobustCommand)\b")


def macros(text: str) -> dict[str, str]:
    """values.tex's macros, comments dropped. Stops unless every definition is a plain \\newcommand{\\name}{value},
    each name once (no \\renewcommand, \\def, \\let ... that could change a value after its definition)."""
    live = "\n".join(re.sub(r"(?<!\\)%.*", "", ln) for ln in text.splitlines())
    found = MACRO.findall(live)
    kinds = DEFINER.findall(live)
    if len(kinds) != len(found) or any(k != "newcommand" for k in kinds):
        raise SystemExit(f"values.tex: {len(kinds)} definitions ({sorted(set(kinds))}), {len(found)} plain \\newcommand")
    names = [k for k, _ in found]
    if len(names) != len(set(names)):
        raise SystemExit(f"values.tex defines a macro twice: {sorted({k for k in names if names.count(k) > 1})}")
    return dict(found)


def tar_inventory(t, top: str) -> tuple[dict[str, object], list[str]]:
    """{relative path: TarInfo} for a tarball's members, and its problems: a member outside top/, a path twice, a member
    neither a regular file nor a directory, a path under a file, or a directory with no file below it."""
    inv, bad = {}, []
    for m in t.getmembers():
        if m.name != top and not m.name.startswith(top + "/"):
            bad.append(f"member {m.name} is outside {top}/")
            continue
        rel = m.name[len(top) + 1:]
        if rel in inv:
            bad.append(f"member {m.name} occurs twice")
        if not (m.isfile() or m.isdir()):
            bad.append(f"member {m.name} is not a regular file or directory")
        inv[rel] = m
    files = {r for r, m in inv.items() if m.isfile()}
    for r in inv:
        parts = r.split("/")
        if any("/".join(parts[:i]) in files for i in range(1, len(parts))):
            bad.append(f"member {top}/{r} lies under a regular file")
    for r, m in inv.items():
        if m.isdir() and r and not any(f.startswith(r + "/") for f in files):
            bad.append(f"directory {top}/{r} holds no file")
    return inv, bad
