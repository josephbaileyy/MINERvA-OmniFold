#!/usr/bin/env python3
"""FDBIAS A0-N: the read set, derived from committed inventories only, and fenced against cov2d's protected paths.

A DRAFT (NOT RUN on NERSC, NOT BOUND). Amendment A §7 (AMENDMENT-A-DRAFT-20261202.md:226-263) gives A0-N's products per
truth. Every path here comes from a committed inventory, never from memory:
- row 1 (s5e assessment): nominal 40, and W1, W2 and W3 20 each, from
  5d-design-20261023/stage0/INVENTORY.sha256 (267c6c7c…), the lines under s5e-20260925/runs/cand/assess/{nominal,W1,W2,W3}/
  (q3 and eavail_gibuu are not A0-N truths);
- row 2 (Stage 0c GiBUU): 20, from 5d-design-20261023/stage0/receipts-A/products.sha256 (e7148c9d…), the runs/new_gibuu/
  lines, rooted at $P/5d-stage0-20261023/ (FD-F0-DECLARATION.md:77);
- row 3 (closure_nuwro): the single product $P/pv-ladder-20261024/products/L-5D-PV_e_closure_nuwro.npz, with its digest
  from nd-unfolding/pv-ladder/readouts/cmodel_5d.json inputs.products_sha256 (fff9030e…) (FD-F0-DECLARATION.md:78);
- row 4 (A7 f4): 80, from fd/F4-PRESERVE-INVENTORY.sha256 (16 per truth);
- the four fine-rho npz, from the committed fine ratios' rho_npz fields (amendA/adapters/README.md:181-190);
- the bank: FD-PRR's staged copy, read only by bank_rowid.py (director (b-i), cov2d's pre-fence agreement, 2026-12-06).
Every path is tested against cov2d's 36 protected paths (equal, under, over, or protected-is-ancestor) and against every
tracked atime-named file under docs/orchestration. Any hit is a refusal, except a hit in a run's OWN closed atime
record listed in SELF_RECORDS (exact path and sha256, closure parsed by check_self; cov2d's terms, 2026-12-07). A proper ancestor of a read path that sits
above a protected path (a directory traversed by path lookup, never listed) is REPORTED as an accepted traversal
relation, not refused (cov2d, 2026-12-06).

Run: python3 -I make_readset.py --repo <worktree> --out <readset.tsv>     (prints the counts and the fence result)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import subprocess
import sys
from pathlib import Path

P = "/pscratch/sd/j/josephrb"
MP = "docs/orchestration/state/measurement-paper"
INV_S5E = (f"{MP}/5d-design-20261023/stage0/INVENTORY.sha256",
           "267c6c7c")
INV_STAGE0 = (f"{MP}/5d-design-20261023/stage0/receipts-A/products.sha256", "e7148c9d")
INV_F4 = (f"{MP}/5d-community-20261024/fd/F4-PRESERVE-INVENTORY.sha256", "c3c245cf")
CMODEL = "nd-unfolding/pv-ladder/readouts/cmodel_5d.json"
CLOSURE = f"{P}/pv-ladder-20261024/products/L-5D-PV_e_closure_nuwro.npz"
STAGE0_ROOT = f"{P}/5d-stage0-20261023"
FINE_RATIOS = {   # truth -> committed fine ratio json (its rho_npz field names the npz and its sha256)
    "A7_genie_cv": "docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json",
    "A7_genie_mec": "docs/orchestration/state/s5p/ratios/nullsF/null-genie_mec-F.json",
    "A7_nuwro": "docs/orchestration/state/s5p/ratios/nullsF/null-nuwro_cv-F.json",
    "A7_gibuu": "docs/orchestration/state/s5p/ratios/nullsF/null-gibuu_cv-F.json",
}
BANK = (f"{P}/fd-prr-20261108/stage/bank/cv.npz",
        "072643e1e86ed0f359fa2dc94b87eebe5c9437615c05df5fbeb65e7d89ce9e3b")
# An atime-named path may enter only by an explicit, recorded agreement, and is then read in the strict mode (A): lstat
# (regular, nlink 1, size and digest), O_NOATIME with no fallback, the pin before the truth keys, st_atime unchanged.
ATIME_AGREED = {
    CLOSURE: ("fd/receipts-ref-g1/atime/stat-all-20261105T154245Z.txt",
              "REF-G1 atime dependence lapsed (audit closed 2026-11-05); cov2d's agreement and the director's ruling "
              "(A), 2026-12-06"),
}
# A run's OWN atime records, exempt from the atime-named clause only when CLOSED (cov2d's terms and the director's ruling,
# 2026-12-07; cov2d 12-06: the clause covers OPEN evidence only). One entry per terminal, fetched run: its job id, the
# commit holding its fetch, and the exact repo path and sha256 of its sacct row, fetch record (atime.json: a before AND an
# after for every path) and submit record (atime.txt: before-only rows, closed only by the fetch record). check_self()
# verifies every pin and parses the closure; a hit in an exempt file is then recorded, never refused. Every other
# atime-named file still refuses, and the protected test applies to the whole read set unchanged. A later run's records
# need their own entry, by review.
# COVERAGE-JOB CLOSURE (the director's ruling C, 2026-12-07), a separate rule used only by an entry with a "coverage"
# block: a submit row with no after-value closes only if it is a product row of readset-job.tsv as committed at the
# launch M (pinned), the code the run deployed is the pinned a0n_coverage.py and a0n_job.py (whose audit hook admits
# only the inputs and fine-rho rows, a0n_coverage.py:76-78), the row (in canonical form) is under none of the roots that
# preflight.json records: deploy and ns, and here and the three Python prefixes (PREFLIGHT_PYTHON_ROOTS), which a coverage
# entry must record unless it states a legacy_preflight basis; every root must be absolute, in normal form and not "/".
# The pinned evidence must show a clean run: fence-trips.log and the STOP-lines file 0 bytes, moved_undeclared == [] in
# the fetch record, and sacct COMPLETED. Every row the job opens closes by the rule above.
A0N = f"{MP}/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n"
SELF_RECORDS = {
    "A0-N run 1": {
        "job": "62751622",
        "fetch_commit": "a9cdc5fd23b6277bea5250f5fd1144ec61603c88",
        "sacct": (f"{A0N}/job-run-1/fetch/OUT-fetch/sacct-job.txt", "d1bb80a26b1164db02c4cabf23e4b55c2e7ae80128b3c45c7b44f4562fbc3823"),
        "fetch": (f"{A0N}/job-run-1/fetch/OUT-fetch/out/atime.json", "b7ca8332071425dfa020013a07c90f09e3d21dd409f7eebc6079b8b7c01ab3dd"),
        "submit": (f"{A0N}/job-run-1/submit/OUT-submit/atime.txt", "f4efb42c625ddbd19069bc32c8b404ff44596f36152d2552ddc8c5dab9fcf60e"),
    },
    "A0 coverage run 2": {
        "job": "62792852",
        "fetch_commit": "97e43f5e3feb6cda4f6b8e9f472534129f00fa77",
        "sacct": (f"{A0N}/cov-run-2/fetch/OUT-fetch/sacct-job.txt", "d828a687aaf2901883b6a7c1a0d6a77cc66144777039572f6d329097393a5e87"),
        "fetch": (f"{A0N}/cov-run-2/fetch/OUT-fetch/out/atime.json", "107754f35d6e7b33b55ecfffc47779364187bd147eeef123dabe097dfa79fe67"),
        "submit": (f"{A0N}/cov-run-2/submit/OUT-submit/atime.txt", "298294e8d356c6c4b1821b590a2cbee0b02afe8415dccabcf472abb25ae52dd6"),
        "coverage": {
            "launch_m": "788498da18e6db105d3befa68043701c6df342b8",
            "readset": (f"{A0N}/readset-job.tsv", "1e5937473e96a66eabc536abc9f3b2b2845fb9bd0661fa784afba31cc3f0dd3d"),
            "code": {f"{A0N}/a0n_coverage.py": "83e9032c1b4a3b927f90d8d1036b93bedc4498ea7f9c9215e90fb7a1a80097d0",
                     f"{A0N}/a0n_job.py": "2e3c3e7586e33d52ef149c833e2459e0d1540abab0b1ccdf0833ccf7b3d229a3"},
            "binding": (f"{A0N}/cov-run-2/submit/OUT-submit/binding-files.sha256", "f48b23b1fef0b6413cb2febabf61e9b0890b722c8a9f0b5b6c8a7363f2285149"),
            "preflight": (f"{A0N}/cov-run-2/fetch/OUT-fetch/out/preflight.json", "3453fb257797d4e2cf0fcc4fe9d12c276b66f7d3fb19a5a513f02997474ef033"),
            "fence_trips": (f"{A0N}/cov-run-2/fetch/OUT-fetch/out/fence-trips.log", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"),
            "stop_lines": (f"{A0N}/cov-run-2/fetch/OUT-fetch/STOP-LINES.txt", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"),
            # Grandfathered (the director's ruling, 2026-12-07, on cov2d's condition (a)): this job's preflight predates
            # PREFLIGHT_PYTHON_ROOTS: of the job's roots it records deploy and ns only.
            "legacy_preflight": "a0n_coverage.py at launch M 788498da records the deploy and ns roots in preflight.json "
                                "(:84-85), not HERE or the Python prefixes. "
                                "HERE lies inside deploy, the job's out and tmp inside ns, and PYTHON is under "
                                "/global/homes (connect-a0cov.sh:76), where no product row lies. cov2d ACCEPT and "
                                "the director's ruling, 2026-12-07.",
        },
    },
}
TERMINAL = {"COMPLETED", "FAILED", "CANCELLED", "TIMEOUT", "OUT_OF_MEMORY", "NODE_FAIL", "PREEMPTED", "BOOT_FAIL",
            "DEADLINE"}
PROTECTED_CONFIG = f"{MP}/5d-community-20261024/fd/rpd-reco/flux4-20261126/production-config.ready.json"
COUNTS = {"nominal": 40, "W1": 20, "W2": 20, "W3": 20, "stage0c_gibuu": 20, "closure_nuwro": 1,
          "A7_mnvtune": 16, "A7_genie_cv": 16, "A7_genie_mec": 16, "A7_nuwro": 16, "A7_gibuu": 16}
F4_TRUTH = {"mnvtune_half": "A7_mnvtune", "genie_cv_half": "A7_genie_cv", "genie_mec_half": "A7_genie_mec",
            "nuwro_cv_half": "A7_nuwro", "gibuu_cv_half": "A7_gibuu"}


class Refusal(Exception):
    pass


def show(repo: Path, path: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{path}"], capture_output=True, text=True,
                          check=True).stdout


def pinned(repo: Path, inv: tuple[str, str]) -> list[tuple[str, str]]:
    text = show(repo, inv[0])
    if not hashlib.sha256(text.encode()).hexdigest().startswith(inv[1]):
        raise Refusal(f"{inv[0]} is not {inv[1]}…")
    return [tuple(line.split(None, 1)) for line in text.splitlines() if line.strip()]


def build(repo: Path) -> list[dict]:
    rows = []
    for sha, path in pinned(repo, INV_S5E):
        parts = path.split("/runs/cand/assess/")
        if len(parts) == 2 and parts[1].split("/")[0] in ("nominal", "W1", "W2", "W3"):
            rows.append({"truth": parts[1].split("/")[0], "role": "product", "path": path, "sha256": sha})
    for sha, rel in pinned(repo, INV_STAGE0):
        if rel.startswith("runs/new_gibuu/"):
            rows.append({"truth": "stage0c_gibuu", "role": "product", "path": f"{STAGE0_ROOT}/{rel}", "sha256": sha})
    cm = json.loads(show(repo, CMODEL))["inputs"]["products_sha256"]["L-5D-PV_e_closure_nuwro"]
    rows.append({"truth": "closure_nuwro", "role": "product", "path": CLOSURE, "sha256": cm})
    for sha, path in pinned(repo, INV_F4):
        rows.append({"truth": F4_TRUTH[path.split("/f4/")[1].split("/")[0]], "role": "product", "path": path,
                     "sha256": sha})
    for truth, rel in FINE_RATIOS.items():
        rho = json.loads(show(repo, rel))["rho_npz"]
        rows.append({"truth": truth, "role": "fine-rho", "path": rho["path"], "sha256": rho["sha256"]})
    rows.append({"truth": "-", "role": "bank (bank_rowid.py only)", "path": BANK[0], "sha256": BANK[1]})
    got = {}
    for r in rows:
        if r["role"] == "product":
            got[r["truth"]] = got.get(r["truth"], 0) + 1
    if got != COUNTS:
        raise Refusal(f"product counts {got} != {COUNTS}")
    if len({r["path"] for r in rows}) != len(rows):
        raise Refusal("a path appears twice")
    return rows


def ancestors(p: str) -> list[str]:
    out = []
    while p not in ("/", ""):
        out.append(p)
        p = posixpath.dirname(p)
    return out


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _unreadable(run: str, path: str, x: Exception) -> Refusal:
    return Refusal(f"self record unreadable: {run}: {path}: {type(x).__name__}: {x}")


def _sha(repo: Path, path: str, run: str) -> str:
    """A self-record file's sha256; a read failure refuses and names the run and the file (F3; read #1806 finding 3)."""
    try:
        return sha256_file(repo / path)
    except OSError as x:
        raise _unreadable(run, path, x) from x


def _read(repo: Path, path: str, run: str) -> str:
    try:
        return (repo / path).read_text()
    except (OSError, UnicodeDecodeError) as x:
        raise _unreadable(run, path, x) from x


def _json(repo: Path, path: str, run: str):
    text = _read(repo, path, run)
    try:
        return json.loads(text)
    except ValueError as x:
        raise _unreadable(run, path, x) from x


def check_self(repo: Path, table: dict) -> dict:
    """Verifies each SELF_RECORDS entry and returns {exempt repo path: run name}. Every refusal names the run and the
    file: an untracked or re-pinned file, or a fetch commit that is not an ancestor or does not hold the fetch record
    ("self record changed"); a sacct row that is not this job's or not terminal, a fetch record path without both a
    before and an after atime, or a submit-record path absent from the fetch record with both values ("self record not
    closed"); a file that cannot be read or parsed ("self record unreadable: <run>: <file>"). Any other error, such as a
    malformed table entry, is a refusal too ("self record unreadable: <run>"), never a crash."""
    try:
        tracked = set(subprocess.run(["git", "-C", str(repo), "ls-files", "docs/orchestration"], capture_output=True,
                                     text=True, check=True).stdout.splitlines())
    except (OSError, subprocess.SubprocessError) as x:
        raise Refusal(f"self record unreadable: git ls-files: {type(x).__name__}: {x}") from x
    exempt = {}
    for run, e in table.items():
        try:
            exempt.update(_check_one(repo, tracked, run, e))
        except Refusal:
            raise
        except (OSError, subprocess.SubprocessError, UnicodeDecodeError, ValueError, KeyError, IndexError, TypeError,
                AttributeError) as x:
            raise Refusal(f"self record unreadable: {run}: {type(x).__name__}: {x}") from x
    return exempt


def _check_one(repo: Path, tracked: set, run: str, e: dict) -> dict:
    for key in ("sacct", "fetch", "submit"):
        path, pin = e[key]
        if path not in tracked:
            raise Refusal(f"self record changed: {run} {key} {path} is not tracked")
        if _sha(repo, path, run) != pin:
            raise Refusal(f"self record changed: {run} {key} {path} does not match its pin")
    sacct, fetch, submit = e["sacct"][0], e["fetch"][0], e["submit"][0]
    g = ["git", "-C", str(repo)]
    if subprocess.run(g + ["merge-base", "--is-ancestor", e["fetch_commit"], "HEAD"], capture_output=True).returncode:
        raise Refusal(f"self record changed: {run} fetch commit {e['fetch_commit']} is not an ancestor of HEAD")
    at = subprocess.run(g + ["show", f"{e['fetch_commit']}:{fetch}"], capture_output=True)
    if at.returncode:
        raise Refusal(f"self record changed: {run} fetch commit {e['fetch_commit']} does not hold {fetch} "
                      f"(git show rc {at.returncode})")
    if hashlib.sha256(at.stdout).hexdigest() != e["fetch"][1]:
        raise Refusal(f"self record changed: {run} {fetch} differs from the one fetch commit {e['fetch_commit']} holds")
    rows = [ln.split("|") for ln in _read(repo, sacct, run).splitlines() if ln.strip()]
    if len(rows) != 1 or len(rows[0]) < 3 or rows[0][0] != e["job"] or rows[0][2] not in TERMINAL:
        raise Refusal(f"self record not closed: {run} {sacct} does not show job {e['job']} terminal: {rows}")
    rec = _json(repo, fetch, run)
    before, after = rec.get("before_ns"), rec.get("after_ns")
    if not isinstance(before, dict) or not isinstance(after, dict) or not before:
        raise Refusal(f"self record not closed: {run} {fetch} has no before_ns/after_ns maps")
    for p in set(before) | set(after):
        if not (isinstance(before.get(p), int) and isinstance(after.get(p), int)):
            raise Refusal(f"self record not closed: {run} {fetch} lacks a before or an after for {p}")
    closable = _coverage_closable(repo, tracked, run, e, rec, rows[0]) if "coverage" in e else frozenset()
    lines = _read(repo, submit, run).splitlines()
    if not lines or not lines[0].strip().isdigit():
        raise Refusal(f"self record not closed: {run} {submit} has no epoch line")
    for ln in lines[1:]:
        parts = ln.split(" ", 2)
        if len(parts) != 3 or not parts[0].isdigit():
            raise Refusal(f"self record not closed: {run} {submit} row is malformed: {ln!r}")
        if not (parts[2] in before and parts[2] in after) and parts[2] not in closable:
            raise Refusal(f"self record not closed: {run} {submit} row not closed by {fetch}: {ln!r}")
    return {fetch: run, submit: run}


EMPTY_SHA256 = hashlib.sha256(b"").hexdigest()
PREFLIGHT_ROOTS = ("deploy", "ns")
# What else the job's audit hook lets it read (a0n_coverage.py:78). A coverage entry needs them recorded, unless the
# entry states a legacy_preflight basis (the director's ruling, 2026-12-07, on cov2d's condition (a)).
PREFLIGHT_PYTHON_ROOTS = ("here", "sys_prefix", "sys_base_prefix", "sys_exec_prefix")


def _canon(p: str) -> str:
    n = posixpath.normpath(p)
    return "/" + n.lstrip("/") if n.startswith("/") else n


def _coverage_closable(repo: Path, tracked: set, run: str, e: dict, rec: dict, sacct_row: list) -> frozenset:
    """The coverage-job closure rule (ruling C, 2026-12-07): the set of submit-record paths that may close without an
    after-value. Refuses, naming the run and file, unless every term holds; never loosens the rule for other rows."""
    cov = e["coverage"]
    for key in ("binding", "preflight", "fence_trips", "stop_lines"):
        path, pin = cov[key]
        if path not in tracked:
            raise Refusal(f"self record changed: {run} coverage {key} {path} is not tracked")
        if _sha(repo, path, run) != pin:
            raise Refusal(f"self record changed: {run} coverage {key} {path} does not match its pin")
    for key in ("fence_trips", "stop_lines"):
        path, pin = cov[key]
        if pin != EMPTY_SHA256 or (repo / path).stat().st_size != 0:
            raise Refusal(f"self record not closed: {run} coverage {key} {path} is not empty")
    if rec.get("moved_undeclared") != []:
        raise Refusal(f"self record not closed: {run} {e['fetch'][0]} moved_undeclared is not []")
    if sacct_row[2] != "COMPLETED":
        raise Refusal(f"self record not closed: {run} {e['sacct'][0]} is {sacct_row[2]}, not COMPLETED")
    m = cov["launch_m"]
    g = ["git", "-C", str(repo)]
    if subprocess.run(g + ["merge-base", "--is-ancestor", m, "HEAD"], capture_output=True).returncode:
        raise Refusal(f"self record changed: {run} coverage launch M {m} is not an ancestor of HEAD")
    missing = sorted({"a0n_coverage.py", "a0n_job.py"} - {posixpath.basename(c) for c in cov["code"]})
    if missing:     # the rule rests on these two files' audit-hook allow-list (read #1806 finding 2)
        raise Refusal(f"self record changed: {run} coverage code does not pin {missing}")
    if posixpath.basename(cov["readset"][0]) != "readset-job.tsv":
        raise Refusal(f"self record changed: {run} coverage readset {cov['readset'][0]} is not readset-job.tsv")
    pins = dict(cov["code"])
    pins[cov["readset"][0]] = cov["readset"][1]
    blobs = {}
    for path, pin in pins.items():
        b = subprocess.run(g + ["show", f"{m}:{path}"], capture_output=True)
        if b.returncode:
            raise Refusal(f"self record changed: {run} launch M {m} does not hold {path} (git show rc {b.returncode})")
        if hashlib.sha256(b.stdout).hexdigest() != pin:
            raise Refusal(f"self record changed: {run} {path} at launch M {m} does not match its pin")
        blobs[path] = b.stdout
    bound = {}
    for ln in _read(repo, cov["binding"][0], run).splitlines():
        f = ln.split()
        if len(f) == 2:
            bound[f[1]] = f[0]
    for path, pin in pins.items():
        if bound.get(path) != pin:
            raise Refusal(f"self record not closed: {run} {cov['binding'][0]} does not bind {path} at {pin}")
    pre = _json(repo, cov["preflight"][0], run)
    if not isinstance(pre, dict) or pre.get("job") != e["job"]:
        raise Refusal(f"self record not closed: {run} {cov['preflight'][0]} is not job {e['job']}")
    keys = PREFLIGHT_ROOTS + PREFLIGHT_PYTHON_ROOTS
    if not all(k in pre for k in PREFLIGHT_PYTHON_ROOTS):
        legacy = cov.get("legacy_preflight")
        if not (isinstance(legacy, str) and legacy.strip()):
            raise Refusal(f"self record not closed: {run} {cov['preflight'][0]} does not record "
                          f"{', '.join(PREFLIGHT_PYTHON_ROOTS)}, and the entry states no legacy_preflight basis")
        keys = PREFLIGHT_ROOTS + tuple(k for k in PREFLIGHT_PYTHON_ROOTS if k in pre)    # any recorded ones still count
    # Every root must be absolute, in normal form with exactly one leading "/" (normpath keeps a leading "//", which
    # would exclude nothing), and not the filesystem root: a root that would exclude nothing refuses (the director's
    # rulings, 2026-12-07, on cov2d's condition (b) and its "//" finding).
    roots = []
    for k in keys:
        v = pre.get(k)
        n = v if isinstance(v, str) else ""
        if not posixpath.isabs(n):
            raise Refusal(f"self record not closed: {run} {cov['preflight'][0]} root {k} {v!r} is not an absolute path")
        if n != posixpath.normpath(n) or n.startswith("//"):
            raise Refusal(f"self record not closed: {run} {cov['preflight'][0]} root {k} {v!r} is not in normal form "
                          f"(one leading /, equal to its normpath)")
        if n == "/":
            raise Refusal(f"self record not closed: {run} {cov['preflight'][0]} root {k} {v!r} is the filesystem root")
        roots.append(n + "/")
    try:
        text = blobs[cov["readset"][0]].decode()
    except UnicodeDecodeError as x:
        raise _unreadable(run, cov["readset"][0], x) from x
    table = [ln.split("\t") for ln in text.splitlines() if ln]
    if not table or table[0] != ["truth", "role", "read_mode", "path", "sha256"]:
        raise Refusal(f"self record changed: {run} {cov['readset'][0]} header {table[0] if table else 'absent'}")
    rows = [dict(zip(table[0], r)) for r in table[1:]]
    # Rows are compared in canonical form (normpath, then one leading "/"), so another spelling of a path (a//b,
    # a/./b, //a/b) is the same path: an opened path stays opened, and a root still covers it.
    opened = {_canon(r["path"]) for r in rows if r["role"] in ("inputs", "fine-rho")}
    out = set()
    for r in rows:
        q = _canon(r["path"])
        if r["role"] == "product" and q not in opened and not any(q + "/" == x or q.startswith(x) for x in roots):
            out.add(r["path"])
    return frozenset(out)


def fence(repo: Path, rows: list[dict]) -> dict:
    exempt = check_self(repo, SELF_RECORDS)
    prot = [q.rstrip("/") for q in json.loads(show(repo, PROTECTED_CONFIG))["cov2d_protected_paths"]]
    if len(prot) != 36:
        raise Refusal(f"{len(prot)} protected paths, expected 36")
    hits = []
    traversal = set()   # a proper ancestor of a read path that sits above a protected path: reported, not refused
    for r in rows:
        t = r["path"]
        for q in prot:
            if t == q or t.startswith(q + "/") or q.startswith(t + "/") or q in ancestors(t):
                hits.append((t, q))
        for a in ancestors(t)[1:]:
            if not a.startswith(P + "/"):
                continue        # the user root and above are traversed by every path; reported once, below
            for q in prot:
                if q.startswith(a + "/"):
                    traversal.add((a, q))
    atime_files = [f for f in subprocess.run(["git", "-C", str(repo), "ls-files", "docs/orchestration"],
                                             capture_output=True, text=True, check=True).stdout.splitlines()
                   if "atime" in f.lower()]
    atime_hits, agreed, self_hits = [], [], []
    for f in atime_files:
        text = (repo / f).read_text(errors="replace")
        for r in rows:
            if r["path"] in text:
                if f in exempt:
                    self_hits.append((r["path"], f))
                    continue
                ok = r["path"] in ATIME_AGREED and f.endswith(ATIME_AGREED[r["path"]][0])
                (agreed if ok else atime_hits).append((r["path"], f))
    if hits or atime_hits:
        raise Refusal(f"fence: protected hits ({len(hits)}) {hits}, atime hits ({len(atime_hits)}) {atime_hits}")
    for r in rows:
        r["read_mode"] = "strict-A" if any(a[0] == r["path"] for a in agreed) else "plain"
    return {"protected_paths": len(prot), "atime_files": len(atime_files), "hits": 0,
            "root_traversed": P,
            "traversal_relations_accepted": [{"ancestor": a, "above_protected": q} for a, q in sorted(traversal)],
            "atime_agreed": [{"path": a[0], "file": a[1], "basis": ATIME_AGREED[a[0]][1]} for a in agreed],
            "atime_hits_remaining": [],
            "self_exempt_records": len(exempt),
            "self_exempt_hits_per_file": {f: sum(1 for h in self_hits if h[1] == f) for f in sorted(exempt)}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        rows = build(a.repo)
        f = fence(a.repo, rows)
    except Refusal as e:
        print(f"REFUSED: {e}")
        return 3
    a.out.write_text("truth\trole\tread_mode\tpath\tsha256\n" + "".join(
        f"{r['truth']}\t{r['role']}\t{r['read_mode']}\t{r['path']}\t{r['sha256']}\n" for r in rows))
    print(json.dumps({"rows": len(rows), "products": sum(r["role"] == "product" for r in rows), "fence": f}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
