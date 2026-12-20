#!/usr/bin/env python3
"""The T0 full run's repricing (ruling C), computed from the smoke's committed fetch receipt.

    python3 -B reprice_t0_full.py --receipt <repo path of the committed smoke fetch OUT> [--repo DIR] [--m-src DIR]
                                  [--write | --check] [--out-dir DIR]

It prints a record and exits 0 when the gate passes, or 8 when it fails. With --write and a passing gate, it also
writes full-go.txt (the six lines connect_fs4_t0.sh's full gate reads) and reprice-<job>.txt (the record) beside
this file. Commit both, as their own commit, before the full run's GO request. --check exits 1 unless the files
there are what --write would write now (the director's re-derivation; the launcher also refuses a full-go.txt whose
committed record does not name its blob). On a failing gate it writes nothing,
and the full run goes back to the director.

Every price comes from the bound estimator_stability_probe at step-A's M (make_t0_fleet.STEP_A_M), imported from a
git archive of M; nothing here re-derives a rate or a lane schedule. The method is fs4-readout's cap-gate inputs
(lane/fs4-t0-capgate-20261210, capgate_inputs.py (b)), with the smoke's 16 finished rows as the measured set:

1. Queue. fs4_t0_queue.py at M is regenerated from the archive at the login's OUT, and all 15 files must equal M's
   fs4_t0_queue.sha256, so the shards are the ones the full job will run.
2. Receipt. The receipt is read from the repo's HEAD (committed bytes, like the launcher's full gate). It must hold
   the gate's own facts: pass-check passed, log-smoke/READOUT 0, DONE = 16 of 16 ended, rc 0, no STOP/FAILED, and the
   job's .out. Every smoke row has a .start and an .end in its own node's log.
3. Rates. Each smoke row's per-unfold lane time is its .end - .start over its unfolds, so each rate is the GPU
   node's measured time per lane. A (candidate, kind) the smoke did not run would fall to project()'s prior
   UNIT_S x ASSUMED_FACTOR, which is a CPU-node figure. The full queue has one: B0/closure, the 40 C3 rows
   (fs4_T0B0_C3_s*). The smoke ran the same C3 workload under candidate R (fs4_T0R_w_C3_s*). So an unmeasured
   (candidate, kind) is priced at the slowest measured smoke rate of the same row family (the id without its
   fs4_T0<tag>_[w_] prefix and _s<seed> suffix), entered into project() as one proxy row; the record names the smoke
   row and its rate. With no same-family smoke row there is no measured rate, and the tool exits 8 (no fallback to
   the prior). DIR-RULING-T0-FULL-PRICING-20261216 R1.
4. Price (expected). Per node k, project(0, 0, measured rows + shard-8-k, measured log, lanes=LANES) gives the
   node's lane wall W_k in node-h at the measured MEAN rates. node_k = W_k + GATE_PRE_T0_S/3600; total = sum of
   node_k; max_node = max of node_k (both rounded UP to 4 decimals). charge = NODES x min(TL_S, PRE_T0_S + max W_k +
   RESERVE_S) / 3600 is the expected GPU node-h: the exclusive nodes are charged until the last node and the readout
   finish (DIR-RULING-T0-FULL-SHAPE-1218: expected = the measured rate x the committed queue, ~7.8 at 8 nodes).
5. Worst lane. The same projection with each measured (candidate, kind) at its SLOWEST smoke per-unfold time (one
   proxy row each; an unmeasured kind keeps its R1 family proxy, already the slowest) gives each node's worst-lane
   wall V_k. worst = max V_k, rounded UP to 4 decimals of node-h (full-go.txt's fifth line).
6. Gate (DIR-RULING-T0-FULL-SHAPE-1218, which replaces ruling C's 1.4 x total <= 5.5 and per node <= 0.5; the
   launcher's exit 8 reads the same numbers):
   (a) PRE_T0_S + MARGIN x worst + RESERVE_S <= TL_S, i.e. 300 + 1.15 x worst + 600 <= 4200 s;
   (b) MARGIN x worst <= CAP_NODE, the per-node cap the login hands the job (CAP_LEFT 7.2 / 8 = 0.9 node-h), so the
       job's own per-task gate (project() against --cap) does not stop a run the smoke priced;
   (c) CAP_NODE <= TL_S - PRE_T0_S - RESERVE_S, the job's own fits() at T0 (0.9 x 3600 = 3240 <= 3300 s).
   (b) and (c) are the job script's own STOP conditions at M (sbatch_fs4_t0.sh fits(), estimator_stability_probe gate);
   the tool checks them because a full that fails either one stops mid-run.
7. Reserve for the cov2d window (GPU node-h) = the cap = NODES x TL_S / 3600 = 8 x 70/60 = 9.3333 (the ruling).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import os
import json
import math
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_mk = importlib.util.spec_from_file_location("make_t0_fleet", HERE / "make_t0_fleet.py")
mk = importlib.util.module_from_spec(_mk)
_mk.loader.exec_module(mk)
M = mk.STEP_A_M

OUT_ROOT = "/pscratch/sd/j/josephrb/fs4-20261210b"       # login_t0.sh OUT (test_reprice checks it against the login)
NODES, LANES, SMOKE_NODES = 8, 8, 2                      # login_t0.sh: full -N 8, LANES=8; smoke -N 2
TL_S = 70 * 60                                           # full --time=01:10:00 (DIR-RULING-T0-FULL-SHAPE-1218; was 00:45:00)
PRE_T0_S = 300                                           # the job's time to T0 (sbatch_fs4_t0.sh; the ruling's 300)
GATE_PRE_T0_S = 0                                        # see step 4: the expected lanes total prices lanes only (capgate (b))
RESERVE_S = 600                                          # sbatch_fs4_t0.sh full: the readout reserve
MARGIN = 1.15                                            # DIR-RULING-T0-FULL-SHAPE-1218: 1.15 x the projected worst-lane wall
CAP_LEFT = 7.2                                           # login_t0.sh full: the job's CAP_LEFT (was 4.0); per node CAP_LEFT/NODES
CAP_NODE_S = CAP_LEFT / 8 * 3600                         # 0.9 node-h = 3240 s (NODES is 8 below; test_reprice checks)
GATE_LINE = "gate=pre_t0_300s_plus_1.15x_worst_plus_readout_600s_within_tl_4200s_and_cap_node_0.9h"  # full-go.txt's sixth line (connect GRE)
SMOKE_TASKS = 16
PROXY = "proxy:"
MEAS = "measured:"
_PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024"
#: what fs4_t0_queue.py reads at M besides nd-unfolding (found by running it on an archive of M until it ran)
QUEUE_INPUTS = (
    "nd-unfolding/fs4_t0_queue.sha256",
    f"{mk.STEP4}/t0-fix/ratio-relocation.json",
    f"{_PKG}/ensemble-20261207/ll5d-package/newpins-20261208/relocation.json",
    f"{_PKG}/fd/receipts-stab-a1r/connect/queue.tsv",
    f"{_PKG}/fd/receipts-stab-a1r/full/SHA256SUMS",
    "docs/orchestration/state/s5e/cand-assess-tasks.tsv",
    "docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/INVENTORY.sha256",
    "docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json",
    "docs/orchestration/state/s5p/ratios/nullsF/null-genie_mec-F.json",
    "docs/orchestration/state/s5p/ratios/nullsF/null-nuwro_cv-F.json",
    "docs/orchestration/state/s5p/ratios/nullsF/null-gibuu_cv-F.json",
    "docs/orchestration/state/s5p/ratios/nullsJ/null-mnvtune_v1-J.json",
)
FAMILY_RE = re.compile(r"^fs4_T0[A-Za-z0-9]+_(?:w_)?(.*?)(?:_s[0-9]+)?$")
STAMP_RE = re.compile(r"[0-9]{9,11}(\.[0-9]{1,9})?\n?")   # what the job writes: python3 -c print(time.time())
PASS_RE = re.compile(r"^pass-check: ssh_rc=0 tar_rc_lines=1 tar_rc0=1 fetch_said=([0-9]+) tar_members=([0-9]+)$")


class Refused(Exception):
    pass


class NoRate(Exception):
    """A full row's (candidate, kind) has no measured smoke rate, not even from its row family: exit 8."""


def git(repo: Path, *args: str, binary: bool = False):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if r.returncode != 0:
        raise Refused(f"git {' '.join(args[:2])}: {r.stderr.decode(errors='replace').strip()}")
    return r.stdout if binary else r.stdout.decode()


def head_file(repo: Path, rel: str) -> str | None:
    r = subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{rel}"], capture_output=True)
    return r.stdout.decode() if r.returncode == 0 else None


def blob_id(data: bytes) -> str:
    """git's blob id of these bytes (what `git rev-parse HEAD:<path>` prints for the committed file)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def family(tid: str) -> str:
    m = FAMILY_RE.match(tid)
    return m.group(1) if m else tid


def ceil4(x: float) -> float:
    return math.ceil(x * 10000 - 1e-9) / 10000


def regenerate_queue(m_src: Path, work: Path) -> tuple[Path, Path]:
    arch, q = work / "arch", work / "q"
    arch.mkdir()
    q.mkdir()
    tar = git(m_src, "archive", M, "--", ":(glob)nd-unfolding/*.py", *QUEUE_INPUTS, binary=True)
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(arch, filter="data")
    r = subprocess.run([sys.executable, "-B", "nd-unfolding/fs4_t0_queue.py", "--root", OUT_ROOT, "--out", str(q)],
                       cwd=arch, capture_output=True, text=True)
    if r.returncode != 0:
        raise Refused(f"fs4_t0_queue.py at M exited {r.returncode}: {r.stderr.strip()[-300:]}")
    sums = (arch / "nd-unfolding/fs4_t0_queue.sha256").read_text().splitlines()
    want = {}
    for line in sums:
        h, name = line.split("  ", 1)
        want[name] = h
    got = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in q.iterdir()}
    if got != want:
        raise Refused(f"the regenerated queue is not M's fs4_t0_queue.sha256: "
                      f"{sorted(set(got.items()) ^ set(want.items()))[:4]}")
    return arch / "nd-unfolding", q


def check_receipt(repo: Path, rel: str) -> tuple[str, dict[int, dict[str, str]]]:
    """The smoke receipt's gate facts, from HEAD. Returns the job id and each node's {name: text} stamps."""
    if not re.fullmatch(r"docs/orchestration/[A-Za-z0-9._/-]+", rel) or re.search(r"(^|/)\.\.?(/|$)|//", rel):
        raise Refused(f"the receipt [{rel}] is not a plain repo path under docs/orchestration")
    pc = head_file(repo, f"{rel}/pass-check.txt")
    m = PASS_RE.match((pc or "").rstrip("\n"))
    if not m or m.group(1) != m.group(2):
        raise Refused("the receipt's committed pass-check.txt did not pass")
    # The launcher reads these through $(...), which drops trailing newlines only; so does this (rstrip("\n")).
    if (head_file(repo, f"{rel}/root/log-smoke/READOUT") or "").rstrip("\n") != "0":
        raise Refused("the smoke's READOUT is not 0")
    done = (head_file(repo, f"{rel}/root/log-smoke/DONE") or "").rstrip("\n")
    dm = re.fullmatch(r'\{"mode": "smoke", "tasks": 16, "ended": 16, "rc": 0, "job": "([1-9][0-9]{0,11})"\}', done)
    if not dm:
        raise Refused(f"the smoke's DONE is not 16 of 16 tasks ended, rc 0: [{done[:120]}]")
    job = dm.group(1)
    names = git(repo, "ls-tree", "-r", "--name-only", "HEAD", "--", f"{rel}/root/").splitlines()
    # The launcher's rules, path for path: no STOP or FAILED anywhere under log-smoke/, and nothing named node-* there
    # but node-0/ and node-1/.
    lsp = f"{rel}/root/log-smoke/"
    for n in names:
        if not n.startswith(lsp):
            continue
        r = n[len(lsp):]
        if re.search(r"(^|/)(STOP|FAILED)$", r):
            raise Refused(f"the smoke left a STOP or FAILED: log-smoke/{r}")
        if r.startswith("node-") and not re.match(rf"node-[0-{SMOKE_NODES - 1}]/", r):
            raise Refused(f"the receipt has a smoke node directory {r.split('/')[0]}, not node-0..node-{SMOKE_NODES - 1}")
    if f"{rel}/root/fs4_t0_smoke_{job}.out.txt" not in names:
        raise Refused(f"the receipt has no fs4_t0_smoke_{job}.out.txt")
    stamps: dict[int, dict[str, str]] = {}
    node_dir = re.compile(rf"{re.escape(rel)}/root/log-smoke/(node-[^/]+)/(.+)")
    for n in names:
        sm = node_dir.fullmatch(n)
        if not sm:
            continue
        if not re.fullmatch(r"[^/]+\.(start|end)", sm.group(2)):
            continue
        text = head_file(repo, n) or ""
        if not STAMP_RE.fullmatch(text):
            raise Refused(f"the stamp {sm.group(1)}/{sm.group(2)} is not one epoch number: [{text[:40]!r}]")
        stamps.setdefault(int(sm.group(1)[5:]), {})[sm.group(2)] = text
    return job, stamps


def price(nd: Path, q: Path, stamps: dict[int, dict[str, str]]) -> dict:
    sys.path.insert(0, str(nd))
    try:
        import estimator_stability_probe as p  # the bound module, M's blob
    finally:
        sys.path.pop(0)
    smoke = {k: p.read_queue(q / f"smoke-{SMOKE_NODES}-{k}.tsv") for k in range(SMOKE_NODES)}
    if sorted(stamps) != list(range(SMOKE_NODES)):
        raise NoRate(f"the receipt's smoke stamps are on nodes {sorted(stamps)}, not 0..{SMOKE_NODES - 1}, so no measured rate")
    m_queue, m_rec, rates = [], {}, []
    for k, rows in smoke.items():
        with tempfile.TemporaryDirectory() as td:
            for name, text in stamps[k].items():
                (Path(td) / name).write_text(text)
            rec = p.read_log(Path(td))
        ids = {t for t, _, _ in rows}
        if set(rec) - ids:
            raise Refused(f"node-{k}'s log has tasks outside smoke-{SMOKE_NODES}-{k}: {sorted(set(rec) - ids)[:3]}")
        for t, c, n in rows:
            r = rec.get(t, {})
            if not ("start" in r and "end" in r and math.isfinite(r["start"]) and math.isfinite(r["end"])
                    and r["end"] > r["start"]):
                raise NoRate(f"smoke task {t} has no finished .start/.end pair on node-{k}, so no measured rate")
            m_queue.append((MEAS + t, c, n))
            m_rec[MEAS + t] = {"start": r["start"], "end": r["end"]}
            rates.append(((r["end"] - r["start"]) / n, c, p.task_kind(t), t))
    if len(m_queue) != SMOKE_TASKS:
        raise Refused(f"{len(m_queue)} smoke rows, not {SMOKE_TASKS}")
    shards = {k: p.read_queue(q / f"shard-{NODES}-{k}.tsv") for k in range(NODES)}
    measured_ck = {(c, k) for _, c, k, _ in rates}
    measured_c = {c for _, c, _, _ in rates}
    fam_rate: dict[str, tuple[float, str]] = {}   # family -> (slowest rate, its smoke row)
    for r, _, _, t in sorted(rates, key=lambda x: x[3]):
        f = family(t)
        if f not in fam_rate or r > fam_rate[f][0]:
            fam_rate[f] = (r, t)
    proxies = {}
    for rows in shards.values():
        for t, c, n in rows:
            ck = (c, p.task_kind(t))
            if ck in measured_ck or c in measured_c:
                continue
            fams = sorted({family(x) for x, cc, _ in (r for q in shards.values() for r in q)
                           if (cc, p.task_kind(x)) == ck})
            missing = [f for f in fams if f not in fam_rate]
            if missing:
                raise NoRate(f"{c}/{ck[1]}: no measured smoke row of family {'/'.join(missing)}; there is no "
                             f"fallback to the prior (R1)")
            hit = sorted((fam_rate[f] for f in fams), key=lambda x: (-x[0], x[1]))
            rate, row = hit[0]
            if ck not in proxies:
                pid = f"{PROXY}{c}_{ck[1]}" + ("_stability_" if ck[1] == "stability" else "")
                proxies[ck] = {"id": pid, "rate_s": rate, "row": row, "family": family(row)}
                m_queue.append((pid, c, 1))
                m_rec[pid] = {"start": 0.0, "end": rate}
    wall = {}
    for k, rows in shards.items():
        pr = p.project(0.0, 0.0, m_queue + rows, m_rec, lanes=LANES)
        wall[k] = pr["projected_node_h"]
    node = {k: w + GATE_PRE_T0_S / 3600 for k, w in wall.items()}
    total, max_node = ceil4(sum(node.values())), ceil4(max(node.values()))   # sum (and max) first, then round up
    w_max_s = max(wall.values()) * 3600
    charge = NODES * min(TL_S, PRE_T0_S + w_max_s + RESERVE_S) / 3600
    by_ck: dict[str, list[float]] = {}
    for r, c, kk, _ in rates:
        by_ck.setdefault(f"{c}/{kk}", []).append(r)
    # Step 5: the worst lane. One proxy row per measured (candidate, kind) at its slowest smoke rate, plus the R1
    # proxies (already the slowest of their family); project() then prices each kind at that rate.
    w_queue, w_rec = [], {}
    for key, v in sorted(by_ck.items()):
        c, kk = key.split("/")
        wid = f"worst:{c}_{kk}" + ("_stability_" if kk == "stability" else "")
        w_queue.append((wid, c, 1))
        w_rec[wid] = {"start": 0.0, "end": max(v)}
    for (c, kk), v in sorted(proxies.items()):
        w_queue.append((v["id"], c, 1))
        w_rec[v["id"]] = {"start": 0.0, "end": v["rate_s"]}
    worst = {}
    for k, rows in shards.items():
        worst[k] = p.project(0.0, 0.0, w_queue + rows, w_rec, lanes=LANES)["projected_node_h"]
    worst_nodeh = ceil4(max(worst.values()))
    g = gate(worst_nodeh)
    rows_ck: dict[str, int] = {}
    for rows in shards.values():
        for t, c, n in rows:
            rows_ck[f"{c}/{p.task_kind(t)}"] = rows_ck.get(f"{c}/{p.task_kind(t)}", 0) + n
    return {
        "bound": {"M": M, "estimator_stability_probe.py": hashlib.sha256((nd / "estimator_stability_probe.py").read_bytes()).hexdigest(),
                  "UNIT_S": p.UNIT_S, "LANES": LANES, "NODES": NODES, "PRE_T0_S": PRE_T0_S, "GATE_PRE_T0_S": GATE_PRE_T0_S, "RESERVE_S": RESERVE_S, "TL_S": TL_S,
                  "MARGIN": MARGIN, "CAP_LEFT": CAP_LEFT, "CAP_NODE_S": CAP_NODE_S},
        "smoke_per_unfold_s": {key: {"n": len(v), "mean": sum(v) / len(v), "min": min(v), "max": max(v)}
                               for key, v in sorted(by_ck.items())},
        "full_unfolds_per_candidate_kind": dict(sorted(rows_ck.items())),
        "unmeasured_priced_at": {f"{c}/{k}": {"rate_s": v["rate_s"], "row": v["row"], "family": v["family"]}
                                 for (c, k), v in sorted(proxies.items())},
        "node_wall_node_h": {str(k): round(v, 6) for k, v in wall.items()},
        "node_node_h": {str(k): v for k, v in node.items()},   # unrounded; total and max round once
        "total_node_h_raw": sum(node.values()),
        "total_nodeh": total, "max_node_nodeh": max_node,
        "worst_node_wall_node_h": {str(k): round(v, 6) for k, v in worst.items()},
        "worst_node_nodeh": worst_nodeh,
        "gate": g,
        "charge_node_h": round(charge, 4),
        "reserve_gpu_node_h": round(NODES * TL_S / 3600, 4),
    }


def gate(worst_nodeh: float, tl_s: float = TL_S, cap_node_s: float = CAP_NODE_S) -> dict:
    """Step 6, (a) to (c), on the worst-lane wall in node-h (as full-go.txt's fifth line holds it)."""
    w = MARGIN * worst_nodeh * 3600
    a = PRE_T0_S + w + RESERVE_S <= tl_s
    b = w <= cap_node_s
    c = cap_node_s <= tl_s - PRE_T0_S - RESERVE_S
    return {"rule": "DIR-RULING-T0-FULL-SHAPE-1218", "tl_s": tl_s, "cap_node_s": cap_node_s,
            "margin_x_worst_s": round(w, 3), "a_pre_t0_plus_margin_x_worst_plus_reserve_s": round(PRE_T0_S + w + RESERVE_S, 3),
            "a": a, "b": b, "c": c, "pass": a and b and c}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--receipt", required=True)
    ap.add_argument("--repo", type=Path, default=None, help="the checkout the receipt is committed in (default: this file's)")
    ap.add_argument("--m-src", type=Path, default=None, help="the repo to archive M from (default: --repo)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true", help="exit 1 unless --out-dir's full-go.txt and reprice-<job>.txt "
                                                           "are what --write would write now")
    ap.add_argument("--out-dir", type=Path, default=HERE, help="where --write writes (default: this package; tests only)")
    a = ap.parse_args(argv)
    repo = (a.repo or HERE).resolve()
    try:
        repo = Path(git(repo, "rev-parse", "--show-toplevel").strip())
        job, stamps = check_receipt(repo, a.receipt.rstrip("/"))
        with tempfile.TemporaryDirectory(prefix="reprice-") as td:
            nd, q = regenerate_queue((a.m_src or repo).resolve(), Path(td))
            rec = price(nd, q, stamps)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 3
    except NoRate as e:
        print(f"GATE FAIL: {e}: the full run returns to the director", file=sys.stderr)
        return 8
    go = (f"M={M}\nsmoke_job={job}\nreceipt={a.receipt.rstrip('/')}\n"
          f"total_nodeh={rec['total_nodeh']:.4f}\nworst_node_nodeh={rec['worst_node_nodeh']:.4f}\n{GATE_LINE}\n")
    rec = {"schema": "fs4-t0-reprice/2", "receipt": a.receipt.rstrip("/"), "smoke_job": job, **rec,
           "full_go_blob": blob_id(go.encode())}   # the launcher ties full-go.txt to this record by its git blob id
    text = json.dumps(rec, indent=1, sort_keys=True) + "\n"
    sys.stdout.write(text)
    if not rec["gate"]["pass"]:
        g = rec["gate"]
        print(f"GATE FAIL: worst lane {rec['worst_node_nodeh']} node-h: (a) {PRE_T0_S} + {MARGIN} x worst + {RESERVE_S} = "
              f"{g['a_pre_t0_plus_margin_x_worst_plus_reserve_s']} s <= TL {g['tl_s']} s is {g['a']}; (b) {MARGIN} x worst "
              f"<= cap_node {g['cap_node_s']} s is {g['b']}; (c) cap_node <= TL - {PRE_T0_S} - {RESERVE_S} is {g['c']}: "
              f"the full run returns to the director", file=sys.stderr)
        return 8
    if a.check:
        # Bytes, and from HEAD when --out-dir is in a git checkout (what the launcher reads), with no uncommitted change.
        names = ("full-go.txt", f"reprice-{job}.txt")
        top = subprocess.run(["git", "-C", str(a.out_dir), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        if top.returncode == 0:
            rel_dir = os.path.relpath(a.out_dir.resolve(), top.stdout.strip())
            dirty = subprocess.run(["git", "-C", top.stdout.strip(), "status", "--porcelain", "--", *(f"{rel_dir}/{n}" for n in names)],
                                   capture_output=True, text=True).stdout
            got = [None if dirty else subprocess.run(["git", "-C", top.stdout.strip(), "show", f"HEAD:{rel_dir}/{n}"],
                                                     capture_output=True).stdout or None for n in names]
        else:
            got = [(a.out_dir / n).read_bytes() if (a.out_dir / n).is_file() else None for n in names]
        if got != [go.encode(), text.encode()]:
            print(f"CHECK FAIL: {a.out_dir}/full-go.txt or reprice-{job}.txt is not what this receipt prices to",
                  file=sys.stderr)
            return 1
        print("CHECK OK: full-go.txt and its record are this receipt's repricing", file=sys.stderr)
        return 0
    if a.write:
        (a.out_dir / "full-go.txt").write_text(go)
        (a.out_dir / f"reprice-{job}.txt").write_text(text)
    print(f"GATE PASS: full-go.txt {'written' if a.write else '(not written; --write)'}:\n{go}", file=sys.stderr, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
