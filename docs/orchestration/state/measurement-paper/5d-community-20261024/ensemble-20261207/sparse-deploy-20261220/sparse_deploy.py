"""The sparse deploy (DIR-OK-SPARSE-DEPLOY-DESIGN-1220): its cones, the paths each deploy must hold, and real measurement.

    python3 -B sparse_deploy.py measure [--rev REV]   build each sparse deploy at REV from this checkout's objects
                                                      (git clone --shared --no-checkout into a temp dir, removed at the
                                                      end) and print the inode count of each, as the logins count them

The logins (verify-arrays-20261211/login_verify.sh, arrays-a-20261210/login_arrays_a.sh) clone with --no-checkout, run
``git sparse-checkout set --cone --no-sparse-index --stdin`` with the bound cone file, then check out; arrays-a's producer
worktree is added with --no-checkout and gets its OWN cone (deploy-cone-producer.txt) the same way. This module does the
same sequence on a local clone, so the tests read the tree the login builds.

What a deploy must hold (T1, ``required``):
  verify wrapper:  login_verify's BOUND files; the guard's callee and data constants (``ENS / "<dir>" / "<file>"`` and
                   DEFINITION_REL in verify_guard.py; F0 and its gate files in verify_f0_class.py; the release roster in
                   ensemble_class_verify.py); every tracked path named literally in a bound text file.
  arrays-a wrapper: login_arrays_a's BOUND files; every tracked path a class table names ({W}/... in cmd and argv, the
                   fence/fix/input_manifest/roster paths, the members' attempt files); every tracked path named literally
                   in a bound text file.
  producer:        at each table's producer_commit, the members' code_sha256 files and every producer dir
                   ens_capture.producer_first walks (nd-unfolding, nd-unfolding/pv-ladder, 2d-unfolding) WHOLE.
A literal is a token of the form a/b[/c...] in a bound .py or .sh file; it is required when it is a tracked FILE at REV,
so a file mentioned only in a comment is required too: over-inclusion fails closed (the test names it) and is resolved
by a reviewed entry in the test's NOT_READ table. A literal dir is a prefix or an enumeration root (T2's table).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]
E = ENS.relative_to(REPO).as_posix()
VPKG = f"{E}/verify-arrays-20261211"
APKG = f"{E}/arrays-a-20261210"
CONES = {"verify": f"{VPKG}/deploy-cone.txt", "wrapper": f"{APKG}/deploy-cone-wrapper.txt",
         "producer": f"{APKG}/deploy-cone-producer.txt"}
LOGINS = {"verify": f"{VPKG}/login_verify.sh", "arrays-a": f"{APKG}/login_arrays_a.sh"}
#: the inode caps the logins pin (DEPLOY_INODE_CAP)
CAPS = {"verify": 12000, "arrays-a": 30000}
#: the dirs ens_capture.producer_first puts on sys.path and walks whole (its callers' subdirs, plus 2d-unfolding)
PRODUCER_WALKED = ("nd-unfolding", "nd-unfolding/pv-ladder", "2d-unfolding")
TOKEN = re.compile(r"(?<![A-Za-z0-9_.{}$/-])([A-Za-z0-9_][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_.-]+)+)")
GIT_ENV = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}


def git(*args: str, cwd: Path | str | None = None, check: bool = True) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_ENV)
    r = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=cwd, env=env, capture_output=True,
                       text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: rc {r.returncode}: {r.stderr.strip()[:500]}")
    return r.stdout


def show(rev: str, path: str) -> str:
    return git("show", f"{rev}:{path}", cwd=REPO)


def tracked(rev: str) -> tuple[set[str], set[str]]:
    files = set(git("ls-tree", "-r", "--name-only", "-z", rev, cwd=REPO).split("\0")) - {""}
    dirs = {p.rsplit("/", 1)[0] for p in files if "/" in p}
    dirs |= {d.rsplit("/", i)[0] for d in list(dirs) for i in range(1, d.count("/") + 1)}
    return files, dirs


def cone(rev: str, name: str) -> list[str]:
    return show(rev, CONES[name]).splitlines()


def bound_files(rev: str, login: str) -> list[str]:
    """The BOUND heredoc of a login at rev: its '<sha256>  <path>' rows' paths."""
    text = show(rev, LOGINS[login])
    blocks = re.findall(r"<<'SUMS'\n(.*?)\nSUMS\n", text, re.S)
    if len(blocks) != 1:
        raise RuntimeError(f"{LOGINS[login]}: not one BOUND heredoc")
    return [row.split("  ", 1)[1] for row in blocks[0].splitlines()]


def literals(text: str, files: set[str]) -> set[str]:
    """The tracked FILES a code text names literally (a dir named literally is a prefix or an enumeration root: T2's)."""
    return {tok.rstrip(".") for tok in TOKEN.findall(text) if tok.rstrip(".") in files}


def guard_constants(rev: str) -> set[str]:
    """The verify guard's and its callees' repo paths built from ENS/F0/REPO plus string parts."""
    out = set()
    for rel, base in ((f"{VPKG}/verify_guard.py", E), (f"{E}/f0-class-verify-20261219/verify_f0_class.py", E)):
        src = show(rev, rel)
        for m in re.finditer(r'\bENS((?:\s*/\s*"[^"]+")+)', src):
            out.add("/".join([base, *re.findall(r'"([^"]+)"', m.group(1))]))
        for m in re.finditer(r'\bF0((?:\s*/\s*"[^"]+")+)', src):
            if "f0-20261213" in src:
                out.add("/".join([E, "f0-20261213", *re.findall(r'"([^"]+)"', m.group(1))]))
        m = re.search(r"DEFINITION_REL = \(([^)]*)\)", src)
        if m:
            out.add("/".join(re.findall(r'"([^"]+)"', m.group(1))))
    src = show(rev, f"{E}/class-verifier-20261209/ensemble_class_verify.py")
    out |= set(re.findall(r'REPO\s*/\s*"([^"]+)"', src))
    return out


def walk(obj, acc: set[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            acc.add(k)
            walk(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            walk(v, acc)
    elif isinstance(obj, str):
        acc.add(obj)
        acc.update(re.findall(r"\{(?:W|PROD)\}/([A-Za-z0-9_./-]+)", obj))


def tables(rev: str) -> dict[str, dict]:
    names = [p for p in git("ls-tree", "--name-only", rev, f"{APKG}/tables/", cwd=REPO).split()
             if re.fullmatch(rf"{re.escape(APKG)}/tables/arrays-a-[A-Za-z0-9]+\.json", p)]
    return {p.rsplit("arrays-a-", 1)[1][:-5]: json.loads(show(rev, p)) for p in names}


def required(rev: str, which: str) -> dict[str, str]:
    """{path: why} that the deploy `which` (verify | wrapper) must hold at rev."""
    files, dirs = tracked(rev)
    req: dict[str, str] = {}

    def need(paths, why):
        for p in paths:
            p = p.replace("{W}/", "").replace("{PROD}/", "")
            if p in files or p in dirs:
                req.setdefault(p, why)
    login = "verify" if which == "verify" else "arrays-a"
    bound = bound_files(rev, login)
    need(bound, "bound")
    for b in bound:
        if b.endswith((".py", ".sh")):         # code only: a data file (a roster, a table) lists paths it pins, not reads
            need(literals(show(rev, b), files), f"literal in {b}")
    need(literals(show(rev, LOGINS[login]), files), "literal in the login")
    if which == "verify":
        need(guard_constants(rev), "guard constant")
    else:
        for cls, t in tables(rev).items():
            acc: set[str] = set()
            walk({k: v for k, v in t.items() if k != "members"}, acc)
            for m in t["members"]:
                walk({k: v for k, v in m.items() if k not in ("reads", "code_sha256")}, acc)
            need(acc, f"table {cls}")
    return req


def producer_required(rev: str) -> dict[str, dict[str, str]]:
    """{producer_commit: {path: why}}: the code files every table's members hash, and the walked producer dirs."""
    out: dict[str, dict[str, str]] = {}
    for cls, t in tables(rev).items():
        c = t["producer_commit"]
        files, dirs = tracked(c)
        r = out.setdefault(c, {})
        for m in t["members"]:
            for p in (m.get("code_sha256") or {}):
                r.setdefault(p, f"code_sha256 of {cls}")
        for d in PRODUCER_WALKED:
            if d in dirs:
                r.setdefault(d, "walked whole by producer_first")
    return out


def in_cone(path: str, cone_dirs: list[str], is_dir: bool) -> bool:
    """Is path WHOLLY materialized by the cone? A path equal to or under a cone dir is; so is a FILE directly in the
    root or in an ancestor of a cone dir (cone mode brings those in); any other dir, an ancestor's included, is not."""
    if any(path == d or path.startswith(d + "/") for d in cone_dirs):
        return True
    if is_dir:
        return False
    parent = path.rsplit("/", 1)[0] if "/" in path else ""
    return parent == "" or any(d.startswith(parent + "/") for d in cone_dirs)


class Deploy:
    """A sparse deploy built the logins' way in a temp dir: clone --shared --no-checkout, sparse-checkout set --cone
    --no-sparse-index --stdin < cone, checkout --detach; optionally a producer worktree with its own cone."""

    def __init__(self, rev: str, cone_name: str, src: Path = REPO):
        self.tmp = Path(tempfile.mkdtemp(prefix="sparse-deploy-"))
        self.dd = self.tmp / "deploy"
        self.w = self.dd / "wrapper"
        git("clone", "--quiet", "--no-checkout", "--shared", str(src), str(self.w))
        self.set_cone(self.w, cone(rev, cone_name))
        git("-C", str(self.w), "checkout", "--quiet", "--detach", rev)

    @staticmethod
    def set_cone(where: Path, dirs: list[str], sparse_index: bool = False) -> None:
        flag = "--sparse-index" if sparse_index else "--no-sparse-index"
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_ENV)
        subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-C", str(where), "sparse-checkout", "set", "--cone",
                        flag, "--stdin"], input="".join(d + "\n" for d in dirs), text=True, check=True, env=env,
                       capture_output=True)

    def add_producer(self, commit: str, dirs: list[str]) -> Path:
        p = self.dd / f"producer-{commit}"
        git("-C", str(self.w), "worktree", "add", "--quiet", "--no-checkout", "--detach", str(p), commit)
        self.set_cone(p, dirs)
        git("-C", str(p), "checkout", "--quiet", "--detach", commit)
        return p

    def close(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)


def count(root: Path) -> int:
    """find ROOT -xdev | wc -l: root itself, then every entry below it (no link followed)."""
    n = 1
    for _, ds, fs in os.walk(root):
        n += len(ds) + len(fs)
    return n


def measure(rev: str) -> list[str]:
    lines = []
    d = Deploy(rev, "verify")
    try:
        lines.append(f"verify deploy={count(d.dd)} wrapper={count(d.w)} cap={CAPS['verify']}")
    finally:
        d.close()
    for c in sorted(producer_required(rev)):
        d = Deploy(rev, "wrapper")
        try:
            p = d.add_producer(c, cone(rev, "producer"))
            lines.append(f"arrays-a producer={c} deploy={count(d.dd)} wrapper={count(d.w)} producer={count(p)} "
                         f"cap={CAPS['arrays-a']}")
        finally:
            d.close()
    return lines


def main(argv: list[str]) -> int:
    if not argv or argv[0] != "measure" or len(argv) not in (1, 3) or (len(argv) == 3 and argv[1] != "--rev"):
        print(__doc__)
        return 2
    rev = git("rev-parse", "--verify", (argv[2] if len(argv) == 3 else "HEAD") + "^{commit}", cwd=REPO).strip()
    print(f"rev={rev} git={git('--version').strip()}")
    for line in measure(rev):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
