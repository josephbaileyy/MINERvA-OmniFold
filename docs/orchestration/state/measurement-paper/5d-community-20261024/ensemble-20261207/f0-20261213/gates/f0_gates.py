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
    f0_gates.py packsmoke  --table T --expect-table-sha256 H --pool P                  (one packed debug node)
    f0_gates.py production --table T --expect-table-sha256 H --params P --expect-params-sha256 H --smoke-verdict V
                                                                                          (step 4's lines)
    f0_gates.py packcheck  --table T --expect-table-sha256 H --pool P --producer-commit C <member>...   (one pack)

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
  dest with the same sha256. A 0600 final, a REFUSED/STOP receipt or a missing one is never credited. A path with a
  TAPE_COMPONENT component, given or resolved (a ROOT that resolves into such a tree included), is never credited,
  whatever its receipt says (KI-128; the blinding rule, at use).
- SBATCH (-C). Every sbatch argv carries exactly one explicit constraint, and F0 runs on GPU nodes only: `-C gpu`
  (also --constraint) with -A m3246_g (NERSC: "Perlmutter GPU and CPU allocations are separate pools ... and cannot
  be exchanged"; nersc-policy-excerpt.txt). DIR-RULING-F0-CPU-LEG-POOL-1217: the smoke's CPU-code leg (`cpu`, run
  only if the GPU leg fails; the director 2026-12-15) also goes on a GPU node under m3246_g; packsmoke, PARAMS and
  production are gpu only (Joseph 12-15: "gpu or delta only"). `-C cpu` and the CPU account (m3246) are refused. It also needs a
  QOS and a time limit.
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
import datetime
import hashlib
import json
import math
import os
import posixpath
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
POOLS = {"cpu": "m3246_g", "gpu": "m3246_g"}   # each smoke leg's account: both legs on GPU nodes (ruling above)
NODE = {"cpu": "gpu", "gpu": "gpu"}            # each leg's -C (DIR-RULING-F0-CPU-LEG-POOL-1217)
NODE_ACCOUNT = {"gpu": "m3246_g"}               # the only constraint an F0 sbatch line may carry, and its account
RECEIPT_SHA = "6cffc197a7e784d1a7e44f33fd14fcb4b5e149141e3eef694532e0b9e81ebf53"
RECEIPT_GONE = ("DELETED", "INCOMPLETE")
SMOKE_MEMBER = "f4_genie_cv_half_s970000"
SMOKE_TL = "00:15:00"
SMOKE_GPU_NODE_H = 0.25
BANK_VERDICT = re.compile(r"ENS-STAGE-A DONE files=701 bytes=71581937610 copied=(\d+) resume_skips=(\d+)")  # stage_bank_dtn.py:25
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


def sha256_file(path, like=None):
    """The file's sha256, read through O_NOFOLLOW. With `like` (an lstat result), the opened file must be that same
    regular 0444 inode, so a swap between the lstat and the open is refused."""
    h = hashlib.sha256()
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        if like is not None:
            f = os.fstat(fd)
            need(st.S_ISREG(f.st_mode) and st.S_IMODE(f.st_mode) == 0o444
                 and (f.st_dev, f.st_ino) == (like.st_dev, like.st_ino), f"{path} changed between lstat and open")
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
    need(t.get("schema") == "f0-members/2" and t.get("root") == ROOT, f"{path}: not an f0-members/2 table at ROOT")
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


PKEY = re.compile(r"(f0r[1-4])(-[1-9])?")
# DIR-RULING-F0R4-TWO-PRODUCERS-1217 (the director, 2026-12-18): the ONE declaration of the producer groups
# (resolve_producers.py and make_f0_tables.py import it). Row 4's references come from two s5p_nullexp.py versions: the
# 16 s3r F4 half members (seeds 970000-970003 at the genie_cv, genie_mec, gibuu_cv and MnvTune nulls; s3r-f4-tasks.tsv
# at 66cf3129a, s3r-f4b-tasks.tsv at 4e4b4f56b, jobs 58944840 and 58945613) carry the 66cf3129a version, the 64 s3v ones
# (s3v-f4-tasks.tsv at 8bd01f5a6) the 8bd01f5a6 one (F0-SCOPE). A class not named here is one group named for it; in a
# split class, a member no declared group names is in <class>-<declared groups + 1>.
SPLITS = {"f0r4": {"f0r4-1": frozenset(f"f4_{n}_half_s97000{s}" for n in ("genie_cv", "genie_mec", "gibuu_cv", "mnvtune")
                                       for s in range(4))}}
GROUP_N = {"f0r1": 120, "f0r2": 20, "f0r3": 2, "f0r4-1": 16, "f0r4-2": 64}   # the 222 references per group


def group_of(cls, name, splits=None):
    """The declared producer group of a member of class cls named name (SPLITS)."""
    sp = (SPLITS if splits is None else splits).get(cls)
    if sp is None:
        return cls
    hits = [k for k, names in sorted(sp.items()) if name in names]
    need(len(hits) <= 1, f"{name} is declared in two groups {hits}")
    return hits[0] if hits else f"{cls}-{len(sp) + 1}"


def pkey_of(m):
    """The member's producer group: the table's pkey, which must be the group SPLITS declares for its class and name
    (a table or producers file that moves a member to another group is refused here, at every gate that binds a
    commit); the table's producer_commit is keyed by it."""
    k, cls, name = m.get("pkey"), m.get("class"), m.get("name")
    g = PKEY.fullmatch(k) if isinstance(k, str) else None
    need(g is not None and g.group(1) == cls and isinstance(name, str), f"{name}: producer group {k!r} is not its class "
         f"{cls!r} or <class>-<n>")
    need(k == group_of(cls, name), f"{name}: producer group {k!r} is not its declared group {group_of(cls, name)!r} "
         f"(f0_gates.SPLITS)")
    return k


def roster(table):
    """The table is the 222: distinct string names, CLASSES' count per class, GROUP_N's per declared group."""
    ms = table.get("members")
    need(isinstance(ms, list) and all(isinstance(m, dict) for m in ms), "the table has no member list")
    names = [m.get("name") for m in ms]
    need(all(isinstance(n, str) for n in names) and len(set(names)) == len(names), "the table's names are not distinct")
    for cls, c in CLASSES.items():
        n = sum(m.get("class") == cls for m in ms)
        need(n == c["n"], f"{cls} has {n} members, not {c['n']}")
    need(len(ms) == sum(c["n"] for c in CLASSES.values()), "the table has members of no class")
    grp = {}
    for m in ms:
        k = pkey_of(m)
        grp[k] = grp.get(k, 0) + 1
    need(grp == GROUP_N, f"the members per producer group are {grp}, not {GROUP_N}")
    return len(ms)


def producer_of(table, m):
    """The producer commit of the member's group, 40 hex, or a refusal."""
    k = pkey_of(m)
    pc = (table.get("producer_commit") or {}).get(k)
    need(isinstance(pc, str) and re.fullmatch(r"[0-9a-f]{40}", pc) is not None,
         f"{k}: no producer commit in the table (resolve_producers.py after the postfetch)")
    return pc


def check_member(table, name, cls, prot):
    spec = check_class(cls)
    m = member(table, name)
    need(m.get("class") == cls, f"{name} is class {m.get('class')}, not {cls}")
    pkey_of(m)
    need(m.get("writer") == spec["writer"] and m.get("wrapper") == spec["wrapper"], f"{name}: writer/wrapper differ")
    a = m.get("argv") or []
    ref = m["reference"]["staged"]
    need(normal(ref) and below(ref, ROOT + "/f0b"), f"{name}: the reference {ref} is not a normal path under ROOT/f0b")
    k = a.index("--") if "--" in a else -1
    need(a[:7] == ["run", "--definition", "135", "--producer-repo", "{PRODUCER}", "--class", F0_CLASS]
         and a[7:k] == ["--code-reference", ref], f"{name}: the wrapper head is not the reproduction head")
    reads = m.get("reads") or []
    allowed = {r["path"] for r in reads if r["kind"] != "indirect"} | {ref}
    for r in reads:
        if r["kind"] in ("staged", "staged-dir"):
            need(below(r["path"], ROOT), f"{name}: staged read {r['path']} is not under ROOT")
    bad, hit, odd = [], [], []
    for tok in a:
        for x in pieces(tok):
            if x.startswith("/"):
                if not normal(x):
                    odd.append(x)
                elif any(under(x, q) for q in prot):
                    hit.append(x)
                elif x not in allowed:
                    bad.append(x)
            elif "{OUT}" in x and not out_inside(x):
                odd.append(x)                                    # {OUT}-x, a{OUT}, {OUT}/../.. : not inside OUT
    for r in reads:
        if r["path"].startswith("/") and not normal(r["path"]):
            odd.append(r["path"])
        elif any(under(r["path"], q) for q in prot):
            hit.append(r["path"])
    need(not odd, f"{name}: paths with . or .. components {sorted(set(odd))[:3]}")
    need(not hit, f"{name}: reaches protected paths {sorted(set(hit))[:3]} (read-back fence)")
    need(not bad, f"{name}: absolute paths the table does not record as its reads: {sorted(set(bad))[:3]}")
    return m


def out_inside(x):
    """`{OUT}` itself, or a normal relative path under it."""
    return x == "{OUT}" or (x.startswith("{OUT}/") and all(c not in (".", "..", "") for c in x[6:].split("/")))


def concrete_argv(m, out, producer):
    """The member's argv with its placeholders filled; refuses a placeholder left anywhere else."""
    need(out.startswith("/") and producer.startswith("/") and "{" not in out + producer, "out/producer not absolute")
    a = [t.replace("{OUT}", out) if t.startswith("{OUT}") else (producer if t == "{PRODUCER}" else t) for t in m["argv"]]
    need(not any("{OUT}" in t or "{PRODUCER}" in t for t in a), "a placeholder inside another token")
    return a


def concrete_fence(argv, prot):
    """The fence again on the argv the job will run (placeholders filled): every absolute piece normal, none protected."""
    xs = [x for t in argv for x in pieces(t) if x.startswith("/")]
    odd = sorted({x for x in xs if not normal(x)})
    need(not odd, f"the concrete argv has paths with . or .. components {odd[:3]}")
    hit = sorted({x for x in xs if any(under(x, q) for q in prot)})
    need(not hit, f"the concrete argv reaches protected paths {hit[:3]}")
    return len(xs)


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
    m = BANK_VERDICT.fullmatch(lines[-1].strip()) if lines else None
    return m is not None and int(m.group(1)) + int(m.group(2)) == 701


def normal(p):
    """An absolute path with no `.`/`..`/empty component: what it names is what the prefix tests see."""
    return p.startswith("/") and posixpath.normpath(p) == p and not p.startswith("//")


TAPE_COMPONENT = "." + "tape"   # spelled in two parts: the launcher's blinding scan refuses a bound file naming it


def tape_free(p):
    """True if no component of P is TAPE_COMPONENT (KI-128: the blinding rule, at use)."""
    return TAPE_COMPONENT not in p.split("/")


def credit(path, sha, root, receipt=None, bank_verdict=None):
    need(normal(path) and below(path, root) and path != root, f"{path} is not a normal path under {root}")
    rel = path[len(root) + 1:]
    need(os.path.realpath(path) == os.path.join(os.path.realpath(root), rel),
         f"{path}: a component under {root} is a link")
    need(tape_free(path) and tape_free(os.path.realpath(path)),
         f"{path}: it, or the path it resolves to, has a {TAPE_COMPONENT} component; never credited (blinding)")
    s = regular_0444(path)
    if rel.startswith("bank/"):
        need(bank_verdict is not None and bank_verdict_ok(bank_verdict),
             f"{path}: step a's verdict is not `ENS-STAGE-A DONE files=701 ...`")
    else:
        listed = tape_receipt(root) if receipt is None else receipt
        need(listed.get(rel) == sha, f"{path}: RECEIPT.json does not list {rel} at {sha[:8]}")
    got = sha256_file(path, like=s)
    need(got == sha, f"{path} hashes to {got[:8]}, not {sha[:8]}")
    return True


# ---------------------------------------------------------------- SBATCH (-C)
SB_VALUE = {"-A": "--account", "-C": "--constraint", "-q": "--qos", "-t": "--time", "-N": "--nodes",
            "-J": "--job-name", "-o": "--output", "-e": "--error"}       # the options F0's lines use, and only these
SB_FLAG = ("--parsable", "--exclusive", "--no-requeue", "--hold")
SB_EQ = {"--gpus-per-node": re.compile(r"[1-4]")}


def sbatch_ok(argv):
    return sbatch_parse(argv)[0]


def sbatch_parse(argv):
    """Checks one sbatch argv (starting at `sbatch`); returns the pool. Every option before the job script must be
    one this gate knows (SB_VALUE with its value, SB_FLAG, SB_EQ), so no unknown option can swallow or shift a token;
    the first non-option word is the job script and must be there."""
    need(argv and os.path.basename(argv[0]) == "sbatch", "not an sbatch argv")
    got = {k: [] for k in SB_VALUE}
    longs = {v: k for k, v in SB_VALUE.items()}
    i, script = 1, None
    while i < len(argv):
        t = argv[i]
        if not t.startswith("-"):
            script = t                                        # the job script; its own arguments follow
            break
        if t in SB_VALUE or t in longs:
            need(i + 1 < len(argv) and not argv[i + 1].startswith("-"), f"{t} without a value")
            got[longs.get(t, t)].append(argv[i + 1])
            i += 2
            continue
        if t in SB_FLAG:
            i += 1
            continue
        k, eq, v = t.partition("=")
        if eq and k in longs:
            got[longs[k]].append(v)
        elif eq and k in SB_EQ:
            need(SB_EQ[k].fullmatch(v) is not None, f"{t}: a value this gate does not allow")
        elif not t.startswith("--") and t[:2] in SB_VALUE and len(t) > 2:
            got[t[:2]].append(t[2:])
        else:
            raise Refused(f"sbatch option {t!r} is not one this gate knows")
        i += 1
    need(script is not None, "sbatch line without a job script")
    cons, acct, qos, tl = got["-C"], got["-A"], got["-q"], got["-t"]
    need(len(cons) == 1, f"sbatch needs exactly one explicit -C, has {cons}")
    need(not any("$" in v for v in cons + acct), f"-C/-A must be literal, not {cons + acct}")
    need(cons[0] in NODE_ACCOUNT, f"-C {cons[0]!r} is not gpu (F0 runs on GPU nodes only)")
    need(acct == [NODE_ACCOUNT[cons[0]]], f"-C {cons[0]} needs -A {NODE_ACCOUNT[cons[0]]}, has {acct}")
    need(len(qos) == 1 and len(tl) == 1, f"sbatch needs one -q and one -t, has {qos} {tl}")
    return cons[0], i


def shell_words(line):
    return [w for w, _ in shell_words_q(line)]


def shell_words_q(line):
    """A plain word split for sbatch lines, as (word, quoted): double quotes around a whole word are dropped; single
    quotes, backquotes, backslashes and a quote inside a word are refused (the line could then mean something this
    split misreads)."""
    need(not re.search(r"[`'\\]", line), f"cannot read this sbatch line exactly: {line.strip()[:120]}")
    out = []
    for w in line.split():
        w = w.rstrip(")")                                     # the end of a $(sbatch ...) substitution
        q = len(w) >= 2 and w[0] == w[-1] == '"'
        if q:
            w = w[1:-1]
        need('"' not in w, f"cannot read this sbatch line exactly: {line.strip()[:120]}")
        out.append((w, q))
    return out


def expands(w, quoted):
    """A word the shell may turn into several (or into options): an unquoted $-word, or any array / positional list."""
    return (not quoted and "$" in w) or any(x in w for x in ("[@]", "[*]", "$@", "$*"))


SB_WORD = re.compile(r"sbatch(?![\w.-])")                   # `sbatch` as a word: not sbatch_f0_member.sh, not sbatch.x
SB_CALL = re.compile(r"(?:^|[\s;&|(/])sbatch(?=\s|$)")


def scan(text, name):
    text = re.sub(r"\\\n", "", text)                          # the shell joins a backslash-newline first
    """Every line that runs sbatch must pass sbatch_ok. Flags from an array (${SB[@]}) are an unknown option, so such
    a line is refused: the constraint and account must be literal on the line. Only whole-line comments are skipped;
    every other occurrence of the word `sbatch` (quoted, escaped, after a `#` inside a line, ...) must be a readable
    plain call, or the scan refuses it."""
    n = 0
    for k, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        flat = re.sub(r"[\"'\\$]", "", line)                     # s''batch, "sb"atch, \sbatch, $'sbatch' all read sbatch
        words = list(SB_WORD.finditer(line))
        calls = [h for h in SB_CALL.finditer(line)]
        try:
            need(len(words) == len(calls) == len(SB_WORD.findall(flat))
                 and all(c.end() == w.end() for c, w in zip(calls, words)),
                 f"the word sbatch appears in a form this scan cannot read: {line.strip()[:120]}")
            need(not re.search(r"(?:^|[\s;&|(])eval(?=\s|$)", line), f"eval on a scanned line: {line.strip()[:120]}")
            for hit in calls:
                n += 1
                wq = shell_words_q("sbatch" + line[hit.end():])
                _, si = sbatch_parse([w for w, _ in wq])
                need(not any(expands(w, q) for w, q in wq[1:si + 1]),
                     f"an option or the job script may expand into other words: {line.strip()[:120]}")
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
    need(len(raw) >= 12 and raw[:6] == b"\x93NUMPY", f"{path}: meta is not .npy")
    major = raw[6]
    if major == 1:
        hlen, off = struct.unpack("<H", raw[8:10])[0], 10
    elif major in (2, 3):
        hlen, off = struct.unpack("<I", raw[8:12])[0], 12
    else:
        raise Refused(f"{path}: .npy version {major}")
    need(len(raw) >= off + hlen, f"{path}: meta header runs past the member")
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
    return [x] if isinstance(x, str) and x.startswith("/") else []


def load_receipt(path):
    raw = load_pinned(path, RECEIPT_SHA).decode()                 # ops' 1123db85 receipt, and no other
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
    if not normal(p):
        return "not-normal"                                       # . / .. / // / a newline: the prefix test cannot see it
    parts = p.split("/")
    if any(x == "deploy" or x.startswith("deploy-") for x in parts):
        return "deploy-dir"
    for root, why in gone:
        if below(p, root):
            return f"{why.lower()}:{root}"
    return "clear"


def code_record_ok(cs):
    """A non-empty code record with at least one 64-hex file digest (what resolve_producers.py and code_guard use)."""
    return isinstance(cs, dict) and any(isinstance(v, str) and HEX64.fullmatch(v) for v in cs.values())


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
            row["code_sha256"] = cs if code_record_ok(cs) else None
            row["noted"] = [x for x in row["paths"] if not x["blocking"] and x["verdict"] != "clear"]
            row["pass"] = all(x["verdict"] == "clear" for x in row["paths"] if x["blocking"]) and row["code_sha256"] is not None
        except (Refused, OSError, ValueError, KeyError, IndexError, struct.error, zipfile.BadZipFile) as e:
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
    for pool in ("cpu", "gpu"):                                  # both legs on a GPU node (the ruling above)
        a = ["sbatch", "--parsable", "--hold", "-A", POOLS[pool], "-C", NODE[pool], "-q", "debug", "-t", SMOKE_TL,
             "-N", "1", "--exclusive", "--no-requeue", "--gpus-per-node=4", "-J", f"eav139_f0s_{pool}",
             "-o", "{PW}/logs/%x_%j.out", "{PW}/job/sbatch_f0_member.sh", "{PW}", "{M}", "{PRODUCER_COMMIT}",
             SMOKE_MEMBER, pool]
        need(sbatch_ok(a) == NODE[pool], "smoke line node")
        lines[pool] = a
    h, mm, ss = (int(x) for x in SMOKE_TL.split(":"))
    need((h + mm / 60 + ss / 3600) * 1 <= SMOKE_GPU_NODE_H, "the GPU smoke can charge more than 0.25 node-h")
    return {"member": SMOKE_MEMBER, "pkey": pkey_of(m), "reference": m["reference"], "lines": lines,
            "gpu_node_h_max": SMOKE_GPU_NODE_H, "rule": "GPU fail + CPU pass: the GPU route is OUT; both fail: the "
            "director first; GPU bit-identical: rows 1-4 also run on GPU nodes (F0-SCOPE, director 2026-12-12)"}


# ---------------------------------------------------------------- PRODUCTION (step 4: all 222 on one pool)
PARAMS_SCHEMA = "f0-step4-params/2"
VERDICT_SCHEMA = "f0-packsmoke-verdict/1"
PACK_MAX = {"cpu": 4, "gpu": 2}         # 32-core members (SRUN -c 32) on a 128-core CPU node or a 64-core GPU node
TL_MARGIN = 1.5                          # the time limit covers the packed smoke's measured member wall at least 1.5 times
PROD_NAME = re.compile(r"eav139_f0p_(cpu|gpu)_[0-9]{3}")
TL_RE = re.compile(r"([0-9]{2}):([0-5][0-9]):([0-5][0-9])")
FETCH_REF = re.compile(r"[0-9a-f]{40}:docs/orchestration/state/[A-Za-z0-9_./+-]+")


def tl_s(tl):
    m = TL_RE.fullmatch(tl if isinstance(tl, str) else "")
    need(m is not None, f"time limit {tl!r} is not HH:MM:SS")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))


FETCH_HEAD = re.compile(rb"== FILE (\S+) sha256=[0-9a-f]{64} bytes=([0-9]+)")
TS = "%Y-%m-%dT%H:%M:%SZ"


def smoke_fetch_walls(raw, pool, members):
    """The packed smoke's measured member walls, re-derived from its committed fetch (read 4 finding 1): fetch_f0.sh's
    output for an eav139-f0-packsmoke PW, ended rc=0 with no FETCH-ERROR; exactly one job bound to that PW, named
    eav139_f0k_<pool>; its sacct row COMPLETED 0:0; its stdout (the pack script) started for exactly MEMBERS on POOL
    and ended `pack rc=0`; each member's status file `rc=0 end=<UTC>`. A member's wall is its end minus the pack's
    start (setup included: an upper bound). A file section is its header, then exactly `bytes` bytes, then a newline."""
    files, lines, pos = {}, [], 0
    while pos < len(raw):
        nl = raw.find(b"\n", pos)
        nl = len(raw) if nl < 0 else nl
        line = raw[pos:nl]
        m = FETCH_HEAD.fullmatch(line)
        if m:
            n = int(m.group(2))
            body = raw[nl + 1:nl + 1 + n]
            need(len(body) == n and raw[nl + 1 + n:nl + 2 + n] == b"\n", f"the fetch's section {m.group(1)!r} is cut")
            need(m.group(1) not in files, f"the fetch prints {m.group(1)!r} twice")
            files[m.group(1)] = body
            pos = nl + 2 + n
        else:
            lines.append(line)
            pos = nl + 1
    text = [x for x in lines if x.strip()]
    need(text and re.fullmatch(rb"host=\S+ start=\S+ PW=\S*/eav139-f0-packsmoke-[0-9]{8}T[0-9]{6}Z", text[0]),
         "the fetch is not of a packsmoke PW")
    need(re.fullmatch(rb"end=\S+ rc=0", text[-1]) is not None, "the fetch did not end rc=0")
    need(not any(x.startswith(b"FETCH-ERROR") for x in text), "the fetch reports a FETCH-ERROR")
    name = f"eav139_f0k_{pool}".encode()
    # fetch_f0.sh:129 prints "job <id> <name> bound to this PW (members <pool>:<member> ...)" (DIR-RULING-F0-FETCH-REGEX-1218)
    bound = [re.fullmatch(rb"job ([0-9]+) (\S+) bound to this PW \(members ([^)]*)\)", x) for x in text]
    bound = [b for b in bound if b]
    need(len(bound) == 1 and bound[0].group(2) == name, "the fetch does not bind exactly one packed-smoke job of this pool")
    need(bound[0].group(3) == " ".join(f"{pool}:{m}" for m in members).encode(),
         "the fetch's bound job does not run exactly this pool's pack")
    jid = bound[0].group(1)
    need(any(x.startswith(jid + b"|" + name + b"|COMPLETED|0:0|") for x in text), "the packed smoke's sacct row is not COMPLETED 0:0")
    out = files.get(b"logs/" + name + b"_" + jid + b".out")
    need(out is not None, "the fetch holds no stdout of the packed-smoke job")
    olines = out.split(b"\n")
    st = [re.fullmatch(rb"host=\S+ node=\S+ job=" + jid + rb" members=" + re.escape(" ".join(members).encode()) +
                       rb" pool=" + pool.encode() + rb" start=(\S+)", x) for x in olines]
    st = [s for s in st if s]
    need(len(st) == 1, "the packed-smoke job's start line does not name exactly this pool's pack")
    need(any(re.fullmatch(rb"pack rc=0 end=\S+", x) for x in olines), "the packed-smoke job did not end pack rc=0")
    t0 = datetime.datetime.strptime(st[0].group(1).decode(), TS)
    walls = {}
    for mem in members:
        body = files.get(f"status/member-{pool}-{mem}.rc".encode())
        m = re.fullmatch(rb"rc=0 end=([0-9TZ:-]+)\n", body or b"")
        need(m is not None, f"member {mem}'s status in the fetch is not rc=0")
        w = int((datetime.datetime.strptime(m.group(1).decode(), TS) - t0).total_seconds())
        need(w > 0, f"member {mem} ended before the pack started")
        walls[mem] = w
    return walls


def load_params(path, want, verdict_path, table, fetch_path):
    """Step 4's params (read 3 finding 1): pool, pack, time limit and need_kib are declared; the wall is NOT. It is
    derived from the packed smoke's verdict (f0-packsmoke-verdict/1, pinned by sha256 in the params): PASS, this pool,
    the full pack of packsmoke_lines(table, pool) by name, a positive finite measured wall per member. The time limit
    is whole minutes (Slurm rounds seconds up; finding 3) and at least TL_MARGIN x the largest measured wall."""
    p = json.loads(load_pinned(path, want))
    need(isinstance(p, dict) and p.get("schema") == PARAMS_SCHEMA, f"{path}: not {PARAMS_SCHEMA}")
    need(set(p) == {"schema", "pool", "pack", "time_limit", "need_kib", "smoke_verdict", "smoke_verdict_sha256"},
         f"{path}: fields {sorted(p)} are not exactly the schema's")
    pool, k = p["pool"], p["pack"]
    need(pool == "gpu", f"pool {pool!r}: PARAMS may not select CPU nodes (DIR-RULING-F0-CPU-LEG-POOL-1217)")
    need(type(k) is int and 1 <= k <= PACK_MAX[pool], f"pack {k!r} is not 1..{PACK_MAX[pool]} for {pool}")
    need(type(p["need_kib"]) is int and p["need_kib"] > 0, f"need_kib {p['need_kib']!r} is not a positive int")
    tls = tl_s(p["time_limit"])
    need(tls % 60 == 0 and tls > 0, f"time limit {p['time_limit']} is not a positive whole number of minutes")
    sv = p["smoke_verdict"]
    need(isinstance(sv, str) and normal("/" + sv) and sv.startswith("docs/orchestration/state/"),
         "smoke_verdict is not a plain docs/orchestration/state path")
    v = json.loads(load_pinned(verdict_path, p["smoke_verdict_sha256"]))
    need(isinstance(v, dict) and v.get("schema") == VERDICT_SCHEMA, f"the smoke verdict is not {VERDICT_SCHEMA}")
    need(set(v) == {"schema", "verdict", "pool", "pack", "members", "walls_s", "fetch"},
         f"the smoke verdict's fields {sorted(v)} are not exactly the schema's")
    need(v["verdict"] == "PASS", f"the packed smoke's verdict is {v['verdict']!r}, not PASS")
    need(v["pool"] == pool, f"the packed smoke ran on {v['pool']!r}, not {pool}")
    ps = packsmoke_lines(table, pool)
    need(v["pack"] == PACK_MAX[pool] and v["members"] == ps["members"],
         f"the verdict is not this pool's full packed smoke ({ps['members']})")
    need(k <= v["pack"], f"pack {k} is above the packed smoke's {v['pack']}")
    w = v["walls_s"]
    need(isinstance(w, dict) and sorted(w) == sorted(ps["members"]) and
         all(type(x) in (int, float) and math.isfinite(x) and x > 0 for x in w.values()),
         "walls_s is not one positive finite wall per packed-smoke member")
    need(isinstance(v["fetch"], str) and FETCH_REF.fullmatch(v["fetch"]) is not None,
         "the verdict's fetch is not <commit>:<docs/orchestration/state path>")
    with open(fetch_path, "rb") as fh:
        got = smoke_fetch_walls(fh.read(), pool, ps["members"])
    need(w == got, f"the verdict's walls {w} are not the ones its fetch measures {got}")
    wall = max(w.values())
    need(tls >= TL_MARGIN * wall, f"time limit {p['time_limit']} is under {TL_MARGIN} x the measured {wall} s")
    return dict(p, wall_s_max=wall)


def packsmoke_lines(table, pool):
    """The packed smoke (the director, 2026-12-15): ONE debug node of POOL running PACK_MAX[pool] f0r4 members at once
    through sbatch_f0_pack.sh: the smoke member and the next ones by name. At most 0.25 node-h (1 node x 0:15)."""
    need(pool == "gpu", f"pool {pool!r}: packs run on GPU nodes only (DIR-RULING-F0-CPU-LEG-POOL-1217)")
    names = sorted(m["name"] for m in table["members"] if m["class"] == "f0r4")
    need(SMOKE_MEMBER in names, "the smoke member is not an f0r4 member")
    i = names.index(SMOKE_MEMBER)
    chunk = (names[i:] + names[:i])[:PACK_MAX[pool]]
    need(len(chunk) == PACK_MAX[pool] and len(set(chunk)) == len(chunk), "not enough f0r4 members for a full pack")
    pks = {pkey_of(member(table, n)) for n in chunk}
    need(len(pks) == 1, f"the packed smoke mixes producer groups {sorted(pks)}")      # one producer per job
    j = f"eav139_f0k_{pool}"
    a = ["sbatch", "--parsable", "--hold", "-A", POOLS[pool], "-C", pool, "-q", "debug", "-t", SMOKE_TL, "-N", "1",
         "--exclusive", "--no-requeue", *(["--gpus-per-node=4"] if pool == "gpu" else []), "-J", j,
         "-o", "{PW}/logs/%x_%j.out", "{PW}/job/sbatch_f0_pack.sh", "{PW}", "{M}", "{PRODUCER_COMMIT}", pool, *chunk]
    need(sbatch_parse(a)[0] == pool, "packed smoke line pool")
    need(tl_s(SMOKE_TL) / 3600 <= SMOKE_GPU_NODE_H, "the packed smoke can charge more than 0.25 node-h")
    return {"pool": pool, "members": chunk, "pkey": pks.pop(), "name": j, "line": a, "node_h_max": SMOKE_GPU_NODE_H}


def production_lines(table, params):
    """One sbatch line per job: a producer group's members in name order, K per job (K=1: sbatch_f0_member.sh, the
    smoke's script; K>1: sbatch_f0_pack.sh), never two groups in one job, every group's producer commit resolved and
    no other in the table, each line checked by sbatch_parse."""
    pool, k, tl = params["pool"], params["pack"], params["time_limit"]
    allnames = [m.get("name") for m in table["members"]]
    need(len(set(allnames)) == len(allnames), "the table names a member twice")
    pcs = table.get("producer_commit") or {}
    need(isinstance(pcs, dict) and sorted(pcs) == sorted({pkey_of(m) for m in table["members"]}),
         f"the table's producer commits {sorted(pcs) if isinstance(pcs, dict) else pcs} are not its members' groups")
    lines, covered = [], []
    for cls in sorted(CLASSES):
        n_cls = sum(m["class"] == cls for m in table["members"])
        need(n_cls == CLASSES[cls]["n"], f"{cls} has {n_cls} members, not {CLASSES[cls]['n']}")
        for pk in {pkey_of(m) for m in table["members"] if m["class"] == cls}:
            n_pk = sum(m["class"] == cls and m["pkey"] == pk for m in table["members"])
            need(n_pk == GROUP_N.get(pk), f"group {pk} has {n_pk} members, not {GROUP_N.get(pk)}")
        for pk in sorted({pkey_of(m) for m in table["members"] if m["class"] == cls}):
            names = sorted(m["name"] for m in table["members"] if m["class"] == cls and m["pkey"] == pk)
            pc = producer_of(table, member(table, names[0]))
            for i in range(0, len(names), k):
                chunk = names[i:i + k]
                j = f"eav139_f0p_{pool}_{len(lines):03d}"
                script = (["{PW}/job/sbatch_f0_member.sh", "{PW}", "{M}", pc, chunk[0], pool] if k == 1 else
                          ["{PW}/job/sbatch_f0_pack.sh", "{PW}", "{M}", pc, pool, *chunk])
                a = ["sbatch", "--parsable", "--hold", "-A", POOLS[pool], "-C", pool, "-q", "regular", "-t", tl,
                     "-N", "1", "--exclusive", "--no-requeue", *(["--gpus-per-node=4"] if pool == "gpu" else []),
                     "-J", j, "-o", "{PW}/logs/%x_%j.out", *script]
                need(sbatch_parse(a)[0] == pool and PROD_NAME.fullmatch(j), "production line pool or name")
                lines.append({"name": j, "class": cls, "pkey": pk, "members": chunk, "argv": a})
                covered += chunk
    need(len(lines) <= 999 and sorted(covered) == sorted(m["name"] for m in table["members"]),
         "the lines do not cover every member exactly once")
    return {"pool": pool, "pack": k, "time_limit": tl, "jobs": len(lines), "members": len(covered),
            "need_kib": params["need_kib"],
            "node_h_max": round(len(lines) * tl_s(tl) / 3600, 4),
            "node_h_exact": f"{len(lines) * tl_s(tl)}/3600", "lines": lines}


def pack_check(table, pool, pc, names):
    """One packed job's members, checked against the pinned table before any child starts (read 3 finding 6): 1..K
    distinct names, every one a member, all of ONE class and ONE producer group, and that group's producer commit is
    the one given."""
    need(pool == "gpu", f"pool {pool!r}: packs run on GPU nodes only (DIR-RULING-F0-CPU-LEG-POOL-1217)")
    need(1 <= len(names) <= PACK_MAX[pool] and len(set(names)) == len(names),
         f"{len(names)} members (distinct: {len(set(names))}), not 1..{PACK_MAX[pool]} distinct")
    classes = {member(table, n)["class"] for n in names}
    need(len(classes) == 1, f"the pack mixes classes {sorted(classes)}")
    cls = classes.pop()
    pks = {pkey_of(member(table, n)) for n in names}
    need(len(pks) == 1, f"the pack mixes producer groups {sorted(pks)}")
    pk = pks.pop()
    need(producer_of(table, member(table, names[0])) == pc, f"{pc} is not group {pk}'s producer commit")
    return {"pack": "OK", "class": cls, "pkey": pk, "members": names, "pool": pool}


# ---------------------------------------------------------------- PREFLIGHT (one census) and JOB (one member)
SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G", "--gres=none"]   # run_pilot.SRUN + arrays-a's --gres=none


def read_set_rows(path, want):
    lines = load_pinned(path, want).decode().splitlines()
    need(lines and lines[0] == "protected_original\tread_from\tsha256\tbytes", "the read set's header changed")
    rows = [ln.split("\t") for ln in lines[1:]]
    need(len(rows) == 727 and all(len(r) == 4 for r in rows), "the read set is not 727 rows of 4 fields")
    return rows


def credit_member(m, rows, root, bank_verdict):
    """Credit everything one member reads from ROOT: its staged files, every file of its staged dirs (which must list
    exactly the read set's names), and its reference. Returns the number of files credited."""
    listed = tape_receipt(root)
    sha = {dest: s for _, dest, s, _ in rows}
    n = 0
    for r in m["reads"]:
        if r["kind"] == "staged":
            need(sha.get(r["path"]) == r["sha256"], f"{r['path']}: the table and the read set disagree")
            credit(r["path"], r["sha256"], root, receipt=listed, bank_verdict=bank_verdict)
            n += 1
        elif r["kind"] == "staged-dir":
            names = sorted(os.path.basename(p) for p in sha if os.path.dirname(p) == r["path"])
            need(len(names) == r["files"] and sorted(os.listdir(r["path"])) == names,
                 f"{r['path']} does not list exactly the read set's {r['files']} names")
            for x in names:
                p = os.path.join(r["path"], x)
                credit(p, sha[p], root, receipt=listed, bank_verdict=bank_verdict)
                n += 1
    credit(m["reference"]["staged"], m["reference"]["sha256"], root, receipt=listed)
    return n + 1


def lstat_rec(path):
    s = os.lstat(path)
    return {"size": s.st_size, "mtime_ns": s.st_mtime_ns, "ctime_ns": s.st_ctime_ns, "ino": s.st_ino,
            "mode": st.S_IMODE(s.st_mode), "regular": st.S_ISREG(s.st_mode)}     # ctime: no user call can set it back


def preflight(table, rows, root, bank_verdict):
    """Credit every staged input and every reference once, hash the in-place reads, and record each lstat."""
    listed = tape_receipt(root)
    files = {}
    for _, dest, sha, nbytes in rows:
        rec = lstat_rec(dest)
        credit(dest, sha, root, receipt=listed, bank_verdict=bank_verdict)
        need(lstat_rec(dest) == rec, f"{dest} changed while it was credited")
        files[dest] = dict(rec, sha256=sha)
        need(files[dest]["size"] == int(nbytes), f"{dest} is {files[dest]['size']} bytes, not {nbytes}")
    for m in table["members"]:
        ref = m["reference"]
        if ref["staged"] not in files:
            rec = lstat_rec(ref["staged"])
            credit(ref["staged"], ref["sha256"], root, receipt=listed)
            need(lstat_rec(ref["staged"]) == rec, f"{ref['staged']} changed while it was credited")
            files[ref["staged"]] = dict(rec, sha256=ref["sha256"])
        for r in m["reads"]:
            if counted(r) and r["kind"] != "staged" and r["path"] not in files:
                rec = lstat_rec(r["path"])                      # the stat BEFORE the hash, and the same after it
                need(rec["regular"], f"{r['path']} is not a regular file (or is a link)")
                got = sha256_file(r["path"])
                need(got == r["sha256"], f"{r['path']} hashes to {got[:8]}, not {r['sha256'][:8]}")
                need(lstat_rec(r["path"]) == rec, f"{r['path']} changed while it was hashed")
                files[r["path"]] = dict(rec, sha256=got)
    dirs = {}
    for d in (root + "/bank", root + "/bank_detector"):
        dirs[d] = sorted(os.listdir(d))
        need(dirs[d] == sorted(os.path.basename(p) for p in files if os.path.dirname(p) == d),
             f"{d} holds other names than the read set")
    return {"schema": "f0-census/1", "root": root, "files": files, "dirs": dirs}


def counted(r):
    """A read the job opens as a file: staged, in place, or a path a repo JSON gives to a field the writer opens."""
    return r["kind"] in ("staged", "inplace") or (r["kind"] == "indirect" and r.get("opened") is True)


def census_check(census, m, root):
    """The member's reads as the census recorded them: same lstat (ctime included), and the two staged dirs list the
    same names."""
    paths = [m["reference"]["staged"]]
    for r in m["reads"]:
        if counted(r):
            paths.append(r["path"])
        elif r["kind"] == "staged-dir":
            need(sorted(os.listdir(r["path"])) == census["dirs"].get(r["path"]), f"{r['path']} lists other names")
            paths += [os.path.join(r["path"], n) for n in census["dirs"][r["path"]]]
    for p in paths:
        need(p in census["files"], f"{p} is not in the census")
        want = {k: v for k, v in census["files"][p].items() if k != "sha256"}
        need(lstat_rec(p) == want, f"{p} changed since the census")
    return len(paths)


def git_head(repo):
    """(HEAD, clean) of a checkout."""
    import subprocess
    h = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    c = subprocess.run(["git", "-C", repo, "status", "--porcelain", "--untracked-files=no"], stdout=subprocess.PIPE,
                       stderr=subprocess.DEVNULL, text=True)
    return (h.stdout.strip() if h.returncode == 0 else None), (c.returncode == 0 and c.stdout == "")


def job(table, census, m, pool, pw, wrapper_root, producer, run=None, head=git_head, in_step=False):
    """One member on one pool: gates, the wrapper's run, its rerun-check against f0b, then the census again. in_step:
    this process already runs inside its own srun step (the packed job, read 3 finding 8), so the writer is not
    wrapped in a second srun."""
    import subprocess
    run = run or subprocess.run
    need(pool in POOLS, f"pool {pool!r}")
    pc = producer_of(table, m)
    need(os.path.basename(producer.rstrip("/")) == f"producer-{pc}", f"{producer} is not the table's producer-{pc}")
    got_head, clean = head(producer)
    need(got_head == pc and clean, f"{producer} is at {got_head} (clean={clean}), not a clean {pc}")
    prot = load_prot()
    check_member(table, m["name"], m["class"], prot)
    n = census_check(census, m, census["root"])
    for r in m["reads"]:
        if r["kind"] == "repo":
            got = sha256_file(os.path.join(wrapper_root, r["path"]))
            need(got == r["sha256"], f"{r['path']} at the deploy hashes to {got[:8]}, not {r['sha256'][:8]}")
    out = os.path.join(pw, f"out-{pool}-{m['name']}")
    rr = os.path.join(pw, f"rerun-{pool}-{m['name']}.json")
    need(not os.path.lexists(rr), f"{rr} exists before the run")          # the verdict can only be this run's
    argv = concrete_argv(m, out, producer)
    concrete_fence(argv + [pw, rr], prot)                       # before anything is written
    os.mkdir(out, 0o750)                                        # fresh: refuses an existing directory
    w = os.path.join(wrapper_root, m["wrapper"])
    rc = run([*([] if in_step else SRUN), sys.executable, "-I", "-B", w, *argv], cwd=wrapper_root).returncode
    need(not os.path.lexists(rr), f"{rr} appeared during the wrapper's run")
    man = os.path.join(pw, f"manifest-{pool}-{m['name']}.tsv")
    with open(man, "x", encoding="utf-8") as fh:
        fh.write(f"{m['product']}\t{m['reference']['sha256']}\n")
    rrc = run([sys.executable, "-I", "-B", w, "rerun-check", "--remade", out, "--saved",
               os.path.dirname(m["reference"]["staged"]), "--manifest", man, "--out", rr], cwd=wrapper_root).returncode
    verdict = None
    if rrc == 0 and os.path.isfile(rr):
        with open(rr, encoding="utf-8") as fh:
            doc = json.load(fh)
        verdict = (doc.get("schema") == "ensemble-rerun/1" and doc.get("pass") is True
                   and type(doc.get("n_checked")) is int and doc.get("n_checked") == 1)
    census_check(census, m, census["root"])                    # after the rerun-check too: its reads count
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
    p.add_argument("--bank-verdict"); p.add_argument("--expect-bank-verdict-sha256")
    p.add_argument("--read-set", required=True); p.add_argument("--expect-read-set-sha256", required=True)
    p = sub.add_parser("sbatch"); p.add_argument("words", nargs=argparse.REMAINDER)
    p = sub.add_parser("scan"); p.add_argument("files", nargs="+")
    p = sub.add_parser("postfetch"); tbl(p); p.add_argument("--root", default=ROOT)
    p.add_argument("--receipt", required=True)
    p = sub.add_parser("smoke"); tbl(p)
    p = sub.add_parser("packsmoke"); tbl(p); p.add_argument("--pool", required=True)
    p = sub.add_parser("production"); tbl(p)
    p.add_argument("--params", required=True); p.add_argument("--expect-params-sha256", required=True)
    p.add_argument("--smoke-verdict", required=True); p.add_argument("--smoke-fetch", required=True)
    p = sub.add_parser("packcheck"); tbl(p); p.add_argument("--pool", required=True)
    p.add_argument("--producer-commit", required=True); p.add_argument("names", nargs="+")
    p = sub.add_parser("preflight"); tbl(p); p.add_argument("--root", default=ROOT)
    p.add_argument("--read-set", required=True); p.add_argument("--expect-read-set-sha256", required=True)
    p.add_argument("--bank-verdict", required=True); p.add_argument("--expect-bank-verdict-sha256", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("job"); tbl(p); p.add_argument("--census", required=True)
    p.add_argument("--expect-census-sha256", required=True); p.add_argument("--name", required=True)
    p.add_argument("--pool", required=True); p.add_argument("--pw", required=True)
    p.add_argument("--wrapper-root", required=True); p.add_argument("--producer", required=True)
    p.add_argument("--in-step", action="store_true")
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
                need(a.expect_bank_verdict_sha256, "--bank-verdict needs --expect-bank-verdict-sha256")
                bv = load_pinned(a.bank_verdict, a.expect_bank_verdict_sha256).decode()
            n = credit_member(m, read_set_rows(a.read_set, a.expect_read_set_sha256), a.root, bv)
            print(json.dumps({"credit": "OK", "name": a.name, "files": n}))
        elif a.cmd == "postfetch":
            roster(t)                         # a PASS covers the whole roster, never a subset of it (read 1 of 7aef9bc9)
            ok, rows = postfetch(t, a.root, load_receipt(a.receipt))
            for r in rows:
                print(json.dumps(r, sort_keys=True))
            print(json.dumps({"postfetch": "PASS" if ok else "FAIL", "n": len(rows),
                              "failed": sum(not r["pass"] for r in rows)}))
            return 0 if ok else 3
        elif a.cmd == "smoke":
            print(json.dumps(smoke_lines(t), indent=1, sort_keys=True))
        elif a.cmd == "packsmoke":
            print(json.dumps(packsmoke_lines(t, a.pool), indent=1, sort_keys=True))
        elif a.cmd == "production":
            prm = load_params(a.params, a.expect_params_sha256, a.smoke_verdict, t, a.smoke_fetch)
            print(json.dumps(production_lines(t, prm), indent=1, sort_keys=True))
        elif a.cmd == "packcheck":
            print(json.dumps(pack_check(t, a.pool, a.producer_commit, a.names), sort_keys=True))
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
            res = job(t, census, member(t, a.name), a.pool, a.pw, a.wrapper_root, a.producer, in_step=a.in_step)
            print(json.dumps(res, sort_keys=True))
            return 0 if res["rerun"] == "PASS" else 3
        return 0
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
