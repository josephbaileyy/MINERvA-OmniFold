"""Runs in MINERvA's three public lists of data files against the runs of our 1,818 files (s.out of potread-20261214)."""
import re, sys
OUT, GH = sys.argv[1:]
ours = {}
for l in open(OUT):
    f = l.rstrip('\n').split('\t')
    if len(f) >= 8 and re.fullmatch('1[A-P]', f[0]): ours.setdefault(f[0], []).append(int(re.search(r'run0*(\d+)_', f[1])[1]))
print('ours', sum(map(len, ours.values())), 'files,', len({r for v in ours.values() for r in v}), 'runs')
for name, pat in (('CCQENu', 'CCQENu/make_hists/playlists/remote/CCQENu_minervame%s_DATA_Inextinguishable_merged.txt'),
                  ('CCQENuNeutron', 'CCQENuNeutron/ana/include/playlists/CCQENu_minervame%s_DATA_Inextinguishable_merged.txt'),
                  ('NuETKI', 'NuETKI/playlists/MAD_data_minervame%s.txt')):
    total = 0
    for p in sorted(ours):
        got = [int(m[1]) for m in re.finditer(r'run0*(\d+)(?:_Playlist)?\.root', open(f'{GH}/{pat % p}').read())]
        total += len(got)
        print(name, p, 'listed', len(got), 'ours', len(ours[p]), 'only listed', sorted(set(got) - set(ours[p])), 'only ours', sorted(set(ours[p]) - set(got)))
    print(name, 'sum', total)
