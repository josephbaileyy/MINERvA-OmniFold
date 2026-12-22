"""Mutants of nd-unfolding/ensemble/periodfix/ens_period_fix.py against nd-unfolding/tests/test_ens_period_fix.py.

    python3 -B mutants_periodfix.py [--only NAME ...]

Run from a CLEAN clone made for this: each mutant is written over the module in place and the committed bytes are put
back after it. Every anchor must occur exactly once. A mutant is KILLED only when the suite ran its full count of tests
and at least one failed; a suite that ran fewer is INVALID."""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(subprocess.run(["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True, check=True).stdout.strip())
MOD, SUITE = "nd-unfolding/ensemble/periodfix/ens_period_fix.py", "nd-unfolding/tests/test_ens_period_fix.py"
MUTANTS = {
    "PF-edf-bytes-any": (' or have != EDF_SHA256:', ':'),
    "PF-edf-path-any": ('if path != _FIXVAL / "ens_data_fix.py" or have', 'if have'),
    "PF-edf-already-replaced": ('if edf.committed_reference is not _LOOKUP or edf.Swapper is not _SWAPPER:', 'if False:'),
    "PF-edf-lookup-unchecked": ('if edf.committed_reference is not _LOOKUP or edf', 'if edf'),
    "PF-edf-swapper-unchecked": (' or edf.Swapper is not _SWAPPER:', ':'),
    "PF-main-no-check": ('        check_edf()\n', '        pass\n'),
    "PF-row-count": ('len(rows) != 1 or ', 'not rows or '),
    "PF-row-class": ('rows[0]["ensemble"] != "C_PL,5D" or ', ''),
    "PF-row-tape": ('not rows[0]["location"].startswith("hpss:") \\\n            or ', ''),
    "PF-row-tape-file": (' \\\n            or not rows[0]["location"].endswith("/" + REFERENCE)', ''),
    "PF-stage-dir-symlink": ('os.lstat(os.path.dirname(path))', 'os.stat(os.path.dirname(path))'),
    "PF-stage-file-symlink": (' | os.O_NOFOLLOW', ''),
    "PF-stage-atime-plain": ('os.O_NOFOLLOW | NOATIME)', 'os.O_NOFOLLOW)'),
    "PF-stage-no-flag-ok": ('getattr(os, "O_NOATIME", None)', 'getattr(os, "O_NOATIME_NEVER", 0)'),
    "PF-stage-no-flag-unchecked": ('    if NOATIME is None:', '    if False:'),
    "PF-stage-not-regular": ('if not stat.S_ISREG(os.fstat(fd).st_mode):', 'if False:'),
    "PF-stage-oserror": ('except OSError as exc:\n        raise refused(f"{path}', 'except ZeroDivisionError as exc:\n        raise refused(f"{path}'),
    "PF-ref-path": ('if val.get("reference") != STAGED:', 'if False:'),
    "PF-ref-sha-recorded": ('if val.get("reference_sha256") != sha:', 'if False:'),
    "PF-ref-sha-from-val": ('sha = release_row()', 'sha = val.get("reference_sha256")'),
    "PF-ref-bytes": ('if hashlib.sha256(data).hexdigest() != sha:', 'if False:'),
    "PF-ref-reread": ('copy.write_bytes(data)', 'copy.write_bytes(staged_bytes(STAGED))'),
    "PF-ref-no-copy": ('    return copy\n', '    return Path(STAGED)\n'),
    "PF-member-any": ('if name not in MEMBERS:', 'if False:'),
    "PF-member-one-more": ('range(lo, lo + 10)', 'range(lo, lo + 11)'),
    "PF-member-one-fewer": ('range(lo, lo + 10)', 'range(lo, lo + 9)'),
    "PF-val-any-member": ('(f"{name}.npz", str(a.reference), a.definition) != (REFERENCE, STAGED, "135")',
                          '(str(a.reference), a.definition) != (STAGED, "135")'),
    "PF-val-any-reference": ('(f"{name}.npz", str(a.reference), a.definition) != (REFERENCE, STAGED, "135")',
                             '(f"{name}.npz", a.definition) != (REFERENCE, "135")'),
    "PF-val-any-def": ('(f"{name}.npz", str(a.reference), a.definition) != (REFERENCE, STAGED, "135")',
                       '(f"{name}.npz", str(a.reference)) != (REFERENCE, STAGED)'),
    "PF-free-any-def": ('if kind != edf.fv.MODE and a.definition != "139":', 'if False:'),
    "PF-no-argv": ('if self.args is None:', 'if False:'),
    "PF-digest-missing": (', KEY: hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}', '}'),
    "PF-digest-alone": ('{**super().wrapper_code_digests(), KEY', '{KEY'),
    "PF-no-lookup": ('edf.committed_reference, edf.Swapper = staged_reference, PeriodSwapper', 'edf.Swapper = PeriodSwapper'),
    "PF-no-swapper": ('edf.committed_reference, edf.Swapper = staged_reference, PeriodSwapper',
                      'edf.committed_reference = staged_reference'),
    "PF-not-restored": ('    finally:\n        edf.committed_reference, edf.Swapper = _LOOKUP, _SWAPPER', '    finally:\n        pass'),
    "PF-restored-on-success-only": ('    try:\n        return edf.main(argv)\n    finally:\n        edf.committed',
                                    '    if True:\n        rc = edf.main(argv)\n    if True:\n        edf.committed'),
}


def suite() -> tuple[int, int, str]:
    """(tests run, return code, the failing tests' names)."""
    r = subprocess.run([sys.executable, "-B", str(REPO / SUITE)], capture_output=True, text=True, timeout=600,
                       env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    ran = re.search(r"^Ran (\d+) tests? in", r.stderr, re.M)
    fails = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", r.stderr, re.M)))
    return int(ran[1]) if ran else 0, r.returncode, " ".join(fails)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="+", default=list(MUTANTS), choices=list(MUTANTS))
    a = ap.parse_args()
    git = lambda *x: subprocess.run(["git", "-C", str(REPO), *x], capture_output=True, text=True, check=True).stdout  # noqa: E731
    if git("status", "--porcelain"):
        raise SystemExit("REFUSED: not a clean clone")
    src = (REPO / MOD).read_text()
    for name, (old, _) in MUTANTS.items():
        if src.count(old) != 1:
            raise SystemExit(f"REFUSED: {name}'s anchor occurs {src.count(old)} times")
    n, rc, fails = suite()
    print(f"HEAD {git('rev-parse', 'HEAD').strip()}\nBASELINE rc={rc} ran={n} {fails}", flush=True)
    if rc or not n:
        return 1
    bad = []
    for name in a.only:
        old, new = MUTANTS[name]
        try:
            (REPO / MOD).write_text(src.replace(old, new))
            ran, rc, fails = suite()
        finally:
            (REPO / MOD).write_text(src)
        verdict = "INVALID" if ran != n else "KILLED" if rc else "SURVIVED"
        bad += [name] if verdict != "KILLED" else []
        print(f"{verdict} {name} ran={ran} {fails}", flush=True)
    clean = not git("status", "--porcelain")
    print(f"RESULT {len(a.only) - len(bad)}/{len(a.only)} killed; not killed {bad}; clone clean {clean}")
    return 0 if not bad and clean else 1


if __name__ == "__main__":
    sys.exit(main())
