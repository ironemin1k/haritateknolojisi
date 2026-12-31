// Animals: joints that swing with the gait, wool, hair and feathers by rule. See src/wild_fauna.cpp and src/fauna.cpp.
struct Row { at:vec4f, form:vec4f, pose:vec4f, tint:vec4f };
@group(1) @binding(0) var<storage,read> herd: array<Row>;
@group(1) @binding(1) var<storage,read> joints: array<vec4f>;    // twelve for every species
struct A {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f,
  @location(1) n: vec3f,
  @location(2) lp: vec3f,
  @location(3) @interpolate(flat) row: u32,
  @location(4) @interpolate(flat) stuff: u32,
};
fn aboutZ(p:vec3f,o:vec3f,a:f32) -> vec3f {let q=p-o; let c=cos(a); let s=sin(a); return o+vec3f(c*q.x-s*q.y,s*q.x+c*q.y,q.z);}
fn aboutX(p:vec3f,o:vec3f,a:f32) -> vec3f {let q=p-o; let c=cos(a); let s=sin(a); return o+vec3f(q.x,c*q.y-s*q.z,s*q.y+c*q.z);}
fn aboutY(p:vec3f,o:vec3f,a:f32) -> vec3f {let q=p-o; let c=cos(a); let s=sin(a); return o+vec3f(c*q.x+s*q.z,q.y,c*q.z-s*q.x);}
/** Where a corner goes, and with o set to nothing where its normal turns. */
fn posed(p:vec3f,bone:i32,r:Row) -> vec3f {
  let k=i32(r.form.y); let b=u32(k*12); let t=frame.eye.w+r.pose.w*61.; var q=p; let still=1.-smoothstep(.0,.08,r.form.w);
  if(k>=9){
    // Wings: the shoulder beats, the hand follows late; gliding they are held a little up.
    let beat=r.form.w; let side=select(1.,-1.,bone==3||bone==7); let a=(sin(r.form.z)*.72*beat+.10+.10*(1.-beat)+select(0.,.06,k==12))*-side; let c=(sin(r.form.z-1.1)*.62*beat-.12*(1.-beat)*select(1.,-.5,k==12))*-side;
    if(bone==7||bone==8){q=aboutX(q,joints[b+u32(bone)].xyz,c); q=aboutX(q,joints[b+u32(bone-4)].xyz,a);} else if(bone==3||bone==4){q=aboutX(q,joints[b+u32(bone)].xyz,a);}
    if(bone==11){q=aboutY(q,joints[b+11u].xyz,.2*r.pose.z);}
    return q;
  }
  let run=smoothstep(.12,.45,r.form.w); let go=smoothstep(.004,.06,r.form.w); let f=r.form.z; let graze=smoothstep(0.,1.,r.pose.x);
  if(bone>=3&&bone<=10){
    let leg=(bone-3)%4; let upper=u32(3+leg); let rear=leg>=2;
    // A walk sets the feet down one after the other, a gallop in pairs.
    let walk=array<f32,4>(0.,3.1416,4.712,1.571); let bound=array<f32,4>(0.,.6,3.0,3.6); let ph=f+mix(walk[leg],bound[leg],run);
    let swing=sin(ph)*mix(.36,.78,run)*go+select(0.,.10*run,rear); let bend=max(0.,cos(ph))*mix(.75,1.5,run)*go;
    if(bone>=7){q=aboutZ(q,joints[b+u32(bone)].xyz,select(-bend,-bend*.8,rear)+select(0.,.0,rear));}
    q=aboutZ(q,joints[b+upper].xyz,swing+select(bend*.28,bend*.34,rear)); return q;
  }
  if(bone==1||bone==2){
    let deep=array<f32,9>(1.02,1.42,1.36,.98,1.42,1.62,.5,.4,1.75); let nod=.05*sin(f*2.)*go; let nibble=.05*sin(t*5.3)*graze*still; let a=-deep[k]*graze+nod+nibble+.28*run-.05*sin(t*.5)*still;
    if(bone==2){q=aboutZ(q,joints[b+2u].xyz,.62*graze+nibble*2.-.25*run); q=aboutY(q,joints[b+2u].xyz,r.pose.y*.55*(1.-graze)*still);}
    q=aboutZ(q,joints[b+1u].xyz,a); q=aboutY(q,joints[b+1u].xyz,r.pose.y*.5*(1.-graze)*still); return q;
  }
  if(bone==11){q=aboutX(q,joints[b+11u].xyz,.35*sin(t*2.7)*smoothstep(.2,.9,sin(t*.43))); q=aboutZ(q,joints[b+11u].xyz,-.7*run); return q;}
  return q;
}
struct Body { p:vec3f, m:vec3f };
fn body(p:vec4f,n:vec4f,r:Row) -> Body {
  let code=i32(n.w+.5); let one=code%16; let two=(code/16)%16; let k=i32(r.form.y); let e=.004;
  var q=mix(posed(p.xyz,two,r),posed(p.xyz,one,r),p.w); let ahead=mix(posed(p.xyz+n.xyz*e,two,r),posed(p.xyz+n.xyz*e,one,r),p.w); var m=normalize(ahead-q);
  // The whole body rocks with the gallop; birds lean into the turn.
  let run=smoothstep(.12,.45,r.form.w);
  if(k<9){let a=.09*sin(r.form.z+.8)*run; let mid=vec3f(0.,joints[k*12].y*.6,0.); q=aboutZ(q,mid,a); q.y+=(.012+.07*run)*joints[k*12].y*sin(r.form.z*2.)*smoothstep(.004,.06,r.form.w)*.5; m=aboutZ(m,vec3f(0.),a);}
  else{q.y-=.06*sin(r.form.z)*r.form.w*.3; q=aboutX(q,vec3f(0.),r.pose.z); m=aboutX(m,vec3f(0.),r.pose.z);}
  let c=cos(r.at.w); let s=sin(r.at.w); let w=q*r.form.x; return Body(r.at.xyz+vec3f(c*w.x-s*w.z,w.y,s*w.x+c*w.z),vec3f(c*m.x-s*m.z,m.y,s*m.x+c*m.z));
}
@vertex fn vsBeast(@location(0) p:vec4f,@location(1) n:vec4f,@builtin(instance_index) i:u32) -> A {
  let b=body(p,n,herd[i]); var o:A; o.wp=b.p; o.n=b.m; o.lp=p.xyz; o.row=i; o.stuff=u32(n.w+.5)/256u; o.pos=frame.vp*vec4f(o.wp,1.); return o;
}
@vertex fn vsBeastDepth(@location(0) p:vec4f,@location(1) n:vec4f,@builtin(instance_index) i:u32) -> @builtin(position) vec4f {return frame.vp*vec4f(body(p,n,herd[i]).p,1.);}
@fragment fn fsBeast(v:A) -> @location(0) vec4f {
  let r=herd[v.row]; let k=i32(r.form.y); let V=normalize(frame.eye.xyz-v.wp); var N=normalize(v.n); if(dot(N,V)<0.){N=-N;} let L=solar.sun.xyz; let H=normalize(L+V);
  let seed=r.pose.w*17.; let q=v.lp; let a=textureSampleLevel(noiseMap,smp,vec2f(q.x*1.3+q.z*.6,q.y*1.5+q.z*.4)+seed,0.); let b=textureSampleLevel(noiseMap,smp,vec2f(q.x*4.1+q.z*2.,q.y*4.6-q.z*1.7)+seed*2.,0.); let d=textureSampleLevel(noiseMap,smp,vec2f(q.x*11.+q.z*7.,q.y*3.2+q.z*2.)+seed,0.);
  let b0=u32(k*12); let size=joints[b0]; let up=q.y/max(size.y,.01);
  // Hair lies along the body: fine strands, drawn long, over wide patches of light and dark.
let away=distance(v.wp,frame.eye.xyz); let far=smoothstep(22.,5.,away); let g=1.6/max(size.y,.2);
  let f1=textureSampleLevel(noiseMap,smp,vec2f(q.x*1.6+q.y*.6,q.y*9.+q.z*11.)*g+seed,0.); let f2=textureSampleLevel(noiseMap,smp,vec2f(q.x*7.-q.y*4.,q.y*31.+q.z*37.)*g,0.); let strand=(f1.x*.35+f2.y*.65-.5)*far*.42;
  let hangs=textureSampleLevel(noiseMap,smp,vec2f(q.x*13.+q.z*17.,q.y*1.3-q.x*.7)*g,0.);
  let grey=dot(r.tint.rgb,vec3f(.3,.59,.11)); var c=mix(vec3f(grey),r.tint.rgb,.80)*select(select(.40,.52,k==0),.70,k==9); var rough=.8; var fuzz=.35; var n=N;
  let head=joints[b0+2u]; let hang=joints[b0+1u].w; let face=dot(q.xy-head.xy,vec2f(cos(hang),-sin(hang)))/max(head.w,.01);       // 0 at the poll, 1 at the nose
  switch(v.stuff){
    case 1u:{c=select(mix(vec3f(.050,.042,.037),c*.28,.35),vec3f(.030,.025,.022),k==0||k==5); if(k==0){c*=.8+.8*f1.x;}}
    case 2u:{c=select(vec3f(.58,.50,.42),vec3f(.46,.32,.26),k==3); if(k==12){c=vec3f(.60,.55,.47)*(.75+.5*b.x);} if(k==10){c=vec3f(.72,.67,.60);}}
    case 3u:{c=select(mix(vec3f(.10,.085,.07),vec3f(.33,.28,.21),.5+.5*sin(length(q-head.xyz)*180.)),vec3f(.40,.42,.45)*(.85+.3*a.x),k==9);}
    case 4u:{c=vec3f(.012,.009,.007); rough=.10; fuzz=0.;}
    case 5u:{c=select(vec3f(.60,.38,.09),vec3f(.30,.25,.19),k==12); rough=.5; fuzz=.05;}
    case 6u:{c=vec3f(.50,.040,.030); fuzz=.1;}
    case 7u:{c=vec3f(.05,.052,.058);}
    case 8u:{c=select(select(vec3f(.030,.024,.021),c*.22,k==4),c*.9,k==1); if(k==8){c=vec3f(.020,.030,.028);} c*=.55+1.1*hangs.x; rough=.62; n=normalize(N+(hangs.xyz-.5)*1.2); fuzz=.3;}
    default:{
      if(k==0){n=normalize(N+(b.xyz-.5)*.45+(d.xyz-.5)*.5); c*=.82+.28*b.x; c*=mix(.62,1.,smoothstep(.30,.62,up)); fuzz=.6;}                     // wool, dirty below
      else if(k==1){c=mix(c,c*vec3f(.30,.26,.24),smoothstep(.50,.56,a.x+strand*.1)*.8); fuzz=.5;}
      else if(k==2){c=mix(c,vec3f(.56,.52,.46),smoothstep(.62,.50,up+strand*.05)*.6); let line=max((1.-smoothstep(.010,.022,abs(q.z)))*step(.80,up),(1.-smoothstep(.015,.035,abs(q.x-size.x*.42)))*step(.62,up)); c=mix(c,vec3f(.05,.045,.04),line*.8*step(q.x,.75)); fuzz=.55;}   // the cross on its back
      else if(k==3){let patched=smoothstep(.51,.545,a.x*.7+a.y*.4+strand*.10)*step(.5,fract(r.pose.w*3.7)); c=mix(c,vec3f(.70,.67,.61),patched); c=mix(c,vec3f(.68,.64,.58),smoothstep(.13,.10,abs(face-.35)*select(1.,9.,abs(q.z)>.045))*step(.5,fract(r.pose.w*5.1))*step(0.,face)*step(distance(q.xy,head.xy),head.w*1.1)); fuzz=.25;}
      else if(k==4){c*=.78+.4*a.x; c=mix(c,vec3f(.030,.024,.021),smoothstep(.40,.22,up)*.8*step(.35,fract(r.pose.w*3.1))); if(face>.05&&abs(q.z)<.030*(1.+.6*sin(face*9.))&&fract(r.pose.w*7.7)>.55){c=vec3f(.62,.58,.53);} rough=.55; fuzz=.12;}
      else if(k==5){c=mix(c,vec3f(.62,.52,.40),smoothstep(-.72,-.98,N.y)*.7*step(face,.1)+.85*smoothstep(-size.x*.5-size.z*.75,-size.x*.5-size.z*.95,q.x)*step(.62,up)); fuzz=.4;}
      else if(k==6){c=mix(c,vec3f(.66,.63,.57),smoothstep(.50,.57,a.x+strand*.35)*step(.5,fract(r.pose.w*5.3))+smoothstep(.45,.30,up)*.4*step(.4,fract(r.pose.w*9.1)));}
      else if(k==7){let bars=smoothstep(-.1,.8,sin(q.x*105.+7.*a.x+q.y*26.+strand*3.)); c*=mix(1.,.50,bars*step(.35,fract(r.pose.w*2.9))); c=mix(c,vec3f(.60,.56,.50),smoothstep(-.35,-.8,N.y)*.7*step(.45,fract(r.pose.w*4.7)));}
      else if(k==8){let scale=textureSampleLevel(noiseMap,smp,vec2f(q.x*9.,q.y*9.+q.z*6.)+seed,0.); c*=.55+.9*scale.x; c=mix(c,c*vec3f(1.5,1.15,.7),smoothstep(.24,.33,q.y)); n=normalize(N+(scale.xyz-.5)*.8);}
      else if(k==10){c=mix(vec3f(.018,.022,.050),vec3f(.030,.050,.120),a.x); rough=.35;}
      else if(k==11){rough=.32; c*=.8+.5*a.x;}
      else if(k==12){c*=.62+.7*a.x; let quill=abs(fract(q.z*13.)-.5); c*=.75+.5*quill;}
      if(k>=1&&k<=6){c=mix(c,select(vec3f(.045,.037,.034),vec3f(.36,.26,.22),k==3),smoothstep(.80,.93,face)*select(1.,.0,face>1.5)); c*=mix(.66,1.,smoothstep(-.95,.1,N.y));}
      if(k!=0&&k<9){c*=1.+strand*.75; n=normalize(N+vec3f(strand*.35,strand*.6,-strand*.35));}
      if(k==9||k==11){let q2=abs(fract(q.z*24.)-.5); c*=.88+.24*q2;}
    }
  }
  n=normalize(n+(d.xyz-.5)*.16);
  let sun=sunlit(v.wp+N*.03,N)*weatherLight(v.wp); let lit=mix(clamp(dot(n,L),0.,1.)*clamp(dot(N,L)*5.+.5,0.,1.),clamp(dot(n,L)*.5+.5,0.,1.),fuzz*.45)*sun;
  let low=mix(.50,1.,smoothstep(.0,.75,(v.wp.y-r.at.y)/max(size.y*r.form.x,.05)))*mix(.72,1.,clamp(N.y*.5+.65,0.,1.)); let sky_=select(low,1.,k>=9);
  var o=c*(solar.suncol.xyz*lit*.92+skyLight(n,.88*sky_)+localLight(v.wp,n));
  let rim=pow(1.-clamp(dot(N,V),0.,1.),3.); o+=c*rim*fuzz*(solar.skyamb.xyz*.9+solar.suncol.xyz*sun*pow(clamp(dot(-V,L)*.5+.5,0.,1.),4.)*1.1);                 // light in the tips of the coat
  o+=(solar.suncol.xyz*sun*pow(clamp(dot(n,H),0.,1.),mix(120.,7.,rough))*mix(.9,.0045,sqrt(sqrt(rough)))*(.6+1.6*clamp(strand+.4,0.,1.)));
  // Feathers let some of the sun through.
  if(k>=9&&v.stuff!=4u){o+=c*solar.suncol.xyz*sun*.35*clamp(-dot(N,L),0.,1.);}
  return finish(o,v.wp);
}
// ---- what they keep the sun from: a soft dark place under them, drawn out away from the sun
struct Blot { @builtin(position) pos: vec4f, @location(0) q: vec2f, @location(1) wp: vec3f };
@vertex fn vsBlot(@builtin(vertex_index) i:u32,@builtin(instance_index) k:u32) -> Blot {
  let r=herd[k]; let kind=i32(r.form.y); let corner=array<vec2f,6>(vec2f(-1.,-1.),vec2f(1.,-1.),vec2f(-1.,1.),vec2f(-1.,1.),vec2f(1.,-1.),vec2f(1.,1.)); let q=corner[i];
  let L=solar.sun.xyz; let b=u32(kind*12); let tall=joints[b].y*r.form.x; let long=joints[b].x*.62*r.form.x+tall*.12; let wide=joints[b].w*1.15*r.form.x+tall*.05; let c=cos(r.at.w); let s=sin(r.at.w); let throw_=-L.xz/max(L.y,.35)*tall*.12;
  let d=vec2f(q.x*long*1.25,q.y*wide*1.5); let xz=r.at.xz+vec2f(c*d.x-s*d.y,s*d.x+c*d.y)+throw_*(1.+dot(q,normalize(vec2f(dot(throw_,vec2f(c,s)),dot(throw_,vec2f(-s,c)))+1e-4))*.7);
  let y=raised(vec3f(xz.x,landAt(xz),xz.y)).y; var o:Blot; o.q=q; o.wp=vec3f(xz.x,max(y,r.at.y-.4)+.035,xz.y); o.pos=frame.vp*vec4f(o.wp,1.); if(distance(o.wp,frame.eye.xyz)>95.){o.pos=vec4f(0.,0.,-2.,1.);} return o;
}
@fragment fn fsBlot(v:Blot) -> @location(0) vec4f {
  let k=smoothstep(1.,.15,length(v.q)); if(k<.01){discard;} let sun=sunlit(v.wp,vec3f(0.,1.,0.))*weatherLight(v.wp); return vec4f(finish(vec3f(0.),v.wp).rgb*.2,k*mix(.42,.34,sun)*smoothstep(95.,60.,distance(v.wp,frame.eye.xyz)));
}
