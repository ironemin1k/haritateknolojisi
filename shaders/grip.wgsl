// The glove is solid cabin geometry with the same car transform, depth
// test, atmospheric light and exposure as the instruments and wheel.
struct GripOut {
  @builtin(position) pos:vec4f,
  @location(0) normal:vec3f,
  @location(1) local:vec3f,
  @location(2) uv:vec3f,
  @location(3) @interpolate(flat) panel:u32,
};
@vertex fn vsGrip(@location(0) v:vec4u,@builtin(instance_index) id:u32) -> GripOut {
  let zw=unpack2x16snorm(v.y);
  let position=vec3f(unpack2x16snorm(v.x),zw.x)*4.;
  let normal=vec3f(zw.y,unpack2x16snorm(v.z));
  let trim=unpack4x8unorm(v.w);
  let basis=cars[id].slot[0];
  let local=basis*vec4f(position,1.);
  return GripOut(fleet.view[0]*local,(basis*vec4f(normal,0.)).xyz,local.xyz,
                 vec3f(trim.xy*2.-1.,trim.z),v.w>>24u);
}
fn sew(value:f32,w:f32) -> f32 {
  let aa=max(.0002,fwidth(value)*.57);
  return 1.-smoothstep(w-aa,w+aa,abs(value));
}
@fragment fn fsGrip(v:GripOut) -> @location(0) vec4f {
  let wp=frame.eye.xyz+v.local;
  enter(wp);
  let V=normalize(-v.local);
  let N=normalize(v.normal);
  let face=clamp(dot(N,V),0.,1.);
  let t=v.uv.z;
  let x=v.uv.x;
  let y=v.uv.y;
  let id=v.panel;
  let palm=id==0u;
  let sleeve=id==8u;
  let fabric=vec3f(.031,.040,.056);
  let suede=vec3f(.015,.018,.023);
  let leather=vec3f(.074,.083,.095);
  let amber=vec3f(.72,.175,.025);
  let chalk=vec3f(.40,.431,.437);
  let size=select(27.,62.,sleeve);
  let coord=vec2f(atan2(y,x+.00001)*size*.26,t*size);
  let soft=1.-smoothstep(.18,.84,length(fwidth(coord)));
  let weave=sin((coord.x+coord.y)*6.28)*sin((coord.x-coord.y)*6.28)*soft;
  let fleck=textureSampleLevel(noiseMap,smp,coord*.009,1.7).zy;
  let cotton=.91+.11*weave+.16*fleck.x;
  var base=fabric;
  var trim=0.;
  var seam=0.;
  var shade=1.;
  var rough=.6;
  if(palm){
    let pip=abs(x-.05)+.64*abs(t-.48);
    base=mix(fabric,leather,smoothstep(.6,.72,pip));
    seam=sew(pip-.69,.015);
    let stripe=t+.14*abs(x-.02);
    trim=max(sew(stripe-.55,.027),sew(stripe-.628,.012))*(1.-smoothstep(.64,.76,abs(x)));
    base=mix(base,amber,trim);
    let edge=sew(stripe-.68,.009)*(1.-smoothstep(.46,.59,abs(x)));
    base=mix(base,chalk,edge);
    shade=.62+.38*smoothstep(.0,.28,t)*(1.-smoothstep(.64,.94,t));
  }else if(id<6u){
    let joint=min(abs(t-.29),abs(t-.68));
    let pad=smoothstep(.025,.055,joint)*(1.-smoothstep(.80,.94,t));
    base=mix(fabric,leather,pad);
    let side=sew(abs(x)-.82,.049);
    seam=select(max(side,sew(joint-.049,.008)),side*.64,id==5u);
    let back=1.-smoothstep(.58,.83,abs(x));
    trim=sew(t-.224,.015)*back;
    if(id==5u){
      let arc=t-.053*x*x;
      let fold=sew(arc-.54,.031);
      let piping=sew(arc-.324,.013)*back;
      base=mix(fabric,suede,smoothstep(.12,.76,t));
      base=mix(base,leather,smoothstep(.56,.65,arc)*back);
      base=mix(base,amber,piping);
      base*=1.-.42*fold;
      seam=max(side*.56,sew(arc-.63,.009)*back);
    }else{base=mix(base,amber,trim);}
    shade=(1.-.44*pow(abs(x),4.))*(.35+.65*smoothstep(0.,.19,t))*(1.-.35*smoothstep(.49,.83,t));
  }else if(id==6u){
    base=suede;
    seam=max(sew(t-.08,.009),sew(t-.82,.012));
    shade=.67;
  }else if(id==7u){
    base=mix(fabric,leather,.42);
    seam=sew(abs(t-.5)-.18,.016);
    base=mix(base,amber,sew(t-.51,.038));
    rough=.4;
  }else{
    let piping=sew(abs(x)-.64,.036);
    base=mix(suede,leather*.74,smoothstep(.58,.63,abs(x)));
    base=mix(base,amber,piping);
    seam=sew(abs(x)-.56,.013);
    shade=.72+.18*sin(t*38.+x*1.7)+.07*sin(t*73.+y*3.);
  }
  let thread=mix(.12,.61,smoothstep(.1,.4,fract(coord.y*1.43+coord.x*.23)));
  base=mix(base,chalk*.72,seam*thread);
  let sun=sunlit(wp+.008*N,N)*weatherLight(wp)*(1.-cave);
  let L=solar.sun.xyz;
  let H=normalize(L+V);
  let fresnel=pow(1.-face,3.);
  let sky=mix(groundTone()*.86,skyTone(),clamp(.57+.43*N.y,0.,1.));
  let glow=vec3f(.021,.025,.031)+sky*(.71+.67*face);
  let direct=solar.suncol.xyz*max(0.,dot(N,L))*sun;
  let spec=pow(max(.0,dot(N,H)),mix(128.,24.,rough));
  let softRim=sky*(.016+.047*fresnel)*(.78+.41*fleck.y);
  let lit=base*cotton*(glow+direct*.58)+softRim*.55+direct*spec*select(.036,.006,sleeve);
  return vec4f(lit*shade,2.+log(max(1.,length(v.local))));
}
