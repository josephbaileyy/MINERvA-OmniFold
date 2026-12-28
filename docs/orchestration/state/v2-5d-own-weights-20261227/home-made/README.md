# Three files of the new covariance that existed on one machine only

**PRELIMINARY: version 2 of the 5D result, at a pion mass of 139.57 MeV. Not released, and not citable as a result.** Joseph decides about any release.

The run of 27 December 2026 (`../run.txt`, at main 2bf0aef08599a41dbf1d792762d32f4a872f8568) wrote these files on this machine and read them again. In the repository they have
a second place, which the release of version 2 asks for. They are byte for byte the originals.

| file | what it is | bytes | sha256 |
|---|---|---:|---|
| `assembly.npz` | the sixteen measured values and their covariance, block by block (step `001 assemble`) | 568,745 | baa84719c39329a03403f5d8ee6e603c145e23f94f1c96a63dff4341c31a3509 |
| `s1_assembly.npz` | the same in the layout that the later steps read | 119,801 | a6b7aec29ab41c659315ab25dddaae8eb49216311ecce2d766846c8c8807b403 |
| `cresp.npz` | the detector-response term (step `003 cresp`) | 12,921 | 809c8507bbbf2814547b20586dc376c07fbc8ac5dc7db13513df4206b9e83753 |

**Don't quote `C_total` as the result's uncertainty.** It lacks the terms that are added later: detector response, run periods and the fluctuation term. The reported covariance is
in `../fd/with-vf/`, and without the scaling in `../fd/with-cpl/`. Both sets start from these three files.

The arrays of `assembly.npz` are described in `../../v2-5d-20261222/home-made-20261224/README.md`; the new file has the same ones.
