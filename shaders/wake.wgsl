// Damped shallow-water wave equation. 12.5 cm cells, 120 Hz. Channels are
// elevation, vertical velocity, entrained air, and suspended sediment.
struct Source { point: vec4f, flow: vec4f, face: vec4f };
struct Forces { grid: vec4f, water: vec4f, jets: array<Source,6> };
@group(1) @binding(0) var<uniform> push: Forces;
@group(1) @binding(1) var lastWave: texture_2d<f32>;
@group(1) @binding(2) var nextWave: texture_storage_2d<rgba16float,write>;

fn previousAt(p:vec2i) -> vec4f {
  if(push.water.x>.5 || any(p<vec2i(0)) || any(p>=vec2i(256))){return vec4f(0.);}
  return textureLoad(lastWave,p,0);
}
@compute @workgroup_size(8,8)
fn main(@builtin(global_invocation_id) id:vec3u) {
  let k=vec2i(id.xy);
  let q=k+vec2i(push.grid.zw);
  let p=push.grid.xy+(vec2f(k)+.5)*.125;
  let dt=push.water.w;
  let pit=push.water.z>.5;
  var depth=.58;
  if(pit){depth=puddleAt(p,mireAt(p).x);}
  else {depth=clamp(push.water.y-landAt(p),0.,1.2);}
  if(depth<.002){textureStore(nextWave,k,vec4f(0.));return;}
  let s=previousAt(q);
  let l=previousAt(q-vec2i(1,0)); let r=previousAt(q+vec2i(1,0));
  let b=previousAt(q-vec2i(0,1)); let t=previousAt(q+vec2i(0,1));
  let lap=l+r+b+t-4.*s;
  let gradient=vec2f(r.x-l.x,t.x-b.x)*4.;
  var velocity=s.y+9.81*depth*lap.x*64.*dt;
  // Diffusion takes the ringing out of short waves. Long ones run on.
  velocity+=.068*lap.y;
  var foam=s.z+.024*lap.z;
  var clay=s.w+.019*lap.w;
  var drift=-gradient*.52;
  var inject=0.;
  if(all(abs(k-vec2i(128))<vec2i(64))){
    for(var i=0;i<6;i++){
      let j=push.jets[i];
      if(j.face.z<.001){continue;}
      let d=p-j.point.xz;
      if(dot(d,d)>3.8){continue;}
      let axis=j.flow.xy;
      let bow=i>=4;
      let width=select(.24,.44,bow);
      let h=dot(axis,d);
      let a=dot(j.face.xy,d);
      let power=j.face.z*(.4+.6*smoothstep(.002,.18,j.point.w));
      let footprint=exp(-.5*(h*h/.0576+a*a/(width*width)));
      // The positive lobe is ahead of the contact. Its trough follows on the
      // driven trajectory, so turning away does not rotate a previously made wake.
      let out=select(.21,.09,bow);
      let ridge=vec2f((h-.29)/.19,(a-out)/width);
      let lift=exp(-.5*dot(ridge,ridge));
      let flex=sqrt(9.81*depth);
      let forcing=power*min(28.,j.flow.z+.55*j.flow.w);
      inject+=(lift-.79*footprint)*forcing*flex*3.7;
      let froth=(.83*footprint+.58*lift)*forcing*dt*1.25;
      foam+=(1.-foam)*min(.96,froth);
      clay+=(1.-clay)*min(.96,froth*1.7)*j.face.w;
      drift+=(j.face.xy*.72+axis*.25)*forcing*.26*footprint;
    }
  }
  let edge=min(min(k.x,k.y),min(255-k.x,255-k.y));
  let shore=smoothstep(.002,.068,depth);
  let drag=1.45+select(.0,.63,pit)+9.*(1.-shore)+24.*(1.-smoothstep(0.,18.,f32(edge)));
  velocity=clamp((velocity+inject*dt)*exp(-drag*dt),-4.8,4.8);
  let height=clamp((s.x+velocity*dt)*exp(-.34*dt),-min(.14,depth*.74),.19);
  let shift=clamp(drift*dt*8.,vec2f(-.33),vec2f(.33));
  let flow=(select(l,r,shift.x<0.)-s)*abs(shift.x)+(select(b,t,shift.y<0.)-s)*abs(shift.y);
  let churn=smoothstep(.18,.54,length(gradient))*smoothstep(.12,1.5,abs(velocity));
  foam=(foam+flow.z+(1.-foam)*churn*dt*7.)*exp(-1.65*dt);
  clay=(clay+flow.w)*exp(-.88*dt);
  textureStore(nextWave,k,vec4f(height,velocity,clamp(foam,0.,1.),clamp(clay,0.,1.)));
}
