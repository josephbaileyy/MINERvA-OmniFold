"""Test-only entry to eavail139_patch.main: on a platform without O_NOATIME (macOS) it stands in O_RDONLY|O_NOFOLLOW,
so the tests can exercise the tool. The production code has no such bypass; test_eavail139_patch checks that the tool
itself refuses there."""
import os
import sys
from pathlib import Path

ND = Path(__file__).resolve().parents[1]
for p in (str(ND), str(ND.parent / "2d-unfolding")):
    if p not in sys.path:
        sys.path.insert(0, p)
import eavail139_patch as ep  # noqa: E402

if getattr(os, "O_NOATIME", None) is None:
    ep.noatime_flags = lambda: os.O_RDONLY | os.O_NOFOLLOW
sys.exit(ep.main(sys.argv[1:]))
