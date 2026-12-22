#!/usr/bin/env python3
"""Run one version 2 step with OpenBLAS's Zen code, or stop before the step starts.

    python3 -I -B v2_run_zen.py PROGRAM.py [its arguments]

OpenBLAS picks its code by processor, and different code rounds differently: on this machine its own choice moved some of version
1's chi2 values by up to 6e-11 from NERSC's, and Zen gave version 1's bytes. The director fixed Zen on 2026-12-22, before any version
2 number existed, for the assembly, C_resp, the run-period block and the projections.

The setting only acts when the library loads, and OpenBLAS silently ignores a name it doesn't know. So this program sets it first,
then asks every loaded OpenBLAS which core it uses, and runs PROGRAM in this same process. It asks again at the end, because PROGRAM
can load another copy. If a copy isn't on its core in ``CORES`` then, the exit code is 9 and what PROGRAM wrote must not be used.

SciPy brings its own copy, which reports Haswell under this setting. Of the steps above only the run-period audit loads SciPy, for
chi2 quantiles, which use no matrix code. A copy from anywhere else is refused.
"""
from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path

CORE = "Zen"
CORES = {"numpy.libs": CORE, "scipy.libs": "Haswell"}          # the folder of a loaded copy: the core that it must report


def cores() -> dict[str, tuple]:
    from threadpoolctl import threadpool_info
    return {d["filepath"]: (d["version"], d["architecture"], d["num_threads"]) for d in threadpool_info() if d["internal_api"] == "openblas"}


def check(when: str) -> None:
    found = cores()
    said = "; ".join(f"{Path(p).parent.name}/{Path(p).name} {v} core {c} threads {n}" for p, (v, c, n) in found.items())
    print(f"[v2_run_zen] {when}: {said or 'no OpenBLAS'}", file=sys.stderr, flush=True)
    folders = [Path(p).parent.name for p in found]
    if "numpy.libs" not in folders or any((c, n) != (CORES.get(f), 1) for f, (_, c, n) in zip(folders, found.values())):
        print(f"[v2_run_zen] REFUSED {when}: every OpenBLAS must be one of {CORES}, with 1 thread", file=sys.stderr, flush=True)
        raise SystemExit(9)


def main(argv: list[str]) -> int:
    if not argv or not Path(argv[0]).is_file():
        print("usage: v2_run_zen.py PROGRAM.py [its arguments]", file=sys.stderr)
        return 2
    if "numpy" in sys.modules:
        print("[v2_run_zen] REFUSED: numpy is already loaded, so the setting would come too late", file=sys.stderr)
        return 9
    os.environ.update(OPENBLAS_CORETYPE=CORE, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    import numpy  # noqa: F401
    check("before")
    sys.argv = list(argv)
    try:
        runpy.run_path(argv[0], run_name="__main__")
    finally:
        check("after")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
