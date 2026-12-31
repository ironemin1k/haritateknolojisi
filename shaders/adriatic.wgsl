// World-fixed wave vectors. Changing the wind reweights these trains without
// rotating their phase about the origin. Height and both partial derivatives
// are shared by the water mesh, water normals, hulls and their shadows.
fn adriaSwell(p:vec2f,depth:f32,footprint:f32) -> vec3f {
  let air=airAt(p);
  let t=solar.wind.z;
  let lift=smoothstep(-.07,.58,depth);
  let shoal=1.-smoothstep(.5,7.5,depth);
  let energy=(.23+.20*air.y)*lift*(1.-.21*shoal);
  // direction, angular wavenumber and relative amplitude
  let train=array<vec4f,6>(
    vec4f(.883,.469,.181,.49),vec4f(-.457,.889,.281,.358),
    vec4f(-.980,-.199,.398,.232),vec4f(.187,.982,.648,.144),
    vec4f(-.802,.598,1.087,.092),vec4f(.529,-.849,1.689,.051));
  var o=vec3f(0.);
  for(var j=0u;j<6u;j++){
    let v=train[j];
    let k=v.z;
    let band=1.-smoothstep(.84,2.58,k*footprint);
    if(band<=0.){break;}
    let d=v.xy;
    let cross_=vec2f(-d.y,d.x);
    let a=k*dot(p,d);
    let b=k*dot(p,cross_);
    let omega=sqrt(9.81*k);
    let group=.096*a+.174*b-.061*omega*t+1.27*f32(j);
    let bend=.243*b+.81*sin(group);
    let phase=a-omega*t+.72*sin(bend)+.56*sin(group)+f32(j)*2.37;
    let dir=mix(.59,1.12,.5+.5*dot(d,solar.wind.xy));
    let h=energy*v.w*band*dir;
    let crest=.235+.118*shoal;
    let q=sin(phase);
    let deriv=cos(phase)*(1.+2.*crest*q);
    let dg=(.096*d+.174*cross_)*cos(group);
    let gradient=k*(d+.72*cos(bend)*(.243*cross_+.81*dg)+.56*dg);
    o+=h*vec3f(q+crest*(q*q-.5),deriv*gradient);
  }
  return o;
}
