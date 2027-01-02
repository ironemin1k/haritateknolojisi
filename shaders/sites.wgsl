// Refuges, towers, crosses and rock arches.
@group(1) @binding(0) var build: texture_2d_array<f32>;
@group(1) @binding(1) var buildNormal: texture_2d_array<f32>;
struct S {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f,
  @location(1) n: vec3f,
  @location(2) uv: vec2f,
  @location(3) c: vec3f,
  @location(4) @interpolate(flat) layer: u32,
  @location(6) hull: vec4f, // rest position relative to the waterline and mooring flag
  @location(5) rel: vec3f,          // from the eye: ten kilometres from the middle of the map a millimetre is lost in wp, and with it every direction taken from its slope
};
@vertex fn vsSite(@location(0) place:vec4f,@location(1) t1:vec2f,@location(2) n2:vec4f,@location(3) c:vec4f,@location(4) at:vec4f,@location(5) tex:vec4f) -> S {
  // Sixteen bytes a corner, measured from the middle of its chunk: tight() in tools/karta/gradnja.py.
  let p=at.xyz+place.xyz*at.w; let t=tex.xy+vec2f(place.w,t1.x)*tex.z; var n=vec4f(n2.z,1.-abs(n2.z)-abs(n2.w),n2.w,0.); if(n.y<0.){let q=n.xz; n.x=(1.-abs(q.y))*select(-1.,1.,q.x>=0.); n.z=(1.-abs(q.x))*select(-1.,1.,q.y>=0.);} n=vec4f(normalize(n.xyz),0.);
  var o:S; o.layer=u32(c.a*255.+.5); var w=p; o.n=n.xyz;
  o.hull=vec4f(p-at.xyz,select(0.,1.,tex.w<0.));
  if(tex.w<0.){
    let wave=adriaSwell(at.xz,-tex.w,1.54);
    let axes=afloat(wave);
    w=onMooring(p,at.xyz,wave,o.layer,t,axes);
    o.n=axes*n.xyz;
    if(o.layer==35u){o.layer=8u;}
  }
  if(o.layer==24u){w=rotorAt(p,normalize(n.xyz),t); let k=distance(p,frame.eye.xyz); if(k>9000.){w=p;}}
  // The line is 10 cm behind the railing. A quantised UV just below 10
  // used to release the fixed hem, and even pushed sheets through the glass.
  if(o.layer==22u && t.y>9. && t.y<19.8){
    let hem=smoothstep(10.01,19.5,t.y);
    let wind=solar.wind;
    let gust=sin(wind.z*2.1+p.x*.9+p.z*.7)+.5*sin(wind.z*3.7+p.x*2.3);
    let sway=clamp(wind.xy*gust*.095,vec2f(-.14),vec2f(.14));
    let normal=n.xz;
    let limit=max(0.,dot(sway,normal)-.068);
    let shift=sway-normal*limit;
    w+=vec3f(shift.x,.57*dot(shift,shift),shift.y)*hem;
  }
  o.pos=frame.vp*vec4f(w,1.); o.wp=w; o.rel=w-frame.eye.xyz; o.uv=t; o.c=c.rgb*2.;
  // The station base belongs to the chunk. Short local UVs retain
  // sub-centimetre lane and joint positions even after a 12 km approach.
  if(o.layer==11u&&tex.w>0.){o.uv.y+=tex.w-1.;}
  // A board is lettered on both sides, too close together for the depth buffer: drop the one that faces away. The flag has only one.
  if(o.layer==10u && t.y<.76 && dot(n.xyz,frame.eye.xyz-p)<0.){o.pos=vec4f(0.,0.,-1.,1.);}
  return o;
}
// Exposed rock has its own material. Project the actual limestone scans
// continuously through every orientation, including the broken upper beds.
// Their texel scale and gradients are in metres, never in mesh coordinates.
fn limestone(layer:i32,p:vec3f,n:vec3f,x:vec3f,y:vec3f,scale:f32,angle:f32)->Sample {
  let a=flat(layer,p.zy,x.zy,y.zy,scale,angle);
  let b=flat(layer,p.xz,x.xz,y.xz,scale,angle+.87);
  let c=flat(layer,p.xy,x.xy,y.xy,scale,angle-.32);
  let q=n*n;
  let k=q*q*(vec3f(.54)+vec3f(a.h,b.h,c.h));
  let w=k/dot(k,vec3f(1.));
  // Combine surface gradients before projecting onto the tangent plane.
  let gradient=vec3f(0.,a.n.y,a.n.x)*w.x+vec3f(b.n.x,0.,b.n.y)*w.y+vec3f(c.n.xy,0.)*w.z;
  return Sample(a.c*w.x+b.c*w.y+c.c*w.z,dot(w,vec3f(a.h,b.h,c.h)),gradient);
}
fn exposedBed(p:vec3f,n:vec3f,x:vec3f,y:vec3f,eco:vec4f,dist:f32)->Ground {
  let rock=limestone(LEDGE,p,n,x,y,1.14,.13);
  let slab=limestone(BOULDER,p,n,x,y,.79,-.37);
  let fade=1.-smoothstep(18.,62.,dist);
  var colour=mix(rock.c,slab.c,.55);
  var gradient=rock.n*.77+slab.n*.81;
  if(dist<62.){
    let grain=limestone(CLIFF,p,n,x,y,.39,.31);
    colour*=mix(vec3f(1.),clamp(grain.c/vec3f(.446,.440,.412),vec3f(.42),vec3f(1.62)),fade*.72);
    gradient+=grain.n*fade*.78;
  }
  let mineral=rockTone(p,eco.y);
  let height=.5*(rock.h+slab.h);
  let cold=coldAt(eco.x,p.y);
  let snow=smoothstep(.35,.62,cold*smoothstep(.26,.86,n.y)+.22*(.48-height));
  let surface=normalize(n+(gradient-n*dot(gradient,n))*(1.-.69*snow));
  return Ground(mix(colour*mineral,vec3f(.78,.82,.88),snow),surface,0.,snow,height,0.,.0,0.,0.);
}
struct SitePixel { @location(0) colour:vec4f, @builtin(sample_mask) mask:u32 };
@fragment fn fsSite(v:S) -> SitePixel {
  if(holed(v.wp)){discard;}
  // The paired quads are now a single sheet. Orient the geometric normal
  // before both lighting and reflections, including the side seen from inside.
  let balustrade=v.layer==7u && v.c.y<.25 && v.c.z>.98;
  let sheet=balustrade||v.layer==10u||v.layer==13u||v.layer==15u||v.layer==22u;
  var N=normalize(v.n);
  if((sheet || v.hull.w>.5) && dot(N,v.rel)>0.){N=-N;}
  seen=v.rel; skin=N;
  var mask=0xffffffffu;
  let dist=length(v.rel);
  let dx=dpdx(v.rel)*frame.grain.y; let dy=dpdy(v.rel)*frame.grain.y; let ux=dpdx(v.uv)*frame.grain.y; let uy=dpdy(v.uv)*frame.grain.y;
  lane=noRoad(); 
  // Under a thin cover, too, a vault has no sky above it.
  let under=clamp(-N.y*4.,0.,1.);
  let clearance=v.wp.y-landAt(v.wp.xz);
  cave=smoothstep(mix(.6,.05,under),mix(5.5,.8,under),-clearance);
  if(v.layer==27u||v.layer==28u||v.layer==29u){
    // Eight packed steps per metre, independently for each portal.
    // A steep change of terrain above the lining cannot cut a hard
    // daylight stripe across the arch, even on a curved, banked road.
    let depth=v.c.g*(127.5/8.);
    cave=mix(.32,1.,smoothstep(-1.5,14.,depth));
  }
  if(v.layer==11u){
    // The deck of a bridge or the floor of a tunnel: metres across and along come with the mesh.
    lane.u=v.uv.x; lane.s=v.uv.y; lane.half=v.c.r*127.5/20.; lane.off=abs(v.uv.x)-lane.half; lane.kind=u32(v.c.g*127.5+.4);
    let packedDeck=v.c.b*127.5>127.5;
    var endDistance=31.;
    if(packedDeck){
      let code=v.c.g*127.5;
      lane.kind=u32(floor((code+.1)/32.));
      lane.way=u32(round(v.c.b*127.5))-128u;
      endDistance=code-32.*f32(lane.kind);
      // Cover starts before a tall mountain forms over the road. Use the
      // same seven-metre transition as the tyres and wet reflections.
      let station=65536.*f32(lane.way)+lane.s;
      cave=max(cave,1.-exposureAt(station));
    }
    lane.side=normalize(vec2f(dx.x*uy.y-dy.x*ux.y,dx.z*uy.y-dy.z*ux.y)*sign(ux.x*uy.y-uy.x*ux.y)+1e-7);
    let cold=textureSampleLevel(ecoMap2,edgeSmp,landUV(v.wp.xz),2.);
    if(lane.kind==5u){                                                 // a dirt road goes on over its bridge
      // A built deck carries compacted gravel all the way across.
      let worn=1.-.30*abs(lane.u)/lane.half;
      let m=mountain(v.wp,vec3f(0.,1.,0.),vec4f(.6,0.,0.,1.),vec4f(cold.xyz,0.),worn,dist); return SitePixel(shadeLand(v.wp,N,m,1.),mask);
    }
    var g=tarmac(v.wp.xz,N,cold,dist,v.wp,dx.xz,dy.xz);
    // The deck has an elastomer seal held between two narrow steel angles.
    // Evaluate metal, recessed rubber and bolts on the existing asphalt.
    if(endDistance<.85&&dist<85.){
      let near=(1.-smoothstep(48.,85.,dist))*(1.-g.snow);
      let px=max(.004,abs(ux.y)+abs(uy.y));
      let edge=endDistance-.32;
      let strip=stripe(edge,.302,px);
      let steel=stripe(abs(edge)-.078,.084,px);
      let gap=stripe(edge,.054,px);
      let x=abs(fract(v.uv.x/.32)-.5)*.32;
      let bolt=stripe(x,.032,max(.005,abs(ux.x)+abs(uy.x)))*stripe(abs(edge)-.083,.032,px);
      let cover=vec3f(.045,.042,.039)*(1.-.81*gap)+vec3f(.062,.064,.063)*steel+vec3f(.127)*bolt;
      g.c=mix(g.c,cover,near*strip);
      g.slick=mix(g.slick,.22+.7*steel,near*strip);
      g.pool*=1.-near*strip;
    }
    return SitePixel(shadeLand(v.wp,N,g,1.),mask);
  }
  if(v.layer==12u){return SitePixel(finish(v.c*vec3f(3.1,2.7,2.0),v.wp),mask);}
  let map=landUV(v.wp.xz);
  let eco2=textureSampleLevel(ecoMap2,edgeSmp,map,2.);
  let grime=textureSampleBias(noiseMap,smp,vec2f(v.wp.x+v.wp.z,v.wp.y*.35)/6.7,frame.grain.x).xyz;
  if(v.layer==36u){
    let wire=vec2f(v.uv.x*.85+v.uv.y,v.uv.x*.85-v.uv.y)/.184;
    let footprint=max(fwidth(wire),vec2f(.004));
    let cell=abs(fract(wire+.5)-.5);
    let lines=clamp((.042+.5*footprint-cell)/footprint,vec2f(0.),vec2f(1.))*
        min(vec2f(1.),.109/footprint);
    let opacity=(1.-(1.-lines.x)*(1.-lines.y))*(1.-smoothstep(41.,98.,dist));
    if(opacity<.07){discard;}
    let normal=select(N,-N,dot(N,v.rel)>0.);
    let light=skyLight(normal,.8)+solar.suncol.xyz*sunlit(v.wp,normal)*max(0.,dot(normal,solar.sun.xyz));
    let steel=mix(vec3f(.044,.052,.052),vec3f(.18,.20,.21),lines.x*.53)*light;
    let steps=u32(clamp(ceil(opacity*4.),1.,4.));
    return SitePixel(finish(steel,v.wp),(1u<<steps)-1u);
  }
  if(v.layer==9u||v.layer==37u){
    let eco=vec4f(.12,0.,0.,.9);
    var m:Ground;
    var open=.86;
    if(v.layer==37u){
      m=exposedBed(v.wp,N,dx,dy,eco2,dist);
      // The thin, recessed beds collect water and earth. An exposed lip
      // dries to pale calcite. Follow the same rock scans as the adjacent
      // cut, with the fracture shade and foot height baked in the mesh.
      let oc=clamp(v.uv.x,.22,1.);
      let rise=clearance;
      let foot=1.-smoothstep(-.04,.53,rise+.28*(grime.y-.5));
      let exposure=smoothstep(.09,.58,v.uv.y)*(1.-foot);
      let nUV=v.wp.xz*vec2f(.83,1.04)+v.wp.y*vec2f(-.46,.67);
      let fleck=textureSampleBias(noiseMap,smp,nUV,frame.grain.x).xyz;
      let air=1.-m.snow;
      let shelter=clamp(1.-oc+.61*foot,0.,1.);
      let wash=smoothstep(.38,.80,.47*grime.z+.53*fleck.y);
      let lichen=smoothstep(.48,.72,.49*fleck.x+.31*grime.y+.20*fleck.z)
                 *smoothstep(-.43,.55,N.y+.46*shelter)*air;
      let oxide=vec3f(.90,.73,.55);
      let chalk=mix(vec3f(1.),vec3f(1.21,1.20,1.16),exposure*.86);
      let mineral=chalk*mix(vec3f(1.),oxide,wash*.48)*v.c;
      m.c=mix(m.c,m.c*mineral,air);
      m.c=mix(m.c,vec3f(.114,.128,.051)*(.60+fleck.z),lichen*(.24+.56*shelter));
      // The shore stays light. Under trees the damp rind darkens and
      // moss follows capillary cracks uphill, shaded by the overstorey.
      let cover=textureSampleLevel(ecoMap,edgeSmp,map,.4).z;
      let forest=smoothstep(.07,.45,cover+.17*(grime.x-.5));
      let seep=textureSampleBias(noiseMap,smp,vec2f(v.wp.x*.38+v.wp.z*.29,v.wp.y*.094+v.wp.z*.05),frame.grain.x).xy;
      let porous=clamp(.71*(1.-oc)+.34*foot+.31*(1.-m.h)+.50*seep.x+.28*fleck.z,0.,1.3);
      let hold=smoothstep(.43,.86,porous+.16*N.y-.26*exposure);
      let leafMould=air*forest*hold;
      let peat=vec3f(.087,.061,.034);
      let green=vec3f(.10,.129,.039);
      let moss=mix(peat,green,smoothstep(.24,.73,.61*grime.y+.39*fleck.x))*(.46+.71*m.h+.33*fleck.y);
      m.c*=1.-air*(.21*shelter+forest*(.125+.24*seep.y));
      m.c=mix(m.c,moss,leafMould*.84);
      m.dull=leafMould;
      m.wet+=shelter*.46*weatherAt(v.wp.xz).y*air;
      open=mix(.44,1.,oc)*(1.-foot*.14)*(1.-forest*(.24+.29*foot));
    }else{
      m=mountain(v.wp,N,eco,vec4f(eco2.x*smoothstep(.8,.97,N.y),eco2.yz,0.),0.,dist);
    }
    return SitePixel(shadeLand(v.wp,N,m,open),mask);
  }
  let det=ux.x*uy.y-uy.x*ux.y;
  let tx=normalize((dx*uy.y-dy*ux.y)*sign(det)+1e-7); let ty=normalize((dy*ux.x-dx*uy.x)*sign(det)+1e-7);
  var metal=0.; var home=vec3f(0.); var c=vec3f(0.); var rough=.8; var n=N; var shade=1.;
  if(v.layer==34u){
    c=condenser(v); metal=.39; rough=.51;
  }else if(v.layer==33u){
    // Prismatic studs on the parapets return the headlight towards the car.
    let face=abs(dot(N,normalize(frame.eye.xyz-v.wp)));
    let beam=length(localLight(v.wp,N));
    let prism=.68+.32*smoothstep(.06,.64,face);
    c=v.c*.53; rough=.34;
    home=v.c*prism*(.055+nightNow()*(.22+min(2.2,beam*2.1)));
  }else if(v.layer==31u){
    c=houseNumber(v); rough=.32;
  }else if(v.layer==32u){
    c=v.c*.25; rough=.31; home=v.c*(.15+1.75*nightNow())*vec3f(1.,.78,.55);
  }else if(v.layer==27u||v.layer==28u){
    let lining=tunnelSkin(v,N,tx,ty,dist);
    c=lining.c; rough=lining.rough; n=lining.n; metal=lining.metal; home=lining.glow;
  }else if(v.layer==29u||v.layer==30u){
    let curb=curbStone(v,N,tx,ty,dist);
    c=curb.c; rough=curb.rough; n=curb.n;
    if(v.layer==29u){c.g=.98*c.r;}
  }else if(v.layer==15u){
    let pixel=fwidth(v.uv);
    let fill=railFill(v.uv,pixel);
    // Keep the per-sample depth behind the slots. Alpha carries log distance.
    if(frame.grain.w>1. && frame.opts.z<.5){
      let count=u32(clamp(floor(fill*4.+.5),0.,4.));
      mask=array<u32,5>(0u,1u,9u,13u,15u)[count];
      if(mask==0u){discard;}
    }else if(fill<.5){discard;}
    let bar=abs(fract(v.uv.x/.115)-.5)*.115;
    c=v.c*(.44+.13*clamp(bar/.009,0.,1.)); rough=.45; metal=.5;
  }else if(v.layer==13u){
    // Louvres: each slat throws a line of shade on the next. A frame round them, sun-bleached paint.
    let q=fract(v.uv*2.); let e=max(fwidth(v.uv.x),fwidth(v.uv.y))*2.; let rim=max(smoothstep(.36,.38,abs(q.x-.5)),max(smoothstep(.45,.46,abs(q.y-.5)),step(abs(q.y-.5),.03)));
    let k=fract(q.y*19.); let slat=mix(mix(.42,1.08,smoothstep(.0,.55,k)),.78,smoothstep(.02,.06,e));
    c=v.c*.52*mix(slat,1.,rim)*(.78+.44*grime.x); c=mix(c,vec3f(dot(c,vec3f(.3,.59,.11)))*1.25,.22+.25*smoothstep(.5,.75,grime.y)); rough=.62;
    n=normalize(N+ty*mix((k-.35)*.7,0.,max(rim,smoothstep(.01,.04,e))));
  }else if(v.layer==14u){
    // Lime plaster over rubble: brushed by hand, washed by rain from the eaves and the sills, damp at the foot, fallen off in places.
    let along=normalize(vec3f(N.z,0.,-N.x)+1e-6); let p=vec2f(dot(v.wp,along),v.wp.y); let px=vec2f(dot(dx,along),dx.y); let py=vec2f(dot(dy,along),dy.y);
    let big=textureSampleGrad(noiseMap,smp,p/9.7,px/9.7,py/9.7); let mid=textureSampleGrad(noiseMap,smp,p/2.3+.3,px/2.3,py/2.3); let small=textureSampleGrad(noiseMap,smp,p/.43,px/.43,py/.43);
    let run=textureSampleGrad(noiseMap,smp,vec2f(p.x/1.3,p.y/14.),vec2f(px.x/1.3,px.y/14.),vec2f(py.x/1.3,py.y/14.));
    let foot=clearance; let damp=smoothstep(1.7,.1,foot+(mid.x-.5)*2.2);
    c=v.c*.60*(.90+.20*big.y)*(.93+.14*mid.z)*(.96+.08*small.x);
    c*=1.-.30*smoothstep(.54,.78,run.x)*(.4+.6*big.z); c=mix(c,c*vec3f(.66,.62,.55),damp*.75);
    // Long hairlines where the wall has settled, on few walls: taken from the noise without its fine grain, which only makes curls.
    let q_=p/7.3+.61; let e_=1./128.; let line_=textureSampleLevel(noiseMap,smp,q_,4.).y+.05*textureSampleLevel(noiseMap,smp,p/1.1,3.).x; let fall_=length(vec2f(textureSampleLevel(noiseMap,smp,q_+vec2f(e_,0.),4.).y,textureSampleLevel(noiseMap,smp,q_+vec2f(0.,e_),4.).y)+.025-line_)/(e_*7.3)+.004;
    let hair=1.-smoothstep(.0012,.0045+length(px)*.7,abs(line_-.525)/fall_); c*=1.-.30*hair*smoothstep(.56,.70,big.w)*smoothstep(38.,9.,dist);
    let old_=textureSampleLevel(noiseMap,smp,v.wp.xz/173.,0.).x+.35*(textureSampleLevel(noiseMap,smp,floor(v.wp.xz/9.)*.137,0.).z-.5);   // most walls are kept, some quarters are not
    let gone=smoothstep(.640,.662,big.x*.50+mid.x*.30+small.y*.10+.13*damp+.30*(old_-.52));
    let s=textureSampleGrad(build,smp,v.uv,0,ux,uy); let m=unpackNormal(textureSampleGrad(buildNormal,smp,v.uv,0,ux,uy).xy); let lip=4.*gone*(1.-gone);
    c=mix(c,s.rgb*vec3f(1.12,1.05,.94),gone)*(1.-.45*lip); rough=mix(.92,s.a,gone);
    let g=vec2f(textureSampleGrad(noiseMap,smp,p/.43+vec2f(.012,0.),px/.43,py/.43).x-small.x,textureSampleGrad(noiseMap,smp,p/.43+vec2f(0.,.012),px/.43,py/.43).x-small.x);
    n=normalize(N+(tx*m.x-ty*m.y)*gone-(along*g.x+vec3f(0.,g.y,0.))*.9*(1.-gone));
  }else if(v.layer==16u||v.layer==18u||v.layer==19u||v.layer==20u||v.layer==21u||v.layer==22u){
    var s:Skin;
    switch(v.layer){case 16u:{s=shopSkin(v,N,tx,ty,dist);} case 18u:{s=frontSkin(v,N,tx,ty,grime);} case 19u:{s=sheetSkin(v,N,tx,ty,grime,dist);} case 20u:{s=concreteSkin(v,N,tx,ty);} case 21u:{s=rollerSkin(v,N,tx,ty,grime);} default:{s=clothSkin(v,N);}}
    c=s.c; rough=s.rough; n=s.n; metal=s.metal; home=s.glow;
  }else if(v.layer==23u){
    // Creepers and what grows in the pots: leaves with gaps between them, here and there a head of flowers.
    let p=vec2f(v.wp.x+v.wp.z*.7,v.wp.y+v.wp.z*.3); let f=textureSampleBias(noiseMap,smp,p/.63,frame.grain.x); let g=textureSampleBias(noiseMap,smp,p/.21+.4,frame.grain.x); let big=textureSampleLevel(noiseMap,smp,p/2.9,0.);
    // A horizontal leaf card at grazing incidence otherwise reads as a shelf.
    if(abs(N.y)>.86&&abs(dot(N,normalize(frame.eye.xyz-v.wp)))<.045+.16*g.x){discard;}
    let round=length((v.uv-.5)*2.); let rim=max(0.,1.-round)*1.6; if((f.x*.55+g.y*.45+min(rim,.5)*.5<.60||round>.80+.30*g.x)&&round>.55*step(140.,dist)){discard;} if(dot(N,frame.eye.xyz-v.wp)<0.){N=-N;}
    let bloom=smoothstep(.60,.70,big.y*.5+f.z*.5)*step(.35,v.c.r)*(1.-frame.season.w)*step(.42,g.z); c=mix(vec3f(.055,.095,.026)*(.55+1.2*g.x),v.c*.62*(.7+.6*g.w),bloom); c*=mix(.55,1.1,clamp(v.uv.y*1.2,0.,1.)); n=normalize(N*.6+tx*(v.uv.x-.5)*1.7+vec3f(0.,v.uv.y-.25,0.)*1.6+(vec3f(f.y,g.x,f.w)-.5)*1.5); rough=.7;
  }else if(v.layer==24u){c=vec3f(.72,.73,.74)*mix(1.,.55,step(40.,v.uv.x)*step(fract(v.uv.x*.1),.5)*step(v.c.r,.8)); rough=.4;
  }else if(v.layer==26u){                                                  // the yards of works and stations: old concrete slabs, oil where cars stand
    let p=v.wp.xz; let q=p/4.; let i=floor(q); let f=q-i; let e=fwidth(q.x)+fwidth(q.y); let a=textureSampleLevel(noiseMap,smp,p/7.7,0.); let b=textureSampleLevel(noiseMap,smp,p/1.3,log2(max(1.,e*790.))); let h=fract(sin(dot(i,vec2f(12.99,78.23)))*43758.5);
    let joint=1.-smoothstep(.006,.016+e,min(min(f.x,1.-f.x),min(f.y,1.-f.y))); c=v.c*vec3f(.255,.25,.235)*(.84+.2*h)*(.78+.42*a.x)*(.92+.16*b.x)*(1.-.45*joint); c*=1.-.5*smoothstep(.60,.76,a.y*.6+b.z*.4); n=normalize(N+vec3f(b.x-.5,0.,b.y-.5)*.18); rough=.86;
  }else if(v.layer<7u||v.layer==10u||v.layer==17u||v.layer==25u){
    let layer=select(select(select(min(v.layer,6u),7u,v.layer==10u),8u,v.layer==17u),9u,v.layer==25u);      // the seventh sheet holds the boards and the flag, the next two what is written over doors
    let s=textureSampleGrad(build,smp,v.uv,layer,ux,uy);
    c=s.rgb*v.c; rough=s.a;
    let m=unpackNormal(textureSampleGrad(buildNormal,smp,v.uv,layer,ux,uy).xy);
    n=normalize(tx*m.x-ty*m.y+N*m.z);
    c*=.72+.56*grime.x;
    // Walls of field stone were laid from what lay there: the grey of the hill, black in the joints, here and there a crust of yellow lichen.
    if(v.layer<=1u){
      let l=dot(c,vec3f(.3,.59,.11)); c=greyed(c)*.86*mix(.52,1.08,smoothstep(.07,.30,l));
      let crust=textureSampleBias(noiseMap,smp,(v.wp.xz+v.wp.y*vec2f(.7,-.5))/1.7,frame.grain.x); c=mix(c,vec3f(.28,.185,.060)*(.5+2.2*l),smoothstep(.60,.72,crust.x*.6+crust.w*.4)*.55*clamp(N.y+.5,0.,1.)); c=mix(c,c*vec3f(.50,.52,.47),smoothstep(.54,.70,crust.y*.7+grime.y*.3)*.5);
    }
    if(v.layer==5u){metal=.6;}
    if(v.layer==3u){
      // Fired by hand and laid over centuries: ochre, rose and brown side by side, new ones where the wind took the old, lichen on the shaded side.
      let id=floor(vec2f(v.uv.x*26.,v.uv.y*13.+floor(v.uv.x*26.)*.37)+floor(v.wp.xz/40.)); let h=fract(sin(vec2f(dot(id,vec2f(12.99,78.23)),dot(id,vec2f(39.35,11.14))))*43758.55);
      let lum=dot(c,vec3f(.35,.50,.15)); c=1.18*mix(lum*vec3f(1.62,1.02,.66),c,.34)*mix(vec3f(1.),mix(vec3f(.72,.70,.70),vec3f(1.28,1.22,1.12),h.x),smoothstep(260.,60.,dist)*.8);
      c=mix(c,vec3f(.27,.255,.185)*(.6+.8*lum*4.),smoothstep(.50,.78,grime.y+.12*h.y-.05)*.46);
    }
  }else if(v.layer==8u){
    // The film of the greenhouses is bluer than the crash barrier, which for a long time shone beside every road as if it were made of it.
    let polyFilm=v.c.b>.90 && v.c.g>.88 && v.c.b>v.c.r+.055;
    let zinc=!polyFilm&&all(abs(v.c-vec3f(.92,.94,.96))<vec3f(.012));
    if(polyFilm){
      // UV-stabilised agricultural polyethylene / polycarbonate greenhouse sheeting:
      // taut hoop-ribbed tension ripples, translucent interior green tint & sky sheen.
      let hoopSpan=2.5;
      let ribPhase=(fract(v.uv.x/hoopSpan+.5)-.5)*2.;
      let fw=max(.02,abs(ux.x)+abs(uy.x));
      let seam=(1.-smoothstep(.04,.11+fw*.45,1.-abs(ribPhase)))*(1.-smoothstep(.45,1.3,fw));
      let sag=sin(ribPhase*3.14159)*.14*(1.-smoothstep(.45,1.3,fw));
      let cropGlow=vec3f(.30,.41,.28)*(1.-clamp(N.y,0.,1.)*.65);
      c=mix(v.c*.64*(.88+.24*grime.x),cropGlow,.20)*(1.-.16*seam);
      n=normalize(N+tx*sag);
      rough=.21+.08*grime.y;
    }else{
      c=v.c*.62*(.8+.4*grime.x); rough=.5;
    }
    if(zinc){
      // Hot-dip galvanised steel after twenty winters: two rolled waves, dull grey, run-off streaks, road dirt along the lower edge, brown at the joints.
      let h=clamp(v.uv.y/.31,0.,1.); let wave=cos(h*12.566)*(1.-smoothstep(.02,.12,fwidth(v.uv.y)));
      let run=textureSampleBias(noiseMap,smp,vec2f(v.uv.x*.53,v.uv.y*.10+.3),frame.grain.x).xyz; let fleck=textureSampleBias(noiseMap,smp,v.uv*vec2f(1.9,2.3),frame.grain.x).xyz;
      let joint=abs(fract(v.uv.x/4.)-.5)*4.; let rust=smoothstep(.16,.02,joint)*smoothstep(.42,.62,run.y+.3*(fleck.x-.5));
      c=vec3f(.195,.203,.208)*(.62+.66*run.x)*(.80+.40*fleck.y)*(1.-.30*abs(wave)); c=mix(c,vec3f(.20,.175,.14),.55*smoothstep(.55,.0,h+.5*(run.z-.5))); c=mix(c,vec3f(.17,.085,.04),.6*rust);
      n=normalize(N+vec3f(0.,wave*.75,0.)); rough=.52+.2*run.z; metal=.30;
    }
  }else{
    c=vec3f(.018,.022,.026); rough=.06;
    if(balustrade){
      // Sea-tinted laminated glass in a brushed aluminium shoe. Panel
      // divisions follow the packed local coordinates along the balcony.
      let pixel=max(fwidth(v.uv),vec2f(.001));
      let h=-v.uv.y;
      let joint=railStripe((fract(v.uv.x/1.16+.5)-.5)*1.16,.010,pixel.x);
      let sill=1.-smoothstep(.068-pixel.y*.5,.068+pixel.y*.5,h);
      let rim=smoothstep(.958-pixel.y*.5,.958+pixel.y*.5,h);
      let trim=max(sill,rim);
      c=mix(vec3f(.039,.081,.094)*(.78+.26*h),vec3f(.19,.26,.28),joint);
      c=mix(c,vec3f(.28,.295,.31),trim);
      metal=.69*trim; rough=mix(.24,.44,trim);
    }else if(v.c.y>.4&&v.c.y<.6){
      // A window of a house. Behind the wall's thickness stands a white frame with its bars, behind the pane a room with walls, floor and
      // ceiling that shifts as one drives by: only its rays are followed, nothing of it is built.
      let size=vec2f(.96,1.4); let q0=fract(v.uv*2.)*size; let d=normalize(v.rel); let r=vec3f(dot(d,tx),dot(d,ty),max(-dot(d,N),.04));
      let e=max(fwidth(v.uv.x),fwidth(v.uv.y))*2.; let sharp=1.-smoothstep(.03,.10,e); let q=q0+r.xy/r.z*.13*sharp;
      let who=(round(v.c.y*127.5)-51.5)/24.; let night=smoothstep(.12,.6,solar.phase.x);
      if(any(q<vec2f(0.))||any(q>size)){
        c=vec3f(.46,.44,.39)*(.45+.55*clamp((q.y-0.)/size.y,0.,1.)); rough=.8; let far=select(abs(r.x),abs(r.y),q.y<0.||q.y>size.y); c*=.75+.25*far;
      }else{
        let w=abs(q/size-.5); let bar=max(smoothstep(.425-e*.5,.425+e*.5,max(w.x,w.y+.012)),(1.-smoothstep(.028,.028+e,min(w.x,abs(q.y/size.y-.34))))*smoothstep(.14,.06,e));
        // the room: three metres and more deep, its walls beyond the window's edges
        let lo=vec3f(-.75-who,-.85,0.); let hi=vec3f(1.6+who,1.95,3.1+1.4*who); let o_=vec3f(q,0.); let dir=select(r,vec3f(1.e-5),abs(r)<vec3f(1.e-5)); let t3=max((lo-o_)/dir,(hi-o_)/dir); let t=min(t3.x,min(t3.y,t3.z)); let at=o_+r*t; let deep=clamp(at.z/hi.z,0.,1.);
        var wall=mix(vec3f(.46,.40,.31),mix(vec3f(.36,.42,.40),vec3f(.50,.33,.24),step(.66,who)),step(.33,who));
        if(t==t3.y){wall=select(vec3f(.60,.58,.53),vec3f(.17,.105,.065),r.y>0.);}
        else if(t==t3.z){ let f=abs(vec2f(at.x-.4,at.y-.35)); wall=mix(wall,vec3f(.10,.075,.055),step(f.x,.42)*step(f.y,.30)); if(at.y>1.05){wall=mix(vec3f(.13,.085,.055),wall,step(.8,fract(at.x*.45+who)));} }
        let day=(.30+1.2*exp(-at.z*1.1))*.24;
        let edge=mix(.10,.34,fract(who*7.3)); let folds=.80+.20*sin(q.x*46.+3.*sin(q.y*3.)); let lace=smoothstep(edge+.02,edge-.02,.5-w.x)*step(.30,who);
        let inside=mix(wall*day,vec3f(.36,.35,.31)*folds*.55,lace*.9);
        c=mix(inside*.62,vec3f(.62,.61,.57),bar); rough=mix(.05,.6,bar);
        shade=mix(.55,1.,smoothstep(0.,.22,q.y))*mix(1.,.82,smoothstep(.1,0.,min(q.x,size.x-q.x))); shade=mix(.8,shade,sharp);
        // warm bulbs under the ceiling, here and there the cold flicker of a television
        let tone=mix(vec3f(1.,.56,.24),vec3f(.62,.70,1.),smoothstep(1.,1.4,v.c.z)*.55); let lamp=vec3f(.45,-.35,hi.z*.45); let gap=length(at-lamp);
        home=tone*(mix(wall*2.6/(.6+gap*gap),vec3f(.62,.52,.40)*folds*.75,lace)*1.15+.10)*v.c.x*(1.-.92*bar)*night;
      }
    }
  }
  let marine=v.hull.w>.5;
  if(marine){
    // Work in boat space so the paint and salt streaks cannot swim as the
    // hull pitches. A wet boot stripe has a much narrower specular lobe.
    let st=vec2f(v.hull.x+.69*v.hull.z,v.hull.y);
    let stain=textureSampleBias(noiseMap,smp,st*vec2f(1.23,.29),frame.grain.x).xyz;
    let tideline=1.-smoothstep(-.04,.195,v.hull.y+.057*(stain.y-.5));
    let brine=smoothstep(.52,.79,stain.x+.26*(grime.y-.5));
    if(v.layer==8u){
      c=v.c*.424*(.95+.065*stain.g-.061*brine);
      c*=mix(vec3f(1.),vec3f(.32,.49,.46),tideline);
      rough=mix(.305,.113,tideline)+.088*brine;
      shade=.74+.26*smoothstep(-.13,.33,v.hull.y);
      n=normalize(N+vec3f(stain.x-.5,stain.y-.5,stain.z-.5)*.043);
    }else if(v.layer==7u){
      let skyward=reflect(normalize(v.rel),N);
      let reflection=mix(vec3f(.025,.139,.172),atmos(normalize(vec3f(skyward.x,max(.016,skyward.y),skyward.z))),smoothstep(-.21,.31,skyward.y));
      let grazing=pow(1.-clamp(dot(-normalize(v.rel),N),0.,1.),4.);
      let below=mix(vec3f(.009,.019,.022),vec3f(.029,.052,.054),stain.z);
      c=below; rough=.103;
      home=reflection*(.13+.65*grazing)+vec3f(.29,.132,.04)*nightNow()*(.03+.38*stain.y);
    }else if(v.layer==5u){c=vec3f(.32,.355,.38)*(.79+.37*stain.r); rough=.205; metal=.88;}
  }
  // Flags hang free of the snow, painted roofs still collect it.
  let up=select(smoothstep(.35,.75,N.y+.35*(grime.z-.5)),smoothstep(.72,.86,N.y),v.layer==8u||v.layer==10u);
  let snow=up*smoothstep(.3,.6,coldAt(eco2.x,v.wp.y)+.3*(grime.x-.5))*(1.-cave);
  if(v.layer!=7u){c=mix(c,vec3f(.80,.84,.90),snow);}
  let wet=weatherAt(v.wp.xz).y*(1.-snow)*(1.-cave);
  c*=mix(1.,.62,wet*select(1.,0.,v.layer==7u)); rough=mix(rough,select(.44,.18,v.layer==5u||v.layer==7u),wet);
  let L=solar.sun.xyz; let V=normalize(frame.eye.xyz-v.wp);
  let H=normalize(L+V+vec3f(0.,1e-6,0.));
  let sun=sunlit(v.wp+N*.05,N)*weatherLight(v.wp);
  let visible=clamp(dot(N,L)*6.+.5,0.,1.)*sun;
  let lit=clamp(dot(n,L),0.,1.)*visible;
  // Occlude the lower hemisphere where masonry meets the terrain. Keep
  // floating hulls, transparent sheets and the tunnel lining independent.
  let contact=(1.-smoothstep(.015,.63,clearance))*(1.-abs(N.y));
  let foot=select(contact*(1.-cave),0.,marine||sheet||v.layer==7u);
  let open=.86-.51*foot;
  let metalness=metal*(1.-snow);
  let f0=mix(vec3f(.04),clamp(c,vec3f(.12),vec3f(.92)),metalness);
  // Widen the solar lobe as the pixel footprint outgrows the detail.
  let footprint=max(length(dx),length(dy));
  let alpha=clamp(rough*rough+.084*smoothstep(.015,.38,footprint),.065,1.);
  let diffuse=c*shade*(1.-metalness)*(1.-.17*foot);
  settle(v.wp,mountainSun(v.wp)*weatherLight(v.wp));
  var o=diffuse*(solar.suncol.xyz*lit*.92+skyLight(n,open)+localLight(v.wp,n));
  o+=solar.suncol.xyz*visible*sunFacet(n,V,H,alpha,f0);
  let r=reflect(-V,n);
  let skyWeight=smoothstep(-.23-.52*alpha,.23+.52*alpha,r.y);
  var environment=mix(solar.gndamb.xyz,solar.skyamb.xyz*1.6,skyWeight);
  if(rough<.48 && r.y>0. && cave<1.){
    let sky=mix(atmos(r),solar.hor.xyz,solar.zen.w);
    environment=mix(environment,sky,smoothstep(0.,.21,r.y)*(1.-smoothstep(.13,.48,rough)));
  }
  let rim=pow(1.-clamp(dot(n,V),0.,1.),5.);
  let specular=mix(f0,vec3f(1.),rim*(1.-alpha));
  let reflected=mix(environment,vec3f(.105,.082,.052)*(.5+.6*max(r.y,0.)),cave*.97);
  o+=reflected*specular*(1.-.83*alpha)*(1.-.74*foot);
  if(dist<134.&&solar.phase.x>.1&&cave<.1&&v.layer!=32u){
    let street=streetLight(v.wp,dist);
    let dy=street.z-1.85;
    o+=c*vec3f(.72,.35,.118)*nightNow()*street.y*exp(-dy*dy*.48);
  }
  if(v.layer==16u||v.layer==18u||v.layer==27u||v.layer==28u||v.layer==32u||v.layer==33u){o+=home;}
  // Reflect light on the bars and marked faces near the car, never on the sky or walls.
  if(v.layer==15u || v.layer==17u || v.layer==25u){
    let near=1.-smoothstep(18.,88.,dist);
    let facing=pow(abs(dot(n,V)),3.);
    let light=localLight(v.wp,n);
    o+=c*light*nightNow()*near*(.35+facing*(1.1+.6*wet));
  }
  if(v.layer==17u||v.layer==25u){o+=c*mix(.0,.85,nightNow())*(.35+step(.52,v.c.b)*.9);}                      // lit from within or by a lamp above
  if(marine){
    let rimLit=(.5+.5*cos(v.hull.y*18.+v.hull.x*1.5+solar.wind.z*2.));
    o+=home+vec3f(.019,.061,.063)*sun*rimLit*(1.-smoothstep(.24,.98,v.hull.y));
  }else if(v.layer==7u){
    // Someone is home once the sun has gone.
    let house=v.c.y>.4&&v.c.y<.6; let dark=smoothstep(.12,.6,solar.phase.x);
    if(house){o+=home;
    }else{o+=vec3f(1.,.62,.28)*2.4*v.c.x*dark;}
  }
  return SitePixel(finish(o,v.wp),mask);
}
