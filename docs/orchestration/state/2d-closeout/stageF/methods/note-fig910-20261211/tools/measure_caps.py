"""The printed capital heights of one figure PDF at its printed width, by rewrite-helper's measure_fig_text.py (copied
beside this file from ~/rh-sync/revtex-test-20261211/, sha256 50cdc814...; its REVTeX test build of 2026-12-11). Its
spans() and cap-height method are used unchanged: cap height (mm) = size * scale * capHeight/unitsPerEm * 25.4/72, with
scale = printed width / natural width, and a span counted as a sub- or superscript when a span at least 1.3 times its
size sits beside it. Exit 0 only if every main (non-script) span is at least the limit.

usage: python3 -I measure_caps.py <measure_fig_text.py> <figure.pdf> <printed width in> [limit mm, default 2.0]
"""
import re
import sys

src = open(sys.argv[1]).read()
assert src.rstrip().endswith("main()"), "measure_fig_text.py no longer ends with its main() call"
g = {"__name__": "measure_fig_text"}
exec(compile(src.rstrip()[:-len("main()")], sys.argv[1], "exec"), g)
rect, sp, caps = g["spans"](sys.argv[2])
w_in = float(sys.argv[3])
lim = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0
scale = w_in * 72 / rect.width


def capmm(s):
    return s["size"] * scale * (s["cap"] or 0.7) * g["PT_MM"]


alnum = [s for s in sp if re.search(r"[A-Za-z0-9]", s["text"])]
main = [s for s in alnum if not s["script"]]
lo_any, lo_main = min(alnum, key=capmm), min(main, key=capmm)
print(f"natural {rect.width / 72:.3f} in, printed {w_in:.2f} in, scale {scale:.4f}; spans {len(alnum)} ({len(main)} main)")
print(f"min any  {capmm(lo_any):.3f} mm  {lo_any['size'] * scale:.2f} pt  {lo_any['font']}  {lo_any['text'][:30]!r}")
print(f"min main {capmm(lo_main):.3f} mm  {lo_main['size'] * scale:.2f} pt  {lo_main['font']}  {lo_main['text'][:30]!r}")
for k, v in sorted(caps.items()):
    print("  cap", k, v)
under = sorted({(round(capmm(s), 3), s["text"][:20], s["font"], s["script"]) for s in alnum if capmm(s) < lim})
print(f"spans under {lim} mm (mm, text, font, script): {len(under)}")
for u in under:
    print("   ", u)
ok = capmm(lo_main) >= lim
print("CAPS-MAIN ::", "PASS" if ok else "FAIL", f"{capmm(lo_main):.3f} mm at {w_in:.2f} in")
sys.exit(0 if ok else 1)
