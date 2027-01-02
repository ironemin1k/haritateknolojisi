@group(1) @binding(0) var<storage,read> plants: array<Plant>;
@group(1) @binding(1) var<storage,read> kinds: array<Kind>;
@group(1) @binding(2) var<storage,read> shown: array<vec2u>;
@group(1) @binding(3) var<storage,read> poses: array<Pose>;
@group(1) @binding(4) var leafMap: texture_2d_array<f32>;
@group(1) @binding(5) var leafNormal: texture_2d_array<f32>;
@group(1) @binding(6) var barkMap: texture_2d_array<f32>;
@group(1) @binding(7) var barkNormal: texture_2d_array<f32>;
@group(1) @binding(8) var crownMap: texture_2d_array<f32>;
@group(1) @binding(9) var crownNormal: texture_2d_array<f32>;
@group(1) @binding(10) var rockMap: texture_2d_array<f32>;
@group(1) @binding(11) var rockNormal: texture_2d_array<f32>;

struct Known { r: Rooted, warp: mat4x4f, size: f32, kind: Kind, block: bool, wound: vec4f };
fn known(id:u32) -> Known {
  var a=plants[id];
  var warp=mat4x4f(1.,0.,0.,0., 0.,1.,0.,0., 0.,0.,1.,0., 0.,0.,0.,1.);
  var block=false;
  var wound=vec4f(0.);
  if(((a.w>>14u)&255u)==255u){
    let q=poses[u32(a.p.x)];
    warp=q.m; a=Plant(q.plant.xyz,q.w.x);
    if(q.plant.w>0.){
      wound=vec4f(q.plant.w,bitcast<f32>(q.w.y),bitcast<f32>(q.w.z&0xffffff00u),bitcast<f32>(q.w.w));
    }else if(q.plant.w<0.){
      wound=vec4f(q.plant.w,bitcast<f32>(q.w.y),bitcast<f32>(q.w.z),bitcast<f32>(q.w.w));
    }else{block=q.w.y>0u;}
  }
  let r=rooted(a);
  let k=kinds[r.kind];
  let size=select(r.scale,f32((a.w>>14u)&255u)*(2./255.),k.info.z == -2.);
  return Known(r,warp,size*k.tint.w,k,block,wound);
}
// On the uplands the bora and the north wind train the leader over
// decades. These are growth traits, independent of today's weather,
// camera, mesh tier and instance order. The slope points downhill.
struct Habit {
  axis: vec2f,
  leader: vec3f,  // horizontal drift and lost height per metre of crown
  scour: f32,     // windward loss
  curl: f32,
};
fn upland(k:Known) -> bool {return k.kind.info.y<.5 && k.r.p.y>540.;}
fn habit(k:Known,word:u32) -> Habit {
  let down=(vec2f(f32((word>>9u)&7u),f32((word>>12u)&7u))-3.)/3.;
  let crest=smoothstep(540.,1140.,k.r.p.y);
  let prevailing=vec2f(-.61,.7924);
  let windward=clamp(.5-.5*dot(prevailing,down),0.,1.);
  let open=crest*(.48+.32*length(down)+.20*windward);
  let seed=k.r.shade;
  let a=f32(seed&31u)/31.;
  let b=f32(seed>>5u)/31.;
  let c=fract(k.r.yaw*.835+a*5.3);
  let strength=open*(.18+.82*smoothstep(.03,.94,c));
  // In a cut the crown reaches for the free sky even if the winter
  // wind would otherwise push it into the rock.
  let drift=prevailing+vec2f(.7924,.61)*(.72*b-.36);
  let axis=normalize(drift+down*(.53+.24*a+max(0.,-dot(down,drift))*.58)+vec2f(.0003,0.));
  let lean=axis*(strength*(.23+.32*a));
  return Habit(axis,vec3f(lean.x,-strength*(.055+.225*b),lean.y),
               strength*(.20+.53*b),open*(a-.5)*.32);
}
fn leaderNormal(n:vec3f,bend:vec3f) -> vec3f {
  return normalize(vec3f(n.x,n.y-dot(n,bend)/(1.+bend.y),n.z));
}
fn breeze(p:vec3f,phase:f32) -> vec3f {
  let t=solar.wind.z; let air=airAt(p.xz); let squall=frontAt(p.xz,38.);
  let gust=mix(.5+.5*sin(t*.37+p.x*.011+p.z*.017)*sin(t*.23-p.x*.007),gustAt(p.xz),clamp(air.x-1.,0.,1.));
  let a=sin(t*1.35+phase*6.283+p.x*.05)+.4*sin(t*2.9+phase*11.);
  return vec3f(solar.wind.x,0.,solar.wind.y)*((gust*.7+.3+a*.32)*air.x*(.7+.3*air.x)+squall*(1.5+.5*a));
}
fn tone(k:Known) -> vec3f {
  let s=k.r.shade;
  let a=f32(s&31u)/31.-.5; let b=f32(s>>5u)/31.-.5;
  return k.kind.tint.xyz*(1.+.42*a)*vec3f(1.+.22*b,1.+.05*b,1.-.16*b);
}
// Stable across mesh changes, poses and the far atlas. Individual shoots
// vary within the same tree, too. Keep the flower and bark palettes.
fn leafTint(k:Known,shoot:f32) -> vec3f {
  let pigment=fract(f32(k.r.shade)*.56984+k.r.yaw*.75488)-.5;
  let hue=pigment*.66+shoot;
  return tone(k)*vec3f(.99+.40*hue,1.+.07*hue,1.-.30*hue);
}
fn hash12(p:vec2f) -> f32 {return fract(52.9829189*fract(dot(p,vec2f(.06711056,.00583715))));}
/** Levels of detail trade places sample by sample: together they always fill the pixel once. */
fn trade(pos:vec2f,fade:u32) -> u32 {
  let f=f32(fade&255u)/255.;
  if((fade&256u)==0u&&f>.999){return 15u;}
  if(frame.grain.w<2.){
    // One sample: the pictures take turns, and the upscaler puts them together.
    if((hash12(floor(pos)+frame.grain.z)<f)==((fade&256u)!=0u)){discard;}
    return 1u;
  }
  // Two dice to a pixel: one alone draws the crown in the dots of newsprint while it changes.
  let m=(1u<<u32(clamp(floor(f*4.+fract(hash12(floor(pos))+hash12(floor(pos.yx*.5)+7.)*3.7)),0.,4.)))-1u;
  let mask=select(m,~m&15u,(fade&256u)!=0u);
  if(mask==0u){discard;}
  return mask;
}
/** Twigs right before the lens step aside, in the depth pass as in the picture: how much of one is left. */
fn lensCover(wp:vec3f) -> f32 {
  let p=wp-frame.eye.xyz;
  let range2=dot(p,p);
  if(range2>196.){return 1.;}
  let ray=frame.car.xyz-frame.eye.xyz;
  let extent=dot(ray,ray);
  let t=clamp(dot(p,ray)/max(.01,extent),0.,1.);
  let offset=p-t*ray;
  var cover=smoothstep(.80,2.60,range2);
  if(extent>4. && extent<196. && frame.opts.z<.5 && frame.dir.w<.5){
    cover=min(cover,smoothstep(.34,1.8,dot(offset,offset)));
  }
  return cover;
}
/** How much of a spray is left there. It goes leaf by leaf and along the edge of a leaf, never in dots: the threshold lies on the spray and not on the screen. */
fn lensLeft(wp:vec3f,uv:vec2f,seed:u32,stem:bool) -> f32 {
  var c=lensCover(wp);
  // The stems of a bush have few sides and long straight pieces: an arm's length from the lens they would stand there as splinters. Its leaves hide that they are gone.
  if(stem){let p=wp-frame.eye.xyz; c=min(c,smoothstep(2.4,7.2,dot(p,p)));}
  if(c>.996){return 1.;} if(c<.004){return 0.;}
  let own=fract(f32(seed)*.6180340); let leaf=textureSampleLevel(noiseMap,smp,uv*.19+own*7.,1.).xy;
  return clamp((c*1.16-.08-(own*.55+.45*smoothstep(.30,.70,leaf.x)))/.02,0.,1.);
}
/** Two levels of a spray near by: it changes as a whole, every spray in its own moment. Sample by sample a bush beside the road would stand there in newsprint. */
fn inTurn(fade:u32,own:f32) -> u32 {
  let f=f32(fade&255u)/255.; return (fade&256u)|u32(round(255.*clamp((f-own*.95)/.05,0.,1.)));
}
fn coverage(alpha:f32,pos:vec2f) -> u32 {
  if(frame.grain.w<2.){return select(0u,1u,alpha>hash12(floor(pos)+vec2f(17.,5.)+frame.grain.z));}
  let n=u32(clamp(floor(alpha*4.+hash12(pos*1.7+17.)),0.,4.));
  let m=(1u<<n)-1u;
  let r=u32(hash12(pos.yx+5.)*4.)&3u;
  return ((m<<r)|(m>>(4u-r)))&15u;
}

/** Thin twigs smaller than a pixel: an even share of the samples, and the pattern stays on the tree. */
fn haze(alpha:f32,cell:vec2f,seed:u32) -> u32 {
  let c=vec2u(vec2i(floor(cell))+65536);
  var h=(c.x*2654435761u)^(c.y*2246822519u)^(seed*3266489917u);
  h=(h^(h>>15u))*2246822519u; h=(h^(h>>13u))*3266489917u; h^=h>>16u;
  if(frame.grain.w<2.){return select(0u,1u,alpha>f32(h&1023u)/1024.);}
  let m=(1u<<min(4u,u32(alpha*4.+f32(h&1023u)/1024.)))-1u;
  let r=(h>>12u)&3u;
  return ((m<<r)|(m>>(4u-r)))&15u;
}
struct V {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f,
  @location(1) n: vec3f,
  @location(2) uv: vec2f,
  @location(3) @interpolate(flat) info: vec3u,   // layer, spray seed, fade
  @location(4) @interpolate(flat) tint: vec4f,   // colour, class
  @location(5) ao: f32,
  @location(6) @interpolate(flat) root: vec4f,   // foot, 255 steps of soaking plus the share of open sun
  @location(8) rest: vec3f,
  @location(9) @interpolate(flat) wound: vec4f,
  @location(7) @interpolate(flat) year: vec4f,   // autumn colour, share of it; above one only the twig is left
  @location(10) @interpolate(flat) home: vec4f,  // the ground it stands on, for light.wgsl
  @location(11) worn: f32,                       // on a scanned wall: how little its picture knows of this place
};
/** Every crown turns and sheds in its own week, the high ones first. */
fn ownWeek(r:Rooted) -> f32 {
  return fract(f32(r.shade)*.6180340+r.yaw*1.7)-.5-.22*smoothstep(250.,1250.,r.p.y);
}
fn turning(k:Known,card:f32) -> f32 {
  let t=max(frame.season.y,(frame.season.z-.2)*2.7);
  if(t<=0.||k.kind.leaf.w<=0.){return 0.;}
  let late=ownWeek(k.r)*1.05;
  return smoothstep(late+.55*card-.10,late+.55*card+.34,t)*smoothstep(0.,.3,t);
}
/** Neighbours of one kind differ: some gold, some copper, some russet. */
fn ownColour(k:Known) -> vec3f {
  let h=fract(f32(k.r.shade)*.7548777+k.r.yaw*2.3);
  return k.kind.leaf.xyz*mix(vec3f(1.04,.84,.92),vec3f(.84,1.24,1.10),h)*(.95+.25*fract(h*7.3))*mix(vec3f(1.),vec3f(.62,.55,.66),frame.season.z);
}
fn shedding(k:Known) -> f32 {
  let b=frame.season.z*mix(k.kind.leaf.w,1.02,frame.season.z*frame.season.z);
  if(b<=0.){return 0.;}
  return clamp(b-ownWeek(k.r)*.9*b*(1.-frame.season.z),0.,1.);
}
@vertex fn vs(@builtin(instance_index) i:u32,@location(0) p:vec3f,@location(1) t:vec2f,@location(2) n:vec4f,@location(3) d:vec4f) -> V {
  let s=shown[i];
  let k=known(s.x);
  var o:V;
  let h=k.kind.info.w*k.size;
  var local=turn(p,k.r.yaw)*k.size;
  // Sink the root collar on the downhill side even where the soil
  // hides all lateral roots. The contact radius at 80 cm is unchanged.
  if(k.kind.info.y<.5 && n.w<.5 && local.y<.65 && k.wound.x<1.){
    let radius=length(local.xz);
    let amount=(1.-smoothstep(.01,.61,local.y))*(1.-smoothstep(.57,.94,radius));
    let buttress=1.+amount*(.16+.08*sin(31.*local.x+13.*local.z+k.r.yaw));
    local=vec3f(local.x*buttress,local.y-amount*min(.49,.107+radius*1.23),local.z*buttress);
  }
  o.rest=local; o.wound=k.wound;
  var normal=turn(n.xyz,k.r.yaw);
  var light=s.y;
  let trained=upland(k);
  if(trained){
    light&=0xffff81ffu;
    let form=habit(k,s.y);
    // Leave the contact trunk intact. Above it, the trunk bows, the
    // exposed side is pruned and the lee side holds longer boughs.
    let collar=min(h*.31,2.45);
    let y=max(0.,local.y-collar);
    let span=max(.1,h-collar);
    let u=clamp(y/span,0.,1.);
    let f=smoothstep(0.,.43,u);
    let radial=dot(local.xz,form.axis);
    let change=select(-form.scour,.23*form.scour,radial>0.)*f;
    let side=vec2f(-form.axis.y,form.axis.x)*form.curl;
    let drift=side*(1.-u)+form.leader.xz*(.63+.37*u);
    let shift=drift*y+form.axis*(change*radial);
    local+=vec3f(shift.x,y*form.leader.y,shift.y);
    if(y>0.){
      // Inverse transpose of the shortening and the bowed leader.
      let nn=normal.xz-form.axis*(dot(normal.xz,form.axis)*change/(1.+change));
      let df=6.*clamp(u/.43,0.,1.)*max(0.,1.-u/.43)/(.43*span);
      let slope=drift+u*(.37*form.leader.xz-side)+form.axis*(df*radial*select(-form.scour,.23*form.scour,radial>0.));
      normal=leaderNormal(vec3f(nn.x,normal.y,nn.y),vec3f(slope.x,form.leader.y,slope.y));
    }
  }
  if(k.wound.x<0. && local.y>0.){
    // Contact coordinates are in fractions of the collision radius.
    // Flex the struck side, with the collar fixed. A wheel over the
    // centre loads the whole crown. Use the Jacobian of this SAME
    // displacement for the normals in sunlight, shadow and reflections.
    let radius=clamp(k.kind.centre.w*k.size*.56,.1,1.9);
    let axis=k.wound.zw;
    let tip=clamp(dot(local.xz,axis)/radius+.62-.56*dot(axis,axis),0.,1.);
    let side=smoothstep(.04,.52,length(axis));
    let contact=mix(1.,.042+.958*tip*tip*(3.-2.*tip),side);
    let grad=side*.958*6.*tip*(1.-tip)*axis/radius;
    let f=clamp(local.y/max(.12,h*.92),0.,1.);
    let rise=f*(2.-f);
    let lift=local.y*rise;
    let slope=rise+2.*f*(1.-f);
    let pressure=-k.wound.x;
    let crush=.43+.27*pressure;
    let sweep=sqrt(max(.0,1.-(1.-pressure*crush)*(1.-pressure*crush)))*.73;
    let push=vec3f(cos(k.wound.y)*sweep,-pressure*crush,sin(k.wound.y)*sweep);
    let jac=vec3f(grad.x*lift,contact*slope,grad.y*lift);
    normal=normalize(normal-jac*dot(push,normal)/max(.24,1.+dot(push,jac)));
    local+=push*(lift*contact);
  }
  var w=k.r.p+local;
  if(k.kind.info.y<1.5){
    let leaf=n.w>.5;
    let b=breeze(k.r.p,select(.5,d.z,leaf&&!trained));
    w+=b*d.y*(h*.012+.02);
    if(leaf){let f=sin(solar.wind.z*(5.+3.*d.z)+d.z*40.+w.x*2.)*min(2.2,airAt(k.r.p.xz).x+1.4*frontAt(k.r.p.xz,38.)); w+=vec3f(f,.6*f,-f)*.018*d.y;}
  }
  w=(k.warp*vec4f(w,1.)).xyz;
  o.wp=w;
  o.pos=frame.vp*vec4f(w,1.);
  o.n=(k.warp*vec4f(normal,0.)).xyz;
  o.uv=t;
  let seed=k.r.shade^u32(d.z*255.+.5);
  o.info=vec3u(u32(d.w*255.+.5),seed,s.y&511u);
  if(n.w>.5&&d.w<.2490&&(s.y&255u)<255u&&k.kind.centre.w*k.size*frame.opts.y>125.*distance(k.r.p,frame.lodEye.xyz)){
    let turn_=inTurn(s.y&511u,fract(d.z*13.37+k.r.yaw*3.1)); o.info.z=turn_; if(turn_==0u||turn_==511u){o.pos=vec4f(2.,2.,2.,1.);}
  }
  o.tint=vec4f(tone(k),k.kind.info.y);
  o.ao=d.x; o.worn=d.y;
  o.root=vec4f(k.r.p,0.);
  let own=fract(d.z*7.31+k.r.yaw);
  if(n.w>.5){
    o.root.w=f32(light>>9u)/32768.;
    if(k.kind.leaf.w>=0.){
      o.tint=vec4f(leafTint(k,(own-.5)*.46)*(.74+.52*fract(own*5.37)),k.kind.info.y);
    }
  }else if(k.kind.info.y>1.5){o.root.w=k.kind.centre.w*k.size;}      // a stone carries its radius
  if(frame.dir.w<.5){settle(k.r.p,f32(light>>9u)/32768.); o.home=home;}
  o.year=vec4f(ownColour(k),min(0.,k.kind.leaf.w));
  if(k.block){o.year.w=3.;}
  if(n.w>.5&&k.kind.leaf.w>0.){
    // Every spray of leaves carries one random number. Most bare ones go, a few stay as twigs.
    let shed=shedding(k);
    if(own<shed*.42){o.pos=vec4f(2.,2.,2.,1.);}
    o.year.w=select(turning(k,own),2.+own,own<shed);
  }
  return o;
}
/** Where on its spray a corner of a leaf layer lies, and how many sprays go to the layer. Photographed ones (tools/karta/lisce.py) have large pictures for close by and small ones for afar. */
const PHOTOS=vec2u(5u,16u);
/** Layers of tools/karta/stabla.py: small sprigs in squares of an eighth in the upper half, bunches of them in squares of a sixteenth below. */
const REAL=0x389fe0u;
fn real(layer:u32) -> bool {return layer<32u&&((REAL>>layer)&1u)!=0u;}
fn sprayAt(uv:vec2f,layer:u32) -> vec4f {
  if(real(layer)){let n=select(16.,8.,uv.y<.5); return vec4f(fract(uv*n),n,n);}
  if(layer<PHOTOS.x||layer>PHOTOS.y){return vec4f(fract(uv*4.),4.,4.);}
  if(uv.y<.6875){return vec4f(fract(uv*vec2f(2.,2.909091)),2.,2.909091);}
  if(uv.y<.84375){return vec4f(fract(uv.x*2.),(uv.y-.6875)*6.4,2.,6.4);}
  return vec4f(fract(uv.x*8.),(uv.y-.84375)*6.4,8.,6.4);
}
/** The wood a spray leaves behind: a stem along the card with side shoots that lean to its tip. */
fn twigs(uv:vec2f,layer:u32,seed:f32) -> f32 {
  let at=sprayAt(uv,layer); let q=at.xy*2.-1.;
  let w=max(fwidth(uv.x)*at.z,fwidth(uv.y)*at.w)*2.;
  let x=q.x*.5+.5;
  let y=q.y-.07*sin(x*7.+seed*41.)*x;
  var d=abs(y)-mix(.024,.007,x);
  let side=select(0.,1.,y>0.);
  let root=x-abs(y)*.46;
  let i=floor(root*6.+side*.5);
  let h=fract(sin(vec2f(i+side*9.7,i*3.1+side)+seed*57.)*vec2f(4375.8,2257.1));
  if(i>=0.&&abs(y)<(.30+.62*h.x)*(1.15-.6*x)&&x<.97){
    let off=abs(fract(root*6.+side*.5)-.32-.36*h.y)/6.*1.8;
    d=min(d,off-mix(.014,.005,abs(y)));
    // One finer fork on every shoot.
    let fork=abs(abs(y)-.18-.24*h.y-(root*6.+side*.5-i-.32-.36*h.y)*.42)*.9;
    d=min(d,max(fork-.006,abs(fract(root*6.+side*.5)-.32-.36*h.y)/6.*1.8-.11));
  }
  return clamp(.62-d/max(w,.004),0.,1.)*min(1.,.030/max(w,.0001)+.22);
}
/** Leaf colour through the year. */
fn leafYear(c:vec3f,tint:vec3f,year:vec4f) -> vec3f {
  let l=dot(c,vec3f(.3,.59,.11));
  if(year.w>1.5){return vec3f(.128,.106,.088)*(.6+2.4*l);}
  let fresh=c*tint*mix(vec3f(1.),vec3f(1.20,1.22,.62),frame.season.x*step(.001,year.x));
  return mix(fresh,l*year.xyz*(.80+.2*tint/max(tint.y,.01)),clamp(year.w,0.,1.));
}
fn sharpen(a:f32) -> f32 {return clamp((a-.45)/max(fwidth(a),.08)+.5,0.,1.);}
struct Lit { @location(0) c: vec4f, @builtin(sample_mask) mask: u32 };
/** The ground a stone lies in, as far up as it clings to it: litter in the woods, turf in the open, rubble among rubble. Without it a boulder looks set down on a carpet. */
fn bedding(wp:vec3f,wood:f32,lush:f32,lay:vec2f,grain:vec3f) -> vec4f {
  let p=wp.xz+wp.y*vec2f(.37,-.29); let px=max(length(fwidth(wp)),.0008); let lod=log2(px*2048./2.4);
  let leafy=clamp(smoothstep(.20,.52,wood+(grain.x-.5)*.3)+smoothstep(.34,.78,lay.y+(grain.y-.5)*.4),0.,1.);
  let layer=select(4,3,wp.y>620.);
  let turf=textureSampleLevel(groundMap,smp,p/2.6,0,lod)*vec4f(meadowTint(textureSampleLevel(noiseMap,smp,wp.xz/247.,0.),lush)*.62,1.);
  let litter=textureSampleLevel(groundMap,smp,p/2.4,layer,lod)*vec4f(.58,.57,.50,1.);
  let rubble=textureSampleLevel(groundMap,smp,p/3.6,6,lod)*vec4f(STONE*.86,1.);
  return mix(mix(turf,litter,leafy),rubble,smoothstep(.30,.70,lay.x+(grain.z-.5)*.5)*.85);
}

/** The unrolled cliff (layer 18 of the ground, tools/karta/tlo.py) laid on from three sides, for the places that no camera saw: under a ledge, in the flank of a block. */
struct Broken { c:vec4f, n:vec3f };
fn broken(wp:vec3f,N:vec3f,dx:vec3f,dy:vec3f) -> Broken {
  let s=1./6.4; var k=pow(abs(N),vec3f(5.)); k/=k.x+k.y+k.z; var c=vec4f(0.); var n=N;
  if(k.x>.02){let uv=vec2f(wp.z,-wp.y)*s+.31; let gx=vec2f(dx.z,-dx.y)*s; let gy=vec2f(dy.z,-dy.y)*s; c+=k.x*textureSampleGrad(groundMap,smp,uv,18,gx,gy); let m=textureSampleGrad(groundNormal,smp,uv,18,gx,gy).xy*2.-1.; n+=k.x*vec3f(0.,m.y,m.x);}
  if(k.y>.02){let uv=wp.xz*s; let gx=dx.xz*s; let gy=dy.xz*s; c+=k.y*textureSampleGrad(groundMap,smp,uv,18,gx,gy); let m=textureSampleGrad(groundNormal,smp,uv,18,gx,gy).xy*2.-1.; n+=k.y*vec3f(m.x,0.,-m.y);}
  if(k.z>.02){let uv=vec2f(wp.x,-wp.y)*s+.67; let gx=vec2f(dx.x,-dx.y)*s; let gy=vec2f(dy.x,-dy.y)*s; c+=k.z*textureSampleGrad(groundMap,smp,uv,18,gx,gy); let m=textureSampleGrad(groundNormal,smp,uv,18,gx,gy).xy*2.-1.; n+=k.z*vec3f(m.x,m.y,0.);}
  return Broken(c,normalize(n));
}

/** Sun through and over a crown of leaves. */
fn foliage(colour:vec3f,n:vec3f,wp:vec3f,ao:f32,soft:f32,sky:f32) -> vec3f {
  let grey=dot(colour,vec3f(.3,.59,.11));
  let albedo=mix(vec3f(grey)*vec3f(1.02,1.,.9),colour,.72)*.68;
  let V=normalize(frame.eye.xyz-wp); let L=solar.sun.xyz;
  let wet=floor(sky)/255.;
  let sun=leafSun(wp+L*soft,n,fract(sky));
  let ndl=dot(n,L);
  let front=clamp(ndl*.80+.20,0.,1.);
  // A leaf passes on about as much light as it throws back, yellower, and most of it straight on.
  let through=pow(clamp(dot(V,-L)*.5+.5,0.,1.),5.)*1.15+.13;
  let glow=albedo*vec3f(1.30,1.26,.50)*through*clamp(.66-ndl*.42,0.,1.)*.80;
  let shade=mix(.30,1.,smoothstep(.20,.74,ao));
  let H=normalize(L+V);
  let shine=pow(clamp(dot(n,H),0.,1.),18.+40.*wet)*(.045+.12*wet);
  var c=solar.suncol.xyz*sun*(albedo*front*.98+glow+shine)*shade;
  // The dark-adapted eye keeps the dark pines apart from the sky behind them.
  c+=albedo*skyLight(n,ao)*1.30*(1.+1.17*solar.phase.x);
  // Deep in a crown light goes from leaf to leaf and turns green on the way.
  c+=albedo*vec3f(.62,1.,.34)*(solar.skyamb.xyz*.25+solar.suncol.xyz*fract(sky)*.044)*(.45+.55*ao);
  c+=albedo*localLight(wp,n);
  return c;
}
/** A single leaf in the sun. It has two sides: the one that the sun strikes throws the light back, with a sheen of wax on it, the other one glows with what comes through,
    about as much, and yellower. leaf: the way its blade faces, turned to the eye. crown: the way the crown as a whole faces there, which is what the sky sees. */
fn blade(own:vec3f,leaf:vec3f,crown:vec3f,wp:vec3f,ao:f32,soft:f32,sky:f32,gloss:f32) -> vec3f {
  // A photograph of a leaf on paper is brighter than the leaf on its tree: its neighbours take what it throws back.
  let colour=mix(vec3f(dot(own,vec3f(.3,.59,.11))),own,.98)*.74;
  let V=normalize(frame.eye.xyz-wp); let L=solar.sun.xyz; let wet=floor(sky)/255.;
  let sun=leafSun(wp+L*soft,crown,fract(sky))*mix(.46,1.,smoothstep(.16,.62,ao));
  let ndl=dot(leaf,L);
  // The same light falls on both sides, so leaves of one bough lie beside each other bright, dull and glowing.
  let front=max(ndl,0.)*.90+.10*max(dot(crown,L)*.5+.5,0.); let back=max(-ndl,0.);
  let grey=dot(colour,vec3f(.3,.59,.11)); let through=mix(vec3f(grey),colour,1.02)*vec3f(1.,1.05,.48);
  let ahead=.62+.62*pow(clamp(dot(V,-L),0.,1.),4.);
  let H=normalize(L+V); let rough=mix(.20,.09,wet); let wax=sunFacet(leaf,V,H,rough,vec3f(.038+.02*wet))*gloss;
  var c=solar.suncol.xyz*sun*(colour*front+through*back*ahead+wax*step(0.,ndl));
  c+=colour*skyLight(normalize(mix(leaf,crown,.62)),ao)*1.22*(1.+1.17*solar.phase.x);
  // The sky lies on the upper side of a smooth leaf as well.
  c+=solar.skyamb.xyz*gloss*(.012+.055*pow(1.-clamp(dot(leaf,V),0.,1.),5.))*clamp(reflect(-V,leaf).y*.6+.5,0.,1.)*ao*ao;
  // Deep in a crown light goes from leaf to leaf and turns green on the way.
  c+=colour*vec3f(.74,.96,.46)*(solar.skyamb.xyz*.17+solar.suncol.xyz*fract(sky)*.046)*(.35+.65*ao);
  return c+colour*localLight(wp,crown);
}
/** Snow lies on the upper side of a bough: white from above, dark from below. */
fn laden(wp:vec3f,top:f32,k:f32) -> f32 {
  let w=whiteAt(wp.y);
  if(w<=0.){return 0.;}
  return smoothstep(1.02-.56*w,1.28-.56*w,top+.9*k)*min(1.,w*3.)*.92;
}
// Ring of torn fibres shared with the two end faces. Each sector
// follows the same edge in the shadow and colour passes.
fn ripTip(i:f32,scar:vec4f) -> f32 {
  let a=i*.19634954;
  let crest=fract(sin((i+1.)*14.71+scar.w*2.13)*317.7);
  return scar.z+min(.24,scar.y)*(.32*cos(a-scar.w)+.26*crest+.17*crest*crest-.19);
}
fn severed(v:V) -> bool {
  if(v.wound.x<1. || v.rest.y>v.wound.z+.46){return false;}
  let t=fract(atan2(v.rest.z,v.rest.x)*.15915494+1.)*32.;
  let lo=floor(t);
  return v.rest.y<mix(ripTip(lo,v.wound),ripTip((lo+1.)%32.,v.wound),fract(t));
}
// Grain coordinates are tied to the standing wood, including when the
// stem falls. No screen-space noise, and no wrapping seam on the impact.
struct BarkSkin { colour:vec3f, normal:vec3f };
fn barkSkin(rest:vec3f,root:vec3f,scar:vec4f,layer:u32,base:vec3f,n:vec3f,range:f32) -> BarkSkin {
  let near=1.-smoothstep(17.,48.,range);
  if(near<=0.){return BarkSkin(base,n);}
  if(layer>=6u){
    // The bark of a scanned tree has everything but the moss at its foot and the years between one tree and the next.
    let q=textureSampleBias(noiseMap,smp,rest.xz*.9+rest.y*vec2f(.37,-.29)+root.xz*.1437,frame.grain.x).xyz; let green=(1.-smoothstep(.05,.9,rest.y+.9*(q.x-.5)))*smoothstep(.42,.62,q.y+.25*n.y);
    return BarkSkin(mix(base*(.82+.36*q.z),vec3f(.055,.066,.022)*(.5+1.1*q.x),green*.72*near*step(scar.x,.001)),n);
  }
  let seed=fract(root.xz*.1437+root.zx*.067);
  let a=vec2f(rest.x+.72*rest.z,rest.y);
  let b=vec2f(rest.z-.64*rest.x,rest.y);
  let coat=textureSampleBias(noiseMap,smp,seed+a*vec2f(.49,.23),frame.grain.x).xyz;
  let fibre=textureSampleBias(noiseMap,smp,seed.yx+b*vec2f(2.4,.38)+coat.xy*.028,frame.grain.x).xyz;
  let pore=textureSampleBias(noiseMap,smp,seed+a*vec2f(6.6,2.1)+fibre.xy*.014,frame.grain.x).xyz;
  let pale=layer==2u;
  let ash=dot(base,vec3f(.29,.61,.10));
  let scale=textureSampleBias(noiseMap,smp,seed.yx+b*vec2f(8.6,1.25)+pore.yz*.014,frame.grain.x).xyz;
  let grain=textureSampleBias(noiseMap,smp,seed+a*vec2f(19.,4.7)+fibre.xy*.033,frame.grain.x).xyz;
  let crevice=1.-smoothstep(.21,.38,scale.x+.37*(fibre.z-.5)+.2*(grain.z-.5));
  let rough=select(1.,.66,pale);
  let ridges=(fibre.x-.5)*1.2+(coat.y-.5)*.84+(pore.z-.5)*.59;
  let furrow=1.-smoothstep(.19,.39,fibre.y+.32*(coat.y+pore.x-1.));
  let wash=smoothstep(.54,.72,coat.z+.32*(fibre.y-.5)+.22*(pore.x-.5));
  var c=base;
  if(pale){
    // Beech has a fine, grey skin with irregular patches of lichen.
    c=mix(base,vec3f(.123,.115,.107)*(.77+1.2*ash),.83);
  }
  c*=clamp(1.+ridges*rough-.55*furrow+.61*(grain.z-.5)-.77*crevice*rough+.44*(scale.y-.5),.23,1.87);
  c=mix(c,vec3f(.19,.198,.139)*(.67+.66*pore.x),wash*.41);
  let moss=1.-smoothstep(.05,.44,rest.y+.57*(coat.y-.5)+.28*(fibre.x-.5)+.20*(grain.y-.5));
  c=mix(c,c*vec3f(.42,.62,.28)+vec3f(.012,.014,.006),moss*.91);
  var nor=normalize(n+rough*vec3f(fibre.y+pore.x-1.,(pore.z-.5)*.62,fibre.z+coat.x-1.)*.48);
  // A second, metre-scaled bark sample wraps in the wood's rest frame.
  // Changes in girth, taper and azimuth no longer stretch the same knot
  // down a whole trunk. Match both projections across the turning face.
  let close=1.-smoothstep(9.,29.,range);
  if(close>.001 && rest.y<6.){
    let uv=rest.xz*.87+seed+vec2f(.047,-.062)*(fibre.y-.5);
    let yy=rest.y*mix(.43,.86,seed.y)+seed.x+.024*(coat.z-.5);
    let uvx=vec2f(uv.y,yy); let uvz=vec2f(uv.x,yy);
    let w=n.x*n.x/max(.001,n.x*n.x+n.z*n.z);
    let a0=textureSampleBias(barkMap,smp,uvx,i32(layer),frame.grain.x).rgb;
    let b0=textureSampleBias(barkMap,smp,uvz,i32(layer),frame.grain.x).rgb;
    let ax=textureSampleBias(barkNormal,smp,uvx,i32(layer),frame.grain.x).xy-.5;
    let bz=textureSampleBias(barkNormal,smp,uvz,i32(layer),frame.grain.x).xy-.5;
    let relief=mix(vec3f(bz.x,bz.y,0.),vec3f(0.,ax.y,ax.x),w);
    let k=close*(1.-smoothstep(2.,6.,rest.y))*rough;
    let chip=mix(b0,a0,w);
    let luma=dot(chip,vec3f(.27,.61,.12));
    let weathered=mix(chip,luma*vec3f(1.07,1.,.87),.38)*(.58+.57*coat.x);
    c=mix(c,weathered,k*.58*(1.-moss*.68));
    nor=normalize(nor+1.45*k*(relief-n*dot(relief,n)));
  }
  if(scar.x>0. && rest.y<2.2){
    let face=vec2f(cos(scar.w),sin(scar.w));
    let radial=rest.xz/max(.01,length(rest.xz));
    let f=dot(radial,face);
    let load=sqrt(scar.x);
    let reach=min(.38,scar.y);
    let dy=(rest.y-scar.z+(.5-coat.z)*.105)/(.015+reach*(.11+1.35*load));
    let side=dot(radial,vec2f(-face.y,face.x));
    let gouge=length(vec2f(side/(.14+load*1.18),dy))+max(0.,.58-f)*2.;
    let rim=gouge+.37*(pore.z-.5)+(.46+.72*abs(dy))*(fibre.x-.5)+.4*(scale.z-.5)+.29*(grain.z-.5);
    let nick=1.-smoothstep(.95,1.05,rim);
    let heart=1.-smoothstep(.62,.89,rim);
    let split=smoothstep(.5,.93,scar.x)*(1.-smoothstep(.05,.17,abs(dy+.35*(fibre.x-.5))));
    let peel=mix(vec3f(.086,.035,.014),vec3f(.43,.23,.081),heart);
    let wood=peel*clamp(.75+(fibre.y-.5)*1.26+.81*(pore.z-.5)+1.52*(scale.y-.5)+.82*(grain.y-.5),.13,1.51);
    c=mix(c,wood,nick*(.45+.55*smoothstep(.003,.08,scar.x)));
    c=mix(c,vec3f(.029,.012,.005),split*.88);
    nor=normalize(nor+vec3f(side,-dy,side)*(.56*nick*(1.-heart)));
  }
  return BarkSkin(mix(base,c,near),normalize(mix(n,nor,near)));
}
@fragment fn fs(v:V,@builtin(front_facing) facing:bool) -> Lit {
  if(severed(v)){discard;}
  home=v.home;
  var share=trade(v.pos.xy,v.info.z);
  let layer=v.info.x;
  var left=1.; if(layer<128u){left=lensLeft(v.wp,v.uv,v.info.y,layer>=64u&&v.tint.w>.5&&v.tint.w<1.5); if(left<=0.){discard;} if(left<1.&&layer>=64u){share&=coverage(left,v.pos.xy); if(share==0u){discard;}}}
  var n=normalize(v.n);
  let dx=dpdx(v.wp); let dy=dpdy(v.wp); let ux=dpdx(v.uv)*frame.grain.y; let uy=dpdy(v.uv)*frame.grain.y;
  let det=ux.x*uy.y-uy.x*ux.y;
  let tx=normalize((dx*uy.y-dy*ux.y)*sign(det)+1e-7); let ty=normalize((dy*ux.x-dx*uy.x)*sign(det)+1e-7);
  let shaken=1.-smoothstep(.002,.39,v.wound.x)*.88;
  if(layer<64u&&v.year.w>1.5){
    let a=twigs(v.uv,layer,v.year.w)*left;
    if(a<.1){discard;}
    let albedo=mix(leafYear(vec3f(.10),v.tint.xyz,v.year),vec3f(.8,.84,.9),laden(v.wp,.16+.30*n.y,textureSampleBias(noiseMap,smp,v.uv*5.,frame.grain.x-.6).y)*.8*shaken);
    return Lit(finish(foliage(albedo,n,v.wp,mix(v.ao,1.,.4),.12,v.root.w),v.wp),coverage(a,v.pos.xy)&share);
  }
  if(layer<64u){
    var c=textureSampleBias(leafMap,smp,v.uv,layer,frame.grain.x-.7);
    // A flat spray seen from its edge would smear into a streak. Let the ones behind it show.
    let flatN=normalize(cross(dx,dy)); let toEye=normalize(frame.eye.xyz-v.wp);
    let edge=abs(dot(flatN,toEye));
    // With distance a spray of needles or leaves averages into a flat patch: break it up at the size of a pixel.
    let q=v.uv*9.+v.root.xz*.37+v.root.y; let far=smoothstep(.012,.04,length(fwidth(v.wp)));
    var g=0.;
    if(far>0.){
      // q spans nine repeats. Retain the -0.6 mip bias in the gradients.
      let freq=9.*exp2(-.6);
      let grain=textureSampleGrad(noiseMap,smp,q,ux*freq,uy*freq).yz;
      g=dot(grain-.5,vec2f(1.3,1.))*far;
    }
    // Near by it goes at one angle: half of its samples gone would draw lines across every leaf.
    let thin=smoothstep(.16,.46,edge); let close=1.-smoothstep(18.,40.,distance(v.wp,frame.eye.xyz));
    // A sprig is small enough to be seen from its edge like any leaf; only bunches have to hide that they are flat.
    let own=real(layer); let fine=own&&v.uv.y<.5;
    // Needles are finer than any pixel a few steps away. Cut out sharply there, a shoot would look like one broad leaf: let it stay a feather.
    let needle=layer==11u||layer==12u||layer==19u; let feather=select(0.,smoothstep(.8,2.6,log2(max(length(ux),length(uy))*2048.)),needle);
    let held=c.a-.40*g*select(1.,.35,own);
    let a=mix(sharpen(held),clamp(held*1.12,0.,1.),feather)*select(mix(thin,smoothstep(.30,.36,thin),close),select(smoothstep(.10,.34,edge),1.,fine),own)*left;
    
    let mask=coverage(a,v.pos.xy)&share;
    if(a<.1 || mask==0u){discard;}
    let m=unpackNormal(textureSampleBias(leafNormal,smp,v.uv,layer,frame.grain.x).xy);
    let crown=n;
    let face=normalize(cross(tx,-ty)); var bladeN=normalize(tx*m.x-ty*m.y+face*max(m.z,.15)); bladeN*=select(1.,-1.,dot(bladeN,toEye)<0.);
    n=normalize(n+(tx*m.x-ty*m.y)*.75);
    // Keep single leaves apart once they are smaller than a pixel.
    let mean=textureSampleLevel(leafMap,smp,v.uv,layer,5.).rgb;
    // Grain alone makes a carpet of a crown. Boughs are lighter and darker by the armful, old leaves and young.
    let armful=textureSampleLevel(noiseMap,smp,(v.rest.xz+v.rest.y*vec2f(.43,-.31))/5.3+v.root.xz*.071,2.).xy;
    var albedo=leafYear(max(mix(mean,c.rgb,select(1.45,1.02,own||layer==1u||(layer>=PHOTOS.x&&layer<=PHOTOS.y))),c.rgb*.35)*clamp(1.-.55*g,.45,1.5)*(.62+.76*smoothstep(.30,.70,armful.x)),v.tint.xyz*mix(vec3f(.90,1.,1.06),vec3f(1.12,1.02,.80),smoothstep(.35,.65,armful.y)),v.year);
    if(v.year.w<-.5){
      albedo=seasonal(albedo,v.wp.y);
      // Grasses and weeds dry with the slope they stand on, the petals among them keep their colour.
      albedo=strawed(albedo,.66*parched(v.root.xz,.40,v.wp.y)*smoothstep(.000,.012,albedo.g-max(albedo.r*1.02,albedo.b)));
      // A petal throws back two thirds of the light at most, and a yellow one hardly any blue: otherwise the whole flower burns out to white.
      let gold=smoothstep(.06,.30,min(albedo.r,albedo.g)-albedo.b)*smoothstep(.12,.40,albedo.g); albedo*=mix(vec3f(1.),vec3f(.98,.84,.30),gold); albedo*=.86/(1.+.85*dot(albedo,vec3f(.3,.59,.11)));
    }
    // The scan was taken on a wet spring day. Pines of a dry coast are olive.
    if(needle){albedo=mix(vec3f(dot(albedo,vec3f(.3,.59,.11))),albedo,.79)*vec3f(1.02,1.,.95);}
    var snow=0.;
    if(whiteAt(v.wp.y)>0.){
      let level=abs(flatN.y);
      let above=smoothstep(-.10,.22,dot(flatN*sign(flatN.y),toEye));
      let sNoise=textureSampleGrad(noiseMap,smp,q*.31,ux*1.85,uy*1.85).y;
      snow=laden(v.wp,mix(.10,mix(-.24,.62,above),level)+.10*n.y,sNoise)*(1.-(1.-shaken)*smoothstep(.12,.72,sNoise+.35));
      albedo=mix(albedo,vec3f(.8,.84,.9),snow);
    }
    if(own&&v.year.w<1.5){
      // Farther away a pixel holds many leaves, and what is left of their facing is that of the crown.
      let many=smoothstep(.006,.045,length(fwidth(v.wp))); let leafN=normalize(mix(bladeN,crown,mix(.18,.80,many)*(1.-snow)+snow));
      // A brush of needles has no side in the dark: what one lets by the next one throws back.
      return Lit(finish(blade(albedo,leafN,crown,v.wp,select(v.ao,mix(v.ao,1.,.30),needle),select(.22,.10,fine),v.root.w,(1.-snow)*mix(1.,.35,many)*select(1.,.30,needle)),v.wp),mask);
    }
    return Lit(finish(foliage(albedo,n,v.wp,v.ao,.22,v.root.w),v.wp),mask);
  }
  var c:vec3f; var m:vec3f;
  let rock=layer>=128u;
  if(rock){
    c=textureSampleBias(rockMap,smp,v.uv,layer-128u,frame.grain.x).rgb; m=unpackNormal(textureSampleBias(rockNormal,smp,v.uv,layer-128u,frame.grain.x).xy);
    // Pits and pores run together with distance. Left as sharp as close by they crawl over a far wall like worms.
    if(layer>=140u){m=normalize(vec3f(m.xy*mix(1.,.42,smoothstep(14.,90.,distance(v.wp,frame.eye.xyz))),m.z));}
  }else{
    c=textureSampleBias(barkMap,smp,v.uv,layer-64u,frame.grain.x).rgb; m=unpackNormal(textureSampleBias(barkNormal,smp,v.uv,layer-64u,frame.grain.x).xy);
  }
  let N=n;
  n=normalize(tx*m.x-ty*m.y+n*m.z);
  if(rock&&layer>=140u&&v.tint.w>1.9&&v.worn>.03){let b=broken(v.wp,N,dx,dy); let k=smoothstep(.25,.75,v.worn+(b.c.a-.5)*.5); c=mix(c,mix(vec3f(dot(b.c.rgb,vec3f(.3,.6,.1))),b.c.rgb,.42)*.9,k); n=normalize(mix(n,b.n,k));}
  // The two cliffs of the scans are worn round by the sea. Inland the same stone is broken into beds and blocks: the cracked face lies over them as well.
  if(rock&&v.tint.w>1.9&&layer<378u){let b=broken(v.wp,N,dx,dy); let g=clamp(dot(b.c.rgb,vec3f(.3,.6,.1))*4.9,.20,1.5); let much=select(.38,.62,layer>=140u); c*=mix(1.,g,much)*.95; n=normalize(n+(b.n-N)*1.1*much);}
  let rain=weatherAt(v.wp.xz);
  var wet=rain.y;
  if(rock){
    let uv=landUV(v.wp.xz);
    let e=textureSampleLevel(ecoMap2,edgeSmp,uv,2.);
    let q=textureSampleBias(noiseMap,smp,v.wp.xz/7.3,frame.grain.x).xyz;
    let l=dot(c,vec3f(.3,.6,.1));
    let mean=max(.04,dot(textureSampleLevel(rockMap,smp,v.uv,layer-128u,9.).rgb,vec3f(.3,.6,.1)));
    let grain=clamp(l/mean,.25,2.2);
    let wood=v.tint.w<1.9||layer-128u>=250u;
    // The scanned walls of tools/karta/litice.py keep the colours of their own weather: grey crust, ochre where it broke off, black where water runs.
    let wall=layer>=140u&&!wood;
    if(wall){c=mix(vec3f(1.),c/max(l,.02),.74)*rockTone(v.wp,e.y)*.235*pow(grain,1.18)*mix(vec3f(1.),v.tint.xyz,.22);}
    else if(!wood){c=mix(vec3f(1.),c/max(l,.02),.22)*rockTone(v.wp,e.y)*.35*mix(1.,grain,.85)*mix(vec3f(1.),v.tint.xyz,.4);}
    if(!wood){c=greyed(c)*.86;}
    let moss=smoothstep(.45,.85,N.y+.6*(q.x-.5))*smoothstep(.42,.75,e.z+.4*(q.y-.5))*smoothstep(1500.,1000.,v.wp.y);
    let under=textureSampleLevel(ecoMap,edgeSmp,uv,0.).z;
    let pocket=textureSampleBias(noiseMap,smp,v.wp.xz*.78+v.wp.y*.36,frame.grain.x);
    let deep=smoothstep(.14,.65,under);
    let green=smoothstep(.30,.72,pocket.y*.42+q.z*.41+.17*grain+.18*(N.y-.5));
    let dark=1.-smoothstep(.0,.6,v.wp.y-v.root.y);
    c*=1.-deep*(.24+.31*dark);
    c=mix(c,vec3f(.077,.094,.036)*(.48+1.1*l),max(moss*.50,green*deep*.50)*smoothstep(.10,.55,l*2.2));
    let lay=lyingAt(v.wp.xz);
    // Cushions of moss and grey lichen on what looks up and stands in the shade of leaves.
    let mossy=smoothstep(.40,.86,N.y*.55+pocket.x*.42+.22*(grain-1.))*smoothstep(.16,.60,lay.y+.5*under+(q.x-.5)*.35)*smoothstep(1650.,1250.,v.wp.y)*(1.-smoothstep(.45,.85,lay.x));
    c=mix(c,mix(vec3f(.098,.122,.040),vec3f(.178,.176,.082),pocket.z)*(.40+2.3*l),mossy*.42);
    let crust=smoothstep(.56,.70,pocket.w*.6+q.y*.4)*(1.-mossy)*smoothstep(.2,.7,N.y+.3); c=mix(c,c*vec3f(.60,.61,.57)+vec3f(.018),crust*.55);
    if(v.year.w<2.5&&v.info.z!=0u){
      let bed=bedding(v.wp,under,e.z,lay,q); let lift=v.wp.y-landAt(v.wp.xz);
      let size=clamp(v.root.w,.12,1.4); let rim=(.03+.13*size)*(.35+1.3*pocket.y)+(bed.a-.5)*.09*size;
      let k=(1.-smoothstep(rim*.35,rim,lift+.10*size*(1.-N.y)))*mix(.22,1.,smoothstep(.05,.55,N.y)); c=mix(c*mix(1.,.72,1.-smoothstep(0.,rim*2.4,lift)),bed.rgb*mix(.62,1.,bed.a),k);
      n=normalize(mix(n,vec3f(0.,1.,0.)*.6+n*.6,k*.6));
    }
    let snow=smoothstep(.45,.75,N.y+.5*(q.z-.5))*smoothstep(.35,.6,coldAt(e.x,v.wp.y)+.3*(q.x-.5));
    c=mix(c,vec3f(.80,.84,.90),snow);
    wet*=1.-snow;
    if(v.year.w>2.5){c=vec3f(.56,.60,.665)*(.62+.42*min(grain,1.6)); wet=0.;}
  }else{
    if(v.tint.w<.5){
      let bark=barkSkin(v.rest,v.root.xyz,v.wound,layer-64u,c,n,distance(v.wp,frame.eye.xyz));
      n=bark.normal; c=bark.colour;
    }
    // Limbs carry a ridge of snow; the wind plasters one side of the trunks.
    var snow=0.;
    if(whiteAt(v.wp.y)>0.){
      let q=textureSampleGrad(noiseMap,smp,v.uv*vec2f(3.,1.3)+v.root.xz*.31,ux*vec2f(3.,1.3),uy*vec2f(3.,1.3));
      snow=laden(v.wp,-.22+.95*max(n.y,0.)+.26*dot(N,vec3f(-.86,0.,-.51)),q.y)*.9*shaken;
    }
    let tide=(1.-smoothstep(.04,.65,v.wp.y-v.root.y+.09*(m.x+m.y)));
    let barkGain=select(mix(1.12,1.54,smoothstep(.07,1.74,v.rest.y)),1.10,layer>=70u)*(1.-.34*tide);
    c=mix(c,dot(c,vec3f(.23,.62,.15))*vec3f(.87,.78,.59),tide*.36);
    c=mix(c*barkGain*mix(vec3f(1.),v.tint.xyz,.24),vec3f(.8,.84,.9),snow);
    wet*=1.-snow;
  }
  let L=solar.sun.xyz; let V=normalize(frame.eye.xyz-v.wp);
  let sun=sunlit(v.wp+N*.05,N)*weatherLight(v.wp);
  c*=mix(1.,select(.6,.46,rock),wet);
  let ground=clamp((v.wp.y-v.root.y)*1.4+.45,.35,1.);
  let ao=mix(select(.20,select(.45,.22,layer>=140u&&v.tint.w>1.9),rock),1.,v.ao)*select(1.,mix(ground,1.,.35),rock);
  var o=c*(solar.suncol.xyz*clamp(dot(n,L),0.,1.)*clamp(dot(N,L)*5.+.6,0.,1.)*sun*.92+skyLight(n,ao)*ao+localLight(v.wp,n));
  if(wet>.01){
    // Rain leaves stone and bark under a running film.
    let grazing=pow(1.-clamp(dot(n,V),0.,1.),4.);
    o+=solar.skyamb.xyz*wet*select(.25*grazing,(.035+.40*grazing)*smoothstep(-.3,.7,n.y),rock)*ao;
    o+=solar.suncol.xyz*sun*wet*pow(clamp(dot(n,normalize(L+V)),0.,1.),70.)*.35*ao;
  }
  return Lit(finish(o,v.wp),share);
}

// ---------------------------------------------------------------- far images
struct I {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f,
  @location(1) a: vec4f,
  @location(2) b: vec4f,
  @location(3) c: vec4f,
  @location(4) @interpolate(flat) f0: vec4f,
  @location(5) @interpolate(flat) f1: vec2f,
  @location(6) @interpolate(flat) bend: vec3f,
  @location(7) @interpolate(flat) w: vec3f,
  @location(8) @interpolate(flat) tint: vec4f,   // leaf colour, coverage seed
  @location(9) @interpolate(flat) info: vec3f,   // layer, fade, yaw
  @location(10) spray: vec3f, // continuous billboard coordinates in metres, radius
  @location(11) @interpolate(flat) year: vec4f,  // autumn colour, share of leaves shed
  @location(12) @interpolate(flat) turned: vec2f, // share of autumn, weather and open sun
  @location(13) @interpolate(flat) home: vec4f,  // the ground it stands on, for light.wgsl
};
const FR=8.;
fn openMap(e:vec2f) -> vec3f {
  let p=vec2f(e.x-e.y,e.x+e.y)*.5;
  return normalize(vec3f(p.x,max(0.,1.-abs(p.x)-abs(p.y)),p.y));
}
fn sideOf(d:vec3f) -> vec3f {
  if(abs(d.y)>.999){return vec3f(1.,0.,0.);}
  return normalize(vec3f(d.z,0.,-d.x));
}
// Parallax moves the lookup by at most R*tan(angle) on the view
// plane for a parallel ray. Use the central ray as a footprint estimate.
// Keep the decision common to all four corners, fading in before a
// full pixel of shift. No change to atlas weights or shadow silhouettes.
fn depthWeight(d:vec3f,view:vec3f,radius2:f32) -> f32 {
  let cosine=max(.05,dot(d,view));
  let c2=cosine*cosine;
  let shift2=radius2*max(0.,1.-c2)/c2;
  return smoothstep(.25,1.,shift2);
}
fn imageVertex(i:u32,vertex:u32) -> I {
  let s=shown[i]; let k=known(s.x);
  let R=k.kind.centre.w*k.size;
  // Shear the distant crown around its foot to meet the tip of the
  // mesh. Look up its atlas in the undeformed space. The same vertex
  // path supplies the sun and the reflection pass.
  var bend=vec3f(0.);
  var light=s.y;
  if(upland(k)){
    let h=max(.1,k.kind.info.w*k.size);
    bend=habit(k,s.y).leader*(1.-min(.31,2.45/h));
    light&=0xffff81ffu;
  }
  let centre=turn(k.kind.centre.xyz,k.r.yaw)*k.size;
  let c=(k.warp*vec4f(k.r.p+centre+bend*centre.y,1.)).xyz;
  let ortho=frame.dir.w>.5;
  let world=select(frame.eye.xyz-c,frame.dir.xyz*4000.,ortho);
  let to=world-bend*(world.y/(1.+bend.y));
  let q=vec2f(f32(vertex&1u),f32(vertex>>1u))*2.-1.;
  var d=turn(normalize(to),-k.r.yaw);
  let flatView=normalize(vec3f(d.x,max(d.y,0.),d.z)+vec3f(1e-5,0.,0.));
  let r=sideOf(d); let u=cross(d,r);
  let local=r*q.x+u*q.y;
  let eye=turn(to,-k.r.yaw)/R;
  let view=select(local-eye,-d,ortho);
  let P=flatView.xz/(abs(flatView.x)+flatView.y+abs(flatView.z));
  let g=clamp((vec2f(P.x+P.y,P.y-P.x)*.5+.5),vec2f(0.),vec2f(.99999))*(FR-1.);
  let base=floor(g); let f=g-base;
  var o:I;
  var pick:array<vec2f,3>;
  pick[0]=base; pick[1]=min(base+1.,vec2f(FR-1.));
  if(f.x>f.y){pick[2]=base+vec2f(1.,0.);o.w=vec3f(1.-f.x,f.y,f.x-f.y);}
  else{pick[2]=base+vec2f(0.,1.);o.w=vec3f(1.-f.y,f.x,f.y-f.x);}
  o.f0=vec4f(pick[0],pick[1]); o.f1=pick[2];
  let span=frame.opts.y*R;
  let radius2=span*span/max(.01,dot(to,to));
  var t:array<vec4f,3>;
  for(var j=0;j<3;j++){
    let D=openMap(pick[j]/(FR-1.)*2.-1.);
    let a=sideOf(D); let b=cross(D,a);
    let den=min(dot(view,D),-.05);
    let h=local-view*(dot(local,D)/den);
    let weight=depthWeight(d,D,radius2);
    t[j]=vec4f(dot(h,a)*.5+.5,.5-dot(h,b)*.5,vec2f(dot(view,a),-dot(view,b))*(.5*weight/den));
  }
  o.a=t[0]; o.b=t[1]; o.c=t[2];
  let plane=turn(local,k.r.yaw)*R;
  o.wp=c+plane+bend*plane.y;
  o.bend=bend;
  o.pos=frame.vp*vec4f(o.wp,1.);
  o.tint=vec4f(leafTint(k,0.),f32(k.r.shade));
  o.info=vec3f(k.kind.info.z,f32(s.y&511u),k.r.yaw);
  // The first atlas tile changes abruptly when the camera crosses a
  // cell. Anchor detail and bare twigs to the quad, independent of it.
  o.spray=vec3f((q*.5+.5)*R,R);
  o.year=vec4f(ownColour(k),shedding(k));
  o.turned=vec2f(turning(k,.5),f32(light>>9u)/32768.);
  if(!ortho){settle(k.r.p,o.turned.y); o.home=home;}
  return o;
}
@vertex fn vsImage(@builtin(instance_index) i:u32,@builtin(vertex_index) v:u32) -> I {return imageVertex(i,v);}
fn inside(p:vec2f) -> f32 {return step(0.,min(min(p.x,p.y),min(1.-p.x,1.-p.y)));}
struct Crown { c: vec4f, n: vec4f };
fn crownAt(v:I) -> Crown {
  var t=array<vec4f,3>(v.a,v.b,v.c);
  var tile=array<vec2f,3>(v.f0.xy,v.f0.zw,v.f1);
  let layer=i32(v.info.x+.5);
  // A photograph that hardly counts, or that this ray misses, is not looked up at all.
  var share=max(v.w-.07,vec3f(0.)); share/=share.x+share.y+share.z;
  let slope=array<vec4f,3>(vec4f(dpdx(v.a.xy),dpdy(v.a.xy))*.62/FR,vec4f(dpdx(v.b.xy),dpdy(v.b.xy))*.62/FR,vec4f(dpdx(v.c.xy),dpdy(v.c.xy))*.62/FR);
  var c=vec4f(0.); var n=vec4f(0.);
  for(var j=0;j<3;j++){
    let uv0=t[j].xy;
    let dx=slope[j].xy*frame.grain.y; let dy=slope[j].zw*frame.grain.y;
    if(share[j]<=0.||any(abs(uv0-.5)>vec2f(.62))){continue;}
    var uv=uv0;
    if(any(t[j].zw!=vec2f(0.))){
      let near=clamp(uv0,vec2f(.002),vec2f(.998));
      let depth=textureSampleGrad(crownNormal,edgeSmp,(tile[j]+near)/FR,layer,dx,dy).a;
      uv+=t[j].zw*(1.-2.*depth);
    }
    let safe=clamp(uv,vec2f(.002),vec2f(.998));
    let s=textureSampleGrad(crownMap,edgeSmp,(tile[j]+safe)/FR,layer,dx,dy);
    if(s.a<.004){continue;}
    let m=textureSampleGrad(crownNormal,edgeSmp,(tile[j]+safe)/FR,layer,dx,dy);
    let w=share[j]*inside(uv);
    c+=vec4f(s.rgb*s.a,s.a)*w; n+=m*s.a*w;
  }
  let a=max(c.a,1e-4);
  return Crown(vec4f(c.rgb/a,c.a),n/a);
}
@fragment fn fsImage(v:I) -> Lit {
  home=v.home;
  let share=trade(v.pos.xy,u32(v.info.y+.5));
  let k=crownAt(v);
  // The photograph runs out of needles and leaves before the eye does: break its flat boughs up again.
  let q=v.spray.xy;
  let grain=textureSampleBias(noiseMap,smp,q*vec2f(.31,.39)+v.info.z,frame.grain.x-.5).yz;
  let g=dot(grain-.5,vec2f(1.3,1.));
  // A bare crown is a haze of twigs: most of the photograph falls away, brown wood stays.
  let bare=v.year.w*smoothstep(.0,.35,v.year.w);
  let px=max(length(fwidth(q))*.7,.02);
  let a=clamp((k.c.a-.46-.42*g-bare*(.12+.45*abs(g)))/max(fwidth(k.c.a),.16)+.5,0.,1.)*(1.-.56*bare);
  var mask=share;
  if(bare>.05){mask&=haze(a,q/exp2(round(log2(px))),u32(v.info.z*4096.));}else{mask&=coverage(a,v.pos.xy);}
  if(a<.1 || mask==0u){discard;}
  let n=leaderNormal(turn(k.n.xyz*2.-1.,v.info.z),v.bend);
  // Boughs that lie deep in the crown stand in the shade of those in front.
  let deep=smoothstep(.30,.80,k.n.w);
  // Shade is what is darker than the same crown on the whole, not what has dark leaves: a lentisk or a holm oak is no hole in the picture.
  let whole=textureSampleLevel(crownMap,edgeSmp,(v.f0.xy+.5)/FR,i32(v.info.x+.5),6.).rgb;
  let ao=clamp(dot(k.c.rgb,vec3f(1.))/max(dot(whole,vec3f(1.)),.03)*.66,.42,1.)*mix(.60,1.,deep);
  let armful=textureSampleLevel(noiseMap,smp,q/5.3+v.info.z,2.).x;
  let raw=k.c.rgb*mix(1.10,1.90,deep)*clamp(1.-.60*g,.45,1.5)*(.66+.68*smoothstep(.30,.70,armful));
  // Light falls through a crown without leaves.
  let open=mix(ao,1.,.65*bare);
  var albedo=leafYear(raw,v.tint.xyz,vec4f(v.year.xyz,min(1.,v.turned.x*(.62+.9*abs(g+.3)))));
  if(bare>0.){albedo=mix(albedo,leafYear(raw,v.tint.xyz,vec4f(0.,0.,0.,2.))*1.18,bare);}
  // The same leaves as close by, and as light: a wood on the next hill is no darker than the tree beside the road.
  albedo=mix(vec3f(dot(albedo,vec3f(.3,.59,.11))),albedo,1.22)*vec3f(1.30,1.27,1.02);
  let fall=normalize(frame.eye.xyz-v.wp).y;
  let snow=laden(v.wp,.06+.62*clamp(fall,-.4,1.)+.14*n.y+.14*(deep-.5),clamp(.5+1.1*g,0.,1.))*(1.-.45*bare);
  albedo=mix(albedo,vec3f(.8,.84,.9),snow);
  return Lit(finish(foliage(albedo,n,v.wp,open,v.spray.z*.35,v.turned.y),v.wp),mask);
}
