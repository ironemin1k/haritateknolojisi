// The small things that make a harbour look lived in: leaves and blossom, laundry, pots, nets, creels,
// barrels, upturned skiffs, café tables, market stalls, people.
import { MAT } from './mesher.js';
import { rng } from '../core/math.js';

export const BLOOMS = [[0.62, 0.015, 0.19], [0.62, 0.015, 0.19], [0.72, 0.035, 0.025], [0.85, 0.46, 0.015], [0.8, 0.72, 0.62], [0.28, 0.07, 0.48]];
export const GREEN = [0.07, 0.14, 0.022];
const IRON = [0.035, 0.032, 0.03];
const WOOD = [0.33, 0.19, 0.085];
const CLOTHES = [[0.82, 0.8, 0.74], [0.82, 0.8, 0.74], [0.5, 0.07, 0.05], [0.05, 0.13, 0.3], [0.66, 0.5, 0.2], [0.09, 0.24, 0.22], [0.36, 0.42, 0.5], [0.12, 0.12, 0.14]];

export const pick = (rand, list) => list[(rand() * list.length) | 0];
export const tone = (c, k) => c.map((v) => v * k);

/** A loose cluster of small leaf cards inside an ellipsoid. `tint` is the blossom colour; GREEN for plain leaves. */
export function leaves(m, rand, x, y, z, rx, ry, rz, count, size, tint) {
  for (let i = 0; i < count; i++) {
    const a = rand() * 6.283, b = Math.acos(rand() * 2 - 1), d = 0.35 + rand() * 0.65;
    const cx = x + Math.sin(b) * Math.cos(a) * rx * d, cy = y + Math.cos(b) * ry * d, cz = z + Math.sin(b) * Math.sin(a) * rz * d;
    const yaw = rand() * 6.283, tilt = (rand() - 0.5) * 2.2;
    const s = size * (0.7 + rand() * 0.7) * 0.5;
    const ux = Math.cos(yaw) * s, uz = Math.sin(yaw) * s;
    const vx = -Math.sin(yaw) * Math.sin(tilt) * s, vy = Math.cos(tilt) * s, vz = Math.cos(yaw) * Math.sin(tilt) * s;
    m.face([
      [cx - ux - vx, cy - vy, cz - uz - vz], [cx + ux - vx, cy - vy, cz + uz - vz],
      [cx + ux + vx, cy + vy, cz + uz + vz], [cx - ux + vx, cy + vy, cz - uz + vz],
    ], tint, MAT.leaf);
  }
}

export function pot(m, rand, x, y, z, s = 1) {
  const initial=m.count;
  const clay = tone([0.48, 0.17, 0.065], 0.7 + rand() * 0.6);
  m.lathe(x, z, [[0.13 * s, y], [0.235 * s, y + 0.36 * s], [0.28 * s, y + 0.37 * s], [0.285 * s, y + 0.43 * s], [0.245 * s, y + 0.43 * s], [0.02, y + 0.4 * s]], 12, (k) => (k > 3 ? [0.07, 0.05, 0.035] : clay), MAT.dressed);
  leaves(m, rand, x, y + 0.62 * s, z, 0.34 * s, 0.3 * s, 0.34 * s, 11, 0.32 * s, rand() < 0.55 ? pick(rand, BLOOMS) : GREEN);
  m.solid(initial,'pot',x,y+.24*s,z,.52*s,.52*s,.52*s);
}

/** One hanging piece of cloth: pegged along the top, falling in soft folds. at(f, g) is across 0..1 and down 0..1. */
function drape(m, rand, at, color, cols, rows) {
  const P = [], N = [];
  for (let j = 0; j <= rows; j++) for (let i = 0; i <= cols; i++) {
    const f = i / cols, g = j / rows, e = 0.02, p = at(f, g), u = at(f + e, g), v = at(f, g + e);
    const a = [u[0] - p[0], u[1] - p[1], u[2] - p[2]], b = [p[0] - v[0], p[1] - v[1], p[2] - v[2]];
    P.push(p);
    N.push([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]);
  }
  for (const n of N) { const l = Math.hypot(...n) || 1; n[0] /= l; n[1] /= l; n[2] /= l; }
  for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
    const k = j * (cols + 1) + i, q = [k + cols + 1, k + cols + 2, k + 1, k];
    m.face(q.map((v) => P[v]), color, MAT.cloth, q.map((v) => N[v]));
  }
}

const LINEN = [[0.7, 0.68, 0.62], [0.66, 0.64, 0.6], [0.6, 0.55, 0.46], [0.42, 0.48, 0.54], [0.56, 0.44, 0.38]];
/** Washing on a line between two points at the same height: sheets, towels, shirts and trousers. */
/** Every house as it is built: middle, turn, half width, half depth, foot and eave. */
export const standing = [];
/** The eave of the wall this point is up against, or nothing. */
const eaveAt = ([x, , z]) => Math.max(-99, ...standing.filter(([hx, hz, rot, w, d]) => {
  const dx = x - hx, dz = z - hz, c = Math.cos(rot), s = Math.sin(rot);
  return Math.abs(dx * c - dz * s) < w + 1.3 && Math.abs(dx * s + dz * c) < d + 1.3;
}).map((h) => h[6]));

export function laundry(m, shared, a, b) {
  const rand = rng(Math.floor(shared() * 1e9));
  if (!m.stack.length && Math.hypot(b[0] - a[0], b[2] - a[2]) > 6) {
    // a line right across a street is tied to a wall at either end, a little lower if need be, or it is not there
    const y = Math.min(a[1], eaveAt(a) - 0.3, eaveAt(b) - 0.3);
    if (a[1] - y > 0.8) return;
    a = [a[0], y, a[2]]; b = [b[0], y, b[2]];
  }
  const dx = b[0] - a[0], dz = b[2] - a[2], len = Math.hypot(dx, dz), ux = dx / len, uz = dz / len;
  const sag = (s) => Math.sin((s / len) * Math.PI) * Math.min(0.3, len * 0.025);
  for (let k = 0; k < 5; k++) {
    const p = (len * k) / 5, q = (len * (k + 1)) / 5;
    m.rod([a[0] + ux * p, a[1] - sag(p), a[2] + uz * p], [a[0] + ux * q, a[1] - sag(q), a[2] + uz * q], 0.014, IRON, MAT.metal);
  }
  let s = 0.15 + rand() * 0.3;
  while (s < len - 0.5) {
    const kind = rand(), room = len - s - 0.1, wind = (rand() - 0.35) * 0.4, ph = rand() * 6.3, n = 1.5 + rand() * 1.5;
    const piece = (s0, w, h, taper, lean = 0, top = 0, whole = h) => (f, g) => {
      // gathers start at the pegs and open out on the way down
      const along = s0 + w * (0.5 + (f - 0.5) * (1 + taper * g)) + lean * g;
      const hang = (top + h * g) / whole;
      const out = wind * hang * hang + Math.sin(((along - s) / 0.5) * Math.PI * n + ph + hang * 0.7) * 0.045 * (0.25 + hang) + Math.sin(along * 9 + ph * 2 + hang * 3) * 0.012;
      const y = a[1] - sag(Math.min(along, len)) - top - h * g - (1 - g) * 0.03 * Math.sin(f * Math.PI);
      return [a[0] + ux * along - uz * out, y, a[2] + uz * along + ux * out];
    };
    let w;
    if (kind < 0.36) {
      w = Math.min(0.9 + rand() * 0.6, room);
      drape(m, rand, piece(s, w, 0.85 + rand() * 0.45, -0.06), tone(pick(rand, LINEN), 0.8 + rand() * 0.2), 9, 4);
    } else if (kind < 0.6) {
      w = Math.min(0.42 + rand() * 0.2, room);
      drape(m, rand, piece(s, w, 0.6 + rand() * 0.3, 0), tone(rand() < 0.6 ? pick(rand, LINEN) : pick(rand, CLOTHES), 0.7 + rand() * 0.2), 5, 3);
    } else if (kind < 0.84) {
      // a shirt hung by its hem: body, and two sleeves dangling
      w = Math.min(0.52, room);
      const c = tone(rand() < 0.5 ? pick(rand, LINEN) : pick(rand, CLOTHES), 0.62 + rand() * 0.25);
      drape(m, rand, piece(s, w, 0.64, -0.12), c, 5, 3);
      drape(m, rand, piece(s + 0.03, 0.13, 0.4, -0.2, -0.07, 0.42, 0.64), c, 2, 2);
      drape(m, rand, piece(s + w - 0.16, 0.13, 0.4, -0.2, 0.07, 0.42, 0.64), c, 2, 2);
    } else {
      w = Math.min(0.46, room);
      const c = pick(rand, [[0.05, 0.07, 0.13], [0.1, 0.1, 0.1], [0.22, 0.17, 0.11]]);
      drape(m, rand, piece(s, w, 0.28, 0, 0, 0, 0.97), c, 4, 1);
      drape(m, rand, piece(s, w * 0.48, 0.72, -0.2, 0, 0.25, 0.97), c, 2, 3);
      drape(m, rand, piece(s + w * 0.52, w * 0.48, 0.72, -0.2, 0, 0.25, 0.97), c, 2, 3);
    }
    s += w + 0.06 + rand() * 0.45;
  }
}

export function person(m, rand, x, y, z, seated = false) {
  const shirt = tone(pick(rand, CLOTHES), 0.5 + rand() * 0.3), legs = pick(rand, [[0.035, 0.048, 0.09], [0.12, 0.1, 0.07], [0.028, 0.028, 0.032]]);
  const skin = tone([0.45, 0.24, 0.14], 0.65 + rand() * 0.6);
  const hair = tone([0.07, 0.04, 0.02], 0.4 + rand() * 1.6);
  m.push([x, y - (seated ? 0.36 : 0), z], rand() * 6.283, 0.9 + rand() * 0.1);
  const stride = (rand() - 0.5) * 0.4;
  for (const s of [-1, 1]) {
    m.rod([s * 0.09, 0.86, 0], [s * 0.11, 0.44, seated ? 0.4 : (s * stride) / 2], 0.14, legs, MAT.cloth);
    m.rod([s * 0.11, 0.44, seated ? 0.4 : (s * stride) / 2], [s * 0.12, 0, seated ? 0.44 : s * stride], 0.11, legs, MAT.cloth);
    m.rod([s * 0.18, 1.36, 0], [s * 0.25, 1.08, (rand() - 0.5) * 0.12], 0.085, shirt, MAT.cloth);
    m.rod([s * 0.25, 1.08, 0], [s * 0.26, 0.8, (rand() - 0.4) * 0.22], 0.065, skin, MAT.cloth);
  }
  m.lathe(0, 0, [[0.12, 0.82], [0.14, 0.98], [0.12, 1.08], [0.18, 1.3], [0.17, 1.38], [0.06, 1.45]], 7, shirt, MAT.cloth);
  m.lathe(0, 0, [[0.045, 1.43], [0.05, 1.5], [0.1, 1.55], [0.11, 1.63], [0.07, 1.7]], 7, skin, MAT.cloth);
  if (rand() < 0.3) m.lathe(0, 0, [[0.2, 1.66], [0.1, 1.69], [0.08, 1.77], [0.01, 1.78]], 8, [0.6, 0.48, 0.27], MAT.cloth);
  else m.lathe(0, 0, [[0.105, 1.62], [0.115, 1.68], [0.07, 1.74], [0.01, 1.75]], 7, hair, MAT.cloth);
  m.pop();
}

/** A tumbled heap of fishing net with its floats. */
export function netHeap(m, rand, x, y, z) {
  const initial=m.count;
  const base = pick(rand, [[0.04, 0.13, 0.11], [0.05, 0.08, 0.12], [0.19, 0.12, 0.055], [0.1, 0.13, 0.05], [0.17, 0.1, 0.05]]);
  for (let k = 0; k < 4; k++) {
    const cx = x + (rand() - 0.5) * 1.5, cz = z + (rand() - 0.5) * 1.1;
    const r = 0.4 + rand() * 0.55, h = 0.15 + rand() * 0.38, n = 9;
    const ring = Array.from({ length: n }, (_, i) => {
      const a = (i / n) * 6.283, rr = r * (0.65 + rand() * 0.7);
      return [cx + Math.cos(a) * rr, y + 0.02, cz + Math.sin(a) * rr];
    });
    const mid = ring.map(([px, , pz]) => [cx + (px - cx) * 0.6 + (rand() - 0.5) * 0.2, y + h * (0.5 + rand() * 0.7), cz + (pz - cz) * 0.6]);
    const col = tone(base, 0.7 + rand() * 0.8);
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n;
      m.face([ring[j], ring[i], mid[i], mid[j]], col, MAT.net);
      m.face([mid[j], mid[i], [cx, y + h, cz]], col, MAT.net);
    }
  }
  for (let k = 0; k < 5; k++) {
    const fx = x + (rand() - 0.5) * 1.8, fz = z + (rand() - 0.5) * 1.4, fy = y + 0.1 + rand() * 0.35;
    m.lathe(fx, fz, [[0.01, fy], [0.13, fy + 0.07], [0.13, fy + 0.17], [0.01, fy + 0.24]], 10, rand() < 0.7 ? [0.5, 0.19, 0.06] : [0.8, 0.76, 0.62], MAT.paint);
  }
  m.solid(initial,'net',x,y+.18,z,1.95,.37,1.7);
}

/** Lobster creels stacked any old how. */
export function creels(m, rand, x, y, z) {
  const n = 2 + ((rand() * 5) | 0);
  for (let i = 0; i < n; i++) {
    const level = i < 3 ? 0 : 1;
    const initial=m.count;
    m.push([x + ((i % 3) - 1) * 0.78 + (rand() - 0.5) * 0.15, y + level * 0.46, z + (rand() - 0.5) * 0.2], (rand() - 0.5) * 0.6);
    const c = tone(WOOD, 0.7 + rand() * 0.8);
    const X = 0.33, Y = 0.42, Z = 0.45;
    for (const sx of [-X, X]) {
      for (const sz of [-Z, Z]) m.rod([sx, 0, sz], [sx, Y, sz], 0.05, c, MAT.wood);
      for (const sy of [0.04, Y]) m.rod([sx, sy, -Z], [sx, sy, Z], 0.05, c, MAT.wood);
    }
    for (const sz of [-Z, -Z / 3, Z / 3, Z]) m.rod([-X, Y, sz], [X, Y, sz], 0.04, c, MAT.wood);
    m.box(0, 0.03, 0, X * 1.6, Y * 0.62, Z * 1.6, [0.045, 0.1, 0.09], MAT.net);
    m.solid(initial,'creel',0,Y/2,0,2*X,Y,2*Z);
    const parts=Array.from({length:12},(_,j)=>['timber',16*j,16]);
    parts.push(['timber',192,m.count-initial-192]);
    m.solids.at(-1).push(parts);
    m.pop();
  }
}

export function barrel(m, rand, x, y, z) {
  const initial=m.count;
  const c = rand() < 0.3 ? pick(rand, [[0.04, 0.12, 0.3], [0.5, 0.08, 0.03]]) : tone(WOOD, 0.7 + rand() * 0.6);
  const parts=[], n=16;
  m.push([x,y,z]);
  // Each stave keeps its grain and two iron straps when the hoops burst.
  for(let i=0;i<n;i++){
    const first=m.count;
    const wood=tone(c,.90+.13*Math.cos(i*2.35));
    m.lathe(0,0,[[.268,0],[.308,.125],[.335,.32],[.337,.48],[.32,.66],[.27,.84]],n,wood,MAT.wood,i,i+1);
    for(const [h,r,tilt] of [[.11,.309,.013],[.68,.32,-.014]]){
      m.lathe(0,0,[[r-.01,h-.007],[r,h],[r+tilt,h+.052],[r+tilt-.012,h+.056]],n,IRON,MAT.metal,i,i+1);
    }
    const a=(i+.5)*Math.PI*2/n;
    for(const [r,h] of [[.316,.136],[.313,.706]])
      m.rod([Math.sin(a)*r,h,Math.cos(a)*r],[Math.sin(a)*(r+.009),h,Math.cos(a)*(r+.009)],.014,tone(IRON,1.8),MAT.metal);
    parts.push(['timber',first-initial,m.count-first]);
  }
  for(const y0 of [.003,.812]){
    const first=m.count;
    m.lathe(0,0,[[.001,y0],[.27,y0],[.27,y0+.025],[.001,y0+.025]],n,tone(c,.83),MAT.wood);
    parts.push(['timber',first-initial,m.count-first]);
  }
  m.solid(initial,'barrel',0,.42,0,.674,.84,.674);
  m.solids.at(-1).push(parts);
  m.pop();
}

export function crates(m, rand, x, y, z) {
  const n = 2 + ((rand() * 4) | 0);
  for (let i = 0; i < n; i++) {
    const initial=m.count,parts=[];
    const up = i > 2 ? 0.42 : 0;
    m.push([x + (i % 3) * 0.66 - 0.66 + (rand() - 0.5) * 0.2, y + up, z + (rand() - 0.5) * 0.35], (rand() - 0.5) * 0.9);
    const c = rand() < 0.35 ? pick(rand, [[0.04, 0.16, 0.42], [0.75, 0.2, 0.03], [0.62, 0.6, 0.55]]) : tone([0.42, 0.27, 0.12], 0.7 + rand() * 0.6);
    const plank=(x0,y0,z0,w,h,d,t)=>{
      const first=m.count;
      m.box(x0,y0,z0,w,h,d,tone(c,t),MAT.wood,{bottom:true});
      parts.push(['timber',first-initial,m.count-first]);
    };
    plank(0,0,0,.61,.04,.50,.79);
    for(const side of [-1,1]){
      for(let j=0;j<3;++j){
        plank(0,.041+j*.128,.239*side,.614,.105,.026,.81+.11*j);
        plank(.291*side,.041+j*.128,0,.032,.105,.457,1.07-.093*j);
      }
      for(const end of [-1,1])plank(.255*end,.035,.204*side,.045,.36,.044,.69);
    }
    m.solid(initial,'fishbox',0,.2,0,.614,.40,.504);
    m.solids.at(-1).push(parts);
    m.pop();
  }
}

export function ropeCoil(m, rand, x, y, z) {
  const start=m.count;
  const c = tone([0.5, 0.37, 0.18], 0.6 + rand() * 0.7);
  for (let i = 0; i < 3; i++) {
    const r = 0.46 - i * 0.11, h = y + 0.02 + i * 0.045;
    m.lathe(x, z, [[r + 0.055, h], [r, h + 0.08], [r - 0.055, h]], 12, c, MAT.cloth);
  }
  m.solid(start,'rope',x,y+.095,z,.97,.19,.97);
}

/** A small open boat, hull up on the stones or afloat. */
export function skiff(m, rand, x, y, z, rot, upturned) {
  const paint = pick(rand, [[0.78, 0.76, 0.7], [0.04, 0.17, 0.36], [0.55, 0.06, 0.03], [0.05, 0.28, 0.25], [0.8, 0.55, 0.08]]);
  const L = 3.4 + rand() * 1.2, N = 9;
  m.push([x, y, z], rot);
  const station = (i) => {
    const s = i / N;
    const beam = 0.74 * (s > 0.5 ? Math.sqrt(Math.max(0.003, 1 - ((s - 0.5) / 0.5) ** 2)) : 0.72 + 0.28 * Math.sin(s * Math.PI));
    const sheer = 0.5 + 0.28 * (2 * s - 1) ** 2;
    const f = (h) => (upturned ? sheer - h + 0.04 : h);
    return [[(s - 0.5) * L, f(0), beam * 0.15], [(s - 0.5) * L, f(0.2), beam * 0.8], [(s - 0.5) * L, f(sheer), beam]];
  };
  for (let i = 0; i < N; i++) {
    const a = station(i), b = station(i + 1);
    const mir = (p) => [p[0], p[1], -p[2]];
    for (let k = 0; k < 2; k++) {
      const col = k === 1 ? paint : tone([0.32, 0.07, 0.04], 1);
      m.face([a[k], b[k], b[k + 1], a[k + 1]], col, MAT.paint);
      m.face([mir(b[k]), mir(a[k]), mir(a[k + 1]), mir(b[k + 1])], col, MAT.paint);
    }
    m.face([a[0], mir(a[0]), mir(b[0]), b[0]], [0.32, 0.07, 0.04], MAT.paint);
    if (!upturned) for (const side of [1, -1]) m.rod([a[2][0], a[2][1], a[2][2] * side], [b[2][0], b[2][1], b[2][2] * side], 0.09, WOOD, MAT.wood);
  }
  const s = station(0);
  m.face([[s[2][0], s[2][1], -s[2][2]], [s[0][0], s[0][1], -s[0][2]], s[0], s[2]], paint, MAT.paint);
  if (!upturned) {
    for (const bx of [-L * 0.2, L * 0.1]) m.box(bx, 0.33, 0, 0.24, 0.06, 1.22, WOOD, MAT.wood);
    m.rod([-L * 0.3, 0.45, 0.3], [L * 0.32, 0.5, 0.12], 0.06, [0.55, 0.4, 0.2], MAT.wood);
  }
  m.pop();
}

function chair(m, rand, x, y, z, a, color) {
  // a bistro chair: thin splayed legs, a round seat, a bent hoop for a back
  m.push([x, y, z], a);
  for (const sx of [-1, 1]) {
    m.rod([sx * 0.15, 0.45, 0.14], [sx * 0.2, 0, 0.2], 0.024, color, MAT.metal);
    m.rod([sx * 0.15, 0.45, -0.13], [sx * 0.19, 0, -0.22], 0.024, color, MAT.metal);
  }
  m.lathe(0, 0, [[0.01, 0.435], [0.2, 0.44], [0.215, 0.455], [0.2, 0.47], [0.01, 0.462]], 14, color, MAT.metal);
  const hoop = (q, r, h) => [Math.cos(q) * r, 0.45 + Math.sin(q) * h, -0.15 - Math.sin(q) * 0.085];
  for (const [r, h] of [[0.185, 0.42], [0.1, 0.33]]) for (let i = 0; i < 7; i++) m.rod(hoop((i / 7) * Math.PI, r, h), hoop(((i + 1) / 7) * Math.PI, r, h), 0.022, color, MAT.metal);
  m.pop();
}

export function cafe(m, rand, x, y, z) {
  const initial=m.count;
  // plain canvas, as on every riva: cream and white, some navy or green
  const canvas = pick(rand, [[0.6, 0.56, 0.47], [0.64, 0.62, 0.56], [0.05, 0.085, 0.14], [0.56, 0.5, 0.38], [0.045, 0.1, 0.07]]);
  const stripe = tone(canvas, rand() < 0.5 ? 1 : 0.93);
  if (rand() < 0.8) {
    m.rod([x, y, z], [x, y + 2.5, z], 0.07, [0.6, 0.6, 0.58], MAT.metal);
    const n = 10, r = 1.35 + rand() * 0.45;
    for (let i = 0; i < n; i++) {
      const a0 = (i / n) * 6.283, a1 = ((i + 1) / n) * 6.283;
      const rim = (a) => [x + Math.cos(a) * r, y + 2.12, z + Math.sin(a) * r];
      const c = i % 2 ? canvas : stripe;
      m.face([rim(a1), rim(a0), [x, y + 2.68, z]], c, MAT.cloth);
      const lo = (a) => [x + Math.cos(a) * r * 1.01, y + 1.94, z + Math.sin(a) * r * 1.01];
      m.face([lo(a1), lo(a0), rim(a0), rim(a1)], c, MAT.cloth);
    }
    m.solid(initial,'parasol',x,y+1.24,z,.14,2.5,.14);
  }
  for (let t = 0; t < 2; t++) {
    const table=m.count;
    const dishes=[];
    const tx = x + (t ? 1.2 : -0.9) + (rand() - 0.5) * 0.4, tz = z + (rand() - 0.5) * 1.1;
    m.lathe(tx, tz, [[0.23, y], [0.21, y + 0.02], [0.045, y + 0.07], [0.028, y + 0.16], [0.026, y + 0.68], [0.09, y + 0.715]], 12, IRON, MAT.metal);
    m.lathe(tx, tz, [[0.3, y + 0.715], [0.335, y + 0.72], [0.34, y + 0.735], [0.33, y + 0.745], [0.01, y + 0.746]], 20, pick(rand, [[0.62, 0.6, 0.55], [0.36, 0.2, 0.1], [0.5, 0.5, 0.48]]), MAT.paint);
    // a bottle, a glass, two cups
    const on = (dx, dz, profile, color, kind) => {
      const start=m.count;
      m.lathe(tx+dx,tz+dz,profile.map(([r,h])=>[r,y+.746+h]),10,color,kind);
      dishes.push([profile.at(-1)[1]>.15?'bottle':'cup',start-table,m.count-start]);
    };
    if (rand() < 0.6) on(0.1, -0.07, [[0.037, 0], [0.037, 0.17], [0.014, 0.22], [0.014, 0.29], [0.002, 0.291]], [0.05, 0.11, 0.04], MAT.paint);
    for (const q of [0.4, 3.4]) on(Math.cos(q + t) * 0.2, Math.sin(q + t) * 0.2, [[0.055, 0.004], [0.02, 0.01], [0.034, 0.055], [0.03, 0.055], [0.002, 0.04]], [0.78, 0.76, 0.7], MAT.paint);
    m.solid(table,'bistro',tx,y+.38,tz,.67,.76,.67);
    m.solids.at(-1).push(dishes);
    const seat = pick(rand, [[0.05, 0.05, 0.048], [0.06, 0.16, 0.2], [0.3, 0.16, 0.07], [0.36, 0.35, 0.31]]);
    for (const s of [-1, 1]) {
      if (rand() < 0.2) continue;
      const cx = tx + s * 0.75, cz = tz + (rand() - 0.5) * 0.4;
      const start=m.count, angle=-s*1.5708 + (rand()-.5);
      chair(m, rand, cx, y, cz, angle, seat);
      m.solid(start,'chair',cx,y+.4,cz,.49,.84,.5,angle);
    }
  }
}

export function lampPost(m, x, y, z) {
  const initial=m.count;
  // cast iron: a fluted foot, a thin shaft with two collars, and a six-sided lantern that widens upward under a little roof
  m.lathe(x, z, [[0.15, y], [0.14, y + 0.12], [0.1, y + 0.2], [0.11, y + 0.5], [0.065, y + 0.62], [0.05, y + 0.7]], 10, IRON, MAT.metal);
  m.lathe(x, z, [[0.046, y + 0.7], [0.034, y + 2.9], [0.06, y + 2.93], [0.06, y + 2.98], [0.03, y + 3.02], [0.03, y + 3.2], [0.1, y + 3.28]], 8, IRON, MAT.metal);
  m.lathe(x, z, [[0.085, y + 3.29], [0.155, y + 3.68]], 6, [0.2, 0.15, 0.085], MAT.lamp);
  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * 6.2832, at = (r, h) => [x + Math.cos(a) * r, y + h, z + Math.sin(a) * r];
    m.rod(at(0.09, 3.28), at(0.16, 3.69), 0.018, IRON, MAT.metal);
  }
  m.lathe(x, z, [[0.155, y + 3.67], [0.2, y + 3.69], [0.13, y + 3.79], [0.06, y + 3.84], [0.055, y + 3.92], [0.015, y + 3.96], [0.004, y + 4.05]], 6, IRON, MAT.metal);
  m.solid(initial,'lamp',x,y+1.75,z,.23,3.65,.23);
}

export function stall(m, rand, x, y, z) {
  const initial=m.count, parts=[];
  let first=initial;
  const piece=kind=>{parts.push([kind,first-initial,m.count-first]);first=m.count;};
  const colors = [pick(rand, [[0.42, 0.06, 0.045], [0.06, 0.12, 0.2], [0.06, 0.14, 0.09]]), [0.68, 0.65, 0.57]];
  for (const sx of [-1.25,1.25]) for (const sz of [-.7,.7]) {
    m.rod([x+sx,y,z+sz],[x+sx,y+(sz>0?2.1:2.55),z+sz],.08,WOOD,MAT.wood);
    piece('timber');
  }
  // Shared nodes at the stripe seams. The last row hangs over the front.
  const canopy=(u,v)=>{
    const t=Math.min(1,v/5);
    return [x-1.45+u*.3625,y+2.58-.56*t-.082*Math.sin(.393*u)-.05*Math.sin(t*Math.PI)-(v===6?.17:0),
            z-.75+1.75*t+(v===6?.018:0)];
  };
  for(let j=0;j<6;j++)for(let i=0;i<8;i++){
    const quad=[canopy(i,j),canopy(i,j+1),canopy(i+1,j+1),canopy(i+1,j)];
    m.face(quad,colors[i%2],MAT.cloth);
    m.face(quad.reverse(),tone(colors[i%2],.8),MAT.cloth);
  }
  piece('canvas');
  const slat=(dx,dy,dz,w,h,d,k)=>{
    m.box(x+dx,y+dy,z+dz,w,h,d,tone(WOOD,k),MAT.wood,{bottom:true});
    piece('timber');
  };
  for(const sign of [-1,1]){
    for(const side of [-1,1])slat(sign*1.105,0,.15+side*.336,.087,.77,.087,.65);
    for(let j=0;j<3;j++)slat(0,.19+j*.19,.15+sign*.396,2.36,.173,.052,.85+j*.074);
  }
  for(let i=0;i<3;i++)slat((i-1)*.8,.77,.15,.793,.08,.86,.9);
  for(let i=0;i<4;i++)slat(i*.8-1.2,.85,.15,.028,.105,.86,1.15);
  for(const side of [-1,1])slat(0,.85,.15+side*.415,2.415,.083,.03,1.05);
  for (let i = 0; i < 46; i++) {
    // Keep three draws per fruit so unrelated town geometry is unchanged.
    const crate=i%3,col=Math.floor(i/3)%4,row=Math.floor(i/12);
    const fx=x+(crate-1)*.8+(col-1.5)*.181+(rand()-.5)*.019;
    const fz=z+.15+(row-1.5)*.182+(rand()-.5)*.018, fy=y+.85;
    const fruit=tone([[.84,.33,.02],[.17,.04,.085],[.36,.43,.05]][crate],.76+.38*rand());
    m.lathe(fx,fz,[[.008,fy],[.061,fy+.021],[.083,fy+.073],[.072,fy+.124],[.038,fy+.151],[.006,fy+.14]],9,fruit,MAT.paint);
    if(i%3!==0)m.rod([fx,fy+.142,fz],[fx+.013,fy+.173,fz+.006],.009,WOOD,MAT.wood);
    piece('fruit');
  }
  m.solid(initial,'stall',x,y+.52,z,2.58,1.05,1.48);
  m.solids.at(-1).push(parts);
}

// A single pair of angular cuts defines the visible stone and its contact.
// A rim breach releases water independently of the central column.
export function basinRing(m,group,n,profile,r,inner,water,stone) {
  const mid=(r+inner)*.5;
  for(let i=0;i<n;i++){
    const start=m.count, a=(i+.5)*2*Math.PI/n;
    m.lathe(0,0,profile,n,tone(stone,1+.055*Math.cos(i*45)),MAT.dressed,i,i+1);
    for(const j of [i,i+1]){
      const theta=j*2*Math.PI/n;
      const edge=profile.map(([d,y])=>[Math.sin(theta)*d,y,Math.cos(theta)*d]);
      edge.push([Math.sin(theta)*inner,profile[0][1],Math.cos(theta)*inner]);
      m.face(j===i?edge:edge.reverse(),tone(stone,.73),MAT.dressed);
    }
    m.solid(start,'rim',Math.sin(a)*mid,.39,Math.cos(a)*mid,2*mid*Math.sin(Math.PI/n),.86,r-inner,a,group);
  }
  const pool=m.count;
  m.lathe(0,0,[[inner,water],[.01,water]],n,[.052,.198,.18],MAT.metal);
  m.solid(pool,'pool',0,water,0,inner*2,.012,inner*2,0,group);
}

/** A string of little flags in red, white and blue sagging between two points. */
export function bunting(m, rand, a, b) {
  const n = Math.max(4, Math.round(Math.hypot(b[0] - a[0], b[2] - a[2]) / 0.55));
  const at = (f) => [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f - Math.sin(f * Math.PI) * 0.7, a[2] + (b[2] - a[2]) * f];
  for (let i = 0; i < n; i++) {
    const p = at(i / n), q = at((i + 1) / n), mid = at((i + 0.5) / n);
    m.rod(p, q, 0.025, IRON, MAT.metal);
    m.face([p, [mid[0], mid[1] - 0.42, mid[2]], q], [[0.66, 0.05, 0.05], [0.76, 0.74, 0.68], [0.05, 0.12, 0.38]][i % 3], MAT.cloth);
    rand();
  }
}

/** A garden tree: fig, lemon or oleander. */
export function gardenTree(m, rand, x, y, z, big = 1) {
  const start=m.count;
  const h = (1.6 + rand() * 1.6) * big, r = (0.9 + rand() * 1.1) * big, bark = [0.12, 0.08, 0.045];
  const top = [x + (rand() - 0.5) * 0.5, y + h, z + (rand() - 0.5) * 0.5], tint = rand() < 0.12 ? pick(rand, [[0.9, 0.6, 0.02], [0.7, 0.04, 0.2], [0.85, 0.3, 0.02]]) : GREEN;
  m.rod([x, y - 0.5, z], top, 0.17 * Math.sqrt(big), bark, MAT.wood);
  // a crown of several rounded masses with gaps between them, each carried by its own limb
  const n = 4 + ((rand() * 3) | 0);
  for (let i = 0; i < n; i++) {
    const a = (i / n) * 6.283 + rand(), out = i ? r * (0.35 + rand() * 0.3) : 0, k = r * (0.5 + rand() * 0.2), c = [top[0] + Math.cos(a) * out, top[1] + r * (i ? 0.1 + rand() * 0.55 : 0.75), top[2] + Math.sin(a) * out];
    m.rod(top, c, 0.07 * Math.sqrt(big), bark, MAT.wood);
    leaves(m, rand, c[0], c[1], c[2], k, k * 0.8, k, Math.round(52 * k + 26), 0.36 + 0.08 * big, tint);
  }
  const diameter=.17*Math.sqrt(big);
  m.solid(start,'garden',x,y+h*.5,z,diameter,h,diameter);
  const e=m.matrix.elements, dx=top[0]-x, dz=top[2]-z;
  m.solids.at(-1).push(e[0]*dx+e[8]*dz,e[2]*dx+e[10]*dz);
}

/** Points in the order that makes the face look away from the middle of its stone. */
function outward(q) {
  const [a, b, c] = q, u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], v = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
  const out = (u[1] * v[2] - u[2] * v[1]) * a[0] + (u[2] * v[0] - u[0] * v[2]) * a[1] + (u[0] * v[1] - u[1] * v[0]) * a[2];
  return out < 0 ? q.reverse() : q;
}

/** Where a loose stone comes to rest: heel in the ground on its low side, null where it is too steep to lie. */
export function seat(bed, x, z, s) {
  const r = Math.max(0.12, s * 0.42), a = bed(x - r, z), b = bed(x + r, z), c = bed(x, z - r), d = bed(x, z + r);
  return Math.hypot(b - a, d - c) > r * 1.9 ? null : Math.min(a, b, c, d, bed(x, z)) + s * 0.14;
}

/** A rough block of rock: corners knocked off, tipped whichever way it came to rest. No height, no stone, but the same draws. */
export function boulder(m, rand, x, y, z, s) {
  if (y === null) { for (let i = 0; i < 49; i++) rand(); return; }
  const initial=m.count;
  const sx = s * (0.8 + rand() * 0.5), sy = s * (0.6 + rand() * 0.35), sz = s * (0.75 + rand() * 0.5);
  const a = (rand() - 0.5) * 1.3, b = (rand() - 0.5) * 1.3, ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b);
  const at = (p) => { const X = p[0] * ca - p[1] * sa, Y = p[0] * sa + p[1] * ca; return [X, Y * cb - p[2] * sb, Y * sb + p[2] * cb]; };
  const col = tone([0.4, 0.385, 0.34], 0.7 + rand() * 0.45);
  m.push([x, y, z], rand() * 6.28);
  // each corner of the box is cut to a triangle, by a different amount, and every face becomes an eight-sided one
  const cut = Array.from({ length: 8 }, () => [0, 1, 2].map(() => 0.16 + rand() * 0.34));
  const p = (i, axis) => at([0, 1, 2].map((k) => { const side = i >> k & 1 ? 0.5 : -0.5; return (side - (k === axis ? Math.sign(side) * cut[i][k] : 0)) * [sx, sy, sz][k]; }));
  for (let axis = 0; axis < 3; axis++) {
    const u = (axis + 1) % 3, v = (axis + 2) % 3;
    for (const side of [0, 1]) {
      const c = [[0, 0], [1, 0], [1, 1], [0, 1]].map(([i, j]) => side << axis | i << u | j << v);
      const ring = [p(c[0], v), p(c[0], u), p(c[1], u), p(c[1], v), p(c[2], v), p(c[2], u), p(c[3], u), p(c[3], v)];
      for (const [i, j, k, l] of [[0, 1, 2, 3], [0, 3, 4, 7], [4, 5, 6, 7]]) m.face(outward([ring[i], ring[j], ring[k], ring[l]]), tone(col, 0.94 + rand() * 0.12), MAT.rock);
    }
  }
  for (let i = 0; i < 8; i++) {
    m.face(outward([p(i, 0), p(i, 1), p(i, 2)]), col, MAT.rock);
  }
  m.pop();
  m.solid(initial,'rock',x,y,z,sx*.82,sy*.84,sz*.82);
}
