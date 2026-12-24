#!/usr/bin/env python3
"""F0 rows 1-2 at DEF 139: ``s5e_candidate.py``, with the EAVAIL139 ratio guard in front of every truth ratio.

    python3 s5e_candidate139.py --candidate {B0,R} -- <s5n_pseudo.py args>

The same as ``nd-unfolding/s5e_candidate.py`` (candidate install, then ``s5n_pseudo.main``), plus
``ratio_guard139.install(s5n_pseudo, "139")`` after the candidate install. ``--eavail-ratio`` must then be a DEF 139
ratio (``/2``, see ratio_guard139.py), and a legacy ``/1`` file is refused. The run's code digests add this file's and
the guard's sha256 and ``eavail_definition: "139"``. Neither pinned module (s5e_candidate.py, s5e_deform.py) is edited.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ND = HERE.parents[5] / "nd-unfolding"
for d in (str(ND), str(HERE)):
    if d not in sys.path:
        sys.path.insert(0, d)
import ratio_guard139  # noqa: E402
import s5e_candidate  # noqa: E402
import s5n_pseudo  # noqa: E402


def install(candidate: str) -> dict:
    override = s5e_candidate.install(candidate)
    ratio_guard139.install(s5n_pseudo, "139")
    base = s5n_pseudo.code_digests

    def code_digests():
        return {**base(), "s5e_candidate139.py": s5n_pseudo.sha256_path(Path(__file__).resolve()),
                "ratio_guard139.py": s5n_pseudo.sha256_path(HERE / "ratio_guard139.py"), "eavail_definition": "139"}

    s5n_pseudo.code_digests = code_digests
    return override


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 3 or argv[0] != "--candidate" or argv[2] != "--" or argv[1] not in s5e_candidate.CANDIDATES:
        print(f"usage: s5e_candidate139.py --candidate {{{','.join(s5e_candidate.CANDIDATES)}}} -- <s5n_pseudo.py args>",
              file=sys.stderr)
        return 2
    install(argv[1])
    return s5n_pseudo.main(argv[3:])


if __name__ == "__main__":
    sys.exit(main())
