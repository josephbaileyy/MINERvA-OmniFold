"""RED at 40cd9479: test_latredump.RealWrapperRoots on a mirror (mutants_latredump.mirror) of this package whose
run_latredump.py is the one at 40cd9479, the commit main 62943843 ran. Writes the test's stderr to stdout.

    python3 -B red_mirror.py > red-at-40cd9479.txt
"""
import subprocess
import sys
import tempfile
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))
import mutants_latredump as m  # noqa: E402

OLD = "40cd9479c74c7757a03caef61f81defac10fe0b8"
with tempfile.TemporaryDirectory(prefix="latredump-red-") as tmp:
    pkg = m.mirror(Path(tmp))
    old = subprocess.run(["git", "-C", str(m.REPO), "show", f"{OLD}:{m.REL.as_posix()}/run_latredump.py"],
                         capture_output=True, check=True).stdout
    (pkg / "run_latredump.py").write_bytes(old)
    r = subprocess.run(["nice", "-n", "19", sys.executable, "-B", str(pkg / "test_latredump.py"), "RealWrapperRoots"],
                       capture_output=True, text=True)
    print("rc", r.returncode)
    print(r.stderr)
    stops = r.stderr.count("a named read lies outside the allowed roots")
    fails = r.stderr.count("\nFAIL: test_every_wrapper_argv_passes_the_real_allowed_roots_check")
    red = r.returncode == 1 and stops == fails == 30
    print(f"RED {'CONFIRMED' if red else 'NOT CONFIRMED'}: rc {r.returncode}, {fails} failed subtests, {stops} roots STOPs")
sys.exit(0 if red else 1)
