# What the job reads: only that it is there. The job itself checks every sum, on the compute node.
for f in $(cut -d' ' -f2 "$PW/inputs.sha256"); do [ -f "$f" ] && [ -r "$f" ] || stop "$f is missing"; done
for f in $(cut -d' ' -f2 "$PW/sources.sha256"); do [ -r "$P/MINERvA-OmniFold/MINERvA101/MINERvA-101-Cross-Section/$f" ] || stop "MINERvA's $f is missing"; done
for f in 2d-unfolding/playlist_manifests/1L_MC.txt setup_salloc_env.sh; do [ -s "$P/MINERvA-OmniFold/$f" ] || stop "$f is missing"; done
