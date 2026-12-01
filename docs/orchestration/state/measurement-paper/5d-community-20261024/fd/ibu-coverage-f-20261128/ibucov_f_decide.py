#!/usr/bin/env python3
"""IBUCOV-F local decisions for the connect driver (laptop only; reads only the files the driver fetched and the
committed config). Every subcommand fails closed: rc 0 means "go", 9 means "refuse" (reason on stdout), 2 usage.

  fence SACCT SQUEUE LOG                 ibucov_f_jobs.fence (foreign fenced families; unlogged ibucovf_ ids)
                                         (fence and submit add IBUCOVF_EXTRA_FAMILIES, comma-separated, to the bound
                                         families: it can only fence more)
  purge CONFIG STAT_TSV                  every declared input present as a regular file, sizes as recorded; prints
                                         each input's last atime and the end of an 8-week window from it
  quota CONFIG STAT_TSV SHOWQUOTA        pscratch use after staging (the staged sources' sizes) <= 90 %
  staged CONFIG STAGE_OUT                every declared staging copy STAGED at its declared digest, nothing else
  plan CONFIG login|dtn                  one side of the stage plan, SRC DST SHA one per line: every /global/cfs source
                                         and $UNI on dtn01 (bac9e099; the director's lifts), every other source on the
                                         login node (f82440e2); refuses a source of the wrong kind on either side
  remap-args CONFIG                      ibucov_f_remap.py's arguments, one per line (the staged map, its bound digest,
                                         the re-pathed map, the original and staged $UNI, $UNI's size)
  remapped CONFIG REMAP_OUT              the single REMAPPED line names exactly those paths, digest and size
  run1-tree TREE                         `find RUN1 -xdev -printf '%y\t%P\n'` shows exactly the 2026-12-01 stage STOP's
                                         leftovers: the namespace, deploy/ (a clone: deploy/.git) and everything under
                                         it, and empty out/, jobs/ and stage/; nothing else
  submit SACCT SQUEUE LOG NEXT_LIMIT_S   ibucov_f_jobs.submit_ok (the fence, then the gate against the cap)
  pilot-verdict CONFIG TAR SACCT JOBID DEPLOY_HEAD DIR
                                         extract the fetched tar (plain names, MANIFEST digests, every product at the
                                         node's SHA256SUMS-JOBID digest and nothing else), write SHA256SUMS from it, run
                                         ibucov_f_readout.pilot_check and the reprice rule: rule 1 on amendment 3's
                                         lane-share rate (the declared share formula printed beside it), rule 2 on the
                                         walls at the lanes the worst step's MaxRSS allows plus the pilot's billed charge,
                                         rule 3 the pilot controls; GO only if no rule stops
  pilot-sbatch CONFIG DEPLOY_HEAD        the pilot's job script (ibucov_f_jobs.sbatch, pilot lanes, 00:30:00), with
                                         IBUCOVF_PYTHON set to the root_6_28 python IBUB's job uses
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ibucov_f_jobs as jobs  # noqa: E402

HERE_REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128"
QUOTA_MAX = 0.90                      # part B's B9 rule
CFS_PREFIX = "/global/cfs/"
WINDOW = dt.timedelta(weeks=8)
UNITS = {"KiB": 2 ** 10, "MiB": 2 ** 20, "GiB": 2 ** 30, "TiB": 2 ** 40, "PiB": 2 ** 50}


def go(msg: str) -> int:
    print(f"GO: {msg}")
    return 0


def no(msg: str) -> int:
    print(f"REFUSED: {msg}")
    return 9


def lines(p) -> list:
    return [ln for ln in Path(p).read_text().splitlines() if ln.strip()]


def read_log(p) -> dict:
    """The submission log: one 'JOBID LIMIT_S NAME' row per submission (written by the driver)."""
    out = {}
    if Path(p).exists():
        for ln in lines(p):
            jid, lim, _name = ln.split()
            out[jid] = int(lim)
    return out


def inputs(cfg: dict) -> dict:
    """{path: expected size or None} for every source the campaign reads (declaration section 8)."""
    i = cfg["inputs"]
    out = {i["UNI"]["path"]: i["UNI"]["size"], i["CV"]["source"]: i["CV"]["size"], i["MC"]["source"]: None,
           i["FLUXU"]["source"]: None, i["MAP"]["source"]: None, i["lib"]["source"]: None, i["scale"]["source"]: None}
    out.update({v["source"]: None for v in i["data"].values()})
    out.update({v["source"]: v["size"] for v in i["laterals"].values()})
    return out


def stage_plan(cfg: dict) -> list:
    """(src, dst, sha) of every staging copy (section 11; BINDING-3): the laterals, the CV, the MC, FLUXU, the map, the
    library, the two realizations and $UNI (the universe units read the staged copy, never the original)."""
    st, i = cfg["staging"], cfg["inputs"]
    root = st["root"]
    plan = [(v["source"], f"{st['laterals_dir']}/{n}", v["sha256"]) for n, v in sorted(i["laterals"].items())]
    plan += [(i["CV"]["source"], f"{root}/{st['CV']}", i["CV"]["sha256"]),
             (i["MC"]["source"], f"{root}/{st['MC']}", i["MC"]["sha256"]),
             (i["FLUXU"]["source"], f"{root}/{st['FLUXU']}", i["FLUXU"]["sha256"]),
             (i["MAP"]["source"], f"{root}/{st['map']}", i["MAP"]["sha256"]),
             (i["lib"]["source"], f"{root}/{st['lib']}", i["lib"]["sha256"])]
    plan += [(i["data"][T]["source"], f"{root}/{st['data'][T]}", i["data"][T]["sha256"]) for T in sorted(i["data"])]
    plan += [(i["UNI"]["path"], f"{root}/{st['UNI']}", i["UNI"]["sha256"])]
    return plan


def on_dtn(cfg: dict, src: str) -> bool:
    """dtn01 stages every CFS source (login x CFS is banned) and $UNI (171 GB; dtn01 x pscratch lifted on bac9e099)."""
    return src.startswith(CFS_PREFIX) or src == cfg["inputs"]["UNI"]["path"]


def stage_side(cfg: dict, side: str) -> list:
    return [t for t in stage_plan(cfg) if on_dtn(cfg, t[0]) == (side == "dtn")]


def remap_args(cfg: dict) -> list:
    st, i = cfg["staging"], cfg["inputs"]
    root = st["root"]
    return [cfg["namespace"], f"{root}/{st['map']}", i["MAP"]["sha256"], st["map_uni"], i["UNI"]["path"],
            f"{root}/{st['UNI']}", str(i["UNI"]["size"])]


def parse_stat(p) -> dict:
    out = {}
    for ln in lines(p):
        f = ln.split("\t")
        if len(f) != 6:
            raise ValueError(f"stat row {ln!r} is not 6 fields")
        out[f[0]] = {"kind": f[1], "size": None if f[2] == "-" else int(f[2]),
                     "atime_ns": None if f[4] == "-" else int(f[4])}
    return out


def cmd_purge(cfg, stat_p) -> int:
    want, got = inputs(cfg), parse_stat(stat_p)
    bad = [p for p in want if p not in got or got[p]["kind"] != "file"
           or (want[p] is not None and got[p]["size"] != want[p])]
    for p in sorted(want):
        g = got.get(p) or {}
        if g.get("atime_ns"):
            t = dt.datetime.fromtimestamp(g["atime_ns"] / 1e9, dt.timezone.utc)
            print(f"{p}\tatime {t:%Y-%m-%d}\twindow-end {(t + WINDOW):%Y-%m-%d}")
    if bad or set(got) != set(want):
        return no(f"missing, not a regular file, a wrong size, or an unexpected path: {sorted(set(bad) | (set(got) ^ set(want)))}")
    return go(f"{len(want)} inputs present at their recorded sizes")


def cmd_quota(cfg, stat_p, sq_p) -> int:
    got = parse_stat(stat_p)
    need = sum(got[src]["size"] for src, _dst, _sha in stage_plan(cfg))
    row = [ln for ln in lines(sq_p) if re.match(r"^\|\s*pscratch\s*\|", ln)]
    if len(row) != 1:
        return no("showquota has no single pscratch row")
    cells = [c.strip() for c in row[0].strip("|").split("|")]
    m_used, m_quota = re.fullmatch(r"([\d.]+)\s*(\w+)", cells[1]), re.fullmatch(r"([\d.]+)\s*(\w+)", cells[2])
    if not (m_used and m_quota and m_used[2] in UNITS and m_quota[2] in UNITS):
        return no(f"cannot read the pscratch row {row[0]!r}")
    used, quota = float(m_used[1]) * UNITS[m_used[2]], float(m_quota[1]) * UNITS[m_quota[2]]
    after = (used + need) / quota
    print(f"pscratch {used / 2**40:.2f} TiB of {quota / 2**40:.2f} TiB; staging {need / 2**40:.3f} TiB; after {after:.1%}")
    return go(f"after staging {after:.1%} <= {QUOTA_MAX:.0%}") if after <= QUOTA_MAX else no(f"after staging {after:.1%} > 90%")


def cmd_staged(cfg, out_p) -> int:
    want = {(dst, sha) for _src, dst, sha in stage_plan(cfg)}
    got = set()
    for ln in lines(out_p):
        f = ln.split("\t")
        if f[0] != "STAGED" or len(f) != 5:
            return no(f"unexpected line {ln!r}")
        got.add((f[2], f[3]))
    return go(f"{len(want)} copies staged at their digests") if got == want else no(f"staged set differs: {sorted(got ^ want)[:4]}")


def cmd_plan(cfg, side) -> int:
    if side not in ("login", "dtn"):
        return no(f"side {side!r} is not login or dtn")
    plan = stage_side(cfg, side)
    uni = cfg["inputs"]["UNI"]["path"]
    wrong = [s for s, _t, _h in plan if (s.startswith(CFS_PREFIX) or s == uni) != (side == "dtn")]
    if wrong or not plan:
        return no(f"the {side} plan is empty or holds a source of the other side: {wrong}")
    for t in plan:
        print("\n".join(t))
    return 0


def cmd_remap_args(cfg) -> int:
    print("\n".join(remap_args(cfg)))
    return 0


def cmd_remapped(cfg, out_p) -> int:
    rows = lines(out_p)
    a = remap_args(cfg)
    if len(rows) != 1:
        return no(f"{len(rows)} lines, not one REMAPPED line")
    f = rows[0].split("\t")
    if len(f) != 7 or f[0] != "REMAPPED" or [f[1], f[2], f[3], f[5], f[6]] != [a[1], a[2], a[3], a[5], a[6]] \
            or not re.fullmatch(r"[0-9a-f]{64}", f[4]):
        return no(f"the REMAPPED line {rows[0]!r} is not the declared re-path")
    return go(f"the re-pathed map {f[3]} is {f[4]}")


def cmd_run1_tree(tree_p) -> int:
    rows = [ln.split("\t") for ln in Path(tree_p).read_text().splitlines()]
    if any(len(r) != 2 for r in rows):
        return no("a listing row is not TYPE<TAB>PATH")
    kinds = dict((p, y) for y, p in rows)
    must = {"": "d", "deploy": "d", "deploy/.git": "d", "out": "d", "jobs": "d", "stage": "d"}
    if len(kinds) != len(rows) or any(kinds.get(p) != y for p, y in must.items()):
        return no("the namespace, deploy/, deploy/.git, out/, jobs/ or stage/ is missing or not a directory")
    extra = sorted(p for p in kinds if p not in must and not p.startswith("deploy/"))
    if extra:
        return no(f"run1 holds more than the stage STOP left: {extra[:5]}")
    return go(f"run1 is the stage STOP's leftovers ({len(rows)} entries, all but five under deploy/)")


def families() -> tuple:
    """The bound families plus IBUCOVF_EXTRA_FAMILIES (each [a-z0-9_-]+); a malformed entry refuses."""
    extra = [f for f in os.environ.get("IBUCOVF_EXTRA_FAMILIES", "").split(",") if f]
    if any(not re.fullmatch(r"[a-z0-9_-]+", f) for f in extra):
        raise ValueError(f"IBUCOVF_EXTRA_FAMILIES {extra} is not comma-separated [a-z0-9_-]+ names")
    return jobs.FENCED + tuple(extra)


def cmd_fence(sacct_p, squeue_p, log_p) -> int:
    fam = families()
    print(f"families: {','.join(fam)}")
    bad = jobs.fence(lines(sacct_p), lines(squeue_p), set(read_log(log_p)), fam)
    for b in bad:
        print(f"FENCE {b}")
    return go("fence clear") if not bad else no(f"{len(bad)} fenced row(s)")


def cmd_submit(sacct_p, squeue_p, log_p, next_limit) -> int:
    try:
        r = jobs.submit_ok(lines(sacct_p), lines(squeue_p), read_log(log_p), int(next_limit), families=families())
    except ValueError as e:
        return no(str(e))
    print(json.dumps(r))
    return go("fence clear and gate within the cap") if r["pass"] else no("fence or gate")


PYTHON = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"     # ibub_job.sbatch:53


def extract(tar_p, dest: Path, sums_name: str) -> dict:
    """The fetched tar into ``dest`` (which must not exist): every member a plain-named regular file at its
    MANIFEST.tsv digest; the node's ``sums_name`` (SHA256SUMS-<job>, written on the node) lists exactly the other
    members, each at its digest; SHA256SUMS written from it for the readout's verify_fetch. Returns {name: sha256}."""
    import hashlib
    import tarfile
    dest.mkdir()
    with tarfile.open(tar_p, "r:") as t:
        members = t.getmembers()
        names = [m.name for m in members]
        if len(set(names)) != len(names) or any("/" in n or n in ("", ".", "..") or not m.isfile()
                                                  for n, m in zip(names, members)):
            raise ValueError("the tar has a duplicate, a path, or a non-file member")
        blobs = {m.name: t.extractfile(m).read() for m in members}
    man = {}
    for ln in blobs.pop("MANIFEST.tsv").decode().splitlines():
        n, size, digest = ln.split("\t")
        man[n] = (int(size), digest)
    if set(man) != set(blobs):
        raise ValueError("MANIFEST.tsv and the tar's members differ")
    for n, b in blobs.items():
        if len(b) != man[n][0] or hashlib.sha256(b).hexdigest() != man[n][1]:
            raise ValueError(f"{n} differs from the remote manifest")
    if sums_name not in blobs:
        raise ValueError(f"the tar has no node {sums_name}")
    node = {}
    for ln in blobs.pop(sums_name).decode().splitlines():
        digest, name = ln.split("  ", 1)
        if name in node or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(f"{sums_name} line {ln!r} is not one new digest and name")
        node[name] = digest
    if set(node) != set(blobs) or any(man[n][1] != node[n] for n in blobs):
        raise ValueError(f"the products differ from the node's {sums_name}")
    for n, b in blobs.items():
        (dest / n).write_bytes(b)
    (dest / "SHA256SUMS").write_text("".join(f"{node[n]}  {n}\n" for n in sorted(blobs)))
    return dict(node)


def sacct_steps(sacct_p, jid: str) -> dict:
    """The pilot's sacct (JobID|JobName|State|ExitCode|ElapsedRaw|MaxRSS|NodeList|AllocTRES): the job's elapsed (s)
    and billed nodes, and each step's elapsed and MaxRSS (KiB), steps 0..3 = lanes 1..4."""
    out = {"job_elapsed_s": None, "job_nodes": None, "steps": {}}
    for ln in lines(sacct_p):
        f = ln.split("|")
        if len(f) < 8:
            raise ValueError(f"short sacct row {ln!r}")
        if f[0] == jid:
            out["job_elapsed_s"], out["job_nodes"] = int(f[4]), jobs.billing_nodes(f[7])
        m = re.fullmatch(rf"{jid}\.(\d+)", f[0])
        if m:
            rss = f[5].strip()
            k = float(rss[:-1]) * {"K": 1, "M": 2 ** 10, "G": 2 ** 20}[rss[-1]] if rss and rss[-1] in "KMG" else float(rss or 0)
            if not k > 0:
                raise ValueError(f"step {m[1]} has no positive MaxRSS ({rss!r}); the lanes cannot be priced")
            out["steps"][int(m[1])] = {"elapsed_s": int(f[4]), "maxrss_kb": k}
    if out["job_elapsed_s"] is None or sorted(out["steps"]) != [0, 1, 2, 3]:
        raise ValueError("the pilot's sacct lacks the job row or its four lane steps")
    return out


def cmd_pilot_verdict(cfg, tar_p, sacct_p, jid, deploy_head, dest) -> int:
    import numpy as np
    import ibucov_f_readout as ro
    sa = sacct_steps(sacct_p, jid)
    extract(tar_p, Path(dest), f"SHA256SUMS-{jid}")
    bound = {"jobs": [jid], "deploy_head": deploy_head}
    pc = ro.pilot_check(Path(dest), bound, np.asarray(cfg["rep"], bool))
    lanes = jobs.pilot_lanes()
    secs = {n: float(pc["seconds"][n]) for lane in lanes for n in lane}
    kinds = {}
    for n, s in secs.items():
        kinds.setdefault(jobs.kind_of(n), []).append(s)
    charge = sa["job_elapsed_s"] / 3600 * sa["job_nodes"]
    per = jobs.lane_share_node_h(secs)                                      # amendment 3: rule 1's rate
    declared = jobs.per_unit_node_h(sa["job_elapsed_s"] / 3600, {k: sum(v) for k, v in kinds.items()},
                                    {k: len(v) for k, v in kinds.items()})  # section 5's formula, printed beside it
    wall = {k: max(v) for k, v in kinds.items()}
    rss = {f"step{i}": sa["steps"][i]["maxrss_kb"] for i in range(4)}       # every step: the worst decides
    allowed = jobs.lanes_allowed(rss)
    units = [u for T in jobs.TUNES_ORDER for u in jobs.tune_units(T, *bands_and_laterals())]
    r = jobs.reprice(per, wall, units, charge, pc["pass"], allowed)
    print(json.dumps({"pilot_check": pc, "node_h_per_unit_lane_share": per, "node_h_per_unit_declared_formula": declared,
                      "upper_x_1.25": {k: jobs.REPRICE_FACTOR * v for k, v in jobs.UPPER.items()},
                      "wall_s": wall, "maxrss_kb": rss, "lanes_allowed": allowed, "pilot_charge_node_h": charge,
                      "reprice": r}, indent=1))
    return go(f"pilot passes; bulk held {r['held_node_h']:.2f} <= cap {r['cap']}") if not r["stop"] else no(
        f"STOP and reprice: rule1 {sorted(r['rule1_over'])}, held {r['held_node_h']:.2f} vs cap {r['cap']}, "
        f"pilot controls {'pass' if pc['pass'] else 'FAIL'}")


def bands_and_laterals():
    sys.path.insert(0, str(HERE.parents[6] / "2d-unfolding" / "cov2d"))
    import cov2d as c
    return c.BANDS, c.LATERAL_BANDS


def cmd_pilot_sbatch(cfg, deploy_head) -> int:
    if not re.fullmatch(r"[0-9a-f]{40}", deploy_head):
        return no("DEPLOY_HEAD must be a full 40-hex commit")
    cfg_path = f"{cfg['namespace']}/deploy/{HERE_REL}/config.json"
    text = jobs.sbatch("ibucovf_pilot", jobs.pilot_lanes(), jobs.PILOT_LIMIT, cfg_path, deploy_head,
                       f"{cfg['namespace']}/out")
    anchor = "set -eo pipefail\n"
    if text.count(anchor) != 1:
        return no("the job script has no single 'set -eo pipefail' line")
    print(text.replace(anchor, anchor + f"export IBUCOVF_PYTHON={PYTHON}\n"), end="")
    return 0


def main(argv) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    m, a = argv[1], argv[2:]
    try:
        if m == "fence" and len(a) == 3:
            return cmd_fence(*a)
        if m == "submit" and len(a) == 4:
            return cmd_submit(*a)
        if m == "run1-tree" and len(a) == 1:
            return cmd_run1_tree(a[0])
        cfg = json.loads(Path(a[0]).read_text()) if a else None
        if m == "purge" and len(a) == 2:
            return cmd_purge(cfg, a[1])
        if m == "quota" and len(a) == 3:
            return cmd_quota(cfg, a[1], a[2])
        if m == "staged" and len(a) == 2:
            return cmd_staged(cfg, a[1])
        if m == "plan" and len(a) == 2:
            return cmd_plan(cfg, a[1])
        if m == "remap-args" and len(a) == 1:
            return cmd_remap_args(cfg)
        if m == "remapped" and len(a) == 2:
            return cmd_remapped(cfg, a[1])
        if m == "pilot-verdict" and len(a) == 6:
            return cmd_pilot_verdict(cfg, *a[1:])
        if m == "pilot-sbatch" and len(a) == 2:
            return cmd_pilot_sbatch(cfg, a[1])
    except Exception as e:      # noqa: BLE001  every failure refuses (rc 9); never a traceback that reads as a pass
        return no(f"{type(e).__name__}: {e}")
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
