#!/bin/bash
# C3P's five configurations: one call of smooth_rest.py --candidate C3P dev manifests. make_configs.sh <npz> <sha256> <bkg> <sha256> <new folder>; run in the checkout's root.
set -eu; umask 077
J=docs/orchestration/state
exec nice -n 19 env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONNOUSERSITE=1 /home/agent/estimators-torch/env311/bin/python3 -B nd-unfolding/smooth_rest.py --candidate C3P dev manifests \
  --npz "$1" --expect-npz-sha256 "$2" --bkg "$3" --expect-bkg-sha256 "$4" \
  --sigma "$J/s5n/stage1/dev_receipt.json:1ef4096c39e2cfb2ded7d7e70c649eebcea09fbd0b31dca97e7b9d16c9878526" \
  --names "$J/s5e/cand/assess_receipt.json:84266e309d1aae0d2db1db315750b8164413a7d0125fcaa4a6c9b25834261a2c" --out "$5"
