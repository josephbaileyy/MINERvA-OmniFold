"""PILOT-FB-S's derived job files: each one is its bound PILOT-FB parent with only the lines listed here changed
(STEP3-INTERFACE-SPEC.md §2, the compute-director's ruling (b) of 2026-12-09). The changes are the root, the job
family, the entry point and the variant check; for the stage copy pair (STEP3-INTERFACE-SPEC-ERRATUM-2.md), the stage,
the fence's family, the launcher's pin of the derived remote, and usage text. tests/test_fb_pilot_s.py rebuilds each
derived file from its parent and this table and requires the result to equal the file byte for byte.

The root and the family are the two constants below; the GO fixes their values (a change is one commit here plus the
rebuilt files, and its sha256s go to the compute-director before anything runs).

An entry is {parent line number (1-based): change}. A change is ("tokens", [(old, new), ...]): every old token occurs
in that line and is replaced; or ("lines", [line, ...]): the parent line is replaced by these lines, so an insertion
repeats the parent line first.
"""
ROOT_NAME = "pfbs-20261209"  # the run root /pscratch/sd/j/josephrb/<ROOT_NAME>; the stage is <ROOT_NAME>-stage
FAMILY = "pfbs_"  # the Slurm job-name family

PARENT_ROOT = "pfb-20261117"
ROOT = (PARENT_ROOT, ROOT_NAME)
PROBE = ("fb_pilot_probe.py", "fb_pilot_s.py")
ANALYZE = ("fb_pilot_analyze.py", "fb_pilot_s_analyze.py")
SBATCH = ("sbatch_pfb.sh", "sbatch_pfb_s.sh")
SMOKE = ("pfb_smoke_prep.sh", "pfb_s_smoke_prep.sh")
# Erratum 3 (STEP3-INTERFACE-SPEC-ERRATUM-3.md, in #1955; the compute-director, 2026-12-10): the inputs are read from
# the ensemble stage's copies, never cov2d's protected originals; the sha256 pins are unchanged.
# The originals are read from the bound parent's own lines (sbatch_pfb.sh :196-197), not retyped here: this file holds
# no copy of a protected path.


def _parent_inputs() -> tuple:
    from pathlib import Path
    lines = (Path(__file__).resolve().parents[1] / "sbatch_pfb.sh").read_text().split("\n")
    npz, bkg = lines[195], lines[196]
    if not (npz.startswith("NPZ=/") and bkg.startswith("BKG=/")):
        raise ValueError("sbatch_pfb.sh :196-197 are not its NPZ= and BKG= lines")
    return npz[len("NPZ="):], bkg[len("BKG="):]


ORIGINAL_NPZ, ORIGINAL_BKG = _parent_inputs()
STAGED_NPZ = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz"
STAGED_BKG = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/bkg_dump.npz"
NPZ_IN = (ORIGINAL_NPZ, STAGED_NPZ)
BKG_IN = (ORIGINAL_BKG, STAGED_BKG)
FAM = ("pfb_", FAMILY)

SBATCH_S = {
    9: ("tokens", [FAM]),
    11: ("tokens", [ROOT]),
    12: ("tokens", [ROOT]),
    13: ("lines", ["# PILOT-FB-S's one job (fix study step (iii), STEP3-INTERFACE-SPEC.md): PILOT-FB's job",
                   "# (PILOT-FB-DECLARATION.md rev 3 §4, §5.1, §7), derived from sbatch_pfb.sh (tests/fb_pilot_s_derived.py)."]),
    14: ("tokens", [SBATCH]),
    15: ("tokens", [ROOT]),
    18: ("tokens", [ROOT]),
    21: ("tokens", [FAM]),
    44: ("tokens", [SBATCH, SMOKE]),
    47: ("tokens", [SMOKE, ROOT]),
    49: ("tokens", [SBATCH, ROOT]),
    121: ("tokens", [ROOT]),
    122: ("tokens", [ROOT]),
    143: ("tokens", [FAM]),
    180: ("tokens", [ANALYZE]),
    183: ("tokens", [ANALYZE]),
    185: ("tokens", [ANALYZE]),
    189: ("tokens", [ANALYZE]),
    205: ("tokens", [PROBE]),
    225: ("tokens", [PROBE]),
    196: ("tokens", [NPZ_IN]),
    197: ("tokens", [BKG_IN]),
    258: ("tokens", [ANALYZE]),
}

SMOKE_S = {
    2: ("tokens", [("PILOT-FB's", "PILOT-FB-S's")]),
    5: ("tokens", [SMOKE, ROOT]),
    20: ("tokens", [SBATCH, SMOKE]),
    23: ("tokens", [SMOKE, ROOT]),
    25: ("tokens", [SBATCH, ROOT]),
    97: ("tokens", [ROOT]),
    153: ("tokens", [NPZ_IN]),
    154: ("tokens", [BKG_IN]),
    156: ("tokens", [PROBE]),
    164: ("tokens", [ANALYZE]),
}

VARIANT_LINE = 'VARIANT = "pfb-s-edges/1"  # fb_pilot_s.VARIANT: an S root\'s INDEX.json and every product\'s pfb_s block'
ANALYZE_S = {
    2: ("lines", ['"""PILOT-FB-S: fb_pilot_analyze.py\'s §5 analysis for a pfb-s-edges/1 run root (fix study step (iii)), derived',
                  'from fb_pilot_analyze.py (tests/fb_pilot_s_derived.py). Numpy only (plus RS1\'s bound analyzer).']),
    24: ("tokens", [("of_inputs_5d.npz and bkg_dump.npz", "the staged of_inputs_5d.npz and bkg_dump.npz")]),
    71: ("tokens", [NPZ_IN]),
    72: ("tokens", [BKG_IN]),
    80: ("tokens", [ROOT]),
    81: ("tokens", [ROOT]),
    87: ("lines", ['GATES = ("J", "G2", "G3", "identity")', VARIANT_LINE]),
    325: ("tokens", [('"binding": []}', '"binding": [], "z": []}')]),
    357: ("lines", [
        "            why = f\"the sidecar's gate bits {bits} are not the product meta's gates_pass {blk.get('gates_pass')}\"",
        '        elif not isinstance(meta.get("pfb_s"), dict) or meta["pfb_s"].get("variant") != VARIANT:',
        '            why = "the product\'s meta has no pfb_s witness block of the pfb-s-edges/1 variant"']),
    363: ("lines", [
        "                out[g].append(tag)",
        '        z = meta["pfb_s"].get("z")',
        '        if not isinstance(z, dict) or z.get("pass") is not True:  # PREMISE FAILED (z), fix study §3.2',
        "            out[\"z\"].append(tag)"]),
    379: ("lines", [
        "            bad.append(f\"edges: INDEX.json's schema is {index.get('schema')!r}, not 'pfb-edges/1'\")",
        '        if index.get("variant") != VARIANT:',
        "            bad.append(f\"edges: INDEX.json's variant is {index.get('variant')!r}, not {VARIANT!r}\")"]),
    449: ("tokens", [('(*GATES, "binding")', '(*GATES, "binding", "z")')]),
    496: ("tokens", [('("G2", "G3", "identity")', '("G2", "G3", "identity", "z")')]),
}

# The stage copy (STEP3-INTERFACE-SPEC.md erratum 2; the compute-director, 2026-12-10). The changes allowed are the
# declared stage, the fence's S family (added beside pfb_, not in its place), the launcher's pin of the derived
# remote (its path and its sha256, one line), and usage and docs text. The bootstrap (BOOT) is unchanged.
COPY_REMOTE = ("pfb_copy_remote.py", "pfb_s_copy_remote.py")
COPY_LAUNCH = ("pfb_copy_launch.sh", "pfb_s_copy_launch.sh")
PARENT_COPY_REMOTE_SHA256 = "6e38baa49a13c41a9370fe3db048e26fe0a5e382c78aca898e95d1ebb2c6faba"  # pfb_copy_launch.sh:18
COPY_REMOTE_S_SHA256 = "686006bbaf09a2f332f6f5a3fa14e9db0719cb8811af72ccdddc4f30d9351568"  # sha256 of pfb_s_copy_remote.py
COPY_REMOTE_S = {
    2: ("lines", ['"""PILOT-FB-S\'s copy connect (fix study step (iii), STEP3-INTERFACE-SPEC.md erratum 2), derived from',
                  "pfb_copy_remote.py (tests/fb_pilot_s_derived.py): only the declared stage, the fence's pfbs_ family and",
                  "this text differ. The parent: PILOT-FB's copy connect (PILOT-FB-BINDING-1 addendum C1, ruling 3 step 3;",
                  "revision 2, the copy-connect read's"]),
    9: ("tokens", [COPY_REMOTE]),
    10: ("tokens", [COPY_REMOTE]),
    48: ("tokens", [ROOT]),
    79: ("tokens", [("|pfb_|", f"|pfb_|{FAMILY}|")]),
    516: ("tokens", [COPY_REMOTE]),
}
COPY_LAUNCH_S = {
    2: ("lines", ["# PILOT-FB-S's copy connect launcher (fix study step (iii), STEP3-INTERFACE-SPEC.md erratum 2), derived",
                  "# from pfb_copy_launch.sh (tests/fb_pilot_s_derived.py): only the remote's name and sha256 pin and this text",
                  "# differ. The parent: PILOT-FB's copy connect launcher (PILOT-FB-BINDING-1 addendum C1, ruling 3 step 3;",
                  "# revision 2, K1): RS1's 21 A0"]),
    4: ("tokens", [COPY_REMOTE]),
    11: ("tokens", [COPY_LAUNCH]),
    18: ("tokens", [COPY_REMOTE, (PARENT_COPY_REMOTE_SHA256, COPY_REMOTE_S_SHA256)]),
}

DERIVED = {
    "sbatch_pfb_s.sh": ("sbatch_pfb.sh", SBATCH_S),
    "pfb_s_smoke_prep.sh": ("pfb_smoke_prep.sh", SMOKE_S),
    "fb_pilot_s_analyze.py": ("fb_pilot_analyze.py", ANALYZE_S),
    "pfb_s_copy_remote.py": ("pfb_copy_remote.py", COPY_REMOTE_S),
    "pfb_s_copy_launch.sh": ("pfb_copy_launch.sh", COPY_LAUNCH_S),
}


def derive(parent_text: str, table: dict) -> str:
    """The derived file's text: the parent with exactly the table's lines changed. Raises ValueError if a token is
    absent from its line, a change leaves its line unchanged, or a line number is outside the parent."""
    lines = parent_text.split("\n")
    out = []
    for i, line in enumerate(lines, 1):
        if i not in table:
            out.append(line)
            continue
        kind, arg = table[i]
        if kind == "tokens":
            new = line
            for old, rep in arg:
                if old not in new:
                    raise ValueError(f"line {i}: the token {old!r} is absent")
                new = new.replace(old, rep)
            if new == line:
                raise ValueError(f"line {i}: the change leaves the line unchanged")
            out.append(new)
        elif kind == "lines":
            if list(arg) == [line]:
                raise ValueError(f"line {i}: the change leaves the line unchanged")
            out.extend(arg)
        else:
            raise ValueError(f"line {i}: unknown change kind {kind!r}")
    bad = [k for k in table if not 1 <= k <= len(lines)]
    if bad:
        raise ValueError(f"line numbers outside the parent: {bad}")
    return "\n".join(out)
