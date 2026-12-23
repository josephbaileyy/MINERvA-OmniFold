# Rev 4 KEEP-guard hand mutants. Run on a scratch COPY of this package laid out as <S>/E/deploy-cleanup-20261220 plus
# <S>/E/arrays-a-20261210/connect_arrays_a.sh; set S below. It never edits the tracked files.
import subprocess, shutil, re, sys
from pathlib import Path
S = Path("/tmp/claude-1000/s/816618062348/scratchpad/keepmut/E/deploy-cleanup-20261220")
orig = (S / "delete_deploy.sh").read_text()
GUARD = """while IFS='|' read -r PW M PRODS; do keep_guard "$PW"; keep_guard "$PW/deploy"; done <<< "$ROWS"\n"""
keeps = re.search(r"\nKEEP='([^']*)'\n", orig).group(1).split("\n")
muts = {
 "M1 no ROWS guard": (GUARD, ""),
 "M2 no per-target guard": ('    keep_guard "${PW:?}/deploy/${NAME:?}"\n', ""),
 "M3 no inside case": ('      case "$q" in "$k"|"$k"/*) stop "KEEP: $p is or lies inside KEEP $k" ;; esac\n', ""),
 "M4 no contains case": ('      case "$k" in "$q"/*) stop "KEEP: $p contains KEEP $k" ;; esac\n', ""),
 "M5 no canonical case": ('  case "$p" in *//*|*/./*|*/../*|*/.|*/..|*/) stop "KEEP: $p is not a canonical path" ;; esac\n', ""),
 "M6 no realpath of p": ('    for q in "$p" "$rp"; do\n', '    for q in "$p"; do\n'),
 "M7 no linked-KEEP check": ('    case "$rp" in "$rk"|"$rk"/*) stop "KEEP: $p resolves into KEEP $k" ;; esac\n', ""),
 "M8 ROWS guard after precheck": (GUARD + "# --- precheck (all PWs; no removal yet)\n", "# --- precheck (all PWs; no removal yet)\n"),
}
for i, k in enumerate(keeps):
    muts[f"K{i+1} drop KEEP row {k.rsplit('/',1)[1]}"] = ("\n" + k + ("\n" if i < 5 else "'"), "\n" if i < 5 else "'") if i else (k + "\n", "")
res = []
for name, (a, b) in muts.items():
    assert orig.count(a) == 1, (name, a)
    m = orig.replace(a, b)
    if name.startswith("M8"):
        m = m.replace("# --- removals:", GUARD + "# --- removals:")
    (S / "delete_deploy.sh").write_text(m)
    subprocess.run(["python3", "-I", "-B", str(S / "fill_cleanup_pins.py")], capture_output=True, check=True)
    d = subprocess.run(["diff", "-u", "--label", "connect_arrays_a.sh", "--label", "connect_cleanup.sh", str(S.parent / "arrays-a-20261210/connect_arrays_a.sh"), str(S / "connect_cleanup.sh")], capture_output=True, text=True).stdout
    (S / "connect-vs-arrays-a.diff").write_text(d)
    r = subprocess.run(["nice", "-n", "19", "python3", "-B", "test_cleanup.py"], cwd=S, capture_output=True, text=True, timeout=600)
    fails = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", r.stderr, re.M)))
    res.append((name, "KILLED" if r.returncode else "SURVIVED", fails))
    print(f"{name}: {'KILLED' if r.returncode else 'SURVIVED'} by {fails}", flush=True)
(S / "delete_deploy.sh").write_text(orig)
print("killed", sum(x[1] == "KILLED" for x in res), "of", len(res))
