// The Adriatic: rings of water around the eye, clear over the pale shelf, deep blue farther out.
@group(1) @binding(1) var spectrum:texture_2d_array<f32>;
// Filter in metres, including grazing views along an elongated pixel.
// Unresolved waves contribute to reflection spread instead of sparkle.
fn windSea(p:vec2f,dx:vec2f,dy:vec2f,band:u32)->vec4f{
  let len=waveSize(band);
  let major=select(dx,dy,dot(dy,dy)>dot(dx,dx));
  let width=length(major)*128./len;
  if(width>=3.2){return vec4f(0.);}
  let uv=p/len+.5/128.;
  var q=textureSampleLevel(spectrum,smp,uv,i32(band),0.);
  if(width>.39){
    let u=major*(.34/len);
    let pair=textureSampleLevel(spectrum,smp,uv-u,i32(band),0.)+textureSampleLevel(spectrum,smp,uv+u,i32(band),0.);
    q=mix(q,pair*.5,smoothstep(.39,1.7,width)*.62);
  }
  return q*(1.-smoothstep(.71,3.2,width));
}
struct Sea { @builtin(position) pos: vec4f, @location(0) wp: vec3f };
const RINGS=230u; const SPOKES=240u;
// Continuous low-frequency fields, evaluated from world cells. No small
// tile is stretched over the whole bay. A different shear at each octave
// breaks up the reflected sun and pushes capillary waves into wind rows.
fn seaCell(a:vec2i)->vec2f {
  var h=bitcast<vec2u>(a)*vec2u(1597334677u,3812015801u);
  h=(h^(h.yx*2246822519u))*vec2u(3266489917u,668265263u);
  h=(h^(h>>vec2u(16u)))*2246822519u;
  return vec2f((h^(h>>vec2u(13u)))>>vec2u(8u))/16777216.-.5;
}
fn seaField(p:vec2f)->vec2f {
  let a=vec2i(floor(p)); let f=fract(p); let s=f*f*(3.-2.*f);
  return mix(mix(seaCell(a),seaCell(a+vec2i(1,0)),s.x),
             mix(seaCell(a+vec2i(0,1)),seaCell(a+vec2i(1,1)),s.x),s.y);
}
// Irregular short waves at middle distance. The circular kernels of a
// triangular lattice remove the parallel seams of a bilinear noise grid.
fn sprayKernel(cell:vec2i,local:vec2f)->vec2f {
  let k=max(0.,.5-dot(local,local));
  return seaCell(cell)*(k*k*k);
}
fn seaSpray(p:vec2f)->vec2f {
  let ij=floor(p+dot(p,vec2f(.3660254)));
  let xy=p-ij+dot(ij,vec2f(.21132487));
  let elbow=select(vec2f(0.,1.),vec2f(1.,0.),xy.x>xy.y);
  let cell=vec2i(ij);
  return 10.*(sprayKernel(cell,xy)+sprayKernel(cell+vec2i(elbow),xy-elbow+.21132487)
             +sprayKernel(cell+vec2i(1),xy-.57735027));
}
fn windRows(p:vec2f,t:f32)->vec4f {
  let drift=vec2f(.54,.23)*t;
  let basin=seaField((p-drift)/413.);
  let jet=seaField(vec2f(.814*p.x+.581*p.y,.581*p.x-.814*p.y)/vec2f(217.,74.)+basin*1.84-vec2f(.008,.003)*t);
  let braid=seaField((p.yx-drift)*vec2f(.031,.009)+basin*2.7+jet*.93);
  return vec4f(basin+jet*.51,jet*.72+braid*.48);
}
fn rippleBand(p:vec2f,axis:vec2f,size:vec2f,dx:vec2f,dy:vec2f,travel:vec2f) -> vec2f {
  let rot=mat2x2f(axis,vec2f(-axis.y,axis.x));
  let uv=rot*p/size+travel;
  let r=textureSampleGrad(noiseMap,smp,uv,rot*dx/size,rot*dy/size);
  return transpose(rot)*(r.xy-.5);
}

fn seaBed(p:vec2f) -> f32 {
  let uv=landUV(p);
  let metres=min(uv,1.-uv)*LAND;
  let edge=min(metres.x,metres.y);
  if(edge<=0.){return -40.;}
  let y=landAt(p);
  // Match offshore depth across the rim without drowning coastal shelves.
  return mix(-40.,y,smoothstep(0.,360.,edge)+
            (1.-smoothstep(0.,360.,edge))*smoothstep(-24.,-3.,y));
}
@vertex fn vsSea(@builtin(vertex_index) i:u32) -> Sea {
  let quad=i/6u; let corner=array<vec2u,6>(vec2u(0u,0u),vec2u(1u,0u),vec2u(0u,1u),vec2u(1u,0u),vec2u(1u,1u),vec2u(0u,1u))[i%6u];
  let ring=quad/SPOKES+corner.x; let a=f32((quad%SPOKES+corner.y)%SPOKES)*6.2831853/f32(SPOKES);
  let r=2.4*(exp(f32(ring)*.0447)-1.);
  let p=frame.eye.xz+vec2f(cos(a),sin(a))*r;
  var y=0.;
  if(r<900.){let gap=r*.047; let depth=-seaBed(p); let surf=(1.-smoothstep(.05,1.6,depth))*smoothstep(-.17,.25,depth);
    let run=sin(depth*5.4+solar.wind.z*1.64+dot(p,vec2f(.038,.062)));
    y=(adriaSwell(p,depth,gap).x+surf*.097*run)*(1.-smoothstep(300.,900.,r));}
  // Bend the projected mesh only. Bathymetry, foam and light all use
  // mean sea level. Mixing frames used to drain the sea at 35.36 km.
  let w=vec3f(p.x,y,p.y);
  return Sea(frame.vp*vec4f(bendHorizon(w),1.),w);
}
/** The sky as rough water shows it: every spot is thousands of small mirrors, so a cloud has no edge in it. */
fn softSky(d:vec3f,spread:f32) -> vec3f {
  let t=normalize(cross(d,vec3f(.31,.12,.94))); let b=cross(d,t); var c=textureSampleLevel(cloudDome,smp,domeUV(cloudRay(d)),0.)*1.5;
  for(var i=0;i<7;i++){let a=f32(i)*2.39996+.6; let r=sqrt((f32(i)+.7)/7.)*spread; var q=d+(t*cos(a)+b*sin(a))*r; q.y=max(q.y,.01); c+=textureSampleLevel(cloudDome,smp,domeUV(cloudRay(normalize(q))),0.);}
  c/=8.5; var base=atmos(d)*(1.-c.a)+cloudColor(c.rgb);
  if(solar.zen.w>.001){let light=pow(max(0.,dot(d,solar.sun.xyz)),14.); let blue=vec3f(.082,.117,.193)*(1.-.91*solar.phase.x); base=mix(base,blue*(.92+c.a*.45)+solar.glow.xyz*light*.54,solar.zen.w*smoothstep(.025,.21,d.y));}
  return mix(base,solar.hor.xyz*mix(.94,1.10,smoothstep(0.,.16,d.y)),solar.phase.z*(1.-.62*smoothstep(.10,.62,d.y)));
}
@fragment fn fsSeaDistance(v:Sea)->@location(0) vec4f{
  return vec4f(0.,0.,0.,2.+log(max(1.,distance(frame.eye.xyz,v.wp))));
}
@fragment fn fsLakeDistance(v:Out)->@location(0) vec4f{
  return vec4f(0.,0.,0.,2.+log(max(1.,distance(frame.eye.xyz,v.wp))));
}
@fragment fn fsSea(v:Sea) -> @location(0) vec4f {
  let p=v.wp.xz; let dist=distance(frame.eye.xyz,v.wp);
  let bed=seaBed(p); let depth=v.wp.y-bed;
  if(depth<-.02){discard;}
  // Water that lies behind the coast: lakes and hollows below the level of the sea stay dry.
  let air=airAt(p); let t=solar.wind.z;
  let dx=dpdx(p)*frame.grain.y; let dy=dpdy(p)*frame.grain.y; let pixel=max(length(dx),length(dy));
  // Resolve individual trains only within the bay. At a cliff view a few
  // coherent sinusoids would intersect in a visible diamond lattice.
  let resolved=1.-smoothstep(72.,396.,dist);
  var big=vec3f(0.);
  if(resolved>0.){big=adriaSwell(p,-bed,max(.27,pixel*1.28))*resolved;}
  let w=solar.wind.xy;
  let flow=windRows(p,t);
  let stream=flow.xy+flow.zw*.42;
  let gust=smoothstep(-.32,.48,flow.z*.78+flow.w*.62+flow.x*.34);
  let near=1.-smoothstep(42.,462.,dist);
  let chop=(.37+.63*min(1.8,air.z))*(.72+.64*gust)*mix(.36,1.,smoothstep(.0,2.7,depth));
  let calm=.51+.64*smoothstep(-.36,.36,flow.y+.63*flow.z);
  let drift=vec2f(.38,.17)*t;
  let stretch=p+stream*41.+flow.zw*12.;
  let roughField=seaField((stretch.yx+drift)*vec2f(.062,.048));
  let r5=seaField(vec2f(.67*stretch.x-.74*stretch.y,.74*stretch.x+.67*stretch.y)/vec2f(53.,23.)-drift*.022);
  let r4=roughField*(1.-smoothstep(4.,16.,pixel));
  // Capillary waves ride three independent currents. Distorted coordinates
  // break recurrence. The true local UV gradient selects the filtered mip.
  let folded=p+flow.zw*4.6+stream*4.3+roughField*1.42;
  let fx=dpdx(folded)*frame.grain.y; let fy=dpdy(folded)*frame.grain.y;
  let r1=rippleBand(folded,vec2f(.831,-.556),vec2f(12.51,23.7),fx,fy,vec2f(-.075,.012)*t);
  let fineP=folded+1.14*r1;
  let r2=rippleBand(fineP,vec2f(.453,.891),vec2f(5.7,3.29),fx,fy,vec2f(.113,-.144)*t);
  let r3=rippleBand(fineP-.32*r2,vec2f(.966,-.258),vec2f(1.37,2.39),fx,fy,vec2f(-.265,.103)*t);
  let micro=(r1*(.165+.052*near)+(r2*.173+r3*.124)*near)*(1.-smoothstep(62.,295.,dist));
  let shoals=stretch*.32+folded*.68+r5*5.4;
  let crossSea=seaSpray(vec2f(.871*shoals.x+.492*shoals.y,.492*shoals.x-.871*shoals.y)/vec2f(5.8,12.7)-t*vec2f(.23,.04));
  let patches=seaSpray((shoals.yx+.97*crossSea)/vec2f(7.12,3.3)-t*vec2f(.04,.29));
  let capillary=seaSpray(vec2f(.71*shoals.x-.70*shoals.y,.70*shoals.x+.71*shoals.y)/vec2f(2.13,4.7)-t*vec2f(.44,.17)+patches*.31);
  let waves=crossSea*.153*(1.-smoothstep(2.,10.,pixel))+patches*.124*(1.-smoothstep(.85,4.8,pixel))
            +capillary*.101*(1.-smoothstep(.62,2.8,pixel));
  // Refract each band with the current on the scale above it. Avoid
  // moving the phase origin when the weather front changes direction.
  let ocean=windSea(p+flow.xy*14.,dx,dy,0u);
  let sea=windSea(p+stream*5.+ocean.yz*3.7,dx,dy,1u);
  let riffle=windSea(p+flow.zw*1.6+sea.yz*.78,dx,dy,2u);
  let windSlope=ocean.yz*.77+sea.yz+riffle.yz;
  // At oblique angles the pixel is long along the view, but still
  // resolves ripples across it. Filter the two axes separately. Keep
  // phase tied to the same wind rows as the larger waves.
  let major=max(pixel,.0001);
  let minor=abs(dx.x*dy.y-dy.x*dx.y)/major;
  let detail=1.-smoothstep(.18,1.12,minor);
  var facets=vec2f(0.);
  if(detail>0.){
    let ripple=rippleBand(folded,vec2f(.619,.785),vec2f(18.3,47.1),fx,fy,vec2f(-.042,.013)*t);
    facets=(ripple*.27+capillary*.095)*detail;
  }
  let slope=(windSlope+micro*.86+(r4*.103+r5*.064)*(.17+.77*(1.-resolved))
             +waves*(.82-.48*resolved)+facets)*chop*calm;
  let washCar=washAt(p);
  let n=normalize(vec3f(-big.y-slope.x+washCar.x,1.,-big.z-slope.y+washCar.y));

  let V=normalize(frame.eye.xyz-v.wp);
  // From afar only the facets that face the eye are seen; a flat mirror would look like steel.
  let unresolved=smoothstep(.065,2.8,major);
  let rough=clamp((.029+.103*air.z)*unresolved*calm,0.,.22);
  let nv=clamp(dot(n,V)+rough,.0,1.);
  let F=.0204+.9796*pow(1.-nv,5.)*(1.-.35*smoothstep(300.,5000.,dist));
  var R=reflect(-V,n); R.y=max(abs(R.y)*(1.)+rough*.9,.02); R=normalize(R);
  var sky=softSky(R,.17*min(1.3,.45+air.z)*calm);
  if(dist<1500.&&nv<.62&&frame.opts.z<.5){
    // The mountains stand in the water as the broad waves carry them; the ripples only break their light. Followed ripple by ripple
    // the edge of a mountain would lie over the sea like the map of an archipelago.
    let calmer=normalize(vec3f(-big.y*.30-slope.x*.14,1.,-big.z*.30-slope.y*.14)); var Q=reflect(-V,calmer); Q.y=max(Q.y,.02);
    let m1=mirrored(v.wp+vec3f(0.,.3,0.),normalize(Q)); let m2=mirrored(v.wp+vec3f(0.,.3,0.),normalize(Q+vec3f(slope.y*.16,.045+.05*abs(slope.x),-slope.x*.16)));     // two mirrors, so the edge has a half shade
    let m=vec4f(mix(m1.rgb,m2.rgb,m2.a/max(m1.a+m2.a,.01)),.5*(m1.a+m2.a)); let ripple=clamp(1.-abs(slope.x-slope.y)*1.6,.35,1.);
    sky=mix(sky,m.rgb,m.a*ripple*smoothstep(1500.,900.,dist)*.8*smoothstep(.62,.44,nv));}   // looked at from above it fades out, or its end would draw a coast of its own
  let sun=mix(1.,sunlit(v.wp,vec3f(0.,1.,0.)),smoothstep(4000.,1500.,dist))*weatherLight(v.wp);
  let up=clamp(solar.sun.y*1.35+.12,0.,1.);
  let day=solar.suncol.xyz*sun*up*.60+solar.skyamb.xyz*.75;
  // The floor of the sea, seen through the bent surface: pale sand combed by the swell, dark ragged meadows of posidonia, ribs and
  // blocks of rock off the capes. What the water takes from white light on the way down and up again is what makes it turquoise.
  // Snell's law bounds the slant path even when looking along the
  // waterline. The bottom stays fixed in world space as currents change.
  let waterN=normalize(mix(vec3f(0.,1.,0.),n,near*.78));
  let through=refract(-V,waterN,.7502);
  let metres=max(0.,depth);
  let down=inverseSqrt(1.-.5628*(1.-up*up));
  let back=1./max(.48,-through.y);
  let path=metres*(down+back);
  let tint=vec3f(.37,.092,.074);
  let clear=exp(-path*tint);
  let seen=p+through.xz*back*min(metres,24.);
  let b1=textureSampleGrad(noiseMap,smp,seen/118.,dx/118.,dy/118.); let b2=textureSampleGrad(noiseMap,smp,seen.yx/31.+.37,dx/31.,dy/31.); let b3=textureSampleGrad(noiseMap,smp,seen/6.7,dx/6.7,dy/6.7);
  let grown=b1.x*.50+b2.x*.30+b3.y*.20;
  // The deeper it lies, the softer the water draws its edge.
  let soft=.015+min(.11,.0075*depth); let meadow=smoothstep(.50-soft,.50+soft,grown)*smoothstep(1.8,4.2,depth+(b2.z-.5)*3.)*smoothstep(30.,17.,depth);
  let reefs=smoothstep(.5825-soft,.5825+soft,b1.z*.46+b2.w*.34+b3.x*.20)*smoothstep(.5,1.6,depth)*(1.-meadow);
  let comb=textureSampleGrad(noiseMap,smp,vec2f(seen.x*.8+seen.y*.6,(seen.y*.8-seen.x*.6)*.22)/1.9,dx/1.9,dy/1.9).y;
  var floor_=vec3f(.60,.555,.43)*(.84+.22*b2.y+.16*(comb-.5)*near);
  floor_=mix(floor_,vec3f(.21,.185,.135)*(.55+.9*b3.z),reefs);
  floor_=mix(floor_,vec3f(.040,.056,.028)*(.6+.9*b3.w),meadow*.94);
  // Waves are lenses: a net of light runs over the bottom and blurs with depth.
  let lens=(1.-smoothstep(36.,164.,dist))*(1.-smoothstep(1.,10.,metres))
           *(1.-smoothstep(.035,.24,pixel));
  if(lens>.01){
    let k1=textureSampleGrad(noiseMap,smp,seen/3.1+vec2f(t*.040,t*.021)+r2*.16,dx/3.1,dy/3.1).x; let k2=textureSampleGrad(noiseMap,smp,seen.yx/2.3-vec2f(t*.031,-t*.036)+r2*.12,dx/2.3,dy/2.3).y;
    let net=pow(clamp(1.-abs(k1-.5)*5.5,0.,1.),2.)+pow(clamp(1.-abs(k2-.5)*5.5,0.,1.),2.); floor_*=1.+(net*1.05-.38)*lens*sun*up;
  }
  // Blue in deep water, green over the limestone shelf. The transition
  // follows optical thickness, including the slant of the refracted ray.
  let shelf=exp(-path*.037);
  var body=mix(vec3f(.0018,.018,.043),vec3f(.003,.129,.122),shelf);
  body*=vec3f(.94,1.,1.)+vec3f(.14,.20,.10)*flow.x+vec3f(.04,.13,.11)*flow.w;
  // A wave lit from behind glows green in its thin crest.
  body+=vec3f(.010,.085,.066)*clamp(big.x*2.6+.74*ocean.x+sea.x*2.5,0.,1.)*pow(clamp(dot(-V,normalize(solar.sun.xyz*vec3f(1.,.2,1.)))*.5+.5,0.,1.),3.)*air.y*.6;
  let shown=1.-exp(-path*.40);                                   // in a hand's depth the ground itself is still seen, and stones that stand in the water
  var c=body*day*(1.-clear)+floor_*day*clear*.61*min(1.,shown/.35);
  // Breaking waves propagate along bathymetric contours. Use the depth
  // gradient to convert vertical depth to horizontal metres on steep shores.
  let dry=max(0.,-bed);
  let bank=length(vec2f(seaBed(p+vec2f(1.,0.))-bed,seaBed(p+vec2f(0.,1.))-bed));
  let offshore=dry/clamp(bank,.105,.82);
  let shoreMask=(1.-smoothstep(2.8,5.8,dry))*(1.-smoothstep(12.,23.,offshore));
  let breaker=offshore*1.025+t*1.64+flow.z*3.17+flow.x*4.36+roughField.x*.73
              +ocean.x*1.35+sea.x*3.61;
  let run=sin(breaker);
  let reach=.74+.46*sin(t*1.64+flow.z*3.17+flow.x*4.36)+.28*air.y;
  let wash=1.-smoothstep(.12,reach+.83,offshore);
  let bore=smoothstep(.12,.95,run)*(1.-smoothstep(1.3,9.5,offshore));
  let trail=smoothstep(-.79,.65,sin(breaker-.93))*(1.-smoothstep(2.,10.,offshore));
  let strands=textureSampleGrad(noiseMap,smp,(p+flow.xy+drift*.26+r2*.38)/3.81,dx/3.81,dy/3.81);
  let lace=textureSampleGrad(noiseMap,smp,(p-drift*.19+r1*.21)/.82,dx/.82,dy/.82);
  let web=1.-smoothstep(.023,.156,abs(lace.x+strands.z*.31-.674));
  let bubble=smoothstep(.32,.69,strands.x*.51+lace.y*.29+strands.w*.2);
  let line=wash*.76+bore*(.67+.34*gust)+trail*.21;
  let strandsThin=smoothstep(.26,.73,.42*strands.z+.24*lace.y+.34*strands.x);
  let edge=shoreMask*smoothstep(.24,.81,line*.69+.62*bubble+.16*web-.29)*(.24+.49*bubble+.29*web+.19*strandsThin);
  // Caps follow the crests. Foam survives in streaks after a larger wave
  // breaks. Retain broad patches at the distance of the cliff cameras.
  let gale=smoothstep(.78,2.5,air.w);
  let steep=big.x*.99-.46*dot(big.yz,w)+.47*flow.z+.22*r4.x+.14*mix(crossSea.y,r1.y,resolved);
  let cap=smoothstep(.39-.23*gale,.56-.22*gale,steep);
  let crests=max(ocean.w*.64,max(sea.w,riffle.w*.72));
  let horses=max(cap*.68,crests*(.71+.48*gust))*(.23+.71*gale)*smoothstep(1.,6.,depth)*(.29+.47*bubble+.24*web);
  let foam=clamp(edge*clamp(air.w,.78,1.26)+horses+washCar.z,0.,.97)*(1.-smoothstep(2750.,6900.,dist));

  // The unresolved slope distribution widens the sun path while
  // preserving its integrated energy. Resolve the small glints up close.
  let H=normalize(solar.sun.xyz+V+vec3f(0.,.000001,0.));
  let sunWidth=clamp(.043+.036*chop+unresolved*(.042+.094*chop)*calm,.052,.29);
  let glint=sunFacet(n,V,H,sunWidth,vec3f(.0204));
  c=mix(c,sky,F)+solar.suncol.xyz*sun*glint*up;
  c+=localLight(v.wp,n)*.05;
  c=mix(c,vec3f(.84,.9,.93)*(solar.suncol.xyz*sun*up*.77+solar.skyamb.xyz*1.08),foam);
  // Resolve the waterline against the nearby hulls. Disturb the reflected
  // paint and the narrow meniscus in wave space, not the contact shadow.
  if(dist<164. && frame.boats[0].z!=0.){
    for(var i=0u;i<10u;i++){
      let b=frame.boats[i]; if(b.z==0.){break;}
      let u=p-b.xy; if(dot(u,u)>85.){continue;}
      let length_=abs(b.z); let beam=length_*select(.39,.335,b.z>0.);
      let forward=vec2f(cos(b.w),-sin(b.w));
      let x=dot(u,forward)/length_;
      let z=dot(u,vec2f(-forward.y,forward.x));
      let width=beam*(.896-.375*x*x-.53*max(x,0.)*x);
      let d=max(abs(z)-max(.0,width),(abs(x)-.96)*length_);
      let fade=1.-smoothstep(92.,152.,dist);
      let ao=1.-smoothstep(-.16,1.05,d);
      let returnLight=1.-smoothstep(-.07,1.04,d+dot(slope,forward)*4.8+(strands.y-.5)*.39);
      let waterline=1.-smoothstep(.045,.20,abs(d-.026+.67*r1.x));
      let caulk=waterline*smoothstep(.37,.76,lace.z*.4+strands.w*.6);
      c=mix(c,c*vec3f(.34,.51,.56),fade*ao);
      c=mix(c,day*vec3f(.35,.53,.59),fade*returnLight*(.22+.24*lace.y));
      // Flow splits around an anchored hull. Windward chop curls around
      // the stem, while a shadow and thin recirculating eddies trail it.
      let streamDir=normalize(w+.39*flow.xy);
      let along=dot(u,streamDir);
      let cross_=dot(u,vec2f(-streamDir.y,streamDir.x));
      let lee=smoothstep(.04,1.96,along)*(1.-smoothstep(2.,6.5,along));
      let vortex=sin(4.5*along-2.59*t+cross_*1.92);
      let bend=cross_+.22*vortex+.28*sea.x;
      let trail=lee*(1.-smoothstep(.19,1.37,abs(abs(bend)-beam*.81)));
      let turbulent=smoothstep(.29,.73,bubble*.66+web*.24+sea.w*.27+vortex*.135);
      c+=day*fade*(caulk*.44+trail*turbulent*.178*min(air.w,1.8));
    }
  }
  let deep=shown;
  let alpha=clamp(max(max(deep,F),foam),0.,1.)*smoothstep(-.02,.05,depth);
  return vec4f(finish(c,v.wp).rgb,alpha);
}
