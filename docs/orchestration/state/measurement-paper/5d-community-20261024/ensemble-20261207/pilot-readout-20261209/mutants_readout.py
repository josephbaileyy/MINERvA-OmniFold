"""Mutants of readout_pilot.py, pilot_rerun.sh and connect_rerun.sh that their tests must kill. Each runs on a MIRROR in a temp dir (never the live
tree): a baseline first, which must pass, then one single-string replacement per mutant, each applied exactly once.

    python3 -B mutants_readout.py      # writes mutants-readout.txt beside this file
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent / "pilot-20261208"
READOUT_MUTANTS = [
    ("R1 C-F float32 16-cell bound widened", '"float32": 1e-9, "float64": 1e-14}', '"float32": 1e-8, "float64": 1e-14}'),
    ("R2 C-F float64 fine bound widened", '"float32": 1e-6, "float64": 1e-12}', '"float32": 1e-6, "float64": 1e-11}'),
    ("R3 C-FLOW bound widened", "FLOW = 1e-12", "FLOW = 1e-11"),
    ("R4 C-UNION bound widened", "UNION = 1e-12", "UNION = 1e-11"),
    ("R5 meta None read as equal", 'res.get("meta_equal_minus_per_run") is True\n',
     'res.get("meta_equal_minus_per_run") is not False\n'),
    ("R6 rerun reference sha ignored", 'ok_s = res.get("saved_sha256") == want_ref_sha', "ok_s = True"),
    ("R7 rerun path fields ignored", 'ok_p = all(v.get("pass") is True for v in paths.values())', "ok_p = True"),
    ("R8 m5-m7 C-UNION (b) read as PASS", 'g["C-UNION (b)"] = not_run("declared gap', 'g["C-UNION (b)"] = gate(True, "'),
    ("R9 C-DRIFT packing unchecked", "argv[:len(SRUN)] == SRUN and ", ""),
    ("R10 C-DRIFT GPU allocation unchecked", 'and "gres/gpu=4" in job.get("AllocTRES", "")\n', "\n"),
    ("R11 C-REPEAT same node accepted", "len(set(row.get(\"nodes\") or [])) == 2", "len(set(row.get(\"nodes\") or [])) >= 1"),
    ("R12 C-REPEAT bitwise not cross-checked", "            ok = False\n    return gate(ok, \"steps", "            pass\n    return gate(ok, \"steps"),
    ("R13 printed bytes not hashed", "hashlib.sha256(body).hexdigest() != digest", "False"),
    ("R14 SHA256SUMS vs MANIFEST ignored", " and not mism\n", "\n"),
    ("R15 LR stdout verdict ignored", 'and said == "PASS"\n', "\n"),
    ("R16 NOT-RUN outranks FAIL", 'return "FAIL" if "FAIL" in flat else "INCOMPLETE" if "NOT-RUN" in flat or not flat else "PASS"',
     'return "INCOMPLETE" if "NOT-RUN" in flat else "FAIL" if "FAIL" in flat else "PASS"'),
    ("R17 sacct state unchecked", 'sa.get(jobid[p], {}).get("State") == "COMPLETED" and ', ""),
    ("R18 truth controls skipped", 'truth = side is not None and side.get("n_truth_rows") is not None', "truth = False"),
    ("R19 precision rule threshold moved", 'le(v, F_16["float32"]) else "float64"', 'le(v, 1e-8) else "float64"'),
    ("R20 fetch end rc unchecked", 'and fetch["end"].endswith(" rc=0")\n', "\n"),
    ("R21 pass_all unchecked", 'and r.get("pass_all") is True for p', "for p"),
    ("R22 record rtol not compared", 'and f.get("rtol_16") == F_16[dtype] ', ""),
    ("R23 float64 C-SELF bitwise dropped", 'and (dtype != "float64" or s.get("xsec_bit_for_bit") is True)', ""),
    ("R24 C-KEY order unchecked", 'k.get("ordered_weights_equal") is True\n', "True\n"),
    ("R26 rerun inputs not cross-checked", "elif not rerun_inputs_ok(rerun, fetch, att, lr[att]):",
     "elif False and not rerun_inputs_ok(rerun, fetch, att, lr[att]):"),
    ("R25 a missing rerun row read as NOT-RUN", '                    elif rerun["rc"] != "0"',
     '                    elif row is None:\n                        g["C-RERUN"] = not_run("x")\n                    elif rerun["rc"] != "0"'),
    # KNOWN_ISSUES row 160: --out is published whole or not at all
    ("R27 --out overwrites an existing file", "        os.link(tmp, dest)\n", "        os.replace(tmp, dest)\n"),
    ("R28 the temp file is kept", "            os.unlink(tmp)\n", "            pass\n"),
    ("R29 a failed --out write escapes as a traceback", "    except OSError as exc:\n        print(f\"REFUSED: cannot write --out",
     "    except ValueError as exc:\n        print(f\"REFUSED: cannot write --out"),
    ("R30 --out written in place", "        with os.fdopen(fd, \"w\") as fh:\n            fh.write(text)\n        os.link(tmp, dest)\n",
     "        os.close(fd)\n        dest.write_text(text)\n"),
]
RERUN_MUTANTS = [
    ("P1 squeue skipped", "pilot_rerun.sh", 'squeue --me --start || fail "squeue rc $?"', "true"),
    ("P2 sacct without Eligible", "pilot_rerun.sh", "JobID,JobName,Submit,Eligible,Start", "JobID,JobName,Submit,Start"),
    ("P3 wrapper HEAD unchecked", "pilot_rerun.sh", '[ "$h" = "$M" ] && [ -z "$st" ] || stop', 'true || stop'),
    ("P4 wrapper digests unchecked", "pilot_rerun.sh", ') || stop "a wrapper file is not its M digest"', ") || true"),
    ("P5 a failed check not counted", "pilot_rerun.sh", '[ "$rc" -eq 0 ] || fail', 'true || fail'),
    ("P6 the repeat pass compared", "pilot_rerun.sh", "remade=$PW/main/$att", "remade=$PW/repeat/$att"),
    ("P7 PW/rerun reused", "pilot_rerun.sh", 'mkdir "$PW/rerun"', 'mkdir -p "$PW/rerun"'),
    ("P8 a missing reference skipped silently", "pilot_rerun.sh", '[ -f "$saved/$prod" ] || { fail', '[ -f "$saved/$prod" ] || { true'),
    ("P9 the .tape guard dropped", "pilot_rerun.sh", 'case "$remade/$saved/" in *"/.tape/"*) stop', 'case "$remade/$saved/" in *"/.nope/"*) stop'),
    ("P10 end line says rc=0", "pilot_rerun.sh", 'echo "end=$(date -u +%FT%TZ) rc=$RC"\nexit $RC', 'echo "end=$(date -u +%FT%TZ) rc=0"\nexit $RC'),
    ("P11 cached bytecode readable", "pilot_rerun.sh", '-I -B -X pycache_prefix="$NOPYC" -c "$LOADER"', '-I -B -c "$LOADER"'),
    ("P12 inputs not contained", "pilot_rerun.sh", 'contained "$x" || stop', 'true || stop'),
    ("P13 git may refresh the index", "pilot_rerun.sh", 'git -C "$W" --no-optional-locks status', 'git -C "$W" status'),
    ("P14 inputs not printed", "pilot_rerun.sh", 'echo "rerun-input $att remade=$rs saved=$ss"', 'true'),
    ("L1 window token unchecked", "connect_rerun.sh", '/usr/bin/grep -qx "token=$TOKEN" "$LOCK" ||', "true ||"),
    ("L2 cert gate dropped", "connect_rerun.sh", '[ "$left" -ge $(( WALL + 900 )) ] ||', "true ||"),
    ("L3 AC gate dropped", "connect_rerun.sh", "case \"$batt\" in \"Now drawing from 'AC Power'\"*) ;;", "case \"$batt\" in *) ;;"),
    ("L4 snapshot not checked", "connect_rerun.sh", '[ "${s%% *}" = "$3" ] ||', "true ||"),
    ("L5 launcher self-hash unchecked", "connect_rerun.sh", '[ "${l%% *}" = "$GOSHA" ] ||', "true ||"),
    ("L6 remote command changed", "connect_rerun.sh", 'RCMD="exec timeout -k 10 600 nice -n 19 bash -s rerun"', 'RCMD="bash -s rerun"'),
]
MUTANTS = ([(n, "readout_pilot.py", o, w) for n, o, w in READOUT_MUTANTS] + RERUN_MUTANTS)
TESTS = {"readout_pilot.py": "test_readout.py", "pilot_rerun.sh": "test_rerun.py", "connect_rerun.sh": "test_rerun.py"}


def repin(d: Path):
    """After a pilot_rerun.sh mutant, re-pin it in connect_rerun.sh (as a real edit would), so that only behaviour
    can kill the mutant, not the pin test."""
    import hashlib
    import re
    c = d / "connect_rerun.sh"
    pin = hashlib.sha256((d / "pilot_rerun.sh").read_bytes()).hexdigest()
    c.write_text(re.sub(r"^SR_SHA=[0-9a-f]{64}$", f"SR_SHA={pin}", c.read_text(), count=1, flags=re.M))


def mirror(tmp: Path) -> Path:
    root = tmp / "ensemble-20261207"
    (root / "pilot-20261208").mkdir(parents=True)
    shutil.copytree(PILOT / "tables", root / "pilot-20261208" / "tables")
    shutil.copy2(PILOT / "pilot_fetch.sh", root / "pilot-20261208" / "pilot_fetch.sh")
    dst = root / "pilot-readout-20261209"
    dst.mkdir()
    for name in ("readout_pilot.py", "test_readout.py", "pilot_rerun.sh", "connect_rerun.sh", "test_rerun.py"):
        shutil.copy2(HERE / name, dst / name)
    return dst


REPO = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True,
                           check=True).stdout.strip())


def run_tests(d: Path, test: str) -> tuple[int, str]:
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "RERUN_TEST_REPO": str(REPO)}
    p = subprocess.run(["nice", "-n", "19", sys.executable, "-B", test], cwd=d, env=env,
                       stdin=subprocess.DEVNULL, capture_output=True, text=True)
    tail = [l for l in p.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:", "Ran ", "OK", "FAILED"))]
    return p.returncode, "; ".join(tail)


def main() -> int:
    if sys.platform != "darwin":   # test_rerun.Launcher skips off macOS, so the L mutants could not be killed (D02)
        print("REFUSED: run mutants_readout.py on macOS; test_rerun.Launcher (connect_rerun.sh) runs only there")
        return 2
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True, text=True).stdout.strip()
    lines = [f"# mutants of readout_pilot.py, pilot_rerun.sh and connect_rerun.sh at HEAD {head}, on a temp mirror"]
    with tempfile.TemporaryDirectory(prefix="mut-readout-") as t:
        d = mirror(Path(t))
        for test in sorted(set(TESTS.values())):
            rc, why = run_tests(d, test)
            lines.append(f"baseline {test} rc={rc} {why}")
            if rc != 0:
                print("\n".join(lines))
                return 2
        orig = {f: (d / f).read_text() for f in TESTS}
        bad = 0
        for name, target, old, new in MUTANTS:
            src = orig[target]
            if src.count(old) != 1:
                lines.append(f"UNAPPLIED {name}: the old string occurs {src.count(old)} times")
                bad += 1
                continue
            (d / target).write_text(src.replace(old, new))
            if target == "pilot_rerun.sh":
                repin(d)
            rc, why = run_tests(d, TESTS[target])
            killed = rc != 0
            bad += not killed
            lines.append(f"{'KILLED' if killed else 'SURVIVED'} {name}: {why}")
            for f, text in orig.items():
                (d / f).write_text(text)
    lines.append(f"mutants={len(MUTANTS)} survived_or_unapplied={bad}")
    (HERE / "mutants-readout.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
