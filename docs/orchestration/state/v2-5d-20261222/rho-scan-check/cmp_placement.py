"""Compare ens-build's placement.tsv and its 50-digit values (run.txt) with limitation-resolver's own values. Usage: cmp_placement.py mine.npz alt.npz placement.tsv run.txt"""
import csv, re, sys
import numpy as np
m, a = np.load(sys.argv[1]), np.load(sys.argv[2])
R = list(csv.DictReader(open(sys.argv[3]), delimiter='\t'))
names = sorted({r['placement'] for r in R}); print('placements:', names, 'rows:', len(R))
def own(pl, f): return m[f] if pl == 'declared' else a[f + ('Ref.7' if 'X_pub' in pl else 'ours')]
for pl in names:
    for f in 'BC':
        for cut, j in (('1e-15', 0), ('1e-10', 4)):
            r = [x for x in R if (x['placement'], x['family'], x['cutoff']) == (pl, f, cut)]; g = lambda c: np.array([float(x[c]) for x in r]); y = own(pl, f)
            assert len(r) == 1001 and np.allclose(g('rho'), np.arange(1001) / 1000) and (g('shape_valid') == 1).all()
            e = abs(g('T_s') / y[:, j] - 1)
            print(f"{pl:<14}{f} {cut}: ranks differ {(g('r_s') != y[:, j + 1]).sum()}, sides of the bar differ {((g('p_s') < .05) != (y[:, j + 2] < .05)).sum()}, T_s differs at most {e[:991].max():.1e} up to rho 0.990, {e.max():.1e} overall")
pat = re.compile(r'^\s+(declared|both at X_pub|both at E_R)\s+([BC]) rho ([\d.]+): 50 digits ([\d.]+) \(r (\d+)\).*(CONFIRMED)?$', re.M)
d = [(p, f, float(t), abs(own(p, f)[round(1000 * float(t)), 0] / float(v) - 1)) for p, f, t, v, n, _ in pat.findall(open(sys.argv[4]).read())]
print('50-digit points:', len(d), '| own values against them: worst for rho < 0.99', f"{max(x[3] for x in d if x[2] < .99):.1e}", '| the largest four:', [(p, f, t, f'{e:.1e}') for p, f, t, e in sorted(d, key=lambda x: -x[3])[:4]])
