# The unfolding programs in one folder

These are copies of programs that sit in `nd-unfolding/`, its subfolders and `2d-unfolding/`. Version 2 was made with
the files in those places, not with these: its cross section at commit `abdc88c5`, the other results at the commits in the table
"Which program made which result"
(`docs/REPOSITORY_MAP.md`). Its records keep pointing there.

`COPIES.json` names each file's older file and every line that differs. `copies.py` checks it, so a fix made in only one of the two
fails on main. On the small example's invented events a folder with only these files gives the older files' numbers bit for bit
(`test_unfold.py`). One run on real data is still to be compared.

`ensemble_data.py` here accepts a stored result only if the programs that made it have the same bytes as these. So it repeats
results made with the programs in this folder, not those that version 2 stored with the older files.

`ess_capture.py` and `evw5d.py` are here for what the other programs import from them. `ess_capture.py`'s own command refuses
here; `evw5d.py`'s still expects the old folders and the code commit it names.
