#!/usr/bin/env python3
"""Mutants of the F0 pre-verdict gate (D02; eav139, 2026-12-19).

    python3 -I mutants_f0_preverdict.py [--only NAME[,NAME...]] [--anchors]

Each mutant edits ONE anchored span of f0_preverdict.py in a COPY of this directory (same depth under a private temp
root), never the live tree. test_f0_preverdict.py runs from the copy with F0_REPO = this checkout, read only (the
committed receipts and tables). A BASELINE run of the unmutated copy must pass first. A mutant is KILLED when the
tests fail. One line per mutant; the last line is `MUTANTS killed=<k>/<n> survivors=<names>`. Exit 0 only if the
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
    # pins and run level
    ("V1-fetch-pin", "    if sha(raw) != fetch_pin:", "    if False:"),
    ("V2-submit-pin", "    if sha(sraw) != submit_pin:", "    if False:"),
    ("V3-members-table-pin", "    if sha(traw) != table_sha:", "    if False:"),
    ("V4-rc-file", '    if rc_txt.strip() != b"0":', "    if False:"),
    ("V5-end-rc", '    if fetch["end_rc"] != 0:', "    if False:"),
    ("V6-errors-ignored", '    for k in ("errors", "skipped", "problems"):', '    for k in ("skipped", "problems"):'),
    ("V7-unparsed-ignored", '    for k in ("errors", "skipped", "problems"):', '    for k in ("errors", "skipped"):'),
    ("V8-jobids-unchecked", '    if jpairs != sub["pairs"]:', "    if False:"),
    ("V9-roster-unchecked", "    if bound_names != names:", "    if False:"),
    ("V10-bound-twice-ok", "    if other_pool or multi:", "    if other_pool:"),
    ("V11-unparsed-line-ok", '        out["problems"].append(f"an unparsed line: {line[:80]!r}")', "        pass"),
    # per member evidence
    ("V12-job-pair-unchecked", '        if sub["pairs"].get(job) is None:', "        if False:"),
    ("V13-steps-unchecked", '        if len(rows) < 2 or any(r[2:4] != ["COMPLETED", "0:0"] for r in rows):',
     "        if len(rows) < 2:"),
    ("V14-status-any-rc", 'STATUS = re.compile(rb"rc=0 end=', 'STATUS = re.compile(rb"rc=[0-9] end='),
    ("V15-run-rc-unchecked", '                and s.get("run_rc") == 0 and set(s)', "                and set(s)"),
    ("V16-summary-out-unchecked", ' and s.get("out") == f"{pw}/{d}" and', " and"),
    ("V17-rerun-line-unchecked", '        if rer != [{"rerun": "PASS", "n_checked": 1}]:', "        if False:"),
    ("V18-writer-rc-unchecked", '''        if ens != [{f"ens_{w}": "PASS", "writer_rc": 0, "complete": "1/1", "refused": None}]:''',
     "        if False:"),
    ("V19-result-rc-unchecked", '''        if len(res) != 1 or res[0].get("rc") != 0 or''', "        if len(res) != 1 or"),
    ("V20-out-extra-ok", "    if set(under) != want:", "    if not want <= set(under):"),
    ("V21-stem-job-unchecked", "    elif sjob != job:", "    elif False:"),
    ("V22-tsv-unchecked", '''    mok = mf == f"{prod}\\t{ref['sha256']}\\n".encode()''', "    mok = mf is not None"),
    ("V23-file-off-manifest-ok", "    if man != (digest, len(body)):", "    if False:"),
    # C-BIND
    ("V24-saved-unchecked", '''r.get("saved_sha256") == ref["sha256"]''', '''ref["sha256"]'''),
    ("V25-refs-table-unchecked", '''        == repo["refs"].get(ref.get("staged")),''', '''        == ref["sha256"],'''),
    ("V26-remade-unchecked", "        and remade == man_row[0],", "        and True,"),
    ("V27-member-set-unchecked", '''        "member_set": ms == {"missing": [], "extra": []},''', '''        "member_set": True,'''),
    ("V28-members-equal-unchecked", '''        "members_equal": r.get("members_equal") is True,''', '''        "members_equal": True,'''),
    ("V29-empty-arrays-ok", "isinstance(arrays, dict) and bool(arrays) and all(", "isinstance(arrays, dict) and all("),
    ("V30-presence-unchecked", ''' is True and r.get("per_run_presence_differs") == [],''', " is True,"),
    ("V31-a3-unchecked", '''        "a3": r.get("a3") == {},''', '''        "a3": True,'''),
    ("V32-path-fields-any", "    if not isinstance(pc, dict) or set(pc) != set(want):", "    if not isinstance(pc, dict):"),
    ("V33-path-read-unchecked", ''' and byp.get(e.get("remade_path")) == e["sha256"]):''', "):"),
    ("V34-path-moved-ok", '''e.get("pass") is True and e.get("saved_path") == e.get("remade_path")''', '''e.get("pass") is True'''),
    ("V35-one-row-any", '''        "one row of the product": bool(r) and r.get("product") == prod,''', '''        "one row of the product": bool(r),'''),
    # run record
    ("V36-definition-unchecked", '''"definition": run.get("definition") == "135",''', '''"definition": True,'''),
    ("V37-mode-unchecked", '''"mode": run.get("mode") == "reproduction",''', '''"mode": True,'''),
    ("V38-class-unchecked", '''"class": run.get("class") == repo["t"].get("class_name"),''', '''"class": True,'''),
    ("V39-argv-unchecked", '''    rep.add("R-ARGV", name, run.get("writer_argv") == want_argv,''', '''    rep.add("R-ARGV", name, True,'''),
    ("V40-side-digest-unchecked", '''        and side[0].get("product_sha256") == pm[0]''', "        and True"),
    ("V41-guard-rows-unchecked", '''           and all(isinstance(r, dict) and r.get("pass") is True for r in grows))''', "           )"),
    ("V42-unexpected-ok", '''              and comp.get("unexpected_products") == [],''', "              and True,"),
    ("V43-job-unchecked", '''              "job": run.get("slurm_job") == job}''', '''              "job": True}'''),
    ("V44-refused-absent-ok", '''"refused": "refused" in run and run.get("refused") is None''', '''"refused": run.get("refused") is None'''),
]


def run_tests(base, d):
    env = dict(os.environ, F0_REPO=REPO)
    tmp = tempfile.mkdtemp(prefix="f0pvm-", dir=os.environ.get("TMPDIR"))
    env["TMPDIR"] = tmp
    try:
        r = subprocess.run([sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", d, "-p",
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
    if len(set(names)) != len(names) or (only and not only <= set(names)):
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
