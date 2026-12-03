#!/bin/bash
# usage: setup_chunk.sh <chunk> <texfile-basename> <firstpage> <lastpage>
set -e
P=/private/tmp/claude-501/-Users-josephbailey-local-research-MINERvA-OmniFold/153f6614-94a2-4db8-9d9c-a80f7e42e5c3/scratchpad/audit
R=/Users/josephbailey/local-research/MINERvA-OmniFold
PDF=/Users/josephbailey/local-research/MINERvA-OmniFold-Analysis-Note/main_note.pdf
V=8bacc5476bbe5f8cc824f4f3791d002d5a39c745
C=$P/$1; I=$C/inputs; mkdir -p $I/records $C/pg
git -C $R show $V:docs/analysis-note/$2.tex > $I/$2.tex
for f in values values_fived16 values_inference values_landed; do git -C $R show $V:docs/analysis-note/$f.tex > $I/$f.tex; done
git -C $R show $V:docs/analysis-note/check_sec4_receipts.py > $I/check_sec4_receipts.py
while read p; do [ -z "$p" ] && continue; mkdir -p "$I/records/$(dirname "$p")"; git -C $R show "$V:$p" > "$I/records/$p"; done < $P/recpaths.txt
pdfseparate -f $3 -l $4 $PDF $C/pg/p%03d.pdf
pdfunite $C/pg/p*.pdf $I/pages_$3-$4.pdf
cd $I && find . -type f | sort | xargs shasum -a 256 > $C/INPUTS-SHA256SUMS.txt
echo "$1 ready: $(wc -l < $C/INPUTS-SHA256SUMS.txt) files"
