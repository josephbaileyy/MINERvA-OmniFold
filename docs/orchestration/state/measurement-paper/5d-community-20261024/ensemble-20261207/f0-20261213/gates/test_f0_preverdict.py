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
import unittest.mock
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


# f0-producers.json at M: resolve_producers.py's record of each group's WHOLE reference code record (the 64-hex
# entries of every reference's meta code_sha256, one record per group), which code_guard's row reproduces
GROUPS = json.loads(git("cat-file", "blob", f"{M}:{pv.PKG}/gates/tables/f0-producers.json"))["groups"]


def guard_files(pkey: str) -> dict:
    """code_guard's ``files``: the member's references' code record (every 64-hex entry of meta code_sha256), which
    f0-producers.json records per group; never chosen here."""
    return dict(GROUPS[pkey]["files"])


# ens_capture.py's UNION_B_FILES (ens_capture.py: _HERE/"ensemble_data.py", _HERE.parent/"evw5d"/"evw5d.py",
# _HERE.parent/"ess_e"/"ess_capture.py"); Pins.test_union_b_paths checks these against the file at M
UNION_B = {"ensemble_data.py": "nd-unfolding/ensemble/ensemble_data.py", "evw5d.py": "nd-unfolding/evw5d/evw5d.py",
           "ess_capture.py": "nd-unfolding/ess_e/ess_capture.py"}


def code_digests(x: dict) -> dict:
    """code_digests(extra): ens_capture.py, ensemble_common.py, UNION_B_FILES and the wrapper's own file, at M."""
    out = {"ens_capture.py": blob(M, "nd-unfolding/ensemble/ens_capture.py"),
           "ensemble_common.py": blob(M, "nd-unfolding/ensemble/ensemble_common.py"),
           x["wrapper"].rsplit("/", 1)[1]: blob(M, x["wrapper"])}
    out.update({k: blob(M, v) for k, v in UNION_B.items()})
    return out


def origins_after(pr: str, w: str) -> dict:
    """ens_capture.origins_after's passing record (module_origins + tracked_origins)."""
    o = {w: f"{pr}/nd-unfolding/{w}.py", "s5c_unfold": f"{pr}/nd-unfolding/s5c_unfold.py"}
    return {"pass": True, "n_modules": len(o), "not_from_producer": {}, "origins": o,
            "tracked": {"pass": True, "not_tracked_or_pinned": {}}}


def complete_row(prod: str) -> dict:
    """ens_capture.complete's passing row."""
    return {"product": prod, "has_product": True, "has_side": True, "stop": False, "recorded": True,
            "product_bytes_recorded": True, "side_bytes_recorded": True, "link_matches": True,
            "definition_matches": True, "no_raw_sha": True, "xtrue_matches": True, "mode_meta_matches": True,
            "inputs_recorded": True, "normalization_matches": True, "pass": True}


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
    files = guard_files(x["pkey"])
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
                        "rows": [complete_row(prod)]},
           "module_origins_after": origins_after(f"{PW}/deploy/producer-{pc}", w),
           "inputs_after": {"pass": True, "mode": "reproduction"},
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


def job_stdouts(head: bytes, files: dict) -> tuple[bytes, dict]:
    """The job's end-of-job hash lines (sbatch_f0_pack.sh: ``<sha256>  <PW>/<path>`` for each member's product, done
    marker, SHA256SUMS, rerun and manifest) rewritten for these run-record files: the head with each changed stdout
    FILE and its header, and {rel: MANIFEST row} for them."""
    new = {f"{PW}/{rel}".encode(): H(b).encode() for rel, b in files.items() if not rel.endswith(".json")}
    rows = {}
    for m in list(re.finditer(rb"^== FILE (logs/eav139_f0p_gpu_[0-9]{3}_[0-9]+\.out) sha256=[0-9a-f]{64} "
                              rb"bytes=([0-9]+)\n", head, re.M))[::-1]:
        body = head[m.end():m.end() + int(m.group(2))]
        nb = re.sub(rb"^([0-9a-f]{64})  (/\S+)$", lambda q: new.get(q.group(2), q.group(1)) + b"  " + q.group(2),
                    body, flags=re.M)
        if nb != body:
            rel = m.group(1).decode()
            head = head[:m.start()] + f"== FILE {rel} sha256={H(nb)} bytes={len(nb)}\n".encode() + nb + \
                head[m.end() + int(m.group(2)):]
            rows[rel] = f"{H(nb)}\t{len(nb)}\t{rel}".encode()
    return head, rows


def assemble(files=None, line=None, head=HEAD, man_over=None, before_line=b"", stdouts=True) -> bytes:
    """The fetch with these run-record FILE sections (after the other FILEs, as fetch_f0.sh prints them), the RUN
    RECORDS v2 line (counted from them unless ``line``) and their MANIFEST rows, each bound job's stdout hash lines
    following the done markers and SHA256SUMS given (unless not ``stdouts``); ``man_over`` {rel: (digest, size)}
    sets other rows."""
    files = files if files is not None else {k: v for f in GOOD_FILES.values() for k, v in f.items()}
    sec = b"".join(f"== FILE {rel} sha256={H(b)} bytes={len(b)}\n".encode() + b + b"\n" for rel, b in files.items())
    ln = line if line is not None else rr_line(len(files), sum(len(b) for b in files.values()))
    rows = dict(MAN)
    if stdouts:
        head, srows = job_stdouts(head, files)
        rows.update(srows)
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


def run(raw=GOOD, rc_txt=b"0\n", sraw=SRAW, repo=REPO, anchor=None):
    """The gate on this fetch. The anchor is the fetch itself unless given (R-ANCHOR's own tests give GOOD): a STOP
    test's one coherent edit then moves the anchor with it, so R-ANCHOR's MANIFEST half is not what refuses it; a
    fetch the parser rejects cannot be read as an anchor, so GOOD anchors it."""
    if anchor is None:
        anchor = raw if not pv.parse_fetch(raw)["problems"] else GOOD
    d = Path(tempfile.mkdtemp(prefix="f0pv-"))
    try:
        for k in ("f", "s", "a"):
            (d / k).mkdir()
        (d / "f/s.out").write_bytes(raw)
        (d / "f/s-rc.txt").write_bytes(rc_txt)
        (d / "s/s.out").write_bytes(sraw)
        (d / "a/s.out").write_bytes(anchor)
        return pv.check(d / "f", H(raw), d / "s", H(sraw), repo, d / "a", H(anchor))
    finally:
        shutil.rmtree(d)


def rl(lines, crit: str) -> str:
    """The run-level line of crit (``PASS|FAIL <crit> run ...``)."""
    hit = [ln for ln in lines if re.match(rf"(PASS|FAIL) {crit} run( |$)", ln)]
    assert len(hit) == 1, (crit, len(hit))
    return hit[0]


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


def set_file(raw: bytes, rel: str, body: bytes, stdout=True) -> bytes:
    """Replace FILE rel's body, its header and its MANIFEST row (the real format, consistent), and the bound job's
    stdout hash line for rel if it lists one (unless not ``stdout``)."""
    m = re.search(rb"^== FILE " + re.escape(rel.encode()) + rb" sha256=([0-9a-f]{64}) bytes=([0-9]+)\n", raw, re.M)
    assert m, rel
    raw = raw[:m.start()] + f"== FILE {rel} sha256={H(body)} bytes={len(body)}\n".encode() + body + \
        raw[m.end() + int(m.group(2)):]
    raw = set_man(raw, rel, H(body), len(body))
    return set_stdout_line(raw, rel, H(body)) if stdout else raw


def set_stdout_line(raw: bytes, rel: str, digest: str) -> bytes:
    """The bound job's end-of-job hash line for rel, at digest (its stdout FILE, header and MANIFEST row with it)."""
    line = re.compile(rb"^[0-9a-f]{64}  " + re.escape(f"{PW}/{rel}".encode()) + rb"$", re.M)
    for m in re.finditer(rb"^== FILE (logs/eav139_f0p_gpu_[0-9]{3}_[0-9]+\.out) sha256=[0-9a-f]{64} bytes=([0-9]+)\n",
                         raw, re.M):
        body = raw[m.end():m.end() + int(m.group(2))]
        if line.search(body):
            nb = line.sub(f"{digest}  {PW}/{rel}".encode(), body)
            return set_file(raw, m.group(1).decode(), nb, stdout=False)
    return raw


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
                                                     "R-ANCHOR": 222, "R-RERUNFILE": 222, "C-BIND": 222})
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
            self.assertIn(f"MEMBER {name} PASS (13/13 criteria)", self.lines)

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
        # the whole map, with one of its files at its f0r1 digest: real code, but not pvl's producer f0r3
        files = guard_files(BYNAME[PVL]["pkey"])
        k = next(b for b in sorted(files) if b in u1 and b in u3 and o1[u1[b]] != o3[u3[b]])
        rc, lines = self.guard(PVL, lambda g, r: r["files"].update({k: blob(pc1, u1[k])}))
        self.assertTrue(only_fail(lines, "R-CODE", PVL))

    def test_a_one_file_map_at_the_right_digest(self):
        # delta read finding 1: one tracked, unique file at its right producer-commit digest, n_files 1, is NOT the
        # reference's code record (the group's whole map in f0-producers.json at M)
        pc3 = MEMBERS["producer_commit"]["f0r3"]
        k = sorted(guard_files(BYNAME[PVL]["pkey"]))[0]
        rc, lines = self.guard(PVL, lambda g, r: r.update(files={k: blob(pc3, unique_basenames(pc3)[k])}, n_files=1))
        self.assertTrue(only_fail(lines, "R-CODE", PVL))
        self.assertIn("whole reference code record", next(ln for ln in lines if ln.startswith(f"FAIL R-CODE {PVL}")))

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
        self.assertTrue(rl(lines, "R-FETCH").startswith("FAIL R-FETCH run"), rl(lines, "R-FETCH"))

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
        self.assertTrue(rl(lines, "R-FETCH").startswith("FAIL R-FETCH run"), rl(lines, "R-FETCH"))
        self.assertEqual(rc, 1)
        return lines

    def test_good_is_the_control(self):
        rc, lines = run(GOOD)
        self.assertTrue(rl(lines, "R-FETCH").startswith("PASS R-FETCH run"), rl(lines, "R-FETCH"))

    def test_an_unparsed_line(self):
        self.fetch_fails(GOOD.replace(MAN_HDR_LINE, b"something else\n" + MAN_HDR_LINE))

    def test_the_sacct_line_after_a_file(self):
        m = re.search(rb"^== sacct [^\n]*\n", GOOD, re.M)
        raw = GOOD[:m.start()] + GOOD[m.end():]
        i = raw.index(MAN_HDR_LINE)
        self.fetch_fails(raw[:i] + m.group(0) + raw[i:])

    def test_a_bound_line_after_the_sacct_line(self):
        # the LAST bound line, moved to just after the sacct line: the bound ids keep their order (the sacct-id
        # comparison still holds), so only the phase rule refuses it (delta read finding 11)
        m = list(re.finditer(rb"^job [0-9]+ eav139_f0p_gpu_[0-9]{3} [^\n]*\n", GOOD, re.M))[-1]
        raw = GOOD[:m.start()] + GOOD[m.end():]
        k = raw.index(b"\n", raw.index(b"\n== sacct ") + 1) + 1
        rc, lines = run(raw[:k] + m.group(0) + raw[k:])
        self.assertTrue(rl(lines, "R-FETCH").startswith("FAIL R-FETCH run"))
        self.assertIn("a bound line out of fetch_f0.sh's order", rl(lines, "R-FETCH"))
        self.assertNotIn("the sacct line is not exactly the bound ids", rl(lines, "R-FETCH"))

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
        self.assertTrue(rl(lines, "R-FETCH").startswith("FAIL R-FETCH run"))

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
        self.assertTrue(rl(lines, "R-ROSTER").startswith("FAIL R-ROSTER run"))

    def test_a_member_bound_twice(self):
        m = re.search(rb"^(job [0-9]+ eav139_f0p_gpu_000 bound to this PW \(members )([^)]*)\)\n", GOOD, re.M)
        other = re.search(rb"^job [0-9]+ eav139_f0p_gpu_001 bound to this PW \(members (\S+)", GOOD, re.M).group(1)
        rc, lines = run(GOOD[:m.start()] + m.group(1) + m.group(2) + b" " + other + b")\n" + GOOD[m.end():])
        self.assertTrue(rl(lines, "R-ROSTER").startswith("FAIL R-ROSTER run"))
        self.assertIn("0 members of another pool, 1 bound to more than one job", rl(lines, "R-ROSTER"))

    def test_a_bound_job_that_is_not_a_submitted_pair(self):
        # R-JOB names the cause; the verdict alone would also fail on the base row's name (verdict-equivalent)
        jid = JOB_OF[S5N].encode()
        rc, lines = run(re.sub(rb"^job " + jid + rb" ", b"job 99999999 ", GOOD, count=1, flags=re.M))
        self.assertTrue(any(ln.startswith(f"FAIL R-JOB {S5N} : job 99999999 is not a submitted pair") for ln in lines))

    def test_a_non_roster_member(self):
        m = re.search(rb"^(job [0-9]+ eav139_f0p_gpu_000 bound to this PW \(members gpu:)(\S+)( [^)]*\))\n",
                      GOOD, re.M)
        rc, lines = run(GOOD[:m.start()] + m.group(1) + b"not_a_member" + m.group(3) + b"\n" + GOOD[m.end():])
        self.assertTrue(rl(lines, "R-ROSTER").startswith("FAIL R-ROSTER run"))
        self.assertIn("1 not in the roster", rl(lines, "R-ROSTER"))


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
    # delta read finding 11: each path case alone, in the phase fetch_f0.sh would print it, with a consistent
    # MANIFEST row, asserting the exact R-FETCH path diagnostic (V73 the path grammar, V74 the owner, V117 plain())
    X = b"x\n"

    def extra_file(self, rel, raw=None, at=b"== FILE census.json "):
        raw = GOOD if raw is None else raw
        i = raw.index(at)
        raw = raw[:i] + f"== FILE {rel} sha256={H(self.X)} bytes={len(self.X)}\n".encode() + self.X + b"\n" + raw[i:]
        return raw.replace(END_LINE, f"{H(self.X)}\t{len(self.X)}\t{rel}\n".encode() + END_LINE)

    def path_refused(self, raw, rel):
        rc, lines = run(raw)
        self.assertTrue(rl(lines, "R-FETCH").startswith("FAIL R-FETCH run"), rel)
        self.assertIn(f"FILE {rel} is not a path fetch_f0.sh prints", rl(lines, "R-FETCH"))
        return lines

    def test_a_login_path_outside_the_list(self):                 # V73: no grammar holds it
        self.path_refused(self.extra_file("logs/other.log"), "logs/other.log")

    def test_a_member_file_of_a_name_not_in_the_roster(self):     # V74: the member grammar holds, the owner does not
        self.path_refused(self.extra_file("status/member-gpu-not_a_member.rc"), "status/member-gpu-not_a_member.rc")

    def test_a_run_record_of_a_name_not_in_the_roster(self):      # V74 in the run-record phase, counted
        files = {k: v for f in GOOD_FILES.values() for k, v in f.items()}
        rel = "out-gpu-not_a_member/RUN-s5n_pseudo-1-2.done"
        self.path_refused(assemble({**files, rel: self.X}), rel)

    def test_a_member_file_of_a_bound_name_not_in_the_roster(self):
        # bound (the BOUND line names it) but not a roster member
        m = re.search(rb"^(job [0-9]+ eav139_f0p_gpu_000 bound to this PW \(members [^)]*)\)$", GOOD, re.M)
        raw = GOOD[:m.end(1)] + b" gpu:ghost_member" + GOOD[m.end(1):]
        self.path_refused(self.extra_file("status/member-gpu-ghost_member.rc", raw), "status/member-gpu-ghost_member.rc")

    def test_a_member_file_of_a_roster_name_not_bound(self):
        # a roster member whose BOUND line does not name it: its files have no owner
        m = re.search(rb"^job [0-9]+ eav139_f0p_gpu_000 bound to this PW \(members (gpu:(\S+)) (gpu:\S+)\)$", GOOD,
                      re.M)
        raw = GOOD[:m.start(1)] + GOOD[m.end(1) + 1:]
        who = m.group(2).decode()
        lines = self.path_refused(raw, f"logs/member-gpu-{who}.log")
        self.assertTrue(fails(lines, "R-ROSTER", "run"))

    def test_a_job_file_of_another_id(self):
        m = re.search(rb"^job ([0-9]+) (eav139_f0p_gpu_000) ", GOOD, re.M)
        rel = f"logs/{m.group(2).decode()}_{int(m.group(1)) + 999}.out"
        self.path_refused(self.extra_file(rel), rel)

    def test_a_run_record_name_holding_npz_before_the_first_record(self):    # V117: fetch_f0.sh's plain() never prints it
        files = {k: v for f in GOOD_FILES.values() for k, v in f.items()}
        rel = f"out-gpu-{S5N}/RUN-extra.npz.done"
        self.path_refused(assemble({rel: self.X, **files}), rel)

    def test_a_linked_ensemble_union_is_a_failure(self):
        # fetch_f0.sh rev 2 skips the dir unnamed-inside; the member's record is then absent
        st = stem_of(S5N)
        drop = f"out-gpu-{S5N}/ensemble-union/{st}.json"
        files = {k: v for f in GOOD_FILES.values() for k, v in f.items() if k != drop}
        skip = f"== SKIPPED out-gpu-{S5N}/ensemble-union (not a plain directory; nothing under it listed)\n".encode()
        rc, lines = run(assemble(files, before_line=skip))
        self.assertTrue(rl(lines, "R-FETCH").startswith("FAIL R-FETCH run"))
        self.assertTrue(fails(lines, "R-RUNREC", "run"))
        self.assertTrue(fails(lines, "R-RUN", S5N))

    def test_counters_must_be_what_was_printed(self):
        files = {k: v for f in GOOD_FILES.values() for k, v in f.items()}
        n, b = len(files), sum(len(v) for v in files.values())
        for ln in (rr_line(n + 1, b), rr_line(n, b - 1), rr_line(n - 1, b)):
            rc, lines = run(assemble(files, line=ln))
            self.assertTrue(fails(lines, "R-RUNREC", "run"), ln)
            self.assertTrue(rl(lines, "R-FETCH").startswith("PASS R-FETCH run"))

    def test_run_record_sections_without_a_summary(self):
        rc, lines = run(assemble(line=b""))
        self.assertIn("FAIL R-RUNREC run : no RUN RECORDS v2 line, and 666 run-record FILE sections", lines)
        self.assertEqual(rc, 1)

    def test_two_lines_or_the_legacy_line(self):
        files = {k: v for f in GOOD_FILES.values() for k, v in f.items()}
        ln = rr_line(len(files), sum(len(v) for v in files.values()))
        rc, lines = run(assemble(files, line=ln + ln))
        self.assertTrue(rl(lines, "R-FETCH").startswith("FAIL R-FETCH run"))
        legacy = b"== RUN RECORDS files=0 bytes=0 (bound members' RUN-*.done, RUN-*.SHA256SUMS, " \
                 b"ensemble-union/RUN-*.json; plain, under 64 KiB)\n"
        rc, lines = run(assemble(files, line=legacy))
        self.assertTrue(rl(lines, "R-FETCH").startswith("FAIL R-FETCH run"))
        self.assertTrue(fails(lines, "R-RUNREC", "run"))

    def test_the_line_after_the_manifest_header(self):
        files = {k: v for f in GOOD_FILES.values() for k, v in f.items()}
        ln = rr_line(len(files), sum(len(v) for v in files.values()))
        raw = assemble(files).replace(ln, b"").replace(MAN_HDR_LINE, MAN_HDR_LINE + ln)
        rc, lines = run(raw)
        self.assertTrue(rl(lines, "R-FETCH").startswith("FAIL R-FETCH run"))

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
        self.assertTrue(rl(lines, "R-FETCH").startswith("FAIL R-FETCH run"))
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
    RX = re.compile(r"GATE-RESULT code=([0-9a-f]{64}) fetch=([0-9a-f]{64}) submit=([0-9a-f]{64}) "
                    r"anchor=([0-9a-f]{64}) bind=([0-9a-f]{64}) verdict=(PASS|FAIL)")
    BIND = re.compile(r"BIND ([A-Za-z0-9_.-]+)" + "".join(f" {k}=([0-9a-f]{{64}}|-)" for k in
                                                          ("product", "side", "record", "done", "sums", "rerun", "tsv")))

    def test_form_and_bind_digest(self):
        rc, lines = run(GOOD)
        m = self.RX.fullmatch(lines[-1])
        self.assertTrue(m, lines[-1])
        self.assertEqual((m.group(1), m.group(2), m.group(3), m.group(4), m.group(6)),
                         (H(Path(pv.__file__).read_bytes()), H(GOOD), SUBMIT_SHA, H(GOOD), "PASS"))
        binds = [ln for ln in lines if ln.startswith("BIND ")]
        self.assertEqual(len(binds), 222)
        self.assertEqual(m.group(5), H("".join(b + "\n" for b in binds).encode()))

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
        self.assertNotEqual(self.RX.fullmatch(lines[-1]).group(5), self.RX.fullmatch(lines2[-1]).group(5))

    def test_fail_verdict(self):
        rc, lines = run(RAW)
        self.assertEqual(self.RX.fullmatch(lines[-1]).group(6), "FAIL")


class Refusals(unittest.TestCase):
    def test_wrong_pins(self):
        d = Path(tempfile.mkdtemp(prefix="f0pv-"))
        try:
            (d / "s.out").write_bytes(RAW)
            (d / "s-rc.txt").write_bytes(b"0\n")
            with self.assertRaises(pv.Refused):
                pv.check(d, "0" * 64, SUBMIT, SUBMIT_SHA, REPO, FETCH, FETCH_SHA)
            with self.assertRaises(pv.Refused):
                pv.check(d, FETCH_SHA, SUBMIT, "0" * 64, REPO, FETCH, FETCH_SHA)
            with self.assertRaisesRegex(pv.Refused, "the anchor fetch s.out is"):
                pv.check(d, FETCH_SHA, SUBMIT, SUBMIT_SHA, REPO, FETCH, "0" * 64)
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
            with self.assertRaisesRegex(pv.Refused, "is not a commit in .* object store"):
                run(GOOD, repo=d)
        finally:
            shutil.rmtree(d)

    def test_cli_rc(self):
        with contextlib.redirect_stdout(io.StringIO()):
            anc = ["--anchor-fetch", str(FETCH), "--expect-anchor-sha256", FETCH_SHA]
            self.assertEqual(pv.main(["--fetch", str(FETCH), "--expect-fetch-sha256", "x", "--submit", str(SUBMIT),
                                      "--expect-submit-sha256", SUBMIT_SHA, *anc]), 2)
            self.assertEqual(pv.main(["--fetch", str(FETCH), "--expect-fetch-sha256", "0" * 64, "--submit",
                                      str(SUBMIT), "--expect-submit-sha256", SUBMIT_SHA, *anc]), 2)
            self.assertEqual(pv.main(["--fetch", str(FETCH), "--expect-fetch-sha256", FETCH_SHA, "--submit",
                                      str(SUBMIT), "--expect-submit-sha256", SUBMIT_SHA, "--repo", str(REPO), *anc]), 1)
            self.assertEqual(pv.main(["--fetch", str(FETCH), "--expect-fetch-sha256", FETCH_SHA, "--submit",
                                      str(SUBMIT), "--expect-submit-sha256", SUBMIT_SHA, "--anchor-fetch", str(FETCH),
                                      "--expect-anchor-sha256", "x"]), 2)


# ---- the delta read of 2189f870 (9 BLOCKER, 5 MAJOR): one STOP test per case, each changing one thing
@contextlib.contextmanager
def table_repo(edit):
    """A scratch checkout reading this one's objects, whose members table is edited by ``edit(t)``; yields (repo, the
    submit with its table line at the edited table's digest)."""
    d = Path(tempfile.mkdtemp(prefix="f0pv-repo-"))
    try:
        for rel in (pv.MEMBERS, pv.REFS):
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / rel, d / rel)
        with_objects(d)
        t = json.loads((d / pv.MEMBERS).read_bytes())
        edit(t)
        b = (json.dumps(t, indent=1, sort_keys=True) + "\n").encode()
        (d / pv.MEMBERS).write_bytes(b)
        old = H((REPO / pv.MEMBERS).read_bytes())
        assert SRAW.count(old.encode()) == 1
        yield d, SRAW.replace(old.encode(), H(b).encode())
    finally:
        shutil.rmtree(d)


def census_repinned(edit) -> tuple[bytes, bytes]:
    """GOOD and the submit with census.json edited by ``edit(c)`` and pinned consistently: its FILE, census.sha256,
    the SUBMITTED census= and the preflight's census_sha256 (the census is the submit's; a test then changes one
    fact inside it)."""
    c = json.loads(file_body(GOOD, "census.json"))
    old = H(file_body(GOOD, "census.json"))
    edit(c)
    b = file_body(GOOD, "census.json")
    nb = json.dumps(c, indent=1, sort_keys=True).encode() + (b"\n" if b.endswith(b"\n") else b"")
    raw = set_file(set_file(GOOD, "census.json", nb), "census.sha256", f"{H(nb)}\n".encode())
    return raw, SRAW.replace(old.encode(), H(nb).encode())


class DeltaRead(unittest.TestCase):
    def guard(self, name, fn):
        rec = record(name)
        fn(rec)
        return run(with_member(name, rec=rec))

    # finding 1: R-CODE, the wrapper map (the guard map's case is Code.test_a_one_file_map_at_the_right_digest)
    def test_wrapper_map_missing_a_union_b_file(self):
        for k in UNION_B:
            rc, lines = self.guard(S5N, lambda r: r["code_sha256"].pop(k))
            self.assertTrue(only_fail(lines, "R-CODE", S5N), k)

    def test_wrapper_map_with_an_extra_key(self):
        rc, lines = self.guard(S5N, lambda r: r["code_sha256"].update({"extra.py": "0" * 64}))
        self.assertTrue(only_fail(lines, "R-CODE", S5N))

    def test_wrapper_map_union_b_file_at_another_digest(self):
        rc, lines = self.guard(S5N, lambda r: r["code_sha256"].update({"evw5d.py": "0" * 64}))
        self.assertTrue(only_fail(lines, "R-CODE", S5N))

    # finding 2: R-INPUT
    def test_a_duplicated_staged_dir_name(self):
        def dup(c):
            k = next(k for k, v in c["dirs"].items() if len(v) > 1)
            c["dirs"][k][-1] = c["dirs"][k][0]
        raw, sraw = census_repinned(dup)
        rc, lines = run(raw, sraw=sraw)
        self.assertTrue(rl(lines, "R-FETCH").startswith("PASS R-FETCH run"), rl(lines, "R-FETCH"))
        self.assertTrue(only_fail(lines, "R-INPUT", S5P))
        self.assertIn("names a path twice", next(ln for ln in lines if ln.startswith(f"FAIL R-INPUT {S5P}")))

    def test_a_staged_dir_name_not_in_the_read_set(self):
        # distinct names, as many as the table says, each regular in the census: one is not a read-set file there
        def other(c):
            k = next(k for k, v in c["dirs"].items() if len(v) > 1)
            gone = c["dirs"][k][-1]
            c["dirs"][k][-1] = "zz_not_in_the_read_set.npy"
            c["files"][f"{k}/zz_not_in_the_read_set.npy"] = c["files"].pop(f"{k}/{gone}")
        raw, sraw = census_repinned(other)
        rc, lines = run(raw, sraw=sraw)
        self.assertTrue(rl(lines, "R-FETCH").startswith("PASS R-FETCH run"), rl(lines, "R-FETCH"))
        self.assertTrue(only_fail(lines, "R-INPUT", S5P))
        self.assertIn("that are not read-set files there", next(
            ln for ln in lines if ln.startswith(f"FAIL R-INPUT {S5P}")))

    def test_a_staged_read_listed_twice(self):
        def twice(t):
            x = next(m for m in t["members"] if m["name"] == S5N)
            x["reads"].append(dict(next(r for r in x["reads"] if r["kind"] == "staged")))
        with table_repo(twice) as (d, sraw):
            rc, lines = run(GOOD, sraw=sraw, repo=d)
        self.assertTrue(fails(lines, "R-INPUT", S5N))
        self.assertIn("names a path twice", next(ln for ln in lines if ln.startswith(f"FAIL R-INPUT {S5N}")))

    def test_a_repo_read_not_at_m(self):
        def other(t):
            x = next(m for m in t["members"] if m["name"] == S5P)
            next(r for r in x["reads"] if r["kind"] == "repo")["sha256"] = "0" * 64
        with table_repo(other) as (d, sraw):
            rc, lines = run(GOOD, sraw=sraw, repo=d)
        self.assertTrue(fails(lines, "R-INPUT", S5P))
        self.assertIn("is not a regular file at M at its table digest",
                      next(ln for ln in lines if ln.startswith(f"FAIL R-INPUT {S5P}")))

    # finding 3: R-ANCHOR
    def coherent_replacement(self, stdouts=True):
        """nominal's union digest replaced in its MANIFEST row and run record, its SHA256SUMS and done marker
        regenerated (finish_run over the new digest), every FILE header and the v2 counts reconciled."""
        d = f"out-gpu-{S5N}"
        side = f"{d}/ensemble-union/{BYNAME[S5N]['product'][:-4]}.union.npz"
        man = dict(MAN_SHA, **{side: D139})
        rec = record(S5N)
        rec["side_files"][0]["side_sha256"] = D139
        files = {k: v for n, f in GOOD_FILES.items() for k, v in (rr_files(S5N, rec=rec, man=man) if n == S5N
                                                                     else f).items()}
        return assemble(files, man_over={side: (D139, 7)}, stdouts=stdouts)

    def test_a_coherent_replacement_against_the_anchor(self):
        rc, lines = run(self.coherent_replacement(), anchor=GOOD)
        self.assertTrue(only_fail(lines, "R-ANCHOR", S5N))
        self.assertIn("are not at the anchor fetch's MANIFEST digests",
                      next(ln for ln in lines if ln.startswith(f"FAIL R-ANCHOR {S5N}")))

    def test_a_coherent_replacement_against_the_jobs_own_hashes(self):
        # the anchor moved with it (as if it were the same fetch): the job's end-of-job hash lines still refuse it
        raw = self.coherent_replacement(stdouts=False)
        rc, lines = run(raw, anchor=raw)
        self.assertTrue(only_fail(lines, "R-ANCHOR", S5N))
        self.assertIn("in the job's stdout", next(ln for ln in lines if ln.startswith(f"FAIL R-ANCHOR {S5N}")))

    def test_the_anchor_is_good_for_good(self):
        rc, lines = run(GOOD, anchor=GOOD)
        self.assertEqual(rc, 0)

    # finding 4: types under true parents
    def test_an_absence_flag_of_one(self):
        rel = f"rerun-gpu-{S5P}.json"
        rc, lines = run(edit_json(GOOD, rel, lambda d: d["rows"][0]["path_content"].update(
            {"alternative.path": {"pass": 1, "why": "absent in both"}})))
        self.assertTrue(only_fail(lines, "C-BIND", S5P))

    def test_a_false_completion_flag_under_a_true_pass(self):
        for k in sorted(pv.COMPLETE_TRUE - {"pass"}):
            rc, lines = self.guard(S5N, lambda r: r["complete"]["rows"][0].update({k: False}))
            self.assertTrue(only_fail(lines, "R-RUN", S5N), k)
        rc, lines = self.guard(S5N, lambda r: r["complete"]["rows"][0].update(stop=True))
        self.assertTrue(only_fail(lines, "R-RUN", S5N))

    def test_a_false_origin_check_under_a_true_pass(self):
        for fn in (lambda r: r["module_origins_after"]["tracked"].update({"pass": False}),
                   lambda r: r["module_origins_after"].update(not_from_producer={"x": "/elsewhere/x.py"}),
                   lambda r: r["module_origins_after"]["origins"].update(extra="/elsewhere/extra.py"),
                   lambda r: r["module_origins_after"].update(n_modules=True),
                   lambda r: r["module_origins_after"]["origins"].update(s5c_unfold="/elsewhere/s5c_unfold.py"),
                   lambda r: r["module_origins_after"].pop("tracked")):
            rc, lines = self.guard(S5N, fn)
            self.assertTrue(only_fail(lines, "R-RUN", S5N))

    # finding 5: R-LOG
    def log_edit(self, fn):
        rel = f"logs/member-gpu-{S5N}.log"
        return run(set_file(GOOD, rel, fn(file_body(GOOD, rel))))

    def test_an_indented_second_result(self):
        rc, lines = self.log_edit(lambda b: b + b' {"rerun": "FAIL", "n_checked": 1}\n')
        self.assertTrue(only_fail(lines, "R-LOG", S5N))

    def test_a_result_field_of_the_wrong_type(self):
        rc, lines = self.log_edit(lambda b: re.sub(rb'"seconds_unfold": [0-9.e+-]+', b'"seconds_unfold": []', b,
                                                   count=1))
        self.assertTrue(only_fail(lines, "R-LOG", S5N))

    def test_strict_json_refuses_a_non_finite_number(self):
        for b in (b'{"a": 1e999}', b'{"a": -1e999}', b'{"a": NaN}', b'{"a": Infinity}'):
            with self.assertRaises(ValueError):
                pv.strict_json(b)
        self.assertEqual(pv.strict_json(b'{"a": 1.5e3}'), {"a": 1500.0})

    def test_an_infinite_number(self):
        rc, lines = self.log_edit(lambda b: re.sub(rb'"seconds_unfold": [0-9.e+-]+', b'"seconds_unfold": 1e999', b,
                                                   count=1))
        self.assertTrue(only_fail(lines, "R-LOG", S5N))

    # finding 6: R-ROSTER against the plan rebuilt at M
    def test_an_sbatch_constraint_not_the_plans(self):
        rel = "logs/sbatch-lines.txt"
        rc, lines = run(set_file(GOOD, rel, file_body(GOOD, rel).replace(b" -C gpu ", b" -C cpu ", 1)))
        self.assertEqual(crits(lines), {"R-ROSTER": 1})
        self.assertIn("sbatch-lines.txt is not the plan's argv lines", rl(lines, "R-ROSTER"))

    def test_a_pack_order_swapped_in_bound_and_sbatch_lines(self):
        m = re.search(rb"^job [0-9]+ eav139_f0p_gpu_000 bound to this PW \(members gpu:(\S+) gpu:(\S+)\)$", GOOD, re.M)
        a, b = m.group(1), m.group(2)
        raw = GOOD[:m.start()] + m.group(0).replace(b"gpu:" + a + b" gpu:" + b, b"gpu:" + b + b" gpu:" + a) + \
            GOOD[m.end():]
        rel = "logs/sbatch-lines.txt"
        body = file_body(raw, rel)
        line0 = body.split(b"\n", 1)[0]
        raw = set_file(raw, rel, body.replace(line0, line0.replace(b" gpu " + a + b" " + b, b" gpu " + b + b" " + a), 1))
        rc, lines = run(raw)
        self.assertEqual(crits(lines), {"R-ROSTER": 1})

    def test_a_plan_digest_not_the_rebuilt_plans(self):
        m = re.search(rb"^plan \S+ sha256=([0-9a-f]{64})$", SRAW, re.M)
        rc, lines = run(GOOD, sraw=SRAW[:m.start(1)] + b"0" * 64 + SRAW[m.end(1):])
        self.assertEqual(crits(lines), {"R-ROSTER": 1})
        self.assertIn("the plan rebuilt at M is not the submit's plan", rl(lines, "R-ROSTER"))

    def test_the_plan_rebuilt_at_m_is_the_submits(self):
        self.assertEqual(H(pv.rebuild_plan(dict(pv.load_repo(REPO, H((REPO / pv.MEMBERS).read_bytes())), m=M))),
                         re.search(rb"^plan \S+ sha256=([0-9a-f]{64})$", SRAW, re.M).group(1).decode())

    # finding 7: jobids.txt
    def test_the_jobids_manifest_row_removed(self):
        rx = re.compile(rb"^[0-9a-f]{64}\t[0-9]+\tjobids\.txt\n", re.M)
        self.assertEqual(len(rx.findall(GOOD)), 1)
        rc, lines = run(rx.sub(b"", GOOD))
        self.assertEqual(crits(lines), {"R-FETCH": 1})
        self.assertIn("jobids.txt's printed digest and size are not its MANIFEST row", rl(lines, "R-FETCH"))

    def test_the_jobids_pairs_reordered(self):
        m = re.search(rb"^== FILE jobids\.txt sha256=[0-9a-f]{64} lines=([0-9]+)\n", GOOD, re.M)
        n = int(m.group(1))
        body = GOOD[m.end():].split(b"\n")[:n]
        nb = [body[1], body[0], *body[2:]]
        new = b"\n".join(nb) + b"\n"
        raw = GOOD[:m.start()] + f"== FILE jobids.txt sha256={H(new)} lines={n}\n".encode() + new + \
            GOOD[m.end() + len(b"\n".join(body) + b"\n"):]
        raw = set_man(raw, "jobids.txt", H(new), len(new))
        rc, lines = run(raw)
        self.assertEqual(crits(lines), {"R-FETCH": 1})
        self.assertIn("EAV139-LOG pairs, in order", rl(lines, "R-FETCH"))

    # finding 8: the submit's host lines, tags and preflight
    def test_the_launcher_names_another_pw(self):
        m = re.search(rb"^(host=\S+ start=\S+ M=[0-9a-f]{40} mode=submit PW=)(/\S+)$", SRAW, re.M)
        with self.assertRaisesRegex(pv.Refused, "the launcher's host line names PW"):
            run(GOOD, sraw=SRAW[:m.start(2)] + b"/wrong" + SRAW[m.end(2):])

    def test_a_bare_binding_tag(self):
        i = SRAW.rindex(b"\nSUBMITTED ") + 1
        for bare in (b"table\n", b"producer\n", b"plan:x\n", b"wrapper=1\n"):
            with self.assertRaisesRegex(pv.Refused, "a malformed"):
                run(GOOD, sraw=SRAW[:i] + bare + SRAW[i:])

    def test_the_preflight_file_count_not_the_census(self):
        m = re.search(rb'^\{"preflight": "OK", "files": ([0-9]+),', SRAW, re.M)
        sraw = SRAW[:m.start(1)] + str(int(m.group(1)) + 1).encode() + SRAW[m.end(1):]
        rc, lines = run(GOOD, sraw=sraw)
        self.assertEqual(crits(lines), {"R-FETCH": 1, "R-INPUT": 222})     # no census, so no member's inputs
        self.assertIn("census.json is not an f0-census/1 of the preflight's file count", rl(lines, "R-FETCH"))
        self.assertTrue(all("no census (see R-FETCH)" in ln for ln in lines if ln.startswith("FAIL R-INPUT ")))

    def test_the_preflight_census_path_not_the_pws(self):
        sraw = SRAW.replace(b'"census": "' + PW.encode() + b'/census.json"', b'"census": "/elsewhere/census.json"')
        self.assertNotEqual(sraw, SRAW)
        with self.assertRaisesRegex(pv.Refused, "the preflight is not OK of the PW's census.json"):
            run(GOOD, sraw=sraw)

    # finding 9: git
    def test_a_replace_ref_does_not_change_what_the_gate_reads(self):
        d = Path(tempfile.mkdtemp(prefix="f0pv-repo-"))
        try:
            for rel in (pv.MEMBERS, pv.REFS):
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO / rel, d / rel)
            with_objects(d)
            pc3, pc1 = MEMBERS["producer_commit"]["f0r3"], MEMBERS["producer_commit"]["f0r1"]
            subprocess.run(["git", "-C", str(d), "replace", pc3, pc1], check=True, capture_output=True)
            seen = subprocess.run(["git", "-C", str(d), "rev-parse", f"{pc3}^{{tree}}"], capture_output=True).stdout
            self.assertEqual(seen.strip().decode(), git("rev-parse", f"{pc1}^{{tree}}").strip().decode())
            rc, lines = run(GOOD, repo=d)                # the gate reads f0r3's own tree: still the control
            self.assertEqual(rc, 0, [ln for ln in lines if ln.startswith("FAIL")][:3])
        finally:
            shutil.rmtree(d)

    def test_an_inherited_git_dir_does_not_select_another_repository(self):
        d = Path(tempfile.mkdtemp(prefix="f0pv-other-"))
        try:
            subprocess.run(["git", "-C", str(d), "init", "-q"], check=True)
            with unittest.mock.patch.dict(os.environ, {"GIT_DIR": str(d / ".git"),
                                                       "GIT_OBJECT_DIRECTORY": str(d / ".git/objects")}):
                rc, lines = run(GOOD)
            self.assertEqual(rc, 0, [ln for ln in lines if ln.startswith("FAIL")][:3])
        finally:
            shutil.rmtree(d)

    def test_a_symlink_or_a_tree_is_not_a_regular_file(self):
        d = Path(tempfile.mkdtemp(prefix="f0pv-mode-"))
        try:
            g = ["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t.invalid"]
            subprocess.run(g + ["init", "-q"], check=True)
            (d / "real.py").write_bytes(b"x = 1\n")
            os.symlink("real.py", d / "link.py")
            subprocess.run(g + ["add", "real.py", "link.py"], check=True)
            subprocess.run(g + ["commit", "-q", "-m", "t"], check=True)
            r = {"root": d, "git": {}}
            self.assertEqual(pv.git_blob(r, "HEAD", "real.py"), H(b"x = 1\n"))
            self.assertIsNone(pv.git_blob(r, "HEAD", "link.py"))
            self.assertEqual(pv.git_by_basename(r, "HEAD"), {"real.py": ["real.py"], "link.py": ["link.py"]})
            tree = subprocess.run(g + ["rev-parse", "HEAD^{tree}"], capture_output=True).stdout.strip().decode()
            self.assertTrue(pv.is_commit(d, "HEAD"))
            self.assertFalse(pv.is_commit(d, tree))
        finally:
            shutil.rmtree(d)

    # finding 14: the member-name grammar at the handoff
    def test_a_table_name_outside_the_grammar(self):
        def bad(t):
            x = next(m for m in t["members"] if m["name"] == S5N)
            x["name"], x["product"] = "bad name", "bad name.npz"
        with table_repo(bad) as (d, sraw):
            with self.assertRaisesRegex(pv.Refused, "a member name outside"):
                run(GOOD, sraw=sraw, repo=d)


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

    def test_union_b_paths(self):
        # ens_capture.py's UNION_B_FILES, at M: the files C-UNION (b) executes, recorded in code_sha256
        cap = git("cat-file", "blob", f"{M}:nd-unfolding/ensemble/ens_capture.py").decode()
        for src in ('(_ensemble_data, _HERE / "ensemble_data.py")', '_HERE.parent / "evw5d" / "evw5d.py"',
                    '_HERE.parent / "ess_e" / "ess_capture.py"'):
            self.assertIn(src, cap)
        self.assertEqual({k: v for k, v in pv.WRAPPER_CODE.items() if k in UNION_B}, UNION_B)
        self.assertIn('files = {"ens_capture.py": Path(__file__).resolve(), "ensemble_common.py": '
                      'Path(ec.__file__).resolve(),\n             **UNION_B_FILES}', cap)

    def test_complete_and_origins_keys_are_the_producers(self):
        body = self.CAP[self.CAP.index("def complete("):]
        body = body[:body.index("\nFLUX")]
        keys = set(re.findall(r'row\["([a-z_]+)"\] = ', body)) | set(re.findall(r'"([a-z_]+)": ', body[
            body.index('row = {"product"'):body.index("recs = by_product")]))
        self.assertEqual(keys, pv.COMPLETE_TRUE | {"product", "stop"})
        self.assertIn('return {"pass": bool(ok and not stray), "n_expected": len(expected), "n_pass": '
                      'sum(r["pass"] for r in rows),\n            "rows": rows, "unexpected_products": stray}', body)
        mo = self.CAP[self.CAP.index("def module_origins("):]
        self.assertIn('return {"pass": not bad, "n_modules": len(seen), "not_from_producer": bad, "origins": origins}',
                      mo)
        self.assertIn('rec["tracked"] = tracked_origins(dirs, rec, pinned, root=root)', mo)
        self.assertIn('return {"pass": not bad, "not_tracked_or_pinned": bad}', mo)

    def test_default_repo_is_the_checkout_root(self):
        f = Path(pv.__file__).resolve()
        self.assertEqual(f.relative_to(f.parents[8]).as_posix(), f"{pv.PKG}/gates/f0_preverdict.py")
        self.assertTrue((REPO / pv.MEMBERS).is_file())



# ---- the full rev-3 campaign at 614ea882 (114/117): V19, V48 and V66 survived. Each test below edits ONE thing and
# reaches the clause its mutant removes (director 2026-12-19: test-only, the gate unchanged).
class FullCampaignSurvivors(unittest.TestCase):
    def test_a_writer_result_rc_of_one(self):
        """V19: rc 1 is an int (rev 3's typed() passes it); only ``is_int(rc, 0)`` refuses it."""
        rel = f"logs/member-gpu-{S5N}.log"
        body = file_body(GOOD, rel)
        self.assertEqual(body.count(b'"rc": 0,'), 1)
        rc, lines = run(set_file(GOOD, rel, body.replace(b'"rc": 0,', b'"rc": 1,')))
        self.assertTrue(only_fail(lines, "R-LOG", S5N))
        self.assertIn("rc int 0", [ln for ln in lines if ln.startswith(f"FAIL R-LOG {S5N}")][0])

    def test_a_group_record_at_m_that_git_does_not_hold(self):
        """V48: f0-producers.json at M gives one file a digest that is not its blob at the producer commit, and the
        guard map is that record, so the group-record check passes; only the blob comparison refuses it."""
        pkey = BYNAME[S5N]["pkey"]
        k = sorted(GROUPS[pkey]["files"])[0]
        bad = "0" * 64
        self.assertNotEqual(GROUPS[pkey]["files"][k], bad)
        real = pv.load_at_m

        def at_m(repo, m):
            real(repo, m)
            g = json.loads(json.dumps(repo["groups"]))
            g[pkey]["files"][k] = bad
            repo["groups"] = g

        files = dict(guard_files(pkey), **{k: bad})
        rec = record(S5N)
        rec["code_guard"]["rows"][0].update(files=files, n_files=len(files))
        raw = with_member(S5N, rec=rec)
        with unittest.mock.patch.object(pv, "load_at_m", at_m):
            rc, lines = run(raw)
        self.assertTrue(only_fail(lines, "R-CODE", S5N))
        self.assertIn(f"guard file {k} is not the unique blob of its basename",
                      [ln for ln in lines if ln.startswith(f"FAIL R-CODE {S5N}")][0])
        rc, lines = run(raw)                             # the control: unpatched, the group-record check refuses it
        self.assertIn("whole reference code record", [ln for ln in lines if ln.startswith(f"FAIL R-CODE {S5N}")][0])

    def test_a_plan_row_whose_class_is_not_its_members(self):
        """V66: a plan rebuilt at M whose first row's class is not its members' class, with jobs.tsv and the submit's
        plan digest re-pinned to it, so plan_ok passes; only the per-job jobs.tsv clause refuses it."""
        real = pv.rebuild_plan

        def odd(repo):
            d = json.loads(real(repo))
            c = d["lines"][0]["class"]
            d["lines"][0]["class"] = next(x for x in sorted({y["class"] for y in d["lines"]} | {"f0r9"}) if x != c)
            return (json.dumps(d, indent=1, sort_keys=True) + "\n").encode()

        b = odd(dict(pv.load_repo(REPO, H((REPO / pv.MEMBERS).read_bytes())), m=M))
        lines_ = json.loads(b)["lines"]
        jt = "".join(f"{k:03d}\t{x['name']}\t{x['class']}\t{x['pkey']}\n" for k, x in enumerate(lines_)).encode()
        m = re.search(rb"^plan \S+ sha256=([0-9a-f]{64})$", SRAW, re.M)
        sraw = SRAW[:m.start(1)] + H(b).encode() + SRAW[m.end(1):]
        raw = set_file(GOOD, "job/jobs.tsv", jt)
        with unittest.mock.patch.object(pv, "rebuild_plan", odd):
            rc, lines = run(raw, sraw=sraw)
        self.assertEqual(crits(lines), {"R-ROSTER": 1})
        r = rl(lines, "R-ROSTER")
        self.assertIn("are not its sbatch line's and jobs.tsv row's", r)
        self.assertNotIn("plan", r)                      # plan_ok passed: the refusal is the per-job clause's


if __name__ == "__main__":
    unittest.main()
