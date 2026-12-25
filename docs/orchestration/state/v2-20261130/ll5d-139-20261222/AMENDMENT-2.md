# AMENDMENT 2 to DECLARATION LL5D-139: what the note may say about reading D

**By** limitation-resolver, 2026-12-24, at the director's request, for the director's binding.
**Adds to** reading D, `ll5d-139-20261222/AMENDMENT-1.md`, sha256 `d103fa07299a5a8d5ca8e1370d4ccce472ed1b60d457fffb395e8871e840ad94`. It settles which facts the note may print in cases that reading D leaves open. **Reading D's counts, targets, limits, seeds and controls don't change.** Section 4 adds two numbers that no rule uses. Where the two texts differ, reading D stays on top.

**It must be bound and on main before the 139.57 MeV pseudo-experiments are graded, and before the output of the 135 MeV test is opened.** On 2026-12-24 none of them has been unfolded. The calibration and both gates have run, and hold nothing about these spectra (coverage-139). coverage-139 read rev 1 against reading D and its program, and rev 2 has its corrections.

**Where the rules come from.** A blind author, one fresh Claude helper, decided them on 2026-12-24 without any result (question sha256 `de527e9eaadc98d9c4b191552702eee323e5c3fc96e2578f4bfebe69ebd9af1c`, answer sha256 `9bf81bdef7098248149c88ea5dab3b80cbbfd38a4ba2091737ba110e762a5f77`). The director accepted them and added section 2. The author of this text knows results of the 135 MeV pseudo-experiments, so it chose none of those rules. What it added itself is marked **[new]**. The companion declaration for 135 MeV describes this in full.

**CANNOT AUTHORIZE:** any run, fetch or NERSC contact; any note text; any change to a number or an error bar.

## 1. Which facts the note may print about a spectrum

| result | may be printed | may not be printed |
|---|---|---|
| no bin low, joint low | the joint region covers too rarely at the named tune (count, target); no shortfall was detected in single bins at this sensitivity; a χ² or p-value from the **tested** covariance isn't supported at its nominal level for this spectrum | that the correlations are the cause |
| some bins low, joint not low | each low bin as in reading D; no joint shortfall was detected at this sensitivity | that the joint result clears the bins, or that the low bins are chance |
| some bins low, joint low | the facts of both **[new]** | that one explains the other **[new]** |
| no bin low, in one of the two pairs (reading D makes no joint test there) | no shortfall was detected in the tested bins at this sensitivity; that joint coverage was not tested, and why; the number of untested bins | anything about a χ² or the correlations; the 135 MeV joint result in its place |
| 135 and 139.57 MeV differ: a bin or a joint test that was tested in both versions is low in one and not in the other **[new]** | both side by side with equal prominence, each for its own version, with the different numbers of replicas and joint limits | that one overrides the other, that the mass caused the difference, or that one version is better |
<!-- absence-ok: this table fixes what the text may say for each possible outcome; it does not claim that a result is missing -->

- **The tested covariance** has 50 statistical replicas and no fluctuation, detector-response or run-period term. It is not the printed one, and nothing here is a statement about a χ² with the printed one.
- **If E_avail, q3 or W gets no joint test** because a condition on its matrix fails, reading D's row "a test not evaluated" applies.
- **Numbers given with a joint test or a named bin:** the covered count of 300, the target and the largest count that would be "low", for each tune.
- **Numbers given with a statement about many bins:** the bin with the lowest fraction, with its count and target. The committed table has the rest **[new:** the blind author asked for count, target and limit always**]**.
- **The largest bias** that reading D's table asks for is, for each tune, the tested bin with the largest |b| / σ in the spectrum, as |mean(X − T)| / σ with X before the two scoring steps: its bias with standard error, in percent and in units of σ **[new]**.
- **"At this sensitivity"** is given as a number from reading D's table in section 4: the chance to find a true coverage of 60%, 58% or 55%, at a target of 68.27%.

## 2. The director's rules of 2026-12-24

- **"Low" is a statement about the tested uncertainty only,** as reading D already says.
- **One low tune makes the result "low".** The note names the tune and doesn't average.
- **Coverage that is too high** has no rule. The note says that the test doesn't look for it.
- **Place:** every "low" is printed in the main text beside the spectrum, and in the conclusions if they quote that spectrum's uncertainty or χ². In that case the abstract quotes no uncertainty and no χ² of that spectrum.
- **139.57 MeV is the main result.** Both are always published, side by side, each once its controls have passed. Whichever is read first changes nothing in the other.
- **If only one version has been read when the note is released, or one ends in a STOP,** the note gives the result it has and says which one is missing and why. It is added at the note's next version, whatever it shows. **[new]**
- **If an error in the program is found after the output was opened,** the corrected program needs a new checksum and a new line from the director. Both outputs are committed and named. The note uses the corrected one and says that there was a correction. **[new]**
- **A central value of zero or below,** at one tune or on data, makes the bin "not evaluated" at both tunes, and its spectrum gets no joint test at either. The program takes out these bins and the empty ones before it rebuilds a covariance **[new]**.

## 3. Limits that the note states with reading D

These describe what the bound texts and `v2_covcmp.py` already do.

- **The noise of 50 replicas is not in the target.** The target takes the rebuilt matrix as exact, while each statistical error is itself uncertain by about 10%. Section 4's two numbers show how much this matters. Reading D's "at most 15%" for the chance of any false "low" holds if the matrices are exact. All 300 pseudo-experiments of a tune are compared with the same matrix, so this doesn't average out. A "low" or a "not low" could come partly from it.
- **The joint region** uses the plain inverse of the rebuilt matrix and the 68.27% quantile of a χ² distribution with as many degrees of freedom as bins, without a correction for the number of replicas. The target uses the same boundary. The noise of the replicas makes χ² larger on average, so it pushes the joint test towards "low". If the whole covariance came from the replicas, the factor would be 49/41 = 1.20 for 7 bins and 49/42 = 1.17 for 6. The real effect is smaller, because the other terms don't come from replicas.
- **All pseudo-experiments, of both tunes, share one simulated sample.** The binomial limit treats the 300 of a tune as independent, so each result is conditional on that sample.

## 4. Two added numbers: the noise of the replicas [new]

For each bin and each joint test, the program prints two numbers: the chance that a right uncertainty is called "low", with and without the noise of the 50 replicas. Their difference is the effect of the noise. No rule uses them.
- **"Low"** here is the largest count that is low in the real test, from its own target (lowered by three standard errors) and its family's limit. It stays fixed over the 1,000 repeats.
- **Without the noise:** the rebuilt matrix at the tune is taken as exact. One set of 50,000 errors is drawn from the additive model. The share of them that the matrix covers gives the binomial probability of a "low" count with 300 pseudo-experiments.
- **With the noise:** 1,000 times, the statistical block is replaced by the sample covariance (mean subtracted, n − 1) of 50 Gaussian vectors drawn from it. All other blocks, the χ² boundary and the 50,000 errors stay the same. In a bin only σ changes, in a joint test the whole matrix. The printed number is the mean of the 1,000 binomial probabilities.
- The Gaussian vectors are drawn through the eigenvalues of the statistical block, with negative ones set to zero.
- **What they cover:** a false "low" in one test. They say nothing about a "low" that is missed, or about a family of tests.
- **Where they appear:** both numbers are always in the committed table, for every test and whatever its result. The note gives them beside every "low", and they don't take a "low" back.
- One generator per spectrum and tune, which draws the errors first and then the 1,000 sets in order.
- Seeds, in the order E_avail, q3, W, E_avail with q3, E_avail with W: G18 4,850,910, 4,850,920, 4,850,930, 4,850,940, 4,850,950; AR23 4,851,010, 4,851,020, 4,851,030, 4,851,040, 4,851,050.
