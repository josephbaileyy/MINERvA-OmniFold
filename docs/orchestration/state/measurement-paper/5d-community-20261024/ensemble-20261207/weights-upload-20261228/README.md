# The packed per-event weights, sent to private Zenodo drafts

**PRELIMINARY. State on 29 December 2026:** the owner of the Zenodo account has run the rehearsal, which ended well, and has started the real upload with the programs of merge 8e0681208a649c7e0b7b165c57f368ea48ceb1ad. It is running, much more slowly than the rehearsal. The programs here are newer: the number of files at once can be chosen. They lie ready in case the running upload fails or stays too slow, and aren't at NERSC. This page authorizes nothing. Publishing is not part of it: the program has no call for that, and the token it asks for doesn't allow it.

The packed files (`../weights-pack-20261228`, job 64069911, 201.5 GB) go straight from the project space at NERSC into four drafts:

| record | content | files | GB |
|---|---|---|---|
| 1 | every source of uncertainty, the events, the factors, replicas 1 to 350, and the small files: README, programs, constants, comparison | 16 + 7 | 52.9 |
| 2, 3, 4 | replicas 351 to 900, 901 to 1,450, 1,451 to 2,000 | 11 + 1 each | 49.6 each |

A Zenodo record has no folders, so all names are flat, and `comparison/` goes up as `comparison.zip`. The README for users says how to put the files in order.

## In order

1. `mk_records.py PACK_LOG records.json --creators CREATORS.json` (the large files alone) and `mk_records.py PACK_LOG records-test.json --test` (the rehearsal: three files, 0.6 GB, two records). PACK_LOG is `s.out.txt` of the packing's fetch. CREATORS.json lies outside this repository, because the authors of the records aren't settled yet; without it there is no list for the real upload. The rehearsal has a made-up creator.
2. `start.sh`, `upload.py` and the two lists go into one folder in the account owner's home at NERSC, compared by sha256: a signed step of its own.
3. **Rehearsal:** `bash start.sh test`, with a token of sandbox.zenodo.org. It makes every kind of request that the real upload makes, and measures the speed.
4. **First start:** `bash start.sh`. It makes the drafts, prints their pages and reserved DOIs, links the records to each other, and sends the large files, record 1 last.
   **Record 1 needs more than the usual 50 GB:** on its draft's page, "Manage storage", raise it to 60 GB before its files are sent. Only the draft's owner can do that, and only on the web page. If it comes too late, the program stops with Zenodo's reason, and the next start goes on.
5. The DOIs go into the README for users; then the small files are final. `mk_records.py PACK_LOG records.json --creators CREATORS.json --small FOLDER REMOTE_FOLDER` lists them too, and they are placed like in step 2.
6. **Second start,** the same line, a few minutes: the small files. Its last line has to be `DONE`.
7. `upload.py records.json STATE.json --check` at any later time compares the drafts with our list again.

## For the person who starts it

That is the owner of the Zenodo account, and nobody else. The token is the only thing to type.

- **Where:** in a terminal of your own, on one of NERSC's transfer nodes. **Never type the token into a window that an agent can read.** It isn't shown, and it is written nowhere.
- **The token** needs the one scope `deposit:write`, and is taken back after step 6. The rehearsal needs another one, from the test site.
- **It's still running** if a line "still running, x of y GB" comes every minute. You can close the window; on the same node, the same line shows it again.
- **It's finished** when the last line begins with `DONE`.
- **If it breaks off,** or the last line begins with `STOP` or `NOT COMPLETE`: type the same line again. It asks for the token again and goes on where it stopped. If something has to be settled first, the line says what. If the same `STOP` comes a second time, tell the person who prepared the upload. That is also right after a draft was deleted by hand, because `STATE.json` still names it.

`start.sh` runs `upload.py` inside `screen` (or `tmux`), with the packing job's Python. What it prints also goes into `upload.log` or `upload-test.log`; the token isn't in it. A second start while one is at work is refused, on other nodes too.

**What is compared:** each file's sha256 with the packing job's list, while it is read; Zenodo's md5 of what arrived with ours; before the sending and at the end, Zenodo's list of each draft with ours. A file that Zenodo has lost or has wrong is sent again.

## Speed, and more files at once

| 29 December 2026, three files at once | arrived | speed |
|---|---|---|
| rehearsal on the test site | 0.6 GB in 22 s | 15 to 20 MB/s for each file |
| the real site, first 55 minutes | 3.7 GB | 1.1 MB/s for all three together |

The same program read the same folder on the same machine both times, so the cause is probably Zenodo's real site or the way to it. That isn't tested.

- **`bash start.sh 8`** sends eight files at once (1 to 12; without a number three). It helps only if the speed is limited for each connection, which isn't known.
- **The number counts only for a new start.** While an upload runs, `start.sh` just shows it. To change the number, stop the upload with Ctrl-C, press Enter to close its window, and start it again. Without the Enter, `start.sh` only shows the old window.
- **A stop costs the files under way:** each is sent again from its beginning. With three files that is at most 13.5 GB, with eight 36 GB. Files that have arrived whole stay.
- **These programs can't replace the older ones while an upload is at work;** the placing step refuses that. So the order is: Ctrl-C, Enter, wait five minutes, place, start. The best moment is right after a line "arrived whole", when the least is lost.

**Facts about Zenodo** (developers.zenodo.org and help.zenodo.org, read on 28 December 2026): a record holds 50 GB (50,000,000,000 bytes) and 100 files by default, and an account can add up to 150 GB, spread over its drafts.
`deposit:write` "does not allow publishing the upload". The answer to a file carries its md5.

**What limits Zenodo has for an upload** (read on 29 December 2026 in its help pages, in zenodo/zenodo-rdm at commit 5d344456ed90e4ab7165ea7511642a8897a30705, and in its issue 975; what the site really runs can differ):
- **Speed:** no limit found. Requests: 100 a minute for an account, far more than this program makes.
- **Length of one request:** no limit on the whole found. In the settings that a maintainer showed in 2024, a connection is cut after 60 to 120 seconds without any data.
- **Requests at once:** no limit for one account found. According to the same maintainer, one of Zenodo's machines serves 40 requests at once, so more than about ten from us would be unfriendly.
- **A file in parts:** not possible for us. The software that Zenodo is built on can do it, but Zenodo's own rules (`site/zenodo_rdm/permissions.py`, `can_draft_set_content_files`) let an account send only whole files.

## Tests

`test_upload.py`, `test_mk_records.py` and `test_start.py` need only Python's own library, and nothing leaves the machine. The stand-in, over http and https, cuts connections, answers "busy", loses a byte, changes one, and refuses a full record. `test_start.py` uses stand-ins for `screen` and `tmux`.
