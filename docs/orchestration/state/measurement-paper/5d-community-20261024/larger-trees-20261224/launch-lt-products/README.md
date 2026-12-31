# The larger-tree test (step 1): the fetch of its products

**State:** written and tested on made-up files, not run (bias-plan, 2026-12-29). It authorizes nothing: the connection needs the director's GO and cov2d's window.

**Why:** the jobs have ended and their logs are home, but the reading programs need the products, and those are still at NERSC.

**What comes home:** 140 files, about 122 MB, as one tar.
- the 50 products of step 1 and the 80 runs of the rule's check
- the jobs' four lists (`SHA256SUMS`), four `DONE` files and two manifests

The copied inputs (7.5 GB) stay where they are. Nothing at NERSC is written or changed.

| File | What it is |
|---|---|
| `fetch_products.sh` | sent on stdin. It compares each product with its job's own list, and each list with the digest that the log fetches printed. Only then it sends the tar; every word goes to stderr |
| `connect_lt139p.sh` | generated: `launch-lt-main`'s launcher without its submit, with its own output folder and a check of the free space |
| `mk_ltp.py` | makes the launcher, `python3 -B mk_ltp.py [--check]`. It holds the full list of changes |
| `unpack.py OUT RUN` | unpacks into a new folder, and compares everything again. `RUN` appears only when all is right |

- **The products are closed.** The launcher's folder and `RUN` lie under `/Users/josephbailey/ibu-chi-data/lt139-closed/`. No program here prints a value of a product, and the tar is never committed.
- **Order of reading, unchanged:** `rule_read.py` on `RUN/rule` first, then `lt_read.py` on `RUN/run`, each once.
- **Tests:** `python3 -B tests/test_ltp.py`, a few seconds. They run the script, the launcher with a stand-in for ssh, and `unpack.py`.
- **Not tested here:** the connection itself and the real products.
