// What the wheels throw up: road dust, tyre smoke, dry leaves and, against a wall, sparks; and the rubber they leave behind. Each one is born at a moment of
// the drive and lives on by itself, so the cloud behind the car at any film time can be worked out from nothing.
import * as THREE from 'three/webgpu';
import { wgslFn, attribute, varying, texture, sampler, uniform } from 'three/tsl';
import { U } from '../core/uniforms.js';
import { skyLib, shadowLib, tunnelLib, lightInputs, LIGHT_PARAMS } from '../sky/lib.js';
import { clamp, smoothstep, hash } from '../core/math.js';
import { AT, TUNNEL } from '../road/path.js';

// per stream: how many live at once, how many are born each second
const STREAMS = [{ kind: 3, side: -1, count: 240, rate: 30 }, { kind: 3, side: 1, count: 240, rate: 30 }, { kind: 0, side: -1, count: 150, rate: 48 }, { kind: 0, side: 1, count: 150, rate: 48 }, { kind: 1, side: 0, count: 64, rate: 22 }, { kind: 2, side: 0, count: 40, rate: 80 }];

const place = wgslFn(/* wgsl */`
fn place(q: vec2f, at: vec4f, vel: vec4f, kind: vec4f, imprint: vec4f, time: f32, cam: vec3f) -> vec3f {
  let age = time - at.w;
  let life = kind.w;
  if(kind.x>8.5){
    let corner=select(at,vel,q.x>0.);
    let bank=vec3f(-sin(kind.w),0.,cos(kind.w));
    return corner.xyz+bank*(corner.w*q.y);
  }
  if(kind.x>7.5){
    let dx=vel.x*q.x;
    let dz=vel.z*q.y;
    return at.xyz+vec3f(dx,vel.y*dx+vel.w*dz,dz);
  }
  // The two views of a tail flame share one nozzle position and gas volume.
  if(kind.x>5.5){
    let axis=vel.xyz;
    let view=normalize(cam-at.xyz);
    if(kind.x<6.5){
      let side=normalize(cross(axis,view)+vec3f(.00001));
      return at.xyz+vel.w*(axis*3.*(q.y+1.)+side*q.x*1.3);
    }
    let right=normalize(cross(vec3f(0.,1.,0.),view)+vec3f(.00001));
    return at.xyz+vel.w*(axis*2.28+(right*q.x+cross(view,right)*q.y)*2.5);
  }
  if(kind.x>4.5){
    if(kind.y>.5){
      // Three sizes of world volume, with tumbling flakes in a crosswind.
      let box=vec3f(22.,15.,22.)*(.79+.32*floor(3.*at.w));
      let gust=vec3f(.57+at.x*.59,-.71-1.24*at.w,-.42+.39*at.y);
      let swirl=vec3f(.35*sin(time*1.43+at.z*81.),.11*cos(time+at.w*95.),.34*cos(time*1.62+at.y*70.));
      let offset=(fract(at.xyz+(gust*time+swirl-cam)/box)-.5)*box;
      let face=normalize(offset+vec3f(.0001));
      let right=normalize(cross(face,vec3f(0.,1.,.001)));
      let up=cross(right,face);
      let size=.006+.015*at.w+.00068*length(offset);
      return cam+offset+(right*q.y+up*q.x)*size+(gust-vel.xyz)*q.x*.00084;
    }
    // Periodic volume in world space. Each drop keeps falling when the
    // camera turns. Its short exposure follows the relative wind.
    let fall=vec3f(.6*at.z-.30,-5.1-4.8*at.w,.48*at.x-.24);
    let box=vec3f(27.,16.,27.);
    let shift=vec3f(vel.w,0.,kind.w);
    let offset=(fract(at.xyz+(fall*time+shift-cam)/box)-.5)*box;
    let along=fall-vel.xyz;
    let side=normalize(cross(along,offset)+vec3f(1.e-6));
    let width=(.00131+.00043*length(offset))*(.68+.62*at.w);
    let exposure=min(.13/max(1.,length(along)),.0031+.0045*at.w);
    return cam+offset+along*q.x*exposure+side*q.y*width;
  }
  if (kind.x > 3.5) {
    // Each tyre segment shares its two end vertices with the following
    // segment. The two headings follow the tyre's path through the turn.
    let end = q.x > 0.;
    let pt = select(at,vel,end);
    let width = select(imprint.z,kind.x - 4.,end);
    let bank = select(imprint.w,kind.y,end);
    return pt.xyz + vec3f(-sin(pt.w)*width,bank,cos(pt.w)*width)*q.y;
  }
  if (age < 0.0 || age > life || kind.z <= 0.0) { return vec3f(0.0, -900.0, 0.0); }
  // a black line lying on the road, as long as the wheel slid while it was laid
  if (kind.x > 2.5) { let d = normalize(vel.xz); return at.xyz + vec3f(d.x * q.x * vel.w - d.y * q.y * 0.135, 0.0, d.y * q.x * vel.w + d.x * q.y * 0.135); }
  let slow = select(1.7, 0.9, kind.x > 0.5);
  var p = at.xyz + vel.xyz * (1.0 - exp(-age * slow)) / slow;
  let v = normalize(p - cam);
  let right = normalize(cross(v, vec3f(0.0, 1.0, 0.0)));
  let up = cross(right, v);
  if(kind.x < -2.5){
    // Heavier particles follow short ballistic arcs and hit the ground.
    let flight=age;
    let centre=at.xyz+vel.xyz*flight-vec3f(0.,4.905*flight*flight,0.);
    let motion=vel.xyz-vec3f(0.,9.81*flight,0.);
    let major=normalize(motion+vec3f(.0001));
    let minor=normalize(cross(major,v)+vec3f(.0001));
    if(kind.x > -3.5){
      let radius=vel.w*(1.1+.76*sqrt(age));
      let along=normalize(cross(v,minor)+vec3f(.0001));
      return centre+minor*q.x*radius+along*q.y*(radius+.005*min(10.,length(motion)));
    }
    // Keep the lighting frame upright as the clod passes the top of its arc.
    // The projected mass tumbles in the fragment pass.
    let eye=normalize(centre-cam+vec3f(.0001));
    let horizontal=normalize(cross(eye,vec3f(0.,1.,0.))+vec3f(.0001));
    return centre+(horizontal*q.x+cross(horizontal,eye)*q.y)*vel.w*1.28;
  }
  if(kind.x<-.5){
    let spread=vel.w*(.13+1.1*sqrt(age));
    p.y+=.21*age;
    // At speed the puffs of one tyre join into a single curtain along its track.
    let run=length(vel.xz);
    let major=vec3f(vel.x,0.,vel.z)/max(run,.01);
    let long=.15*smoothstep(1.,3.,run)*run;
    return p+right*q.x*spread+up*q.y*spread*.68+major*q.y*long;
  }
  if (kind.x < 0.5) {
    p += vec3f(0.5, 0.28, -0.2) * age;
    // thick smoke boils up off the tyre and swells as it goes
    let thick = smoothstep(0.3, 0.7, kind.z);
    p.y += thick * 0.5 * age;
    let size = vel.w * (0.3 + (1.35 + 0.75 * thick) * sqrt(age));
    let a = kind.y * 6.28 + age * (kind.y - 0.5) * 1.6;
    return p + (right * (q.x * cos(a) - q.y * sin(a)) + up * (q.x * sin(a) + q.y * cos(a))) * size;
  }
  p.y = max(p.y - 4.9 * age * age * select(0.34, 1.0, kind.x > 1.5), at.y + 0.012);
  if (kind.x > 1.5) {
    let dir = normalize(vel.xyz - vec3f(0.0, 9.8 * age, 0.0));
    return p + dir * q.x * 0.10 + normalize(cross(dir, v)) * q.y * 0.006;
  }
  // a leaf turns over and over
  let fly = min(age, 1.6);
  let a = kind.y * 40.0 + fly * (6.0 + kind.y * 9.0);
  let b = kind.y * 17.0 + fly * (5.0 + 8.0 * fract(kind.y * 7.0));
  let e1 = vec3f(cos(a), sin(a) * 0.6, sin(b) * 0.7);
  let e2 = normalize(cross(e1, vec3f(sin(b), 0.8, cos(b))));
  return p + (normalize(e1) * q.x + e2 * q.y * 0.6) * vel.w + vec3f(sin(age * 5.0 + kind.y * 9.0), 0.0, cos(age * 4.0)) * 0.1 * min(age, 1.0);
}
`);

const look = wgslFn(/* wgsl */`
fn look(wp: vec3f, q: vec2f, at: vec4f, kind: vec4f, imprint: vec4f, time: f32, cam: vec3f, nz: texture_2d<f32>, sr: sampler, ${LIGHT_PARAMS}) -> vec4f {
  let age = (time - at.w) / max(.0001,kind.w);
  let V = normalize(wp - cam);
  let mu = max(dot(V, SUN), 0.0);
  if(kind.x>8.5){
    // The eight adjoining strips use the same longitudinal coordinate.
    let u=kind.y+(q.x+1.)*.0625;
    let axis=vec3f(cos(kind.w),0.,sin(kind.w));
    let side=vec3f(-axis.z,0.,axis.x);
    let uv=vec2f(q.y*.66,u*.53-time*.91);
    let n=textureSampleLevel(nz,sr,uv*.42,0.).ag-vec2f(.5);
    let streak=textureSampleLevel(nz,sr,uv*vec2f(1.8,.74)+n*.08,0.).ra;
    let phase=q.y*22.+3.6*n.x+sin(uv.y*18.+streak.y*2.);
    let wave=sin(phase+u*4.)*.46+sin(phase*2.3-uv.y*17.)*.21+.33*sin(phase*.34+u-time*3.);
    let edge=abs(q.y)+u*(n.x*.25+.10*wave);
    let N=normalize(vec3f(0.,1.,0.)+axis*(u*.47+n.x*.43)+side*(n.y*.52+.32*wave));
    let fresnel=pow(1.-clamp(abs(dot(N,V)),0.,1.),3.);
    let foam=smoothstep(.52,.94,streak.y+n.x*.5+.39*wave)*smoothstep(.21,.88,u);
    let sun=pow(max(0.,dot(reflect(V,N),SUN)),68.);
    let light=SKYAMB+SUNCOL*.19*max(0.,dot(N,SUN))+lampLight(wp);
    let tint=mix(vec3f(.021,.13,.135),vec3f(.72,.83,.86),min(1.,.042*streak.x+.80*foam));
    let col=tint*light+SKYAMB*(.023+.45*fresnel)+SUNCOL*.34*sun;
    let front=u+u*(.20*wave+.13*n.y);
    let mask=(1.-smoothstep(.54,1.,edge))*(1.-smoothstep(.43,1.,front));
    return vec4f(aerial(col,cam,wp),kind.z*mask*clamp(.77-.50*u+.43*foam+.21*wave,.08,1.));
  }
  if(kind.x>7.5){
    let noise=textureSampleLevel(nz,sr,wp.xz*.3,0.).rg;
    let r=length(q)+.14*(noise.x-.5);
    let ripple=sin(24.*r-time*8.+kind.y*3.)*kind.w;
    let mask=1.-smoothstep(.64,.985,r+.025*ripple);
    let n=normalize(vec3f(.064*noise.x+.028*ripple,1.,.04*noise.y-.021*ripple));
    let grazing=pow(1.-clamp(-dot(n,V),0.,1.),3.);
    let sun=pow(max(0.,dot(reflect(V,n),SUN)),88.);
    let light=SKYAMB*(.27+.93*grazing)+SUNCOL*sun*.63+lampLight(wp)*.56;
    return vec4f(aerial(light,cam,wp),mask*kind.z*(.53+.12*noise.y));
  }
  // Fizik Araba's side jet and end-on glow in the HDR particle pass.
  if(kind.x>5.5){
    let jet=kind.x<6.5;
    let seed=kind.y*7.31;
    let y=q.y*.5+.5;
    let p=select(q*3.6+vec2f(seed,-time*14.),vec2f(q.x*1.7+seed,y*4.5-time*24.+seed),jet);
    let n=.65*textureSampleLevel(nz,sr,p*.073,0.).r+.35*textureSampleLevel(nz,sr,p*.17,0.).g;
    var body=0.;
    if(jet){
      let edge=(1.-smoothstep(.62,.98,abs(q.x)))*(1.-smoothstep(.8,.99,y));
      let x=q.x+(n-.5)*.7*y;
      let width=mix(.20,.66,smoothstep(0.,.45,y))*(1.-smoothstep(.5,1.,y)*.9);
      body=(1.-smoothstep(width*.25,width,abs(x)))*(1.-smoothstep(.62,1.,y+(n-.5)*.5))*(.75+.5*n)*edge;
    }else{
      let r=length(q);
      let ball=1.-smoothstep(.10,.46,r+(n-.5)*.34);
      body=max(ball*.85,pow(max(1.-r,0.),2.5)*.3);
    }
    body=clamp(body*mix(.8,1.25,kind.z),0.,1.);
    var col=mix(vec3f(.85,.12,.02),vec3f(1.,.48,.06),smoothstep(.08,.40,body));
    col=mix(col,vec3f(1.,.86,.42),smoothstep(.40,.72,body));
    col=mix(col,vec3f(1.,.98,.90),smoothstep(.75,1.,body));
    return vec4f(col*(1.+body*3.),smoothstep(0.,.45,body)*.96);
  }
  let day = daylight(wp);
  if(kind.x>4.5){
    let range=length(wp-cam);
    let shelter=smoothstep(.1,.88,day);
    let light=SKYAMB*1.46+vec3f(.095,.115,.126)+localLight(wp,vec3f(0.,1.,0.))*.32;
    if(kind.y>.5){
      let alpha=(1.-smoothstep(.045,1.,dot(q,q)))*smoothstep(.41,1.39,range)*(1.-smoothstep(7.,13.,range));
      let flake=light+vec3f(.26,.31,.39)*(1.-solar.phase.x);
      return vec4f(flake,alpha*shelter*kind.z*(.43+.38*at.w));
    }
    let alpha=(1.-q.x*q.x)*(1.-abs(q.y))*smoothstep(1.75,3.20,range)*(1.-smoothstep(9.,14.,range));
    let glint=exp(-27.*(q.x-.54)*(q.x-.54)-3.*q.y*q.y);
    let lamps=localLight(wp,normalize(cam-wp));
    let scatter=light*mix(vec3f(1.),SKYAMB/max(.02,SKYAMB.y)*.92,.5)+lamps*(.63+1.05*glint);
    return vec4f(scatter*(.86+.63*glint),alpha*shelter*kind.z*(.076+.19*at.w));
  }
  if(kind.x < -2.5){
    if(kind.x > -3.5){
      // One expanding spray packet holds a mist core and individual beads.
      // The packet's y axis follows instantaneous ballistic velocity.
      // Water starts in fingers, then breaks up as the plume expands.
      let p=q*vec2f(1.,.95);
      let uv=p*vec2f(.43,.14)+vec2f(kind.y*31.,kind.y*11.-age*.07);
      let film=textureSampleLevel(nz,sr,uv,.0).rg;
      let froth=textureSampleLevel(nz,sr,uv*2.31+film*.06,.0).ab;
      let core=max(0.,1.-dot(p,p));
      let crest=smoothstep(.43,.78,.65*film.x+.35*froth.y);
      let spray=smoothstep(.29,.85,age);
      var ripple=core*(.055*core+(.33-.23*spray)*crest+(.09+.12*spray)*froth.x);
      var glint=0.;
      for(var i=0;i<6;i++){
        let seed=kind.y*143.79+f32(i)*17.147;
        let rnd=fract(vec3f(.3251,.8217,.5991)*seed*seed);
        let d=(p-(rnd.xy-.5)*(1.+age*.49))*vec2f(1.,.48+.29*spray);
        let r=.015+.036*rnd.z*rnd.z;
        let bead=dot(d,d)/(r*r);
        ripple+=.41*(1.-smoothstep(.0,1.53,bead));
        let shine=d/r-vec2f(.19,.24);
        glint+=max(0.,1.-dot(shine,shine)*3.8);
      }
      let light=SKYAMB*(.36+.23*crest+.12*glint)+SUNCOL*(.032+mu*.088+glint*.14)*day+lampLight(wp);
      let alpha=min(.64,ripple)*kind.z*(1.-smoothstep(.37,1.,age))*smoothstep(.32,.95,length(wp-cam));
      return vec4f(aerial(light*mix(vec3f(.69,.69,.56),vec3f(.86,.91,.93),.43+crest*.56),cam,wp),alpha);
    }
    let dirt=select(vec3f(.48,.32,.145),vec3f(.105,.051,.021),kind.x < -4.5);
    let seed=fract(kind.y*31.47);
    // Under snow the tread throws packed white lumps, with a little of the soil below.
    let white=smoothstep(.12,.55,snowCover(wp.y))*step(seed,.86);
    let earth=mix(select(dirt,vec3f(.10,.16,.031),kind.x < -5.5),vec3f(.50,.53,.58),white);
    let turn=kind.y*26.+age*(seed-.5)*12.;
    let axis=vec2f(cos(turn),sin(turn));
    let uv=vec2f(dot(q,axis),dot(q,vec2f(-axis.y,axis.x)))*vec2f(1.02+seed*.61,1.08);
    let grain=textureSampleLevel(nz,sr,uv*.14+vec2f(kind.y*2.1,seed*4.3),0.);
    let shape=dot(uv,uv)+dot(grain.ag-vec2f(.5),vec2f(.48,.32));
    let mask=(1.-smoothstep(.52,.81,shape))*(1.-smoothstep(.77,1.,dot(q,q)));
    let horizontal=normalize(cross(V,vec3f(0.,1.,0.))+vec3f(.0001));
    let bumps=q*1.25+(grain.rb-vec2f(.5))*.42;
    let N=normalize(horizontal*bumps.x+cross(horizontal,V)*bumps.y-V*sqrt(max(.018,1.-dot(bumps,bumps))));
    let ambient=SKYAMB*day*(.45+.32*N.y);
    let gloss=pow(max(0.,dot(reflect(V,N),SUN)),21.)*select(.008,.073,kind.x< -4.5 && kind.x> -5.5);
    let lit=earth*(.45+.52*seed+.64*grain.a)*(ambient+SUNCOL*max(0.,dot(N,SUN))*.76+lampLight(wp))+SUNCOL*gloss;
    let alpha=mask*kind.z*(1.-smoothstep(.68,1.,age))*smoothstep(.4,1.1,length(wp-cam));
    return vec4f(aerial(lit,cam,wp),alpha);
  }
  if(kind.x<-.5){
    let cloud=textureSampleLevel(nz,sr,q*.25+vec2f(kind.y*7.,age*.19),0.).ag;
    let edge=1.-smoothstep(.03,.99,length(q)+(cloud.x-.5)*.8);
    let scatter=SKYAMB*1.51 + SUNCOL*.17*day + localLight(wp,vec3f(0.,1.,0.))*.78;
    let amount=kind.z*edge*(.27+cloud.y)*pow(max(0.,1.-age),1.6)*smoothstep(0.,.14,age)*.72*smoothstep(.6,2.1,length(wp-cam));
    return vec4f(mix(scatter,scatter*vec3f(.42,.29,.18),step(kind.x,-1.5)),min(.7,amount));
  }
  if (kind.x > 3.5) {
    let tex=textureSampleLevel(nz,sr,wp.xz*2.1,0.);
    // The tread follows accumulated contact distance, even in a turn.
    // Each strip starts at the phase left by the previous one.
    let stamp=u32(round(kind.w));
    let surfaceId=f32(stamp>>16u);
    let slide=f32((stamp>>14u)&3u);
    let smear=f32((stamp>>8u)&63u)/63.;
    let sandMix=mix(f32((stamp>>4u)&15u),f32(stamp&15u),q.x*.5+.5)/15.;
    let dirtTrack=surfaceId>.5;
    let soil=select(0.,1.-sandMix*.62,dirtTrack);
    let clods=textureSampleLevel(nz,sr,wp.xz*.39,0.);
    let lateral=q.y+.082*(clods.b-.5)*soil+select(0.,.115*(tex.b-.5)*smear,slide==3.);
    let side=abs(lateral);
    let fringe=(tex.a-.5)*(.098+.25*soil)+(clods.a-.5)*.18*soil;
    let edge=1.-smoothstep(.74,1.,side+fringe);
    let shoulder=smoothstep(.61,.86,side);
    let centreGroove=1.-smoothstep(.018,.058,side);
    let channel=1.-smoothstep(.022,.073,abs(side-.41));
    let roll=imprint.x+imprint.y*(q.x*.5+.5);
    let phase=roll+.64*side+.18*sign(lateral)+.23*shoulder+.14*soil*(tex.b-.5);
    let teeth=abs(fract(phase)-.5);
    let cut=(1.-smoothstep(.04,.146,teeth))*smoothstep(.07,.26,side);
    let detail=(1.-smoothstep(9.,26.,length(wp-cam)))*(1.-smear);
    let groove=1.-max(.39*centreGroove,.49*channel)*(1.-.57*smear)-.35*cut*detail;
    var rubber=vec3f(.011,.012,.013);
    if(dirtTrack) {
      let loam=select(vec3f(.098,.061,.031),vec3f(.071,.088,.021),surfaceId==3.);
      let sand=select(vec3f(.37,.235,.115),vec3f(.194,.118,.062),surfaceId==5.);
      let earth=select(loam,vec3f(.079,.044,.022),surfaceId==6.);
      let surface=select(mix(earth,sand,sandMix),mix(vec3f(.28,.33,.40),vec3f(.52,.57,.64),shoulder),surfaceId==9.);
      let ridge=shoulder*(.32+.78*tex.g+.54*clods.b);
      let tread=detail*(.26*cut-.30*(1.-smoothstep(.04,.125,abs(teeth-.19))));
      let churn=select(0.,smear*(tex.b-.6)*.65,slide==2.);
      let broken=soil*(clods.g-.5)*(.49+shoulder);
      rubber=surface*max(.08,.51+1.12*ridge+tread+churn+.31*tex.g+broken);
    }
    let light=SUNCOL*sunAt(wp,1.,smat,smap,sh,wmat,wmap,cmat,cmap)*max(0.,SUN.y)+SKYAMB*day+lampLight(wp);
    let density=select(.68+tex.r*.58,.7+tex.r*.35+soil*(clods.r-.5)*.48,dirtTrack)*select(1.,1.2,slide==1.);
    let thaw=select(1.,smoothstep(.02,.24,snowCover(wp.y)),surfaceId==9.);
    return vec4f(aerial(rubber*light,cam,wp),min(.87,kind.z*edge*groove*density*thaw));
  }
  if (kind.x > 2.5) {
    let edge = smoothstep(1.0, 0.72, abs(q.y)) * (0.75 + 0.5 * textureSampleLevel(nz, sr, wp.xz * 1.9, 0.0).r);
    return vec4f(aerial(vec3f(0.017, 0.016, 0.016) * (SUNCOL * sunAt(wp, 1.0, smat, smap, sh, wmat, wmap, cmat, cmap) * SUN.y + SKYAMB * day + lampLight(wp)), cam, wp), clamp(kind.z * edge * smoothstep(1.0, 0.8, age), 0.0, 0.85));
  }
  if (kind.x > 1.5) { return vec4f(vec3f(9.0, 4.2, 1.1) * (1.0 - age), (1.0 - age) * (1.0 - abs(q.y))); }
  let sun = sunAt(wp, 1.5, smat, smap, sh, wmat, wmap, cmat, cmap);
  if (kind.x > 0.5) {
    if (abs(q.y) > 1.0 - q.x * q.x) { discard; }
    var c = mix(vec3f(0.23, 0.12, 0.035), vec3f(0.14, 0.15, 0.04), fract(kind.y * 13.0));
    if (fract(kind.y * 29.0) < 0.2) { c = vec3f(0.5, 0.05, 0.2); }
    c = c * (SUNCOL * sun * (0.35 + 0.5 * mu) + SKYAMB * day + lampLight(wp));
    return vec4f(aerial(c, cam, wp), smoothstep(1.0, 0.8, age) * smoothstep(1.5, 5.0, length(wp - cam)));
  }
  let r = length(q);
  let n = textureSampleLevel(nz, sr, q * 0.11 + vec2f(kind.y * 7.3, kind.y * 3.1) + age * 0.03, 0.0);
  let fine = textureSampleLevel(nz, sr, q * 0.37 + vec2f(kind.y * 3.9, kind.y * 8.7) - age * 0.05, 0.0);
  var a = smoothstep(1.0, 0.1, r + (n.r - 0.5) * 0.9 + (fine.r - 0.5) * 0.7) * (0.45 + 0.8 * n.g);
  // smoke hangs in curds with gaps between them, not as one even bank
  a *= mix(1.0, 0.35 + 1.1 * smoothstep(0.36, 0.62, fine.g * 0.55 + n.b * 0.45), smoothstep(0.3, 0.6, kind.z));
  a *= kind.z * smoothstep(0.0, 0.05, age) * pow(1.0 - age, 1.6);
  // Fade the perimeter independently of the animated noise. Otherwise a
  // bright curl can expose the straight edge of a billboard from above.
  if(kind.x>.1){
    a *= (1.-smoothstep(.58,.99,r))*smoothstep(-.21,.065,wp.y-at.y);
  }
  // never a wall of fog in front of the lens
  a *= smoothstep(0.6, 3.0, length(wp - cam));
  // burnt rubber is paler than road dust; the light that gets through is strongest where the cloud is thin
  let smoke = smoothstep(0.3, 0.6, kind.z);
  // Over snow and ice the wheels raise powder, not sand.
  let tone = mix(mix(vec3f(0.60, 0.50, 0.38), vec3f(0.74, 0.71, 0.67), smoke), vec3f(.76,.80,.86), smoothstep(.12,.55,snowCover(at.y))) * (1.0 - 0.35 * smoke * smoothstep(0.6, 0.0, r) * (0.5 + n.b));
  // the top and the edge toward the sun are bright, its own shade gathers low down
  let lit = mix(1.0, (0.42 + 0.85 * smoothstep(0.1, 1.9, wp.y - at.y)) * (0.75 + 0.5 * fine.r), smoke);
  if(kind.x>.33&&kind.x<.45){
    // Powder snow: white all through, blue in its own shade.
    let glow=mix(.55,1.,smoothstep(.0,2.6,wp.y-at.y))*(.8+.35*fine.r);
    let snow=vec3f(.74,.79,.86)*(SUNCOL*sun*(.34+.30*pow(mu,4.))+SKYAMB*day*1.25+lampLight(wp)*.7)*glow;
    return vec4f(aerial(snow,cam,wp),clamp(a*1.25,0.,.92));
  }
  let c = tone * (SUNCOL * sun * lit * (0.16 + 0.10 * smoke + 0.75 * pow(mu, 5.0)) + mix(SKYAMB, GNDAMB, 0.4) * day * 1.1 + lampLight(wp) * 0.7);
  return vec4f(aerial(c, cam, wp), clamp(a, 0.0, 0.88));
}
`, [skyLib, shadowLib, tunnelLib]);

export class Dust {
  constructor(deps) {
    // In free driving up to 2048 persistent segments replace the 480 film marks.
    const total = STREAMS.reduce((n, s) => n + s.count, 0)-480+2048+320+6144, g = new THREE.InstancedBufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    g.instanceCount = total;
    const attr = (name) => { const a = new THREE.InstancedBufferAttribute(new Float32Array(total * 4), 4).setUsage(THREE.DynamicDrawUsage); g.setAttribute(name, a); return a; };
    this.at = attr('aAt');
    this.vel = attr('aVel');
    this.kind = attr('aKind');
    this.imprint = attr('aPrint');
    this.born = new Float64Array(total).fill(-1);
    const m = new THREE.NodeMaterial(), nz = texture(deps.noise2D), q = attribute('position', 'vec3').xy, at = attribute('aAt', 'vec4'), vel = attribute('aVel', 'vec4'), kind = attribute('aKind', 'vec4');
    this.time = uniform(0);
    const imprint = attribute('aPrint','vec4');
    const wp = place({ q, at, vel, kind, imprint, time: this.time, cam: U.camPos });
    m.positionNode = wp;
    m.fragmentNode = look({ wp: varying(wp, 'vDustP'), q: varying(q, 'vDustQ'), at: varying(at, 'vDustA'), kind: varying(kind, 'vDustK'), imprint: varying(imprint,'vPrint'), time: this.time, cam: U.camPos, nz, sr: sampler(nz), ...lightInputs(deps) });
    m.side = THREE.DoubleSide;
    m.transparent = true;
    m.depthWrite = false;
    // the picture's distance channel stays what is behind it
    m.blending = THREE.CustomBlending;
    m.blendSrc = THREE.SrcAlphaFactor;
    m.blendDst = THREE.OneMinusSrcAlphaFactor;
    m.blendSrcAlpha = THREE.ZeroFactor;
    m.blendDstAlpha = THREE.OneFactor;
    this.mesh = new THREE.Mesh(g, m);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 8;
  }

  clear() { this.born.fill(-1); this.kind.array.fill(0); this.kind.needsUpdate = true; }

  /** `source(t)`: the car at a moment of the past (see `wheels` below), or null if it was not there. */
  update(t, source) {
    this.time.value = t;
    let base = 0, fresh = false;
    for (const st of STREAMS) {
      const now = Math.floor(t * st.rate);
      for (let i = 0; i < st.count; i++) {
        const n = now - ((((now - i) % st.count) + st.count) % st.count), slot = base + i;
        if (this.born[slot] === n) continue;
        this.born[slot] = n;
        fresh = true;
        this.birth(slot, st, n / st.rate, n, n >= 0 ? source(n / st.rate) : null, st.kind === 3 && n > 0 ? source((n - 1) / st.rate) : null);
      }
      base += st.count;
    }
    if (fresh) for (const a of [this.at, this.vel, this.kind]) a.needsUpdate = true;
  }

  birth(slot, st, t, n, c, was) {
    const r = (k) => hash(n * 1.37 + k * 17.1 + st.side * 5.3 + st.kind * 91);
    if (!c) { this.kind.setXYZW(slot, 0, 0, 0, 1); return; }
    const v = Math.abs(c.v), side = st.side || (r(1) < 0.5 ? -1 : 1), f = [Math.cos(c.yaw), -Math.sin(c.yaw)], x = -1.35, z = side * 0.84;
    const px = c.x + f[0] * x - f[1] * z, pz = c.z + f[1] * x + f[0] * z, tunnel = smoothstep(TUNNEL.s0 - 5, TUNNEL.s0 + 5, c.s) * (1 - smoothstep(TUNNEL.s1 - 5, TUNNEL.s1 + 5, c.s)), town = smoothstep(AT.gate - 30, AT.gate, c.s);
    const go = c.v * 0.16;
    if (st.kind === 3) {
      // from where this wheel was a moment ago to where it is now, so the pieces join up whichever way the car is turning
      if (!was) { this.kind.setXYZW(slot, 3, 0, 0, 1); return; }
      const g = [Math.cos(was.yaw), -Math.sin(was.yaw)], ax = was.x + g[0] * x - g[1] * z, az = was.z + g[1] * x + g[0] * z, gone = Math.hypot(px - ax, pz - az);
      if (gone < 0.02 || gone > 4) { this.kind.setXYZW(slot, 3, 0, 0, 1); return; }
      const dx = (px - ax) / gone, dz = (pz - az) / gone, half = gone / 2;
      const bite = clamp(Math.abs(c.slip) * 4 - 0.5) * smoothstep(2, 6, v) + (c.locked ? 0.8 * smoothstep(2, 8, v) : 0) + clamp(c.brake - 0.85) * 2 * smoothstep(6, 16, v);
      this.at.setXYZW(slot, (px + ax) / 2, (c.y + was.y) / 2 + 0.045, (pz + az) / 2, t);
      this.vel.setXYZW(slot, dx, 0, dz, half + 0.001);
      this.kind.setXYZW(slot, 3, r(6), clamp(bite * 0.8, 0, 0.8) < 0.05 ? 0 : clamp(bite * 0.8, 0, 0.8), st.count / st.rate);
      return;
    }
    if (st.kind === 0) {
      const rim = smoothstep(c.hw - 1.5, c.hw - 0.5, Math.abs(c.u + side * 0.84)) * smoothstep(12, 35, v), slide = clamp(Math.abs(c.slip) * 2.6 - 0.22) * smoothstep(5, 14, v) + (c.locked ? smoothstep(4, 12, v) * 0.6 : 0);
      const thick = clamp((0.05 * smoothstep(18, 55, v) + rim * 0.34) * (1 - 0.6 * town) * (1 - 0.7 * tunnel) + clamp(slide, 0, 1.2) * 0.62 + clamp(c.brake - 0.8) * smoothstep(8, 20, v) * 0.07, 0, 0.8), long = 1.65 + 1.4 * smoothstep(0.3, 0.6, thick);
      this.at.setXYZW(slot, px, c.y + 0.12, pz, t);
      this.vel.setXYZW(slot, f[0] * go * 2 + (r(2) - 0.5) * 2 - f[1] * side * 1.2, 0.2 + r(3) * 0.6, f[1] * go * 2 + (r(4) - 0.5) * 2 + f[0] * side * 1.2, 0.55 + r(5) * 0.45);
      this.kind.setXYZW(slot, 0, r(6), thick * (0.6 + r(7) * 0.6), long);
    } else if (st.kind === 1) {
      const there = r(8) < 0.75 * (1 - tunnel) ? smoothstep(14, 32, v) : 0;
      this.at.setXYZW(slot, px + (r(2) - 0.5) * 1.6, c.y + 0.04, pz + (r(4) - 0.5) * 1.6, t);
      this.vel.setXYZW(slot, f[0] * go * 1.6 + (r(2) - 0.5) * 5, 1.2 + r(3) * 3.2, f[1] * go * 1.6 + (r(4) - 0.5) * 5, 0.035 + r(5) * 0.035);
      this.kind.setXYZW(slot, 1, r(6), there > 0.3 ? 1 : 0, 2.8);
    } else {
      const s = Math.sign(c.u) || 1;
      this.at.setXYZW(slot, c.x + f[0] * 1.6 - f[1] * s * 1.0, c.y + 0.25 + r(3) * 0.3, c.z + f[1] * 1.6 + f[0] * s * 1.0, t);
      this.vel.setXYZW(slot, f[0] * c.v * 0.55 + (r(2) - 0.5) * 5, 1 + r(5) * 3.4, f[1] * c.v * 0.55 + (r(4) - 0.5) * 5, 1);
      this.kind.setXYZW(slot, 2, r(6), (c.scrape || 0) > 0.12 && r(7) < c.scrape * 1.6 ? 1 : 0, 0.35 + r(8) * 0.3);
    }
  }
}

/** The little of the car's state that dust needs. */
export const wheels = (car, hw) => ({ x: car.pos.x, y: car.pos.y, z: car.pos.z, yaw: car.yaw, v: car.v, s: car.s, u: car.u, hw, slip: car.slip, brake: car.brake, scrape: car.scrape || 0, locked: !!car.locked });
