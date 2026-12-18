#!/usr/bin/env python3
"""Mutation run for verify_guard.py against tests/test_verify_guard.py.

Run:  python3 -B tests/mutants_verify_guard.py --rev <commit> [--check] [--baseline-only] [--only NAME ...]
      [--out results.tsv]

Every case runs in ONE `git archive <rev>` copy of the paths the suite needs, never in the live tree. The copy holds
the ensemble package, the release roster and nd-unfolding/ensemble. For each mutant the copy's verify_guard.py is
replaced by the mutated text and the whole suite runs with -f (fail fast); the original bytes are restored after.

Fail closed:
- each mutation must apply exactly as often as declared (default once), or the run stops before any suite runs;
- the unmutated copy must pass first (the baseline);
- D01 (d01_census.py): the copy carries docs/orchestration/fleet-power/ whole, and the baseline is censused (BAD, exit 2,
  if "Ran N" is not the loader's count, a test skips on the power predicate, or the copy's skips differ from the live
  package's); --baseline-only stops after the baseline (exit 0 on PASS);
- a mutant is KILLED when the suite exits non-zero, and a timeout counts as killed but is marked.
EXPECTED_SURVIVORS names the mutants that this platform cannot kill, each with its reason. Any other survivor is a
gap, and the exit is 1.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

import d01_census

PKG_REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211"
PATHS = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207",
         "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207",
         "nd-unfolding/ensemble")
GUARD_REL = PKG_REL + "/verify_guard.py"
TEST_REL = PKG_REL + "/tests/test_verify_guard.py"

# (name, old, new, expected count)
M = []


def mut(name, old, new, n=1):
    M.append((name, old, new, n))


for key in ("os.remove", "os.rmdir", "os.mkdir", "os.rename", "os.symlink", "os.chmod", "os.chown",
            "os.utime", "os.truncate", "shutil.rmtree"):
    mut(f"path-event-dropped:{key}", f'"{key}": ((', f'"__never__{key}": ((')
for ev in ("os.link", "os.setxattr", "os.removexattr", "os.chflags", "os.lchflags", "subprocess.Popen", "os.system", "os.exec",
           "os.posix_spawn", "os.spawn", "os.fork", "os.forkpty", "pty.spawn", "ctypes.", "sys.addaudithook"):
    if ev == "subprocess.Popen":                      # the name also opens the one-git-launch branch: the tuple's entry
        mut(f"refused-event-dropped:{ev}", '"os.lchflags", "subprocess.Popen"', '"os.lchflags", "__never__subprocess.Popen"')
    else:
        mut(f"refused-event-dropped:{ev}", f'"{ev}"', f'"__never__{ev}"')
for ev in ("os.chmod", "os.chown", "os.utime", "os.truncate"):
    mut(f"following-dropped:{ev}", f'FOLLOWING = ("os.chmod", "os.chown", "os.utime", "os.truncate")',
        'FOLLOWING = ' + repr(tuple(e for e in ("os.chmod", "os.chown", "os.utime", "os.truncate") if e != ev)))
mut("open-hook-dropped", 'elif event == "open":', 'elif event == "__never_open":')
for c in "wax+":
    mut(f"open-mode-char-dropped:{c}", 'any(c in mode for c in "wax+")',
        'any(c in mode for c in ' + repr("wax+".replace(c, "")) + ')')
for f in ("O_WRONLY", "O_RDWR", "O_CREAT", "O_TRUNC", "O_APPEND"):
    flags = ["O_WRONLY", "O_RDWR", "O_CREAT", "O_TRUNC", "O_APPEND"]
    mut(f"write-flag-dropped:{f}", "WRITE_FLAGS = " + " | ".join("os." + x for x in flags),
        "WRITE_FLAGS = " + " | ".join("os." + x for x in flags if x != f))
mut("open-out-check-dropped", "            if not under_out(path):\n                block(event, repr(path))",
    "            pass")
mut("open-leaf-check-dropped", "            leaf_ok(event, path)", "            pass")
mut("following-leaf-check-dropped", "        if event in FOLLOWING:\n            leaf_ok(event, args[0])",
    "        pass")
mut("leaf-ok-never-blocks", "    if stat.S_ISLNK(st.st_mode) or (not stat.S_ISDIR(st.st_mode) and st.st_nlink != 1):",
    "    if False:")
mut("leaf-ok-symlink-half-dropped",
    "    if stat.S_ISLNK(st.st_mode) or (not stat.S_ISDIR(st.st_mode) and st.st_nlink != 1):",
    "    if (not stat.S_ISDIR(st.st_mode) and st.st_nlink != 1):")
mut("leaf-ok-nlink-half-dropped",
    "    if stat.S_ISLNK(st.st_mode) or (not stat.S_ISDIR(st.st_mode) and st.st_nlink != 1):",
    "    if stat.S_ISLNK(st.st_mode):")
mut("dir-fd-check-dropped", "            if i < len(args) and args[i] not in (None, -1):", "            if False:")
mut("path-arg-check-dropped", "            if i < len(args) and not under_out(args[i]):", "            if False:")
mut("dotdot-accepted", 'if not os.path.isabs(s) or ".." in s.split(os.sep):', "if not os.path.isabs(s):")
mut("relative-accepted", 'if not os.path.isabs(s) or ".." in s.split(os.sep):',
    'if ".." in s.split(os.sep):\n        return None\n    s = os.path.abspath(s)\n    if False:')
mut("entry-no-realpath", "    return os.path.join(os.path.realpath(head), name) if name else os.path.realpath(head)",
    "    return os.path.normpath(s)")
mut("entry-follows-final-symlink",
    "    return os.path.join(os.path.realpath(head), name) if name else os.path.realpath(head)",
    "    return os.path.realpath(s)")
mut("out-root-no-separator", "e.startswith(OUT_ROOT[0] + os.sep)", "e.startswith(OUT_ROOT[0])")
mut("out-root-is-vdir", "    OUT_ROOT.append(str(out))", "    OUT_ROOT.append(str(vdir))")
mut("out-root-is-pw", "    OUT_ROOT.append(str(out))", "    OUT_ROOT.append(str(pw))")
mut("under-out-always", "    return bool(e and OUT_ROOT and", "    return True or bool(e and OUT_ROOT and")
mut("load-window-any-ctypes", "if LOADING and (event, tuple(args)) == LOAD_ALLOWED:",
    'if LOADING and event.startswith("ctypes."):')
mut("load-allowance-not-windowed", "if LOADING and (event, tuple(args)) == LOAD_ALLOWED:",
    "if (event, tuple(args)) == LOAD_ALLOWED:")
mut("load-window-never-closes", "        LOADING.clear()", "        pass")
mut("sentinel-check-dropped", "    if not SENTINEL:", "    if False:")
mut("close-inherited-dropped", "    close_inherited()                                 #", "    pass  #")
mut("close-inherited-bounded", "    close_inherited()                                 #",
    "    os.closerange(3, 65536)  #")
mut("lock-skipped", "    locked = lock(pw, vdir)", "    locked = 0")
mut("lock-root-skipped", "    todo, entries = [str(pw)], [(str(pw), os.lstat(pw))]", "    todo, entries = [str(pw)], []")
mut("lock-follows-symlinks", "                s = os.lstat(p)\n                if stat.S_ISLNK(s.st_mode):\n"
    "                    continue\n                if not stat.S_ISDIR",
    "                s = os.stat(p)\n                if not stat.S_ISDIR")
mut("lock-nlink-check-dropped", "                if not stat.S_ISDIR(s.st_mode) and s.st_nlink != 1:\n"
    "                    raise Refused(f\"the write lock refuses", "                if False:\n"
    "                    raise Refused(f\"the write lock refuses")
mut("lock-enters-vdir", "                if Path(p) == vdir:\n                    continue\n                s = os.lstat(p)\n"
    "                if stat.S_ISLNK", "                s = os.lstat(p)\n                if stat.S_ISLNK")
mut("lock-no-recursion", "                entries.append((p, s))\n                if stat.S_ISDIR(s.st_mode):\n"
    "                    todo.append(p)", "                entries.append((p, s))")
mut("lock-owner-bit-only", "& ~0o222)", "& ~0o200)")
mut("lock-error-swallowed",
    '        raise Refused(f"the write lock failed: {type(exc).__name__}: {exc}") from exc', "        pass")
mut("census-ignored", "    same = after is not None and before == after", "    same = True")
mut("census-no-ctime", "{s.st_mtime_ns}\\t{s.st_ctime_ns}\\t", "{s.st_mtime_ns}\\t")
mut("census-no-root-row", '        rows.append(row(".", os.lstat(pw)))', "        pass")
mut("census-no-recursion", "                rows.append(row(os.path.relpath(p, pw), s))\n"
    "                if stat.S_ISDIR(s.st_mode):\n                    todo.append(p)",
    "                rows.append(row(os.path.relpath(p, pw), s))")
mut("census-skips-everything", "                if d == str(pw) and p == str(vdir) or Path(p) == vdir:",
    "                if True:")
mut("census-after-error-as-same", "            census_error = str(exc)", "            after = before")
mut("first-census-error-not-5", "        return 5\n", "        return 2\n")
mut("verifier-2-is-pass", "{0: 0, 3: 3}.get(rc_v, 2)", "{0: 0, 3: 3, 2: 0}.get(rc_v, 2)")
mut("verifier-odd-is-pass", "{0: 0, 3: 3}.get(rc_v, 2)", "{0: 0, 3: 3}.get(rc_v, 0)")
mut("bool-is-int", "        return isinstance(x, int) and not isinstance(x, bool)", "        return isinstance(x, int)")
mut("cm-rc-ignored", "    return max(0 if rc_m == 0 else 2,", "    return max(0,")
mut("blocked-ignored", "               4 if BLOCKED else 0,", "               0,")
mut("census-diff-ignored", "               0 if same else 5,", "               0,")
mut("unwritten-ignored", "               0 if written else 2,", "               0,")
mut("written-not-recomputed", "    code = exit_code(rc_m, rc_v, same, written)", "    code = rec[\"exit\"]")
mut("guard-json-not-exclusive", "            if os.path.lexists(final):", "            if False:")
mut("guard-json-tmp-not-exclusive", 'with open(tmp, "x") as fh:', 'with open(tmp, "w") as fh:')
mut("guard-json-tmp-unlinked-always", "            if made_tmp:", "            if True:")
mut("exit-not-recomputed", "    code = exit_code(rc_m, rc_v, same, written)", '    code = rec["exit"]')
mut("os-exit-dropped", "    os._exit(rc)", "    sys.exit(rc)")
mut("sentinel-refusal-uncaught", "    except Exception as exc:                          # noqa: BLE001 - an earlier hook refused it",
    "    except ZeroDivisionError as exc:                  # noqa: BLE001 - an earlier hook refused it")
mut("main-refusal-returns-0", "        return max(2, 4 if BLOCKED else 0)", "        return 0")
mut("mismatch-ignored", "    if mismatch:\n        _say(", "    if False:\n        _say(")
mut("mismatch-line-count-dropped", "if (len(lines) != 2 or not isinstance(info, dict)", "if (not isinstance(info, dict)")
mut("mismatch-object-check-dropped", "if (len(lines) != 2 or not isinstance(info, dict)\n",
    "if (len(lines) != 2 or (not isinstance(info, dict) and False)\n")
mut("mismatch-line2-dropped", 'lines[1] != (shlex.join(want) if roster else " ".join(want))', "False")
mut("mismatch-manifest-dropped", 'info.get("manifest") != f"{man}:{ms}"', "False")
mut("mismatch-repeats-dropped", 'info.get("repeats") != f"{rep}:{rs}"', "False")
mut("verifier-argv-shifted", "    rc_v, _ = call(ver.main, want[4:])", "    rc_v, _ = call(ver.main, want[5:])")
mut("debug-name-dropped", 'pw.name.startswith("ensemble-debug-") or ', "")
mut("debug-marker-dropped", ' or os.path.lexists(pw / "ENS-DEBUG-PW.json")', "")
mut("symlink-refusal-dropped", '        if os.path.islink(given) or os.path.islink(str(given).rstrip("/")):',
    "        if False:")
mut("vdir-parent-dropped", "    if vdir.parent != pw or ", "    if ")
mut("vdir-name-dropped", "not VDIR_RE.fullmatch(vdir.name) or ", "")
mut("vdir-name-prefix-match", "VDIR_RE.fullmatch(vdir.name)", "VDIR_RE.match(vdir.name)")

# DIR-RULING-GUARD-ONE-GIT-LAUNCH-1218: the roster-keyed classes' one admitted git launch (tests: RosterSandbox,
# RosterSandboxSpacedKey, RealRosterLaunch)
mut("git-executable-unchecked", 'if (type(executable) is str and executable == "git" and cwd is None', "if (cwd is None")
mut("git-cwd-unchecked", ' and cwd is None and env is None\n', " and env is None\n")
mut("git-env-arg-unchecked", " and env is None\n                and type(argv)", "\n                and type(argv)")
mut("git-argv-unchecked", '\n                and list(argv) == allow["argv"] and found', "\n                and found")
mut("git-binary-unchecked", ' and found is not None and os.path.realpath(found) == allow["git"]', "")
mut("git-environment-unchecked", '\n                and git_env_exact()):', "):")
mut("git-second-launch-admitted", 'elif event == "subprocess.Popen" and GIT_ALLOW and GIT_PHASE and not GIT_SEEN:',
    'elif event == "subprocess.Popen" and GIT_ALLOW and GIT_PHASE:')
# read r139-1 B1: the permit opens only around the verifier's main (so neither while the callees load nor from the hook)
mut("git-launch-outside-the-verifier-phase", 'elif event == "subprocess.Popen" and GIT_ALLOW and GIT_PHASE and not GIT_SEEN:',
    'elif event == "subprocess.Popen" and GIT_ALLOW and not GIT_SEEN:')
mut("git-phase-never-opened", "        GIT_PHASE.append(1)", "        pass")
mut("git-seen-after-the-checks", "        GIT_SEEN.append(event)                        # the permit closes",
    "        pass                        # the permit closes")
mut("git-argv-type-unchecked", "\n                and type(argv) in (list, tuple) and all(type(x) is str for x in argv)",
    "\n                and isinstance(argv, (list, tuple))")
mut("git-confirmed-dropped", "               0 if git_confirmed() else 2)", "               0)")
# read r139-1 B4: GIT_* variables exactly the guard's, before setup and at the launch
mut("git-env-exact-loose", '{k: v for k, v in os.environ.items() if k.startswith("GIT_")} == GIT_ENV',
    "all(os.environ.get(k) == v for k, v in GIT_ENV.items())")
mut("git-inherited-env-admitted", "    if inherited:\n        raise Refused(f\"the environment already sets",
    "    if False:\n        raise Refused(f\"the environment already sets")
# read r139-1 M5: a BOM, worktree keys, a second config or common dir
mut("git-config-bom-admitted", r'    if raw.startswith(b"\xef\xbb\xbf"):', "    if False:")
mut("git-config-worktree-dropped", 'r"fsmonitor|hookspath|worktree|', 'r"fsmonitor|hookspath|')
mut("git-names-refusal-dropped", "    if extra:\n        raise Refused(f\"the clone's .git has",
    "    if False:\n        raise Refused(f\"the clone's .git has")
# read r139-1 M6: config and HEAD in the snapshot
mut("git-clone-config-dropped", '"config_sha256": csha, ', "")
mut("git-clone-head-dropped", '"head_sha256": hsha,', "")
# read r139-2: inherited GIT_* only at the guard's values; no callee os.putenv/os.unsetenv of GIT_* or PATH; the config
# scan reads the bytes the baseline hashed; a FIFO cannot stall the snapshot
mut("git-inherited-value-ignored", 'k.startswith("GIT_") and GIT_ENV.get(k) != v)', 'k.startswith("GIT_") and k not in GIT_ENV)')
mut("git-inherited-all-refused", 'k.startswith("GIT_") and GIT_ENV.get(k) != v)', 'k.startswith("GIT_"))')
mut("git-putenv-admitted", '    elif event in ("os.putenv", "os.unsetenv") and GIT_ALLOW:', "    elif False:")
mut("git-unsetenv-admitted", '    elif event in ("os.putenv", "os.unsetenv") and GIT_ALLOW:', '    elif event == "os.putenv" and GIT_ALLOW:')
mut("git-putenv-path-admitted", 'if name.startswith("GIT_") or name == "PATH":', 'if name.startswith("GIT_"):')
mut("git-putenv-git-admitted", 'if name.startswith("GIT_") or name == "PATH":', 'if name == "PATH":')
mut("git-putenv-bytes-unread", 'name = key.decode("utf-8", "replace") if isinstance(key, bytes) else str(key)', "name = str(key)")
mut("git-putenv-every-name-refused", 'if name.startswith("GIT_") or name == "PATH":', "if True:")
mut("git-config-setup-sha-unchecked", '    if hashlib.sha256(raw).hexdigest() != before["config_sha256"]:', "    if False:")
mut("git-concurrent-attempt-admitted", "        if len(GIT_SEEN) != 1:", "        if False:")
mut("git-config-shared-header-admitted", "    if shared:\n        raise Refused(", "    if False:\n        raise Refused(")
mut("git-late-names-unchecked", "        if late:                                      # installed after setup", "        if False:                                      # installed after setup")
mut("git-snapshot-blocking-open", "    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)", "    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)")
mut("git-setup-never", 'and a.cls in ROSTER_CLASSES:\n        GIT_ALLOW.append(', 'and False:\n        GIT_ALLOW.append(')
mut("git-config-refusal-dropped", "    if bad:\n        raise Refused(f\"the clone's .git/config", "    if False:\n        raise Refused(f\"the clone's .git/config")
mut("git-config-fsmonitor-dropped", 'r"fsmonitor|hookspath|', 'r"__never__|hookspath|')
mut("git-config-hookspath-dropped", 'r"fsmonitor|hookspath|', 'r"fsmonitor|__never__|')
mut("git-config-alias-dropped", r"\[\s*(alias|include|includeif)\b", r"\[\s*(__never__|include|includeif)\b")
mut("git-config-include-dropped", r"\[\s*(alias|include|includeif)\b", r"\[\s*(alias|__never__)\b")
mut("git-config-case-sensitive", "re.I | re.M)", "re.M)")
mut("git-env-not-set", "    os.environ.update(GIT_ENV)\n", "    pass\n")
mut("git-path-not-set", '    os.environ["PATH"] = os.path.dirname(found)', "    pass")
mut("git-relative-found-admitted", "    if not found or not os.path.isabs(found):", "    if not found:")
mut("git-clone-compare-dropped", 'clone_same = not GIT_ALLOW or (clone_after is not None and clone_after == GIT_ALLOW[0]["clone_before"])',
    "clone_same = True")
mut("git-clone-not-in-exit", "same = after is not None and before == after and clone_same",
    "same = after is not None and before == after")
mut("git-clone-index-sha-dropped", '{"index_sha256": isha, ', '{"index_sha256": "", ')
mut("git-clone-index-mtime-dropped", '"index_mtime_ns": imt,', '"index_mtime_ns": 0,')
mut("git-clone-names-dropped", '"git_names": sorted(os.listdir(g))}', '"git_names": []}')
mut("git-runs-not-recorded", "    if roster:\n        record_runs(ver)", "    if False:\n        record_runs(ver)")
mut("git-roster-verifier-not-loaded", "if roster else (VERIFIER, \"ensemble_class_verify\")))",
    "if False else (VERIFIER, \"ensemble_class_verify\")))")
mut("git-roster-line-plain-join", 'lines[1] != (shlex.join(want) if roster else " ".join(want))', 'lines[1] != " ".join(want)')
mut("roster-pins-definition-unchecked", ' or not isinstance(definition, dict) \\\n            or definition.get("def") != "139":', ":")
mut("roster-pins-class-unchecked", ' or table.get("class") != cls or not isinstance(definition', ' or False or not isinstance(definition')
mut("roster-pins-table-object-unchecked", '    if not isinstance(table, dict) or table.get("class") != cls', '    if table.get("class") != cls')
mut("roster-pins-symlink-followed", "        if p.is_symlink() or not p.is_file():\n            raise Refused(f\"{p} is a symlink",
    "        if not p.is_file():\n            raise Refused(f\"{p} is a symlink")
mut("roster-pins-rel-regex-dropped", "if not (isinstance(rel, str) and ROSTER_REL.fullmatch(rel)\n", "if not (isinstance(rel, str)\n")
mut("roster-pins-parts-dropped", '\n            and all(p not in ("", ".", "..") for p in rel.split("/"))):', "):")
mut("roster-pins-shas-unchecked", "    if not (isinstance(rsha, str) and SHA_RE.fullmatch(rsha) and isinstance(isha, str) and SHA_RE.fullmatch(isha)):", "    if False:")
mut("roster-pins-sha-type-unchecked", "isinstance(rsha, str) and SHA_RE.fullmatch(rsha) and isinstance(isha, str) and SHA_RE.fullmatch(isha)",
    "SHA_RE.fullmatch(str(rsha)) and SHA_RE.fullmatch(str(isha))")
mut("roster-pins-table-digest-unchecked", '        if hashlib.sha256(traw).hexdigest() != ref["sha256"]:', "        if False:")

EXPECTED_SURVIVORS = {
    "first-census-error-not-5": "the lock reads every entry the first census reads, so a first-census error "
                                "is not reachable from outside without a race between them",
    "refused-event-dropped:os.spawn": "CPython raises os.spawn only on Windows; POSIX os.spawnv forks (os.fork, "
                                      "tested by name)",
    "refused-event-dropped:os.lchflags": "CPython audits os.lchflags as os.chflags (observed: the lchflags test "
                                         "records os.chflags), so this entry never fires",
    "mismatch-object-check-dropped": "a line 1 that is not an object then fails info.get(...) inside the same try, "
                                     "which records the mismatch anyway",
    "refused-event-dropped:os.forkpty": "the match is startswith: the os.fork entry already refuses os.forkpty "
                                        "(the forkpty test records os.forkpty either way)",
}

# Platform-dependent (the VM run at 3432ea2a, LR 2026-12-11): each holds only where its test cannot run.
if not hasattr(os, "setxattr"):
    EXPECTED_SURVIVORS["refused-event-dropped:os.setxattr"] = "this os has no setxattr (its test skips here; it runs on Linux)"
if not hasattr(os, "removexattr"):
    EXPECTED_SURVIVORS["refused-event-dropped:os.removexattr"] = "this os has no removexattr (its test skips here; it runs on Linux)"
if not hasattr(os, "chflags"):
    EXPECTED_SURVIVORS["refused-event-dropped:os.chflags"] = "this os has no chflags (its test skips here; it runs on macOS)"
if sys.platform == "darwin":
    EXPECTED_SURVIVORS["close-inherited-bounded"] = ("macOS caps descriptors at 61440 (kern.maxfilesperproc): no fd above "
                                                     "65535 exists here; the test runs on Linux")


def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def suite_env():
    return {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"),
            "TMPDIR": os.environ.get("TMPDIR", "/tmp"), "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}


def run_suite(root: Path, timeout: int):
    env = suite_env()
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, "-B", str(root / TEST_REL), "-f"], capture_output=True, text=True,
                           env=env, cwd=str(root / PKG_REL), timeout=timeout)
    except subprocess.TimeoutExpired:
        return "timeout", time.time() - t0, ""
    first = next((l for l in r.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))), "")
    return r.returncode, time.time() - t0, first


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", required=True)
    ap.add_argument("--check", action="store_true", help="only verify that every mutation applies")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--baseline-only", action="store_true", help="stop after the censused baseline (exit 0 on PASS)")
    ap.add_argument("--out")
    ap.add_argument("--timeout", type=int, default=300)
    a = ap.parse_args()
    repo = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                               check=True).stdout.strip())
    rev = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", a.rev + "^{commit}"],
                         capture_output=True, text=True, check=True).stdout.strip()
    src = subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{GUARD_REL}"], capture_output=True, text=True,
                         check=True).stdout
    names = [m[0] for m in M]
    if len(set(names)) != len(names):
        print("STOP: duplicate mutant names", file=sys.stderr)
        return 2
    todo = [m for m in M if not a.only or m[0] in a.only]
    if a.only and len(todo) != len(a.only):
        print(f"STOP: unknown --only names: {sorted(set(a.only) - set(names))}", file=sys.stderr)
        return 2
    bad = [(n, src.count(o), k) for n, o, _, k in todo if src.count(o) != k]
    if bad:
        print(f"STOP: mutations that do not apply as declared (name, found, expected): {bad}", file=sys.stderr)
        return 2
    if a.check:
        print(f"OK: {len(todo)} mutations apply at {rev}")
        return 0
    with tempfile.TemporaryDirectory(prefix="vgmut-") as td:
        root = Path(td)
        arc = root / "a.tar"
        with open(arc, "wb") as fh:
            sh(["git", "-C", str(repo), "archive", rev, *PATHS, d01_census.FLEET_POWER], stdout=fh)
        with tarfile.open(arc) as tf:
            tf.extractall(root, filter="tar")
        arc.unlink()
        guard = root / GUARD_REL
        orig = guard.read_bytes()
        if orig.decode() != src:
            print("STOP: the archived guard is not the guard at rev", file=sys.stderr)
            return 2
        why = d01_census.fleet_power_whole(repo, rev, root)
        if why:
            print(f"STOP: {why}", file=sys.stderr)
            return 2
        rc, secs, first = run_suite(root, a.timeout)
        print(f"baseline\trc={rc}\t{secs:.1f}s\t{first}", flush=True)
        if rc != 0:
            print("STOP: the unmutated copy does not pass", file=sys.stderr)
            return 2
        bad, lines = d01_census.gate(root / PKG_REL, repo / PKG_REL, [TEST_REL[len(PKG_REL) + 1:]], suite_env(), a.timeout)
        for l in lines:
            print(l, flush=True)
        if bad:
            print(f"STOP: BASELINE BAD: {bad}", file=sys.stderr)
            return 2
        print("BASELINE PASS", flush=True)
        if a.baseline_only:
            return 0
        rows, gaps = [], []
        for name, old, new, k in todo:
            guard.write_text(src.replace(old, new))
            try:
                rc, secs, first = run_suite(root, a.timeout)
            finally:
                guard.write_bytes(orig)
            killed = rc != 0
            verdict = "KILLED" if killed else ("SURVIVED-EXPECTED" if name in EXPECTED_SURVIVORS else "SURVIVED")
            if verdict == "SURVIVED":
                gaps.append(name)
            note = EXPECTED_SURVIVORS.get(name, "") if not killed else first
            rows.append(f"{name}\t{verdict}\t{rc}\t{secs:.1f}\t{note}")
            print(rows[-1], flush=True)
        # A final baseline after the loop: the copy is back to the original and still passes.
        rc, secs, first = run_suite(root, a.timeout)
        print(f"baseline-after\trc={rc}\t{secs:.1f}s\t{first}", flush=True)
        if rc != 0:
            print("STOP: the restored copy does not pass", file=sys.stderr)
            return 2
        summary = (f"# rev {rev}; {len(rows)} mutants; killed {sum('KILLED' in r for r in rows)}; "
                   f"expected survivors {sum('SURVIVED-EXPECTED' in r for r in rows)}; gaps {len(gaps)} {gaps}")
        print(summary)
        if a.out:
            Path(a.out).write_text(summary + "\nname\tverdict\trc\tseconds\tnote\n" + "\n".join(rows) + "\n")
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
