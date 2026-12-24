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
- REFUSED: a definition other than 139 (a 135 member's roster is the release roster), a (B) class without
  ``--kind B`` (THE (B) PATH below), and a roster row whose ``<stem>.npz`` the release roster (RELEASE-MANIFEST.tsv
  at its pin) lists, unless R1 below allows it: the 139 classes keep their 135 members' file names.
- R1, THE SAVED-REFERENCE RULE, for (A) and (B) alike (DIR-RULING-MS139-NO-RENAME-1218 for (B); ROSTER139-R1-A-1222 for
  (A)). A roster row whose ``<stem>.npz`` the release roster lists is allowed only if it is a (139, --class) row and
  the release roster lists that file name in --class itself. Any other overlap (another class's row, another
  definition's row, a release row of another class only) is refused. The release roster must name each file name at
  one digest (ens_capture.release_products' rule): one name at two digests is refused.
- NOT A 135 PRODUCT, for every member and every witness: its product's sha256 is no digest of the release roster,
  under its own file name or any other, and its product meta's ``definition``, if present, is 139. (The (A) writers
  put no definition there. What ties an (A) member to 139 is its run record, below.)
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

THE PRODUCER BINDING ((A), SETA139-VERIFY-1222). ensemble_data checks at run time that a member's producer files are the
ones its validation executed; this verifier reports what each record says, so class_join_roster139.py can check it.
Each member's report row carries its validation's sha256, its producer commit and its producer code set's digest; the
report lists each code set once (``producer_code``). A witness must carry its member's three.

A PART OF A CLASS ((A), ``--part PART.json --expect-part-sha256 SHA``; SETA139-VERIFY-1222). A class whose members sit
in two PWs, on two code sets, is verified in parts and joined by class_join_roster139.py. The part file
(``ensemble-class-part/1``, exactly the keys PART_KEYS) names the class, the definition, the roster's sha256, the part,
the PW's directory name, the members' file names, their validation, producer commit and producer code set. With it:
C-COMPLETE is over exactly the part's members; a manifest row outside them is REFUSED, a roster member or not; --root's
name is the part's PW; each member's validation, producer commit and code set are the part's. The report's schema is
PART_SCHEMA_REPORT and the verdict line says PART, so a part is never read as the whole class.

THE (B) PATH (DIR-GO-MS139-CLASSVERIFY-B-1218, on fs4-readout's D02 proposal of 2026-12-18;
DIR-RULING-MS139-NO-RENAME-1218). A (B) class at 139, e.g. "model spread" (MS139), whose 6 stems are also 135
release file names. Without ``--kind`` the CLI is the (A) mode above, unchanged, and still refuses a (B) class.

    python3 -I -B class_verify_roster139.py --kind B --class "model spread" --manifest M.tsv \\
        --expect-manifest-sha256 SHA --root DIR --roster-139 ROSTER.tsv --expect-roster-sha256 SHA --definition 139 \\
        --input-manifest INPUTS.json --expect-input-manifest-sha256 SHA --expect-validation-sha256 SHA \\
        --expect-code-sha256 CODE.json [--repeats R.tsv --expect-repeats-sha256 SHA] --report OUT.json

- R0. ``--kind`` must equal the declaration's kind of ``--class`` (v.KIND), so a caller cannot relabel a class.
  ``--input-manifest``, ``--expect-validation-sha256`` and ``--expect-code-sha256`` (C-SAMECODE's wrapper code pin)
  are required with ``--kind B``; the first two are refused with an (A) class. verify() works on a copy of the
  caller's namespace, and the (A) mode never imports ens_capture.
- R1. The saved-reference rule above. It was (B)'s alone until ROSTER139-R1-A-1222.
- R2. C-COMPLETE as in the (A) mode: every manifest row's reference_sha256 is "-"; column and column_sha256 are "-".
- R3. Per member, after the release verifier's (B) check_member (finish_run's layout, SUMS, the product's one
  side_files entry, complete, C-LINK, code digests): its ens_capture run record (``<attempt>/<run_record>``, parsed
  from the bytes at the done marker's listed digest) has mode reference-free; no reference_sha256 key at ANY depth
  of the record or of the side meta; ONE side_files entry, of this member (one invocation, one member); definition
  139; class --class; writer the roster row's; input_manifest_sha256 and roster_sha256 the pins; ``roster_rows``
  exactly ``[the roster row]``; ens_capture.argv_sha256 of its own ``writer_argv`` RECOMPUTED equal to the row's
  task_argv_sha256; and, since that digest replaces ``--out``, the ONE ``--out`` value's basename is the member's.
  The side file's meta carries definition 139 and the input-manifest pin.
- R4. Not a 135 product (above); the record's ``inputs`` (C-INPUT's
  matched path -> digest) is non-empty, each path is its ONE pinned manifest entry (ensemble_common.match_input, the
  wrapper's rule; input_manifest(raw, "139")) AT that entry's digest, and every absolute writer_argv value naming a
  manifest entry is a recorded input; its ``inputs_after`` passed.
- R5. C-SAMECODE: ``code_guard.pass`` is true and the record's ``validation`` is code_guard's, whose sha256 is
  --expect-validation-sha256 (the 135 validation done chain; C-BIND-CLASS gates it, DIR-RULING-MS135-CBIND-SCOPE-1218).
  C-REPEAT: the release c_repeat for (B); each passing witness's record passes R3-R5 like its member's.
- R6. Exit codes and report as above; the report adds kind, the input manifest, the validation pin and each
  member's definition.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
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
PART_SCHEMA = "ensemble-class-part/1"
PART_SCHEMA_REPORT = "ensemble-class-verify-part/1"
PART_KEYS = {"schema", "class", "definition", "roster_sha256", "part", "pw", "members", "validation",
             "producer_commit", "producer_code"}
PRODUCER_PATH = re.compile(r"/\S+/producer-([0-9a-f]{40})/(\S+)")      # run_arrays_a's deploy layout
COMMIT = re.compile(r"[0-9a-f]{40}")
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


def release_digests(raw):
    """Every sha256 the release roster lists, of any class or content -> a file name it is listed under. Its form is
    checked first, by roster_members."""
    name, digest = v.ROSTER_COLUMNS.index("file_name"), v.ROSTER_COLUMNS.index("sha256")
    rows = [line.split("\t") for line in raw.decode("utf-8")[:-1].split("\n")[1:]]
    return {cells[digest]: cells[name] for cells in rows}


def other_rows_named(raw, name, definition, klass):
    """R1: the roster rows naming ``name`` that are NOT (definition, klass) rows: each keeps the saved-reference
    refusal (another class's or another definition's row of a release file name)."""
    cols = common.ROSTER_COLUMNS
    rows = [dict(zip(cols, line.split("\t"))) for line in raw.decode("utf-8").split("\n")[2:-1]]
    return [r for r in rows if f"{r.get('stem')}.npz" == name and (r.get("definition"), r.get("class")) != (definition, klass)]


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


def release_classes(raw):
    """R1: the release roster's ``fine-grid unfold`` file names -> (the set of their classes, their ONE digest).
    One name at two digests is refused (ens_capture.release_products' rule), so a release manifest cannot carry a 135
    and a 139 product under one name. Its form is checked first, by roster_members."""
    cols = v.ROSTER_COLUMNS
    out = {}
    for n, line in enumerate(raw.decode("utf-8")[:-1].split("\n")[1:], start=2):
        r = dict(zip(cols, line.split("\t")))
        if r["content"] != v.ROSTER_CONTENT:
            continue
        classes, digest = out.setdefault(r["file_name"], (set(), r["sha256"]))
        if digest != r["sha256"]:
            raise Refused(f"the release roster names {r['file_name']} at two digests (line {n})")
        classes.add(r["ensemble"])
    return out


def roster_139(a, release):
    """--roster-139: read once, at its pin and its tracked blob; its (definition, class) rows. R1: a (139, class) row
    may share a release file name that the release roster lists in this class; no other row of it, of any definition
    or class, may share one."""
    raw = read_tracked(Path(a.roster_139), a.expect_roster_sha256)
    members = roster_rows_139(raw, a.definition, a.klass)
    index = release_classes(release)                     # also refuses one release name at two digests
    saved = sorted(n for n in {f"{stem}.npz" for stem in roster_stems(raw)} & release_names(release)
                   if not (n in members and a.klass in index.get(n, (set(),))[0]
                           and not other_rows_named(raw, n, a.definition, a.klass)))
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


def code_digest(code):
    """One digest of a producer code set (repository path -> sha256)."""
    return hashlib.sha256(json.dumps(code, sort_keys=True).encode()).hexdigest()


def is_code_set(code):
    return (isinstance(code, dict) and bool(code) and all(isinstance(k, str) and isinstance(x, str)
                                                          and v.HEX64.fullmatch(x) for k, x in code.items()))


def producer_binding(run, what="the run record"):
    """(A): (its validation's sha256, its producer commit, its producer code set by repository path), from the
    reference-free record's ``validation`` and ``code`` (ensemble_data.prepare_reference_free writes both)."""
    val = run.get("validation")
    vsha = val.get("sha256") if isinstance(val, dict) else None
    if not isinstance(vsha, str) or not v.HEX64.fullmatch(vsha):
        raise Incomplete(f"{what} names no validation sha256 (C-SAMECODE)")
    code, commits, files = run.get("code"), set(), {}
    if not is_code_set(code):
        raise Incomplete(f"{what} records no producer code set (C-SAMECODE)")
    for path, digest in code.items():
        m = PRODUCER_PATH.fullmatch(path)
        if not m or m.group(2) in files:
            raise Incomplete(f"{what}'s code path {path} is not one file under producer-<commit>/ (C-SAMECODE)")
        commits.add(m.group(1))
        files[m.group(2)] = digest
    if len(commits) != 1:
        raise Incomplete(f"{what}'s code comes from {len(commits)} producer commits (C-SAMECODE)")
    return vsha, commits.pop(), files


def part_doc(raw):
    """An ``ensemble-class-part/1`` file's object: exactly its keys, each of its form."""
    doc = v.strict_json(raw, "the part file")
    if not isinstance(doc, dict) or set(doc) != PART_KEYS or doc["schema"] != PART_SCHEMA:
        raise Refused(f"the part file is not {PART_SCHEMA} with exactly the keys {sorted(PART_KEYS)}")
    names, val = doc["members"], doc["validation"]
    if not isinstance(names, list) or not names or not all(isinstance(n, str) and n.endswith(".npz") for n in names) \
            or names != sorted(set(names)):
        raise Refused("the part file's members are not a sorted list of distinct .npz names")
    if not (isinstance(val, dict) and set(val) == {"done", "sha256"} and isinstance(val["done"], str)
            and isinstance(val["sha256"], str) and v.HEX64.fullmatch(val["sha256"])):
        raise Refused("the part file's validation is not its done marker's path and sha256")
    if not (isinstance(doc["producer_commit"], str) and COMMIT.fullmatch(doc["producer_commit"])
            and is_code_set(doc["producer_code"])):
        raise Refused("the part file names no 40-hex producer commit, or no producer code set")
    if not all(isinstance(doc[k], str) and re.fullmatch(r"[A-Za-z0-9._-]+", doc[k]) for k in ("part", "pw")):
        raise Refused("the part file's part or pw is not a plain name")
    return doc


def read_part(a, members):
    """--part at its pin: the class's, the definition's, the roster's and this root's, naming roster members only.
    Returns its object."""
    doc = part_doc(v.pinned(a.part, a.expect_part_sha256, "the part file"))
    for key, want in (("class", a.klass), ("definition", a.definition), ("roster_sha256", a.expect_roster_sha256),
                      ("pw", Path(a.root).resolve().name)):
        if doc[key] != want:
            raise Refused(f"the part file's {key} is {doc[key]!r}, not {want!r}")
    outside = sorted(set(doc["members"]) - set(members))
    if outside:
        raise Refused(f"{len(outside)} part member(s) are not 139 roster members of {a.klass}: {outside[:5]}")
    return doc


def check_part(binding, part):
    """A part member's binding is the part's."""
    want = (part["validation"]["sha256"], part["producer_commit"], part["producer_code"])
    for what, got, exp in zip(("validation", "producer commit", "producer code set"), binding, want):
        if got != exp:
            raise Incomplete(f"the member's {what} is not the part's (C-SAMECODE)")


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


def record_of(root, attempt, digest, what, name="run.json"):
    """An attempt's run record (A: run.json; B: the done marker's ``run_record``), parsed from bytes that hash to
    ``digest``."""
    return v.strict_json(v.load_hashed(root, f"{attempt}/{name}" if attempt else name, digest, what), what)


def b_record(root, done_rel, done_sha256, what):
    """(B): the run record a finish_run done marker names, read at the marker's listed digest."""
    done = v.strict_json(v.load_hashed(root, done_rel, done_sha256, f"{what}'s done marker"), f"{what}'s done marker")
    name = done.get("run_record")
    products = done.get("products")
    if not isinstance(name, str) or not isinstance(products, dict) or not isinstance(products.get(name), str):
        raise Incomplete(f"{what}'s done marker does not list its run_record")
    attempt = done_rel.rsplit("/", 1)[0] if "/" in done_rel else ""
    return record_of(root, attempt, products[name], what, name)


def has_key(obj, key):
    """``key`` anywhere in a parsed JSON value (dict keys at any depth, inside lists too)."""
    if isinstance(obj, dict):
        return key in obj or any(has_key(x, key) for x in obj.values())
    if isinstance(obj, list):
        return any(has_key(x, key) for x in obj)
    return False


def out_value(argv, what):
    """The writer argv's ONE ``--out`` value (the ``--out X`` form ens_capture.roster_argv replaces)."""
    outs = [i for i, x in enumerate(argv) if x == "--out"]
    if len(outs) != 1 or outs[0] + 1 >= len(argv) or any(x.startswith("--out=") for x in argv):
        raise Incomplete(f"{what}'s writer_argv does not name ONE --out value")
    return argv[outs[0] + 1]


def check_inputs_b(run, argv, entries, what):
    """(B) R4, C-INPUT per member: every recorded input path is its ONE pinned manifest entry at that digest
    (ensemble_common.match_input, the wrapper's own rule), and every writer_argv value naming a manifest entry
    (``--opt VALUE`` or ``--opt=VALUE``; the ``--out`` value excepted) is a recorded input. The wrapper keys
    ``inputs`` by abspath in ITS working directory (ens_capture.RunMode._check_inputs), so an absolute value must
    be a key, and a relative one the component-wise suffix of a key (delta read, BLOCKER 1)."""
    matched = run.get("inputs")
    if not isinstance(matched, dict) or not matched:
        raise Incomplete(f"{what} matched no inputs (C-INPUT)")
    for path, digest in sorted(matched.items()):
        try:
            entry = common.match_input(path, entries)
        except common.Refused as exc:
            raise Incomplete(f"{what}'s input {path}: {exc}") from None
        if not os.path.isabs(path) or entry["sha256"] != digest:
            raise Incomplete(f"{what}'s input {path} ({digest}) is not the pinned input manifest's {entry['name']} "
                             f"({entry['sha256']}) (C-INPUT)")
    out = out_value(argv, what)
    for x in argv:
        val = x.split("=", 1)[1] if x.startswith("-") and "=" in x else x
        if val == out:
            continue
        try:
            common.match_input(val, entries)
        except common.Refused:
            continue
        parts = Path(val).parts
        if os.path.isabs(val):
            ok = str(Path(os.path.abspath(val))) in matched
        else:
            ok = ".." not in parts and any(Path(k).parts[-len(parts):] == parts for k in matched)
        if not ok:
            raise Incomplete(f"{what}'s writer_argv names the pinned input {val}, which its inputs do not record "
                             f"(C-INPUT)")


def check_free_b(run, roster_row, a, entries, what="the run record"):
    """(B) R3-R5 on an ens_capture reference-free run record of THIS roster row (ens_capture.RunMode.record(), the
    writer wrapper's record: ens_pvl_unfold.run). ``entries``: the pinned input manifest's entries."""
    import ens_capture as capture                     # (B) only: the (A) mode never loads the wrapper
    if run.get("mode") != "reference-free":
        raise Incomplete(f"{what}'s mode is {run.get('mode')!r}, not 'reference-free'")
    if has_key(run, "reference_sha256"):
        raise Incomplete(f"{what} names a saved reference (reference_sha256): a 139 roster member has none")
    member = f"{roster_row['stem']}.npz"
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
            raise Incomplete(f"{what}'s {key} is {run.get(key)!r}, not the 139 roster's {value!r}")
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
    if Path(out_value(argv, what)).name != member:           # argv_sha256 replaces --out: its basename is bound here
        raise Incomplete(f"{what}'s writer_argv --out is not {member}")
    guard = run.get("code_guard")
    if not isinstance(guard, dict) or guard.get("pass") is not True:
        raise Incomplete(f"{what}'s code_guard did not pass (C-SAMECODE)")
    val = run.get("validation")
    if not isinstance(val, dict) or val != guard.get("validation") or val.get("sha256") != a.expect_validation_sha256:
        raise Incomplete(f"{what}'s validation {val!r} is not code_guard's at --expect-validation-sha256 "
                         f"{a.expect_validation_sha256} (C-SAMECODE)")
    check_inputs_b(run, argv, entries, what)
    after = run.get("inputs_after")
    if not isinstance(after, dict) or after.get("pass") is not True:
        raise Incomplete(f"{what}'s inputs_after did not pass (C-INPUT)")


def check_artifacts_b(root, row, a, release_digest, released=()):
    """(B) R3's side meta and R4's product: the side file carries definition 139 and the input-manifest pin; the
    product is not the release roster's 135 product of that name, and its meta's definition, if any, is 139."""
    meta = v.meta_of(v.npz(v.load_hashed(root, row["side"], row["side_sha256"], "the side"), "the side"), "the side")
    for field, want in (("definition", a.definition), ("input_manifest_sha256", a.expect_input_manifest_sha256)):
        if meta.get(field) != want:
            raise Incomplete(f"the side's meta {field} is {meta.get(field)!r}, not the run's {want!r}")
    if has_key(meta, "reference_sha256"):
        raise Incomplete("the side's meta names a saved reference (reference_sha256)")
    check_product_b(root, row, a, release_digest, released)


def check_product_b(root, row, a, release_digest, released=()):
    """NOT A 135 PRODUCT, on one product (a member's or a witness's, (A) or (B)): not the release roster's 135 product
    of that name (``release_digest``), nor any other product it lists (``released``: release_digests), and its meta's
    definition, if any, is 139. class_verify_fixfree.py passes no ``released``."""
    if row["product_sha256"] == release_digest:
        raise Incomplete(f"the product is the release roster's 135 product {row['member']} ({release_digest})")
    if row["product_sha256"] in released:
        raise Incomplete(f"the product is a 135 product the release roster lists as {released[row['product_sha256']]}")
    pmeta = v.meta_of(v.npz(v.load_hashed(root, row["product"], row["product_sha256"], "the product"), "the product"),
                      "the product")
    if "definition" in pmeta and pmeta["definition"] != a.definition:
        raise Incomplete(f"the product's meta definition is {pmeta['definition']!r}, not {a.definition!r}")


def witness_product(rep):
    """A (B) witness's product as a manifest-like row: the release check_witness has found it beside the witness's
    marker under the member's name at the row's digest; check_product_b reads it at that digest."""
    prefix = rep["done"].rsplit("/", 1)[0] + "/" if "/" in rep["done"] else ""
    return {"member": rep["member"], "product": prefix + rep["member"], "product_sha256": rep["product_sha256"]}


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
            if kind == "B":
                run = b_record(root, rep["done"], rep["done_sha256"], "the witness's run record")
                check_free_b(run, members[w["member"]], a, a._entries, "the witness's run record")
                check_product_b(root, witness_product(rep), a, a._release_rows.get(w["member"]), a._released)
            else:
                done = v.strict_json(v.load_hashed(root, rep["done"], rep["done_sha256"], "the witness's done marker"),
                                     "the witness's done marker")
                run = record_of(root, rep["attempt"], done["products"]["run.json"], "the witness's run record")
                check_free(run, members[w["member"]], a, "the witness's run record")
                product = v.listed(done["products"], rep["product_sha256"], "product")
                if producer_binding(run, "the witness's run record") != report["_bindings"][w["member"]]:
                    raise Incomplete("the witness's validation, producer commit or code set is not its member's")
                check_product_b(root, {"member": rep["member"], "product": f"{rep['attempt']}/{product}",
                                       "product_sha256": rep["product_sha256"]}, a, a._release_rows.get(w["member"]),
                                a._released)
            kept.append(w)
        except v.MEMBER_ERRORS as exc:
            out["failed"][f"{w['member']}@{w['attempt']}"] = (
                str(exc) if isinstance(exc, Incomplete) else f"{type(exc).__name__}: {exc}")
    out["witnesses"] = kept
    coverage(out, report)
    return out


def with_b_defaults(a):
    """A shallow copy of the caller's namespace (its class and class-level attributes kept; the caller's object is
    never changed), with the (B) options absent from older callers set to None (delta read, BLOCKER 2)."""
    a = copy.copy(a)
    for opt in ("kind", "input_manifest", "expect_validation_sha256", "part", "expect_part_sha256"):
        if not hasattr(a, opt):
            setattr(a, opt, None)
    return a


def verify(a):
    if a.klass not in v.KIND:
        raise Refused(f"class {a.klass!r} is not one of the declaration's: {sorted(v.KIND)}")
    kind = v.KIND[a.klass]
    a = with_b_defaults(a)
    if a.kind is None and kind != "A":
        raise Refused(f"the 139 roster mode verifies ensemble_data (A) members; {a.klass!r} is ({kind})")
    if a.kind is not None and a.kind != kind:                      # R0: the declaration fixes the kind
        raise Refused(f"--kind {a.kind} but {a.klass!r} is ({kind}) in the declaration")
    b_opts = (a.input_manifest, a.expect_validation_sha256)
    if kind == "B" and (None in b_opts or a.expect_code_sha256 is None):
        raise Refused("--kind B needs --input-manifest, --expect-validation-sha256 and --expect-code-sha256")
    if kind == "A" and b_opts != (None, None):
        raise Refused("--input-manifest and --expect-validation-sha256 are (B) options: not with an (A) class")
    if (a.part is None) != (a.expect_part_sha256 is None):
        raise Refused("--part and --expect-part-sha256 go together")
    if a.part is not None and kind != "A":
        raise Refused("--part is an (A) option")
    if a.definition != DEFINITION:
        raise Refused(f"--roster-139 is for definition {DEFINITION}, not {a.definition!r}: a 135 member's roster is "
                      f"the release roster (ensemble_class_verify.py)")
    for opt in ("expect_roster_sha256", "expect_input_manifest_sha256") + (("expect_validation_sha256",)
                                                                          if kind == "B" else ()):
        if not v.HEX64.fullmatch(getattr(a, opt)):
            raise Refused(f"--{opt.replace('_', '-')} is not 64 hex")
    a._entries = []
    if kind == "B":                                   # R4: the pinned input manifest's digests (C-INPUT)
        raw_inputs = v.pinned(a.input_manifest, a.expect_input_manifest_sha256, "the input manifest")
        try:
            entries = common.input_manifest(raw_inputs, a.definition)
        except common.Refused as exc:
            raise Refused(f"the input manifest: {exc}") from None
        a._entries = entries
    release = v.pinned(v.ROSTER, v.ROSTER_SHA, "the release roster")
    release_rows = v.roster_members(release, a.klass)                # the release roster's form
    a._release_rows, a._released = release_rows, release_digests(release)
    members = roster_139(a, release)
    n_roster, part = len(members), None
    if a.part is not None:
        part = read_part(a, members)
        members = {name: members[name] for name in part["members"]}
    rows = manifest_rows(v.pinned(a.manifest, a.expect_manifest_sha256, "the manifest"), kind)
    outside = sorted(set(rows) - set(members))
    if outside:
        raise Refused(f"{len(outside)} manifest member(s) are not 139 roster members of {a.klass}"
                      f"{' in part ' + part['part'] if part else ''} (C-COMPLETE refuses them): {outside[:5]}")
    expect_code = None
    if a.expect_code_sha256 is not None:
        expect_code = json.loads(Path(a.expect_code_sha256).read_text())
        if not isinstance(expect_code, dict) or not expect_code or not all(
                isinstance(x, str) and v.HEX64.fullmatch(x) for x in expect_code.values()):
            raise Refused("--expect-code-sha256 is not a JSON object of path -> sha256")
    if (a.repeats is None) != (a.expect_repeats_sha256 is None):
        raise Refused("--repeats and --expect-repeats-sha256 go together")
    root = v.Root(a.root)
    report = {"schema": PART_SCHEMA_REPORT if part else "ensemble-class-verify/1", "class": a.klass, "kind": kind, "mode": "roster-139",
              "roster": {"path": str(a.roster_139), "sha256": a.expect_roster_sha256, "members": n_roster,
                         "schema": common.SCHEMA_ROSTER, "definition": a.definition},
              "release_roster": {"path": str(v.ROSTER), "sha256": v.ROSTER_SHA},
              "input_manifest_sha256": a.expect_input_manifest_sha256,
              **({"input_manifest": str(a.input_manifest), "validation_sha256": a.expect_validation_sha256}
                 if kind == "B" else {}),
              "manifest": {"path": str(a.manifest), "sha256": a.expect_manifest_sha256, "rows": len(rows)},
              "missing": sorted(set(members) - set(rows)), "failed": {}, "members": {}, "_bindings": {}}
    if part:
        report["part"] = {"name": part["part"], "path": str(a.part), "sha256": a.expect_part_sha256, "pw": part["pw"],
                          "members": len(members)}
    cache = {}
    try:
        for name in sorted(rows):
            try:
                result = v.check_member(root, rows[name], kind, cache)
                if kind == "B":
                    run = b_record(root, rows[name]["done"], rows[name]["done_sha256"], "the run record")
                    check_free_b(run, members[name], a, a._entries)
                    check_artifacts_b(root, rows[name], a, release_rows.get(name), a._released)
                    result["definition"] = run["definition"]
                else:
                    run = record_of(root, result["attempt"], result["run_record_sha256"], "the run record")
                    check_free(run, members[name], a)
                    binding = producer_binding(run)
                    if part:
                        check_part(binding, part)
                    report["_bindings"][name] = binding
                    result["validation_sha256"], result["producer_commit"] = binding[:2]
                    result["producer_code_sha256"] = code_digest(binding[2])
                    check_artifacts(root, rows[name], a)
                    check_product_b(root, rows[name], a, release_rows.get(name), a._released)
                result["roster_row"] = members[name]
                result["rejected"] = {rel: v.check_rejected(root, rel, kind) for rel in rows[name]["rejected"]}
                report["members"][name] = result
            except v.MEMBER_ERRORS as exc:
                report["failed"][name] = str(exc) if isinstance(exc, Incomplete) else f"{type(exc).__name__}: {exc}"
        # One run, one member (the release verifier's rule): every member sharing a digest or an identity fails.
        shared = {}
        for name, row in rows.items():
            for key in ("product_sha256", "side_sha256", "column_sha256"):
                if row[key] != "-":                   # a (B) member has no column (the release verifier's rule)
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
    bindings = report.pop("_bindings")
    if kind == "A":
        report["producer_code"] = {code_digest(b[2]): b[2] for n, b in sorted(bindings.items()) if n in report["members"]}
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
                            "n_roster": n_roster, "n_expected": len(members), "n_verified": len(report["members"]),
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
    ap.add_argument("--kind", choices=("A", "B"), help="must be the declaration's kind of --class; B for a (B) class")
    ap.add_argument("--input-manifest", type=Path, help="(B) the pinned ensemble-inputs/1 JSON (C-INPUT)")
    ap.add_argument("--expect-validation-sha256", help="(B) the 135 validation done chain's sha256 (C-SAMECODE)")
    ap.add_argument("--part", type=Path, help="(A) an ensemble-class-part/1 file: verify exactly its members")
    ap.add_argument("--expect-part-sha256")
    return ap.parse_args(argv)


def main(argv=None):
    a = parse(argv)
    try:
        if os.path.lexists(a.report):
            raise Refused(f"{a.report} exists")
        report = verify(a)
        v.publish_report(a.report, json.dumps(report, indent=1, sort_keys=True) + "\n")   # exclusive; KI 159
    except (Refused, OSError, ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError,
            zipfile.BadZipFile, EOFError) as exc:
        print(f"REFUSED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    c, r = report["C-COMPLETE"], report["C-REPEAT"]
    scope = f"139 roster, PART {report['part']['name']} of {c['n_roster']}: not the class" if "part" in report else "139 roster"
    print(f"C-COMPLETE {'PASS' if c['pass'] else 'INCOMPLETE'}: {a.klass} ({scope}) {c['n_verified']}/"
          f"{c['n_expected']} verified, {c['n_missing']} missing, {c['n_failed']} failed")
    print(f"C-REPEAT {'PASS' if r['pass'] else 'FAIL'}: {len(r['witnesses'])} witness(es), {len(r['failed'])} failed, "
          f"nodes missing {r['missing_nodes']}, writers missing {r['missing_writers']}")
    return 0 if c["pass"] and r["pass"] else 3


if __name__ == "__main__":
    sys.exit(main())
