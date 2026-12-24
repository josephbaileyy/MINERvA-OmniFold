"""pilot-c's gpu_free.py, run over the ll5d_b launch's member steps (the director, 2026-12-10: --gres=none on every
member step needs evidence that no member uses a GPU).

It imports pilot-c's gpu_free.py unchanged and replaces only its table reading. The producer commit is the login's
PRODUCER (ll5d_login.sh, read here from the committed script), and the seed tokens are the modules the member step
runs: the writer ``ll5d_b`` (run_ll5d_launch.WRITER), which ens_ll5d_b.py's ``run`` calls, and ``ll5d``, whose
``load_world`` the first pass calls. The wrapper side (every non-test module of nd-unfolding/ensemble/, ens_ll5d_b.py
included, plus evw5d.py and ess_capture.py at --head) is gpu_free's own.

    python3 -I -B gpu_free_ll5d.py [--repo REPO] [--head REV]      # exit 0 only if every finding is allowed
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
sys.path.insert(0, str(PKG.parent / "pilot-c-20261209"))
import gpu_free  # noqa: E402

m = re.search(r"^PRODUCER=([0-9a-f]{40})\b", (PKG / "ll5d_login.sh").read_text(), re.M)
if not m:
    sys.exit("REFUSED: ll5d_login.sh names no PRODUCER=<40 hex>")
PRODUCER = m[1]


def table_tokens():
    return {"ll5d_b", "ll5d"}, [PRODUCER]


gpu_free.table_tokens = table_tokens

if __name__ == "__main__":
    sys.exit(gpu_free.main())
