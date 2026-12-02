#!/usr/bin/env python3
"""Mutants of eavail139_b1_job.py: one per pre-flight condition and per STOP trigger (the director, 12-02).

Each mutant is applied to a COPY in a temporary directory (the source is never written), and the harness
test_eavail139_b1_job.py runs against that copy through $EAVAIL139_B1_JOB. A mutant counts as killed only if all of
these hold:
- its anchor occurs exactly once;
- the copy compiles;
- unittest exits non-zero with "FAILED (" in its output;
- no line starts with a broken-class name (NameError, ImportError, ...).
The control (the unmutated copy) must pass first, and a probe that raises NameError must be detected as broken.

Usage: mutants_eavail139_b1.py OUT.json      exit 0 only if the control passes and every mutant is killed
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
SRC = HERE / "eavail139_b1_job.py"
TESTS = HERE / "test_eavail139_b1_job.py"
BROKEN = re.compile(r"^(NameError|UnboundLocalError|ImportError|ModuleNotFoundError|SyntaxError|IndentationError)\b",
                    re.M)

MUTANTS = [
    # pre-flight
    ("P8_VERSION_OFF", 'if platform.python_version() != cfg["python_version"]:', "if False:"),
    ("P8_INTERPRETER_OFF", 'if os.path.realpath(sys.executable) != os.path.realpath(cfg["python"]):', "if False:"),
    ("P5_SLURM_OFF", 'if not env.get("SLURM_JOB_ID"):', "if False:"),
    ("P5_HOST_OFF", 'if not host.startswith(cfg["compute_host_prefix"]):', "if False:"),
    ("P1_SYMLINK_OFF", 'if r.get("type") == "link":', "if False:"),
    ("P1_LSTAT_ERROR_SWALLOWED", '            raise Refused(PREFLIGHT, f"P1 protected {p}: lstat failed ({e})") from None',
     "            continue"),
    ("P7_OFF", 'if r.get("type") == "file" and under(cfg["ns"], os.path.dirname(p)):', "if False:"),
    ("P6_SHA_OFF", 'if sha256_nofollow(pl) != cfg["protected_list_sha256"]:', "if False:"),
    ("P6_NAMES_OFF", 'if listed != cfg["protected"]:', "if False:"),
    ("P3_NLINK_OFF", 'if not stat_mod.S_ISREG(st.st_mode) or st.st_nlink != 1:', "if not stat_mod.S_ISREG(st.st_mode):"),
    ("P3_SHA_OFF", '        if sha256_nofollow(p) != want:', "        if False:"),
    ("P2_ABS_OFF", 'if not isinstance(p, str) or not os.path.isabs(p):', "if not isinstance(p, str):"),
    ("P2_DOUBLE_SLASH_OFF", '    if "//" in p:', "    if False:"),
    ("P2_REALPATH_OFF", '    if os.path.realpath(p) != p:', "    if False:"),
    ("P2_INPUTS_UNCHECKED", '            canonical(p, f"{s[\'name\']} input")', "            pass"),
    ("P4_PSCRATCH_OFF", "if not under(ns, cfg[\"pscratch_root\"]):", "if False:"),
    ("P4_OUT_UNDER_NS_OFF", "if not under(out, ns):", "if False:"),
    ("P4_OUT_EMPTY_OFF", "if os.listdir(out):", "if False:"),
    ("P4_OUTPUT_UNDER_OUT_OFF", "            if not under(p, out):", "            if False:"),
    ("P4_OUTPUT_EXISTS_OFF", "            if os.path.lexists(p):", "            if False:"),
    ("P4_RECEIPT_UNDER_OUT_OFF", 'if not under(s["receipt"], out):', "if False:"),
    ("PREFLIGHT_SKIPPED", "        rows = preflight(cfg, env, host)", "        rows = []"),
    # stops
    ("EXIT5_NOT_ROUTED", "    if rc == 5:", "    if rc == 55:"),
    ("EXIT5_LINES_DROPPED", 'if x.startswith("[LEFT-IN-PLACE]") or x.startswith("[COV2D]")]',
     'if x.startswith("[COV2D]")]'),
    ("EXIT1_NOT_LISTED", "    if rc == 1:", "    if rc == 11:"),
    ("ATIME_LINE_IGNORED", '    if atime:\n        raise Refused(STOP, f"{s[\'name\']}: " + " | ".join(atime))',
     "    if False:\n        pass"),
    ("RC_IGNORED", "    if rc != 0:\n        raise Refused(STOP, f\"{s['name']}: the tool exited {rc}",
     "    if False:\n        raise Refused(STOP, f\"{s['name']}: the tool exited {rc}"),
    ("STDOUT_JSON_OFF", "        body = json.loads(sout)\n    except ValueError:\n        raise Refused(STOP",
     "        body = json.loads(sout)\n    except ValueError:\n        body = {\"atime_changed\": []}\n    if 0:\n        raise Refused(STOP"),
    ("STDOUT_ATIME_OFF", 'if not isinstance(body, dict) or body.get("atime_changed") != []:', "if not isinstance(body, dict):"),
    ("RECEIPT_MISSING_OK", '        raise Refused(STOP, f"the receipt {path} is missing") from None', "        return None, {}"),
    ("RECEIPT_LINK_OK", "    if not stat_mod.S_ISREG(st.st_mode):\n        raise Refused(STOP, f\"the receipt {path} is not a regular file\")",
     "    if False:\n        pass"),
    ("RECEIPT_JSON_OFF", '            raise Refused(STOP, f"the receipt {path} is not JSON") from None', "            rec = {}"),
    ("RECEIPT_ATIME_LIST_OFF", 'if not isinstance(rec, dict) or rec.get("atime_changed") != []:', "if not isinstance(rec, dict):"),
    ("RECEIPT_NO_READS_OK", "    if not isinstance(reads, list) or not reads:", "    if not isinstance(reads, list):"),
    ("READ_ATIME_TRUE_OK", 'if not isinstance(r, dict) or r.get("atime_changed") is not False:',
     'if not isinstance(r, dict) or r.get("atime_changed") is True and False:'),
    ("READ_ATIME_NONE_OK", 'if not isinstance(r, dict) or r.get("atime_changed") is not False:',
     'if not isinstance(r, dict) or r.get("atime_changed") is True:'),
    ("VF_PRINTED_OFF", "if not isinstance(body.get(out_field), str) or rec.get(out_field) != body.get(out_field):",
     "if False:"),
    ("VF_CONSUMER_SHA_OFF", 'if sha256_nofollow(prev["receipt"]) != prev["receipt_sha256"]:', "if False:"),
    ("VG_OUT_OFF", 'if prev["record"].get("out") != dep["out"]:', "if False:"),
    ("PRODUCER_MISSING_OK", '            raise Refused(STOP, f"{s[\'name\']}: needs {dep[\'step\']}\'s receipt, which no clean step produced")',
     "            continue"),
    ("PIN_FROM_STEP_NOT_SHA_CHECKED", 'if not (isinstance(got, str) and len(got) == 64 and all(c in "0123456789abcdef" for c in got)):',
     "if False:"),
    ("PIN_FROM_STEP_NOT_CONSUMED_OK", 'if prev is None or v["from_step"] not in [d["step"] for d in s.get("consumes", [])]:',
     "if prev is None:"),
    ("PIN_FROM_STEP_LEFT_UNRESOLVED", "                v = got\n", ""),
    ("VG_FIELD_IGNORED", '        field = dep.get("field", "out")', '        field = "out"'),
    ("NOT_STOPPED_AFTER_STEP", "            run_step(cfg, s, produced, log)",
     "            try:\n                run_step(cfg, s, produced, log)\n            except Refused:\n                pass"),
    ("PINS_NOT_WRITTEN", '        write_new(s["pins_file"], json.dumps(s["pins"], indent=1, sort_keys=True) + "\\n")', "        pass"),
    ("WRITE_FOLLOWS_LINKS", "    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)\n    with os.fdopen(fd, \"w\") as f:",
     "    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)\n    with os.fdopen(fd, \"w\") as f:"),
    ("RESULT_ON_STOP", "    if code == OK:\n        names", "    if True:\n        names"),
    ("OPENS_A_PROTECTED_PATH", "            r = lstat_row(p)\n", "            r = lstat_row(p)\n            if os.path.isfile(p):\n                os.close(os.open(p, os.O_RDONLY))\n"),
]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(copy):
    env = dict(os.environ, EAVAIL139_B1_JOB=str(copy), PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, str(TESTS)], capture_output=True, text=True, env=env, cwd=str(copy.parent))
    return r.returncode, r.stdout + r.stderr


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    out = Path(argv[0])
    if out.exists() or out.is_symlink():
        print(f"refusing to overwrite {out}", file=sys.stderr)
        return 2
    text, src_sha = SRC.read_text(), sha(SRC)
    rec = {"schema": "eavail139-b1-mutation/1", "job_sha256": src_sha, "tests_sha256": sha(TESTS),
           "harness_sha256": sha(Path(__file__)), "mutants": []}
    with tempfile.TemporaryDirectory(prefix="eavail139-b1-mut-") as td:
        copy = Path(td) / "eavail139_b1_job.py"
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
        pold = '    if "//" in p:'
        assert text.count(pold) == 1
        copy.write_text(text.replace(pold, "    if undefined_name_probe:", 1))
        prc, pout = run(copy)
        rec["broken_probe"] = {"rc": prc, "detected": bool(BROKEN.search(pout))}
        print(f"broken probe: rc {prc}, NameError detected {rec['broken_probe']['detected']}")
    if sha(SRC) != src_sha:
        rec["source_changed"] = True
    rec.update(killed=killed, total=len(MUTANTS))
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"{killed}/{len(MUTANTS)} killed; control rc {rec['control']['rc']}")
    return 0 if (killed == len(MUTANTS) and rec["broken_probe"]["detected"] and not rec.get("source_changed")) else 1


if __name__ == "__main__":
    sys.exit(main())
