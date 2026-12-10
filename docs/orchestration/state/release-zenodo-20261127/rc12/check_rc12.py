#!/usr/bin/env python3
"""Prove that RC12 is RC11 renamed to the note's symbols: every renamed array's and file's bytes are RC11's.

usage: python3 -I check_rc12.py RC11_PKG RC12_PKG REPO [--table TSV] [--tex FILE]
  RC11_PKG, RC12_PKG  package-rc11 and package-rc12 (read only)
  REPO                the analysis repository: D.3 is read from appD_reproducibility.tex at D3_COMMIT (git show)
  --table, --tex      replace RENAMES.tsv or D.3's file (for the negative controls only)

Fails closed. Every failure is printed, and the exit status is 0 only if there are none:
  [1] D.3: its pairs (rc12_names.d3_pairs) number D3_COUNT, and RENAMES.tsv's (d3_old, d3_new) pairs are exactly D.3's
      (a missing pair, an extra pair or a count that differs is a FAIL); a pair has either rows that rename deposited
      arrays or files, or only its "-" row; every row is bound to its pair (rc12_names.check_rows: the pair's pinned
      old stem and symbol, the same suffix, directory and extension; no name twice in a container); a "-" pair's old
      stem names no RC11 file, npz key or replay member;
  [2] both packages' SHA256SUMS list exactly their files, once each, and check; neither package holds a symlink;
      RC11's is the pinned one;
  [3] files: README.md and the replay pair are in RC12; each RC11 file is in RC12 under its RENAMES.tsv name (or its
      own) with the same bytes, except README.md, SHA256SUMS, the replay pair and the npz files whose keys are renamed;
      RC12 has no other file; the replay companion (RC12-SHA256SUMS.txt) names the tarball's sha256, and its contents
      rows are the tarball's own SHA256SUMS, which checks against every member and lists all of them;
  [4] arrays: in every npz container RENAMES.tsv names (package or replay tarball), RC12's member list is RC11's with
      the listed keys renamed, no member missing and none extra, and every member's bytes and compression are RC11's;
      each listed old key is in RC11's container; a replay npz without rows is RC11's byte for byte;
  [5] the replay: both tarballs hold only regular files and directories under their top directory, no path twice, no
      path under a file, no directory without a file (rc12_names.tar_inventory), and RC12's directories are RC11's;
      RC12's members are RC11's, with bytes unchanged except REPLAY_CHANGED, plus REPLAY_ADDED; the changed and added
      members are the reviewed ones: the four edited sources and the subset pair by build_rc12_replay.py's sha256 pins,
      and expected/values.tex defines RC11's macros with RC11's values and adds exactly ADDED_MACROS;
  [6] no file name and no npz key in RC12 (package and replay) is an old symbol name (rc12_names.OLD_NAME).
"""
from __future__ import annotations

import hashlib
import io
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rc12_names as rn  # noqa: E402
import build_rc12_replay as brp  # noqa: E402  (its pins: SRC_SHA, SUBSET_SHA, CHECK_SUBSET_SHA, ADDED_MACROS)

D3_COMMIT = "bddd2bec120895fa9996b519b8823dcf64b3a028"  # origin/main when RC12 was built; D.3 as it then stood
D3_COUNT = 11
RC11_SUMS_SHA = "e3f0833f3d928929bc22ec95b1240a9b53a9de1099c6033d5a613e8086dc65e9"
TOP11, TOP12 = "minerva-omnifold-article-release-rc11", "minerva-omnifold-article-release-rc12"
REPLAY11 = ("replay/minerva-omnifold-article-release-rc11.tar.gz", "replay/RC11-SHA256SUMS.txt")
REPLAY12 = ("replay/minerva-omnifold-article-release-rc12.tar.gz", "replay/RC12-SHA256SUMS.txt")
REPLAY_CHANGED = {"README.md", "SHA256SUMS", "code/twod_numbers.py", "code/verify_rc.py", "code/figs/make_figs.py", "expected/values.tex",
                  "data/twod/result_2d.npz"}
REPLAY_ADDED = {"data/figs/fig_arrays_fig2fig3.npz", "code/figs/check_subset.py"}
sha = lambda b: hashlib.sha256(b).hexdigest()


def sums(d: Path, fails: list[str], tag: str) -> dict[str, str]:
    rows = {}
    for ln in (d / "SHA256SUMS").read_text().splitlines():
        h, _, n = ln.partition("  ")
        if len(h) != 64 or not n or n in rows:
            fails.append(f"[2] {tag}: SHA256SUMS row {ln!r} is malformed or repeats a file")
        rows[n] = h
    links = sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_symlink())
    if links:
        fails.append(f"[2] {tag}: symlinks {links}")
    have = sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file())
    if sorted(set(rows) | {"SHA256SUMS"}) != have:
        fails.append(f"[2] {tag}: SHA256SUMS does not list exactly its files: {sorted(set(have) ^ (set(rows) | {'SHA256SUMS'}))}")
    for n, h in rows.items():
        if (d / n).is_file() and sha((d / n).read_bytes()) != h:
            fails.append(f"[2] {tag}: {n} does not match SHA256SUMS")
    return rows


def tar_files(blob: bytes, top: str, fails: list[str], dirs: set[str] | None = None) -> dict[str, bytes]:
    out = {}
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as t:
        inv, bad = rn.tar_inventory(t, top)
        fails += [f"[5] {b}" for b in bad]
        for rel, m in inv.items():
            if m.isfile():
                out[rel] = t.extractfile(m).read()
            elif dirs is not None:
                dirs.add(rel)
    return out


def check_npz(tag: str, old: bytes, new: bytes, keymap: dict[str, str], fails: list[str]) -> int:
    a, b = rn.npz_members(old), rn.npz_members(new)
    akeys = [n[:-4] for n in a]
    for k in keymap:
        if k not in akeys:
            fails.append(f"[4] {tag}: RENAMES.tsv's old key {k} is not in RC11's npz")
    want = [keymap.get(k, k) + ".npy" for k in akeys]
    if list(b) != want:
        fails.append(f"[4] {tag}: members {list(b)} are not RC11's renamed {want} "
                     f"(extra {sorted(set(b) - set(want))}, missing {sorted(set(want) - set(b))})")
    n_ok = 0
    for k in akeys:
        nn = keymap.get(k, k) + ".npy"
        if nn in b and b[nn] != a[k + ".npy"]:
            fails.append(f"[4] {tag}: {nn}'s bytes or compression differ from RC11's {k}.npy")
        elif nn in b:
            n_ok += 1
    return n_ok


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:]]
    opts = {}
    for flag in ("--table", "--tex"):
        if flag in args:
            i = args.index(flag)
            opts[flag] = Path(args[i + 1])
            del args[i:i + 2]
    if len(args) != 3:
        print(__doc__)
        return 2
    p11, p12, repo = (Path(a) for a in args)
    fails: list[str] = []

    # [1] D.3 and the table
    tex = (opts["--tex"].read_text() if "--tex" in opts else
           subprocess.run(["git", "-C", str(repo), "show", f"{D3_COMMIT}:{rn.APPD}"], check=True,
                          capture_output=True, text=True).stdout)
    pairs = rn.d3_pairs(tex)
    rows = rn.read_table(opts.get("--table", rn.TABLE))
    tpairs = []
    for r in rows:
        if (r["d3_old"], r["d3_new"]) not in tpairs:
            tpairs.append((r["d3_old"], r["d3_new"]))
    if len(pairs) != D3_COUNT:
        fails.append(f"[1] D.3 has {len(pairs)} pairs, not {D3_COUNT}")
    if len(tpairs) != len(pairs) or set(tpairs) != set(pairs):
        fails.append(f"[1] RENAMES.tsv has {len(tpairs)} pairs, D.3 {len(pairs)}: missing "
                     f"{sorted(set(pairs) - set(tpairs))}, extra {sorted(set(tpairs) - set(pairs))}")
    for p in tpairs:
        prow = [r for r in rows if (r["d3_old"], r["d3_new"]) == p]
        dash = [r for r in prow if r["container"] == "-"]
        if dash and len(prow) != 1:
            fails.append(f"[1] pair {p}: a '-' row beside renames")
        if len({r["symbol"] for r in prow}) != 1:
            fails.append(f"[1] pair {p}: more than one symbol")
    fails += [f"[1] {f}" for f in rn.check_rows(rows)]
    tpath = opts.get("--table", rn.TABLE)
    print(f"[1] D.3 at {D3_COMMIT[:8]}: {len(pairs)} pairs; RENAMES.tsv: {len(tpairs)} pairs, {len(rows)} rows; "
          f"RENAMES.tsv sha256 {sha(Path(tpath).read_bytes())}; check_rc12.py sha256 {sha(Path(__file__).read_bytes())}; "
          f"rc12_names.py sha256 {sha((HERE / 'rc12_names.py').read_bytes())}; "
          f"build_rc12_replay.py sha256 {sha((HERE / 'build_rc12_replay.py').read_bytes())}")

    # [2] sums
    if sha((p11 / "SHA256SUMS").read_bytes()) != RC11_SUMS_SHA:
        fails.append("[2] RC11's SHA256SUMS is not the pinned one")
    s11, s12 = sums(p11, fails, "RC11"), sums(p12, fails, "RC12")
    print(f"[2] SHA256SUMS: RC11 {len(s11)} files, RC12 {len(s12)} files; "
          f"RC12 SHA256SUMS {sha((p12 / 'SHA256SUMS').read_bytes())}")

    # [3] files
    fmap = rn.file_map(rows)
    kmaps = rn.key_maps(rows)
    pkg_npz = {c[4:]: m for c, m in kmaps.items() if c.startswith("pkg:")}
    for o, n in fmap.items():
        if o not in s11:
            fails.append(f"[3] RENAMES.tsv renames {o}, which RC11 does not have")
    for n in ("README.md", *REPLAY12):
        if n not in s12:
            fails.append(f"[3] RC12 has no {n}")
    accounted = {"README.md", "SHA256SUMS", *REPLAY12}
    n_same = 0
    for n in s11:
        if n in ("README.md",) or n in REPLAY11:
            continue
        dst = fmap.get(n, n)
        accounted.add(dst)
        if dst not in s12:
            fails.append(f"[3] RC11's {n} is not in RC12 as {dst}")
            continue
        if n in fmap and n in s12:
            fails.append(f"[3] {n} is in RC12 under its old name as well")
        if n in pkg_npz:
            continue
        if (p12 / dst).read_bytes() != (p11 / n).read_bytes():
            fails.append(f"[3] RC12's {dst} is not RC11's {n} byte for byte")
        else:
            n_same += 1
    extra = sorted((set(s12) | {"SHA256SUMS"}) - accounted)
    if extra:
        fails.append(f"[3] RC12 has files RC11 does not account for: {extra}")
    print(f"[3] files: {n_same} byte-identical to RC11's ({sum(1 for o in fmap if o in s11)} of them renamed); "
          f"npz with renamed keys: {len(pkg_npz)}; unaccounted: {len(extra)}")

    # [4] arrays (package)
    n_arr = 0
    for c, m in pkg_npz.items():
        if c not in s11 or c not in s12:
            fails.append(f"[4] {c} is missing from a package")
            continue
        n_arr += check_npz(c, (p11 / c).read_bytes(), (p12 / c).read_bytes(), m, fails)

    # [5] the replay
    d11, d12 = set(), set()
    t11 = tar_files((p11 / REPLAY11[0]).read_bytes(), TOP11, fails, d11)
    t12 = tar_files((p12 / REPLAY12[0]).read_bytes(), TOP12, fails, d12) if (p12 / REPLAY12[0]).is_file() else {}
    if t12 and d12 != d11:
        fails.append(f"[5] replay directories: extra {sorted(d12 - d11)}, missing {sorted(d11 - d12)}")
    # the changed and added members are the reviewed ones
    pins = {**brp.SRC_SHA, "data/figs/fig_arrays_fig2fig3.npz": brp.SUBSET_SHA,
            "code/figs/check_subset.py": brp.CHECK_SUBSET_SHA}
    for n, h in sorted(pins.items()):
        if n in t12 and sha(t12[n]) != h:
            fails.append(f"[5] replay {n} is not the reviewed version (sha256 {sha(t12[n])[:16]}..., pinned {h[:16]}...)")
    if "expected/values.tex" in t11 and "expected/values.tex" in t12:
        try:
            m11, m12 = rn.macros(t11["expected/values.tex"].decode()), rn.macros(t12["expected/values.tex"].decode())
            moved = sorted(k for k in m11 if m12.get(k) != m11[k])
            if moved or set(m12) - set(m11) != brp.ADDED_MACROS:
                fails.append(f"[5] replay expected/values.tex: RC11's macros changed {moved}; added "
                             f"{sorted(set(m12) - set(m11))}, not {sorted(brp.ADDED_MACROS)}")
        except SystemExit as e:
            fails.append(f"[5] replay expected/values.tex: {e}")
    if set(t12) != set(t11) | REPLAY_ADDED:
        fails.append(f"[5] replay members: extra {sorted(set(t12) - set(t11) - REPLAY_ADDED)}, missing "
                     f"{sorted((set(t11) | REPLAY_ADDED) - set(t12))}")
    diff = sorted(n for n in t11 if n in t12 and t12[n] != t11[n])
    rkeyed = {c[len("replay:"):] for c in kmaps if c.startswith("replay:")}
    allowed = {n for n in REPLAY_CHANGED if not n.endswith(".npz")} | rkeyed
    if rkeyed - REPLAY_CHANGED:
        fails.append(f"[4] RENAMES.tsv renames keys in replay members not in REPLAY_CHANGED: {sorted(rkeyed - REPLAY_CHANGED)}")
    if set(diff) - allowed:
        fails.append(f"[5] replay members changed beyond {sorted(allowed)} (an npz changes only with its rename rows): "
                     f"{sorted(set(diff) - allowed)}")
    # the replay companion: the tarball's sha256, then the tarball's own SHA256SUMS
    comp = (p12 / REPLAY12[1]).read_text().splitlines() if (p12 / REPLAY12[1]).is_file() else []
    body = [ln for ln in comp if not ln.startswith("#")]
    tb_sha = sha((p12 / REPLAY12[0]).read_bytes()) if (p12 / REPLAY12[0]).is_file() else ""
    inner = t12.get("SHA256SUMS", b"").decode().splitlines()
    rows_in = [ln.partition("  ") for ln in inner]
    if (not body or body[0] != f"{tb_sha}  {Path(REPLAY12[0]).name}" or body[1:] != inner
            or sorted(n for _, _, n in rows_in) != sorted(f"./{n}" for n in t12 if n != "SHA256SUMS")
            or any(n[2:] not in t12 or sha(t12[n[2:]]) != h for h, _, n in rows_in)):
        fails.append(f"[3] {REPLAY12[1]} does not name the tarball's sha256 and its exact, checking SHA256SUMS")
    for c, m in kmaps.items():
        if c.startswith("replay:"):
            mem = c[len("replay:"):]
            if mem not in t11 or mem not in t12:
                fails.append(f"[4] replay {mem} is missing")
                continue
            n_arr += check_npz(f"replay {mem}", t11[mem], t12[mem], m, fails)
    n_keys = sum(len(m) for m in kmaps.values())
    print(f"[4] arrays: {n_keys} renamed keys in {len(kmaps)} npz; {n_arr} members byte-identical to RC11's")
    print(f"[5] replay: {len(t12)} members; changed {diff}; added {sorted(set(t12) - set(t11))}")

    # [1] a "-" pair's old stem names nothing in RC11
    names11 = list(s11) + [f"{n}:{k}" for n in s11 if n.endswith(".npz") for k in rn.npz_members((p11 / n).read_bytes())]
    names11 += list(t11) + [f"{n}:{k}" for n, b in t11.items() if n.endswith(".npz") for k in rn.npz_members(b)]
    for r in rows:
        ost = rn.PAIR_STEMS.get(r["d3_old"], (None,))[0]
        if r["container"] == "-" and ost:
            hit = [n for n in names11 if rn.stem_of(n.rpartition(":")[2] if ":" in n else n) == ost]
            if hit:
                fails.append(f"[1] pair {r['d3_old']} is marked '-' but RC11 has {hit}")

    # [6] no old name left
    old_left = [n for n in s12 if rn.OLD_NAME.search(n)]
    for n in s12:
        if n.endswith(".npz"):
            old_left += [f"{n}:{k}" for k in rn.npz_members((p12 / n).read_bytes()) if rn.OLD_NAME.search(k)]
    for n, b in t12.items():
        if rn.OLD_NAME.search(n):
            old_left.append(f"replay:{n}")
        if n.endswith(".npz"):
            old_left += [f"replay:{n}:{k}" for k in rn.npz_members(b) if rn.OLD_NAME.search(k)]
    if old_left:
        fails.append(f"[6] old names in RC12: {old_left}")
    print(f"[6] old symbol names among RC12's files and npz keys: {len(old_left)}")

    for f in fails:
        print("FAIL", f)
    print("CHECK RC12:", "PASS" if not fails else f"FAIL ({len(fails)})")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
