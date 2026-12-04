#!/usr/bin/env python3
"""Mutants of binding 2's driver (eavail139_b2_job.py) and C-EXACT tool (eavail139_cexact.py): one per pre-flight
condition, STOP trigger and fail-closed gate.

Each mutant is applied to a COPY of the whole binding2 directory in a temporary directory (the source is never
written), and the module's own test file runs against that copy. A mutant counts as killed only if:
- its anchor occurs exactly once in its target file;
- the mutated file compiles;
- the test run exits non-zero with "FAILED (" in its output;
- no line starts with a broken-class name (NameError, ImportError, ...).
The control (the unmutated copy) must pass first for each target.

Equivalent mutants left out, with the reason:
- the driver's "output already exists" pre-flight: every output must lie under out/ or stage/, and both must be empty
  (P4), so an existing output is always caught by the emptiness check first;
- C-EXACT's row count in the digest: the sorted matrix has a fixed width (7 float64 columns), so its byte length
  already encodes the row count.

Usage: mutants_eavail139_b2.py OUT.json      exit 0 only if every control passes and every mutant is killed
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BROKEN = re.compile(r"^(NameError|UnboundLocalError|ImportError|ModuleNotFoundError|SyntaxError|IndentationError)\b",
                    re.M)
TARGETS = {"job": ("eavail139_b2_job.py", "test_eavail139_b2_job.py"),
           "cexact": ("eavail139_cexact.py", "test_eavail139_cexact.py")}

MUTANTS = [
    # driver pre-flight
    ("job", "P5_SLURM_OFF", 'if not env.get("SLURM_JOB_ID"):', "if False:"),
    ("job", "P4_NS_RELATED_OFF", "if related(ns, p):                                     # cov2d condition 2: unrelated to the 36",
     "if False:"),
    ("job", "P2_UNKNOWN_KIND_OFF", 'if s.get("kind") not in KINDS:', "if False:"),
    ("job", "P4_STAGE_DIR_NONEMPTY_OFF", 'if os.listdir(d):', "if False:"),
    ("job", "P2_EXEMPT_OUTSIDE_STAGE_OFF", 'if not under(p, cfg["stage_dir"]):\n                raise Refused(PREFLIGHT, f"P2 {s[\'name\']} exempt ROOT input',
     'if False:\n                raise Refused(PREFLIGHT, f"P2 {s[\'name\']} exempt ROOT input'),
    ("job", "CONFIG_STAGE_SHA_HEX_OFF", 'if s.get("kind") == "stage" and not is_sha(s.get("sha256")):', "if False:"),
    # stage
    ("job", "STAGE_SHA_CHECK_OFF", "    if got != want:\n        st = os.lstat(dst)", "    if False:\n        st = os.lstat(dst)"),
    ("job", "STAGE_NO_EXCL", "fo = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)",
     "fo = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)"),
    # dump
    ("job", "DUMP_MISSING_FLAG_OFF", "    if miss:\n        raise Refused(STOP, f\"{s['name']}: argv lacks {miss}",
     "    if False:\n        raise Refused(STOP, f\"{s['name']}: argv lacks {miss}"),
    ("job", "DUMP_OUTSIDE_NS_OFF", "if not under(flags[f], cfg[\"ns\"]):", "if False:"),
    ("job", "DUMP_PRINTED_SHA_OFF", 'if not isinstance(body, dict) or body.get("npz_sha256") != got:', "if False:"),
    ("job", "DUMP_INPUT_CHANGED_OFF",
     'if not before[p].get("exists") or any(before[p].get(k) != after[p].get(k) for k in INPUT_GUARDED):', "if False:"),
    # cnull, bkgrec, unstage
    ("job", "CNULL_OFF", 'if got != s["expect_sha256"]:', "if False:"),
    ("job", "CNULL_PILOT_TEXT_OFF", 'extra = " PILOT C-NULL FAILED: STOP and report before any further staging (R2)" if cfg.get("pilot") else ""',
     'extra = ""'),
    ("job", "UNSTAGE_IDENTITY_OFF",
     "if not stat_mod.S_ISREG(st.st_mode) or (st.st_ino, st.st_dev, st.st_size, st.st_mtime_ns, st.st_ctime_ns) != want:",
     "if False:"),
    ("job", "UNSTAGE_OWNERSHIP_OFF", 'if rec is None or rec.get("staged") != s["path"]:', 'if False and rec is None:'),
    ("job", "BKG_KEYSET_OFF", 'if sorted(rec) != ["bkg_nd", "bkg_reco", "bkg_w", "meta"]:', "if False:"),
    ("job", "BKG_META_LINK_OFF", 'if not isinstance(meta, dict) or meta.get("npz_sha256") != sha256_nofollow(s["npz"]):', "if False:"),
    ("job", "STAGE_READBACK_OFF", "    if back != got:", "    if False:"),
    ("job", "STAGE_MTIME_NOT_CARRIED", "            os.utime(fo, ns=(time.time_ns(), src_st.st_mtime_ns))\n", ""),
    ("job", "DUMP_INPUT_NOT_PRODUCED_OFF", 'if os.path.realpath(p) != p or p not in produced_files:', "if False:"),
    ("job", "PREFLIGHT_OUT_OK_BYPASSED", "    out_ok = False                    # B1", "    out_ok = True                     # B1"),
    ("job", "STAGE_SRC_UNBOUND", 'if not (isinstance(src, str) and os.path.isabs(src) and "//" not in src', 'if False and not (isinstance(src, str) and os.path.isabs(src) and "//" not in src'),
    # tool steps
    ("job", "TOOL_RC_OFF", 'if rc not in s.get("ok_rc", [0]):', "if False:"),
    ("job", "TOOL_VERDICT_OFF", 'if s.get("require_verdict") and body.get("verdict") != s["require_verdict"]:', "if False:"),
    ("job", "EXEMPT_PATH_OFF", 'if not isinstance(p, str) or p not in s.get("exempt_root_inputs", []):',
     'if not isinstance(p, str):'),
    ("job", "EXEMPT_OPENER_OFF", 'if r.get("opener") != cfg["root_opener"]:', "if False:"),
    ("job", "MOVED_ATIME_ACCEPTED",
     'if isinstance(r, dict) and r.get("atime_changed") is True and exempt_root_read(cfg, s, r):',
     'if isinstance(r, dict) and r.get("atime_changed") is True:'),
    ("job", "PINS_FROM_STEP_UNCHECKED",
     'if prev is None or v["from_step"] not in [d["step"] for d in s.get("consumes", [])]:', "if False:"),
    # C-EXACT tool
    ("cexact", "CX_EVENT_KEY_OFF", "    if keys:\n        raise Refused", "    if False:\n        raise Refused"),
    ("cexact", "CX_MISSING_BRANCH_OFF", "    if miss:\n        raise Refused", "    if False:\n        raise Refused"),
    ("cexact", "CX_EMPTY_OFF", "    if m.shape[0] == 0:", "    if False:"),
    ("cexact", "CX_NO_SORT", "    s = np.ascontiguousarray(m[order]).astype(\"<f8\")", "    s = np.ascontiguousarray(m).astype(\"<f8\")"),
    ("cexact", "CX_NO_NAN_CANON", '    m[np.isnan(m)] = np.float64("nan")\n', ""),
    ("cexact", "CX_NO_NEGZERO", "    m = m + 0.0                                    # -0.0 + 0.0 == +0.0\n", ""),
    ("cexact", "CX_EXISTING_RECEIPT_OFF", "        if os.path.lexists(a.out):", "        if False:"),
    ("cexact", "CX_PIN_HEX_OFF", '        if not (len(a.cv_sha256) == 64 and all(c in "0123456789abcdef" for c in a.cv_sha256)):',
     "        if False:"),
    ("cexact", "CX_NOATIME_FALLBACK", '    if na is None:\n        raise Refused("O_NOATIME is not available on this platform; no fallback")',
     "    if na is None:\n        na = 0"),
]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(td, test):
    p = subprocess.run([sys.executable, "-B", test], cwd=td, capture_output=True, text=True, timeout=900)
    return p.returncode, p.stdout + p.stderr


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1:
        print(__doc__.splitlines()[-1], file=sys.stderr)
        return 2
    out = Path(argv[0])
    if out.exists() or out.is_symlink():
        print(f"refusing to overwrite {out}", file=sys.stderr)
        return 2
    rec = {"schema": "eavail139-b2-mutation/1", "harness_sha256": sha(Path(__file__)),
           "files": {f: sha(HERE / f) for t in TARGETS.values() for f in t}, "controls": {}, "mutants": []}
    ok = True
    with tempfile.TemporaryDirectory(prefix="eavail139-b2-mut-") as td:
        td = Path(td)
        for name in TARGETS.values():
            for f in name:
                shutil.copy2(HERE / f, td / f)
        for t, (src, test) in TARGETS.items():
            rc, output = run(td, test)
            rec["controls"][t] = {"rc": rc, "tail": output[-300:]}
            if rc != 0:
                ok = False
        if not ok:
            out.write_text(json.dumps(rec, indent=1) + "\n")
            print("a control failed", file=sys.stderr)
            return 3
        killed = 0
        for t, name, old, new in MUTANTS:
            src, test = TARGETS[t]
            text = (HERE / src).read_text()
            n = text.count(old)
            if n != 1:
                v, why = "INVALID", f"anchor occurs {n} times"
            else:
                mt = text.replace(old, new, 1)
                try:
                    compile(mt, src, "exec")
                except SyntaxError as e:
                    v, why = "INVALID", f"does not compile: {e}"
                else:
                    (td / src).write_text(mt)
                    rc, output = run(td, test)
                    (td / src).write_text(text)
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
            rec["mutants"].append({"target": t, "name": name, "verdict": v, "why": why})
            print(f"{t}:{name}: {v} ({why})", flush=True)
    rec["summary"] = {"mutants": len(MUTANTS), "killed": killed}
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"mutants: {killed}/{len(MUTANTS)} killed")
    return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
