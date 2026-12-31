// The white shingle of the lido: rounded stones in two sizes, the same ones on the dry beach and under the wash.
import { wgslFn } from 'three/tsl';

export const shingleLib = wgslFn(/* wgsl */`
fn shingleAnchor() -> f32 { return 0.0; }
// r, g = lean of the stone's back, b = how high on it (0 in the gaps), a = which stone
fn stonesAt(p: vec2f) -> vec4f {
  var top = 0.0;
  var out = vec4f(0.0, 0.0, 0.0, 0.5);
  let i = floor(p);
  for (var y = -1; y <= 1; y++) {
    for (var x = -1; x <= 1; x++) {
      let c = i + vec2f(f32(x), f32(y));
      let h = fract(sin(vec3f(dot(c, vec2f(127.1, 311.7)), dot(c, vec2f(269.5, 183.3)), dot(c, vec2f(419.2, 371.9)))) * 43758.5453);
      let r = 0.40 + 0.30 * h.z;
      let q = p - c - 0.5 - (h.xy - 0.5) * 0.62;
      let u = vec2f(cos(h.x * 9.0), sin(h.x * 9.0));
      let e = vec2f(dot(q, u), dot(q, vec2f(-u.y, u.x)) * (1.15 + 0.5 * h.y)) / r;
      let d = 1.0 - dot(e, e);
      if (d > 0.0 && d * 0.7 + 0.45 * h.y > top) {
        top = d * 0.7 + 0.45 * h.y;
        out = vec4f(q / r, d, fract(h.x * 7.7 + h.z * 3.1));
      }
    }
  }
  return out;
}
// cushions of macchia: height, 0 between them, and which one. The cells of cushion() in land.js
fn cushions(p: vec2f) -> vec2f {
  let u = p / 3.4;
  let c = floor(u);
  var out = vec2f(0.0, 0.5);
  for (var j = -1; j <= 1; j++) {
    for (var i = -1; i <= 1; i++) {
      let k = c + vec2f(f32(i), f32(j));
      var h = u32(i32(k.x)) * 374761393u + u32(i32(k.y)) * 668265263u;
      h = (h ^ (h >> 13u)) * 1274126177u;
      h = h ^ (h >> 16u);
      let q = u - k - 0.15 - 0.7 * vec2f(f32(h & 255u), f32((h >> 8u) & 255u)) / 255.0;
      let r = 0.42 + 0.36 * f32((h >> 16u) & 255u) / 255.0;
      let d = 1.0 - dot(q, q) / (r * r);
      if (d > out.x) { out = vec2f(d, f32((h >> 24u) & 255u) / 255.0); }
    }
  }
  return vec2f(sqrt(out.x), out.y);
}
fn stoneTone(id: f32) -> vec3f {
  var c = mix(vec3f(0.74, 0.745, 0.77), vec3f(1.17, 1.15, 1.10), smoothstep(0.10, 0.62, id));
  c = mix(c, vec3f(1.02, 0.86, 0.70), step(0.86, id));
  return mix(c, vec3f(0.50, 0.50, 0.52), step(0.94, id));
}
// rgb = tint of the shingle, a = shade in the gaps; lean gets the slope of the stones. px = metres in one pixel
fn shingle(p: vec2f, px: f32, lean: ptr<function, vec2f>) -> vec3f {
  let big = 1.0 - smoothstep(0.018, 0.055, px);
  if (big <= 0.0) { return vec3f(1.0); }
  let few = 1.0 - smoothstep(0.007, 0.022, px);
  let s = stonesAt(p * 21.0 + 7.3);
  let a = stonesAt(p * 8.6);
  let fine = mix(vec3f(0.80), stoneTone(s.a) * mix(0.34, 1.04, smoothstep(0.0, 0.42, s.b)), few);
  // the large ones lie scattered on the small
  let on = step(0.34, fract(a.a * 5.3)) * smoothstep(0.0, 0.06, a.b);
  let shade = mix(0.62, 1.08, smoothstep(0.0, 0.45, a.b));
  *lean = mix(s.xy * 0.55 * few, a.xy * 0.75, on) * big;
  return mix(vec3f(1.0), mix(fine * mix(1.0, 0.72, smoothstep(0.35, 0.0, a.b) * step(0.34, fract(a.a * 5.3))), stoneTone(a.a) * shade, on), big);
}
`);
