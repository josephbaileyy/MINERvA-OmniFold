#!/bin/bash
# The larger-tree test (step 1): the read-only fetch of its products, sent on stdin as `bash -s fetch <PW name>`. stdout is ONE tar and nothing
# else; every word goes to stderr: counts, bytes, digests of the four lists. No value of a product is opened or printed.
# In the tar: the 50 products of step 1 and the 80 runs of the rule's check, each compared with its job's own SHA256SUMS first; the four lists,
# each pinned here to the digest that the log fetches of 27 and 28 December printed; the four DONE files and the two manifests, which the
# reading programs ask for. The copied inputs stay where they are. Nothing on the cluster is written or changed.
P=/pscratch/sd/j/josephrb
MAX=300000000                                          # bytes; the log fetch measured 121,895,959 for the 130 products
LISTS="run/log-dry1 f13acb37a21b05709523c514847b95bd445418c4afe7525af3c3c15a2868a15b 4
run/log-dry2 2aab0f5b9dd06c1c33e91ba783b4030c5dd41a4ea0c8bda5654cd07e85da76a6 14
run/log-mainA 7dc31578027552fe5e307001ce4fb3c17083a616542634e60e34e0e94317339b 32
rule/log-check 959a8de549dc09d52bc84b799eb8ffee30af330dcfda59f78cbc772ae0de95b8 80"
SMALL="run/manifest.json rule/manifest.json"
stop() { echo "STOP $*" >&2; exit 3; }
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^lt139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>" >&2; exit 2; }
PW=$P/$2
[ -d "$PW" ] && [ ! -L "$PW" ] && cd "$PW" || stop "no $PW"
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW" >&2
names=()
while read -r log pin n; do
  l=$log/SHA256SUMS; top=${log%%/*}; k=0
  [ -f "$l" ] && [ ! -L "$l" ] && s=$(sha256sum < "$l") || stop "$l is not a readable plain file"
  [ "${s%% *}" = "$pin" ] || stop "$l is ${s%% *}, not the pinned one"
  while IFS= read -r line; do
    [[ $line =~ ^[0-9a-f]{64}\ \ (runs(/[A-Za-z0-9_]+)+\.npz)$ ]] || stop "$l has a line that names no product"
    f=$top/${BASH_REMATCH[1]}
    [ -f "$f" ] && [ ! -L "$f" ] || stop "a listed product is not a plain file: $f"
    names+=("$f"); k=$((k + 1))
  done < "$l"
  [ "$k" -eq "$n" ] || stop "$l names $k products, not $n"
  ( cd "$top" && sha256sum -c --quiet --strict "${log#*/}/SHA256SUMS" ) >&2 || stop "a product is not the one that $l names"
  echo "$log: $k products as listed" >&2
  names+=("$l" "$log/DONE")
done <<< "$LISTS"
for f in $SMALL; do names+=("$f"); done
bytes=0
for f in "${names[@]}"; do
  [ -f "$f" ] && [ ! -L "$f" ] && b=$(stat -c %s "$f") || stop "$f is not a readable plain file"
  bytes=$((bytes + b))
done
[ "$(printf '%s\n' "${names[@]}" | sort -u | wc -l)" -eq "${#names[@]}" ] || stop "a file is named twice"
[ "$bytes" -le "$MAX" ] || stop "$bytes bytes are more than $MAX"
echo "files=${#names[@]} bytes=$bytes" >&2
printf '%s\n' "${names[@]}" | tar -cf - --no-recursion --verbatim-files-from -T -; t=("${PIPESTATUS[@]}")
echo "tar_rc=${t[1]} end=$(date -u +%FT%TZ)" >&2
exit "${t[1]}"
