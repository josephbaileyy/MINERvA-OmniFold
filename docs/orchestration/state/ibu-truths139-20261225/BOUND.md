# Bound: the rules for binned IBU on simulated data with a known truth, 139.57 MeV

The director read both files in full on 25 December 2026 and bound them from the moment `review` says yes to exactly these sums. `review`'s yes: 25 December 2026, 07:45Z, at commit 04a6f499191a77121375507419d87fe7d679c9a4. At that time the program had not been run on an event file. <!-- absence-ok: this lane's own status at the binding, not a claim that a result does not exist -->

| file | sha256 |
|---|---|
| `RULES.md` | 7720c4426709e30482b53335be182e598ea95fa5bf7337d468368dfb373c9f43 |
| `nd-unfolding/ibu_truths139/ibu_truths139.py` | aef302ff6b8b3f57b384298444b82cef65d95c5b12934a226e2ac5dbe90b9f4f |

Both keep their bytes. Where `RULES.md` still says "draft" or "not bound yet", this file holds.

**Files for the run.** The program may open these, once this folder is on main and from a clean clone of main:
- version 2's events, sha256 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f
- the 135 MeV events, for control 2, sha256 07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f
- the home background, sha256 2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955

**Files for the reading.** The nine half files, the tilt's file and the two covariances come with the director's line in this file, not before. The tilt's file comes only after the reading of TRUE-WEIGHTS-139 is written.

**The director's addition of 25 December 2026, before any run.** It replaces one sentence in `RULES.md`, "Order", point 5: "The reading waits for REF-G1's limits to be pushed".
"If REF-G1's limits aren't pushed by 29 December 2026, 06:00Z, because the replay is late, the reading may go ahead. ibu-chi then hears no result of it until its limits are pushed."

## The director's line for the reading
Given on 27 December 2026. REF-G1-139's limits were pushed first (commit 6ae50ce933dc326c9c6bc3433337e69030af152f), and the reading of TRUE-WEIGHTS-139 is written, so the tilt comes in. "mine" is the one output of `unfold`, "tilt" the run B0 of TRUE-WEIGHTS-139 (its sum: `../v2-20261130/true-weights-139-20261225/readout-20261226/readout.txt`, line 84).

IBU-TRUTHS139 READ 2026-12-27 mine a27bc43fd0c60618e434ec14e554b36d1bf101fd73a419286649ec478c05e628 tilt a6e884026cea51b82fafe290efd6bef9960d6282f9ef0c5f294d9fca032650ba

**Two readings, each once, both in the record whatever comes out:**
1. **With the covariances that `RULES.md` names,** 49d031a7... and c3261d16.... This one gives the grades and the sentences. It is made at this branch's own commit, whose `ADDED-LINES.md` still allows these two; on main, that file has allowed only version 2's new covariance since #3036.
2. **With version 2's new covariance,** with and without its scaling, at main. Where it gives another flag, the director decides which sentence is printed.
