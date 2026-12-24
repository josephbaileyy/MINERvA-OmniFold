#!/usr/bin/env python3
"""Fix study step (iv), the T1 cells: the prep queue, the run queues, the row-to-prep-key map and the product list
(STEP4-T1-INTERFACE-SPEC.md §3, §4, §6 W-T1d; T1 errata E1 and E2).

    fs4_t1_queue.py --root <T1 root> --out <dir> [--sums <file>]

Every row is a T0 row (fs4_t0_queue's rules: one unfold per row, the committed source row with only the staged paths,
tag and out changed) entered through ``fs4_t1_entry.py``:

* ``prep.tsv``: one prep row per member key (spec §2): ``S`` (the stability base, ``--reuse-step3``: step (iii)'s E1
  set is reused in place when its member and INDEX match), ``B_<name>`` for the 18 closures, ``E_sig`` (the nominal
  closure, signal-only) and ``C3_s<seed>`` for the 40 C3 experiments. 60 rows; each builds or reuses one set under the
  root. The prep job then composes ``members.json`` from their receipts and ``rows.json``;
* ``rows.json``: every run row's task id -> its prep key (the member rule's input; a row whose base construction is
  not its key's member refuses at run time);
* ``run.tsv``: the 202 new unfolds: (T1,R) 91 = the S base (the credit's bitwise witness, §4) and jitters 21-51, the
  18 closures, the 40 C3 experiments and E_sig; (T1,B0) 111 = S base + 1-51, the 18 closures, the 40 C3 and E_sig;
* ``job-<k>.tsv`` (run jobs, at most 10 nodes and 64 rows each, in run.tsv's order) and ``job-<k>-node-<i>.tsv`` (the
  rows of one node, by T1 erratum 8's layout: below); ``prep-node-<i>.tsv`` (the 60 prep rows, 8 per node);
* ``job-fallback.tsv`` and ``job-fallback-node-<i>.tsv``: the credit fallback, (T1,R)'s jitters 1-20, 4 per node, run
  only if §4's credit fails (the 222 line; the base is already a run row). sbatch_fs4_t1.sh runs each job file as
  ``run <k>``;
* ``products.tsv``: one line per T1 product in T0's seven columns as fs4t1_manifest.py reads them (cell, family, name,
  role, task id, path under the root, reuses). Roles: ``witness`` on (T1,R)'s S base, the credit's bitwise witness,
  whose reuses column is step (iii)'s base it reruns; ``E_bkg`` on each cell's B nominal; ``E_sig``; else empty.

``fs4_t1_queue.py list --root ROOT --set {main,fallback} --out FILE`` (the readout job's first step) writes the list
fs4t1_manifest.py builds from: the nine columns agreed with fs4-readout (T0's seven, then member and edges, from
members.json at the root). ``main`` holds the run rows (step (iii)'s 21 are credited, not listed); ``fallback`` holds
those and the 20 fallback rows, with the base an ordinary row (the 222 line has no witness).

**Placement (T1 erratum 8).** Every run row is in one of two memory classes with a declared peak (PEAKS_GIB): the
stability rows and all others, R and B0 alike, because T1 runs both inside step (iii)'s layer. On every
node 1.25 x the sum of its rows' peaks is at most 240 GiB, with at most 8 rows. LAYOUT and FALLBACK_LAYOUT say how many
rows of each class a node holds; rows fill the places in their order in the row list, so the same input gives the same
files. ``check_nodes`` refuses, and nothing is written, if a node breaks the rule, a job has more than 64 rows, or a row
is missing or repeated.

``--sums`` also writes a sha256sum list of those files; the committed list ``fs4_t1_queue.sha256`` is made at ``ROOT``.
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
import fs4_t0_queue as Q0  # noqa: E402

SCRIPT = "fs4_t1_entry.py"
ROOT = "/pscratch/sd/j/josephrb/fs4-t1-20261222"  # the T1 rerun's fresh root; fs4_t1_queue.sha256 is made at it
SUMS = "fs4_t1_queue.sha256"
LANES, MAX_JOB, JOB_NODES = 8, 64, 10
# T1 erratum 8 (fix-study-20261209/step4/STEP4-T1-INTERFACE-SPEC-ERRATUM-8.md), section 2. The classes, their declared
# peaks and what was measured in T1's layer (GNU time's peak, GiB; fs4-t1-fleet-20261220/receipts/memory-20261222 and
# fetch-pilot-20261223T052137Z). T0's peaks (15.8 and 11.5) say nothing about T1: erratum 7 declared 15.9 and 11.6 from them, and the pilot ran
# out of memory
CLASSES = ("stability", "other")
PEAKS_GIB = {"stability": 44.0,  # 43.62: R, step (iii)'s 20 jitters of job 62950872; 43.32 (R) and 43.42 (B0) in T1's pilot
             "other": 29.3}      # 29.20: R, T1's 32 finished tasks; B0: the second pilot measures it
MARGIN, NODE_GIB = 1.25, 240.0  # on every node: MARGIN x the sum of its rows' declared peaks <= NODE_GIB
LAYOUT = ((23, (3, 2)), (12, (1, 5)), (3, (1, 4)))  # (nodes, rows of each class): the 202 main rows on 38 nodes
FALLBACK_LAYOUT = ((5, (4, 0)),)  # the 20 fallback rows
STEP3 = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step3/rerun"
STEP3_SUMS = f"{STEP3}/receipts/fetch-62950872/root/logs/SHA256SUMS"
STEP3_SUMS_SHA256 = "88e6c2bc98e7680b7aef7c32d7c92ea7337bfaa06c6ff7dec4576f58a2968818"
STEP3_ROOT = "/pscratch/sd/j/josephrb/pfbs-20261210"  # the rerun 62950872's root (the T1 GO's ruling (A))
CREDITED = ["-"] + [str(j) for j in range(1, 21)]  # step (iii)'s E1 base and jitters 1-20


class Refusal(Exception):
    pass


def place(rows: list, cls: dict, layout: tuple) -> list[list]:
    """The rows of each node of ``layout``: every class's rows fill its places in the row list's order."""
    left = {c: [r for r in rows if cls[r[0]] == c] for c in CLASSES}
    out = []
    for n, counts in layout:
        for _ in range(n):
            node = []
            for c, k in zip(CLASSES, counts):
                if len(left[c]) < k:
                    raise Refusal(f"the layout needs more {c} rows than there are")
                node += left[c][:k]
                left[c] = left[c][k:]
            out.append(node)
    over = {c: len(v) for c, v in left.items() if v}
    if over:
        raise Refusal(f"the layout leaves rows without a node: {over}")
    return out


def check_nodes(rows: list, jobs: list, cls: dict) -> None:
    """Refuse unless ``jobs`` (each a list of nodes, each a list of rows) hold every row of ``rows`` exactly once, no
    job has more than MAX_JOB rows, and every node holds 1 to LANES rows within T1 erratum 8's memory rule."""
    for k, job in enumerate(jobs):
        if sum(len(n) for n in job) > MAX_JOB:
            raise Refusal(f"job {k} has {sum(len(n) for n in job)} rows, more than {MAX_JOB}")
        for i, node in enumerate(job):
            if not 1 <= len(node) <= LANES:
                raise Refusal(f"job {k} node {i} has {len(node)} rows, not 1 to {LANES}")
            need = MARGIN * sum(PEAKS_GIB[cls[r[0]]] for r in node)
            if need > NODE_GIB:
                raise Refusal(f"job {k} node {i} needs {need:.1f} GiB with the margin, more than {NODE_GIB:g}")
    if sorted(r for job in jobs for n in job for r in n) != sorted(rows):
        raise Refusal("the nodes do not hold every row exactly once")


def build(repo: Path, root: str) -> dict:
    root = root.rstrip("/")
    staged = entry.roots(repo)
    fd = Q0.read_rows(entry._pinned(repo, entry.FDSTAB_QUEUE, entry.FDSTAB_QUEUE_SHA256))
    s5e = Q0.read_rows(entry._pinned(repo, Q0.S5E_TASKS, Q0.S5E_TASKS_SHA256))
    step3 = {l.split()[1]: l.split()[0] for l in
             entry._pinned(repo, STEP3_SUMS, STEP3_SUMS_SHA256).read_text().splitlines() if l.strip()}
    import estimator_stability_probe as esp
    names = [c[0] for c in esp.CLOSURES]
    if len(names) != 18 or "nominal" not in names:
        raise Refusal(f"the closures are {len(names)}, not FD-STAB's 18 with nominal")

    pair_source = {}
    for i in range(14):
        src = fd[f"stab_control_stability_{i:02d}"]
        for p in Q0.source_pairs(src):
            pair_source[p] = src
    if sorted(pair_source) != sorted(["-:-"] + [f"-:{j}" for j in range(1, 52)]):
        raise Refusal("the stability source rows are not base + jitters 1-51")

    def s_argv(pair, tag, out):
        mode, argv = Q0.probe_tail(pair_source[pair])
        argv = Q0.staged_paths(Q0.set_pairs(argv, pair), staged, False)
        argv = Q0.set_opt(Q0.set_opt(argv, "--tag", tag), "--out", out)
        return ["estimator_stability_probe.py", "--candidate", "control", mode, "--", *argv]

    def b_argv(name, tag, out):
        mode, argv = Q0.probe_tail(fd[f"stab_control_closure_{name}"])
        argv = Q0.set_opt(Q0.set_opt(Q0.staged_paths(argv, staged, True), "--tag", tag), "--out", out)
        return ["estimator_stability_probe.py", "--candidate", "control", mode, "--", *argv], \
            argv[argv.index("--pseudo-seeds") + 1].split(":")[0]

    def c3_argv(seed, candidate, out):
        src = s5e[f"aN_s{seed - (seed - 800000) % 5}"]
        if src[1:5] != ["s5e_candidate.py", "--candidate", "R", "--"]:
            raise Refusal(f"{src[0]} is not an s5e candidate R row")
        argv = Q0.set_opt(src[5:], "--pseudo-seeds", f"{seed}:{seed}")
        argv = Q0.set_opt(Q0.staged_paths(argv, staged, False), "--out", out)
        truth, amp = argv[argv.index("--truth") + 1], float(argv[argv.index("--amplitude") + 1])
        return ["s5e_candidate.py", "--candidate", candidate, "--", *argv], f"{truth}_a{amp:g}_s{seed}.npz"

    def t0(install, argv, esig=False):
        return ["--install", install] + (["--signal-only"] if esig else []) + ["--", *argv]

    # ------------------------------------------------------------------------------------------------- prep
    prep = []

    def add_prep(key, argv, reuse=False):
        prep.append([key, "1", SCRIPT, "prep", "--root", root, "--key", key] + (["--reuse-step3"] if reuse else [])
                    + ["--", *argv])

    pu = f"{root}/prep-unused"
    add_prep("S", t0("R", s_argv("-:-", "fs4_T1_prep_S", f"{pu}/S")), reuse=True)
    for name in names:
        add_prep(f"B_{name}", t0("R", b_argv(name, f"fs4_T1_prep_{name}", f"{pu}/B_{name}")[0]))
    add_prep("E_sig", t0("R", b_argv("nominal", "fs4_T1_prep_esig", f"{pu}/E_sig")[0], esig=True))
    for seed in Q0.C3_SEEDS:
        add_prep(f"C3_s{seed}", t0("R", c3_argv(seed, "R", f"{pu}/C3_s{seed}")[0]))

    # -------------------------------------------------------------------------------------------------- run
    run, fallback, rows, products = [], [], {}, []

    def add_run(target, tid, key, cell, family, name, role, argv, rel, credited=""):
        target.append([tid, "1", SCRIPT, "run", "--root", root, "--task-id", tid, "--", *argv])
        rows[tid] = key
        products.append([cell, family, name, role, tid, rel, credited])

    for cell, install in (("T1R", "R"), ("T1B0", "B0")):
        for pair in ["-:-"] + [f"-:{j}" for j in range(1, 52)]:
            j = pair.split(":")[1]
            tid = f"fs4_{cell}_stability_" + ("base" if j == "-" else f"j{int(j):02d}")
            out = f"runs/{cell}/stability"
            argv = t0(install, s_argv(pair, f"fs4_{cell}", f"{root}/{out}"))
            rel = f"{out}/fs4_{cell}_b-_j{j}.npz"
            credited = f"{STEP3_ROOT}/runs/E1/pfb_E1_b-_j{j}.npz" if cell == "T1R" and j in CREDITED else ""
            if credited and f"runs/E1/pfb_E1_b-_j{j}.npz" not in step3:
                raise Refusal(f"step (iii)'s product for j {j} is not in its committed SHA256SUMS")
            if cell == "T1R" and j in CREDITED and j != "-":
                add_run(fallback, tid, "S", cell, "S", f"j{j}", "", argv, rel)
            else:
                add_run(run, tid, "S", cell, "S", "base" if j == "-" else f"j{j}",
                        "witness" if credited else "", argv, rel, credited)
        for name in names:
            out = f"runs/{cell}/closure/{name}"
            argv, seed = b_argv(name, f"fs4_{cell}_{name}", f"{root}/{out}")
            add_run(run, f"fs4_{cell}_B_{name}", f"B_{name}", cell, "B", name, "E_bkg" if name == "nominal" else "",
                    t0(install, argv), f"{out}/fs4_{cell}_{name}_s{seed}.npz")
        out = f"runs/{cell}/esig"
        argv, seed = b_argv("nominal", f"fs4_{cell}_esig", f"{root}/{out}")
        add_run(run, f"fs4_{cell}_E_sig", "E_sig", cell, "E", "E_sig", "E_sig", t0(install, argv, esig=True),
                f"{out}/fs4_{cell}_esig_s{seed}.npz")
        for seed in Q0.C3_SEEDS:
            out = f"runs/{cell}/c3"
            argv, name = c3_argv(seed, install, f"{root}/{out}")
            add_run(run, f"fs4_{cell}_C3_s{seed}", f"C3_s{seed}", cell, "C3", f"s{seed}", "", t0(install, argv),
                    f"{out}/{name}")
    ids = [r[0] for r in run + fallback]
    if len(set(ids)) != len(ids) or len({p[0] for p in prep}) != len(prep):
        raise Refusal("two rows share an id")
    if len(prep) != 60 or len(run) != 202 or len(fallback) != 20:
        raise Refusal(f"the counts are prep {len(prep)}, run {len(run)}, fallback {len(fallback)}; not 60, 202, 20")
    cls = {p[4]: "stability" if p[1] == "S" else "other" for p in products}
    placed = place(run, cls, LAYOUT)
    jobs = [placed[i:i + JOB_NODES] for i in range(0, len(placed), JOB_NODES)]
    q = {"prep": prep, "run": run, "fallback": fallback, "rows": rows, "products": products, "jobs": jobs,
         "fallback_nodes": place(fallback, cls, FALLBACK_LAYOUT), "classes": cls}
    check(q)
    return q


def check(q: dict) -> None:
    check_nodes(q["run"], q["jobs"], q["classes"])
    check_nodes(q["fallback"], [q["fallback_nodes"]], q["classes"])


def nodes(rows: list) -> list[list]:
    return [rows[i:i + LANES] for i in range(0, len(rows), LANES)]


def tsv(lines) -> str:
    return "".join("\t".join(l) + "\n" for l in lines)


def write(q: dict, out: Path) -> dict:
    check(q)  # before anything is written
    out.mkdir(parents=True, exist_ok=True)
    (out / "prep.tsv").write_text(tsv(q["prep"]))
    (out / "run.tsv").write_text(tsv(r for job in q["jobs"] for n in job for r in n))
    (out / "rows.json").write_text(json.dumps(q["rows"], indent=1, sort_keys=True) + "\n")
    (out / "products.tsv").write_text(tsv(q["products"]))
    for i, n in enumerate(nodes(q["prep"])):
        (out / f"prep-node-{i}.tsv").write_text(tsv(n))
    for k, job in [*enumerate(q["jobs"]), ("fallback", q["fallback_nodes"])]:
        (out / f"job-{k}.tsv").write_text(tsv(r for n in job for r in n))
        for i, n in enumerate(job):
            (out / f"job-{k}-node-{i}.tsv").write_text(tsv(n))
    files = sorted(p.name for p in out.iterdir() if p.suffix in (".tsv", ".json"))
    return {"files": files, "prep": len(q["prep"]), "run": len(q["run"]), "fallback": len(q["fallback"]),
            "jobs": [sum(len(n) for n in j) for j in q["jobs"]],
            "nodes": {"prep": len(nodes(q["prep"])), "jobs": [len(j) for j in q["jobs"]],
                      "fallback": len(q["fallback_nodes"])},
            "products": len(q["products"]), "out": str(out)}


def product_list(root: Path, which: str) -> str:
    """The readout's nine-column list for set ``which`` (main or fallback): products.tsv's rows, then each row's member
    (members.json "rows") and that member's edges (members.json "members"), as fs4t1_manifest.py reads them."""
    if which not in ("main", "fallback"):
        raise Refusal(f"the set is main or fallback, not {which!r}")
    doc = json.loads((root / "members.json").read_text())
    run = {l.split("\t")[0] for l in (root / "run.tsv").read_text().splitlines() if l and not l.startswith("#")}
    out = []
    for line in (root / "products.tsv").read_text().splitlines():
        cols = line.split("\t")
        if len(cols) != 7:
            raise Refusal(f"products.tsv: {len(cols)} columns, not 7")
        if which == "main" and cols[4] not in run:
            continue
        if which == "fallback" and cols[3] == "witness":
            cols[3], cols[6] = "", ""
        member = doc["rows"].get(cols[4])
        if member is None or member not in doc["members"]:
            raise Refusal(f"row {cols[4]} has no member in members.json")
        out.append(cols + [member, doc["members"][member]["edges"]])
    want = len(run) + (20 if which == "fallback" else 0)
    if len(out) != want:
        raise Refusal(f"the {which} list holds {len(out)} rows, not {want}")
    return tsv(out)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["list"]:
        ap = argparse.ArgumentParser(description="the readout's nine-column list", allow_abbrev=False)
        ap.add_argument("--root", type=Path, required=True)
        ap.add_argument("--set", dest="which", required=True)
        ap.add_argument("--out", type=Path, required=True)
        a = ap.parse_args(argv[1:])
        try:
            text = product_list(a.root, a.which)
        except (Refusal, OSError, ValueError, KeyError) as exc:
            print(f"refusing: {exc}", file=sys.stderr)
            return 2
        a.out.write_text(text)
        return 0
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--sums", type=Path, default=None)
    a = ap.parse_args(argv)
    try:
        summary = write(build(_ND.parent, a.root), a.out)
        if a.sums is not None:
            a.sums.write_text(Q0.sums(a.out, summary["files"]))
        print(json.dumps(summary))
    except (Refusal, Q0.Refusal, entry.Refusal) as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
