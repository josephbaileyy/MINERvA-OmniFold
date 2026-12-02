#!/usr/bin/env python3
"""Fill ibucov_f_connect.template.sh's @@ pins with the sha256 of the files beside it (computed, never typed), giving
ibucov_f_connect.sh. Refuses if a placeholder is missing, repeated or left over, or if a pinned file is absent.
    python3 -I -B gen_connect.py DIR
"""
import hashlib
import sys
from pathlib import Path

PINS = {"@@REMOTE_SHA@@": "ibucov_f_remote.py", "@@DECIDE_SHA@@": "ibucov_f_decide.py", "@@JOBS_SHA@@": "ibucov_f_jobs.py",
        "@@READOUT_SHA@@": "ibucov_f_readout.py", "@@CONFIG_SHA@@": "config.json",
        "@@GUARD_SHA@@": "ibucov_f_stage_guard.py", "@@REMAP_SHA@@": "ibucov_f_remap.py"}


def main(argv) -> int:
    d = Path(argv[1])
    t = (d / "ibucov_f_connect.template.sh").read_text()
    for ph, f in PINS.items():
        if t.count(ph) != 1:
            print(f"REFUSED: {ph} occurs {t.count(ph)} times")
            return 2
        t = t.replace(ph, hashlib.sha256((d / f).read_bytes()).hexdigest())
    if "@@" in t:
        print("REFUSED: a placeholder is left over")
        return 2
    out = d / "ibucov_f_connect.sh"
    out.write_text(t)
    out.chmod(0o755)
    print(f"ibucov_f_connect.sh sha256 {hashlib.sha256(t.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
