# Two decisions on LL5D-139, 2026-12-23

**Decided by the director** (COV139-16DIR-1223, 2026-12-23, 04:52Z), before the calibration and before any pseudo-experiment at 139.57 MeV existed. `DECLARATION.md` itself is unchanged.
tier3-design, who wrote the declaration, is recused from rule changes for the sixteen cells, so both stand on the director's line alone. Written down by coverage-139.

**1. A stop before the readings.** Reading B scales the tune's rebuilt statistical and systematic matrix with version 2's own function, which leaves an eigen-direction unscaled if its
eigenvalue is at or below 10⁻¹² of the largest. If fewer than sixteen directions can be scaled at a tune, the null step stops before any pseudo-experiment is read, and the question goes
to the director. A smaller number would point to a fault in how the matrix was built. The stop uses only that matrix. It can't change a count or a verdict. tier3-design proposed it as a
check of the build.

**2. The two numbers printed for the mean offset.** Section 6 prints "its joint χ²" and names no covariance for it. The record prints two numbers, with no verdict:
- **Is the offset different from zero?** Hotelling's T² of the 300 pseudo-experiments, with their own covariance. Without an offset, 16.96 is expected, and the 95% point is 28.3.
- **How large is it?** The same offset in units of the covariance graded in A, without the fluctuation term. Beside it stands the size that the noise of the mean alone would give. It gets
  no p-value.

The code of both is in `nd-unfolding/ensemble/ll5d139/read139.py` (`scaled` and `mean_offset`).
