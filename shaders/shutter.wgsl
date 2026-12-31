// The blur of an open shutter at the full size, once the upscaler is done: it wants sharp pictures to gather.
// The same as in the recorded frame, only that colour and distance come from two pictures of different size.
struct Shutter {
  last: mat4x4f, own: mat4x4f, ownLast: mat4x4f, palA: mat4x4f, palB: mat4x4f,
  cam: vec4f, fwd: vec4f, right: vec4f, up: vec4f, // w: half the view at one metre, how long it is open, 1/exposure
};
@group(0) @binding(0) var<uniform> u: Shutter;
@group(0) @binding(1) var sharp: texture_2d<f32>;
@group(0) @binding(2) var deep: texture_2d<f32>; // the distance in its alpha
@group(0) @binding(3) var smp: sampler;
@vertex fn vs(@builtin(vertex_index) i:u32)->@builtin(position) vec4f{
  return vec4f(f32((i<<1u)&2u)*2.-1.,1.-f32(i&2u)*2.,0.,1.);
}
fn deepAt(uv:vec2f)->f32{
  let n=vec2f(textureDimensions(deep));
  return textureLoad(deep,vec2i(clamp(uv*n,vec2f(0.),n-1.)),0).a;
}
fn at(uv:vec2f)->vec4f{return vec4f(max(textureSampleLevel(sharp,smp,uv,0.).rgb,vec3f(0.))*u.up.w,deepAt(uv));}
fn towards(uv:vec2f)->vec3f{
  let n=vec2f(uv.x*2.-1.,1.-uv.y*2.);
  return normalize(u.fwd.xyz+u.right.xyz*n.x*u.cam.w+u.up.xyz*n.y*u.fwd.w);
}
fn onCar(wp:vec3f,inv:mat4x4f)->bool{
  let l=(inv*vec4f(wp,1.)).xyz;
  return abs(l.x)<2.36&&l.y>.05&&l.y<1.3&&abs(l.z)<select(1.1,1.02,l.y<.5);
}
fn riding(wp:vec3f)->bool{return onCar(wp,u.own)||onCar(wp,u.palA)||onCar(wp,u.palB);}
fn seenAt(q:vec4f)->vec2f{return vec2f(q.x/q.w*.5+.5,.5-q.y/q.w*.5);}
@fragment fn fs(@builtin(position) pos:vec4f)->@location(0) vec4f{
  let res=vec2f(textureDimensions(sharp));
  let small=vec2f(textureDimensions(deep));
  let p=pos.xy; let uv=p/res;
  let c=at(uv);
  let amount=u.right.w;
  if(amount<=0.){return c;}
  var dist=20000.;
  if(c.a>1.5){dist=exp(c.a-2.);}
  let dir=towards(uv);
  let wp=u.cam.xyz+dir*dist;
  var q=u.last*vec4f(wp,1.);
  // the camera travels with the car, so the car stays sharp while the world streams past
  var mine=dist<60.&&riding(wp);
  if(mine){q=u.ownLast*vec4f(wp,1.);}
  else{
    for(var k=0;k<4;k++){
      let o=vec2f(f32((k&1)*2-1),f32((k>>1u)*2-1))*.8/small;
      let e=deepAt(uv+o);
      if(e<1.5||e>6.1){continue;}
      let ep=u.cam.xyz+towards(uv+o)*exp(e-2.);
      if(riding(ep)){mine=true; q=u.ownLast*vec4f(ep,1.); break;}
    }
  }
  let grain=fract(52.9829189*fract(dot(p,vec2f(.06711056,.00583715))));
  // whatever is nearer than this smears past its own outline and lies over it like a thin veil
  let w0=u.last*vec4f(u.cam.xyz+dir*min(dist*.6,3.2),1.);
  var veil=vec4f(0.);
  if(w0.w>0.){
    var sweep=(uv-seenAt(w0))*amount;
    let sl=length(sweep);
    if(sl>.12){sweep*=.12/sl;}
    let long=min(sl,.12);
    if(long*res.x>2.5){
      for(var i=0;i<16;i++){
        let to=uv+sweep*((f32(i)+grain)/16.-.5);
        let e=at(to);
        if(e.a<1.5||exp(e.a-2.)>min(dist*.8,dist-.5)){continue;}
        let ep=u.cam.xyz+towards(to)*exp(e.a-2.);
        if(riding(ep)){continue;}
        // does this bit of it really pass over here while the shutter is open?
        let b=u.last*vec4f(ep,1.);
        let run=min(length(to-seenAt(b))*amount,.12);
        if(b.w>0.&&length(to-uv)<run*.5){veil+=vec4f(e.rgb/(1.+.35*max(e.r,max(e.g,e.b))),1.)*min(long/16./run,1.);}
      }
    }
  }
  if(veil.a>0.){let m=max(veil.r,max(veil.g,veil.b))/veil.a; veil=vec4f(veil.rgb/max(1.-.35*m,.1),veil.a);}
  if(veil.a>1.){veil/=veil.a;}
  let still=vec4f(c.rgb*(1.-veil.a)+veil.rgb,c.a);
  if(q.w<=0.){return still;}
  var v=(uv-seenAt(q))*amount;
  if(!mine){
    // Keep the driver's forward road gaze crisp at speed; peripheral edges retain motion sensation.
    let gaze=length((uv-vec2f(.5,.58))*vec2f(1.,1.35));
    let roadGaze=(1.-smoothstep(.04,.38,max(0.,dir.y+.03)))*(1.-smoothstep(.16,.66,gaze));
    v*=mix(.68,.14,roadGaze);
    let maxSpan=mix(.048,.010,roadGaze);
    let lv=length(v);
    if(lv>maxSpan){v*=maxSpan/lv;}
  }
  let len=length(v);
  if(len>.08){v*=.08/len;}
  if(len*res.x<1.){return still;}
  var sum=vec3f(0.); var wsum=0.;
  for(var i=0;i<24;i++){
    let to=uv+v*((f32(i)+grain)/24.-.5);
    let e=at(to);
    var w=1.;
    if(!mine&&e.a>1.5&&exp(e.a-2.)<dist*.8-.5){w=0.;}
    else if(!mine&&e.a>1.5&&e.a<6.1){
      // the streaks run behind the car, never out of it; what passes in front of it does smear over it
      if(exp(e.a-2.)<dist&&riding(u.cam.xyz+towards(to)*exp(e.a-2.))){w=0.;}
    }
    // one burning lamp in the row must not decide the whole smear
    w/=1.+.35*max(e.r,max(e.g,e.b));
    sum+=e.rgb*w; wsum+=w;
  }
  if(wsum<.02){return still;}
  return vec4f(sum/wsum*(1.-veil.a)+veil.rgb,c.a);
}
