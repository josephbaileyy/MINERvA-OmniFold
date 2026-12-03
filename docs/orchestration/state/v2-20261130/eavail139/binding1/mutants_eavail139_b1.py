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
    ("STDOUT_ATIME_OFF", '    if body["atime_changed"] and not s.get("receipt"):', "    if False:"),
    ("RECEIPT_MISSING_OK", '        raise Refused(STOP, f"the receipt {path} is missing") from None', "        return None, {}"),
    ("RECEIPT_LINK_OK", "    if not stat_mod.S_ISREG(st.st_mode):\n        raise Refused(STOP, f\"the receipt {path} is not a regular file\")",
     "    if False:\n        pass"),
    ("RECEIPT_JSON_OFF", '            raise Refused(STOP, f"the receipt {path} is not JSON") from None', "            rec = {}"),
    ("RECEIPT_ATIME_LIST_OFF", '    if rec.get("atime_changed") != [m["path"] for m in moved]:', "    if False:"),
    ("RECEIPT_NO_READS_OK", "    if not isinstance(reads, list) or not reads:", "    if not isinstance(reads, list):"),
    ("READ_ATIME_TRUE_OK", '        raise Refused(STOP, f"the receipt {path}: a read\'s atime_changed is "',
     '        continue\n        raise Refused(STOP, f"the receipt {path}: a read\'s atime_changed is "'),
    ("READ_ATIME_NONE_OK", '        if isinstance(r, dict) and r.get("atime_changed") is False:',
     '        if isinstance(r, dict) and not r.get("atime_changed"):'),
    ("VF_PRINTED_OFF", "if not isinstance(body.get(out_field), str) or rec.get(out_field) != body.get(out_field):",
     "if False:"),
    ("VF_CONSUMER_SHA_OFF", 'if sha256_nofollow(prev["receipt"]) != prev["receipt_sha256"]:', "if False:"),
    ("VG_OUT_OFF", 'if prev["record"].get(field) != dep["out"]:', "if False:"),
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
    ("PINS_NOT_WRITTEN", '        write_new(s["pins_file"], json.dumps(pins, indent=1, sort_keys=True) + "\\n")', "        pass"),
    ("WRITE_FOLLOWS_LINKS", "    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)\n    with os.fdopen(fd, \"w\") as f:",
     "    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)\n    with os.fdopen(fd, \"w\") as f:"),
    ("RESULT_ON_STOP", "    if code == OK:\n        names", "    if True:\n        names"),
    ("OPENS_A_PROTECTED_PATH", "            r = lstat_row(p)\n", "            r = lstat_row(p)\n            if os.path.isfile(p):\n                os.close(os.open(p, os.O_RDONLY))\n"),
    # amendment 2 (the director, 12-02): the declared-ROOT-input atime exemption, each killed by a TestRootAtime case
    ("STDOUT_RECEIPT_MISMATCH_OFF", '        if body["atime_changed"] != rec["atime_changed"]:', "        if False:"),
    ("ROOT_EXEMPT_PROTECTED", '    if any(p == q or p.startswith(q.rstrip("/") + "/") for q in cfg["protected"]):     # a protected path or under one\n        return False',
     "    if False:\n        return False"),
    ("ROOT_EXEMPT_UNDER_PROTECTED_DIR", 'if any(p == q or p.startswith(q.rstrip("/") + "/") for q in cfg["protected"]):',
     'if any(p == q for q in cfg["protected"]):'),
    ("ROOT_UNDER_DIR_NO_SLASH", 'if any(p == q or p.startswith(q.rstrip("/") + "/") for q in cfg["protected"]):',
     'if any(p == q or p.startswith(q.rstrip("/")) for q in cfg["protected"]):'),
    ("ROOT_EXEMPT_BY_BASENAME", '    if not isinstance(p, str) or p not in cfg["root_unprotected_inputs"]:',
     '    if not isinstance(p, str) or os.path.basename(p) not in [os.path.basename(x) for x in cfg["root_unprotected_inputs"]]:'),
    ("ROOT_EXEMPT_BY_PREFIX", '    if not isinstance(p, str) or p not in cfg["root_unprotected_inputs"]:',
     '    if not isinstance(p, str) or not any(p.startswith(x) for x in cfg["root_unprotected_inputs"]):'),
    ("ROOT_OPENER_IGNORED", '    if r.get("opener") != cfg["root_opener"]:\n        return False', "    if False:\n        return False"),
    ("ROOT_GUARDED_IGNORED", "    return all(k in b and k in a and b[k] == a[k] for k in GUARDED)", "    return True"),
    ("ROOT_GUARDED_DROPS_DEV", 'GUARDED = ("mtime_ns", "ctime_ns", "size", "ino", "dev")', 'GUARDED = ("mtime_ns", "ctime_ns", "size", "ino")'),
    ("ROOT_RECORD_DROPPED", '            log[-1]["root_atime_moved"] = moved\n', "            pass\n"),
    ("ROOT_RECORD_NOT_PRINTED", '                print(f"[b1] {s[\'name\']}: ROOT input atime moved', '                0 and print(f"[b1] {s[\'name\']}: ROOT input atime moved'),
    ("ROOT_CONFIG_KEYS_UNCHECKED", '        if not (isinstance(roots, list) and all(isinstance(x, str) and os.path.isabs(x) for x in roots)):',
     "        if False:"),
]


# Mutants of the connect script and of fill_connect.py (the director, 12-02, after the refused submit). Each runs on a
# copy pointed at by $EAVAIL139_B1_CONNECT or $EAVAIL139_B1_FILL, with the job copy unmutated. It is killed only if the
# named test is among the failures: (c) must kill the :122 revert, (b) the extra rewritten line.
CONNECT = HERE / "eavail139_b1_connect.sh"
FILL = HERE / "fill_connect.py"
MAKE_CONFIG = HERE / "make_config.py"
TARGETS = {"connect": (CONNECT, "EAVAIL139_B1_CONNECT"), "fill": (FILL, "EAVAIL139_B1_FILL"),
           "make_config": (MAKE_CONFIG, "EAVAIL139_B1_MAKE_CONFIG")}
RUNTIME_122 = '-e "s|__JOB_SHA__|$JOB_SHA|g" -e "s|__CONFIG_SHA__|$CONFIG_SHA|g" -e "s|__PL_SHA__|$PL_SHA|g"'


def sha_form_122(connect_text):
    """Line 122 as the 02:05Z fill left it: each runtime pattern replaced by the connect's own pinned value."""
    v = {k: re.findall(rf"^{k}_SHA=([0-9a-f]{{64}})$", connect_text, re.M) for k in ("JOB", "CONFIG", "PL")}
    assert all(len(x) == 1 for x in v.values()), v
    return " ".join(f'-e "s|{v[k][0]}|${k}_SHA|g"' for k in ("JOB", "CONFIG", "PL"))


def other_mutants():
    c = CONNECT.read_text()
    return [
        ("connect", "CONNECT_122_SHA_FORM", RUNTIME_122, sha_form_122(c),
         "test_the_runtime_sed_fills_the_real_bound_template_completely"),
        ("connect", "FILL_REWROTE_ANOTHER_LINE", "# cert check and a fresh cov2d ack.\n",
         "# cert check and a fresh cov2d ack. " + re.findall(r"^JOB_SHA=([0-9a-f]{64})$", c, re.M)[0] + "\n",
         "test_the_connect_is_its_template_plus_exactly_the_four_pins"),
        # the 2026-12-03 rc 7 (the director's ruling): the fetch gate's QOS set
        ("connect", "QOS_GATE_EXACT_REGULAR", 'rows[0][6] in ("regular", "regular_1")', 'rows[0][6] == "regular"',
         "test_the_fetch_gate_accepts_the_recorded_regular_1_row"),
        ("connect", "QOS_GATE_PREFIX", 'rows[0][6] in ("regular", "regular_1")', 'rows[0][6].startswith("regular")',
         "test_the_fetch_gate_refuses_regular_2"),
        ("fill", "FILL_GLOBAL_REPLACE", '        lines[i] = f"{k}_SHA={values[k]}"',
         '        lines = [ln.replace(f"__{k}_SHA__", values[k]) for ln in lines]',
         "test_the_fill_tool_rewrites_only_the_four_assignment_lines"),
        ("fill", "CHECK_IGNORES_OTHER_LINES", "        elif a != b:", "        elif False:",
         "test_the_check_rejects_the_old_global_fill"),
        ("fill", "SLOTS_ALLOW_EXTRA_PLACEHOLDERS", "        if total != allowed:", "        if False:",
         "test_the_fill_tool_refuses_a_placeholder_outside_its_allowed_lines"),
        ("make_config", "MAKE_CONFIG_CLASH_EXACT_ONLY",
         '    return sorted(p for p in paths if any(p == q or p.startswith(q.rstrip("/") + "/") for q in prot))',
         "    return sorted(p for p in paths if p in prot)", "test_a_path_under_a_protected_directory_clashes"),
        ("make_config", "MAKE_CONFIG_CLASH_NO_SLASH",
         '    return sorted(p for p in paths if any(p == q or p.startswith(q.rstrip("/") + "/") for q in prot))',
         '    return sorted(p for p in paths if any(p == q or p.startswith(q.rstrip("/")) for q in prot))',
         "test_a_sibling_directory_does_not_clash"),
    ]


FAILED_NAME = re.compile(r"^(?:FAIL|ERROR): (test_\w+)", re.M)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(copy, extra=None):
    env = dict(os.environ, EAVAIL139_B1_JOB=str(copy), PYTHONDONTWRITEBYTECODE="1", **(extra or {}))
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
        copy.write_text(text)
        others = other_mutants()
        killed_other = 0
        for target, name, old, new, need in others:
            src, var = TARGETS[target]
            ttext = src.read_text()
            n = ttext.count(old)
            if n != 1:
                v, why, failed = "INVALID", f"anchor occurs {n} times", []
            else:
                mcopy = Path(td) / src.name
                mcopy.write_text(ttext.replace(old, new, 1))
                if target in ("fill", "make_config"):
                    try:
                        compile(mcopy.read_text(), str(mcopy), "exec")
                    except SyntaxError as e:
                        v, why, failed = "INVALID", f"does not compile: {e}", []
                        rec["mutants"].append({"name": name, "target": target, "verdict": v, "why": why})
                        print(f"{name}: {v} ({why})", flush=True)
                        continue
                rc, output = run(copy, {var: str(mcopy)})
                failed = sorted(set(FAILED_NAME.findall(output)))
                b = BROKEN.search(output)
                if rc == 0:
                    v, why = "SURVIVED", "every test passed"
                elif b:
                    v, why = "INVALID", f"the output names {b.group(0)}"
                elif need not in failed:
                    v, why = "SURVIVED", f"{need} did not fail (failed: {failed})"
                else:
                    v, why = "killed", f"by {need}; failed: {failed}"
                mcopy.unlink()
            killed_other += v == "killed"
            rec["mutants"].append({"name": name, "target": target, "verdict": v, "why": why, "required": need,
                                   "failed": failed})
            print(f"{name} [{target}]: {v} ({why})", flush=True)
        killed += killed_other
        pold = '    if "//" in p:'
        assert text.count(pold) == 1
        copy.write_text(text.replace(pold, "    if undefined_name_probe:", 1))
        prc, pout = run(copy)
        rec["broken_probe"] = {"rc": prc, "detected": bool(BROKEN.search(pout))}
        print(f"broken probe: rc {prc}, NameError detected {rec['broken_probe']['detected']}")
    if sha(SRC) != src_sha:
        rec["source_changed"] = True
    rec.update(killed=killed, total=len(MUTANTS) + len(others), connect_sha256=sha(CONNECT), fill_sha256=sha(FILL),
               make_config_sha256=sha(MAKE_CONFIG))
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"{killed}/{rec['total']} killed; control rc {rec['control']['rc']}")
    return 0 if (killed == rec["total"] and rec["broken_probe"]["detected"] and not rec.get("source_changed")) else 1


if __name__ == "__main__":
    sys.exit(main())
