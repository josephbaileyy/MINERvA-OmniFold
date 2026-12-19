#!/usr/bin/env python3
"""Mutants of the F0 gates package (eav139, 2026-12-13).

    python3 -I mutants_f0_gates.py [--only NAME[,NAME...]]        (from a checkout; F0_REPO is set to it)

Each mutant edits ONE anchored line of a COPY of this directory, never the live tree. The copy sits at the same depth
under a private temp root, with prot.txt at its real relative path (f0_gates.py finds the protected list there), and
the tests read the committed sources through F0_REPO. A BASELINE run of the unmutated copy must pass first. A
mutant is KILLED when test_f0_gates.py fails. One line per mutant; the last line is
`MUTANTS killed=<k>/<n> survivors=<names>`. Exit 0 only if the baseline passes and every mutant is killed.
Nothing here is macOS-only: the whole set runs on the hub VM."""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], check=True, stdout=subprocess.PIPE,
                      text=True).stdout.strip()
REL = os.path.relpath(HERE, REPO)
PROT_REL = "docs/orchestration/state/pscratch-listing-20261212/package/prot.txt"
MK, FG, RP, PK = "make_f0_tables.py", "f0_gates.py", "resolve_producers.py", "sbatch_f0_pack.sh"

MUTANTS = [
    # generator
    ("G1-seed-not-cut", MK, 'cut = [put(put(p, "--pseudo-seeds", f"{seed}:{seed}"), "--out", OUT)',
     'cut = [put(p, "--out", OUT)'),
    ("G2-no-precedence", MK, "        i = keep[0]\n        differ", "        i = 0\n        differ"),
    ("G3-threads-not-added", MK, '        pairs = pairs + [("--threads", THREADS)]', "        pairs = pairs"),
    ("G4-fence-blind", MK, "    return sorted({x for t in argv for x in pieces(str(t)) if x.startswith(\"/\") and any(under(x, q) for q in prot)})",
     "    return []"),
    ("G5-unlisted-read-kept", MK, '            need(v in ctx["inplace"], f"{where}: {o} {v} is an absolute read neither staged nor in place")\n'
     '            reads.append({"path": v, "kind": "inplace", "original": v, "sha256": ctx["inplace"][v]})',
     '            reads.append({"path": v, "kind": "inplace", "original": v, "sha256": ctx["inplace"].get(v, "")})'),
    ("G6-fluxfix-pin-unchecked", MK, '            need(ctx["repo_sha"](FLUXFIX_REPO) == FLUXFIX_SHA, f"{FLUXFIX_REPO} is not {FLUXFIX_SHA[:8]}")',
     "            pass"),
    ("G7-pins-unchecked", MK, '        need(hashlib.sha256(raw[k]).hexdigest() == want, f"{SRC[k]} is not {want[:8]} (re-scope)")',
     "        pass"),
    ("G8-nothing-opened", MK, "                    opened = field.endswith(OPENED)", "                    opened = False"),
    ("G9-two-lines-take-first", MK, "    if len(hits) > 1:\n        keep", "    if len(hits) > 2:\n        keep"),
    ("G10-protected-json-ok", MK, '''                    need(not any(under(x, q) for q in prot), f"{cls} {name}: {r['path']} names protected {x}")''',
     "                    pass"),
    # member gate and fence
    ("F1-colon-not-split", FG, '''PIECE = re.compile(r"[=,:;\\s'\\"]+")''', '''PIECE = re.compile(r"[=,;\\s'\\"]+")'''),
    ("F2-under-one-way", FG, '''    return p == q or p.startswith(q.rstrip("/") + "/") or q.startswith(p.rstrip("/") + "/")''',
     '''    return p == q or p.startswith(q.rstrip("/") + "/")'''),
    ("F3-unrecorded-ok", FG, "                elif x not in allowed:\n                    bad.append(x)",
     "                elif x not in allowed:\n                    pass"),
    ("F4-read-records-unfenced", FG, '''        elif any(under(r["path"], q) for q in prot):\n            hit.append(r["path"])''',
     '''        elif False:\n            hit.append(r["path"])'''),
    ("F5-head-unbound", FG, '''         and a[7:k] == ["--code-reference", ref], f"{name}: the wrapper head is not the reproduction head")''',
     '''         or True, f"{name}: the wrapper head is not the reproduction head")'''),
    ("F6-class-unchecked", FG, '''    need(m.get("class") == cls, f"{name} is class {m.get('class')}, not {cls}")''', "    pass"),
    ("F7-ref-anywhere", FG, '''    need(normal(ref) and below(ref, ROOT + "/f0b"),''', '''    need(normal(ref),'''),
    # credit
    ("C1-mode-unchecked", FG, '''    need(st.S_IMODE(s.st_mode) == 0o444, f"{path} is mode {st.S_IMODE(s.st_mode):o}, not 0444")''', "    pass"),
    ("C2-link-followed", FG, "    s = os.lstat(path)\n    need(st.S_ISREG", "    s = os.stat(path)\n    need(st.S_ISREG"),
    ("C3-receipt-verdict-unchecked", FG, '''    need(r.get("schema") == "tapestage-receipt/1" and r.get("verdict") == "PASS" and r.get("dest_top") == root,''',
     '''    need(r.get("schema") == "tapestage-receipt/1" and r.get("dest_top") == root,'''),
    ("C4-receipt-mode-unchecked", FG, '''    p = os.path.join(root, "RECEIPT.json")\n    regular_0444(p)''',
     '''    p = os.path.join(root, "RECEIPT.json")'''),
    ("C5-bank-verdict-any-line", FG, "    m = BANK_VERDICT.fullmatch(lines[-1].strip()) if lines else None",
     "    m = next((BANK_VERDICT.fullmatch(x.strip()) for x in lines if BANK_VERDICT.fullmatch(x.strip())), None)"),
    ("C6-bytes-unhashed", FG, '''    got = sha256_file(path, like=s)\n    need(got == sha, f"{path} hashes to {got[:8]}, not {sha[:8]}")\n    return True''',
     "    return True"),
    ("C7-receipt-list-unchecked", FG, '''        need(listed.get(rel) == sha, f"{path}: RECEIPT.json does not list {rel} at {sha[:8]}")''', "        pass"),
    # sbatch
    ("S1-many-C", FG, '''    need(len(cons) == 1, f"sbatch needs exactly one explicit -C, has {cons}")''',
     '''    need(len(cons) >= 1, f"sbatch needs exactly one explicit -C, has {cons}")'''),
    ("S2-account-unchecked", FG, '''    need(acct == [NODE_ACCOUNT[cons[0]]], f"-C {cons[0]} needs -A {NODE_ACCOUNT[cons[0]]}, has {acct}")''',
     "    pass"),
    # DIR-RULING-F0-CPU-LEG-POOL-1217: no F0 sbatch line on a CPU node or the CPU account; PARAMS and packs gpu only
    ("C1-cpu-leg-cpu-account", FG, 'POOLS = {"cpu": "m3246_g", "gpu": "m3246_g"}', 'POOLS = {"cpu": "m3246", "gpu": "m3246_g"}'),
    ("C2-cpu-node-admitted", FG, 'NODE_ACCOUNT = {"gpu": "m3246_g"}', 'NODE_ACCOUNT = {"gpu": "m3246_g", "cpu": "m3246"}'),
    ("C3-cpu-leg-cpu-node", FG, 'NODE = {"cpu": "gpu", "gpu": "gpu"}', 'NODE = {"cpu": "cpu", "gpu": "gpu"}'),
    ("C4-params-cpu", FG, '    need(pool == "gpu", f"pool {pool!r}: PARAMS may not', '    need(pool in POOLS, f"pool {pool!r}: PARAMS may not'),
    ("C5-packsmoke-cpu", FG, '0.25 node-h (1 node x 0:15)."""\n    need(pool == "gpu",', '0.25 node-h (1 node x 0:15)."""\n    need(pool in POOLS,'),
    ("C6-pack-check-cpu", FG, '    the one given."""\n    need(pool == "gpu",', '    the one given."""\n    need(pool in POOLS,'),
    ("S3-qos-time-unchecked", FG, '''    need(len(qos) == 1 and len(tl) == 1, f"sbatch needs one -q and one -t, has {qos} {tl}")''', "    pass"),
    ("S4-scan-misses-substitution", FG, '''SB_CALL = re.compile(r"(?:^|[\\s;&|(/])sbatch(?=\\s|$)")''',
     '''SB_CALL = re.compile(r"(?:^|[\\s;&|/])sbatch(?=\\s|$)")'''),
    ("S5-options-after-script", FG, "            script = t                                        # the job script; its own arguments follow\n            break",
     "            script = t\n            i += 1\n            continue"),
    # postfetch
    ("P1-object-meta", FG, '''    m = re.fullmatch(r"\\{'descr': '<U(\\d+)', 'fortran_order': False, 'shape': \\(\\), \\}\\s*", head)''',
     '''    m = re.fullmatch(r"\\{'descr': '(?:<U|\\|O)(\\d*)', 'fortran_order': False, 'shape': \\((?:1,)?\\), \\}\\s*", head)'''),
    ("P2-deploy-unchecked", FG, '''    if any(x == "deploy" or x.startswith("deploy-") for x in parts):''', "    if False:"),
    ("P3-prefix-not-component", FG, '''    return p == q or p.startswith(q.rstrip("/") + "/")\n\n\ndef pieces''',
     '''    return p.startswith(q.rstrip("/"))\n\n\ndef pieces'''),
    ("P4-labels-block", FG, '''            row["pass"] = all(x["verdict"] == "clear" for x in row["paths"] if x["blocking"]) and row["code_sha256"] is not None''',
     '''            row["pass"] = all(x["verdict"] == "clear" for x in row["paths"]) and row["code_sha256"] is not None'''),
    ("P5-opened-not-blocking", FG, '''            blocking = set(json_paths(meta)) | {r["path"] for r in m["reads"] if r["kind"] == "indirect" and r.get("opened")}''',
     '''            blocking = set(json_paths(meta))'''),
    ("P6-code-record-optional", FG, '''            row["pass"] = all(x["verdict"] == "clear" for x in row["paths"] if x["blocking"]) and row["code_sha256"] is not None''',
     '''            row["pass"] = all(x["verdict"] == "clear" for x in row["paths"] if x["blocking"])'''),
    # census and job
    ("J1-census-size-only", FG, '''        need(lstat_rec(p) == want, f"{p} changed since the census")''',
     '''        need(lstat_rec(p)["size"] == want["size"], f"{p} changed since the census")'''),
    ("J2-census-dir-listing-unchecked", FG, '''            need(sorted(os.listdir(r["path"])) == census["dirs"].get(r["path"]), f"{r['path']} lists other names")''',
     "            pass"),
    ("J3-preflight-dirs-unchecked", FG, '''        need(dirs[d] == sorted(os.path.basename(p) for p in files if os.path.dirname(p) == d),''',
     '''        need(True or dirs[d] == sorted(os.path.basename(p) for p in files if os.path.dirname(p) == d),'''),
    ("J4-no-post-run-census", FG, '''    census_check(census, m, census["root"])                    # after the rerun-check too: its reads count\n''', ""),
    ("J5-n-checked-free", FG, '''                   and type(doc.get("n_checked")) is int and doc.get("n_checked") == 1)''', "                   )"),
    ("J6-producer-unbound", FG, '''    need(os.path.basename(producer.rstrip("/")) == f"producer-{pc}", f"{producer} is not the table's producer-{pc}")''',
     "    pass"),
    ("J7-out-reused", FG, "    os.mkdir(out, 0o750)", "    os.makedirs(out, 0o750, exist_ok=True)"),
    ("J8-run-rc-ignored", FG, '''            "rerun": "PASS" if (rc == 0 and verdict) else "FAIL", "out": out, "rerun_json": rr}''',
     '''            "rerun": "PASS" if verdict else "FAIL", "out": out, "rerun_json": rr}'''),
    # resolver
    ("R1-records-may-differ", RP, '''        need(prev == cs, f"{k}: members carry different code records ({row['name']})")''', "        pass"),
    ("R2-latest-not-earliest", RP, "    for i in sorted(ok):", "    for i in sorted(ok, reverse=True):"),
    # DIR-RULING-F0-RESOLVER-LINEAGE-1217: the ancestor fallback
    ("L1-candidates-not-ancestors", RP, '"-m", "--full-history", "--no-renames", ref, "--"',
     '"-m", "--full-history", "--no-renames", "--all", "--"'),
    ("L2-latest-ancestor", RP, "    first = ok[0]\n", "    first = ok[-1]\n"),
    ("L3-disjoint-ok", RP, "    need(True not in states[n:],", "    need(True,"),
    ("L4-stray-ok", RP, "    need(not stray,", "    need(True,"),
    ("L5-lineage-unlabelled", RP, '"files": files, "lineage": "second-parent", "merge": merge,',
     '"files": files, "lineage": "first-parent", "merge": merge,'),
    ("L6-no-fallback", RP, "        return resolve_ancestor(repo, ref, files, str(e))", "        raise"),
    ("L7-fallback-first", RP, "        return resolve_first_parent(repo, ref, files)\n    except NoFirstParent",
     "        return resolve_ancestor(repo, ref, files, \"-\")\n    except NoFirstParent"),
    ("L8-interval-runs-past-a-failure", RP, "    n = states.index(False) if False in states else len(states)",
     "    n = len(states)"),
    # read 1 of 7aef9bc9 (findings 1, 3-7, 9)
    ("D1-pkey-not-declared", FG, '    need(k == group_of(cls, name), f"{name}: producer group', '    need(True, f"{name}: producer group'),
    ("D2-roster-groups-free", FG, '    need(grp == GROUP_N, f"the members per producer group', '    need(True, f"the members per producer group'),
    ("D3-production-group-count-free", FG, '            need(n_pk == GROUP_N.get(pk), f"group {pk}', '            need(True, f"group {pk}'),
    ("D4-postfetch-subset", FG, "            roster(t)                         # a PASS covers the whole roster",
     "            pass                              # a PASS covers the whole roster"),
    ("D5-generator-group-free", MK, '            need(k == f0_gates.group_of(m.group(1), n), f"{PRODUCERS}: {k} names {n}, whose',
     '            need(True, f"{PRODUCERS}: {k} names {n}, whose'),
    ("D6-resolver-own-splits", RP, "SPLITS = f0_gates.SPLITS\n", "SPLITS = {}\n"),
    # (no L9: dropping --full-history is EQUIVALENT on git 2.43, whose -m already walks a branch the merge leaves
    # TREESAME; the flag stays as the explicit, version-independent form; test_a_branch_that_restores_the_bytes_...)
    ("L10-octopus-ok", RP, "    need(len(parents) == 2, f\"{merge[:8]} brings", "    need(len(parents) >= 2, f\"{merge[:8]} brings"),
    ("L11-off-line-producer-ok", RP, "    need(first in line, f\"{first[:8]} is not on the first-parent line",
     "    line = line if first in line else [first]\n    need(True, f\"{first[:8]} is not on the first-parent line"),
    ("L12-quoted-tree-paths", RP, '[p for p in git(repo, "ls-tree", "-r", "-z", "--name-only", commit).split("\\0") if p]',
     '[p for p in git(repo, "ls-tree", "-r", "--name-only", commit).split("\\n") if p]'),
    ("T1-transcript-any-rc", RP, '    need(lines[b[0]] == "postfetch rc=0",', '    need(True,'),
    ("T2-transcript-two-blocks", RP, "    need(len(a) == 1 and len(b) == 1 and a[0] < b[0],", "    need(a and b,"),
    ("T3-row-type-unchecked", RP, '        need(isinstance(row, dict) and "postfetch" not in row,', '        need("postfetch" not in row,'),
    ("R3-fail-verdict-ok", RP, '''    need(v["postfetch"] == "PASS", f"the postfetch OUT is {v['postfetch']}, not PASS")''', "    pass"),
    # second-reader fixes (codex-school2 read of ae350dff)
    ("G11-dot-paths-ok", MK, '            need(not odd, f"{cls} {name}: the argv has paths with . or .. components {odd[:3]}")', "            pass"),
    ("G12-precedence-any-option", MK, "        need(set(differ) <= PRECEDENCE_MAY_DIFFER and name in PRECEDENCE_NAMES\n"
     "             and [h[0] for j, h in enumerate(hits) if j != i] == [\"s3r_f4b\"],", "        need(True,"),
    ("G17-precedence-any-name", MK, "        need(set(differ) <= PRECEDENCE_MAY_DIFFER and name in PRECEDENCE_NAMES\n",
     "        need(set(differ) <= PRECEDENCE_MAY_DIFFER\n"),
    ("G13-check-text-mode", MK, '''                with open(p, "rb") as fh:                     # bytes: a CRLF or re-encoded copy differs
                    if fh.read() != text.encode("utf-8"):''',
     '''                with open(p, encoding="utf-8") as fh:
                    if fh.read() != text:'''),
    ("G14-opened-unhashed", MK, '''                        rec["sha256"] = inplace[x]                # preflight hashes it; the census holds it''',
     "                        pass"),
    ("G15-json-nonnormal-ok", MK, '''                    need(normal(x), f"{cls} {name}: {r['path']} names a non-normal path {x!r}")''', "                    pass"),
    ("S6-unknown-option-skipped", FG, '''            raise Refused(f"sbatch option {t!r} is not one this gate knows")''', "            pass"),
    ("S7-scan-word-check-off", FG, "                 and all(c.end() == w.end() for c, w in zip(calls, words)),",
     "                 or True,"),
    ("S8-no-script-ok", FG, '''    need(script is not None, "sbatch line without a job script")''', "    pass"),
    ("C9-dir-link-ok", FG, '''    need(os.path.realpath(path) == os.path.join(os.path.realpath(root), rel),''', '''    need(True or os.path.realpath(path),'''),
    ("C10-fd-unchecked", FG, "        if like is not None:\n            f = os.fstat(fd)", "        if False:\n            f = os.fstat(fd)"),
    ("F8-member-dot-ok", FG, '''    need(not odd, f"{name}: paths with . or .. components {sorted(set(odd))[:3]}")''', "    pass"),
    ("F9-no-concrete-fence", FG, "    concrete_fence(argv + [pw, rr], prot)                       # before anything is written\n", ""),
    ("F10-concrete-protected-ok", FG, '''    need(not hit, f"the concrete argv reaches protected paths {hit[:3]}")''', "    pass"),
    ("P7-nonnormal-clear", FG, '''    if not normal(p):\n        return "not-normal"''', '''    if False:\n        return "not-normal"'''),
    ("P8-empty-record-ok", FG, "    return isinstance(cs, dict) and any(isinstance(v, str) and HEX64.fullmatch(v) for v in cs.values())",
     "    return isinstance(cs, dict)"),
    ("P9-receipt-unpinned", FG, '''    raw = load_pinned(path, RECEIPT_SHA).decode()                 # ops' 1123db85 receipt, and no other''',
     '''    raw = open(path, encoding="utf-8").read()'''),
    ("P10-short-meta-crashes", FG, '''    need(len(raw) >= 12 and raw[:6] == b"\\x93NUMPY", f"{path}: meta is not .npy")''',
     '''    need(raw[:6] == b"\\x93NUMPY", f"{path}: meta is not .npy")'''),
    ("J9-no-ctime", FG, '''"ctime_ns": s.st_ctime_ns, ''', ""),
    ("J10-opened-not-counted", FG, '''    return r["kind"] in ("staged", "inplace") or (r["kind"] == "indirect" and r.get("opened") is True)''',
     '''    return r["kind"] in ("staged", "inplace")'''),
    ("J11-head-unchecked", FG, '''    need(got_head == pc and clean, f"{producer} is at {got_head} (clean={clean}), not a clean {pc}")''', "    pass"),
    ("J12-stale-rerun-ok", FG, '''    need(not os.path.lexists(rr), f"{rr} exists before the run")''', "    pass"),
    ("J13-n-checked-bool", FG, '''                   and type(doc.get("n_checked")) is int and doc.get("n_checked") == 1)''',
     '''                   and doc.get("n_checked") == 1)'''),
    ("J14-credit-cli-no-dirs", FG, '''        elif r["kind"] == "staged-dir":
            names = sorted(''', '''        elif False:
            names = sorted('''),
    ("R4-renames-followed", RP, '''"--first-parent", "-m", "--no-renames", ref,''', '''"--first-parent", "-m", ref,'''),
    ("R5-nominee-unverified", RP, "        if verify(repo, hist[i], files):", "        if True:"),
    ("R6-failed-row-ok", RP, '''        need(row.get("pass") is True, f"{row.get('name')}: the row did not pass")''', "        pass"),
    ("R7-digests-only-compared", RP, "        prev = whole.setdefault(k, cs)\n        need(prev == cs,",
     "        prev = whole.setdefault(k, files)\n        need(prev == files,"),
    ("R8-verdict-uncounted", RP, '''    need(rows and v.get("n") == len(rows) and v.get("failed") == 0, "the verdict line does not count these rows")''',
     "    pass"),
    ("R9-run-spans-gap", RP, "        if not verify(repo, hist[b], files):", "        if False:"),
    # round 2 (codex-school2 re-read of 1712392c)
    ("S9-continuation-unjoined", FG, "    text = re.sub(r\"\\\\\\n\", \"\", text)", "    pass"),
    ("S10-quote-split-name-ok", FG, "            need(len(words) == len(calls) == len(SB_WORD.findall(flat))",
     "            need(len(words) == len(calls)"),
    ("S11-eval-ok", FG, "            need(not re.search(r\"(?:^|[\\s;&|(])eval(?=\\s|$)\", line),", "            need(True,"),
    ("S12-expansion-ok", FG, "                need(not any(expands(w, q) for w, q in wq[1:si + 1]),", "                need(True,"),
    ("C11-bank-total-free", FG, "files=701 bytes=71581937610 copied=", "files=701 bytes=\\d+ copied="),
    ("C12-bank-sum-free", FG, "    return m is not None and int(m.group(1)) + int(m.group(2)) == 701", "    return m is not None"),
    ("C13-cli-verdict-unpinned", FG, "                need(a.expect_bank_verdict_sha256, \"--bank-verdict needs --expect-bank-verdict-sha256\")\n"
     "                bv = load_pinned(a.bank_verdict, a.expect_bank_verdict_sha256).decode()",
     "                bv = open(a.bank_verdict, encoding=\"utf-8\").read()"),
    ("F11-out-sibling-ok", FG, "    return x == \"{OUT}\" or (x.startswith(\"{OUT}/\") and all(",
     "    return x.startswith(\"{OUT}\") or (x.startswith(\"{OUT}/\") and all("),
    ("F12-fence-after-mkdir", FG, "    concrete_fence(argv + [pw, rr], prot)                       # before anything is written\n"
     "    os.mkdir(out, 0o750)", "    os.mkdir(out, 0o750)\n    concrete_fence(argv + [pw, rr], prot)"),
    ("J15-wrapper-rerun-json-ok", FG, "    need(not os.path.lexists(rr), f\"{rr} appeared during the wrapper's run\")\n", ""),
    ("J16-hash-race-ok", FG, "                need(lstat_rec(r[\"path\"]) == rec, f\"{r['path']} changed while it was hashed\")\n", ""),
    ("J17-credit-race-ok", FG, "        need(lstat_rec(dest) == rec, f\"{dest} changed while it was credited\")\n", ""),
    ("G16-out-sibling-gen", MK, "    return x == OUT or (x.startswith(OUT + \"/\") and all(",
     "    return x.startswith(OUT) or (x.startswith(OUT + \"/\") and all("),
    ("G18-relative-opened-ok", MK, "                    need(isinstance(x, str) and normal(x), f\"{cls} {name}: {r['path']} {field} opens",
     "                    need(True, f\"{cls} {name}: {r['path']} {field} opens"),
    ("R10-counts-free", RP, "    need(count == expected, f\"the rows per class are {count}, not {expected}\")", "    pass"),
    ("R11-duplicates-ok", RP, "        need(row.get(\"name\") not in names, f\"{row.get('name')} appears twice\")", "        pass"),
    # KI-128: the tape-component predicate at use
    ("T1-tape-credited", FG, "    need(tape_free(path) and tape_free(os.path.realpath(path)),", "    need(True,"),
    ("T2-tape-given-only", FG, "    need(tape_free(path) and tape_free(os.path.realpath(path)),", "    need(tape_free(path),"),
    ("T3-tape-substring", FG, "    return TAPE_COMPONENT not in p.split(\"/\")", "    return TAPE_COMPONENT not in p"),
    # step 4: params, production lines, the packed smoke
    ("P1-pack-unbounded", FG, "type(k) is int and 1 <= k <= PACK_MAX[pool]", "type(k) is int and 1 <= k"),
    ("P2-tl-margin-free", FG, '    need(tls >= TL_MARGIN * wall,', "    need(True,"),
    ("P3-extra-fields-ok", FG, '    need(set(p) == {"schema", "pool",', '    need(set(p) >= {"schema", "pool",'),
    ("P4-need-kib-any", FG, 'need(type(p["need_kib"]) is int and p["need_kib"] > 0,', "need(True,"),
    ("P5-verdict-path-anywhere", FG, ' and sv.startswith("docs/orchestration/state/"),', ','),
    ("P6-producer-unresolved", FG, '    need(isinstance(pc, str) and re.fullmatch(r"[0-9a-f]{40}", pc) is not None,',
     "    need(True,"),
    ("P7-count-free", FG, '        need(n_cls == CLASSES[cls]["n"],', "        need(True,"),
    ("P8-cover-free", FG, '    need(len(lines) <= 999 and sorted(covered) == sorted(m["name"] for m in table["members"]),',
     "    need(True,"),
    ("P9-k1-packed", FG, ' pool] if k == 1 else', ' pool] if k == 0 else'),
    ("P10-qos-debug", FG, '"-q", "regular", "-t", tl,', '"-q", "debug", "-t", tl,'),
    ("P11-packsmoke-not-smoke-first", FG, "    chunk = (names[i:] + names[:i])[:PACK_MAX[pool]]",
     "    chunk = names[:PACK_MAX[pool]]"),
    ("P12-node-h-halved", FG, '"node_h_max": round(len(lines) * tl_s(tl) / 3600, 4)',
     '"node_h_max": round(len(lines) * tl_s(tl) / 7200, 4)'),
    ("P13-chunk-overlap", FG, "            chunk = names[i:i + k]\n", "            chunk = names[i:i + k + 1]\n"),
    ("P14-pack-script-pool", FG, '["{PW}/job/sbatch_f0_pack.sh", "{PW}", "{M}", pc, pool, *chunk]',
     '["{PW}/job/sbatch_f0_pack.sh", "{PW}", "{M}", pc, *chunk]'),
    # read 3 of c4d0a6d6 (findings 1, 2, 3, 6, 7, 8)
    ("P15-node-h-exact-halved", FG, '"node_h_exact": f"{len(lines) * tl_s(tl)}/3600"',
     '"node_h_exact": f"{len(lines) * tl_s(tl)}/7200"'),
    ("P16-seconds-ok", FG, "    need(tls % 60 == 0 and tls > 0,", "    need(tls > 0,"),
    ("P17-verdict-not-pass", FG, '    need(v["verdict"] == "PASS",', "    need(True,"),
    ("P18-verdict-other-pool", FG, '    need(v["pool"] == pool,', "    need(True,"),
    ("P19-verdict-partial-pack", FG, '    need(v["pack"] == PACK_MAX[pool] and v["members"] == ps["members"],', "    need(True,"),
    ("P20-walls-any", FG, "         all(type(x) in (int, float) and math.isfinite(x) and x > 0 for x in w.values()),",
     "         True,"),
    ("P21-fetch-any", FG, '    need(isinstance(v["fetch"], str) and FETCH_REF.fullmatch(v["fetch"]) is not None,', "    need(True,"),
    ("P22-dup-names-ok", FG, '    need(len(set(allnames)) == len(allnames), "the table names a member twice")', "    pass"),
    ("P23-production-not-held", FG, 'a = ["sbatch", "--parsable", "--hold", "-A", POOLS[pool], "-C", pool, "-q", "regular"',
     'a = ["sbatch", "--parsable", "-A", POOLS[pool], "-C", pool, "-q", "regular"'),
    ("P24-verdict-unpinned", FG, '    v = json.loads(load_pinned(verdict_path, p["smoke_verdict_sha256"]))',
     '    v = json.loads(open(verdict_path, "rb").read())'),
    ("K1-pack-mixed-classes", FG, '    need(len(classes) == 1,', "    need(True,"),
    ("K2-pack-wrong-producer", FG, '    need(producer_of(table, member(table, names[0])) == pc,', "    need(True,"),
    ("K3-pack-dups", FG, "    need(1 <= len(names) <= PACK_MAX[pool] and len(set(names)) == len(names),",
     "    need(1 <= len(names) <= PACK_MAX[pool],"),
    ("J18-in-step-still-srun", FG, "    rc = run([*([] if in_step else SRUN),", "    rc = run([*SRUN,"),
    ("K4-pack-no-packcheck", PK, 'python3 -I -B "$W/$PKG/f0_gates.py" packcheck', ': python3 -I -B "$W/$PKG/f0_gates.py" packcheck'),
    ("K5-pack-no-rc-file", PK, '''    printf 'rc=%s end=%s\\n' "$r" "$(date -u +%FT%TZ)" > "$ST/.member-$POOL-$NAME.rc.tmp" \\''', "    false \\"),
    ("K6-pack-missing-status-ok", PK, '  st=$(cat "$ST/member-$POOL-$NAME.rc" 2>/dev/null) && [[ $st =~',
     '  st=$(cat "$ST/member-$POOL-$NAME.rc" 2>/dev/null); [[ -z $st || $st =~'),
    ("K9-pack-no-outer-srun", PK, '  ( srun --exact -n1 -c 32 --mem 56G --gres=none python3 -I -B "$W/$PKG/f0_gates.py" job',
     '  ( python3 -I -B "$W/$PKG/f0_gates.py" job'),
    ("K10-pack-status-prefix-ok", PK, r'[[ $st =~ ^rc=0\ end=[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]]', r'[[ $st =~ ^rc=0\ end= ]]'),
    # read 4 of c897a5d5, finding 1 (BLOCKER): the walls re-derived from the packed smoke's committed fetch
    ("P25-fetch-walls-unchecked", FG, '    need(w == got, f"the verdict', '    need(True, f"the verdict'),
    ("P26-fetch-sacct-any", FG, '    need(any(x.startswith(jid + b"|" + name + b"|COMPLETED|0:0|") for x in text),', "    need(True,"),
    ("P27-fetch-member-rc-any", FG, r'm = re.fullmatch(rb"rc=0 end=([0-9TZ:-]+)\n", body or b"")',
     r'm = re.fullmatch(rb"rc=[0-9]+ end=([0-9TZ:-]+)\n", body or b"")'),
    ("P28-fetch-error-ok", FG, '    need(not any(x.startswith(b"FETCH-ERROR") for x in text),', "    need(True,"),
    ("P29-fetch-pack-rc-any", FG, r'    need(any(re.fullmatch(rb"pack rc=0 end=\S+", x) for x in olines),', "    need(True,"),
    # DIR-RULING-F0-FETCH-REGEX-1218: the bound line in fetch_f0.sh:129's real form, and the rest of smoke_fetch_walls
    ("P30-fetch-bound-suffix-optional", FG, r'bound to this PW \(members ([^)]*)\)", x) for x in text]',
     r'bound to this PW(?: \(members ([^)]*)\))?", x) for x in text]'),
    ("P31-fetch-bound-members-unchecked", FG, '    need(bound[0].group(3) == " ".join(f"{pool}:{m}" for m in members).encode(),',
     "    need(True,"),
    ("P32-fetch-bound-twice-ok", FG, "    need(len(bound) == 1 and bound[0].group(2) == name,", "    need(len(bound) >= 1 and bound[0].group(2) == name,"),
    ("P33-fetch-bound-name-any", FG, "    need(len(bound) == 1 and bound[0].group(2) == name,", "    need(len(bound) == 1,"),
    ("P34-fetch-any-pw", FG, r'PW=\S*/eav139-f0-packsmoke-[0-9]{8}T[0-9]{6}Z", text[0]),', r'PW=\S*/eav139-f0-[a-z]+-[0-9]{8}T[0-9]{6}Z", text[0]),'),
    ("P35-fetch-end-rc-any", FG, r'need(re.fullmatch(rb"end=\S+ rc=0", text[-1])', r'need(re.fullmatch(rb"end=\S+ rc=[0-9]+", text[-1])'),
    ("P36-fetch-start-members-any", FG, r'rb" members=" + re.escape(" ".join(members).encode()) +', r'rb" members=\S.*" +'),
    ("K7-pack-member-not-in-step", PK, '      --pool "$POOL" --pw "$PW" --wrapper-root "$W" --producer "$PROD" --in-step > "$PW/logs/member-$POOL-$NAME.log" 2>&1',
     '      --pool "$POOL" --pw "$PW" --wrapper-root "$W" --producer "$PROD" > "$PW/logs/member-$POOL-$NAME.log" 2>&1'),
    ("K8-pack-old-status-ok", PK, '  [ ! -e "$ST/member-$POOL-$NAME.rc" ] || stop', '  true || stop'),
]


def run_tests(base, d):
    env = dict(os.environ, F0_REPO=REPO)
    tmp = tempfile.mkdtemp(prefix="f0gm-", dir=os.environ.get("TMPDIR"))
    env["TMPDIR"] = tmp
    try:
        r = subprocess.run([sys.executable, "-I", os.path.join(d, "test_f0_gates.py")], cwd=d, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, env=env, timeout=900)
        return r.returncode, r.stdout.strip().splitlines()[-1:]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def copy_dir():
    base = os.path.realpath(tempfile.mkdtemp(prefix="f0gmc-", dir=os.environ.get("TMPDIR")))
    d = os.path.join(base, REL)
    shutil.copytree(HERE, d, ignore=shutil.ignore_patterns("__pycache__", "mutant-runs"))
    os.makedirs(os.path.dirname(os.path.join(base, PROT_REL)))
    shutil.copy2(os.path.join(REPO, PROT_REL), os.path.join(base, PROT_REL))
    return base, d


def main(argv):
    only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or (only and not only <= set(names)):
        print("--only names unknown mutants, or two mutants share a name")
        return 2
    base, d = copy_dir()
    try:
        rc, tail = run_tests(base, d)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print(f"BASELINE rc={rc} {tail}", flush=True)
    if rc != 0:
        print("MUTANTS baseline failed; nothing run")
        return 2
    killed, surv, n = 0, [], 0
    for name, f, old, new in MUTANTS:
        if only and name not in only:
            continue
        n += 1
        base, d = copy_dir()
        try:
            p = os.path.join(d, f)
            src = open(p).read()
            if src.count(old) != 1:
                print(f"{name} ANCHOR-MISSING (count {src.count(old)})", flush=True)
                surv.append(name)
                continue
            with open(p, "w") as fh:
                fh.write(src.replace(old, new))
            rc, tail = run_tests(base, d)
        finally:
            shutil.rmtree(base, ignore_errors=True)
        state = "KILLED" if rc != 0 else "SURVIVED"
        killed += rc != 0
        if rc == 0:
            surv.append(name)
        print(f"{name} {state} rc={rc} {tail}", flush=True)
    print(f"MUTANTS killed={killed}/{n} survivors={','.join(surv) or '-'}")
    return 0 if killed == n else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
