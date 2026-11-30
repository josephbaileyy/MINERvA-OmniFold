#!/usr/bin/env python3
"""Fatal checks on the final RC11 build (2026-11-29).

The rebuild after 9049fb4c changes only the replay README, to Joseph's approved candidate (c22a135b): its references
to the note are brought up to date (the cut (E_avail, W) generator figure, the byte-for-byte Fig. 2 claim, "the
article", the figure numbers). His earlier two changes (the statement on the covariances; the note's title) stay.

usage: python3 -I check_rc11_final.py NEW_PKG PREV_SUMS RC10_PKG REPO
  NEW_PKG    the new package-rc11 build
  PREV_SUMS  a copy of the previous rc11 build's SHA256SUMS (sha256 9049fb4c...)
  RC10_PKG   package-rc10 (its replay tarball is the reference for every tarball member)
  REPO       the analysis repository; values.tex is read at origin/main (fetch first)

Every check runs; each failure is printed, and any failure makes the exit status 1:
  1. NEW_PKG's SHA256SUMS lists every file and every file matches it;
  2. against the 9049fb4c build: the only files that differ are the replay pair (the deposit README is unchanged);
  3. the tarball: every member except README.md and SHA256SUMS is RC10's bytes, with RC10's metadata; the member list
     is RC10's; the tarball's sha256 is the one RC11-SHA256SUMS.txt names;
  4. the replay README is the approved candidate, byte for byte (sha256 c22a135b...);
  5. the covariance statement is one whole line, byte-exact, of the deposit README and of the replay README;
  6. the note's current title is in both READMEs, and the old title is in no deposit file and no tarball member, also
     with whitespace normalized;
  7. the tarball's expected/values.tex defines the same 154 macros, with the same values, as values.tex at origin/main
     now (the claim the replay README makes as of main 95754b36).
"""
import hashlib
import io
import re
import subprocess
import sys
import tarfile
from pathlib import Path

PREV_SUMS_SHA = "9049fb4cd73a00e71272d884328cdd66a12abadf9d17e37e99ac7e73b3093863"
RC10_TB_SHA = "0ecf8122b824bdde2b0bd3b16100d89a0558b47024c572b7737fd8ef0cf4ec22"
REPLAY_README_SHA = "c22a135b7ba1e3b56b149359864cc2b2863b0388286514a3b5b21017ab528cd6"
N_MACROS = 154
PARA = ("The covariances in this release propagate the specified uncertainty sources and do not yet include an "
        "unfolding-bias term. In held-out closure tests their joint intervals fall short, and calibrated joint "
        "confidence regions and generator-fit significances have not been established. Sections 3.3 and 5.3.3 of the "
        "accompanying note give the details.")
NEW_TITLE = "Multidimensional neutrino cross-section measurements with unbinned unfolding of MINERvA public data"
OLD_TITLE = "Unbinned OmniFold analysis of MINERvA charged-current inclusive data"
REPLAY = ("replay/minerva-omnifold-article-release-rc11.tar.gz", "replay/RC11-SHA256SUMS.txt")
MACRO = re.compile(r"\\newcommand\{\\(\w+)\}\{([^}]*)\}")
sha = lambda b: hashlib.sha256(b).hexdigest()
fails = []


def fail(msg):
    fails.append(msg)
    print(f"  FAIL: {msg}")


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


def main(argv):
    if len(argv) != 5:
        print(__doc__)
        return 2
    new, prev, rc10, repo = (Path(a) for a in argv[1:])
    s_b = (new / "SHA256SUMS").read_bytes()
    s = sums(s_b)
    files = sorted(str(p.relative_to(new)) for p in new.rglob("*") if p.is_file())
    if sorted(set(s) | {"SHA256SUMS"}) != files:
        fail("SHA256SUMS does not list exactly the package's files")
    bad = [n for n, h in s.items() if not (new / n).is_file() or sha((new / n).read_bytes()) != h]
    if bad:
        fail(f"these do not match SHA256SUMS: {bad}")
    print(f"[1] {new.name}: {len(s)} files listed; SHA256SUMS {sha(s_b)}")
    p_b = prev.read_bytes()
    if sha(p_b) != PREV_SUMS_SHA:
        fail(f"{prev} is not the 9049fb4c SHA256SUMS")
    p = sums(p_b)
    differ = sorted(n for n in set(s) | set(p) if s.get(n) != p.get(n))
    if differ != sorted(REPLAY):
        fail(f"against 9049fb4c, these differ (only the replay pair may): {differ}")
    print(f"[2] against 9049fb4c: differ {differ}")
    tb = (new / REPLAY[0]).read_bytes()
    if f"{sha(tb)}  minerva-omnifold-article-release-rc11.tar.gz" not in (new / REPLAY[1]).read_text().splitlines():
        fail("RC11-SHA256SUMS.txt does not name the tarball's sha256")
    tb10 = (rc10 / "replay/minerva-omnifold-article-release-rc10.tar.gz").read_bytes()
    if sha(tb10) != RC10_TB_SHA:
        fail("RC10's tarball is not 0ecf8122")
    m11 = members(tb, "minerva-omnifold-article-release-rc11")
    m10 = members(tb10, "minerva-omnifold-article-release-rc10")
    if sorted(m11) != sorted(m10):
        fail(f"tarball member lists differ: {sorted(set(m11) ^ set(m10))}")
    for r in sorted(set(m10) & set(m11)):
        if m11[r][0] != m10[r][0]:
            fail(f"tarball {r}: metadata differs from RC10's")
        if r not in ("README.md", "SHA256SUMS") and m11[r][1] != m10[r][1]:
            fail(f"tarball {r}: bytes differ from RC10's")
    print(f"[3] tarball {sha(tb)}: {len(m11)} members checked against RC10's")
    readme11 = m11.get("README.md", (None, b""))[1]
    if sha(readme11) != REPLAY_README_SHA:
        fail(f"the replay README is not the approved candidate c22a135b ({sha(readme11)})")
    print(f"[4] replay README {sha(readme11)}")
    readmes = {"deposit README.md": (new / "README.md").read_bytes(), "replay README.md": readme11}
    for where, b in readmes.items():
        if b.split(b"\n").count(PARA.encode()) != 1:
            fail(f"the covariance statement is not one whole line of the {where}")
    print("[5] the covariance statement, as one whole line, in both READMEs")
    for where, b in readmes.items():
        if NEW_TITLE.encode() not in b:
            fail(f"the note's title is not in the {where}")
    for where, b in [(f"deposit {n}", (new / n).read_bytes()) for n in s if (new / n).is_file()] + \
                    [(f"tarball {r}", b) for r, (_, b) in m11.items() if b is not None]:
        if OLD_TITLE.encode() in b or OLD_TITLE.encode() in b" ".join(b.split()):
            fail(f"the old title appears in {where}")
    print("[6] the note's title in both READMEs; the old title in no deposit file or tarball member")
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "origin/main"], check=True, capture_output=True,
                          text=True).stdout.strip()
    main_values = subprocess.run(["git", "-C", str(repo), "show", f"{head}:docs/analysis-note/values.tex"], check=True,
                                 capture_output=True, text=True).stdout
    a = dict(MACRO.findall(m11["expected/values.tex"][1].decode()))
    b = dict(MACRO.findall(main_values))
    if not (len(a) == len(b) == N_MACROS and a == b):
        fail(f"expected/values.tex and main's do not define the same {N_MACROS} macros with the same values: "
             f"{len(a)} vs {len(b)}, differ {sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))}")
    print(f"[7] expected/values.tex vs values.tex at origin/main {head}: {len(a)} and {len(b)} macros, "
          f"equal {a == b}")
    if fails:
        print(f"CHECK RC11 FINAL: FAIL ({len(fails)})")
        return 1
    print("CHECK RC11 FINAL: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
