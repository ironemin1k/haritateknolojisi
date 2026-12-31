@group(1) @binding(1) var swatches: texture_2d<f32>;
struct P {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f,
  @location(1) n: vec3f,
  @location(2) @interpolate(flat) c: vec4f,        // colour of the ground there, wet
  @location(3) @interpolate(flat) kind: u32,
  @location(4) @interpolate(flat) seed: f32,
  @location(5) q: vec2f,
};
const BODY=array<vec3f,12>(vec3f(0.,1.,0.),vec3f(.894,.447,0.),vec3f(.276,.447,.851),vec3f(-.724,.447,.526),vec3f(-.724,.447,-.526),vec3f(.276,.447,-.851),
  vec3f(.724,-.447,.526),vec3f(-.276,-.447,.851),vec3f(-.894,-.447,0.),vec3f(-.276,-.447,-.851),vec3f(.724,-.447,-.526),vec3f(0.,-1.,0.));
const SIDES=array<vec3u,20>(vec3u(0,2,1),vec3u(0,3,2),vec3u(0,4,3),vec3u(0,5,4),vec3u(0,1,5),vec3u(1,2,6),vec3u(2,3,7),vec3u(3,4,8),vec3u(4,5,9),vec3u(5,1,10),
  vec3u(6,2,7),vec3u(7,3,8),vec3u(8,4,9),vec3u(9,5,10),vec3u(10,1,6),vec3u(11,6,7),vec3u(11,7,8),vec3u(11,8,9),vec3u(11,9,10),vec3u(11,10,6));
fn spun(p:vec3f,axis:vec3f,a:f32) -> vec3f {let c=cos(a); return p*c+cross(axis,p)*sin(a)+axis*dot(axis,p)*(1.-c);}
fn colourOf(i:u32) -> vec4f {return textureLoad(swatches,vec2u(i%SWATCH,i/SWATCH),0);}
fn lump(k:u32,s:f32,kind:u32) -> vec3f {
  let h=fract(sin(f32(k)*vec3f(12.99,78.23,39.35)+s*vec3f(91.7,37.1,61.3))*4375.85);
  let rough=select(select(.24,.62,kind==1u),.42,kind==5u||kind==4u);                      // corners on a stone, a ragged clod, a smooth drop of mud
  return BODY[k]*(1.-rough*.5+rough*h.x)+(h-.5)*rough*.55;
}
@vertex fn vsBit(@builtin(instance_index) i:u32,@builtin(vertex_index) v:u32) -> P {
  let b=bits[i]; let kind=u32(b.from_.w); let seed=fract(b.from_.w); let r=b.at.w; var o:P; o.kind=kind; o.seed=seed; o.c=colourOf(i); o.q=vec2f(0.);
  let axis=normalize(vec3f(sin(seed*91.),cos(seed*57.),sin(seed*33.+1.))+vec3f(.001)); let a=b.turn.x; let flat_=b.turn.y;
  var p:vec3f; var n:vec3f;
  if(kind==2u||kind==6u){
    // A blade or a leaf: a strip bent along its length, three quads long.
    if(v>=18u){o.pos=vec4f(0.,0.,-2.,1.); return o;}
    let s=v/6u; let m=v%6u; var sx=array<f32,6>(-1.,1.,-1.,1.,1.,-1.); var sy=array<f32,6>(0.,0.,1.,0.,1.,1.);
    let t=(f32(s)+sy[m])/3.; let wide=select(.055*(1.-t*.9),.34*sin(3.1416*clamp(t,.03,.97))*(.7+.5*seed),kind==6u); let bow=(seed-.5)*1.2;
    p=vec3f((t-.5)*1.,sin(t*3.1)*bow*.22,sx[m]*wide)*r; n=normalize(vec3f(-cos(t*3.1)*bow*.6,1.,0.)); o.q=vec2f(t,sx[m]);
    p=mix(spun(p,axis,a),spun(p,vec3f(0.,1.,0.),a),flat_); n=normalize(mix(spun(n,axis,a),vec3f(0.,1.,0.),flat_));
  }else{
    let f=SIDES[v/3u]; let q=array<vec3f,3>(lump(f.x,seed,kind),lump(f.y,seed,kind),lump(f.z,seed,kind));
    p=q[v%3u]; n=normalize(cross(q[1]-q[0],q[2]-q[0])); if(dot(n,q[0]+q[1]+q[2])<0.){n=-n;}
    if(kind==5u||kind==4u){n=normalize(mix(n,normalize(p),.85));}
    let shape=select(vec3f(1.+.6*seed,.55+.4*fract(seed*7.),.8),vec3f(1.),kind==5u); p*=shape; n=normalize(n/shape);
    p=spun(p,axis,a); n=spun(n,axis,a);
    // Mud is drawn out along its flight and lies as a splash where it lands. Everything small and fast smears a little.
    let speed=length(b.going.xyz); if(speed>.5){let d=b.going.xyz/speed; let long=1.+select(.05,.10+.55*seed*seed,kind==5u)*speed+select(0.,.0011*speed/max(r,.002),kind==3u); p+=d*dot(d,p)*(long-1.);}
    p*=mix(vec3f(1.),select(vec3f(1.05,.72,1.05),vec3f(1.9,.22,1.9),kind==5u),flat_); p*=r;
  }
  o.wp=b.at.xyz+p; o.n=n; o.pos=frame.vp*vec4f(o.wp,1.); return o;
}
@fragment fn fsBit(v:P) -> @location(0) vec4f {
  let V=normalize(frame.eye.xyz-v.wp); var N=normalize(v.n); if(dot(N,V)<0.){N=-N;} let L=solar.sun.xyz; let H=normalize(L+V);
  let own=fract(sin(v.seed*vec3f(127.1,311.7,74.7))*4375.85); var c=v.c.rgb; let grey=dot(c,vec3f(.3,.5,.2)); var gloss=v.c.a*.6; var through=0.;
  switch(v.kind){
    case 0u:{c=mix(c,mix(vec3f(grey)*1.15,textureSampleLevel(groundMap,smp,v.wp.xz,TRACK,9.).rgb*STONE,.6),.62)*(.62+.85*own.x);}          // a stone is a stone, dusted with its earth
    case 1u:{c*=(.62+.55*own.x)*mix(vec3f(1.),vec3f(.86,.74,.62),.55*own.y);}
    case 2u:{c=mix(c*1.25,vec3f(.12,.17,.045)*(.7+.9*own.x),.62)*mix(.8,1.25,v.q.x); through=.5;}
    case 3u:{c*=1.05+.4*own.x;}
    case 4u:{c=vec3f(.78,.82,.88); through=.35;}
    case 5u:{c*=.62+.45*own.x; gloss=.22;}
    default:{c=mix(c*1.3,vec3f(.21,.125,.050)*(.6+.9*own.x),.6); through=.4;}
  }
  let sun=sunlit(v.wp+N*.02,N)*weatherLight(v.wp); let lit=mix(clamp(dot(N,L),0.,1.),.5+.5*dot(N,L),.25+.5*through)*sun;
  c*=mix(1.,.55,v.c.a*f32(v.kind<2u));
  var o=c*(solar.suncol.xyz*lit*.92+skyLight(N,.8)+localLight(v.wp,N)+solar.suncol.xyz*sun*through*.35*pow(clamp(dot(-V,L),0.,1.),2.));
  o+=(solar.suncol.xyz*sun*pow(clamp(dot(N,H),0.,1.),60.)*.8+solar.skyamb.xyz*.10*pow(1.-clamp(dot(N,V),0.,1.),4.))*gloss;
  return finish(o,v.wp);
}
// ---- dust
struct C {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f,
  @location(1) q: vec2f,
  @location(2) @interpolate(flat) c: vec3f,
  @location(3) @interpolate(flat) much: f32,
  @location(4) @interpolate(flat) seed: f32,
  @location(5) @interpolate(flat) mid: vec3f,
  @location(6) @interpolate(flat) turn: vec2f,     // spin, age
  @location(7) @interpolate(flat) sun: f32,
  @location(8) @interpolate(flat) r: f32,
};
const CLOUDS=3500u;                                                                      // their row begins behind the pieces (Spray::most)
@vertex fn vsDust(@builtin(instance_index) i:u32,@builtin(vertex_index) v:u32) -> C {
  let b=bits[i]; var o:C; let q=vec2f(select(-1.,1.,v==1u||v==2u||v==4u),select(-1.,1.,v==2u||v==4u||v==5u)); let r=b.at.w;
  let f=normalize(b.at.xyz-frame.eye.xyz); let right=normalize(cross(f,vec3f(0.,1.,0.))+vec3f(1e-5)); let up=cross(right,f);
  // Fast dust is a ribbon along its way, slow dust a ball.
  let run=b.going.xyz; let along=vec2f(dot(run,right),dot(run,up)); let speed=length(along); var d=q; if(speed>.4){let e=along/speed; d+=e*dot(e,q)*min(.9,speed*.10);}
  o.mid=b.at.xyz; o.wp=b.at.xyz+(right*d.x+up*d.y)*r; o.q=q; o.r=r; o.much=b.going.w*smoothstep(.5,1.8,distance(b.at.xyz,frame.eye.xyz)); o.seed=fract(b.from_.w); o.turn=b.turn.xz;
  let c=colourOf(i).rgb; let grey=dot(c,vec3f(.34,.42,.24));
  let snowCloud=u32(b.from_.w)==9u;
  o.c=select(mix(c,vec3f(grey)*vec3f(1.12,1.,.86),.35)*1.42+vec3f(.052,.047,.040),vec3f(.82,.87,.95),snowCloud);
  o.sun=mountainSun(b.at.xyz)*weatherLight(b.at.xyz)*mix(.35,1.,sunlit(b.at.xyz+vec3f(0.,.3,0.),vec3f(0.,1.,0.))); o.pos=frame.vp*vec4f(o.wp,1.); return o;
}
@fragment fn fsDust(v:C) -> @location(0) vec4f {
  let d=length(v.q); if(d>1.||v.much<.004){discard;}
  // Billows: two layers of noise turn against each other and eat into the ball from its rim as it ages.
  let a=v.turn.x; let ca=cos(a); let sa=sin(a); let p=vec2f(ca*v.q.x-sa*v.q.y,sa*v.q.x+ca*v.q.y)*.5; let s=v.seed*17.;
  let n1=textureSampleLevel(noiseMap,smp,p*.34+vec2f(s,s*1.7)+v.turn.y*.05,1.); let n2=textureSampleLevel(noiseMap,smp,p*.95+vec2f(s*2.3,s)-v.turn.y*.09,1.);
  let n=n1.x*.62+n2.y*.38; let body=sqrt(max(0.,1.-d*d));
  var k=smoothstep(.10,.75,body*1.05+(n-.5)*1.7-.20-.30*v.turn.y); if(k<.004){discard;}
  // It lies on the ground without a line.
  k*=smoothstep(-.02,.10+.35*v.r,v.wp.y-landAt(v.wp.xz)+.12);
  let f=normalize(v.wp-frame.eye.xyz); let right=normalize(cross(f,vec3f(0.,1.,0.))+vec3f(1e-5)); let up=cross(right,f); let L=solar.sun.xyz;
  let N=normalize(right*(v.q.x+(n1.y-.5)*1.3)+up*(v.q.y+(n1.z-.5)*1.3)-f*(body+.25)); let mu=dot(f,L);
  let shade=mix(.42,1.,smoothstep(-.7,.8,dot(N,L)))*mix(.62,1.,smoothstep(-.8,.5,v.q.y)); let ahead=.75+1.5*pow(clamp(mu,0.,1.),5.);        // light comes through towards the sun
  let c=v.c*(solar.suncol.xyz*v.sun*shade*ahead*.62+skyLight(mix(N,vec3f(0.,1.,0.),.5),.9)+localLight(v.wp,N)*.8);
  let o=finish(c,v.wp); return vec4f(o.rgb,clamp(k*v.much*.80,0.,.92));
}
