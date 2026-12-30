#!/usr/bin/env python3
"""``s5e_candidate.main`` with only the named streams of the statistical resampling varied (part_replica.py).

    boot_parts.py --vary data,background --candidate R -- <s5n_pseudo.py arguments with --bootstrap-seeds>

Each product's code digests name the varied streams and hold the sha256 of this file and of part_replica.py.
CANNOT AUTHORIZE: a job, or a statement about a result."""
from __future__ import annotations

import sys
from pathlib import Path

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import part_replica  # noqa: E402
import s5e_candidate  # noqa: E402
import s5n_pseudo  # noqa: E402


def install(vary) -> None:
    streams, digests = part_replica.names(vary), s5n_pseudo.code_digests

    def code_digests():
        return {**digests(), "boot_parts.py": s5n_pseudo.sha256_path(Path(__file__).resolve()),
                "part_replica.py": s5n_pseudo.sha256_path(Path(part_replica.__file__).resolve()), "varied_streams": streams}

    s5n_pseudo.bootstrap_replica = lambda exp, b: part_replica.part_replica(exp, b, streams)
    s5n_pseudo.code_digests = code_digests


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        if argv[0] != "--vary" or not any(x == "--bootstrap-seeds" or x.startswith("--bootstrap-seeds=") for x in argv):
            raise ValueError("--vary first, and --bootstrap-seeds")
        install(argv[1].split(","))
    except (IndexError, ValueError) as e:
        print(f"usage: boot_parts.py --vary STREAM[,STREAM] --candidate R -- <s5n_pseudo.py args with --bootstrap-seeds> ({e})", file=sys.stderr)
        return 2
    return s5e_candidate.main(argv[2:])


if __name__ == "__main__":
    sys.exit(main())
