"""Write ibucovf_gpu_connect.sh from its template with ibucovf_gpu.py's sha256 filled in (exactly one placeholder).
usage: python3 -I -B make_gpu_driver.py DIR [--check]     --check: exit 1 unless the driver is current
"""
import hashlib
import re
import sys
from pathlib import Path


def render(d: Path) -> str:
    text = (d / "ibucovf_gpu_connect.template.sh").read_text()
    if text.count("__GPU_SHA__") != 1:
        raise SystemExit("REFUSED: __GPU_SHA__ occurs %d times in the template" % text.count("__GPU_SHA__"))
    text = text.replace("__GPU_SHA__", hashlib.sha256((d / "ibucovf_gpu.py").read_bytes()).hexdigest())
    if re.findall(r"__[A-Z_]+__", text):
        raise SystemExit("REFUSED: unfilled placeholders %s" % re.findall(r"__[A-Z_]+__", text))
    return text


def main(argv) -> int:
    if len(argv) not in (1, 2) or (len(argv) == 2 and argv[1] != "--check"):
        print("REFUSED: usage: make_gpu_driver.py DIR [--check]")
        return 2
    d = Path(argv[0])
    try:
        text = render(d)
    except SystemExit as e:
        print(e)
        return 2
    out = d / "ibucovf_gpu_connect.sh"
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
