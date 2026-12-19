#!/usr/bin/env python3
"""F0 pre-verdict gate (D02; eav139, 2026-12-19): per member of F0 rows 1-4, does the committed production evidence
show a reproduction of exactly its roster reference, at definition 135, from exactly its pinned inputs?

The director's D02 ruling (2026-12-18) found that the release class verifier's (B) path binds neither F0's definition
nor its inputs, and never opens the rerun result (red test ``a65ed7de``). This gate checks those per member before
any F0 class verdict. It is written from the F0 package (``f0-members.json``, ``fetch_f0.sh``'s output form) and the
consumer contract in ``check_ms135_validation.py`` (C-BIND), not from the release verifier.

Input: the COMMITTED production fetch receipt (``s.out``, ``s-rc.txt``, as ``connect_f0.sh fetch`` writes them), the
COMMITTED production submit receipt (its ``s.out``), and this checkout's ``gates/tables/f0-members.json`` (pinned to
the digest the submit's login printed) and ``stage/tables/f0-references.tsv``. Nothing on NERSC is read and no npz is
opened. Stdlib only.

Once for the run:

* R-FETCH      rc file 0, ``end=... rc=0``, no FETCH-ERROR or SKIPPED line, no unparsed line, the PW is the
               submit's, and ``jobids.txt`` is exactly the submit's EAV139-LOG id/name pairs;
* R-ROSTER     the members table is the one the submit used (its ``table`` line digest), names distinct, its class
               counts sum to its members, and the fetch binds exactly the roster's members, each to one job.

Per member (pool ``gpu``):

* R-JOB        exactly one bound job runs it; that job is a submitted pair; its sacct job row and every step row
               are COMPLETED 0:0;
* R-STATUS     ``status/member-gpu-<m>.rc`` is exactly ``rc=0 end=<UTC>``, at its MANIFEST row;
* R-LOG        the member log, at its MANIFEST row, has exactly one writer result (rc 0, out = the product), one
               ``ens_<writer>`` PASS line (writer_rc 0, complete 1/1, refused null), one rerun PASS line, and one
               summary naming this member, pool, out dir and rerun file with run_rc and rerun_rc 0;
* R-MANIFEST   ``out-gpu-<m>/`` holds exactly the product, its union npz, and one run stem's done marker,
               SHA256SUMS and run record, the stem's job being the bound job; the rerun and manifest files exist;
* R-RERUNFILE  ``rerun-gpu-<m>.json`` and ``manifest-gpu-<m>.tsv`` match their MANIFEST rows, and the manifest is
               exactly ``<product>\\t<roster reference sha256>``;
* C-BIND       the rerun is a PASS ensemble-rerun/1 of exactly the product: member set empty, one row, every array
               and the members equal, meta equal minus PER_RUN with no presence difference, a3 empty, path_content
               exactly the writer's PATH_FIELDS, each either absent in both or one path at one digest that equals
               the member's read of that path; remade = the product's MANIFEST digest; saved = the roster
               reference = the f0-references.tsv row of its staged path;
* R-RUN        the run record ``out-gpu-<m>/ensemble-union/<stem>.json`` (FILE section, at its MANIFEST row) is
               ensemble-run/1, verdict PASS, reproduction, definition 135, the member's writer, the F0 class,
               refused null, writer rc 0, complete 1/1 for exactly the product, slurm_job = the bound job;
* R-ARGV       its writer_argv is the table's writer argv with {OUT} = the member's out dir (PROVISIONAL form);
* R-CODE       its code_sha256 is a non-empty map of digests and its code guard passed with one file set read from
               the reference (PROVISIONAL form);
* R-PRODUCT    its one side row is the product at the MANIFEST digest.

R-RUN..R-PRODUCT need the run records. ``fetch_f0.sh`` (launch/, rev at 9c5532f8's pins) does not print them, so on
the 20261218 fetch they FAIL "run record not in the fetch"; the director's D02 option (B) is a second fetch that does.
The R-ARGV and R-CODE forms are PROVISIONAL until checked against a real F0 run record from that fetch.

Then ``C-BIND-CLASS`` (PASS C-BIND for every roster member), ``MEMBER <m> PASS|FAIL`` and ``VERDICT PASS|FAIL``.

    python3 -I -B f0_preverdict.py --fetch <receipt dir> --expect-fetch-sha256 <s.out sha256> \\
        --submit <receipt dir> --expect-submit-sha256 <s.out sha256> [--repo <checkout>]

rc 0 VERDICT PASS, 1 VERDICT FAIL, 2 refused (an unreadable input or a pin that does not hold).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213"
MEMBERS = f"{PKG}/gates/tables/f0-members.json"
REFS = f"{PKG}/stage/tables/f0-references.tsv"
POOL = "gpu"
JOB_RX = re.compile(r"eav139_f0p_gpu_[0-9]{3}")
# the wrappers' PATH_FIELDS at the deploy commit (ens_pvl_unfold.py:134, ens_s5p_nullexp.py:146; s5n has none);
# test_f0_preverdict pins these against the wrapper files
PATH_FIELDS = {"s5n_pseudo": (), "pvl_unfold": ("ratio_file",), "s5p_nullexp": ("hypothesis.path", "alternative.path")}
STEM_HAS_PRODUCT = {"pvl_unfold"}        # its run stem carries the product stem (the 20261218 MANIFEST)
HEX64 = re.compile(r"[0-9a-f]{64}")
FILE_HDR = re.compile(rb"== FILE (\S+) sha256=([0-9a-f]{64}) bytes=([0-9]+)")
JOBIDS_HDR = re.compile(rb"== FILE jobids\.txt sha256=([0-9a-f]{64}) lines=([0-9]+)")
MAN_HDR = (b"== MANIFEST (every file under PW except the deploy; sha256 under 64 MiB, size only above; "
           b"hard-linked: listed, not read)")
MAN_ROW = re.compile(rb"([0-9a-f]{64}|size-only|hard-linked-not-read|error)\t([0-9]+)\t([^\t\n]+)")
END = re.compile(rb"end=\S+ rc=([0-9]+)")
HOST = re.compile(rb"host=\S+ start=\S+ PW=(/\S+)")
BOUND = re.compile(rb"job ([0-9]+) (\S+) bound to this PW \(members ([^)]*)\)")
SACCT_HEAD = b"JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES"
RUNREC = re.compile(rb"== RUN RECORDS files=([0-9]+) bytes=([0-9]+) \(.*\)")   # fetch_f0.sh (B)
STATUS = re.compile(rb"rc=0 end=[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\n")


class Refused(Exception):
    """An input this gate cannot read faithfully: rc 2, no verdict."""


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def strict_json(raw: bytes):
    """JSON with no duplicate key and no NaN/Infinity; raises ValueError."""
    def pairs(kv):
        d = {}
        for k, v in kv:
            if k in d:
                raise ValueError(f"duplicate key {k!r}")
            d[k] = v
        return d

    def const(x):
        raise ValueError(f"non-finite constant {x}")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=const)


def parse_fetch(raw: bytes) -> dict:
    """``fetch_f0.sh``'s ``s.out`` -> its parts. A FILE section is read by its byte count; every other line must be
    one of the forms ``fetch_f0.sh`` prints, else it is a problem (the gate fails closed on an unparsed line)."""
    out = {"pw": None, "files": {}, "jobids": None, "bound": [], "sacct": [], "manifest": {}, "errors": [],
           "skipped": [], "end_rc": None, "problems": [], "runrec": None}
    pos, n, state = 0, len(raw), "head"
    while pos < n:
        nl = raw.find(b"\n", pos)
        if nl < 0:
            out["problems"].append(f"unterminated last line at byte {pos}")
            break
        line = raw[pos:nl]
        pos = nl + 1
        if out["end_rc"] is not None:
            out["problems"].append(f"text after the end line: {line[:80]!r}")
            break
        if state == "head":
            h = HOST.fullmatch(line)
            if not h:
                out["problems"].append(f"the first line is not host= start= PW=: {line[:80]!r}")
                break
            out["pw"] = h.group(1).decode()
            state = "body"
            continue
        e = END.fullmatch(line)
        if e:
            out["end_rc"] = int(e.group(1))
            continue
        if line.startswith(b"FETCH-ERROR"):
            out["errors"].append(line.decode("utf-8", "replace"))
            continue
        if state == "manifest":
            r = MAN_ROW.fullmatch(line)
            if not r:
                out["problems"].append(f"a MANIFEST line that is not <digest>\\t<size>\\t<path>: {line[:80]!r}")
                continue
            rel = r.group(3).decode()
            if rel in out["manifest"]:
                out["problems"].append(f"MANIFEST lists {rel} twice")
            out["manifest"][rel] = (r.group(1).decode(), int(r.group(2)))
            continue
        if line == MAN_HDR:
            state = "manifest"
            continue
        j = JOBIDS_HDR.fullmatch(line)
        if j:
            k = int(j.group(2))
            body = []
            for _ in range(k):
                nl2 = raw.find(b"\n", pos)
                if nl2 < 0:
                    break
                body.append(raw[pos:nl2])
                pos = nl2 + 1
            if len(body) != k or raw[pos:pos + 1] != b"\n":
                out["problems"].append("jobids.txt: not its stated lines and a blank line")
                break
            pos += 1
            text = b"\n".join(body) + b"\n"
            if sha(text) != j.group(1).decode():
                out["problems"].append("jobids.txt: its lines do not hash to the header digest")
            if out["jobids"] is not None:
                out["problems"].append("jobids.txt printed twice")
            out["jobids"] = [x.decode() for x in body]
            continue
        m = FILE_HDR.fullmatch(line)
        if m:
            rel, digest, size = m.group(1).decode(), m.group(2).decode(), int(m.group(3))
            body = raw[pos:pos + size]
            if len(body) != size or raw[pos + size:pos + size + 1] != b"\n":
                out["problems"].append(f"FILE {rel}: the section is not {size} bytes and a newline")
                break
            if rel in out["files"]:
                out["problems"].append(f"FILE {rel} printed twice")
            out["files"][rel] = (digest, body)
            pos += size + 1
            state = "body"
            continue
        b = BOUND.fullmatch(line)
        if b:
            out["bound"].append((b.group(1).decode(), b.group(2).decode(), b.group(3).decode().split(" ")))
            continue
        if line.startswith(b"== sacct "):
            state = "sacct"
            continue
        rr = RUNREC.fullmatch(line)
        if rr:
            if out["runrec"] is not None:
                out["problems"].append("two RUN RECORDS lines")
            out["runrec"] = (int(rr.group(1)), int(rr.group(2)))
            state = "body"
            continue
        if line.startswith(b"== SKIPPED "):
            out["skipped"].append(line.decode("utf-8", "replace"))
            continue
        if state == "sacct":
            if line == SACCT_HEAD:
                continue
            f = line.decode("utf-8", "replace").split("|")
            if len(f) == 10 and re.fullmatch(r"[0-9]+(\.[A-Za-z0-9_+-]+)?", f[0]):
                out["sacct"].append(f)
                continue
        out["problems"].append(f"an unparsed line: {line[:80]!r}")
    if state != "manifest":
        out["problems"].append("no MANIFEST section")
    if out["end_rc"] is None:
        out["problems"].append("no end line")
    return out


def parse_submit(raw: bytes) -> dict:
    """The submit receipt's PW, members-table digest and EAV139-LOG pairs."""
    pw = re.findall(rb"^SUBMITTED mode=submit pool=gpu jobs=([0-9]+) first=[0-9]+ last=[0-9]+ PW=(/\S+) ", raw, re.M)
    tables = re.findall(rb"^table (/\S+/gates/tables/f0-members\.json):([0-9a-f]{64})$", raw, re.M)
    pairs = re.findall(rb"^EAV139-LOG ([0-9]+) ([0-9]+) (eav139_f0p_gpu_[0-9]{3})$", raw, re.M)
    if len(pw) != 1 or len(tables) != 1 or not pairs:
        raise Refused(f"the submit receipt has {len(pw)} SUBMITTED lines, {len(tables)} table lines, "
                      f"{len(pairs)} EAV139-LOG lines (want 1, 1, >0)")
    jobs, p = int(pw[0][0]), pw[0][1].decode()
    if not tables[0][0].decode().startswith(p + "/deploy/"):
        raise Refused("the submit's table line is not under its PW's deploy")
    got = {i.decode(): nm.decode() for i, _, nm in pairs}
    if len(got) != len(pairs) or len(set(got.values())) != len(pairs) or len(pairs) != jobs:
        raise Refused(f"the submit's EAV139-LOG pairs are not {jobs} distinct ids and names")
    return {"pw": p, "table_sha": tables[0][1].decode(), "pairs": got}


def load_repo(repo: Path, table_sha: str) -> dict:
    try:
        traw = (repo / MEMBERS).read_bytes()
        rraw = (repo / REFS).read_bytes()
    except OSError as exc:
        raise Refused(f"cannot read the repository inputs: {exc}") from exc
    if sha(traw) != table_sha:
        raise Refused(f"{MEMBERS} is not the table the submit used ({sha(traw)} != {table_sha})")
    try:
        t = strict_json(traw)
    except ValueError as exc:
        raise Refused(f"{MEMBERS}: {exc}") from exc
    refs = {}
    for row in csv.DictReader(io.StringIO(rraw.decode()), delimiter="\t"):
        at = row.get("reference_at")
        if at in refs:
            raise Refused(f"{REFS} lists {at} twice")
        refs[at] = row.get("sha256")
    members = {}
    for x in t.get("members") or ():
        if x["name"] in members:
            raise Refused(f"{MEMBERS} names {x['name']} twice")
        members[x["name"]] = x
    return {"t": t, "members": members, "refs": refs, "table_sha": table_sha}


class Report:
    def __init__(self):
        self.lines, self.ok = [], {}

    def add(self, crit: str, who: str, ok: bool, detail: str = "") -> bool:
        self.lines.append(f"{'PASS' if ok else 'FAIL'} {crit} {who}" + (f" : {detail}" if detail else ""))
        self.ok.setdefault(who, []).append(ok)
        return ok


def _file(fetch: dict, rel: str):
    """A FILE section's bytes if they hash to its header and equal its MANIFEST row, else (None, why)."""
    hit = fetch["files"].get(rel)
    man = fetch["manifest"].get(rel)
    if hit is None:
        return None, f"no FILE section for {rel}"
    digest, body = hit
    if sha(body) != digest:
        return None, f"{rel}: FILE bytes do not hash to the header digest"
    if man != (digest, len(body)):
        return None, f"{rel}: FILE digest/size is not the MANIFEST row {man}"
    return body, ""


def _json_lines(body: bytes) -> list:
    out = []
    for ln in body.decode("utf-8", "replace").splitlines():
        if ln.startswith("{"):
            try:
                out.append(strict_json(ln.encode()))
            except ValueError:
                out.append(None)
    return out


def path_content_ok(pc, writer: str, reads: list) -> tuple[bool, str]:
    """path_content is exactly the writer's PATH_FIELDS; each field is absent in both, or one path at one digest
    that equals the member's read of that path (its ``reads`` row: staged, in place, or repo)."""
    want = PATH_FIELDS[writer]
    if not isinstance(pc, dict) or set(pc) != set(want):
        return False, f"path_content fields {sorted(pc) if isinstance(pc, dict) else pc} != {list(want)}"
    byp = {r.get("path"): r.get("sha256") for r in reads if isinstance(r, dict) and "sha256" in r}
    for f in want:
        e = pc[f]
        if e == {"pass": True, "why": "absent in both"}:
            continue
        if not (isinstance(e, dict) and e.get("pass") is True and e.get("saved_path") == e.get("remade_path")
                and isinstance(e.get("sha256"), str) and HEX64.fullmatch(e["sha256"])
                and e.get("sha256") == e.get("remade_sha256") and byp.get(e.get("remade_path")) == e["sha256"]):
            return False, f"{f} is not one path at one digest equal to the member's read of it"
    return True, ""


def check_member(rep: Report, fetch: dict, repo: dict, sub: dict, name: str, job: str | None) -> bool:
    x = repo["members"][name]
    w, prod, ref = x["writer"], x["product"], x["reference"]
    pw, d = sub["pw"], f"out-gpu-{name}"
    m = fetch["manifest"]
    # R-JOB
    jbad = []
    if job is None:
        jbad.append("not exactly one bound job")
    else:
        rows = [r for r in fetch["sacct"] if r[0].split(".")[0] == job]
        base = [r for r in rows if r[0] == job]
        if sub["pairs"].get(job) is None:
            jbad.append(f"job {job} is not a submitted pair")
        if len(base) != 1 or base[0][2:4] != ["COMPLETED", "0:0"]:
            jbad.append(f"job {job} sacct row is not one COMPLETED 0:0")
        if len(rows) < 2 or any(r[2:4] != ["COMPLETED", "0:0"] for r in rows):
            jbad.append(f"job {job} steps are not all COMPLETED 0:0")
    rep.add("R-JOB", name, not jbad, "; ".join(jbad) or f"job {job}")
    # R-STATUS
    body, why = _file(fetch, f"status/member-{POOL}-{name}.rc")
    rep.add("R-STATUS", name, body is not None and STATUS.fullmatch(body) is not None,
            why or ("" if STATUS.fullmatch(body or b"") else "not exactly rc=0 end=<UTC>"))
    # R-LOG
    body, why = _file(fetch, f"logs/member-{POOL}-{name}.log")
    lbad = [why] if why else []
    if body is not None:
        js = _json_lines(body)
        if any(j is None for j in js):
            lbad.append("a log line that starts with { is not strict JSON")
        js = [j for j in js if isinstance(j, dict)]
        res = [j for j in js if "rc" in j and "out" in j]
        ens = [j for j in js if f"ens_{w}" in j]
        rer = [j for j in js if set(j) == {"rerun", "n_checked"}]
        summ = [j for j in js if "census_files" in j]
        if len(res) != 1 or res[0].get("rc") != 0 or str(res[0].get("out")).rsplit("/", 1)[-1] != prod:
            lbad.append("not one writer result with rc 0 and out = the product")
        if ens != [{f"ens_{w}": "PASS", "writer_rc": 0, "complete": "1/1", "refused": None}]:
            lbad.append(f"not one ens_{w} PASS line (writer_rc 0, complete 1/1, refused null)")
        if rer != [{"rerun": "PASS", "n_checked": 1}]:
            lbad.append("not one rerun PASS line")
        s = summ[0] if len(summ) == 1 else {}
        if not (len(summ) == 1 and isinstance(s.get("census_files"), int) and s.get("member") == name
                and s.get("pool") == POOL and s.get("out") == f"{pw}/{d}" and s.get("rerun") == "PASS"
                and s.get("rerun_json") == f"{pw}/rerun-{POOL}-{name}.json" and s.get("rerun_rc") == 0
                and s.get("run_rc") == 0 and set(s) == {"census_files", "member", "pool", "out", "rerun",
                                                        "rerun_json", "rerun_rc", "run_rc"}):
            lbad.append("not one summary of this member, pool, out dir and rerun file with run_rc and rerun_rc 0")
    rep.add("R-LOG", name, not lbad, "; ".join(lbad))
    # R-MANIFEST
    stem_rx = rf"RUN-{w}" + (rf"-{re.escape(prod[:-4])}" if w in STEM_HAS_PRODUCT else "") + r"-([0-9]+)-([0-9]+)"
    under = sorted(r for r in m if r.startswith(d + "/"))
    stems = set()
    for r in under:
        g = re.fullmatch(rf"{re.escape(d)}/(?:ensemble-union/)?({stem_rx})\.(?:done|SHA256SUMS|json)", r)
        if g:
            stems.add((g.group(1), g.group(2)))
    stem = next(iter(stems))[0] if len(stems) == 1 else None
    sjob = next(iter(stems))[1] if len(stems) == 1 else None
    want = {f"{d}/{prod}", f"{d}/ensemble-union/{prod[:-4]}.union.npz"}
    if stem:
        want |= {f"{d}/{stem}.done", f"{d}/{stem}.SHA256SUMS", f"{d}/ensemble-union/{stem}.json"}
    mbad = []
    if stem is None:
        mbad.append(f"{len(stems)} run stems")
    elif sjob != job:
        mbad.append(f"the stem's job {sjob} is not the bound job {job}")
    if set(under) != want:
        mbad.append(f"out dir holds {sorted(set(under) - want)} extra, {sorted(want - set(under))} missing")
    for r in (f"rerun-{POOL}-{name}.json", f"manifest-{POOL}-{name}.tsv"):
        if r not in m:
            mbad.append(f"no {r}")
    rep.add("R-MANIFEST", name, not mbad, "; ".join(mbad) or stem)
    # R-RERUNFILE
    rr, why = _file(fetch, f"rerun-{POOL}-{name}.json")
    mf, why2 = _file(fetch, f"manifest-{POOL}-{name}.tsv")
    mok = mf == f"{prod}\t{ref['sha256']}\n".encode()
    doc = None
    if rr is not None:
        try:
            doc = strict_json(rr)
        except ValueError as exc:
            why = f"rerun is not strict JSON: {exc}"
    rep.add("R-RERUNFILE", name, isinstance(doc, dict) and mok,
            "; ".join(z for z in (why, why2, "" if mok else "the manifest is not <product>\\t<reference>") if z))
    # C-BIND
    pm = m.get(f"{d}/{prod}")
    ok, detail = cbind(doc, x, repo, pm)
    rep.add("C-BIND", name, ok, detail)
    # R-RUN .. R-PRODUCT: the run record
    run = None
    rec = f"{d}/ensemble-union/{stem}.json" if stem else None
    if rec is None or rec not in fetch["files"]:
        for c in ("R-RUN", "R-ARGV", "R-CODE", "R-PRODUCT"):
            rep.add(c, name, False, "run record not in the fetch" if rec else "no run stem")
        return ok
    body, why = _file(fetch, rec)
    if body is not None:
        try:
            run = strict_json(body)
        except ValueError as exc:
            why = f"run record is not strict JSON: {exc}"
    if not isinstance(run, dict):
        for c in ("R-RUN", "R-ARGV", "R-CODE", "R-PRODUCT"):
            rep.add(c, name, False, why or "the run record is not an object")
        return ok
    comp = run.get("complete") if isinstance(run.get("complete"), dict) else {}
    crow = [r for r in comp.get("rows") or () if isinstance(r, dict)]
    checks = {"schema": run.get("schema") == "ensemble-run/1", "verdict": run.get("verdict") == "PASS",
              "mode": run.get("mode") == "reproduction", "definition": run.get("definition") == "135",
              "writer": run.get("writer") == w, "class": run.get("class") == repo["t"].get("class_name"),
              "refused": "refused" in run and run.get("refused") is None, "writer_rc": run.get("writer_rc") == 0,
              "complete": comp.get("pass") is True and comp.get("n_expected") == comp.get("n_pass") == 1
              and len(crow) == 1 and crow[0].get("product") == prod and crow[0].get("pass") is True
              and comp.get("unexpected_products") == [],
              "job": run.get("slurm_job") == job}
    bad = [k for k, v in checks.items() if not v]
    rep.add("R-RUN", name, not bad, f"failed: {bad}" if bad else f"definition 135, job {job}")
    a = x["argv"]
    wargv = a[len(a) - a[::-1].index("--"):]
    want_argv = [f"{pw}/{d}" if t == "{OUT}" else t.replace("{OUT}/", f"{pw}/{d}/", 1) if t.startswith("{OUT}/")
                 else t for t in wargv]
    rep.add("R-ARGV", name, run.get("writer_argv") == want_argv,
            "" if run.get("writer_argv") == want_argv else "writer_argv is not the table's (PROVISIONAL form)")
    cs = run.get("code_sha256") if isinstance(run.get("code_sha256"), dict) else {}
    g = run.get("code_guard") if isinstance(run.get("code_guard"), dict) else {}
    grows = g.get("rows") if isinstance(g.get("rows"), list) else []
    sets = {json.dumps(r.get("files"), sort_keys=True) for r in grows if isinstance(r, dict)}
    cok = (bool(cs) and all(isinstance(v, str) and HEX64.fullmatch(v) for v in cs.values())
           and g.get("pass") is True and bool(grows) and len(sets) == 1
           and all(isinstance(r, dict) and r.get("pass") is True for r in grows))
    rep.add("R-CODE", name, cok, "" if cok else "code_sha256 or the code guard is not one passing file set "
            "(PROVISIONAL form)")
    side = [r for r in run.get("side_files") or () if isinstance(r, dict)]
    pok = len(side) == 1 and side[0].get("product") == prod and pm is not None \
        and side[0].get("product_sha256") == pm[0]
    rep.add("R-PRODUCT", name, pok, "" if pok else "the side row is not the product at its MANIFEST digest")
    return ok


def cbind(doc, x: dict, repo: dict, man_row) -> tuple[bool, str]:
    """C-BIND for one member's ensemble-rerun/1 (ENSEMBLE-DECLARATION.md §5; check_ms135_validation.cbind's form)."""
    prod, ref = x["product"], x["reference"]
    if not isinstance(doc, dict):
        return False, "no readable rerun-check"
    ms = doc.get("member_set")
    rows = doc.get("rows")
    r = rows[0] if isinstance(rows, list) and len(rows) == 1 and isinstance(rows[0], dict) else {}
    arrays = r.get("arrays")
    remade = r.get("remade_sha256")
    pok, pwhy = path_content_ok(r.get("path_content"), x["writer"], x.get("reads") or [])
    checks = {
        "schema": doc.get("schema") == "ensemble-rerun/1", "pass": doc.get("pass") is True,
        "n_checked": doc.get("n_checked") == 1,
        "member_set": ms == {"missing": [], "extra": []},
        "one row of the product": bool(r) and r.get("product") == prod, "row pass": r.get("pass") is True,
        "members_equal": r.get("members_equal") is True,
        "arrays": isinstance(arrays, dict) and bool(arrays) and all(v is True for v in arrays.values()),
        "meta": r.get("meta_equal_minus_per_run") is True and r.get("per_run_presence_differs") == [],
        "path_content": pok,
        "a3": r.get("a3") == {},
        "remade": isinstance(remade, str) and HEX64.fullmatch(remade) is not None and man_row is not None
        and remade == man_row[0],
        "saved": isinstance(ref.get("sha256"), str) and r.get("saved_sha256") == ref["sha256"]
        == repo["refs"].get(ref.get("staged")),
    }
    bad = [k for k, v in checks.items() if not v]
    return not bad, (f"failed: {bad}" + (f" ({pwhy})" if pwhy else "") if bad
                     else f"{prod} vs reference {ref['sha256'][:12]}")


def check(fetch_dir: Path, fetch_pin: str, submit_dir: Path, submit_pin: str, repo_root: Path) -> tuple[int, list]:
    try:
        raw = (fetch_dir / "s.out").read_bytes()
        rc_txt = (fetch_dir / "s-rc.txt").read_bytes()
        sraw = (submit_dir / "s.out").read_bytes()
    except OSError as exc:
        raise Refused(f"cannot read a receipt: {exc}") from exc
    if sha(raw) != fetch_pin:
        raise Refused(f"the fetch s.out is {sha(raw)}, not the pinned {fetch_pin}")
    if sha(sraw) != submit_pin:
        raise Refused(f"the submit s.out is {sha(sraw)}, not the pinned {submit_pin}")
    sub = parse_submit(sraw)
    repo = load_repo(repo_root, sub["table_sha"])
    fetch = parse_fetch(raw)
    rep = Report()
    head = [f"fetch {fetch_dir}/s.out sha256={sha(raw)} bytes={len(raw)}",
            f"submit {submit_dir}/s.out sha256={sha(sraw)} PW={sub['pw']} jobs={len(sub['pairs'])}",
            f"members {MEMBERS} sha256={repo['table_sha']} (= the submit's table line) members={len(repo['members'])}",
            f"references {REFS} sha256={sha((repo_root / REFS).read_bytes())} rows={len(repo['refs'])}"]
    jpairs = None
    if fetch["jobids"] is not None:
        jp = [ln.split(" ", 1) for ln in fetch["jobids"]]
        jpairs = {a[0]: a[1] for a in jp if len(a) == 2}
        if len(jpairs) != len(jp):
            jpairs = None
    fbad = []
    if rc_txt.strip() != b"0":
        fbad.append(f"rc file {rc_txt.strip()!r}")
    if fetch["end_rc"] != 0:
        fbad.append(f"end rc {fetch['end_rc']}")
    for k in ("errors", "skipped", "problems"):
        if fetch[k]:
            fbad.append(f"{len(fetch[k])} {k}: {fetch[k][:2]}")
    if fetch["pw"] != sub["pw"]:
        fbad.append(f"fetch PW {fetch['pw']} is not the submit's")
    if jpairs != sub["pairs"]:
        fbad.append("jobids.txt is not exactly the submit's EAV139-LOG pairs")
    rep.add("R-FETCH", "run", not fbad, "; ".join(fbad) or f"rc 0, {len(sub['pairs'])} jobs")
    # R-ROSTER and the member -> job map
    t, names = repo["t"], set(repo["members"])
    owners = {}
    for jid, jname, mems in fetch["bound"]:
        for mm in mems:
            owners.setdefault(mm, []).append(jid)
    bound_names = {mm.split(":", 1)[1] for mm in owners if mm.startswith(POOL + ":")}
    other_pool = sorted(mm for mm in owners if not mm.startswith(POOL + ":"))
    multi = sorted(mm for mm, js in owners.items() if len(js) != 1)
    csum = sum(c.get("n_members", 0) for c in (t.get("classes") or {}).values())
    bpairs = {jid: jname for jid, jname, _ in fetch["bound"]}
    rbad = []
    if csum != len(names) or len(t.get("members") or ()) != len(names):
        rbad.append(f"class counts sum {csum}, members {len(t.get('members') or ())}, distinct {len(names)}")
    if bound_names != names:
        rbad.append(f"bound members {len(bound_names)}: {len(names - bound_names)} missing, "
                    f"{len(bound_names - names)} not in the roster")
    if other_pool or multi:
        rbad.append(f"{len(other_pool)} members of another pool, {len(multi)} bound to more than one job")
    if bpairs != sub["pairs"] or len(bpairs) != len(fetch["bound"]) or \
            any(not JOB_RX.fullmatch(v) for v in bpairs.values()):
        rbad.append("the bound jobs are not exactly the submit's pairs, once each")
    rep.add("R-ROSTER", "run", not rbad, "; ".join(rbad) or f"{len(names)} members, {len(bpairs)} jobs")
    n_bind = 0
    for name in sorted(names):
        js = owners.get(f"{POOL}:{name}") or []
        n_bind += check_member(rep, fetch, repo, sub, name, js[0] if len(js) == 1 else None)
    class_ok = n_bind == len(names) and len(names) > 0
    out = head + rep.lines
    out.append(f"{'PASS' if class_ok else 'FAIL'} C-BIND-CLASS run : {n_bind}/{len(names)} roster members PASS C-BIND")
    verdict = class_ok and all(rep.ok["run"])
    n_pass = 0
    for name in sorted(names):
        v = all(rep.ok[name])
        n_pass += v
        verdict &= v
        out.append(f"MEMBER {name} {'PASS' if v else 'FAIL'} ({sum(rep.ok[name])}/{len(rep.ok[name])} criteria)")
    failed = {}
    for ln in rep.lines:
        if ln.startswith("FAIL "):
            c = ln.split(" ", 2)[1]
            failed[c] = failed.get(c, 0) + 1
    out.append("FAILED criteria: " + (", ".join(f"{k} {v}" for k, v in sorted(failed.items())) or "none"))
    out.append(f"VERDICT {'PASS' if verdict else 'FAIL'} ({n_pass}/{len(names)} members; R-FETCH, R-ROSTER, "
               f"C-BIND-CLASS)")
    return (0 if verdict else 1), out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="f0_preverdict.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--fetch", type=Path, required=True, help="the committed production fetch receipt directory")
    ap.add_argument("--expect-fetch-sha256", required=True)
    ap.add_argument("--submit", type=Path, required=True, help="the committed production submit receipt directory")
    ap.add_argument("--expect-submit-sha256", required=True)
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[8])
    o = ap.parse_args(argv)
    for pin in (o.expect_fetch_sha256, o.expect_submit_sha256):
        if not HEX64.fullmatch(pin):
            print(f"REFUSED a pin that is not 64 lowercase hex: {pin!r}")
            return 2
    try:
        rc, lines = check(o.fetch, o.expect_fetch_sha256, o.submit, o.expect_submit_sha256, o.repo)
    except Refused as exc:
        print(f"REFUSED {exc}")
        return 2
    print("\n".join(lines))
    return rc


if __name__ == "__main__":
    sys.exit(main())
