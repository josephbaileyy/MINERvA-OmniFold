#!/usr/bin/env python3
"""The LL5D rerun set's class verdict (``rerun_class_pass``; the director's scope, 2026-12-11).

    python3 -I -B verify_ll5d_class.py --pw PW --expect-plan-sha256 SHA --out DIR

PW is a production PW of ll5d-launch's set ``rerun`` (``ensemble-ll5d-rerun-<UTC>``). SHA is the committed submit
plan's sha256, named in the GO. DIR must not exist. The tool writes, exclusively:
- for each of the three roster classes the set spans (``LL5D toys``, ``LL5D null roles``, ``LL5D extras``), under
  DIR/<slug>/: ``class-manifest.tsv`` (``ensemble-class-manifest/2``), ``class-repeats.tsv``
  (``ensemble-class-repeats/1``), ``class-inputs.tsv`` (``ensemble-class-inputs/1``) and the class verifier's
  ``class-verify.json``, from ``ensemble_class_verify.main`` run in this process;
- DIR/ll5d-class.json, ``ensemble-ll5d-class/1``: the fields ``run_ll5d_launch.class_gate`` reads (schema, set,
  verdict, table_sha256, producer_commit, code), the per-check counts, and SCOPE_LIMIT.

It reads only the driver's records, the members' done markers and their C-RERUN results in PW. Every read path lies
inside PW with no symlink at any component below its root (the table and plan too: ll5d_login.sh puts them under
PW), opened O_NOFOLLOW and O_NONBLOCK (read 1, findings 1 and 7). The class verifier hashes every file a manifest
names. The checks:

1. RECORDS. ``preflight/preflight.json`` and ``first/launch-run.json`` pass, for set rerun, on the table and plan the
   preflight names (each re-hashed; the plan's sha256 must be SHA). The task count is derived from the PLAN's
   ``members_per_task``: a null field refuses ("n_tasks unknown"), it is never guessed. It must equal the preflight's
   own ``plan_summary.n_tasks``. Every main and repeat record carries the PW's one table, plan, preflight, producer
   commit, deploy commit, code set and relocation verdict PASS. A main task's ``members`` are exactly its slice of the
   table's rerun members, in order. A missing main record leaves its members out (INCOMPLETE). The records are bound
   to the jobs login_verify.sh checked in sacct (read 1, finding 1): the first record's ``slurm_job`` is
   ``first.jobid``'s id, every main record's ``array_job`` is ``main.jobid``'s, every repeat record's is
   ``repeat.jobid``'s. A main record agrees with itself (read 1, finding 4): its attempts are exactly its members, each
   naming itself, and ``pass_all`` is exactly "every attempt rc 0 with verdict PASS" (run_members' rule).
2. C-COMPLETE: ``ensemble_class_verify.py`` per class, against the frozen roster. Its (B) branch
   (DIR-RULING-RELEASE-B-GAP-1218) needs a caller-pinned input table: DIR/<slug>/class-inputs.tsv
   (``ensemble-class-inputs/1``), exactly the class manifest's members, each with INPUT_NPZ_SHA256 and its
   ``main/task-K/rerun/<name>.json``. INPUT_NPZ_SHA256 is the one LL5D --npz: the producer refuses any other
   (fd_1b_mc's world loader against s1_assemble.INPUT_NPZ_SHA256), the committed input manifest
   (tables/new-inputs.json) holds it, and the PW's own table must have receipted its --npz at it, or this refuses.
3. C-RERUN. Each member's ``main/task-K/rerun/<name>.json`` is hashed and read: one of RERUN_SCHEMAS (the LL5D rerun
   set's checkers write ``ensemble-fixval/1`` and ``ensemble-cbind/1``; 12-17 production fetch), pass, n_checked
   the integer 1, no missing or extra member, one row for this product, passing, whose saved sha256 is the member's
   reference and whose remade sha256 is the product the done marker lists. Its digest is the row's
   ``rerun_sha256``.
4. DRIVER-ATTESTED per member, read and NOT re-derived: rc 0, verdict PASS and ``checks.pass``, with
   ``exact_products``, ``zip_members``, the rerun check, and the side controls (RESULT_CONTROLS on every member,
   TRUTH_CONTROLS too on an XTRUE role), as ``run_ll5d_launch.member_checks`` records them.
5. C-REPEAT: each main task with a record has ``repeat/task-K/launch-run.json``, a passing ``c_repeat`` of the task's
   FIRST member (a missing or failing one refuses, as in arrays-a's hook): ``pass_all`` and ``c_repeat.pass`` true,
   its attempt and ``c_repeat.attempts`` exactly that member, that c_repeat row passing with ``jobs`` the main and
   repeat records' own slurm_job, and the attempt driver-attested as in 4. Its witness row goes to that member's
   class, where the class verifier checks it on another node, bit for bit. A witness whose member was not accepted
   above is dropped from the repeats (the verifier refuses a witness outside its manifest) and FAILS the class.
6. C-SAMECODE: one launch code set over every record; each class report ``code_uniform`` with one side-file code set
   across the three classes, holding every SIDE_REQUIRED file (ens_capture.code_digests always keys them); on the
   nd-unfolding/ensemble/ files both sets name (by file name), they agree, and SHARED_REQUIRED are all among them
   (read 1, finding 2: an omission is a failure, not only a mismatch). With no member in any class there is no side
   code to compare: that is INCOMPLETE, not a code failure (read 1, finding 5).

Verdict PASS only if every check passes; INCOMPLETE if members are missing and nothing failed; FAIL otherwise.
Exit 0 PASS; 3 INCOMPLETE or FAIL; 2 refused (inputs wrong, or a class verifier refusal).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import stat
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
VERIFIER = ENS / "class-verifier-20261209" / "ensemble_class_verify.py"
SCHEMA = "ensemble-ll5d-class/1"
RUN_SCHEMA = "ensemble-ll5d-run/1"          # run_ll5d_launch.base_record
TABLE_SCHEMA = "ensemble-ll5d-launch/1"
PLAN_SCHEMA = "ensemble-ll5d-plan/1"
#: the rerun-check results the LL5D rerun set's routes write: tier3's fix-validation check (ensemble-fixval/1), the
#: cbind check (ensemble-cbind/1), and the plain C-RERUN (ensemble-rerun/1); ensemble_class_verify.RERUN_SCHEMAS
RERUN_SCHEMAS = ("ensemble-rerun/1", "ensemble-fixval/1", "ensemble-cbind/1")
#: the LL5D writers' --npz (make_launch_tables.WORLD_FILES) and its one digest (s1_assemble.INPUT_NPZ_SHA256, the
#: input manifest's inputs/of_inputs_5d.npz entry): every member's side meta records it (ens_capture.UnionCapture.side)
NPZ_FLAG = "--npz"
INPUT_NPZ_SHA256 = "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f"
INPUTS_FILE = "class-inputs.tsv"
SET = "rerun"
CLASSES = {"toys": "LL5D toys", "null-roles": "LL5D null roles", "extras": "LL5D extras"}
XTRUE_ROLES = ("central", "seed", "block", "toy", "clipmean")              # run_ll5d_launch.XTRUE_ROLES
RESULT_CONTROLS = ("result_idx", "result_union_a", "result_union_b", "link")
TRUTH_CONTROLS = ("truth_idx", "truth_union_a", "truth_union_b")
ENSEMBLE_DIR = "nd-unfolding/ensemble/"
# ens_capture.code_digests always keys these (its own, ensemble_common, UNION_B_FILES, the wrapper ens_ll5d_b.py);
# run_ll5d_launch.CODE_FILES holds the four nd-unfolding/ensemble ones, which must therefore be in both maps and agree
SIDE_REQUIRED = ("ens_capture.py", "ensemble_common.py", "ensemble_data.py", "evw5d.py", "ess_capture.py",
                 "ens_ll5d_b.py")
SHARED_REQUIRED = ("ens_capture.py", "ensemble_common.py", "ensemble_data.py", "ens_ll5d_b.py")
JOBS = ("first", "main", "repeat")             # ll5d_login.sh writes PW/<step>.jobid for each
IDENTITY = ("schema", "set", "table", "plan", "producer_commit", "code", "deploy_commit", "relocation_verdict")
PW_RE = re.compile(r"ensemble-ll5d-rerun-[0-9]{8}T[0-9]{6}Z")
PRODUCT_RE = re.compile(r"ll5d_(g18|ar23|data)_(central|seed|block|stat|toy|clipmean|control)_([A-Za-z0-9_+-]+)\.npz")   # make_launch_tables.PRODUCT
NAME_RE = re.compile(r"[A-Za-z0-9_.+-]+")
HEX = re.compile(r"[0-9a-f]{64}")
#: the record this process wrote: its path and write_x's sha256 of the bytes. verify_guard.py --mode ll5d-rerun compares
#: the file it reads with this (ll5d read 2, finding 3: a well-formed record put there by another process is refused)
WRITTEN: dict = {}
SCOPE_LIMIT = ("SCOPE: C-UNION (a)/(b) and C-IDX are writer- and driver-attested, not re-derived ((B) stores no rows "
               "column); C-LINK is recomputed by the class verifier; C-RERUN results are re-read and bound here.")


class Refused(Exception):
    pass


def load_verifier():
    spec = importlib.util.spec_from_file_location("ensemble_class_verify", VERIFIER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def below(pw: Path, path: Path) -> None:
    """``path`` lies in the PW with no symlink at any component below the PW root (read 1, finding 1: a symlinked
    directory would let the census see the link while the reads see its target)."""
    norm = Path(os.path.normpath(path))
    if not norm.is_absolute() or ".." in Path(path).parts or not norm.is_relative_to(pw) or norm == pw:
        raise Refused(f"{path} is not a path inside the PW {pw}")
    q = pw
    for name in norm.relative_to(pw).parts:
        q = q / name
        try:
            st = os.lstat(q)
        except OSError as exc:
            raise Refused(f"{q}: {exc.strerror}") from None
        if stat.S_ISLNK(st.st_mode):
            raise Refused(f"{q} is a symlink")


def read_regular(path: Path, pw: Path | None = None) -> bytes:
    """A regular file read once through an O_NOFOLLOW, O_NONBLOCK descriptor (a symlink leaf refuses; a FIFO cannot
    block the open). Given the PW, no component below it may be a symlink either."""
    if pw is not None:
        below(pw, path)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as exc:
        raise Refused(f"{path}: {exc.strerror}") from None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Refused(f"{path} is not a regular file")
        chunks = []
        while True:
            b = os.read(fd, 1 << 20)
            if not b:
                break
            chunks.append(b)
        return b"".join(chunks)
    finally:
        os.close(fd)


def load_json(path: Path, pw: Path | None = None) -> tuple[dict, str]:
    raw = read_regular(path, pw)
    doc = json.loads(raw)
    if not isinstance(doc, dict):
        raise Refused(f"{path} is not a JSON object")
    return doc, sha256_bytes(raw)


def obj(x) -> dict:
    return x if isinstance(x, dict) else {}


def bound(ref, what: str, schema: str, pw: Path) -> dict:
    if not (isinstance(ref, dict) and isinstance(ref.get("path"), str) and HEX.fullmatch(str(ref.get("sha256")))):
        raise Refused(f"the preflight's {what} {ref!r} is not a path with a sha256")
    doc, digest = load_json(Path(ref["path"]), pw)
    if digest != ref["sha256"]:
        raise Refused(f"the preflight's {what} {ref['path']} is {digest}, not {ref['sha256']}")
    if doc.get("schema") != schema:
        raise Refused(f"the preflight's {what} is {doc.get('schema')!r}, not {schema}")
    return doc


def roster_classes(v) -> dict:
    """product file name -> (slug, roster sha256), from the verifier's pinned roster; a product in two LL5D classes
    refuses."""
    raw = v.pinned(v.ROSTER, v.ROSTER_SHA, "the roster")
    out = {}
    for slug, klass in CLASSES.items():
        for name, ref in v.roster_members(raw, klass).items():
            if name in out:
                raise Refused(f"{name} is in two LL5D roster classes")
            out[name] = (slug, ref)
    return out


def job_ids(pw: Path) -> dict:
    """The three Slurm ids ll5d_login.sh recorded (the ones login_verify.sh checked in sacct): distinct, decimal."""
    ids = {}
    for step in JOBS:
        raw = read_regular(pw / f"{step}.jobid", pw).decode("ascii", "replace").strip()
        if not re.fullmatch(r"[0-9]+", raw):
            raise Refused(f"{step}.jobid holds {raw!r}, not a job id")
        ids[step] = raw
    if len(set(ids.values())) != len(JOBS):
        raise Refused("the PW's three job ids are not distinct")
    return ids


def identity_of(pw: Path, pre: dict, table: dict, ids: dict) -> dict:
    """The identity every first, main and repeat record must carry, from the PW's own preflight and first records."""
    job = obj(obj(obj(pre.get("gates")).get("debug_run")).get("job"))
    if not (job.get("pass") is True and isinstance(job.get("job"), str) and job["job"]):
        raise Refused("the preflight record has no passing debug sacct job")
    want = {k: pre.get(k) for k in IDENTITY}
    want["preflight"] = {"pass": True, "job": job["job"]}
    if want["producer_commit"] != table.get("producer_commit"):
        raise Refused("the preflight's producer_commit is not the table's")
    if want["relocation_verdict"] != "PASS":
        raise Refused(f"the preflight's relocation verdict is {want['relocation_verdict']!r}, not PASS")
    code = want["code"]
    if not (isinstance(code, dict) and code and all(isinstance(x, str) and HEX.fullmatch(x) for x in code.values())):
        raise Refused("the preflight records no code set")
    if not (isinstance(want["deploy_commit"], str) and re.fullmatch(r"[0-9a-f]{40}", want["deploy_commit"])):
        raise Refused("the preflight records no deploy commit")
    first, _ = load_json(pw / "first" / "launch-run.json", pw)
    if not (first.get("pass") == "first" and first.get("pass_all") is True):
        raise Refused("the first step's record is not a PASS")
    if first.get("slurm_job") != ids["first"]:
        raise Refused(f"the first record's slurm_job {first.get('slurm_job')!r} is not first.jobid's {ids['first']}")
    check_identity(first, want, "first")
    return want


def check_identity(rec: dict, want: dict, what: str) -> None:
    bad = sorted(k for k in want if rec.get(k) != want[k])
    if bad:
        raise Refused(f"the {what} record differs from the PW's own {bad}")


def attested(row, member: dict) -> list[str]:
    """The driver's own per-member verdict (run_ll5d_launch.run_members, member_checks): the failures, [] if none."""
    row, bad = obj(row), []
    if row.get("rc") != 0:
        bad.append(f"rc {row.get('rc')!r}")
    if row.get("verdict") != "PASS":
        bad.append(f"verdict {row.get('verdict')!r}")
    c = obj(row.get("checks"))
    if c.get("pass") is not True:
        bad.append("checks.pass is not true")
    for key in ("exact_products", "zip_members"):
        if c.get(key) is not True:
            bad.append(f"{key} is not true")
    rr = obj(c.get("rerun"))
    if not (rr.get("pass") is True and rr.get("rc") == 0 and rr.get("n_checked") == 1):
        bad.append("the driver's rerun check did not pass with one product")
    _, role, _ = member["parsed"]
    want = [*RESULT_CONTROLS, *(TRUTH_CONTROLS if role in XTRUE_ROLES else ())]
    sc = obj(c.get("side_controls"))
    if not (sc.get("pass") is True and sc.get("required") == want and sc.get("failed_or_missing") == []):
        bad.append(f"side controls are not {want}, all passing")
    return bad


def attempt_files(pw: Path, attempt: str, product: str) -> dict:
    """The (B) layout ens_capture.finish_run writes in one --out: ONE ``<stem>.done``; from its products, the product
    by name and ONE ``ensemble-union/*.union.npz``."""
    d = pw / attempt
    if d.is_symlink() or not d.is_dir():
        raise Refused(f"{attempt} is not a directory")
    markers = sorted(n for n in os.listdir(d) if n.endswith(".done") and n != ".done")
    if len(markers) != 1:
        raise Refused(f"{attempt} holds {len(markers)} done markers, not one")
    raw = read_regular(d / markers[0], pw)
    marker = json.loads(raw)
    products = obj(obj(marker).get("products"))
    if not products or not all(isinstance(x, str) and HEX.fullmatch(x) for x in products.values()):
        raise Refused(f"{attempt}: the done marker has no products map of sha256s")
    if product not in products:
        raise Refused(f"{attempt}: the done marker does not list {product}")
    sides = sorted(k for k in products if re.fullmatch(r"ensemble-union/[^/]+\.union\.npz", k))
    if len(sides) != 1:
        raise Refused(f"{attempt}: {len(sides)} side files in the done marker, not one")
    return {"done": f"{attempt}/{markers[0]}", "done_sha256": sha256_bytes(raw), "product": f"{attempt}/{product}",
            "product_sha256": products[product], "side": f"{attempt}/{sides[0]}", "side_sha256": products[sides[0]],
            "column": "-", "column_sha256": "-", "attempt": attempt}


def rerun_result(path: Path, product: str, reference: str, product_sha: str, pw: Path) -> tuple[str, list[str]]:
    """C-RERUN, re-read: (its sha256, failures)."""
    doc, digest = load_json(path, pw)
    bad = []
    rows = doc.get("rows")
    ms = obj(doc.get("member_set"))
    if (doc.get("schema") not in RERUN_SCHEMAS or doc.get("pass") is not True
            or type(doc.get("n_checked")) is not int or doc.get("n_checked") != 1):
        bad.append(f"not a passing {'/'.join(RERUN_SCHEMAS)} of one product")
    if ms.get("missing") != [] or ms.get("extra") != []:
        bad.append("its member set has a missing or extra product")
    if not (isinstance(rows, list) and len(rows) == 1 and isinstance(rows[0], dict)):
        bad.append("it has no single row")
    else:
        r = rows[0]
        if r.get("product") != product or r.get("pass") is not True:
            bad.append(f"its row is {r.get('product')!r} pass={r.get('pass')!r}, not {product} passing")
        if r.get("saved_sha256") != reference:
            bad.append("its saved sha256 is not the member's reference")
        if r.get("remade_sha256") != product_sha:
            bad.append("its remade sha256 is not the product the done marker lists")
    return digest, bad


def build(pw: Path, expect_plan_sha256: str, classes: dict) -> dict:
    pre, _ = load_json(pw / "preflight" / "preflight.json", pw)
    if not (pre.get("schema") == RUN_SCHEMA and pre.get("pass") == "preflight" and pre.get("set") == SET
            and pre.get("pass_all") is True):
        raise Refused("the preflight record is not a passing set rerun preflight")
    table = bound(pre.get("table"), "table", TABLE_SCHEMA, pw)
    plan = bound(pre.get("plan"), "plan", PLAN_SCHEMA, pw)
    if pre["plan"]["sha256"] != expect_plan_sha256:
        raise Refused(f"the preflight's plan is {pre['plan']['sha256']}, not the GO's {expect_plan_sha256}")
    npz = obj(obj(table.get("world")).get("files")).get(NPZ_FLAG)
    got = obj(obj(table.get("reads_receipted")).get(npz)).get("sha256") if isinstance(npz, str) else None
    if got != INPUT_NPZ_SHA256:             # the input table's one digest is the one this run's members read
        raise Refused(f"the table's {NPZ_FLAG} {npz!r} is receipted at {got!r}, not the LL5D input {INPUT_NPZ_SHA256}")
    per = obj(obj(plan.get("sets")).get(SET)).get("members_per_task")
    if not (isinstance(per, int) and not isinstance(per, bool) and per >= 1):
        raise Refused(f"n_tasks unknown: the plan's members_per_task for {SET} is {per!r}")
    members = [m for m in table.get("members") or [] if isinstance(m, dict) and m.get("set") == SET]
    if not members:
        raise Refused("the table has no rerun members")
    n_tasks = -(-len(members) // per)
    if obj(pre.get("plan_summary")).get("n_tasks") != n_tasks:
        raise Refused(f"the preflight's n_tasks {obj(pre.get('plan_summary')).get('n_tasks')!r} is not the plan's "
                      f"{n_tasks}")
    names = []
    for m in members:
        name, product = m.get("name"), m.get("product")
        if not (isinstance(name, str) and NAME_RE.fullmatch(name) and isinstance(product, str)
                and PRODUCT_RE.fullmatch(product) and name == product[:-4]):
            raise Refused(f"table member {name!r} / {product!r} is not a plain ll5d product")
        if product not in classes:
            raise Refused(f"{product} is in no LL5D roster class")
        ref = obj(m.get("reference_tape")).get("sha256")
        if ref != classes[product][1]:
            raise Refused(f"{product}: the table's reference {ref!r} is not the roster's")
        m["parsed"] = PRODUCT_RE.fullmatch(product).groups()
        names.append(name)
    if len(set(names)) != len(names):
        raise Refused("the table names a rerun member twice")
    ids = job_ids(pw)
    want = identity_of(pw, pre, table, ids)
    by_name = {m["name"]: m for m in members}
    out = {"rows": {s: [] for s in CLASSES}, "repeats": {s: [] for s in CLASSES}, "driver_failed": {},
           "rerun_failed": {}, "member_refused": {}, "tasks_missing": [], "witness_dropped": [],
           "n_rerun_checked": 0, "n_attested": 0, "n_witnesses": 0}
    accepted = set()
    for k in range(n_tasks):
        rec_path = pw / "main" / f"task-{k}" / "launch-run.json"
        if not os.path.lexists(rec_path):
            out["tasks_missing"].append(k)             # its members are left out: the verifier reports them missing
            continue
        rec, _ = load_json(rec_path, pw)
        if rec.get("pass") != "main" or rec.get("task") != k:
            raise Refused(f"{rec_path} is not main task {k}")
        check_identity(rec, want, f"main task {k}")
        if rec.get("array_job") != ids["main"]:
            raise Refused(f"{rec_path}: its array_job {rec.get('array_job')!r} is not main.jobid's {ids['main']}")
        if rec.get("members") != names[k * per:(k + 1) * per]:
            raise Refused(f"{rec_path}: its members are not the table's slice for task {k}")
        attempts = obj(rec.get("attempts"))
        # read 1, finding 4: the record must agree with itself, as run_ll5d_launch.run_members writes it
        if sorted(attempts) != sorted(rec["members"]) or any(obj(attempts[n]).get("member") != n for n in attempts):
            raise Refused(f"{rec_path}: its attempts are not exactly its members, each naming itself")
        driver_ok = all(obj(attempts[n]).get("rc") == 0 and obj(attempts[n]).get("verdict") == "PASS"
                        for n in rec["members"])
        if rec.get("pass_all") is not driver_ok:
            raise Refused(f"{rec_path}: pass_all {rec.get('pass_all')!r} contradicts its attempts")
        for name in rec["members"]:
            m = by_name[name]
            bad = attested(attempts.get(name), m)
            if bad:
                out["driver_failed"][m["product"]] = bad
                continue
            out["n_attested"] += 1
            try:
                row = attempt_files(pw, f"main/task-{k}/{name}", m["product"])
                rerun_sha, rbad = rerun_result(pw / "main" / f"task-{k}" / "rerun" / f"{name}.json", m["product"],
                                               classes[m["product"]][1], row["product_sha256"], pw)
            except (Refused, OSError, ValueError) as exc:
                out["member_refused"][m["product"]] = str(exc)
                continue
            out["n_rerun_checked"] += 1
            if rbad:
                out["rerun_failed"][m["product"]] = rbad
                continue
            slug = classes[m["product"]][0]
            out["rows"][slug].append({"member": m["product"], "reference_sha256": classes[m["product"]][1], **row,
                                      "rejected_attempts": "-", "rerun_sha256": rerun_sha,
                                      "rerun": f"main/task-{k}/rerun/{name}.json"})
            accepted.add(m["product"])
        rep_path = pw / "repeat" / f"task-{k}" / "launch-run.json"
        first = rec["members"][0] if rec["members"] else None
        if not os.path.lexists(rep_path):
            raise Refused(f"main task {k} has no repeat record: C-REPEAT is incomplete")
        rep, _ = load_json(rep_path, pw)
        check_identity(rep, want, f"repeat task {k}")
        m = by_name[first]
        ratt, cr = obj(rep.get("attempts")), obj(rep.get("c_repeat"))
        crow = obj(obj(cr.get("attempts")).get(first))   # run_pilot.c_repeat's row (ll5d read 2, finding 4)
        if not (rep.get("pass") == "repeat" and rep.get("task") == k and rep.get("members") == [first]
                and rep.get("pass_all") is True and cr.get("pass") is True and sorted(obj(cr.get("attempts"))) == [first]
                and crow.get("pass") is True and crow.get("jobs") == [rec.get("slurm_job"), rep.get("slurm_job")]
                and sorted(ratt) == [first] and obj(ratt[first]).get("member") == first
                and not attested(ratt[first], m) and rep.get("array_job") == ids["repeat"]):
            raise Refused(f"{rep_path} is not a passing C-REPEAT of main task {k}'s first member {first!r} "
                          f"(the repeat array {ids['repeat']}, its attempt and c_repeat rows, each passing)")
        if m["product"] not in accepted:           # the verifier refuses a witness of a member outside its manifest
            out["witness_dropped"].append(m["product"])
            continue
        row = attempt_files(pw, f"repeat/task-{k}/{first}", m["product"])
        out["repeats"][classes[m["product"]][0]].append(
            {"member": m["product"], **{c: row[c] for c in ("attempt", "done", "done_sha256", "product_sha256",
                                                             "side_sha256", "column_sha256")}})
        out["n_witnesses"] += 1
    out.update(n_members=len(members), n_tasks=n_tasks, members_per_task=per, identity=want, jobs=ids)
    return out


def tsv(schema: str, columns, rows) -> str:
    for r in rows:
        if any("\t" in str(r[c]) or "\n" in str(r[c]) for c in columns):
            raise Refused(f"a cell of {r.get('member')} holds a tab or newline")
    return f"# {schema}\n" + "".join("\t".join(map(str, line)) + "\n"
                                   for line in [columns, *([r[c] for c in columns] for r in rows)])


def write_x(path: Path, text: str) -> str:
    with path.open("x", encoding="ascii") as fh:
        fh.write(text)
    return sha256_bytes(text.encode("ascii"))


def verdict_of(b: dict, reports: dict, rcs: dict, launch_code: dict) -> tuple[str, dict]:
    codes = {json.dumps(r.get("code_sha256"), sort_keys=True) for r in reports.values() if r.get("members")}
    side_code = json.loads(codes.pop()) if len(codes) == 1 else None
    # the side files key the wrapper set by file name (ens_capture.code_digests), the launch records by repository
    # path (run_ll5d_launch.CODE_FILES): compared on the nd-unfolding/ensemble/ files both name, SHARED_REQUIRED at least
    # the files directly in nd-unfolding/ensemble/ only: the driver's fixval/ files (since 5f512095) are not side code,
    # and a subdirectory file of the same name must not stand in for the top-level one
    by_base = {p[len(ENSEMBLE_DIR):]: d for p, d in launch_code.items()
               if p.startswith(ENSEMBLE_DIR) and "/" not in p[len(ENSEMBLE_DIR):]}
    shared = sorted(set(by_base) & set(side_code or {}))
    same = {"launch_code_one_set": True,
            "side_code_uniform": all(r.get("code_uniform") is True for r in reports.values() if r.get("members"))
            and side_code is not None,
            "side_files_complete": side_code is not None and set(SIDE_REQUIRED) <= set(side_code),
            "shared_files": shared,
            "shared_files_agree": side_code is not None and set(SHARED_REQUIRED) <= set(shared)
            and all(by_base[f] == side_code[f] for f in shared)}
    same["pass"] = same["side_code_uniform"] and same["side_files_complete"] and same["shared_files_agree"]
    # read 1, finding 5: with no member in any class there is no side code to compare; that is missing evidence
    # (INCOMPLETE through n_missing), never a code disagreement
    no_side_evidence = not any(r.get("members") for r in reports.values())
    n_missing = sum(r["C-COMPLETE"]["n_missing"] for r in reports.values())
    n_failed = sum(r["C-COMPLETE"]["n_failed"] for r in reports.values())
    repeat_ok = all(r["C-REPEAT"]["pass"] for r in reports.values())
    n_wit = sum(len(r["C-REPEAT"]["witnesses"]) for r in reports.values())
    failed = (n_failed or b["driver_failed"] or b["rerun_failed"] or b["member_refused"] or b["witness_dropped"]
              or not repeat_ok
              or n_wit != b["n_witnesses"] or (not same["pass"] and not no_side_evidence)
              or any(rc not in (0, 3) for rc in rcs.values()))
    complete_ok = all(r["C-COMPLETE"]["pass"] for r in reports.values())
    if not failed and complete_ok and not n_missing and all(rc == 0 for rc in rcs.values()):
        return "PASS", same
    return ("INCOMPLETE" if not failed and n_missing else "FAIL"), same


def run(pw: Path, expect_plan_sha256: str, out: Path, v=None) -> tuple[int, dict]:
    v = v or load_verifier()
    if PW_RE.fullmatch(pw.name) is None or os.path.lexists(pw / "ENS-DEBUG-PW.json"):
        raise Refused(f"{pw.name} is not a production set rerun PW (ensemble-ll5d-rerun-<UTC>)")
    if os.path.lexists(out):
        raise Refused(f"{out} exists")
    classes = roster_classes(v)
    b = build(pw, expect_plan_sha256, classes)
    out.mkdir()
    reports, rcs, files = {}, {}, {}
    for slug, klass in CLASSES.items():
        d = out / slug
        d.mkdir()
        ms = write_x(d / "class-manifest.tsv", tsv(v.MANIFEST_SCHEMA, v.MANIFEST_COLUMNS, b["rows"][slug]))
        rs = write_x(d / "class-repeats.tsv", tsv(v.REPEATS_SCHEMA, v.REPEATS_COLUMNS, b["repeats"][slug]))
        # the (B) branch's input table (DIR-RULING-RELEASE-B-GAP-1218): exactly this manifest's members, in its order
        inputs = [{"member": r["member"], "input_npz_sha256": INPUT_NPZ_SHA256, "rerun": r["rerun"]}
                  for r in b["rows"][slug]]
        its = write_x(d / INPUTS_FILE, tsv(v.INPUTS_SCHEMA, v.INPUTS_COLUMNS, inputs))
        argv = ["--class", klass, "--manifest", str(d / "class-manifest.tsv"), "--expect-manifest-sha256", ms,
                "--root", str(pw), "--repeats", str(d / "class-repeats.tsv"), "--expect-repeats-sha256", rs,
                "--input-table", str(d / INPUTS_FILE), "--expect-input-table-sha256", its,
                "--report", str(d / "class-verify.json")]
        rcs[slug] = v.main(argv)
        if rcs[slug] == 2 or not (d / "class-verify.json").is_file():
            raise Refused(f"the class verifier refused {klass} (rc {rcs[slug]})")
        raw = read_regular(d / "class-verify.json")
        reports[slug] = json.loads(raw)
        files[slug] = {"class": klass, "manifest_sha256": ms, "repeats_sha256": rs, "inputs_sha256": its,
                       "report_sha256": sha256_bytes(raw), "rc": rcs[slug],
                       "C-COMPLETE": reports[slug]["C-COMPLETE"],
                       "C-REPEAT": {"pass": reports[slug]["C-REPEAT"]["pass"],
                                    "witnesses": len(reports[slug]["C-REPEAT"]["witnesses"]),
                                    "failed": len(reports[slug]["C-REPEAT"]["failed"])}}
    ident = b["identity"]
    verdict, same = verdict_of(b, reports, rcs, ident["code"])
    rec = {"schema": SCHEMA, "set": SET, "verdict": verdict, "table_sha256": ident["table"]["sha256"],
           "plan_sha256": ident["plan"]["sha256"], "producer_commit": ident["producer_commit"], "code": ident["code"],
           "deploy_commit": ident["deploy_commit"], "preflight_job": ident["preflight"]["job"], "pw": pw.name,
           "n_members": b["n_members"], "n_tasks": b["n_tasks"], "members_per_task": b["members_per_task"],
           "tasks_missing": b["tasks_missing"], "classes": files,
           "C-RERUN": {"n_checked": b["n_rerun_checked"], "failed": b["rerun_failed"]},
           "driver_attested": {"n_attested": b["n_attested"], "failed": b["driver_failed"]},
           "member_refused": b["member_refused"],
           "C-REPEAT": {"n_witnesses": b["n_witnesses"], "witness_dropped": b["witness_dropped"]},
           "C-SAMECODE": same, "scope_limit": SCOPE_LIMIT}
    WRITTEN.clear()
    WRITTEN.update(path=str(out / "ll5d-class.json"),
                   sha256=write_x(out / "ll5d-class.json", json.dumps(rec, indent=1, sort_keys=True) + "\n"))
    return (0 if verdict == "PASS" else 3), rec


def summary(rec: dict) -> str:
    n_ok = sum(f["C-COMPLETE"]["n_verified"] for f in rec["classes"].values())
    line = (f"ll5d class {rec['set']}: {rec['verdict']} {n_ok} of {rec['n_members']} members verified "
            f"(C-COMPLETE in {len(rec['classes'])} classes, C-RERUN {rec['C-RERUN']['n_checked']} re-read, "
            f"C-REPEAT {rec['C-REPEAT']['n_witnesses']} witnesses)")
    extra = []
    for key, what in (("tasks_missing", "tasks missing"),):
        if rec[key]:
            extra.append(f"{len(rec[key])} {what}")
    for key, what in (("driver_attested", "driver-attested failures"), ("C-RERUN", "C-RERUN failures")):
        if rec[key]["failed"]:
            extra.append(f"{len(rec[key]['failed'])} {what}")
    if rec["member_refused"]:
        extra.append(f"{len(rec['member_refused'])} members refused")
    if rec["C-REPEAT"]["witness_dropped"]:
        extra.append(f"{len(rec['C-REPEAT']['witness_dropped'])} witnesses of unaccepted members")
    if not rec["C-SAMECODE"]["pass"]:
        extra.append("C-SAMECODE fails")
    return line + (": " + ", ".join(extra) if extra else "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pw", type=Path, required=True)
    ap.add_argument("--expect-plan-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if not HEX.fullmatch(a.expect_plan_sha256):
            raise Refused("--expect-plan-sha256 is not 64 hex")
        # canonical, as run_ll5d_launch resolves the PW and records resolved table and plan paths (ll5d read 2, new
        # finding 1): a symlink ABOVE the PW is resolved here once; below it, below() still refuses every one
        if os.path.islink(a.pw):                    # ll5d read 3: the PW itself a symlink would select ANOTHER PW
            raise Refused(f"{a.pw} is a symlink")     # (verify_guard.py refuses it before resolving, too)
        rc, rec = run(Path(os.path.realpath(a.pw)), a.expect_plan_sha256, a.out)
    except (Refused, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"STOP: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    print(summary(rec))
    print(SCOPE_LIMIT)
    return rc


if __name__ == "__main__":
    sys.exit(main())
