"""Mutants of imd_remote.py, imd_verify.py and connect_imd.sh, each run against both suites on a temporary copy of
this directory (never the live tree). A baseline copy must pass first. A mutant is KILLED when either suite fails.
After each mutant is written, the copy's verifier and connect are re-pinned to the copy's reader sha (repin), so a
reader mutant is not killed merely by the pin tests or the connect's reader gate.

Run: python3 -I -B mutants_imd.py      (prints one line per mutant and a total; exit 1 if any survive)
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ["imd_remote.py", "imd_verify.py", "connect_imd.sh", "test_imd.py", "test_connect_imd.py", "pins.txt"]
MUTANTS = [
    ("imd_remote.py", "flags = os.O_RDONLY | os.O_NOFOLLOW | (noatime or 0)", "flags = os.O_RDONLY | (noatime or 0)"),
    ("imd_remote.py", "if noatime is None and not allow_atime:\n        raise Refused(\"Q0", "if False:\n        raise Refused(\"Q0"),
    ("imd_remote.py", "        if got != sha:\n", "        if False:\n"),
    ("imd_remote.py", "    if st0.st_size != nbytes:", "    if False:"),
    ("imd_remote.py", "if not stat.S_ISREG(st0.st_mode):", "if False:"),
    ("imd_remote.py", "if (n, r0) != (nrows, row0):", "if False:"),
    ("imd_remote.py", "        if pins[p][3] != row0:", "        if False:"),
    ("imd_remote.py", "if np.any(mq & mw):", "if False:"),
    ("imd_remote.py", "if a.shape != (n,) or not np.all(np.isfinite(a)):", "if a.shape != (n,):"),
    ("imd_remote.py", "if hashlib.sha256(rows.tobytes()).hexdigest() != rows_sha:", "if False:"),
    ("imd_remote.py", "if hashlib.sha256(pp.tobytes()).hexdigest() != ptpz_sha:", "if False:"),
    ("imd_remote.py", "        if rows.size != nwant:", "        if False:"),
    ("imd_remote.py", "if (st1.st_atime_ns, *ident(st1)) != (st0.st_atime_ns, *ident(st0)):", "if ident(st1) != ident(st0):"),
    ("imd_remote.py", "        if ident(os.fstat(fh.fileno())) != ident(st0):\n            raise Refused(f\"Q1: {path} changed while",
     "        if False:\n            raise Refused(f\"Q1: {path} changed while"),
    ("imd_remote.py", "if k == FS[0] and not np.array_equal(", "if False and not np.array_equal("),
    ("imd_remote.py", "off[0] != 0 or off[-1] != npart or", "off[0] != 0 or"),
    ("imd_remote.py", "            out.append(None)\n            counter[0] += 1", "            out.append(x)\n            counter[0] += 0"),
    ("imd_remote.py", "got_p[pop][k] = a[idx]\n                del a\n            for k in VEC4:",
     "got_p[pop][k] = a[idx[::-1]]\n                del a\n            for k in VEC4:"),
    ("imd_remote.py", "\"row\": (row0 + v)", "\"row\": (row0 + v + 1)"),
    ("imd_remote.py", "    if os.path.realpath(path) != path:", "    if False:"),
    ("imd_verify.py", "if len(err) < 2 or err[-2] != want:", "if len(err) < 2:"),
    ("imd_verify.py", "math.nan if any(x is None for x in d[\"fs_E\"][off[i]:off[i + 1]])\n                              else sum(d[\"fs_E\"][off[i]:off[i + 1]])",
     "sum(x for x in d[\"fs_E\"][off[i]:off[i + 1]] if x is not None)"),
    ("imd_verify.py", "    if rc != \"0\":", "    if False:"),
    ("imd_verify.py", "if not err or err[-1] != R.DONE:", "if not err:"),
    ("imd_verify.py", "if not ss or ss[0] != READER_SHA:", "if not ss:"),
    ("imd_verify.py", "res = json.loads(text, parse_constant=reject_constant)", "res = json.loads(text)"),
    ("imd_verify.py", "if text.count(\"\\n\") != 1 or", "if"),
    ("imd_verify.py", "        if i[\"atime_ns_before\"] != i[\"atime_ns_after\"]:", "        if False:"),
    ("imd_verify.py", "if hashlib.sha256(rows.tobytes()).hexdigest() != rows_sha:", "if False:"),
    ("imd_verify.py", "if sum(res[\"intType_census_all_rows\"].values()) != R.N_MCGEN:", "if False:"),
    ("imd_verify.py", "rule = [(lt == (12, 13)) and inc == 14", "rule = [(lt == (12, 13))"),
    ("connect_imd.sh", "[ \"$l\" = \"$GOSHA\" ] ||", "true ||"),
    ("connect_imd.sh", "[[ \"$TOKEN\" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] ||", "true ||"),
    ("connect_imd.sh", "[ -f \"$LOCK\" ] && /usr/bin/grep -qx \"token=$TOKEN\" \"$LOCK\" ||", "true ||"),
    ("connect_imd.sh", "[ \"$PIN\" = \"$READER_SHA\" ] ||", "true ||"),
    ("connect_imd.sh", "[ \"$left\" -ge $(( WALL + 900 )) ]", "[ \"$left\" -ge 0 ]"),
    ("connect_imd.sh", "[ \"$pct\" -ge 25 ]", "[ \"$pct\" -ge 0 ]"),
    ("connect_imd.sh", "[ \"$FLAG\" = --check-only ] && { echo \"check-only: no connect made\"; exit 0; }", ""),
    ("connect_imd.sh", "  < \"$SNAP\" > \"$OUT/s.out\"", "  < \"$READER\" > \"$OUT/s.out\""),
    ("connect_imd.sh", "exit \"$rc\"\n", "exit 0\n"),
    ("connect_imd.sh", " -o ControlPath=none", ""),
]


def suite(d):
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1")
    a = subprocess.run([sys.executable, "-I", "-B", "test_imd.py"], cwd=d, capture_output=True, text=True, env=env)
    b = subprocess.run([sys.executable, "-I", "-B", "test_connect_imd.py"], cwd=d, capture_output=True, text=True, env=env)
    return a.returncode, b.returncode


def repin(pkg):
    """Re-pin the reader's sha in the copy's verifier and connect, so a reader mutant is judged by its behaviour."""
    import hashlib
    r = hashlib.sha256((pkg / "imd_remote.py").read_bytes()).hexdigest()
    for f, pre in (("imd_verify.py", 'READER_SHA = "'), ("connect_imd.sh", "READER_SHA=")):
        lines = (pkg / f).read_text().split("\n")
        idx = [i for i, ln in enumerate(lines) if ln.startswith(pre)]
        assert len(idx) == 1, f
        lines[idx[0]] = pre + r + ('"' if f.endswith(".py") else "")
        (pkg / f).write_text("\n".join(lines))


def main():
    tmp = Path(tempfile.mkdtemp(prefix="imdm", dir=os.environ.get("TMPDIR")))
    try:
        # a detached worktree of this checkout's HEAD, so test_imd's `git show HEAD:` and ../imd-threshold.txt resolve
        shim = tmp / "r"
        shim.mkdir()
        repo = HERE.parents[4]
        subprocess.run(["git", "-C", str(repo), "worktree", "add", "--detach", "-q", str(shim / "wt"), "HEAD"], check=True)
        pkg = shim / "wt" / HERE.relative_to(repo)
        pkg.mkdir(parents=True, exist_ok=True)
        for f in FILES:
            shutil.copy2(HERE / f, pkg / f)
        base = suite(pkg)
        print("baseline", base)
        if base != (0, 0):
            print("BASELINE FAILED")
            return 2
        survived = 0
        for i, (f, old, new) in enumerate(MUTANTS):
            src = (HERE / f).read_text()
            if src.count(old) != 1:
                print(f"m{i:02d} {f}: pattern occurs {src.count(old)} times: {old[:50]!r}")
                survived += 1
                continue
            (pkg / f).write_text(src.replace(old, new))
            repin(pkg)
            r = suite(pkg)
            for g in FILES:
                shutil.copy2(HERE / g, pkg / g)
            killed = r != (0, 0)
            survived += not killed
            print(f"m{i:02d} {'KILLED' if killed else 'SURVIVED'} {r} {f}: {old[:60]!r}")
        print(f"{len(MUTANTS) - survived} of {len(MUTANTS)} mutants killed")
        return 1 if survived else 0
    finally:
        subprocess.run(["git", "-C", str(HERE.parents[4]), "worktree", "remove", "--force", str(tmp / "r" / "wt")],
                       capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
