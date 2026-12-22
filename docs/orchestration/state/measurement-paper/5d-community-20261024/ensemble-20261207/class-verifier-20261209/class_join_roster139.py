#!/usr/bin/env python3
"""Join the verified parts of one definition-139 (A) class into the class's verdict (SETA139-VERIFY-1222).

    python3 -B class_join_roster139.py --spec JOIN.json --expect-spec-sha256 SHA --out VERDICT.json

A class whose members were produced in several PWs is verified one PW at a time by class_verify_roster139.py: a set A
batch against its own roster file, a run-period PW with a ``--part`` file. No such report is the class's verdict. This
tool reads the committed reports and gives that verdict. It reads no product and connects nowhere.

THE SPEC (``ensemble-class-join/1``) has exactly the keys schema, class, definition and parts. Each part has exactly the
keys name, report, roster and part; report and roster are {path, sha256} from the checkout's root, and part is the same
or null. The spec, the reports, the rosters and the part files must each be at their sha256 AND tracked in this checkout
at those bytes (class_verify_roster139.read_tracked), so the verdict rests on committed files only.

What the class must hold is NOT in the spec. It is in RULES below, by class:
- ``C_stat set A``: exactly data_b<b>_j<b+100> for b = 1..2000, on ONE producer code set and ONE wrapper code set;
- ``C_PL,5D``: exactly the 33 rows of the committed periods roster at its sha256; its parts may be on different code
  sets (the KI-113 fix), and the verdict names each part's.

REFUSED (exit 2): a pin, a form or a tracking failure; a class with no rule.
INCOMPLETE (exit 3), each problem listed:
- a report that is not a passing (A) roster-139 report of this class and definition, at its part's roster and part file;
- a part with a missing, failed or uncounted member, or a member not of the part's roster row;
- a part on more than one validation, producer commit or producer code set;
- parts on different input manifests or release rosters;
- a member name or a product identity in two parts;
- a union that is not exactly the class's members;
- more than one producer or wrapper code set in a class whose rule is one.
The verdict carries each part's validation sha256, producer commit and code set digests. Exit 0 is the class's PASS.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import class_verify_roster139 as r  # noqa: E402

v = r.v
Refused, Incomplete = r.Refused, r.Incomplete
SCHEMA = "ensemble-class-join/1"
SCHEMA_VERDICT = "ensemble-class-join-verdict/1"
SPEC_KEYS = {"schema", "class", "definition", "parts"}
ROW_KEYS = {"name", "report", "roster", "part"}
PLAIN = re.compile(r"[A-Za-z0-9._-]+")
PERIODS_ROSTER_SHA = "77e037c90fac3016316409b3c7ccda0d816dc49be36d01f46f4e97ca4f80344c"
#: class -> what the joined class must be. ``pairs``: the data replicas b (stem data_b<b>_j<b+100>), both ends
#: included; ``roster``: every row of the class in the roster at this sha256, which every part must then use.
RULES = {"C_stat set A": {"pairs": (1, 2000), "one_code": True},
         "C_PL,5D": {"roster": PERIODS_ROSTER_SHA, "one_code": False}}


def tracked(ref, what):
    """The bytes of a {path, sha256} reference: a plain path from the checkout's root, at its sha256, tracked."""
    if not (isinstance(ref, dict) and set(ref) == {"path", "sha256"} and all(isinstance(x, str) for x in ref.values())
            and v.HEX64.fullmatch(ref["sha256"])):
        raise Refused(f"{what} is not {{path, sha256}}")
    p = PurePosixPath(ref["path"])
    if p.is_absolute() or ".." in p.parts or str(p) != ref["path"]:
        raise Refused(f"{what}'s path {ref['path']!r} is not a plain path from the checkout's root")
    try:
        return r.read_tracked(Path(r.TRACKED_REPO) / p, ref["sha256"])
    except Refused as exc:
        raise Refused(f"{what}: {exc}") from None


def read_spec(path, digest):
    raw = v.pinned(path, digest, "the join spec")
    try:
        r.read_tracked(Path(path), digest)
    except Refused as exc:
        raise Refused(f"the join spec: {exc}") from None
    spec = v.strict_json(raw, "the join spec")
    if set(spec) != SPEC_KEYS or spec["schema"] != SCHEMA:
        raise Refused(f"the join spec is not {SCHEMA} with exactly the keys {sorted(SPEC_KEYS)}")
    if spec["definition"] != r.DEFINITION:
        raise Refused(f"the join spec's definition is {spec['definition']!r}, not {r.DEFINITION!r}")
    if not isinstance(spec["class"], str) or spec["class"] not in RULES:
        raise Refused(f"no join rule for class {spec['class']!r} (RULES: {sorted(RULES)})")
    parts = spec["parts"]
    if not isinstance(parts, list) or len(parts) < 2 or not all(isinstance(p, dict) and set(p) == ROW_KEYS for p in parts):
        raise Refused(f"the join spec's parts are not two or more objects with exactly the keys {sorted(ROW_KEYS)}")
    names = [p["name"] for p in parts]
    if not all(isinstance(n, str) and PLAIN.fullmatch(n) for n in names) or len(set(names)) != len(names):
        raise Refused("the join spec's part names are not distinct plain names")
    return spec


def expected_members(klass, rosters):
    """The class's member file names, by its rule. ``rosters``: sha256 -> bytes, the parts' rosters as read."""
    rule = RULES[klass]
    if "pairs" in rule:
        lo, hi = rule["pairs"]
        return {f"data_b{b}_j{b + 100}.npz" for b in range(lo, hi + 1)}
    if set(rosters) != {rule["roster"]}:
        raise Refused(f"class {klass}'s parts must all use the roster {rule['roster']}, not {sorted(rosters)}")
    return set(r.roster_rows_139(rosters[rule["roster"]], r.DEFINITION, klass))


def one(values, what):
    """The single value of a set, or Incomplete."""
    values = set(values)
    if len(values) != 1:
        raise Incomplete(f"{len(values)} {what}, not one")
    return values.pop()


def check_part_report(klass, entry, report, roster_raw, part):
    """One part's report: a passing class_verify_roster139 (A) report over exactly this part's members. Returns the
    part's summary (with its members)."""
    is_part = part is not None
    want = {"schema": r.PART_SCHEMA_REPORT if is_part else "ensemble-class-verify/1", "class": klass, "kind": "A",
            "mode": "roster-139"}
    for key, exp in want.items():
        if report.get(key) != exp:
            raise Incomplete(f"the report's {key} is {report.get(key)!r}, not {exp!r}")
    ros = report.get("roster") or {}
    if (ros.get("sha256"), ros.get("definition")) != (entry["roster"]["sha256"], r.DEFINITION):
        raise Incomplete("the report's roster is not the part's roster at definition 139")
    rows = r.roster_rows_139(roster_raw, r.DEFINITION, klass)
    names = set(rows)
    if is_part:
        got = report.get("part") or {}
        if (got.get("name"), got.get("sha256"), got.get("pw")) != (part["part"], entry["part"]["sha256"], part["pw"]):
            raise Incomplete("the report's part is not the spec's part file")
        for key, exp in (("class", klass), ("definition", r.DEFINITION), ("roster_sha256", entry["roster"]["sha256"])):
            if part[key] != exp:
                raise Incomplete(f"the part file's {key} is {part[key]!r}, not {exp!r}")
        names = set(part["members"])
        if not names <= set(rows):
            raise Incomplete(f"the part file names {len(names - set(rows))} member(s) outside its roster")
    elif "part" in report:
        raise Incomplete("the report is a part's, and the spec names no part file")
    c, rep, members = report.get("C-COMPLETE") or {}, report.get("C-REPEAT") or {}, report.get("members")
    if c.get("pass") is not True or rep.get("pass") is not True:
        raise Incomplete(f"C-COMPLETE is {c.get('pass')!r} and C-REPEAT is {rep.get('pass')!r}: both must pass")
    if report.get("missing") != [] or report.get("failed") != {} or "code_error" in report:
        raise Incomplete("the report lists missing members, failed members or a code error")
    if not isinstance(members, dict) or set(members) != names:
        n = len(set(members or ()) ^ names)
        raise Incomplete(f"the report's members are not the part's: {n} name(s) differ")
    if (c.get("n_verified"), c.get("n_missing"), c.get("n_failed")) != (len(names), 0, 0):
        raise Incomplete("the report's counts are not its members'")
    wrong = sorted(n for n, m in members.items() if m.get("roster_row") != rows[n])
    if wrong:
        raise Incomplete(f"{len(wrong)} member(s) do not carry their roster row: {wrong[:5]}")
    for name, m in members.items():
        for key in ("product_identity_sha256", "validation_sha256", "producer_code_sha256"):
            if not isinstance(m.get(key), str) or not v.HEX64.fullmatch(m[key]):
                raise Incomplete(f"{name} has no {key}")
    codes = report.get("producer_code")
    if not isinstance(codes, dict) or any(not r.is_code_set(c) or r.code_digest(c) != d for d, c in codes.items()):
        raise Incomplete("the report's producer code sets are not at their digests")
    code = one((m["producer_code_sha256"] for m in members.values()), "producer code sets in the part")
    if set(codes) != {code}:
        raise Incomplete("the report's producer code sets are not its members'")
    wrapper = report.get("code_sha256")
    if report.get("code_uniform") is not True or not isinstance(wrapper, dict) or not wrapper:
        raise Incomplete("the report has no uniform wrapper code set")
    out = {"name": entry["name"], "report": entry["report"], "roster": entry["roster"], "part": entry["part"],
           "n_members": len(names), "witnesses": len(rep.get("witnesses") or ()),
           "validation_sha256": one((m["validation_sha256"] for m in members.values()), "validations in the part"),
           "producer_commit": one((m.get("producer_commit") for m in members.values()), "producer commits in the part"),
           "producer_code_sha256": code, "wrapper_code_sha256": r.code_digest(wrapper),
           "input_manifest_sha256": report.get("input_manifest_sha256"),
           "release_roster_sha256": (report.get("release_roster") or {}).get("sha256")}
    if not isinstance(out["producer_commit"], str) or not r.COMMIT.fullmatch(out["producer_commit"]):
        raise Incomplete("the part's producer commit is not 40 hex")
    if is_part and (out["validation_sha256"], out["producer_commit"], codes[code]) != (
            part["validation"]["sha256"], part["producer_commit"], part["producer_code"]):
        raise Incomplete("the report's validation, producer commit or code set is not the part file's")
    return out, members


def join(spec):
    """The verdict of a read spec. Refused raises; every other problem is listed."""
    klass, problems, parts, rosters, owner, identity = spec["class"], [], [], {}, {}, {}
    loaded = []
    for entry in spec["parts"]:                       # every pin first: a refusal never depends on another part's content
        what = f"part {entry['name']}"
        raw = tracked(entry["report"], f"{what}'s report")
        roster = tracked(entry["roster"], f"{what}'s roster")
        part = None if entry["part"] is None else r.part_doc(tracked(entry["part"], f"{what}'s part file"))
        rosters[entry["roster"]["sha256"]] = roster
        loaded.append((entry, raw, roster, part))
    want = expected_members(klass, rosters)
    for entry, raw, roster, part in loaded:
        try:
            summary, members = check_part_report(klass, entry, v.strict_json(raw, "the report"), roster, part)
        except (Incomplete, ValueError, TypeError, AttributeError, KeyError) as exc:
            problems.append(f"part {entry['name']}: {exc}")
            continue
        parts.append(summary)
        for name, m in sorted(members.items()):
            owner.setdefault(name, []).append(entry["name"])
            identity.setdefault(m["product_identity_sha256"], []).append(f"{entry['name']}:{name}")
    twice = sorted(n for n, o in owner.items() if len(o) > 1)
    if twice:
        problems.append(f"{len(twice)} member(s) in more than one part: {twice[:5]}")
    shared = sorted(x for x in identity.values() if len(x) > 1)
    if shared:
        problems.append(f"{len(shared)} product identit(ies) held by more than one member: {shared[:3]}")
    missing, extra = sorted(want - set(owner)), sorted(set(owner) - want)
    if missing or extra:
        problems.append(f"the union is not the class: {len(missing)} missing {missing[:5]}, {len(extra)} extra {extra[:5]}")
    same = ["input_manifest_sha256", "release_roster_sha256"]
    if RULES[klass]["one_code"]:
        same += ["producer_code_sha256", "wrapper_code_sha256"]
    for key in same:
        values = {p[key] for p in parts}
        if len(values) > 1 or None in values:
            problems.append(f"the parts have {len(values)} values of {key}, not one recorded value")
    return {"schema": SCHEMA_VERDICT, "class": klass, "definition": r.DEFINITION, "pass": not problems,
            "n_expected": len(want), "n_members": len(owner), "one_code": RULES[klass]["one_code"], "parts": parts,
            "problems": problems}


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--spec", type=Path, required=True)
    ap.add_argument("--expect-spec-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True, help="the verdict, a new file")
    a = ap.parse_args(argv)
    try:
        verdict = dict(join(read_spec(a.spec, a.expect_spec_sha256)),
                       spec={"path": str(a.spec), "sha256": a.expect_spec_sha256},
                       tool_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        with a.out.open("x") as fh:
            json.dump(verdict, fh, indent=1, sort_keys=True)
            fh.write("\n")
    except (Refused, Incomplete, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"REFUSED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    for p in verdict["parts"]:
        print(f"part {p['name']}: {p['n_members']} members, validation {p['validation_sha256']}, producer "
              f"{p['producer_commit']}, producer code {p['producer_code_sha256']}")
    for line in verdict["problems"]:
        print(f"PROBLEM: {line}")
    print(f"C-JOIN {'PASS' if verdict['pass'] else 'INCOMPLETE'}: {verdict['class']} at 139, {verdict['n_members']} of "
          f"{verdict['n_expected']} members in {len(verdict['parts'])} part(s)")
    return 0 if verdict["pass"] else 3


if __name__ == "__main__":
    sys.exit(main())
