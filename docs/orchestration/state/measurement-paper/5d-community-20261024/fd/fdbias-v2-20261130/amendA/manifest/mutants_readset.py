"""Mutants for readset.py: each mutates a copy outside the repository, runs test_readset.py on it (READSET_MODULE), and is
KILLED only if its named target test (Class.method) fails. One mutant per denylist family (its prefix deleted), plus the
allowlist, outside-repo and manifest checks. Exact-count anchors; exit 0 only if every mutant is killed."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = (HERE / "readset.py").read_text()
start = src.index("DENY_PREFIXES = (\n") + len("DENY_PREFIXES = (\n")
prefix_lines = src[start:src.index(")\n", start)].splitlines(keepends=True)
MUTANTS = [(f"deny-drop-{i}:{ln.strip().strip(',').strip(chr(34)).rstrip('/').rsplit('/', 1)[-1]}",
            "Deny.test_each_family_is_refused", ln, "") for i, ln in enumerate(prefix_lines)]
MUTANTS += [
    ("outside-check-gone", "Outside.test_outside_paths_are_refused_unread",
     'if not rel or rel.startswith(("/", "~", "..")) or ".." in PurePosixPath(rel).parts or "\\\\" in rel:',
     'if not rel:'),
    ("outside-allows-tilde", "Outside.test_outside_paths_are_refused_unread", 'rel.startswith(("/", "~", ".."))',
     'rel.startswith(("/", ".."))'),
    ("allowlist-gone", "Allow.test_unlisted_path_is_refused", "        if rel not in self.allow:\n", "        if False:\n"),
    ("allowlist-ctor-unchecked", "Allow.test_allowlist_naming_a_denied_path_is_refused", "        if bad:\n",
     "        if False:\n"),
    ("pin-unchecked", "Allow.test_pin_mismatch_is_refused", "        if got != pin:\n", "        if False:\n"),
    ("read-unlogged", "Allow.test_reads_come_from_the_fixed_commit_and_are_logged", "        self.log.append(rel)\n", ""),
    ("manifest-allows-all", "Manifest.test_load_extends_the_allowlist_by_exactly_the_ratio_paths",
     '        object.__setattr__(self, "_allow", self._allow | {r for r, _ in m.values() if r})\n',
     '        object.__setattr__(self, "_allow", self._allow | {r for r, _ in m.values() if r} | {"AGENTS.md"})\n'),
    ("manifest-dup-ok", "Manifest.test_malformed_rows_are_refused", "if len(f) != 3 or f[0] in out:", "if len(f) != 3:"),
    ("manifest-denied-ok", "Manifest.test_malformed_rows_are_refused", "if rel != \"-\" and (denied(rel) or len(pin) != 64):",
     "if rel != \"-\" and len(pin) != 64:"),
    ("canonical-gone", "Canonical.test_noncanonical_spellings_are_refused",
     '    if str(PurePosixPath(rel)) != rel or "/./" in f"/{rel}/" or "//" in rel:\n', '    if False:\n'),
    ("git-before-check", "NoGitBeforeRefusal.test_refusals_never_call_git",
     "    def read(self, rel: str) -> bytes:\n",
     "    def read(self, rel: str) -> bytes:\n        subprocess.run([\"git\", \"-C\", str(self.repo), \"rev-parse\", \"HEAD\"], capture_output=True)\n"),
    ("head-not-commit", "FixedCommit.test_reads_use_the_given_commit", 'f"{self.commit}:{rel}"', 'f"HEAD:{rel}"'),
    ("backslash-ok", "Outside.test_outside_paths_are_refused_unread", ' or "\\\\" in rel:', ':'),
    ("lone-dot-ok", "Canonical.test_noncanonical_spellings_are_refused", ' or "/./" in f"/{rel}/"', ''),
    ("commit-unchecked", "GitHygiene.test_commit_must_be_a_full_object_id",
     "        if not isinstance(commit, str) or not _HEX40.fullmatch(commit):\n", "        if False:\n"),
    ("git-env-inherited", "GitHygiene.test_inherited_git_variables_are_ignored",
     '    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}\n', "    env = dict(os.environ)\n"),
    ("replace-objects-honoured", "GitHygiene.test_replacement_objects_are_ignored", '["git", "--no-replace-objects", "-C"',
     '["git", "-C"'),
    ("pinned-reads-twice", "Allow.test_read_pinned_returns_the_buffer_it_hashed",
     "            raise Refusal(f\"{rel}: sha256 {got} is not the pin {pin}\")\n        return data\n",
     "            raise Refusal(f\"{rel}: sha256 {got} is not the pin {pin}\")\n        return self.read(rel)\n"),
    ("commit-type-unchecked", "CommitIdentity.test_tree_object_refused",
     '        if kind.returncode != 0 or kind.stdout.strip() != "commit":\n', "        if kind.returncode != 0:\n"),
    ("commit-writable", "CommitIdentity.test_commit_and_allow_are_read_only",
     '        raise AttributeError("a ReadSet\'s repository, commit and allowlist are read-only")\n', "        object.__setattr__(self, *a)\n"),
    ("clean-unscoped", "Clean.test_clean_is_limited_to_its_pathspecs",
     '    out = git(repo, "status", "--porcelain", "--untracked-files=no", "--", *pathspecs, text=True)\n',
     '    out = git(repo, "status", "--porcelain", "--untracked-files=no", text=True)\n'),
    ("clean-pathspec-unchecked", "Clean.test_clean_refuses_a_pathspec_holding_denylisted_paths",
     '        if any(p.startswith(ps + "/") for p in DENY_PREFIXES):\n', "        if False:\n"),
    ("clean-glob-ok", "Clean.test_clean_refuses_glob_and_magic_pathspecs",
     '        if any(c in ps for c in "*?[") or ps.startswith(":"):\n', "        if False:\n"),
    ("clean-iterator-consumed", "Clean.test_clean_checks_what_git_receives",
     '    pathspecs = tuple(pathspecs)\n    why = clean_pathspecs_ok(pathspecs)\n', '    why = clean_pathspecs_ok(pathspecs)\n'),
    ("clean-empty-ok", "Clean.test_clean_refuses_denied_or_empty_pathspecs",
     '    if not pathspecs:\n        return "C-CLEAN needs at least one pathspec"\n', ''),
    ("head-failure-ok", "GitFailures.test_head_clean_tracked_refuse_on_git_failure",
     "    if out.returncode != 0 or not _HEX40.fullmatch(sha):\n", "    if False:\n"),
    ("clean-failure-ok", "GitFailures.test_head_clean_tracked_refuse_on_git_failure",
     '    if out.returncode != 0:\n        raise Refusal("git status failed")\n', ''),
    ("tracked-failure-ok", "GitFailures.test_head_clean_tracked_refuse_on_git_failure",
     '    if out.returncode != 0:\n        raise Refusal("git ls-files failed")\n', ''),
    ("missing-in-commit-ok", "GitFailures.test_missing_in_commit_refused",
     '        if out.returncode != 0:\n            raise Refusal(f"{rel!r} is not in commit {self.commit}")\n', ''),
    ("manifest-header-ok", "Manifest.test_malformed_rows_are_refused", 'if not lines or lines[0] != "truth\\tpath\\tsha256":',
     'if not lines:'),
    ("manifest-nominal-ok", "Manifest.test_malformed_rows_are_refused",
     'if (rel == "-") != (pin == "-") or (rel == "-") != (name == "nominal"):', 'if (rel == "-") != (pin == "-"):'),
    ("manifest-short-pin-ok", "Manifest.test_malformed_rows_are_refused", "if rel != \"-\" and (denied(rel) or len(pin) != 64):",
     "if rel != \"-\" and denied(rel):"),
]
surv = err = 0
with tempfile.TemporaryDirectory() as td:
    for name, target, old, new in MUTANTS:
        if src.count(old) != 1:
            print(f"MUTANT {name}: ERROR (anchor count {src.count(old)})"); err += 1; continue
        m = Path(td) / "readset.py"; m.write_text(src.replace(old, new))
        r = subprocess.run([sys.executable, "-I", str(HERE / "test_readset.py")], capture_output=True, text=True,
                           env={**os.environ, "READSET_MODULE": str(m)})
        # only an assertion FAILURE of the target counts; an ERROR (an exception) is never credited as a kill
        failed = [f"{c}.{t}" for t, c in re.findall(r"^FAIL: (\w+) \(__main__\.(\w+)\.", r.stderr, re.M)]
        if target in failed:
            print(f"MUTANT {name}: KILLED by {target} ({len(failed) - 1} other failing tests)")
        else:
            print(f"MUTANT {name}: SURVIVED (target {target}; failing: {sorted(set(failed))})"); surv += 1
print(f"MUTANTS {len(MUTANTS)}; not killed by their target: {surv}; anchor errors: {err}")
sys.exit(1 if surv or err else 0)
