"""Mutants of the LL5D data-central M' check, on a COPY: one shared clone (``git clone --shared``) at a committed head,
never the live tree (the pilot part's runner, mutants_pilot_part.py, with two target files).

    python3 -I -B mutants_dc.py --clone DIR --head SHA [--only ID,...]

Each mutant edits ens_data_delta.py or make_dc.py in the clone, regenerates the package there (``make_dc.py --write``,
so a changed entrypoint's sha256 reaches the tables and the scripts, and only behaviour can kill it) and runs
test_dc.py. The baseline (no mutant) must pass first. A mutant is KILLED when the tests fail, INVALID when its text
does not occur exactly once or the generator refuses, and SURVIVED when the tests pass. Exit 0 only if every mutant is
killed.
"""
import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO).as_posix()
E, G = "ens_data_delta.py", "make_dc.py"

#: (id, file, what it breaks, old, new): each old occurs exactly once in its file
MUTANTS = [
    # the code pins (ensemble_data.code_pins wrapped; verify_pins is the real one)
    ("keyset", E, "a sixth code key in the reference accepted", "        if py_keys(code) != want:\n",
     "        if False:\n"),
    ("oldsha", E, "a reference off the delta's old sha accepted", '            if pins[path] != r["old_sha256"]:\n',
     "            if False:\n"),
    ("symlink", E, "a symlinked delta file accepted", "            if path.is_symlink() or not path.is_file():\n",
     "            if not path.exists():\n"),
    ("repin", E, "the delta files left at their old pins", '            pins[path] = r["new_sha256"]\n',
     "            pins[path] = pins[path]\n"),
    ("unchanged", E, "an unchanged file off the table accepted",
     '            if pins.get(path) != r["old_sha256"]:\n                raise ed.Stop(f"C-DELTA: the reference records',
     '            if False:\n                raise ed.Stop(f"C-DELTA: the reference records'),
    ("tablesha", E, "a code-delta table of other bytes accepted",
     "    if hashlib.sha256(raw).hexdigest() != expect_sha256:\n", "    if False:\n"),
    ("equalrow", E, "a delta row with equal shas accepted", '                or r["old_sha256"] == r["new_sha256"]:\n',
     "                or False:\n"),
    # the normalization (fixval_core._meta_code_normalized wrapped; ensemble_data.check_binding is the real one)
    ("nkeys", E, "the key sets not compared",
     "    same_keys = isinstance(rc, dict) and isinstance(sc, dict) and set(rc) == set(sc)\n",
     "    same_keys = True\n"),
    ("nold", E, "a reference not at the old shas accepted",
     '    old_ok = isinstance(sc, dict) and all(sc.get(Path(r["path"]).name) == r["old_sha256"] for r in delta["files"])\n',
     "    old_ok = True\n"),
    ("nignored", E, "a failed normalization ignored by C-BIND",
     '        result["pass"] = bool(result["pass"] and norm["pass"])\n', '        result["pass"] = bool(result["pass"])\n'),
    ("nskip", E, "no normalization: the raw remade product to C-BIND",
     '        normalized = {**remade, "meta": ed.meta_array(rmeta)}\n', "        normalized = remade\n"),
    ("nwide", E, "the unchanged files normalized too",
     '        norm = fv._meta_code_normalized(rmeta, smeta, {"files": {Path(r["path"]).name: r["new_sha256"]\n'
     '                                                                 for r in delta["files"]}})\n',
     '        norm = fv._meta_code_normalized(rmeta, smeta, {"files": {Path(r["path"]).name: r["new_sha256"]\n'
     '                                                                 for r in [*delta["files"], *delta["unchanged"]]}})\n'),
    # the verdict
    ("iwithmeta", E, "line (i) computed with the meta",
     '    return ec.product_identity_sha256({k: v for k, v in arrays.items() if k != "meta"})\n',
     "    return ec.product_identity_sha256(arrays)\n"),
    ("iipass", E, "line (ii) always passes", '"pass": ii_have == expect_identity},', '"pass": True},'),
    ("ionly", E, "PASS on line (ii) alone",
     '    out["pass"] = bool(out["i_arrays_identity"]["pass"] and out["ii_normalized_identity"]["pass"])\n',
     '    out["pass"] = bool(out["ii_normalized_identity"]["pass"])\n'),
    ("keepverdict", E, "a failing C-DELTA-VERDICT left PASS", '        if not v["pass"]:\n            verdict = "FAIL"\n',
     '        if False:\n            verdict = "FAIL"\n'),
    ("rawcheck", E, "a raw identity other than the record's accepted",
     '        if v["pass"] and raw != record.get("product_identity_sha256"):\n', "        if False:\n"),
    # the entry
    ("refree", E, "reference-free mode accepted",
     '    if "--reference" not in rest or {"--reference-free", "--make-table"} & set(rest):\n',
     '    if "--reference" not in rest:\n'),
    ("head", E, "a producer not at M' accepted", '        if head != delta["new_commit"]:\n', "        if False:\n"),
    ("install", E, "check_binding not replaced", "    ed.check_binding = make_check_binding(delta, state, expect_identity)\n",
     "    pass\n"),
    # the generator: the row, the roots checker, the scripts
    ("argv", G, "the row's ensemble_data argv loses a token", '             "--", *row["cmd"][1:]],\n',
     '             "--", *row["cmd"][2:]],\n'),
    ("prodold", G, "the row stays at the old producer", '        producer_commit=delta["new_commit"],\n',
     '        producer_commit=delta["old_commit"],\n'),
    ("codeold", G, "the row's code_sha256 at the old producer",
     '        code_sha256={k: sha(git_show(delta["new_commit"], k)) for k in keys},\n',
     '        code_sha256={k: sha(git_show(delta["old_commit"], k)) for k in keys},\n'),
    ("inputs", G, "the entrypoint not bound in inputs_sha256",
     '        inputs_sha256={**row["inputs_sha256"], entry: sha((HERE / ENTRY).read_bytes()),\n',
     '        inputs_sha256={**row["inputs_sha256"],\n'),
    ("ident", G, "the expected identity is not RS4's",
     '"--expect-identity", delta["rs4"]["product_identity_sha256"],', '"--expect-identity", delta_sha,'),
    ("sep", G, "the roots checker accepts two separators", "'    if cmd.count(\"--\") != 1:\\n'",
     "'    if cmd.count(\"--\") < 1:\\n'"),
    ("sumsck", G, "login: the regenerated table not checked",
     "'(cd \"$PW/tables/dc\" && sha256sum -c \"$W/$HDC/tables/SHA256SUMS\")", "'(cd \"$PW/tables/dc\" && true \"$W/$HDC/tables/SHA256SUMS\")"),
    ("specck", G, "sbatch: the table specs not checked", "        ('for s in \"$CT\" \"$EP\" \"$@\"; do', 'for s in \"$@\"; do', 1),\n",
     "        ('for s in \"$CT\" \"$EP\" \"$@\"; do [[ $s == \"$PW\"/tables/* && ${s##*:} =~ ^[0-9a-f]{64}$ ]] || "
     "stop \"$s is not <PW>/tables/...:<sha256>\"; done', 'for s in \"$@\"; do true; done', 1),\n"),
    ("tl", G, "the job's TL moved", 'TL = "00:45:00"', 'TL = "01:45:00"'),
    ("fixval", G, "fixval/*.py not bound", '("nd-unfolding/ensemble", "nd-unfolding/ensemble/fixval")',
     '("nd-unfolding/ensemble",)'),
    ("queue", G, "the queue gate left on enspilot", "(\"awk -v j=enspilot 'index($2, j) == 1'\", f\"awk -v j={JOB} 'index($2, j) == 1'\", 1),",
     "(\"awk -v j=enspilot 'index($2, j) == 1'\", \"awk -v j=enspilot 'index($2, j) == 1'\", 1),"),
    ("preflight", G, "the preflight still run_pilot_part's",
     "         '(cd \"$PW\" && \"$PYL\" -I -B \"$W/$HC/run_pilot_c.py\" --pass preflight",
     "         '(cd \"$PW\" && \"$PYL\" -I -B \"$W/$HPP/run_pilot_part.py\" --pass preflight"),
    ("connectchk", G, "connect: the generator check is the pilot part's",
     "         '  gc=$(\"$PYC\" -I -B \"$HERE/make_dc.py\" --check 2>&1); rc=$?\\n', 1),",
     "         '  gc=$(\"$PYC\" -I -B \"$HERE/make_pilot_part.py\" --check 2>&1); rc=$?\\n', 1),"),
]


def sh(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, **kw)


def failed_tests(out):
    return sorted(set(re.findall(r"^(?:FAIL|ERROR): (test_\w+)", out, re.M)))


def run_tests(pkg, env):
    t = time.monotonic()
    r = sh(["nice", "-n", "19", sys.executable, "-B", "test_dc.py"], pkg, env=env)
    return r.returncode, failed_tests(r.stdout + r.stderr), round(time.monotonic() - t, 1)


def reset(clone, head):
    for cmd in (["git", "checkout", "-q", "-f", "--detach", head], ["git", "clean", "-q", "-fdx", "--", REL]):
        r = sh(cmd, clone)
        if r.returncode:
            raise SystemExit(f"REFUSED: {' '.join(cmd)}: {r.stderr.strip()}")


_ids = [m[0] for m in MUTANTS]
assert len(_ids) == len(set(_ids)), sorted({i for i in _ids if _ids.count(i) > 1})


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--clone", type=Path, required=True)
    ap.add_argument("--head", required=True)
    ap.add_argument("--only", default="")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", a.head):
        raise SystemExit("REFUSED: --head is not a 40-hex commit")
    clone = a.clone.resolve()
    if clone == REPO or REPO in clone.parents or clone in REPO.parents:
        raise SystemExit("REFUSED: the clone must be outside the live tree")
    if not clone.exists():
        r = sh(["git", "clone", "-q", "--shared", "--no-checkout", str(REPO), str(clone)], REPO.parent)
        if r.returncode:
            raise SystemExit(f"REFUSED: clone: {r.stderr.strip()}")
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "PYTHONDONTWRITEBYTECODE": "1"}
    pkg = clone / REL
    only = {x for x in a.only.split(",") if x}
    unknown = only - set(_ids)
    if unknown:
        raise SystemExit(f"REFUSED: unknown mutant ids {sorted(unknown)}")
    reset(clone, a.head)
    rc, failed, secs = run_tests(pkg, env)
    print(f"baseline head={a.head} rc={rc} failed={failed} seconds={secs}", flush=True)
    if rc != 0:
        print("BASELINE FAILED: no mutant is run")
        return 2
    killed = survived = invalid = 0
    for mid, target, what, old, new in MUTANTS:
        if only and mid not in only:
            continue
        reset(clone, a.head)
        f = pkg / target
        src = f.read_text()
        if src.count(old) != 1:
            print(f"{mid}\tINVALID\tits text occurs {src.count(old)} times in {target}\t{what}", flush=True)
            invalid += 1
            continue
        f.write_text(src.replace(old, new))
        w = sh([sys.executable, "-I", "-B", G, "--write"], pkg, env=env)
        if w.returncode:
            print(f"{mid}\tINVALID\tthe generator refused (rc {w.returncode}): {w.stderr.strip()[-200:]}\t{what}",
                  flush=True)
            invalid += 1
            continue
        rc, failed, secs = run_tests(pkg, env)
        verdict = "KILLED" if rc else "SURVIVED"
        killed += rc != 0
        survived += rc == 0
        print(f"{mid}\t{verdict}\trc={rc} by={','.join(failed) or '-'} seconds={secs}\t{target}: {what}", flush=True)
    reset(clone, a.head)
    print(f"mutants: {killed} killed, {survived} survived, {invalid} invalid, of {killed + survived + invalid}")
    return 0 if survived == 0 and invalid == 0 else 3


if __name__ == "__main__":
    sys.exit(main())
