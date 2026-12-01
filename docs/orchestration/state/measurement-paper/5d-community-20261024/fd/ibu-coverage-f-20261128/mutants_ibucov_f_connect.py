"""Mutation runner for IBUCOV-F's binding package: each mutant edits one exact text in a temp-dir copy (never the files
in place) and must make test_ibucov_f_connect.py fail (with -f).
Exit 0 iff the baseline passes and every mutant is killed; 9 if the baseline fails; 8 if a mutant's text does not occur
exactly once; 1 if any survives or a source changed.

run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python3 -I -B mutants_ibucov_f_connect.py
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
R, DC, MC, GC, T = "ibucov_f_remote.py", "ibucov_f_decide.py", "make_config.py", "gen_connect.py", "ibucov_f_connect.template.sh"
J = "ibucov_f_jobs.py"
FILES = [R, DC, MC, GC, T, "ibucov_f_jobs.py", "ibucov_f_readout.py", "ibucov_f_core.py", "ibucov_f_unit.py",
         "test_ibucov_f.py", "test_ibucov_f_connect.py"]
MUTANTS = [
    # --- remote helper
    ("rm-noatime-optional", R, '        raise RuntimeError("O_NOATIME is not available on this host")', '        na = 0'),
    ("rm-nofollow-dropped", R, "    return os.O_RDONLY | na | os.O_NOFOLLOW", "    return os.O_RDONLY | na"),
    ("rm-stage-digest-off", R, "            if h.hexdigest() != want:", "            if False:"),
    ("rm-stage-atime-off", R, "            if after.st_atime_ns != before.st_atime_ns:\n                return refuse(f\"{src} atime moved",
     "            if False:\n                return refuse(f\"{src} atime moved"),
    ("rm-stage-fail-keep", R, "            if not ok:\n                os.unlink(dst)", "            if False:\n                os.unlink(dst)"),
    ("rm-fetch-ns-off", R, "    if not ns_ok(ns):\n        return refuse(f\"fetch:", "    if False:\n        return refuse(f\"fetch:"),
    ("rm-fetch-changed-off", R, "        if (after.st_ino, after.st_size, after.st_mtime_ns) != (before.st_ino, before.st_size, before.st_mtime_ns) \\",
     "        if False \\"),
    ("rm-stage-overwrite", R, "os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600", "os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600"),
    ("rm-stage-dst-check-off", R, "        if not dst_ok(dst, ns):", "        if False:"),
    ("rm-dst-under-off", R, "    return dst.startswith(ns + os.sep) and os.path.realpath(dst) == os.path.realpath(ns) + dst[len(ns):]",
     "    return os.path.realpath(dst) == os.path.realpath(ns) + dst[len(ns):]"),
    ("rm-dst-realpath-off", R, "    return dst.startswith(ns + os.sep) and os.path.realpath(dst) == os.path.realpath(ns) + dst[len(ns):]",
     "    return dst.startswith(ns + os.sep)"),
    ("rm-dst-unresolved-ns", R, "    return dst.startswith(ns + os.sep) and os.path.realpath(dst) == os.path.realpath(ns) + dst[len(ns):]",
     "    return dst.startswith(ns + os.sep) and os.path.realpath(dst) == dst"),
    ("rm-stage-ns-off", R, "    if not ns_ok(ns):\n        return refuse(f\"namespace {ns}", "    if False:\n        return refuse(f\"namespace {ns}"),
    ("rm-ns-name-free", R, '    if not name or not all(c in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in name):', '    if not name:'),
    ("rm-ns-empty-ok", R, '    if not name or not all(c in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in name):',
     '    if not all(c in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in name):'),
    ("rm-ns-realpath-off", R, '    return os.path.realpath(ns) in [r + "/" + STEM + name for r in ROOTS]', '    return True'),
    ("rm-ns-first-root-only", R, '    return os.path.realpath(ns) in [r + "/" + STEM + name for r in ROOTS]',
     '    return os.path.realpath(ns) in [r + "/" + STEM + name for r in ROOTS[:1]]'),
    ("rm-ns-self-equal", R, '    return os.path.realpath(ns) in [r + "/" + STEM + name for r in ROOTS]', '    return os.path.realpath(ns) == ns'),
    ("rm-roots-dtn-dropped", R, 'ROOTS = ("/pscratch/sd/j/josephrb", "/global/pscratch/sd/j/josephrb")', 'ROOTS = ("/pscratch/sd/j/josephrb",)'),
    ("rm-cfs-guard-off", R, "        if on_cfs(src) and host() not in CFS_READ_HOSTS:", "        if False:"),
    ("rm-cfs-any-host", R, "        if on_cfs(src) and host() not in CFS_READ_HOSTS:", "        if on_cfs(src) and not CFS_READ_HOSTS:"),
    ("rm-cfs-first-source-only", R, "    for src in triples[0::3]:", "    for src in triples[0:1]:"),
    ("rm-cfs-realpath-off", R, "for q in (p, os.path.realpath(p)) for c in CFS)", "for q in (p,) for c in CFS)"),
    ("rm-cfs-spelling-off", R, "for q in (p, os.path.realpath(p)) for c in CFS)", "for q in (os.path.realpath(p),) for c in CFS)"),
    ("rm-cfs-sibling-prefix", R, '    return any(q == c or q.startswith(c + "/") for q', '    return any(q.startswith(c) for q'),
    ("rm-cfs-root-narrowed", R, 'CFS = ("/global/cfs",)', 'CFS = ("/global/cfs/cdirs",)'),
    ("rm-cfs-login-allowed", R, "CFS_READ_HOSTS = ()  ", 'CFS_READ_HOSTS = ("login22",)  '),
    ("rm-fetch-out-link-ok", R, '    if os.path.realpath(d) != os.path.realpath(ns) + os.sep + sub:\n        return refuse(f"{d} is not a real path")',
     '    if False:\n        return refuse(f"{d} is not a real path")'),
    ("rm-fetch-out-unresolved-ns", R, '    if os.path.realpath(d) != os.path.realpath(ns) + os.sep + sub:', '    if os.path.realpath(d) != d:'),
    ("rm-fetch-from-ns-root", R, '    d = os.path.join(ns, sub)', '    d = ns'),
    ("rm-fetch-sub-free", R, '    if not out_ok(sub):\n        return refuse(f"fetch: {sub!r}', '    if False:\n        return refuse(f"fetch: {sub!r}'),
    ("rm-out-tail-free", R, '(bool(tail) and all(c in "abcdefghijklmnopqrstuvwxyz0123456789" for c in tail))', '(bool(tail))'),
    ("rm-out-empty-ok", R, '(bool(tail) and all(c in "abcdefghijklmnopqrstuvwxyz0123456789" for c in tail))',
     '(tail is not None and all(c in "abcdefghijklmnopqrstuvwxyz0123456789" for c in tail))'),
    ("rm-fdin-leak", R, "        if fd_in >= 0:\n            os.close(fd_in)", "        if False:\n            os.close(fd_in)"),
    ("rm-readonly-dropped", R, "            os.fchmod(fd_out, 0o444)", "            pass"),
    ("rm-fchmod-by-path", R, "            os.fchmod(fd_out, 0o444)", "            os.chmod(dst, 0o444)"),
    ("rm-fetch-plain-off", R, '        if "/" in n or n in ("", ".", ".."):', '        if False:'),
    ("rm-fetch-atime-off", R, "        if after.st_atime_ns != before.st_atime_ns:\n            return refuse(f\"{p} atime moved\")",
     "        if False:\n            return refuse(f\"{p} atime moved\")"),
    ("rm-stat-link-as-file", R, 'kind = "file" if st.S_ISREG(s.st_mode) else', 'kind = "file" if True else'),
    # --- decide
    ("dc-purge-size-off", DC, "           or (want[p] is not None and got[p][\"size\"] != want[p])]", "           ]"),
    ("dc-purge-kind-off", DC, 'bad = [p for p in want if p not in got or got[p]["kind"] != "file"', 'bad = [p for p in want if p not in got'),
    ("dc-purge-extra-off", DC, '    if bad or set(got) != set(want):', '    if bad:'),
    ("dc-quota-max", DC, "QUOTA_MAX = 0.90", "QUOTA_MAX = 0.95"),
    ("dc-quota-need-zero", DC, '    need = sum(got[src]["size"] for src, _dst, _sha in stage_plan(cfg))', '    need = 0'),
    ("dc-staged-subset", DC, '    return go(f"{len(want)} copies staged at their digests") if got == want else',
     '    return go(f"{len(want)} copies staged at their digests") if got <= want else'),
    ("dc-staged-junk-ok", DC, '        if f[0] != "STAGED" or len(f) != 5:\n            return no(', '        if False:\n            return no('),
    ("dc-fence-ignored", DC, '    return go("fence clear") if not bad else no(f"{len(bad)} fenced row(s)")', '    return go("fence clear")'),
    ("dc-submit-ignored", DC, '    return go("fence clear and gate within the cap") if r["pass"] else no("fence or gate")', '    return go("fence clear and gate within the cap")'),
    ("dc-sbatch-head-check", DC, '    if not re.fullmatch(r"[0-9a-f]{40}", deploy_head):\n        return no("DEPLOY_HEAD', '    if False:\n        return no("DEPLOY_HEAD'),
    ("dc-sbatch-no-python", DC, '    print(text.replace(anchor, anchor + f"export IBUCOVF_PYTHON={PYTHON}\\n"), end="")', '    print(text, end="")'),
    ("dc-extract-path-ok", DC, 'if len(set(names)) != len(names) or any("/" in n or n in ("", ".", "..") or not m.isfile()',
     'if len(set(names)) != len(names) or any(False'),
    ("dc-extract-digest-off", DC, '        if len(b) != man[n][0] or hashlib.sha256(b).hexdigest() != man[n][1]:', '        if False:'),
    ("dc-sacct-steps-off", DC, '    if out["job_elapsed_s"] is None or sorted(out["steps"]) != [0, 1, 2, 3]:', '    if out["job_elapsed_s"] is None:'),
    ("dc-verdict-ignores-stop", DC, '    return go(f"pilot passes; bulk held {r[\'held_node_h\']:.2f} <= cap {r[\'cap\']}") if not r["stop"] else no(',
     '    return go(f"pilot passes; bulk held {r[\'held_node_h\']:.2f} <= cap {r[\'cap\']}") if True else no('),
    ("dc-verdict-pilot-ignored", DC, '    r = jobs.reprice(per, wall, units, charge, pc["pass"], allowed)', '    r = jobs.reprice(per, wall, units, charge, True, allowed)'),
    ("dc-rule1-declared", DC, '    r = jobs.reprice(per, wall, units, charge, pc["pass"], allowed)', '    r = jobs.reprice(declared, wall, units, charge, pc["pass"], allowed)'),
    ("dc-rss-by-kind", DC, '    rss = {f"step{i}": sa["steps"][i]["maxrss_kb"] for i in range(4)}',
     '    rss = {jobs.kind_of(lanes[i][0]) if i < 3 else "central": sa["steps"][i]["maxrss_kb"] for i in range(4)}'),
    ("dc-charge-unbilled", DC, '    charge = sa["job_elapsed_s"] / 3600 * sa["job_nodes"]', '    charge = sa["job_elapsed_s"] / 3600'),
    ("dc-node-sums-off", DC, '    if set(node) != set(blobs) or any(man[n][1] != node[n] for n in blobs):', '    if False:'),
    ("dc-families-extra-ignored", DC, '    return jobs.FENCED + tuple(extra)', '    return jobs.FENCED'),
    ("dc-families-bad-ok", DC, '    if any(not re.fullmatch(r"[a-z0-9_-]+", f) for f in extra):', '    if False:'),
    ("dc-submit-families-dropped", DC, 'int(next_limit), families=families())', 'int(next_limit))'),
    ("dc-quota-no-space", DC, '    m_used, m_quota = re.fullmatch(r"([\\d.]+)\\s*(\\w+)", cells[1]), re.fullmatch(r"([\\d.]+)\\s*(\\w+)", cells[2])',
     '    m_used, m_quota = re.fullmatch(r"([\\d.]+)(\\w+)", cells[1]), re.fullmatch(r"([\\d.]+)(\\w+)", cells[2])'),
    ("dc-catch-narrow", DC, "    except Exception as e:      # noqa: BLE001  every failure refuses", "    except OSError as e:      # noqa: BLE001  every failure refuses"),
    ("dc-uni-staged", DC, '    plan += [(i["CV"]["source"], f"{root}/{st[\'CV\']}", i["CV"]["sha256"]),',
     '    plan += [(i["UNI"]["path"], f"{root}/uni.root", i["UNI"]["sha256"]), (i["CV"]["source"], f"{root}/{st[\'CV\']}", i["CV"]["sha256"]),'),
    # --- make_config
    ("mc-namespace-free", MC, '    if not re.fullmatch(r"/pscratch/sd/j/josephrb/ibucov-f-[a-z0-9-]+", namespace):', '    if False:'),
    ("mc-blocks-pin-off", MC, '    if sha(blob) != BLOCKS_SHA:', '    if False:'),
    ("mc-realization-row", MC, 'row = [f for f in files if f.get("role") == "realization" and f.get("seed") == REALIZATION[T]]',
     'row = [f for f in files if f.get("role") == "realization"][:1]'),
    ("mc-cv-crosscheck-off", MC, '    if ibub["inputs"]["CV_sha256"] != cv[0]:', '    if False:'),
    ("mc-rep-count-off", MC, '    if len(rep) != 224 or sum(rep) != 205:', '    if False:'),
    # --- gen_connect
    ("gc-repeat-ok", GC, "        if t.count(ph) != 1:", "        if t.count(ph) < 1:"),
    ("gc-leftover-ok", GC, '    if "@@" in t:', '    if False:'),
    # --- the wrapper template
    ("tp-pin-off", T, 'pin() { local s; s=$(shasum -a 256 "$1") && [ "${s%% *}" = "$2" ] || refuse 3', 'pin() { local s; s=$(shasum -a 256 "$1") || refuse 3'),
    ("tp-m-check-off", T, '[ "$(git -C "$D" rev-parse HEAD)" = "$M" ] || refuse 3 "the local checkout is not at M"', 'true'),
    ("tp-dirty-ok", T, '[ -z "$st" ] || refuse 3 "the local checkout is dirty: ${st:0:200}"', 'true'),
    ("tp-log-append-unchecked", T, '>> "$LOG" || refuse 7 "job $jid is submitted but the log append failed: log it before any connect"', '>> "$LOG"'),
    ("tp-log-gate-off", T, '[ -f "$LOG" ] && [ ! -L "$LOG" ] && [ -w "$LOG" ] || refuse 3', 'true || refuse 3'),
    ("tp-jid-plain", T, '[[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]]', '[[ "$raw" =~ ^([0-9]+)$ ]]'),
    ("tp-names-no-sums", T, 'print(f"SHA256SUMS-{sys.argv[2]}")', 'print("SHA256SUMS-x")'),
    ("tp-deploy-check-off", T, '[ "$(cat "$OUT/deploy-check.txt")" = "$want" ] || refuse 7', 'true || refuse 7'),
    ("tp-awk-numeric", T, """'($1 "") == (j "") {print $3}'""", """'$1 == j {print $3}'"""),
    ("tp-cert-pipefail-off", T, 'left=$(set -o pipefail; TZ=UTC ssh-keygen', 'left=$(TZ=UTC ssh-keygen'),
    ("tp-fence-no-tres", T, "-o JobID,JobName,State,ElapsedRaw,AllocTRES' \\", "-o JobID,JobName,State,ElapsedRaw' \\"),
    # --- the jobs module's binding-side pieces
    ("jb-lane-share-sum", J, "        out[k] = max(out.get(k, 0.0), float(s) / LANES / 3600)", "        out[k] = out.get(k, 0.0) + float(s) / LANES / 3600"),
    ("jb-billing-off", J, "    return max(1.0, int(m[1]) / 256) if m else 1.0", "    return 1.0"),
    ("jb-gate-unbilled", J, ' * max(1.0, a.get("nodes", 1.0))', ''),
    ("jb-sbatch-noclobber-off", J, '"set -eo pipefail", "set -C",', '"set -eo pipefail",'),
    ("jb-sbatch-sums-off", J, """f"\\"$IBUCOVF_PYTHON\\" -I -B -c '{SUMS_PY}' {out} \\"$SLURM_JOB_ID\\" {names}", """, '"true", '),
    ("jb-sbatch-rc-gate-off", J, """'[ "$rc" = 0 ] || exit 1',""", ""),
    ("jb-sums-overwrite", J, 'os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444', 'os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644'),
    ("jb-sums-short-write", J, 'with os.fdopen(o, \\"wb\\") as f: f.write(\\"\\".join(rows).encode())',
     'os.write(o, \\"\\".join(rows).encode()[:9]); os.close(o)'),
    ("jb-lane-share-lanes", J, "float(s) / LANES / 3600)", "float(s) / 3 / 3600)"),
    ("jb-job-porcelain-unchecked", J, """'st=$(git status --porcelain) || { echo "[ibucovf] git status failed"; exit 3; }',""", """'st=$(git status --porcelain)',"""),
    ("dc-rss-blank-ok", DC, "            if not k > 0:", "            if False:"),
    ("tp-deploy-porcelain-unchecked", T, "status --porcelain) || exit 1; echo", "status --porcelain); echo"),
    ("jb-sums-follow", J, 'os.O_RDONLY | os.O_NOFOLLOW); h', 'os.O_RDONLY); h'),
    ("tp-usage-m", T, '[ -n "$OUT" ] && [[ "$M" =~ ^[0-9a-f]{40}$ ]] ||', '[ -n "$OUT" ] ||'),
    ("tp-fetch-below-ns", T, "/usr/bin/python3 -I -B - fetch '$NS' out ${NAMES[*]}", "/usr/bin/python3 -I -B - fetch '$NS/out' out ${NAMES[*]}"),
    ("tp-flag-free", T, 'case "$FLAG" in ""|--check-only) ;; *) echo "REFUSED: unknown flag', 'case "$FLAG" in *) ;; "") echo "REFUSED: unknown flag'),
]


def suite(d: str) -> int:
    env = {k: v for k, v in os.environ.items() if not k.endswith("_NUM_THREADS") and k != "VECLIB_MAXIMUM_THREADS"}
    env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    env["IBUCOVF_REPO"] = os.environ.get("IBUCOVF_REPO") or os.path.abspath(os.path.join(HERE, *[".."] * 7))
    return subprocess.run([sys.executable, "-I", "-B", "-W", "ignore", "test_ibucov_f_connect.py", "-f"], cwd=d, env=env,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode


def copy() -> str:
    d = tempfile.mkdtemp(prefix="ibucovfc-mut-")
    for f in FILES:
        shutil.copy2(os.path.join(HERE, f), d)
    return d


def digests() -> dict:
    out = {}
    for f in FILES:
        with open(os.path.join(HERE, f), "rb") as fh:
            out[f] = hashlib.sha256(fh.read()).hexdigest()
    return out


def main() -> int:
    before = digests()
    print("sources: " + "; ".join(f"{f} {h}" for f, h in before.items()))
    srcs = {f: open(os.path.join(HERE, f)).read() for f in (R, DC, MC, GC, T, J)}
    for name, f, old, _ in MUTANTS:
        if srcs[f].count(old) != 1:
            print(f"AMBIGUOUS {name}: text occurs {srcs[f].count(old)} times in {f}")
            return 8
    d = copy()
    try:
        base = suite(d)
    finally:
        shutil.rmtree(d)
    print(f"baseline: test_ibucov_f_connect rc {base}")
    if base:
        return 9
    survived = []
    for name, f, old, new in MUTANTS:
        d = copy()
        try:
            with open(os.path.join(d, f), "w") as fh:
                fh.write(srcs[f].replace(old, new))
            rc = suite(d)
        finally:
            shutil.rmtree(d)
        print(f"{'KILLED' if rc else 'SURVIVED'} {name} ({f}, rc {rc})", flush=True)
        if rc == 0:
            survived.append(name)
    after = digests()
    print(f"sources unchanged after the campaign: {after == before}")
    print(f"{len(MUTANTS) - len(survived)}/{len(MUTANTS)} killed; survivors: {survived}")
    return 1 if survived or after != before else 0


if __name__ == "__main__":
    sys.exit(main())
