#!/usr/bin/env python3
"""F0 rows 1-4 gates (eav139, 2026-12-13). Standard library only: it runs on the laptop and, under
`python3 -I -B -S`, on a NERSC login or compute node. It AUTHORIZES NOTHING: every run needs its own director GO
that cites the CPU and GPU balances read at that time, inside a cov2d window.

    f0_gates.py member     --table T --expect-table-sha256 H --name N --class C        (class + member + fence gate)
    f0_gates.py credit     --table T --expect-table-sha256 H --name N --root R [--bank-verdict F]   (term 4)
    f0_gates.py sbatch     -- <sbatch argv>                                            (explicit -C, account)
    f0_gates.py scan       FILE...                                                     (every sbatch line in a script)
    f0_gates.py postfetch  --table T --expect-table-sha256 H --root R --receipt D --expect-receipt-sha256 H
    f0_gates.py smoke      --table T --expect-table-sha256 H                           (the CPU + GPU pair, printed)

THE GATES
- CLASS. A class is one of f0r1-f0r4 (rows 1-4), with its writer and wrapper fixed here. Any other class, or a
  member of another class, is refused.
- MEMBER + FENCE (term 4, read 1 item 10, cov2d's read-back plant). The member's argv is the table's: `run
  --definition 135 --producer-repo {PRODUCER} --class <F0> --code-reference <its staged reference> -- ...`. Every
  piece of every token (split at = , : ; whitespace and quotes) that is absolute must be a read the table records
  for this member, its staged reference, or under the {OUT} placeholder; none may be, or lie under, one of cov2d's
  36 protected paths (prot.txt 9de02274). Every staged read lies under ROOT.
- CREDIT (cov2d R1 condition a). A staged file is credited ONLY if: lstat (no link followed) shows a regular file
  at mode 0444, its sha256 is the pin, and its provenance is PASS: for ROOT/bank, step a's verdict line
  `ENS-STAGE-A DONE files=701 ...` with rc 0 (the committed a.out, given as --bank-verdict); for every other
  group, ROOT/RECEIPT.json (lstat regular, 0444) of schema tapestage-receipt/1, verdict PASS, listing the file's
  dest with the same sha256. A 0600 final, a REFUSED/STOP receipt or a missing one is never credited.
- SBATCH (-C). Every sbatch argv carries exactly one explicit constraint, `-C cpu` or `-C gpu` (also --constraint),
  and the account that pool needs: cpu -> m3246, gpu -> m3246_g (NERSC: "Perlmutter GPU and CPU allocations are
  separate pools ... and cannot be exchanged"; nersc-policy-excerpt.txt). It also needs a QOS and a time limit.
  `scan` applies it to every line of a shell script that runs sbatch; a line it cannot parse is refused.
- POSTFETCH (meta paths vs 1123db85). After the stage's tape step, each staged f0b reference is credited, its meta
  (the npz member `meta.npy`, a unicode scalar, read without numpy or pickle) is parsed, and every absolute path
  string in it, plus every indirect path the table records as OPENED (rho_npz.path), must not lie in a deploy
  directory (a path component `deploy` or `deploy-*`) or under a DELETED or INCOMPLETE root of ops' delete receipt
  (origin/ops/pscratch-delete-20261212 1123db85, sha256 6cffc197). Indirect paths that are only labels inside a
  ratio JSON are checked too and reported as `noted`, not blocking. One JSON line per reference, with its meta's
  code_sha256 for resolve_producers.py; exit 0 only if every reference is credited and every blocking path is clear.
- SMOKE (the GPU route's deciding test, F0-SCOPE "GPU route"). One member, row 4's f4_genie_cv_half_s970000 (the
  writer of rows 5-6), through the wrapper's rerun-check against its f0b reference with the original argv and
  threads, once on a CPU node and once on a GPU node; the GPU job is at most 0.25 GPU node-h (1 node x 0:15).
"""
import argparse
import hashlib
import json
import os
import re
import stat as st
import struct
import sys
import zipfile

ROOT = "/pscratch/sd/j/josephrb/eav139-f0-stage-20261213"
CLASSES = {"f0r1": {"row": 1, "n": 120, "writer": "s5n_pseudo", "wrapper": "nd-unfolding/ensemble/ens_s5n_pseudo.py"},
           "f0r2": {"row": 2, "n": 20, "writer": "s5n_pseudo", "wrapper": "nd-unfolding/ensemble/ens_s5n_pseudo.py"},
           "f0r3": {"row": 3, "n": 2, "writer": "pvl_unfold", "wrapper": "nd-unfolding/ensemble/ens_pvl_unfold.py"},
           "f0r4": {"row": 4, "n": 80, "writer": "s5p_nullexp", "wrapper": "nd-unfolding/ensemble/ens_s5p_nullexp.py"}}
F0_CLASS = "closure and coverage (F0, 8,545)"
POOLS = {"cpu": "m3246", "gpu": "m3246_g"}
RECEIPT_SHA = "6cffc197a7e784d1a7e44f33fd14fcb4b5e149141e3eef694532e0b9e81ebf53"
RECEIPT_GONE = ("DELETED", "INCOMPLETE")
SMOKE_MEMBER = "f4_genie_cv_half_s970000"
SMOKE_TL = "00:15:00"
SMOKE_GPU_NODE_H = 0.25
BANK_VERDICT = re.compile(r"ENS-STAGE-A DONE files=701 bytes=\d+ copied=\d+ resume_skips=\d+")
PIECE = re.compile(r"[=,:;\s'\"]+")
HEX64 = re.compile(r"[0-9a-f]{64}")
PROT_SHA = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"
HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.normpath(os.path.join(HERE, *[".."] * 5))          # docs/orchestration/state
PROT = os.path.join(STATE, "pscratch-listing-20261212", "package", "prot.txt")


class Refused(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise Refused(msg)


def sha256_file(path):
    h = hashlib.sha256()
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        while True:
            b = os.read(fd, 1 << 20)
            if not b:
                return h.hexdigest()
            h.update(b)
    finally:
        os.close(fd)


def load_pinned(path, want):
    need(HEX64.fullmatch(want or "") is not None, f"{path}: the expected sha256 is not 64 hex")
    with open(path, "rb") as fh:
        raw = fh.read()
    need(hashlib.sha256(raw).hexdigest() == want, f"{path} is not {want[:8]}")
    return raw


def load_table(path, want):
    t = json.loads(load_pinned(path, want))
    need(t.get("schema") == "f0-members/1" and t.get("root") == ROOT, f"{path}: not an f0-members/1 table at ROOT")
    return t


def load_prot(path=PROT):
    prot = [x.strip() for x in load_pinned(path, PROT_SHA).decode().splitlines() if x.strip()]
    need(len(prot) == 36 == len(set(prot)), "prot.txt is not 36 paths")
    return prot


def under(p, q):
    return p == q or p.startswith(q.rstrip("/") + "/") or q.startswith(p.rstrip("/") + "/")


def below(p, q):
    """p is q or lies under q (one direction)."""
    return p == q or p.startswith(q.rstrip("/") + "/")


def pieces(tok):
    return [x for x in PIECE.split(str(tok)) if x]


# ---------------------------------------------------------------- CLASS + MEMBER + FENCE
def check_class(cls):
    need(cls in CLASSES, f"class {cls!r} is not one of {sorted(CLASSES)}")
    return CLASSES[cls]


def member(table, name):
    hits = [m for m in table["members"] if m.get("name") == name]
    need(len(hits) == 1, f"{len(hits)} members named {name!r}")
    return hits[0]


def check_member(table, name, cls, prot):
    spec = check_class(cls)
    m = member(table, name)
    need(m.get("class") == cls, f"{name} is class {m.get('class')}, not {cls}")
    need(m.get("writer") == spec["writer"] and m.get("wrapper") == spec["wrapper"], f"{name}: writer/wrapper differ")
    a = m.get("argv") or []
    ref = m["reference"]["staged"]
    need(below(ref, ROOT + "/f0b"), f"{name}: the reference {ref} is not under ROOT/f0b")
    k = a.index("--") if "--" in a else -1
    need(a[:7] == ["run", "--definition", "135", "--producer-repo", "{PRODUCER}", "--class", F0_CLASS]
         and a[7:k] == ["--code-reference", ref], f"{name}: the wrapper head is not the reproduction head")
    reads = m.get("reads") or []
    allowed = {r["path"] for r in reads if r["kind"] != "indirect"} | {ref}
    for r in reads:
        if r["kind"] in ("staged", "staged-dir"):
            need(below(r["path"], ROOT), f"{name}: staged read {r['path']} is not under ROOT")
    bad, hit = [], []
    for tok in a:
        for x in pieces(tok):
            if x.startswith("/"):
                if any(under(x, q) for q in prot):
                    hit.append(x)
                elif x not in allowed:
                    bad.append(x)
            elif x.startswith("{OUT}") or x == "{PRODUCER}":
                continue
    for r in reads:
        if any(under(r["path"], q) for q in prot):
            hit.append(r["path"])
    need(not hit, f"{name}: reaches protected paths {sorted(set(hit))[:3]} (read-back fence)")
    need(not bad, f"{name}: absolute paths the table does not record as its reads: {sorted(set(bad))[:3]}")
    return m


def concrete_argv(m, out, producer):
    """The member's argv with its placeholders filled; refuses a placeholder left anywhere else."""
    need(out.startswith("/") and producer.startswith("/") and "{" not in out + producer, "out/producer not absolute")
    a = [t.replace("{OUT}", out) if t.startswith("{OUT}") else (producer if t == "{PRODUCER}" else t) for t in m["argv"]]
    need(not any("{OUT}" in t or "{PRODUCER}" in t for t in a), "a placeholder inside another token")
    return a


# ---------------------------------------------------------------- CREDIT (term 4, R1 condition a)
def regular_0444(path):
    s = os.lstat(path)
    need(st.S_ISREG(s.st_mode), f"{path} is not a regular file (or is a link)")
    need(st.S_IMODE(s.st_mode) == 0o444, f"{path} is mode {st.S_IMODE(s.st_mode):o}, not 0444")
    return s


def tape_receipt(root):
    p = os.path.join(root, "RECEIPT.json")
    regular_0444(p)
    with open(p, "rb") as fh:
        r = json.loads(fh.read())
    need(r.get("schema") == "tapestage-receipt/1" and r.get("verdict") == "PASS" and r.get("dest_top") == root,
         f"{p}: not a PASS tapestage-receipt/1 for {root}")
    listed = {}
    for g in r.get("groups", {}).values():
        for x in g.get("members", []):
            need(x["dest"] not in listed, f"{p} lists {x['dest']} twice")
            listed[x["dest"]] = x["sha256"]
    return listed


def bank_verdict_ok(text):
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return bool(lines) and BANK_VERDICT.fullmatch(lines[-1].strip()) is not None


def credit(path, sha, root, receipt=None, bank_verdict=None):
    need(below(path, root) and path != root, f"{path} is not under {root}")
    regular_0444(path)
    rel = path[len(root) + 1:]
    if rel.startswith("bank/"):
        need(bank_verdict is not None and bank_verdict_ok(bank_verdict),
             f"{path}: step a's verdict is not `ENS-STAGE-A DONE files=701 ...`")
    else:
        listed = tape_receipt(root) if receipt is None else receipt
        need(listed.get(rel) == sha, f"{path}: RECEIPT.json does not list {rel} at {sha[:8]}")
    got = sha256_file(path)
    need(got == sha, f"{path} hashes to {got[:8]}, not {sha[:8]}")
    return True


# ---------------------------------------------------------------- SBATCH (-C)
def sbatch_ok(argv):
    """Checks one sbatch argv (starting at `sbatch`); returns the pool."""
    need(argv and os.path.basename(argv[0]) == "sbatch", "not an sbatch argv")
    cons, acct, qos, tl = [], [], [], []
    i = 1
    while i < len(argv):
        t = argv[i]
        if not t.startswith("-"):
            break                                             # the job script; its own arguments follow
        for short, long_, sink in (("-C", "--constraint", cons), ("-A", "--account", acct), ("-q", "--qos", qos),
                                   ("-t", "--time", tl)):
            if t in (short, long_):
                need(i + 1 < len(argv), f"{t} without a value")
                sink.append(argv[i + 1])
                i += 1
                break
            if t.startswith(long_ + "="):
                sink.append(t[len(long_) + 1:])
                break
            if t.startswith(short) and len(t) > 2 and not t.startswith("--"):
                sink.append(t[2:])
                break
        i += 1
    need(len(cons) == 1, f"sbatch needs exactly one explicit -C, has {cons}")
    need(not any("$" in v for v in cons + acct), f"-C/-A must be literal, not {cons + acct}")
    need(cons[0] in POOLS, f"-C {cons[0]!r} is not cpu or gpu")
    need(acct == [POOLS[cons[0]]], f"-C {cons[0]} needs -A {POOLS[cons[0]]}, has {acct}")
    need(len(qos) == 1 and len(tl) == 1, f"sbatch needs one -q and one -t, has {qos} {tl}")
    return cons[0]


def shell_words(line):
    """A plain word split for sbatch lines: double quotes around a whole word are dropped; single quotes, backquotes,
    backslashes and a quote inside a word are refused (the line could then mean something this split misreads)."""
    need(not re.search(r"[`'\\]", line), f"cannot read this sbatch line exactly: {line.strip()[:120]}")
    out = []
    for w in line.split():
        w = w.rstrip(")")                                     # the end of a $(sbatch ...) substitution
        if len(w) >= 2 and w[0] == w[-1] == '"':
            w = w[1:-1]
        need('"' not in w, f"cannot read this sbatch line exactly: {line.strip()[:120]}")
        out.append(w)
    return out


def scan(text, name):
    """Every line that runs sbatch must pass sbatch_ok. Flags from an array (${SB[@]}) end the option scan, so such
    a line has no explicit -C and is refused: the constraint and account must be literal on the line."""
    n = 0
    for k, line in enumerate(text.splitlines(), 1):
        code = line.split(" #", 1)[0] if not line.lstrip().startswith("#") else ""
        for hit in re.finditer(r"(?:^|[\s;&|(/])sbatch(?=\s|$)", code):
            n += 1
            try:
                sbatch_ok(shell_words("sbatch" + code[hit.end():]))
            except Refused as e:
                raise Refused(f"{name}:{k}: {e}")
    return n


# ---------------------------------------------------------------- POSTFETCH (meta paths vs 1123db85)
def npz_meta(path):
    """The `meta` member of an npz as a dict: a 0-d little-endian unicode array (.npy v1/v2/v3), never a pickle."""
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n in ("meta.npy", "meta")]
        need(len(names) == 1, f"{path}: {len(names)} meta members")
        raw = z.read(names[0])
    need(raw[:6] == b"\x93NUMPY", f"{path}: meta is not .npy")
    major = raw[6]
    if major == 1:
        hlen, off = struct.unpack("<H", raw[8:10])[0], 10
    elif major in (2, 3):
        hlen, off = struct.unpack("<I", raw[8:12])[0], 12
    else:
        raise Refused(f"{path}: .npy version {major}")
    head = raw[off:off + hlen].decode("latin1")
    m = re.fullmatch(r"\{'descr': '<U(\d+)', 'fortran_order': False, 'shape': \(\), \}\s*", head)
    need(m is not None, f"{path}: meta is not a little-endian unicode scalar ({head.strip()[:80]})")
    body = raw[off + hlen:]
    need(len(body) == 4 * int(m.group(1)), f"{path}: meta body is {len(body)} bytes, not {4 * int(m.group(1))}")
    return json.loads(body.decode("utf-32-le").rstrip("\x00"))


def json_paths(x):
    """Every absolute path string in a parsed meta (any field)."""
    if isinstance(x, dict):
        return sorted({p for v in x.values() for p in json_paths(v)})
    if isinstance(x, list):
        return sorted({p for v in x for p in json_paths(v)})
    return [x] if isinstance(x, str) and x.startswith("/") and "\n" not in x and " " not in x else []


def load_receipt(path, want):
    raw = load_pinned(path, want).decode()
    lines = raw.splitlines()
    need(lines and lines[0].split("\t") == ["n", "path", "verdict", "reason", "inodes", "utc", "basis"],
         "the delete receipt's header changed")
    gone = []
    for ln in lines[1:]:
        f = ln.split("\t")
        need(len(f) == 7 and f[1].startswith("/"), f"a malformed delete-receipt row {ln[:80]!r}")
        if f[2] in RECEIPT_GONE:
            gone.append((f[1], f[2]))
    return gone


def path_verdict(p, gone):
    parts = p.split("/")
    if any(x == "deploy" or x.startswith("deploy-") for x in parts):
        return "deploy-dir"
    for root, why in gone:
        if below(p, root):
            return f"{why.lower()}:{root}"
    return "clear"


def postfetch(table, root, gone, receipt=None):
    rows, ok = [], True
    listed = tape_receipt(root) if receipt is None else receipt
    for m in table["members"]:
        ref = m["reference"]
        row = {"name": m["name"], "class": m["class"], "reference": ref["staged"]}
        try:
            credit(ref["staged"], ref["sha256"], root, receipt=listed)
            meta = npz_meta(ref["staged"])
            blocking = set(json_paths(meta)) | {r["path"] for r in m["reads"] if r["kind"] == "indirect" and r.get("opened")}
            labels = {r["path"] for r in m["reads"] if r["kind"] == "indirect" and not r.get("opened")} - blocking
            row["paths"] = [{"path": p, "verdict": path_verdict(p, gone), "blocking": p in blocking}
                            for p in sorted(blocking | labels)]
            cs = meta.get("code_sha256")
            row["code_sha256"] = cs if isinstance(cs, dict) else None
            row["noted"] = [x for x in row["paths"] if not x["blocking"] and x["verdict"] != "clear"]
            row["pass"] = all(x["verdict"] == "clear" for x in row["paths"] if x["blocking"]) and row["code_sha256"] is not None
        except (Refused, OSError, ValueError, KeyError, zipfile.BadZipFile) as e:
            row.update(passed=False, why=str(e)[:300])
            row["pass"] = False
        ok &= row["pass"]
        rows.append(row)
    return ok, rows


# ---------------------------------------------------------------- SMOKE
def smoke_lines(table):
    m = member(table, SMOKE_MEMBER)
    need(m["class"] == "f0r4", "the smoke member is not row 4")
    lines = {}
    for pool, extra in (("cpu", []), ("gpu", ["--gpus-per-node=4"])):
        a = ["sbatch", "--parsable", "-A", POOLS[pool], "-C", pool, "-q", "debug", "-t", SMOKE_TL, "-N", "1",
             "--exclusive", "--no-requeue", *extra, "-J", f"eav139_f0s_{pool}", "-o", "{PW}/logs/%x_%j.out",
             "{PW}/job/sbatch_f0_member.sh", "{PW}", "{M}", "{PRODUCER_COMMIT}", SMOKE_MEMBER, pool]
        need(sbatch_ok(a) == pool, "smoke line pool")
        lines[pool] = a
    h, mm, ss = (int(x) for x in SMOKE_TL.split(":"))
    need((h + mm / 60 + ss / 3600) * 1 <= SMOKE_GPU_NODE_H, "the GPU smoke can charge more than 0.25 node-h")
    return {"member": SMOKE_MEMBER, "reference": m["reference"], "lines": lines,
            "gpu_node_h_max": SMOKE_GPU_NODE_H, "rule": "GPU fail + CPU pass: the GPU route is OUT; both fail: the "
            "director first; GPU bit-identical: rows 1-4 also run on GPU nodes (F0-SCOPE, director 2026-12-12)"}


# ---------------------------------------------------------------- PREFLIGHT (one census) and JOB (one member)
SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G", "--gres=none"]   # run_pilot.SRUN + arrays-a's --gres=none


def read_set_rows(path, want):
    lines = load_pinned(path, want).decode().splitlines()
    need(lines and lines[0] == "protected_original\tread_from\tsha256\tbytes", "the read set's header changed")
    rows = [ln.split("\t") for ln in lines[1:]]
    need(len(rows) == 727 and all(len(r) == 4 for r in rows), "the read set is not 727 rows of 4 fields")
    return rows


def lstat_rec(path):
    s = os.lstat(path)
    return {"size": s.st_size, "mtime_ns": s.st_mtime_ns, "ino": s.st_ino, "mode": st.S_IMODE(s.st_mode),
            "regular": st.S_ISREG(s.st_mode)}


def preflight(table, rows, root, bank_verdict):
    """Credit every staged input and every reference once, hash the in-place reads, and record each lstat."""
    listed = tape_receipt(root)
    files = {}
    for _, dest, sha, nbytes in rows:
        credit(dest, sha, root, receipt=listed, bank_verdict=bank_verdict)
        files[dest] = dict(lstat_rec(dest), sha256=sha)
        need(files[dest]["size"] == int(nbytes), f"{dest} is {files[dest]['size']} bytes, not {nbytes}")
    for m in table["members"]:
        ref = m["reference"]
        if ref["staged"] not in files:
            credit(ref["staged"], ref["sha256"], root, receipt=listed)
            files[ref["staged"]] = dict(lstat_rec(ref["staged"]), sha256=ref["sha256"])
        for r in m["reads"]:
            if r["kind"] == "inplace" and r["path"] not in files:
                s = os.lstat(r["path"])
                need(st.S_ISREG(s.st_mode), f"{r['path']} is not a regular file (or is a link)")
                got = sha256_file(r["path"])
                need(got == r["sha256"], f"{r['path']} hashes to {got[:8]}, not {r['sha256'][:8]}")
                files[r["path"]] = dict(lstat_rec(r["path"]), sha256=got)
    dirs = {}
    for d in (root + "/bank", root + "/bank_detector"):
        dirs[d] = sorted(os.listdir(d))
        need(dirs[d] == sorted(os.path.basename(p) for p in files if os.path.dirname(p) == d),
             f"{d} holds other names than the read set")
    return {"schema": "f0-census/1", "root": root, "files": files, "dirs": dirs}


def census_check(census, m, root):
    """The member's reads as the census recorded them: same lstat, and the two staged dirs list the same names."""
    paths = [m["reference"]["staged"]]
    for r in m["reads"]:
        if r["kind"] in ("staged", "inplace"):
            paths.append(r["path"])
        elif r["kind"] == "staged-dir":
            need(sorted(os.listdir(r["path"])) == census["dirs"].get(r["path"]), f"{r['path']} lists other names")
            paths += [os.path.join(r["path"], n) for n in census["dirs"][r["path"]]]
    for p in paths:
        need(p in census["files"], f"{p} is not in the census")
        want = {k: v for k, v in census["files"][p].items() if k != "sha256"}
        need(lstat_rec(p) == want, f"{p} changed since the census")
    return len(paths)


def job(table, census, m, pool, pw, wrapper_root, producer, run=None):
    """One member on one pool: gates, the wrapper's run, the census again, then its rerun-check against f0b."""
    import subprocess
    run = run or subprocess.run
    need(pool in POOLS, f"pool {pool!r}")
    pc = (table.get("producer_commit") or {}).get(m["class"])
    need(pc is not None, f"{m['class']}: no producer commit in the table (resolve_producers.py after the postfetch)")
    need(os.path.basename(producer.rstrip("/")) == f"producer-{pc}", f"{producer} is not the table's producer-{pc}")
    check_member(table, m["name"], m["class"], load_prot())
    n = census_check(census, m, census["root"])
    for r in m["reads"]:
        if r["kind"] == "repo":
            got = sha256_file(os.path.join(wrapper_root, r["path"]))
            need(got == r["sha256"], f"{r['path']} at the deploy hashes to {got[:8]}, not {r['sha256'][:8]}")
    out = os.path.join(pw, f"out-{pool}-{m['name']}")
    os.mkdir(out, 0o750)                                        # fresh: refuses an existing directory
    argv = concrete_argv(m, out, producer)
    w = os.path.join(wrapper_root, m["wrapper"])
    rc = run([*SRUN, sys.executable, "-I", "-B", w, *argv], cwd=wrapper_root).returncode
    census_check(census, m, census["root"])
    man = os.path.join(pw, f"manifest-{pool}-{m['name']}.tsv")
    with open(man, "x", encoding="utf-8") as fh:
        fh.write(f"{m['product']}\t{m['reference']['sha256']}\n")
    rr = os.path.join(pw, f"rerun-{pool}-{m['name']}.json")
    rrc = run([sys.executable, "-I", "-B", w, "rerun-check", "--remade", out, "--saved",
               os.path.dirname(m["reference"]["staged"]), "--manifest", man, "--out", rr], cwd=wrapper_root).returncode
    verdict = None
    if rrc == 0 and os.path.isfile(rr):
        with open(rr, encoding="utf-8") as fh:
            doc = json.load(fh)
        verdict = doc.get("schema") == "ensemble-rerun/1" and doc.get("pass") is True and doc.get("n_checked") == 1
    return {"member": m["name"], "pool": pool, "census_files": n, "run_rc": rc, "rerun_rc": rrc,
            "rerun": "PASS" if (rc == 0 and verdict) else "FAIL", "out": out, "rerun_json": rr}


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def tbl(p):
        p.add_argument("--table", required=True)
        p.add_argument("--expect-table-sha256", required=True)
    p = sub.add_parser("member"); tbl(p); p.add_argument("--name", required=True); p.add_argument("--class", dest="cls", required=True)
    p = sub.add_parser("credit"); tbl(p); p.add_argument("--name", required=True); p.add_argument("--root", default=ROOT)
    p.add_argument("--bank-verdict")
    p = sub.add_parser("sbatch"); p.add_argument("words", nargs=argparse.REMAINDER)
    p = sub.add_parser("scan"); p.add_argument("files", nargs="+")
    p = sub.add_parser("postfetch"); tbl(p); p.add_argument("--root", default=ROOT)
    p.add_argument("--receipt", required=True); p.add_argument("--expect-receipt-sha256", required=True)
    p = sub.add_parser("smoke"); tbl(p)
    p = sub.add_parser("preflight"); tbl(p); p.add_argument("--root", default=ROOT)
    p.add_argument("--read-set", required=True); p.add_argument("--expect-read-set-sha256", required=True)
    p.add_argument("--bank-verdict", required=True); p.add_argument("--expect-bank-verdict-sha256", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("job"); tbl(p); p.add_argument("--census", required=True)
    p.add_argument("--expect-census-sha256", required=True); p.add_argument("--name", required=True)
    p.add_argument("--pool", required=True); p.add_argument("--pw", required=True)
    p.add_argument("--wrapper-root", required=True); p.add_argument("--producer", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "sbatch":
            w = a.words[1:] if a.words[:1] == ["--"] else a.words
            print(json.dumps({"sbatch": "OK", "pool": sbatch_ok(w)}))
            return 0
        if a.cmd == "scan":
            for f in a.files:
                with open(f, encoding="utf-8") as fh:
                    print(json.dumps({"scan": "OK", "file": f, "sbatch_lines": scan(fh.read(), f)}))
            return 0
        t = load_table(a.table, a.expect_table_sha256)
        if a.cmd == "member":
            check_member(t, a.name, a.cls, load_prot())
            print(json.dumps({"member": "OK", "name": a.name, "class": a.cls}))
        elif a.cmd == "credit":
            m = member(t, a.name)
            bv = None
            if a.bank_verdict:
                with open(a.bank_verdict, encoding="utf-8") as fh:
                    bv = fh.read()
            listed = tape_receipt(a.root)
            for r in m["reads"]:
                if r["kind"] == "staged":
                    credit(r["path"], r["sha256"], a.root, receipt=listed, bank_verdict=bv)
            credit(m["reference"]["staged"], m["reference"]["sha256"], a.root, receipt=listed)
            print(json.dumps({"credit": "OK", "name": a.name}))
        elif a.cmd == "postfetch":
            ok, rows = postfetch(t, a.root, load_receipt(a.receipt, a.expect_receipt_sha256))
            for r in rows:
                print(json.dumps(r, sort_keys=True))
            print(json.dumps({"postfetch": "PASS" if ok else "FAIL", "n": len(rows),
                              "failed": sum(not r["pass"] for r in rows)}))
            return 0 if ok else 3
        elif a.cmd == "smoke":
            print(json.dumps(smoke_lines(t), indent=1, sort_keys=True))
        elif a.cmd == "preflight":
            bv = load_pinned(a.bank_verdict, a.expect_bank_verdict_sha256).decode()
            doc = preflight(t, read_set_rows(a.read_set, a.expect_read_set_sha256), a.root, bv)
            text = json.dumps(doc, indent=1, sort_keys=True) + "\n"
            with open(a.out, "x", encoding="utf-8") as fh:
                fh.write(text)
            print(json.dumps({"preflight": "OK", "files": len(doc["files"]), "census": a.out,
                              "census_sha256": hashlib.sha256(text.encode()).hexdigest()}))
        elif a.cmd == "job":
            census = json.loads(load_pinned(a.census, a.expect_census_sha256))
            need(census.get("schema") == "f0-census/1" and census.get("root") == ROOT, "not an f0-census/1 at ROOT")
            res = job(t, census, member(t, a.name), a.pool, a.pw, a.wrapper_root, a.producer)
            print(json.dumps(res, sort_keys=True))
            return 0 if res["rerun"] == "PASS" else 3
        return 0
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
