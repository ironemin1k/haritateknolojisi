// 5 cm samples covering a smaller window in each player's height field.
// Decode in the wheel's frame before interpolating: neither angles nor
// tread phase are linear at the wrap, and two tracks may intersect.
@group(0) @binding(28) var treadMap: texture_2d_array<f32>;

struct Stamp {
  uv:vec2f, tangent:vec2f, width:f32, bite:f32
};
fn tyreStamp(ij:vec2i,p:vec2f) -> Stamp {
  let tile=ij&vec2i(1023);
  let t=round(textureLoad(treadMap,tile,i32(frame.relief.z+.5),0)*255.);
  let dir=t.z*(6.283185307/256.);
  let along=vec2f(cos(dir),sin(dir));
  let offset=(p-vec2f(ij))*.05;
  let width=.115+.014*f32(i32(t.w)&3);
  let phase=t.x*(.416/256.)+dot(offset,along);
  let side=(t.y-128.)/640.+dot(offset,vec2f(-along.y,along.x));
  return Stamp(vec2f(phase,side),along,width,floor(t.w*.25)/63.);
}

fn wheelUV(p:vec2f) -> Stamp {
  let here=p*20.-.5;
  let nearest=tyreStamp(vec2i(floor(here+.5)),here);
  if(nearest.bite<.01){return nearest;}
  let f=fract(here);
  var sum=0.; var delta=vec2f(0.); var bite=0.;
  for(var k=0;k<4;k++){
    let shift=vec2i(k&1,k>>1);
    let t=tyreStamp(vec2i(floor(here))+shift,here);
    let w=mix(1.-f,f,vec2f(shift));
    var diff=t.uv-nearest.uv;
    diff.x-=round(diff.x/.416)*.416;
    let aligned=smoothstep(.8,.98,dot(t.tangent,nearest.tangent));
    let proximity=1.-smoothstep(.008,.030,length(diff));
    let a=w.x*w.y*aligned*proximity*min(1.,t.bite*63.);
    sum+=a; delta+=a*diff; bite+=a*t.bite;
  }
  let norm=1./max(.001,sum);
  return Stamp(nearest.uv+delta*norm,nearest.tangent,nearest.width,bite*norm*smoothstep(.18,.84,sum));
}

// Centre rib, a pair of recessed drainage channels, then offset shoulder
// blocks. The four pitches vary slightly in length and share rounded edges.
fn treadBlock(uv:vec2f,width:f32,pixel:f32) -> f32 {
  let x=uv.x/.104;
  let offset=.053*sin(1.57079633*x);
  let u=x+offset;
  let v=abs(uv.y)/width;
  let shoulder=smoothstep(.57,.65,v);
  let lane=mix(.36*v,.48-.62*(v-.64),shoulder);
  let tooth=abs(fract(u+lane+select(.0,.42,uv.y<0.))-.5);
  let band=abs(v-.61)*width;
  let side=min(min(width*(1.-v),band-.006),width*v-.005);
  let groove=(mix(.427,.366,shoulder)-tooth)*.104;
  let corner=length(min(vec2f(side,groove)-.005,vec2f(0.)));
  let edge=min(min(side,groove),.005-corner);
  let aa=max(.0035,.72*pixel);
  return smoothstep(-aa,aa,edge);
}

// Slope of the actual rut plus the small-scale contact relief. Ground scans
// break up the edge, while tread phase depends only on the tyre's path.
fn rutLean(p:vec2f,cut:vec4f,px:f32,soft:f32) -> vec3f {
  let e=max(.055,px);
  let g=vec2f(printAt(p+vec2f(e,0.),0.).x-printAt(p-vec2f(e,0.),0.).x,
              printAt(p+vec2f(0.,e),0.).x-printAt(p-vec2f(0.,e),0.).x)/(2.*e);
  var slope=-g*.82;
  let near=(1.-smoothstep(.008,.028,px))*(1.-smoothstep(15.,21.,distance(p,frame.lodEye.xz)));
  var clear=0.;
  if(near>.01 && cut.z>.1){
    let t=wheelUV(p);
    let dirt=textureSampleLevel(noiseMap,smp,p/.73,1.).xz;
    let pressure=near*smoothstep(.12,.62,cut.z)*soft*t.bite*mix(.34,1.,smoothstep(.08,.7,dirt.y));
    if(pressure>.01){
      let h=max(.0035,px*.65);
      let q=t.uv+(dirt-.5)*.005;
      let dx=vec2f(h,0.);
      let block=treadBlock(q,t.width,px);
      let forwardSlope=treadBlock(q+dx,t.width,px)-treadBlock(q-dx,t.width,px);
      let side=treadBlock(q+dx.yx,t.width,px)-treadBlock(q-dx.yx,t.width,px);
      slope+=(forwardSlope*t.tangent+side*vec2f(-t.tangent.y,t.tangent.x))*(pressure*.0015/h);
      clear=pressure*block;
    }
  }
  return vec3f(slope,clear);
}
