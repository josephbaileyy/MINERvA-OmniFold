"""ENSEMBLE §7 item 3, the copy list: every file of one VERIFIED class, for ensemble_copy.py.

    python3 -I -B ensemble_copy_list.py --class K --layout reruns|arrays-a|latredump --specs /ABS/copy-specs.json \\
        --expect-specs-sha256 SHA \\
        --stage-root P --stage STAGE \\
        --root ROOT --manifest M.tsv --expect-manifest-sha256 SHA --report R.json --expect-report-sha256 SHA \\
        [--repeats R.tsv --expect-repeats-sha256 SHA] --out LIST.tsv
    python3 -I -B ensemble_copy_list.py --class K --layout files --specs /ABS/copy-specs.json \\
        --expect-specs-sha256 SHA --stage-root P --stage STAGE --root STAGE --out LIST.tsv

THE LAYOUT names the class root's shape:
- `reruns`: ROOT is strictly under STAGE (STAGE/reruns/<class>) and holds only the class's attempts.
- `arrays-a`: ROOT is STAGE, the arrays-a production work directory (PW) that the class verifier ran on
  (verify-arrays-20261211). The class's row in --specs (copy-specs.json, a bound blob) PINS the rest: `skip`, the
  exact names of the top-level directories not entered (the clone `deploy` and the verification directories, whose
  out/ receipts are `receipt` rows), and `context`, every other file of the PW by exact path at its sha256 (the run's
  own records, from the committed production fetch). Nothing else is skipped and nothing else is copied: a file that
  is not evidence, rejected or a pinned context path refuses, and so does a pinned path that is absent. The PW must
  be WRITE-LOCKED (verify_guard.lock: no write bit on any entry the census enters), so no one but the owner, by first
  restoring a write bit, can add, swap or change an entry while the list is made. Every attempt (accepted, witness or
  rejected) has the shape <main|repeat>/task-N/<name>, so none lies inside another; arrays-a takes no rejected attempt.
- `latredump`: the arrays-a layout on §8 run 3's PW (ensemble-latredump-20261210b, the laterals class; the
  director's ruling, 2026-12-11), verified by verify-arrays-20261211's --mode latredump. Everything above holds,
  except that every attempt has the shape <main|repeat>/<endpoint> (run 3 ran one directory per endpoint and pass;
  two components each, so none lies inside another). It takes no rejected attempt either.
- --specs (absolute) and --stage-root (the pscratch root, as the job gives copy_spec.py): the specs file is fenced
  and read like a receipt (below), and the class row must agree with --layout, --stage, --root and every receipt path
  and sha256 given here. It is read before any receipt or marker.
- arrays-a takes NO rejected attempts (universes has none): a class with rejections needs its own reviewed rule.
- `files` (the 139 inputs that have no copy anywhere: bank_v2/cv.npz and the 8 recomputed denominators, the director
  2026-12-11): no class verifier, so no manifest, report or repeats (giving one refuses). ROOT is STAGE, a directory of
  ANOTHER lane's work (eav139's binding-1 out/), so there is NO census and NO write lock: the row's `context` pins each
  file to take by exact path at {sha256, size}, and only those are listed, as `context` rows. The stage is fenced
  LEXICALLY and its chain lstat'd (no link), so its realpath is itself; each pin is a clean relative path
  (copy_spec), every directory to it is lstat'd BEFORE the file is looked up (nothing is resolved through a link, read
  1 B1), and it must be a regular file of this uid with one link, of the pinned size, unchanged (ino, dev, size,
  mtime, ctime) while it is hashed, at the pinned sha256 (context_sha). A pinned file that is absent, linked, resized
  or at other bytes refuses. The list is then exactly the row's canonical list (copy_spec's files_list_sha256), which
  the copy job requires of its GO (read 1 M1); the copy re-checks every digest against the list.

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
- `context` (arrays-a and latredump only): a file the row pins by exact path, at its pinned sha256. It is opened O_NOFOLLOW and
  O_NONBLOCK and must be a regular file of this uid with one link and the census's identity (ino, dev, size, mtime,
  ctime) before and after it is hashed; the streamed digest must equal the pin.

THE CENSUS: every entry under --root, walked by lstat (no symlink followed), except the arrays-a or latredump row's pinned skip
names, which are not entered (each must be a real directory, not a link or a file; the skipped names are printed). It must hold only directories and regular files, and its regular files must be EXACTLY the evidence,
rejected and (arrays-a, latredump) context rows. Nothing else is left behind, and nothing unlisted is copied.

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
import copy_spec  # noqa: E402
import ensemble_copy as ec  # noqa: E402
import ensemble_class_verify as v  # noqa: E402

REPORT_SCHEMA = "ensemble-class-verify/1"
LAYOUTS = ("reruns", "arrays-a", "latredump", "files")
RECEIPT_ARGS = ("manifest", "expect_manifest_sha256", "report", "expect_report_sha256", "repeats",
                "expect_repeats_sha256")
ATTEMPT_ARRAYS_A = re.compile(r"(main|repeat)/task-[0-9]+/[A-Za-z0-9_.+-]+")
ATTEMPT_LATREDUMP = re.compile(r"(main|repeat)/[A-Za-z0-9_+-]+")     # run 3: <pass>/<endpoint>
PW_LAYOUTS = {"arrays-a": ATTEMPT_ARRAYS_A, "latredump": ATTEMPT_LATREDUMP}   # ROOT is the PW: skip + context rows
PW_SHAPES = {"arrays-a": "<main|repeat>/task-N/<name>", "latredump": "<main|repeat>/<endpoint>"}


class Refused(Exception):
    pass


def read_own(path, what, keys):
    """The bytes of ``path``, opened O_NOFOLLOW and O_NONBLOCK (a FIFO cannot stall the list) relative to its
    directory's descriptor: ``ec.open_dirs`` reaches that directory from "/" without following a link, and each
    directory must be the one the caller's ``ec.lstat_dirs`` recorded in ``keys`` (CFS-copy read 1, BLOCKER 2: a
    directory swapped after the lstat refuses). BEFORE any byte is read the file must be a regular file of this uid
    with one link (a hard link to a protected inode is never read)."""
    head, name = os.path.split(path)
    dfd = ec.open_dirs(head, (), what, keys)
    try:
        fd = os.open(name, ec.NOATIME | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_RDONLY, dir_fd=dfd)
    except OSError as e:
        raise Refused("%s %s: the open refused: %s" % (what, path, e))
    finally:
        os.close(dfd)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid != os.getuid():
            raise Refused("%s %s is not a regular file of this uid with one link" % (what, path))
        chunks = []
        while True:
            b = os.read(fd, ec.CHUNK)
            if not b:
                break
            chunks.append(b)
    finally:
        os.close(fd)
    still(head, name, st, what, path, keys, "was replaced while it was read")
    return b"".join(chunks)


def still(head, name, st, what, path, keys, how):
    """``head``/``name`` reached afresh from "/" (each directory still the lstat'd one, ``keys``) must still be the
    file ``st`` (ident): the path names what was read or written (s7.3 read 1, MAJOR: a fresh post-I/O reach)."""
    try:
        dfd = ec.open_dirs(head, (), what, keys)
    except ec.Stop as exc:
        raise Refused("%s %s %s (%s)" % (what, path, how, exc.msg))
    try:
        now = os.stat(name, dir_fd=dfd, follow_symlinks=False)
    except OSError as e:
        raise Refused("%s %s %s (%s)" % (what, path, how, e))
    finally:
        os.close(dfd)
    if ident(now) != ident(st):
        raise Refused("%s %s %s" % (what, path, how))


def pinned(stage, rel, digest, what):
    """STAGE/rel at its digest: every directory from the root to it lstat'd (no symlink), the file read by read_own."""
    keys = {}
    ec.lstat_dirs(stage, rel.split("/")[:-1], what, keys)
    raw = read_own(stage + "/" + rel, what, keys)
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


def census(root_path, protected, skip=(), skipped=None, locked=False):
    """Every regular file under root (relative path -> lstat), walked by lstat; anything not a directory or regular
    file refuses. Each directory is fenced (no .tape component, no protected relation) before it is listed. ``skip``
    holds exact TOP-LEVEL names that are not entered: each present must be a real directory (lstat), and is appended
    to ``skipped``. ``locked``: the root and every entry entered must carry no write bit (the PW's write lock)."""
    files = []
    if locked and os.lstat(root_path).st_mode & 0o222:
        raise Refused("CENSUS: the PW %s is not write-locked" % root_path)

    def walk(rel):
        here = os.path.join(root_path, rel) if rel else root_path
        ec.fence(here, protected, "the census directory " + (rel or "."))
        for name in sorted(os.listdir(here)):
            r = rel + "/" + name if rel else name
            s = os.lstat(os.path.join(root_path, r))
            if not rel and name in skip:
                if not stat.S_ISDIR(s.st_mode):
                    raise Refused("CENSUS: %s is a declared skip but not a directory (mode %o)" % (r, s.st_mode))
                skipped.append(r)
                continue
            if locked and s.st_mode & 0o222 and not stat.S_ISLNK(s.st_mode):
                raise Refused("CENSUS: %s is not write-locked (mode %o)" % (r, s.st_mode))
            if stat.S_ISDIR(s.st_mode):
                walk(r)
            elif stat.S_ISREG(s.st_mode):
                if locked and (s.st_nlink != 1 or s.st_uid != os.getuid()):
                    raise Refused("CENSUS: %s is not a file of this uid with one link" % r)
                files.append((r, s))
            else:
                raise Refused("CENSUS: %s is neither a directory nor a regular file (mode %o)" % (r, s.st_mode))
    walk("")
    return dict(files)


def ident(s):
    return (s.st_ino, s.st_dev, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def context_sha(root_abs, rel, census_st, pin):
    """A pinned context file's sha256, streamed. Every directory to it is lstat'd (their keys recorded); the leaf is
    opened O_NOFOLLOW and O_NONBLOCK (a FIFO cannot stall the list) relative to its directory's descriptor
    (``ec.open_dirs``, held to the lstat's keys: a directory swapped after the lstat refuses, CFS-copy read 1, BLOCKER
    2) and, BEFORE any byte is read, must be a regular file of this uid with one link and the census's identity. The
    identity is re-checked on the descriptor after the hash, and again on the leaf reached afresh from "/" (each
    directory still the lstat'd one), and the digest must equal the pin (a same-size edit during the read cannot
    pass)."""
    parts, what, keys = rel.split("/"), "the context file " + rel, {}
    ec.lstat_dirs(root_abs, parts[:-1], what, keys)
    dfd = ec.open_dirs(root_abs, parts[:-1], what, keys)
    try:
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | ec.NOATIME, dir_fd=dfd)
    finally:
        os.close(dfd)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1:
            raise Refused("the context file %s is not a regular file of this uid with one link" % rel)
        if ident(st) != ident(census_st):
            raise Refused("the context file %s changed after the census" % rel)
        h, n = hashlib.sha256(), 0
        while True:
            b = os.read(fd, ec.CHUNK)
            if not b:
                break
            h.update(b)
            n += len(b)
        if ident(os.fstat(fd)) != ident(census_st) or n != census_st.st_size:
            raise Refused("the context file %s changed while it was hashed" % rel)
    finally:
        os.close(fd)
    try:                                          # the path still names the hashed file: reached afresh, no link
        dfd = ec.open_dirs(root_abs, parts[:-1], what, keys)
    except ec.Stop as exc:
        raise Refused("the context file %s was replaced while it was hashed (%s)" % (rel, exc.msg))
    try:
        after = os.stat(parts[-1], dir_fd=dfd, follow_symlinks=False)
    except OSError as e:
        raise Refused("the context file %s was replaced while it was hashed (%s)" % (rel, e))
    finally:
        os.close(dfd)
    if ident(after) != ident(census_st):
        raise Refused("the context file %s was replaced while it was hashed" % rel)
    got = h.hexdigest()
    if got != pin:
        raise Refused("the context file %s is %s, not the row's %s" % (rel, got, pin))
    return got


def row_of(a, protected):
    """The class's copy-specs.json row (copy_spec.row: every value validated and fenced). The specs path is fenced
    lexically (before any lookup), every directory to it lstat'd (no link), and the file read by read_own; the bytes parsed must
    be at --expect-specs-sha256 (the job's bound digest). The row must agree with --layout, --stage and --root; its
    receipt paths and sha256s are returned for build() to compare field by field. Returns (skip, context, receipts)."""
    path = plain(a.specs, "--specs")
    ec.fence(path, protected, "--specs", resolve=False)          # lexical first: no lookup inside a protected tree
    parts = path.split("/")[1:-1]
    keys = {}
    ec.lstat_dirs("/" + parts[0], parts[1:], "--specs", keys)     # no link on the way: the lexical fence is the real one
    raw_specs = read_own(path, "--specs", keys)
    got = hashlib.sha256(raw_specs).hexdigest()
    if got != a.expect_specs_sha256:
        raise Refused("--specs %s is %s, not the bound %s" % (path, got, a.expect_specs_sha256))
    try:
        doc = json.loads(raw_specs.decode("utf-8"))
        r = copy_spec.row(doc, slug(a.klass), protected, stage_root=plain(a.stage_root, "--stage-root"))
    except copy_spec.Refuse as exc:
        raise Refused("the class row: %s" % exc)
    if (r["layout"], r["stage"], r["root"]) != (a.layout, a.stage, a.root):
        raise Refused("the class row's layout, stage and root are not --layout, --stage and --root")
    recs = {"manifest": r["manifest"], "manifest_sha256": r["manifest_sha256"], "report": r["report"],
            "report_sha256": r["report_sha256"], "repeats": r["repeats"] or None,
            "repeats_sha256": r["repeats_sha256"] or None}
    raw = doc["classes"][slug(a.klass)]
    return raw["skip"], raw["context"], recs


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


def build_files(a, protected):
    """The `files` layout: exactly the row's pinned files, each at its pinned sha256 and size (no census)."""
    a.skipped = []
    if any(getattr(a, k) is not None for k in RECEIPT_ARGS):
        raise Refused("the files layout takes no manifest, report or repeats")
    if not copy_spec.CLASS.fullmatch(a.klass):
        raise Refused("class %r is not a class name" % a.klass)
    stage = plain(a.stage, "--stage")
    if plain(a.root, "--root") != stage:
        raise Refused("the files layout's --root is the stage itself, which must be --stage")
    if (a.out + "/").startswith(stage + "/"):
        raise Refused("--out %s lies inside --root" % a.out)
    ec.fence(stage, protected, "--stage", resolve=False)  # lexically: no lookup before the chain is proven link-free
    _, pins, _ = row_of(a, protected)               # copy_spec.row: a files row has no skip and no receipts
    ec.lstat_dirs(stage, [], "--stage")              # no link anywhere on the stage's chain, so its realpath is itself
    out = []
    for rel in sorted(pins):                        # each a clean relative path (copy_spec): fenced with the stage
        pin = pins[rel]
        path = stage + "/" + rel
        ec.lstat_dirs(stage, rel.split("/")[:-1], "the pinned file " + rel)   # no link: nothing resolved through one
        try:
            st = os.lstat(path)
        except OSError as e:
            raise Refused("the pinned file %s: %s" % (rel, e))
        if not stat.S_ISREG(st.st_mode):
            raise Refused("the pinned file %s is not a regular file (mode %o)" % (rel, st.st_mode))
        if st.st_size != pin["size"]:
            raise Refused("the pinned file %s is %d bytes, not the row's %d" % (rel, st.st_size, pin["size"]))
        out.append(("context", rel, st.st_size, context_sha(stage, rel, st, pin["sha256"])))
    return ec.list_text(out)


def build(a, protected=None):
    protected = ec.protected_paths() if protected is None else protected
    if a.layout == "files":
        return build_files(a, protected)
    for k in ("manifest", "expect_manifest_sha256", "report", "expect_report_sha256"):
        if getattr(a, k) is None:
            raise Refused("the %s layout needs --%s" % (a.layout, k.replace("_", "-")))
    a.klass = resolve_class(a.klass)
    if a.klass not in v.KIND:
        raise Refused("class %r is not one of the declaration's" % a.klass)
    kind = v.KIND[a.klass]
    if (a.repeats is None) != (a.expect_repeats_sha256 is None):
        raise Refused("--repeats and --expect-repeats-sha256 go together")
    if a.layout not in LAYOUTS:
        raise Refused("layout %r is not one of %s" % (a.layout, LAYOUTS))
    stage = plain(a.stage, "--stage")
    if a.layout in PW_LAYOUTS:
        if plain(a.root, "--root") != stage:
            raise Refused("the %s layout's --root is the PW itself, which must be --stage" % a.layout)
        root_rel = ""
    else:
        root_rel = under(stage, a.root, "--root")
    root_abs = stage + "/" + root_rel if root_rel else stage
    at = (lambda rel: root_rel + "/" + rel) if root_rel else (lambda rel: rel)
    if (a.out + "/").startswith(root_abs + "/"):
        raise Refused("--out %s lies inside --root" % a.out)
    ec.fence(stage, protected, "--stage")
    ec.fence(root_abs, protected, "--root")
    skip, pins, recs = row_of(a, protected)
    receipts = [("manifest", a.manifest, a.expect_manifest_sha256), ("report", a.report, a.expect_report_sha256)]
    if a.repeats is not None:
        receipts.append(("repeats", a.repeats, a.expect_repeats_sha256))
    rec_rows, raws, rels = [], {}, {}
    for what, path, digest in receipts:
        rels[what] = under(stage, path, "the " + what)
        ec.fence(stage + "/" + rels[what], protected, "the " + what)
    given = {"manifest": a.manifest, "manifest_sha256": a.expect_manifest_sha256, "report": a.report,
             "report_sha256": a.expect_report_sha256, "repeats": a.repeats, "repeats_sha256": a.expect_repeats_sha256}
    for k in sorted(given):
        if recs[k] != given[k]:
            raise Refused("the class row's %s is %r, not the %r given" % (k, recs[k], given[k]))
    for what, path, digest in receipts:
        rel = rels[what]
        raws[what] = pinned(stage, rel, digest, "the " + what)
        rec_rows.append(("receipt", rel, len(raws[what]), digest))
    rows = v.manifest_rows(raws["manifest"], kind)
    reps = v.repeats_rows(raws["repeats"], kind, rows) if a.repeats is not None else []
    if a.layout in PW_LAYOUTS:
        every = sorted({r["attempt"] for r in rows.values()} | {r["attempt"] for r in reps}
                       | {att for r in rows.values() for att in r["rejected"]})
        for att in every:                    # three components each: no attempt can lie inside another
            if not PW_LAYOUTS[a.layout].fullmatch(att):
                raise Refused("the attempt %s is not %s" % (att, PW_SHAPES[a.layout]))
        rej = sorted({att for r in rows.values() for att in r["rejected"]})
        if rej:
            raise Refused("the %s layout takes no rejected attempts (%s)" % (a.layout, rej[0]))
    rep = json.loads(raws["report"])
    if not isinstance(rep, dict):
        raise Refused("the report is not a JSON object")
    check_report(rep, a, rows, reps, a.expect_manifest_sha256)
    arrays = a.layout in PW_LAYOUTS
    a.skipped = []
    ec.lstat_dirs(root_abs, [], "--root")                                 # no link anywhere on the root's chain
    files = census(root_abs, protected, skip, a.skipped, locked=arrays)    # the write lock before any marker is read
    sources = [(r["done"], r["done_sha256"]) for r in rows.values()] + [(r["done"], r["done_sha256"]) for r in reps]
    for done_rel, _ in sources:                       # every marker is a census file (eligible, not skipped) first
        if done_rel not in files:
            raise Refused("the done marker %s is not an eligible census file" % done_rel)
    root = v.Root(root_abs)
    try:
        listed = {}
        for done_rel, done_sha in sorted(set(sources)):
            for rel, digest in evidence(root, kind, done_rel, done_sha).items():
                if listed.setdefault(rel, digest) != digest:
                    raise Refused("%s is listed at two digests" % rel)
    finally:
        root.close()
    rejected = sorted({att for r in rows.values() for att in r["rejected"]})
    pins = dict(pins)
    out = []
    for rel, st in sorted(files.items()):
        size = st.st_size
        ec.fence(root_abs + "/" + rel, protected, "the census file " + rel)
        if rel in listed:
            out.append(("evidence", at(rel), size, listed.pop(rel)))
        elif any(rel.startswith(att + "/") for att in rejected):
            out.append(("rejected", at(rel), size, "-"))
        elif rel in pins:
            out.append(("context", at(rel), size, context_sha(root_abs, rel, st, pins.pop(rel))))
        else:
            raise Refused("CENSUS: %s is neither evidence nor under a rejected attempt%s"
                          % (rel, " nor a pinned context file" if arrays else ""))
    if listed:
        raise Refused("evidence files missing from the census: %s" % sorted(listed)[:5])
    if pins:
        raise Refused("pinned context files missing from the census: %s" % sorted(pins)[:5])
    for att in rejected:
        if not any(r[0] == "rejected" and r[1].startswith(at(att) + "/") for r in out):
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
    ap.add_argument("--specs", required=True)
    ap.add_argument("--expect-specs-sha256", required=True)
    ap.add_argument("--stage-root", required=True)
    ap.add_argument("--stage", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--manifest")                     # these four: required by build() unless --layout files
    ap.add_argument("--expect-manifest-sha256")
    ap.add_argument("--report")
    ap.add_argument("--expect-report-sha256")
    ap.add_argument("--repeats")
    ap.add_argument("--expect-repeats-sha256")
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


ERRORS = (Refused, ec.Stop, v.Refused, v.Incomplete, OSError, ValueError, KeyError, TypeError, AttributeError,
          UnicodeDecodeError)


def write_out(path, raw, keys):
    """Create ``path`` (O_EXCL, O_NOFOLLOW) relative to its directory's descriptor, held to the lstat's ``keys``: a
    directory swapped after the lstat refuses instead of redirecting the write (CFS-copy read 1, BLOCKER 2). ``raw``
    is BYTES, written as given: the bytes the caller validated and hashes, whatever the locale (s7.3 read 3, MAJOR)."""
    head, name = os.path.split(path)
    dfd = ec.open_dirs(head, (), "--out's directory", keys)
    try:
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o666, dir_fd=dfd)
    finally:
        os.close(dfd)
    try:
        ec.write_all(fd, raw)
        st = os.fstat(fd)
    finally:
        os.close(fd)
    if st.st_size != len(raw):
        raise Refused("%s: wrote %d bytes, the list is %d" % (path, st.st_size, len(raw)))
    still(head, name, st, "--out", path, keys, "moved while the list was written")


def main(argv=None, protected=None):
    a = parse(argv)
    try:
        ec.require_noatime()
        protected = ec.protected_paths() if protected is None else protected
        ec.fence(plain(a.out, "--out"), protected, "--out", resolve=False)
        okeys = {}
        ec.lstat_dirs(os.path.dirname(a.out), (), "--out's directory", okeys)    # no link followed, no realpath()
        if os.path.lexists(a.out):
            raise Refused("%s exists" % a.out)
        text = build(a, protected)
        raw = text.encode("utf-8")                    # ONE encoding: these bytes are validated, written and hashed
        ec.parse_list(raw)                            # the writer's output is the reader's format
        write_out(a.out, raw, okeys)
    except ERRORS as exc:
        msg = exc.msg if isinstance(exc, ec.Stop) else str(exc)
        print("REFUSED: %s: %s" % (type(exc).__name__, msg), file=sys.stderr)
        return 2
    if a.skipped:
        print("ENS-COPY-LIST skipped (declared, %s): %s" % (a.layout, " ".join(a.skipped)))
    print("ENS-COPY-LIST %s rows=%d sha256=%s" % (a.out, text.count("\n") - 2, hashlib.sha256(raw).hexdigest()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
