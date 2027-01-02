// The survey knows a height every two metres. Close to the eye the ground is cut finer, down to a hand's breadth, and
// every corner moves to where the scan of its own stone has it: rubble rises out of the turf, and a wall of rock gets
// ledges, corners and overhangs that cast shadows. Tyres still feel the plain survey, so the loose things stay low.
const SPAN=array<f32,20>(2.6,15.,2.4,2.4,1.25,2.3,3.6,2.7,2.5,13.,5.75,3.,34.,3.,2.4,2.2,46.,52.,14.4,4.);
const MEADOW=0; const TURF=1; const DRY=2; const NEEDLE=3; const LEAVES=4; const TRACK=5; const SCREE=6; const TALUS=7;
const PEBBLE=8; const DOLOMITE=9; const LEDGE=10; const CLIFF=11; const CRAG=12; const SNOW=13; const SOIL=14; const BOULDER=15;
const KARST=16; const SHELF=17; const CUTFACE=18; const TAR=19;                // tools/karta/tlo.py
const WALL_BIG=1.15; const WALL_MID=1.25;
const BONES=.85;                                                       // how far the highest block stands out of the earth
/** The scan's height at a coarseness that suits the distance between two corners. */
fn scanHeight(layer:i32,uv:vec2f,texel:f32) -> f32 {return textureSampleLevel(groundMap,smp,uv,layer,max(0.,log2(texel*2048.))).a;}
/** The two sides of a wall, as `wall` in land.wgsl papers it. */
fn sides(n:vec3f) -> vec2f {let w=pow(abs(vec2f(n.x,n.z)),vec2f(9.)); return w/(w.x+w.y+1e-5);}
/** No scan repeats up a wall or along it. A blurred noise picks the piece to read, and each piece lies at its own slant, as slabs of limestone do. */
struct Piece { a:vec2f, b:vec2f, ca:vec2f, cb:vec2f, f:f32 };
fn pieceAt(layer:i32,wp:vec3f,size:f32) -> Piece {
  let q=vec2f(wp.x*.8+wp.z*.6,wp.y*1.3);
  let pick=(textureSampleLevel(noiseMap,smp,q/(size*7.3),3.5).x+textureSampleLevel(noiseMap,smp,q.yx/(size*11.9)+.37,3.5).y)*10.; let i=floor(pick);
  let u=fract(sin(vec3f(i*12.99,i*78.23,i*39.35))*43758.5); let v=fract(sin(vec3f((i+1.)*12.99,(i+1.)*78.23,(i+1.)*39.35))*43758.5);
  let slant=select(select(1.15,.30,layer==CUTFACE),3.,layer==BOULDER); let ta=(u.z-.5)*2.*slant; let tb=(v.z-.5)*2.*slant;
  return Piece(u.xy,v.xy,vec2f(cos(ta),sin(ta)),vec2f(cos(tb),sin(tb)),smoothstep(.28,.72,pick-i));
}
fn slant(p:vec2f,c:vec2f) -> vec2f {return vec2f(c.x*p.x-c.y*p.y,c.y*p.x+c.x*p.y);}
fn wallHeight(layer:i32,wp:vec3f,k:vec2f,scale:f32,step_:f32) -> f32 {
  let size=SPAN[layer]*scale; let s=1./size; let e=pieceAt(layer,wp,size); var h=0.;
  for(var side=0;side<2;side++){
    if(k[side]<=.04){continue;}
    let uv=select(vec2f(wp.x,-wp.y)*s+.37,vec2f(wp.z,-wp.y)*s,side==0);
    var x=0.; var y=0.; if(e.f<.99){x=scanHeight(layer,slant(uv,e.ca)+e.a,step_*s); y=x;} if(e.f>.01){y=scanHeight(layer,slant(uv,e.cb)+e.b,step_*s); if(e.f>=.99){x=y;}}
    h+=mix(x,y,smoothstep(.15,.85,e.f+(y-x)*.8))*k[side];
  }
  return h;
}
/** Two hillsides of bare rock that a drone has flown over, in the channels: how far to the seam between rock and earth (.5 on it, more on the rock),
    grain, dryness of the earth, and how high the rock stands above the earth. They lie in pieces of some eighty metres, one hillside and the other in
    turn, each a little aslant to the last, so that no block is met twice. bones() of land.wgsl, scatter.wgsl and src/relief.cpp ask the same pieces. */
struct Bone { layer:i32, way:vec2f, off:vec2f, size:f32 };
fn boneChoice(p:vec2f) -> vec2f {
  let n=textureSampleLevel(noiseMap,smp,p/690.,3.); let pick=(n.x+n.z)*10.; return vec2f(floor(pick),smoothstep(.40,.60,fract(pick)));
}
fn boneOf(i:f32) -> Bone {
  let a=.55+(fract(i*.618034+.13)-.5)*1.1; let layer=KARST+(i32(i)&1);
  return Bone(layer,vec2f(cos(a),sin(a)),fract(vec2f(.75487767,.5698403)*(i+3.)*(i+6.)),SPAN[layer]);
}
fn bonesAt(p:vec2f,texel:f32) -> vec4f {
  let pick=boneChoice(p); var a=vec4f(0.); var b=vec4f(0.);
  if(pick.y<1.){let q=boneOf(pick.x); a=textureSampleLevel(groundMap,smp,slant(p,q.way)/q.size+q.off,q.layer,max(0.,log2(texel/q.size*2048.)));}
  if(pick.y>0.){let q=boneOf(pick.x+1.); b=textureSampleLevel(groundMap,smp,slant(p,q.way)/q.size+q.off,q.layer,max(0.,log2(texel/q.size*2048.)));}
  return mix(a,b,pick.y);
}
/** Where the rock shows: more of it the stonier a place is, always along its own outline. */
fn boned(field:f32,stony:f32,soft:f32) -> f32 {return smoothstep(.5-soft,.5+soft,field+(stony-.60)*.85)*smoothstep(.02,.14,stony);}
/** How far it is to the edge of the next road, up to five metres. */
fn wayOff(uv:vec2f) -> f32 {return (1.-textureSampleLevel(roadMap,edgeSmp,uv,0.).x)*8.-2.7;}
/** The plain triangle under a point: how steep the survey really stands there. Its normal map is softer. */
fn plainNormal(xz:vec2f) -> vec3f {
  let q=(xz-LAND0)/CELL; let c=vec2i(floor(q)); let f=q-floor(q); let b=landHeight(c+vec2i(1,0)); let d=landHeight(c+vec2i(0,1)); var g:vec2f;
  if(f.x+f.y<1.){let a=landHeight(c); g=vec2f(b-a,d-a);}else{let a=landHeight(c+vec2i(1,1)); g=vec2f(a-d,a-b);}
  return normalize(vec3f(-g.x/CELL,1.,-g.y/CELL));
}
/** Where rock may stand out, by the steepness of the survey. */
fn craggy(slope:f32) -> f32 {return smoothstep(.62,1.25,slope);}
fn raised(w:vec3f) -> vec3f {
  let dist=distance(w,frame.lodEye.xyz);
  if(frame.relief.x<.5||dist>820.||w.y<-1.){return w;}
  let uv=landUV(w.xz);
  let t=textureSampleLevel(landNormal,edgeSmp,uv,0.).xy*2.-1.; let up=sqrt(max(.004,1.-dot(t,t)));
  // Only what runs on from one survey triangle to the next may steer a corner, or the skin tears along their edges.
  let slope=length(t)/max(.05,up)*1.12;
  let way=wayOff(uv); let dress=textureSampleLevel(dressMap,edgeSmp,uv,0.);
  let tame=max(smoothstep(.2,.5,dress.x),step(.06,dress.y));
  let step_=max(.12,dist*.009);                                          // about the distance between two corners
  var o=w;
  // Round the broken lip of a road cut before imposing the bedding.
  // The compact filter removes the preferred direction of the survey
  // diagonals. Do not touch carriageways, yards or the tide line.
  let edge=smoothstep(.74,2.36,way)*(1.-smoothstep(4.5,5.29,way))*(1.-tame)
           *smoothstep(.22,.68,slope)*smoothstep(1.4,4.8,w.y)*(1.-smoothstep(52.,116.,dist));
  if(edge>.001){
    let a=vec2f(.74,.22); let b=vec2f(-.22,.74);
    let q=w.xz;
    let avg=.25*(landAt(q+a)+landAt(q-a)+landAt(q+b)+landAt(q-b));
    let noise=textureSampleLevel(noiseMap,smp,q/6.35,1.).xy-.5;
    let debris=textureSampleLevel(noiseMap,smp,(q+noise*.36)/2.7,1.4).z-.5;
    o.y+=edge*(.83*clamp(avg-w.y,-.245,.245)+.16*noise.x+.111*debris);
  }
  let crag=craggy(slope)*smoothstep(.5,4.6,way)*(1.-dress.x)*smoothstep(820.,520.,dist)*smoothstep(-1.,1.5,w.y);
  if(crag>.01){
    let out=normalize(vec3f(t.x+1e-5,0.,t.y)); let k=sides(out);
    // On a wall two corners stand far apart up and down: what is finer than that would only crumple it.
    let gap=step_*max(1.,slope)*.95;
    let n2=textureSampleLevel(noiseMap,smp,w.xz/247.,0.);
    let big=wallHeight(CUTFACE,w,k,WALL_BIG,gap); let mid=wallHeight(LEDGE,w,k,WALL_MID,gap);
    // Beds that weathered back leave the ones above them standing out.
    let l=(w.y+.055*w.x+.035*w.z+5.*n2.y)/27.; let a=textureSampleLevel(noiseMap,smp,vec2f(l,(w.x-w.z)*.0021),max(0.,log2(gap*512./27.))).xy;
    let bed=smoothstep(.30,.62,a.x*.6+a.y*.4);
    // The same fissure turns a corner continuously instead of switching axes.
    let gx=textureSampleLevel(noiseMap,smp,vec2f(w.z/38.,(w.y+w.z*.6)/190.),2.).xy;
    let gz=textureSampleLevel(noiseMap,smp,vec2f(w.x/38.,(w.y+w.x*.6)/190.),2.).xy;
    let gully=mix(gz,gx,k.x);
    let deep=mix(.7,1.9,smoothstep(1.2,3.,slope));
    let h=.40*big+.26*mid+.20*bed+.14*smoothstep(.02,.30,abs(gully.x-.5)*1.5+abs(gully.y-.5)*.8);
    o+=(out*.95+vec3f(0.,.18,0.))*clamp((h-.22)*1.5,0.,1.)*deep*crag;
  }
  let near=smoothstep(46.,20.,dist)*smoothstep(.25,2.4,way); let blocks=smoothstep(225.,120.,dist)*smoothstep(1.5,5.5,way);
  let soft=(1.-crag)*(1.-tame)*smoothstep(-.4,.6,w.y);
  if(soft*max(near,blocks)>.01){
    let n1=textureSampleLevel(noiseMap,smp,w.xz/1730.,0.); let n2=textureSampleLevel(noiseMap,smp,w.xz/247.,0.); let n3=textureSampleLevel(noiseMap,smp,w.xz/31.,0.);
    let eco=textureSampleLevel(ecoMap,edgeSmp,uv,0.); let eco2=textureSampleLevel(ecoMap2,edgeSmp,uv,0.);
    let lush=clamp(eco2.z+(n2.x-.5)*.5,0.,1.); let forest=smoothstep(.34,.70,eco.z+(n3.x-.5)*.42);
    let stony=karst(n1,n2,n3,slope,eco.x,w.y,lush,forest);
    if(stony>.03){let b=bonesAt(w.xz,step_); o.y+=b.w*BONES*boned(b.x,stony,.16)*blocks*soft*smoothstep(1.2,3.2,w.y);}
    if(near>.01){
      let s=1./SPAN[SCREE]; let stone=scanHeight(SCREE,w.xz*s,step_*s);
      let lump=textureSampleLevel(noiseMap,smp,w.xz/2.7,1.).x-.5; let swell=textureSampleLevel(noiseMap,smp,w.xz/9.3+.3,1.).y-.5;
      o.y+=((stone-.42)*.14*stony+lump*.11*(1.-stony*.6)+swell*.12)*near*soft;
    }
  }
  // Wheels have pressed ruts into it. In a level pit the water lies smoothly over the bed.
  if(dist<46.){o.y+=printAt(w.xz,max(.85,log2(step_/.05))).x*(1.-crag);}
  let m=mireAt(w.xz).x;
  if(m>.04){
    let mip=max(1.6,log2(step_*36.));
    let n=textureSampleLevel(noiseMap,smp,w.xz/3.6,mip).x-.5+.45*(textureSampleLevel(noiseMap,smp,w.xz/1.45,mip).y-.5);
    let water=puddleAt(w.xz,m);
    let rimDry=1.-smoothstep(.001,.028,water);
    o.y+=n*.044*smoothstep(.06,.30,m)*smoothstep(70.,28.,dist)*rimDry;
    if(water>.0015){
      // Only the free surface can rise or fall here. Never disturb the
      // surveyed bed used by the tyres, or push a wave through the bank.
      var wave=0.;
      let uv=(w.xz-frame.waterGrid.xy)*frame.waterGrid.z;
      if(frame.waterGrid.w>0. && all(abs(uv-.5)<vec2f(.49))){
        let edge=.5-max(abs(uv.x-.5),abs(uv.y-.5));
        wave=textureSampleLevel(wakeMap,edgeSmp,uv,0.).x*frame.waterGrid.w*smoothstep(.01,.10,edge)*smoothstep(.002,.065,water);
      }
      let wShare=smoothstep(.0015,.036,water);
      o.y=mix(o.y,max(o.y,w.y+water+wave),wShare);
    }
  }
  return o;
}
