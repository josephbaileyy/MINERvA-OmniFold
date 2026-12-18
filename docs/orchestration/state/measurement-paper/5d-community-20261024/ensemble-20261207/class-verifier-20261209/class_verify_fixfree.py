#!/usr/bin/env python3
"""The class verifier's DEF-135 FixFree (B) roster mode: C-COMPLETE, C-SAMECODE and C-REPEAT for a (B) class of
reference-free 135 members whose C-SAMECODE is a FIX validation (``ens_ll5d_fix.FixFreeMode``), against a frozen
``ensemble-roster/1`` roster. Its first class is LL5D set new: 3,900 "LL5D null roles" members, ll5d_b, roster
``ll5d-launch-20261209/tables/new-roster.tsv`` (the director, 2026-12-18: no other verifier can give it a release
verdict; the release roster's 454 LL5D rows hold none of them, class_verify_roster139.py takes definition 139 only, and
its R5 binds an ens_capture validation, not a fix validation).

    python3 -I -B class_verify_fixfree.py --kind B --class "LL5D null roles" --definition 135 \\
        --manifest M.tsv --expect-manifest-sha256 SHA --root PW \\
        --roster ROSTER.tsv --expect-roster-sha256 SHA \\
        --input-manifest INPUTS.json --expect-input-manifest-sha256 SHA \\
        --expect-validation-sha256 SHA --expect-validation-rerun-sha256 SHA \\
        --expect-code-sha256 CODE.json --expect-fixval-code-sha256 FIXVAL.json \\
        [--repeats R.tsv --expect-repeats-sha256 SHA] --report OUT.json

ensemble_class_verify.py and class_verify_roster139.py are unchanged; this module imports both and reuses the release
verifier's member, witness, manifest-form, repeats-form and rejected-attempt checks and roster139's tracked-roster
read, roster rows, (B) record read, C-INPUT, side and product checks. What differs from roster139's (B) path:

- R0. ``--kind`` must be B and the declaration's kind of ``--class`` (v.KIND). ``--definition`` must be 135. Every
  option above but ``--repeats`` is required. verify() works on a copy of the caller's namespace.
- R1. The roster is ``--roster``, read ONCE at ``--expect-roster-sha256`` and at its tracked blob (C-PINS,
  roster139.read_tracked). Its rows of (135, ``--class``) are the members (``<stem>.npz``). The saved-reference rule
  is KEPT whole (C-NOREF, FixFreeMode's own 135 rule): any roster row, of any definition or class, whose ``<stem>.npz``
  the release roster lists is refused.
- R2. C-COMPLETE as roster139: every manifest row's reference_sha256 is "-", and column and column_sha256 are "-"; a
  member outside the roster is REFUSED (exit 2), a missing one INCOMPLETE (exit 3).
- R3. Per member, after the release (B) check_member: its run record (the done marker's ``run_record``, at the
  marker's listed digest) has mode reference-free; no reference_sha256 key at any depth; ONE side_files entry, of this
  member; definition 135; class ``--class``; writer the roster row's; roster_sha256 and input_manifest_sha256 the pins;
  roster_rows exactly ``[the roster row]``; ens_capture.argv_sha256 of its own writer_argv RECOMPUTED equal to the
  row's task_argv_sha256. The writer argv names ONE ``--out``, ``--truth``, ``--role`` and ``--items`` each; since the
  digest replaces ``--out``, the out directory's basename must be the stem (run_ll5d_launch: ``root / name``), and
  ``ll5d_<truth>_<role>_<items>`` must be the stem; the record's role is that role. The side file's meta carries
  definition 135 and the input-manifest pin, and no reference_sha256.
- R4. C-INPUT as roster139 against input_manifest(raw, "135"); inputs_after passed. The product is not the release
  roster's digest of its name (none is listed, R1) and its meta's definition, if any, is 135.
- R5. C-SAMECODE from the FIX validation (fixval_core.fix_samecode_guard's return, which ens_ll5d_b.run records as
  ``code_guard``): code_guard.pass is True and code_guard.kind is "fix-validation"; the record's ``validation`` equals
  code_guard.validation, whose sha256 is ``--expect-validation-sha256``; code_guard.rerun (check_fixval_doc's return)
  has sha256 ``--expect-validation-rerun-sha256`` and a non-empty list of products; code_guard.files is one non-empty
  map of 64-hex digests (the validation's M' producer set). FixFreeMode.record()'s own fields: validation_kind
  "fix-validation", fixval_code_sha256 equal to ``--expect-fixval-code-sha256``, completeness_forwarding
  "s5c_unfold.completeness_forwarding". The class's code set (every member's side meta code_sha256) is uniform and
  equal to ``--expect-code-sha256``.
- C-REPEAT is the release c_repeat for (B); each passing witness's run record then passes R3-R5 like its member's,
  and its product R4's; a witness that does not is failed and covers nothing.
- R6. Exit codes: 0 PASS (C-COMPLETE and C-REPEAT), 2 REFUSED, 3 INCOMPLETE or C-REPEAT FAIL. The report is
  ``ensemble-class-verify/1``, mode ``fixfree-135``. ``--report`` is created exclusively (never replaced) and a failure
  at any step, close included, unlinks it, so no report is left after REFUSED (read 1). No os.link, no process
  launch: verify_guard's audit hook admits the writer (a test runs it under the real hook).

MEASURES, when run: the class's packaged records under the caller's pins. CANNOT AUTHORIZE anything, and cannot
authenticate a record regenerated with every digest recomputed (as every class verifier).
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import class_verify_roster139 as r  # noqa: E402

v = r.v
common = v.common
Refused, Incomplete = v.Refused, v.Incomplete
DEFINITION = "135"
FIX_KIND = "fix-validation"                                    # fixval_core.MODE
FORWARDING = "s5c_unfold.completeness_forwarding"              # fixval_core.FORWARDING
ARGV_ONE = ("--truth", "--role", "--items")
PINS = ("expect_roster_sha256", "expect_input_manifest_sha256", "expect_validation_sha256",
        "expect_validation_rerun_sha256")


def tracked_roster(path, digest):
    """roster139's C-PINS read, its refusals worded for this roster."""
    try:
        return r.read_tracked(Path(path), digest)
    except Refused as exc:
        raise Refused(str(exc).replace("the 139 roster", "the roster").replace("--roster-139", "--roster")) from None


def roster_rows(raw, klass):
    try:
        return r.roster_rows_139(raw, DEFINITION, klass)
    except Refused as exc:
        raise Refused(str(exc).replace("the 139 roster", "the roster").replace("--roster-139", "--roster")) from None


def manifest_rows(raw):
    """roster139's manifest read ((B) form, every reference_sha256 "-"), its refusals worded for this mode."""
    try:
        return r.manifest_rows(raw, "B")
    except Refused as exc:
        raise Refused(str(exc).replace("a 139 roster member", "a FixFree member")) from None


def publish_report(path, text):
    """Read 1, MAJOR 1, in the form verify_guard admits (it refuses os.link outright; DIR, 2026-12-18, option (2)).
    ``path`` is created exclusively (open "x": an existing report, or one that appeared after main's check, is never
    replaced), written, flushed, fsynced and closed INSIDE the handler, so a write, flush, fsync or close failure
    unlinks the report this call created and re-raises: no report is left after REFUSED."""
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


def code_map(path, what):
    """A caller's JSON pin: a non-empty object of path -> sha256."""
    got = json.loads(Path(path).read_text())
    if not isinstance(got, dict) or not got or not all(
            isinstance(k, str) and isinstance(x, str) and v.HEX64.fullmatch(x) for k, x in got.items()):
        raise Refused(f"{what} is not a JSON object of path -> sha256")
    return got


def argv_one(argv, flag, what):
    """The writer argv's ONE ``flag VALUE`` (no ``flag=VALUE`` form)."""
    hits = [i for i, x in enumerate(argv) if x == flag]
    if len(hits) != 1 or hits[0] + 1 >= len(argv) or any(x.startswith(f"{flag}=") for x in argv):
        raise Incomplete(f"{what}'s writer_argv does not name ONE {flag} value")
    return argv[hits[0] + 1]


def check_fix_samecode(run, a, what):
    """R5: the record's C-SAMECODE is the pinned FIX validation's (fix_samecode_guard's return as code_guard)."""
    guard = run.get("code_guard")
    if not isinstance(guard, dict) or guard.get("pass") is not True:
        raise Incomplete(f"{what}'s code_guard did not pass (C-SAMECODE)")
    if guard.get("kind") != FIX_KIND:
        raise Incomplete(f"{what}'s code_guard kind is {guard.get('kind')!r}, not {FIX_KIND!r}: not a FIX "
                         f"validation's C-SAMECODE")
    val = run.get("validation")
    if not isinstance(val, dict) or val != guard.get("validation") or val.get("sha256") != a.expect_validation_sha256:
        raise Incomplete(f"{what}'s validation {val!r} is not code_guard's at --expect-validation-sha256 "
                         f"{a.expect_validation_sha256} (C-SAMECODE)")
    rerun = guard.get("rerun")
    if not isinstance(rerun, dict) or rerun.get("sha256") != a.expect_validation_rerun_sha256:
        raise Incomplete(f"{what}'s code_guard rerun is not the fixval-check at --expect-validation-rerun-sha256 "
                         f"{a.expect_validation_rerun_sha256} (C-SAMECODE)")
    products = rerun.get("products")
    if not isinstance(products, list) or not products or not all(isinstance(x, str) for x in products):
        raise Incomplete(f"{what}'s code_guard rerun compared no products (C-SAMECODE)")
    files = guard.get("files")
    if not isinstance(files, dict) or not files or not all(
            isinstance(x, str) and v.HEX64.fullmatch(x) for x in files.values()):
        raise Incomplete(f"{what}'s code_guard names no producer file set (C-SAMECODE)")
    for key, want in (("validation_kind", FIX_KIND), ("fixval_code_sha256", a._fixval_code),
                      ("completeness_forwarding", FORWARDING)):
        if run.get(key) != want:
            raise Incomplete(f"{what}'s {key} is {run.get(key)!r}, not {want!r} (C-SAMECODE)")


def check_free_fixfree(run, roster_row, a, entries, what="the run record"):
    """R3-R5 on a FixFreeMode run record (ens_ll5d_b.run's record with FixFreeMode.record()'s fields) of THIS roster
    row. ``entries``: the pinned input manifest's entries."""
    import ens_capture as capture                     # the wrapper's own argv digest
    if run.get("mode") != "reference-free":
        raise Incomplete(f"{what}'s mode is {run.get('mode')!r}, not 'reference-free'")
    if r.has_key(run, "reference_sha256"):
        raise Incomplete(f"{what} names a saved reference (reference_sha256): a FixFree member has none")
    stem = roster_row["stem"]
    member = f"{stem}.npz"
    sides = run.get("side_files")
    if (not isinstance(sides, list) or len(sides) != 1 or not isinstance(sides[0], dict)
            or sides[0].get("product") != member):
        raise Incomplete(f"{what}'s side_files is not ONE entry, of {member}: one invocation, one member")
    want = (("definition", roster_row["definition"]),
            ("class", a.klass),
            ("writer", roster_row["writer"]),
            ("roster_sha256", a.expect_roster_sha256),
            ("input_manifest_sha256", a.expect_input_manifest_sha256),
            ("roster_rows", [roster_row]))
    for key, value in want:
        if run.get(key) != value:
            raise Incomplete(f"{what}'s {key} is {run.get(key)!r}, not the roster's {value!r}")
    argv = run.get("writer_argv")
    if not isinstance(argv, list) or not all(isinstance(x, str) for x in argv):
        raise Incomplete(f"{what}'s writer_argv is not a list of strings")
    try:
        got = capture.argv_sha256(argv)                   # recomputed from the record's own argv, never copied
    except common.Refused as exc:
        raise Incomplete(f"{what}'s writer_argv: {exc}") from None
    if got != roster_row["task_argv_sha256"]:
        raise Incomplete(f"{what}'s writer_argv hashes to {got}, not the roster row's task_argv_sha256 "
                         f"{roster_row['task_argv_sha256']}")
    if Path(r.out_value(argv, what)).name != stem:       # argv_sha256 replaces --out: the member's own directory
        raise Incomplete(f"{what}'s writer_argv --out is not the member's directory {stem}")
    truth, role, items = (argv_one(argv, flag, what) for flag in ARGV_ONE)
    if f"ll5d_{truth}_{role}_{items}" != stem:
        raise Incomplete(f"{what}'s writer_argv writes ll5d_{truth}_{role}_{items}, not {stem}")
    if run.get("role") != role:
        raise Incomplete(f"{what}'s role is {run.get('role')!r}, not its argv's {role!r}")
    check_fix_samecode(run, a, what)
    r.check_inputs_b(run, argv, entries, what)
    after = run.get("inputs_after")
    if not isinstance(after, dict) or after.get("pass") is not True:
        raise Incomplete(f"{what}'s inputs_after did not pass (C-INPUT)")


def c_repeat(root, a, rows, report, cache, members):
    """The release verifier's (B) C-REPEAT, then R3-R5 on each passing witness's run record and R4 on its product."""
    out = v.c_repeat(root, a, "B", rows, report, cache)
    if a.repeats is None:
        return out
    reps = {(x["member"], x["attempt"]): x
            for x in v.repeats_rows(v.pinned(a.repeats, a.expect_repeats_sha256, "the repeats table"), "B", rows)}
    kept = []
    for w in out["witnesses"]:
        rep = reps[(w["member"], w["attempt"])]
        try:
            run = r.b_record(root, rep["done"], rep["done_sha256"], "the witness's run record")
            check_free_fixfree(run, members[w["member"]], a, a._entries, "the witness's run record")
            r.check_product_b(root, r.witness_product(rep), a, a._release_rows.get(w["member"]))
            kept.append(w)
        except v.MEMBER_ERRORS as exc:
            out["failed"][f"{w['member']}@{w['attempt']}"] = (
                str(exc) if isinstance(exc, Incomplete) else f"{type(exc).__name__}: {exc}")
    out["witnesses"] = kept
    r.coverage(out, report)
    return out


def verify(a):
    a = copy.copy(a)                                           # the caller's namespace is never changed
    if a.klass not in v.KIND:
        raise Refused(f"class {a.klass!r} is not one of the declaration's: {sorted(v.KIND)}")
    kind = v.KIND[a.klass]
    if a.kind != "B" or kind != "B":                           # R0: the declaration fixes the kind
        raise Refused(f"--kind {a.kind} but {a.klass!r} is ({kind}) in the declaration: the FixFree mode verifies "
                      f"(B) classes only")
    if a.definition != DEFINITION:
        raise Refused(f"the FixFree mode is for definition {DEFINITION}, not {a.definition!r}")
    for opt in PINS:
        if not isinstance(getattr(a, opt), str) or not v.HEX64.fullmatch(getattr(a, opt)):
            raise Refused(f"--{opt.replace('_', '-')} is not 64 hex")
    raw_inputs = v.pinned(a.input_manifest, a.expect_input_manifest_sha256, "the input manifest")
    try:                                                       # R4: the pinned input manifest (C-INPUT)
        a._entries = common.input_manifest(raw_inputs, DEFINITION)
    except common.Refused as exc:
        raise Refused(f"the input manifest: {exc}") from None
    expect_code = code_map(a.expect_code_sha256, "--expect-code-sha256")
    a._fixval_code = code_map(a.expect_fixval_code_sha256, "--expect-fixval-code-sha256")
    if (a.repeats is None) != (a.expect_repeats_sha256 is None):
        raise Refused("--repeats and --expect-repeats-sha256 go together")
    release = v.pinned(v.ROSTER, v.ROSTER_SHA, "the release roster")
    a._release_rows = v.roster_members(release, a.klass)       # the release roster's form; this class's digests
    raw = tracked_roster(a.roster, a.expect_roster_sha256)     # R1: C-PINS
    members = roster_rows(raw, a.klass)
    saved = sorted({f"{s}.npz" for s in r.roster_stems(raw)} & r.release_names(release))
    if saved:                                                  # R1: C-NOREF, any row of any definition or class
        raise Refused(f"{len(saved)} roster row(s) name a product the release roster lists (a saved 135 reference; "
                      f"C-NOREF: they run C-RERUN): {saved[:5]}")
    rows = manifest_rows(v.pinned(a.manifest, a.expect_manifest_sha256, "the manifest"))
    outside = sorted(set(rows) - set(members))
    if outside:
        raise Refused(f"{len(outside)} manifest member(s) are not roster members of {a.klass} (C-COMPLETE refuses "
                      f"them): {outside[:5]}")
    root = v.Root(a.root)
    report = {"schema": "ensemble-class-verify/1", "class": a.klass, "kind": kind, "mode": "fixfree-135",
              "roster": {"path": str(a.roster), "sha256": a.expect_roster_sha256, "members": len(members),
                         "schema": common.SCHEMA_ROSTER, "definition": DEFINITION},
              "release_roster": {"path": str(v.ROSTER), "sha256": v.ROSTER_SHA},
              "input_manifest": str(a.input_manifest), "input_manifest_sha256": a.expect_input_manifest_sha256,
              "validation_sha256": a.expect_validation_sha256,
              "validation_rerun_sha256": a.expect_validation_rerun_sha256, "fixval_code_sha256": a._fixval_code,
              "manifest": {"path": str(a.manifest), "sha256": a.expect_manifest_sha256, "rows": len(rows)},
              "missing": sorted(set(members) - set(rows)), "failed": {}, "members": {}}
    cache = {}
    try:
        for name in sorted(rows):
            try:
                result = v.check_member(root, rows[name], "B", cache)
                run = r.b_record(root, rows[name]["done"], rows[name]["done_sha256"], "the run record")
                check_free_fixfree(run, members[name], a, a._entries)
                r.check_artifacts_b(root, rows[name], a, a._release_rows.get(name))
                result["definition"] = run["definition"]
                result["roster_row"] = members[name]
                result["rejected"] = {rel: v.check_rejected(root, rel, "B") for rel in rows[name]["rejected"]}
                report["members"][name] = result
            except v.MEMBER_ERRORS as exc:
                report["failed"][name] = str(exc) if isinstance(exc, Incomplete) else f"{type(exc).__name__}: {exc}"
        # One run, one member (the release verifier's rule): every member sharing a digest or an identity fails.
        shared = {}
        for name, row in rows.items():
            for key in ("product_sha256", "side_sha256"):
                shared.setdefault((key, row[key]), []).append(name)
        for name, m in report["members"].items():
            shared.setdefault(("product_identity_sha256", m["product_identity_sha256"]), []).append(name)
        for (key, _), names in sorted(shared.items()):
            if len(set(names)) > 1:
                for name in sorted(set(names)):
                    report["members"].pop(name, None)
                    report["failed"].setdefault(name, f"its {key} is also member(s) {sorted(set(names) - {name})}'s")
        repeat = c_repeat(root, a, rows, report, cache, members)
    finally:
        root.close()
    codes = {json.dumps(m["code_sha256"], sort_keys=True) for m in report["members"].values()}
    report["code_sha256"] = json.loads(codes.pop()) if len(codes) == 1 else None
    report["code_uniform"] = len(codes) == 0 and report["code_sha256"] is not None
    if report["members"] and not report["code_uniform"]:
        report["code_error"] = "the members' side files record more than one code set (C-SAMECODE)"
    elif report["code_sha256"] != expect_code:
        report["code_error"] = "the class's code set is not --expect-code-sha256's (C-SAMECODE)"
    report["C-REPEAT"] = repeat
    report["repeats"] = repeat["witnesses"]
    report["C-COMPLETE"] = {"pass": not report["missing"] and not report["failed"] and "code_error" not in report,
                            "n_roster": len(members), "n_verified": len(report["members"]),
                            "n_missing": len(report["missing"]), "n_failed": len(report["failed"])}
    return report


def parse(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--kind", required=True, choices=("A", "B"), help="must be B, the declaration's kind of --class")
    ap.add_argument("--class", dest="klass", required=True)
    ap.add_argument("--definition", required=True, help="135")
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--expect-manifest-sha256", required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--roster", type=Path, required=True, help="the frozen ensemble-roster/1 TSV (tracked)")
    ap.add_argument("--expect-roster-sha256", required=True)
    ap.add_argument("--input-manifest", type=Path, required=True, help="the pinned ensemble-inputs/1 JSON (C-INPUT)")
    ap.add_argument("--expect-input-manifest-sha256", required=True)
    ap.add_argument("--expect-validation-sha256", required=True, help="the FIX validation's done marker")
    ap.add_argument("--expect-validation-rerun-sha256", required=True, help="its fixval-check (ensemble-fixval/1)")
    ap.add_argument("--expect-code-sha256", type=Path, required=True, help="JSON path -> sha256: the wrapper code set")
    ap.add_argument("--expect-fixval-code-sha256", type=Path, required=True,
                    help="JSON path -> sha256: fixval_core.fixval_code_digests() at the run")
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
            zipfile.BadZipFile, EOFError) as exc:
        print(f"REFUSED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    c, rep = report["C-COMPLETE"], report["C-REPEAT"]
    print(f"C-COMPLETE {'PASS' if c['pass'] else 'INCOMPLETE'}: {a.klass} (FixFree 135 roster) {c['n_verified']}/"
          f"{c['n_roster']} verified, {c['n_missing']} missing, {c['n_failed']} failed")
    print(f"C-REPEAT {'PASS' if rep['pass'] else 'FAIL'}: {len(rep['witnesses'])} witness(es), {len(rep['failed'])} "
          f"failed, nodes missing {rep['missing_nodes']}, writers missing {rep['missing_writers']}")
    return 0 if c["pass"] and rep["pass"] else 3


if __name__ == "__main__":
    sys.exit(main())
