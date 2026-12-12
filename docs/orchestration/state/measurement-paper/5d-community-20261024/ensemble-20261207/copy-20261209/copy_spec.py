"""One class's row of copy-specs.json (`ensemble-copy-specs/1`), printed as shell assignments for copy_login.sh and
sbatch_ensemble_copy.sh. Stdlib only:

    python3 -I -B -S copy_spec.py copy-specs.json CLASS STAGE_ROOT

A row names the class's pscratch stage and the class verifier's pinned inputs (for ensemble_copy_list.py), the CFS
copy's directory name and byte cap (for ensemble_copy.py), the HPSS directory and archive name (for ensemble_hpss.sh)
and the three jobs' time limits. Every value must match a strict pattern, so a printed line is safe to `eval`:
absolute paths of [A-Za-z0-9._/+-] with no empty, `.`, `..` or `.tape` component; sha256 as 64 hex; names of
[A-Za-z0-9._-] (no character grep -E reads as an operator, but the dot, which ensemble_hpss.sh escapes); times HH:MM:SS. A row that is missing, has an unknown or missing key, or holds a bad value refuses
(exit 2). The repeats table and its sha256 are both given or both null.
Layout `files` (the 139 inputs with no copy anywhere, the director 2026-12-11): no class verifier, so manifest, report
and repeats are all null; `skip` is []; `context` pins each file to copy, relative to the stage, as
{"sha256": 64 hex, "size": bytes}; root is the stage; the pinned sizes may not exceed cap_bytes. Such a row's list is
fully determined by it: `files_list_sha256` is the sha256 of that canonical list (ensemble_copy.list_text of its
`context` rows), which the job requires of the list it copies (read 1 M1); it is empty for the other layouts. Every path value (the stage, the receipts, the
HPSS directory) is fenced against cov2d's 36 (ensemble_copy.fence), so a row can never name a protected path.

It runs on the LOGIN node too, so it makes no filesystem call on a row's values: the fence is lexical only
(resolve=False; the job's tools re-fence by realpath), and the stage must lie under STAGE_ROOT (the login's pscratch
root, /pscratch/sd/j/josephrb), checked before the fence, so a CFS-rooted value is refused without being touched.
"""
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ensemble_copy as ec  # noqa: E402

SCHEMA = "ensemble-copy-specs/1"
PATH = re.compile(r"^(/[A-Za-z0-9._+-]+)+$")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
CLASS = re.compile(r"^[a-z][a-z0-9_-]{0,40}$")
HEX = re.compile(r"^[0-9a-f]{64}$")
STAGE_ROOT = "/pscratch/sd/j/josephrb"
TL = re.compile(r"^[0-9]{2}:[0-5][0-9]:[0-5][0-9]$")
MODES = ("list", "copy", "hpss")
LAYOUT = re.compile(r"^(reruns|arrays-a|latredump|files)$")
RECEIPT_KEYS = ("manifest", "manifest_sha256", "report", "report_sha256", "repeats", "repeats_sha256")
RELPATH = re.compile(r"^[A-Za-z0-9._+-]+(/[A-Za-z0-9._+-]+)*$")
KEYS = {"layout": LAYOUT, "skip": None, "context": None, "stage": PATH, "root": PATH, "manifest": PATH, "manifest_sha256": HEX, "report": PATH, "report_sha256": HEX,
        "repeats": PATH, "repeats_sha256": HEX, "dest_name": NAME, "cap_bytes": None, "hpss_dir": PATH,
        "archive_name": NAME, "tl": None}


class Refuse(Exception):
    pass


def clean_path(v, k):
    if not isinstance(v, str) or not PATH.fullmatch(v) or any(p in (".", "..", ".tape") for p in v.split("/")[1:]):
        raise Refuse("%s %r is not a clean absolute path" % (k, v))
    return v


def fenced(out, protected):
    """Every path value against cov2d's 36 (ensemble_copy.fence: EQUAL, UNDER or ABOVE), LEXICALLY: no realpath, no
    stat, since this runs on the login node."""
    for k in sorted(out):
        if KEYS.get(k) is PATH and out[k]:
            try:
                ec.fence(out[k], protected, k, resolve=False)
            except ec.Stop as exc:
                raise Refuse(exc.msg)


def row(doc, klass, protected=None, stage_root=STAGE_ROOT):
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA or set(doc) != {"schema", "classes"} or \
            not isinstance(doc["classes"], dict):
        raise Refuse("the specs file is not %s" % SCHEMA)
    if not CLASS.fullmatch(klass):
        raise Refuse("class %r is not a class name" % klass)
    r = doc["classes"].get(klass)
    if not isinstance(r, dict):
        raise Refuse("no row for class %s" % klass)
    if set(r) != set(KEYS):
        raise Refuse("class %s: keys %s, not %s" % (klass, sorted(r), sorted(KEYS)))
    files = r["layout"] == "files"
    if files and any(r[k] is not None for k in RECEIPT_KEYS):
        raise Refuse("class %s: a files row names no manifest, report or repeats (all null)" % klass)
    out = {}
    for k, pat in KEYS.items():
        v = r[k]
        if (k in ("repeats", "repeats_sha256") or (files and k in RECEIPT_KEYS)) and v is None:
            out[k] = ""
        elif pat is PATH:
            out[k] = clean_path(v, k)
        elif pat is not None:
            if not isinstance(v, str) or not pat.fullmatch(v):
                raise Refuse("%s %r does not match %s" % (k, v, pat.pattern))
            out[k] = v
    skip, ctx = r["skip"], r["context"]
    if out["layout"] in ("arrays-a", "latredump"):       # ROOT is the PW: pinned skips and context
        if not isinstance(skip, list) or not skip or not all(isinstance(x, str) and NAME.fullmatch(x) for x in skip) \
                or len(set(skip)) != len(skip):
            raise Refuse("skip must be a non-empty list of distinct top-level names for an %s row" % out["layout"])
        if not isinstance(ctx, dict) or not ctx:
            raise Refuse("context must be a non-empty object for an %s row" % out["layout"])
        for p, h in ctx.items():
            if not RELPATH.fullmatch(p) or any(x in (".", "..", ".tape") for x in p.split("/")) or \
                    not isinstance(h, str) or not HEX.fullmatch(h):
                raise Refuse("context %r: %r is not a clean relative path at a sha256" % (p, h))
            if p.split("/")[0] in skip:
                raise Refuse("context %r lies in a skipped directory" % p)
    elif out["layout"] == "files":
        if skip != []:
            raise Refuse("a files row pins no skip")
        if not isinstance(ctx, dict) or not ctx:
            raise Refuse("context must be a non-empty object for a files row")
        for p, pin in ctx.items():
            if not RELPATH.fullmatch(p) or any(x in (".", "..", ".tape") for x in p.split("/")) or \
                    not isinstance(pin, dict) or set(pin) != {"sha256", "size"} or \
                    not isinstance(pin["sha256"], str) or not HEX.fullmatch(pin["sha256"]) or \
                    type(pin["size"]) is not int or pin["size"] < 0:
                raise Refuse("context %r: %r is not a clean relative path at {sha256, size}" % (p, pin))
        if out["root"] != out["stage"]:
            raise Refuse("a files row's root is its stage")
    elif skip != [] or ctx != {}:
        raise Refuse("a %s row pins no skip and no context" % out["layout"])
    if (out["repeats"] == "") != (out["repeats_sha256"] == ""):
        raise Refuse("repeats and repeats_sha256 must both be given or both be null")
    c = r["cap_bytes"]
    if type(c) is not int or c <= 0:
        raise Refuse("cap_bytes %r is not a positive integer" % (c,))
    out["cap_bytes"] = str(c)
    if out["layout"] == "files" and sum(pin["size"] for pin in ctx.values()) > c:
        raise Refuse("a files row's pinned sizes exceed its cap_bytes")
    out["files_list_sha256"] = hashlib.sha256(ec.list_text(
        [("context", p, pin["size"], pin["sha256"]) for p, pin in ctx.items()]).encode()).hexdigest() \
        if out["layout"] == "files" else ""
    tl = r["tl"]
    if not isinstance(tl, dict) or set(tl) != set(MODES):
        raise Refuse("tl must give exactly %s" % (MODES,))
    for m in MODES:
        if not isinstance(tl[m], str) or not TL.fullmatch(tl[m]) or tl[m] == "00:00:00":
            raise Refuse("tl.%s %r is not HH:MM:SS" % (m, tl[m]))
        out["tl_" + m] = tl[m]
    clean_path(stage_root, "the stage root")
    if not out["stage"].startswith(stage_root + "/"):
        raise Refuse("stage %s is not under the pscratch root %s" % (out["stage"], stage_root))
    for k in ("root",) + (() if files else ("manifest", "report")) + (("repeats",) if out["repeats"] else ()):
        if not (out[k] + "/").startswith(out["stage"] + "/"):
            raise Refuse("%s %s is not under the stage %s" % (k, out[k], out["stage"]))
    fenced(out, ec.protected_paths() if protected is None else protected)
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 3:
        sys.stderr.write("usage: copy_spec.py SPECS CLASS STAGE_ROOT\n")
        return 2
    try:
        with open(argv[0], "rb") as fh:
            doc = json.loads(fh.read().decode("utf-8"))
        out = row(doc, argv[1], stage_root=argv[2])
    except ec.Stop as exc:
        sys.stderr.write("COPY-SPEC REFUSED: %s\n" % exc.msg)
        return 2
    except (Refuse, OSError, ValueError) as exc:
        sys.stderr.write("COPY-SPEC REFUSED: %s\n" % exc)
        return 2
    for k in sorted(out):
        sys.stdout.write("S_%s=%s\n" % (k, out[k]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
