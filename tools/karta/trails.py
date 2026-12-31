# The dirt races as they were, each seated where the land fits its rise and fall best. Run by roads.py.
import torch
H8 = ndi.gaussian_filter(h2[::4, ::4], 1.5); wet8 = (h2[::4, ::4] < 1.2) | (lid[::4, ::4] > 0); H8 = np.where(ndi.binary_dilation(wet8, iterations=3), -400, H8); T8 = torch.tensor(H8, dtype=torch.float32, device='cuda')
busy = np.zeros(H8.shape, bool)
def occupy(P, r):
    for x, z in P[::3]: i, j = int((x - X0) / 8), int((z - Z0) / 8); busy[max(0, j - r):j + r + 1, max(0, i - r):i + r + 1] = True
for n in order: occupy(roads[n]['p'][:, [0, 2]], 3 if roads[n]['kind'] != 'autocesta' else 5)
for k, v in TOWNS.items(): x, z = S[k]; r = int(v[5] * 1.3 / 8); i, j = int((x - X0) / 8), int((z - Z0) / 8); busy[max(0, j - r):j + r, max(0, i - r):i + r] = True
parts = dict(np.load(DATA + '/parts.npz')); placed = []
#        wish: middle (km) and how far it may stray, so that every corner of the map gets its race
WISH = dict(mezzo=(3.5, -6.8, 3.), costa1=(-6.5, 4.3, 3.), costa2=(3.2, 5.9, 3.), selle=(-1.7, -5.8, 2.6), sella2=(8.7, -1.9, 2.4), bianca=(7.5, 3.2, 3.), corno=(-4.6, -5.6, 2.6), torre=(1.8, .4, 2.8), vento=(8.8, -5.2, 2.6),
            tramonto=(-3.2, -3.0, 2.2), falco=(7.0, -6.6, 2.6), alba=(1.2, -5.6, 2.2), levante=(4.6, -7.2, 2.6), fosca=(-7.6, -6.2, 2.4), alta=(.8, -2.4, 2.4))
NAMES = dict(mezzo='Kameni most', costa1='Gospa', costa2='Istok', selle='Sedlo', sella2='Divlje oko', bianca='Bijela', corno='Zorina vrata', torre='Velika kula', vento='Vjetreni vrh', tramonto='Zapadni zid', falco='Sokol', alba='Zorin vrh', levante='Levantska glava', fosca='Mračna dolina', alta='Visoka polica')
Tb = None
for key, (wx, wz, stray) in WISH.items():
    P = parts[key]; Q = torch.tensor(P[::max(1, len(P) // 200)], dtype=torch.float32, device='cuda'); xy = Q[:, [0, 2]]; mid = xy.mean(0); xy = xy - mid; y = Q[:, 1]; Tb = torch.tensor(busy, device='cuda')
    gx = torch.arange(wx * 1000 - stray * 1000, wx * 1000 + stray * 1000, 60., device='cuda'); gz = torch.arange(wz * 1000 - stray * 1000, wz * 1000 + stray * 1000, 60., device='cuda'); best = None
    for a in range(96):
        t = a * 2 * np.pi / 96; R = torch.tensor([[np.cos(t), np.sin(t)], [-np.sin(t), np.cos(t)]], device='cuda', dtype=torch.float32); q = xy @ R
        for z in gz.split(14):
            X = q[None, None, :, 0] + gx[None, :, None]; Z = q[None, None, :, 1] + z[:, None, None]; i = ((X - X0) / 8).round().long(); j = ((Z - Z0) / 8).round().long(); ok = (i > 20) & (j > 20) & (i < T8.shape[1] - 20) & (j < T8.shape[0] - 20); i = i.clamp(0, T8.shape[1] - 1); j = j.clamp(0, T8.shape[0] - 1)
            v = torch.where(ok, T8[j, i], torch.tensor(-400., device='cuda')); r = v - y; m = r.median(-1).values; e = (r - m[..., None]).abs(); c = e.clamp(max=140).mean(-1) + .35 * e.clamp(max=300).max(-1).values + 900. * (v < -300).float().mean(-1) + 160. * Tb[j, i].float().mean(-1); c = c + 400. * ((m + y.min()) < 3.).float(); k = int(c.argmin())
            if best is None or float(c.flatten()[k]) < best[0]: best = (float(c.flatten()[k]), float(gx[k % len(gx)]), float(z[k // len(gx)]), a * 360 / 96, float(m.flatten()[k]))
    c, x, z, turn, lift = best; q = seat(P, x, z, turn, lift, mid.cpu().numpy()); e = even(np.c_[q[:, 0], q[:, 2], q[:, 1]], 2.)
    e[:, 2] = ndi.gaussian_filter1d(e[:, 2], 4, mode='nearest'); e[:, :2] = ndi.gaussian_filter1d(e[:, :2], 1.2, axis=0, mode='nearest'); print(f'seat {key:9s} misfit {c:5.1f} at {x:.0f} {z:.0f} turn {turn:.0f}', end='  '); add('t_' + key, 'makadam', e[:, :2], e[:, 2], old_=True, label=NAMES[key]); occupy(e[:, :2], 4)
# a way in and a way out for every one of them
trunk = [n for n in order if not n.startswith('t_') and roads[n]['kind'] != 'autocesta']
for key in WISH:
    r = roads['t_' + key]
    for tag, k in (('a', 0), ('b', -1)):
        c = r['p'][k][[0, 2]]; best = None
        for n in trunk:
            t = on(n, tuple(c)); p = roads[n]['p'][t[2]]; d = np.hypot(p[0] - c[0], p[2] - c[1]) + 4. * abs(p[1] - r['p'][k, 1])
            if any(a - 18 <= t[2] <= b + 18 for _, a, b in roads[n]['spans']): continue
            if best is None or d < best[0]: best = (d, t)
        if best and (tag == 'a' or best[0] < 2600): way(f'l_{key}_{tag}', 'makadam', [tuple(c), best[1]], NAMES[key], ends_at=(r['p'][k, 1], r['p'][k][[0, 2]] - r['p'][k + (6 if k == 0 else -6)][[0, 2]]))
