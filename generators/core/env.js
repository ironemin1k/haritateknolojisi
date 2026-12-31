// Reference sunlight for the film. The interactive scene updates the shared block from C++.
import * as THREE from 'three/webgpu';
const norm = (v) => { const l = Math.hypot(...v); return v.map((x) => x / l); };
export const SUN = norm([-0.875, 0.262, 0.408]);
export const SUN_V = new THREE.Vector3(...SUN);

// 203 aligned vectors, matching SkyLight in src/daylight.h.
export const CONSTANTS = /* wgsl */`
struct SkyLight {
  sun: vec4f, suncol: vec4f, zen: vec4f, hor: vec4f,
  glow: vec4f, skyamb: vec4f, gndamb: vec4f, phase: vec4f,
  carInv: mat4x4f,
  lamps: array<vec4f,12>,
  weather: vec4f, airflow: vec4f,
  strip: array<vec4f,17>, tangent: array<vec4f,17>,
  grid: vec4f, bolt: vec4f, cells: array<vec4f,108>,
  headlights: array<vec4f,5>, axes: array<vec4f,5>,
  chassis: array<vec4f,8>, heading: array<vec4f,8>, winter: vec4f,
  season: vec4f,   // bloom, colour, bare, dormant
  climate: vec4f,  // snow line, degrees at the shore, ice line, flakes at the eye
  wind: vec4f,     // where it blows to, its clock, the clock of the clouds
  front: vec4f,    // a wind on its way: normal and line of the front, how strong it shows
  airs: array<vec4f,2>  // strength, swell, chop, foam: ahead of the front and behind it. 1 is Maestral
};
@group(0) @binding(31) var<uniform> solar: SkyLight;

fn airAt(p:vec2f) -> vec4f {
  return mix(solar.airs[0],solar.airs[1],1.-smoothstep(-55.,55.,dot(p,solar.front.xy)-solar.front.z));
}
/** The gust that runs ahead of a wind coming in. */
fn frontAt(p:vec2f,width:f32) -> f32 {
  let d=(dot(p,solar.front.xy)-solar.front.z)/width;
  return solar.front.w*exp(-d*d);
}
/** Cat's paws: 0 between the gusts, 1 inside one. They run with the wind. */
fn gustAt(p:vec2f) -> f32 {
  let w=solar.wind.xy; let q=vec2f(dot(p,w)-solar.wind.z*11.,dot(p,vec2f(-w.y,w.x)));
  let a=sin(q.x*.019+1.3*sin(q.y*.011))+.7*sin(q.x*.043+q.y*.017+1.7*sin(q.y*.023+q.x*.007));
  return smoothstep(.15,1.35,a+.35*sin(q.y*.061-q.x*.031));
}

// What fell lately, and the white that stays above the snow line. Matches Traffic::cover.
fn snowCover(y:f32) -> f32 {
  return max(solar.winter.y,smoothstep(solar.climate.x-110.,solar.climate.x+170.,y));
}
// Share of standing water that has frozen. Matches Traffic::frost.
fn frostAt(y:f32) -> f32 {
  if(solar.climate.y>9.){return 0.;}
  return 1.-smoothstep(-1.5,.7,solar.climate.y-.0065*max(0.,y));
}
// Grass turns with the rain and the frost. The coast is green from autumn to spring and
// bleached in summer; the high pastures are green in summer and straw in winter.
fn sward(c:vec3f,y:f32) -> vec3f {
  let l=dot(c,vec3f(.3,.59,.11));
  let high=smoothstep(70.,520.,y);
  let lush=max(solar.season.x*mix(.85,.62,high),solar.season.w*(1.-high)*.62);
  let o=mix(c,l*vec3f(.76,1.20,.34),lush*.72);
  return mix(o,l*vec3f(1.40,1.07,.62),clamp(solar.season.w*1.05,0.,1.)*high*.9);
}
// Living green follows the year: fresh in spring, straw once frost has been over it.
// Winters by the sea stay mild and keep their grass.
fn seasonal(c:vec3f,y:f32) -> vec3f {
  let l=dot(c,vec3f(.3,.59,.11));
  let green=clamp((c.g-max(c.r*.93,c.b))/max(c.g,.002)*4.,0.,1.);
  let dead=solar.season.w*mix(.30,1.18,smoothstep(70.,520.,y));
  let o=mix(c,l*vec3f(1.42,1.08,.60),clamp(dead,0.,1.)*.92*green);
  return mix(o,l*vec3f(.84,1.17,.33),.42*green*solar.season.x);
}

fn exposureAt(s:f32)->f32 {
  return 1.-smoothstep(solar.winter.z-7.,solar.winter.z+7.,s)*
    (1.-smoothstep(solar.winter.w-7.,solar.winter.w+7.,s));
}
// Direct contact and a broad ambient lobe in vehicle space. Include
// the height of the receiver to keep viaduct shadows off the river.
fn trafficContact(wp:vec3f) -> f32 {
  var shade=0.;
  for(var i=0;i<8;i++){
    let refPoint=solar.chassis[i];
    if(refPoint.w<=0.){break;}
    let delta=wp-refPoint.xyz;
    if(dot(delta,delta)>19.){continue;}
    let axis=solar.heading[i];
    let side=normalize(vec3f(-axis.z,0.,axis.x));
    let local=abs(vec2f(dot(delta,axis.xyz),dot(delta,side)));
    let height=abs(dot(delta,cross(side,axis.xyz)));
    let halfWidth=select(select(.76,.90,refPoint.w>1.9),.35,refPoint.w<1.);
    let mask=(1.-smoothstep(.19,.78,height))*axis.w/halfWidth;
    let body=max(local-vec2f(refPoint.w*.8,halfWidth*.76),vec2f(0.));
    let wheel=local-vec2f(refPoint.w*.64,select(halfWidth*.83,0.,refPoint.w<1.));
    let soft=exp2(-dot(body,body)*4.8);
    let rubber=exp2(-dot(wheel,wheel)*32.);
    shade=max(shade,mask*max(.86*soft,.98*rubber));
  }
  return 1.-shade;
}

fn weatherAt(p:vec2f) -> vec2f {
  if(solar.grid.w < .5){return solar.weather.xy;}
  let uv=clamp((p-solar.grid.xy)*solar.grid.z,vec2f(0.),vec2f(11.,8.));
  let cell=min(vec2u(uv),vec2u(10,7));
  let f=uv-vec2f(cell);
  let ix=cell.x+12u*cell.y;
  let a=mix(solar.cells[ix].xy,solar.cells[ix+1u].xy,f.x);
  let b=mix(solar.cells[ix+12u].xy,solar.cells[ix+13u].xy,f.x);
  return mix(a,b,f.y);
}

fn cloudColor(rgb: vec3f) -> vec3f {
  let lum = dot(rgb,vec3f(.26,.62,.12));
  let neutral = vec3f(.95,1.01,1.10) * lum * (1.0 + .18*solar.sun.y);
  let dark = vec3f(.013,.026,.060) * (lum / (.42+lum));
  let dry = mix(mix(rgb,neutral,solar.phase.y),dark,solar.phase.x);
  let storm = vec3f(.19,.235,.293) * (lum/(.54+lum)) * (1.-.91*solar.phase.x);
  return mix(dry,storm,solar.weather.x);
}

// Project the light-to-surface segment into the car's local coordinates.
// The width of the penumbra grows as the receiver moves away from the car.
fn lampTransmission(point:vec3f, lamp:vec3f) -> f32 {
  let p=(solar.carInv*vec4f(point,1.)).xyz;
  if(p.y>1.35 || dot(p,p)>196.){return 1.;}
  let ray=(solar.carInv*vec4f(lamp-point,0.)).xyz;
  var occ=0.;
  for(var i=0;i<2;i++){
    let halfSize=select(vec3f(2.22,.39,.98),vec3f(1.28,.39,.84),i==1);
    let centre=select(vec3f(0.,.48,0.),vec3f(-.21,.91,0.),i==1);
    let v=ray/halfSize;
    let q=(p-centre)/halfSize;
    let k=clamp(-dot(q,v)/max(dot(v,v),.001),0.,1.);
    let h=abs(q+v*k);
    let d=length(max(h-vec3f(.60,.32,.48),vec3f(0.)));
    let softness=.09+.52*k;
    occ=max(occ,(1.-smoothstep(.53-softness,.53+softness,d))*smoothstep(.035,.18,k*length(ray)));
  }
  return 1.-.89*occ;
}

fn trafficLight(wp:vec3f, n:vec3f, eye:vec3f, film:f32) -> vec3f {
  var radiance=vec3f(0.);
  for(var i=0; i<5; i++){
    let source=solar.headlights[i];
    if(source.w<=0.){ break; }
    let d=wp-source.xyz;
    let axis=solar.axes[i];
    let ahead=dot(d,axis.xyz);
    if(ahead<.05 || ahead>47.){continue;}
    let side=abs(dot(d.xz,vec2f(-axis.z,axis.x)));
    let y=d.y-ahead*axis.y;
    let width=.48+.23*ahead;
    if(abs(side-axis.w)>=1.25*width || y>=.23+.014*ahead || y<=-1.8-.24*ahead){continue;}
    let cutoff=(1.-smoothstep(-.1,.23+.014*ahead,y))*smoothstep(-1.8-.24*ahead,-.74,y);
    let footprint=1.-smoothstep(.24*width,1.25*width,abs(side-axis.w));
    let flux=source.w*cutoff*footprint*(1.-smoothstep(24.,47.,ahead))/(1.+.004*ahead*ahead);
    let incident=normalize(-d);
    let halfVector=normalize(incident+normalize(eye-wp)+vec3f(0.,.001,0.));
    let glint=pow(max(0.,dot(n,halfVector)),110.)*film*2.4;
    radiance+=vec3f(1.,.924,.78)*flux*(.52+.56*max(0.,dot(n,incident))+glint);
  }
  return radiance;
}

fn localLight(wp: vec3f, normal: vec3f) -> vec3f {
  var col = vec3f(0.0);
  if (solar.phase.w > .001) {
    let p = (solar.carInv * vec4f(wp,1.0)).xyz;
    let x = p.x - 2.05;
    if (x > 0.0 && x < 130.0) {
      let lateral = abs(abs(p.z)-.72);
      let width = .38 + x * .255;
      let upper = 1.0 - smoothstep(.48 + x*.009,1.1 + x*.042,p.y);
      let lower = smoothstep(-1.4-x*.32,.56-x*.19,p.y);
      // No edge anywhere: the pool thins out to the sides and down the road.
      let side = lateral/width;
      let broad = exp(-side*side*.92);
      let center = exp(-side*side*5.2);
      let reach = (1.0-smoothstep(45.0,130.0,x)) * smoothstep(.15,3.6,x);
      col += vec3f(.86,.94,1.0) * (broad*.60+center*.88) * upper * lower * reach *
             solar.phase.w * (1.42/(1.0+.00125*x*x));
    }
    if (p.x < -2.1) {
      let d = vec3f(p.x+2.5,p.y-.35,max(abs(p.z)-.5,0.));
      col += vec3f(.20,.006,.0015)*solar.phase.w*exp(-dot(d,d)*.40)*smoothstep(2.0,3.5,-p.x);
    }
  }
  if (solar.phase.x > .001) {
    for(var i=0;i<12;i++) {
      let lamp=solar.lamps[i];
      if(lamp.w<=0.){break;}
      let d = lamp.xyz - wp;
      let d2 = dot(d,d);
      if(d2 < 196.0 && d.y > -1.1) {
        let lambert = max(0.0,dot(normal,d) * inverseSqrt(d2+.025));
        let mask = (1.0-smoothstep(40.0,196.0,d2))*smoothstep(-1.1,1.5,d.y);
        col += vec3f(1.0,.53,.205) * (29.0/(2.5+d2)) * lamp.w *
               mask * (.2+.8*lambert) * solar.phase.x * lampTransmission(wp,lamp.xyz);
      }
    }
  }
  return col;
}
`;
