// The ground as the shadow maps see it: the very surface that is drawn, a hair deeper.
@vertex fn vsDepth(@builtin(vertex_index) i:u32,p:Patch) -> @builtin(position) vec4f {
  let w=cornerAt(vec2f(f32(i%65u),f32(i/65u)),p);
  if(p.morph.z>.5){return vec4f(0.,0.,-1.,1.);}
  return frame.vp*vec4f(w-vec3f(0.,.04,0.),1.);
}
