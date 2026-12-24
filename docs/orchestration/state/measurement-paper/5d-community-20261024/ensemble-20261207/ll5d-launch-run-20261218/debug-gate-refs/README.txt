The refs check in ens-build's debug-gate helper (the director APPROVED, 2026-12-18): hub/resume/ens-build-files/
ll5d_debug_gate.py now extracts refs.json from the fetch and requires set == <set> and its refs to be EXACTLY
ll5d_refs.needed(<regenerated table>, <set>), else GATE-SCRIPT STOP. sha256 cbca183326fa6af5 -> c987e3ea37f2b1ae
(ll5d_debug_gate.py.txt is the c987e3ea copy; ll5d_debug_gate.diff the change). It is a hub helper, not a package byte;
any later byte change goes to the director as a sha.
- baseline-rerun-1217-at-Mprime.txt: the helper on the 12-17 rerun smoke's committed fetch with a tree at that smoke's M'
  e42d6a43: refs PASS set=rerun n=1657, then DEBUG_GATE PASS on the accepted receipt 297e44e4.
- plant.py.txt / planted.txt: the baseline plus 8 planted refs.json mismatches in copies of that fetch (header sha256 and
  bytes recomputed): wrong set, n off by one both ways, refs.json missing, n=0 with no refs, one reference dropped, one
  sha256 changed, not JSON: 9 of 9 as expected, on the final bytes.
