#!/usr/bin/env python3
"""The entry of every unfolding in parts139-20261229. Every file that is only read is opened without moving its access time.

    entry_parts.py --vary STREAM[,STREAM] --candidate R -- <s5n_pseudo.py args>       boot_parts.py: only the named streams are resampled
    entry_parts.py --rounding <s5p_numerics.py args>                                  s5p_numerics.py as it is: no resampling, coordinates moved by at most half their last digit

Other jobs watch the access times of the event files. So noatime139.install() comes before anything else is imported. The arguments go on unchanged."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import noatime139  # noqa: E402

noatime139.install()


def main(argv):
    if argv[:1] == ["--rounding"]:
        if not any(x.startswith("--pairs=-:") for x in argv) or any(x.split(":")[0] not in ("--pairs=-", "-") for a in argv if a.startswith("--pairs") for x in a.split(",")):
            print("usage: --rounding with --pairs=-:SEED[,-:SEED ...] only", file=sys.stderr)
            return 2
        import s5p_numerics
        return s5p_numerics.main(argv[1:])
    import boot_parts
    return boot_parts.main(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
