# G0's second run: why it stopped (tier3-design, 2026-12-24)

Job 63793865, FAILED with exit code 4. The job took 7 min 2 s (422 s); the program itself reports 6 min 40 s. Output: `fetch-20261224T013720Z/`, committed before anyone read it.

## The cause
- `g0_produce.py` line 419, for data: "what the match needs has another shape than expected (S lines)".
- `ev_run`, `ev_subrun` and `ev_gate` are missing in two of the 47 data files of playlist 1B: `run00010101` and `run00010106`. These are the only 6 differences among 1,934 comparisons in 82 files.
- **Probably both files are empty (inference).** Each has 166,293 bytes (`docs/orchestration/state/2d-closeout/preservation-20261014/outputs/cfs/cfs_datacopy_files.tsv:290-291`); the largest 1B data file has 559,702,581. The program doesn't record how many events a file holds.

## Our mistake or the files?
- The check did what the declaration says: if the match needs a branch that is missing, the whole sample gets no line. It was not changed.
- The declaration doesn't consider a file without events, which needs no event numbers. That is my oversight: the file sizes were committed.

## What the run gives
- **Simulation, complete:** 11 single-number branches, `MasterAnaDev_BlobNTracks` and the lengths of the four secondary-candidate arrays, for 483,266 selected events.
- **References:** the bkgaware file, the 94 generator files and the HPSS copy are there. There are two merge records instead of one, so U5c is not checkable, as declared.
- **Data:** nothing was counted.
- **Verdict of `read_g0.py`: STOP,** by B2: `VertexTrackMultiplicity` is -1 in every selected simulated event. The data part can't change that.

No third run is planned before the director's ruling on the page. Every number of this run's simulation part has been read.
