# Delta read-only probe 2 (director's GO, 2026-12-06). Fed as: ssh -o BatchMode=yes delta 'bash -l -s' < probe2.sh
# Read-only: no mkdir, clone, sbatch or write anywhere.
run() { echo "== $*"; eval "$@" 2>&1; echo "rc=$?"; }
run date -u
run scontrol show partition cpu
run 'sinfo -p cpu -o "%n %c %m %f" | head -8'
run 'sinfo -p cpu -o "%c %m" | sort | uniq -c'
run 'sacctmgr -nP show assoc user=jbailey2 format=account,partition,maxjobs,maxsubmit,maxwall,grptres'
run 'scontrol show config | grep -i -E "MaxArraySize|MaxJobCount|DefMemPerCPU|MaxMemPerCPU|SelectTypeParameters|PriorityType"'
run 'sacctmgr -nP show qos format=name,maxwall,maxtrespu,maxjobspu,maxsubmitpu | head -20'
run 'module show cray-python/3.12.12 2>&1 | head -20'
run 'ls -ld /work/hdd/bhvk /work/hdd/bhvk/jbailey2 2>&1'
run 'df -h /work/hdd/bhvk /tmp'
run 'tar --version | head -1; perl -MDigest::SHA -e "print qq(Digest::SHA \$Digest::SHA::VERSION\n)"; git --version; command -v shasum sha256sum'
