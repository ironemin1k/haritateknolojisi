// The far sky: real cumulus marched once, slowly and well, into a dome. It stands kilometres off, so nothing is
// lost by not re-marching it, and the sea mirrors exactly what is overhead.
import * as THREE from 'three/webgpu';
import { wgslFn, texture, texture3D, sampler, uniform, screenCoordinate, positionWorld } from 'three/tsl';
import { config } from '../config.js';
import { U } from '../core/uniforms.js';
import { makePass, makeTarget } from '../core/gpu.js';
import { skyLib } from './lib.js';

const bakeFn = wgslFn(/* wgsl */`
fn domeBake(p0: vec2f, size: vec2f, take: vec4f, shape: texture_3d<f32>, det: texture_3d<f32>, s: sampler, steps: f32) -> vec4f {
  // take: shift inside the texel, where along a step to start, and this take's share of the whole
  let p = p0 + take.xy;
  let uv = p / size;
  let az = (uv.x - 0.5) * 6.28318530718;
  let el = uv.y * uv.y * 1.57079632679;
  let d = vec3f(sin(az) * cos(el), sin(el), -cos(az) * cos(el));
  let mu = dot(d, SUN);

  // high torn cirrus first, it lies behind everything
  let hi = d * shell(d.y, 8.2);
  let wind = normalize(vec2f(0.82, -0.57));
  let u = dot(hi.xz, wind);
  var v = dot(hi.xz, vec2f(-wind.y, wind.x));
  v += (textureSampleLevel(shape, s, vec3f(u * 0.021, 0.2, v * 0.034), 0.0).a - 0.5) * 1.0 + (textureSampleLevel(det, s, vec3f(u * 0.06, 0.45, v * 0.09), 0.0).a - 0.5) * 0.6;
  let veil = smoothstep(0.5, 0.72, textureSampleLevel(shape, s, vec3f(u * 0.017 + 0.3, 0.83, v * 0.034), 0.0).a);
  let f1 = textureSampleLevel(det, s, vec3f(u * 0.055, 0.31, v * 0.17), 0.0).a;
  let f2 = textureSampleLevel(det, s, vec3f(u * 0.19 + 0.5, 0.67, v * 0.52), 0.0).a;
  // torn into patches, so no strand runs far
  let torn = smoothstep(0.36, 0.66, textureSampleLevel(det, s, vec3f(u * 0.075 + 0.2, 0.12, v * 0.11), 0.0).b);
  // Sheared, translucent wisps remain behind the low weather layer.
  // Bake into the shared radiance/coverage so the sea and road see them.
  let fall=textureSampleLevel(shape,s,vec3f(u*.0074,.13,v*.019+.032*f1),0.).r;
  let striae=textureSampleLevel(det,s,vec3f(.038*u,.39,v*.365+.16*fall),0.).g;
  let streamer=smoothstep(.39,.69,f1*.39+f2*.22+.24*striae+.15*fall);
  let ci=veil*streamer*(.04+.29*torn)*smoothstep(.035,.29,el);
  var ciC = mix(vec3f(0.62, 0.56, 0.6), vec3f(1.5, 1.0, 0.66), pow(mu * 0.5 + 0.5, 2.0));
  ciC += SUNCOL * pow(max(mu, 0.0), 12.0) * 0.18;
  var back = vec4f(ciC * ci, ci);

  // the cumulus, kilometres
  let t0 = shell(d.y, 0.95);
  let t1 = min(shell(d.y, 3.5), 60.0);
  let n = i32(steps);
  let seg = min((t1 - t0) / f32(n), 0.2);
  let stepIn = seg * 0.3;
  let j = fract(take.z + fract(52.9829189 * fract(dot(floor(p0), vec2f(0.06711056, 0.00583715)))));
  let phase0 = mix(hg(mu, 0.72), hg(mu, -0.2), 0.45);
  let phase1 = mix(hg(mu, 0.36), hg(mu, -0.1), 0.45);
  var T = 1.0;
  var col = vec3f(0.0);
  var t = t0 + seg * j;
  var seen = 0.0;
  var seenW = 0.0;
  for (var i = 0; i < n * 4; i++) {
    if (t > t1 || T < 0.015) { break; }
    let q = d * t;
    let dens = cumulus(q, shape, det, s, 1.0);
    if (dens > 0.002) {
      var od = 0.0;
      var st = 0.035;
      var lp = q;
      for (var k = 0; k < 8; k++) {
        lp += SUN * st;
        od += cumulus(lp, shape, det, s, 0.0) * st;
        st *= 1.5;
      }
      od *= 17.0;
      let hf = clamp((alt(q) - 0.95) / 1.6, 0.0, 1.0);
      let sun1 = exp(-od) * phase0 * 5.0 + exp(-od * 0.3) * phase1 * 2.1 + exp(-od * 0.08) * 0.075;
      // open sky above, warm haze-lit air below
      // lumps shade the clefts below them
      let shut = clamp(cumulus(q + vec3f(0.0, 0.07, 0.0) - d * 0.03, shape, det, s, 1.0) * 0.5 + cumulus(q + vec3f(0.0, 0.2, 0.0) - d * 0.07, shape, det, s, 0.0) * 0.6, 0.0, 1.0);
      let amb = mix(vec3f(0.33, 0.275, 0.285), vec3f(0.4, 0.42, 0.52), hf) * (0.5 + 0.5 * hf) * mix(1.5, 0.62, shut);
      let lum = SUNCOL * vec3f(1.1, 0.93, 0.7) * sun1 + amb * 0.95;
      let stepT = exp(-dens * stepIn * 24.0);
      let w = T * (1.0 - stepT);
      col += lum * w;
      seen += t * w;
      seenW += w;
      T *= stepT;
      t += stepIn;
    } else {
      t += seg * 0.9;
    }
  }
  var a = 1.0 - T;
  // air in front of them
  let far = 1.0 - exp(-max(seen / max(seenW, 1e-4) - 2.6, 0.0) * 0.116);
  let hz = atmos(normalize(vec3f(d.x, max(d.y, 0.02), d.z)));
  col = mix(col, hz * a, far);
  var out = vec4f(col + back.rgb * T, a + back.a * T);
  return out * smoothstep(0.002, 0.03, el) * take.w;
}
fn hg(mu: f32, g: f32) -> f32 {
  let g2 = g * g;
  return (1.0 - g2) / (12.5663706 * pow(1.0 + g2 - 2.0 * g * mu, 1.5));
}
const RE = 900.0;
fn shell(dy: f32, h: f32) -> f32 { let b = RE * dy; return -b + sqrt(b * b + 2.0 * RE * h + h * h); }
fn alt(q: vec3f) -> f32 { return length(q + vec3f(0.0, RE, 0.0)) - RE; }
fn cumulus(q: vec3f, shape: texture_3d<f32>, det: texture_3d<f32>, s: sampler, fine: f32) -> f32 {
  let h = alt(q);
  if (h < 0.95 || h > 3.45) { return 0.0; }
  let w1 = textureSampleLevel(shape, s, vec3f(q.x * 0.037 + 0.11, 0.37, q.z * 0.037 + 0.62), 0.0);
  let w2 = textureSampleLevel(shape, s, vec3f(q.x * 0.121 + 0.4, 0.71, q.z * 0.121 + 0.1), 0.0);
  // leave the sky round the sun mostly open, pile the towers up inland
  let dir = normalize(q.xz + vec2f(1e-4, 0.0));
  let sunSide = smoothstep(0.86, 0.99, dot(dir, normalize(SUN.xz)));
  let near = smoothstep(3.0, 6.5, length(q.xz));
  var cov = smoothstep(0.46, 0.66, w1.a * 0.72 + w2.a * 0.3 - sunSide * 0.06) * near * (1.0 - smoothstep(14.0, 24.0, length(q.xz)));
  if (cov <= 0.0) { return 0.0; }
  // bases lie level from afar but hang at uneven heights, frayed along the edge
  let sag = textureSampleLevel(shape, s, vec3f(q.x * 0.29, 0.53, q.z * 0.29), 0.0);
  let hf = (h - 1.0 - (w2.g - 0.5) * 0.34 - (sag.g - 0.5) * 0.3 - (1.0 - cov) * 0.16) / 2.4;
  if (hf < 0.0 || hf > 1.0) { return 0.0; }
  // where the coverage is deep the towers climb
  let top = 0.24 + 0.76 * smoothstep(0.0, 0.6, cov) * smoothstep(0.3, 0.7, w2.g);
  let prof = smoothstep(0.0, 0.06, hf) * sqrt(1.0 - smoothstep(top * 0.5, top, hf));
  let base = textureSampleLevel(shape, s, q * vec3f(0.36, 0.42, 0.36), 0.0);
  var x = base.r * prof - (1.0 - cov) * 0.62 - 0.22;
  if (x <= 0.045) { return 0.0; }
  x = (x - 0.045) * 2.8;
  let e1 = textureSampleLevel(shape, s, q * 1.15, 0.0);
  x -= (1.0 - e1.b) * 0.42;
  if (fine > 0.5 && x > 0.0 && x < 0.9) {
    let e2 = textureSampleLevel(det, s, q * 2.6, 0.0);
    x -= (1.0 - e2.r) * 0.3;
    let e3 = textureSampleLevel(det, s, q * 8.5, 0.0);
    x -= (1.0 - e3.g) * 0.1;
  } else { x -= 0.16; }
  return clamp(x * 2.4, 0.0, 1.0);
}
`, [skyLib]);

const skyFrag = wgslFn(/* wgsl */`
fn skyFrag(wp: vec3f, cam: vec3f, dome: texture_2d<f32>, s: sampler, volume: texture_3d<f32>, vs:sampler, bank:texture_2d<f32>, bs:sampler) -> vec4f {
  let d = normalize(wp - cam);
  let ray=cloudRay(d);
  let c = domeSoft(domeUV(ray), dome, s);
  let sky = vec4f(atmos(d) * (1.0 - cloudShare(c)) + cloudLit(c,d), c.a);
  // Shade the baked cumulus with the *current* sun elevation. A thin
  // backlit fringe runs on the sunward edge of the moving cloud deck.
  let noon=smoothstep(.19,.77,SUN.y);
  let dusk=(1.-noon)*(1.-solar.phase.x);
  let rim=pow(clamp(dot(SUN,d),0.,1.),8.);
  let fringe=4.*c.a*(1.-c.a)*smoothstep(.017,.15,d.y);
  var col=sky.rgb+vec3f(1.,.59,.31)*dusk*rim*fringe*.24;
  let mu = dot(d, SUN);
  // High cirrus behind the cumulus. Shear across the prevailing wind
  // separates the filaments, including in the clear sliver over the sea.
  if(d.y>.012 && c.a<.995 && solar.zen.w<.99){
    let reach=(3920.-cam.y)*inverseSqrt(.048+d.y*d.y);
    let p=cam.xz+d.xz*reach-lowWind()*1.63;
    let drift=vec2f(.83*p.x-.56*p.y,.56*p.x+.83*p.y);
    let veil=textureSampleLevel(volume,vs,vec3f(drift*.000036,.41),0.);
    let feather=vec3f(drift*vec2f(.000057,.000154),.26)+.27*veil.gba;
    let body=textureSampleLevel(volume,vs,feather,0.);
    let thread=textureSampleLevel(volume,vs,feather*vec3f(2.4,4.3,1.)+.09*body.gba,0.);
    let vapor=veil.a*.41+body.r*.31+thread.a*.19+body.g*.09;
    // Ice falls out of it in hairs, combed by the wind aloft. Without them the layer is a pale smear from the zenith to the hills.
    let strand=textureSampleLevel(volume,vs,vec3f(drift*vec2f(.00015,.00068),.61)+.11*body.gba,0.);
    let hair=textureSampleLevel(volume,vs,vec3f(drift*vec2f(.00042,.0027),.17)+.08*strand.gba,0.);
    let density=1.5*smoothstep(.45,.70,vapor)*smoothstep(.40,.72,strand.a*.52+hair.g*.30+hair.a*.18)*smoothstep(.032,.237,d.y)
      *smoothstep(.39,.66,veil.g*.61+body.a*.39);
    let glow=pow(max(mu,0.),7.);
    let ice=mix(vec3f(.77,.836,.964),vec3f(1.14,.644,.358),dusk*(.54+.46*glow));
    let radiant=ice*(.71+.58*glow)+GLOW*(.07+.21*glow);
    col=mix(col,radiant,density*(1.-c.a)*(1.-solar.zen.w)*(1.-solar.phase.x)*(.29+.17*glow));
  }
  // the disc, and the hot air right round it
  col += SUNCOL * (smoothstep(0.99972, 1.0, mu) * 15.0 + pow(max(mu, 0.0), 9000.0) * 9.0 + pow(max(mu, 0.0), 1800.0) * 1.6 + pow(max(mu, 0.0), 260.0) * 0.16) * (1.0 - sky.a)*(1.-solar.phase.x);
  let horizonDip = -sqrt(max(0.0, cam.y) * 1.57e-7) - 0.004;
  if (d.y < horizonDip) { col = mix(col, distantAir(d) * 0.94, clamp((horizonDip - d.y) * 10.0, 0.0, 1.0)); }
  if (solar.phase.x > 0.0 && d.y > 0.0) {
    // Rotate the star field around the celestial pole, independent of the camera.
    let pole=normalize(vec3f(0.,.685,-.728));
    let hour=solar.sun.w*.261799388;
    let skyDir=d*cos(hour)+cross(pole,d)*sin(hour)+pole*dot(d,pole)*(1.-cos(hour));
    let galaxy=pow(max(0.,1.-abs(dot(skyDir,normalize(vec3f(.38,.61,.68))))),10.);
    let nebula=textureSampleLevel(volume,vs,skyDir*.72,0.);
    let dust=textureSampleLevel(volume,vs,skyDir*3.7+nebula.gbr*.24,0.);
    let milky=vec3f(.014,.021,.038)*galaxy*smoothstep(.29,.69,nebula.a*.68+dust.r*.32);
    let grid=skyDir*239.;
    let cell=floor(grid);
    let seed=fract(sin(dot(cell,vec3f(12.2,75.3,41.7)))*34567.);
    let core=fract(grid)-.5;
    let star=smoothstep(.983-.014*galaxy,1.,seed)*exp(-dot(core,core)*26.);
    let colour=mix(vec3f(.61,.78,1.),vec3f(1.,.81,.56),fract(seed*384.));
    let skyFade=smoothstep(.015,.29,d.y)*smoothstep(.71,1.,solar.phase.x)*(1.-sky.a);
    col+=(colour*star*.78+milky)*skyFade;
    let toTown=vec2f(-25.,-40.)-cam.xz;
    let city=exp(-length(toTown)*.0016)*exp(-d.y*7.)*
        (.19+.81*pow(max(0.,dot(normalize(toTown+vec2f(.01)),d.xz)),5.));
    col+=vec3f(.12,.061,.023)*city*solar.phase.x*(.65+sky.a*.64);
    let moonR=length(d-SUN)*67.;
    let disc=1.-smoothstep(.94,1.07,moonR);
    var surface=.0;
    if(disc>0.){
      let rock=textureSampleLevel(volume,vs,(d-SUN)*23.+vec3f(.3,.2,.4),0.);
      let crater=textureSampleLevel(volume,vs,(d-SUN)*105.,0.);
      surface=(.58+.54*rock.a+.19*crater.r)*(.7+.3*sqrt(max(0.,1.-moonR*moonR)));
    }
    let moon=disc*surface*1.85+pow(max(mu,0.),420.)*.105+pow(max(mu,0.),54.)*.022;
    col+=vec3f(.8,.88,1.)*moon*solar.phase.x*(1.-sky.a);
  }
  // Turbulent shelf below the high cloud bake. Use a wind-advected
  // 3D field, including vertical sheets of rain along the leading edge.
  var front=solar.zen.w;
  if(solar.grid.w>.5 && d.y>0.){
    let reach=cam.xz+d.xz*(1800./(1.+5.*d.y));
    let downpour=weatherAt(reach).x;
    let wisps=textureSampleLevel(volume,vs,vec3f((reach-lowWind())*.0017,d.y*.52),0.);
    let veil=downpour*smoothstep(.001,.04,d.y)*(1.-smoothstep(.075,.36,d.y));
    let curtain=mix(solar.hor.xyz,vec3f(.133,.167,.221)*(1.-.9*solar.phase.x),.66);
    col=mix(col,curtain,veil*(.51+.38*wisps.a));
    front=max(front,downpour*.96);
  }
  if(front>.001 && d.y>0.){
    let wind=vec3f(.0018,.00024,-.00094)*solar.wind.w;
    let anchor=cam*.000058-wind;
    let p=anchor+d*(.182/(.17+d.y));
    let body=textureSampleLevel(volume,vs,p,0.);
    let roll=textureSampleLevel(volume,vs,p*2.55+body.gba*.064+wind*.48,0.);
    let billow=textureSampleLevel(volume,vs,p*6.3+roll.gba*.063,0.);
    let rag=textureSampleLevel(volume,vs,p*17.+billow.rgb*.12,0.);
    let edge=textureSampleLevel(volume,vs,p*47.+rag.rgb*.18,0.);
    let f=body.a*.39+roll.r*.30+billow.a*.175+rag.r*.09+edge.g*.045;
    let rim=dot(d,SUN);
    let gap=pow(max(rim,0.),45.)*(1.-solar.weather.x*.91);
    let lid=.066+.076*gap+.22*(.57-f)+.068*(.5-roll.b);
    let cover=smoothstep(lid-.029,lid+.054,d.y+.071*(rag.a-.5)+.016*(edge.g-.5));
    let glow=pow(max(rim,0.),5.);
    let back=textureSampleLevel(volume,vs,p+SUN*.046,0.).a;
    let layers=clamp(.52+(.54-f)*2.38+(body.a-back)*.94+.24*(billow.b-.4),0.,1.);
    let base=mix(vec3f(.016,.028,.067),vec3f(.208,.26,.413),layers*layers);
    let frontLight=vec3f(.238,.176,.24)*exp(-abs(d.y-lid)*14.)*layers;
    let bright=GLOW*(.014+layers*.119)*glow*pow(1.-min(1.,d.y),3.);
    let curtains=textureSampleLevel(volume,vs,anchor+d*vec3f(2.8,.27,2.8)+d.y*.48,0.);
    let veil=smoothstep(.37,.72,curtains.a*.6+roll.a*.4)*(1.-smoothstep(.045,.18,d.y));
    let rainBand=mix(vec3f(.225,.246,.379),vec3f(.415,.364,.459),curtains.g);
    let daylight=1.-.93*solar.phase.x;
    col=mix(col,rainBand*daylight,front*veil*.84*smoothstep(.002,.055,d.y));
    let mist=solar.weather.x*(1.-smoothstep(.08,.34,d.y+rag.r*.058));
    let shelf=mix((base+frontLight)*daylight+bright,solar.hor.xyz,mist*.56);
    let scattering=mix(col,(shelf+col*.025),smoothstep(0.,.7,front)*cover);
    col=mix(col,scattering,smoothstep(0.,.82,front));

    let sheet=stormBank(d,bank,bs,0.);
    let relief=clamp(.96+(roll.b-.5)*.29+(billow.a-.5)*.18+(layers-.45)*.22,.64,1.31);
    col=mix(col,sheet.rgb*relief,sheet.a*(.91+.08*rag.g));
  }

  // A live lower cloud volume between the observer and the high cumulus.
  // Integrate in altitude with a second density tap along the sun vector.
  // World coordinates preserve parallax and connect to the shadow on the land.
  if(d.y>.067){
    let windXZ=lowWind();
    // Limit the maximum path through the layer at grazing incidence.
    // The distant shelf owns the horizon, not a thin projected sheet.
    let pathLength=inverseSqrt(.0676+d.y*d.y);
    let intercept=cam.xz+d.xz*(995.-cam.y)*pathLength;
    let weather=textureSampleLevel(volume,vs,vec3f((intercept-windXZ)*.000091,.42),0.);
    let cover=smoothstep(.29,.69,weather.a*.68+weather.g*.32)*(.69+.31*stratusCover(intercept));
    let visible=smoothstep(.067,.39,d.y);
    if(cover>.025){
      var trans=1.;
      var scattered=vec3f(0.);
      let sunEdge=pow(max(0.,mu),16.);
      let overcast=mix(vec3f(.34,.37,.46),vec3f(.051,.067,.125),front);
      let light=SKYAMB*.31+SUNCOL*(.117+.147*sunEdge)*(1.-.88*front);
      for(var j=0;j<8;j++){
        let f=(f32(j)+.5)*.125;
        let h=740.+510.*f;
        let q=cam.xz+d.xz*(h-cam.y)*pathLength-windXZ;
        let uvw=vec3f(q.x*.00021,f*.143-solar.wind.w*.00179,q.y*.00021);
        let mass=textureSampleLevel(volume,vs,uvw,0.);
        let fine=textureSampleLevel(volume,vs,uvw*3.85+mass.gba*.095+vec3f(0.,.0041*solar.wind.w,0.),0.);
        let erosion=abs(f-.5)*.44+.155*(fine.g-.5);
        // Torn at its rim like the cumulus above. A soft lump of this size hangs over the road like breath on a lens.
        let torn=textureSampleLevel(volume,vs,uvw*12.7+fine.gba*.06,0.);
        let density=smoothstep(mix(.545,.43,front),mix(.665,.675,front),mass.a*.78+mass.r*.22-erosion+.30*(fine.a-.5)+.17*(torn.a-.5)+.036*front);
        let optical=density*cover*(.26+.08*front);
        if(optical>.002){
          let sampleSun=textureSampleLevel(volume,vs,uvw+SUN*.053,0.);
          let shade=clamp(.45+(mass.a-sampleSun.a)*1.65+f*.38+fine.b*.16,0.,1.);
          let radiance=overcast*(.59+.38*shade)*(1.-.92*solar.phase.x)+light*shade;
          scattered+=trans*optical*radiance;
          trans*=1.-optical;
        }
      }
      col=mix(col,col*trans+scattered,visible*(.81+.11*front));
    }
  }
  if(solar.bolt.w>0. && d.y>0.){
    let axis=normalize(solar.bolt.xyz-cam);
    let lobes=textureSampleLevel(volume,vs,d*1.45+vec3f(.5),0.);
    let along=max(0.,dot(axis,d));
    let light=.14+pow(along,6.)*.75+pow(along,48.)*1.8;
    col+=vec3f(.57,.71,1.)*light*(.56+lobes.a)*solar.bolt.w*smoothstep(0.,.085,d.y);
  }
  // Same radiance at the horizon as the end of the aerial integral,
  // tracking the geometric horizon dip up to the highest mountain passes.
  let stormAir=mix(solar.hor.xyz,solar.zen.xyz,smoothstep(horizonDip-.025,.25,d.y)*.78);
  col=mix(col,stormAir,solar.zen.w*.82*(1.-smoothstep(horizonDip+.035,.27,d.y)));
  col=mix(col,solar.hor.xyz,solar.phase.z*(.86-.58*front));
  col=mix(distantAir(d),col,smoothstep(horizonDip-.006,horizonDip+.042,d.y));
  col+=rainbow(d,cam)*smoothstep(horizonDip-.01,horizonDip+.03,d.y);
  return vec4f(col,12.2);
}
// cubic filter in four taps: the dome's texels never show, however long the lens
fn domeSoft(uv: vec2f, dome: texture_2d<f32>, s: sampler) -> vec4f {
  let size = vec2f(textureDimensions(dome));
  let p = uv * size - 0.5;
  let f = fract(p);
  let i = floor(p);
  let w0 = (1.0 - f) * (1.0 - f) * (1.0 - f) / 6.0;
  let w1 = (4.0 - 6.0 * f * f + 3.0 * f * f * f) / 6.0;
  let w3 = f * f * f / 6.0;
  let w2 = 1.0 - w0 - w1 - w3;
  let g0 = w0 + w1;
  let g1 = w2 + w3;
  let a = (i - 0.5 + w1 / g0) / size;
  let b = (i + 1.5 + w3 / g1) / size;
  // averaged as the eye sees it, so a bright rim does not turn into steps
  let c = (domeTame(textureSampleLevel(dome, s, a, 0.0)) * g0.x + domeTame(textureSampleLevel(dome, s, vec2f(b.x, a.y), 0.0)) * g1.x) * g0.y
    + (domeTame(textureSampleLevel(dome, s, vec2f(a.x, b.y), 0.0)) * g0.x + domeTame(textureSampleLevel(dome, s, b, 0.0)) * g1.x) * g1.y;
  return vec4f(c.rgb / max(1.0 - max(c.r, max(c.g, c.b)), 0.02), c.a);
}
fn domeTame(c: vec4f) -> vec4f { return vec4f(c.rgb / (1.0 + max(c.r, max(c.g, c.b))), c.a); }
`, [skyLib]);

export class Sky {
  constructor(renderer, noise, storm) {
    this.renderer = renderer;
    this.noise = noise;
    const [w, h] = config.cloudSize;
    this.rt = makeTarget(w, h, { wrapS: THREE.RepeatWrapping, mips: true, aniso: 2 });
    const mat = new THREE.NodeMaterial();
    mat.side = THREE.BackSide;
    mat.depthWrite = false;
    mat.depthTest = false;
    const dome = texture(this.rt.texture);
    const volume=texture3D(noise.shape),bank=texture(storm);
    mat.fragmentNode = skyFrag({ wp: positionWorld, cam: U.camPos, dome, s: sampler(dome), volume,vs:sampler(volume),bank,bs:sampler(bank) });
    this.mesh = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 24), mat);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = -100;
  }

  get texture() { return this.rt.texture; }

  /** Marched in strips so no single draw runs long enough to trip the driver's watchdog. */
  async bake(onProgress = () => {}) {
    const r = this.renderer;
    const [w, h] = config.cloudSize;
    const shape = texture3D(this.noise.shape), det = texture3D(this.noise.detail);
    const take = uniform(new THREE.Vector4()), takes = config.cloudTakes;
    const pass = () => makePass(bakeFn({ p0: screenCoordinate.xy, size: uniform(new THREE.Vector2(w, h)), take, shape, det, s: sampler(shape), steps: config.cloudSteps }));
    const first = pass(), more = pass();
    more.material.transparent = true;
    more.material.blending = THREE.CustomBlending;
    more.material.blendSrc = more.material.blendDst = more.material.blendSrcAlpha = more.material.blendDstAlpha = THREE.OneFactor;
    const strips = Math.ceil((w * h * config.cloudSteps) / 2.4e7);
    const auto = r.autoClear;
    r.autoClear = false;
    this.rt.scissorTest = true;
    for (let n = 0; n < strips * takes; n++) {
      const i = Math.floor(n / takes), k = n % takes, quad = k ? more : first;
      take.value.set(((k * 0.755 + 0.37) % 1) - 0.5, ((k * 0.57 + 0.5) % 1) - 0.5, k / takes, 1 / takes);
      const y = Math.floor((h * i) / strips);
      this.rt.scissor.set(0, y, w, Math.floor((h * (i + 1)) / strips) - y);
      r.setRenderTarget(this.rt);
      quad.render(r);
      await r.backend.device.queue.onSubmittedWorkDone();
      onProgress((n + 1) / (strips * takes));
    }
    this.rt.scissorTest = false;
    r.autoClear = auto;
    r.setRenderTarget(null);
  }

  update(camera) {
    this.mesh.position.copy(camera.position);
    this.mesh.scale.setScalar(camera.far * 0.6);
  }
}
