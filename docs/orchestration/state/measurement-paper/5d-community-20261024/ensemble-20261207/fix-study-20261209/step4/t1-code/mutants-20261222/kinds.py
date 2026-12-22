"""kinds.py <clone> <out.tsv> <jobs> <stop epoch> [first53|rest]: each mutant with its named test, and HOW it was killed, appended to out.tsv as it ends; resumable."""
import re, sys, time, tempfile, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
clone, out, jobs, stop = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]); mod = sys.argv[5] if len(sys.argv) > 5 else "fs4_t1_runner_mutation"
sys.path.insert(0, str(clone / "nd-unfolding/tests"))
import importlib; m = importlib.import_module(mod); R = getattr(m, "R", m); M0 = R.M0
assert R.ND.resolve() == (clone / "nd-unfolding").resolve()
HARNESS = re.compile(r"\d+ of \d+ node steps started within|TimeoutExpired|timed out|ERROR: setUpClass|ERROR: tearDownClass|ImportError|ModuleNotFoundError|SyntaxError")
done = {l.split("\t")[0] for l in out.read_text().splitlines() if l.split("\t")[1] == "KILLED"} if out.exists() else set()
prio = [l.strip() for l in (out.parent / "last.txt").read_text().splitlines()] if (out.parent / "last.txt").exists() else []
skip = {l.strip() for l in (out.parent / 'skip.txt').read_text().splitlines()} if (out.parent / 'skip.txt').exists() else set()  # to rerun alone
todo = sorted((x for x in R.MUTATIONS if x[0] not in done | skip), key=lambda x: x[0] in prio)
def one(x):
    label, f, old, new, test = x
    if time.time() > stop: return
    src = (R.ND / f).read_text()
    if src.count(old) != 1: row = (label, "NOT-APPLIED", "-", test, f"anchor {src.count(old)} times")
    else:
        with tempfile.TemporaryDirectory() as d:
            nd = M0.mirror(Path(d)); (nd / f).write_text(src.replace(old, new))
            try: _, o = R.run_suite(nd, test)
            except subprocess.TimeoutExpired: o = "TimeoutExpired"
        b = re.search(rf"^(FAIL|ERROR): {re.escape(test)} .*?(?=^={{10,}}|^-{{10,}}\nRan |\Z)", o, re.M | re.S)
        last = [l for l in b[0].splitlines() if re.match(r"\w*(Error|Exception|Refusal)\b", l)] if b else []
        kind = "HARNESS" if HARNESS.search(o) else b[1] if b else "-"
        row = (label, "KILLED" if b and kind != "HARNESS" else "NOT-COUNTED" if b or kind == "HARNESS" else "SURVIVED", kind, test, (last[-1] if last else o[-150:]).replace("\t", " ").replace("\n", " ")[:200])
    with open(out, "a") as fh: fh.write("\t".join(row) + "\n")
with ThreadPoolExecutor(jobs) as ex: list(ex.map(one, todo))
