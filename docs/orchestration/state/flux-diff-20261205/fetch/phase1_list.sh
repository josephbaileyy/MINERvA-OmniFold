#!/bin/bash
# Phase 1 (names only). Run as: ssh <host> bash -s < phase1_list.sh
# The only directory read is the literal LIST_DIR below. No stat, no glob,
# no chdir, nothing written on NERSC. The output is the sorted entry names,
# one per line.
set -euo pipefail
LIST_DIR=/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib/data/flux
exec /usr/bin/python3 -I -c 'import os, sys; print("\n".join(sorted(os.listdir(sys.argv[1]))))' "$LIST_DIR"
