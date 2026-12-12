"""The class verifier's reference-free roster mode: C-COMPLETE for one (A) class's 139 members that have NO saved
reference, against the frozen ``ensemble-roster/1`` roster that ENSEMBLE §1 requires before their array (the
b51-b2000 replicas of C_stat set A take their keys from it).

    python3 -I -B class_verify_roster139.py --class "C_stat set A" --manifest M.tsv --expect-manifest-sha256 SHA \\
        --root DIR --roster-139 ROSTER.tsv --expect-roster-sha256 SHA --definition 139 \\
        --expect-input-manifest-sha256 SHA [--expect-code-sha256 CODE.json] \\
        [--repeats R.tsv --expect-repeats-sha256 SHA] --report OUT.json

ensemble_class_verify.py is unchanged: its roster stays the release roster, and no option of it replaces that roster
(#1899 read 1, B3). This module is a separate CLI whose four roster options are all required. It reuses that
verifier's member, witness, manifest-form, repeats-form and rejected-attempt checks, and adds only what a 139 member
without a saved reference needs:

- THE ROSTER is --roster-139, read ONCE (no symlink, a regular file): those bytes must be at --expect-roster-sha256
  and at the file's tracked blob in this repository's index (C-PINS, ensemble_common.check_tracked's rule). Its rows of (--definition, --class) are the class's members,
  each named ``<stem>.npz``. ensemble_common.roster_row reads each selected row, so the form (the ``# ensemble-roster/1``
  line, the header, LF, five cells, no repeated line, a sha256 argv digest) and the one-row-per-(definition, writer,
  stem) rule are the wrapper's own. A stem listed twice in the class is refused.
- REFUSED: a definition other than 139 (a 135 member's roster is the release roster), a (B) class, and any
  roster row (of any definition or class) whose ``<stem>.npz`` the release roster (RELEASE-MANIFEST.tsv at its pin)
  lists: that row has a saved reference.
- THE MANIFEST is ``ensemble-class-manifest/2`` with every row's ``reference_sha256`` "-". After that is checked, the
  release verifier's manifest_rows reads the rows (each "-" stands in as NO_REFERENCE for its 64-hex form check), and
  every row then carries ``reference_sha256`` None. The verifier's (A) binding compares the run record's
  reference_sha256 with the row's, so the record must carry none; check_free also refuses the key itself.
- PER MEMBER, after check_member: its run record, parsed from bytes that hash to the digest check_member verified,
  has mode ``reference-free``, no ``reference_sha256``, and definition, roster_sha256, roster_row, task_argv_sha256,
  writer and input_manifest_sha256 equal to the roster row's and the caller's pins. Its data_classes list holds the
  class. The record's stem is the member's (check_member's record check; the member is the row's stem + ".npz").
  The side file's and the column's meta carry definition 139 and the input-manifest pin (ensemble_data writes both).
- C-COMPLETE: every roster row of (definition, class) has exactly one manifest row, and the manifest has no other
  row. A missing member is INCOMPLETE (exit 3), never filled by substitution. A member outside the roster is REFUSED
  (exit 2).
- C-REPEAT is the release verifier's c_repeat. Each passing witness's run record must then pass the same 139 checks
  as its member's; a witness that does not is failed and covers nothing.

The rejected-attempt check, the one-run-one-member check, C-SAMECODE, the report and the exit codes are the release
verifier's, repeated here because its verify() reads the release roster.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ensemble_class_verify as v  # noqa: E402

common = v.common
Refused, Incomplete = v.Refused, v.Incomplete
TRACKED_REPO = v.REPO                 # --roster-139 must be a tracked file of this checkout (C-PINS)
DEFINITION = "139"
NO_REFERENCE = hashlib.sha256(b"class_verify_roster139: a 139 roster member has no saved reference").hexdigest()


def roster_rows_139(raw, definition, klass):
    """The 139 roster's rows of (definition, klass): member file name -> row. ensemble_common.roster_row reads each
    selected row, which checks the whole file's form and that the row is the only one of its (definition, writer,
    stem)."""
    members = {}
    for line in raw.decode("utf-8").split("\n")[2:]:
        cells = line.split("\t")
        if len(cells) != len(common.ROSTER_COLUMNS):
            continue                                  # roster_row refuses a malformed line
        row = dict(zip(common.ROSTER_COLUMNS, cells))
        if (row["definition"], row["class"]) != (definition, klass):
            continue
        stem = row["stem"]
        if not stem or "/" in stem or stem.startswith("."):
            raise Refused(f"the 139 roster's stem {stem!r} is not a product stem")
        name = f"{stem}.npz"
        if name in members:
            raise Refused(f"the 139 roster lists {stem} twice in {klass} ({definition})")
        try:
            members[name] = common.roster_row(raw, definition, row["writer"], stem, row["task_argv_sha256"])
        except common.Refused as exc:
            raise Refused(f"the 139 roster: {exc}") from None
    if not members:
        raise Refused(f"the 139 roster has no rows of {klass!r} at definition {definition}")
    return members


def release_names(raw):
    """Every file name the release roster lists, of any class or content: each has a saved reference. Its form is
    checked first, by roster_members."""
    lines = raw.decode("utf-8")[:-1].split("\n")
    col = v.ROSTER_COLUMNS.index("file_name")
    return {line.split("\t")[col] for line in lines[1:]}


def roster_stems(raw):
    """Every stem of the roster, of any definition or class (its form is roster_row's, checked first)."""
    col = common.ROSTER_COLUMNS.index("stem")
    return {line.split("\t")[col] for line in raw.decode("utf-8").split("\n")[2:-1]}


def read_tracked(path, digest):
    """--roster-139's bytes, read ONCE, walked down from the checkout's one directory descriptor with O_NOFOLLOW at every
    component and a regular file only (ensemble_class_verify.read_inside), then compared with the pin and with the
    path's ONE stage-0 entry in TRACKED_REPO's index. This is ensemble_common.check_tracked's rule (git ls-files -s,
    literal pathspecs, the blob's sha1), applied to the same bytes the roster is read from (read 1, BLOCKER 1; read 2:
    the parent walked from the checkout, the entry of exactly this path at stage 0)."""
    repo = Path(TRACKED_REPO).resolve()
    try:
        rel = (Path(os.path.realpath(path.parent)) / path.name).relative_to(repo).as_posix()
    except ValueError:
        raise Refused(f"the 139 roster {path} is not inside {repo}") from None
    root = v.Root(repo)
    try:
        raw = v.read_inside(root, rel)
    except (Incomplete, OSError) as exc:
        raise Refused(f"--roster-139 {path} is not a regular file reached from {repo} without following a link: "
                      f"{exc}") from None
    finally:
        root.close()
    got = hashlib.sha256(raw).hexdigest()
    if got != digest:
        raise Refused(f"the 139 roster {path} is {got}, not {digest}")
    r = subprocess.run(["git", "-C", str(repo), "--literal-pathspecs", "ls-files", "-s", "-z", "--", rel],
                       capture_output=True)
    hits = []
    for entry in r.stdout.decode(errors="replace").split("\0"):
        head, sep, name = entry.partition("\t")
        if sep and name == rel:
            hits.append(head.split())
    if r.returncode != 0 or len(hits) != 1 or len(hits[0]) != 3:
        raise Refused(f"C-PINS: the 139 roster {rel} is not tracked in {repo} (one index entry of exactly this path)")
    mode, sha1, stage = hits[0]
    blob = hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
    if mode not in ("100644", "100755") or stage != "0" or sha1 != blob:
        raise Refused(f"C-PINS: the 139 roster {rel} is not a regular file tracked in {repo} at these bytes' blob")
    return raw


def roster_139(a, release):
    """--roster-139: read once, at its pin and its tracked blob; its (definition, class) rows; no row of it (of any
    definition or class) with a saved reference."""
    raw = read_tracked(Path(a.roster_139), a.expect_roster_sha256)
    members = roster_rows_139(raw, a.definition, a.klass)
    saved = sorted({f"{stem}.npz" for stem in roster_stems(raw)} & release_names(release))
    if saved:
        raise Refused(f"{len(saved)} row stem(s) of the 139 roster have a saved reference in the release roster: "
                      f"{saved[:5]}")
    return members


def manifest_rows(raw, kind):
    """The class manifest, every row with reference_sha256 "-": read by the release verifier's manifest_rows (each
    "-" standing in as NO_REFERENCE for its form check), then each row's reference_sha256 is None."""
    text = raw.decode("utf-8")
    lines = text.split("\n")
    col = v.MANIFEST_COLUMNS.index("reference_sha256")
    for n, line in enumerate(lines[2:-1], start=3):
        cells = line.split("\t")
        if len(cells) == len(v.MANIFEST_COLUMNS):     # manifest_rows refuses any other count
            if cells[col] != "-":
                raise Refused(f"manifest line {n}: a 139 roster member has no saved reference: reference_sha256 is -")
            cells[col] = NO_REFERENCE
            lines[n - 1] = "\t".join(cells)
    rows = v.manifest_rows("\n".join(lines).encode("utf-8"), kind)
    for row in rows.values():
        row["reference_sha256"] = None
    return rows


def check_free(run, roster_row, a, what="the run record"):
    """A 139 roster member's run record: ensemble_data's reference-free record of THIS roster row."""
    if run.get("mode") != "reference-free":
        raise Incomplete(f"{what}'s mode is {run.get('mode')!r}, not 'reference-free'")
    if "reference_sha256" in run:
        raise Incomplete(f"{what} names a saved reference (reference_sha256): a 139 roster member has none")
    want = (("definition", roster_row["definition"]),
            ("roster_sha256", a.expect_roster_sha256),
            ("roster_row", roster_row),
            ("task_argv_sha256", roster_row["task_argv_sha256"]),
            ("writer", roster_row["writer"]),
            ("input_manifest_sha256", a.expect_input_manifest_sha256))
    for key, value in want:
        if run.get(key) != value:
            raise Incomplete(f"{what}'s {key} is {run.get(key)!r}, not the 139 roster's {value!r}")
    classes = run.get("data_classes")
    if not isinstance(classes, list) or roster_row["class"] not in classes:
        raise Incomplete(f"{what}'s data_classes {classes!r} do not hold {roster_row['class']!r}")


def check_artifacts(root, row, a):
    """The member's side file and column carry the run's definition and input-manifest pin: ensemble_data writes
    both into each meta (``column_meta(definition=record["definition"], **mode_meta(record))`` and the union meta;
    ensemble_data.py at cbf4d99c, the real records' wrapper_code_sha256). Read from bytes at the manifest's digests."""
    for key in ("side", "column"):
        meta = v.meta_of(v.npz(v.load_hashed(root, row[key], row[f"{key}_sha256"], f"the {key}"), f"the {key}"),
                         f"the {key}")
        for field, want in (("definition", a.definition), ("input_manifest_sha256", a.expect_input_manifest_sha256)):
            if meta.get(field) != want:
                raise Incomplete(f"the {key}'s meta {field} is {meta.get(field)!r}, not the run's {want!r}")


def record_of(root, attempt, digest, what):
    """An (A) attempt's run.json, parsed from bytes that hash to ``digest``."""
    return v.strict_json(v.load_hashed(root, f"{attempt}/run.json", digest, what), what)


def coverage(out, report):
    """c_repeat's coverage, recomputed after witnesses fail the 139 checks (the release verifier's rule)."""
    free = {n: m for n, m in report["members"].items() if m["reference_free"]}
    covered = [w for w in out["witnesses"] if w["member"] in free]
    out["missing_nodes"] = sorted({m["node"] for m in free.values()} - {w["node"] for w in covered})
    out["missing_writers"] = sorted({str(m["writer"]) for m in free.values()}
                                    - {str(free[w["member"]]["writer"]) for w in covered})
    out["pass"] = not out["failed"] and not out["missing_nodes"] and not out["missing_writers"]


def c_repeat(root, a, kind, rows, report, cache, members):
    """The release verifier's C-REPEAT, then the 139 checks on each passing witness's run record."""
    out = v.c_repeat(root, a, kind, rows, report, cache)
    if a.repeats is None:
        return out
    reps = {(r["member"], r["attempt"]): r
            for r in v.repeats_rows(v.pinned(a.repeats, a.expect_repeats_sha256, "the repeats table"), kind, rows)}
    kept = []
    for w in out["witnesses"]:
        rep = reps[(w["member"], w["attempt"])]
        try:
            done = v.strict_json(v.load_hashed(root, rep["done"], rep["done_sha256"], "the witness's done marker"),
                                 "the witness's done marker")
            run = record_of(root, rep["attempt"], done["products"]["run.json"], "the witness's run record")
            check_free(run, members[w["member"]], a, "the witness's run record")
            kept.append(w)
        except v.MEMBER_ERRORS as exc:
            out["failed"][f"{w['member']}@{w['attempt']}"] = (
                str(exc) if isinstance(exc, Incomplete) else f"{type(exc).__name__}: {exc}")
    out["witnesses"] = kept
    coverage(out, report)
    return out


def verify(a):
    if a.klass not in v.KIND:
        raise Refused(f"class {a.klass!r} is not one of the declaration's: {sorted(v.KIND)}")
    kind = v.KIND[a.klass]
    if kind != "A":
        raise Refused(f"the 139 roster mode verifies ensemble_data (A) members; {a.klass!r} is ({kind})")
    if a.definition != DEFINITION:
        raise Refused(f"--roster-139 is for definition {DEFINITION}, not {a.definition!r}: a 135 member's roster is "
                      f"the release roster (ensemble_class_verify.py)")
    for opt in ("expect_roster_sha256", "expect_input_manifest_sha256"):
        if not v.HEX64.fullmatch(getattr(a, opt)):
            raise Refused(f"--{opt.replace('_', '-')} is not 64 hex")
    release = v.pinned(v.ROSTER, v.ROSTER_SHA, "the release roster")
    v.roster_members(release, a.klass)                # the release roster's form
    members = roster_139(a, release)
    rows = manifest_rows(v.pinned(a.manifest, a.expect_manifest_sha256, "the manifest"), kind)
    outside = sorted(set(rows) - set(members))
    if outside:
        raise Refused(f"{len(outside)} manifest member(s) are not 139 roster members of {a.klass} (C-COMPLETE refuses "
                      f"them): {outside[:5]}")
    expect_code = None
    if a.expect_code_sha256 is not None:
        expect_code = json.loads(Path(a.expect_code_sha256).read_text())
        if not isinstance(expect_code, dict) or not expect_code or not all(
                isinstance(x, str) and v.HEX64.fullmatch(x) for x in expect_code.values()):
            raise Refused("--expect-code-sha256 is not a JSON object of path -> sha256")
    if (a.repeats is None) != (a.expect_repeats_sha256 is None):
        raise Refused("--repeats and --expect-repeats-sha256 go together")
    root = v.Root(a.root)
    report = {"schema": "ensemble-class-verify/1", "class": a.klass, "kind": kind, "mode": "roster-139",
              "roster": {"path": str(a.roster_139), "sha256": a.expect_roster_sha256, "members": len(members),
                         "schema": common.SCHEMA_ROSTER, "definition": a.definition},
              "release_roster": {"path": str(v.ROSTER), "sha256": v.ROSTER_SHA},
              "input_manifest_sha256": a.expect_input_manifest_sha256,
              "manifest": {"path": str(a.manifest), "sha256": a.expect_manifest_sha256, "rows": len(rows)},
              "missing": sorted(set(members) - set(rows)), "failed": {}, "members": {}}
    cache = {}
    try:
        for name in sorted(rows):
            try:
                result = v.check_member(root, rows[name], kind, cache)
                check_free(record_of(root, result["attempt"], result["run_record_sha256"], "the run record"),
                           members[name], a)
                check_artifacts(root, rows[name], a)
                result["roster_row"] = members[name]
                result["rejected"] = {rel: v.check_rejected(root, rel, kind) for rel in rows[name]["rejected"]}
                report["members"][name] = result
            except v.MEMBER_ERRORS as exc:
                report["failed"][name] = str(exc) if isinstance(exc, Incomplete) else f"{type(exc).__name__}: {exc}"
        # One run, one member (the release verifier's rule): every member sharing a digest or an identity fails.
        shared = {}
        for name, row in rows.items():
            for key in ("product_sha256", "side_sha256", "column_sha256"):
                shared.setdefault((key, row[key]), []).append(name)
        for name, m in report["members"].items():
            shared.setdefault(("product_identity_sha256", m["product_identity_sha256"]), []).append(name)
        for (key, _), names in sorted(shared.items()):
            if len(set(names)) > 1:
                for name in sorted(set(names)):
                    report["members"].pop(name, None)
                    report["failed"].setdefault(name, f"its {key} is also member(s) {sorted(set(names) - {name})}'s")
        repeat = c_repeat(root, a, kind, rows, report, cache, members)
    finally:
        root.close()
    codes = {json.dumps(m["code_sha256"], sort_keys=True) for m in report["members"].values()}
    report["code_sha256"] = json.loads(codes.pop()) if len(codes) == 1 else None
    report["code_uniform"] = len(codes) == 0 and report["code_sha256"] is not None
    if report["members"] and not report["code_uniform"]:
        report["code_error"] = "the members' side files record more than one code set (C-SAMECODE)"
    elif expect_code is not None and report["code_sha256"] != expect_code:
        report["code_error"] = "the class's code set is not --expect-code-sha256's (C-SAMECODE)"
    report["C-REPEAT"] = repeat
    report["repeats"] = repeat["witnesses"]
    report["C-COMPLETE"] = {"pass": not report["missing"] and not report["failed"] and "code_error" not in report,
                            "n_roster": len(members), "n_verified": len(report["members"]),
                            "n_missing": len(report["missing"]), "n_failed": len(report["failed"])}
    return report


def parse(argv):
    """All four roster options are required: this CLI has no default roster."""
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--class", dest="klass", required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--expect-manifest-sha256", required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--roster-139", type=Path, required=True, help="the frozen ensemble-roster/1 TSV (tracked)")
    ap.add_argument("--expect-roster-sha256", required=True)
    ap.add_argument("--definition", required=True, help="139")
    ap.add_argument("--expect-input-manifest-sha256", required=True, help="the class's pinned inputs-139 sha256")
    ap.add_argument("--expect-code-sha256", type=Path, help="JSON object path -> sha256 the class's code set must equal")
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
        text = json.dumps(report, indent=1, sort_keys=True) + "\n"
        with open(a.report, "x") as fh:                        # exclusive; a failure is a refusal
            try:
                fh.write(text)
                fh.flush()
            except BaseException:                              # no empty or partial report is left
                os.unlink(a.report)
                raise
    except (Refused, OSError, ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError,
            zipfile.BadZipFile, EOFError) as exc:
        print(f"REFUSED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    c, r = report["C-COMPLETE"], report["C-REPEAT"]
    print(f"C-COMPLETE {'PASS' if c['pass'] else 'INCOMPLETE'}: {a.klass} (139 roster) {c['n_verified']}/"
          f"{c['n_roster']} verified, {c['n_missing']} missing, {c['n_failed']} failed")
    print(f"C-REPEAT {'PASS' if r['pass'] else 'FAIL'}: {len(r['witnesses'])} witness(es), {len(r['failed'])} failed, "
          f"nodes missing {r['missing_nodes']}, writers missing {r['missing_writers']}")
    return 0 if c["pass"] and r["pass"] else 3


if __name__ == "__main__":
    sys.exit(main())
