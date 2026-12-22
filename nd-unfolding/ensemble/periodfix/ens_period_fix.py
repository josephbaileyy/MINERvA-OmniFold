"""The run periods' KI-113 fix route: ``fixval/ens_data_fix.py`` at its pinned bytes, with ONE lookup replaced
(DIR-RULING PERIODFIX-WRAPPER-1222).

A reference-free member cites its class's fix validation, and ``ens_data_fix.committed_reference`` finds that
validation's reference in the pinned 135 release manifest. It takes only a ``repo:`` row, a product stored in git. The
run periods' reference, 5b_PC_b3001_j-, is an ``hpss:`` row, so its members would refuse. Here that one function reads
the staged copy instead, at the digest the manifest itself gives. ``fixval/`` can't be edited: setA139's and seeds139's
validations bind its files' digests.

What this module changes, for one invocation, restored in a ``finally``:

1. ``ens_data_fix.committed_reference``: ``staged_reference`` below. One reference name, its digest and its ``hpss:``
   location read from the pinned manifest, one staged path.
2. ``ens_data_fix.Swapper``: the same class, which first refuses any member that is not the validation or one of
   periods139's 30 bootstrap products, and which adds this file's own digest to ``wrapper_code_digests``. The frozen
   ``validation_code`` compares those digests, so a member binds only to a validation that ran through this file.

Every other check is ens_data_fix's or ensemble_data's own.

    ens_period_fix.py (--fix-validation | --reference-free) --fix-files F --expect-fix-files-sha256 S -- <ensemble_data argv>
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import stat
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_FIXVAL = _HERE.parent / "fixval"
if str(_FIXVAL) not in sys.path:
    sys.path.insert(0, str(_FIXVAL))
import ens_data_fix as edf  # noqa: E402

EDF_SHA256 = "579560eea43c278536bc54ced6cbe3c7ab14443b54876051205511b0cd5c5fad"
KEY = "periodfix/ens_period_fix.py"
REFERENCE = "5b_PC_b3001_j-.npz"
STAGED = f"/pscratch/sd/j/josephrb/ensemble-periodsfix-stage-20261222/{REFERENCE}"
#: periods139's bootstrap products: 10 replicas a period, the C_PL,5D rows of the frozen release with a bootstrap seed
SEEDS = {"PA": 1001, "PB": 2001, "PC": 3001}
MEMBERS = frozenset(f"5b_{p}_b{b}_j-" for p, lo in SEEDS.items() for b in range(lo, lo + 10))
#: ensemble_data's read guard refuses a plain read under /pscratch outside a member's own roots, and the stage is not one
#: of them; it lets an O_NOATIME read through (DIR-RULING-PERIODFIX-NOATIME-1222). None where the platform has no such flag
NOATIME = getattr(os, "O_NOATIME", None)


def refused(msg: str) -> Exception:
    return edf.ec_refused(f"periodfix: {msg}")


def check_edf() -> None:
    """The module this route runs is fixval/ens_data_fix.py at the pinned bytes, with its own lookup and Swapper."""
    path = Path(edf.__file__).resolve()
    have = hashlib.sha256(path.read_bytes()).hexdigest()
    if path != _FIXVAL / "ens_data_fix.py" or have != EDF_SHA256:
        raise refused(f"{path} is {have}, not fixval/ens_data_fix.py at {EDF_SHA256}")
    if edf.committed_reference is not _LOOKUP or edf.Swapper is not _SWAPPER:
        raise refused("ens_data_fix's lookup or Swapper is already replaced")


def release_row() -> str:
    """The reference's digest in the pinned 135 release manifest: one C_PL,5D ``hpss:`` product of its name."""
    raw = edf.fv.cap._pinned(edf.fv.cap.RELEASE, edf.fv.cap.RELEASE_SHA, "the 135 release manifest").decode()
    rows = [r for r in csv.DictReader(io.StringIO(raw), delimiter="\t")
            if r.get("file_name") == REFERENCE and r.get("content") == edf.fv.cap.RELEASE_CONTENT]
    if len(rows) != 1 or rows[0]["ensemble"] != "C_PL,5D" or not rows[0]["location"].startswith("hpss:") \
            or not rows[0]["location"].endswith("/" + REFERENCE):
        raise refused(f"{REFERENCE} is not one C_PL,5D product on tape in the 135 release")
    return rows[0]["sha256"]


def staged_bytes(path: str) -> bytes:
    """The staged copy, read once through O_NOATIME: a regular file in a real directory, neither of them a symlink."""
    if NOATIME is None:
        raise refused(f"no os.O_NOATIME here: {path} is never read plainly")
    try:
        if not stat.S_ISDIR(os.lstat(os.path.dirname(path)).st_mode):
            raise refused(f"{os.path.dirname(path)} is not a directory (a symlink refuses)")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | NOATIME)
    except OSError as exc:
        raise refused(f"{path}: {exc}") from None
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise refused(f"{path} is not a regular file")
    with os.fdopen(fd, "rb") as fh:
        return fh.read()


def staged_reference(val: dict) -> Path:
    """``committed_reference`` for the run periods: the staged copy of the one reference, at the digest the pinned
    release manifest gives and the validation recorded; returns a private copy of the bytes just hashed."""
    if val.get("reference") != STAGED:
        raise refused(f"C-SAMECODE: the validation's reference {val.get('reference')!r} is not {STAGED}")
    sha = release_row()
    if val.get("reference_sha256") != sha:
        raise refused(f"C-SAMECODE: the validation's reference_sha256 is not the release's {sha}")
    data = staged_bytes(STAGED)
    if hashlib.sha256(data).hexdigest() != sha:
        raise refused(f"C-SAMECODE: {STAGED} is not the release's {sha}")
    copy = Path(tempfile.mkdtemp(prefix="edf-ref-")) / REFERENCE
    copy.write_bytes(data)
    return copy


_LOOKUP, _SWAPPER = edf.committed_reference, edf.Swapper


class PeriodSwapper(_SWAPPER):
    def __init__(self, kind: str, fix: dict, a):
        super().__init__(kind, fix, a)
        if self.args is None:
            raise refused("the member names no --argv-json")
        pairs = str(self.args.pairs).split(":")
        name = f"{self.args.tag}_b{pairs[0]}_j{pairs[1]}" if len(pairs) == 2 else f"pairs {self.args.pairs}"
        if name not in MEMBERS:
            raise refused(f"{name} is not one of periods139's 30 bootstrap products")
        if kind == edf.fv.MODE and (f"{name}.npz", str(a.reference), a.definition) != (REFERENCE, STAGED, "135"):
            raise refused(f"the fix validation is {REFERENCE} against {STAGED} at DEF 135, not {name} against "
                          f"{a.reference} at DEF {a.definition}")
        if kind != edf.fv.MODE and a.definition != "139":
            raise refused(f"a reference-free member runs at DEF 139, not {a.definition}")

    def wrapper_code_digests(self):
        return {**super().wrapper_code_digests(), KEY: hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


def main(argv=None) -> int:
    try:
        check_edf()
    except (edf.fv.ec.Refused, OSError) as exc:
        print(json.dumps({"ens_period_fix": "STOP", "refused": str(exc)}), flush=True)
        return edf.RC_STOP
    edf.committed_reference, edf.Swapper = staged_reference, PeriodSwapper
    try:
        return edf.main(argv)
    finally:
        edf.committed_reference, edf.Swapper = _LOOKUP, _SWAPPER


if __name__ == "__main__":
    sys.exit(main())
