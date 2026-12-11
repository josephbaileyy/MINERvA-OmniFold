#!/usr/bin/env python3
"""Fix study step (iv), the T0 cells: the queue, its smoke, its per-node shards and the product list
(STEP4-T0-INTERFACE-SPEC.md §1, §2.3, §3 W3, §9 Q1/Q6; AMENDMENT-1 §A).

    fs4_t0_queue.py --root <fs4 root> --out <dir> [--sums <file>]

Every row is ONE unfold (AMENDMENT-1 §A(1)): the committed S rows' pairs and C3 rows' pseudo-seeds are split one per
row. Otherwise a row is its committed source row with only §2.3's columns changed: the staged ``--npz``/``--bkg``, the
staged ``--bank``/``--detector-dir``, ``--tag`` and ``--out`` under the root, the entry point (``fs4_t0_entry.py``),
and, for the (T0,B0) C3 rows, ``--candidate B0``. The sources are the committed files, pinned below; the staged
paths come from ``relocation.json`` through ``fs4_t0_entry.roots``.

Writes, under <dir>:

* ``queue.tsv``: all 117 rows, the 16 smoke rows first (id, unfolds = 1, script, argv; the bound runner's format);
* ``smoke.tsv``: the smoke's 16 rows: §5's and AMENDMENT-1's 8 (the witnesses, both E_sig, one (T0,B0) S unfold), then
  the first row of every input class (``input_class``) those 8 do not cover (the T0 fix of 2026-12-10, LR's
  pre-position 1: 62963719's six failures were rows of a class the smoke never ran);
* ``truth-control.tsv``: the one line the bound truth control reads (FD-STAB ADDENDUM-A1 §2; Q6), FD-STAB's
  ``closure_nuwro`` row run through the bound probe directly, with only the §2.3 path columns changed;
* ``smoke-2-<k>.tsv`` (k = 0, 1): the smoke's rows on its 2 debug nodes, at most 8 per node (one round);
* ``shard-<n>-<k>.tsv``, for n = 8 nodes (k = 0..7) and for n = 1 (k = 0): the 101 other rows, disjoint, by
  longest-first assignment (AMENDMENT-1 §A(2)). The full run uses n = 8 (the compute-director's ruling of 2026-12-10:
  regular QOS, 0:45); n = 1 is the coded fallback, the derived job at one node;
* ``products.tsv``: one line per product (cell, family, name, role, task id, path under the root, reused path).

``--sums`` also writes a sha256sum list of those files. The committed list, ``fs4_t0_queue.sha256``, is made at
``ROOT``, the root the GO names. The job checks the files it reads against it before anything runs, and a test
requires it to equal this generator's output at ``ROOT``. A GO at another root regenerates it.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import fs4_t0_entry as entry  # noqa: E402

PKG = entry.PKG
S5E_TASKS = "docs/orchestration/state/s5e/cand-assess-tasks.tsv"
S5E_TASKS_SHA256 = "3d65e628432f40a2804cc90646d52242c9381e085dc5c3b7bf2d01c3520c3c6a"
FDSTAB_SUMS = f"{PKG}/fd/receipts-stab-a1r/full/SHA256SUMS"
FDSTAB_SUMS_SHA256 = "e2c35e55402b809f522c86f597df20b058fc0c49596b9595448c4a944be333ee"
S5E_INVENTORY = "docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/INVENTORY.sha256"
S5E_INVENTORY_SHA256 = "267c6c7cd2ad22bb857e024c382a75b29d1079845cbf692c97ff6e315ab85666"
SCRIPT = "fs4_t0_entry.py"
NODE_SETS = (8, 1)  # the full run's node counts: the ruled 8 and the one-node fallback
SMOKE_NODES = 2  # the smoke's debug nodes (T0 fix): one round of at most LANES rows per node, and the multi-node placement
LANES = 8
C3_SEEDS = range(800000, 800040)
C3_SOURCES = tuple(f"aN_s{s}" for s in range(800000, 800040, 5))
WITNESS_S = (1, 4)  # §5's j1, and AMENDMENT-1's last member of a committed group of four
WITNESS_C3 = (800000, 800004)  # §5's s800000, and AMENDMENT-1's last member of a committed group of five
TRUTH_CONTROL_TASK = "stab_control_closure_closure_nuwro"  # estimator_stability_probe.TRUTH_CONTROL_TASK
# Longest-first weights, seconds per unfold on 8 lanes: FD-STAB's full run (fd/receipts-stab-a1r/full/records): the
# control closures' mean 567 s, rounded up to the 660 s unit, and its single-jitter task 522 s; s5e amendment 3's 330 s.
WEIGHT_S = {"B": 660, "E": 660, "S": 522, "C3": 330}


class Refusal(Exception):
    pass


def input_class(cols: list[str], repo: Path) -> tuple:
    """What a queue row reads, as a class: its entry and mode, signal-only or not, its hypothesis file's schema, and
    its alternative truth. The install (B0 or R) is not part of it: both run in the 8 base smoke rows, and it changes
    the estimator, not what the row opens. A hypothesis is read from the repo; an absolute one names a cluster file."""
    a = cols[3:]
    sep = a.index("--")
    ent, rest = a[sep + 1], a[sep + 2:]
    mode = rest[2] if ent == entry.PROBE else None
    opt = lambda k: rest[rest.index(k) + 1] if k in rest else None  # noqa: E731
    hyp = opt("--hypothesis")
    if hyp is None:
        schema = None
    elif hyp.startswith("/"):
        schema = "CLUSTER"
    else:
        schema = json.loads((repo / hyp).read_text()).get("schema")
    return ent, mode, "--signal-only" in a[:sep], schema, opt("--alternative-truth")


def read_rows(path: Path) -> dict[str, list[str]]:
    return {c[0]: c for c in (l.split("\t") for l in path.read_text().splitlines() if l and not l.startswith("#"))}


def set_opt(argv: list[str], opt: str, value: str) -> list[str]:
    """The source row's one occurrence of ``opt`` (a separate token) given ``value``."""
    if argv.count(opt) != 1:
        raise Refusal(f"{opt} occurs {argv.count(opt)} times in a source row")
    out = list(argv)
    out[out.index(opt) + 1] = value
    return out


def set_pairs(argv: list[str], pair: str) -> list[str]:
    hits = [i for i, t in enumerate(argv) if t.startswith("--pairs=")]
    if len(hits) != 1 or "--pairs" in argv:
        raise Refusal("a stability source row names --pairs= once")
    out = list(argv)
    out[hits[0]] = f"--pairs={pair}"
    return out


def source_pairs(argv: list[str]) -> list[str]:
    return next(t for t in argv if t.startswith("--pairs=")).split("=", 1)[1].split(",")


def staged_paths(argv: list[str], staged: dict, closure: bool) -> list[str]:
    argv = set_opt(set_opt(argv, "--npz", staged["npz"]), "--bkg", staged["bkg"])
    if closure:
        argv = set_opt(set_opt(argv, "--bank", staged["bank"]), "--detector-dir", staged["detector_dir"])
    return argv


def probe_tail(src: list[str]) -> tuple[str, list[str]]:
    """(mode, runner argv) of a committed probe row: id, unfolds, script, --candidate control <mode> -- argv."""
    if src[2] != "estimator_stability_probe.py" or src[3:5] != ["--candidate", "control"] or src[6] != "--":
        raise Refusal(f"{src[0]} is not a control probe row")
    return src[5], src[7:]


def build(repo: Path, root: str) -> dict:
    root = root.rstrip("/")
    staged = entry.roots(repo)
    fd = read_rows(entry._pinned(repo, entry.FDSTAB_QUEUE, entry.FDSTAB_QUEUE_SHA256))
    s5e = read_rows(entry._pinned(repo, S5E_TASKS, S5E_TASKS_SHA256))
    sums = {l.split()[1]: l.split()[0] for l in
            entry._pinned(repo, FDSTAB_SUMS, FDSTAB_SUMS_SHA256).read_text().splitlines() if l.strip()}
    inv = {l.split()[1]: l.split()[0] for l in
           entry._pinned(repo, S5E_INVENTORY, S5E_INVENTORY_SHA256).read_text().splitlines() if l.strip()}
    fd_root = fd["stab_control_stability_00"][fd["stab_control_stability_00"].index("--out") + 1]
    fd_root = fd_root[: fd_root.index("/runs/control/")]  # the FD-STAB root, from its own line
    rows, products = [], []

    def add(tid, family, cell, name, role, argv, relpath, reuses="", install=None, signal_only=False):
        head = ["--install", install or ("B0" if cell == "T0B0" else "R")] + (["--signal-only"] if signal_only else [])
        rows.append({"id": tid, "family": family, "cols": [tid, "1", SCRIPT, *head, "--", *argv]})
        products.append([cell, family, name, role, tid, relpath, reuses])

    stab = [fd[f"stab_control_stability_{i:02d}"] for i in range(14)]
    pair_source = {}
    for src in stab:
        for p in source_pairs(src):
            if p in pair_source:
                raise Refusal(f"pair {p} is in two source rows")
            pair_source[p] = src
    expect = ["-:-"] + [f"-:{j}" for j in range(1, 52)]
    if sorted(pair_source) != sorted(expect):
        raise Refusal("the stability source rows are not base + jitters 1-51")

    def s_row(pair, cell, tag, out_rel):
        mode, argv = probe_tail(pair_source[pair])
        argv = staged_paths(set_pairs(argv, pair), staged, False)
        argv = set_opt(set_opt(argv, "--tag", tag), "--out", f"{root}/{out_rel}")
        j = pair.split(":")[1]
        return ["estimator_stability_probe.py", "--candidate", "control", mode, "--", *argv], \
            f"{out_rel}/{tag}_b-_j{j}.npz", j

    def b_row(name, tag, out_rel):
        mode, argv = probe_tail(fd[f"stab_control_closure_{name}"])
        argv = staged_paths(argv, staged, True)
        argv = set_opt(set_opt(argv, "--tag", tag), "--out", f"{root}/{out_rel}")
        seed = argv[argv.index("--pseudo-seeds") + 1].split(":")[0]
        return ["estimator_stability_probe.py", "--candidate", "control", mode, "--", *argv], f"{out_rel}/{tag}_s{seed}.npz"

    def c3_row(seed, candidate, out_rel):
        src = s5e[f"aN_s{seed - (seed - 800000) % 5}"]
        if src[1:5] != ["s5e_candidate.py", "--candidate", "R", "--"]:
            raise Refusal(f"{src[0]} is not an s5e candidate R row")
        argv = src[5:]
        lo, hi = (int(v) for v in argv[argv.index("--pseudo-seeds") + 1].split(":"))
        if not lo <= seed <= hi:
            raise Refusal(f"seed {seed} is not in {src[0]}")
        argv = set_opt(argv, "--pseudo-seeds", f"{seed}:{seed}")
        argv = set_opt(staged_paths(argv, staged, False), "--out", f"{root}/{out_rel}")
        truth, amp = argv[argv.index("--truth") + 1], float(argv[argv.index("--amplitude") + 1])
        return ["s5e_candidate.py", "--candidate", candidate, "--", *argv], f"{out_rel}/{truth}_a{amp:g}_s{seed}.npz", \
            src[5:][src[5:].index("--out") + 1]

    # the smoke (§5; AMENDMENT-1 §A(1)): the witnesses, both E_sig, and one (T0,B0) S unfold
    for j in WITNESS_S:
        argv, rel, _ = s_row(f"-:{j}", "T0R", "fs4_T0R_w_S", "runs/T0R/witness/S")
        add(f"fs4_T0R_w_stability_j{j}", "S", "T0R", f"j{j}", "witness", argv, rel,
            f"{fd_root}/runs/control/stability/stab_control_b-_j{j}.npz")
    argv, rel = b_row("nominal", "fs4_T0R_w_B_nominal", "runs/T0R/witness/B")
    add("fs4_T0R_w_B_nominal", "B", "T0R", "nominal", "witness;E_bkg", argv, rel,
        f"{fd_root}/runs/control/closure/nominal/stab_control_nominal_s991000.npz")
    for seed in WITNESS_C3:
        argv, rel, src_out = c3_row(seed, "R", "runs/T0R/witness/C3")
        add(f"fs4_T0R_w_C3_s{seed}", "C3", "T0R", f"s{seed}", "witness", argv, rel,
            f"{src_out}/{Path(rel).name}")
    for cell in ("T0R", "T0B0"):
        argv, rel = b_row("nominal", f"fs4_{cell}_esig", f"runs/{cell}/esig")
        add(f"fs4_{cell}_E_sig", "E", cell, "E_sig", "E_sig", argv, rel, signal_only=True)
    smoke_b0 = "fs4_T0B0_stability_j01"
    # the (T0,B0) cell's 111
    for pair in expect:
        argv, rel, j = s_row(pair, "T0B0", "fs4_T0B0", "runs/T0B0/stability")
        tid = "fs4_T0B0_stability_base" if j == "-" else f"fs4_T0B0_stability_j{int(j):02d}"
        add(tid, "S", "T0B0", "base" if j == "-" else f"j{j}", "", argv, rel)
    import estimator_stability_probe as esp
    for name, *_ in esp.CLOSURES:
        argv, rel = b_row(name, f"fs4_T0B0_{name}", f"runs/T0B0/closure/{name}")
        add(f"fs4_T0B0_B_{name}", "B", "T0B0", name, "E_bkg" if name == "nominal" else "", argv, rel)
    for seed in C3_SEEDS:
        argv, rel, _ = c3_row(seed, "B0", "runs/T0B0/c3")
        add(f"fs4_T0B0_C3_s{seed}", "C3", "T0B0", f"s{seed}", "", argv, rel)

    smoke_ids = [r["id"] for r in rows[:7]] + [smoke_b0]
    covered = {input_class(r["cols"], repo) for r in rows if r["id"] in smoke_ids}
    for r in rows:  # queue order: the first row of each class the base smoke does not cover
        c = input_class(r["cols"], repo)
        if c not in covered:
            covered.add(c)
            smoke_ids.append(r["id"])
    order = smoke_ids + [r["id"] for r in rows if r["id"] not in smoke_ids]
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != len(rows):
        raise Refusal("two rows share a task id")
    rest = [by_id[i] for i in order[len(smoke_ids):]]
    shards = {n: longest_first(rest, n) for n in NODE_SETS}
    if len(smoke_ids) > SMOKE_NODES * LANES:
        raise Refusal(f"the smoke's {len(smoke_ids)} rows do not fit one round on {SMOKE_NODES} nodes of {LANES} lanes")
    smoke_shards = longest_first([by_id[i] for i in smoke_ids], SMOKE_NODES, LANES)
    reused = {}
    for p in products:
        if p[6].startswith(fd_root + "/"):
            reused[p[6]] = sums.get(p[6][len(fd_root) + 1:])
        elif p[6]:
            reused[p[6]] = inv.get(p[6])
    if any(v is None for v in reused.values()):
        raise Refusal(f"a witness's reused product is in no committed record: {[k for k, v in reused.items() if v is None]}")
    tc_src = fd[TRUTH_CONTROL_TASK]
    mode, tc_argv = probe_tail(tc_src)
    tc_argv = set_opt(staged_paths(tc_argv, staged, True), "--out", f"{root}/truth-control-unused")
    tc = [TRUTH_CONTROL_TASK, tc_src[1], tc_src[2], *tc_src[3:7], *tc_argv]
    return {"order": order, "rows": by_id, "smoke": smoke_ids, "shards": shards, "smoke_shards": smoke_shards,
            "products": products, "truth_control": tc, "reused_sha256": reused}


def longest_first(rows: list, n: int, cap: int | None = None) -> list[list[str]]:
    """The rows' ids on n nodes, longest first (AMENDMENT-1 §A(2)), each to the least-loaded node with fewer than
    ``cap`` rows (stable: queue order among equals)."""
    load, out = [0] * n, [[] for _ in range(n)]
    for r in sorted(rows, key=lambda r: -WEIGHT_S[r["family"]]):
        k = min((i for i in range(n) if cap is None or len(out[i]) < cap), key=lambda i: (load[i], i))
        out[k].append(r["id"])
        load[k] += WEIGHT_S[r["family"]]
    return out


ROOT = "/pscratch/sd/j/josephrb/fs4-20261210b"  # the rerun's root (T0 fix §7 addendum); fs4_t0_queue.sha256 is made at it
SUMS = "fs4_t0_queue.sha256"


def tsv(lines) -> str:
    return "".join("\t".join(l) + "\n" for l in lines)


def write(q: dict, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    rows = q["rows"]
    (out / "queue.tsv").write_text(tsv(rows[i]["cols"] for i in q["order"]))
    (out / "smoke.tsv").write_text(tsv(rows[i]["cols"] for i in q["smoke"]))
    for k, ids in enumerate(q["smoke_shards"]):
        (out / f"smoke-{SMOKE_NODES}-{k}.tsv").write_text(tsv(rows[i]["cols"] for i in ids))
    (out / "truth-control.tsv").write_text(tsv([q["truth_control"]]))
    for n, sets in q["shards"].items():
        for k, ids in enumerate(sets):
            (out / f"shard-{n}-{k}.tsv").write_text(tsv(rows[i]["cols"] for i in ids))
    (out / "products.tsv").write_text(tsv(q["products"]))
    return {"files": sorted(p.name for p in out.glob("*.tsv")),"rows": len(q["order"]), "smoke": len(q["smoke"]),
            "smoke_shards": [len(s) for s in q["smoke_shards"]], "shards": {n: [len(s) for s in v] for n, v in q["shards"].items()},
            "products": len(q["products"]), "out": str(out)}


def sums(out: Path, names: list[str]) -> str:
    """sha256sum's format: one "<sha256>  <name>" line per file, in name order."""
    return "".join(f"{entry.sha256_path(out / n)}  {n}\n" for n in sorted(names))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--root", required=True, help="the fs4 root the compute-director names")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--sums", type=Path, default=None, help="also write a sha256sum list of the written files here")
    a = ap.parse_args(argv)
    try:
        summary = write(build(_ND.parent, a.root), a.out)
        if a.sums is not None:
            a.sums.write_text(sums(a.out, summary["files"]))
        print(json.dumps(summary))
    except (Refusal, entry.Refusal) as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
