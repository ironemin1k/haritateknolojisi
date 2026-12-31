// The water you see: a fan of rings centred under the camera, displaced by the simulation, shaded as water
// (sky, cliff and island reflections, a bed of white pebbles and Posidonia seen through clear water, light through
// the crests, sun glitter, foam).
import {lattice,impacts} from '../core/surfaces.js';
import * as THREE from 'three/webgpu';
import { wgslFn, texture, sampler, uniform, attribute, positionWorld, varying } from 'three/tsl';
import { config } from '../config.js';
import { U } from '../core/uniforms.js';
import { skyLib, shadowLib, lightInputs, LIGHT_PARAMS } from '../sky/lib.js';
import { buildIsles, isleLib } from './isles.js';
import { shingleLib } from './shingle.js';

export const coastLib = wgslFn(/* wgsl */`
fn coastAnchor() -> f32 { return 0.0; }
// r = ground height (negative: seabed), g = distance to shore, b = rocky seabed, a = shelter from waves
fn coastAt(t: texture_2d<f32>, s: sampler, box: vec4f, p: vec2f) -> vec4f {
  let uv = (p - box.xy) / box.zw;
  let c = textureSampleLevel(t, s, uv, 0.0);
  let e = max(max(-uv.x, uv.x - 1.0), max(-uv.y, uv.y - 1.0));
  return mix(c, vec4f(-40.0, 300.0, 0.0, 1.0), smoothstep(-0.04, 0.0, e));
}
`);

const oceanBase = wgslFn(/* wgsl */`
fn oceanBase(a: vec3f, cam: vec3f, yaw: f32, arc: f32) -> vec2f {
  let ang = yaw + a.x * arc;
  return cam.xz + vec2f(sin(ang), -cos(ang)) * a.z;
}
`);

const oceanDisplace = wgslFn(/* wgsl */`
fn oceanDisplace(base: vec2f, a: vec3f, d0: texture_2d<f32>, d1: texture_2d<f32>, d2: texture_2d<f32>, s: sampler,
                 L: vec3f, N: f32, tide: vec3f, coast: texture_2d<f32>, sc: sampler, box: vec4f, time: f32) -> vec3f {
  let spacing = max(a.y, 0.001);
  // swell and chop of the wind that blows here
  let air = airAt(base);
  let squall = frontAt(base, 46.0);
  let amp = tide * vec3f(air.y, mix(air.y, air.z, 0.45), air.z) * (1.0 + 0.35 * squall);
  let c = coastAt(coast, sc, box, base);
  let damp = mix(0.28, 1.0, smoothstep(0.0, 55.0, c.y)) * c.a;
  var p = vec3f(base.x, 0.0, base.y);
  let l0 = max(log2(spacing / (L.x / N)) + 0.3, 0.0);
  let l1 = max(log2(spacing / (L.y / N)) + 0.3, 0.0);
  let l2 = max(log2(spacing / (L.z / N)) + 0.3, 0.0);
  p += textureSampleLevel(d0, s, base / L.x, l0).xyz * amp.x * damp;
  p += textureSampleLevel(d1, s, base / L.y, l1).xyz * amp.y * mix(1.0, damp, 0.6);
  p += textureSampleLevel(d2, s, base / L.z, l2).xyz * amp.z * smoothstep(2.0, 0.5, spacing) * c.a;
  // On the open beach let the crest run up the sand, then recede gradually.
  // Road::Beach::swash samples this part of the wave at each tyre.
  let beach = smoothstep(109.,112.,base.x)*(1.-smoothstep(332.,340.,base.x));
  let reach = mix(2.,4.6,beach);
  if (c.y < 9.0 && c.y > -reach && c.a > 0.4) {
    let heave = sin(c.y * 0.62 + time * 1.65 + sin(base.x * 0.19) * 2.0 + sin(base.y * 0.23) * 2.0);
    let churn = sin(base.x * 1.3 + time * 3.1) * sin(base.y * 1.1 - time * 2.7);
    let runup = 1.-smoothstep(1.8,reach,-c.y);
    p.y += runup * (1.0 - smoothstep(0.5, 9.0, c.y)) * (c.a - 0.2) * (0.1 + 0.26 * heave + 0.1 * churn);
  }
  // slip under the ground where there is land, on a slope: a step here stands up as a wall at the end of the wash
  if (c.y < -4.0) { p.y = mix(p.y, min(p.y, -1.5), smoothstep(4.0, 5.8, -c.y)); }
  return p;
}
`, [skyLib, coastLib]);

const waterShade = wgslFn(/* wgsl */`
fn waterShade(wp: vec3f, base: vec2f, cam: vec3f,
  L: vec3f, tide: vec3f, time: f32,
  s0: texture_2d<f32>, s1: texture_2d<f32>, s2: texture_2d<f32>, foamT: texture_2d<f32>, nz: texture_2d<f32>, sr: sampler,
  coast: texture_2d<f32>, sc: sampler, box: vec4f, dome: texture_2d<f32>, ssky: sampler, bank:texture_2d<f32>, bs:sampler,
  ${LIGHT_PARAMS},
  wakeA: vec4f, wakeB: vec4f, tyre0: vec4f, tyre1: vec4f, tyre2: vec4f, tyre3: vec4f, splash0:vec4f, splash1:vec4f, splash2:vec4f, splash3:vec4f,
  timber0:vec4f, timber1:vec4f, timber2:vec4f, relativeSpeed:vec3f,
  froth: texture_2d<f32>) -> vec4f {

  let toEye = cam - wp;
  let dist = length(toEye);
  let V = toEye / dist;
  let near = 1.0 - smoothstep(90.0, 520.0, dist);
  let air = airAt(wp.xz);
  let squall = frontAt(wp.xz, 46.0);
  let paw = gustAt(wp.xz) * clamp(air.x, 0.0, 2.0) * smoothstep(20.0, 90.0, dist);
  let amp = tide * vec3f(air.y, mix(air.y, air.z, 0.45), air.z) * (1.0 + 0.5 * squall);
  let glass = 1.0 - smoothstep(0.0, 0.5, air.x);

  let c = coastAt(coast, sc, box, wp.xz);
  let shore = c.y;
  let damp = mix(0.3, 1.0, smoothstep(0.0, 55.0, shore)) * c.a;
  let small = mix(0.45, 1.0, c.a) * mix(0.62, 1.0, smoothstep(4.0, 90.0, shore));

  // slopes from the three cascades (mips filter them with distance)
  let g0 = textureSample(s0, sr, base / L.x) * (amp.x * damp);
  let g1 = textureSample(s1, sr, base / L.y) * (amp.y * mix(1.0, damp, 0.6));
  let g2 = textureSample(s2, sr, base / L.z) * (amp.z * small);
  // wind ripples finer than the simulation
  let openWind=vec2f(groundField(base*.028+time*vec2f(-.004,.007)),
                     groundField(base*.043+time*vec2f(.009,.001)));
  let ru = base * 0.062+openWind*.18 + vec2f(time * 0.021, -time * 0.016);
  let r0 = textureSample(nz, sr, ru).a;
  let rx = textureSample(nz, sr, ru + vec2f(0.006, 0.0)).a;
  let rz = textureSample(nz, sr, ru + vec2f(0.0, 0.006)).a;
  let ripple = vec2f(rx - r0, rz - r0) * 1.1 * (1.0 - smoothstep(20.0, 140.0, dist)) * small * min(1.6, 0.05 + 0.95 * air.x + 1.6 * squall);
  // gusts leave darker and brighter lanes across the bay
  let gust = textureSample(nz, sr, base * 0.0021 + vec2f(time * 0.0016, 0.0)).r * 0.6 + textureSample(nz, sr, vec2f(base.x * 0.0009, base.y * 0.0058) + vec2f(0.0, time * 0.001)).r * 0.4;

  let slope = (g0.xy + g1.xy + g2.xy + ripple) * mix(0.72, 1.18, smoothstep(0.35, 0.65, gust)) * (0.88 + 0.36 * paw);
  let stretch = g0.zw + g1.zw + g2.zw;
  var sl = slope / max(vec2f(1.0) + stretch, vec2f(0.35));

  // foam inputs (sampled here, while control flow is still uniform)
  let f0 = textureSample(foamT, sr, base / L.x).r;
  let f1 = textureSample(foamT, sr, base / L.y).g;
  let drift = vec2f(time * 0.011, -time * 0.008);
  let lace3 = textureSample(nz, sr, base * 0.013 + drift * 0.5).r;
  let stir = g0.xy * 0.05 + g1.xy * 0.018;
  let wa = textureSample(froth, sr, base * 0.037 + drift * 0.6 + stir);
  let ub = base * 0.131 - drift * 1.7 + stir * 2.6;
  let wb = textureSample(froth, sr, ub);
  let wx = textureSample(froth, sr, ub + vec2f(0.014, 0.0));
  let wz = textureSample(froth, sr, ub + vec2f(0.0, 0.014));

  // Follow the recent contact path, including bends and reverse. A wake
  // remains in the water after the car has moved on to land.
  var churn=0.;
  var disturbance=vec2f(0.);
  if(max(max(tyre0.z,tyre1.z),max(tyre2.z,tyre3.z))>.001 && distance(wp.xz,tyre0.xy)<68.){
    let history=array<vec4f,4>(tyre0,tyre1,tyre2,tyre3);
    for(var j=0;j<3;j++){
      let start=history[j];
      let stop=history[j+1];
      let path=stop.xy-start.xy;
      let k=clamp(dot(wp.xz-start.xy,path)/max(.001,dot(path,path)),0.,1.);
      let delta=wp.xz-(start.xy+k*path);
      let d=length(delta);
      let elapsed=mix(start.w,stop.w,k);
      let edge=1.01+elapsed*2.1;
      let force=mix(start.z,stop.z,k)*max(0.,1.-elapsed*.74);
      let ring=exp(-abs(d-edge)*2.8)*force;
      churn=max(churn,ring+.6*force*(1.-smoothstep(.92,edge+.4,d)));
      disturbance+=delta/max(d,.05)*sin((d-edge)*6.-time*4.)*.26*ring;
    }
  }
  // Impact points are independent of the player wake. No history scans
  // on the GPU, and a uniform early exit for the normal open-sea view.
  if(splash0.z>0.){
    let events=array<vec4f,4>(splash0,splash1,splash2,splash3);
    for(var i=0;i<4;i++){
      let event=events[i];
      let delta=wp.xz-event.xy;
      let r=length(delta);
      let travel=r-(.16+.8*event.z+event.w*1.84);
      let force=event.z*(1.-smoothstep(.04,1.44,event.w))*exp(-abs(travel)*3.4);
      disturbance+=delta/max(.05,r)*cos(10.*travel)*force*.54;
      churn=max(churn,force*1.35);
    }
  }
  // Reuse the nearest three timber contacts. The darker contact core
  // stays under the wood, while moving water breaks along its edges.
  var contact=0.;
  if(timber0.x>100. && timber0.x<345. && shore<8. && dist<33.){
    let logs=array<vec4f,3>(timber0,timber1,timber2);
    for(var i=0;i<3;i++){
      let body=logs[i];
      let span2=dot(body.zw,body.zw);
      if(span2<.0001){break;}
      if(relativeSpeed[i]<0.){continue;}
      let delta=wp.xz-body.xy;
      if(dot(delta,delta)>span2+1.8){continue;}
      let edge=delta-body.zw*clamp(dot(delta,body.zw)/span2,-1.,1.);
      let r=length(edge);
      let lip=1.-smoothstep(.015,.098,abs(r-.082+.044*(wb.r-.5)));
      let current=relativeSpeed[i];
      contact=max(contact,1.-smoothstep(.015,.142,r));
      disturbance+=edge/max(.022,r)*lip*(.09+.32*current);
      churn=max(churn,lip*(.12+.74*current)*(.36+.64*wb.g));
    }
  }
  let rain=weatherAt(wp.xz).x;
  disturbance+=dropNormal(wp.xz,time,dist,rain)*.143;
  var N = normalize(vec3f(-sl.x+disturbance.x, 1.0, -sl.y+disturbance.y));
  var NoV = dot(N, V);
  if (NoV < 0.02) {
    N = normalize(N + V * (0.02 - NoV));
    NoV = max(dot(N, V), 0.02);
  }

  // what the pixel cannot resolve becomes roughness
  let alpha = sqrt(mix(1.0, 0.12, glass) * (0.0014 + 0.014 * smoothstep(40.0, 500.0, dist) + 0.03 * smoothstep(500.0, 3200.0, dist)) + .0038*rain);
  let shadow = sunAt(wp + vec3f(0.0, 0.6, 0.0), 6.0, smat, smap, sh, wmat, wmap, cmat, cmap);

  // reflection: the sky and the land
  var R = reflect(-V, N);
  R.y = abs(R.y) + 0.012;
  R = normalize(R);
  var refl = skyWithClouds(R, dome, ssky, alpha * 14.0 + 0.5).rgb;
  // far out every pixel holds a thousand wave faces: what they mirror runs together, upward most of all
  let smear = 0.85 * smoothstep(50.0, 420.0, dist) * (1.0 - 0.9 * glass);
  if (smear > 0.02) {
    let Rs = vec3f(-R.z, 0.0, R.x);
    let wide = (skyWithClouds(normalize(R + Rs * 0.11 + vec3f(0.0, 0.07, 0.0)), dome, ssky, 5.0).rgb + skyWithClouds(normalize(R - Rs * 0.12 + vec3f(0.0, 0.13, 0.0)), dome, ssky, 5.0).rgb
      + skyWithClouds(normalize(R + Rs * 0.04 + vec3f(0.0, 0.26, 0.0)), dome, ssky, 5.5).rgb + skyWithClouds(normalize(R - Rs * 0.28 + vec3f(0.0, 0.2, 0.0)), dome, ssky, 5.5).rgb + skyWithClouds(normalize(R + Rs * 0.3 + vec3f(0.0, 0.18, 0.0)), dome, ssky, 5.5).rgb) * 0.2;
    refl = mix(refl, wide, smear);
  }
  let shelf=stormBank(R,bank,bs,alpha*11.+.68);
  refl=mix(refl,shelf.rgb,shelf.a);
  if (shore < 170.0) {
    var t = 2.0;
    for (var i = 0; i < 11; i++) {
      let q = wp + R * t;
      let cq = coastAt(coast, sc, box, q.xz);
      if (cq.x > 1.0 && q.y < cq.x + 5.0) {
        // the town and the cliffs, smeared into one warm tone
        let shoreCol = mix(vec3f(0.25, 0.215, 0.165), vec3f(0.115, 0.125, 0.085), smoothstep(0.4, 0.6, cq.z)) * (SKYAMB * 0.9 + SUNCOL * 0.13);
        // only the fronts of the ripples hold it; their backs still show the sky, so it lies there in broken streaks
        let torn = textureSampleLevel(nz, sr, wp.xz * vec2f(0.11, 0.31) + time * vec2f(0.006, 0.011), 0.0).r * 0.6 + textureSampleLevel(nz, sr, wp.xz * vec2f(0.031, 0.083), 0.0).g * 0.4;
        refl = mix(refl * vec3f(0.42, 0.52, 0.56), shoreCol, 0.16 + 0.62 * smoothstep(0.44, 0.60, torn));
        break;
      }
      t *= 1.42;
    }
  }
  // in the evening the faces turned from the sun mirror the cool upper sky, not the rose band on the horizon
  let ember = pow(clamp(dot(normalize(R.xz + vec2f(1e-5, 0.0)), normalize(SUN.xz)) * 0.5 + 0.5, 0.0, 1.0), 12.0);
  let eve = (1.0 - smoothstep(0.08, 0.42, SUN.y)) * (1.0 - solar.phase.x);
  refl *= mix(vec3f(1.0), vec3f(0.50, 0.70, 1.16), eve * (1.0 - ember) * (0.4 + 0.5 * smear));
  let isle = isleMirror(wp, R, smear);
  if (isle.x > 0.003) {
    let far = 1.0 - exp(-isle.y * 0.00013);
    let flank = mix(vec3f(0.075, 0.085, 0.05) * (SKYAMB + SUNCOL * 0.16), atmos(normalize(vec3f(R.x, 0.03, R.z))) * 0.86, far);
    refl = mix(refl, flank, isle.x * (1.0 - 0.45 * smear));
  }
  // Smooth water mirrors at a grazing angle. A sea of unresolved waves never does: its faces lean toward
  // the eye and let the blue out, so the bay keeps its colour all the way to the islands.
  let open = smoothstep(16.0, 420.0, dist);
  // the wind drops at dusk, and the sea takes back its silver
  let sigma = mix(0.05, mix(0.125, 0.19, solar.phase.y), open) * mix(1.0, 0.16, glass) * (1.0 + 0.35 * paw + 1.1 * squall);
  let graze = 1.0 - mix(NoV, max(V.y, 0.0), open * 0.85);
  let F = 0.02 + 0.98 * pow(graze, 5.0 * exp(-2.69 * sigma)) / (1.0 + 22.7 * pow(sigma, 1.5));

  // light going into the water and coming back: the bed shows through many metres of it
  var depth = max(-c.x, 0.02);
  if (wp.z > 1000.0) { depth = min(depth, isleShoal(wp.xz)); }
  let silt = 1.0 - smoothstep(0.25, 0.7, c.a);
  let high = max(SUN.y, 0.0);
  let beam = SUNCOL * 0.31 * (0.2 + 0.8 * shadow) * (0.3 + 0.7 * high);
  let down = beam + SKYAMB * 0.72;
  let extinct = vec3f(0.36, 0.052, 0.046) + vec3f(0.05, 0.012, 0.030) * silt;
  var abyss = mix(vec3f(0.0013, 0.0185, 0.0520), vec3f(0.0024, 0.038, 0.048), max(silt * 0.8, 1.0 - smoothstep(6.0, 17.0, depth)));
  abyss *= 1.0 + 0.7 * max(eve, solar.phase.x);
  var body = abyss * down;
  if (depth < 27.0) {
    let T = refract(-V, normalize(vec3f(N.x, 1.6, N.z)), 0.75);
    let run = 1.0 / max(-T.y, 0.35);
    let bp = wp.xz + T.xz * run * min(depth, 9.0);
    if (wp.z < 1000.0) { depth = max(mix(depth, -coastAt(coast, sc, box, bp).x, 0.75) + wp.y * 0.6, 0.02); }
    // metres of bed under one pixel, for the mip levels
    let foot = log2(max(dist * 0.0005 / sqrt(max(V.y, 0.03)), 0.0004) * 1024.0);
    let patches = textureSampleLevel(nz, sr, bp * 0.0074, max(foot - 7.1, 0.0));
    let lumps = textureSampleLevel(nz, sr, bp * 0.041 + vec2f(0.21, 0.4), max(foot - 4.6, 0.0));
    let stones = textureSampleLevel(nz, sr, bp * 0.23, max(foot - 2.1, 0.0));
    let gravel = textureSampleLevel(nz, sr, bp * 0.83 + vec2f(0.3, 0.7), max(foot - 0.3, 0.0));
    // white rounded pebbles, each its own shade, darker in the gaps
    let pebble = smoothstep(0.0, 0.34, gravel.b) * 0.5 + smoothstep(0.02, 0.4, stones.b) * 0.5;
    var bed = mix(vec3f(0.36, 0.335, 0.275), vec3f(0.70, 0.665, 0.57), pebble) * (0.66 + 0.68 * stones.a);
    // from the quay or wading, the stones themselves
    let px = dist * 0.0006 / max(V.y, 0.25);
    if (px < 0.055) {
      var back = vec2f(0.0);
      let cobble = shingle(bp, px, &back) * (1.0 + 0.4 * dot(back, SUN.xz));
      bed = mix(bed, vec3f(0.60, 0.57, 0.485) * (0.78 + 0.44 * stones.a) * mix(vec3f(1.0), cobble * 1.3, 0.5), 1.0 - smoothstep(0.02, 0.055, px));
    }
    // pale slabs with open joints, weed in the joints
    let ledge = smoothstep(0.40, 0.60, c.z * 0.75 + (lumps.r - 0.5) * 1.1 + (patches.r - 0.5) * 0.5);
    let joint = smoothstep(0.62, 0.86, lumps.g) * 0.8 + smoothstep(0.10, 0.0, stones.b) * 0.25;
    bed = mix(bed, mix(vec3f(0.50, 0.475, 0.40), vec3f(0.085, 0.095, 0.045), clamp(joint + 0.5 * smoothstep(0.55, 0.7, stones.r), 0.0, 1.0)) * (0.72 + 0.5 * stones.a), ledge * 0.85);
    // meadows of Posidonia, torn at the edges, from the depth where the waves leave them alone
    let field = patches.r * 0.62 + lumps.r * 0.30 + stones.r * 0.08;
    let grass = smoothstep(0.505, 0.545, field) * smoothstep(1.5, 3.4, depth) * (1.0 - 0.55 * silt);
    bed = mix(bed, vec3f(0.032, 0.066, 0.034) * (0.55 + 0.9 * stones.g), grass);
    // caustics: two nets of light sliding over one another, sharpest a metre or two down
    let sway = vec2f(lumps.a, patches.a) * 0.16 + sl * 0.05;
    let lamp = bp + SUN.xz * depth * 0.55;
    let na = textureSampleLevel(nz, sr, lamp * 0.058 + sway + vec2f(time * 0.0125, time * 0.0071), max(foot - 4.1, 0.0)).b;
    let nb = textureSampleLevel(nz, sr, lamp * 0.083 - sway.yx + vec2f(-time * 0.0093, time * 0.0137), max(foot - 3.6, 0.0)).b;
    let net = exp(-12.0 * max(na, nb)) * 3.4 + exp(-11.0 * na) * 1.5 + exp(-11.0 * nb) * 1.3;
    let focus = smoothstep(0.05, 0.7, depth) * exp(-depth * 0.17) * (1.0 - smoothstep(45.0, 200.0, dist)) * smoothstep(0.03, 0.35, high) * (1.0 - 0.35 * silt);
    let lit = beam * mix(1.0, 0.56 + net, focus) + SKYAMB * 0.72;
    // past a few metres the slope is steeper to the eye than on the chart: turquoise steps quickly into blue
    let column = (depth + 0.045 * max(depth - 2.6, 0.0) * max(depth - 2.6, 0.0)) * (run + 1.15);
    let through = exp(-extinct * column);
    body = bed * lit * through * 0.60 + abyss * down * (1.0 - through);
  }

  // sun coming through the thin tops of the waves
  let sunH = normalize(vec3f(SUN.x, 0.0, SUN.z));
  let toward = pow(max(dot(-V, sunH), 0.0), 3.0);
  let crest = smoothstep(-0.1, 1.5, wp.y);
  let lean = clamp(1.0 - N.y, 0.0, 0.6) * 2.4;
  body += vec3f(0.014, 0.085, 0.072) * SUNCOL * crest * (0.12 + toward * 1.2) * (0.25 + lean) * near * shadow * 0.4;

  // the shallow limestone fringe, where the breakers work at both arch feet
  let lagoon=smoothstep(.22,.78,c.z)*smoothstep(-3.,3.,shore)*(1.-smoothstep(4.,28.,shore));
  var col = mix(body, refl, F);

  // glitter: a lobe per cascade that the pixel can still see, so the path has hot sparks and torn edges
  let H = normalize(V + SUN);
  let NoH = max(dot(N, H), 0.0);
  let a2 = alpha * alpha;
  let den = NoH * NoH * (a2 - 1.0) + 1.0;
  let D = a2 / (3.14159265 * den * den);
  let Fh = 0.02 + 0.98 * pow(1.0 - max(dot(V, H), 0.0), 5.0);
  let spec = D * Fh * 0.25 / max(NoV * 0.75 + 0.25, 0.1);
  // wind lies on the water in long streaks: where it has smoothed the sea the path breaks up and dims
  let calm = textureSampleLevel(nz, sr, wp.xz * vec2f(0.0034, 0.0013) + time * 0.0004, 0.0).r * 0.55 + textureSampleLevel(nz, sr, wp.xz * vec2f(0.0121, 0.0047), 0.0).r * 0.45;
  let streak = mix(1.0, mix(0.16, 1.1, smoothstep(0.4, 0.6, calm)), smoothstep(90.0, 320.0, dist));
  // single facets flashing: little mirrors that come and go
  let cell = floor(base * 2.6);
  let tw = fract(sin(dot(cell, vec2f(127.1, 311.7))) * 43758.5453);
  let flash = pow(max(sin(time * (1.4 + tw * 2.6) + tw * 80.0), 0.0), 22.0) * step(0.8, tw);
  let spark = flash * smoothstep(0.972, 0.998, NoH) * 26.0 * (1.0 - smoothstep(160.0, 620.0, dist));
  col += SUNCOL * (min(spec, 30.0) * streak + spark * Fh * 4.0) * shadow;

  // foam: whitecaps where waves fold, surf along the shore and the breakwater, wakes behind the boats
  var foam = clamp((0.36 - f0) * 1.5, 0.0, 1.0) * smoothstep(30.0, 90.0, shore) * c.a * 0.7 + clamp((0.26 - f1) * 1.2, 0.0, 0.7) * smoothstep(0.45, 0.7, lace3) * c.a * 0.6;
  foam *= air.w * (0.8 + 0.5 * paw);
  // spray torn off the crests in a gale, and the white line that runs in front of a new wind
  foam += smoothstep(0.52, 0.80, wa.r * 0.6 + lace3 * 0.5) * smoothstep(1.3, 2.4, air.w) * 0.30 * c.a * smoothstep(20.0, 80.0, shore);
  foam += squall * smoothstep(0.34, 0.62, lace3 * 0.55 + wa.g * 0.5) * c.a * 0.75;
  let pulse = sin(shore * 0.55 + time * 1.15 + lace3 * 13.0);
  // a quiet sea: thin white lines at the rock, wider only where the swell finds the open beach
  let surfW = 0.7 + 2.1 * smoothstep(0.35, 0.75, lace3) + 1.0 * smoothstep(0.4, 0.1, c.z);
  // the breaking line itself is narrow; behind it the spent wave leaves nets of foam that thin out seaward
  let edge1 = clamp(1.1 - shore / (surfW * 0.42), 0.0, 1.0);
  let wash = clamp(1.0 - shore / (surfW * 1.7), 0.0, 1.0) * (0.3 + 0.36 * smoothstep(0.3, 0.7, wa.r));
  let surf = max(edge1 * (0.62 + 0.4 * smoothstep(0.3, 0.65, wa.g)), wash) + smoothstep(0.72, 0.98, pulse) * clamp(1.0 - shore / (surfW * 3.0), 0.0, 1.0) * 0.6;
  foam += surf * smoothstep(0.3, 0.8, c.a) * smoothstep(-6.0, -1.0, shore) * (0.66 + 0.56 * lace3) * mix(0.10, 1.0, smoothstep(0.0, 0.9, air.y));
  let backwash=smoothstep(.49,.84,.51*wa.g+.29*wb.r+.2*lace3+.09*pulse);
  foam+=lagoon*(.02+.30*backwash)*(.78+.46*openWind.x);
  foam += wakeFoam(wp.xz, wakeA) + wakeFoam(wp.xz, wakeB) + churn*(.71+.49*wa.r);
  // Estimate the last centimetres of water from the same beach profile
  // as the ground mesh. Thin swash lets the underlying sand show through.
  let apron=smoothstep(116.,126.,wp.x)*(1.-smoothstep(314.,322.,wp.x))*(1.-smoothstep(0.,2.,shore));
  let shoal=wp.y+.15+.085*shore;
  let film=1.-smoothstep(.0,.148,shoal);
  let line=1.-smoothstep(.009,.056,abs(shoal-.036+.043*(wb.r-.5)));
  foam=mix(foam,foam*(1.-.86*film)+line*(.33+.52*wb.a),apron);
  // the same pebbles as on the dry beach, shining through the film
  var leaning=vec2f(0.);
  var cobbles=vec3f(1.);
  if(apron*film>.01){cobbles=shingle(wp.xz,dist*.0006,&leaning);}
  let wetBeach=vec3f(.245,.231,.196)*cobbles*(1.+.5*dot(leaning,SUN.xz))*(SKYAMB+SUNCOL*(.58*shadow*max(0.,SUN.y)));
  col=mix(col,wetBeach,apron*film*.74);
  foam = clamp(foam, 0.0, 1.15);
  // coverage grows from the lace outward, so thin foam is a net with water showing through
  let body2 = wa.g * 0.42 + wb.r * 0.4 + wa.r * 0.24 + (wb.a - 0.5) * 0.3 * near;
  let level = 1.04 - foam * 1.02;
  let cover = smoothstep(level - 0.05, level + 0.17, body2) * smoothstep(0.02, 0.12, foam);
  let thick = smoothstep(level + 0.05, level + 0.5, body2 + (wb.b - 0.4) * 0.22);
  let bump = vec2f(wx.r + wx.b * 0.4 - wb.r - wb.b * 0.4, wz.r + wz.b * 0.4 - wb.r - wb.b * 0.4) * near;
  let Nf = normalize(N - vec3f(bump.x, 0.0, bump.y) * 1.7);
  let foamLight = SUNCOL * (0.07 + 0.3 * max(dot(Nf, SUN), 0.0)) * shadow + SKYAMB * (0.62 + 0.3 * Nf.y);
  let grain = 0.8 + 0.28 * wb.b + 0.2 * (wb.a - 0.5);
  let foamCol = mix(vec3f(0.62, 0.66, 0.64), vec3f(0.92, 0.91, 0.88), thick) * foamLight * grain;
  col = mix(col, vec3f(0.07, 0.19, 0.19) * foamLight * 0.6, clamp(foam * 0.6 - cover * 0.35, 0.0, 0.5) * (0.5 + 0.5 * wa.g));
  col = mix(col, foamCol, cover * mix(0.5, 0.94, thick));
  col *= 1.-.39*contact;

  col = aerial(col, cam, wp);
  return vec4f(col, 2.0 + log(max(dist, 1.0)));
}
fn wakeFoam(p: vec2f, wake: vec4f) -> f32 {
  if (wake.z == 0.0 && wake.w == 0.0) { return 0.0; }
  let rel = p - wake.xy;
  let behind = -dot(rel, wake.zw);
  let side = abs(dot(rel, vec2f(-wake.w, wake.z)));
  if (behind < -3.0 || behind > 90.0) { return 0.0; }
  let fade = 1.0 - smoothstep(10.0, 90.0, behind);
  let churn = (1.0 - smoothstep(1.0, 2.6 + behind * 0.07, side)) * fade;
  let arm = (1.0 - smoothstep(0.2, 1.3, abs(side - 1.5 - behind * 0.31))) * fade;
  return churn * 0.95 + arm * 0.5;
}
${lattice}
${impacts}
`, [coastLib, skyLib, shadowLib, isleLib, shingleLib]);

function fanGeometry(rings, segments) {
  const pos = new Float32Array((rings + 1) * (segments + 1) * 3);
  const radius = (i) => {
    const f = i / rings;
    // dense under the camera, stretching out to the horizon
    return 0.6 + 26 * f + Math.expm1(f * f * 6.4 + f * 3.4) * 1.55;
  };
  let o = 0;
  for (let i = 0; i <= rings; i++) {
    const r = i === 0 ? 0.05 : radius(i);
    const spacing = radius(Math.min(rings, i + 1)) - radius(Math.max(0, i - 1));
    for (let j = 0; j <= segments; j++) {
      pos[o++] = j / segments - 0.5;
      pos[o++] = spacing * 0.5;
      pos[o++] = r;
    }
  }
  const index = new Uint32Array(rings * segments * 6);
  o = 0;
  for (let i = 0; i < rings; i++) {
    for (let j = 0; j < segments; j++) {
      const a = i * (segments + 1) + j, b = a + segments + 1;
      index.set([a, a + 1, b, a + 1, b + 1, b], o);
      o += 6;
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setIndex(new THREE.BufferAttribute(index, 1));
  return g;
}

export class OceanSurface {
  constructor({ sim, coast, froth, ...deps }) {
    this.yaw = uniform(0);
    this.arc = uniform(Math.PI * 2);
    this.wakes = [uniform(new THREE.Vector4()), uniform(new THREE.Vector4())];
    this.tyre0=uniform(new THREE.Vector4()); this.tyre1=uniform(new THREE.Vector4());
    this.splash0=uniform(new THREE.Vector4()); this.splash1=uniform(new THREE.Vector4());
    this.splash2=uniform(new THREE.Vector4()); this.splash3=uniform(new THREE.Vector4());
    this.tyre2=uniform(new THREE.Vector4()); this.tyre3=uniform(new THREE.Vector4());

    const a = attribute('position', 'vec3');
    const base = oceanBase({ a, cam: U.camPos, yaw: this.yaw, arc: this.arc });
    const d0 = texture(sim.disp[0]);
    const coastNode = texture(coast.texture);
    const box = uniform(coast.box);
    const L = uniform(sim.sizes);

    const mat = new THREE.NodeMaterial();
    mat.side = THREE.DoubleSide;
    mat.positionNode = oceanDisplace({
      base, a, d0, d1: texture(sim.disp[1]), d2: texture(sim.disp[2]), s: sampler(d0), L, N: sim.N, tide: U.waveAmp,
      coast: coastNode, sc: sampler(coastNode), box, time: U.time,
    });

    const s0 = texture(sim.slope[0]);
    const dome = texture(deps.sky.texture);
    mat.fragmentNode = waterShade({
      wp: positionWorld, base: varying(base, 'vBase'), cam: U.camPos, L, tide: U.waveAmp, time: U.time,
      s0, s1: texture(sim.slope[1]), s2: texture(sim.slope[2]), foamT: sim.foamNode, nz: texture(deps.noise2D), sr: sampler(s0),
      coast: coastNode, sc: sampler(coastNode), box, dome, ssky: sampler(dome),bank:texture(deps.storm),bs:sampler(texture(deps.storm)), ...lightInputs(deps),
      wakeA: this.wakes[0], wakeB: this.wakes[1], froth: texture(froth),
      tyre0:this.tyre0, tyre1:this.tyre1, tyre2:this.tyre2, tyre3:this.tyre3,
      splash0:this.splash0,splash1:this.splash1,splash2:this.splash2,splash3:this.splash3,
      timber0:U.rioLog0,timber1:U.rioLog1,timber2:U.rioLog2,relativeSpeed:U.rioSlip,
    });

    this.mesh = new THREE.Mesh(fanGeometry(config.oceanRings, config.oceanSegments), mat);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 5;
    this.mesh.add(buildIsles(deps));
    this.forward = new THREE.Vector3();
  }

  /** Aim the fan where the camera looks; widen to a full circle when looking down. */
  update(camera) {
    camera.getWorldDirection(this.forward);
    const flat = Math.hypot(this.forward.x, this.forward.z);
    const full = this.forward.y < -0.5 || flat < 0.3;
    this.arc.value = full ? Math.PI * 2 : Math.PI * 1.2;
    this.yaw.value = Math.atan2(this.forward.x, -this.forward.z);
  }
}
