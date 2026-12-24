order3 r7 job-root cleanup receipts, 2026-12-16. Each OUT dir is copied unread and byte-equal from /home/agent/o3-gpu/<dir> on the fleet.
Changes from the originals: <dir>.stdout is stored as <dir>/stdout.txt, and *.err is renamed *.err.txt (the repo .gitignore has *.err). SHA256SUMS.txt is per dir.
- clean-dry-20261216T073322Z: o3r7-cleanup.sh (dc8732f2) dry, GO DIR-GO-ORDER3CLEAN-20261216. wrapper-log.txt in the run dir is the fleet wrapper log for dry and run.
- clean-run-20261216T073332Z: o3r7-cleanup.sh run, RUN OK. It removed deploy/, eav139_order3.sbatch and inputs.json.
- clean1b-20261216T122854Z: o3r7-cleanup-1b.sh (cba1dfd6, at f4cae862) run, GO DIR-GO-ORDER3CLEAN-1B-20261216, ack ACK-COV2D-ORDER3CLEAN1B-20261216T122831Z, one ssh, RUN OK. It removed binding-files.sha256 (sha ae2656ef..., the r7 receipt pin). The staged/ fingerprint is unchanged.
  d01-after-1b.txt: the listing-after names vs every root path the job connect (:335/:336/:340/:342/:344, fetch mktemp) and the job script (-o/-e, :63-68) write. Result: all absent, D01 PASS.
Process note: cleanup 1's list came from the refusal's three-file list, not from the r7 put list. That is why binding-files.sha256 needed 1b.
