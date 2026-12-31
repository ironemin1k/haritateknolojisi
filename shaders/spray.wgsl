// What wheels throw up, see src/spray.cpp. Two steps. First every piece gets one point of a little picture, on which the ground
// is painted as it looks where the piece was torn out: the very same function that paints the land. Then the pieces themselves
// are drawn in that colour, stones with corners, blades that flutter, clods and mud, and the dust as lit clouds.
struct Bit { at:vec4f, from_:vec4f, going:vec4f, turn:vec4f };
@group(1) @binding(0) var<storage,read> bits: array<Bit>;
const SWATCH=64u;
@vertex fn vsSwatch(@builtin(vertex_index) i:u32) -> @builtin(position) vec4f {return vec4f(f32(i&1u)*4.-1.,f32(i>>1u)*4.-1.,.5,1.);}
@fragment fn fsSwatch(@builtin(position) pos:vec4f) -> @location(0) vec4f {
  let i=u32(pos.y)*SWATCH+u32(pos.x); if(i>=arrayLength(&bits)||bits[i].at.w<=0.){discard;}
  let p=bits[i].from_.xyz; seen=vec3f(0.); skin=vec3f(0.,1.,0.); swatch=.035;
  let uv=landUV(p.xz); let t=textureSampleLevel(landNormal,edgeSmp,uv,0.).xy*2.-1.; let N=normalize(vec3f(t.x,sqrt(max(.004,1.-dot(t,t))),t.y));
  let eco=textureSampleLevel(ecoMap,edgeSmp,uv,0.); let eco2=textureSampleLevel(ecoMap2,edgeSmp,uv,0.);
  lane=roadAt(p.xz,p.y); var worn=0.; if(lane.kind<9u){worn=wornBy(lane,p.xz);}
  let g=mountain(vec3f(p.x,landAt(p.xz),p.z),N,eco,eco2,worn,32.);
  return vec4f(clamp(g.c,vec3f(0.),vec3f(2.)),clamp(g.wet+g.pool,0.,1.));
}
