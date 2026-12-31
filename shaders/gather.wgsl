// What DLSS and FSR want to know about a picture: its light as the film will see it, how deep it is, and for every
// pixel the way back to where the same point stood a frame ago.
struct View {
  last: mat4x4f,         // from beside the lens now to the picture before, without the shift
  fwd: vec4f, right: vec4f, up: vec4f, // w: half the width and height of the view at one metre, exposure
  size: vec4f,           // of the picture in pixels, and its shift
  count: vec4f,          // of the movers, and how much the road around the car changes
  wake: mat4x4f,         // from beside the lens into a box from -1 to 1 on the road under and behind the car
};
struct Mover {
  inside: mat4x4f,       // from beside the lens into a box from -1 to 1 around it
  back: mat4x4f,         // and to where that point of it was seen before
  rect: vec4f,           // where in the picture it can be
  fold: vec4f,           // one-based index of a deforming shell, zero for rigid motion
};
struct FoldFlow { grid: mat4x4f, delta: array<vec4f,300> };
@group(0) @binding(0) var<uniform> view: View;
@group(0) @binding(1) var<storage,read> movers: array<Mover>;
@group(0) @binding(2) var lit: texture_2d<f32>;
@group(0) @binding(3) var deep: texture_depth_2d;
@group(0) @binding(4) var<storage,read> folds: array<FoldFlow>;
fn shellMotion(slot:u32,rel:vec3f)->vec3f {
  let at=clamp((folds[slot].grid*vec4f(rel,1.)).xyz,vec3f(0.),vec3f(9.,4.,5.));
  let lo=min(vec3u(at),vec3u(8u,3u,4u));
  let f=at-vec3f(lo);
  let b=lo.x+10u*lo.y+50u*lo.z;
  let a=mix(folds[slot].delta[b],folds[slot].delta[b+1u],f.x);
  let d=mix(folds[slot].delta[b+10u],folds[slot].delta[b+11u],f.x);
  let e=mix(folds[slot].delta[b+50u],folds[slot].delta[b+51u],f.x);
  let g=mix(folds[slot].delta[b+60u],folds[slot].delta[b+61u],f.x);
  return mix(mix(a,d,f.y),mix(e,g,f.y),f.z).xyz;
}
const NEAR=.12; const FAR=60000.;
@vertex fn vs(@builtin(vertex_index) i:u32)->@builtin(position) vec4f{
  return vec4f(f32((i<<1u)&2u)*2.-1.,1.-f32(i&2u)*2.,0.,1.);
}
struct Out { @location(0) light:vec4f, @location(1) depth:f32, @location(2) way:vec2f, @location(3) fresh:f32 }
@fragment fn fs(@builtin(position) pos:vec4f)->Out{
  let p=vec2i(pos.xy);
  let z=textureLoad(deep,p,0);
  let at=pos.xy-view.size.zw;
  let ndc=vec2f(at.x/view.size.x*2.-1.,1.-at.y/view.size.y*2.);
  let far=FAR*NEAR/((FAR-NEAR)*z+NEAR);
  let rel=(view.fwd.xyz+view.right.xyz*(ndc.x*view.fwd.w)+view.up.xyz*(ndc.y*view.right.w))*far;
  var q=view.last*vec4f(rel,1.);
  var moving=false;
  var change=0.;
  // A car, somebody on foot: they went their own way since.
  for(var i=0u;i<u32(view.count.x);i++){
    let r=movers[i].rect;
    if(any(pos.xy<r.xy)||any(pos.xy>r.zw)){continue;}
    let l=movers[i].inside*vec4f(rel,1.);
    if(all(abs(l.xyz)<vec3f(1.))){
      var point=rel;
      let slot=u32(movers[i].fold.x);
      if(slot>0u){
        let d=shellMotion(slot-1u,rel);
        point+=d;
        change=smoothstep(.002,.065,length(d))*.8;
      }
      q=movers[i].back*vec4f(point,1.);
      moving=true;
      break;
    }
  }
  var o:Out;
  // Nothing brighter than what turns white anyway: a single glint must not outweigh a dozen pictures.
  let c=max(textureLoad(lit,p,0).rgb,vec3f(0.))*view.up.w;
  o.light=vec4f(min(c,vec3f(64.)),1.);
  o.depth=z;
  o.way=select(vec2f(0.),(vec2f(q.x,-q.y)/max(q.w,1e-6)*.5+.5)*view.size.xy-at,q.w>1e-4);
  // The road that comes out from under the car walks through its shadow and into its lamps: what was seen of it
  // before says little about how bright it is now.
  let w=abs((view.wake*vec4f(rel,1.)).xyz);
  o.fresh=change;
  if(!moving&&all(w<vec3f(1.))){o.fresh=view.count.y*(1.-smoothstep(.72,1.,w.x))*(1.-smoothstep(.6,1.,w.z));}
  return o;
}
