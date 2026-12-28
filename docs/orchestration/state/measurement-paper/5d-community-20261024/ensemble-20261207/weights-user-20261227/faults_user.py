"""Plants one fault at a time in a copy of newbins.py; test_user.py must notice each and pass on the unchanged program. The faults are
the packing folder's own for newbins.py and those of what is new here. python3 faults_user.py [words of a fault]... (NDU as for the tests)"""
import importlib.util, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACK = HERE.parent / "weights-pack-20261228"
spec = importlib.util.spec_from_file_location("pack_faults", PACK / "faults.py")
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)
NEW = [
    ("a number where a run period has no events", "            undefined.append((term, i))\n", ""),
    ("only the diagonal is nan", "out[term][i, :] = out[term][:, i] = np.nan", "out[term][i, i] = np.nan"),
    ("the wrong term is nan", '"starting_shape" if n == g["shape_reference"] else "run_periods"', '"run_periods" if n == g["shape_reference"] else "starting_shape"'),
    ("bins in the order of the file", "    for a in AXES:\n        if a not in edges:\n", "    for a in edges:\n        if a not in edges:\n"),
    ("the edges aren't stored", "for a in AXES if a in (edges or {})}", "for a in ()}"),
    ("the edges stored under another name", 'f"edges_{a}": np.asarray(edges[a], float)', 'f"edges_{a}": np.asarray(list(edges.values())[0], float)'),
    ("--bins has no effect", "                n = a.bins\n", "                pass\n"),
    ("too small a --bins accepted", "elif a.bins < n:", "elif False:"),
    ("--bins without --bin-numbers accepted", "(a.muon_only or a.bins is not None) and not", "a.muon_only and not"),
    ("the number of bins found isn't said", "            if a.bins is None:\n                print(", "            if a.bins is None:\n                str("),
    ("the bin numbers under the result's name", 'handle, tmp = tempfile.mkstemp(suffix=".bins.npy", dir=out.parent)         #', 'tmp = out.with_suffix(".bins.npy"); handle = os.open(os.devnull, 0)         #'),
    ("the temporary file stays", "        os.unlink(tmp)\n", "        pass\n"),
    ("one of the sixteen without cross section", "    if not np.all(whole > 0):\n", "    if False:\n"),
    ("cut cells aren't seen", "    cut[c[b != one[c]]] = True\n", ""),
    ("every cell counts as cut", "    cut[c[b != one[c]]] = True\n", "    cut[c] = True\n"),
    ("only the odd events of a cut cell count", "    here &= cut[c]\n", "    here &= b != one[c]\n"),
    ("a cut against no bin isn't seen", "    c, b, v = cell[on], number[on], value[on]\n", "    on &= number >= 0\n    c, b, v = cell[on], number[on], value[on]\n"),
    ("edges in single precision", "np.asarray(x, np.float64), np.asarray(edges, np.float64)", "np.asarray(x, np.float32), np.asarray(edges, np.float32)"),
]


def passes(old: str | None, new: str | None) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory() as t:
        shutil.copytree(HERE, Path(t) / "user")
        shutil.copytree(PACK, Path(t) / PACK.name)
        p = Path(t) / "user" / "newbins.py"
        s = p.read_text()
        if old is not None:
            if s.count(old) < 1 or old == new:
                return True, "this fault can't be planted"
            p.write_text(s.replace(old, new))
        r = subprocess.run([sys.executable, "-B", str(p.with_name("test_user.py"))], capture_output=True, text=True, env={**os.environ, "TMPDIR": t})
        return r.returncode == 0, r.stderr.strip().splitlines()[-1]


def main(words) -> int:
    faults = [f for f in pack.NB + NEW if not words or any(w in f[0] for w in words)]
    ok, said = passes(None, None)
    print("unchanged program:", said, flush=True)
    missed = [] if ok else ["the unchanged program"]
    with ThreadPoolExecutor(3) as pool:
        for (what, *_), (passed, said) in zip(faults, pool.map(lambda f: passes(f[1], f[2]), faults)):
            print("MISSED " if passed else "noticed", what, "|", said, flush=True)
            missed += [what] * passed
    print(f"{len(faults) - len(missed)} of {len(faults)} faults noticed")
    return int(bool(missed))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
