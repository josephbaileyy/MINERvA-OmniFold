#!/usr/bin/env python3
"""E, the node-class witness (STEP4-T1-INTERFACE-SPEC-ERRATUM-3.md, "The node-class witness"): its pins.

    make_e_witness.py [--check]

Writes ``pins.json`` beside this file. ``--check`` rebuilds it in memory and exits 1 on any difference (0 if equal,
2 on a refusal). Every value comes from a git blob at a named commit, never from a typed digest:

* the two 62963719 references (the T0B0 C3 s800008 row and the T0B0 closure_nuwro row): their sha256 from that run's
  ``log-full/SHA256SUMS`` and their ``.end`` stamps, at RUN_COMMIT (the run branch; its receipts are not on main);
  their deploy pin from the job's own ``.out`` start line;
* their exact argv: ``fs4_t0_queue.py`` regenerated at that pin, from a ``git archive`` of the files it reads, at the
  generator's own ROOT, and refused unless every file equals the pin's committed ``fs4_t0_queue.sha256``;
* the E1 base (step (iii)'s rerun, job 62950872): its pin from ``logs/DONE``, its reference sha256 and the 13 edges
  files' sha256 from ``logs/SHA256SUMS`` (whose own sha256 must start with the spec's ``88e6c2bc``), and its argv from
  the rerun runner ``nd-unfolding/sbatch_pfb_s_rerun.sh`` (sha256 = the rerun plan's), whose COMMON block and task line
  must appear verbatim; the ratio path from the pin's ``estimator_stability_probe.py`` (AST, not an import). The
  witness reads the reference job's edges in place (``--edges <E1_ROOT>/edges``), checked file by file against these
  13 digests; it never runs the prep step (LR, 2026-12-15);
* the compare: ``fs4t1_manifest.py`` and ``fs4_manifest.py`` at COMPARE_COMMIT, by sha256.

MEASURES: nothing. CANNOT AUTHORIZE: a run (the compute-director GOs it; cov2d fences it).
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PINS = HERE / "pins.json"
SCHEMA = "e-witness-pins/1"
PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024"
FS = f"{PKG}/ensemble-20261207/fix-study-20261209"

# the commits (each verified against a record below; a commit no record names refuses)
PIN_T0 = "ce85acbeb54ba9b50c19e9befcc021a39101cbaf"      # 62963719's deploy (its .out start line)
PIN_E1 = "2741a8b0556c94ae7ce159655cc903d6acb58ae1"      # step (iii) rerun's deploy (its logs/DONE)
RUN_COMMIT = "f02b1d758b28a8a8443858f93e133bbd758346fc"                        # origin/run/fs4-t0-full-submit-20261210 (receipts)
COMPARE_COMMIT = "62bc0b306b8e3635f8b6d96738ae7cf0461606d2"                # a main commit carrying the bound compare

T0_RECEIPTS = f"{FS}/step4/t0-run/receipts/fetch-62963719/root"
T0_JOB = "62963719"
T0_ROOT = "/pscratch/sd/j/josephrb/fs4-20261210"         # fs4_t0_queue.ROOT at PIN_T0 (checked)
T0_ROWS = {  # task id -> (node dir of its .end, product path under T0_ROOT)
    "fs4_T0B0_C3_s800008": ("node-4", "runs/T0B0/c3/nominal_a0_s800008.npz"),
    "fs4_T0B0_B_closure_nuwro": ("node-6", "runs/T0B0/closure/closure_nuwro/fs4_T0B0_closure_nuwro_s991000.npz"),
}
E1_RECEIPTS = f"{FS}/step3/rerun/receipts/fetch-62950872/root"
E1_JOB = "62950872"
E1_SUMS_PREFIX = "88e6c2bc"                              # the spec's "SUMS 88e6c2bc…"
E1_PRODUCT = "runs/E1/pfb_E1_b-_j-.npz"
E1_ROOT = "/pscratch/sd/j/josephrb/pfbs-20261210"
E1_DEPLOY = "/pscratch/sd/j/josephrb/pfbs-20261209-deploy"
RUNNER = "nd-unfolding/sbatch_pfb_s_rerun.sh"
RUNNER_SHA256 = "8169301059ecfb81153645acf739ca57684fda0be107ea83429d790afa834961"  # RERUN-PLAN.txt's check
RERUN_PLAN = f"{FS}/step3/rerun/RERUN-PLAN.txt"
# the runner's lines that make the E1 task (sbatch_pfb_s_rerun.sh :202-207, :230-231), verbatim
RUNNER_LINES = (
    'NPZ=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz',
    'BKG=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/bkg_dump.npz',
    'COMMON=(--npz "$NPZ" --bkg "$BKG" --expect-npz-sha256 07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f',
    '        --expect-bkg-sha256 2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955 --config R --iters 5',
    '        --threads 32 --construction pseudo --truth eavail_shape --amplitude 1.0 --eavail-ratio "$RATIO" --pseudo-seed 990000)',
    '             printf \'%s\\n\' nd-unfolding/fb_pilot_s.py run --set "$s" --edges "$OUT/edges" --workdir "$SHM" -- "${COMMON[@]}" \\',
    '                 "--pairs=-:$j" --tag "pfb_$s" --out "$OUT/runs/$s" ;;',
)
NPZ = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz"
BKG = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/bkg_dump.npz"
NPZ_SHA = "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f"
BKG_SHA = "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955"
COMPARE_FILES = ("nd-unfolding/fs4t1_manifest.py", "nd-unfolding/fs4_manifest.py")
# what fs4_t0_queue.py reads at PIN_T0, besides nd-unfolding/*.py (found by running it on this set alone)
QUEUE_RECORDS = (
    f"{PKG}/ensemble-20261207/ll5d-package/newpins-20261208/relocation.json",
    f"{PKG}/fd/receipts-stab-a1r/connect/queue.tsv",
    f"{PKG}/fd/receipts-stab-a1r/full/SHA256SUMS",
    "docs/orchestration/state/s5e/cand-assess-tasks.tsv",
    "docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/INVENTORY.sha256",
)
T0_ENV = f"{T0_RECEIPTS}/log-full/env.log"                # names 62963719's deploy (its setup's path)
E1_REMOTE = f"{FS}/step3/rerun/receipts/fetch-62950872/r2-remote-sent.txt"  # names the rerun's D=
RELOCATION = f"{PKG}/ensemble-20261207/ll5d-package/newpins-20261208/relocation.json"  # fs4.code_sha256's key
CODE_DIRS = ("nd-unfolding", "2d-unfolding")
_HEX40 = re.compile(r"^[0-9a-f]{40}$")
_SUM = re.compile(r"^([0-9a-f]{64})  (\S.*)$")


class Refusal(Exception):
    pass


def git(repo: Path, *args: str, binary: bool = False):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=False)
    if r.returncode != 0:
        raise Refusal(f"git {' '.join(args)}: rc {r.returncode}: {r.stderr.decode(errors='replace').strip()}")
    return r.stdout if binary else r.stdout.decode()


def blob(repo: Path, commit: str, path: str) -> bytes:
    if not _HEX40.match(commit):
        raise Refusal(f"{commit!r} is not a 40-hex commit")
    return git(repo, "show", f"{commit}:{path}", binary=True)


def exists(repo: Path, commit: str, path: str) -> bool:
    return subprocess.run(["git", "-C", str(repo), "cat-file", "-e", f"{commit}:{path}"],
                          capture_output=True, check=False).returncode == 0


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sums(text: str, what: str) -> dict:
    out = {}
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        m = _SUM.match(line)
        if not m:
            raise Refusal(f"{what}:{i}: not a sha256sum line")
        if m.group(2) in out:
            raise Refusal(f"{what}:{i}: {m.group(2)} listed twice")
        out[m.group(2)] = m.group(1)
    return out


def t0_part(repo: Path) -> dict:
    out_line = blob(repo, RUN_COMMIT, f"{T0_RECEIPTS}/fs4_t0_full_{T0_JOB}.out").decode().splitlines()[0]
    m = re.search(r"\bjob=(\d+)\b.*\bpin=([0-9a-f]{40})\b", out_line)
    if not m or m.group(1) != T0_JOB or m.group(2) != PIN_T0:
        raise Refusal(f"{T0_JOB}'s .out start line does not name job {T0_JOB} at pin {PIN_T0}: {out_line!r}")
    run_sums = sums(blob(repo, RUN_COMMIT, f"{T0_RECEIPTS}/log-full/SHA256SUMS").decode(), "62963719 SHA256SUMS")
    queue_sums = blob(repo, PIN_T0, "nd-unfolding/fs4_t0_queue.sha256").decode()
    rows = regenerate_t0_queue(repo, queue_sums)
    refs = {}
    for tid, (node, rel) in T0_ROWS.items():
        if not exists(repo, RUN_COMMIT, f"{T0_RECEIPTS}/log-full/{node}/{tid}.end"):
            raise Refusal(f"{tid}: no .end stamp in {node} at {RUN_COMMIT}")
        if rel not in run_sums:
            raise Refusal(f"{tid}: {rel} has no line in 62963719's log-full/SHA256SUMS")
        argv = rows.get(tid)
        if argv is None:
            raise Refusal(f"{tid}: not a row of the regenerated queue")
        if argv[:1] != ["fs4_t0_entry.py"] or argv.count("--out") != 1:
            raise Refusal(f"{tid}: the queue row is not one fs4_t0_entry.py call with one --out")
        out_dir = argv[argv.index("--out") + 1]
        if not f"{T0_ROOT}/{rel}".startswith(out_dir + "/"):
            raise Refusal(f"{tid}: its product {rel} is not under its --out {out_dir}")
        refs[tid] = {"deploy_pin": PIN_T0, "reference": f"{T0_ROOT}/{rel}", "reference_sha256": run_sums[rel],
                     "argv": argv, "out_rel": rel, "out_dir_rel": out_dir[len(T0_ROOT):].lstrip("/")}
    env = blob(repo, RUN_COMMIT, T0_ENV).decode()
    deps = set(re.findall(r"(/pscratch/sd/j/josephrb/[A-Za-z0-9_.-]+-deploy)/setup_salloc_env\.sh", env))
    if len(deps) != 1:
        raise Refusal(f"62963719's env.log names {sorted(deps)} as its deploy, not exactly one")
    files = code_map(repo, PIN_T0, {"relocation.json": RELOCATION})
    for r in refs.values():
        r["code_files"] = files
    return {"job": T0_JOB, "pin": PIN_T0, "root": T0_ROOT, "deploy": deps.pop(),
            "queue_sha256": sums(queue_sums, "fs4_t0_queue.sha256"), "rows": refs}


def code_map(repo: Path, commit: str, extra: dict) -> dict:
    """{basename: repo path} for every top-level file of CODE_DIRS at ``commit`` whose basename is unique there, plus
    ``extra`` and the probe's own digest. A reference key missing from this map stops the job (fail closed)."""
    seen: dict = {}
    for d in CODE_DIRS:
        for name in git(repo, "ls-tree", "--name-only", f"{commit}:{d}").split():
            seen.setdefault(name, []).append(f"{d}/{name}")
    out = {k: v[0] for k, v in seen.items() if len(v) == 1}
    for k, v in extra.items():
        if not exists(repo, commit, v):
            raise Refusal(f"{v} does not exist at {commit}")
        out[k] = v
    out["stability_probe.code_sha256"] = "nd-unfolding/estimator_stability_probe.py"
    return dict(sorted(out.items()))


def regenerate_t0_queue(repo: Path, committed: str) -> dict:
    """{task id: argv after the script column} of fs4_t0_queue.py at PIN_T0, refused unless its sums equal ``committed``."""
    with tempfile.TemporaryDirectory(prefix="ew-") as td:
        tree, out = Path(td) / "t", Path(td) / "q"
        tree.mkdir()
        tar = git(repo, "archive", PIN_T0, "--", ":(glob)nd-unfolding/*.py", *QUEUE_RECORDS, binary=True)
        subprocess.run(["tar", "-x", "-C", str(tree)], input=tar, check=True)
        src = (tree / "nd-unfolding/fs4_t0_queue.py").read_text()
        if f'ROOT = "{T0_ROOT}"' not in src:
            raise Refusal(f"fs4_t0_queue.py at {PIN_T0} does not set ROOT = {T0_ROOT}")
        r = subprocess.run([sys.executable, "-I", "-B", str(tree / "nd-unfolding/fs4_t0_queue.py"), "--root", T0_ROOT,
                            "--out", str(out), "--sums", str(Path(td) / "q.sha256")],
                           capture_output=True, text=True, check=False, env={"PATH": "/usr/bin:/bin"})
        if r.returncode != 0:
            raise Refusal(f"fs4_t0_queue.py at {PIN_T0} exited {r.returncode}: {r.stderr.strip()[-400:]}")
        made = sums((Path(td) / "q.sha256").read_text(), "regenerated sums")
        want = {Path(k).name: v for k, v in sums(committed, "fs4_t0_queue.sha256").items()}
        if {Path(k).name: v for k, v in made.items()} != want:
            raise Refusal(f"the regenerated queue differs from {PIN_T0}'s committed fs4_t0_queue.sha256")
        rows = {}
        for line in (out / "queue.tsv").read_text().splitlines():
            cols = line.split("\t")
            if len(cols) >= 4:
                rows[cols[0]] = cols[2:]
        return rows


def e1_part(repo: Path, head: str) -> dict:
    done = json.loads(blob(repo, head, f"{E1_RECEIPTS}/logs/DONE"))
    if done.get("job") != E1_JOB or done.get("pin") != PIN_E1:
        raise Refusal(f"step (iii)'s logs/DONE does not name job {E1_JOB} at pin {PIN_E1}: {done}")
    raw = blob(repo, head, f"{E1_RECEIPTS}/logs/SHA256SUMS")
    if not sha(raw).startswith(E1_SUMS_PREFIX):
        raise Refusal(f"step (iii)'s logs/SHA256SUMS is {sha(raw)}, not the spec's {E1_SUMS_PREFIX}…")
    s = sums(raw.decode(), "step (iii) SHA256SUMS")
    edges = {k[len("edges/"):]: v for k, v in s.items() if k.startswith("edges/")}
    if E1_PRODUCT not in s or "INDEX.json" not in edges:
        raise Refusal("step (iii)'s SHA256SUMS lacks the E1 base product or edges/INDEX.json")
    for name, digest in edges.items():  # the committed copies are the fetched files themselves
        if sha(blob(repo, head, f"{E1_RECEIPTS}/edges/{name}")) != digest:
            raise Refusal(f"the committed edges/{name} differs from its SHA256SUMS line")
    runner = blob(repo, head, RUNNER)
    if sha(runner) != RUNNER_SHA256:
        raise Refusal(f"{RUNNER} is {sha(runner)}, not the rerun plan's {RUNNER_SHA256}")
    if RUNNER_SHA256 not in blob(repo, head, RERUN_PLAN).decode():
        raise Refusal(f"{RERUN_PLAN} does not name the runner sha256 {RUNNER_SHA256}")
    lines = runner.decode().splitlines()
    for want in RUNNER_LINES:
        if want not in lines:
            raise Refusal(f"{RUNNER} lacks the line {want!r}")
    remote = blob(repo, head, E1_REMOTE).decode()
    if f"D={E1_DEPLOY};" not in remote or f"M={PIN_E1};" not in remote:
        raise Refusal(f"{E1_REMOTE} does not name D={E1_DEPLOY} and M={PIN_E1}")
    ratio = stability_ratio(blob(repo, PIN_E1, "nd-unfolding/estimator_stability_probe.py").decode())
    common = ["--npz", NPZ, "--bkg", BKG, "--expect-npz-sha256", NPZ_SHA, "--expect-bkg-sha256", BKG_SHA,
              "--config", "R", "--iters", "5", "--threads", "32", "--construction", "pseudo", "--truth",
              "eavail_shape", "--amplitude", "1.0", "--eavail-ratio", f"{E1_DEPLOY}/{ratio}", "--pseudo-seed", "990000"]
    return {"job": E1_JOB, "pin": PIN_E1, "root": E1_ROOT, "deploy": E1_DEPLOY,
            "sums_sha256": sha(raw), "edges_sha256": dict(sorted(edges.items())),
            "reference": f"{E1_ROOT}/{E1_PRODUCT}", "reference_sha256": s[E1_PRODUCT],
            # LR's ruling (2026-12-15): the edges are read IN PLACE, read-only, at the reference job's root, never
            # rebuilt or copied; the bound compare has no path rule, and forcedbins_filename records this path.
            "edges_dir": f"{E1_ROOT}/edges",
            "argv": ["nd-unfolding/fb_pilot_s.py", "run", "--set", "E1", "--edges", f"{E1_ROOT}/edges", "--workdir", "{SHM}",
                     "--", *common, "--pairs=-:-", "--tag", "pfb_E1", "--out", "{W}/runs/E1"],
            "out_rel": E1_PRODUCT, "code_files": code_map(repo, PIN_E1, {})}


def stability_ratio(src: str) -> str:
    """STABILITY_TRUTH["ratio"] of estimator_stability_probe.py, from its AST (STATE is a module-level literal)."""
    consts, ratio = {}, None
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name == "STATE" and isinstance(node.value, ast.Constant):
                consts["STATE"] = node.value.value
            if name == "STABILITY_TRUTH" and isinstance(node.value, ast.Dict):
                for k, v in zip(node.value.keys, node.value.values):
                    if isinstance(k, ast.Constant) and k.value == "ratio":
                        ratio = v
    if ratio is None or "STATE" not in consts:
        raise Refusal("estimator_stability_probe.py has no literal STATE or STABILITY_TRUTH['ratio']")
    if isinstance(ratio, ast.Constant):
        return ratio.value
    if isinstance(ratio, ast.JoinedStr):
        parts = []
        for p in ratio.values:
            if isinstance(p, ast.Constant):
                parts.append(p.value)
            elif isinstance(p, ast.FormattedValue) and isinstance(p.value, ast.Name) and p.value.id in consts \
                    and p.conversion == -1 and p.format_spec is None:
                parts.append(consts[p.value.id])
            else:
                raise Refusal("STABILITY_TRUTH['ratio'] is an f-string with more than STATE in it")
        return "".join(parts)
    raise Refusal("STABILITY_TRUTH['ratio'] is neither a literal nor an f-string on STATE")


def compare_part(repo: Path) -> dict:
    return {"commit": COMPARE_COMMIT, "sha256": {f: sha(blob(repo, COMPARE_COMMIT, f)) for f in COMPARE_FILES}}


def build(repo: Path) -> dict:
    head = git(repo, "rev-parse", "HEAD").strip()
    for name, c in (("RUN_COMMIT", RUN_COMMIT), ("COMPARE_COMMIT", COMPARE_COMMIT)):
        if not _HEX40.match(c):
            raise Refusal(f"{name} is not set to a 40-hex commit")
    git(repo, "merge-base", "--is-ancestor", COMPARE_COMMIT, head)  # refuses (rc 1) unless COMPARE_COMMIT is in HEAD
    return {"schema": SCHEMA, "spec": f"{FS}/step4/STEP4-T1-INTERFACE-SPEC-ERRATUM-3.md",
            "run_commit": RUN_COMMIT, "t0": t0_part(repo), "e1": e1_part(repo, head), "compare": compare_part(repo)}


def render(d: dict) -> str:
    return json.dumps(d, indent=1, sort_keys=True) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    repo = Path(git(HERE, "rev-parse", "--show-toplevel").strip())
    try:
        text = render(build(repo))
    except Refusal as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2
    if a.check:
        if not PINS.is_file() or PINS.read_text() != text:
            print(f"DRIFT: {PINS.name} differs from what the records give", file=sys.stderr)
            return 1
        print(f"OK: {PINS.name}")
        return 0
    PINS.write_text(text)
    print(f"wrote {PINS.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
