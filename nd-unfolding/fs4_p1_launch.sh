#!/bin/bash
# Fix study step (iv), premise P1 (STEP4-T0-INTERFACE-SPEC.md section 5): the read-only probe of the 110 reused
# products, from the laptop. The launcher reads fs4_p1_probe.py ONCE into memory, refuses unless that capture's sha256
# is SHA, and sends that capture over ssh's stdin (saul, then a loginNN). On the login node the bound bootstrap BOOT
# (pfb_copy_launch.sh's, byte for byte: /usr/bin/python3 -I -S) refuses (exit 10) unless stdin is a pipe or socket and
# the bytes it reads hash to the SHA on its own command line, then executes exactly those bytes with "probe" as their one
# argument. The probe opens only LIST's paths, O_NOATIME, writes nothing on the cluster and prints one JSON document,
# which lands in the session dir here. No job, no sbatch, no deploy, nothing on CFS; the inner ssh writes nothing on
# saul. The laptop's verify runs from the same capture. ssh's rc is read unpiped.
# It runs only inside the cov2d window that its own GO names.
# Usage: bash fs4_p1_launch.sh <new empty dir> <loginNN>
F=${1:?session dir}; NODE=${2:?loginNN}
HERE=$(cd "$(dirname "$0")" && pwd)
[ -d "$F" ] && [ -z "$(ls -A "$F")" ] || { echo "STOP: $F is not a new empty directory"; exit 9; }
case "$NODE" in login[0-9][0-9]) ;; *) echo "STOP: '$NODE' is not a login node name"; exit 9;; esac
S="$HERE/fs4_p1_probe.py"; SHA=f6bf5d385a7eb235fb45e865e8f0225dcb6f937b0cdcfc01abd8ac972bab02c0
BOOT=696d706f727420686173686c69622c206f732c20737461742c207379730a7472793a0a202020206d6f6465203d206f732e66737461742830292e73745f6d6f64650a657863657074204f534572726f72206173206578633a0a202020207379732e7374646572722e77726974652822626f6f7473747261703a20737464696e2063616e6e6f74206265206578616d696e656420282573295c6e22202520657863290a202020207379732e65786974283130290a6966206e6f742028737461742e535f49534649464f286d6f646529206f7220737461742e535f4953534f434b286d6f646529293a0a202020207379732e7374646572722e77726974652822626f6f7473747261703a20737464696e206973206e6f7420612070697065206f7220736f636b65745c6e22290a202020207379732e65786974283130290a62203d207379732e737464696e2e6275666665722e7265616428290a696620686173686c69622e7368613235362862292e686578646967657374282920213d207379732e617267765b325d3a0a202020207379732e7374646572722e77726974652822626f6f7473747261703a2074686520726563656976656420736372697074206973206e6f74207468652070696e6e6564206f6e655c6e22290a202020207379732e65786974283130290a7379732e61726776203d205b227066625f636f70795f72656d6f74652e7079222c207379732e617267765b335d5d0a6578656328636f6d70696c6528622c20227066625f636f70795f72656d6f74652e7079222c20226578656322292c207b225f5f6e616d655f5f223a20225f5f6d61696e5f5f222c20225f5f66696c655f5f223a20227066625f636f70795f72656d6f74652e7079227d290a
CAP=$(cat "$S" && printf x) || { echo "STOP: cannot read $S"; exit 8; }
CAP=${CAP%x}
got=$(printf '%s' "$CAP" | shasum -a 256 | cut -d' ' -f1)
[ "$got" = "$SHA" ] || { echo "STOP: the captured probe is not the approved one (sha256 $got)"; exit 8; }
SSH=(-o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=8 -o LogLevel=ERROR)
HOP=(-o ControlPath=none -o BatchMode=yes -o ConnectTimeout=10 -o ServerAliveInterval=15 -o ServerAliveCountMax=8
     -o StrictHostKeyChecking=yes -o UpdateHostKeys=no -o LogLevel=ERROR)
INNER="/usr/bin/python3 -I -S -c 'import sys;exec(bytes.fromhex(sys.argv[1]))' $BOOT $SHA probe"
echo "launch $(date -u +%FT%TZ) node $NODE probe sha256 $SHA"
ssh "${SSH[@]}" saul.nersc.gov "ssh ${HOP[*]} $NODE \"$INNER\"" < <(printf '%s' "$CAP") > "$F/p1-probe.json" 2> "$F/p1-probe.err"
rc=$?
echo "ssh rc=$rc"
if [ "$rc" -ne 0 ]; then echo "STOP: the probe exited $rc"; grep -v '^\*\|^$' "$F/p1-probe.err" | tail -5; exit "$rc"; fi
python3 -I -S - verify "$F/p1-probe.json" < <(printf '%s' "$CAP")
vrc=$?
echo "verify rc=$vrc"
shasum -a 256 "$F/p1-probe.json"
exit "$vrc"
