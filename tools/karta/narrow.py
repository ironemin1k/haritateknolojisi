"""Two legs of a hairpin that climb past each other leave no room between them for a wall as wide as a cell of the land.
There the road draws in, as the real one on Biokovo does; two cars still pass. Race roads are left as they are.
   py -3.12 tools/karta/narrow.py WORK        after mend.py, before earth.py; may be run again"""
import sys, json, numpy as np
from scipy.spatial import cKDTree
W = sys.argv[1]; Z = dict(np.load(W + '/roads.npz')); R = json.load(open(W + '/roads.json', encoding='utf-8'))
P = np.concatenate([Z[r['name'] + '/p'] for r in R]); who = np.concatenate([np.full(len(Z[r['name'] + '/p']), n) for n, r in enumerate(R)]); at = np.concatenate([np.arange(len(Z[r['name'] + '/p'])) for r in R]); tree = cKDTree(P[:, [0, 2]])
air = np.concatenate([np.isin(np.arange(len(Z[r['name'] + '/p'])), np.concatenate([np.arange(b, c + 1) for _, b, c in r['spans']] + [np.zeros(0, int)])) for r in R]); done = {}
for n, r in enumerate(R):
    if r.get('old') or r['kind'] in ('autocesta', 'magistrala') or r['name'].startswith(('t_', 'l_', 'v_')): continue
    p, hw = Z[r['name'] + '/p'], Z[r['name'] + '/hw'].astype(float); most = np.full(len(p), 99.)
    for i, near in enumerate(tree.query_ball_point(p[:, [0, 2]], 12.)):
        q = np.array(near); q = q[~air[q] & (who[q] == n) & (np.abs(at[q] - i) > 20) & (np.abs(P[q, 1] - p[i, 1]) > 8.)]
        if len(q): most[i] = np.hypot(P[q, 0] - p[i, 0], P[q, 2] - p[i, 2]).min() / 2 - 2.75
    for s in (1, -1):                                                                      # a taper of one in thirty to either side
        run = 99.
        for i in range(len(p))[::s]: run = min(run + 2 / 30., most[i]); most[i] = run
    new = np.minimum(hw, np.maximum(most, 2.9))
    if (new < hw - .01).any(): done[r['name']] = (int((new < hw - .01).sum()) * 2, round(float(new.min()), 2)); Z[r['name'] + '/hw'] = new.astype(Z[r['name'] + '/hw'].dtype)
np.savez(W + '/roads.npz', **Z); print('drawn in, metres and least half width:', done)
