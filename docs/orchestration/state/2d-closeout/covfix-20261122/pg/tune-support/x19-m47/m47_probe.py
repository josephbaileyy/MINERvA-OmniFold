import importlib.util, re, shutil, sys
from pathlib import Path
PG = Path.home() / "tunegen-r19-wt/docs/orchestration/state/2d-closeout/covfix-20261122/pg"
s = importlib.util.spec_from_file_location("mutrun", PG / "mutrun.py"); R = importlib.util.module_from_spec(s); s.loader.exec_module(R)
s2 = importlib.util.spec_from_file_location("tsm", PG / "tune-support/mutants.py"); M = importlib.util.module_from_spec(s2); s2.loader.exec_module(M)
mut = [m for m in M.M if m[3] == "r4: compressed objects not inflated"]; print("matches", len(mut)); assert len(mut) == 1
f, old, new, what, suite = mut[0][:5]; count = mut[0][5] if len(mut[0]) > 5 else 1
tmp = R.sandbox()
try:
    src = (tmp / f).read_text(); assert src.count(old) == count
    (tmp / f).write_text(src.replace(old, new))
    rc, out, to = R.run_suite(tmp, suite)
    print("suite", suite, "rc", rc, "timeout", to, "classify", R.classify(rc, out, to))
    print("ERROR lines:", re.findall(r"^ERROR: .*$", out, re.M))
    print("n FAIL", len(re.findall(r"^FAIL: ", out, re.M)), "| any _FailedTest:", "_FailedTest" in out,
          "| import/syntax line:", bool(re.search(r"^(ImportError|ModuleNotFoundError|SyntaxError)\b", out, re.M)))
    i = out.find("ERROR: test_loader_and_shell_hooks_refuse")
    j = out.find("\n=====", i + 10) if i >= 0 else -1
    blk = out[i:j if j > 0 else i + 3000] if i >= 0 else ""
    print("--- the loader test's error block, last 12 lines:"); print("\n".join(blk.splitlines()[-12:]))
    print([l for l in out.splitlines() if l.startswith(("Ran ", "FAILED", "OK"))])
finally:
    shutil.rmtree(tmp)
