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
- the size of with_margin's allowance: a stated allowance, not a check (P_BANK_NEED_NO_CV and the *_NEED_ZERO mutants
  test that the need reaches the gate);
- write_new's O_NOFOLLOW: O_CREAT|O_EXCL never follows a symlink at the last component (POSIX), so dropping it is
  equivalent (P_WRITE_NO_EXCL and the planted-symlink tests cover the create);
- list_noatime's O_DIRECTORY: listing a non-directory fd fails anyway (ENOTDIR), so dropping it is equivalent;
- _check_output's directory-inode compare: every file in the directory is compared with its full identity, ctime
  included, and a file moved into a substitute directory changes its ctime, so the compare is defence in depth with
  no outcome a test can separate;
- verify_published's lstat before its open: the fstat after the open refuses the same substitute; the lstat only
  keeps a foreign file from being opened at all, which shows only in that file's atime;
- copy_noatime's READS-entry path check: READS[-1] is always the read just made, so the check cannot fail.
(Run 4's "not mutated" entry for patch_detector's per-copy digest check was withdrawn after read 1; run 5's entries for
the rename order, the npz digest and the bank cv.npz term after read 2; and run 7's entries for the closing mtime key
and the open-time size key after read 3, which isolate each with a stubbed lstat. Read 3 found that R2-O's rename-order,
allow_pickle and dtype mutants had not been added: P_RENAME_ORDER, P_PICKLE_ALLOWED and P_SAME_NO_DTYPE are.)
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
    ('P_BANK_BUILDS_IN_PLACE', PT, '    work = partial(out)\n    fence_outputs(out, work)',
     '    work = out\n    fence_outputs(out, work)', [P]),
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
    ('P_COPY_NO_REHASH', PT, '        if want is not None and digest != want:',
     '        if False:', [P]),
    ("P_COPY_NOT_EXCL", PT, "os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW", "os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW", [P]),
    ('P_COPY_INODE_UNCHECKED', PT, '    is_my_file(path, ident)\n    return h.hexdigest(), ident',
     '    return h.hexdigest(), ident', [P]),
    ('P_IS_MY_FILE_NO_NLINK', PT, '    if _ident(st)[:n] != tuple(ident)[:n] or st.st_nlink != 1 or not stat_mod.S_ISREG(st.st_mode):',
     '    if _ident(st)[:n] != tuple(ident)[:n] or not stat_mod.S_ISREG(st.st_mode):', [P]),
    ('P_IDENT_INODE_ONLY', PT, '    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)',
     '    return (st.st_dev, st.st_ino)', [P]),
    ('P_COPY_REHASH_BY_PATH', PT, '    os.lseek(fd, 0, os.SEEK_SET)\n    h, n = hashlib.sha256(), 0\n    while True:\n        b = os.read(fd, 1 << 24)',
     '    h, n = hashlib.sha256(), 0\n    rh = open(path, "rb")\n    while True:\n        b = rh.read(1 << 24)', [P]),
    ('P_COPY_FAIL_LEAVES_DST', PT, '            os.unlink(path)\n',
     '            pass\n', [P]),
    ('P_DET_LINKS', PT, '            members[name] = copy_noatime(src / name, work / name, expected_size=listed[name])',
     '            os.link(src / name, work / name); members[name] = (sha256_own(work / name), _ident(os.lstat(work / name)))', [P]),
    ('P_BANK_LINKS', PT, '        members[p.name] = copy_noatime(p, work / p.name, expected_size=listed[p.name])',
     '        os.link(p, work / p.name); members[p.name] = (sha256_own(work / p.name), _ident(os.lstat(work / p.name)))', [P]),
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
    ('P_DET_FREE_SKIPPED', PT, '    require_free(out.parent, need, a.require_free_bytes)\n    fence_outputs(out, work)',
     '    fence_outputs(out, work)', [P]),
    ('P_DET_NEED_ZERO', PT, '    require_free(out.parent, need, a.require_free_bytes)\n    fence_outputs(out, work)',
     '    require_free(out.parent, 0, a.require_free_bytes)\n    fence_outputs(out, work)', [P]),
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
    ("P_DET_NPZ_REHASHED", PT, "npz_sha256=npz_v2_sha,", "npz_sha256=sha256(a.npz_v2),", [P]),
    ('P_DIRFILES_UNCHECKED', PT, '    if names != sorted(members):',
     '    if False:', [P]),
    ('P_DET_COPY_DIGEST_UNCHECKED', PT, '            if members[name][0] != rec["files_sha256"][name]:',
     '            if False:', [P]),
    ("P_BANK_RECEIPT_NAME_OK", PT, '        if p.name.endswith((".eavail139.json", ".eavail139-partial")):', "        if False:", [P]),
    ('P_PROTECTED_OUTPUT_UNCHECKED', PT, '                if _under(ap, q) or _under(q, ap):\n                    raise PatchRefused(f"{p}: an output at',
     '                if False:\n                    raise PatchRefused(f"{p}: an output at', [P]),
    ('P_DOTS_OK', PT, '    if any(c in (".", "..") for c in str(p).split("/")):',
     '    if False:', [P]),
    ('P_PROTECTED_NO_BESIDE', PT, '                if is_file and _under(ap, os.path.dirname(q)):',
     '                if False:', [P]),
    ('P_PROTECTED_INPUT_UNCHECKED', PT, '            if _under(ap, q):\n                raise PatchRefused(f"{p}: a ROOT-opened input',
     '            if False:\n                raise PatchRefused(f"{p}: a ROOT-opened input', [P]),
    ("P_PROTECTED_UNRESOLVED", PT, "    return {os.path.normpath(os.path.abspath(raw)), os.path.realpath(raw)}",
     "    return {os.path.normpath(os.path.abspath(raw))}", [P]),
    ("P_LIST_NORMALIZED", PT, "        out.append(line)\n    if not out:", "        out.append(os.path.normpath(line))\n    if not out:", [P]),
    ("P_LIST_PLAIN_READ", PT, "    text, digest = read_text(path)\n    PROTECTED_LIST",
     '    text, digest = Path(path).read_text(), ""\n    PROTECTED_LIST', [P]),
    ('P_ROOT_INODE_OK', PT, '    if inode is not None and tuple(inode) in held:',
     '    if False:', [P]),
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
    ('P_CLOSE_SKIPS_BRACKET', PT, '    finally:\n        _close_bracket(entry)\n    if check:',
     '    if check:', [P]),
    ("P_ROOT_UNBRACKETED", PT, """                raise PatchRefused(f"{entry['path']}: {k} changed during the ROOT read")""",
     "                pass", [P]),
    ("P_ROOT_NOT_RECORDED", PT, "    READS.append(entry)\n    f = None", "    f = None", [P]),
    ('P_PUBLISH_PRECHECK_OFF', PT, '    for staged, _, ident, want in pairs:\n        _check_output(staged, ident, want, after=False)',
     '    for staged, _, ident, want in pairs:\n        pass', [P]),
    ('P_PUBLISH_POSTCHECK_OFF', PT, '        for _, final, ident, want in pairs:\n            _check_output(final, ident, want, after=True)',
     '        for _, final, ident, want in pairs:\n            pass', [P]),
    ('P_PUBLISH_NO_ROLLBACK', PT, '        try:\n            os.rename(final, staged)',
     '        try:\n            pass', [P]),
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
    ('P_COPY_REFUSAL_LEAVES_PARTIAL', PT, '        _unlink_mine(partial(dst), ident)\n',
     '', [P]),
    # ---- read 3's fixes (R3-A to R3-N) and read 2's three missing mutants (R2-O)
    ('P_FENCE_INPUT_AT_OPEN_OFF', PT, '    fence_input(omnifile, (st.st_dev, st.st_ino))',
     '    pass', [P]),
    ('P_HELD_NOT_KEPT', PT, '    _fence_input(p, inode, rules, held | _FENCE.get("held", set()))',
     '    _fence_input(p, inode, rules, held)', [P]),
    ('P_ROOT_LSTAT_PAIR_OFF', PT, '    if (st.st_dev, st.st_ino) != (before["dev"], before["ino"]):',
     '    if False:', [P]),
    ('P_FENCE_REQUIRED_OFF', PT, '    if "protected" not in _FENCE:\n        raise PatchRefused("no protected list',
     '    if "protected" not in _FENCE:\n        return []\n        raise PatchRefused("no protected list', [P]),
    ('P_FENCE_NPZ_OFF', PT, '    fence_outputs(out, out_json, partial(out), partial(out_json))   # again',
     '    pass   # again', [P]),
    ('P_FENCE_DET_OFF', PT, '    fence_outputs(out, work)                                     # again, just before the mkdir (R3-B)\n    work.mkdir(parents=True)\n    work_ident = dir_ident(work)\n    written,',
     '    work.mkdir(parents=True)\n    work_ident = dir_ident(work)\n    written,', [P]),
    ('P_FENCE_BANK_OFF', PT, '    fence_outputs(out, work)                                     # again, just before the mkdir (R3-B)\n    work.mkdir(parents=True)\n    work_ident = dir_ident(work)\n    members =',
     '    work.mkdir(parents=True)\n    work_ident = dir_ident(work)\n    members =', [P]),
    ('P_PUBLISH_FENCE_OFF', PT, '    fence_outputs(*[x for staged, final, _, _ in pairs for x in (staged, final)])',
     '    pass', [P]),
    ('P_IDENT_NO_CTIME', PT, '    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)',
     '    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)', [P]),
    ('P_REHASH_IDENT_AFTER', PT, '    if _ident(os.fstat(fd)) != ident or n != st.st_size:\n        raise PatchRefused(f"{path} changed while it was re-hashed")',
     '    st = os.fstat(fd); ident = _ident(st)', [P]),
    ('P_POST_NO_REHASH', PT, '    if h.hexdigest() != digest:\n        raise PatchRefused(f"{path}: the published bytes',
     '    if False:\n        raise PatchRefused(f"{path}: the published bytes', [P]),
    ('P_WRITE_NO_EXCL', PT, '    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)',
     '    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o644)', [P]),
    ('P_WRITE_CLOSE_RAISE_KEEPS', PT, '        except BaseException:\n            ok = False\n            raise',
     '        except BaseException:\n            raise', [P]),
    ('P_CLEANUP_WITHOUT_BASE', PT, '            if not ok and base is not None:\n                _unlink_mine(path, base)',
     '            if not ok:\n                _unlink_mine(path, base if base is not None else (os.lstat(path).st_dev, os.lstat(path).st_ino))', [P]),
    ('P_RECEIPT_BY_PATH', PT, '    return write_new(out_json, _writer(lambda fh: fh.write(data)))',
     '    Path(out_json).write_bytes(data)\n    return sha256_own(out_json), _ident(os.lstat(out_json))', [P]),
    ('P_NPZ_SAVEZ_BY_PATH', PT, '    out_sha, out_ident = write_new(partial(out), _writer(lambda fh: np.savez_compressed(fh, **arrays)))',
     '    with open(partial(out), "wb") as fh:\n        np.savez_compressed(fh, **arrays)\n    out_sha, out_ident = sha256_own(partial(out)), _ident(os.lstat(partial(out)))', [P]),
    ('P_DET_NPSAVE_BY_PATH', PT, '            members[name] = write_new(work / name, _writer(lambda fh, arr=arr: np.save(fh, arr)))',
     '            np.save(work / name, arr); members[name] = (sha256_own(work / name), _ident(os.lstat(work / name)))', [P]),
    ('P_DET_JSON_BY_PATH', PT, '    members["detector-dump.json"] = write_new(work / "detector-dump.json", _writer(lambda fh: fh.write(data)))',
     '    (work / "detector-dump.json").write_bytes(data)\n    members["detector-dump.json"] = (sha256_own(work / "detector-dump.json"), _ident(os.lstat(work / "detector-dump.json")))', [P]),
    ('P_BANK_SAVEZ_BY_PATH', PT, '    members = {"cv.npz": write_new(work / "cv.npz", _writer(lambda fh: np.savez(fh, **arrays)))}',
     '    np.savez(work / "cv.npz", **arrays)\n    members = {"cv.npz": (sha256_own(work / "cv.npz"), _ident(os.lstat(work / "cv.npz")))}', [P]),
    ('P_DET_EXPECTED_SIZE_OFF', PT, '            members[name] = copy_noatime(src / name, work / name, expected_size=listed[name])',
     '            members[name] = copy_noatime(src / name, work / name)', [P]),
    ('P_BANK_EXPECTED_SIZE_OFF', PT, '        members[p.name] = copy_noatime(p, work / p.name, expected_size=listed[p.name])',
     '        members[p.name] = copy_noatime(p, work / p.name)', [P]),
    ('P_COPY_EXPECTED_SIZE_IGNORED', PT, '        if expected_size is not None and (entry["path"] != str(src) or entry["before"]["size"] != expected_size):',
     '        if False:', [P]),
    ('P_ISFILE_NO_LINK', PT, '    return stat_mod.S_ISREG(m) or stat_mod.S_ISLNK(m)',
     '    return stat_mod.S_ISREG(m)', [P]),
    ('P_RULES_RAW_CLASS', PT, '            rules.append((qf, _is_file(qf)))',
     '            rules.append((qf, _is_file(q)))', [P]),
    ('P_HELD_NO_STAT', PT, '        for get in (os.lstat, os.stat):',
     '        for get in (os.lstat,):', [P]),
    ('P_UNDER_ROOT', PT, '    return a == q or a.startswith(q if q.endswith("/") else q + "/")',
     '    return a == q or a.startswith(q + "/")', [P]),
    ('P_ROLLBACK_CLOBBERS', PT, '        if os.path.lexists(staged):\n            left.append',
     '        if False:\n            left.append', [P]),
    ('P_ROLLBACK_SILENT', PT, '        if left:\n            raise PatchRefused(f"{e}; AND the rollback',
     '        if False:\n            raise PatchRefused(f"{e}; AND the rollback', [P]),
    ('P_OPEN_CLOSE_MASKS', PT, '        except BaseException as ce:      # the first error is the one raised (read 3, R3-H)\n            entry["close_error"] = f"{type(ce).__name__}: {ce}"\n',
     '', [P]),
    ('P_CLOSE_SOURCE_MASKS', PT, '        if check:\n            raise\n        entry["close_error"]',
     '        raise\n        entry["close_error"]', [P]),
    ('P_ANY_EXIT_ATIME_OFF', PT, '    except BaseException:\n        report_atime()                              # every exit',
     '    except BaseException:\n        pass                                        # every exit', [P]),
    ('P_MAIN_NO_DOTS', PT, '            if getattr(a, k, None) is not None:\n                _no_dots(getattr(a, k))',
     '            if False:\n                _no_dots(getattr(a, k))', [P]),
    ('P_CLI_DST_PATH', PT, '    k.add_argument("--dst", required=True)',
     '    k.add_argument("--dst", type=Path, required=True)', [P]),
    ('P_LIST_PLAIN', PT, '    entries = [src / n for n in list_noatime(src)]',
     '    entries = [src / n for n in sorted(os.listdir(src))]', [P]),
    ('P_LIST_FLAGS_PLAIN', PT, '            fd = os.open(path, noatime_flags() | os.O_DIRECTORY)',
     '            fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)', [P]),
    ('P_LIST_EPERM_RAW', PT, '        except PermissionError as e:\n            raise PatchRefused(f"{path}: the O_NOATIME directory',
     '        except ValueError as e:\n            raise PatchRefused(f"{path}: the O_NOATIME directory', [P]),
    ('P_LIST_GUARD_OFF', PT, '        if before[k] != entry["after"].get(k):\n            entry["error"] = f"{k} changed during the listing"',
     '        if False:\n            entry["error"] = f"{k} changed during the listing"', [P]),
    ('P_PUBLISH_EXISTS_OFF', PT, '    refuse_existing(*[final for _, final, _, _ in pairs])',
     '    pass', [P]),
    ('P_RENAME_ORDER', PT, '        for staged, final, _, _ in pairs:\n            os.rename(staged, final)',
     '        for staged, final, _, _ in reversed(pairs):\n            os.rename(staged, final)', [P]),
    ('P_DIR_CHILD_LOOP_OFF', PT, '    for n, (digest, ident) in members.items():',
     '    for n, (digest, ident) in []:', [P]),
    ('P_PICKLE_ALLOWED', PT, '    return np.load(buf, allow_pickle=False), digest',
     '    return np.load(buf, allow_pickle=True), digest', [P]),
    ('P_SAME_NO_DTYPE', PT, '    if got.dtype != ref.dtype:\n        raise CNullRefused(f"C-NULL {name}: dtype',
     '    if False:\n        raise CNullRefused(f"C-NULL {name}: dtype', [P]),
    ('P_OSERROR_ATIME_OFF', PT, '              f"*.eavail139-partial name): {e}", file=sys.stderr)\n        report_atime()\n        return 3',
     '              f"*.eavail139-partial name): {e}", file=sys.stderr)\n        return 3', [P]),
    ('P_SHORT_READ_ERROR_OFF', PT, '        entry["error"] = f"read {n} bytes of {before[\'size\']}"',
     '        pass', [P]),
    ('P_OPEN_SIZE_KEY', PT, '            if (s0.st_ino, s0.st_dev, s0.st_size, s0.st_mtime_ns, s0.st_ctime_ns) != tuple(\n                    before[k] for k in ("ino", "dev", "size", "mtime_ns", "ctime_ns")):',
     '            if (s0.st_ino, s0.st_dev, s0.st_mtime_ns, s0.st_ctime_ns) != tuple(\n                    before[k] for k in ("ino", "dev", "mtime_ns", "ctime_ns")):', [P]),
    ('P_CLOSING_MTIME_KEY', PT, 'GUARDED = ("mtime_ns", "ctime_ns", "size", "ino", "dev")',
     'GUARDED = ("ctime_ns", "size", "ino", "dev")', [P]),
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
