"""Mutants of check_login_pins.py: each weakens one rule; test_check_login_pins.py must fail on every one.

    python3 -B docs/orchestration/mutants_check_login_pins.py --out docs/orchestration/login-pins-mutants-run1.txt

It works on a MIRROR: the committed checker and its tests (``git show HEAD:<path>``) in a temporary directory, with
LOGIN_PINS_REPO naming this repository for the RealRepository tests. The BASELINE (the mirror unmutated) must pass
first. One mutant at a time.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FILES = ("docs/orchestration/check_login_pins.py", "docs/orchestration/test_check_login_pins.py")
C = FILES[0]

MUTANTS = [
    ("L1 a pin matches any blob with its basename (the director's case)", C,
     "        got = repo.sha(path)                           # the EXACT path: two pins sharing a basename are two blobs",
     "        got = next((repo.sha(p) for p in repo.tree if posixpath.basename(p) == posixpath.basename(path)\n"
     "                    and repo.sha(p) == digest), repo.sha(path))"),
    ("L2 a pinned blob's digest is not compared", C, "        elif got != digest:", "        elif False:"),
    ("L3 the connect's SL/SF digests are not compared", C, "        elif got != shas[0]:", "        elif False:"),
    ("L4 only SL is checked, not SF", C, '    for var in ("SL", "SF"):', '    for var in ("SL",):'),
    ("L5 an unlisted SL_SHA connect passes", C,
     "        if SL_SHA.search(text) and path not in active and not covered(path, frozen):", "        if False:"),
    ("L6 an unlisted SUMS script passes", C,
     "        if (blocks is None or blocks) and path not in logins and not covered(path, frozen):", "        if False:"),
    ("L7 an empty SUMS block passes", C, '            fails.append("%s: an empty SUMS block" % login)', "            pass"),
    ("L8 an unclosed SUMS block passes", C, "    return None if cur is not None else blocks", "    return blocks"),
    ("L9 a login with no SUMS block passes", C,
     '        fails.append("%s: no SUMS block (nothing pinned)" % login)\n        return 0',
     "        return 0"),
    ("L10 a malformed pin line is skipped", C,
     "                fails.append(\"%s: not '<sha256>  <repo path>': %r\" % (login, line))", "                pass"),
    ("L11 a path pinned twice passes", C, "            if path in pins:", "            if False:"),
    ("L12 a symlink (mode 120000) counts as a blob", C,
     '        if ent is None or ent[1] != "blob" or ent[0] not in ("100644", "100755"):',
     '        if ent is None or ent[1] != "blob":'),
    ("L13 blobs are read from the working tree, not the commit", C,
     "            self._blobs[path] = self._read(ent[2])", "            self._blobs[path] = (self.root / path).read_bytes()"),
    ("L14 a defect exits 0", C, '        print("LOGIN-PINS: FAIL (%d defect(s))" % len(fails))\n        return 1',
     '        print("LOGIN-PINS: FAIL (%d defect(s))" % len(fails))\n        return 0'),
    ("L15 a FROZEN directory holding nothing passes", C,
     "                if not any(p.startswith(path) for p in repo.tree):", "                if False:"),
    ("L16 a path listed twice passes", C, "        if path in seen:", "        if False:"),
    ("L17 the git grep narrowing returns nothing", C, "        return sorted(out)", "        return []"),
    ("L18 a FROZEN file entry covers every path it prefixes", C,
     '    return any(path == f or (f.endswith("/") and path.startswith(f)) for f in frozen)',
     "    return any(path.startswith(f) for f in frozen)"),
    ("L19 an ACTIVE entry that is not a blob is dropped silently", C,
     '                fails.append("%s:%d: ACTIVE %s is not a blob at %s" % (list_path, n, path, repo.rev[:12]))',
     "                pass"),
    # FILES mode (the director, 2026-12-17: drop the mode, skip one row, accept a wrong sha; LR adds three)
    ("L20 the FILES mode is dropped (ACTIVE-FILES entries are never checked)", C,
     "        n = check_files(repo, connect, want, fails)", "        n = 0"),
    ("L21 one FILES_SHA row is skipped (the first)", C, "    for row in rows:", "    for row in rows[1:]:"),
    ("L22 a FILES_SHA row's wrong sha is accepted", C, "        elif blob != pinned:", "        elif False:"),
    ("L23 the ACTIVE-FILES connect's own sha is not compared", C, "    if got != want:", "    if False:"),
    ("L24 an unlisted FILES_SHA connect passes", C,
     "        if FILES_SHA.search(text) and path not in listed_files and not covered(path, frozen):", "        if False:"),
    ("L25 a FILES_SHA row matching the basename of any blob passes", C,
     "        blob = repo.sha(path)                          # the EXACT path, never a basename",
     "        blob = next((repo.sha(p) for p in repo.tree if posixpath.basename(p) == posixpath.basename(path)\n"
     "                     and repo.sha(p) == pinned), repo.sha(path))"),
    ("L26 the assignment-count diagnostic is removed (a second assignment is not named as one)", C,
     "    if len(starts) != 1:                               # a second assignment (any form) could change it at run time",
     "    if not starts:"),
    ("L27 the name outside a $-expansion (unset/read/export) passes", C,
     '        if i != at and not (text[i - 1:i] == "$" or text[i - 2:i] == "${" or text[i - 3:i] == "${#"):',
     "        if False:"),
    ("L28 coverage sees only a FILES_SHA= at the start of a line", C,
     'FILES_SHA = re.compile(r"(?<![\\w])FILES_SHA\\+?=")',
     'FILES_SHA = re.compile(r"^FILES_SHA=", re.M)'),
    # read 1 (2026-12-17) fixes
    ("L29 a FILES_SHA row path may hold shell syntax", C,
     'FILES_ROW = re.compile(r"([0-9a-f]{64}) ([A-Za-z0-9._/+@-]+)")', 'FILES_ROW = re.compile(r"([0-9a-f]{64}) (\\S+)")'),
    ("L30 a carriage return in the block passes", C, '        if "\\r" in line:', "        if False:"),
    ("L31 an assigning ${FILES_SHA:=...} passes", C,
     '        if text[i - 2:i] == "${" and re.match(r":?=", text[m.end():]):', "        if False:"),
    ("L32 a here-document opener before the block passes", C,
     '    if any(re.search(r"(?<!<)<<(?!<)", line) for line in text.split("\\n")[:starts[0]]):', "    if False:"),
]


def tests(mirror: Path) -> tuple[bool, str]:
    env = dict(os.environ, LOGIN_PINS_REPO=str(REPO))
    p = subprocess.run([sys.executable, "-B", str(mirror / FILES[1])], cwd=mirror, env=env, capture_output=True,
                       text=True)
    lines = p.stderr.strip().splitlines()
    tail = " ".join(ln for ln in lines if ln.startswith(("Ran ", "OK", "FAILED")))
    failed = [ln.split(" ")[1] for ln in lines if ln.startswith("FAIL: ")]
    errors = [ln.split(" ")[1] for ln in lines if ln.startswith("ERROR: ")]
    note = "; ".join(["FAIL " + f for f in failed] + ["ERROR " + e for e in errors])
    # read 1 (2026-12-17): a kill needs an assertion FAILURE; a crash or an error-only run is INVALID, not a kill
    verdict = "PASS" if p.returncode == 0 else ("FAIL" if failed else "INVALID")
    return verdict, tail + ((" [" + note + "]") if note else "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", nargs="+")
    a = ap.parse_args(argv)
    chosen = [m for m in MUTANTS if not a.only or m[0].split()[0] in a.only]
    if a.only and len(chosen) != len(set(a.only)):
        ap.error("unknown mutants in --only")
    git = lambda *x: subprocess.run(["git", "-C", str(REPO), *x], capture_output=True, check=True).stdout  # noqa
    head = git("rev-parse", "HEAD").decode().strip()
    st = git("status", "--porcelain", "--", *FILES).decode().strip()
    lines, survived = ["HEAD %s files porcelain=[%s]" % (head, st)], 0
    with tempfile.TemporaryDirectory(prefix="lp-mut-") as d:
        mirror = Path(d)
        for rel in FILES:
            (mirror / rel).parent.mkdir(parents=True, exist_ok=True)
            (mirror / rel).write_bytes(git("show", "HEAD:" + rel))
        verdict, tail = tests(mirror)
        lines.append("BASELINE %s  %s" % (verdict, tail))
        if verdict != "PASS":
            Path(a.out).write_text("\n".join(lines) + "\n")
            print("\n".join(lines))
            return 2
        for name, rel, old, new in chosen:
            f = mirror / rel
            text = f.read_text()
            if text.count(old) != 1:
                lines.append("%s: UNAPPLIED (anchor count %d)" % (name, text.count(old)))
                survived += 1
                continue
            f.write_text(text.replace(old, new))
            try:
                verdict, tail = tests(mirror)
            finally:
                f.write_text(text)
            survived += verdict != "FAIL"
            lines.append("%s: %s  %s" % (name, {"PASS": "SURVIVED", "FAIL": "killed", "INVALID": "INVALID"}[verdict], tail))
    lines.append("mutants=%d survived_invalid_or_unapplied=%d" % (len(chosen), survived))
    Path(a.out).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
