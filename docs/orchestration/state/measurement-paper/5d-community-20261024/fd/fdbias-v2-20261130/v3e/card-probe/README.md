# FDBIAS V3-early card probe (Amendment V3E plan step 2; run 1 STOPPED 2026-12-02; retry r2 for the director's GO and cov2d's ack)

**By** limitation-resolver, under Amendment V3E (bound at `c2d4e9b0…`, on main by #1611). The probe reads
**configuration only**: GENIE v3_00_04a's G18_02b tune cards, and the names and sha256 of the published
`G1802b00000` spline files. It fills Addendum 1 (card and spline file paths and shas, and the model class names) before
any generation.

| file | what it does |
|---|---|
| `card-remote.sh` | fed to `env -u FDBIAS_V3E_TEST_ROOT -u BASH_ENV bash --norc --noprofile -s` on one login node. It creates the sealed `/pscratch/sd/j/josephrb/fdbias-v3e-g1802b-20261201/card-probe-r2/` (mkdir, not -p; a second run is refused). Every step-0 pscratch call runs under `timeout 120` and stops with a named reason. It copies every G18_02b card there whole; `G18_02b_00_000/` must exist and hold a card. It hashes the spline files without decoding them, and extracts `type="alg"` values with Python's ElementTree, which drops comments and processing instructions |
| `connect-card.sh` | the local connect (N2c's reviewed connect, adapted). It refuses unless the GO sha equals the remote's sha and `BOUND`, and the output dir is new. It sends the saved copy `remote-command.txt`, re-hashed against `BOUND`. ssh keepalives (`ServerAliveInterval=10`, `ServerAliveCountMax=3`), and a local wall that sends TERM to the ssh after 300 s (`CARD_CONNECT_WALL` may only shorten it) |
| `fence-check-card.sh` | N2c's fence method with the probe's paths. The protected list is the 36 cov2d paths plus `covfix-pg`. It STOPs (rc 2) when a ref has no production config or no protected paths |
| `harness-card.sh` | 158 local checks on fake trees, with a stubbed ssh for the connect (`receipts/harness-card.txt`) |
| `mutants-card.sh` | 36 mutants of the remote and the connect, each killed by its own target case (`receipts/mutants-card.txt`) |

**The seal (G-V3E-2).** After the sealed dir and its `raw.log` exist, all stdout and stderr go to `raw.log`. A canary
line written there proves the redirect works. The session (the connect's `listing.out`) receives only the lines
`say()` writes:
- step pass/fail;
- counts and sha256 (file sizes go only to the sealed `sizes.txt`, the director's ruling of 2026-12-02);
- the flavour (from a strict pattern);
- card and spline names, parameter names and class values, every name passing `sn()` first.

`sn()` replaces any name holding a word token that starts with a digit (`0.99`, `1e-38`, `x/1`) by `WITHHELD`. A class
line needs a value that is a strict class token (`genie::Name/Config`, Config starting with a letter) and passes `sn()`.
Anything else is `NON-CLASS-VALUE <file> <name>`, with no value.

Every harness case checks three things:
- stderr is empty;
- every session line matches one allowed format, in which each name field consists of letter- or underscore-initial tokens;
- no planted sentinel reaches the session: plain, exponent, CDATA, entity, processing instruction, a commented-out class, numeric file names, or the canary.

H1 checks that the sealed copies keep the sentinels and that `raw.log` holds the canary.

**Fail-closed outcomes**, each with its exact reason in the harness:
- no 3.10-2.17 prof flavour;
- no G18_02b config, or no `G18_02b_00_000`, or no card in it;
- the flavours' cards differ;
- malformed XML;
- no class parameter;
- no spline dir;
- an empty or invalid sha;
- python3 missing;
- an existing `card-probe/`;
- a symlinked sealed path.

**Review:**
- Grok read 1 (`receipts/grok-read-card-1/`, on 456a28cc): READY AFTER FIXES, with 1 BLOCKER (the class regex). Fixed in 0e8e31dd.
- Grok read 2 (`receipts/grok-read-card-2/`, on 0e8e31dd): READY, with 9 MINORs.
- The director then asked for `-u BASH_ENV` on the connect (one token, no new read). Harness 118/0 and mutants 26/26 were re-run at those bytes.

**Accepted residuals** (the director, 2026-12-02):
- The outer login shell's own rc files run before `env … bash --norc`, as for every earlier connect, and client ssh diagnostics share `listing.err`. Neither reads a card.
- Two same-user races: the saved copy is hashed and then read again by ssh, and `raw.log` could be replaced between its pre-open and the `exec`.
- Letter-prefixed tokens such as `genie::X/e38` or `A_0_99` pass `CLSRE` and `sn()` and could print as CLASS. Real cards use the rejected forms (`1.5e-38`, `/1`, `e-38`) for numeric values.
- The `wc -c` size is unchecked. A failed `wc` would leave an empty size in the sealed `sizes.txt`; sizes never reach the session.
- A card or spline name containing a tab, or with leading or trailing spaces, can split a record or fail on the wrong path. Printed fields still pass `sn()`.
- Five mutants (`notuneid`, `notunedir`, `nouse`, `nopycheck`, `noxsecdir`) are killed only because the FAIL sentence changes; the run still stops.

**Fence** (`receipts/fence-card.txt`, origin/main `5c489f3c`): CLEAR. 6 paths (incl. card-probe-r2), 0 of 37 protected, 0 of 297 atime-named files.

**Run 1, STOPPED** (`out-card-20261202/`, committed before reading at d9a916b9; ACK-COV2D-V3ECARD-20261202T025344Z, spent):
- the connect launched at 02:54:07Z and printed only `utc` and `node login03`;
- it hung at step 0, a pscratch metadata call, so no card or spline was read;
- it was stopped with TaskStop at about 03:20:10Z, and the remote exit was not observed;
- cov2d's own guard ssh also hung that night.

The run may have left `$SEAL/card-probe/`. That dir is **ABANDONED**: it is never opened and nothing is deleted on NERSC. H10 checks that the retry leaves it unchanged.

**Retry r2** (the director's ruling, 2026-12-02):
- `OUT=$SEAL/card-probe-r2`;
- `timeout 120` on every step-0 pscratch call, with the H9 cases covering all 7 hang points;
- the connect's keepalives and 300 s local wall, with H8 covering the wall kill, the rejected override and the outputs after a kill;
- it runs only after cov2d's health probe PASSES.

**Cost:** one login-node ssh session of seconds to minutes (the spline hashes). No Slurm job.
