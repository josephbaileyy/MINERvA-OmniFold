#!/usr/bin/env python3
"""Build package-rc12: package-rc11 with the note's symbols as file and array names, and the RC12 replay.

usage: python3 -I build_rc12.py RC11_DIR REPLAY_DIR README_RC12 OUT_DIR
  RC11_DIR     package-rc11 (read only; its SHA256SUMS must be e3f0833f... and must check)
  REPLAY_DIR   build_rc12_replay.py's output: the RC12 replay tarball and RC12-SHA256SUMS.txt
  README_RC12  the RC12 package README (src/package-README.md)
  OUT_DIR      must not exist

RENAMES.tsv's "file" rows rename package files (bytes unchanged); its "pkg:" rows rename npz keys (every .npy member's
bytes unchanged, rc12_names.rename_npz). Checks, each fatal:
  1. every rc11 file matches rc11's SHA256SUMS (pinned), which lists every file;
  2. the replay tarball has the sha256 pinned here and named by RC12-SHA256SUMS.txt, whose contents rows are the
     tarball's own SHA256SUMS and check against its members (regular files only, no path twice); it replaces rc11's
     replay pair;
  3. the output: rc11's files byte for byte under their RC12 names, except README.md, SHA256SUMS, the replay pair and the
     renamed npz files; each renamed npz holds rc11's members in order under their RC12 keys, with rc11's bytes and
     compression, and no old key; SHA256SUMS lists every file and checks. check_rc12.py then proves the renames.
"""
import hashlib
import io
import shutil
import tarfile
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rc12_names as rn  # noqa: E402

RC11_SUMS_SHA = "e3f0833f3d928929bc22ec95b1240a9b53a9de1099c6033d5a613e8086dc65e9"  # package-rc11's SHA256SUMS
RC12_REPLAY_SHA = "134b959f8abcce95e09254128014549d41480f98e35d78d6c1ece8a74dc38fc5"  # build-rc12-replay.log [6]
REPLAY_OLD = ("replay/minerva-omnifold-article-release-rc11.tar.gz", "replay/RC11-SHA256SUMS.txt")
REPLAY_NEW = ("replay/minerva-omnifold-article-release-rc12.tar.gz", "replay/RC12-SHA256SUMS.txt")
sha = lambda b: hashlib.sha256(b).hexdigest()


def stop(msg):
    raise SystemExit(f"build_rc12: {msg}")


def read_sums(d):
    rows = {}
    for ln in (d / "SHA256SUMS").read_text().splitlines():
        h, _, name = ln.partition("  ")
        rows[name] = h
    return rows


def main(argv):
    if len(argv) != 5:
        print(__doc__)
        return 2
    rc11, replay, readme, out = (Path(a) for a in argv[1:])
    if out.exists():
        stop(f"{out} exists")
    if sha((rc11 / "SHA256SUMS").read_bytes()) != RC11_SUMS_SHA:
        stop("rc11's SHA256SUMS is not the pinned one")
    sums = read_sums(rc11)
    files = sorted(str(p.relative_to(rc11)) for p in rc11.rglob("*") if p.is_file())
    if sorted(set(sums) | {"SHA256SUMS"}) != files:
        stop(f"rc11's SHA256SUMS does not list exactly its files: {sorted(set(files) ^ (set(sums) | {'SHA256SUMS'}))}")
    for n, h in sums.items():
        if sha((rc11 / n).read_bytes()) != h:
            stop(f"rc11 {n} does not match its SHA256SUMS")
    print(f"[1] rc11: {len(sums)} files match its SHA256SUMS ({RC11_SUMS_SHA[:16]}...)")
    tb, tbs = replay / Path(REPLAY_NEW[0]).name, replay / Path(REPLAY_NEW[1]).name
    if sha(tb.read_bytes()) != RC12_REPLAY_SHA:
        stop(f"{tb} is not {RC12_REPLAY_SHA}")
    if f"{RC12_REPLAY_SHA}  {tb.name}" not in tbs.read_text().splitlines():
        stop(f"{tbs} does not name the tarball's sha256")
    inner, comp = {}, [ln for ln in tbs.read_text().splitlines() if not ln.startswith("#")]
    with tarfile.open(tb, "r:gz") as t:
        for m in t.getmembers():
            rel = m.name.partition("/")[2]
            if not (m.isfile() or m.isdir()) or (m.isfile() and rel in inner):
                stop(f"{tb.name}: member {m.name} is not a regular file or directory, or occurs twice")
            if m.isfile():
                inner[rel] = t.extractfile(m).read()
    want = sorted(f"{sha(b)}  ./{r}" for r, b in inner.items() if r != "SHA256SUMS")
    if (not comp or comp[0] != f"{RC12_REPLAY_SHA}  {tb.name}"
            or comp[1:] != inner.get("SHA256SUMS", b"").decode().splitlines() or sorted(comp[1:]) != want):
        stop(f"{tbs.name}: its contents rows are not the tarball's own, checking SHA256SUMS")
    if not all(n in sums for n in REPLAY_OLD):
        stop("rc11 has no replay pair to replace")
    print(f"[2] replay: {tb.name} {RC12_REPLAY_SHA[:16]}..., named by {tbs.name}; replaces {', '.join(REPLAY_OLD)}")
    rows = rn.read_table()
    fmap = rn.file_map(rows)
    kmaps = {c[len("pkg:"):]: m for c, m in rn.key_maps(rows).items() if c.startswith("pkg:")}
    for n in list(fmap) + list(kmaps):
        if n not in sums:
            stop(f"RENAMES.tsv names {n}, which rc11 does not have")
    out.mkdir(parents=True)
    for n in sums:
        if n == "README.md" or n in REPLAY_OLD:
            continue
        dst = out / fmap.get(n, n)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if n in kmaps:
            dst.write_bytes(rn.rename_npz((rc11 / n).read_bytes(), kmaps[n]))
            a, b = rn.npz_members((rc11 / n).read_bytes()), rn.npz_members(dst.read_bytes())
            if list(b.items()) != [(kmaps[n].get(k[:-4], k[:-4]) + ".npy", v) for k, v in a.items()]:
                stop(f"{n}: the renamed npz is not rc11's members under RENAMES.tsv's keys")
            if any(rn.OLD_NAME.search(k) for k in b):
                stop(f"{n}: old keys left: {[k for k in b if rn.OLD_NAME.search(k)]}")
        else:
            shutil.copyfile(rc11 / n, dst)
    shutil.copyfile(readme, out / "README.md")
    for src, n in ((tb, REPLAY_NEW[0]), (tbs, REPLAY_NEW[1])):
        (out / n).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, out / n)
    names = ["README.md"] + sorted(str(p.relative_to(out)) for p in out.rglob("*")
                                   if p.is_file() and p.name != "SHA256SUMS" and str(p.relative_to(out)) != "README.md")
    (out / "SHA256SUMS").write_text("".join(f"{sha((out / n).read_bytes())}  {n}\n" for n in names))
    got = read_sums(out)
    same = [n for n in sums if n != "README.md" and n not in kmaps and got.get(fmap.get(n, n)) == sums[n]]
    want_same = len(sums) - 1 - len(REPLAY_OLD) - len(kmaps)
    npz_left = [f"{n}:{k}" for n in got if n.endswith(".npz") for k in rn.npz_members((out / n).read_bytes())
                if rn.OLD_NAME.search(k)]
    if len(same) != want_same or len(got) != len(sums) or npz_left or any(rn.OLD_NAME.search(n) for n in got):
        stop(f"the package is not rc11 renamed: {len(same)} files byte for byte (want {want_same}), {len(got)} files")
    print(f"[3] {out}: {len(same)} rc11 files byte for byte ({len(fmap)} of them renamed), {len(kmaps)} npz with keys "
          f"renamed, README.md and the replay pair replaced; SHA256SUMS {sha((out / 'SHA256SUMS').read_bytes())}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
