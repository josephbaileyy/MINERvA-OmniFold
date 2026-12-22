#!/usr/bin/env python3
"""Mutants of login_verify.sh's one-config step and self-check: test_login_sparse_config.py must FAIL on each.

    python3 -B tests/mutants_login_sparse_config.py --out RECEIPT.txt [--jobs 6]

Each mutant is a copy of the login in a temp directory, given to the test through LOGIN_UNDER_TEST; the tree is never
written. The unmutated login must pass first. A time limit, or a run with no failed assertion, is NO RESULT, not a kill.
"""
import argparse
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOGIN = HERE.parent / "login_verify.sh"
KEYS = "for k in core.sparseCheckout core.sparseCheckoutCone index.sparse; do\n"
UNSET = 'git config --file "$CF" --unset extensions.worktreeConfig || stop "could not unset extensions.worktreeConfig"\n'
RM = 'rm -- "$CW" || stop "could not remove $CW"\n'
NW = 'nw=$(grep -ci worktree "$CF"); [ "$nw" = 0 ] || stop'
NAMES = "for k in config.worktree commondir; do\n"
LEFT = '[ ! -e "$W/.git/$k" ] && [ ! -L "$W/.git/$k" ] || stop'
M = [
    ("the file's contents are not logged", 'echo "config.worktree=[$(', 'true "config.worktree=[$('),
    ("sparseCheckout is not moved", KEYS, KEYS.replace("core.sparseCheckout ", "")),
    ("sparseCheckoutCone is not moved", KEYS, KEYS.replace("core.sparseCheckoutCone ", "")),
    ("index.sparse is not moved", KEYS, KEYS.replace(" index.sparse", "")),
    ("a missing setting is ignored", '|| stop "the sparse checkout set no $k"', "|| continue"),
    ("a setting is written to the wrong file", 'git config --file "$CF" "$k" "$cv"', 'git config --file "$CW" "$k" "$cv"'),
    ("a failed write is ignored", '|| stop "could not write $k to the clone\'s config"', "|| true"),
    ("worktreeConfig stays on", UNSET, ""),
    ("a failed unset is ignored", UNSET, UNSET.split(" || ")[0] + "\n"),
    ("config.worktree stays", RM, ""),
    ("a failed rm is ignored", RM, RM.split(" || ")[0] + "\n"),
    ("the config is not checked", NW, 'nw=$(grep -ci worktree "$CF"); true || stop'),
    ("the config check is case-sensitive", NW, NW.replace("-ci", "-c")),
    ("an unreadable config passes", NW, NW.replace('[ "$nw" = 0 ]', '[ "${nw:-0}" = 0 ]')),
    ("config.worktree is not checked", NAMES, NAMES.replace("config.worktree ", "")),
    ("commondir is not checked", NAMES, NAMES.replace(" commondir", "")),
    ("a plain file left in .git passes", LEFT, '[ ! -L "$W/.git/$k" ] || stop'),
    ("a dangling link left in .git passes", LEFT, '[ ! -e "$W/.git/$k" ] || stop'),
]


def run(login):
    try:
        r = subprocess.run([sys.executable, "-B", str(HERE / "test_login_sparse_config.py")], capture_output=True,
                           text=True, timeout=300, env={**os.environ, "LOGIN_UNDER_TEST": str(login)})
    except subprocess.TimeoutExpired:
        return None, "time limit"
    if not re.search(r"^Ran \d+ tests", r.stderr, re.M):
        return None, r.stderr[-300:]
    return r.returncode, sorted(set(re.findall(r"^FAIL: (\w+)", r.stderr, re.M)))


def main():
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    text = LOGIN.read_text()
    bad = [n for n, old, new in M if text.count(old) != 1 or old == new]
    if bad or len({n for n, *_ in M}) != len(M):
        print(f"STOP: anchors {bad}")
        return 2
    with tempfile.TemporaryDirectory(prefix="login-sparse-mut-") as tmp, a.out.open("x") as out:
        def say(s):
            print(s, flush=True)
            out.write(s + "\n")
        say(f"login_verify.sh {hashlib.sha256(text.encode()).hexdigest()}")
        base = run(LOGIN)
        say(f"BASELINE {'PASS' if base == (0, []) else 'FAIL ' + str(base)}")
        if base != (0, []):
            return 2

        def one(i):
            p = Path(tmp) / f"m{i}.sh"
            p.write_text(text.replace(M[i][1], M[i][2]))
            return run(p)
        killed = 0
        with ThreadPoolExecutor(a.jobs) as ex:
            for (name, *_), (rc, info) in zip(M, ex.map(one, range(len(M)))):
                state = "NO RESULT" if rc is None or (rc and not info) else "KILLED" if rc else "SURVIVED"
                killed += state == "KILLED"
                say(f"{state} {name}: {info if isinstance(info, str) else ' '.join(info)}")
        say(f"{killed}/{len(M)} killed")
        return 0 if killed == len(M) else 1


if __name__ == "__main__":
    sys.exit(main())
