// The lattice is addressed in metres. There is no texture-sized period and
// neighbouring mesh sections evaluate the same corners, even at negative x/z.
export const lattice = /* wgsl */`
fn groundHash(cell:vec2i) -> f32 {
  let bits=bitcast<vec2u>(cell);
  var h=(bits.x*0x9e3779b1u) ^ (bits.y*0x85ebca77u) ^ 0x526b912du;
  h=(h^(h>>16u))*0x7feb352du;
  h=(h^(h>>15u))*0x846ca68bu;
  return f32((h^(h>>16u))>>8u)*(1./16777216.);
}
fn groundField(p:vec2f) -> f32 {
  let i=vec2i(floor(p));
  let f=fract(p);
  let v=f*f*(3.-2.*f);
  return mix(mix(groundHash(i),groundHash(i+vec2i(1,0)),v.x),
             mix(groundHash(i+vec2i(0,1)),groundHash(i+vec2i(1,1)),v.x),v.y);
}
`;

// Preserve scan detail at grazing angles. Blend three translated copies
// with a common footprint. Translation leaves tangent-space normals intact.
// Shared vertex weights are continuous across all six adjacent triangles.
export const scans = /* wgsl */`
struct GroundPatch { a:vec2f, b:vec2f, c:vec2f, w:vec3f };
fn scanOffset(p:vec2i)->vec2f{
  return vec2f(groundHash(p),groundHash(p+vec2i(23,171)));
}
fn groundPatch(p:vec2f)->GroundPatch{
  let skew=vec2f(p.x-.57735027*p.y,1.15470054*p.y);
  let i=vec2i(floor(skew));
  let v=fract(skew);
  let upper=v.x+v.y>1.;
  let f=select(v,1.-v,upper);
  let b=vec3f(1.-f.x-f.y,f.x,f.y);
  let w=b*b*(3.-2.*b);
  let origin=i+select(vec2i(0),vec2i(1),upper);
  let side=select(1,-1,upper);
  return GroundPatch(scanOffset(origin),scanOffset(origin+vec2i(side,0)),
                     scanOffset(origin+vec2i(0,side)),w/(w.x+w.y+w.z));
}
fn patchGrad(tex:texture_2d<f32>,sr:sampler,uv:vec2f,t:GroundPatch)->vec4f {
  let dx=dpdx(uv);
  let dy=dpdy(uv);
  return textureSampleGrad(tex,sr,uv+t.a,dx,dy)*t.w.x+
         textureSampleGrad(tex,sr,uv+t.b,dx,dy)*t.w.y+
         textureSampleGrad(tex,sr,uv+t.c,dx,dy)*t.w.z;
}
fn patchLevel(tex:texture_2d<f32>,sr:sampler,uv:vec2f,t:GroundPatch,l:f32)->vec4f {
  return textureSampleLevel(tex,sr,uv+t.a,l)*t.w.x+
         textureSampleLevel(tex,sr,uv+t.b,l)*t.w.y+
         textureSampleLevel(tex,sr,uv+t.c,l)*t.w.z;
}
`;

// Paired with src/surface.h. x = lateral metres, y = route station.
// Separate wheel depressions, the aggregate bed and slow changes in drainage.
// Crossfall carries water towards one verge, gradient drains steep sections.
export const pavement = /* wgsl */`
fn wheelBand(u:f32,s:f32,hw:f32)->f32{
  let f=clamp((hw-3.5)/7.25,0.,1.);
  let a=abs(u);
  let lanes=min(abs(a-mix(1.62,2.825,f)),abs(a-mix(1.62,6.535,f)));
  let line=select(abs(a-hw*.5),lanes,s>=16000.);
  return 1.-smoothstep(.07,.44,abs(line-.78));
}
fn roadBasin(q:vec2f,hw:f32,drain:vec2f,film:f32)->f32{
  let u=q.x;
  let s=q.y;
  let swale=groundField(q*vec2f(.263,.071));
  let twist=groundField(q*vec2f(.54,.39)+vec2f(31.,-27.))-.5;
  let low=groundField(vec2f(u*.83+s*.077+twist*.68,s*.437-u*.19+swale*.42));
  let pits=groundField(vec2f(u*2.52-s*.47,s*1.89+u*.73));
  let bank=clamp(drain.x*u*.32,-.11,.11);
  let runoff=.047*smoothstep(.025,.18,abs(drain.y))+.048*(1.-smoothstep(.06,.74,abs(u)));
  let track=wheelBand(u,s,hw);
  let depth=.28*swale+.55*low+.17*pits+bank-runoff+.075*track+.046*smoothstep(hw-.69,hw,abs(u));
  let coastal=1.-smoothstep(810.,1230.,s);
  let lip=.89-.196*film-.08*coastal;
  return smoothstep(lip-.034,lip+.124,depth)*smoothstep(.24,.79,film);
}
fn roadSnow(q:vec2f,hw:f32,pack:f32)->f32{
  let drift=groundField(q*vec2f(.73,.26)+vec2f(9.,54.));
  let rut=groundField(q*vec2f(.44,.095)+vec2f(44.,1.));
  let lane=wheelBand(q.x+.27*(rut-.5)+.083*(drift-.5),q.y,hw);
  let edge=smoothstep(hw-1.04,hw+.06,abs(q.x));
  return smoothstep(.11,.93,pack*(.64+.48*drift+.31*edge-(.28+.31*rut)*lane));
}
`;

export const impacts = /* wgsl */`
// Keep every ring inside its random cell. A second skewed grid fills gaps
// without cutting a wave at a tile boundary or synchronising the drops.
fn splashAt(p:vec2f,t:f32)->vec2f{
  let i=vec2i(floor(p));
  let jitter=vec2f(groundHash(i),groundHash(i+vec2i(37,61)));
  let seed=groundHash(i+vec2i(211,-75));
  let age=fract(t*(.93+1.49*seed)+jitter.y*17.);
  let v=fract(p)-(.30+.40*jitter);
  let r=length(v);
  let phase=r-(.105+.154*seed)*sqrt(age);
  let wave=sin(phase*102.)*exp(-abs(phase)*37.)*(1.-age)*(1.-smoothstep(.26,.30,r));
  return v/max(.006,r)*wave;
}
fn dropNormal(p:vec2f,t:f32,dist:f32,rain:f32)->vec2f{
  if(rain<.001 || dist>=19.){return vec2f(0.);}
  let rot=vec2f(.8*p.x-.6*p.y,.6*p.x+.8*p.y);
  let a=splashAt(p*2.57,t);
  let b=splashAt(rot*3.71,t*1.19+11.);
  return (a+vec2f(.8*b.x+.6*b.y,.8*b.y-.6*b.x))*rain*(1.-smoothstep(5.,19.,dist));
}
`;
