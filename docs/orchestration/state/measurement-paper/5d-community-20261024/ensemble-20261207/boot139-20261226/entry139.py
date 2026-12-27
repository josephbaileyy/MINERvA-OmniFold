#!/usr/bin/env python3
"""The entry of every unfolding in boot139-20261226: s5e_candidate.py, with every file that is only read opened without moving its access time.

    entry139.py --candidate R -- <s5n_pseudo.py args>

Other jobs watch the access times of the two event files. So noatime139.install() comes before s5e_candidate is imported; then s5e_candidate.main()
gets the arguments unchanged. Only the opening flag of files differs, so no number can. Both programs lie in the code copy's nd-unfolding folder,
beside s5e_candidate.py (README, "Producer"); the records name s5e_candidate.py by sha256, as they do without this file.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import noatime139  # noqa: E402

noatime139.install()
import s5e_candidate  # noqa: E402

if __name__ == "__main__":
    sys.exit(s5e_candidate.main())
