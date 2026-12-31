@group(0) @binding(0) var image:texture_2d<f32>;
@group(0) @binding(1) var smp:sampler;
struct V { @builtin(position) pos:vec4f, @location(0) uv:vec2f };
@vertex fn vs(@builtin(vertex_index) i:u32) -> V {let uv=vec2f(f32((i<<1u)&2u),f32(i&2u)); return V(vec4f(uv*vec2f(2.,-2.)+vec2f(-1.,1.),0.,1.),uv);}
fn tap(uv:vec2f) -> vec3f {return textureSampleLevel(image,smp,uv,0.).rgb;}
@fragment fn shrink(v:V) -> @location(0) vec4f {
  let p=1./vec2f(textureDimensions(image)); var c=vec3f(0.);
  for(var y=-1.5;y<2.;y+=1.){for(var x=-1.5;x<2.;x+=1.){c+=tap(v.uv+vec2f(x,y)*2.*p);}}
  return vec4f(c/16.,1.);
}
fn wide(uv:vec2f,d:vec2f) -> vec4f {
  var c=tap(uv)*.16; let w=array<f32,6>(.15,.12,.08,.045,.018,.007);
  for(var i=0;i<6;i++){let o=d*(f32(i)*2.+1.5); c+=(tap(uv+o)+tap(uv-o))*w[i];}
  return vec4f(c,1.);
}
@fragment fn across(v:V) -> @location(0) vec4f {return wide(v.uv,vec2f(1.,0.)/vec2f(textureDimensions(image)));}
@fragment fn down(v:V) -> @location(0) vec4f {return wide(v.uv,vec2f(0.,1.)/vec2f(textureDimensions(image)));}
