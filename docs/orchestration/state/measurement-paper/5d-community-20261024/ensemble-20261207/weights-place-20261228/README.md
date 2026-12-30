# The files of the weights upload, placed at NERSC

**PRELIMINARY. State:** written and tested on our own machine, not started. It authorizes nothing: each connect needs the director's signed line and cov2d's window.

`../weights-upload-20261228` sends the packed per-event weights to private Zenodo drafts. The owner of the Zenodo account starts it at NERSC and types nothing but the token. So its files have to lie there first, and what it has done has to come home without anybody passing on numbers by hand. This package does these two things. It runs nothing of what it places, starts no transfer, submits no job and knows no token.

| mode | what it does |
|---|---|
| `place <sha256 of the tar>` | puts the files of one tar into `/global/homes/j/josephrb/weights-upload` |
| `look` | reads that folder: the drafts' numbers and DOIs (`STATE.json`), the log, and every file's size. It writes nothing |

**Why a tar and not files inside the script:** the second round brings the README for users and other files that aren't public before the release. So this repository holds only the sha256 of what is sent, in the record of the signed step.

## In order

1. `mk_tar.py FOLDER /Users/josephbailey/ibu-chi-data/wplace-sent` makes the tar; its name is its sha256. It takes only the names on the list in `place_remote.sh`: `start.sh`, `upload.py`, `records.json`, `records-test.json` and seven small files in `small/`.
2. First round, `place`: the two programs and the two lists. Before the signature, the sums of the programs are compared with `../weights-upload-20261228` at the merge.
3. The owner runs the rehearsal and the first start. Then `look` brings the drafts' DOIs home.
4. Second round, `place`: the new `records.json` and the small files with the DOIs in them.
5. After the second start, `look` again: the log's last line has to be `DONE`.

    ./connect_wplace.sh <sha256 of connect_wplace.sh> <cov2d's token> place <sha256 of the tar> [--check-only]
    ./connect_wplace.sh <sha256 of connect_wplace.sh> <cov2d's token> look [--check-only]

## What `place` holds to

- The tar has to arrive with the sha256 of the signed line, hold only plain files with names on the list, and each file has to be at its sum in `FILES.sha256`.
- A file that is there with other content moves to `old-<UTC>/`. Nothing is deleted. `STATE.json` and the logs belong to `upload.py` and aren't touched.
- It refuses while an upload is at work, that is, while `upload.py`'s sign of life is younger than five minutes.
- The folder is readable for its owner only.
- If the connection breaks, the same step can be done again: files that are there already stay.

`connect_wplace.sh` is written by `mk_launch.py` from the launcher that ran for `weights-pack-20261227`; its gates are unchanged.

## Tests

`test_place.py` needs only Python's own library and connects to nothing: both remote scripts run on a made-up home folder, and the launcher runs with all its gates and a stand-in for `ssh`. All 27 planted faults were noticed (28 December 2026).
