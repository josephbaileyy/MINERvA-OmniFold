#!/usr/bin/env python3
"""Mutants of the ensemble_data read-guard fix, run on a MIRROR worktree (never the live tree).
usage: mutants_guard.py <mirror worktree> <out.txt>
Each mutant is one or more exact text replacements in nd-unfolding/ensemble/ensemble_data.py, each anchor unique; the
full test_ensemble_data suite must FAIL (killed). The baseline (no mutant) must pass first."""
import subprocess, sys, hashlib
from pathlib import Path

MIRROR, OUT = Path(sys.argv[1]), Path(sys.argv[2])
F = MIRROR / "nd-unfolding/ensemble/ensemble_data.py"
# Portable copy (rewrite-helper, 2026-12-10): the interpreter is the one this file runs with.
# Laptop example (today's value): /Users/josephbailey/miniconda3/bin/python3 mutants_guard.py <mirror worktree> <out.txt>
PY = sys.executable
MUTANTS = [
    ("M1 every --input-root dropped from the roots (the [:0] slice drops the fixed path too)",
     [("    for root in (out_root, REPO, producer_repo, *input_roots):",
       "    for root in (out_root, REPO, producer_repo, *[Path('/pscratch/sd/j/josephrb/ensemble-stage-20261208')][:0]):")]),
    ("M2 a plain (non-O_NOATIME) read outside the roots accepted by the guard",
     [('getattr(os, "O_NOATIME", 0))', 'getattr(os, "O_NOATIME", 0) | os.O_CLOEXEC | os.O_RDONLY | 0x1000000)')]),
    ("M3a the guard's allowed roots widened to the whole protected trees",
     [("[str(real) for _, real in roots], getattr", "[str(real) for _, real in roots] + list(evw.ess.PROTECTED), getattr")]),
    ("M3b a root that is or contains a protected tree accepted",
     [("            if top.is_relative_to(real):", "            if False and top.is_relative_to(real):")]),
    ("M4 the cov2d check of the named CLI paths dropped",
     [("        check_paths([REPO, *([RECEIPT_REPO] if a.reference_free else []), *named], protected)", "        pass")]),
    ("M5a containment disabled for every require_within caller (CLI files, argv, JSON entries, derived records)",
     [("        if not within(path, roots):", "        if False:")]),
    ("M5b an --option=value's value not scanned (only separate tokens; the name keeps no '/')",
     [('        name, eq, value = token.partition("=") if token.startswith("--") else ("", "", token)',
       '        name, eq, value = (token.partition("=")[0], "", "") if token.startswith("--") else ("", "", token)')]),
    ("M6 symlink resolution ignored (lexical containment only)",
     [("    return inside(lexical) and any(real.is_relative_to(r) for _, r in roots)", "    return inside(lexical)")]),
    ("M7 the CLI's own files never checked (deleted)",
     [("    require_within(named, roots, protected)\n", "    pass\n")]),
    ("M8 the CLI's own files checked only AFTER the JSON files are read (moved, not deleted)",
     [("    require_within(named, roots, protected)\n    argv =", "    argv ="),
      ("    require_within(paths, roots, protected)\n",
       "    require_within(paths, roots, protected)\n    require_within(named, roots, protected)\n")]),
    ("M9 the raw roots resolved before they are validated",
     [("        named = cli_paths(a)\n",
       "        a.out_root, a.producer_repo = a.out_root.resolve(), a.producer_repo.resolve()\n        named = cli_paths(a)\n")]),
    ("M10 an empty relocation value or read-pins key accepted",
     [('    return [strict_path(value, f"{path}: a {field} entry") for value in values]',
       '    return [strict_path(value, f"{path}: a {field} entry") for value in values if value]')]),
    ("M11a the git directories never checked",
     [("                check_git_dirs(repo, roots, protected)", "                pass")]),
    ("M11b the git common directory unchecked",
     [('        common = vet(gitdir / plain_file(gitdir / "commondir").read_text().rstrip("\\n"), "git common directory")',
       '        common = Path(os.path.realpath(gitdir / plain_file(gitdir / "commondir").read_text().rstrip("\\n")))')]),
    ("M12 the member table's directory dropped from the roots",
     [("        derived = [] if a.make_table else [Path(os.path.abspath(a.table)).parent]", "        derived = []")]),
    ("M13 a root that contains a cov2d path accepted (cov2d MAJOR)",
     [("            if fenced.is_relative_to(lexical) or fenced.is_relative_to(real):", "            if False:")]),
    ("M14 the refuse-always fence hook not installed (cov2d item 1)",
     [("        install_fence(protected)\n", "")]),
    ("M15 an argv token naming a cov2d path accepted (cov2d item 2; diagnostic oracle: the list check still refuses)",
     [("        if fenced is not None:\n            raise Stop(f\"a producer argument names",
       "        if False:\n            raise Stop(f\"a producer argument names")]),
    ("M16 check_paths resolves before its lexical test",
     [("        if any(lexical.is_relative_to(root) for root in protected):\n"
       "            raise Stop(f\"read or write intersects a cov2d protected path: {path}\")\n"
       "        real = path.resolve()\n",
       "        real = path.resolve()\n"
       "        if any(lexical.is_relative_to(root) for root in protected):\n"
       "            raise Stop(f\"read or write intersects a cov2d protected path: {path}\")\n")]),
    ("M17 a '..' component accepted as written",
     [('    if not path.is_absolute() or ".." in path.parts or TAPE_PART in path.parts:',
       '    if not path.is_absolute() or TAPE_PART in path.parts:')]),
    ("M18 the validation's directory dropped from the roots",
     [("            derived.append(Path(os.path.abspath(a.validation)).parent)", "            pass")]),
    ("M19 the done chain's derived records opened unchecked (diagnostic oracle: the ESS hook still refuses the open)",
     [('    require_within([a.validation.parent / sums, a.validation.parent / "run.json"], roots, protected)',
       "    pass")]),
    ("M20 a producer file option's value without '/' not checked",
     [("        file_value = (eq and name in FILE_OPTIONS) or (not name and index and argv[index - 1] in FILE_OPTIONS)",
       "        file_value = False")]),
    ("M21 a ':'/','-joined list of paths accepted",
     [('            if "," in value or ":" in value:', "            if False:")]),
    ("M22 a listing of a cov2d directory accepted (cov2d note 1)",
     [('FENCE_EVENTS = {"open": "an open", "os.listdir": "a listing", "os.scandir": "a listing"}',
       'FENCE_EVENTS = {"open": "an open"}')]),
    ("M23 the cov2d paths compared only as spelled (cov2d note 3)",
     [("        protected = tuple(dict.fromkeys([*protected, *(path.resolve() for path in protected)]))\n", "")]),
    ("M24 git runs with the inherited environment (bounded_git a no-op)",
     [('    keys = [key for key in os.environ if key.startswith("GIT_")] + ["HOME", "XDG_CONFIG_HOME"]\n',
       '    yield\n    return\n')]),
    ("M25 a git file (gitfile, commondir, config) read before it is vetted",
     [("        check_paths([path], protected)\n        if os.path.islink(path) or not path.is_file():",
       "        if not path.is_file():")]),
    ("M26 alternates tested with exists() (a dangling symlink reads as absent)",
     [('    if os.path.lexists(common / "objects" / "info" / "alternates"):',
       '    if (common / "objects" / "info" / "alternates").exists():')]),
    ("M27 a git config include accepted",
     [(r'r"(?im)^\s*\[\s*include|fsmonitor|^\s*worktree\s*="', r'r"(?im)fsmonitor|^\s*worktree\s*="')]),
    ("M28 the fence match without its leading boundary",
     [('r"(?<![A-Za-z0-9_.+-])" + re.escape(str(fenced))', 're.escape(str(fenced))')]),
    ("M29 an open of a .tape path not refused by the hook",
     [("        if TAPE_PART in Path(form).parts:\n            raise PermissionError",
       "        if False:\n            raise PermissionError")]),
]

def run():
    r = subprocess.run([PY, "-B", "-m", "unittest", "test_ensemble_data"], cwd=F.parent,
                       capture_output=True, text=True, timeout=900)
    tail = (r.stderr.strip().splitlines() or [""])[-1]
    return r.returncode, tail

orig = F.read_text()
lines = [f"mirror {MIRROR} ensemble_data sha256 {hashlib.sha256(orig.encode()).hexdigest()}"]
rc, tail = run()
lines.append(f"BASELINE rc={rc} {tail}")
if rc != 0:
    OUT.write_text("\n".join(lines) + "\nBASELINE FAILED: no mutant run\n"); sys.exit(2)
killed = 0
try:
    for name, edits in MUTANTS:
        text, bad = orig, [old for old, _ in edits if orig.count(old) != 1]
        if bad:
            lines.append(f"{name}: ANCHOR NOT UNIQUE ({[orig.count(old) for old in bad]})"); continue
        for old, new in edits:
            text = text.replace(old, new)
        F.write_text(text)
        rc, tail = run()
        verdict = "KILLED" if rc != 0 else "SURVIVED"
        killed += rc != 0
        lines.append(f"{name}: {verdict} (rc={rc}; {tail})")
finally:
    F.write_text(orig)
lines.append(f"SUMMARY {killed}/{len(MUTANTS)} killed; mirror restored sha256 {hashlib.sha256(F.read_text().encode()).hexdigest()}")
OUT.write_text("\n".join(lines) + "\n")
print("\n".join(lines))
