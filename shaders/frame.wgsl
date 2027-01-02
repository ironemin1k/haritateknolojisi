// Bindings shared by every pass of the native mountain renderer.
struct Frame {
  vp: mat4x4f,
  eye: vec4f,            // xyz, seconds
  smat: mat4x4f, cmat: mat4x4f, wmat: mat4x4f, nmat: mat4x4f,
  car: vec4f,            // xyz, wind
  opts: vec4f,           // near shadow reach, pixels per radian, reflection view, snow
  dir: vec4f,            // towards a parallel light, 1
  lodEye: vec4f,
  planes: array<vec4f,6>,
  season: vec4f,         // bloom, colour, bare, dormant
  climate: vec4f,        // snow line, degrees at the shore, ice line, reach of the old snowfields
  grain: vec4f,          // textures sharper by so many steps, and as a factor; a shift for what is scattered over the pixels; samples of a pixel
  relief: vec4f,         // 1 where the ground is raised by its scans; 1 where wheel prints are known, and in which layer; how full the mud pits are
  bank: vec4f,           // bank map origin, viewer and presence of exposed roots
  floorpan: vec4f,       // centre x, half length, half width, missing wheels
  axles: vec4f,          // x and half track for each axle
  boats: array<vec4f,10>,
  waterGrid: vec4f,
};
@group(0) @binding(0) var<uniform> frame: Frame;
@group(0) @binding(1) var smp: sampler;
@group(0) @binding(2) var edgeSmp: sampler;
@group(0) @binding(3) var cmp: sampler_comparison;
@group(0) @binding(4) var townMap: texture_depth_2d;
@group(0) @binding(5) var coastMap: texture_depth_2d;
@group(0) @binding(6) var carMap: texture_depth_2d;
@group(0) @binding(7) var nearMap: texture_depth_2d;
@group(0) @binding(8) var heightMap: texture_2d<u32>;
@group(0) @binding(9) var rangeMap: texture_2d<f32>;
@group(0) @binding(10) var landNormal: texture_2d<f32>;
@group(0) @binding(11) var ecoMap: texture_2d<f32>;
@group(0) @binding(12) var ecoMap2: texture_2d<f32>;
@group(0) @binding(13) var roadMap: texture_2d<f32>;
@group(0) @binding(14) var horizonMap: texture_2d_array<f32>;
@group(0) @binding(15) var groundMap: texture_2d_array<f32>;
@group(0) @binding(16) var groundNormal: texture_2d_array<f32>;
@group(0) @binding(17) var noiseMap: texture_2d<f32>;
@group(0) @binding(18) var farMap: texture_2d<u32>;

@group(0) @binding(20) var dressMap: texture_2d<f32>;
@group(0) @binding(23) var mireMap: texture_2d<f32>;          // mud, beach
@group(0) @binding(24) var printMap: texture_2d_array<f32>;    // what wheels have left: src/imprint.h
@group(0) @binding(26) var wakeMap: texture_2d<f32>;
// Mips store area averages. 0 grazing / hedge, 1 sowing / drainage,
// 2 crown opacity / opacity times height in units of 32 metres.
@group(0) @binding(27) var pastureMap: texture_2d_array<f32>;
fn pastureUV(p:vec2f) -> vec2f {return (p-LAND0+vec2f(2.))/LAND;}
// What the outcrops, woods and bushes leave round them: broken stone; shade, litter and herbs. Made by tools/karta/sastav.py,
// a single empty texel in a world without it.
@group(0) @binding(19) var layMap: texture_2d<f32>;
fn lyingAt(p:vec2f) -> vec2f {return textureSampleLevel(layMap,edgeSmp,pastureUV(p),0.).xy;}

// xz of the perturbed normal, aerated water, suspended silt. The envelope
// belongs to the patch of water, not the car's current position or heading.
fn washAt(p:vec2f) -> vec4f {
  let uv=(p-frame.waterGrid.xy)*frame.waterGrid.z;
  if(frame.waterGrid.w<=0. || any(uv<vec2f(.005)) || any(uv>vec2f(.995))){return vec4f(0.);}
  let x=vec2f(1./256.,0.);
  let dx=textureSampleLevel(wakeMap,edgeSmp,uv-x,0.).x-textureSampleLevel(wakeMap,edgeSmp,uv+x,0.).x;
  let dz=textureSampleLevel(wakeMap,edgeSmp,uv-x.yx,0.).x-textureSampleLevel(wakeMap,edgeSmp,uv+x.yx,0.).x;
  let field=textureSampleLevel(wakeMap,edgeSmp,uv,0.);
  let t=frame.eye.w;
  let a=textureSampleLevel(noiseMap,smp,p/2.14+vec2f(.11,-.08)*t,1.);
  let b=textureSampleLevel(noiseMap,smp,p.yx/.76+vec2f(.045,.062)*t+a.xy*.13,1.);
  let froth=smoothstep(.04,.86,field.z*(.24+a.g*.74+b.g*.74)-abs(a.x-b.z)*.57);
  let rough=(a.xy+b.zw-1.)*min(.38,field.z*.4+abs(field.y)*.06);
  let fade=smoothstep(.0,.10,min(min(uv.x,uv.y),min(1.-uv.x,1.-uv.y)));
  return vec4f(vec2f(dx,dz)*4.+rough,froth,field.w)*frame.waterGrid.w*fade;
}

const LAND0 = vec2f(-10240.,-8192.);
const LAND = vec2f(20480.,16384.);
const CELL = 2.;
const FAR0 = vec2f(-32768.,-32768.);
const FARCELL = 16.;

// Dalmatian ground, shared by the land and the blades that stand on it.
const STONE=vec3f(.475,.48,.478);     // limestone rubble, weathered
/** The limestone of Dalmatia is grey: what ochre a scan brought along from another coast goes out of it. */
fn greyed(c:vec3f) -> vec3f {let l=dot(c,vec3f(.30,.59,.11)); return mix(vec3f(l),c,.60)*vec3f(1.035,1.,.945);}
const HAY=vec3f(.62,.60,.46);
const TUFT=vec3f(.70,.74,.62);
const EARTH=vec3f(.72,.74,.74);      // terra rossa
/** How much limestone breaks through the turf; noise at 1730, 247 and 31 m. Karst has it everywhere, most on slopes and heights. */
fn karst(n1:vec4f,n2:vec4f,n3:vec4f,slope:f32,soil:f32,y:f32,lush:f32,forest:f32) -> f32 {
  let bare=smoothstep(.42,.62,n2.x*.38+n3.y*.40+n1.x*.22+.13*smoothstep(150.,1000.,y)+.16*smoothstep(.12,.5,slope)-.12*smoothstep(.45,.9,soil)-.14*lush);
  // Under trees the litter of years covers all but the steep rock.
  return (1.-.88*clamp(forest*1.35,0.,1.)*smoothstep(1.02,.66,slope+(n3.y-.5)*.3))*clamp(smoothstep(.36,.70,slope+(n3.x-.5)*.34+(n2.w-.5)*.02)*(.45+.55*smoothstep(.02,.5,soil))+bare*.90-forest*.62-smoothstep(.55,.95,lush)*.40*(1.-smoothstep(.5,.75,slope)),0.,1.);
}
// Limestone is never bare for long: earth washes into its hollows and joints, and whatever grows on a stony slope grows there.
// The ground, the grass and tools/karta/sastav.py all ask here, so that a bush stands in earth and a tuft beside it.
fn pocketAt(p:vec2f,slope:f32,lush:f32,shade:f32) -> f32 {
  let a=textureSampleLevel(noiseMap,smp,p/13.7,0.); let b=textureSampleLevel(noiseMap,smp,p/4.3+.37,0.);
  return smoothstep(.462,.552,a.x*.42+a.z*.18+b.y*.28+b.w*.12+.12*(lush-.4)+.16*shade-.05*smoothstep(.3,1.1,slope))*(1.-smoothstep(1.15,1.65,slope));
}
// Soil pockets that form on wooded shelves. Shared by the ground
// material and the compute pass that places herbs in the same pockets.
fn catchment(p:vec3f,wood:f32,up:f32,grain:vec4f) -> f32 {
  let canopy=smoothstep(.055,.49,wood+.18*(grain.z-.5));
  let bank=(1.-smoothstep(.93,.995,up))*smoothstep(.33,.71,up);
  if(canopy*bank<.002){return 0.;}
  let layer=textureSampleLevel(noiseMap,smp,(p.xz+vec2f(.42,-.35)*p.y)/12.8,1.).xyz;
  let broken=layer.x*.48+layer.y*.22+grain.w*.30;
  return bank*canopy*(.28+.72*smoothstep(.29,.62,broken+.16*(up-.74)));
}
fn meadowTint(n2:vec4f,lush:f32) -> vec3f {return mix(vec3f(.56,.64,.50),vec3f(.86,.77,.58),smoothstep(.22,.74,n2.y+(.5-lush)*.6))*(.74+.44*n2.z);}
/** No meadow is one colour: straw where the soil is thin, dark fresh grass where it keeps water, tall tufts beside grazed ones. x straw, y fresh, z how tall.
    Ground and blades ask the same place, so what the blades show near by goes on where there are none. px is the size of what is looked at, in metres. */
fn sod(p:vec2f,px:f32) -> vec3f {
  // Where it is grazed short the tufts are small and low, where nobody mows they are broad and high: one size everywhere would stand on the hill like knitting.
  let wide=textureSampleLevel(noiseMap,smp,p/67.1+.29,log2(max(1.,px*3.8))); let pull=(textureSampleLevel(noiseMap,smp,p/21.7+.83,2.5).xy-.5)*7.3;
  let q=vec2f(.788*p.x-.616*p.y,.616*p.x+.788*p.y)+pull; let r=vec2f(.292*p.x+.956*p.y,-.956*p.x+.292*p.y)-pull.yx;
  let a=mix(textureSampleLevel(noiseMap,smp,q/4.9+.17,log2(max(1.,px*52.))),textureSampleLevel(noiseMap,smp,r/12.7+.61,log2(max(1.,px*20.))),smoothstep(.40,.58,wide.w));
  let b=textureSampleLevel(noiseMap,smp,r.yx/29.3+.53,log2(max(1.,px*8.7)));
  let straw=smoothstep(.47,.66,a.x*.42+b.x*.36+wide.x*.22); let fresh=smoothstep(.48,.64,a.y*.36+b.y*.40+wide.y*.24)*(1.-.8*straw);
  return vec3f(straw,fresh,clamp(.5+(a.z-.5)*(.7+3.2*smoothstep(.36,.62,wide.z))+(b.z-.5)*1.3,0.,1.));
}
/** From June the slopes of the coast are straw: what the rain of spring let grow has dried standing. In patches as wide as a room, greener where water stays. */
fn parched(p:vec2f,lush:f32,y:f32) -> f32 {
  let a=textureSampleLevel(noiseMap,smp,p/23.3+.41,1.); let b=textureSampleLevel(noiseMap,smp,p/5.1+.13,1.);
  return smoothstep(.30,.58,a.x*.50+b.y*.34+.16*a.w+.22*(.55-lush))*(1.-frame.season.x)*(1.-frame.season.w)*mix(1.,.55,smoothstep(900.,1500.,y));
}
fn strawed(c:vec3f,k:f32) -> vec3f {let l=dot(c,vec3f(.3,.59,.11)); return mix(c,max(l,.085)*vec3f(1.74,1.47,.95),k);}
fn sodTint(c:vec3f,s:vec3f) -> vec3f {
  let l=dot(c,vec3f(.3,.59,.11)); let o=mix(mix(c,l*vec3f(1.78,1.42,.74),s.x*.66),l*vec3f(.47,.74,.23),s.y*.78); return o*(.80+.40*s.z);
}

fn landHeight(c:vec2i) -> f32 {
  let p=clamp(c,vec2i(0),vec2i(10239,8191));
  let r=textureLoad(rangeMap,p>>vec2u(6u),0).xy;
  return r.x+f32(textureLoad(heightMap,p,0).x)*r.y;
}
// A common tangent plane over the playable survey. Remote water and
// island silhouettes share the curvature of the same horizon.
fn waveSize(band:u32)->f32 {return vec3f(527.3,83.7,13.11)[band];}
fn bendHorizon(p:vec3f)->vec3f {
  let r=max(0.,length(p.xz-frame.eye.xz)-12000.);
  return p-vec3f(0.,r*r*7.848e-8,0.);
}
fn farWord(c:vec2i) -> u32 {
  return textureLoad(farMap,clamp(c,vec2i(0),vec2i(textureDimensions(farMap))-1),0).x;
}
fn farHeight(c:vec2i) -> f32 {
  return f32(farWord(c)&65535u)*.0625-256.;
}
/** Exactly the triangle under a point, as the tyres feel it. */
fn landAt(xz:vec2f) -> f32 {
  let q=(xz-LAND0)/CELL;
  let c=vec2i(floor(q));
  let f=q-floor(q);
  let b=landHeight(c+vec2i(1,0));
  let d=landHeight(c+vec2i(0,1));
  if(f.x+f.y<1.){return landHeight(c)*(1.-f.x-f.y)+b*f.x+d*f.y;}
  return landHeight(c+vec2i(1,1))*(f.x+f.y-1.)+b*(1.-f.y)+d*(1.-f.x);
}
fn unpackNormal(t:vec2f) -> vec3f {
  let n=t*2.-1.;
  return vec3f(n,sqrt(max(.01,1.-dot(n,n))));
}
fn landUV(xz:vec2f) -> vec2f {return (xz-LAND0+CELL*.5)/LAND;}
/** Where a car has knocked something out of the mesh of the map: boxes, found by cells of eight metres. */
@group(0) @binding(25) var<storage,read> holes: array<vec4f>;
fn holed(p:vec3f) -> bool {
  let c=vec2i(floor(p.xz/8.)); let b=holes[u32((c.x*73856093)^(c.y*19349663))&1023u]; let first=u32(b.x);
  for(var i=0u;i<u32(b.y);i++){
    let a=holes[first+2u*i]; let h=holes[first+2u*i+1u]; let d=p-a.xyz; let k=cos(a.w); let s=sin(a.w);
    if(abs(k*d.x-s*d.z)<h.x&&abs(d.y)<h.y&&abs(s*d.x+k*d.z)<h.z){return true;}
  }
  return false;
}
/** Ruts round the eye: height above the untouched ground, churned, pressed, and the way the wheel went as a share of half a turn. */
fn printAt(p:vec2f,level:f32) -> vec4f {
  let d=distance(p,frame.lodEye.xz); if(frame.relief.y<.5||d>46.){return vec4f(0.);}
  let t=textureSampleLevel(printMap,smp,p/102.4,i32(frame.relief.z+.5),level); let k=smoothstep(46.,34.,d);
  return vec4f((64./255.-t.x)*.4*k,t.y*k,t.z*k,t.w);
}
/** The mud pits of tools/karta/blato.py: how muddy, and how deep the water stands. */
// A later town or yard can cover a pit. Mask it here for both the
// displaced water surface and its material. Keep the beach channel.
fn mireAt(p:vec2f) -> vec2f {
  let uv=landUV(p);
  let m=textureSampleLevel(mireMap,edgeSmp,uv,0.).xy;
  if(m.x<=0.){return m;}
  let dress=textureSampleLevel(dressMap,edgeSmp,uv,0.).xy;
  let hard=max(smoothstep(.34,.62,dress.x),smoothstep(.79,.84,dress.y));
  return vec2f(m.x*(1.-hard),m.y);
}
fn sunk(m:f32) -> f32 {let t=clamp((m-.30)/.70,0.,1.); return .46*t*t*(3.-2.*t);}
fn puddle(m:f32) -> f32 {return max(0.,sunk(m)-sunk(frame.relief.w));}
fn puddleAt(p:vec2f,m:f32) -> f32 {
  let raw=puddle(m);
  if(raw<=0.){return 0.;}
  let t=textureSampleLevel(landNormal,edgeSmp,landUV(p),1.).xy*2.-1.;
  let slope=length(t)/sqrt(max(.01,1.-dot(t,t)));
  return raw*(1.-smoothstep(.045,.102,slope));
}
/** The parcel a point lies in, as tools/karta/polja.py lays them out: crop, metres along and across the rows, metres from its edge. */
struct Crop { code:i32, u:f32, v:f32, edge:f32 };
const FIELD=vec2f(.9130889,.4077605);
fn cropAt(p:vec2f) -> Crop {
  let u=dot(p,FIELD); let v=dot(p,vec2f(-FIELD.y,FIELD.x));
  let j=i32(floor(v/34.)); let long=84.+12.*f32(((j*7)%6+6)%6); let off=f32(((j*37)%91+91)%91);
  let i=floor((u+off)/long); let cu=(i+.5)*long-off; let cv=(f32(j)+.5)*34.;
  let middle=FIELD*cu+vec2f(-FIELD.y,FIELD.x)*cv; let q=vec2i((middle-LAND0)/4.);
  if(any(q<vec2i(0))||q.x>=5120||q.y>=4096){return Crop(0,u,v,0.);}
  let code=i32(round(textureLoad(dressMap,q,0).y*8.));
  return Crop(code,u,v,min(17.-abs(v-cv),long*.5-abs(u-cu)));
}
/** Fresh snow at a height, as the tyres feel it. */
fn whiteAt(y:f32) -> f32 {
  return max(frame.opts.w,smoothstep(frame.climate.x-110.,frame.climate.x+170.,y));
}
/** The same with the snowfields of the survey, which outlast the summer. */
fn coldAt(field:f32,y:f32) -> f32 {return clamp(field*frame.climate.w+whiteAt(y)*1.3,0.,1.4);}
