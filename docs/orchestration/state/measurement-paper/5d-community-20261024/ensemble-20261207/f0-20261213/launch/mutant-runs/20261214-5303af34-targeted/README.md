# F0 launch: the targeted re-run of the five caea7a9a survivors, at 5303af34 (2026-12-14, omni-fleet)

The director approved this run in place of the full 92, under a gate (below). Head:
5303af349081637722086b5d507dff434cad8a25, tree clean.

- What changed since caea7a9a:
  - receipts: 55d6d586, acc4f459;
  - tests only: 74b08c0b;
  - a merge of origin/main: ddade4d4. It brought #2187's fleet_test_support; it changed no BOUND file, and fill --check and LOGIN-PINS are OK;
  - the KI-128 row: 5303af34.
- Run: `chain.sh.txt` (verbatim), detached, self-gated on tier3's pid 2695308 per the ops GO.
  - nice 19; threads 1; 1 worker (the PGREP lines); /usr/bin/python3 3.12.3.
  - `slot-log.txt` (verbatim): launch START 20:56:14Z, END 20:57:24Z, rc 0; connect START 20:57:24Z, END 20:59:01Z, rc 0. Stop 300 s each.
- Result:
  - `launch-full-run.txt`: A6-date-unchecked KILLED, 1/1.
  - `connect-full-run.txt`: K5-cert-margin, F2-symlink, F4-pw-re and F6-no-pw-dir KILLED, 4/4.
  - Each run's own skip gate passed first: LIVE 0 skips; BASELINE rc 0, 0 skips.
- Combined with the caea7a9a full run (`../20261214-caea7a9a/`, 52/53 + 35/39, F14 KILLED): every one of the 92 mutants
  is killed.

## The director's gate for a targeted run

1. **No assertion removed or loosened.** The test diff caea7a9a..5303af34 is ` 2 files changed, 52 insertions(+)`, with 0 removed lines. The added
   "(not a plain file:" assertion is stricter.
2. **Identical bytes.** Scripts, filler and runners match caea7a9a, by sha256:

| file | sha256 at caea7a9a (and at 5303af34) | |
|---|---|---|
| `login_f0.sh` | da5b0137068940c0178aa27c03c586c4c94d4cd655f86dbb3bceb133dc20ccb9 | equal |
| `connect_f0.sh` | 3dbae95bb857a7b315c0db69545976cade28b5374fb0b2d512ed6cb78c61f032 | equal |
| `fetch_f0.sh` | e3d5dc5abf95eafce8e5cb60f26a213b78dddb27e557806af5fd8b34d53dd651 | equal |
| `fill_f0_launch_pins.py` | 01b9782bd3aa034f2721baab24ede524a9fa03f8171bc03b6555c2e2b4ab5926 | equal |
| `tests/mutants_f0_launch.py` | c92ec288732e26347714df331fd9dc1c9f11d63324d541e1aeebc40eb2f19efb | equal |
| `tests/mutants_f0_connect.py` | 68a01dec86b982943f9c84da71f7506c51620bb59855b9c25958184ab2960aa9 | equal |

## Skip gate at this head (DIR-RULING-POWER-SKIP-20261214), baseline-only, 20:41–20:44Z

| file | rc | result |
|---|---|---|
| `launch-baseline.txt` | 0 | live 0 skips; mirror 0 skips |
| `launch-plant.txt` | 2 | the no-.git mirror FAILS (failures=2) and stops |
| `connect-baseline.txt` | 0 | live 0 skips; mirror (real git) 0 skips |
| `connect-plant.txt` | 2 | the no-.git mirror FAILS (errors=13, the RuntimeError that #2187's fleet_test_support raises where it used to skip) and stops |
