# STEP3-INTERFACE-SPEC.md, erratum 3 (§2: the derived files read the staged input copies)

**By:** the limitation-resolver lane, the spec's author. The compute-director accepted this erratum on 2026-12-10.
The spec itself (sha256 `e285c049…`) is not edited; this file amends it, after errata 1 and 2.

**The gap.** Three derived files keep their parents' input paths. Those name the two originals that the cov2d lane
protects, which no other lane may read:
- `pfb_s_smoke_prep.sh` lines 153-154 (`NPZ=`, `BKG=`);
- `sbatch_pfb_s.sh` lines 197-198 (`NPZ=`, `BKG=`);
- `fb_pilot_s_analyze.py` lines 72-73 (`NPZ =`, `BKG =`) and its docstring line 25.

Step (ii) reads the staged copies instead (its condition (e)). The bound `fb_pilot_probe.check_namespace` checks only
the expected digests (lines 111-113), not the paths.

**§2, the derived job files: one more allowed change, in these three files only.** The inputs are read from the
staged copies:
- `NPZ` becomes `/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz`;
- `BKG` becomes `/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/bkg_dump.npz`;
- doc text that names those inputs changes to match.

The digest pins (`--expect-npz-sha256 07fccc1a…`, `--expect-bkg-sha256 2addac8f…`) do **not** change, so §2's "Inputs"
are the same data, and §2's "do not add any new data input" holds. A test must fail if any derived file or S file
names either original. No bound file changes.
