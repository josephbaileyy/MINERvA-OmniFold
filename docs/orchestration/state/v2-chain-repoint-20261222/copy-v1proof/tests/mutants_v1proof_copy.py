#!/usr/bin/env python3
"""Broken copies of fetch_v1proof.sh and unpack_v1proof.py: each must fail test_v1proof_copy.py's Copy tests.   python3 -B tests/mutants_v1proof_copy.py

The package is copied to the same place in a temporary tree whose other files are links to this one. A test error that is not a failure counts as BROKEN.
Two faults are left out because a second check catches each, so no test can fail: the link test in fetch_v1proof.sh (stat gives a link's own size, which
is not the pinned one), and going on after a bad CFS file (fewer than four files then stop it)."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
REPO = PKG.parents[4]
F, U = "fetch_v1proof.sh", "unpack_v1proof.py"
MUTANTS = [
    ("sha256 of a CFS file not checked", F, '[ "$m" = "$n" ] && [ "${h%% *}" = "$s" ]', '[ "$m" = "$n" ]'),
    ("read without O_NOATIME", F, " iflag=noatime", ""),
    ("tar changes the access times", F, " --atime-preserve=system", ""),
    ("the archive's size not checked", F, '[ "$n" = "1 1" ]', '[ "${n% *}" = 1 ]'),
    ("the archive listed twice", F, '[ "$n" = "1 1" ]', '[ "${n% *}" != 0 ]'),
    ("hsi reads the script", F, 'hsi -q "get - : $H/$T" < /dev/null', 'hsi -q "get - : $H/$T"'),
    ("a failed listing ignored", F, '|| { say "$L"; stop "hsi cannot list $H; nothing sent"; }', "|| true"),
    ("a failed transfer ignored", F, '[ "$r" -eq 0 ] || stop', '[ "$r" -eq 0 ] || say'),
    ("an extra argument accepted", F, '[ "$#" -eq 1 ] && ', ""),
    ("md5 not checked", U, "if hashlib.md5(raw[:size]).hexdigest() != md5:", "if False:"),
    ("sha256 not checked", U, "if hashlib.sha256(body).hexdigest() != digest or size not in (None, len(body)):", "if False:"),
    ("other files beside the four accepted", U, "if not others:", "if False:"),
    ("a missing file accepted", U, "if set(good) != set(want):", "if False:"),
    ("the total size not checked", U, "if src.stat().st_size != size + tar_size():", "if False:"),
    ("a failed tar ignored", F, '|| stop "tar failed"', '|| say "tar failed"'),
    ("a changed CFS folder", F, 'LIST=()', 'LIST=(); : > "$C/new"; rm "$C/new"'),
    ("padding not checked", U, "if any(raw[m.offset_data + m.size:end]):", "if False:"),
    ("the end not checked", U, "if not others and any(raw[end:]):", "if False:"),
    ("a link in the tar accepted", U, "if not m.isreg() or m.name in good:", "if m.name in good:"),
    ("a file twice accepted", U, "if not m.isreg() or m.name in good:", "if not m.isreg():"),
    ("an existing folder accepted", U, "if os.path.lexists(out):", "if False:"),
    ("a failed write leaves its part", U, "            shutil.rmtree(part)\n", ""),
]


def main():
    left = 0
    for name, f, old, new in MUTANTS:
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            at = root
            for part, real in zip(PKG.relative_to(REPO).parts, [REPO, *reversed(PKG.relative_to(REPO).parents[:-1])]):
                here = REPO / real if real != REPO else REPO
                for q in here.iterdir():
                    if q.name not in (part, ".git"):
                        (at / q.name).symlink_to(q)
                at = at / part
                at.mkdir()
            shutil.copytree(PKG, at, dirs_exist_ok=True)
            text = (at / f).read_text()
            assert text.count(old) == 1, (name, text.count(old))
            (at / f).write_text(text.replace(old, new))
            r = subprocess.run([sys.executable, "-B", str(at / "tests/test_v1proof_copy.py"), "Copy"], capture_output=True, text=True, timeout=300)
            m = re.search(r"FAILED \((.*)\)", r.stderr)
            word = "SURVIVED" if r.returncode == 0 else "KILLED  " if m and "failures" in m[1] else "BROKEN  "
        left += word != "KILLED  "
        print(word, name, f"({m[1]})" if m else "", flush=True)
    print(f"{len(MUTANTS) - left} of {len(MUTANTS)} caught by a failing test")
    return left != 0


if __name__ == "__main__":
    sys.exit(main())
