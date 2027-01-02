struct Out {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f,
  @location(1) @interpolate(flat) far: u32,
  @location(2) fn_: vec3f,
  @location(3) seen: vec3f,   // the same place measured from the eye
};
/** Seven kilometres from the middle of the map a coordinate knows only half millimetres, too coarse to take a slope from at arm's length. */
var<private> seen:vec3f;
/** Which way the raised skin looks, taken at its corners and smooth between them. */
var<private> skin:vec3f;
struct Patch {
  @location(0) place: vec4f,  // first cell x, z, cells per quad, lod
  @location(1) morph: vec4f,  // start, end, far
};
fn vertexAt(g:vec2f,p:Patch) -> vec3f {
  let c=p.place.xy+g*p.place.z;
  if(p.morph.z>.5){
    let xz=FAR0+c*FARCELL;
    var y=farHeight(vec2i(c));
    // Tuck the coarse ranges under the detailed survey.
    let q=min(min(xz.x-LAND0.x,LAND0.x+LAND.x-xz.x),min(xz.y-LAND0.y,LAND0.y+LAND.y-xz.y));
    if(q>1.){y-=min(110.,q*.45);}      // on the border itself both know the same height (rim in tools/karta/earth.py)
    return vec3f(xz.x,y,xz.y);
  }
  let xz=LAND0+c*CELL;
  var y=0.;
  if(p.place.z<1.){y=landAt(xz);}else{y=landHeight(vec2i(c));}                // between two corners of the survey: on its triangle
  return vec3f(xz.x,roadBench(xz,y),xz.y);
}
/** A corner of the ground, morphed towards the next coarser grid and raised by its scan. */
fn cornerAt(g:vec2f,p:Patch) -> vec3f {
  let a=vertexAt(g,p);
  let k=clamp((distance(a,frame.lodEye.xyz)-p.morph.x)/max(1.,p.morph.y-p.morph.x),0.,1.);
  var w=a; if(p.morph.z<.5&&k<1.){w=raised(a);}
  if(k>0.){
    var b=vertexAt(g-fract(g*.5)*2.,p); if(p.morph.z<.5){b=raised(b);}
    w=mix(w,b,k);
  }
  return w;
}
@vertex fn vs(@builtin(vertex_index) i:u32,p:Patch) -> Out {
  let g=vec2f(f32(i%65u),f32(i/65u));
  let w=cornerAt(g,p);
  var o:Out;
  o.pos=frame.vp*vec4f(select(w,bendHorizon(w),p.morph.z>.5),1.);
  o.wp=w;
  o.seen=w-frame.eye.xyz;
  o.far=u32(p.morph.z>.5);
  o.fn_=vec3f(0.,1.,0.);
  if(o.far==0u&&p.place.z<=2.&&frame.relief.x>.5&&distance(w,frame.lodEye.xyz)<150.){
    // Two steps, not one: while the net passes into the next coarser one every odd corner slides onto its neighbour.
    let ahead=select(2.,-2.,g.x>62.5); let below=select(2.,-2.,g.y>62.5);
    let a=(cornerAt(g+vec2f(ahead,0.),p)-w)*ahead; let b=(cornerAt(g+vec2f(0.,below),p)-w)*below;
    o.fn_=normalize(cross(b,a)+vec3f(0.,1e-9,0.));
  }
  if(o.far==1u){
    // Use a fixed physical stencil. Its size cannot jump when LOD changes.
    let c=vec2i(round((w.xz-FAR0)/FARCELL));
    let hx=(farHeight(c-vec2i(2,0))-farHeight(c+vec2i(2,0)))/(4.*FARCELL);
    let hz=(farHeight(c-vec2i(0,2))-farHeight(c+vec2i(0,2)))/(4.*FARCELL);
    o.fn_=normalize(vec3f(hx,1.,hz));
  }
  return o;
}

// Sample, flat, blendTwo, scatter and ground live in ranges.wgsl so inner
// survey and outer ranges share identical multi-scale scans and field shading.
/** Crushed stone has depth. The look is followed down into the scan until it meets a stone, and from there up again towards the sun. */
struct Dig { p:vec2f, lit:f32 };
fn dig(layer:i32,p:vec2f,N:vec3f,V:vec3f,L:vec3f,deep:f32,px:f32) -> Dig {
  let wide_=SPAN[layer]; let pick=scanChoice(p,wide_); let i=floor(pick);
  let a=scanOffset(i)*wide_; let b=scanOffset(i+1.)*wide_;
  let s=1./wide_; let lod=max(0.,log2(px*s*2048.)); let k=scanWeight(pick);
  let vn=max(dot(V,N),.16); let run=-(V.xz-N.xz*dot(V,N))/vn*deep; let n=mix(20.,8.,vn);
  var t=0.; var gone=0.; var was=0.; var at=p;
  for(var j=1.;j<=20.;j+=1.){
    if(j>n){break;}
    let q=p+run*(j/n); var h=0.; if(k<.98){h=textureSampleLevel(groundMap,smp,(q+a)*s,layer,lod).a*(1.-k);} if(k>.02){h+=textureSampleLevel(groundMap,smp,(q+b)*s,layer,lod).a*k;}
    let d=1.-h; let over=j/n-d;
    if(over>=0.){let back=over/max(over-was,1e-4); t=(j-back)/n; break;}
    was=over; t=j/n;
  }
  at=p+run*t; let ln=max(dot(L,N),.14); let up=(L.xz-N.xz*dot(L,N))/ln*deep; var shade=0.;
  for(var j=1.;j<=5.;j+=1.){
    let r=t*j/5.5; let q=at+up*r; var h=0.; if(k<.98){h=textureSampleLevel(groundMap,smp,(q+a)*s,layer,lod+.5).a*(1.-k);} if(k>.02){h+=textureSampleLevel(groundMap,smp,(q+b)*s,layer,lod+.5).a*k;}
    shade=max(shade,(t-r)-(1.-h)-.03);
  }
  return Dig(at,1.-clamp(shade*5.5,0.,1.));
}
/** What the loose stones of grit.wgsl leave on the ground round them: a dark foot and a shadow. */
fn strewnShade(p:vec2f,dist:f32) -> f32 {
  let c=vec2i(floor(p/GRIT)); let L=solar.sun.xyz; let s=-L.xz/max(L.y,.16); var o=1.; let k=smoothstep(12.5,8.5,dist);
  for(var y=-1;y<=1;y++){for(var x=-1;x<=1;x++){
    let g=gravelAt(c+vec2i(x,y)); var r=lane; let d=p-g.p; r.u-=dot(d,lane.side); r.off=abs(r.u)-r.half; if(g.d.w>strewn(r,g.p)){continue;}
    let w=length(d)/g.r; o=min(o,1.-.62*smoothstep(1.9,.8,w));
    let along=clamp(dot(d,s)/max(dot(s,s),1e-4),0.,g.r*1.25); o=min(o,1.-.66*smoothstep(1.12,.72,length(d-s*along)/g.r)*step(0.,L.y));
  }}
  return mix(1.,o,k);
}
struct Bones { v:vec4f, n:vec2f };
fn boneRead(i:f32,p:vec2f,dx:vec2f,dy:vec2f) -> Bones {
  let q=boneOf(i); let s=1./q.size; let uv=slant(p,q.way)*s+q.off; let gx=slant(dx,q.way)*s; let gy=slant(dy,q.way)*s;
  let m=textureSampleGrad(groundNormal,smp,uv,q.layer,gx,gy).xy*2.-1.;
  return Bones(textureSampleGrad(groundMap,smp,uv,q.layer,gx,gy),slant(vec2f(m.x,-m.y),vec2f(q.way.x,-q.way.y)));
}
fn bonesOf(p:vec2f,dx:vec2f,dy:vec2f) -> Bones {
  let pick=boneChoice(p); if(pick.y<=0.){return boneRead(pick.x,p,dx,dy);} let b=boneRead(pick.x+1.,p,dx,dy); if(pick.y>=1.){return b;}
  let a=boneRead(pick.x,p,dx,dy); return Bones(mix(a.v,b.v,pick.y),mix(a.n,b.n,pick.y));
}
var<private> dug:f32=1.;
/** Set by spray.wgsl: the colour of a patch this wide is wanted, not of a pixel. */
var<private> swatch:f32=0.;
/** Two dominant axes for walls. */
// In a vertical projection +V points down. Preserve the world Y
// component of the scanned gradient separately from the height channel.
fn wall(layer:i32,wp:vec3f,n:vec3f,dx:vec3f,dy:vec3f,scale:f32) -> Sample {
  let size=SPAN[layer]*scale; let s=1./size; let k=sides(n); let e=pieceAt(layer,wp,size);
  var c=vec3f(0.); var bump=vec3f(0.); var h=0.;
  if(k.x>.04){
    let r=scanAt(layer,vec2f(wp.z,-wp.y)*s,vec2f(dx.z,-dx.y)*s,vec2f(dy.z,-dy.y)*s,e);
    c+=r[0]*k.x; h+=r[1].z*k.x; bump+=vec3f(0.,-r[1].y,r[1].x)*k.x;
  }
  if(k.y>.04){
    let r=scanAt(layer,vec2f(wp.x,-wp.y)*s+.37,vec2f(dx.x,-dx.y)*s,vec2f(dy.x,-dy.y)*s,e);
    c+=r[0]*k.y; h+=r[1].z*k.y; bump+=vec3f(r[1].x,-r[1].y,0.)*k.y;
  }
  return Sample(c,h,bump);
}
/** Two pieces of one scan, the higher stone of the two on top where they meet. */
fn scanAt(layer:i32,uv:vec2f,gx:vec2f,gy:vec2f,e:Piece) -> array<vec3f,2> {
  var t=vec4f(0.); var m=vec3f(0.,0.,1.);
  if(e.f<.99){let q=slant(uv,e.ca)+e.a; let x=slant(gx,e.ca); let y=slant(gy,e.ca); t=textureSampleGrad(groundMap,smp,q,layer,x,y); m=unpackNormal(textureSampleGrad(groundNormal,smp,q,layer,x,y).xy); m=vec3f(slant(m.xy,vec2f(e.ca.x,-e.ca.y)),m.z);}
  if(e.f>.01){
    let q=slant(uv,e.cb)+e.b; let x=slant(gx,e.cb); let y=slant(gy,e.cb); let t2=textureSampleGrad(groundMap,smp,q,layer,x,y); var m2=unpackNormal(textureSampleGrad(groundNormal,smp,q,layer,x,y).xy); m2=vec3f(slant(m2.xy,vec2f(e.cb.x,-e.cb.y)),m2.z);
    if(e.f>=.99){return array<vec3f,2>(t2.rgb,vec3f(m2.xy,t2.a));}
    let share=smoothstep(.15,.85,e.f+(t2.a-t.a)*.8); t=mix(t,t2,share); m=mix(m,m2,share);
  }
  return array<vec3f,2>(t.rgb,vec3f(m.xy,t.a));
}
/** A scan laid over a slope: seen from above where it lies flat and from the sides where it is steep, so that nothing is drawn out. */
fn drape(layer:i32,wp:vec3f,N:vec3f,dx:vec3f,dy:vec3f,dist:f32,mask:f32,scale:f32) -> Sample {
  let steep=smoothstep(.86,.68,N.y); var o:Sample;
  if(steep<.99){o=ground(layer,wp.xz/scale,dx.xz/scale,dy.xz/scale,dist,mask);}
  if(steep>.01){
    let w=wall(layer,wp,normalize(vec3f(N.x,0.,N.z)+vec3f(1e-4,0.,0.)),dx,dy,scale);
    let q=Sample(w.c,w.h,vec3f(w.n.xz,1.)); if(steep>=.99){return q;}
    o=blendTwo(o,q,steep);
  }
  return o;
}
/** Karren: rain runs down bare limestone and cuts it into flutes with sharp crests. Slope across them, along x and z, and how deep the point lies. */
fn flutes(wp:vec3f,n:vec3f,dx:vec3f,dy:vec3f,span:f32) -> vec3f {
  let w=pow(abs(vec2f(n.x,n.z)),vec2f(5.)); let k=w/(w.x+w.y+1e-5);
  var o=vec3f(0.);
  for(var a=0;a<2;a++){
    if(k[a]<=.06){continue;}
    let u=select(wp.x,wp.z,a==0); let ux=select(dx.x,dx.z,a==0); let uy=select(dy.x,dy.z,a==0);
    let way=vec2f(1./span,1./(span*2.6));
    let q=vec2f(u,wp.y+u*.6)*way; let least=.02; let gx=max(abs(vec2f(ux,dx.y)*way),vec2f(least,0.)); let gy=max(abs(vec2f(uy,dy.y)*way),vec2f(0.,least));
    let h=textureSampleGrad(noiseMap,smp,q,gx,gy).xy; let s=textureSampleGrad(noiseMap,smp,q+vec2f(.02,0.),gx,gy).xy;
    // channels round below, crests sharp
    let a0=abs(h.x-.5)*1.5+abs(h.y-.5)*.8; let a1=abs(s.x-.5)*1.5+abs(s.y-.5)*.8;
    let rise=(a1-a0)/(.02*span);
    if(a==0){o.y-=rise*k[a];}else{o.x-=rise*k[a];}
    o.z+=a0*k[a];
  }
  return o;
}
/** Beds of limestone, a hand to a metre and a half thick: how the face leans in or out, and how near the joint is. */
fn beds(wp:vec3f,warp:f32,dx:vec3f,dy:vec3f) -> vec2f {
  let home=smoothstep(.44,.56,textureSampleLevel(noiseMap,smp,wp.xz/2900.+.2,1.).z); var o=vec2f(0.);
  for(var i=0;i<2;i++){
    let share=select(home,1.-home,i==0); if(share<.02){continue;}
    let dip=select(vec3f(-.52,1.,.60),vec3f(.74,1.,.33),i==0); let run=select(vec2f(.6,.8),vec2f(-.4,.92),i==0);
    let l=dot(wp,dip)+9.*warp; let along=dot(wp.xz,run)*.0031;
    let gx=vec2f(dot(dx,dip)/41.,dot(dx.xz,run)*.0031); let gy=vec2f(dot(dy,dip)/41.,dot(dy.xz,run)*.0031);
    let a=textureSampleGrad(noiseMap,smp,vec2f(l/41.,along),gx,gy).xy; let b=textureSampleGrad(noiseMap,smp,vec2f(l/41.+.008,along),gx,gy).xy;
    let joint=1.-smoothstep(.0,.045,min(abs(a.x-.5),abs(a.y-.44)));
    o+=vec2f(((b.x-a.x)+(b.y-a.y)*.6)/.008/41.,joint)*share;
  }
  return o;
}

// rows(), poljeCropAt() and field() live in ranges.wgsl for seamless border continuity.
/** Polished limestone slabs, laid in courses. */
fn slabs(p:vec2f,dx:vec2f,dy:vec2f,dist:f32,n3:vec4f,slope:f32,y:f32) -> Sample {
  // Narrow Dalmatian limestone courses. Every eleventh course runs as a
  // darker soldier band with its long edge across the surrounding bond.
  let q=vec2f(.9781*p.x-.2079*p.y,.2079*p.x+.9781*p.y);
  let fw=max(.0008,max(length(dx),length(dy)));
  let grain=textureSampleGrad(noiseMap,smp,p/1.9,dx/1.9,dy/1.9);
  let pore=textureSampleGrad(noiseMap,smp,p/.43,dx/.43,dy/.43);
  let bed=q+(.006*(pore.xy-.5)+.009*(grain.zw-.5));
  let course=.337;
  let j=i32(floor(bed.y/course));
  let row=toss(vec2i(j,41),206);
  let band=((j%11+11)%11)==0;
  let long=select(.49+.29*row.y,.194,band);
  let st=vec2f(bed.x/long+row.x*4.,bed.y/course);
  let id=toss(vec2i(floor(st)),108);
  let edge=(.5-abs(fract(st)-.5))*vec2f(long,course);
  let gap=min(edge.x,edge.y);
  let near=1.-smoothstep(.053,.19,fw);
  let weather=smoothstep(.41,.75,grain.w*.46+n3.z*.28+id.w*.26);
  let grout=.0035+weather*.0035;
  let joint=stripe(gap,grout*2.,fw)*near;
  let rim=(1.-smoothstep(.003,.017+.5*fw,gap))*near;
  let worn=smoothstep(.2,.85,grain.z*.61+pore.w*.39);
  let clay=vec3f(.308,.27,.215);
  let pale=vec3f(.384,.375,.337);
  var c=mix(clay,pale,.52+(.5-id.x)*near*.74+.24*(n3.y-.5));
  c*=mix(1.,.77+id.z*.38,near)*(.81+.31*grain.x);
  if(band){c*=mix(vec3f(1.),vec3f(.65,.695,.728),near);}
  let stoneFade=1.-smoothstep(15.,52.,dist);
  // Chipped arrises, pores and calcite veins soften toward the horizon.
  let vein=1.-smoothstep(.003,.022+.5*fw,abs(grain.y*.66+pore.x*.21+n3.y*.13-.53));
  let chip=smoothstep(.58,.81,pore.w)*rim;
  c*=1.+(.38*(pore.z-.5)+.13*vein-.26*chip-.12*worn)*stoneFade;
  c=mix(c,vec3f(.082,.074,.064),.79*joint);
  let n=select(vec2f(0.,sign(.5-fract(st.y))),vec2f(sign(.5-fract(st.x)),0.),edge.x<edge.y);
  let relief=(pore.xy-.5)*.17+.23*n*rim;
  let planar=vec2f(.9781*relief.x+.2079*relief.y,.9781*relief.y-.2079*relief.x);
  return Sample(c,.74-.17*rim-.06*chip,vec3f((id.xy-.5)*.041*near+planar*stoneFade,1.));
}
/** Nothing but carriageway under this pixel: leave out the soil, the stones and the grass. */
// Thin films darken the surface first. Pools nucleate gradually in the deepest
// hollows only after sustained rain, growing outward and draining down slopes.
fn standingFilm(water:f32,low:f32,slope:f32) -> f32 {
  let retained=water*(1.-smoothstep(.032,.18,slope));
  let fill=smoothstep(.38,.90,retained);
  return fill*smoothstep(.06,.22,low-.54*(1.-retained));
}
// Road::footprint and the reflection pass sample this same basin. Nucleate
// optically smooth pools gradually from basin centres as storage builds.
fn roadPool(storage:f32,N:vec3f,p:vec2f) -> f32 {
  if(storage<=.27){return 0.;}
  let gradient=N.xz/max(.2,N.y);
  let drain=vec2f(dot(gradient,lane.side),dot(gradient,vec2f(-lane.side.y,lane.side.x)));
  let start=floor(lane.s*2.)*.5;
  let s=f32(lane.way)*65536.+start;
  let a=roadBasin(vec2f(lane.u,s),lane.half,drain,storage);
  let b=roadBasin(vec2f(lane.u,s+.5),lane.half,drain,storage);
  let fine=textureSampleLevel(noiseMap,smp,p/1.85,0.).x-.5+.45*(textureSampleLevel(noiseMap,smp,p/.48,0.).y-.5);
  var basin=clamp(mix(a,b,(lane.s-start)*2.)+fine*.16*smoothstep(.02,.35,mix(a,b,.5)),0.,1.);
  // Low kerb gutter collects runoff on banked turns.
  let lowSide=clamp(drain.x*sign(lane.u)*4.5,0.,1.);
  let gutter=lowSide*smoothstep(lane.half-.55,lane.half-.08,abs(lane.u))*(1.-smoothstep(-.05,.12,lane.off))*.55;
  basin=max(basin,gutter*smoothstep(.36,.82,storage));
  let stage=smoothstep(.27,.78,storage);
  let spread=smoothstep(mix(.82,.10,stage),1.,basin);
  return spread*smoothstep(.28,.66,storage)*(.38+.62*basin);
}
// The church lane uses the same limestone courses as the adjoining square.
// Keep the fast path and the mixed verge consistent, including in the rain.
fn carriageway(p:vec2f,dx:vec2f,dy:vec2f,dist:f32,N:vec3f,y:f32) -> Paint {
  var a=asphalt(p,dx,dy,lane,dist);
  if((lane.flags&512u)!=0u){
    let noise=textureSampleGrad(noiseMap,smp,p/31.,dx/31.,dy/31.);
    let s=slabs(p,dx,dy,dist,noise,length(N.xz),y);
    let fade=smoothstep(.6,4.2,lane.s)*(1.-smoothstep(76.,81.,lane.s));
    let gutter=1.-smoothstep(.085,.18,abs(lane.off+.28));
    let rut=abs(abs(lane.u)-.84);
    let wear=1.-smoothstep(.12,.38,rut);
    a.c=mix(a.c,s.c*(.69-.10*wear-.23*gutter),fade);
    a.slope=mix(a.slope,s.n.xy,fade);
    a.white*=1.-fade;
    a.slick=mix(a.slick,.43+.21*wear,fade);
  }
  return a;
}
fn tarmac(p:vec2f,N:vec3f,eco2:vec4f,dist:f32,wp:vec3f,dx:vec2f,dy:vec2f) -> Ground {
  let a=carriageway(p,dx,dy,dist,N,wp.y);
  let rimLight=smoothstep(-1.3,-.24,lane.off)*(1.-smoothstep(40.,110.,dist))*solar.phase.x;
  var o:Ground; o.c=a.c+vec3f(.17,.175,.16)*a.white*rimLight; o.h=.8; o.slick=a.slick; o.wet=0.; o.snow=0.; o.pool=0.; o.dull=0.;
  var tilt=vec3f(a.slope.x,0.,a.slope.y);
  let sky=weatherAt(p); let n3=textureSampleGrad(noiseMap,smp,p/31.,dx/31.,dy/31.);
  let tracks=exp(-pow((abs(abs(lane.u)-lane.half*.5)-.8)/.4,2.));
  let cold=coldAt(eco2.x,wp.y);
  if(cold>.02){
    o.snow=smoothstep(.42,.60,cold+(n3.x-.5)*.34-.38-.26*tracks+.25*smoothstep(-1.2,0.,lane.off));
    o.c=mix(o.c,vec3f(.50,.525,.565)*(.8+.3*n3.y),o.snow); o.slick*=1.-o.snow;
  }
  let storage=sky.y*(1.-cave);
  if(storage>.27&&dist<340.){
    o.pool=roadPool(storage,N,p)*.85*(1.-o.snow)*smoothstep(340.,190.,dist);
    o.c*=1.-.35*o.pool; tilt*=1.-o.pool;
  }
  // Mud carried out of a field goes on as prints of the tread.
  if(dist<44.){
    let px=max(length(dx),length(dy)); let cut=printAt(p,max(0.,log2(max(px/.05,1e-3))));
    if(cut.y>.01 || (cut.z>.01 && o.snow>.01)){
      let r=rutLean(p,cut,px,1.);
      let k=cut.y*mix(.75,mix(.42,1.,r.z),smoothstep(.03,.01,px))*(1.-o.snow);
      o.c=mix(o.c,vec3f(.115,.080,.050)*(.75+.5*n3.x),k*.88);
      let packed=o.snow*cut.z;
      o.c=mix(o.c,o.c*vec3f(.63,.70,.78),packed*(.58+.42*r.z));
      o.slick*=1.-k;
      tilt+=vec3f(r.x,0.,r.y)*(.25*k+packed);
    }
  }
  o.n=normalize(N+tilt-N*dot(tilt,N));
  return o;
}
/** How much of the pool is brown water of a pit, for its light. */
var<private> brew: f32 = 0.;
struct Ground { c:vec3f, n:vec3f, wet:f32, snow:f32, h:f32, pool:f32, slick:f32, dull:f32, clay:f32 };
fn mountain(wp:vec3f,N:vec3f,eco:vec4f,eco2:vec4f,worn:f32,dist:f32) -> Ground {
  let dx3=select(dpdx(seen)*frame.grain.y,vec3f(swatch,0.,0.),swatch>0.); let dy3=select(dpdy(seen)*frame.grain.y,vec3f(0.,0.,swatch),swatch>0.);
  let p=wp.xz; let dx=dx3.xz; let dy=dy3.xz;
  // A two metre terrain cell can straddle two roads on different levels.
  // Do not project the verge or the white stripe down the intervening cliff.
  // Use the actual face, never a texture normal. Leave junction aprons alone.
  var road=paved(lane,p,dx,dy);
  if(road>.001&&lane.off> -1.75&&lane.adjoining>2.75){
    let face=cross(dx3,dy3);
    let steep=smoothstep(.38,.98,length(face.xz)/max(abs(face.y),1.e-10));
    let lift=smoothstep(.085,.32,abs(lane.rise));
    road*=1.-steep*lift*smoothstep(-1.75,-.74,lane.off);
    // Sample the unfilled bank just outside the painted stripe. A sudden
    // drop indicates lost shoulder material even after the road is seated.
    // The separate bridge/tunnel draw pass never consults the ground here.
    if(lane.kind>=2u&&lane.off>-.94&&!frontage(lane)&&dist<155.){
      let grain=textureSampleLevel(noiseMap,smp,p/3.8,1.).xy;
      let loose=lane.side*sign(lane.u)*(.13-lane.off+.27*(grain.x-.5));
      let verge=p+loose+vec2f(-lane.side.y,lane.side.x)*(.39*(grain.y-.5));
      let drop=wp.y-lane.rise-landAt(verge);
      lane.washout=smoothstep(.095,.59,drop)*(1.-smoothstep(85.,155.,dist));
    }
  }
  if(road>.998){
    var t=tarmac(p,N,eco2,dist,wp,dx,dy); if(dist<12.5&&lane.off>-2.2){let foot=strewnShade(p,dist); t.c*=mix(.5,1.,foot); dug=foot;} return t;
  }
  let n1=textureSampleLevel(noiseMap,smp,p/1730.,0.);
  let n2=textureSampleLevel(noiseMap,smp,p/247.,0.);
  let n3=textureSampleGrad(noiseMap,smp,p/31.,dx/31.,dy/31.);
  // The surface as it is drawn. What stands upright is rock, whatever the soft normal map makes of an edge.
  let turned=cross(dy3,dx3);
  let facet=turned*select(-1.,1.,dot(turned,frame.eye.xyz-wp)>0.)/max(length(turned),1e-12);
  // Blend the relief normal into the coarse slope before its samples disappear at 150 m.
  let body_=mix(facet,skin,frame.relief.x*(1.-smoothstep(88.,137.,dist)));
  // Which way the ground really lies here, raised stones and banks with it: by this a scan is laid on from above or from the side.
  let lie=normalize(mix(N,body_,.8*frame.relief.x*(1.-smoothstep(88.,137.,dist))));
  // The net knows a block only from a hand's breadth to the next: without a ragged seam rock and turf would meet along its triangles.
  var seamy=0.; if(dist<70.){let crumb=textureSampleGrad(noiseMap,smp,p/1.37+wp.y*.31,dx/1.37,dy/1.37); let bit=textureSampleGrad(noiseMap,smp,p.yx/.41+wp.y*.83,dx.yx/.41,dy.yx/.41); seamy=((crumb.x-.5)*2.6+(crumb.y-.5)*1.3+(bit.z-.5)*1.5)*smoothstep(70.,30.,dist);}
  let upright=smoothstep(1.05,1.95,length(body_.xz)/max(abs(body_.y),.05)+seamy)*frame.relief.x*(1.-smoothstep(310.,430.,dist));
  let slope=max(sqrt(max(0.,1.-N.y*N.y))/max(.05,N.y),upright*1.9);
  // Rubble and undergrowth lie in tongues, never in the four metre squares they are kept in.
  let lay=textureSampleGrad(layMap,edgeSmp,pastureUV(p),dx/LAND,dy/LAND).xy;
  var near2=textureSampleGrad(noiseMap,smp,p/5.9,dx/5.9,dy/5.9);
  // On a steep bank the patches of turf, earth and moss are cut from the side too: read from above they would run down it as stripes.
  let aslant=smoothstep(.55,1.05,slope)*smoothstep(240.,150.,dist);
  if(aslant>.01){
    let across=select(vec2f(wp.x,-wp.y),vec2f(wp.z,-wp.y),abs(lie.x)>abs(lie.z)); let ax=select(vec2f(dx3.x,-dx3.y),vec2f(dx3.z,-dx3.y),abs(lie.x)>abs(lie.z)); let ay=select(vec2f(dy3.x,-dy3.y),vec2f(dy3.z,-dy3.y),abs(lie.x)>abs(lie.z));
    near2=mix(near2,textureSampleGrad(noiseMap,smp,across/5.9+.41,ax/5.9,ay/5.9),aslant);
  }
  let ragged=(near2.x-.5)*.62+(near2.y-.5)*.34+(n3.z-.5)*.3;
  let duff=smoothstep(.24,.66,lay.y+ragged*.8)*smoothstep(1.02,.66,slope)*smoothstep(1700.,1350.,wp.y);
  var rubble=smoothstep(.16,.62,lay.x+ragged*.66);
  let soil=eco.x; let flow=eco.y; let wood=eco.z; let dolomite=eco2.y; let lush=clamp(eco2.z+(n2.x-.5)*.5+.26*lay.y,0.,1.);
  let high=smoothstep(880.,1420.,wp.y+260.*(n1.y-.5));

  // ---- soft ground
  let forest=max(smoothstep(.34,.70,wood+(n3.x-.5)*.42)*(1.-.72*smoothstep(.50,.62,n3.z*.6+n2.w*.4)),.86*duff);   // stone and turf break the litter
  let dry=smoothstep(.46,.12,lush+(n3.y-.5)*.3+(n2.y-.5)*.3);
  let pocket=pocketAt(p,slope,lush,lay.y)*(1.-rubble*.8)*smoothstep(1750.,1450.,wp.y)*(1.-smoothstep(120.,700.,dist)*.5);
  // How much rock a place has is a matter of the survey, where exactly it comes through one of the scanned hillsides.
  let bony=karst(n1,n2,n3,slope,soil,wp.y,lush,forest); let px_=max(length(dx),length(dy));
  var bone=Bones(vec4f(0.,.42,.5,0.),vec2f(0.)); if(bony>.02){bone=bonesOf(p,dx,dy);}
  // Beside a road the grader and the wheels have broken the pavement of the hill: no smooth slab there, but its rubble.
  let shoved=select(0.,1.-smoothstep(.5,2.7,lane.off+(n3.x-.5)*2.2+(n3.w-.5)*1.4),lane.kind<=5u);
  let stony=boned(bone.v.x,bony,mix(.055,.48,smoothstep(.02,.55,px_)))*(1.-.93*shoved); rubble*=1.-.85*shoved;
  // Under a sheer face, a litter of leaves or a sheet of rubble nobody sees the turf: leave it out.
  // Below a thousand metres, where it rains, rock needs a steeper wall to show.
  let mild=smoothstep(950.,350.,wp.y)*(.04+.24*smoothstep(.35,.75,lush));
  let sheer=slope+(n3.x-.5)*.42+(n2.x-.5)*.3-soil*.35-mild-.42*pocket>1.18;
  let turfed=!sheer&&max(stony,forest)<.94;
  var base=Sample(STONE*.5,.35,vec3f(0.,0.,1.));
  if(turfed){
  base=drape(MEADOW,wp,lie,dx3,dy3,dist,n3.x,1.);
  base.c*=meadowTint(n2,lush);
  if(dry>.01){
    let d=drape(DRY,wp,lie,dx3,dy3,dist,n3.x,1.);
    base=blendTwo(base,Sample(d.c*HAY,d.h,d.n),dry*.74);
  }
  if(high>.01){
    var t=flat(TURF,p,dx,dy,1.,.7);
    t.c*=TUFT*(.8+.36*n2.x);
    base=blendTwo(base,t,high*.86+(n3.x-.5)*.3);
  }
  // Where flowers stand in drifts the slope still carries their colour when no single one can be seen.
  if(dist>26.){
    let drift=smoothstep(.46,.66,n3.y)*smoothstep(.38,.6,n2.z)*smoothstep(26.,62.,dist)*smoothstep(1560.,1300.,wp.y)*(1.-smoothstep(.2,.5,wood))*clamp(1.-1.5*(frame.season.y+frame.season.z+frame.season.w),0.,1.);
    if(drift>.01){
      let sort=n2.y*2.2-.54; let speck=textureSampleGrad(noiseMap,smp,p/2.3,dx/2.3,dy/2.3); let dots=mix(smoothstep(.50,.66,speck.x),.42,smoothstep(80.,260.,dist));
      let dye=mix(mix(vec3f(.62,.60,.52),vec3f(.58,.045,.022),smoothstep(.16,.22,sort)),mix(vec3f(.62,.44,.06),vec3f(.25,.15,.48),smoothstep(.76,.84,sort)),smoothstep(.38,.44,sort));
      base.c=mix(base.c,dye,drift*dots*.52);
    }
  }
  // Tufts stand higher than what lies between them, and the eye sees their tops before it sees their feet. No light and shade is drawn on them by the side
  // the sun comes from: seen along a slope that runs together into stripes.
  let px_s=max(length(dx),length(dy)); let sod_=sod(p,px_s); base.c=sodTint(base.c,sod_);
  let tufted=smoothstep(7.,24.,dist)*smoothstep(.34,.07,px_s)*smoothstep(1.3,.7,slope);
  if(tufted>.01){
    // Here and there a cushion of thyme or sage, dark among the grass, of any size.
    let sage=textureSampleLevel(noiseMap,smp,p.yx/8.3+n3.xy*.9,log2(max(1.,px_s*31.))); let herb=smoothstep(.60,.70,sage.x*.72+sage.w*.28+(n3.w-.5)*.16);
    base.c*=mix(1.,.80+.36*smoothstep(.15,.75,sod_.z),tufted); base.c=mix(base.c,dot(base.c,vec3f(.3,.59,.11))*vec3f(.60,.66,.44),herb*.62*tufted);
  }
  // Blades stand on it nearby: their own shade falls on the turf.
  base.c*=mix(.76,1.,max(smoothstep(18.,120.,dist),smoothstep(.45,.85,slope)));
  base.c=strawed(base.c,.86*parched(p,lush,wp.y)*(1.-.5*forest));
  let grey=dot(base.c,vec3f(.3,.59,.11));
  base.c=sward(mix(vec3f(grey)*vec3f(1.05,1.,.82),base.c,.60),wp.y);
  // Terra rossa: the red earth lies in the hollows and shows between the tufts.
  let red=clamp(smoothstep(.54,.78,n2.x*.45+n3.z*.55+.22*smoothstep(.25,.8,soil)-.14*lush+(bone.v.z-.5)*.5*bony),0.,1.)*(1.-high*.8)*smoothstep(.75,.35,slope);
  if(red>.01){var r=redSoil(p,dx,dy,n3); r.c*=EARTH*(.8+.4*n2.z)*(1.-.62*smoothstep(.09,.20,r.c.g)); r.c=mix(r.c,dot(r.c,vec3f(.45,.4,.15))*vec3f(1.42,.94,.66),.55); base=blendTwo(base,r,red*.48*(1.-.75*smoothstep(.2,.5,wood)));}
  }
  if(forest>.01&&!sheer&&stony<.94){
    let conifer=smoothstep(520.,700.,wp.y+190.*(n1.x-.5));
    var f=drape(LEAVES,wp,lie,dx3,dy3,dist,n3.x,1.);
    if(conifer>.02){f=blendTwo(f,drape(NEEDLE,wp,lie,dx3,dy3,dist,n3.x,1.),conifer);}
    f.c*=mix(vec3f(.72,.74,.68),vec3f(.68,.70,.60),conifer);
    // The year's leaves come down copper and rot to brown by the end of winter.
    // Before autumn only the bleached rest of the last one lies about.
    f.c=mix(f.c,dot(f.c,vec3f(.3,.59,.11))*vec3f(1.22,1.,.70)*.92,.70*(1.-frame.season.y)*(1.-conifer)*step(frame.climate.x,9e5));
    let fallen=frame.season.y*(1.-conifer);
    f.c=mix(f.c,dot(f.c,vec3f(.3,.59,.11))*vec3f(1.95,1.02,.44)*(1.12-.3*frame.season.z),fallen*smoothstep(.15,.6,n3.y+.35)*.85);
    let distantCanopy=smoothstep(220.,1250.,dist);
    if(distantCanopy>.01){
      let crowns=canopyDomes(p,wp.y,dx,dy,conifer,n2,n3);
      f.c=mix(f.c,crowns.c,distantCanopy*.92);
      f.n=normalize(vec3f(mix(f.n.xy,crowns.bump,distantCanopy*.88),1.));
      f.h=mix(f.h,crowns.ao,distantCanopy*.7);
    }
    base=blendTwo(base,f,forest);
  }
  // Between the tufts of a dry slope lies what the winter brought down: chips of stone, bleached leaves, twigs.
  if(dist<95.&&!sheer&&stony<.9&&forest<.9){
    let amount=smoothstep(.38,.60,near2.w*.42+near2.y*.30+n3.y*.18+.34*smoothstep(.15,.55,slope)+.16*bony)*(1.-.75*forest)*(1.-.8*lush*lush)*smoothstep(95.,55.,dist);
    if(amount>.02){
      var q=drape(SCREE,wp,lie,dx3,dy3,dist,n3.y,.82); q.c*=STONE*.80; let brown=drape(LEAVES,wp,lie,dx3,dy3,dist,n3.x,1.15);
      q.c=mix(q.c,mix(vec3f(dot(brown.c,vec3f(.3,.59,.11))),brown.c,.42)*vec3f(.94,.84,.64),smoothstep(.66,.42,q.h+(near2.x-.5)*.5)); q.n=normalize(q.n+brown.n*.5);
      base=blendTwo(base,q,amount*.66);
    }
  }
  // ---- stones: the bone of the hill comes through the turf
  if(bony>.02&&!sheer){
    // Between the blocks lies what broke off them, in red earth.
    let chips_=bony*smoothstep(.42,.66,near2.z*.55+n3.w*.45)*smoothstep(.16,.5,bone.v.x)*(1.-.8*forest);
    if(chips_>.02&&stony<.96){var q=drape(SCREE,wp,lie,dx3,dy3,dist,n3.y,1.); q.c*=STONE*(.66+.3*n2.z); q.c=mix(q.c,vec3f(.17,.125,.08)*(.7+.6*near2.y),.55*smoothstep(.52,.30,q.h)); base=blendTwo(base,q,chips_*.72);}
  }
  if(stony>.01&&!sheer){
    let far=smoothstep(60.,260.,dist);
    // The skin of the rock is the weathered cliff itself, the cracked slab under it holds up at arm's length.
    var s=drape(CUTFACE,wp,lie,dx3,dy3,dist,n3.x,.66); s.c*=1.14;
    if(dist<240.){let slab=drape(BOULDER,wp,lie,dx3,dy3,dist,n3.x,1.25); let worn=.10+.40*smoothstep(.44,.62,n3.z); s=Sample(mix(s.c,slab.c*.43,worn),mix(s.h,slab.h,worn),s.n*vec3f(1.05,1.05,1.)+slab.n*vec3f(.6,.6,0.));}
    let tilt=smoothstep(.34,.66,slope+.22*(n3.y-.5)+.2*(n2.y-.5));
    let fan=tilt*max(smoothstep(780.,1050.,wp.y+200.*(n1.y-.5)),smoothstep(.60,.70,n2.y*.55+n3.w*.45)*.6);
    if(fan>.01){var chips=blendTwo(drape(TRACK,wp,lie,dx3,dy3,dist,n3.x,1.6),drape(TALUS,wp,lie,dx3,dy3,dist,n3.x,.62),.55+.6*(n3.y-.5)); chips.c*=STONE*.9; s=blendTwo(s,chips,fan*.8);}
    let close=smoothstep(38.,9.,dist);
    if(close>.01){
      let grain=drape(CLIFF,wp,lie,dx3,dy3,dist,n3.x,.47); let k=close*.8;
      s.c*=mix(vec3f(1.),clamp(grain.c/vec3f(.446,.440,.412),vec3f(.35),vec3f(1.6)),k); s.n+=vec3f(grain.n.xy*k*.9,0.);
    }
    // cracks and blocks of the hillside: dark at the foot of each, pale along its upper edge
    let afar=smoothstep(14.,48.,dist);
    s.c*=pow(clamp(bone.v.y*2.38,.20,1.7),mix(.80,1.25,afar))*mix(mix(.56,.40,afar),mix(.98,1.06,afar),smoothstep(.44,.68,bone.v.x+(bony-.60)*.5))*(.90+.26*bone.v.w)*(.84+.32*n2.z);
    // A few steps off, the blocks of the hillside show as what they are: each with its own face to the light and its own shade at the foot.
    let blocky=smoothstep(22.,70.,dist)*smoothstep(900.,300.,dist);
    if(blocky>.01){let b=drape(CUTFACE,wp,lie,dx3,dy3,dist,n3.x+.37,1.9); s.c*=mix(1.,clamp(dot(b.c,vec3f(.30,.59,.11))*4.9,.18,1.55),.80*blocky); s.n+=vec3f(b.n.xy*1.5*blocky,0.);}
    s.c*=mix(vec3f(1.),vec3f(1.05,.985,.90),smoothstep(.4,.65,n3.x*.5+n2.w*.5))*mix(vec3f(1.),vec3f(.97,.98,1.02),dolomite);
    s.c=mix(s.c,mix(vec3f(.085,.082,.046),vec3f(.10,.098,.072),near2.w),smoothstep(.60,.74,near2.x*.5+near2.y*.3+.2*lush)*.42*(1.-far));          // moss and grey lichen
    s.n=vec3f(s.n.xy+bone.n*mix(1.7,2.3,afar),s.n.z);
    if(far>.01){
      let mesh=textureSampleGrad(noiseMap,smp,p/83.+.3,dx/83.,dy/83.);
      s.c=mix(s.c,mix(vec3f(.100,.095,.046),vec3f(.052,.066,.030),mesh.z),smoothstep(.45,.62,mesh.x*.6+mesh.y*.4+.10*lush)*smoothstep(1650.,1150.,wp.y)*far*.5);
    }
    s.c=greyed(s.c)*.90; let edge=stony; base=Sample(mix(base.c*mix(1.,.72,smoothstep(0.,.5,edge)),s.c,edge),mix(base.h,.45+.5*bone.v.w,edge),mix(base.n,s.n,edge));
  }
  // Below an outcrop its own broken stone covers the turf, coarse at the foot and finer farther down, with earth in between.
  if(rubble>.01&&!sheer){
    var q=drape(TALUS,wp,lie,dx3,dy3,dist,n3.x,1.); let fine=drape(SCREE,wp,lie,dx3,dy3,dist,n3.y,1.); q=blendTwo(q,fine,smoothstep(.62,.30,lay.x+(near2.w-.5)*.4));
    q.c*=STONE*(.70+.30*n2.z)*mix(1.,mix(.46,1.08,smoothstep(.16,.56,q.h)),smoothstep(70.,20.,dist));
    q.c=mix(q.c,vec3f(.17,.135,.088)*(.7+.6*near2.y),.58*smoothstep(.50,.28,q.h+(near2.z-.5)*.4));
    base=blendTwo(base,q,rubble*.92);
  }
  let bed=smoothstep(.62,.8,flow+(n3.y-.5)*.12)*smoothstep(.75,.45,slope);
  if(bed>.01&&!sheer){var q=ground(PEBBLE,p,dx,dy,dist,n3.x); q.c*=STONE*.92; base=blendTwo(base,q,bed);}
  let shore=smoothstep(.36,.45,eco2.w+(n3.x-.5)*.10+(n2.x-.5)*.07);
  if(shore>.01){var q=ground(PEBBLE,p,dx,dy,dist,n3.x); q.c*=STONE; base=blendTwo(base,q,shore);}
  // ---- the coast: a white belt of washed limestone, pebble in the coves, pale sand under water
  let belt=smoothstep(3.4,1.2,wp.y+(n2.x-.5)*2.6+(n3.x-.5)*1.4)*smoothstep(600.,60.,wp.y);
  if(belt>.004){
    var q=ground(PEBBLE,p,dx,dy,dist,n3.x); q.c=mix(q.c*vec3f(.86,.85,.80),vec3f(.50,.48,.42),.35);
    var r=ground(BOULDER,p,dx,dy,dist,n3.x); r.c*=vec3f(.86,.86,.84)*mix(.62,1.06,smoothstep(.30,.60,n3.z*.5+textureSampleGrad(noiseMap,smp,p/5.3,dx/5.3,dy/5.3).x*.5));
    let cove=smoothstep(.44,.56,n2.y*.6+n1.z*.4+.5*(.16-slope));
    var b=blendTwo(r,q,cove);
    // the tide mark: black lichen just above the water, green weed just below
    b.c*=mix(vec3f(1.),vec3f(.34,.33,.31),smoothstep(.55,.25,abs(wp.y-.55+(n3.y-.5)*.5))*(1.-cove)*.7);
    let under=smoothstep(.05,-.5,wp.y);
    let sand=vec3f(.44,.42,.35)*(.82+.36*n3.y); let deep=smoothstep(-1.,-4.5,wp.y);
    b.c=mix(b.c,mix(b.c*vec3f(.72,.74,.60),sand,smoothstep(.35,.55,n2.z*.5+n3.z*.3+.3*deep)),under);
    // Water takes the red out of the light on its way down and back.
    b.c*=exp(min(0.,wp.y)*vec3f(.62,.085,.115));
    base=Sample(mix(base.c,b.c,belt),mix(base.h,b.h,belt),mix(base.n,b.n,belt));
  }

  // ---- worked land and stone floors
  var tame=0.;
  if(wp.y>.7&&slope<1.1){
    let f=poljeCropAt(p,wp.y,slope);
    if(f.code>0&&f.code<7){
      let fp=max(length(dx),length(dy));
      let narrow=f.code==3||f.code==4||f.code==5;
      let seam=mix(.28,1.16,smoothstep(.4,.72,n2.x+.31*(n3.z-.5)));
      let width=min(3.,fp*.46);
      let k=smoothstep(.10-width,seam+width,f.edge+(n3.x-.5)*.79)*smoothstep(.36,.24,slope);
      if(k>.004){
        let work=field(f,p,dx,dy,dist,n2,n3);
        // Preserve coverage, even when several strips fit in a pixel.
        let edge=mix(k,1.,smoothstep(2.,8.,fp)*.77);
        let periphery=mix(1.,.58+.32*n2.z,smoothstep(2.,29.,fp));
        let weight=edge*periphery*smoothstep(.36,.24,slope)*select(.92,.95,narrow);
        base=Sample(mix(base.c,work.c,weight),mix(base.h,work.h,weight),mix(base.n,work.n,weight));
        tame=k;
      }
    }
    if(f.code==0 && wp.y<990. && slope<.28){
      let uv=pastureUV(p);
      let cover=textureSampleGrad(pastureMap,edgeSmp,uv,0,dx/LAND,dy/LAND).xy;
      if(cover.x>.04 || cover.y>.02){
        let share=smoothstep(.04,.24,cover.x)*(1.-smoothstep(.12,.26,slope));
        let fresh=smoothstep(.27,.84,cover.x+.11*(n3.x-.5));
        // Spring pasture, freshly mown hay, and the later flush of green
        // share one world-space mask with the grass growing between wheels.
        let regrowth=clamp(.17+.75*fresh+.22*frame.season.x-.22*frame.season.y,0.,1.);
        let grass=mix(vec3f(.209,.171,.077),vec3f(.055,.098,.028),regrowth);
        let cut=dot(p,vec2f(.54,-.84))+.8*n2.y;
        let band=rows(cut,6.2,.44,max(length(dx),length(dy)))-.44;
        let baseGrey=dot(base.c,vec3f(.28,.55,.17));
        let mottled=(.84+.30*n3.y+.21*band*(1.-fresh))*clamp(.72+1.75*baseGrey,.67,1.34);
        let swardColour=sward(grass*mottled,wp.y);
        base.c=mix(base.c,swardColour,share*mix(.34,.91,smoothstep(18.,225.,dist)));
        // Project the actual hedge footprints and their sunward samples
        // into the valley as individual branch silhouettes fall below a pixel.
        let fade=smoothstep(330.,920.,dist);
        if(fade>.001 && cover.y>.008){
          let axis=solar.sun.xz/max(.22,solar.sun.y);
          let shade=textureSampleGrad(pastureMap,edgeSmp,uv+axis*1.8/LAND,0,dx/LAND,dy/LAND).y;
          let edge=clamp(cover.y*(1.14+.64*(n3.z-.5)),0.,1.);
          let leaf=mix(vec3f(.036,.054,.016),vec3f(.056,.086,.032),n2.x);
          base.c=mix(base.c*(1.-.45*shade*fade),leaf,fade*edge);
          base.n=normalize(base.n+vec3f((n3.xy-.5)*edge*fade,0.));
        }
        tame=max(tame,share);
      }
    }
    let floor_=smoothstep(.34,.62,textureSampleLevel(dressMap,edgeSmp,landUV(p),0.).x+(n3.x-.5)*.16)*(1.-smoothstep(.37,.61,slope));
    if(floor_>.004){let q=slabs(p,dx,dy,dist,n3,slope,wp.y); base=Sample(mix(base.c,q.c,floor_),mix(base.h,q.h,floor_),mix(base.n,q.n,floor_)); tame=max(tame,floor_);}
    // Course the first two rows of flagstones parallel to the kerb.
    // In the alleys retain the existing irregular limestone and worn steps.
    if(frontage(lane)&&lane.off>-.15&&lane.off<2.1){
      let across=lane.off-.31;
      let band=(1.-smoothstep(1.38,2.04,lane.off))*smoothstep(-.15,.05,lane.off);
      let q=vec2f(lane.s/.89,across/.46);
      let blocks=vec2f(q.x+.5*floor(q.y),q.y);
      let distance_=abs(fract(blocks+.5)-.5)*vec2f(.89,.46);
      let gap=min(distance_.x,distance_.y);
      let w=max(.004,max(length(dx),length(dy)));
      let joint=stripe(gap,.017,w);
      let rng=fract(sin(dot(floor(blocks),vec2f(79.451,18.11)))*21420.52);
      let grain=textureSampleGrad(noiseMap,smp,p/.89,dx/.89,dy/.89);
      let dark=.35*(1.-smoothstep(.28,.54,lane.off));
      let c=vec3f(.292,.275,.242)*(.81+.22*n3.y+.14*grain.x)*mix(.875+.21*rng,1.,smoothstep(.09,.31,w));
      let nearJoint=(1.-smoothstep(.008,.028+w,gap))*(1.-smoothstep(.028,.088,w));
      var slab=c*(1.-.55*joint-dark-.14*nearJoint);
      var micro=(grain.xy-.5)*.14+nearJoint*(.5-fract(blocks))*.32;
      // Flush tactile stone inserts on both sides of each dropped crossing.
      if((lane.flags&64u)!=0u&&lane.off<1.18){
        let u=vec2f(lane.s,lane.off-.47);
        let surround=smoothstep(.46-w,.48+w,lane.off)*(1.-smoothstep(1.03-w,1.07+w,lane.off));
        let grid=fract(u/.08)-.5;
        let dot_=1.-smoothstep(.19-w*5.,.24+w*5.,length(grid));
        let dots=dot_*(1.-smoothstep(.013,.044,w));
        let color=vec3f(.372,.241,.102)*(.8+.31*grain.y+.14*rng);
        slab=mix(slab,color*(1.-.37*joint+dots*(.14+.52*grid.x)),surround);
        micro+=surround*dots*grid*.7;
      }
      base.c=mix(base.c,slab,band);
      base.n=mix(base.n,vec3f(micro,1.),band);
      base.h=mix(base.h,.57-.23*joint,band);
      tame=max(tame,band);
    }
  }
  // Yards: concrete slabs laid on the level, oil where cars stand, grass in some of the joints. Painted into the ground like the roads.
  let yard=smoothstep(.79,.84,textureSampleLevel(dressMap,edgeSmp,landUV(p),0.).y+(n3.x-.5)*.03);
  if(yard>.004){
    let q=p/4.; let i=floor(q); let f=q-i; let e=(length(dx)+length(dy))/4.; let a=textureSampleGrad(noiseMap,smp,p/7.7,dx/7.7,dy/7.7); let b=textureSampleGrad(noiseMap,smp,p/1.3,dx/1.3,dy/1.3); let k=fract(sin(dot(i,vec2f(12.99,78.23)))*43758.5);
    let joint=1.-smoothstep(.005,.014+e,min(min(f.x,1.-f.x),min(f.y,1.-f.y))+(b.x-.5)*.006); var t=vec3f(.250,.243,.225)*(.84+.22*k)*(.78+.42*a.x)*(.92+.16*b.x); t*=1.-.55*joint; t*=1.-.55*smoothstep(.60,.76,a.y*.6+b.z*.4); t=mix(t,vec3f(.09,.12,.04),joint*smoothstep(.52,.64,a.z)*.8);
    let split=1.-smoothstep(.0,.012+e,abs(textureSampleLevel(noiseMap,smp,p/17.,2.).x-.5)); t*=1.-.35*split*smoothstep(.5,.7,a.w);
    base=Sample(mix(base.c,t,yard),mix(base.h,.7,yard),mix(base.n,vec3f((b.x-.5)*.16,(b.y-.5)*.16,1.),yard)); tame=max(tame,yard);
  }
  var c=base.c; var h=base.h;
  var bump=vec3f(base.n.x,0.,base.n.y);
  let fade=1./(1.+dist*.004);

  // ---- bare rock
  // On wooded cuts, break up the two-metre grid with pockets of
  // scree and litter. Blend the upper edge into the same face below it.
  let bank=smoothstep(.18,.58,wood)*smoothstep(.43,.82,slope)*(1.-smoothstep(54.,105.,dist));
  let tooth=(n3.y-.5)*.39+(n3.z-.5)*.22+(.48-h)*.26;
  let rock=clamp(smoothstep(.72-.27*bank,1.12+.08*bank,slope+(n3.x-.5)*.42+(n2.x-.5)*.3-soil*.35+(.5-h)*.12-mild-.42*pocket+tooth*bank),0.,1.)*(1.-tame);
  var layerUp=0.;
  if(rock>.004){
    // The triangle itself has a say in which way the wall is papered: where a cell stands steeper than the map knows, the scan would smear.
    var real=skin; if(dist>90.||frame.relief.x<.5){real=mix(skin,plainNormal(p),max(smoothstep(90.,120.,dist),step(frame.relief.x,.5)));}
    var face=normalize(vec3f(N.x+real.x*1.1,0.,N.z+real.z*1.1)+vec3f(1e-4,0.,0.));
    // A cheek of rock that looks along the wall wants the scan from its own side.
    let cheek=normalize(vec3f(body_.x,0.,body_.z)+vec3f(1e-5,0.,0.)); face=normalize(mix(face,cheek,upright*smoothstep(.80,.50,abs(dot(cheek,face))))+vec3f(1e-5,0.,0.));
    let big=wall(CUTFACE,wp,face,dx3,dy3,WALL_BIG);
    let mid=wall(LEDGE,wp,face,dx3,dy3,WALL_MID);
    var rc=big.c*1.72*mix(1.,clamp(dot(mid.c,vec3f(.30,.59,.11))*2.2,.45,1.6),.55);
    var rb=vec3f(big.n.xz*1.15+mid.n.xz*.7,big.h);
    var vertical=big.n.y*1.15+mid.n.y*.7;
    if(dist<70.){
      let fine=wall(BOULDER,wp,face,dx3,dy3,1.45);                       // the cracked slab scan holds up at arm's length
      let k=.88*smoothstep(70.,20.,dist);
      rc=mix(rc,rc*fine.c/vec3f(.491,.479,.440),k);
      rb+=vec3f(fine.n.xz*k*1.3,0.);
      vertical+=fine.n.y*k*1.3;
    }
    // Some hundred metres off those pictures melt into one grey. There the same broken stone is read again as large as the whole face: pillars, clefts, ledges with their own shade.
    let apart=smoothstep(45.,190.,dist); var vast=vec3f(0.);
    if(apart>.01){
      let a=wall(CUTFACE,wp+vec3f(7.3,0.,-3.1),face,dx3,dy3,5.6); let g=clamp(dot(a.c,vec3f(.30,.59,.11))*4.9,.16,1.7); rc*=mix(1.,g,.92*apart); vast=vec3f(a.n.xz,a.n.y)*1.7*apart; rb.z=mix(rb.z,a.h,.6*apart);
      if(dist>160.){let b=wall(CUTFACE,wp.xyz+vec3f(31.,11.,17.),face,dx3,dy3,15.); let k=smoothstep(160.,420.,dist); rc*=mix(1.,clamp(dot(b.c,vec3f(.30,.59,.11))*4.9,.22,1.6),.85*k); vast+=vec3f(b.n.xz,b.n.y)*1.6*k;}
      rb+=vec3f(vast.xy,0.);
    }
    // Slabs that lean back show their upper side, where a wall would only smear.
    let lean=smoothstep(.64,.82,min(min(N.y,real.y),abs(body_.y)));
    if(lean>.01){
      let slab=ground(BOULDER,p,dx,dy,dist,n3.x);
      let split=flat(CUTFACE,p,dx,dy,.9,.6);
      rc=mix(rc,mix(slab.c*.74,split.c*1.66,.62),lean); rb=mix(rb,vec3f(slab.n.x+split.n.x*.6,slab.n.y+split.n.y*.6,slab.h),lean);
      if(dist<70.){let grain=flat(CLIFF,p,dx,dy,.8,1.1); let k=.66*lean*smoothstep(70.,20.,dist); rc=mix(rc,rc*grain.c/vec3f(.446,.440,.412),k); rb+=vec3f(grain.n.xy*k*1.2,0.);}
    }
    // Flutes keep to clean faces, broad runnels from afar and finger-wide karren at arm's length.
    let clean=smoothstep(.42,.60,n3.z*.55+n2.z*.45);
    let steep=smoothstep(.98,.80,N.y);
    let run=flutes(wp,face,dx3,dy3,38.);
    rb+=vec3f(run.xy*1.5*steep*(.35+.65*clean),0.);
    rc*=mix(1.,mix(.62,1.08,smoothstep(.02,.26,run.z)),(.30+.45*clean)*steep);
    if(dist<160.){
      let cut=flutes(wp,face,dx3,dy3,9.); let k=smoothstep(160.,40.,dist)*clean*steep*.45;
      rb+=vec3f(cut.xy*.55*k,0.); rc*=mix(1.,mix(.66,1.07,smoothstep(.02,.24,cut.z)),k);
    }
    // Beds: each stands out a little over the joint below it, and grass finds earth in the joints.
    let bed_=beds(wp,n2.y+.05*n3.y,dx3,dy3);
    layerUp=clamp(-bed_.x*1.3,-.5,.5)*steep;
    let sheet=textureSampleLevel(noiseMap,smp,vec2f((wp.x*.8-wp.z*.6)/171.,wp.y/97.+(wp.x+wp.z)/610.),0.); let laid=.02+.75*smoothstep(.52,.72,sheet.x*.60+n3.w*.22+n2.x*.18);            // on some faces the beds are cut clean, on others weathered shut
    // Darken recessed ledges only while the scan can resolve them.
    // Suppress subpixel grooves and their normals together at distance.
    let resolved=1.-smoothstep(.34,2.6,max(length(dx3),length(dy3)));
    let recessed=1.-smoothstep(.16,.54,rb.z);
    let cavity=clamp(.40*bed_.y*laid+.22*recessed,0.,.48)*steep*resolved;
    rc*=mix(vec3f(1.),vec3f(.30,.35,.41),cavity);
    vertical=vertical*resolved*(1.-lean)+vast.z;
    // Ochre seeps and the black ink strokes that water leaves on a wall, here and there.
    let streak=textureSampleGrad(noiseMap,smp,vec2f((p.x-p.y)*.0125,wp.y*.0034),max(vec2f(abs(dx.x-dx.y)*.0125,0.),vec2f(.012,0.)),vec2f(0.,.012));
    let wall_=smoothstep(1.2,2.2,slope)*smoothstep(.40,.62,n2.w*.6+n3.w*.4);
    // Cooler weathered limestone in the joints, warm faces on the exposed shelves.
    let highDay=smoothstep(160.,500.,wp.y)*smoothstep(.12,.48,solar.sun.y);
    rc*=mix(vec3f(1.),mix(vec3f(.72,.77,.829),vec3f(1.02,.99,.948),smoothstep(.28,.70,rb.z*.55+n2.y*.45)),highDay*.24);
    rc*=rockToneAt(wp,dolomite,n1.x-.5,n2.x-.5)*mix(vec3f(1.),vec3f(.42,.43,.45),smoothstep(.52,.68,streak.x)*wall_*.75)*mix(vec3f(1.),vec3f(1.04,.80,.55),smoothstep(.55,.72,streak.z)*wall_*.65);
    // Macro Dinaric geological stratification, talus aprons & subalpine klekovina at mid/far range.
    let macroShare=smoothstep(240.,1350.,dist);
    if(macroShare>.01){
      let mk=dinaricMacro(wp,slope,flow,dolomite,lush,dx3,dy3,n1,n2,n3);
      rc=mix(rc,mix(rc,mk.c,.40)*mk.ao,macroShare);
      rb+=vec3f(mk.bump*macroShare*1.15,0.);
    }
    // Tufts and cushions along ledges and joints: from a distance the pale stone is meshed with olive and gold.
    let hold=textureSampleGrad(noiseMap,smp,vec2f((wp.x+wp.z)*.031,wp.y*.085+n3.x),vec2f(dx.x+dx.y,dx3.y*2.7)*.031,vec2f(dy.x+dy.y,dy3.y*2.7)*.031);
    let green=smoothstep(.52,.64,hold.x*.7+hold.y*.3+.12*bed_.y+.05*(lush-.4)+.11*smoothstep(1000.,300.,wp.y)*smoothstep(2.6,1.3,slope))*smoothstep(3.0,1.2,slope)*smoothstep(1720.,1150.,wp.y)*(.45+.55*smoothstep(.35,.6,n2.x));
    let crack=mix(1.,smoothstep(.62,.36,rb.z),smoothstep(60.,15.,dist));   // close by it sits in the cracks only
    rc=mix(rc,mix(vec3f(.150,.128,.058),vec3f(.060,.072,.032),hold.z)*(.7+.6*rb.z),green*.82*crack);
    let moss=smoothstep(.55,.85,lush+.2*(n2.z-.5))*smoothstep(2.2,.9,slope)*(1.-high)*.35;
    rc=mix(rc,rc*vec3f(.66,.72,.46),moss);
    // Close by, stone breaks through stone by stone; only from afar do rock and scree run into each other.
    let soilEdge=bank*(1.-smoothstep(1.24,1.81,slope));
    rc*=mix(vec3f(1.),vec3f(.53,.54,.45),soilEdge*(.73+.4*hold.z));
    let rim=clamp((rock-.5+(rb.z-h)*.8)*mix(7.,2.6,soilEdge)+.5,0.,1.)*smoothstep(.0,.12,rock);
    let r=mix(rim,rock,max(smoothstep(25.,120.,dist),.45*soilEdge));
    c=mix(c,greyed(rc)*.88,r); h=mix(h,rb.z,r);
    bump=mix(bump,vec3f(rb.x,vertical+layerUp,rb.y),r);
  }
  // The depth of litter depends on the canopy and how much of the slope
  // faces upward. Carry one loose, broken layer over both the limestone
  // and soil branches so a triangular face cannot select a whole material.
  let shelf=catchment(wp,wood,N.y,n3)*(1.-tame)*(1.-smoothstep(83.,170.,dist));
  if(shelf>.003){
    let q=p+vec2f(.39,-.52)*wp.y;
    let gx=dx+vec2f(.39,-.52)*dx3.y; let gy=dy+vec2f(.39,-.52)*dy3.y;
    let litter=flat(select(LEAVES,NEEDLE,wp.y+160.*(n2.z-.5)>637.),p,dx,dy,1.04,.73);
    let earth=flat(SOIL,q,gx,gy,.84,-.42);
    let chips=flat(SCREE,p,dx,dy,.69,-.39);
    let crust=textureSampleGrad(noiseMap,smp,q/3.78,gx/3.78,gy/3.78);
    let stone=smoothstep(.46,.76,.45*crust.z+.55*chips.h+.21*(.7-N.y));
    let fibre=smoothstep(.27,.73,litter.h*.65+crust.w*.35+.18*(N.y-.7));
    let moss=smoothstep(.39,.77,crust.x*.65+n3.y*.35+.14*(.62-h)+.08*lush);
    let duff=dot(earth.c,vec3f(.29,.58,.13))*vec3f(.51,.413,.32);
    var mantle=mix(duff,litter.c*vec3f(.59,.58,.51),fibre);
    mantle=mix(mantle,vec3f(.067,.083,.029)*(.45+crust.g),moss*.85);
    mantle=mix(mantle,chips.c*vec3f(.45,.435,.397),stone*.81);
    let amount=smoothstep(.04,.91,shelf+(crust.y-.5)*.53+(.51-h)*.42+(litter.h-.5)*.32);
    let mask=amount*smoothstep(.0,.23,shelf);
    c=mix(c*(1.-.26*shelf),mantle,mask);
    let micro=mix(mix(earth.n.xy,litter.n.xy,fibre),chips.n.xy,stone);
    bump=mix(bump,vec3f(micro.x,0.,micro.y),mask*.84);
    h=mix(h,mix(litter.h,chips.h,stone),mask);
  }
  // Turf holds on ledges between the walls.
  let crag=smoothstep(.1,.5,rock)*smoothstep(.98,.6,rock)*smoothstep(1500.,1200.,wp.y)*smoothstep(25.,130.,dist);
  if(crag>.02){
    let g=outcrop(p,dx,dy,n2);
    c=mix(c,g.c*STONE*1.2*(.8+.4*n2.x),crag*.6);
    bump=mix(bump,vec3f(g.n.x,0.,g.n.y),crag*.5);
  }
  // Drainage connects the marshy hollows to their tributaries. No
  // water plane here: a shaded bank stays firm until mireAt says otherwise.
  if(slope<.55 && wp.y>2. && wp.y<1350. && road<.98 && yard<.15){
    let water=textureSampleGrad(pastureMap,edgeSmp,pastureUV(p),1,dx/LAND,dy/LAND).y;
    let swale=smoothstep(.22,.85,water+(n3.x-.5)*.25+(n2.y-.5)*.12)*(1.-smoothstep(.19,.55,slope));
    let green=mix(vec3f(.075,.089,.026),vec3f(.027,.052,.017),swale);
    c=mix(c,sward(green,wp.y)*(.69+.61*n3.y),swale*(.72-.45*tame)*(1.-worn));
  }
  // ---- the off-road track: two wheel lines and a worn crown
  let px0=max(length(dx),length(dy));
  if((worn+.3*shoved)*(1.-tame)>.02&&tame<.9){
    let dirt=lane.kind==5u; let packed=select(0.,wheelLines(lane),dirt);
    // Close by the stones stand up out of it: loose and coarse between the wheels, pressed in and dusty where they roll.
    var q=p; let deep=select(.030,mix(.050,.020,packed),dirt)*smoothstep(26.,15.,dist)*smoothstep(.50,.72,worn);
    if(deep>.002){let e=dig(TRACK,p,N,normalize(frame.eye.xyz-wp),solar.sun.xyz,deep,px0); q=e.p; dug=mix(1.,e.lit,smoothstep(.002,.012,deep));}
    var t=ground(TRACK,q,dx,dy,dist,n3.x);
    // Where the gravel runs over the shoulder and down the bank, it is laid on from the side: read from above, every stone would be drawn out into a streak.
    let bank=smoothstep(.93,.80,lie.y)*smoothstep(-.6,.1,lane.off);
    if(bank>.01){let w=wall(TRACK,wp,normalize(vec3f(lie.x,0.,lie.z)+vec3f(1e-4,0.,0.)),dx3,dy3,1.); t=blendTwo(t,Sample(w.c,w.h,vec3f(w.n.xz,1.)),bank);}
    let edge=worn+(n3.x-.5)*.10+(t.h-h)*.20+(h-.5)*-.06+select(0.,.30*shoved*smoothstep(.34,.58,near2.y*.6+near2.w*.4),lane.off>-.6);
    let crown=dirt&&abs(lane.u)<.78;
    let k=select(smoothstep(.60,.70,edge),smoothstep(.48,.79,edge),crown);
    // makadam: pale crushed limestone rolled into the earth of the place, which stays on the crown and the verge
    var earth=redSoil(q,dx,dy,n3); earth.c*=1.-.62*smoothstep(.09,.20,earth.c.g);
    let clay=mix(vec3f(1.02,.92,.74)*dot(earth.c*EARTH,vec3f(.4,.4,.2)),earth.c*EARTH,smoothstep(.46,.68,n2.x*.5+n3.z*.5)*.85);
    let m1=textureSampleGrad(noiseMap,smp,p/6.7,dx/6.7,dy/6.7);
    let rolled=smoothstep(.60,.74,edge+(m1.y-.5)*.24)*mix(1.,.55,smoothstep(.46,.66,m1.x*.5+n3.y*.5)*(1.-packed));
    let sorts=mix(vec3f(1.03,1.,.93),vec3f(.95,.98,1.01),smoothstep(.40,.62,near2.x*.5+m1.x*.5));
    var tc=mix(clay*1.1,t.c*STONE*.90*sorts,clamp(rolled*(.46+.95*t.h),0.,1.))*(.82+.30*n2.x);
    // Mixed loam and broken limestone around a living tuft. The tyre
    // lines stay pale, even through a long section of grass.
    if(crown){
      let shoulder=(1.-smoothstep(.54,.88,worn))*(1.-smoothstep(.45,.78,abs(lane.u)));
      tc=mix(tc,clay*vec3f(.90,.86,.70),.68*shoulder);
    }
    tc*=mix(1.,mix(.50,1.12,smoothstep(.12,.72,t.h)),smoothstep(60.,20.,dist)*(1.-.5*packed));
    // Dust: the wheels grind it and it settles in their lines.
    tc=mix(tc,mix(vec3f(.355,.335,.300),vec3f(.335,.275,.215),smoothstep(.5,.7,n2.x))*(.86+.28*m1.z),.46*packed*f32(dirt));
    c=mix(c,tc,k); h=mix(h,t.h,k); dug=mix(1.,dug,k);
    bump=mix(bump,vec3f(t.n.x,0.,t.n.y)*mix(1.25,.7,packed),k);
    if(dirt){
      // Pot holes and the washboard that braking wheels leave.
      let hole=smoothstep(.66,.78,m1.x*.62+m1.w*.38)*smoothstep(.2,.7,packed); let wave=sin(lane.s*8.4+m1.x*5.)*smoothstep(.55,.72,n3.w)*packed*smoothstep(40.,15.,dist);
      c*=1.-.20*hole; h=mix(h,.12,hole); bump+=vec3f(lane.side.y,0.,-lane.side.x)*wave*.16;
    }
  }
  // ---- the carriageway
  var slick=0.; var white=0.;
  if(road>.002){
    let a=carriageway(p,dx,dy,dist,N,wp.y);
    // The broken lip stands a finger high: its own dark under it, and on it the light that comes from the side.
    let lip=smoothstep(.02,.5,road)*smoothstep(.998,.6,road)*smoothstep(30.,8.,dist); c*=1.-.45*lip; bump+=vec3f(lane.side.x,0.,lane.side.y)*sign(lane.u)*lip*.7;
    let rimLight=smoothstep(-1.3,-.24,lane.off)*(1.-smoothstep(40.,110.,dist))*solar.phase.x;
    c=mix(c,a.c+vec3f(.17,.175,.16)*a.white*rimLight,road); h=mix(h,.8,road); dug=mix(dug,1.,road); slick=a.slick*road; white=a.white*road;
    bump=mix(bump,vec3f(a.slope.x,0.,a.slope.y),road);
  }
  if(dist<12.5&&lane.kind<=5u&&lane.off<1.6){let foot=strewnShade(p,dist); c*=mix(.45,1.,foot); dug=min(dug,foot);}
  let sky=weatherAt(p);
  // ---- snow
  let cold=coldAt(eco2.x,wp.y);
  let snow=smoothstep(.42,.60,cold*smoothstep(1.55,.5,slope-(h-.5)*.35)+(n3.x-.5)*.26+(n2.x-.5)*.3-(h-.5)*.2-road*(.34+.26*exp(-pow((abs(abs(lane.u)-lane.half*.5)-.8)/.4,2.))))*smoothstep(.0,.12,cold);
  if(snow>.004){
    let s=ground(SNOW,p,dx,dy,dist,n3.x);
    // Old firn in the hollows, fresher ridges between, a little dust and grit on both.
    let firn=smoothstep(.35,.7,n2.y+.4*(n3.y-.5));
    c=mix(c,mix(vec3f(.50,.525,.565),vec3f(.40,.425,.46),firn)*(.62+.48*s.c.g+.14*n2.x)*mix(1.,.86,smoothstep(.62,.8,n3.z)),snow);
    let drift=textureSampleGrad(noiseMap,smp,vec2f(p.x*.9+p.y*.4,p.y*.35-p.x*.15)/11.,dx/11.,dy/11.).xy-.5;
    bump=mix(bump,vec3f(s.n.x,0.,s.n.y)*1.15+vec3f(drift.x,0.,drift.y)*.9,snow);
  }
  // ---- rain stands in the ruts and the hollows of level ground
  var pool=0.;
  if(sky.y>.27&&dist<340.&&(slope<.22||road>.0)){
    let soft=max(smoothstep(.62,.80,worn),.55*(1.-rock)*(1.-forest));
    let low=(.52-h)*.55+(n3.x-.5)*.85+(textureSampleLevel(noiseMap,smp,p/8.3,0.).y-.5)*1.05+.16*smoothstep(.80,.95,worn);
    let storage=sky.y*(1.-cave);
    let floorPool=standingFilm(storage,low-.10,slope)*soft;
    var asphaltPool=0.;
    if(road>.0){asphaltPool=roadPool(storage,N,p)*.85;}
    pool=mix(floorPool,asphaltPool,road)*(1.-snow)*smoothstep(340.,190.,dist);
    c=mix(c,c*vec3f(.50,.47,.42)+vec3f(.006,.005,.003),pool*.75);
    bump*=1.-pool;
  }
  // ---- mud, snow ruts, and what the wheels have left in soft ground
  let bog=mireAt(p).x*(1.-road*(1.-step(5.,f32(lane.kind)))); let px=max(length(dx),length(dy)); var cut=vec4f(0.); var muddy=0.;
  if(dist<46.){cut=printAt(p,max(0.,log2(max(px/.05,1e-3))));}
  var r=vec3f(0.);
  if(cut.y+cut.z>.01 || abs(cut.x)>.002){
    r=rutLean(p,cut,px,max(max(snow,cut.y),smoothstep(.08,.36,bog)));
  }
  if(snow>.04&&(cut.y+cut.z>.01||abs(cut.x)>.002)){
    let press=clamp(cut.z*.60+max(0.,-cut.x*8.),0.,1.)*snow;
    let packedSnow=mix(c,c*vec3f(.62,.70,.80),press*(.62+.38*r.z));
    let berm=clamp(cut.x*14.,0.,1.)*snow;
    c=mix(packedSnow,vec3f(.60,.64,.70),berm*.55);
    bump=mix(bump,bump*.42,press)+vec3f(r.x,0.,r.y)*snow;
  }
  if(bog>.03||cut.y+cut.z>.01){
    let ragged=(n3.y-.5)*.16+(textureSampleGrad(noiseMap,smp,p/4.7,dx/4.7,dy/4.7).x-.5)*.20;
    // Filter subpixel clods and banks into a damp fringe. Do not
    // broadcast the fully soaked clay normal over a distant footprint.
    let area=mix(bog,textureSampleGrad(mireMap,edgeSmp,landUV(p),dx/LAND,dy/LAND).x,smoothstep(.72,4.,px));
    let verge=smoothstep(.08,.79,area+ragged*.65);
    let closeMuck=smoothstep(.09,.30,bog+ragged*smoothstep(.02,.12,bog));
    let muck=mix(closeMuck,verge*.74,smoothstep(42.,380.,dist))*(1.-snow); let open_=max(muck,cut.y*(1.-road)*(1.-snow)*.92);
    // Grass under a wheel lies flat and shines paler along the way it went.
    c*=1.-.26*cut.z*(1.-open_)*(1.-snow)*(1.-road);
    if(open_>.01){
      let s=flat(SOIL,p,dx,dy,.8,.9); let f=textureSampleGrad(noiseMap,smp,p/.9,dx/.9,dy/.9); let grain=mix(1.,clamp(dot(s.c,vec3f(.4,.4,.2))*5.5,.35,1.5),.52);
      let clay=mix(vec3f(.092,.062,.038),vec3f(.140,.074,.040),smoothstep(.35,.7,n2.z))*mix(1.35,.80,max(smoothstep(.2,.5,bog),cut.y*.5));
      c=mix(c,clay*grain*(.80+.4*f.x)*mix(1.,.65,r.z),open_); h=mix(h,.45+.4*(f.y-.5)-.16*r.z,open_);
      bump=mix(bump,vec3f(s.n.x+(f.z-.5)*.54,0.,s.n.y+(f.w-.5)*.54)*(.81-.43*cut.z),open_);
      muddy=open_*(.35+.65*smoothstep(.12,.45,max(bog,cut.y*.5)));
    }
    bump+=vec3f(r.x,0.,r.y)*(1.-road)*(1.-snow);
    // Level pit water and seepage into deep ruts; sloped pits drain instead of bulging.
    let pitVista=1.-smoothstep(155.,330.,dist);
    let stands=puddleAt(p,bog)*pitVista; let seeps=smoothstep(.045,.10,-cut.x)*smoothstep(.22,.50,bog)*(1.-smoothstep(.05,.11,slope))*pitVista;
    let wetter=max(smoothstep(.0,.024,stands+(f32(stands>.0005))*(n3.x-.5)*.012),seeps*.92)*(1.-snow);
    if(wetter>.004){
      let depth_=max(stands,seeps*.05); c=mix(c,mix(c*.62,vec3f(.070,.052,.034)*(.85+.3*n3.x),smoothstep(.01,.12,depth_)),wetter); bump*=1.-wetter; pool=max(pool,wetter*.96); brew=wetter;
    }
  }
  // Outside the moving shadow cascades use integrated tree cover.
  // The camera and light rays intersect different points on a canopy.
  if(dist>140. && road<.98 && wp.y>1. && wp.y<1830.){
    let uv=pastureUV(p);
    let axis=solar.sun.xz/max(.20,solar.sun.y);
    let view=normalize(frame.eye.xyz-wp);
    let lod=smoothstep(140.,390.,dist)*(1.-road);
    let deciduous=1.-.51*frame.season.z*(1.-smoothstep(540.,800.,wp.y));
    var shade=0.;
    // Gather the height moment at two strata. Projecting a constant
    // tree height incorrectly doubles poplar shadows on the sunny side.
    for(var i=0;i<2;i++){
      let plane=select(5.5,13.,i==1);
      let climb=max(.34,1.+dot(axis,N.xz)/max(N.y,.25));
      let offset=axis*plane/climb;
      let trees=textureSampleGrad(pastureMap,edgeSmp,uv+offset/LAND,2,dx/LAND,dy/LAND).xy;
      if(trees.x>.002){
        let high=smoothstep(8.,17.,trees.y*32./trees.x);
        shade+=trees.x*select(1.-high,high,i==1);
      }
    }
    dug*=1.-clamp(shade*1.28,0.,.94)*lod*deciduous*smoothstep(.012,.15,solar.sun.y);
    let fall=smoothstep(540.,2140.,dist);
    let under=textureSampleGrad(pastureMap,edgeSmp,uv,2,dx/LAND,dy/LAND).xy;
    c*=1.-.41*under.x*lod*deciduous;
    let k=fall*smoothstep(.08,.52,view.y);
    if(k>.01){
      let shift=view.xz*(7.5/max(.24,view.y));
      let trees=textureSampleGrad(pastureMap,edgeSmp,uv+shift/LAND,2,dx/LAND,dy/LAND).xy;
      let leaf=mix(vec3f(.047,.071,.026),vec3f(.018,.038,.019),smoothstep(510.,840.,wp.y));
      let cover=clamp(.68*trees.x+.26*under.x,0.,1.)*k*deciduous*(1.-snow);
      c=mix(c,leaf*(.63+.72*n2.x)*(.66+.66*n3.y),cover);
    }
  }
  let tint=mix(.86+.28*n1.z,1.,max(road,muddy));
  var o:Ground;
  o.slick=slick*(1.-snow);
  o.pool=pool;
  let strength=mix(1.,1.15,rock)*mix(.55,1.,fade);
  // Where the ground is really raised, its own planes turn the light, and what lies deep between the stones stays dark.
  var M=N; let body=frame.relief.x*(1.-road)*(1.-tame)*smoothstep(95.,30.,dist);
  if(body>.01){
    let real=skin;
    M=normalize(mix(N,real,body*mix(.55,.75,rock)));
    c*=mix(1.,mix(.60,1.08,smoothstep(.10,.55,h)),body*.8*(1.-snow));
  }
  o.c=c*tint;
  o.n=normalize(M+(bump-M*dot(bump,M))*strength);
  o.wet=clamp(bed*.7+shore*.4+muddy*.88,0.,1.);
  o.dull=forest*(1.-road)*(1.-snow)*(1.-muddy);
  o.clay=muddy;
  o.snow=snow;
  o.h=h;
  return o;
}
var<private> runoff:vec2f; // flowing coverage and travelling ripple
fn shadeLand(wp:vec3f,N:vec3f,g:Ground,open:f32) -> vec4f {
  let V=normalize(frame.eye.xyz-wp);
  let L=solar.sun.xyz;
  let dist=distance(frame.eye.xyz,wp);
  let above=mix(solar.skyamb.xyz,vec3f(.092,.070,.041),cave*.97);  // in a tunnel the lamps under the vault stand for the sky
  // Raised rock is lit by its own planes: what turns away from the sun is dark without asking the shadow map, what it only grazes
  // asks from a little farther out, or the wall would shimmer with its own shadow.
  var real=N; let body=frame.relief.x*smoothstep(140.,95.,dist)*smoothstep(.97,.90,N.y);
  if(body>.01){real=normalize(mix(N,skin,body));}
  let graze=clamp(dot(real,L),0.,1.);
  // Where light only skims the rock every pimple would throw a shade metres long, and another one with every step nearer. The question is
  // asked from beyond the pimples: what stands up in earnest, a tree or a spur, still darkens the wall.
  let skim=pow(1.-graze,2.);
  let sun=sunlit(wp+(real*.40+L*1.7*skim)*skim*body,mix(N,real,body))*mix(1.,smoothstep(.0,.22,graze),body)*weatherLight(wp)*dug;
  let raw=dot(g.n,L);
  let macroLit=clamp(dot(N,L)*4.+.4,0.,1.);
  let wrap=clamp(raw*.88+.12*g.snow+.06,0.,1.)*macroLit;
  let sky=weatherAt(wp.xz)*(1.-cave);
  let water=clamp(sky.y+g.wet,0.,1.);
  // Soaked soil and stone go darker still than the bank of a stream.
  var albedo=g.c*mix(1.,.50,water*(1.-g.snow))*mix(1.,.92,sky.y*(1.-g.snow));
  let crevice=mix(.62,1.,smoothstep(.0,.45,g.h));
  let occ=open*mix(crevice,1.,g.snow*.8);
  settle(wp,mountainSun(wp)*weatherLight(wp));
  var c=albedo*(solar.suncol.xyz*wrap*sun*.9+skyLight(g.n,occ)+localLight(wp,g.n));
  let H=normalize(L+V+vec3f(0.,.000001,0.));
  let F=pow(1.-clamp(dot(g.n,V),0.,1.),5.);
  let gloss=water*(1.-g.snow)*(1.-.86*g.dull);
  if(gloss>.01){
    c+=above*gloss*(.02+(.32+.16*sky.y*smoothstep(220.,40.,dist))*F)*occ;
    var glint=pow(max(0.,dot(g.n,H)),90.)*.7;
    if(g.clay>.01){
      // A particulate water film over clay. GGX with correlated Smith
      // visibility, dielectric Fresnel and a wider lobe on rough ridges.
      // The standing water reflection is composited separately below.
      let nl=clamp(raw,0.,1.);
      let nv=clamp(dot(g.n,V),.01,1.);
      let nh=clamp(dot(g.n,H),0.,1.);
      let a=mix(.245,.43,smoothstep(.24,.63,g.h));
      let a2=a*a;
      let r=(nh*a2-nh)*nh+1.;
      let D=a2/(3.141593*r*r);
      let vis=.5/max(.0001,nl*sqrt(nv*nv*(1.-a2)+a2)+nv*sqrt(nl*nl*(1.-a2)+a2));
      let fresnel=.022+.978*pow(1.-clamp(dot(V,H),0.,1.),5.);
      glint=mix(glint,D*vis*fresnel*nl,smoothstep(.01,.42,g.clay));
    }
    c+=solar.suncol.xyz*sun*glint*gloss;
  }
  if(g.slick>.004){
    // Polished stone in the binder: a sheen towards a low sun, dull from above.
    c+=(solar.suncol.xyz*sun*pow(max(0.,dot(g.n,H)),26.)*.16+above*F*.16*occ)*g.slick;
  }
  if(g.pool>.004){
    // A puddle mirrors the sky above the ridge and shivers under the drops. Below zero it is a sheet of ice.
    let ice=frostAt(wp.y);
    let ring=drops(wp.xz,sky.x,dist)*(1.-ice);
    var still=normalize(mix(vec3f(0.,1.,0.),N,.35*(1.-brew))+vec3f(ring.x,0.,ring.y)*.16);
    var wash=vec4f(0.);
    if(brew>.01){
      let t=frame.eye.w; let q=wp.xz; let a=textureSampleLevel(noiseMap,smp,q/2.3+t*.021,1.).xy-.5; let b=textureSampleLevel(noiseMap,smp,q/.9-t*.034,1.).xy-.5;
      wash=washAt(q)*brew*(1.-ice);
      still=normalize(still+vec3f(a.x+b.x*.5,0.,a.y+b.y*.5)*.085*brew+vec3f(wash.x,0.,wash.y));
    }
    var R=reflect(-V,still); R.y=abs(R.y)+.01;
    let grazing=mix(.028+.972*pow(1.-clamp(dot(still,V),0.,1.),5.),.055+.90*pow(1.-clamp(dot(still,V),0.,1.),3.2),brew);
    var image=mix(cloudColor(atmos(normalize(R))),solar.gndamb.xyz*.8,smoothstep(.30,.04,R.y)*(1.-open*.55)*(1.-brew))*(1.-.93*cave)+above*cave;
    if(brew>.01){
      // The rim of trees and hills round the pit stands dark in it, ragged against the sky.
      let ahead=normalize(R.xz+1e-5);
      let canopy=textureSampleLevel(ecoMap,edgeSmp,landUV(wp.xz+ahead*13.),1.).z;
      let rim=textureSampleLevel(noiseMap,smp,ahead*.62+wp.xz*.012,1.).xy;
      let crown=textureSampleLevel(noiseMap,smp,ahead*2.71+wp.xz*.047+rim*.14,1.).zw;
      let forest=smoothstep(.04,.53,canopy);
      let edge=.065+.12*rim.x+.058*crown.y+forest*(.13+.43*rim.y);
      let trees=mix(vec3f(.013,.019,.012),vec3f(.040,.044,.024),crown.x*.52+rim.x*.48)*(solar.suncol.xyz*.32+solar.skyamb.xyz*1.14);
      image=mix(image,trees,smoothstep(edge+.07,edge-.08,normalize(R).y)*brew);
    }
    let sheet=mix(c*mix(1.,.55,g.pool)+image*grazing*open,vec3f(.34,.39,.44)*(skyLight(N,open)+solar.suncol.xyz*sun*wrap*.8)+image*grazing*.5,ice*.7);
    c=mix(c,sheet+solar.suncol.xyz*sun*pow(max(0.,dot(still,H)),700.)*3.*(1.-ice)+above*length(ring)*.10,g.pool);
    let litWater=skyLight(still,open)+solar.suncol.xyz*sun*clamp(dot(still,L),0.,1.)*.79;
    c=mix(c,vec3f(.060,.046,.032)*litWater,.57*wash.w);
    c=mix(c,vec3f(.204,.197,.175)*litWater,.76*wash.z);
  }
  if(g.snow>.01){
    // Light scattered inside the pack keeps shaded snow blue and bright.
    c+=g.snow*(above*.1*open+solar.suncol.xyz*sun*pow(max(0.,dot(g.n,H)),24.)*.05);
  }
  if(dist<134.&&cave<.1){
    let street=streetLight(wp,dist);
    let ground=1.-smoothstep(.35,1.4,abs(street.z));
    c=c*(1.-.54*street.x*ground)+vec3f(.064,.032,.011)*smoothstep(.12,.6,solar.phase.x)*street.y*ground;
  }
  if(runoff.x>.001){
    // A thin moving film carries the reflection of the open sky along
    // the fall line. On the flat, the puddle shader above takes over.
    let rim=pow(clamp(1.-dot(V,g.n),0.,1.),2.);
    let light=above*vec3f(.89,.98,1.06)*(.42+.49*rim+.14*runoff.y);
    let sparkle=pow(max(0.,dot(g.n,H)),126.)*.44;
    c=mix(c,light+solar.suncol.xyz*sun*sparkle,runoff.x*(.40+.24*rim)*(1.-g.pool));
  }
  if(dist<108.){c*=trafficContact(wp)*playerContact(wp);}
  return finish(c,wp);
}
@group(1) @binding(15) var bankBed: texture_2d_array<f32>;
@fragment fn fs(v:Out) -> @location(0) vec4f {
  seen=v.seen; skin=normalize(v.fn_);
  let dist=distance(v.wp,frame.eye.xyz);
  var N=v.fn_;
  var eco=vec4f(.2,.2,0.,.86);
  if(v.far==1u){
    // Border patches straddle the detailed survey. Even when lowered
    // below ground their triangles can cut through a deep tunnel. Only
    // draw the skirt at the outermost row, where the two grids meet.
    let inset=min(v.wp.xz-LAND0,LAND0+LAND-v.wp.xz);
    if(min(inset.x,inset.y)>CELL){discard;}
    return ranges(v.wp,v.fn_,dist);
  }
  var eco2=vec4f(smoothstep(1650.,2300.,v.wp.y),.6,.5,0.);
  var worn=0.;
  let uv=landUV(v.wp.xz);
  let dx=dpdx(uv)*frame.grain.y; let dy=dpdy(uv)*frame.grain.y;
  {
    let t=textureSampleGrad(landNormal,edgeSmp,uv,dx,dy).xy*2.-1.;
    N=normalize(vec3f(t.x,sqrt(max(.004,1.-dot(t,t))),t.y));
    eco=textureSampleGrad(ecoMap,edgeSmp,uv,dx,dy);
    eco2=textureSampleGrad(ecoMap2,edgeSmp,uv,dx,dy);
    lane=noRoad();
    if(textureSampleGrad(roadMap,edgeSmp,uv,dx,dy).x>.004){
      lane=roadAt(v.wp.xz,v.wp.y);
      if(lane.bore){discard;}
      // Ease the light down on the last metres of terrain as well as
      // on the deck. Ice, slope and the cut rock above keep their sky.
      if(lane.kind<=5u&&abs(lane.rise)<.55&&lane.off<1.05){
        let station=65536.*f32(lane.way)+lane.s;
        cave=(1.-exposureAt(station))*(1.-smoothstep(.0,1.05,lane.off));
      }
      worn=wornBy(lane,v.wp.xz);
    }
  }
  var g=mountain(v.wp,N,eco,eco2,worn,dist);
  // The disturbed soil is part of the terrain material: no depth offset
  // and no second road surface. A runoff path can leave the soil apron.
  if(frame.bank.w>.5 && dist<82. && (lane.kind>5u || lane.off>.34) && frame.opts.z<.5){
    let p=v.wp.xz;
    let bank=textureSampleLevel(bankBed,edgeSmp,(p-frame.bank.xy)/192.,i32(frame.bank.z),0.);
    if(max(max(bank.x,bank.y),bank.z)>.003){
      let life=(1.-smoothstep(53.,82.,dist))*(1.-g.snow);
      let fleck=textureSampleLevel(noiseMap,smp,p/3.7,1.3).xyz-.5;
      let cover=life*smoothstep(.07,.77,bank.x+.38*fleck.x+.28*(g.h-.5));
      let earth=flat(SOIL,p,dpdx(p),dpdy(p),1.14,.53);
      let litter=flat(select(LEAVES,NEEDLE,v.wp.y>620.),p,dpdx(p),dpdy(p),.85,-.67);
      let shade=dot(earth.c,vec3f(.30,.60,.10));
      let earthTone=shade*vec3f(.56,.48,.362);
      let loam=mix(earthTone,litter.c*vec3f(.55,.54,.455),smoothstep(.19,.66,litter.h+.37*fleck.z));
      let coverMoss=smoothstep(.46,.83,.53+fleck.y+.29*(litter.h-.5)+.23*bank.y);
      let moss=mix(loam,vec3f(.075,.093,.033)*(.85+.73*fleck.x),coverMoss*.82);
      g.c=mix(g.c,moss,cover*.92)*(1.-.54*bank.z*life);
      let rough=mix(earth.n.xy,litter.n.xy,litter.h);
      g.n=normalize(g.n+vec3f(rough.x,0.,rough.y)*cover*.63);
      let rain=weatherAt(p);
      let flow=smoothstep(.13,.88,rain.x*.78+rain.y*.54)*(1.-frostAt(v.wp.y))*life;
      if(flow>.003 && (bank.y>.01 || bank.w>.01)){
        let soak=smoothstep(.0,.49,bank.y)*flow;
        let micro=textureSampleLevel(noiseMap,smp,p/.83,1.5).xy-.5;
        let channel=smoothstep(.49,.90,bank.y+fleck.z*.52+micro.y*.42+(g.h-.5)*.25)*flow;
        let fall=v.wp.y*17.+frame.eye.w*6.9+fleck.x*2.4+micro.x*1.9;
        let ripple=sin(fall)+.52*sin(1.64*fall+fleck.y*2.4);
        runoff=vec2f(channel*(.77+.22*ripple),ripple);
        g.c*=1.-.47*soak;
        g.n=normalize(mix(g.n,N,channel*.76)+channel*.084*ripple*vec3f(1.,0.,.61));
        g.slick=max(g.slick,channel*(.8+.27*ripple));
        g.wet=max(g.wet,soak);
        g.pool=max(g.pool,flow*smoothstep(.13,.72,bank.w)*smoothstep(.93,.998,N.y));
        let edge=pow(1.-abs(dot(g.n,normalize(frame.eye.xyz-v.wp))),3.);
        g.c+=vec3f(.45,.56,.61)*channel*(.038+.33*edge+.03*ripple);
      }
    }
  }
  return shadeLand(v.wp,N,g,eco.w);
}
