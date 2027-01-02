# The closure counts of the hadronic spectra, once more with the replaced covariances

One generator's shift in the starting-shape term is replaced, so the counts of the closure tests are made again with the new errors. The unfolded results and the truths stay the same.

- **Rules:** `REPEAT-RULES-1.md` (sha256 7d893a7f43e4fd46637b0f6025d6e113b190ec2787e6fedb4b1d9d074227bc78), 2 January 2027.
- **Program:** `cover_generators_again.py`. It uses `../cover_generators.py` unchanged for everything that is counted.
- **Before a new number exists:** the file's sum has to stand in `RECORD.md`, in a line `REPEAT-FILE scaled <sha256>` or `REPEAT-FILE unscaled <sha256>`. Only the starting-shape term may differ from the file in use until now, and only by one shift taken out and one put in. The old covariances have to give the committed counts, the low-recoil share and `../marks.json` again.
- **Output:** the counts with and without the scaling, the low-recoil share, and the bins outlined in the note's two maps (`marks-scaled.json` has the form of `../marks.json`). The program prints file names and sums only, and its errors name no number.
- **Tests:** `python3 -I -B test_cover_generators_again.py`, on made-up files; one test uses the committed results.
- **Who had seen a preview:** before the repeat ran, eav139 had calculated some closure rows with its own programs and a covariance corrected by hand, and the director had seen them, after the yes to the rules. These rows don't count. tier3-design, who wrote the rules and this program, had not opened them.
