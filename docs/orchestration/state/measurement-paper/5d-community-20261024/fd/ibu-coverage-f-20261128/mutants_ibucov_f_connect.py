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
G, RM = "ibucov_f_stage_guard.py", "ibucov_f_remap.py"
FILES = [R, DC, MC, GC, T, G, RM, "ibucov_f_jobs.py", "ibucov_f_readout.py", "ibucov_f_core.py", "ibucov_f_unit.py",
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
    # --- stage guard (the CFS host rule and the 697e3099 check in front of the unchanged helper)
    ("sg-allow-off", G, "        if not src_ok(src):", "        if False:"),
    ("sg-cfs-any-host", G, "        return host() in CFS_READ_HOSTS and real.startswith(CFS_ROOT)", "        return real.startswith(CFS_ROOT)"),
    ("sg-cfs-any-root", G, "        return host() in CFS_READ_HOSTS and real.startswith(CFS_ROOT)", "        return host() in CFS_READ_HOSTS"),
    ("sg-cfs-judged-as-pscratch", G, "    if on_cfs(src):\n        return host()", "    if False:\n        return host()"),
    ("sg-read-any", G, "    return real.startswith(READ_ROOTS)", "    return True"),
    ("sg-read-unresolved", G, "    real = os.path.realpath(src)\n    if on_cfs(src):", "    real = src\n    if on_cfs(src):"),
    ("sg-read-roots-dtn-dropped", G, 'READ_ROOTS = ("/pscratch/sd/j/josephrb/", "/global/pscratch/sd/j/josephrb/")',
     'READ_ROOTS = ("/pscratch/sd/j/josephrb/",)'),
    ("sg-read-roots-unslashed", G, 'READ_ROOTS = ("/pscratch/sd/j/josephrb/", "/global/pscratch/sd/j/josephrb/")',
     'READ_ROOTS = ("/pscratch/sd/j/josephrb", "/global/pscratch/sd/j/josephrb")'),
    ("sg-cfs-root-widened", G, 'CFS_ROOT = "/global/cfs/cdirs/m3246/"', 'CFS_ROOT = "/global/cfs/"'),
    ("sg-guard-line-off", G, '    print(f"GUARD host=', '    0 and print(f"GUARD host='),
    ("sg-guard-line-python", G, "python={sys.version.split()[0]}", "python=?"),
    ("sg-run-reread", G, "input=blob)", 'input=open(remote, "rb").read())'),
    ("sg-run-other-bytes", G, "input=blob)", 'input=blob + b"\n")'),
    ("rp-close-after-ok", RM, "        os.close(closing)\n        ok = True", "        ok = True\n        os.close(closing)"),
    ("rp-unlink-off", RM, "        if not ok:\n            os.unlink(p)", "        if False:\n            os.unlink(p)"),
    ("rp-duplicates-ok", RM, 'if len(set(names)) != len(names) or "omnifile.npy" not in names', 'if "omnifile.npy" not in names'),
    ("rp-isreg-off", RM, "if not st.S_ISREG(s.st_mode) or s.st_size != n:", "if s.st_size != n:"),
    ("t-unsafe-arg-check-off", T, '[[ "$x" =~ ^[A-Za-z0-9._/+=-]+$ ]] || refuse 3', "true || refuse 3"),
    ("sg-first-source-only", G, "    for src in args[2::3]:", "    for src in args[2:3]:"),
    ("sg-realpath-off", G, "for q in (p, os.path.realpath(p)) for c in CFS)", "for q in (p,) for c in CFS)"),
    ("sg-spelling-off", G, "for q in (p, os.path.realpath(p)) for c in CFS)", "for q in (os.path.realpath(p),) for c in CFS)"),
    ("sg-root-narrowed", G, 'CFS = ("/global/cfs",)', 'CFS = ("/global/cfs/cdirs",)'),
    ("sg-login-allowed", G, 'CFS_READ_HOSTS = ("dtn01",)', 'CFS_READ_HOSTS = ("dtn01", "login22")'),
    ("sg-dtn-dropped", G, 'CFS_READ_HOSTS = ("dtn01",)', 'CFS_READ_HOSTS = ()'),
    ("sg-sha-off", G, "    if hashlib.sha256(blob).hexdigest() != REMOTE_SHA:", "    if False:"),
    ("sg-sha-pin", G, 'REMOTE_SHA = "697e3099', 'REMOTE_SHA = "597e3099'),
    ("sg-nofollow-off", G, "os.open(remote, os.O_RDONLY | os.O_NOFOLLOW)", "os.open(remote, os.O_RDONLY)"),
    ("sg-mode-free", G, 'or argv[2] != "stage" or', "or"),
    ("sg-triples-free", G, "or (len(argv) - 4) % 3:", ":"),
    ("sg-min-args", G, "if len(argv) < 7 or", "if len(argv) < 4 or"),
    ("sg-rc-swallowed", G, "    return rc if rc >= 0 else 9", "    return 0"),
    ("sg-run-unisolated", G, 'RUN = ["/usr/bin/python3", "-I", "-B", "-"]', 'RUN = ["/usr/bin/python3", "-B", "-"]'),
    # --- miss-map re-path (cov2d's conditions 1-3 and 5)
    ("rp-sha-off", RM, "    if got != src_sha:", "    if False:"),
    ("rp-omnifile-off", RM, '    if zin.read("omnifile.npy") != npy_str(old):', "    if False:"),
    ("rp-size-member-off", RM, '    if zin.read("omnifile_size.npy") != npy_i8(n):', "    if False:"),
    ("rp-uni-size-off", RM, "if not st.S_ISREG(s.st_mode) or s.st_size != n:", "if not st.S_ISREG(s.st_mode):"),
    ("rp-members-off", RM, 'or "omnifile.npy" not in names or "omnifile_size.npy" not in names:', 'or "omnifile.npy" not in names:'),
    ("rp-under-off", RM, '    return p.startswith(ns + "/") and os.path.realpath(p) == p', "    return True"),
    ("rp-under-prefix-off", RM, '    return p.startswith(ns + "/") and os.path.realpath(p) == p', "    return os.path.realpath(p) == p"),
    ("rp-under-realpath-off", RM, '    return p.startswith(ns + "/") and os.path.realpath(p) == p', '    return p.startswith(ns + "/")'),
    ("rp-ns-name-off", RM, 'return re.fullmatch(re.escape(PREFIX) + r"[a-z0-9-]+", ns) is not None and os.path.realpath(ns) == ns',
     "return os.path.realpath(ns) == ns"),
    ("rp-ns-realpath-off", RM, 'return re.fullmatch(re.escape(PREFIX) + r"[a-z0-9-]+", ns) is not None and os.path.realpath(ns) == ns',
     'return re.fullmatch(re.escape(PREFIX) + r"[a-z0-9-]+", ns) is not None'),
    ("rp-prefix-pin", RM, 'PREFIX = "/pscratch/sd/j/josephrb/ibucov-f-"', 'PREFIX = "/pscratch/sd/j/josephrb/"'),
    ("rp-array-changed", RM, "else zin.read(m)) for m in names}", "else zin.read(m)[:-1]) for m in names}"),
    ("rp-new-not-written", RM, '    want = {m: (npy_str(new) if m == "omnifile.npy"', '    want = {m: (npy_str(old) if m == "omnifile.npy"'),
    ("rp-postcheck-off", RM, "        if back.read(m) != want[m]:", "        if False:"),
    ("rp-order-check-off", RM, "    if [(i.filename, i.compress_type) for i in back.infolist()]",
     "    if False and [(i.filename, i.compress_type) for i in back.infolist()]"),
    ("rp-date-dropped", RM, "zi = zipfile.ZipInfo(i.filename, date_time=i.date_time)", "zi = zipfile.ZipInfo(i.filename)"),
    ("rp-readonly-dropped", RM, "        os.fchmod(fd, 0o444)", "        pass"),
    ("rp-overwrite", RM, "os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600", "os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600"),
    ("rp-npy-align", RM, "    pad = 64 - (len(NPY_MAGIC) + 2 + len(h) + 1) % 64", "    pad = 16 - (len(NPY_MAGIC) + 2 + len(h) + 1) % 16"),
    # --- decide: the plan split, the remap check, run1's tree
    ("dc-uni-not-staged", DC, "    plan += [(i[\"UNI\"][\"path\"], f\"{root}/{st['UNI']}\", i[\"UNI\"][\"sha256\"])]\n", ""),
    ("dc-uni-on-login", DC, '    return src.startswith(CFS_PREFIX) or src == cfg["inputs"]["UNI"]["path"]', "    return src.startswith(CFS_PREFIX)"),
    ("dc-cfs-on-login", DC, '    return src.startswith(CFS_PREFIX) or src == cfg["inputs"]["UNI"]["path"]', '    return src == cfg["inputs"]["UNI"]["path"]'),
    ("dc-plan-check-off", DC, "    if wrong or not plan:", "    if not plan:"),
    ("dc-plan-side-free", DC, '    if side not in ("login", "dtn"):', "    if False:"),
    ("dc-remapped-fields", DC, "[f[1], f[2], f[3], f[5], f[6]] != [a[1], a[2], a[3], a[5], a[6]]", "[f[1], f[3]] != [a[1], a[3]]"),
    ("dc-remapped-hex-off", DC, ' \\\n            or not re.fullmatch(r"[0-9a-f]{64}", f[4]):', ":"),
    ("dc-remapped-one-line", DC, "    if len(rows) != 1:", "    if not rows:"),
    ("dc-remap-args-bound-map", DC, 'i["MAP"]["sha256"], st["map_uni"], i["UNI"]["path"],', 'i["MAP"]["sha256"], f"{root}/{st[\'map\']}", i["UNI"]["path"],'),
    ("dc-tree-must-off", DC, "any(kinds.get(p) != y for p, y in must.items())", "False"),
    ("dc-tree-extra-off", DC, '    if extra:\n        return no(f"run1 holds', '    if False:\n        return no(f"run1 holds'),
    ("dc-tree-dup-off", DC, "    if len(kinds) != len(rows) or any(", "    if any("),
    ("dc-tree-git-dropped", DC, '"deploy/.git": "d", ', ""),
    # --- connect template: the stage route, the remap, drop-run1
    ("t-guard-pin-off", T, 'pin "$GUARD" "$GUARD_SHA"', "true"),
    ("t-remap-pin-off", T, 'pin "$REMAP" "$REMAP_SHA"', "true"),
    ("t-deploy-remote-off", T, 'grep -q "^$REMOTE_SHA " "$OUT/deploy.txt" || refuse 7', "true || refuse 7"),
    ("t-login-runs-remote", T, "stage '$NS' ${LOGIN[*]}\" < \"$GUARD\"", "stage '$NS' ${LOGIN[*]}\" < \"$REMOTE\""),
    ("t-dtn-runs-remote", T, "stage '$NS' ${DTNP[*]}\" < \"$GUARD\"", "stage '$NS' ${DTNP[*]}\" < \"$REMOTE\""),
    ("t-dtn-plan-on-login", T, "\"${SSH[@]}\" \"$DTN\" \"/usr/bin/python3 -I -B - '$RDEP' stage", "\"${SSH[@]}\" \"$HOST\" \"/usr/bin/python3 -I -B - '$RDEP' stage"),
    ("t-remap-on-dtn", T, '"${SSH[@]}" "$HOST" "/usr/bin/python3 -I -B - ${RARGS[*]}"', '"${SSH[@]}" "$DTN" "/usr/bin/python3 -I -B - ${RARGS[*]}"'),
    ("t-remapped-check-off", T, 'python3 -I -B "$DECIDE" remapped "$CONFIG" "$OUT/remap.txt" > "$OUT/remap-check.txt" || refuse 7',
     "true || refuse 7"),
    ("t-run1-check-off", T, 'python3 -I -B "$DECIDE" run1-tree "$OUT/run1-tree.txt" > "$OUT/run1-check.txt" || refuse 7', "true || refuse 7"),
    ("t-run1-gone-off", T, '[ "$(cat "$OUT/drop.txt")" = GONE ] || refuse 7 "run1 is not gone"', "true"),
    ("t-run1-path", T, "RUN1=/pscratch/sd/j/josephrb/ibucov-f-run1", "RUN1=/pscratch/sd/j/josephrb/ibucov-f-run2"),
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
    # --- redeploy (the deploy moved to a new M in place; 2026-12-02)
    ("tp-rd-live-off", T, '[ -z "$live" ] || refuse 5', 'true || refuse 5'),
    ("tp-rd-check-off", T, '[ "$(cat "$OUT/redeploy.txt")" = "$want" ] || refuse 7', 'true || refuse 7'),
    ("tp-rd-detach-dropped", T, "checkout -q --detach '$M'", "checkout -q '$M'"),
    ("tp-rd-fetch-dropped", T, "git -C '$NS/deploy' fetch -q origin; \\", "\\"),
    ("tp-rd-link-ok", T, "test -d '$NS/deploy' && test ! -L '$NS/deploy';", "test -d '$NS/deploy';"),
    ("tp-rd-ssh-unchecked", T, '|| refuse 6 "the redeploy failed; see redeploy.txt and redeploy.err"', '|| true'),
    # --- amendment 2: per-submit job-file name, test ! -L, the local wall
    ("tp-a2-fixed-jobfile", T, 'JOBF="$NS/jobs/ibucovf_pilot-$(date -u +%Y%m%dT%H%M%SZ).sbatch"', 'JOBF="$NS/jobs/ibucovf_pilot.sbatch"'),
    ("tp-a2-no-link", T, r'test ! -L \"\$f\"; test ! -e', r'test ! -e'),
    ("tp-a2-wall-no-term", T, '    kill -TERM "$pid" 2>/dev/null; sleep 10\n', '    sleep 10\n'),
    ("tp-a2-wall-no-kill", T, 'kill -KILL "$pid" 2>/dev/null; fi', 'fi'),
    ("tp-a2-wall-rc", T, 'then return 124; fi', 'then return 0; fi'),
    # --- the jobs module's binding-side pieces
    ("jb-lane-share-sum", J, "        out[k] = max(out.get(k, 0.0), float(s) / LANES / 3600)", "        out[k] = out.get(k, 0.0) + float(s) / LANES / 3600"),
    ("jb-billing-off", J, "    return max(1.0, int(m[1]) / 256) if m else 1.0", "    return 1.0"),
    ("jb-gate-unbilled", J, ' * max(1.0, a.get("nodes", 1.0))', ''),
    ("jb-sbatch-noclobber-off", J, '"set -C", f"export IBUCOVF_DEPLOY={deploy}",', 'f"export IBUCOVF_DEPLOY={deploy}",'),
    # --- the root_6_28 activation (pilot 62426583: `import ROOT` segfaulted in a job that never activated the env)
    ("jb-no-conda-activate", J, """             f'conda activate {CONDA_ENV} || {{ echo "[ibucovf] conda activate failed"; exit 3; }}',\n""", ""),
    ("jb-activate-not-failclosed", J, """f'conda activate {CONDA_ENV} || {{ echo "[ibucovf] conda activate failed"; exit 3; }}'""",
     """f'conda activate {CONDA_ENV}'"""),
    ("jb-hook-not-failclosed", J, """f'hook=$({CONDA} shell.bash hook) || {{ echo "[ibucovf] conda hook failed"; exit 3; }}'""",
     """f'hook=$({CONDA} shell.bash hook) || true'"""),
    ("jb-hook-eval-unchecked", J, """'eval "$hook" || { echo "[ibucovf] conda hook eval failed"; exit 3; }',""", """'eval "$hook" || true',"""),
    ("jb-python-check-off", J, """'test -n "$IBUCOVF_PYTHON" && test "$(command -v python3)" = "$IBUCOVF_PYTHON" '""", """'true '"""),
    ("jb-python-check-unset-ok", J, """'test -n "$IBUCOVF_PYTHON" && test "$(command -v python3)" = "$IBUCOVF_PYTHON" '""",
     """'test -z "$IBUCOVF_PYTHON" || test "$(command -v python3)" = "$IBUCOVF_PYTHON" '"""),
    ("jb-env-via-home", J, 'CONDA_ENV = "/global/homes/j/josephrb/.conda/envs/root_6_28"', 'CONDA_ENV = "$HOME/.conda/envs/root_6_28"'),
    ("jb-noclobber-before-activate", J, '             "set -eo pipefail",\n', '             "set -eo pipefail", "set -C",\n'),
    ("jb-sbatch-sums-off", J, """f"\\"$IBUCOVF_PYTHON\\" -I -B -c '{SUMS_PY}' {out} \\"$SLURM_JOB_ID\\" {names}", """, '"true", '),
    ("jb-sbatch-rc-gate-off", J, """'[ "$rc" = 0 ] || exit 1',""", ""),
    ("jb-sums-overwrite", J, 'os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444', 'os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644'),
    ("jb-sums-short-write", J, 'with os.fdopen(o, \\"wb\\") as f: f.write(\\"\\".join(rows).encode())',
     'os.write(o, \\"\\".join(rows).encode()[:9]); os.close(o)'),
    ("jb-lane-share-lanes", J, "float(s) / LANES / 3600)", "float(s) / 3 / 3600)"),
    ("jb-job-porcelain-unchecked", J, """'st=$(git status --porcelain) || { echo "[ibucovf] git status failed"; exit 3; }',""", """'st=$(git status --porcelain)',"""),
    ("dc-rss-blank-ok", DC, "            if not k > 0:", "            if False:"),
    ("tp-deploy-porcelain-unchecked", T, "set -e; git -C '$NS/deploy' rev-parse HEAD; s=\\$(git -C '$NS/deploy' status --porcelain) || exit 1; echo",
     "set -e; git -C '$NS/deploy' rev-parse HEAD; s=\\$(git -C '$NS/deploy' status --porcelain); echo"),
    ("tp-rd-porcelain-unchecked", T, "      git -C '$NS/deploy' rev-parse HEAD; s=\\$(git -C '$NS/deploy' status --porcelain) || exit 1; echo",
     "      git -C '$NS/deploy' rev-parse HEAD; s=\\$(git -C '$NS/deploy' status --porcelain); echo"),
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
    srcs = {f: open(os.path.join(HERE, f)).read() for f in sorted({m[1] for m in MUTANTS})}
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
