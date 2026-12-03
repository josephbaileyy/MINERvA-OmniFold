"""read_list.py -- every absolute path a COVFIX PG driver's code names, for its committed read list (round 16).

After the FLUXU incident (RULINGS-A2.md, round 16) each driver has a read list: record/REPLAY-READS.tsv for
pg_replay.sh, record/PG-READS.tsv for pg_generate.sh. This scans the driver and everything it reaches:
  - in shell, the files named through $HERE/, $G/ (the genie directory), $D/ (the repository) and $REC/ (this
    directory), and the local python modules a heredoc imports;
  - in python, the local modules imported (3d-unfolding/genie/<name>.py);
  - the JSON files named (pg_pins.json and the record files), read as text.
The read lists are in the closure (the drivers read them) but are not scanned: they are what is checked, so their
own rows would otherwise reach themselves and no row could be stale.
In each file it finds every absolute path under a filesystem root (ROOTS). Shell variables assigned in the same file
are substituted, and in python so are module-level string constants and f-strings built from them. A path cut short
by a value known only at run time stands as its known prefix. The runtime trace (pg_verify.py reads-check) holds
what a static scan cannot see.

check(rows, found) gives the literals that no row covers, and the rows that no literal reaches. A row whose "by"
starts with "trace" is held by the runtime trace instead of this scan.

Run: python3 -I -B read_list.py DRIVER   (from this directory; DRIVER is pg_replay.sh or pg_generate.sh). It prints each
literal with every file:line that names it.
"""
import ast
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
GENIE = "3d-unfolding/genie"
REC = "docs/orchestration/state/2d-closeout/covfix-20261122/pg/record"
ROOTS = ("pscratch", "global", "cvmfs", "opt", "home", "usr", "lib", "lib64", "bin", "sbin", "etc", "proc", "sys",
         "dev", "tmp", "var", "run", "scratch", "srv", "mnt")
UNKNOWN = "\0"                       # a value known only at run time: it ends a path and no path starts after it
TOKEN = re.compile(r"(?:^|(?<=[\s\"'`=(\[{:,;|<>-]))/[A-Za-z0-9_.+@%-][A-Za-z0-9_.+@%/-]*")   # "-": ${X:-/p}
SH_REF = re.compile(r"\$\{?(HERE|G|D|REC)\}?/([A-Za-z0-9_./+-]+)")
SH_ASSIGN = re.compile(r"^\s*(?:export\s+|local\s+|readonly\s+)?([A-Za-z_][A-Za-z0-9_]*)=(\"[^\"]*\"|'[^']*'|[^\s;#'\"]*)")
SH_VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)")
PY_IMPORT = re.compile(r"(?m)^\s*(?:import|from)\s+([A-Za-z_][A-Za-z0-9_]*)")


def _base(prefix):
    return {"HERE": GENIE, "G": GENIE, "D": "", "REC": REC}[prefix]


def _tokens(text):
    out = []
    for m in TOKEN.finditer(text):
        t = m.group(0).rstrip(".")
        parts = t.split("/")
        if len(parts) > 1 and parts[1] in ROOTS:
            out.append(os.path.normpath(t))
    return out


def _sh_vars(text):
    """{name: value} of a shell file's simple assignments, each substituted from the others to a fixed point; a value
    with a command substitution, or naming a variable assigned nowhere here, is known only at run time."""
    raw, simple = {}, {}
    for ln in text.splitlines():
        m = SH_ASSIGN.match(ln)
        if m:
            simple[m.group(1)] = simple.get(m.group(1), 0) + 1
            v = m.group(2)
            if v[:1] in "\"'":
                v = v[1:-1]
            if "$(" in v or "`" in v:
                v = UNKNOWN
            if m.group(1) in raw and raw[m.group(1)] != v:
                raw[m.group(1)] = UNKNOWN              # assigned twice, differently: not one value
            else:
                raw[m.group(1)] = v
    for k in raw:                                      # also set elsewhere (a case arm, a loop, read): run time only
        n = len(re.findall(rf"(?<![\w$.-]){k}=(?!=)", text))
        if n > simple[k] or re.search(rf"\bfor {k} in\b|\bread\b[^\n]*\b{k}\b", text):
            raw[k] = UNKNOWN
    for _ in range(10):
        new = {k: _sh_sub(v, raw) for k, v in raw.items()}
        if new == raw:
            break
        raw = new
    return raw


def _sh_sub(text, env):
    def f(m):
        name = m.group(1) or m.group(2)
        v = env.get(name)
        return UNKNOWN if v is None or UNKNOWN in v else v
    return SH_VAR.sub(f, text)


def _py_consts(tree):
    env = {}
    for _ in range(10):
        changed = False
        for n in tree.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                v = _py_eval(n.value, env)
                if isinstance(v, str) and env.get(n.targets[0].id) != v:
                    env[n.targets[0].id] = v
                    changed = True
        if not changed:
            break
    return env


def _py_eval(node, env):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return env.get(node.id, UNKNOWN)
    if isinstance(node, ast.JoinedStr):
        return "".join(_py_eval(v.value, env) if isinstance(v, ast.FormattedValue) else _py_eval(v, env)
                       for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = _py_eval(node.left, env), _py_eval(node.right, env)
        return a + b if isinstance(a, str) and isinstance(b, str) else UNKNOWN
    return UNKNOWN


def _py_literals(text):
    """[(line, path)]: every string constant and f-string of a python file, module constants substituted."""
    tree = ast.parse(text)
    env = _py_consts(tree)
    out = []
    inner = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.JoinedStr):
            inner.update(id(v) for v in n.values)
    for n in ast.walk(tree):
        if isinstance(n, ast.JoinedStr) or (isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in inner):
            s = _py_eval(n, env)
            out += [(n.lineno, t) for t in _tokens(s)]
        elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
            s = _py_eval(n, env)
            if isinstance(s, str):
                out += [(n.lineno, t) for t in _tokens(s)]
    return out


RUNNER = "docs/orchestration/state/2d-closeout/covfix-20261122/pg/install/pg-replay-g2111a.py"
STARTS = {"pg_replay.sh": [RUNNER, f"{GENIE}/pg_replay.sh"], "pg_generate.sh": [f"{GENIE}/pg_generate.sh"]}


def closure(driver, repo=REPO):
    """[repo-relative path] of the driver and every file it reaches, in the order found. The replay starts at its
    runner (pg-replay-g2111a.py, which runs pg_replay.sh on the login node) as well."""
    seen, todo = [], list(STARTS[driver])
    while todo:
        rel = todo.pop(0)
        if rel in seen or not (repo / rel).is_file():
            continue
        seen.append(rel)
        text = (repo / rel).read_text()
        refs = []
        if rel.endswith((".sh", ".py")):            # a local module: beside the importing file, or in the genie dir
            here = os.path.dirname(rel)            # a subdirectory the file puts on sys.path is named in it as a string
            subs = [f"{here}/{q}" for q in re.findall(r"[\"']([A-Za-z0-9_.-]+)[\"']", text) if (repo / here / q).is_dir()]
            for m in PY_IMPORT.finditer(text):
                for d in dict.fromkeys([here] + subs + [GENIE]):
                    if (repo / d / f"{m.group(1)}.py").is_file():
                        refs.append(os.path.normpath(f"{d}/{m.group(1)}.py"))
                        break
        if rel.endswith(".sh"):
            for m in SH_REF.finditer(text):
                b = _base(m.group(1))
                refs.append(os.path.normpath(f"{b}/{m.group(2)}" if b else m.group(2)))
        todo += [r for r in refs if r not in seen]
    return seen


def literals(driver, repo=REPO):
    """{path: [file:line]}: every absolute path the closure names."""
    found = {}
    for rel in closure(driver, repo):
        if rel.endswith("-READS.tsv"):              # a read list: what is checked, not code that reads
            continue
        text = (repo / rel).read_text()
        if rel.endswith(".py"):
            hits = _py_literals(text)
        else:
            env = _sh_vars(text) if rel.endswith(".sh") else {}
            hits = [(i, t) for i, ln in enumerate(text.splitlines(), 1) for t in _tokens(_sh_sub(ln, env) if env else ln)]
        for line, t in hits:
            found.setdefault(t, []).append(f"{rel}:{line}")
    return found


def load_rows(text):
    """[(path, scope, mode, by)] of a read list (its format: pg_verify.py load_reads)."""
    out = []
    lines = [ln for ln in text.splitlines() if ln and not ln.startswith("#")]
    for ln in lines[1:]:
        f = ln.split("\t")
        out.append((f[0], f[1], f[2], f[3]))
    return out


def _under(p, root):
    return p == root or p.startswith(root.rstrip("/") + "/")


def check(rows, found):
    """(uncovered, unreached): the literals no row covers (the path itself, or under a "tree" row), and the rows that
    no literal equals or lies under, except rows held by the runtime trace."""
    uncovered = sorted(p for p in found if not any(p == r[0] or (r[1] == "tree" and _under(p, r[0])) for r in rows))
    unreached = sorted(r[0] for r in rows if not r[3].startswith("trace") and not any(_under(p, r[0]) for p in found))
    return uncovered, unreached


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0] not in ("pg_replay.sh", "pg_generate.sh"):
        print("usage: read_list.py pg_replay.sh|pg_generate.sh", file=sys.stderr)
        return 2
    print("# closure: " + " ".join(closure(argv[0])))
    for p, where in sorted(literals(argv[0]).items()):
        print(f"{p}\t{' '.join(sorted(set(where)))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
