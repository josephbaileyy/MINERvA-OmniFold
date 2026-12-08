# Build records_r12_sec4.tex: the Sec. 4 rewrite's replaced note text, verbatim, with labels that the note still defines stripped.
import re,sys,glob,os
S="history-cuts/sec4-20261208/"  # the archived pre-rewrite Sec. 4 (run from docs/analysis-note)
note_files=["sec2_datasets.tex","sec3_strategy.tex","sec4_closure.tex","sec5_xsec.tex","sec6_conclusions.tex","appD_reproducibility.tex","sec_intro.tex"]
note_labels=set()
for f in glob.glob("*.tex"):
    pass
import subprocess
# labels defined in main_note's build closure after the edit
closure="appD_reproducibility.tex estimator_names.tex main_note.tex part1_intro.tex part2_method.tex part3_reproduction.tex part4_fivedim.tex part6_validity.tex sec2_datasets.tex sec3_strategy.tex sec4_closure.tex sec5_xsec.tex sec6_conclusions.tex sec_intro.tex".split()
for f in closure:
    t="\n".join(re.split(r"(?<!\\)%",l)[0] for l in open(f).read().split("\n"))
    note_labels|=set(re.findall(r"\\label\{([^}]+)\}",t)); note_labels|=set(re.findall(r"\\csname ltx@label\\endcsname\{([^}]+)\}",t))
def caption(s):
    i=s.find("\\caption{")
    if i<0: return None
    j=i+len("\\caption{"); d=1; k=j
    while d:
        d+= {"{":1,"}":-1}.get(s[k],0) if s[k-1]!="\\" else 0; k+=1
    return s[j:k-1]
note_caps={}
for f in closure:
    for m in re.finditer(r"\\begin\{(figure|table)\*?\}.*?\\end\{\1\*?\}",open(f).read(),flags=re.S):
        for l in re.findall(r"\\label\{([^}]+)\}",m.group(0)): note_caps[l]=caption(m.group(0))
def scrub(src):
    out=[]
    # equations whose label stays in the note: replace the whole display by a reference
    def eqrep(m):
        labs=re.findall(r"\\label\{([^}]+)\}",m.group(0))
        if labs and all(l in note_labels for l in labs): return "[the note's Eq.~\\eqref{%s}]"%labs[0]
        return m.group(0)
    src=re.sub(r"\\begin\{equation\}.*?\\end\{equation\}",eqrep,src,flags=re.S)
    # floats whose label stays in the note: replace by a pointer comment
    def flrep(m):
        labs=re.findall(r"\\label\{([^}]+)\}",m.group(0))
        if labs and any(l in note_labels for l in labs):
            kept=[l for l in labs if l in note_labels][0]; old=caption(m.group(0))
            # the float stays in the note; if its caption was shortened, the earlier caption is kept here verbatim
            if old is not None and note_caps.get(kept) is not None and old.strip()!=note_caps[kept].strip():
                kind="Figure" if m.group(1)=="figure" else "Table"
                return ("%% float kept in the note: %s; its earlier caption follows\n"%", ".join(labs)
                        +"\\paragraph{Earlier caption of the note's %s~\\ref{%s}.} %s\n"%(kind,kept,old))
            return "%% float kept in the note: %s"%", ".join(labs)
        return m.group(0)
    src=re.sub(r"\\begin\{(figure|table)\}.*?\\end\{\1\}",flrep,src,flags=re.S)
    # labels still defined in the note: drop (with any \phantomsection right before)
    def lrep(m):
        return "" if m.group(2) in note_labels else m.group(0)
    src=re.sub(r"(\\phantomsection\s*)?\\label\{([^}]+)\}",lrep,src)
    src=re.sub(r"\\csname ltx@label\\endcsname\{([^}]+)\}",lambda m:"" if m.group(1) in note_labels else m.group(0),src)
    # demote sectioning to records paragraphs
    src=re.sub(r"\\(section|subsection|subsubsection)\{([^}]*)\}",r"\\paragraph{\2 (earlier wording).}",src)
    return src
parts=[("Sec.~4, Closure tests (whole section as it stood before the rewrite)","sec4-old.tex"),
       ("Sec.~3, the rounding sentence of the paragraph on what the results support (as it stood before the rewrite)","sec3-rounding-old.tex")]
hdr=r"""% Sec. 4 rewrite 2026-12-08 (Joseph, in the director-note session: the draft "looks good"; "Sec 4 can be put in the note").
% The note's Sec. 4 was rewritten shorter with Joseph, and Sec. 3's rounding sentence left the note (App. D.1 now states the
% result). The earlier text is kept here VERBATIM (comments included), so every
% removed sentence stays public and citable. Mechanical changes only, by history-cuts/sec4-20261208/make_r12.py: a \label the
% note still defines is dropped (no label is defined twice); headings become \paragraph.
% Appended at the END of main_records.tex so that no posted R-entry number moves.
\section{Earlier wording of note Section 4 (Sec.~4 rewrite, 2026-12-08)}\label{recsec:sec4-20261208}
The analysis note's Sec.~4 was shortened on 2026-12-08, and one Sec.~3 sentence on rounding stability was removed. The text they replaced follows unchanged.
"""
body=hdr
for title,f in parts:
    body+="\n\\subsection{%s}\n"%title+scrub(open(S+f+".txt").read())+"\n"
open("records_r12_sec4.tex","w").write(body)
# The committed file is this output after `python3 reflow_tex.py --note` (TEX-REFLOW joins split comment blocks).
print("labels in note:",len(note_labels)); print("defined in r12:",sorted(set(re.findall(r"\\label\{([^}]+)\}",body))))
