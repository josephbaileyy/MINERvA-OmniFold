#!/usr/bin/env python3
"""An INDEPENDENT check of the 135 model-spread run as the C-SAMECODE validation of model spread 139
(DIR-RULING-MS139-VALIDATION-1218 (1): the 135 rows serve as validations IF C-BIND PASS + a valid rerun-check, else
STOP; E08: this verdict and limitation-resolver's must agree). Written by tier3-design from LR's spec (the
model-spread-139 README and ``make_ms139.py``'s docstring at 15f1b5ef) and from the consumer on main
(``ens_capture.samecode_guard`` / ``validation_rerun``), without reading LR's ``validation()`` or its tests.

Input: the COMMITTED 135 submit fetch receipt directory (``s.out``, ``s-rc.txt``, as ``connect_ms.sh`` writes it) and
this repository checkout (the 135 class table, the pinned 135 release manifest, the six wrapper files that
``code_digests`` records). Nothing on NERSC is read; no npz is opened. Stdlib only.

Per validation attempt (``ms_genie_mec`` for the data rows, ``ms_closure_nuwro`` for the closures) it prints one
PASS or FAIL line per criterion:

* R-FETCH      the fetch's rc file is 0, ``s.out`` ends ``end=... rc=0``, no FETCH-ERROR line, it parses whole;
* R-MANIFEST   the MANIFEST lists exactly one done marker, SHA256SUMS and run record of the attempt (one stem),
               its product, ``rerun/<UTC>/<a>.json`` and ``rerun/<UTC>/<a>.manifest``;
* R-RUNFILE    the run record's FILE section: bytes hash to its header digest, which equals the MANIFEST row;
* R-RUN        ensemble-run/1, verdict PASS, reproduction, definition 135, writer pvl_unfold, the role, class
               ``model spread``, complete 1/1 for exactly the product, refused null, writer rc 0, the main job;
* R-ARGV       the writer argv is the 135 table's, with ``--out`` = PW/main/<a>/<product>;
* R-CODE       ``code_sha256`` is exactly the six files' sha256 at this checkout (the MS139 freeze), and the code
               guard passed with ONE producer file set, read from exactly the product;
* R-PRODUCT    the run record's one side row is the product, at the MANIFEST digest of main/<a>/<product>;
* R-RERUNFILE  ``rerun/<UTC>/<a>.json`` and ``rerun/<UTC>/<a>.manifest`` FILE sections match their MANIFEST rows,
               the fetch printed ``rerun <a> rc=0`` exactly once, and the
               manifest is exactly ``<product>\\t<table reference sha256>``;
* C-BIND       the rerun-check is a PASS ensemble-rerun/1 of exactly the product: member set empty, one row, every
               array and the members equal, meta equal minus PER_RUN, ``ratio_file`` path_content PASS at the
               table's ratio digest, a3 empty, remade = the product's digest, saved = the table reference = the
               release manifest's digest, and the product is a ``model spread`` product of that manifest.

* C-BIND-CLASS (once, for the run; DIR-RULING-MS135-CBIND-SCOPE-1218 put it IN the verdict): a PASS rerun of
               its product against its table reference for EVERY row the committed 135 table lists (six at
               25b09f27; the expected count and the table lines of each ``"attempt"`` are printed). A row the run
               did not produce is counted and FAILs it.

Then ``VALIDATION <a> PASS|FAIL`` per attempt and ``VERDICT PASS|FAIL``: both validations and C-BIND-CLASS.

    python3 -I -B check_ms135_validation.py --receipt <committed fetch receipt dir> [--repo <checkout>]

rc 0 VERDICT PASS, 1 VERDICT FAIL, 2 refused (unreadable input, a pin that does not hold).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from datetime import datetime
from pathlib import Path

PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024"
TABLE = f"{PKG}/ensemble-20261207/model-spread-b-20261211/tables/model-spread.json"
RELEASE = f"{PKG}/release-finegrid-20261207/RELEASE-MANIFEST.tsv"
RELEASE_SHA = "c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b"   # ens_capture.RELEASE_SHA
RELEASE_CONTENT = "fine-grid unfold"
CLASS = "model spread"
# code_digests' keys (ens_capture.code_digests + UNION_B_FILES + the pvl wrapper) -> the file at this checkout;
# the director's freeze list (hub freeze-ms139.tsv, 2026-12-18) names exactly these six
CODE = {"ens_capture.py": "nd-unfolding/ensemble/ens_capture.py",
        "ens_pvl_unfold.py": "nd-unfolding/ensemble/ens_pvl_unfold.py",
        "ensemble_common.py": "nd-unfolding/ensemble/ensemble_common.py",
        "ensemble_data.py": "nd-unfolding/ensemble/ensemble_data.py",
        "ess_capture.py": "nd-unfolding/ess_e/ess_capture.py",
        "evw5d.py": "nd-unfolding/evw5d/evw5d.py"}
PW = "/pscratch/sd/j/josephrb/ensemble-ms-20261212"          # the submit PW (model-spread-b README, Modes)
VALIDATIONS = {"ms_genie_mec": "data", "ms_closure_nuwro": "closure"}   # make_ms139.py docstring, The validation
WRITER = "pvl_unfold"
PATH_FIELDS = {"ratio_file"}                                   # ens_pvl_unfold.PATH_FIELDS; decl §5 C-BIND (ii)
HEX64 = re.compile(r"[0-9a-f]{64}")
FILE_HDR = re.compile(rb"== FILE (\S+) sha256=([0-9a-f]{64}) bytes=([0-9]+)")
MAN_HDR = b"== MANIFEST (every file under PW except the deploy)"
MAN_ROW = re.compile(rb"([0-9a-f]{64})\t([0-9]+)\t([^\t\n]+)")
END = re.compile(rb"end=\S+ rc=([0-9]+)")
# The rerun directory (fetch_ms.sh, DIR-RULING-MS135-E08-LAYOUT-1219): each fetch writes a NEW PW/rerun/<UTC>/ and
# prints "== RERUN-CHECK <UTC>" before it; each attempt's rerun-check prints "rerun <a> rc=<r>". The checker reads
# ONLY the directory that header names, never "the latest" directory in the MANIFEST: an earlier fetch's rerun
# directory is still under PW, and the MANIFEST lists it.
RERUN_HDR = re.compile(rb"== RERUN-CHECK(?: (\S*))?")
STAMP = re.compile(r"[0-9]{8}T[0-9]{6}Z")


def utc_stamp_ok(st: str) -> bool:
    """A ``YYYYMMDDTHHMMSSZ`` stamp that is also a real UTC time. The fixed-width regex runs first, then a strict
    datetime parse rejects impossible ones such as 20260230T190030Z, second 60 or hour 24 (ops #2406,
    test_impossible_utc_date_fails)."""
    if not STAMP.fullmatch(st):
        return False
    try:
        datetime.strptime(st, "%Y%m%dT%H%M%SZ")
    except ValueError:
        return False
    return True
RERUN_RC = re.compile(rb"rerun (\S+) rc=([0-9]+)")


class Refused(Exception):
    """An input this checker cannot read faithfully: rc 2, no verdict."""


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
    """``s.out`` -> {"files": {abs path: (header sha, bytes)}, "manifest": {rel: (sha, size)}, "errors": [...],
    "end_rc": int|None, "main_job": str|None, "problems": [...]}. A FILE section is read by its byte count, so its
    content may hold any byte; outside FILE content the text is read line by line."""
    out = {"files": {}, "manifest": {}, "errors": [], "end_rc": None, "main_job": None, "problems": [],
           "rerun_stamps": [], "rerun_rc": {}}
    pos, n, in_man = 0, len(raw), False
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
        m = FILE_HDR.fullmatch(line)
        if m and not in_man:
            path, digest, size = m.group(1).decode(), m.group(2).decode(), int(m.group(3))
            body = raw[pos:pos + size]
            if len(body) != size or raw[pos + size:pos + size + 1] != b"\n":
                out["problems"].append(f"FILE {path}: the section is not {size} bytes and a newline")
                break
            if path in out["files"]:
                out["problems"].append(f"FILE {path} printed twice")
            out["files"][path] = (digest, body)
            pos += size + 1
            continue
        if line.startswith(b"FETCH-ERROR"):
            out["errors"].append(line.decode("utf-8", "replace"))
            continue
        e = END.fullmatch(line)
        if e:
            out["end_rc"] = int(e.group(1))
            continue
        if line == MAN_HDR:
            if in_man:
                out["problems"].append("two MANIFEST headers")
            in_man = True
            continue
        if in_man:
            r = MAN_ROW.fullmatch(line)
            if not r:
                out["problems"].append(f"a MANIFEST line that is not <sha>\\t<size>\\t<path>: {line[:80]!r}")
                continue
            rel = r.group(3).decode()
            if rel in out["manifest"]:
                out["problems"].append(f"MANIFEST lists {rel} twice")
            out["manifest"][rel] = (r.group(1).decode(), int(r.group(2)))
            continue
        rh = RERUN_HDR.fullmatch(line)
        if rh:
            st = (rh.group(1) or b"").decode("utf-8", "replace")
            if not utc_stamp_ok(st):
                out["problems"].append(f"a RERUN-CHECK header without a UTC stamp: {line[:80]!r}")
            out["rerun_stamps"].append(st)
            if len(out["rerun_stamps"]) == 2:
                out["problems"].append("two RERUN-CHECK headers")
            continue
        rr = RERUN_RC.fullmatch(line)
        if rr:
            out["rerun_rc"].setdefault(rr.group(1).decode("utf-8", "replace"), []).append(int(rr.group(2)))
            continue
        j = re.fullmatch(rb"main job ([0-9]+)", line)
        if j:
            out["main_job"] = j.group(1).decode()
    if not in_man:
        out["problems"].append("no MANIFEST section")
    if out["end_rc"] is None:
        out["problems"].append("no end line")
    return out


def load_repo(repo: Path, release_sha: str = RELEASE_SHA) -> dict:
    """The table rows by attempt, the release manifest's model-spread products and digests, the code digests."""
    try:
        table = strict_json((repo / TABLE).read_bytes())
        rel_raw = (repo / RELEASE).read_bytes()
        code = {k: sha((repo / p).read_bytes()) for k, p in CODE.items()}
    except (OSError, ValueError) as exc:
        raise Refused(f"cannot read the repository inputs: {exc}") from exc
    if sha(rel_raw) != release_sha:
        raise Refused(f"{RELEASE} is not the pinned release manifest {release_sha}")
    saved, classes = {}, {}
    for row in csv.DictReader(io.StringIO(rel_raw.decode()), delimiter="\t"):
        if row.get("content") == RELEASE_CONTENT:
            if saved.get(row["file_name"], row["sha256"]) != row["sha256"]:
                raise Refused(f"the release manifest names {row['file_name']} at two digests")
            saved[row["file_name"]] = row["sha256"]
            classes.setdefault(row["file_name"], set()).add(row["ensemble"])
    rows, lines = {}, {}
    for k, text in enumerate((repo / TABLE).read_text().splitlines(), 1):
        mm = re.fullmatch(r'\s*"attempt": "([^"]+)",?', text)
        if mm:
            lines[mm.group(1)] = k
    for a in table.get("attempts") or ():
        cmd = a["cmd"]
        wargv = cmd[cmd.index("--") + 1:]
        rows[a["attempt"]] = {"product": a["product"], "ref": a["reference_tape"]["sha256"], "argv": wargv,
                              "role": "closure" if "--closure" in wargv else "data",
                              "ratio_sha": wargv[wargv.index("--expect-ratio-sha256") + 1], "klass": a.get("class")}
    if not rows or len(rows) != len(table["attempts"]) or any(x not in rows for x in VALIDATIONS) \
            or set(lines) != set(rows):
        raise Refused(f"the 135 table's {len(rows)} attempts are not distinct, lack a validation attempt, or are "
                      "not each on one '\"attempt\"' line")
    return {"rows": rows, "saved": saved, "classes": classes, "code": code, "lines": lines}


class Report:
    def __init__(self):
        self.lines, self.ok = [], {}

    def add(self, crit: str, attempt: str, ok: bool, detail: str = "") -> bool:
        self.lines.append(f"{'PASS' if ok else 'FAIL'} {crit} {attempt}" + (f" : {detail}" if detail else ""))
        self.ok.setdefault(attempt, []).append(ok)
        return ok


def _file(fetch: dict, rel: str):
    """The FILE section of PW/rel and whether its bytes, header and MANIFEST row agree."""
    hit = fetch["files"].get(f"{PW}/{rel}")
    man = fetch["manifest"].get(rel)
    if hit is None:
        return None, f"no FILE section for {rel}"
    digest, body = hit
    if sha(body) != digest:
        return None, f"{rel}: FILE bytes do not hash to the header digest"
    if man is None or man != (digest, len(body)):
        return None, f"{rel}: FILE digest/size is not the MANIFEST row {man}"
    return body, ""


def rerun_dir(fetch: dict) -> str | None:
    """``rerun/<UTC>`` for the ONE stamped RERUN-CHECK header of this fetch, else None (no rerun evidence)."""
    st = fetch["rerun_stamps"]
    return f"rerun/{st[0]}" if len(st) == 1 and utc_stamp_ok(st[0]) else None


def _rerun_rel(fetch: dict, a: str, ext: str) -> str:
    rd = rerun_dir(fetch)
    return f"{rd}/{a}.{ext}" if rd else f"rerun/<no single stamped RERUN-CHECK>/{a}.{ext}"


def _one(manifest: dict, pattern: str) -> list[str]:
    rx = re.compile(pattern)
    return sorted(r for r in manifest if rx.fullmatch(r))


def check_attempt(rep: Report, fetch: dict, repo: dict, a: str, role: str, *, pw: str = PW,
                  attempt_dir: str | None = None) -> None:
    """All criteria for one validation attempt. ``attempt_dir`` and ``pw`` exist for the real-format test
    (final-members' m7g ran ms_genie_mec's argv under another attempt name and PW); the CLI never sets them."""
    d = attempt_dir or a
    row = repo["rows"][a]
    prod = row["product"]
    stem_rx = rf"main/{re.escape(d)}/RUN-{WRITER}-{re.escape(prod[:-len('.npz')])}-([0-9]+)-([0-9]+)"
    m = fetch["manifest"]
    dones = _one(m, stem_rx + r"\.done")
    sums = _one(m, stem_rx + r"\.SHA256SUMS")
    recs = _one(m, rf"main/{re.escape(d)}/ensemble-union/RUN-{WRITER}-{re.escape(prod[:-4])}-([0-9]+)-([0-9]+)\.json")
    stems = {x.rsplit(".", 1)[0].rsplit("/", 1)[-1] for x in dones + sums + recs}
    need = [f"main/{d}/{prod}"] + ([_rerun_rel(fetch, a, "json"), _rerun_rel(fetch, a, "manifest")]
                                   if attempt_dir is None else [])
    missing = [x for x in need if x not in m]
    ok = len(dones) == len(sums) == len(recs) == 1 and len(stems) == 1 and not missing
    rep.add("R-MANIFEST", a, ok, f"done {len(dones)}, sums {len(sums)}, record {len(recs)}, stems {len(stems)}"
            + (f", missing {missing}" if missing else ""))
    run = None
    if recs:
        body, why = _file(fetch, recs[0]) if pw == PW else _file_pw(fetch, recs[0], pw)
        if body is not None:
            try:
                run = strict_json(body)
            except ValueError as exc:
                why = f"run record is not strict JSON: {exc}"
        rep.add("R-RUNFILE", a, run is not None and isinstance(run, dict), why or recs[0])
    else:
        rep.add("R-RUNFILE", a, False, "no run record in the MANIFEST")
    if not isinstance(run, dict):
        for c in ("R-RUN", "R-ARGV", "R-CODE", "R-PRODUCT"):
            rep.add(c, a, False, "no readable run record")
        run = {}
    else:
        job = re.fullmatch(r".*-([0-9]+)-[0-9]+\.json", recs[0]).group(1)
        comp = run.get("complete") if isinstance(run.get("complete"), dict) else {}
        crow = [r for r in comp.get("rows") or () if isinstance(r, dict)]
        checks = {"schema": run.get("schema") == "ensemble-run/1", "verdict": run.get("verdict") == "PASS",
                  "mode": run.get("mode") == "reproduction", "definition": run.get("definition") == "135",
                  "writer": run.get("writer") == WRITER, "role": run.get("role") == role == row["role"],
                  "class": run.get("class") == CLASS, "refused": run.get("refused", 0) is None,
                  "writer_rc": run.get("writer_rc") == 0,
                  "complete": comp.get("pass") is True and comp.get("n_expected") == comp.get("n_pass") == 1
                  and len(crow) == 1 and crow[0].get("product") == prod and crow[0].get("pass") is True
                  and comp.get("unexpected_products") == [],
                  "job": run.get("slurm_job") == job == fetch["main_job"]}
        bad = [k for k, v in checks.items() if not v]
        rep.add("R-RUN", a, not bad, f"failed: {bad}" if bad else f"job {job}")
        want = [f"{pw}/main/{d}/{prod}" if x == f"{{OUT}}/{prod}" else x for x in row["argv"]]
        rep.add("R-ARGV", a, run.get("writer_argv") == want,
                "" if run.get("writer_argv") == want else "writer_argv differs from the 135 table's")
        cs = run.get("code_sha256") if isinstance(run.get("code_sha256"), dict) else {}
        differ = sorted(k for k in set(cs) | set(repo["code"]) if cs.get(k) != repo["code"].get(k))
        g = run.get("code_guard") if isinstance(run.get("code_guard"), dict) else {}
        grows = g.get("rows") if isinstance(g.get("rows"), list) else []
        sets = {json.dumps(r.get("files"), sort_keys=True) for r in grows if isinstance(r, dict)}
        files = json.loads(next(iter(sets))) if len(sets) == 1 else None
        refs = [r.get("reference") for r in grows if isinstance(r, dict)]
        gok = (g.get("pass") is True and grows and all(isinstance(r, dict) and r.get("pass") is True for r in grows)
               and isinstance(files, dict) and files and all(HEX64.fullmatch(str(v)) for v in files.values())
               and refs == [prod])
        rep.add("R-CODE", a, not differ and bool(gok),
                (f"code_sha256 differs from the checkout at {differ}" if differ else "")
                + ("" if gok else ("; " if differ else "") + "code guard not one passing file set read from the product"))
        side = [r for r in run.get("side_files") or () if isinstance(r, dict)]
        pm = m.get(f"main/{d}/{prod}")
        pok = len(side) == 1 and side[0].get("product") == prod and pm is not None \
            and side[0].get("product_sha256") == pm[0]
        rep.add("R-PRODUCT", a, pok, "" if pok else "the side row is not the product at its MANIFEST digest")
    if attempt_dir is not None:
        return
    rr, why = _file(fetch, _rerun_rel(fetch, a, "json"))
    mf, why2 = _file(fetch, _rerun_rel(fetch, a, "manifest"))
    mok = mf == f"{prod}\t{row['ref']}\n".encode()
    rcs = fetch["rerun_rc"].get(a, [])
    why3 = "" if rcs == [0] else f"the fetch printed 'rerun {a} rc=' {rcs}, not [0]"
    doc = None
    if rr is not None:
        try:
            doc = strict_json(rr)
        except ValueError as exc:
            why = f"rerun is not strict JSON: {exc}"
    rep.add("R-RERUNFILE", a, isinstance(doc, dict) and mok and not why3,
            "; ".join(x for x in (why, why2, "" if mok else "rerun manifest is not <product>\\t<table reference>",
                                  why3) if x) or _rerun_rel(fetch, a, "json"))
    rep.add("C-BIND", a, *cbind(doc, row, repo, (run.get("side_files") or [{}])[0].get("product_sha256")
                                if isinstance(run, dict) and run.get("side_files") else None, m.get(f"main/{a}/{prod}")))


def _file_pw(fetch, rel, pw):
    hit = fetch["files"].get(f"{pw}/{rel}")
    man = fetch["manifest"].get(rel)
    if hit is None:
        return None, f"no FILE section for {rel}"
    if sha(hit[1]) != hit[0] or man != (hit[0], len(hit[1])):
        return None, f"{rel}: FILE bytes, header and MANIFEST disagree"
    return hit[1], ""


def cbind(doc, row: dict, repo: dict, product_sha: str | None, man_row) -> tuple[bool, str]:
    """C-BIND for one attempt's ensemble-rerun/1 (decl §5; ens_capture.validation_rerun's conditions)."""
    prod = row["product"]
    if not isinstance(doc, dict):
        return False, "no readable rerun-check"
    ms = doc.get("member_set")
    rows = doc.get("rows")
    r = rows[0] if isinstance(rows, list) and len(rows) == 1 and isinstance(rows[0], dict) else {}
    arrays = r.get("arrays")
    pc = r.get("path_content")
    pcr = pc.get("ratio_file") if isinstance(pc, dict) else None
    remade = r.get("remade_sha256")
    checks = {
        "schema": doc.get("schema") == "ensemble-rerun/1", "pass": doc.get("pass") is True,
        "n_checked": doc.get("n_checked") == 1,
        "member_set": isinstance(ms, dict) and ms.get("missing") == [] and ms.get("extra") == [],
        "one row of the product": bool(r) and r.get("product") == prod, "row pass": r.get("pass") is True,
        "members_equal": r.get("members_equal") is True,
        "arrays": isinstance(arrays, dict) and bool(arrays) and all(v is True for v in arrays.values()),
        "meta": r.get("meta_equal_minus_per_run") is True and r.get("per_run_presence_differs") == [],
        "path_content": isinstance(pc, dict) and set(pc) == PATH_FIELDS and isinstance(pcr, dict)
        and pcr.get("pass") is True and pcr.get("sha256") == pcr.get("remade_sha256") == row["ratio_sha"],
        "a3": r.get("a3") == {},
        "remade": isinstance(remade, str) and HEX64.fullmatch(remade) is not None and remade == product_sha
        and man_row is not None and remade == man_row[0],
        "saved": r.get("saved_sha256") == row["ref"] == repo["saved"].get(prod),
        "release class": CLASS in repo["classes"].get(prod, ()),
    }
    bad = [k for k, v in checks.items() if not v]
    return not bad, (f"failed: {bad}" if bad else f"{prod} vs reference {row['ref'][:12]}")


def class_cbind(fetch: dict, repo: dict) -> tuple[int, list[str]]:
    """The rerun PASS of every 135 row (C-BIND-CLASS; reported beside, not in, the verdict)."""
    lines, n = [], 0
    for a, row in sorted(repo["rows"].items()):
        rr, why = _file(fetch, _rerun_rel(fetch, a, "json"))
        if fetch["rerun_rc"].get(a, []) != [0]:
            rr, why = None, f"the fetch printed 'rerun {a} rc=' {fetch['rerun_rc'].get(a, [])}, not [0]"
        ok = False
        if rr is not None:
            try:
                doc = strict_json(rr)
            except ValueError as exc:
                doc, why = None, str(exc)
            if isinstance(doc, dict):
                rows = doc.get("rows") or [{}]
                r = rows[0] if isinstance(rows[0], dict) else {}
                pm = fetch["manifest"].get(f"main/{a}/{row['product']}")
                ok = (doc.get("schema") == "ensemble-rerun/1" and doc.get("pass") is True and len(rows) == 1
                      and doc.get("member_set") == {"missing": [], "extra": []} and r.get("pass") is True
                      and r.get("product") == row["product"] and r.get("saved_sha256") == row["ref"]
                      and pm is not None and r.get("remade_sha256") == pm[0])
                why = why or ("" if ok else "not a PASS rerun of the product against its reference")
        n += ok
        lines.append(f"  {'PASS' if ok else 'FAIL'} rerun {a}" + (f" : {why}" if why else ""))
    return n, lines


def check(receipt: Path, repo_root: Path, release_sha: str = RELEASE_SHA) -> tuple[int, list[str]]:
    try:
        raw = (receipt / "s.out").read_bytes()
        rc_txt = (receipt / "s-rc.txt").read_bytes()
    except OSError as exc:
        raise Refused(f"cannot read the receipt: {exc}") from exc
    repo = load_repo(repo_root, release_sha)
    fetch = parse_fetch(raw)
    rep = Report()
    head = [f"receipt {receipt} s.out sha256={sha(raw)} bytes={len(raw)}",
            f"repo {repo_root} table sha256={sha((repo_root / TABLE).read_bytes())} release sha256={release_sha}",
            "code " + " ".join(f"{k}={v[:12]}" for k, v in sorted(repo["code"].items()))]
    fok = rc_txt.strip() == b"0" and fetch["end_rc"] == 0 and not fetch["errors"] and not fetch["problems"] \
        and fetch["main_job"] is not None
    fdetail = f"rc file {rc_txt.strip()!r}, end rc {fetch['end_rc']}, FETCH-ERROR {len(fetch['errors'])}, " \
              f"main job {fetch['main_job']}" + (f", problems {fetch['problems'][:3]}" if fetch["problems"] else "")
    for a, role in VALIDATIONS.items():
        rep.add("R-FETCH", a, fok, fdetail)
        check_attempt(rep, fetch, repo, a, role)
    n, lines = class_cbind(fetch, repo)
    want = len(repo["rows"])
    made = sum(1 for a, row in repo["rows"].items() if f"main/{a}/{row['product']}" in fetch["manifest"])
    cite = ", ".join(f"{a}:{repo['lines'][a]}" for a in sorted(repo["rows"], key=repo["lines"].get))
    class_ok = n == want          # a row the run did not produce has no main-pass product, so it is not in n
    out = head + rep.lines
    out.append(f"{'PASS' if class_ok else 'FAIL'} C-BIND-CLASS run : {n}/{want} rows PASS; the run produced "
               f"{made}/{want}; expected count from {TABLE} lines {cite}")
    out += lines
    verdict = class_ok
    for a in VALIDATIONS:
        v = all(rep.ok[a])
        verdict &= v
        out.append(f"VALIDATION {a} {'PASS' if v else 'FAIL'} ({sum(rep.ok[a])}/{len(rep.ok[a])} criteria)")
    out.append(f"VERDICT {'PASS' if verdict else 'FAIL'} (both validations and C-BIND-CLASS)")
    return (0 if verdict else 1), out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="check_ms135_validation.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--receipt", type=Path, required=True, help="the committed 135 submit fetch receipt directory")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[7])
    o = ap.parse_args(argv)
    try:
        rc, lines = check(o.receipt, o.repo)
    except Refused as exc:
        print(f"REFUSED {exc}")
        return 2
    print("\n".join(lines))
    return rc


if __name__ == "__main__":
    sys.exit(main())
