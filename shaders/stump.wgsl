// One instance per severed trunk. The bark flares below grade to meet
// a hillside. Two caps follow the tear, one stationary and one moving.
struct Stub {
  @builtin(position) pos:vec4f,
  @location(0) wp:vec3f,
  @location(1) n:vec3f,
  @location(2) uv:vec2f,
  @location(3) rest:vec3f,
  @location(4) @interpolate(flat) foot:vec3f,
  @location(5) @interpolate(flat) layer:u32,
  @location(6) @interpolate(flat) section:u32,
  @location(7) @interpolate(flat) scar:vec4f,
};
@vertex fn vsStump(@builtin(vertex_index) j:u32,@builtin(instance_index) i:u32)->Stub {
  let q=poses[i];
  let scar=vec4f(q.plant.w,bitcast<f32>(q.w.y),bitcast<f32>(q.w.z&0xffffff00u),bitcast<f32>(q.w.w));
  let section=j/192u;
  let corner=array<u32,6>(0u,1u,2u,2u,1u,3u)[j%6u];
  let edge=j/6u%32u+(corner&1u);
  let k=f32(edge%32u);
  let a=k*.19634954;
  let dir=vec2f(cos(a),sin(a));
  let rim=ripTip(k,scar);
  let radius=scar.y*(1.06+.046*sin(a*3.+scar.w)+.036*sin(a*7.));
  var r=radius;
  var h=rim;
  var n=vec3f(dir.x,.12,dir.y);
  var uv=vec2f(f32(edge)*.03125,h*.56);
  if(section==0u){
    if(corner>=2u){
      h=-.55; r*=1.28+.11*sin(5.*a+scar.w); uv.y=h*.56;
    }
  }else{
    // A narrow jagged band around a flatter heart avoids the faceted
    // cone produced by joining every torn peak to the pith.
    let upper=section%2u==0u;
    let inner=section==3u||section==4u;
    n=vec3f(-.29*cos(scar.w),1.,-.29*sin(scar.w));
    if(inner || corner>=2u){
      r*=.76;
      h=scar.z+.27*r*cos(a-scar.w)+.12*(rim-scar.z);
    }
    if(inner && corner>=2u){h=scar.z; r=0.;}
    var localDir=dir;
    if(section>=5u){
      // Slivers have a broad embedded foot and taper across the grain.
      let index=f32(j/6u%32u);
      let seed=fract(sin(vec3f(index*7.31,index*14.1,index*3.786)+scar.w*8.2)*274.42);
      let v=select(0.,1.,corner>=2u);
      let angle=index*.19634954+f32(corner&1u)*mix(.107,.026,v)+.047*seed.x*v;
      localDir=vec2f(cos(angle),sin(angle));
      r=scar.y*(.42+.49*seed.x+.077*v);
      let height=mix(-.24,.09+.51*seed.z*seed.z,v);
      h=scar.z+.29*r*cos(angle-scar.w)+select(1.,-1.,upper)*height*min(scar.y,.25);
      n=vec3f(localDir.x,.28,localDir.y);
    }
    uv=localDir*(r/scar.y);
    if(upper){
      h+=.007;
      n=(q.m*vec4f(-n,0.)).xyz;
    }
  }
  let xz=select(dir*r,uv*scar.y,section!=0u);
  let rest=vec3f(xz.x,h,xz.y);
  var wp=q.plant.xyz+rest;
  if(section!=0u && section%2u==0u){wp=(q.m*vec4f(wp,1.)).xyz;}
  var v:Stub;
  v.pos=frame.vp*vec4f(wp,1.);
  v.wp=wp;
  v.n=n; v.uv=uv; v.rest=rest;
  v.foot=q.plant.xyz;
  v.layer=q.w.z&255u;
  v.section=section; v.scar=scar;
  return v;
}
@fragment fn fsStump(v:Stub)->@location(0) vec4f {
  var n=normalize(v.n);
  var c:vec3f;
  if(v.section==0u){
    let base=textureSampleBias(barkMap,smp,v.uv,v.layer,frame.grain.x).rgb;
    let m=unpackNormal(textureSampleBias(barkNormal,smp,v.uv,v.layer,frame.grain.x).xy);
    let skin=barkSkin(v.rest,v.foot,vec4f(.38,v.scar.yzw),v.layer,base,normalize(n+vec3f(-n.z*m.x,m.y,n.x*m.x)),distance(v.wp,frame.eye.xyz));
    c=skin.colour*1.65; n=skin.normal;
  }else{
    let grain=textureSampleBias(noiseMap,smp,v.uv*.67+fract(v.foot.xz*.4),frame.grain.x).xyz;
    let centre=v.uv+vec2f(.053,.089)+.061*(grain.xy-.5);
    let r=length(centre);
    let fibre=textureSampleBias(noiseMap,smp,v.uv*3.6+fract(v.foot.xz*.77),frame.grain.x).xyz;
    let bands=r*137.+2.*sin(12.*r)+2.*(grain.z-.5);
    let lines=cos(bands)*(1.-smoothstep(.6,3.2,fwidth(bands)));
    let angle=atan2(centre.y,centre.x);
    let check=smoothstep(.965,1.,sin(7.*angle+1.6*grain.y))*smoothstep(.28,.81,r);
    c=mix(vec3f(.42,.201,.075),vec3f(.73,.47,.235),smoothstep(.4,.83,r));
    c*=max(.11,.77+.076*lines+.71*(grain.y-.5)+.61*(fibre.y-.5)-.55*check);
    if(v.section>=5u){c*=.95+.57*(grain.z-.5);}
    c=mix(c,vec3f(.089,.042,.019),smoothstep(.9,1.,length(v.uv)+.08*(grain.x-.5)));
    n=normalize(n+.48*(grain-.5));
  }
  let wet=weatherAt(v.wp.xz).y;
  let ao=mix(.58,1.,smoothstep(-.04,.43,v.rest.y));
  let sun=sunlit(v.wp+n*.03,n)*weatherLight(v.wp);
  let light=solar.suncol.xyz*max(0.,dot(n,solar.sun.xyz))*sun*.92+skyLight(n,ao)*ao+localLight(v.wp,n);
  return finish(c*(1.-.36*wet)*light,v.wp);
}
