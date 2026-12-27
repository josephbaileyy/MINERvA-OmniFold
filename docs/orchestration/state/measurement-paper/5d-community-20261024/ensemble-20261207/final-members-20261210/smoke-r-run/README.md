# F0's re-validation, trial run (`smoke-r`): the output, and a pass rule that had to be corrected

**State on 26 December 2026:** the pass rule signed before the run refused the output. The reason is an error in the rule,
not in the run. The rule was corrected with the director's agreement (#2995). The corrected rule was then run on the same,
unchanged output and gives PASS. The line for this run is in `smoke-pass.txt`.

## The run

Jobs 63944357 (main) and 63944360 (repeat), code at `b5ee4f7fde9f60e590c2e6565de74afd3232e956`, fetched once on
26 December (`fetch-20261226T175635Z/`, committed unread at `9c7d39e7dba7efeccb914deed4a4a5c7849b409b`). `s.out.txt` has
the sha256 `ba702015ceaeef978a8d2e9c7fec5d3275d05a731db219de04ea994280b5fc53`. Both jobs and all their steps ended
COMPLETED 0:0, the four members have the verdict PASS in both passes, and the repeat comparison is C-REPEAT PASS.

## The refusal

`check_reval.py` as signed (`201aff2c3ecce578b3e9274fd64c186189e24fbab2e0932bce56e1234bce869c`) ended with exit code 1
(`old-rule.txt`):

    REFUSED: smoke-r: Refuse: main/m4e: the run record has development_flags ['--expectation', '--mc-fraction', '--no-nuisance']

**Why.** The rule wanted an empty list of development flags for both members of the writer `s5p_nullexp`. That is right for
m5. m4e is F0's row 4, the expectation construction, and `tables/reval-members.json`
(`6d61ca9b23b7859b4868da9434d16f20a7ff5c170cff2dbdadaa9e3f5f28c3f8`, fixed before the run) runs it with exactly these three
flags. The writer records them (`nd-unfolding/ensemble/ens_s5p_nullexp.py:48`, `:63`, `:114`). So the old rule could never
pass for m4e. Its tests did not notice, because their made-up output gave m4e an empty list too.

**What was known when the correction was proposed.** eav139 had already changed this one line in memory and run the rest of
the rule on the output (`diagnosis.py`; what it printed is in `diagnosis.txt`). Everything else held: the code equals F0's for all four members, and the product
identity equals the reference for m6, m7 and m4e. So the correction was not proposed blind to the outcome. The director judged it
by the committed table and the writer, not by the outcome.

## The correction

- m4e must have exactly `--expectation`, `--mc-fraction` and `--no-nuisance`; m5 an empty list; m6 and m7 no such key.
- The tests now take the expected flags from the committed table. Two tests are new; all 16 pass.
- `faults_rule.py` plants eleven faults in the new line, one at a time, among them the old rule, a missing flag, an extra
  flag, a missing key and m5 with m4e's flags. The tests notice all eleven (`faults.txt`). launch-kit asked for the
  missing-key case when reading #2995; its test and `diagnosis.txt` were added afterwards.
- The launcher `connect_f.sh` pins the rule, so its sha256 changed too, to
  `442fb1599809720b4cba0741bacbfb8bb3e46229323fef8b6b66fe4197e53fac`. Only that pin differs. `login_f.sh` and the code on
  the cluster are unchanged, so the trial does not run again.
- The signatures for `submit-r` and its fetch were withdrawn. They need a new form with the new launcher sum.
