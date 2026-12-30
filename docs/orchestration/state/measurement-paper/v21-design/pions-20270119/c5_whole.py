"""Control 5 of pp_fit.py at its full size, on a machine without scikit-learn: python -B c5_whole.py       (LightGBM 4.6.0; 2 x 5 threads, about 2 minutes)"""
import os
import time

import local_lgbm
import pp_fit as F

tools = F.Tools(os.path.dirname(os.path.abspath(F.__file__)) + "/carried", 5)
tools.core.make_estimators = local_lgbm.make_estimators
t0 = time.time()
with tools.settings():
    F.control_5(tools, 2, lambda *f: print(*f))
print("passed, %.0f s" % (time.time() - t0))
