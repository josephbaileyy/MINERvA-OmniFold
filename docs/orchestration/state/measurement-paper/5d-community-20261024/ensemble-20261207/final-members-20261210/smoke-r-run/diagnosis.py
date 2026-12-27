"""Diagnosis only, not the pass rule: (1) m4e's flags in the table fixed before the run, (2) does anything besides the
flag line refuse? The rule's text is changed in memory for that one line; no file is written. Kept as it ran, on the tree at
b5ee4f7fde9f60e590c2e6565de74afd3232e956: it needs the old rule there and stops at its assert on the corrected one."""
import json
import sys
from pathlib import Path

F = Path("/home/agent/wt-eav139-checks/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/final-members-20261210")
OUT, M = sys.argv[1], "b5ee4f7fde9f60e590c2e6565de74afd3232e956"
for a in json.loads((F / "tables/reval-members.json").read_text())["attempts"]:
    c = a["cmd"]
    print(a["attempt"], "member", a["member"], "| arguments after --:", [x for x in c[c.index("--") + 1:] if x.startswith("--")])
    if a["attempt"] == "m4e":
        print("   note:", a["note"])
        print("   mc-fraction", c[c.index("--mc-fraction") + 1])
src = (F / "check_reval.py").read_text()
old = 'if flags != ([] if writer == "s5p_nullexp" else "ABSENT"):'
new = ('if flags != (["--expectation", "--mc-fraction", "--no-nuisance"] if a == "m4e" else '
       '[] if writer == "s5p_nullexp" else "ABSENT"):')
assert src.count(old) == 1
ns = {"__file__": str(F / "check_reval.py"), "__name__": "diag"}
exec(compile(src.replace(old, new), "check_reval.py (flag line changed)", "exec"), ns)
print("rest of the rule, flag line changed for m4e:", ns["main"]([OUT, "smoke-r", M]))
