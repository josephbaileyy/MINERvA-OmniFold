#!/usr/bin/env python3
"""Mutants of INCIDENT 2's fix (the path lists on stdin with proven delivery; TRANSPORT reported apart), each run
against the test module that must kill it.

A connect-script mutant changes the template and the filled U-C connect alike (the same anchor, exactly once in
each), since the harness runs the filled connect and a test holds the two equal. Each mutant is committed on a
throwaway clone of HEAD, because the rig clones that commit. The live tree is never edited. The unmutated clone must
pass both modules first (the baseline). A mutant is KILLED when a named test fails; a loader error is BROKEN and
counts against the run.

One mutant is not here because it is equivalent. Dropping </dev/null from a builtin (`test -L`, `test -e`) in the
canonical loop changes nothing: no builtin reads stdin. The loop's one external command is the purge-age listing's
`stat`, and DROP_DEVNULL_STAT covers it (the test's canary stat drains stdin). Any loop command that does read stdin
is caught by the CHECKED count; LOOP_STDIN_EATER shows that.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip())
REL = HERE.relative_to(WT)
CONNECT = ("eavail139_u1_connect.template.sh", "eavail139_u1_connect_uc.sh")
FILL = ("fill_connect_u1.py",)
T_UC, T_MC = "test_connect_uc", "test_make_config_u1c"

MUTANTS = {
    # condition 1: RECEIVED must be the list sent, so a truncated stdin refuses
    "RECEIVED_UNCHECKED": (CONNECT, '  [ "$(head -n 1 "$4")" = "RECEIVED $n ${h%% *}" ] \\\n', "  true \\\n", T_UC),
    "RECEIVED_COUNT_ONLY": (CONNECT, '"RECEIVED $n ${h%% *}" ]', '"RECEIVED $n $(head -n 1 "$4" | cut -d" " -f3)" ]',
                            T_UC),
    "REMOTE_HASH_OF_NOTHING": (CONNECT, 'h=$(printf "%s\\n" "$L" | sha256sum)', 'h=$(printf "" | sha256sum)', T_UC),
    # the canonical check's own count: every path sent was checked
    "CHECKED_UNCHECKED": (CONNECT, '  [ "$(grep -c \'\' "$OUT/canonical.txt")" -eq 2 ] && [ "$(tail -n 1 "$OUT/canonical.txt")" = "CHECKED $(grep -c \'\' "$OUT/canonical-list.txt")" ] \\\n',
                          "  true \\\n", T_UC),
    "NO_COUNT_IN_LOOP": (CONNECT, " k=$((k + 1));", "", T_UC),
    # condition 2: no loop command takes the loop's stdin
    "LOOP_STDIN_EATER": (CONNECT, 'test -e "$p" </dev/null || {', 'test -e "$p" && cat >/dev/null || {', T_UC),
    "DROP_DEVNULL_STAT": (CONNECT, 'stat -c "%X %s %n" "$p" </dev/null || exit 1', 'stat -c "%X %s %n" "$p" || exit 1',
                          T_UC),
    "LOOP_READS_SSH_STDIN": (CONNECT, 'done < <(printf "%s\\n" "$L"); echo CHECKED $k', 'done; echo CHECKED $k', T_UC),
    "GLOB_ON": (CONNECT, "LIST_HEAD='set -f; L=$(cat);", "LIST_HEAD='L=$(cat);", T_UC),
    # condition 3: whitespace refuses before sending
    "WHITESPACE_ALLOWED_CANON": (CONNECT, "\n       or any(ch.isspace() for ch in p)]", "]", T_UC),
    "WHITESPACE_ALLOWED_REUSED": (CONNECT, 'sys.exit("whitespace in a reused path") if any(ch.isspace() for p in ps for ch in p) else ',
                                  "", T_UC),
    # condition 4: rc 255 is TRANSPORT, not "missing or not canonical"
    "TRANSPORT_AS_CANONICAL": (CONNECT, '  [ "$rc" -ne 255 ] || refuse 6 "TRANSPORT', '  true || refuse 6 "TRANSPORT', T_UC),
    # the lists themselves: still argv (the bug), and the symlink walk
    "PATHS_IN_ARGV": (CONNECT, '  ssh_live "$HOST" "${RB[*]} $(printf %q "$3")" < "$2" > "$4" 2> "$5"; rc=$?',
                      '  ssh_live "$HOST" "${RB[*]} $(printf %q "$3") $(tr \'\\n\' \' \' < "$2")" < "$2" > "$4" 2> "$5"; rc=$?',
                      T_UC),
    "NO_SYMLINK_WALK": (CONNECT, 'test -L "$q" </dev/null && {', 'false && {', T_UC),
    # condition 5: U-A's connect is unchanged, so its phase fills the pre-fix template
    "UA_ON_NEW_TEMPLATE": (FILL, '    if "TEMPLATE_REV" in v:\n', "    if False:\n", T_MC),
}


def git(repo, *a, **kw):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, **kw)


def run_tests(clone: Path, module: str) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-B", "-m", "unittest", module], cwd=clone / REL, capture_output=True,
                       text=True, timeout=1800)
    first = next((l for l in p.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))), "")
    return p.returncode, first


def main() -> int:
    head = git(WT, "rev-parse", "HEAD", check=True).stdout.strip()
    with tempfile.TemporaryDirectory(prefix="uc-connect-mut-") as tmp:
        clone = Path(tmp) / "repo"
        subprocess.run(["git", "clone", "-q", "--shared", str(WT), str(clone)], check=True)
        git(clone, "-c", "advice.detachedHead=false", "checkout", "-q", head, check=True)
        for module in (T_UC, T_MC):
            rc, first = run_tests(clone, module)
            print(f"BASELINE {module} head={head} rc={rc} {first}", flush=True)
            if rc != 0:
                return 1
        bad = 0
        for name, (files, old, new, module) in MUTANTS.items():
            counts = {fn: (clone / REL / fn).read_text().count(old) for fn in files}
            if any(n != 1 for n in counts.values()):
                print(f"{name} ANCHOR {counts}", flush=True)
                bad += 1
                continue
            for fn in files:
                p = clone / REL / fn
                p.write_text(p.read_text().replace(old, new))
            git(clone, "-c", "user.name=mutant", "-c", "user.email=m@m", "commit", "-q", "-am", name, check=True)
            rc, first = run_tests(clone, module)
            git(clone, "-c", "advice.detachedHead=false", "checkout", "-q", head, check=True)
            loader = "_FailedTest" in first
            state = ("KILLED" if first and not loader else "BROKEN") if rc != 0 else "SURVIVED"
            bad += state != "KILLED"
            print(f"{name} {state} [{module}] {first}", flush=True)
        print(f"{len(MUTANTS) - bad}/{len(MUTANTS)} killed", flush=True)
        return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
