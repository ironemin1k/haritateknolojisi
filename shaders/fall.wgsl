// Water that leaves the walls: strands, foam and the spray where it lands.
struct W {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f,
  @location(1) t: vec3f,
  @location(2) n: vec2f,
};
@vertex fn vsFall(@location(0) p:vec3f,@location(1) t:vec3f,@location(2) n:vec2f) -> W {
  // The slope behind is drawn coarser with distance: stand a little clear of it.
  let to=frame.eye.xyz-p; let d=length(to);
  var o:W; o.wp=p; o.t=t; o.n=n; o.pos=frame.vp*vec4f(p+to/max(d,1.)*min(d*mix(.012,.03,smoothstep(.4,1.2,t.z)),26.),1.); return o;
}
fn bright(wp:vec3f) -> vec3f {
  return solar.suncol.xyz*sunlit(wp+vec3f(0.,.8,0.),vec3f(0.,1.,0.))*weatherLight(wp)*(.35+.4*clamp(solar.sun.y+.3,0.,1.))+solar.skyamb.xyz*1.15;
}
/** Rain and snowmelt swell the falls. Zero in the film and in dry summers. */
fn spate(y:f32) -> f32 {
  return clamp(weatherAt(frame.eye.xz).y*.85+frame.season.x*.65*smoothstep(300.,900.,y),0.,1.);
}
/** Falls take weeks of frost to close, so they follow the ice of the lakes and not the hour. */
fn icefall(y:f32) -> f32 {return smoothstep(frame.climate.z+110.,frame.climate.z+430.,y);}
/** What a brook mirrors: the trees and slopes beside it, the sky where they leave a gap. */
fn beside(p:vec3f,d:vec3f) -> vec3f {
  var t=1.5; var hit=0.; var wood=0.; var at=p;
  for(var i=0;i<15;i++){
    at=p+d*t; let uv=landUV(at.xz);
    if(any(uv<vec2f(.001))||any(uv>vec2f(.999))){break;}
    let w=textureSampleLevel(ecoMap,edgeSmp,uv,1.).z;
    let over=landHeight(vec2i((at.xz-LAND0)/CELL))+w*15.-at.y;
    if(over>0.){hit=smoothstep(0.,2.5,over);wood=smoothstep(.15,.4,w);break;}
    t=t*1.33+1.4;
  }
  let sky=solar.skyamb.xyz*(.75+.35*clamp(1.-d.y,0.,1.));
  let near=mix(vec3f(.12,.115,.085),vec3f(.030,.044,.018),wood)*(solar.suncol.xyz*.34*clamp(solar.sun.y*1.5,0.,1.)+solar.skyamb.xyz*.8);
  return mix(sky,near,hit);
}
@fragment fn fsFall(v:W) -> @location(0) vec4f {
  let time=frame.eye.w; let across=v.t.x*v.n.y; let s=v.t.y; let steep=smoothstep(.45,1.3,v.t.z);
  let a=textureSampleBias(noiseMap,smp,vec2f(across*.16+s*.004,(s-time*9.)/23.),frame.grain.x);
  let b=textureSampleBias(noiseMap,smp,vec2f(across*.42-s*.006,(s-time*11.5)/11.),frame.grain.x);
  // Quiet water: long swells, riffles over the stones and fine wrinkles, each at its own pace.
  let c=textureSampleBias(noiseMap,smp,vec2f(across*.21+.3,(s-time*1.5)/6.1),frame.grain.x);
  let d=textureSampleBias(noiseMap,smp,vec2f(across*.57+c.y*.12,(s-time*2.1)/2.3),frame.grain.x);
  let e=textureSampleBias(noiseMap,smp,vec2f(across*1.37-d.x*.10,(s-time*2.6)/.83),frame.grain.x);
  let strand=a.x*.6+b.y*.55-.1;
  let q=spate(v.wp.y); let ice=icefall(v.wp.y); let mud=.45*weatherAt(v.wp.xz).y*(1.-ice);
  let edge=1.-smoothstep(.45+.22*q,1.+.06*q,abs(v.t.x)+(b.z-.5)*.5*(1.-.4*q));
  let fall=smoothstep(.28-.13*q,.62-.10*q,strand)*.85+.15;
  let V=normalize(frame.eye.xyz-v.wp);
  let n=normalize(vec3f((d.x-.5)*.55+(e.x-.5)*.5+(c.x-.5)*.3,1.,(d.y-.5)*.55+(e.y-.5)*.5+(c.y-.5)*.3));
  // Broken water never turns into a flat mirror at a glance.
  let F=.02+.62*pow(1.-clamp(dot(n,V),0.,1.),5.);
  var R=reflect(-V,n); R=normalize(vec3f(R.x,max(R.y,.06),R.z));
  let mirror=select(vec3f(0.),beside(v.wp+vec3f(0.,.3,0.),R),steep<.98);
  let race=smoothstep(.10,.55,v.t.z);
  let crest=c.x*.34+d.y*.36+e.z*.30;
  let foam=smoothstep(.0,.13,crest-mix(.66,.50,race)+.055*q)*(.5+.5*smoothstep(.35,.65,e.x));
  let light=bright(v.wp);
  // The bed shows through the shallows; the deeper middle takes the colour of the water, the surface that of the sky.
  let middle=1.-v.t.x*v.t.x;
  let body=mix(mix(.16,.62,middle*smoothstep(.4,1.6,v.n.y)),.93,mud*1.6);
  let glint=pow(max(0.,dot(n,normalize(V+solar.sun.xyz))),220.)*2.2*sunlit(v.wp+vec3f(0.,.3,0.),vec3f(0.,1.,0.));
  let clear=(1.-F)*(1.-body)*(1.-foam*.75);
  let brook=(mix(mix(vec3f(.016,.040,.036),vec3f(.105,.078,.046),mud*1.6)*light*body*(1.-F)+mirror*F+solar.suncol.xyz*glint,vec3f(.74,.80,.82)*light,foam*.75))/max(1.-clear,.02);
  // A spate carries the soil of the slopes down with it.
  let white=mix(vec3f(.80,.86,.90),vec3f(.74,.69,.58),mud)*light*(.62+.5*fall);
  let shore=1.-smoothstep(.86,1.,abs(v.t.x));
  var k=mix(shore*(1.-clear),edge*fall*.95,steep)*(1.-smoothstep(6.,1.,s)*.6)*smoothstep(.1,.7,v.n.y);
  // A brook ends where it meets a lake: past the bank its bed lies under deep water.
  k*=mix(smoothstep(.52,.44,textureSampleLevel(ecoMap2,edgeSmp,landUV(v.wp.xz),0.).w),1.,smoothstep(.15,.6,steep));
  var water=mix(brook,white,steep);
  if(ice>.01){
    // Columns of ice hang where the water ran, blue in their depth. A thread still runs behind them.
    let g=textureSampleLevel(noiseMap,smp,vec2f(across*.19,s/61.),0.);
    let h=textureSampleLevel(noiseMap,smp,vec2f(across*.61+.2,s/17.),0.);
    let o=textureSampleLevel(noiseMap,smp,vec2f(across*.61+.26,s/17.),0.);
    let mass=g.x*.6+h.x*.4; let L=solar.sun.xyz;
    let side=normalize(cross(vec3f(0.,1.,0.),V)+vec3f(1e-4,0.,0.));
    let face=normalize(V+side*(h.x-o.x)*7.+vec3f(0.,.25,0.));
    let lit=solar.suncol.xyz*sunlit(v.wp+vec3f(0.,.8,0.),face)*weatherLight(v.wp);
    let deep=mix(vec3f(.33,.44,.49),vec3f(.68,.74,.78),smoothstep(.34,.60,mass));
    var sheet=deep*(lit*(.30+.55*clamp(dot(face,L),0.,1.))+solar.skyamb.xyz*(.75+.35*mass));
    sheet+=lit*pow(max(0.,dot(face,normalize(L+V))),120.)*1.6+solar.skyamb.xyz*.35*pow(1.-clamp(dot(face,V),0.,1.),4.);
    sheet=mix(sheet,vec3f(.80,.85,.90)*light,smoothstep(.75,.45,v.t.z)*.9);
    let grown=(1.-smoothstep(.62,1.12,abs(v.t.x)+(h.z-.5)*.55))*smoothstep(.24,.40,mass+.16*(1.-abs(v.t.x)));
    let thread=smoothstep(.70,.78,mass)*steep*.4*(1.-smoothstep(.8,1.,ice)*.6);
    water=mix(water,mix(sheet,white,thread),ice); k=mix(k,grown*.97,ice);
  }
  if(k<.01){discard;}
  return vec4f(finish(water,v.wp).rgb,k);
}
struct M {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f,
  @location(1) q: vec2f,
  @location(2) @interpolate(flat) seed: f32,
};
@vertex fn vsMist(@builtin(vertex_index) i:u32,@location(0) p:vec4f) -> M {
  var corner=array<vec2f,6>(vec2f(-1.,-1.),vec2f(1.,-1.),vec2f(-1.,1.),vec2f(-1.,1.),vec2f(1.,-1.),vec2f(1.,1.));
  let q=corner[i]; let seed=fract(p.x*.137+p.z*.071+p.w);
  let life=fract(frame.eye.w*.11+seed*7.);
  if(p.w<0.){                                                            // smoke from a chimney: a plume that leans with the wind and thins out
    let r0=-p.w; let age=fract(frame.eye.w*.028+seed*7.+f32(0)); let to=normalize(frame.eye.xyz-p.xyz); let r=normalize(cross(vec3f(0.,1.,0.),to)); let u=cross(to,r); let c=p.xyz+vec3f(solar.wind.x*age,0.,solar.wind.y*age)*r0*22.*(.35+age)+vec3f(0.,(age*(2.-age))*r0*8.5,0.);
    var o:M; o.wp=c+(r*q.x+u*q.y)*r0*(.55+3.6*age); o.q=q; o.seed=-(seed+age*0.+1.)-floor(age*0.); o.pos=frame.vp*vec4f(o.wp,1.); if(distance(c,frame.eye.xyz)>7000.){o.pos=vec4f(0.,0.,-1.,1.);} o.seed=-(1.+age); return o;
  }
  let to=normalize(frame.eye.xyz-p.xyz); let r=normalize(cross(vec3f(0.,1.,0.),to)); let u=cross(to,r);
  let c=p.xyz+vec3f(solar.wind.x*1.4*life*airAt(p.xz).x,life*3.2,solar.wind.y*1.4*life*airAt(p.xz).x)+to*1.5;
  var o:M; o.wp=c+(r*q.x+u*q.y)*p.w*(.55+.75*life)*(1.+.45*spate(p.y)); o.q=q; o.seed=seed+floor(frame.eye.w*.11+seed*7.)*.37;
  o.pos=frame.vp*vec4f(o.wp,1.); if(distance(c,frame.eye.xyz)>1400.){o.pos=vec4f(0.,0.,-1.,1.);}
  return o;
}
@fragment fn fsMist(v:M) -> @location(0) vec4f {
  if(v.seed<0.){let age=-v.seed-1.; let n=textureSampleBias(noiseMap,smp,v.q*.16+vec2f(age*.7,age*.3),frame.grain.x); let soft=smoothstep(1.,.15,length(v.q)+(n.x-.5)*.9); let k=soft*(.5+.5*n.y)*.42*smoothstep(0.,.06,age)*smoothstep(1.,.35,age); if(k<.004){discard;} return vec4f(finish(mix(vec3f(.50,.49,.47),vec3f(.80,.80,.80),smoothstep(-.6,.6,v.q.y))*bright(v.wp),v.wp).rgb,k);}
  let life=fract(frame.eye.w*.11+fract(v.seed)*7.);
  let n=textureSampleBias(noiseMap,smp,v.q*.13+vec2f(v.seed,v.seed*1.7-frame.eye.w*.03),frame.grain.x);
  let soft=smoothstep(1.,.1,length(v.q)+(n.x-.5)*.7);
  let near=smoothstep(.6,5.,distance(v.wp,frame.eye.xyz));
  let k=soft*(.35+.65*n.y)*.20*near*(1.+.7*spate(v.wp.y))*(1.-.92*icefall(v.wp.y));
  if(k<.004){discard;}
  return vec4f(finish(vec3f(.80,.86,.90)*bright(v.wp),v.wp).rgb,k);
}
