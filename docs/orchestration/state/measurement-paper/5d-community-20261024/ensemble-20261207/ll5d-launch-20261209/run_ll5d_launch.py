#!/usr/bin/env python3
"""The ll5d_b launch package's job driver (ENSEMBLE (B), the LL5D class): one set of the class table, run as Slurm
arrays of members under the bound plan, with every gate checked in code.

    python3 -I -B run_ll5d_launch.py --pass preflight --set S --pw PW --wrapper W --producer PROD --refs REFS \\
        --table T.json:SHA --plan P.json:SHA
    ... --pass first                    (the job before the array: A3 §5's first fenced step, read-only)
    ... --pass main   [--task K]        (array element K; K defaults to SLURM_ARRAY_TASK_ID)
    ... --pass repeat [--task K]        (C-REPEAT witness of main element K, on ANOTHER node)
    ... --pass debug  (no --plan)       (the real-entrypoint dry run, in a DEBUG PW only; see THE DEBUG PASS)
Every pass but debug also takes ``--debug-receipt PATH:SHA``: the debug pass's receipt at the same merge commit.

THE SETS. ``rerun`` = the 1,662 reruns (C-RERUN against the tape references); ``new`` = A2's 3,900 new stat ids.

GATES (every pass, before anything runs; each a refusal, rc 2):
* the table and the plan are named with their sha256; every source the table names is re-hashed in W;
* the pins pair: the OLD pins sha256 is extracted from A3 §6 (``make_launch_tables.pins_old_from_a3``) in W and
  must equal the old pins file's sha256 and the table's; the NEW is the sha256 of the committed new pins. The pair
  is passed to ``rerun-check`` from these computed values, never from a literal;
* the plan's set has every field bound (no null), and its gates are bound and hold:
  - ``ll5d_pilot_part`` (ALL sets; the director, 2026-12-09: the LL5D array needs the LL5D pilot part PASSED): its
    main record (``ensemble-pilot-run/1``, pass ``main``, ``pass_all`` true) holds the named attempts, which are
    ENSEMBLE §6's members 8 and 9 exactly, each rc 0 and PASS; its C-REPEAT record (``ensemble-pilot-c-repeat/1``)
    passes, and passes for each named attempt;
  - ``a3_binding`` (ALL sets): the binding record names A3's sha256, the new pins' sha256 and the new manifest's;
  - ``a2_binding`` (set ``new``): the binding record names A2's sha256;
  - ``validation_pass`` (sets ``rerun`` and ``new``; RS5, the director 2026-12-12): ``verify_ll5d_class.py``'s
    verdict for set ``validation`` is PASS on this table, producer and code, with one main and one repeat record per
    member; at submit, the purge gate re-hashes the five adopted products and the records on scratch;
  - ``rerun_class_pass`` (set ``new``; C-SAMECODE): ``verify_ll5d_class.py``'s verdict for set ``rerun`` is PASS, on
    this table, this producer, and the same wrapper, capture, ensemble_common and driver sha256s as this deploy;
* the producer clone: every ``nd-unfolding/*.py`` has the table's sha256 (the whole import chain, A3 §5), and
  ``f1-prep-SHA256SUMS`` has the committed sha256 that equals the staged prep's;
* every read (the staged inputs, ``cv.npz``, both staged roots, the clip-prep files) is tested against the 36
  protected paths of the pinned fence before it is touched; every cmd token and read is refused if it names the
  staged root's ``.tape`` (the pilot's blinding rule, ``run_pilot.check_blinding``);
* each receipted read has the receipt's size and mtime_ns (lstat), ``cv.npz`` its pin's;
* A3 §6's relocation verdict: the table's verifier (``a3_relocation_check.py``, tier3's, committed and re-hashed) runs
  ``verify-verdict`` on the table's verdict file, its sha256 and the pins pair. ``rerun-check`` receives
  ``--relocation-verdict PASS`` only if that exits 0 and prints exactly one line, ``PASS``; anything else is a STOP
  (the director, 2026-12-09). The driver never computes the verdict itself.
``main`` also requires the ``first`` pass's record to be PASS on the same table and plan; ``repeat`` requires the
main element's record.

THE FIRST PASS (A3 §5): every pinned file of the new pins exists, regular, with its size and mtime_ns; ``cv.npz``
and the six GEANT ``tdw`` files are hashed through O_NOATIME against the pin and the new manifest; one call of the
producer's ``ll5d.load_world`` on the staged argv (it writes nothing); no access time moved.

A MEMBER is one srun step (``SRUN``: ``run_pilot.SRUN``'s 4 lanes x 32 CPUs plus ``--gres=none``; waves of
``run_pilot.LANES``; ``launch()`` refuses a step launcher without ``--gres=none``: a step with no GRES option takes all
four of the job's GPUs, so srun runs a wave's steps one at a time, as in pilot-c's smoke 62927881 and §8's run 2,
62951480; no member uses a GPU, ``gpu-free-ll5d.txt``) of
``ll5d_step.py`` (cv.npz re-hashed, then exec of the member's route: ``fixval/ens_ll5d_cbind.py run --definition 135
--producer-repo PROD --class C --code-reference <its reference> -- unfold <WORLD>``, ``fixval/ens_ll5d_fix.py run
--fix-validation ...`` or, set new, ``... --reference-free ...``; the writer argv ``unfold <WORLD> --truth --role --items --out
--threads 32 [--clip-prep ...]``), into a new empty ``--out``. Truth, role and item are parsed from the product name.
Its verdict is PASS only if ALL hold:
* the wrapper's own rule (``run_pilot.read_record``, ``ens-stdout``): rc 0, last stdout line PASS, one run record;
* the out directory holds exactly the member's product as ``*.npz``;
* the run record's side file entry for the product carries passing controls C-IDX, C-UNION (a), C-UNION (b) and
  C-LINK for the result, and for the truth where the product holds ``xtrue_flat`` (ENSEMBLE §5, §6: every member;
  C-UNION (b) on every side file). A missing control is a STOP;
* sets ``rerun`` and ``validation``: route cbind's ``cbind-check`` or the fix routes' ``fixval-check`` (tier3; the
  member's one release row, A3 §6's pins pair) exits 0
  with pass and exactly one product checked, and the product's zip member set equals its reference's;
* set ``new``: the product's ``pins_sha256`` is the new pins' sha256 (A3 §6).
A failed member is reported, never repaired or retried.

REPEAT: element K re-runs the FIRST member of main element K (one witness per array task; there is one writer) on
another node, and passes ``run_pilot.c_repeat``. A witness on main element K's node is refused before it runs.

THE DEBUG PASS (Joseph's rule via the director, 2026-12-09: before a production submit, the job's ACTUAL entrypoint
with its real argv on real inputs, rc 0 in a receipt; the director approved the "first-unfold stop", moved to the
FIRST ESTIMATOR STEP on ens-build's trace: every path fits a refinement before its unfold). Only in a DEBUG
PW: a directory named ``ensemble-debug-*`` holding ``ENS-DEBUG-PW.json`` (``ensemble-debug-pw/1``). With the same
gates as every pass except the plan (the receipt is bound in the plan, so the plan cannot bind the receipt), it runs
the FIRST member of each role of the set, in table order, through the same ``step_cmd`` as ``main`` (``ll5d_step.py``
then ``ens_ll5d_b.py run``), with ``ENS_DRY_RUN=1``: everything up to the writer's first estimator step (the negative-weight
refinement or the unfold, whichever comes first) runs for real, and the wrapper stops there. A member passes only if
rc is 0, its stdout has exactly one line starting ``DRY-RUN``, equal to ``DRY-RUN PASS reached-estimator writer=ll5d_b
role=<its role> product=<its product> step=<S>`` with S one of ``DRY_STEPS``, and its out directory holds no file. The receipt
(``debug/debug-run.json``, ``ensemble-ll5d-debug/1``) records the table, producer commit and code digests, and each
member's argv, its sha256, rc and line.
PRODUCTION NEVER SEES IT: every other pass refuses ``ENS_DRY_RUN`` in its environment (any value) and refuses a
debug PW. ``check_plan`` requires ``--debug-receipt PATH:SHA``: the file at PATH must be ``debug/debug-run.json`` of
a debug PW (after symlinks), re-hash to SHA, and be a PASS of this set on THIS table, producer commit, code digests
and deploy merge commit (the wrapper checkout's clean HEAD; the declaration's "SAME merge commit as the submit"),
covering every role of the set. The receipt is an argument, not a plan field: the plan is fixed at the merge commit
M, and the smoke runs at M, so its receipt cannot be in M. The submit GO names the sha only after the smoke's OUT is
committed on main (the director, 2026-12-09).

Writes only under PW: ``preflight.json``, ``first/``, ``main/task-<K>/``, ``repeat/task-<K>/``, ``debug/``, each
refusing an existing directory. Exit 0 only if everything passed.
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
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent / "pilot-20261208"
for _p in (HERE, PILOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import make_launch_tables as mlt  # noqa: E402
import run_pilot as rp  # noqa: E402

PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209"
#: KNOWN_ISSUES 113 (the director, 2026-12-12): every member the fix reaches runs in tier3's fix-validation mode
FIX_WRAPPER = "nd-unfolding/ensemble/fixval/ens_ll5d_fix.py"
#: C-BIND across the KNOWN_ISSUES 113 code delta (the director's option A, 2026-12-12): every cbind member runs in
#: tier3's CBindMode at M' and is certified by its cbind-check (ens_ll5d_b.py rerun-check cannot pass the delta)
CBIND_WRAPPER = "nd-unfolding/ensemble/fixval/ens_ll5d_cbind.py"
#: ruling (B) (the director, 2026-12-12): CBIND_WRAPPER is NOT a CODE_FILES digest (tier3's control fix changes it
#: between RS5 and the rerun). Every cbind member's attempt row records its sha256 instead, and that digest must be a
#: row of the plan's ``cbind_allow``: {sha256, pr, merge_commit, read: a committed {path, sha256}}.
CBIND_ALLOW = "cbind_allow"
SETS = ("rerun", "new", "validation")
DEFINITION = "135"                       # ENSEMBLE §0.1: the validation and every C-RERUN run on 135
WRITER = "ll5d_b"
XTRUE_ROLES = ("central", "seed", "block", "toy", "clipmean")       # ens_ll5d_b.XTRUE_ROLES
RESULT_CONTROLS = ("result_idx", "result_union_a", "result_union_b", "link")
TRUTH_CONTROLS = ("truth_idx", "truth_union_a", "truth_union_b")
DRY_ENV = "ENS_DRY_RUN"
DEBUG_PW = re.compile(r"ensemble-debug-[A-Za-z0-9_.+-]+")
DEBUG_MARKER = "ENS-DEBUG-PW.json"
DEBUG_RECEIPT = "ensemble-ll5d-debug/1"
DRY_STEPS = ("measured_side", "refine", "unfold", "omnifold_loop")   # ens-build's hook points, the first one reached
SET_FIELDS = ("members_per_task", "time_limit", "repeat_time_limit", "array_max_concurrent", "reservation_node_h",
              "first_time_limit",
              "scratch_need_kib", "scratch_need_inodes", "check_concurrency", "run_tag", "basis")
CODE_FILES = ("nd-unfolding/ensemble/ens_ll5d_b.py", "nd-unfolding/ensemble/ens_capture.py",
              "nd-unfolding/ensemble/ensemble_common.py", "nd-unfolding/ensemble/ensemble_data.py",
              "nd-unfolding/ensemble/fixval/ens_ll5d_fix.py", "nd-unfolding/ensemble/fixval/fixval_core.py",
              "nd-unfolding/ensemble/fixval/ens_identity.py",
              f"{PKG}/run_ll5d_launch.py", f"{PKG}/ll5d_step.py", f"{PKG}/make_launch_tables.py",
              "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/run_pilot.py")
PILOT_MEMBERS = {8, 9}                   # ENSEMBLE §6: ll5d_b's toy and central-at-T pilot members
HEX64 = re.compile(r"[0-9a-f]{64}")
TL = re.compile(r"(\d{1,2}):([0-5]\d):([0-5]\d)")
Refused = rp.Refused
GRES_NONE = "--gres=none"
CENSUS = "dir-census.json"               # set new's directory census, the array's first step (ens_capture.dir_census)
DONE_MARKER = re.compile(r"RUN-[A-Za-z0-9_.+-]+\.done")
#: the pilot's production packing (run_pilot.SRUN, which is FROZEN and lacks it) plus --gres=none (the director, 2026-12-10)
SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G", GRES_NONE]


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def load_named(spec: str, schema: str) -> tuple[dict, dict]:
    path, sep, digest = spec.rpartition(":")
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


def deploy_head(wrapper: Path) -> str:
    """The deploy's merge commit: the wrapper checkout's HEAD, which must be clean (declaration rev 4.6 §6: the smoke
    runs at the SAME merge commit as the submit)."""
    head = subprocess.run(["git", "-C", str(wrapper), "rev-parse", "HEAD"], stdin=subprocess.DEVNULL,
                          capture_output=True, text=True)
    dirty = subprocess.run(["git", "-C", str(wrapper), "status", "--porcelain", "--untracked-files=no"],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True)
    sha = head.stdout.strip()
    if head.returncode or dirty.returncode or not re.fullmatch(r"[0-9a-f]{40}", sha) or dirty.stdout.strip():
        raise Refused(f"the deploy {wrapper} has no clean 40-hex HEAD (rc {head.returncode}/{dirty.returncode})")
    return sha


def code_digests(wrapper: Path) -> dict:
    return {rel: rp.sha256_file(wrapper / rel) for rel in CODE_FILES}


def cbind_allow(plan: dict, wrapper: Path) -> set[str]:
    """The plan's allowed ens_ll5d_cbind.py digests: each row names its sha256, its PR, the PR's merge commit and its
    read (a committed {path, sha256}); an empty, malformed or duplicated list refuses."""
    rows = plan.get(CBIND_ALLOW)
    if not (isinstance(rows, list) and rows):
        raise Refused(f"UNBOUND: plan {CBIND_ALLOW} (the allowed {CBIND_WRAPPER} digests) is empty")
    out = set()
    for r in rows:
        if not (isinstance(r, dict) and HEX64.fullmatch(str(r.get("sha256")))
                and isinstance(r.get("pr"), int) and not isinstance(r.get("pr"), bool) and r["pr"] > 0
                and re.fullmatch(r"[0-9a-f]{40}", str(r.get("merge_commit")))):
            raise Refused(f"plan {CBIND_ALLOW}: a row is not {{sha256, pr, merge_commit, read}}: {r!r:.200}")
        committed(wrapper, r.get("read"), f"plan {CBIND_ALLOW} {r['sha256'][:12]} read")
        out.add(r["sha256"])
    if len(out) != len(rows):
        raise Refused(f"plan {CBIND_ALLOW} names a digest twice")
    return out


def cbind_gate(plan: dict, wrapper: Path, members: list[dict]) -> str | None:
    """The deploy's ens_ll5d_cbind.py digest, which must be one of the plan's ``cbind_allow`` when the set has a cbind
    member (ruling (B)); None for a set with no cbind member."""
    if not any(m["route"] == "cbind" for m in members):
        return None
    digest = rp.sha256_file(wrapper / CBIND_WRAPPER)
    if digest not in cbind_allow(plan, wrapper):
        raise Refused(f"{CBIND_WRAPPER} at the deploy is {digest}, not a row of the plan's {CBIND_ALLOW}")
    return digest


def cbind_digest(g: dict, m: dict) -> str | None:
    """The deploy's ens_ll5d_cbind.py sha256 now, for a cbind member (None otherwise)."""
    return rp.sha256_file(g["wrapper"] / CBIND_WRAPPER) if m["route"] == "cbind" else None


def cbind_same(g: dict, *digests) -> bool:
    """Every sampled digest is the one the gate allowed (ll5d-repin-r3 BLOCKER: the module is sampled before the
    member's launch, after it ends and around its check, so a change at any handoff fails the member)."""
    return bool(g.get("cbind_sha256")) and all(d == g["cbind_sha256"] for d in digests)


def deploy_unchanged(g: dict, record: dict) -> bool:
    """The deploy is still clean at the pass's deploy commit after its members ran (a tracked file changed during
    the pass, e.g. the cbind module, fails it). Recorded as ``deploy_commit_after``."""
    try:
        record["deploy_commit_after"] = deploy_head(g["wrapper"])
    except Refused as exc:
        record["deploy_commit_after"] = f"REFUSED: {exc}"
    return record["deploy_commit_after"] == record.get("deploy_commit")


def tl_hours(s) -> float:
    m = TL.fullmatch(str(s))
    if not m:
        raise Refused(f"time limit {s!r} is not HH:MM:SS")
    return int(m.group(1)) + int(m.group(2)) / 60 + int(m.group(3)) / 3600


# ---------------------------------------------------------------------------------------------------- the plan

PLAN_GATES = {"ll5d_pilot_part", "a3_binding", "a2_binding", "rerun_class_pass", "validation_pass"}


def check_plan(plan: dict, which: str, table: dict, table_ref: dict, wrapper: Path, debug_receipt, *,
               scratch: Path | None = None, slurm: bool = False) -> dict:
    if set(plan.get("gates") or {}) != PLAN_GATES:
        raise Refused(f"the plan's gates are {sorted(plan.get('gates') or {})}, not {sorted(PLAN_GATES)} (the debug "
                      "receipt is --debug-receipt, never a plan field)")
    s = plan["sets"][which]
    missing = [k for k in SET_FIELDS if s.get(k) is None]
    if missing:
        raise Refused(f"UNBOUND: plan set {which!r} has null {missing}")
    if not (isinstance(s["members_per_task"], int) and s["members_per_task"] >= 1
            and isinstance(s["array_max_concurrent"], int) and s["array_max_concurrent"] >= 1
            and isinstance(s["reservation_node_h"], (int, float)) and s["reservation_node_h"] > 0
            and isinstance(s["scratch_need_kib"], int) and s["scratch_need_kib"] > 0
            and isinstance(s["scratch_need_inodes"], int) and not isinstance(s["scratch_need_inodes"], bool)
            and s["scratch_need_inodes"] > 0
            and isinstance(s["check_concurrency"], int) and not isinstance(s["check_concurrency"], bool)
            and 1 <= s["check_concurrency"] <= rp.LANES
            and re.fullmatch(r"[a-z0-9]{1,16}", str(s["run_tag"]))):
        raise Refused(f"plan set {which!r}: a field has the wrong type or form")
    committed(wrapper, s["basis"], f"plan set {which!r} basis")
    members = set_members(table, which)
    n_tasks = math.ceil(len(members) / s["members_per_task"])
    # the repeat array runs ONE witness per task, so it is charged at its own limit (the director, 2026-12-12: a floor
    # that charges every repeat at the main limit only refuses)
    need = n_tasks * (tl_hours(s["time_limit"]) + tl_hours(s["repeat_time_limit"])) + tl_hours(s["first_time_limit"])
    if s["reservation_node_h"] + 1e-9 < need:
        raise Refused(f"plan set {which!r}: reservation {s['reservation_node_h']} node-h is under the arrays' "
                      f"{need:.2f} ({n_tasks} tasks x ({s['time_limit']} main + {s['repeat_time_limit']} repeat) "
                      "+ the first step)")
    g = plan["gates"]
    out = {"ll5d_pilot_part": pilot_part_gate(g.get("ll5d_pilot_part") or {}, wrapper),
           "a3_binding": binding_gate(g.get("a3_binding"), wrapper, "a3_binding",
                                      [table["sources"]["a3"]["sha256"], table["pins_pair"]["new"],
                                       table["manifest_new_sha256"]])}
    out["debug_run"] = debug_gate(debug_receipt, wrapper, which, table, table_ref, scratch=scratch, slurm=slurm)
    if which != "validation":                   # production needs RS5 PASSED, and its 5 products kept (the director)
        out["validation_pass"] = validation_gate(g.get("validation_pass"), wrapper, table, table_ref,
                                                 scratch=scratch if slurm else None)
    if which == "new":
        out["a2_binding"] = binding_gate(g.get("a2_binding"), wrapper, "a2_binding", [table["sources"]["a2"]["sha256"]])
        out["rerun_class_pass"] = class_gate(g.get("rerun_class_pass"), wrapper, table, table_ref)
    return {"n_members": len(members), "n_tasks": n_tasks, "reserved_node_h": round(need, 3), **s, "gates": out}


def pilot_part_gate(g: dict, wrapper: Path) -> dict:
    if not (g.get("main_record") and g.get("c_repeat") and g.get("attempts")):
        raise Refused("UNBOUND: gate ll5d_pilot_part (the LL5D pilot part, members 8-9, must have PASSED)")
    main = json.loads(committed(wrapper, g["main_record"], "ll5d_pilot_part main record"))
    rep = json.loads(committed(wrapper, g["c_repeat"], "ll5d_pilot_part C-REPEAT record"))
    names = g["attempts"]
    if not (isinstance(names, list) and len(names) == len(PILOT_MEMBERS) and len(set(names)) == len(names)):
        raise Refused("ll5d_pilot_part: attempts must name the two LL5D pilot attempts")
    if not (main.get("schema") == "ensemble-pilot-run/1" and main.get("pass") == "main" and main.get("pass_all") is True):
        raise Refused("ll5d_pilot_part: the main record is not a passing main pass")
    rows = [main.get("attempts", {}).get(n) or {} for n in names]
    if {r.get("member") for r in rows} != PILOT_MEMBERS:
        raise Refused(f"ll5d_pilot_part: the named attempts are members {sorted(str(r.get('member')) for r in rows)}, "
                      f"not ENSEMBLE §6's {sorted(PILOT_MEMBERS)}")
    if not all(r.get("rc") == 0 and r.get("verdict") == "PASS" for r in rows):
        raise Refused("ll5d_pilot_part: a named attempt did not exit 0 with PASS")
    if not (rep.get("schema") == "ensemble-pilot-c-repeat/1" and rep.get("pass") is True
            and all((rep.get("attempts", {}).get(n) or {}).get("pass") is True for n in names)):
        raise Refused("ll5d_pilot_part: C-REPEAT did not pass for every named attempt")
    return {"pass": True, "attempts": names}


def binding_gate(ref, wrapper: Path, what: str, must_name: list[str]) -> dict:
    text = committed(wrapper, ref, what).decode()
    absent = [x for x in must_name if x not in text]
    if absent:
        raise Refused(f"{what}: the binding record does not name {absent} in full")
    return {"pass": True, "path": ref["path"]}


def class_gate(ref, wrapper: Path, table: dict, table_ref: dict) -> dict:
    v = json.loads(committed(wrapper, ref, "rerun_class_pass"))
    ok = (v.get("schema") == "ensemble-ll5d-class/1" and v.get("set") == "rerun" and v.get("verdict") == "PASS"
          and v.get("table_sha256") == table_ref["sha256"] and v.get("producer_commit") == table["producer_commit"]
          and v.get("code") == code_digests(wrapper))
    if not ok:
        raise Refused("rerun_class_pass: not a PASS of set rerun on this table, producer and code (C-SAMECODE)")
    return {"pass": True}


def validation_gate(ref, wrapper: Path, table: dict, table_ref: dict, *, scratch: Path | None = None) -> dict:
    """RS5 (the director, 2026-12-12): production runs only after set ``validation`` PASSED on this table, producer
    and code (C-SAMECODE), main AND repeat for each of its five members, each role's record named with its sha256.
    At submit (``scratch`` given: the login's preflight) the PURGE gate also holds: each of the five adopted
    products is still a regular file at its recorded path, inside an ``ensemble-ll5d-validation-<UTC>`` PW directly
    under scratch, with its recorded sha256, and so is each role record."""
    if not ref:
        raise Refused("UNBOUND: gate validation_pass (set validation, RS5, must have PASSED)")
    v = json.loads(committed(wrapper, ref, "validation_pass"))
    names = sorted(m["name"] for m in table["members"] if m["set"] == "validation")
    ok = (v.get("schema") == "ensemble-ll5d-class/1" and v.get("set") == "validation" and v.get("verdict") == "PASS"
          and v.get("table_sha256") == table_ref["sha256"] and v.get("producer_commit") == table["producer_commit"]
          and v.get("code") == code_digests(wrapper) and len(names) == len(mlt.VALIDATION_SET))
    if not ok:
        raise Refused("validation_pass: not a PASS of set validation on this table, producer and code (C-SAMECODE)")
    products, records = v.get("products") or {}, v.get("records") or []
    if sorted(products) != names:
        raise Refused(f"validation_pass: the adopted products are {sorted(products)}, not the set's {names}")
    roles = {(r.get("member"), r.get("role")) for r in records if isinstance(r, dict)}
    if roles != {(n, role) for n in names for role in ("main", "repeat")} or len(records) != 2 * len(names):
        raise Refused("validation_pass: the records are not one main and one repeat per member")
    files = [*products.values(), *records]
    if not all(isinstance(f, dict) and HEX64.fullmatch(str(f.get("sha256"))) and Path(str(f.get("path"))).is_absolute()
               for f in files):
        raise Refused("validation_pass: a product or record lacks an absolute path and a sha256")
    # ll5d-repin-r1 (MAJOR): every path is the canonical one in the ONE PW the verdict names (task K = the member's
    # place in the table, one member per task), so no file of another PW or another member can stand in
    pw = str(v.get("pw"))
    if not (Path(pw).is_absolute() and re.fullmatch(r"ensemble-ll5d-validation-\d{8}T\d{6}Z", Path(pw).name)):
        raise Refused(f"validation_pass: the verdict's PW {pw!r} is not an ensemble-ll5d-validation-<UTC> path")
    ordered = [m for m in table["members"] if m["set"] == "validation"]
    want_p = {m["name"]: f"{pw}/main/task-{k}/{m['name']}/{m['product']}" for k, m in enumerate(ordered)}
    want_r = {(m["name"], role): f"{pw}/{role}/task-{k}/launch-run.json" for k, m in enumerate(ordered)
              for role in ("main", "repeat")}
    if {n: p["path"] for n, p in products.items()} != want_p or \
            {(r["member"], r["role"]): r["path"] for r in records} != want_r:
        raise Refused("validation_pass: a product or record is not at its canonical path in the verdict's PW")
    # set new's C-SAMECODE (FixFreeMode): the stat-1 fix validation's done marker and its fixval-check record, each in
    # the main pass of that member's task, named with the sha256 the fetch's MANIFEST printed
    k, val_m = next(((k, m) for k, m in enumerate(ordered) if m["product"] == table["new_set"]["validation_product"]),
                   (None, None))
    fv = v.get("fix_validation") if isinstance(v.get("fix_validation"), dict) else {}
    done, fixval = fv.get("done"), fv.get("fixval")
    if val_m is None or fv.get("member") != val_m["name"] or not all(
            isinstance(f, dict) and HEX64.fullmatch(str(f.get("sha256"))) for f in (done, fixval)):
        raise Refused("validation_pass: no stat-1 fix validation (done marker + fixval-check record) for set new")
    base = f"{pw}/main/task-{k}"
    if not (str(done.get("path")).startswith(f"{base}/{val_m['name']}/")
            and DONE_MARKER.fullmatch(str(done["path"])[len(f"{base}/{val_m['name']}/"):])
            and fixval.get("path") == f"{base}/rerun/{val_m['name']}.json"):
        raise Refused("validation_pass: the stat-1 done marker or fixval-check record is not at its canonical path")
    fix_validation = {"done": {"path": done["path"], "sha256": done["sha256"]},
                      "fixval": {"path": fixval["path"], "sha256": fixval["sha256"]}}
    # KNOWN_ISSUES 121: set new's main and repeat passes read the PLAN's copy (g["plan"]["gates"]["validation_pass"]
    # ["fix_validation"]), not this return; a plan whose copy is not the verdict's would hand them other references
    if ref.get("fix_validation") != fix_validation:
        raise Refused("validation_pass: the plan's fix_validation is not the verdict's (set new's passes read the plan's copy)")
    files += [done, fixval]
    if scratch is not None:
        base = Path(scratch).resolve()
        for f in files:
            path = Path(f["path"])
            pw = next((q for q in path.parents if q.parent == base), None)
            if pw is None or not re.fullmatch(r"ensemble-ll5d-validation-\d{8}T\d{6}Z", pw.name) \
                    or path.resolve() != path:
                raise Refused(f"purge gate: {path} is not in a validation PW directly under {base}, symlink-free")
            try:
                regular = stat.S_ISREG(os.lstat(path).st_mode)
            except OSError:
                regular = False
            if not regular or rp.sha256_file(path) != f["sha256"]:
                raise Refused(f"purge gate: {path} is gone or not its recorded sha256 (an RS5 product was purged?)")
    return {"pass": True, "products": {k: p["sha256"] for k, p in sorted(products.items())},
            "fix_validation": fix_validation, "purge_checked": scratch is not None}


def debug_receipt_bytes(spec, which: str | None = None, scratch: Path | None = None) -> tuple[bytes, dict]:
    """``PATH:SHA`` of the debug pass's receipt: PATH is ``<debug PW>/debug/debug-run.json`` with NO symlink on the
    way (PATH is its own real path; read once, O_NOFOLLOW), a regular file in a directory ``is_debug_pw`` accepts, and
    its bytes re-hash to SHA (the director, 2026-12-09). Given ``which`` and ``scratch`` (every caller but the unit
    tests of the path rule), the PW is ``ensemble-debug-ll5d-<which>-<UTC>`` directly under ``scratch`` (#1916 read 1,
    Q3)."""
    if spec is None:
        raise Refused("UNBOUND: --debug-receipt (the real-entrypoint dry run must have PASSED; the submit GO names it)")
    path, sep, digest = str(spec).rpartition(":")
    if not sep or not HEX64.fullmatch(digest) or not Path(path).is_absolute():
        raise Refused(f"--debug-receipt {spec}: expected ABSOLUTE-PATH:SHA256")
    real = Path(path).resolve(strict=True)
    if not (real == Path(path) and real.name == "debug-run.json" and real.parent.name == "debug"
            and is_debug_pw(real.parent.parent)):
        raise Refused(f"--debug-receipt {path} ({real}) is not debug/debug-run.json of a debug PW, with no symlink")
    pw = real.parent.parent
    if which is not None and not (re.fullmatch(rf"ensemble-debug-ll5d-{which}-\d{{8}}T\d{{6}}Z", pw.name)
                                  and scratch is not None and pw.parent == Path(scratch).resolve()):
        raise Refused(f"--debug-receipt {path}: its PW is not ensemble-debug-ll5d-{which}-<UTC> under {scratch}")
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


SACCT_FIELDS = ("JobID", "JobName", "Account", "QOS", "TimelimitRaw", "State", "ExitCode", "NodeList", "SubmitLine")
DEBUG_QOS = ("debug", "gpu_debug")       # -q debug, as Perlmutter's accounting names it (committed sacct rows)


def sacct_job(jid: str) -> list[list[str]]:
    """``sacct -X -n -P -j <jid>`` rows (the allocation only), split on ``|``; a failed sacct refuses."""
    r = subprocess.run(["sacct", "-X", "-n", "-P", "-j", jid, "-o", ",".join(SACCT_FIELDS)], stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise Refused(f"sacct -j {jid} failed (rc {r.returncode}): {r.stderr.strip()[-300:]}")
    return [line.split("|", len(SACCT_FIELDS) - 1) for line in r.stdout.splitlines() if line.strip()]


def smoke_submit_line_ok(line: str, pw: Path, d: dict, which: str) -> bool:
    """The login's debug sbatch (ll5d_login.sh): ``sbatch ... -q debug ... -J ensll5ddbg_<set> ... <PW>/job/sbatch_ll5d.sh
    <PW> <M> <set> debug <PW>/tables/ll5d-launch.json:<table sha>``; options in any order, the script and its
    arguments last."""
    toks = line.split()
    pairs = set(zip(toks, toks[1:]))
    tail = [f"{pw}/job/sbatch_ll5d.sh", str(pw), str(d.get("deploy_commit")), which, "debug",
            f"{pw}/tables/ll5d-launch.json:{(d.get('table') or {}).get('sha256')}"]
    return (toks[:1] == ["sbatch"] and toks[-len(tail):] == tail and ("-q", "debug") in pairs
            and ("-J", f"ensll5ddbg_{which}") in pairs)


def debug_job_gate(receipt: Path, d: dict, which: str, wrapper: Path) -> dict:
    """The smoke WAS a Slurm job (#1916 read 1, BLOCKER 2; rev 4.6 §6): the receipt's ``slurm_job`` is the debug PW's
    ``debug.jobid`` (written by the login at sbatch), not an array element, and sacct shows exactly that allocation:
    named ``ensll5ddbg_<set>``, account m3246_g, QOS debug, time limit at most 30 min, COMPLETED with exit 0:0 (the
    job script exits with the driver's rc), on the receipt's node. The PW's private job-script copy is the deploy's
    bytes, and the job's submit line (sacct ``SubmitLine``, as Perlmutter's accounting records it) ran THAT copy under
    ``-q debug -J ensll5ddbg_<set>`` with this PW, the receipt's merge commit, the set, pass ``debug`` and this table
    (#1916 delta read, BLOCKER 3). A receipt written by a driver run by hand has no such job."""
    pw = receipt.parent.parent
    jid = (pw / "debug.jobid").read_text().strip()
    if not re.fullmatch(r"\d+", jid) or str(d.get("slurm_job")) != jid or d.get("array_job") not in (None, ""):
        raise Refused(f"debug job: the receipt's slurm_job {d.get('slurm_job')!r} (array {d.get('array_job')!r}) is "
                      f"not the PW's debug.jobid {jid!r}")
    job = pw / "job" / "sbatch_ll5d.sh"
    if job.is_symlink() or rp.sha256_file(job) != rp.sha256_file(wrapper / PKG / "sbatch_ll5d.sh"):
        raise Refused(f"debug job: {job} is not this deploy's sbatch_ll5d.sh")
    rows = sacct_job(jid)
    if len(rows) != 1 or len(rows[0]) != len(SACCT_FIELDS):
        raise Refused(f"debug job {jid}: sacct gave {len(rows)} rows, not one allocation: {rows[:3]}")
    row = dict(zip(SACCT_FIELDS, rows[0]))
    checks = {"JobID": row["JobID"] == jid, "JobName": row["JobName"] == f"ensll5ddbg_{which}",
              "Account": row["Account"] == "m3246_g", "QOS": row["QOS"] in DEBUG_QOS,
              "TimelimitRaw": row["TimelimitRaw"].isdigit() and 0 < int(row["TimelimitRaw"]) <= 30,
              "State": row["State"] == "COMPLETED", "ExitCode": row["ExitCode"] == "0:0",
              "NodeList": bool(d.get("node")) and row["NodeList"] == d.get("node"),
              "SubmitLine": smoke_submit_line_ok(row["SubmitLine"], pw, d, which)}
    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise Refused(f"debug job {jid}: sacct {row} fails {failed}")
    return {"pass": True, "job": jid, "sacct": row}


def debug_gate(spec, wrapper: Path, which: str, table: dict, table_ref: dict, *, scratch: Path | None = None,
               slurm: bool = False) -> dict:
    """The submit gate on the debug pass (the director's conditions, 2026-12-09; declaration rev 4.6 §6): the receipt
    named by ``--debug-receipt`` is a PASS of THIS set on THIS table, producer commit, code digests and deploy merge
    commit, with every role of the set run and passing. With ``slurm`` (the preflight, on the login node), the receipt
    is also bound to its Slurm job by sacct (``debug_job_gate``); the later passes take the preflight's record of it
    (``preflight_gate``)."""
    raw, ref = debug_receipt_bytes(spec, which if scratch is not None else None, scratch)
    d = json.loads(raw)
    roles = {mlt.parse_product(m["product"])[1] for m in set_members(table, which)}
    rows = d.get("attempts") if isinstance(d.get("attempts"), dict) else {}
    checks = {"schema": d.get("schema") == DEBUG_RECEIPT, "set": d.get("set") == which,
              "pass_all": d.get("pass_all") is True,
              "table": (d.get("table") or {}).get("sha256") == table_ref["sha256"],
              "producer": d.get("producer_commit") == table["producer_commit"],
              "code": d.get("code") == code_digests(wrapper),
              "deploy": d.get("deploy_commit") == deploy_head(wrapper),
              "roles": {r.get("role") for r in rows.values()} == roles and len(rows) == len(roles),
              "members": bool(rows) and all(r.get("rc") == 0 and r.get("verdict") == "PASS" for r in rows.values())}
    # ll5d-repin-r3 BLOCKER: the smoke ran the cbind module this deploy has now (None for a set with no cbind member)
    want = (rp.sha256_file(wrapper / CBIND_WRAPPER) if any(m["route"] == "cbind" for m in set_members(table, which))
            else None)
    checks["cbind"] = (d.get("cbind_sha256") == want
                       and all(r.get("cbind_sha256") == want and r.get("cbind_sha256_after") == want
                               and r.get("cbind_ok") is True for r in rows.values() if "cbind_sha256" in r))
    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise Refused(f"debug_run.{which}: the receipt is not a PASS on this set, table, producer and code ({failed})")
    out = {"pass": True, **ref}
    if slurm:
        out["job"] = debug_job_gate(Path(ref["path"]), d, which, wrapper)
    return out


def is_debug_pw(pw: Path) -> bool:
    """A DEBUG PW: its name is ``ensemble-debug-*`` AND it holds the marker, a regular file of schema
    ``ensemble-debug-pw/1`` (the name alone is not enough)."""
    m = pw / DEBUG_MARKER
    if not (DEBUG_PW.fullmatch(pw.name) and m.is_file() and not m.is_symlink()):
        return False
    try:
        return json.loads(m.read_text()).get("schema") == "ensemble-debug-pw/1"
    except (OSError, ValueError, AttributeError):
        return False


def mode_guard(a) -> None:
    """Production never sees the dry run; the dry run never sees production (the director's condition 1)."""
    if a.which == "debug":
        if not is_debug_pw(a.pw):
            raise Refused(f"the debug pass runs only in a debug PW (ensemble-debug-* holding {DEBUG_MARKER}), "
                          f"not {a.pw}")
        if DRY_ENV in os.environ:                   # #1916 read 1, MAJOR 5: not even "1" may be inherited
            raise Refused(f"{DRY_ENV}={os.environ[DRY_ENV]!r} is inherited: only the driver's debug pass sets it")
        return
    if DRY_ENV in os.environ:
        raise Refused(f"{DRY_ENV} is set in a {a.which} pass's environment: production never runs the dry run")
    if DEBUG_PW.fullmatch(a.pw.name) or (a.pw / DEBUG_MARKER).exists():
        raise Refused(f"{a.pw} is a debug PW: production never writes there")


def launch(cmd, log, srun, python, name):
    """run_pilot.launch, refused unless the step launcher carries --gres=none (an empty launcher included: the node
    never runs a member outside srun)."""
    if GRES_NONE not in srun:
        raise Refused(f"{name}: the step launcher {srun} lacks {GRES_NONE}: the step would take all the job's GPUs")
    return rp.launch(cmd, log, srun, python, name)


def debug_members(members: list[dict]) -> list[dict]:
    """The FIRST member of each role of the set, in table order."""
    seen, out = set(), []
    for m in members:
        role = mlt.parse_product(m["product"])[1]
        if role not in seen:
            seen.add(role)
            out.append(m)
    return out


def debug_checks(member: dict, out: Path, log: Path, rc: int) -> dict:
    _, role, _ = mlt.parse_product(member["product"])
    want = {f"DRY-RUN PASS reached-estimator writer={WRITER} role={role} product={member['product']} step={s}"
            for s in DRY_STEPS}
    lines = [l for l in log.with_suffix(".out").read_text(errors="replace").splitlines()
             if l.startswith("DRY-RUN")]
    files = sorted(str(p.relative_to(out)) for p in out.rglob("*") if not p.is_dir()) if out.is_dir() else ["<no out>"]
    res = {"rc": rc, "role": role, "dry_run_lines": lines, "out_files": files[:20],
           "reached_estimator": len(lines) == 1 and lines[0] in want, "nothing_written": files == []}
    res["verdict"] = "PASS" if rc == 0 and res["reached_estimator"] and res["nothing_written"] else "STOP"
    return res


def run_debug(g: dict, a, root: Path, record: dict) -> bool:
    os.environ[DRY_ENV] = "1"                       # set HERE only, after mode_guard; inherited by every srun step
    logs = root / "logs"
    logs.mkdir()
    ok = True
    mine = debug_members(g["members"])
    record["members"] = [m["name"] for m in mine]
    if a.set == "new":          # the census the array's first step makes, made here for the debug pass's members
        record["dir_census"] = run_census(g, root / CENSUS)
        if not record["dir_census"]["pass"]:
            print(f"debug: the directory census FAILED: {record['dir_census']['error']}", flush=True)
            return False
        g["free"] = {"census": {k: record["dir_census"][k] for k in ("path", "sha256")},
                     "validation": g["new_validation"]["fix_validation"]}
    for w0 in range(0, len(mine), rp.LANES):
        running = []
        for m in mine[w0:w0 + rp.LANES]:
            out = root / m["name"]
            stat_ref = stat_reference(g["table"], g["wrapper"], m, root) if m["set"] == "new" else None
            cmd = step_cmd(g["table"], g["wrapper"], a.producer, a.refs, m, out, stat_ref, dry=True, free=g.get("free"))
            out.mkdir(mode=0o700)
            before = cbind_digest(g, m)     # ruling (B), ll5d-repin-r3: the module each debug cbind member runs
            proc, argv, files = launch(cmd, logs / m["name"], a.srun, a.python, m["name"])
            record["attempts"][m["name"]] = {"member": m["name"], "wave": w0 // rp.LANES + 1, "argv": argv,
                                             "argv_sha256": hashlib.sha256(json.dumps(argv).encode()).hexdigest(),
                                             "start_utc": now()}
            if before is not None:
                record["attempts"][m["name"]]["cbind_sha256"] = before
            running.append((m, out, proc, files, time.monotonic()))
        for m, out, proc, files, started in running:
            code = proc.wait()
            for fh in files:
                fh.close()
            row = record["attempts"][m["name"]]
            row.update(seconds=round(time.monotonic() - started, 3), end_utc=now(),
                       **debug_checks(m, out, logs / m["name"], code))
            if m["route"] == "cbind":
                row["cbind_sha256_after"] = cbind_digest(g, m)
                row["cbind_ok"] = cbind_same(g, row["cbind_sha256"], row["cbind_sha256_after"])
                if not row["cbind_ok"]:
                    row["verdict"] = "STOP"
            ok &= row["verdict"] == "PASS"
        print(f"debug wave {w0 // rp.LANES + 1}: " + " ".join(
            f"{m['name']}={record['attempts'][m['name']]['verdict']}" for m, *_ in running), flush=True)
    return ok


# ---------------------------------------------------------------------------------------------- the members

def set_members(table: dict, which: str) -> list[dict]:
    if which not in SETS:
        raise Refused(f"unknown set {which!r}")
    out = [m for m in table["members"] if m["set"] == which]
    if which == "validation" and ({m["product"]: m["route"] for m in out} != mlt.VALIDATION_SET
                                  or len(out) != len(mlt.VALIDATION_SET)):     # a repeated row (ll5d-repin-r1)
        raise Refused("the validation set is not exactly the five named members with their routes")
    if any(m["route"] not in mlt.SET_ROUTES[which] for m in out):
        raise Refused(f"set {which!r} holds a member whose route it does not allow")
    return out


def task_members(members: list[dict], n: int, k: int) -> list[dict]:
    if not (isinstance(k, int) and 0 <= k and k * n < len(members)):
        raise Refused(f"task {k} is outside 0..{math.ceil(len(members) / n) - 1}")
    return members[k * n:(k + 1) * n]


def world_argv(table: dict, wrapper) -> list[str]:
    """make_launch_tables.world_argv: ``wrapper`` None names the wrapper files repo-relative (set new)."""
    return mlt.world_argv(table, wrapper)


def writer_argv(table: dict, wrapper, member: dict, out) -> list[str]:
    """make_launch_tables.writer_argv, which the frozen roster's argv shas are computed from (set new: ``wrapper``
    None; its step runs in the deploy root, ll5d_step.py)."""
    return mlt.writer_argv(table, wrapper, member, out)


def step_cmd(table: dict, wrapper: Path, producer: Path, refs: Path, member: dict, out, stat_ref,
             dry: bool = False, free: dict | None = None) -> list[str]:
    """``dry``: the step's ``--dry-run`` (1 on the debug pass only); ll5d_step.py refuses an ENS_DRY_RUN that does not
    match it, in the step's own environment (a TaskProlog's export included: #1916 read 1, MAJOR 5).
    Route ``refree`` (set new; the director, 2026-12-12): tier3's ``ens_ll5d_fix.py run --reference-free``
    (FixFreeMode), no --code-reference: the frozen roster and input manifest (the table's ``new_set``, committed beside
    it), the array's directory census, and C-SAMECODE from RS5's stat-1 fix validation (its done marker and its
    fixval-check record, from the validation_pass gate), all in ``free``; its writer argv names the wrapper files
    repo-relative (the step runs in the deploy root)."""
    if member["route"] not in ("cbind", "refree", *mlt.FIXED_ROUTES):
        raise Refused(f"{member['name']}: route {member['route']!r} has no step command in this package")
    if (member["route"] == "refree") != (member["set"] == "new"):
        raise Refused(f"{member['name']}: route refree is set new's, and set new's only route")
    fixed = member["route"] in mlt.FIXED_ROUTES
    cmd = [str(wrapper / PKG / "ll5d_step.py"), "--producer", str(producer), "--cv", table["cv"]["path"],
           "--cv-sha256", table["cv"]["sha256"], "--dry-run", "1" if dry else "0", "--"]
    if member["route"] == "refree":
        if not free or stat_ref is None:
            raise Refused(f"{member['name']}: a reference-free member needs its census, validation and stat reference")
        ns, val, census = table["new_set"], free["validation"], free["census"]
        cmd += [str(wrapper / FIX_WRAPPER), "run", "--reference-free", "--definition", DEFINITION,
                "--producer-repo", str(producer),
                "--input-manifest", str(wrapper / ns["inputs"]["path"]),
                "--expect-input-manifest-sha256", ns["inputs"]["sha256"],
                "--validation", val["done"]["path"], "--expect-validation-sha256", val["done"]["sha256"],
                "--validation-rerun", val["fixval"]["path"],
                "--expect-validation-rerun-sha256", val["fixval"]["sha256"],
                "--roster", str(wrapper / ns["roster"]["path"]), "--expect-roster-sha256", ns["roster"]["sha256"],
                "--dir-census", census["path"], "--expect-dir-census-sha256", census["sha256"],
                "--stat-reference-argv", str(stat_ref)]
        return [*cmd, "--", *writer_argv(table, None, member, out)]
    cmd += [str(wrapper / (FIX_WRAPPER if fixed else CBIND_WRAPPER)), "run", *(["--fix-validation"] if fixed else []),
            "--definition", DEFINITION,
            "--producer-repo", str(producer), "--code-reference", str(refs / member["code_reference"])]
    if not fixed:       # route cbind: its release class (CBindMode checks the run's class against the product's)
        if not member.get("klass"):
            raise Refused(f"{member['name']}: a cbind member with no release class")
        cmd += ["--class", member["klass"]]
    else:
        ff = table["fix_files"]
        cmd += ["--class", member["klass"], "--fix-files", str(wrapper / ff["path"]),
                "--expect-fix-files-sha256", ff["sha256"]]
    return [*cmd, "--", *writer_argv(table, wrapper, member, out)]


def attempt(member: dict) -> dict:
    truth, role, _ = mlt.parse_product(member["product"])
    return {"attempt": member["name"], "writer": WRITER, "verdict_rule": "ens-stdout", "member": member["name"],
            "repeat": {"record": f"ensemble-union/RUN-{truth}-{role}-*-*.json", "products": [member["product"]],
                       "bitwise": ["ensemble-union/*.union.npz"]}}


def stat_reference(table: dict, wrapper: Path, member: dict, root: Path) -> Path:
    """The same tune's id-1 stat argv (A2 §3), built by the same code as every call, at ROOT/stat-reference/."""
    by_name = {m["name"]: m for m in table["members"]}
    ref = by_name[member["stat_reference"]]
    path = root / "stat-reference" / f"{ref['name']}.json"
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        with open(path, "x") as fh:
            json.dump(writer_argv(table, mlt.argv_root(member, wrapper), ref, root / ref["name"]), fh)
    return path


# ---------------------------------------------------------------------------------------------- the checks

def check_sources(table: dict, wrapper: Path) -> None:
    for k, src in table["sources"].items():
        committed(wrapper, src, f"table source {k}")
    # C-RERUN's manifest is the generator's output, committed beside it: its bytes must be the table's
    committed(wrapper, {"path": table["rerun_manifest"], "sha256": table["rerun_manifest_sha256"]}, "the rerun manifest")
    ns = table["new_set"]                   # set new's frozen roster and input manifest, generated beside the table
    committed(wrapper, ns["inputs"], "set new's input manifest")
    committed(wrapper, ns["roster"], "set new's frozen roster")
    a3 = (wrapper / table["sources"]["a3"]["path"]).read_text()
    old = mlt.pins_old_from_a3(a3)
    if not (old == table["pins_pair"]["old"] == table["sources"]["pins_old"]["sha256"]):
        raise Refused("the old pins sha256 extracted from A3 §6 is not the old pins file's or the table's")
    if table["pins_pair"]["new"] != table["sources"]["pins_new"]["sha256"] or old == table["pins_pair"]["new"]:
        raise Refused("the new pins sha256 is not the committed new pins file's")


def check_producer(table: dict, producer: Path) -> None:
    on_disk = sorted(str(p.relative_to(producer)) for p in (producer / "nd-unfolding").glob("*.py"))
    if on_disk != sorted(table["producer_code_sha256"]):
        raise Refused("the producer's nd-unfolding/*.py set is not the table's")
    for rel, digest in table["producer_code_sha256"].items():
        if rp.sha256_file(producer / rel) != digest:
            raise Refused(f"{rel} at the producer is not {digest}")
    f1 = table["f1_prep_sums"]
    if rp.sha256_file(producer / f1["path"]) != f1["sha256"]:
        raise Refused("f1-prep-SHA256SUMS at the producer is not the committed one")


def check_producer_commit(table: dict, producer: Path) -> None:
    """Route cbind's deploy rule (tier3's CBindMode, cbind-read-1 BLOCKER 1): the producer worktree's HEAD is the
    table's producer commit (M') exactly, no tracked file changed (``git status``, which reads no blob in the
    blob-less sparse worktree), and its first parent (M'^1, whose tree the code delta is compared against) is in the
    clone. Checked at every pass, so a wrong deploy refuses before any member, not inside each cbind member."""
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(producer), *args], stdin=subprocess.DEVNULL, capture_output=True,
                              text=True)
    head = git("rev-parse", "--verify", "HEAD^{commit}")
    if head.returncode != 0 or head.stdout.strip() != table["producer_commit"]:
        raise Refused(f"the producer's HEAD {head.stdout.strip() or head.stderr.strip()[:200]} is not "
                      f"{table['producer_commit']}")
    dirty = git("status", "--porcelain=v1", "--untracked-files=no", "--no-renames")
    if dirty.returncode != 0 or dirty.stdout.strip():
        raise Refused(f"the producer has changed tracked files (or git status failed): "
                      f"{(dirty.stdout or dirty.stderr).strip()[:300]}")
    if git("cat-file", "-e", f"{table['producer_commit']}^1^{{commit}}").returncode != 0:
        raise Refused(f"the producer clone lacks {table['producer_commit']}^1 (M'^1: C-BIND's code-delta tree)")


#: route cbind's own deploy rule, run from the deploy's copy of the module (ll5d-repin-r2 MAJOR: parity), in a child
#: python so the launcher never imports the producer's modules: argv[1] is the module's directory, argv[2] the producer
DEPLOY_DELTA = ("import json, sys; sys.path.insert(0, sys.argv[1]); import ens_ll5d_cbind as c; "
                "print(json.dumps(c.deploy_delta(sys.argv[2])))")


def check_deploy_delta(wrapper: Path, producer: Path, python: str, members: list[dict]) -> dict | None:
    """For a set with a cbind member, the producer passes the deploy's ``ens_ll5d_cbind.deploy_delta`` itself (HEAD M',
    M'^1, clean, no assume-unchanged entry, the three allowance files materialized at their M' blobs), so the launch
    refuses before any member on exactly what every cbind member's ``run`` would refuse on (ll5d-repin-r2 MAJOR:
    ``check_producer_commit`` alone is weaker). None for a set with no cbind member."""
    if not any(m["route"] == "cbind" for m in members):
        return None
    r = subprocess.run([python, "-I", "-B", "-c", DEPLOY_DELTA, str((wrapper / CBIND_WRAPPER).parent), str(producer)],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True)
    try:
        out = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else None
    except (ValueError, IndexError):
        out = None
    if not (isinstance(out, dict) and out.get("pass") is True):
        last = (r.stderr.strip().splitlines() or r.stdout.strip().splitlines() or [""])[-1]   # the exception line
        raise Refused(f"route cbind's deploy_delta refuses the producer (rc {r.returncode}): {last[-400:]}")
    return out


SPARSE_REQUIRED = f"{PKG}/sparse-required.txt"
SPARSE_WRAPPER = f"{PKG}/sparse-wrapper.txt"


def check_sparse(wrapper: Path, producer: Path) -> int:
    """The deploy is a sparse checkout (the director, 2026-12-12, (d)). Every producer file a job opens at run time
    (``sparse-required.txt``: the import closure and the repo files the loaded modules name) must be a regular file
    in the PRODUCER worktree, and every wrapper file the gates open (``sparse-wrapper.txt``: the table's sources, the
    rerun manifest and fix files, the world's pins and manifest, plan.json's bound files; ll5d-repin-r1, BLOCKER) a
    regular file in the WRAPPER, so a missing one refuses here, at the start of every pass, never late inside a member.
    make_sparse_required.py writes both lists. Returns the count checked."""
    missing, n = [], 0
    for listed, root in ((SPARSE_REQUIRED, producer), (SPARSE_WRAPPER, wrapper)):
        lines = [l for l in (wrapper / listed).read_text().splitlines() if l and not l.startswith("#")]
        if not lines:
            raise Refused(f"{listed} lists no file")
        for rel in lines:
            if rel.startswith("/") or ".." in Path(rel).parts:
                raise Refused(f"{listed}: {rel!r} is not a repo-relative path")
            try:
                ok = stat.S_ISREG(os.lstat(root / rel).st_mode)
            except OSError:
                ok = False
            if not ok:
                missing.append(rel)
        n += len(lines)
    if missing:
        raise Refused(f"the sparse deploy lacks {len(missing)} required file(s), e.g. {missing[:3]}")
    return n


def reads_of(table: dict) -> list[str]:
    w = table["world"]
    return [*table["reads_receipted"], table["cv"]["path"], w["bank"], w["detector_dir"],
            *(c["path"] for c in table["clip_prep"].values())]


def check_reads(table: dict, wrapper: Path, members: list[dict], producer: Path, refs: Path) -> int:
    roots = rp.fence_roots(wrapper, table["fence"])
    for path in reads_of(table):
        if rp.fenced(path, roots) or any(r.startswith(path.rstrip("/") + "/") for r in roots):
            raise Refused(f"{path} lies under, at or above a cov2d protected path")
    stand_in = {"path": "/ROOT/stand-in", "sha256": "0" * 64}     # set new's census and RS5 refs (blinding only)
    free = {"census": stand_in, "validation": {"done": stand_in, "fixval": stand_in}}
    for m in members:
        cmd = step_cmd(table, wrapper, producer, refs, m, "/OUT", "/ROOT/stat-reference.json", free=free)
        rp.check_blinding(m["name"], cmd, [], wrapper)
    rp.check_blinding("reads", [], reads_of(table), wrapper)
    n = 0
    for path, row in [*table["reads_receipted"].items(), *((c["path"], c) for c in table["clip_prep"].values()),
                      (table["cv"]["path"], table["cv"])]:
        st = os.lstat(path)
        if (st.st_size, st.st_mtime_ns) != (row["size"], row["mtime_ns"]):
            raise Refused(f"{path} is not the receipted file (size or mtime_ns differs)")
        n += 1
    return n


def manifest_lines(raw: bytes) -> dict[str, str]:
    out = {}
    for line in raw.decode().splitlines():
        if not line.strip():
            continue
        m = re.fullmatch(r"([0-9a-f]{64})  (/\S+)", line)
        if not m or m.group(2) in out:
            raise Refused(f"malformed or duplicate manifest line: {line[:200]}")
        out[m.group(2)] = m.group(1)
    return out


def relocation(table: dict, table_ref: dict, wrapper: Path, python: str, out: Path) -> str:
    """A3 §6: the verdict ``rerun-check`` receives is PASS only from tier3's ``verify-verdict`` (rc 0, one line PASS)."""
    chk, ver = table["sources"]["a3_checker"], table["sources"]["a3_verdict"]
    committed(wrapper, chk, "the A3 relocation verifier")
    committed(wrapper, ver, "the A3 relocation verdict")
    argv = [python, "-I", "-B", str(wrapper / chk["path"]), "verify-verdict", "--verdict", str(wrapper / ver["path"]),
            "--verdict-sha256", ver["sha256"], "--old-pins-sha256", table["pins_pair"]["old"],
            "--new-pins-sha256", table["pins_pair"]["new"]]
    r = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    verdict = "PASS" if r.returncode == 0 and r.stdout.splitlines() == ["PASS"] else "FAIL"
    with open(out, "x") as fh:
        json.dump({"schema": "ll5d-relocation-verify/1", "verdict": verdict, "rc": r.returncode, "argv": argv,
                   "stdout": r.stdout[-2000:], "stderr": r.stderr[-2000:], "checker": chk, "verdict_file": ver,
                   "table": table_ref}, fh, indent=1, sort_keys=True)
    if verdict != "PASS":
        raise Refused(f"A3 §6's verify-verdict did not pass (rc {r.returncode}): {r.stdout.strip()[-300:]}")
    return verdict


def committed_table(wrapper: Path, table_ref: dict) -> None:
    """The table's sha256 is the one the deploy's committed ``tables/SHA256SUMS`` names for ``ll5d-launch.json``: a
    direct invocation cannot bring other table bytes with their own matching sha (#1916 read 1, MAJOR 8)."""
    sums = [l.split() for l in (wrapper / PKG / "tables" / "SHA256SUMS").read_text().splitlines() if l.strip()]
    want = [s[0] for s in sums if len(s) == 2 and s[1] == "ll5d-launch.json"]
    if len(want) != 1 or table_ref["sha256"] != want[0]:
        raise Refused(f"the table {table_ref['sha256']} is not the committed tables/SHA256SUMS' ll5d-launch.json {want}")


def preflight_gate(a, g: dict) -> dict:
    """The first pass runs only after a PASSING preflight in this PW on the same table, plan and debug receipt, whose
    debug gate bound the receipt to its Slurm job by sacct (#1916 read 1, BLOCKER 2). main and repeat take the first
    pass's record."""
    pre = json.loads((a.pw / "preflight" / "preflight.json").read_text())
    mine, theirs = g["plan"]["gates"]["debug_run"], (pre.get("gates") or {}).get("debug_run") or {}
    ok = (pre.get("pass") == "preflight" and pre.get("pass_all") is True and pre.get("table") == g["table_ref"]
          and pre.get("plan") == g["plan_ref"] and theirs.get("pass") is True
          and (theirs.get("path"), theirs.get("sha256")) == (mine.get("path"), mine.get("sha256"))
          and isinstance(theirs.get("job"), dict) and theirs["job"].get("pass") is True)
    if not ok:
        raise Refused("the preflight's record is not a PASS on this table, plan and debug receipt with its sacct job")
    return {"pass": True, "job": theirs["job"]["job"]}


def gates(a, out_reloc: Path) -> dict:
    table, table_ref = load_named(a.table, "ensemble-ll5d-launch/1")
    wrapper = a.wrapper.resolve()
    committed_table(wrapper, table_ref)
    check_sources(table, wrapper)
    plan_out, plan_ref = None, None
    if a.which != "debug":                           # the plan binds the debug receipt, so the debug pass has none
        plan, plan_ref = load_named(a.plan, "ensemble-ll5d-plan/1")
        plan_out = check_plan(plan, a.set, table, table_ref, wrapper, a.debug_receipt, scratch=a.pw.parent,
                              slurm=a.which == "preflight")
    new_validation = None
    if a.which == "debug" and a.set == "new":
        # the debug pass binds no plan (the plan binds its receipt), but a dry reference-free member still runs
        # C-SAMECODE: RS5's verdict comes from the deploy's own committed plan.json, purge-checked like a submit's
        plan = json.loads((wrapper / PKG / "plan.json").read_bytes())
        new_validation = validation_gate((plan.get("gates") or {}).get("validation_pass"), wrapper, table, table_ref,
                                         scratch=a.pw.parent)
    check_producer(table, a.producer)
    check_producer_commit(table, a.producer)
    check_sparse(wrapper, a.producer)
    members = set_members(table, a.set)
    # the debug pass binds no plan: its allow-list is the deploy's own committed plan.json (clean at deploy_head).
    # The allow-list is checked BEFORE deploy_delta's child imports the module (ll5d-repin-r3 MAJOR)
    cbind_sha = cbind_gate(plan if plan_ref else json.loads((wrapper / PKG / "plan.json").read_bytes()), wrapper,
                           members)
    delta = check_deploy_delta(wrapper, a.producer, a.python, members)
    n_reads = check_reads(table, wrapper, members, a.producer, a.refs)
    verdict = relocation(table, table_ref, wrapper, a.python, out_reloc)
    return {"table": table, "table_ref": table_ref, "plan": plan_out, "plan_ref": plan_ref, "wrapper": wrapper,
            "members": members, "n_reads": n_reads, "relocation_verdict": verdict, "new_validation": new_validation,
            "cbind_sha256": cbind_sha, "deploy_delta": delta}


# ---------------------------------------------------------------------------------------------- the passes

def run_census(g: dict, out: Path) -> dict:
    """Set new's array FIRST step for its directory inputs (ens_capture.dir_census, the wrapper's own function): every
    file under --bank, --detector-dir and --prep hashed against set new's input manifest, written once to ``out``.
    Every member then cites it (--dir-census) and checks only the file set and lstat. A refusal is a FAIL here."""
    ns, w = g["table"]["new_set"], g["table"]["world"]
    ens = str(g["wrapper"] / "nd-unfolding/ensemble")
    if ens not in sys.path:
        sys.path.insert(0, ens)
    try:
        import ens_capture as cap
        sha = cap.dir_census(DEFINITION, g["wrapper"] / ns["inputs"]["path"], ns["inputs"]["sha256"],
                             {w[key]: role for role, key in mlt.WORLD_DIRS.items()}, out)
    except Exception as exc:                                    # noqa: BLE001 (recorded; the pass FAILs)
        return {"pass": False, "path": str(out), "error": f"{type(exc).__name__}: {exc}"[:2000]}
    return {"pass": True, "path": str(out), "sha256": sha}


def first_census(a, first: dict) -> dict:
    """main and repeat of set new: the first step's census, at its path in this PW and still its recorded bytes; a
    missing, failed or changed census refuses the task before any member (the director's D03 (b)). ``first`` is the
    first step's launch-run.json, which holds first_pass's record under "first" (HIGH read r2, BLOCKER)."""
    c = (first.get("first") if isinstance(first.get("first"), dict) else {}).get("dir_census")
    path = a.pw / "first" / CENSUS
    if not (isinstance(c, dict) and c.get("pass") is True and c.get("path") == str(path)
            and HEX64.fullmatch(str(c.get("sha256")))):
        raise Refused("set new: the first step's record holds no passing directory census")
    try:
        got = rp.sha256_file(path) if stat.S_ISREG(os.lstat(path).st_mode) else None
    except OSError:
        got = None
    if got != c["sha256"]:
        raise Refused(f"set new: the directory census {path} is gone or not the first step's {c['sha256']}")
    return {"path": str(path), "sha256": c["sha256"]}


def first_pass(g: dict, a, root: Path) -> dict:
    table, wrapper = g["table"], g["wrapper"]
    sys.path.insert(0, str(a.producer / "nd-unfolding"))
    import fd_1b_inv as inv
    import ll5d
    import ll5d_b
    pins = json.loads((wrapper / table["world"]["pins"]).read_bytes())
    bad = []
    for path, row in pins["files"].items():
        try:
            st = os.lstat(path)
            if not (os.path.isfile(path) and not os.path.islink(path)
                    and (st.st_size, st.st_mtime_ns) == (row["size"], row["mtime_ns"])):
                bad.append(path)
        except OSError:
            bad.append(path)
    rec = {"pinned_files": len(pins["files"]), "pinned_bad": bad[:20], "n_pinned_bad": len(bad)}
    rec["cv_sha256"] = inv.sha256_noatime(Path(table["cv"]["path"]))
    manifest = manifest_lines((wrapper / table["world"]["manifest"]).read_bytes())
    tdw = {}
    for tag in ll5d.GEANT_BANK_TAGS:
        p = f"{table['world']['bank']}/{tag}_tdw.npy"
        tdw[p] = {"sha256": inv.sha256_noatime(Path(p)), "manifest": manifest.get(p)}
    rec["tdw"] = tdw
    ap = argparse.ArgumentParser()
    ll5d_b._world_args(ap)
    started = time.monotonic()
    world, _ = ll5d.load_world(ap.parse_args(world_argv(table, wrapper)))
    rec["load_world"] = {"seconds": round(time.monotonic() - started, 3), "keys": sorted(world)}
    rec["atime"] = inv.atime_check()
    rec["checks"] = {
        "pinned_files": not bad and len(pins["files"]) == 701,
        "cv": rec["cv_sha256"] == table["cv"]["sha256"],
        "tdw_six": len(tdw) == 6 and all(v["sha256"] == v["manifest"] == ll5d.TDW_REF_SHA256 for v in tdw.values()),
        "load_world": True,
        "atime_unmoved": not rec["atime"]["moved"],
    }
    if a.set == "new":
        rec["dir_census"] = run_census(g, root / CENSUS)
        rec["checks"]["dir_census"] = rec["dir_census"]["pass"]
    rec["pass_all"] = all(rec["checks"].values())
    return rec


def side_controls(out: Path, member: dict, record_glob: str) -> dict:
    hits = sorted(out.glob(record_glob))
    if len(hits) != 1:
        return {"pass": False, "why": f"{len(hits)} run records"}
    rec = json.loads(hits[0].read_text())
    sides = [s for s in rec.get("side_files") or [] if s.get("product") == member["product"]]
    if len(sides) != 1:
        return {"pass": False, "why": f"{len(sides)} side file entries for {member['product']}"}
    _, role, _ = mlt.parse_product(member["product"])
    want = [*RESULT_CONTROLS, *(TRUTH_CONTROLS if role in XTRUE_ROLES else ())]
    got = sides[0].get("controls") or {}
    missing = [k for k in want if (got.get(k) or {}).get("pass") is not True]
    return {"pass": not missing, "required": want, "failed_or_missing": missing}


def member_checks(g: dict, a, member: dict, out: Path, root: Path) -> dict:
    table, wrapper = g["table"], g["wrapper"]
    res = {"exact_products": sorted(p.name for p in out.glob("*.npz")) == [member["product"]]}
    res["side_controls"] = side_controls(out, member, attempt(member)["repeat"]["record"])
    if member["set"] in ("rerun", "validation"):          # a member with its saved v1 product
        saved = a.refs / table["ref_dir"]
        o = root / "rerun" / f"{member['name']}.json"
        o.parent.mkdir(exist_ok=True)
        # rerun-check wants the remade directory to hold exactly its manifest's products (ens_capture.rerun_member_set,
        # 3305e3b0f), and each member has a directory of its own: it gets the class manifest's row for its product only,
        # as pilot-readout's pilot_rerun.sh does (LL5D pilot-part smoke 62995317: the whole manifest gave missing=1661)
        rows = [l for l in (wrapper / table["rerun_manifest"]).read_text().splitlines()
                if l.split("\t")[0] == member["product"]]
        if len(rows) != 1:      # a failed member is reported, not raised: the wave's other members go on
            res["rerun"] = {"rc": None, "n_checked": 0, "pass": False,
                            "stdout": f"{len(rows)} rerun manifest rows name {member['product']}, not 1"}
        else:
            one = o.with_suffix(".manifest.tsv")
            one.write_text(rows[0] + "\n")
            pins = ["--pins-old", table["pins_pair"]["old"], "--pins-new", table["pins_pair"]["new"]]
            if member["route"] == "cbind":
                pre = cbind_digest(g, member)
                check = [str(wrapper / CBIND_WRAPPER), "cbind-check", "--remade", str(out), "--saved", str(saved),
                         "--manifest", str(one), "--out", str(o), *pins, "--relocation-verdict", g["relocation_verdict"]]
            else:   # KNOWN_ISSUES 113: the identity c_b/c and the power check against the member's own v1 product
                src, files = table["sources"], table["world"]["files"]
                check = [str(wrapper / FIX_WRAPPER), "fixval-check", "--remade", str(out), "--saved", str(saved),
                         "--manifest", str(one), "--out", str(o), *pins,
                         "--relocation-verdict", str(wrapper / src["a3_verdict"]["path"]),
                         "--expect-relocation-verdict-sha256", src["a3_verdict"]["sha256"],
                         "--relocation-checker", str(wrapper / src["a3_checker"]["path"]),
                         "--expect-relocation-checker-sha256", src["a3_checker"]["sha256"],
                         "--fix-files", str(wrapper / table["fix_files"]["path"]),
                         "--expect-fix-files-sha256", table["fix_files"]["sha256"], "--producer-repo", str(a.producer),
                         "--npz", files["--npz"], "--expect-npz-sha256", table["reads_receipted"][files["--npz"]]["sha256"],
                         "--bkg", files["--bkg"], "--expect-bkg-sha256", table["reads_receipted"][files["--bkg"]]["sha256"]]
            r = subprocess.run([a.python, "-B", *check], stdin=subprocess.DEVNULL, capture_output=True, text=True)
            if member["route"] == "cbind":  # the checker ran the allowed module: sampled before and after it
                res["cbind_sha256_at_check"] = cbind_same(g, pre, cbind_digest(g, member))
            doc = json.loads(o.read_text()) if o.is_file() else {}
            res["rerun"] = {"rc": r.returncode, "n_checked": doc.get("n_checked"), "stdout": r.stdout.strip()[-300:],
                            "pass": r.returncode == 0 and doc.get("pass") is True and doc.get("n_checked") == 1}
        try:
            with zipfile.ZipFile(out / member["product"]) as z1, zipfile.ZipFile(saved / member["product"]) as z2:
                res["zip_members"] = sorted(z1.namelist()) == sorted(z2.namelist())
        except (OSError, zipfile.BadZipFile):
            res["zip_members"] = False
    else:
        import numpy as np
        try:
            with np.load(out / member["product"], allow_pickle=False) as z:
                meta = json.loads(str(z["meta"]))
            res["pins_sha256"] = meta.get("pins_sha256") == table["pins_pair"]["new"]
        except (OSError, ValueError, KeyError):
            res["pins_sha256"] = False
    res["pass"] = all(v if isinstance(v, bool) else v.get("pass") for k, v in res.items())
    return res


def run_members(g: dict, a, root: Path, members: list[dict], record: dict) -> bool:
    logs = root / "logs"
    logs.mkdir()
    ok = True
    for w0 in range(0, len(members), rp.LANES):
        running = []
        for m in members[w0:w0 + rp.LANES]:
            out = root / m["name"]
            stat_ref = stat_reference(g["table"], g["wrapper"], m, root) if m["set"] == "new" else None
            cmd = step_cmd(g["table"], g["wrapper"], a.producer, a.refs, m, out, stat_ref, free=g.get("free"))
            out.mkdir(mode=0o700)
            before = cbind_digest(g, m)     # ruling (B): the module this member runs, sampled BEFORE its launch
            proc, argv, files = launch(cmd, logs / m["name"], a.srun, a.python, m["name"])
            record["attempts"][m["name"]] = {"member": m["name"], "wave": w0 // rp.LANES + 1, "argv": argv,
                                             "start_utc": now()}
            if before is not None:
                record["attempts"][m["name"]]["cbind_sha256"] = before
            running.append((m, out, proc, files, time.monotonic()))
        for m, out, proc, files, started in running:
            code = proc.wait()
            for fh in files:
                fh.close()
            row = record["attempts"][m["name"]]
            row.update(rc=code, seconds=round(time.monotonic() - started, 3), end_utc=now(),
                       **rp.read_record(out, attempt(m), logs / m["name"], code))
            if m["route"] == "cbind":       # and again after its step ended
                row["cbind_sha256_after"] = cbind_digest(g, m)
        # the wave's checks run up to the plan's check_concurrency at once, after its last member ends: a fix
        # member's fixval-check loads the writer's inputs (tier3), so serial checks hold the node longer (the
        # director's 10% node-h line, 2026-12-12), but concurrent ones hold several input loads in memory at once
        # (unmeasured until RS5: ll5d-repin-r1 MAJOR), so the plan binds 1 until a measured RSS raises it. Each
        # check writes only its own files; rows are filled in order. A check that RAISES is that member's failed
        # check (its error recorded, the task FAILs), never an exception that loses the wave's rows (ll5d-repin-r1).
        def one(r):
            try:
                return member_checks(g, a, r[0], r[1], root)
            except Exception as exc:                                    # noqa: BLE001 (recorded, then FAIL)
                return {"pass": False, "error": f"{type(exc).__name__}: {exc}"}

        with ThreadPoolExecutor(max_workers=g["plan"]["check_concurrency"]) as pool:
            checks = list(pool.map(one, running))
        for (m, *_), chk in zip(running, checks):
            row = record["attempts"][m["name"]]
            if m["route"] == "cbind":       # the digest the gate allowed, or this member fails (ruling (B))
                chk["cbind_sha256"] = (cbind_same(g, row.get("cbind_sha256"), row.get("cbind_sha256_after"))
                                       and chk.get("cbind_sha256_at_check") is True)
                chk["pass"] = chk.get("pass") is True and chk["cbind_sha256"]
            row["checks"] = chk
            if row["verdict"] == "PASS" and not chk["pass"]:
                row["verdict"] = "STOP"
            ok &= row["rc"] == 0 and row["verdict"] == "PASS"
        print(f"wave {w0 // rp.LANES + 1}: " + " ".join(f"{m['name']}=rc{record['attempts'][m['name']]['rc']}"
                                                    for m, *_ in running), flush=True)
    return ok


def witness_gate(main_rec: dict, record: dict, task) -> None:
    """C-REPEAT's witness runs on ANOTHER node than its main element: both nodes must be known (a missing
    SLURMD_NODENAME is not a different node: #1916 read 1, MAJOR 6) and differ."""
    if not main_rec.get("node") or not record.get("node") or main_rec["node"] == record["node"]:
        raise Refused(f"the witness would run on {record.get('node')!r}, main element {task}'s node "
                      f"{main_rec.get('node')!r} (both must be known and differ)")


def base_record(g: dict, a, which: str) -> dict:
    return {"schema": "ensemble-ll5d-run/1", "pass": which, "set": a.set, "task": a.task,
            "table": g["table_ref"], "plan": g["plan_ref"], "producer_commit": g["table"]["producer_commit"],
            "code": code_digests(g["wrapper"]), "deploy_commit": deploy_head(g["wrapper"]),
            "cbind_sha256": g.get("cbind_sha256"), "relocation_verdict": g["relocation_verdict"],
            "slurm_job": os.environ.get("SLURM_JOB_ID"), "array_job": os.environ.get("SLURM_ARRAY_JOB_ID"),
            "node": os.environ.get("SLURMD_NODENAME"), "hostname": socket.gethostname(),
            "python": sys.version.split()[0], "start_utc": now(), "attempts": {}}


def write_json_x(path: Path, doc: dict) -> None:
    with open(path, "x") as fh:
        fh.write(json.dumps(doc, indent=1, sort_keys=True) + "\n")


def parse(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pass", dest="which", choices=("preflight", "first", "main", "repeat", "debug"), required=True)
    ap.add_argument("--set", required=True, choices=SETS)
    ap.add_argument("--pw", type=Path, required=True)
    ap.add_argument("--wrapper", type=Path, required=True)
    ap.add_argument("--producer", type=Path, required=True)
    ap.add_argument("--refs", type=Path, required=True)
    ap.add_argument("--table", required=True, help="PATH:SHA256")
    ap.add_argument("--plan", default=None, help="PATH:SHA256 (every pass but debug)")
    ap.add_argument("--debug-receipt", default=None, help="ABSOLUTE-PATH:SHA256 of the debug pass's receipt "
                    "(every pass but debug)")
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
        env = os.environ.get("SLURM_ARRAY_TASK_ID", "")
        if not env.isdigit():
            ap.error("--task or SLURM_ARRAY_TASK_ID is needed on the main and repeat passes")
        a.task = int(env)
    if a.which in ("preflight", "first", "debug") and a.task is not None:
        ap.error("--task is given only on the main and repeat passes")
    if (a.plan is None) != (a.which == "debug"):
        ap.error("--plan is given on every pass but debug, and never on debug")
    if (a.debug_receipt is None) != (a.which == "debug"):
        ap.error("--debug-receipt is given on every pass but debug, and never on debug")
    a.producer, a.refs, a.pw = a.producer.resolve(), a.refs.resolve(), a.pw.resolve()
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
        root.parent.mkdir(exist_ok=True)
        root.mkdir()
        g = gates(a, root / "relocation-check.json")
        record = base_record(g, a, a.which)
        if a.which == "debug":
            record["schema"] = DEBUG_RECEIPT
            record["dry_run_env"] = "1"
            record["pass_all"] = run_debug(g, a, root, record)
            record["pass_all"] &= deploy_unchanged(g, record)
            record["end_utc"] = now()
            write_json_x(root / "debug-run.json", record)
            print(f"ll5d debug: {'PASS' if record['pass_all'] else 'FAIL'}", flush=True)
            return 0 if record["pass_all"] else 3
        n = g["plan"]["members_per_task"]
        print(f"gates: set {a.set}, {g['plan']['n_members']} members, {g['plan']['n_tasks']} tasks of {n}, "
              f"{g['n_reads']} reads checked, relocation {g['relocation_verdict']}", flush=True)
        if a.which == "preflight":
            record.update(plan_summary={k: v for k, v in g["plan"].items() if k != "gates"}, gates=g["plan"]["gates"],
                          pass_all=True)
            write_json_x(root / "preflight.json", record)
            print(json.dumps({"preflight": "PASS", "n_tasks": g["plan"]["n_tasks"],
                              "reserved_node_h": g["plan"]["reserved_node_h"],
                              "time_limit": g["plan"]["time_limit"], "first_time_limit": g["plan"]["first_time_limit"],
                              "repeat_time_limit": g["plan"]["repeat_time_limit"],
                              "array_max_concurrent": g["plan"]["array_max_concurrent"],
                              "scratch_need_kib": g["plan"]["scratch_need_kib"],
                              "scratch_need_inodes": g["plan"]["scratch_need_inodes"]}), flush=True)
            return 0
        record["preflight"] = preflight_gate(a, g)     # every pass after the preflight: none runs without it, and
        if a.which == "first":                          # main and repeat take the SAME one (#1916 delta read, BLOCKER 3)
            record.update(first=first_pass(g, a, root))
            record["pass_all"] = record["first"]["pass_all"]
            write_json_x(root / "launch-run.json", record)
            print(f"first: {'PASS' if record['pass_all'] else 'FAIL'}", flush=True)
            return 0 if record["pass_all"] else 3
        first = json.loads((a.pw / "first" / "launch-run.json").read_text())
        if not (first.get("pass_all") is True and first.get("table") == g["table_ref"] and first.get("plan") == g["plan_ref"]
                and first.get("preflight") == record["preflight"]):
            raise Refused("the first step's record is not a PASS on this table, plan and preflight")
        mine = task_members(g["members"], n, a.task)
        if a.set == "new":
            g["free"] = {"census": first_census(a, first), "validation": g["plan"]["gates"]["validation_pass"]["fix_validation"]}
        if a.which == "main":
            record["members"] = [m["name"] for m in mine]
            ok = run_members(g, a, root, mine, record)
        else:
            main_root = a.pw / "main" / f"task-{a.task}"
            main_rec = json.loads((main_root / "launch-run.json").read_text())
            if not (main_rec.get("pass") == "main" and main_rec.get("table") == g["table_ref"]
                    and main_rec.get("plan") == g["plan_ref"] and main_rec.get("task") == a.task
                    and main_rec.get("preflight") == record["preflight"]):
                raise Refused("the main element's record is not this table, plan, task and preflight")
            witness_gate(main_rec, record, a.task)
            witness = [mine[0]]
            record["members"] = [witness[0]["name"]]
            ok = run_members(g, a, root, witness, record)
            sys.path.insert(0, str(g["wrapper"] / "nd-unfolding/ensemble"))
            import ensemble_common as common
            result, rep_ok = rp.c_repeat([attempt(witness[0])], main_rec, record, main_root, root, common)
            record["c_repeat"] = {"pass": rep_ok, "attempts": result}
            ok &= rep_ok
            print(f"C-REPEAT {'PASS' if rep_ok else 'FAIL'}", flush=True)
        ok &= deploy_unchanged(g, record)
        record["pass_all"] = ok
        record["end_utc"] = now()
        write_json_x(root / "launch-run.json", record)
        print(f"ll5d launch {a.which} task {a.task}: {'PASS' if ok else 'FAIL'}", flush=True)
        return 0 if ok else 3
    except (Refused, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
