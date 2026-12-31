// Each spherical cap is rasterised in the car's own coordinates. Overlap
// adds optical thickness before the glass and paint evaluate their normals.
struct Out {
  @builtin(position) pos: vec4f,
  @location(0) q: vec2f,
  @location(1) height: f32,
  @location(2) region: f32,
};
@vertex fn vs(@location(0) point:vec4f,@location(1) shape:vec4f,@builtin(vertex_index) id:u32) -> Out {
  let q=vec2f(select(-1.,1.,id==1u||id==2u||id==4u),select(-1.,1.,id==2u||id==4u||id==5u));
  let delta=shape.xy*q.x+shape.zw*q.y;
  let uv=point.xy+delta;
  return Out(vec4f(uv*vec2f(2.,-2.)+vec2f(-1.,1.),0.,1.),q,point.z,point.w);
}
@fragment fn fs(i:Out) -> @location(0) f32 {
  let border=array<f32,6>(0.,640.,2048.,2560.,3072.,3584.);
  let region=i32(i.region+.5)%5;
  if(i.pos.y<border[region]||i.pos.y>=border[region+1]){discard;}
  let p=i.q*vec2f(1.,1.+.18*i.q.x);
  if(i.region>4.5){
    let r=i.pos.xy*.223;
    let grain=sin(r.x+r.y*3.)*cos(r.y-r.x*4.)+.52*cos(r.y*5.+r.x*7.);
    let jet=p*vec2f(1.,1.+.31*p.x);
    let edge=dot(jet,jet)+.36*grain+.14*i.q.x;
    let rim=.61+.39*smoothstep(.32,.85,edge);
    return i.height*rim*(1.-smoothstep(.62,1.,edge));
  }
  let d=dot(p,p);
  return i.height*sqrt(max(0.,1.-d))*(1.-smoothstep(.68,1.,d));
}
