# The packed per-event weights, sent to private Zenodo drafts

**PRELIMINARY. State:** written and tested against a stand-in for Zenodo on our own machine, not started. It authorizes nothing. The upload waits for a good end of the check job
(`../weights-check-20261228`), and publishing is not part of it: the program has no call for that, and the token it asks for doesn't allow it.

The packed files (`../weights-pack-20261228`, job 64069911, 201.5 GB) go straight from the project space at NERSC into four drafts:

| record | content | files | GB |
|---|---|---|---|
| 1 | every source of uncertainty, the events, the factors, replicas 1 to 350, and the small files: README, programs, constants, comparison | 16 + 7 | 52.9 |
| 2, 3, 4 | replicas 351 to 900, 901 to 1,450, 1,451 to 2,000 | 11 + 1 each | 49.6 each |

A Zenodo record has no folders, so all names are flat, and `comparison/` goes up as `comparison.zip`. The README for users says how to put the files in order.

## In order

1. `mk_records.py PACK_LOG records.json`: the large files alone. PACK_LOG is `s.out.txt` of the packing's fetch.
2. **First start of `upload.py`.** It makes the drafts, prints their pages and reserved DOIs, and sends the large files, record 1 last.
   **Record 1 needs more than the usual 50 GB:** on its draft's page, "Manage storage", raise it to 60 GB before its files are sent. Only the draft's owner can do that, and only on the web page. If it comes too late, the program stops with Zenodo's reason, and the next start goes on.
3. The DOIs go into the README for users; then the small files are final.
4. `mk_records.py PACK_LOG records.json --state STATE.json --small FOLDER REMOTE_FOLDER`: with the small files, and with links between the records.
5. **Second start,** a few minutes: the small files and the links. Its last line has to be `DONE`.
6. `upload.py ... --check` at any later time compares the drafts with our list again.

**Who starts it:** the owner of the Zenodo account. The program asks for the token, doesn't show it and writes it nowhere, so nobody else sees it. The token needs the one scope `deposit:write`, and is taken back after step 5.
It runs with the Python of the packing job on one of NERSC's transfer nodes, inside `screen`.

**What is compared:** each file's sha256 with the packing job's list, while it is read; Zenodo's md5 of what arrived with ours; at the end, Zenodo's list of each draft with ours.

**How long it takes isn't known:** nobody here has measured the speed from NERSC to Zenodo. The program prints it after each file.

**Facts about Zenodo** (developers.zenodo.org and help.zenodo.org, read on 28 December 2026): a record holds 50 GB (50,000,000,000 bytes) and 100 files by default, and an account can add up to 150 GB, spread over its drafts.
`deposit:write` "does not allow publishing the upload". The answer to a file carries its md5. Not tried yet: the program against Zenodo itself. `--sandbox` does that on Zenodo's test site, with a token of that site.

## Tests

`test_upload.py` and `test_mk_records.py` need only Python's own library, and nothing leaves the machine. The stand-in cuts connections, answers "busy", loses a byte, changes one, and refuses a full record.
