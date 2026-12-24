#!/usr/bin/env python3
"""Mutants of the F0 pre-verdict gate (D02; eav139, 2026-12-19).

    python3 -I mutants_f0_preverdict.py [--only NAME[,NAME...] | --only __baseline_only__] [--anchors]

Each mutant edits ONE anchored span of f0_preverdict.py in a COPY of this directory (same depth under a private temp
root), never the live tree. test_f0_preverdict.py runs from the copy with F0_REPO = this checkout, read only (the
committed receipts and tables). A BASELINE run of the unmutated copy must pass first. A mutant is KILLED when the
tests fail (unittest -f: its first failing test ends that mutant's run). One line per mutant; the last line is `MUTANTS killed=<k>/<n> survivors=<names>`. Exit 0 only if the
baseline passes and every mutant is killed. `--anchors` only counts each anchor in the live file (exit 0 if each
occurs once) and runs nothing."""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], check=True, stdout=subprocess.PIPE,
                      text=True).stdout.strip()
REL = os.path.relpath(HERE, REPO)
PV = "f0_preverdict.py"

MUTANTS = [
    ('V1-fetch-pin', '    if sha(raw) != fetch_pin:', '    if False:'),
    ('V2-submit-pin', '    if sha(sraw) != submit_pin:', '    if False:'),
    ('V3-members-table-pin', '    if sha(traw) != table_sha:', '    if False:'),
    ('V4-rc-file', '    if rc_txt.strip() != b"0":', '    if False:'),
    ('V5-end-rc', '    if fetch["end_rc"] != 0:', '    if False:'),
    ('V6-errors-ignored', '    for k in ("errors", "skipped", "problems"):', '    for k in ("skipped", "problems"):'),
    ('V7-unparsed-ignored', '    for k in ("errors", "skipped", "problems"):', '    for k in ("errors", "skipped"):'),
    ('V8-jobids-unchecked', '    if jpairs != [(i, sub["pairs"][i]) for i in sub["order"]]:', '    if False:'),
    ('V9-roster-unchecked', '    if bound_names != names:', '    if False:'),
    ('V10-bound-twice-ok', '    if other_pool or multi:', '    if other_pool:'),
    ('V11-unparsed-line-ok', '        out["problems"].append(f"an unparsed line: {line[:80]!r}")', '        pass'),
    ('V12-job-pair-unchecked', '        if sub["pairs"].get(job) is None:', '        if False:'),
    ('V13-steps-unchecked', '        if any(r[2:4] != ["COMPLETED", "0:0"] for r in rows):', '        if False:'),
    ('V14-status-any-rc', 'STATUS = re.compile(rb"rc=0 end=', 'STATUS = re.compile(rb"rc=[0-9] end='),
    ('V15-run-rc-unchecked', '                and is_int(summ["rerun_rc"], 0) and is_int(summ["run_rc"], 0)):', '                and is_int(summ["rerun_rc"], 0)):'),
    ('V16-summary-out-unchecked', 'summ["pool"] == POOL and summ["out"] == f"{pw}/{d}"', 'summ["pool"] == POOL'),
    ('V17-rerun-line-unchecked', 'set(q) == {"rerun", "n_checked"} and q["rerun"] == "PASS"', 'set(q) == {"rerun", "n_checked"}'),
    ('V18-writer-rc-unchecked', 'and e0[f"ens_{w}"] == "PASS" and is_int(e0["writer_rc"], 0) and e0["complete"] == "1/1"', 'and e0[f"ens_{w}"] == "PASS" and e0["complete"] == "1/1"'),
    ('V19-result-rc-unchecked', 'and is_int(r0.get("rc"), 0) and r0.get("out") == prod', 'and r0.get("out") == prod'),
    ('V20-out-extra-ok', '    if set(under) != want:', '    if not want <= set(under):'),
    ('V21-stem-job-unchecked', '    elif sjob != job:', '    elif False:'),
    ('V22-tsv-unchecked', '    mok = mf == f"{prod}\\t{ref[\'sha256\']}\\n".encode()', '    mok = mf is not None'),
    ('V23-file-off-manifest-ok', '    if man != (digest, len(body)):', '    if False:'),
    ('V24-saved-unchecked', 'r.get("saved_sha256") == ref["sha256"]', 'ref["sha256"]'),
    ('V25-refs-table-unchecked', '        == repo["refs"].get(ref.get("staged")),', '        == ref["sha256"],'),
    ('V26-remade-unchecked', '        and remade == product_sha,', '        and True,'),
    ('V27-member-set-unchecked', '"member_set": doc.get("member_set") == {"missing": [], "extra": []},', '"member_set": True,'),
    ('V28-members-equal-unchecked', '        "members_equal": r.get("members_equal") is True,', '        "members_equal": True,'),
    ('V29-empty-arrays-ok', '"arrays": isinstance(arrays, dict) and set(arrays) == ARRAYS[w] and all(', '"arrays": isinstance(arrays, dict) and all('),
    ('V30-presence-unchecked', ' is True and r.get("per_run_presence_differs") == [],', ' is True,'),
    ('V31-a3-unchecked', '        "a3": r.get("a3") == {},', '        "a3": True,'),
    ('V32-path-fields-any', '    if not isinstance(pc, dict) or set(pc) != set(want):', '    if not isinstance(pc, dict):'),
    ('V33-path-read-unchecked', '                and e["sha256"] == e["remade_sha256"] == byp.get(val)):', '                and e["sha256"] == e["remade_sha256"]):'),
    ('V34-path-moved-ok', 'e["saved_path"] == e["remade_path"] == val', 'e["remade_path"] == val'),
    ('V35-one-row-any', '        "one row of the product": bool(r) and r.get("product") == prod,', '        "one row of the product": bool(r),'),
    ('V36-definition-unchecked', '"definition": run.get("definition") == "135",', '"definition": True,'),
    ('V37-mode-unchecked', '"mode": run.get("mode") == "reproduction",', '"mode": True,'),
    ('V38-class-unchecked', '"class": run.get("class") == repo["t"].get("class_name"),', '"class": True,'),
    ('V39-argv-unchecked', '    aok = bool(want_argv) and run.get("writer_argv") == want_argv', '    aok = True'),
    ('V40-side-digest-unchecked', '           and s0.get("product_sha256") == dig["product"] and s0.get("side") == side', '           and s0.get("side") == side'),
    ('V41-guard-rows-unchecked', '            and len(rows) == 1 and isinstance(rows[0], dict) and set(rows[0]) == GUARD_ROW_KEYS):', '            and len(rows) >= 1 and isinstance(rows[0], dict)):'),
    ('V42-unexpected-ok', 'and all(crow[0][k] is True for k in COMPLETE_TRUE) and comp["unexpected_products"] == [],', 'and all(crow[0][k] is True for k in COMPLETE_TRUE),'),
    ('V43-job-unchecked', '"job": job is not None and isinstance(run.get("slurm_job"), str) and run["slurm_job"] == job,', '"job": True,'),
    ('V44-refused-absent-ok', '"refused": "refused" in run and run.get("refused") is None', '"refused": run.get("refused") is None'),
    ('V45-argv-last-separator', '    return a[a.index("--") + 1:] if "--" in a else []', '    return a[len(a) - a[::-1].index("--"):] if "--" in a else []'),
    ('V46-path-not-the-argv', 'e["saved_path"] == e["remade_path"] == val', 'e["saved_path"] == e["remade_path"]'),
    ('V47-guard-reference-unbound', '    if not (isinstance(cref, str) and cref == x["reference"]["staged"] and r["reference"] == cref.rsplit("/", 1)[-1]):', '    if not isinstance(cref, str):'),
    ('V48-guard-files-not-producer', '        if len(hits) != 1 or git_blob(repo, pc, hits[0]) != v:', '        if len(hits) != 1:'),
    ('V49-code-at-m-unchecked', '        if mc is None or cs.get(k) is None or cs[k] != git_blob(repo, mc, path):', '        if mc is None or cs.get(k) is None:'),
    ('V50-guard-differ-unchecked', '    if not (r["pass"] is True and r["differ"] == {} and isinstance(files, dict) and files', '    if not (r["pass"] is True and isinstance(files, dict) and files'),
    ('V51-guard-nfiles-unchecked', '            and is_int(r["n_files"], len(files))', '            and True'),
    ('V52-done-unchecked', '    rep.add("R-DONE", name, *done_ok(fetch, rel, dig, stem, prod, side))', '    rep.add("R-DONE", name, True, "")'),
    ('V53-sums-unchecked', '    if sbody != sums:', '    if False:'),
    ('V54-done-products-unchecked', '            and done["verdict"] == "PASS" and done["products"] == products', '            and done["verdict"] == "PASS"'),
    ('V55-done-sums-digest-unchecked', 'and done["sha256sums_sha256"] == dig["sums"]', 'and True'),
    ('V56-side-npz-unchecked', '           and dig["side"] is not None and s0.get("side_sha256") == dig["side"])', '           and True)'),
    ('V57-inputs-after-unchecked', '    elif not (run.get("input_check") == REPRO_CHECK and run.get("inputs_after") == REPRO_CHECK', '    elif not (run.get("input_check") == REPRO_CHECK'),
    ('V58-input-check-unchecked', '    elif not (run.get("input_check") == REPRO_CHECK and run.get("inputs_after") == REPRO_CHECK', '    elif not (run.get("inputs_after") == REPRO_CHECK'),
    ('V59-census-count-unchecked', '            if not (summ and is_int(summ.get("census_files"), len(paths))):', '            if False:'),
    ('V60-absent-field-unchecked', '            if not (isinstance(e, dict) and set(e) == {"pass", "why"} and e["pass"] is True', '            if False and (isinstance(e, dict) and set(e) == {"pass", "why"} and e["pass"] is True'),
    ('V61-is-int-loose', '    return type(x) is int and (v is None or x == v)', '    return isinstance(x, (int, float)) and (v is None or x == v)'),
    ('V62-writer-rc-loose', '"writer_rc": is_int(run.get("writer_rc"), 0),', '"writer_rc": run.get("writer_rc") == 0,'),
    ('V63-pack-steps-unchecked', '        want = {job, f"{job}.batch", f"{job}.extern", *(f"{job}.{i}" for i in range(packed))}', '        want = set(ids)'),
    ('V64-base-row-name-unchecked', '        if not any(r[0] == job and r[1] == sub["pairs"].get(job) for r in rows):', '        if False:'),
    ('V65-sbatch-pack-unchecked', '            if smems != ms or mc != (sub["m"][0] if len(sub["m"]) == 1 else None) or pool != POOL \\', '            if pool != POOL \\'),
    ('V66-jobs-tsv-unchecked', '                    or len(xs) != len(ms) or len(cp) != 1 or jrows is None or jrows.get(jn) != next(iter(cp)) \\', '                    or len(xs) != len(ms) or len(cp) != 1 \\'),
    ('V67-status-time-unchecked', '            datetime.datetime.strptime(st.group(1).decode(), "%Y-%m-%dT%H:%M:%S")', '            pass'),
    ('V68-log-line-count-unchecked', '        if len(js) != 4:', '        if False:'),
    ('V69-result-keys-loose', '        if not (len(res) == 1 and set(r0) == RESULT_KEYS[w] and', '        if not (len(res) == 1 and'),
    ('V70-fetch-order-unchecked', '        if p < phase:', '        if False:'),
    ('V71-text-after-end-ok', '        if phase == PH_END:\n', '        if False:\n'),
    ('V72-manifest-utf8-loose', '                rel = r.group(3).decode("utf-8") if r else None', '                rel = r.group(3).decode("utf-8", "replace") if r else None'),
    ('V73-file-grammar-unchecked', '        if not okf:\n', '        if False:\n'),
    ('V74-rr-file-owner-unchecked', '            okf = who in names and owners.get(f"{POOL}:{who}") is not None', '            okf = True'),
    ('V75-submitted-not-last-ok', '    if len(subm) != 1 or not lines or SUB_TAGS[b"SUBMITTED"].fullmatch(lines[-1]) is None:', '    if len(subm) != 1:'),
    ('V76-first-last-unchecked', '    if (pairs[0][0], pairs[-1][0]) != (first, last) or (min(ids), max(ids)) != (int(first), int(last)):', '    if False:'),
    ('V77-census-unchecked', 'and pdoc["preflight"] == "OK" and pdoc["census_sha256"] == census and is_int(pdoc["files"])', 'and pdoc["preflight"] == "OK" and is_int(pdoc["files"])'),
    ('V78-producers-unchecked', '    if set(sub["producers"]) != set(pcmap) or any(', '    if False and any('),
    ('V79-wrapper-unchecked', '    if len(sub["m"]) != 1 or sub["wrapper"] != ("[]", sub["m"][0]):', '    if len(sub["m"]) != 1:'),
    ('V80-runrec-missing-ok', '    if fetch["runrec"] is None:\n        rrok, rrwhy = False,', '    if fetch["runrec"] is None:\n        rrok, rrwhy = True,'),
    ('V81-runrec-counts-unreconciled', '        rrok = (fetch["runrec"] == (len(rr_files), rr_bytes) and len(rr_files) == 3 * len(names)', '        rrok = (len(rr_files) == 3 * len(names)'),
    ('V82-runrec-total-unchecked', '        rrok = (fetch["runrec"] == (len(rr_files), rr_bytes) and len(rr_files) == 3 * len(names)', '        rrok = (fetch["runrec"] == (len(rr_files), rr_bytes)'),
    ('V83-runrec-cap-unchecked', '                and all(len(fetch["files"][r][1]) < RR_CAP for r in rr_files))', '                )'),
    ('V84-bind-not-the-members', "bind={sha(''.join(b + chr(10) for b in binds).encode())}", 'bind={sha(raw)}'),
    ('V85-commit-presence-unchecked', '        if not is_commit(repo_root, c):     # R-CODE could only fail', '        if False:     # R-CODE could only fail'),
    ('V86-code-not-the-gate', 'GATE-RESULT code={sha(Path(__file__).read_bytes())}', 'GATE-RESULT code={sha(raw)}'),
    ('V87-member-not-product-stem', '        if x.get("product") != f"{x[\'name\']}.npz":', '        if False:'),
    # the delta read of 2189f870 (9 BLOCKER, 5 MAJOR): each fix reverted alone
    ('V88-guard-not-the-group-record', '            and files == grp.get("files")):', '            ):'),
    ('V89-wrapper-extra-key-ok', '    if not (isinstance(cs, dict) and set(cs) == set(own)', '    if not (isinstance(cs, dict) and set(own) <= set(cs)'),
    ('V90-wrapper-union-b-missing-ok', '    own = {**WRAPPER_CODE, wrapper.rsplit("/", 1)[-1]: wrapper}', '    own = {**{k: v for k, v in WRAPPER_CODE.items() if k in (cs or {})}, wrapper.rsplit("/", 1)[-1]: wrapper}'),
    ('V91-census-dir-name-not-read-set-ok', '            if miss:            # with the names distinct', '            if False:            # with the names distinct'),
    ('V92-census-path-twice-ok', '        elif len({p for p, _ in paths}) != len(paths):', '        elif False:'),
    ('V93-repo-read-unchecked', '            if r.get("kind") == "repo" and not (isinstance(r.get("sha256"), str)', '            if False and not (isinstance(r.get("sha256"), str)'),
    ('V94-anchor-manifest-unchecked', '    diff = [k for k in keys if dig[k] is None or am.get(rel[k], (None,))[0] != dig[k]]', '    diff = []'),
    ('V95-anchor-job-stdout-unchecked', '    jbad = [k for k in ("product", "done", "sums", "rerun", "tsv") if seen.get(f"{pw}/{rel[k]}") != [dig[k]]]', '    jbad = []'),
    ('V96-absence-flag-loose', 'set(e) == {"pass", "why"} and e["pass"] is True', 'set(e) == {"pass", "why"} and e["pass"] == True'),
    ('V97-completion-flags-unchecked', 'and all(crow[0][k] is True for k in COMPLETE_TRUE) and comp["unexpected_products"] == [],', 'and crow[0]["pass"] is True and comp["unexpected_products"] == [],'),
    ('V98-completion-stop-unchecked', 'and crow[0]["product"] == prod and crow[0]["stop"] is False', 'and crow[0]["product"] == prod'),
    ('V99-origins-nested-unchecked', '"module_origins_after": origins_ok(mo, run.get("producer_repo"))}', '"module_origins_after": isinstance(mo, dict) and mo.get("pass") is True}'),
    ('V100-origin-path-unchecked', '    return all(isinstance(k, str) and isinstance(v, str) and v.startswith(producer_repo + "/")', '    return all(isinstance(k, str) and isinstance(v, str)'),
    ('V101-indented-record-ignored', '        if ln.lstrip(b" \\t\\r")[:1] in (b"{", b"["):', '        if ln[:1] == b"{":'),
    ('V102-result-types-unchecked', '                and all(typed(r0[k], RESULT_TYPES[k]) for k in r0)):', '                and True):'),
    ('V103-non-finite-number-ok', 'parse_constant=const, parse_float=num)', 'parse_constant=const)'),
    ('V104-plan-unchecked', '    if pbad:\n        rbad.append(pbad)', '    if False:\n        rbad.append(pbad)'),
    ('V105-plan-digest-unchecked', '    if sha(b) != sub["plan_sha"]:', '    if False:'),
    ('V106-jobids-manifest-unchecked', '        fbad.append("jobids.txt\'s printed digest and size are not its MANIFEST row")', '        pass'),
    ('V107-jobids-order-unchecked', '    if jpairs != [(i, sub["pairs"][i]) for i in sub["order"]]:', '    if jpairs is None or dict(jpairs) != sub["pairs"]:'),
    ('V108-launcher-pw-unchecked', '    if launch_pw[0] != pw:', '    if False:'),
    ('V109-bare-tag-ignored', '        tag = b\'{"preflight"\' if ln.startswith(b\'{"preflight"\') else word if word in SUB_TAGS else None', '        tag = next((t for t in SUB_TAGS if ln.startswith(t + (b"" if t.startswith(b"{") else b" "))), None)'),
    ('V110-preflight-count-unchecked', 'and isinstance(census.get("files"), dict) and len(census["files"]) == sub["census_files"]):', 'and isinstance(census.get("files"), dict)):'),
    ('V111-preflight-path-unchecked', 'and pdoc["files"] > 0 and pdoc["census"] == f"{pw}/census.json"):', 'and pdoc["files"] > 0):'),
    ('V112-replace-refs-honoured', '    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)\n    return subprocess.run(["git", "--no-replace-objects", "-C",', '    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)\n    return subprocess.run(["git", "-C",'),
    ('V113-git-env-inherited', '    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}', '    env = dict(os.environ)'),
    ('V114-symlink-is-a-file', '        if ent and ent[0] in ("100644", "100755") and ent[1]:', '        if ent and ent[1]:'),
    ('V115-any-object-is-a-commit', '    return r.returncode == 0 and r.stdout == b"commit\\n"', '    return r.returncode == 0'),
    ('V116-name-grammar-unchecked', '        if not (isinstance(x, dict) and isinstance(x.get("name"), str) and re.fullmatch(NAME, x["name"])):', '        if False:'),
    ('V117-not-plain-path-ok', '        if NOT_PLAIN.search(rel):', '        if False:'),
]


def run_tests(base, d):
    env = dict(os.environ, F0_REPO=REPO)
    tmp = tempfile.mkdtemp(prefix="f0pvm-", dir=os.environ.get("TMPDIR"))
    env["TMPDIR"] = tmp
    try:
        r = subprocess.run([sys.executable, "-I", "-B", "-m", "unittest", "discover", "-f", "-s", d, "-p",
                            "test_f0_preverdict.py"], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, env=env, timeout=900)
        return r.returncode, r.stdout.strip().splitlines()[-1:]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def copy_dir():
    base = os.path.realpath(tempfile.mkdtemp(prefix="f0pvc-", dir=os.environ.get("TMPDIR")))
    d = os.path.join(base, REL)
    shutil.copytree(HERE, d, ignore=shutil.ignore_patterns("__pycache__", "mutant-runs", "tables", "reads"))
    return base, d


def main(argv):
    only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names) or (only and only != {"__baseline_only__"} and not only <= set(names)):
        print("--only names unknown mutants, or two mutants share a name")
        return 2
    src0 = open(os.path.join(HERE, PV)).read()
    if "--anchors" in argv:
        bad = [(n, src0.count(o)) for n, o, _ in MUTANTS if src0.count(o) != 1]
        for n, c in bad:
            print(f"{n} ANCHOR count {c}")
        print(f"ANCHORS {len(MUTANTS) - len(bad)}/{len(MUTANTS)} occur once")
        return 0 if not bad else 1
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
    for name, old, new in MUTANTS:
        if only and name not in only:
            continue
        n += 1
        base, d = copy_dir()
        try:
            p = os.path.join(d, PV)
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
