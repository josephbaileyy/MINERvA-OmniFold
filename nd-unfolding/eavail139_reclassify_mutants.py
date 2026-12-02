#!/usr/bin/env python3
"""Mutants of eavail139_reclassify.py: at least one per rule. Each must be killed by test_eavail139_reclassify.py.

Each mutant is applied to a COPY in a temporary directory (the source is never written). The tests then run against
that copy through $EAVAIL139_RECLASSIFY. A mutant counts as killed only if:
- its anchor occurs exactly once;
- the copy compiles;
- unittest exits non-zero with "FAILED (" in its output;
- no broken-class name (NameError, ImportError, ...) appears.
The control (the unmutated copy) must pass first. A probe that raises NameError must be detected as broken.

Usage: eavail139_reclassify_mutants.py <out.json>     exit 0 only if the control passes and every mutant is killed
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "eavail139_reclassify.py"
TESTS = HERE / "tests" / "test_eavail139_reclassify.py"
# a raised broken-class exception: a traceback line that starts with its name (the tests' own BROKEN-why fixture
# string, shown in an assertion diff, does not start a line)
BROKEN = re.compile(r"^(NameError|UnboundLocalError|ImportError|ModuleNotFoundError|SyntaxError|IndentationError)\b",
                    re.M)

MUTANTS = [
    # rule 1
    ("R1_KILLED_NOT_KEPT", '    if v == "killed":\n        out["rule"] = 1',
     '    if v == "killed":\n        v = "INVALID"\n        out["rule"] = 1'),
    # rule 2
    ("R2_PREFIX_MATCH", 'elif v == "INVALID" and why == WHY_NO_CASE:',
     'elif v == "INVALID" and str(why).startswith(WHY_NO_CASE[:40]):'),
    ("R2_CONTAINS_MATCH", 'elif v == "INVALID" and why == WHY_NO_CASE:',
     'elif v == "INVALID" and WHY_NO_CASE[1:-1] in str(why):'),
    ("R2_ANY_FILE", 'f.get("kind") in KINDS and _named(f, m.get("tests", []))', 'f.get("kind") in KINDS'),
    ("R2_ANY_KIND", 'f.get("kind") in KINDS and _named(f, m.get("tests", []))', '_named(f, m.get("tests", []))'),
    ("R2_ERROR_NOT_COUNTED", 'KINDS = ("failure", "error")', 'KINDS = ("failure",)'),
    ("R2_KIND_NOT_RECORDED", '            out["kill_kind"], out["kill_type"] = named[0]["kind"], named[0]["type"]\n',
     ""),
    ("R2_STEM_SUBSTRING", 'return any(st in str(fail.get("classname", "")).split(".") for st in stems)',
     'return any(st[:8] in str(fail.get("classname", "")) for st in stems)'),
    # rule 3
    ("R3_OTHER_INVALID_KILLED", '    elif v == "INVALID":\n        out["rule"] = 3',
     '    elif v == "INVALID":\n        v = "killed"\n        out["rule"] = 3'),
    ("R3_NOT_LISTED", 'for m in new if m["verdict"] == "INVALID"]', 'for m in new if m["verdict"] == "NONE"]'),
    # rule 4
    ("R4_SURVIVED_KILLED", '    elif v == "SURVIVED":\n        out["rule"] = 4',
     '    elif v == "SURVIVED":\n        v = "killed"\n        out["rule"] = 4'),
    ("R4_NOT_A_FINDING", '"findings": [m["name"] for m in new if m["verdict"] == "SURVIVED"]', '"findings": []'),
    # record-level terms
    ("ORIGINAL_NOT_KEPT", 'out["original_verdict"], out["original_why"] = v, why',
     'out["original_verdict"], out["original_why"] = None, None'),
    ("CONTROL_IGNORED", 'control_clean = rec.get("control", {}).get("rc") == 0', "control_clean = True"),
    ("WORK_CLEAN_IGNORED", 'work_clean = rec.get("work_clean_after") is True', "work_clean = True"),
    ("BINDS_IGNORES_INVALID", 'count["killed"] == len(new) and len(new) > 0', "len(new) > 0"),
    ("RUNNER_SHA_UNCHECKED", 'if rec.get("runner_sha256") != RUNNER_SHA256:', "if False:"),
    ("SCHEMA_UNCHECKED", 'if rec.get("schema") != SCHEMA_IN:', "if False:"),
    ("KILL_RULE_UNCHECKED", 'if rec.get("kill_rule") != KILL_RULE_IN:', "if False:"),
    ("TOTAL_UNCHECKED", 'if rec["total"] != len(ms):', "if False:"),
    ("DUPLICATES_ALLOWED", "if len(set(names)) != len(names):", "if False:"),
    ("UNKNOWN_VERDICT_PASSES", '        raise Refused(f"mutant {m.get(\'name\')!r}: no verdict',
     '        return out\n        raise Refused(f"mutant {m.get(\'name\')!r}: no verdict'),
    ("OVERWRITE_ALLOWED", "if dst.exists() or dst.is_symlink():", "if dst.exists():"),
    ("EXIT_0_ALWAYS", 'return 0 if out["binds_without_ruling"] else 1', "return 0"),
    ("INPUT_SHA_WRONG", 'out["input_sha256"] = hashlib.sha256(data).hexdigest()',
     'out["input_sha256"] = hashlib.sha256(data + b"x").hexdigest()'),
]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(copy):
    env = dict(os.environ, EAVAIL139_RECLASSIFY=str(copy), PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, str(TESTS)], capture_output=True, text=True, env=env,
                       cwd=str(copy.parent))
    return r.returncode, r.stdout + r.stderr


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    out = Path(argv[0])
    if out.exists() or out.is_symlink():
        print(f"refusing to overwrite {out}", file=sys.stderr)
        return 2
    text, src_sha = SRC.read_text(), sha(SRC)
    rec = {"schema": "eavail139-reclassify-mutation/1", "reclassifier_sha256": src_sha, "tests_sha256": sha(TESTS),
           "harness_sha256": sha(Path(__file__)), "mutants": []}
    with tempfile.TemporaryDirectory(prefix="eavail139-reclass-mut-") as td:
        copy = Path(td) / "eavail139_reclassify.py"
        copy.write_text(text)
        rc, output = run(copy)
        rec["control"] = {"rc": rc, "tail": output[-600:]}
        if rc != 0:
            out.write_text(json.dumps(rec, indent=1) + "\n")
            print("control failed", file=sys.stderr)
            return 3
        killed = 0
        for name, old, new in MUTANTS:
            n = text.count(old)
            if n != 1:
                v, why = "INVALID", f"anchor occurs {n} times"
            else:
                mt = text.replace(old, new, 1)
                copy.write_text(mt)
                try:
                    compile(mt, str(copy), "exec")
                except SyntaxError as e:
                    v, why = "INVALID", f"does not compile: {e}"
                else:
                    rc, output = run(copy)
                    b = BROKEN.search(output)
                    if rc == 0:
                        v, why = "SURVIVED", "every test passed"
                    elif b:
                        v, why = "INVALID", f"the output names {b.group(0)}"
                    elif "FAILED (" not in output:
                        v, why = "INVALID", "non-zero exit with no FAILED line"
                    else:
                        v, why = "killed", output.strip().splitlines()[-1]
            killed += v == "killed"
            rec["mutants"].append({"name": name, "verdict": v, "why": why})
            print(f"{name}: {v} ({why})", flush=True)
        # the broken check's own probe: a mutant that raises NameError must classify INVALID, not killed
        pold = 'control_clean = rec.get("control", {}).get("rc") == 0'
        assert text.count(pold) == 1
        copy.write_text(text.replace(pold, "control_clean = undefined_name_probe == 0", 1))
        prc, pout = run(copy)
        rec["broken_probe"] = {"rc": prc, "detected": bool(BROKEN.search(pout))}
        print(f"broken probe: rc {prc}, NameError detected {rec['broken_probe']['detected']}")
        copy.write_text(text)
    if sha(SRC) != src_sha:
        rec["source_changed"] = True
    rec.update(killed=killed, total=len(MUTANTS))
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"{killed}/{len(MUTANTS)} killed; control rc {rec['control']['rc']}")
    return 0 if (killed == len(MUTANTS) and rec["broken_probe"]["detected"] and not rec.get("source_changed")) else 1


if __name__ == "__main__":
    sys.exit(main())
