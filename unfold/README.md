# The unfolding programs in one folder

These are copies of programs that sit in `nd-unfolding/`, `nd-unfolding/pv-ladder/` and `2d-unfolding/`. Version 2 was made with
the files in those places, not with these: its cross section at commit `abdc88c5`, the other results at the commits in the table
"Which program made which result". Its records keep pointing there.

`COPIES.json` names each file's older file and every line that differs. `copies.py` checks it, so a fix made in only one of the two
fails on main. On the small example's invented events a folder with only these files gives the older files' numbers bit for bit
(`test_unfold.py`). One run on real data is still to be compared.

Not here yet: the programs that store every event's weight, and the runs with chosen variables.
