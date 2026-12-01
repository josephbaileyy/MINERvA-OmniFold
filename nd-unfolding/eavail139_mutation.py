#!/usr/bin/env python3
"""EAVAIL139 mutation campaign (run 3 added six mutants for Grok read 1's fixes; run 4 added Part 2's: the O_NOATIME
read guard, copies instead of links, the source fallback, the free-space gate and copy mode; run 5 adds Part 2 read
1's fixes: ctime and the fd re-check, the same-fd copy re-hash, typed C-NULL, path rules, the protected list, the ROOT
read bracket, the npip record and the detector's receipt rules; run 7 adds read 2's: the denominator digest bound to
the receipt, the guarded list read, raw-form resolution, no '.'/'..' outputs, the ROOT one-link and inode checks, the
detector's exact file set, publish (identity before and after, rollback), sizes at copy time, ROOT cleanup on every
path, and atime reported on stdout and on refusals). Each mutant is one exact edit to one file, run against the tests named for it, and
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
- the closing lstat's mtime key, and the open-time check's size key: neither can change without ctime except within
  one filesystem clock tick (the accepted ctime-tick limit), and ctime is guarded at both places;
- the size of with_margin's allowance: a stated allowance, not a check (P_BANK_NEED_NO_CV and the *_NEED_ZERO mutants
  test that the need reaches the gate).
(Run 4's "not mutated" entry for patch_detector's per-copy digest check was withdrawn after read 1, and run 5's
entries for the rename order, the npz digest and the bank cv.npz term after read 2: each now has a test and a mutant.)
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
    ("P_ACCEPTS_V2_LOOP", PT, '        if loop != V1:\n            entry["error"] = f"built with',
     '        if False:\n            entry["error"] = f"built with', [P]),
    ("P_ACCEPTS_V2_DUMP", PT, "    if epm.dump_mass(z) != V1:", "    if False:", [P]),
    ("P_OVERWRITES", PT, "        if Path(p).exists() or Path(p).is_symlink():", "        if False:", [P]),
    ("P_NPZ_DENOM_NULL_SKIPPED", PT, '    same("denom_nd", denom_v1, z["denom_nd"])', "    pass", [P]),
    ("P_NPZ_DENOM_UNSHIFTED", PT, '    denom_v2, _ = und.histnd([td["pt"], td["pz"]] + td_ex, td["w"], edges)',
     '    denom_v2, _ = und.histnd([td["pt"], td["pz"]] + td["extras"], td["w"], edges)', [P]),
    ("P_NPZ_WRONG_COLUMN", PT, "    MCgen_v2[:, 2 + k_ea] = ea_sig.astype(np.float32)", "    MCgen_v2[:, 3 + k_ea] = ea_sig.astype(np.float32)", [P]),
    ("P_DET_NULL_SKIPPED", PT, '        same(f"{tag}_denom_nd", np.asarray(dn_v1, np.float64), stored)', "        pass", [P]),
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
    ("P_BANK_BUILDS_IN_PLACE", PT, "    work = partial(out)\n    work.mkdir(parents=True)\n    work_ident = dir_ident(work)\n    np.savez(",
     "    work = out\n    work.mkdir(parents=True)\n    work_ident = dir_ident(work)\n    np.savez(", [P]),
    ("P_OSERROR_UNCAUGHT", PT, '    except OSError as e:\n        print(f"[REFUSED] I/O error',
     '    except ZeroDivisionError as e:\n        print(f"[REFUSED] I/O error', [P]),
    # ---- Part 2 (cov2d's terms, 2026-12-01): the O_NOATIME read guard
    ("P_NOATIME_FLAG_DROPPED", PT, "    return os.O_RDONLY | na | os.O_NOFOLLOW", "    return os.O_RDONLY | os.O_NOFOLLOW", [P]),
    ("P_NOATIME_FALLBACK", PT, '    if na is None:\n        raise PatchRefused("O_NOATIME is not available',
     '    if na is None:\n        return os.O_RDONLY\n        raise PatchRefused("O_NOATIME is not available', [P]),
    ("P_EPERM_FALLBACK", PT, '        raise PatchRefused(f"{path}: the O_NOATIME open was refused',
     '        return os.open(path, os.O_RDONLY)\n        raise PatchRefused(f"{path}: the O_NOATIME open was refused', [P]),
    ("P_READ_FSTAT_UNCHECKED", PT, '                raise PatchRefused(f"{path}: changed between its lstat and its open")',
     "                pass", [P]),
    ("P_READ_FD_UNCHECKED", PT, "            if _fd_state(os.fstat(fd)) != _fd_state(s0):", "            if False:", [P]),
    ("P_READ_NO_CTIME", PT, "    return (st.st_ino, st.st_dev, st.st_size, st.st_mtime_ns, st.st_ctime_ns)",
     "    return (st.st_ino, st.st_dev, st.st_size, st.st_mtime_ns)", [P]),
    ("P_READ_NO_AFTER_GUARD", PT, "    for k in GUARDED:\n        if before[k] != after.get(k):",
     "    for k in GUARDED:\n        if False:", [P]),
    ("P_READ_ATIME_REFUSES", PT, 'GUARDED = ("mtime_ns", "ctime_ns", "size", "ino", "dev")',
     'GUARDED = ("atime_ns", "mtime_ns", "ctime_ns", "size", "ino", "dev")', [P]),
    ("P_READ_SHORT_OK", PT, '    if n != before["size"]:', "    if False:", [P]),
    ("P_READS_NOT_RECORDED", PT, "    READS.append(entry)\n    h = hashlib.sha256()", "    h = hashlib.sha256()", [P]),
    ("P_READ_FAIL_UNRECORDED", PT, '        entry["error"] = f"{type(e).__name__}: {e}"', "        pass", [P]),
    ("P_ATIME_NOT_REPORTED", PT, '        entry["atime_changed"] = (None if "atime_ns" not in entry["after"]\n                                  else entry["after"]["atime_ns"] != before["atime_ns"])',
     '        entry["atime_changed"] = False', [P]),
    ("P_ATIME_UNOBSERVED_TRUE", PT, '        entry["atime_changed"] = (None if "atime_ns" not in entry["after"]\n                                  else entry["after"]["atime_ns"] != before["atime_ns"])',
     '        entry["atime_changed"] = (True if "atime_ns" not in entry["after"]\n                                  else entry["after"]["atime_ns"] != before["atime_ns"])', [P]),
    ("P_READS_NOT_CLEARED", PT, "    READS.clear()  ", "    pass  ", [P]),
    ("P_SHA_PLAIN", PT, "lstat record.\"\"\"\n    return read_noatime(path)\n", "lstat record.\"\"\"\n    return sha256_own(path)\n", [P]),
    ("P_LOAD_NPZ_PLAIN", PT, "    digest = read_noatime(path, sink=buf.write)\n    buf.seek(0)\n    return np.load(buf, allow_pickle=True), digest",
     "    return np.load(path, allow_pickle=True), sha256_own(path)", [P]),
    # ---- copies, never links
    ("P_COPY_NO_REHASH", PT, "    if again.hexdigest() != digest:", "    if False:", [P]),
    ("P_COPY_NOT_EXCL", PT, "os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW", "os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW", [P]),
    ("P_COPY_INODE_UNCHECKED", PT, "        is_my_file(dst, ident)\n        if again.hexdigest() != digest:",
     "        if again.hexdigest() != digest:", [P]),
    ("P_IS_MY_FILE_NO_NLINK", PT, "    if _ident(st) != tuple(ident) or st.st_nlink != 1 or not stat_mod.S_ISREG(st.st_mode):",
     "    if _ident(st) != tuple(ident) or not stat_mod.S_ISREG(st.st_mode):", [P]),
    ("P_IDENT_INODE_ONLY", PT, "    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)", "    return (st.st_dev, st.st_ino)", [P]),
    ("P_COPY_REHASH_BY_PATH", PT, "        os.lseek(fd, 0, os.SEEK_SET)\n        again = hashlib.sha256()\n        while True:\n            b = os.read(fd, 1 << 24)",
     '        again = hashlib.sha256()\n        rh = open(dst, "rb")\n        while True:\n            b = rh.read(1 << 24)', [P]),
    ("P_COPY_CLEANUP_NEEDS_IDENT", PT, "                    if base is None or (st.st_dev, st.st_ino) == base:",
     "                    if base is not None and (st.st_dev, st.st_ino) == base:", [P]),
    ("P_COPY_FAIL_LEAVES_DST", PT, "                    os.unlink(dst)\n", "                    pass\n", [P]),
    ("P_DET_LINKS", PT, "            written[name], idents[name] = copy_noatime(src / name, work / name)",
     "            os.link(src / name, work / name); written[name] = sha256_own(work / name); idents[name] = own_ident(work / name)", [P]),
    ("P_BANK_LINKS", PT, "        _, idents[p.name] = copy_noatime(p, work / p.name)   #",
     "        os.link(p, work / p.name); idents[p.name] = own_ident(work / p.name)   #", [P]),
    ("P_COPY_ONE_LINKS", PT, "    digest, ident = copy_noatime(a.src, partial(dst))",
     "    os.link(a.src, partial(dst)); digest, ident = sha256_own(partial(dst)), own_ident(partial(dst))", [P]),
    # ---- the source fallback (the director's order, 2026-12-01)
    ("P_FALLBACK_ANY_REFUSAL", PT, "            if not isinstance(e, CNullRefused):\n                raise",
     "            if False:\n                raise", [P]),
    ("P_FALLBACK_BY_TEXT", PT, "            if not isinstance(e, CNullRefused):",
     '            if not str(e).startswith("C-NULL"):', [P]),
    ("P_SAME_UNTYPED", PT, '        raise CNullRefused(f"C-NULL {name}: differs from the dump',
     '        raise PatchRefused(f"C-NULL {name}: differs from the dump', [P]),
    ("P_SAME_NOT_BYTEWISE", PT,
     "    if ref.dtype != object and np.ascontiguousarray(got).tobytes() != np.ascontiguousarray(ref).tobytes():",
     "    if False:", [P]),
    ("P_FALLBACK_NONE", PT, '            continue\n        attempts.append({"omnifile": str(omnifile), "c_null": "pass"})',
     '            raise\n        attempts.append({"omnifile": str(omnifile), "c_null": "pass"})', [P]),
    # ---- the free-space gate
    ("P_FREE_NO_CHECK", PT, "    if free < required:", "    if False:", [P]),
    ("P_FREE_UNDER_NEED", PT, "    if required < need_bytes:", "    if False:", [P]),
    ("P_DET_FREE_SKIPPED", PT, "    require_free(out.parent, need, a.require_free_bytes)\n    work.mkdir(parents=True)\n    work_ident",
     "    work.mkdir(parents=True)\n    work_ident", [P]),
    ("P_DET_NEED_ZERO", PT, "    require_free(out.parent, need, a.require_free_bytes)\n    work.mkdir(parents=True)",
     "    require_free(out.parent, 0, a.require_free_bytes)\n    work.mkdir(parents=True)", [P]),
    ("P_BANK_NEED_ZERO", PT, "    require_free(out.parent, need, a.require_free_bytes)\n    work = partial(out)",
     "    require_free(out.parent, 0, a.require_free_bytes)\n    work = partial(out)", [P]),
    ("P_BANK_NEED_NO_CV", PT, "                       + sum(v.nbytes for v in arrays.values()))",
     "                       + 0)", [P]),
    ("P_BANK_FREE_SKIPPED", PT, "    require_free(out.parent, need, a.require_free_bytes)\n    work = partial(out)",
     "    work = partial(out)", [P]),
    # ---- path rules, the protected list, the ROOT bracket, the detector's receipt rules, npip (read 1)
    ("P_NAME_UNCHECKED", PT, '    for name in rec["files_sha256"]:\n        plain_name(name)',
     '    for name in rec["files_sha256"]:\n        pass', [P]),
    ("P_DET_FILESET_UNCHECKED", PT, '    if set(rec["files_sha256"]) != expected:', "    if False:", [P]),
    ("P_DENOM_DIGEST_UNBOUND", PT, '        if digest != rec["files_sha256"][f"{tag}_denom_nd.npy"]:', "        if False:", [P]),
    ("P_DET_SIZE_UNCHECKED", PT, "            if os.lstat(src / name).st_size != listed[name]:", "            if False:", [P]),
    ("P_BANK_SIZE_UNCHECKED", PT, "        if os.lstat(p).st_size != listed[p.name]:", "        if False:", [P]),
    ("P_DET_NPZ_REHASHED", PT, "npz_sha256=npz_v2_sha,", "npz_sha256=sha256(a.npz_v2),", [P]),
    ("P_DIRFILES_UNCHECKED", PT, "    if names != sorted(idents):", "    if False:", [P]),
    ("P_DET_COPY_DIGEST_UNCHECKED", PT, '            if written[name] != rec["files_sha256"][name]:', "            if False:", [P]),
    ("P_BANK_RECEIPT_NAME_OK", PT, '        if p.name.endswith((".eavail139.json", ".eavail139-partial")):', "        if False:", [P]),
    ("P_PROTECTED_OUTPUT_UNCHECKED", PT,
     '                if ap == q or ap.startswith(q + "/") or q.startswith(ap + "/"):\n                    raise PatchRefused(f"{p}: an output at',
     '                if False:\n                    raise PatchRefused(f"{p}: an output at', [P]),
    ("P_DOTS_OK", PT, '        if any(c in (".", "..") for c in str(p).split("/")):', "        if False:", [P]),
    ("P_PROTECTED_NO_BESIDE", PT, '                if is_file and ap.startswith(os.path.dirname(q) + "/"):', "                if False:", [P]),
    ("P_PROTECTED_INPUT_UNCHECKED", PT,
     '                if ap == q or ap.startswith(q + "/"):\n                    raise PatchRefused(f"{p}: a ROOT-opened input',
     '                if False:\n                    raise PatchRefused(f"{p}: a ROOT-opened input', [P]),
    ("P_PROTECTED_UNRESOLVED", PT, "    return {os.path.normpath(os.path.abspath(raw)), os.path.realpath(raw)}",
     "    return {os.path.normpath(os.path.abspath(raw))}", [P]),
    ("P_LIST_NORMALIZED", PT, "        out.append(line)\n    if not out:", "        out.append(os.path.normpath(line))\n    if not out:", [P]),
    ("P_LIST_PLAIN_READ", PT, "    text, digest = read_text(path)\n    PROTECTED_LIST",
     '    text, digest = Path(path).read_text(), ""\n    PROTECTED_LIST', [P]),
    ("P_ROOT_INODE_OK", PT, "        if (st.st_dev, st.st_ino) in held:", "        if False:", [P]),
    ("P_PROTECTED_EMPTY_OK", PT, '    if not out:\n        raise PatchRefused("--protected-list is empty',
     '    if False:\n        raise PatchRefused("--protected-list is empty', [P]),
    ("P_NPZ_PROTECTED_SKIPPED", PT, "    refuse_protected(load_protected(a.protected_list), outputs=(out, out_json, partial(out), partial(out_json)),\n                     inputs=a.omnifile)\n",
     "", [P]),
    ("P_DET_PROTECTED_SKIPPED", PT,
     "    refuse_protected(load_protected(a.protected_list), outputs=(out, partial(out)), inputs=(a.omnifile,))\n    t0 = time.time()\n    rec_text",
     "    t0 = time.time()\n    rec_text", [P]),
    ("P_BANK_PROTECTED_SKIPPED", PT,
     "    refuse_protected(load_protected(a.protected_list), outputs=(out, partial(out)), inputs=(a.omnifile,))\n    cv_path",
     "    cv_path", [P]),
    ("P_COPY_PROTECTED_SKIPPED", PT,
     "    refuse_protected(load_protected(a.protected_list), outputs=(dst, rec, partial(dst), partial(rec)))\n", "", [P]),
    ("P_ROOT_SYMLINK_OK", PT,
     '    if not stat_mod.S_ISREG(st.st_mode):\n        raise PatchRefused(f"{omnifile}: the omnifile must be a regular file',
     '    if False:\n        raise PatchRefused(f"{omnifile}: the omnifile must be a regular file', [P]),
    ("P_ROOT_NLINK_OK", PT, '    if st.st_nlink != 1:\n        raise PatchRefused(f"{omnifile}: the omnifile has',
     '    if False:\n        raise PatchRefused(f"{omnifile}: the omnifile has', [P]),
    ("P_ROOT_ZOMBIE_NOT_CLOSED", PT, "            if f:\n                f.Close()", "            if False:\n                f.Close()", [P]),
    ("P_SOURCE_NOT_CLOSED_ON_ERROR", PT, "        yield f\n        ok = True\n    finally:\n        close_source(f, check=ok)",
     "        yield f\n        ok = True\n    except BaseException:\n        raise\n    close_source(f, check=ok)", [P]),
    ("P_CLOSE_SKIPS_BRACKET", PT, "    try:\n        f.Close()\n    finally:\n        _close_bracket(entry)\n    if check:",
     "    f.Close()\n    _close_bracket(entry)\n    if check:", [P]),
    ("P_ROOT_UNBRACKETED", PT, """                raise PatchRefused(f"{entry['path']}: {k} changed during the ROOT read")""",
     "                pass", [P]),
    ("P_ROOT_NOT_RECORDED", PT, "    READS.append(entry)\n    f = None", "    f = None", [P]),
    ("P_PUBLISH_PRECHECK_OFF", PT, "    for staged, _, ident in pairs:\n        _check_ident(staged, ident)",
     "    for staged, _, ident in pairs:\n        pass", [P]),
    ("P_PUBLISH_POSTCHECK_OFF", PT, "            done.append((staged, final))\n            _check_ident(final, ident)",
     "            done.append((staged, final))", [P]),
    ("P_PUBLISH_NO_ROLLBACK", PT, "            try:\n                os.rename(final, staged)", "            try:\n                pass", [P]),
    ("P_ERROR_ON_GUARD_OFF", PT, '            entry["error"] = f"{k} changed during the read"', "            pass", [P]),
    ("P_REPORT_ATIME_OFF", PT, "        report_atime()\n        return 3\n    except OSError", "        return 3\n    except OSError", [P]),
    ("P_STDOUT_ATIME_OFF", PT, '    body = dict(body, atime_changed=[r["path"] for r in READS if r.get("atime_changed")])',
     "    body = dict(body)", [P]),
    ("P_CLOSING_CTIME_DROPPED", PT, 'GUARDED = ("mtime_ns", "ctime_ns", "size", "ino", "dev")',
     'GUARDED = ("mtime_ns", "size", "ino", "dev")', [P]),
    ("P_NPIP_NOT_RECORDED", PT,
     '            "npip_as_read": {"signal": npip_record(sig["npip"]), "truth_denom": npip_record(td["npip"])},\n', "", [P]),
    ("P_PL_OPTIONAL", PT, '    n.add_argument("--protected-list", type=Path, required=True,',
     '    n.add_argument("--protected-list", type=Path, default=None,', [P]),
    ("P_FREE_OPTIONAL", PT, '    b.add_argument("--require-free-bytes", type=int, required=True)',
     '    b.add_argument("--require-free-bytes", type=int, default=None)', [P]),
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
