"""Plant one fault at a time in a private copy of pn_read.py and run its tests; one nobody catches is SURVIVED.
    python3 -B tests/plant_faults.py [<how many at once>]"""
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
F = [
    ("np.float32), axis=1, stable=True)[:, :KEEP]", "np.float64), axis=1, stable=True)[:, :KEEP]"),
    ("[:, :KEEP]", "[:, :]"),
    ("ak.argsort(-ak.values", "ak.argsort(ak.values"),
    ("== 2212", "== 2112"),
    (">= MAX_EMPTY", "> 1"),
    ("(n[ok] == 0).mean()", "(n == 0).mean()"),
    ("(n[~ok] == 0).sum()", "(n == 0).sum()"),
    ('    varies("MC_nproton", ev["MC_nproton"])\n', ""),
    ('    varies("the stored protons", ev["stored_protons"])\n', ""),
    ("hi = int(at[0]), int(at[-1]) + 1", "hi = int(at[0]), int(at[-1])"),
    ("entry_start=lo, entry_stop=hi)[mine]", "entry_start=0, entry_stop=hi - lo)[mine]"),
    ("row = order[pos]", "row = pos"),
    ("key.size != n_expected or n_dup or n_dup_ana or n_un", "n_dup or n_dup_ana or n_un"),
    ("n_dup_ana or n_un:", "n_un:"),
    ("or n_dup_ana or n_un:", "or n_dup_ana:"),
    ("if bad - pdg_bad:", "if False:"),
    ("not pdg_bad)", "True)"),
    ("int(size[:ok.sum()].sum())", "int(size.sum())"),
    ("raise Stop(\"the lists of secondary", "print(\"the lists of secondary"),
    ("if b == SEC_PDG:   ", "if b == SEC_PION:   "),
    ("with_pdg, ones, lists = False, ones[:2], lists[:2]", "with_pdg = False"),
    ("if got != selset_sha:", "if False:"),
    ("if t.num_entries == 0:", "if False:"),
    ("            wrong += [(\"data\", g0.TREE, b) for b in got]\n", ""),
    ("    if n:\n        raise Stop(\"%d selected data", "    if False:\n        raise Stop(\"%d selected data"),
    ("    if failed:\n", "    if False:\n"),
    ("g0.SCALARS += (LEAD_PION,)", "g0.SCALARS += ()"),
    ("g0.ARRAYS += (SEC_PION,)", "g0.ARRAYS += ()"),
    ('if (n != ak.to_numpy(ak.num(pdg, axis=1))).any():', "if False:"),
    ("0 if state[\"data\"] == \"ok\" else 3", "0"),
    ('    if not np.isfinite(ev["w_reco"][ok]).all():', "    if False:"),
    ('    if not np.isfinite(ev["w_truth"]).all():', "    if False:"),
    ("(bad & ok).sum()", "bad.sum()"),
    ("(bad & ~ok).sum()", "bad.sum()"),
    ("(~np.isfinite(ev[b][ok])).sum()", "(~np.isfinite(ev[b])).sum()"),
    ('        varies(b, out[b][good])\n', ""),
    ("varies(b, out[b][good])", "varies(b, out[b])"),
    ("(~good).sum()", "0"),
]


def one(k):
    a, b = F[k]
    with tempfile.TemporaryDirectory() as d:
        for f in (PKG.name, "proton-mult-g0-20261220"):
            shutil.copytree(PKG.parent / f, Path(d) / f, ignore=shutil.ignore_patterns("run-*", "__pycache__"))
        p = Path(d) / PKG.name / "pn_read.py"
        x = p.read_text()
        assert x.count(a) == 1, (k, x.count(a))
        p.write_text(x.replace(a, b))
        r = subprocess.run([sys.executable, "-B", str(Path(d) / PKG.name / "tests/test_pn_read.py")], capture_output=True, text=True, timeout=100)
    bad = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", r.stderr, re.M)))
    return "%s %d %r -> %r %s" % ("CAUGHT" if r.returncode else "SURVIVED", k, a[:70], b[:40], bad)


todo = [int(n) for n in sys.argv[2].split(",")] if len(sys.argv) > 2 else range(len(F))       # workers, then numbers by comma
with ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 4) as ex:
    for line in ex.map(one, todo):
        print(line, flush=True)
