// Shared multi-scale terrain sampling, Dinaric macro-geology, volumetric
// distant tree-crown domes, continuous polje agriculture and outer ranges.
struct Sample { c:vec3f, h:f32, n:vec3f };   // n: tangent x, y and strength up
fn flat(layer:i32,p:vec2f,dx:vec2f,dy:vec2f,scale:f32,turn:f32) -> Sample {
  let s=1./(SPAN[layer]*scale);
  let cs=vec2f(cos(turn),sin(turn));
  let r=mat2x2f(cs.x,cs.y,-cs.y,cs.x);
  let uv=r*p*s; let du=r*dx*s; let dv=r*dy*s;
  let t=textureSampleGrad(groundMap,smp,uv,layer,du,dv);
  let m=unpackNormal(textureSampleGrad(groundNormal,smp,uv,layer,du,dv).xy);
  let q=transpose(r)*vec2f(m.x,-m.y);
  return Sample(t.rgb,t.a,vec3f(q,m.z));
}
fn blendTwo(a:Sample,b:Sample,k:f32) -> Sample {
  let s=smoothstep(-.18,.18,k*1.36-.68+(b.h-a.h)*.42);
  return Sample(mix(a.c,b.c,s),mix(a.h,b.h,s),mix(a.n,b.n,s));
}
// One world-locked selector per scale. The same offsets and weight also steer
// the ray through the crushed stone in dig(). Interpolate across only 36% of
// a cell, so either endpoint can skip a complete colour/height + normal pair.
fn scanChoice(p:vec2f,width:f32) -> f32 {
  let n=textureSampleLevel(noiseMap,smp,p/(width*13.37),3.);
  return (n.x+n.z)*10.;
}
fn scanOffset(i:f32) -> vec2f {
  return fract(vec2f(.75487767,.5698403)*i*(i+3.));
}
fn scanWeight(pick:f32) -> f32 {
  return smoothstep(.32,.68,fract(pick));
}
fn scatter(layer:i32,p:vec2f,dx:vec2f,dy:vec2f,scale:f32,turn:f32,pick:f32) -> Sample {
  let width=SPAN[layer]*scale;
  let i=floor(pick); let k=scanWeight(pick);
  let first=select(i,i+1.,k==1.);
  let a=flat(layer,p+scanOffset(first)*width,dx,dy,scale,turn);
  if(k==0.||k==1.){return a;}
  let b=flat(layer,p+scanOffset(i+1.)*width,dx,dy,scale,turn);
  // Let raised stones win the overlap, with zero bias at both endpoints.
  // On the track the weight must match the height used by the parallax ray.
  let s=select(k+.95*(b.h-a.h)*k*(1.-k),k,layer==TRACK);
  return Sample(mix(a.c,b.c,s),mix(a.h,b.h,s),mix(a.n,b.n,s));
}
fn ground(layer:i32,p:vec2f,dx:vec2f,dy:vec2f,dist:f32,mask:f32) -> Sample {
  let width=SPAN[layer];
  // Projected short axis in scan periods per pixel. A grazing view may
  // still resolve fine grains across the slope even with a very long axis.
  let area=abs(dx.x*dy.y-dx.y*dy.x);
  let footprint=area/(width*max(1e-6,max(length(dx),length(dy))));
  let fade=smoothstep(.12,.34,footprint);
  let k=mix(smoothstep(24.,90.,dist)*(.42+.26*mask),1.,fade);
  var fine:Sample;
  if(k<1.){
    fine=scatter(layer,p,dx,dy,1.,0.,scanChoice(p,width));
    if(k==0.){return fine;}
  }
  let broad=scatter(layer,p+37.,dx,dy,5.3,1.1,scanChoice(p+37.,width*5.3));
  if(k>=1.){return broad;}
  return Sample(mix(fine.c,broad.c,k),mix(fine.h,broad.h,k),mix(fine.n,broad.n,k));
}
// Reuse the existing 31 m soil and 247 m geological noise fields. Each
// material keeps a common phase across the survey boundary.
fn redSoil(p:vec2f,dx:vec2f,dy:vec2f,n3:vec4f) -> Sample {
  return scatter(SOIL,p,dx,dy,1.6,.5,(n3.x+n3.y)*6.);
}
fn outcrop(p:vec2f,dx:vec2f,dy:vec2f,n2:vec4f) -> Sample {
  return scatter(CRAG,p,dx,dy,1.,.4,(n2.y+n2.z)*5.);
}
fn rows(x:f32,period:f32,share:f32,fw:f32) -> f32 {
  let d=abs(fract(x/period)-.5)*period; let w=share*period*.5; let e=max(fw*.6,period*.06);
  return mix(1.-smoothstep(w-e,w+e,d),share,smoothstep(period*.22,period*.6,fw));
}

// Analytical 2-octave cellular tree-crown domes so mid/far forests and outer
// wooded hills catch directional sunlight like real 3D Mediterranean canopies.
struct CanopyOut { c:vec3f, bump:vec2f, ao:f32 };
fn crownOctave(p:vec2f,span:f32) -> vec4f {
  let q=p/span;
  let c=floor(q); let f=q-c;
  var best=9.; var second=9.; var vec=vec2f(0.); var id=0.;
  for(var y=-1;y<=1;y++){
    for(var x=-1;x<=1;x++){
      let cell=c+vec2f(f32(x),f32(y));
      var h=fract(cell.xyx*vec3f(.1031,.1030,.0973));
      h+=dot(h,h.yzx+33.33);
      let rnd=fract((h.xxy+h.yzz)*h.zyx);
      let d=vec2f(f32(x),f32(y))+.16+.68*rnd.xy-f;
      let d2=dot(d,d);
      if(d2<best){second=best; best=d2; vec=d; id=rnd.z;}
      else if(d2<second){second=d2;}
    }
  }
  let r=sqrt(best);
  let dome=clamp(1.-r*1.45,0.,1.);
  let h=sqrt(max(0.,dome*(2.-dome)));
  let slope=-vec/max(r,.08)*smoothstep(0.,.65,dome)*1.15;
  let gap=smoothstep(.02,.26,sqrt(second)-r);
  return vec4f(slope,h*gap,id);
}
fn canopyDomes(p:vec2f,y:f32,dx:vec2f,dy:vec2f,conifer:f32,n2:vec4f,n3:vec4f) -> CanopyOut {
  let px=max(length(dx),length(dy));
  let fineW=1.-smoothstep(2.4,9.5,px);
  let broadW=1.-smoothstep(7.5,28.,px);
  var dome1=vec4f(0.,0.,.62,.5);
  var dome2=vec4f(0.,0.,.62,.5);
  if(fineW>.01){dome1=crownOctave(p,8.6);}
  if(broadW>.01){dome2=crownOctave(vec2f(p.x*.82-p.y*.57,p.x*.57+p.y*.82)+19.3,20.5);}
  let h=mix(.64,dome1.z*.62+dome2.z*.38,max(fineW,broadW*.75));
  let bump=(dome1.xy*fineW*.52+dome2.xy*broadW*.34);
  let jitter=mix(.5,dome1.w,fineW)*.65+mix(.5,dome2.w,broadW)*.35;
  var broad=mix(vec3f(.041,.058,.023),vec3f(.062,.074,.031),jitter);
  let maquis=1.-smoothstep(180.,540.,y);
  broad=mix(broad,vec3f(.052,.065,.034),maquis*.45);
  broad=mix(broad,mix(vec3f(.105,.054,.018),vec3f(.145,.088,.024),jitter),frame.season.y*.82*(1.-maquis*.55));
  broad=mix(broad,vec3f(.054,.045,.037),frame.season.z*.78*(1.-maquis*.65));
  let pine=mix(vec3f(.021,.036,.019),vec3f(.035,.049,.024),jitter);
  var col=mix(broad,pine,conifer)*(.76+.46*n2.z)*(.88+.24*n3.y);
  col*=mix(.54,1.18,h);
  let ao=mix(.46,.98,h);
  return CanopyOut(col,bump,ao);
}

// Multi-scale Dinaric karst macro-stratification, dipping beds, talus fans and
// subalpine klekovina ledges so distant massifs never read as grey plastic.
struct MacroKarst { c:vec3f, bump:vec2f, ao:f32 };
fn dinaricMacro(wp:vec3f,slope:f32,drain:f32,dolomite:f32,lush:f32,dx:vec3f,dy:vec3f,n1:vec4f,n2:vec4f,n3:vec4f) -> MacroKarst {
  let p=wp.xz;
  let fold=42.*(n1.y-.5)+14.*(n2.x-.5);
  let dip1=wp.y+.17*p.x-.12*p.y+fold;
  let dip2=wp.y-.11*p.x+.19*p.y+fold*.72;
  let g1=vec2f(dot(dx,vec3f(.17,1.,-.12))/92.,dot(dx.xz,vec2f(.64,.77))/420.);
  let g1y=vec2f(dot(dy,vec3f(.17,1.,-.12))/92.,dot(dy.xz,vec2f(.64,.77))/420.);
  let b1=textureSampleGrad(noiseMap,smp,vec2f(dip1/92.,dot(p,vec2f(.64,.77))/420.),g1,g1y);
  let g2=vec2f(dot(dx,vec3f(-.11,1.,.19))/235.,dot(dx.xz,vec2f(-.75,.66))/960.);
  let g2y=vec2f(dot(dy,vec3f(-.11,1.,.19))/235.,dot(dy.xz,vec2f(-.75,.66))/960.);
  let b2=textureSampleGrad(noiseMap,smp,vec2f(dip2/235.,dot(p,vec2f(-.75,.66))/960.),g2,g2y);

  let bench1=fract(dip1/34.+.45*b1.x);
  let bench2=fract(dip2/86.+.38*b2.y);
  let px=clamp(max(length(dx),length(dy)),.2,64.);
  let sharp1=1.-smoothstep(6.,28.,px);
  let sharp2=1.-smoothstep(18.,72.,px);
  // Close the shadow across the wrap of each bed, including its upper lip.
  let crease1=(1.-smoothstep(.0,.14,min(bench1,(1.-bench1)*3.)))*sharp1;
  let brow1=smoothstep(.64,.92,bench1)*(1.-smoothstep(.92,1.,bench1))*sharp1;
  let crease2=(1.-smoothstep(.0,.13,min(bench2,(1.-bench2)*3.)))*sharp2;
  let brow2=smoothstep(.60,.90,bench2)*(1.-smoothstep(.90,1.,bench2))*sharp2;

  let baseTone=rockToneAt(wp,dolomite,n1.x-.5,n2.x-.5);
  let warmLimestone=baseTone*vec3f(1.06,1.02,.94);
  let coolJoint=baseTone*vec3f(.68,.72,.78);
  var col=mix(coolJoint,warmLimestone,smoothstep(.24,.74,b1.y*.52+b2.x*.48));
  col*=1.+.16*(brow1*.7+brow2)-.29*max(crease1*.75,crease2);

  // Scree and talus aprons pouring out of drainage chutes onto mid-slopes.
  let talusSlope=smoothstep(.26,.46,slope)*(1.-smoothstep(.88,1.32,slope));
  let chute=smoothstep(.22,.68,drain+.24*(n2.z-.5))*talusSlope;
  var rubble=vec2f(0.);
  if(chute>0.){
    let fall=vec2f(.31,-.27);
    let talusScan=flat(CRAG,p+fall*wp.y,dx.xz+fall*dx.y,dy.xz+fall*dy.y,2.4,.35);
    let talusCol=mix(warmLimestone*.96,talusScan.c*STONE*1.14,.55)*(.88+.24*n3.x);
    col=mix(col,talusCol,chute*.72);
    rubble=talusScan.n.xy*chute*.35;
  }

  // Subalpine klekovina (dwarf pine) and golden karst grass on sheltered ledges.
  let benchFlat=(1.-smoothstep(.42,.92,slope))+.34*(brow1+brow2);
  let dwarfBelt=smoothstep(680.,1020.,wp.y)*(1.-smoothstep(1440.,1680.,wp.y));
  let klekovina=clamp(benchFlat*dwarfBelt*smoothstep(.40,.66,n2.w*.55+n3.y*.45+.16*lush),0.,1.)*(1.-chute*.7);
  let dryGrass=clamp(benchFlat*(1.-smoothstep(1250.,1580.,wp.y))*smoothstep(.44,.70,b1.z*.5+n2.y*.5),0.,1.)*(1.-klekovina);
  col=mix(col,mix(vec3f(.165,.148,.072),vec3f(.118,.126,.054),n2.x),dryGrass*.56);
  col=mix(col,mix(vec3f(.025,.042,.020),vec3f(.044,.058,.027),n3.z),klekovina*.78);

  let strataTilt=(brow1-crease1*1.3)*.24+(brow2-crease2*1.2)*.31;
  let bump=vec2f(.17,-.12)*strataTilt+rubble;
  let ao=clamp(1.-.26*max(crease1*.7,crease2)-.18*drain*smoothstep(.7,1.4,slope),0.38,1.);
  return MacroKarst(col,bump,ao);
}

fn parcelHash(i:i32,j:i32) -> vec3f {
  var a=bitcast<u32>(i)*1597334677u+bitcast<u32>(j)*3812015801u;
  a=(a^(a>>16u))*2246822519u;
  var b=(a^0x9e3779b9u)*3266489917u;
  b=(b^(b>>15u))*668265263u;
  var c=(b^0x85ebca6bu)*2246822519u;
  c=c^(c>>16u);
  return vec3f(f32(a>>8u),f32(b>>8u),f32(c>>8u))/16777216.;
}

// Continuous karst-polje parcel lookup that extends seamlessly across the
// playable survey boundary wherever an agricultural valley meets the rim.
fn poljeCropAt(p:vec2f,wpY:f32,slope:f32) -> Crop {
  let u=dot(p,FIELD); let v=dot(p,vec2f(-FIELD.y,FIELD.x));
  let j=i32(floor(v/34.)); let long=84.+12.*f32(((j*7)%6+6)%6); let off=f32(((j*37)%91+91)%91);
  let i=floor((u+off)/long); let cu=(i+.5)*long-off; let cv=(f32(j)+.5)*34.;
  let edge=min(17.-abs(v-cv),long*.5-abs(u-cu));
  let middle=FIELD*cu+vec2f(-FIELD.y,FIELD.x)*cv;
  let q=vec2i(floor((middle-LAND0)/4.));
  if(all(q>=vec2i(0))&&q.x<5120&&q.y<4096){
    let code=i32(round(textureLoad(dressMap,q,0).y*8.));
    return Crop(code,u,v,edge);
  }
  if(wpY<2.||wpY>920.||slope>.36){return Crop(0,u,v,edge);}
  let rimUV=clamp((middle-LAND0+2.)/LAND,vec2f(.0015),vec2f(.9985));
  let rimLocal=textureSampleLevel(dressMap,edgeSmp,rimUV,2.).y;
  let rimBroad=max(textureSampleLevel(dressMap,edgeSmp,rimUV,4.).y,textureSampleLevel(dressMap,edgeSmp,rimUV,6.).y*.92);
  if(rimBroad<.016){return Crop(0,u,v,edge);}
  let outVec=max(max(LAND0-middle,middle-(LAND0+LAND)),vec2f(0.));
  let outDist=length(outVec);
  let n1=textureSampleLevel(noiseMap,smp,middle/1650.,0.);
  let n2=textureSampleLevel(noiseMap,smp,middle/460.,0.);
  let nearRim=1.-smoothstep(60.,620.,outDist);
  let rimGate=mix(smoothstep(.016,.085,rimBroad),smoothstep(.035,.135,rimLocal),nearRim*.82);
  let cluster=smoothstep(.31,.67,n1.z*.48+n2.x*.52);
  let reach=2600.+2900.*n1.x+850.*(n2.y-.5);
  let basin=rimGate*mix(cluster,1.,nearRim*.65)*(1.-smoothstep(reach*.55,reach,outDist))*smoothstep(.34,.18,slope);
  let h=parcelHash(i32(i),j);
  if(basin<=.16 || h.x>basin*(.68+.26*n2.z)){return Crop(0,u,v,edge);}
  // Match Sinjsko / Livanjsko / Imotsko polje crop shares across elevations.
  var code=6;
  if(h.y<.30){code=1;}
  else if(h.y<.46){code=2;}
  else if(h.y<.66){code=3;}
  else if(h.y<.75 && wpY<430.){code=4;}
  return Crop(code,u,v,edge);
}

// Worked land with 3D furrow/canopy normals, natural soil-moisture swales,
// orchard crown dots, greenhouse glints and raised hedgerow/suhozid borders.
fn field(c:Crop,p:vec2f,dx:vec2f,dy:vec2f,dist:f32,n2:vec4f,n3:vec4f) -> Sample {
  let side=vec2f(-FIELD.y,FIELD.x);
  let fv=abs(dot(dx,side))+abs(dot(dy,side));
  let fu=abs(dot(dx,FIELD))+abs(dot(dy,FIELD));
  let fw=max(.02,max(fu,fv));
  var soil=redSoil(p,dx,dy,n3);
  let j=i32(floor(c.v/34.));
  let len=84.+12.*f32(((j*7)%6+6)%6);
  let i=i32(floor((c.u+f32(((j*37)%91+91)%91))/len));
  let ph=parcelHash(i,j);
  let parcel=ph.x;
  let far=smoothstep(85.,520.,dist);
  let season=textureSampleGrad(noiseMap,smp,vec2f(c.u,c.v)/vec2f(61.,14.5),
              vec2f(dot(dx,FIELD)/61.,dot(dx,side)/14.5),vec2f(dot(dy,FIELD)/61.,dot(dy,side)/14.5));
  let moisture=textureSampleLevel(noiseMap,smp,p/320.,0.).y;
  let vigour=.50*season.z+.26*n3.x+.24*moisture;
  let headland=1.-smoothstep(1.1,4.4+.8*season.y,c.edge);
  let shade=(.83+.32*n2.z)*mix(1.,.74+.38*vigour+.11*parcel,far)*(1.-.095*headland);

  let rim=min(p-LAND0,LAND0+LAND-p);
  let interior=smoothstep(0.,52.,min(rim.x,rim.y));
  let farm=textureSampleGrad(pastureMap,edgeSmp,pastureUV(p),1,dx/LAND,dy/LAND).xy;
  let water=mix(moisture,farm.y,interior);
  let stage=mix(.23+.67*ph.y,farm.x,interior);
  let swale=smoothstep(.22,.88,water+.26*(season.x-.5)+.17*(n2.z-.5));
  let terra=mix(vec3f(.211,.140,.077),vec3f(.117,.082,.047),.29*moisture+.71*swale);
  soil.c=mix(soil.c*EARTH,terra,.74)*(.83+.29*n3.y)*mix(1.,shade*(.84+.26*season.y),far);

  let spring=frame.season.x; let autumn=frame.season.y; let winter=frame.season.w;
  var outSample=soil;

  if(c.code==1||c.code==6){
    // The same crop can be ripe in high ground and still green in the
    // swales. Stubble follows the cut, not a second coat of field paint.
    let cereal=smoothstep(.39,.76,stage+.065*(season.x-.5));
    let cut=smoothstep(.78,.89,stage)*(1.-spring);
    let hay=rows(c.v+ph.y*7.,7.6+ph.z*3.,.48,fv)-.48;
    let low=mix(vec3f(.122,.151,.047),vec3f(.047,.091,.025),swale);
    var grass=sward(low*(1.+.135*hay),260.);
    grass=mix(grass,vec3f(.186,.157,.079),smoothstep(.21,.55,stage)*.66*(1.-swale));
    var grain=mix(vec3f(.267,.218,.093),vec3f(.315,.243,.113),season.z);
    grain=mix(grain,vec3f(.145,.171,.056),swale*.79);
    grain=mix(grain,vec3f(.207,.166,.084)*(1.+hay*.21),cut);
    grain=mix(grain,vec3f(.086,.145,.037),clamp(spring*1.1+winter*.45,0.,1.));
    grain=mix(grain,vec3f(.203,.162,.082),autumn*.79);
    let width=abs(abs(fract(c.v/17.)-.5)*17.-.85);
    let tram=(1.-smoothstep(.15,.23+fv*.50,width))*min(1.,.45/max(.02,fv))*(1.-smoothstep(1.8,4.,fv));
    let r=mix(1.,rows(c.v,.22,.58,fv)*.42+.72,smoothstep(32.,7.,dist));
    let sway=sin(c.u*.24+c.v*.41-solar.wind.z*1.7)*.11*(1.-smoothstep(45.,220.,dist))*(1.-cut);
    let grad=soil.n.xy*.27+side*(sway+hay*.11)+FIELD*(season.x-.5)*.13;
    let crop=mix(grass,grain*r,cereal)*shade*(.83+.21*n3.x+.14*season.y);
    outSample=Sample(mix(crop,soil.c,tram*.45*cereal),.55,normalize(vec3f(grad,1.)));
  } else if(c.code==2){
    let k=smoothstep(.44,.10,fv); let a=c.v/.62*6.2832;
    let furrowN=vec3f(soil.n.xy*.75+side*cos(a)*.56*k,soil.n.z);
    let pair=rows(c.v+parcel*.26,4.96,.16,fv);
    var loam=soil.c*(.86+.24*sin(a)*k)*(1.-.13*pair*far);
    // Grassy/weedy fallow strips on headlands and older ploughed beds.
    let weeds=smoothstep(.56,.84,season.z*.6+moisture*.4)*(.28+.45*headland);
    loam=mix(loam,vec3f(.138,.158,.058)*shade,weeds);
    // All greenhouse roofs belong to sites and cast actual shadows.
    outSample=Sample(loam,soil.h,furrowN);
  } else if(c.code==3){
    let grass=mix(vec3f(.165,.158,.068),vec3f(.10,.155,.042),clamp(spring+.3,0.,1.))*shade;
    let vine=rows(c.v+1.3,2.6,.38,fv);
    let leaf=mix(mix(vec3f(.058,.104,.028),vec3f(.24,.098,.032),autumn),vec3f(.115,.088,.060),winter);
    let mid=rows(c.v,2.6,.34,fv);
    let rowSlope=sin((c.v+1.3)/2.6*6.2832)*smoothstep(1.6,.35,fv)*.34;
    let shadowRow=1.-.22*rows(c.v+1.3-.48*dot(solar.sun.xz,side),2.6,.36,fv)*(1.-vine);
    let vCol=mix(mix(soil.c,grass,mid*.82)*shadowRow,leaf*shade,vine*smoothstep(75.,280.,dist)*.94);
    outSample=Sample(vCol,.56,normalize(vec3f(soil.n.xy*.5+side*rowSlope,1.)));
  } else if(c.code==4){
    // Olive grove: silvery-green tree crowns on a 6.6 m orchard grid with sun shadows.
    let dryFloor=mix(vec3f(.225,.192,.102)*shade,soil.c,smoothstep(.40,.62,n3.z*.6+n2.x*.4)*.68);
    let sp=vec2f(7.4,6.8);
    let cell=floor(vec2f(c.u,c.v)/sp);
    let oh=parcelHash(i32(cell.x),i32(cell.y)).y;
    let jitter=(fract(vec2f(oh*13.7,oh*29.3))-.5)*.79;
    let local=(fract(vec2f(c.u,c.v)/sp)-.5)*sp-jitter;
    let rad=1.65+.55*oh;
    let treeMask=(1.-smoothstep(rad*.72,rad+fw*.55,length(local)))*step(.14,oh)*(1.-smoothstep(3.8,8.5,fw));
    let sunShift=vec2f(dot(solar.sun.xz,FIELD),dot(solar.sun.xz,side))*1.75;
    let treeShad=(1.-smoothstep(rad*.65,rad*1.18+fw*.55,length(local+sunShift)))*step(.14,oh)*(1.-treeMask)*(1.-smoothstep(3.8,8.5,fw));
    let oliveCrown=mix(vec3f(.072,.098,.052),vec3f(.124,.148,.092),oh)*shade;
    let oCol=mix(dryFloor*(1.-.36*treeShad),oliveCrown,treeMask*.86);
    let oBump=(local.x*FIELD+local.y*side)/max(rad,.5)*treeMask*.52;
    outSample=Sample(oCol,mix(soil.h,.82,treeMask),normalize(vec3f(soil.n.xy*(1.-treeMask)+oBump,1.)));
  } else if(c.code==5){
    let r=rows(c.v+.85,1.7,.52,fv);
    let bloom=mix(vec3f(.195,.128,.40),vec3f(.145,.152,.118),clamp(autumn+winter+spring*.3,0.,1.));
    let rSlope=sin((c.v+.85)/1.7*6.2832)*smoothstep(1.1,.25,fv)*.32;
    outSample=Sample(mix(soil.c*vec3f(.95,.95,1.04),bloom*shade*1.04,r*.94),.54,normalize(vec3f(soil.n.xy*.5+side*rSlope,1.)));
  }
  // Breaks in the grass line at field entrances, broader rough borders
  // along drainage. Never widen thin hedges as the footprint increases.
  let rough=smoothstep(.37,.67,n2.y*.52+n3.y*.31+season.x*.17+.12*swale);
  let width=.44+rough*(.76+1.48*swale);
  let fringe=(1.-smoothstep(.1,width+.46*fw,c.edge))*min(1.,width/fw);
  let herb=mix(vec3f(.092,.109,.044),vec3f(.041,.067,.021),rough);
  outSample.c=mix(outSample.c,herb,fringe*(.27+.62*rough));
  return outSample;
}

// The three channels of skyline.bin are elevation in metres, blocked skylight
// and upstream catchment. Read them independently of the rasterised grid.
fn rangePoint(q:vec2i) -> vec3f {
  let word=farWord(q);
  return vec3f(f32(word&65535u)/16.-256.,f32((word>>16u)&255u)/255.,f32(word>>24u)/255.);
}
fn rangeField(p:vec2f) -> vec3f {
  let c=vec2i(floor(p)); let f=fract(p);
  return mix(mix(rangePoint(c),rangePoint(c+vec2i(1,0)),f.x),
             mix(rangePoint(c+vec2i(0,1)),rangePoint(c+vec2i(1)),f.x),f.y);
}
fn rangeSun(p:vec2f,base:f32) -> f32 {
  let sun=solar.sun.xyz;
  let dir=sun.xz/max(length(sun.xz),.001);
  let grade=sun.y/max(length(sun.xz),.001);
  if(grade>2.){return 1.;}
  var light=1.; var length_=2.6;
  for(var j=0;j<12;j++){
    let h=rangeField(p+dir*length_).x;
    let run=FARCELL*length_;
    let clear=(base+7.5-h)/run+grade;
    light=min(light,smoothstep(-.025,.044,clear));
    length_*=1.60;
    if(light<.001){break;}
  }
  return light;
}

fn ranges(wp:vec3f,normal:vec3f,dist:f32) -> vec4f {
  let p=(wp.xz-FAR0)/FARCELL;
  let terrain=rangeField(p);
  let dx3=dpdx(wp)*frame.grain.y; let dy3=dpdy(wp)*frame.grain.y;
  let dx=dx3.xz; let dy=dy3.xz;
  let px=max(length(dx3),length(dy3));
  let detail=1.-smoothstep(14.,92.,px);
  let probe=vec2f(.86,0.);
  let hx=rangeField(p-probe).x-rangeField(p+probe).x;
  let hz=rangeField(p-probe.yx).x-rangeField(p+probe.yx).x;
  let g=mix(normal.xz/max(normal.y,.05),vec2f(hx,hz)/(1.72*FARCELL),detail);
  let slope=length(g);
  let N=normalize(vec3f(g.x,1.,g.y));

  // Continuity across the playable survey rim: inherit the real coastal/valley
  // ecoMap & ecoMap2 parameters near LAND0..LAND0+LAND and relax smoothly outward.
  let outVec=max(max(LAND0-wp.xz,wp.xz-(LAND0+LAND)),vec2f(0.));
  let rimOut=length(outVec);
  let rimShare=1.-smoothstep(40.,1650.,rimOut);
  let clampedUV=clamp(landUV(wp.xz),vec2f(.0015),vec2f(.9985));
  let rimEco=textureSampleLevel(ecoMap,edgeSmp,clampedUV,2.);
  let rimEco2=textureSampleLevel(ecoMap2,edgeSmp,clampedUV,2.);

  let n1=textureSampleLevel(noiseMap,smp,wp.xz/1730.,0.);
  let n2=textureSampleLevel(noiseMap,smp,wp.xz/247.,0.);
  let n3=textureSampleGrad(noiseMap,smp,wp.xz/31.,dx/31.,dy/31.);

  let sky=mix(clamp(1.-terrain.y,.24,1.),rimEco.w,rimShare*.85);
  let channel=terrain.z;
  let soil=mix(.36+.28*n1.z-.22*smoothstep(.25,.9,slope),rimEco.x,rimShare);
  let dolomite=mix(.45+.35*n1.x,rimEco2.y,rimShare);
  let lush=clamp(mix(.44+.26*n1.w+.18*channel-.16*smoothstep(400.,1300.,wp.y),rimEco2.z,rimShare)+(n2.x-.5)*.50,0.,1.);
  let wood=mix(smoothstep(.33,.64,.30*channel+.22*terrain.y-.10*N.z+.36*n2.z+.38*n1.x)*(1.-smoothstep(1180.,1480.,wp.y+180.*(n1.y-.5))),rimEco.z,rimShare);
  let forest=smoothstep(.34,.70,wood+(n3.x-.5)*.42)*(1.-.72*smoothstep(.50,.62,n3.z*.6+n2.w*.4))*(1.-smoothstep(.82,1.25,slope));
  let stony=karst(n1,n2,n3,slope,soil,wp.y,lush,forest);
  let mild=smoothstep(950.,350.,wp.y)*(.04+.24*smoothstep(.35,.75,lush));

  // Base meadow, dry hay & terra-rossa scans identical to land.wgsl.
  var meadowS=ground(MEADOW,wp.xz,dx,dy,dist,n3.x);
  meadowS.c*=meadowTint(n2,lush);
  let dry=smoothstep(.46,.12,lush+(n3.y-.5)*.3+(n2.y-.5)*.3);
  if(dry>.01){
    let d=ground(DRY,wp.xz,dx,dy,dist,n3.x);
    meadowS=blendTwo(meadowS,Sample(d.c*HAY,d.h,d.n),dry*.74);
  }
  let high=smoothstep(880.,1420.,wp.y+260.*(n1.y-.5));
  if(high>.01){
    var t=flat(TURF,wp.xz,dx,dy,1.,.7);
    t.c*=TUFT*(.8+.36*n2.x);
    meadowS=blendTwo(meadowS,t,high*.86+(n3.x-.5)*.3);
  }
  let greyM=dot(meadowS.c,vec3f(.3,.59,.11));
  meadowS.c=sward(mix(vec3f(greyM)*vec3f(1.05,1.,.82),meadowS.c,.86),wp.y);
  let red=clamp(smoothstep(.54,.78,n2.x*.45+n3.z*.55+.22*smoothstep(.25,.8,soil)-.14*lush),0.,1.)*(1.-high*.8)*smoothstep(.75,.35,slope);
  if(red>.01){
    var r=redSoil(wp.xz,dx,dy,n3);
    r.c*=EARTH*(.8+.4*n2.z)*(1.-.62*smoothstep(.09,.20,r.c.g));
    r.c=mix(r.c,dot(r.c,vec3f(.45,.4,.15))*vec3f(1.42,.94,.66),.55);
    meadowS=blendTwo(meadowS,r,red*.66*(1.-.75*smoothstep(.2,.5,wood)));
  }

  var base=meadowS;
  if(forest>.01&&stony<.94){
    let conifer=smoothstep(520.,700.,wp.y+190.*(n1.x-.5));
    let crowns=canopyDomes(wp.xz,wp.y,dx,dy,conifer,n2,n3);
    base=blendTwo(base,Sample(crowns.c,crowns.ao,vec3f(crowns.bump,1.)),forest);
  }
  if(stony>.01){
    let tilt=smoothstep(.26,.55,slope+.22*(n3.y-.5)+.2*(n2.y-.5));
    var s=ground(SCREE,wp.xz,dx,dy,dist,n3.x);
    let pitShade=.64+.28*smoothstep(.24,.68,n3.z*.55+n2.z*.45);
    s.c*=STONE*pitShade*(.80+.36*n2.z)*mix(vec3f(1.),vec3f(.97,.98,1.02),dolomite);
    let m=outcrop(wp.xz,dx,dy,n2);
    s=Sample(mix(s.c,m.c*STONE*pitShade*(.82+.30*n2.y),mix(.78,.48,tilt)),s.h*.85,mix(s.n,m.n,.6));
    let mesh=textureSampleGrad(noiseMap,smp,wp.xz/83.+.3,dx/83.,dy/83.);
    s.c=mix(s.c,mix(vec3f(.115,.110,.050),vec3f(.052,.066,.030),mesh.z),smoothstep(.43,.61,mesh.x*.6+mesh.y*.4+.10*lush)*smoothstep(1680.,1120.,wp.y)*.76);
    base=blendTwo(base,s,stony*mix(1.,.90+.25*(n3.x-.5),tilt));
  }

  // Seamless continuation of karst-polje fields across the survey border.
  var worked=0.;
  if(wp.y>2.&&wp.y<920.&&slope<.36&&rimOut<6500.){
    let crop=poljeCropAt(wp.xz,wp.y,slope);
    if(crop.code>0&&crop.code<7){
      let fp=clamp(max(length(dx),length(dy)),0.,3.);
      let k=smoothstep(.35-.12*fp,.9+.37*fp,crop.edge+(n3.x-.5)*.8)*smoothstep(.36,.24,slope);
      if(k>.004){
        base=blendTwo(base,field(crop,wp.xz,dx,dy,dist,n2,n3),k);
        worked=k;
      }
    }
  }

  var c=base.c;
  var h=base.h;
  var bump=vec3f(base.n.x,0.,base.n.y);
  var occ=sky;

  // Steep karst rock faces & macro-stratified Dinaric rock walls.
  let rockMask=smoothstep(.56,1.19,slope+(n3.x-.5)*.61+(n3.y-.5)*.36+(n2.x-.5)*.44-soil*.35+(.5-h)*.13-mild*.81)*(1.-worked);
  if(rockMask>.01){
    let mk=dinaricMacro(wp,slope,channel,dolomite,lush,dx3,dy3,n1,n2,n3);
    let fall=vec2f(.34,-.39);
    let cragScan=scatter(CRAG,wp.xz+fall*wp.y,dx+fall*dx3.y,dy+fall*dy3.y,1.15,.4,(n2.y+n2.z)*5.);
    let fineRock=mk.c*mix(vec3f(.68),.73*cragScan.c/vec3f(.47,.465,.44),.67*detail);
    
    c=mix(c,fineRock,rockMask);
    bump=mix(bump,vec3f(mk.bump.x+cragScan.n.x*.38,0.,mk.bump.y+cragScan.n.y*.38),rockMask);
    h=mix(h,mk.ao,rockMask);
  }

  // Coastal washed-limestone shoreline belt on outer islands and headlands.
  let belt=smoothstep(3.4,1.1,wp.y+(n2.x-.5)*2.4+(n3.x-.5)*1.2)*smoothstep(80.,12.,wp.y)*smoothstep(-1.5,.2,wp.y);
  if(belt>.005){
    let shoreCol=STONE*vec3f(1.38,1.35,1.28)*(.78+.36*n3.z);
    c=mix(c,shoreCol,belt*.82);
  }

  let tint=.86+.28*n1.z;
  c*=tint*(1.-.14*channel*(1.-worked)*(1.-rimShare));
  occ*=mix(.62,1.,smoothstep(.0,.45,h));
  let n=normalize(N+(bump-N*dot(bump,N)));
  let cap=coldAt(smoothstep(1650.,2300.,wp.y),wp.y);
  let snow=smoothstep(.40,.62,cap+.18*channel-.28*smoothstep(.55,1.15,slope)+.22*(n2.y-.5));
  let rain=weatherAt(wp.xz);
  let wetDark=mix(.44,.62,rockMask);
  c=mix(c*mix(1.,wetDark,rain.y*(1.-snow)),vec3f(.72,.78,.86),snow);

  let L=solar.sun.xyz;
  let diffuse=clamp(dot(n,L)*.90+.06,0.,1.)*clamp(dot(N,L)*4.+.4,0.,1.);
  var shadow=1.;
  if(diffuse>.001){shadow=rangeSun(p,terrain.x);}
  let sun=shadow*weatherLight(wp);
  let bounce=solar.suncol.xyz*vec3f(.034,.031,.024)*(1.-occ)*1.5*smoothstep(-.1,.4,L.y);
  var lit=c*(solar.suncol.xyz*diffuse*sun*.90+skyLight(n,occ)+bounce);
  let gloss=rain.y*(1.-snow)*(1.-.82*forest*(1.-worked));
  if(gloss>.01){
    let V=normalize(frame.eye.xyz-wp);
    let F=pow(1.-clamp(dot(n,V),0.,1.),4.2);
    lit+=solar.skyamb.xyz*gloss*(.04+.38*F)*occ*(.55+.65*rockMask);
  }
  return finish(lit,wp);
}
