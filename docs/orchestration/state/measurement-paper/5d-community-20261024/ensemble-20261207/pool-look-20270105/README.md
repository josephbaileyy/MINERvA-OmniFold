# pool-look-20270105: are seven input files still there?

A read-only look at seven files on NERSC's scratch disk, 1.6 GB: does each exist, how big is it, when was it last changed and last read, and does its sha256 still match the recorded one? Nothing of their content comes home.

| use | files |
|---|---|
| the larger GENIE and NuWro samples: the pool of generated events | 6 |
| the coverage test in pT and p∥ alone: one five-observable product that its first job makes again and compares | 1 |

**Why again:** a look on 30 December found the six pool files whole, but nobody had read them since October, and NERSC deletes such files. The seventh wasn't in that look. After Perlmutter's outage in January there may be too little time to make a missing file again.

**How:** everything is taken from `inputs-look-20261230`: the program that is sent, the launcher's gates and the reader. `mk_pool_look.py` puts in the shorter list, other names, and shorter limits: 5 minutes at NERSC, 10 for the connection. The launcher makes one connection; each file is opened once with `O_NOATIME`, by its full path.

`connect_pool_look.sh <its sha256> <cov2d's token> look`, then, after the output's checksums are committed, `read_pool_look.py <s.out>`.

**The look keeps nothing alive.** If a file is due for deletion, cov2d copies it.
