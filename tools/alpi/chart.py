"""The walkers' map of the mountains for the HUD: relief shading, woods, rock, snow, lakes, tracks. Clear where the valley atlas takes over.
   py -3.12 tools/alpi/chart.py WORK OUT"""
import sys, json, numpy as np, cv2
from scipy import ndimage as ndi
from relief_common import *
W, OUT = sys.argv[1:3]; F = np.load(W + '/final.npz'); h = F['h'][::2, ::2].astype(np.float32); E = np.load(W + '/eco.npz'); R = json.load(open(W + '/routes.json')); S = json.load(open(OUT + '/sites.json'))
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))[..., None]
g = ndi.gaussian_filter(h, 1.2); gz, gx = np.gradient(g, 4.); n = np.dstack([-gx, np.ones_like(g), -gz]); n /= np.linalg.norm(n, axis=2, keepdims=True); light = np.clip(n @ np.array([-.52, .62, -.58]), 0, 1)[..., None]
slope = np.hypot(gx, gz); c = np.array([104, 124, 82.]) * (1 - smooth(500, 1300, h) * .15) + np.array([22, 14, 8.]) * smooth(700, 1400, h)
c = c * (1 - smooth(.15, .6, E['canopy'])) + np.array([58, 88, 62.]) * smooth(.15, .6, E['canopy']); rock = smooth(.75, 1.15, slope); c = c * (1 - rock) + np.array([146, 138, 128.]) * rock; snow = smooth(.35, .6, E['snow'] * 1.25); c = c * (1 - snow) + np.array([226, 232, 240.]) * snow
c = c * (.64 + .70 * light); lake = smooth(.49, .51, E['shore']); c = c * (1 - lake) + np.array([72, 128, 150.]) * lake; sea = smooth(.6, -.4, h); c = c * (1 - sea) + (np.array([13, 46, 62.]) + np.array([10, 43, 45.]) * np.clip(1 + np.minimum(h, 0) / 18, 0, 1)[..., None]) * sea; im = np.ascontiguousarray(np.clip(c, 0, 255).astype(np.uint8))
P = lambda pts: np.round(np.column_stack([(pts[:, 0] - X0) / 4, (pts[:, 1] - Z0) / 4]) * 16).astype(np.int32)[:, None]
f = np.fromfile(OUT + '/sites.bin', np.float32, S['fallVertices'][1] // 4, offset=S['fallVertices'][0]).reshape(-1, 7, 8); fi = [q['first'] // 36 for q in S['falls']] + [None]
row = 0
for q in S['falls']: k = q['count'] // 36 + 1; cv2.polylines(im, [P(f[row:row + k, 3][:, [0, 2]])], False, (150, 205, 225), 1, cv2.LINE_AA, 4); row += k
for col, w in (((44, 40, 30), 5), ((238, 196, 130), 2)):
    for t in R['tracks']: cv2.polylines(im, [P(np.array(t['points'])[:, [0, 2]])], False, col, w, cv2.LINE_AA, 4)
x, z = X0 + 4. * np.arange(4096), (Z0 + 4. * np.arange(2048))[:, None]; d = np.minimum(np.minimum(x - RECT[0], RECT[1] - x), z - RECT[2]); d = np.minimum(d, 1050 - z); a = (255 * (1 - np.clip(d / 170 + .08, 0, 1))).astype(np.uint8)
cv2.imwrite(OUT + '/chart.png', np.dstack([im[..., ::-1], a]), [cv2.IMWRITE_PNG_COMPRESSION, 6]); cv2.imwrite(W + '/chart_small.jpg', cv2.resize(im[..., ::-1], (2048, 1024), interpolation=cv2.INTER_AREA)); print('chart')
