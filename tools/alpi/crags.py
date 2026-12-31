"""Break the even slopes: rock benches, gullies and ribs on everything steep, untouched meadows, tracks and shores.
   py -3.12 tools/alpi/crags.py WORK      (repeatable: the smooth survey is kept beside the result)"""
import sys, time, json, numpy as np, torch
import torch.nn.functional as T
from relief_common import *
W = sys.argv[1]; t0 = time.time(); say = lambda *a: print(*a, round(time.time() - t0, 1), 's', flush=True)
F = dict(np.load(W + '/final.npz')); raw = F.get('raw', F['h']).astype(np.float32)
D = 'cuda' if torch.cuda.is_available() else 'cpu'; H = torch.from_numpy(raw).to(D)[None, None]
hh, ww = raw.shape
sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(((x - a) / (b - a)).clamp(0, 1))
gen = torch.Generator(device=D).manual_seed(4401)
def noise(wave, octaves=1, gain=.5, ridged=False, stretch=(1, 1)):
    """Smooth value noise in [-1, 1], one lattice per octave."""
    out = 0; amp = 1; tot = 0
    for _ in range(octaves):
        n = (max(4, int(hh * 2 / wave / stretch[1]) + 3), max(4, int(ww * 2 / wave / stretch[0]) + 3))
        a = T.interpolate(torch.randn((1, 1) + n, generator=gen, device=D), size=(hh, ww), mode='bicubic', align_corners=False).clamp(-2.4, 2.4) / 1.5
        out = out + amp * ((1 - 2.2 * a.abs()).clamp(-1, 1) if ridged else a); tot += amp; amp *= gain; wave /= 2.07
    return out / tot
def slope(x, r=1):
    p = T.pad(x, (r,) * 4, mode='replicate'); return torch.hypot((p[..., r:-r, 2 * r:] - p[..., r:-r, :-2 * r]) / (4 * r), (p[..., 2 * r:, r:-r] - p[..., :-2 * r, r:-r]) / (4 * r))
def soft(x, r): return T.avg_pool2d(T.pad(x, (r,) * 4, mode='replicate'), 2 * r + 1, 1)
g = soft(slope(soft(H, 2), 2), 5)
x = torch.arange(ww, device=D)[None] * 2 + X0; z = torch.arange(hh, device=D)[:, None] * 2 + Z0
road = torch.from_numpy(F['road'].astype(np.float32)).to(D)[None, None]
free = sm(9, 34, road)
out = torch.maximum(torch.maximum(RECT[0] - x, x - RECT[1]), (RECT[2] - z).expand(-1, ww)); out = torch.maximum(out.expand(hh, ww), (RECT[2] - z).expand(hh, ww))
free = free * sm(6, 70, out)[None, None] * sm(3, 30, H)
for L in json.load(open(W + '/routes.json'))['lakes']:
    d = torch.hypot(x - L['x'], z - L['z']); free = free * (1 - sm(1.9 * max(L['a'], L['b']), 1.25 * max(L['a'], L['b']), d) * sm(L['level'] + 14, L['level'] + 3, H[0, 0]))[None, None]
steep = sm(.50, .86, g) * free; say('masks')
# long folds bend the plane faces, ribs and gullies run through them
h = H + steep * (15 * noise(330, 2) + 7.5 * noise(120, 2, ridged=True) - 2)
h = h + steep * 4.2 * noise(46, 3, .55, ridged=True); say('ribs')
# benches along warped bedding, thicker on some walls than others
# each bed has its own strength, runs out sideways and is cut through by the gullies: never a staircase
for period, amount, seed in ((47., .52, 0), (17., .50, 1)):
    level = (h + .085 * x + .05 * z + 60 * noise(1100, 2) + 13 * noise(170, 2) + 4 * noise(48, 2)) / period
    bed = level.floor(); f = level - bed; tread = sm(.30, .88, f)
    fate = torch.rand(4096, generator=gen, device=D)[(bed.long() + 2048).clamp(0, 4095)]
    run = noise(300 if seed == 0 else 150, 2) + 1.5 * (fate - .62)
    keep = sm(-.15, .75, run) * sm(3.2, 1.7, g) * sm(-.95, -.2, noise(75, 2, ridged=True))
    h = h + steep * keep * amount * period * (tread - f)
# loose blocks and small outcrops where the ground is merely steep
some = sm(.34, .6, g) * (1 - steep) * free
h = h + some * 1.9 * (noise(38, 3, .55, ridged=True) - .35).clamp(min=0) * sm(-.1, .5, noise(300, 2)); say('benches')
# keep the ground at a slope a survey of 2 m can carry
for _ in range(3):
    s = slope(h); h = torch.where(s > 3.4, .5 * h + .5 * soft(h, 1), h)
h = torch.where(H > 2, torch.maximum(h, torch.full_like(h, 2.)), H)
new = h[0, 0].cpu().numpy(); F['raw'] = raw; F['h'] = new; np.savez(W + '/final.npz', **F)
say('changed', float(np.abs(new - raw).mean()), 'max', float(np.abs(new - raw).max()), 'steep share', float((steep > .5).float().mean()))
