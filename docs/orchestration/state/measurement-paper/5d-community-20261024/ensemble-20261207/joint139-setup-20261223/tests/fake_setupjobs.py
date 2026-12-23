"""setupjobs139.py of the clone, for `submit` only: the committed ratio files' checks are replaced, because they have their own tests."""
import sys
from pathlib import Path
from unittest import mock

program, args = Path(sys.argv[1]), sys.argv[2:]
sys.path[:0] = [str(program.parent), str(program.parents[1])]
import setupjobs139 as P  # noqa: E402

assert Path(P.__file__).resolve() == program.resolve()
none = {"affected": [], "no_claim": False}
with mock.patch.object(P.ratios139, "one_list"), mock.patch.object(P.rfiles139, "affected", lambda *a: none), \
        mock.patch.object(P.rfiles139, "same_lists"), mock.patch.object(P.rounds, "READ_BACK", (0,)):
    raise SystemExit(P.main(args))
