// One Dalmatian house, never quite like the next: squared limestone or limewashed render, a low roof of faded barrel tiles
// or stone slabs, odd-sized windows in stone frames with their shutters as they were left, and whatever people have put out.
import { Vector3 } from 'three/webgpu';
import { MAT } from './mesher.js';
import {enamel,shops} from './insegne.js';
import { rng } from '../core/math.js';
import { offRoad } from '../road/path.js';
import { groundHeight } from './land.js';
import { BLOOMS, GREEN, pick, tone, leaves, pot, laundry, standing } from './clutter.js';

const GLASS = [0.03, 0.04, 0.05];
// sawn limestone, a shade lighter than the walls it is set in
const FRAMES = [[0.63, 0.6, 0.51], [0.6, 0.56, 0.46], [0.66, 0.62, 0.52], [0.57, 0.54, 0.46]];
// škure: mostly dark green, some brown, a few faded blue or grey
const SHUTTERS = [[0.028, 0.085, 0.045], [0.035, 0.09, 0.045], [0.045, 0.12, 0.07], [0.04, 0.1, 0.075], [0.11, 0.055, 0.028], [0.16, 0.1, 0.055], [0.13, 0.19, 0.23], [0.09, 0.14, 0.19], [0.25, 0.26, 0.24], [0.17, 0.2, 0.15]];
const IRON = [0.035, 0.032, 0.03];
const WIRE = [0.2, 0.18, 0.15];
const STONE = [0.5, 0.47, 0.39];
const LIME = MAT.limestone;
// the few houses that are rendered: lime white, cream, pale ochre, a warm grey
const RENDER = [[0.7, 0.68, 0.61], [0.67, 0.62, 0.51], [0.67, 0.62, 0.51], [0.63, 0.55, 0.4], [0.6, 0.57, 0.5]];

/** Keep window identity stable as the camera moves or the house takes damage. */
function pane(m, x, y, z, w, h) {
  const b=m.matrix.elements;
  const q = Math.sin(x * 12.9898 + y * 78.233 + w * 37.7 + h * 11.3 + b[12]*.371 + b[14]*.728) * 43758.5453;
  const v = -100 - 4 * Math.floor((q - Math.floor(q)) * 640);
  m.plate(x, y, z, w, h, GLASS, MAT.glass).lastUVs([[-1, v], [1, v], [1, v + 1], [-1, v + 1]]);
}

/** One leaf of a louvred shutter, its face on z + d / 2. */
function leaf(m, x, y, z, w, h, d, c) {
  const a = x - w / 2, b = x + w / 2, f = z + d / 2, g = z - d / 2, k = tone(c, 0.8);
  m.plate(x, y, f, w, h, c, MAT.shutter).lastUVs([[0, 0], [1, 0], [1, h], [0, h]]);
  m.face([[b, y, g], [a, y, g], [a, y + h, g], [b, y + h, g]], c, MAT.shutter).lastUVs([[0, 0], [1, 0], [1, h], [0, h]]);
  m.face([[b, y, f], [b, y, g], [b, y + h, g], [b, y + h, f]], k, MAT.paint);
  m.face([[a, y, g], [a, y, f], [a, y + h, f], [a, y + h, g]], k, MAT.paint);
  m.face([[a, y + h, f], [b, y + h, f], [b, y + h, g], [a, y + h, g]], k, MAT.paint);
}

/** Jambs and lintel of one stone each, standing proud of the wall so that the glass sits back between them. */
export function surround(m, x, y, w, h, c, t = 0.15, out = 0.085) {
  const a = x - w / 2, b = x + w / 2, g = y + h, top = g + t * 1.15, k = MAT.dressed;
  const quad = (p, q, r, s, c1) => m.face([p, q, r, s], c1, k);
  const jamb = tone(c, 0.94);
  quad([a - t, y, out], [a, y, out], [a, g, out], [a - t, g, out], jamb);
  quad([b, y, out], [b + t, y, out], [b + t, g, out], [b, g, out], jamb);
  quad([a - t, g, out], [b + t, g, out], [b + t, top, out], [a - t, top, out], c);
  quad([a, y, out], [a, y, 0], [a, g, 0], [a, g, out], jamb);
  quad([b, y, 0], [b, y, out], [b, g, out], [b, g, 0], jamb);
  quad([a, g, 0], [b, g, 0], [b, g, out], [a, g, out], jamb);
  quad([a - t, y, 0], [a - t, y, out], [a - t, top, out], [a - t, top, 0], jamb);
  quad([b + t, y, out], [b + t, y, 0], [b + t, top, 0], [b + t, top, out], jamb);
  quad([a - t, top, out], [b + t, top, out], [b + t, top, 0], [a - t, top, 0], c);
}

/** One stretch of wall. The returns at its ends carry on the courses of the walls round the corner, so the long and short stones meet. */
export function walling(m, x, y, z, w, h, d, c, mat, half, depth, flank, shift = depth) {
  const first = m.count;
  m.facade(half, flank).box(x, y, z, w, h, d, c, mat, { bottom: true }).facade(0);
  if (mat !== LIME) return;
  const span = 64 * (2 * Math.round(depth * 16) + 1 - flank);
  for (const side of [1, -1]) {
    const corner = Math.abs(x + (side * w) / 2 - side * half) < 0.02, at = first + (side > 0 ? 8 : 12);
    for (let i = at; i < at + 4; i++) {
      m.uvs[i * 2] -= side * shift;
      m.meta[i * 2 + 1] = m.top + (corner ? span : 0);
    }
  }
}

/** A round-headed stone doorway: jambs in blocks, voussoirs, a keystone, and plank leaves set back inside. */
export function archway(m, rand, x, w, spring, stone, leafs, band = 0.24, out = 0.12) {
  const r = w / 2, R = r + band, n = 9, k = MAT.dressed;
  for (const s of [-1, 1]) for (let i = 0; i < 4; i++) {
    const wide = band + (i % 2 ? 0 : 0.13);
    m.slab(x + s * (r + wide / 2), (spring * i) / 4, out / 2, wide, spring / 4 - 0.008, out, tone(stone, 0.88 + rand() * 0.2), k);
  }
  const at = (a, q, z) => [x + Math.cos(a) * q, spring + Math.sin(a) * q, z];
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI, b = ((i + 1) / n) * Math.PI - 0.012, key = i === (n - 1) / 2, o = key ? out + 0.035 : out, q = key ? R + 0.07 : R, c = tone(stone, 0.88 + rand() * 0.22);
    m.face([at(a, r, o), at(a, q, o), at(b, q, o), at(b, r, o)], c, k);
    m.face([at(a, r, 0), at(a, r, o), at(b, r, o), at(b, r, 0)], c, k);
    m.face([at(a, q, o), at(a, q, 0), at(b, q, 0), at(b, q, o)], c, k);
  }
  const top = Array.from({ length: 9 }, (_, i) => at((i / 8) * Math.PI, r, 0.02));
  m.face(top, tone(leafs, 0.8), MAT.wood);
  for (const s of [-1, 1]) {
    const c = x + s * r * 0.5;
    m.plate(c, 0, 0.02, r - 0.012, spring, leafs, MAT.wood);
    for (const y of [0.32, spring - 0.3]) m.slab(c + s * r * 0.08, y, 0.03, r * 0.8, 0.055, 0.02, IRON, MAT.metal);
  }
  m.slab(x, spring - 0.03, 0.03, w, 0.06, 0.03, tone(leafs, 0.6), MAT.wood);
  m.lathe(x + 0.09, 0.055, [[0.012, 1.02], [0.03, 1.05], [0.012, 1.08]], 6, [0.46, 0.27, 0.075], MAT.metal);
}

/** A quad turned to look the way it is asked to. */
function facing_(m, q, n, c, mat) {
  const [a, b, d] = q, u = b.map((v, i) => v - a[i]), v = d.map((p, i) => p - a[i]);
  const k = (u[1] * v[2] - u[2] * v[1]) * n[0] + (u[2] * v[0] - u[0] * v[2]) * n[1] + (u[0] * v[1] - u[1] * v[0]) * n[2];
  m.face(k < 0 ? [...q].reverse() : q, c, mat);
}

/** Balatura: a stone stair up the flank of the house to a door on the first floor, with a solid parapet and room under the landing. */
function balatura(m, s, w, d, rise, wall, frame, leafs) {
  const first = m.count, W = 1.12, n = Math.round(rise / 0.19), going = Math.min(0.27, (d - 1.75) / n), z0 = d / 2 - 0.12;
  const z1 = z0 - going * n, z2 = z1 - 1.3, X = s * (w / 2 + W), I = s * (w / 2 + W - 0.2), at = s * w / 2, low = -1.5, rail = 0.88;
  const p = (x, y, z) => [x, y, z], out = [s, 0, 0], inn = [-s, 0, 0], up = [0, 1, 0], stone = tone(frame, 0.94);
  facing_(m, [p(X, low, z0), p(X, rail, z0), p(X, rise + rail, z1), p(X, rise + rail, z2), p(X, low, z2)], out, wall, LIME);
  facing_(m, [p(I, 0, z0), p(I, rail, z0), p(I, rise + rail, z1), p(I, rise + rail, z2), p(I, rise - 0.2, z2), p(I, rise - 0.2, z1)], inn, wall, LIME);
  facing_(m, [p(X, low, z0), p(X, rail, z0), p(I, rail, z0), p(I, low, z0)], [0, 0, 1], wall, LIME);
  facing_(m, [p(X, low, z2), p(X, rise + rail, z2), p(at, rise + rail, z2), p(at, low, z2)], [0, 0, -1], wall, LIME);
  facing_(m, [p(X, rise, z2 + 0.2), p(X, rise + rail, z2 + 0.2), p(at, rise + rail, z2 + 0.2), p(at, rise, z2 + 0.2)], [0, 0, 1], wall, LIME);
  // coping on the slope, the landing and the return
  const cap = (a, ya, b, yb) => {
    const l = X + s * 0.04, r = I - s * 0.04, t = 0.07;
    facing_(m, [p(l, ya + t, a), p(l, yb + t, b), p(r, yb + t, b), p(r, ya + t, a)], up, stone, MAT.dressed);
    facing_(m, [p(l, ya, a), p(l, yb, b), p(l, yb + t, b), p(l, ya + t, a)], out, stone, MAT.dressed);
    facing_(m, [p(r, ya, a), p(r, yb, b), p(r, yb + t, b), p(r, ya + t, a)], inn, stone, MAT.dressed);
  };
  cap(z0 + 0.05, rail, z1, rise + rail);
  cap(z1, rise + rail, z2 - 0.04, rise + rail);
  m.box((I + at) / 2, rise + rail, z2 + 0.1, Math.abs(I - at), 0.07, 0.28, stone, MAT.dressed);
  const mid = (I + at) / 2, tread = Math.abs(I - at);
  for (let i = 0; i < n; i++) {
    const z = z0 - going * i, y = (rise * (i + 1)) / n, c = tone(frame, 0.8 + 0.12 * Math.sin(i * 2.3));
    m.plate(mid, y - rise / n, z, tread, rise / n, tone(c, 0.86), MAT.dressed);
    facing_(m, [p(I, y, z + 0.02), p(at, y, z + 0.02), p(at, y, z - going), p(I, y, z - going)], up, c, MAT.dressed);
  }
  facing_(m, [p(I, rise + 0.005, z1), p(at, rise + 0.005, z1), p(at, rise + 0.005, z2), p(I, rise + 0.005, z2)], up, stone, MAT.dressed);
  // the door, and the low arch of the store under the landing
  m.push([at, 0, 0], (s * Math.PI) / 2);
  const lx = -s * (z1 + z2 + 0.16) / 2;
  m.slab(lx, rise, 0.03, 1.12, 2.16, 0.1, frame, MAT.dressed);
  m.plate(lx, rise, 0.09, 0.82, 2.0, leafs, MAT.wood);
  m.push([0, 0, W]);
  m.slab(lx, -0.2, 0.0, 1.0, 1.75, 0.07, frame, MAT.dressed);
  m.plate(lx, -0.2, 0.042, 0.72, 1.6, tone(leafs, 0.45), MAT.wood);
  m.pop();
  m.pop();
  m.solid(first, 'wall', s * (w / 2 + W / 2), rise * 0.5, (z0 + z2) / 2, W, rise + rail, z0 - z2);
}

/** Odrina: a vine carried on stone pillars and rough poles, z0 at the wall and z1 at the pillars, with a stone bench in its shade. */
function odrina(m, rand, x0, x1, z0, z1, wall, foot = -0.8, bench = true) {
  const h = 2.35, pole = [0.24, 0.17, 0.1];
  for (const x of [x0, x1]) {
    const first = m.count;
    m.box(x, foot, z1, 0.34, h - foot, 0.34, wall, LIME);
    m.box(x, h, z1, 0.44, 0.08, 0.44, FRAMES[0], MAT.dressed, { bottom: true });
    m.solid(first, 'wall', x, h / 2, z1, 0.34, h, 0.34);
  }
  const e = 0.35, n = Math.max(3, Math.round((x1 - x0) / 0.75));
  for (const [z, y] of [[z1, h + 0.13], [z0, h + 0.3]]) m.rod([x0 - e, y, z], [x1 + e, y + 0.03, z], 0.11, pole, MAT.wood);
  const over = z1 + Math.sign(z1 - z0) * 0.4;
  for (let i = 0; i <= n; i++) { const x = x0 + ((x1 - x0) * i) / n + (rand() - 0.5) * 0.12; m.rod([x, h + 0.36, z0], [x, h + 0.17, over], 0.07, tone(pole, 0.8 + rand() * 0.4), MAT.wood); }
  m.rod([x0, -0.1, z1 + 0.24], [x0 + 0.1, h + 0.25, z1 + 0.05], 0.09, [0.13, 0.09, 0.055], MAT.wood);
  const vine = [0.085, 0.17, 0.03], cx = (x0 + x1) / 2, cz = (z0 + over) / 2, rx = (x1 - x0) / 4 + 0.25;
  for (const q of [-1, 1]) leaves(m, rand, cx + q * rx, h + 0.38, cz, rx * 1.15, 0.17, Math.abs(over - z0) * 0.62, 44, 0.5, vine);
  for (const x of [x0, x1]) leaves(m, rand, x, h - 0.15, z1, 0.4, 0.5, 0.35, 12, 0.36, vine);
  if (!bench) return;
  const seat = m.count, sz = z0 + Math.sign(z1 - z0) * 0.32;
  for (const x of [cx - 0.62, cx + 0.62]) m.box(x, foot, sz, 0.26, 0.38 - foot, 0.36, tone(wall, 0.92), MAT.dressed);
  m.box(cx, 0.38, sz, 1.75, 0.11, 0.44, FRAMES[0], MAT.dressed, { bottom: true });
  m.solid(seat, 'wall', cx, 0.24, sz, 1.75, 0.5, 0.44);
}

function window_(m, rand, x, y, s) {
  // drawn on the plane z = 0, facing +z
  const { shutter, frame } = s, w = s.w * (0.93 + rand() * 0.14), h = s.h;
  surround(m, x, y, w, h, frame, s.w < 0.6 ? 0.11 : 0.15);
  pane(m, x, y, 0.014, w, h);
  m.slab(x, y - 0.1, 0.075, w + 0.4, 0.1, 0.17, frame, MAT.dressed, true);
  if (s.lintel) m.slab(x, y + h + 0.17, 0.08, w + 0.44, 0.075, 0.16, frame, MAT.dressed, true);
  if (shutter) {
    // the afternoon sun is on them: many are shut, some half shut, the rest folded back against the wall
    const mode = rand(), c = tone(shutter, 0.9 + rand() * 0.2);
    for (const side of [-1, 1]) {
      if (mode < 0.34 || (mode < 0.44 && side < 0)) leaf(m, x + side * w * 0.25, y, 0.1, w * 0.49, h, 0.05, c);
      else if (mode < 0.82) leaf(m, x + side * (w * 0.75 + 0.05), y + 0.01, 0.115, w * 0.49, h, 0.05, c);
      else if (mode < 0.96 || side < 0) {
        m.push([x + side * w * 0.52, y, 0.12], -side * (0.35 + rand() * 1.0));
        leaf(m, side * w * 0.245, 0, 0, w * 0.49, h, 0.045, c);
        m.pop();
      }
    }
  } else if (rand() < 0.3) {
    // a slatted blind let down part of the way
    const drop = h * (0.35 + rand() * 0.6);
    m.plate(x, y + h - drop, 0.12, w * 0.98, drop, tone(s.blind, 0.85 + rand() * 0.2), MAT.shutter).lastUVs([[0.4, 0.1], [0.6, 0.1], [0.6, 0.1 + drop], [0.4, 0.1 + drop]]);
  }
  if (rand() < s.flowers) {
    m.slab(x, y - 0.0, 0.17, w + 0.1, 0.2, 0.22, tone([0.36, 0.17, 0.075], 0.7 + rand() * 0.6), MAT.dressed);
    leaves(m, rand, x, y + 0.27, 0.24, w * 0.6, 0.2, 0.18, 10, 0.27, s.bloom);
  }
}

const ROOF_CAP = [0.46, 0.22, 0.12];
/** A white stone stack under a little roof of its own, carried on two walls so the smoke leaves at the sides. */
function chimney(m, rand, x, z, base, top, wall, mat, roof) {
  const cw = 0.5 + rand() * 0.34, cd = cw * 0.8, lime = tone([0.68, 0.66, 0.59], 0.9 + rand() * 0.15);
  m.box(x, base, z, cw, top - base, cd, rand() < 0.6 ? lime : wall, mat);
  m.box(x, top, z, cw + 0.16, 0.09, cd + 0.16, tone(FRAMES[0], 0.95), MAT.dressed);
  const y = top + 0.09, g = 0.24, a = x - cw / 2 - 0.07, b = x + cw / 2 + 0.07, e = cd / 2 + 0.1, r = y + g + 0.2;
  for (const s of [-1, 1]) m.box(x + s * (cw / 2 - 0.05), y, z, 0.1, g, cd, lime, MAT.dressed, { top: false });
  m.plate(x, y, z - 0.02, cw - 0.2, g, [0.05, 0.045, 0.04], MAT.dressed);
  m.face([[a, y + g, z + e], [b, y + g, z + e], [b, r, z], [a, r, z]], roof, MAT.tile);
  m.face([[b, y + g, z - e], [a, y + g, z - e], [a, r, z], [b, r, z]], roof, MAT.tile);
  m.face([[b, y + g, z + e], [b, y + g, z - e], [b, r, z]], lime, MAT.dressed);
  m.face([[a, y + g, z - e], [a, y + g, z + e], [a, r, z]], lime, MAT.dressed);
}

function tiledRoof(m, rand, w, d, h, wall, roof, hip, age, mat, slabs, eaves = 9) {
  const cover = slabs ? MAT.slabs : MAT.tile;
  const rise = (Math.min(w, d) / 2) * (0.34 + rand() * 0.2);
  const e = Math.min(eaves, slabs ? 0.12 + rand() * 0.1 : 0.32 + rand() * 0.22);
  const a = -w / 2 - e, b = w / 2 + e, f = d / 2 + e, g = -d / 2 - e;
  const yy = h - 0.08;
  const sag = (0.05 + rand() * 0.24) * age;
  const inset = hip ? Math.min(w * 0.32, d * 0.5) : 0;
  const r0 = a + inset, r1 = b - inset;
  const SEG = 4;
  const dips = Array.from({ length: SEG + 1 }, (_, i) => Math.sin((i / SEG) * Math.PI) * sag + (i % SEG ? (rand() - 0.5) * 0.07 : 0));
  const eave = (i, z) => [a + ((b - a) * i) / SEG, yy - dips[i] * 0.35, z];
  const ridge = (i) => [r0 + ((r1 - r0) * i) / SEG, h + rise - dips[i], 0];
  for (let i = 0; i < SEG; i++) {
    m.face([eave(i, f), eave(i + 1, f), ridge(i + 1), ridge(i)], roof, cover);
    m.face([eave(i + 1, g), eave(i, g), ridge(i), ridge(i + 1)], roof, cover);
  }
  if (hip) {
    m.face([eave(SEG, f), eave(SEG, g), ridge(SEG)], roof, cover);
    m.face([eave(0, g), eave(0, f), ridge(0)], roof, cover);
  } else {
    m.face([[w / 2, h, d / 2], [w / 2, h, -d / 2], [w / 2, h + rise, 0]], wall, mat);
    m.face([[-w / 2, h, -d / 2], [-w / 2, h, d / 2], [-w / 2, h + rise, 0]], wall, mat);
    gables(m, rng(Math.floor(w * 977 + h * 131)), w, d, h, rise, wall, mat);
  }
  // the round ends of the lowest course, on the lanes the tiles run in, or the broken edge of the slabs
  const pace = slabs ? 0.55 : 1 / 4.2;
  for (const z of [f, g]) {
    for (let x = (Math.floor(a / pace) + 1.5) * pace; x < b - pace * 0.4; x += pace) {
      const i = Math.min(SEG - 1, Math.floor(((x - a) / (b - a)) * SEG));
      const y = eave(i, z)[1] + (eave(i + 1, z)[1] - eave(i, z)[1]) * (((x - a) / (b - a)) * SEG - i);
      const lip = z + Math.sign(z) * (0.012 + rand() * 0.02), ty = y - 0.03 + (rand() - 0.5) * 0.014, q = pace * 0.46, k = Math.sign(z), r = rand();
      const tip = slabs
        ? [[x - k * q, ty - 0.05, lip], [x + k * q, ty - 0.05 + r * 0.02, lip], [x + k * q * 0.96, ty + 0.05, lip], [x - k * q, ty + 0.05, lip]]
        : [[x - k * q, ty - 0.03, lip], [x + k * q, ty - 0.03, lip], [x + k * q * 0.62, ty + 0.058, lip], [x, ty + 0.085, lip], [x - k * q * 0.62, ty + 0.058, lip]];
      const c = slabs ? tone(roof, 0.75 + r * 0.4) : r > 0.76 ? [0.52, 0.36, 0.22] : tone(roof, 0.95 + r * 0.6);
      m.face(tip, c, MAT.dressed);
    }
  }
  // ridge tiles, half-round, each bedded a little crooked
  const along = Math.max(1, Math.round((r1 - r0) / 0.55));
  for (let k = 0; k <= along; k++) {
    const s = (k / along) * SEG, i = Math.min(SEG - 1, Math.floor(s));
    const p = ridge(i), q = ridge(i + 1), x = p[0] + (q[0] - p[0]) * (s - i), y = p[1] + (q[1] - p[1]) * (s - i) - 0.06 + (rand() - 0.5) * 0.03, z = (rand() - 0.5) * 0.04, r = rand();
    const c = slabs ? tone(STONE, 0.8 + r * 0.5) : r > 0.8 ? [0.5, 0.36, 0.23] : tone(roof, 0.9 + r * 0.6);
    const arc = [[0.15, 0], [0.105, 0.105], [0, 0.15], [-0.105, 0.105], [-0.15, 0]], l = 0.29;
    for (let j = 0; j < 4; j++) {
      const [u, v] = arc[j], [w1, v1] = arc[j + 1];
      m.face([[x - l, y + v, z + u], [x + l, y + v, z + u], [x + l, y + v1, z + w1], [x - l, y + v1, z + w1]], c, MAT.dressed);
    }
  }
  const count = rand() < 0.8 ? (rand() < 0.35 ? 2 : 1) : 0;
  for (let c = 0; c < count; c++) {
    const z = (rand() - 0.5) * d * 0.6;
    chimney(m, rand, (rand() - 0.5) * w * 0.65, z, h + rise * 0.15, h + rise * (1 - Math.abs(z) / (d / 2 + e)) + 0.6 + rand() * 0.55, wall, mat, slabs ? tone(ROOF_CAP, 0.9) : roof);
  }
  if (rand() < 0.1) {
    const x = (rand() - 0.5) * w * 0.5, top = h + rise + 1.2 + rand();
    m.rod([x, h + rise * 0.7, 0], [x, top, 0], 0.026, IRON, MAT.metal);
  }
  return rise;
}

/** What a gable end carries: an attic window or a pair of vents, a tie-bar plate, old mended plaster. */
function gables(m, rand, w, d, h, rise, wall, mat) {
  const frame = pick(rand, FRAMES), shut = pick(rand, SHUTTERS);
  for (const s of [-1, 1]) {
    m.push([(s * w) / 2, 0, 0], (s * Math.PI) / 2);
    const x = (rand() - 0.5) * 0.5, y = h - 0.95 + rand() * 0.25, k = rand();
    if (mat === MAT.plaster) for (let i = 0; i < 2; i++) m.plate((rand() - 0.5) * d * 0.7, h - 1.9 + rand() * 1.3, 0.008 + i * 0.003, 0.7 + rand() * 1.5, 0.5 + rand() * 0.9, tone(wall, 0.72 + rand() * 0.2), MAT.plaster);
    if (k < 0.75) {
      surround(m, x, y, 0.72, 1.02, frame, 0.13);
      pane(m, x, y, 0.014, 0.72, 1.02);
      m.slab(x, y - 0.1, 0.08, 1.05, 0.06, 0.17, frame, MAT.dressed, true);
      if (rand() < 0.6) for (const q of [-1, 1]) leaf(m, x + q * 0.6, y, 0.11, 0.36, 1.02, 0.045, shut);
    } else for (const q of [-0.5, 0.5]) m.slab(x + q, y + 0.5, 0.02, 0.26, 0.36, 0.05, tone(wall, 0.35), MAT.metal);
    if (rand() < 0.3) for (const q of [-1, 1]) m.rod([x + 1.6 - q * 0.12, h - 0.32, 0.03], [x + 1.6 + q * 0.12, h - 0.08, 0.03], 0.03, IRON, MAT.metal);
    m.pop();
  }
}

function flatRoof(m, rand, w, d, h, wall, quiet, mat) {
  m.face([[-w / 2, h - 0.05, d / 2], [w / 2, h - 0.05, d / 2], [w / 2, h - 0.05, -d / 2], [-w / 2, h - 0.05, -d / 2]], tone(STONE, 0.85), MAT.cobble);
  const ph = 0.45 + rand() * 0.4;
  for (const [x, z, bw, bd] of [[0, d / 2 - 0.1, w, 0.2], [0, -d / 2 + 0.1, w, 0.2], [w / 2 - 0.1, 0, 0.2, d], [-w / 2 + 0.1, 0, 0.2, d]]) {
    m.box(x, h - 0.1, z, bw, ph, bd, wall, mat);
    m.box(x, h - 0.1 + ph, z, bw + 0.1, 0.08, bd + 0.1, STONE, MAT.dressed);
  }
  if (rand() < 0.55) {
    // vine pergola
    const px = (rand() - 0.5) * w * 0.4, pw = w * 0.42, pd = d * 0.62;
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) m.rod([px + (sx * pw) / 2, h, (sz * pd) / 2], [px + (sx * pw) / 2, h + 2.15, (sz * pd) / 2], 0.1, [0.25, 0.15, 0.07], MAT.wood);
    for (let k = 0; k <= 4; k++) m.rod([px - pw / 2 - 0.2, h + 2.15, -pd / 2 + (pd * k) / 4], [px + pw / 2 + 0.2, h + 2.15, -pd / 2 + (pd * k) / 4], 0.08, [0.25, 0.15, 0.07], MAT.wood);
    leaves(m, rand, px, h + 2.3, 0, pw * 0.65, 0.22, pd * 0.65, 60, 0.55, rand() < 0.5 ? BLOOMS[0] : GREEN);
  }
  if (!quiet && rand() < 0.3) {
    laundry(m, rand, [-w / 2 + 0.35, h + 1.7, -d / 2 + 0.6], [w / 2 - 0.35, h + 1.7, -d / 2 + 0.6]);
    for (const sx of [-w / 2 + 0.35, w / 2 - 0.35]) m.rod([sx, h, -d / 2 + 0.6], [sx, h + 1.75, -d / 2 + 0.6], 0.045, IRON, MAT.metal);
  }
  for (let i = 0; i < 4; i++) if (rand() < 0.6) pot(m, rand, (rand() - 0.5) * (w - 1), h, d / 2 - 0.5, 0.8 + rand() * 0.5);
  if (rand() < 0.45) {
    const x = w / 2 - 1, z = -d / 2 + 1.4;
    m.lathe(x, z, [[0.5, h + 0.35], [0.55, h + 1.45], [0.4, h + 1.6], [0.01, h + 1.62]], 10, [0.55, 0.57, 0.58], MAT.paint);
    for (const s of [-0.35, 0.35]) m.rod([x + s, h, z], [x + s, h + 0.4, z], 0.07, IRON, MAT.metal);
  }
}

/** A climber up the wall that spills out along the top. */
function creeper(m, rand, x, top, z, tint) {
  m.rod([x, -0.3, z - 0.02], [x + (rand() - 0.5), top * 0.8, z - 0.02], 0.09, [0.13, 0.08, 0.04], MAT.wood);
  for (let k = 0; k < 16; k++) {
    const f = k / 15;
    const spread = 0.25 + Math.max(0, f - 0.6) * 3.4;
    leaves(m, rand, x + (rand() - 0.5) * spread * 1.6, f * top + (rand() - 0.5) * 0.5, z + 0.14, 0.3 + spread * 0.4, 0.42, 0.18, 13, 0.34, f > 0.35 || rand() < 0.3 ? tint : GREEN);
  }
}

/** Dormer window on the front slope of a roof. */
function dormer(m, rand, x, y, z, wall, roof, mat, cover) {
  const w = 1.24, h = 1.2;
  m.box(x, y, z - 0.9, w, h, 1.9, wall, mat);
  m.face([[x - w / 2 - 0.15, y + h - 0.02, z + 0.2], [x, y + h + 0.5, z + 0.2], [x, y + h + 0.5, z - 1.9], [x - w / 2 - 0.15, y + h - 0.02, z - 1.9]], roof, cover);
  m.face([[x, y + h + 0.5, z + 0.2], [x + w / 2 + 0.15, y + h - 0.02, z + 0.2], [x + w / 2 + 0.15, y + h - 0.02, z - 1.9], [x, y + h + 0.5, z - 1.9]], roof, cover);
  m.face([[x - w / 2, y + h, z + 0.06], [x + w / 2, y + h, z + 0.06], [x, y + h + 0.45, z + 0.06]], wall, mat);
  m.push([0, 0, z + 0.05]);
  surround(m, x, y + 0.22, 0.66, 0.86, FRAMES[0], 0.12, 0.07);
  pane(m, x, y + 0.22, 0.014, 0.66, 0.86);
  m.pop();
}

function aerial(m, rand, x, y, z) {
  const h = 1.4 + rand() * 1.2;
  m.rod([x, y, z], [x, y + h, z], 0.024, IRON, MAT.metal);
  const a = rand() * 3;
  for (let k = 0; k < 3; k++) {
    const l = 0.45 - k * 0.08, yy = y + h - k * 0.2;
    m.rod([x - Math.cos(a) * l, yy, z - Math.sin(a) * l], [x + Math.cos(a) * l, yy, z + Math.sin(a) * l], 0.012, IRON, MAT.metal);
  }
}

function balcony(m, rand, bx, by, bw, spec) {
  m.slab(bx, by, 0.5, bw, 0.13, 1.0, spec.frame, MAT.dressed, true);
  for (const s of [-1, 1]) m.slab(bx + (s * bw) / 2.6, by - 0.28, 0.25, 0.14, 0.28, 0.5, spec.frame, MAT.dressed, true);
  // wrought iron: a bar at the foot, a rail on top, round uprights all the way along the front and both ends
  const L = bx - bw / 2 + 0.03, R = bx + bw / 2 - 0.03, F = 0.95, lo = by + 0.2, hi = by + 1.06;
  if (!spec.balusters) for (const [y, t] of [[lo, 0.03], [hi, 0.05]]) {
    m.rod([L, y, F], [R, y, F], t, IRON, MAT.metal);
    for (const x of [L, R]) m.rod([x, y, 0.02], [x, y, F], t, IRON, MAT.metal);
  }
  if (spec.balusters) {
    // turned stone between a plinth and a coping, with a pier at each end
    m.box(bx, by + 0.13, F - 0.05, bw - 0.04, 0.09, 0.2, spec.frame, MAT.dressed);
    m.box(bx, by + 0.93, F - 0.05, bw + 0.03, 0.12, 0.25, spec.frame, MAT.dressed, { bottom: true });
    for (const x of [L + 0.06, R - 0.06]) {
      m.box(x, by + 0.13, F - 0.05, 0.17, 0.82, 0.18, spec.frame, MAT.dressed, { top: false });
      m.box(x, by + 0.93, F * 0.42, 0.14, 0.12, F * 0.86, spec.frame, MAT.dressed, { bottom: true });
    }
    const turned = (x, z) => m.lathe(x, z, [[0.045, by + 0.21], [0.078, by + 0.42], [0.04, by + 0.76], [0.065, by + 0.94]], 6, spec.frame, MAT.dressed);
    const n = Math.max(4, Math.round((R - L) / 0.22));
    for (let i = 1; i < n; i++) turned(L + ((R - L) * i) / n, F - 0.05);
    for (const x of [L + 0.05, R - 0.05]) for (const z of [0.2, 0.42, 0.64]) turned(x, z);
    return;
  }
  const posts = Math.max(6, Math.round((R - L) / 0.125));
  for (let i = 0; i <= posts; i++) {
    const x = L + ((R - L) * i) / posts, end = i === 0 || i === posts;
    m.rod([x, end ? by + 0.1 : lo, F], [x, hi, F], end ? 0.045 : 0.02, IRON, MAT.metal);
  }
  for (const x of [L, R]) for (let k = 1; k < 7; k++) m.rod([x, lo, (F * k) / 7], [x, hi, (F * k) / 7], 0.02, IRON, MAT.metal);
}

const AWNINGS = [[0.62, 0.58, 0.49], [0.05, 0.085, 0.14], [0.58, 0.52, 0.4], [0.045, 0.1, 0.07], [0.27, 0.27, 0.24], [0.62, 0.58, 0.49]];
function awning(m, rand, x, y, w, out = 1.4) {
  const c = pick(rand, AWNINGS), plain = rand() < 0.75, n = Math.max(3, Math.round(w / 0.42));
  m.rod([x-w/2,y-.57,out],[x+w/2,y-.57,out],.027,IRON,MAT.metal);
  for(const side of [-1,1]){
    const a=x+side*(w*.5-.055);
    m.rod([a,y-.03,.03],[a,y-.57,out],.023,IRON,MAT.metal);
    m.rod([a,y-.78,.03],[a,y-.57,out],.019,IRON,MAT.metal);
  }
  for (let i = 0; i < n; i++) {
    const p = x - w / 2 + (w * i) / n, q = x - w / 2 + (w * (i + 1)) / n;
    const col = plain || i % 2 ? c : [0.66, 0.62, 0.52];
    m.face([[p, y - 0.55, out], [q, y - 0.55, out], [q, y, 0.03], [p, y, 0.03]], col, MAT.cloth);
    const inset=(q-p)*.17;
    m.face([[p,y-.715,out+.019],[p+inset,y-.754,out+.021],[(p+q)*.5,y-.78,out+.022],
            [q-inset,y-.754,out+.021],[q,y-.715,out+.019],[q,y-.55,out],[p,y-.55,out]],col,MAT.cloth);
    m.rod([p,y-.542,out+.005],[p,y+.005,.033],.009,tone(col,.58),MAT.cloth);
  }
}

const WARES = [
  [[0.75, 0.42, 0.03], [0.7, 0.1, 0.03], [0.62, 0.55, 0.06], [0.2, 0.32, 0.06], [0.5, 0.06, 0.08]],
  [[0.05, 0.16, 0.08], [0.35, 0.16, 0.04], [0.5, 0.42, 0.28], [0.12, 0.03, 0.03], [0.55, 0.5, 0.4]],
  [[0.6, 0.52, 0.4], [0.1, 0.25, 0.42], [0.62, 0.12, 0.06], [0.7, 0.6, 0.3], [0.3, 0.2, 0.12]],
];
const TIMBER = [0.2, 0.115, 0.055];
// A trade has its own stock, profiles and colours. Use the existing
// shelf spacing and RNG stream so the rest of each street stays put.
function stock(m,id,x,y,w,h,tone0,seed){
  const z=y>1?.18:.24, width=Math.min(.079,w*.42), ceramic=[.70,.63,.46];
  const ink=[.034,.087,.15], olive=[.041,.077,.018];
  const turn=(profile,colors,mat=MAT.paint,label=-1)=>{
    const n=label<0?7:8;
    m.lathe(x,z,profile.map(([r,t])=>[r*width,y+h*t]),n,i=>colors[i],mat,0,n,label);
  };
  if(id===1){
    const dark=seed>.56?[.053,.018,.012]:olive;
    turn([[.8,0],[.82,.16],[.83,.52],[.8,.69],[.37,.81],[.33,.94],[.39,.99],[.02,1]],
          [dark,ceramic,dark,dark,dark,seed>.46?[.27,.031,.014]:[.52,.35,.11],dark],MAT.paint,seed>.56?1:0);
  }else if(id===2){
    const glaze=seed>.6?ink:ceramic,ring=seed>.6?ceramic:[.013,.15,.18];
    turn([[.52,0],[.97,.32],[1.,.41],[.88,.65],[.54,.83],[.62,1],[.38,1],[.32,.79]],
          [glaze,ring,glaze,ring,glaze,ring,ink]);
  }else if(id===5){
    // Scored country loaves, placed cut-side up on the bread rack.
    const crust=tone([.49,.222,.054],.67+seed*.4);
    turn([[.44,0],[.92,.13],[1.,.44],[.82,.7],[.48,.84],[.08,.89]],
          [tone(crust,.58),crust,tone(crust,1.27),crust,tone(crust,1.45)],MAT.dressed);
    if(w>.104) m.rod([x-width*.62,y+.58*h,z+width*.76],[x+width*.59,y+.72*h,z+width*.71],.011,ceramic,MAT.dressed);
  }else if(id===6){
    const dye=tone(tone0,.58);
    for(let i=0;i<3;i++)
      m.slab(x,y+h*.30*i,z,w*.9,h*.28,width*1.6,i===1?ceramic:dye,MAT.cloth);
  }else{
    const paper=seed>.6?ceramic:[.54,.38,.14];
    const label=(id===0?2:5)+Math.floor(seed*3);
    const jar=tone([[.36,.083,.009],[.42,.23,.026],[.14,.027,.039],[.29,.034,.008],[.091,.107,.017],[.37,.15,.018]][label-2],.68+seed*.35);
    turn([[.87,0],[1.,.15],[1.,.57],[1.,.78],[.85,.87],[.91,1],[.01,1]],
          [jar,paper,jar,jar,olive,olive],MAT.paint,label);
  }
}

function shopSlate(m,x,y,z,slot,w){
  const brass=[.43,.244,.07];
  m.slab(x,y,z,w,1.62*w,.05,TIMBER,MAT.wood,true);
  enamel(m,x,y+.036,z+.027,w-.06,1.62*w-.072,MAT.direction,slot,'slate');
  for(const side of [-1,1]) {
    m.rod([x+side*w*.4,y+w*1.6,z],[x,y+w*1.88,z-.016],.008,IRON,MAT.metal);
    m.slab(x+side*w*.455,y+.013,z+.028,.014,.014,.008,brass,MAT.metal);
  }
}

function doorway(m,x,dc,n){
  const edge=tone(dc,.58), front=tone(dc,.86), brass=[.46,.27,.075];
  for(const sign of [-1,1]){
    const a=x+sign*.244;
    m.slab(a,.165,.12,.438,.568,.04,edge,MAT.wood);
    m.slab(a,.197,.144,.37,.50,.018,front,MAT.wood);
    m.slab(a,.82,.118,.438,1.385,.032,edge,MAT.wood);
    if(n%3===0){
      pane(m,a,.86,.14,.376,1.30);
      for(const side of [-1,1])
        m.rod([a+.168*side,.875,.165],[a-.168*side,2.14,.165],.016,IRON,MAT.metal);
    }else{
      m.slab(a,.855,.14,.37,1.318,.023,front,MAT.wood);
    }
    for(const y of [.35,1.84])
      m.slab(x+sign*.523,y,.121,.035,.105,.045,IRON,MAT.metal);
  }
  m.slab(x,1.245,.162,.262,.078,.025,brass,MAT.metal);
  m.slab(x,1.272,.177,.215,.021,.008,IRON,MAT.metal);
  m.slab(x+.70,1.32,.111,.085,.182,.043,IRON,MAT.metal);
  for(let i=0;i<3;i++)m.slab(x+.70,1.34+.048*i,.136,.055,.024,.014,brass,MAT.metal);
}
/** What fills a shop's arch: glazed doors, or a lit room with a counter and shelves of goods, and crates put out where there is room. */
function shopFront(m, x, w, covered) {
  const p = new Vector3(x, 0, 0.95).applyMatrix4(m.matrix), r = rng(Math.abs(Math.floor(p.x * 971 + p.z * 1699)) + 1), room = offRoad(p.x, p.z), first = (r() * 4) | 0, last = shops.at(-1);
  // along the harbour no trade opens next door to its own kind
  const kind = last && p.x < 400 && Math.hypot(last[1] - p.x, last[3] - p.z) < 9 && last[0] % 4 === first ? (first + 1 + ((r() * 3) | 0)) % 4 : first;
  const id=kind+(Math.sin(p.z*.91+p.x*.51)>0?4:0);
  const box = (a, y, z, bw, h, d, c, mat) => m.box(a, y, z, bw, h, d, c, mat);
  if (kind === 3) {
    // shut for the afternoon: two leaves with glass in the top of them, and a light over the door
    const c = tone(pick(r, [[0.04, 0.12, 0.07], [0.22, 0.12, 0.055], [0.09, 0.16, 0.21], [0.2, 0.21, 0.18]]), 0.8 + r() * 0.5);
    for (const s of [-1, 1]) {
      m.slab(x + (s * w) / 4, 0.03, 0.08, w / 2 - 0.03, 2.1, 0.05, c, MAT.wood);
      const dx=x+s*w*.25;
      m.slab(dx,.14,.112,w*.5-.19,.59,.048,tone(c,.62),MAT.wood);
      m.slab(dx,.18,.145,w*.5-.26,.51,.02,tone(c,.85),MAT.wood);
      m.slab(x+s*.068,.91,.14,.043,.25,.07,[.49,.29,.068],MAT.metal);
      pane(m, x + (s * w) / 4, 0.85, 0.14, w / 2 - 0.26, 1.1);
    }
    pane(m, x, 2.17, 0.1, w, 0.42);
    m.slab(x, 2.12, 0.08, w, 0.07, 0.08, c, MAT.wood);
    shopSlate(m,x-w*.267,.97,.166,id,Math.min(.47,w*.34));
    for(const hand of [-1,1]){
      const a=x+hand*w*.398;
      m.rod([a,2.77,.025],[a,2.92,.32],.028,IRON,MAT.metal);
      m.rod([a,2.92,.32],[a,2.85,.46],.03,IRON,MAT.metal);
      m.lathe(a,.46,[[.105,2.79],[.09,2.834],[.022,2.88]],10,IRON,MAT.metal);
      m.lathe(a,.46,[[.012,2.725],[.048,2.77],[.044,2.806]],8,[.71,.54,.27],MAT.lamp);
    }
    for(const side of [-1,1]){
      const a=x+side*w*.25;
      m.slab(a,.08,.14,w*.47,.046,.028,[.39,.21,.055],MAT.metal);
      m.slab(x+side*w*.48,.64,.12,.024,1.33,.026,tone(c,.48),MAT.wood);
    }
  } else {
    // the back of the room, lighter where the lamp reaches it
    for (const [y, h, k] of [[0, 0.9, 0.35], [0.9, 0.9, 0.8], [1.8, 0.8, 0.6]]) m.plate(x, y, 0.08, w, h, tone([0.4, 0.27, 0.15], k), MAT.dressed);
    const goods = WARES[kind];
    m.slab(x, 0, 0.08, w * 0.94, 0.86, 0.3, tone(TIMBER, 0.8 + r() * 0.6), MAT.wood);
    m.slab(x,.82,.16,w,.06,.43,tone(TIMBER,.69),MAT.wood);
    for(const side of [-1,1]) m.slab(x+side*(w*.5-.024),0,.17,.053,2.57,.19,TIMBER,MAT.wood);
    for(let i=0;i<5;i++) m.slab(x+(i-2)*w*.18,.09,.237,w*.18-.014,.65,.04,tone(TIMBER,.79+.08*(i%2)),MAT.wood);
    for (const y of [0.87, 1.34, 1.76]) {
      if (y > 1) m.slab(x, y - 0.04, 0.08, w * 0.94, 0.035, 0.18, TIMBER, MAT.wood);
      for (let a = -w * 0.44; a < w * 0.44;) {
        const bw = 0.07 + r() * 0.13, c = tone(pick(r, goods), 0.55 + r() * 0.6);
        if (r() < 0.86) {
          const seed=r();
          stock(m,id,x+a+bw*.5,y,bw*.93,.13+seed*(y>1?.20:.136),c,seed);
        }
        a += bw;
      }
    }
    m.lathe(x + (r() - 0.5) * w * 0.3, 0.3, [[0.01, 2.2], [0.085, 2.25], [0.085, 2.33], [0.02, 2.4]], 8, [0.5, 0.36, 0.2], MAT.lamp);
  }
  // a board over it, and one hung out on an iron arm
  const paint = pick(r, AWNINGS);
  const edge=r()<.7?paint:TIMBER;
  const plaque=Math.min(w*1.055,2.46);
  const y=covered?2.23:2.60, depth=covered?1.47:.115;
  m.slab(x,y,depth,plaque,.51,.072,edge,MAT.wood);
  for(const dy of [-.021,.501])
    m.slab(x,y+dy,depth,plaque+.062,.029,.112,tone(edge,.56),MAT.wood,true);
  // where the doors are shut the street has its chemist, pastry shop, post office and fishmonger too
  const board=kind===3 && r()<.42?8+((r()*4)|0):id;
  enamel(m,x,y+.03,depth+.041,plaque-.06,.45,MAT.direction,board);
  const centre=new Vector3(x,y+.255,depth+.041).applyMatrix4(m.matrix);
  const outward=new Vector3(0,0,1).transformDirection(m.matrix);
  shops.push([id,centre.x,centre.y,centre.z,outward.x,outward.z]);
  if (r() < 0.5) {
    const a = x + w * 0.62;
    m.rod([a, 3.35, 0.02], [a, 3.35, 0.78], 0.025, IRON, MAT.metal);
    box(a, 2.78, 0.46, 0.045, 0.5, 0.56, pick(r, AWNINGS), MAT.wood);
    box(a, 2.85, 0.46, 0.055, 0.36, 0.42, [0.62, 0.56, 0.44], MAT.wood);
    for(const side of [-1,1]){
      m.push([a+side*.03,2.83,.46],side*Math.PI/2);
      enamel(m,0,0,0,.40,.40,MAT.direction,board,'icon');
      m.pop();
    }
  }
  if (room < 0.5 || kind === 3 && r() < 0.6) return;
  const z = 0.46, n = kind === 0 ? 4 : 2;
  for (let i = 0; i < n; i++) {
    const a = x - w * 0.55 + (w * 1.1 * (i + 0.5)) / n, h = kind === 0 ? 0.5 + (i % 2) * 0.1 : 0.02;
    if (r() < 0.15) continue;
    if (h > 0.1) box(a, 0, z, 0.46, h, 0.42, tone(TIMBER, 1.1), MAT.wood);
    const board=tone(TIMBER,1.37+r()*.5);
    box(a,h,z,.46,.15,.405,tone(board,.43),MAT.wood);
    for(const side of [-1,1]){
      for(const level of [0,.073,.146]) m.slab(a,h+level,z+side*.207,.49,.058,.015,board,MAT.wood);
      box(a+side*.235,h,z,.022,.215,.436,tone(board,.85),MAT.wood);
      box(a+side*.203,h,z+.22,.031,.215,.02,tone(board,.69),MAT.wood);
    }
    const c = pick(r, goodsFor(kind));
    for (let k = 0; k < 12; k++) {
      const gx = a - 0.18 + (k % 4) * 0.12 + r() * 0.03, gz = z - 0.12 + ((k / 4) | 0) * 0.12 + r() * 0.03, s = 0.06 + r() * 0.012, y = h + 0.17 + r() * 0.03;
      const fruit=tone(c,.45+r()*.28);
      m.lathe(gx,gz,[[.003,y],[s*.73,y+s*.29],[s*.99,y+s*.91],[s*.89,y+s*1.42],[s*.47,y+s*1.79],[.002,y+s*1.72]],8,
        j=>tone(fruit,[.46,.73,.92,1.,.58][j]),MAT.citrus);
      if(k%3===1) m.rod([gx,y+s*1.70,gz],[gx+s*.27,y+s*1.98,gz],.008,[.088,.081,.027],MAT.wood);
    }
  }
}
const goodsFor = (kind) => WARES[kind % 3 === 0 ? 0 : kind];

/**
 * A house. x, y, z is the middle of its footprint at street level; the front faces +z before `rot`.
 * `bury` is how many floors the hill hides at the back, `sides` says which flanks can be seen ([left, right]).
 */
export const houseBounds=[];
export const houseSections=[];
export function house(m, shared, o) {
  // its own stream of chance, so changing a window never moves the next street
  const rand = rng(Math.floor(shared() * 1e9));
  const { x, y, z, rot, w, d, floors, roof, bury = 0, sides = [true, true], shop = false, detail = 1, deep = 5, quiet = false, rich = false } = o;
  const age = o.age ?? 0.1 + Math.pow(rand(), 0.8) * 0.75;
  const style = o.style ?? (rand() < 0.03 ? 'flat' : rand() < 0.36 ? 'hip' : 'gable');
  // what the mason chose comes from a stream of its own as well
  const own = rng(Math.abs(Math.floor(x * 131 + z * 977 + w * 53)) + 7);
  const lime = own() < (o.lime ?? 0.76), mat = lime ? LIME : MAT.plaster, slabs = own() < (o.slabs ?? 0);
  const turned = style === 'gable' && (o.turned ?? (w < d && rand() < 0.35));
  // no two floors the same height: a tall first floor, a low one under the roof
  const fh = 2.8 + rand() * 0.5, ground = fh + (shop ? 0.5 : 0.1 - rand() * 0.2), level = [0, ground];
  for (let f = 1; f < floors; f++) level.push(level[f] + fh * (f === 1 ? 1 + rand() * 0.14 : f === floors - 1 ? 0.84 + rand() * 0.14 : 0.96 + rand() * 0.06));
  const h = level[floors] + 0.45;
  houseBounds.push([x,z,rot,w*.5,d*.5,y-deep,y+h]);
  standing.push(houseBounds.at(-1));
  const wall = lime ? tone(o.wall, 0.93 + own() * 0.14) : tone(pick(own, RENDER), 0.9 + own() * 0.14);
  const roofShade = slabs ? tone([0.52, 0.5, 0.44], 0.85 + rand() * 0.3) : tone(roof, 0.8 + rand() * 0.35);
  m.push([x, y, z], rot);
  m.setWear(age, h);
  // Separate the upper storeys from the four load-bearing ground-floor walls.
  // The floor, underside and returns are visible through a broken bay.
  m.box(0,-deep,0,w,deep-.04,d,tone(STONE,.62),MAT.stone);
  const building=houseBounds.length-1;
  // on a slope it stands on a stone terrace of its own, dug into the hill
  if (deep > 6) m.box(0, -deep, 0.9, w + 1.4, deep - 0.12, d + 2.6, tone(STONE, 0.6 + rand() * 0.3), MAT.stone);

  const shell=m.count;
  // Preserve the batch and object ids. Runs refer to the beginning of
  // the shell, so no individual draw call is needed for an intact floor.
  const cuts=[], roofPart=(floors-1)*5;
  const section=(id)=>{
    const first=m.count-shell;
    if(cuts.at(-1)?.[0]===first)cuts.pop();
    if(cuts.at(-1)?.[1]!==id)cuts.push([first,id]);
  };
  const storey=(f,side)=>floors===1?roofPart:(Math.max(1,Math.min(floors-1,f))-1)*5+side;
  const endOf=f=>f===floors-1?h:level[f+1];
  const levels=level.slice(1).map(v=>v-ground);
  if(floors>1)levels[levels.length-1]=h-ground;
  // Each run is bound to a panel [storey, face, centre, half span].
  // Faces 4 and 5 are horizontal floor plates and the roof.
  const panels=Array.from({length:roofPart+1},(_,i)=>[Math.floor(i/5),i===roofPart?5:i%5,0,0]);
  houseSections.push([levels,cuts,panels]);
  for(let f=1;f<floors;f++){
    section(storey(f,4));
    m.box(0,level[f],0,w-.48,.17,d-.48,tone(STONE,.85),MAT.stone,{bottom:true});
  }
  section(roofPart);
  if(floors===1)walling(m,0,ground,0,w,h-ground,d,wall,mat,w/2,d/2,0,0);
  else m.box(0,h-.15,0,w-.48,.15,d-.48,tone(STONE,.86),MAT.stone,{bottom:true});
  m.solid(shell,'upper',0,(ground+h)*.5,0,w,h-ground,d,0,building);
  const front = d / 2;
  const spec = {
    w: 0.74 + rand() * 0.42, h: 1.2 + rand() * 0.5, lintel: rand() < 0.3, balusters: own() < (rich ? 0.45 : 0.2),
    frame: pick(rand, FRAMES), shutter: rand() < (rich ? 1 : 0.86) ? pick(rand, SHUTTERS) : null, blind: pick(rand, [[0.1, 0.17, 0.1], [0.36, 0.28, 0.17], [0.3, 0.32, 0.3]]),
    flowers: (rand() < (rich ? 0.8 : 0.4) ? 0.28 : 0.03) * detail, bloom: pick(rand, BLOOMS),
  };
  // a stone or darker painted ground floor, a string course, a cornice
  const band = rand();
  const facing=band<(lime?.0:.62)?tone(o.wall,.92+rand()*.16):null;
  const plinth=!lime && !facing && band<.8?.9+rand()*.5:0;
  section(storey(1,4));
  if (rand() < 0.4) m.slab(0, ground + 0.02, front, w + 0.08, 0.13, 0.14, spec.frame, MAT.dressed, true);
  section(roofPart);
  if (rand() < 0.65) m.slab(0, h - 0.3, front, w + 0.12, 0.2, 0.26, spec.frame, MAT.dressed, true);

  if (style === 'flat') {
    flatRoof(m, rand, w, d, h, wall, quiet, mat);
    o.spots?.push(new Vector3(w * 0.22, h - 0.05, d / 2 - 0.8).applyMatrix4(m.matrix));
  }
  else {
    if (turned) m.push([0, 0, 0], Math.PI / 2);
    const top = tiledRoof(m, rand, turned ? d : w, turned ? w : d, h, wall, roofShade, style === 'hip', age, mat, slabs, o.eaves);
    if (!turned && floors > 1 && w > 5.6 && own() < 0.42) {
      // luminari, one or a pair
      const n = w > 8 && own() < 0.45 ? 2 : 1;
      for (let i = 0; i < n; i++) dormer(m, rand, n > 1 ? (i - 0.5) * w * 0.4 : (own() - 0.5) * w * 0.3, h + top * 0.1, front * 0.68, wall, roofShade, mat, slabs ? MAT.slabs : MAT.tile);
    }
    if (turned) m.pop();
    if (!quiet && rand() < 0.22) aerial(m, rand, (rand() - 0.5) * w * 0.6, h + top * 0.6, (rand() - 0.5) * d * 0.3);
  }

  const faces = [
    { rot: 0, width: w, depth: front, front: true, from: 0, gap: 0.05 },
    { rot: Math.PI / 2, width: d, depth: w / 2, from: 0, gap: sides[1] ? 0.45 : 0.6, high: !sides[1] },
    { rot: -Math.PI / 2, width: d, depth: w / 2, from: 0, gap: sides[0] ? 0.45 : 0.6, high: !sides[0] },
    { rot: Math.PI, width: w, depth: front, from: bury, gap: 0.28 },
  ];
  faces.forEach((face,side) => {
    const cols = Math.max(1, Math.floor((face.width - 0.5) / (1.9 + rand() * (rich ? 0.35 : 1.1))));
    // rooms are not all one width: the windows stand where the rooms are
    const share = Array.from({ length: cols }, () => 0.72 + rand() * 0.6), sum = share.reduce((a, b) => a + b, 0);
    const places = [], kinds = [];
    let run = -face.width / 2 + 0.2;
    for (const s of share) { const own = (s / sum) * (face.width - 0.4); places.push([run + own / 2, own]); run += own; kinds.push(rand()); }
    m.push([Math.sin(face.rot) * face.depth, 0, Math.cos(face.rot) * face.depth], face.rot);
    let door = face.front ? (rand() * cols) | 0 : -1;
    if (o.door === false) door = -1; // entered from the lane behind
    const proud = face.front && facing ? 0.05 : 0;
    const balconied = face.front && floors > 2 && rand() < (rich ? 0.8 : 0.42) ? (rand() * cols) | 0 : -1;
    // where a neighbour leans against this side only what rises over its roof can be seen
    const first = face.high ? Math.max(face.from, floors - 1) : face.from;
    const bays=[];
    for (let floor = 0; floor < floors; floor++) {
      if(!floor)section(-1);
      bays.push([]);
      const fy = level[floor], room = level[floor + 1] - fy;
      for (let c = 0; c < cols; c++) {
        const [wx, pitch] = places[c];
        const start=m.count;
        const left=c===0?-face.width/2:wx-pitch/2;
        const right=c===cols-1?face.width/2:wx+pitch/2;
        const middle=(left+right)*.5;
        if(floor){
          // Use the actual window pitch. Even a blind party wall needs
          // closed returns when the adjacent room comes down first.
          const trim=(side===1||side===2) ? .24 : 0;
          const a=left+(c===0?trim:0), b=right-(c===cols-1?trim:0);
          const id=c===0?storey(floor,side):panels.length;
          panels[id]=[floor-1,side,(a+b)*.5,(b-a)*.5];
          bays[floor].push(id);
          section(id);
          walling(m,(a+b)*.5,fy,-.12,b-a,endOf(floor)-fy,.24,wall,mat,face.width/2,face.depth,side===1||side===2?1:0);
          if(floor<first)continue;
        }
        const panel=()=>m.solid(start,'masonry',middle,ground*.5-.08,-.165,right-left,ground+.32,.33,0,building);
        if(floor===0){
          walling(m,middle,-.16,-.165,right-left,ground+.16,.33,wall,mat,face.width/2,face.depth,side===1||side===2?1:0);
          if(face.front&&facing)m.facade(face.width/2).slab(middle,-.2,0,right-left,ground+.1,.1,facing,LIME).facade(0);
          if(face.front&&plinth)m.slab(middle,-.2,0,right-left,plinth,.08,tone(wall,.6),MAT.plaster);
          if(first>0){panel();continue;}
        }
        if (floor === 0 && face.front) {
          m.push([0, 0, proud]);
          if (c === door) {
            const dc = tone(spec.shutter || [0.16, 0.085, 0.04], 0.6 + rand() * 0.7);
            const civic=Math.abs(Math.round(x*.211+z*.319))%16;
            let edge=.75;
            if(own()<.46 && ground>2.75) {
              const wide=Math.min(1.45,pitch*.5);
              edge=wide*.5+.37;
              archway(m,own,wx,wide,1.68+own()*.12,spec.frame,dc);
            } else {
              m.slab(wx, 0, 0.03, 1.5, 2.6, 0.12, spec.frame, MAT.dressed);
              m.slab(wx, 2.6, 0.08, 1.66, 0.09, 0.2, spec.frame, MAT.dressed, true);
              m.plate(wx, 0, 0.1, 1.1, 2.35, dc, MAT.wood);
              doorway(m,wx,dc,civic);
              m.slab(wx-.38,.93,.132,.076,.265,.048,IRON,MAT.metal);
              m.rod([wx-.39,1.11,.17],[wx-.22,1.11,.17],.022,[.51,.32,.09],MAT.metal);
            }
            if(pitch*.5>edge+.2) {
              const px=wx+edge+.16, rooms=own();
              enamel(m,px,1.62,.022,.23,.23,MAT.direction,civic,'number');
              if(rooms<(rich?.42:.18) && pitch*.5>edge+.36) enamel(m,px+.14,1.93,.024,.54,.27,MAT.direction,rooms<.12?1:0,'rooms');
            }
            m.slab(wx, -0.3, 0.3, 1.6, 0.42, 0.6, STONE, MAT.dressed);
            if (detail > 0.5 && rand() < 0.6) pot(m, rand, wx + (rand() < 0.5 ? -1 : 1), 0, 0.35, 0.8 + rand() * 0.7);
          } else if (shop) {
            // an arch or a wide shop front, dark inside
            m.slab(wx, 0, 0.02, pitch * 0.8, 2.85, 0.1, spec.frame, MAT.dressed);
            const covered=rand()<.7;
            shopFront(m, wx, pitch * 0.68,covered);
            if (covered) awning(m, rand, wx, 3.15, pitch * 0.86);
          } else if (rand() < 0.75) window_(m, rand, wx, 0.95, { ...spec, w: Math.min(spec.w, pitch * 0.5), h: spec.h * 0.8 });
          m.pop();
          panel();
          continue;
        }
        // the outside stair has this flank: only what is clear of its rail keeps a window
        if (o.stair && side === (o.stair > 0 ? 1 : 2) && (!floor || floor === 1 && Math.abs(-o.stair * wx + 0.75) < 1.95)) {if(!floor)panel();continue;}
        if (rand() < face.gap * (rich ? 0.4 : 1)) {if(!floor)panel();continue;}
        // no window where the street climbs along the flank and would bury its sill
        if (!floor && [-0.5, 0, 0.5].some((e) => { const p = new Vector3(wx + e, 0, 0.35).applyMatrix4(m.matrix); return groundHeight(p.x, p.z) > p.y + 0.5; })) {panel();continue;}
        // a column of stairs or kitchens has small windows set between the floors; others are tall, others square
        const stair = kinds[c] < (rich ? 0.08 : 0.17), attic = floor === floors - 1 && floors > 2;
        const tall = c === balconied && floor > 0 && floor < floors - 1 + (rand() < 0.5 ? 1 : 0);
        const ww = Math.min(spec.w * (kinds[c] > 0.8 ? 1.25 : 1), pitch * 0.5);
        if (tall) {
          window_(m, rand, wx, fy + 0.16, { ...spec, h: Math.min(2.15, room - 0.5), flowers: 0 });
          balcony(m, rand, wx, fy, Math.min(pitch * 1.05, 2.3), spec);
          o.spots?.push(new Vector3(wx, fy + 0.13, 0.62).applyMatrix4(m.matrix));
          if (rand() < 0.1 * detail) laundry(m, rand, [wx - 0.95, fy + 1.02, 1.04], [wx + 0.95, fy + 1.02, 1.04]);
          else if (rand() < 0.5 * detail) leaves(m, rand, wx, fy + 0.9, 0.98, 0.9, 0.25, 0.16, 16, 0.3, spec.bloom);
        } else if (stair) window_(m, rand, wx, fy + 1.25, { ...spec, w: 0.55, h: 0.75, shutter: null, lintel: false, flowers: 0 });
        else {
          const wh = attic ? Math.min(spec.h * 0.72, room - 1.15) : Math.min(spec.h * (floor === 1 ? 1.1 : 1), room - 1.05);
          window_(m, rand, wx + (rand() - 0.5) * 0.12, fy + (attic ? 0.85 : 0.78), { ...spec, w: ww, h: wh });
        }
        if(!floor)panel();
      }
    }
    // Keep fittings with their actual wall, splitting the drainpipes at the joints.
    const fitted=(y,x=0)=>{
      if(floors===1)return roofPart;
      const f=Math.max(1,Math.min(floors-1,level.filter(v=>v<=y).length-1));
      return bays[f].find(i=>x<=panels[i][2]+panels[i][3])??bays[f].at(-1);
    };
    section(storey(1,side));
    const pipe = [[0.2, 0.12, 0.08], [0.24, 0.24, 0.22], [0.42, 0.39, 0.32]][(rand() * 3) | 0];
    if (rand() < (face.front ? 0.6 : 0.36)) {
      const px = (rand() < 0.5 ? -1 : 1) * (face.width / 2 - 0.16), low = face.high ? level[floors - 1] - 1 : -0.2;
      let start=low;
      for(const end of [...level.slice(2,-1),h-.15]){
        if(end<=start)continue;
        section(fitted((start+end)*.5,px));
        m.rod([px,start,.07],[px,end,.07],.075,pipe,MAT.paint);
        start=end;
      }
      for(let k=Math.max(low,0)+1;k<h-.5;k+=1.9){
        section(fitted(k,px));
        m.box(px,k,.06,.13,.05,.13,pipe,MAT.paint);
      }
    }
    if (detail > 0.5 && rand() < 0.2) {
      const cy = level[Math.max(1, floors - 1)] - 0.12 - rand() * 0.2, n = 5;
      section(fitted(cy));
      for (let k = 0; k < n; k++) {
        const at = (f) => [-face.width / 2 + face.width * f, cy - 0.05 * Math.sin(f * Math.PI * 4) ** 2, 0.035];
        m.rod(at(k / n), at((k + 1) / n), 0.013, WIRE, MAT.paint);
      }
      const dx = (rand() - 0.5) * face.width * 0.9;
      m.rod([dx, cy, 0.035], [dx, face.high ? cy - 1 : 0.4, 0.035], 0.013, WIRE, MAT.paint);
    }
    if (detail > 0.5 && !face.front) for (let k = 0; k < 3; k++) {
      if (rand() < 0.5) continue;
      const vx = (rand() - 0.5) * (face.width - 1), vy = level[floors - 1] - 1 + rand() * (h - level[floors - 1]);
      section(fitted(vy,vx));
      m.slab(vx, vy, 0.02, 0.24, 0.18, 0.04, tone(wall, 0.45), MAT.metal);
    }
    section(fitted(ground));
    if (face.front && !shop && rand() < 0.14) awning(m, rand, 0, ground - 0.1, w * 0.6, 1.2);
    if (face.front && detail > 0.5 && floors > 1 && rand() < 0.06) {
      const ly = level[1 + ((rand() * (floors - 1)) | 0)] + fh * 0.75;
      section(fitted(ly));
      if (ly < h - 0.5) laundry(m, rand, [-w / 2 + 0.2, ly, 0.5], [w / 2 - 0.2, ly, 0.5]);
    }
    m.pop();
  });
  section(storey(1,0));
  if (detail > 0.5 && rand() < 0.13) creeper(m, rand, (rand() < 0.5 ? -1 : 1) * (w / 2 - 0.5), h * (0.4 + rand() * 0.3), front, rand() < 0.65 ? BLOOMS[0] : GREEN);
  if (deep > 6) for (const s of [-1, 1]) leaves(m, rand, s * (w / 2 + 0.5), 0.1, front + 1.2, 1.3, 0.8, 0.8, 34, 0.5, rand() < 0.2 ? pick(rand, BLOOMS) : GREEN);
  m.completeHouse(shell,building);
  const leafs = tone(spec.shutter || [0.16, 0.085, 0.04], 0.9);
  if (o.stair && floors > 1) balatura(m, o.stair, w, d, level[1], wall, spec.frame, leafs);
  if (o.vine) {
    // against the flank away from the stair, or over the terrace in front
    m.push([0, 0, 0], (o.vine * Math.PI) / 2);
    odrina(m, own, -d * 0.36, d * 0.3, w / 2, w / 2 + 2.6, wall);
    m.pop();
  } else if (o.arbour) odrina(m, own, -w * 0.36, w * 0.36, front, front + 1.72, wall, -0.3, false);
  m.pop();
  m.setWear(0.3, 8);
  return h;
}
