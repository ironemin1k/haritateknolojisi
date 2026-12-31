// People. A figure is bent by thirteen joints; faces, cloth and prints are painted from where a point lies on the body at rest.
struct CrowdView { view: mat4x4f, eye: vec4f, sun: vec4f };
struct Guest {
  at: vec4f, turn: vec4f,       // from the eye, size | heading, belly, seed
  skin: vec4f, hairs: vec4f,    // beard | grey
  top: vec4f, trim: vec4f, bottom: vec4f, // pattern | vest | pattern
  shoe: vec4f, hat: vec4f,      // fingers of the left hand | print
  more: vec4f,                  // figure, fading, fingers of the right hand, hair
  bone: array<vec4f,26>,
};
@group(1) @binding(0) var<uniform> crowd: CrowdView;
@group(1) @binding(1) var<storage,read> guests: array<Guest>;
@group(1) @binding(2) var<storage,read> figures: array<vec4f>;
struct CrowdOut {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f, @location(1) n: vec3f,
  @location(2) q: vec3f,        // where it is at rest, from the ground between the feet
  @location(3) m: vec3f,        // the normal at rest
  @location(4) s: vec3f,        // light in the folds, scalp or hem, on the head
  @location(5) @interpolate(flat) who: u32,
  @location(6) @interpolate(flat) mat: u32,
};
fn turned(q:vec4f,v:vec3f) -> vec3f {return v+2.*cross(q.xyz,cross(q.xyz,v)+q.w*v);}
/** The fingers roll up towards the palm from the knuckles on, evenly, like round a stick. */
fn fingers(row:u32,child:u32,rel:vec3f,n:vec3f,curl:f32) -> mat2x3f {
  let side=select(-1.,1.,child==6u); let f=vec3f(1.,1.,side); let wrist=figures[row+14u].xyz*f-figures[row+child].xyz;
  let u=normalize(wrist); let ahead=normalize(vec3f(1.,0.,0.)-u*u.x); var back=cross(ahead,u); back*=sign(back.z)*side;
  let k=select(1.,.9,figures[row+15u].w>.5); let d=rel-wrist; let s=dot(d,u)-.080*k; let across=dot(d,ahead);
  if(s<=0.||curl<=.01||across>.041*k){return mat2x3f(rel,n);}
  let rate=curl/(.078*k); let t=s*rate; let c=cos(t); let z=sin(t); let b=dot(d,back);
  return mat2x3f(wrist+ahead*across+u*(.080*k+z/rate+b*z)+back*((c-1.)/rate+b*c),
    ahead*dot(n,ahead)+u*(dot(n,u)*c+dot(n,back)*z)+back*(dot(n,back)*c-dot(n,u)*z));
}
@vertex fn vsCrowd(@location(0) p:vec4f,@location(1) n4:vec4f,@location(2) b:vec4u,@location(3) seat:u32) -> CrowdOut {
  const parent=array<u32,13>(0u,0u,1u,1u,1u,3u,4u,0u,0u,7u,8u,9u,10u);
  const belly=array<f32,13>(1.,1.,0.,.45,.45,.2,.2,.65,.65,.3,.3,0.,0.);
  let g=&guests[seat]; let row=u32((*g).more.x)*16u; let child=b.x; let up=parent[child];
  let eyes=figures[row+13u]; var rel=p.xyz; let headgear=b.y>=4u&&child==2u;
  if(headgear){rel=rel*eyes.w+eyes.xyz-figures[row+2u].xyz;}
  var o:CrowdOut; let rest=figures[row+child].xyz+rel; var n=normalize(n4.xyz);
  if((child==5u||child==6u)&&b.y==0u){let bent=fingers(row,child,rel,n,select((*g).shoe.w,(*g).more.z,child==6u)); rel=bent[0]; n=bent[1];}
  let qc=(*g).bone[child*2u]; var qp=(*g).bone[up*2u]; if(dot(qc,qp)<0.){qp=-qp;}
  let turn=normalize(mix(qp,qc,p.w));
  if(b.y!=5u&&b.y!=7u){rel+=n*(*g).turn.z*mix(belly[up],belly[child],p.w);}
  let here=((*g).bone[child*2u+1u].xyz+turned(turn,rel))*(*g).at.w; let m=turned(turn,n);
  let c=(*g).turn.x; let s=(*g).turn.y;
  let off=vec3f(here.x*c+here.z*s,here.y,here.z*c-here.x*s)+(*g).at.xyz;
  o.pos=crowd.view*vec4f(off,1.); o.wp=off+crowd.eye.xyz;
  o.n=vec3f(m.x*c+m.z*s,m.y,m.z*c-m.x*s); o.m=n; o.q=rest;
  o.s=vec3f(f32(b.z)/255.,f32(b.w)/255.,select(0.,1.,child==2u)); o.who=seat; o.mat=b.y;
  return o;
}
fn hashOf(p:vec2f) -> f32 {return fract(sin(dot(p,vec2f(127.1,311.7)))*43758.5453);}
/** Stripes as wide as the pixel sees them. */
fn stripe(x:f32,part:f32,w:f32) -> f32 {
  let e=max(w,.0001); let t=fract(x);
  let hard=smoothstep(-e,e,t-.5+part*.5)*(1.-smoothstep(-e,e,t-.5-part*.5));
  return mix(hard,part,smoothstep(.25,.7,e));
}
fn printed(a:vec3f,b:vec3f,kind:f32,q:vec3f,seed:f32,w:f32) -> vec3f {
  let around=atan2(q.z,q.x+.0001)*.155;
  if(kind<.5){return a;}
  if(kind<1.5){return mix(a,b,stripe(q.y*27.,.42,w*27.));}                       // sailor
  if(kind<2.5){return mix(a,b,stripe(around*34.,.24,w*34.)*.85);}               // seersucker
  if(kind<3.5){                                                                 // small flowers
    let u=vec2f(around,q.y)*21.+seed; let i=floor(u); let shift=vec2f(hashOf(i),hashOf(i+7.3))*.5-.25;
    let d=fract(u)-.5-shift; let r=length(d); let petal=.24+.07*cos(atan2(d.y,d.x)*5.+hashOf(i)*6.);
    let e=max(w*21.,.03); let on=(1.-smoothstep(petal-e,petal+e,r)); let heart=1.-smoothstep(.07,.07+e,r);
    return mix(mix(a,mix(b,a*.3+vec3f(.55,.30,.02),heart),on),mix(a,b,.2),smoothstep(.35,.9,w*21.));
  }
  if(kind<4.5){                                                                 // checked shirt
    let s=.5*(stripe(around*22.,.5,w*22.)+stripe(q.y*22.,.5,w*22.)); return mix(a,b*.75+a*.25,s*.8);
  }
  if(kind<5.5){                                                                 // one broad band over the chest
    let e=max(w,.002); return mix(a,b,smoothstep(1.205-e,1.205+e,q.y)*(1.-smoothstep(1.275-e,1.275+e,q.y)));
  }
  let side=abs(abs(q.z)-.02); let e=max(w,.002);                                // a stripe down the side of the shorts
  return mix(a,b,(1.-smoothstep(.014-e,.014+e,abs(q.x-.004)))*smoothstep(.10,.13,abs(q.z)));
}
fn faceOf(base:vec3f,q:vec3f,hair:vec3f,beard:f32,woman:bool,seed:f32,w:f32) -> vec4f { // colour and how much it shines
  let z=abs(q.z); let y=q.y; var c=base; let e=max(w*.7,.0004); var beardless=1.;
  c=mix(c,c*vec3f(1.05,.88,.85),.42*exp(-(pow((y+.030)/.026,2.)+pow((z-.040)/.026,2.))));
  c=mix(c,c*vec3f(1.04,.88,.85),.45*exp(-(pow((y+.036)/.012,2.)+pow(z/.015,2.))));
  // A beard, from a shadow to a full one.
  if(q.x<.012){beardless=smoothstep(-.024,.004,q.x);}
  let line=mix(-.046,-.018,smoothstep(.028,.062,z));
  c=mix(c,hair*.9+base*.12,smoothstep(line+.006,line-.006,y)*smoothstep(-.140,-.112,y)*clamp(beard*1.15,0.,.92)*beardless*(.82+.18*hashOf(floor(q.yz*900.))));
  let ly=y-(.16*z-.0012)+.0675; let k=clamp(1.-pow(z/.0225,2.),0.,1.);
  let lip=smoothstep(-e,e,.0058*k*(1.-.22*exp(-pow(z/.0035,2.)))-ly)*smoothstep(-e,e,ly+.0085*pow(k,.8))*smoothstep(0.,.12,k);
  let red=select(vec3f(.90,.64,.60),mix(vec3f(.92,.50,.48),vec3f(.95,.34,.34),fract(seed*3.7)),woman);
  c=mix(c,base*red,lip*.88);
  c=mix(c,base*vec3f(.38,.24,.21),.85*exp(-pow(ly/max(.0011,e),2.))*(1.-smoothstep(.018,.0235,z)));
  // Eyes: lids, white, iris, a wink of light.
  let a=(z-.0312)/.0150; let ey=y+.001; let bow=1.-a*a; let top=.0062*bow-.0006; let low=-.0048*bow-.0006;
  c=mix(c,c*vec3f(.68,.57,.57),.55*exp(-(a*a*.7+pow(y/.0105,2.))));
  let open=smoothstep(-e,e,top-ey)*smoothstep(-e,e,ey-low)*step(abs(a),1.);
  let tint=fract(seed*5.3); let iris=select(select(vec3f(.085,.045,.022),vec3f(.10,.16,.20),tint>.72),vec3f(.10,.13,.06),tint>.88);
  let r=length(vec2f(z-.0312,ey)); var ball=vec3f(.56,.53,.49);
  ball=mix(ball,iris,1.-smoothstep(.0054-e,.0060+e,r)); ball=mix(ball,vec3f(.006),1.-smoothstep(.0024-e,.0028+e,r));
  ball*=1.-.45*smoothstep(.0055,.0005,top-ey);
  c=mix(c,ball,open);
  c=mix(c,vec3f(.018,.012,.009),exp(-pow((top-ey)/max(.0011,e),2.))*smoothstep(1.12,1.0,abs(a))*select(.72,.95,woman));
  let b=(z-.012)/.036; let bc=clamp(b,0.,1.); let by=.0190+.0052*sin(bc*2.2)-.004*bc*bc*bc; let thick=select(.0037,.0025,woman)*(1.-.55*bc);
  c=mix(c,hair*.9,(1.-smoothstep(.6,1.3,abs(y-by)/max(thick,e)))*smoothstep(-.05,.08,b)*(1.-smoothstep(.86,1.02,b))*.85);
  return vec4f(c,open);
}
@fragment fn fsCrowd(v:CrowdOut,@builtin(front_facing) front:bool) -> @location(0) vec4f {
  let dist=distance(frame.eye.xyz,v.wp); let grain=fract(52.9829189*fract(dot(floor(v.pos.xy),vec2f(.06711056,.00583715))));
  if(grain>smoothstep(.25,.5,dist)){discard;}
  let g=&guests[v.who]; let fade=(*g).more.y; if(fade>0.&&grain<fade){discard;}
  let toEye=normalize(frame.eye.xyz-v.wp); var n=normalize(v.n); let inner=dot(n,toEye)<-.12; if(dot(n,toEye)<0.){n=normalize(n-toEye*dot(n,toEye)*select(1.02,2.,inner));}
  let figure=u32((*g).more.x); let eyes=figures[figure*16u+13u]; let headed=v.s.z>.5; let woman=figure==2u||figure==3u||figure==5u; let seed=(*g).turn.w; let w=length(fwidth(v.q))*.6;
  let close=smoothstep(26.,7.,dist); let face=select(0.,smoothstep(-.17,-.11,(v.q.y-eyes.y)/eyes.w),headed); let ao=mix(v.s.x,1.,select(0.,.6*face,v.mat==0u))*select(1.,.55,inner);
  var c=(*g).skin.xyz; var shine=.035; var tight=26.; var soft=0.; var strands=0.; var bump=0.;
  // About the eyes, for faces, hair and hats.
  let q=select(v.q,(v.q-eyes.xyz)/eyes.w,headed);
  let hair=(*g).hairs.xyz; let flecks=textureSampleLevel(noiseMap,smp,vec2f(atan2(q.z,q.x)*.9+seed,q.y*1.7),0.).x;
  switch(v.mat){
    case 0u: {
      soft=1.;
      if(headed){
        if(q.x>-.024&&abs(q.y)<.14&&dist<60.){let f=faceOf(c,q,hair,(*g).skin.w,woman,seed,w); c=f.xyz; shine=mix(.045,.35,f.w); tight=mix(24.,120.,f.w);}
        c=mix(c,hair*1.05,smoothstep(.25,.75,v.s.y)*(1.-smoothstep(.10,.15,-q.y)));
      }else{
        // Knees, elbows, hands and feet are a little redder; cheeks of the sun on the shoulders.
        c*=mix(vec3f(1.),vec3f(1.05,.90,.86),.6*max(exp(-pow((q.y-.48)/.05,2.))*step(0.,v.m.x),smoothstep(.09,.03,q.y)));
      }
      c*=mix(.95+.10*flecks,1.,face);
    }
    case 1u: {c=printed((*g).top.xyz,(*g).trim.xyz,(*g).top.w,q,seed,w); bump=1.; if(figure==5u){shine=.09; tight=40.; bump=.12;}}
    case 2u: {c=printed((*g).bottom.xyz,vec3f(.86,.83,.76),(*g).bottom.w,q,seed,w); bump=.9; if(figure==4u){shine=.05;}}
    case 3u: {
      c=(*g).shoe.xyz; shine=.05;
      if(!woman){c=mix(c,vec3f(.62,.60,.55),smoothstep(.0235,.0215,q.y)); c=mix(c,vec3f(.66,.64,.60),step(.030,q.x)*step(q.x,.085)*stripe(q.x*90.,.45,w*90.)*step(.055,q.y)*close);}
    }
    case 4u: {
      let lock=textureSampleLevel(noiseMap,smp,vec2f(atan2(q.z,q.x+.02)*2.3+seed,q.y*.55+q.x*.4),0.).x; strands=lock;
      // Single strands over the forehead and neck; the skin below has the colour of the roots.
      if(close>0.&&v.s.y<.5&&v.s.y<.62*close*textureSampleLevel(noiseMap,smp,vec2f(q.z*5.3+seed,q.x*4.1+q.y*.6),0.).x-.06){discard;}
      c=hair*mix(1.,.55+.9*lock,close); shine=0.;
    }
    case 5u: {
      c=(*g).hat.xyz; shine=.03; bump=.3;
      if(!headed){
        // An umbrella: light panels between dark ones, the ribs, the sky shining through.
        let rib=fract(atan2(v.q.z-.06,v.q.x-.10)*1.2732395); if((*g).hat.w>.5){c=mix(c,vec3f(.80,.78,.70),step(.5,fract(floor(atan2(v.q.z-.06,v.q.x-.10)*1.2732395)*.5)));}
        c*=1.-.25*close*smoothstep(.06,.0,min(rib,1.-rib)); bump=0.; shine=.10; tight=30.;
        if(inner){c=c*.55+c*solar.skyamb.xyz*.4;}
      }
      else if((*g).hat.w<.5){let r=length(q.xz); let weave=stripe(r*150.,.5,w*150.)*.5+stripe(atan2(q.z,q.x)*32.,.5,w/max(r,.02)*32.)*.5; c*=mix(.93,.72+.42*weave,close);}
      else{c*=1.-.25*close*(1.-smoothstep(0.,.0016,abs(abs(q.y-.063)-.004)))*step(.07,q.x);}
    }
    case 6u: {if(headed){c=vec3f(.030,.022,.020);}else{c=vec3f((*g).trim.w); c=select(c,vec3f(.045,.05,.06),(*g).trim.w<.3); bump=.6;}}
    default: {
      c=vec3f(.010,.010,.012); shine=.55; tight=180.;
      if(!headed){c=vec3f(.012,.013,.016); if(v.s.y>.5){c+=vec3f(.10,.14,.20)*.8;}}
    }
  }
  if(bump>0.&&close>0.){
    // Cloth gathers under the arms, at the waist and down the legs.
    let a=atan2(q.z,q.x)*.16; let u=vec2f(a*2.1+q.y*.5+seed*.13,q.y*1.15-a*.8);
    let h=textureSampleLevel(noiseMap,smp,u,0.).xy; let k=textureSampleLevel(noiseMap,smp,u*2.7+.31,0.).xy;
    let tilt=((h-.5)*.75+(k-.5)*.38)*bump*close;
    n=normalize(n+vec3f(tilt.x,tilt.y*.7,-tilt.x*.6)*.62);
    c*=1.+(h.x-.5)*.16*bump*close;
    c*=1.-.22*close*(1.-smoothstep(.0,.0022+w,abs(v.s.y-.20)*.08))*step(.001,v.s.y);     // the seam above a hem
  }
  let L=solar.sun.xyz; let ndl=dot(n,L);
  let sun=sunlit(v.wp+n*.03+solar.sun.xyz*mix(.03,.05,v.s.z),n)*weatherLight(v.wp); let direct=solar.suncol.xyz*sun; let H=normalize(L+toEye);
  let wet=solar.weather.x; let deep=smoothstep(0.,.75,ao);
  var o=c*(direct*max(ndl,0.)*.92*mix(.45,1.,deep)+skyLight(n,ao*.94)+localLight(v.wp,n)*mix(.5,1.,deep));
  // Light goes a little way into skin and through thin cloth.
  o+=c*direct*soft*vec3f(.065,.026,.016)*smoothstep(-.35,.15,ndl)*(1.-smoothstep(.15,.6,ndl));
  o+=c*direct*bump*.10*max(-ndl,0.);
  let rim=pow(1.-max(dot(n,toEye),0.),3.);
  o+=(direct*max(ndl,0.)*pow(max(dot(n,H),0.),tight)*shine*(1.+wet)+solar.skyamb.xyz*rim*(.05+.35*shine)*ao)*mix(1.,.0,step(4.,f32(v.mat))*step(f32(v.mat),4.));
  if(v.mat==4u){
    // Combed from the crown down: two bands of light across the strands.
    let along=normalize(vec3f(0.,-1.,0.)+n*n.y+.22*(strands-.5)); let t=dot(along,H); let band=sqrt(max(0.,1.-t*t));
    o+=(c*2.2+.012)*direct*pow(band,60.)*.30*smoothstep(-.1,.3,ndl)*mix(.7,.4+1.2*strands,close)+c*1.3*direct*pow(band,14.)*.22*smoothstep(-.1,.3,ndl);
  }
  o+=c*.03*smoothstep(.1,-.1,L.y);
  return finish(o,v.wp);
}
@fragment fn fsNothing() -> @location(0) vec4f {return vec4f(0.);}

// What somebody keeps the sun from outside the shadow map around the car, and the dark under the soles.
struct ShadeOut {@builtin(position) pos:vec4f,@location(0) wp:vec3f,@location(1) st:vec2f,@location(2) @interpolate(flat) who:u32};
@vertex fn vsShade(@builtin(vertex_index) i:u32,@location(3) seat:u32) -> ShadeOut {
  const corner=array<vec2f,6>(vec2f(0.,-1.),vec2f(1.,-1.),vec2f(1.,1.),vec2f(0.,-1.),vec2f(1.,1.),vec2f(0.,1.));
  let g=&guests[seat]; let k=corner[i]; let L=crowd.sun.xyz; let flat_=length(L.xz); let size=(*g).at.w;
  let away=-L.xz/max(flat_,.001); let throw_=min(1.80*size*flat_/max(L.y,.12),7.)*step(.01,L.y);
  let s=mix(-.42,throw_+.25,k.x); let t=k.y*.46;
  let foot=(*g).at.xyz+vec3f(away.x*s-away.y*t,.015,away.y*s+away.x*t);
  // Pulled a little to the eye, over the bumps of a pavement.
  let d=length(foot); let near_=foot*(1.-min(.045,.05/max(d,.1)+.004));
  var o:ShadeOut; o.pos=crowd.view*vec4f(near_,1.); o.wp=foot+crowd.eye.xyz; o.st=vec2f(s,t); o.who=seat; return o;
}
@fragment fn fsShade(v:ShadeOut) -> @location(0) vec4f {
  let g=&guests[v.who]; let L=crowd.sun.xyz; let size=(*g).at.w;
  let throw_=min(1.80*size*length(L.xz)/max(L.y,.12),7.);
  let under=.42*exp(-dot(v.st,v.st)*13.);
  var a=0.;
  if(L.y>.01){
    let sc=frame.wmat*vec4f(v.wp,1.); let e=max(max(abs(sc.x),abs(sc.y)),select(0.,2.,sc.z<=0.||sc.z>=1.));
    let outside=smoothstep(.93,1.,e);
    if(outside>0.){
      let h=v.st.x/max(throw_,.05); let t=abs(v.st.y)/size; let blur=.020+.030*max(h,0.)*max(throw_,.6);
      // Two legs, a trunk with arms, a head.
      let legs=smoothstep(.075+blur,.075-blur,abs(t-.085))*smoothstep(.56,.48,h);
      let trunk=smoothstep(mix(.17,.215,smoothstep(.5,.78,h))+blur,mix(.17,.215,smoothstep(.5,.78,h))-blur,t)*smoothstep(.44,.52,h)*smoothstep(.86,.80,h);
      let head=smoothstep(.085+blur,.085-blur,length(vec2f(t,(h-.925)*1.75)));
      let body=max(max(legs,trunk),head)*smoothstep(-.03,.02,h);
      let light=sunlit(v.wp+vec3f(0.,.05,0.),vec3f(0.,1.,0.))*weatherLight(v.wp);
      let direct=dot(solar.suncol.xyz,vec3f(.3,.6,.1))*light*.92*L.y; let sky=dot(skyLight(vec3f(0.,1.,0.),1.),vec3f(.3,.6,.1));
      a=body*outside*direct/max(direct+sky,1e-5);
    }
  }
  let fade=1.-(*g).more.y; a=(1.-(1.-a)*(1.-under))*fade*smoothstep(170.,110.,length(v.wp-frame.eye.xyz));
  if(a<.004){discard;}
  return vec4f(0.,0.,0.,a);
}
