import numpy as np
X0, Z0 = -8192., -6794.          # north-west corner of the mountain survey
RECT = (-1600., 3400., -2790.)   # the driving survey keeps its own surface

def linked(road, W):
    """Distance to a track on the 2 m grid, the tracks inside the driving valley included."""
    import json
    road = np.array(road, np.float32); r = 6; R = json.load(open(W + '/routes.json')); inside = lambda p: (p[:, 0] > RECT[0]) & (p[:, 0] < RECT[1]) & (p[:, 2] > RECT[2])
    road[int((RECT[2] - Z0) / 2) + 1:, int((RECT[0] - X0) / 2) + 1:int((RECT[1] - X0) / 2)] = 99.
    ways = [np.array(l['points']) for l in R.get('links', [])] + [np.array(t['points']) for t in R['tracks']]
    for p in ways[:len(R.get('links', []))] + [p[inside(p)] for p in ways[len(R.get('links', [])):] if inside(p).sum() > 1]:
        p = p[:, [0, 2]]; d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; s = np.arange(0, d[-1], 1.)
        for x, z in np.c_[np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])]:
            i, j = int((x - X0) / 2), int((z - Z0) / 2); q = (slice(j - r, j + r + 1), slice(i - r, i + r + 1))
            gx, gz = X0 + 2. * np.arange(i - r, i + r + 1), (Z0 + 2. * np.arange(j - r, j + r + 1))[:, None]; road[q] = np.minimum(road[q], np.hypot(gx - x, gz - z))
    return road
