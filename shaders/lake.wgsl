@group(1) @binding(0) var cloudDome: texture_2d<f32>;
struct Lake { @location(0) place: vec4f, @location(1) form: vec4f };  // x, z, half sizes | yaw, level
struct Out { @builtin(position) pos: vec4f, @location(0) wp: vec3f, @location(1) @interpolate(flat) level: f32 };
@vertex fn vs(@builtin(vertex_index) i:u32,l:Lake) -> Out {
  var q=array<vec2f,6>(vec2f(-1.,-1.),vec2f(-1.,1.),vec2f(1.,-1.),vec2f(1.,-1.),vec2f(-1.,1.),vec2f(1.,1.));
  let c=cos(l.form.x); let s=sin(l.form.x);
  let p=q[i]*l.place.zw*1.55;
  let w=vec3f(l.place.x+c*p.x-s*p.y,l.form.y,l.place.y+s*p.x+c*p.y);
  return Out(frame.vp*vec4f(w,1.),w,l.form.y);
}
fn ripple(p:vec2f,dist:f32) -> vec2f {
  let t=solar.wind.z; let w=.10+.90*min(1.7,airAt(p).x+1.5*frontAt(p,38.));
  let dx=dpdx(p)*frame.grain.y; let dy=dpdy(p)*frame.grain.y;
  let a=textureSampleGrad(noiseMap,smp,p/9.+vec2f(t*.021,t*.013),dx/9.,dy/9.).xy-.5;
  let b=textureSampleGrad(noiseMap,smp,p.yx/3.7+vec2f(-t*.034,t*.026),dx.yx/3.7,dy.yx/3.7).xy-.5;
  let c=textureSampleGrad(noiseMap,smp,p/61.+vec2f(t*.004,-t*.005),dx/61.,dy/61.).xy-.5;
  let calm=smoothstep(-.12,.16,textureSampleLevel(noiseMap,smp,p/420.+vec2f(t*.0007,0.),1.).z-.5);
  return (a*.075+b*.045+c*.02)*w*(.25+.75*calm)/(1.+dist*.0022);
}
/** Ice grows from the shallows outwards. It carries a car where WildSurvey::frozen says so. */
fn iceCover(p:vec2f,level:f32,depth:f32) -> f32 {
  let k=smoothstep(frame.climate.z-60.,frame.climate.z+60.,level);
  if(k<=0.){return 0.;}
  if(k>=1.){return 1.;}
  let edge=textureSampleLevel(noiseMap,smp,p/23.,0.).x-.5;
  return smoothstep(0.,.12,k*1.4-.2-clamp(depth/14.,0.,1.)*(1.-k)*1.2+edge*.35);
}
/** Wind-swept lake ice: dark windows, white bubbles and drifts, long cracks. */
fn iceSheet(wp:vec3f,depth:f32,dist:f32) -> vec3f {
  let p=wp.xz; let dx=dpdx(p)*frame.grain.y; let dy=dpdy(p)*frame.grain.y;
  let a=textureSampleGrad(noiseMap,smp,p/67.,dx/67.,dy/67.);
  // Seen from the ridges the small tiles would line up: let them fade into their mean.
  let b=mix(textureSampleGrad(noiseMap,smp,p.yx/9.+a.xy*.35,dx.yx/9.,dy.yx/9.),vec4f(.5),smoothstep(180.,700.,dist));
  let d=textureSampleGrad(noiseMap,smp,p/1.6,dx/1.6,dy/1.6);
  let far=smoothstep(40.,190.,dist);
  let warp=p+(a.yz-.5)*26.+(b.xy-.5)*2.2;
  // Cracks run along the zero lines of two slow noises.
  let e=textureSampleGrad(noiseMap,smp,warp/118.,dx/118.,dy/118.).x-.5;
  let f=textureSampleGrad(noiseMap,smp,warp.yx/53.+.4,dx.yx/53.,dy.yx/53.).y-.5;
  let w=.0011+.6*fwidth(e); let w2=.0016+.6*fwidth(f);
  let crack=max((1.-smoothstep(w*.4,w*1.6,abs(e)))*min(1.,.0025/w),.75*(1.-smoothstep(w2*.4,w2*1.6,abs(f)))*min(1.,.003/w2));
  let g=textureSampleGrad(noiseMap,smp,vec2f(.83*p.x-.56*p.y,.56*p.x+.83*p.y)/283.,dx/283.,dy/283.);
  let bubbles=smoothstep(.55,.80,b.z*.6+d.x*.4);
  var c=mix(vec3f(.030,.066,.078),vec3f(.115,.165,.185),smoothstep(.3,.75,a.x*.6+b.x*.4));
  c=mix(c,vec3f(.17,.18,.17),smoothstep(1.2,.1,depth)*.6);
  c=mix(c,vec3f(.40,.47,.51),bubbles*.55);
  c=mix(c,vec3f(.55,.63,.67),crack*(.85-.35*far));
  // The wind packs the snow into long tongues and leaves the middle bare.
  let lie=whiteAt(wp.y);
  let drift=smoothstep(.60-.24*lie,.78-.20*lie,g.x*.62+mix(a.y,.5,far)*.24+b.y*.14+.32*smoothstep(3.,.2,depth))*step(.02,lie);
  c=mix(c,vec3f(.42,.445,.485)*(.80+.24*d.z+.16*b.y),drift);
  let n=normalize(vec3f((d.x-.5)*.05+(b.x-.5)*mix(.03,.22,drift),1.,(d.y-.5)*.05+(b.z-.5)*mix(.03,.22,drift)));
  let V=normalize(frame.eye.xyz-wp); let L=solar.sun.xyz;
  let sun=sunlit(wp,vec3f(0.,1.,0.))*weatherLight(wp);
  var o=c*(solar.suncol.xyz*sun*clamp(dot(n,L),0.,1.)*.9+skyLight(n,1.)+localLight(wp,n));
  var R=reflect(-V,n); R.y=max(R.y,.012); R=normalize(R);
  let F=.03+.97*pow(1.-clamp(dot(n,V),0.,1.),5.);
  o+=skyWithClouds(R,cloudDome,smp,3.6).rgb*F*(1.-drift)*.8;
  o+=solar.suncol.xyz*sun*pow(clamp(dot(n,normalize(L+V)),0.,1.),320.)*2.2*(1.-drift);
  if(dist<108.){o*=trafficContact(wp)*playerContact(wp);}
  return o;
}
/** March the survey itself for the mirrored peaks. */
fn mirrored(from_:vec3f,d:vec3f) -> vec4f {
  var t=6.; var last=0.;
  for(var i=0;i<44;i++){
    let p=from_+d*t;
    let uv=landUV(p.xz);
    if(any(uv<vec2f(0.001))||any(uv>vec2f(.999))||p.y>1900.){return vec4f(0.);}
    let wood=textureSampleLevel(ecoMap,edgeSmp,uv,1.).z;
    let y=landHeight(vec2i((p.xz-LAND0)/CELL))+wood*13.;
    if(p.y<y){
      var a=last; var b=t;
      for(var k=0;k<5;k++){
        let m=.5*(a+b); let q=from_+d*m; let v=landUV(q.xz);
        if(q.y<landHeight(vec2i((q.xz-LAND0)/CELL))+textureSampleLevel(ecoMap,edgeSmp,v,1.).z*13.){b=m;}else{a=m;}
      }
      let q=from_+d*b; let v=landUV(q.xz);
      let e=textureSampleLevel(ecoMap,edgeSmp,v,0.); let e2=textureSampleLevel(ecoMap2,edgeSmp,v,0.);
      let s=textureSampleLevel(landNormal,edgeSmp,v,1.).xy*2.-1.;
      var n=normalize(vec3f(s.x,sqrt(max(.01,1.-dot(s,s))),s.y));
      let slope=length(s)/max(.05,n.y);
      var c=mix(vec3f(.075,.09,.03),mix(vec3f(.16,.155,.15),vec3f(.25,.225,.20),e2.y),smoothstep(.6,1.05,slope));
      let wood2=smoothstep(.2,.5,e.z);
      let broad=mix(mix(vec3f(.034,.046,.018),vec3f(.083,.046,.016),frame.season.y*.8),vec3f(.050,.042,.035),frame.season.z*.8);
      c=mix(seasonal(c,q.y),mix(broad,vec3f(.020,.032,.017),smoothstep(520.,760.,q.y)),wood2);
      n=normalize(mix(n,vec3f(0.,1.,0.),wood2*.5));
      c=mix(c,vec3f(.8,.84,.9),smoothstep(.45,.6,coldAt(e2.x,q.y)*.8)*(1.-.45*wood2));
      let L=solar.sun.xyz;
      c*=solar.suncol.xyz*clamp(dot(n,L),0.,1.)*mountainSun(q+vec3f(0.,2.,0.))*.9+skyLight(n,e.w);
      return vec4f(aerial(c,frame.eye.xyz,q),1.);
    }
    last=t; t*=1.17; t+=2.;
  }
  return vec4f(0.);
}
@fragment fn fs(v:Out) -> @location(0) vec4f {
  let ground=landAt(v.wp.xz);
  let depth=v.level-ground;
  if(depth<-.01||textureSampleLevel(ecoMap2,edgeSmp,landUV(v.wp.xz),0.).w<.32){discard;}
  let dist=distance(frame.eye.xyz,v.wp);
  let frozen=iceCover(v.wp.xz,v.level,depth);
  if(frozen>.995){return vec4f(finish(iceSheet(v.wp,depth,dist),v.wp).rgb,1.);}
  let wash=washAt(v.wp.xz)*(1.-frozen);
  let r=ripple(v.wp.xz,dist)+drops(v.wp.xz,weatherAt(v.wp.xz).x,dist)*.10+wash.xy;
  let n=normalize(vec3f(r.x,1.,r.y));
  let V=normalize(frame.eye.xyz-v.wp);
  var R=reflect(-V,n); R.y=max(R.y,.012); R=normalize(R);
  let F=.02+.98*pow(1.-clamp(dot(n,V),0.,1.),5.);
  var sky=skyWithClouds(R,cloudDome,smp,1.5).rgb;
  let m=mirrored(v.wp+vec3f(0.,.2,0.),R);
  let mirror=mix(sky,m.rgb,m.a);
  let sun=sunlit(v.wp,vec3f(0.,1.,0.))*weatherLight(v.wp);
  // Karst water: clear over white tufa at the edge, turquoise on the shelf, a deep blue eye in the middle.
  let path=depth/max(.25,V.y);
  let clear=exp(-path*vec3f(.48,.105,.095));
  let body=mix(vec3f(.013,.158,.146),vec3f(.004,.076,.112),smoothstep(2.,19.,depth))*(solar.suncol.xyz*sun*clamp(solar.sun.y*1.3+.15,0.,1.)*.55+solar.skyamb.xyz*.7);
  var c=body*(1.-clear.y*.75);
  let H=normalize(solar.sun.xyz+V);
  let glint=pow(clamp(dot(n,H),0.,1.),900.)*22.*sun;
  let foam=smoothstep(.16,.0,depth+.05*sin(frame.eye.w*.8+v.wp.x*.3+v.wp.z*.21))*.22*textureSampleLevel(noiseMap,smp,v.wp.xz/1.9,0.).x;
  let alpha=clamp(1.-clear.z*.9,0.,1.);
  let opacity=clamp(max(max(alpha,F),wash.z)*smoothstep(-.01,.10,depth),0.,1.);
  c=mix(c,mirror,F)+solar.suncol.xyz*glint*F*6.+foam*(solar.skyamb.xyz+solar.suncol.xyz*sun*.4);
  c=mix(c,vec3f(.72,.84,.87)*(solar.skyamb.xyz+solar.suncol.xyz*sun*.72),wash.z);
  if(frozen>.004){return vec4f(finish(mix(c,iceSheet(v.wp,depth,dist),frozen),v.wp).rgb,max(opacity,frozen));}
  let o=finish(c,v.wp);
  return vec4f(o.rgb,opacity);
}
