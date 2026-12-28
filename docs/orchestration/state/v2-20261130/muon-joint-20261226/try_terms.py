"""The 139.57 MeV part of v2_muon_joint_run.py alone: do the two terms give the uncertainties that version 2 published?

    python3 try_terms.py <nd-unfolding of a checkout> <inputs139> <central139>

It opens the three closed lists that the program names and version 2's members, and no 135 MeV pseudo-experiment. Prints pass and the largest
relative difference; never a value."""
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import v2_muon_joint_run as N  # noqa: E402

try:
    files = N.R.Files()
    cells = N.R.reported(files)
    more = N.Files139()
    z = N.members139(more, Path(sys.argv[2]), Path(sys.argv[3]))
    worst = N.held_to_version2(files, N.fractions(z, "published", cells), cells)
    own = N.fractions(z, "own", cells)
except (N.Stop, N.V.Stop) as e:
    sys.exit(f"STOP {e}")
same = N.v.same_edges(cells)
both = N.fractions(z, "published", cells)
ok = all(abs(own[k][same][:, same] - both[k][same][:, same]).max() <= 1e-9 * abs(both[k]).max() for k in N.NAME139)
print(f"pass: the uncertainties of both terms and the central, largest relative difference {worst:.2g}; {len(more.seen)} files at their sums")
print("our edges and MINERvA's agree in the 109 bins that they share:", "pass" if ok else "FAIL")
sys.exit(0 if ok else 3)
