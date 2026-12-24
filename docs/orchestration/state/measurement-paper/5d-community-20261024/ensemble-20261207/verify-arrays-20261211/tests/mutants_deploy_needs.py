"""Planted faults in the check of the verification's code copy: each must be KILLED by test_deploy_needs.py.

    python3 -B tests/mutants_deploy_needs.py --rev REV [--check] [--only NAME ...] [--out TXT]

Each runs in its own sparse clone of REV: one exact replacement, the pins refilled as a careful author would leave them,
a commit, then the suite. KILLED = the suite exits non-zero and names a failed test. Two controls run with them, one
unchanged and one with a comment changed: if either fails, the batch is void (exit 3). --check only counts the old texts.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG.parent / "sparse-deploy-20261220"))
import sparse_deploy as sd  # noqa: E402

V, S, E = sd.VPKG, f"{sd.E}/sparse-deploy-20261220", sd.E
LOGIN, SD, MK = f"{V}/login_verify.sh", f"{S}/sparse_deploy.py", f"{S}/make_deploy_needs.py"
FOLDERS = [V, S, sd.APKG, sd.FPKG, f"{E}/class-verifier-20261209", f"{E}/f0-20261213", f"{E}/f0-class-verify-20261219",
           f"{E}/ll5d-class-verify-20261211", f"{E}/second-reader-20261211", "docs/orchestration/fleet-power",
           "nd-unfolding/ensemble", "nd-unfolding/pv-ladder/readouts",
           "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207"]
#: name, file, old, new (one occurrence each)
FAULTS = [
    ("control-unchanged", None, "", ""),
    ("control-comment", LOGIN, "# every path the verification reads is in the copy", "# every path the verification reads is in the copy:"),
    ("login-never-stops", LOGIN, '[ -z "$miss" ] || stop "the copy lacks $(wc', '[ -z "$miss" ] || echo "the copy lacks $(wc'),
    ("login-takes-a-link", LOGIN, '*) [ -f "$W/$p" ] && [ ! -L "$W/$p" ] ;;', '*) [ -f "$W/$p" ] || [ -L "$W/$p" ] ;;'),
    ("login-skips-folders", LOGIN, '*/) [ -d "$W/$p" ] ;;', '*/) true ;;'),
    ("login-takes-an-empty-list", LOGIN, '[ -s "$W/$HERE/deploy-needs.txt" ] || stop', '[ -e "$W/$HERE/deploy-needs.txt" ] || stop'),
    ("login-reads-one-line", LOGIN, 'done < "$W/$HERE/deploy-needs.txt") || stop',
     'done < <(head -1 "$W/$HERE/deploy-needs.txt")) || stop'),
    ("login-no-gate-receipt-check", LOGIN, 'if [ "$MODE" = f0 ]; then                    # named', 'if false; then                    # named'),
    ("list-loses-a-roster", f"{V}/deploy-needs.txt", f"{sd.APKG}/tables/rosters/seeds-139.tsv\n", ""),
    ("list-gains-a-path", f"{V}/deploy-needs.txt", "nd-unfolding/ensemble/\n", "nd-unfolding/ensemble/\nnd-unfolding/ensemble/evil.py\n"),
    ("list-not-bound", f"{V}/fill_verify_pins.py", '                    f"{PKG}/deploy-needs.txt", ', '                    # "", '),
    ("rosters-not-derived", SD, 'need(table_rosters(t), f"roster of table {cls}")', "pass"),
    ("anchors-not-derived", SD, "out |= table_rosters(v)", "pass"),
    ("imports-not-derived", MK, ' | imports(rev)\n', "\n"),
    ("import-from-a-folder-not-copied", f"{E}/class-verifier-20261209/class_verify_f0.py", "import ensemble_class_verify as",
     'sys.path.insert(0, str(HERE.parents[6] / "nd-unfolding/evw5d"))\nimport evw5d_mutation\nimport ensemble_class_verify as'),
    ("outside-imports-dropped", MK, 'if how == "top" or (m, f) not in LAZY_OUTSIDE]', "if False]"),
    ("outside-top-import-passes", MK, 'if how == "top" or (m, f) not in LAZY_OUTSIDE]', "if (m, f) not in LAZY_OUTSIDE]"),
    ("outside-any-importer-passes", MK, "(m, f) not in LAZY_OUTSIDE]", 'm != "evw5d"]'),
    ("unfound-imports-dropped", MK, "if m not in NOT_REPO_MODULES for f in fs]", "if False for f in fs]"),
    ("only-the-first-importer-kept", SD, 'outside.setdefault(m, set()).add((hit[0], f, "lazy" if ind else "top"))',
     'outside.setdefault(m, {(hit[0], f, "lazy" if ind else "top")})'),
    ("files-beside-dropped", MK, "    paths |= beside(rev, paths)\n", ""),
    ("cone-loses-the-rosters", f"{V}/deploy-cone.txt", f"{sd.APKG}/tables/rosters\n", ""),
    ("limit-raised", LOGIN, "DEPLOY_INODE_CAP=4000 ", "DEPLOY_INODE_CAP=9000 "),
    ("limit-too-low", LOGIN, "DEPLOY_INODE_CAP=4000 ", "DEPLOY_INODE_CAP=2000 "),
]


def run(rev, fault):
    name, rel, old, new = fault
    tmp = Path(tempfile.mkdtemp(prefix="needs-fault-"))
    try:
        r = tmp / "r"
        sd.git("clone", "--quiet", "--shared", "--no-checkout", str(sd.REPO), str(r))
        sd.Deploy.set_cone(r, FOLDERS)
        sd.git("-C", str(r), "checkout", "--quiet", "--detach", rev)
        if rel:
            p = r / rel
            s = p.read_text()
            if s.count(old) != 1:
                return name, "NOT-APPLIED", str(s.count(old))
            p.write_text(s.replace(old, new))

            def refill():
                sd.git("-C", str(r), "add", "-A")
                if name.endswith("-derived") or name == "list-not-bound":      # the author reruns the derivation too
                    subprocess.run([sys.executable, "-B", str(r / MK)], capture_output=True, check=True)
                subprocess.run([sys.executable, "-B", "fill_verify_pins.py"], cwd=r / V, capture_output=True, check=True)
            refill()
            refill()
            sd.git("-C", str(r), "add", "-A")
            sd.git("-C", str(r), "-c", "user.name=t", "-c", "user.email=t@invalid", "commit", "--quiet", "-m", name)
        try:
            t = subprocess.run([sys.executable, "-B", "tests/test_deploy_needs.py"], cwd=r / V, capture_output=True,
                               text=True, timeout=300)
        except subprocess.TimeoutExpired:
            return name, "TIMEOUT", ""
        bad = sorted({x.split(" ")[1] for x in t.stderr.splitlines() if x.startswith(("FAIL: ", "ERROR: "))})
        return name, "SURVIVED" if t.returncode == 0 else "KILLED" if bad else "CRASHED", ",".join(bad)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--out")
    a = ap.parse_args()
    rev = sd.git("rev-parse", "--verify", a.rev + "^{commit}", cwd=sd.REPO).strip()
    if a.check:
        n = [(f[0], sd.show(rev, f[1]).count(f[2])) for f in FAULTS if f[1]]
        print("\n".join(f"{x} {c}" for x, c in n if c != 1) or f"{len(n)} apply")
        return int(any(c != 1 for _, c in n))
    todo = [f for f in FAULTS if not a.only or f[0] in a.only or f[0].startswith("control")]
    with ThreadPoolExecutor(3) as pool:
        got = list(pool.map(lambda f: run(rev, f), todo))
    void = [g for g in got if g[0].startswith("control") and g[1] != "SURVIVED"]
    faults = [g for g in got if not g[0].startswith("control")]
    killed = sum(g[1] == "KILLED" for g in faults)
    text = "\n".join([f"# mutants_deploy_needs.py --rev {rev}", *("\t".join(g) for g in got),
                      f"{killed}/{len(faults)} killed, controls {'FAILED: the batch is void' if void else 'OK'}"]) + "\n"
    print(text, end="")
    if a.out:
        Path(a.out).write_text(text)
    return 3 if void else int(killed != len(faults))


if __name__ == "__main__":
    sys.exit(main())
