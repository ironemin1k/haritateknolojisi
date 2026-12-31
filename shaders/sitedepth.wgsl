struct D {
  @builtin(position) pos:vec4f, @location(0) wp:vec3f, @location(1) uv:vec2f,
  @location(2) @interpolate(flat) layer:u32,
};
@vertex fn vsDepth(@location(0) place:vec4f,@location(1) t1:vec2f,@location(3) c:vec4f,
                    @location(4) at:vec4f,@location(5) tex:vec4f) -> D {
  var p=at.xyz+place.xyz*at.w;
  let layer=u32(c.a*255.+.5);
  let uv=tex.xy+vec2f(place.w,t1.x)*tex.z;
  if(tex.w<0.){
    let wave=adriaSwell(at.xz,-tex.w,1.54);
    p=onMooring(p,at.xyz,wave,layer,uv,afloat(wave));
  }
  return D(frame.vp*vec4f(p,1.),p,uv,layer);
}
@fragment fn fsSolid(v:D) -> @location(0) vec4f {
  if(v.layer==36u){discard;} // open wire casts no solid sheet
  let pixel=fwidth(v.uv);
  if(v.layer==15u && railFill(v.uv,pixel)<.5){discard;}
  if(holed(v.wp)){discard;}
  return vec4f(0.);
}
