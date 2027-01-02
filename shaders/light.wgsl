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
/** The ground round a place as light sees it: its colour over some twenty metres, and how much sun falls on it, the slope reckoned in.
    settle() asks once for a pixel or a plant. From then on skyLight() knows what shines up from below and what stands where the sky is shut out. */
var<private> home:vec4f=vec4f(.125,.118,.085,.5);
fn settle(wp:vec3f,lit:f32) {
  let uv=landUV(wp.xz);
  let e=textureSampleLevel(ecoMap,edgeSmp,uv,2.); let f=textureSampleLevel(ecoMap2,edgeSmp,uv,2.);
  let t=textureSampleLevel(landNormal,edgeSmp,uv,3.).xy*2.-1.; let up=sqrt(max(.01,1.-dot(t,t))); let slope=length(t)/up;
  let n1=textureSampleLevel(noiseMap,smp,wp.xz/1730.,0.); let n2=textureSampleLevel(noiseMap,smp,wp.xz/247.,0.);
  let wood=smoothstep(.24,.66,e.z);
  var c=mix(vec3f(.128,.118,.055),vec3f(.066,.084,.030),smoothstep(.2,.8,f.z));
  c=mix(c,vec3f(.070,.056,.037),wood);
  c=mix(c,vec3f(.255,.247,.225),max(karst(n1,n2,vec4f(.5),slope,e.x,wp.y,f.z,wood)*.85,smoothstep(1.1,1.7,slope)));
  c=mix(c,vec3f(.205,.195,.178),smoothstep(.2,.75,textureSampleLevel(roadMap,edgeSmp,uv,1.).x)*.8);
  c=mix(c,vec3f(.70,.74,.80),smoothstep(.35,.6,coldAt(f.x,wp.y)));
  home=vec4f(c,lit*max(0.,dot(vec3f(t.x,up,t.y),solar.sun.xyz))*(1.-.80*smoothstep(.10,.70,e.z)));
}
/** Everything that reaches a surface but the sun itself: the open sky, brighter low down and on the sun's side; the ground below, as bright as
    the sun makes it there; and the slope, crown or crevice that hides a part of the sky and is lit in its turn. */
fn skyLight(n:vec3f,open:f32) -> vec3f {
  let storm=solar.zen.w; let L=solar.sun.xyz; let day=smoothstep(-.05,.35,L.y)*(1.-storm);
  let up=clamp(n.y*.5+.5,0.,1.);
  let dome=mix(up,pow(up,1.48),storm);
  let keyDir=normalize(vec3f(L.x,max(.34,L.y),L.z));
  let overcastKey=mix(1.,.74+.52*clamp(dot(n,keyDir)*.5+.5,0.,1.),storm*.85);
  let side=1.+day*.34*dot(n.xz,L.xz)/max(.25,length(L.xz));
  let free=mix(pow(clamp(open,0.,1.),1.3),.13+.87*open,storm*.8);
  let sky=solar.skyamb.xyz*1.28*dome*side*free*overcastKey;
  let sun=solar.suncol.xyz*home.w*smoothstep(-.02,.10,L.y);
  let earth=home.rgb*(sun+solar.skyamb.xyz*1.1)+solar.gndamb.xyz*.10;
  let below=earth*(1.-up)*(.30+.70*open);
  let round=(home.rgb*(sun*.55+solar.skyamb.xyz*.55)+solar.gndamb.xyz*.06)*(1.-free)*(.35+.65*up);
  return cave*vec3f(.094,.076,.052)*(.75+.35*abs(n.y))+(1.-.97*cave)*(sky+below+round);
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
fn finish(raw:vec3f,wp:vec3f) -> vec4f {
  let colour=max(raw,vec3f(0.));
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
