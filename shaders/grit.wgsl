// Loose crushed stone on the roads and beside them, each a little body of its own. Which cell holds one is decided by
// gravelAt and strewn in road.wgsl; the ground looks the same ones up to lay their shade.
@group(1) @binding(0) var<storage,read> grit: array<vec4f>;   // place, radius | the seed is the place itself
struct G {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f,
  @location(1) n: vec3f,
  @location(2) @interpolate(flat) tone: vec4f,
  @location(3) up: f32,
};
const KNOT=array<vec3f,12>(vec3f(0.,1.,0.),vec3f(.894,.447,0.),vec3f(.276,.447,.851),vec3f(-.724,.447,.526),vec3f(-.724,.447,-.526),vec3f(.276,.447,-.851),
  vec3f(.724,-.447,.526),vec3f(-.276,-.447,.851),vec3f(-.894,-.447,0.),vec3f(-.276,-.447,-.851),vec3f(.724,-.447,-.526),vec3f(0.,-1.,0.));
const FACE=array<vec3u,20>(vec3u(0,2,1),vec3u(0,3,2),vec3u(0,4,3),vec3u(0,5,4),vec3u(0,1,5),vec3u(1,2,6),vec3u(2,3,7),vec3u(3,4,8),vec3u(4,5,9),vec3u(5,1,10),
  vec3u(6,2,7),vec3u(7,3,8),vec3u(8,4,9),vec3u(9,5,10),vec3u(10,1,6),vec3u(11,6,7),vec3u(11,7,8),vec3u(11,8,9),vec3u(11,9,10),vec3u(11,10,6));
fn knock(k:u32,d:vec4f,turn_:mat3x3f,r:f32) -> vec3f {
  let h=fract(sin(f32(k)*vec3f(12.99,78.23,39.35)+d.xyz*91.7)*4375.85);
  var v=KNOT[k]*(.72+.56*h.x)+(h-.5)*.34;                     // broken in the crusher: no side like another
  v*=vec3f(1.+.45*d.x,.52+.34*d.y,.78+.3*d.z);
  return turn_*v*r;
}
@vertex fn vsGrit(@builtin(instance_index) i:u32,@builtin(vertex_index) v:u32) -> G {
  let s=grit[i]; let d=toss(vec2i(floor(s.xz/GRIT)),317);
  let a=d.w*6.2832; let b=(d.y-.5)*1.1; let ca=cos(a); let sa=sin(a); let cb=cos(b); let sb=sin(b);
  let turn_=mat3x3f(ca,0.,sa, 0.,1.,0., -sa,0.,ca)*mat3x3f(cb,sb,0., -sb,cb,0., 0.,0.,1.);
  let f=FACE[v/3u]; let p=array<vec3f,3>(knock(f.x,d,turn_,s.w),knock(f.y,d,turn_,s.w),knock(f.z,d,turn_,s.w));
  var o:G; let q=p[v%3u]; o.wp=s.xyz+q+vec3f(0.,s.w*.38,0.); o.pos=frame.vp*vec4f(o.wp,1.);
  var n=normalize(cross(p[1]-p[0],p[2]-p[0])); if(dot(n,p[0]+p[1]+p[2])<0.){n=-n;}
  o.n=normalize(n*.55+normalize(q)*.75); o.tone=d;                 // edges worn round: with flat faces they looked like cut glass
  o.up=q.y/s.w; return o;
}
@fragment fn fsGrit(v:G) -> @location(0) vec4f {
  seen=v.wp-frame.eye.xyz; let N=normalize(v.n); skin=N; lane=noRoad();
  let mean=textureSampleLevel(groundMap,smp,v.wp.xz/2.3,TRACK,7.).rgb*STONE; let fine=textureSampleLevel(noiseMap,smp,v.wp.xz*3.1+v.wp.y*2.3,0.);
  let earth=textureSampleLevel(noiseMap,smp,v.wp.xz/247.,0.).z;
  // The face of a stone out of the road's own picture, laid on from the side it looks to.
  let lay=select(select(v.wp.xy,v.wp.zy,abs(N.x)>abs(N.z)),v.wp.xz,abs(N.y)>.6)*.9+v.tone.xy*7.; let face=textureSampleLevel(groundMap,smp,lay,TRACK,clamp(log2(max(length(seen)*.9,1.)),0.,5.)).rgb*STONE;
  var g:Ground; g.c=mix(mix(mean,face,.62),vec3f(dot(mean,vec3f(.33))),.18)*(.58+.95*v.tone.z*v.tone.z+.26*v.tone.y)*(.80+.40*fine.x)*mix(vec3f(1.10,1.,.86),vec3f(1.12,.90,.70),v.tone.x*earth);
  g.c*=mix(.42,1.,smoothstep(-.75,.35,v.up)); g.n=normalize(N+(fine.xyz-.5)*.28); g.h=1.; g.dull=.5;
  return shadeLand(v.wp,vec3f(0.,1.,0.),g,1.);
}
