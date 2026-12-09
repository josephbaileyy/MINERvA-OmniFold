#!/usr/bin/env python3
"""V2-F2D's admission: the failure rule of section 6 and the roster resolution of section 3.5 (steps 1 and 3 of
section 6's order).

Every fetched file has one owner, from the path and roster mapping the inputs revision supplies:
- ``required``: a required input or common reference;
- ``shared``: a shared prerequisite (the maps, the support reproduction, the model-spread class's output);
- ``block``: a member of an ordinary optional block (C_resp, C_PL,5D), or that block's class verifier output;
- ``nuwro``: a NuWro rerun's file; ``nuwro-saved``: one of the 2 saved NuWro files.
A fetched record that sits in an attempt directory an authenticated receipt of the same member names as
rejected is set aside, unread.
A file the mapping assigns to nothing is a STOP.

Outcomes (the failure rule (ii)-(v)): a failure of a required or shared file is a STOP; during admission, a failure
of an optional block's file omits that block whole, and no later check runs on its files; a NuWro rerun's failure,
after the model-spread class has passed, brings in the saved pair if both saved files pass, and otherwise omits the
NuWro lines; after the roster freezes, any failure on a kept input is a STOP.

The checks themselves (digests, receipts, class outputs, controls 9 and 10) are v2_f2d_grade's and v2_f2d_stage's.
This module only orders them and decides what a failure does.

MEASURES: nothing. CANNOT AUTHORIZE: a grade, or any change to a rule.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Callable, Iterable

KINDS = ("required", "shared", "block", "nuwro", "nuwro-saved")
OPTIONAL_BLOCKS = ("C_resp", "C_PL5D")
BLOCK_SIZES = {"C_resp": 8, "C_PL5D": 6}      # 8 species unfolds; 3 period unfolds and 3 period truths (section 3.5)


class Stop(RuntimeError):
    """A run-wide STOP: nothing past the failed step is written; reported unrepaired to the director."""


@dataclass(frozen=True)
class Owner:
    """``evidence`` marks a block's class verifier output: owned by the block, and not one of its roster members."""
    kind: str
    member: str
    block: str | None = None
    evidence: bool = False

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"unknown owner kind {self.kind!r}")
        if (self.kind == "block") != (self.block in OPTIONAL_BLOCKS):
            raise ValueError(f"owner {self.member!r}: a block owner needs one of {OPTIONAL_BLOCKS}, and only it")
        if self.evidence and self.kind != "block":
            raise ValueError(f"owner {self.member!r}: only a block owns class evidence")


@dataclass(frozen=True)
class Located:
    """A fetched file's place: its member and, for a rerun file, the attempt directory it sits in."""
    member: str
    attempt: str | None = None


def classify(fetched: Iterable[str], mapping: dict[str, Located], owners: dict[str, Owner],
             accepted: dict[str, str], rejected: dict[str, set[str]]
             ) -> tuple[dict[str, Owner], list[str], dict[str, str]]:
    """The failure rule (i). ``mapping`` places each file; ``owners`` gives each member's owner. ``accepted`` and
    ``rejected`` give, per member, the attempts its receipt accepts and rejects, and must hold only members whose
    receipt was AUTHENTICATED first (the manifest by its pin, the receipt by the manifest's sha256). A member whose
    receipt is missing or corrupt is absent from both, so its records stay with its owner.

    Conflicting attempt evidence (an attempt both accepted and rejected, or a rejected list that is not a set of
    distinct ids) sets nothing aside for that member: the conflict is returned, for its owner's outcome. Returns
    (owner of each kept file, files set aside, conflicts by member)."""
    conflicts = {}
    for m, rej in rejected.items():
        if not isinstance(rej, (set, frozenset)):
            conflicts[m] = "its rejected attempts are not a set of distinct ids"
        elif m in accepted and accepted[m] in rej:
            conflicts[m] = f"attempt {accepted[m]} is both accepted and rejected"
    unknown = sorted((set(accepted) | set(rejected)) - set(owners))
    if unknown:
        raise Stop(f"receipts for members the mapping does not hold: {unknown}")
    out, aside = {}, []
    for f in sorted(set(fetched)):
        loc = mapping.get(f)
        if loc is None or loc.member not in owners:
            raise Stop(f"{f}: a fetched file the mapping assigns to nothing")
        if (loc.member not in conflicts and loc.attempt is not None
                and loc.attempt in rejected.get(loc.member, set()) and in_attempt(f, loc.attempt)):
            aside.append(f)
            continue
        out[f] = owners[loc.member]
    return out, aside, conflicts


def in_attempt(path: str, attempt: str) -> bool:
    """Whether ``path`` lies inside the attempt directory ``attempt`` names: ``reruns/<class>/<attempt>/...``, the
    attempt id being the directory's path below ``reruns/<class>/`` (the pin manifest's definition). A record the
    mapping places in an attempt it does not sit in is no record the receipt names: it stays with its owner."""
    parts, a = path.split("/"), attempt.split("/")
    if any(x in ("", ".", "..") for x in a):
        return False
    return len(parts) > 2 + len(a) and parts[0] == "reruns" and parts[2:2 + len(a)] == a


@dataclass
class Admission:
    """One run's admission ledger: the omissions, the NuWro choice, and the frozen roster."""
    owners: dict[str, Owner]
    omitted: dict[str, dict] = field(default_factory=dict)          # block -> {member, check, detail}
    nuwro: str | None = None                                        # "rerun", "saved" or "omitted"
    nuwro_reason: dict | None = None
    model_spread_pass: bool = False
    frozen: str | None = None                                       # sha256 of the frozen roster
    resolved: set = field(default_factory=set)                      # optional blocks resolve_block has decided
    _in_nuwro: bool = False

    def __post_init__(self):
        for m, o in self.owners.items():
            if o.member != m:
                raise Stop(f"owner table: {m!r} names member {o.member!r}")
        for b in OPTIONAL_BLOCKS:
            n = len(self.block_members(b))
            if n not in (0, BLOCK_SIZES[b]):
                raise Stop(f"block {b}: the mapping lists {n} roster members, not {BLOCK_SIZES[b]} (no partial block)")
        n_rerun, n_saved = len(self.kind_members("nuwro")), len(self.kind_members("nuwro-saved"))
        if n_rerun not in (0, 2) or n_saved != 2:
            raise Stop(f"the mapping lists {n_rerun} NuWro reruns (0 or 2) and {n_saved} saved NuWro files (2)")

    def kind_members(self, kind: str) -> list[str]:
        return sorted(m for m, o in self.owners.items() if o.kind == kind)

    def block_members(self, block: str, evidence: bool = False) -> list[str]:
        return sorted(m for m, o in self.owners.items()
                      if o.kind == "block" and o.block == block and (evidence or not o.evidence))

    def fail(self, member: str, check: str, detail: str = "") -> None:
        """Route one failed check on ``member`` to its outcome."""
        o = self.owners.get(member)
        what = f"{member}: {check}" + (f" ({detail})" if detail else "")
        if o is None:
            raise Stop(f"{what}: a member the mapping assigns to nothing")
        if self.frozen is not None:
            if o.kind == "block" and o.block in self.omitted:
                return                                              # an omitted block's files are not checked again
            if o.kind in ("nuwro", "nuwro-saved") and not self.nuwro_kept(o.kind):
                return
            raise Stop(f"{what}: a failure on a kept input after the roster froze")
        if o.kind == "block":
            self.omitted.setdefault(o.block, {"member": member, "check": check, "detail": detail})
            return
        if o.kind in ("nuwro", "nuwro-saved"):
            if not (self.model_spread_pass and self._in_nuwro):
                raise Stop(f"{what}: a NuWro file failed outside the NuWro rule")
            raise _NuwroFailure(o.kind, what)
        raise Stop(f"{what}: a {o.kind} input failed")

    def nuwro_kept(self, kind: str) -> bool:
        return (kind == "nuwro" and self.nuwro == "rerun") or (kind == "nuwro-saved" and self.nuwro == "saved")

    def require_model_spread(self, ok: bool, detail: str = "") -> None:
        """Step 3's first check: the model-spread class's C-COMPLETE PASS is a shared prerequisite."""
        if not ok:
            raise Stop(f"model-spread class: C-COMPLETE is not PASS ({detail})")
        self.model_spread_pass = True

    def resolve_block(self, block: str, checks: list[tuple[str, Callable[[str], list[str]]]]) -> bool:
        """Run every acceptance check on the block's whole roster from the mapping, its class evidence included,
        stopping at the block's first failure. An absent member fails the caller's presence check. True if kept."""
        if block not in OPTIONAL_BLOCKS:
            raise Stop(f"{block!r} is not an optional block")
        if not self.model_spread_pass:
            raise Stop(f"block {block} resolved before the model-spread class passed (step 3's order)")
        if block in self.resolved:
            raise Stop(f"block {block} resolved twice")            # freeze needs both resolved: none after it
        if not checks:
            raise Stop(f"block {block}: no acceptance check given")
        if not self.block_members(block):
            self.omitted.setdefault(block, {"member": "-", "check": "roster", "detail": "no member in the mapping"})
        else:
            self._check_block(block, checks)
        self.resolved.add(block)            # only once every check has returned: a check that raises leaves it open
        return block not in self.omitted

    def _check_block(self, block: str, checks: list[tuple[str, Callable[[str], list[str]]]]) -> None:
        members = self.block_members(block, evidence=True)
        for name, check in checks:
            for m in members:
                if block in self.omitted:
                    return
                for problem in check(m):
                    self.fail(m, name, problem)

    def resolve_nuwro(self, checks: list[tuple[str, Callable[[str], list[str]]]],
                      saved_checks: list[tuple[str, Callable[[str], list[str]]]]) -> str:
        """Section 3.5's NuWro rule, after the model-spread PASS: the reruns if every check passes; otherwise the saved
        pair if both saved files pass their pins and schemas; otherwise the NuWro lines are omitted, named."""
        if not self.model_spread_pass:
            raise Stop("the NuWro pair resolved before the model-spread class passed")
        if self.frozen is not None or self.nuwro is not None:
            raise Stop("the NuWro pair resolved twice, or after the roster froze")
        if not checks or not saved_checks:
            raise Stop("the NuWro rule needs its admission checks and the saved pair's pin and schema checks")
        reruns, saved = self.kind_members("nuwro"), self.kind_members("nuwro-saved")
        self._in_nuwro = True
        try:
            return self._nuwro(reruns, checks, saved, saved_checks)
        finally:
            self._in_nuwro = False

    def _nuwro(self, reruns, checks, saved, saved_checks) -> str:
        try:
            if len(reruns) != 2:
                raise _NuwroFailure("nuwro", "the NuWro reruns are not in the mapping")
            for name, check in checks:
                for m in reruns:
                    for problem in check(m):
                        self.fail(m, name, problem)
            self.nuwro = "rerun"
            return self.nuwro
        except _NuwroFailure as exc:
            self.nuwro_reason = {"rerun": str(exc)}
        try:
            for name, check in saved_checks:
                for m in saved:
                    for problem in check(m):
                        self.fail(m, name, problem)
            self.nuwro = "saved"
        except _NuwroFailure as exc:
            self.nuwro_reason["saved"] = str(exc)
            self.nuwro = "omitted"
        return self.nuwro

    def freeze(self) -> dict:
        """Freeze the grading roster: every required and shared member, each kept optional block's members, and the
        NuWro choice's members. Returns the roster with its sha256."""
        if self.frozen is not None:
            raise Stop("the roster is already frozen")
        if not self.model_spread_pass or self.nuwro is None:
            raise Stop("the roster froze before the model-spread PASS and the NuWro rule")
        unresolved = [b for b in OPTIONAL_BLOCKS if b not in self.resolved]
        if unresolved:
            raise Stop(f"the roster froze before blocks {unresolved} were resolved")
        kept = sorted(m for m, o in self.owners.items()
                      if o.kind in ("required", "shared")
                      or (o.kind == "block" and o.block not in self.omitted)
                      or (o.kind in ("nuwro", "nuwro-saved") and self.nuwro_kept(o.kind)))
        roster = {"members": kept, "omitted": {b: self.omitted[b] for b in sorted(self.omitted)},
                  "nuwro": self.nuwro, "nuwro_reason": self.nuwro_reason}
        self.frozen = hashlib.sha256(json.dumps(roster, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return {**roster, "sha256": self.frozen}

    def kept(self, member: str) -> bool:
        o = self.owners[member]
        if o.kind in ("required", "shared"):
            return True
        if o.kind == "block":
            return o.block not in self.omitted
        return self.nuwro_kept(o.kind)


class _NuwroFailure(Exception):
    def __init__(self, kind: str, what: str):
        super().__init__(what)
        self.kind = kind
