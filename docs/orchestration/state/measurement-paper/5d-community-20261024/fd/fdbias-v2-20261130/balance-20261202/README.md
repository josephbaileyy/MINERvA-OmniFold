# NERSC balance read for FDBIAS Amendment A's pricing (2026-12-02; for the director's GO and cov2d's ack; NOT RUN)

**By** limitation-resolver, at the director's request of 2026-12-02. Amendment A's toys cost 206.57 CPU node-h at N=300,
and the last read m3246 CPU balance was about 141.6 node-h. So A3 is priced on m3246_g, and both balances need a fresh
read.

| file | sha256 | what it does |
|---|---|---|
| `balance-remote.sh` | `5dfcedbb0e623d73cc7ee4a33006be5bf05a587fa920cb626a2eec7944ca137b` | runs `iris` once under `timeout 60` on a login node. It prints only iris's header line and the lines whose first field is exactly `m3246` or `m3246_g`, then `BALANCE-READ PASS` (both rows) or `BALANCE-READ FAIL: <reason>`. It reads no file, writes nothing and submits no job |
| `connect-balance.sh` | `598caaa699a9e634f0cb9ae55f0af7adc89199afa1dd37ff215fc78f9e07d1e6` | the V3E card probe's reviewed connect, adapted: BOUND to the remote; `env -u BASH_ENV bash --norc --noprofile -s`; ssh keepalives; a 120 s local wall (an override may only shorten it); the saved copy is what is sent |
| `harness-balance.sh` | | 36 local checks with iris, timeout and ssh stubbed (`receipts/harness-balance.txt`) |
| `mutants-balance.sh` | | 13 mutants, each killed by its own target (`receipts/mutants-balance.txt`) |

**Fence:** it opens no file path on NERSC (only the `iris` command), so there is nothing to test against the 36
cov2d-protected paths or the atime-named files. The protected paths are not read; the run only executes iris.

**Run:** one connect under cov2d's fresh ack. It slots after the stage's and run 10's acks are spent (cov2d's terms),
before or after card-r2 as the director rules. Output is committed before reading. The two ROW lines are quoted
verbatim to the director and into Amendment A draft 2.
