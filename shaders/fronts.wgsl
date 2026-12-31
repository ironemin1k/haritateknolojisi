// What stands in a street besides stone and plaster, drawn by rule like the shutters in sites.wgsl: shop windows with the shop behind
// them, fronts of glass and slabs, corrugated sheet, cast concrete, roller doors, cloth, pots and creepers, the arms of a windmill.
const SHOP=16u; const PLATE=17u; const FRONT=18u; const SHEET=19u; const CONCRETE=20u; const ROLLER=21u; const CLOTH=22u; const LEAVES_=23u; const ROTOR=24u; const PLATE2=25u; const PAVE=26u;
struct Skin { c:vec3f, rough:f32, n:vec3f, metal:f32, glow:vec3f, shade:f32 };
fn hash3(p:vec3f) -> vec3f {return fract(sin(vec3f(dot(p,vec3f(127.1,311.7,74.7)),dot(p,vec3f(269.5,183.3,246.1)),dot(p,vec3f(113.5,271.9,124.6))))*43758.55);}
// Construction joints and the glazed, washable lining below the cable tray.
// The two meshes use different unwraps: the vault is continuous in road
// stations, the wall restarts its masonry coordinates at every 80m chunk.
fn tunnelSkin(v:S,N:vec3f,tx:vec3f,ty:vec3f,dist:f32) -> Skin {
  let vault=v.layer==28u;
  let scale=select(2.6,1.,vault&&v.c.x<.71);
  let p=v.uv*scale;
  let px=max(vec2f(.002),fwidth(p));
  let grain=textureSampleGrad(noiseMap,smp,p/3.7,dpdx(p)/3.7,dpdy(p)/3.7);
  let rain=textureSampleGrad(noiseMap,smp,p/vec2f(2.4,16.),dpdx(p)/vec2f(2.4,16.),dpdy(p)/vec2f(2.4,16.));
  let pour=abs(fract(p.x/8.+.5)-.5)*8.;
  let seam=stripe(pour,.038,px.x);
  var tone=vec3f(.285,.28,.26)*(.72+.34*grain.x+.18*rain.z);
  let stain=smoothstep(.47,.66,rain.x*.58+rain.z*.42);
  var rough=.82;
  var gloss=0.;
  var wash=.0;
  if(vault){
    let soot=.42+.58*smoothstep(.34,.96,abs(N.y));
    tone*=soot*(1.-.36*stain)*(.88+.12*grain.y);
    let board=abs(fract(p.y/1.2+.5)-.5)*1.2;
    tone*=1.-.22*stripe(board,.021,px.y);
    wash=.016+.018*grain.x;
  }else{
    let h=p.y-1.7;
    // Petrol blue guide band, limestone-white panels, splash marks along the toe.
    let tile=vec2f(.64,.32);
    let d=abs(fract((p-vec2f(0.,1.87))/tile+.5)-.5)*tile;
    let joint=max(stripe(d.x,.012,px.x),stripe(d.y,.012,px.y));
    let line=smoothstep(1.24,1.26,h)*(1.-smoothstep(1.41,1.43,h));
    let plinth=smoothstep(.31,.36,h);
    tone=mix(vec3f(.11,.125,.123),vec3f(.52,.525,.48),plinth);
    tone=mix(tone,vec3f(.038,.19,.20),line);
    tone*=1.-.51*joint*(1.-smoothstep(23.,64.,dist));
    tone*=.89+.15*grain.x+.07*grain.z;
    tone*=1.-.38*stain*(.35+.65*(1.-smoothstep(.25,1.2,h)));
    rough=.42+.24*joint+.12*stain;
    gloss=.09;
    wash=.042+.015*grain.x;
  }
  tone*=1.-.55*seam;
  let n=normalize(N+(tx*(grain.z-.5)+ty*(grain.y-.5))*.095*(1.-smoothstep(14.,48.,dist)));
  // Bounce from the tunnel lighting; no direct sun or outdoor glow in the bore.
  let fill=tone*wash*(.7+.30*cos(p.x*.449))*cave;
  return Skin(tone,rough,n,gloss,fill,1.);
}

fn curbStone(v:S,N:vec3f,tx:vec3f,ty:vec3f,dist:f32) -> Skin {
  let slab=v.layer==30u;
  let p=v.uv*select(2.6,1.,slab);
  let px=max(fwidth(p),vec2f(.002));
  let noise=textureSampleGrad(noiseMap,smp,p/1.5,dpdx(p)/1.5,dpdy(p)/1.5);
  let w=select(1.6,.95,slab);
  let dx=abs(fract(p.x/w+.5)-.5)*w;
  let dy=abs(fract(p.y/.46+.5)-.5)*.46;
  let joint=max(stripe(dx,.018,px.x),stripe(dy,.013,px.y)*smoothstep(.74,.95,N.y));
  let cell=floor(vec2f(p.x/w,p.y/.46));
  let tint=hash3(vec3f(cell,12.3)).x;
  var c=v.c*vec3f(.32,.31,.275)*(.81+.16*tint+.24*noise.y);
  c*=1.-.54*joint;
  let n=normalize(N+(tx*(noise.x-.5)+ty*(noise.y-.5))*.14*(1.-smoothstep(16.,46.,dist)));
  return Skin(c,.79,n,0.,vec3f(0.),1.);
}

// Tiny enamel door numbers actually anchored to their stone lintels.
// Seven strokes with rounded terminals. Resolve to blue before the glyphs alias.
fn numeral(p:vec2f,n:u32,aa:f32) -> f32 {
  let strokes=array<u32,10>(119u,36u,93u,109u,46u,107u,123u,37u,127u,111u);
  let mask=strokes[min(n,9u)];
  var on=0.;
  for(var i=0u;i<7u;i++){
    if((mask&(1u<<i))==0u){continue;}
    let row=i==0u||i==3u||i==6u;
    let x=select(select(-.245,.245,i==2u||i==5u),0.,row);
    let y=select(select(-.22,.22,i>=4u),f32(i)*.15-.45,row);
    let q=abs(p-vec2f(x,y));
    let d=length(max(vec2f(0.),q-select(vec2f(0.,.18),vec2f(.204,0.),row)));
    on=max(on,1.-smoothstep(.052-aa,.052+aa,d));
  }
  return on;
}
fn houseNumber(v:S)->vec3f{
  let uv=v.uv/vec2f(.18,-.14);
  let number=u32(round(v.c.x*127.5));
  let ax=max(.008,fwidth(uv.x));
  let unit_=select(.5,select(.295,.705,uv.x>.5),number>=10u);
  let id=select(number%10u,number/10u,number>=10u&&uv.x<.5);
  var white=numeral((uv-vec2f(unit_,.5))*vec2f(1.95,1.46),id,ax);
  let rim=min(.5-abs(uv.x-.5),.5-abs(uv.y-.5));
  white=max(white,stripe(rim-.057,.022,ax));
  return mix(vec3f(.017,.059,.149),vec3f(.9,.87,.76),white*(1.-smoothstep(.036,.17,ax)));
}
fn nightNow() -> f32 {return smoothstep(.12,.6,solar.phase.x);}
/** A room behind a pane: where the ray that enters at q (metres) meets its walls. xyz the place, w which: 0 side, 1 floor or ceiling, 2 back. */
fn roomAt(q:vec2f,r:vec3f,lo:vec3f,hi:vec3f) -> vec4f {
  let o=vec3f(q,0.); let dir=select(r,vec3f(1.e-5),abs(r)<vec3f(1.e-5)); let t3=max((lo-o)/dir,(hi-o)/dir); let t=min(t3.x,min(t3.y,t3.z)); return vec4f(o+r*t,select(select(0.,1.,t==t3.y),2.,t==t3.z));
}
// Each marked pane belongs to the shop whose sign hangs above it. Sample
// metres on three interior planes. Keep the seed constant across the glass:
// a floating interpolant in a sine hash gives neighbouring pixels new stock.
fn shopBox(p:vec2f,halfSize:vec2f,aa:f32) -> f32 {
  let d=abs(p)-halfSize;
  return 1.-smoothstep(-aa,aa,max(d.x,d.y));
}
fn windowGoods(at:vec2f,shop:u32,seed:f32,fw:f32) -> vec4f {
  let wine=shop==1u||shop==3u||shop==8u||shop==11u||shop==18u||shop==19u;
  let bread=shop==0u||shop==4u||shop==7u||shop==14u||shop==21u;
  let spacing=select(select(.21,.14,wine),.29,bread);
  let row=floor(at.y/.40);
  let id=floor(at.x/spacing);
  let h=hash3(vec3f(id,row,seed));
  let p=vec2f((fract(at.x/spacing)-.5)*spacing,at.y-row*.40);
  let y=p.y-.026;
  var color=mix(vec3f(.18,.315,.33),vec3f(.68,.45,.17),h.x);
  var shape=0.;
  let e=max(.005,fw*.62);
  if(wine){
    let radius=.037+h.z*.013;
    let top=.185+.06*h.y;
    let shoulder=1.-smoothstep(top-.046,top,y);
    let width=radius*(.31+.69*shoulder);
    shape=shopBox(vec2f(p.x,y-(top+.065)*.5),vec2f(width,(top+.065)*.5),e);
    color=mix(vec3f(.042,.086,.043),vec3f(.125,.041,.026),step(.55,h.x));
    color=mix(color,vec3f(.76,.59,.36),stripe(y-.094,.073,e));
    color+=vec3f(.22,.20,.15)*stripe(p.x+width*.42,.007,e);
  }else if(bread){
    let d=length(vec2f(p.x*.62,y-.055))-.073;
    shape=1.-smoothstep(-e,e,d);
    color=mix(vec3f(.52,.184,.042),vec3f(.95,.59,.19),h.z)*(.75+.25*smoothstep(.01,.1,y));
    color*=1.-.33*stripe(fract(p.x*16.+y*6.)-.5,.14,e*16.);
  }else{
    let size=vec2f(.082,.079+.075*h.x);
    shape=shopBox(p-vec2f(0.,size.y+.028),size,e);
    if(shop==2u){color=mix(vec3f(.37,.65,.57),vec3f(.84,.81,.72),step(.3,h.y));}
    else{color=mix(color,vec3f(.54,.154,.09),step(.69,h.z));}
    color*=.74+.26*stripe(y-size.y,.028,e);
  }
  let shelf=stripe(p.y-.014,.03,e);
  let edge=step(.02,at.y)*step(at.y,2.01);
  return vec4f(mix(color,vec3f(.17,.097,.05),shelf),max(shelf,shape*step(.12,h.y))*edge);
}

fn tradeSkin(v:S,N:vec3f,code:u32,dist:f32) -> Skin {
  let shop=code%32u;
  let door=code>=96u;
  let bank=shop==16u||shop==17u||shop==20u;
  let florist=shop==9u;
  let pharmacy=shop==2u;
  let width=round(v.c.r*127.5)*.04;
  let seed=round(v.c.b*127.5);
  let night=nightNow();
  let D=normalize(v.rel);
  let axis=normalize(vec3f(N.z,0.,-N.x));
  let ray=vec3f(dot(D,axis),D.y,max(.12,-dot(D,N)));
  let u=vec2f(v.uv.x,-v.uv.y);
  let q=u+vec2f(0.,select(.48,0.,door));
  let aa=clamp(max(fwidth(u.x),fwidth(u.y)),.002,.18);
  let detail=1.-smoothstep(.043,.155,aa);
  let panes=max(1.,round(width/1.52));
  let stepX=width/panes;
  let rail=abs(fract(u.x/stepX+.5)-.5)*stepX;
  var frameMask=max(stripe(rail,.045,aa),stripe(q.y-2.12,.05,aa));
  let lower=select(.515,.135,door);
  frameMask=max(frameMask,1.-smoothstep(lower-aa,lower+aa,q.y));
  let trim=select(vec3f(.087,.083,.067),vec3f(.04,.085,.116),bank);
  let warm=select(vec3f(1.,.703,.436),vec3f(.79,.91,1.),bank||pharmacy);
  let room=roomAt(q,ray,vec3f(-.28,-.02,0.),vec3f(width+.28,3.06,4.2));
  let along=select(room.x,room.z,room.w==0.);
  let wall=vec2f(along,room.y);
  let light=pow(.5+.5*cos(along*3.9+seed),3.)*smoothstep(.62,2.65,room.y);
  var c=mix(vec3f(.27,.20,.13),vec3f(.46,.39,.28),light);
  if(bank||pharmacy){c=vec3f(.41,.47,.48)*(.83+.17*light);}
  if(room.w==1.){
    let top=room.y>1.;
    let spot=length(fract(room.xz/1.55+.5)-.5);
    c=select(vec3f(.21,.17,.13),vec3f(.49,.451,.37)+1.8*(1.-smoothstep(.045,.083+aa,spot)),top);
  }else if(bank){
    let panel=vec2f(fract(along/1.32)-.5,room.y-1.63);
    let border=shopBox(panel,vec2f(.314,.43),aa);
    let picture=shopBox(panel,vec2f(.275,.38),aa);
    c=mix(c,vec3f(.08,.115,.14),border);
    c=mix(c,mix(vec3f(.076,.204,.249),vec3f(.60,.73,.78),smoothstep(-.17,.06,panel.y+sin(panel.x*7.)*.08)),picture);
  }else{
    let goods=windowGoods(wall,shop,seed,aa*1.7);
    c=mix(c,goods.rgb,goods.a*detail);
  }
  c*=.46+.45*light;
  if(room.z>1.32){
    let counter=q+ray.xy/ray.z*1.32;
    let top=select(1.04,1.15,bank);
    let wood=select(vec3f(.235,.126,.067),vec3f(.071,.16,.213),bank);
    c=mix(c,wood*(.81+.16*cos(counter.x*21.)),1.-smoothstep(top-aa,top+aa,counter.y));
    c=mix(c,vec3f(.65,.562,.404),stripe(counter.y-top,.067,aa));
    let period=fract(counter.x/1.73);
    if(bank){
      let monitor=shopBox(vec2f(period-.5,counter.y-1.42),vec2f(.144,.164),aa);
      c=mix(c,vec3f(.032,.048,.055),monitor);
    }else{
      let fixture=abs(period-.5);
      let lamp=shopBox(vec2f(fixture,counter.y-2.28),vec2f(.097,.084),aa);
      c=mix(c,vec3f(.09,.078,.051),stripe(fixture,.012,aa)*step(2.28,counter.y));
      c=mix(c,vec3f(1.6,1.08,.47),lamp);
    }
  }
  if(!door&&room.z>.31){
    let front=q+ray.xy/ray.z*.31;
    if(florist){
      let pot=floor(front.x/.41);
      let f=hash3(vec3f(pot,seed,4.));
      let pos=vec2f((fract(front.x/.41)-.5)*.41,front.y-.52);
      let container=shopBox(pos-vec2f(0.,.13),vec2f(.092+.09*pos.y,.13),aa);
      let foliage=length(vec2f(pos.x,(pos.y-.46-f.z*.18)*.61));
      let leaf=(1.-smoothstep(.14,.20+aa,foliage))*step(.212,pos.y);
      let cluster=pos*vec2f(10.3,8.7)+vec2f(1.84,f.z*2.);
      let jitter=hash3(vec3f(floor(cluster),pot+seed));
      let floret=fract(cluster)-.5+(jitter.xy-.5)*.43;
      let radius=.25+.08*cos(5.*atan2(floret.y,floret.x))+.12*jitter.z;
      let petals=(1.-smoothstep(radius-.1,radius+.11+aa*2.,length(floret)))*smoothstep(.29,.53,pos.y);
      let dye=mix(vec3f(.88,.105,.16),vec3f(1.,.74,.35),step(.55,f.x))*(.54+.55*jitter.y);
      c=mix(c,mix(vec3f(.083,.20,.046),dye,petals),leaf);
      c=mix(c,vec3f(.49,.19,.08),container);
    }else if(bank){
      let frosting=stripe(front.y-1.33,.35,aa);
      c=mix(c,vec3f(.39,.54,.58),frosting*.7);
    }else{
      let goods=windowGoods(front-vec2f(0.,.52),shop,seed+6.,aa);
      c=mix(c,goods.rgb,goods.a*detail*(1.-smoothstep(.88,.93,front.y)));
    }
  }
  // Sky reflected above a darker street, without hiding the interior.
  let sky=smoothstep(-.22,.64,reflect(D,N).y);
  let mask=(1.-frameMask)*mix(.80,1.,detail);
  let glass=mix(vec3f(.024,.038,.044),vec3f(.136,.179,.208),sky);
  let bright=mix(vec3f(.22,.186,.145),c,detail);
  let lightColor=warm*bright*(.124+night*select(.74,.51,florist));
  let base=mix(trim,glass+.26*bright,mask);
  return Skin(base,mix(.48,.105,mask),N,.07,lightColor*mask,1.);
}
// Pressed circular grille in the recessed face of a wall-mounted condenser.
fn condenser(v:S) -> vec3f {
  let p=vec2f(v.uv.x-.21,-v.uv.y-.215);
  let aa=max(.002,max(fwidth(p.x),fwidth(p.y)));
  let r=length(p);
  let live=1.-smoothstep(.027,.071,aa);
  let ring=stripe(fract(r/.022+.5)-.5,.20,aa/.022);
  let spoke=max(stripe(p.x,.008,aa),stripe(p.y,.008,aa));
  let frame=max(stripe(r-.192,.019,aa),1.-smoothstep(.031,.042+aa,r));
  let rotor=.035+.039*smoothstep(.24,.63,fract(atan2(p.y,p.x)*.796+r*1.74));
  let steel=mix(rotor,.212,max(max(ring,spoke),frame));
  let center=mix(.117,steel,live);
  return vec3f(.95,.976,1.)*mix(center,.55,smoothstep(.191-aa,.201+aa,r));
}

/** Shop windows. uv: metres from the lower left corner. c.r how lit, c.g what is sold (tenths), c.b its dice. */
fn shopSkin(v:S,N:vec3f,tx:vec3f,ty:vec3f,dist:f32) -> Skin {
  let code=u32(round(v.c.g*127.5));
  if(code>=64u&&code<118u){return tradeSkin(v,N,code,dist);}
  var s:Skin; s.n=N; s.shade=1.; let q=vec2f(v.uv.x,-v.uv.y); let d=normalize(v.rel); let r=vec3f(dot(d,tx),dot(d,-ty)*-1.,max(-dot(d,N),.05));
  let kind=i32(v.c.g*10.+.5); let own=round(v.c.b*127.5)/127.5; let night=nightNow(); let e=max(fwidth(v.uv.x),fwidth(v.uv.y));
  // Mullions every metre and a half, a rail along the foot.
  let bar=max(1.-smoothstep(.022,.022+e,abs(fract(q.x/1.55+.5)-.5)*1.55),1.-smoothstep(.10,.10+e,q.y));
  let hall=select(vec3f(5.5,3.,6.),vec3f(9.,4.4,12.),kind==3);
  let cell=floor(q.x/hall.x); let p=vec2f(q.x-cell*hall.x,q.y); let ray=vec3f(r.x,-r.y,r.z);
  let hit=roomAt(p,ray,vec3f(0.,-.12,0.),vec3f(hall.x,hall.y-.12,hall.z)); let at=hit.xyz; var c=vec3f(.58,.55,.49);
  let wood=vec3f(.24,.15,.085); let far=smoothstep(.018,.05,e);
  if(hit.w==1.){c=select(vec3f(.62,.61,.58),mix(vec3f(.30,.27,.23),vec3f(.42,.38,.32),step(.5,fract(at.x*1.6)+step(.5,fract(at.z*1.6))-floor(fract(at.x*1.6)+step(.5,fract(at.z*1.6))))),at.y<.5); if(kind==3&&at.y<.5){c=vec3f(.50,.51,.52);}}
  else{
    // Shelves full of goods, each thing its own colour and height.
    let run=select(at.x,at.z,hit.w==0.); let row=at.y/.42; let shelf=fract(row); let i=vec2f(floor(run/select(.16,.30,kind==1)),floor(row)); let h=hash3(vec3f(i,own*7.+f32(kind)+cell));
    var goods=mix(vec3f(.62,.16,.10),mix(vec3f(.75,.58,.18),vec3f(.16,.34,.46),step(.66,h.x)),step(.33,h.x))*(.6+.8*h.y);
    if(kind==0){goods=mix(vec3f(.52,.31,.13),vec3f(.70,.47,.22),h.x)*(.7+.5*h.y);}             // bread
    if(kind==2){goods=mix(vec3f(.10,.18,.08),vec3f(.38,.10,.08),step(.5,h.x))*(.5+.7*h.y);}    // bottles
    if(kind==4){goods=vec3f(.78,.80,.78)*(.6+.5*h.y)*mix(vec3f(1.),vec3f(.55,.85,.62),step(.6,h.x));} // the chemist's boxes
    let there=step(.06,shelf)*step(shelf,.35+.5*h.z)*step(at.y,2.25)*step(.35,at.y); let flat_=mix(c*.95,mix(vec3f(.46,.36,.27),vec3f(.40,.42,.42),step(.5,own))*(.75+.5*h.x),.55);
    if(kind!=3){c=mix(mix(mix(c,wood,step(shelf,.06)*step(at.y,2.3)),goods,there),flat_,far);}
    else{c=mix(vec3f(.70,.71,.72),vec3f(.10,.12,.15),step(abs(at.y-2.6),.55)*step(hit.w,2.)*step(1.5,hit.w));}
  }
  // A table of goods right behind the glass, or the tables of a café.
  let z1=select(.75,2.1,kind==2||kind==3); let t1=z1/ray.z; let a1=vec3f(p,0.)+ray*t1; let g=hash3(vec3f(floor(a1.x/.55),own*31.,cell+3.));
  if(kind!=3&&a1.y<.55+.5*g.x&&a1.y>0.&&abs(fract(a1.x/.55)-.5)<.36+.1*g.y&&t1<length(at-vec3f(p,0.))/length(ray)){c=mix(mix(vec3f(.56,.20,.13),vec3f(.24,.38,.44),step(.5,g.z)),vec3f(.72,.60,.38),step(.7,g.y))*(.5+.6*smoothstep(0.,.8,a1.y));}
  let lamps=.5+.5*cos(at.x*2.8)*cos(at.z*2.4); let fall=1./(1.+.05*dot(at-vec3f(hall.x*.5,2.6,2.),at-vec3f(hall.x*.5,2.6,2.)));
  let day=.34+.42*exp(-at.z*.45); s.c=mix(c*day,vec3f(.09,.10,.11),bar); s.rough=mix(.04,.5,bar);
  s.glow=c*mix(vec3f(1.,.80,.55),vec3f(.95,.98,1.),step(.5,fract(own*5.)))*(.35+.9*lamps*fall)*v.c.r*(1.-bar)*mix(.55,1.25,night);
  return s;
}
/** Hotels, clinics, offices: slabs and glass, floor by floor. uv metres. c tint of the slab, its blue below a half: more glass. */
fn frontSkin(v:S,N:vec3f,tx:vec3f,ty:vec3f,grime:vec3f) -> Skin {
  var s:Skin; s.n=N; s.shade=1.; let q=vec2f(v.uv.x,-v.uv.y); let d=normalize(v.rel); let r=vec3f(dot(d,tx),dot(d,ty)*-1.,max(-dot(d,N),.05)); let e=max(fwidth(v.uv.x),fwidth(v.uv.y));
  let cell=floor(q/vec2f(3.,3.)); let p=q-cell*vec2f(3.,3.); let h=hash3(vec3f(cell,dot(floor(v.wp.xz/60.),vec2f(1.,7.)))); let night=nightNow();
  let glass=smoothstep(.55-e,.55,p.y)*smoothstep(2.72,2.72-e,p.y)*smoothstep(.12-e,.12,p.x)*smoothstep(2.88,2.88-e,p.x);
  let frame_=max(1.-smoothstep(.03,.03+e,abs(p.x-1.5)),1.-smoothstep(.03,.03+e,abs(p.y-1.02)))*glass;
  let ray=vec3f(r.x,r.y,r.z); let hit=roomAt(p,ray,vec3f(0.,0.,0.),vec3f(3.,2.8,4.5)); let at=hit.xyz;
  var wall=mix(vec3f(.56,.52,.45),vec3f(.44,.49,.50),step(.5,h.x)); if(hit.w==1.){wall=select(vec3f(.62),vec3f(.24,.17,.11),at.y<1.);} else if(hit.w==2.){wall=mix(wall,vec3f(.20,.13,.09),step(at.y,.95)*step(.5,at.x)*step(at.x,2.5)); wall=mix(wall,vec3f(.74,.72,.66),step(at.y,.62)*step(.55,at.x)*step(at.x,2.4)*step(.42,at.y));}
  let curtain=step(abs(p.x-1.5),1.5)*step(.18+.9*h.y*h.y,abs(p.x-1.5))*step(.35,h.z)*step(p.y,2.70); wall=mix(wall*(.12+.5*exp(-at.z*.7)),vec3f(.40,.38,.34)*(.8+.2*sin(p.x*40.)),curtain*.9);
  let slab=v.c*.62*(.90+.2*grime.x)*mix(1.,.80,smoothstep(.45,.0,p.y)*(.4+.6*grime.y));
  s.c=mix(slab,mix(wall*.55,vec3f(.10,.11,.12),frame_),glass); s.rough=mix(.82,mix(.05,.5,frame_),glass);
  let on=step(.52,h.x)*night; s.glow=mix(vec3f(1.,.68,.38),vec3f(.86,.92,1.),step(.8,h.y))*(.18+.9*exp(-.35*at.z))*on*glass*(1.-frame_)*mix(1.,.55,curtain); return s;
}
fn sheetSkin(v:S,N:vec3f,tx:vec3f,ty:vec3f,grime:vec3f,dist:f32) -> Skin {
  var s:Skin; s.shade=1.; s.glow=vec3f(0.); let x=v.uv.x/.25; let w=fwidth(x); let k=1.-smoothstep(.18,.65,w); let f=fract(x);
  // A trapezoid: broad crest, steep flank, narrow trough.
  let width=max(.031,w*.55);
  let slope=(smoothstep(.13-width,.13+width,f)-smoothstep(.27-width,.27+width,f))
           -(smoothstep(.63-width,.63+width,f)-smoothstep(.77-width,.77+width,f));
  let low=smoothstep(.12,.28,f)*(1.-smoothstep(.62,.78,f));
  let runUV=vec2f(v.uv.x/1.9+v.wp.x*.01,v.uv.y/17.);
  s.n=normalize(N+tx*slope*.83*k);
  let run=textureSampleGrad(noiseMap,smp,runUV,dpdx(runUV),dpdy(runUV));
  let rust=smoothstep(.60,.76,run.x*.7+grime.y*.35);
  s.c=v.c*.52*(.86+.22*grime.x)*mix(.86,mix(1.,.72,low),k);
  s.c=mix(s.c,vec3f(.23,.105,.045)*(.6+.8*run.y),rust*.62);
  let seam=railStripe((fract(v.uv.y/3.1)-.5)*3.1,.014,max(fwidth(v.uv.y),.006));
  s.c*=1.-.35*seam;
  s.rough=mix(.42+.16*(1.-k),.85,rust); s.metal=.35*(1.-rust); return s;
}
/** Concrete from the boards it was cast between: lifts, joints, the holes of the anchors, lime and soot that the rain draws down. */
fn concreteSkin(v:S,N:vec3f,tx:vec3f,ty:vec3f) -> Skin {
  var s:Skin; s.shade=1.; s.glow=vec3f(0.); let along=normalize(vec3f(N.z,0.,-N.x)+1e-6); let p=select(vec2f(dot(v.wp,along),v.wp.y),v.wp.xz,abs(N.y)>.8); let e=length(vec2f(fwidth(p.x),fwidth(p.y)));
  let a=textureSampleLevel(noiseMap,smp,p/11.3,0.); let b=textureSampleLevel(noiseMap,smp,p/2.7+.3,log2(max(1.,e*95.))); let c=textureSampleLevel(noiseMap,smp,p/.47,log2(max(1.,e*540.))); let run=textureSampleLevel(noiseMap,smp,vec2f(p.x/2.1,p.y/31.),0.);
  let lift=vec2f(2.4,1.25); let i=floor(p/lift); let q=p-i*lift; let h=hash3(vec3f(i,3.)); let near=1.-smoothstep(.02,.08,e);
  let joint=max(1.-smoothstep(.008,.02+e,min(q.x,lift.x-q.x)),1.-smoothstep(.008,.02+e,min(q.y,lift.y-q.y)))*near; let hole=1.-smoothstep(.022,.034,length(abs(q-lift*.5)-vec2f(.60,.28)));
  let board=textureSampleLevel(noiseMap,smp,vec2f(p.x*.12,floor(p.y/.14)*.37),1.).y;
  s.c=v.c*vec3f(.335,.330,.315)*(.80+.34*a.y)*(.92+.16*b.x)*(.94+.12*c.x)*(.95+.10*h.x)*mix(1.,.93+.14*board,near);
  let up=1.-abs(N.y); s.c*=1.-.42*smoothstep(.50,.78,run.x)*(.35+.65*a.z)*up; s.c=mix(s.c,vec3f(.52,.51,.48),.42*smoothstep(.62,.80,run.y)*up); s.c*=1.-.45*joint-.55*hole*near;
  s.n=normalize(N+(along*(b.y-.5)+vec3f(0.,b.z-.5,0.))*.22+(along*(c.y-.5)+vec3f(0.,c.z-.5,0.))*.20*near); s.rough=.88; return s;
}
fn rollerSkin(v:S,N:vec3f,tx:vec3f,ty:vec3f,grime:vec3f) -> Skin {
  var s:Skin; s.shade=1.; s.glow=vec3f(0.); let y=v.uv.y/.085; let k=1.-smoothstep(.3,.8,fwidth(y)); let f=fract(y); s.n=normalize(N+ty*(f-.5)*1.1*k); s.c=v.c*.5*mix(1.,smoothstep(.0,.16,f)*.5+.55,k)*(.82+.3*grime.x); s.c=mix(s.c,vec3f(.20,.10,.05),.5*smoothstep(.62,.8,grime.y)); s.rough=.5; s.metal=.3; return s;
}
fn clothSkin(v:S,N:vec3f) -> Skin {
  var s:Skin; s.shade=1.; s.n=N; s.glow=vec3f(0.); let w=fwidth(v.uv.x); let band=smoothstep(.5-w*2.,.5+w*2.,abs(fract(v.uv.x/.52)-.5)*2.); let wide=step(v.uv.y,9.);     // stripes on awnings; plain where v is beyond nine
  s.c=mix(v.c*.52,vec3f(.70,.68,.62),band*wide); s.rough=.95; return s;
}
/** The arms turn in the vertex step: p is the hub, n the axis, uv how far out and how far aside, ten metres more for each arm. */
fn rotorAt(p:vec3f,n:vec3f,t:vec2f) -> vec3f {
  let arm=floor(t.y/10.+.5); let aside=t.y-arm*10.; let a=arm*2.0944+frame.eye.w*(1.05+.25*sin(p.x))+p.x*.7+p.z*.3; let side=normalize(cross(n,vec3f(0.,1.,0.))); let out=vec3f(0.,1.,0.)*cos(a)+side*sin(a); let across=side*cos(a)-vec3f(0.,1.,0.)*sin(a);
  return p+out*t.x+across*aside+n*(.9*aside*.2+t.x*t.x*.0006);
}
