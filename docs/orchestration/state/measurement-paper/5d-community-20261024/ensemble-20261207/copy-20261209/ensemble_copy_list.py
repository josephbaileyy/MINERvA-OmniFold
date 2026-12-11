"""ENSEMBLE §7 item 3, the copy list: every file of one VERIFIED class, for ensemble_copy.py.

    python3 -I -B ensemble_copy_list.py --class K --layout reruns|arrays-a --stage STAGE --root ROOT \\
        --manifest M.tsv --expect-manifest-sha256 SHA --report R.json --expect-report-sha256 SHA \\
        [--repeats R.tsv --expect-repeats-sha256 SHA] --out LIST.tsv

THE LAYOUT names the class root's shape:
- `reruns`: ROOT is strictly under STAGE (STAGE/reruns/<class>) and holds only the class's attempts.
- `arrays-a`: ROOT is STAGE, the arrays-a production work directory (PW) that the class verifier ran on
  (verify-arrays-20261211). Besides the attempts it holds the run's own records, which are copied as `context` rows
  (CONTEXT_ARRAYS_A, exact names), and two kinds of top-level directory that are skipped BY DECLARATION
  (SKIP_ARRAYS_A): `deploy/` (the clone at M) and `verify-<UTC>/` (a class verification's directory; its out/
  receipts are listed as `receipt` rows). Nothing else is skipped: any other file must be evidence, rejected or
  context, or the list refuses.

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
- `context` (arrays-a only): a run record of the PW named in CONTEXT_ARRAYS_A, or a task log
  `<main|repeat>/task-N/logs/<stem>.<out|err>` of an attempt `<main|repeat>/task-N/<stem>` in the manifest or the
  repeats table, at the sha256 read here.

THE CENSUS: every entry under --root, walked by lstat (no symlink followed), except the arrays-a layout's declared
top-level directories, which are not entered (each must be a real directory, not a link or a file; the skipped names
are printed). It must hold only directories and regular files, and its regular files must be EXACTLY the evidence,
rejected and (arrays-a) context rows. Nothing else is left behind, and nothing unlisted is copied.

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
LAYOUTS = ("reruns", "arrays-a")
# arrays-a (verify-arrays-20261211): the PW's own records, by exact name (login_arrays_a.sh, sbatch_arrays_a.sh,
# run_arrays_a.py at the production M); each is copied as a `context` row at the digest read at list time
CONTEXT_ARRAYS_A = re.compile(
    r"(bound\.sha256|(first|main|repeat)\.jobid|job/sbatch_arrays_a\.sh|preflight/preflight\.json"
    r"|tables/arrays-a-[a-z0-9_-]+\.json|first/arrays-run\.json|first/table/of_inputs_5d\.table\.npz"
    r"|first/logs-table/make-table\.(out|err)|(main|repeat)/task-[0-9]+/arrays-run\.json"
    r"|logs/(login\.log|tee\.rc|ensarra_first_[a-z0-9]+_[0-9]+\.out|ensarra_(main|rep)_[a-z0-9]+_[0-9]+_[0-9]+\.out"
    r"|env-first-[0-9]+-x\.log|env-(main|repeat)-[0-9]+-[0-9]+\.log))")
TASK_LOG = re.compile(r"((main|repeat)/task-[0-9]+)/logs/([A-Za-z0-9_.+-]+)\.(out|err)")
SKIP_ARRAYS_A = re.compile(r"deploy|verify-[0-9]{8}T[0-9]{6}Z")      # top-level directories only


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


def census(root_path, protected, skip=None, skipped=None):
    """Every regular file under root (relative paths), walked by lstat; anything not a directory or regular file
    refuses. Each directory is fenced (no .tape component, no protected relation) before it is listed. ``skip`` (a
    compiled pattern) names TOP-LEVEL directories that are not entered: a name it matches must be a real directory
    (lstat), and is appended to ``skipped``."""
    files = []

    def walk(rel):
        here = os.path.join(root_path, rel) if rel else root_path
        ec.fence(here, protected, "the census directory " + (rel or "."))
        for name in sorted(os.listdir(here)):
            r = rel + "/" + name if rel else name
            s = os.lstat(os.path.join(root_path, r))
            if not rel and skip is not None and skip.fullmatch(name):
                if not stat.S_ISDIR(s.st_mode):
                    raise Refused("CENSUS: %s is a declared skip but not a directory (mode %o)" % (r, s.st_mode))
                skipped.append(r)
            elif stat.S_ISDIR(s.st_mode):
                walk(r)
            elif stat.S_ISREG(s.st_mode):
                files.append((r, s.st_size))
            else:
                raise Refused("CENSUS: %s is neither a directory nor a regular file (mode %o)" % (r, s.st_mode))
    walk("")
    return dict(files)


def context(rel, attempts):
    """Whether ``rel`` (relative to the PW) is a declared arrays-a context file: a CONTEXT_ARRAYS_A name, or the
    .out/.err task log of one of the class's attempts (the manifest's or the repeats table's)."""
    if CONTEXT_ARRAYS_A.fullmatch(rel):
        return True
    m = TASK_LOG.fullmatch(rel)
    return bool(m) and m.group(1) + "/" + m.group(3) in attempts


def context_sha(root_abs, rel, size):
    """A context file's sha256, streamed (O_NOFOLLOW, every directory lstat'd); its size must be the census's."""
    ec.lstat_dirs(root_abs, rel.split("/")[:-1], "the context file " + rel)
    path = root_abs + "/" + rel
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | ec.NOATIME)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size != size:
            raise Refused("the context file %s changed after the census" % rel)
        h, n = hashlib.sha256(), 0
        while True:
            b = os.read(fd, ec.CHUNK)
            if not b:
                break
            h.update(b)
            n += len(b)
    finally:
        os.close(fd)
    if n != size:
        raise Refused("the context file %s read %d bytes, not %d" % (rel, n, size))
    return h.hexdigest()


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
    if a.layout not in LAYOUTS:
        raise Refused("layout %r is not one of %s" % (a.layout, LAYOUTS))
    stage = plain(a.stage, "--stage")
    if a.layout == "arrays-a":
        if plain(a.root, "--root") != stage:
            raise Refused("the arrays-a layout's --root is the PW itself, which must be --stage")
        root_rel = ""
    else:
        root_rel = under(stage, a.root, "--root")
    root_abs = stage + "/" + root_rel if root_rel else stage
    at = (lambda rel: root_rel + "/" + rel) if root_rel else (lambda rel: rel)
    ec.fence(stage, protected, "--stage")
    ec.fence(root_abs, protected, "--root")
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
    root = v.Root(root_abs)
    try:
        listed = {}
        sources = [(r["done"], r["done_sha256"]) for r in rows.values()] + [(r["done"], r["done_sha256"]) for r in reps]
        for done_rel, done_sha in sorted(set(sources)):
            for rel, digest in evidence(root, kind, done_rel, done_sha).items():
                if listed.setdefault(rel, digest) != digest:
                    raise Refused("%s is listed at two digests" % rel)
    finally:
        root.close()
    a.skipped = []
    arrays = a.layout == "arrays-a"
    files = census(root_abs, protected, SKIP_ARRAYS_A if arrays else None, a.skipped)
    rejected = sorted({att for r in rows.values() for att in r["rejected"]})
    attempts = {r["attempt"] for r in rows.values()} | {r["attempt"] for r in reps}
    out = []
    for rel, size in sorted(files.items()):
        ec.fence(root_abs + "/" + rel, protected, "the census file " + rel)
        if rel in listed:
            out.append(("evidence", at(rel), size, listed.pop(rel)))
        elif any(rel.startswith(att + "/") for att in rejected):
            out.append(("rejected", at(rel), size, "-"))
        elif arrays and context(rel, attempts):
            out.append(("context", at(rel), size, context_sha(root_abs, rel, size)))
        else:
            raise Refused("CENSUS: %s is neither evidence nor under a rejected attempt%s"
                          % (rel, " nor a declared context file" if arrays else ""))
    if listed:
        raise Refused("evidence files missing from the census: %s" % sorted(listed)[:5])
    for att in rejected:
        if not any(r[1].startswith(at(att) + "/") for r in out):
            raise Refused("rejected attempt %s holds no file" % att)
    paths = {r[1] for r in out}
    for r in rec_rows:
        if r[1] in paths:
            raise Refused("the %s is also a file of the class root" % r[1])
    return ec.list_text(out + rec_rows)


def parse(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--class", dest="klass", required=True)
    ap.add_argument("--layout", required=True, choices=LAYOUTS)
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
    if a.skipped:
        print("ENS-COPY-LIST skipped (declared, %s): %s" % (a.layout, " ".join(a.skipped)))
    print("ENS-COPY-LIST %s rows=%d sha256=%s" % (a.out, text.count("\n") - 2, hashlib.sha256(text.encode()).hexdigest()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
