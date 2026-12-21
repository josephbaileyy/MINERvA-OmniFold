import sys, re, json, hashlib, collections
raw = open(sys.argv[1], 'rb').read()
hdr = re.compile(rb'^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n', re.M)
blocks = []; pos = 0
while True:
    m = hdr.search(raw, pos)
    if not m: break
    n = int(m.group(3)); st = m.end()
    body = raw[st:st+n]
    blocks.append((m.group(1).decode(), m.group(2).decode(), n, body, raw.count(b'\n', 0, m.start())+1))
    pos = st + n
bad = 0; recs = {}
for path, sha, n, body, ln in blocks:
    ok = None
    for cand in (body,):
        if len(cand) == n and hashlib.sha256(cand).hexdigest() == sha: ok = cand; break
    if ok is None:
        bad += 1; print('HASHFAIL', path, 'line', ln, 'printed', len(body)); continue
    if path.endswith('.json'): recs[path] = (sha, json.loads(ok))
print('file blocks', len(blocks), 'hash failures', bad, 'json records', len(recs))
tot = collections.Counter(); allchk = True
for path in sorted(recs, key=lambda p: (p.split('/')[0], int(re.search(r'task-(\d+)', p).group(1)) if 'task-' in p else -1)):
    sha, d = recs[path]
    keys = {k: d.get(k) for k in ('class', 'deploy_commit', 'producer_commit', 'pass_all', 'node', 'job', 'pass')}
    print('rec', path, sha[:8], ' '.join(f'{k}={(v[:8] if isinstance(v,str) and k.endswith("commit") else v)}' for k,v in keys.items()))
    if path.startswith('preflight'):
        continue
    kind = path.split('/')[0]
    att = d.get('attempts', {})
    secs = []
    for mbr, a in sorted(att.items()):
        good = a.get('rc') == 0 and a.get('verdict') == 'PASS' and a.get('checks') and all(a['checks'].values())
        tot[(kind, good)] += 1; secs.append(a.get('seconds') or 0)
        if not good: allchk = False; print('   BAD', mbr, a.get('rc'), a.get('verdict'), a.get('error'), {k:v for k,v in (a.get('checks') or {}).items() if not v})
    print(f'   {kind}: {len(att)} attempts, s {min(secs):.1f}-{max(secs):.1f}' if secs else '   no attempts')
    cr = d.get('c_repeat')
    if cr:
        for mbr, a in cr.get('attempts', {}).items():
            eq = all(len(set(v)) == 1 and len(v) == 2 for v in a.get('bitwise', {}).values())
            pp = all(p.get('pass') for p in a.get('products', {}).values())
            print(f'   C-REPEAT {mbr} jobs={a.get("jobs")} nodes={a.get("nodes")} bitwise_pairs={len(a.get("bitwise",{}))} equal={eq} products_pass={pp} pass={a.get("pass")}')
            if not (eq and pp and a.get('pass') and len(set(a.get('nodes', []))) == 2): allchk = False; print('   C-REPEAT BAD')
        print('   c_repeat.pass =', cr.get('pass'))
print('attempt totals', dict(tot))
print('ALL ATTEMPTS + REPEATS OK' if allchk and bad == 0 else 'NOT OK')
