"""Writer temp names for s5n_pseudo.write_product (KI-117).

A writer temp is ``<product>.partial-<pid>``: no ``.npz`` suffix, so no reader's ``*.npz`` product glob can select an
in-flight or orphaned temp. The ``.partial-`` token is kept on purpose. Every leftover detector in the tree keys on
it (fd_1b_mc.refuse_partials, fd_1b_score.load_toys, ll5d_b, fdbias a1_toys, and the pinned LL5D connect scripts'
``.partial-`` checks), so a killed step is still refused. The old spelling ``<product>.partial-<pid>.npz`` (written
before KI-117) is still recognized, so its orphans are filtered too.

Not writer temps: ``*.npz.partial.npz`` files are real partial-convergence products that s5p_stage2_analyze.study_k
reads on purpose.
"""

import re
from pathlib import Path


TEMP_RE = re.compile(r"\.partial-\d+(\.npz)?$")


def is_writer_temp(path_or_name: str | Path) -> bool:
    return TEMP_RE.search(Path(path_or_name).name) is not None


def temp_name(out: Path, pid: int) -> Path:
    return out.with_name(out.name + f".partial-{pid}")
