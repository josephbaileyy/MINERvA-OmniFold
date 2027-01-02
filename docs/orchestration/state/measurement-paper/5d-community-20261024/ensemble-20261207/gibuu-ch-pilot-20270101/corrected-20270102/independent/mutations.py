"""Check that the separate validation rejects each family of planted output errors."""
import runpy
import numpy as np
from contextlib import nullcontext,redirect_stdout
from io import StringIO
from unittest.mock import patch

load=np.load
with load("numbers.npz") as f:
    clean=dict(f)
for key in ["gen__corrected__pt__events","gen135__today__joint72__xsec",
            "ana_mn__corrected__regions16__error","gen__fineB__share",
            "gen__fineA__mask","gen__corrected__pt__nonpos",
            "mode_corrected","r_today","k_corrected","counts_today",
            "D__pt_pz","Dweight__pt","joint72_ids"]:
    damaged=clean[key].copy()
    if key.endswith("nonpos"): damaged=np.append(damaged,-1)
    elif damaged.dtype==bool: damaged.flat[0]=~damaged.flat[0]
    else: damaged.flat[0]=255 if damaged.dtype.kind=="u" else -999
    class Changed(dict):
        files=list(clean)
    def injected(path,*args,**kwargs):
        if path=="numbers.npz": return nullcontext(Changed({**clean,key:damaged}))
        return load(path,*args,**kwargs)
    with patch.object(np,"load",injected),redirect_stdout(StringIO()):
        try: runpy.run_path("verify.py")
        except AssertionError as e:
            assert key in str(e),str(e)[:150]
        else: raise AssertionError("missed "+key)
    print("rejected",key)
