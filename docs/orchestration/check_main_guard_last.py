#!/usr/bin/env python3
"""Repo-wide: a test module's top-level `if __name__ == "__main__":` block comes after every class (KNOWN_ISSUES 124).

`unittest.main()` runs when the module executes, so a TestCase class defined after the guard is never collected
when the file is run directly (`python3 <file>`), and the run still prints OK. pytest and `python3 -m unittest`
collect it, so the two denominators silently differ. CI and most mutant runners run test files directly.

THE RULE. In every tracked .py file that mentions `unittest` and has a top-level `__main__` guard, no top-level
class may follow that guard.

THE EXEMPTIONS are declared with the sha256 of the file they exempt. When the file changes, its exemption stops
matching and this check fails, so the exemption must be re-justified or dropped. An exempt file that no longer
breaks the rule also fails (a stale exemption), so the list can only shrink by deleting rows.

    check_main_guard_last.py               # exit 0 OK; 1 a file breaks the rule or an exemption is wrong
    check_main_guard_last.py --self-test   # planted cases in a throwaway tree
"""
import ast
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# path -> (sha256 of the exempt bytes, why)
EXEMPT = {
    "nd-unfolding/tests/test_pet_nominal_gate4_validator.py": (
        "5aaabf3b66811b0ce56b7a021920ae6b640801bb898b34d2d83d2ae015b41f70",
        "hash-pinned at 5 digest sites; the declared exemption of "
        "test_cstat_data_only_predicates.py::MainGuardPosition"),
    "nd-unfolding/tests/test_covfix_pg.py": (
        "223a2ee41d8a84f031dc01c48086562500f0bf9a0ebfe6c036bd3076ff86ff05",
        "COVFIX/PG file: KNOWN_ISSUES 124 leaves it to a separate item owned by the director"),
    "nd-unfolding/tests/test_pg_verify.py": (
        "0a4267c045fa081e67293941b493b0fa45b68e51d5a8858e60321be77c969411",
        "COVFIX/PG file: KNOWN_ISSUES 124 leaves it to a separate item owned by the director"),
}


def is_guard(node):
    return isinstance(node, ast.If) and ast.unparse(node.test).replace("'", '"') == '__name__ == "__main__"'


def classes_after_guard(text):
    """The names of the top-level classes after the first top-level __main__ guard ([] if none, or no guard)."""
    if "__main__" not in text or "unittest" not in text:
        return []
    try:
        body = ast.parse(text).body
    except SyntaxError:
        return []
    for i, node in enumerate(body):
        if is_guard(node):
            return [n.name for n in body[i + 1:] if isinstance(n, ast.ClassDef)]
    return []


def tracked_py(root):
    out = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--", "*.py"],
                         capture_output=True, check=True).stdout
    return [p for p in out.decode().split("\0") if p]


def check(root, exempt):
    problems = []
    seen = set()
    for rel in tracked_py(root):
        path = Path(root) / rel
        if not path.is_file() or path.is_symlink():
            continue
        data = path.read_bytes()
        after = classes_after_guard(data.decode("utf-8", errors="replace"))
        if rel in exempt:
            seen.add(rel)
            want, _why = exempt[rel]
            got = hashlib.sha256(data).hexdigest()
            if got != want:
                problems.append(f"{rel}: exempt at sha256 {want[:16]}..., but the file is now {got[:16]}...; "
                                f"re-justify or drop the exemption")
            elif not after:
                problems.append(f"{rel}: exempt, but it no longer breaks the rule; drop the exemption")
            continue
        if after:
            problems.append(f"{rel}: {len(after)} class(es) after the __main__ guard ({', '.join(after[:4])}"
                            f"{', ...' if len(after) > 4 else ''}); move the guard to the end of the file")
    for rel in sorted(set(exempt) - seen):
        problems.append(f"{rel}: exempt, but not a tracked file; drop the exemption")
    return problems


def self_test():
    guard = 'if __name__ == "__main__":\n    unittest.main()\n'
    good = "import unittest\n\nclass A(unittest.TestCase):\n    def test_a(self): pass\n\n\n" + guard
    bad = "import unittest\n\n" + guard + "\n\nclass B(unittest.TestCase):\n    def test_b(self): pass\n"
    nested = "import unittest\n\ndef f():\n    if __name__ == '__main__':\n        pass\n\nclass C(unittest.TestCase): pass\n"
    no_unittest = guard.replace("unittest.main()", "main()") + "\nclass D: pass\n"
    cases = []
    with tempfile.TemporaryDirectory() as d:
        env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
        subprocess.run(["git", "init", "-q", d], check=True, env=env)
        files = {"good.py": good, "nested.py": nested, "plain.py": no_unittest, "x/bad.py": bad,
                 "exempt_ok.py": bad, "exempt_changed.py": bad, "exempt_stale.py": good}
        for rel, text in files.items():
            Path(d, rel).parent.mkdir(parents=True, exist_ok=True)
            Path(d, rel).write_text(text)
        subprocess.run(["git", "-C", d, "add", "-A"], check=True, env=env)
        sha = lambda t: hashlib.sha256(t.encode()).hexdigest()
        exempt = {"exempt_ok.py": (sha(bad), "t"), "exempt_changed.py": (sha(good), "t"),
                  "exempt_stale.py": (sha(good), "t"), "gone.py": ("0" * 64, "t")}
        problems = check(d, exempt)
        want = {"x/bad.py": "class(es) after", "exempt_changed.py": "re-justify",
                "exempt_stale.py": "no longer breaks", "gone.py": "not a tracked file"}
        for rel, needle in want.items():
            hit = any(p.startswith(rel + ":") and needle in p for p in problems)
            cases.append((hit, f"{rel} -> {needle}"))
        for rel in ("good.py", "nested.py", "plain.py", "exempt_ok.py"):
            cases.append((not any(p.startswith(rel + ":") for p in problems), f"{rel} -> no problem"))
        cases.append((len(problems) == len(want), f"exactly {len(want)} problems (got {len(problems)})"))
    for ok, what in cases:
        print("PASS" if ok else "FAIL", what)
    bad_n = sum(not ok for ok, _ in cases)
    print("MAIN-GUARD-LAST SELF-TEST:", "OK" if not bad_n else f"FAIL ({bad_n})")
    return 1 if bad_n else 0


def main(argv):
    if argv[1:] == ["--self-test"]:
        return self_test()
    if argv[1:]:
        print(__doc__)
        return 2
    problems = check(ROOT, EXEMPT)
    for p in problems:
        print(" ", p)
    print(f"MAIN-GUARD-LAST :: {'OK' if not problems else f'{len(problems)} problem(s)'} "
          f"({len(EXEMPT)} declared exemptions)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
