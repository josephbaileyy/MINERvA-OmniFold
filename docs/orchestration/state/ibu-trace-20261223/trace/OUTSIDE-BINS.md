# What MINERvA's public code does with bins outside the range

ibu-chi, 25 December 2026. Read, not run. It answers two questions: do the bins outside the reported range enter the unfolding (`review`), and where do signal events outside the phase space go (tier3-design)?

**Both answers in short:** in two dimensions the bins outside the range are unfolded too, on the reconstructed and on the true side, and the data vector contains them. Signal events outside the phase space stay in their true bin, and the efficiency takes them out as a ratio.

## The bins outside the range
Repository MinervaExpt/UnfoldUtils, main a2bbe41ca914e1d9f196782c3d2b299163fcbf05. Its first public version, c52d86783a5d547fd3aec4b4b5e38d5e5f6c321e (July 2021, imported from the older CVS repository), has the same `RooUnfoldResponse.cxx` and `RooUnfoldBayes.cxx`, byte for byte.

| place (main) | what it does |
|---|---|
| `MinervaUnfold/MnvResponse.cxx` 535-537 | the 2D matrix has (bins + 2) x (bins + 2) entries on each side, "to include space for overflows" |
| `RooUnfold/RooUnfoldResponse.cxx` 371 | `if (_mdim == 2) _overflow= 1;`: always on in two dimensions |
| `RooUnfold/RooUnfold.h`, `Vmeasured()` | the data vector is read with the same setting, so it holds the data outside the range |
| `MinervaUnfold/MnvUnfold.cxx` 910 | the line that would switch the outer bins off is commented out |

So the efficiency's numerator (selected events wherever they are reconstructed) and the unfolded data belong together there.

## Signal events outside the phase space
Repository MINERvA-101-Cross-Section, `runEventLoop.cpp` at 4ce5897956b5e863705c3e4f5766090c1d6947f0.
- **Numerator** (lines 206, 229-231): every selected event that is signal, at its true pT and p||. The signal definition is muon neutrino and CC; it has no limit on the angle or the vertex (`COUNTING-2021.md`).
- **Denominator** (lines 300-308): only events inside the phase space.
- **Angle above 20 degrees or vertex outside the fiducial volume, true pT and p|| in range:** the event shares the bin with the signal. Dividing by numerator / denominator removes such events in proportion to the unfolded data.
- **True pT or p|| outside the range:** the event goes into an outer bin, which isn't reported.

## Limit
This is the public library. The tutorial itself unfolds in one dimension only, and no source read here says that the 2021 paper used exactly this code.
