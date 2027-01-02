// Grass, flowers, ferns and pebbles strewn around the eye, decided on the graphics card.
struct Layer {
  a: vec4f,   // spacing, reach, first kind, kinds
  b: vec4f,   // rule, smallest, largest, share kept far away
  grid: vec4u, // first workgroup, row width, exclusive end, radius in cells
};
struct Strew { caps: vec4u, lens: vec4f, layers: array<Layer,11> };
@group(1) @binding(0) var<storage,read_write> plants: array<Plant>;
@group(1) @binding(1) var<storage,read> kinds: array<Kind>;
@group(1) @binding(2) var<storage,read_write> calls: array<atomic<u32>>;
@group(1) @binding(3) var<storage,read_write> shown: array<vec2u>;
@group(1) @binding(4) var<storage,read_write> blades: array<Plant>;
@group(1) @binding(5) var<uniform> strew: Strew;
@group(1) @binding(6) var<storage,read_write> tally: array<atomic<u32>>;

fn random4(p:vec2i,seed:i32) -> vec4f {
  var v=vec4u(vec2u(p),u32(seed),u32(p.x*7+p.y*13+seed*101));
  v=v*1664525u+1013904223u;
  v.x+=v.y*v.w; v.y+=v.z*v.x; v.z+=v.x*v.y; v.w+=v.y*v.z;
  v=v^(v>>vec4u(16u));
  v.x+=v.y*v.w; v.y+=v.z*v.x; v.z+=v.x*v.y; v.w+=v.y*v.z;
  return vec4f(v>>vec4u(8u))/16777216.;
}
struct Site { ok:bool, p:vec3f, n:vec3f, slope:f32, eco:vec4f, eco2:vec4f, road:f32, n1:vec4f, n2:vec4f, dist:f32, crop:Crop };
fn look(xz:vec2f,reach:f32,tall:f32,spread:f32) -> Site {
  var s:Site; s.ok=false;
  let d2=distance(xz,frame.lodEye.xz);
  if(d2>reach){return s;}
  let uv=landUV(xz);
  if(any(uv<vec2f(.001))||any(uv>vec2f(.999))){return s;}
  let y=landAt(xz);
  s.p=vec3f(xz.x,y,xz.y);
  s.dist=distance(s.p,frame.lodEye.xyz);
  if(s.dist>reach){return s;}
  for(var k=0;k<6;k++){if(dot(frame.planes[k].xyz,s.p+vec3f(0.,tall*.5,0.))+frame.planes[k].w < -tall){return s;}}
  let t=textureSampleLevel(landNormal,edgeSmp,uv,0.).xy*2.-1.;
  s.n=normalize(vec3f(t.x,sqrt(max(.004,1.-dot(t,t))),t.y));
  s.slope=length(t)/max(.05,s.n.y);
  s.eco=textureSampleLevel(ecoMap,edgeSmp,uv,0.);
  s.eco2=textureSampleLevel(ecoMap2,edgeSmp,uv,0.);
  // The map holds the metres from the edge of the carriageway, 2.7 there and less on it.
  let beside=(1.-textureSampleLevel(roadMap,edgeSmp,uv,0.).x)*8.-2.7;
  // Keep the rough verge on dirt. Check the exact carriageway at paved edges.
  let bare=bareTo(xz); if(beside<min(.34,bare*.6-.06)){return s;}
  if(beside<2.4){
    let way=roadAt(xz,y);
    // The ground shader discards the cut inside the arch. It cannot
    // support a loose stone or a tuft on the invisible face of the cut.
    if(way.bore||(way.kind<5u&&way.off<spread)){return s;}
  }
  s.road=clamp(.64+.16*(1.-beside/max(bare,.2)),0.,.80);
  s.n1=textureSampleLevel(noiseMap,smp,xz/247.,0.);
  s.n2=textureSampleLevel(noiseMap,smp,xz/31.,0.);
  s.crop=cropAt(xz); if(s.crop.edge<.5||s.crop.code>6){s.crop.code=0;}
  // Nothing grows on the stone floors of the towns or on the washed rock of the shore.
  s.ok=s.eco2.w<.47&&y>1.3&&textureSampleLevel(dressMap,edgeSmp,uv,0.).x<.36&&textureSampleLevel(dressMap,edgeSmp,uv,0.).y<.79&&mireAt(xz).x<.13;
  return s;
}
var<private> loose:f32;   // earth that could carry a blade, whatever the wood above it says
/** Where soft turf covers the ground, matching the terrain material. */
fn turf(s:Site) -> f32 {
  let wood=smoothstep(.22,.55,s.eco.z+(s.n2.x-.5)*.35);
  let n1=textureSampleLevel(noiseMap,smp,s.p.xz/1730.,0.);
  // On the stone, grass keeps to tufts in the cracks.
  let tuft=smoothstep(.56,.64,textureSampleLevel(noiseMap,smp,s.p.xz/9.7,0.).x);
  // Use the same outcrop boundary as the stone material. A tuft can
  // survive in a fissure but dense grass stops at the limestone face.
  let forest=smoothstep(.34,.70,s.eco.z+(s.n2.x-.5)*.42)*(1.-.72*smoothstep(.50,.62,s.n2.z*.6+s.n1.w*.4));
  let rock=karst(n1,s.n1,s.n2,s.slope,s.eco.x,s.p.y,clamp(s.eco2.z+(s.n1.x-.5)*.5,0.,1.),forest);
  let stony=boned(bonesAt(s.p.xz,.2).x,rock,.09)*(1.-.24*tuft*smoothstep(1.15,.8,s.slope));
  let bed=smoothstep(.60,.70,s.eco.y);
  let shore=smoothstep(.34,.42,s.eco2.w);
  let track=smoothstep(.58,.70,s.road+(s.n2.x-.5)*.2);
  let snow=smoothstep(.35,.5,coldAt(s.eco2.x,s.p.y)+(s.n2.x-.5)*.26);
  loose=(1.-stony)*(1.-bed)*(1.-shore)*(1.-snow)*(1.-smoothstep(.72,.80,s.road+(s.n2.x-.5)*.1))*smoothstep(1.35,.95,s.slope);
  return clamp((1.-stony)*(1.-wood*.50)*(1.-bed)*(1.-shore)*(1.-track)*(1.-snow),0.,1.);
}
fn show(lod:u32,kind:u32,id:u32,fade:u32) {
  let bucket=lod*strew.caps.z+kind; let cap=strew.caps.w;
  let slot=atomicAdd(&calls[bucket*5u+1u],1u);
  if(slot>=cap){atomicSub(&calls[bucket*5u+1u],1u);return;}
  shown[bucket*cap+slot]=vec2u(id,fade|canopy);
}
@compute @workgroup_size(8,8) fn main(@builtin(workgroup_id) block:vec3u, @builtin(local_invocation_id) cell:vec3u) {
  // All invocations of this group select the same layer. Empty grids
  // have equal start/end indices and are skipped by the search.
  var layer=0u;
  while(layer<10u&&block.x>=strew.layers[layer].grid.z){layer+=1u;}
  let L=strew.layers[layer];
  let n=block.x-L.grid.x;
  let tile=vec2u(n%L.grid.y,n/L.grid.y);
  let g=vec3u(tile*8u+cell.xy,layer);
  let rule=i32(L.b.x);
  let step=L.a.x;
  let half=i32(L.grid.w);
  if(i32(g.x)>2*half||i32(g.y)>2*half){return;}
  if(rule==6){
    let q=gravelAt(vec2i(floor(frame.lodEye.xz/GRIT))+vec2i(g.xy)-half); let d=distance(q.p,frame.lodEye.xz); if(d>L.a.y){return;}
    let uv=landUV(q.p); let beside=(1.-textureSampleLevel(roadMap,edgeSmp,uv,0.).x)*8.-2.7; if(beside>1.7){return;}
    let p=vec3f(q.p.x,landAt(q.p),q.p.y); if(distance(p,frame.lodEye.xyz)>L.a.y){return;}
    for(var k=0;k<6;k++){if(dot(frame.planes[k].xyz,p)+frame.planes[k].w < -.08){return;}}
    let way=roadAt(q.p,p.y); if(way.kind>5u||way.bore||q.d.w>strewn(way,q.p)){return;}
    if(coldAt(textureSampleLevel(ecoMap2,edgeSmp,uv,0.).x,p.y)>.42||mireAt(q.p).x>.25){return;}
    let slot=atomicAdd(&tally[3],1u); if(slot>=strew.caps.w*2u){return;}
    // They lie behind the grass in the same row of records: no card has to bind a ninth buffer for them.
    blades[strew.caps.x+strew.caps.y+slot]=Plant(p,bitcast<u32>(q.r*smoothstep(1.,.70,d/L.a.y))); return;
  }
  let c=vec2i(floor(frame.lodEye.xz/step))+vec2i(g.xy)-half;
  let r=random4(c,i32(g.z)*37+5);
  let xz=(vec2f(c)+.5+(r.xy-.5)*.96)*step;
  let spread=select(select(.32,.58,rule==1),1.29,g.z==6u);
  let s=look(xz,L.a.y,1.2,spread);
  if(!s.ok){return;}
  let far=s.dist/L.a.y;
  // Thin out towards the edge of the ring, before looking any further. None vanishes at once: each sinks into the turf on its own stretch of the way.
  let keep=mix(1.,L.b.w,smoothstep(.20,1.,far)); if(r.z>keep){return;}
  var rise=smoothstep(0.,.17,keep-r.z);
  // The rings of grass overlap: the wider one is up before the finer one goes down.
  if(rule==1){
    // The half-screen pass has a shorter horizon. Tie the outer band to
    // the actual reach of the preceding ring, including in split view.
    let scale=select(strew.layers[0].a.y/54.,strew.layers[1].a.y/132.,layer==6u);
    // No advancing wall of identical tips. A whole tuft rises together,
    // but the transition starts on a different metre for each world cell.
    let span=L.b.z-L.b.y;
    let offset=(r.w-.5)*span*.84;
    rise*=smoothstep((L.b.y-.31*span+offset)*scale,(L.b.z+.31*span+offset)*scale,s.dist);
    if(rise<=.01){return;}
  }
  let shelf=catchment(s.p,s.eco.z,s.n.y,s.n2)*(1.-smoothstep(.49,.66,s.road))*(1.-frame.season.w*.74);
  var chance=0.;
  // The layers know of each other: rubble thickens below an outcrop, herbs and ferns stand where bushes and trunks give shade.
  let lay=lyingAt(xz); let patchy=textureSampleLevel(noiseMap,smp,xz/5.9,0.); let tongue=(patchy.x-.5)*.5+(patchy.y-.5)*.3;
  let rubble=smoothstep(.10,.55,lay.x+tongue*.6)*(1.-smoothstep(.45,.62,s.road)); let under=smoothstep(.16,.62,lay.y+tongue*.7)*(1.-smoothstep(.45,.62,s.road))*smoothstep(1.15,.8,s.slope)*smoothstep(1700.,1400.,s.p.y)*(1.-.8*frame.season.w);
  let wood=s.eco.z; var lush=clamp(s.eco2.z+(s.n1.x-.5)*.5+.34*lay.y,0.,1.);
  let q=fract(r.z*977.13+r.w*3.1);
  let crop=s.crop.code;
  if(crop>0&&rule>1&&!(rule==2&&crop==1)){return;}
  if(rule==0||rule==1){
    let soil=turf(s);
    chance=max(smoothstep(.14,.62,soil),.55*under*smoothstep(.34,.60,patchy.z))*(1.-.82*rubble)*smoothstep(1660.,1420.,s.p.y);
    // Close by, single blades and short tufts stand on every bit of earth, thick in patches: no bank is bald beside a road.
    if(layer==10u){chance=max(chance,loose*mix(.42,.95,smoothstep(.34,.60,patchy.y*.6+patchy.w*.4))*(1.-.5*rubble)*smoothstep(1660.,1420.,s.p.y));}
    var special=0u; var grown=1.;
    if(crop==0){
      chance=max(chance,.46*shelf*smoothstep(.34,.64,s.n2.y));
      if(s.slope<.22 && s.p.y<990. && s.road<.57){
        let pasture=textureSampleLevel(pastureMap,edgeSmp,pastureUV(xz),0,0.).xy;
        let cover=smoothstep(.10,.33,pasture.x)*(1.-smoothstep(.12,.22,s.slope));
        let fresh=smoothstep(.28,.84,pasture.x);
        grown=mix(1.,.37+.93*fresh,cover)*(1.+.35*pasture.y);
        lush=mix(lush,.19+.78*fresh,cover);
        chance=mix(chance,max(chance,(.84+.14*fresh)*smoothstep(.19,.61,soil)),cover*(1.-smoothstep(.25,.6,s.eco.z))*(1.-smoothstep(.16,.48,coldAt(s.eco2.x,s.p.y))));
      }
    }
    if((crop==1||crop==5)&&s.road>.55){return;}                        // the plough stops short of the road
    if(crop==1||crop==6){
      let stage=textureSampleLevel(pastureMap,edgeSmp,pastureUV(xz),1,0.).x;
      let cereal=smoothstep(.39,.76,stage);
      let stubble=smoothstep(.78,.89,stage)*(1.-frame.season.x);
      chance=1.; special=select(2000u,2041u,r.x<cereal);
      grown=mix(.76,1.96,cereal)*(1.-.72*max(stubble,frame.season.y));
    }
    else if(crop==2){return;}
    else if(crop==3){chance*=select(0.,.8,abs(fract(s.crop.v/2.6)-.5)<.20); grown=.6;}
    else if(crop==5){if(abs(fract((s.crop.v+.85)/1.7)-.5)>.24){return;} chance=1.; special=2045u; grown=1.45;}

    if(q>chance){return;}
    let grow=rise*smoothstep(1.,.74+.11*r.x,far);
    if(grow<.006){return;}
    let slot=atomicAdd(&tally[u32(rule)],1u);
    let cap=select(strew.caps.y,strew.caps.x,rule==0);
    if(slot>=cap){return;}
    let at=select(strew.caps.x,0u,rule==0)+slot;
    let high=(1.+.55*under)*mix(1.,.55,smoothstep(700.,1350.,s.p.y))*mix(.62,1.25,smoothstep(.25,.75,lush))*(.6+.8*s.n2.z)*(1.-.46*frame.season.w);
    // Carry displacement per clump instead of evaluating all scans
    // for each vertex. Wheel prints are added per blade in grass.wgsl.
    var root=Plant(s.p,0u);
    if(crop==0 && s.dist>9. && s.dist<150.){
      let highGround=raised(s.p);
      root.p=mix(s.p,highGround-vec3f(0.,printAt(s.p.xz,1.).x,0.),smoothstep(9.,16.,s.dist));
    }
    // The blades are the undergrowth of the scanned tufts (tools/karta/trave.py), which stand out of them.
    let tall=select(high*.80,1.,crop==1||crop==6||crop==5)*grown*(1.-.35*shelf);
    let green=select(u32(lush*2030.),special,special>0u);
    // Ten height bits, ten seed bits and eleven colour bits. The spare
    // high bit records the source grid, not the moving camera's radius.
    let ring=select(0u,0x80000000u,layer==6u);
    root.w=ring|(u32(clamp(tall*grow*.5,0.,1.)*1023.)<<21u)|(u32(r.w*1023.)<<11u)|green;
    blades[at]=root;
    return;
  }
  var size=mix(L.b.y,L.b.z,r.w*r.w);
  var kind=u32(L.a.z);
  let pick=fract(r.w*61.7+r.x*7.);
  if(rule==2){      // flowers of the open meadow, in drifts of one kind
    let drift=smoothstep(.46,.66,s.n2.y)*smoothstep(.38,.6,s.n1.z);
    chance=turf(s)*(drift*.95+.09)*smoothstep(1560.,1300.,s.p.y)*clamp(1.+.8*frame.season.x-3.*frame.season.w,0.,1.8);
    if(crop==1){chance=.30*smoothstep(.50,.66,s.n2.y)+.02; kind+=1u;}            // poppies among the wheat
    else{kind+=u32(clamp(floor((s.n1.y*2.2-.75+pick*.42)*L.a.w),0.,L.a.w-1.));}
  }else if(rule==3){ // taller tufts and weeds
    let sod_=turf(s);
    // Tufts stand thick where the soil is deep, and singly in every pocket of earth: along a road and between the stones they are most of what one sees.
    chance=max(max(sod_*(.50+.48*smoothstep(.42,.66,s.n2.x)),loose*mix(.34,.88,smoothstep(.38,.60,patchy.y*.6+patchy.w*.4)))*smoothstep(1650.,1300.,s.p.y),.86*under*smoothstep(.30,.55,patchy.w));
    // Nettles and docks are guests. The grasses stand in companies, one of them at home here and another there.
    let guest=fract(r.y*31.7)<.13; let clan=fract(pick*.46+s.n2.y*1.9+s.n1.z*.7);
    kind+=u32(select(2.+floor(clan*(L.a.w-2.)),floor(pick*2.),guest));
  }else if(rule==4){ // ferns under the trees
    let colony=smoothstep(.34,.58,s.n2.y*.52+s.n2.x*.48);
    chance=max(.87*shelf*colony,.6*smoothstep(.25,.6,wood)*smoothstep(.42,.62,s.n2.y)*smoothstep(1.05,.7,s.slope)*(1.-smoothstep(.4,.6,s.road))*smoothstep(1180.,900.,s.p.y)*mix(.16,1.,smoothstep(420.,640.,s.p.y))*(1.-s.eco2.x)*(1.-.85*frame.season.w));
    chance=max(chance,.84*under*smoothstep(.16,.42,wood+.5*(lush-.45))*smoothstep(.36,.60,patchy.y*.6+s.n2.y*.4));
    size*=mix(1.,.72+.13*s.n2.y,shelf);
    kind+=u32(floor(pick*L.a.w));
  }else if(rule==7){ // dead wood: boughs and splinters that came down from the crowns
    chance=(.62*smoothstep(.25,.6,wood)*smoothstep(.40,.62,patchy.z*.6+s.n2.x*.4)+.30*under)*smoothstep(1.05,.75,s.slope)*(1.-smoothstep(.40,.55,s.road))*(1.-s.eco2.x);
    kind+=u32(floor(pick*L.a.w));
  }else{            // pebbles and loose stones
    let stony=smoothstep(.35,.8,s.slope)*smoothstep(1.2,.95,s.slope)*smoothstep(.05,.5,s.eco.x);
    let verge=smoothstep(.30,.5,s.road)*smoothstep(.80,.62,s.road);
    let bed=smoothstep(.6,.72,s.eco.y)+smoothstep(.33,.42,s.eco2.w);
    chance=clamp(stony*.8+verge*.55+bed*.6+.05+shelf*.39,0.,1.)*(1.-s.eco2.x*.8);
    chance=max(chance,.94*rubble*(1.-s.eco2.x*.8));
    // At the foot of every block lies what frost broke off it.
    let seam=bonesAt(xz,.3).x; let forest_=smoothstep(.34,.70,s.eco.z+(s.n2.x-.5)*.42); let rocky=karst(textureSampleLevel(noiseMap,smp,xz/1730.,0.),s.n1,s.n2,s.slope,s.eco.x,s.p.y,lush,forest_);
    let hem=1.-smoothstep(.03,.17,abs(seam+(rocky-.60)*.85-.46)); let fringe=hem*smoothstep(.12,.45,rocky)*(1.-.6*forest_);
    chance=max(chance,fringe*.34); if(fringe>.3){size*=.62;}
    if(g.z==8u){chance=max(max(rubble,fringe*.78),.16*smoothstep(.5,.8,s.slope)+.20*bed);}      // the fines lie only where something bigger broke
    if(s.road>.84){chance=0.;}
    kind+=u32(floor(pick*L.a.w));
  }
  if(q>chance){return;}
  var foot=s.p;
  if(rule!=5){foot=raised(s.p);}
  if(rule==5){
    size=mix(size,min(size,.62),smoothstep(.30,.45,s.road));                 // big ones lie farther off, where stones.cpp can answer for them
    // Fit all three coordinates. On a cut the displacement can be
    // sideways, so sampling only its height suspends chips on the lip.
    let r=.16*size;
    let c=raised(s.p);
    let a=raised(vec3f(xz.x+r,landAt(xz+vec2f(r,0.)),xz.y));
    let b=raised(vec3f(xz.x-r,landAt(xz-vec2f(r,0.)),xz.y));
    let d=raised(vec3f(xz.x,landAt(xz+vec2f(0.,r)),xz.y+r));
    let e=raised(vec3f(xz.x,landAt(xz-vec2f(0.,r)),xz.y-r));
    let low=min(min(a.y,b.y),min(d.y,e.y));
    let rough=length((a+b+d+e)*.25-c);
    let support=1.-smoothstep(.29,.87,rough/max(.04,r));
    let steep=1.-smoothstep(.87,1.43,s.slope);
    size*=support*steep;
    if(size<.023){return;}
    foot=c;
    foot.y=min(c.y,low)-size*(.025+.055*s.slope);
    let press=printAt(xz,1.); foot.y-=.10*size*clamp(press.z*1.4+press.y,0.,1.);
  }
  size*=rise*smoothstep(1.,.72,far);
  let info=kinds[kind];
  let px=info.centre.w*size*info.tint.w*strew.lens.x/max(.5,s.dist);
  if(px<.35){return;}
  let id=atomicAdd(&tally[2],1u);
  if(id>=u32(strew.lens.y)){return;}
  // The last fraction of the fade must not plateau at 30% size.
  let scale=clamp(size*.5,0.,.996);
  let root=foot-vec3f(0.,.03*size,0.);
  if(rule!=5){canopy=skyOver(root);}
  plants[id]=Plant(root,kind|(u32(r.x*255.)<<6u)|(u32(scale*255.)<<14u)|(u32(r.y*1023.)<<22u));
  let first=clamp((px-30.)/22.,0.,1.); let second=clamp((px-11.)/8.,0.,1.);
  if(first>0.){show(0u,kind,id,select(255u,u32(first*255.),first<1.));}
  if(first<1.&&second>0.){show(1u,kind,id,select(select(255u,u32(second*255.),second<1.),256u+u32(first*255.),first>0.));}
  if(second<1.){show(2u,kind,id,select(255u,256u+u32(second*255.),second>0.));}
}
@compute @workgroup_size(1) fn close() {
  let a=min(atomicLoad(&tally[0]),strew.caps.x);
  let b=min(atomicLoad(&tally[1]),strew.caps.y);
  let K=strew.caps.z;
  atomicStore(&calls[3u*K*5u+1u],a);
  atomicStore(&calls[3u*K*5u+6u],b);
  atomicStore(&calls[3u*K*5u+10u],min(atomicLoad(&tally[3]),strew.caps.w*2u));
}
