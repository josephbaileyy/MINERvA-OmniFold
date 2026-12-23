#!/usr/bin/env python3
"""The class verifier's F0 gate consumer: the release (B) verdict of "closure and coverage (F0, 8,545)", taking the F0
pre-verdict gate's result (eav139's ``f0-20261213/gates/f0_preverdict.py``) by its receipt's digest and per-member
digests, never re-deriving or ignoring it (F0 pre-verdict read 1, finding 16; the director's ruling 2, 2026-12-19;
DIR-RULING-F0-VERDICT-SCOPE-1219).

    python3 -I -B class_verify_f0.py --scope rows --class "closure and coverage (F0, 8,545)" \\
        --manifest M.tsv --expect-manifest-sha256 SHA --root PW \\
        --input-table I.tsv --expect-input-table-sha256 SHA \\
        --gate OUT.txt --expect-gate-sha256 SHA --expect-gate-code-sha256 SHA \\
        --gate-fetch FETCH_S.OUT --gate-submit SUBMIT_S.OUT --gate-anchor ANCHOR_S.OUT \\
        --f0-members f0-members.json --expect-f0-members-sha256 SHA \\
        --expect-code-sha256 CODE.json [--repeats R.tsv --expect-repeats-sha256 SHA] --report OUT.json

``--gate``, ``--expect-gate-sha256``, ``--expect-gate-code-sha256``, ``--gate-fetch``, ``--gate-submit`` and
``--gate-anchor`` repeat together, one set per gate receipt. ensemble_class_verify.py is unchanged; this module imports it and runs, per
member, its check_member, bind_b and check_rejected, then the one-run check, c_repeat (with bind_b on witnesses) and
the code set, exactly as its verify() does. What it adds:

- G0. ``--class`` must be F0_CLASS, a (B) class of the declaration. ``--scope`` is ``rows`` or ``full``.
- G1, a gate receipt (C-GATE-RESULT). Read at ``--expect-gate-sha256``, UTF-8, LF only, newline-terminated. Its LAST
  line fullmatches ``GATE-RESULT code=<64 hex> fetch=<64 hex> submit=<64 hex> anchor=<64 hex> bind=<64 hex>
  verdict=PASS``; code= is ``--expect-gate-code-sha256``; fetch=, submit= and anchor= are the sha256 of the
  ``--gate-fetch``, ``--gate-submit`` and ``--gate-anchor`` files this run reads (anchor=: the gate's second pinned
  fetch receipt, whose MANIFEST rows the bound digests equal; eav139's notice of 2026-12-19). Its BIND lines are one contiguous block, each fullmatching
  ``BIND <m> product=<v> side=<v> record=<v> done=<v> sums=<v> rerun=<v> tsv=<v>`` (``<v>`` 64 hex or "-"), in
  strictly increasing <m> order; bind= is the sha256 of those lines, each with its "\\n", recomputed here. No other
  line starts with "BIND". Around the block are the gate's own lines (f0_preverdict.py run(), as first read at
  commit 58b31a9e; the caller pins code=): just before it ``PASS C-BIND-CLASS run : <n>/<n> roster members PASS C-BIND``; between it and
  GATE-RESULT exactly one ``MEMBER <m> PASS (<k>/<k> criteria)`` (<k> > 0) per BIND <m>, in the same order, then
  ``FAILED criteria: none`` and ``VERDICT PASS (<n>/<n> members; R-FETCH, R-ROSTER, R-DEPLOY, R-RUNREC,
  C-BIND-CLASS)``, with <n> the number of BIND lines. A receipt that fails any of this is REFUSED: no verdict from a
  FAIL, another gate revision or edited lines.
- G2, the scope. The BIND sets of all receipts must be disjoint (REFUSED otherwise). Every BIND <m> must name
  ``<m>.npz``, a release roster member of F0_CLASS. ``rows``: the roster is the BIND union, each member at its
  release reference; ``--f0-members`` (required, pinned) must list each one as product ``<m>.npz`` at the same
  reference, and gives the rows printed. ``full``: the roster is the release roster's whole class, and a BIND union
  short of it is REFUSED (C-COMPLETE); ``--f0-members`` is not taken.
- G3, per member (C-GATE). After the release checks pass, with <m> the member's stem: the manifest's product is
  ``out-gpu-<m>/<m>.npz`` (the release (B) check already holds the product directly in its done marker's directory,
  so that is ``out-gpu-<m>`` too) and the input table's rerun is ``rerun-gpu-<m>.json``. The side file's name is not
  checked again: its bytes are bound by digest below. The gate's product, side, done, sums, record and rerun
  digests equal, field by field, the digests of the bytes the release checks opened (product_sha256, side_sha256,
  done_sha256, the marker's sha256sums_sha256, its run record's listed digest, rerun_sha256). A "-" in any of these
  six fails. tsv= is NOT consumed: it digests the gate's own one-row rerun-check manifest, not this class manifest.
  A member failing C-GATE is a failed member. C-GATE passes only if EVERY manifest member was held to the gate:
  a member the release checks fail never reached C-GATE, so it is not counted as held.
- G4, the verdict. ``full``: the release report (``ensemble-class-verify/1``, mode f0-gate-full) and its exit codes,
  0 only with C-COMPLETE, C-REPEAT and C-GATE all passing. ``rows``: an ``ensemble-class-verify-scoped/1`` report
  (mode f0-gate-rows) whose completeness key is ``C-COMPLETE-SCOPED``, never ``C-COMPLETE``, and whose printed token
  is ``SCOPED_PASS``, never a bare PASS (ruling (a)); exit 0 means the scope passed, never the class. Any claim from
  it says "rows 1-4 (222 of 8,545)", never "the F0 class" (ruling (c)).
- G5, C-SAMECODE per (writer, role) (DIR-RULING-F0-SAMECODE-1220 (a), DIR-RULING-F0-ROLE-1220;
  ENSEMBLE-DECLARATION.md :153, :662: a passing validation of the same class AND role). It replaces verify()'s
  one-set rule, which no scope spanning more than one writer can pass (F0 R2, job 63539428: rows 1-4 span
  s5p_nullexp, s5n_pseudo and pvl_unfold). The members are grouped by their run record's writer and role (ens_capture
  RunMode.record()'s ``role``; F0 rows 1-4: pseudo, expectation, closure; rows 5-6: null). The role is read here from
  the run record at the digest check_member bound (``run_role``), not added to ensemble_class_verify's entry.
  (i) Every file name has ONE digest across ALL members, so a shared module is one blob everywhere and a writer's own
  module one blob in all its members. (ii) Each (writer, role)'s members record one code set. (iii)
  ``--expect-code-sha256`` is a JSON object writer -> {role -> {file -> sha256}}, that (writer, role)'s PASSING 135
  validation (DIR-RULING-F0-SAMECODE-REF-1220: the validation's own records, no substitution); each (writer, role) in
  the scope must have an entry, and its code set must equal it file for file: a validation of the writer in another
  role does not stand in. Without the option, C-SAMECODE cannot pass. Any failure is the report's ``code_error``, so
  C-COMPLETE(-SCOPED) fails (exit 3). ``code_sha256`` in the report is the writer -> role map of the sets the members
  record, and each member's entry carries its ``role``. ensemble_class_verify.verify() keeps its own rule.
- C-REPEAT's print (DIR, tier3's finding, 2026-12-20): with no reference-free member and no ``--repeats``, it reads
  ``C-REPEAT N/A (0 reference-free members; reproduction members are witnessed by C-BIND)``; the verdict is
  unchanged (c_repeat passes there, as before).
- Exit codes: 0 as above, 2 REFUSED, 3 INCOMPLETE or a C-REPEAT FAIL. ``--report`` is created exclusively and a
  failure at any step, close included, unlinks it (KNOWN_ISSUES 159's writer, which verify_guard admits).

MEASURES, when run: the class's packaged records under the caller's pins, held to the gate's committed per-member
digests. CANNOT AUTHORIZE anything, and cannot authenticate a record regenerated with every digest recomputed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import zipfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ensemble_class_verify as v  # noqa: E402

Refused, Incomplete = v.Refused, v.Incomplete
F0_CLASS = "closure and coverage (F0, 8,545)"
POOL = "gpu"                                                     # f0_preverdict.POOL
NAME = r"[A-Za-z0-9_.-]+"                                        # f0_preverdict.NAME
VALUE = r"(?:[0-9a-f]{64}|-)"
FIELDS = ("product", "side", "record", "done", "sums", "rerun", "tsv")
CONSUMED = ("product", "side", "record", "done", "sums", "rerun")
# The release tuple holds zlib.error (bad deflate data inside a ZIP member) and RecursionError (deeply nested JSON)
# since KNOWN_ISSUES 170's fix: they fail the member instead of escaping as a traceback (read 1, MINOR 1).
MEMBER_ERRORS = v.MEMBER_ERRORS
MEMBER = re.compile(rf"MEMBER ({NAME}) (PASS|FAIL) \((\d+)/(\d+) criteria\)")    # f0_preverdict run()
GATE_RESULT = re.compile(r"GATE-RESULT code=([0-9a-f]{64}) fetch=([0-9a-f]{64}) submit=([0-9a-f]{64}) "
                         r"anchor=([0-9a-f]{64}) bind=([0-9a-f]{64}) verdict=(PASS|FAIL)")
BIND = re.compile(rf"BIND ({NAME}) " + " ".join(f"{k}=({VALUE})" for k in FIELDS))
SCOPED_SCHEMA = "ensemble-class-verify-scoped/1"
SCOPED_TOKEN = {True: "SCOPED_PASS", False: "SCOPED_INCOMPLETE"}
REPEAT_NA = "C-REPEAT N/A (0 reference-free members; reproduction members are witnessed by C-BIND)"


def publish_report(path, text):
    """KNOWN_ISSUES 159's writer, in the form verify_guard admits: ``path`` is created exclusively (an existing
    report, or one that appeared after main's check, is never replaced), and the write, flush, fsync and close run
    INSIDE the handler, so any failure unlinks the report this call created and re-raises."""
    path = Path(path)
    fh = open(path, "x")
    try:
        with fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
    except BaseException:
        os.unlink(path)
        raise


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_gate(path, digest, code, fetch, submit, anchor):
    """G1: one gate receipt -> (summary, {m: {field: value}})."""
    raw = v.pinned(path, digest, "the gate receipt")
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise Refused(f"the gate receipt {path} is not LF-terminated text")
    lines = raw.decode("utf-8").split("\n")[:-1]
    g = GATE_RESULT.fullmatch(lines[-1]) if lines else None
    if g is None:
        raise Refused(f"the gate receipt {path}'s last line is not GATE-RESULT code= fetch= submit= anchor= bind= "
                      f"verdict=")
    got = dict(zip(("code", "fetch", "submit", "anchor", "bind", "verdict"), g.groups()))
    if got["verdict"] != "PASS":
        raise Refused(f"the gate receipt {path} says verdict={got['verdict']}: no class verdict without a gate PASS")
    if got["code"] != code:
        raise Refused(f"the gate receipt {path} was made by gate code {got['code']}, not --expect-gate-code-sha256 "
                      f"{code}")
    for key, p in (("fetch", fetch), ("submit", submit), ("anchor", anchor)):
        have = sha256_file(p)
        if got[key] != have:
            raise Refused(f"the gate receipt {path} names {key}={got[key]}, but {p} is {have}")
    starts = [i for i, ln in enumerate(lines[:-1]) if ln.startswith("BIND")]
    if not starts or starts != list(range(starts[0], starts[-1] + 1)):
        raise Refused(f"the gate receipt {path}'s BIND lines are not one block")
    block = lines[starts[0]:starts[-1] + 1]
    binds, last = {}, None
    for ln in block:
        b = BIND.fullmatch(ln)
        if b is None:
            raise Refused(f"the gate receipt {path} has a BIND line outside the grammar: {ln[:80]!r}")
        m = b.group(1)
        if last is not None and m <= last:
            raise Refused(f"the gate receipt {path}'s BIND lines are not in strictly increasing member order at {m}")
        last = m
        binds[m] = dict(zip(FIELDS, b.groups()[1:]))
    have = hashlib.sha256("".join(f"{ln}\n" for ln in block).encode()).hexdigest()
    if have != got["bind"]:
        raise Refused(f"the gate receipt {path}'s BIND lines hash to {have}, not its bind={got['bind']}")
    n = len(binds)
    if starts[0] == 0 or lines[starts[0] - 1] != f"PASS C-BIND-CLASS run : {n}/{n} roster members PASS C-BIND":
        raise Refused(f"the gate receipt {path}'s BIND block does not follow PASS C-BIND-CLASS for its {n} members")
    tail = lines[starts[-1] + 1:-1]
    if len(tail) != n + 2:
        raise Refused(f"the gate receipt {path} has {len(tail)} line(s) between its BIND block and GATE-RESULT, "
                      f"not {n} MEMBER lines, FAILED criteria and VERDICT")
    for m, ln in zip(binds, tail):
        x = MEMBER.fullmatch(ln)
        if x is None or x.group(1) != m or x.group(2) != "PASS" or x.group(3) != x.group(4) or int(x.group(3)) == 0:
            raise Refused(f"the gate receipt {path}'s MEMBER line for {m} is not MEMBER {m} PASS (k/k criteria): "
                          f"{ln[:80]!r}")
    if tail[n] != "FAILED criteria: none":
        raise Refused(f"the gate receipt {path} says {tail[n][:80]!r}, not FAILED criteria: none")
    if tail[n + 1] != f"VERDICT PASS ({n}/{n} members; R-FETCH, R-ROSTER, R-DEPLOY, R-RUNREC, C-BIND-CLASS)":
        raise Refused(f"the gate receipt {path}'s VERDICT line is not a PASS of its {n} members: {tail[n + 1][:80]!r}")
    summary = {"path": str(path), "sha256": digest, "code": got["code"], "fetch": got["fetch"],
               "submit": got["submit"], "anchor": got["anchor"], "bind": got["bind"], "n_bind": len(binds)}
    return summary, binds


def gates(a):
    """G1 for every receipt, then G2's disjointness."""
    sets = (a.gate, a.expect_gate_sha256, a.expect_gate_code_sha256, a.gate_fetch, a.gate_submit, a.gate_anchor)
    if not a.gate or len({len(s or ()) for s in sets}) != 1:
        raise Refused("--gate, --expect-gate-sha256, --expect-gate-code-sha256, --gate-fetch, --gate-submit and "
                      "--gate-anchor repeat together, at least once")
    for pins in (a.expect_gate_sha256, a.expect_gate_code_sha256):
        bad = [p for p in pins if not v.HEX64.fullmatch(p)]
        if bad:
            raise Refused(f"a gate pin is not 64 hex: {bad[0]!r}")
    summaries, binds = [], {}
    for args in zip(*sets):
        summary, got = read_gate(*args)
        both = sorted(set(got) & set(binds))
        if both:
            raise Refused(f"gate receipts overlap: {len(both)} member(s) are bound twice, e.g. {both[:5]}")
        summaries.append(summary)
        binds.update(got)
    return summaries, binds


def rows_label(rows):
    """[1, 2, 3, 4] -> "1-4"; [1, 2, 4] -> "1-2,4"."""
    out, run = [], []
    for n in sorted(set(rows)):
        if run and n == run[-1] + 1:
            run.append(n)
            continue
        if run:
            out.append(f"{run[0]}-{run[-1]}" if len(run) > 1 else f"{run[0]}")
        run = [n]
    if run:
        out.append(f"{run[0]}-{run[-1]}" if len(run) > 1 else f"{run[0]}")
    return ",".join(out)


def scope_roster(a, binds, release):
    """G2: the roster this run checks (member -> reference) and, for ``rows``, the rows it covers."""
    names = {f"{m}.npz": m for m in binds}
    outside = sorted(n for n in names if n not in release)
    if outside:
        raise Refused(f"{len(outside)} BIND member(s) are not release roster members of {F0_CLASS}: {outside[:5]}")
    if a.scope == "full":
        if a.f0_members is not None or a.expect_f0_members_sha256 is not None:
            raise Refused("--f0-members is for --scope rows")
        short = sorted(set(release) - set(names))
        if short:
            raise Refused(f"--scope full: the gate receipts bind {len(names)} of the class's {len(release)} roster "
                          f"members; {len(short)} have no BIND line (C-COMPLETE), e.g. {short[:5]}")
        return dict(release), None
    if a.f0_members is None or a.expect_f0_members_sha256 is None:
        raise Refused("--scope rows needs --f0-members and --expect-f0-members-sha256")
    table = json.loads(v.pinned(a.f0_members, a.expect_f0_members_sha256, "the F0 members table"))
    listed = {}
    for x in table.get("members") or () if isinstance(table, dict) else ():
        if isinstance(x, dict) and isinstance(x.get("name"), str):
            listed.setdefault(x["name"], []).append(x)
    rows = []
    for name, m in sorted(names.items()):
        got = listed.get(m) or []
        ref = (got[0].get("reference") or {}).get("sha256") if len(got) == 1 and isinstance(got[0], dict) else None
        if len(got) != 1 or got[0].get("product") != name or ref != release[name] or type(got[0].get("row")) is not int:
            raise Refused(f"the F0 members table does not list {m} once as {name} at its release reference with a row")
        rows.append(got[0]["row"])
    return {n: release[n] for n in names}, rows


def claim(scope):
    """Ruling (c): the scoped claim, e.g. "rows 1-4 (222 of 8,545)"."""
    return f"rows {scope['rows']} ({scope['n_scope']:,} of {scope['n_class']:,})"


def c_gate(root, row, entry, result, bind):
    """G3 for one member that passed the release checks."""
    member = row["member"]
    m = member[:-len(".npz")]
    if bind is None:
        raise Incomplete(f"no gate BIND line names {m}")
    want = f"out-{POOL}-{m}/{member}"                # R-MANIFEST's product; its directory is then the marker's
    if row["product"] != want:
        raise Incomplete(f"the manifest's product is {row['product']}, not the gate's {want}")
    if entry["rerun"] != f"rerun-{POOL}-{m}.json":
        raise Incomplete(f"the input table's rerun is {entry['rerun']}, not the gate's rerun-{POOL}-{m}.json")
    done = v.strict_json(v.load_hashed(root, row["done"], row["done_sha256"], "the done marker"), "the done marker")
    have = {"product": row["product_sha256"], "side": row["side_sha256"], "done": row["done_sha256"],
            "sums": done.get("sha256sums_sha256"), "record": result["run_record_sha256"], "rerun": row["rerun_sha256"]}
    for k in CONSUMED:
        if bind[k] == "-":
            raise Incomplete(f"the gate's BIND line of {m} has no {k} digest (-)")
        if bind[k] != have[k]:
            raise Incomplete(f"C-GATE: the gate bound {m}'s {k} at {bind[k]}, but this run read {have[k]}")


def run_role(root, row, result):
    """The member's role, from its run record (ens_capture RunMode.record()'s ``role``), read at the digest
    check_member bound (``run_record_sha256``) under finish_run's layout, which check_member checked
    (``<attempt>/ensemble-union/<stem>.json``). None when the record names none; samecode() refuses it."""
    name = v.plain(row["done"]).rsplit("/", 1)[-1]
    rel = f"{v.B_SIDE_DIR}/{name[:-len('.done')]}.json"
    rel = f"{result['attempt']}/{rel}" if result["attempt"] else rel
    run = v.strict_json(v.load_hashed(root, rel, result["run_record_sha256"], "the run record"), "the run record")
    return run.get("role")


def samecode(members: dict, expect):
    """C-SAMECODE per (writer, role) (G5): returns (the writer -> role code sets, uniform, error or None)."""
    if not members:
        return None, False, None
    by_group, digests = {}, {}
    for name, m in sorted(members.items()):
        w, role = m.get("writer"), m.get("role")
        if not isinstance(w, str) or not w:
            return None, False, (f"member {name} records no writer: the check is per writer and role "
                                 f"(C-SAMECODE)")
        if not isinstance(role, str) or not role:
            return None, False, (f"member {name}'s run record names no role: the check is per writer and role "
                                 f"(C-SAMECODE)")
        by_group.setdefault((w, role), set()).add(json.dumps(m["code_sha256"], sort_keys=True))
        for path, d in m["code_sha256"].items():
            digests.setdefault(path, set()).add(d)
    code = {}
    for (w, role), sets in sorted(by_group.items()):
        if len(sets) == 1:
            code.setdefault(w, {})[role] = json.loads(next(iter(sets)))
    split = sorted(path for path, ds in digests.items() if len(ds) > 1)
    if split:
        return code, False, (f"file(s) {split} have more than one digest across the members: a shared module must be "
                             f"one blob in every member, a writer's own module one blob in all its members (C-SAMECODE)")
    many = sorted(f"{w}/{role}" for (w, role), sets in by_group.items() if len(sets) > 1)
    if many:
        return code, False, f"(writer, role) {many}: their members record more than one code set (C-SAMECODE)"
    if expect is None:
        return code, True, ("no --expect-code-sha256: C-SAMECODE needs each (writer, role)'s PASSING 135 validation "
                            "code set (ENSEMBLE-DECLARATION.md :153)")
    groups = sorted(by_group)
    absent = [f"{w}/{role}" for w, role in groups if role not in expect.get(w, {})]
    if absent:
        return code, True, f"--expect-code-sha256 names no validation for (writer, role) {absent} (C-SAMECODE)"
    off = {f"{w}/{role}": sorted(k for k in set(code[w][role]) | set(expect[w][role])
                                 if code[w][role].get(k) != expect[w][role].get(k))
           for w, role in groups if code[w][role] != expect[w][role]}
    if off:
        return code, True, (f"the code set of (writer, role) {sorted(off)} is not that (writer, role)'s validation's "
                            f"(--expect-code-sha256), files differing: {off} (C-SAMECODE)")
    return code, True, None


def verify(a):
    if a.klass != F0_CLASS or v.KIND.get(a.klass) != "B":
        raise Refused(f"this consumer verifies {F0_CLASS!r} ((B) in the declaration) only, not {a.klass!r}")
    if a.scope not in ("rows", "full"):
        raise Refused(f"--scope is rows or full, not {a.scope!r}")
    summaries, binds = gates(a)
    release = v.roster_members(v.pinned(v.ROSTER, v.ROSTER_SHA, "the release roster"), a.klass)
    members, rows_cov = scope_roster(a, binds, release)
    rows = v.manifest_rows(v.pinned(a.manifest, a.expect_manifest_sha256, "the manifest"), "B")
    outside = sorted(n for n in rows if members.get(n) != rows[n]["reference_sha256"])
    if outside:
        raise Refused(f"{len(outside)} manifest member(s) are not members of this run's roster at their reference "
                      f"sha256 (C-COMPLETE refuses them): {outside[:5]}")
    expect_code = None
    if a.expect_code_sha256 is not None:
        expect_code = json.loads(Path(a.expect_code_sha256).read_text())
        if not isinstance(expect_code, dict) or not expect_code or not all(
                isinstance(w, str) and w and isinstance(roles, dict) and roles and all(
                    isinstance(role, str) and role and isinstance(c, dict) and c and all(
                        isinstance(k, str) and k and isinstance(x, str) and v.HEX64.fullmatch(x)
                        for k, x in c.items())
                    for role, c in roles.items())
                for w, roles in expect_code.items()):
            raise Refused("--expect-code-sha256 is not a JSON object of writer -> {role -> {file -> sha256}} "
                          "(C-SAMECODE per writer and role)")
    if (a.repeats is None) != (a.expect_repeats_sha256 is None):
        raise Refused("--repeats and --expect-repeats-sha256 go together")
    if a.input_table is None or a.expect_input_table_sha256 is None:
        raise Refused("a (B) class needs --input-table and --expect-input-table-sha256")
    table = v.inputs_rows(v.pinned(a.input_table, a.expect_input_table_sha256, "the input table"), rows)
    root = v.Root(a.root)
    scoped = a.scope == "rows"
    report = {"schema": SCOPED_SCHEMA if scoped else "ensemble-class-verify/1", "class": a.klass, "kind": "B",
              "mode": "f0-gate-rows" if scoped else "f0-gate-full",
              "release_roster": {"path": str(v.ROSTER), "sha256": v.ROSTER_SHA, "members": len(release)},
              "roster": ({"source": "the gate's BIND members", "members": len(members)} if scoped else
                         {"path": str(v.ROSTER), "sha256": v.ROSTER_SHA, "members": len(members)}),
              "manifest": {"path": str(a.manifest), "sha256": a.expect_manifest_sha256, "rows": len(rows)},
              "input_table": {"path": str(a.input_table), "sha256": a.expect_input_table_sha256, "rows": len(table)},
              "gates": summaries, "missing": sorted(set(members) - set(rows)), "failed": {}, "members": {}}
    if scoped:
        report["scope"] = {"n_class": len(release), "n_scope": len(members), "rows": rows_label(rows_cov),
                           "f0_members": {"path": str(a.f0_members), "sha256": a.expect_f0_members_sha256}}
    cache, gate_failed, gate_ok, checked = {}, {}, set(), {}
    try:
        for name in sorted(rows):                              # 1. the release checks
            try:
                result = v.check_member(root, rows[name], "B", cache)
                v.bind_b(root, rows[name], a.klass, table[name])
                result["rejected"] = {rel: v.check_rejected(root, rel, "B") for rel in rows[name]["rejected"]}
                result["role"] = run_role(root, rows[name], result)       # G5: C-SAMECODE groups by (writer, role)
            except MEMBER_ERRORS as exc:
                report["failed"][name] = str(exc) if isinstance(exc, Incomplete) else f"{type(exc).__name__}: {exc}"
                continue
            checked[name] = result
        shared = {}                                            # 2. one run, one member (the release verifier's rule),
        for name, row in rows.items():                         #    over every release-checked member, before C-GATE
            for key in ("product_sha256", "side_sha256"):
                shared.setdefault((key, row[key]), []).append(name)
        for name, m in checked.items():
            shared.setdefault(("product_identity_sha256", m["product_identity_sha256"]), []).append(name)
        for (key, _), names in sorted(shared.items()):
            if len(set(names)) > 1:
                for name in sorted(set(names)):
                    checked.pop(name, None)
                    report["failed"].setdefault(name, f"its {key} is also member(s) {sorted(set(names) - {name})}'s")
        for name, result in checked.items():                   # 3. C-GATE on the members still held
            try:
                c_gate(root, rows[name], table[name], result, binds.get(name[:-len(".npz")]))
                gate_ok.add(name)
                report["members"][name] = result
            except MEMBER_ERRORS as exc:
                gate_failed[name] = report["failed"][name] = (
                    str(exc) if isinstance(exc, Incomplete) else f"{type(exc).__name__}: {exc}")

        def bind(rep):
            v.bind_b(root, rep, a.klass, table[rep["member"]], "the witness's run record", witness=True)
        repeat = v.c_repeat(root, a, "B", rows, report, cache, bind)
    finally:
        root.close()
    report["code_sha256"], report["code_uniform"], error = samecode(report["members"], expect_code)
    if error is not None:
        report["code_error"] = error
    report["C-REPEAT"] = repeat
    report["repeats"] = repeat["witnesses"]
    report["C-GATE"] = {"pass": not gate_failed and len(gate_ok) == len(rows) > 0,     # every manifest member held
                        "n_bound": len(gate_ok), "failed": gate_failed}
    complete = {"pass": not report["missing"] and not report["failed"] and "code_error" not in report,
                "n_roster": len(members), "n_verified": len(report["members"]),
                "n_missing": len(report["missing"]), "n_failed": len(report["failed"])}
    report["C-COMPLETE-SCOPED" if scoped else "C-COMPLETE"] = complete
    return report


def parse(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False, description=__doc__.split("\n\n")[0])
    ap.add_argument("--scope", required=True, choices=("rows", "full"))
    ap.add_argument("--class", dest="klass", required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--expect-manifest-sha256", required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--input-table", type=Path, required=True)
    ap.add_argument("--expect-input-table-sha256", required=True)
    ap.add_argument("--gate", type=Path, action="append", help="a committed f0_preverdict.py stdout receipt")
    ap.add_argument("--expect-gate-sha256", action="append")
    ap.add_argument("--expect-gate-code-sha256", action="append", help="sha256 of the f0_preverdict.py that ran")
    ap.add_argument("--gate-fetch", type=Path, action="append", help="the fetch s.out the receipt names (fetch=)")
    ap.add_argument("--gate-submit", type=Path, action="append", help="the submit s.out the receipt names (submit=)")
    ap.add_argument("--gate-anchor", type=Path, action="append", help="the anchor fetch s.out the receipt names (anchor=)")
    ap.add_argument("--f0-members", type=Path, help="--scope rows: gates/tables/f0-members.json")
    ap.add_argument("--expect-f0-members-sha256")
    ap.add_argument("--expect-code-sha256", type=Path,
                    help="JSON object writer -> {role -> {file -> sha256}}: each (writer, role)'s PASSING 135 "
                         "validation code set")
    ap.add_argument("--repeats", type=Path, help="ensemble-class-repeats/1 TSV of C-REPEAT witnesses")
    ap.add_argument("--expect-repeats-sha256")
    ap.add_argument("--report", type=Path, required=True)
    return ap.parse_args(argv)


def main(argv=None):
    a = parse(argv)
    try:
        if os.path.lexists(a.report):
            raise Refused(f"{a.report} exists")
        report = verify(a)
        publish_report(a.report, json.dumps(report, indent=1, sort_keys=True) + "\n")   # exclusive; none left on failure
    except (Refused, OSError, ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError,
            zipfile.BadZipFile, EOFError, zlib.error, RecursionError) as exc:
        print(f"REFUSED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    lines, code = verdict(a, report)
    print("\n".join(lines))
    return code


def verdict(a, report) -> tuple[list, int]:
    """The printed verdict lines and the exit code (0 or 3), from a written report."""
    rep, g = report["C-REPEAT"], report["C-GATE"]
    na = rep["n_reference_free"] == 0 and a.repeats is None          # nothing for C-REPEAT to witness: say so
    if a.scope == "rows":
        c, s = report["C-COMPLETE-SCOPED"], report["scope"]
        ok = c["pass"] and rep["pass"] and g["pass"]
        return [f"verdict={SCOPED_TOKEN[ok]} mode=f0-gate-rows n_class={s['n_class']} n_scope={s['n_scope']} "
                f"rows={s['rows']}: {claim(s)} {c['n_verified']}/"
                f"{c['n_roster']} verified, {c['n_missing']} missing, {c['n_failed']} failed ({len(g['failed'])} "
                f"C-GATE); " + (REPEAT_NA if na else f"C-REPEAT {len(rep['witnesses'])} witness(es), "
                                                      f"{len(rep['failed'])} failed")], 0 if ok else 3
    c = report["C-COMPLETE"]
    return [f"C-COMPLETE {'PASS' if c['pass'] else 'INCOMPLETE'}: {a.klass} {c['n_verified']}/{c['n_roster']} verified, "
            f"{c['n_missing']} missing, {c['n_failed']} failed",
            REPEAT_NA if na else
            f"C-REPEAT {'PASS' if rep['pass'] else 'FAIL'}: {len(rep['witnesses'])} witness(es), {len(rep['failed'])} "
            f"failed, nodes missing {rep['missing_nodes']}, writers missing {rep['missing_writers']}",
            f"C-GATE {'PASS' if g['pass'] else 'FAIL'}: {g['n_bound']} member(s) held to {len(report['gates'])} gate "
            f"receipt(s), {len(g['failed'])} failed"], 0 if c["pass"] and rep["pass"] and g["pass"] else 3


if __name__ == "__main__":
    sys.exit(main())
