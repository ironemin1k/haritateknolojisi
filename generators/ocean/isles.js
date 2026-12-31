// The archipelago: long limestone islands one behind another across the southern horizon, a wooded islet in the
// channel and a lighthouse on a bare rock. One still mesh beyond the playable water, so nothing here is solid.
import * as THREE from 'three/webgpu';
import { wgslFn, texture, sampler, attribute, positionWorld } from 'three/tsl';
import { U } from '../core/uniforms.js';
import { clamp, lerp, smoothstep, noise2, fbm2, rng } from '../core/math.js';
import { skyLib } from '../sky/lib.js';

// x0..x1 along the coast, z of the spine at mid length and its drift per metre, half width, height,
// q: how early the ends rise (low = a long level back), bare: stone against macchia, n/m: samples along and across
export const ISLES = [
  { x0: -1500, x1: 11500, z: 6500, k: .055, w: 980, h: 440, q: .42, bare: .40, seed: 3, n: 460, m: 26 },
  { x0: -14500, x1: -2300, z: 8700, k: -.07, w: 1750, h: 660, q: .36, bare: .52, seed: 11, n: 400, m: 26 },
  { x0: -5600, x1: 4200, z: 12900, k: .02, w: 1300, h: 540, q: .62, bare: .46, seed: 23, n: 230, m: 16 },
  { x0: 8200, x1: 18500, z: 10800, k: .10, w: 1700, h: 930, q: .58, bare: .66, seed: 37, n: 260, m: 20 },
  { x0: -9800, x1: -3300, z: 16400, k: .0, w: 1300, h: 600, q: .66, bare: .5, seed: 51, n: 150, m: 12 },
  { x0: -2950, x1: -640, z: 3650, k: .05, w: 340, h: 112, q: .5, bare: .18, seed: 67, n: 210, m: 24 },
  { x0: 2300, x1: 3080, z: 2280, k: -.08, w: 118, h: 41, q: .5, bare: .34, seed: 79, n: 150, m: 24 },
  { x0: -1420, x1: -1010, z: 1840, k: .1, w: 66, h: 21, q: .55, bare: .58, seed: 83, n: 100, m: 20 },
  { x0: 700, x1: 962, z: 1420, k: -.06, w: 47, h: 15, q: .42, bare: .60, seed: 97, n: 96, m: 24 },
];
const spine = (s, x) => s.z + s.k * (x - (s.x0 + s.x1) * .5);
const swell = (s, x) => { const t = clamp((x - s.x0) / (s.x1 - s.x0)); return Math.pow(Math.max(0, 4 * t * (1 - t)), s.q); };
const ridged = (x, y) => 1 - Math.abs(2 * noise2(x, y) - 1);

/** Height at x, v across the island: -1 the shore that faces us, +1 the far one. */
function relief(s, x, v) {
  const a = Math.min(1, s.h / 440), size = 180 + 1150 * a, k = s.seed * 7.3, e = swell(s, x);
  const crest = s.h * e * (.74 + .5 * fbm2(x / (size * 2.1) + k, k, 3)) * (1 + .1 * (ridged(x / (size * .5) + k, 3) - .5));
  const top = .12 + .5 * (noise2(x / (size * 1.6) + k, 9.1) - .5);
  const u = clamp(v < top ? (1 + v) / (1 + top) : (1 - v) / (1 - top));
  // spurs and gullies run down from the crest and die out at it
  const g = x / (size * .43) + .6 * Math.sin(u * 2.3 + k) + 2.2 * noise2(x / size + k, u * 1.4);
  const cut = .62 * ridged(g, k + u * .8) + .38 * ridged(g * 2.7 + 5, k + u * 2.1);
  const body = Math.pow(u, .82 + .5 * (noise2(x / size + 31, k) - .5));
  const y = crest * body * (1 - .66 * (1 - cut) * Math.pow(4 * u * (1 - u), .6)) + crest * (.06 + .5 * (1 - a) ** 3) * (fbm2(x / (size * .13), v * 7 + k, 4) - .5) * Math.min(1, u * 5)
    // broad saddles between the summits
    - crest * .20 * (.5 + .5 * Math.sin(x / (size * 1.35) + k)) * body;
  // the sea keeps a low bare cliff along the whole shore
  const cliff = Math.min(s.h * .2, 7 + 9 * a) * (.55 + .9 * noise2(x / (size * .2) + k, 41));
  return [y + cliff * smoothstep(0, .02, u) * Math.min(1, e * 1.6), crest, cut, u];
}
/** Half width with coves and points. */
const breadth = (s, x, side) => {
  const a = Math.min(1, s.h / 440), size = 260 + 1300 * a, k = s.seed * 3.1 + side * 5;
  return s.w * Math.pow(swell(s, x), .8) * (.62 + .76 * fbm2(x / size + k, k, 4)) + s.w * .02;
};
export function isleAt(s, x, v) {
  const y = relief(s, x, v), z = spine(s, x) + v * breadth(s, x, v < 0 ? 0 : 1);
  return [x, y[0], z, y];
}

const f = (v) => Number(v).toFixed(4), n = ISLES.length;
/** What the water needs: the islands as low screens for its mirror, and the pale shoals round the near ones. */
export const isleLib = wgslFn(/* wgsl */`
fn isleAnchor() -> f32 { return 0.0; }
const ISLE_RUN = array<vec4f, 6>(${ISLES.slice(0, 6).map((s) => `vec4f(${[s.x0, s.x1 - s.x0, s.z, s.k].map(f)})`).join(', ')});
const ISLE_TOP = array<vec2f, 6>(${ISLES.slice(0, 6).map((s) => `vec2f(${[s.h, s.q].map(f)})`).join(', ')});
const ISLE_REEF = array<vec4f, 4>(${ISLES.slice(5).map((s) => `vec4f(${[(s.x0 + s.x1) / 2, s.z, (s.x1 - s.x0) / 2, s.w].map(f)})`).join(', ')});
// r = how much of the mirrored ray an island stands in, g = how far away it is
fn isleMirror(wp: vec3f, R: vec3f, soft: f32) -> vec2f {
  if (R.z < 0.08 || R.y > 0.2) { return vec2f(0.0); }
  var out = vec2f(0.0);
  for (var i = 0; i < 6; i++) {
    let a = ISLE_RUN[i];
    let slope = R.x / R.z;
    let mid = a.x + a.y * 0.5;
    let x = wp.x + slope * (a.z - wp.z);
    let z = a.z + a.w * (x - mid);
    let t = (z - wp.z) / R.z;
    let s = (wp.x + R.x * t - a.x) / a.y;
    if (t < 900.0 || s <= 0.0 || s >= 1.0) { continue; }
    let high = ISLE_TOP[i].x * pow(4.0 * s * (1.0 - s), ISLE_TOP[i].y) * 0.92;
    let cover = 1.0 - smoothstep(high * (0.72 - 0.4 * soft) / t, high * (1.0 + 0.5 * soft) / t + 0.012 * soft, R.y);
    if (cover > out.x) { out = vec2f(cover, t); }
  }
  return out;
}
// depth of the shelf round the near islets
fn isleShoal(p: vec2f) -> f32 {
  var depth = 60.0;
  for (var i = 0; i < 4; i++) {
    let a = ISLE_REEF[i];
    let q = (p - a.xy) / a.zw;
    let r = length(q);
    depth = min(depth, max(0.4, (r - 0.86) * a.w / max(r, 0.3) * 0.32 + 0.4));
  }
  return depth;
}
`);

const shade = wgslFn(/* wgsl */`
fn isleShade(wp: vec3f, n: vec3f, tone: vec4f, cam: vec3f, time: f32, nz: texture_2d<f32>, s: sampler) -> vec4f {
  let dist = distance(cam, wp);
  let flat = wp.xz + vec2f(wp.y * 0.7, wp.y * 0.9);
  let a = textureSample(nz, s, flat * 0.00043);
  let b = textureSample(nz, s, flat * 0.0021 + vec2f(0.37, 0.11));
  let bx = textureSample(nz, s, flat * 0.0021 + vec2f(0.376, 0.11));
  let bz = textureSample(nz, s, flat * 0.0021 + vec2f(0.37, 0.116));
  let c = textureSample(nz, s, flat * 0.0112 + a.rg * 0.3);
  let cx = textureSample(nz, s, flat * 0.0112 + a.rg * 0.3 + vec2f(0.006, 0.0));
  let cz = textureSample(nz, s, flat * 0.0112 + a.rg * 0.3 + vec2f(0.0, 0.006));
  let d1 = textureSample(nz, s, vec2f(wp.x + wp.z, wp.y) * 0.09);
  let night = solar.phase.x;
  var N = normalize(n);
  var col = vec3f(0.0);
  var glow = vec3f(0.0);
  if (tone.x < 0.5) {
    let rise = 1.0 - N.y;
    let rough = vec2f(bx.g - b.g, bz.g - b.g) * 5.0 + vec2f(cx.r - c.r, cz.r - c.r) * 3.4;
    N = normalize(N - vec3f(rough.x, 0.0, rough.y) * (0.6 + rise));
    // macchia and pine on the flanks, grey karst where the bura keeps the backs bare
    let near = 1.0 - smoothstep(1500.0, 3600.0, dist);
    let d = textureSample(nz, s, flat * 0.047 + c.rg * 0.2);
    let bare = tone.y * 1.15 - 0.34 + 0.34 * smoothstep(0.45, 1.0, tone.z) + rise * 0.7 + (a.r - 0.5) * 1.5 + (b.g - 0.42) * 0.55 + (c.r - 0.5) * 1.1 + (d.r - 0.5) * (0.7 + 0.6 * near);
    let rock = smoothstep(0.34, 0.70, bare);
    let wood = mix(vec3f(0.034, 0.052, 0.022), vec3f(0.080, 0.092, 0.040), smoothstep(0.35, 0.68, b.r * 0.5 + c.a * 0.5)) * (0.75 + 0.5 * d.a);
    let grass = vec3f(0.150, 0.142, 0.078);
    var stone = mix(vec3f(0.185, 0.176, 0.152), vec3f(0.385, 0.366, 0.318), smoothstep(0.3, 0.7, c.g * 0.4 + b.r * 0.3 + d.a * 0.3));
    N = normalize(N - vec3f(d.r - 0.5, 0.0, d.g - 0.42) * 1.1 * near);
    // beds show as pale steps where the slope cuts them
    let bed = sin((wp.y + a.r * 60.0 + b.r * 14.0) * 0.62);
    stone *= 0.86 + 0.2 * smoothstep(-0.2, 0.7, bed) * smoothstep(0.03, 0.2, rise);
    col = mix(wood * (0.62 + 0.75 * c.a), mix(grass, stone, smoothstep(0.46, 0.84, bare)), rock);
    // the wave-washed foot: white stone over a thin dark line, broken foam below
    let foot = 1.0 - smoothstep(5.0, 11.0, wp.y + (c.r - 0.5) * 9.0);
    col = mix(col, vec3f(0.44, 0.422, 0.375) * (0.62 + 0.8 * d.g), foot);
    col = mix(col, vec3f(0.055, 0.052, 0.04), 1.0 - smoothstep(0.7, 1.5, wp.y + (c.a - 0.5) * 0.8));
    col = mix(col, vec3f(0.8), smoothstep(0.5, 0.62, c.r + 0.09 * sin(time * 0.7 + wp.x * 0.05)) * (1.0 - smoothstep(0.35, 0.8, wp.y)));
    N = normalize(mix(N, vec3f(N.x, 0.12, N.z), foot * 0.4));
    col *= mix(1.0, 0.62 + 0.5 * tone.w, 0.8);
  } else if (tone.x < 1.5) {        // plaster and stone walls
    col = mix(vec3f(0.60, 0.55, 0.46), vec3f(0.74, 0.70, 0.62), tone.y);
    // shuttered windows in rows, run together where a pixel holds a whole wall
    let pane = abs(fract(vec2f(tone.z / 3.1, tone.w / 2.9)) - vec2f(0.5, 0.56));
    let open = step(pane.x, 0.17) * step(pane.y, 0.26) * step(0.6, tone.w);
    let sharp = 1.0 - smoothstep(900.0, 2200.0, dist);
    let room = fract(sin(dot(floor(vec2f(tone.z / 3.1, tone.w / 2.9)), vec2f(12.9, 78.2)) + tone.y * 91.0) * 43758.5);
    let window = mix(0.16, open, sharp);
    col = mix(col * (0.90 + 0.16 * d1.r), vec3f(0.045, 0.055, 0.05), window);
    glow = vec3f(1.0, 0.56, 0.22) * mix(0.09 + 0.75 * step(0.62, fract(tone.y * 17.3)), window * step(0.45, room) * 2.4, sharp) * night;
  } else if (tone.x < 2.5) {        // roof tiles
    col = mix(vec3f(0.40, 0.145, 0.065), vec3f(0.52, 0.235, 0.12), tone.y);
  } else if (tone.x < 3.5) {        // pines
    let leaf = textureSample(nz, s, (wp.xz + wp.y * vec2f(0.8, 0.6)) * 0.021);
    N = normalize(N + (vec3f(leaf.r, leaf.g, leaf.a) - 0.5) * 1.6);
    col = mix(vec3f(0.026, 0.046, 0.018), vec3f(0.072, 0.098, 0.034), smoothstep(0.35, 0.66, leaf.a * 0.6 + tone.y * 0.4)) * (0.55 + 0.6 * tone.z);
  } else if (tone.x < 4.5) {        // lantern: a white flash every six seconds
    let turn = fract(solar.weather.z / 6.0 + tone.y);
    col = vec3f(0.5, 0.56, 0.58);
    glow = vec3f(1.0, 0.86, 0.6) * (0.5 + 26.0 * exp(-pow((turn - 0.5) * 22.0, 2.0))) * faroLight();
  } else {                          // lamps along a waterfront
    col = vec3f(0.3);
    glow = vec3f(1.0, 0.6, 0.26) * (3.2 + 2.5 * tone.y) * night;
  }
  let sun = max(dot(N, SUN), 0.0) * smoothstep(-0.12, 0.18, dot(normalize(n), SUN)) * weatherLight(wp);
  let sky = SKYAMB * (0.56 + 0.44 * N.y) + GNDAMB * 0.3 * (1.0 - N.y);
  col = col * (SUNCOL * 0.31 * sun + sky * 0.86) + glow;
  return vec4f(aerial(col, cam, wp), 2.0 + log(max(dist, 1.0)));
}
`, [skyLib]);

class Bag {
  constructor() { this.p = []; this.n = []; this.t = []; this.i = []; }
  vert(p, n, t) { this.p.push(p[0], p[1], p[2]); this.n.push(n[0], n[1], n[2]); this.t.push(...t); return this.p.length / 3 - 1; }
  face(points, t) {
    const [a, b, c] = points, u = b.map((v, i) => v - a[i]), w = c.map((v, i) => v - a[i]);
    const m = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]], l = Math.hypot(...m) || 1;
    const k = points.map((p, i) => this.vert(p, m.map((v) => v / l), t[i].length ? t[i] : t));
    for (let j = 2; j < k.length; j++) this.i.push(k[0], k[j - 1], k[j]);
  }
}

function island(bag, s) {
  // rows gather on the near shore and the crest; behind it a few are enough
  const back = Math.max(4, Math.round(s.m * .26)), front = s.m - back, rows = [-1.0001];
  for (let j = 0; j < front; j++) rows.push(-1 + 1.14 * Math.pow(j / (front - 1), 1.45) + (j ? 0 : .0));
  for (let j = 1; j <= back; j++) rows.push(.14 + .86 * j / back);
  const nx = s.n, first = bag.p.length / 3, w = rows.length, at = [], info = [];
  for (let i = 0; i <= nx; i++) {
    const x = lerp(s.x0, s.x1, (i / nx + .35 * (hashRow(s.seed, i) - .5) / nx * (i % nx ? 1 : 0)));
    for (let j = 0; j < w; j++) {
      const q = isleAt(s, x, clamp(rows[j], -1, 1));
      if (j === 0) { q[1] = -14; q[2] -= 7; } else if (j === w - 1) q[1] = -14;
      at.push(q); info.push(q[3]);
    }
  }
  for (let i = 0; i <= nx; i++) for (let j = 0; j < w; j++) {
    const g = (a, b) => at[clamp(a, 0, nx) * w + clamp(b, 0, w - 1)], c = g(i, j);
    const e = g(i + 1, j), o = g(i - 1, j), d = g(i, j + 1), u = g(i, j - 1);
    const X = [e[0] - o[0], e[1] - o[1], e[2] - o[2]], Z = [d[0] - u[0], d[1] - u[1], d[2] - u[2]];
    const m = [Z[1] * X[2] - Z[2] * X[1], Z[2] * X[0] - Z[0] * X[2], Z[0] * X[1] - Z[1] * X[0]], l = Math.hypot(...m) || 1;
    const [y, crest, cut] = info[i * w + j];
    bag.vert(c, m.map((v) => v / l), [0, s.bare, clamp(y / Math.max(crest, 1)), clamp(cut)]);
  }
  for (let i = 0; i < nx; i++) for (let j = 0; j < w - 1; j++) {
    const a = first + i * w + j, b = a + w;
    bag.i.push(a, a + 1, b, b, a + 1, b + 1);
  }
}
const hashRow = (a, b) => { const v = Math.sin(a * 91.7 + b * 47.3) * 43758.5; return v - Math.floor(v); };

/** A block turned by `a`: walls, then a hipped roof in tiles (or a flat top when rise is 0). */
function block(bag, x, y, z, w, d, h, a, tone, rise = 0, eave = 0) {
  const c = Math.cos(a), s = Math.sin(a), P = (u, v, k) => [x + u * c + v * s, y + k, z - u * s + v * c];
  const W = w / 2, D = d / 2, q = [[-W, -D], [W, -D], [W, D], [-W, D]];
  for (let i = 0; i < 4; i++) { const m = q[i], o = q[(i + 1) % 4]; const g = i % 2 ? d : w, at = (u, v) => [tone[0], tone[1], u + 900 + .55, v];
    bag.face([P(...o, -3), P(...m, -3), P(...m, h), P(...o, h)], tone[0] === 1 ? [at(g / 2, -3), at(-g / 2, -3), at(-g / 2, h), at(g / 2, h)] : tone); }
  const roof = rise ? [2, tone[1], 1, 1] : tone, e = 1 + eave, r = Math.max(0, W - D);
  const o = q.map(([u, v]) => P(u * e, v * e, h)), k = [P(-r, 0, h + rise), P(r, 0, h + rise)];
  bag.face([o[1], o[0], k[0], k[1]], roof); bag.face([o[3], o[2], k[1], k[0]], roof);
  bag.face([o[2], o[1], k[1]], roof); bag.face([o[0], o[3], k[0]], roof);
}
/** Round tower or cone between two rings. */
function drum(bag, x, y, z, r0, r1, h, tone, sides = 8) {
  for (let i = 0; i < sides; i++) {
    const a = i / sides * 6.2832, b = (i + 1) / sides * 6.2832, P = (r, t, k) => [x + r * Math.cos(t), y + k, z + r * Math.sin(t)];
    bag.face(r1 > .01 ? [P(r0, b, 0), P(r0, a, 0), P(r1, a, h), P(r1, b, h)] : [P(r0, b, 0), P(r0, a, 0), P(0, a, h)], tone);
  }
}
/** Aleppo pine seen from a mile: a leaning, broken crown in three lumps on a short stem. */
function pine(bag, r, x, y, z, size) {
  const tone = r(), lean = r() * 6.28;
  drum(bag, x, y - 1, z, size * .045, size * .03, size * .6, [1, 0, 0, 0], 3);
  for (let k = 0; k < 3; k++) {
    const R = size * (.34 - .06 * k), cx = x + Math.cos(lean + k * 2.1) * size * .16, cz = z + Math.sin(lean + k * 2.1) * size * .16, cy = y + size * (.52 + .17 * k);
    const seg = 7, rows = [[-.42, .5], [0, 1], [.4, .78], [.72, .0]], base = bag.p.length / 3;
    for (const [h, q] of rows) for (let i = 0; i < seg; i++) {
      const a = i / seg * 6.2832 + k, j = q * (.78 + .42 * r());
      bag.vert([cx + Math.cos(a) * R * j, cy + h * R * .92, cz + Math.sin(a) * R * j], [Math.cos(a) * q * .8, .25 + h, Math.sin(a) * q * .8], [3, tone, clamp(.45 + h * .8 + k * .12), 1]);
    }
    for (let b = 0; b < 3; b++) for (let i = 0; i < seg; i++) {
      const p = base + b * seg + i, q = base + b * seg + (i + 1) % seg;
      bag.i.push(p, p + seg, q); if (b < 2) bag.i.push(q, p + seg, q + seg);
    }
  }
}

function village(bag, s, x, count, r, church = true) {
  // houses climb from the quay in uneven rows round a cove
  const span = 12 * Math.sqrt(count) + 60;
  for (let i = 0; i < count; i++) {
    const row = Math.floor(r() * r() * 6), px = x + (r() + r() - 1) * span * (1 - row * .07), shore = isleAt(s, px, -1)[2];
    let v = -1, q = null;
    const goal = shore + 16 + row * 19 + r() * 7;
    for (let k = 0; k < 60; k++) { q = isleAt(s, px, v); if (q[2] >= goal) break; v += .004; }
    const w = 8 + r() * 8, h = 5.5 + 3 * Math.floor(r() * 2.6);
    block(bag, px, q[1], q[2], w, 7 + r() * 3, h, (r() - .5) * .7, [1, r(), 1, 1], 2.4, .06);
    if (row === 0 && r() < .6) block(bag, px + r() * 9, Math.max(2.5, isleAt(s, px, -1)[1]) + 3, shore - 1, 1.6, 1.6, 1.6, 0, [5, r(), 1, 1]);
  }
  if (!church) return;
  let v = -1, q = null; const goal = isleAt(s, x, -1)[2] + 74;
  for (let k = 0; k < 90; k++) { q = isleAt(s, x, v); if (q[2] >= goal) break; v += .004; }
  block(bag, x, q[1], q[2], 24, 11, 10, .1, [1, .7, 1, 1], 4, .04);
  block(bag, x - 16, q[1], q[2], 5.4, 5.4, 27, .1, [1, .9, 1, 1], 5.5);
}

function lighthouse(bag, s, x) {
  const [, y, z] = isleAt(s, x, -.05), wall = (t) => [1, t, 1, 1];
  // a two-storey keeper's house in white stone with the tower rising from its middle
  block(bag, x, y, z, 27, 12, 8.6, .08, wall(.8), 3.4, .05);
  block(bag, x + 24, y, z + 2, 9, 7, 4, .08, wall(.5), 1.9, .05);
  block(bag, x - 23, y - .3, z - 1, 7, 6, 3.4, .08, wall(.35), 1.7, .05);
  drum(bag, x, y + 6, z, 3.5, 2.75, 17, wall(1), 8);
  drum(bag, x, y + 23, z, 3.8, 3.8, .9, wall(.9), 8); drum(bag, x, y + 23.9, z, 3.8, 1.6, .02, wall(.6), 8);
  drum(bag, x, y + 23.9, z, 1.6, 1.6, 2.6, [4, .1, 1, 1], 8);
  drum(bag, x, y + 26.5, z, 2.1, 0, 1.7, [3, .0, 0, 1], 8);
  const [, , shore] = isleAt(s, x + 18, -1);
  block(bag, x + 18, 1.2, shore - 5, 5, 22, .5, .08, wall(.6));
}

export function buildIsles({ noise2D }) {
  const bag = new Bag(), r = rng(1907);
  for (const s of ISLES) island(bag, s);
  const [long, west, , , , wood, green, , light] = ISLES;
  for (const [s, x, c] of [[long, 420, 74], [long, 2650, 52], [long, 4900, 86], [long, 7300, 40], [west, -3900, 80], [west, -6500, 56], [wood, -1680, 22]]) village(bag, s, x, c, r);
  // pines stand in groups with bare rock between
  for (const [s, count, size] of [[green, 210, 10], [light, 7, 7], [ISLES[7], 9, 7.5], [wood, 170, 11]]) for (let i = 0, tries = 0; i < count && tries < count * 14; tries++) {
    const t = .06 + .88 * r(), x = lerp(s.x0, s.x1, t), v = -.86 + 1.35 * r();
    if (s === light && Math.abs(x - 848) < 44) continue;
    if (noise2(x / (s.w * .55) + s.seed, v * 2.3) < .46) continue;
    const q = isleAt(s, x, v);
    if (q[1] < 3.4) continue;
    pine(bag, r, x, q[1], q[2], size * (.62 + .6 * r())); i++;
  }
  lighthouse(bag, light, 848);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(bag.p), 3));
  g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(bag.n), 3));
  g.setAttribute('tone', new THREE.BufferAttribute(new Float32Array(bag.t), 4));
  g.setIndex(new THREE.BufferAttribute(new Uint32Array(bag.i), 1));
  g.computeBoundingSphere();
  const mat = new THREE.NodeMaterial(), nz = texture(noise2D);
  mat.side = THREE.DoubleSide;
  mat.fragmentNode = shade({ wp: positionWorld, n: attribute('normal', 'vec3'), tone: attribute('tone', 'vec4'), cam: U.camPos, time: U.time, nz, s: sampler(nz) });
  const mesh = new THREE.Mesh(g, mat);
  mesh.name = 'isles';
  mesh.renderOrder = 4;
  return mesh;
}
