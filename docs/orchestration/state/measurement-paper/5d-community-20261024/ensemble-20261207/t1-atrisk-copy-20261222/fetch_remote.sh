#!/bin/bash
# Copies T1's 121 at-risk files home, read-only (t1-atrisk-copy-20261222): sent on stdin by connect_atrisk.sh as `bash -s fetch`.
# Bytes only: no file is opened as an array. Every read is O_NOATIME (dd, tar), so the access times stay as they were.
#   sigma      100 files with no recorded sha256: each one's size, times and sha256 are logged as read here
#   stability  21 files, checked against their committed sha256 and size
# A missing or failing file is logged and left out; the rest are still sent, sigma first, as one tar on stdout. Log on stderr:
#   GOT <set> <sha256> <bytes> <mtime epoch> <atime epoch> <path>  |  MISSING <set> <path>  |  FETCH-ERROR <set> <path>: <why>
# It writes, submits, changes and deletes nothing on NERSC.
# Exit 0: all 121 sent; 5: some sent, the others logged; 3: nothing sent, or tar failed; 2: usage.
# GENERATED: fetch_remote.sh, by mk_atrisk.py from remote_head.sh and files.tsv.
set -o pipefail
P=/pscratch/sd/j/josephrb
say() { echo "$@" >&2; }
[ "$#" -eq 1 ] && [ "$1" = fetch ] || { say "STOP usage"; exit 2; }
say "host=$(hostname) start=$(date -u +%FT%TZ)"
[ -d "$P" ] && [ -x "$P" ] || { say "STOP $P cannot be searched"; exit 3; }
rows() {   # set, sha256 or -, bytes or -, path below $P
cat <<'@@END'
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b1.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b2.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b3.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b4.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b5.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b6.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b7.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b8.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b9.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b10.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b11.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b12.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b13.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b14.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b15.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b16.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b17.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b18.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b19.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b20.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b21.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b22.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b23.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b24.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b25.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b26.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b27.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b28.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b29.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b30.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b31.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b32.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b33.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b34.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b35.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b36.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b37.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b38.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b39.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b40.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b41.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b42.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b43.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b44.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b45.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b46.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b47.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b48.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b49.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b50.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b51.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b52.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b53.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b54.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b55.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b56.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b57.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b58.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b59.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b60.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b61.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b62.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b63.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b64.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b65.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b66.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b67.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b68.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b69.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b70.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b71.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b72.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b73.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b74.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b75.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b76.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b77.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b78.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b79.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b80.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b81.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b82.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b83.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b84.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b85.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b86.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b87.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b88.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b89.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b90.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b91.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b92.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b93.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b94.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b95.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b96.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b97.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b98.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b99.npz
sigma	-	-	s5e-20260925/runs/cand/dev/sigma/boot_b100.npz
stability	f7871a93cba0db2923bbf36a5d7ea7d5cbece8c8b36af66630c2f3fd683fae43	184261	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j-.npz
stability	e0f9180380843f8d212ba3113ff839a3e2db56dac937b3b61d5882e55990a59b	184291	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j1.npz
stability	ae432bcd71e2ed336bf5b858eba7929ce0a21a9b87d7abf491ad7085815569d7	184250	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j2.npz
stability	432028e045a12f392fb325472addef0761a0281515c2683f6cc39373e74155ab	184259	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j3.npz
stability	e191ce02b06fc06aaf6026518c9056be7dfba6c69b450f53a87df6d6cbd754e2	184258	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j4.npz
stability	47664358261fa44779f10ff329401c717fd1b6c4afd0a41318d37243a1b0e42f	184257	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j5.npz
stability	04fd7b68babcd9d4fa9faf69a2a04693496a80f102140c17b9c84accf9ed9a5e	184216	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j6.npz
stability	308581ad9890e00ff6af30504f33919a23f70107f3863375836cd17e6aab4c02	184259	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j7.npz
stability	5aebce67f5dcd555f59602963b2de442374671750aed8d3e72c9d24bd83d76e8	184259	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j8.npz
stability	3ebe77fa4973cf796f80a00bb60b27054d07fe73a45f8648428e0233ab6cfb86	184237	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j9.npz
stability	531f735102e5ca8ec2fd3f824848bbc05d14b2afe245a0eef3fc4943914d820d	184256	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j10.npz
stability	ef260a1574b21d7fa0122648bead6af62c77e5036e6e5fe54bec8dda312aa812	184218	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j11.npz
stability	233b7cc8e693faa95edb01fdd1516a43263dbbb60e96f3ace2e3996038c3cb35	184277	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j12.npz
stability	af3b3890f93c9808b08a2af0369c7a346201102b96029c568b0893bbd8ce2e4d	184256	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j13.npz
stability	4ebc038a48e2536cf7c937b16512c1417fd8abe27340a2ececceb9952e165d30	184284	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j14.npz
stability	0dd8e30a64fc7a595e2f8659d9e005e598ed8c35ea2c4e8f4c7d46f106441227	184249	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j15.npz
stability	aa5e5d9d7f7da72c1a803c6e58a5590363131c8ac12a9416b311594af9712bff	184278	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j16.npz
stability	e4b8d2ef0ca43c5e8818b8fbf9d1f2e94643605d036eb279b37167261554d274	184267	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j17.npz
stability	e6baf14ec95fb511adedca1abdf236365554e3d6613a6779d8a06c3ea5c88222	184304	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j18.npz
stability	bfc8810ea37c31589773b790b85ea1315bcb1154100770eebc94c2c8446ae441	184229	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j19.npz
stability	99d9e9b4e2ca80028e64c6eab7967411ec36caae1ddaa85b6ba5f8cd42d9e895	184299	fd-stab-a1r-20261104/runs/control/stability/stab_control_b-_j20.npz
@@END
}
N=0; MISS=0; BAD=0; LIST=()
bad() { say "FETCH-ERROR $1 $2: $3"; BAD=$((BAD + 1)); }
while IFS=$'\t' read -r set want size path; do
  N=$((N + 1)); f=$P/$path
  if [ ! -e "$f" ] && [ ! -L "$f" ]; then
    # only a folder that can be searched can say that a file is gone
    if [ -d "${f%/*}" ] && [ ! -x "${f%/*}" ]; then bad "$set" "$path" "its folder cannot be searched"; continue; fi
    say "MISSING $set $path"; MISS=$((MISS + 1)); continue
  fi
  if [ -L "$f" ] || [ ! -f "$f" ]; then bad "$set" "$path" "not a regular file"; continue; fi
  st=$(stat -c '%s %Y %X' -- "$f") && s=$(dd if="$f" iflag=noatime bs=4M status=none | sha256sum) || { bad "$set" "$path" "cannot read"; continue; }
  s=${s%% *}; [ "$(stat -c '%s %Y %X' -- "$f")" = "$st" ] || { bad "$set" "$path" "it changed while it was read"; continue; }
  [ "$want" = - ] || [ "$s" = "$want" ] || { bad "$set" "$path" "sha256 $s, not $want"; continue; }
  [ "$size" = - ] || [ "${st%% *}" = "$size" ] || { bad "$set" "$path" "${st%% *} bytes, not $size"; continue; }
  say "GOT $set $s $st $path"; LIST+=("$path")
done < <(rows)
RC=3
if [ "${#LIST[@]}" -gt 0 ]; then
  if tar --create --file=- --format=ustar --atime-preserve=system --no-recursion -C "$P" -- "${LIST[@]}"; then
    if [ "${#LIST[@]}" -eq "$N" ]; then RC=0; else RC=5; fi
  else say "FETCH-ERROR tar"; fi
fi
say "end=$(date -u +%FT%TZ) listed=$N sent=${#LIST[@]} missing=$MISS errors=$BAD rc=$RC"
exit "$RC"
