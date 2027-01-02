@fragment fn fsDepth(v:V) -> @location(0) vec4f {
  if(severed(v)){discard;}
  if(v.info.x<128u && lensLeft(v.wp,v.uv,v.info.y,v.info.x>=64u&&v.tint.w>.5&&v.tint.w<1.5)<.5){discard;}
  if(v.info.x<64u){
    if(v.year.w>1.5){if(twigs(v.uv,v.info.x,v.year.w)<.35){discard;}}
    else if(textureSample(leafMap,smp,v.uv,v.info.x).a<.4){discard;}
  }
  return vec4f(0.);
}
@fragment fn fsImageDepth(v:I) -> @location(0) vec4f {
  // One photograph is enough for a silhouette.
  let j=select(select(0,1,v.w.y>v.w.x),2,v.w.z>max(v.w.x,v.w.y));
  var t=array<vec2f,3>(v.a.xy,v.b.xy,v.c.xy); var tile=array<vec2f,3>(v.f0.xy,v.f0.zw,v.f1);
  let uv=t[j]; let dx=dpdx(uv)*.62/FR; let dy=dpdy(uv)*.62/FR;
  if(inside(uv)*textureSampleGrad(crownMap,edgeSmp,(tile[j]+clamp(uv,vec2f(.002),vec2f(.998)))/FR,i32(v.info.x+.5),dx,dy).a<.42){discard;}
  if(v.year.w>.05&&hash12(floor(v.pos.xy))<v.year.w*.62){discard;}
  return vec4f(0.);
}
