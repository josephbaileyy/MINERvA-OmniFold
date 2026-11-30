#!/usr/bin/env bash
# note-figpub-20261130: one arm of the three figures whose legends stop calling MINERvA's result "published"
# (Joseph, 2026-11-30, via rewrite-helper and the director), each by its installed recipe, run from W.
#   bash run_pub.sh <worktree W> <scratch dir FR, must not exist>
# Arm 0 is W = a detached worktree at origin/main; arm 1 is W = this branch. Nothing here edits a producer: each step runs
# W's own scripts, as note-figlabels-20261129/tools/run_labels.sh did. FR/final/<installed name>.pdf is each step's file
# for docs/analysis-note/figures/. Each step's rc goes to FR/steps.log; exit 0 only if all are 0.
#   step  figure (note)                                     the installed recipe (its record)
#   a4    MEFHC_5iter_xsec_paper_pz_slices (Fig. 17)        ibu-chi2-20261123/regenA4/receipts/regenA4_run.sh <W> e <er.root>
#   pts   MEFHC_5iter_xsec_paper_pt_slices (Fig. 16)        note-figfonts-20261128/tools/run_ptslices.sh <W> <er.root>
#   c2    c2_corr_spectra (Fig. 4)                          c2-efficiency-20261127/c2_corr_figure.py --out (figenv/mpl3108),
#                                                           here under capture_palette.py so its drawn arrays can be compared
set -u
W=$1; FR=$2
[ -e "$FR" ] && { echo "REFUSE: $FR exists"; exit 2; }
W=$(cd "$W" && pwd -P)
M=$W/docs/orchestration/state/2d-closeout/stageF/methods; T=$M/note-figstyle-20261117/tools; FF=$M/note-figfonts-20261128/tools
MPL=$HOME/cov2d-work/figenv/mpl3108
ER=$W/docs/orchestration/state/ibu-chi2-20261123/tier1/units/e/er.root
mkdir -p "$FR"/{final,home,mpl,logs}
note() { echo "$*" | tee -a "$FR/steps.log"; }
note "# run_pub.sh ($(date -u +%FT%TZ)): W=$(git -C "$W" rev-parse HEAD) dirty=$(git -C "$W" status --porcelain | wc -l | tr -d ' ')"
rc_all=0
step() { local n=$1 r=$2; note "$n rc=$r"; [ "$r" = 0 ] || rc_all=1; }
put() { [ -f "$1" ] && cp "$1" "$FR/final/$2" || { note "  missing $1"; rc_all=1; }; }

bash "$W/docs/orchestration/state/ibu-chi2-20261123/regenA4/receipts/regenA4_run.sh" "$W" e "$ER" "$FR/a4" > "$FR/logs/a4.txt" 2>&1; step a4 $?
put "$FR/a4/sl/strip/MEFHC_5iter_xsec_paper_pz_slices.pdf" MEFHC_5iter_xsec_paper_pz_slices.pdf

bash "$FF/run_ptslices.sh" "$W" "$ER" "$FR/pts" > "$FR/logs/pts.txt" 2>&1; step pts $?
put "$(find "$FR/pts" -path '*strip*' -name MEFHC_5iter_xsec_paper_pt_slices.pdf | head -1)" MEFHC_5iter_xsec_paper_pt_slices.pdf

mkdir -p "$FR/c2/cap"
( cd "$W" && env -i PATH="$MPL/bin:/usr/bin:/bin" HOME="$FR/home" MPLCONFIGDIR="$FR/mpl" PYTHONDONTWRITEBYTECODE=1 SOURCE_DATE_EPOCH=0 \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
    python3 -I -B "$T/capture_palette.py" "$FR/c2/cap" \
    docs/orchestration/state/measurement-paper/5d-community-20261024/fd/c2-efficiency-20261127/c2_corr_figure.py \
    --out "$FR/c2/c2_corr_spectra.pdf" ) > "$FR/logs/c2.txt" 2>&1
step c2 $?; put "$FR/c2/c2_corr_spectra.pdf" c2_corr_spectra.pdf

note "run_pub.sh rc_all=$rc_all"
exit $rc_all
