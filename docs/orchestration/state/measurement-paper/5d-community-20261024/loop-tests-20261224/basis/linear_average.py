#!/usr/bin/env python3
"""What an average over starting simulations should do if the pulls simply add. Committed 135 MeV numbers only.
Model: bias(truth T, start s) = b(T) - b(s), with b(x) the bias at truth x from today's start (FD-PRR, level B0).
Input: P/fd/receipts-prr/read/cluster/readout.json, sha256 9238f22b...; argument 1 = that file."""
import hashlib, json, sys
import numpy as np
raw = open(sys.argv[1], 'rb').read()
assert hashlib.sha256(raw).hexdigest() == '9238f22bfe29685e33c1d5bb46da3938a3ebfdc93a54575a4fe99de3a7af9ead'
t = json.loads(raw)['table']
FAMILY = {'W1': 'nuwro', 'W3': 'nuwro', 'A7_nuwro': 'nuwro', 'closure_nuwro': 'nuwro', 'W2': 'genie', 'A7_genie_mec': 'genie',
          'A7_genie_cv': 'genie', 'A7_gibuu': 'gibuu', 'stage0c_gibuu': 'gibuu', 'q3': None}
STARTS = {'today': None, 'genie': 'A7_genie_mec', 'nuwro': 'A7_nuwro'}
b = {x: np.array(t[f'B0/{x}/s991000']['b']) for x in FAMILY}
rms = lambda v: float(np.sqrt(np.mean(np.square(v))))
def run(truths, drop):
    a = {}
    for x in truths:
        use = [s for f, s in STARTS.items() if not (drop and f == FAMILY[x])]
        a[x] = np.mean([b[x] - (b[s] if s else 0) for s in use], axis=0)
    pool = lambda d: float(np.sqrt(np.mean([rms(d[x]) ** 2 for x in truths])))
    print(f"{len(truths)} truths, own family {'left out' if drop else 'kept in'}: {100*pool(b):.2f}% -> {100*pool(a):.2f}%, "
          f"gain {100*(1-pool(a)/pool(b)):.1f}%  " + ' '.join(f"{x} {100*rms(b[x]):.1f}->{100*rms(a[x]):.1f}" for x in truths))
seven = ['W1', 'W2', 'W3', 'q3', 'A7_genie_mec', 'A7_nuwro', 'A7_gibuu']
for tr in (seven, list(FAMILY)):
    for d in (True, False): run(tr, d)
print(f"at today's own start: {100*rms((b['A7_genie_mec']+b['A7_nuwro'])/3):.2f}%")
# Judged truths of test A (director, 24 December): only those that share no generator with a start.
print('no shared generator:'); run(['q3', 'A7_gibuu', 'stage0c_gibuu'], True); run(['q3', 'A7_gibuu'], True)
