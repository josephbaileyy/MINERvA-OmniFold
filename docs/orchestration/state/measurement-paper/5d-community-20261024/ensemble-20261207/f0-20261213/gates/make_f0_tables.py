#!/usr/bin/env python3
"""F0 rows 1-4 member tables (eav139, 2026-12-13): one wrapper argv per retained f0b reference.

    python3 -I make_f0_tables.py --repo <checkout> --commit <40-hex sha> [--out DIR] [--check]

Every value is read by `git show <commit>:<path>` from a committed record named in SRC below; nothing is typed
except the rules stated here. --check regenerates and compares byte for byte with DIR (exit 1 on a difference).

THE ROSTER (ENSEMBLE-DECLARATION.md:218-221, 240-243). The members are the 222 retained references of
SHA256SUMS.f0b lines 1-142 and 8466-8545, as the stage package mapped them (stage/tables/f0-references.tsv, pinned
below): row 2 = f0b:1-20, row 3 = 21-22, row 1 = 23-142, row 4 = 8466-8545. A task table supplies argv only.

THE ARGV, per member:
- rows 1, 2 and 4: the ONE task line whose --out is the reference's directory, whose product-name rule gives the
  reference's name, and whose --pseudo-seeds range holds its seed. Rows 1-2 name `<truth>_a<amplitude:g>_s<seed>.npz`
  (s5n_pseudo.py, range mode); row 4 names `<tag>_s<seed>.npz` (s5p_nullexp.py:312).
  - Two matching lines are refused, except row 4's NuWro seeds 970000-970003, which s3r-f4b and s3v both list:
    s3v-f4-tasks.tsv:1 says amendment 8 re-ran "NuWro all 16, 970000-970015, after the fine_weight zero-weight
    repair", so s3v's line is the one kept (PRECEDENCE). The s3r-f4b line also gives --detector-dir; the member
    records the other line and the options that differ (`options_differ`), and C-BIND decides.
  - One member per run (D:236-237): the seed range is cut to k:k.
  - --out becomes the job's fresh `{OUT}`.
  - rows 1-2 lines give no --threads (s5n_pseudo's default is SLURM_CPUS_PER_TASK, else 32): the table adds
    `--threads 32`, the value the row 1 references record (THREADS_EVIDENCE: "threads": 32, job 58891652) and the
    32-CPU lanes of Stage 0c (FD-PLAN.md:470). Row 4 lines carry --threads 32 and must.
- row 3: sbatch_pvl.sh:71-83's command for the two J5 lines of pv-ladder/tasks.tsv (30-31): config.json's L-5D-PV
  npz and bkg with their sha256, the prep ratio `<pv out>/prep/ratios/<rung>/<vertex>.json` at its
  prep-SHA256SUMS digest, --closure for mode closure, --estimator-seed 42 --threads 32 --iters 5, and
  --out `{OUT}/<task>.npz`.
- The wrapper runs it in reproduction mode: `run --definition 135 --producer-repo {PRODUCER} --class "closure and
  coverage (F0, 8,545)" --code-reference <the staged reference> -- <writer argv>` (ens_capture.split_run_args;
  its code guard checks the producer checkout against the reference meta's code_sha256 before any unfold). Rows 1-2
  put `--candidate R --` before the s5n_pseudo argv (ens_s5n_pseudo.py:30). The producer commit per row is NOT in
  any committed record; the post-fetch gate dumps each reference's code_sha256, resolve_producers.py finds the
  commit per producer group, and its committed output (tables/f0-producers.json, f0-producers/2) fills producer_commit
  here, keyed by group, and each member's pkey (its group); until then each member's pkey is its class and every
  commit null. A group is its class, except f0r4: f0r4-1 and f0r4-2 (DIR-RULING-F0R4-TWO-PRODUCERS-1217).

THE READS (term 4: the read set is bound to ROOT). Every path in a writer argv is mapped, and nothing else is read:
- a protected original (stage/tables/f0-read-set.tsv) -> its staged copy under ROOT;
- the two protected directories -> ROOT/bank (701 files) and ROOT/bank_detector (24 files);
- row 2's pscratch --eavail-ratio, which neither INPUTS.tsv nor the stage's in-place list names -> its committed copy
  stage0/receipts-A/eavail-ratio-gibuu-over-genie-fluxfix.json, whose sha256 must be the pin (c001dce8, also pinned
  by amendA a0l and a0n). s5n_pseudo's meta records eavail_ratio_sha256, not the path;
- an in-place pscratch path (stage/tables/f0-inplace.tsv) -> kept;
- a repo-relative path -> kept; it must be a file in git at --commit, and its sha256 is recorded. Every absolute path
  inside a repo JSON read is recorded as `indirect` with its field: `opened` for rho_npz.path (the nullexp writer
  opens it, ens_s5p_nullexp.py:22-25; it must be in place), a label otherwise (s5n_pseudo reads only eavail_edges and
  shape_ratio, s5n_pseudo.py:67-80);
- any other absolute path -> REFUSED.
Then the fence: every piece of every argv token (split at = , : ; whitespace and quotes) that is, or lies under, one
of cov2d's 36 protected paths is REFUSED (the read-back plant). f0_gates.check_member applies the same fence again in
the job.
"""
import argparse
import hashlib
import json
import os
import posixpath
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import f0_gates  # noqa: E402  f0_gates.SPLITS: the ONE declaration of the producer groups (read 1 of 7aef9bc9)

P = "/pscratch/sd/j/josephrb"
ROOT = P + "/eav139-f0-stage-20261213"
BANKDIR = P + "/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware"
DETDIR = P + "/s5p-20260926/bank_detector"
PVOUT = P + "/pv-ladder-20261024"
FLUXFIX_PSCRATCH = P + "/5d-stage0-20261023/ratio/eavail-ratio-gibuu-over-genie-fluxfix.json"
FLUXFIX_REPO = "docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/receipts-A/eavail-ratio-gibuu-over-genie-fluxfix.json"
FLUXFIX_SHA = "c001dce873f2a758b0f62c1a8abc5c39a7bafdab4025429e350dbadd1bd8638b"
OUT = "{OUT}"
PRODUCER = "{PRODUCER}"
F0_CLASS = "closure and coverage (F0, 8,545)"          # ens_capture.B_CLASSES for all three writers
THREADS = "32"
THREADS_EVIDENCE = ("docs/orchestration/state/2d-closeout/stageF/methods/methods-short-20261109/pscr-20261112/members/"
                    "w_truth_meta.json")
ST = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/stage/tables/"
PRODUCERS = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/"
             "tables/f0-producers.json")       # resolve_producers.py's output, committed; absent until the postfetch
SRC = {
    "references": ST + "f0-references.tsv",
    "read_set": ST + "f0-read-set.tsv",
    "inplace": ST + "f0-inplace.tsv",
    "prot": "docs/orchestration/state/pscratch-listing-20261212/package/prot.txt",
    "f0b_sums": "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/"
                "manifests/SHA256SUMS.f0b",
    "cand_assess": "docs/orchestration/state/s5e/cand-assess-tasks.tsv",
    "tasks_0c": "docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/tasks-0c.tsv",
    "pv_tasks": "nd-unfolding/pv-ladder/tasks.tsv",
    "pv_config": "nd-unfolding/pv-ladder/config.json",
    "pv_prep": "nd-unfolding/pv-ladder/prep-SHA256SUMS",
    "s3r_f4": "docs/orchestration/state/s5p/s3r-f4-tasks.tsv",
    "s3r_f4b": "docs/orchestration/state/s5p/s3r-f4b-tasks.tsv",
    "s3v_f4": "docs/orchestration/state/s5p/s3v-f4-tasks.tsv",
    "threads": THREADS_EVIDENCE,
}
PINS = {   # sha256 of the sources whose content the rules above depend on; a change is a re-scope
    "references": "c1c2b3ec07ce3953ee238ea0fad4296ff984b0aaeeb1be4cf25ff1c7f322973e",
    "read_set": "dbb40aec9db4428645f8bdb682d6e86038010d97318aab6f63197a84047e4ff4",
    "inplace": "458964d534fc6b691454eea36c9e386f0a2af4f947fe0addaaf57e072a96f69f",
    "prot": "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847",
}
F0B_SHA = "07d248ef"                                     # archive.log.txt's manifest line (the stage checks all 64)
WRAPPER = {"s5n_pseudo": "nd-unfolding/ensemble/ens_s5n_pseudo.py",
           "pvl_unfold": "nd-unfolding/ensemble/ens_pvl_unfold.py",
           "s5p_nullexp": "nd-unfolding/ensemble/ens_s5p_nullexp.py"}
ROWS = {
    "f0r1": {"row": 1, "n": 120, "f0b": (23, 142), "writer": "s5n_pseudo",
             "tables": (("cand_assess", ((2, 9), (14, 29))),)},
    "f0r2": {"row": 2, "n": 20, "f0b": (1, 20), "writer": "s5n_pseudo", "tables": (("tasks_0c", ((5, 9),)),)},
    "f0r3": {"row": 3, "n": 2, "f0b": (21, 22), "writer": "pvl_unfold", "tables": (("pv_tasks", ((30, 31),)),)},
    "f0r4": {"row": 4, "n": 80, "f0b": (8466, 8545), "writer": "s5p_nullexp",
             "tables": (("s3r_f4", None), ("s3r_f4b", None), ("s3v_f4", None))},
}
PRECEDENCE = ("s3v_f4", "s3v-f4-tasks.tsv:1: amendment 8 re-ran NuWro all 16 after the fine_weight zero-weight repair")
HEX64 = re.compile(r"[0-9a-f]{64}")
PIECE = re.compile(r"[=,:;\s'\"]+")
PRECEDENCE_MAY_DIFFER = {"--detector-dir"}   # the only option the NuWro re-run lines changed (s3v-f4 vs s3r-f4b)
PRECEDENCE_NAMES = {f"f4_nuwro_cv_half_s{s}.npz" for s in range(970000, 970004)}   # the four seeds it covers


class Refused(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise Refused(msg)


def show(repo, commit, path):
    r = subprocess.run(["git", "-C", repo, "show", f"{commit}:{path}"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    need(r.returncode == 0, f"git show {commit[:8]}:{path} failed")
    return r.stdout


def under(p, q):
    """p is q, or lies under q, or q lies under p (prefix both ways, as the stage generator)."""
    return p == q or p.startswith(q.rstrip("/") + "/") or q.startswith(p.rstrip("/") + "/")


def pieces(tok):
    return [x for x in PIECE.split(tok) if x]


def normal(p):
    """An absolute path with no `.`/`..`/empty component."""
    return p.startswith("/") and posixpath.normpath(p) == p and not p.startswith("//")


def odd_paths(argv):
    """Pieces whose components a prefix test cannot see through: a non-normal absolute path, or {OUT}/.. forms."""
    return sorted({x for t in argv for x in pieces(str(t))
                   if (x.startswith("/") and not normal(x)) or (OUT in x and not out_inside(x))})


def out_inside(x):
    """`{OUT}` itself, or a normal relative path under it (f0_gates.out_inside)."""
    return x == OUT or (x.startswith(OUT + "/") and all(c not in (".", "..", "") for c in x[len(OUT) + 1:].split("/")))


def fence(argv, prot):
    """The read-back plant: any piece of any token that is, or lies under, a protected path."""
    return sorted({x for t in argv for x in pieces(str(t)) if x.startswith("/") and any(under(x, q) for q in prot)})


def tsv(raw, header):
    lines = raw.decode().splitlines()
    need(lines and lines[0].split("\t") == header, f"header is not {header}")
    rows = [ln.split("\t") for ln in lines[1:]]
    need(all(len(r) == len(header) for r in rows), f"a row of {header[0]}... has the wrong field count")
    return rows


def opts(argv, where):
    """[(option, value or None)] for a `--opt value` / `--flag` argv; a repeated option or a stray token refuses."""
    out, seen, i = [], set(), 0
    while i < len(argv):
        o = argv[i]
        need(o.startswith("--") and len(o) > 2 and "=" not in o, f"{where}: stray token {o!r}")
        need(o not in seen, f"{where}: {o} given twice")
        seen.add(o)
        if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            out.append((o, argv[i + 1]))
            i += 2
        else:
            out.append((o, None))
            i += 1
    return out


def flat(pairs):
    return [x for o, v in pairs for x in ((o,) if v is None else (o, v))]


def get(pairs, name):
    hits = [v for o, v in pairs if o == name]
    return hits[0] if hits else None


def put(pairs, name, value):
    need(sum(o == name for o, _ in pairs) == 1, f"{name} is not given exactly once")
    return [(o, value if o == name else v) for o, v in pairs]


def task_lines(raw, ranges, where):
    """[(line number, fields)] for the non-comment lines in ranges (1-based, inclusive); all lines if None."""
    lines = raw.decode().split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    want = range(1, len(lines) + 1) if ranges is None else [k for a, b in ranges for k in range(a, b + 1)]
    out = []
    for k in want:
        need(1 <= k <= len(lines), f"{where}: no line {k}")
        if lines[k - 1].startswith("#"):
            need(ranges is None, f"{where}:{k} is a comment, not a task")
            continue
        f = lines[k - 1].split("\t")
        while f and f[-1] == "":
            f.pop()
        out.append((k, f))
    return out


def seed_name(writer, pairs, seed):
    if writer == "s5n_pseudo":
        truth, amp = get(pairs, "--truth"), get(pairs, "--amplitude")
        need(truth is not None and amp is not None, "an s5n_pseudo line without --truth or --amplitude")
        return f"{truth}_a{float(amp):g}_s{seed}.npz"
    tag = get(pairs, "--tag")
    need(tag is not None, "an s5p_nullexp line without --tag")
    return f"{tag}_s{seed}.npz"


def seed_lines(cls, spec, raw, ref):
    """The candidate task lines for a seed-range member: [(table key, line, task, writer pairs)]."""
    d, name = ref["original"].rsplit("/", 1)
    m = re.fullmatch(r".*_s(\d+)\.npz", name)
    need(m is not None, f"{name}: no seed in the name")
    seed = int(m.group(1))
    hits = []
    for key, ranges in spec["tables"]:
        for k, f in task_lines(raw[key], ranges, SRC[key]):
            where = f"{SRC[key]}:{k}"
            if spec["writer"] == "s5n_pseudo":
                need(len(f) > 5 and f[1] == "s5e_candidate.py" and f[2:5] == ["--candidate", "R", "--"],
                     f"{where}: not `s5e_candidate.py --candidate R -- ...`")
                pairs = opts(f[5:], where)
            else:
                need(len(f) > 2 and f[1] == "s5p_nullexp.py", f"{where}: not an s5p_nullexp.py line")
                pairs = opts(f[2:], where)
            first, last = (int(v) for v in (get(pairs, "--pseudo-seeds") or "x:x").split(":")) \
                if re.fullmatch(r"\d+:\d+", get(pairs, "--pseudo-seeds") or "") else (None, None)
            need(first is not None, f"{where}: --pseudo-seeds is not first:last")
            if get(pairs, "--out") == d and first <= seed <= last and seed_name(spec["writer"], pairs, seed) == name:
                hits.append((key, k, f[0], pairs))
    need(hits, f"{cls} {name}: no task line gives it")
    cut = [put(put(p, "--pseudo-seeds", f"{seed}:{seed}"), "--out", OUT) for _, _, _, p in hits]
    differ = []
    if len(hits) > 1:
        keep = [i for i, h in enumerate(hits) if h[0] == PRECEDENCE[0]]
        need(cls == "f0r4" and len(hits) == 2 and len(keep) == 1,
             f"{cls} {name}: {len(hits)} task lines give it ({[(h[0], h[1]) for h in hits]}) and no rule picks one")
        i = keep[0]
        differ = sorted({o for o, _ in set(cut[0]) ^ set(cut[1])})
        need(set(differ) <= PRECEDENCE_MAY_DIFFER and name in PRECEDENCE_NAMES
             and [h[0] for j, h in enumerate(hits) if j != i] == ["s3r_f4b"],
             f"{cls} {name}: two task lines differ in {differ}; the precedence rule covers only NuWro's --detector-dir")
    else:
        i = 0
    pairs = cut[i]
    if spec["writer"] == "s5n_pseudo":
        need(get(pairs, "--threads") is None, f"{cls} {name}: the line sets --threads; the rule assumed none")
        pairs = pairs + [("--threads", THREADS)]
    else:
        need(get(pairs, "--threads") == THREADS, f"{cls} {name}: --threads is not {THREADS}")
    src = {"table": SRC[hits[i][0]], "line": hits[i][1], "task": hits[i][2],
           "also": [f"{SRC[h[0]]}:{h[1]}" for j, h in enumerate(hits) if j != i], "options_differ": differ}
    return pairs, src


def pv_member(raw, ref):
    cfg = json.loads(raw["pv_config"])["rungs"]
    prep = {}
    for ln in raw["pv_prep"].decode().splitlines():
        s, p = ln.split(None, 1)
        prep[p.strip()] = s
    name = ref["original"].rsplit("/", 1)[1]
    need(ref["original"] == f"{PVOUT}/products/{name}", f"{name}: not a pv-ladder product path")
    hits = [(k, f) for k, f in task_lines(raw["pv_tasks"], ((30, 31),), SRC["pv_tasks"]) if f"{f[0]}.npz" == name]
    need(len(hits) == 1, f"{name}: {len(hits)} pv-ladder task lines")
    k, f = hits[0]
    need(len(f) >= 7 and f[6] == "J5", f"pv-ladder/tasks.tsv:{k}: not a J5 line")
    task, rung, arm, features, vertex, mode = f[:6]
    rsha = prep.get(f"./ratios/{rung}/{vertex}.json")
    need(rsha is not None and HEX64.fullmatch(rsha), f"prep-SHA256SUMS has no ratios/{rung}/{vertex}.json")
    c = cfg[rung]
    argv = ["--rung", rung, "--arm", arm, "--features", features, "--ratio", f"{PVOUT}/prep/ratios/{rung}/{vertex}.json",
            "--expect-ratio-sha256", rsha, *(["--closure"] if mode == "closure" else []),
            "--npz", c["npz"]["path"], "--expect-npz-sha256", c["npz"]["sha256"],
            "--bkg", c["bkg"]["path"], "--expect-bkg-sha256", c["bkg"]["sha256"],
            "--estimator-seed", "42", "--threads", THREADS, "--iters", "5", "--out", f"{OUT}/{task}.npz"]
    return opts(argv, f"pv {task}"), {"table": SRC["pv_tasks"], "line": k, "task": task, "also": [], "options_differ": [],
                                     "command": "nd-unfolding/pv-ladder/sbatch_pvl.sh:71-83"}


OPENED = ("rho_npz.path",)   # JSON fields a writer OPENS (ens_s5p_nullexp.py:22-25); every other path is a label


def opened_values(x, key=""):
    """[(field, value)] for every field a writer opens, WHATEVER its value (a relative path must not hide)."""
    if isinstance(x, dict):
        return [fv for k, v in x.items() for fv in opened_values(v, f"{key}.{k}" if key else k)]
    if isinstance(x, list):
        return [fv for v in x for fv in opened_values(v, key)]
    return [(key, x)] if key.endswith(OPENED) else []


def json_paths(x, key=""):
    """[(field, path)] for every absolute path string inside a parsed JSON value."""
    if isinstance(x, dict):
        return sorted({fp for k, v in x.items() for fp in json_paths(v, f"{key}.{k}" if key else k)})
    if isinstance(x, list):
        return sorted({fp for v in x for fp in json_paths(v, key)})
    return [(key, x)] if isinstance(x, str) and x.startswith("/") else []


def map_reads(pairs, ctx, where):
    """Rewrite every path to where the job reads it; [(option, value)], [read records]."""
    out, reads = [], []
    for o, v in pairs:
        if v is None or v.startswith(OUT):
            out.append((o, v))
            continue
        if v in ctx["staged"]:
            r = ctx["staged"][v]
            reads.append({"path": r["read_from"], "kind": "staged", "original": v, "sha256": r["sha256"]})
            out.append((o, r["read_from"]))
        elif v in (BANKDIR, DETDIR):
            dest = ROOT + ("/bank" if v == BANKDIR else "/bank_detector")
            n = sum(1 for r in ctx["staged"].values() if os.path.dirname(r["read_from"]) == dest)
            need(n == (701 if v == BANKDIR else 24), f"{where}: {dest} has {n} staged files in the read set")
            reads.append({"path": dest, "kind": "staged-dir", "original": v, "files": n})
            out.append((o, dest))
        elif v == FLUXFIX_PSCRATCH:
            need(ctx["repo_sha"](FLUXFIX_REPO) == FLUXFIX_SHA, f"{FLUXFIX_REPO} is not {FLUXFIX_SHA[:8]}")
            reads.append({"path": FLUXFIX_REPO, "kind": "repo", "original": v, "sha256": FLUXFIX_SHA})
            out.append((o, FLUXFIX_REPO))
        elif v.startswith("/"):
            need(v in ctx["inplace"], f"{where}: {o} {v} is an absolute read neither staged nor in place")
            reads.append({"path": v, "kind": "inplace", "original": v, "sha256": ctx["inplace"][v]})
            out.append((o, v))
        elif "/" in v and re.fullmatch(r"[A-Za-z0-9_.+-]+(/[A-Za-z0-9_.+-]+)+", v):
            reads.append({"path": v, "kind": "repo", "original": v, "sha256": ctx["repo_sha"](v)})
            out.append((o, v))
        else:
            need(not any(x.startswith("/") for x in pieces(v)), f"{where}: {o} {v!r} hides an absolute path")
            out.append((o, v))
    return out, reads


PKEY = re.compile(r"(f0r[1-4])(-[1-9])?")         # a producer group: its class, or <class>-<n> (f0_gates.SPLITS)


def producers(repo, commit, names):
    """({member name: producer group}, {group: commit or None}) for names {member name: class}. Without a committed
    f0-producers.json at --commit each member's group is its declared one (f0_gates.group_of) and every commit None.
    With one (f0-producers/2, DIR-RULING-F0R4-TWO-PRODUCERS-1217), its groups cover the members exactly once, each
    group of ONE class (named <class> or <class>-<n>) and each member in the group f0_gates.SPLITS declares for it, each
    commit 40 hex."""
    r = subprocess.run(["git", "-C", repo, "cat-file", "-e", f"{commit}:{PRODUCERS}"], capture_output=True)
    if r.returncode != 0:
        pk = {n: f0_gates.group_of(c, n) for n, c in names.items()}
        return pk, {k: None for k in sorted(set(pk.values()))}
    doc = json.loads(show(repo, commit, PRODUCERS))
    need(doc.get("schema") == "f0-producers/2", f"{PRODUCERS} is not f0-producers/2")
    groups = doc.get("groups")
    need(isinstance(groups, dict) and groups, f"{PRODUCERS} has no groups")
    pk, pcs = {}, {}
    for k, gp in sorted(groups.items()):
        m = PKEY.fullmatch(k)
        need(m is not None and m.group(1) in ROWS and isinstance(gp, dict) and gp.get("class") == m.group(1),
             f"{PRODUCERS}: group {k!r} is not <class> or <class>-<n> of its own class")
        pc = gp.get("producer_commit")
        need(isinstance(pc, str) and re.fullmatch(r"[0-9a-f]{40}", pc) is not None, f"{PRODUCERS}: {k} producer is not 40 hex")
        ms = gp.get("members")
        need(isinstance(ms, list) and ms and len(set(ms)) == len(ms), f"{PRODUCERS}: {k} has no distinct members")
        for n in ms:
            need(n not in pk, f"{PRODUCERS}: {n} is in two groups")
            need(names.get(n) == m.group(1), f"{PRODUCERS}: {k} names {n}, which is not a {m.group(1)} member")
            need(k == f0_gates.group_of(m.group(1), n), f"{PRODUCERS}: {k} names {n}, whose declared group is "
                 f"{f0_gates.group_of(m.group(1), n)} (f0_gates.SPLITS)")
            pk[n] = k
        pcs[k] = pc
    need(sorted(pk) == sorted(names), f"{PRODUCERS}: the groups do not cover every member exactly once")
    return pk, pcs


def build(repo, commit):
    raw = {k: show(repo, commit, v) for k, v in SRC.items()}
    for k, want in PINS.items():
        need(hashlib.sha256(raw[k]).hexdigest() == want, f"{SRC[k]} is not {want[:8]} (re-scope)")
    prot = [x.strip() for x in raw["prot"].decode().splitlines() if x.strip()]
    need(len(prot) == 36 == len(set(prot)), "prot.txt is not 36 paths")
    refs = [dict(zip(("original", "reference_at", "sha256", "bytes"), r))
            for r in tsv(raw["references"], ["original", "reference_at", "sha256", "bytes"])]
    need(len(refs) == 222, f"{len(refs)} references, not 222")
    sums = raw["f0b_sums"].decode().splitlines()
    need(len(sums) == 8545 and hashlib.sha256(raw["f0b_sums"]).hexdigest().startswith(F0B_SHA),
         "SHA256SUMS.f0b is not the 07d248ef manifest of 8545 lines")
    line_of = {}
    for i, ln in enumerate(sums, 1):
        s, p = ln.split("  ", 1)
        line_of[p] = (i, s)
    staged = {r[0]: {"read_from": r[1], "sha256": r[2], "bytes": r[3]}
              for r in tsv(raw["read_set"], ["protected_original", "read_from", "sha256", "bytes"])}
    need(len(staged) == 727, f"the read set has {len(staged)} rows, not 727")
    inplace = {r[0]: r[2] for r in tsv(raw["inplace"], ["path", "bytes", "sha256", "classes", "under_any_of_the_36"])}
    need(len(inplace) == 33, f"{len(inplace)} in-place paths, not 33")
    shas = {}

    def repo_sha(rel):
        if rel not in shas:
            shas[rel] = hashlib.sha256(show(repo, commit, rel)).hexdigest()
        return shas[rel]
    ctx = {"staged": staged, "inplace": inplace, "repo_sha": repo_sha}
    ev = [json.loads(v["meta"]) for v in json.loads(raw["threads"]).values() if isinstance(v, dict) and "meta" in v]
    need(ev and all(m.get("threads") == int(THREADS) and m.get("slurm_job") == "58891652" for m in ev),
         "THREADS_EVIDENCE: not every recorded row 1 meta has threads 32 from job 58891652")

    members, names = [], set()
    for cls, spec in ROWS.items():
        lo, hi = spec["f0b"]
        mine = [r for r in refs if lo <= line_of.get(r["original"], (0, ""))[0] <= hi]
        need(len(mine) == spec["n"], f"{cls}: {len(mine)} references on f0b:{lo}-{hi}, not {spec['n']}")
        for ref in sorted(mine, key=lambda r: line_of[r["original"]][0]):
            ln, s = line_of[ref["original"]]
            need(s == ref["sha256"] and ref["reference_at"] == f"{ROOT}/f0b/{ref['original'][len(P) + 1:]}",
                 f"{ref['original']}: the stage table and SHA256SUMS.f0b:{ln} disagree")
            if spec["writer"] == "pvl_unfold":
                pairs, src = pv_member(raw, ref)
            else:
                pairs, src = seed_lines(cls, spec, raw, ref)
            name = ref["original"].rsplit("/", 1)[1]
            need(name not in names, f"{name} names two members")
            names.add(name)
            pairs, reads = map_reads(pairs, ctx, f"{cls} {name}")
            for r in [r for r in reads if r["kind"] == "repo" and r["path"].endswith(".json")]:
                doc_j = json.loads(show(repo, commit, r["path"]))
                for field, x in opened_values(doc_j):
                    need(isinstance(x, str) and normal(x), f"{cls} {name}: {r['path']} {field} opens {x!r}, not an "
                         "absolute normal path")
                for field, x in json_paths(doc_j):
                    need(normal(x), f"{cls} {name}: {r['path']} names a non-normal path {x!r}")
                    need(not any(under(x, q) for q in prot), f"{cls} {name}: {r['path']} names protected {x}")
                    opened = field.endswith(OPENED)
                    need(not opened or x in inplace, f"{cls} {name}: {r['path']} opens {x}, which is not in place")
                    rec = {"path": x, "kind": "indirect", "via": r["path"], "field": field, "opened": opened,
                           "in_place_listed": x in inplace}
                    if opened:
                        rec["sha256"] = inplace[x]                # preflight hashes it; the census holds it
                    reads.append(rec)
            writer_argv = flat(pairs)
            if spec["writer"] == "s5n_pseudo":
                writer_argv = ["--candidate", "R", "--"] + writer_argv
            argv = ["run", "--definition", "135", "--producer-repo", PRODUCER, "--class", F0_CLASS,
                    "--code-reference", ref["reference_at"], "--", *writer_argv]
            odd = odd_paths(argv)
            need(not odd, f"{cls} {name}: the argv has paths with . or .. components {odd[:3]}")
            hit = fence(argv, prot)
            need(not hit, f"{cls} {name}: the argv reaches protected paths {hit[:3]}")
            members.append({"name": name[:-4], "class": cls, "row": spec["row"], "writer": spec["writer"],
                            "wrapper": WRAPPER[spec["writer"]], "argv": argv, "product": name,
                            "reference": {"original": ref["original"], "staged": ref["reference_at"],
                                          "sha256": ref["sha256"], "bytes": int(ref["bytes"]), "f0b_line": ln},
                            "source": src, "reads": reads})
    reads = {}
    for m in members:
        for r in m["reads"]:
            k = (r["path"], r["kind"], r.get("via", ""), r.get("field", ""))
            need(reads.setdefault(k, r) == r, f"{r['path']}: two members read it with different records")
    pk, pcs = producers(repo, commit, {m["name"]: m["class"] for m in members})
    for m in members:
        m["pkey"] = pk[m["name"]]                     # its producer group: producer_commit is keyed by it
    doc = {"schema": "f0-members/2", "root": ROOT, "class_name": F0_CLASS,
           "sources": {k: {"path": v, "sha256": hashlib.sha256(raw[k]).hexdigest()} for k, v in SRC.items()},
           "classes": {c: {"row": s["row"], "n_members": s["n"], "writer": s["writer"], "wrapper": WRAPPER[s["writer"]],
                           "f0b_lines": list(s["f0b"])} for c, s in ROWS.items()},
           "precedence": {"table": SRC[PRECEDENCE[0]], "why": PRECEDENCE[1]},
           "producer_commit": pcs,
           "members": members}
    members_text = json.dumps(doc, indent=1, sort_keys=True) + "\n"
    reads_text = "path\tkind\toriginal_or_via\tsha256_files_or_listing\n" + "".join(
        f"{r['path']}\t{r['kind']}\t{r.get('original', r.get('via'))}\t"
        f"{r['sha256'] if r['kind'] != 'indirect' and 'sha256' in r else r.get('files', ('opened:' if r.get('opened') else 'label:') + r.get('field', ''))}\n"
        for _, r in sorted(reads.items()))
    files = {"f0-members.json": members_text, "f0-reads.tsv": reads_text}
    files["SHA256SUMS"] = "".join(f"{hashlib.sha256(t.encode()).hexdigest()}  {n}\n" for n, t in sorted(files.items()))
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "tables"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        need(re.fullmatch(r"[0-9a-f]{40}", a.commit) is not None, "--commit must be a full 40-hex sha")
        files = build(a.repo, a.commit)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    bad = []
    for name, text in files.items():
        p = os.path.join(a.out, name)
        if a.check:
            try:
                with open(p, "rb") as fh:                     # bytes: a CRLF or re-encoded copy differs
                    if fh.read() != text.encode("utf-8"):
                        bad.append(name)
            except FileNotFoundError:
                bad.append(name)
        else:
            os.makedirs(a.out, exist_ok=True)
            with open(p, "wb") as fh:
                fh.write(text.encode("utf-8"))
    if bad:
        print("DIFFERS: " + " ".join(bad), file=sys.stderr)
        return 1
    print(("CHECK OK " if a.check else "WROTE ") + " ".join(sorted(files)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
