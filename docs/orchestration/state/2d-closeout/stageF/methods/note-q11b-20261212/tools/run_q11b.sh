#!/usr/bin/env bash
# Run the installed and Q11b recipes locally. FR must be a new scratch directory.
set -euo pipefail

refuse() { printf 'REFUSE: %s\n' "$*" >&2; exit 2; }
[[ $# == 2 && -n $1 && -n $2 ]] || refuse "usage: run_q11b.sh <W> <FR>"
W=$(cd "$1" && pwd -P)
FR=$2
[[ $FR == /* ]] || FR=$PWD/$FR
[[ ! -e $FR && ! -L $FR ]] || refuse "output exists: $FR"

DRY=${Q11B_DRY_RUN:-0}
case "$DRY" in
    0) ;;
    1)
        # Test mode can only hash explicitly supplied input paths.
        [[ -n ${ER:-} ]] || refuse "missing ER in dry mode"
        [[ -n ${A:-} ]] || refuse "missing A in dry mode"
        [[ -n ${RC7:-} ]] || refuse "missing RC7 in dry mode"
        ;;
    *) refuse "Q11B_DRY_RUN must be 0 or 1" ;;
esac

pinned() {
    local hash
    hash=$(shasum -a 256 < "$1") || refuse "cannot hash $1"
    [[ ${hash%% *} == "$2" ]] || refuse "$1 sha256 ${hash%% *}, expected $2"
    printf '%s  %s\n' "$2" "$1"
}

preflight() {
    pinned "$ER" 5171c7b8ecacda6090e242349dd622218c1c38885c60ef8b91027033a8c4b780
    pinned "$A/cov_ptpl_minerva_inclusive_6GeV.root" 6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3
    pinned "$RC7" 72394a2b4eff9f14b01903ff97525bcb690c2adee58ccaf573a8d95139b415b8
}

if [[ $DRY == 1 ]]; then
    preflight
    printf 'DRY PREFLIGHT :: PASS\n'
    exit 0
fi

ER=${ER:-$W/docs/orchestration/state/ibu-chi2-20261123/tier1/units/e/er.root}
A=${A:-$HOME/cov2d-work/figfetch/anc}
RC7=${RC7:-$HOME/cov2d-work/fig1run/k1/in/fig_arrays.npz}
ROOTMPL=${ROOTMPL:-$HOME/cov2d-work/figenv/rootmpl3108}
MPL=${MPL:-$HOME/cov2d-work/figenv/mpl3112}
PDFEDIT=${PDFEDIT:-$HOME/cov2d-work/figenv/pdfedit}
MEASURE_PY=${MEASURE_PY:-$PDFEDIT/bin/python}

# The Fig. 4 recipe independently pins its internal old-grid, Q and ancillary inputs.
# remap_anc.py checks the ancillary text inputs against the committed tables.
for path in "$ER" "$A" "$RC7" "$ROOTMPL" "$MPL" "$MEASURE_PY"; do
    [[ $path == /* ]] || refuse "use absolute input and environment paths: $path"
done

M=$W/docs/orchestration/state/2d-closeout/stageF/methods
N=$M/note-q11b-20261212/tools
T=$M/note-figstyle-20261117/tools
MEASURE=$M/note-fig910-20261211/tools
EQUAL=$M/note-figfonts-20261128/tools/equal_mod_date.py
INST=$W/docs/analysis-note/figures
PROJ=(MEFHC_5iter_xsec_proj_pt.pdf MEFHC_5iter_xsec_proj_pz.pdf MEFHC_5iter_xsec_proj_legend.pdf)
PULL=MEFHC_5iter_pull_full.pdf
JOINT=paper_fig2_joint.pdf
WIDE=paper_fig2_joint_wide.pdf
NAMES=("${PROJ[@]}" "$PULL" "$JOINT")
DIGESTS=(
    8d5a934f1a4c08da8675801d36a40170d75e5d26b082120c09923eb21da17b49
    89e0e56de465bb2d160c2772677da9c28f9c870bd9f37c0782900223766a571c
    3147a8e996ff9946a82c3d04d58dec30062de9067500f9d7cfc3ed9f070cd1b1
    d8ad96d2621d8a3334f8f4f01568914200ba4cf739e2b3b088908ce9bc0fb623
    2d599deacca87a8ad08ec2828f017088c5483e1c5e39d2d62e79e81e0ba2879e
)
OUT_NAMES=("${PROJ[@]}" "$PULL" "$WIDE")
WIDTHS=(3.43 3.43 7.0 7.0 7.0)
ROOT_PY=$ROOTMPL/bin/python3
MPL_PY=$MPL/bin/python3

preflight_log=$(
    set -e
    git -C "$W" rev-parse HEAD
    status=$(git -C "$W" status --porcelain --untracked-files=all)
    [[ -z $status ]] || refuse "worktree is dirty (git status --porcelain)"
    printf 'git status --porcelain :: empty\n'
    preflight
    pinned "$EQUAL" 60b0360eac8cacb920d4b06d0af566b9670a567f5c51af3b4e45d5d510de54a9
    pinned "$MEASURE/measure_caps.py" 6d83db43c96e9de3aee3a23002a3b175a26cfce0d02370b43a28d676ad37d1cc
    pinned "$MEASURE/measure_fig_text.py" 50cdc814794ed9bec56ad2c64f76e30be99ed0969f3f50428ad59c53b3ed0c06
    for i in "${!NAMES[@]}"; do
        pinned "$INST/${NAMES[i]}" "${DIGESTS[i]}"
    done
    "$MEASURE_PY" -I -B -c 'import pymupdf, fontTools; print("PyMuPDF", pymupdf.__version__, "fontTools", fontTools.version)'
)
mkdir -p "$(dirname "$FR")"
mkdir "$FR"
mkdir -p "$FR/runs" "$FR/figs"
CHECKS=$FR/runs/CHECKS.txt
(
trap 'rc=$?; if [[ $rc != 0 ]]; then printf "RUN :: FAIL (exit %s)\n" "$rc"; fi' EXIT
printf '%s\n' "$preflight_log"

export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for arm in 0 1; do
    R=$FR/runs/arm$arm
    mkdir -p "$R"/{proj/out,proj/cap,pull/out,pull/cap,joint/out,joint/cap,home,mpl-root,mpl-release}
    proj_recipe=$M/note-fig2labels-20261130/tools/compose_fig2_r5.py
    pull_recipe=$M/note-figround3-20261121/tools/compose_fig3_r3.py
    joint_args=(--npz "$RC7" --outdir "$R/joint/out")
    proj_saves= pull_saves= joint_saves=
    if [[ $arm == 1 ]]; then
        proj_recipe=$N/compose_fig2_r6.py
        pull_recipe=$N/compose_fig3_r4.py
        joint_args+=(--fig2-wide)
        proj_saves="${PROJ[*]}"
        pull_saves=$PULL
        joint_saves=$WIDE
    fi

    # Identical installed chain and working directory structure to run_fig2labels.sh arm 1.
    (
        cd "$R/proj"
        env -i PATH="$ROOTMPL/bin:/usr/bin:/bin" HOME="$R/home" MPLCONFIGDIR="$R/mpl-root" \
        Q11B_SINGLE_SAVE="$proj_saves" \
        PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
        FIG2_ROUND_JSON=$R/proj/r2.json FIG2_R3_JSON=$R/proj/r3.json FIG2_R4_JSON=$R/proj/r4.json \
        FIG2_R5_JSON=$R/proj/r5.json "$ROOT_PY" "$N/capture_q11b.py" "$R/proj/cap" "$T/remap_anc.py" "$A" \
            "$proj_recipe" "$ER" "$A" "$R/proj/out"
    ) > "$R/proj/log.txt" 2>&1 || { cat "$R/proj/log.txt"; exit 1; }

    # The fig3 step of regenA4_run.sh. Its separate strip_stamp step concerns slice PDFs.
    (
        cd "$R/pull/out"
        env -i PATH="$ROOTMPL/bin:/usr/bin:/bin" HOME="$R/home" MPLCONFIGDIR="$R/mpl-root" \
            Q11B_SINGLE_SAVE="$pull_saves" \
            PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
            FIG3_ROUND_JSON="$R/pull/r2.json" FIG3_R3_JSON="$R/pull/r3.json" \
            "$ROOT_PY" "$N/capture_q11b.py" "$R/pull/cap" "$pull_recipe" "$T/palette_run.py" \
            "$T/remap_anc.py" "$A" "$W/2d-unfolding/compare_to_paper_fullcov.py" --ours "$ER" \
            --out-prefix "$R/pull/out/MEFHC_5iter" --style restyle-2026-10 --print-font --sd-label
    ) > "$R/pull/log.txt" 2>&1 || { cat "$R/pull/log.txt"; exit 1; }

    (
        cd "$W"
        env -i PATH="$MPL/bin:/usr/bin:/bin" HOME="$R/home" MPLCONFIGDIR="$R/mpl-release" \
            Q11B_SINGLE_SAVE="$joint_saves" \
            PYTHONDONTWRITEBYTECODE=1 SOURCE_DATE_EPOCH=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
            MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
            "$MPL_PY" "$N/capture_q11b.py" "$R/joint/cap" "$W/publication/release/figs/make_figs.py" "${joint_args[@]}"
    ) > "$R/joint/log.txt" 2>&1 || { cat "$R/joint/log.txt"; exit 1; }
done

A0=$FR/runs/arm0
A1=$FR/runs/arm1
STEPS=(proj proj proj pull joint)
for i in "${!NAMES[@]}"; do
    old=${NAMES[i]}
    new=${OUT_NAMES[i]}
    step=${STEPS[i]}
    if [[ $step == joint ]]; then
        old=fig2_joint_localization.pdf
    fi
    compare_args=(arrays "$A0/$step/cap/$old" "$A1/$step/cap/$new")
    if [[ $step == joint ]]; then
        compare_args+=(joint)
    fi
    path=$A1/$step/out/$new
    "$MPL_PY" -B "$EQUAL" "$A0/$step/out/$old" "$INST/${NAMES[i]}"
    "$MPL_PY" -B "$N/check_q11b.py" "${compare_args[@]}"
    "$MEASURE_PY" -I -B "$MEASURE/measure_caps.py" "$MEASURE/measure_fig_text.py" "$path" "${WIDTHS[i]}" 2.0
    "$MEASURE_PY" -I -B "$N/check_q11b.py" caps "$MEASURE/measure_fig_text.py" "$path" "${WIDTHS[i]}"
done
"$MPL_PY" -B "$EQUAL" "$A0/proj/out/${PROJ[2]}" "$A1/proj/out/${PROJ[2]}"
for i in "${!OUT_NAMES[@]}"; do
    cp "$A1/${STEPS[i]}/out/${OUT_NAMES[i]}" "$FR/figs/"
done
(cd "$FR/figs" && shasum -a 256 "${OUT_NAMES[@]}" > SHA256SUMS)
cat "$FR/figs/SHA256SUMS"
printf 'RUN :: PASS\n'
) 2>&1 | tee "$CHECKS"
