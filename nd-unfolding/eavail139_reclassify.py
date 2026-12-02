#!/usr/bin/env python3
"""Re-classify a committed EAVAIL139 mutation record under the director's setup-error ruling (12-01).

A pure function over the record: no test is re-run, no network is used.

Why this is sound (the director's acceptance, 12-01): the runner that wrote the record (sha ``RUNNER_SHA256``) ran its
BROKEN search over the whole pytest output and every failure's text BEFORE its named-file test. An INVALID whose why is
exactly ``WHY_NO_CASE`` therefore carries proof that the BROKEN search found nothing.

Rules (exactly these four):
1. "killed" stays killed.
2. An INVALID whose why equals ``WHY_NO_CASE`` byte for byte becomes killed only if its ``failures`` hold a case of
   kind "failure" or "error" in one of its named test files (the runner's own stem test). The kill's kind and type
   are recorded.
3. Any other INVALID stays INVALID. That includes a why that differs by a byte and a BROKEN why ("the output names
   ..."); the director accepts or refuses those by name.
4. A SURVIVED stays SURVIVED and is listed in ``findings`` for the director.

The output keeps each mutant's original verdict and why beside the new ones.

Usage: eavail139_reclassify.py <run.json> <out.json>
Exit status: 0 only if the record binds without a ruling (control clean, work clean after, every mutant recorded,
every mutant killed). 1 if it needs the director (survivors or INVALIDs remain). 2 for a refused input.
"""
import hashlib
import json
import sys
from pathlib import Path

SCHEMA_IN = "eavail139-mutation/2"
SCHEMA_OUT = "eavail139-reclassify/1"
KILL_RULE_IN = "failure"
RUNNER_SHA256 = "8c4d9a3788deeb040237814547039582813ccec8e6961a228c5e996091b9b5cb"
WHY_NO_CASE = "no case of the named test files failed (a collection or setup error, or another file)"
KINDS = ("failure", "error")


class Refused(Exception):
    pass


def _named(fail, tests):
    """The runner's own named-file test: a test file's stem is one dotted part of the case's classname."""
    stems = [Path(t).stem for t in tests]
    return any(st in str(fail.get("classname", "")).split(".") for st in stems)


def reclassify_mutant(m):
    """One mutant record -> its re-classified record (the original fields are kept, the new ones added)."""
    out = dict(m)
    v, why = m.get("verdict"), m.get("why")
    out["original_verdict"], out["original_why"] = v, why
    out["kill_kind"] = out["kill_type"] = None
    if v == "killed":
        out["rule"] = 1
    elif v == "INVALID" and why == WHY_NO_CASE:
        named = [f for f in m.get("failures", []) if f.get("kind") in KINDS and _named(f, m.get("tests", []))]
        if named:
            v, why = "killed", (f"{named[0]['classname']}::{named[0]['case']} {named[0]['kind']} {named[0]['type']}"
                                " (re-classified: a setup or failing case in a named file; the BROKEN search found"
                                " nothing)")
            out["kill_kind"], out["kill_type"] = named[0]["kind"], named[0]["type"]
        out["rule"] = 2
    elif v == "INVALID":
        out["rule"] = 3
    elif v == "SURVIVED":
        out["rule"] = 4
    else:
        raise Refused(f"mutant {m.get('name')!r}: no verdict this re-classifier knows ({v!r}; {m.get('error')!r})")
    out["verdict"], out["why"] = v, why
    return out


def reclassify(rec):
    """A whole record -> the re-classified record. Refuses a record this proof does not cover."""
    if rec.get("schema") != SCHEMA_IN:
        raise Refused(f"schema {rec.get('schema')!r} is not {SCHEMA_IN}")
    if rec.get("kill_rule") != KILL_RULE_IN:
        raise Refused(f"kill_rule {rec.get('kill_rule')!r} is not {KILL_RULE_IN!r}")
    if rec.get("runner_sha256") != RUNNER_SHA256:
        raise Refused(f"runner_sha256 {rec.get('runner_sha256')!r} is not the runner whose BROKEN-first order this"
                      f" proof relies on ({RUNNER_SHA256})")
    if "ended" not in rec or "total" not in rec:
        raise Refused("the record has no end (the run did not finish)")
    ms = rec.get("mutants", [])
    if rec["total"] != len(ms):
        raise Refused(f"total {rec['total']} != {len(ms)} recorded mutants")
    names = [m.get("name") for m in ms]
    if len(set(names)) != len(names):
        raise Refused("a mutant name is recorded twice")
    new = [reclassify_mutant(m) for m in ms]
    count = {k: sum(m["verdict"] == k for m in new) for k in ("killed", "INVALID", "SURVIVED")}
    control_clean = rec.get("control", {}).get("rc") == 0
    work_clean = rec.get("work_clean_after") is True
    return {
        "schema": SCHEMA_OUT,
        "source": {k: rec.get(k) for k in ("schema", "kill_rule", "head", "runner_sha256", "started", "ended",
                                           "killed", "total", "work_clean_after")},
        "control_rc": rec.get("control", {}).get("rc"),
        "control_clean": control_clean,
        "work_clean_after": work_clean,
        "counts": count,
        "total": len(new),
        "changed": [m["name"] for m in new if m["verdict"] != m["original_verdict"]],
        "findings": [m["name"] for m in new if m["verdict"] == "SURVIVED"],
        "invalid_for_ruling": [{"name": m["name"], "why": m["why"]} for m in new if m["verdict"] == "INVALID"],
        "binds_without_ruling": control_clean and work_clean and count["killed"] == len(new) and len(new) > 0,
        "mutants": new,
    }


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 2:
        print("usage: eavail139_reclassify.py <run.json> <out.json>", file=sys.stderr)
        return 2
    src, dst = Path(argv[0]), Path(argv[1])
    if dst.exists() or dst.is_symlink():
        print(f"refusing to overwrite {dst}", file=sys.stderr)
        return 2
    try:
        data = src.read_bytes()
        out = reclassify(json.loads(data))
    except (Refused, OSError, ValueError) as e:
        print(f"[REFUSED] {e}", file=sys.stderr)
        return 2
    out["input_sha256"] = hashlib.sha256(data).hexdigest()
    out["reclassifier_sha256"] = sha256(Path(__file__).resolve())
    with open(dst, "x") as f:
        f.write(json.dumps(out, indent=1) + "\n")
    c = out["counts"]
    print(f"{c['killed']}/{out['total']} killed, {c['INVALID']} INVALID, {c['SURVIVED']} SURVIVED;"
          f" changed {len(out['changed'])}; control clean {out['control_clean']};"
          f" binds without a ruling: {out['binds_without_ruling']}")
    for n in out["findings"]:
        print(f"[FINDING] {n} SURVIVED")
    for x in out["invalid_for_ruling"]:
        print(f"[INVALID] {x['name']}: {x['why']}")
    return 0 if out["binds_without_ruling"] else 1


if __name__ == "__main__":
    sys.exit(main())
