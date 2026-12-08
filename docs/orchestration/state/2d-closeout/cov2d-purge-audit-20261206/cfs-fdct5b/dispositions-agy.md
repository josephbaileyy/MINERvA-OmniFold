# B rev 2: dispositions of the agy confirm read (report-agy.txt, VERDICT: ACCEPT WITH MINOR)

**The read.** agy, gemini-4-hydrogen-high, 2026-12-08T04:13:57Z to 04:17:21Z. It ran on packet copies of rev 2: script
e80c8332, launcher 741fe366, with codex's report, `dispositions-codex.md`, the rev 1→2 diffs and the three receipts.

**Its findings, in summary.** It confirmed each codex disposition: the "fixed" items at file:line, and the "declared"
items as reasonable under the stated threat model. It found no BLOCKER or MAJOR introduced by rev 2. Under the threat
model, no final name can be taken or replaced without source == pin == CFS. It found no vacuous kill, and the reason
for each of the 16 declared survivors holds.

**Decision: no byte of the script or launcher changes for these five MINORs.** None of them affects which bytes get a
final name. A change would re-pin both shas and restart the test, mutant and fence receipts.

1. **`CertificateFile` is cumulative, and the agent may offer other identities.** `ssh -G saul.nersc.gov`, with the
   launcher's options and no connection made, resolves `identitiesonly yes` (from `~/.ssh/config`'s `*.nersc.gov`
   stanza), `identityfile ~/.ssh/nersc`, and `certificatefile` = the gated cert. With IdentitiesOnly, the agent is
   used only for the configured identity. **Declared.**
2. **The EXIT-only trap can leave `$SNAP` behind if the launcher is killed by a signal.** The leftover would be a mode
   600 copy of the reviewed, committed script in the user's private TMPDIR. It carries no secret and has no effect on
   integrity. **Declared.** If the launcher is ever killed, remove `$TMPDIR/cfsb.*` by hand.
3. **The window between `lstat(part)` and `os.link`.** This needs a hostile writer running as cov2d inside DEST, which
   is outside the threat model (as `dispositions-codex.md` says). Even then, the check after the link stops the run
   (rc 1), and a resume re-hash refuses a final whose bytes differ from its record. **Declared.**
4. **Test reporting quirks.**
   - `record-before` is killed by a KeyError, not by a FAIL line. That is still a valid kill: the test exits non-zero.
   - The subdirectory-refusal labels say "rc 9" while the assertion accepts 1 or 9. The script returns 1 there because
     the lock file was already written, which is set 1's rule: rc 9 only if nothing was written.
   **Noted;** this goes into the test's next byte change.
5. **Two comments omit `O_NONBLOCK`:** the script's docstring line on source opens, and the fence's docstring. The code
   is right. **Noted;** this goes into the next byte change of each file.
