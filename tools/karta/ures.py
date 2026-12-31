# What stands beside the roads and between the houses, run by gradnja.py: palms, lamps, marker posts, arrows, town signs, dry stone walls.
GREY = (.86, .88, .90); g = np.random.default_rng(404); taken = cKDTree(np.array([(p[0], p[1]) for p in placed_])) if placed_ else None
def frond(s, base, yaw, rise, L, droop, tint):
    """A rib that arches over and hangs, with leaflets on both sides."""
    n = 7; t = np.linspace(0, 1, n); out = L * (t - .16 * t ** 3); up = rise * L * t - droop * L * t ** 2.3; d = np.array([math.cos(yaw), 0, math.sin(yaw)]); side = np.array([-math.sin(yaw), 0, math.cos(yaw)]); rib = base + d * out[:, None] + np.array([0, 1., 0]) * up[:, None]; P, N, IX = [], [], []
    for k in range(1, n):
        w = .72 * math.sin(math.pi * (.16 + .80 * t[k])) * L * .36
        for sg in (-1, 1):
            for h_ in (0., .5):
                a = rib[k - 1] + (rib[k] - rib[k - 1]) * h_; b = a + (rib[k] - rib[k - 1]) * .34; tip = a + side * sg * w + d * w * .55 - np.array([0, 1., 0]) * w * (.30 + .35 * t[k]); m = len(P); P += [a, b, tip]; q = np.cross(b - a, tip - a); q = q / max(1e-6, np.linalg.norm(q)); q = q if q[1] > 0 else -q; N += [q] * 3; IX += [m, m + 1, m + 2]
    s.add(np.array(P), np.array(N), np.zeros((len(P), 2)), IX, PAINT, tint)
def palm(x, z, H):
    y = float(ground(x, z)[0]); s = Site(x, y, z, reach=2400.); lean = g.normal(0, .035, 2) * H; k = np.linspace(0, 1, 6); s.tube(np.stack([lean[0] * k ** 1.6, -.3 + (H + .3) * k, lean[1] * k ** 1.6], 1), .19 - .05 * k + .10 * np.exp(-k * 9), LOG, 8, (1.25, 1.1, .92), cap=False); top = np.array([lean[0], H, lean[1]]); s.box(*(top - (0, .25, 0)), .26, .34, .26, LOG, (1.1, .95, .75))
    n = 34
    for i in range(n): low = i / n; frond(s, top + (0, .1, 0), i * 2.39996, .95 - 1.25 * low, g.uniform(3.2, 4.1), .55 + .35 * low, np.array((.34, .50, .20)) * g.uniform(.8, 1.2) if low < .88 else (.62, .50, .28))
    solid(x, y + H / 2, z, .22, H / 2, .22, 0.); done(s); placed_.append((x, z, .5, .5, 0.)); pads.append([x, z, .6, 0])
def promenade(key, reach, spacing, most, H):
    """Palms a few steps behind the water's edge."""
    cx, cz = S[key]; i0, j0, n = int((cx - reach - X0) / 2), int((cz - reach - Z0) / 2), int(reach); w = h[j0:j0 + n, i0:i0 + n]; d = ndi.distance_transform_edt(w > .5) * 2.; jj, ii = np.nonzero((d > 7.) & (d < 13.) & (w > 1.1) & (w < 5.)); o = np.argsort(np.hypot(ii * 2 - reach, jj * 2 - reach)); put = []
    for k in o:
        x, z = X0 + 2 * (i0 + ii[k]), Z0 + 2 * (j0 + jj[k])
        if len(put) >= most: break
        if any(math.hypot(x - a, z - b) < spacing for a, b in put) or at(AWAY, x, z, 2.)[0] < 1.6 or not free(x, z, .6, .6, 0., .6): continue
        put.append((x, z)); palm(x, z, g.uniform(*H))
    print('   palms', key, len(put))
for a in (('split', 330, 9., 46, (6.5, 10.)), ('makarska', 260, 10., 26, (6., 9.)), ('hvar', 200, 9., 18, (6., 9.)), ('bol', 200, 11., 14, (5., 8.)), ('supetar', 180, 11., 10, (5., 8.)), ('omis', 180, 11., 10, (5., 8.)), ('baska', 180, 11., 9, (5., 8.)), ('kastela', 200, 12., 10, (5., 8.)), ('dubrovnik', 300, 14., 8, (6., 9.)), ('jelsa', 160, 12., 8, (5., 7.))): promenade(*a)
say('palms', len(chunks), total)


def near_town(x, z, more=0.):
    return next((k for k, v in TOWNS.items() if math.hypot(S[k][0] - x, S[k][1] - z) < v[5] * 1.05 + more), None)
def quiet(r):
    """Samples away from junctions, bridges and tunnels."""
    n = len(D[r['name'] + '/p']); ok = np.ones(n, bool)
    for q, a, b in r['spans']: ok[max(0, a - 4):b + 5] = False
    if r['joins'][0]: ok[:12] = False
    if r['joins'][1]: ok[n - 12:] = False
    for m in r['meets']: ok[max(0, m[0] - 10):m[0] + 11] = False
    for o in R:
        for t in o['joins']:
            if t and t[0] == r['name']: ok[max(0, t[1] - 9):t[1] + 10] = False
        for m in o['meets']:
            if m[1] == r['name']: ok[max(0, m[2] - 9):m[2] + 10] = False
    return ok
weak += []                                                       # what a car can knock down: number of its box, and 1 post 2 arrows 3 board 4 lamp 5 dry wall 6 parapet
def frail(kind, x, y, z, a, b, c, yaw): solid(x, y, z, a, b, c, yaw); weak.append([len(boxes) - 1, kind])
lamps_ = posts_ = arrows = 0
for r in R:
    kind = KIND[r['kind']]
    if kind == 5: continue
    p, side, v, hw, bank = frame_(r); ok = quiet(r); n = len(p); bend = D[r['name'] + '/k']
    for a in range(0, n, 60):
        o = p[a]; s = Site(*o, reach=900.); lit = Site(*o, reach=2200.)
        for k in range(a, min(n, a + 60)):
            town = near_town(p[k, 0], p[k, 2]); turn = -math.atan2(v[k, 1], v[k, 0])
            if town and k % 14 == 0 and ok[k] and kind < 5:                             # a lamp on every seventh wall in the towns
                sg = 1 if (k // 14) % 2 else -1; q = p[k] + side[k] * sg * (hw[k] + .85); y = float(ground(q[0], q[2])[0]) - o[1]; f = q - o; inn = -side[k] * sg; lit.tube([(f[0], y - .2, f[2]), (f[0], y + 4.6, f[2]), (f[0] + inn[0] * .5, y + 5.05, f[2] + inn[2] * .5), (f[0] + inn[0] * 1.1, y + 5.1, f[2] + inn[2] * 1.1)], [.075, .05, .04, .035], PAINT, 6, (.16, .18, .18)); lit.box(f[0] + inn[0] * 1.1, y + 4.98, f[2] + inn[2] * 1.1, .24, .06, .13, GLASS, (1.9, 1.9, 1.9), turn=math.atan2(-inn[2], inn[0])); frail(4, q[0], y + o[1] + 2.5, q[2], .10, 2.6, .10, turn); lamps_ += 1; lights.append([round(float(q[0] + inn[0] * 1.1), 2), round(float(y + o[1] + 4.9), 2), round(float(q[2] + inn[2] * 1.1), 2)]); pads.append([q[0], q[2], .5, 0])
            elif not town and ok[k] and k % 12 == 0 and kind >= 1:                      # white posts with a black band and a reflector
                for sg in (-1, 1):
                    q = p[k] + side[k] * sg * (hw[k] + (.75 if kind > 1 else 1.0)); f = q - o; y = float(ground(q[0], q[2])[0]) - o[1]; s.box(f[0], y + .42, f[2], .055, .50, .045, PAINT, (1.75, 1.75, 1.7), turn=turn); s.box(f[0], y + .74, f[2], .060, .10, .050, PAINT, (.05, .05, .05), turn=turn); s.box(f[0], y + .74, f[2], .064, .045, .026, PAINT, (1.6, .18, .10) if sg > 0 else (1.7, 1.7, 1.6), turn=turn); frail(1, q[0], y + o[1] + .42, q[2], .075, .52, .065, turn); posts_ += 1
            if ok[k] and kind in (2, 3, 4) and abs(bend[k]) > 1 / 52 and k % 5 == 0 and not town:  # red arrows on the outside of the tight bends
                sg = 1 if bend[k] < 0 else -1; q = p[k] + side[k] * sg * (hw[k] + 1.75); y = float(ground(q[0], q[2])[0])
                if abs(y - p[k, 1]) > 1.6: continue
                f = q - o; y -= o[1]; face = -side[k] * sg; e = np.array([-face[2], 0, face[0]]); c = f * (1, 0, 1) + face * .06 + np.array([0, y + 1.18, 0]); s.box(f[0], y + .75, f[2], .035, .95, .035, PAINT, GREY); w_ = .36; up = np.array([0, 1., 0]); s.add(np.array([c - e * w_ - up * w_, c + e * w_ - up * w_, c + e * w_ + up * w_, c - e * w_ + up * w_]), face, np.zeros((4, 2)), [0, 1, 2, 0, 2, 3], PAINT, (1.65, 1.65, 1.6)); c = c + face * .012
                for z_ in (-.17, .10):                                                   # the points follow the road round the bend, whichever way one comes
                    d_ = 1. ; A = [c + e * (z_ - .10) * d_ - up * .28, c + e * (z_ + .04) * d_ - up * .28, c + e * (z_ + .20) * d_, c + e * (z_ + .06) * d_, c + e * (z_ + .04) * d_ + up * .28, c + e * (z_ - .10) * d_ + up * .28]; s.add(np.array(A), face, np.zeros((6, 2)), [0, 1, 2, 0, 2, 3, 3, 2, 4, 3, 4, 5], PAINT, (1.35, .10, .08))
                frail(2, q[0], y + o[1] + .95, q[2], .40, .80, .08, math.atan2(face[0], face[2])); arrows += 1
        done(s); done(lit)
say('posts', posts_, 'lamps', lamps_, 'arrows', arrows, total)

# ---- the yellow boards where a town begins
from PIL import Image, ImageDraw, ImageFont
NAMES = [v[0] for v in TOWNS.values()] + ['Plitvička jezera', 'Biokovo', 'Velebit', 'Sveti Jure', 'Zlatni rat', 'Srđ', 'Hvarski most', 'Paški most', 'Vidova gora', 'Mosor', 'Cetina', 'Zavižan']
def cell_(name): k = NAMES.index(name); return (k % 3) / 3., (k // 3) * .0625, 1 / 3., .0625
def sheet(size=1024):
    """Town names in black on yellow, and the flag in the strip below them."""
    im = Image.new('RGB', (size * 2, size * 2), (240, 190, 0)); d = ImageDraw.Draw(im); font = lambda z: ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', z); W_ = size * 2 / 3; H_ = size * 2 * .0625
    for k, text in enumerate(NAMES):
        x, y = k % 3 * W_, k // 3 * H_; z = 84; d.rounded_rectangle((x + 9, y + 7, x + W_ - 9, y + H_ - 7), 18, outline=(18, 18, 18), width=6)
        while d.textlength(text, font(z)) > W_ - 70: z -= 2
        d.text((x + W_ / 2, y + H_ / 2 - 3), text, (16, 16, 16), font(z), 'mm')
    x, y, w, q = 0, 1568, 720, 34
    for k, col in enumerate(((205, 20, 24), (242, 241, 238), (18, 42, 120))): d.rectangle((x, y + k * 160, x + w - 1, y + k * 160 + 159), col)
    sx, sy = x + w // 2 - q * 5 // 2, y + 150
    for r_ in range(5):
        for c in range(5):
            if r_ == 4 and c in (0, 4): continue
            d.rectangle((sx + c * q, sy + r_ * q, sx + c * q + q - 1, sy + r_ * q + q - 1), (205, 20, 24) if (r_ + c) % 2 == 0 else (242, 241, 238))
    return np.asarray(im.resize((size, size), Image.LANCZOS), np.float32) / 255
def board(name, x, y, z, yaw, wide=1.5):
    """Read by someone who looks along -z of its frame."""
    s = Site(x, y, z, yaw, reach=700.); u0, v0, du, dv = cell_(name); high = wide * .375; lo = 1.9
    for sg in (-1, 1): s.tube([(sg * wide * .32, -.4, 0), (sg * wide * .32, lo + high, 0)], .035, PAINT, 6, GREY)
    s.add(np.array([(-wide / 2, lo, .05), (wide / 2, lo, .05), (wide / 2, lo + high, .05), (-wide / 2, lo + high, .05)]), (0, 0, 1), np.array([(u0, v0 + dv), (u0 + du, v0 + dv), (u0 + du, v0), (u0, v0)]), [0, 1, 2, 0, 2, 3], SIGN, (1.05, 1.05, 1.05)); s.box(0, lo + high / 2, .02, wide / 2, high / 2, .012, PAINT, GREY); done(s)
signs_ = 0
for r in R:
    if KIND[r['kind']] in (0, 5): continue
    p, side, v, hw, bank = frame_(r); ok = quiet(r); inside_ = np.array([near_town(q[0], q[2], 24.) or '' for q in p[::4]])
    for k in range(1, len(inside_)):
        for a, b, way in ((k - 1, k, 1), (k, k - 1, -1)):                              # who comes this way enters here
            if inside_[b] and inside_[b] != inside_[a]:
                m = next((q for q in range(b * 4, b * 4 - way * 30, -way) if 0 <= q < len(p) and ok[q]), None)
                if m is None: continue
                q = p[m] + side[m] * way * (hw[m] + 1.9); y = float(ground(q[0], q[2])[0])
                if abs(y - p[m, 1]) > 2.4 or min(at(AWAY, q[0], q[2], 2.)) < .8: continue
                d_ = v[m] * way; board(TOWNS[inside_[b]][0], q[0], y, q[2], math.atan2(-d_[0], -d_[1])); signs_ += 1; pads.append([q[0], q[2], 1.2, 0]); frail(3, q[0], y + 1.25, q[2], .78, 1.30, .10, math.atan2(-d_[0], -d_[1]))
say('boards', signs_)

# ---- suhozid: dry walls between the fields and over the bare back of Pag
CROP = np.load(W + '/eco.npz')['crop'] if os.path.exists(W + '/eco.npz') and 'crop' in np.load(W + '/eco.npz').files else None
OWN = np.load(W + '/land4.npz')['owner']; import compose, polja as fields; REG = [r[0] for r in compose.REGIONS]
def suhozid(P, tall=.82, thick=.32):
    """A wall of loose stones along a line of points, broken where a road, a house or water comes near."""
    P = np.asarray(P, float); y = ground(P[:, 0], P[:, 1]); ok = (at(AWAY, P[:, 0], P[:, 1], 2.) > 2.4) & (y > 1.6)
    if taken is not None: ok &= taken.query(P)[0] > 9.
    for q_ in YARDS: dx_, dz_, ca_, sa_ = P[:, 0] - q_['x'], P[:, 1] - q_['z'], math.cos(q_['yaw']), math.sin(q_['yaw']); ok &= (np.abs(ca_ * dx_ - sa_ * dz_) > q_['a'] + 2.) | (np.abs(sa_ * dx_ + ca_ * dz_) > q_['c'] + 2.)
    lab, k = ndi.label(ok); made = 0
    for c in range(1, k + 1):
        q = np.flatnonzero(lab == c)
        for a in range(0, len(q) - 2, 24):
            i = q[a:a + 25]
            if len(i) < 3: continue
            o = np.array([P[i[0], 0], y[i[0]], P[i[0], 1]]); s = Site(*o, reach=620.); L = np.stack([P[i, 0], y[i], P[i, 1]], 1) - o; t = np.gradient(L, axis=0); w = np.stack([-t[:, 2], 0 * t[:, 0], t[:, 0]], 1); w /= np.maximum(np.linalg.norm(w, axis=1), 1e-6)[:, None]; hi_ = tall * (1 + .16 * np.sin(i * 1.7) + .10 * np.sin(i * .61)); top = np.stack([0 * hi_, hi_, 0 * hi_], 1); foot = np.array([0, -.35, 0])
            strip(s, L + w * thick + foot, L + w * thick * .68 + top, DRY, WARM); strip(s, L - w * thick * .68 + top, L - w * thick + foot, DRY, WARM); strip(s, L + w * thick * .68 + top, L - w * thick * .68 + top, DRY, WHITE); done(s); made += len(i)
            for m in range(0, len(i) - 1, 2):
                e = min(len(i) - 1, m + 2); c_ = (L[m] + L[e]) / 2 + o; dx, dz = L[e, 0] - L[m, 0], L[e, 2] - L[m, 2]; solid(c_[0], c_[1] + tall * .4, c_[2], math.hypot(dx, dz) / 2, tall * .55, thick, -math.atan2(dz, dx)); weak.append([len(boxes) - 1, 5])
    return made
length = 0
if CROP is not None:
    for j in range(int(-20000 / 34), int(20000 / 34)):                                 # between the strips of the islands and the coast; the big poljes stay open
        u = np.arange(-14000, 14000, 3.); vv = j * 34.; x, z = fields.COS * u - fields.SIN * vv, fields.SIN * u + fields.COS * vv; m = (x > X0 + 20) & (x < X0 + 2 * W2 - 20) & (z > Z0 + 20) & (z < Z0 + 2 * H2 - 20)
        if not m.any(): continue
        x, z = x[m], z[m]; up, dn = (CROP[np.clip(((z + sg * fields.COS * 6 - Z0) / 4).astype(int), 0, CROP.shape[0] - 1), np.clip(((x - sg * fields.SIN * 6 - X0) / 4).astype(int), 0, CROP.shape[1] - 1)] for sg in (-1, 1)); own_ = OWN[((z - Z0) / 4).astype(int), ((x - X0) / 4).astype(int)]; on = ((up > 0) | (dn > 0)) & np.isin(own_, [REG.index(k) for k in ('hvar', 'brac', 'split', 'omis', 'biokovo', 'dubrovnik', 'zagora')]) & (at(AWAY, x, z, 2.) < 59); lab, k = ndi.label(ndi.binary_opening(on, iterations=4))
        for c in range(1, k + 1): q = np.flatnonzero(lab == c); length += suhozid(np.column_stack([x[q], z[q]])) * 3
    say('walls between fields', length, 'm', total)
PAG = REG.index('pag'); near_road = cKDTree(Q[:, [0, 2]]); walls_ = 0
for turn, gap in ((.62, 150.), (.62 + math.pi / 2, 260.)):
    c_, s_ = math.cos(turn), math.sin(turn)
    for vv in np.arange(-12000, 12000, gap):
        u = np.arange(-14000, 14000, 3.); wob = 9 * np.sin(u * .011 + vv) + 4 * np.sin(u * .037 + vv * 2); x, z = c_ * u - s_ * (vv + wob), s_ * u + c_ * (vv + wob); m = (x > X0 + 20) & (x < X0 + 2 * W2 - 20) & (z > Z0 + 20) & (z < Z0 + 2 * H2 - 20)
        if not m.any(): continue
        x, z = x[m], z[m]; i, j = ((x - X0) / 4).astype(int), ((z - Z0) / 4).astype(int); on = (OWN[j, i] == PAG) & (SLOPE[j, i] < .55) & (h[j * 2, i * 2] > 3); on[on] = near_road.query(np.column_stack([x[on], z[on]]))[0] < 420; lab, k = ndi.label(ndi.binary_opening(on, iterations=6))
        for c in range(1, k + 1): q = np.flatnonzero(lab == c); walls_ += suhozid(np.column_stack([x[q], z[q]]), .95, .36) * 3
say('walls of Pag', walls_, 'm', total)
# people look at the water where a town has a quay or a promenade
for key, v in TOWNS.items():
    cx, cz = S[key]; n = 0; g_ = np.random.default_rng(len(key) * 17)
    for _ in range(2500):
        if n >= 26: break
        t, r = g_.uniform(0, 6.283), v[5] * math.sqrt(g_.random()) * 1.2; x, z = cx + r * math.cos(t), cz + r * math.sin(t); y = float(ground(x, z)[0])
        if not 1.1 < y < 3.6 or at(AWAY, x, z, 2.)[0] < 1.4 or not free(x, z, .4, .4, 0., .6): continue
        q = np.linspace(0, 6.283, 16, endpoint=False); w = [a for a in q if ground(x + 7 * math.cos(a), z + 7 * math.sin(a))[0] < -.2]
        if not w or float(np.hypot(*np.gradient(np.array([[ground(x + a, z + b)[0] for a in (-1, 1)] for b in (-1, 1)])))[0, 0]) > .5: continue
        a = float(np.arctan2(np.mean(np.sin(w)), np.mean(np.cos(w)))); spots_.append([6, round(x, 2), round(y, 2), round(z, 2), round(math.atan2(-math.sin(a), math.cos(a)), 3)]); n += 1
