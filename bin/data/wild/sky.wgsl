
fn skyAnchor() -> f32 { return 0.0; }

struct SkyLight {
  sun: vec4f, suncol: vec4f, zen: vec4f, hor: vec4f,
  glow: vec4f, skyamb: vec4f, gndamb: vec4f, phase: vec4f,
  carInv: mat4x4f,
  lamps: array<vec4f,12>,
  weather: vec4f, airflow: vec4f,
  strip: array<vec4f,17>, tangent: array<vec4f,17>,
  grid: vec4f, bolt: vec4f, cells: array<vec4f,108>,
  headlights: array<vec4f,5>, axes: array<vec4f,5>,
  chassis: array<vec4f,8>, heading: array<vec4f,8>, winter: vec4f,
  season: vec4f,   // bloom, colour, bare, dormant
  climate: vec4f,  // snow line, degrees at the shore, ice line, flakes at the eye
  wind: vec4f,     // where it blows to, its clock, the clock of the clouds
  front: vec4f,    // a wind on its way: normal and line of the front, how strong it shows
  airs: array<vec4f,2>  // strength, swell, chop, foam: ahead of the front and behind it. 1 is Maestral
};
@group(0) @binding(31) var<uniform> solar: SkyLight;

fn airAt(p:vec2f) -> vec4f {
  return mix(solar.airs[0],solar.airs[1],1.-smoothstep(-55.,55.,dot(p,solar.front.xy)-solar.front.z));
}
/** The gust that runs ahead of a wind coming in. */
fn frontAt(p:vec2f,width:f32) -> f32 {
  let d=(dot(p,solar.front.xy)-solar.front.z)/width;
  return solar.front.w*exp(-d*d);
}
/** Cat's paws: 0 between the gusts, 1 inside one. They run with the wind. */
fn gustAt(p:vec2f) -> f32 {
  let w=solar.wind.xy; let q=vec2f(dot(p,w)-solar.wind.z*11.,dot(p,vec2f(-w.y,w.x)));
  let a=sin(q.x*.019+1.3*sin(q.y*.011))+.7*sin(q.x*.043+q.y*.017+1.7*sin(q.y*.023+q.x*.007));
  return smoothstep(.15,1.35,a+.35*sin(q.y*.061-q.x*.031));
}

// What fell lately, and the white that stays above the snow line. Matches Traffic::cover.
fn snowCover(y:f32) -> f32 {
  return max(solar.winter.y,smoothstep(solar.climate.x-110.,solar.climate.x+170.,y));
}
// Share of standing water that has frozen. Matches Traffic::frost.
fn frostAt(y:f32) -> f32 {
  if(solar.climate.y>9.){return 0.;}
  return 1.-smoothstep(-1.5,.7,solar.climate.y-.0065*max(0.,y));
}
// Grass turns with the rain and the frost. The coast is green from autumn to spring and
// bleached in summer; the high pastures are green in summer and straw in winter.
fn sward(c:vec3f,y:f32) -> vec3f {
  let l=dot(c,vec3f(.3,.59,.11));
  let high=smoothstep(70.,520.,y);
  let lush=max(solar.season.x*mix(.85,.62,high),solar.season.w*(1.-high)*.62);
  let o=mix(c,l*vec3f(.76,1.20,.34),lush*.72);
  return mix(o,l*vec3f(1.40,1.07,.62),clamp(solar.season.w*1.05,0.,1.)*high*.9);
}
// Living green follows the year: fresh in spring, straw once frost has been over it.
// Winters by the sea stay mild and keep their grass.
fn seasonal(c:vec3f,y:f32) -> vec3f {
  let l=dot(c,vec3f(.3,.59,.11));
  let green=clamp((c.g-max(c.r*.93,c.b))/max(c.g,.002)*4.,0.,1.);
  let dead=solar.season.w*mix(.30,1.18,smoothstep(70.,520.,y));
  let o=mix(c,l*vec3f(1.42,1.08,.60),clamp(dead,0.,1.)*.92*green);
  return mix(o,l*vec3f(.84,1.17,.33),.42*green*solar.season.x);
}

fn exposureAt(s:f32)->f32 {
  return 1.-smoothstep(solar.winter.z-7.,solar.winter.z+7.,s)*
    (1.-smoothstep(solar.winter.w-7.,solar.winter.w+7.,s));
}
// Direct contact and a broad ambient lobe in vehicle space. Include
// the height of the receiver to keep viaduct shadows off the river.
fn trafficContact(wp:vec3f) -> f32 {
  var shade=0.;
  for(var i=0;i<8;i++){
    let refPoint=solar.chassis[i];
    if(refPoint.w<=0.){break;}
    let delta=wp-refPoint.xyz;
    if(dot(delta,delta)>19.){continue;}
    let axis=solar.heading[i];
    let side=normalize(vec3f(-axis.z,0.,axis.x));
    let local=abs(vec2f(dot(delta,axis.xyz),dot(delta,side)));
    let height=abs(dot(delta,cross(side,axis.xyz)));
    let halfWidth=select(select(.76,.90,refPoint.w>1.9),.35,refPoint.w<1.);
    let mask=(1.-smoothstep(.19,.78,height))*axis.w/halfWidth;
    let body=max(local-vec2f(refPoint.w*.8,halfWidth*.76),vec2f(0.));
    let wheel=local-vec2f(refPoint.w*.64,select(halfWidth*.83,0.,refPoint.w<1.));
    let soft=exp2(-dot(body,body)*4.8);
    let rubber=exp2(-dot(wheel,wheel)*32.);
    shade=max(shade,mask*max(.86*soft,.98*rubber));
  }
  return 1.-shade;
}

fn weatherAt(p:vec2f) -> vec2f {
  if(solar.grid.w < .5){return solar.weather.xy;}
  let uv=clamp((p-solar.grid.xy)*solar.grid.z,vec2f(0.),vec2f(11.,8.));
  let cell=min(vec2u(uv),vec2u(10,7));
  let f=uv-vec2f(cell);
  let ix=cell.x+12u*cell.y;
  let a=mix(solar.cells[ix].xy,solar.cells[ix+1u].xy,f.x);
  let b=mix(solar.cells[ix+12u].xy,solar.cells[ix+13u].xy,f.x);
  return mix(a,b,f.y);
}

fn cloudColor(rgb: vec3f) -> vec3f {
  let lum = dot(rgb,vec3f(.26,.62,.12));
  let neutral = vec3f(.95,1.01,1.10) * lum * (1.0 + .18*solar.sun.y);
  let dark = vec3f(.013,.026,.060) * (lum / (.42+lum));
  let dry = mix(mix(rgb,neutral,solar.phase.y),dark,solar.phase.x);
  let storm = vec3f(.19,.235,.293) * (lum/(.54+lum)) * (1.-.91*solar.phase.x);
  return mix(dry,storm,solar.weather.x);
}

// Project the light-to-surface segment into the car's local coordinates.
// The width of the penumbra grows as the receiver moves away from the car.
fn lampTransmission(point:vec3f, lamp:vec3f) -> f32 {
  let p=(solar.carInv*vec4f(point,1.)).xyz;
  if(p.y>1.35 || dot(p,p)>196.){return 1.;}
  let ray=(solar.carInv*vec4f(lamp-point,0.)).xyz;
  var occ=0.;
  for(var i=0;i<2;i++){
    let halfSize=select(vec3f(2.22,.39,.98),vec3f(1.28,.39,.84),i==1);
    let centre=select(vec3f(0.,.48,0.),vec3f(-.21,.91,0.),i==1);
    let v=ray/halfSize;
    let q=(p-centre)/halfSize;
    let k=clamp(-dot(q,v)/max(dot(v,v),.001),0.,1.);
    let h=abs(q+v*k);
    let d=length(max(h-vec3f(.60,.32,.48),vec3f(0.)));
    let softness=.09+.52*k;
    occ=max(occ,(1.-smoothstep(.53-softness,.53+softness,d))*smoothstep(.035,.18,k*length(ray)));
  }
  return 1.-.89*occ;
}

fn trafficLight(wp:vec3f, n:vec3f, eye:vec3f, film:f32) -> vec3f {
  var radiance=vec3f(0.);
  for(var i=0; i<5; i++){
    let source=solar.headlights[i];
    if(source.w<=0.){ break; }
    let d=wp-source.xyz;
    let axis=solar.axes[i];
    let ahead=dot(d,axis.xyz);
    if(ahead<.05 || ahead>47.){continue;}
    let side=abs(dot(d.xz,vec2f(-axis.z,axis.x)));
    let y=d.y-ahead*axis.y;
    let width=.48+.23*ahead;
    if(abs(side-axis.w)>=1.25*width || y>=.23+.014*ahead || y<=-1.8-.24*ahead){continue;}
    let cutoff=(1.-smoothstep(-.1,.23+.014*ahead,y))*smoothstep(-1.8-.24*ahead,-.74,y);
    let footprint=1.-smoothstep(.24*width,1.25*width,abs(side-axis.w));
    let flux=source.w*cutoff*footprint*(1.-smoothstep(24.,47.,ahead))/(1.+.004*ahead*ahead);
    let incident=normalize(-d);
    let halfVector=normalize(incident+normalize(eye-wp)+vec3f(0.,.001,0.));
    let glint=pow(max(0.,dot(n,halfVector)),110.)*film*2.4;
    radiance+=vec3f(1.,.924,.78)*flux*(.52+.56*max(0.,dot(n,incident))+glint);
  }
  return radiance;
}

fn localLight(wp: vec3f, normal: vec3f) -> vec3f {
  var col = vec3f(0.0);
  if (solar.phase.w > .001) {
    let p = (solar.carInv * vec4f(wp,1.0)).xyz;
    let x = p.x - 2.05;
    if (x > 0.0 && x < 130.0) {
      let lateral = abs(abs(p.z)-.72);
      let width = .38 + x * .255;
      let upper = 1.0 - smoothstep(.48 + x*.009,1.1 + x*.042,p.y);
      let lower = smoothstep(-1.4-x*.32,.56-x*.19,p.y);
      // No edge anywhere: the pool thins out to the sides and down the road.
      let side = lateral/width;
      let broad = exp(-side*side*.92);
      let center = exp(-side*side*5.2);
      let reach = (1.0-smoothstep(45.0,130.0,x)) * smoothstep(.15,3.6,x);
      col += vec3f(.86,.94,1.0) * (broad*.60+center*.88) * upper * lower * reach *
             solar.phase.w * (1.42/(1.0+.00125*x*x));
    }
    if (p.x < -2.1) {
      let d = vec3f(p.x+2.5,p.y-.35,max(abs(p.z)-.5,0.));
      col += vec3f(.20,.006,.0015)*solar.phase.w*exp(-dot(d,d)*.40)*smoothstep(2.0,3.5,-p.x);
    }
  }
  if (solar.phase.x > .001) {
    for(var i=0;i<12;i++) {
      let lamp=solar.lamps[i];
      if(lamp.w<=0.){break;}
      let d = lamp.xyz - wp;
      let d2 = dot(d,d);
      if(d2 < 196.0 && d.y > -1.1) {
        let lambert = max(0.0,dot(normal,d) * inverseSqrt(d2+.025));
        let mask = (1.0-smoothstep(40.0,196.0,d2))*smoothstep(-1.1,1.5,d.y);
        col += vec3f(1.0,.53,.205) * (29.0/(2.5+d2)) * lamp.w *
               mask * (.2+.8*lambert) * solar.phase.x * lampTransmission(wp,lamp.xyz);
      }
    }
  }
  return col;
}

// Glass lantern on the seaward end of Porto Vecchio. A single slow rotation
// drives both the flash on the glazing and the beam in the sea air.
const FARO = vec3f(-2051.78,8.40,739.51);
fn faroHeading() -> vec3f {
  let a = solar.weather.z * .44879895;
  return vec3f(cos(a),0.0,sin(a));
}
fn faroLight() -> f32 {
  return max(solar.phase.x,solar.phase.z*.78);
}
// Weather time runs independently of the hour dial. All reflected views
// use the same world-space advection as the primary dome.
fn cloudOrigin() -> vec3f {
  let m=solar.carInv;
  return -(m[3].xyz*mat3x3f(m[0].xyz,m[1].xyz,m[2].xyz));
}
fn lowWind() -> vec2f {return vec2f(14.5,-7.4)*solar.wind.w;}
fn stratusCover(xz:vec2f) -> f32 {
  let q=(xz-lowWind())*.52;
  let a=sin(dot(q,vec2f(.0053,.0021)))+.67*sin(dot(q,vec2f(.0024,-.0077)));
  let b=.41*sin(dot(q,vec2f(.0151,.0043))+.83*a)+.16*sin(dot(q,vec2f(.032,-.017)));
  return smoothstep(-.94,1.25,a+b);
}
fn weatherLight(wp:vec3f) -> f32 {
  let intercept=wp.xz+solar.sun.xyz.xz*max(0.,995.-wp.y)/max(.27,solar.sun.xyz.y);
  return 1.-(.17+.32*solar.zen.w)*stratusCover(intercept);
}
fn cloudRay(d:vec3f) -> vec3f {
  let sec=solar.wind.w;
  // Parallax on the high bank. Project the moving observer onto a
  // curved layer, so an inland climb reveals new gaps at the horizon.
  let p=cloudOrigin();
  let reach=inverseSqrt(.000000009+max(d.y,.0)*max(d.y,.0)*.000000235);
  let shift=p.xz*.10/reach;
  let ray=normalize(d+vec3f(shift.x,min(.23,p.y/reach)*smoothstep(.01,.19,d.y),shift.y));
  // Uniform transport around the azimuth seam, with bounded shear and
  // vertical motion so the original tower shapes survive long sessions.
  let a=sec*.00091+.023*sin(sec*.037+dot(ray,vec3f(5.,8.,-4.)));
  let xz=mat2x2f(cos(a),sin(a),-sin(a),cos(a))*ray.xz;
  let lift=sin(xz.x*13.+xz.y*6.-sec*.087)*.0085+sin(ray.y*15.+sec*.041)*.009;
  return normalize(vec3f(xz.x,ray.y+lift*smoothstep(.012,.18,d.y),xz.y));
}
fn stormBank(d:vec3f,bank:texture_2d<f32>,bs:sampler,lod:f32) -> vec4f {
    let front=solar.zen.w;
    if(front<.001 || d.y<=0. || d.y>.58){return vec4f(0.);}
    // One continuous cylinder, packed as opacity, irradiance and rain veil.
    // Move the lower face faster and give near columns greater parallax.
    let seconds=solar.wind.w;
    let ray=cloudRay(d);
    let az=atan2(ray.x,-ray.z);
    let y=ray.y+.006*sin(az*9.+seconds*.074+ray.y*23.);
    let shear=.00044*seconds+.0023*sin(seconds*.092+ray.y*11.);
    let uv=vec2f(.5+az*.159154943+shear,y/.58);
    let cloud=textureSampleLevel(bank,bs,uv,lod).rgb;
    let mass=max(cloud.r,.004);
    let mu=max(0.,dot(d,solar.sun.xyz));
    let silver=.11*pow(mu,8.)+.63*pow(mu,67.);
    let night=1.-.93*solar.phase.x;
    let light=clamp(cloud.g/mass,0.,1.);
    let warm=vec3f(.48,.31,.183)*silver*(.05+light*light);
    let low=1.-smoothstep(.068,.217,d.y);
    let curtain=cloud.b*low;
    let shade=mix(vec3f(.009,.015,.042),vec3f(.303,.399,.55),light);
    // Filter skylight through the rain shafts below the overhanging lip.
    // Gaps in the cloud reveal warmer air at the far side of the front.
    let backlight=vec3f(.169,.087,.103)*(.35+.65*mu)*low*night;
    let rainAir=mix(solar.hor.rgb,vec3f(.058,.074,.129)*night,.67);
    let horizon=mix(solar.hor.rgb+backlight*.74,rainAir,curtain*.64);
    let bankLight=(shade+warm)*night+solar.glow.xyz*(.03+.19*light)*silver*(1.-solar.weather.x);
    let storm=mix(bankLight,horizon,smoothstep(.0,.94,curtain)*.57);
    let veil=smoothstep(.002,.048,d.y)*(1.-smoothstep(.32,.56,d.y));
    let layer=mix(.4,.98,max(cloud.r,curtain))*veil*smoothstep(.02,.82,front);
    return vec4f(mix(horizon,storm,smoothstep(.024,.102,d.y)*cloud.r),layer);
}
// Clear evening air: dusty blue overhead, peach at the horizon under the sun, dull blue-grey opposite it.
fn atmos(d: vec3f) -> vec3f {
  let h = clamp(d.y, 0.0, 1.0);
  let t = pow(1.0 - h, 5.0);
  let mu = max(dot(d, solar.sun.xyz), 0.0);
  let side = clamp(dot(normalize(d.xz + vec2f(1e-5, 0.0)), normalize(solar.sun.xyz.xz)) * 0.5 + 0.5, 0.0, 1.0);
  var low = mix(vec3f(0.36, 0.4, 0.46), solar.hor.xyz, side);
  low = mix(low, vec3f(0.94, 0.57, 0.3), pow(side, 5.0) * 0.75);
  // a low sun warms its own side only: away from it the horizon turns mauve, then the blue of the earth's shadow
  let eve = (1.0 - smoothstep(0.08, 0.42, solar.sun.xyz.y)) * (1.0 - solar.phase.x);
  let tone = dot(solar.hor.xyz, vec3f(0.3, 0.5, 0.2));
  let belt = smoothstep(0.02, 0.09, h) * (1.0 - smoothstep(0.14, 0.36, h));
  var rim = mix(solar.hor.xyz, tone * vec3f(1.02, 0.83, 1.16), eve * smoothstep(0.985, 0.80, side));
  rim = mix(rim, tone * mix(vec3f(0.63, 0.80, 1.25), vec3f(0.98, 0.88, 1.18), belt), eve * smoothstep(0.86, 0.38, side));
  let turned = eve * smoothstep(0.985, 0.74, side);
  low = mix(low, rim, turned);
  var col = mix(solar.zen.xyz * mix(0.92, 1.2, side), low, t);
  // a band of warmer air in the first few degrees
  col = mix(col, low * mix(vec3f(1.08, 0.98, 0.9), vec3f(0.95, 0.96, 1.04), turned), exp(-h * 9.0) * 0.5);
  col += solar.glow.xyz * (pow(mu, 5.0) * 0.1 + pow(mu, 28.0) * 0.24 + pow(mu, 220.0) * 0.6);
  // By day: deep blue overhead, no poster paint, paler with every step down, and the last few degrees white with the haze that
  // aerial() lays over the land. The sky round the sun is bright far out, the one across from it deeper.
  let grey=dot(solar.zen.xyz,vec3f(.26,.58,.16)); let deep=mix(solar.zen.xyz,vec3f(grey)*vec3f(.66,1.,1.62),.62)*mix(1.50,1.62,side);
  let pale=mix(rim,vec3f(dot(rim,vec3f(.3,.5,.2)))*vec3f(.92,1.,1.09),.50);
  let daylightSky=mix(mix(deep,rim*vec3f(.72,.86,.98),pow(1.0-h,3.1)*.92),pale*1.04,exp(-h*11.0)*.80)
    +solar.glow.xyz*(pow(mu,4.0)*.055+pow(mu, 18.0) * .14 + pow(mu, 210.0) * .6);
  return mix(col,daylightSky,solar.phase.y);
}

// The dome was marched once, in the light of one evening. What the sun gave a cloud then is warm, what the sky gave it is blue: that
// tells the two apart again. The second knows how high a place lies and how deep in a fold, the first which side is which. So the
// clouds can be lit anew by the sun of this hour: white tops at noon over grey flat bases, a golden flank at either end of the day.
/** The thinnest veils were smeared up the dome by the march. They stay, as a breath, and the towers keep a firm edge. */
fn cloudShare(c:vec4f) -> f32 {return c.a*mix(.25,1.,smoothstep(.10,.52,c.a));}
fn cloudLit(c:vec4f,d:vec3f) -> vec3f {
  if(c.a<.002){return vec3f(0.);}
  let L=solar.sun.xyz; let warm=max(0.,.206*c.r-.188*c.b)/c.a; let sky=max(0.,2.5*c.b/c.a-3.59*warm);
  let evening=1.-exp(-7.*warm); let high=smoothstep(.56,1.30,sky);
  // where that evening's sun stood, against where the sun is now, both as the wind has turned the dome
  let turn=solar.wind.w*.00091; let now=mat2x2f(cos(turn),sin(turn),-sin(turn),cos(turn))*normalize(L.xz+vec2f(1e-5,0.));
  let same=.5+.5*dot(now,vec2f(-.9063,.4226));
  let flank=mix((1.-.86*evening)*(.30+.70*high),evening*(.55+.45*high),smoothstep(.12,.88,same));
  let sun=mix(flank,.10+.90*high*(.40+.60*flank),smoothstep(.12,.80,L.y)*.82);
  let mu=max(0.,dot(d,L)); let rim=pow(mu,10.)*(1.-c.a)*2.2+pow(mu,5.)*.22;
  var o=solar.suncol.xyz*(sun*.36+rim*.30)+solar.skyamb.xyz*(.14+.36*sky)+solar.gndamb.xyz*(1.-high)*.20;
  // The thin veils far above the cumulus stay a breath on the blue.
  o*=mix(.58,1.,smoothstep(.10,.42,c.a));
  // kilometres of air before them, the more the lower they stand
  let reach=-900.*d.y+sqrt(810000.*d.y*d.y+3062.9); let far=1.-exp(-max(reach-3.2,0.)*.062);
  o=mix(o,atmos(normalize(vec3f(d.x,max(d.y,.02),d.z))),far);
  let lum=dot(c.rgb,vec3f(.26,.62,.12))/c.a;
  o=mix(o,vec3f(.013,.026,.060)*(lum/(.42+lum)),solar.phase.x);
  return mix(o,vec3f(.19,.235,.293)*(lum/(.54+lum))*(1.-.91*solar.phase.x),solar.weather.x)*cloudShare(c);
}

// Optical depth along a segment of an exponential atmosphere.
fn columnDensity(h0:f32,h1:f32,H:f32)->f32 {
  let dh=abs(h1-h0)/H;
  let k=select((1.-exp(-dh))/max(dh,.0001),1.-.5*dh,dh<.002);
  return exp(-min(h0,h1)/H)*k;
}
fn weatherRayAt(p:vec2f)->f32 {
  if(solar.grid.w<.5){return solar.weather.x;}
  let raw=(p-solar.grid.xy)*solar.grid.z;
  let outside=max(max(-raw.x,raw.x-11.),max(-raw.y,raw.y-8.));
  let edge=smoothstep(0.,4.5,outside);
  return mix(weatherAt(p).x,solar.weather.x*.72,edge);
}
// Three independent optical depths. Clean Mediterranean air stays crisp across
// valley hills while storm fronts build genuine 3D orographic cloud-base mist.
fn airDepth(cam:vec3f,wp:vec3f,dist:f32)->vec3f {
  let h0=max(0.,cam.y); let h1=max(0.,wp.y);
  let path=max(dist-12.,0.);
  let molecular=.000034*path*columnDensity(h0,h1,8200.);
  let humid=clamp(solar.weather.x*.75+solar.phase.z*.65,0.,1.);
  // Low marine aerosol layer. Integrate along the whole ray so a
  // mountain emerging above the inversion keeps its silhouette when the
  // camera climbs. In a storm the existing rain and fog take over.
  let light=smoothstep(.015,.31,solar.sun.y)*(1.-solar.phase.x);
  let marine=.00005*light*(1.-humid)*columnDensity(h0,h1,175.);
  // The haze of a warm day fills the basins and the shore and thins out towards the ridges: every chain of hills stands
  // a shade paler than the one before it, while two summits still see each other clearly.
  let basin=mix(.00025,.00008,humid)*mix(.50,1.,smoothstep(260.,2200.,path))*light*columnDensity(h0,h1,460.);
  let salt=path*(mix(.000012,.000034,humid)*columnDensity(h0,h1,1480.)+marine+basin);
  let fog=max(0.,solar.phase.z-.44*solar.weather.x);
  var water=path*.0062*fog*(.26+.74*columnDensity(h0,h1,820.));
  let d=(wp-cam)/max(.001,dist);
  var meanRain=solar.weather.x;
  if(solar.grid.w>.5 && path>.0){
    let knots=array<f32,8>(180.,520.,1080.,2040.,3800.,6900.,12800.,60000.);
    var a=0.; var first=weatherRayAt(cam.xz); var z=h0; var weighted=0.;
    for(var i=0u;i<8u;i++){
      let b=min(path,knots[i]);
      let pos=cam+d*b; let y=max(pos.y,0.);
      let rain=weatherRayAt(pos.xz);
      let seg=b-a;
      water+=.000185*(first+rain)*seg*(.46+.54*columnDensity(z,y,1250.));
      weighted+=.5*(first+rain)*seg;
      if(b>=path){break;}
      a=b; z=y; first=rain;
    }
    meanRain=weighted/max(path,1.);
  }else{
    water+=path*.00037*solar.weather.x*(.46+.54*columnDensity(h0,h1,1250.));
  }
  // Compress deep-storm saturation so mountain ridges at 3..9 km keep wet
  // dark rock/forest structure instead of flattening into 2D grey cutouts,
  // while 3D wind-drifting orographic cloud wisps hug saddles and gullies.
  water=water/(1.+.52*water);
  let wetActive=clamp(max(meanRain,fog*1.15),0.,1.);
  if(wetActive>.04 && path>90.){
    let drift=lowWind()*.038;
    let span=min(path,9600.);
    var cloudMist=0.;
    for(var j=0;j<5;j++){
      let f=(f32(j)+.5)*.2;
      let t=span*f;
      let p=cam+d*t;
      let q=(p.xz-drift)*.00145;
      let w1=sin(q.x*1.7+q.y*1.3)+.64*sin(q.x*3.7-q.y*2.9)+.36*sin(q.y*6.8+q.x*2.4);
      let wisp=smoothstep(.18,.92,w1);
      let saddleBand=smoothstep(340.,640.,p.y+95.*w1)*(1.-smoothstep(860.,1240.,p.y));
      let valleyCondense=(1.-smoothstep(140.,360.,p.y-35.*w1))*wisp;
      cloudMist+=(saddleBand*wisp*.72+valleyCondense*.34)*(span*.2);
    }
    water+=wetActive*cloudMist*.00024/(1.+.00022*cloudMist);
  }
  // Cool air follows the Sinj basin at dawn.
  let dawn=smoothstep(4.1,6.24,solar.sun.w)*(1.-smoothstep(7.02,9.45,solar.sun.w));
  if(dawn>.001 && dist>12. && min(h0,h1)<350.){
    let travel=lowWind()*.027;
    let span=min(path,2400.);
    var mist=0.;
    for(var i=0;i<6;i++){
      let len=clamp(span-400.*f32(i),0.,400.);
      let p=cam+d*(400.*f32(i)+.5*len);
      let q=p.xz-travel;
      let roll=sin(q.x*.019+q.y*.027)+.64*sin(.039*q.x-.014*q.y)+.38*sin(q.y*.078+.018*q.x);
      let valley=smoothstep(-6600.,-5900.,p.z)*(1.-smoothstep(-2200.,-1500.,p.z));
      let low=valley*(1.-smoothstep(238.,307.,p.y-12.*roll))*smoothstep(1100.,1900.,p.x)*(1.-smoothstep(4400.,5200.,p.x));
      mist+=low*(.79+.24*roll)*len;
    }
    water+=dawn*mist*.00082;
  }
  return vec3f(molecular,salt,water);
}
fn hazeAmount(cam:vec3f,wp:vec3f,dist:f32)->f32 {
  return 1.-exp(-dot(airDepth(cam,wp,dist),vec3f(1.)));
}
// Sun behind, rain ahead: light turned back by the drops at 42 degrees, once more and fainter at 51.
fn rainbow(d:vec3f,cam:vec3f) -> vec3f {
  if((solar.grid.w<.5&&solar.weather.y<.12)||solar.phase.x>.5||solar.sun.xyz.y>.70||solar.sun.xyz.y<.02){return vec3f(0.);}
  let away=dot(d,-solar.sun.xyz);
  if(away<.57||away>.80){return vec3f(0.);}
  let there=select(solar.weather.y*.85,weatherAt(cam.xz+d.xz*1500.).x,solar.grid.w>.5);
  let k=smoothstep(.18,.62,there)*(1.-smoothstep(.40,.92,solar.weather.x))*(1.-solar.phase.x*2.);
  if(k<.004){return vec3f(0.);}
  let a=acos(away)*57.29578;
  let e=(vec3f(a)-vec3f(42.05,41.25,40.45))/vec3f(.62,.60,.66);
  let g=(vec3f(a)-vec3f(50.6,51.9,53.2))/vec3f(1.,1.,1.1);
  let first=exp(-e*e); let second=exp(-g*g);
  // Inside the bow the whole sky is a shade brighter, between the two a shade darker.
  let inner=.10*smoothstep(41.,38.5,a);
  return (first+second*.26+vec3f(inner))*solar.suncol.xyz*.052*k;
}
// A common radiance at the vanishing point of water, land and the dome.
fn distantAir(d:vec3f)->vec3f {
  let lifted=normalize(vec3f(d.x,max(.0015,d.y+.036*smoothstep(-.055,.01,d.y)),d.z));
  let clear=atmos(lifted);
  let overcast=mix(solar.hor.xyz,solar.zen.xyz,smoothstep(-.045,.25,d.y)*.78);
  return mix(mix(clear,overcast,solar.zen.w*.88),solar.hor.xyz,solar.phase.z*.84);
}
fn aerial(col: vec3f, cam: vec3f, wp: vec3f) -> vec3f {
  let v=wp-cam; let dist=length(v);
  let d=v/max(dist,.001);
  let air=airDepth(cam,wp,dist);
  let day=smoothstep(.02,.40,solar.sun.y)*(1.-solar.phase.x);
  let mu=clamp(dot(d,solar.sun.xyz),-.999,.999);
  let scatter=1.-smoothstep(.36,1.,solar.zen.w);
  // Blue is scattered out first. Most of what hangs over a warm coast is larger than that, salt, dust and water, and takes
  // every colour alike: distance turns pale, not blue.
  let spectrum=mix(vec3f(1.),vec3f(.52,.84,1.46),day*scatter);
  let optical=air.x*spectrum+air.y*mix(vec3f(1.),vec3f(.84,.96,1.12),day*scatter)+vec3f(air.z);
  let trans=exp(-optical);
  let horizon=distantAir(d);
  let ray=vec3f(.58,.77,.98)*(.86+.18*mu*mu);
  // Bounded forward lobe of sea salt (Henyey-Greenstein, g = .72).
  // Scale by aerosol optical depth below, not by total scene distance.
  let phaseBase=1.5184-1.44*mu;
  let forward=.4816/(phaseBase*sqrt(phaseBase));
  let sunLobe=pow(max(mu,0.),6.);
  let mie=mix(vec3f(.84,.91,.98),vec3f(1.14,1.02,.87),sunLobe)
         +solar.glow.xyz*(.092*forward*day*scatter);
  let wetTint=mix(vec3f(.93,.96,1.01),vec3f(1.03,1.01,.98),pow(max(mu,0.),3.));
  let airColour=(ray*air.x+mie*air.y+wetTint*air.z)/max(.000001,air.x+air.y+air.z);
  let clear=mix(vec3f(1.),airColour,scatter*(.38+.62*day));
  let source=horizon*mix(clear,vec3f(1.),smoothstep(.45,2.95,air.x+air.y+air.z));
  var result=col*trans+source*(1.-trans);
  // Truncate only after the optically thin part of the view. There are
  // no finite mesh edges or half-submerged strips against the sky.
  result=mix(result,horizon,smoothstep(18500.,32400.,dist));
  return result+rainbow(d,cam)*smoothstep(220.,1500.,dist);
}
fn domeUV(d: vec3f) -> vec2f {
  let az = atan2(d.x, -d.z) / 6.28318530718 + 0.5;
  let el = asin(clamp(d.y, 0.0, 1.0));
  return vec2f(az, sqrt(el / 1.57079632679));
}
fn skyWithClouds(d: vec3f, dome: texture_2d<f32>, s: sampler, lod: f32) -> vec4f {
  let c = textureSampleLevel(dome, s, domeUV(cloudRay(d)), lod);
  var base=atmos(d)*(1.-cloudShare(c))+cloudLit(c,d);
  if(solar.zen.w>.001){
    let breakLight=pow(max(0.,dot(d,solar.sun.xyz)),14.);
    let blue=vec3f(.082,.117,.193)*(1.-.91*solar.phase.x);
    base=mix(base,blue*(.92+c.a*.45)+solar.glow.xyz*breakLight*.54,solar.zen.w*smoothstep(.025,.21,d.y));
  }
  // Fog takes the lower sky with it. Overhead it thins and the clouds come through.
  base=mix(base,solar.hor.xyz*mix(.94,1.10,smoothstep(0.,.16,d.y)),solar.phase.z*(1.-.62*smoothstep(.10,.62,d.y)));
  return vec4f(base,c.a);
}


fn shadowAnchor() -> f32 { return 0.0; }
fn shadowTap(map: texture_depth_2d, s: sampler_comparison, uv: vec2f, z: f32) -> f32 { return textureSampleCompareLevel(map, s, uv, z); }
fn stillShadow(wp: vec3f, m: mat4x4f, map: texture_depth_2d, s: sampler_comparison, radius: f32) -> f32 {
  let sc = m * vec4f(wp, 1.0);
  let p = sc.xyz / sc.w;
  let uv = vec2f(p.x * 0.5 + 0.5, 0.5 - p.y * 0.5);
  if (uv.x <= 0.001 || uv.x >= 0.999 || uv.y <= 0.001 || uv.y >= 0.999 || p.z >= 1.0) { return 1.0; }
  let texel = radius / vec2f(textureDimensions(map));
  var off = array<vec2f, 8>(
    vec2f(-0.326, -0.406), vec2f(-0.840, -0.074), vec2f(-0.696, 0.457), vec2f(-0.203, 0.621),
    vec2f(0.962, -0.195), vec2f(0.473, -0.480), vec2f(0.519, 0.767), vec2f(0.185, -0.893));
  var sum = 0.0;
  for (var i = 0; i < 8; i++) { sum += shadowTap(map, s, uv + off[i] * texel, p.z - 0.0006); }
  return sum / 8.0;
}
// The cars' own map, sharp where a wheel meets the road and softer along the shadow.
fn carShadow(wp: vec3f, m: mat4x4f, map: texture_depth_2d, s: sampler_comparison) -> f32 {
  let sc = m * vec4f(wp, 1.0);
  let uv = vec2f(sc.x * 0.5 + 0.5, 0.5 - sc.y * 0.5);
  if (uv.x <= 0.002 || uv.x >= 0.998 || uv.y <= 0.002 || uv.y >= 0.998 || sc.z >= 1.0 || sc.z <= 0.0) { return 1.0; }
  let z = sc.z - 0.0007;
  var sum = 0.0;
  for (var i = 0; i < 8; i++) {
    let a = f32(i) * 2.39996;
    let q = sqrt((f32(i) + 0.5) / 8.0) * 0.0016;
    sum += shadowTap(map, s, uv + vec2f(cos(a), sin(a)) * q, z);
  }
  return sum / 8.0;
}
fn sunAt(wp: vec3f, radius: f32, smat: mat4x4f, smap: texture_depth_2d, sh: sampler_comparison, wmat: mat4x4f, wmap: texture_depth_2d, cmat: mat4x4f, cmap: texture_depth_2d) -> f32 {
  // the town has one map, the coast road east of it another
  var a = 1.0;
  if (false) { a = stillShadow(wp, smat, smap, sh, radius); } else { a = stillShadow(wp, cmat, cmap, sh, radius); }
  if (a <= 0.0) { return 0.0; }
  return a * carShadow(wp, wmat, wmap, sh);
}
