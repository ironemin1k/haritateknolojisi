@group(1) @binding(7) var beyondGlass: texture_2d<f32>;

// Surface normal and coverage from a height field in car coordinates. The
// two halves of the screen have separate layers, including when paused.
fn filmAt(uv:vec2f,layer:i32) -> vec3f {
  let texel=1./vec2f(textureDimensions(bodyRain));
  let radius=max(texel*.72,min(texel*2.,fwidth(uv)*.46));
  let a=vec2f(radius.x,0.); let b=vec2f(0.,radius.y);
  let h=textureSampleLevel(bodyRain,edgeSmp,uv,layer,0.).x;
  let l=textureSampleLevel(bodyRain,edgeSmp,uv-a,layer,0.).x;
  let r=textureSampleLevel(bodyRain,edgeSmp,uv+a,layer,0.).x;
  let t=textureSampleLevel(bodyRain,edgeSmp,uv+b,layer,0.).x;
  let d=textureSampleLevel(bodyRain,edgeSmp,uv-b,layer,0.).x;
  let lod=max(fwidth(uv.x)/texel.x,fwidth(uv.y)/texel.y);
  return vec3f(clamp(vec2f(l-r,d-t)*1.36,vec2f(-1.),vec2f(1.)),smoothstep(.008,.32,.52*h+.12*(l+r+t+d)))*(1.-smoothstep(4.,11.,lod));
}
fn sideFilm(p:vec3f,n:vec3f,c:CarData) -> vec3f {
  let flank=abs(n.z)>.62;
  let region=select(0.,select(1.,2.,p.z>0.),flank);
  let side=select(.5+.5*p.z/c.shellFilm.z,1.-(c.shellFilm.x-p.x)/c.shellFilm.y,flank);
  let st=vec2f(side,clamp(p.y/c.size.y,.01,.99));
  let uv=vec2f(st.x,(2048.+512.*(region+st.y))/3584.);
  return filmAt(uv,i32(c.shellFilm.w)-1);
}
fn bladeOn(q:vec2f,b:vec4f) -> vec2f {
  let axis=vec2f(cos(b.w),sin(b.w));
  let local=q-b.xy;
  let along=dot(local,axis);
  let across=dot(local,vec2f(-axis.y,axis.x));
  let u=clamp((along-.05)/(b.z-.05),0.,1.);
  let err=max(.0005,.59*fwidth(across));
  let lip=abs(across)-.0053;
  let rubber=max(lip,max(.050-along,along-b.z));
  let stem=across+.019*sin(5.85*u);
  let arm=max(abs(stem)-mix(.009,.004,u),max(-along,along-b.z*.57));
  let hinge=length(vec2f(along-.55*b.z,across*1.45))-.019;
  let fork=max(abs(abs(across)-.010+.029*abs(u-.5))-.0018,abs(u-.50)-.31);
  let k=1.-smoothstep(-err,err,min(min(rubber,arm),min(fork,hinge)));
  let rim=1.-smoothstep(.0002,.0014+err,min(abs(across-.0039),abs(hinge+.002)));
  return vec2f(k,k*rim);
}

// A curved water/air interface in front of a thin window. Use the same
// frame's resolved HDR background. Texture dimensions include the active
// viewport's resolution scale, including each seat in a two-player race.
fn transmitted(pixel:vec2f,gradient:vec2f) -> vec3f {
  let size=vec2f(textureDimensions(beyondGlass));
  let uv=pixel/size;
  let n=normalize(vec3f(gradient.x,-gradient.y,1.03));
  let outgoing=refract(vec3f(0.,0.,-1.),n,1./1.333);
  let bending=outgoing.xy*vec2f(size.y/size.x,1.)*.168;
  let focus=textureSampleLevel(beyondGlass,edgeSmp,uv+bending,0.).rgb;
  let far=textureSampleLevel(beyondGlass,edgeSmp,uv+bending*1.18,0.).rgb;
  let near_=textureSampleLevel(beyondGlass,edgeSmp,uv+bending*.82,0.).rgb;
  return .62*focus+.19*(near_+far);
}

// Faults are stable in the undeformed panel. Adjacent rays terminate at
// different distances. Connect a subset by angular cracks that end exactly
// on the two successive rays, then fork the longer rays partway along.
fn fault(index:f32,seed:f32,size:f32,r:f32) -> vec4f {
  let id=(index+16.)%16.;
  let rand=hash3(vec3f(id,seed,7.));
  let end=size*(.16+.97*pow(.5+.5*rand.y,1.72));
  let joint=clamp((r/end-.23)*2.4,0.,1.);
  let skew=rand.x*.24*joint-.18*rand.y*smoothstep(.42,.83,r/end);
  return vec4f(index+.5+.312*rand.x-skew,end,rand.z,id);
}
fn fractureStar(point:vec2f,energy:f32,seed:f32,px:f32) -> f32 {
  let power=clamp(energy,.0,.9);
  let size=.068+power*1.12;
  let r=length(point);
  if(r>size*1.16){return 0.;}
  let grain=soft3(vec3f(point*133.,seed+5.));
  let buckle=soft3(vec3f(point*29.,seed));
  let p=point+(.00113*grain.xy+.0053*buckle.xy)*smoothstep(.0,.053,r);
  let count=16.;
  let sector=fract(atan2(p.y,p.x+.000001)/6.2831853+seed)*count;
  let index=floor(sector);
  let ray=fault(index,seed,size,r);
  let lower=sector<ray.x;
  let adjacent=fault(index+select(1.,-1.,lower),seed,size,r);
  let a=select(ray,adjacent,lower); let b=select(adjacent,ray,lower);
  let ratio=clamp((sector-a.x)/max(.01,b.x-a.x),0.,1.);
  let chosen=select(a,b,ratio>.5);
  let end=chosen.y;
  let offset=(sector-chosen.x)*r*.3927;
  let aa=max(.00016,px*.64);
  let width=.00011+.0003*power+.00038*max(0.,1.-r/end);
  let spoke=(1.-smoothstep(width-aa,width+aa,abs(offset)))*(1.-smoothstep(end*.82,end,r));
  let splitAt=end*(.45+.24*chosen.z);
  let forkDist=abs(offset-(r-splitAt)*(.185+.123*chosen.z));
  let branch=(1.-smoothstep(.00002,.00037+aa,forkDist))*smoothstep(splitAt-.001,splitAt,r)
             *(1.-smoothstep(.80*end,end,r));
  // In a chord the radius is shorter between the two spoke endpoints.
  let chord=1.+ratio*(1.-ratio)*.083*(b.x-a.x)*(b.x-a.x);
  let crossAt=log2(1.+length(p)*chord/.010)*2.7-1.18*mix(a.z,b.z,ratio)+.058*grain.z;
  let shift=abs(fract(crossAt)-.5)*(.02+r)*.341;
  let band=hash3(vec3f(a.w,floor(crossAt),seed)).x;
  let web=(1.-smoothstep(.00013,.00075+aa,shift))*step(.0,ratio)*step(ratio,1.)
          *step(-.21,band)*(1.-smoothstep(.28,.69,r/min(a.y,b.y)));
  let grit=hash3(vec3f(floor(p*1300.),seed)).z;
  let chips=(1.-smoothstep(.001,.020+.045*power,r+.009*grain.x))*(.56+.26*grain.z+.23*grit);
  let fine=max(spoke,max(.69*branch,web*.84))*min(1.,.00135/px);
  return max(fine*(.78+.17*grain.x+.08*grit),chips)*smoothstep(.05,.18,power);
}

fn fractures(v:CarOut,c:CarData) -> f32 {
  let along=abs(v.ln.z)>.62;
  let face=select(select(3,0,v.lp.x>c.middle.x-.1),select(2,1,v.lp.z<0.),along);
  let base=wreckOf(c)+304+2*face;
  let px=max(.00025,max(length(dpdx(v.lp)),length(dpdy(v.lp))));
  var strength=0.;
  for(var i=0;i<2;i++){
    let mark=wrecks[base+i];
    if(mark.w<=.05){continue;}
    let d=v.lp-mark.xyz;
    let point=select(vec2f(d.z,sign(d.y)*length(d.xy)),vec2f(d.x,d.y),along);
    strength=max(strength,fractureStar(point,mark.w,dot(mark.xyz,vec3f(7.1,11.7,23.9)),px));
  }
  return strength;
}
