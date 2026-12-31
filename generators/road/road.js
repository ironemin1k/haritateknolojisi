// The road itself: the asphalt ribbon with everything the years have done to it, and what lines it. Walls, kerbs, posts,
// lamps and the tunnel's lining are built with the same mesher as the town.
import {lattice, scans, pavement, impacts} from '../core/surfaces.js';
import * as THREE from 'three/webgpu';
import { wgslFn, texture, sampler, attribute, positionWorld, normalWorld, uv } from 'three/tsl';
import { U } from '../core/uniforms.js';
import { lerp, smoothstep, clamp, noise2, rng } from '../core/math.js';
import { skyLib, shadowLib, tunnelLib, lightInputs, LIGHT_PARAMS } from '../sky/lib.js';
import { heightLib } from '../world/heights.js';
import {parapetSkin,edgeStyle,EDGE} from '../world/parapets.js';
import {signpost,delineator} from '../world/znakovi.js';
import { MAT } from '../world/mesher.js';
import { groundHeight } from '../world/land.js';
import { width as fieldWidth, ridge, trailMask, runway, broomPatches } from './hills.js';
import { nearest as nearCoast } from './path.js';
import {valleyAt,valleyBase,length as valleyLength,portals} from './valle.js';
import { passAt, passLength, nearPass, village, junctions } from './pass.js';
import { tone, leaves, GREEN, BLOOMS, pick, pot, laundry, cafe, boulder, seat } from '../world/clutter.js';
import { roadAt, roadPoint, surface, offRoad, ROAD_LENGTH, AT, TUNNEL } from './path.js';

const STONE = [0.50, 0.475, 0.415], ZINC = [0.40, 0.41, 0.41], IRON = [0.03, 0.03, 0.032], PAVE = [0.43, 0.425, 0.40];

const roadShade = wgslFn(/* wgsl */`
fn roadShade(wp: vec3f, nrm: vec3f, q: vec2f, info: vec4f, drain:vec2f, cam: vec3f, hmap: texture_2d<f32>, nz: texture_2d<f32>, sr: sampler, dome: texture_2d<f32>, ssky: sampler, bank:texture_2d<f32>, bs:sampler,
  stones:texture_2d<f32>, stonesNR:texture_2d<f32>, clayNR:texture_2d<f32>,
  carInv: mat4x4f, ${LIGHT_PARAMS}) -> vec4f {
  // q: metres right of the middle, metres along. info: half width, how much town, open sky, how hard cars brake and turn here
  let u = q.x;
  let s = q.y;
  let hw = info.x;
  let town = info.y;
  let toEye = cam - wp;
  let dist = length(toEye);
  let V = toEye / dist;
  // The pavement bed is continuous across all mesh cuts. Keep road wear
  // in station coordinates and mineral grain in world coordinates.
  let mile=groundField(vec2f(u*.078,s*.0131));
  let batch=groundField(vec2f(u*.34+s*.011,s*.064));
  let weathering=groundField(vec2f(u*.63+s*.17,s*.34-u*.51));
  let warp=vec2f(mile,batch)-.5;
  let a = textureSample(nz, sr, wp.xz * 0.021+warp*.142);
  let b = textureSample(nz, sr, wp.xz * 0.133 + vec2f(0.3, 0.7)+warp*.14);
  let c = textureSample(nz, sr, wp.xz * 0.71+warp*.26);
  // Blend translated, filtered aggregate patches at sub-metre scale.
  // Use exactly the same offsets for both derivatives, avoiding false
  // ridges between the triangular domains even where a crack crosses them.
  let finePatch=groundPatch(wp.xz*4.71);
  let t1 = vec2f(wp.x * .819 + wp.z * .574, wp.z * .819 - wp.x * .574) * 2.63;
  let d=patchGrad(nz,sr,t1,finePatch);
  let dx=patchGrad(nz,sr,t1+vec2f(.0107,-.0075),finePatch);
  let dz=patchGrad(nz,sr,t1+vec2f(.0075,.0107),finePatch);
  let coarsePatch=groundPatch(wp.xz*2.17+vec2f(4.,31.));
  let e0=patchGrad(nz,sr,wp.xz*1.83,coarsePatch);
  let e1=patchGrad(nz,sr,t1.yx*1.69,finePatch);
  let e=clamp((e0+e1-1.)*.83+.5,vec4f(0.),vec4f(1.));
  // long streaks the way the traffic runs
  let run = textureSample(nz, sr, vec2f(u * 0.31, s * 0.012)+warp*.13);
  let slide = textureSample(nz, sr, vec2f(u * 0.2 + (mile-.5)*.32, s * 0.004 + 0.3)+warp*.14);
  let soft = max(fwidth(u), 0.004);
  let close = 1.0 - smoothstep(14.0, 70.0, dist);
  let mid = 1.0 - smoothstep(60.0, 260.0, dist);

  // old asphalt: bleached grey-brown binder with paler stones worn out of it
  var col = mix(vec3f(0.088, 0.084, 0.079), vec3f(0.142, 0.134, 0.121), a.r * 0.6 + b.r * 0.5);
  let passRoad=s>=4096. && s<16000.;
  let old=clamp(.09+.76*mile+.29*batch+select(0.,.15,passRoad)-select(0.,.28,s>=16000.),0.,1.);
  let tarTint=mix(vec3f(.64,.687,.73),vec3f(1.12,1.076,1.02),old);
  col*=tarTint*(.82+.24*batch+.092*weathering);
  let chip = smoothstep(.55,.74,e.a*.45+d.a*.39+.16*e.r);
  col = mix(col, mix(vec3f(0.2, 0.185, 0.16), vec3f(0.3, 0.28, 0.245), e.a), chip * (.31+.18*old) * close);
  col *= 0.89 + 0.22 * d.r * mix(0.5, 1.0, close);
  var rough = .425 + .155*old + .16 * b.a;
  // resurfaced stretches: newer, blacker, each with its own tone and a straight sealed seam
  // Jittered work bounds meet exactly. A patched section can be an
  // edge repair, a trench or most of a lane. The border has broken tar.
  let sideId=select(3,7,u>0.);
  let interval=i32(floor(s/27.));
  let base=f32(interval)*27.;
  let boundary=base+groundHash(vec2i(interval,sideId))*12.;
  let section=select(interval-1,interval,s>=boundary);
  let begin=f32(section)*27.+groundHash(vec2i(section,sideId))*12.;
  let end=f32(section+1)*27.+groundHash(vec2i(section+1,sideId))*12.;
  let cut=vec2f(groundHash(vec2i(section,sideId+11)),groundHash(vec2i(section,sideId+41)));
  let along=s-begin+(c.r-.5)*.081+(b.a-.5)*.13;
  let l0=.4+cut.x*(end-begin)*.33;
  let l1=l0+.53+cut.y*cut.y*(end-begin-l0-1.1);
  let repair=s>=16000.;
  let band=groundHash(vec2i(section,sideId+19));
  let w0=select(.13+band*(hw-1.01),1.15+3.71*step(.5,band),repair);
  let w1=min(hw-.22,w0+.22+groundHash(vec2i(section,sideId+29))*(hw-.44));
  let has=step(select(.39,.83,repair),groundHash(vec2i(section,sideId+31)));
  let away=abs(u)+.034*(c.r-.5)+.074*(weathering-.5);
  let inCut=has*step(l0,along)*step(along,l1)*step(w0,away)*step(away,w1);
  col = mix(col, vec3f(0.054, 0.052, 0.051) * (0.8 + 0.5 * b.r + 0.3 * chip), inCut * (0.45 + 0.4 * fract(cut.y * 9.1)));
  rough = mix(rough, 0.42, inCut * 0.7);
  let rim = min(min(abs(along - l0), abs(along - l1)), min(abs(away - w0), abs(away - w1)));
  let inBox = has * step(l0 - 0.1, along) * step(along, l1 + 0.1) * step(w0 - 0.1, away) * step(away, w1 + 0.1);
  let seam = (1.0 - smoothstep(0.02, 0.055 + 0.02 * c.r, rim)) * inBox * mid;
  // cracks: long ones wandering along the lane joints, some right across, a few patches broken up like dried mud,
  // and the tar that was poured into the worst of them
  let wander = (weathering-.5)*.26 + (b.r - 0.5) * 0.5 + (c.r - 0.5) * 0.13 + (d.r - 0.5) * 0.03;
  let alongD = min(abs(u - 0.16 + wander), abs(abs(u) - hw * 0.5 - 0.9 + wander * 1.4));
  let alongOn = smoothstep(.43,.61,groundField(vec2f(u*.74,s*.173))*.44+old*.29+weathering*.27);
  let cellS = floor(s / 7.3);
  let hc = vec2f(groundHash(vec2i(i32(cellS),14)),groundHash(vec2i(i32(cellS),45)));
  let acrossD = abs(s - (cellS + 0.2 + 0.6 * hc.x) * 7.3 - u * (hc.y - 0.5) * 0.5 + wander * 1.6);
  let acrossOn = step(0.62, hc.y) * step(hc.x * 5.0 - 3.2, u * sign(hc.x - 0.5) + 1.2);
  let mud = smoothstep(0.1, 0.02, c.b) * smoothstep(0.585, 0.64, a.a * 0.55 + b.a * 0.45);
  let w2 = 0.004 + soft * 0.35;
  let faint = 0.004 / w2;
  let crack = max(max((1.0 - smoothstep(w2 * 0.5, w2 * 1.5, alongD)) * alongOn, (1.0 - smoothstep(w2 * 0.5, w2 * 1.5, acrossD)) * acrossOn) * min(1.0, faint * 1.6), mud * 0.7 * close) * mid;
  let tar = max(seam, (1.0 - smoothstep(0.022, 0.03 + soft, acrossD)) * acrossOn * step(0.8, hc.y) * mid);
  col = mix(col, vec3f(0.024, 0.023, 0.023), max(tar * 0.9, crack * 0.75));
  rough = mix(rough, 0.24, tar);
  // where the wheels run the stones are polished and dark with rubber; oil drips down the middle of each lane
  let autostrada=s>=16000.;
  let taper=clamp((hw-3.5)/7.25,0.,1.);
  let median=.97*taper;
  let divider=median+3.71;
  let outer=3.22+5.17*taper;
  let wheelLine=min(abs(abs(u)-mix(1.62,2.825,taper)),abs(abs(u)-mix(1.62,6.535,taper)));
  let lane = select(abs(abs(u) - hw * 0.5),wheelLine,autostrada);
  // Traffic does not use two perfectly straight rails. Let contact
  // patches drift with the cambers and feather into broken, polished tar.
  let parity=select(-1.,1.,u>0.);
  let wheel=lane-.78+.18*(batch-.5)+.074*parity*(mile-.5)+.12*(slide.g-.5)+.03*(b.a-.5);
  let tyreWidth=.24+.14*run.a;
  let track=exp(-wheel*wheel/(tyreWidth*tyreWidth));
  col *= 1.0 - track * (0.17 + 0.24 * run.r) * mix(1.0, 0.6, town);
  let aggregate=clamp((e.g-.5)*.6+(d.b-.5)*.8+(d.a-.5)*.42,-.46,.47);
  let fine=close*(1.-.85*tar)*(1.-.6*inCut);
  col*=mix(vec3f(1.),vec3f(.86,.88,.91)*(1.+aggregate*.54),fine);
  // Pale binder at the outer edge, compacted aggregate in the travel lanes.
  col*=mix(.81+.095*slide.r,1.,smoothstep(hw-.74,hw-.08,abs(u)));
  rough+=fine*aggregate*.21;
  rough -= track * 0.09;
  col *= 1.0 - exp(-pow(lane / 0.26, 2.0)) * 0.12 * smoothstep(0.35, 0.65, run.a);
  // black lines laid by tyres going in too fast
  let skid = smoothstep(0.5, 0.95, info.w) * smoothstep(0.5, 0.6, slide.r) * exp(-pow(abs(lane - 0.72) / 0.14, 2.0));
  col *= 1.0 - skid * 0.6;

  // paint: thick once, now chipped down to the stones and driven grey
  let worn = smoothstep(0.32, 0.65, .11*(.5-old)+.12*(weathering-.5)+ c.r * 0.42 + d.r * 0.3 + b.a * 0.42 - 0.04);
  let wide = 0.065;
  let edge = 1.0 - smoothstep(wide - soft, wide + soft, abs(abs(u) - (hw - 0.3)));
  let dash = step(fract(s / 9.0), 0.42);
  let solid = smoothstep(0.35, 0.55, info.w);
  let middle = (1.0 - smoothstep(wide - soft, wide + soft, abs(u))) * max(dash, solid);
  var paint = max(edge, middle * step(2.95, hw)) * (1.0 - step(0.95, town) * step(hw, 2.65));
  paint *= 1.0 - step(3.7, hw) * town;
  if (u > 0.0 && (abs(s - ${junctions[0]}.0) < 11.0 || abs(s - ${junctions[1]}.0) < 7.0)) { paint *= .05; }
  let paintFoot=fwidth(s);
  if(autostrada){
    // A continuous white inner edge, a narrow paved median and 2.36 m shoulders.
    let shoulder=smoothstep(outer+.13,outer+.32,abs(u));
    col*=mix(1.,.81+.28*b.g,shoulder);
    let centre=1.-smoothstep(.64*taper-soft,.64*taper+soft,abs(u));
    let joint=1.-smoothstep(.03,.05+soft,abs(fract(s/4.)-.5)*4.);
    let concrete=vec3f(.205,.20,.187)*(.68+.41*b.r+.37*d.r-.51*joint);
    col=mix(col,concrete,centre*taper);
    let laneDash=abs(fract(s/12.)-.5)*12.;
    let stripe=(1.-smoothstep(.077-soft,.077+soft,abs(abs(u)-divider)))
        *(1.-smoothstep(1.95,2.05+paintFoot,laneDash))*smoothstep(.58,.9,taper);
    let inner=1.-smoothstep(.082-soft,.082+soft,abs(abs(u)-median));
    let edgeLine=1.-smoothstep(.092-soft,.092+soft,abs(abs(u)-outer));
    let rimLine=(1.-smoothstep(.042-soft,.042+soft,abs(abs(u)-.64)))*taper;
    let button=(1.-smoothstep(.05,.10+soft,abs(abs(u)-median-.19)))*
        (1.-smoothstep(.07,.13+soft,laneDash))*mid*taper;
    let coverage=.71+.28*worn;
    col=mix(col,vec3f(.82,.81,.76),coverage*max(max(edgeLine,stripe),rimLine));
    col=mix(col,vec3f(.80,.785,.71),inner*coverage);
    col+=button*vec3f(.52,.53,.50)*(1.+solar.phase.w*1.75);
    paint=0.;
  }
  if(u<0. && (abs(s-${4096+portals[0]}.0)<6.5 || abs(s-${4096+portals[1]}.0)<6.5)){paint=0.;}
  let keep = paint * worn * mix(0.82, 0.55, track);
  col = mix(col, vec3f(0.63, 0.625, 0.59) * (0.74 + 0.31 * b.r) * (0.86 + 0.19 * d.r), keep);
  rough = mix(rough, 0.42, keep);

  // the sides gather dust, gravel and needles, and weeds push through
  let rim2 = hw - abs(u) + .36*(weathering-.5)+.22*(batch-.5) + (b.r - 0.5) * 0.5 + (c.r - 0.5) * 0.3;
  // The shoulder contains the same aggregate as the roadside. Sample
  // in metres, using the raster footprint to filter at grazing angles.
  let shoulderUV=wp.xz*.52+vec2f(.046,.059)*(b.rg-.5);
  let asphaltUV=vec2f(.8*wp.x-.6*wp.z,.6*wp.x+.8*wp.z)*.91;
  let mineralPatch=groundPatch(wp.xz*.843);
  let ballast=patchGrad(stones,sr,shoulderUV,mineralPatch);
  let shoulderNormal=patchGrad(stonesNR,sr,shoulderUV,mineralPatch);
  let tarNormal=patchGrad(clayNR,sr,asphaltUV,mineralPatch);
  let chipEdge=(ballast.a-.5)*.3+(d.a-.5)*.11;
  let dusty = 1.0 - smoothstep(-.17,.38,rim2+chipEdge);
  let grit = mix(vec3f(0.215, 0.192, 0.155), vec3f(0.36, 0.335, 0.282), d.r * 0.6 + e.r * 0.4) * (0.7 + 0.5 * c.a);
  let stoneColour=mix(grit,ballast.rgb*vec3f(1.42,1.31,1.16),.66);
  let fill=(.88+.43*ballast.a)*(.83+.33*run.r);
  let stoneMask=smoothstep(.31,.66,ballast.a+.32*(c.g-.5));
  let gravel=mix(grit*.83,stoneColour*fill,.38+.62*stoneMask);
  col = mix(col,mix(grit,gravel,mid),dusty * mix(.98,.55,town));
  col *= 1.+fine*(tarNormal.b-.5)*.22*(1.-dusty);
  let weed = smoothstep(0.58, 0.7, c.g * 0.5 + b.g * 0.5) * smoothstep(0.1, -0.3, rim2) * (1.0 - town * 0.6);
  col = mix(col, mix(vec3f(0.04, 0.055, 0.016), vec3f(0.13, 0.12, 0.045), d.a), weed * 0.85);
  rough = mix(rough, 0.95, max(dusty, weed));
  // what blows across from the hill
  let litter = smoothstep(0.765, 0.79, d.g * 0.55 + c.a * 0.28 + a.r * 0.2 + dusty * 0.06) * close;
  col = mix(col, mix(vec3f(0.17, 0.1, 0.035), vec3f(0.09, 0.085, 0.03), e.r), litter * 0.8);

  var n = normalize(nrm);
  let bump = vec2f(dx.r - d.r, dz.r - d.r) * 0.36 * close * (1.0 - tar * 0.8) + vec2f(dx.a - d.a, dz.a - d.a) * 0.4 * close * chip;
  let tarXY=tarNormal.rg-.5;
  let sandXY=shoulderNormal.rg-.5;
  let aggregateN=mix(vec2f(.8*tarXY.x+.6*tarXY.y,.6*tarXY.x-.8*tarXY.y)*.48*(1.-.81*tar),
                     sandXY*(1.09+.42*stoneMask),dusty);
  n = normalize(n - vec3f(bump.x, 0.0, bump.y)*(.66+.34*dusty)
                  +vec3f(aggregateN.x,0.,-aggregateN.y)*close);

  let localWeather=weatherAt(wp.xz);
  let shelter=exposureAt(s);
  let pack=snowCover(wp.y)*shelter;
  var snow=0.;
  if(pack>.001){
    let blanket=roadSnow(q,hw,pack);
    let crust=groundField(q*vec2f(4.3,2.2)+vec2f(.14,.91));
    let edgeIce=(weathering-.5)*.42+(d.a-.5)*.37+(b.g-.5)*.27+(crust-.5)*.28;
    let ruts=smoothstep(.21,.88,track);
    let snowRim=(1.-smoothstep(.04,.18,abs(abs(wheel)-.28)))*(1.-ruts);
    snow=clamp(blanket+(edgeIce+snowRim*.105)*smoothstep(.0,.28,blanket),0.,1.);
    let slush=clamp(track*.74+(1.-snow)*.68,0.,1.);
    // The loose windrow sits just inside the shoulder. Its dirty inner
    // face and sun-facing crown follow the broken edge of the paving.
    let snowDrift=rim2-.24+.47*(batch-.5)+.35*(crust-.5);
    let crest=1.-smoothstep(.02,.24+.13*weathering,abs(snowDrift));
    let gritBank=(1.-smoothstep(.03,.24,abs(snowDrift-.26)))*(.47+.53*c.a);
    let shoulder=smoothstep(-.91,.16,-rim2);
    let compact=mix(vec3f(.76,.83,.89),vec3f(.42,.46,.48),slush)*(.72+.19*d.a+.16*weathering+.18*crust-.12*snowRim);
    let powder=vec3f(.78,.842,.89)*(.89+.17*weathering+.094*crust);
    let frost=mix(compact,powder,shoulder)*(1.+.105*crest-.27*gritBank);
    col=mix(col,frost,snow);
    rough=mix(rough,.82,snow);
    n=normalize(mix(n,nrm+vec3f(c.r-.5,0.,c.a-.5)*.16,snow*.85));
  }
  let shadow = weatherLight(wp)*sunAt(wp + vec3f(0.0, 0.05, 0.0), 1.0, smat, smap, sh, wmat, wmap, cmat, cmap);
  let day = daylight(wp);
  let open = skyView(hmap, sr, wp, n) * info.z;
  // under the car it is dark
  let l = (carInv * vec4f(wp, 1.0)).xyz;
  let body = length(max(abs(l.xz) - vec2f(1.75, 0.62), vec2f(0.0)));
  let tyre=abs(l.xz)-vec2f(1.34,.82);
  let under=1.-max(.94*exp(-body*body*5.5),.985*exp(-dot(tyre,tyre)*23.))*
                  (1.-smoothstep(.32,1.28,abs(l.y)));
  let amb = (mix(GNDAMB * 0.6, SKYAMB, 0.35 + 0.65 * open) * (0.3 + 0.7 * open) + vec3f(0.15, 0.105, 0.064) * (1.0 - open)) * day * under;
  var out = col * (SUNCOL * max(dot(n, SUN), 0.0) * shadow * 0.9 + amb * 0.92 + (lampLight(wp) + localLight(wp,n)) * under);

  // low light skates along it: every stone's top catches the sun, and toward the horizon the whole road shines
  let NoV = max(dot(n, V), 0.02);
  let H = normalize(V + SUN);
  // looked along, the stones hide each other's polished tops: rough asphalt never turns to foil
  let r = clamp(rough + 0.22 * pow(1.0 - NoV, 6.0), 0.3, 0.95);
  let al = r * r;
  let NoH = max(dot(n, H), 0.0);
  let den = NoH * NoH * (al * al - 1.0) + 1.0;
  let D = al * al / (3.14159 * den * den);
  let F = 0.04 + (max(1.0 - r, 0.04) - 0.04) * pow(1.0 - max(dot(V, H), 0.0), 5.0);
  let k = al * 0.5;
  let NoL = max(dot(n, SUN), 0.0);
  let vis = 0.25 / ((NoV * (1.0 - k) + k) * (NoL * (1.0 - k) + k));
  let polish = (1.-.81*snow)*(1.0 - dusty * 0.8) * (1.0 - weed);
  // only the worn tops of the stones shine: a glitter close by, a dull bloom further off, less of it where rubber lies
  let glint = mix(.8,.64+.38*smoothstep(.36,.74,e.r*.7+d.r*.3),close) * (1.0 - track * 0.35) * (1.0 - inCut * 0.4);
  out += SUNCOL * min(D * F * vis, 2.4) * glint * NoL * shadow * polish;
  let R = reflect(-V, normalize(mix(vec3f(0.0, 1.0, 0.0), n, 0.5)));
  let Fs = (0.04 + (max(1.0 - r, 0.04) - 0.04) * pow(1.0 - NoV, 5.0)) / (1.0 + al * 3.5);
  let sky = skyWithClouds(normalize(vec3f(R.x, abs(R.y) + 0.03, R.z)), dome, ssky, 5.5).rgb;
  out += sky * Fs * open * day * under * polish * 0.8;
  // Basin dimensions and tunnel drainage match Road::surfaceWater.
  if(solar.headlights[0].w>0.){
    out+=col*under*trafficLight(wp,n,cam,localWeather.y);
  }
  if(localWeather.y>.0001){
    let film=localWeather.y*shelter*(1.-snow);
    let basin=roadBasin(q,hw,drain,film);
    // Break the meniscus on the topmost stones. Sub-centimetre relief
    // filters away with distance without moving the catchment.
    let shore=(b.a-.5)*.51+(c.g-.5)*.53+(d.a-.5)*.61;
    let pool=clamp(basin+shore*(.64+.36*close)*(4.*basin*(1.-basin)),0.,1.);
    let wet=film*(.68+.32*pool);
    // Below zero the film turns to glaze: no rings, trapped air, dull rims of hoar.
    let glaze=frostAt(wp.y)*smoothstep(.05,.42,film);
    let ring=dropNormal(wp.xz,solar.weather.z,dist,localWeather.x*shelter)*(1.-glaze);
    let wobble=((c.ag-.5)*.023+(d.rg-.5)*.021)*(1.-.71*pool)+ring*(.021+.092*pool)+(b.rg-.5)*.05*glaze;
    let wn=normalize(mix(n,nrm,.64+pool*.35)+vec3f(wobble.x,0.,wobble.y));
    let refl=reflect(-V,wn);
    let fresnel=.035+.80*pow(1.-clamp(dot(wn,V),0.,1.),4.);
    let reflected=normalize(vec3f(refl.x,abs(refl.y)+.01,refl.z));
    let bankLight=stormBank(reflected,bank,bs,4.6-3.7*pool);
    let mirror=mix(skyWithClouds(reflected,dome,ssky,4.6-3.7*pool).rgb,bankLight.rgb,bankLight.a);
    var sheen=mirror*(.46+.54*open)*day*(.32+.59*pool);
    let head=localLight(wp,wn);
    sheen+=head*.14;
    // Specular streaks from the same street lamps as the diffuse pass.
    if(solar.phase.x>.01 && dist<105.){
      for(var j=0; j<12; j++){
        let lamp=solar.lamps[j];
        if(lamp.w<=0.){break;}
        let delta=lamp.xyz-wp;
        let axis=normalize(normalize(delta)+V);
        let gloss=pow(max(dot(axis,wn),0.),mix(84.,620.,pool));
        if(gloss==0.){continue;}
        sheen+=vec3f(1.,.48,.13)*lamp.w*solar.phase.x*gloss*(135.+175.*pool)*
               lampTransmission(wp,lamp.xyz)/(10.+dot(delta,delta));
      }
    }
    let behind=exp(-abs(l.x+4.)*.38)*step(l.x,-2.);
    let stripe=exp(-pow(abs(abs(l.z)-.68)*3.,2.));
    sheen+=vec3f(.26,.012,.005)*behind*stripe*solar.phase.w;
    out=out*(1.-(.42+.12*pool)*wet)+wet*under*(sheen*fresnel+length(ring)*pool*SKYAMB*.18);
    if(glaze>.01){
      let hoar=glaze*smoothstep(.34,.72,(d.a+b.g)*.5+.30*(1.-track)-.32*pool);
      let icy=vec3f(.50,.56,.62)*(SUNCOL*max(dot(nrm,SUN),0.)*shadow*.8+amb*.95+(lampLight(wp)+localLight(wp,n))*under);
      out=mix(out,icy,hoar*.46+glaze*pool*.16);
    }
  }
  if(dist<108.){out*=trafficContact(wp);}
  out = aerial(out, cam, wp);
  return vec4f(out, 2.0 + log(max(dist, 1.0)));
}
${lattice}
${scans}
${pavement}
${impacts}

`, [skyLib, shadowLib, tunnelLib, heightLib]);

/** How open the sky is over a spot of road: the hill on its right takes a good part of it. */
function openness(r) {
  let h = 0;
  for (const d of [5, 11, 20]) h = Math.max(h, (groundHeight(r.x - r.hz * d, r.z + r.hx * d) - r.y) / d);
  return 1 / (1 + 0.75 * Math.max(0, h));
}

export function buildRoad(deps) {
  const mat = new THREE.NodeMaterial(), nz = texture(deps.noise2D), dome = texture(deps.sky.texture), meshes = [];
  mat.fragmentNode = roadShade({
    wp: positionWorld, nrm: normalWorld, q: uv(), info: attribute('info', 'vec4'), drain:attribute('drain','vec2'), cam: U.camPos, hmap: texture(deps.heights), nz, sr: sampler(nz), dome, ssky: sampler(dome), bank:texture(deps.storm), bs:sampler(texture(deps.storm)),
    stones:texture(deps.chips),stonesNR:texture(deps.chipNR),clayNR:texture(deps.dustNR),
    carInv: U.carInv, ...lightInputs(deps),
  });
  const PART = 110, W = 11, r = {};
  for (let from = 0; from < ROAD_LENGTH; from += PART) {
    const to = Math.min(ROAD_LENGTH, from + PART), n = Math.round(to - from), pos = [], q = [], info = [], drain = [], index = [];
    for (let i = 0; i <= n; i++) {
      const s = lerp(from, to, i / n);
      roadAt(s, r);
      const town = smoothstep(AT.gate - 25, AT.gate + 5, s), left = lerp(1.0, 0.12, town), right = lerp(0.75, 0.12, town);
      let hard = 0;
      for (const d of [0, 15, 30, 45]) hard = Math.max(hard, Math.abs(roadAt(Math.min(ROAD_LENGTH, s + d)).k));
      const open = town < 1 ? lerp(openness(r), 1, town) : 1;
      for (let j = 0; j < W; j++) {
        const f = j / (W - 1), u = j === 0 ? -r.hw - left : j === W - 1 ? r.hw + right : lerp(-r.hw, r.hw, (j - 1) / (W - 3));
        const y = r.y + surface(s, clamp(u, -r.hw, r.hw), r.bank) - (f === 0 || f === 1 ? 0.05 : 0);
        pos.push(r.x - r.hz * u, y, r.z + r.hx * u);
        q.push(u, s); drain.push(r.bank,r.grade);
        info.push(r.hw, town, open, clamp(hard * 130 - 0.25));
      }
      if (i < n) for (let j = 0; j < W - 1; j++) { const a = i * W + j, b = a + 1, c = a + W, d = c + 1; index.push(a, b, c, b, d, c); }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(q, 2));
    g.setAttribute('info', new THREE.Float32BufferAttribute(info, 4));
    g.setAttribute('drain',new THREE.Float32BufferAttribute(drain,2));
    g.setIndex(index);
    g.computeVertexNormals();
    meshes.push(new THREE.Mesh(g, mat));
  }
  for(let from=1;from<passLength-1;from+=100) {
    const n=Math.min(passLength-1-from,100)*2;
    const pos=[],q=[],info=[],drain=[],index=[];
    for(let i=0;i<=n;i++){
      const s=from+i*.5,p=passAt(s),grade=.5*(passAt(s+1).y-passAt(s-1).y);
      const mouth=1-smoothstep(1,17,Math.min(s,passLength-s));
      for(let j=0;j<W;j++) {
        const u=lerp(-p.hw-.49,p.hw+.49,j/(W-1)),b=passAt(s,u);
        const y=b.y+surface(4096+s,u,p.bank)+(j===0||j===W-1?-.15:0);
        const at=mouth>0 ? nearCoast(b.x,b.z) : null;
        const base=mouth>0&&at ? roadAt(at.s).y+surface(at.s,at.u)+.012 : y;
        const cut=mouth>0&&at ? smoothstep(4,2,at.u) : 0;
        pos.push(b.x,lerp(y,base,cut)-.20*smoothstep(2.6,1.4,at?.u??20)*mouth,b.z);
        q.push(u,4096+s);drain.push(p.bank,grade);
        info.push(p.hw,Math.max(village(s),mouth),.91,clamp(Math.abs(p.k)*52));
        if(i<n && j<W-1){const a=i*W+j;index.push(a,a+1,a+W,a+1,a+W+1,a+W);}
      }
    }
    const g=new THREE.BufferGeometry();
    g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));
    g.setAttribute('uv',new THREE.Float32BufferAttribute(q,2));
    g.setAttribute('info',new THREE.Float32BufferAttribute(info,4));
    g.setAttribute('drain',new THREE.Float32BufferAttribute(drain,2));
    g.setIndex(index);g.computeVertexNormals();
    meshes.push(new THREE.Mesh(g,mat));
  }
  const columns=17;
  for(let from=1;from<valleyLength-1;from+=120){
    const n=Math.round(2*Math.min(120,valleyLength-1-from));
    const pos=[],q=[],info=[],drain=[],index=[];
    for(let i=0;i<=n;i++){
      const s=from+i*.5,p=valleyAt(s),join=Math.min(s,valleyLength-s);
      for(let j=0;j<columns;j++){
        const u=lerp(-p.hw-.52,p.hw+.52,j/(columns-1));
        const x=p.x-u*p.hz,z=p.z+u*p.hx;
        let y=p.y+.065-.011*Math.abs(u)-u*p.bank+.012*(noise2(s*.16,u*.28)-.5);
        if(join<16){
          const a=nearPass(x,z);
          if(a){
            const r=passAt(a.s);
            const base=a.y+surface(4096+a.s,a.u,r.bank)+a.u*r.bank;
            y=lerp(y,base+.016,smoothstep(15,3.6,join))-.15*smoothstep(3.4,2.0,join);
          }
        }
        if(j===0||j===columns-1)y-=.136;
        pos.push(x,y,z);q.push(u,valleyBase+s);drain.push(p.bank,p.grade);
        info.push(p.hw,0,.97,clamp(Math.abs(p.k)*110));
        if(i<n&&j<columns-1){
          const a=i*columns+j;index.push(a,a+1,a+columns,a+1,a+columns+1,a+columns);
        }
      }
    }
    const g=new THREE.BufferGeometry();
    for(const [name,values,size] of [['position',pos,3],['uv',q,2],['info',info,4],['drain',drain,2]])
      g.setAttribute(name,new THREE.Float32BufferAttribute(values,size));
    g.setIndex(index);g.computeVertexNormals();meshes.push(new THREE.Mesh(g,mat));
  }
  return meshes;
}

// ---------- what lines it
const P = (s, u, up = 0) => { const p = roadPoint(s, u, {}); return [p.x, p.y + up, p.z]; };
/** A block that follows the road from s0 to s1 between u0 and u1, its foot and head given in metres over the road. */
function block(m, s0, s1, u0, u1, low, high, color, mat, ends = true) {
  const r0 = roadAt(s0), r1 = roadAt(s1), at = (r, u, h) => [r.x - r.hz * u, r.y + h, r.z + r.hx * u];
  const [a, b] = u0 < u1 ? [u0, u1] : [u1, u0];
  const A = at(r0, a, low), B = at(r0, b, low), C = at(r1, b, low), D = at(r1, a, low), E = at(r0, a, high), F = at(r0, b, high), G = at(r1, b, high), H = at(r1, a, high);
  m.face([E, F, G, H], color, mat);
  m.face([B, C, G, F], color, mat);
  if(mat===MAT.stone)m.lastUVs([[s0,low],[s1,low],[s1,high],[s0,high]]);
  m.face([D, A, E, H], color, mat);
  if(mat===MAT.stone)m.lastUVs([[-s1,low],[-s0,low],[-s0,high],[-s1,high]]);
  if (ends) { m.face([A, B, F, E], color, mat); m.face([C, D, H, G], color, mat); }
}

export function dressRoad(blocks, rand, detail) {
  const at = (s, u = 0) => { const p = P(s, u); return blocks.at(p[0], p[2]); };
  const open = (s) => s < TUNNEL.s0 - 4 || s > TUNNEL.s1 + 4;
  // Retain the old windbreak only beyond the ends of the open terrace.
  const fence = s => {
    const p=P(s,roadAt(s).hw+fieldWidth(s)+1);
    p[1]=groundHeight(p[0],p[2]);
    return p;
  };
  const timber=[.19,.115,.058];
  // Both halves use the same ridge, so the raw end grain is hidden until
  // the nails pull free. Keep the longitudinal grain continuous across it.
  function splitPlank(m,len,seam,seed,color,initial,parts) {
    const levels=[0,.005,.023,.051,.064,.082,.115,.12];
    const ridge=levels.map((y,i)=>{
      const grain=Math.sin(seed*37+i*13.9);
      const offset=i===0||i===7 ? .026*grain : (i%2 ? 1 : -1)*(.063+.055*grain);
      return {y,x:seam+offset,z:i===0||i===7 ? .0275 : .0325};
    });
    for(const left of [true,false]){
      const first=m.count;
      const edge=(p,front,cut)=>[cut?p.x:left?0:len,p.y,front?p.z:-p.z];
      const face=(points,tint)=>m.face(points,tint,MAT.wood)
          .lastUVs(points.map(([x,y,z])=>[.026+y+.12*z,x+seed]));
      for(let i=1;i<ridge.length;i++){
        const a=ridge[i-1],b=ridge[i];
        const shade=i===1?.76:i===7?1.24:1.+.052*Math.sin(seed*93+i*5.7);
        const tint=tone(color,shade);
        for(const front of [true,false]){
          const row=[edge(a,front,false),edge(a,front,true),edge(b,front,true),edge(b,front,false)];
          face(front===left?row:row.reverse(),tint);
        }
        const end=[edge(a,true,true),edge(a,false,true),edge(b,false,true),edge(b,true,true)];
        face(left?end:end.reverse(),tone([.43,.26,.111],.93+.18*Math.cos(i*2.7+seed)));
        if(i===1||i===2||i===7){
          const last=i===2?ridge.at(-2):b;
          const outer=[edge(a,false,false),edge(a,true,false),edge(last,true,false),edge(last,false,false)];
          face(left?outer:outer.reverse(),color);
        }
      }
      const bottom=ridge[0],top=ridge.at(-1);
      for(const p of [bottom,top]){
        const rim=[edge(p,true,false),edge(p,true,true),edge(p,false,true),edge(p,false,false)];
        face(left===(p===top)?rim:rim.reverse(),color);
      }
      const pin=left?.08:len-.08;
      m.box(pin,.042,-.038,.036,.036,.012,[.11,.095,.082],MAT.metal,{bottom:true});
      parts.push(['timber',first-initial,m.count-first,left?seam:len-seam]);
    }
  }
  const posts=new Set();
  function stake(s,p,angle) {
    if(posts.has(s))return;
    posts.add(s);
    const m=blocks.at(p[0],p[2]), first=m.count;
    m.push(p,angle);
    m.box(0,-.18,0,.14,1.16,.14,tone(timber,.88+.13*Math.cos(s)),MAT.wood,{bottom:true});
    m.solid(first,'stake',0,.49,0,.14,.98,.14,0,s);
    m.pop();
  }
  const stoneRand=rng(729);
  for(let s=65;s<564;s+=3){
    const a=fence(s),b=fence(s+3),m=blocks.at(a[0],a[2]);
    if((nearPass(a[0],a[2])?.d??99)<8 || (nearPass(b[0],b[2])?.d??99)<8)continue;
    if(s>=194 && s<446){
      // Faulted slabs rise directly from the contact line. Their feet extend
      // into the soil even on the steeper parts of the shoulder.
      const rim=(t,j)=>{
        const f=fence(t),r=roadAt(t);
        const run=j===0?0:j===1?.16+.08*Math.sin(t):1.8+.6*Math.sin(.4*t);
        const h=j===0?-1.35:j===1?.88+.26*Math.sin(.51*t):2.55+.84*Math.cos(.3*t)+.26*Math.sin(1.1*t);
        return [f[0]-r.hz*run,f[1]+h,f[2]+r.hx*run];
      };
      for(let t=s;t<s+3;t+=1.5){
        const initial=m.count;
        const lo=rim(t,0),hi=rim(t+1.5,0);
        const dx=hi[0]-lo[0],dz=hi[2]-lo[2],span=Math.hypot(dx,dz);
        for(let j=0;j<2;j++){
          const c=tone([.46,.435,.375],.73+.46*stoneRand());
          const v=[rim(t,j),rim(t+1.5,j),rim(t+1.5,j+1),rim(t,j+1)];
          m.face([v[0],v[1],v[3]],c,MAT.rock);
          m.face([v[1],v[2],v[3]],tone(c,.82+.24*stoneRand()),MAT.rock);
          // End faces are exposed when only the neighbouring slab gives way.
          const back=v.map(([x,y,z])=>[x-.49*dz/span,y,z+.49*dx/span]);
          m.face(back,tone(c,.68),MAT.rock);
          for(const [i,k] of [[0,3],[2,1],...(j===1?[[3,2]]:[])])
            m.face([v[i],v[k],back[k],back[i]],tone(c,.77),MAT.rock);
        }
        const base=(lo[1]+hi[1])*.5+1.35;
        const height=Math.max(rim(t,2)[1],rim(t+1.5,2)[1])-base;
        m.solid(initial,'slab',(lo[0]+hi[0])*.5-.23*dz/span,base+(height-.42)*.5,
          (lo[2]+hi[2])*.5+.23*dx/span,span,height+.42,.46,-Math.atan2(dz,dx));
      }
      const r=roadAt(s);
      // behind the slabs, never above the ground there
      const bx=a[0]-r.hz*2.4,bz=a[2]+r.hx*2.4,size=2.3+stoneRand()*1.65;
      boulder(m,stoneRand,bx,Math.min(a[1]+1.5,groundHeight(bx,bz)+size*.2),bz,size);
      continue;
    }
    const d=Math.hypot(a[0]-b[0],a[2]-b[2]),rise=b[1]-a[1];
    const angle=Math.atan2(a[2]-b[2],b[0]-a[0]),pitch=Math.atan2(rise,d);
    const len=Math.hypot(d,rise);
    stake(s,a,angle);
    stake(s+3,b,angle);
    const initial=m.count,parts=[];
    m.push(a,angle);
    for(const y of [.38,.78]){
      m.push([0,y,-.095]);
      m.matrix.multiply(new THREE.Matrix4().makeRotationZ(pitch));
      const seam=len*(.49+.12*Math.sin(s*1.41+y*8.));
      splitPlank(m,len,seam,Math.sin(s+y),tone(timber,1+.12*Math.sin(s+y)),initial,parts);
      m.pop();
    }
    m.solid(initial,'fence',d*.5,.64+rise*.5,-.095,d,.52,.078,0,s);
    m.solids.at(-1).push(parts,pitch);
    m.pop();
  }

  const broom=rng(12843);
  for(const {s,u,size,angle,aspect,bloom} of broomPatches()){
    if(!bloom)continue;
    const p=P(s,u),m=blocks.at(p[0],p[2]);
    p[1]=groundHeight(p[0],p[2])-size*.14;
    m.push(p,angle,size);
    const start=m.count;
    for(let j=0;j<14;j++){
      const a=2.4*j+broom()*.54,d=.16+broom()*.72,x=d*Math.cos(a),z=d*Math.sin(a);
      const h=(1.13-.46*d*d+broom()*.26)*aspect;
      m.face([[x*.35,.16,z*.35],[x*.35+.025,.16,z*.35],[x+.01,h,z],[x,h,z]], [.075,.085,.018],MAT.leaf);
      const gold=tone([.94,.49,.025],.45+broom()*.52);
      for(let k=0;k<6;k++){
        const t=.77+.044*k, y=h*t, yaw=a+k*2.4;
        const dx=.058*Math.cos(yaw),dz=.058*Math.sin(yaw);
        const X=x*t+dz*.64,Z=z*t-dx*.64;
        m.face([[X,y-.021,Z],[X+dx,y+.025,Z+dz],[X+dz*.7,y+.065,Z-dx*.7],[X-dx,y+.016,Z-dz]],gold,MAT.leaf);
      }
    }
    m.solid(start,'bloom',0,0,0,1.65,aspect*1.3,1.65);
    m.pop();
  }
  // Small, half-buried limestone chips gather outside the worn tracks.
  const scree=rng(644);
  for(let i=0;i<118;i++){
    const s0=247+scree()*100, shoulder=(i%2?1:-1)*(2.55+scree()*3.4);
    for(let j=0;j<7;j++){
      const s=s0+scree()*2.7,u=runway(s)+shoulder+scree()-.5;
      if(trailMask(s,u)>.54)continue;
      const p=P(s,u),m=blocks.at(p[0],p[2]),size=.046+.14*scree()**3;
      boulder(m,scree,p[0],groundHeight(p[0],p[2])-size*.18,p[2],size);
    }
  }
  // Poppies and small straw-coloured blooms grow in drifts along the ridge.
  const flowers=rng(619);
  for(let k=0;k<105;k++){
    const station=238+flowers()*151,side=flowers()<.5?-1:1;
    const u0=ridge(station)+side*(3.5+flowers()*5.8);
    const red=flowers()>.37;
    for(let i=0;i<24;i++){
      const s=station+(flowers()-.5)*4.5,u=u0+(flowers()-.5)*2.4;
      if(trailMask(s,u)>.24 || u>fieldWidth(s)+1)continue;
      const p=P(s,u),m=blocks.at(p[0],p[2]);
      p[1]=groundHeight(p[0],p[2]);
      const h=.13+flowers()*.26, r=.021+flowers()*.025;
      const c=tone(red?[.53,.026,.011]:[.69,.48,.16],.55+flowers()*.45);
      m.push(p,flowers()*6.28);
      const start=m.count;
      m.face([[-.016,-.055,0],[.016,-.055,0],[.051,h,0],[.044,h,0]],[.062,.104,.019],MAT.cloth);
      for(const sign of [-1,1]){
        m.face([[.048-r,h,0],[.048+r,h,0],[.048+r*.72,h+r*.86,sign*r],[.048-r*.8,h+r*.63,sign*r]],c,MAT.cloth);
        m.face([[0,.04,0],[sign*.09,h*.63,.019],[.025,h*.32,-.012]],[.078,.146,.021],MAT.cloth);
      }
      m.solid(start,'flower',0,0,0,.16,h,.16);
      m.pop();
    }
  }
  // ---------- what guards the drop: rough stone walls, blocks with gaps you can see the sea through, guard stones, W-beams
  let last={style:-1,at:0};
  for (let s = 2; s < AT.gate - 26;) {
    const gapped = noise2(s * 0.011, 3) > 0.5, len = gapped ? 2.1 + rand() * 0.5 : 2.6 + rand() * 0.8, gap = gapped ? 0.55 : 0;
    if (!open(s) || !open(s + len)) { s += 1; continue; }
    const r = roadAt(s), u0 = -r.hw - 0.5, u1 = u0 - 0.46, m = at(s, u0), c = tone(STONE, 0.62 + rand() * 0.3), h = (s > 380 && s < 600 ? 0.56 : 0.74) + (rand() - 0.5) * 0.05;
    m.setWear(0.6, 2);
    const start=m.count;
    const centre=(u0+u1)*.5;
    const section=(t,du,y)=>{
      const v=roadAt(t);
      return [v.x-(centre+du)*v.hz,v.y+y,v.z+(centre+du)*v.hx];
    };
    // A rail bridges the gap to the next length, a wall keeps it open.
    const style=edgeStyle(s,1,true),next=s+len+gap,beam=style===EDGE.rail;
    const reach=beam?gap:0,goes=next<AT.gate-26 && open(next) && edgeStyle(next,1,true)===style;
    parapetSkin(m,section,s,len,.23,-1.6,h,1,true,c,{from:last.style!==style||Math.abs(last.at-s)>.1,to:!goes,reach});
    last={style,at:next};
    // Keep the random stream of the established verge and lamp positions.
    for(let i=0;i<(gapped?4:6);i++)rand();
    if (gapped && !beam) block(m, s + len - 0.1, s + len + gap + 0.1, u0 - 0.06, u1 + 0.06, -1.6, 0.2, tone(STONE, 0.7), MAT.stone);
    if (rand() < 0.05 * detail) { const p = P(s + len / 2, u1 - 0.3); leaves(m, rand, p[0], p[1] + 0.5, p[2], 1.0, 0.6, 0.8, 50, 0.42, rand() < 0.45 ? pick(rand, BLOOMS) : GREEN); }
    const mid=P(s+(len+reach)/2,(u0+u1)/2),tangent=roadAt(s+(len+reach)/2);
    m.solid(start,'wall',mid[0],mid[1]+.23,mid[2],len+reach,h+1.,.46,-Math.atan2(tangent.hz,tangent.hx));
    s += len + gap;
  }
  // ---------- galvanised lamps on the sea side, edge posts on the other, curve boards and signs at the corner
  for (let s = 24; s < AT.gate - 20; s += 36) {
    if (!open(s) || (s > 440 && s < 540)) continue;
    const r = roadAt(s), u = -r.hw - 1.12, p = P(s, u), m = at(s, u);
    const initial=m.count;
    m.setWear(0.4, 3);
    m.lathe(p[0], p[2], [[0.085, p[1] - 1.2], [0.08, p[1] + 1.1], [0.066, p[1] + 1.14], [0.04, p[1] + 4.72]], 8, ZINC, MAT.metal);
    const q = P(s, u + 0.95, 0);
    m.rod([p[0], p[1] + 4.68, p[2]], [q[0], p[1] + 4.84, q[2]], 0.052, ZINC, MAT.metal);
    m.lathe(q[0], q[2], [[0.05, p[1] + 4.66], [0.12, p[1] + 4.69], [0.12, p[1] + 4.77]], 10, [0.5, 0.42, 0.3], MAT.lamp);
    m.push([q[0], p[1] + 4.76, q[2]], Math.atan2(-r.hx, -r.hz));
    m.box(-.04, 0, 0, .66, .06, .27, ZINC, MAT.metal, {bottom:true});
    m.box(-.12, .06, 0, .40, .055, .19, [.34,.35,.35], MAT.metal);
    m.pop();
    m.solid(initial,'lamp',p[0],p[1]+2.27,p[2],.22,4.76,.22);
  }
  for (let s = 8; s < AT.gate - 30; s += 18) {
    if (!open(s) || fieldWidth(s)>0) continue;
    const r = roadAt(s), p = P(s, r.hw + 0.6), m = at(s, r.hw);
    const initial=m.count;
    m.push(p, Math.atan2(-r.hz, r.hx));
    delineator(m, 1);
    m.solid(initial,'marker',0,.4,0,.11,1,.14);
    m.pop();
  }
  const sign = (s, u, draw, dir = 1) => {
    const r=roadAt(s), p=P(s,u), m=at(s,u);
    // Beyond the wall the ground falls away: longer posts, and the plates a little lower.
    const g=groundHeight(p[0],p[2]);
    p[1]=Math.min(p[1],Math.max(p[1]-.6,g));
    m.push(p,Math.atan2(-r.hx*dir,-r.hz*dir));
    draw(m,Math.min(0,g-p[1])-.4);
    m.pop();
  };
  // Red and white board on the outside of the bend, its arrows pointing round it.
  const chevron = (m) => {
    const initial=m.count,RED=[.62,.022,.02],PALE=[.84,.84,.81];
    m.lathe(0,0,[[.032,-.1],[.032,1.6]],8,ZINC,MAT.metal);
    const plate=m.count;
    m.box(0,.72,.05,.96,.9,.03,PALE,MAT.paint,{bottom:true});
    for(const k of [-.36,-.04,.28])for(const d of [-1,1]){
      const q=[[k-.1,1.17+d*.41],[k+.06,1.17+d*.41],[k+.2,1.17],[k+.04,1.17]].map(([x,y])=>[x,y,.068]);
      m.face(d<0?q:q.reverse(),RED,MAT.paint);
    }
    m.solid(initial,'sign',0,.735,0,.06,1.67,.06);
    m.solids.at(-1).push([['post',0,plate-initial],['plate',plate-initial,m.count-plate]]);
  };
  for (const d of [-84, -70, -56, -42, -28]) sign(AT.corner + d, -roadAt(AT.corner + d).hw - 1.35, chevron);
  const post = (...plates) => (m,foot) => signpost(m,plates,{foot});
  const tri = {shape:'triangle'}, disc = {shape:'disc'};
  const right = (s, draw, off = 0.9) => sign(s, roadAt(s).hw + off, draw);
  const left = (s, draw, off = 1.1) => sign(s, -roadAt(s).hw - off, draw, -1);
  for (const s of [TUNNEL.s0 - 30, AT.gate - 34]) right(s, post(['limit50',1.62,disc]), .7);
  right(AT.corner - 150, post(['bends',1.62,tri]));
  right(AT.bay - 60, post(['rocks',1.62,tri],['zone',1.30]));
  right(TUNNEL.s1 + 60, post(['wind',1.62,tri],['bura',1.30]));
  // Stara Luka begins at the yellow plate. The other boards count down the magistrala.
  right(AT.gate - 72, post(['oldTown',1.55]), 1.7);
  right(212, post(['d8west',1.6]), 2.6);
  right(TUNNEL.s1 + 152, post(['d8west',1.6]), 2.6);
  left(AT.gate - 120, post(['d8east',1.6]), 2.7);
  right(566, post(['honey',.95]), 2.4);
  right(AT.bay + 70, post(['figs',.95]), 2.2);
  right(330, post(['kmD8-4',.8]), .75);
  right(1180, post(['kmD8-5',.8]), .75);
  // ---------- stretches of old retaining wall at the foot of the rock
  for (let s = 0; s < AT.gate - 26; s += 4) {
    if (!open(s) || !open(s + 4) || noise2(s * 0.017 + 30, 7) < 0.56 || s < AT.corner - 60) continue;
    const r = roadAt(s), m = at(s, r.hw), h = 1.1 + 1.3 * noise2(s * 0.03, 2), c = r.hw;
    const start=m.count,mid=P(s+2,c+1.4), tangent=roadAt(s+2);
    m.setWear(0.7, 2);
    block(m, s, s + 4.02, c + 1.05, c + 1.75, -0.6, h, tone(STONE, 0.72 + rand() * 0.26), MAT.stone);
    block(m, s, s + 4.02, c + 1.0, c + 1.8, h, h + 0.1, tone(STONE, 0.95 + rand() * 0.2), MAT.dressed);
    m.solid(start,'wall',mid[0],mid[1]+h*.5-.25,mid[2],4.02,h+.7,.74,-Math.atan2(tangent.hz,tangent.hx));
  }
  // ---------- what has come down off the face and been pushed aside
  for (let s = 4; s < AT.gate - 26; s += 0.7 + rand() * 2.6) {
    if (!open(s)) continue;
    const side = rand() < 0.86 ? 1 : -1, r = roadAt(s), foot = side * (r.hw + 0.72 + rand() ** 2 * 1.9), high = groundHeight(P(s, side * (r.hw + 4.5))[0], P(s, side * (r.hw + 4.5))[2]) - P(s, foot)[1];
    if (side > 0 ? high < 2.2 || fieldWidth(s)>0 : rand() < 0.5) continue;
    const size = 0.1 + rand() ** 3 * (Math.abs(foot) > r.hw + 1.2 ? 0.75 : 0.28);
    // clear of the paving, which ends above the ditch
    const p = P(s, side * Math.max(Math.abs(foot), r.hw + (side > 0 ? 0.75 : 1) + size * 0.55));
    boulder(at(s, foot), rand, p[0], seat(groundHeight, p[0], p[2], size), p[2], size);
  }
  tunnel(blocks, rand);
  townRoad(blocks, rand, detail, at);
}

/** The bore: shotcrete over rock, a kerb each side, lamps in the roof, and a dressed stone arch at either end. */
function tunnel(blocks, rand) {
  const T = TUNNEL, nx = -T.dz, nz = T.dx, floor = (a) => lerp(T.y0, T.y1, clamp(a / T.length));
  const W = (a, b, h) => [T.x + T.dx * a + nx * b, floor(a) + h, T.z + T.dz * a + nz * b];
  const arch = [];
  for (let i = 0; i <= 2; i++) arch.push([-T.half, -0.4 + ((T.wall + 0.4) * i) / 2]);
  for (let i = 1; i < 14; i++) { const q = Math.PI * (1 - i / 14); arch.push([Math.cos(q) * T.half, T.wall + Math.sin(q) * (T.crown - T.wall)]); }
  for (let i = 2; i >= 0; i--) arch.push([T.half, -0.4 + ((T.wall + 0.4) * i) / 2]);
  const rough = (a, i) => (a < 0.5 || a > T.length - 0.5 ? 0 : (noise2(a * 0.6, i * 0.9) - 0.5) * 0.36);
  const STEP = 1.6;
  for (let a = 0; a < T.length; a += STEP) {
    const b = Math.min(T.length, a + STEP), p = W((a + b) / 2, 0, 0), m = blocks.at(p[0], p[2]);
    m.setWear(0.9, 6);
    const pt = (q, k) => { const [x, y] = arch[k], l = 1 + rough(q, k) / T.half; return W(q, x * l, y > T.wall ? T.wall + (y - T.wall) * l : y); };
    const panel=i=>m.face([pt(b,i),pt(a,i),pt(a,i+1),pt(b,i+1)],tone([.37,.345,.3],.92+noise2(a*.2,i)*.14),MAT.lining);
    for(let i=2;i<arch.length-3;i++)panel(i);
    for (const side of [-1, 1]) {
      const start=m.count,index=side<0?0:arch.length-3;
      panel(index); panel(index+1);
      const mid=W((a+b)/2,side*(T.half+.22),(T.wall-.4)*.5);
      m.solid(start,'lining',...mid,b-a,T.wall+.4,.53,-Math.atan2(T.dz,T.dx));
      // Expose rough rock and the thickness of the bore behind broken panels.
      const bed=m.count;
      const base=W((a+b)/2,side*(T.half+1.94),-.5);
      m.push(base,-Math.atan2(T.dz,T.dx));
      m.box(0,0,0,b-a,4.15,1.58,tone(STONE,.49+noise2(a*.43,side)*.21),MAT.rock);
      m.solid(bed,'rock',0,2.075,0,b-a,4.15,1.58);
      m.pop();
      const x0 = side * (T.half - 0.75), x1 = side * (T.half + 0.3);
      m.face([W(a, x0, 0.2), W(b, x0, 0.2), W(b, x1, 0.2), W(a, x1, 0.2)], [0.36, 0.34, 0.3], MAT.dressed, [[0, 1, 0], [0, 1, 0], [0, 1, 0], [0, 1, 0]]);
      m.face([W(a, x0, -0.4), W(b, x0, -0.4), W(b, x0, 0.2), W(a, x0, 0.2)], Math.round(a / STEP) % 2 ? [0.6, 0.57, 0.5] : [0.04, 0.04, 0.04], MAT.paint);
    }
  }
  for (let a = 4; a < T.length; a += 8) {
    const p = W(a, 0, T.crown - 0.35), m = blocks.at(p[0], p[2]);
    m.push(p, Math.atan2(-T.dz, T.dx));
    m.box(0, 0, 0, 1.5, 0.12, 0.34, [0.7, 0.6, 0.4], MAT.lamp, { bottom: true });
    m.box(0, 0.12, 0, 1.6, 0.16, 0.44, IRON, MAT.metal);
    m.pop();
  }
  // the dressed ends: a wall of squared stone with a ring of long stones round the opening
  for (const [a0, out] of [[0, -1], [T.length, 1]]) {
    const at = (b, h, o) => W(a0 + out * o, b, h), p = at(0, 0, 0), m = blocks.at(p[0], p[2]), H = 9.4, X = 8.6;
    m.setWear(0.7, H);
    const ring = arch.map(([x, y]) => [x * 1.16, y > T.wall ? T.wall + (y - T.wall) * 1.2 : y]);
    // where a line from the middle of the opening meets the edge of the wall
    const brim = ([x, y]) => { if (y <= T.wall) return [Math.sign(x) * X, y]; const k = Math.min(X / Math.max(Math.abs(x), 1e-6), (H - T.wall) / (y - T.wall)); return [x * k, T.wall + (y - T.wall) * k]; };
    for (let i = 0; i < arch.length - 1; i++) {
      const start=m.count;
      const [A, B, C, D] = [arch[i], arch[i + 1], ring[i], ring[i + 1]], E = brim(C), F = brim(D), c = tone(STONE, 0.95 + (i % 2) * 0.22 + rand() * 0.12);
      m.face([at(...A, 2.6), at(...B, 2.6), at(...D, 2.6), at(...C, 2.6)], c, MAT.dressed);
      m.face([at(...A, 0), at(...A, 2.6), at(...B, 2.6), at(...B, 0)], tone(c, 0.85), MAT.dressed);
      m.face([at(...C, 2.5), at(...D, 2.5), at(...F, 2.5), at(...E, 2.5)], tone(STONE, 0.8 + rand() * 0.2), MAT.stone);
      if(i<2 || i>=arch.length-3){
        const mid=at(Math.sign(A[0])*(T.half+X)*.5,(A[1]+B[1])*.5,1.3);
        m.solid(start,'lining',...mid,2.6,Math.abs(A[1]-B[1]),X-T.half,-Math.atan2(T.dz,T.dx));
      }
      if (Math.abs(Math.abs(E[0]) - X) < 0.01 !== Math.abs(Math.abs(F[0]) - X) < 0.01) m.face([at(...E, 2.5), at(...F, 2.5), at(Math.sign(E[0] + F[0]) * X, H, 2.5)], tone(STONE, 0.88), MAT.stone);
    }
    m.face([at(-X - 0.3, H, 2.8), at(X + 0.3, H, 2.8), at(X + 0.3, H + 0.4, 2.8), at(-X - 0.3, H + 0.4, 2.8)], tone(STONE, 1.2), MAT.dressed);
    m.face([at(-X - 0.3, H + 0.4, 2.8), at(X + 0.3, H + 0.4, 2.8), at(X + 0.3, H + 0.4, -3), at(-X - 0.3, H + 0.4, -3)], tone(STONE, 1.1), MAT.dressed, [[0, 1, 0], [0, 1, 0], [0, 1, 0], [0, 1, 0]]);
    for (const side of [-1, 1]) m.face([at(side * X, -1, 2.5), at(side * X, -1, -4), at(side * X, H, -4), at(side * X, H, 2.5)], tone(STONE, 0.8), MAT.stone);
    for (let i = 0; i < 6; i++) { const q = at((rand() - 0.5) * 14, H + 0.5, 2.0); leaves(m, rand, q[0], q[1], q[2], 1.5, 0.9, 1.0, 60, 0.5, rand() < 0.3 ? BLOOMS[0] : GREEN); }
  }
}

/** Kerbs and paving up to the house fronts, washing overhead, and what people leave standing at the side of a street. */
function townRoad(blocks, rand, detail, at) {
  for (let s = AT.gate - 24; s < ROAD_LENGTH - 12; s += 2) {
    const e = s + 2, r = roadAt(s, {}), r1 = roadAt(e, {}), m = at(s, 0), street = s < AT.quay - 14, mole = s > AT.mole - 18;
    m.setWear(0.6, 2);
    for (const side of [-1, 1]) {
      const k = side * r.hw, c = tone(STONE, 1.0 + rand() * 0.35);
      if (!mole) block(m, s + 0.02, e - 0.02, k, k + side * 0.2, -0.3, street ? 0.1 : 0.15, c, MAT.dressed, false);
      if (!street) continue;
      // the apron, level with the kerb, runs in under the walls on either side
      const a = P(s, k + side * 0.18), b = P(e, side * (r1.hw + 0.18)), A = P(s, k + side * 2.4), B = P(e, side * (r1.hw + 2.4));
      a[1] = A[1] = r.y + 0.09; b[1] = B[1] = r1.y + 0.09;
      m.face(side > 0 ? [a, A, B, b] : [A, a, b, B], tone(PAVE, 0.75 + rand() * 0.3), MAT.cobble);
      const low = Math.min(groundHeight(A[0], A[2]), groundHeight(B[0], B[2]));
      if (low < r.y - 0.5) {
        const d = [A[0], low - 0.8, A[2]], D = [B[0], low - 0.8, B[2]];
        m.face(side > 0 ? [A, d, D, B] : [d, A, B, D], tone(STONE, 0.85 + rand() * 0.2), MAT.stone);
        // somewhere to lean, until the first house takes over
        if (s < AT.gate + 26) {
          const start=m.count, mid=P(s+1,side*(r.hw+2.21)), tangent=roadAt(s+1);
          block(m, s, e, side * (r.hw + 2.02), side * (r.hw + 2.4), 0.02, 0.95, tone(STONE, 1.0 + rand() * 0.15), MAT.stone, true);
          m.solid(start,'wall',mid[0],mid[1]+.48,mid[2],2,.96,.38,-Math.atan2(tangent.hz,tangent.hx));
        }
      }
    }
  }
  if (detail < 0.5) return;
  // washing strung across, high enough for a van
  for (let s = AT.gate + 14; s < AT.quay - 24; s += 8 + rand() * 9) {
    if (s > AT.square - 24 && s < AT.squareOut + 6) continue;
    const r = roadAt(s), h = 5.4 + rand() * 3.4, hw = r.hw;
    laundry(at(s), rand, P(s, -hw - 1.2, h), P(s + (rand() - 0.5) * 2, hw + 1.1, h));
  }
  // pots and lemon trees against the walls, and tables where there is room
  for (let s = AT.gate + 4; s < AT.quay - 20; s += 4 + rand() * 5) {
    const side = rand() < 0.5 ? -1 : 1, p = P(s, side * (roadAt(s).hw + 0.42), 0.04), m = at(s, 0);
    if (rand() < 0.62) pot(m, rand, p[0], p[1], p[2], 0.9 + rand() * 0.6);
  }
  for (const [x,z] of [[25,-20],[16,-18.5],[7,-15.5],[-2,-14],[-7,-14.5]]){
    if(offRoad(x,z)<=1.4)continue;
    // Keep the basin and its stone rim clear, including the chairs.
    const X=x===-2?.6:x===-7?-5.1:x, Z=x<0?-19.9:z;
    cafe(blocks.at(X,Z),rand,X,11.94,Z);
  }
  for (const [x, z] of [[29, -17.4], [12, -14.4], [1, -12.6]]) if (offRoad(x, z) > 0.7) lemon(blocks.at(x, z), rand, x, 11.94, z);
  for (let x = -60; x < 84; x += 17 + rand() * 8) if (offRoad(x, 23.4) > 0.9) lemon(blocks.at(x, 23.4), rand, x, 2.68, 23.4);
}

/** A lemon tree in a terracotta tub. */
function lemon(m, rand, x, y, z) {
  const initial=m.count, parts=[];
  m.setWear(0.3, 2);
  m.rod([x, y + 0.5, z], [x + 0.05, y + 1.5, z], 0.09, [0.16, 0.12, 0.07], MAT.wood);
  leaves(m, rand, x, y + 2.0, z, 0.85, 0.75, 0.85, 130, 0.34, GREEN);
  const tub=m.count;
  m.lathe(x,z,[[.34,y],[.46,y+.55],[.5,y+.62],[.42,y+.62]],10,[.46,.2,.1],MAT.dressed);
  parts.push(['cup',tub-initial,m.count-tub]);
  for (let i = 0; i < 26; i++) {
    const start=m.count;
    const a = rand() * 6.28, h = (rand() - 0.5) * 1.1, r = 0.78 * Math.sqrt(Math.max(0.1, 1 - (h / 0.8) ** 2));
    const lx = x + Math.cos(a) * r, lz = z + Math.sin(a) * r, ly = y + 2 + h;
    m.lathe(lx, lz, [[0.005, ly], [0.045, ly + 0.03], [0.045, ly + 0.07], [0.005, ly + 0.11]], 6, [0.82, 0.6, 0.03], MAT.paint);
    parts.push(['fruit',start-initial,m.count-start]);
  }
  m.solid(initial,'lemon',x,y+.97,z,.88,1.94,.88);
  m.solids.at(-1).push(parts);
}
