#!/bin/bash
# Phase 2 (literal read set). Run as: ssh <host> bash -s < phase2_fetch.sh > phase2.jsonl
# Each path in READS is opened once, O_RDONLY|O_NOATIME (the files are the user's own).
# For each, one JSON line goes to stdout: path, size, sha256, base64 bytes.
# A missing path gives a line with "error"; nothing else is tried in its place.
# No listing, glob, chdir, stat-by-pattern or write on NERSC; no Slurm.
# The names come from MAT 35097b65 FluxReweighter.cxx (:512 constraint; :933 flux
# pattern, gen2thin, pdg 14 / -14, minervame1D/1M/1N, suffix "_rearrangedUniverses")
# and are to be confirmed against the committed phase-1 listing before the ack.
set -euo pipefail
exec /usr/bin/python3 -I - <<'PY'
import base64, hashlib, json, os, sys
READS = [
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/etc/MParamFiles/data/FluxConstraints/nu+e_ME_spectrum.txt",
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib/data/flux/flux-gen2thin-pdg14-minervame1D_rearrangedUniverses.root",
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib/data/flux/flux-gen2thin-pdg14-minervame1M_rearrangedUniverses.root",
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib/data/flux/flux-gen2thin-pdg14-minervame1N_rearrangedUniverses.root",
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib/data/flux/flux-gen2thin-pdg14-minervame1D.root",
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib/data/flux/flux-gen2thin-pdg-14-minervame1D_rearrangedUniverses.root",
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib/data/flux/flux-gen2thin-pdg-14-minervame1M_rearrangedUniverses.root",
    "/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib/data/flux/flux-gen2thin-pdg-14-minervame1N_rearrangedUniverses.root",
]
flags = os.O_RDONLY | getattr(os, "O_NOATIME", 0)
for path in READS:
    try:
        fd = os.open(path, flags)
    except OSError as e:
        print(json.dumps({"path": path, "error": f"{type(e).__name__}: {e.errno}"}), flush=True)
        continue
    with os.fdopen(fd, "rb") as f:
        data = f.read()
    print(json.dumps({"path": path, "size": len(data),
                      "sha256": hashlib.sha256(data).hexdigest(),
                      "b64": base64.b64encode(data).decode()}), flush=True)
PY
