// Near geometry. The centre of each root follows the same displaced
// survey triangle as the bank. Preserve the cross section on steep cuts.
@group(1) @binding(0) var rootBark: texture_2d_array<f32>;
@group(1) @binding(1) var rootGrain: texture_2d_array<f32>;
struct V {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f,
  @location(1) normal: vec3f,
  @location(2) uv: vec2f,
  @location(3) @interpolate(flat) layer: f32,
  @location(4) height: f32,
};
@vertex fn vs(@location(0) pin:vec3f,@location(1) offset:vec3f,@location(2) normal:vec3f,
              @location(3) uv:vec2f,@location(4) layer:f32)->V {
  var v:V;
  let foot=vec3f(pin.x,landAt(pin.xz),pin.z);
  let distance_=distance(frame.lodEye.xyz,foot);
  // Every vertex of a branch belongs to the same detail group. Shrink
  // the section as a unit so a fine tip never tears off a large elbow.
  let detail=layer<0. || layer>127.;
  let cover=select(1.-smoothstep(53.,82.,distance_),1.-smoothstep(22.,34.,distance_),detail);
  let h=mix(-.13,pin.y,cover);
  // Keep the wet thread facing the observer even when the lip is
  // seen from the flank. The reprojection anchor stays on the rock.
  var radial=offset;
  if(layer == -1.){
    let to=frame.eye.xz-pin.xz;
    let right=normalize(vec2f(-to.y,to.x)+vec2f(1.e-6,0.));
    radial=vec3f(right.x,0.,right.y)*uv.x*.026;
  }
  v.wp=raised(foot)+vec3f(0.,h,0.)+radial*cover;
  v.pos=frame.vp*vec4f(v.wp,1.);
  v.normal=normal; v.uv=uv; v.layer=select(layer,layer-128.,layer>127.); v.height=pin.y;
  return v;
}
fn bareEdge(p:vec3f) -> bool {
  let uv=landUV(p.xz);
  if(textureSampleLevel(dressMap,edgeSmp,uv,0.).x>.31){return true;}
  if(textureSampleLevel(roadMap,edgeSmp,uv,0.).x>.35){
    let r=roadAt(p.xz,p.y);
    if(r.bore || (r.kind<=5u&&r.off<.38&&abs(r.rise)<1.2)){return true;}
  }
  return false;
}
@fragment fn fsDepth(v:V)->@location(0) vec4f {
  if(v.layer == -1. || bareEdge(v.wp)){discard;}
  return vec4f(0.);
}
@fragment fn fs(v:V)->@location(0) vec4f {
  if(bareEdge(v.wp)){discard;}
  let p=v.wp;
  let W=weatherAt(p.xz);
  let snow=whiteAt(p.y);
  let water=W.y*(1.-snow);
  let V_=normalize(frame.eye.xyz-p);
  let L=solar.sun.xyz;
  if(v.layer == -1.){
    let run=smoothstep(.14,.87,W.x*.78+W.y*.54)*(1.-snow)*(1.-frostAt(p.y))
            *smoothstep(12.,7.,distance(frame.eye.xyz,p));
    if(run<.05){discard;}
    // Water beads up under the lip, then drops with y = g t² / 2.
    let flight=sqrt(2.*(v.normal.x+.035)/9.81);
    let period=mix(1.63,.35,run)*(.78+.61*v.normal.y);
    let phase=fract(frame.eye.w/period+v.normal.y);
    let t=max(0.,(phase-.19)*period/flight);
    let bead=vec2f(v.uv.x*2.76,(v.uv.y-t*t)*(v.normal.x+.035)*78./(1.+t*.74));
    let radius=mix(.24,.85,smoothstep(.0,.19,phase));
    if(t>1. || dot(bead,bead)>radius*radius){discard;}
    let rim=smoothstep(.28,.81,length(bead));
    let glint=1.-smoothstep(.08,.47,length(bead+vec2f(.19,.24)));
    return finish(solar.skyamb.xyz*(.63+rim*1.43+glint*2.42)+solar.suncol.xyz*.19,p);
  }
  var n=normalize(v.normal);
  var albedo=vec3f(0.);
  var ao=.9;
  if(v.layer < -1.5){
    let face=cross(dpdx(p),dpdy(p));
    let facet=normalize(face*sign(dot(face,V_))+n*.00000001);
    n=normalize(facet+.28*n);
    let grain=textureSample(groundMap,smp,p.xz*1.82+p.y*.72,SCREE);
    let tint=mix(vec3f(.54,.49,.395),vec3f(.84,.84,.79),v.uv.x);
    let l=dot(grain.rgb,vec3f(.24,.62,.14));
    albedo=clamp(l,.09,.39)*tint*vec3f(.85,.9,.92);
    ao=.38+.59*smoothstep(.0,.72,v.uv.y);
  }else if(v.layer>.5){
    let layer=i32(v.layer)-1;
    let skin=textureSampleBias(rootBark,smp,v.uv,layer,frame.grain.x).rgb;
    let m=unpackNormal(textureSampleBias(rootGrain,smp,v.uv,layer,frame.grain.x).xy);
    let a=normalize(cross(n,vec3f(.03,.99,.05))+vec3f(.0001));
    n=normalize(n*m.z+.58*(a*m.x+cross(a,n)*m.y));
    let stained=1.-smoothstep(.05,.21,v.height);
    let ridge=textureSample(noiseMap,smp,p.xz/1.27+p.y*.48);
    let grain=textureSampleBias(rootBark,smp,vec2f(p.x*.54-p.z*.92,p.y*.84+p.z*.51),layer,frame.grain.x).rgb;
    // The cylindrical atlas has an end-grain motif in some species.
    // Transport the grain lengthwise along a root instead of across it.
    let grain2=textureSampleBias(rootBark,smp,vec2f(v.uv.x+.283,v.uv.y*.54+.041*ridge.y),layer,frame.grain.x).rgb;
    let bark=mix(mix(skin,grain2,.46),grain,.42);
    let grey=dot(bark,vec3f(.25,.62,.13));
    albedo=mix(bark,vec3f(grey)*vec3f(1.16,1.,.81),.45)*mix(.89,.55,stained)+vec3f(.006,.005,.003);
    let shoulder=smoothstep(.054,.245,v.height);
    let collar=clamp(bark,vec3f(.016),vec3f(.29,.255,.216));
    albedo=mix(albedo,collar*.89,shoulder);
    let damp=1.-smoothstep(.01,.15,v.height);
    let lichen=smoothstep(.52,.75,ridge.y+.14*n.y+.13*water)*damp;
    albedo=mix(albedo,vec3f(.096,.115,.044)*(.44+ridge.x),lichen*.36);
    ao=.5+.44*smoothstep(-.74,.51,n.y);
  }else{
    let slope=cross(dpdx(p),dpdy(p));
    n=normalize(slope*sign(dot(slope,V_))+n*.00000001);
    // The upper surface and each cut face use their own projection.
    // A single inclined UV plane stretched earth into boards on the lip.
    let weight0=n*n;
    let weight=weight0*weight0/max(.001,dot(weight0,weight0));
    let uv=vec2f(.84*p.x-.54*p.z,.54*p.x+.84*p.z);
    let grit=textureSample(groundMap,smp,p.zy/.69,SOIL)*weight.x
            +textureSample(groundMap,smp,uv/.82,SOIL)*weight.y
            +textureSample(groundMap,smp,p.xy/.69,SOIL)*weight.z;
    let m=textureSample(groundNormal,smp,uv/.82,SOIL).xy-.5;
    let moss=textureSample(noiseMap,smp,p.xz/1.7);
    let horizon=v.height+.065*(moss.g-.5)+.076*(grit.a-.5);
    let layer=smoothstep(.11,.178,horizon);
    let gravel=textureSample(groundMap,smp,uv*1.08,SCREE);
    let litter=textureSample(groundMap,smp,uv/1.5,LEAVES);
    let needles=textureSample(groundMap,smp,uv/1.25,NEEDLE);
    let dry=dot(grit.rgb,vec3f(.28,.59,.13));
    let subsoil=mix(vec3f(.87,.79,.69),vec3f(.76,.70,.55),layer)*dry*.41;
    let dirt=mix(subsoil,gravel.rgb*.47,smoothstep(.45,.74,gravel.a+.22*(grit.a-.5))*.84);
    let debris=mix(litter.rgb,needles.rgb,smoothstep(510.,740.,p.y));
    let clots=mix(dirt,debris*.48,smoothstep(.23,.62,moss.x+.32*(litter.a-.5))*smoothstep(.24,.68,n.y));
    albedo=mix(clots,vec3f(.067,.075,.039)*(.41+moss.x),smoothstep(.46,.68,moss.z+.35*(grit.a-.5))*smoothstep(.18,.89,n.y));
    n=normalize(n+vec3f(m.x,0.,m.y)*1.36);
    ao=mix(.41,.94,smoothstep(-.02,.14,horizon));
  }
  let free=mountainSun(p)*weatherLight(p); settle(p,free);
  let sun=leafSun(p,n,free)*carShadow(p,frame.wmat,carMap,cmp);
  let frost=snow*smoothstep(.19,.78,n.y);
  albedo=mix(albedo*(1.-.54*water),vec3f(.72,.75,.79),frost);
  let l=solar.suncol.xyz*sun;
  var c=albedo*(l*max(0.,dot(n,L))+.94*skyLight(n,ao)+localLight(p,n));
  let wet=water*pow(max(0.,dot(n,normalize(L+V_))),62.);
  c+=l*wet*.12;
  return finish(c,p);
}
