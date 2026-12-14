"""Power test: run verify_hash_bindings.main() unchanged, with every 64-hex string in the package's JSON files flipped
in memory (last hex digit), through a patched json.load. No tracked file is written. Reports the MISMATCH paths whose
`from` is a package file, against the tracked paths the package pins (from the unflipped collect())."""
import sys, os, io, re, json, glob, contextlib, importlib.util
root, pkg = sys.argv[1], sys.argv[2]
spec = importlib.util.spec_from_file_location('v', os.path.join(root, 'docs/orchestration/verify_hash_bindings.py'))
v = importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
HEX = re.compile(r'[0-9a-f]{64}')
def flip(o):
    if isinstance(o, dict): return {k: flip(x) for k, x in o.items()}
    if isinstance(o, list): return [flip(x) for x in o]
    if isinstance(o, str) and HEX.fullmatch(o): return o[:-1] + ('0' if o[-1] != '0' else '1')
    return o
real = json.load
def patched(fp, *a, **k):
    d = real(fp, *a, **k)
    rel = os.path.relpath(os.path.abspath(fp.name), root)
    return flip(d) if rel.startswith(pkg + '/') else d
# expected: tracked paths the package pins, unflipped
tr = v.tracked_paths(root); want = set()
for f in glob.glob(os.path.join(root, pkg, '**/*.json'), recursive=True):
    out = []; v.collect(real(open(f)), os.path.relpath(f, root), out, [], [])
    for p, h, s in out:
        lp = v.localize(p, root)
        if lp is not None and os.path.relpath(lp, root) in tr: want.add(os.path.relpath(lp, root))
v.json.load = patched
sys.argv = ['verify_hash_bindings.py', '--root', root]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    try: rc = v.main()
    except SystemExit as e: rc = e.code
txt = buf.getvalue()
got = set(m.group(1) for m in re.finditer(r'\nMISMATCH (\S+)\n  want \S+\n  got  \S+\n  from (\S+)', txt) if m.group(2).startswith(pkg + '/'))
other = [m.group(1) for m in re.finditer(r'\nMISMATCH (\S+)\n  want \S+\n  got  \S+\n  from (\S+)', txt) if not m.group(2).startswith(pkg + '/')]
print(f"rc={rc} pinned_tracked={len(want)} mismatch_from_package={len(got)} missed={len(want - got)} extra={len(got - want)} mismatch_from_elsewhere={len(other)}")
for p in sorted(want - got): print('  MISSED', p)
