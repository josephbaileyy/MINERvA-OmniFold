#!/usr/bin/env python3
"""Mutant receipt for crep_probe.py: each mutant is one textual change (every occurrence) to a COPY in a temporary
directory, never the live tree; test_crep_probe.py runs against it with CREP_PROBE_PATH. The unmutated copy runs first
and must pass.
Run: python3 -I -B mutants_crep_probe.py
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE / "crep_probe.py").read_text()
MUTANTS = [
    ("lstat-becomes-stat", "    st = os.lstat(path)\n", "    st = os.stat(path)\n"),
    ("guard-not-installed", "    sys.addaudithook(_hook)\n", ""),
    ("guard-allows-listdir", 'REFUSED_EVENTS = ("open", "os.listdir", "os.scandir")', 'REFUSED_EVENTS = ("open", "os.scandir")'),
    ("guard-allows-scandir", 'REFUSED_EVENTS = ("open", "os.listdir", "os.scandir")', 'REFUSED_EVENTS = ("open", "os.listdir")'),
    ("guard-allows-open", 'REFUSED_EVENTS = ("open", "os.listdir", "os.scandir")', 'REFUSED_EVENTS = ("os.listdir", "os.scandir")'),
    ("selftest-trip-counted", "        TRIPS.pop()", "        pass"),
    ("part-b-drops-a-path", '    P + "/fd-1b-20261030/pins.json",\n', ""),
    ("part-b-extra-field", '"ino": st.st_ino, "nlink": st.st_nlink}', '"ino": st.st_ino, "nlink": st.st_nlink, "mode": st.st_mode}'),
    ("size-check-off", '            rec["size_match"] = st.st_size == int(r["size"])', '            rec["size_match"] = True'),
    ("atime-moved-off", '            rec["atime_moved_since_manifest"] = st.st_atime_ns != int(r["manifest_atime_ns"])',
     '            rec["atime_moved_since_manifest"] = False'),
    ("age-sign", "(now - st.st_atime_ns / 1e9) / 86400.0", "(st.st_atime_ns / 1e9 - now) / 86400.0"),
    ("not-regular-off", 'if x["type"] != "file"]', 'if False]'),
    ("check-part-a-off", "    if hits:\n", "    if False:\n"),
    ("check-part-b-off", "    if unrelated:\n", "    if False:\n"),
    ("check-36-off", "    if len(prot) != N_PROTECTED_CONFIG:\n", "    if False:\n"),
    ("list-sha-off", "    if hashlib.sha256(raw).hexdigest() != LIST_SHA:\n", "    if False:\n"),
    ("absent-as-present", '        return None, {"path": path, "present": False}', '        return None, {"path": path, "present": True}'),
]


def run_tests(copy: Path):
    env = dict(os.environ, CREP_PROBE_PATH=str(copy), OMP_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "test_crep_probe.py")], capture_output=True, text=True,
                       env=env, cwd=str(HERE), timeout=600)
    return p.returncode, sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", p.stderr, re.M)))


def main() -> int:
    with tempfile.TemporaryDirectory() as t:
        copy = Path(t) / "crep_probe.py"
        copy.write_text(SRC)
        rc, failed = run_tests(copy)
        print("baseline: rc=%d failed=%s" % (rc, failed), flush=True)
        if rc != 0:
            print("RC=2 (the unmutated copy must pass)")
            return 2
        killed = 0
        for name, old, new in MUTANTS:
            n = SRC.count(old)
            if n == 0:
                print("%s: NOT APPLIED (text absent)" % name, flush=True)
                continue
            copy.write_text(SRC.replace(old, new))
            rc, failed = run_tests(copy)
            killed += rc != 0
            print("%s: %s rc=%d occurrences=%d by=%s" % (name, "KILLED" if rc else "SURVIVED", rc, n, failed), flush=True)
        print("TALLY killed=%d survived=%d of %d" % (killed, len(MUTANTS) - killed, len(MUTANTS)))
        return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
