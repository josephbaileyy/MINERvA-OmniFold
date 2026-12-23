Fleet portability receipts (the director's ruling, 2026-12-14, item f): each ENS launcher, rows 1-11, run on the fleet
VM omni-fleet (machine-id cec252af70444d91a2a52ec33b180a5b), up to its first network step. No real check-only was
run: that needs a cov2d window.

Where: a shared clone (`git clone --shared`) of the lane branch at the head each receipt names, so the launchers see a
clean checkout at M. Its `origin` remote points at the clone itself, so origin/main there equals that head. This
local fixture stands in for "M is on origin/main", which only becomes true after the merge.

Each receipt NN-<package>.txt has two runs:
  A. The committed launcher, byte for byte (its sha256 is named), run with --check-only under the fleet's own
     umask. It passes its argument, self-sha, snapshot, portability (umask, SNAPROOT under /home/agent/.fleet-snap)
     and power-predicate gates, then refuses rc 3 at the cov2d lock gate. The lock is absent at the PROVISIONAL path
     /home/agent/.cov2d/window.lock (on this host /Users/josephbailey is a bind mount of /home/agent), because cov2d
     holds no window. It never reaches the cert gate, so the real NERSC cert is never read.
  B. A receipt copy that differs from A ONLY in the constants the receipt prints as a diff (SSH, CERT, KEY, LOCK,
     OUTROOT: the same rewrite the package tests make), run without --check-only. SSH is a stub that refuses with rc
     255 and prints "RECEIPT-STUB" (the launchers call ssh by absolute path, so it cannot be shimmed on PATH). CERT
     is a receipt test certificate made by ssh-keygen, never Joseph's. LOCK holds the receipt token. CAFF, SNAPROOT,
     STAT and PERL are left as written, so B exercises their Linux arms. B passes every local gate ("gates passed"),
     runs step() through CAFF=/usr/bin/env and perl's alarm to the stub, and records ssh_rc=255. The OUT listing
     follows, with modes: under the fleet's inherited umask 0002, OUT is 0700 and its files are 0600 (umask 077).
Row 10 (dc) has two receipts. In run mode, its L06 generator check hashes connect_dc.sh against the running launcher,
so a modified copy refuses there by design (rc 9) after passing lock and power. In fetch mode, B goes on to the stub.
The committed connect_dc.sh passes make_dc.py --check on this host (hub/gen_check.sh: GEN-CHECK OK).
Paths under the scratch area are written as $R.

Run at the lane head 328ed260f2e7fa8f03fcff8bcdb7df1ace17536f (each receipt names it and its UTC time).
Files: 01-copy 02-ll5d 03-final 04-arrays 05-refree 06-verify 07-ms 08-tapestage 09-stage0fetch
10-dc-run 10-dc-fetch 11-f0stage. Rows 13-15 (eavail139) moved to #2166 and have no receipt here.
The CERT=/KEY= paths in each B diff are the launchers' own constants being replaced; no key or cert content is read or shown.

02-ll5d.txt was re-run at 8fcf9b4f2809b5a33c3c5b64dde556e96bf171bb, after merging main's #2169 (RS5 binding), which
changed connect_ll5d.sh; the generator re-rendered it over #2169's bytes. The other launchers are byte-identical at
that head to the ones their receipts name.

mutants-portability.txt: fleet-power/mutants_portability.py at 8fcf9b4f2809b5a33c3c5b64dde556e96bf171bb. Its mirror
is a git clone --shared at that revision (fleet-power/ whole, COPY-CHECK vs git ls-tree). BASELINE PASS first, then
18 mutants of portable.sh and render_portable.py, each killed by test_portability.py. portable.sh mutants run only the
Helpers class (it sources the helper directly, with no sha pin), so those kills are behavioural.

mutants-fleet-test-support.txt: DIR-RULING-POWER-SKIP-20261214, fleet_test_support.py's FLEET_HOSTS_REPO fix, and the
runner's cleanup (ops: every exit removes its mut-pf-* mirror), at e0be119a165765f7f1687d2a3ddf3a1196746757 on the fleet
VM. mutants_portability.py: BASELINE PASS (test_portability, then FleetCheckout alone: Ran 11 of 11 loaded, last line
exactly OK), 28/28 killed (the 18 above, 9 of fleet_test_support.py, and mirror-not-removed). Two plants, each in a
clone, stop it at BASELINE (exit 2): one FleetCheckout case skipped, and the no-git branch put back to SkipTest; no
mut-pf-* dir is left after them. End to end: tapestage's runner mirror (no .git) plus fleet-power/ whole, as #2163's
runner builds it: at main 012d9cc6 test_tapestage.py says OK (skipped=4) with or without the variable; at the fix,
FAILED (errors=4) without FLEET_HOSTS_REPO and OK (70 run, none skipped) with it.
