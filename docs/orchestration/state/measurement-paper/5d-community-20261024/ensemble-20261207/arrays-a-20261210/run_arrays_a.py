#!/usr/bin/env python3
"""ENSEMBLE §7 item 1 (A), one class (``CLASSES``: universes, seeds, universes139, cresp135, setA, cresp139, setA139,
setA139b2, setA139b3, setA139b4, laterals139, periods139,
seeds139): the array job driver. One class table, run as Slurm arrays of members
under the bound plan, every gate checked in code. Built from ll5d-launch's driver (the passes, the plan, the debug
receipt and its sacct gate, the witness rule) and pilot-c's runner (the data wrapper's members, their verdict rule,
C-REPEAT), whose functions it imports (``run_pilot``, FROZEN) rather than copies.

    python3 -I -B run_arrays_a.py --pass preflight --class universes --pw PW --wrapper W --producer PROD \\
        --table T.json:SHA --plan P.json:SHA --debug-receipt ABSPATH:SHA
    ... --pass first                    (the table step: the shared kinematics table, once, before the arrays)
    ... --pass main   [--task K]        (array element K; K defaults to SLURM_ARRAY_TASK_ID)
    ... --pass repeat [--task K]        (C-REPEAT witness of main element K's FIRST member, on ANOTHER node)
    ... --pass debug  (no --plan, no --debug-receipt)   (the real-entrypoint smoke, in a DEBUG PW only)

EXIT: 0 every check passed; 2 a refusal before or around the run (stderr ``STOP: <why>``); 3 the pass ran and a
member, the table step or C-REPEAT failed.

GATES (every pass, before anything runs; each a refusal, rc 2):
* the table and the plan are named with their sha256, and the table's is the one the deploy's committed
  ``tables/SHA256SUMS`` names (a direct invocation cannot bring other table bytes);
* the table is the class's frozen roster: ``n_members`` members, each named once, each a ``manifest_ensemble`` row of the
  pinned RELEASE-MANIFEST.tsv by product name and sha256 (re-read in W);
* every committed input a member names (its ``inputs_sha256``: argv.json, relocation.json, read-pins.json) re-hashes
  in W, and each reference product re-hashes to its ``reference_sha256``;
* the producer clone: every file of every member's ``code_sha256`` hashes to it (the clone is ONE commit, the table's);
* every read (staged inputs, bank weights, the flux file) and every absolute cmd token is tested against the 36
  protected paths of the pinned fence before it is touched, and refused if it names the staged root's ``.tape``
  (``run_pilot.check_blinding``); each receipted read has the receipt's size and mtime_ns (lstat);
* the plan (every pass but debug): every field bound (no null); the pilot gate (pilot-c's real-submit verdict, a
  committed file) and the cap (``cap_arrays_a.cap_gate``: the arrays' held node-h at full time limits within the
  reservation and the director's cap); the debug receipt is a PASS of THIS class on THIS table, producer and code at
  the deploy's merge commit, and (preflight, on the login node) its sacct job is a COMPLETED debug-QOS job of the
  receipt's PW.

THE PASSES. ``first`` runs the table step (the table's ``table.cmd``) once in ``PW/first/`` and records the table's
sha256; ``main`` and ``repeat`` require a PASSING preflight and first in this PW on the same table and plan, and read
that table after re-hashing it. ``main`` runs task K's members (``members_per_task`` of them, table order) in waves of
``run_pilot.LANES``, each one srun step (4 lanes x 32 CPUs, ``--gres=none``: a step with no GRES option takes all four
of the job's GPUs, as pilot-c's smoke 62927881 showed; no member uses a GPU). ``repeat`` re-runs main element K's FIRST
member on another node (one witness per array task; the class has one writer) and passes ``run_pilot.c_repeat``.

A MEMBER's verdict is PASS only if ALL hold: rc 0; its run record (``run.json``) says PASS (pilot-c's data-row rule,
``run_pilot.read_record``); its ``product/`` holds exactly one ``*.npz``, named as its reference; its column and union
side file exist (``product/ensemble-columns/*.npz``, ``product/ensemble-union/*.npz``). A failed member is reported,
never repaired or retried.

THE DEBUG PASS (Joseph's rule via the director, 2026-12-09: before a production submit, the job's ACTUAL entrypoint
with its real argv on real inputs, rc 0 in a receipt). ``ensemble_data`` has no ENS_DRY_RUN stop, so this pass runs
REAL members, as pilot-c's smoke did: the table step, then ``DEBUG_MEMBERS`` (one of each argv shape: a Flux universe
with read-pins, a GEANT universe on ``--weights-dir``, MinosEfficiency, 2p2h) as one wave, through the same
``step_cmd`` and verdict rule as ``main``. Only in a DEBUG PW (``ensemble-debug-arraysa-<class>-<UTC>`` holding
``ENS-DEBUG-PW.json``); every other pass refuses a debug PW, and nothing reads a debug PW's products. Its receipt is
``debug/debug-run.json`` (``ensemble-arrays-a-debug/1``).

Class ``universes139`` (DEF 139 production; README "The class: universes139") is REFERENCE-FREE: ``check_table_139``
binds each member to the frozen ensemble-roster/1, its D3 validation and its pinned reads; ``census_139`` hashes every
read in preflight and debug and compares ``lstat`` with that census in every later pass; a member passes only if its
run.json ``reads`` equal the table's. Its first pass also runs the table's 7 C-ANCHOR reproductions (D1) after the
table step, so a failed anchor stops ``main`` through ``afterok``.

Writes only under PW: ``preflight/``, ``first/``, ``main/task-<K>/``, ``repeat/task-<K>/``, ``debug/``, each refusing
an existing directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import socket
import stat
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent / "pilot-20261208"
for _p in (HERE, PILOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import cap_arrays_a as cap  # noqa: E402
import run_pilot as rp  # noqa: E402
import check_packing_arrays_a as cp  # noqa: E402  (fetch_sections: the top-level fetch reader)

PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210"
PILOT_REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/run_pilot.py"
TABLE_SCHEMA = "ensemble-arrays-a/1"
PLAN_SCHEMA = "ensemble-arrays-a-plan/1"
RUN_SCHEMA = "ensemble-arrays-a-run/1"
DEBUG_RECEIPT = "ensemble-arrays-a-debug/1"
CLASSES = {"universes": {"n_members": 175, "writer": "s5p_universe", "manifest_ensemble": "universes"},
           # KI-113 (the director's ruling (5), 2026-12-12): every seeds member is a fix validation (fixval_route)
           "seeds": {"n_members": 80, "writer": "s5p_numerics", "manifest_ensemble": "C_seed", "fixval": True},
           # DEF 139 production (make_arrays_a_tables.py build_universes_139): reference-free, the frozen
           # ensemble-roster/1, in place on eav139's inputs; its first pass also runs the 7 C-ANCHOR reproductions
           "universes139": {"n_members": 175, "writer": "s5p_universe", "roster_class": "universes",
                            "definition": "139", "job_tag": "u39", "n_anchors": 7},
            # C_resp's DEF 135 validation (make_arrays_a_tables.py build_cresp135): ONE member of the frozen roster's
            # 11 C_resp rows, by C-BIND; its reads are the tape-stage copies, re-hashed by the census (no staging
            # receipt row with mtime_ns exists for them)
            "cresp135": {"n_members": 1, "writer": "s5p_numerics", "manifest_ensemble": "C_resp", "census": True,
                         "roster_members": ("mp1s1_zero_b-_j-.npz",), "attempts": "attempts-cresp"},
            # LANE 2 (the director's ruling (1), 2026-12-12): set A's C-SAMECODE validation, ONE fix-validated member
            # (pilot-c's m1) on P'' (abdc88c5 + the fix's declared files, tag producer-abdc88c5-ki113); its roster is
            # exactly ``roster_members`` of the C_stat set A rows, not all of them
            "setA": {"n_members": 1, "writer": "s5p_numerics", "manifest_ensemble": "C_stat set A", "fixval": True,
                     "roster_members": ("data_b1_j101.npz",), "attempts": "attempts-setA"},
            # C_resp's DEF 139 array (make_arrays_a_tables.py build_cresp139): all 11 rows, each a DEF 139
            # reproduction by C-BIND against its U-B 2e product (the committed 139 roster, never the 135 digests), one
            # kinematics table per member's dump (ENSEMBLE §403); a census class like cresp135. Its member budget is
            # U-B's longest 2e step (1033.5 s, fetch-20261213-ub lane 5 steps.json) x 1.25, not pilot-c's
            "cresp139": {"n_members": 11, "writer": "s5p_numerics", "manifest_ensemble": "C_resp", "census": True,
                         "roster139": True, "per_member_tables": True, "job_tag": "c39", "member_budget_s": 1292,
                         "attempts": "attempts-cresp139"},
            # set A's DEF 139 production (make_arrays_a_tables.py build_setA139; DIR-RULING-SETA139-SCOPE-20261215 (a)):
            # the 50 C_stat bootstrap rows, reference-free through ens_data_fix.py --reference-free on P'' (fixval_free),
            # C-SAMECODE against the ONE setA fix validation; no anchors (the U-A comparison is DECLARED, not a gate)
            "setA139": {"n_members": 50, "writer": "s5p_numerics", "roster_class": "C_stat set A", "definition": "139",
                        "job_tag": "a39", "validations": ("setA",), "fixval_free": True},
            # set A's added replicas b51-b2000 (DIR-RULING SETA139-BATCHES-1222; make_setA139_batch_tables.py): setA139's
            # class over a later range, each batch on its own frozen roster (SA139_BATCHES). ``argv_rule``: no argv.json
            # is committed; the driver derives each member's from the ONE committed template, refuses unless its sha256
            # is the roster row's, and writes it under the pass's own root (place_argvs)
            "setA139b2": {"n_members": 640, "writer": "s5p_numerics", "roster_class": "C_stat set A", "definition": "139",
                          "job_tag": "a39b2", "validations": ("setA",), "fixval_free": True, "argv_rule": True},
            "setA139b3": {"n_members": 640, "writer": "s5p_numerics", "roster_class": "C_stat set A", "definition": "139",
                          "job_tag": "a39b3", "validations": ("setA",), "fixval_free": True, "argv_rule": True},
            "setA139b4": {"n_members": 670, "writer": "s5p_numerics", "roster_class": "C_stat set A", "definition": "139",
                          "job_tag": "a39b4", "validations": ("setA",), "fixval_free": True, "argv_rule": True},
            # the laterals' DEF 139 production (make_arrays_a_tables.py build_laterals139; laterals139 stage 2): the 10
            # frozen-roster lateral rows, reference-free on binding 2's patched dumps and stage 1's rebound backgrounds
            # (inputs-139-rebind.json, DIR-RULING-INPUTS-139-REBIND-20261216), C-SAMECODE against §8 run 3 (the
            # latredump PW, producer c1cba7bf); one kinematics table per dump; no anchors (no 139 lateral unfold exists)
            "laterals139": {"n_members": 10, "writer": "s5p_numerics", "roster_class": "laterals", "definition": "139",
                            "job_tag": "l39", "validations": ("laterals",), "per_member_tables": True,
                            "member_budget_s": 1050},
            # the run periods' DEF 139 production (make_arrays_a_tables.py build_periods139;
            # DIR-RULING-PERIODS-P-VALIDATION-20261216): the 33 PA/PB/PC rows, reference-free on P rev 3's patched
            # dumps and stage 1's rebound backgrounds, C-SAMECODE against final-members' P (C_PL,5D, 135 C-BIND, p-only);
            # 5b_ALL is the ONE C-ANCHOR, a DEF 139 C-BIND against U-B lane 0's 1065176a; one table per dump (4)
            "periods139": {"n_members": 33, "writer": "s5p_numerics", "roster_class": "C_PL,5D", "definition": "139",
                           "job_tag": "p39", "n_anchors": 1, "anchor_read_pins": False, "validations": ("periodP",),
                           "per_member_tables": True},
            # the run periods' KI-113 fix validation (make_periods_fix_table.py; DIR-RULING PERIODS139-RERUN-1222): ONE
            # C_PL,5D bootstrap product remade on the seeds' M', on cov2d's staged copies. Its reference is on tape, so it
            # is the staged copy (``staged_reference``), and its members run ens_period_fix.py (``fix_route``)
            "periodsfix": {"n_members": 1, "writer": "s5p_numerics", "manifest_ensemble": "C_PL,5D", "fixval": True,
                           "roster_members": ("5b_PC_b3001_j-.npz",), "attempts": "attempts-periodsfix",
                           "job_tag": "pfx", "fix_route": "nd-unfolding/ensemble/periodfix/ens_period_fix.py",
                           "staged_reference": "/pscratch/sd/j/josephrb/ensemble-periodsfix-stage-20261222/"
                                               "5b_PC_b3001_j-.npz"},
            # periods139's 30 bootstrap replicas rerun with the KI-113 fix (make_periods_fix_table.py build_rerun; the same
            # ruling): the committed periods139 table's members but its 3 centrals and its anchor, on periodsfix's
            # validation, producer and route (check_periods139r); rows of the same frozen 33-row roster (``roster_only``)
            "periods139r": {"n_members": 30, "writer": "s5p_numerics", "roster_class": "C_PL,5D", "definition": "139",
                            "job_tag": "p39r", "validations": ("periodsfix",), "per_member_tables": True,
                            "fixval_free": True, "fix_route": "nd-unfolding/ensemble/periodfix/ens_period_fix.py",
                            "roster_only": r"5b_P[ABC]_b[0-9]+_j-"},
           # the seeds' DEF 139 production (make_arrays_a_tables.py build_seeds139; DIR-RULING-SEEDS135-RUN-1218,
           # DIR-RULING-SEEDS135-FETCH-B-1218): the 80 C_seed rows, reference-free through ens_data_fix.py
           # --reference-free on the seeds' fixed producer (fixval_free), C-SAMECODE against seeds135's main element 0
           # witness (S1seed45_b1_j101), on setA139's two reads; no anchors (no DEF 139 seed unfold exists)
           "seeds139": {"writer": "s5p_numerics", "n_members": 80, "roster_class": "C_seed", "definition": "139",
                        "job_tag": "s39", "validations": ("seeds",), "fixval_free": True}}
#: the run periods' KI-113 fix route: ens_data_fix.py with one lookup replaced (DIR-RULING PERIODFIX-WRAPPER-1222); no
#: other class may name it
PERIODFIX = CLASSES["periodsfix"]["fix_route"]
#: classes with no committed table yet (fill_arrays_a_pins.PENDING binds the same set; the login stops at "copy the
#: class table"): setA139's table waits on the COMMITTED fetch of the setA fix validation's PASS (the director,
#: 2026-12-15: no set A 139 table exists or is cited before then); laterals139's and periods139's on laterals139
#: stage 1's committed fetch (their rebound backgrounds' digests), periods139's also on P's committed p-only fetch;
#: seeds139's on the committed read-only (re-)fetch of the seeds135 production PW (DIR-RULING-SEEDS135-FETCH-B-1218;
#: LANDED 2026-12-19 from the re-fetch at main 744d1fd7, fetch-20261219T185937Z). setA139 LANDED 2026-12-22 (fetch-20261222T052153Z)
#: and periods139r the same day (periodsfix-fetch-20261222T135445Z). None waits now
PENDING_TABLES = ()
#: one member of each argv shape (make_arrays_a_tables.py): read-pins (Flux), --weights-dir (GEANT, MinosEfficiency),
#: plain bank (2p2h); the table's 175 are 100 read-pins, 8 --weights-dir, 67 plain
#: seeds: every member has ONE argv shape (s5p_numerics, one --pairs=b:j); one member per estimator seed, from both
#: task lines of each seed (tasks-seed.tsv:2-9)
DEBUG_MEMBERS = {"universes": ("S1_Flux_0", "S1_GEANT_Neutron_1", "S1_MinosEfficiency_0", "S1_2p2h_0"),
                 "seeds": ("S1seed45_b1_j101", "S1seed48_b11_j111", "S1seed51_b10_j110", "S1seed54_b20_j120"),
                 # the same four argv shapes, each on its own D3 validation (Flux, --weights-dir x2, plain bank)
                 "universes139": ("S1_Flux_0", "S1_GEANT_Neutron_1", "S1_MinosEfficiency_0", "S1_2p2h_0"),
                 "cresp135": ("mp1s1_zero_b-_j-",),
                 # its one member: the smoke runs the real member once before the arrays
                 "setA": ("data_b1_j101",),
                 # U-B's slowest 2e unfold (lane 5, 1033.5 s): the smoke confirms the budget on the worst case
                 "cresp139": ("mp1s1_other_p1_b-_j-",),
                 # the fix validation's own member, now at DEF 139 through the reference-free route
                 "setA139": ("data_b1_j101",),
                 # each batch's first member: one argv shape, and the member whose argv makes the kinematics table
                 "setA139b2": ("data_b51_j151",), "setA139b3": ("data_b691_j791",), "setA139b4": ("data_b1331_j1431",),
                 # a MINOS band (released by ERRATUM §10.11) and a pilot-2 dump: two of the three admission routes
                 "laterals139": ("lat_Muon_Energy_MINOS_1_b-_j-", "lat_BeamAngleX_1_b-_j-"),
                 # one member on each period's dump, central and bootstrap rows: each of the three tables is made
                 "periods139": ("5b_PA_b-_j-", "5b_PB_b2001_j-", "5b_PC_b3010_j-"),
                 "periodsfix": ("5b_PC_b3001_j-",),
                 # each period's first replica: each of the three tables is made
                 "periods139r": ("5b_PA_b1001_j-", "5b_PB_b2001_j-", "5b_PC_b3001_j-"),
                 # the seeds' four: one member per estimator seed, now at DEF 139 through the reference-free route
                 "seeds139": ("S1seed45_b1_j101", "S1seed48_b11_j111", "S1seed51_b10_j110", "S1seed54_b20_j120")}
DRY_ENV = "ENS_DRY_RUN"                  # never set by this driver; refused if inherited (no dry run exists here)
# exactly the classes login names its debug PW after (setA has a capital: read 1 of LANE 2, BLOCKER)
DEBUG_PW = re.compile(r"ensemble-debug-arraysa-(?:" + "|".join(map(re.escape, CLASSES)) + r")-\d{8}T\d{6}Z")
DEBUG_MARKER = "ENS-DEBUG-PW.json"
DONE_MARKER = "ensemble_data.done"              # ensemble_data.DONE (its publish_verdict)
DONE_SCHEMA = "ensemble-data/1"                 # ensemble_data.SCHEMA, the done marker's schema
SET_FIELDS = ("members_per_task", "time_limit", "repeat_time_limit", "first_time_limit", "array_max_concurrent",
              "reservation_node_h", "cap_node_h", "scratch_need_kib", "run_tag", "basis")
PLAN_GATES = {"pilot_pass"}
#: the pilot verdict's own words (pilot-c-run-20261209/submit-verdict-20261210.txt, line 1)
PILOT_PASS_LINE = re.compile(r"pilot-c REAL SUBMIT VERDICT \([^()]*\): PASS by the stated rule \(\d{4}-\d{2}-\d{2}\)\.")
TABLE_REL = re.compile(r"table/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*")
HEX64 = re.compile(r"[0-9a-f]{64}")
Refused = rp.Refused
GRES_NONE = "--gres=none"
#: run_pilot.SRUN (FROZEN, without it) plus --gres=none (the director, 2026-12-10; ll5d-launch's SRUN)
SRUN = [*rp.SRUN, GRES_NONE]
SACCT_FIELDS = ("JobID", "JobName", "Account", "QOS", "TimelimitRaw", "State", "ExitCode", "NodeList", "SubmitLine")
DEBUG_QOS = ("debug", "gpu_debug")
#: the smoke's confirmation of the plan's time limits: pilot-c's longest member step (799 s) x 1.25
MEMBER_BUDGET_S = 999
#: how often a wave's steps are polled for their end (a recorded step time is late by at most this, plus the launch)
POLL_S = 1.0


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def table_name(cls: str) -> str:
    """The class's committed table file (make_arrays_a_tables.py --class)."""
    return f"arrays-a-{cls}.json"


def job_names(cls: str) -> dict:
    """The Slurm job names of each pass (a new job-name family: every fence must hear of it before a GO). The tag is
    the class's first three letters, except where that would repeat another class's (universes139: u39)."""
    tag = CLASSES[cls].get("job_tag", cls[:3])
    return {"debug": f"ensarradbg_{tag}", "first": f"ensarra_first_{tag}", "main": f"ensarra_main_{tag}",
            "repeat": f"ensarra_rep_{tag}"}


def member_budget_s(cls: str) -> float:
    """The smoke's per-member time confirmation: MEMBER_BUDGET_S, or the class's own measured budget."""
    return CLASSES[cls].get("member_budget_s", MEMBER_BUDGET_S)


def table_specs(table: dict, cls: str) -> list[dict]:
    """The class's kinematics-table steps, each {path, cmd, member}: the ONE shared table (member None), or one per
    member for a per-dump class (``tables``; check_table has checked them). A DEF 139 per-dump class's step also
    lists ``members``, every member and anchor on that dump (its ``member`` is then the dump's key)."""
    if CLASSES[cls].get("per_member_tables"):
        return list(table["tables"])
    return [{**obj(table.get("table")), "member": None}]


def spec_members(t: dict) -> list[str]:
    """The members (and anchors) that read table step ``t``: its ``members``, or its one ``member``."""
    return list(t["members"]) if "members" in t else [t["member"]]


def debug_table_steps(table: dict, cls: str) -> set[str]:
    """A per-dump class's debug job's table steps: the steps its DEBUG_MEMBERS read, by each step's ``member`` key."""
    want = set(DEBUG_MEMBERS[cls])
    return {t["member"] for t in table_specs(table, cls) if want & set(spec_members(t))}


def reference_free(cls: str) -> bool:
    return CLASSES[cls].get("definition") == "139"


def census_class(cls: str) -> bool:
    """A class whose reads the census re-hashes (in place, or staged with no receipt row): DEF 139, or a flagged one."""
    return reference_free(cls) or CLASSES[cls].get("census") is True


# ------------------------------------------------------------------------------------------------ named inputs

#: the data wrapper's options whose value is a JSON file it reads (its argparse; the roster uses all three)
JSON_OPTS = ("--argv-json", "--relocation", "--read-pins")


def unique_keys(pairs):
    """json object_pairs_hook: a duplicated key is refused, never collapsed (read 3, #3)."""
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise Refused(f"a JSON object repeats a key: {sorted(k for k in set(keys) if keys.count(k) > 1)}")
    return dict(pairs)


def obj(x) -> dict:
    """x if it is a dict, else {}: a record field of another type reads as absent and is refused, never crashes
    (eav139's tests, F4)."""
    return x if isinstance(x, dict) else {}


def load_named(spec: str, schema: str) -> tuple[dict, dict]:
    path, sep, digest = str(spec).rpartition(":")
    if not sep or not HEX64.fullmatch(digest):
        raise Refused(f"{spec}: expected PATH:SHA256")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise Refused(f"{path} is not {digest}")
    doc = json.loads(raw)
    if doc.get("schema") != schema:
        raise Refused(f"{path}: schema {doc.get('schema')!r}, not {schema}")
    return doc, {"path": str(Path(path).resolve()), "sha256": digest}


def committed(wrapper: Path, ref, what: str) -> bytes:
    if not (isinstance(ref, dict) and isinstance(ref.get("path"), str) and HEX64.fullmatch(str(ref.get("sha256")))):
        raise Refused(f"UNBOUND: {what} needs a committed {{path, sha256}}")
    p = Path(ref["path"])
    if p.is_absolute() or ".." in p.parts:
        raise Refused(f"{what}: {p} is not a repository-relative path")
    raw = (wrapper / p).read_bytes()
    if hashlib.sha256(raw).hexdigest() != ref["sha256"]:
        raise Refused(f"{what}: {p} is not {ref['sha256']}")
    return raw


#: one tables/SHA256SUMS line, exactly as the login checks it (read 1 of the seeds widening, MINOR 3)
SUMS_LINE = re.compile(r"([0-9a-f]{64})  ([A-Za-z0-9_.+-]+)")


def committed_sums(wrapper: Path) -> dict:
    """tables/SHA256SUMS as {name: sha256}: one '<sha256>  <name>' line per table, each name once."""
    lines = (wrapper / PKG / "tables" / "SHA256SUMS").read_text().splitlines()
    sums = [SUMS_LINE.fullmatch(l) for l in lines]
    if not lines or not all(sums) or len({m[2] for m in sums}) != len(sums):
        raise Refused("tables/SHA256SUMS is not one '<sha256>  <name>' line per table, each name once")
    return {m[2]: m[1] for m in sums}


def committed_table(wrapper: Path, table_ref: dict, cls: str) -> None:
    want = committed_sums(wrapper).get(table_name(cls))
    if want is None:                                    # read 2 of setA139: a missing entry refuses on its own
        raise Refused(f"tables/SHA256SUMS does not name {table_name(cls)}")
    if table_ref["sha256"] != want:
        raise Refused(f"the table {table_ref['sha256']} is not the committed tables/SHA256SUMS' {table_name(cls)} {want}")


def sums_digest(wrapper: Path, name: str) -> str:
    """The committed tables/SHA256SUMS digest of the table ``name``."""
    if name not in (sums := committed_sums(wrapper)):
        raise Refused(f"tables/SHA256SUMS does not name {name}")
    return sums[name]


def deploy_blob(wrapper: Path, commit: str, path: str) -> bytes:
    """``git show <commit>:<path>`` in the wrapper clone (login_arrays_a.sh: a full clone at M, so every earlier deploy
    on main is in it); unreadable is cp.GateRefused."""
    if not re.fullmatch(r"[0-9a-f]{40}", str(commit)):
        raise cp.GateRefused(f"{commit!r} is not a 40-hex commit")
    r = subprocess.run(["git", "-C", str(wrapper), "show", f"{commit}:{path}"], stdin=subprocess.DEVNULL,
                       capture_output=True)
    if r.returncode:
        raise cp.GateRefused(f"the deploy {commit} holds no readable {path} (git rc {r.returncode})")
    return r.stdout


def deploy_head(wrapper: Path) -> str:
    """The deploy's merge commit: the wrapper checkout's HEAD, which must be clean (rev 4.6 §6: the smoke runs at the
    SAME merge commit as the submit)."""
    head = subprocess.run(["git", "-C", str(wrapper), "rev-parse", "HEAD"], stdin=subprocess.DEVNULL,
                          capture_output=True, text=True)
    dirty = subprocess.run(["git", "-C", str(wrapper), "status", "--porcelain", "--untracked-files=no"],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True)
    sha = head.stdout.strip()
    if head.returncode or dirty.returncode or not re.fullmatch(r"[0-9a-f]{40}", sha) or dirty.stdout.strip():
        raise Refused(f"the deploy {wrapper} has no clean 40-hex HEAD (rc {head.returncode}/{dirty.returncode})")
    return sha


def code_files(wrapper: Path) -> list[str]:
    """The code this driver and its members run from W: the data wrapper's package (with the fix validation's,
    ``fixval/``, and the run periods' ``periodfix/``) and this package's drivers."""
    ens = sorted(str(p.relative_to(wrapper)) for p in (wrapper / "nd-unfolding" / "ensemble").glob("*.py"))
    ens += sorted(str(p.relative_to(wrapper)) for p in (wrapper / "nd-unfolding" / "ensemble" / "fixval").glob("*.py")
                  if not p.name.startswith("test_"))
    own = [f"{PKG}/run_arrays_a.py", f"{PKG}/cap_arrays_a.py", f"{PKG}/make_arrays_a_tables.py", PILOT_REL, PERIODFIX]
    return [*ens, *own]


def code_digests(wrapper: Path) -> dict:
    return {rel: rp.sha256_file(wrapper / rel) for rel in code_files(wrapper)}


# ----------------------------------------------------------------------------------------------- the table

def check_table(table: dict, cls: str, wrapper: Path) -> list[dict]:
    """The class's frozen roster, re-read in W: the table's members are exactly the manifest's rows of the class."""
    if "fix_route" not in CLASSES[cls] and Path(PERIODFIX).name in json.dumps(table):     # review of #2581, D18
        raise Refused(f"the {cls} table names {PERIODFIX}, the run periods' own fix route")
    if reference_free(cls):
        return check_table_139(table, cls, wrapper)
    spec = CLASSES[cls]
    if table.get("class") != cls or table.get("writer") != spec["writer"]:
        raise Refused(f"the table is class {table.get('class')!r} / writer {table.get('writer')!r}, not {cls}")
    members = table.get("members")
    if not isinstance(members, list) or len(members) != spec["n_members"]:
        raise Refused(f"the table has {len(members) if isinstance(members, list) else members!r} members, not "
                      f"{spec['n_members']}")
    names = [m.get("name") for m in members]
    if len(set(names)) != len(names) or not all(isinstance(n, str) and re.fullmatch(r"[A-Za-z0-9_.+-]+", n)
                                                for n in names):
        raise Refused("a member name is repeated or unsafe")
    raw = committed(wrapper, table.get("manifest"), "the frozen roster (RELEASE-MANIFEST.tsv)").decode()
    lines = raw.splitlines()
    head = lines[0].split("\t")
    col = {k: head.index(k) for k in ("ensemble", "content", "file_name", "sha256")}
    roster = {}
    for line in lines[1:]:
        f = line.split("\t")
        if f[col["ensemble"]] == spec["manifest_ensemble"] and f[col["content"]] == "fine-grid unfold":
            roster[f[col["file_name"]]] = f[col["sha256"]]
    subset = spec.get("roster_members")
    if subset is not None:                       # a validation class runs these rows only, each one a roster row
        if len(subset) != spec["n_members"] or not set(subset) <= set(roster):
            raise Refused(f"{cls}: its roster members {list(subset)} are not {spec['n_members']} rows of the roster")
        roster = {k: roster[k] for k in subset}
    got = {Path(m["reference"]).name: m["reference_sha256"] for m in members}
    if spec.get("roster139"):
        # DEF 139 C-BIND: the members are the frozen roster's rows BY NAME; their references are the committed 139
        # roster's rows (location pscratch:<reference>), and every member's cmd names that roster at DEF 139
        roster = cbind_roster_139(table, members, wrapper, roster)
    if got != roster:
        raise Refused(f"the table's {len(got)} members are not the frozen roster's {len(roster)} {cls} rows")
    if not rp.HEX40.fullmatch(str(table.get("producer_commit"))):
        raise Refused("the table's producer_commit is not 40-hex")
    for m in members:
        if m.get("producer_commit") != table["producer_commit"] or m.get("writer") != spec["writer"]:
            raise Refused(f"{m['name']}: another producer or writer than the table's")
        if not (isinstance(m.get("cmd"), list) and m["cmd"] and all(isinstance(t, str) for t in m["cmd"])):
            raise Refused(f"{m['name']}: cmd must be a non-empty list of strings")
        if f"{m['name']}.npz" != Path(m["reference"]).name:
            raise Refused(f"{m['name']}: its reference is {m['reference']}")
        # the cmd runs what was checked: its writer, reference, digest, producer and its own pinned argv (read 1 of
        # LANE 2, MAJOR: a table could keep these fields and point the cmd elsewhere). Each option is read in either
        # spelling its parser accepts, counted together (read-cresp-2: --argv-json=<path> is one option)
        # (a DEF 139 class's reference is its roster row's absolute pscratch location, checked by cbind_roster_139)
        cmd = m["cmd"]
        staged = spec.get("staged_reference")
        if staged is not None and (m["reference"] != staged or staged not in obj(m.get("reads_receipted"))):
            raise Refused(f"{m['name']}: its reference is not the staged copy {staged}, receipted among its reads")
        ref_want = m["reference"] if spec.get("roster139") or staged else f"{{W}}/{m['reference']}"
        want = {"--writer": spec["writer"], "--reference": ref_want,
                "--expect-reference-sha256": m["reference_sha256"], "--producer-repo": "{PROD}"}
        if {k: producer_option(cmd, k) for k in want} != want or "--reference-free" in cmd:
            raise Refused(f"{m['name']}: its cmd does not run the table's writer, reference, digest and producer")
        # exactly the generator's attempt file (delta read of LANE 2, MAJOR: a pinned alternate path passed)
        argv_want = f"{PKG}/tables/{spec.get('attempts', 'attempts')}/{m['name']}/argv.json"
        if producer_option(cmd, "--argv-json") != f"{{W}}/{argv_want}" \
                or not HEX64.fullmatch(str(obj(m.get("inputs_sha256")).get(argv_want))):
            raise Refused(f"{m['name']}: its --argv-json is not {argv_want} pinned in inputs_sha256")
        if spec.get("census") is True:           # the census re-hashes these; a receipt row would be read by lstat only
            reads = m.get("reads")
            if not (isinstance(reads, dict) and reads and not m.get("reads_receipted")
                    and all(isinstance(p, str) and p.startswith("/") and HEX64.fullmatch(str(d))
                            for p, d in reads.items())):
                raise Refused(f"{m['name']}: a census class member needs reads {{absolute path: sha256}} and no "
                              f"reads_receipted")
    if spec.get("census") is True:
        census_reads_are_the_argv(table, members, wrapper, per_member=spec.get("per_member_tables") is True)
    if spec.get("fixval"):
        fixval_route(table, members, spec.get("fix_route", FIXVAL))
    if spec.get("per_member_tables"):
        per_member_tables(table, members)
    elif not TABLE_REL.fullmatch(str(obj(table.get("table")).get("path"))):
        raise Refused(f"the table step's path {obj(table.get('table')).get('path')!r} is not table/<file name>")
    return members


def cbind_roster_139(table: dict, members: list[dict], wrapper: Path, roster135: dict) -> dict:
    """{file name: sha256} of the class's committed DEF 139 roster, whose names are EXACTLY the frozen roster's rows of
    the class; each member's reference is its row's pscratch location, and its cmd runs DEF 139 on that roster."""
    ref = table.get("roster")
    raw = committed(wrapper, ref, "the class's DEF 139 roster").decode()
    if not raw.endswith("\n") or "\r" in raw:
        raise Refused("the DEF 139 roster is not LF-terminated lines")
    lines = raw.split("\n")[:-1]
    if not lines or lines[0] != "ensemble\tset\tcontent\tfile_name\tsha256\tlocation":
        raise Refused("the DEF 139 roster's header is not ensemble/set/content/file_name/sha256/location")
    rows = {}
    for line in lines[1:]:
        f = line.split("\t")
        if len(f) != 6 or f[0] != "C_resp" or f[2] != "fine-grid unfold" or not HEX64.fullmatch(f[4]) \
                or not f[5].startswith("pscratch:/") or f[3] in rows:
            raise Refused(f"the DEF 139 roster: a malformed or repeated row {line!r}")
        rows[f[3]] = (f[4], f[5][len("pscratch:"):])
    if set(rows) != set(roster135):
        raise Refused(f"the DEF 139 roster's rows {sorted(rows)} are not the frozen roster's {sorted(roster135)}")
    for m in members:
        row = rows.get(Path(str(m.get("reference"))).name)
        if row is None or (m.get("reference_sha256"), m.get("reference")) != row:
            raise Refused(f"{m.get('name')}: its reference is not its DEF 139 roster row")
        cmd = m["cmd"]
        if (one_option(cmd, "--definition", m["name"]), one_option(cmd, "--roster", m["name"]),
                one_option(cmd, "--expect-roster-sha256", m["name"]), one_option(cmd, "--reference", m["name"]),
                one_option(cmd, "--expect-reference-sha256", m["name"])) != \
                ("139", "{W}/" + ref["path"], ref["sha256"], row[1], row[0]):
            raise Refused(f"{m['name']}: its cmd does not run DEF 139 C-BIND on the committed roster and its row")
    return {k: v[0] for k, v in rows.items()}


def per_member_tables(table: dict, members: list[dict]) -> None:
    """A per-dump class (ENSEMBLE §403): ``tables`` holds ONE step per member, in member order, each at a distinct
    table/<file> path, its cmd a DEF 139 --make-table on THAT member's argv file with that member's --input-root set;
    no shared ``table``."""
    specs = table.get("tables")
    if "table" in table or not isinstance(specs, list) or len(specs) != len(members) \
            or not all(isinstance(t, dict) and set(t) == {"member", "path", "cmd"} for t in specs):
        raise Refused("a per-dump class needs tables: one {member, path, cmd} per member, and no shared table")
    paths = [t["path"] for t in specs]
    if len(set(map(str, paths))) != len(paths) or not all(TABLE_REL.fullmatch(str(p)) for p in paths):
        raise Refused(f"the table steps' paths {paths} are not distinct table/<file name>")
    for t, m in zip(specs, members):
        cmd = t["cmd"]
        if t["member"] != m["name"] or m.get("table") != t["path"]:
            raise Refused(f"table step {t['member']!r}: not member {m['name']}'s, at its table path")
        if not (isinstance(cmd, list) and all(isinstance(x, str) for x in cmd)) or cmd.count("--make-table") != 1:
            raise Refused(f"{m['name']}: its table step's cmd is not a --make-table list of strings")
        if (one_option(cmd, "--argv-json", m["name"]), one_option(cmd, "--definition", m["name"])) != \
                (one_option(m["cmd"], "--argv-json", m["name"]), "139") \
                or sorted(cmd_roots(cmd)) != sorted(cmd_roots(m["cmd"])):
            raise Refused(f"{m['name']}: its table step does not read its argv file at DEF 139 with its --input-root set")


#: a census member's producer argv may hold only the MP-1 S1 unfold line's options (mp1_s1_tables.py:51-58), so no
#: other input file (--eavail-ratio, ...) is opened outside the census (read-cresp-2, MAJOR)
CENSUS_ARGV_OPTIONS = ("--npz", "--bkg", "--expect-npz-sha256", "--expect-bkg-sha256", "--config", "--iters",
                       "--construction", "--pairs", "--tag", "--threads", "--out")


def one_option(cmd: list, name: str, who: str) -> str:
    """A wrapper cmd option given EXACTLY once, in either spelling counted together (``--x v`` / ``--x=v``)."""
    hits = [t for t in cmd if t == name or t.startswith(name + "=")]
    value = producer_option(cmd, name) if len(hits) == 1 else None
    if not value:
        raise Refused(f"{who}: {name} is not given exactly once with a value")
    return value


def census_reads_are_the_argv(table: dict, members: list[dict], wrapper: Path, per_member: bool = False) -> None:
    """A census class (read-cresp-1/-2, MAJOR): each member's ``reads`` is EXACTLY the --npz and --bkg its pinned argv
    file names, at that file's --expect-*-sha256, so no input the producer opens escapes the census; the argv file is
    opened only as a plain committed file under W at the pin its inputs_sha256 gives, holds only the MP-1 S1 line's
    options, and equals the table's producer_argv. The table step reads a member's argv file and exactly the members'
    --input-root set."""
    files = set()
    for m in members:
        rel = one_option(m["cmd"], "--argv-json", m["name"])
        pins = m.get("inputs_sha256")
        if not (rel.startswith("{W}/") and isinstance(pins, dict) and rel[len("{W}/"):] in pins):
            raise Refused(f"{m['name']}: its --argv-json is not one pinned file in W")
        argv = json.loads(plain_committed(wrapper, rel[len("{W}/"):], pins[rel[len("{W}/"):]], m["name"]))
        if not (isinstance(argv, list) and all(isinstance(x, str) for x in argv)) or argv != m.get("producer_argv"):
            raise Refused(f"{m['name']}: {rel} is not a list of strings equal to the table's producer_argv")
        extra = sorted({x.split("=", 1)[0] for x in argv if x.startswith("-")} - set(CENSUS_ARGV_OPTIONS))
        if extra:
            raise Refused(f"{m['name']}: its argv gives {extra}, outside the census class's MP-1 S1 options")
        want = {producer_option(argv, "--npz"): producer_option(argv, "--expect-npz-sha256"),
                producer_option(argv, "--bkg"): producer_option(argv, "--expect-bkg-sha256")}
        if None in want or None in want.values() or len(want) != 2 or want != m["reads"]:
            raise Refused(f"{m['name']}: its reads are not exactly the --npz and --bkg its argv reads, at their pins")
        files.add(rel)
    if per_member:                                 # a per-dump class: per_member_tables checks each step
        return
    tcmd = obj(table.get("table")).get("cmd")
    if not (isinstance(tcmd, list) and all(isinstance(x, str) for x in tcmd)):
        raise Refused("the table step's cmd is not a list of strings")
    targ = one_option(tcmd, "--argv-json", "the table step")
    if targ not in files or {tuple(sorted(cmd_roots(tcmd)))} != {tuple(sorted(cmd_roots(m["cmd"]))) for m in members}:
        raise Refused("the table step does not read a member's argv file with exactly the members' --input-root set")


# setA139's class-defining values (read 1 of #2202, MAJOR 4): check_table_139's internal-agreement checks hold a coherently
# replaced fix, validation, roster, manifest, read set or code set; these pin each to the class
SA139_FIX = (f"{PKG}/fix-files-ki113.json", "47e312ba96c823f95c4269f7f9d2031686496b73c9964d4b2422301b06044e98")
SA139_ROSTER = f"{PKG}/tables/rosters/setA-139.tsv"
SA139_INPUTS = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-139-20261211/"
                "inputs-139.json")
SA139_ROOTS = ["/pscratch/sd/j/josephrb/eav139-b1-run2/out", "/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg"]
SA139_READS = ("/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz",
               "/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz")
SA139_VALIDATION = re.compile(r"/pscratch/sd/j/josephrb/ensemble-arraysa-setA-[0-9]{8}T[0-9]{6}Z/main/task-0/"
                              r"data_b1_j101/ensemble_data\.done")
#: the stage-1 inspect pin ensemble_data.code_pins adds to every member's code set (ensemble_data.py:545-546)
SA139_STAGE1 = ("nd-unfolding/s5p_stage1_inspect.py", "26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71")
#: read 2 of setA139, M4: every member's producer argv is ONE template with its own --pairs=b:100+b, the template the
#: generator derives from s2-num-tasks.tsv lines 6-15 and the inputs-139 pins (json, compact, --pairs={PAIR}); a test
#: binds this digest to make_arrays_a_tables' output
SA139_ARGV_TEMPLATE = "1ced96c4f18aec363d1d75e73eab1623b741565e814795ab3fad01aa46d650c6"
SA139_ATT = f"{PKG}/tables/attempts-setA139"
#: the table step, exactly (the first member's argv; the generator's make_table)
SA139_TABLE_STEP = {"path": "table/of_inputs_5d_v2.table.npz",
                    "cmd": ["{W}/nd-unfolding/ensemble/ensemble_data.py", "--writer", "s5p_numerics", "--argv-json",
                            f"{{W}}/{SA139_ATT}/data_b1_j101/argv.json", "--table", "{TABLE}", "--make-table",
                            "--out-root", "{ROOT}", "--definition", "139",
                            *[x for r in SA139_ROOTS for x in ("--input-root", r)], "--producer-repo", "{PROD}"]}
#: the setA fix validation's committed fetch (a production fetch dir of arrays-a's runs), which the generator read
SA139_FETCH = re.compile(r"docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
                         r"arrays-a-run-[0-9]{8}[a-z0-9-]*/fetch-[0-9]{8}T[0-9]{6}Z/s\.out")


#: setA139 and its batches: class -> (first b, last b, roster, the roster's frozen sha256; setA139's own roster is
#: generated with its table, so its digest is the table's, checked by check_table_139)
SA139_BATCHES = {"setA139": (1, 50, SA139_ROSTER, None),
                 "setA139b2": (51, 690, f"{PKG}/tables/rosters/setA-139-b2.tsv",
                               "f08c1a38ca5e6ba2944d311fd8e3d3ceab45efc31861dac5aa2b062fcbef195b"),
                 "setA139b3": (691, 1330, f"{PKG}/tables/rosters/setA-139-b3.tsv",
                               "2200ed5cebccafcf6709c47956c73b0d62442a204168c83cc527fc2e381ce6d9"),
                 "setA139b4": (1331, 2000, f"{PKG}/tables/rosters/setA-139-b4.tsv",
                               "e4994f143012682f9c8c199902cf57e2ca07c7c8d009d6b3ce05f4768a3c6b99")}
#: the batches' ONE committed argv template: its bytes are the compact json that SA139_ARGV_TEMPLATE digests
SA139_TEMPLATE = f"{PKG}/tables/setA-139-argv-template.json"


#: the classes whose submit takes another class's debug receipt (debug_twin)
DEBUG_OF = {"setA139b3": "setA139b2", "setA139b4": "setA139b2"}


def argv_token(name: str) -> str:
    """An argv_rule member's --argv-json in the table: the file place_argvs writes under the pass's root."""
    return f"{{ARGV}}/{name}.argv.json"


def rule_argvs(cls: str, wrapper: Path) -> dict:
    """{member name: the bytes of its argv.json} of an argv_rule class: the committed template, read at the digest the
    class binds, with the member's own pair, in the generator's json layout (make_arrays_a_tables.dump)."""
    lo, hi, _, _ = SA139_BATCHES[cls]
    tmpl = json.loads(plain_committed(wrapper, SA139_TEMPLATE, SA139_ARGV_TEMPLATE, "set A 139's argv template"))
    if not isinstance(tmpl, list) or tmpl.count("--pairs={PAIR}") != 1:
        raise Refused("set A 139's argv template does not hold its pair once")
    return {f"data_b{b}_j{100 + b}":
            (json.dumps([f"--pairs={b}:{100 + b}" if t == "--pairs={PAIR}" else t for t in tmpl], indent=1,
                        sort_keys=True) + "\n").encode() for b in range(lo, hi + 1)}


def member_argv(m: dict, argvs: dict | None, wrapper: Path) -> list:
    """The member's producer argv, from bytes at its task_argv_sha256 (the roster's): the committed argv.json, or for an
    argv_rule class the derived one, whose cmd must name exactly place_argvs' file and pin no argv.json."""
    rel, want = option_once(m["cmd"], "--argv-json") or "", str(m.get("task_argv_sha256"))
    if argvs is None:
        return json.loads(plain_committed(wrapper, rel[4:], want, f"{m['name']}'s argv.json"))
    raw = argvs.get(m["name"])
    pinned = any(str(k).endswith("argv.json") for k in obj(m.get("inputs_sha256")))
    if raw is None or rel != argv_token(m["name"]) or pinned:
        raise Refused(f"{m['name']}: its --argv-json is not the derived {argv_token(m['name'])}")
    if hashlib.sha256(raw).hexdigest() != want:
        raise Refused(f"{m['name']}: its derived argv.json is not the roster's task argv {want}")
    return json.loads(raw)


FIXVAL = "nd-unfolding/ensemble/fixval/ens_data_fix.py"


def fixval_route(table: dict, members: list[dict], route: str = FIXVAL) -> None:
    """A fix-validated class (the KI-113 fix, the director's ruling (5)): every member runs its class's ``route``
    (ens_data_fix.py; ens_period_fix.py for the run periods) --fix-validation on the table's committed fix record, which the member's inputs_sha256 pins (check_inputs re-hashes
    it in W), then ensemble_data's own arguments; a member run by plain ensemble_data refuses here."""
    fix = obj(table.get("fix"))
    path, sha = fix.get("path"), fix.get("sha256")
    if not (isinstance(path, str) and path.endswith(".json") and HEX64.fullmatch(str(sha))):
        raise Refused("a fix-validated class table names no fix record (path, sha256)")
    head = [f"{{W}}/{route}", "--fix-validation", "--fix-files", f"{{W}}/{path}", "--expect-fix-files-sha256", sha,
            "--"]
    for m in members:
        cmd = m["cmd"]
        if cmd[:len(head)] != head or "--" in cmd[len(head):] or "--reference-free" in cmd \
                or obj(m.get("inputs_sha256")).get(path) != sha:
            raise Refused(f"{m['name']}: its cmd is not {Path(route).name} --fix-validation on the table's fix record "
                          f"{path} ({sha})")


def roster_139(raw: bytes, writer: str, klass: str) -> dict:
    """{stem: task_argv_sha256} of an ensemble-roster/1 TSV whose every row is (139, klass, writer)."""
    lines = raw.decode().split("\n")
    if lines[:2] != ["# ensemble-roster/1", "definition\tclass\twriter\tstem\ttask_argv_sha256"] or lines[-1] != "":
        raise Refused("the roster is not an LF-terminated ensemble-roster/1 TSV")
    out = {}
    for line in lines[2:-1]:
        f = line.split("\t")
        if len(f) != 5 or f[:3] != ["139", klass, writer] or f[3] in out or not HEX64.fullmatch(f[4]):
            raise Refused(f"roster row {line!r} is not a unique (139, {klass}, {writer}) row")
        out[f[3]] = f[4]
    return out


def option_once(cmd: list[str], name: str) -> str | None:
    hits = [i for i, t in enumerate(cmd) if t == name or t.startswith(name + "=")]
    if len(hits) > 1 or (hits and (cmd[hits[0]] != name or hits[0] + 1 >= len(cmd))):
        raise Refused(f"{name} is given {len(hits)} times or as --x=y")
    return cmd[hits[0] + 1] if hits else None


def check_table_139(table: dict, cls: str, wrapper: Path) -> list[dict]:
    """DEF 139: the table's members are exactly the committed frozen ensemble-roster/1's rows (stem and task argv
    sha256), each run reference-free on the table's input manifest, roster and its argv shape's validation; the
    anchors are exactly the committed anchor roster's U-A products, each a DEF 139 C-BIND on that roster."""
    spec = CLASSES[cls]
    if table.get("class") != cls or table.get("writer") != spec["writer"] or \
            obj(table.get("definition")).get("def") != "139":
        raise Refused(f"the table is class {table.get('class')!r} / writer {table.get('writer')!r}, not a DEF 139 {cls}")
    members = table.get("members")
    if not isinstance(members, list) or len(members) != spec["n_members"]:
        raise Refused(f"the table has {len(members) if isinstance(members, list) else members!r} members, not "
                      f"{spec['n_members']}")
    n_anchors = spec.get("n_anchors", 0)
    if not n_anchors and "anchors" in table:          # setA139: C-ANCHOR vs U-A is a DECLARED difference, not a gate
        raise Refused(f"the {cls} table names anchors; the class has none")
    anchors = obj(table.get("anchors")).get("members") if n_anchors else []
    if not isinstance(anchors, list) or len(anchors) != n_anchors:
        raise Refused(f"the table's anchors are not {n_anchors}")
    names = [m.get("name") for m in [*members, *anchors]]
    if len(set(names[:len(members)])) != len(members) or len(set(names[len(members):])) != len(anchors) or \
            not all(isinstance(n, str) and re.fullmatch(r"[A-Za-z0-9_.+-]+", n) for n in names):
        raise Refused("a member or anchor name is repeated or unsafe")
    if not rp.HEX40.fullmatch(str(table.get("producer_commit"))):
        raise Refused("the table's producer_commit is not 40-hex")
    roster_ref, inputs_ref = obj(table.get("roster")), obj(table.get("input_manifest"))
    rows = roster_139(committed(wrapper, roster_ref, "the frozen ensemble-roster/1"), spec["writer"],
                      spec["roster_class"])
    if "roster_only" in spec:                    # periods139r: the replicas' rows only
        rows = {k: v for k, v in rows.items() if re.fullmatch(spec["roster_only"], k)}
    committed(wrapper, inputs_ref, "the DEF 139 input manifest")
    if {m["name"]: m.get("task_argv_sha256") for m in members} != rows:
        raise Refused(f"the table's {len(members)} members are not the frozen roster's {len(rows)} rows")
    vals = obj(table.get("validations"))
    want_vals = spec.get("validations", SHAPES_139)
    if set(vals) != set(want_vals) or not all(
            isinstance(obj(v).get("done"), str) and obj(v)["done"].startswith("/pscratch/")
            and obj(v)["done"].endswith("/ensemble_data.done") and HEX64.fullmatch(str(obj(v).get("sha256")))
            and isinstance(obj(v).get("executed"), dict) and obj(v)["executed"]
            and all(HEX64.fullmatch(str(d)) for d in obj(v)["executed"].values()) for v in vals.values()):
        raise Refused(f"the table's validations are not exactly {want_vals}, each a done marker, sha256 and code set")
    head = fixval_free_head(table, spec.get("fix_route", FIXVAL)) if spec.get("fixval_free") else []
    argvs = rule_argvs(cls, wrapper) if spec.get("argv_rule") else None
    roots = table.get("input_roots")
    if not (isinstance(roots, list) and roots and all(isinstance(r, str) and r.startswith("/pscratch/")
                                                       and not r.endswith("/") for r in roots)):
        raise Refused("the table's input_roots are not a list of /pscratch directories")
    for m in [*members, *anchors]:
        if m.get("producer_commit") != table["producer_commit"] or m.get("writer") != spec["writer"]:
            raise Refused(f"{m['name']}: another producer or writer than the table's")
        if not (isinstance(m.get("cmd"), list) and m["cmd"] and all(isinstance(t, str) for t in m["cmd"])):
            raise Refused(f"{m['name']}: cmd must be a non-empty list of strings")
        if option_once(m["cmd"], "--definition") != "139":
            raise Refused(f"{m['name']}: not a --definition 139 run")
    for m in members:
        full, v = m["cmd"], obj(vals.get(m.get("validation")))
        # a fixval_free class (setA139): ens_data_fix.py --reference-free on the table's fix record, then exactly
        # ensemble_data's own arguments, which every check below reads (the head's own --reference-free is not one),
        # starting with --writer as ensemble_data's argv does (no wrapper path left after the "--")
        if head and (full[:len(head)] != head or "--" in full[len(head):] or full[len(head):len(head) + 1] != ["--writer"]
                     or obj(m.get("inputs_sha256")).get(obj(table.get("fix")).get("path")) != obj(table.get("fix")).get("sha256")):
            raise Refused(f"{m['name']}: its cmd is not {Path(head[0]).name} --reference-free on the table's fix record")
        cmd = full[len(head):]
        argv_rel = option_once(cmd, "--argv-json") or ""
        want = {"--input-manifest": f"{{W}}/{inputs_ref.get('path')}",
                "--expect-input-manifest-sha256": inputs_ref.get("sha256"),
                "--roster": f"{{W}}/{roster_ref.get('path')}", "--expect-roster-sha256": roster_ref.get("sha256"),
                "--validation": v.get("done"), "--expect-validation-sha256": v.get("sha256")}
        got = {k: option_once(cmd, k) for k in want}
        if got != want or cmd.count("--reference-free") != 1 or \
                any(option_once(cmd, k) is not None for k in ("--reference", "--relocation", "--read-pins")):
            raise Refused(f"{m['name']}: its cmd is not reference-free on the table's manifest, roster and validation")
        if argvs is None and (not argv_rel.startswith("{W}/")
                              or obj(m.get("inputs_sha256")).get(argv_rel[4:]) != m["task_argv_sha256"]):
            raise Refused(f"{m['name']}: its argv.json is not the roster's task argv")
        if m.get("code_sha256") != v.get("executed") or not v:
            raise Refused(f"{m['name']}: its code set is not its validation's executed set")
        if "reference" in m or "reference_sha256" in m:
            raise Refused(f"{m['name']}: a reference-free member carries a reference")
        # the shape, and so the validation, from the COMMITTED argv bytes the roster pins (read 1 of universes139, #4)
        try:
            argv = member_argv(m, argvs, wrapper)
        except OSError as e:
            raise Refused(f"{m['name']}: its argv.json is unreadable: {e}") from None
        shape = shape_139(argv) if "validations" not in spec else spec["validations"][0]
        if shape != m.get("validation"):
            raise Refused(f"{m['name']}: its argv is a {shape} member, not a {m.get('validation')!r} one")
        reads = m.get("reads")
        if not (isinstance(reads, dict) and reads and all(isinstance(p, str) and p.startswith("/")
                                                         and HEX64.fullmatch(str(d)) for p, d in reads.items())):
            raise Refused(f"{m['name']}: reads is not a map of absolute paths to sha256")
        for path, pin in (("--npz", "--expect-npz-sha256"), ("--bkg", "--expect-bkg-sha256")):
            want = producer_option(argv, pin)
            if not producer_option(argv, path) or not HEX64.fullmatch(str(want)) or \
                    reads.get(producer_option(argv, path)) != want:
                raise Refused(f"{m['name']}: its reads do not hold its argv's {path} at its {pin}")
        if any(not any(p.startswith(r + "/") for r in roots) or p in roots for p in reads):
            raise Refused(f"{m['name']}: a read is not a file under the table's input roots")
        if cmd_roots(cmd) != roots:
            raise Refused(f"{m['name']}: its --input-root values are not the table's input_roots")
    if n_anchors:
        check_anchors_139(table, spec, anchors, wrapper)
    if cls in SA139_BATCHES:
        check_setA139(table, members, wrapper)
    if cls == "seeds139":
        check_seeds139(table, members, wrapper)
    if cls in REBIND139:
        check_rebind139(table, cls, wrapper)
    if cls == "periods139r":
        check_periods139r(table, wrapper)
    if spec.get("per_member_tables"):
        dump_tables_139(table, spec, members, anchors, wrapper)
        return members
    tcmd = obj(table.get("table")).get("cmd")
    if not isinstance(tcmd, list) or cmd_roots(tcmd) != roots:
        raise Refused("the table step's --input-root values are not the table's input_roots")
    if not TABLE_REL.fullmatch(str(obj(table.get("table")).get("path"))):
        raise Refused(f"the table step's path {obj(table.get('table')).get('path')!r} is not table/<file name>")
    return members


#: the data wrapper, as every member's and table step's cmd names it in the deploy
DATA_WRAPPER = "nd-unfolding/ensemble/ensemble_data.py"


def dump_tables_139(table: dict, spec: dict, members: list[dict], anchors: list[dict], wrapper: Path) -> None:
    """A DEF 139 per-dump class (ENSEMBLE §403; laterals139, periods139): ``tables`` holds ONE make-table step per
    distinct dump and no shared ``table``. Each step lists the members and anchors that read it, each name exactly once
    over all steps, at a distinct table/<file>; its cmd is EXACTLY the DEF 139 --make-table of its first listed
    member's argv file with that member's --input-root set; every member it lists reads the same dump (its committed
    argv's --npz at the same --expect-npz-sha256), names the step's path as its ``table`` and has the same
    --input-root set; no two steps make a table of the same dump."""
    specs = table.get("tables")
    if "table" in table or not isinstance(specs, list) or not specs or not all(
            isinstance(t, dict) and set(t) == {"member", "members", "path", "cmd"} and isinstance(t["members"], list)
            and t["members"] for t in specs):
        raise Refused("a per-dump DEF 139 class needs tables: {member, members, path, cmd} steps, and no shared table")
    by_name = {m["name"]: m for m in [*members, *anchors]}
    listed = [n for t in specs for n in t["members"]]
    if not all(isinstance(n, str) for n in listed) or sorted(listed) != sorted(by_name) \
            or len(set(listed)) != len(listed):
        raise Refused("the table steps do not list every member and anchor exactly once")
    keys, paths = [t["member"] for t in specs], [t["path"] for t in specs]
    if len(set(map(str, keys))) != len(keys) or not all(isinstance(k, str) and re.fullmatch(r"[A-Za-z0-9_.+-]+", k)
                                                         for k in keys):
        raise Refused(f"the table steps' keys {keys} are repeated or unsafe")
    if len(set(map(str, paths))) != len(paths) or not all(TABLE_REL.fullmatch(str(p)) for p in paths):
        raise Refused(f"the table steps' paths {paths} are not distinct table/<file name>")
    seen = set()
    for t in specs:
        group = [by_name[n] for n in t["members"]]
        argv_rel, roots = option_once(group[0]["cmd"], "--argv-json"), cmd_roots(group[0]["cmd"])
        want = [f"{{W}}/{DATA_WRAPPER}", "--writer", spec["writer"], "--argv-json", argv_rel, "--table", "{TABLE}",
                "--make-table", "--out-root", "{ROOT}", "--definition", "139",
                *[x for r in roots for x in ("--input-root", r)], "--producer-repo", "{PROD}"]
        if t["cmd"] != want:
            raise Refused(f"table step {t['member']}: its cmd is not the DEF 139 --make-table of {t['members'][0]}'s "
                          "argv file with its --input-root set")
        dumps = set()
        for m in group:
            rel = option_once(m["cmd"], "--argv-json") or ""
            if m.get("table") != t["path"] or cmd_roots(m["cmd"]) != roots or not rel.startswith("{W}/"):
                raise Refused(f"{m['name']}: its table is not step {t['member']}'s path, or its --input-root set "
                              "differs from the step's")
            try:
                argv = json.loads(plain_committed(wrapper, rel[4:], str(obj(m.get("inputs_sha256")).get(rel[4:])),
                                                  f"{m['name']}'s argv.json"))
            except OSError as e:
                raise Refused(f"{m['name']}: its argv.json is unreadable: {e}") from None
            dumps.add((producer_option(argv, "--npz"), producer_option(argv, "--expect-npz-sha256")))
        dump = next(iter(dumps))
        if len(dumps) != 1 or None in dump or not HEX64.fullmatch(str(dump[1])) or dump in seen:
            raise Refused(f"table step {t['member']}: its members do not read ONE pinned dump of their own "
                          f"({sorted(map(str, dumps))})")
        seen.add(dump)


def fixval_free_head(table: dict, route: str = FIXVAL) -> list[str]:
    """The ens_data_fix.py --reference-free head every member of a fixval_free class runs (swap 6 binds it to a fix
    validation of THIS fix): the table's committed fix record, by path and sha256."""
    fix = obj(table.get("fix"))
    path, sha = fix.get("path"), fix.get("sha256")
    if not (isinstance(path, str) and path.endswith(".json") and HEX64.fullmatch(str(sha))):
        raise Refused("a fixval_free class table names no fix record (path, sha256)")
    return [f"{{W}}/{route}", "--reference-free", "--fix-files", f"{{W}}/{path}", "--expect-fix-files-sha256", sha, "--"]


def check_setA139(table: dict, members: list[dict], wrapper: Path) -> None:
    """setA139's class-defining values, beyond check_table_139's agreement checks: the committed fix record and roster,
    the DEF 139 manifest; the stems data_b{b}_j{100+b} of the class's range (SA139_BATCHES), each argv ONE pair
    b:100+b, for a batch derived from the committed template (member_argv); exactly the two reads under
    exactly the two roots; the writer and the table step's --make-table; the validation a setA production PW's task-0
    data_b1_j101; and the code set the committed setA table's plus the stage-1 inspect pin."""
    cls = table["class"]                         # check_table_139: the table's class is --class
    lo, hi, roster, roster_sha = SA139_BATCHES[cls]
    argvs = rule_argvs(cls, wrapper) if CLASSES[cls].get("argv_rule") else None
    fix = obj(table.get("fix"))
    if (fix.get("path"), fix.get("sha256")) != SA139_FIX:
        raise Refused(f"the {cls} table's fix record is not {SA139_FIX[0]} at {SA139_FIX[1]}")
    if obj(table.get("roster")).get("path") != roster or obj(table.get("input_manifest")).get("path") != SA139_INPUTS:
        raise Refused(f"the {cls} table's roster or input manifest is not the class's")
    if roster_sha is not None and table["roster"].get("sha256") != roster_sha:
        raise Refused(f"the {cls} table's roster is not the frozen one, {roster_sha}")
    if table.get("input_roots") != SA139_ROOTS:
        raise Refused(f"the {cls} table's input_roots are not {SA139_ROOTS}")
    [v] = obj(table.get("validations")).values()
    if not SA139_VALIDATION.fullmatch(str(obj(v).get("done"))):
        raise Refused(f"the {cls} validation is not a setA production PW's task-0 data_b1_j101 done marker")
    # M4: the validation's done marker and digest are the COMMITTED fetch's, read at its pinned bytes: its first line's
    # PW, and the evidence block (before any log tail) of that member's marker
    fetch = str(obj(v).get("fetch"))
    if not SA139_FETCH.fullmatch(fetch) or not HEX64.fullmatch(str(obj(v).get("fetch_sha256"))):
        raise Refused(f"the {cls} validation names no committed arrays-a production fetch at a sha256")
    try:
        pre, blocks, _ = cp.fetch_sections(plain_committed(wrapper, fetch, v["fetch_sha256"], "the setA validation's fetch"))
    except cp.Unreadable as exc:
        raise Refused(f"{fetch}: {exc}") from None
    m = re.fullmatch(r"host=\S+ start=\S+ PW=(\S+)", pre[0].decode() if pre else "")
    marker = blocks.get("main/task-0/data_b1_j101/ensemble_data.done")
    if not m or v["done"] != f"{m[1]}/main/task-0/data_b1_j101/ensemble_data.done" or marker is None \
            or hashlib.sha256(marker).hexdigest() != v.get("sha256"):
        raise Refused(f"the {cls} validation is not the done marker {fetch} dumps for its PW")
    seta = json.loads(plain_committed(wrapper, f"{PKG}/tables/arrays-a-setA.json", sums_digest(wrapper, "arrays-a-setA.json"),
                                      "the committed setA table"))
    want_code = {**obj(obj((seta.get("members") or [{}])[0]).get("code_sha256")), SA139_STAGE1[0]: SA139_STAGE1[1]}
    if [m.get("name") for m in members] != [f"data_b{b}_j{100 + b}" for b in range(lo, hi + 1)]:
        raise Refused(f"the {cls} members are not data_b{{b}}_j{{100+b}}, b = {lo}..{hi}, in order")
    # every member's cmd is EXACTLY the class's (as seeds139's): its own argv file is the only token that differs, so an
    # option added, dropped, repeated or changed on one member, or on all of them, refuses (review of #2560, driver 1)
    head = fixval_free_head(table)
    for b, m in enumerate(members, start=lo):
        cmd, name = m["cmd"], m["name"]
        want_cmd = [*head, "--writer", "s5p_numerics", "--argv-json",
                    f"{{W}}/{SA139_ATT}/{name}/argv.json" if argvs is None else argv_token(name),
                    "--table", "{TABLE}", "--dtype", "float32", "--out", "{OUT}", "--out-root", "{ROOT}",
                    "--definition", "139", "--reference-free", "--input-manifest", f"{{W}}/{SA139_INPUTS}",
                    "--expect-input-manifest-sha256", table["input_manifest"].get("sha256"), "--validation", v["done"],
                    "--expect-validation-sha256", v["sha256"], "--roster", f"{{W}}/{roster}",
                    "--expect-roster-sha256", table["roster"].get("sha256"),
                    *[x for r in SA139_ROOTS for x in ("--input-root", r)], "--producer-repo", "{PROD}"]
        if cmd != want_cmd:
            raise Refused(f"{name}: its cmd is not the class's exact command")
        if (m.get("stem"), m.get("pair")) != (name, f"{b}:{100 + b}"):
            raise Refused(f"{name}: its stem {m.get('stem')!r} and pair {m.get('pair')!r} are not its name's")
        argv = member_argv(m, argvs, wrapper)
        if [t for t in argv if str(t).startswith("--pairs")] != [f"--pairs={b}:{100 + b}"]:
            raise Refused(f"{m['name']}: its argv is not the one pair {b}:{100 + b}")
        template = ["--pairs={PAIR}" if str(t).startswith("--pairs=") else t for t in argv]
        if hashlib.sha256(json.dumps(template, separators=(",", ":")).encode()).hexdigest() != SA139_ARGV_TEMPLATE:
            raise Refused(f"{m['name']}: its argv is not the class's frozen template (s2-num-tasks.tsv lines 6-15 at the "
                          "inputs-139 pins) with its own pair")
        if sorted(m.get("reads", {})) != sorted(SA139_READS) or \
                [producer_option(argv, "--npz"), producer_option(argv, "--bkg")] != list(SA139_READS):
            raise Refused(f"{m['name']}: its reads are not exactly the v2 npz and the designated lane4 dump")
        if m.get("code_sha256") != want_code:
            raise Refused(f"{m['name']}: its code set is not the setA table's plus {SA139_STAGE1[0]}")
    if argvs is not None and len(batch_shape(table)[1]) != 1:       # and so in every other field (the debug member's too)
        raise Refused(f"the {cls} members differ in more than their name, pair, task digest and argv file")
    tcmd = obj(table.get("table")).get("cmd")
    if not isinstance(tcmd, list) or tcmd.count("--make-table") != 1 or option_once(tcmd, "--writer") != "s5p_numerics" \
            or option_once(tcmd, "--definition") != "139":
        raise Refused(f"the {cls} table step is not a DEF 139 s5p_numerics --make-table")
    step = SA139_TABLE_STEP if argvs is None else {**SA139_TABLE_STEP, "cmd": [
        argv_token(members[0]["name"]) if t.endswith("/argv.json") else t for t in SA139_TABLE_STEP["cmd"]]}
    if table.get("table") != step:
        raise Refused(f"the {cls} table step is not the class's exact command (the first member's argv)")


# seeds139's class-defining values (as setA139's): the fix record, roster, manifest, roots and reads are setA139's
# kinds; the members, argv templates, validation and code set are the seeds'
SD139_ROSTER = f"{PKG}/tables/rosters/seeds-139.tsv"
SD139_VALIDATION = re.compile(r"/pscratch/sd/j/josephrb/ensemble-arraysa-seeds-[0-9]{8}T[0-9]{6}Z/main/task-0/"
                              r"S1seed45_b1_j101/ensemble_data\.done")
SD139_SEEDS = (45, 48, 51, 54)
SD139_NAMES = [f"S1seed{s}_b{b}_j{100 + b}" for s in SD139_SEEDS for b in range(1, 21)]
#: each seed's ONE producer argv template (its own --pairs=b:100+b replaced by {PAIR}): the generator's argv_139 of that
#: seed's task lines at the inputs-139 pins (json, compact); a test binds these digests to make_arrays_a_tables' output
SD139_ARGV_TEMPLATES = {45: "b16be6922e71a88e9f75faf3d7d656e2143608be0b9271a97ade8681d03915ce",
                        48: "86777205b4a6cefec135d72e282c6d2f25a7d99bf6e7fe9fdebb2e413bc3f105",
                        51: "4921672335ef8eadba080e77c1c8bda043bd822006da7fb6d16f576651a4092a",
                        54: "3d164fd6a74b9856cf25a3c2678409272bdea06e050a5b84e791153896cfff7e"}
SD139_ATT = f"{PKG}/tables/attempts-seeds139"
SD139_TABLE_STEP = {"path": "table/of_inputs_5d_v2.table.npz",
                    "cmd": ["{W}/nd-unfolding/ensemble/ensemble_data.py", "--writer", "s5p_numerics", "--argv-json",
                            f"{{W}}/{SD139_ATT}/S1seed45_b1_j101/argv.json", "--table", "{TABLE}", "--make-table",
                            "--out-root", "{ROOT}", "--definition", "139",
                            *[x for r in SA139_ROOTS for x in ("--input-root", r)], "--producer-repo", "{PROD}"]}


def check_seeds139(table: dict, members: list[dict], wrapper: Path) -> None:
    """seeds139's class-defining values, beyond check_table_139's agreement checks: the committed fix record and roster,
    the DEF 139 manifest; the 80 stems S1seed{s}_b{b}_j{100+b} in table order, each argv its seed's ONE template with
    the one pair b:100+b; exactly setA139's two reads under its two roots; the table step's --make-table; the validation
    a seeds production PW's main task-0 S1seed45_b1_j101 done marker, as the COMMITTED fetch dumps it; and the code set
    the committed seeds table's plus the stage-1 inspect pin."""
    fix = obj(table.get("fix"))
    if SA139_FIX != (fix.get("path"), fix.get("sha256")):
        raise Refused(f"the seeds139 table's fix record is not {SA139_FIX[0]} at {SA139_FIX[1]}")
    if obj(table.get("roster")).get("path") != SD139_ROSTER or obj(table.get("input_manifest")).get("path") != SA139_INPUTS:
        raise Refused("the seeds139 table's roster or input manifest is not the class's")
    if SA139_ROOTS != table.get("input_roots"):
        raise Refused(f"the seeds139 table's input_roots are not {SA139_ROOTS}")
    [v] = obj(table.get("validations")).values()
    if not SD139_VALIDATION.fullmatch(str(obj(v).get("done"))):
        raise Refused("the seeds139 validation is not a seeds production PW's main task-0 S1seed45_b1_j101 done marker")
    fetch = str(obj(v).get("fetch"))
    if not (SA139_FETCH.fullmatch(fetch) and HEX64.fullmatch(str(obj(v).get("fetch_sha256")))):
        raise Refused("the seeds139 validation names no committed arrays-a production fetch at a sha256")
    try:
        pre, blocks, _ = cp.fetch_sections(plain_committed(wrapper, fetch, v["fetch_sha256"], "the seeds135 fetch"))
    except cp.Unreadable as exc:
        raise Refused(f"{fetch}: {exc}") from None
    m = re.fullmatch(r"host=\S+ start=\S+ PW=(\S+)", pre[0].decode() if pre else "")
    marker = blocks.get("main/task-0/S1seed45_b1_j101/ensemble_data.done")
    if not m or v["done"] != f"{m[1]}/main/task-0/S1seed45_b1_j101/ensemble_data.done" or marker is None \
            or v.get("sha256") != hashlib.sha256(marker).hexdigest():
        raise Refused(f"the seeds139 validation is not the done marker {fetch} dumps for its PW")
    tsha = sums_digest(wrapper, "arrays-a-seeds.json")
    try:                                        # read 2, finding 7: no repeated key in what the class gate is given
        seeds = cp.strict_json(plain_committed(wrapper, f"{PKG}/tables/arrays-a-seeds.json", tsha,
                                               "the committed seeds table"), "the committed seeds table")
        plan = cp.strict_json((wrapper / PKG / "plan.json").read_bytes(), "plan.json")
    except cp.GateRefused as exc:
        raise Refused(str(exc)) from None
    want_code = {**obj(obj((seeds.get("members") or [{}])[0]).get("code_sha256")), SA139_STAGE1[0]: SA139_STAGE1[1]}
    # read 1 of the seeds139 package, BLOCKER 1: the ONE class gate the generator ran, re-run here on the committed
    # fetch (every element, every member's chain, every repeat's bitwise comparison), so no table whose fetch fails it
    # can launch; the seeds139 producer is the seeds table's
    if table.get("producer_commit") != seeds.get("producer_commit"):
        raise Refused("the seeds139 table's producer is not the seeds table's")
    snames = [obj(x).get("name") for x in seeds.get("members") or []]
    if snames != SD139_NAMES:                   # read 2, finding 3: the seeds table's exact ordered roster
        raise Refused("the committed seeds table's members are not S1seed{s}_b{b}_j{100+b} in order")
    apins = {n: obj(obj(x).get("inputs_sha256")).get(f"{PKG}/tables/attempts/{n}/argv.json")
             for n, x in zip(snames, seeds.get("members") or [])}
    per = obj(obj(plan.get("classes")).get("seeds")).get("members_per_task")
    try:
        gate = cp.seeds_class_gate(plain_committed(wrapper, fetch, v["fetch_sha256"], "the seeds135 fetch"), snames, per,
                                   tsha, str(seeds.get("producer_commit")), SA139_FIX[1], apins,
                                   str(obj(seeds.get("table")).get("path")))
    except cp.GateRefused as exc:
        raise Refused(f"the seeds135 class gate on {fetch}: {exc}") from None
    if gate["pw"] != m[1]:
        raise Refused("the seeds135 class gate's PW is not the validation's")
    # read 2, finding 1: the deploy the records name, from the wrapper clone's history (the generator's check)
    try:
        cp.seeds_deploy_check(lambda c, path: deploy_blob(wrapper, c, path), gate["deploy"], gate["plan"], tsha)
    except cp.GateRefused as exc:
        raise Refused(f"the seeds135 deploy: {exc}") from None
    # read 1, MAJOR 5: every member's cmd is EXACTLY the class's (its canonical argv path, --dtype, every pin), so the
    # table step's canonical argv file is the first member's verified bytes
    iref, rref = obj(table.get("input_manifest")), obj(table.get("roster"))
    iroots = [x for r in SA139_ROOTS for x in ("--input-root", r)]
    head = fixval_free_head(table)
    for mem in members:
        want_cmd = [*head, "--writer", "s5p_numerics", "--argv-json", f"{{W}}/{SD139_ATT}/{mem.get('name')}/argv.json",
                    "--table", "{TABLE}", "--dtype", "float32", "--out", "{OUT}", "--out-root", "{ROOT}",
                    "--definition", "139", "--reference-free", "--input-manifest", f"{{W}}/{SA139_INPUTS}",
                    "--expect-input-manifest-sha256", iref.get("sha256"), "--validation", v["done"],
                    "--expect-validation-sha256", v["sha256"], "--roster", f"{{W}}/{SD139_ROSTER}",
                    "--expect-roster-sha256", rref.get("sha256"), *iroots, "--producer-repo", "{PROD}"]
        if mem.get("cmd") != want_cmd:
            raise Refused(f"{mem.get('name')}: its cmd is not the class's exact command")
    if [m.get("name") for m in members] != SD139_NAMES:
        raise Refused("the seeds139 members are not S1seed{s}_b{b}_j{100+b}, s = 45, 48, 51, 54, b = 1..20, in order")
    for name, m in zip(SD139_NAMES, members):
        seed, b = int(name[len("S1seed"):name.index("_")]), int(name.split("_b")[1].split("_j")[0])
        cmd = m["cmd"]
        argv = json.loads(plain_committed(wrapper, option_once(cmd, "--argv-json")[4:], m["task_argv_sha256"],
                                          f"{name}'s argv.json"))
        if [f"--pairs={b}:{100 + b}"] != [t for t in argv if str(t).startswith("--pairs")]:
            raise Refused(f"{name}: its argv is not the one pair {b}:{100 + b}")
        template = ["--pairs={PAIR}" if str(t).startswith("--pairs=") else t for t in argv]
        if hashlib.sha256(json.dumps(template, separators=(",", ":")).encode()).hexdigest() != SD139_ARGV_TEMPLATES[seed]:
            raise Refused(f"{name}: its argv is not seed {seed}'s frozen template with its own pair")
        if sorted(SA139_READS) != sorted(m.get("reads", {})) or \
                [producer_option(argv, "--npz"), producer_option(argv, "--bkg")] != list(SA139_READS):
            raise Refused(f"{name}: its reads are not exactly the v2 npz and the designated lane4 dump")
        if want_code != m.get("code_sha256"):
            raise Refused(f"{name}: its code set is not the seeds table's plus {SA139_STAGE1[0]}")
    tcmd = obj(table.get("table")).get("cmd")
    if not isinstance(tcmd, list) or 1 != tcmd.count("--make-table") or option_once(tcmd, "--writer") != "s5p_numerics" \
            or option_once(tcmd, "--definition") != "139":
        raise Refused("the seeds139 table step is not a DEF 139 s5p_numerics --make-table")
    if table.get("table") != SD139_TABLE_STEP:
        raise Refused("the seeds139 table step is not the class's exact command (the first member's argv)")


#: periods139r: the only fields of a periods139 member and table that differ (periods_rerun), and its validation
P139R_VAL, P139R_MEMBER = "periodsfix", "5b_PC_b3001_j-"
P139R_PRODUCER = "a4fde1d9cae498d39161dd0478de95258db36c69"
P139R_VALIDATION = re.compile(r"/pscratch/sd/j/josephrb/ensemble-arraysa-periodsfix-[0-9]{8}T[0-9]{6}Z/main/task-0/"
                              r"5b_PC_b3001_j-/ensemble_data\.done")
#: that PW's fetch: the ONE the director accepted (commit 553abb6a), by path and sha256. Nothing here re-reads its records
#: or its manifest, so no other bytes stand in, whatever a table says (review of #2638, D1, D2, D4, D5)
P139R_FETCH = PKG.rsplit("/", 1)[0] + "/arrays-a-run-20261211/periodsfix-fetch-20261222T135445Z/s.out"
P139R_FETCH_SHA = "2766306f6d1102edccc9593932b50cc63f4affd402dcfbe527d1210be46c8aaf"


def periods_rerun(src: dict, val: dict) -> tuple[list[dict], list[dict]]:
    """(members, tables) of periods139r, from the committed periods139 table ``src``: its members with a bootstrap seed,
    each unchanged but for the producer, the code set, the validation it cites, the fix record among its inputs, and its
    cmd: ens_period_fix.py's --reference-free head, then ensemble_data's own arguments with the new validation's marker
    and digest. Each table step lists the members left and is made from the first one's argv file."""
    keep = re.compile(CLASSES["periods139r"]["roster_only"])
    fix = {"path": SA139_FIX[0], "sha256": SA139_FIX[1]}
    head, members = fixval_free_head({"fix": fix}, PERIODFIX), []
    for m in src["members"]:
        if not keep.fullmatch(m["name"]):
            continue
        args = list(m["cmd"][1:])
        for opt, new in (("--validation", val["done"]), ("--expect-validation-sha256", val["sha256"])):
            args[args.index(opt) + 1] = new
        members.append({**m, "producer_commit": P139R_PRODUCER, "code_sha256": val["executed"], "validation": P139R_VAL,
                        "inputs_sha256": {**m["inputs_sha256"], fix["path"]: fix["sha256"]}, "cmd": [*head, *args]})
    tables = []
    for t in src["tables"]:
        left = [n for n in t["members"] if keep.fullmatch(n)]
        if left:
            cmd = [c.replace(f"/{t['members'][0]}/argv.json", f"/{left[0]}/argv.json") for c in t["cmd"]]
            tables.append({**t, "members": left, "cmd": cmd})
    return members, tables


def check_periods139r(table: dict, wrapper: Path) -> None:
    """periods139r's class-defining values, beyond check_table_139's: the producer and fix record; the committed
    periods139 table (its own checks run again here) as the source of every member and table step, by periods_rerun; the
    validation a periodsfix production PW's task-0 marker, as the ACCEPTED fetch dumps it; and the code set the
    committed periodsfix table's plus the stage-1 inspect pin."""
    if table.get("producer_commit") != P139R_PRODUCER or \
            (obj(table.get("fix")).get("path"), obj(table.get("fix")).get("sha256")) != SA139_FIX:
        raise Refused(f"the periods139r table's producer or fix record is not {P139R_PRODUCER} and {SA139_FIX[1]}")
    read = lambda name: json.loads(plain_committed(wrapper, f"{PKG}/tables/{name}", sums_digest(wrapper, name),   # noqa: E731
                                                   f"the committed {name}"))
    src, one = read(table_name("periods139")), read(table_name("periodsfix"))
    check_table(src, "periods139", wrapper)
    [ref] = check_table(one, "periodsfix", wrapper)
    v = obj(table["validations"][P139R_VAL])
    fetch = str(v.get("fetch"))
    if not P139R_VALIDATION.fullmatch(v["done"]) or (fetch, v.get("fetch_sha256")) != (P139R_FETCH, P139R_FETCH_SHA):
        raise Refused("the periods139r validation is not a periodsfix production PW's task-0 marker from the accepted fetch")
    try:
        pre, blocks, _ = cp.fetch_sections(plain_committed(wrapper, fetch, v["fetch_sha256"], "the periodsfix fetch"))
    except cp.Unreadable as exc:
        raise Refused(f"{fetch}: {exc}") from None
    m = re.fullmatch(r"host=\S+ start=\S+ PW=(\S+)", pre[0].decode() if pre else "")
    rel = f"main/task-0/{P139R_MEMBER}/ensemble_data.done"
    if not m or v["done"] != f"{m[1]}/{rel}" or rel not in blocks or hashlib.sha256(blocks[rel]).hexdigest() != v["sha256"]:
        raise Refused(f"the periods139r validation is not the done marker {fetch} dumps for its PW")
    if v["executed"] != {**ref["code_sha256"], SA139_STAGE1[0]: SA139_STAGE1[1]}:
        raise Refused(f"the periods139r validation's code set is not the periodsfix table's plus {SA139_STAGE1[0]}")
    if any(table.get(k) != src[k] for k in ("dtype", "roster", "input_manifest", "input_roots", "fence", "stage1", "manifest")):
        raise Refused("the periods139r table's dtype, roster, inputs or fence are not the committed periods139 table's")
    if (members_tables := periods_rerun(src, v)) != (table["members"], table.get("tables")):
        bad = [a["name"] for a, b in zip(members_tables[0], table["members"]) if a != b]
        raise Refused(f"the periods139r members or table steps are not the committed periods139 table's, rerun: {bad[:3]}")


#: the rebind classes' class-defining values (DIR-RULING-INPUTS-139-REBIND-20261216; make_arrays_a_tables.py's
#: build_laterals139 / build_periods139), each re-checked here from committed bytes (read 1 of the rebind classes,
#: BLOCKERS 2-3, MAJORS 2 and 5): the producer each member runs at, the frozen roster, the attempts dir of the argv
#: files, the ONE validation (its COMMITTED fetch at a fixed path and sha256 for laterals' section-8 run 3; the
#: final-members p-only fetch for periods, whose fetch dir is named when it lands), the PW that validation ran in, its
#: data class, the member name -> endpoint rule, and ARGV_TEMPLATE_SHA256: the digest of argv_templates() over the
#: class's members (and anchor), every argv value but the four re-pointed ones pinned
_ENS = PKG.rsplit("/", 1)[0]
_PS = "/pscratch/sd/j/josephrb/"
REBIND139 = {
    "laterals139": {"producer": "c1cba7bfb214a82abde5580c72c9ef3c4704e73f",
                    "roster": f"{PKG}/tables/rosters/laterals-139.tsv",
                    "attempts": f"{PKG}/tables/attempts-laterals139",
                    "fetch": re.compile(re.escape(f"{_ENS}/lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out")),
                    "fetch_sha256": "daa668879b02ea9785b41ed28bd2b646dbe8f1f7ae2fe05ed99e79a347174015",
                    "pw": _PS + "ensemble-latredump-20261210b",
                    "done": _PS + "ensemble-latredump-20261210b/main/BeamAngleX_0/ensemble_data.done",
                    "data_class": "laterals", "validation": "laterals",
                    "endpoint": re.compile(r"lat_([A-Za-z0-9_]+)_b-_j-"),
                    "argv_template_sha256": "989f50ccb002576b109e27531213a11d33c14fcdf43b8addfb9cc0f48c8c5ebc"},
    "periods139": {"producer": "2c96065956d59b29a1ec0e7c611d52536f92a785",
                   "roster": f"{PKG}/tables/rosters/periods-139.tsv",
                   "attempts": f"{PKG}/tables/attempts-periods139",
                   "fetch": re.compile(re.escape(f"{_ENS}/final-members-20261210/p-only-run/fetch-") +
                                       r"[0-9]{8}T[0-9]{6}Z/s\.out"),
                   "fetch_sha256": None,
                   "pw": _PS + "ensemble-final-ponly-20261211",
                   "done": _PS + "ensemble-final-ponly-20261211/main/mP/ensemble_data.done",
                   "data_class": "C_PL,5D", "validation": "periodP",
                   "endpoint": re.compile(r"5b_(P[ABC])_b(?:-|[0-9]+)_j-"),
                   "argv_template_sha256": "0d7c5b820b7441ddc4c8a3ef1058c4d6ab9ed2d13e263df3d0a13361251cad28"}}
REBIND139_INPUTS = f"{_ENS}/inputs-139-rebind-20261216/inputs-139-rebind.json"
#: laterals139 stage 1's committed table (13 endpoints: patched dump, rebound background) and inputs-139.json, which
#: the rebind manifest leaves byte-identical (make_inputs_139_rebind.REBIND_TABLE_SHA, INPUTS139_SHA)
REBIND139_STAGE1 = {"path": f"{_ENS}/laterals139-rebind-20261215/tables/rebind139.json",
                    "sha256": "e5b6dce58ebd77d10e007de1b656ed054fae1ed41567a0fdc44633d68bf80488"}
REBIND139_INPUTS139 = {"path": f"{_ENS}/inputs-139-20261211/inputs-139.json",
                       "sha256": "527d9cd223c5464cf30f7491bfce8520d98be5660af73967e66185e7bbc2db77"}
REBIND139_PW = re.compile(r"ensemble-rebind139-[0-9]{8}T[0-9]{6}Z")
#: periods139's ONE C-ANCHOR: 5b_ALL on U-B lane 0's own patched dump and rebound background, C-BIND vs its product
REBIND139_ANCHOR = {"name": "5b_ALL_b-_j-", "roster": f"{PKG}/tables/rosters/periods-anchor-139.tsv",
                    "npz": (_PS + "eav139-b3-p3/b5/out/b5_ALL_v2.npz",
                            "68635d041220c3e910f5ff191f85467d2a3fefe584aac170686ff369a2400aad"),
                    "bkg": (_PS + "eav139-u1b/lane0/out/bkg_ALL/lat_ALL_bkg.npz",
                            "44af64c8927a4f7d7dae64b4afadeddc101fcd70b40c2fbeec36557a9f6243df"),
                    "reference": (_PS + "eav139-u1b/lane0/out/unf_ALL/5b_ALL_b-_j-.npz",
                                  "1065176a8241d47d76551157d79d9847c4e8889770770b69901dc22453a27e58"),
                    "roots": sorted({_PS + "eav139-b3-p3/b5/out", _PS + "eav139-u1b/lane0/out/bkg_ALL",
                                     _PS + "eav139-u1b/lane0/out/unf_ALL"})}
#: the producer modules the runtime's code_pins requires in a reference's code digests (ensemble_data.code_pins, writer
#: s5p_numerics): a validation record without each of them STOPs every job at C-PINS (read 2 of the rebind classes)
REF_CODE_REQUIRED = frozenset({"s5p_numerics.py", "s5c_unfold.py", "s5e_trace.py", "omnifold_nn_core.py", "xsec_nd.py",
                               "unfold_2d_omnifold_unbinned.py"})
#: the four values re-pointing changes (make_arrays_a_tables.repoint); --out is pinned as $OUT/product in the template
REPOINTED = ("--npz", "--expect-npz-sha256", "--bkg", "--expect-bkg-sha256")


def argv_templates(argvs: dict) -> str:
    """sha256 of {name: argv with each REPOINTED value replaced by ``{<option>}``} (either spelling, --x v or --x=v),
    as compact sorted JSON: every other token of every member's argv, in order, is what the class pins."""
    out = {}
    for name, argv in argvs.items():
        t = list(argv)
        for i, tok in enumerate(argv):
            for k in REPOINTED:
                if tok == k and i + 1 < len(t):
                    t[i + 1] = "{" + k + "}"
                elif tok.startswith(k + "="):
                    t[i] = k + "={" + k + "}"
        out[name] = t
    return hashlib.sha256(json.dumps(out, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def rebind_pairs(wrapper: Path) -> tuple[str, dict]:
    """(stage 1's PW name, {endpoint: {"npz": (path, sha), "bkg": (path, sha)}}): the rebind manifest is EXACTLY the
    stage-1 table's 13 patched dumps at their pins and ONE PW's 13 rebound backgrounds (26 ensemble-inputs/1 entries),
    every entry's receipt a file of W holding its sha256, and inputs-139.json still its own bytes."""
    try:
        return _rebind_pairs(wrapper)
    except (OSError, ValueError) as exc:          # a missing, unreadable or malformed file refuses, never crashes
        raise Refused(f"the rebind manifest or a file it names is unreadable: {exc}") from None


def _rebind_pairs(wrapper: Path) -> tuple[str, dict]:
    committed(wrapper, REBIND139_INPUTS139, "inputs-139.json (unchanged by the rebind manifest)")
    stage1 = json.loads(committed(wrapper, REBIND139_STAGE1, "laterals139 stage 1's table"))
    raw = regular_bytes(wrapper, REBIND139_INPUTS)
    doc = json.loads(raw, object_pairs_hook=unique_pairs)
    entries = obj(doc).get("inputs")
    if set(obj(doc)) != {"schema", "definition", "inputs"} or doc.get("schema") != "ensemble-inputs/1" or \
            doc.get("definition") != "139" or not isinstance(entries, list) or len(entries) != 26 or not all(
                isinstance(e, dict) and set(e) == {"name", "sha256", "receipt"} and HEX64.fullmatch(str(e["sha256"]))
                and isinstance(e["name"], str) and isinstance(e["receipt"], str) for e in entries):
        raise Refused("the rebind manifest is not 26 ensemble-inputs/1 entries of DEF 139")
    pws = {e["name"].split("/")[0] for e in entries if REBIND139_PW.fullmatch(e["name"].split("/")[0])}
    if len(pws) != 1:
        raise Refused(f"the rebind manifest names {sorted(pws)}, not ONE stage-1 PW")
    pw = pws.pop()
    by_name, out = {e["name"]: e for e in entries}, {}
    for ep in obj(stage1).get("endpoints") or []:
        npz, bkg = str(ep["patched"]["path"])[len(_PS):], f"{pw}/out/{ep['out']}"
        if not str(ep["patched"]["path"]).startswith(_PS) or \
                obj(by_name.get(npz)).get("sha256") != ep["patched"]["sha256"] or bkg not in by_name:
            raise Refused(f"{ep.get('endpoint')}: the rebind manifest has no {npz} at stage 1's pin, or no {bkg}")
        out[ep["endpoint"]] = {"npz": (_PS + npz, by_name[npz]["sha256"]), "bkg": (_PS + bkg, by_name[bkg]["sha256"])}
    if len(out) != 13 or len(by_name) != 26:
        raise Refused("the rebind manifest is not the 26 entries of stage 1's 13 endpoints")
    for e in entries:
        if e["sha256"].encode() not in regular_bytes(wrapper, e["receipt"]):
            raise Refused(f"the rebind manifest: the receipt {e['receipt']} does not hold {e['name']}'s sha256")
    return pw, out


def unique_pairs(pairs):
    """json object_pairs_hook: a repeated key refuses (the last would silently win)."""
    keys = [k for k, _ in pairs]
    if len(set(keys)) != len(keys):
        raise ValueError(f"repeated JSON keys {sorted(k for k in set(keys) if keys.count(k) > 1)}")
    return dict(pairs)


def regular_bytes(wrapper: Path, rel: str) -> bytes:
    """A repository-relative file of W: no absolute path, no "..", no symlink on its path under W, a regular file."""
    p = Path(rel)
    if not rel or p.is_absolute() or ".." in p.parts or not p.parts:
        raise ValueError(f"{rel!r} is not a repository-relative path")
    cur = wrapper
    for part in p.parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError(f"{rel} has a symlink on its path")
    if not cur.is_file():
        raise ValueError(f"{rel} is not a regular file")
    return cur.read_bytes()


def rebind_validation(raw: bytes, cls: str, wrapper: Path) -> tuple[bytes, dict]:
    """(the done marker's bytes, run.json): the validation's two blocks through cp.evidence_block, and every field the
    runtime's validation_code reads (as make_arrays_a_tables.class_validation checks them at build time)."""
    want = REBIND139[cls]
    vdir = want["done"].rsplit("/", 1)[0]
    try:
        done_b, run_b = (cp.evidence_block(raw, f"{vdir}/{n}", want["pw"]) for n in ("ensemble_data.done", "run.json"))
        done, run = json.loads(done_b), json.loads(run_b)
    except (cp.Unreadable, ValueError) as exc:
        raise Refused(f"the {cls} validation: {exc}") from None
    wrap = {Path(p).name: hashlib.sha256((wrapper / p).read_bytes()).hexdigest()
            for p in (DATA_WRAPPER, "nd-unfolding/ensemble/ensemble_common.py")}
    checks = {"done": obj(done).get("schema") == "ensemble-data/1" and obj(done).get("verdict") == "PASS"
              and obj(obj(done).get("products")).get("run.json") == hashlib.sha256(run_b).hexdigest(),
              "verdict": obj(run).get("verdict") == "PASS", "mode": obj(run).get("mode") == "reproduction",
              "C-BIND": obj(obj(obj(run).get("controls")).get("C-BIND")).get("pass") is True,
              "definition": obj(run).get("definition") == "135", "writer": obj(run).get("writer") == "s5p_numerics",
              "class": obj(run).get("data_classes") == [want["data_class"]],
              "wrapper": obj(run).get("wrapper_code_sha256") == wrap}
    failed = [k for k, ok in checks.items() if not ok]
    if failed:
        raise Refused(f"the {cls} validation {vdir}: {failed}")
    return done_b, run


def deploy_code(code, what: str) -> dict:
    """{repository path: sha256} of a run record's ``code`` (deploy paths ``.../producer-<40 hex>/<repo path>``)."""
    out = {}
    for k, v in obj(code).items():
        m = re.fullmatch(r"/pscratch/\S+/deploy/producer-[0-9a-f]{40}/(\S+)", str(k))
        if not m or not HEX64.fullmatch(str(v)) or m[1] in out:
            raise Refused(f"{what}: the code record's {k!r} is not a deploy producer path at a sha256")
        out[m[1]] = v
    if not out:
        raise Refused(f"{what}: the run record has no code")
    return dict(sorted(out.items()))


def rebind_member_cmd(cls: str, name: str, table: dict, val: dict, roots: list[str]) -> list[str]:
    """A member's EXACT reference-free cmd (make_arrays_a_tables.rebind_cmds)."""
    return [f"{{W}}/{DATA_WRAPPER}", "--writer", "s5p_numerics", "--argv-json",
            f"{{W}}/{REBIND139[cls]['attempts']}/{name}/argv.json", "--table", "{TABLE}", "--dtype", "float32",
            "--out", "{OUT}", "--out-root", "{ROOT}", "--definition", "139", "--reference-free",
            "--input-manifest", f"{{W}}/{REBIND139_INPUTS}", "--expect-input-manifest-sha256",
            table["input_manifest"]["sha256"], "--validation", val["done"], "--expect-validation-sha256", val["sha256"],
            "--roster", f"{{W}}/{table['roster']['path']}", "--expect-roster-sha256", table["roster"]["sha256"],
            *[x for r in roots for x in ("--input-root", r)], "--producer-repo", "{PROD}"]


def check_rebind139(table: dict, cls: str, wrapper: Path) -> None:
    """laterals139's / periods139's class-defining values, beyond check_table_139's agreement checks: the producer,
    the roster and the rebind manifest by path; the validation read from its COMMITTED fetch at its pinned bytes
    (rebind_validation; its executed code the members' code set, its reference code that set's); the rebind manifest's
    pairs (rebind_pairs); each member's argv the class template (argv_templates) with exactly its endpoint's pair
    re-pointed and --out $OUT/product, its reads that pair, its cmd exactly rebind_member_cmd; input_roots exactly the
    member dumps' directories and stage 1's PW/out; periods139's anchor exactly 5b_ALL on U-B lane 0's inputs."""
    want = REBIND139[cls]
    if table.get("producer_commit") != want["producer"]:
        raise Refused(f"the {cls} table's producer is not {want['producer']}")
    if obj(table.get("roster")).get("path") != want["roster"] or \
            obj(table.get("input_manifest")).get("path") != REBIND139_INPUTS:
        raise Refused(f"the {cls} table's roster or input manifest is not the class's")
    vals = obj(table.get("validations"))
    if list(vals) != [want["validation"]]:
        raise Refused(f"the {cls} table's validations are not exactly {want['validation']!r}")
    v = obj(vals[want["validation"]])
    fetch, fsha = str(v.get("fetch")), str(v.get("fetch_sha256"))
    if not want["fetch"].fullmatch(fetch) or not HEX64.fullmatch(fsha) or \
            (want["fetch_sha256"] is not None and fsha != want["fetch_sha256"]):
        raise Refused(f"the {cls} validation names no committed fetch of the class's validation at its sha256")
    if v.get("done") != want["done"]:
        raise Refused(f"the {cls} validation is not the done marker {want['done']}")
    raw = plain_committed(wrapper, fetch, fsha, f"the {cls} validation's fetch")
    if not re.fullmatch(rb"end=\S+ rc=0", raw.rstrip(b"\n").rsplit(b"\n", 1)[-1]) or \
            re.search(rb"(?m)^FETCH-ERROR", raw):
        raise Refused(f"the {cls} validation's fetch {fetch} does not end [end=... rc=0], or prints a FETCH-ERROR")
    marker, run = rebind_validation(raw, cls, wrapper)
    if hashlib.sha256(marker).hexdigest() != v.get("sha256"):
        raise Refused(f"the {cls} validation is not the done marker {fetch} dumps at {want['done']}")
    executed = deploy_code(run.get("code"), want["done"])
    # the runtime's code_pins: the record's .py basenames (its other keys, candidate settings, are not code)
    ref_code = {k: d for k, d in obj(run.get("reference_code_sha256")).items() if re.fullmatch(r"[a-zA-Z0-9_]+\.py", k)}
    by_base = {Path(p).name: d for p, d in executed.items()}
    if v.get("executed") != executed or not REF_CODE_REQUIRED <= set(ref_code) or \
            any(by_base.get(k) != d for k, d in ref_code.items()):
        raise Refused(f"the {cls} validation's executed code is not its run.json's code record, or its "
                      "reference_code_sha256 is empty or not that code's")
    pw, pairs = rebind_pairs(wrapper)
    members = table["members"]
    argvs = {}
    for m in members:
        e = want["endpoint"].fullmatch(str(m.get("name")))
        if e is None or e[1] not in pairs:
            raise Refused(f"{m.get('name')}: not a {cls} member of a stage-1 endpoint")
        npz, bkg = pairs[e[1]]["npz"], pairs[e[1]]["bkg"]
        rel = f"{want['attempts']}/{m['name']}/argv.json"
        argv = json.loads(plain_committed(wrapper, rel, str(m.get("task_argv_sha256")), f"{m['name']}'s argv.json"))
        got = tuple(producer_option(argv, k) for k in (*REPOINTED, "--out"))
        if got != (npz[0], npz[1], bkg[0], bkg[1], "$OUT/product") or m.get("reads") != dict(sorted((npz, bkg))):
            raise Refused(f"{m['name']}: its argv and reads are not endpoint {e[1]}'s manifest pair and $OUT/product")
        # the census and the runs read the table's producer_argv and read_pins, not the argv file (read 2 MAJOR)
        if m.get("producer_argv") != argv or m.get("read_pins"):
            raise Refused(f"{m['name']}: its producer_argv is not its committed argv.json, or it names read pins")
        argvs[m["name"]] = argv
    roots = sorted({str(Path(p["npz"][0]).parent) for e, p in pairs.items()
                    if any(want["endpoint"].fullmatch(m["name"])[1] == e for m in members)} | {f"{_PS}{pw}/out"})
    if table.get("input_roots") != roots:
        raise Refused(f"the {cls} table's input_roots are not its members' dump directories and {pw}/out: {roots}")
    for m in members:
        if m["cmd"] != rebind_member_cmd(cls, m["name"], table, v, roots) or m.get("code_sha256") != executed:
            raise Refused(f"{m['name']}: its cmd is not the class's exact reference-free cmd, or its code set is not "
                          "the validation's executed code")
    if cls == "periods139":
        argvs.update(check_rebind_anchor(table, executed, wrapper))
    if argv_templates(argvs) != want["argv_template_sha256"]:
        raise Refused(f"the {cls} members' argv are not the class's ({len(argvs)} argv files; template "
                      f"{argv_templates(argvs)}, not {want['argv_template_sha256']})")


def check_rebind_anchor(table: dict, executed: dict, wrapper: Path) -> dict:
    """periods139's ONE anchor: exactly REBIND139_ANCHOR's name, roster, inputs and reference, its code the
    validation's executed set, and its EXACT C-BIND cmd; returns {"anchor:<name>": its argv} for the template."""
    a_spec = REBIND139_ANCHOR
    anchors = obj(table.get("anchors")).get("members") or []
    aroster = obj(obj(table.get("anchors")).get("roster"))
    if len(anchors) != 1 or obj(anchors[0]).get("name") != a_spec["name"] or aroster.get("path") != a_spec["roster"]:
        raise Refused(f"periods139's anchor is not exactly {a_spec['name']} on {a_spec['roster']}")
    a = anchors[0]
    rel = f"{REBIND139['periods139']['attempts']}/anchor-{a['name']}/argv.json"
    argv = json.loads(plain_committed(wrapper, rel, str(obj(a.get("inputs_sha256")).get(rel)), "the anchor's argv.json"))
    got = tuple(producer_option(argv, k) for k in (*REPOINTED, "--out"))
    if got != (*a_spec["npz"], *a_spec["bkg"], "$OUT/product") or \
            (a.get("reference"), a.get("reference_sha256")) != a_spec["reference"] or a.get("code_sha256") != executed:
        raise Refused(f"anchor {a['name']}: its argv, reference or code set is not U-B lane 0's 5b_ALL")
    if a.get("producer_argv") != argv or a.get("read_pins"):
        raise Refused(f"anchor {a['name']}: its producer_argv is not its committed argv.json, or it names read pins")
    want_cmd = [f"{{W}}/{DATA_WRAPPER}", "--writer", "s5p_numerics", "--argv-json", f"{{W}}/{rel}",
                "--reference", a_spec["reference"][0], "--expect-reference-sha256", a_spec["reference"][1],
                "--table", "{TABLE}", "--dtype", "float32", "--out", "{OUT}", "--out-root", "{ROOT}",
                "--definition", "139", "--roster", f"{{W}}/{a_spec['roster']}", "--expect-roster-sha256",
                aroster.get("sha256"), *[x for r in a_spec["roots"] for x in ("--input-root", r)],
                "--producer-repo", "{PROD}"]
    if a.get("cmd") != want_cmd:
        raise Refused(f"anchor {a['name']}: its cmd is not the class's exact C-BIND cmd")
    return {f"anchor:{a['name']}": argv}


def check_anchors_139(table: dict, spec: dict, anchors: list[dict], wrapper: Path) -> None:
    """universes139's C-ANCHOR reproductions: exactly the committed anchor roster's U-A products, each a DEF 139
    C-BIND on that roster."""
    aroster = obj(obj(table.get("anchors")).get("roster"))
    raw = committed(wrapper, aroster, "the anchor roster").decode()
    lines = raw.splitlines()
    head = lines[0].split("\t") if lines else []
    if not {"ensemble", "content", "file_name", "sha256"} <= set(head):
        raise Refused("the anchor roster has no ensemble/content/file_name/sha256 columns")
    col = {k: head.index(k) for k in ("ensemble", "content", "file_name", "sha256")}
    arows = {f[col["file_name"]]: f[col["sha256"]] for f in (l.split("\t") for l in lines[1:])
             if f[col["ensemble"]] == spec["roster_class"] and f[col["content"]] == "fine-grid unfold"}
    if len(arows) != len(lines) - 1 or {f"{a['name']}.npz": a.get("reference_sha256") for a in anchors} != arows:
        raise Refused("the anchors are not the anchor roster's U-A products")
    for a in anchors:
        # its argv file, its read pins exactly when the class's anchors have them (universes139's U-A products do;
        # periods139's 5b_ALL, an s5p_numerics unfold, has none), and the anchor roster
        given = [option_once(a["cmd"], k) for k in ("--argv-json", "--read-pins")]
        if given[0] is None or (given[1] is not None) != spec.get("anchor_read_pins", True) \
                or any(g is not None and not g.startswith("{W}/") for g in given):
            raise Refused(f"anchor {a['name']}: its --argv-json (and --read-pins, if the class's anchors have them) "
                          "are not committed files of W")
        named = {g[4:] for g in given if g is not None} | {aroster.get("path")}
        if not (isinstance(a.get("inputs_sha256"), dict) and set(a["inputs_sha256"]) == named
                and len(named) == 2 + (given[1] is not None)
                and a["inputs_sha256"].get(aroster.get("path")) == aroster.get("sha256")):
            raise Refused(f"anchor {a['name']}: its inputs_sha256 is not exactly its cmd's argv, read pins and the "
                          "anchor roster")
        want = {"--reference": a.get("reference"), "--expect-reference-sha256": a.get("reference_sha256"),
                "--roster": f"{{W}}/{aroster.get('path')}", "--expect-roster-sha256": aroster.get("sha256")}
        if {k: option_once(a["cmd"], k) for k in want} != want or "--reference-free" in a["cmd"] or \
                not (isinstance(a.get("reference"), str) and a["reference"].startswith("/pscratch/")
                     and Path(a["reference"]).name == f"{a['name']}.npz"):
            raise Refused(f"anchor {a['name']}: its cmd is not a DEF 139 C-BIND on its U-A product and the roster")


#: D3's argv shapes: the pilot-c validation each shape names (a Flux universe, a --weights-dir one, the rest)
SHAPES_139 = ("flux", "detector", "plain")


def producer_option(argv: list, name: str) -> str | None:
    """A PRODUCER argv option's value in either form its parser accepts (``--x v`` or ``--x=v``; read 2 of
    universes139); given twice, or with no value, refuses."""
    hits = [(i, t) for i, t in enumerate(argv) if t == name or (isinstance(t, str) and t.startswith(name + "="))]
    if len(hits) > 1:
        raise Refused(f"the producer argv gives {name} {len(hits)} times")
    if not hits:
        return None
    i, t = hits[0]
    value = t[len(name) + 1:] if t != name else (argv[i + 1] if i + 1 < len(argv) else "")
    if not isinstance(value, str) or not value or (t == name and value.startswith("--")):
        raise Refused(f"the producer argv gives {name} no value")             # read 3: never a flag, never empty
    return value


def shape_139(argv: list) -> str:
    u = producer_option(argv, "--universes") or ""
    return "flux" if u.startswith("Flux:") else "detector" if producer_option(argv, "--weights-dir") else "plain"


def plain_committed(wrapper: Path, rel: str, digest: str, what: str) -> bytes:
    """A committed file's bytes, read only after every component under the deploy is a plain directory and the file
    a regular one opened O_NOFOLLOW (read 2 of universes139: never open through a substituted symlink), then
    hashed against its pin."""
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts or not p.parts:
        raise Refused(f"{what}: {rel!r} is not a repository-relative path")
    # each component opened RELATIVE to the verified directory before it, O_NOFOLLOW (read 3: one lookup per
    # component, so no parent can be swapped between the check and the open)
    dflags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fds = [os.open(wrapper, dflags)]
    try:
        for part in p.parts[:-1]:
            fds.append(os.open(part, dflags, dir_fd=fds[-1]))
        fd = os.open(p.parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fds[-1])
        fds.append(fd)
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            raise Refused(f"{what}: {rel} is not a regular file with one link")
        raw = b""
        while chunk := os.read(fd, 1 << 20):
            raw += chunk
    finally:
        for f in reversed(fds):
            os.close(f)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise Refused(f"{what}: {rel} is not {digest}")
    return raw


def table_anchors(table: dict, cls: str) -> list[dict]:
    """The class's C-ANCHOR reproductions (run by the first pass after the table step), or none."""
    return obj(table.get("anchors")).get("members") if reference_free(cls) and CLASSES[cls].get("n_anchors") else []


def check_inputs(members: list[dict], wrapper: Path) -> None:
    for m in members:
        for rel, digest in sorted(m.get("inputs_sha256", {}).items()):
            if regular(wrapper, rel) is None:            # by path before a byte is read (read 4, #1)
                raise Refused(f"{m['name']}: {rel} is not a plain committed file of the deploy")
            if rp.sha256_file(wrapper / rel) != digest:
                raise Refused(f"{m['name']}: {rel} in the wrapper checkout is not {digest}")
        if "reference" not in m and "reads" in m:   # DEF 139 production: no reference (check_table_139)
            continue
        if str(m["reference"]).startswith("/"):     # an anchor's U-A product, in place: re-hashed by the census
            continue
        if regular(wrapper, m["reference"]) is None or rp.sha256_file(wrapper / m["reference"]) != m["reference_sha256"]:
            raise Refused(f"{m['name']}: its reference in W is not {m['reference_sha256']}")


#: s5p_numerics.py imports this module at its top, and ensemble_data.code_pins does not list it, so no table's code_sha256
#: holds it (KI 152): its sha256 at each producer a class table names; None: that producer has no such file
TRUTHS = "nd-unfolding/s5p_truths.py"
TRUTHS_SHA = {
    "4231b14de5ea693e92cb31b1358a816b5c2f6625": "40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913",
    "a4fde1d9cae498d39161dd0478de95258db36c69": "40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913",
    "2c96065956d59b29a1ec0e7c611d52536f92a785": "40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913",
    "c1cba7bfb214a82abde5580c72c9ef3c4704e73f": "6c6dbc052785fbcbb37f0a1475d6222ed264fd67a3f7741df45c5233a34d0632",
    "1a08792570e688c0ff428a5d0c57848559b49531": None}


def check_truths(commit, producer: Path) -> None:
    """The producer clone's s5p_truths.py is the one its commit holds (or is absent, where the commit has none)."""
    if commit not in TRUTHS_SHA:
        raise Refused(f"no {TRUTHS} digest is recorded for producer {commit}")
    want, path = TRUTHS_SHA[commit], producer / TRUTHS
    if want is None:
        if os.path.lexists(path):
            raise Refused(f"{TRUTHS} is at the producer clone, and {commit} has no such file")
    elif regular(producer, TRUTHS) is None or rp.sha256_file(path) != want:
        raise Refused(f"{TRUTHS} at the producer clone is not {want}")


def check_producer(members: list[dict], producer: Path) -> None:
    seen = {}
    for m in members:
        for rel, digest in m.get("code_sha256", {}).items():
            if seen.setdefault(rel, digest) != digest:
                raise Refused(f"{rel}: two members pin different digests")
    if not seen:
        raise Refused("no member pins any producer code")
    for rel, digest in sorted(seen.items()):
        if rp.sha256_file(producer / rel) != digest:
            raise Refused(f"{rel} at the producer clone is not {digest}")


#: binding 2's file-name characters (eavail139_b2_job.py ``embeds``, cov2d-reviewed 2026-12-09)
NAME_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._+~-")


def fence_hit(tok, roots: list[str]) -> bool:
    """A token names a protected path: itself or its ``--option=value`` value, normalized, lies under a root; or a root
    appears ANYWHERE in it and the next character does not continue a file name (binding 2's rule, cov2d-reviewed
    2026-12-09: '--in=Q,/x', '-IQ', 'root://h/Q', 'Q?query', "'Q'", 'Q:' are hits; 'Q.bak' and 'Qx' are other files).
    Every token is tested; no dummy is exempt (none of ``run_pilot.BLIND_DUMMIES`` is a protected root)."""
    tok = str(tok)
    if any(v.startswith("/") and rp.fenced(v, roots) for v in {tok, tok.split("=", 1)[-1]}):
        return True
    for r in roots:
        k = tok.find(r)
        while k >= 0:
            end = k + len(r)
            if end == len(tok) or tok[end] not in NAME_CHARS:
                return True
            k = tok.find(r, k + 1)
    return False


def json_named(cmd: list[str], wrapper: Path, derived: dict | None = None) -> list[str]:
    """Every string of every committed JSON file a cmd token (or its --option=value value) names in the wrapper
    checkout (argv, relocation, read-pins): the producer's real arguments live there, not in the cmd. A relocation
    map's KEYS are excepted: they are the reference's recorded original paths, compared against its metadata and never
    opened (``{field: {original: staged}}``); its values, the paths read, are tested. A relocation file of any other
    shape is refused. ``derived``: {path: bytes} of an argv_rule class's argv files, which exist only once a pass writes
    them; their strings are tested from those bytes."""
    out, cmd = [], [str(x) for x in cmd]
    named = []                                   # every value of a JSON-file option, whatever its form (read 3, #1)
    taken = set()                                # indices already named as an option's value
    for i, tok in enumerate(cmd):
        opt, eq, val = tok.partition("=")
        if opt in JSON_OPTS:
            if not eq and i + 1 >= len(cmd):
                raise Refused(f"{tok} has no value")
            named.append(val if eq else cmd[i + 1])
            if not eq:
                taken.add(i + 1)                 # only a separate value consumes the next token (read 4, #1)
        elif i not in taken and tok.split("=", 1)[-1].endswith(".json"):
            named.append(tok.split("=", 1)[-1])
    for v in named:
        if v in (derived or {}):
            out.extend(rp.json_strings(json.loads(derived[v], object_pairs_hook=unique_keys)))
            continue
        p = Path(v)
        # a JSON argument is a COMMITTED file of the deploy, never another tree's (reads 2 and 3, #1): an absolute
        # path, checked by path before it is opened, a regular file with no symlink below the wrapper
        if not (p.is_absolute() and p.is_relative_to(wrapper)) or regular(wrapper, p.relative_to(wrapper).as_posix()) is None:
            raise Refused(f"{v}: a JSON argument not an absolute plain file of the deploy {wrapper}")
        doc = json.loads(p.read_bytes(), object_pairs_hook=unique_keys)
        if p.name == "relocation.json":
            if not (isinstance(doc, dict) and all(isinstance(v, dict) and all(isinstance(x, str) for x in v.values())
                                                  for v in doc.values())):
                raise Refused(f"{p}: a relocation map is not {{field: {{original: staged}}}}")
            out.extend(x for v in doc.values() for x in v.values())
        else:
            out.extend(rp.json_strings(doc))
    return out


def check_reads(table: dict, members: list[dict], wrapper: Path, producer: Path, cls: str) -> int:
    roots = rp.fence_roots(wrapper, table["fence"])
    values = {**rp.BLIND_DUMMIES, "ARGV": "/ARGV", "W": wrapper, "PROD": producer}
    argvs = rule_argvs(cls, wrapper) if CLASSES[cls].get("argv_rule") else {}
    derived = {argv_token(name).replace("{ARGV}", "/ARGV"): raw for name, raw in argvs.items()}
    n = 0
    for spec in table_specs(table, cls):                                   # each table step is a read too
        tcmd = rp.fill(spec["cmd"], values)
        tjson = json_named(tcmd, wrapper, derived)        # paths checked BEFORE the frozen blinding check opens a byte (read 3)
        rp.check_blinding("table", tcmd, [], wrapper)
        for p in [*tcmd, *tjson]:                                 # the table step is a read too (read 2, #1)
            if rp.names_tape(p):                 # every decoded string, whatever file it came from (read 4, #1)
                raise Refused(f"the table step: {p} names a blinded staged path (the blinding rule)")
            if fence_hit(p, roots):
                raise Refused(f"the table step: {p} names a cov2d protected path")
    for m in members:
        reads = m.get("reads_receipted") or {}
        plain = m.get("reads") or {}                     # DEF 139: {path: sha256}, re-hashed by the census
        cmd = rp.fill(m["cmd"], values)
        mjson = json_named(cmd, wrapper, derived)
        rp.check_blinding(m["name"], cmd, [*reads, *plain], wrapper)
        pins = m.get("read_pins") or {}
        if not isinstance(pins, dict):                   # never read as absent: that would drop pins from the scan
            raise Refused(f"{m['name']}: read_pins is a {type(pins).__name__}, not a map")
        ref = [m["reference"]] if str(m.get("reference", "")).startswith("/") else []
        for p in [*reads, *plain, *pins, *ref, *cmd, *mjson]:
            if rp.names_tape(p):
                raise Refused(f"{m['name']}: {p} names a blinded staged path (the blinding rule)")
            if fence_hit(p, roots):
                raise Refused(f"{m['name']}: {p} names a cov2d protected path")
        for p, row in sorted(reads.items()):
            st = os.lstat(p)
            if (st.st_size, st.st_mtime_ns) != (row["size"], row["mtime_ns"]):
                raise Refused(f"{m['name']}: {p} is not the receipted file (size or mtime_ns differs)")
            n += 1
    return n


def hash_plain(path: str) -> tuple[str, int, int]:
    """(sha256, size, mtime_ns) of a regular file opened O_NOFOLLOW, unchanged (size, mtime) while it was read."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise Refused(f"{path} is not a regular file")
        h = hashlib.sha256()
        while True:
            b = os.read(fd, 1 << 24)
            if not b:
                break
            h.update(b)
        st2 = os.fstat(fd)
    finally:
        os.close(fd)
    if (st2.st_size, st2.st_mtime_ns) != (st.st_size, st.st_mtime_ns):
        raise Refused(f"{path} changed while it was hashed")
    return h.hexdigest(), st.st_size, st.st_mtime_ns


def census_pins(members: list[dict], anchors: list[dict], validations: dict | None = None) -> dict:
    """{path: sha256} of every in-place file a DEF 139 run reads: the members' reads, each anchor's U-A product,
    read pins, npz and dump, and each D3 validation's done marker. One path, one pin."""
    want = {}

    def add(p, d, who):
        if not (isinstance(p, str) and p.startswith("/") and HEX64.fullmatch(str(d))):
            raise Refused(f"{who}: {p!r} -> {d!r} is not an absolute path and a sha256")
        if want.setdefault(p, d) != d:
            raise Refused(f"{p}: two pins ({want[p]}, {d}; {who})")

    for m in members:
        for p, d in m["reads"].items():
            add(p, d, m["name"])
        if str(m.get("reference", "")).startswith("/"):   # an in-place C-BIND reference (cresp139's U-B products):
            add(m["reference"], m.get("reference_sha256"), m["name"])   # hashed before any charge (read-cresp139-1)
    for an in anchors:
        add(an.get("reference"), an.get("reference_sha256"), an["name"])
        for p, d in obj(an.get("read_pins")).items():
            add(p, d, an["name"])
        argv = an.get("producer_argv") or []
        for path, pin in (("--npz", "--expect-npz-sha256"), ("--bkg", "--expect-bkg-sha256")):
            add(producer_option(argv, path), producer_option(argv, pin), an["name"])
    for shape, v in sorted(obj(validations).items()):
        add(obj(v).get("done"), obj(v).get("sha256"), f"validation {shape}")
    return want


def cmd_roots(cmd: list) -> list[str]:
    """A wrapper cmd's --input-root values in order, in either form the wrapper's parser takes (``--input-root v`` or
    ``--input-root=v``; read 4 of universes139); one given with no value refuses."""
    out = []
    for i, t in enumerate(cmd):
        if t == "--input-root":
            if i + 1 >= len(cmd) or not isinstance(cmd[i + 1], str) or not cmd[i + 1] or cmd[i + 1].startswith("--"):
                raise Refused("an --input-root with no value")
            out.append(cmd[i + 1])
        elif isinstance(t, str) and t.startswith("--input-root="):
            if not t[len("--input-root="):]:
                raise Refused("an --input-root= with no value")
            out.append(t[len("--input-root="):])
    return out


def census_roots(members: list[dict], anchors: list[dict]) -> list[str]:
    """Every --input-root of every member and anchor cmd: each must be an existing DIRECTORY with no symlink on its
    path (ensemble_data.allowed_roots refuses a non-directory root; read 1 of universes139, BLOCKER)."""
    roots = sorted({r for m in [*members, *anchors] for r in cmd_roots(m["cmd"])})
    for r in roots:
        try:
            is_dir = stat.S_ISDIR(os.lstat(r).st_mode)
        except OSError as e:
            raise Refused(f"the input root {r} is not there: {e}") from None
        if os.path.realpath(r) != r or not is_dir:
            raise Refused(f"the input root {r} is not a directory with no symlink on its path")
    return roots


def open_dir_nofollow(path: Path) -> int:
    """A directory fd reached from "/" one component at a time, each O_DIRECTORY|O_NOFOLLOW (no symlink anywhere)."""
    dflags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/", dflags)
    try:
        for part in Path(path).parts[1:]:
            nxt = os.open(part, dflags, dir_fd=fd)
            os.close(fd)
            fd = nxt
    except BaseException:
        os.close(fd)
        raise
    return fd


def read_at(dfd: int, name: str) -> bytes:
    """A regular file's bytes under the directory fd, opened O_NOFOLLOW, unchanged in size and mtime while read."""
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise Refused(f"{name} is not a regular file")
        raw = b""
        while chunk := os.read(fd, 1 << 20):
            raw += chunk
        st2 = os.fstat(fd)
    finally:
        os.close(fd)
    if (st2.st_size, st2.st_mtime_ns) != (st.st_size, st.st_mtime_ns):
        raise Refused(f"{name} changed while it was read")
    return raw


def validation_chains(validations: dict | None) -> None:
    """Each D3 validation's whole chain on the cluster, before any charge (read 2 of universes139): its done marker
    (already census-hashed against its pin) names SHA256SUMS by digest and run.json among its products; both must be
    there, plain, at those digests."""
    for shape, v in sorted(obj(validations).items()):
        done = Path(obj(v).get("done", ""))
        try:
            # read 3: the marker's path is canonical and its ONE buffer is at its pin before either sibling is opened
            if not done.is_absolute() or os.path.realpath(done) != str(done):
                raise Refused(f"validation {shape}: {done} is not a canonical path")
            # read 4: the attempt directory is opened ONCE, by a no-follow walk from "/", and the marker and both
            # siblings are read relative to it, so no directory swapped after the marker's check is read through
            dfd = open_dir_nofollow(done.parent)
            try:
                raw = read_at(dfd, done.name)
                if hashlib.sha256(raw).hexdigest() != obj(v).get("sha256"):
                    raise Refused(f"validation {shape}: {done} is not its pin")
                marker = json.loads(raw)
                sums_sha = hashlib.sha256(read_at(dfd, "SHA256SUMS")).hexdigest()
                run_sha = hashlib.sha256(read_at(dfd, "run.json")).hexdigest()
            finally:
                os.close(dfd)
        except (OSError, ValueError) as e:
            raise Refused(f"validation {shape}: its chain at {done.parent} is unreadable: {e}") from None
        if not (isinstance(marker, dict) and marker.get("sha256sums_sha256") == sums_sha
                and obj(marker.get("products")).get("run.json") == run_sha):
            raise Refused(f"validation {shape}: {done.parent}'s SHA256SUMS or run.json is not its done marker's")


def census_139(a, members: list[dict], anchors: list[dict], validations: dict | None = None) -> dict:
    """The director's D2 (2026-12-11: the inputs are read IN PLACE, and the login re-hashes every manifest input):
    the preflight (on the login node, before any charge) re-hashes every file the run reads against its pin and
    records its size and mtime_ns; the debug pass re-hashes its own members' reads; every later pass refuses unless
    each file still has the size and mtime_ns the preflight recorded. Every path must have no symlink on it (its
    realpath is itself), so an alias of a parent directory cannot stand in for the file the census named. The census
    is the pass-entry check; the BYTES each member uses are the wrapper's own C-INPUT pins, re-hashed by it before and
    after use."""
    want = census_pins(members, anchors, validations)
    if a.which == "debug":                                  # the smoke checks only what it runs (read 2)
        names = set(DEBUG_MEMBERS[a.cls])
        census_roots([m for m in members if m["name"] in names], [])
        want = {p: want[p] for m in members if m["name"] in names for p in m["reads"]}
    else:
        census_roots(members, anchors)
    for p in want:
        if os.path.realpath(p) != p:
            raise Refused(f"{p} has a symlink on its path")
    if a.which in ("preflight", "debug"):
        out = {}
        for p, d in sorted(want.items()):
            try:
                sha, size, mtime = hash_plain(p)
            except OSError as e:
                raise Refused(f"{p} is unreadable: {e}") from None
            if sha != d:
                raise Refused(f"{p} re-hashes to {sha}, not its pin {d}")
            out[p] = {"sha256": d, "size": size, "mtime_ns": mtime}
        if a.which == "preflight":                          # after every path, the markers included, is checked
            validation_chains(validations)
        return out
    pre = json.loads((a.pw / "preflight" / "preflight.json").read_text())
    cen = obj(pre.get("input_census"))
    if set(cen) != set(want):
        raise Refused("the preflight's input census is not this table's read set")
    for p, d in sorted(want.items()):
        try:
            row, st = obj(cen[p]), os.lstat(p)
        except OSError as e:
            raise Refused(f"{p} is unreadable: {e}") from None
        if not stat.S_ISREG(st.st_mode) or row.get("sha256") != d or \
                (st.st_size, st.st_mtime_ns) != (row.get("size"), row.get("mtime_ns")):
            raise Refused(f"{p} is not the file the preflight re-hashed (size, mtime_ns or pin differs)")
    return cen


# ------------------------------------------------------------------------------------------------- the plan

def tl_seconds(s) -> int:
    """[D-]HH:MM:SS in whole seconds (the cap's own parse, then checked to be whole)."""
    sec = cap.tl_hours(s) * 3600
    if abs(sec - round(sec)) > 1e-6:
        raise Refused(f"time limit {s!r} is not whole seconds")
    return round(sec)


def tl_hours(s) -> float:
    return cap.tl_hours(s)


def check_plan(plan: dict, cls: str, members: list[dict], table_ref: dict, table: dict, wrapper: Path, debug_receipt,
               *, scratch: Path | None = None, slurm: bool = False, plan_sha256: str | None = None) -> dict:
    s, n_tasks, held, pilot = plan_fields(plan, cls, len(members), wrapper)
    out = {"pilot_pass": pilot,
           "debug_run": debug_gate(debug_receipt, wrapper, cls, members, table, table_ref, scratch=scratch,
                                   slurm=slurm, plan_sha256=plan_sha256)}
    return {**{k: s[k] for k in SET_FIELDS}, "n_members": len(members), "n_tasks": n_tasks, "held_node_h": held,
            "gates": out}


def plan_fields(plan: dict, cls: str, n_members: int, wrapper: Path) -> tuple[dict, int, float, dict]:
    """Every plan check but the smoke's receipt, SHARED by the submit's passes and the smoke (read 2 of the package,
    #8): exact keys, every field bound and of its type and form, the basis committed, the pilot gate, and the cap at
    full time limits. Returns (the class block, n_tasks, held node-h, the pilot gate's record)."""
    if set(obj(plan.get("gates"))) != PLAN_GATES:
        raise Refused(f"the plan's gates are {sorted(obj(plan.get('gates')))}, not {sorted(PLAN_GATES)}")
    s = plan_class(plan, cls)
    missing = [k for k in SET_FIELDS if s.get(k) is None]
    if missing:
        raise Refused(f"UNBOUND: plan class {cls!r} has null {missing}")
    ints = ("members_per_task", "array_max_concurrent", "scratch_need_kib")
    if not (all(isinstance(s[k], int) and not isinstance(s[k], bool) and s[k] >= 1 for k in ints)
            and isinstance(s["run_tag"], str) and re.fullmatch(r"[a-z0-9]{1,16}", s["run_tag"])
            and isinstance(plan.get("note"), str) and plan.get("schema") == PLAN_SCHEMA
            and all(isinstance(s[k], str) for k in ("time_limit", "repeat_time_limit", "first_time_limit"))):
        raise Refused(f"plan class {cls!r}: a field has the wrong type or form")
    if s["run_tag"] != CLASSES[cls].get("job_tag", cls[:3]):
        raise Refused(f"plan class {cls!r}: its run_tag {s['run_tag']!r} is not the class's own tag")
    committed(wrapper, s["basis"], f"plan class {cls!r} basis")
    pilot = pilot_gate(plan["gates"].get("pilot_pass"), wrapper)
    n_tasks = math.ceil(n_members / s["members_per_task"])
    held = cap.cap_gate(n_tasks, s["time_limit"], s["repeat_time_limit"], s["first_time_limit"],
                        s["reservation_node_h"], s["cap_node_h"])
    # the held node-h sent to iris is EXACT (read 3, #10): computed in seconds, it must be a whole multiple of 3.6 s
    # (0.001 node-h), so the 3-decimal value the cap returns is the true charge, never one rounded down
    secs = sum(tl_seconds(s[k]) * w for k, w in (("first_time_limit", 1), ("time_limit", n_tasks),
                                                  ("repeat_time_limit", n_tasks)))
    if Fraction(secs, 3600) != Fraction(str(held)):
        raise Refused(f"held {Fraction(secs, 3600)} node-h is not exact at 3 decimals ({held}): align the time limits")
    return s, n_tasks, held, pilot


def plan_class(plan: dict, cls: str) -> dict:
    """The plan's class block, with EXACTLY the fields SET_FIELDS (read 1 of the package, F3: an extra key such as
    ``n_tasks`` or ``held_node_h`` could otherwise shadow the computed values), and the plan's own keys exactly these."""
    if set(plan) != {"schema", "classes", "gates", "note"}:
        raise Refused(f"the plan's keys are {sorted(plan)}, not schema, classes, gates, note")
    s = obj(plan.get("classes")).get(cls)
    if not isinstance(s, dict):
        raise Refused(f"the plan has no class {cls!r}")
    if set(s) != set(SET_FIELDS):
        raise Refused(f"plan class {cls!r} has fields {sorted(s)}, not {sorted(SET_FIELDS)}")
    return s


def debug_plan(wrapper: Path, cls: str, n_members: int) -> dict:
    """The debug pass: the plan COMMITTED at the deploy (the one the submit at this M will bind) has every field
    bound and prices within its cap, so a smoke never runs at an M whose plan could not be submitted (read 1, F3).
    Its gates (the pilot verdict, the smoke's own receipt) are the submit's."""
    path = wrapper / PKG / "plan.json"
    if regular(wrapper, f"{PKG}/plan.json") is None:
        raise Refused(f"{path} is not a plain committed file of the deploy")
    plan = json.loads(path.read_bytes())
    if plan.get("schema") != PLAN_SCHEMA:
        raise Refused(f"{path}: schema {plan.get('schema')!r}, not {PLAN_SCHEMA}")
    _, n_tasks, held, _ = plan_fields(plan, cls, n_members, wrapper)
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "n_tasks": n_tasks,
            "held_node_h": held}


def pilot_gate(ref, wrapper: Path) -> dict:
    text = committed(wrapper, ref, "pilot_pass").decode()
    first = text.splitlines()[0] if text else ""
    if not PILOT_PASS_LINE.fullmatch(first):          # an explicit affirmative verdict, nothing else (read 3, #9)
        raise Refused(f"pilot_pass: {ref['path']} line 1 is not a PASS verdict ({first[:120]!r})")
    return {"pass": True, "path": ref["path"]}


# ------------------------------------------------------------------------------------------- the debug receipt

def is_debug_pw(pw: Path) -> bool:
    m = pw / DEBUG_MARKER
    if not (DEBUG_PW.fullmatch(pw.name) and m.is_file() and not m.is_symlink()):
        return False
    try:
        return json.loads(m.read_text()).get("schema") == "ensemble-debug-pw/1"
    except (OSError, ValueError, AttributeError):
        return False


def debug_receipt_bytes(spec, cls: str | None = None, scratch: Path | None = None) -> tuple[bytes, dict]:
    """``ABSPATH:SHA`` of the debug receipt: ``<debug PW>/debug/debug-run.json``, no symlink on the way, read once
    (O_NOFOLLOW), re-hashing to SHA; given ``cls`` and ``scratch``, the PW is ``ensemble-debug-arraysa-<cls>-<UTC>``
    directly under ``scratch`` (ll5d-launch's rule)."""
    if spec is None:
        raise Refused("UNBOUND: --debug-receipt (the real-entrypoint smoke must have PASSED; the submit GO names it)")
    path, sep, digest = str(spec).rpartition(":")
    if not sep or not HEX64.fullmatch(digest) or not Path(path).is_absolute():
        raise Refused(f"--debug-receipt {spec}: expected ABSOLUTE-PATH:SHA256")
    real = Path(path).resolve(strict=True)
    if not (real == Path(path) and real.name == "debug-run.json" and real.parent.name == "debug"
            and is_debug_pw(real.parent.parent)):
        raise Refused(f"--debug-receipt {path} ({real}) is not debug/debug-run.json of a debug PW, with no symlink")
    pw = real.parent.parent
    if cls is not None and not (pw.name.startswith(f"ensemble-debug-arraysa-{cls}-")
                                and scratch is not None and pw.parent == Path(scratch).resolve()):
        raise Refused(f"--debug-receipt {path}: its PW is not ensemble-debug-arraysa-{cls}-<UTC> under {scratch}")
    fd = os.open(real, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Refused(f"--debug-receipt {real} is not a regular file")
        with os.fdopen(fd, "rb", closefd=False) as fh:
            raw = fh.read()
    finally:
        os.close(fd)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise Refused(f"--debug-receipt {real} re-hashes to {hashlib.sha256(raw).hexdigest()}, not {digest}")
    return raw, {"path": str(real), "sha256": digest}


def sacct_job(jid: str) -> list[list[str]]:
    r = subprocess.run(["sacct", "-X", "-n", "-P", "-j", jid, "-o", ",".join(SACCT_FIELDS)], stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise Refused(f"sacct -j {jid} failed (rc {r.returncode}): {r.stderr.strip()[-300:]}")
    return [line.split("|", len(SACCT_FIELDS) - 1) for line in r.stdout.splitlines() if line.strip()]


def smoke_submit_line_ok(line: str, pw: Path, d: dict, cls: str) -> bool:
    """The login's debug sbatch: ``sbatch ... -q debug ... -J <debug name> ... <PW>/job/sbatch_arrays_a.sh <PW> <M>
    <class> debug <PW>/tables/<table>:<sha>``; options in any order, the script and its arguments last."""
    toks = line.split()
    pairs = set(zip(toks, toks[1:]))
    tail = [f"{pw}/job/sbatch_arrays_a.sh", str(pw), str(d.get("deploy_commit")), cls, "debug",
            f"{pw}/tables/{table_name(cls)}:{obj(d.get('table')).get('sha256')}"]
    return (toks[:1] == ["sbatch"] and toks[-len(tail):] == tail and ("-q", "debug") in pairs
            and ("-J", job_names(cls)["debug"]) in pairs)


def debug_job_gate(receipt: Path, d: dict, cls: str, wrapper: Path) -> dict:
    """The smoke WAS a Slurm job: the receipt's ``slurm_job`` is the PW's ``debug.jobid`` (written by the login at
    sbatch), and sacct shows that one allocation, named for the debug pass, account m3246_g, QOS debug, at most
    30 min, COMPLETED 0:0, on the receipt's node, whose submit line ran the PW's private copy of the deploy's job
    script with this PW, merge commit, class and table (ll5d-launch's debug_job_gate)."""
    pw = receipt.parent.parent
    jid = (pw / "debug.jobid").read_text().strip()
    if not re.fullmatch(r"\d+", jid) or str(d.get("slurm_job")) != jid or d.get("array_job") not in (None, ""):
        raise Refused(f"debug job: the receipt's slurm_job {d.get('slurm_job')!r} is not the PW's debug.jobid {jid!r}")
    job = pw / "job" / "sbatch_arrays_a.sh"
    if job.is_symlink() or rp.sha256_file(job) != rp.sha256_file(wrapper / PKG / "sbatch_arrays_a.sh"):
        raise Refused(f"debug job: {job} is not this deploy's sbatch_arrays_a.sh")
    rows = sacct_job(jid)
    if len(rows) != 1 or len(rows[0]) != len(SACCT_FIELDS):
        raise Refused(f"debug job {jid}: sacct gave {len(rows)} rows, not one allocation: {rows[:3]}")
    row = dict(zip(SACCT_FIELDS, rows[0]))
    checks = {"JobID": row["JobID"] == jid, "JobName": row["JobName"] == job_names(cls)["debug"],
              "Account": row["Account"] == "m3246_g", "QOS": row["QOS"] in DEBUG_QOS,
              "TimelimitRaw": row["TimelimitRaw"].isdigit() and 0 < int(row["TimelimitRaw"]) <= 30,
              "State": row["State"] == "COMPLETED", "ExitCode": row["ExitCode"] == "0:0",
              "NodeList": bool(d.get("node")) and row["NodeList"] == d.get("node"),
              "SubmitLine": smoke_submit_line_ok(row["SubmitLine"], pw, d, cls)}
    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise Refused(f"debug job {jid}: sacct {row} fails {failed}")
    return {"pass": True, "job": jid, "sacct": row}


def batch_shape(table: dict) -> tuple[dict, list]:
    """A set A batch's table with its range taken out: the class, the roster's path and digest, and each member's name,
    stem, pair, task digest and argv file. Two batches of one class are equal here in everything else, member by member
    (the distinct members, which are one)."""
    ref = table["roster"]

    def blank(x, m):
        names = {ref["path"]: "R", f"{{W}}/{ref['path']}": "R", ref["sha256"]: "S", argv_token(m["name"]): "A"}
        if isinstance(x, dict):
            return {blank(k, m): blank(v, m) for k, v in x.items()}
        if isinstance(x, list):
            return [blank(v, m) for v in x]
        return names.get(x, x) if isinstance(x, str) else x
    shapes = []
    for m in table["members"]:
        s = blank({k: v for k, v in m.items() if k not in ("name", "stem", "pair", "task_argv_sha256")}, m)
        if s not in shapes:
            shapes.append(s)
    return blank({k: v for k, v in table.items() if k not in ("class", "roster", "members")}, table["members"][0]), shapes


def debug_twin(table: dict, table_ref: dict, cls: str, wrapper: Path) -> tuple[str, dict, dict]:
    """(class, table, table ref) whose debug smoke this class's submit needs: its own, or for a class of DEBUG_OF the
    named batch's committed table, which must equal this one in everything but the member range and roster (the
    director, 2026-12-22: ONE debug job for the three batches). The receipt's own checks require the same deploy
    commit, code and plan."""
    twin = DEBUG_OF.get(cls)
    if twin is None:
        return cls, table, table_ref
    digest = sums_digest(wrapper, table_name(twin))
    other = json.loads(plain_committed(wrapper, f"{PKG}/tables/{table_name(twin)}", digest, f"the {twin} table"))
    if other.get("class") != twin or batch_shape(other) != batch_shape(table) or len(batch_shape(table)[1]) != 1:
        raise Refused(f"the {cls} table differs from the {twin} table, whose debug smoke it would use, in more than its "
                      "member range and roster")
    return twin, other, {"sha256": digest}


def debug_gate(spec, wrapper: Path, cls: str, members: list[dict], table: dict, table_ref: dict, *,
               scratch: Path | None = None, slurm: bool = False, plan_sha256: str | None = None) -> dict:
    cls, table, table_ref = debug_twin(table, table_ref, cls, wrapper)
    raw, ref = debug_receipt_bytes(spec, cls if scratch is not None else None, scratch)
    d = json.loads(raw)
    rows = d.get("attempts") if isinstance(d.get("attempts"), dict) else {}
    want = set(DEBUG_MEMBERS[cls])
    # a per-dump class's debug job builds the table steps its debug members read, keyed by the step's ``member`` (the
    # dump's key: lat_<E>_v2, b5_<P>_v2; a member's own name for cresp139) -- never the member names themselves (read 1
    # of the rebind classes, BLOCKER 1)
    want_steps = debug_table_steps(table, cls) if CLASSES[cls].get("per_member_tables") else set()
    checks = {"schema": d.get("schema") == DEBUG_RECEIPT, "class": d.get("class") == cls,
              "pass_all": d.get("pass_all") is True,
              "table": obj(d.get("table")).get("sha256") == table_ref["sha256"],
              "producer": d.get("producer_commit") == table["producer_commit"],
              "code": d.get("code") == code_digests(wrapper),
              "deploy": d.get("deploy_commit") == deploy_head(wrapper),
              "table_step": (set(obj(d.get("table_steps"))) == want_steps and bool(want_steps)
                             and all(obj(s).get("rc") == 0 and HEX64.fullmatch(str(obj(s).get("sha256")))
                                     for s in obj(d.get("table_steps")).values()))
                            if CLASSES[cls].get("per_member_tables") else obj(d.get("table_step")).get("rc") == 0,
              "members": set(rows) == want and all(r.get("rc") == 0 and r.get("verdict") == "PASS"
                                                   for r in rows.values()),
              # the plan's confirmation (the director, 2026-12-10): every member step under MEMBER_BUDGET_S. A row's
              # seconds can only OVERSTATE its step (run_members waits in launch order), so this never passes late.
              "member_time": bool(rows) and all(isinstance(r.get("seconds"), (int, float))
                                                and not isinstance(r.get("seconds"), bool)
                                                and 0 < r["seconds"] < member_budget_s(cls) for r in rows.values()),
              "plan": plan_sha256 is None or obj(d.get("committed_plan")).get("sha256") == plan_sha256}
    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise Refused(f"debug_run.{cls}: the receipt is not a PASS on this class, table, producer and code ({failed})")
    out = {"pass": True, **ref}
    if slurm:
        out["job"] = debug_job_gate(Path(ref["path"]), d, cls, wrapper)
    return out


#: a class whose table stays committed (periods139r's is derived from it, and its finished PWs are still fetched and
#: verified) but which never runs again (DIR-RULING-PERIODFIX-NOATIME-1222): the login refuses its debug and submit too
SUPERSEDED = {"periods139": "periods139r"}


def mode_guard(a) -> None:
    """Production never writes to a debug PW, and the debug pass runs only in one. No pass runs with ENS_DRY_RUN
    set: this class has no dry run, so an inherited one is refused rather than ignored."""
    if a.cls in SUPERSEDED:
        raise Refused(f"class {a.cls} is superseded by {SUPERSEDED[a.cls]}: it never runs again")
    if DRY_ENV in os.environ:
        raise Refused(f"{DRY_ENV}={os.environ[DRY_ENV]!r} is set: the data wrapper has no dry run, refused")
    if a.which == "debug":
        # and this class's (delta read of LANE 2, MINOR: another class's debug PW passed a direct invocation)
        if not (is_debug_pw(a.pw) and a.pw.name.startswith(f"ensemble-debug-arraysa-{a.cls}-")):
            raise Refused(f"the debug pass runs only in a debug PW (ensemble-debug-arraysa-{a.cls}-<UTC> holding "
                          f"{DEBUG_MARKER}), not {a.pw}")
        return
    if a.pw.name.startswith("ensemble-debug-") or (a.pw / DEBUG_MARKER).exists():
        raise Refused(f"{a.pw} is a debug PW: production never writes there")


# ---------------------------------------------------------------------------------------------- the members

def task_members(members: list[dict], n: int, k: int) -> list[dict]:
    if not (isinstance(k, int) and 0 <= k and k * n < len(members)):
        raise Refused(f"task {k} is outside 0..{math.ceil(len(members) / n) - 1}")
    return members[k * n:(k + 1) * n]


def step_cmd(member: dict, wrapper: Path, producer: Path, table_path, out: Path, root: Path) -> list[str]:
    """The member's cmd filled; ``table_path`` is the shared table's path, or {member: path} for a per-dump class."""
    if isinstance(table_path, dict):
        table_path = table_path[member["name"]]
    return rp.fill(member["cmd"], {"W": wrapper, "PROD": producer, "TABLE": table_path, "OUT": out, "ROOT": root,
                                 "ARGV": root / "argv"})


def place_argvs(g: dict, cls: str, root: Path, names: list[str], table: bool = False) -> None:
    """An argv_rule class: write each named member's derived argv.json under this pass's own root (an allowed read root
    of ensemble_data), a new file read back at the sha256 its roster row gives, before any step starts; ``table``: the
    first member's too, which the table step reads. A class with committed argv files writes nothing."""
    if not CLASSES[cls].get("argv_rule"):
        return
    argvs, want = rule_argvs(cls, g["wrapper"]), {m["name"]: m["task_argv_sha256"] for m in g["members"]}
    (root / "argv").mkdir()
    for name in dict.fromkeys([*([g["members"][0]["name"]] if table else []), *names]):
        path = root / "argv" / f"{name}.argv.json"
        with open(path, "xb") as fh:
            fh.write(argvs[name])
        if regular(root, f"argv/{path.name}") is None or rp.sha256_file(path) != want[name]:
            raise Refused(f"{path} is not the roster's task argv {want[name]}")


def attempt(member: dict) -> dict:
    """The member as run_pilot's attempt (read_record, c_repeat): pilot-c's data-row rule."""
    return {"attempt": member["name"], "writer": member["writer"], "member": member["name"], "repeat": member["repeat"]}


def regular(base: Path, rel: str) -> Path | None:
    """``base/rel`` if every component below ``base`` is a real directory or (the last) a regular file with one link,
    no symlink, no ``..``; else None."""
    if not rel or rel.startswith("/") or any(c in ("", ".", "..") for c in rel.split("/")):
        return None
    cur = base
    for c in rel.split("/"):
        cur = cur / c
        try:
            st = os.lstat(cur)
        except OSError:
            return None
        if stat.S_ISLNK(st.st_mode):
            return None
    return cur if stat.S_ISREG(st.st_mode) and st.st_nlink == 1 else None


def member_checks(member: dict, out: Path) -> dict:
    """The member's evidence, bound through the wrapper's own done marker (``ensemble_data.publish_verdict``; read 1
    of the package, F8): ``ensemble_data.done`` a regular file with verdict PASS whose ``products`` (path -> sha256)
    name ``run.json``, exactly ``product/<reference name>`` as the only product npz, exactly ONE column
    (``product/ensemble-columns/*.npz``) and exactly ONE side file (``product/ensemble-union/*.npz``); each a regular,
    unlinked file under the attempt whose sha256 is the marker's; ``product/`` holds no other npz; ``run.json`` says
    PASS. The class verifier re-checks all of it from the class manifest."""
    ref = Path(member["reference"]).name if "reference" in member else f"{member['name']}.npz"
    res = {"done": False, "exact_product": False, "column": False, "union": False, "listing": False,
           "sums": False, "run_json": False, "digests": False}
    done = regular(out, DONE_MARKER)
    if done is None:
        res["pass"] = False
        return res
    try:
        marker = json.loads(done.read_bytes(), object_pairs_hook=unique_keys)   # a repeated key refuses (read 3, #3)
    except (ValueError, Refused):
        marker = {}
    prods = marker.get("products") if isinstance(marker, dict) else None
    res["done"] = (isinstance(prods, dict) and marker.get("schema") == DONE_SCHEMA and marker.get("verdict") == "PASS"
                   and all(isinstance(v, str) and HEX64.fullmatch(v) for v in prods.values()))
    if res["done"]:
        cols = [k for k in prods if re.fullmatch(r"product/ensemble-columns/[^/]+\.npz", k)]
        unions = [k for k in prods if re.fullmatch(r"product/ensemble-union/[^/]+\.npz", k)]
        res["exact_product"] = f"product/{ref}" in prods
        res["column"], res["union"] = len(cols) == 1, len(unions) == 1
        # the wrapper's C-REHASH publishes exactly these four and nothing else under product/ (ensemble_data, "extra")
        listed = {f"product/{ref}", *cols, *unions, "run.json"}
        tree = ({p.relative_to(out).as_posix() for p in (out / "product").rglob("*") if not p.is_dir()}
                if (out / "product").is_dir() else set())
        res["listing"] = set(prods) == listed and len(listed) == 4 and tree == listed - {"run.json"}
        # SHA256SUMS is exactly evw5d.sums_text(products), and at the marker's digest (read 3, #3: what it lists)
        sums = regular(out, "SHA256SUMS")
        want = "".join(f"{prods[k]}  {k}\n" for k in sorted(prods)).encode()
        res["sums"] = (sums is not None and sums.read_bytes() == want
                       and hashlib.sha256(want).hexdigest() == marker.get("sha256sums_sha256"))
        files = {k: regular(out, k) for k in prods}
        res["digests"] = all(f is not None and rp.sha256_file(f) == prods[k] for k, f in files.items())
        run = files.get("run.json")
        try:
            rec = json.loads(run.read_bytes()) if run is not None else {}
            res["run_json"] = rec.get("verdict") == "PASS"
        except (OSError, ValueError, AttributeError):
            rec, res["run_json"] = {}, False
        if "reference" not in member:
            # DEF 139 (the director, 2026-12-11: the smoke REFUSES if any member opens a file not in the manifest):
            # the wrapper pinned EXACTLY the reads the table derived, each an inputs-139 entry; a file weight_keys
            # picked beyond them, or a pin that differs, fails the member (and so the smoke)
            res["reads"] = isinstance(rec, dict) and rec.get("reads") == member["reads"]
    res["pass"] = all(res.values())
    return res


def launch(cmd, log, srun, python, name):
    if GRES_NONE not in srun:
        raise Refused(f"{name}: the step launcher {srun} lacks {GRES_NONE}: the step would take all the job's GPUs")
    return rp.launch(cmd, log, srun, python, name)


def run_members(g: dict, a, root: Path, members: list[dict], table_path, record: dict) -> bool:
    logs = root / "logs"
    logs.mkdir()
    ok = True
    for w0 in range(0, len(members), rp.LANES):
        running = []
        for m in members[w0:w0 + rp.LANES]:
            out = root / m["name"]
            cmd = step_cmd(m, g["wrapper"], a.producer, table_path, out, root)
            started = time.monotonic()          # BEFORE the launch: the recorded time is an upper bound (read 5)
            proc, argv, files = launch(cmd, logs / m["name"], a.srun, a.python, m["name"])
            record["attempts"][m["name"]] = {"member": m["name"], "wave": w0 // rp.LANES + 1, "argv": argv,
                                             "argv_sha256": hashlib.sha256(json.dumps(argv).encode()).hexdigest(),
                                             "start_utc": now()}
            running.append((m, out, proc, files, started))
        ended = {}                    # each step's own end, polled (read 2, #6): no lane's checks delay another's time
        while len(ended) < len(running):
            for i, (m, out, proc, files, started) in enumerate(running):
                if i not in ended and proc.poll() is not None:
                    ended[i] = (time.monotonic(), now())
            if len(ended) < len(running):
                time.sleep(POLL_S)
        for i, (m, out, proc, files, started) in enumerate(running):
            code = proc.wait()
            for fh in files:
                fh.close()
            row = record["attempts"][m["name"]]
            # the evidence is checked FIRST; the frozen reader opens run.json only if it is a plain file or absent
            # (read 3, #3: never through a link)
            checks = member_checks(m, out)
            plain_run = regular(out, "run.json") is not None or not os.path.lexists(out / "run.json")
            row.update(rc=code, seconds=round(ended[i][0] - started, 3), end_utc=ended[i][1],
                       **(rp.read_record(out, attempt(m), logs / m["name"], code) if plain_run
                          else {"verdict": "STOP", "reason": "run.json is not a plain file (not read)"}))
            row["checks"] = checks
            if row.get("verdict") == "PASS" and not row["checks"]["pass"]:
                row["verdict"] = "STOP"
            ok &= code == 0 and row.get("verdict") == "PASS"
        print(f"wave {w0 // rp.LANES + 1}: " + " ".join(f"{m['name']}=rc{record['attempts'][m['name']]['rc']}"
                                                    for m, *_ in running), flush=True)
    return ok


def make_one_table(g: dict, a, root: Path, t: dict, log: str) -> dict:
    """One kinematics-table step under ``root`` by ``t["cmd"]``, its record."""
    path = root / t["path"]
    cmd = rp.fill(t["cmd"], {"W": g["wrapper"], "PROD": a.producer, "TABLE": path, "ROOT": root,
                             "ARGV": root / "argv"})
    started = time.monotonic()
    proc, argv, files = launch(cmd, root / "logs-table" / log, a.srun, a.python, "make-table")   # the step name
    rc = proc.wait()
    for fh in files:
        fh.close()
    return {"path": str(path), "argv": argv, "rc": rc, "seconds": round(time.monotonic() - started, 3),
            "sha256": rp.sha256_file(path) if rc == 0 and path.is_file() else None}


def table_step(g: dict, a, root: Path, record: dict, members: list[dict] | None = None):
    """The kinematics table(s) under ``root``: the shared one (its Path, record ``table_step``), or for a per-dump
    class the tables of ``members`` (all members and anchors if None), one after another ({member: Path} for every
    member and anchor a made step lists, record ``table_steps`` keyed by step). None if any step failed: no member
    then starts."""
    (root / "logs-table").mkdir()
    cls = g["table"]["class"]                    # check_table: the table's class is --class
    if not CLASSES[cls].get("per_member_tables"):
        record["table_step"] = make_one_table(g, a, root, g["table"]["table"], "make-table")
        return root / g["table"]["table"]["path"] if record["table_step"]["sha256"] else None
    want = None if members is None else {m["name"] for m in members}
    record["table_steps"] = {}
    made = {}
    for t in table_specs(g["table"], cls):
        if want is None or want & set(spec_members(t)):
            record["table_steps"][t["member"]] = make_one_table(g, a, root, t, f"make-table-{t['member']}")
            if not record["table_steps"][t["member"]]["sha256"]:
                return None
            made.update({n: Path(record["table_steps"][t["member"]]["path"]) for n in spec_members(t)})
    return made


def witness_gate(main_rec: dict, record: dict, task) -> None:
    if not main_rec.get("node") or not record.get("node") or main_rec["node"] == record["node"]:
        raise Refused(f"the witness would run on {record.get('node')!r}, main element {task}'s node "
                      f"{main_rec.get('node')!r} (both must be known and differ)")


def first_table(a, g: dict, record: dict) -> Path:
    """main and repeat: a PASSING preflight and first in this PW on the same table and plan; the first pass's table,
    re-hashed against its record."""
    raw = (a.pw / "preflight" / "preflight.json").read_bytes()
    pre = json.loads(raw)
    mine = g["plan"]["gates"]["debug_run"]
    theirs = obj(obj(pre.get("gates")).get("debug_run"))
    if not (pre.get("pass") == "preflight" and pre.get("pass_all") is True and pre.get("table") == g["table_ref"]
            and pre.get("plan") == g["plan_ref"] and theirs.get("pass") is True
            and (theirs.get("path"), theirs.get("sha256")) == (mine.get("path"), mine.get("sha256"))
            and isinstance(theirs.get("job"), dict) and theirs["job"].get("pass") is True):
        raise Refused("the preflight's record is not a PASS on this table, plan and debug receipt with its sacct job")
    # the preflight's BYTES (read 1 of universes139, #3): main and repeat must see the record first saw, census included
    record["preflight"] = {"pass": True, "job": theirs["job"]["job"], "sha256": hashlib.sha256(raw).hexdigest()}
    if a.which == "first":
        return Path()
    first = json.loads((a.pw / "first" / "arrays-run.json").read_text())
    if not (first.get("pass_all") is True and first.get("table") == g["table_ref"] and first.get("plan") == g["plan_ref"]
            and first.get("preflight") == record["preflight"]):
        raise Refused("the first step's record is not a PASS on this table, plan and preflight")
    cls = g["table"]["class"]                    # check_table: the table's class is --class
    if CLASSES[cls].get("per_member_tables"):
        # every member's table, each re-hashed against the first step's record of it (and only those)
        steps = obj(first.get("table_steps"))
        specs = table_specs(g["table"], cls)
        if set(steps) != {t["member"] for t in specs}:
            raise Refused("the first step did not record exactly one table step per member")
        out, rec = {}, {}
        for t in specs:
            digest = obj(steps[t["member"]]).get("sha256")
            path = a.pw / "first" / t["path"]
            if obj(steps[t["member"]]).get("rc") != 0 or not HEX64.fullmatch(str(digest)) \
                    or rp.sha256_file(path) != digest:
                raise Refused(f"{path} is not the table the first step recorded for {t['member']}")
            rec[t["member"]] = {"path": str(path), "sha256": digest}
            out.update({n: path for n in spec_members(t)})
        record["kinematics_table"] = rec
        return out
    ts = first.get("table_step") or {}
    if not HEX64.fullmatch(str(ts.get("sha256"))):
        raise Refused("the first step's record is not a PASS on this table, plan and preflight")
    path = a.pw / "first" / g["table"]["table"]["path"]
    if rp.sha256_file(path) != ts["sha256"]:
        raise Refused(f"{path} is not the table the first step recorded")
    record["kinematics_table"] = {"path": str(path), "sha256": ts["sha256"]}
    return path


# ---------------------------------------------------------------------------------------------- gates, record

def gates(a) -> dict:
    wrapper = a.wrapper.resolve()
    # the code is THIS PW's own deploy, never another PW's (read 3, #7): the login clones M into <PW>/deploy/wrapper
    # and the producer into <PW>/deploy/producer-<commit>; both compared RESOLVED, so a link elsewhere is refused
    deploy = a.pw.resolve() / "deploy"
    if wrapper != deploy / "wrapper":
        raise Refused(f"--wrapper {a.wrapper} is not this PW's own {deploy}/wrapper")
    producer = a.producer.resolve()
    if producer.parent != deploy or not producer.name.startswith("producer-"):
        raise Refused(f"--producer {a.producer} is not this PW's own {deploy}/producer-<commit>")
    # each named file is checked by PATH before a byte of it is read (read 2, r1 6a): the login's copy in this PW,
    # and the deploy's committed plan; no symlink at or below either base
    tn = table_name(a.cls)
    if (regular(a.pw, f"tables/{tn}") is None
            or Path(str(a.table).rpartition(":")[0]).resolve() != a.pw / "tables" / tn):
        raise Refused(f"the table {a.table} is not this PW's plain tables/{tn} (the login's copy)")
    if a.plan is not None and (regular(wrapper, f"{PKG}/plan.json") is None
                               or Path(str(a.plan).rpartition(":")[0]).resolve() != wrapper / PKG / "plan.json"):
        raise Refused(f"the plan {a.plan} is not the deploy's plain committed {PKG}/plan.json")
    table, table_ref = load_named(a.table, TABLE_SCHEMA)
    if producer.name != f"producer-{table.get('producer_commit')}":
        raise Refused(f"--producer {a.producer} is not this PW's producer-{table.get('producer_commit')}")
    committed_table(wrapper, table_ref, a.cls)
    members = check_table(table, a.cls, wrapper)
    anchors = table_anchors(table, a.cls)
    check_inputs([*members, *anchors], wrapper)
    check_producer([*members, *anchors], a.producer)
    check_truths(table.get("producer_commit"), a.producer)
    n_reads = check_reads(table, [*members, *anchors], wrapper, a.producer, a.cls)
    census = census_139(a, members, anchors, table.get("validations")) if census_class(a.cls) else None
    if census is not None:
        n_reads += len(census)
    plan_out, plan_ref, dplan = None, None, None
    if a.which == "debug":
        dplan = debug_plan(wrapper, a.cls, len(members))
    else:
        plan, plan_ref = load_named(a.plan, PLAN_SCHEMA)
        plan_out = check_plan(plan, a.cls, members, table_ref, table, wrapper, a.debug_receipt,
                              scratch=a.pw.parent, slurm=a.which == "preflight", plan_sha256=plan_ref["sha256"])
    return {"table": table, "table_ref": table_ref, "plan": plan_out, "plan_ref": plan_ref, "wrapper": wrapper,
            "members": members, "anchors": anchors, "census": census, "n_reads": n_reads, "debug_plan": dplan}


def base_record(g: dict, a) -> dict:
    return {"schema": RUN_SCHEMA, "pass": a.which, "class": a.cls, "task": a.task, "table": g["table_ref"],
            "plan": g["plan_ref"], "producer_commit": g["table"]["producer_commit"], "code": code_digests(g["wrapper"]),
            "deploy_commit": deploy_head(g["wrapper"]), "slurm_job": os.environ.get("SLURM_JOB_ID"),
            "array_job": os.environ.get("SLURM_ARRAY_JOB_ID"), "node": os.environ.get("SLURMD_NODENAME"),
            "hostname": socket.gethostname(), "python": sys.version.split()[0], "start_utc": now(), "attempts": {}}


def write_json_x(path: Path, doc: dict) -> None:
    with open(path, "x") as fh:
        fh.write(json.dumps(doc, indent=1, sort_keys=True) + "\n")


def parse(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pass", dest="which", choices=("preflight", "first", "main", "repeat", "debug"), required=True)
    ap.add_argument("--class", dest="cls", required=True, choices=sorted(CLASSES))
    ap.add_argument("--pw", type=Path, required=True)
    ap.add_argument("--wrapper", type=Path, required=True)
    ap.add_argument("--producer", type=Path, required=True)
    ap.add_argument("--table", required=True, help="PATH:SHA256")
    ap.add_argument("--plan", default=None, help="PATH:SHA256 (every pass but debug)")
    ap.add_argument("--debug-receipt", default=None, help="ABSOLUTE-PATH:SHA256 (every pass but debug)")
    ap.add_argument("--task", type=int, default=None)
    ap.add_argument("--srun-json", default=json.dumps(SRUN))
    ap.add_argument("--python", default=sys.executable)
    a = ap.parse_args(argv)
    a.srun = json.loads(a.srun_json)
    if not isinstance(a.srun, list) or not all(isinstance(t, str) for t in a.srun):
        ap.error("--srun-json must be a JSON list of strings")
    if GRES_NONE not in a.srun:
        ap.error(f"--srun-json {a.srun} lacks {GRES_NONE}: each step would take all the job's GPUs")
    if a.which in ("main", "repeat") and a.task is None:
        env = os.environ.get("SLURM_ARRAY_TASK_ID", "")          # the ONE place the array index is read
        if not env.isdigit():
            ap.error("--task or SLURM_ARRAY_TASK_ID is needed on the main and repeat passes")
        a.task = int(env)
    if a.which in ("preflight", "first", "debug") and a.task is not None:
        ap.error("--task is given only on the main and repeat passes")
    if (a.plan is None) != (a.which == "debug"):
        ap.error("--plan is given on every pass but debug, and never on debug")
    if (a.debug_receipt is None) != (a.which == "debug"):
        ap.error("--debug-receipt is given on every pass but debug, and never on debug")
    a.producer, a.pw = a.producer.resolve(), a.pw.resolve()
    return a


def main(argv=None) -> int:
    a = parse(argv)
    try:
        if not a.pw.is_dir():
            raise Refused(f"{a.pw} is not a directory")
        mode_guard(a)
        root = {"preflight": a.pw / "preflight", "first": a.pw / "first", "debug": a.pw / "debug",
                "main": a.pw / "main" / f"task-{a.task}", "repeat": a.pw / "repeat" / f"task-{a.task}"}[a.which]
        if root.exists():
            raise Refused(f"{root} exists")
        g = gates(a)
        root.parent.mkdir(exist_ok=True)
        root.mkdir()
        record = base_record(g, a)
        if a.which == "debug":
            record["schema"] = DEBUG_RECEIPT
            record["committed_plan"] = g["debug_plan"]
            by_name = {m["name"]: m for m in g["members"]}
            mine = [by_name[n] for n in DEBUG_MEMBERS[a.cls]]
            record["members"] = [m["name"] for m in mine]
            if g.get("census") is not None:
                record["input_census"] = g["census"]
            place_argvs(g, a.cls, root, record["members"], table=True)
            table_path = table_step(g, a, root, record, mine)
            record["pass_all"] = bool(table_path) and run_members(g, a, root, mine, table_path, record)
            record["end_utc"] = now()
            write_json_x(root / "debug-run.json", record)
            print(f"arrays-a debug: {'PASS' if record['pass_all'] else 'FAIL'}", flush=True)
            return 0 if record["pass_all"] else 3
        p = g["plan"]
        print(f"gates: class {a.cls}, {p['n_members']} members, {p['n_tasks']} tasks of {p['members_per_task']}, "
              f"{g['n_reads']} reads checked, held {p['held_node_h']} node-h", flush=True)
        if a.which == "preflight":
            record.update(plan_summary={k: v for k, v in p.items() if k != "gates"}, gates=p["gates"], pass_all=True)
            if g.get("census") is not None:
                record["input_census"] = g["census"]
            write_json_x(root / "preflight.json", record)
            print(json.dumps({"preflight": "PASS", "n_tasks": p["n_tasks"], "held_node_h": p["held_node_h"],
                              "time_limit": p["time_limit"], "repeat_time_limit": p["repeat_time_limit"],
                              "first_time_limit": p["first_time_limit"], "array_max_concurrent": p["array_max_concurrent"],
                              "scratch_need_kib": p["scratch_need_kib"]}), flush=True)
            return 0
        table_path = first_table(a, g, record)
        if a.which == "first":
            place_argvs(g, a.cls, root, [], table=True)
            made = table_step(g, a, root, record)
            ok = made is not None
            if ok and g.get("anchors"):
                # D1's C-ANCHOR gate: the U-A universes as DEF 139 reproductions, C-BIND against their U-A products,
                # on the table just made; a failed anchor fails this pass, so no main element starts (afterok)
                record["anchors"] = [m["name"] for m in g["anchors"]]
                ok = run_members(g, a, root, g["anchors"], made, record)
            record["pass_all"] = ok
            record["end_utc"] = now()
            write_json_x(root / "arrays-run.json", record)
            print(f"first: {'PASS' if ok else 'FAIL'}", flush=True)
            return 0 if ok else 3
        mine = task_members(g["members"], p["members_per_task"], a.task)
        if a.which == "main":
            record["members"] = [m["name"] for m in mine]
            place_argvs(g, a.cls, root, record["members"])
            ok = run_members(g, a, root, mine, table_path, record)
        else:
            main_root = a.pw / "main" / f"task-{a.task}"
            main_rec = json.loads((main_root / "arrays-run.json").read_text())
            if not (main_rec.get("pass") == "main" and main_rec.get("table") == g["table_ref"]
                    and main_rec.get("plan") == g["plan_ref"] and main_rec.get("task") == a.task
                    and main_rec.get("preflight") == record["preflight"]
                    and main_rec.get("kinematics_table") == record["kinematics_table"]):
                raise Refused("the main element's record is not this table, plan, task, preflight and kinematics table")
            witness_gate(main_rec, record, a.task)
            witness = [mine[0]]
            record["members"] = [witness[0]["name"]]
            place_argvs(g, a.cls, root, record["members"])
            ok = run_members(g, a, root, witness, table_path, record)
            sys.path.insert(0, str(g["wrapper"] / "nd-unfolding/ensemble"))
            import ensemble_common as common
            result, rep_ok = rp.c_repeat([attempt(witness[0])], main_rec, record, main_root, root, common)
            record["c_repeat"] = {"pass": rep_ok, "attempts": result}
            ok &= rep_ok
            print(f"C-REPEAT {'PASS' if rep_ok else 'FAIL'}", flush=True)
        record["pass_all"] = ok
        record["end_utc"] = now()
        write_json_x(root / "arrays-run.json", record)
        print(f"arrays-a {a.which} task {a.task}: {'PASS' if ok else 'FAIL'}", flush=True)
        return 0 if ok else 3
    except (Refused, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
