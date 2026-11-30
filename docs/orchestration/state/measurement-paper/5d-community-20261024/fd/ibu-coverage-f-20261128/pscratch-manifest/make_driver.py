"""Write ibucovf_manifest.sh from ibucovf_manifest.template.sh with the three pinned sha256s filled in.

Each placeholder must occur exactly once in the template, and no other __NAME__ placeholder may remain.
usage: python3 -I -B make_driver.py DIR [--check]     --check: exit 1 unless DIR/ibucovf_manifest.sh is current
"""
import hashlib
import re
import sys
from pathlib import Path

PINS = {"__JOB_SHA__": "ibucovf_manifest_job.py", "__CHECK_SHA__": "ibucovf_manifest_check.py",
        "__CONFIG_SHA__": "config.json"}


def render(d: Path) -> str:
    text = (d / "ibucovf_manifest.template.sh").read_text()
    for key, name in PINS.items():
        if text.count(key) != 1:
            raise SystemExit(f"REFUSED: {key} occurs {text.count(key)} times in the template")
        text = text.replace(key, hashlib.sha256((d / name).read_bytes()).hexdigest())
    left = re.findall(r"__[A-Z_]+__", text)
    if left:
        raise SystemExit(f"REFUSED: unfilled placeholders {left}")
    return text


def main(argv) -> int:
    if len(argv) not in (1, 2) or (len(argv) == 2 and argv[1] != "--check"):
        print("REFUSED: usage: make_driver.py DIR [--check]")
        return 2
    d = Path(argv[0])
    try:
        text = render(d)
    except SystemExit as e:
        print(e)
        return 2
    out = d / "ibucovf_manifest.sh"
    if len(argv) == 2:
        ok = out.exists() and out.read_text() == text
        print("current" if ok else "STALE: ibucovf_manifest.sh differs from the rendered template")
        return 0 if ok else 1
    out.write_text(text)
    out.chmod(0o755)
    print(f"wrote {out} sha256 {hashlib.sha256(text.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
