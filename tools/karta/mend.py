"""After the planner: take out its needless loops, bring the ends of roads together, carry one road over another where they cross.
   py -3.12 tools/karta/mend.py WORK        roads.* -> roads.* (the planner's own stay as roads0.*)"""
import sys, os, json, shutil, numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame import *
W = sys.argv[1]
for f in ('npz', 'json'):
    if not os.path.exists(W + f'/roads0.{f}'): shutil.copy(W + f'/roads.{f}', W + f'/roads0.{f}')
Z = np.load(W + '/roads0.npz'); R = {r['name']: r for r in json.load(open(W + '/roads0.json', encoding='utf-8'))}
for n, r in R.items(): r.update(p=Z[n + '/p'].copy(), hw=Z[n + '/hw'].copy(), bank=Z[n + '/bank'].copy(), k=Z[n + '/k'].copy(), spans=[list(s) for s in r['spans']], touched=False)
smoother = lambda t: t * t * (3 - 2 * t)


def even(p, hw, step=2.):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, [0, 2]], axis=0).T))]; q = np.linspace(0, d[-1], max(2, int(round(d[-1] / step)) + 1)); return np.column_stack([np.interp(q, d, p[:, k]) for k in range(3)]), np.interp(q, d, hw), d
def rebuild(n, parts, spans):
    """Join pieces of road, each with its own spans in old samples, into one of even step."""
    r = R[n]; p = np.concatenate([a for a, _ in parts]); hw = np.concatenate([b for _, b in parts]); keep = np.r_[True, np.hypot(*np.diff(p[:, [0, 2]], axis=0).T) > .4]; at = np.cumsum(keep) - 1; q, w, d = even(p[keep], hw[keep]); r['p'], r['hw'] = q, w; r['touched'] = True
    r['spans'] = [[a, max(2, int(round(d[at[b]] / 2.))), min(len(q) - 3, int(round(d[at[c]] / 2.)))] for a, b, c in spans]
def bridge_curve(pa, va, pb, vb, L):
    t = np.linspace(0, 1, 60)[:, None]; return (2 * t ** 3 - 3 * t ** 2 + 1) * pa + (t ** 3 - 2 * t ** 2 + t) * va * L + (-2 * t ** 3 + 3 * t ** 2) * pb + (t ** 3 - t ** 2) * vb * L
def round_(n, i, wide=46, soft=5.5):
    """No corner tighter than a car can turn."""
    r = R[n]; q, w = r['p'], r['hw']; lo, hi = max(1, i - wide), min(len(q) - 1, i + wide); m = np.arange(lo, hi)
    for _ in range(3): fade = smoother(np.clip((wide - np.abs(m - i)) / 18., 0, 1))[:, None]; g = ndi.gaussian_filter1d(q[lo - 1:hi + 1][:, [0, 2]], soft, axis=0, mode='nearest')[1:-1]; q[m[:, None], [0, 2]] = q[m][:, [0, 2]] * (1 - fade) + g * fade
    rebuild(n, [(q, w)], r['spans'])
def splice(n, a, b, lead=22, bend=1.1, taper=60):
    """Leave out samples a to b, which come back to the same place, and lay a clean curve instead."""
    r = R[n]; p, hw = r['p'], r['hw']; a0, b0 = a - lead // 2, b + lead // 2; va, vb = (p[a0] - p[a0 - 4])[[0, 2]], (p[b0 + 4] - p[b0])[[0, 2]]; va, vb = va / np.hypot(*va), vb / np.hypot(*vb); A, B = p[a0], p[b0]; c = bridge_curve(A[[0, 2]], va, B[[0, 2]], vb, max(12., np.hypot(*(B - A)[[0, 2]]) * bend)); y = np.linspace(A[1], B[1], len(c)); mid = np.column_stack([c[:, 0], y, c[:, 1]])
    head, tail = p[:a0].copy(), p[b0 + 1:].copy(); sp = [[k, s, e] for k, s, e in r['spans'] if e < a0] + [[k, s - (b0 + 1) + a0 + len(mid), e - (b0 + 1) + a0 + len(mid)] for k, s, e in r['spans'] if s > b0]
    rebuild(n, [(head, hw[:a0]), (mid, np.linspace(hw[a0], hw[b0], len(mid))), (tail, hw[b0 + 1:])], sp)
    round_(n, a0 + len(mid) // 2)
    # spread the step over a longer run
    q = r['p']; i = a0 + len(mid) // 4; m = np.arange(max(0, i - taper), min(len(q), i + taper)); line = np.interp(m, [m[0], m[-1]], [q[m[0], 1], q[m[-1], 1]]); w = np.sin(np.pi * (m - m[0]) / (m[-1] - m[0])) ** .5; q[m, 1] = q[m, 1] * (1 - w) + w * ndi.gaussian_filter1d(.35 * q[m, 1] + .65 * line, 6, mode='nearest')
def cut_start(n, a): r = R[n]; r['p'], r['hw'] = r['p'][a:], r['hw'][a:]; r['spans'] = [[k, s - a, e - a] for k, s, e in r['spans'] if s > a + 2]; r['touched'] = True
def close(n, p2, lo=0, hi=None): q = R[n]['p'][lo:hi]; return lo + int(np.argmin(np.hypot(q[:, 0] - p2[0], q[:, 2] - p2[2])))
def crossing(n, a, b, w=40):
    """Where a road comes back over itself, near samples a and b."""
    p = R[n]['p']; A, B = np.arange(max(0, a - w), a + w), np.arange(b - w, min(len(p), b + w)); d = np.hypot(p[A][:, None, 0] - p[B][None, :, 0], p[A][:, None, 2] - p[B][None, :, 2]); i, j = np.unravel_index(np.argmin(d), d.shape); return int(A[i]), int(B[j])


# ---- loops that lead nowhere
a, b = crossing('kanjon', 1986, 2934); splice('kanjon', a, b)
a, b = crossing('plitvice', 1709, 1826); tail = R['plitvice']['p'][a:1765][::-1].copy(); w = R['plitvice']['hw'][a:1765][::-1].copy(); j = R['jezera']; rebuild('jezera', [(j['p'], j['hw']), (tail[2:], np.full(len(tail) - 2, j['hw'][-1]))], j['spans']); splice('plitvice', a, b, 30, 1.5); j = R['jezera']; q = R['plitvice']['p']; e = j['p'][-1]; i = close('plitvice', e); add = np.linspace(e, q[i], max(2, int(np.hypot(*(q[i] - e)[[0, 2]]) / 2)))[1:]; rebuild('jezera', [(j['p'], j['hw']), (add, np.full(len(add), j['hw'][-1]))], j['spans']); round_('jezera', 3132, 60, 8.); round_('jezera', 3132, 60, 6.)
a, b = crossing('brac', 4081, 4443); head = R['brac']['p'][a:4266].copy(); v = R['vidova']; rebuild('vidova', [(head, np.full(len(head), v['hw'][0])), (v['p'][2:], v['hw'][2:])], [[k, s + len(head) - 2, e + len(head) - 2] for k, s, e in v['spans']]); splice('brac', a, b)
a, b = crossing('d8a', 3513, 3646); splice('d8a', a, b, 30); i = min(range(30, 90), key=lambda k: np.hypot(*(R['d8a']['p'][close('d8a', R['karlobag']['p'][k])] - R['karlobag']['p'][k])[[0, 2]])); cut_start('karlobag', i)
cut_start('pag_j', 134); cut_start('biokovo', 192)                                       # both had crossed the road they come from
r = R['zupa']; r['p'], r['hw'] = r['p'][:4017], r['hw'][:4017]; r['spans'] = [s for s in r['spans'] if s[2] < 4010]; r['touched'] = True
for a, b in ((2671 - 192, 2739 - 192),): a, b = crossing('biokovo', a, b, 30); splice('biokovo', a, b, 26, 1.7, 130)
LAND = np.load(W + '/land2.npy', mmap_mode='r')
def spans_again(n, lo, hi):
    """Where a changed stretch stands clear of the land or dives under it."""
    r = R[n]; p = r['p']; hi = min(hi, len(p) - 3); m = np.arange(max(2, lo), hi); y = LAND[np.clip(((p[m, 2] - Z0) / 2).astype(int), 0, LAND.shape[0] - 1), np.clip(((p[m, 0] - X0) / 2).astype(int), 0, LAND.shape[1] - 1)]; gap = p[m, 1] - np.where(y <= 0, -3, y); keep = [s for s in r['spans'] if s[2] < lo or s[1] > hi]; big = r['kind'] in ('autocesta', 'magistrala')
    for kind, on, least in (('bridge', (gap > (8. if big else 11.)) | (y <= 0), 8), ('tunnel', -gap > (15. if big else 24.), 20)):
        e = np.flatnonzero(np.diff(np.r_[0, ndi.binary_closing(np.pad(on, 8), iterations=8)[8:-8].astype(int), 0]))
        for a, b in zip(e[::2], e[1::2]):
            if b - a >= least: keep.append([kind, int(max(lo, m[0] + a - 3)), int(min(hi, m[0] + b + 2))])
    r['spans'] = sorted(keep, key=lambda s: s[1])
# the canyon road stays by the river, far below the new bridge
p = R['kanjon']['p']; m = np.arange(14, 262); p[m, 1] = np.interp(m, [14, 40, 250, 262], [p[14, 1], 6.4, 7.2, p[262, 1]]); spans_again('kanjon', 30, 262)
# the motorway runs on in one sweep where the planner had bolted two halves together
A, B = R['a1a'], R['a1b']; i, j = 4004 - 95, 95; va, vb = (A['p'][i] - A['p'][i - 6])[[0, 2]], (B['p'][j + 6] - B['p'][j])[[0, 2]]; va, vb = va / np.hypot(*va), vb / np.hypot(*vb); c = bridge_curve(A['p'][i][[0, 2]], va, B['p'][j][[0, 2]], vb, np.hypot(*(B['p'][j] - A['p'][i])[[0, 2]]) * 1.05); y = np.linspace(A['p'][i, 1], B['p'][j, 1], len(c)); head = np.column_stack([c[:, 0], y, c[:, 1]])
sp = [[k, s, e] for k, s, e in B['spans'] if e > j]; rebuild('a1b', [(head, np.full(len(head), 10.75)), (B['p'][j + 1:], B['hw'][j + 1:])], [[k, max(2, s - j - 1 + len(head)), e - j - 1 + len(head)] for k, s, e in sp]); a1 = R['a1a']; a1['p'], a1['hw'] = a1['p'][:i + 1], a1['hw'][:i + 1]; a1['spans'] = [[k, s, min(e, i - 3)] for k, s, e in a1['spans'] if s < i - 8]; a1['touched'] = True; spans_again('a1b', 2, 110)
names = list(R)


def frame(p): v = np.gradient(p[:, [0, 2]], axis=0); return v / np.maximum(np.hypot(*v.T), 1e-6)[:, None]
def ends():
    """Where a road runs into another both lie in one plane, and the slope before it takes up the difference."""
    out = []
    for n in sorted(names, key=lambda n: n.startswith('t_')):                        # the links bend to the race roads, not the other way
        r = R[n]
        for e in (0, 1):
            p = r['p'] if e == 0 else r['p'][::-1]; best = None
            meant = r['joins'][0 if e == 0 else 1]; meant = meant[0] if meant else None                         # what the planner had in mind comes before what merely lies near
            for o in names:
                if o == n: continue
                q = R[o]['p']; d = np.hypot(q[:, 0] - p[0, 0], q[:, 2] - p[0, 2]); i = int(np.argmin(d))
                if d[i] < R[o]['hw'][i] + 7. and abs(q[i, 1] - p[0, 1]) < 12. and (best is None or d[i] - 9. * (o == meant) < best[2]): best = (o, i, float(d[i]) - 9. * (o == meant))
            r.setdefault('joins2', [None, None])[e] = None if best is None else [best[0], best[1]]
            if best is None: continue
            o = best[0]
            if n.startswith('t_') and o.startswith('l_'): continue
            if (o, n) in {(x[1], x[0]) for x in out} and np.hypot(*(R[o]['p'][best[1]] - p[0])[[0, 2]]) < 3 and best[1] in (0, len(R[o]['p']) - 1): continue      # two ends: the first one gave way
            q, T = R[o]['p'], cKDTree(R[o]['p'][:, [0, 2]]); k = np.arange(min(len(p), 90)); d, i = T.query(p[k][:, [0, 2]]); run = int(np.argmax(np.r_[d > R[o]['hw'][i] + r['hw'][0] + 2.5, True])); run = max(3, run); goal = q[i[:min(run, len(i))], 1]; off = goal - p[:len(goal), 1]; m = min(len(p) - 1, len(goal) + int(max(45, abs(off[-1]) * 20))); d_ = np.zeros(len(p)); d_[:len(goal)] = off; t = np.linspace(0, 1, m - len(goal)); d_[len(goal):m] = off[-1] * (1 - smoother(t)); y = p[:, 1] + d_
            if e == 0: r['p'][:, 1] = y
            else: r['p'][:, 1] = y[::-1]
            if abs(off).max() > .02: out.append((n, o, round(float(off[np.argmax(np.abs(off))]), 2)))
    return out
moved = ends(); print('ends moved', [m for m in moved if abs(m[2]) > .8])


def crossings():
    P = np.concatenate([R[n]['p'] for n in names]); who = np.concatenate([np.full(len(R[n]['p']), k) for k, n in enumerate(names)]); idx = np.concatenate([np.arange(len(R[n]['p'])) for n in names]); V = np.concatenate([frame(R[n]['p']) for n in names]); T = cKDTree(P[:, [0, 2]]); found = []
    HW = np.concatenate([R[n]['hw'] for n in names]); pair = T.query_pairs(9., output_type='ndarray'); d_ = np.hypot(*(P[pair[:, 0]] - P[pair[:, 1]])[:, [0, 2]].T); same = who[pair[:, 0]] == who[pair[:, 1]]; far_ = np.abs(idx[pair[:, 0]] - idx[pair[:, 1]]); gap_ = np.abs(P[pair[:, 0], 1] - P[pair[:, 1], 1]); pair = pair[(~same | (far_ > 30)) & ((d_ < 1.9) | (d_ < HW[pair[:, 0]] + HW[pair[:, 1]] + .6) & (gap_ > 5.5))]
    for a, b in pair:
        found.append((who[a], idx[a], who[b], idx[b], np.hypot(*(P[a] - P[b])[[0, 2]]), abs(V[a, 0] * V[b, 1] - V[a, 1] * V[b, 0])))
    found.sort(key=lambda f: f[4]); out = []
    for f in found:
        if not any(f[0] == g[0] and f[2] == g[2] and abs(f[1] - g[1]) < 25 and abs(f[3] - g[3]) < 25 or f[0] == g[2] and f[2] == g[0] and abs(f[1] - g[3]) < 25 and abs(f[3] - g[1]) < 25 for g in out): out.append(f)
    return out
def kind_at(n, i): return next((a for a, b, c in R[n]['spans'] if b <= i <= c), None)
LEVEL = []
for f in crossings():
    a, i, b, j = names[f[0]], int(f[1]), names[f[2]], int(f[3]); ra, rb = R[a], R[b]
    if min(i, len(ra['p']) - 1 - i) < 24 or min(j, len(rb['p']) - 1 - j) < 24: continue                                                                 # a junction
    if ra['p'][i, 1] < rb['p'][j, 1]: a, i, b, j, ra, rb = b, j, a, i, rb, ra
    if b == 'most': a, i, b, j, ra, rb = b, j, a, i, rb, ra                            # the high bridge of Omiš keeps its height, whatever goes under it
    gap = ra['p'][i, 1] - rb['p'][j, 1]; ka, kb = kind_at(a, i), kind_at(b, j)
    if kb == 'tunnel' and gap > 7.: continue
    level = any(m[1] == b and abs(m[0] - i) < 40 for m in ra['meets']) or any(m[1] == a and abs(m[0] - j) < 40 for m in rb['meets'])
    if level and gap < 1.5 and a != 'most':
        y = .5 * (ra['p'][i, 1] + rb['p'][j, 1])
        for r, k in ((ra, i), (rb, j)): m = np.arange(max(0, k - 40), min(len(r['p']), k + 41)); r['p'][m, 1] += (y - r['p'][k, 1]) * smoother(1 - np.abs(m - k) / 41.)
        for r, k in ((ra, i), (rb, j)):                                                # nothing is roofed or bridged where two roads cross on the level
            new = []
            for q in r['spans']:
                if q[2] < k - 14 or q[1] > k + 14: new.append(q); continue
                if k - 14 - q[1] > 12: new.append([q[0], q[1], k - 14])
                if q[2] - (k + 14) > 12: new.append([q[0], k + 14, q[2]])
            r['spans'] = new
        LEVEL.append((a, i, b, j)); continue
    need = max(0., (6.4 if kb != 'tunnel' else 8.) - gap)
    if need > 0:                                                                       # the newer road gives way, up or down
        up = (not ra['old'] or rb['old']) and a != 'most'; r, k, s = (ra, i, need) if up else (rb, j, -need); n_ = int(max(38, need * (15 if a != 'most' else 26))); m = np.arange(max(0, k - n_), min(len(r['p']), k + n_ + 1)); r['p'][m, 1] += s * smoother(np.clip((1 - np.abs(m - k) / n_) * 1.25, 0, 1))
    half = int(min(24, ((rb['hw'][j] + 3.4) / max(.3, f[5]) + 5.) / 2)); lo, hi = max(2, i - half), min(len(ra['p']) - 3, i + half); keep = []
    if gap > 5.5:                                                                      # side by side on a slope: the upper one stands on its bridge as long as they overlap
        q = rb['p'][max(0, j - 60):j + 61]; m = np.arange(max(2, i - 60), min(len(ra['p']) - 3, i + 61)); d, k_ = cKDTree(q[:, [0, 2]]).query(ra['p'][m][:, [0, 2]]); on = m[(d < ra['hw'][i] + rb['hw'][j] + 2.2) & (ra['p'][m, 1] - q[k_, 1] > 3.)]
        if len(on): lo, hi = max(2, min(lo, int(on[0]) - 2)), min(len(ra['p']) - 3, max(hi, int(on[-1]) + 2))
    for s in ra['spans']:
        if s[0] == 'bridge' and s[1] <= hi + 6 and s[2] >= lo - 6: lo, hi = min(lo, s[1]), max(hi, s[2])
        elif s[0] == 'tunnel' and s[1] <= hi and s[2] >= lo: keep.append([s[0], s[1], lo - 2] if i - s[1] > s[2] - i else [s[0], hi + 2, s[2]])      # its mouth draws back
        else: keep.append(s)
    ra['spans'] = sorted(keep + [['bridge', lo, hi]], key=lambda s: s[1]); print('  over', a, i * 2, 'under', b, j * 2, 'gap', round(gap, 1), 'raised', round(need, 1))

for n in names:                                                                          # a tunnel begins well clear of the junction before it
    r = R[n]; last = len(r['p']) - 1; new = []
    for q in r['spans']:
        if q[0] == 'tunnel' and r['joins2'][0]: q[1] = max(q[1], 17)
        if q[0] == 'tunnel' and r['joins2'][1]: q[2] = min(q[2], last - 17)
        if q[2] - q[1] > 5: new.append(q)
    r['spans'] = new
for n in names:
    r = R[n]
    if r['touched'] or len(r['k']) != len(r['p']):
        v = np.unwrap(np.arctan2(*frame(r['p']).T[::-1])); r['k'] = ndi.gaussian_filter1d(np.gradient(v) / 2., 3., mode='nearest'); r['bank'] = np.clip(-r['k'] * {'autocesta': 9., 'magistrala': 2.6}.get(r['kind'], 1.3), -.062, .062)
near = {n: cKDTree(R[n]['p'][:, [0, 2]]) for n in names}
json.dump([dict(name=n, kind=R[n]['kind'], label=R[n]['label'], old=R[n]['old'], spans=R[n]['spans'], joins=R[n].get('joins2', [None, None]), meets=[[i, b, j] for a, i, b, j in LEVEL if a == n]) for n in names], open(W + '/roads.json', 'w', encoding='utf-8'), ensure_ascii=False)
np.savez(W + '/roads.npz', **{f'{n}/{k}': R[n][k] for n in names for k in ('p', 'hw', 'k', 'bank')})
steep = {n: round(float(np.abs(np.gradient(ndi.gaussian_filter1d(R[n]['p'][:, 1], 3), 2.)).max()), 3) for n in names}; print('steepest', {n: s for n, s in steep.items() if s > .15 and not n.startswith(('t_', 'l_', 'v_'))})
print('roads', len(names), round(sum(2 * len(R[n]['p']) for n in names) / 1000, 1), 'km', sum(s[0] == 'bridge' for n in names for s in R[n]['spans']), 'bridges', 'level', LEVEL)
