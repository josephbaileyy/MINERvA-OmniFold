#!/usr/bin/env python3
"""Change-only mutants of U-B's connect package (EAVAIL139-BINDING-U1.md section 12), each run against the test class
that must kill it:

- the remote sha256 paths on stdin through remote_list (the director, 2026-12-12; INCIDENT 2's ruling applied to
  this check): the stdin list, the per-path loop and its </dev/null, the cd into the deploy, the charset, the list's
  members, the RECEIVED line skipped by the digest check, and the argv bound (the D01 condition);
- the registration row (read p3-r1, ported from P rev 3): exactly one row, a non-empty state;
- the ub fill (from the template at HEAD, not U-C's TEMPLATE_REV) and P rev 3's root in the builder.

A connect-script mutant changes the template and the filled U-B connect alike (the same anchor, exactly once in
each), since the harness runs the filled connect and a test holds the two equal. Each mutant is committed on a
throwaway clone of HEAD, because the rig clones that commit; the live tree is never edited. The unmutated clone must
pass every named module first (the baseline). A mutant is KILLED only when a test FAILs and none ERRORs (read ub-r1:
an error such as a failed setUpModule is BROKEN, never a kill); a mutant that survives or breaks counts against the run.

Read ub-r1 added: the sha step's refuse 6 is separable after all (a full listing with a remote rc 1), the digest rows
must be the list sent, a leading "-" and a duplicated path refuse, a "CANCELLED by <uid>" state registers, and the
second registration read waits 10 s.

Read ub-r2 added: the whole delivered sha call is compared (nothing before RB), the digest reply must be LF-framed and
the list it is compared with must be the one RECEIVED proved, a path must be relative to the deploy or under the job
root with no empty, . or .. component, and only CANCELLED carries " by <uid>".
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
CONNECT = ("eavail139_u1_connect.template.sh", "eavail139_u1_connect_ub.sh")
FILL = ("fill_connect_u1.py",)
BUILD = ("make_config_u1.py",)
T_STDIN = "test_connect_ub.TestRemoteShaOnStdin"
T_SCRIPT = "test_connect_ub.TestRemoteShaScript"
T_ARGV = "test_connect_ub.TestEveryArgvUB"
T_SUB = "test_connect_ub.TestSubmitUB"
T_FILLED = "test_connect_ub.TestFilledUB"
T_REG = "test_fill_connect_ub.TestRegistrationRow"
T_BUILD = "test_make_config_u1.TestBuild"
BASELINE = ("test_connect_ub", "test_fill_connect_ub", "test_make_config_u1")

SHA_CALL = 'remote_list "remote sha256" "$OUT/sha-list.txt" "$SHA_SH"'
CHARSET = 're.fullmatch(r"[A-Za-z0-9._/+=][A-Za-z0-9._/+=-]*", p)'
REG_PAT = '(CANCELLED by [0-9]+|[A-Z_]+)" "$OUT/submitted$1.txt"'

MUTANTS = {
    # the sha list on stdin
    "SHA_PATHS_IN_ARGV": (CONNECT, SHA_CALL, SHA_CALL[:-1] + ' $(tr \'\\n\' \' \' < "$OUT/sha-list.txt")"', T_ARGV),
    "SHA_STDIN_EATER": (CONNECT, 'sha256sum -- "$p" </dev/null || exit 1', 'sha256sum -- "$p" || exit 1', T_SCRIPT),
    "SHA_LOOP_READS_SSH_STDIN": (CONNECT, 'sha256sum -- "$p" </dev/null || exit 1; done < <(printf "%s" "$L")\'',
                                 'sha256sum -- "$p" </dev/null || exit 1; done\'', T_SCRIPT),
    "SHA_NO_CD": (CONNECT, "; cd $ROOT/deploy || exit 1\"", '; true"', T_SCRIPT),
    "SHA_MISSING_OK": (CONNECT, 'sha256sum -- "$p" </dev/null || exit 1', 'sha256sum -- "$p" </dev/null || true', T_SCRIPT),
    "SHA_CHARSET_LOOSE": (CONNECT, CHARSET, 're.fullmatch(r"\\S+", p)', T_STDIN),
    "SHA_CHARSET_OFF": (CONNECT, "if bad:\n    sys.exit(", "if False:\n    sys.exit(", T_STDIN),
    "SHA_RECEIVED_NOT_SKIPPED": (CONNECT, 'rows = [l.split("  ", 1) for l in lines[1:]]', 'rows = [l.split("  ", 1) for l in lines]',
                                 T_SUB),
    "SHA_LIST_DROPS_SBATCH": (CONNECT, "paths += sorted(code) + [sys.argv[2]]", "paths += sorted(code)", T_STDIN),
    "SHA_LIST_DROPS_BINDING_FILES": (CONNECT, "paths = [l.split()[1] for l in sys.argv[1].splitlines() if len(l.split()) == 2]",
                                     "paths = []", T_STDIN),
    "SHA_LIST_DROPS_CODE": (CONNECT, "paths += sorted(code) + [sys.argv[2]]", "paths += [sys.argv[2]]", T_STDIN),
    # read ub-r1
    "SHA_RC_IGNORED": (CONNECT, '|| refuse 6 "the remote sha256 failed; see remote-sha.txt, remote-sha.err"',
                       '|| true', T_STDIN),
    "SHA_CALL_SITE_ALTERED": (CONNECT, '"$SHA_SH" "$OUT/remote-sha.txt"', '"$SHA_SH; exit 1" "$OUT/remote-sha.txt"', T_STDIN),
    "SHA_ROWS_UNCHECKED": (CONNECT, "if [r[1] if len(r) == 2 else None for r in rows] != sent_b.decode().splitlines():",
                           "if False:", T_STDIN),
    "SHA_LEADING_DASH_OK": (CONNECT, CHARSET, 're.fullmatch(r"[A-Za-z0-9._/+=-]+", p)', T_STDIN),
    "SHA_DUPLICATE_PATH_OK": (CONNECT, "if len(set(paths)) != len(paths):", "if False:", T_STDIN),
    # read ub-r2
    "SHA_CALL_PREFIXED": (CONNECT, 'ssh_live "$HOST" "${RB[*]} $(printf %q "$3")" < "$2"',
                          'ssh_live "$HOST" "exit 1; ${RB[*]} $(printf %q "$3")" < "$2"', T_STDIN),
    "SHA_FRAMING_LOOSE": (CONNECT, 'if "\\r" in txt or not txt.endswith("\\n"):', "if False:", T_STDIN),
    "SHA_SENT_UNBOUND": (CONNECT, "if lines[0].split()[2:] != [hashlib.sha256(sent_b).hexdigest()]:", "if False:", T_STDIN),
    "SHA_PATH_SHAPE_OFF": (CONNECT, "odd = [p for p in paths if not shaped(p)]", "odd = []", T_STDIN),
    # read ub-r3 (MAJOR): an LF and a command after the script
    "SHA_CALL_SUFFIXED": (CONNECT, 'ssh_live "$HOST" "${RB[*]} $(printf %q "$3")" < "$2"',
                          'ssh_live "$HOST" "${RB[*]} $(printf %q "$3")\nexit 1" < "$2"', T_STDIN),
    # director-bailey D01: squeue sees hidden partitions
    "SQUEUE_NO_ALL": (CONNECT, "squeue -h -u josephrb --all -o", "squeue -h -u josephrb -o", T_SUB),
    # the registration row
    "REG_ONE_ROW_OFF": (CONNECT, '    [ "$(grep -c . "$OUT/submitted$1.txt")" = 1 ] || return 1\n', "", T_REG),
    "REG_EMPTY_STATE_OK": (CONNECT, REG_PAT, REG_PAT.replace("[A-Z_]+)", "[A-Z_]*)", 1), T_REG),
    "REG_CANCELLED_REFUSED": (CONNECT, REG_PAT, '([A-Z_]+)" "$OUT/submitted$1.txt"', T_REG),
    "REG_UID_ON_ANY_STATE": (CONNECT, REG_PAT, '([A-Z_]+( by [0-9]+)?)" "$OUT/submitted$1.txt"', T_REG),   # read ub-r2
    "REG_NO_DELAY": (CONNECT, "{ sleep 10; row=$(reg_row -2); }", "{ sleep 0; row=$(reg_row -2); }", T_REG),
    "REG_NO_SECOND_READ": (CONNECT, 'row=$(reg_row "") || { sleep 10; row=$(reg_row -2); }', 'row=$(reg_row "")', T_SUB),
    # the ub fill and P rev 3's root
    "UB_FILLED_FROM_UC_REV": (FILL, '                "LIMIT_S": "5400", "PAR": "8", "LANES": "8"}',
                              '                "LIMIT_S": "5400", "PAR": "8", "LANES": "8",\n'
                              '                "TEMPLATE_REV": "0b66e4d0b136a9524524bc2d2c1971f50477e9ed"}', T_FILLED),
    "UB_READS_P2": (BUILD, "P_ROOT = mb3.ROOT ", 'P_ROOT = mb3.ROOT.replace("-p3", "-p2") ', T_BUILD),
}


def git(repo, *a, **kw):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, **kw)


def run_tests(clone: Path, module: str) -> tuple[int, str, int, int]:
    p = subprocess.run([sys.executable, "-B", "-m", "unittest", module], cwd=clone / REL, capture_output=True,
                       text=True, timeout=1800)
    lines = p.stderr.splitlines()
    fails, errors = sum(l.startswith("FAIL:") for l in lines), sum(l.startswith("ERROR:") for l in lines)
    first = next((l for l in lines if l.startswith(("FAIL:", "ERROR:"))), "")
    return p.returncode, first, fails, errors


def select(argv: list[str]) -> dict:
    """no argument: every mutant; --only NAME... or --skip NAME... (the 12-11 rule: a mutant that is not macOS-only
    runs on the VM, so a run may split the list). An unknown name refuses."""
    if not argv:
        return dict(MUTANTS)
    if argv[0] not in ("--only", "--skip") or len(argv) < 2:
        raise SystemExit("usage: mutants_ub.py [--only NAME... | --skip NAME...]")
    names = set(argv[1:])
    if names - set(MUTANTS):
        raise SystemExit(f"REFUSED: unknown mutant(s) {sorted(names - set(MUTANTS))}")
    return {k: v for k, v in MUTANTS.items() if (k in names) == (argv[0] == "--only")}


def main(argv: list[str]) -> int:
    chosen = select(argv)
    # the baseline runs every module whose class a chosen mutant names
    baseline = [m for m in BASELINE if any(v[3].split(".")[0] == m for v in chosen.values())]
    head = git(WT, "rev-parse", "HEAD", check=True).stdout.strip()
    print(f"SELECTED {len(chosen)}/{len(MUTANTS)}: {' '.join(chosen)}", flush=True)
    with tempfile.TemporaryDirectory(prefix="ub-mut-") as tmp:
        clone = Path(tmp) / "repo"
        subprocess.run(["git", "clone", "-q", "--shared", str(WT), str(clone)], check=True)
        git(clone, "-c", "advice.detachedHead=false", "checkout", "-q", head, check=True)
        for module in baseline:
            rc, first, _, _ = run_tests(clone, module)
            print(f"BASELINE {module} head={head} rc={rc} {first}", flush=True)
            if rc != 0:
                return 1
        bad = 0
        for name, (files, old, new, module) in chosen.items():
            counts = {fn: (clone / REL / fn).read_text().count(old) for fn in files}
            if any(n != 1 for n in counts.values()):
                print(f"{name} ANCHOR {counts}", flush=True)
                bad += 1
                continue
            for fn in files:
                p = clone / REL / fn
                p.write_text(p.read_text().replace(old, new))
            git(clone, "-c", "user.name=mutant", "-c", "user.email=m@m", "commit", "-q", "-am", name, check=True)
            rc, first, fails, errors = run_tests(clone, module)
            git(clone, "-c", "advice.detachedHead=false", "checkout", "-q", head, check=True)
            state = "SURVIVED" if rc == 0 else ("KILLED" if fails and not errors else "BROKEN")
            bad += state != "KILLED"
            print(f"{name} {state} [{module}] fails={fails} errors={errors} {first}", flush=True)
        print(f"{len(chosen) - bad}/{len(chosen)} killed", flush=True)
        return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
