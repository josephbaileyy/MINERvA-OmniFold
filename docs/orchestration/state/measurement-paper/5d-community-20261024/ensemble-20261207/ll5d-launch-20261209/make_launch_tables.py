#!/usr/bin/env python3
"""ENSEMBLE (B), the ll5d_b launch package: the class table, generated from committed files at two pinned commits
(read with ``git show``; nothing copied by hand, no digest typed).

    python3 -I make_launch_tables.py --repo <checkout> --commit <main, 40 hex> --producer <40 hex> --out tables

Sources at --commit:
* the member rows: ``ll5d-package/tables/rerun-tasks.tsv`` (1,662 reruns, each with its tape reference) and
  ``stat-new-tasks.tsv`` (A2's 3,900 new stat ids);
* the new pins, the new manifest, ``relocation.json`` and the generator's run record (``ll5d-package/newpins-20261208/``);
* the old pins (``fd/receipts-1b/stage2/pins.json``) and the old SF1 manifest;
* A3 (``LL5D-AMENDMENT-A3-NEWPINS.md``): the OLD pins sha256 that ``rerun-check --pins-old`` takes is EXTRACTED from
  A3 §6's sentence "`pins_sha256` may differ only as the exact pair old `<sha>`", and must equal the sha256 of the old
  pins file's bytes, ``relocation.json``'s ``old_pins_sha256`` and the generator run's ``--expect-old-pins-sha256``;
* the staging receipt (``staging-20261208/run-20261208T094415Z/c.out``): every staged read's size, mtime_ns, sha256;
* the fence (``production-config.ready.json``, its 36 ``cov2d_protected_paths``), as the pilot pins it;
* A3 §6's relocation verifier (``a3_relocation_check.py``) and its verdict file: the verdict must be PASS with no
  problems and name exactly the pins pair above. The launch driver runs the verifier's ``verify-verdict`` on them.
At --producer (the class's one deploy: LL5D's bulk and pilot-r2 ran at it): the sha256 of every ``nd-unfolding/*.py``
(the whole import chain is among them, A3 §5) and of ``f1-prep-SHA256SUMS`` (``fd_1b_toys.F1_SUMS``), which must
equal the staged ``prep/f1-prep-SHA256SUMS``'s receipt sha256.

Writes (refusing to overwrite): ``ll5d-launch.json`` (the class table), ``rerun-manifest.tsv`` (product, sha256:
``ens_ll5d_b.py rerun-check``'s manifest), ``fix-files.json``, and set new's ``new-inputs.json`` (``ensemble-inputs/1``)
and ``new-roster.tsv`` (``ensemble-roster/1``: its argv shas are ``ens_capture.argv_sha256`` of the repo-relative
writer argv, imported from the checkout and refused unless its bytes are --commit's). Every count and every
cross-check is asserted; a failure writes nothing.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

B = "docs/orchestration/state/measurement-paper/5d-community-20261024"
E = f"{B}/ensemble-20261207"
HERE = f"{E}/ll5d-launch-20261209"
PKG = f"{E}/ll5d-package"
NEWPINS = f"{PKG}/newpins-20261208"
SRC = {
    "rerun": f"{PKG}/tables/rerun-tasks.tsv",
    "new": f"{PKG}/tables/stat-new-tasks.tsv",
    "pins_new": f"{NEWPINS}/pins.json",
    "manifest_new": f"{NEWPINS}/inputs-sha256.txt",
    "relocation": f"{NEWPINS}/relocation.json",
    "newpins_run": f"{NEWPINS}/RUN.txt",
    "pins_old": f"{B}/fd/receipts-1b/stage2/pins.json",
    "manifest_old": "docs/orchestration/state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt",
    "a3": f"{B}/LL5D-AMENDMENT-A3-NEWPINS.md",
    "a2": f"{B}/LL5D-AMENDMENT-A2-STAT2000.md",
    "receipt": f"{E}/staging-20261208/run-20261208T094415Z/c.out",
    "fence": f"{B}/fd/rpd-reco/p0e1-20261126/production-config.ready.json",
    # A3 §6 "Where the verdict comes from": tier3's verifier and the verdict it checks (bound at A3's merge commit)
    "a3_checker": f"{B}/a3-relocation-20261209/a3_relocation_check.py",
    "a3_verdict": f"{B}/a3-relocation-20261209/run-20261209T031916Z/verdict.json",
    # KNOWN_ISSUES 113's re-pin (the director, 2026-12-12): every task's member set, built by split_sets.py
    "member_sets": f"{E}/ll5d-repin-fixed-20261212/member-sets.tsv",
    # the 135 release manifest ens_capture pins (RELEASE/RELEASE_SHA): each fixed member's --class is its row's class
    "release": f"{B}/release-finegrid-20261207/RELEASE-MANIFEST.tsv",
    "ens_capture": "nd-unfolding/ensemble/ens_capture.py",
}
RELEASE_SHA = re.compile(r'^RELEASE_SHA = "([0-9a-f]{64})"$', re.M)
F1_SUMS = f"{B}/fd/receipts-f1/run/cluster/f1b3/prep/f1-prep-SHA256SUMS"   # fd_1b_toys.py:75 at the producer
STAGE = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
REF_DIR = "pscratch/sd/j/josephrb/ll5d-unfolds-r2"           # every reference's directory inside its tar
TARS = ("toys.tar", "null_roles.tar", "extras.tar")
HPSS = "/home/j/josephrb/mnv-ll5d-unfolds-r2-20261116"
#: the staged run-side reads every call names (A3 §3; the receipt's inputs part), by WORLD flag
WORLD_FILES = {"--npz": "inputs/of_inputs_5d.npz", "--bkg": "inputs/bkg_dump.npz",
               "--flux-constraint": "inputs/sorted_NuEConstraint_FHC_RHC_IMD.txt",
               "--flux-table": "inputs/flux_universes.npz"}
PREP = "prep"
PREP_N = 10
CLIP = {"g18": "clipprep/gate-g18.clipprep.npz", "ar23": "clipprep/gate-ar23.clipprep.npz"}
EXPECT = {"rerun": 1662, "new": 3900, "toys.tar": 1200, "null_roles.tar": 454, "extras.tar": 8, "receipt": 751,
          "pins": 701, "new_inputs": 749}
#: KNOWN_ISSUES 113 (the director, 2026-12-12): re-smoke 5 is the third set, ``validation``, of exactly these five
#: members (route ``validation`` for the fix's three, ``cbind`` for the two witnesses); production adopts their products
VALIDATION_SET = {"ll5d_ar23_toy_all_4761060.npz": "validation", "ll5d_ar23_stat_1.npz": "validation",
                  "ll5d_data_control_setA_b1.npz": "validation", "ll5d_ar23_central_T.npz": "cbind",
                  "ll5d_ar23_clipmean_all.npz": "cbind"}
ROUTES = ("validation", "cbind", "fixval", "refree")
FIXED_ROUTES = ("validation", "fixval")          # run --fix-validation against the member's own v1 product
SET_ROUTES = {"validation": {"validation", "cbind"}, "rerun": {"cbind", "fixval"}, "new": {"refree"}}
EXPECT_SETS = {"validation": 5, "rerun": 1657, "new": 3900}
FIX_SCHEMA = "ensemble-fix-files/1"
#: set new (the director, 2026-12-12, set-new scope ruling): tier3's FixFreeMode (``ens_ll5d_fix.py run
#: --reference-free``), C-SAMECODE from RS5's stat-1 FIX validation, with its frozen roster (``ensemble-roster/1``) and
#: input manifest (``ensemble-inputs/1``) built here beside the table, in the re-pin, so RS5 runs on the code and table
#: production uses (validation_gate's C-SAMECODE compares both)
NEW_VALIDATION = "ll5d_ar23_stat_1.npz"
NEW_INPUTS = f"{HERE}/tables/new-inputs.json"
NEW_ROSTER = f"{HERE}/tables/new-roster.tsv"
SCRATCH_ROOT = "/pscratch/sd/j/josephrb/"         # a staged input's manifest name is its path below this root
#: the writer's directory inputs (ens_ll5d_b.READ_DIRS) -> the world key that holds each
WORLD_DIRS = {"bank": "bank", "detector-dir": "detector_dir", "prep": "prep"}
DEFINITION = "135"
WRITER = "ll5d_b"
MERGE_PR = re.compile(r"Merge pull request #([1-9][0-9]*) ")
A3_SENTENCE = re.compile(r"`pins_sha256` may differ only as the exact pair old\s+`([0-9a-f]{64})`")
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")


class Refused(Exception):
    pass


#: A member's truth, role and item are parsed from its product name, never stored beside it: a bare LL5D toy item
#: (`all_<seed>`) on a tracked line would be a seed-range collision for test_ll5d's Seeds check, which credits a seed
#: token only inside a product name.
PRODUCT = re.compile(r"ll5d_(g18|ar23|data)_(central|seed|block|stat|toy|clipmean|control)_([A-Za-z0-9_+-]+)\.npz")


def parse_product(name: str) -> tuple[str, str, str]:
    m = PRODUCT.fullmatch(name)
    if not m:
        raise Refused(f"{name} is not an ll5d_<truth>_<role>_<item>.npz product name")
    return m.group(1), m.group(2), m.group(3)


def show(repo: Path, commit: str, path: str) -> bytes:
    r = subprocess.run(["git", "-C", str(repo), "show", f"{commit}:{path}"], capture_output=True)
    if r.returncode != 0:
        raise Refused(f"git show {commit}:{path} rc={r.returncode}: {r.stderr.decode().strip()}")
    return r.stdout


def ls_py(repo: Path, commit: str) -> list[str]:
    r = subprocess.run(["git", "-C", str(repo), "ls-tree", "--name-only", f"{commit}", "nd-unfolding/"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise Refused(f"git ls-tree {commit} rc={r.returncode}")
    return sorted(p for p in r.stdout.split() if p.endswith(".py"))


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ---------------------------------------------------------------------------------------------- the writer argv

def deployed(wrapper, rel: str) -> str:
    """A wrapper file as the writer argv names it: absolute under the deploy, or (``wrapper`` None: set new, whose step
    runs with the deploy root as its working directory) repo-relative, so the frozen roster's argv sha is the same in
    every deploy (the director, 2026-12-12)."""
    return rel if wrapper is None else str(Path(wrapper) / rel)


def world_argv(table: dict, wrapper) -> list[str]:
    w, f = table["world"], table["world"]["files"]
    return ["--npz", f["--npz"], "--bkg", f["--bkg"], "--bank", w["bank"], "--detector-dir", w["detector_dir"],
            "--pins", deployed(wrapper, w["pins"]), "--expect-pins-sha256", table["pins_pair"]["new"],
            "--flux-constraint", f["--flux-constraint"], "--flux-table", f["--flux-table"],
            "--expect-flux-table-sha256", w["expect_flux_table_sha256"], "--prep", w["prep"],
            "--manifest", deployed(wrapper, w["manifest"]), "--expect-manifest-sha256", table["manifest_new_sha256"]]


def writer_argv(table: dict, wrapper, member: dict, out) -> list[str]:
    truth, role, item = parse_product(member["product"])
    argv = ["unfold", *world_argv(table, wrapper), "--truth", truth, "--role", role, "--items", item,
            "--out", str(out), "--threads", str(table["world"]["threads"])]
    if role == "clipmean":
        cp = table["clip_prep"][truth]
        argv += ["--clip-prep", cp["path"], "--expect-clip-prep-sha256", cp["sha256"]]
    return argv


def argv_root(member: dict, wrapper):
    """The deploy root a member's writer argv names its wrapper files under: None (repo-relative) for set new."""
    return None if member["set"] == "new" else wrapper


# ---------------------------------------------------------------------------------------------- set new's files

def capture_modules(repo: Path, commit: str):
    """ens_capture and ensemble_common from the checkout, refused unless their bytes are the ones at ``commit``: the
    roster's argv sha and the manifest's parse are the wrapper's own functions, never a copy."""
    import importlib
    ens = Path(repo) / "nd-unfolding/ensemble"
    for name in ("ens_capture.py", "ensemble_common.py"):
        if sha((ens / name).read_bytes()) != sha(show(repo, commit, f"nd-unfolding/ensemble/{name}")):
            raise Refused(f"{ens / name} is not its bytes at {commit}")
    if str(ens) not in sys.path:
        sys.path.insert(0, str(ens))
    return importlib.import_module("ens_capture"), importlib.import_module("ensemble_common")


def new_inputs(rec: dict, world: dict, wrapper_files: dict, ec) -> bytes:
    """Set new's ``ensemble-inputs/1`` (definition 135): every file the writer reads. Each staged file (the world's four
    and every receipted file under its three directories) is named by its path below SCRATCH_ROOT with the staging
    receipt's sha256; --pins and --manifest by their repository path with their committed bytes' sha256. Refused unless
    the wrapper's own reader parses it and each read matches exactly its own entry (``match_input``), the
    repo-relative ones under two different deploy roots."""
    staged = sorted(p for p in rec if p in world["files"].values()
                    or any(p.startswith(world[k] + "/") for k in WORLD_DIRS.values()))
    if any(not p.startswith(SCRATCH_ROOT) for p in staged):
        raise Refused(f"a staged read is not under {SCRATCH_ROOT}")
    entries = [{"name": p[len(SCRATCH_ROOT):], "sha256": rec[p]["sha256"], "receipt": SRC["receipt"]} for p in staged]
    entries += [{"name": world[k], "sha256": sha(raw), "receipt": None} for k, raw in sorted(wrapper_files.items())]
    entries.sort(key=lambda e: e["name"])
    raw = (json.dumps({"schema": ec.SCHEMA_INPUTS, "definition": DEFINITION, "inputs": entries}, indent=1,
                      sort_keys=True) + "\n").encode()
    parsed = ec.input_manifest(raw, DEFINITION)
    by_name = {e["name"]: e for e in parsed}
    for p in staged:
        if ec.match_input(p, parsed) is not by_name[p[len(SCRATCH_ROOT):]]:
            raise Refused(f"{p} matches another manifest entry")
    for root in ("/deploy/a", "/other/deploy-b"):
        for k in wrapper_files:
            if ec.match_input(f"{root}/{world[k]}", parsed) is not by_name[world[k]]:
                raise Refused(f"{world[k]} matches another manifest entry under {root}")
    for flag, p in world["files"].items():
        if p not in staged:
            raise Refused(f"{flag} {p} is not in the input manifest")
    for k in WORLD_DIRS.values():
        if not any(p.startswith(world[k] + "/") for p in staged):
            raise Refused(f"the directory {world[k]} has no receipted file")
    return raw


def new_roster(table: dict, members: list[dict], cap, ec) -> tuple[bytes, str]:
    """Set new's frozen ``ensemble-roster/1``: one row per member (definition 135, the stat-1 validation's class, writer
    ll5d_b, its product stem, ``ens_capture.argv_sha256`` of its repo-relative writer argv). Returns (bytes, class)."""
    by_product = {m["product"]: m for m in members}
    val = by_product.get(NEW_VALIDATION) or {}
    klass = val.get("klass")
    if val.get("set") != "validation" or val.get("route") != "validation" or not klass:
        raise Refused(f"{NEW_VALIDATION} is not a classed fix-validation member of set validation")
    cap.check_class(klass, WRITER)
    lines = [f"# {ec.SCHEMA_ROSTER}", "\t".join(ec.ROSTER_COLUMNS)]
    for m in members:
        if m["set"] != "new":
            continue
        if parse_product(m["product"])[1] != parse_product(NEW_VALIDATION)[1]:
            raise Refused(f"{m['product']}: set new holds only the validation's role")
        lines.append("\t".join((DEFINITION, klass, WRITER, m["product"][:-4],
                                 cap.argv_sha256(writer_argv(table, None, m, "/out")))))
    raw = ("\n".join(lines) + "\n").encode()
    news = [m for m in members if m["set"] == "new"]
    # each row's sha is the same at another --out (the roster binds every argv token but --out); the wrapper's own
    # reader (which parses the WHOLE roster on every call: once per row would be quadratic) takes the first, a middle
    # and the last row there
    rows = {line.split("\t")[3]: line.split("\t")[4] for line in lines[2:]}
    if any(rows[m["product"][:-4]] != cap.argv_sha256(writer_argv(table, None, m, "/elsewhere/out")) for m in news):
        raise Refused("a roster argv sha depends on --out")
    for m in (news[0], news[len(news) // 2], news[-1]) if news else ():
        ec.roster_row(raw, DEFINITION, WRITER, m["product"][:-4],
                      cap.argv_sha256(writer_argv(table, None, m, "/elsewhere/out")))
    return raw, klass


def tsv_rows(raw: bytes) -> list[dict]:
    text = "".join(l + "\n" for l in raw.decode().splitlines() if l and not l.startswith("# generated"))
    return list(csv.DictReader(io.StringIO(text), delimiter="\t"))


def receipt_rows(raw: bytes) -> dict[str, dict]:
    rows = {}
    for line in raw.decode().splitlines():
        f = line.split("\t")
        if f[0] != "RECEIPT":
            continue
        if len(f) != 5 or not HEX64.fullmatch(f[4]) or f[1] in rows:
            raise Refused(f"malformed or duplicate receipt row: {line[:200]}")
        rows[f[1]] = {"size": int(f[2]), "mtime_ns": int(f[3]), "sha256": f[4]}
    return rows


def pins_old_from_a3(text: str) -> str:
    hits = A3_SENTENCE.findall(text)
    if len(hits) != 1:
        raise Refused(f"A3 §6's pins-pair sentence is found {len(hits)} times, not once")
    return hits[0]


def newpins_run_stdout(text: str) -> dict:
    lines = text.splitlines()
    try:
        out = json.loads(lines[lines.index("stdout:") + 1])
    except (ValueError, IndexError) as exc:
        raise Refused(f"the new-pins run record has no stdout JSON line: {exc}")
    m = re.search(r"--expect-old-pins-sha256 ([0-9a-f]{64})", text)
    out["expect_old_pins_sha256"] = m.group(1) if m else None
    m = re.search(r"^rc=(\d+)$", text, re.M)
    out["rc"] = int(m.group(1)) if m else None
    return out


def fix_files(repo: Path, producer: str) -> dict:
    """The fix's declared files (``ensemble-fix-files/1``), derived from the producer commit itself: it must be the fix
    PR's merge (two parents, subject "Merge pull request #N"), and the files are every non-test ``nd-unfolding``
    ``.py`` the merge changes against its first parent, each with its sha256 at the producer. Nothing is typed."""
    r = subprocess.run(["git", "-C", str(repo), "rev-list", "--parents", "-n", "1", producer], capture_output=True,
                       text=True)
    parents = r.stdout.split()[1:] if r.returncode == 0 else []
    subj = subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%s", producer], capture_output=True,
                          text=True)
    m = MERGE_PR.match(subj.stdout) if subj.returncode == 0 else None
    if len(parents) != 2 or not m:
        raise Refused(f"the producer {producer} is not a PR merge commit (parents {len(parents)}, subject "
                      f"{subj.stdout.strip()[:80]!r})")
    d = subprocess.run(["git", "-C", str(repo), "diff", "--name-only", parents[0], producer, "--", "nd-unfolding/"],
                       capture_output=True, text=True)
    if d.returncode != 0:
        raise Refused(f"git diff {parents[0]} {producer} rc={d.returncode}")
    paths = sorted(x for x in d.stdout.split() if x.endswith(".py") and "/tests/" not in x)
    names = [Path(x).name for x in paths]
    if not paths or len(set(names)) != len(names):
        raise Refused(f"the fix's changed producer files are empty or not unique by basename: {paths}")
    return {"schema": FIX_SCHEMA, "pr": int(m.group(1)), "head": parents[1],
            "files": {Path(x).name: sha(show(repo, producer, x)) for x in paths}}


def release_classes(members: list[dict], raw_release: bytes, raw_capture: bytes) -> None:
    """Each member with a saved 135 product (a fix-validation route, ``FIXED_ROUTES``, or ``cbind``) gets ``klass``: its
    ONE class in the release manifest ens_capture pins (fix validation's and C-BIND's ``--class``, each checked there
    against the same manifest)."""
    pinned = RELEASE_SHA.findall(raw_capture.decode())
    if pinned != [sha(raw_release)]:
        raise Refused("the release manifest is not the one ens_capture.py pins (RELEASE_SHA)")
    cls = {}
    for r in tsv_rows(raw_release):
        if r.get("content") == "fine-grid unfold":
            cls.setdefault(r["file_name"], set()).add(r["ensemble"])
    for m in members:
        if m["route"] in (*FIXED_ROUTES, "cbind"):
            got = cls.get(m["product"], set())
            if len(got) != 1:
                raise Refused(f"{m['product']}: {len(got)} classes in the release manifest, not one")
            m["klass"] = got.pop()


def route_members(members: list[dict], raw_sets: bytes) -> dict:
    """Each member's route from member-sets.tsv, and the ``validation`` set's five; returns the per-set counts.
    Refuses unless the file names exactly the table's products, every route is legal in its set, and the counts hold."""
    rows = tsv_rows(raw_sets)
    want = {m["product"] for m in members}
    route = {r["product"]: r["set"] for r in rows}
    if len(rows) != len(route) or set(route) != want or not set(route.values()) <= set(ROUTES):
        raise Refused("member-sets.tsv does not name exactly the table's products, once each, with known routes")
    for m in members:
        m["route"] = route[m["product"]]
        if m["product"] in VALIDATION_SET:
            if m["set"] != "rerun" or m["route"] != VALIDATION_SET[m["product"]]:
                raise Refused(f"{m['product']}: a validation-set member must be a rerun with route "
                              f"{VALIDATION_SET[m['product']]}")
            m["set"] = "validation"
        if m["route"] not in SET_ROUTES[m["set"]]:
            raise Refused(f"{m['product']}: route {m['route']} is not allowed in set {m['set']}")
    counts = {k: sum(m["set"] == k for m in members) for k in EXPECT_SETS}
    if counts != EXPECT_SETS:
        raise Refused(f"set counts {counts}, not {EXPECT_SETS}")
    return counts


def build(repo: Path, commit: str, producer: str) -> tuple[dict, str]:
    raw = {k: show(repo, commit, p) for k, p in SRC.items()}
    digest = {k: sha(v) for k, v in raw.items()}
    # --- the pins pair (A3 §6): old extracted from A3 and cross-checked three ways; new computed
    pins_old = pins_old_from_a3(raw["a3"].decode())
    reloc = json.loads(raw["relocation"])
    run = newpins_run_stdout(raw["newpins_run"].decode())
    checks = {
        "pins_old_is_file": pins_old == digest["pins_old"],
        "pins_old_is_relocation": pins_old == reloc.get("old_pins_sha256"),
        "pins_old_is_generator_argv": pins_old == run["expect_old_pins_sha256"],
        "pins_new_is_relocation": digest["pins_new"] == reloc.get("new_pins_sha256"),
        "pins_new_is_generator_stdout": digest["pins_new"] == run.get("new_pins_sha256"),
        "manifest_new_is_relocation": digest["manifest_new"] == reloc.get("new_manifest_sha256"),
        "manifest_new_is_generator_stdout": digest["manifest_new"] == run.get("new_manifest_sha256"),
        "manifest_old_is_relocation": digest["manifest_old"] == reloc.get("old_manifest_sha256"),
        "generator_pass": run.get("new_pins") == "PASS" and run.get("rc") == 0,
        "receipt_is_relocation": digest["receipt"] == reloc.get("receipt_file_sha256"),
        "pins_new_old_distinct": pins_old != digest["pins_new"],
    }
    verdict = json.loads(raw["a3_verdict"])
    checks["a3_verdict_pass"] = verdict.get("verdict") == "PASS" and verdict.get("problems") == []
    checks["a3_verdict_pins_pair"] = verdict.get("pins_pair") == [pins_old, digest["pins_new"]]
    pins_new_doc = json.loads(raw["pins_new"])
    checks["pins_new_roots"] = (pins_new_doc.get("bank"), pins_new_doc.get("detector_dir")) == (
        f"{STAGE}/bank", f"{STAGE}/bank_detector")
    checks["pins_new_count"] = len(pins_new_doc.get("files", {})) == EXPECT["pins"]
    cv_path = f"{STAGE}/bank/cv.npz"
    cv = pins_new_doc.get("files", {}).get(cv_path)
    checks["cv_pinned"] = bool(cv and HEX64.fullmatch(cv.get("sha256", "")))
    # --- the receipt: every staged read the calls name
    rec = receipt_rows(raw["receipt"])
    checks["receipt_rows"] = len(rec) == EXPECT["receipt"]
    world_reads = {}
    for flag, rel in WORLD_FILES.items():
        p = f"{STAGE}/{rel}"
        if p not in rec:
            raise Refused(f"the receipt has no row for {p}")
        world_reads[p] = rec[p]
    prep = {p: r for p, r in rec.items() if p.startswith(f"{STAGE}/{PREP}/")}
    checks["prep_count"] = len(prep) == PREP_N
    world_reads.update(prep)
    clip = {}
    for truth, rel in CLIP.items():
        p = f"{STAGE}/{rel}"
        if p not in rec:
            raise Refused(f"the receipt has no row for {p}")
        clip[truth] = {"path": p, **rec[p]}
    # --- the producer's code and the toys' prep sums (A3 §5)
    if not HEX40.fullmatch(producer):
        raise Refused("--producer must be 40 hex")
    code = {p: sha(show(repo, producer, p)) for p in ls_py(repo, producer)}
    f1 = sha(show(repo, producer, F1_SUMS))
    checks["f1_sums_is_staged"] = f1 == rec.get(f"{STAGE}/{PREP}/f1-prep-SHA256SUMS", {}).get("sha256")
    checks["producer_has_writer"] = all(f"nd-unfolding/{m}" in code for m in ("ll5d_b.py", "ll5d.py", "fd_1b_inv.py"))
    # --- the fence
    fence = json.loads(raw["fence"])
    roots = [r.rstrip("/") for r in fence["cov2d_protected_paths"]]
    checks["fence_36"] = len(roots) == 36
    staged = [cv_path, *world_reads, *(c["path"] for c in clip.values()), f"{STAGE}/bank", f"{STAGE}/bank_detector"]
    checks["no_staged_read_fenced"] = not any(s == r or s.startswith(r + "/") or r.startswith(s + "/")
                                              for s in staged for r in roots)
    # --- the members
    reruns, news = tsv_rows(raw["rerun"]), tsv_rows(raw["new"])
    checks["rerun_count"] = len(reruns) == EXPECT["rerun"]
    checks["new_count"] = len(news) == EXPECT["new"]
    members, manifest, by_product = [], [], {}
    for r in reruns:
        loc = r["ref_location"]
        m = re.fullmatch(r"hpss:(/[^#]+)#(.+)", loc)
        if not m or m.group(2) != f"{REF_DIR}/{r['product']}" or Path(m.group(1)).name not in TARS \
                or str(Path(m.group(1)).parent) != HPSS or not HEX64.fullmatch(r["ref_sha256"]):
            raise Refused(f"{r['product']}: reference {loc} is not {HPSS}/<tar>#{REF_DIR}/<product>")
        if r["product"] != f"ll5d_{r['truth']}_{r['role']}_{r['item']}.npz" or parse_product(r["product"]) != (
                r["truth"], r["role"], r["item"]):
            raise Refused(f"{r['product']} is not ll5d_<truth>_<role>_<item>.npz")
        row = {"name": r["product"][:-4], "set": "rerun", "product": r["product"],
               "reference_tape": {"hpss_tar": m.group(1), "member": m.group(2), "sha256": r["ref_sha256"],
                                  "bytes": int(r["ref_bytes"])}}
        row["code_reference"] = row["reference_tape"]["member"]
        members.append(row)
        by_product[r["product"]] = row
        manifest.append(f"{r['product']}\t{r['ref_sha256']}")
    for tar in TARS:
        checks[f"refs_{tar}"] = sum(Path(x["reference_tape"]["hpss_tar"]).name == tar for x in members) == EXPECT[tar]
    for r in news:
        ref = by_product.get(r["reference_product"])
        if not (ref and ref["product"] == f"ll5d_{r['truth']}_stat_1.npz"
                and r["reference_argv_item"] == "1" and r["role"] == "stat" and 51 <= int(r["item"]) <= 2000):
            raise Refused(f"{r['product']}: its reference is not the same tune's id-1 stat rerun")
        members.append({"name": r["product"][:-4], "set": "new", "product": r["product"], "stat_reference": ref["name"],
                        "code_reference": ref["reference_tape"]["member"]})
    set_counts = route_members(members, raw["member_sets"])
    release_classes(members, raw["release"], raw["ens_capture"])
    fix = fix_files(repo, producer)
    fix_bytes = (json.dumps(fix, indent=1, sort_keys=True) + "\n").encode()
    checks["fix_files_at_producer"] = all(code.get(f"nd-unfolding/{n}") == h for n, h in fix["files"].items())
    names = [x["name"] for x in members]
    checks["unique_names"] = len(names) == len(set(names))
    checks["safe_names"] = all(re.fullmatch(r"[A-Za-z0-9_.+-]+", n) for n in names)
    bad = [k for k, v in checks.items() if not v]
    if bad:
        raise Refused("checks failed: " + ", ".join(bad))
    manifest_text = "".join(l + "\n" for l in manifest)
    table = {
        "schema": "ensemble-ll5d-launch/1",
        "commit": commit,
        "producer_commit": producer,
        "sources": {k: {"path": SRC[k], "sha256": digest[k]} for k in sorted(SRC)},
        "staging_root": STAGE,
        "fence": {"path": SRC["fence"], "sha256": digest["fence"]},
        "pins_pair": {"old": pins_old, "new": digest["pins_new"]},
        "manifest_new_sha256": digest["manifest_new"],
        "world": {
            "files": {flag: f"{STAGE}/{rel}" for flag, rel in WORLD_FILES.items()},
            "bank": f"{STAGE}/bank", "detector_dir": f"{STAGE}/bank_detector", "prep": f"{STAGE}/{PREP}",
            "pins": SRC["pins_new"], "manifest": SRC["manifest_new"],
            "expect_flux_table_sha256": world_reads[f"{STAGE}/{WORLD_FILES['--flux-table']}"]["sha256"],
            "threads": 32,
        },
        "reads_receipted": dict(sorted(world_reads.items())),
        "cv": {"path": cv_path, "sha256": cv["sha256"], "size": cv["size"], "mtime_ns": cv["mtime_ns"]},
        "clip_prep": clip,
        "producer_code_sha256": code,
        "f1_prep_sums": {"path": F1_SUMS, "sha256": f1},
        "ref_dir": REF_DIR,
        "rerun_manifest": f"{HERE}/tables/rerun-manifest.tsv",
        "rerun_manifest_sha256": hashlib.sha256(manifest_text.encode()).hexdigest(),   # the driver checks the file
        "counts": {"rerun_rows": len(reruns), "new_rows": len(news), **set_counts},
        "fix_files": {"path": f"{HERE}/tables/fix-files.json", "sha256": sha(fix_bytes), **fix},
        "checks": sorted(checks),
        "members": members,
    }
    cap, ec = capture_modules(repo, commit)
    inputs_raw = new_inputs(rec, table["world"], {"pins": raw["pins_new"], "manifest": raw["manifest_new"]}, ec)
    roster_raw, klass = new_roster(table, members, cap, ec)
    n_inputs = len(json.loads(inputs_raw)["inputs"])
    if n_inputs != EXPECT["new_inputs"]:
        raise Refused(f"set new's input manifest has {n_inputs} entries, not {EXPECT['new_inputs']}")
    table["new_set"] = {"inputs": {"path": NEW_INPUTS, "sha256": sha(inputs_raw), "n": n_inputs},
                        "roster": {"path": NEW_ROSTER, "sha256": sha(roster_raw), "class": klass},
                        "validation_product": NEW_VALIDATION}
    return table, manifest_text, fix_bytes, {"new-inputs.json": inputs_raw, "new-roster.tsv": roster_raw}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--commit", required=True, help="a full sha, pasted from git rev-parse")
    ap.add_argument("--producer", required=True, help="the class's deploy commit, a full sha")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if not HEX40.fullmatch(a.commit):
            raise Refused("--commit must be 40 hex")
        table, manifest, fix_bytes, new_files = build(a.repo, a.commit, a.producer)
        targets = [a.out / "ll5d-launch.json", a.out / "rerun-manifest.tsv", a.out / "fix-files.json",
                   *(a.out / n for n in sorted(new_files))]
        for t in targets:
            if t.exists():
                raise Refused(f"refusing to overwrite {t}")
        a.out.mkdir(parents=True, exist_ok=True)
        targets[0].write_text(json.dumps(table, indent=1, sort_keys=True) + "\n")
        targets[1].write_text(manifest)
        targets[2].write_bytes(fix_bytes)
        for n, b in new_files.items():
            (a.out / n).write_bytes(b)
    except Refused as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"tables": "PASS", "members": len(table["members"]), **table["counts"],
                      "pins_old": table["pins_pair"]["old"], "pins_new": table["pins_pair"]["new"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
