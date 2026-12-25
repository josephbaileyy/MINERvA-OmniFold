# Does version 2's central result lie among its 20 rounding repeats? Reading, before the run

review, 24 December 2026. Question and reading: the director, 24 December, after recalc_repeats.py c6ae590b had shown the distance of the central from the repeats' mean in units of s only (median 0.26, 4 of 350 bins above 1, at most 1.47). Nobody has seen it in units of d.

**Per printed bin:** t = (central - mean of the 20 repeats) / (d * sqrt(1.05)), d = standard deviation of the 20 repeats (divisor 19), projected as in recalc_repeats.py. If the central is one more run of the same kind, t follows Student's distribution with 19 degrees of freedom.

**Reading, fixed:**
- no |t| above 5.46 (chance of 1 % over 350 bins) AND a median |t| below 1.0 (0.69 expected; the bins hang together): "version 2's central result lies among its rounding repeats like one more of them".
- otherwise: no conclusion, to the director, with the bins and their distance in units of the total uncertainty.

**Beside it, without a reading:** the 4 bins above 1 s by name, with their distance in s, in d and in the total uncertainty; the number of bins with |t| > 2.09 (about 17 expected); the sign of t per spectrum.

**Files:** the 2,022 in science's inputs-repeats.json 5d1ab109, once more, by the director's yes of 24 December. Result to science and the director only.
