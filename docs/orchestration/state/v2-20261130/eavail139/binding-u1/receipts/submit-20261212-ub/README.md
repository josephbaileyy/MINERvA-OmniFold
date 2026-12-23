# U-B submit receipts (job 63090886 eav139_u1b)

This directory holds the U-B submit OUT from run branch `run/eav139-ub-submit-20261212`, source commit
`c7705d798838474b5d9c497fc213314689260ca5`. The OUT was committed unread there. The submit was
2026-12-12 22:17:57–22:21:10Z under GO DIR-GO-UB-SUBMIT-20261212 and token ACK-COV2D-UBSUBMIT-20261212T221709Z.

The files were copied byte for byte from that commit (`git checkout <commit> -- <path>`). The run branch was not
merged, so the source commit is not in main's history.

## Files kept off main

Four files of the OUT stay only on the run branch at the source commit. They are atime-named, and an atime-named
tracked path under `docs/orchestration` joins cov2d's fences. cov2d ruled on 2026-12-14 that they stay off main and
that this README records only their sha256, byte count and source commit (the #1804 pattern). This README does not
quote their content.

| file | sha256 | bytes |
|---|---|---|
| atime-list.txt | da8c0d24bb0613af6078d97e59b82724df7a84382c98b6689f92cacdc3483847 | 4928 |
| atime-received.txt | c5f7a94b11acfe339a04334337e783dca82e794240b054670bcba4fe9ecee72e | 6370 |
| atime.txt | d5f52d027bc1957034822a7e25b0759617366190504a049cae7407ff2f2b2055 | 6293 |
| atime.err.txt | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 | 0 |

To read one: `git show c7705d798838474b5d9c497fc213314689260ca5:docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/submit-20261212-ub/<file>`.
