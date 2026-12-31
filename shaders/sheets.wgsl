// Lagrangian part of the water. A strip connects two adjacent launches;
// torn edges and drops keep their launch velocity as the car brakes or turns.
struct Jet { point: vec4f, flow: vec4f, face: vec4f };
struct Slice { a: Jet, b: Jet, phase: vec4f };
@group(1) @binding(0) var<storage,read> sections: array<Slice>;
struct Sheet {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f,
  @location(1) state: vec4f, // across, time aloft, charge, sediment
  @location(2) seed: vec3f,
  @location(3) disk: vec3f,
};
fn sprayRandom(v:vec3f) -> vec3f {
  var p=fract(v*vec3f(.1031,.1030,.0973));
  p+=dot(p,p.yxz+33.33);
  return fract((p.xxy+p.yxx)*p.zyx);
}
@vertex fn vs(@builtin(instance_index) i:u32, @builtin(vertex_index) v:u32) -> Sheet {
  let strip=sections[i];
  let corner=v%6u;
  let f=vec2f(select(0.,1.,corner==1u||corner==2u||corner==4u),select(0.,1.,corner==2u||corner==4u||corner==5u));
  let part=v/6u;
  let chip=part>=28u;
  let bow=strip.phase.z>=4.;
  let key=vec3f(floor(strip.phase.y*120.+.5),strip.phase.z,f32(part));
  let dice=sprayRandom(key);
  let rnd=sprayRandom(key+vec3f(13.,4.,18.));
  let u=select((f32(part)+f.x)/28.,dice.x,chip);
  let at=select(f.y,dice.y,chip);
  let point=mix(strip.a.point,strip.b.point,at);
  let flow=mix(strip.a.flow,strip.b.flow,at);
  let face=mix(strip.a.face,strip.b.face,at);
  let age=max(0.,strip.phase.x-at/120.);
  let birth=strip.phase.y+at/120.;
  let phase=vec2f(birth*1.32,u*.47)+strip.phase.z*vec2f(.324,.191);
  let roll=textureSampleLevel(noiseMap,smp,phase*.113,1.5).xyz-.5;
  let rag=textureSampleLevel(noiseMap,smp,phase*.374,1.).xyz-.5;
  let spray=select(vec3f(0.),rnd-.5,chip);
  let rough=sin(phase.xxx*vec3f(51.,39.,47.)+phase.yyy*vec3f(28.,20.,38.));
  let rise=flow.w*(select(.15+.43*sin(u*2.77+.16),.54-.21*u*u,bow)+.14*roll.x+.068*rag.x+.036*rough.x+spray.x*.56+select(0.,.12,chip));
  let speed=min(32.,flow.z);
  let charge=face.z;
  let fall=4.905*age*age;
  let drag=select(1.68,2.6+2.*dice.z,chip);
  let travel=(1.-exp(-drag*age))/drag;
  let up=rise*travel-fall;
  let spread=select(.17+.21*(1.-u),.034+.41*u,bow)+roll.y*.08+rag.y*.027+spray.y*.34+rough.y*.015;
  let reach=select(.03+.92*u,1.29-.53*u*u,bow)+roll.z*.081+rag.z*.035+spray.z*.42+rough.z*.015;
  let side=face.xy; let heading=flow.xy;
  let initial=select(heading*(u-.5)*.26,side*(u-.5)*strip.phase.w*.94+heading*(.065-.10*u*u),bow);
  let velocity=heading*(speed*reach)+side*(max(speed,flow.w*1.7)*spread);
  let horizontal=point.xz+initial+velocity*travel;
  var wp=vec3f(horizontal.x,point.y+.009+up,horizontal.y);
  let run=clamp(age/(.04+.116*flow.w),0.,1.);
  let dilution=(1.-smoothstep(.092,.31,age))/(1.+.35*travel*flow.w);
  let alpha=charge*smoothstep(-.019,.03,up)*(1.-smoothstep(.34,.88,run))*select(dilution,1.,chip);
  var o:Sheet;
  o.disk=vec3f(0.);
  if(chip){
    let toEye=normalize(frame.eye.xyz-wp+vec3f(1e-5));
    let sideEye=normalize(cross(toEye,vec3f(0.,1.,0.))+vec3f(1e-5));
    let topEye=cross(sideEye,toEye);
    let fly=vec3f(velocity.x,rise,velocity.y)*exp(-drag*age)-vec3f(0.,9.81*age,0.);
    let d=normalize(vec2f(dot(fly,sideEye),dot(fly,topEye))+vec2f(.0001));
    let square=f*2.-1.;
    // A parcel of finely atomised spray loses coherence more rapidly
    // than a dense droplet. Its projected area grows as it disperses.
    let cloud=part>=60u;
    let size=select(.002+.0061*dice.z*dice.z,(.02+.089*dice.z+.17*age)*min(1.,flow.w*.25),cloud)*(.33+.73*charge);
    let offset=d*square.x*(size+min(size*2.8,.00094*length(fly)))+vec2f(-d.y,d.x)*square.y*size;
    wp+=sideEye*offset.x+topEye*offset.y;
    o.disk=vec3f(square,select(1.,2.+rnd.z,cloud));
  }
  o.wp=wp;
  o.pos=frame.vp*vec4f(wp,1.);
  o.state=vec4f(u,run,alpha,face.w);
  o.seed=vec3f(phase,age);
  return o;
}
@fragment fn fs(v:Sheet) -> @location(0) vec4f {
  let uv=v.seed.xy;
  let d2=dot(v.disk.xy,v.disk.xy);
  if(v.state.z<.008 || d2>=1.){discard;}
  let coarse=textureSample(noiseMap,smp,uv*.27);
  let fine=textureSample(noiseMap,smp,uv*1.47+coarse.zw*.086);
  let lace=textureSample(noiseMap,smp,uv*4.21+fine.xy*.073);
  let u=v.state.x; let run=v.state.y; let chip=v.disk.z>.5;
  let fb=textureSample(noiseMap,smp,uv*vec2f(5.82,3.83)+coarse.xy*.41+fine.wz*.18);
  let tissue=coarse.y*.21+fine.x*.33+lace.z*.25+fb.x*.21;
  let thin=max(smoothstep(.028,.21,v.seed.z),smoothstep(.11,.49,run));
  let margin=min(u,1.-u);
  let broken=smoothstep(.25,.50,tissue-thin*.185-(1.-smoothstep(.0,.18,margin))*.19);
  var alpha=select(broken*(.61+.43*fine.y)*(1.-.35*thin)*smoothstep(0.,.11,margin),
                   1.-smoothstep(.28,1.,d2),chip)*v.state.z;
  let cloud=v.disk.z>1.5;
  if(cloud){
    let cell=uv*2.7+v.disk.z;
    let a=textureSample(noiseMap,smp,cell+v.disk.xy*.11+v.seed.z*.07);
    let b=textureSample(noiseMap,smp,cell.yx+v.disk.xy*.48+a.yw*.13-v.seed.z*.16);
    let haze=smoothstep(.29,.69,a.x*.34+b.y*.42+a.z*.24-.23*d2);
    alpha=alpha*haze*.134*(1.-smoothstep(.04,.42,v.seed.z));
  }
  if(alpha<.005){discard;}
  let V=normalize(frame.eye.xyz-v.wp);
  let L=solar.sun.xyz;
  let wave=cross(dpdx(v.wp),dpdy(v.wp));
  let normal=normalize(wave+vec3f(1e-10));
  let noise=(coarse.xzy+fine.zyw+lace.zxy-1.5)*.88;
  let n=normalize(select(normal,-normal,dot(normal,V)<0.)*.37+noise+V*.55);
  let sun=sunlit(v.wp+vec3f(0.,.04,0.),vec3f(0.,1.,0.))*weatherLight(v.wp);
  let spec=pow(clamp(dot(n,normalize(L+V)),0.,1.),140.);
  let aeration=clamp(.10+thin*.23+abs(fine.y-.50)*1.15+lace.w*.18+v.disk.z*.24,0.,1.);
  let base=mix(vec3f(.024,.088,.105),vec3f(.065,.052,.039),v.state.w);
  let air=mix(vec3f(.54,.65,.71),vec3f(.404,.385,.347),v.state.w);
  let foam=mix(base,air,aeration);
  let scatter=.24+.42*abs(dot(n,L))+.65*pow(max(0.,dot(-V,L)),4.);
  let fresnel=.027+.48*pow(1.-clamp(dot(n,V),0.,1.),4.);
  let light=skyLight(n,.95)+solar.suncol.xyz*sun*scatter+localLight(v.wp,n);
  var colour=foam*light+solar.skyamb.xyz*fresnel+solar.suncol.xyz*sun*spec*select(.54,1.9,chip);
  if(cloud){colour=air*(skyLight(vec3f(0.,1.,0.),.92)+solar.suncol.xyz*sun*.5);}
  colour+=solar.skyamb.xyz*pow(1.-abs(dot(n,V)),3.)*.21;
  return vec4f(finish(colour,v.wp).rgb,min(.89,alpha));
}
