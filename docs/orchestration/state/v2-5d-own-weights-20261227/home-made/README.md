# Seven files of the new covariance that existed on one machine only

**PRELIMINARY: version 2 of the 5D result, at a pion mass of 139.57 MeV. Not released, and not citable as a result.** Joseph decides about any release.

The run of 27 December 2026 (`../run.txt`, at main 2bf0aef08599a41dbf1d792762d32f4a872f8568) wrote these files on this machine and read them again. In the repository they have
a second place, which the release of version 2 asks for. They are byte for byte the originals.

| file | what it is | bytes | sha256 |
|---|---|---:|---|
| `assembly.npz` | the sixteen measured values and their covariance, block by block (step `001 assemble`) | 568,745 | baa84719c39329a03403f5d8ee6e603c145e23f94f1c96a63dff4341c31a3509 |
| `s1_assembly.npz` | the same in the layout that the later steps read | 119,801 | a6b7aec29ab41c659315ab25dddaae8eb49216311ecce2d766846c8c8807b403 |
| `cresp.npz` | the detector-response term (step `003 cresp`) | 12,921 | 809c8507bbbf2814547b20586dc376c07fbc8ac5dc7db13513df4206b9e83753 |
| `assembly.json` | the summary of step `001 assemble`: relative uncertainties, checksums of the members and of the code | 442,019 | 32d2919003ed6088728027c5940dda41f1eaebeca23eb98f99140dedf403eb76 |
| `inputs.json.txt` | the settings and input files of that step | 12,455 | 07d152a53ab94b6ae89168de3ed81b9cfe2ddfe3bfd1d0bcd97d2d86a95edb3a |
| `cresp-inputs.json.txt` | the input files of the detector-response term | 1,217 | 35c728b601319152d4c6d182de65e802c43fceef18d96cf5616668f659599b87 |
| `cresp-run.json.txt` | the run record of that term (its name was `cresp/run.json`) | 1,125 | 216ce9ad9d0340ab20a336039f0c849795795db2e40feca18a9f05ad113fec3b |

**Don't quote `C_total` as the result's uncertainty.** It lacks the terms that are added later: detector response, run periods and the fluctuation term. The reported covariance is
in `../fd/with-vf/`, and without the scaling in `../fd/with-cpl/`. Both sets start from the three arrays.

**The four text files** were added on 28 December 2026. They name folders on this machine, and those folders aren't part of this record.

The arrays of `assembly.npz` are described in `../../v2-5d-20261222/home-made-20261224/README.md`; the new file has the same ones.
