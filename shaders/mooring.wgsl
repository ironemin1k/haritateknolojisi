// Frame origin is the waterline amidships. Fit a rigid water plane to the
// longer waves. A low-pass slope keeps the mast stable in short chop.
fn afloat(wave:vec3f) -> mat3x3f {
  let z=vec2f(-wave.y,-wave.z)*.79;
  let up=normalize(vec3f(z.x,1.,z.y));
  let along=normalize(vec3f(1.,-z.x,0.));
  let axes=mat3x3f(along,up,cross(along,up));
  return axes;
}
fn onMooring(p:vec3f,centre:vec3f,wave:vec3f,kind:u32,uv:vec2f,basis:mat3x3f) -> vec3f {
  var q=p-centre;
  if(kind==35u){
    // The halyard is fixed. Stream the pennant out along the local wind.
    let s=clamp(uv.x,0.,1.);
    let d=solar.wind.xy;
    let f=solar.wind.z*6.1+centre.x*.83+centre.z*.19;
    let flap=sin(f-7.4*s)+.31*sin(2.19*f-12.*s);
    let horiz=(d*(.91-.04*flap)+vec2f(-d.y,d.x)*.146*flap)*s;
    q+=vec3f(horiz.x,-.072*s+.038*flap*s,horiz.y);
  }
  return centre+vec3f(0.,.94*wave.x,0.)+basis*q;
}
