#!/usr/bin/env python3
"""Build RELEASE-MANIFEST.tsv and RELEASE-TOTALS.tsv for the fine-grid per-replica release, from committed
records only (no NERSC contact).

One row per file: ensemble, set, replica id, content, file name, sha256, bytes, where its copy lives now (the
repository path, or an HPSS tar and member), how that copy was verified, the record line that pins its sha256, and
the record line its size comes from.

The verification column takes one of three values:
* "in git": the file is in the repository; this script hashes it and it must equal its pin;
* "on tape, every member re-read": an HPSS archive whose record re-read every member and compared it with its pin
  (mnv-rsn-inputs-20261111, mnv-ll5d-unfolds-r2-20261116);
* "on tape, tar-verified with one member re-read": an HPSS archive whose record verified the tar (htar CRC verify and
  hsi hashverify) and retrieved the manifest and one smallest file per group (mnv-at-risk-20261111,
  hpss-20261111/README.md:50-53, :96-98).

Every HPSS file takes its sha256 from the archive's committed manifest and its size from a committed stat record of
the same path. For the central result, the LL5D products and the six L-5D-PV products, the archive's sha256 is also
checked against an independent committed pin; for the other at-risk groups, the archive manifest is the pin. Every
count is checked against the count the records state, and every path, member and key must be unique. Any failure stops
the script, and nothing is written.

Run from the repository root:
    python3 docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207/make_release_manifest.py
"""
from __future__ import annotations

import hashlib
import re
import sys
from collections import OrderedDict
from pathlib import Path

FD = Path("docs/orchestration/state/measurement-paper/5d-community-20261024")
HERE = FD / "release-finegrid-20261207"
S1 = FD / "s1/readout/s1_assembly"
CRESP_DIR = Path("docs/orchestration/state/measurement-paper/phase1/mp1/s1-receipts/verify")
CRESP_NAMES = tuple(f"mp1s1_{s}_{e}_b-_j-.npz" for s in ("em", "meson", "other", "proton", "xtalk")
                    for e in ("m1", "p1")) + ("mp1s1_zero_b-_j-.npz",)
ATRISK = FD / "fd/retention-20261110"
ATRISK_MAN = ATRISK / "hpss-20261111/manifests"
ATRISK_STAT = ATRISK / "receipts/session.txt"
ATRISK_HPSS = "/home/j/josephrb/mnv-at-risk-20261111"
RSN_MAN = FD / "fd/referee-sensitivity-20261111/hpss/run-20261112/manifests"
RSN_HPSS = "/home/j/josephrb/mnv-rsn-inputs-20261111"
LL5D = FD / "fd/receipts-ll5d/hpss-u"
LL5D_MAN = LL5D / "run/cluster/manifests"
LL5D_HPSS = "/home/j/josephrb/mnv-ll5d-unfolds-r2-20261116"
BUILD_CMODEL = Path("nd-unfolding/pv-ladder/build_cmodel5d.py")
S1_ASSEMBLE = Path("nd-unfolding/s1_assemble.py")

IN_GIT = "in git"
EVERY = "on tape, every member re-read"
TAR_ONE = "on tape, tar-verified with one member re-read"
UNFOLD = "fine-grid unfold"
TRUTH = "fine-grid MC truth prediction"
MATRIX = "16-cell built matrix"

# LL5D's seed-range census (nd-unfolding/tests/test_ll5d.py:51, :65): an integer in the range may appear in this
# folder only inside an LL5D product name. A toy's replica id would be its seed, so toy rows say "see file_name".
SEED_PATTERN = r"(?<![0-9A-Za-z.,])(47[5-7][0-9]{4}|4,7[5-7][0-9],[0-9]{3}|4_7[5-7][0-9]_[0-9]{3})(?![0-9A-Za-z]|,[0-9])"
PRODUCT_NAME_PATTERN = r"ll5d_[A-Za-z0-9_]*?_" + SEED_PATTERN + r"\.npz"
COLUMNS = ("ensemble", "set", "replica_id", "content", "file_name", "sha256", "bytes", "location", "verification",
           "pin", "bytes_record")


def die(msg: str) -> None:
    raise SystemExit(f"[FAIL] {msg}")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def unique(keys, what: str) -> None:
    seen = set()
    for k in keys:
        if k in seen:
            die(f"{what}: {k} occurs twice")
        seen.add(k)


def read_sums(p: Path) -> list[tuple[int, str, str]]:
    """(line number, sha256, path) for each `sha  path` line; paths must be unique."""
    out = []
    for i, line in enumerate(p.read_text().splitlines(), 1):
        m = re.fullmatch(r"([0-9a-f]{64})\s+(\S+)", line)
        if not m:
            die(f"{p}:{i}: not a sha256 line")
        out.append((i, m.group(1), m.group(2)))
    unique((path for _, _, path in out), str(p))
    return out


def read_stat_tsv(p: Path) -> dict[str, tuple[int, int]]:
    """path -> (size, line) from a `size<TAB>mtime_ns<TAB>path` stat record; paths must be unique."""
    out = {}
    for i, line in enumerate(p.read_text().splitlines(), 1):
        f = line.split("\t")
        if len(f) != 3 or not f[0].isdigit():
            die(f"{p}:{i}: not a stat line")
        if f[2] in out:
            die(f"{p}:{i}: {f[2]} occurs twice")
        out[f[2]] = (int(f[0]), i)
    return out


def read_atrisk_stat() -> dict[str, tuple[str, int, int]]:
    """path -> (group, size, line) from the retention stat run's `FOUND group size atime mtime path` lines."""
    out = {}
    for i, line in enumerate(ATRISK_STAT.read_text().splitlines(), 1):
        f = line.split()
        if f and f[0] == "FOUND":
            if len(f) != 6:
                die(f"{ATRISK_STAT}:{i}: not a six-field FOUND line")
            if f[5] in out:
                die(f"{ATRISK_STAT}:{i}: {f[5]} occurs twice")
            out[f[5]] = (f[1], int(f[2]), i)
        elif f and f[0] == "MISSING":
            die(f"{ATRISK_STAT}:{i}: a MISSING line")
    return out


def row(ensemble, set_, rid, content, name, sha, size, location, verification, pin, bytes_record):
    return OrderedDict(zip(COLUMNS, (ensemble, set_, rid, content, name, sha, str(size), location, verification, pin,
                                     bytes_record)))


def repo_rows(paths_pins, ensemble, set_of, rid_of, content=UNFOLD):
    rows = []
    for p, pin_sha, pin in paths_pins:
        got = sha256(p)
        if got != pin_sha:
            die(f"{p}: sha256 {got} is not its pin {pin_sha} ({pin})")
        rows.append(row(ensemble, set_of(p.name), rid_of(p.name), content, p.name, got, p.stat().st_size,
                        f"repo:{p.as_posix()}", IN_GIT, pin, "measured in git (st_size)"))
    return rows


def hpss_rows(sums_file, hpss_dir, tar, sizes, stat_name, verification, ensemble, set_of, rid_of,
              select=lambda path: True, pin_override=None, content_of=lambda path: UNFOLD, group=None):
    """`sizes` maps path -> (size, line) or (group, size, line); with `group`, the stat line's group must match."""
    rows = []
    for i, sha, path in read_sums(sums_file):
        if not select(path):
            continue
        if path not in sizes:
            die(f"{path}: no committed size record")
        rec = sizes[path]
        if len(rec) == 3:
            g, size, sline = rec
            if group is not None and g != group:
                die(f"{path}: the stat record puts it in group {g}, not {group}")
        else:
            size, sline = rec
        name = path.rsplit("/", 1)[1]
        pin = pin_override(path, sha) if pin_override else f"{sums_file.as_posix()}:{i}"
        rows.append(row(ensemble, set_of(path), rid_of(name), content_of(path), name, sha, size,
                        f"hpss:{hpss_dir}/{tar}#{path.lstrip('/')}", verification, pin, f"{stat_name}:{sline}"))
    return rows


def stem(name: str) -> str:
    return name[:-4] if name.endswith(".npz") else name


def expect(n_got: int, n_want: int, what: str) -> None:
    if n_got != n_want:
        die(f"{what}: {n_got} files, the records say {n_want}")


def main() -> int:
    s1_sums_rows = read_sums(S1 / "SHA256SUMS")
    s1_pins = {path: (i, sha) for i, sha, path in s1_sums_rows}
    s1_sums = (S1 / "SHA256SUMS").as_posix()
    on_disk = sorted(p.name for p in S1.glob("*.npz"))
    pinned = sorted(n for n in s1_pins if n.endswith(".npz"))
    if on_disk != pinned:
        die(f"S1 assembly: npz on disk and in SHA256SUMS differ: {sorted(set(on_disk) ^ set(pinned))}")

    def s1_list(regex):
        names = sorted(n for n in s1_pins if re.fullmatch(regex, n))
        return [(S1 / n, s1_pins[n][1], f"{s1_sums}:{s1_pins[n][0]}") for n in names]

    rows = []
    at = read_atrisk_stat()
    st_name = ATRISK_STAT.as_posix()

    # C_stat set A: b1-b20 in git (also C_seed's seed 42), b21-b50 on HPSS cstat.tar.
    data = s1_list(r"data_b([1-9]|1[0-9]|20)_j1\d\d\.npz")
    expect(len(data), 20, "C_stat b1-b20 in git")
    rows += repo_rows(data, "C_stat set A", lambda n: "b1-b20 (also C_seed seed 42)",
                      lambda n: re.match(r"data_(b\d+)_", n).group(1))
    cstat = hpss_rows(ATRISK_MAN / "SHA256SUMS.cstat", ATRISK_HPSS, "cstat.tar", at, st_name, TAR_ONE,
                      "C_stat set A", lambda p: "b21-b50", lambda n: re.match(r"data_(b\d+)_", n).group(1),
                      group="cstat")
    expect(len(cstat), 30, "C_stat b21-b50 (AT-RISK cstat)")
    if sorted(r["replica_id"] for r in cstat) != sorted(f"b{b}" for b in range(21, 51)):
        die("the cstat group is not exactly b21-b50")
    rows += cstat

    # The central (CV) result the blocks are scaled by.
    central = hpss_rows(ATRISK_MAN / "SHA256SUMS.central", ATRISK_HPSS, "central.tar", at, st_name, TAR_ONE,
                        "central (CV) result", lambda p: "central", lambda n: "central", group="central")
    expect(len(central), 1, "central")
    cen_pin = re.search(r'^CENTRAL_SHA256 = "([0-9a-f]{64})"', S1_ASSEMBLE.read_text(), re.M).group(1)
    if central[0]["sha256"] != cen_pin:
        die("the archived central is not s1_assemble.py's CENTRAL_SHA256")
    rows += central

    # Systematic universes, laterals, seeds (git).
    uni = s1_list(r"S1_.+_\d+\.npz")
    expect(len(uni), 175, "universes")
    rows += repo_rows(uni, "universes", lambda n: re.match(r"S1_(.+)_\d+\.npz", n).group(1),
                      lambda n: stem(n)[3:])
    lat = s1_list(r"lat_.+_[01]_b-_j-\.npz")
    expect(len(lat), 10, "laterals")
    rows += repo_rows(lat, "laterals", lambda n: re.match(r"lat_(.+)_[01]_", n).group(1),
                      lambda n: re.match(r"lat_(.+_[01])_", n).group(1))
    seed = s1_list(r"S1seed(45|48|51|54)_b([1-9]|1[0-9]|20)_j1\d\d\.npz")
    expect(len(seed), 80, "C_seed seeds 45-54")
    rows += repo_rows(seed, "C_seed", lambda n: re.match(r"S1(seed\d+)_", n).group(1),
                      lambda n: "/".join(re.match(r"S1(seed\d+)_(b\d+)_", n).groups()))
    covered = {r["file_name"] for r in rows if r["location"].startswith("repo:")}
    left = sorted(n for n in pinned if n not in covered)
    if left:
        die(f"S1 assembly files in no ensemble: {left}")

    # C_resp: the 11 named MP-1 S1 unfolds (git), pinned in unfold_verify.json; the built block on HPSS.
    uv = CRESP_DIR / "unfold_verify.json"
    uv_lines = uv.read_text().splitlines()
    on_disk = sorted(p.name for p in CRESP_DIR.glob("mp1s1_*.npz"))
    if on_disk != sorted(CRESP_NAMES):
        die(f"C_resp: npz on disk are not the 11 named products: {sorted(set(on_disk) ^ set(CRESP_NAMES))}")
    cresp = []
    for name in sorted(CRESP_NAMES):
        hits = [i for i, l in enumerate(uv_lines, 1)
                if '"product":' in l and l.rstrip().rstrip(",").endswith(f'/{name}"')]
        if len(hits) != 1:
            die(f"{name}: {len(hits)} product lines in {uv}")
        m = re.search(r'"product_sha256": "([0-9a-f]{64})"', uv_lines[hits[0]])
        if not m:
            die(f"{uv}:{hits[0] + 1}: no product_sha256 after the product line")
        cresp.append((CRESP_DIR / name, m.group(1), f"{uv.as_posix()}:{hits[0] + 1}"))
    rows += repo_rows(cresp, "C_resp", lambda n: re.match(r"mp1s1_([a-z]+)_", n).group(1),
                      lambda n: re.match(r"mp1s1_(.+)_b-_j-\.npz", n).group(1))
    built = hpss_rows(ATRISK_MAN / "SHA256SUMS.s1_cmodel_cresp_tables", ATRISK_HPSS, "s1_cmodel_cresp_tables.tar",
                      at, st_name, TAR_ONE, "C_resp", lambda p: "built block", lambda n: "cresp",
                      select=lambda path: path.endswith("/cresp.npz"), content_of=lambda p: MATRIX,
                      group="s1_cmodel_cresp_tables")
    expect(len(built), 1, "cresp.npz")
    rows += built

    # C_PL,5D: the 5B run-period unfolds and MC truths (HPSS cpl.tar).
    cpl = hpss_rows(ATRISK_MAN / "SHA256SUMS.cpl", ATRISK_HPSS, "cpl.tar", at, st_name, TAR_ONE, "C_PL,5D",
                    lambda p: "truth" if "/truth/" in p else p.split("/unf/")[1].split("/")[0], stem,
                    content_of=lambda p: TRUTH if "/truth/" in p else UNFOLD, group="cpl")
    expect(len(cpl), 38, "C_PL,5D")
    split = {}
    for r in cpl:
        split[r["set"]] = split.get(r["set"], 0) + 1
    if split != {"ALL": 1, "PA": 11, "PB": 11, "PC": 11, "truth": 4}:
        die(f"C_PL,5D split {split} is not ALL 1, PA/PB/PC 11 each, truth 4")
    rows += cpl

    # LL5D: toys, null roles and extras (HPSS); the 97 sidecars are not products and are left out.
    ll_list = {}
    for i, line in enumerate((LL5D / "hpss_ll5d_u_list.tsv").read_text().splitlines(), 1):
        g, sha, path = line.split("\t")
        if path in ll_list:
            die(f"hpss_ll5d_u_list.tsv:{i}: {path} occurs twice")
        ll_list[path] = (g, sha, i)
    ll_pin = (LL5D / "hpss_ll5d_u_list.tsv").as_posix()

    def ll_pin_of(grp):
        def pin_of(path, sha):
            if path not in ll_list:
                die(f"{path}: not in the LL5D pin list")
            g, s, i = ll_list[path]
            if s != sha or g != grp:
                die(f"{path}: archive manifest sha256 or group differs from the list's pin")
            return f"{ll_pin}:{i}"
        return pin_of

    for grp, ens, n_want in (("toys", "LL5D toys", 1200), ("null_roles", "LL5D null roles", 454),
                             ("extras", "LL5D extras", 8)):
        st = read_stat_tsv(LL5D_MAN / f"stat.{grp}.tsv")
        r = hpss_rows(LL5D_MAN / f"SHA256SUMS.{grp}", LL5D_HPSS, f"{grp}.tar", st,
                      (LL5D_MAN / f"stat.{grp}.tsv").as_posix(), EVERY, ens,
                      lambda p: re.match(r"ll5d_([a-z0-9]+)_", p.rsplit("/", 1)[1]).group(1),
                      (lambda n: "see file_name") if grp == "toys" else (lambda n: stem(n)[5:]),
                      pin_override=ll_pin_of(grp))
        expect(len(r), n_want, ens)
        rows += r

    # The 8,545 closure and coverage products F0 grades (HPSS f0b.tar).
    def f0b_set(p):
        # (path key, label, the key after which the next path component names the subset, or None)
        for key, label, sub_key in (("/s5p-20260926/runs/prod/cal/", "A7 calibration", "/cal/"),
                                    ("/s5p-20260926/runs/prod/pow/", "A7 power", "/pow/"),
                                    ("/s5p-20260926/runs/s3r/f4/", "A7 f4", "/f4/"),
                                    ("/s5e-20260925/runs/cand/assess/", "s5e", "/assess/"),
                                    ("/5d-stage0-20261023/runs/new_gibuu/", "Stage 0c GiBUU", None),
                                    ("/pv-ladder-20261024/products/", "NuWro closure", None)):
            if key in p:
                return f"{label}/{p.split(sub_key)[1].split('/')[0]}" if sub_key else label
        die(f"{p}: in no F0 set")

    f0b = hpss_rows(ATRISK_MAN / "SHA256SUMS.f0b", ATRISK_HPSS, "f0b.tar", at, st_name, TAR_ONE,
                    "closure and coverage (F0, 8,545)", f0b_set, stem, group="f0b")
    expect(len(f0b), 8545, "F0 products")
    counts = {}
    for r in f0b:
        k = r["set"].split("/")[0]
        counts[k] = counts.get(k, 0) + 1
    want = {"A7 calibration": 7176, "A7 power": 1147, "A7 f4": 80, "s5e": 120, "Stage 0c GiBUU": 20,
            "NuWro closure": 2}
    if counts != want:
        die(f"F0 split {counts} is not FD-F0-DECLARATION's {want}")
    rows += f0b

    # The model spread: the six L-5D-PV products C_model,5D is built from, and the built C_model,5D.
    bc = BUILD_CMODEL.read_text().splitlines()
    pins = {}
    for i, l in enumerate(bc, 1):
        m = re.fullmatch(r'\s*"(L-5D-PV_e_[a-z0-9_]+)": "([0-9a-f]{64})",?', l)
        if m:
            if m.group(1) + ".npz" in pins:
                die(f"{BUILD_CMODEL}:{i}: {m.group(1)} pinned twice")
            pins[m.group(1) + ".npz"] = (m.group(2), f"{BUILD_CMODEL.as_posix()}:{i}")
    expect(len(pins), 6, "build_cmodel5d.py product pins")
    st = read_stat_tsv(RSN_MAN / "stat.pvl_products.tsv")

    def pv_pin(path, sha):
        name = path.rsplit("/", 1)[1]
        if pins[name][0] != sha:
            die(f"{name}: archive sha256 is not build_cmodel5d.py's pin")
        return pins[name][1]

    pv = hpss_rows(RSN_MAN / "SHA256SUMS.pvl_products", RSN_HPSS, "pvl_products.tar", st,
                   (RSN_MAN / "stat.pvl_products.tsv").as_posix(), EVERY, "model spread",
                   lambda p: "L-5D-PV product", stem, select=lambda path: path.rsplit("/", 1)[1] in pins,
                   pin_override=pv_pin)
    if sorted(r["file_name"] for r in pv) != sorted(pins):
        die("the archived L-5D-PV products are not exactly the six pinned ones")
    rows += pv
    cm = hpss_rows(ATRISK_MAN / "SHA256SUMS.s1_cmodel_cresp_tables", ATRISK_HPSS, "s1_cmodel_cresp_tables.tar",
                   at, st_name, TAR_ONE, "model spread", lambda p: "built C_model,5D", lambda n: "cmodel_5d",
                   select=lambda path: path.endswith("/cmodel_5d.npz"), content_of=lambda p: MATRIX,
                   group="s1_cmodel_cresp_tables")
    expect(len(cm), 1, "cmodel_5d.npz")
    rows += cm

    # Every location is unique; one sha256 has one size.
    unique((r["location"] for r in rows), "location")
    unique(((r["ensemble"], r["file_name"]) for r in rows), "ensemble and file name")
    uniq = {}
    for r in rows:
        if r["sha256"] in uniq and uniq[r["sha256"]] != r["bytes"]:
            die(f"{r['sha256']}: two sizes")
        uniq[r["sha256"]] = r["bytes"]

    # Totals per ensemble and overall.
    tot = OrderedDict()
    for r in rows:
        t = tot.setdefault(r["ensemble"], {"files": 0, "bytes": 0, IN_GIT: 0, EVERY: 0, TAR_ONE: 0})
        t["files"] += 1
        t["bytes"] += int(r["bytes"])
        t[r["verification"]] += 1
    n_rows, n_bytes = len(rows), sum(int(r["bytes"]) for r in rows)
    n_uniq, b_uniq = len(uniq), sum(int(b) for b in uniq.values())
    levels = {v: sum(t[v] for t in tot.values()) for v in (IN_GIT, EVERY, TAR_ONE)}
    lvl_bytes = {v: sum(int(r["bytes"]) for r in rows if r["verification"] == v) for v in levels}

    # The census (test_ll5d.py Seeds) excuses a seed-range token only inside an LL5D product name on the same line.
    for r in rows:
        line = "\t".join(r.values())
        if len(re.findall(SEED_PATTERN, line)) != len(re.findall(PRODUCT_NAME_PATTERN, line)):
            die(f"{r['file_name']}: a seed-range integer outside an LL5D product name: {line}")

    HERE.mkdir(exist_ok=True)
    with open(HERE / "RELEASE-MANIFEST.tsv", "w") as f:
        f.write("\t".join(COLUMNS) + "\n")
        for r in rows:
            f.write("\t".join(r.values()) + "\n")
    with open(HERE / "RELEASE-TOTALS.tsv", "w") as f:
        f.write(f"ensemble\tfiles\tbytes\t{IN_GIT}\t{EVERY}\t{TAR_ONE}\n")
        for e, t in tot.items():
            f.write(f"{e}\t{t['files']}\t{t['bytes']}\t{t[IN_GIT]}\t{t[EVERY]}\t{t[TAR_ONE]}\n")
        f.write(f"ALL ROWS\t{n_rows}\t{n_bytes}\t{levels[IN_GIT]}\t{levels[EVERY]}\t{levels[TAR_ONE]}\n")
        f.write(f"ALL ROWS, bytes by verification\t\t\t{lvl_bytes[IN_GIT]}\t{lvl_bytes[EVERY]}\t{lvl_bytes[TAR_ONE]}\n")
        f.write(f"ALL DISTINCT FILES (by sha256)\t{n_uniq}\t{b_uniq}\t\t\t\n")
    print(f"rows {n_rows}, bytes {n_bytes}; distinct files {n_uniq}, bytes {b_uniq}; " +
          "; ".join(f"{v} {levels[v]} rows ({lvl_bytes[v]} B)" for v in levels))
    return 0


if __name__ == "__main__":
    sys.exit(main())
