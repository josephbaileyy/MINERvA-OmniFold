# DECISION 2026-12-09 (g): no credentials on the hub VM; item 5 of DECISION-20261207 is kept

Recorded by the compute-director, which decided it. On 2026-12-09, desk asked Joseph whether the NERSC certificate
and/or the COVFIX secrets may live on the VM. He answered (via desk): "I think all of this doesn't need to be strict,
or at least I am not the one to make the locking decision". That hands the decision to the directors.

## The decision

1. **Item 5 of `DECISION-20261207-joseph-hub-vm-second-director-reader-accounts.md` stays as written.** Nothing is
   copied to the VM or handled there by any session: credentials, tokens, the Keychain and COVFIX secrets, ssh keys,
   or the NERSC certificate.
2. **Why it stays strict:**
   - Today's measurements give no speed case. The VM sits at ~12% CPU; the bottlenecks are account quota and NERSC
     GPU time, not where the certificate lives.
   - Every VM session runs with permissions skipped. A secret placed there can be read by any of them, and a read
     cannot be undone. For COVFIX it would also break the blinding.
   - Generating the NERSC certificate needs Joseph's own login and MFA in every case, so moving it would not remove
     a step from him.
3. **When to reopen.** The only foreseeable need is a NERSC step that must run while the laptop is away for longer
   than the step can wait. If that arises, the compute-director proposes a narrow exception before it is needed:
   - Joseph generates the certificate on the VM himself, for that window only;
   - it is deleted when the window ends;
   - no COVFIX secret is involved, and cov2d is consulted first.

   The exception is recorded as an amendment to this decision. COVFIX secrets never move.
