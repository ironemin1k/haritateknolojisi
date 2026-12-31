"""The frame every step of the map shares. Metres, x east, z south, y up."""
import numpy as np
X0, Z0, W2, H2 = -10240., -8192., 10240, 8192          # north-west corner; vertices on the 2 m grid
AREA = 20.48 * 16.384


def grid(step):
    n, m = int(H2 * 2 / step), int(W2 * 2 / step)
    return np.meshgrid(X0 + step * np.arange(m, dtype=np.float32), Z0 + step * np.arange(n, dtype=np.float32))


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def picture(h, step, path, names=(), lines=(), scale=1.):
    from PIL import Image, ImageDraw, ImageFont
    gy, gx = np.gradient(h, step); slope = np.hypot(gx, gy); light = np.clip((.55 * gx + .5 * gy + .67) / np.sqrt(1 + gx * gx + gy * gy), 0, 1.1)[..., None]
    c = np.stack([np.interp(h, [0, 120, 500, 1000, 1500], v) for v in ([150, 128, 146, 190, 240], [156, 142, 146, 186, 240], [104, 92, 110, 172, 240])], -1)
    r = smooth(.7, 1.3, slope)[..., None]; c = c * (1 - r) + np.array([186, 181, 172]) * r
    c = c * (.25 + .95 * light); d = np.clip(-h / 60, 0, 1)[..., None]
    c = np.where((h <= 0)[..., None], np.array([92, 190, 196]) * (1 - d) ** 2 + np.array([18, 74, 112]) * (1 - (1 - d) ** 2), c)
    im = Image.fromarray(np.clip(c, 0, 255).astype(np.uint8))
    if scale != 1: im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    D = ImageDraw.Draw(im); k = scale / step; f = ImageFont.truetype('arial.ttf', max(13, im.width // 110))
    for colour, width, pts in lines: D.line([((x - X0) * k, (z - Z0) * k) for x, z in pts], fill=colour, width=width)
    for name, x, z in names:
        p = ((x - X0) * k, (z - Z0) * k); D.ellipse([p[0] - 3, p[1] - 3, p[0] + 3, p[1] + 3], fill=(200, 30, 20)); D.text((p[0] + 6, p[1] - 8), name, fill=(120, 10, 10), font=f, stroke_width=2, stroke_fill=(255, 255, 255))
    im.save(path)
