// Roads belong to the ground. A fragment looks up the carriageway it lies on and paints asphalt, lines and verges itself,
// so there is no second surface above the land that could flicker against it.
@group(0) @binding(21) var<storage,read> roadCells: array<u32>;
@group(0) @binding(22) var<storage,read> roadLine: array<vec4f>;

struct Road {
  off:f32,       // metres beyond the edge, negative on the carriageway
  u:f32, s:f32,  // across, to the right, and along
  half:f32, kind:u32, way:u32, bend:f32,
  side:vec2f,
  bore:bool,     // inside the tube of a tunnel
  flags:u32, adjoining:f32, pavedArm:bool,
  rise:f32,      // terrain height minus the banked road plane
  washout:f32,   // loss of support beyond the edge stripe
};
var<private> lane:Road;
fn noRoad() -> Road {return Road(1e3,0.,0.,3.,9u,0u,0.,vec2f(0.,1.),false,0u,100.,false,0.,0.);}
fn roadAt(p:vec2f,y:f32) -> Road {
  var r=noRoad();
  let c=vec2i(floor((p-LAND0)/16.));
  if(any(c<vec2i(0))||c.x>=1280||c.y>=1024){return r;}
  let entry=roadCells[c.y*1280+c.x]; let first=(entry>>8u)&0x7fffffu; let count=entry&255u;
  for(var i=0u;i<count;i++){
    let a=roadLine[3u*(first+i)]; let d=a.zw-a.xy; let l=max(length(d),1e-3); let v=d/l;
    let q=p-a.xy; let run=dot(q,v); let t=clamp(run/l,0.,1.); let side=vec2f(-v.y,v.x);
    let across=dot(q,side); let far=length(q-v*(t*l));
    let b=roadLine[3u*(first+i)+1u]; let half=mix(b.z,b.w,t);
    var off=far-half;
    if(off>r.off&&off>2.85){continue;}
    let e=roadLine[3u*(first+i)+2u]; let kind=u32(e.y);
    let u=select(-far,far,across>=0.);
    let rise=y-(mix(b.x,b.y,t)-clamp(u,-half,half)*e.w);
    if((kind&32u)!=0u){
      // The vault: upright walls under a round arch. Nothing of the hill is drawn in it.
      let w=half+1.05; let k=abs(across)/(w+.085);
      // Hide the vertical slice of earth right down to the fitted deck.
      // The longitudinal overlap is only for cracks between segments,
      // so it must not punch a hole in the approach outside a portal.
      let front=(kind&8u)!=0u;
      let back=(kind&16u)!=0u;
      // At a bend the tangent of the first or last cross-section
      // differs from the segment chord. Clip against the exact plane.
      let plane=run+across*e.z;
      let after=select(run>-.2,plane>=.002,front);
      let before=select(run<l+.2,plane<=l-.002,back);
      let floorGap=select(.06,.004,(run>=0.||front)&&(run<=l||back));
      // The carriageway is banked. The spring line of the arch is
      // horizontal, measured from the centre of the road instead.
      let aboveAxis=y-mix(b.x,b.y,t);
      // Above the maintenance walk the arch projects beyond the floor.
      // Only trim the steep cliff here, never the approach under a tyre.
      let lip=(front&&plane<.002&&plane>-1.55)||(back&&plane>l-.002&&plane<l+1.55);
      let exposed=lip&&y>mix(b.x,b.y,run/l)-clamp(across,-half,half)*e.w+.135;
      if(k<1.&&((after&&before&&rise>floorGap)||exposed)&&aboveAxis<2.19+4.092*sqrt(max(0.,1.-k*k))){r.bore=true;}
      if(rise>1.2){continue;}
    }
    if(abs(rise)>2.4){continue;}
    let way=(kind>>6u)&127u;
    let flags=kind>>13u;
    let role=flags&7u;
    // A side road ends on the axis of the through road. Its circular cap
    // can extend past the opposite verge when the side road is wider.
    // Shorten the cap along its tangent only. Keep a little overlap between
    // the individual segments of the arm on the outside of a tight bend.
    if(role==2u||role==3u){
      let past=max(0.,select(run-l,-run,role==2u)-.12);
      off=sqrt(far*far+15.*past*past)-half;
    }
    let tagged=(flags&15u)!=0u;
    let adjacent=tagged&&(r.flags&15u)!=0u&&way!=r.way;
    // Distances to *distinct* connected streets. The second closest spline
    // segment usually belongs to the same street and is not a junction.
    let sealed=(kind&7u)<5u;
    // Preserve the centre paint across the mouth, in either submission order.
    // Only the narrow strip around the through road's axis gets precedence.
    let oldRole=r.flags&7u;
    let through=adjacent&&role==1u&&(oldRole==2u||oldRole==3u)&&abs(u)<.68;
    let keep=adjacent&&oldRole==1u&&(role==2u||role==3u)&&abs(r.u)<.68;
    if(keep||(off>=r.off && !through && !(adjacent&&sealed&&r.kind==5u&&off<0.))){
      if(adjacent&&off<r.adjoining){r.adjoining=off; r.pavedArm=sealed;}
      continue;
    }
    if(adjacent&&r.kind<5u&&r.off<0.&&!sealed){
      if(off<r.adjoining){r.adjoining=off; r.pavedArm=false;}
      continue;
    }
    if(adjacent&&r.off<r.adjoining){r.adjoining=r.off; r.pavedArm=r.kind<5u;}
    if(!tagged){r.adjoining=100.; r.pavedArm=false;}
    r.off=off; r.u=u; r.s=e.x+t*l; r.half=half; r.kind=kind&7u; r.way=way; r.bend=e.z; r.side=side; r.flags=flags; r.rise=rise;
    if((kind&24u)!=0u){r.bend=select(-2.,2.,(kind&16u)!=0u)*e.z/l;}
  }
  if(r.adjoining<2.8&&r.kind<5u&&r.pavedArm){
    let h=max(0.,1.-abs(r.adjoining-r.off)/5.6);
    r.off-=1.4*h*h*(1.-smoothstep(1.4,2.8,max(r.off,r.adjoining)));
  }
  return r;
}

fn stripe(x:f32,wide:f32,fw:f32) -> f32 {return clamp((wide*.5-abs(x))/fw+.5,0.,1.)*min(1.,wide/fw);}
fn dashes(s:f32,length_:f32,period:f32,fw:f32) -> f32 {
  let x=abs(fract(s/period)-.5)*period;      // the gap lies around the middle of the period
  return mix(clamp((x-(period-length_)*.5)/fw+.5,0.,1.),length_/period,smoothstep(period*.4,period*1.2,fw));
}
/** White lines, as they are painted in Croatia. */
fn laneLines(r:Road,fu:f32,fs:f32) -> f32 {
  let a=abs(r.u); let big=smoothstep(4.6,9.,r.half); var m=0.;
  if(r.kind<=1u){
    if((r.flags&1024u)!=0u){
      // From a dual carriageway to two-way traffic. Lose the lane
      // marking first, then bring the two inner edges together.
      let two=smoothstep(8.5,10.65,r.half);
      let split=smoothstep(4.7,7.6,r.half);
      let rim=mix(r.half-.30,r.half-2.36,big);
      let centre=stripe(a-.98*split,mix(.14,.18,split),fu);
      let diagonal=stripe((fract((r.s-a*1.25)/2.)-.5)*2.,.24,max(fu,fs));
      let hatch=diagonal*(1.-smoothstep(.65,.88,a))*smoothstep(5.9,7.8,r.half)*(1.-smoothstep(8.3,8.9,r.half));
      let dash=two*stripe(a-4.68,.16,fu)*dashes(r.s,6.,18.,fs);
      return max(max(dash,hatch),max(centre,stripe(a-rim,mix(.14,.22,big),fu)));
    }
    let rim=mix(r.half-.30,r.half-2.36,big);
    m=stripe(a-rim,mix(.14,.22,big),fu);
    if(r.kind==0u){
      var divider=stripe(a-.98,.18,fu);
      if((r.flags&384u)!=0u){
        let d=(r.s-r.bend)*select(1.,-1.,(r.flags&128u)!=0u);
        let taper=smoothstep(0.,8.,d);
        let border=.98+1.25*taper*(1.-smoothstep(9.,17.,d));
        let hatch=stripe((fract((d-a*.8)/1.42)-.5)*1.42,.27,max(fu,fs));
        divider=max(stripe(a-border,.18,fu),hatch*(1.-smoothstep(border-.2,border,a))*smoothstep(1.02,1.15,a))*smoothstep(-1.2,.1,d);
      }
      m=max(m,divider);
    }
    else{m=max(m,mix(stripe(r.u,.14,fu)*dashes(r.s,4.,10.,fs),stripe(a-.17,.13,fu),big));}
    if(big>.55){m=max(m,stripe(a-4.68,.16,fu)*dashes(r.s,6.,18.,fs));}
    return m;
  }
  if(r.kind==5u){return 0.;}
  let tight=smoothstep(.0085,.0125,abs(r.bend));
  if(r.kind<=3u||r.half>3.4){
    let gap=dashes(r.s,select(3.,4.,r.kind==2u),select(9.,10.,r.kind==2u),fs);
    m=stripe(r.u,.12,fu)*mix(gap,1.,tight);
  }
  if(r.kind==2u||r.half>3.45){m=max(m,stripe(a-(r.half-.26),.12,fu));}
  return m;
}
fn lines(r:Road,fu:f32,fs:f32) -> f32 {
  let original=laneLines(r,fu,fs);
  if(r.adjoining>=2.8){return original;}
  let role=r.flags&7u;
  let feather=max(.024,max(fu,fs));
  let edge=smoothstep(1.0,2.75,r.adjoining);
  // Leave the main centre marking intact across a side entrance. The rim
  // stops short of the radius. Do not draw a stop bar across the exit lane.
  if(role==1u||!r.pavedArm){return original*mix(edge,1.,1.-smoothstep(.4,1.35,abs(r.u)));}
  var ink=original*edge;
  if((role==2u||role==3u)&&r.adjoining>.15){
    let u=r.u*select(1.,-1.,role==2u);
    let half=r.half;
    let row=1.25-r.adjoining;
    let j=fract((u-.10)*4./(half-.24))-.5;
    let tri=(.45+.82*row)-abs(j);
    let aa=feather*4./(half-.24);
    let face=smoothstep(-aa,aa,tri)*smoothstep(-.54-feather,-.54+feather,row)*(1.-smoothstep(-feather,feather,row));
    let limit=smoothstep(.06,.14,u)*(1.-smoothstep(half-.22,half-.12,u));
    ink=max(ink,limit*face*(1.-smoothstep(.1,.28,feather)));
  }
  return ink;
}
fn frontage(r:Road) -> bool {
  return (r.flags&select(16u,32u,r.u>0.))!=0u;
}

// Bits 0..30 always reference the segment list. A flagged 16 metre cell
// also owns a turn guide and a 17x17 sample grid, shared at its borders.
fn streetTile(p:vec2f) -> u32 {
  let c=vec2i(floor((p-LAND0)/16.));
  if(any(c<vec2i(0))||c.x>=1280||c.y>=1024){return 0u;}
  if((roadCells[c.y*1280+c.x]&0x80000000u)==0u){return 0u;}
  let page=roadCells[1280*1024+c.y/8*160+c.x/8];
  return roadCells[page+u32((c.y%8)*8+c.x%8)];
}
fn streetSample(i:u32) -> vec3f {
  let v=roadCells[i];
  return vec3f(f32(v&255u)/255.,f32((v>>8u)&255u)/255.,f32(v>>16u)/16.-512.);
}
fn streetLight(w:vec3f,dist:f32) -> vec3f {
  let tile=streetTile(w.xz);
  if(tile==0u){return vec3f(0.);}
  let uv=fract((w.xz-LAND0)/16.)*16.;
  let i=tile+8u+u32(uv.x)+17u*u32(uv.y);
  let f=fract(uv);
  let l=mix(mix(streetSample(i),streetSample(i+1u),f.x),
            mix(streetSample(i+17u),streetSample(i+18u),f.x),f.y);
  let height=w.y-l.z;
  let fade=(1.-smoothstep(86.,134.,dist))*smoothstep(-1.3,-.35,height);
  return vec3f(l.xy*fade,height);
}
fn guidePoint(tile:u32) -> vec2f {
  return bitcast<vec2f>(vec2u(roadCells[tile],roadCells[tile+1u]));
}
// Nearest point on a short bend. The extensions matter on the outside
// where a round end cap would otherwise leave a bulb of excess asphalt.
fn turnGuide(p:vec2f,r:Road) -> vec3f {
  let tile=streetTile(p);
  if(tile==0u){return vec3f(0.);}
  let reach=bitcast<f32>(roadCells[tile]);
  if(reach<=0.){return vec3f(0.);}
  let mid=guidePoint(tile+4u);
  let rad=distance(p,mid);
  if(rad>11.9){return vec3f(0.);}
  let a=guidePoint(tile+2u); let b=guidePoint(tile+6u);
  var prev=a; var best=999.; var signedSide=1.; var endWeight=0.;
  for(var j=1;j<=14;j++){
    let t=f32(j)/14.;
    let q=mix(mix(a,mid,t),mix(mid,b,t),t);
    let d=q-prev; let v=p-prev;
    let u=dot(d,v)/max(.0001,dot(d,d));
    let delta=v-d*clamp(u,select(0.,-16.,j==1),select(1.,17.,j==14));
    let dd=dot(delta,delta);
    if(dd<best){
      best=dd;
      signedSide=select(-1.,1.,d.x*delta.y-d.y*delta.x>=0.);
      endWeight=abs((f32(j-1)+clamp(u,0.,1.))/7.-1.);
    }
    prev=q;
  }
  // Interpolating unsigned distances pinches off the stripe when two
  // slightly different tangents straddle a pixel near the join.
  let blend=smoothstep(.67,.99,endWeight)*smoothstep(reach*.64,reach+.1,rad);
  // Past an end cap its tangent flips sides. Only the narrow paint
  // band needs the signed blend, the outer gutter uses radial distance.
  let radial=sqrt(best);
  let ink=abs(mix(signedSide*radial,r.u,blend));
  let dst=mix(ink,mix(radial,abs(r.u),blend),smoothstep(.45,1.6,radial));
  return vec3f(dst,1.-smoothstep(reach-.1,reach+.22,rad),1.-smoothstep(9.4,11.8,rad));
}
// Flush stone on the outside of the bend. It can carry a tyre just like
// the apron, and drains into a course that follows the lane all the way.
fn cornerStones(p:vec2f,c:vec3f,turn:vec3f,fw:f32,grit:vec4f) -> vec3f {
  let edge=turn.x-4.15;
  if(turn.z<.001||edge<-.45){return c;}
  let q=vec2f(.94*p.x+.34*p.y,-.34*p.x+.94*p.y);
  let row=floor(q.y/.62);
  let h=fract(sin(row*78.233+1.7)*43758.5);
  let len=.72+.62*h;
  let cell=vec2f(q.x/len+h*7.,q.y/.62);
  let gap=(.5-abs(fract(cell)-.5))*vec2f(len,.62);
  let seam=stripe(min(gap.x,gap.y),.021,fw);
  let noise=fract(sin(dot(floor(cell),vec2f(12.9,78.2)))*43758.5);
  var stone=vec3f(.318,.302,.27)*(.78+.28*grit.x+.18*noise)*(1.-.47*seam);
  let gutter=vec3f(.157,.146,.126)*(.80+.29*grit.y)*(1.-.50*stripe(edge-.06,.031,fw));
  stone=mix(gutter,stone,smoothstep(.175-fw,.175+fw,edge));
  return mix(c,stone,turn.z*smoothstep(-.07-fw,-.07+fw,edge));
}

fn urbanPaint(turn:vec3f,r:Road,fu:f32,fs:f32) -> f32 {
  var normal=lines(r,fu,fs);
  if(turn.z>0.){
    normal*=1.-turn.z*smoothstep(.5,1.5,abs(r.u));
    normal=mix(normal,stripe(turn.x,.138,max(fu,fs)),turn.y);
  }
  if(!frontage(r)){return normal;}
  // Recessed gutters replace the painted edge inside a town.
  if((r.flags&64u)!=0u){
    let rib=abs(fract(r.u/.88)-.5)*.88;
    return stripe(rib,.47,fu)*(1.-smoothstep(r.half-.48,r.half-.38,abs(r.u)));
  }
  return normal*(1.-smoothstep(.5,1.2,abs(r.u)));
}

struct Paint { c:vec3f, slope:vec2f, slick:f32, white:f32 };
/** Dalmatian asphalt: crushed limestone, pale and polished on the old roads, dark and even on the motorway. */
/** Crushed stone in its binder: one chip to a cell, no two alike and no tile to give it away. x how far into a chip, y its own shade. */
fn chips(p:vec2f) -> vec2f {
  let c=floor(p); let f=p-c; var near=9.; var second=9.; var tone=0.;
  for(var y=-1;y<=1;y++){for(var x=-1;x<=1;x++){
    let o=vec2f(f32(x),f32(y)); var h=fract((c+o).xyx*vec3f(.1031,.1030,.0973)); h+=dot(h,h.yzx+33.33); let k=fract((h.xxy+h.yzz)*h.zyx);
    let d=o+.12+.76*k.xy-f; let q=dot(d,d);
    if(q<near){second=near; near=q; tone=k.z;}else if(q<second){second=q;}
  }}
  return vec2f(sqrt(second)-sqrt(near),tone);
}
/** Which piece of a tile to read here: two broad noises of odd sizes choose, so that no choice comes round again within sight. */
fn piece(p:vec2f,size:f32) -> f32 {
  return (textureSampleLevel(noiseMap,smp,p/(size*13.1),4.).x+textureSampleLevel(noiseMap,smp,p.yx/(size*19.7)+.43,4.).y)*13.;     // from a blurred copy: a fine-grained choice would comb the ground
}
/** The noise without its tile: every few hand's breadths another piece of it, turned another way, one passing into the next. */
fn stir(p:vec2f,size:f32,dx:vec2f,dy:vec2f) -> vec4f {
  let k=piece(p,size); let i=floor(k); let f=smoothstep(.25,.75,k-i);
  let a=sin(vec2f(3.1,7.7)*i)*.5+i*vec2f(.137,.311); let b=sin(vec2f(3.1,7.7)*(i+1.))*.5+(i+1.)*vec2f(.137,.311);
  let ta=i*2.4; let tb=ta+2.4; let ra=mat2x2f(cos(ta),sin(ta),-sin(ta),cos(ta)); let rb=mat2x2f(cos(tb),sin(tb),-sin(tb),cos(tb));
  let x=textureSampleGrad(noiseMap,smp,ra*p/size+a,ra*dx/size,ra*dy/size); let y=textureSampleGrad(noiseMap,smp,rb*p/size+b,rb*dx/size,rb*dy/size);
  // Two noises laid over each other lose contrast: give it back.
  return (mix(x,y,f)-.5)/sqrt(f*f+(1.-f)*(1.-f))+.5;
}
fn dice(a:f32,b:f32) -> vec4f {let v=vec4f(sin(a*12.9898+b*78.233),sin(a*39.346+b*11.135),sin(a*73.156+b*52.235),sin(a*27.17+b*96.31)); return fract(v*43758.5453);}
/** What years of traffic write on a road. Every stretch has its own dice, so no two are alike. x darker, y tar, z old skin gone, w a mend. */
fn history(r:Road,p:vec2f,old_:f32,fu:f32,fs:f32,mottle:vec4f) -> vec4f {
  let way=f32(r.way)+.5; var o=vec4f(0.);
  // Rubber: a pair of strokes where somebody braked late or let the clutch go, fading in and torn off.
  for(var n=0;n<2;n++){
    let len=mix(31.,47.,f32(n)); let c=floor(r.s/len); let d=dice(c+f32(n)*31.7,way); if(d.x>.34){continue;}
    let from_=d.y*len*.5; let to=from_+5.+d.z*(len*.5-6.); let at=r.s-c*len; let side=(d.w-.5)*1.7*r.half+(at-from_)*(d.y-.5)*.035;
    let mark=max(stripe(r.u-side-.76,.17,fu),stripe(r.u-side+.76,.17,fu)*step(.3,d.z));
    o.x=max(o.x,mark*smoothstep(from_,from_+3.5,at)*smoothstep(to,to-.5,at)*(.30+.40*d.x)*(.55+.9*mottle.y));
  }
  // Oil: drops where engines stand and drip, a larger stain now and then.
  let spot=vec2f(r.u,r.s*.62)/1.1; let sc=floor(spot); let sd=dice(sc.x+way*3.,sc.y); let sr=length(spot-sc-.25-.5*sd.xy)*(.7+.9*mottle.x)+(mottle.y-.5)*.05; let sw=sd.w*sd.w*sd.w;
  o.x=max(o.x,(1.-smoothstep(.015+.12*sw,.05+.24*sw,sr))*step(.93,sd.z)*(.16+.20*sd.w));
  if(old_>.0){
    // A trench for a pipe, cut across and filled again, its edges sealed with tar.
    let c=floor(r.s/71.); let d=dice(c,way+3.); let at=r.s-c*71.-8.-d.y*52.; let skew=at+r.u*(d.z-.5)*.35+(mottle.x-.5)*.05; let wide=.26+.34*d.w;
    if(d.x<.42){let in_=1.-smoothstep(wide-fs,wide+fs,abs(skew)); o.w=max(o.w,in_*.85); o.y=max(o.y,stripe(abs(skew)-wide,.035,fs)*.8);}
    // Crocodile skin where the ground beneath gives way, mostly under the outer wheel.
    let sick=smoothstep(.69,.80,mottle.w*.35+textureSampleLevel(noiseMap,smp,p/23.7,0.).x*.65+.10*smoothstep(1.6,.4,abs(-r.off-.9)));
    if(sick>.01){let q=chips(p/.17); o.z=sick*(1.-smoothstep(.02,.08+fu*3.,q.x))*old_*smoothstep(.060,.018,max(fu,fs)); o.x=max(o.x,sick*mix(.10,.22,smoothstep(.018,.060,max(fu,fs)))*old_);}
  }
  return o;
}
/** When a length of road was last laid: every hundred metres or so another year, here and there one lane alone. x age, 0 black and new, 1 worn down to the stone;
    y its own tone; z how near the joint to the next length is. */
fn laid(r:Road,fu:f32) -> vec3f {
  let way=f32(r.way)+.5; let big=r.kind<=1u&&r.half>7.; let most=select(select(select(1.,.86,r.kind==3u),.74,r.kind==2u),.58,r.kind<=1u); let long=83.;
  let t=r.s/long+.31*sin(r.s/217.+way); let i=floor(t); let d=dice(i,way+5.); let before=dice(i-1.,way+5.);
  // Every third length lasts as long as its neighbour: otherwise the road would be striped like a flag.
  let a=select(d,before,d.w<.34); var age=most*(.30+.70*sqrt(a.x)); var tone=a.y;
  if(r.kind>=2u&&a.z>.66&&r.half>2.6){let lane_=step(0.,r.u); if(lane_==step(.83,a.z)){age*=.62; tone=mix(tone,a.w,.5);}}
  // On a main road lorries wear out the outer lane. It is milled off and laid anew by itself, for a few hundred metres on one side, and the edge of that runs along with you.
  if(big){
    let t2=r.s/271.+.23*sin(r.s/463.+way*2.); let side=step(0.,r.u); let e=dice(floor(t2),way*3.+side*17.); let outer=smoothstep(-.5,.5,(abs(r.u)-4.52)/max(fu,.02));
    let lane_=select(1.-outer,outer,e.y>.30); let new_=step(.46,e.x)*lane_; age=mix(age,select(age*.22,most*(.75+.45*e.w),e.x>.84),new_); tone=mix(tone,e.z,new_);
  }
  let f=t-i; return vec3f(age,tone,stripe(min(f,1.-f)*long,.05,.05));
}
/** Bitumen poured into the cracks: across the road where the cold tears it, along it where the wheels bend it. */
fn poured(r:Road,p:vec2f,fu:f32,fs:f32,age:f32) -> f32 {
  let way=f32(r.way)+.5; let w=textureSampleLevel(noiseMap,smp,vec2f(r.u/9.1+way*.37,r.s/17.3),4.6).xy-.5; let j=textureSampleLevel(noiseMap,smp,p/2.3,clamp(log2(max(fu,fs)*220.),3.2,8.)).xy-.5; var o=0.;
  for(var n=0;n<2;n++){
    let long=select(8.7,21.3,n==1); let c=floor(r.s/long); let d=dice(c+f32(n)*17.3,way+1.7); if(d.x>age*.62){continue;}
    let at=r.s-(c+.25+.5*d.y)*long-r.u*(d.z-.5)*.7-w.x*3.4-j.x*.34; let end=(d.w*1.7-.55)*r.half; let side=select(-1.,1.,d.z>.5);
    o=max(o,stripe(at,(.022+.045*d.w)*(.5+j.y*1.9+.5),fs)*(.72+.5*w.y)*smoothstep(-.25,.05,side*(r.u-end)));
  }
  for(var n=0;n<2;n++){
    let t=r.s/37.+.5*f32(n); let d=dice(floor(t)+f32(n)*41.3,way+8.1); if(d.x>age*.78){continue;}
    let f=fract(t); let at=r.u-(d.y-.5)*1.6*r.half-w.y*2.6-j.y*.30; o=max(o,stripe(at,(.022+.045*d.w)*(.5+j.x*1.9+.5),fu)*(.72+.5*w.x)*smoothstep(.02+.3*d.z,.06+.3*d.z,f)*smoothstep(.98,.93,f));
  }
  return o;
}
/** A worn road as it was photographed, grey about one, with its slope: two pieces of it, turned at random, one passing into the next. */
fn tarAt(p:vec2f,dx:vec2f,dy:vec2f) -> vec4f {
  let k=piece(p,3.1); let i=floor(k); let f=smoothstep(.32,.68,k-i); var o=vec4f(0.);
  for(var n=0;n<2;n++){
    let w=select(1.-f,f,n==1); if(w<=0.){continue;}
    let j=i+f32(n); let t=j*2.4+.3; let way=vec2f(cos(t),sin(t)); let s=1./SPAN[TAR]; let uv=slant(p,way)*s+fract(vec2f(.75487767,.5698403)*j*(j+3.));
    let gx=slant(dx,way)*s; let gy=slant(dy,way)*s; let c=textureSampleGrad(groundMap,smp,uv,TAR,gx,gy); let m=textureSampleGrad(groundNormal,smp,uv,TAR,gx,gy).xy*2.-1.;
    o+=w*vec4f(c.r/.085,slant(vec2f(m.x,-m.y),vec2f(way.x,-way.y)),c.a);
  }
  return o;
}
fn asphalt(p:vec2f,dx:vec2f,dy:vec2f,r:Road,dist:f32) -> Paint {
  let fu=max(.004,abs(dot(dx,r.side))+abs(dot(dy,r.side))); let fw=vec2f(r.side.y,-r.side.x); let fs=max(.004,abs(dot(dx,fw))+abs(dot(dy,fw)));
  let own=fract(f32(r.way)*.618034);
  let turn=vec2f(.8*p.x-.6*p.y,.6*p.x+.8*p.y);
  let near=smoothstep(60.,8.,dist); let close=smoothstep(16.,12.,dist);
  var grit=vec4f(.5); if(dist<62.){grit=stir(p,1.53,dx,dy);}
  let coarse=stir(turn,5.9,dx,dy);
  let cloud=textureSampleGrad(noiseMap,smp,turn/41.7+own,dx/41.7,dy/41.7); let wide=textureSampleLevel(noiseMap,smp,p/310.,0.);
  let lay=laid(r,fu); let modern=1.-lay.x;
  let worn=clamp(lay.x*1.08-.06+.34*(wide.x-.5)+.22*(cloud.z-.5),0.,1.);
  // New asphalt is black and even. Ten winters later the tar is gone from the top and the pale limestone in it shows.
  var c=mix(mix(vec3f(.060,.061,.063),vec3f(.108,.106,.102),smoothstep(0.,.45,worn)),vec3f(.212,.204,.187),smoothstep(.38,1.,worn))*(.90+.20*cloud.y)*(.80+.26*lay.y)*vec3f(1.02,1.,.965);
  // Crushed stone in the binder, a finger wide: seen as grains near the wheels, as an even grey from ten metres on.
  if(close>.01){
    let px=max(length(dx),length(dy)); let a=chips(turn/.0125); let b=chips(p/.0068+7.); let big=smoothstep(.011,.004,px); let small=smoothstep(.006,.002,px);
    let chip=smoothstep(.05,.30,a.x)*(.55+.75*a.y); let fine=smoothstep(.05,.35,b.x)*(.6+.7*b.y);
    // The binder has worn off in some places and still covers the stones in others, or it would look like leather.
    let shown_=smoothstep(.36,.66,coarse.y*.6+grit.w*.4); c*=mix(1.,mix(1.,.60+.72*chip,(.30+.60*shown_)*(.7+.4*worn))*mix(1.,.80+.32*fine,small*.7),big);
  }
  c*=1.+(grit.x-.5)*.22*near+(coarse.z-.5)*mix(.10,.26,worn)+(coarse.y-.5)*.12+(cloud.w-.5)*.22*worn;
  let scan=tarAt(p,dx,dy); let used=mix(1.,.62,modern);
  c*=mix(1.,clamp(scan.x,.25,2.2),used*mix(.85,1.,near));
  // Two dark ribbons of rubber in each lane, oil between them, dust where nobody drives: what a driver sees of a road is this and not its stones.
  let lanes=select(r.half*.5,select(2.83,6.53,abs(r.u)>4.68),r.kind<=1u&&r.half>7.); let v=abs(abs(r.u)-lanes);
  let wander=.10*sin(r.s*.021+own*6.)+.06*sin(r.s*.067);
  let ribbon=textureSampleGrad(noiseMap,smp,vec2f(r.u*.43+own,r.s*.0091),vec2f(fu*.43,0.),vec2f(0.,fs*.0091)); let along=textureSampleGrad(noiseMap,smp,vec2f(r.u*1.9+own*3.,r.s*.027),vec2f(fu*1.9,0.),vec2f(0.,fs*.027));
  let band=exp(-pow((v+wander-.80)/.34,2.)); let used_=mix(.10,.30,smoothstep(.0,.6,lay.x))*(.45+1.1*ribbon.x);
  c*=1.-band*used_*(.72+.56*along.x); c*=1.-exp(-pow((v+wander*.6)/.24,2.))*mix(.10,.26,worn)*(.35+1.3*along.y)*(.5+ribbon.y);
  c*=1.+mix(.10,.26,worn)*(along.z-.5)+.10*(ribbon.z-.5)+.14*worn*smoothstep(.55,.15,abs(r.u))*(.5+ribbon.w);
  // The seam where one half was laid against the other.
  let seam=stripe(r.u-.12,.02,fu*1.2)*(.35+.65*cloud.z); c*=1.-.42*seam*near;
  // Between two lanes of a main road the joint opens first. Somebody has run a band of bitumen along it, here thick, there gone.
  var joint=0.; if(r.kind<=1u&&r.half>7.){let g=textureSampleLevel(noiseMap,smp,vec2f(r.s/61.+own,select(.2,.7,r.u>0.)),3.).xy; let hand=textureSampleLevel(noiseMap,smp,vec2f(r.s/3.1,own+select(.3,.8,r.u>0.)),2.).xy; joint=stripe(abs(r.u)-4.40-.05*(g.y-.5)-.05*(hand.x-.5),.018+.085*smoothstep(.32,.70,hand.y),fu)*smoothstep(.45,.53,g.x+.25*(hand.x-.5));}
  let old_=smoothstep(.10,.46,lay.x); c*=1.-.45*lay.z;
  var seal=0.; var rough=0.;
  if(dist<150.){
    let seen=smoothstep(150.,70.,dist);
    if(old_>.0){
      // Cracks, filled with tar by a man with a can.
      let k=stir(turn,17.3,dx,dy); let w=.0026+1.2*(abs(dot(dx,vec2f(.707)))+abs(dot(dy,vec2f(.707))))/17.3*2.;
      seal=(1.-smoothstep(w*.5,w*1.8,abs(k.x-.5)))*smoothstep(.52,.68,cloud.z*.6+coarse.x*.4)*smoothstep(90.,20.,dist)*old_;
      seal=max(seal,poured(r,p,fu,fs,lay.x)*seen);
      // Mends: rectangles of newer asphalt, never quite square, with a tarred rim.
      let cell=floor(r.s/13.7); let h=dice(cell,f32(r.way)+9.); let at=r.s-cell*13.7+(coarse.x-.5)*.12; let u=r.u+(coarse.y-.5)*.10; let mid=(h.y-.5)*r.half*1.4; let l0=1.+3.*h.w; let l1=l0+1.4+7.*h.z;
      let in_=min(min(at-l0,l1-at),min(u-mid+.9,mid+.6+.9*h.w-u)); let mend=smoothstep(-fu,fu,in_)*step(.70,h.x);
      c=mix(c,vec3f(.054,.055,.058)*(.80+.5*grit.x+.5*(h.w-.5)),mend*.88*old_*seen); seal=max(seal,stripe(in_,.05,fu)*step(.70,h.x)*.7*old_*smoothstep(90.,20.,dist));
    }
    let e=history(r,p,old_,fu,fs,coarse);
    c=mix(c,vec3f(.058,.059,.062)*(.85+.4*grit.x),e.w*seen*old_); c*=1.-e.x*seen; seal=max(seal,e.y*seen); c*=1.-.52*e.z*seen; rough=e.z;
  }
  seal=max(seal,joint*.85); c=mix(c,vec3f(.024,.024,.026),seal*.80);
  // White dust and red earth creep in from the verge.
  let rim=r.off+(cloud.x-.5)*1.3+(coarse.x-.5)*.8+.35*smoothstep(.8,2.2,bareTo(p))-.18;
  c=mix(c,mix(vec3f(.33,.30,.25),vec3f(.24,.17,.11),smoothstep(.45,.65,wide.z)),smoothstep(-.80,.10,rim)*mix(.62,.22,modern)*(.45+1.1*grit.y));
  if(dist>7.&&r.off>-1.3){let q=strewn(r,p); c=mix(c,vec3f(.40,.38,.33)*(.7+.6*grit.x),clamp(q*1.1,0.,.8)*smoothstep(7.,14.,dist)*smoothstep(.40,.60,grit.z*.6+coarse.w*.4));}
  // The two mixes meet on one worn, continuous apron, without a diagonal colour seam.
  let binder=(1.-smoothstep(-.4,2.8,r.adjoining))*select(0.,1.,r.pavedArm);
  c=mix(c,vec3f(.083,.084,.083)*(.78+.26*cloud.x+.18*grit.x),binder);
  if(frontage(r)){
    // The dark band is an inset drainage run with linked cast-iron grilles,
    // interrupted at dropped crossings. All features live on the road plane.
    let inside=-r.off;
    let run=(1.-smoothstep(.155,.19,inside))*smoothstep(-.14,-.08,inside);
    let stone=vec3f(.154,.148,.133)*(.8+.27*grit.x);
    c=mix(c,stone*(1.-.36*stripe(inside-.146,.012,fu)),run);
    let cap=abs(fract((r.s-6.)/18.)-.5)*18.;
    if(cap<.5&&inside<.50&&(r.flags&64u)==0u){
      let shade=stripe(inside-.117,.32,fu)*stripe(cap,.65,fs);
      let bar=stripe((fract(cap/.056)-.5)*.056,.021,fs);
      let cage=max(bar,stripe(inside-.117,.024,fu));
      c=mix(c,vec3f(.022,.024,.022)*(.36+cage*2.9),shade);
    }
    c*=1.-.29*(1.-smoothstep(.065,.42,inside));
  }
  var curve=vec3f(0.);
  if((r.flags&4u)!=0u&&r.kind==2u){
    curve=turnGuide(p,r);
    c=cornerStones(p,c,curve,max(fu,fs),grit);
  }
  // At an eroded shoulder, the aggregate starts before the drop. The
  // broken edge and the remaining paint share one footprint in world space.
  var loss=0.;
  if(r.washout>.001){
    let grain=grit.z*.51+coarse.w*.34+cloud.x*.15;
    let border=r.off+.53*r.washout+(grain-.5)*.41;
    loss=smoothstep(-.19-fu,.06+fu,border)*r.washout;
    let gravel=mix(vec3f(.095,.086,.079),vec3f(.245,.222,.19),grain);
    var stone=.52+.89*grit.x;
    if(dist<24.){
      let chip=chips(turn/.032+grit.xy*.68);
      let broken=smoothstep(.05,.25,chip.x);
      stone*=mix(1.,.68+(.09+.74*chip.y)*broken,1.-smoothstep(.008,.031,max(fu,fs)));
      loss*=mix(.6,1.,smoothstep(-.08,.09,border+(.07*chip.y-.042)));
    }
    c=mix(c,gravel*stone,loss);
    rough=max(rough,loss);
  }
  let paint=urbanPaint(curve,r,fu,fs)*(1.-smoothstep(mix(.44,.50,modern),mix(.64,.74,modern),grit.y*.30+cloud.w*.26+coarse.x*.26+(.5+.5*(1.-scan.w)-.25)*.30+.10*smoothstep(-.6,-.1,r.off)*(1.-modern))*mix(.95,.50,modern))*(1.-.7*rough)*(1.-smoothstep(.1,.70,loss));
  c=mix(c,vec3f(.70,.70,.67)*(.86+.2*grit.x),paint);
  var bump=vec2f(0.);
  if(near>.01){let e=.010; let g1=stir(p+vec2f(e,0.),1.53,dx,dy).x; let g2=stir(p+vec2f(0.,e),1.53,dx,dy).x; bump=vec2f(g1-grit.x,g2-grit.x)*1.05;}
  return Paint(c,-bump*near*.5+scan.yz*used*.9*(1.-.8*paint)*(1.-.7*seal),(.30+.70*modern)*(1.-.5*grit.x)*(1.-.5*seal)*(1.-.5*paint)+.55*band*(.4+.6*worn)+.5*seal,paint);
}
fn toss(p:vec2i,seed:i32) -> vec4f {
  var v=vec4u(vec2u(p),u32(seed),u32(p.x*7+p.y*13+seed*101));
  v=v*1664525u+1013904223u;
  v.x+=v.y*v.w; v.y+=v.z*v.x; v.z+=v.x*v.y; v.w+=v.y*v.z;
  v=v^(v>>vec4u(16u));
  v.x+=v.y*v.w; v.y+=v.z*v.x; v.z+=v.x*v.y; v.w+=v.y*v.z;
  return vec4f(v>>vec4u(8u))/16777216.;
}
/** How far beyond the asphalt the ground lies bare: turf comes up to the tar here, there cars have cut the bend two metres wide. */
fn bareTo(p:vec2f) -> f32 {
  let a=textureSampleLevel(noiseMap,smp,p/83.,0.); let b=textureSampleLevel(noiseMap,smp,p/17.3+.31,0.); let c=textureSampleLevel(noiseMap,smp,p/4.9,1.);
  return max(.06,.10+2.5*smoothstep(.43,.66,a.y*.62+b.x*.38)+.55*smoothstep(.45,.6,b.z)+(c.x-.5)*1.1);
}
/** The wheel lines of a dirt road: 1 where every car goes, 0 between and beside. */
fn wheelDrift(r:Road) -> f32 {
  return .13*sin(r.s*.043+f32(r.way))+.08*sin(r.s*.131);
}
fn wheelLines(r:Road) -> f32 {
  let a=abs(r.u+wheelDrift(r));
  let v=select(abs(abs(a-r.half*.5)-.78),abs(a-.80),r.half<2.8); return exp(-v*v*8.5);
}
/** Loose stone: one to a cell at most. Its place, its radius and its dice. */
const GRIT=.105;
struct Pebble { p:vec2f, r:f32, d:vec4f };
fn gravelAt(c:vec2i) -> Pebble {
  let d=toss(c,911); let k=fract(d.z*61.7+d.x*7.); return Pebble((vec2f(c)+.5+(d.xy-.5)*.86)*GRIT,mix(.0065,.0165,k*k)+.017*smoothstep(.93,1.,k),d);
}
/** How thickly it lies: thrown out of the wheel lines, heaped along them, scattered over the edge of the asphalt where somebody cut the bend. */
fn strewn(r:Road,p:vec2f) -> f32 {
  let k=thrown(r,p); if(k<.02||r.off<-.2){return k;}
  // Loose grit does not stay on a face of rock: it runs down to the foot.
  let uv=landUV(p); let fall=length(textureSampleLevel(landNormal,edgeSmp,uv,0.).xy*2.-1.);
  return k*(1.-smoothstep(-.2,.3,r.off)*max(smoothstep(.20,.40,fall),.88*smoothstep(.50,.60,bonesAt(p,.05).x)*smoothstep(.12,.30,textureSampleLevel(ecoMap,edgeSmp,uv,0.).x)));
}
fn thrown(r:Road,p:vec2f) -> f32 {
  let n=textureSampleLevel(noiseMap,smp,p/5.3,1.); let m=textureSampleLevel(noiseMap,smp,p/1.3+.2,1.).x;
  if(r.kind==5u){
    let lines_=wheelLines(r); let heap=smoothstep(.30,.55,lines_)*smoothstep(.85,.6,lines_);
    return clamp((.55+.35*heap-.52*lines_)*(.55+.9*n.x)*mix(1.,.3,smoothstep(.0,1.1,r.off)),0.,.95)*step(r.off,1.5);
  }
  if(r.kind>5u||frontage(r)){return 0.;}
  let bare=bareTo(p);
  if(r.off>0.){return .62*smoothstep(bare,bare*.45,r.off)*smoothstep(.36,.62,n.y*.5+m*.5);}
  let quiet=select(.35,1.,r.kind>=3u); let cut_=smoothstep(.52,.70,n.z)*smoothstep(.6,1.8,bare);
  return quiet*(.55*exp(r.off*mix(9.,2.2,cut_))*smoothstep(.34,.64,m)+.010);
}
/** How far the edge of the asphalt is eaten back. Frost breaks it off in plates, and the plates into crumbs. */
fn crumbled(r:Road,p:vec2f,px:f32) -> f32 {
  let soft=select(select(select(1.,.48,r.half>3.45),.34,r.kind==2u),.09,r.kind<=1u);
  let a=textureSampleLevel(noiseMap,smp,p/9.7,0.); let b=textureSampleLevel(noiseMap,smp,p/2.3+.4,max(0.,log2(max(px,1e-4)*222.)));
  var e=.05+(a.y-.42)*.66*soft+(b.x-.5)*.40*soft;
  let near=smoothstep(.035,.010,px);
  if(near>.01){let plate=chips(p/.21+a.xz*.7); e+=(plate.y-.5)*.26*soft*near; if(px<.009){e+=(chips(p/.052).y-.5)*.055*smoothstep(.009,.003,px)*max(soft,.3);}}
  return e;
}
/** How much of a pixel the carriageway fills. The edge of a country road crumbles. */
fn paved(r:Road,p:vec2f,dx:vec2f,dy:vec2f) -> f32 {
  if(r.kind>=5u){return 0.;}
  let fu=max(.01,abs(dot(dx,r.side))+abs(dot(dy,r.side)));
  if(frontage(r)){return clamp(.5+(.083-r.off)/fu,0.,1.);}
  if(r.off<-1.05||r.off>.9){return select(0.,1.,r.off<0.);}
  return clamp(.5-(r.off+crumbled(r,p,max(length(dx),length(dy))))/fu,0.,1.);
}
// Vegetation survives between wheel paths in sheltered runs. The road
// seed changes the typical run length and density. Fixed world samples
// break it into smaller tufts, shared with the tyre spray colour pass.
fn trackCrown(r:Road,grain:vec4f,soil:vec4f) -> f32 {
  if(r.half>=2.8||abs(r.u)>.76||r.bore||r.adjoining<1.6){return 0.;}
  let road=toss(vec2i(i32(r.way),5),173);
  if(road.z<.18){return 0.;}
  let section=r.s/mix(14.,46.,road.x)+road.y;
  let block=i32(floor(section));
  let a=toss(vec2i(i32(r.way),block),421);
  let b=toss(vec2i(i32(r.way),block+1),421);
  let stretch=mix(a,b,vec4f(smoothstep(.08,.92,fract(section))));
  let life=.54*stretch.x+.24*road.z+.22*soil.z;
  let growth=smoothstep(.48,.76,life);
  if(growth<=.002){return 0.;}
  let bend=1.-.88*smoothstep(.016,.058,abs(r.bend));
  let verge=smoothstep(1.6,5.8,r.adjoining)*smoothstep(3.,14.,r.s);
  // Individual irregular tufts and 6..24 m worn gravel gaps between them.
  let run=r.s/mix(2.4,8.6,road.w);
  let slot=i32(floor(run));
  let wear=mix(toss(vec2i(slot,i32(r.way)),519).xy,toss(vec2i(slot+1,i32(r.way)),519).xy,
               vec2f(smoothstep(.05,.95,fract(run))));
  let tuft=toss(vec2i(i32(floor(r.s/.95)),i32(r.way)),733).x;
  let width=mix(.08,.38,stretch.y*stretch.y)*(.48+.46*soil.w+.44*wear.y)*(.68+.48*tuft);
  let offset=wheelDrift(r)+.14*(soil.x-.5)+.10*(grain.y-.5);
  let edge=abs(r.u+offset)-width+.17*(grain.x-.5)+.13*(grain.w-.5);
  let shape=1.-smoothstep(-.085,.075,edge);
  let keep=smoothstep(.36,.68,.41*soil.y+.35*grain.z+.24*stretch.w);
  let centre=1.-smoothstep(.32,.56,abs(r.u+wheelDrift(r)));
  let roots=smoothstep(.32,.66,wear.x+.32*(grain.y-.5)+.19*(soil.z-.5));
  return shape*centre*growth*bend*verge*roots*keep;
}
/** The bare strip along a road, in the measure the track material expects: 1 on the crown, .56 where the grass begins. */
fn wornBy(r:Road,p:vec2f) -> f32 {
  if(r.kind>8u){return 0.;}
  if(r.kind==5u){
    let grain=textureSampleLevel(noiseMap,smp,p/3.9,1.);
    let soil=textureSampleLevel(noiseMap,smp,p/23.,0.);
    let edge=(grain.x-.5)*.9+(soil.y-.5)*1.3;
    if(r.off+edge<0.){
      return mix(1.-.30*abs(r.u)/r.half,.405,trackCrown(r,grain,soil));
    }
    return clamp(.74-(r.off+edge)*.22,0.,1.);
  }
  return clamp(.65+.15*(1.-max(r.off,0.)/bareTo(p)),0.,.80);
}
