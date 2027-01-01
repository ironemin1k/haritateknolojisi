// Sun, sky and distance for surfaces drawn by the native renderer.
// Diffuse occlusion under the player's car. Project in the sprung road
// frame so bridges, banked turns and airborne cars retain their clearance.
fn playerContact(wp:vec3f) -> f32 {
  let hull=frame.floorpan;
  let p=(solar.carInv*vec4f(wp,1.)).xyz;
  if(hull.y<=0. || abs(p.y)>.76 || abs(p.x-hull.x)>hull.y+1.2 || abs(p.z)>hull.z+1.){return 1.;}
  let a=frame.axles;
  let box=max(abs(p.xz-vec2f(hull.x,0.))-hull.yz*vec2f(.74,.63),vec2f(0.));
  let body=exp2(-dot(box,box)*4.8)*(1.-smoothstep(.04,.76,abs(p.y)));
  let nearRear=abs(p.x-a.z)<abs(p.x-a.x);
  let wheel=select(0u,2u,nearRear)+select(0u,1u,p.z>0.);
  let closest=select(a.xy,a.zw,nearRear);
  let tyre=(vec2f(p.x,abs(p.z))-closest)/vec2f(.18,.145);
  let onGround=1.-smoothstep(.035,.27,abs(p.y));
  let shadow=select(exp2(-dot(tyre,tyre))*onGround,0.,(u32(hull.w)&(1u<<wheel))!=0u);
  return (1.-.66*body)*(1.-.83*shadow);
}
fn mountainSun(wp:vec3f) -> f32 {
  let bearing=atan2(solar.sun.x,solar.sun.z);
  let slot=(bearing/2.51327412+.5)*15.;
  let up=asin(clamp(solar.sun.y,-1.,1.))*.63661977;
  let uv=landUV(wp.xz);
  if(any(uv<vec2f(0.))||any(uv>vec2f(1.))||slot<-.6||slot>15.6){return 1.;}
  let s=clamp(slot,0.,14.999);
  let i=i32(floor(s));
  let a=textureSampleLevel(horizonMap,edgeSmp,uv,i/4,0.)[u32(i%4)];
  let b=textureSampleLevel(horizonMap,edgeSmp,uv,(i+1)/4,0.)[u32((i+1)%4)];
  let ridge=mix(a,b,s-f32(i));
  return smoothstep(ridge-.004,ridge+.014,up);
}
/** Light and how much this map has to say. */
fn nearShadow(wp:vec3f,n:vec3f) -> vec2f {
  let sc=frame.nmat*vec4f(wp+n*.06,1.);
  let e=max(abs(sc.x),abs(sc.y));
  if(e>.99||sc.z<=0.||sc.z>=1.){return vec2f(1.,0.);}
  let uv=vec2f(sc.x*.5+.5,.5-sc.y*.5);
  let texel=1.35/vec2f(textureDimensions(nearMap));
  var off=array<vec2f,8>(
    vec2f(-.326,-.406),vec2f(-.840,-.074),vec2f(-.696,.457),vec2f(-.203,.621),
    vec2f(.962,-.195),vec2f(.473,-.480),vec2f(.519,.767),vec2f(.185,-.893));
  var sum=0.;
  for(var i=0;i<8;i++){sum+=textureSampleCompareLevel(nearMap,cmp,uv+off[i]*texel,sc.z-.00035);}
  let s=sum/8.;
  return vec2f(s,smoothstep(.985,.9,e));
}
/** One in the middle of a tunnel: no sky, only the row of lamps under the vault. */
var<private> cave:f32;
fn sunlit(wp:vec3f,n:vec3f) -> f32 {
  if(cave>.98){return 0.;}
  var s=mountainSun(wp);
  if(s<=0.){return 0.;}
  let close=nearShadow(wp,n);
  var wide=1.;
  if(close.y<1.){wide=stillShadow(wp+n*.35,frame.cmat,coastMap,cmp,1.5);}
  s*=mix(wide,close.x,close.y);
  return s*carShadow(wp,frame.wmat,carMap,cmp)*(1.-cave);
}
/** The same for leaves. Ridge and cloud shadows are far wider than a tree and come with it; four taps are enough for foliage. */
fn leafSun(wp:vec3f,n:vec3f,wide:f32) -> f32 {
  if(wide<=0.){return 0.;}
  let sc=frame.nmat*vec4f(wp+n*.06,1.);
  let e=max(abs(sc.x),abs(sc.y));
  var close=vec2f(1.,0.);
  if(e<=.99&&sc.z>0.&&sc.z<1.){
    let uv=vec2f(sc.x*.5+.5,.5-sc.y*.5);
    let texel=1.35/vec2f(textureDimensions(nearMap)); let z=sc.z-.00035;
    close=vec2f(.25*(textureSampleCompareLevel(nearMap,cmp,uv+vec2f(-.42,-.60)*texel,z)+textureSampleCompareLevel(nearMap,cmp,uv+vec2f(-.62,.40)*texel,z)
      +textureSampleCompareLevel(nearMap,cmp,uv+vec2f(.72,-.34)*texel,z)+textureSampleCompareLevel(nearMap,cmp,uv+vec2f(.38,.66)*texel,z)),smoothstep(.985,.9,e));
  }
  var still=1.;
  if(close.y<1.){still=stillShadow(wp+n*.35,frame.cmat,coastMap,cmp,1.5);}
  return wide*mix(still,close.x,close.y);
}
// Single-scattering GGX, height-correlated Smith visibility. The return
// value includes N.L; geometric shadows and the sun colour stay outside.
// alpha is the slope distribution width (perceptual roughness squared).
fn sunFacet(n:vec3f,V:vec3f,H:vec3f,alpha:f32,f0:vec3f) -> vec3f {
  let nl=clamp(dot(n,solar.sun.xyz),0.,1.);
  let nv=clamp(dot(n,V),.015,1.);
  let nh=clamp(dot(n,H),0.,1.);
  let a2=alpha*alpha;
  let r=(nh*a2-nh)*nh+1.;
  let distribution=a2/(3.141593*r*r);
  let visibility=.5/max(.0001,nl*sqrt(nv*nv*(1.-a2)+a2)+nv*sqrt(nl*nl*(1.-a2)+a2));
  let fresnel=f0+(1.-f0)*pow(1.-clamp(dot(V,H),0.,1.),5.);
  return fresnel*(distribution*visibility*nl);
}
fn skyLight(n:vec3f,open:f32) -> vec3f {
  let storm=solar.zen.w;
  let dome=mix(n.y*.5+.5,pow(clamp(n.y*.5+.5,0.,1.),1.48),storm);
  let keyDir=normalize(vec3f(solar.sun.x,max(.34,solar.sun.y),solar.sun.z));
  let overcastKey=mix(1.,.74+.52*clamp(dot(n,keyDir)*.5+.5,0.,1.),storm*.85);
  let occ=mix(.26+.74*open,.13+.87*open,storm*.8);
  return cave*vec3f(.094,.076,.052)*(.75+.35*abs(n.y))+(1.-.97*cave)*mix(solar.gndamb.xyz*1.1,solar.skyamb.xyz*1.28,dome)*occ*overcastKey+(1.-cave)*vec3f(.018,.019,.012)*solar.suncol.xyz*smoothstep(-.05,.35,solar.sun.y);
}
/** Karst limestone: pale grey beds, a few ochre ones, broad weathering. Walls, blocks and gravel share it. */
fn rockToneAt(wp:vec3f,dolomite:f32,a:f32,b:f32) -> vec3f {
  let p=wp.xz;
  let level=wp.y+.055*p.x+.035*p.y+36.*a+9.*b;
  let band=textureSampleLevel(noiseMap,smp,vec2f(level/420.,p.x*.00009+.31),0.);
  let pale=mix(vec3f(.655,.645,.625),vec3f(.70,.685,.65),dolomite);
  let warm=mix(pale,vec3f(.69,.585,.44),smoothstep(.58,.82,band.x)*(.12+.26*dolomite));
  return warm*(.88+.26*band.y)*(1.+.26*b);
}
fn rockTone(wp:vec3f,dolomite:f32) -> vec3f {
  let a=textureSampleLevel(noiseMap,smp,wp.xz/1730.,0.).x-.5;
  let b=textureSampleLevel(noiseMap,smp,wp.xz/247.,0.).x-.5;
  return rockToneAt(wp,dolomite,a,b);
}
fn finish(colour:vec3f,wp:vec3f) -> vec4f {
  let d=distance(frame.eye.xyz,wp);
  // Under the vault there is no haze between the lamps, only a little dust.
  return vec4f(mix(aerial(colour,frame.eye.xyz,wp),colour,cave),2.+log(max(d,1.)));
}
/** Rings of the drops that land on standing water. */
fn drops(p:vec2f,rain:f32,dist:f32) -> vec2f {
  if(rain<.02||dist>22.){return vec2f(0.);}
  var sum=vec2f(0.);
  for(var j=0;j<2;j++){
    let q=select(p*2.6,vec2f(.8*p.x-.6*p.y,.6*p.x+.8*p.y)*3.7+11.,j==1);
    let i=floor(q); let seed=fract(sin(dot(i,vec2f(127.1,311.7))+f32(j)*17.)*vec3f(43758.55,22578.15,19642.35));
    let age=fract(frame.eye.w*(.9+1.4*seed.z)+seed.x*17.);
    let v=fract(q)-(.3+.4*seed.xy);
    let r=length(v); let phase=r-(.105+.154*seed.z)*sqrt(age);
    sum+=v/max(.006,r)*sin(phase*96.)*exp(-abs(phase)*36.)*(1.-age)*(1.-smoothstep(.24,.30,r));
  }
  return sum*rain*(1.-smoothstep(7.,22.,dist));
}
