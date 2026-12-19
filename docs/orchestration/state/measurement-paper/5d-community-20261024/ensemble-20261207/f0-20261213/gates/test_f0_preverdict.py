"""Tests for f0_preverdict.py rev 2 (D02; read 1 of 34aa201e, 16 findings). Two bases:

* the REAL committed production fetch and submit receipts (no run records: rows 1-4 ran before fetch (B));
* GOOD: that same fetch with, for every bound member, the three run-record files fetch_f0.sh (B) prints, built here
  from the PRODUCER's forms, not from the gate: the run record of the wrapper's ``record = {...}``
  (``ens_<w>.py``), the writer argv after the FIRST ``--`` (``ens_capture.split_run_args``), the code guard row of
  ``ens_capture.code_guard`` with digests read from git at the producer commit, the code digests at the deploy M, and
  ``finish_run``'s SHA256SUMS and done marker over the MANIFEST digests; plus the RUN RECORDS v2 line in the exact
  words fetch_f0.sh echoes. GOOD must reach VERDICT PASS (the positive control); every STOP test edits ONE thing.

Run: python3 -I -B -m unittest discover -s <gates> -p test_f0_preverdict.py"""
import contextlib
import functools
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import f0_preverdict as pv  # noqa: E402

REPO = Path(os.environ.get("F0_REPO") or HERE.parents[7]).resolve()   # the mutant copy sets F0_REPO
PKG = REPO / pv.PKG
FETCH = PKG / "fetch-run-20261218/fetch-20261218T232159Z"
SUBMIT = PKG / "submit-run-20261218/submit-20261218T203233Z"
FETCH_SHA = "81677b60286f4e1c07d0b50afc9724289ff0154d9718892303ca0399be6c9c17"   # 33cea318, read 12-19
SUBMIT_SHA = "6408b54680704184bace297aa323a0a1fafd195c6812269eed51fcbf6ba536f6"  # 7c0e5028
RR_CRITS = ("R-ARGV", "R-CODE", "R-DONE", "R-INPUT", "R-PRODUCT", "R-RUN")
S5N, S5P, PVL = "nominal_a0_s800000", "f4_genie_cv_half_s970000", "L-5D-PV_e_closure_nuwro"
RAW = (FETCH / "s.out").read_bytes()
SRAW = (SUBMIT / "s.out").read_bytes()
MEMBERS = json.loads((REPO / pv.MEMBERS).read_text())
BYNAME = {m["name"]: m for m in MEMBERS["members"]}
ENS = REPO / "nd-unfolding/ensemble"
D139 = hashlib.sha256(b"a product made at definition 139").hexdigest()


def H(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def dumps(obj) -> bytes:
    """ensemble_common.write_json_atomic's form."""
    return (json.dumps(obj, indent=1, sort_keys=True, default=str) + "\n").encode()


# ---- the real receipts' parts, read with this file's own regexes
PW = re.search(rb"^host=\S+ start=\S+ PW=(/\S+)$", RAW, re.M).group(1).decode()
_ms = sorted(set(re.findall(rb"^host=\S+ start=\S+ M=([0-9a-f]{40}) mode=submit ", SRAW, re.M)))
assert len(_ms) == 1
M = _ms[0].decode()
_i = RAW.index(b"\n== MANIFEST (") + 1
HEAD = RAW[:_i]
_nl = RAW.index(b"\n", _i)
MAN_HDR_LINE = RAW[_i:_nl + 1]
_rows = RAW[_nl + 1:].split(b"\n")
assert _rows[-1] == b"" and _rows[-2].startswith(b"end=")
END_LINE = _rows[-2] + b"\n"
MAN = {}                                    # rel -> the row's bytes, in order
for _r in _rows[:-2]:
    MAN[_r.split(b"\t", 2)[2].decode()] = _r
MAN_SHA = {k: v.split(b"\t", 1)[0].decode() for k, v in MAN.items()}
BOUND = re.findall(rb"^job ([0-9]+) (eav139_f0p_gpu_[0-9]{3}) bound to this PW \(members ([^)]*)\)$", RAW, re.M)
JOB_OF = {mm.decode().split(":", 1)[1]: jid.decode() for jid, _, ms in BOUND for mm in ms.split(b" ")}
FETCH_SH = (PKG / "launch/fetch_f0.sh").read_text()
_rrl = re.search(r'^echo "(== RUN RECORDS v2 files=\$RRN bytes=\$RRB [^"]*)"$', FETCH_SH, re.M)
assert _rrl, "fetch_f0.sh's RUN RECORDS v2 echo"


def rr_line(n: int, b: int) -> bytes:
    """The line fetch_f0.sh echoes, with its two counters."""
    return _rrl.group(1).replace("$RRN", str(n)).replace("$RRB", str(b)).encode() + b"\n"


def stem_of(name: str) -> str:
    hits = [k for k in MAN if re.fullmatch(rf"out-gpu-{re.escape(name)}/ensemble-union/RUN-[^/]+\.json", k)]
    assert len(hits) == 1, (name, hits)
    return hits[0].rsplit("/", 1)[1][:-5]


# ---- git, read here directly (not through the gate's helpers)
def git(*a) -> bytes:
    return subprocess.run(["git", "-C", str(REPO), *a], check=True, capture_output=True).stdout


@functools.lru_cache(maxsize=None)
def blob(commit: str, path: str) -> str:
    return H(git("cat-file", "blob", f"{commit}:{path}"))


@functools.lru_cache(maxsize=None)
def unique_basenames(commit: str) -> dict:
    seen: dict = {}
    for rel in git("ls-tree", "-r", "-z", "--name-only", commit).decode().split("\0"):
        if rel:
            seen.setdefault(rel.rsplit("/", 1)[-1], []).append(rel)
    return {b: ps[0] for b, ps in seen.items() if len(ps) == 1}


@functools.lru_cache(maxsize=None)
def tree_oids(commit: str) -> dict:
    """path -> git object id at commit (to find a file that differs between two commits without hashing all)."""
    out = {}
    for ent in git("ls-tree", "-r", "-z", commit).decode().split("\0"):
        if ent:
            meta, path = ent.split("\t", 1)
            out[path] = meta.split(" ")[2]
    return out


def guard_files(pc: str, w: str) -> dict:
    """code_guard's ``files``: the reference meta's code keys (``s5n_pseudo.py``, ``ll5d:fd_1b_c2.py``), each the
    digest of the producer's unique tracked file of that basename."""
    u = unique_basenames(pc)
    keys = [k for k in (f"{w}.py", "flat_index.py", "s5c_unfold.py", "pvl_lib.py") if k in u]
    assert keys, (pc, w)
    files = {k: blob(pc, u[k]) for k in keys}
    files[f"x:{keys[0]}"] = files[keys[0]]           # the ``<prefix>:<basename>`` key form
    return files


def code_digests(x: dict) -> dict:
    """code_digests(extra): ens_capture.py, ensemble_common.py, UNION_B_FILES and the wrapper's own file, at M."""
    u = unique_basenames(M)
    out = {"ens_capture.py": blob(M, "nd-unfolding/ensemble/ens_capture.py"),
           "ensemble_common.py": blob(M, "nd-unfolding/ensemble/ensemble_common.py"),
           x["wrapper"].rsplit("/", 1)[1]: blob(M, x["wrapper"])}
    for k in ("ensemble_data.py", "evw5d.py", "ess_capture.py"):
        if k in u:
            out[k] = blob(M, u[k])
    return out


def writer_argv(x: dict) -> list:
    """split_run_args: the writer argv is everything after the FIRST ``--`` (ens_capture.py, rest.index("--"))."""
    a = x["argv"]
    out = f"{PW}/out-gpu-{x['name']}"
    return [out if t == "{OUT}" else out + t[5:] if t.startswith("{OUT}/") else t for t in a[a.index("--") + 1:]]


def record(name: str, **over) -> dict:
    """The wrapper's run record after finish_run set its verdict (ens_pvl_unfold.py:103-120 and siblings)."""
    x = BYNAME[name]
    w, prod, pc = x["writer"], x["product"], MEMBERS["producer_commit"][x["pkey"]]
    d = f"out-gpu-{name}"
    side = prod[:-4] + ".union.npz"
    files = guard_files(pc, w)
    rec = {"schema": "ensemble-run/1", "writer": w, "writer_argv": writer_argv(x), "definition": "135",
           "producer_repo": f"{PW}/deploy/producer-{pc}", "module_origins": {"pass": True, "rows": []},
           "slurm_job": JOB_OF[name], "node": "nid008123", "hostname": "nid008123",
           "code_sha256": code_digests(x),
           "code_guard": {"pass": True, "rows": [{"reference": x["reference"]["staged"].rsplit("/", 1)[1],
                                                  "pass": True, "n_files": len(files), "differ": {},
                                                  "files": files}]},
           "mode": "reproduction", "role": "closure", "class": MEMBERS["class_name"],
           "input_check": {"pass": True, "mode": "reproduction"}, "normalization": {"data_pot": 1.0},
           "writer_rc": 0, "refused": None,
           "side_files": [{"product": prod, "product_sha256": MAN_SHA[f"{d}/{prod}"], "side": side,
                           "side_sha256": MAN_SHA[f"{d}/ensemble-union/{side}"]}],
           "complete": {"pass": True, "n_expected": 1, "n_pass": 1, "unexpected_products": [],
                        "rows": [{"product": prod, "pass": True}]},
           "module_origins_after": {"pass": True}, "inputs_after": {"pass": True, "mode": "reproduction"},
           "verdict": "PASS"}
    rec.update(over)
    return rec


def rr_files(name: str, rec=None, rec_bytes=None, products=None, sums=None, done=None, man=None) -> dict:
    """finish_run's three files for one member, {rel: bytes}: the record, then SHA256SUMS and the done marker over the
    product, side file and record at their digests. ``products``/``sums``/``done`` edit one stage; ``man`` gives the
    MANIFEST digests (default: the real fetch's)."""
    x = BYNAME[name]
    prod, d, st = x["product"], f"out-gpu-{name}", stem_of(name)
    side = prod[:-4] + ".union.npz"
    man = man or MAN_SHA
    rb = rec_bytes if rec_bytes is not None else dumps(rec if rec is not None else record(name))
    p = {prod: man[f"{d}/{prod}"], f"ensemble-union/{side}": man[f"{d}/ensemble-union/{side}"],
         f"ensemble-union/{st}.json": H(rb)}
    if products:
        products(p)
    sb = "".join(f"{v}  {k}\n" for k, v in sorted(p.items())).encode()
    if sums:
        sb = sums(sb)
    dd = {"schema": "ensemble-capture/1", "verdict": "PASS", "products": p, "sha256sums": f"{st}.SHA256SUMS",
          "sha256sums_sha256": H(sb), "run_record": f"ensemble-union/{st}.json"}
    if done:
        done(dd)
    return {f"{d}/{st}.done": dumps(dd), f"{d}/{st}.SHA256SUMS": sb, f"{d}/ensemble-union/{st}.json": rb}


GOOD_FILES = {name: rr_files(name) for name in sorted(BYNAME)}


def assemble(files=None, line=None, head=HEAD, man_over=None, before_line=b"") -> bytes:
    """The fetch with these run-record FILE sections (after the other FILEs, as fetch_f0.sh prints them), the RUN
    RECORDS v2 line (counted from them unless ``line``) and their MANIFEST rows; ``man_over`` {rel: (digest, size)}
    sets other rows."""
    files = files if files is not None else {k: v for f in GOOD_FILES.values() for k, v in f.items()}
    sec = b"".join(f"== FILE {rel} sha256={H(b)} bytes={len(b)}\n".encode() + b + b"\n" for rel, b in files.items())
    ln = line if line is not None else rr_line(len(files), sum(len(b) for b in files.values()))
    rows = dict(MAN)
    for rel, b in files.items():
        rows[rel] = f"{H(b)}\t{len(b)}\t{rel}".encode()
    for rel, (dg, sz) in (man_over or {}).items():
        rows[rel] = f"{dg}\t{sz}\t{rel}".encode()
    return head + sec + before_line + ln + MAN_HDR_LINE + b"".join(r + b"\n" for r in rows.values()) + END_LINE


def with_member(name: str, **kw) -> bytes:
    files = {k: v for n, f in GOOD_FILES.items() for k, v in (rr_files(name, **kw) if n == name else f).items()}
    return assemble(files)


GOOD = assemble()


def with_objects(d: Path) -> None:
    """Make scratch dir d a git repo that reads this checkout's objects (alternates; nothing is written there)."""
    subprocess.run(["git", "-C", str(d), "init", "-q"], check=True)
    common = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir").decode().strip())
    (d / ".git/objects/info/alternates").write_text(f"{common / 'objects'}\n")


def run(raw=GOOD, rc_txt=b"0\n", sraw=SRAW, repo=REPO):
    d = Path(tempfile.mkdtemp(prefix="f0pv-"))
    try:
        (d / "f").mkdir()
        (d / "s").mkdir()
        (d / "f/s.out").write_bytes(raw)
        (d / "f/s-rc.txt").write_bytes(rc_txt)
        (d / "s/s.out").write_bytes(sraw)
        return pv.check(d / "f", H(raw), d / "s", H(sraw), repo)
    finally:
        shutil.rmtree(d)


def crits(lines, verdict="FAIL"):
    out = {}
    for ln in lines:
        if ln.startswith(verdict + " "):
            c = ln.split(" ", 2)[1]
            out[c] = out.get(c, 0) + 1
    return out


def fails(lines, crit, who):
    return any(re.match(rf"FAIL {crit} {re.escape(who)}( |$)", ln) for ln in lines)


def only_fail(lines, crit, who):
    """The member fails exactly this criterion (and so the verdict)."""
    bad = [ln.split(" ")[1] for ln in lines if re.match(rf"FAIL \S+ {re.escape(who)}( |$)", ln)]
    return bad == [crit] and lines[-2].startswith("VERDICT FAIL")


def set_file(raw: bytes, rel: str, body: bytes) -> bytes:
    """Replace FILE rel's body, its header and its MANIFEST row (the real format, consistent)."""
    m = re.search(rb"^== FILE " + re.escape(rel.encode()) + rb" sha256=([0-9a-f]{64}) bytes=([0-9]+)\n", raw, re.M)
    assert m, rel
    raw = raw[:m.start()] + f"== FILE {rel} sha256={H(body)} bytes={len(body)}\n".encode() + body + \
        raw[m.end() + int(m.group(2)):]
    return set_man(raw, rel, H(body), len(body))


def set_man(raw: bytes, rel: str, digest: str, size: int) -> bytes:
    rx = re.compile(rb"^([0-9a-f]{64}|size-only)\t[0-9]+\t" + re.escape(rel.encode()) + rb"$", re.M)
    assert len(rx.findall(raw)) == 1, rel
    return rx.sub(f"{digest}\t{size}\t{rel}".encode(), raw)


def file_body(raw: bytes, rel: str) -> bytes:
    m = re.search(rb"^== FILE " + re.escape(rel.encode()) + rb" sha256=[0-9a-f]{64} bytes=([0-9]+)\n", raw, re.M)
    return raw[m.end():m.end() + int(m.group(1))]


def edit_json(raw: bytes, rel: str, fn) -> bytes:
    d = json.loads(file_body(raw, rel))
    fn(d)
    return set_file(raw, rel, dumps(d))


def sub1(raw: bytes, a: bytes, b: bytes) -> bytes:
    assert raw.count(a) == 1, a
    return raw.replace(a, b)


# =====================================================================================================================
class RealReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rc, cls.lines = run(RAW)

    def test_pins_are_the_committed_receipts(self):
        self.assertEqual(H(RAW), FETCH_SHA)
        self.assertEqual(H(SRAW), SUBMIT_SHA)

    def test_fail_only_on_the_run_records(self):
        self.assertEqual(self.rc, 1)
        self.assertEqual(crits(self.lines), {"R-RUNREC": 1, **{c: 222 for c in RR_CRITS}})
        self.assertIn("FAIL R-RUNREC run : a legacy fetch: no RUN RECORDS v2 line", self.lines)
        rr = [ln for ln in self.lines if ln.startswith("FAIL ") and ln.split(" ")[1] in RR_CRITS]
        self.assertTrue(all(ln.endswith("run record not in the fetch") for ln in rr))
        self.assertEqual(crits(self.lines, "PASS"), {"R-FETCH": 1, "R-ROSTER": 1, "R-DEPLOY": 1, "C-BIND-CLASS": 1,
                                                     "R-JOB": 222, "R-STATUS": 222, "R-LOG": 222, "R-MANIFEST": 222,
                                                     "R-RERUNFILE": 222, "C-BIND": 222})
        self.assertTrue(self.lines[-2].startswith("VERDICT FAIL (0/222 members;"))

    def test_r_input_fails_only_for_the_missing_record(self):
        # the census half passes on the real receipt; only the run record's input checks are missing
        ri = [ln for ln in self.lines if ln.startswith("FAIL R-INPUT ")]
        self.assertEqual(len(ri), 222)
        self.assertTrue(all(ln.split(" : ", 1)[1] == "run record not in the fetch" for ln in ri))


class PositiveControl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rc, cls.lines = run(GOOD)

    def test_good_receipt_passes(self):
        self.assertEqual(crits(self.lines), {}, [ln for ln in self.lines if ln.startswith("FAIL")][:5])
        self.assertEqual(self.rc, 0)
        self.assertEqual(self.lines[-2], "VERDICT PASS (222/222 members; R-FETCH, R-ROSTER, R-DEPLOY, R-RUNREC, "
                                         "C-BIND-CLASS)")
        self.assertTrue(self.lines[-1].endswith(" verdict=PASS"))
        for name in (S5N, S5P, PVL):
            self.assertIn(f"MEMBER {name} PASS (12/12 criteria)", self.lines)

    def test_runrec_counts_what_was_printed(self):
        n = sum(len(f) for f in GOOD_FILES.values())
        b = sum(len(v) for f in GOOD_FILES.values() for v in f.values())
        self.assertEqual(n, 666)
        self.assertIn(f"PASS R-RUNREC run : {n} files, {b} bytes", self.lines)

    def test_bind_lines_carry_the_planted_digests(self):
        for name in (S5N, S5P, PVL):
            f = GOOD_FILES[name]
            st = stem_of(name)
            d = f"out-gpu-{name}"
            ln = next(x for x in self.lines if x.startswith(f"BIND {name} "))
            self.assertIn(f"record={H(f[f'{d}/ensemble-union/{st}.json'])}", ln)
            self.assertIn(f"done={H(f[f'{d}/{st}.done'])}", ln)
            self.assertIn(f"sums={H(f[f'{d}/{st}.SHA256SUMS'])}", ln)
            self.assertIn(f"product={MAN_SHA[d + '/' + BYNAME[name]['product']]}", ln)


# ---- read 1, finding 1 (BLOCKER): R-ARGV is the argv after the FIRST --
class Argv(unittest.TestCase):
    def test_s5n_has_two_separators(self):
        a = BYNAME[S5N]["argv"]
        self.assertEqual(a.count("--"), 2)          # --candidate R -- ...: the split point matters

    def test_last_separator_split_fails(self):
        x = BYNAME[S5N]
        a = x["argv"]
        last = a[len(a) - a[::-1].index("--"):]
        out = f"{PW}/out-gpu-{S5N}"
        last = [out if t == "{OUT}" else t for t in last]
        rc, lines = run(with_member(S5N, rec=record(S5N, writer_argv=last)))
        self.assertTrue(only_fail(lines, "R-ARGV", S5N), [ln for ln in lines if ln.startswith("FAIL")])

    def test_unsubstituted_out_fails(self):
        a = BYNAME[PVL]["argv"]
        rc, lines = run(with_member(PVL, rec=record(PVL, writer_argv=a[a.index("--") + 1:])))
        self.assertTrue(only_fail(lines, "R-ARGV", PVL))

    def test_other_input_digest_fails(self):
        wa = writer_argv(BYNAME[S5N])
        wa[wa.index("--expect-npz-sha256") + 1] = "f" * 64
        rc, lines = run(with_member(S5N, rec=record(S5N, writer_argv=wa)))
        self.assertTrue(only_fail(lines, "R-ARGV", S5N))


# ---- finding 2 (BLOCKER): the code guard is bound to the member's reference, the producer and M
class Code(unittest.TestCase):
    def guard(self, name, fn):
        rec = record(name)
        fn(rec["code_guard"], rec["code_guard"]["rows"][0])
        return run(with_member(name, rec=rec))

    def test_other_reference_fails(self):
        other = BYNAME[S5P]["reference"]["staged"].rsplit("/", 1)[1]
        rc, lines = self.guard(S5N, lambda g, r: r.update(reference=other))
        self.assertTrue(only_fail(lines, "R-CODE", S5N))

    def test_file_digest_not_the_producers_fails(self):
        rc, lines = self.guard(S5N, lambda g, r: r["files"].update({next(iter(r["files"])): "0" * 64}))
        self.assertTrue(only_fail(lines, "R-CODE", S5N))

    def test_untracked_basename_fails(self):
        rc, lines = self.guard(S5N, lambda g, r: (r["files"].update({"no_such_file.py": "0" * 64}),
                                                  r.update(n_files=len(r["files"]))))
        self.assertTrue(only_fail(lines, "R-CODE", S5N))

    def test_digest_at_another_producer_fails(self):
        # pvl's files at the s5n producer commit: tracked, unique, but not this member's producer
        pc1 = MEMBERS["producer_commit"]["f0r1"]
        pc3 = MEMBERS["producer_commit"]["f0r3"]
        self.assertNotEqual(pc1, pc3)
        u1, u3 = unique_basenames(pc1), unique_basenames(pc3)
        o1, o3 = tree_oids(pc1), tree_oids(pc3)
        k = next(b for b in sorted(set(u1) & set(u3)) if b.endswith(".py") and o1[u1[b]] != o3[u3[b]])
        # a file tracked once at both commits, at its f0r1 digest: real code, but not pvl's producer f0r3
        rc, lines = self.guard(PVL, lambda g, r: (r.update(files={k: blob(pc1, u1[k])}, n_files=1)))
        self.assertTrue(only_fail(lines, "R-CODE", PVL))
        rc, lines = self.guard(PVL, lambda g, r: (r.update(files={k: blob(pc3, u3[k])}, n_files=1)))
        self.assertEqual(rc, 0)                         # the control: the same key at f0r3's digest

    def test_guard_form(self):
        for fn in (lambda g, r: g.update(extra=1), lambda g, r: g.update({"pass": False}),
                   lambda g, r: r.update({"pass": False}), lambda g, r: r.update(differ={"a.py": {}}),
                   lambda g, r: r.update(n_files=len(r["files"]) + 1), lambda g, r: r.update(n_files=True),
                   lambda g, r: g["rows"].append(dict(r)), lambda g, r: r.update(files={})):
            rc, lines = self.guard(S5N, fn)
            self.assertTrue(only_fail(lines, "R-CODE", S5N))

    def test_code_sha256_not_at_m_fails(self):
        for k in ("ens_capture.py", "ensemble_common.py", "ens_s5n_pseudo.py"):
            rec = record(S5N)
            rec["code_sha256"][k] = "1" * 64
            rc, lines = run(with_member(S5N, rec=rec))
            self.assertTrue(only_fail(lines, "R-CODE", S5N), k)
        rec = record(S5N)
        del rec["code_sha256"]["ens_s5n_pseudo.py"]
        rc, lines = run(with_member(S5N, rec=rec))
        self.assertTrue(only_fail(lines, "R-CODE", S5N))


# ---- finding 3 (BLOCKER): the side npz, SHA256SUMS and done marker are bound (definition-139 plants)
class Done(unittest.TestCase):
    def product(self, name):
        return BYNAME[name]["product"]

    def test_def139_digest_in_the_done_products_fails(self):
        p = self.product(S5N)
        rc, lines = run(with_member(S5N, done=lambda d: d["products"].update({p: D139})))
        self.assertTrue(only_fail(lines, "R-DONE", S5N))

    def test_def139_digest_in_the_sums_fails(self):
        p = self.product(S5N)
        real = MAN_SHA[f"out-gpu-{S5N}/{p}"]
        rc, lines = run(with_member(S5N, sums=lambda b: b.replace(real.encode(), D139.encode())))
        self.assertTrue(only_fail(lines, "R-DONE", S5N))

    def test_def139_digest_through_sums_and_done_fails(self):
        # SHA256SUMS and the done marker agree with each other, both naming the 139 product
        p = self.product(S5N)
        rc, lines = run(with_member(S5N, products=lambda q: q.update({p: D139})))
        self.assertTrue(only_fail(lines, "R-DONE", S5N))

    def test_def139_side_npz_fails(self):
        # the union npz on disk is another file than the one the record and SHA256SUMS name
        side = f"out-gpu-{S5N}/ensemble-union/{self.product(S5N)[:-4]}.union.npz"
        files = {k: v for f in GOOD_FILES.values() for k, v in f.items()}
        rc, lines = run(assemble(files, man_over={side: (D139, 1234)}))
        bad = {ln.split(" ")[1] for ln in lines if re.match(rf"FAIL \S+ {re.escape(S5N)}( |$)", ln)}
        self.assertEqual(bad, {"R-PRODUCT", "R-DONE"})

    def test_def139_product_everywhere_fails_c_bind(self):
        # product file, record side row, SHA256SUMS and done all at the 139 digest: the rerun's remade product binds
        d = f"out-gpu-{S5N}"
        man = dict(MAN_SHA)
        man[f"{d}/{self.product(S5N)}"] = D139
        rec = record(S5N)
        rec["side_files"][0]["product_sha256"] = D139
        f = rr_files(S5N, rec=rec, man=man)
        files = {k: v for n, g in GOOD_FILES.items() for k, v in (f if n == S5N else g).items()}
        rc, lines = run(assemble(files, man_over={f"{d}/{self.product(S5N)}": (D139, 99)}))
        self.assertTrue(fails(lines, "C-BIND", S5N))
        self.assertTrue(fails(lines, "C-BIND-CLASS", "run"))

    def test_done_fields(self):
        for fn in (lambda d: d.update(verdict="FAIL"), lambda d: d.update(sha256sums_sha256="0" * 64),
                   lambda d: d.update(run_record="ensemble-union/RUN-other.json"), lambda d: d.update(extra=1),
                   lambda d: d.update(schema="ensemble-capture/0"), lambda d: d.update(sha256sums="x.SHA256SUMS"),
                   lambda d: d["products"].update({"other.npz": "0" * 64})):
            rc, lines = run(with_member(S5N, done=fn))
            self.assertTrue(only_fail(lines, "R-DONE", S5N))

    def test_sums_form(self):
        for fn in (lambda b: b + b"0" * 64 + b"  extra.npz\n", lambda b: b.replace(b"  ", b" "),
                   lambda b: b"".join(reversed(b.splitlines(keepends=True))), lambda b: b.rstrip(b"\n")):
            rc, lines = run(with_member(S5N, sums=fn))
            self.assertTrue(only_fail(lines, "R-DONE", S5N))

    def test_record_side_row(self):
        for k, v in (("product_sha256", D139), ("side_sha256", D139), ("side", "other.union.npz"),
                     ("product", "other.npz")):
            rec = record(S5N)
            rec["side_files"][0][k] = v
            rc, lines = run(with_member(S5N, rec=rec))
            self.assertTrue(fails(lines, "R-PRODUCT", S5N), k)

    def test_definition_139_record_fails(self):
        rc, lines = run(with_member(S5N, rec=record(S5N, definition="139")))
        self.assertTrue(only_fail(lines, "R-RUN", S5N))
        self.assertIn(f"FAIL R-RUN {S5N} : failed: ['definition']", lines)

    def test_a_done_row_hard_linked_not_read(self):
        st = stem_of(S5N)
        rel = f"out-gpu-{S5N}/{st}.done"
        files = {k: v for f in GOOD_FILES.values() for k, v in f.items() if k != rel}
        raw = assemble(files)
        raw = set_man(raw, rel, "0" * 64, 9).replace(f"{'0' * 64}\t9\t{rel}".encode(),
                                                      f"hard-linked-not-read\t9\t{rel}".encode())
        rc, lines = run(raw)
        self.assertTrue(fails(lines, "R-MANIFEST", S5N))
        self.assertTrue(fails(lines, "R-DONE", S5N))

    def test_a_done_or_sums_missing_fails(self):
        st = stem_of(S5N)
        for drop in (f"out-gpu-{S5N}/{st}.done", f"out-gpu-{S5N}/{st}.SHA256SUMS"):
            files = {k: v for f in GOOD_FILES.values() for k, v in f.items() if k != drop}
            rc, lines = run(assemble(files))
            self.assertTrue(fails(lines, "R-DONE", S5N), drop)
            self.assertTrue(fails(lines, "R-RUNREC", "run"))


# ---- finding 4 (BLOCKER): a correct argv does not pass with failed input evidence
class Input(unittest.TestCase):
    def test_input_checks(self):
        for k, v in (("input_check", {"pass": False, "mode": "reproduction"}),
                     ("inputs_after", {"pass": False, "mode": "reproduction"}),
                     ("input_check", {"pass": True, "mode": "reference-free"}),
                     ("inputs_after", {"pass": "true", "mode": "reproduction"}),
                     ("input_check", {"pass": True, "mode": "reproduction", "why": "x"})):
            rc, lines = run(with_member(S5N, rec=record(S5N, **{k: v})))
            self.assertTrue(only_fail(lines, "R-INPUT", S5N), (k, v))
        rec = record(S5N)
        del rec["inputs_after"]
        rc, lines = run(with_member(S5N, rec=rec))
        self.assertTrue(only_fail(lines, "R-INPUT", S5N))

    def test_census_files_count(self):
        rel = f"logs/member-gpu-{S5N}.log"
        body = file_body(GOOD, rel)
        m = re.search(rb'"census_files": ([0-9]+)', body)
        raw = set_file(GOOD, rel, body.replace(m.group(0), b'"census_files": %d' % (int(m.group(1)) + 1)))
        rc, lines = run(raw)
        self.assertTrue(only_fail(lines, "R-INPUT", S5N))


# ---- finding 5 (BLOCKER): path_content is tied to the member's writer argv
class PathContent(unittest.TestCase):
    def rerun(self, name, fn):
        return run(edit_json(GOOD, f"rerun-gpu-{name}.json", fn))

    def test_pvl_ratio_at_another_path_same_digest(self):
        def e(d):
            d["rows"][0]["path_content"]["ratio_file"].update(saved_path="/elsewhere/nuwro.json",
                                                              remade_path="/elsewhere/nuwro.json")
        rc, lines = self.rerun(PVL, e)
        self.assertTrue(only_fail(lines, "C-BIND", PVL))

    def test_s5p_alternative_present_without_its_option(self):
        def e(d):
            d["rows"][0]["path_content"]["alternative.path"] = dict(d["rows"][0]["path_content"]["hypothesis.path"])
        self.assertEqual(writer_argv(BYNAME[S5P]).count("--alternative"), 0)
        rc, lines = self.rerun(S5P, e)
        self.assertTrue(only_fail(lines, "C-BIND", S5P))

    def test_s5p_hypothesis_absent_although_named(self):
        rc, lines = self.rerun(S5P, lambda d: d["rows"][0]["path_content"].update(
            {"hypothesis.path": {"pass": True, "why": "absent in both"}}))
        self.assertTrue(only_fail(lines, "C-BIND", S5P))

    def test_s5p_hypothesis_other_digest(self):
        def e(d):
            h = d["rows"][0]["path_content"]["hypothesis.path"]
            h["sha256"] = h["remade_sha256"] = "0" * 64
        rc, lines = self.rerun(S5P, e)
        self.assertTrue(only_fail(lines, "C-BIND", S5P))

    def test_fields_extra_or_missing(self):
        rc, lines = self.rerun(S5N, lambda d: d["rows"][0]["path_content"].update(x={"pass": True}))
        self.assertTrue(only_fail(lines, "C-BIND", S5N))
        rc, lines = self.rerun(S5P, lambda d: d["rows"][0]["path_content"].pop("alternative.path"))
        self.assertTrue(only_fail(lines, "C-BIND", S5P))

    def test_saved_or_remade_path_differs(self):
        for k in ("saved_path", "remade_path"):
            rc, lines = self.rerun(PVL, lambda d: d["rows"][0]["path_content"]["ratio_file"].update(
                {k: "/elsewhere/nuwro.json"}))
            self.assertTrue(only_fail(lines, "C-BIND", PVL), k)


# ---- finding 6 (BLOCKER): types are exact (a bool, a string or a float is not an int 0/1)
class Types(unittest.TestCase):
    def test_each_run_field(self):
        for k, v in (("schema", "ensemble-run/0"), ("verdict", "FAIL"), ("mode", "reference-free"),
                     ("definition", "139"), ("writer", "s5p_nullexp"), ("class", "seeds"), ("refused", "x"),
                     ("node", ""), ("producer_repo", f"{PW}/deploy/producer-{'0' * 40}"),
                     ("module_origins_after", {"pass": False})):
            rc, lines = run(with_member(S5N, rec=record(S5N, **{k: v})))
            self.assertTrue(only_fail(lines, "R-RUN", S5N), k)
            self.assertIn(f"'{k}'", next(ln for ln in lines if ln.startswith(f"FAIL R-RUN {S5N}")))
        rec = record(S5N)
        del rec["refused"]                               # absent is not null
        rc, lines = run(with_member(S5N, rec=rec))
        self.assertTrue(only_fail(lines, "R-RUN", S5N))
        rec = record(S5N)
        rec["complete"]["unexpected_products"] = ["x.npz"]
        rc, lines = run(with_member(S5N, rec=rec))
        self.assertTrue(only_fail(lines, "R-RUN", S5N))

    def test_record_ints(self):
        for k, v in (("writer_rc", "0"), ("writer_rc", False), ("writer_rc", 0.0), ("slurm_job", int(JOB_OF[S5N]))):
            rc, lines = run(with_member(S5N, rec=record(S5N, **{k: v})))
            self.assertTrue(only_fail(lines, "R-RUN", S5N), (k, v))
        for k, v in (("n_expected", True), ("n_pass", 1.0), ("pass", 1)):
            rec = record(S5N)
            rec["complete"][k] = v
            rc, lines = run(with_member(S5N, rec=rec))
            self.assertTrue(only_fail(lines, "R-RUN", S5N), (k, v))

    def test_a_null_added_to_a_one_row_list(self):
        rec = record(S5N)
        rec["complete"]["rows"].append(None)
        rc, lines = run(with_member(S5N, rec=rec))
        self.assertTrue(only_fail(lines, "R-RUN", S5N))
        rec = record(S5N)
        rec["side_files"].append(None)
        rc, lines = run(with_member(S5N, rec=rec))
        self.assertTrue(only_fail(lines, "R-PRODUCT", S5N))
        rc, lines = run(edit_json(GOOD, f"rerun-gpu-{S5N}.json", lambda d: d["rows"].append(None)))
        self.assertTrue(only_fail(lines, "C-BIND", S5N))

    def test_rerun_types(self):
        for fn in (lambda d: d.update(n_checked=True), lambda d: d.update({"pass": 1}),
                   lambda d: d["rows"][0].update({"pass": "true"}),
                   lambda d: d["rows"][0]["arrays"].update(xsec_flat=1),
                   lambda d: d["rows"][0].update(arrays={"unrecognized": True})):
            rc, lines = run(edit_json(GOOD, f"rerun-gpu-{S5N}.json", fn))
            self.assertTrue(only_fail(lines, "C-BIND", S5N))

    def test_log_types(self):
        rel = f"logs/member-gpu-{S5N}.log"
        body = file_body(GOOD, rel)
        for a, b in ((b'"rc": 0,', b'"rc": false,'), (b'"writer_rc": 0', b'"writer_rc": "0"'),
                     (b'"run_rc": 0', b'"run_rc": false'), (b'"n_checked": 1', b'"n_checked": true')):
            self.assertEqual(body.count(a), 1, a)
            rc, lines = run(set_file(GOOD, rel, body.replace(a, b)))
            self.assertTrue(only_fail(lines, "R-LOG", S5N), a)

    def test_a_record_not_strict_json(self):
        for rb in (b'{"a": 1, "a": 2}\n', b'{"writer_rc": NaN}\n', b"[]\n", b"\xff\n"):
            rc, lines = run(with_member(S5N, rec_bytes=rb))
            bad = {ln.split(" ")[1] for ln in lines if re.match(rf"FAIL \S+ {re.escape(S5N)}( |$)", ln)}
            self.assertEqual(bad, set(RR_CRITS), rb)          # every run-record criterion, R-INPUT included


# ---- finding 7 (BLOCKER): every sacct step of the pack, and the pack's members are its sbatch line's
class Sacct(unittest.TestCase):
    def job_members(self, name):
        jid = JOB_OF[name]
        return jid, [n for n, j in JOB_OF.items() if j == jid]

    def test_a_missing_member_step_fails_both(self):
        jid, ms = self.job_members(S5N)
        self.assertEqual(len(ms), 2)
        raw = re.sub(rb"^" + jid.encode() + rb"\.1\|[^\n]*\n", b"", GOOD, count=1, flags=re.M)
        self.assertNotEqual(raw, GOOD)
        rc, lines = run(raw)
        for n in ms:
            self.assertTrue(only_fail(lines, "R-JOB", n), n)

    def test_an_extra_step_fails(self):
        jid, ms = self.job_members(S5N)
        m = re.search(rb"^" + jid.encode() + rb"\.1(\|[^\n]*\n)", GOOD, re.M)
        raw = GOOD[:m.end()] + jid.encode() + b".2" + m.group(1) + GOOD[m.end():]
        rc, lines = run(raw)
        self.assertTrue(fails(lines, "R-JOB", S5N))

    def test_a_row_of_an_unbound_job(self):
        jid, _ = self.job_members(S5N)
        m = re.search(rb"^" + jid.encode() + rb"\.batch(\|[^\n]*\n)", GOOD, re.M)
        rc, lines = run(GOOD[:m.end()] + b"99999999.batch" + m.group(1).replace(b"COMPLETED|0:0", b"FAILED|1:0")
                        + GOOD[m.end():])
        self.assertTrue(lines[4].startswith("FAIL R-FETCH run"), lines[4])

    def test_a_step_failed(self):
        jid, _ = self.job_members(S5N)
        raw = re.sub(rb"^(" + jid.encode() + rb"\.batch\|[^|]*\|)COMPLETED\|0:0\|", rb"\1FAILED|1:0|", GOOD,
                     count=1, flags=re.M)
        self.assertNotEqual(raw, GOOD)
        rc, lines = run(raw)
        self.assertTrue(only_fail(lines, "R-JOB", S5N))

    def test_base_row_other_name(self):
        jid, _ = self.job_members(S5N)
        raw = re.sub(rb"^(" + jid.encode() + rb"\|)eav139_f0p_gpu_[0-9]{3}\|", rb"\1eav139_f0p_gpu_999|", GOOD,
                     count=1, flags=re.M)
        self.assertNotEqual(raw, GOOD)
        rc, lines = run(raw)
        self.assertTrue(only_fail(lines, "R-JOB", S5N))

    def test_members_swapped_between_jobs(self):
        rx = re.compile(rb"^(job [0-9]+ eav139_f0p_gpu_00[01] bound to this PW \(members )(\S+)( [^)]*\))$", re.M)
        ms = rx.findall(GOOD)
        self.assertEqual(len(ms), 2)
        it = iter([ms[1][1], ms[0][1]])
        rc, lines = run(rx.sub(lambda m: m.group(1) + next(it) + m.group(3), GOOD))
        self.assertTrue(fails(lines, "R-ROSTER", "run"))
        name = ms[0][1].split(b":")[1].decode()
        self.assertTrue(fails(lines, "R-MANIFEST", name))

    def test_jobs_tsv_other_pkey(self):
        body = file_body(GOOD, "job/jobs.tsv")
        first = body.split(b"\n", 1)[0].split(b"\t")
        bad = b"\t".join(first[:3] + [b"f0r9"]) + b"\n"
        rc, lines = run(set_file(GOOD, "job/jobs.tsv", bad + body.split(b"\n", 1)[1]))
        self.assertTrue(fails(lines, "R-ROSTER", "run"))

    def test_sbatch_line_other_m(self):
        body = file_body(GOOD, "logs/sbatch-lines.txt")
        line = body.split(b"\n", 1)[0]
        self.assertEqual(line.count(M.encode()), 1)
        rc, lines = run(set_file(GOOD, "logs/sbatch-lines.txt", body.replace(line, line.replace(M.encode(),
                                                                                                 b"e" * 40))))
        self.assertTrue(fails(lines, "R-ROSTER", "run"))


# ---- finding 8 (BLOCKER): R-STATUS's time and R-LOG's whole form
class StatusLog(unittest.TestCase):
    def test_status(self):
        rel = f"status/member-gpu-{S5N}.rc"
        body = file_body(GOOD, rel)
        for nb in (body.replace(b"rc=0", b"rc=1"), re.sub(rb"end=\S+Z", b"end=2026-02-30T10:00:00Z", body),
                   re.sub(rb"end=\S+Z", b"end=2026-12-18T25:00:00Z", body), body + b"extra\n", body.rstrip(b"\n")):
            self.assertNotEqual(nb, body)
            rc, lines = run(set_file(GOOD, rel, nb))
            self.assertTrue(only_fail(lines, "R-STATUS", S5N), nb)

    def test_log_form(self):
        rel = f"logs/member-gpu-{S5N}.log"
        body = file_body(GOOD, rel)
        rer = b'{"rerun": "PASS", "n_checked": 1}'
        self.assertEqual(body.count(rer), 1)
        for nb in (body + rer + b"\n", body.replace(rer, b'{"rerun": "FAIL", "n_checked": 1}'),
                   body.replace(b'"rc": 0,', b'"rc": 0, "extra": 1,', 1),
                   body.replace(b'"complete": "1/1"', b'"complete": "0/1"'),
                   body + b'{"x": 1, "x": 2}\n', body + b'{"other": 1}\n'):
            self.assertNotEqual(nb, body)
            rc, lines = run(set_file(GOOD, rel, nb))
            self.assertTrue(only_fail(lines, "R-LOG", S5N), nb[-60:])

    def test_log_summary_other_out_dir(self):
        rel = f"logs/member-gpu-{S5N}.log"
        a = f'"out": "{PW}/out-gpu-{S5N}"'.encode()
        body = file_body(GOOD, rel)
        rc, lines = run(set_file(GOOD, rel, sub1(body, a, a.replace(b"/out-gpu-", b"/out-cpu-"))))
        self.assertTrue(only_fail(lines, "R-LOG", S5N))


# ---- finding 9 (BLOCKER): the fetch parser is structure-strict
class FetchParser(unittest.TestCase):
    def fetch_fails(self, raw):
        rc, lines = run(raw)
        self.assertTrue(lines[4].startswith("FAIL R-FETCH run"), lines[4])
        self.assertEqual(rc, 1)
        return lines

    def test_good_is_the_control(self):
        rc, lines = run(GOOD)
        self.assertTrue(lines[4].startswith("PASS R-FETCH run"), lines[4])

    def test_an_unparsed_line(self):
        self.fetch_fails(GOOD.replace(MAN_HDR_LINE, b"something else\n" + MAN_HDR_LINE))

    def test_the_sacct_line_after_a_file(self):
        m = re.search(rb"^== sacct [^\n]*\n", GOOD, re.M)
        raw = GOOD[:m.start()] + GOOD[m.end():]
        i = raw.index(MAN_HDR_LINE)
        self.fetch_fails(raw[:i] + m.group(0) + raw[i:])

    def test_a_bound_line_after_the_sacct_line(self):
        m = re.search(rb"^job [0-9]+ eav139_f0p_gpu_000 [^\n]*\n", GOOD, re.M)
        raw = GOOD[:m.start()] + GOOD[m.end():]
        k = raw.index(b"\n", raw.index(b"\n== sacct ") + 1) + 1
        self.fetch_fails(raw[:k] + m.group(0) + raw[k:])

    def test_a_run_record_before_a_login_file(self):
        rel = next(iter(GOOD_FILES[S5N]))
        b = GOOD_FILES[S5N][rel]
        sec = f"== FILE {rel} sha256={H(b)} bytes={len(b)}\n".encode() + b + b"\n"
        raw = GOOD.replace(sec, b"")
        i = raw.index(b"== FILE census.json ")
        self.fetch_fails(raw[:i] + sec + raw[i:])

    def test_text_after_the_end(self):
        self.fetch_fails(GOOD + b"more\n")
        self.fetch_fails(GOOD + END_LINE)                # a second end line: only the after-the-end rule sees it

    def test_end_rc_nonzero_and_rc_file(self):
        self.fetch_fails(GOOD[:-len(END_LINE)] + END_LINE.replace(b"rc=0", b"rc=3"))
        rc, lines = run(GOOD, rc_txt=b"3\n")
        self.assertTrue(lines[4].startswith("FAIL R-FETCH run"))

    def test_a_short_file_section(self):
        rel = "logs/tee.rc"
        m = re.search(rb"^== FILE logs/tee\.rc sha256=[0-9a-f]{64} bytes=([0-9]+)\n", GOOD, re.M)
        n = int(m.group(1))
        raw = GOOD[:m.start()] + f"== FILE {rel} sha256={'0' * 64} bytes={n + 1}\n".encode() + GOOD[m.end():]
        self.fetch_fails(raw)

    def test_the_sacct_id_list(self):
        m = re.search(rb"^== sacct ([0-9]+) ([^\n]*)\n", GOOD, re.M)
        self.fetch_fails(GOOD[:m.start()] + b"== sacct " + m.group(2) + b"\n" + GOOD[m.end():])
        self.fetch_fails(GOOD[:m.start()] + b"== sacct " + m.group(2) + b" " + m.group(1) + b"\n" + GOOD[m.end():])

    def test_no_sacct_header(self):
        self.fetch_fails(sub1(GOOD, b"\n" + pv.SACCT_HEAD + b"\n", b"\n"))

    def test_a_manifest_row_twice(self):
        row = MAN[f"rerun-gpu-{S5N}.json"] + b"\n"
        self.fetch_fails(GOOD.replace(END_LINE, row + END_LINE))

    def test_a_non_utf8_manifest_name(self):
        self.fetch_fails(GOOD.replace(END_LINE, b"0" * 64 + b"\t5\tlogs/\xff.txt\n" + END_LINE))

    def test_a_fetch_error_or_skipped_line(self):
        self.fetch_fails(GOOD.replace(MAN_HDR_LINE, b"FETCH-ERROR planted\n" + MAN_HDR_LINE))
        self.fetch_fails(GOOD.replace(MAN_HDR_LINE, b"== SKIPPED logs/x (planted)\n" + MAN_HDR_LINE))

    def test_jobids_not_the_submit(self):
        m = re.search(rb"^== FILE jobids\.txt sha256=[0-9a-f]{64} lines=([0-9]+)\n", GOOD, re.M)
        k = int(m.group(1))
        body_end = m.end()
        for _ in range(k):
            body_end = GOOD.index(b"\n", body_end) + 1
        body = GOOD[m.end():body_end]
        first = body.split(b"\n", 1)[0]
        jid, name = first.split(b" ")
        nb = body.replace(first, b"%d %s" % (int(jid) - 1, name), 1)
        hdr = f"== FILE jobids.txt sha256={H(nb)} lines={k}\n".encode()
        self.fetch_fails(GOOD[:m.start()] + hdr + nb + GOOD[body_end:])

    def test_a_bound_line_missing(self):
        m = re.search(rb"^job [0-9]+ eav139_f0p_gpu_000 bound to this PW \([^)]*\)\n", GOOD, re.M)
        rc, lines = run(GOOD[:m.start()] + GOOD[m.end():])
        self.assertTrue(lines[5].startswith("FAIL R-ROSTER run"))

    def test_a_member_bound_twice(self):
        m = re.search(rb"^(job [0-9]+ eav139_f0p_gpu_000 bound to this PW \(members )([^)]*)\)\n", GOOD, re.M)
        other = re.search(rb"^job [0-9]+ eav139_f0p_gpu_001 bound to this PW \(members (\S+)", GOOD, re.M).group(1)
        rc, lines = run(GOOD[:m.start()] + m.group(1) + m.group(2) + b" " + other + b")\n" + GOOD[m.end():])
        self.assertTrue(lines[5].startswith("FAIL R-ROSTER run"))
        self.assertIn("0 members of another pool, 1 bound to more than one job", lines[5])

    def test_a_bound_job_that_is_not_a_submitted_pair(self):
        # R-JOB names the cause; the verdict alone would also fail on the base row's name (verdict-equivalent)
        jid = JOB_OF[S5N].encode()
        rc, lines = run(re.sub(rb"^job " + jid + rb" ", b"job 99999999 ", GOOD, count=1, flags=re.M))
        self.assertTrue(any(ln.startswith(f"FAIL R-JOB {S5N} : job 99999999 is not a submitted pair") for ln in lines))

    def test_a_non_roster_member(self):
        m = re.search(rb"^(job [0-9]+ eav139_f0p_gpu_000 bound to this PW \(members gpu:)(\S+)( [^)]*\))\n",
                      GOOD, re.M)
        rc, lines = run(GOOD[:m.start()] + m.group(1) + b"not_a_member" + m.group(3) + b"\n" + GOOD[m.end():])
        self.assertTrue(lines[5].startswith("FAIL R-ROSTER run"))
        self.assertIn("1 not in the roster", lines[5])


# ---- finding 10 (BLOCKER): the submit parser matches every binding line in full and reconciles them
class SubmitParser(unittest.TestCase):
    def refused(self, sraw):
        with self.assertRaises(pv.Refused):
            run(GOOD, sraw=sraw)

    def test_submitted_not_last(self):
        self.refused(SRAW + b"later diagnostics\n")

    def test_submitted_malformed(self):
        self.refused(sub1(SRAW, b"SUBMITTED mode=submit pool=gpu jobs=111", b"SUBMITTED mode=submit pool=gpu jobs=x"))

    def test_a_malformed_binding_line(self):
        i = SRAW.rindex(b"\nSUBMITTED ") + 1
        self.refused(SRAW[:i] + b"EAV139-LOG 63442439 x eav139_f0p_gpu_000\n" + SRAW[i:])
        self.refused(SRAW[:i] + b"table /x\n" + SRAW[i:])

    def test_first_not_the_pairs(self):
        self.refused(sub1(SRAW, b" first=63442439 ", b" first=63442441 "))

    def test_census_not_the_preflights(self):
        m = re.search(rb" census=([0-9a-f]{64})\n$", SRAW)
        self.refused(SRAW[:m.start(1)] + b"0" * 64 + b"\n")

    def test_a_malformed_producer_line(self):
        self.refused(sub1(SRAW, b"producer f0r3 ", b"producer f0r3  "))

    def test_a_malformed_host_line(self):
        self.refused(re.sub(rb"^(host=\S+ start=\S+ M=[0-9a-f]{40}) mode=submit pid=", rb"\1 mode=dry pid=", SRAW,
                            count=1, flags=re.M))

    def test_two_wrapper_lines(self):
        m = re.search(rb"^wrapper [^\n]*\n", SRAW, re.M)
        self.refused(SRAW[:m.end()] + m.group(0) + SRAW[m.end():])

    def test_a_dirty_producer_fails_r_deploy(self):
        sraw = sub1(SRAW, b"porcelain=[] head=06436fb3", b"porcelain=['M'] head=06436fb3")
        rc, lines = run(GOOD, sraw=sraw)
        self.assertIn("FAIL R-DEPLOY run", "\n".join(lines))
        self.assertEqual(rc, 1)

    def test_a_dirty_wrapper_fails_r_deploy(self):
        rc, lines = run(GOOD, sraw=sub1(SRAW, b"wrapper porcelain=[] head=", b"wrapper porcelain=['M'] head="))
        self.assertTrue(fails(lines, "R-DEPLOY", "run"))
        self.assertEqual(rc, 1)

    def test_a_producer_at_another_head_fails_r_deploy(self):
        a = b"producer f0r3 06436fb328b5987f79b68470bf018e9297d6ed9b porcelain=[] head=06436fb328b5987f79b68470bf018e9297d6ed9b"
        rc, lines = run(GOOD, sraw=sub1(SRAW, a, a[:-40] + b"d" * 40))
        self.assertTrue(fails(lines, "R-DEPLOY", "run"))


# ---- findings 11-14: the run-record FILE grammar, a linked ensemble-union, the counters and the totals
class RunRecordLine(unittest.TestCase):
    def test_a_file_path_outside_the_grammar(self):
        # each extra FILE sits in the phase fetch_f0.sh would print it in, with a consistent MANIFEST row, so only the
        # path rule (a login file, or a run record of a bound roster member) can refuse it
        body = b"x\n"
        sec = lambda rel: f"== FILE {rel} sha256={H(body)} bytes={len(body)}\n".encode() + body + b"\n"
        row = lambda rel: f"{H(body)}\t{len(body)}\t{rel}\n".encode()
        i = GOOD.index(b"== FILE census.json ")
        for rel in ("logs/other.log", "status/member-gpu-not_a_member.rc"):      # the login/member FILE phase
            raw = GOOD[:i] + sec(rel) + GOOD[i:]
            raw = raw.replace(END_LINE, row(rel) + END_LINE)
            rc, lines = run(raw)
            self.assertTrue(lines[4].startswith("FAIL R-FETCH run"), rel)
            self.assertIn(f"FILE {rel} is not a path fetch_f0.sh prints", lines[4])
        files = {k: v for f in GOOD_FILES.values() for k, v in f.items()}
        rel = "out-gpu-not_a_member/RUN-s5n_pseudo-1-2.done"                       # the run-record phase, counted
        rc, lines = run(assemble({**files, rel: body}))
        self.assertTrue(lines[4].startswith("FAIL R-FETCH run"), lines[4])
        self.assertIn(f"FILE {rel} is not a path fetch_f0.sh prints", lines[4])

    def test_a_linked_ensemble_union_is_a_failure(self):
        # fetch_f0.sh rev 2 skips the dir unnamed-inside; the member's record is then absent
        st = stem_of(S5N)
        drop = f"out-gpu-{S5N}/ensemble-union/{st}.json"
        files = {k: v for f in GOOD_FILES.values() for k, v in f.items() if k != drop}
        skip = f"== SKIPPED out-gpu-{S5N}/ensemble-union (not a plain directory; nothing under it listed)\n".encode()
        rc, lines = run(assemble(files, before_line=skip))
        self.assertTrue(lines[4].startswith("FAIL R-FETCH run"))
        self.assertTrue(fails(lines, "R-RUNREC", "run"))
        self.assertTrue(fails(lines, "R-RUN", S5N))

    def test_counters_must_be_what_was_printed(self):
        files = {k: v for f in GOOD_FILES.values() for k, v in f.items()}
        n, b = len(files), sum(len(v) for v in files.values())
        for ln in (rr_line(n + 1, b), rr_line(n, b - 1), rr_line(n - 1, b)):
            rc, lines = run(assemble(files, line=ln))
            self.assertTrue(fails(lines, "R-RUNREC", "run"), ln)
            self.assertTrue(lines[4].startswith("PASS R-FETCH run"))

    def test_run_record_sections_without_a_summary(self):
        rc, lines = run(assemble(line=b""))
        self.assertIn("FAIL R-RUNREC run : no RUN RECORDS v2 line, and 666 run-record FILE sections", lines)
        self.assertEqual(rc, 1)

    def test_two_lines_or_the_legacy_line(self):
        files = {k: v for f in GOOD_FILES.values() for k, v in f.items()}
        ln = rr_line(len(files), sum(len(v) for v in files.values()))
        rc, lines = run(assemble(files, line=ln + ln))
        self.assertTrue(lines[4].startswith("FAIL R-FETCH run"))
        legacy = b"== RUN RECORDS files=0 bytes=0 (bound members' RUN-*.done, RUN-*.SHA256SUMS, " \
                 b"ensemble-union/RUN-*.json; plain, under 64 KiB)\n"
        rc, lines = run(assemble(files, line=legacy))
        self.assertTrue(lines[4].startswith("FAIL R-FETCH run"))
        self.assertTrue(fails(lines, "R-RUNREC", "run"))

    def test_the_line_after_the_manifest_header(self):
        files = {k: v for f in GOOD_FILES.values() for k, v in f.items()}
        ln = rr_line(len(files), sum(len(v) for v in files.values()))
        raw = assemble(files).replace(ln, b"").replace(MAN_HDR_LINE, MAN_HDR_LINE + ln)
        rc, lines = run(raw)
        self.assertTrue(lines[4].startswith("FAIL R-FETCH run"))

    def test_one_member_without_records_fails_the_totals(self):
        files = {k: v for n, f in GOOD_FILES.items() if n != S5N for k, v in f.items()}
        rc, lines = run(assemble(files))
        self.assertTrue(fails(lines, "R-RUNREC", "run"))
        self.assertTrue(all(fails(lines, c, S5N) for c in RR_CRITS))
        self.assertEqual(rc, 1)

    def test_a_record_of_64_kib_or_more(self):
        rb = dumps(record(S5N))
        rb = rb[:-2] + b" " * (65536 - len(rb)) + rb[-2:]
        self.assertEqual(len(rb), 65536)
        rc, lines = run(with_member(S5N, rec_bytes=rb))
        self.assertTrue(fails(lines, "R-RUNREC", "run"))
        rb = rb[:-3] + rb[-2:]                           # 65535 bytes: the largest size fetch_f0.sh prints
        self.assertEqual(len(rb), 65535)
        rc, lines = run(with_member(S5N, rec_bytes=rb))
        self.assertEqual(rc, 0, [ln for ln in lines if ln.startswith("FAIL")])


# ---- C-BIND on the rerun-check (unchanged criterion; now on GOOD so a failure is the only one)
class CBind(unittest.TestCase):
    def rerun(self, name, fn):
        return run(edit_json(GOOD, f"rerun-gpu-{name}.json", fn))

    def test_saved_or_remade_not_bound(self):
        for k in ("saved_sha256", "remade_sha256"):
            rc, lines = self.rerun(S5N, lambda d: d["rows"][0].update({k: "0" * 64}))
            self.assertTrue(only_fail(lines, "C-BIND", S5N), k)
            self.assertTrue(fails(lines, "C-BIND-CLASS", "run"))

    def test_each_flag(self):
        for edit in (lambda d: d.update({"pass": False}), lambda d: d.update(n_checked=2),
                     lambda d: d.update(schema="ensemble-rerun/0"), lambda d: d["member_set"].update(missing=["x"]),
                     lambda d: d["rows"][0].update({"pass": False}), lambda d: d["rows"][0].update(members_equal=False),
                     lambda d: d["rows"][0]["arrays"].update(xsec_flat=False), lambda d: d["rows"][0].update(arrays={}),
                     lambda d: d["rows"][0].update(meta_equal_minus_per_run=False),
                     lambda d: d["rows"][0].update(per_run_presence_differs=["slurm_job"]),
                     lambda d: d["rows"][0].update(a3={"x": 1}), lambda d: d["rows"][0].update(product="other.npz"),
                     lambda d: d["rows"].append(dict(d["rows"][0])), lambda d: d.update(extra=1)):
            rc, lines = self.rerun(S5N, edit)
            self.assertTrue(only_fail(lines, "C-BIND", S5N))

    def test_references_table_disagrees(self):
        d = Path(tempfile.mkdtemp(prefix="f0pv-repo-"))
        try:
            for rel in (pv.MEMBERS, pv.REFS):
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO / rel, d / rel)
            with_objects(d)
            x = BYNAME[S5N]
            t = (d / pv.REFS).read_text()
            self.assertEqual(t.count(x["reference"]["sha256"]), 1)
            (d / pv.REFS).write_text(t.replace(x["reference"]["sha256"], "0" * 64))
            rc, lines = run(RAW, repo=d)
            self.assertTrue(fails(lines, "C-BIND", S5N))
        finally:
            shutil.rmtree(d)

    def test_manifest_tsv_other_reference(self):
        x = BYNAME[S5N]
        rc, lines = run(set_file(GOOD, f"manifest-gpu-{S5N}.tsv", f"{x['product']}\t{'0' * 64}\n".encode()))
        self.assertTrue(only_fail(lines, "R-RERUNFILE", S5N))

    def test_rerun_off_its_manifest_row(self):
        rel = f"rerun-gpu-{S5N}.json"
        rc, lines = run(set_man(GOOD, rel, "0" * 64, len(file_body(GOOD, rel))))
        self.assertTrue(lines[4].startswith("FAIL R-FETCH run"))
        self.assertTrue(fails(lines, "R-RERUNFILE", S5N))


class Manifest(unittest.TestCase):
    def test_extra_file_in_the_out_dir(self):
        rc, lines = run(GOOD.replace(END_LINE, f"{'0' * 64}\t5\tout-gpu-{S5N}/extra.txt\n".encode() + END_LINE))
        self.assertTrue(only_fail(lines, "R-MANIFEST", S5N))

    def test_product_missing(self):
        rel = f"out-gpu-{S5N}/{BYNAME[S5N]['product']}"
        raw = sub1(GOOD, MAN[rel] + b"\n", b"")
        rc, lines = run(raw)
        bad = {ln.split(" ")[1] for ln in lines if re.match(rf"FAIL \S+ {re.escape(S5N)}( |$)", ln)}
        self.assertTrue({"R-MANIFEST", "C-BIND", "R-PRODUCT", "R-DONE"} <= bad, bad)

    def test_a_second_run_stem(self):
        rc, lines = run(GOOD.replace(END_LINE, f"{'0' * 64}\t5\tout-gpu-{S5N}/RUN-s5n_pseudo-1-2.done\n".encode()
                                     + END_LINE))
        self.assertTrue(fails(lines, "R-MANIFEST", S5N))


# ---- finding 16 (MAJOR): the consumer binds the result by receipt shas and the member digests
class GateResult(unittest.TestCase):
    RX = re.compile(r"GATE-RESULT code=([0-9a-f]{64}) fetch=([0-9a-f]{64}) submit=([0-9a-f]{64}) bind=([0-9a-f]{64}) "
                    r"verdict=(PASS|FAIL)")
    BIND = re.compile(r"BIND ([A-Za-z0-9_.-]+)" + "".join(f" {k}=([0-9a-f]{{64}}|-)" for k in
                                                          ("product", "side", "record", "done", "sums", "rerun", "tsv")))

    def test_form_and_bind_digest(self):
        rc, lines = run(GOOD)
        m = self.RX.fullmatch(lines[-1])
        self.assertTrue(m, lines[-1])
        self.assertEqual((m.group(1), m.group(2), m.group(3), m.group(5)),
                         (H(Path(pv.__file__).read_bytes()), H(GOOD), SUBMIT_SHA, "PASS"))
        binds = [ln for ln in lines if ln.startswith("BIND ")]
        self.assertEqual(len(binds), 222)
        self.assertEqual(m.group(4), H("".join(b + "\n" for b in binds).encode()))

    def test_bind_grammar(self):
        # the consumer (fs4's class verifier wrapper) fullmatches these: fields in order, 64 hex or "-", sorted members
        for raw in (GOOD, RAW):
            rc, lines = run(raw)
            binds = [ln for ln in lines if ln.startswith("BIND ")]
            ms = [self.BIND.fullmatch(b) for b in binds]
            self.assertTrue(all(ms), [b for b, x in zip(binds, ms) if not x][:1])
            self.assertEqual([x.group(1) for x in ms], sorted(BYNAME))
        # the legacy fetch: its MANIFEST hashes the record, done and sums files although their bodies were not printed,
        # so every field is hex there too; that receipt is refused by verdict=FAIL, not by a "-"
        rc, lines = run(RAW)
        self.assertFalse(any("=-" in b for b in lines if b.startswith("BIND ")))
        self.assertTrue(lines[-1].endswith(" verdict=FAIL"))
        rel = f"out-gpu-{S5N}/ensemble-union/{stem_of(S5N)}.json"     # a record absent from the MANIFEST: "-"
        rc, lines = run(RAW.replace(MAN[rel] + b"\n", b""))
        self.assertIn(" record=- ", next(b for b in lines if b.startswith(f"BIND {S5N} ")))

    def test_a_member_digest_moves_the_bind(self):
        rc, lines = run(GOOD)
        rc2, lines2 = run(with_member(S5N, rec=record(S5N, node="nid008124")))
        self.assertEqual(rc2, 0)
        self.assertNotEqual(self.RX.fullmatch(lines[-1]).group(4), self.RX.fullmatch(lines2[-1]).group(4))

    def test_fail_verdict(self):
        rc, lines = run(RAW)
        self.assertEqual(self.RX.fullmatch(lines[-1]).group(5), "FAIL")


class Refusals(unittest.TestCase):
    def test_wrong_pins(self):
        d = Path(tempfile.mkdtemp(prefix="f0pv-"))
        try:
            (d / "s.out").write_bytes(RAW)
            (d / "s-rc.txt").write_bytes(b"0\n")
            with self.assertRaises(pv.Refused):
                pv.check(d, "0" * 64, SUBMIT, SUBMIT_SHA, REPO)
            with self.assertRaises(pv.Refused):
                pv.check(d, FETCH_SHA, SUBMIT, "0" * 64, REPO)
        finally:
            shutil.rmtree(d)

    def test_members_table_not_the_submits(self):
        d = Path(tempfile.mkdtemp(prefix="f0pv-repo-"))
        try:
            for rel in (pv.MEMBERS, pv.REFS):
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO / rel, d / rel)
            with_objects(d)                              # so no later refusal (commit objects) can stand in for it
            (d / pv.MEMBERS).write_bytes((d / pv.MEMBERS).read_bytes() + b"\n")
            with self.assertRaisesRegex(pv.Refused, "is not the table the submit used"):
                run(RAW, repo=d)
        finally:
            shutil.rmtree(d)

    def test_member_name_is_its_product_stem(self):
        # invariant the consumer maps BIND <m> by: product == <m>.npz, for every member of the real table
        self.assertTrue(all(x["product"] == x["name"] + ".npz" for x in MEMBERS["members"]))
        d = Path(tempfile.mkdtemp(prefix="f0pv-repo-"))
        try:
            for rel in (pv.MEMBERS, pv.REFS):
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO / rel, d / rel)
            with_objects(d)
            t = json.loads((d / pv.MEMBERS).read_text())
            t["members"][0]["product"] = "other.npz"
            raw = (json.dumps(t, indent=1) + "\n").encode()
            (d / pv.MEMBERS).write_bytes(raw)
            with self.assertRaisesRegex(pv.Refused, "is not <name>.npz"):
                pv.load_repo(d, H(raw))
        finally:
            shutil.rmtree(d)

    def test_no_deploy_or_producer_commit_refuses(self):
        # a repo without M and the producer commits cannot check R-CODE: no verdict at all
        d = Path(tempfile.mkdtemp(prefix="f0pv-repo-"))
        try:
            for rel in (pv.MEMBERS, pv.REFS):
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO / rel, d / rel)
            subprocess.run(["git", "-C", str(d), "init", "-q"], check=True)
            with self.assertRaisesRegex(pv.Refused, "is not in .* object store"):
                run(GOOD, repo=d)
        finally:
            shutil.rmtree(d)

    def test_cli_rc(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(pv.main(["--fetch", str(FETCH), "--expect-fetch-sha256", "x", "--submit", str(SUBMIT),
                                      "--expect-submit-sha256", SUBMIT_SHA]), 2)
            self.assertEqual(pv.main(["--fetch", str(FETCH), "--expect-fetch-sha256", "0" * 64, "--submit",
                                      str(SUBMIT), "--expect-submit-sha256", SUBMIT_SHA]), 2)
            self.assertEqual(pv.main(["--fetch", str(FETCH), "--expect-fetch-sha256", FETCH_SHA, "--submit",
                                      str(SUBMIT), "--expect-submit-sha256", SUBMIT_SHA, "--repo", str(REPO)]), 1)


# ---- finding 15 (MAJOR): the gate's constants are the producer's and fetch_f0.sh's, read from their sources
class Pins(unittest.TestCase):
    CAP = (ENS / "ens_capture.py").read_text()

    def test_path_fields_are_the_wrappers(self):
        for w, fields in pv.PATH_FIELDS.items():
            src = (ENS / f"ens_{w}.py").read_text()
            m = re.search(r"^PATH_FIELDS = (\(.*\))", src, re.M)
            got = tuple(p for p, _ in eval(m.group(1), {})) if m else ()   # noqa: S307 (a tuple literal)
            self.assertEqual(got, fields, w)

    def test_writers_are_the_tables(self):
        self.assertEqual({m["writer"] for m in MEMBERS["members"]}, set(pv.PATH_FIELDS))

    def test_split_is_at_the_first_separator(self):
        body = self.CAP[self.CAP.index("def split_run_args"):]
        body = body[:body.index("\ndef ")]
        self.assertIn('k = rest.index("--")', body)
        self.assertIn("head, refs, opts = rest[:k], [], {}", body)

    def test_side_dir_suffix_and_done_schema(self):
        self.assertIn(f'SIDE_DIR = "{pv.SIDE_DIR}"', self.CAP)
        self.assertIn(f'SIDE_SUFFIX = "{pv.SIDE_SUFFIX}"', self.CAP)
        self.assertIn('SCHEMA_DONE = "ensemble-capture/1"', self.CAP)

    def test_done_keys_are_finish_runs(self):
        body = self.CAP[self.CAP.index("def finish_run"):]
        body = body[:body.index("\ndef ")]
        m = re.search(r"ec\.write_json_atomic\(marker, \{(.*?)\}\)", body, re.S)
        keys = set(re.findall(r'"([a-z0-9_]+)": ', m.group(1)))
        self.assertEqual(keys, pv.DONE_KEYS)
        self.assertIn('fh.write("".join(f"{d}  {n}\\n" for n, d in sorted(products.items())))', body)

    def test_guard_row_keys_are_code_guards(self):
        body = self.CAP[self.CAP.index("def code_guard"):]
        body = body[:body.index("\ndef ")]
        m = re.search(r'rows\.append\(\{(.*?)\}\)', body, re.S)
        self.assertEqual(set(re.findall(r'"([a-z_]+)": ', m.group(1))), pv.GUARD_ROW_KEYS)
        self.assertIn('return {"pass": ok, "rows": rows}', body)

    def test_record_keys_the_gate_reads_are_the_wrappers(self):
        for w in pv.PATH_FIELDS:
            src = (ENS / f"ens_{w}.py").read_text()
            for k in ("writer_argv", "definition", "producer_repo", "slurm_job", "code_sha256", "code_guard",
                      "input_check"):
                self.assertIn(f'"{k}": ', src, (w, k))
            for k in ("writer_rc=rc", "refused=refused", "side_files=c.written", "complete=cap.complete",
                      'record["module_origins_after"]', 'record["inputs_after"]'):
                self.assertIn(k, src, (w, k))

    def test_the_runrec_line_is_fetch_f0s(self):
        self.assertIsNotNone(pv.RUNREC.fullmatch(rr_line(3, 100).rstrip(b"\n")))

    def test_rr_file_grammar_is_fetch_f0s(self):
        self.assertIn("rx='^RUN-[A-Za-z0-9_.-]+[.]json$'", FETCH_SH)
        self.assertIn("rx='^RUN-[A-Za-z0-9_.-]+[.](done|SHA256SUMS)$'", FETCH_SH)
        self.assertEqual(pv.NAME, "[A-Za-z0-9_.-]+")

    def test_default_repo_is_the_checkout_root(self):
        f = Path(pv.__file__).resolve()
        self.assertEqual(f.relative_to(f.parents[8]).as_posix(), f"{pv.PKG}/gates/f0_preverdict.py")
        self.assertTrue((REPO / pv.MEMBERS).is_file())


if __name__ == "__main__":
    unittest.main()
