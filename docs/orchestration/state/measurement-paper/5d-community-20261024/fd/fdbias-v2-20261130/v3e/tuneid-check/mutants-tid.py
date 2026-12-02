"""Mutants for package (a): each copies tid-remote.sh, connect-tid.sh and harness-tid.sh outside the repository, mutates one
script, REBINDS the connector's BOUND to the (possibly mutated) remote's sha256 so that no kill comes from the BOUND check,
runs the harness on the copy (TID_PKG), and is KILLED only if its named target case fails. Exact-count anchors; exit 0
only if every mutant is killed. Run: python3 -I mutants-tid.py"""
import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
R, C = "tid-remote.sh", "connect-tid.sh"
MUTANTS = [
    ("cand-wander", R, "canary-absent",
     'CANDIDATES="GENIE-Generator/src/Framework/Utils/TuneId.h ',
     'CANDIDATES="GENIE-Generator/src/Framework/Utils/Other/TuneId.h GENIE-Generator/src/Framework/Utils/TuneId.h '),
    ("no-hpin-check", R, "mismatch-h", '[ "$h" = "$H_PIN" ] || hbad=1', 'true'),
    ("no-cpin-check", R, "mismatch-cxx", '[ "$h" = "$C_PIN" ] || cbad=1', 'true'),
    ("partial-ok", R, "cxx-partial",
     'if [ "$withcxx" -eq 1 ] && [ "$nocxx" -eq 1 ]; then verdict FAIL CXX-PARTIAL; fi\n', ''),
    ("flavour-unchecked", R, "missing-flavour",
     '  timeout "$T" test -d "$G/$f" 2>/dev/null || verdict FAIL FLAVOURS\n', ''),
    ("nocand-ok", R, "no-candidate", '[ "$nocand" -eq 0 ] || verdict FAIL NO-CANDIDATE\n', ''),
    ("hash-error-unchecked", R, "stuck-hash",
     '    h=$(timeout "$T" sha256sum "$p" 2>/dev/null | cut -c1-64) || verdict FAIL HASH-ERROR\n'
     '    case "$h" in ""|*[!0-9a-f]*) verdict FAIL HASH-ERROR ;; esac\n'
     '    [ "${#h}" -eq 64 ] || verdict FAIL HASH-ERROR\n',
     '    h=$(timeout "$T" sha256sum "$p" 2>/dev/null | cut -c1-64)\n'),
    ("pin-literal", R, "pin-literals", "H_PIN=61e3704d", "H_PIN=71e3704d"),
    ("no-end", R, "pass", 'verdict() { say "VERDICT $1 $2"; say "END"; exit 0; }',
     'verdict() { say "VERDICT $1 $2"; exit 0; }'),
    ("wall-no-kill", C, "term-ignored-escalates-to-kill",
     '      if kill -0 "$SPID" 2>/dev/null; then\n'
     '        kill -KILL "$SPID" 2>/dev/null && echo "wall-kill kill $(date -u +%FT%TZ) after 10s more" >> "$OUT/connect.log"\n'
     '      fi\n', ''),
    ("no-closed-check", C, "off-list-line", 'if [ "$off" -eq 0 ]; then CL=PASS; else CL=FAIL; fi', 'CL=PASS'),
    ("echo-go", C, "go-mismatch", '[ "$GO" = "$HAVE" ] || refuse GO-MISMATCH', '[ "$GO" = "$HAVE" ] || refuse "GO-MISMATCH $GO"'),
    ("no-ac", C, "no-ac", 'pmset -g batt 2>/dev/null | grep -q "AC Power" || refuse NO-AC\n', ''),
    ("env-unset-gone", C, "remote-command-unsets-test-env", "-u TID_TEST_ROOT ", ""),
    ("out-exists-ok", C, "out-exists", '[ ! -e "$OUT" ] || refuse OUT-EXISTS\n', ''),
    ("wait-notice", C, "stuck-remote", 'wait "$SPID" 2>/dev/null; RC=$?', 'wait "$SPID"; RC=$?'),
    ("timestamp-to-stdout", C, "timestamps-host-local-only",
     'echo "TID-EXIT rc=$RC end=$END closed-list=$CL verdict=$V err-bytes=$EB"',
     'echo "TID-EXIT rc=$RC end=$END closed-list=$CL verdict=$V err-bytes=$EB"; echo "utc $(date -u +%FT%TZ)"'),
    ("bound-unchecked", C, "bound-mismatch", '[ "$BOUND" = "$HAVE" ] || refuse BOUND-MISMATCH\n', ''),
    ("flavour-link-unchecked", R, "link-flavour", '  nolink "$G/$f"\n', ''),
    ("component-link-unchecked", R, "link-candidate",
     '      nolink "$d"                                   # test -L first: it never follows the link\n', ''),
    ("only-candidate-link-checked", R, "link-intermediate",
     '      nolink "$d"                                   # test -L first: it never follows the link\n',
     '      [ "$d" = "$p" ] && nolink "$d"\n'),
]
src = {f: (HERE / f).read_text() for f in (R, C, "harness-tid.sh")}
surv = err = 0
with tempfile.TemporaryDirectory() as td:
    for name, f, target, old, new in MUTANTS:
        if src[f].count(old) != 1:
            print(f"MUTANT {name}: ERROR (anchor count {src[f].count(old)} in {f})"); err += 1; continue
        d = Path(td) / name
        d.mkdir()
        files = dict(src)
        files[f] = files[f].replace(old, new)
        bound = hashlib.sha256(files[R].encode()).hexdigest()
        files[C], n = re.subn(r"^BOUND=[0-9a-f]{64}$", f"BOUND={bound}", files[C], flags=re.M)
        if n != 1:
            print(f"MUTANT {name}: ERROR (BOUND rebind count {n})"); err += 1; continue
        for g, text in files.items():
            (d / g).write_text(text)
        r = subprocess.run(["/bin/bash", str(d / "harness-tid.sh")], capture_output=True, text=True,
                           env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "TID_PKG": str(d), "HOME": str(Path.home())})
        failed = re.findall(r"^CASE (\S+): FAIL", r.stdout, re.M)
        if target in failed:
            print(f"MUTANT {name}: KILLED by {target} ({len(failed) - 1} other failing cases)")
        else:
            print(f"MUTANT {name}: SURVIVED (target {target}; failing: {sorted(set(failed))})"); surv += 1
print(f"MUTANTS {len(MUTANTS)}; not killed by their target: {surv}; anchor errors: {err}")
sys.exit(1 if surv or err else 0)
