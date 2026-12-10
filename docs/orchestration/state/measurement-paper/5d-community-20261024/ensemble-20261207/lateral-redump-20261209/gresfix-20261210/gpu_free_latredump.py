"""pilot-c's gpu_free.py, run over the §8 lateral re-dump's GPU-node steps (the director, 2026-12-10: --gres=none on
every main and repeat step needs evidence that no step uses a GPU).

It imports pilot-c's gpu_free.py unchanged and replaces only its table reading: the producer commit is the §8 table's
producer_commit, and the seed tokens are the writer the wrapper is called with (wrapper_cmd's ``--writer
s5p_numerics``) plus every identifier token of the ten endpoints' unfold argv templates. The wrapper side (every
non-test module of nd-unfolding/ensemble/ plus evw5d.py and ess_capture.py at --head) is gpu_free's own.

    python3 -I -B gpu_free_latredump.py [--repo REPO] [--head REV]      # exit 0 only if every finding is allowed
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
PILOT_C = PKG.parent / "pilot-c-20261209"
sys.path.insert(0, str(PILOT_C))
import gpu_free  # noqa: E402

TABLE = json.loads((PKG / "tables/latredump.json").read_text())


def table_tokens():
    tokens = {"s5p_numerics"}
    for e in TABLE["endpoints"]:
        tokens |= {t for t in e["unfold"]["argv"] if re.fullmatch(r"[A-Za-z_]\w*", t)}
    return tokens, [TABLE["producer_commit"]]


gpu_free.table_tokens = table_tokens

if __name__ == "__main__":
    sys.exit(gpu_free.main())
