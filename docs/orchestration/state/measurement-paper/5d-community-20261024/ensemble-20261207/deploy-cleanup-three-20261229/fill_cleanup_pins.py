"""Fill connect_cleanup.sh's SL_SHA (list_deploy.sh) and SF_SHA (delete_deploy.sh); --check refuses on any drift."""
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
C = HERE / "connect_cleanup.sh"
want = {"SL_SHA": hashlib.sha256((HERE / "list_deploy.sh").read_bytes()).hexdigest(),
        "SF_SHA": hashlib.sha256((HERE / "delete_deploy.sh").read_bytes()).hexdigest()}
text = C.read_text()
have = {k: re.findall(rf"^{k}=([0-9a-f]{{64}})$", text, re.M) for k in want}
if any(len(v) != 1 for v in have.values()):
    sys.exit(f"fill_cleanup_pins: each pin must appear once: {have}")
if sys.argv[1:] == ["--check"]:
    bad = [k for k in want if have[k][0] != want[k]]
    sys.exit(f"fill_cleanup_pins --check: DRIFT {bad}" if bad else print("fill_cleanup_pins --check: OK") or 0)
for k, v in want.items():
    text = re.sub(rf"^{k}=[0-9a-f]{{64}}$", f"{k}={v}", text, flags=re.M)
C.write_text(text)
print("pins:", " ".join(f"{k}={v}" for k, v in want.items()))
