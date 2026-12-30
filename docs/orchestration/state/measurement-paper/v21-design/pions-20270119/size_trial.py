"""Made-up events: does R for the twelve periods, estimated from all and half of 720,000 events, come out right? python -B size_trial.py      (4 divisions, 2 x 3 threads, about 5 minutes)"""
import os

import numpy as np

import local_lgbm
import pp_fit as F

tools = F.Tools(os.path.dirname(os.path.abspath(F.__file__)) + "/carried", 3)
tools.core.make_estimators = local_lgbm.make_estimators
s = F.Sample(tools, F.made_up())
ways, out = ("none", "up", "down"), []
with tools.settings():
    for d in (1, 2, 3, 4):
        row = []
        for small in (False, True):
            todo = [("pion", d, "signs", c, 5) + (("half",) if small else ()) for c in ways]
            got = F.unfold_all(s, todo, 2)
            data = s.parts(d, small)[1]
            true = {c: s.cells("pion", (s.w_truth * s.data_weight("pion", d, c, small))[data], data) for c in ways}
            row.append(F.recovered({c: got[k][0] for c, k in zip(ways, todo)}, true)[0])
        out.append(row + [row[0] + F.GROW * (row[0] - row[1])])
        print("division %d: all %.4f, half %.4f, twelve periods %.4f" % (d, *out[-1]), flush=True)
a = np.array(out)
print("mean", a.mean(0).round(4), "spread", a.std(0, ddof=1).round(4))
