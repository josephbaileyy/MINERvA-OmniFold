#!/usr/bin/env python3
"""EAVAIL139 mutation campaign (run 3 added six mutants for Grok read 1's fixes; run 4 added Part 2's: the O_NOATIME
read guard, copies instead of links, the source fallback, the free-space gate and copy mode; run 5 adds Part 2 read
1's fixes: ctime and the fd re-check, the same-fd copy re-hash, typed C-NULL, path rules, the protected list, the ROOT
read bracket, the npip record and the detector's receipt rules; run 7 adds read 2's: the denominator digest bound to
the receipt, the guarded list read, raw-form resolution, no '.'/'..' outputs, the ROOT one-link and inode checks, the
detector's exact file set, publish (identity before and after, rollback), sizes at copy time, ROOT cleanup on every
path, and atime reported on stdout and on refusals; run 8 adds read 3's; run 9 adds read 4's). Each mutant is one exact
edit to one file, run against the tests named for it.

What counts as a kill (the director, read 4): the mutant's named test files must have a case that FAILS (pytest's
junit record: a <failure>, not a collection or setup <error>), and nothing may show that the mutant itself is broken:
- before any test runs, pyflakes on the mutated file must find no undefined name that the unmutated file lacks
  (run 8's P_COPY_ONE_LINKS called a removed helper and died by NameError, which was counted as a kill);
- the output must name no NameError, UnboundLocalError, ImportError, ModuleNotFoundError, SyntaxError,
  IndentationError or "AttributeError: module" (a mutant that breaks before its guard runs tests nothing);
- KILL_RULE is "failure" (the director's ruling on read 4): a failing case of any exception type counts, outside the
  broken-mutant class above; its type is recorded from the junit message for every kill. ("assert" would count only
  AssertionError; converting tests to explicit assertions is on the follow-up list.)
A mutant that fails these is INVALID: it is never counted as killed. --self-test checks these rules.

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
- list_noatime's O_DIRECTORY and O_NONBLOCK: each alone is equivalent while the other is there. With O_NONBLOCK a
  FIFO at the path opens without blocking and listing it fails (ENOTDIR). With O_DIRECTORY the open of a FIFO fails
  at once. (Dropping both could block on a FIFO; read 4, codex.)
- verify_published's O_NONBLOCK: its lstat before the open refuses a FIFO first. That lstat has its own mutant,
  P_VERIFY_LSTAT_FIRST_OFF; read 4 corrected the old reason given for it.
- _check_output's directory-inode compare (read 4, Grok, corrected): it CAN be separated, by a stubbed lstat that
  changes only the directory's inode. No test does that yet. It is on the follow-up list, because it is code read 4
  did not change. Every file in the directory is still compared with its full identity, ctime included.
- copy_noatime's READS-entry path check: READS[-1] is always the read just made, so the check cannot fail.
(Run 4's "not mutated" entry for patch_detector's per-copy digest check was withdrawn after read 1; run 5's entries for
the rename order, the npz digest and the bank cv.npz term after read 2; and run 7's entries for the closing mtime key
and the open-time size key after read 3, which isolate each with a stubbed lstat. Read 3 found that R2-O's rename-order,
allow_pickle and dtype mutants had not been added: P_RENAME_ORDER, P_PICKLE_ALLOWED and P_SAME_NO_DTYPE are.)
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

KILL_RULE = "failure"   # the director, read 4: exclude a BROKEN mutant, not a detection by another exception
BROKEN = re.compile(r"\b(NameError|UnboundLocalError|ImportError|ModuleNotFoundError|SyntaxError|IndentationError)\b"
                    r"|AttributeError: module ")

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
    ('P_LOAD_NPZ_PLAIN', PT, '    digest = read_noatime(path, sink=buf.write)\n    want = PINS.get(_pin_key(path))',
     '    digest = sha256_own(path)\n    return np.load(path, allow_pickle=True), digest\n    want = PINS.get(_pin_key(path))', [P]),
    # ---- copies, never links
    ('P_COPY_NO_REHASH', PT, '        if want is not None and digest != want:',
     '        if False:', [P]),
    ("P_COPY_NOT_EXCL", PT, "os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW", "os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW", [P]),
    ('P_COPY_INODE_UNCHECKED', PT, '    is_my_file(path, ident)\n    return h.hexdigest(), ident',
     '    return h.hexdigest(), ident', [P]),
    ('P_IS_MY_FILE_NO_NLINK', PT, '    n = 4 if renamed else 5\n    if _ident(st)[:n] != tuple(ident)[:n] or st.st_nlink != 1 or not stat_mod.S_ISREG(st.st_mode):',
     '    n = 4 if renamed else 5\n    if _ident(st)[:n] != tuple(ident)[:n] or not stat_mod.S_ISREG(st.st_mode):', [P]),
    ('P_IDENT_INODE_ONLY', PT, '    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)',
     '    return (st.st_dev, st.st_ino)', [P]),
    ('P_COPY_REHASH_BY_PATH', PT, '    os.lseek(fd, 0, os.SEEK_SET)\n    h, n = hashlib.sha256(), 0\n    while True:\n        b = os.read(fd, 1 << 24)',
     '    h, n = hashlib.sha256(), 0\n    rh = open(path, "rb")\n    while True:\n        b = rh.read(1 << 24)', [P]),
    ('P_COPY_FAIL_LEAVES_DST', PT, '    try:\n        os.unlink(path)\n    except OSError as e:',
     '    try:\n        pass\n    except OSError as e:', [P]),
    ('P_DET_LINKS', PT, '            members[name] = copy_noatime(src / name, work / name, expected_size=listed[name])',
     '            os.link(src / name, work / name); members[name] = (hashlib.sha256((work / name).read_bytes()).hexdigest(), _ident(os.lstat(work / name)))', [P]),
    ('P_BANK_LINKS', PT, '        members[p.name] = copy_noatime(p, work / p.name, expected_size=listed[p.name])',
     '        os.link(p, work / p.name); members[p.name] = (hashlib.sha256((work / p.name).read_bytes()).hexdigest(), _ident(os.lstat(work / p.name)))', [P]),
    ('P_COPY_ONE_LINKS', PT, '    digest, ident = copy_noatime(a.src, partial(dst))',
     '    os.link(a.src, partial(dst)); digest = hashlib.sha256(Path(partial(dst)).read_bytes()).hexdigest(); ident = _ident(os.lstat(partial(dst)))', [P]),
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
    ('P_SOURCE_NOT_CLOSED_ON_ERROR', PT, '        raise\n    finally:\n        close_source(f, check=ok)',
     '        raise\n    close_source(f, check=ok)', [P]),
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
    ("P_REPORT_ATIME_OFF", PT, "        report_atime()\n        return 3, None\n    except OSError",
     "        return 3, None\n    except OSError", [P]),                     # P rev 2: _main returns (rc, line)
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
    ('P_HELD_NOT_KEPT', PT, '    _fence_input(p, inode, rules, held | _FENCE.get("held", set()), dirs | _FENCE.get("dirs", set()))',
     '    _fence_input(p, inode, rules, held, dirs | _FENCE.get("dirs", set()))', [P]),
    ('P_ROOT_LSTAT_PAIR_OFF', PT, '    if _fd_state(st) != tuple(before[k] for k in ("ino", "dev", "size", "mtime_ns", "ctime_ns")):\n        raise PatchRefused(f"{omnifile}: changed between its lstats")',
     '    if False:\n        raise PatchRefused(f"{omnifile}: changed between its lstats")', [P]),
    ('P_FENCE_REQUIRED_OFF', PT, '    if "protected" not in _FENCE:\n        raise PatchRefused("no protected list',
     '    if "protected" not in _FENCE:\n        return []\n        raise PatchRefused("no protected list', [P]),
    ('P_FENCE_NPZ_OFF', PT, '    fence_outputs(out, out_json, partial(out), partial(out_json))   # again',
     '    pass   # again', [P]),
    ('P_FENCE_DET_OFF', PT, '    fence_outputs(out, work)                                     # again, just before the mkdir (R3-B)\n    work.mkdir(parents=True)\n    work_ident = dir_ident(work)\n    written,',
     '    work.mkdir(parents=True)\n    work_ident = dir_ident(work)\n    written,', [P]),
    ('P_FENCE_BANK_OFF', PT, '    fence_outputs(out, work)                                     # again, just before the mkdir (R3-B)\n    work.mkdir(parents=True)\n    work_ident = dir_ident(work)\n    members =',
     '    work.mkdir(parents=True)\n    work_ident = dir_ident(work)\n    members =', [P]),
    ('P_FENCE_COPY_OFF', PT, '    fence_outputs(dst, rec, partial(dst), partial(rec))          # again, just before the writes (R3-B)\n    dst.parent.mkdir(parents=True, exist_ok=True)',
     '    pass          # again, just before the writes (R3-B)\n    dst.parent.mkdir(parents=True, exist_ok=True)', [P]),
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
    ('P_WRITE_CLOSE_RAISE_KEEPS', PT, '    try:\n        os.close(fd)\n    except BaseException as e:\n        left = _remove_new(path, base)',
     "    try:\n        os.close(fd)\n    except BaseException as e:\n        left = ''", [P]),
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
    ('P_ISFILE_NO_LINK', PT, '    return st is not None and (stat_mod.S_ISREG(st.st_mode) or stat_mod.S_ISLNK(st.st_mode))',
     '    return st is not None and stat_mod.S_ISREG(st.st_mode)', [P]),
    ('P_RULES_RAW_CLASS', PT, '            is_file = _is_file(qf)',
     '            is_file = _is_file(q)', [P]),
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
    ('P_CLOSE_SOURCE_MASKS', PT, '        if check:\n            entry.setdefault("error", f"Close() raised {type(e).__name__}: {e}")\n            raise\n        entry["close_error"]',
     '        entry.setdefault("error", f"Close() raised {type(e).__name__}: {e}")\n        raise\n        entry["close_error"]', [P]),
    ('P_ANY_EXIT_ATIME_OFF', PT, '    except BaseException:\n        report_atime()                              # every exit',
     '    except BaseException:\n        pass                                        # every exit', [P]),
    ('P_MAIN_NO_DOTS', PT, '            if getattr(a, k, None) is not None:\n                _no_dots(getattr(a, k))',
     '            if False:\n                _no_dots(getattr(a, k))', [P]),
    ('P_CLI_DST_PATH', PT, '    k.add_argument("--dst", required=True)',
     '    k.add_argument("--dst", type=Path, required=True)', [P]),
    ('P_LIST_PLAIN', PT, '    entries = [src / n for n in list_noatime(src)]',
     '    entries = [src / n for n in sorted(os.listdir(src))]', [P]),
    ('P_LIST_FLAGS_PLAIN', PT, '            fd = os.open(path, noatime_flags() | os.O_DIRECTORY | os.O_NONBLOCK)',
     '            fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NONBLOCK)', [P]),
    ('P_LIST_EPERM_RAW', PT, '        except PermissionError as e:\n            raise PatchRefused(f"{path}: the O_NOATIME directory',
     '        except ValueError as e:\n            raise PatchRefused(f"{path}: the O_NOATIME directory', [P]),
    ('P_LIST_GUARD_OFF', PT, '        if before[k] != entry["after"].get(k):\n            entry["error"] = f"{k} changed during the listing"',
     '        if False:\n            entry["error"] = f"{k} changed during the listing"', [P]),
    ('P_PUBLISH_EXISTS_OFF', PT, '    refuse_existing(*[final for _, final, _, _ in pairs])',
     '    pass', [P]),
    ('P_RENAME_ORDER', PT, '        for staged, final, _, _ in pairs:\n            done.append((staged, final))',
     '        for staged, final, _, _ in reversed(pairs):\n            done.append((staged, final))', [P]),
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
    # ---- read 4's fixes (the director's rulings, R4-1 to R4-14)
    ('P_INODE_FENCE_OUT_OFF', PT, '            if ino in dirs or ino in parents:\n                raise PatchRefused(f"{p}: an output inside',
     '            if False:\n                raise PatchRefused(f"{p}: an output inside', [P]),
    ('P_INODE_PARENTS_OFF', PT, '            if ino in dirs or ino in parents:',
     '            if ino in dirs:', [P]),
    ('P_INODE_FENCE_IN_OFF', PT, '        if ino in dirs:\n            raise PatchRefused(f"{p}: a ROOT-opened input inside',
     '        if False:\n            raise PatchRefused(f"{p}: a ROOT-opened input inside', [P]),
    ('P_INODE_DIRS_NOT_KEPT', PT, '    _fence_input(p, inode, rules, held | _FENCE.get("held", set()), dirs | _FENCE.get("dirs", set()))',
     '    _fence_input(p, inode, rules, held | _FENCE.get("held", set()), dirs)', [P]),
    ('P_STAT_ERRORS_ABSENT', PT, '        if e.errno in (errno.ENOENT, errno.ENOTDIR):\n            return None\n        raise PatchRefused',
     '        return None\n        raise PatchRefused', [P]),
    ('P_LIST_OPEN_FSTAT_OFF', PT, '                raise PatchRefused(f"{path}: the directory changed between its lstat and its open")',
     '                pass', [P]),
    ('P_LIST_FD_AFTER_OFF', PT, '            if _fd_state(s1) != _fd_state(s0):',
     '            if False:', [P]),
    ('P_ROOT_LSTAT_PAIR_PARTIAL', PT, '    if _fd_state(st) != tuple(before[k] for k in ("ino", "dev", "size", "mtime_ns", "ctime_ns")):\n        raise PatchRefused(f"{omnifile}: changed between its lstats")',
     '    if (st.st_dev, st.st_ino) != (before["dev"], before["ino"]):\n        raise PatchRefused(f"{omnifile}: changed between its lstats")', [P]),
    ('P_OWN_FOLLOWS', PT, '    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NOATIME", 0))\n    try:\n        st = os.fstat(fd)\n        if not stat_mod.S_ISREG',
     '    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOATIME", 0))\n    try:\n        st = os.fstat(fd)\n        if not stat_mod.S_ISREG', [P]),
    ('P_OWN_NLINK_OFF', PT, '        if not stat_mod.S_ISREG(st.st_mode) or st.st_nlink != 1:\n            raise PatchRefused(f"{path}: this tool\'s own code',
     '        if False:\n            raise PatchRefused(f"{path}: this tool\'s own code', [P]),
    ('P_PIN_OFF', PT, '    if digest != want:\n        raise PatchRefused(f"{path}: sha256 {digest} is not its pin',
     '    if False:\n        raise PatchRefused(f"{path}: sha256 {digest} is not its pin', [P]),
    ('P_PIN_MISSING_OK', PT, '    if want is None:\n        raise PatchRefused(f"{path}: no --pins entry',
     '    if False:\n        raise PatchRefused(f"{path}: no --pins entry', [P]),
    ('P_PIN_AFTER_LOAD', PT, '    want = PINS.get(_pin_key(path))',
     '    buf.seek(0); np.load(buf, allow_pickle=True)\n    want = PINS.get(_pin_key(path))', [P]),
    ('P_PINS_FORMAT_OFF', PT, '        if not _is_sha(v):\n            raise PatchRefused',
     '        if False:\n            raise PatchRefused', [P]),
    ('P_PINS_NOT_REQUIRED', PT, '    n.add_argument("--pins", required=True,',
     '    n.add_argument("--pins", required=False,', [P]),
    ('P_VERIFY_FD_NO_CTIME', PT, '        n = 4 if renamed else 5                      # the full identity',
     '        n = 4                      # the full identity', [P]),
    ('P_VERIFY_FSTAT_BEFORE_OFF', PT, '        if _ident(st)[:n] != tuple(ident)[:n] or st.st_nlink != 1 or not stat_mod.S_ISREG(st.st_mode):\n            raise PatchRefused(f"{path} is no longer the one file this copy wrote")\n        h = hashlib.sha256()',
     '        if False:\n            raise PatchRefused(f"{path} is no longer the one file this copy wrote")\n        h = hashlib.sha256()', [P]),
    ('P_VERIFY_FSTAT_AFTER_OFF', PT, '        if _ident(os.fstat(fd)) != _ident(st):\n            raise PatchRefused(f"{path} changed while it was verified")',
     '        if False:\n            raise PatchRefused(f"{path} changed while it was verified")', [P]),
    ('P_VERIFY_LSTAT_FIRST_OFF', PT, '    is_my_file(path, ident, renamed=renamed)\n    fd = os.open',
     '    fd = os.open', [P]),
    ('P_PUBLISH_RECORD_AFTER', PT, '            done.append((staged, final))             # recorded before the rename: an interrupt after it (R4-8)\n            os.rename(staged, final)',
     '            os.rename(staged, final)\n            done.append((staged, final))', [P]),
    ('P_ROLLBACK_UNRENAMED', PT, '        if not os.path.lexists(final):              # this rename never happened (or failed)\n            continue\n',
     '', [P]),
    ('P_SOURCE_ERROR_UNRECORDED', PT, '        _OPEN_SOURCES[id(f)][1].setdefault("error", f"{type(e).__name__}: {e}")   # the reader',
     '        pass   # the reader', [P]),
    ('P_WRITE_NEW_FENCE_OFF', PT, '    fence_outputs(path)\n    fd = os.open(path, os.O_RDWR',
     '    fd = os.open(path, os.O_RDWR', [P]),
    ('P_PUBLISH_FENCE_UNNAMED', PT, '        raise LeftUnderProtected(f"{e}; nothing was published; the staged outputs were left in place: {left}",',
     '        raise LeftUnderProtected(f"{e}",', [P]),
    ('P_REMOVE_NEW_ANY_INODE', PT, '    if (st.st_dev, st.st_ino) != tuple(base)[:2]:\n        return f"the staged name {path} now holds another file',
     '    if False:\n        return f"the staged name {path} now holds another file', [P]),
    ('P_REMOVE_NEW_SILENT', PT, '    except OSError as e:\n        return f"the staged {path} was left in place ({e})"\n    return ""',
     '    except OSError as e:\n        return ""\n    return ""', [P]),
    ('P_FSTAT_FAIL_UNLINKS', PT, '        _close_quietly(fd)\n        raise PatchRefused(f"{path}: its new fd could not be identified',
     '        _close_quietly(fd); os.unlink(path)\n        raise PatchRefused(f"{path}: its new fd could not be identified', [P]),
    ('P_TRAILING_SLASH_OK', PT, '                if k != "out_dir" and getattr(a, k).endswith("/"):',
     '                if False:', [P]),
    # ---- run-time pins and the left-in-place exit (the director's rulings on read 4)
    ('P_PINS_PATH_OFF', PT, '        if not (isinstance(k, str) and k.startswith("/")):\n            raise PatchRefused(f"--pins {path}: {k!r} is not an absolute path")',
     '        if False:\n            raise PatchRefused(f"--pins {path}: {k!r} is not an absolute path")', [P]),
    ('P_PIN_RECEIPT_PLAIN_READ', PT, '            rtext, rsha = read_text(v["receipt"])',
     '            rtext, rsha = Path(v["receipt"]).read_text(), "0" * 64', [P]),
    ('P_PIN_RECEIPT_OUT_UNCHECKED', PT, '                    and isinstance(rec.get("out"), str) and _pin_key(rec["out"]) == _pin_key(k)',
     '                    and isinstance(rec.get("out"), str)', [P]),
    ('P_PIN_RECEIPT_MODE_UNCHECKED', PT, '        if not (isinstance(rec, dict) and rec.get("schema") == SCHEMA and rec.get("mode") == "npz"',
     '        if not (isinstance(rec, dict) and rec.get("schema") == SCHEMA', [P]),
    ('P_OUT_SHA_BY_PATH', PT, '"out": str(out), "out_sha256": out_sha,',
     '"out": str(out), "out_sha256": sha256_own(partial(out)),', [P]),
    ('P_LEFT_RC_GENERIC', PT, '        report_atime()\n        return 5',
     '        report_atime()\n        return 3', [P]),
    ('P_LEFT_UNNAMED', PT, '        for x in e.left:\n            print(f"[LEFT-IN-PLACE] {x}", file=sys.stderr)',
     '        for x in []:\n            print(f"[LEFT-IN-PLACE] {x}", file=sys.stderr)', [P]),
    ('P_LEFT_NOT_ROUTED', PT, '        print("[COV2D] a possible condition-(b) event',
     '        print("[NOTE] a possible event', [P]),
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
    # ---- P rev 2 (job 62727334's b5/mp1 STOPs): stdout carries only the one JSON object (TestStdoutGuard, and the
    # real collector's [INFO] line in test_p_rev2_npz_current_stdout_is_one_json_object)
    ("P_REV2_NO_FD_REDIRECT", PT, "        os.dup2(2, 1)\n", "        pass\n", [P]),
    ("P_REV2_NO_PY_REDIRECT", PT, "        with contextlib.redirect_stdout(sys.stderr):\n            yield\n",
     "        with contextlib.nullcontext():\n            yield\n", [P]),
    ("P_REV2_NO_FFLUSH", PT, "            _libc_fflush()\n", "            pass\n", [P]),
    ("P_REV2_NO_RESTORE", PT, "            os.dup2(saved, 1)\n", "            pass\n", [P]),
    ("P_REV2_DUNDER_FLUSH_OFF", PT, "            for s in (entry, sys.__stdout__):\n", "            for s in (entry,):\n", [P]),
    ("P_REV2_LINE_DROPPED", PT, "        print(line)                                 # the one stdout line",
     "        pass                                        # the one stdout line", [P]),
]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def undefined_names(src: str, filename: str) -> set[str]:
    """pyflakes' undefined names in ``src`` (a SyntaxError is reported as the name "<SyntaxError>")."""
    from pyflakes import checker, messages
    try:
        tree = ast.parse(src, filename)
    except SyntaxError:
        return {"<SyntaxError>"}
    w = checker.Checker(tree, filename=filename)
    kinds = (messages.UndefinedName, messages.UndefinedLocal, messages.UndefinedExport)
    return {str(m.message_args[0]) for m in w.messages if isinstance(m, kinds)}


def new_undefined(work: Path, path: str, old: str, new: str) -> set[str]:
    """The undefined names a mutant adds to its file (Python files only)."""
    if not path.endswith(".py"):
        return set()
    src = (work / path).read_text()
    return undefined_names(src.replace(old, new, 1), path) - undefined_names(src, path)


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
            continue
        und = new_undefined(work, path, old, new)
        if und:
            bad.append(f"{name}: the mutant adds undefined names {sorted(und)} in {path}")
    return bad


def failures(junit: Path) -> list[dict]:
    """Each failing or erroring test case in a pytest junit file: its class, name, kind and exception type."""
    out = []
    for tc in ET.parse(junit).getroot().iter("testcase"):
        for el in tc:
            if el.tag in ("failure", "error"):
                msg = el.get("message", "")
                out.append({"classname": tc.get("classname", ""), "case": tc.get("name", ""), "kind": el.tag,
                            "type": msg.split(":", 1)[0].strip() or "?", "text": msg + (el.text or "")})
    return out


def classify(rc: int, output: str, fails: list[dict], tests: list[str], rule: str = None) -> tuple[str, str]:
    """(verdict, why): "killed", "SURVIVED" or "INVALID" (see the module docstring)."""
    rule = rule or KILL_RULE
    if rc == 0:
        return "SURVIVED", "every named test passed"
    blob = output + "".join(f["text"] for f in fails)
    m = BROKEN.search(blob)
    if m:
        return "INVALID", f"the output names {m.group(0).strip()}: the mutant breaks before its guard runs"
    stems = [Path(t).stem for t in tests]
    named = [f for f in fails if f["kind"] == "failure" and any(st in f["classname"].split(".") for st in stems)]
    if not named:
        return "INVALID", "no case of the named test files failed (a collection or setup error, or another file)"
    if rule == "assert":
        a = [f for f in named if f["type"] == "AssertionError"]
        if not a:
            return "INVALID", f"the failing case {named[0]['case']} raised {named[0]['type']}, not an assertion"
        return "killed", f"{a[0]['classname']}::{a[0]['case']} AssertionError"
    return "killed", f"{named[0]['classname']}::{named[0]['case']} {named[0]['type']}"


def self_test() -> int:
    """The kill rules on synthetic cases, and pyflakes on a mutant that calls a removed helper."""
    ok = []
    a = {"classname": "nd-unfolding.tests.test_x.T", "case": "test_a", "kind": "failure", "type": "AssertionError",
         "text": "AssertionError: 1 != 2"}
    k = dict(a, type="KeyError", text="KeyError: 'x'")
    e = dict(a, kind="error", type="ImportError", text="ImportError: no module")
    t = ["nd-unfolding/tests/test_x.py"]
    ok.append(classify(0, "", [], t)[0] == "SURVIVED")
    ok.append(classify(1, "", [a], t)[0] == "killed")
    ok.append(classify(1, "", [k], t, "assert")[0] == "INVALID")
    ok.append(classify(1, "", [k], t, "failure")[0] == "killed")
    ok.append(classify(1, "", [e], t)[0] == "INVALID")
    ok.append(classify(1, "", [dict(a, classname="nd-unfolding.tests.test_y.T")], t)[0] == "INVALID")
    ok.append(classify(1, "E   NameError: name 'own_ident' is not defined", [a], t)[0] == "INVALID")
    ok.append(classify(1, "", [dict(a, text="AssertionError: 1 != 3 : NameError: name 'x' is not defined")], t)[0]
              == "INVALID")
    ok.append(classify(1, "", [], t)[0] == "INVALID")
    src = "def kept():\n    return 1\n\ndef user():\n    return kept()\n"
    ok.append(undefined_names(src, "x.py") == set())
    ok.append(undefined_names(src.replace("return kept()", "return own_ident()"), "x.py") == {"own_ident"})
    ok.append(undefined_names("def f(:\n", "x.py") == {"<SyntaxError>"})
    print(json.dumps({"self_test": "pass" if all(ok) else "FAIL", "cases": len(ok), "failed": [i for i, v in enumerate(ok) if not v]}))
    return 0 if all(ok) else 1


def run_tests(work: Path, tests: list[str]) -> tuple[int, str, list[dict]]:
    """pytest on ``tests`` in ``work``: rc, the whole output, and the junit failures (the junit file is written in a
    temporary directory outside the worktree)."""
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    with tempfile.TemporaryDirectory(prefix="eavail139-junit-") as td:
        junit = Path(td) / "junit.xml"
        r = subprocess.run([PY, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", f"--junitxml={junit}", *tests],
                           cwd=str(work), capture_output=True, text=True, env=env)
        fails = failures(junit) if junit.is_file() else []
    return r.returncode, r.stdout + r.stderr, fails


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--self-test"]:
        return self_test()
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
    if self_test() != 0:
        print("the kill rules' self-test failed", file=sys.stderr)
        return 2
    rec = {"schema": "eavail139-mutation/2", "kill_rule": KILL_RULE, "work": str(work), "head": head, "python": PY,
           "runner_sha256": sha(Path(__file__).resolve()), "mutants": [], "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    all_tests = sorted({t for m in MUTANTS for t in m[4]})
    rc, output, _ = run_tests(work, all_tests)
    rec["control"] = {"rc": rc, "tests": all_tests, "tail": output[-1500:]}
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
            rc, output, fails = run_tests(work, tests)
        finally:
            f.write_bytes(before)
        if sha(f) != digest:
            rec["mutants"].append({"name": name, "error": "restore did not verify"})
            out.write_text(json.dumps(rec, indent=1) + "\n")
            return 4
        verdict, why = classify(rc, output, fails, tests)
        killed += verdict == "killed"
        rec["mutants"].append({"name": name, "path": path, "tests": tests, "rc": rc, "verdict": verdict, "why": why,
                               "failures": [{k: x[k] for k in ("classname", "case", "kind", "type")} for x in fails],
                               "seconds": round(time.time() - t0, 1), "tail": output[-400:]})
        print(f"{name}: {verdict} ({rec['mutants'][-1]['seconds']} s) {why}", flush=True)
    n = len(rec["mutants"])
    rec.update(killed=killed, total=n, ended=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    st = subprocess.run(["git", "-C", str(work), "status", "--porcelain"], capture_output=True, text=True)
    rec["work_clean_after"] = not st.stdout.strip()
    out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"{killed}/{n} killed; work clean after: {rec['work_clean_after']}")
    return 0 if (killed == n and rec["work_clean_after"]) else 1


if __name__ == "__main__":
    sys.exit(main())
