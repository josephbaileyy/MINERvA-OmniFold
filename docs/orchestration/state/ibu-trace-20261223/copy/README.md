# The copy of the counting run's scratch files (IBU trace, 2026-12-23)

**By** the ibu-chi lane, for the director's task of 2026-12-23: trace what remains of the difference between our ten-iteration
binned IBU and MINERvA's published 2D result. The director approved this copy on the same day: two small files home, twelve event files to
tape, after version 2, finished by 2027-01-12T18:00Z. Status: script and tests written; not run.

| mode | files | from | to |
|---|---|---|---|
| `ibuhome` | `oofvc_rows.npz` (30,474,810 bytes), `rebuild.npz` (size never recorded) | `oofvc-20261126-r3/join/`, `ibuchi-evloop-20261123/products/rebuild/` | the fleet machine, as one tar on stdout |
| `ibutape` | the 12 event files `1A.root` to `1P.root` | `oofvc-20261126-r3/dump/` | HPSS, `/home/j/josephrb/ibu-trace-20261223/oofvc-r3-dump-20261127.tar` |

**Where the pins come from.** `mk_ibutrace.py` reads every sha256 from the runs' committed records (`r3-records.tar.gz`, `score.json.txt`,
tier 1's runner log) and stops if two records differ. `files.tsv` is the result.

**What the script does** (`fetch_ibutrace.sh`; its header has each step):
- It only reads on scratch, and leaves the access times as they were. It keeps no file of its own there; the log goes to stderr.
- It looks at every file before it opens one. `rebuild.npz` may have at most 1,000,000 bytes: it holds 102,145 numbers of 8 bytes, 817,160
  bytes before compression. The twelve event files together may have at most 1,696,342,340 bytes, the size of their whole folder in the listing of 12 December.
- It prints size and sha256 of every file before and after the copy. One difference from a pin before the copy, and nothing is sent.
- It deletes nothing. On tape it makes one folder and one archive. The archive has a `.part` name until it has been read back from tape
  and every member, the whole stream and GNU tar's own list are equal. After a failure the `.part` name stays, and the director decides.

**Running it.** One call per mode, each with its own GO, cov2d's window and token:
```
bash connect_ibutrace.sh <sha256 of connect_ibutrace.sh> <token> ibuhome|ibutape --check-only
bash connect_ibutrace.sh <sha256 of connect_ibutrace.sh> <token> ibuhome|ibutape
python3 -I -B unpack_ibutrace.py <OUT>/s.out <new directory>        # ibuhome only
```
No retry. The launcher is the copyhome package's, built by its own `connect()`: the same gates, snapshot and single connect.

**Tests** (local, with a stand-in for the tape): `python3 -B tests/test_ibutrace.py`, 18 tests. `python3 -B tests/mutants_ibutrace.py` plants
23 faults; all were caught and the harmless control passed (`tests/mutants-result.txt`). They cannot show how NERSC's `hsi` behaves. The same `put -`,
`get -`, `hashcreate`, `hashverify` and `mv` ran there on 2026-12-06 with exit code 0
(`2d-closeout/cov2d-purge-audit-20261206/protected-stream-20261206T181015Z/`).
