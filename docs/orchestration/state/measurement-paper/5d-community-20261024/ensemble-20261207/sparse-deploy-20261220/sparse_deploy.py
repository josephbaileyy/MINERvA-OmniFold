"""The sparse deploy (DIR-OK-SPARSE-DEPLOY-DESIGN-1220): its cones, the paths each deploy must hold, and real measurement.

    python3 -B sparse_deploy.py measure [--rev REV]   build each sparse deploy at REV from this checkout's objects
                                                      (git clone --shared --no-checkout into a temp dir, removed at the
                                                      end) and print the inode count of each, as the logins count them

The logins (verify-arrays-20261211/login_verify.sh, arrays-a-20261210/login_arrays_a.sh) clone with --no-checkout, run
``git sparse-checkout set --cone --no-sparse-index --stdin`` with the bound cone file, then check out; arrays-a's producer
worktree is added with --no-checkout and gets its OWN cone (deploy-cone-producer.txt) the same way. This module does the
same sequence on a local clone, so the tests read the tree the login builds.

What a deploy must hold (T1, ``required``):
  verify wrapper:  (written to deploy-needs.txt by make_deploy_needs.py, with the files the bound code imports; the login
                   checks each one after the checkout) every roster a class table names; login_verify's BOUND files; the guard's callee and data constants (``ENS / "<dir>" / "<file>"`` and
                   DEFINITION_REL in verify_guard.py; F0 and its gate files in verify_f0_class.py; the release roster in
                   ensemble_class_verify.py); every tracked path named literally in a bound text file.
  arrays-a wrapper: login_arrays_a's BOUND files; every tracked path a class table names ({W}/... in cmd and argv, the
                   fence/fix/input_manifest/roster paths, the members' attempt files); every tracked path a table's
                   input manifest names (C-INPUT opens each entry's receipt in W: ensemble_common.check_receipts and
                   run_arrays_a._rebind_pairs; u39 R3, job 63544151); every tracked path named literally in a bound
                   text file.
  producer:        at each table's producer_commit, the members' code_sha256 files and every producer dir
                   ens_capture.producer_first walks (nd-unfolding, nd-unfolding/pv-ladder, 2d-unfolding) WHOLE.
A literal is a token of the form a/b[/c...] in a bound .py or .sh file; it is required when it is a tracked FILE at REV,
so a file mentioned only in a comment is required too: over-inclusion fails closed (the test names it) and is resolved
by a reviewed entry in the test's NOT_READ table. A literal dir is a prefix or an enumeration root (T2's table).
"""
from __future__ import annotations

import ast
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
FPKG = f"{E}/final-members-20261210"
CONES = {"verify": f"{VPKG}/deploy-cone.txt", "wrapper": f"{APKG}/deploy-cone-wrapper.txt",
         "producer": f"{APKG}/deploy-cone-producer.txt", "final-wrapper": f"{FPKG}/deploy-cone-wrapper.txt",
         "final-producer": f"{FPKG}/deploy-cone-producer.txt"}
LOGINS = {"verify": f"{VPKG}/login_verify.sh", "arrays-a": f"{APKG}/login_arrays_a.sh", "final": f"{FPKG}/login_f.sh"}
#: the inode caps the logins pin (DEPLOY_INODE_CAP)
CAPS = {"verify": 4000, "arrays-a": 30000, "final": 38000}
#: the login each wrapper deploy is made by
LOGIN_OF = {"verify": "verify", "wrapper": "arrays-a", "final-wrapper": "final"}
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


def types(rev: str, paths) -> dict[str, str]:
    """{path: "blob" | "tree"} for the given paths that exist at rev: ONE `git cat-file --batch-check` over exactly
    these paths. Nothing here lists a tree (RULE RGS T1: no repo-wide or E-wide listing, not even in memory)."""
    paths = sorted({p for p in paths if p and "\n" not in p and not p.startswith("/")})
    if not paths:
        return {}
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_ENV)
    r = subprocess.run(["git", "cat-file", "--batch-check=%(objecttype)"], cwd=REPO, env=env, text=True,
                       input="".join(f"{rev}:{p}\n" for p in paths), capture_output=True, check=True)
    out = r.stdout.splitlines()
    assert len(out) == len(paths), (len(out), len(paths))
    return {p: t for p, t in zip(paths, out) if t in ("blob", "tree")}


def cone(rev: str, name: str) -> list[str]:
    return show(rev, CONES[name]).splitlines()


def bound_files(rev: str, login: str) -> list[str]:
    """The BOUND heredoc of a login at rev: its '<sha256>  <path>' rows' paths."""
    text = show(rev, LOGINS[login])
    blocks = re.findall(r"<<'SUMS'\n(.*?)\nSUMS\n", text, re.S)
    if len(blocks) != 1:
        raise RuntimeError(f"{LOGINS[login]}: not one BOUND heredoc")
    return [row.split("  ", 1)[1] for row in blocks[0].splitlines()]


#: a repo-relative path built from a root: f"{_REPO}/x/y", REPO / "x/y" (the sys.path entries code inserts)
ROOTED = re.compile(r'\}/([A-Za-z0-9_][A-Za-z0-9_./-]*)|REPO\s*/\s*"([A-Za-z0-9_][A-Za-z0-9_./-]*)"')


def literals(rev: str, text: str, kind: str = "blob") -> set[str]:
    """The tracked FILES (kind blob) or dirs (kind tree) a code text names literally at rev."""
    toks = {t.rstrip(".") for t in TOKEN.findall(text)}
    toks |= {(a or b).rstrip("./") for a, b in ROOTED.findall(text)}
    return {p for p, t in types(rev, toks).items() if t == kind}


def joined_literals(rev: str, text: str) -> set[str]:
    """The tracked FILES a python text names in a string constant as the parser joins it: a path split over adjacent
    literals (ens_capture.RELEASE, :590-591) is one constant, which the line scan of ``literals`` cannot see."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set()
    toks = {t.rstrip(".") for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
            for t in TOKEN.findall(n.value)}
    return {p for p, t in types(rev, toks).items() if t == "blob"}


#: tracked files a bound .py names in a string constant but READS FROM GIT OBJECTS (`git show <pin>:<path>`), never from
#: the working tree, so no cone needs them (OPEN 2 of #2465, accepted by the director 2026-12-21). Each entry pins the
#: reading code: every anchor must occur EXACTLY ONCE in that file at rev, else the exemption lapses and the path is
#: required again (so it must then be in the cone). For ess_capture: the one subscript of REPO["dp"] is the git_show read
#: (:257), REPO["dp"] carries the path with its sha256, and git_show (:208-215) reads the object and refuses other bytes.
GIT_OBJECT_READS = {
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-cpl/data-product/fd_data_product_cpl.json":
        ("nd-unfolding/ess_e/ess_capture.py", (
            '["dp"]',
            '    dp = json.loads(git_show(deploy, cfg["main_pin"], *cfg["repo"]["dp"]))\n',
            '"fd_data_product_cpl.json", "d6752d2c64aad4426375c03a3171a7015f031e2027928cf89aea6cd3bbb84d50"),\n',
            '    out = subprocess.run(["git", "-C", str(deploy), "show", f"{rev}:{rel}"], capture_output=True, check=False)\n',
            '        raise Failed(f"{rel} at {rev[:9]} has sha256 {got}, pinned {pin}")\n',
        )),
}


def git_object_reads(rev: str, file: str) -> set[str]:
    """The GIT_OBJECT_READS paths that `file` may name without a cone at rev: those whose every anchor occurs there once."""
    out = set()
    for path, (f, anchors) in GIT_OBJECT_READS.items():
        if f == file:
            src = show(rev, f)
            if all(src.count(a) == 1 for a in anchors):
                out.add(path)
    return out


STDLIB = set(sys.stdlib_module_names) | {"__future__"}
IMPORT = re.compile(r"^([ \t]*)(?:import\s+([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*)|from\s+([A-Za-z_]\w*)\s+import\s)",
                    re.M)
#: the dirs a deploy's code runs with on sys.path (besides each importer's own dir and the dirs it names literally)
DEPLOY_PATH = {
    "verify": ("nd-unfolding/ensemble", f"{E}/class-verifier-20261209", f"{E}/arrays-a-20261210"),
    "wrapper": ("nd-unfolding/ensemble", "nd-unfolding/ensemble/fixval", "nd-unfolding", "2d-unfolding",
                f"{E}/pilot-20261208", f"{E}/arrays-a-20261210"),
    "producer": ("nd-unfolding", "nd-unfolding/pv-ladder", "2d-unfolding"),
    "final-wrapper": ("nd-unfolding/ensemble", "nd-unfolding", "2d-unfolding", f"{E}/pilot-20261208",
                      f"{E}/pilot-c-20261209"),
    "final-producer": ("nd-unfolding", "nd-unfolding/pv-ladder", "2d-unfolding"),
}
ALWAYS = ("nd-unfolding/evw5d", "nd-unfolding/ess_e")
STATE = "docs/orchestration/state/"   # ensemble_data and evw5d insert these themselves


def entries(rev: str, which: str) -> list[str]:
    """The python files a deploy RUNS: verify, every bound .py (the guard loads each callee by path); the arrays-a
    wrapper, the driver (the login's preflight and the job) and the entry script of every class table's cmd; the
    final-members wrapper, pilot-c's driver (the preflight and the job), the login's other python steps (the root
    and presubmit checks, the tape references) and the entry script of every cmd in the tables its modes name."""
    if which == "verify":
        return sorted(b for b in bound_files(rev, "verify") if b.endswith(".py"))
    if which == "final-wrapper":
        out = {f"{E}/pilot-c-20261209/run_pilot_c.py", f"{E}/pilot-20261208/pilot_refs.py",
               f"{FPKG}/check_input_roots_f.py", f"{FPKG}/check_presubmit_f.py"}
        for t in final_tables(rev).values():
            for c in [a["cmd"] for a in t["attempts"]] + ([t["table"]["cmd"]] if t.get("table") else []):
                out |= {x.replace("{W}/", "") for x in c[:1] if x.endswith(".py")}
        return sorted(out)
    out = {f"{APKG}/run_arrays_a.py"}
    for t in tables(rev).values():
        for m in t["members"]:
            out |= {x.replace("{W}/", "") for x in m["cmd"][:1] if x.endswith(".py")}
    return sorted(out)


def import_closure(rev: str, start, which: str, cone_rev: str | None = None) -> tuple[set, dict, dict]:
    """Follow every import statement (module level or lazy) from the start files: a name is resolved, in sys.path
    order, against <importer dir>, DEPLOY_PATH[which], the dirs the importer names literally, and ALWAYS (as X.py or
    X/__init__.py, by explicit path). Returns (files followed, {unresolved name: importers}, {name: {(repo file found
    OUTSIDE the cone, importer, "lazy"|"top")}}, every importer kept). The stdlib is skipped; an unresolved name is
    third-party, or a repo module in a folder this function does not search: the caller reviews both."""
    cone_dirs = cone(cone_rev or rev, which)
    seen, todo, unresolved, outside = set(), sorted(start), {}, {}
    while todo:
        f = todo.pop()
        if f in seen or not f.endswith(".py"):
            continue
        seen.add(f)
        text = show(rev, f)
        # a literal dir under docs/orchestration/state/ outside the cone is never a lookup root: that tree holds other
        # lanes' receipts (some read-banned), and no deploy-run code puts one on sys.path
        lit = sorted(d for d in literals(rev, text, "tree")
                     if not d.startswith(STATE) or in_cone(d, cone_dirs, True))
        dirs = [f.rsplit("/", 1)[0] if "/" in f else "", *DEPLOY_PATH[which], *lit, *ALWAYS]
        for ind, a, b in IMPORT.findall(text):
            for m in ([x.strip() for x in a.split(",")] if a else [b]):
                if m in STDLIB:
                    continue
                cands = [c for d in dirs for c in ((f"{d}/{m}.py", f"{d}/{m}/__init__.py") if d else
                                                     (f"{m}.py", f"{m}/__init__.py"))]
                found = types(rev, cands)
                hit = [c for c in cands if c in found]
                if not hit:
                    unresolved.setdefault(m, set()).add(f)
                    continue
                inc = [c for c in hit if in_cone(c, cone_dirs, False)]
                if inc:
                    todo.append(inc[0])
                else:
                    outside.setdefault(m, set()).add((hit[0], f, "lazy" if ind else "top"))
    return seen, unresolved, outside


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


def table_rosters(obj) -> set[str]:
    """Every path a class table gives under a "roster" key (the class's, its anchors'), its member rows aside."""
    out: set[str] = set()
    for k, v in obj.items():
        if k == "roster":
            out.add(v["path"] if isinstance(v, dict) else v)
        elif k != "members" and isinstance(v, dict):
            out |= table_rosters(v)
    return out


def final_tables(rev: str) -> dict[str, dict]:
    """{path: table} of every table login_f's modes name (its TABLES_<KEY>="<path>:<sha256> ..." lines) at rev."""
    text = show(rev, LOGINS["final"])
    specs = {s for v in re.findall(r'^TABLES_[A-Z]+="([^"]*)"$', text, re.M) for s in v.split()}
    return {p: json.loads(show(rev, p)) for p in sorted(s.rsplit(":", 1)[0] for s in specs)}


def final_modes(rev: str) -> dict[str, list[str]]:
    """{mode: [table path, ...]} as login_f's mode block sets TABLES=$TABLES_<KEY> at rev."""
    text = show(rev, LOGINS["final"])
    keys = dict(re.findall(r"^  ([a-z-]+)\) J=\S+; PW=\S+; ROSTER=\S+\n +TABLES=\$TABLES_([A-Z]+);", text, re.M))
    vals = dict(re.findall(r'^TABLES_([A-Z]+)="([^"]*)"$', text, re.M))
    if not keys or set(keys.values()) - set(vals):
        raise RuntimeError(f"{LOGINS['final']}: the mode block and the TABLES_ lines do not match")
    return {m: [s.rsplit(":", 1)[0] for s in vals[k].split()] for m, k in keys.items()}


def final_producers(tabs: list[dict]) -> set[str]:
    """The producer commits login_f deploys for these tables (its PRODUCERS step): every attempt's not deferred, and
    each table entry's."""
    c = {a["producer_commit"] for t in tabs for a in t["attempts"] if not a.get("deferred")}
    return c | {t["table"]["producer_commit"] for t in tabs if t.get("table")}


def required(rev: str, which: str) -> dict[str, str]:
    """{path: why} that the deploy `which` (verify | wrapper | final-wrapper) must hold at rev."""
    req: dict[str, str] = {}

    def need(paths, why):
        paths = {p.replace("{W}/", "").replace("{PROD}/", "") for p in paths}
        for p in sorted(types(rev, paths)):
            req.setdefault(p, why)
    login = LOGIN_OF[which]
    bound = bound_files(rev, login)
    need(bound, "bound")
    for b in bound:
        if b.endswith((".py", ".sh")):         # code only: a data file (a roster, a table) lists paths it pins, not reads
            need(literals(rev, show(rev, b)), f"literal in {b}")
    need(literals(rev, show(rev, LOGINS[login])), "literal in the login")
    if which in ("verify", "wrapper"):         # a path split over adjacent literals, as final-wrapper below; less the
        for b in bound:                        # reads from git objects (GIT_OBJECT_READS, each pinned to its code)
            if b.endswith(".py"):
                need(joined_literals(rev, show(rev, b)) - git_object_reads(rev, b), f"joined literal in {b}")
    if which == "verify":
        need(guard_constants(rev), "guard constant")
        for cls, t in tables(rev).items():     # named by the class's own records at run time, not by any code
            need(table_rosters(t), f"roster of table {cls}")
    elif which == "final-wrapper":
        for b in bound:
            if b.endswith(".py"):
                need(joined_literals(rev, show(rev, b)), f"joined literal in {b}")
        for path, t in final_tables(rev).items():
            acc = set()
            walk({k: v for k, v in t.items() if k != "attempts"}, acc)
            for a in t["attempts"]:
                walk({k: v for k, v in a.items() if k not in ("reads", "code_sha256")}, acc)
            # a {PROD}/ path is read in the producer checkout (producer_required), not in W
            prod = {m for x in acc for m in re.findall(r"\{PROD\}/([A-Za-z0-9_./-]+)", x)}
            wpaths = {m for x in acc for m in re.findall(r"\{W\}/([A-Za-z0-9_./-]+)", x)}
            need({x for x in acc if not x.startswith("{PROD}/")} - (prod - wpaths), f"table {path}")
            man = (t.get("input_manifest") or {}).get("path")
            if man:                     # read, not only pinned: C-INPUT opens every entry's receipt in W
                macc = set()
                walk(json.loads(show(rev, man)), macc)
                need(macc, f"input manifest {man}")
    else:
        for cls, t in tables(rev).items():
            acc: set[str] = set()
            walk({k: v for k, v in t.items() if k != "members"}, acc)
            for m in t["members"]:
                walk({k: v for k, v in m.items() if k not in ("reads", "code_sha256")}, acc)
            need(acc, f"table {cls}")
            man = (t.get("input_manifest") or {}).get("path")
            if man:                     # read, not only pinned: C-INPUT opens every entry's receipt in W
                macc: set[str] = set()
                walk(json.loads(show(rev, man)), macc)
                need(macc, f"input manifest {man}")
    return req


def producer_required(rev: str, login: str = "arrays-a") -> dict[str, dict[str, str]]:
    """{producer_commit: {path: why}}: the code files every table's members hash, and the walked producer dirs; for
    login_f also every {PROD}/ path a cmd names (read in the producer checkout: C-INPUT, e.g. --hypothesis)."""
    out: dict[str, dict[str, str]] = {}
    if login == "final":
        for path, t in final_tables(rev).items():
            for c in sorted(final_producers([t])):
                r = out.setdefault(c, {})
                for a in t["attempts"]:
                    if a["producer_commit"] != c:
                        continue
                    for p in (a.get("code_sha256") or {}):
                        r.setdefault(p, f"code_sha256 of {path}")
                    acc = set()
                    walk(a["cmd"], acc)
                    for p in sorted(types(c, {x[len("{PROD}/"):] for x in acc if x.startswith("{PROD}/")})):
                        r.setdefault(p, f"a {{PROD}}/ path in {a['attempt']}'s cmd ({path})")
                for d, ty in types(c, PRODUCER_WALKED).items():
                    if ty == "tree":
                        r.setdefault(d, "walked whole by producer_first")
        return out
    for cls, t in tables(rev).items():
        c = t["producer_commit"]
        r = out.setdefault(c, {})
        for m in t["members"]:
            for p in (m.get("code_sha256") or {}):
                r.setdefault(p, f"code_sha256 of {cls}")
        for d, ty in types(c, PRODUCER_WALKED).items():
            if ty == "tree":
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

    def __init__(self, rev: str, cone_name: str, src: Path = REPO, extra: tuple = ()):
        self.tmp = Path(tempfile.mkdtemp(prefix="sparse-deploy-"))
        self.dd = self.tmp / "deploy"
        self.w = self.dd / "wrapper"
        git("clone", "--quiet", "--no-checkout", "--shared", str(src), str(self.w))
        self.set_cone(self.w, cone(rev, cone_name) + list(extra))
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
    """find ROOT -xdev | wc -l, run as the login runs it: no name enters this process."""
    r = subprocess.run(["bash", "-c", 'set -o pipefail; find "$1" -xdev | wc -l', "count", str(root)],
                       capture_output=True, text=True, check=True)
    return int(r.stdout)


def index_counts(where: Path) -> tuple[int, int, int]:
    """(entries, entries with --sparse, skip-worktree entries) of a checkout's index, each counted in a pipe
    (git ls-files -z | tr -cd '\\0' | wc -c): no name enters this process."""
    def n(args: str) -> int:
        r = subprocess.run(["bash", "-c", f'set -o pipefail; git -C "$1" ls-files {args} | tr -cd "\\\\0" | wc -c',
                            "count", str(where)], capture_output=True, text=True, check=True,
                           env={**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, **GIT_ENV})
        return int(r.stdout)
    r = subprocess.run(["bash", "-c", 'set -o pipefail; git -C "$1" ls-files -t | grep -c "^S " || true', "count",
                        str(where)], capture_output=True, text=True, check=True,
                       env={**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, **GIT_ENV})
    return n("-z"), n("--sparse -z"), int(r.stdout.strip() or 0)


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
    lines += measure_final(rev)
    return lines


def measure_final(rev: str) -> list[str]:
    """One line per login_f mode: the wrapper plus that mode's producer worktrees, each with the producer cone."""
    lines = []
    tabs = final_tables(rev)
    for mode, paths in final_modes(rev).items():
        d = Deploy(rev, "final-wrapper")
        try:
            prods = sorted(final_producers([tabs[p] for p in paths]))
            sizes = [count(d.add_producer(c, cone(rev, "final-producer"))) for c in prods]
            lines.append(f"final mode={mode} deploy={count(d.dd)} wrapper={count(d.w)} "
                         f"producers={','.join(f'{c[:8]}:{n}' for c, n in zip(prods, sizes))} cap={CAPS['final']}")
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
