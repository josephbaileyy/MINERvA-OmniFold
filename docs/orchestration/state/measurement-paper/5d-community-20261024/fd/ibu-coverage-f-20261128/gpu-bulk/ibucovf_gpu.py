"""IBUCOV-F on Perlmutter GPU nodes (m3246_g): the job layout, the per-account charge gate and the CPU-vs-GPU
reproduction comparator (declaration section 15, amendment 5). The bound package is unchanged; this module builds on
ibucov_f_jobs (the parent directory) and changes no byte of it.

  * A GPU node has one EPYC 7763 (64 cores, 128 logical CPUs) and 256 GB (docs.nersc.gov/systems/perlmutter/
    architecture/), so a job holds LANES_GPU = 2 lanes of the bound layout's 64 logical CPUs and 110G each.
  * The account is m3246_g, QOS regular, -C gpu, with the node's GPUs requested (NERSC requires an explicit GPU request
    on GPU nodes); the units use the CPUs only.
  * The GPU charge gate keeps its own cap (CAP_GPU_NODE_H, DECISION-20261130b) apart from the CPU pilot's 56.4. A GPU
    node's AllocTRES billing value is never assumed: it is read from the reproduction job's own sacct row
    (per_node_billing) and passed in.
  * The reproduction test compares one unit's DECODED science contents, CPU pilot against GPU (amendment 4 of
    BINDING-3, the director's ruling of 2026-12-04): ks byte for byte; xsec finite on both sides and within the
    declared relative tolerance XSEC_RTOL; the controls by verdict (every boolean true on both sides), each residual
    under its own declared threshold on both sides, and every other numeric leaf within NONRESIDUAL_RTOL; every
    other science field exactly. Bit identity is not required: both sides run the same CPU code at 64 threads, and
    the reduction order is not deterministic (diag (a): max relative delta 1.05e-13). The job, seconds, env and
    deploy_head fields are excluded and recorded; file bytes are never compared.

usage: python3 -I -B ibucovf_gpu.py compare CPU_NPZ GPU_NPZ CPU_DONE GPU_DONE   exit 0 reproduces, 7 not
       python3 -I -B ibucovf_gpu.py repro-sbatch CONFIG DEPLOY               the reproduction job's script
       python3 -I -B ibucovf_gpu.py estimate-sbatch CONFIG DEPLOY            a 1-node 2-lane bulk-shaped script
       python3 -I -B ibucovf_gpu.py billing SACCT JOBID                       the GPU node's billing value
       python3 -I -B ibucovf_gpu.py gate SACCT LOG PER_NODE NEXT_LIMIT_S      the GPU charge gate
"""
import io
import json
import zipfile
import math
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ibucov_f_jobs as jobs  # noqa: E402
import ibucov_f_decide as decide  # noqa: E402  (PYTHON and HERE_REL, as the bound pilot script uses them)

ACCOUNT_GPU = "m3246_g"
QOS_GPU = "regular"
LANES_GPU = 2
GPUS_PER_NODE = 4
NODE_MEM_KB_GPU = 256 * 1024 * 1024
CAP_GPU_NODE_H = 100.0
REPRO_UNIT = "central_G18"
REPRO_NAME = "ibucovf_gpurepro"
REPRO_LIMIT = "00:30:00"
GPU_FAMILY = "ibucovf_gpu"
STEP_GRES = "export SLURM_STEP_GRES=none"   # amendment 5: no GRES for any srun step (the lanes run concurrently)
SCIENCE = ("schema", "unit", "kind", "tune", "extra", "seed", "argv", "controls", "miss_map",
           "refinement_random_state", "hflux_pt", "runner_sha256")
EXCLUDED = ("job", "seconds", "env", "deploy_head")   # amendment 4: deploy_head moved here (the CPU pilot ran at M')
XSEC_RTOL = 1e-10                # amendment 4: xsec's declared relative tolerance
NONRESIDUAL_RTOL = 1e-10         # amendment 4: a numeric controls leaf that is not a declared residual
RESIDUALS = {"/C-FILL/max_rel": "c_fill_rtol", "/C-ROO/max_rel": "c_roo_rtol", "/C-SIM/max_rel": "c_sim_rtol"}
CENTRAL_CONTROLS = ("C-CELLS", "C-DATA", "C-FILL", "C-G2R", "C-ROO", "C-SIM")   # ibucov_f_unit.CONTROLS["central"]
KEY_RE = re.compile(r"[A-Za-z0-9_.-]+")   # a controls key: no "/" or "[" (a flattened path never aliases another)
# Amendment 4 rev 3: the central controls' exact flattened leaves and kinds, from the RECORDED products (CPU pilot
# 62468058 and GPU reproduction 62555107 hold exactly these 15 leaves, of these kinds; a test pins it against both).
CENTRAL_LEAVES = {"/C-CELLS/finite/10": "bool", "/C-CELLS/finite/5": "bool", "/C-CELLS/pass": "bool",
                  "/C-DATA/argv_equal": "bool", "/C-DATA/dataFileSha256": "str", "/C-DATA/expected": "str",
                  "/C-DATA/pass": "bool", "/C-FILL/max_rel": "number", "/C-FILL/pass": "bool", "/C-G2R/pass": "bool",
                  "/C-ROO/max_rel": "number", "/C-ROO/pass": "bool", "/C-SIM/cells_covered": "int",
                  "/C-SIM/max_rel": "number", "/C-SIM/pass": "bool"}
KIND_NAMES = {"bool": "a boolean", "str": "a string", "number": "a number", "int": "an integer"}
XSEC_COLS = 224      # rev 3.1: the 2-D cells, ibucov_f_core NX * NY (14 * 16), as the readout requires
EXACT_INT = 2 ** 53   # an integer above this in magnitude is never converted to a float
CONFIG = Path(__file__).resolve().parent.parent / "config.json"   # the bound config: the residuals' own thresholds


def lanes_allowed_gpu(maxrss_kb: dict) -> int:
    """The lanes a GPU node holds at the pilot's largest per-unit MaxRSS, at most LANES_GPU."""
    return min(LANES_GPU, jobs.lanes_allowed(maxrss_kb, node_mem_kb=NODE_MEM_KB_GPU))


def _swap(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        raise ValueError("the bound job script holds %r %d times, not once" % (old, text.count(old)))
    return text.replace(old, new)


def sbatch_gpu(job_name: str, lanes: list, limit: str, cfg_path: str, deploy: str, out: str) -> str:
    """The bound job script (ibucov_f_jobs.sbatch) moved to a GPU node: account m3246_g, -C gpu with the node's GPUs
    requested, at most LANES_GPU lanes. Every other line is the bound one."""
    if not job_name.startswith(GPU_FAMILY):
        raise ValueError("job name %s is not in the %s family" % (job_name, GPU_FAMILY))
    if sum(1 for ln in lanes if ln) > LANES_GPU or not any(lanes):
        raise ValueError("a GPU job holds 1 to %d lanes" % LANES_GPU)
    text = jobs.sbatch(job_name, lanes, limit, cfg_path, deploy, out)
    text = _swap(text, "#SBATCH -A m3246\n", "#SBATCH -A %s\n" % ACCOUNT_GPU)
    text = _swap(text, "#SBATCH -q regular\n", "#SBATCH -q %s\n" % QOS_GPU)
    text = _swap(text, "#SBATCH -C cpu\n", "#SBATCH -C gpu\n#SBATCH --gpus-per-node=%d\n" % GPUS_PER_NODE)
    # Amendment 5: a step is otherwise given every GRES of the job, so the first lane's srun would take all the
    # node's GPUs and the next lane would wait for it; the units use the CPUs only.
    text = _swap(text, "set -eo pipefail\n", "set -eo pipefail\n%s\n" % STEP_GRES)
    return text


def _with_python(text: str) -> str:
    """The bound pilot script's IBUCOVF_PYTHON line (ibucov_f_decide.cmd_pilot_sbatch), after 'set -eo pipefail'."""
    return _swap(text, "set -eo pipefail\n", "set -eo pipefail\nexport IBUCOVF_PYTHON=%s\n" % decide.PYTHON)


def _paths(config: str):
    ns = json.loads(Path(config).read_text())["namespace"]
    if not re.fullmatch(r"/pscratch/sd/j/josephrb/ibucov-f-[a-z0-9-]+", ns):
        raise ValueError("namespace %r" % ns)
    return ns, "%s/deploy/%s/config.json" % (ns, decide.HERE_REL)


def repro_sbatch(config: str, deploy: str) -> str:
    """The reproduction job: REPRO_UNIT on one lane of a GPU node, writing to <namespace>/out-gpurepro (the CPU
    pilot's products in <namespace>/out are never overwritten)."""
    if not re.fullmatch(r"[0-9a-f]{40}", deploy):
        raise ValueError("DEPLOY must be a full 40-hex commit")
    ns, cfg_path = _paths(config)
    return _with_python(sbatch_gpu(REPRO_NAME, [[REPRO_UNIT]], REPRO_LIMIT, cfg_path, deploy, ns + "/out-gpurepro"))


def estimate_sbatch(config: str, deploy: str) -> str:
    """A bulk-shaped script for sbatch --test-only only (never submitted): one GPU node, two lanes, 11 h."""
    if not re.fullmatch(r"[0-9a-f]{40}", deploy):
        raise ValueError("DEPLOY must be a full 40-hex commit")
    ns, cfg_path = _paths(config)
    return _with_python(sbatch_gpu(GPU_FAMILY + "_estimate", [["uni_G18_MaRES_0"], ["lat_G18_Muon_Energy_MINOS_0"]],
                                   "11:00:00", cfg_path, deploy, ns + "/out-gpu-estimate"))


def _billing(tres: str):
    """The single positive billing value in an AllocTRES field, or None when the field has none (a pending job has
    no allocation yet). A malformed, repeated or non-positive billing value refuses."""
    if "billing=" not in tres:
        return None
    m = re.findall(r"(?:^|,)billing=(\d+)(?=,|$)", tres)
    if len(m) != 1 or tres.count("billing=") != 1 or int(m[0]) <= 0:
        raise ValueError("AllocTRES %r: not one positive billing value" % tres)
    return int(m[0])


def per_node_billing(sacct_lines, jid: str) -> int:
    """The billing value of the 1-node reproduction job, from its sacct allocation row (JobID|...|AllocTRES last).
    Refuses unless exactly one row carries the job id and exactly one positive billing value."""
    hits = [_billing(p[-1]) for p in (ln.strip().split("|") for ln in sacct_lines) if p and p[0] == jid]
    if len(hits) != 1 or hits[0] is None:
        raise ValueError("job %s: %d allocation rows, billing %s" % (jid, len(hits), hits))
    return hits[0]


def gate_gpu(sacct_lines, log: dict, per_node: int, next_limit_s: int, cap: float = CAP_GPU_NODE_H) -> dict:
    """The GPU charge gate: every logged GPU-family job priced at its limit while unfinished and at its elapsed once
    terminal, times its billed nodes (AllocTRES billing / the GPU node's measured billing, at least 1), plus the next
    job at its limit; a GPU-family job in sacct but not in the log refuses. ``log``: {jid: (limit_s, name)}."""
    if per_node <= 0:
        raise ValueError("the GPU node's billing value must be measured and positive")
    if next_limit_s < 0:
        raise ValueError("a negative next limit")
    gpu = {j: v for j, v in log.items() if v[1].startswith(GPU_FAMILY)}
    used, seen = 0.0, set()
    for ln in sacct_lines:
        p = ln.strip().split("|")
        if not ln.strip() or "." in p[0]:
            continue
        if len(p) < 5:
            raise ValueError("short sacct row %r" % ln)
        if not p[1].lower().startswith(GPU_FAMILY):
            continue
        if p[0] not in gpu:
            raise ValueError("%s is a %s job not in the submission log" % (p[0], GPU_FAMILY))
        if gpu[p[0]][1] != p[1]:   # amendment 5 rev 4: the scheduler's name for that id is the logged one
            raise ValueError("job %s is %r in sacct but %r in the log" % (p[0], p[1], gpu[p[0]][1]))
        if p[0] in seen:
            raise ValueError("job %s has more than one allocation row" % p[0])
        seen.add(p[0])
        b = _billing(p[4])
        nodes = max(1.0, b / per_node) if b is not None else 1.0     # no allocation yet: 1 node, the bound floor
        if jobs.terminal(p[2]) and not p[3].isdigit():   # amendment 5 rev 3: a negative or non-integer elapsed
            raise ValueError("job %s: ElapsedRaw %r is not a non-negative integer" % (p[0], p[3]))
        secs = int(p[3]) if jobs.terminal(p[2]) else gpu[p[0]][0]
        used += secs / 3600 * nodes
    used += sum(lim for j, (lim, _n) in gpu.items() if j not in seen) / 3600
    used += next_limit_s / 3600
    return {"used_node_h": used, "cap": cap, "pass": used <= cap}


def _load(npz_bytes: bytes) -> dict:
    with np.load(io.BytesIO(npz_bytes), allow_pickle=False) as z:
        if set(z.files) != {"ks", "xsec", "meta"}:
            raise ValueError("npz keys %s" % sorted(z.files))
        return {k: z[k] for k in z.files}


def _rel(x, y) -> np.ndarray:
    """|x - y| / max(|x|, |y|) elementwise, 0 where both are 0."""
    x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
    d, m = np.abs(x - y), np.maximum(np.abs(x), np.abs(y))
    out = np.zeros_like(d)
    np.divide(d, m, out=out, where=m > 0)
    return out


def _leaves(obj, path=""):
    """(path, value) for every leaf of nested dicts; any other value (a list included) is a leaf. A dict key outside
    KEY_RE raises ValueError."""
    if isinstance(obj, dict):
        if not obj:                 # rev 3.1: an empty object is itself a leaf, so the pin sees it
            yield path, obj
            return
        for k in sorted(obj):
            if not isinstance(k, str) or not KEY_RE.fullmatch(k):
                raise ValueError("controls key %r under %r is outside [A-Za-z0-9_.-]" % (str(k)[:40], path or "/"))
            yield from _leaves(obj[k], "%s/%s" % (path, k))
    else:
        yield path, obj


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


KIND_OK = {"bool": lambda v: isinstance(v, bool),
           "str": lambda v: isinstance(v, str),
           "number": _num,
           "int": _int}


def _finite(v) -> bool:
    """A float (or an integer of magnitude <= EXACT_INT) that is finite."""
    return math.isfinite(float(v))


def numbers_agree(u, v) -> bool:
    """Amendment 4's non-residual rule for two numbers: two integers must be equal exactly; otherwise every integer
    must be at most EXACT_INT in magnitude (so its float is exact), both finite, and within NONRESIDUAL_RTOL."""
    if _int(u) and _int(v):
        return u == v
    if any(_int(w) and abs(w) > EXACT_INT for w in (u, v)):
        return False
    return _finite(u) and _finite(v) and float(_rel(u, v)) <= NONRESIDUAL_RTOL


def _show(v) -> str:
    """A bounded rendering of a decoded value for a diff message (never the repr of a huge integer)."""
    if _int(v) and abs(v) > 10 ** 30:
        return "<an integer of %d bits>" % v.bit_length()
    if isinstance(v, (dict, list)):
        return "<a %s of %d items>" % (type(v).__name__, len(v))
    return "%.40r" % (v,)


def _no_dupes(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate JSON key %r" % (k[:40],))
        d[k] = v
    return d


def _json(text: str):
    """JSON with no duplicate key at any depth (the default decoder silently keeps the last)."""
    return json.loads(text, object_pairs_hook=_no_dupes)


def residual_thresholds(config_bytes: bytes) -> dict:
    """RESIDUALS' paths with their declared thresholds from the bound config's c2 block (each a positive number)."""
    cfg = _json(config_bytes.decode())
    c2 = cfg.get("c2") if isinstance(cfg, dict) else None
    if not isinstance(c2, dict) or not all(k in c2 for k in RESIDUALS.values()):
        raise ValueError("the config's c2 is not an object holding %s" % sorted(RESIDUALS.values()))
    out = {p: c2[k] for p, k in RESIDUALS.items()}
    if not all(_num(v) and 0 < v < 1 for v in out.values()):
        raise ValueError("residual thresholds %s" % out)
    return out


def controls_diffs(ca, cb, thr: dict) -> list:
    """Amendment 4's controls rule. Both sides hold exactly CENTRAL_CONTROLS, each an object whose pass is the boolean
    True; every key matches KEY_RE; both sides' flattened leaves are exactly CENTRAL_LEAVES, each of its kind. Then:
    (i) every boolean leaf is true on both sides; (ii) each declared residual is a number with 0 <= value <= its own
    threshold on both sides; (iii) every other number agrees by numbers_agree, and every other leaf exactly."""
    if not isinstance(ca, dict) or not isinstance(cb, dict):
        return ["controls are not objects"]
    if set(ca) != set(CENTRAL_CONTROLS) or set(cb) != set(CENTRAL_CONTROLS):
        return ["controls %s / %s are not the central set %s" % (sorted(ca), sorted(cb), list(CENTRAL_CONTROLS))]
    diffs = []
    for k in CENTRAL_CONTROLS:
        for side, c in (("cpu", ca), ("gpu", cb)):
            if not isinstance(c[k], dict):
                diffs.append("controls %s: the %s control is not an object" % (k, side))
            elif c[k].get("pass") is not True:
                diffs.append("controls %s: the %s pass verdict is %s, not true" % (k, side, _show(c[k].get("pass"))))
    if diffs:
        return diffs
    try:
        la, lb = dict(_leaves(ca)), dict(_leaves(cb))
    except ValueError as e:
        return ["controls: %s" % e]
    for side, lv in (("cpu", la), ("gpu", lb)):
        if set(lv) != set(CENTRAL_LEAVES):
            diffs.append("controls: the %s leaves are not the central leaves (missing %s, extra %s)"
                         % (side, sorted(set(CENTRAL_LEAVES) - set(lv)), sorted(set(lv) - set(CENTRAL_LEAVES))[:5]))
            continue
        for p, kind in sorted(CENTRAL_LEAVES.items()):
            if not KIND_OK[kind](lv[p]):
                diffs.append("controls %s: the %s value %s is not %s" % (p, side, _show(lv[p]), KIND_NAMES[kind]))
    if diffs:
        return diffs
    for p in sorted(la):
        u, v = la[p], lb[p]
        if p in thr:
            for side, w in (("cpu", u), ("gpu", v)):
                if not (_num(w) and 0 <= w <= thr[p]):
                    diffs.append("controls %s: the %s residual %s is not under its threshold %g" % (p, side, _show(w), thr[p]))
        elif isinstance(u, bool):
            if u is not True or v is not True:
                diffs.append("controls %s: %r / %r, both must be true" % (p, u, v))
        elif _num(u):
            if not numbers_agree(u, v):
                diffs.append("controls %s: %s / %s do not agree" % (p, _show(u), _show(v)))
        elif u != v:
            diffs.append("controls %s differs" % p)
    return diffs


def compare(cpu_npz: bytes, gpu_npz: bytes, cpu_done: bytes, gpu_done: bytes, config_bytes: bytes = None) -> dict:
    """The reproduction verdict (amendment 4): it reproduces only when ks agrees in dtype, shape and every byte; xsec
    agrees in dtype and shape, is finite on both sides and is within XSEC_RTOL elementwise; the controls pass
    controls_diffs; every other SCIENCE meta field agrees exactly; both meta carry exactly SCIENCE + EXCLUDED; and
    both .done verdicts are PASS for the reproduction unit."""
    thr = residual_thresholds(CONFIG.read_bytes() if config_bytes is None else config_bytes)
    a, b = _load(cpu_npz), _load(gpu_npz)
    diffs = []
    k1, k2 = a["ks"], b["ks"]
    if k1.dtype != k2.dtype or k1.shape != k2.shape or k1.tobytes() != k2.tobytes():
        diffs.append("ks differs (dtype %s/%s, shape %s/%s)" % (k1.dtype, k2.dtype, k1.shape, k2.shape))
    nk = None
    if k1.ndim != 1 or k2.ndim != 1:
        diffs.append("ks has %d/%d dimensions, not 1" % (k1.ndim, k2.ndim))
    elif k1.shape[0] == 0 or k2.shape[0] == 0:
        diffs.append("ks is empty")
    else:
        nk = k1.shape[0]
    x, y = a["xsec"], b["xsec"]
    xsec = {}
    if x.dtype != np.float64 or y.dtype != np.float64:
        diffs.append("xsec dtype %s/%s, not float64 on both sides" % (x.dtype, y.dtype))
    elif x.shape != y.shape:
        diffs.append("xsec shape %s/%s differs" % (x.shape, y.shape))
    elif x.ndim != 2:
        diffs.append("xsec has %d dimensions, not 2" % x.ndim)
    elif x.size == 0:
        diffs.append("xsec is empty")
    elif x.shape[0] != nk:          # nk is None for a ks that is not 1-D: never equal
        diffs.append("xsec has %d rows, not ks.shape[0] = %s" % (x.shape[0], nk))
    elif x.shape[1] != XSEC_COLS:
        diffs.append("xsec has %d columns, not %d" % (x.shape[1], XSEC_COLS))
    elif not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))):
        diffs.append("xsec has a non-finite element")
    else:
        r = _rel(x, y)
        xsec = {"max_rel": float(r.max()), "n_over_rtol": int(np.sum(r > XSEC_RTOL)),
                "rtol": XSEC_RTOL}
        if xsec["n_over_rtol"]:
            diffs.append("xsec: %d elements beyond relative %g" % (xsec["n_over_rtol"], XSEC_RTOL))
    ma, mb = _json(str(a["meta"])), _json(str(b["meta"]))
    if not isinstance(ma, dict) or not isinstance(mb, dict):
        raise ValueError("an npz meta is not a JSON object")
    for side, m in (("cpu", ma), ("gpu", mb)):
        if set(m) != set(SCIENCE) | set(EXCLUDED):
            diffs.append("%s meta keys %s" % (side, sorted(set(m) ^ (set(SCIENCE) | set(EXCLUDED)))))
    for k in SCIENCE:
        if k == "controls":
            diffs += controls_diffs(ma.get(k), mb.get(k), thr)
        elif json.dumps(ma.get(k), sort_keys=True) != json.dumps(mb.get(k), sort_keys=True):
            diffs.append("meta %s differs" % k)
    da, db = _json(cpu_done.decode()), _json(gpu_done.decode())
    for side, d in (("cpu", da), ("gpu", db)):
        if not isinstance(d, dict):
            diffs.append("%s .done is not an object" % side)
            continue
        if d.get("verdict") != "PASS":
            diffs.append("%s .done verdict %r" % (side, d.get("verdict")))
        if d.get("unit") != REPRO_UNIT:
            diffs.append("%s .done unit %r" % (side, d.get("unit")))
    if ma.get("unit") != REPRO_UNIT:
        diffs.append("the unit is %r, not %s" % (ma.get("unit"), REPRO_UNIT))
    return {"reproduces": not diffs, "diffs": diffs, "xsec": xsec,
            "excluded": {k: {"cpu": ma.get(k), "gpu": mb.get(k)} for k in EXCLUDED}}


def read_log(p) -> dict:
    """{jid: (limit_s, name)}. Amendment 5 rev 2: a duplicate id or a limit that is not a positive integer refuses
    (an overwritten row or a negative limit would undercount the GPU gate)."""
    out = {}
    for ln in Path(p).read_text().splitlines():
        if ln.strip():
            jid, lim, name = ln.split()
            if jid in out:
                raise ValueError("job %s is logged twice" % jid)
            if not lim.isdigit() or int(lim) <= 0:
                raise ValueError("job %s: limit %r is not a positive integer" % (jid, lim))
            out[jid] = (int(lim), name)
    return out


def main(argv) -> int:
    try:
        if len(argv) == 5 and argv[0] == "compare":
            r = compare(*(Path(x).read_bytes() for x in argv[1:]))
            print(json.dumps(r, indent=1, sort_keys=True, default=str))
            print("REPRO WITHIN TOLERANCE" if r["reproduces"] else "REPRO DIFFERS")
            return 0 if r["reproduces"] else 7
        if len(argv) == 3 and argv[0] in ("repro-sbatch", "estimate-sbatch"):
            print((repro_sbatch if argv[0] == "repro-sbatch" else estimate_sbatch)(*argv[1:]), end="")
            return 0
        if len(argv) == 3 and argv[0] == "billing":
            print(per_node_billing(Path(argv[1]).read_text().splitlines(), argv[2]))
            return 0
        if len(argv) == 5 and argv[0] == "gate":
            g = gate_gpu(Path(argv[1]).read_text().splitlines(), read_log(argv[2]), int(argv[3]), int(argv[4]))
            print(json.dumps(g, sort_keys=True))
            print("GO: within the GPU cap" if g["pass"] else "REFUSED: the GPU cap")
            return 0 if g["pass"] else 5
    except (ValueError, OSError, KeyError, TypeError, AttributeError, RecursionError, EOFError,
            zipfile.BadZipFile) as e:
        print("REFUSED: %s: %s" % (type(e).__name__, e))
        return 7
    print("REFUSED: usage: see the module docstring")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
