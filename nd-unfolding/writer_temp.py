"""Recognize old ``.partial-<pid>.npz`` and new ``.tmp-<pid>`` writer temps.

Keep ``.npz.partial.npz`` files available to the convergence study, which reads
these partial-convergence products on purpose.
"""

import re
from pathlib import Path


TEMP_RE = re.compile(r"\.partial-\d+\.npz$|\.tmp-\d+$")


def is_writer_temp(path_or_name: str | Path) -> bool:
    return TEMP_RE.search(Path(path_or_name).name) is not None


def temp_name(out: Path, pid: int) -> Path:
    return out.with_name(out.name + f".tmp-{pid}")
