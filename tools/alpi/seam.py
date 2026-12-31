"""Let the mountains meet the edge of the driving valley without steps: a band outside the border settles between both.
   py -3.12 tools/alpi/seam.py WORK     after crags.py and links.py"""
import sys, json, numpy as np, torch
from scipy import ndimage as ndi
from relief_common import *
W = sys.argv[1]; F = dict(np.load(W + '/final.npz')); h = F['h'].astype(np.float32).copy(); S = W + '/survey/'; Q = json.load(open(S + 'solids.json')); old = np.fromfile(S + 'ground.f32', np.float32).reshape(Q['h'], Q['w']); band = 44.
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
ways = [np.array(t['points'])[:, [0, 2]] for t in json.load(open(W + '/routes.json'))['tracks']]; ways = np.concatenate(ways)
def settle(i0, i1, j0, j1, axis):
    q = (slice(j0, j1), slice(i0, i1)); x, z = np.meshgrid(X0 + 2. * np.arange(i0, i1), Z0 + 2. * np.arange(j0, j1)); H = h[q]
    inside = (x >= RECT[0]) & (x <= RECT[1]) & (z >= RECT[2]); G = ndi.map_coordinates(old, [(z - Q['z0']) / 4, (x - Q['x0']) / 4], order=1, mode='nearest'); H = np.where(inside, G, H)
    e = np.maximum(np.maximum(RECT[0] - x, x - RECT[1]), RECT[2] - z); fixed = torch.from_numpy(inside | (e > band) | (H < 3)).cuda(); base = torch.from_numpy(H.astype(np.float32)).cuda(); u = base.clone()
    for _ in range(3500):
        p = torch.nn.functional.pad(u[None, None], (1, 1, 1, 1), mode='replicate')[0, 0]; u = torch.where(fixed, base, .25 * (p[1:-1, :-2] + p[1:-1, 2:] + p[:-2, 1:-1] + p[2:, 1:-1]))
    u = u.cpu().numpy(); gz, gx = np.gradient(H, 2.); steep = (np.hypot(gx, gz) > .72) & (e > -8) & (e < 22) & (H > 6)
    near = np.zeros_like(steep); w = ways[(ways[:, 0] > x[0, 0]) & (ways[:, 0] < x[0, -1]) & (ways[:, 1] > z[0, 0]) & (ways[:, 1] < z[-1, 0])]
    near[((w[:, 1] - z[0, 0]) / 2).astype(int), ((w[:, 0] - x[0, 0]) / 2).astype(int)] = True
    k = np.maximum(ndi.gaussian_filter(ndi.binary_dilation(steep, iterations=9).astype(np.float32), 5), smooth(26, 10, ndi.distance_transform_edt(~near) * 2)) if near.any() else ndi.gaussian_filter(ndi.binary_dilation(steep, iterations=9).astype(np.float32), 5)
    k = np.clip(k * 1.3, 0, 1); new = np.where(inside | (e > band), H, H + (u - H) * k); move = np.abs(new - H)[~inside]; h[q] = new; print('band', axis, 'moved', round(float(move.max()), 1), 'm at most,', round(float((move > .5).mean()), 3), 'of it')
ix = lambda x: int(round((x - X0) / 2)); iz = lambda z: int(round((z - Z0) / 2)); south = iz(170.)
settle(ix(RECT[0]) - 40, ix(RECT[1]) + 40, iz(RECT[2]) - 40, iz(RECT[2]) + 12, 'north')
settle(ix(RECT[0]) - 40, ix(RECT[0]) + 12, iz(RECT[2]) + 1, south, 'west'); settle(ix(RECT[1]) - 12, ix(RECT[1]) + 40, iz(RECT[2]) + 1, south, 'east')
# Turf is round. Only rock keeps a crease that a 2 m survey would draw as a sharp corner.
moved = h.copy()
for _ in range(7):
    p = np.pad(h, 1, mode='edge'); mean = .25 * (p[1:-1, :-2] + p[1:-1, 2:] + p[:-2, 1:-1] + p[2:, 1:-1]); gx = .25 * (p[1:-1, 2:] - p[1:-1, :-2]); gz = .25 * (p[2:, 1:-1] - p[:-2, 1:-1])
    d = h - mean; lim = .10 + 1.6 * smooth(.85, 1.5, np.hypot(gx, gz)); h = np.where(h > 3, h - .6 * (d - np.clip(d, -lim, lim)), h)
print('rounded', round(float(np.abs(h - moved).mean()), 3), 'm on average,', round(float(np.abs(h - moved).max()), 1), 'm at most')
F['h'] = h; np.savez(W + '/final.npz', **F)
