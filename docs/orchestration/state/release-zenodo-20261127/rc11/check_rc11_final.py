#!/usr/bin/env python3
"""Fatal checks on the final RC11 build (Joseph's two README changes, 2026-11-29, relayed by rewrite-helper).

usage: python3 -I check_rc11_final.py NEW_PKG PREV_SUMS RC10_PKG
  NEW_PKG    the new package-rc11 build
  PREV_SUMS  a copy of the previous rc11 build's SHA256SUMS (sha256 597976ad...)
  RC10_PKG   package-rc10 (its replay tarball is the reference for every tarball member)

Each check stops the run:
  1. NEW_PKG's SHA256SUMS lists every file and every file matches it;
  2. against the 597976ad build: the only files that differ or are missing are README.md, SHA256SUMS and the replay
     pair (replay/minerva-omnifold-article-release-rc11.tar.gz, replay/RC11-SHA256SUMS.txt);
  3. the tarball: every member except README.md and SHA256SUMS is RC10's bytes, with RC10's metadata; the member list
     is RC10's; the tarball's sha256 is the one RC11-SHA256SUMS.txt names;
  4. the covariance statement appears byte-exact (one whole line) in the deposit README and the replay README;
  5. the note's current title appears byte-exact in both READMEs, and the old title appears nowhere in either package
     or tarball, also with whitespace normalized (it was line-wrapped).
"""
import hashlib
import io
import sys
import tarfile
from pathlib import Path

PREV_SUMS_SHA = "597976ad3be58cdc63ac8965493207c999062170f1e14b64878c5af7bac616a1"
RC10_TB_SHA = "0ecf8122b824bdde2b0bd3b16100d89a0558b47024c572b7737fd8ef0cf4ec22"
PARA = ("The covariances in this release propagate the specified uncertainty sources and do not yet include an "
        "unfolding-bias term. In held-out closure tests their joint intervals fall short, and calibrated joint "
        "confidence regions and generator-fit significances have not been established. Sections 3.3 and 5.3.3 of the "
        "accompanying note give the details.")
NEW_TITLE = "Multidimensional neutrino cross-section measurements with unbinned unfolding of MINERvA public data"
OLD_TITLE = "Unbinned OmniFold analysis of MINERvA charged-current inclusive data"
REPLAY = ("replay/minerva-omnifold-article-release-rc11.tar.gz", "replay/RC11-SHA256SUMS.txt")
sha = lambda b: hashlib.sha256(b).hexdigest()


def stop(msg):
    raise SystemExit(f"check_rc11_final: FAIL: {msg}")


def sums(b):
    return dict(reversed(ln.split("  ", 1)) for ln in b.decode().splitlines())


def members(b, top):
    out = {}
    with tarfile.open(fileobj=io.BytesIO(b), mode="r:gz") as t:
        for m in t.getmembers():
            rel = m.name[len(top) + 1:] if m.name != top else ""
            out[rel] = ((m.type, m.mode, m.mtime, m.uid, m.gid, m.uname, m.gname),
                        t.extractfile(m).read() if m.isfile() else None)
    return out


def no_old_title(where, b):
    if OLD_TITLE.encode() in b or OLD_TITLE.encode() in b" ".join(b.split()):
        stop(f"the old title appears in {where}")


def main(argv):
    if len(argv) != 4:
        print(__doc__)
        return 2
    new, prev, rc10 = (Path(a) for a in argv[1:])
    s_b = (new / "SHA256SUMS").read_bytes()
    s = sums(s_b)
    files = sorted(str(p.relative_to(new)) for p in new.rglob("*") if p.is_file())
    if sorted(set(s) | {"SHA256SUMS"}) != files:
        stop("SHA256SUMS does not list exactly the package's files")
    for n, h in s.items():
        if sha((new / n).read_bytes()) != h:
            stop(f"{n} does not match SHA256SUMS")
    print(f"[1] {new.name}: {len(s)} files match its SHA256SUMS ({sha(s_b)})")
    p_b = prev.read_bytes()
    if sha(p_b) != PREV_SUMS_SHA:
        stop(f"{prev} is not the 597976ad SHA256SUMS")
    p = sums(p_b)
    differ = sorted(n for n in set(s) | set(p) if s.get(n) != p.get(n))
    if differ != sorted(["README.md", *REPLAY]):
        stop(f"against 597976ad, these differ: {differ}")
    print(f"[2] against 597976ad: {len(s) - len(differ)} files byte-identical; differ: {differ}")
    tb = (new / REPLAY[0]).read_bytes()
    if f"{sha(tb)}  minerva-omnifold-article-release-rc11.tar.gz" not in (new / REPLAY[1]).read_text().splitlines():
        stop("RC11-SHA256SUMS.txt does not name the tarball's sha256")
    tb10 = (rc10 / "replay/minerva-omnifold-article-release-rc10.tar.gz").read_bytes()
    if sha(tb10) != RC10_TB_SHA:
        stop("RC10's tarball is not 0ecf8122")
    m11, m10 = members(tb, "minerva-omnifold-article-release-rc11"), members(tb10, "minerva-omnifold-article-release-rc10")
    if sorted(m11) != sorted(m10):
        stop(f"member lists differ: {sorted(set(m11) ^ set(m10))}")
    for r in m10:
        if m11[r][0] != m10[r][0]:
            stop(f"tarball {r}: metadata differs from RC10's")
        if r not in ("README.md", "SHA256SUMS") and m11[r][1] != m10[r][1]:
            stop(f"tarball {r}: bytes differ from RC10's")
    print(f"[3] tarball {sha(tb)}: {len(m11)} members, RC10's metadata, RC10's bytes except README.md and SHA256SUMS")
    readmes = {"deposit README.md": (new / "README.md").read_bytes(), "replay README.md": m11["README.md"][1]}
    for where, b in readmes.items():
        if PARA.encode() + b"\n" not in b or not b.split(b"\n").count(PARA.encode()) == 1:
            stop(f"the covariance statement is not one whole line of the {where}")
    print("[4] the covariance statement is one whole line, byte-exact, in both READMEs")
    for where, b in readmes.items():
        if NEW_TITLE.encode() not in b:
            stop(f"the note's title is not in the {where}")
    for n in s:
        no_old_title(f"deposit {n}", (new / n).read_bytes())
    for r, (_, b) in m11.items():
        if b is not None:
            no_old_title(f"tarball {r}", b)
    print("[5] the note's title is in both READMEs; the old title is in no deposit file and no tarball member "
          "(also whitespace-normalized)")
    print("CHECK RC11 FINAL: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
