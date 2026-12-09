"""ENSEMBLE §7 item 3, the copy list: every file of one VERIFIED class, for ensemble_copy.py.

    python3 -I -B ensemble_copy_list.py --class K --stage STAGE --root STAGE/reruns/<class> \\
        --manifest M.tsv --expect-manifest-sha256 SHA --report R.json --expect-report-sha256 SHA \\
        [--repeats R.tsv --expect-repeats-sha256 SHA] --out LIST.tsv

It reads only what the class verifier already verified, and it runs where the verifier ran (on the class's stage, in a
job). It writes an `ensemble-copy-list/1` TSV (ensemble_copy.LIST_COLUMNS) with paths relative to STAGE.

THE REPORT must be the class verifier's PASS for exactly these inputs:
- `ensemble-class-verify/1` for --class, at the frozen roster's sha256;
- for this manifest's sha256 (and this repeats table's, or none);
- C-COMPLETE and C-REPEAT both passing, with nothing missing or failed;
- every manifest member verified, at the manifest's attempt;
- exactly the witnesses of the repeats table.

THE ROWS:
- `evidence`: for each accepted attempt and each witness attempt, its done marker (at the manifest's or repeats
  table's digest), its SHA256SUMS (at the marker's `sha256sums_sha256`) and every file the marker lists (at the listed
  digest). Names follow ensemble_class_verify.layout. A path two attempts list (one invocation, several members) must
  carry one digest.
- `rejected`: every regular file under each rejected attempt's directory, with sha256 "-" (the grader sets them
  aside unread; the copy keeps them).
- `receipt`: the manifest, the report and the repeats table, at their pinned digests. Each must lie under STAGE.

THE CENSUS: every entry under --root, walked by lstat (no symlink followed). It must hold only directories and
regular files, and its regular files must be EXACTLY the evidence and rejected rows. Nothing is left behind, and
nothing unlisted is copied.

THE FENCE (ensemble_copy.fence): STAGE, --root, the receipts and every row's path are disjoint from cov2d's 36, as
written and by realpath, with no .tape component. It runs before any file under --root is opened.

Exit 0: the list is written (exclusively), with its sha256 printed. 2: refused. Nothing is copied here.
"""
import argparse
import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "class-verifier-20261209"))
import ensemble_copy as ec  # noqa: E402
import ensemble_class_verify as v  # noqa: E402

REPORT_SCHEMA = "ensemble-class-verify/1"


class Refused(Exception):
    pass


def pinned(stage, rel, digest, what):
    """STAGE/rel at its digest: every directory from the root to it lstat'd (no symlink), the file opened O_NOFOLLOW."""
    ec.lstat_dirs(stage, rel.split("/")[:-1], what)
    raw = ec.read_regular(stage + "/" + rel, what)
    got = hashlib.sha256(raw).hexdigest()
    path = stage + "/" + rel
    if got != digest:
        raise Refused("%s %s is %s, not %s" % (what, path, got, digest))
    return raw


def plain(path, what):
    """``path`` as written: absolute and already normalized (a '..' or '.' spelling refuses rather than being folded,
    so the path fenced is the path opened)."""
    p = str(path)
    if not p.startswith("/") or os.path.normpath(p) != p:
        raise Refused("%s %r is not an absolute, normalized path" % (what, p))
    return p


def under(stage, path, what):
    """``path``'s position relative to STAGE, both absolute and normalized as written, path strictly under stage."""
    p = plain(path, what)
    if not p.startswith(stage + "/"):
        raise Refused("%s %s is not under --stage %s" % (what, p, stage))
    return p[len(stage) + 1:]


def check_report(rep, a, rows, reps, manifest_sha):
    want = {"schema": REPORT_SCHEMA, "class": a.klass}
    for k, w in want.items():
        if rep.get(k) != w:
            raise Refused("the report's %s is %r, not %r" % (k, rep.get(k), w))
    if (rep.get("roster") or {}).get("sha256") != v.ROSTER_SHA:
        raise Refused("the report is not on the frozen roster %s" % v.ROSTER_SHA)
    if (rep.get("manifest") or {}).get("sha256") != manifest_sha:
        raise Refused("the report is not this manifest's (%s)" % manifest_sha)
    cc, cr = rep.get("C-COMPLETE") or {}, rep.get("C-REPEAT") or {}
    if cc.get("pass") is not True or cr.get("pass") is not True or rep.get("failed") or rep.get("missing"):
        raise Refused("the report is not a C-COMPLETE and C-REPEAT PASS with nothing failed or missing")
    members = rep.get("members") or {}
    if set(members) != set(rows):
        raise Refused("the report's verified members are not the manifest's members")
    for name, row in rows.items():
        if members[name].get("attempt") != row["attempt"]:
            raise Refused("%s: the report's attempt is not the manifest's" % name)
    got_reps = (cr.get("repeats") or {}).get("sha256")
    if got_reps != (a.expect_repeats_sha256 if a.repeats is not None else None):
        raise Refused("the report's repeats table is %r, not this one" % got_reps)
    witnesses = sorted((w.get("member"), w.get("attempt")) for w in cr.get("witnesses") or ())
    if witnesses != sorted((r["member"], r["attempt"]) for r in reps):
        raise Refused("the report's witnesses are not the repeats table's rows")


def evidence(root, kind, done_rel, done_sha):
    """An attempt's marker, SHA256SUMS and listed files: rel -> sha256, read from the bytes hashed."""
    raw = v.load_hashed(root, done_rel, done_sha, "the done marker")
    marker = v.strict_json(raw, "the done marker")
    sums_name, _ = v.layout(kind, done_rel, marker)
    ddir = done_rel.rsplit("/", 1)[0]
    out = {done_rel: done_sha, ddir + "/" + sums_name: marker.get("sha256sums_sha256")}
    products = marker.get("products")
    if not isinstance(products, dict) or not products:
        raise Refused("%s lists no products" % done_rel)
    for rel, digest in products.items():
        out[ddir + "/" + v.plain(rel)] = digest
    for rel, digest in out.items():
        if not isinstance(digest, str) or len(digest) != 64 or not set(digest) <= ec.HEX:
            raise Refused("%s: %s has no sha256" % (done_rel, rel))
    return out


def census(root_path, protected):
    """Every regular file under root (relative paths), walked by lstat; anything not a directory or regular file
    refuses. Each directory is fenced (no .tape component, no protected relation) before it is listed."""
    files = []

    def walk(rel):
        here = os.path.join(root_path, rel) if rel else root_path
        ec.fence(here, protected, "the census directory " + (rel or "."))
        for name in sorted(os.listdir(here)):
            r = rel + "/" + name if rel else name
            s = os.lstat(os.path.join(root_path, r))
            if stat.S_ISDIR(s.st_mode):
                walk(r)
            elif stat.S_ISREG(s.st_mode):
                files.append((r, s.st_size))
            else:
                raise Refused("CENSUS: %s is neither a directory nor a regular file (mode %o)" % (r, s.st_mode))
    walk("")
    return dict(files)


def slug(klass):
    """The launch chain's spelling of a class: lowercase, every run of other characters one '-'."""
    return re.sub(r"[^a-z0-9]+", "-", klass.lower()).strip("-")


def resolve_class(name):
    """The declaration's class for ``name``: the exact name, or its slug (which must name exactly one class)."""
    if name in v.KIND:
        return name
    hits = [k for k in v.KIND if slug(k) == name]
    if len(hits) != 1:
        raise Refused("class %r is not one of the declaration's (nor exactly one class's slug)" % name)
    return hits[0]


def build(a, protected=None):
    protected = ec.protected_paths() if protected is None else protected
    a.klass = resolve_class(a.klass)
    if a.klass not in v.KIND:
        raise Refused("class %r is not one of the declaration's" % a.klass)
    kind = v.KIND[a.klass]
    if (a.repeats is None) != (a.expect_repeats_sha256 is None):
        raise Refused("--repeats and --expect-repeats-sha256 go together")
    stage = plain(a.stage, "--stage")
    root_rel = under(stage, a.root, "--root")
    ec.fence(stage, protected, "--stage")
    ec.fence(stage + "/" + root_rel, protected, "--root")
    receipts = [("manifest", a.manifest, a.expect_manifest_sha256), ("report", a.report, a.expect_report_sha256)]
    if a.repeats is not None:
        receipts.append(("repeats", a.repeats, a.expect_repeats_sha256))
    rec_rows, raws = [], {}
    for what, path, digest in receipts:
        rel = under(stage, path, "the " + what)
        ec.fence(stage + "/" + rel, protected, "the " + what)
        raws[what] = pinned(stage, rel, digest, "the " + what)
        rec_rows.append(("receipt", rel, len(raws[what]), digest))
    rows = v.manifest_rows(raws["manifest"], kind)
    reps = v.repeats_rows(raws["repeats"], kind, rows) if a.repeats is not None else []
    rep = json.loads(raws["report"])
    if not isinstance(rep, dict):
        raise Refused("the report is not a JSON object")
    check_report(rep, a, rows, reps, a.expect_manifest_sha256)
    root = v.Root(stage + "/" + root_rel)
    try:
        listed = {}
        sources = [(r["done"], r["done_sha256"]) for r in rows.values()] + [(r["done"], r["done_sha256"]) for r in reps]
        for done_rel, done_sha in sorted(set(sources)):
            for rel, digest in evidence(root, kind, done_rel, done_sha).items():
                if listed.setdefault(rel, digest) != digest:
                    raise Refused("%s is listed at two digests" % rel)
    finally:
        root.close()
    files = census(stage + "/" + root_rel, protected)
    rejected = sorted({att for r in rows.values() for att in r["rejected"]})
    out = []
    for rel, size in sorted(files.items()):
        ec.fence(stage + "/" + root_rel + "/" + rel, protected, "the census file " + rel)
        if rel in listed:
            out.append(("evidence", root_rel + "/" + rel, size, listed.pop(rel)))
        elif any(rel.startswith(att + "/") for att in rejected):
            out.append(("rejected", root_rel + "/" + rel, size, "-"))
        else:
            raise Refused("CENSUS: %s is neither evidence nor under a rejected attempt" % rel)
    if listed:
        raise Refused("evidence files missing from the census: %s" % sorted(listed)[:5])
    for att in rejected:
        if not any(r[1].startswith(root_rel + "/" + att + "/") for r in out):
            raise Refused("rejected attempt %s holds no file" % att)
    paths = {r[1] for r in out}
    for r in rec_rows:
        if r[1] in paths:
            raise Refused("the %s is also a file of the class root" % r[1])
    return ec.list_text(out + rec_rows)


def parse(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--class", dest="klass", required=True)
    ap.add_argument("--stage", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--expect-manifest-sha256", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--expect-report-sha256", required=True)
    ap.add_argument("--repeats")
    ap.add_argument("--expect-repeats-sha256")
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


ERRORS = (Refused, ec.Stop, v.Refused, v.Incomplete, OSError, ValueError, KeyError, TypeError, AttributeError,
          UnicodeDecodeError)


def main(argv=None, protected=None):
    a = parse(argv)
    try:
        protected = ec.protected_paths() if protected is None else protected
        ec.fence(plain(a.out, "--out"), protected, "--out", resolve=False)
        ec.lstat_dirs(os.path.dirname(a.out), (), "--out's directory")     # no link followed, no realpath()
        if os.path.lexists(a.out):
            raise Refused("%s exists" % a.out)
        text = build(a, protected)
        ec.parse_list(text.encode())                  # the writer's output is the reader's format
        with open(a.out, "x") as fh:
            fh.write(text)
    except ERRORS as exc:
        msg = exc.msg if isinstance(exc, ec.Stop) else str(exc)
        print("REFUSED: %s: %s" % (type(exc).__name__, msg), file=sys.stderr)
        return 2
    print("ENS-COPY-LIST %s rows=%d sha256=%s" % (a.out, text.count("\n") - 2, hashlib.sha256(text.encode()).hexdigest()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
