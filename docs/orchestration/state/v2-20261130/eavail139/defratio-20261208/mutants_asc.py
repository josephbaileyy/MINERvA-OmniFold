#!/usr/bin/env python3
"""Mutants of the definition-ratio package, each run against the test module that must kill it.

Each mutant is committed on a throwaway clone of HEAD (test_asc_connect's rig clones that commit); the live tree is
never edited. The unmutated clone must pass both modules first (the baseline). A mutant is KILLED when a named test
fails; a loader error is BROKEN and counts against the run. Each anchor must occur exactly once.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip())
REL = HERE.relative_to(WT)
S, C, J = "asc_defratio.py", "eav139_asc_connect.sh", "eav139_asc.sbatch"
T_S, T_C = "test_asc_defratio", "test_asc_connect"

SPLIT = r'''fields = [f for f in re.split(r"[\s,;=()\x22\x27<>]+", open(sys.argv[1]).read()) if f]'''
TOK = 'tok = set(fields) | {f[:-1] for f in fields if f[-1] in ".:"}'
OWN = 'own = lambda r: r[1].strip().startswith("eav139_")'
LOGCHK = "        if len(f) != 3 or not ID.fullmatch(f[0]) or not f[1].isdigit() or not NM.fullmatch(f[2]):"
NEWODD = '''odd = [r for r in rows if len(r) != 3 or (own(r) and (not ID.fullmatch(r[0]) or not NM.fullmatch(r[1])))]'''

MUTANTS = {
    # the definitions (README section 1)
    "ASC_PION_AT_135": (S, "contrib = np.where(a == 211, E - MPI_PM, contrib)", "contrib = np.where(a == 211, E - MPI_V1, contrib)", T_S),
    "STRANGE_BARYON_TOTAL_E": (S, "contrib = np.where(strange_b, E - M_P, contrib)", "contrib = np.where(strange_b, E, contrib)", T_S),
    "NEUTRONS_COUNTED": (S, "excluded = (a == 2112) | is_primary_mu", "excluded = is_primary_mu", T_S),
    "PRIMARY_MUON_COUNTED": (S, "excluded = (a == 2112) | is_primary_mu | ", "excluded = (a == 2112) | ", T_S),
    "NUCLEI_COUNTED": (S, " | (a >= 1000000000)\n", "\n", T_S),
    "ANTI_RULE_MISSING": (S, "anti = np.where(anti_b & ~excluded, E + M_P, contrib)", "anti = contrib", T_S),
    "CLAMP_OFF": (S, "asc_clamp = np.maximum(asc, 0.0)", "asc_clamp = asc", T_S),
    "V2_WRONG_SIGN": (S, "    v2 = v1 - D_V2 * npip\n", "    v2 = v1 + D_V2 * npip\n", T_S),
    "PDG_BARYON_BY_RANGE": (S, "baryon = hadron & (nq1 > 0) & (nq3 > 0)", "baryon = (a >= 1000) & (a < 10000)", T_S),
    "PDG_STRANGE_BY_RANGE": (S, "strange_b = baryon & (nq1 == 3) & (pdg > 0)", "strange_b = baryon & (a // 1000 == 3) & (pdg > 0)", T_S),
    "PDG_MESON_BY_RANGE": (S, "meson = hadron & (nq1 == 0) & (nq2 > 0) & (nq3 > 0)", "meson = (a >= 100) & (a < 1000)", T_S),
    "KAON_CLASS_DROPS_K0L": (S, "kaon = (a == 321) | (a == 311) | (pdg == 130) | (pdg == 310)", "kaon = (a == 321) | (a == 311) | (pdg == 310)", T_S),
    # the grid and the gates
    "PZ_GATE_INCLUSIVE": (S, '"pz_lt_20": base & (f32(pz) < PZ_MU_MAX)', '"pz_lt_20": base & (f32(pz) <= PZ_MU_MAX)', T_S),
    # (q3 < hi -> q3 <= hi is equivalent after the float32 cast: no float32 value equals 0.4, 0.6 or 1.2; the cast
    # itself is FLOAT32_CAST_OFF. E_avail = 0 is exact, so its lower edge is observable.)
    "EA_LOWER_EXCLUSIVE": (S, "(ea >= EA_CELL[0])", "(ea > EA_CELL[0])", T_S),
    "PMU_GATE_IS_PZ": (S, '"pmu_lt_20": base & (pmu > 1.5) & (pmu < PZ_MU_MAX)', '"pmu_lt_20": base & (pz < PZ_MU_MAX)', T_S),
    "PMU_LOWER_INCLUSIVE": (S, "(pmu > 1.5)", "(pmu >= 1.5)", T_S),
    "FLOAT32_CAST_OFF": (S, "    return np.asarray(x).astype(np.float32).astype(np.float64)", "    return np.asarray(x, np.float64)", T_S),
    "RAW_WEIGHT_CUT_SCALED_K5": (S, "keep5 = fin & (wr >= 0) & (wr < 1e4)", "keep5 = fin & (w >= 0) & (w < 1e4)", T_S),
    "RAW_WEIGHT_CUT_SCALED_GATE": (S, "np.isfinite(wr) & (wr >= 0) & (wr < 1e4) & box\n", "np.isfinite(wr) & (w >= 0) & (w < 1e4) & box\n", T_S),
    # the statistics
    "GATE_ERR_DROPS_B_ONLY": (S, 'acc.add(f"GB2|{cname}|{d}", w2[mb & ~ma].sum())', 'acc.add(f"GB2|{cname}|{d}", 0.0)', T_S),
    "ERR_NO_SHARED_TERM": (S, "err = math.sqrt(oa2 + r * r * ob2 + (1.0 - r) ** 2 * vs) / sb", "err = math.sqrt(oa2 + r * r * ob2) / sb", T_S),
    # the controls and the refusals
    "SHA_UNCHECKED": (S, "            if got != PINS[p][0]:", "            if False:", T_S),
    "ROWS_UNCHECKED": (S, "                if int(z[\"n_rows\"]) != PINS[p][1] or int(z[\"mcgen_row0\"]) != PINS[p][2]:", "                if False:", T_S),
    "K3_UNCHECKED": (S, "    if nbit != n:", "    if False:", T_S),
    "K4_UNCHECKED": (S, "    if np.any(first < 0):", "    if False:", T_S),
    "K5_ROWS_UNCHECKED": (S, 'k5["rows_kept"] == STEP0["rows_kept"]\n', 'True\n', T_S),
    "K5_TOL_LOOSE": (S, "TOL_REL_CHANGE_ABS = 2e-6", "TOL_REL_CHANGE_ABS = 2e-5", T_S),
    "K6_UNCHECKED": (S, "    if low:\n", "    if False:\n", T_S),
    "K8_UNCHECKED": (S, "    if not np.all(fin_e[used]):\n", "    if False:\n", T_S),
    "K8_ALL_PARTICLES": (S, "    if not np.all(fin_e[used]):\n", "    if not np.all(fin_e):\n", T_S),
    "K6_STORED_DTYPE": (S, "low = int(np.sum(pion & (E64 - MPI_PM <= 0)))", "low = int(np.sum(pion & (E - MPI_PM <= 0)))", T_S),
    "NPIP_STORED_DTYPE": (S, "rowid[pion & (E64 - MPI_PM > 0)]", "rowid[pion & (E - MPI_PM > 0)]", T_S),
    "K7_TOL_TIGHT": (S, "TOL_K7_GEV = 1e-4", "TOL_K7_GEV = 1e-6", T_S),
    "K5_LEN_UNCHECKED": (S, '            and len(k5["ebins_all_rel_change"]) == len(STEP0["ebins_all_rel_change"])\n', "", T_S),
    "K5_MAX_REDUCTION": (S, '            and all(abs(a - b) <= TOL_REL_CHANGE_ABS\n                    for a, b in zip(k5["ebins_all_rel_change"], STEP0["ebins_all_rel_change"])))', '            and max(abs(a - b) for a, b in zip(k5["ebins_all_rel_change"], STEP0["ebins_all_rel_change"]))\n            <= TOL_REL_CHANGE_ABS)', T_S),
    "IDENT_BEFORE_UNCHECKED": (S, '                    raise Refused(f"K1: {path} changed between stat and open")', "                    pass", T_S),
    "FINAL_IDENT_UNCHECKED": (S, "            if (st1.st_atime_ns, *ident(st1)) != (st0.st_atime_ns, *ident(st0)):", "            if st1.st_atime_ns != st0.st_atime_ns:", T_S),
    "CTIME_IN_IDENT": (S, "    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)", "    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)", T_S),
    "OUTPUT_HANDLER_OFF": (S, "    except (OSError, ValueError) as e:", "    except ZeroDivisionError as e:", T_S),
    "ALLOW_NAN_ON": (S, "allow_nan=False", "allow_nan=True", T_S),
    "QUOTIENT_ZERO_UNGUARDED": (S, "    if not sb > 0:\n", "    if False:\n", T_S),
    "EA_CAST_OFF": (S, "defs32 = {d: f32(ea) for d, ea in defs.items()}", "defs32 = dict(defs)", T_S),
    "K5_NAN_PASSES": (S, "            and all(abs(a - b) <= TOL_REL_CHANGE_ABS", "            and not any(abs(a - b) > TOL_REL_CHANGE_ABS", T_S),
    "IDENT_AFTER_UNCHECKED": (S, '                    raise Refused(f"K1: {path} changed while it was read")', "                    pass", T_S),
    "REOPEN_FOR_LOAD": (S, "                fh.seek(0)\n                z = np.load(fh)\n", "                z = np.load(open_input(path, allow_atime))\n", T_S),
    "BROAD_EXCEPT_OFF": (S, "    except Exception as e:", "    except ZeroDivisionError as e:", T_S),
    "ATIME_REPORT_OFF": (S, 'print(f"ATIME CHANGED: {path} {at} -> {now}", file=sys.stderr)', "pass", T_S),
    "ATIME_UNCHECKED": (S, "            if (st1.st_atime_ns, *ident(st1)) != (st0.st_atime_ns, *ident(st0)):", "            if False:", T_S),
    "NOATIME_DROPPED": (S, "        flags |= noatime\n", "        pass\n", T_S),
    "OUTPUT_OVERWRITES": (S, "    if out.exists():\n", "    if False:\n", T_S),
    # the connect
    "FENCE_OFF": (C, 'sys.exit("a job of ours is pending or running: %s" % left[:3] if left else 0)', 'sys.exit(0)', T_C),
    "UNLOGGED_FENCE_OFF": (C, 'sys.exit("unlogged eav139_ jobs: %s" % bad[:3] if bad else 0)', 'sys.exit(0)', T_C),
    "EXEMPT_ANY_EAV139": (C, '    [ "${x#*:}" = eav139_u1c ] || refuse 3', '    true || refuse 3', T_C),
    "ACK_WHITESPACE_ONLY": (C, SPLIT, "fields = open(sys.argv[1]).read().split()", T_C),
    "ACK_NO_PERIOD_STRIP": (C, TOK, "tok = set(fields)", T_C),
    # U-C token read r1: "/" as a delimiter, rstrip of any number, a kept colon, kept quotes
    "ACK_SLASH_DELIM": (C, SPLIT, SPLIT.replace("<>]+", "<>/]+"), T_C),
    "ACK_RSTRIP_ALL": (C, TOK, 'tok = set(fields) | {f.rstrip(".:") for f in fields}', T_C),
    "ACK_COLON_KEPT": (C, TOK, TOK.replace('in ".:"', 'in "."'), T_C),
    "ACK_QUOTES_KEPT": (C, SPLIT, SPLIT.replace(r"()\x22\x27<>", "()"), T_C),
    "ACK_TOKEN_LOOSE": (C, "miss = [t for t in sys.argv[2:] if t not in tok]", "miss = [t for t in sys.argv[2:] if t not in open(sys.argv[1]).read()]", T_C),
    "SACCT_ID_ONLY": (C, '(r[0], r[1]) not in logged', 'r[0] not in {i for i, _ in logged}', T_C),
    "SACCT_NAME_ONLY": (C, '(r[0], r[1]) not in logged', 'r[1] not in {n for _, n in logged}', T_C),
    "LOG_ID_LOOSE": (C, LOGCHK, LOGCHK.replace("not ID.fullmatch(f[0]) or ", ""), T_C),
    "LOG_NAME_LOOSE": (C, LOGCHK, LOGCHK.replace(" or not NM.fullmatch(f[2])", ""), T_C),
    "LOG_COUNT_LOOSE": (C, LOGCHK, LOGCHK.replace("len(f) != 3", "len(f) < 3"), T_C),
    "SACCT_FORMAT_LOOSE": (C, 'odd = [r for r in rows if len(r) != 3 or (own(r) and (not ID.fullmatch(r[0]) or not NM.fullmatch(r[1])))]', "odd = [r for r in rows if len(r) != 3]", T_C),
    "SACCT_ALL_ROWS_STRICT": (C, 'odd = [r for r in rows if len(r) != 3 or (own(r) and (not ID.fullmatch(r[0]) or not NM.fullmatch(r[1])))]', "odd = [r for r in rows if len(r) != 3 or not ID.fullmatch(r[0]) or not NM.fullmatch(r[1]) or not NM.fullmatch(r[2])]", T_C),
    "LOG_FORMAT_LOOSE": (C, "        if len(f) != 3 or not ID.fullmatch(f[0]) or not f[1].isdigit() or not NM.fullmatch(f[2]):", "        if len(f) != 3:", T_C),
    "SACCT_FIELD_COUNT_OFF": (C, NEWODD, NEWODD.replace("len(r) != 3 or ", ""), T_C),
    "SACCT_OWN_SUBSTRING": (C, OWN, 'own = lambda r: "eav139" in r[1]', T_C),
    "SACCT_OWN_UNSTRIPPED": (C, OWN, 'own = lambda r: r[1].startswith("eav139_")', T_C),
    "LOG_SINGLE_SPACE": (C, "        f = l.split()\n        if len(f) != 3 or not ID", '        f = l.split(" ")\n        if len(f) != 3 or not ID', T_C),
    "SACCT_MALFORMED_OK": (C, 'if odd:\n    sys.exit("sacct rows', 'if False:\n    sys.exit("sacct rows', T_C),
    "PURGE_DUP_OK": (C, '    if path in seen:\n', '    if False:\n', T_C),
    "PURGE_FUTURE_OK": (C, "    if int(at) > now + 600:", "    if False:", T_C),
    "PURGE_NO_SLACK": (C, "    if int(at) > now + 600:", "    if int(at) > now:", T_C),
    "RECEIVED_UNCHECKED": (C, '  [ "$(head -n 1 "$4")" = "RECEIVED $n ${h%% *}" ] \\\n', '  true \\\n', T_C),
    "PURGE_OFF": (C, 'sys.exit("STAGE FIRST (within the purge margin): " + "; ".join(near) if near else 0)', 'sys.exit(0)', T_C),
    "REMOTE_SHA_OFF": (C, 'sys.exit(0 if got == want else "remote digests differ', 'sys.exit(0 if True else "remote digests differ', T_C),
    "IRIS_OFF": (C, 'sys.exit(0 if held <= left - 20 else', 'sys.exit(0 if True else', T_C),
    "FETCH_QOS_ANY": (C, 'rows[0][6] == "debug"', 'True', T_C),
    "FETCH_JSON_SHA_OFF": (C, "if line != [got]:", "if False:", T_C),
    "FETCH_CODE_OFF": (C, '    if ran.get(root + "/" + rel) != sha:', '    if False:', T_C),
    "FETCH_PINS_OFF": (C, 'if {p: v["sha256"] for p, v in d["inputs"].items()} != pins:', 'if False:', T_C),
    "FETCH_LITERAL_TRUE_OFF": (C, "if not all(f is True for f in flags):", "if not all(flags):", T_C),
    "FETCH_RATIOS_UNCHECKED": (C, '            sys.exit("ratios[%s][%s] lacks a pair or a well-formed reading" % (g, cell))', "            pass", T_C),
    "FETCH_GATE_UNCHECKED": (C, '        sys.exit("gate[%s] lacks a definition or a well-formed reading" % cell)', "        pass", T_C),
    "FETCH_NAN_OK": (C, "    d = json.load(open(js), parse_constant=no_nan)", "    d = json.load(open(js))", T_C),
    "FETCH_READING_MINIMAL": (C, '    if not isinstance(q, dict) or not all(fin(q.get(k)) and q[k] >= 0 for k in ("S_a", "S_b")):\n        return False\n', '    return isinstance(q, dict) and "ratio" in q\n', T_C),
    "FETCH_NEGATIVE_OK": (C, 'fin(q.get(k)) and q[k] >= 0 for k in ("S_a", "S_b")', 'fin(q.get(k)) for k in ("S_a", "S_b")', T_C),
    "FETCH_INF_OK": (C, " and math.isfinite(x)", "", T_C),
    "FETCH_RATIO_INCONSISTENT_OK": (C, '        return abs(q["ratio"] - r) <= 1e-12 * max(1.0, abs(r)) and', '        return True or', T_C),
    "FETCH_PCT_UNCHECKED": (C, ' and abs(q["pct"] - 100.0 * (q["ratio"] - 1.0)) <= 1e-9', "", T_C),
    "FETCH_ERR_SIGN_UNCHECKED": (C, ' or q["mc_stat_pct"] < 0:', ":", T_C),
    "FETCH_NAMED_BEFORE_VERIFY": (C, ' > "$OUT/defratio.unverified.json" 2> "$OUT/defratio.err" || refuse 6 "the JSON could not be read; see defratio.err"\n', ' > "$OUT/defratio.unverified.json" 2> "$OUT/defratio.err" || refuse 6 "the JSON could not be read; see defratio.err"\n  cp "$OUT/defratio.unverified.json" "$OUT/defratio.json"\n', T_C),
    "FETCH_LISTING_OFF": (C, '[ "$(cat "$OUT/out-listing.txt")" = "f ./defratio.json" ] ||', 'true ||', T_C),
    "JOB_SCRIPT_ALLOW_ATIME": (J, '"$S1" "$D/out/defratio.json"\n', '"$S1" "$D/out/defratio.json" --allow-atime\n', T_C),
    "JOB_LIMIT_UP": (J, "#SBATCH -t 00:20:00", "#SBATCH -t 00:40:00", T_C),
}


def git(repo, *a, **kw):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, **kw)


def run_tests(clone: Path, module: str) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-B", "-m", "unittest", module], cwd=clone / REL, capture_output=True,
                       text=True, timeout=1800)
    first = next((l for l in p.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))), "")
    return p.returncode, first


def main() -> int:
    head = git(WT, "rev-parse", "HEAD", check=True).stdout.strip()
    only = set(sys.argv[1:])
    unknown = sorted(only - MUTANTS.keys())
    if unknown:                     # a mistyped or unsplit name would select nothing and report 0/0 killed with rc 0
        print(f"unknown mutant names: {unknown}", flush=True)
        return 2
    with tempfile.TemporaryDirectory(prefix="asc-mut-") as tmp:
        clone = Path(tmp) / "repo"
        subprocess.run(["git", "clone", "-q", "--shared", str(WT), str(clone)], check=True)
        git(clone, "-c", "advice.detachedHead=false", "checkout", "-q", head, check=True)
        for module in (T_S, T_C):
            rc, first = run_tests(clone, module)
            print(f"BASELINE {module} head={head} rc={rc} {first}", flush=True)
            if rc != 0:
                return 1
        bad, n = 0, 0
        for name, (fn, old, new, module) in MUTANTS.items():
            if only and name not in only:
                continue
            n += 1
            p = clone / REL / fn
            cnt = p.read_text().count(old)
            if cnt != 1:
                print(f"{name} ANCHOR {cnt}", flush=True)
                bad += 1
                continue
            p.write_text(p.read_text().replace(old, new))
            git(clone, "-c", "user.name=mutant", "-c", "user.email=m@m", "commit", "-q", "-am", name, check=True)
            rc, first = run_tests(clone, module)
            git(clone, "-c", "advice.detachedHead=false", "checkout", "-q", head, check=True)
            loader = "_FailedTest" in first
            state = ("KILLED" if first and not loader else "BROKEN") if rc != 0 else "SURVIVED"
            bad += state != "KILLED"
            print(f"{name} {state} [{module}] {first}", flush=True)
        print(f"{n - bad}/{n} killed", flush=True)
        return 1 if bad or n == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
