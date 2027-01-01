#!/bin/bash
# the sums of the files that the job uses
cd "$(dirname "$0")" && LC_ALL=C sha256sum columns.patch extra-columns.txt files.tsv job.sh private_params.py reading.py rootio.py sources.sha256 > PACKAGE.sha256
