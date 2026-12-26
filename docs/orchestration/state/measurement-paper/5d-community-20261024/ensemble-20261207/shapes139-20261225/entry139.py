#!/usr/bin/env python3
"""The entry of every unfolding in shapes139-20261225: s5e_candidate139.py, with every file that is only read opened without moving its access time.

    entry139.py --candidate R -- <s5n_pseudo.py args>

Other jobs watch the access times of the two event files. So noatime139.install() comes before s5e_candidate139 is imported; then s5e_candidate139.main()
gets the arguments unchanged. Only the opening flag of files differs, so no number can. The four programs lie beside each other in the code copy
(README, "Producer"); the records name s5e_candidate139.py and ratio_guard139.py by sha256, as they do without this file.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import noatime139  # noqa: E402

noatime139.install()
import s5e_candidate139  # noqa: E402

if __name__ == "__main__":
    sys.exit(s5e_candidate139.main())
