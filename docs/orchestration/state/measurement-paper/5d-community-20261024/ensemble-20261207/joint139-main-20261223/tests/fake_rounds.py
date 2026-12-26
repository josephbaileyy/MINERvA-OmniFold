"""rounds139.py of the clone, for `submit` only: the checks of the design and of the committed ratio files are replaced, because they have their own tests."""
import sys
from pathlib import Path
from unittest import mock

program, args = Path(sys.argv[1]), sys.argv[2:]
sys.path[:0] = [str(program.parent), str(program.parents[1])]
import rounds139 as P  # noqa: E402

assert Path(P.__file__).resolve() == program.resolve()
with mock.patch.object(P.design139, "check"), mock.patch.object(P, "the_ratios"), mock.patch.object(P, "READ_BACK", (0,)):
    raise SystemExit(P.main(args))
