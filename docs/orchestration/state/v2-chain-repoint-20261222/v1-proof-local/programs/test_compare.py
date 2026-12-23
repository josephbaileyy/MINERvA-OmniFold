"""The comparison on copies of the dry run with one planted change each. argv: W (the proof's folder)"""
import json, re, shutil, subprocess, sys, tempfile
from pathlib import Path
W = Path(sys.argv[1]); H = Path(__file__).resolve().parent
G = "S/vf-with/readout/fd_g_readout.json"
def sub(name, pat, new):
    def f(d):
        t = (d / name).read_text(); u, k = re.subn(pat, new, t, count=1); assert k == 1 and u != t, name; (d / name).write_text(u)
    return f
def bump(name):                                   # the last digit of one number
    def f(d):
        t = (d / name).read_text(); m = re.search(r'"chi2": (\d+\.\d+)', t); x = float(m[1]); y = x * (1 + 4e-16)
        assert x != y; (d / name).write_text(t[:m.start(1)] + repr(y) + t[m.end(1):])
    return f
def write(name, text="{}\n"):
    def f(d): (d / name).parent.mkdir(parents=True, exist_ok=True); (d / name).write_text(text)
    return f
def npz(d):
    import numpy as np
    q = d / "vf/block/vf_block.npz"; z = dict(np.load(q)); k = next(k for k in z if z[k].dtype.kind == "f" and z[k].size > 1); z[k] = z[k].copy(); z[k].flat[1] = np.nextafter(z[k].flat[1], np.inf); np.savez(q, **z)
SAME = "bit for bit"
CASES = [("nothing changed", lambda d: None, G, SAME), ("nothing changed", lambda d: None, "chain.json", "equal after the replacements"),
         ("a path to an original", sub("chain.json", re.escape(str(W / "dry-run/vf/block")), "/somewhere/vf/block"), "chain.json", "something else differs"),
         ("one number, last digit", bump(G), G, "numbers differ"),
         ("a number becomes text", sub(G, r'"chi2": (\d+\.\d+)', r'"chi2": "\1"'), G, "something else differs"),
         ("a whole number becomes a decimal one", sub(G, r'"ndf": (\d+)', r'"ndf": \1.0'), G, "something else differs"),
         ("a key renamed", sub(G, r'"chi2"', '"chi_2"'), G, "something else differs"),
         ("a word changed", sub(G, r"C_total", "C_totak"), G, "something else differs"),
         ("NaN for a number", sub(G, r'"chi2": (\d+\.\d+)', '"chi2": NaN'), G, "numbers differ"),
         ("one array element", npz, "vf/block/vf_block.npz", "numbers differ"),
         ("one CSV number", sub("vf/data-product/fd_data_product_vf_C_e.csv", r"(\d\.\d{5})\d", r"\g<1>0"), "vf/data-product/fd_data_product_vf_C_e.csv", "numbers differ"),
         ("a table row lost", sub("table/fd_vf_table.md", r"\| S with/g \|.*\n", ""), "table/fd_vf_table.md", "something else differs"),
         ("a control's result", sub("chain.json", r'"ok": true', '"ok": false'), "chain.json", "something else differs"),
         ("a step's exit code", sub("chain.json", r'"rc": 0', '"rc": 3'), "chain.json", "numbers differ"),
         ("a file missing", lambda d: (d / G).unlink(), None, "missing"),
         ("a file too many", write("vf/more.json"), None, "extra"),
         ("a left-out step's file is there", write("S/vf-with/readout/fd_f0b_readout.json"), None, "extra")]
bad = 0
for what, change, name, want in CASES:
    with tempfile.TemporaryDirectory(dir=W / "tmp") as t:
        d = Path(t) / "run"; shutil.copytree(W / "dry-run", d); change(d)
        r = subprocess.run([sys.executable, "-I", "-B", H / "compare_local.py", W / "layout", W / "v1/p1run/run", W / "v1/p1run/receipts/run.sha256", d, W / "dry-scratch", Path(t) / "out", W / "dry-run"], capture_output=True, text=True)
        rep = json.loads((Path(t) / "out/compare.json").read_text()) if r.returncode in (0, 1, 6) else {}
        got = (rep.get("files", {}).get(name) if name else want if rep.get(want) else "not seen")
        ok = got == want; bad += not ok
        print("ok  " if ok else "FAIL", what, "->", got, r.stderr[-300:] if not ok else "")
print(len(CASES), "cases,", bad, "failed"); sys.exit(bool(bad))
