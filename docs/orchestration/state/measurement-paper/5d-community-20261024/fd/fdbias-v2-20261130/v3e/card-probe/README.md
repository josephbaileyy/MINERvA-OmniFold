# FDBIAS V3-early card probe (Amendment V3E plan step 2; for the director's GO and cov2d's ack; NOT RUN)

**By** limitation-resolver, under Amendment V3E (bound at `c2d4e9b0…`, #1611). The probe reads **configuration only**:
GENIE v3_00_04a's G18_02b tune cards, and the names, sizes and sha256 of the published `G1802b00000` spline files. It
fills Addendum 1 (card and spline file paths and shas, and the model class names) before any generation.

| file | what it does |
|---|---|
| `card-remote.sh` | fed to `bash -s` on one login node. It creates the sealed `/pscratch/sd/j/josephrb/fdbias-v3e-g1802b-20261201/card-probe/` (mkdir, not -p; a second run is refused) and copies the cards there whole. It hashes the spline files without decoding them, and extracts class names from `type="alg"` parameters with Python's ElementTree, which drops XML comments |
| `connect-card.sh` | the local connect (N2c's reviewed connect with the names changed). It refuses unless the GO sha equals the remote's sha and `BOUND`, and the output dir is new |
| `fence-check-card.sh` | N2c's fence method with the probe's paths. The protected list is the 36 cov2d paths plus `covfix-pg` |
| `harness-card.sh` | 113 local checks on a fake tree (`receipts/harness-card.txt`) |
| `mutants-card.sh` | 16 mutants, each killed by its own target case (`receipts/mutants-card.txt`) |

**The seal (G-V3E-2).** After the sealed dir is made, the script sends its stdout and stderr to `card-probe/raw.log`.
The session (the connect's `listing.out`) receives only the lines `say()` writes:
- step pass/fail;
- flavour, file names and counts;
- sizes and sha256;
- `CLASS <file> <param name> <genie::Class/Config>`.

An `alg` value that is not a class token prints as `NON-CLASS-VALUE <file> <name>`, without the value. No numeric
parameter, spline content, cross section or rate reaches the session. Every harness case checks four things:
- every session line matches one allowed format;
- stderr is empty;
- planted numeric and text sentinels, and a commented-out class, never reach the session;
- no float-like token appears outside the utc lines.

The H1 case also checks that the sealed copies keep the sentinels.

**Fail-closed outcomes**, each with its exact reason in the harness: no 3.10-2.17 prof flavour, no G18_02b config, the
flavours' cards differ, malformed XML, no class parameter, no spline dir, python3 missing, an existing `card-probe/`,
or a symlinked sealed path.

**Fence** (`receipts/fence-card.txt`, origin/main `6725967e`): CLEAR. 5 paths, 0 of 37 protected, 0 of 297 atime-named files.

**Cost:** one login-node ssh session of seconds to minutes (the spline hashes). No Slurm job.
