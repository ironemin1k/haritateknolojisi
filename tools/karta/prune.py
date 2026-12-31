"""Links that would have to fall like a ladder are no roads: a car sees only a hole under them. They go before the ground is shaped.
   py -3.12 tools/karta/prune.py WORK        after mend.py and narrow.py; may be run again. Race roads always stay."""
import sys, os, json, numpy as np
W = sys.argv[1]; Z = dict(np.load(W + '/roads.npz')); R = json.load(open(W + '/roads.json', encoding='utf-8')); gone = []
for r in R:
    p = Z[r['name'] + '/p']; v = np.diff(p, axis=0); g = np.abs(v[:, 1]) / np.maximum(np.hypot(v[:, 0], v[:, 2]), .1)
    if not r.get('old') and r['name'].startswith('l_') and (g > .34).sum() > 8: gone.append(r['name'])
index = {r['name']: n for n, r in enumerate(R)}; keep = [r for r in R if r['name'] not in gone]
for r in keep: r['joins'] = [None if j and j[0] in gone else j for j in r['joins']]; r['meets'] = [m for m in r['meets'] if m[1] not in gone]
if gone:
    for f in ('samples.npy',):                                                             # steps further on that have run already are kept in line
        if os.path.exists(f'{W}/{f}'):
            Q = np.load(f'{W}/{f}'); dead = np.isin(Q[:, 8], [index[n] for n in gone]); Q = Q[~dead]; new = np.full(len(R), -1.); new[[index[r['name']] for r in keep]] = np.arange(len(keep)); Q[:, 8] = new[Q[:, 8].astype(int)]; np.save(f'{W}/{f}', Q)
    for n in gone: [Z.pop(k) for k in list(Z) if k.startswith(n + '/')]
    np.savez(W + '/roads.npz', **Z); json.dump(keep, open(W + '/roads.json', 'w', encoding='utf-8'), ensure_ascii=False)
print('dropped', gone, 'left', len(keep))
