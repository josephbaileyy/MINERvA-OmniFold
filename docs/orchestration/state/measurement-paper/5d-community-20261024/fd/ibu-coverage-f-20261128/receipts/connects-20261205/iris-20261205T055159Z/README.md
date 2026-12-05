# iris balance receipt, 2026-12-05T05:52:03Z (login11)

**By** tier3-design, for the IBUCOV-F amendment-5 GPU binding (DECISION-20261124-joseph-covfix-rev12-cpu-rule-and-seven-decisions.md:42: "iris is read before each GPU binding"). One read-only query on cov2d's single-use ack `ACK-COV2D-IRISA5-20261205T055127Z` (fence CLEAR; guard CLEAR at 05:51:31Z through wrapper e95d1538, guard 1d12b1e2) and the director's GO. Nothing else ran, no job was submitted, and nothing was read or written on the cluster beyond the iris command.

**How it ran.**
- `launch-iris-a5.sh` (sha256 `d1f685cb…`, committed at `bc4dc342`, approved by the director) was run once, from a clean checkout at `49e6105f`, on AC power, with the NERSC cert valid to 2026-12-05T07:59:53Z.
- One ssh session to saul.nersc.gov ran exactly the line in [`remote-command.txt`](remote-command.txt), the same line as fd/iris-20261124.
- ssh rc 0 ([`ssh-rc.txt`](ssh-rc.txt)) and iris rc 0. [`iris.err`](iris.err) is empty. [`utc.txt`](utc.txt) holds the local start and end (05:51:59Z to 05:52:04Z).
- The OUT was committed before it was read (`9f6bc882`).

**The output, verbatim** (from `iris.out`):

```
utc 2026-12-05T05:52:03Z
node login11
== iris
Project      Charged(user)    Allocated(user)     Charged    Allocated
---------  ---------------  -----------------  ----------  -----------
m3246               2631.7            10000.0     19913.6      20000.0
m3246_g             1296.3            90000.0    159803.2     180000.0
iris rc=0
```

**Remaining project hours** (Allocated − Charged, all users):
- **m3246_g (GPU): 180000.0 − 159803.2 = 20,196.8 GPU node-h** (27,488 on 2026-11-24, fd/iris-20261124).
- **m3246 (CPU): 20000.0 − 19913.6 = 86.4 node-h** (630.4 on 2026-11-24).

The IBUCOV-F GPU bulk holds 87.53 GPU node-h at premium (43.77 at regular): 0.43% of the GPU balance.

This is a point-in-time balance of an allocation-year pool, not a ceiling. It is CITABLE FOR the balance at that time, and NOT CITABLE FOR any physics result.
