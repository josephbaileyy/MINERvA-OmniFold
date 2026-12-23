#!/usr/bin/env python3
"""The pre-commit MANIFEST gate (DIR-OK-MANIFEST-HOOK-DESIGN-1220) acts on the STAGED tree, in both directions.

The block between `# >>> MANIFEST gate` and `# <<< MANIFEST gate` in .githooks/pre-commit, together with the hook's
own `run() { ... }`, is extracted VERBATIM and executed in a scratch repository. That repository holds a stub
generate_manifest.py that honours the one interface the gate uses: `--check --at-sha REV` compares MANIFEST.tsv AT REV
with the paths AT REV, reading objects only (like the real `TreeSource(rev)`), and logs every call. Without
arguments, it regenerates MANIFEST.tsv from the index; `--check --committed-only` mimics the real mode (index path
set, working-tree bytes) so a mutant that swaps it in fails for the right reason. So the cases test the gate's logic (when it opens; that it
judges the index and not the working tree), not the real generator, which has its own --self-test.

Cases (infra-247's harness.sh, 2026-12-20, plus the two gate edges):
  0  nothing staged                                   -> gate closed, generator never called
  1  a new file staged, MANIFEST not regenerated      -> FAIL
  2  MANIFEST regenerated but NOT staged              -> FAIL   (`--check --committed-only` passes this: rc 0 + WARNING)
  3  MANIFEST regenerated and staged                  -> pass
  4  only a Modify staged                             -> gate closed
  5  only MANIFEST-overrides.tsv staged (a Modify)    -> gate opens
Run: python3 docs/orchestration/test_precommit_manifest_gate.py
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HOOK = Path(os.environ.get("MANIFEST_GATE_HOOK") or REPO / ".githooks" / "pre-commit")  # override: mutants only
BEGIN, END = "# >>> MANIFEST gate", "# <<< MANIFEST gate"

STUB = r'''#!/usr/bin/env python3
import os, subprocess, sys
def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout
with open(os.environ["STUB_LOG"], "a") as fh:
    fh.write(" ".join(sys.argv[1:]) + "\n")
MAN = "docs/orchestration/MANIFEST.tsv"
if sys.argv[1:3] == ["--check", "--at-sha"]:
    rev = sys.argv[3]
    try:
        git("rev-parse", "--verify", "--quiet", rev + "^{commit}")
    except subprocess.CalledProcessError:
        print("generate_manifest.py: not a commit: " + rev, file=sys.stderr); sys.exit(2)
    paths = sorted(p for p in git("ls-tree", "-r", "--name-only", rev).split("\n") if p and p != MAN)
    have = git("show", rev + ":" + MAN)
    ok = have == "".join(p + "\n" for p in paths)
    print("MANIFEST-CHECK :: " + ("OK exit=0" if ok else "OUT OF DATE exit=1"))
    sys.exit(0 if ok else 1)
if sys.argv[1:] == ["--check", "--committed-only"]:   # the real mode's shape: index path set, working-tree bytes
    paths = sorted(p for p in git("ls-files").split("\n") if p and p != MAN)
    ok = open(MAN).read() == "".join(p + "\n" for p in paths)
    print("MANIFEST-CHECK :: " + ("OK exit=0" if ok else "OUT OF DATE exit=1"))
    sys.exit(0 if ok else 1)
if sys.argv[1:] == []:
    paths = sorted(p for p in git("ls-files").split("\n") if p and p != MAN)
    open(MAN, "w").write("".join(p + "\n" for p in paths))
    sys.exit(0)
sys.exit("stub: unexpected arguments " + " ".join(sys.argv[1:]))
'''


def gate_block(hook_text: str) -> str:
    """The gate, verbatim, between its two marker lines. Exactly one of each, in order."""
    if hook_text.count(BEGIN) != 1 or hook_text.count(END) != 1:
        raise AssertionError(f"expected exactly one {BEGIN!r} and one {END!r} in .githooks/pre-commit")
    m = re.search(re.escape(BEGIN) + r".*?\n(.*?)^" + re.escape(END), hook_text, re.M | re.S)
    if not m:
        raise AssertionError("MANIFEST gate markers out of order")
    return m.group(1)


def hook_run_function(hook_text: str) -> str:
    m = re.search(r"^run\(\) \{\n.*?^\}\n", hook_text, re.M | re.S)
    if not m:
        raise AssertionError("no `run() { ... }` block in .githooks/pre-commit")
    return m.group(0)


def clean_env(log: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@t.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t.invalid",
               STUB_LOG=str(log))
    return env


class TheGateIsWired(unittest.TestCase):
    def test_the_block_is_in_the_hook_once_and_runs_the_index_exact_check(self):
        block = gate_block(HOOK.read_text(encoding="utf-8"))
        self.assertIn('git commit-tree "$(git write-tree)" -p HEAD', block)
        self.assertRegex(block, r'(?m)^\s+run "MANIFEST current \(staged tree\)" python3 '
                                r'docs/orchestration/generate_manifest\.py --check --at-sha ')
        self.assertIn("--diff-filter=ADR", block)
        code = "\n".join(ln for ln in block.split("\n") if not ln.lstrip().startswith("#"))
        self.assertNotIn("--committed-only", code)    # the check itself reads the index, never committed-only
        self.assertNotRegex(code, r"\|\s*grep")        # the hook's no-pipe-into-grep rule

    def test_a_commented_run_line_is_not_wiring(self):
        with self.assertRaises(AssertionError):
            gate_block("# >>> MANIFEST gate\n# run x\n")


class TheGateActsOnTheIndex(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="manifest-gate-")
        self.addCleanup(self.tmp.cleanup)
        t = Path(self.tmp.name)
        self.repo, self.log = t / "repo", t / "calls.log"
        orch = self.repo / "docs" / "orchestration"
        orch.mkdir(parents=True)
        (orch / "generate_manifest.py").write_text(STUB)
        (orch / "MANIFEST-overrides.tsv").write_text("path\tclass\n")
        (orch / "state").mkdir()
        (orch / "state" / "a.json").write_text("{}\n")
        hook_text = HOOK.read_text(encoding="utf-8")
        (t / "gate.sh").write_text("fail=0; ran=0; passed=0\n" + hook_run_function(hook_text)
                                   + gate_block(hook_text) + 'echo "fail=$fail ran=$ran"\n')
        self.gate = t / "gate.sh"
        self.env = clean_env(self.log)
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.py("docs/orchestration/generate_manifest.py")              # from the index, so the base is current
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.log.write_text("")

    def git(self, *args):
        return subprocess.run(["git", "-c", "maintenance.auto=false", "-c", "gc.auto=0", *args], cwd=self.repo,
                              env=self.env, check=True, capture_output=True, text=True).stdout

    def py(self, *args):
        subprocess.run(["python3", *args], cwd=self.repo, env=self.env, check=True, capture_output=True)

    def run_gate(self):
        r = subprocess.run(["bash", str(self.gate)], cwd=self.repo, env=self.env, capture_output=True, text=True)
        self.assertEqual(0, r.returncode, r.stderr)
        m = re.search(r"^fail=(\d) ran=(\d+)$", r.stdout, re.M)
        self.assertIsNotNone(m, r.stdout)
        calls = [c for c in self.log.read_text().split("\n") if c]
        return int(m.group(1)), int(m.group(2)), calls, r.stdout

    def stage_new_file(self):
        (self.repo / "docs" / "orchestration" / "state" / "b.json").write_text("{}\n")
        self.git("add", "docs/orchestration/state/b.json")

    def test_0_nothing_staged_the_gate_stays_closed(self):
        fail, ran, calls, out = self.run_gate()
        self.assertEqual((0, 0, []), (fail, ran, calls), out)

    def test_1_a_new_file_staged_without_MANIFEST_fails(self):
        self.stage_new_file()
        fail, ran, calls, out = self.run_gate()
        self.assertEqual((1, 1), (fail, ran), out)
        self.assertIn("PRE-COMMIT FAIL: MANIFEST current (staged tree)", out)
        self.assertRegex(calls[0], r"^--check --at-sha [0-9a-f]{40}$")

    def test_2_MANIFEST_regenerated_but_not_staged_fails(self):
        self.stage_new_file()
        self.py("docs/orchestration/generate_manifest.py")            # working tree is now right; index is not
        self.assertIn("docs/orchestration/MANIFEST.tsv", self.git("diff", "--name-only"))
        fail, ran, calls, out = self.run_gate()
        self.assertEqual((1, 1), (fail, ran), out)

    def test_3_MANIFEST_regenerated_and_staged_passes(self):
        self.stage_new_file()
        self.py("docs/orchestration/generate_manifest.py")
        self.git("add", "docs/orchestration/MANIFEST.tsv")
        fail, ran, calls, out = self.run_gate()
        self.assertEqual((0, 1), (fail, ran), out)

    def test_4_a_modify_only_commit_keeps_the_gate_closed(self):
        (self.repo / "docs" / "orchestration" / "state" / "a.json").write_text('{"x": 1}\n')
        self.git("add", "docs/orchestration/state/a.json")
        fail, ran, calls, out = self.run_gate()
        self.assertEqual((0, 0, []), (fail, ran, calls), out)

    def test_5_a_staged_overrides_change_opens_the_gate(self):
        (self.repo / "docs" / "orchestration" / "MANIFEST-overrides.tsv").write_text("path\tclass\nx\tLIVE\n")
        self.git("add", "docs/orchestration/MANIFEST-overrides.tsv")
        fail, ran, calls, out = self.run_gate()
        self.assertEqual((0, 1, 1), (fail, ran, len(calls)), out)

    def test_the_probe_commit_leaves_no_ref(self):
        self.stage_new_file()
        before = self.git("for-each-ref")
        self.run_gate()
        self.assertEqual(before, self.git("for-each-ref"))
        self.assertEqual("A  docs/orchestration/state/b.json", self.git("status", "--porcelain").strip())


if __name__ == "__main__":
    unittest.main()
