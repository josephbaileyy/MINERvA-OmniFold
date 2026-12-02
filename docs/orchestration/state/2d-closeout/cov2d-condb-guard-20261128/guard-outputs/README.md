# cov2d condition-(b) guard outputs (copied from the cov2d session scratchpad, 2026-12-02)

Each `guard-<name>-pre.txt` is the verbatim local output of one run of the condition-(b) guard
(`../cov2d_condb_guard.sh`; rev 5 is blob 8984cd05, sha256 9989b902991548c5e6d06143656108fccbb2698e9942b8896f64920de57d67ab)
over one ssh session to saul.nersc.gov, run before the ack of that name. The same text was pasted into the ack message.
2026-12-02 acks: eavail139-b1 (connect refused locally, rc 3), lrbalance-20261202, lrcard2-20261202,
r10kept-20261202, t3pilot-20261202 (job 62426583). guard-health3-pre.txt is the 05:28Z silent hang (rc 255, LOCAL WALL).

`health-connect.sh` and `health-probe.sh` are the 2026-12-02 pscratch health check (health-out-2.txt is the PASS run).
`guard-check-1057.out.txt` was `guard-check-1057.out` (renamed because .gitignore drops *.out).
SHA256SUMS covers every file here except this README. These are copies, not a re-run.
