# Earlier jobs that read the flux constraint file in the ordinary way

Written on 31 December 2026 from committed scripts and records only. No connection was made and no access time was compared.

MINERvA's library opens one text file with the neutrino-electron flux constraint as soon as the flux weights are switched on. An ordinary read
moves that file's access time. These jobs of November 2026 started a program that does this:

| job | where it stands on record |
|---|---|
| precharge, first scan and test C | not declared beforehand; recorded on 26 November in `docs/orchestration/state/precharge-20261125/testC/README.md` |
| event loops for the GEANT weights | declared in `docs/orchestration/state/geanttw-20261124/DECLARATION.md` |
| oofvc_dump, 12 tasks | declared in `docs/orchestration/state/oofv-convention-20261126/OOFVC-BINDING-1.md`, with the file's times logged by each task |
| ibuchi_evl, array 61885471 (12 tasks, all completed), and its smoke run on a login node | `docs/orchestration/state/ibu-chi2-20261123/evloop/README.md` lists the software folder and the flux files, and says that their access times will move. It doesn't name this file. This table adds the name of the read |

So a change of this file's access time in that period has these ordinary reads as a possible cause. It doesn't show that the content changed.

No program that switches the flux weights on was found for the jobs registered since 15 December 2026. From 31 December 2026 on, a job that starts
the event program gives the library its own copy of the file, as `nd-unfolding/moved_pass/run_moved.py` does.
