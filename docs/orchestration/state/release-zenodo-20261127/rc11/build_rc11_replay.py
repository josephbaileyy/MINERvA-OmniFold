#!/usr/bin/env python3
"""Build the RC11 replay tarball: RC10's tarball with README.md replaced, nothing else changed.

usage: python3 -I build_rc11_replay.py REPO RC10_TARBALL README OUT
  REPO          the analysis repository (build_rc.py is read from git at the commit RC10 used)
  RC10_TARBALL  minerva-omnifold-article-release-rc10.tar.gz (sha256 0ecf8122...)
  README        the RC11 replay README (work/rc11replay/RC11-README.md)
  OUT           where to write minerva-omnifold-article-release-rc11.tar.gz and RC11-SHA256SUMS.txt (must not exist)

Assembled exactly as rc10/build_rc10.py assembled RC10: build_rc.py's build() imported unchanged, the package's
SHA256SUMS regenerated in the same format, two builds that must be byte-identical. Checks, each fatal:
  1. RC10's sha256, build_rc.py's sha256 (94497cb4..., the one RC10's log records);
  2. README.md differs from RC10's; every other member's bytes are RC10's;
  3. the new SHA256SUMS differs from RC10's in the README.md line only;
  4. two builds are byte-identical;
  5. reading the built tarball back: the same member list as RC10 under the new top directory, and every member's
     type, mode, mtime, uid/gid and names equal RC10's; every file's bytes equal RC10's except README.md and SHA256SUMS.
"""
import hashlib
import importlib.util
import io
import subprocess
import sys
import tarfile
from pathlib import Path

RC10_SHA = "0ecf8122b824bdde2b0bd3b16100d89a0558b47024c572b7737fd8ef0cf4ec22"
BUILD_RC_COMMIT = "9e116f555d99e53a69f10fd0c093c361c916796d"  # as rc10/build_rc10.py
BUILD_RC_SHA = "94497cb4ca4f2cb99ec149ecae05689d552d09c6a386a33630abec60199eafd6"
OLD, NEW = "minerva-omnifold-article-release-rc10", "minerva-omnifold-article-release-rc11"
sha = lambda b: hashlib.sha256(b).hexdigest()


def stop(msg):
    raise SystemExit(f"build_rc11_replay: {msg}")


def members(blob, top):
    out = {}
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as t:
        for m in t.getmembers():
            if m.name != top and not m.name.startswith(top + "/"):
                stop(f"member {m.name} is outside {top}/")
            rel = m.name[len(top) + 1:]
            data = t.extractfile(m).read() if m.isfile() else None
            out[rel] = ((m.type, m.mode, m.mtime, m.uid, m.gid, m.uname, m.gname), data)
    return out


def main(argv):
    if len(argv) != 5:
        print(__doc__)
        return 2
    repo, rc10p, readme, out = (Path(a) for a in argv[1:])
    if out.exists():
        stop(f"{out} exists")
    br_src = subprocess.run(["git", "-C", str(repo), "show", f"{BUILD_RC_COMMIT}:publication/release/build_rc.py"],
                            check=True, capture_output=True).stdout
    if sha(br_src) != BUILD_RC_SHA:
        stop("build_rc.py is not the one RC10 used")
    work = out.parent / (out.name + ".tool")
    work.mkdir(parents=True)
    (work / "build_rc.py").write_bytes(br_src)
    spec = importlib.util.spec_from_file_location("build_rc", work / "build_rc.py")
    br = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(br)
    b10 = rc10p.read_bytes()
    if sha(b10) != RC10_SHA:
        stop(f"{rc10p} is not RC10")
    print(f"[1] RC10 {RC10_SHA[:16]}...; build_rc.py {BUILD_RC_SHA[:16]}... (git {BUILD_RC_COMMIT[:8]})")
    m10 = members(b10, OLD)
    rc10 = {r: d for r, (_, d) in m10.items() if d is not None}
    new_readme = readme.read_bytes()
    if new_readme == rc10["README.md"]:
        stop("README.md is unchanged")
    files = {r: d for r, d in rc10.items() if r != "SHA256SUMS"}
    files["README.md"] = new_readme
    for r, d in files.items():
        if r != "README.md" and d != rc10[r]:
            stop(f"{r} differs from RC10")
    print(f"[2] README.md replaced; {len(files) - 1} other files are RC10's bytes")
    files["SHA256SUMS"] = ("\n".join(f"{sha(b)}  ./{rel}" for rel, b in sorted(files.items())) + "\n").encode()
    old_l, new_l = rc10["SHA256SUMS"].decode().splitlines(), files["SHA256SUMS"].decode().splitlines()
    diff = [(a, b) for a, b in zip(old_l, new_l) if a != b]
    if len(old_l) != len(new_l) or len(diff) != 1 or not diff[0][1].endswith("  ./README.md"):
        stop(f"SHA256SUMS differs from RC10's in more than the README.md line: {diff}")
    print("[3] SHA256SUMS differs from RC10's in the README.md line only")
    a, b = br.build(files, NEW), br.build(dict(files), NEW)
    if a != b:
        stop("two builds differ")
    print(f"[4] two builds byte-identical: {sha(a)}")
    m11 = members(a, NEW)
    if sorted(m11) != sorted(m10):
        stop(f"member lists differ: {sorted(set(m11) ^ set(m10))}")
    for r in m10:
        if m11[r][0] != m10[r][0]:
            stop(f"{r}: metadata {m11[r][0]} != RC10's {m10[r][0]}")
        if r not in ("README.md", "SHA256SUMS") and m11[r][1] != m10[r][1]:
            stop(f"{r}: bytes differ from RC10")
    print(f"[5] read back: {len(m11)} members, metadata all RC10's, bytes RC10's except README.md and SHA256SUMS")
    out.mkdir(parents=True)
    (out / f"{NEW}.tar.gz").write_bytes(a)
    outer = [f"# RC11 tarball (byte-reproducible; assembled with publication/release/build_rc.py, sha256 "
             f"{BUILD_RC_SHA[:8]}...)", f"{sha(a)}  {NEW}.tar.gz",
             "# contents (the package's own SHA256SUMS)"] + new_l
    (out / "RC11-SHA256SUMS.txt").write_text("\n".join(outer) + "\n")
    print(f"{NEW}.tar.gz {sha(a)} {len(a)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
