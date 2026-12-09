#!/usr/bin/env python3
"""Mutants of INCIDENT 2's fix (the path lists on stdin with proven delivery; TRANSPORT reported apart) and of the
token fix (the director, 2026-12-08: the ack id and the P pair as whole fields; the sacct fence pairing (id, name), the
id as sacct prints it), each run against the test module that must kill it.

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
T_UC, T_MC = "test_connect_uc", "test_make_config_u1c"          # the baseline runs both

RAW_READ = 'IFS= read -r -d "" L; n=$(printf "%s" "$L" | wc -l); h=$(printf "%s" "$L" | sha256sum);'
REBUILT = 'L=$(cat); n=$(printf "%s\\n" "$L" | wc -l); h=$(printf "%s\\n" "$L" | sha256sum);'
CANON_CHK = ("or any(ch.isspace() or not ch.isprintable() for ch in p)]")
REUSED_CHK = "if any(ch.isspace() or not ch.isprintable() for p in ps for ch in p)"
TWO_LINES = "[ \"$(grep -c '' \"$OUT/canonical.txt\")\" -eq 2 ] && "
CHECKED_LINE = ("  " + TWO_LINES + "[ \"$(tail -n 1 \"$OUT/canonical.txt\")\" = \"CHECKED $(grep -c '' "
                "\"$OUT/canonical-list.txt\")\" ] \\\n")
SEND = '  ssh_live "$HOST" "${RB[*]} $(printf %q "$3")" < "$2" > "$4" 2> "$5"; rc=$?'

SPLIT = r'''fields = [f for f in re.split(r"[\s,;=()\x22\x27<>]+", open(sys.argv[1]).read()) if f]'''
TOK = 'tok = set(fields) | {f[:-1] for f in fields if f[-1] in ".:"}'
OWN = 'own = lambda r: r[1].strip().startswith("eav139_")'
ODD = 'odd = [r for r in rows if len(r) != 3 or (own(r) and (not ID.fullmatch(r[0]) or not NM.fullmatch(r[1])))]'
LOGCHK = "        if len(f) != 3 or not ID.fullmatch(f[0]) or not f[1].isdigit() or not NM.fullmatch(f[2]):"

MUTANTS = {
    # the token fix
    "ACK_SUBSTRING": (CONNECT, "miss = [t for t in sys.argv[2:] if t not in tok]", "miss = [t for t in sys.argv[2:] if t not in open(sys.argv[1]).read()]", T_UC),
    "ACK_WHITESPACE_ONLY": (CONNECT, SPLIT, 'fields = open(sys.argv[1]).read().split()', T_UC),
    "ACK_NO_PERIOD_STRIP": (CONNECT, TOK, 'tok = set(fields)', T_UC),
    # U-C token read r1: "/" as a delimiter, rstrip of any number, and a kept colon
    "ACK_SLASH_DELIM": (CONNECT, SPLIT, SPLIT.replace("<>]+", "<>/]+"), T_UC),
    "ACK_RSTRIP_ALL": (CONNECT, TOK, 'tok = set(fields) | {f.rstrip(".:") for f in fields}', T_UC),
    "ACK_COLON_KEPT": (CONNECT, TOK, TOK.replace('in ".:"', 'in "."'), T_UC),
    "ACK_QUOTES_KEPT": (CONNECT, SPLIT, SPLIT.replace(r"()\x22\x27<>", "()"), T_UC),
    "FENCE_ID_ONLY": (CONNECT, '(r[0], r[1]) not in logged', 'r[0] not in {i for i, _ in logged}', T_UC),
    "FENCE_NAME_ONLY": (CONNECT, '(r[0], r[1]) not in logged', 'r[1] not in {n for _, n in logged}', T_UC),
    "LOG_ID_LOOSE": (CONNECT, LOGCHK, LOGCHK.replace("not ID.fullmatch(f[0]) or ", ""), T_UC),
    "LOG_NAME_LOOSE": (CONNECT, LOGCHK, LOGCHK.replace(" or not NM.fullmatch(f[2])", ""), T_UC),
    "LOG_COUNT_LOOSE": (CONNECT, LOGCHK, LOGCHK.replace("len(f) != 3", "len(f) < 3"), T_UC),
    "FETCH_SKIPS_ACK": (CONNECT, 'if [ "${#OWN[@]}" -eq 1 ]; then\n  p_pair_logged\n  ACKF=',
                        'if [ "${#OWN[@]}" -eq 1 ] && [ "$MODE" = submit ]; then\n  p_pair_logged\n  ACKF=', T_UC),
    "FENCE_ID_ALLOWS_SUFFIX": (CONNECT, 'ID, NM = re.compile(r"[0-9]+(_[0-9]+)?")', 'ID, NM = re.compile(r"[0-9]+(_[0-9]+)?(\\.[A-Za-z0-9]+)?")', T_UC),
    "FENCE_ALL_ROWS_STRICT": (CONNECT, ODD, "odd = [r for r in rows if len(r) != 3 or not ID.fullmatch(r[0]) or not NM.fullmatch(r[1]) or not NM.fullmatch(r[2])]", T_UC),
    "FENCE_EAV_ROWS_LOOSE": (CONNECT, ODD, "odd = [r for r in rows if len(r) != 3]", T_UC),
    "FENCE_FIELD_COUNT_OFF": (CONNECT, ODD, ODD.replace("len(r) != 3 or ", ""), T_UC),
    "FENCE_LOG_LOOSE": (CONNECT, LOGCHK, "        if len(f) != 3:", T_UC),
    "FENCE_OWN_SUBSTRING": (CONNECT, OWN, 'own = lambda r: "eav139" in r[1]', T_UC),
    "FENCE_OWN_UNSTRIPPED": (CONNECT, OWN, 'own = lambda r: r[1].startswith("eav139_")', T_UC),
    "FENCE_LOG_SINGLE_SPACE": (CONNECT, "        f = l.split()\n", '        f = l.split(" ")\n', T_UC),
    # condition 1: RECEIVED must be the bytes sent, so a truncated or altered stdin refuses
    "RECEIVED_UNCHECKED": (CONNECT, '  [ "$(head -n 1 "$4")" = "RECEIVED $n ${h%% *}" ] \\\n', "  true \\\n", T_UC),
    "RECEIVED_COUNT_ONLY": (CONNECT, '"RECEIVED $n ${h%% *}" ]', '"RECEIVED $n $(head -n 1 "$4" | cut -d" " -f3)" ]',
                            T_UC),
    "REMOTE_HASH_OF_NOTHING": (CONNECT, 'h=$(printf "%s" "$L" | sha256sum)', 'h=$(printf "" | sha256sum)', T_UC),
    # read uc-fix r1 BLOCKER: the remote hashes the bytes it read, not lines it rebuilt
    "REBUILT_READ": (CONNECT, RAW_READ, REBUILT, T_UC),
    # the canonical check's own count: every path sent was checked, and nothing else was printed
    "CHECKED_UNCHECKED": (CONNECT, CHECKED_LINE, "  true \\\n", T_UC),
    "TWO_LINE_GUARD_OFF": (CONNECT, TWO_LINES, "", T_UC),
    "NO_COUNT_IN_LOOP": (CONNECT, " k=$((k + 1));", "", T_UC),
    # condition 2: no loop command takes the loop's stdin
    "LOOP_STDIN_EATER": (CONNECT, 'test -e "$p" </dev/null || {', 'test -e "$p" && cat >/dev/null || {', T_UC),
    "DROP_DEVNULL_STAT": (CONNECT, 'stat -c "%X %s %n" "$p" </dev/null || exit 1', 'stat -c "%X %s %n" "$p" || exit 1',
                          T_UC),
    "LOOP_READS_SSH_STDIN": (CONNECT, 'done < <(printf "%s" "$L"); echo CHECKED $k', 'done; echo CHECKED $k', T_UC),
    "GLOB_ON": (CONNECT, "LIST_HEAD='set -f; IFS=", "LIST_HEAD='IFS=", T_UC),
    # condition 3: whitespace, a newline or a NUL refuses before sending
    "WHITESPACE_ALLOWED_CANON": (CONNECT, CANON_CHK, "or any(not ch.isprintable() for ch in p)]", T_UC),
    "NUL_ALLOWED_CANON": (CONNECT, CANON_CHK, "or any(ch.isspace() for ch in p)]", T_UC),
    "WHITESPACE_ALLOWED_REUSED": (CONNECT, REUSED_CHK, "if any(not ch.isprintable() for p in ps for ch in p)", T_UC),
    "NUL_ALLOWED_REUSED": (CONNECT, REUSED_CHK, "if any(ch.isspace() for p in ps for ch in p)", T_UC),
    # condition 4: rc 255 is TRANSPORT; any other rc the remote scripts never give is no verdict
    "TRANSPORT_AS_CANONICAL": (CONNECT, '  [ "$rc" -ne 255 ] || refuse 6 "TRANSPORT',
                               '  true || refuse 6 "TRANSPORT', T_UC),
    "NO_VERDICT_GUARD_OFF": (CONNECT, '  [ "$rc" -le 1 ] || refuse 6 "no remote verdict',
                             '  true || refuse 6 "no remote verdict', T_UC),
    # the lists themselves: still argv (the bug), and the symlink walk
    "PATHS_IN_ARGV": (CONNECT, SEND, SEND.replace('$(printf %q "$3")"', '$(printf %q "$3") $(tr \'\\n\' \' \' < "$2")"'),
                      T_UC),
    "NO_SYMLINK_WALK": (CONNECT, 'test -L "$q" </dev/null && {', 'false && {', T_UC),
    # condition 5: U-A's connect is unchanged, so its phase fills the pre-fix template
    "UA_ON_NEW_TEMPLATE": (FILL, '    if "TEMPLATE_REV" in v:\n', "    if False:\n", T_UC),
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
