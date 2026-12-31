# Falling water, run by gradnja.py: Plitvice from lake to lake, Veliki slap, and the river that leaves them.
FV = np.dtype([('p', '<f4', 3), ('t', '<f4', 3), ('n', '<f4', 2)]); fv, fi, falls, mist_, reach_ = [], [], [], [], []; nv = ni = 0
def water(P, y, wide, name):
    """A band of water along a line: height, half width. Steep parts are drawn as strands, flat ones as a brook."""
    global nv, ni
    P = np.asarray(P, float); n = len(P); d = np.gradient(P, axis=0); d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]; nrm = np.column_stack([-d[:, 1], d[:, 0]]); st = np.clip(-np.gradient(y, 2.), 0, 6); run = np.r_[0, np.cumsum(np.hypot(2., np.diff(y)))]; f = np.linspace(-1, 1, 7); X_ = P[:, None] + nrm[:, None] * (f[None, :, None] * wide[:, None, None]); Yw = np.broadcast_to(y[:, None], (n, 7)).copy(); g_ = ground(X_[..., 0].ravel(), X_[..., 1].ravel()).reshape(n, 7); Yw = np.where(st[:, None] > .5, np.maximum(Yw, g_ + .12), Yw)
    v = np.zeros(n * 7, FV); v['p'] = np.stack([X_[..., 0], Yw, X_[..., 1]], -1).reshape(-1, 3); v['t'] = np.stack([np.broadcast_to(f, (n, 7)), np.broadcast_to(run[:, None], (n, 7)), np.broadcast_to(np.minimum(st, 3.)[:, None], (n, 7))], -1).reshape(-1, 3); v['n'] = np.stack([np.zeros((n, 7)), np.broadcast_to(wide[:, None], (n, 7))], -1).reshape(-1, 2)
    q = (np.arange(n - 1)[:, None] * 7 + np.arange(6)[None]).ravel(); i = np.stack([q, q + 1, q + 7, q + 1, q + 8, q + 7], 1).ravel(); fv.append(v); fi.append(i + nv); lo, hi_ = v['p'].min(0), v['p'].max(0); c = (lo + hi_) / 2; falls.append(dict(first=ni, count=len(i), centre=c.tolist(), radius=float(np.linalg.norm(hi_ - lo) / 2))); nv += len(v); ni += len(i); reach_.append(np.column_stack([P, y, wide]))
    foot = [k for k in range(3, n - 1) if st[k - 3:k].max() > .9 and st[k] < .6]; last = -99
    for k in foot:
        if k - last > 4:
            for u in np.linspace(-.8, .8, max(2, int(wide[k] / 1.4))): mist_.append([P[k, 0] + nrm[k, 0] * u * wide[k], y[k] + .6, P[k, 1] + nrm[k, 1] * u * wide[k], float(np.clip(wide[k] * .7, 1.6, 4.5))])
            last = k
from skimage.graph import route_through_array
def flow(a, b, w0, w1, name, stop=None):
    """The way of the water between two points, always down."""
    m = 60; x0, x1, z0, z1 = min(a[0], b[0]) - m, max(a[0], b[0]) + m, min(a[1], b[1]) - m, max(a[1], b[1]) + m; i0, i1, j0, j1 = int((x0 - X0) / 4), int((x1 - X0) / 4), max(0, int((z0 - Z0) / 4)), int((z1 - Z0) / 4); c = hs[j0:j1, i0:i1]; c0 = ndi.minimum_filter(c, 9); cost = 1 + .8 * np.clip(c - c0, 0, 12) + 30 * (at(AWAY, X0 + 4. * np.repeat(np.arange(i0, i1)[None], j1 - j0, 0).ravel(), Z0 + 4. * np.repeat(np.arange(j0, j1)[:, None], i1 - i0, 1).ravel(), 2.).reshape(c.shape) < 4)
    cl = lambda p: (int(np.clip((p[1] - Z0) / 4 - j0, 0, c.shape[0] - 1)), int(np.clip((p[0] - X0) / 4 - i0, 0, c.shape[1] - 1))); r = np.array(route_through_array(cost, cl(a), cl(b), fully_connected=True, geometric=True)[0]); P = np.column_stack([X0 + 4. * (r[:, 1] + i0), Z0 + 4. * (r[:, 0] + j0)]).astype(float); P[0], P[-1] = a, b
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; q = np.linspace(0, d[-1], max(8, int(d[-1] / 2) + 1)); P = np.column_stack([np.interp(q, d, P[:, k]) for k in (0, 1)]); P = ndi.gaussian_filter1d(P, 2.4, axis=0, mode='nearest'); y = np.minimum.accumulate(ndi.gaussian_filter1d(ground(*P.T), .8)) + .12; w = np.linspace(w0, w1, len(P)) * (1 + .25 * np.sin(np.arange(len(P)) * .21)); water(P, y, w, name); return P, y
L_ = [l for l in LAKES if l['z'] < -4000]; L_.sort(key=lambda l: -l['level'])
def edge_of(l, towards):
    """Where the water of a lake leaves in the direction of the next."""
    q = np.s_[max(0, int((l['z'] - l['b'] - 40 - Z0) / 4)):int((l['z'] + l['b'] + 40 - Z0) / 4), int((l['x'] - l['a'] - 40 - X0) / 4):int((l['x'] + l['a'] + 40 - X0) / 4)]; j, i = np.nonzero(h[::2, ::2][q] < l['level'] - .3); X_, Z_ = X0 + 4. * (i + q[1].start), Z0 + 4. * (j + q[0].start); k = np.argmin(np.hypot(X_ - towards[0], Z_ - towards[1])); return float(X_[k]), float(Z_[k])
for a, b in zip(L_, L_[1:]):
    p = edge_of(a, (b['x'], b['z'])); q = edge_of(b, p)
    for sh_ in (-9., 0., 9.):                                                         # three arms over each barrier
        t = np.array([q[0] - p[0], q[1] - p[1]]); t = t / max(1e-6, np.hypot(*t)); o = np.array([-t[1], t[0]]) * sh_
        if math.hypot(q[0] - p[0], q[1] - p[1]) > 14: flow((p[0] + o[0], p[1] + o[1]), (q[0] + o[0], q[1] + o[1]), 2.2, 3.4, a['name'])
print('  falls', len(falls), [(l['name'].encode('ascii', 'replace').decode(), l['level']) for l in L_])
for P_, y_, w_, n_ in DAM_WATER: water(P_, y_, w_, n_)                                # over the spillway of the dam and on down the valley
fallV = np.concatenate(fv) if fv else np.zeros(0, FV); fallI = np.concatenate(fi).astype(np.uint32) if fi else np.zeros(0, np.uint32); mist_ += [[x_, y_ + .02 * k_, z_, -(r_ + .037 * k_)] for x_, y_, z_, r_ in smoke for k_ in range(16)]      # smoke: a size below nothing, see fall.wgsl
mist = np.array(mist_, np.float32).reshape(-1, 4); reaches = np.concatenate(reach_).astype(np.float32) if reach_ else np.zeros((0, 4), np.float32)
