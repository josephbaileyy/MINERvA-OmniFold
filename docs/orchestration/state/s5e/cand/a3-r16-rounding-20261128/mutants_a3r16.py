"""Mutation check for the A3R16 package: one exact-text edit per mutant, applied to a copy in a temp tree (never to the
files here), and the test suite must fail on each. The baseline (no edit) must pass first.

The temp tree mirrors the repo layout: the package files are copied to their relative path, and nd-unfolding/ and
docs/orchestration/state/s5c/ are symlinked to this checkout's, since the tests read pinned modules from there. When a
mutant edits a3r16_remote.py or a3r16_verify.py, the copy's wrapper is re-pinned to the mutated helper, so the kill has to
come from behaviour, not from the wrapper's sha pin. The wrapper itself is not mutated (its gates need ssh and a cert;
it is pinned by sha and read).

run: python3 -I -B mutants_a3r16.py   (prints one line per mutant and "MUTANTS: k of n killed"; exit 0 iff all killed)
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REL = os.path.relpath(HERE, os.path.abspath(os.path.join(HERE, *[".."] * 6)))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 6))
FILES = ["a3r16_remote.py", "a3r16_verify.py", "a3r16_analyze.py", "a3r16_fetch.sh", "test_a3r16.py",
         "pseudo-data-fdstab/fdstab_r16.py", "pseudo-data-fdstab/fdstab_r16.json"]

MUTANTS = [
    # the remote reader
    ("R-empty", "a3r16_remote.py", "if st.st_size <= 0:", "if st.st_size < 0:"),
    ("R-noatime-default", "a3r16_remote.py", 'noatime = getattr(os, "O_NOATIME", None)', 'noatime = getattr(os, "O_NOATIME", 0)'),
    ("R-atime-check", "a3r16_remote.py", "if st2.st_atime_ns != st.st_atime_ns:", "if False:"),
    ("R-isreg", "a3r16_remote.py", "if not stat.S_ISREG(st.st_mode):", "if False:"),
    ("R-boot-count", "a3r16_remote.py", "N_BOOT = 100", "N_BOOT = 99"),
    ("R-argc", "a3r16_remote.py", "if len(argv) != 2:", "if len(argv) < 2:"),
    ("R-nofollow", "a3r16_remote.py", "flags = os.O_RDONLY | noatime | os.O_NOFOLLOW", "flags = os.O_RDONLY | noatime"),
    ("R-noatime-flag", "a3r16_remote.py", "flags = os.O_RDONLY | noatime | os.O_NOFOLLOW", "flags = os.O_RDONLY | os.O_NOFOLLOW"),
    # the verifier
    ("V-pin", "a3r16_verify.py", "if (s, len(data[n])) != pins[n]:", "if False:"),
    ("V-atime", "a3r16_verify.py", 'if r["atime_before"] != r["atime_after"]:', "if False:"),
    ("V-manifest-bytes", "a3r16_verify.py", 'if len(data[n]) != r["size"] or s != r["sha256"]:', "if False:"),
    ("V-no-manifest", "a3r16_verify.py", 'if "MANIFEST.tsv" not in data:', "if False:"),
    ("V-unexpected", "a3r16_verify.py", 'if m.name != "MANIFEST.tsv" and m.name not in EXPECTED_SET:', "if False:"),
    ("V-pins-count", "a3r16_verify.py", "if len(inputs) != len(EXPECTED):", "if False:"),
    # the analysis
    ("A-a3-compare", "a3r16_analyze.py", "if not close(jmax, want, RTOL_A3):", "if False:"),
    ("A-rtol", "a3r16_analyze.py", "RTOL = 1e-12", "RTOL = 1e-6"),
    ("A-rtol-1e-10", "a3r16_analyze.py", "RTOL = 1e-12", "RTOL = 1e-10"),
    # C-A3's own tolerance (A3R16-AMENDMENT-2): RTOL_A3 = 1e-10, used by C-A3's per-functional and summary checks only
    ("A3-rtol-1e-8", "a3r16_analyze.py", "RTOL_A3 = 1e-10", "RTOL_A3 = 1e-8"),
    ("A3-rtol-1e-12", "a3r16_analyze.py", "RTOL_A3 = 1e-10", "RTOL_A3 = 1e-12"),
    ("A3-compare-default", "a3r16_analyze.py", "if not close(jmax, want, RTOL_A3):", "if not close(jmax, want):"),
    ("A3-summary-default", "a3r16_analyze.py", 'close(summary["median"], receipt_a3["median"], RTOL_A3)',
     'close(summary["median"], receipt_a3["median"])'),
    ("A3-summary-off", "a3r16_analyze.py", '    if not (close(summary["median"], receipt_a3["median"], RTOL_A3)\n',
     '    if False and (close(summary["median"], receipt_a3["median"], RTOL_A3)\n'),
    ("A-close-ignores-rtol", "a3r16_analyze.py", "<= rtol * np.abs(b)", "<= RTOL * np.abs(b)"),
    ("A-pycache", "a3r16_analyze.py", "    sys.pycache_prefix = prefix\n", ""),
    ("A-assess", "a3r16_analyze.py", 'if json.loads((repo / ASSESS).read_text()).get("data_upcast_equals_data_R") is not True:', "if False:"),
    ("A-central", "a3r16_analyze.py", "if not close(f_up, f):", "if False:"),
    ("A-delta-sign", "a3r16_analyze.py", "delta = np.array([fj - f_up for fj in f_jit])", "delta = np.array([f_up - fj for fj in f_jit])"),
    ("A-ddof", "a3r16_analyze.py", "sig_data = f_boot.std(axis=0, ddof=1)", "sig_data = f_boot.std(axis=0, ddof=0)"),
    ("A-max-over-j", "a3r16_analyze.py", "zc, pc, dc = np.abs(z).max(axis=0)", "zc, pc, dc = np.abs(z).min(axis=0)"),
    ("A-pct", "a3r16_analyze.py", "z, p = delta / sig_tot, 100 * delta / f", "z, p = delta / sig_tot, delta / f"),
    ("A-unpinned-import", "a3r16_analyze.py", 'raise Refused(f"C-PIN: imported module {rel} is not pinned")', "pass"),
    ("A-module-location", "a3r16_analyze.py", 'raise Refused(f"C-PIN: {name} is not loaded from {nd}")', "pass"),
    ("A-extra-input", "a3r16_analyze.py", "if on_disk != sorted(NAMES):", "if False:"),
    ("A-lines-sha", "a3r16_analyze.py", "if sha(body.encode()) != LINES_SHA256:", "if False:"),
    ("A-pin", "a3r16_analyze.py", "        if got != want:\n            raise Refused(f\"C-PIN:", "        if False:\n            raise Refused(f\"C-PIN:"),
    ("A-crep-key", "a3r16_analyze.py", 'C_REP_KEY = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"', 'C_REP_KEY = "C_total_plus_C_resp_plus_DeltaC_e"'),
    ("A-out-exists", "a3r16_analyze.py", "    if out.exists():\n", "    if False:\n"),
    # the pseudo-data reading
    ("F-pin", "pseudo-data-fdstab/fdstab_r16.py", "    if hashlib.sha256(b).hexdigest() != rel_sha[1]:", "    if False:"),
    ("F-label", "pseudo-data-fdstab/fdstab_r16.py", '"pseudo_data": True,', '"pseudo_data": False,'),
]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def tree():
    t = tempfile.mkdtemp(prefix="a3r16-mut-")
    pkg = os.path.join(t, REL)
    os.makedirs(pkg)
    for f in FILES:
        os.makedirs(os.path.dirname(os.path.join(pkg, f)), exist_ok=True)
        shutil.copy2(os.path.join(HERE, f), os.path.join(pkg, f))
    os.symlink(os.path.join(REPO, "nd-unfolding"), os.path.join(t, "nd-unfolding"))
    os.makedirs(os.path.join(t, "docs/orchestration/state"), exist_ok=True)
    os.symlink(os.path.join(REPO, "docs/orchestration/state/s5c"), os.path.join(t, "docs/orchestration/state/s5c"))
    for rel in ("docs/orchestration/state/s5e/cand/assess_receipt.json",
                "docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109",
                "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-vf/data-product",
                "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-stab-a1r"):
        os.makedirs(os.path.dirname(os.path.join(t, rel)), exist_ok=True)
        os.symlink(os.path.join(REPO, rel), os.path.join(t, rel))
    return t, pkg


def repin(pkg):
    w = os.path.join(pkg, "a3r16_fetch.sh")
    s = open(w).read()
    s = re.sub(r"REMOTE_SHA=[0-9a-f]{64}", "REMOTE_SHA=" + sha(os.path.join(pkg, "a3r16_remote.py")), s)
    s = re.sub(r"VERIFY_SHA=[0-9a-f]{64}", "VERIFY_SHA=" + sha(os.path.join(pkg, "a3r16_verify.py")), s)
    open(w, "w").write(s)


def suite(pkg):
    env = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
    r = subprocess.run([sys.executable, "-I", "-B", "-W", "ignore", "test_a3r16.py"], cwd=pkg, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode


def main():
    before = {f: sha(os.path.join(HERE, f)) for f in FILES}
    t, pkg = tree()
    try:
        rc = suite(pkg)
    finally:
        shutil.rmtree(t)
    if rc != 0:
        print(f"BASELINE FAILED (rc {rc}): no mutant is meaningful")
        return 2
    print("baseline: suite passes")
    killed = 0
    for name, f, old, new in MUTANTS:
        t, pkg = tree()
        try:
            p = os.path.join(pkg, f)
            s = open(p).read()
            if s.count(old) != 1:
                print(f"ANCHOR {name}: the text occurs {s.count(old)} times in {f}")
                return 3
            open(p, "w").write(s.replace(old, new))
            if f in ("a3r16_remote.py", "a3r16_verify.py"):
                repin(pkg)
            rc = suite(pkg)
        finally:
            shutil.rmtree(t)
        ok = rc != 0
        killed += ok
        print(f"{'killed  ' if ok else 'SURVIVED'} {name} ({f}; suite rc {rc})")
    after = {f: sha(os.path.join(HERE, f)) for f in FILES}
    print(f"package files unchanged: {before == after}")
    print(f"MUTANTS: {killed} of {len(MUTANTS)} killed")
    return 0 if killed == len(MUTANTS) and before == after else 1


if __name__ == "__main__":
    sys.exit(main())
