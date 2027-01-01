#!/bin/bash
# the sums of the files that the job uses
cd "$(dirname "$0")" && LC_ALL=C sha256sum StepATables.h choose.py columns.json files.tsv job.sh noatime.c slim.py sources.sha256 stepa.patch tables.py \
  ../read-test/columns.patch ../read-test/private_params.py ../read-test/reading.py ../read-test/rootio.py > PACKAGE.sha256
