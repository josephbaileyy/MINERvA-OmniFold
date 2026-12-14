"""Measure printed text size of every included figure in a pdfTeX PDF.

For each form XObject that pdfTeX embedded from a PDF file (/PTEX.FileName), find
its placement matrix on the page (q ... cm ... /Name Do), take the horizontal
scale = printed width / natural width, and measure every text span of the source
figure PDF (PyMuPDF rawdict: size in pt). Printed cap height (mm) =
size * scale * capHeight/unitsPerEm * 25.4/72, with capHeight from the embedded
font's OS/2 table (fallback: glyph 'H' yMax, then a per-family constant).

Usage: python -I measure_fig_text.py main_note.pdf figures_dir > out.tsv
"""
import io, re, sys, collections
import pymupdf as fitz
from fontTools.ttLib import TTFont

PT_MM = 25.4 / 72
FALLBACK_CAP = {"dejavuserif": 0.729, "cmr10": 0.683, "cmmi10": 0.683, "cmsy10": 0.683,
                "cmex10": 0.683, "stixgeneral": 0.662}


def cap_ratios(doc):
    """font basename (lower, no subset tag) -> (capHeight/upm, source)"""
    out = {}
    for page in doc:
        for xref, ext, ftype, basefont, name, enc, *_ in page.get_fonts(full=True):
            key = basefont.split("+")[-1].lower()
            if key in out:
                continue
            ratio, src = None, None
            try:
                _, _, _, buf = doc.extract_font(xref)
                if buf:
                    tt = TTFont(io.BytesIO(buf))
                    upm = tt["head"].unitsPerEm
                    if "OS/2" in tt and getattr(tt["OS/2"], "sCapHeight", 0):
                        ratio, src = tt["OS/2"].sCapHeight / upm, "OS/2"
                    elif "glyf" in tt:
                        cmap = tt.getBestCmap() or {}
                        g = cmap.get(ord("H"))
                        if g:
                            gl = tt["glyf"][g]
                            ratio, src = gl.yMax / upm, "glyph H"
            except Exception as e:  # noqa: BLE001
                src = f"extract failed: {e.__class__.__name__}"
            if ratio is None:
                for k, v in FALLBACK_CAP.items():
                    if key.startswith(k):
                        ratio, src = v, (src + "; " if src else "") + "fallback constant"
                        break
            out[key] = (ratio, src)
    return out


def spans(path):
    doc = fitz.open(path)
    page = doc[0]
    caps = cap_ratios(doc)
    res = []
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            for sp in ln["spans"]:
                txt = "".join(c["c"] for c in sp["chars"]).strip()
                if not txt:
                    continue
                key = sp["font"].split("+")[-1].lower()
                res.append(dict(text=txt, size=sp["size"], font=key, bbox=sp["bbox"],
                                cap=caps.get(key, (None, "unknown"))[0]))
    # script detection: a span is a sub/superscript if a span >=1.3x its size sits
    # within one larger-em horizontally and overlaps it vertically
    for s in res:
        s["script"] = False
        for t in res:
            if t is s or t["size"] < 1.3 * s["size"]:
                continue
            em = t["size"]
            sx0, sy0, sx1, sy1 = s["bbox"]; tx0, ty0, tx1, ty1 = t["bbox"]
            if sx0 <= tx1 + em and tx0 <= sx1 + em and sy0 <= ty1 and ty0 <= sy1:
                s["script"] = True
                break
    return page.rect, res, caps


def placements(pdf):
    doc = fitz.open(pdf)
    out = []
    for pno, page in enumerate(doc, 1):
        names, fx = {}, {}
        xo = page.get_xobjects()
        for xref, name, invoker, bbox in xo:
            t, fn = doc.xref_get_key(xref, "PTEX.FileName")
            if t != "null":
                names[name] = fn.strip("()").split("/")[-1]
            fx[xref] = name
        # a clip wrapper form (graphicx trim/clip) invokes the pdfTeX form: map it to the file
        for xref, name, invoker, bbox in xo:
            if name in names and invoker in fx and fx[invoker] not in names:
                names[fx[invoker]] = names[name] + " (trimmed)"
        if not names:
            continue
        stream = b"".join(doc.xref_stream(c) for c in page.get_contents()).decode("latin-1")
        # pdfTeX emits: q sx 0 0 sy 0 0 cm q 1 0 0 1 0 0 cm /Name Do Q Q
        for m in re.finditer(r"([-\d.]+) 0 0 ([-\d.]+) 0 0 cm\s*q\s*1 0 0 1 0 0 cm\s*/(\S+) Do", stream):
            a, d, nm = float(m.group(1)), float(m.group(2)), m.group(3)
            if nm in names:
                out.append((pno, names[nm], a, d))
    return out


def main():
    pdf, figdir = sys.argv[1], sys.argv[2]
    print("page\tfigure\tnatural_w_pt\tprinted_w_in\tscale\tmin_any_pt\tmin_any_capmm\tmin_any_text"
          "\tmin_main_pt\tmin_main_capmm\tmin_main_text\tsizes_pt_printed\tcap_sources")
    for pno, fn, a, d in placements(pdf):
        rect, sp, caps = spans(f"{figdir}/{fn.split(' ')[0]}")
        # a = horizontal scale factor in the cm matrix relative to the form's own
        # coordinates (the form BBox is the figure page box, in pt)
        scale = a
        pw_in = rect.width * scale / 72
        def capmm(s):
            return s["size"] * scale * (s["cap"] or 0.7) * PT_MM
        alnum = [s for s in sp if re.search(r"[A-Za-z0-9]", s["text"])]
        main = [s for s in alnum if not s["script"]]
        lo_any = min(alnum, key=capmm) if alnum else None
        lo_main = min(main, key=capmm) if main else None
        sizes = sorted({round(s["size"] * scale, 1) for s in alnum})
        srcs = ";".join(f"{k}:{v[1]}" for k, v in sorted(caps.items()))
        f = lambda s: (f"{s['size']*scale:.2f}", f"{capmm(s):.2f}", s["text"][:30]) if s else ("", "", "")
        print("\t".join([str(pno), fn, f"{rect.width:.1f}", f"{pw_in:.2f}", f"{scale:.3f}",
                         *f(lo_any), *f(lo_main), ",".join(map(str, sizes)), srcs]))


main()
