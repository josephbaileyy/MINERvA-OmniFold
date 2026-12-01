#!/usr/bin/env python3
"""EAVAIL139 mutation campaign (run 3 added six mutants for Grok read 1's fixes; run 4 adds Part 2's: the O_NOATIME
read guard, copies instead of links, the source fallback, the free-space gate and copy mode). Each mutant is one exact edit to one file, run against the tests named for it, and
is killed if any of those tests fails.

It runs in a dedicated, clean, detached worktree WORK (never the development checkout):
- the control run (no edit) must pass first;
- each mutant's anchor must occur exactly once;
- after each mutant the file's bytes are restored and their sha256 re-checked;
- the run stops at the first restore that does not verify.

  EAVAIL_PY=~/ptmc-pyroot-venv/bin/python3 python3 eavail139_mutation.py WORK OUT.json [NAME ...]
  python3 eavail139_mutation.py --check WORK            (anchors only: every old string occurs exactly once)

Not mutated, with the reason:
- the MP-2 marker guard in mp2_s1_dump.main: it runs only on NERSC's sha-pinned files, and there is no local harness;
- the bank's float32 rounding helper: numpy's float64 -> float32 cast and array("f") round alike, so the mutant
  would be equivalent;
- _eavail_index's pair validation: shift_eavail_gev refuses the same pairs, so the mutant would be equivalent.
- patch_detector's per-copy digest check against the receipt: the run has already checked every source file
  against the receipt, and copy_noatime refuses a copy that does not re-hash to the bytes read, so under the local
  harness the mutant would be equivalent (it guards a source that changes between the two reads, which the read
  guard's mtime/size/ino check also catches).
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

PY = os.environ.get("EAVAIL_PY", sys.executable)
H = "nd-unfolding/tests/test_eavail_pion_mass.py"
P = "nd-unfolding/tests/test_eavail139_patch.py"
S = "nd-unfolding/tests/test_eavail139_sites.py"
EPM = "nd-unfolding/eavail_pion_mass.py"
UND = "nd-unfolding/unfold_nd_omnifold_unbinned.py"
NND = "nd-unfolding/nn_dump_inputs.py"
PT = "nd-unfolding/eavail139_patch.py"
VHB = "docs/orchestration/verify_hash_bindings.py"

MUTANTS = [
    # ---- the helper (D1, D2, D5)
    ("H_SIGN", EPM, "return (MPI_PM_MEV - LOOP_MPI_MEV_V1) / 1000.0", "return (LOOP_MPI_MEV_V1 - MPI_PM_MEV) / 1000.0", [H]),
    ("H_UNSHIFT", EPM, '    raise EavailMassError(f"refusing to move truth E_avail from {loop} MeV',
     '    return (MPI_PM_MEV - LOOP_MPI_MEV_V1) / 1000.0\n    raise EavailMassError(f"refusing to move truth E_avail from {loop} MeV', [H]),
    ("H_SENTINEL_SHIFTED", EPM, "        live = ~sentinel\n", "        live = np.ones_like(sentinel)\n", [H]),
    ("H_CUTOFF_BOUNDARY", EPM, "if mtime_epoch >= MARKER_REQUIRED_SINCE_EPOCH:", "if mtime_epoch > MARKER_REQUIRED_SINCE_EPOCH:", [H]),
    ("H_NO_CUTOFF", EPM, "    if mtime_epoch >= MARKER_REQUIRED_SINCE_EPOCH:\n        raise",
     "    if False:\n        raise", [H, P]),
    ("H_V1_STRICT", EPM, "    if target == MPI_PM_MEV:\n        return loop_mass_from_tfile(tfile, mtime_epoch)",
     "    if True:\n        return loop_mass_from_tfile(tfile, mtime_epoch)", [H]),
    ("H_V2_LENIENT", EPM, "    if target == MPI_PM_MEV:\n        return loop_mass_from_tfile(tfile, mtime_epoch)",
     "    if False:\n        return loop_mass_from_tfile(tfile, mtime_epoch)", [H, P]),
    ("H_ZERO_SHIFT_READS_NPIP", EPM, 'if per_pion_shift_gev(loop, target_mev) == 0.0 or "eavail" not in list(axis_names):',
     'if "eavail" not in list(axis_names):', [H]),
    ("H_DUMP_DEFAULT_V2", EPM, "    return LOOP_MPI_MEV_V1\n\n\ndef require_dump_mass", "    return MPI_PM_MEV\n\n\ndef require_dump_mass", [H]),
    ("H_PREFLIGHT_NOOP", EPM, "    if got != want:\n        raise EavailMassError", "    if False:\n        raise EavailMassError", [H, P]),
    ("H_NPIP_NEGATIVE", EPM, "np.any(nf < 0) or ", "", [H]),
    ("H_ANY_MASS", EPM, "    if m not in ALLOWED_MEV:", "    if False:", [H]),
    # ---- the collectors (D4)
    ("C_SIGNAL_UNSHIFTED", UND,
     '        _apply_eavail_pion(out, "truth_extras", k_ea, out["truth_extras"][k_ea], npip_l, eavail_pion)',
     '        _apply_eavail_pion(out, "truth_extras", k_ea, out["truth_extras"][k_ea], npip_l, (eavail_pion[0], eavail_pion[0]))', [P]),
    ("C_DENOM_UNSHIFTED", UND, '        _apply_eavail_pion(out, "extras", k_ea, out["extras"][k_ea], npip_l, eavail_pion)',
     '        _apply_eavail_pion(out, "extras", k_ea, out["extras"][k_ea], npip_l, (eavail_pion[0], eavail_pion[0]))', [P]),
    ("C_SIGNAL_NPIP_MISALIGNED", UND, "            npip_l.append(int(np_a[0]))\n    if verbose or support_bad:",
     "            npip_l.insert(0, int(np_a[0]))\n    if verbose or support_bad:", [P]),
    ("C_NPIP_AS_DOUBLE", UND, '    np_a = _addr_int(t, "MC_npip") if k_ea is not None else None\n    npip_l = []',
     '    np_a = _addr(t, "MC_npip") if k_ea is not None else None\n    npip_l = []', [P]),
    # ---- nn_dump_inputs and unfold_nd main (D4)
    ("N_KEY_ALWAYS", NND, "if args.eavail_pion_mass_mev != epm.LOOP_MPI_MEV_V1 else {}),", "if True else {}),", [P]),
    ("N_DENOM_NOT_PASSED", NND, "use_weights=True,\n                                    eavail_pion=eavail_pion)",
     "use_weights=True,\n                                    eavail_pion=None)", [P]),
    ("U_KEY_ALWAYS", UND, "    if args.eavail_pion_mass_mev != epm.LOOP_MPI_MEV_V1:      # EAVAIL139 D2",
     "    if True:      # EAVAIL139 D2", [P]),
    ("U_SIGNAL_NOT_PASSED", UND, "universe_branch=universe_branch, eavail_pion=eavail_pion)\n    td = collect_truth_denom_nd",
     "universe_branch=universe_branch, eavail_pion=None)\n    td = collect_truth_denom_nd", [P]),
    # ---- the patch tool (D3, C-NULL, C-SIZE, D5)
    ("P_SAME_NOOP", PT, "    if not np.array_equal(got, ref, equal_nan=np.issubdtype(ref.dtype, np.floating)):", "    if False:", [P]),
    ("P_LEGACY_NO_SENTINEL", PT, "            tex[k].append(tv if math.isfinite(tv) else -9999.0)", "            tex[k].append(tv)", [P]),
    ("P_SENTINEL_PIONS_OK", PT, "    if np.any(npip[sent] > 0):", "    if False:", [P]),
    ("P_ACCEPTS_V2_LOOP", PT, "    if loop != V1:\n        raise PatchRefused", "    if False:\n        raise PatchRefused", [P]),
    ("P_ACCEPTS_V2_DUMP", PT, "    if epm.dump_mass(z) != V1:", "    if False:", [P]),
    ("P_OVERWRITES", PT, "        if Path(p).exists() or Path(p).is_symlink():", "        if False:", [P]),
    ("P_NPZ_DENOM_NULL_SKIPPED", PT, '    same("denom_nd", denom_v1, z["denom_nd"])', "    pass", [P]),
    ("P_NPZ_DENOM_UNSHIFTED", PT, '    denom_v2, _ = und.histnd([td["pt"], td["pz"]] + td_ex, td["w"], edges)',
     '    denom_v2, _ = und.histnd([td["pt"], td["pz"]] + td["extras"], td["w"], edges)', [P]),
    ("P_NPZ_WRONG_COLUMN", PT, "    MCgen_v2[:, 2 + k_ea] = ea_sig.astype(np.float32)", "    MCgen_v2[:, 3 + k_ea] = ea_sig.astype(np.float32)", [P]),
    ("P_DET_NULL_SKIPPED", PT,
     '        same(f"{tag}_denom_nd", np.asarray(dn_v1, np.float64), load_npy(src / f"{tag}_denom_nd.npy"))', "        pass", [P]),
    ("P_DET_SOURCE_UNCHECKED", PT, '    if source_sha(zv2, a.npz_v2) != rec["npz_sha256"]:', "    if False:", [P]),
    ("P_BANK_TD_UNSHIFTED", PT, "arrays.update(MCgen=mc, td_ea=f32_like_array_f(ea_td),", 'arrays.update(MCgen=mc, td_ea=cv["td_ea"],', [P]),
    ("P_BANK_TD_NULL_SKIPPED", PT, '        same(f"cv td_{n}", col(d[n]), cv[f"td_{n}"])', "        pass", [P]),
    ("P_SIZE_NO_TOLERANCE", PT, "    if not np.all(np.abs(dev) <= SIZE_TOL_PCT):", "    if False:", [P]),
    ("P_SIZE_NO_TOTAL", PT, "    if not np.isclose(m1.sum(), m2.sum(), rtol=1e-12, atol=0.0):", "    if False:", [P]),
    ("P_CHECK_NOOP", PT, "        epm.require_dump_mass(z, target, str(p))", "        pass", [P]),
    # ---- Grok read 1's fixes (MINOR 1, MINOR 2, NIT 3, NIT 4)
    ("P_LEGACY_NO_WEIGHT_GATE", PT,
     "            continue\n        wt *= pot_scale; wr *= pot_scale\n        tru_ok = u2d.in_truth_phase_space(a_pt, a_pz",
     "            pass\n        wt *= pot_scale; wr *= pot_scale\n        tru_ok = u2d.in_truth_phase_space(a_pt, a_pz", [P]),
    ("P_BANK_NO_WEIGHT_GATE", PT,
     "            continue\n        tru = u2d.in_truth_phase_space(a_pt, a_pz, pt_lo, pt_hi, pz_lo, pz_hi)\n        rec = (",
     "            pass\n        tru = u2d.in_truth_phase_space(a_pt, a_pz, pt_lo, pt_hi, pz_lo, pz_hi)\n        rec = (", [P]),
    ("P_BANK_BUILDS_IN_PLACE", PT, "    work = partial(out)\n    work.mkdir(parents=True)\n    np.savez(",
     "    work = out\n    work.mkdir(parents=True)\n    np.savez(", [P]),
    ("P_OSERROR_UNCAUGHT", PT, "    except OSError as e:", "    except ZeroDivisionError as e:", [P]),
    # ---- Part 2 (cov2d's terms, 2026-12-01): the O_NOATIME read guard
    ("P_NOATIME_FLAG_DROPPED", PT, "    return os.O_RDONLY | na | os.O_NOFOLLOW", "    return os.O_RDONLY | os.O_NOFOLLOW", [P]),
    ("P_NOATIME_FALLBACK", PT, '    if na is None:\n        raise PatchRefused("O_NOATIME is not available',
     '    if na is None:\n        return os.O_RDONLY\n        raise PatchRefused("O_NOATIME is not available', [P]),
    ("P_EPERM_FALLBACK", PT, '        raise PatchRefused(f"{path}: the O_NOATIME open was refused',
     '        return os.open(path, os.O_RDONLY)\n        raise PatchRefused(f"{path}: the O_NOATIME open was refused', [P]),
    ("P_READ_FSTAT_UNCHECKED", PT,
     '        if (s0.st_ino, s0.st_dev, s0.st_size) != (before["ino"], before["dev"], before["size"]):', "        if False:", [P]),
    ("P_READ_NO_AFTER_GUARD", PT, "        if before[k] != after[k]:\n            raise PatchRefused",
     "        if False:\n            raise PatchRefused", [P]),
    ("P_READ_NO_MTIME_GUARD", PT, '    for k in ("mtime_ns", "size", "ino", "dev"):', '    for k in ("size", "ino", "dev"):', [P]),
    ("P_READ_ATIME_REFUSES", PT, '    for k in ("mtime_ns", "size", "ino", "dev"):',
     '    for k in ("atime_ns", "mtime_ns", "size", "ino", "dev"):', [P]),
    ("P_READ_SHORT_OK", PT, '    if n != before["size"]:', "    if False:", [P]),
    ("P_READS_NOT_RECORDED", PT, '    READS.append({"path": str(path),', '    ({"path": str(path),', [P]),
    ("P_ATIME_NOT_REPORTED", PT, '"atime_changed": before["atime_ns"] != after["atime_ns"]', '"atime_changed": False', [P]),
    ("P_SHA_PLAIN", PT, "lstat record.\"\"\"\n    return read_noatime(path)\n", "lstat record.\"\"\"\n    return sha256_own(path)\n", [P]),
    ("P_LOAD_NPZ_PLAIN", PT, "    digest = read_noatime(path, sink=buf.write)\n    buf.seek(0)\n    return np.load(buf, allow_pickle=True), digest",
     "    return np.load(path, allow_pickle=True), sha256_own(path)", [P]),
    # ---- copies, never links
    ("P_COPY_NO_REHASH", PT, "    if again.hexdigest() != digest:", "    if False:", [P]),
    ("P_COPY_NOT_EXCL", PT, "os.O_WRONLY | os.O_CREAT | os.O_EXCL |", "os.O_WRONLY | os.O_CREAT | os.O_TRUNC |", [P]),
    ("P_DET_LINKS", PT, "            written[name] = copy_noatime(src / name, work / name)",
     "            os.link(src / name, work / name); written[name] = sha256_own(work / name)", [P]),
    ("P_BANK_LINKS", PT, "        copy_noatime(p, work / p.name)               #", "        os.link(p, work / p.name)               #", [P]),
    ("P_COPY_ONE_LINKS", PT, "    digest = copy_noatime(a.src, partial(dst))",
     "    os.link(a.src, partial(dst)); digest = sha256_own(partial(dst))", [P]),
    # ---- the source fallback (the director's order, 2026-12-01)
    ("P_FALLBACK_ANY_REFUSAL", PT, '            if not str(e).startswith("C-NULL"):\n                raise',
     "            if False:\n                raise", [P]),
    ("P_FALLBACK_NONE", PT, '            continue\n        attempts.append({"omnifile": str(omnifile), "c_null": "pass"})',
     '            raise\n        attempts.append({"omnifile": str(omnifile), "c_null": "pass"})', [P]),
    # ---- the free-space gate
    ("P_FREE_NO_CHECK", PT, "    if free < required:", "    if False:", [P]),
    ("P_FREE_UNDER_NEED", PT, "    if required < need_bytes:", "    if False:", [P]),
    ("P_DET_FREE_SKIPPED", PT, "    require_free(out.parent, need, a.require_free_bytes)\n    work.mkdir(parents=True)\n    written = {}",
     "    work.mkdir(parents=True)\n    written = {}", [P]),
    ("P_BANK_FREE_SKIPPED", PT, "    require_free(out.parent, need, a.require_free_bytes)\n    work = partial(out)",
     "    work = partial(out)", [P]),
    # ---- copy mode (bkg_dump.npz)
    ("P_COPY_SHA_UNCHECKED", PT, "    if digest != a.sha256:", "    if False:", [P]),
    ("P_COPY_HEX_UNCHECKED", PT, '    if not (len(a.sha256) == 64 and all(c in "0123456789abcdef" for c in a.sha256)):',
     "    if False:", [P]),
    ("P_COPY_REFUSAL_LEAVES_PARTIAL", PT, "        os.unlink(partial(dst))\n", "", [P]),
    ("S_DOCSTRING_REVERT", "3d-unfolding/genie/genie_to_xsec3d.py", "pi+-: +E-0.13957 (v2, EAVAIL139; v1 used 0.135);",
     "pi+-: +E-0.135;", [S]),
    ("S_READERS_NARROW", S, '    lit = re.compile(r"MC_eavail|collect_(signal|truth_denom)_nd\\(")',
     '    lit = re.compile(r"MC_eavail")', [S]),
    # ---- C-SITES, C-READERS and the v1-provenance pins
    ("S_MARKER_LITERAL", "MINERvA101/MINERvA-101-Cross-Section/runEventLoopOmniFold.cpp",
     'new TNamed("eavail_mass_pion_MeV", "139.57")', 'new TNamed("eavail_mass_pion_MeV", "135")', [S]),
    ("S_SITE1_REVERT", "MINERvA101/MINERvA-101-Cross-Section/event/CVUniverse.h", "double mass_pion = 139.57;",
     "double mass_pion = 135;", [S]),
    ("S_SITE2_REVERT", "3d-unfolding/genie/genie_to_xsec3d.py", "MASS_PI_PM = 0.13957    #", "MASS_PI_PM = 0.135      #", [S]),
    ("S_SITE4_REVERT", "3d-unfolding/genie/nuwro_to_flat.C", "const double MPI = 0.13957,", "const double MPI = 0.135,", [S]),
    ("S_FOLLOWER_LITERAL", "measurement-paper/phase1/mp2/mp2_s1_dump.py",
     "contrib = np.where(np.abs(pdg) == 211, E - mpi, contrib)", "contrib = np.where(np.abs(pdg) == 211, E - 135.0, contrib)", [S]),
    ("S_PIN_SHA_TYPO", VHB, '"57792e42fe3f5a663016f94b91a5631fc50349135c92b35a08eaefcb85812be3"),\n    ("measurement-paper',
     '"57792e42fe3f5a663016f94b91a5631fc50349135c92b35a08eaefcb85812be4"),\n    ("measurement-paper', [S]),
    ("S_NEW_READER", "nd-unfolding/s5p_universe.py", "from __future__ import annotations\n",
     "from __future__ import annotations\n# reads MC_eavail\n", [S]),
]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check_anchors(work: Path) -> list[str]:
    bad = []
    names = [m[0] for m in MUTANTS]
    if len(names) != len(set(names)):
        bad.append("duplicate mutant names")
    for name, path, old, new, tests in MUTANTS:
        f = work / path
        n = f.read_text().count(old) if f.is_file() else -1
        if n != 1 or old == new or not tests:
            bad.append(f"{name}: anchor count {n} in {path}")
    return bad


def run_tests(work: Path, tests: list[str]) -> tuple[int, str]:
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([PY, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", *tests], cwd=str(work),
                       capture_output=True, text=True, env=env)
    return r.returncode, (r.stdout + r.stderr)[-1500:]


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--check"]:
        bad = check_anchors(Path(argv[1]).resolve())
        print(json.dumps({"mutants": len(MUTANTS), "bad": bad}))
        return 1 if bad else 0
    work, out = Path(argv[0]).resolve(), Path(argv[1])
    only = set(argv[2:])
    if out.exists():
        print(f"refusing to overwrite {out}", file=sys.stderr)
        return 2
    st = subprocess.run(["git", "-C", str(work), "status", "--porcelain"], capture_output=True, text=True)
    if st.returncode != 0 or st.stdout.strip():
        print(f"{work} is not a clean git worktree", file=sys.stderr)
        return 2
    if work == Path(__file__).resolve().parents[1]:
        print("refusing to mutate the checkout this runner is in; pass a dedicated worktree", file=sys.stderr)
        return 2
    bad = check_anchors(work)
    if bad:
        print(json.dumps({"bad": bad}), file=sys.stderr)
        return 2
    head = subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    rec = {"schema": "eavail139-mutation/1", "work": str(work), "head": head, "python": PY,
           "runner_sha256": sha(Path(__file__).resolve()), "mutants": [], "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    all_tests = sorted({t for m in MUTANTS for t in m[4]})
    rc, tail = run_tests(work, all_tests)
    rec["control"] = {"rc": rc, "tests": all_tests, "tail": tail}
    if rc != 0:
        out.write_text(json.dumps(rec, indent=1) + "\n")
        print("control run failed", file=sys.stderr)
        return 3
    killed = 0
    for name, path, old, new, tests in MUTANTS:
        if only and name not in only:
            continue
        f = work / path
        before, digest = f.read_bytes(), sha(f)
        f.write_text(before.decode().replace(old, new, 1))
        t0 = time.time()
        try:
            rc, tail = run_tests(work, tests)
        finally:
            f.write_bytes(before)
        if sha(f) != digest:
            rec["mutants"].append({"name": name, "error": "restore did not verify"})
            out.write_text(json.dumps(rec, indent=1) + "\n")
            return 4
        verdict = "killed" if rc != 0 else "SURVIVED"
        killed += rc != 0
        rec["mutants"].append({"name": name, "path": path, "tests": tests, "rc": rc, "verdict": verdict,
                               "seconds": round(time.time() - t0, 1), "tail": tail[-400:]})
        print(f"{name}: {verdict} ({rec['mutants'][-1]['seconds']} s)", flush=True)
    n = len(rec["mutants"])
    rec.update(killed=killed, total=n, ended=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    st = subprocess.run(["git", "-C", str(work), "status", "--porcelain"], capture_output=True, text=True)
    rec["work_clean_after"] = not st.stdout.strip()
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"{killed}/{n} killed; work clean after: {rec['work_clean_after']}")
    return 0 if (killed == n and rec["work_clean_after"]) else 1


if __name__ == "__main__":
    sys.exit(main())
