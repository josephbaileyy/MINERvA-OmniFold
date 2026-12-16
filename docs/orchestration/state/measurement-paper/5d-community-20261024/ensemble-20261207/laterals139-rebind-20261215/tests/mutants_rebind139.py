#!/usr/bin/env python3
"""Mutants of laterals139 stage 1 (laterals139-rebind-20261215), run on a COPY, never the live tree.

    python3 -B tests/mutants_rebind139.py [--rev REV] [--baseline-only | NAME ...]

The copy is `git archive REV` of the package and what its tests read, unpacked into a fresh temporary directory in the
repository's layout: make_pilot_tables (the table generator imports it), arrays-a's connect and login (the diff and
the SB line), verify-arrays' login_verify.sh (the verbatim ranges), binding-u1's top-level files (the rebind tool and
the U1 pins), the fence, and fleet-power (fill_rebind_pins imports render_power). The Table tests read committed
history, so they get REBIND139_HISTORY_REPO=<this checkout>. REV defaults to HEAD, and uncommitted edits are NOT in
the copy.

BASELINE: each test selection runs once, with -v, on the unmutated copy. It must print no FAIL/ERROR line, reach
"Ran N tests" and "OK", and skip nothing (each skip is counted by reason in both of unittest's quotings and checked
against the summary's skipped=N). Otherwise the gate is BAD and no mutant runs (exit 3). Each mutant is an exact
one-occurrence substitution in one file, scored on the selection that drives that file only (a changed pinned script
fails Pins for no behavioural reason). It is KILLED only if the selection prints a FAIL/ERROR line or does not reach
"OK"; each kill prints its kind, and a kill by ERROR lines only is counted on the RESULT line and read (read 1: it
may be a harness error). A pattern that does not occur exactly once is INVALID, never scored killed. Exit 0 only if every mutant is
KILLED.
"""
from __future__ import annotations

import argparse
import io
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ENS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
PKG = f"{ENS}/laterals139-rebind-20261215"
U1 = "docs/orchestration/state/v2-20261130/eavail139/binding-u1"
COPY_PATHS = [
    PKG,
    f"{ENS}/pilot-20261208/make_pilot_tables.py",
    f"{ENS}/arrays-a-20261210/connect_arrays_a.sh",
    f"{ENS}/arrays-a-20261210/login_arrays_a.sh",
    f"{ENS}/verify-arrays-20261211/login_verify.sh",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126/production-config.ready.json",
    "docs/orchestration/fleet-power",
    "docs/orchestration/fleet-hosts.txt",
]                                                   # plus every top-level blob of binding-u1 (u1_blobs)
T = "test_rebind139"
SEL = {"Driver": [f"{T}.Driver"], "Table": [f"{T}.Table", f"{T}.Periods"], "Scripts": [f"{T}.Scripts"],
       "Pins": [f"{T}.Pins", f"{T}.U1Untouched"]}
RB, MT, SB, LG, FT = "rebind_139.py", "make_rebind_table.py", "sbatch_rebind.sh", "login_rebind.sh", "fetch_rebind.sh"
DRIVES = {RB: "Driver", MT: "Table", SB: "Scripts", LG: "Scripts", FT: "Scripts"}

MUTANTS = {
    # --- option A (2026-12-16): the three run periods
    "RB-P-endpoints": ("ENDPOINTS = LATERALS + PERIODS\n\n\ndef patched_name", "ENDPOINTS = LATERALS\n\n\ndef patched_name", RB),
    "RB-P-name": ('return f"b5_{E}_v2.npz" if E in PERIODS else f"lat_{E}_v2.npz"', 'return f"lat_{E}_v2.npz"', RB),
    "RB-P-suffix": ('v["path"].endswith(f"/{patched_name(E)}")', 'v["path"].endswith(".npz")', RB),
    "MT-P-endpoints": ("ENDPOINTS = LATERALS + PERIODS\nUB_FETCH", "ENDPOINTS = LATERALS\nUB_FETCH", MT),
    "MT-P-loop": ("    for P in PERIODS:\n        row = period_row", "    for P in ():\n        row = period_row", MT),
    "MT-P-steps-sha": ("if sha(raw) != UB_STEPS0_SHA:", "if False:", MT),
    "MT-P-steps-dup": ('if len({s["step"] for s in rows}) != len(rows):', "if False:", MT),
    "MT-P-verify-count": ('    if len(v) != 1 or not is_hex64(v[0].get("sha256"))', '    if not is_hex64(v[0].get("sha256"))', MT),
    "MT-P-verify-expect": (' or v[0].get("sha256") != v[0].get("expect"):', ":", MT),
    "MT-P-check-rc": ('or not rc_zero(chk[0].get("rc")) ', "", MT),
    "MT-P-check-argv": ("if {k: a.get(k) for k in want} != want or ", "if ", MT),
    "MT-P-ct-period": ('if ct.get("period") != P or not isinstance(files, dict)', "if not isinstance(files, dict)", MT),
    "MT-P-ct-npz": ('or files.get("lat_npz") != [src_path, src] or ', "or ", MT),
    "MT-P-ct-bkg": (' or files.get("lat_bkg") != [bkg_path, bkg]:', ":", MT),
    "MT-P-ub-call": ("    ub_fetch_pass(repo, commit)\n", "    pass\n", MT),
    "MT-P-ub-rc": ('f"{UB_FETCH}/rc.txt") != "0\\n":', 'f"{UB_FETCH}/rc.txt") and False:', MT),
    "MT-P-ub-onerow": ('ubjob = acct[0].split("|") if len(acct) == 1 else []', 'ubjob = acct[0].split("|") if acct else []', MT),
    "MT-P-ub-job": ('if ubjob[:4] != [UB_JOB, "eav139_u1b", "COMPLETED", "0:0"]:', "if False:", MT),
    "MT-P-ub-stop": ('f"{UB_FETCH}/STOP-LINES.txt") != "":', 'f"{UB_FETCH}/STOP-LINES.txt") and False:', MT),
    "MT-P-ub-evidence": ('f"{UB_FETCH}/evidence-lane0.txt") != "EVIDENCE OK\\n":', 'f"{UB_FETCH}/evidence-lane0.txt") and False:', MT),
    "MT-P-ub-sums": ('if mpt.show(repo, commit, f"{UB_FETCH}/sums-check-lane0.txt") != f"SUMS OK',
                     'if False and mpt.show(repo, commit, f"{UB_FETCH}/sums-check-lane0.txt") != f"SUMS OK', MT),
    "MT-P-fence": ("            if mpt.fenced(q, roots):", "            if False:", MT),
    # --- read 2 (d64169ba): the whole check_v2 chain, P rev 3's patch receipt, strict shapes, the driver's period rows
    "RB-P-rows": ("if E in PERIODS and r != PERIOD_ROWS[E]:", "if False:", RB),
    "MT-P2-hex": ("return isinstance(x, str) and HEX64.fullmatch(x) is not None", "return HEX64.fullmatch(str(x)) is not None", MT),
    "MT-P2-rc-type": ("return type(x) is int and x == 0", "return x == 0", MT),
    "MT-P2-sums-n": ('!= f"SUMS OK ({UB_SUMS_N} verified)\\n":',
                     'not in (f"SUMS OK ({UB_SUMS_N} verified)\\n", "SUMS OK (0 verified)\\n"):', MT),
    "MT-P2-pairs-odd": (" or len(argv) % 2", "", MT),
    "MT-P2-pairs-dash": ('if not f.startswith("--") or ', "if ", MT),
    "MT-P2-pairs-eq": (' or "=" in f', "", MT),
    "MT-P2-pairs-val": (' or v.startswith("--")', "", MT),
    "MT-P2-pairs-dup": (" or f in out:", ":", MT),
    "MT-P2-json-obj": ('    if not isinstance(d, dict):\n        raise Refused(f"{label} is not a JSON object")',
                       '    if False:\n        raise Refused(f"{label} is not a JSON object")', MT),
    "MT-P2-cfg-sha": ("if sha(raw) != UB_CONFIG0_SHA:", "if False:", MT),
    "MT-P2-cfg-tool": ('st[0].get("tool") != UB_CHECK_TOOL or ', "", MT),
    "MT-P2-cfg-kind": (' or st[0].get("kind") != "rerun":', ":", MT),
    "MT-P2-cfg-period": ('want = {"--period": P, ', "want = {", MT),
    "MT-P2-cfg-out": (' "--out": out_json,', "", MT),
    "MT-P2-cfg-source": (' "--source": src_path,', "", MT),
    "MT-P2-cfg-latbkg": (' "--lat-bkg": bkg_path,', "", MT),
    "MT-P2-cfg-receipt": (', "--patch-receipt-sha256": prc}', "}", MT),
    "MT-P2-cfg-shaflags": (' or sf.get("--patch-receipt-sha256") != prc_path', "", MT),
    "MT-P2-cfg-inputs": (" or prc_path not in inf:", ":", MT),
    "MT-P2-prc-sha": ("if sha(pr) != prc or ", "if ", MT),
    "MT-P2-prc-out": ('rec.get("out"),', "v2_path,", MT),
    "MT-P2-prc-outsha": ('rec.get("out_sha256"),', "v2,", MT),
    "MT-P2-prc-src": ('rec.get("source"),', "src_path,", MT),
    "MT-P2-prc-srcsha": ('rec.get("source_sha256"))', "src)", MT),
    "MT-P2-prc-empty": (" or not att \\\n", " \\\n", MT),
    "MT-P2-prc-cnull": ('            or not all(isinstance(a, dict) and a.get("c_null") == "pass" for a in att):', "            or False:", MT),
    "MT-P2-chk-kind": ('chk[0].get("kind") != "rerun" or ', "", MT),
    "MT-P2-chk-logged": (" or not is_hex64(outs.get(out_json)):", ":", MT),
    "MT-P2-out-sha": ("if sha(cj) != outs[out_json] or ", "if ", MT),
    "MT-P2-out-period": ('res.get("period") != P or ', "", MT),
    "MT-P2-out-receipt": ('ev.get("patch_receipt"), ', "[prc_path, prc], ", MT),
    "MT-P2-out-source": ('ev.get("source"))', "[src_path, src])", MT),
    "MT-P2-out-empty": ("or not att or not all(isinstance(x", "or not all(isinstance(x", MT),
    "MT-P2-out-cnull": ('all(isinstance(x, dict) and x.get("c_null") == "pass" for x in att)', "True", MT),
    "MT-P2-out-npz": ('ufiles.get("lat_npz") != [v2_path, v2] or ', "", MT),
    "MT-P2-out-bkg": (' or ufiles.get("lat_bkg") != [bkg_path, bkg]:', ":", MT),
    # --- the driver
    "RB-table-sha": ("if hashlib.sha256(raw).hexdigest() != want:", "if False:", RB),
    "RB-table-order": ("for r in rows] != list(ENDPOINTS):", "for r in rows] != list(ENDPOINTS) and False:", RB),
    "RB-row-prefix": ('b["path"].startswith(PS) and b["path"].endswith', 'b["path"].endswith', RB),
    "RB-row-out": ('and r.get("out") == f"{E}/lat_{E}_bkg.npz")', ")", RB),
    "RB-tool-blob": ("if sha_file(tool) != TOOL_SHA:", "if False:", RB),
    "RB-fence": ("            if fenced(p, roots):", "            if False:", RB),
    "RB-root-exists": ("if os.path.lexists(a.root):", "if False:", RB),
    "RB-symlink-dir": ("        if i < len(parts) - 1:\n            if not stat.S_ISDIR(st.st_mode):", "        if i < len(parts) - 1:\n            if False:", RB),
    "RB-nlink": ("elif not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:", "elif not stat.S_ISREG(st.st_mode):", RB),
    "RB-rc": ("    if rc != 0:\n", "    if False:\n", RB),
    "RB-record-extra": ('if got != want or set(body) != set(want) | {"out_sha256"}:', "if got != want:", RB),
    "RB-record-fields": ('if got != want or set(body)', 'if set(body)', RB),
    "RB-meta-npz": ('meta != dict(meta0, npz_sha256=r["patched"]["sha256"],', 'meta != dict(meta0, npz_sha256=meta.get("npz_sha256"),', RB),
    "RB-meta-from": ("eavail139_rebound_from=r[\"bkg\"][\"sha256\"],\n", "eavail139_rebound_from=meta.get(\"eavail139_rebound_from\"),\n", RB),
    "RB-meta-exact": ('if not isinstance(meta0, dict) or meta != dict(', 'if not isinstance(meta0, dict) or {k: meta.get(k) for k in meta0} != dict(', RB),
    "RB-array-compare": ("x.tobytes() != y.tobytes():", "False:", RB),
    "RB-array-dtype": ("if x.dtype != y.dtype or ", "if ", RB),
    "RB-out-one-read": ('data = read_pinned(str(out), str(body.get("out_sha256")))', 'data = out.read_bytes()', RB),
    "RB-compute-plain": ('        plain_path(r["patched"]["path"])                         # read 1', '        pass  # read 1', RB),
    "RB-compute-bkg": ('bkg_bytes = read_pinned(r["bkg"]["path"], r["bkg"]["sha256"])', 'bkg_bytes = Path(r["bkg"]["path"]).read_bytes()', RB),
    "RB-runjson-partial-left": ("    os.unlink(part)\n    return result", "    return result", RB),
    "RB-table-fence": ('if t.get("fence") != {"path": FENCE, "sha256": FENCE_SHA}:', "if False:", RB),
    "RB-table-commit": ('if not (isinstance(t.get("commit"), str) and re.fullmatch(r"[0-9a-f]{40}", t["commit"])):', "if False:", RB),
    "RB-table-row-fields": ('if set(r) != {"endpoint", "receipt", "steps_sha256", "source_sha256", "bkg", "patched", "out"}:', "if False:", RB),
    "RB-table-json": ("        t = json.loads(raw)\n    except ValueError:", "        t = json.loads(raw)\n    except KeyError:", RB),
    "RB-root-not-exclusive": ("a.root.mkdir(mode=0o700)", "a.root.mkdir(mode=0o700, exist_ok=True)", RB),
    "RB-sums-first-only": ("for x in done))", "for x in done[:1]))", RB),
    # --- the table generator
    "MT-steps-pin": ("if sha(raw) != STEPS_SHA[E]:", "if False:", MT),
    "MT-readback": ('and s.get("readback_sha256") == s.get("sha256")', "", MT),
    "MT-source-path": ('s.get("source") == src', "True", MT),
    "MT-cnull-expect": ('cn.get("sha256") == cn.get("expect") == src', 'cn.get("sha256") == src', MT),
    "MT-latunf": ("if src != expect[E]:", "if False:", MT),
    "MT-patch-rc": ('st[f"patch-{E}"].get("rc") == 0', "True", MT),
    "MT-ledger-state": ('if state is None or state[0] != "RELEASED":', "if state is None:", MT),
    "MT-minos-differ": ('ce.get("rc") == 3', "True", MT),
    "MT-pins-path": ("if pins != {v2_path: state[1]}:", "if set(pins.values()) != {state[1]}:", MT),
    "MT-pins-digest": ("if pins != {v2_path: state[1]}:", "if set(pins) != {v2_path}:", MT),
    "MT-cexact-rc": ('st[k].get("rc") == 0)', "True)", MT),
    "MT-result-ok": ('or not res[0].startswith(f"RESULT ok verify-{E} "):', ":", MT),
    "MT-result-one": ("if len(res) != 1 or not", "if len(res) < 1 or not", MT),
    "MT-eq-spelling": ('if any(x.startswith("--expect-npz-sha256=") for x in toks):', "if False:", MT),
    "MT-pilot2": ('job[1:4] != ["eav139_b2pil", "COMPLETED", "0:0"]:', 'False:', MT),
    "MT-pilot2-one-row": ('job = rows[0].split("|") if len(rows) == 1 else []', 'job = rows[0].split("|") if rows else []', MT),
    "MT-sums": ('if (s.get(f"lat_{E}.npz"), s.get(f"lat_{E}_bkg.npz")) != (src, bkg):', "if False:", MT),
    "MT-tool": ("    if sha(raw) != TOOL_SHA:", "    if False:", MT),
    "MT-ub-config": ("code.get(UB_DEPLOY_TOOL) != TOOL_SHA", "False", MT),
    "MT-fence": ("            if mpt.fenced(p, roots):", "            if False:", MT),
    "MT-exists": ("    if target.exists():", "    if False:", MT),
    # --- the job script
    "SB-qos-regular": ('[ "$F" = debug ] || [ "$F" = gpu_debug ] ||', '[ "$F" = debug ] || [ "$F" = gpu_debug ] || [ "$F" = regular ] ||', SB),
    "SB-qos-prefix": ('field QOS; [ "$F" = debug ] ||', 'field QOS; [[ $F == debug* ]] ||', SB),
    "SB-qos-gpu-prefix": ('|| [ "$F" = gpu_debug ] ||', '|| [[ $F == gpu_* ]] ||', SB),
    "SB-jobid": ('field JobId; [ "$F" = "$SLURM_JOB_ID" ] ||', 'field JobId; true ||', SB),
    "SB-account": ('field Account; [ "$F" = m3246_g ] ||', 'field Account; true ||', SB),
    "SB-nodes": ('field NumNodes; [ "$F" = 1 ] || [ "$F" = 1-1 ] ||', 'field NumNodes; true ||', SB),
    "SB-tres-per-node": ('field TresPerNode; [ "$F" = gres/gpu:4 ] ||', 'field TresPerNode; true ||', SB),
    "SB-alloc-any": ('[ "$g" = gres/gpu=4 ] ||', '[ -n "$g" ] ||', SB),
    "SB-alloc-off": ('[ "$g" = gres/gpu=4 ] ||', 'true ||', SB),
    "SB-field-once": ('[ "$(grep -c . <<< "$m")" = 1 ] ||', '[ -n "$m" ] ||', SB),
    "SB-one-record": ("[ \"$(grep -c '^ *JobId=' <<< \"$js\")\" = 1 ] ||", "true ||", SB),
    "SB-pw-name": ("^$P/ensemble-rebind139-[0-9]{8}", "^$P/ensemble-[a-z0-9-]+-[0-9]{8}", SB),
    # --- the login
    "LG-tspec-zero": ("[ \"${TSPEC##*:}\" != \"$(printf '0%.0s' {1..64})\" ]", "true", LG),
    "LG-queued": ('[ "$nq" = 0 ] ||', "true ||", LG),
    "LG-cov2d": ('[ -z "$cv" ] || { echo "STOP a cov2d', 'true || { echo "STOP a cov2d', LG),
    "LG-qos-regular": ('"${SB[@]}" -q debug -t', '"${SB[@]}" -q regular -t', LG),
    "LG-jobcheck-regular": ('jobcheck "$vj" debug "$TL"', 'jobcheck "$vj" regular "$TL"', LG),
    "LG-usage": ('{ [ "$MODE" = run ] && [ "$#" -eq 2 ]; }', '{ [ "$#" -ge 0 ]; }', LG),
    "LG-recheck": ('[ -z "$others" ] || stop "another $J job', 'true || stop "another $J job', LG),
    "LG-squeue-all": ("sq=$(squeue --me -a -h -o", "sq=$(squeue --me -h -o", LG),
    "LG-cluster-cancel": ('timeout 20 scancel -M "$cl" "$cid"; crc=$?', 'crc=0', LG),
    # --- the fetch
    "FT-deploy": ("find . -path ./deploy -prune -o ! -type d", "find . ! -type d", FT),
    "FT-npz-content": ('"$PW"/out/*/rebind.err; do', '"$PW"/out/*/rebind.err "$PW"/out/*/*.npz; do', FT),
    "FT-name": ("^ensemble-rebind139-[0-9]{8}T", "^ensemble-[a-z0-9-]+-[0-9]{8}T", FT),
}

FAILLINE = re.compile(r"^(FAIL|ERROR): ", re.M)
SKIP_V = re.compile(r"\.\.\. skipped (?:'([^']*)'|\"([^\"]*)\")$", re.M)


def git(repo, *a, binary=False):
    p = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, check=True)
    return p.stdout if binary else p.stdout.decode()


def u1_blobs(repo, rev):
    out = []
    for line in git(repo, "ls-tree", rev, U1 + "/").splitlines():
        meta, path = line.split("\t", 1)
        if meta.split()[1] == "blob":
            out.append(path)
    return out


def make_copy(repo, rev, dest: Path):
    paths = COPY_PATHS + u1_blobs(repo, rev)
    raw = git(repo, "archive", "--format=tar", rev, "--", *paths, binary=True)
    with tarfile.open(fileobj=io.BytesIO(raw)) as tf:
        tf.extractall(dest, filter="data")
    for p in paths:
        if not (dest / p).exists():
            raise SystemExit(f"COPY-MISSING {p}")


def run_sel(copy: Path, repo: Path, sel: str):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("HOME", "/tmp"),
           "TMPDIR": os.environ.get("TMPDIR", "/tmp"), "REBIND139_HISTORY_REPO": str(repo),
           "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
    p = subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", *SEL[sel]], cwd=copy / PKG / "tests",
                       capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, timeout=900)
    return p.returncode, p.stdout + p.stderr


def census(out: str):
    """(ran, skipped by reason, summary skipped=N or 0, ok)"""
    m = re.search(r"^Ran (\d+) tests? in ", out, re.M)
    reasons = {}
    for a, b in SKIP_V.findall(out):
        reasons[a or b] = reasons.get(a or b, 0) + 1
    s = re.search(r"skipped=(\d+)", out)
    ok = re.search(r"^OK(?: \(skipped=\d+\))?$", out, re.M) is not None
    return (int(m.group(1)) if m else None), reasons, (int(s.group(1)) if s else 0), ok


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", default="HEAD")
    ap.add_argument("--baseline-only", action="store_true")
    ap.add_argument("names", nargs="*")
    a = ap.parse_args(argv)
    repo = Path(git(Path(__file__).resolve().parent, "rev-parse", "--show-toplevel").strip())
    rev = git(repo, "rev-parse", "--verify", a.rev + "^{commit}").strip()
    unknown = [n for n in a.names if n not in MUTANTS]
    if unknown:
        raise SystemExit(f"unknown mutants {unknown}")
    with tempfile.TemporaryDirectory(prefix="rb139m-") as d:
        copy = Path(d)
        make_copy(repo, rev, copy)
        print(f"copy of {rev} in {copy}", flush=True)
        bad = False
        for sel in SEL:
            rc, out = run_sel(copy, repo, sel)
            ran, reasons, sk, ok = census(out)
            fails = FAILLINE.findall(out)
            print(f"BASELINE {sel}: rc={rc} ran={ran} ok={ok} fail_lines={len(fails)} skipped={sum(reasons.values())} "
                  f"summary_skipped={sk} reasons={reasons}", flush=True)
            if rc != 0 or not ok or fails or ran is None or ran == 0 or reasons or sk:
                bad = True
                print(out[-3000:])
        if bad:
            print("GATE BAD: no mutant runs")
            return 3
        print("GATE OK")
        if a.baseline_only:
            return 0
        names = a.names or list(MUTANTS)
        tally = {"KILLED": 0, "SURVIVED": 0, "INVALID": 0}
        for n in names:
            old, new, f = MUTANTS[n]
            path = copy / PKG / f
            text = path.read_text()
            if text.count(old) != 1:
                tally["INVALID"] += 1
                print(f"INVALID {n}: pattern occurs {text.count(old)} times in {f}", flush=True)
                continue
            path.write_text(text.replace(old, new))
            try:
                rc, out = run_sel(copy, repo, DRIVES[f])
            finally:
                path.write_text(text)
            ran, _, _, ok = census(out)
            kinds = sorted(set(FAILLINE.findall(out)))
            killed = bool(kinds) or not ok or ran is None
            v = "KILLED" if killed else "SURVIVED"
            if killed and kinds == ["ERROR"]:
                tally["ERROR-only"] = tally.get("ERROR-only", 0) + 1
            tally[v] += 1
            first = (FAILLINE.search(out) and out[FAILLINE.search(out).start():].splitlines()[0]) or f"rc={rc} ok={ok}"
            print(f"{v} {n} ({f}, {DRIVES[f]}) [{'+'.join(kinds) or '-'}]: {first}", flush=True)
        print(f"RESULT {tally['KILLED']}/{len(names)} killed ({tally.get('ERROR-only', 0)} by ERROR lines only, each "
              f"listed above to be read); survived={tally['SURVIVED']} invalid={tally['INVALID']} "
              f"rev={rev}")
        return 0 if tally["KILLED"] == len(names) else 1


if __name__ == "__main__":
    sys.exit(main())
