#!/usr/bin/env python3
"""Mutants of eavail139_2b_gates.py, uc_readout.py and uc_receipt.py, each run against its tests in a temporary copy.

The copy holds both scripts, their tests, the 2a gate they import, the nd-unfolding modules and H2 definition, the
U-C schedule tool and every record they read, at their repository paths; the live tree is never edited. The
unmutated copy must pass first (the baseline). Each mutant is one anchored replacement in one file that must occur
exactly once. A kill is a named test failing; a loader error is BROKEN and counts against the run, as does an
anchor that is not unique. Left out as equivalent (read r1 and the 2a397b84 run): a fine-only C-ZERO-SEED
verdict (byte-equal float64 arrays project to equal cells); committed() returning the working copy instead of the
HEAD blob (it returns only after the two are byte-equal). Usage: mutants_2b_gates.py [NAME ...] (default all; an unknown name exits 2). Prints one
line per mutant and exits 1 if any survives or none ran.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
REL = HERE.relative_to(REPO)
GATE, READOUT, RECEIPT = "eavail139_2b_gates.py", "uc_readout.py", "uc_receipt.py"
TESTS = {GATE: "test_eavail139_2b_gates", READOUT: "test_eavail139_2b_gates", RECEIPT: "test_uc_receipt"}
A2 = "docs/orchestration/state/v2-20261130/eavail139/admission-2a/eavail139_2a_gates.py"
BU = "docs/orchestration/state/v2-20261130/eavail139/binding-u1"
COPY = ["nd-unfolding/s1_assemble.py", "nd-unfolding/s1_controls.py", "nd-unfolding/s5p_stage1_inspect.py",
        "nd-unfolding/pv-ladder/readouts/h2_definition.json", A2, f"{BU}/uc_schedule.py",
        *(f"{BU}/receipts/fetch-ua-20261206/out/lane{k}/out/steps.json" for k in range(8)),
        *(f"{BU}/config-ua-lane{k}.json" for k in (0, 1, 2, 3, 4, 6, 7)),   # the background-command records test
        *(f"{REL}/{f}" for f in (GATE, READOUT, RECEIPT)), *(f"{REL}/{t}.py" for t in sorted(set(TESTS.values())))]

G, R, U = GATE, READOUT, RECEIPT
MUTANTS = {
    # the committed-receipt rule
    "COMMITTED_NO_TRACK": (G, '                      capture_output=True).returncode:\n        raise Refused(f"{rel} is not tracked")',
                           '                      capture_output=True).returncode and False:\n        raise Refused(f"{rel} is not tracked")'),
    "COMMITTED_SYMLINK_OK": (G, "    if p.is_symlink() or not p.is_file():\n        raise Refused(f\"{rel}: missing",
                             "    if not p.is_file():\n        raise Refused(f\"{rel}: missing"),
    "RECEIPT_RE_LOOSE": (G, 'receipts/fetch-uc-\\d{{8}}")', 'receipts/fetch-u.-\\d{{8}}")'),
    "RC_ANY": (G, '/rc.txt").strip() != "0":', '/rc.txt").strip() == "never":'),
    "NO_RECORD_SHA": (G, "    if got != want:\n        raise Refused(f\"record", "    if False:\n        raise Refused(f\"record"),
    "CONFIG_PIN_CHANGED": (G, '"305f18f3cb5f00afdbf84e9190295d40e14899cbba69e0f6bcc02f5f2a4bed1d"',
                           '"305f18f3cb5f00afdbf84e9190295d40e14899cbba69e0f6bcc02f5f2a4bed1e"'),
    # the manifest
    "MANIFEST_LAX": (G, '            raise Refused(f"fetch manifest line {n} is malformed: {line[:120]!r}")',
                     "            continue"),
    "MANIFEST_DUP_OK": (G, '        if t[2] in out:\n', '        if False:\n'),
    "MANIFEST_EXTRA_OK": (G, "    if set(man[0]) != want:\n", "    if not want <= set(man[0]):\n"),
    "MANIFEST_MISSING_OK": (G, "    if set(man[0]) != want:\n", "    if not set(man[0]) <= want:\n"),
    "NO_MEASURED": (G, '        if measured.get(s["path"]) != (s["sha256"], s["sha256"]):\n', "        if False:\n"),
    "MEASURED_SHA_ONLY": (G, 'measured.get(s["path"]) != (s["sha256"], s["sha256"])',
                          'measured.get(s["path"], (None,))[0] != s["sha256"]'),
    # the plan against the historical task lines and the declared sets
    "NO_TASK_PROD": (G, ' or uni != argv_of(hist, "--universes"):', ":"),
    "NO_TASK_SEED": (G, ' or (s, pairs) != (argv_of(hist, "--estimator-seed"), argv_of(hist, "--pairs")):', ":"),
    "NO_A1_EXPECT": (G, '    if argv_of(st["argv"], "--expect-npz-sha256") != a1:\n', "    if False:\n"),
    "NO_TASK_COUNT": (G, ' or len(seed) != len(SEED_LANES):', ' or False:'),
    "NO_EXPECT_SET": (G, "    if sorted(uni) != expect:\n", "    if False:\n"),
    "NO_SEED_SET": (G, "    if seeds != sorted((s, b) for s in SEEDS for b in REPLICAS):\n", "    if False:\n"),
    # backgrounds
    "BKG_NO_ARRAYS": (G, "        same = all(same_bytes(z[key][a], z[ref][a]) for a in g2a.BKG_ARRAYS)\n",
                      "        same = True\n"),
    "BKG_STRIP_NOTHING": (G, 'if k != "seconds"}', "}"),
    "BKG_STRIP_ALL": (G, 'if k != "seconds"}', "if False}"),
    "BKG_NO_A1": (G, 'metas[key].get("npz_sha256") == a1,', "True,"),
    "BKG_UA_ONLY_REF": (G, "UA_BKG_LANES = (0, 1, 2, 3, 4, 6, 7)", "UA_BKG_LANES = (4,)"),
    # G3
    "UNIVERSE_NO_FINITE": (G, "            good, why = sc.gate_finite(p)\n            ok &= sc.report(p.name, good, why)\n    return ok",
                           "            good, why = True, \"\"\n            ok &= sc.report(p.name, good, why)\n    return ok"),
    "NO_PILOT": (G, "        ok &= g2a.products_gate(a.ua_fetch, ua_man[0], a1)\n", ""),
    # G5
    "SEED_NO_BOOTSTRAP": (G, '"bootstrap_seed": b,', ""),
    "SEED_NO_JITTER": (G, '"jitter_seed": 100 + b, ', ""),
    "SEED_NO_COORDS": (G, ', "coords": "float64"}', "}"),
    "SEED_NO_CONSTRUCTION": (G, '{"construction": "data", ', "{"),
    "SEED_AT_42": (G, "            ok &= seed_meta(got[s, b], s, b,", "            ok &= seed_meta(got[s, b], 42, b,"),
    "REF_AT_45": (G, "        ok &= seed_meta(refs[b], 42, b,", "        ok &= seed_meta(refs[b], 45, b,"),
    "SEED_NO_FINITE": (G, "    good, why = sc.gate_finite(p)\n    return sc.report(label, good, why)",
                       "    good, why = True, \"\"\n    return sc.report(label, good, why)"),
    "REF_ROW_SHIFTED": (G, "    k = (b - 1) // 5\n", "    k = b // 5 if b < 20 else 3\n"),
    # C-ZERO-SEED
    "ZERO_CELLS_ONLY": (G, "ok &= sc.report(label, cells and fine,", "ok &= sc.report(label, cells,"),
    "ZERO_NO_DTYPE": (G, "            if any(r.dtype != np.float64 or r.shape != (n,) for r in (raw, raw_ref)):\n",
                      "            if False:\n"),
    "ZERO_ALLCLOSE": (G, "            cells = same_bytes(U @ sa.xs(got[s, b]), U @ sa.xs(refs[b]))\n            fine = same_bytes(raw, raw_ref)\n",
                      "            cells = bool(np.allclose(U @ sa.xs(got[s, b]), U @ sa.xs(refs[b])))\n            fine = bool(np.allclose(raw, raw_ref))\n"),
    "ZERO_SELF": (G, '        raw_ref = np.load(refs[b], allow_pickle=False)["xsec_flat"]\n',
                  '        raw_ref = np.load(got[45, b], allow_pickle=False)["xsec_flat"]\n'),
    # the verdict
    "REFUSED_IS_PASS": (G, "        ok = False\n    print(", "        ok = True\n    print("),
    "MALFORMED_TRACEBACK": (G, "    except (Exception, SystemExit) as e:   # a malformed", "    except (ZeroDivisionError, SystemExit) as e:   # a malformed"),
    # the readout
    "RO_STATE_ANY": (R, 'int(j["state"] == "COMPLETED" and j["exit_code"] == "0:0")', "1"),
    "RO_KB_G_AS_M": (R, '"G": 1024 ** 2,', '"G": 1024,'),
    "RO_BATCH_ANY_ROW": (R, '    batch = [r for r in steps if r[0] == f"{jid}.batch"]\n', "    batch = steps[-1:]\n"),
    "RO_PER_STEP_NOT_UNIT": (R, '"per_unit_s": st[0]["seconds"] / len(lp["products"]),', '"per_unit_s": st[0]["seconds"],'),
    "RO_OPEN_RANGE": (R, "'WITHIN' if lo <= value <= hi else", "'WITHIN' if lo < value < hi else"),
    "RO_NAME_ANY": (R, ' or rows[0][1] != NAME:', ":"),
    # the receipt builder
    "RCPT_RC_SEARCH": (U, '    m = re.fullmatch(r"rc=(\\d+)", rc)\n', '    m = re.search(r"rc=(\\d+)", rc)\n'),
    "RCPT_RC_ZERO": (U, '    (dest / "rc.txt").write_text(m.group(1) + "\\n")\n', '    (dest / "rc.txt").write_text("0\\n")\n'),
    "RCPT_NO_ATIME": (U, '        if "atime" in str(rel).lower():\n', "        if False:\n"),
    "RCPT_NO_SIZE_CAP": (U, "        if p.stat().st_size > MAX_BYTES:\n", "        if False:\n"),
    "RCPT_NO_RENAME": (U, 'RENAME = (".err", ".log", ".out")', "RENAME = ()"),
    "RCPT_COPY_NPZ": (U, "            products.append((rel, p))\n            continue\n", "            products.append((rel, p))\n"),
    "RCPT_NO_PRODUCT_OK": (U, "    if not products:\n", "    if False:\n"),
    "RCPT_SIZE_WRONG": (U, '{sha256(p)}  {p.stat().st_size}  ./{rel}', '{sha256(p)}  0  ./{rel}'),
    "RCPT_EXISTS_OK": (U, "        if dest.exists() or dest.is_symlink():\n", "        if False:\n"),
    "RCPT_NO_CLEANUP": (U, "            shutil.rmtree(tmp, ignore_errors=True)   # gone already after the rename\n", "            pass\n"),
    "RCPT_NAME_LOOSE": (U, "receipts/fetch-uc-\\d{8}\")", "receipts/fetch-u.-\\d{8}\")"),
    # read r1 fixes, and the entries whose anchors moved with them
    "COMMITTED_NO_BYTES": (G, "    if p.read_bytes() != blob.stdout:\n", "    if False:\n"),
    "COMMITTED_NOT_IN_HEAD_OK": (G, '    if blob.returncode:\n        raise Refused(f"{rel} is not in HEAD")\n', ""),
    "NO_STEPS_SHA": (G, "        if recorded.get(ab) != man[0][rel]:\n", "        if False:\n"),
    "STEPS_RC_ANY": (G, '        if s.get("rc") != 0:\n', '        if False:\n'),
    "STEPS_MERGED_OK": (G, '    if [s.get("step") for s in reruns] != list(lp["outputs"]):\n', "    if False:\n"),
    "STEPS_OUTPUTS_ANY": (G, '        if sorted(s.get("outputs") or {}) != sorted(lp["outputs"][s["step"]]):\n', "        if False:\n"),
    "MANIFEST_NO_HEADER": (G, "    if not lines or lines[0] != HEADER:\n", "    if not lines:\n"),
    "MANIFEST_NO_SIZE": (G, "    if p.stat().st_size != man[1][rel]:\n", "    if False:\n"),
    "BKG_NO_UC": (G, '    paths.update({("uc", lp["k"]): opened(uc_fetch, lp["bkg"], man) for lp in lanes})\n', ""),
    "UNIVERSE_LANE0_BKG": (G, '                with pins(a1, man[0][lp["bkg"]]):\n', '                with pins(a1, man[0][lanes[0]["bkg"]]):\n'),
    "UNIVERSE_NO_IDENTITY": (G, '            why = (g2a.identity_and_references(p, band, idx, lp["bank"], lp["det"]) or stored(p)\n',
                             '            why = (stored(p)\n'),
    "UNIVERSE_NO_STORED": (G, ' or stored(p)\n                   or flux_file(p, band, lp["flux"]))', '\n                   or flux_file(p, band, lp["flux"]))'),
    "UNIVERSE_NO_FLUX_FILE": (G, '\n                   or flux_file(p, band, lp["flux"]))', ")"),
    "FLUX_FILE_TRUTHY": (G, '    if got == want or (got is None and band != sa.FLUX):\n', '    if got or band != sa.FLUX:\n'),
    "STORED_DTYPE_ONLY": (G, 'raw.dtype == np.float64 and raw.shape == (n,)', 'raw.dtype == np.float64'),
    "STORED_SHAPE_ONLY": (G, 'raw.dtype == np.float64 and raw.shape == (n,)', 'raw.shape == (n,)'),
    "PILOT_NO_EXTRA": (G, "        ok &= pilot_extra(a.ua_fetch, ua_man)\n", ""),
    "PILOT_NO_FLUX": (G, '        why = stored(p) or flux_file(p, band, argv_of(st[0]["argv"], "--flux-universe-file"))\n',
                      '        why = stored(p)\n'),
    "SEED_NO_STORED": (G, "    why = stored(p)\n    if why:\n        return sc.report(label, False, why)\n", ""),
    "SEED_UA_BKG": (G, '            ok &= seed_meta(got[s, b], s, b, a1, man[0][lp["bkg"]], got[s, b].name)',
                    '            ok &= seed_meta(got[s, b], s, b, a1, ua_man[0]["./out/lane0/out/bkg/bkg_dump.npz"], got[s, b].name)'),
    "H2_TRACEBACK": (G, "    except (Exception, SystemExit) as e:   # a malformed", "    except Exception as e:   # a malformed"),
    "RO_NODES_IGNORED": (R, '    node_h = j["elapsed_s"] * j["nodes"] / 3600\n', '    node_h = j["elapsed_s"] / 3600\n'),
    "RO_UNCOMMITTED_OK": (R, '    rows = sacct_rows(g.committed(f"{receipt}/sacct-job.txt"))\n',
                          '    rows = sacct_rows((g.REPO / receipt / "sacct-job.txt").read_text())\n'),
    "RO_ROUNDED_VERDICT": (R, "    return f\"{'WITHIN' if lo <= value <= hi else", "    return f\"{'WITHIN' if lo <= shown <= hi else"),
    "RO_NO_UA_PIN": (R, '            if g.g2a.sha256(g.REPO / rel) != want:\n', "            if False:\n"),
    "RCPT_LINKS_OK": (U, "    if links:                              # rglob", "    if False:                              # rglob"),
    "RCPT_NO_COLLISION": (U, "        if name in written or name in RESERVED:\n", "        if False:\n"),
    "RCPT_LAUNCHER_OVER_CONNECT": (U, '"fetch-start-utc.txt": "launcher-start_utc.txt"', '"fetch-start-utc.txt": "start_utc.txt"'),
}


def records() -> list[str]:
    sys.path.insert(0, str(HERE))
    import eavail139_2b_gates as g  # noqa: E402
    return sorted({rel for rel, _ in g.RECORDS.values()} | {rel for rel, _ in g.g2a.RECORDS.values()})


def run_tests(root: Path, tests: list[str]) -> tuple[int, str]:
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
    p = subprocess.run([sys.executable, "-B", "-m", "unittest", "-f", *tests], cwd=root / REL,
                       capture_output=True, text=True, timeout=1200, env=env)
    first = next((l for l in p.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))), "")
    return p.returncode, first


def main(argv: list[str]) -> int:
    unknown = [n for n in argv if n not in MUTANTS]
    if unknown:
        print(f"unknown mutants {unknown}", flush=True)
        return 2
    chosen = argv or list(MUTANTS)
    with tempfile.TemporaryDirectory(prefix="g2b-mut-") as tmp:
        root = Path(tmp)
        for rel in COPY + records():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / rel, root / rel)
        clean = {f: (root / REL / f).read_text() for f in TESTS}
        rc, first = run_tests(root, sorted(set(TESTS.values())))
        print(f"BASELINE rc={rc} {first}", flush=True)
        if rc != 0:
            return 1
        survived = 0
        for name in chosen:
            f, old, new = MUTANTS[name]
            n = clean[f].count(old)
            if n != 1:
                print(f"{name} ANCHOR count={n}", flush=True)
                survived += 1
                continue
            (root / REL / f).write_text(clean[f].replace(old, new))
            try:
                rc, first = run_tests(root, [TESTS[f]])
            finally:
                (root / REL / f).write_text(clean[f])
            state = ("KILLED" if first and "_FailedTest" not in first else "BROKEN") if rc != 0 else "SURVIVED"
            survived += state != "KILLED"
            print(f"{name} {state} {first}", flush=True)
        print(f"{len(chosen) - survived}/{len(chosen)} killed", flush=True)
        return 1 if survived or not chosen else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
