#!/usr/bin/env python3
"""Test fixture (binding 2 AMENDMENT 1): the configs make_config_b2.py would write, from this checkout's committed
records, with SYNTHETIC ENSEMBLE section 8 records in place of the fetched ones (which do not exist until section 8
runs). Each record has section 8's shape (run_latredump.py dump_one): the signal sha is the real latunf pin, the bkg
sha a stand-in. Used by test_fill_b2.py and test_connect_b2.py; never by the job or the connect.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_config_b2 as mk  # noqa: E402

S8REL = "s8rec"


def s8_record(e, npz_sha, bkg_sha):
    names = [f"lat_{e}.npz", f"lat_{e}_bkg.npz"]
    return {"endpoint": e, "verdict": "PASS", "outputs_sha256": {names[0]: npz_sha, names[1]: bkg_sha},
            "test_i": {"dumper_rc": 0, "pass": True, "printed": {"npz_sha256": npz_sha, "bkg_sha256": bkg_sha}},
            "test_ii": {"pin": npz_sha, "new": npz_sha, "equal": True},
            "cmd": ["python", "-B", "mnv_guarded_run.py", "--", "s5p_input_dumps.py", "lateral",
                    "--out", f"{mk.S8_DUMPS}/{names[0]}", "--out-bkg", f"{mk.S8_DUMPS}/{names[1]}"]}


def write_configs(src_repo, repo, bdir):
    """Write the amended pilot and prod configs and protected-list.txt into bdir (inside repo), and the ten synthetic
    section 8 records into repo/S8REL. Records, code and the protected list come from src_repo (this checkout)."""
    prot = mk.protected(src_repo)
    active, ref, cvomni_sha = mk.records(src_repo)
    os.makedirs(os.path.join(repo, S8REL), exist_ok=True)
    s8 = {}
    for e in mk.ENDPOINTS:
        rel = f"{S8REL}/{e}.json"
        with open(os.path.join(repo, rel), "w") as f:
            json.dump(s8_record(e, ref[e], hashlib.sha256(f"bkg-{e}".encode()).hexdigest()), f, indent=1)
            f.write("\n")
        s8[e] = (ref[e], hashlib.sha256(f"bkg-{e}".encode()).hexdigest(), rel, mk.sha256(os.path.join(repo, rel)))
    plf = os.path.join(bdir, "protected-list.txt")
    with open(plf, "w") as f:
        f.write("# cov2d_protected_paths from " + mk.PROTECTED_JSON + "\n" + "\n".join(prot) + "\n")
    opener = mk.root_opener(src_repo)
    for mode in ("pilot", "prod"):
        root = f"{mk.P}/eav139-b2-{mode}"
        code = {f"{root}/deploy/{r}": mk.sha256(os.path.join(src_repo, r)) for r in mk.closure(src_repo, mk.ROOTS_M)}
        eps = [mk.PILOT] if mode == "pilot" else [e for e in mk.ENDPOINTS if e != mk.PILOT]
        for e in eps:
            cfg = mk.make_cfg(mode, e, root, prot, mk.sha256(plf), code, opener, active, ref, cvomni_sha, s8)
            with open(os.path.join(bdir, f"config-{mode}-{e}.json"), "w") as f:
                json.dump(cfg, f, indent=1, sort_keys=True)
                f.write("\n")
    return s8
