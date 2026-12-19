"""The ENSEMBLE pilot's PRE-REGISTERED readout (members 1-7; ENSEMBLE-DECLARATION.md rev 4.4 §5, §6). Written and
committed before any pilot result was read. It reads only committed receipts: the fetch OUT (pilot_fetch.sh's s.out),
the submit OUT, and, when it has run, the post-fetch C-RERUN OUT for members 5-7. It changes nothing.

    python3 -I readout_pilot.py --fetch <fetch OUT dir> --submit <submit OUT dir> --tables <pilot tables dir> \\
        [--rerun <rerun OUT dir>] --out <readout.json>

Every bound below is the declaration's, typed here once with its line, never chosen after a result. The readout also
requires each record's own "rtol" to equal it, so a wrapper whose constant moved is caught. Each gate reads PASS, FAIL
or NOT-RUN. NOT-RUN is used only for the declared gaps (§ GAPS); a record that is missing where the job should have
written one is a FAIL.

VERDICTS (the declaration §6: "PASS only if every control passes"):
- members 1-4 (attempts m1-float32, m1-float64, m2-float32, m3-float32, m4-float32): PASS iff every gate of each is
  PASS; FAIL if any is FAIL. They are judged on this run (the director, 2026-12-09).
- members 5-7 (m5, m6, m7): FAIL if any gate is FAIL; otherwise INCOMPLETE, never PASS: C-UNION (b) is NOT RUN in this
  pilot (GAPS). They pass only on LR's re-pilot with C-UNION (b) in the run path.
- the pilot: FAIL if either group fails; else INCOMPLETE while members 5-7 are INCOMPLETE.
- Joseph's precision rule (§6): if m1-float32's C-F 16-cell max rel exceeds 1e-9, the campaign stores float64. The
  readout prints which, from the main pass; if both passes disagree it prints both.

GAPS (declared before the result; the director's rulings, 2026-12-09):
- m5-m7 C-RERUN (the remade product against its saved HPSS result) is not run by the pilot jobs: the wrappers' run
  mode passes the reference to the code guard only. It is read here from the post-fetch C-RERUN connect (--rerun)
  when that has run, else NOT-RUN.
- m5-m7 C-UNION (b) is not run: ens_capture has no published-grid check, and it cannot be run after the fact (it needs
  the captured rows, which exist only inside the writer process). NOT-RUN in this pilot.
- C-DRIFT for m5-m7 follows their C-RERUN.

Exit: 0 pilot PASS, 3 FAIL, 4 INCOMPLETE, 2 refused input (a receipt that does not parse or whose printed bytes do
not hash to the digest printed with them).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

PW = "/pscratch/sd/j/josephrb/ensemble-pilot-20261208"
ROSTER_14 = ("m1-float32", "m1-float64", "m2-float32", "m3-float32", "m4-float32")
ROSTER_57 = ("m5", "m6", "m7")
ROSTER = ROSTER_14 + ROSTER_57
PASSES = ("main", "repeat")
# ENSEMBLE-DECLARATION.md §5, the precision table (lines 571-574) and the controls table (590-592):
F_FINE = {"float32": 1e-6, "float64": 1e-12}      # C-F per non-zero fine cell; C-KEY (3)
F_16 = {"float32": 1e-9, "float64": 1e-14}        # C-F on the 16 cells; C-SELF
FLOW = 1e-12                                       # C-FLOW, both dtypes
UNION = 1e-12                                      # C-UNION (a) and (b)
SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G"]   # the production packing, 4 lanes x 32 CPUs
LANES = 4
ACCOUNT = "m3246_g"
DATA_PASS_CONTROLS = ("C-ENTRY", "C-FILE", "C-ROW", "C-GRID", "C-LINK", "C-PINS")   # pass flags only (EVW5D's)


class Refused(Exception):
    pass


# --------------------------------------------------------------------------------------------- receipt parsing


def parse_fetch(raw: bytes) -> dict:
    """pilot_fetch.sh's stdout: FILE blocks (exactly `bytes` bytes after the header, then the "\\n" echo adds),
    TAIL blocks, the sacct block, the job ids, the MANIFEST and the end line."""
    files, tails, sacct, jobs, manifest, end, inputs = {}, {}, [], {}, {}, None, {}
    pos, n = 0, len(raw)
    section = None
    while pos < n:
        nl = raw.find(b"\n", pos)
        nl = n if nl < 0 else nl
        line = raw[pos:nl].decode("utf-8", "replace")
        m = re.fullmatch(r"== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)", line)
        if m:
            path, digest, size = m.group(1), m.group(2), int(m.group(3))
            body = raw[nl + 1:nl + 1 + size]
            if len(body) != size or hashlib.sha256(body).hexdigest() != digest:
                raise Refused(f"FILE {path}: the printed bytes do not hash to {digest}")
            if raw[nl + 1 + size:nl + 2 + size] != b"\n":
                raise Refused(f"FILE {path}: no newline after its {size} bytes")
            files[path] = {"sha256": digest, "bytes": size, "body": body}
            pos, section = nl + 2 + size, None
            continue
        pos = nl + 1
        if line.startswith("== TAIL "):
            section = ("tail", line[len("== TAIL "):])
            tails[section[1]] = []
        elif line.startswith("== sacct "):
            section = ("sacct",)
        elif line.startswith("== MANIFEST"):
            section = ("manifest",)
        elif re.fullmatch(r"end=\S+ rc=\d+", line):
            end, section = line, None
        elif (m := re.fullmatch(r"(main|repeat) job (\d+)", line)):
            jobs[m.group(1)] = m.group(2)
        elif (m := re.fullmatch(r"rerun-input (\S+) remade=([0-9a-f]{64}) saved=([0-9a-f]{64})", line)):
            inputs[m.group(1)] = {"remade": m.group(2), "saved": m.group(3)}
            section = None
        elif section and section[0] == "tail":
            tails[section[1]].append(line)
        elif section and section[0] == "sacct" and line:
            sacct.append(line.split("|"))
        elif section and section[0] == "manifest" and line:
            parts = line.split("\t")
            if len(parts) != 3 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]):
                raise Refused(f"MANIFEST row does not parse: {line[:200]}")
            manifest[parts[2]] = {"sha256": parts[0], "bytes": int(parts[1])}
    return {"files": files, "tails": tails, "sacct": sacct, "jobs": jobs, "manifest": manifest, "end": end,
            "inputs": inputs}


def json_file(fetch: dict, rel: str):
    f = fetch["files"].get(f"{PW}/{rel}")
    if f is None:
        return None
    try:
        return json.loads(f["body"])
    except ValueError as exc:
        raise Refused(f"{rel}: not JSON ({exc})")


def files_matching(fetch: dict, pattern: str) -> list[str]:
    rx = re.compile(re.escape(f"{PW}/") + pattern + r"\Z")
    return sorted(p[len(PW) + 1:] for p in fetch["files"] if rx.match(p))


def sacct_rows(fetch: dict) -> dict:
    rows = fetch["sacct"]
    if not rows or rows[0][:2] != ["JobID", "JobName"]:
        return {}
    head = rows[0]
    return {r[0]: dict(zip(head, r)) for r in rows[1:] if len(r) == len(head)}


def utc(s: str):
    try:
        return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------------------------- gate helpers


def gate(ok, why="", **seen):
    return {"status": "PASS" if ok else "FAIL", **({"why": why} if why and not ok else {}), **seen}


def not_run(why):
    return {"status": "NOT-RUN", "why": why}


def le(x, bound):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x <= bound


def rerun_reading(res: dict | None, want_ref_sha: str | None) -> dict:
    """check_rerun / rerun_check as the declaration reads them (§5 C-BIND/C-RERUN): the same members, every non-meta
    array bit for bit, the meta equal minus exactly PER_RUN (TRUE, not merely "not False"), no per-run key on one side
    only; for a rerun_check row also every §5 (ii) path field and the saved reference's manifest sha256."""
    if not isinstance(res, dict):
        return gate(False, "no record")
    arrays = res.get("arrays") or {}
    ok = (res.get("pass") is True and res.get("members_equal") is True and bool(arrays)
          and all(v is True for v in arrays.values()) and res.get("meta_equal_minus_per_run") is True
          and res.get("per_run_presence_differs") == [])
    why = "" if ok else "members, arrays, meta minus PER_RUN or per-run presence"
    if want_ref_sha is not None:
        paths = res.get("path_content") or {}
        ok_p = all(v.get("pass") is True for v in paths.values())
        ok_s = res.get("saved_sha256") == want_ref_sha
        why = why or ("" if ok_p else "a §5 (ii) path field") or ("" if ok_s else "saved reference sha256")
        ok = ok and ok_p and ok_s
    return gate(ok, why, n_arrays=len(arrays), meta_equal_minus_per_run=res.get("meta_equal_minus_per_run"))


# --------------------------------------------------------------------------------------------- members 1-4


def data_gates(rec: dict | None, dtype: str) -> dict:
    if rec is None:
        return {"record": gate(False, "no run.json")}
    c = rec.get("controls") or {}
    g = {"record": gate(rec.get("verdict") == "PASS" and "validation_error" not in rec and rec.get("dtype") == dtype,
                        f"verdict {rec.get('verdict')!r}, dtype {rec.get('dtype')!r}, "
                        f"validation_error {rec.get('validation_error')!r}")}
    fr = c.get("C-FRESH") or {}
    g["C-FRESH"] = gate(fr.get("pass") is True and fr.get("omnifold_loops") == 1 and fr.get("unfolds") == 1)
    b = c.get("C-BIND")
    g["C-BIND"] = rerun_reading(b, None)
    if g["C-BIND"]["status"] == "PASS":
        g["C-BIND"] = gate(b.get("captured_equals_remade") is True and b.get("captured_shape_equals_remade") is True
                           and b.get("lateral_pin_changes") == {}, "captured != remade or a lateral pin change")
    f = c.get("C-F") or {}
    g["C-F"] = gate(f.get("pass") is True and f.get("dtype") == dtype and f.get("rtol_fine") == F_FINE[dtype]
                    and f.get("rtol_16") == F_16[dtype] and le(f.get("fine_max_rel"), F_FINE[dtype])
                    and le(f.get("cells16_max_rel"), F_16[dtype]) and f.get("zero_cells_exact") is True,
                    "a bound, a record rtol or zero cells", fine_max_rel=f.get("fine_max_rel"),
                    cells16_max_rel=f.get("cells16_max_rel"))
    s = c.get("C-SELF") or {}
    g["C-SELF"] = gate(s.get("pass") is True and s.get("rtol") == F_16[dtype]
                       and le(s.get("f_from_rows_max_rel"), F_16[dtype])
                       and (dtype != "float64" or s.get("xsec_bit_for_bit") is True),
                       f_from_rows_max_rel=s.get("f_from_rows_max_rel"))
    fl = c.get("C-FLOW") or {}
    g["C-FLOW"] = gate(fl.get("pass") is True and fl.get("n_rows_equal_pass_truth") is True
                       and fl.get("fine_index_in_range") is True and le(fl.get("unfolded_max_rel"), FLOW)
                       and le(fl.get("prior_max_rel"), FLOW), unfolded_max_rel=fl.get("unfolded_max_rel"),
                       prior_max_rel=fl.get("prior_max_rel"))
    k = c.get("C-KEY") or {}
    g["C-KEY"] = gate(k.get("pass") is True and k.get("row_set_equal") is True and k.get("ordered_weights_equal") is True
                      and k.get("rtol") == F_FINE[dtype] and le(k.get("fine_weight_max_rel"), F_FINE[dtype]),
                      fine_weight_max_rel=k.get("fine_weight_max_rel"))
    ua = c.get("C-UNION (a)") or {}
    g["C-UNION (a)"] = gate(ua.get("pass") is True and ua.get("rtol") == UNION and le(ua.get("max_rel"), UNION)
                            and ua.get("zero_cells_exact") is True and bool(ua.get("sliver_pairs_max_rel"))
                            and all(le(v, UNION) for v in ua["sliver_pairs_max_rel"].values()),
                            max_rel=ua.get("max_rel"))
    ub = c.get("C-UNION (b)") or {}
    g["C-UNION (b)"] = gate(ub.get("pass") is True and ub.get("rtol") == UNION and le(ub.get("max_rel"), UNION),
                            max_rel=ub.get("max_rel"))
    ix = c.get("C-IDX") or {}
    g["C-IDX"] = gate(ix.get("pass") is True and isinstance(ix.get("n_inside"), int) and ix["n_inside"] > 0)
    rb = c.get("C-READBACK") or {}
    g["C-READBACK"] = gate(rb.get("pass") is True and bool(rb.get("side_file_sha256")))
    for name in DATA_PASS_CONTROLS:
        g[name] = gate((c.get(name) or {}).get("pass") is True)
    return g


def data_complete(fetch: dict, p: str, att: str, rec: dict | None) -> dict:
    """C-COMPLETE for one data attempt: run.json, the done marker (PASS) and SHA256SUMS, whose every row (product,
    column, side file, run.json) equals the fetch MANIFEST's digest for that file under PW."""
    base = f"{p}/{att}"
    done = json_file(fetch, f"{base}/ensemble_data.done")
    sums = fetch["files"].get(f"{PW}/{base}/SHA256SUMS")
    if rec is None or done is None or sums is None:
        return gate(False, "run.json, ensemble_data.done or SHA256SUMS missing")
    rows = {}
    for line in sums["body"].decode().splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (\S+)", line)
        if not m:
            return gate(False, f"SHA256SUMS row {line[:120]!r}")
        rows[m.group(2)] = m.group(1)
    kinds = {"product": r"product/[^/]+\.npz", "column": r"product/ensemble-columns/[^/]+\.w\.npz",
             "side": r"product/ensemble-union/[^/]+\.union\.npz", "run": r"run\.json"}
    have = {k: [r for r in rows if re.fullmatch(rx, r)] for k, rx in kinds.items()}
    mism = [r for r, d in rows.items() if (fetch["manifest"].get(f"{base}/{r}") or {}).get("sha256") != d]
    ok = (done.get("verdict") == "PASS" and all(len(v) == 1 for v in have.values()) and not mism
          and done.get("sha256sums_sha256") == sums["sha256"] and len(rows) == 4)
    return gate(ok, f"done {done.get('verdict')!r}, rows {sorted(rows)}, manifest mismatches {mism}")


# --------------------------------------------------------------------------------------------- members 5-7


def lr_record(fetch: dict, p: str, att: str, writer: str) -> tuple[dict | None, str | None]:
    hits = files_matching(fetch, re.escape(f"{p}/{att}/ensemble-union/RUN-{writer}-") + r"[^/]+\.json")
    if len(hits) != 1:
        return None, f"{len(hits)} run records"
    return json_file(fetch, hits[0]), None


def lr_gates(fetch: dict, p: str, att: str, spec: dict) -> dict:
    writer = spec["writer"]
    rec, err = lr_record(fetch, p, att, writer)
    tail = [l for l in fetch["tails"].get(f"{p}/logs/{att}.out", []) if l.strip()]
    try:
        said = json.loads(tail[-1]).get(f"ens_{writer}") if tail else None
    except (ValueError, AttributeError):
        said = None
    if rec is None:
        return {"record": gate(False, err or "no record", stdout=said)}
    comp = rec.get("complete") or {}
    g = {"record": gate(rec.get("refused") is None and rec.get("writer_rc") == 0 and said == "PASS"
                        and (rec.get("module_origins_after") or {"pass": True}).get("pass") is True
                        and rec.get("definition") == "135",
                        f"refused {rec.get('refused')!r}, writer_rc {rec.get('writer_rc')!r}, stdout {said!r}")}
    sides = rec.get("side_files") or []
    side = sides[0] if len(sides) == 1 else None
    g["C-FRESH"] = gate(side is not None and side.get("product") == spec["product"]
                        and comp.get("pass") is True and comp.get("n_expected") == 1 and comp.get("n_pass") == 1,
                        f"{len(sides)} side files, complete {comp.get('n_pass')}/{comp.get('n_expected')}")
    c = (side or {}).get("controls") or {}
    truth = side is not None and side.get("n_truth_rows") is not None
    for key, name in (("result_idx", "C-IDX"), ("result_union_a", "C-UNION (a)")):
        g[name] = (gate((c.get(key) or {}).get("pass") is True) if key.endswith("idx") else
                   gate((c.get(key) or {}).get("pass") is True and le((c.get(key) or {}).get("max_rel"), UNION)
                        and (c.get(key) or {}).get("rtol") == UNION and (c.get(key) or {}).get("zero_cells_exact") is True,
                        max_rel=(c.get(key) or {}).get("max_rel")))
    if truth:
        tu = c.get("truth_union_a") or {}
        g["C-IDX truth"] = gate((c.get("truth_idx") or {}).get("pass") is True)
        g["C-UNION (a) truth"] = gate(tu.get("pass") is True and le(tu.get("max_rel"), UNION) and tu.get("rtol") == UNION
                                      and tu.get("zero_cells_exact") is True, max_rel=tu.get("max_rel"))
    g["C-READBACK"] = gate((c.get("link") or {}).get("pass") is True and bool((side or {}).get("side_sha256")))
    g["C-UNION (b)"] = not_run("declared gap: ens_capture runs no published-grid check, and it cannot run after the fact")
    man = fetch["manifest"]
    prod = (man.get(f"{p}/{att}/{spec['product']}") or {}).get("sha256")
    sidef = (man.get(f"{p}/{att}/ensemble-union/{(side or {}).get('side')}") or {}).get("sha256")
    g["C-COMPLETE"] = gate(side is not None and prod == side.get("product_sha256") and sidef == side.get("side_sha256"),
                           "the MANIFEST's product or side digest is not the record's")
    return g


# --------------------------------------------------------------------------------------------- C-REPEAT, drift


def repeat_gates(fetch: dict, rep: dict | None, att: str, spec: dict, jobs: list) -> dict:
    row = ((rep or {}).get("attempts") or {}).get(att)
    if row is None:
        return gate(False, "no c-repeat row")
    prods, bits = row.get("products") or {}, row.get("bitwise") or {}
    ok = (row.get("pass") is True and row.get("steps") == [[0, "PASS"], [0, "PASS"]] and row.get("jobs") == jobs
          and all(row.get("nodes") or [None]) and len(set(row.get("nodes") or [])) == 2 and prods and bits
          and all(v.get("pass") is True and v.get("meta_equal_minus_per_run") is True for v in prods.values())
          and all(isinstance(v, list) and len(v) == 2 and v[0] == v[1] for v in bits.values()))
    # every bitwise pair is also the two passes' MANIFEST digests of that file
    man = fetch["manifest"]
    for rel, pair in bits.items():
        if [(man.get(f"{p}/{att}/{rel}") or {}).get("sha256") for p in PASSES] != pair:
            ok = False
    return gate(ok, "steps, jobs, nodes, products or bitwise files", nodes=row.get("nodes"),
                n_products=len(prods), n_bitwise=len(bits))


def drift_gate(run: dict | None, att: str, bind_ok: bool, f_ok: bool, sa: dict, jobid: str | None) -> dict:
    """C-DRIFT (§5): C-BIND/C-RERUN and C-F ran on the GPU account's node at the production packing."""
    a = ((run or {}).get("attempts") or {}).get(att) or {}
    argv = a.get("argv") or []
    job = sa.get(jobid or "", {})
    ok = (bind_ok and f_ok and argv[:len(SRUN)] == SRUN and "gres/gpu=4" in job.get("AllocTRES", "")
          and bool(a.get("node")) and a.get("node") == job.get("NodeList"))
    return gate(ok, "bind or C-F, the srun packing, the GPU allocation or the node", node=a.get("node"))


def rerun_inputs_ok(rerun: dict, fetch: dict, att: str, spec: dict) -> bool:
    """The rerun compared THE product the fetch listed (its MANIFEST digest under main/<att>/) with the pinned
    reference, and its ens_capture and ensemble_common came from the deploy's wrapper clone (delta read 1)."""
    seen = rerun["inputs"].get(att) or {}
    listed = (fetch["manifest"].get(f"main/{att}/{spec['product']}") or {}).get("sha256")
    w = f"{PW}/deploy/wrapper/nd-unfolding/ensemble"
    log = rerun["tails"].get(f"rerun/{att}.log", [])
    loaded = {l.split()[1]: l.split()[2] for l in log if l.startswith("loaded ") and len(l.split()) == 3}
    return (listed is not None and seen.get("remade") == listed and seen.get("saved") == spec["reference_tape"]["sha256"]
            and loaded.get("ens_capture") == f"{w}/ens_capture.py"
            and loaded.get("ensemble_common") == f"{w}/ensemble_common.py")


# --------------------------------------------------------------------------------------------- the readout


def readout(fetch_dir: Path, submit_dir: Path, tables: Path, rerun_dir: Path | None) -> dict:
    src = fetch_dir / "s.out"
    fetch = parse_fetch(src.read_bytes())
    s_rc = (fetch_dir / "s-rc.txt").read_text().strip()
    sub = (submit_dir / "s.out").read_text(errors="replace")
    lr = {a["attempt"]: a for a in json.loads((tables / "lr-members.json").read_text())["attempts"]}
    pm = {a["attempt"]: a for a in json.loads((tables / "pilot-members.json").read_text())["attempts"]}
    if sorted([*pm, *lr]) != sorted(ROSTER):
        raise Refused(f"the tables' attempts {sorted([*pm, *lr])} are not the roster")
    m = re.search(r"^SUBMITTED main=(\d+) repeat=(\d+)$", sub, re.M)
    login_end = re.search(r"^end=(\S+)Z$", sub, re.M)
    if not m or not login_end:
        raise Refused("the submit OUT has no SUBMITTED line or end= line")
    jobid = {"main": m.group(1), "repeat": m.group(2)}
    sa = sacct_rows(fetch)
    out = {"schema": "ensemble-pilot-readout/1", "fetch": str(src), "fetch_sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
           "jobs": jobid, "gates": {}, "measures": {}}
    G = out["gates"]
    acct = all(re.search(rf"^JobId={jobid[p]} .*Account={ACCOUNT} ", sub, re.M) for p in PASSES)
    G["receipts"] = gate(s_rc == "0" and fetch["end"] is not None and fetch["end"].endswith(" rc=0")
                         and fetch["jobs"] == jobid and acct,
                         f"ssh rc {s_rc}, end {fetch['end']!r}, jobs {fetch['jobs']} vs {jobid}, account {acct}")
    G["sacct"] = gate(all(sa.get(jobid[p], {}).get("State") == "COMPLETED" and sa[jobid[p]].get("ExitCode") == "0:0"
                          for p in PASSES), "a job is not COMPLETED 0:0",
                      states={p: [sa.get(jobid[p], {}).get(k) for k in ("State", "ExitCode")] for p in PASSES})
    runs = {p: json_file(fetch, f"{p}/pilot-run.json") for p in PASSES}
    rep = json_file(fetch, "repeat/c-repeat.json")
    G["pilot-run"] = gate(all(r is not None and r.get("pass") == p and r.get("slurm_job") == jobid[p]
                              and r.get("pass_all") is True for p, r in runs.items()), "a pass record")
    G["C-REPEAT record"] = gate(rep is not None and rep.get("pass") is True, "c-repeat.json")
    jobs = [jobid["main"], jobid["repeat"]]
    rerun = None
    if rerun_dir is not None:
        rr = parse_fetch((rerun_dir / "s.out").read_bytes())
        rerun = {"rc": (rerun_dir / "s-rc.txt").read_text().strip(), "end": rr["end"], "sacct": sacct_rows(rr),
                 "inputs": rr["inputs"], "tails": rr["tails"],
                 "rows": {att: json.loads(rr["files"][f"{PW}/rerun/{att}.json"]["body"])
                          for att in ROSTER_57 if f"{PW}/rerun/{att}.json" in rr["files"]}}
    for att in ROSTER:
        A = G[att] = {}
        for p in PASSES:
            if att in pm:
                dtype = pm[att]["dtype"]
                rec = json_file(fetch, f"{p}/{att}/run.json")
                g = data_gates(rec, dtype)
                g["C-COMPLETE"] = data_complete(fetch, p, att, rec)
                g["C-DRIFT"] = drift_gate(runs[p], att, g.get("C-BIND", {}).get("status") == "PASS",
                                          g.get("C-F", {}).get("status") == "PASS", sa, jobid[p])
            else:
                g = lr_gates(fetch, p, att, lr[att])
                if p == "main":
                    row = (rerun or {}).get("rows", {}).get(att)
                    if rerun is None:
                        g["C-RERUN"] = not_run("declared gap: the jobs do not run it; the post-fetch connect has not run")
                    elif rerun["rc"] != "0" or not (rerun["end"] or "").endswith(" rc=0"):
                        g["C-RERUN"] = gate(False, f"the rerun connect: ssh rc {rerun['rc']}, {rerun['end']!r}")
                    elif not (isinstance(row, dict) and row.get("pass") is True and row.get("n_checked") == 1
                              and len(row.get("rows") or []) == 1 and row["rows"][0].get("product") == lr[att]["product"]):
                        g["C-RERUN"] = gate(False, "the rerun record is missing, fails, or checks another product")
                    elif not rerun_inputs_ok(rerun, fetch, att, lr[att]):
                        g["C-RERUN"] = gate(False, "the rerun's inputs are not the fetched product and the pinned "
                                                   "reference, or the wrapper's helpers loaded from elsewhere")
                    else:
                        g["C-RERUN"] = rerun_reading(row["rows"][0], lr[att]["reference_tape"]["sha256"])
                    st = g["C-RERUN"]["status"]
                    g["C-DRIFT"] = (not_run("follows C-RERUN") if st == "NOT-RUN" else
                                    drift_gate(runs[p], att, st == "PASS", True, sa, jobid[p]))
            A[p] = g
        A["C-REPEAT"] = repeat_gates(fetch, rep, att, pm.get(att) or lr[att], jobs)
        # measures (not gates): the step wall, the writer's own timings, the peak RSS
        for p in PASSES:
            a = ((runs[p] or {}).get("attempts") or {}).get(att) or {}
            rec = json_file(fetch, f"{p}/{att}/run.json") if att in pm else lr_record(fetch, p, att, lr[att]["writer"])[0]
            out["measures"].setdefault(att, {})[p] = {
                "wave": a.get("wave"), "start_utc": a.get("start_utc"), "end_utc": a.get("end_utc"),
                "step_seconds": a.get("seconds"), "node": a.get("node"),
                **{k: (rec or {}).get(k) for k in ("seconds_producer", "seconds_unfold", "seconds_write_column",
                                                   "seconds_write_union", "peak_rss_kib")}}
    # waves: did the <= 4 steps of a wave overlap (the GPU GRES serialization risk)? a measure
    waves = {}
    for p in PASSES:
        for att, row in ((runs[p] or {}).get("attempts") or {}).items():
            waves.setdefault(f"{p} wave {row.get('wave')}", []).append((utc((row.get("start_utc") or "")[:19]),
                                                                       utc((row.get("end_utc") or "")[:19])))
    out["measures"]["waves"] = {k: {"n": len(v), "overlap": all(s and e for s, e in v)
                                    and max(s for s, _ in v) < min(e for _, e in v)} for k, v in waves.items()}
    # queue wait from the fetch alone: a FALLBACK, NOT A BOUND. The login's end= comes after the main job's release, so
    # main's figure understates its wait; the repeat's starts at main's End (afterany), not at its own eligibility.
    # Use queue_wait_s (Start - Eligible, measured from the rerun connect's sacct) when it is present.
    le_ = utc(login_end.group(1))
    st = {p: utc(sa.get(jobid[p], {}).get("Start")) for p in PASSES}
    en = utc(sa.get(jobid["main"], {}).get("End"))
    out["measures"]["queue_wait_fallback_s"] = {
        "main (Start - login end=)": (st["main"] - le_).total_seconds() if st["main"] and le_ else None,
        "repeat (Start - main End)": (st["repeat"] - en).total_seconds() if st["repeat"] and en else None}
    # with the rerun connect's sacct (Submit, Eligible): the wait from eligibility to start, measured
    rs = (rerun or {}).get("sacct") or {}
    out["measures"]["queue_wait_s"] = {
        p: ((utc(rs[jobid[p]].get("Start")) - utc(rs[jobid[p]].get("Eligible"))).total_seconds()
            if jobid[p] in rs and utc(rs[jobid[p]].get("Start")) and utc(rs[jobid[p]].get("Eligible")) else None)
        for p in PASSES}
    out["measures"]["sacct"] = {k: v for k, v in sa.items() if k.split(".")[0] in jobs}
    out["measures"]["sacct_submit_eligible"] = {k: v for k, v in rs.items() if k in jobs}
    # precision (Joseph, §6), from m1-float32's C-F on the 16 cells
    c16 = {p: (G["m1-float32"][p].get("C-F") or {}).get("cells16_max_rel") for p in PASSES}
    out["precision"] = {"m1-float32 cells16_max_rel": c16, "bound": F_16["float32"],
                        "store": sorted({("float32" if le(v, F_16["float32"]) else "float64" if isinstance(v, float)
                                          else "UNDECIDED") for v in c16.values()})}
    # verdicts
    def status(nodes):
        flat = []
        def walk(x):
            if isinstance(x, dict) and "status" in x:
                flat.append(x["status"])
            elif isinstance(x, dict):
                for v in x.values():
                    walk(v)
        walk(nodes)
        return "FAIL" if "FAIL" in flat else "INCOMPLETE" if "NOT-RUN" in flat or not flat else "PASS"
    common = {k: G[k] for k in ("receipts", "sacct", "pilot-run", "C-REPEAT record")}
    v14 = status({**common, **{a: G[a] for a in ROSTER_14}})
    v57 = status({**common, **{a: G[a] for a in ROSTER_57}})
    if v57 == "PASS":                 # cannot happen while C-UNION (b) is NOT-RUN; refuse rather than print PASS
        raise Refused("members 5-7 read PASS with C-UNION (b) unrun: the readout is broken")
    out["verdict"] = {"members 1-4": v14, "members 5-7": v57,
                      "pilot": "FAIL" if "FAIL" in (v14, v57) else "INCOMPLETE"}
    return out


def flat_lines(out: dict) -> list[str]:
    lines = [f"VERDICT pilot={out['verdict']['pilot']} members1-4={out['verdict']['members 1-4']} "
             f"members5-7={out['verdict']['members 5-7']}  precision={out['precision']['store']}"]
    for k, v in out["gates"].items():
        if "status" in v:
            lines.append(f"{k:<16} {v['status']:<8} {v.get('why', '')}")
            continue
        for p, g in v.items():
            if "status" in g:
                lines.append(f"{k:<12} {p:<10} {g['status']:<8} {g.get('why', '')}")
                continue
            for name, x in g.items():
                lines.append(f"{k:<12} {p:<7} {name:<18} {x['status']:<8} {x.get('why', '')}")
    return lines


def publish_report(dest: Path, text: str) -> None:
    """Write `text` to `dest` all at once or not at all (KNOWN_ISSUES row 160, the row-159 D01 shape): write and close
    a fresh temp file beside `dest`, then os.link it to `dest`, which refuses an existing `dest` as open(..., "x") did.
    The temp file is removed in every case, so a failed write, close or link leaves no partial readout behind."""
    dest = Path(dest)
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    try:
        with os.fdopen(fd, "w") as fh:
            fh.write(text)
        os.link(tmp, dest)
    finally:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--fetch", type=Path, required=True)
    ap.add_argument("--submit", type=Path, required=True)
    ap.add_argument("--tables", type=Path, required=True)
    ap.add_argument("--rerun", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        out = readout(a.fetch, a.submit, a.tables, a.rerun)
    except (Refused, OSError, ValueError, KeyError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    try:
        publish_report(a.out, json.dumps(out, indent=1, sort_keys=True, default=str) + "\n")
    except OSError as exc:
        print(f"REFUSED: cannot write --out {a.out}: {exc}", file=sys.stderr)
        return 2
    print("\n".join(flat_lines(out)))
    return {"PASS": 0, "FAIL": 3, "INCOMPLETE": 4}[out["verdict"]["pilot"]]


if __name__ == "__main__":
    sys.exit(main())
