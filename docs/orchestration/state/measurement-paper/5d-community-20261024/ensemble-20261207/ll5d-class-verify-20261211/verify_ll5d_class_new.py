#!/usr/bin/env python3
"""The LL5D set ``new`` class verdict through the release (B) verifier's DEF-135 FixFree roster mode
(DIR-GO-LL5D-SETNEW-SUBMIT-20261218 forward item, option (1): fs4-readout's class_verify_fixfree.py; this caller is
ens-build's half).

    python3 -I -B verify_ll5d_class_new.py --pw PW --expect-plan-sha256 SHA --out DIR

PW is a production PW of ll5d-launch's set ``new`` (``ensemble-ll5d-new-<UTC>``). SHA is the committed submit plan's
sha256, named in the GO. DIR must not exist; it is made absolute (the verifier's --report is DIR/null-roles/class-verify.json). The tool writes, exclusively, under DIR/null-roles/:
``class-manifest.tsv`` (``ensemble-class-manifest/2``, every row's reference_sha256, column, column_sha256 and
rerun_sha256 "-"), ``class-repeats.tsv``, the two code pins the FixFree mode compares every member with
(``code-sha256.json``: the fix validation's own run record ``code_sha256``; ``fixval-code-sha256.json``: RS5's
recorded ``fixval_code_sha256``, from the committed chain, check 2) and the verifier's ``class-verify.json``; and
DIR/ll5d-class.json (``ensemble-ll5d-class/1``). The two code pins are re-hashed after the verifier returns and must
equal the bytes this run wrote (class.code_maps_after_verifier), else refusal 2.

Set new is one roster class, ``LL5D null roles``, of the frozen ``ensemble-roster/1`` roster the table's ``new_set``
names (tables/new-roster.tsv, 3,900 rows of definition 135). Its members are reference-free (ens_ll5d_fix.FixFreeMode):
they have no saved reference, so the release roster does not list them and no rerun result exists.

It reads the driver's records and the members' done markers in PW, with the rerun caller's PW-confined reads
(verify_ll5d_class.read_regular / load_json / attempt_files). The checks:

1. RECORDS, as the rerun caller's: preflight and first PASS for set new on the preflight's table and plan (the plan
   at SHA); the task count from the plan's members_per_task, equal to the preflight's n_tasks; every main and repeat
   record carries the PW's identity and its job id (first/main/repeat.jobid); a main record's members are its slice
   of the table's set-new members, its attempts exactly those members, its pass_all exactly "every attempt rc 0
   PASS". A missing main record leaves its members out (INCOMPLETE).
2. PINS, derived from bound records, each exactly one value (the verifier then binds every member's record to them):
   the roster and input manifest from the table's ``new_set`` (repository paths and sha256s); the fix validation's
   done marker and fixval-check record from the plan's ``gates.validation_pass`` verdict (read from this checkout at
   the plan's pinned sha256) ``fix_validation``. The table's set-new members must each be a roster row of
   (135, LL5D null roles), and name no reference tape.
3. DRIVER-ATTESTED per member, read and NOT re-derived: rc 0, verdict PASS, ``checks.pass``, ``checks.pins_sha256``
   true and NO ``checks.rerun`` (ll5d-launch verify_ll5d_class.py's set-new rule), plus ``exact_products`` and the
   side controls as the rerun caller reads them. run_ll5d_launch.member_checks writes ``rerun`` and ``zip_members``
   only for a member with a saved product (sets rerun and validation), so a set-new row naming either refuses.
4. C-REPEAT: each main task with a record has ``repeat/task-K/launch-run.json``, a passing ``c_repeat`` of the task's
   FIRST member, as in the rerun caller; its witness row goes to the repeats table. The verifier's coverage keys on
   the member's node (check_witness), and a task's members share its node, so every task's witness covers it.
5. C-COMPLETE and the per-member FixFree checks: class_verify_fixfree.py, run in this process.

Verdict PASS only if every check passes; INCOMPLETE if members are missing and nothing failed; FAIL otherwise.
Exit 0 PASS; 3 INCOMPLETE or FAIL; 2 refused.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_ll5d_class as rc  # noqa: E402  the rerun caller: PW-confined reads, identity, attempt layout

ENS = HERE.parent
REPO = ENS.parents[5]
VERIFIER = ENS / "class-verifier-20261209" / "class_verify_fixfree.py"
SCHEMA = rc.SCHEMA
SET = "new"
SLUG, KLASS, DEFINITION, KIND = "null-roles", "LL5D null roles", "135", "B"
PW_RE = re.compile(r"ensemble-ll5d-new-[0-9]{8}T[0-9]{6}Z")
Refused = rc.Refused
WRITTEN: dict = {}
SCOPE_LIMIT = ("SCOPE: set new's members are reference-free (no saved reference, no C-RERUN); C-COMPLETE is against "
               "the frozen ensemble-roster/1 roster, the per-member record bindings are class_verify_fixfree.py's; "
               "C-UNION (a)/(b) and C-IDX are writer- and driver-attested, not re-derived.")


def load_verifier():
    """class_verify_fixfree by NAME, from VERIFIER's directory, so one instance of it and of the roster139 module it
    imports by name serves the run: verify_guard --mode ll5d-new imports both in its load window and records
    roster139's one admitted git launch on THAT instance (DIR-RULING-LL5DNEW-GUARD-GIT-1218). An instance from any
    other file refuses."""
    sys.path[:] = [x for x in sys.path if x != str(VERIFIER.parent)]
    sys.path.insert(0, str(VERIFIER.parent))          # first, so no earlier entry's module runs before the check
    mod = importlib.import_module("class_verify_fixfree")
    if Path(getattr(mod, "__file__", "") or "").resolve() != VERIFIER.resolve():
        raise Refused(f"class_verify_fixfree is loaded from {getattr(mod, '__file__', None)!r}, not {VERIFIER}")
    return mod


def write_x(path: Path, text: str) -> str:
    """rc.write_x (exclusive create, ascii) that leaves NO partial file: any failure in the write or the close removes
    the name this call created, so a re-run is not refused by a half-written file (fs4-readout's D01 note under
    KNOWN_ISSUES 159, 2026-12-18). Returns the sha256 of the bytes written."""
    raw = text.encode("ascii")                        # an unencodable text refuses before any file exists
    fh = path.open("x", encoding="ascii")
    try:
        with fh:
            fh.write(text)
    except BaseException:
        os.unlink(path)
        raise
    return rc.sha256_bytes(raw)


def ref_of(x, what: str) -> dict:
    """A {path, sha256} reference with a 64-hex digest."""
    if not (isinstance(x, dict) and isinstance(x.get("path"), str) and x["path"]
            and rc.HEX.fullmatch(str(x.get("sha256")))):
        raise Refused(f"{what} {x!r} is not a path with a sha256")
    return {"path": x["path"], "sha256": x["sha256"]}


def repo_file(rel: str, digest: str, what: str) -> bytes:
    """A repository-relative file of THIS checkout, read once, at ``digest``."""
    if os.path.isabs(rel) or ".." in Path(rel).parts:
        raise Refused(f"{what} {rel!r} is not a repository-relative path")
    raw = rc.read_regular(REPO / rel)
    if rc.sha256_bytes(raw) != digest:
        raise Refused(f"{what} {rel} is {rc.sha256_bytes(raw)}, not {digest}")
    return raw


def file_block(fetch_raw: bytes, rel: str, digest: str, what: str) -> bytes:
    """The ONE ``== FILE <rel>`` block of a committed fetch, at ``digest``."""
    hits = list(re.finditer(rb"^== FILE " + re.escape(rel.encode()) + rb" sha256=([0-9a-f]{64}) bytes=([0-9]+)\n",
                            fetch_raw, re.M))
    if len(hits) != 1:
        raise Refused(f"{what}: {len(hits)} FILE blocks of {rel} in the validation's fetch, not one")
    body = fetch_raw[hits[0].end():hits[0].end() + int(hits[0].group(2))]
    if len(body) != int(hits[0].group(2)):
        raise Refused(f"{what}: the fetch's {rel} block is shorter than its declared {int(hits[0].group(2))} bytes")
    if rc.sha256_bytes(body) != digest or hits[0].group(1).decode() != digest:
        raise Refused(f"{what}: the fetch's {rel} is not at {digest}")
    return body


def pins_of(table: dict, plan: dict) -> dict:
    """The roster, input manifest and fix-validation pins (check 2), and RS5's recorded fixval code map, read
    through the committed chain test_ll5d_sparse reads: the plan's validation_pass gate -> its class verdict (at its
    sha256) -> the verdict's fetch (at its sha256) -> the FILE block of the gate's fixval-check record (at its sha256)
    -> ``fixval_code_sha256``. That map is the deployed fixval/ of the validation (KNOWN_ISSUES 156: never a glob of
    a checkout at run time, which may hold more files)."""
    ns = rc.obj(table.get("new_set"))
    roster, inputs = ref_of(ns.get("roster"), "the table's new_set roster"), ref_of(ns.get("inputs"),
                                                                                    "the table's new_set inputs")
    gate = rc.obj(rc.obj(plan.get("gates")).get("validation_pass"))
    gref = ref_of(gate, "the plan's gate validation_pass")
    fv = rc.obj(gate.get("fix_validation"))
    done = ref_of(fv.get("done"), "the gate's fix validation done marker")
    fixval = ref_of(fv.get("fixval"), "the gate's fixval-check record")
    verdict = json.loads(repo_file(gref["path"], gref["sha256"], "the validation_pass verdict"))
    if not (isinstance(verdict, dict) and verdict.get("set") == "validation" and verdict.get("verdict") == "PASS"):
        raise Refused("the validation_pass verdict is not a PASS of set validation")
    fetch = ref_of(verdict.get("fetch"), "the validation verdict's fetch")
    pw = verdict.get("pw")
    if not (isinstance(pw, str) and fixval["path"].startswith(pw.rstrip("/") + "/")):
        raise Refused("the gate's fixval-check record is not inside the validation verdict's PW")
    body = file_block(repo_file(fetch["path"], fetch["sha256"], "the validation's fetch"),
                      fixval["path"][len(pw.rstrip("/")) + 1:], fixval["sha256"], "the fixval-check record")
    fmap = rc.obj(json.loads(body)).get("fixval_code_sha256")
    if not (isinstance(fmap, dict) and fmap and all(isinstance(x, str) and rc.HEX.fullmatch(x) for x in fmap.values())):
        raise Refused("the fixval-check record names no fixval_code_sha256 map")
    return {"roster": roster, "inputs": inputs, "validation": done, "validation_rerun": fixval,
            "fixval_code_sha256": fmap}


def validation_code(done: dict) -> dict:
    """CODE.json (fs4-readout, 2026-12-18, Q1 (a)): the fix validation's own run record ``code_sha256``, read on the
    scratch filesystem from the done marker at its pin, then the run record the marker lists at its listed digest.
    fix_samecode_guard required every set-new member's wrapper code to equal this map at run time."""
    path = Path(done["path"])
    if not (path.is_absolute() and ".." not in path.parts and re.fullmatch(r"ensemble-ll5d-validation-[0-9]{8}T[0-9]{6}Z",
                                                 next((q.name for q in path.parents if q.parent.name == "josephrb"), ""))):
        raise Refused(f"the fix validation's done marker {path} is not in an ensemble-ll5d-validation PW")
    raw = rc.read_regular(path)
    if rc.sha256_bytes(raw) != done["sha256"]:
        raise Refused(f"the fix validation's done marker is {rc.sha256_bytes(raw)}, not {done['sha256']}")
    marker = rc.obj(json.loads(raw))
    # ens_capture.finish_run's (B) layout, as the release verifier's layout() requires it: <stem>.done lists
    # run_record = ensemble-union/<stem>.json, keyed the same in its products (caller read 4, BLOCKER 1).
    stem = path.name[:-len(".done")] if path.name.endswith(".done") else ""
    name, products = marker.get("run_record"), rc.obj(marker.get("products"))
    if not (rc.NAME_RE.fullmatch(stem) and name == f"ensemble-union/{stem}.json"
            and rc.HEX.fullmatch(str(products.get(name)))):
        raise Refused(f"the fix validation's done marker does not list its run record as finish_run's "
                      f"ensemble-union/<stem>.json (it lists {name!r})")
    rraw = rc.read_regular(path.parent / "ensemble-union" / f"{stem}.json")
    if rc.sha256_bytes(rraw) != products[name]:
        raise Refused("the fix validation's run record is not at the digest its done marker lists")
    code = rc.obj(json.loads(rraw)).get("code_sha256")
    if not (isinstance(code, dict) and code and all(isinstance(x, str) and rc.HEX.fullmatch(x) for x in code.values())):
        raise Refused("the fix validation's run record names no code_sha256 map")
    return code


def roster_names(raw: bytes) -> dict:
    """The roster's (135, LL5D null roles) rows: product file name -> row (the form is the verifier's to refuse)."""
    lines = raw.decode("utf-8").split("\n")
    if len(lines) < 2 or lines[0] != "# ensemble-roster/1":
        raise Refused("the new_set roster is not an ensemble-roster/1 file")
    cols = lines[1].split("\t")
    out = {}
    for line in lines[2:]:
        if not line:
            continue
        row = dict(zip(cols, line.split("\t")))
        if (row.get("definition"), row.get("class")) == (DEFINITION, KLASS):
            name = f"{row.get('stem')}.npz"
            if name in out:
                raise Refused(f"the roster lists {name} twice in {KLASS}")
            out[name] = row
    if not out:
        raise Refused(f"the roster has no ({DEFINITION}, {KLASS}) rows")
    return out


def attested_new(row, member: dict) -> list[str]:
    """Check 3: the driver's per-member verdict for a set-new member."""
    row, bad = rc.obj(row), []
    if row.get("rc") != 0:
        bad.append(f"rc {row.get('rc')!r}")
    if row.get("verdict") != "PASS":
        bad.append(f"verdict {row.get('verdict')!r}")
    c = rc.obj(row.get("checks"))
    if c.get("pass") is not True:
        bad.append("checks.pass is not true")
    if c.get("pins_sha256") is not True:
        bad.append("checks.pins_sha256 is not true")
    if "rerun" in c or "zip_members" in c:     # run_ll5d_launch.member_checks: both are set rerun/validation only
        bad.append("a set-new member names a rerun or zip_members check (a saved-product check)")
    if c.get("exact_products") is not True:
        bad.append("exact_products is not true")
    _, role, _ = member["parsed"]
    want = [*rc.RESULT_CONTROLS, *(rc.TRUTH_CONTROLS if role in rc.XTRUE_ROLES else ())]
    sc = rc.obj(c.get("side_controls"))
    if not (sc.get("pass") is True and sc.get("required") == want and sc.get("failed_or_missing") == []):
        bad.append(f"side controls are not {want}, all passing")
    return bad


def build(pw: Path, expect_plan_sha256: str) -> dict:
    pre, _ = rc.load_json(pw / "preflight" / "preflight.json", pw)
    if not (pre.get("schema") == rc.RUN_SCHEMA and pre.get("pass") == "preflight" and pre.get("set") == SET
            and pre.get("pass_all") is True):
        raise Refused("the preflight record is not a passing set new preflight")
    table = rc.bound(pre.get("table"), "table", rc.TABLE_SCHEMA, pw)
    plan = rc.bound(pre.get("plan"), "plan", rc.PLAN_SCHEMA, pw)
    if pre["plan"]["sha256"] != expect_plan_sha256:
        raise Refused(f"the preflight's plan is {pre['plan']['sha256']}, not the GO's {expect_plan_sha256}")
    pins = pins_of(table, plan)
    roster = roster_names(repo_file(pins["roster"]["path"], pins["roster"]["sha256"], "the new_set roster"))
    repo_file(pins["inputs"]["path"], pins["inputs"]["sha256"], "the new_set input manifest")   # relative, in REPO, at sha
    per = rc.obj(rc.obj(plan.get("sets")).get(SET)).get("members_per_task")
    if not (isinstance(per, int) and not isinstance(per, bool) and per >= 1):
        raise Refused(f"n_tasks unknown: the plan's members_per_task for {SET} is {per!r}")
    members = [m for m in table.get("members") or [] if isinstance(m, dict) and m.get("set") == SET]
    if not members:
        raise Refused("the table has no set-new members")
    n_tasks = -(-len(members) // per)
    if rc.obj(pre.get("plan_summary")).get("n_tasks") != n_tasks:
        raise Refused(f"the preflight's n_tasks {rc.obj(pre.get('plan_summary')).get('n_tasks')!r} is not the plan's "
                      f"{n_tasks}")
    names = []
    for m in members:
        name, product = m.get("name"), m.get("product")
        if not (isinstance(name, str) and rc.NAME_RE.fullmatch(name) and isinstance(product, str)
                and rc.PRODUCT_RE.fullmatch(product) and name == product[:-4]):
            raise Refused(f"table member {name!r} / {product!r} is not a plain ll5d product")
        if product not in roster:
            raise Refused(f"{product} is not a ({DEFINITION}, {KLASS}) row of the new_set roster")
        if m.get("reference_tape") is not None:
            raise Refused(f"{product}: a set-new member names a reference tape")
        m["parsed"] = rc.PRODUCT_RE.fullmatch(product).groups()
        names.append(name)
    if len(set(names)) != len(names):
        raise Refused("the table names a set-new member twice")
    ids = rc.job_ids(pw)
    want = rc.identity_of(pw, pre, table, ids)
    by_name = {m["name"]: m for m in members}
    out = {"rows": [], "repeats": [], "driver_failed": {}, "member_refused": {}, "tasks_missing": [],
           "witness_dropped": [], "n_attested": 0, "n_witnesses": 0}
    accepted = set()
    for k in range(n_tasks):
        rec_path = pw / "main" / f"task-{k}" / "launch-run.json"
        if not os.path.lexists(rec_path):
            out["tasks_missing"].append(k)
            continue
        rec, _ = rc.load_json(rec_path, pw)
        if rec.get("pass") != "main" or rec.get("task") != k:
            raise Refused(f"{rec_path} is not main task {k}")
        rc.check_identity(rec, want, f"main task {k}")
        if rec.get("array_job") != ids["main"]:
            raise Refused(f"{rec_path}: its array_job {rec.get('array_job')!r} is not main.jobid's {ids['main']}")
        if rec.get("members") != names[k * per:(k + 1) * per]:
            raise Refused(f"{rec_path}: its members are not the table's slice for task {k}")
        attempts = rc.obj(rec.get("attempts"))
        if sorted(attempts) != sorted(rec["members"]) or any(rc.obj(attempts[n]).get("member") != n for n in attempts):
            raise Refused(f"{rec_path}: its attempts are not exactly its members, each naming itself")
        driver_ok = all(rc.obj(attempts[n]).get("rc") == 0 and rc.obj(attempts[n]).get("verdict") == "PASS"
                        for n in rec["members"])
        if rec.get("pass_all") is not driver_ok:
            raise Refused(f"{rec_path}: pass_all {rec.get('pass_all')!r} contradicts its attempts")
        for name in rec["members"]:
            m = by_name[name]
            bad = attested_new(attempts.get(name), m)
            if bad:
                out["driver_failed"][m["product"]] = bad
                continue
            out["n_attested"] += 1
            try:
                row = rc.attempt_files(pw, f"main/task-{k}/{name}", m["product"])
            except (Refused, OSError, ValueError) as exc:
                out["member_refused"][m["product"]] = str(exc)
                continue
            out["rows"].append({"member": m["product"], "reference_sha256": "-", **row,
                                "rejected_attempts": "-", "rerun_sha256": "-"})
            accepted.add(m["product"])
        rep_path = pw / "repeat" / f"task-{k}" / "launch-run.json"
        first = rec["members"][0] if rec["members"] else None
        if not os.path.lexists(rep_path):
            raise Refused(f"main task {k} has no repeat record: C-REPEAT is incomplete")
        rep, _ = rc.load_json(rep_path, pw)
        rc.check_identity(rep, want, f"repeat task {k}")
        m = by_name[first]
        ratt, cr = rc.obj(rep.get("attempts")), rc.obj(rep.get("c_repeat"))
        crow = rc.obj(rc.obj(cr.get("attempts")).get(first))
        if not (rep.get("pass") == "repeat" and rep.get("task") == k and rep.get("members") == [first]
                and rep.get("pass_all") is True and cr.get("pass") is True and sorted(rc.obj(cr.get("attempts"))) == [first]
                and crow.get("pass") is True and crow.get("jobs") == [rec.get("slurm_job"), rep.get("slurm_job")]
                and sorted(ratt) == [first] and rc.obj(ratt[first]).get("member") == first
                and not attested_new(ratt[first], m) and rep.get("array_job") == ids["repeat"]):
            raise Refused(f"{rep_path} is not a passing C-REPEAT of main task {k}'s first member {first!r} "
                          f"(the repeat array {ids['repeat']}, its attempt and c_repeat rows, each passing)")
        if m["product"] not in accepted:
            out["witness_dropped"].append(m["product"])
            continue
        row = rc.attempt_files(pw, f"repeat/task-{k}/{first}", m["product"])
        out["repeats"].append({"member": m["product"], **{c: row[c] for c in (
            "attempt", "done", "done_sha256", "product_sha256", "side_sha256", "column_sha256")}})
        out["n_witnesses"] += 1
    out.update(n_members=len(members), n_tasks=n_tasks, members_per_task=per, identity=want, jobs=ids, pins=pins)
    return out


def verdict_of(b: dict, report: dict, code_rc: int) -> str:
    """A class-wide C-SAMECODE error (``code_error``, which FixFree does not count in n_failed) is a failure once any
    member is verified; with none verified there is no side code to compare, so it leaves INCOMPLETE (caller read 1).
    PASS also needs the report's census to agree with the caller's: no task missing, and every table member verified
    with the roster census the same count (caller read 4)."""
    cc, cr = report["C-COMPLETE"], report["C-REPEAT"]
    failed = (cc["n_failed"] or b["driver_failed"] or b["member_refused"] or b["witness_dropped"]
              or not cr["pass"] or len(cr["witnesses"]) != b["n_witnesses"] or code_rc not in (0, 3)
              or ("code_error" in report and cc["n_verified"]))
    if (not failed and cc["pass"] and not cc["n_missing"] and code_rc == 0 and not b["tasks_missing"]
            and cc["n_verified"] == b["n_members"] == cc["n_roster"]):
        return "PASS"
    return "INCOMPLETE" if not failed and cc["n_missing"] else "FAIL"


def run(pw: Path, expect_plan_sha256: str, out: Path, v=None, code_of=None) -> tuple[int, dict]:
    v = v or load_verifier()
    if PW_RE.fullmatch(pw.name) is None or os.path.lexists(pw / "ENS-DEBUG-PW.json"):
        raise Refused(f"{pw.name} is not a production set new PW (ensemble-ll5d-new-<UTC>)")
    if not out.is_absolute():
        raise Refused(f"{out} is not an absolute path (the verifier's --report and verify_guard's VDIR/out admission "
                      "take absolute paths)")
    if os.path.lexists(out):
        raise Refused(f"{out} exists")
    b = build(pw, expect_plan_sha256)
    p = b["pins"]
    wcode = (code_of or validation_code)(p["validation"])
    out.mkdir()
    d = out / SLUG
    d.mkdir()
    code, fixval = d / "code-sha256.json", d / "fixval-code-sha256.json"
    p["code_json_sha256"] = write_x(code, json.dumps(wcode, indent=1, sort_keys=True) + "\n")
    p["fixval_json_sha256"] = write_x(fixval, json.dumps(p["fixval_code_sha256"], indent=1, sort_keys=True) + "\n")
    ev = v.v        # class_verify_fixfree's tables are the release verifier's (its ``v = r.v``): their forms are its
    ms = write_x(d / "class-manifest.tsv", rc.tsv(ev.MANIFEST_SCHEMA, ev.MANIFEST_COLUMNS, b["rows"]))
    rs = write_x(d / "class-repeats.tsv", rc.tsv(ev.REPEATS_SCHEMA, ev.REPEATS_COLUMNS, b["repeats"]))
    argv = ["--kind", KIND, "--class", KLASS, "--definition", DEFINITION,
            "--manifest", str(d / "class-manifest.tsv"), "--expect-manifest-sha256", ms, "--root", str(pw),
            "--roster", str(REPO / p["roster"]["path"]), "--expect-roster-sha256", p["roster"]["sha256"],
            "--input-manifest", str(REPO / p["inputs"]["path"]), "--expect-input-manifest-sha256", p["inputs"]["sha256"],
            "--expect-validation-sha256", p["validation"]["sha256"],
            "--expect-validation-rerun-sha256", p["validation_rerun"]["sha256"],
            "--expect-code-sha256", str(code), "--expect-fixval-code-sha256", str(fixval),
            "--repeats", str(d / "class-repeats.tsv"), "--expect-repeats-sha256", rs,
            "--report", str(d / "class-verify.json")]
    code_rc = v.main(argv)
    if code_rc == 2 or not (d / "class-verify.json").is_file():
        raise Refused(f"the class verifier refused {KLASS} (rc {code_rc})")
    after = {}          # the code maps FixFree read, bound on both sides of its call (caller read 1 #3, fs4-readout)
    for key, path in (("code_json_sha256", code), ("fixval_json_sha256", fixval)):
        after[key] = rc.sha256_bytes(rc.read_regular(path))
        if after[key] != p[key]:
            raise Refused(f"{path.name} is {after[key]} after the class verifier ran, not the {p[key]} this run wrote")
    raw = rc.read_regular(d / "class-verify.json")
    report = json.loads(raw)
    verdict = verdict_of(b, report, code_rc)
    ident = b["identity"]
    rec = {"schema": SCHEMA, "set": SET, "verdict": verdict, "table_sha256": ident["table"]["sha256"],
           "plan_sha256": ident["plan"]["sha256"], "producer_commit": ident["producer_commit"], "code": ident["code"],
           "deploy_commit": ident["deploy_commit"], "preflight_job": ident["preflight"]["job"], "pw": pw.name,
           "n_members": b["n_members"], "n_tasks": b["n_tasks"], "members_per_task": b["members_per_task"],
           "tasks_missing": b["tasks_missing"], "pins": p,
           "class": {"class": KLASS, "manifest_sha256": ms, "repeats_sha256": rs, "report_sha256": rc.sha256_bytes(raw),
                     "code_maps_after_verifier": after, "rc": code_rc, "C-COMPLETE": report["C-COMPLETE"],
                     "C-REPEAT": {"pass": report["C-REPEAT"]["pass"], "witnesses": len(report["C-REPEAT"]["witnesses"]),
                                  "failed": len(report["C-REPEAT"]["failed"])}},
           "driver_attested": {"n_attested": b["n_attested"], "failed": b["driver_failed"]},
           "member_refused": b["member_refused"],
           "C-REPEAT": {"n_witnesses": b["n_witnesses"], "witness_dropped": b["witness_dropped"]},
           "scope_limit": SCOPE_LIMIT}
    WRITTEN.clear()
    WRITTEN.update(path=str(out / "ll5d-class.json"),
                   sha256=write_x(out / "ll5d-class.json", json.dumps(rec, indent=1, sort_keys=True) + "\n"))
    return (0 if verdict == "PASS" else 3), rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pw", type=Path, required=True)
    ap.add_argument("--expect-plan-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if os.path.islink(a.pw):                      # as the rerun CLI: a symlinked PW would select ANOTHER PW
            raise Refused(f"{a.pw} is a symlink")
        code, rec = run(a.pw.resolve(), a.expect_plan_sha256, Path(os.path.abspath(a.out)))
    except (Refused, OSError, ValueError) as exc:
        print(f"REFUSED: {exc}")
        return 2
    cc = rec["class"]["C-COMPLETE"]
    print(f"ll5d class new: {rec['verdict']} {cc.get('n_verified')} of {rec['n_members']} members verified "
          f"(C-REPEAT {rec['C-REPEAT']['n_witnesses']} witnesses)")
    return code


if __name__ == "__main__":
    sys.exit(main())
