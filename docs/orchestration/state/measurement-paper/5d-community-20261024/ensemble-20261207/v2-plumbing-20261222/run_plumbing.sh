#!/bin/bash
# The version-2 plumbing run on real files: inputs file, assembler, independent checker. No cross section is written.
# usage: run_plumbing.sh NEW_FOLDER COPY_FOLDER CLASS=REPO_FOLDER...     COPY_FOLDER is what unpack.py wrote for v2members;
# REPO_FOLDER holds that class's class-manifest.tsv and class-verify.json.txt on main. Code and records: a clean checkout of origin/main.
R=/tmp/claude-1000/s/251702891410/scratchpad/plumb-main; M=/Users/josephbailey/local-research/MINERvA-OmniFold; H=$HOME/director-tools/hub/v2-plumbing-b1-20261222
E=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207; S=$HOME/director-tools/hub/mutant-slots.txt; PY=/Users/josephbailey/miniconda3/bin/python3
[ $# -ge 3 ] || { echo "usage: NEW_FOLDER COPY_FOLDER CLASS=REPO_FOLDER..."; exit 2; }
out=$H/$1; copy=$2; shift 2; [ -d "$copy" ] || { echo "no copy at $copy"; exit 2; }
git -C $M fetch -q origin && head=$(git -C $M rev-parse origin/main) && git -C $R sparse-checkout list > /dev/null || exit 3
a=(); for c in "$@"; do a+=(--class "$c"); git -C $R sparse-checkout add "/${c#*=}/" || exit 3; done
git -C $R checkout -q --detach "$head" && [ -z "$(git -C $R status --porcelain)" ] || { echo "the checkout is not clean"; exit 3; }
mkdir "$out" || exit 2
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1; cd $R || exit 3
$PY -I -B $H/mk_inputs.py --repo . --out "$out/inputs.json" --central-root /home/agent/ibu-chi-data/central139-class-20261222T111355Z/root --copy "$copy" "${a[@]}" || exit 4
i=$(sha256sum < "$out/inputs.json" | cut -c1-64)
printf 'START\tens-build\tLIGHT: v2 plumbing on real files, 1 process, nice 19. START %s\n' "$(date -u +%FT%TZ)" >> "$S"
nice -n 19 $PY -B nd-unfolding/v2_s1_assemble.py --inputs "$out/inputs.json" --expect-inputs-sha256 "$i" --out "$out/plumbing.npz" > "$out/assembler.txt" 2>&1; ra=$?
rc=not-run; [ $ra = 0 ] && { nice -n 19 $PY -B $E/v2-assembly-checker-20261222/check_v2_assembly.py --inputs "$out/inputs.json" --expect-inputs-sha256 "$i" \
  --assembly "$out/plumbing.json" --expect-assembly-sha256 "$(sha256sum < "$out/plumbing.json" | cut -c1-64)" --out "$out/check.json" > "$out/checker.txt" 2>&1; rc=$?; }
printf 'END\tens-build\tv2 plumbing: assembler rc %s, checker rc %s. END %s\n' "$ra" "$rc" "$(date -u +%FT%TZ)" >> "$S"
echo "main $head; assembler rc $ra; checker rc $rc" | tee "$out/run.txt"; (cd "$out" && sha256sum -- * > SHA256SUMS; cat SHA256SUMS)
tail -5 "$out/assembler.txt"; [ -f "$out/checker.txt" ] && tail -5 "$out/checker.txt"; [ "$ra" = 0 ] && [ "$rc" = 0 ]
