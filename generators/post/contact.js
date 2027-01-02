// Half-resolution visibility of the local hemisphere. The scene stores
// natural log of *radial* distance in HDR alpha (not projected clip depth).
import { wgslFn } from 'three/tsl';

export const contact = wgslFn(/* wgsl */`
fn contactVisibility(pixel:vec2f,res:vec2f,grid:vec2f,lens:vec2f,src:texture_2d<f32>) -> vec4f {
  let dim=vec2i(res);
  let at=min(vec2i(pixel*res/grid),dim-1);
  let z=textureLoad(src,at,0).a;
  if(z<=1.97 || z>6.95){return vec4f(1.,1.,1.,z);}
  let dist=exp(z-2.);
  let centre=viewPosition(at,z,res,lens);
  // One-sided finite differences avoid taking normals across silhouettes.
  // Keep the normal baseline fixed in angular space. At UHD a 4 px
  // baseline can quantise to one half-float depth step on flat asphalt.
  // Half floats step twice as far beyond e*e metres: a wider base and more slack there, or a car's paint shows the steps as rings.
  let coarse=select(1.,2.,z>=4.);
  let span=i32(round(8.*coarse*max(1.,res.y/1080.)));
  let a=deltaAt(at,vec2i(span,0),res,lens,centre,src);
  let b=deltaAt(at,vec2i(-span,0),res,lens,centre,src);
  let c=deltaAt(at,vec2i(0,span),res,lens,centre,src);
  let d=deltaAt(at,vec2i(0,-span),res,lens,centre,src);
  let la=dot(a,a); let lb=dot(b,b); let lc=dot(c,c); let ld=dot(d,d);
  let dx=select(select(a,-b,la>lb),a-b,max(la,lb)<min(la,lb)*2.6);
  let dy=select(select(c,-d,lc>ld),c-d,max(lc,ld)<min(lc,ld)*2.6);
  let n=cross(dx,dy);
  let normal=n*inverseSqrt(max(dot(n,n),1e-18));
  // Two things are gathered on the way: how much of the sky the neighbourhood shuts out, and the light it throws back. In the shade of a wood that light
  // is most of what there is: sun on the road, on a rock, on the meadow beyond the trunks. Both use the same rays and the same few pictures of the scene.
  let radius=clamp(.60+.075*dist,.60,6.5);
  let reach=clamp(radius*res.y/(2.*lens.y*centre.z),6.,190.*max(1.,res.y/1080.));
  let close=clamp(.52+.046*dist,.52,3.6);
  // Fixed screen pattern, no temporal history to leak on a camera cut.
  let noise=fract(52.9829189*fract(dot(pixel,vec2f(.06711056,.00583715))));
  let angle=noise*.78539816;
  var dir=vec2f(cos(angle),sin(angle));
  var visibility=0.;
  var tint=vec3f(0.);
  var light=vec3f(0.);
  let bias=.003+.0021*coarse*dist;
  for(var i=0;i<8;i++){
    var horizon=0.;
    var free=0.;
    var bounce=vec3f(0.);
    for(var j=0;j<6;j++){
      let t=(f32(j)+.30+.66*fract(noise+f32(i)*.61803))/6.;
      let q=at+vec2i(round(dir*(2.+reach*t*t)));
      if(any(q<vec2i(0)) || any(q>=dim)){break;}
      let sample=textureLoad(src,q,0);
      if(sample.a<1.97 || abs(sample.a-z)>radius/dist*1.45){continue;}
      let delta=viewPosition(q,sample.a,res,lens)-centre;
      let r2=dot(delta,delta);
      let elevation=(dot(normal,delta)-bias)*inverseSqrt(max(r2,1.e-8));
      let rgb=max(sample.rgb,vec3f(0.));
      // What stands higher than everything before it is what the eye of this place sees of it: that band of its sky sends back the light found there.
      let band=max(elevation,0.);
      if(band>free){
        let most=max(rgb.x,max(rgb.y,rgb.z));
        light+=rgb/(1.+max(0.,most-3.)*.5)*(band*band-free*free)*(1.-smoothstep(.35,1.,r2/(radius*radius)));
        free=band;
      }
      let h=max(elevation-.045,0.)*(1.-smoothstep(.018,1.,r2/(close*close)));
      if(h>horizon){
        horizon=h;
        bounce=rgb/(.25+max(rgb.x,max(rgb.y,rgb.z)));
      }
    }
    visibility+=horizon;
    tint+=bounce*horizon;
    dir=vec2f(dir.x-dir.y,dir.x+dir.y)*.70710678;
  }
  let strength=(1.-smoothstep(90.,170.,dist))*smoothstep(2.,2.45,z);
  let coverage=clamp((visibility*1.48-tint*.28)*.125,vec3f(0.),vec3f(.68));
  // The passes after this one multiply. Say how much brighter the place becomes by the light of its neighbours, its own colour guessed from what it shows.
  let own=max(textureLoad(src,at,0).rgb,vec3f(1e-4)); let grey=dot(own,vec3f(.2126,.7152,.0722));
  let albedo=clamp(mix(vec3f(grey),own,.75)/max(grey,1e-4),vec3f(.35),vec3f(1.9))*.24;
  let gain=min(light*.125*albedo/max(own,vec3f(grey*.25+.0008)),vec3f(2.4));
  return vec4f(1.+(gain-coverage)*strength,z);
}
fn viewPosition(q:vec2i,z:f32,res:vec2f,lens:vec2f)->vec3f {
  let slope=((vec2f(q)+.5)/res*2.-1.)*lens;
  return normalize(vec3f(slope.x,-slope.y,1.))*exp(z-2.);
}
fn deltaAt(at:vec2i,off:vec2i,res:vec2f,lens:vec2f,centre:vec3f,src:texture_2d<f32>)->vec3f{
  // Beyond the picture there is nothing to measure. The other side serves.
  let q=at+off;
  if(any(q<vec2i(0)) || any(q>=vec2i(res))){return vec3f(1e4);}
  let z=textureLoad(src,q,0).a;
  return viewPosition(q,select(10.,z,z>=1.97),res,lens)-centre;
}
`);

export const resolveContact=/* wgsl */`
// Cross-bilateral reconstruction. Ignore the sky and protect emissive light.
fn contactAt(uv:vec2f,z:f32,tex:texture_2d<f32>,rgb:vec3f)->vec3f {
  if(z<=2. || z>6.95){return vec3f(1.);}
  let centre=uv*vec2f(textureDimensions(tex))-.5;
  let start=vec2i(round(centre));
  let hi=vec2i(textureDimensions(tex))-1;
  var weight=.001;
  var sum=vec3f(weight);
  for(var i=-1;i<=1;i++){
    for(var j=-1;j<=1;j++){
      let q=start+vec2i(i,j);
      let sample=textureLoad(tex,clamp(q,vec2i(0),hi),0);
      let diff=vec2f(q)-centre;
      let distance=(sample.a-z)*90.;
      let w=exp2(-dot(diff,diff)*.78)/(1.+distance*distance);
      sum+=sample.rgb*w;
      weight+=w;
    }
  }
  return mix(sum/weight,vec3f(1.),smoothstep(1.4,5.,max(rgb.x,max(rgb.y,rgb.z))));
}
`;
