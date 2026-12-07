"""Print every evaluate() row as good<TAB>label<TAB>info (repr) from the check_sec4 in <dir>."""
import importlib.util, sys, os
d = sys.argv[1]; os.chdir(d); sys.path.insert(0, d)
spec = importlib.util.spec_from_file_location("c4", os.path.join(d, "check_sec4_receipts.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
for row in m.evaluate(m.load()):
    lab, good, info = row
    print(f"{'ok' if good else 'FAIL'}\t{lab}\t{info!r}")
