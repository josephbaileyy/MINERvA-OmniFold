#!/usr/bin/env python3
"""Plants one fault at a time in a copy of the package and runs the tests on it, up to the first failure.   python3 -B tests/mutants_ibutrace.py
KILLED needs a failing test in a run that reached its end; a run without one is INCONCLUSIVE. Exit 0: every fault killed, the control survived."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[4]
R, U, L = "fetch_ibutrace.sh", "unpack_ibutrace.py", "connect_ibutrace.sh"
M = {
    "control": (R, "# On scratch it only reads.", "# On scratch it only reads!"),
    "noatime dropped": (R, "os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW", "os.O_RDONLY | os.O_NOFOLLOW"),
    "links allowed": (R, "s.st_nlink != 1 or ", ""),
    "link in the path allowed": (R, " or os.path.realpath(path) != path", ""),
    "recorded size not checked": (R, 'if size != "-" and s.st_size != int(size):', "if False:"),
    "no limit on rebuild.npz": (R, "first[rel].st_size > MAX_UNSIZED", "False"),
    "no limit on the event files": (R, "total > MAX_DUMPS", "False"),
    "BEFORE does not count a difference": (R, "        bad += not ok\n", ""),
    "a failed read is not counted": (R, "            bad += 1\n            continue\n", "            continue\n"),
    "BEFORE skipped": (R, '        digests("BEFORE", rows, first)\n', ""),
    "AFTER skipped on tape": (R, '    digests("AFTER", rows, first)\n    if hsi', "    if hsi"),
    "AFTER skipped at home": (R, '    sys.stdout.buffer.flush()\n    digests("AFTER", rows, first)\n', "    sys.stdout.buffer.flush()\n"),
    "a file's state never compared": (R, "    return s.st_ino, s.st_dev, s.st_size, ", "    return 0\n    return s.st_ino, s.st_dev, s.st_size, "),
    "quota not compared": (R, "    if used + need > quota:", "    if False:"),
    "an old archive is overwritten": (R, "if rc or NAME in text:", "if rc:"),
    "put rc ignored": (R, "    if rc or hsi(f\"hashcreate", "    if hsi(f\"hashcreate"),
    "hashverify rc ignored": (R, ' or hsi(f"hashverify {part}", 1800)[0]:', ' or [hsi(f"hashverify {part}", 1800)[0]] is None:'),
    "read-back result ignored": (R, "    if not all(checks.values()):", "    if False:"),
    "read-back: stream not compared": (R, "(src.h.hexdigest(), src.n) == (sent, size)", "True"),
    "read-back: get rc ignored": (R, '"hsi get": rc == 0', '"hsi get": True'),
    "stop code after sending is 9": (R, "rc = 1 if begun else 9", "rc = 9"),
    "a failed rename goes unseen": (R, '    if hsi(f"mv {part} {final}")[0]:\n        raise Stop("hsi mv")\n', '    hsi(f"mv {part} {final}")\n    return\n'),
    "unpack: digest not compared": (U, "hashlib.sha256(body).hexdigest() != want or ", ""),
    "launcher: no stop-file gate": (L, '[ ! -e "$STOPFILE" ] && [ ! -L "$STOPFILE" ] || {', "true || {"),
    "launcher: a stop file that is a link passes": (L, ' && [ ! -L "$STOPFILE" ]', ""),
    "launcher: another stop file": (L, "hub/NERSC-STOP\n", "hub/NERSC-STOPPED\n"),
    "unpack: names not compared": (U, "[n for n, _ in got] != [p[2] for p in pins] or ", ""),
}


def main():
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    bad = 0
    with tempfile.TemporaryDirectory(prefix="ibutrace-mut-") as d:
        pkg = Path(d) / PKG.relative_to(REPO)
        shutil.copytree(PKG, pkg, ignore=shutil.ignore_patterns("__pycache__"))
        (Path(d) / "docs/orchestration/fleet-power").symlink_to(REPO / "docs/orchestration/fleet-power")
        for name, (file, old, new) in M.items():
            f = pkg / file
            text = f.read_text()
            if text.count(old) != 1:
                sys.exit(f"INVALID {name}: found {text.count(old)} times")
            f.write_text(text.replace(old, new))
            r = subprocess.run([sys.executable, "-B", str(pkg / "tests/test_ibutrace.py"), "-f", "Launcher" if file == L else "Remote"], capture_output=True, text=True, env=env, timeout=300)
            f.write_text(text)
            fails = re.findall(r"^(?:FAIL|ERROR): (\w+)", r.stderr, re.M)
            ended = re.search(r"^Ran \d+ tests? in", r.stderr, re.M)
            word = "INCONCLUSIVE" if not ended else "KILLED" if fails else "SURVIVED"
            bad += word != ("SURVIVED" if name == "control" else "KILLED")
            print(f"{word}\t{name}\t{', '.join(sorted(set(fails)))}", flush=True)
    print(f"{len(M) - 1} faults and 1 control; not as expected: {bad}")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main())
