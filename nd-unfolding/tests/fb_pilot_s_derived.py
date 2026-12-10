"""PILOT-FB-S's derived job files: each one is its bound PILOT-FB parent with only the lines listed here changed
(STEP3-INTERFACE-SPEC.md §2, the compute-director's ruling (b) of 2026-12-09). The changes are the root, the job
family, the entry point and the variant check. tests/test_fb_pilot_s.py rebuilds each derived file from its parent
and this table and requires the result to equal the file byte for byte.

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
    258: ("tokens", [ANALYZE]),
}

SMOKE_S = {
    2: ("tokens", [("PILOT-FB's", "PILOT-FB-S's")]),
    5: ("tokens", [SMOKE, ROOT]),
    20: ("tokens", [SBATCH, SMOKE]),
    23: ("tokens", [SMOKE, ROOT]),
    25: ("tokens", [SBATCH, ROOT]),
    97: ("tokens", [ROOT]),
    156: ("tokens", [PROBE]),
    164: ("tokens", [ANALYZE]),
}

VARIANT_LINE = 'VARIANT = "pfb-s-edges/1"  # fb_pilot_s.VARIANT: an S root\'s INDEX.json and every product\'s pfb_s block'
ANALYZE_S = {
    2: ("lines", ['"""PILOT-FB-S: fb_pilot_analyze.py\'s §5 analysis for a pfb-s-edges/1 run root (fix study step (iii)), derived',
                  'from fb_pilot_analyze.py (tests/fb_pilot_s_derived.py). Numpy only (plus RS1\'s bound analyzer).']),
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

DERIVED = {
    "sbatch_pfb_s.sh": ("sbatch_pfb.sh", SBATCH_S),
    "pfb_s_smoke_prep.sh": ("pfb_smoke_prep.sh", SMOKE_S),
    "fb_pilot_s_analyze.py": ("fb_pilot_analyze.py", ANALYZE_S),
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
