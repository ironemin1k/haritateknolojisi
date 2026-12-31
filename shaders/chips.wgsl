// The parts of what gives way (src/lom.cpp): boards, stones, barrels, straw, cloth, each a unit shape stretched to size.
struct Chip { a:vec4f, b:vec4f, c:vec4f, size:vec4f, tint:vec4f };
@group(1) @binding(0) var build: texture_2d_array<f32>;
@group(1) @binding(1) var buildNormal: texture_2d_array<f32>;
@group(2) @binding(0) var<storage,read> pieces: array<Chip>;
struct K {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f,
  @location(1) n: vec3f,
  @location(2) lp: vec3f,
  @location(3) ln: vec3f,
  @location(4) @interpolate(flat) id: u32,
};
@vertex fn vsChip(@location(0) p:vec3f,@location(1) n:vec3f,@builtin(instance_index) i:u32) -> K {
  let k=pieces[i]; var q=p*k.size.xyz;
  if(k.size.w==22.){
    // Only the soft outer tips follow gusts. Stable in object space as a
    // crown folds, with the lean already applied by its local frame.
    let wind=solar.wind;
    let gust=sin(wind.z*2.1+k.a.w*.78+k.c.w*.61+q.x*5.);
    q+=vec3f(wind.x,0.,wind.y)*(gust*.012*max(0.,p.y+.35));
    q*=1.+.12*sin(p.x*6.+p.y*5.+p.z*7.+k.c.w*5.);
  }
  // Edges are broken off by the same few millimetres whatever the size.
  if(k.tint.w<.5){let bevel=min(min(k.size.x,k.size.y),k.size.z)*.22; let e=min(bevel,.012); q=sign(p)*(k.size.xyz-(1.-abs(p))/.1*e);}
  var o:K; o.lp=q; o.ln=n; o.id=i;
  let m=mat3x3f(vec3f(k.a.x,k.b.x,k.c.x),vec3f(k.a.y,k.b.y,k.c.y),vec3f(k.a.z,k.b.z,k.c.z));
  let ln=normalize(n/max(k.size.xyz,vec3f(1e-4)));
  o.wp=m*q+vec3f(k.a.w,k.b.w,k.c.w); o.n=m*select(ln,n,k.tint.w<.5); o.pos=frame.vp*vec4f(o.wp,1.);
  return o;
}
@fragment fn fsChip(v:K) -> @location(0) vec4f {
  let k=pieces[v.id]; seen=v.wp-frame.eye.xyz; var N=normalize(v.n); skin=N; if(dot(N,frame.eye.xyz-v.wp)<0.){N=-N;}
  let layer=i32(k.size.w+.5); let dist=distance(v.wp,frame.eye.xyz); cave=smoothstep(.6,5.5,landAt(v.wp.xz)-v.wp.y);
  // Laid along the longest way of the piece, from the side one looks at.
  let long=select(select(2,1,k.size.y>=k.size.z),0,k.size.x>=k.size.y&&k.size.x>=k.size.z); let a=abs(v.ln);
  var uv:vec2f; if(a.y>=a.x&&a.y>=a.z){uv=v.lp.xz;}else if(a.x>=a.z){uv=vec2f(v.lp.z,-v.lp.y);}else{uv=vec2f(v.lp.x,-v.lp.y);}
  if(k.tint.w>.5&&k.tint.w<1.5){uv=select(vec2f(atan2(v.lp.z,v.lp.x)*max(k.size.x,.05),-v.lp.y),v.lp.xz,a.y>.8);}
  if((long==1&&a.y<.8)||(long==2&&a.y>.8)){uv=uv.yx;}
  let seed=fract(sin(vec2f(dot(k.size.xyz,vec3f(127.1,311.7,74.7)),dot(k.tint.rgb,vec3f(269.5,183.3,246.1))))*4375.85);
  let grime=textureSampleLevel(noiseMap,smp,v.lp.xz*.9+v.lp.y*vec2f(.7,1.3)+seed,0.); let fine=textureSampleBias(noiseMap,smp,uv*2.1+seed,frame.grain.x);
  var c=k.tint.rgb*.55; var rough=.8; var metal=0.; var n=N; var through=0.;
  let t=normalize(cross(select(vec3f(0.,1.,0.),vec3f(1.,0.,0.),abs(N.y)>.9),N)); let b=cross(N,t);
  if(layer<7){
    let metres=array<f32,7>(3.2,2.1,1.7,3.6,2.6,1.5,1.1); let q=(uv/metres[layer]+seed)*select(1.,1.6,layer==1);
    let s=textureSampleBias(build,smp,q,layer,frame.grain.x-.3); c=s.rgb*k.tint.rgb; rough=s.a; let m=unpackNormal(textureSampleBias(buildNormal,smp,q,layer,frame.grain.x-.3).xy); n=normalize(t*m.x-b*m.y+N*m.z);
    if(layer==5){metal=.6;}
    // Fresh wood shows where a board has split.
    if((layer==2||layer==6)&&k.tint.w<.5){let end=abs(v.lp[long])/k.size[long]; if(end>.995){c=mix(c,vec3f(.50,.36,.20)*(.8+.4*fine.x),.75);}}
    if(layer==6&&k.tint.w>.5&&a.y>.8){let r=length(v.lp.xz)/max(k.size.x,.01); c=mix(vec3f(.42,.30,.17),vec3f(.24,.15,.08),smoothstep(.25,.0,abs(fract(r*6.+fine.x)-.5)))*(.75+.4*fine.y); c=mix(c,vec3f(.10,.07,.05),smoothstep(.86,.95,r));}
  }else if(layer==8){c=k.tint.rgb*.50*(.86+.26*grime.x); rough=.46;
  }else if(layer==16){                                                 // straw
    let f=textureSampleBias(noiseMap,smp,uv*vec2f(1.9,14.)+seed,frame.grain.x); let g=textureSampleBias(noiseMap,smp,uv.yx*vec2f(2.3,11.)+seed.yx,frame.grain.x);
    c=k.tint.rgb*mix(vec3f(.30,.21,.085),vec3f(.62,.49,.23),f.x*.55+g.y*.45)*(.72+.5*grime.y); n=normalize(N+t*(f.y-.5)*1.1+b*(g.x-.5)*1.1); rough=.95;
  }else if(layer==17){c=k.tint.rgb*.42*(.8+.4*grime.x); rough=.62; n=normalize(N+t*(fine.x-.5)*.25);
  }else if(layer==18){let w=fract(uv*210.); c=k.tint.rgb*.50*(.84+.3*grime.x)*mix(1.,.86+.14*(step(.5,w.x)+step(.5,w.y)),smoothstep(6.,1.,dist)); rough=.92; through=.35;
  }else if(layer==19){                                                 // leaves
    let f=textureSampleBias(noiseMap,smp,uv*9.+seed,frame.grain.x); if(f.x<.36&&dist<60.){discard;} c=k.tint.rgb*.30*(.5+1.1*f.y); n=normalize(N+vec3f(f.x-.5,f.y-.5,f.z-.5)*2.2); rough=.7; through=.4;
  }else if(layer==20){c=k.tint.rgb*.42*(.85+.3*fine.x); rough=.38; n=normalize(N+t*(fine.y-.5)*.12+b*(fine.z-.5)*.12);
  }else if(layer==21){c=k.tint.rgb*.42*(.72+.55*grime.x)*(1.-.35*smoothstep(.55,.75,fine.y)); rough=.88; n=normalize(N+t*(fine.x-.5)*.3);
  }else if(layer==22){
    // Small overlapping leaves catch the light at different angles.
    let face=abs(v.n);
    let plane=select(select(v.wp.xy,v.wp.zy,face.x>face.z),v.wp.xz,face.y>max(face.x,face.z));
    let st=plane+seed;
    let tips=textureSampleBias(noiseMap,smp,st*1.54,frame.grain.x);
    let vein=textureSampleBias(noiseMap,smp,st*4.36,frame.grain.x);
    let sprig=st*vec2f(13.,17.)+.36*(tips.xy-.5);
    let cell=floor(sprig);
    let rand=fract(52.982*fract(dot(cell,vec2f(.06711056,.00583715))));
    let axis=vec2f(cos(rand*3.14),sin(rand*3.14));
    let leaf=fract(sprig)-.5;
    let across=dot(leaf,vec2f(-axis.y,axis.x));
    let oval=length(vec2f(dot(leaf,axis)*1.73,across*2.95));
    let fade=1.-smoothstep(11.,30.,dist);
    let lamina=1.-smoothstep(.78,1.,oval);
    let ridge=1.-smoothstep(.018,.045,abs(across));
    let edge=1.-abs(dot(N,normalize(frame.eye.xyz-v.wp)));
    let close=1.-smoothstep(28.,78.,dist);
    if(tips.x*.51+vein.z*.49+fade*(lamina-.5)*.29<(.38+.17*edge)*close){discard;}
    let young=smoothstep(.29,.68,tips.y*.7+vein.x*.3);
    let light=mix(.52,1.1,smoothstep(-.56,.85,v.lp.y/max(k.size.y,.01)));
    let variation=1.+fade*((rand-.5)*.46+(lamina-.5)*.46+ridge*.16*lamina);
    c=k.tint.rgb*light*mix(vec3f(.19,.20,.14),vec3f(.48,.44,.37),young)*variation;
    c=mix(c,c*vec3f(1.45,.83,.52),.46*frame.season.w);
    n=normalize(N*.83+t*((tips.z-.5)*1.45+across*lamina*fade)+b*(vein.y-.5)*1.28+vec3f(0.,.21,0.));
    through=.48; rough=.76;
  }else{
    // Glass: clear when one looks straight at it, a flash of sky or sun when it turns.
    c=vec3f(.030,.050,.046)*k.tint.rgb; rough=.05; let face=abs(dot(N,normalize(frame.eye.xyz-v.wp))); let cover=.42+.58*pow(1.-face,2.);
    if(cover<fract(52.98*fract(dot(floor(v.pos.xy)+frame.grain.z,vec2f(.0671,.00584))))*.98+.01){discard;}
  }
  let dirt=smoothstep(.45,.05,v.wp.y-landAt(v.wp.xz)+(grime.z-.5)*.5)*.35; c=mix(c,vec3f(.15,.115,.075),dirt*f32(layer!=7));
  let wet=weatherAt(v.wp.xz).y*(1.-cave); c*=mix(1.,.62,wet); rough=mix(rough,.40,wet*.8);
  let white=smoothstep(.35,.75,N.y+.35*(grime.z-.5))*smoothstep(.3,.6,whiteAt(v.wp.y)+.3*(grime.x-.5)); c=mix(c,vec3f(.80,.84,.90),white);
  let L=solar.sun.xyz; let V=normalize(frame.eye.xyz-v.wp); let H=normalize(L+V);
  let sun=sunlit(v.wp+N*.03,N)*weatherLight(v.wp); let lit=mix(clamp(dot(n,L),0.,1.)*clamp(dot(N,L)*6.+.5,0.,1.),clamp(dot(n,L)*.5+.5,0.,1.),through)*sun;
  let F=.04+.25*metal+(.96-.25*metal)*pow(1.-clamp(dot(n,V),0.,1.),5.); let gloss=1.-rough; let power=exp2(2.+8.*gloss);
  let low=mix(.62,1.,smoothstep(.0,.35,v.wp.y-landAt(v.wp.xz)));
  var o=c*(solar.suncol.xyz*lit*.92+skyLight(n,.86*low)+localLight(v.wp,n));
  o+=solar.suncol.xyz*lit*pow(clamp(dot(n,H),0.,1.),power)*F*(power+4.)*.06;
  let r=reflect(-V,n); o+=mix(mix(solar.gndamb.xyz,solar.skyamb.xyz*1.6,clamp(r.y*1.4+.5,0.,1.)),vec3f(.105,.082,.052),cave*.97)*F*gloss*gloss;
  if(dist<108.){o*=trafficContact(v.wp)*playerContact(v.wp);}
  return finish(o,v.wp);
}
@vertex fn vsChipDepth(@location(0) p:vec3f,@location(1) n:vec3f,@builtin(instance_index) i:u32) -> @builtin(position) vec4f {
  let k=pieces[i]; let q=p*k.size.xyz; let w=vec3f(dot(k.a.xyz,q)+k.a.w,dot(k.b.xyz,q)+k.b.w,dot(k.c.xyz,q)+k.c.w); return frame.vp*vec4f(w,1.);
}
