"""Write ibucovf_bulk_connect.sh from its template, filling the sha256 of ibucovf_gpu.py, ibucovf_bulk.py and the two
plan files (each placeholder exactly once; nothing else changes).
usage: python3 -I -B make_bulk_driver.py DIR [--check]     --check: exit 1 unless the driver is current
"""
import hashlib
import re
import sys
from pathlib import Path

FILLS = {"__GPU_SHA__": "ibucovf_gpu.py", "__BULK_SHA__": "ibucovf_bulk.py",
         "__PLAN_GPU_SHA__": "bulk-plan-gpu.json", "__PLAN_CPU_SHA__": "bulk-plan-cpu.json"}


def render(d: Path) -> str:
    text = (d / "ibucovf_bulk_connect.template.sh").read_text()
    for ph, f in FILLS.items():
        if text.count(ph) != 1:
            raise SystemExit("REFUSED: %s occurs %d times in the template" % (ph, text.count(ph)))
        text = text.replace(ph, hashlib.sha256((d / f).read_bytes()).hexdigest())
    if re.findall(r"__[A-Z_]+__", text):
        raise SystemExit("REFUSED: unfilled placeholders %s" % re.findall(r"__[A-Z_]+__", text))
    return text


def main(argv) -> int:
    if len(argv) not in (1, 2) or (len(argv) == 2 and argv[1] != "--check"):
        print("REFUSED: usage: make_bulk_driver.py DIR [--check]")
        return 2
    d = Path(argv[0])
    try:
        text = render(d)
    except (SystemExit, OSError) as e:
        print(e)
        return 2
    out = d / "ibucovf_bulk_connect.sh"
    if len(argv) == 2:
        ok = out.exists() and out.read_text() == text
        print("current" if ok else "STALE")
        return 0 if ok else 1
    out.write_text(text)
    out.chmod(0o755)
    print("wrote %s sha256 %s" % (out, hashlib.sha256(text.encode()).hexdigest()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
