#!/usr/bin/env python3
"""tier3-design's INDEPENDENT check of the MS139 submit records, the "tier3 checker" of DIR-GO-MS139-SUBMIT-20261220.
The director's 2026-12-20T11:56Z ruling: "the tier3 checker IS required... tier3-design runs it on the committed
records".

What it reads, all committed (nothing on NERSC, no npz opened, stdlib only):
- the 139 submit receipt dir (``s.out.txt``, ``s-rc.txt``), for the job ids the submit registered;
- the 139 fetch receipt dir (``s.out.txt``, ``s-rc.txt``);
- a repository tree at the records' commit, with:
  - the 139 table and roster;
  - ``validation-135.txt`` and the 135 fetch receipt it names;
  - the six frozen wrapper files.

It reuses ONE function from tier3's MS135 checker: ``parse_fetch``, the byte-count s.out parser (it is tested there:
61 tests, merged in #2392). It runs that checker whole on the 135 receipt for C-SAMECODE (S-VALID). It was written
from:
- the data contracts it reads: the ensemble-run/1, ensemble-pilot-run/1 and c-repeat records as printed, and the 139
  table;
- the model-spread-139 README.
It was written without reading limitation-resolver's verdict, its check_*_f.py, or make_ms139.py's code.

Criteria. One PASS or FAIL line each, per attempt where it applies:
* S-FETCH   both receipts' rc files read 0. The fetch s.out parses whole, ends ``end=... rc=0`` and has no
            FETCH-ERROR. Its header names ``main job`` and ``repeat job``, and these equal the submit's
            ``SUBMITTED mode=submit main=<m> repeat=<r>``.
* S-SACCT   the two jobs are enspilotn_main and enspilotn_repeat, COMPLETED 0:0, and every step is COMPLETED 0:0.
            Each job has one step per table attempt, by name. A make-table step is counted and printed (main: 1).
            The two jobs ran on different nodes.
* S-ROW     per attempt and pass (main, repeat):
            - one run record, one done marker and one SHA256SUMS under <pass>/<a>/, with the run record's FILE
              bytes at its header digest and at the MANIFEST row;
            - ensemble-run/1, verdict PASS, definition 139, mode reference-free, class model spread, writer
              pvl_unfold, writer rc 0, refused null, slurm_job = that pass's job, complete 1/1 for the table's
              product;
            - writer argv = the table's writer part with {OUT} = PW/<pass>/<a>;
            - the inputs and the input-manifest and roster digests are the table's --expect values;
            - the one side row's product and side digests are the MANIFEST rows;
            - code_sha256 = the six frozen files at the repo tree, and the code guard passed;
            - validation and code_guard.rerun are the table's --validation / --validation-rerun pairs.
* S-VALID   (C-SAMECODE) every validation done marker and rerun file the rows pin is in the 135 receipt's
            MANIFEST at that digest. tier3's MS135 checker run whole on that receipt gives VERDICT PASS (rc 0).
* S-REPEAT  per attempt: the union npz MANIFEST digests of main and repeat are equal (bitwise). c-repeat.json
            passes for exactly the table's attempts: the jobs are (main, repeat), the nodes differ, its bitwise pair
            equals the MANIFEST digest, members equal, and meta equal minus PER_RUN.
* S-PILOT   main and repeat pilot-run.json: ensemble-pilot-run/1, pass_all true, slurm_job = the pass's job, and
            its tables are exactly the 139 table and the make-table carrier (carrier-members.json), each under
            PW/deploy/wrapper/ and at its digest in the repo tree.

Then ``VERDICT PASS|FAIL``.

    python3 -I -B check_ms139_submit.py --submit <dir> --fetch <dir> --repo <tree>

rc 0 VERDICT PASS, 1 VERDICT FAIL, 2 refused (an unreadable input).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ms135-validation-check-20261218"))
import check_ms135_validation as C135  # noqa: E402

E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
TABLE = f"{E}/model-spread-139-20261218/tables/model-spread-139.json"
CARRIER = f"{E}/model-spread-139-20261218/tables/carrier-members.json"   # the make-table carrier table
VALIDATION_135 = f"{E}/model-spread-139-20261218/validation-135.txt"
PW = "/pscratch/sd/j/josephrb/ensemble-ms139-20261218"          # README, Commands: the submit work dir
PW135 = "/pscratch/sd/j/josephrb/ensemble-ms-20261212"          # README, Commands: the 135 run's PW
JOBNAMES = {"main": "enspilotn_main", "repeat": "enspilotn_repeat"}   # README, Commands
CODE = C135.CODE                                                # the six frozen files (the MS139 freeze)
CHECK135 = HERE.parent / "ms135-validation-check-20261218" / "check_ms135_validation.py"
SACCT_HDR = "JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES"


class Refused(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def read(p: Path) -> bytes:
    try:
        return p.read_bytes()
    except OSError as e:
        raise Refused(f"cannot read {p}: {e}")


def text_lines(raw: bytes) -> list[str]:
    """the s.out lines OUTSIDE FILE sections, in order (FILE bodies are skipped by their byte count)"""
    out, pos = [], 0
    while pos < len(raw):
        nl = raw.find(b"\n", pos)
        if nl < 0:
            break
        line = raw[pos:nl]
        pos = nl + 1
        m = C135.FILE_HDR.fullmatch(line)
        if m:
            pos += int(m.group(3)) + 1
            continue
        out.append(line.decode("utf-8", "replace"))
    return out


class Report:
    def __init__(self):
        self.lines, self.ok = [], True

    def put(self, crit: str, who: str, ok: bool, why: str = ""):
        self.ok &= bool(ok)
        self.lines.append(f"{'PASS' if ok else 'FAIL'} {crit} {who}" + (f" : {why}" if why else ""))


def load_table(repo: Path) -> tuple[dict, bytes]:
    raw = read(repo / TABLE)
    try:
        t = C135.strict_json(raw)
    except ValueError as e:
        raise Refused(f"table: {e}")
    return t, raw


def opt(cmd: list[str], flag: str) -> str | None:
    head = cmd[:cmd.index("--")] if "--" in cmd else cmd
    return head[head.index(flag) + 1] if flag in head and head.index(flag) + 1 < len(head) else None


def writer_part(cmd: list[str]) -> list[str]:
    return cmd[cmd.index("--") + 1:] if "--" in cmd else []


def product_of(cmd: list[str]) -> str | None:
    w = writer_part(cmd)
    if "--out" not in w:
        return None
    return w[w.index("--out") + 1].rsplit("/", 1)[-1]


def expected_inputs(cmd: list[str]) -> dict:
    """{path: sha} from the writer part's --ratio/--npz/--bkg with their --expect-*-sha256"""
    w, out = writer_part(cmd), {}
    for k in ("ratio", "npz", "bkg"):
        if f"--{k}" in w and f"--expect-{k}-sha256" in w:
            out[w[w.index(f"--{k}") + 1]] = w[w.index(f"--expect-{k}-sha256") + 1]
    return out


def sacct_rows(lines: list[str]) -> dict:
    """{jobid: [rows]} from the '== sacct' section"""
    try:
        i = next(k for k, l in enumerate(lines) if l.startswith("== sacct "))
    except StopIteration:
        return {}
    rows = {}
    if i + 1 >= len(lines) or lines[i + 1] != SACCT_HDR:
        return {}
    for l in lines[i + 2:]:
        if l.startswith("== ") or "|" not in l:
            break
        f = l.split("|")
        if len(f) != 10:
            break
        rows.setdefault(f[0].split(".")[0], []).append(f)
    return rows


def check(submit: Path, fetch_dir: Path, repo: Path) -> tuple[int, list[str]]:
    rep = Report()
    t, traw = load_table(repo)
    attempts = {a["attempt"]: a for a in t.get("attempts", [])}
    if len(attempts) != 6 or set(t.get("classes", {}).values()) != {"model spread"}:
        raise Refused("the 139 table does not hold 6 model-spread attempts")
    sraw, fraw = read(submit / "s.out.txt"), read(fetch_dir / "s.out.txt")
    rep.lines.append(f"submit s.out sha256={sha(sraw)} bytes={len(sraw)}")
    rep.lines.append(f"fetch s.out sha256={sha(fraw)} bytes={len(fraw)}")
    rep.lines.append(f"table sha256={sha(traw)} attempts={','.join(attempts)}")

    # S-FETCH
    sub = re.findall(r"^SUBMITTED mode=submit main=([0-9]+) repeat=([0-9]+)$", sraw.decode("utf-8", "replace"), re.M)
    fetch = C135.parse_fetch(fraw)
    lines = text_lines(fraw)
    head = []
    for l in lines:
        if l.startswith("== "):
            break
        head.append(l)
    mj = [m for l in head for m in re.findall(r"^main job ([0-9]+)$", l)]
    rj = [m for l in head for m in re.findall(r"^repeat job ([0-9]+)$", l)]
    src = read(submit / "s-rc.txt").strip()
    frc = read(fetch_dir / "s-rc.txt").strip()
    ok = (src == b"0" and frc == b"0" and not fetch["problems"] and not fetch["errors"] and fetch["end_rc"] == 0
          and len(sub) == 1 and len(mj) == 1 and len(rj) == 1 and (mj[0], rj[0]) == sub[0])
    jobs = {"main": mj[0] if mj else None, "repeat": rj[0] if rj else None}
    rep.put("S-FETCH", "run", ok, f"rc files {src!r}/{frc!r}, end rc {fetch['end_rc']}, problems "
            f"{len(fetch['problems'])}, FETCH-ERROR {len(fetch['errors'])}, submit {sub}, header main {mj} repeat {rj}")

    # S-SACCT
    sac = sacct_rows(lines)
    nodes = {}
    for p in ("main", "repeat"):
        rows = sac.get(jobs[p] or "", [])
        top = [r for r in rows if r[0] == jobs[p]]
        steps = [r for r in rows if r[0] != jobs[p]]
        named = [r[1] for r in steps if r[1] not in ("batch", "extern")]
        bad = [r[0] for r in rows if r[2] != "COMPLETED" or r[3] != "0:0"]
        nodes[p] = top[0][7] if len(top) == 1 else None
        att_ok = sorted(n for n in named if n != "make-table") == sorted(attempts)
        ok = len(top) == 1 and top[0][1] == JOBNAMES[p] and not bad and att_ok
        rep.put("S-SACCT", p, ok, f"job {jobs[p]} {top[0][1] if top else '-'}, rows {len(rows)}, not COMPLETED 0:0 "
                f"{bad}, attempt steps {len(named) - named.count('make-table')}/6, make-table steps "
                f"{named.count('make-table')}, node {nodes[p]}")
    rep.put("S-SACCT", "nodes", bool(nodes["main"]) and nodes["main"] != nodes["repeat"],
            f"main {nodes['main']} repeat {nodes['repeat']}")

    # S-ROW
    code_now = {k: sha(read(repo / v)) for k, v in CODE.items()}
    man = fetch["manifest"]
    pins = {}
    for a, row in attempts.items():
        cmd = row["cmd"]
        prod = product_of(cmd)
        for p in ("main", "repeat"):
            why = []
            recs = [r for r in man if re.fullmatch(rf"{p}/{re.escape(a)}/ensemble-union/RUN-[^/]+\.json", r)]
            dones = [r for r in man if re.fullmatch(rf"{p}/{re.escape(a)}/RUN-[^/]+\.done", r)]
            sums = [r for r in man if re.fullmatch(rf"{p}/{re.escape(a)}/RUN-[^/]+\.SHA256SUMS", r)]
            if (len(recs), len(dones), len(sums)) != (1, 1, 1):
                rep.put("S-ROW", f"{p} {a}", False, f"records {len(recs)}, done {len(dones)}, sums {len(sums)}")
                continue
            rel = recs[0]
            stem = rel.rsplit("/", 1)[1][:-len(".json")]
            if dones[0].rsplit("/", 1)[1] != stem + ".done" or sums[0].rsplit("/", 1)[1] != stem + ".SHA256SUMS":
                why.append("done/SHA256SUMS stems differ from the run record's")
            got = fetch["files"].get(f"{PW}/{rel}")
            if got is None:
                rep.put("S-ROW", f"{p} {a}", False, f"{rel} not printed")
                continue
            hdr, body = got
            if not (sha(body) == hdr == man[rel][0] and len(body) == man[rel][1]):
                why.append("run record bytes/header/MANIFEST disagree")
            try:
                d = C135.strict_json(body)
            except ValueError as e:
                rep.put("S-ROW", f"{p} {a}", False, f"run record JSON: {e}")
                continue
            want = {"schema": "ensemble-run/1", "verdict": "PASS", "definition": "139", "mode": "reference-free",
                    "class": "model spread", "writer": "pvl_unfold", "writer_rc": 0, "refused": None,
                    "slurm_job": jobs[p]}
            for k, v in want.items():
                if d.get(k) != v:
                    why.append(f"{k}={d.get(k)!r}")
            cp = d.get("complete") or {}
            crow = cp.get("rows") or []
            if not (cp.get("pass") is True and cp.get("n_expected") == 1 and cp.get("n_pass") == 1 and len(crow) == 1
                    and crow[0].get("product") == prod and crow[0].get("pass") is True
                    and cp.get("unexpected_products") == []):
                why.append("complete is not 1/1 for the table's product")
            argv = [x.replace("{OUT}", f"{PW}/{p}/{a}") for x in writer_part(cmd)]
            if d.get("writer_argv") != argv:
                why.append("writer argv differs from the table's")
            if d.get("inputs") != expected_inputs(cmd):
                why.append("inputs differ from the table's --expect values")
            if d.get("input_manifest_sha256") != opt(cmd, "--expect-input-manifest-sha256"):
                why.append("input manifest digest")
            if d.get("roster_sha256") != opt(cmd, "--expect-roster-sha256"):
                why.append("roster digest")
            side = d.get("side_files") or []
            if len(side) != 1:
                why.append(f"side rows {len(side)}")
            else:
                s0 = side[0]
                pr = man.get(f"{p}/{a}/{prod}")
                sr = man.get(f"{p}/{a}/ensemble-union/{s0.get('side')}")
                if s0.get("product") != prod or not pr or s0.get("product_sha256") != pr[0]:
                    why.append("side product digest is not the MANIFEST's")
                if not sr or s0.get("side_sha256") != sr[0]:
                    why.append("side digest is not the MANIFEST's")
            if d.get("code_sha256") != code_now:
                why.append("code_sha256 differs from the six files at the repo tree")
            g = d.get("code_guard") or {}
            val = (opt(cmd, "--validation"), opt(cmd, "--expect-validation-sha256"))
            rer = (opt(cmd, "--validation-rerun"), opt(cmd, "--expect-validation-rerun-sha256"))
            if g.get("pass") is not True:
                why.append("code guard did not pass")
            if (d.get("validation") or {}) != {"done": val[0], "sha256": val[1]} or \
                    (g.get("validation") or {}) != {"done": val[0], "sha256": val[1]}:
                why.append("validation is not the table's pair")
            gr = g.get("rerun") or {}
            if (gr.get("path"), gr.get("sha256")) != rer:
                why.append("code_guard.rerun is not the table's pair")
            pins.setdefault(val, set()).add(f"{p} {a}")
            pins.setdefault(rer, set()).add(f"{p} {a}")
            rep.put("S-ROW", f"{p} {a}", not why, "; ".join(why) or f"{rel.rsplit('/', 1)[1]} job {jobs[p]}")

    # S-VALID
    v135 = read(repo / VALIDATION_135).decode().strip()
    rec135 = repo / v135
    raw135 = read(rec135 / "s.out")
    man135 = C135.parse_fetch(raw135)["manifest"]
    for (path, digest), users in sorted(pins.items(), key=lambda kv: str(kv[0])):
        rel = path[len(PW135) + 1:] if path and path.startswith(PW135 + "/") else None
        row = man135.get(rel) if rel else None
        rep.put("S-VALID", rel or str(path), bool(row) and row[0] == digest,
                f"pinned by {len(users)} rows, 135 MANIFEST {row[0][:12] if row else 'absent'}, pin {str(digest)[:12]}")
    p135 = subprocess.run([sys.executable, "-I", "-B", str(CHECK135), "--receipt", str(rec135), "--repo", str(repo)],
                          capture_output=True, text=True, timeout=600)
    last = (p135.stdout.strip().splitlines() or ["(no output)"])[-1]
    rep.put("S-VALID", "135 checker", p135.returncode == 0 and last.startswith("VERDICT PASS"),
            f"check_ms135_validation.py sha256 {sha(read(CHECK135))[:12]} on {v135}: rc {p135.returncode}, {last}")

    # S-REPEAT
    craw = fetch["files"].get(f"{PW}/repeat/c-repeat.json")
    c = None
    if craw and sha(craw[1]) == craw[0] == man.get("repeat/c-repeat.json", ("",))[0]:
        try:
            c = C135.strict_json(craw[1])
        except ValueError:
            c = None
    if c is None or set((c.get("attempts") or {})) != set(attempts):
        rep.put("S-REPEAT", "c-repeat", False, "c-repeat.json missing, unreadable, off its MANIFEST row, or not the "
                "table's attempts")
    else:
        rep.put("S-REPEAT", "c-repeat", c.get("pass") is True, f"pass {c.get('pass')!r}, schema {c.get('schema')!r}")
        for a in attempts:
            prod = product_of(attempts[a]["cmd"])
            union = prod.replace(".npz", ".union.npz")
            m_main = man.get(f"main/{a}/ensemble-union/{union}")
            m_rep = man.get(f"repeat/{a}/ensemble-union/{union}")
            ca = c["attempts"][a]
            bw = (ca.get("bitwise") or {}).get(f"ensemble-union/{union}") or []
            pp = (ca.get("products") or {}).get(prod) or {}
            why = []
            if not (m_main and m_rep and m_main[0] == m_rep[0]):
                why.append("MANIFEST union digests differ")
            if not (len(bw) == 2 and bw[0] == bw[1] and m_main and bw[0] == m_main[0]):
                why.append("c-repeat bitwise pair is not the MANIFEST digest twice")
            if ca.get("jobs") != [jobs["main"], jobs["repeat"]]:
                why.append(f"jobs {ca.get('jobs')}")
            nd = ca.get("nodes") or []
            if not (len(nd) == 2 and nd[0] != nd[1]):
                why.append(f"nodes {nd}")
            if not (ca.get("pass") is True and pp.get("pass") is True and pp.get("members_equal") is True
                    and pp.get("meta_equal_minus_per_run") is True and all((pp.get("arrays") or {"x": False}).values())):
                why.append("product comparison did not pass")
            rep.put("S-REPEAT", a, not why, "; ".join(why) or f"union {m_main[0][:12]} on {nd[0]} and {nd[1]}")

    # S-PILOT
    for p in ("main", "repeat"):
        got = fetch["files"].get(f"{PW}/{p}/pilot-run.json")
        why = []
        d = None
        if not got or sha(got[1]) != got[0] or man.get(f"{p}/pilot-run.json", ("",))[0] != got[0]:
            why.append("pilot-run.json missing or off its MANIFEST row")
        else:
            try:
                d = C135.strict_json(got[1])
            except ValueError as e:
                why.append(f"JSON: {e}")
        if d is not None:
            if d.get("schema") != "ensemble-pilot-run/1" or d.get("pass_all") is not True or d.get("pass") != p \
                    or d.get("slurm_job") != jobs[p]:
                why.append(f"schema {d.get('schema')!r} pass_all {d.get('pass_all')!r} pass {d.get('pass')!r} "
                           f"job {d.get('slurm_job')!r}")
            tabs = d.get("tables") or []
            want_t = {TABLE: sha(traw), CARRIER: sha(read(repo / CARRIER))}
            got_t = {}
            for tb in tabs:
                path = str(tb.get("path", ""))
                key = next((k for k in want_t if path == f"{PW}/deploy/wrapper/{k}"), None)
                got_t[key or path] = tb.get("sha256")
            if got_t != want_t:
                why.append(f"its tables are not exactly the 139 table and the carrier at the repo tree: {got_t}")
        rep.put("S-PILOT", p, not why, "; ".join(why) or f"job {jobs[p]}, tables 139 {sha(traw)[:12]} and carrier "
                f"{sha(read(repo / CARRIER))[:12]}")

    rep.lines.append(f"VERDICT {'PASS' if rep.ok else 'FAIL'}")
    return (0 if rep.ok else 1), rep.lines


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--submit", required=True, type=Path)
    ap.add_argument("--fetch", required=True, type=Path)
    ap.add_argument("--repo", required=True, type=Path)
    a = ap.parse_args(argv)
    try:
        rc, lines = check(a.submit, a.fetch, a.repo)
    except (Refused, C135.Refused) as e:
        print(f"REFUSED {e}")
        return 2
    print("\n".join(lines))
    return rc


if __name__ == "__main__":
    sys.exit(main())
