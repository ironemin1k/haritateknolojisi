// Blades take their colour from the mean of the turf scans beneath them.
@group(1) @binding(0) var<storage,read> blades: array<Plant>;
struct V {
  @builtin(position) pos: vec4f,
  @location(0) wp: vec3f,
  @location(1) n: vec3f,
  @location(2) c: vec3f,
  @location(3) up: f32,
  @location(4) @interpolate(flat) sky: vec3f,   // soaked, white, open sun
  @location(5) @interpolate(flat) home: vec4f,  // the ground it stands on, for light.wgsl
};
fn h1(n:f32) -> f32 {return fract(sin(n*127.1)*43758.5453);}
fn blade(i:u32,vertex:u32,number:u32,segments:u32,spread:f32,wide:f32) -> V {
  let b=blades[i];
  let w=b.w;
  let tall=f32((w>>21u)&1023u)/1023.*2.; let seed=f32((w>>11u)&1023u)/1023.; let lush=f32(w&2047u)/2047.;
  let per=segments*2u+1u;
  let k=vertex/per; let q=vertex%per;
  let f=f32(k)+seed*97.;
  // The sparse grid uses wider tufts. The seed and width follow the grid.
  let outer=f32(w>>31u);
  let a=h1(f)*6.2832; let r=sqrt(h1(f+3.1))*spread*mix(1.,2.4,outer);
  // A tuft opens from its middle: every blade leans away from it, the outer ones almost to the ground.
  let face=a+(h1(f+7.7)-.5)*1.7;
  // Roots stay fixed in world coordinates so blades never slide across terrain as the camera approaches.
  let range=distance(b.p,frame.lodEye.xyz);
  let seat=floor(f32(k)/3.)+seed*83.;
  let phi=h1(seat+1.3)*6.2832;
  let centre=vec2f(cos(phi),sin(phi))*sqrt(h1(seat+2.3))*spread;
  let fan=vec2f(cos(a),sin(a))*r;
  let root=b.p.xz+mix(centre+fan*.17,fan,outer*.62);
  // A wheel has been here: the blades lie down the way it rolled. In mud none stand.
  let rolled=printAt(root,1.); let flat_=clamp(max(rolled.z,rolled.y)*1.15,0.,1.); let mire=mireAt(root).x;
  // Two storeys: a dense foot of short broad leaves, and above it the thin stalks that alone made a meadow look combed.
  let stalk=smoothstep(.60,.66,h1(seat+5.9)*.55+h1(f+6.3)*.45);
  let sod_=sod(root,.12);
  let height=.34*tall*(.62+.76*sod_.z)*mix(.46+.34*h1(f+11.3),.80+.62*h1(f+11.3),stalk)*(1.-.80*flat_)*smoothstep(.20,.09,mire+(h1(f+4.4)-.5)*.10);
  // quads up the blade, one triangle at the tip
  let side=select(f32(q&1u)*2.-1.,0.,q==segments*2u);
  let t=f32(q/2u)/f32(segments);
  let dir=vec2f(cos(face),sin(face));
  // A gust has a metre-scale footprint. Sampling the finest noise mip at
  // travelling speed made neighbouring blades switch direction independently.
  let time=solar.wind.z; let blow=solar.wind.xy; let air=airAt(root);
  let far=distance(root,frame.eye.xz);
  let fine=1.-smoothstep(18.,82.,range);
  let wind=air.x*(.83+.17*air.x);
  let gust=textureSampleLevel(noiseMap,smp,root/43.-blow*time*.058,3.4).xy-.5;
  let gustPhase=time*2.36-dot(root,blow)*1.63+gust.y*1.4;
  let wave=sin(gustPhase);
  let flex=.81+.32*h1(f+8.3);
  let push=wind*flex*(.65+.78*gust.x+.227*wave);
  let load=dir*mix(.42+1.15*h1(f+5.),.10+.44*h1(f+5.),stalk)*mix(.62,1.15,r/max(spread,.01))+blow*push+vec2f(-blow.y,blow.x)*(.32*gust.y*wind);
  // Circular arc, with an elastic limit. Integrate the tangent over
  // the length of the blade. The tip can bend but cannot invert into soil.
  // sinc and (1-cos)/x² on [0,1.86], with a well-defined limit at zero.
  let arc=load*inverseSqrt(1.+.29*dot(load,load));
  let u=dot(arc,arc)*t*t;
  let rise=1.+u*(-.16666667+u*(.008333333+u*(-.000198413+u*.000002756)));
  let reach=.5+u*(-.04166667+u*(.001388889-u*.000024802));
  let extent=height*t;
  var ground=landAt(root)+(b.p.y-landAt(b.p.xz))+rolled.x;
  var pos=root;
  if(range<16.){
    let seated=raised(vec3f(root.x,landAt(root),root.y));
    let weight=1.-smoothstep(9.,16.,range);
    ground=mix(ground,seated.y,weight);
    pos=mix(pos,seated.xz,weight);
  }
  let across=vec3f(-dir.y,0.,dir.x);
  let pxWide=min(wide*2.35,max(wide,far/max(200.,frame.opts.y)*.46));
  let taper=pxWide*mix(1.35,.70,stalk)*mix(1.,2.1,outer)*(1.-t*t*.92)*smoothstep(.0,.095,height);
  let offset=arc*(extent*t*reach)+across.xz*side*taper*(.64+.32*h1(f+2.1));
  let p=vec3f(pos.x+offset.x,ground-.026+extent*rise,pos.y+offset.y);
  var v:V;
  v.pos=frame.vp*vec4f(p,1.);
  v.wp=p; v.up=t;
  // Weather hardly changes along a tuft: ask once for every blade.
  let wet=weatherAt(root).y;
  // Snow bends the tips first; hoar whitens them on a clear freezing morning.
  v.sky=vec3f(wet,clamp(max(whiteAt(ground)*1.2,.42*frostAt(ground)*(1.-wet)*smoothstep(.45,.05,solar.sun.y)),0.,1.),0.);
  let foot=vec3f(root.x,ground,root.y);
  v.sky.z=mountainSun(foot)*weatherLight(foot);
  settle(foot,v.sky.z); v.home=home;
  // Face the same side of a two-sided blade throughout its bend.
  // Reversing a normal by sign(n.y) at vertical caused a full sun/shade
  // transition in one frame. Distant blades share the turf normal.
  let slope=arc*t;
  let n=normalize(vec3f(-dir.x,dot(slope,dir),-dir.y));
  let e=textureSampleLevel(landNormal,edgeSmp,landUV(root),0.).xy*2.-1.;
  let g=vec3f(e.x,sqrt(max(.004,1.-dot(e,e))),e.y);
  v.n=normalize(mix(g,n,.12+.165*fine)+across*side*(.05+.09*fine));
  let tone=textureSampleLevel(noiseMap,smp,root/247.,0.);
  let dry=smoothstep(.50,.12,lush+(tone.y-.5)*.4+(h1(f+2.)-.5)*.22+.20*(.5-stalk));
  let meadow=textureSampleLevel(groundMap,smp,root/3.,0,10.).rgb*meadowTint(tone,lush);
  let hay=textureSampleLevel(groundMap,smp,root/3.,2,10.).rgb*HAY;
  let turf=textureSampleLevel(groundMap,smp,root/3.,1,10.).rgb*vec3f(.50,.50,.32)*(.8+.36*tone.x);
  var c=mix(meadow,hay,dry*.80);
  c=mix(c,turf,smoothstep(880.,1420.,ground)*.86);
  let kind=w&2047u;
  if(kind==2041u){                                                    // wheat: gold with heavy ears, green in spring
    c=mix(vec3f(.315,.243,.113),vec3f(.10,.20,.04),clamp(frame.season.x*1.1+frame.season.w*.5,0.,1.))*(.8+.4*tone.x);
    v.c=c*(.80+.4*h1(f+13.))*mix(.62,1.45+.35*step(.7,t),t); return v;
  }
  if(kind==2045u){                                                    // lavender: grey foot, violet spikes
    let bloom=1.-clamp(frame.season.y+frame.season.w+frame.season.x*.4,0.,1.);
    v.c=mix(vec3f(.15,.17,.10),mix(vec3f(.17,.18,.12),vec3f(.24,.13,.52),bloom),smoothstep(.35,.7,t))*(.75+.5*h1(f+13.)); return v;
  }
  let grey=dot(c,vec3f(.3,.59,.11));
  c=sodTint(c,vec3f(sod_.xy,.5));
  c=sward(mix(vec3f(grey)*vec3f(1.05,1.,.82),c,.62)*mix(vec3f(.70,.80,.68),vec3f(1.16,1.00,.80),stalk),ground);
  let dried=parched(root,lush,ground); c=strawed(c,clamp(dried*1.05+(h1(seat+9.1)-.5)*.5,0.,.86))*mix(1.,1.28,dried);
  let bladeTone=mix(vec3f(.84,1.,.84),vec3f(1.10,1.02,.95),h1(seat+7.4))*(.78+.44*h1(seat+3.9));
  v.c=c*mix(vec3f(1.),bladeTone,fine)*(.82+.36*h1(f+13.))*mix(.80-.22*fine,1.10+.14*fine,t);
  v.c*=1.+side*fine*.09;
  return v;
}
@vertex fn vsNear(@builtin(instance_index) i:u32,@builtin(vertex_index) v:u32) -> V {return blade(i,v,18u,3u,.20,.0040);}
@vertex fn vsFar(@builtin(instance_index) i:u32,@builtin(vertex_index) v:u32) -> V {return blade(i,v,20u,1u,.52,.019);}
@fragment fn fs(u:V) -> @location(0) vec4f {
  // A blade is thinner than a pixel. Its samples ask beyond its edge, where height and colour run out of their range: black dots in the meadow.
  var v=u; v.up=clamp(u.up,0.,1.); v.c=max(u.c,vec3f(.002));
  home=v.home;
  let L=solar.sun.xyz; let V_=normalize(frame.eye.xyz-v.wp);
  let n=normalize(v.n);
  let above=v.wp+vec3f(0.,.05,0.);
  let sun=leafSun(above,n,v.sky.z)*carShadow(above,frame.wmat,carMap,cmp);
  let ao=mix(.26,1.,smoothstep(.0,.9,v.up));
  let through=(pow(clamp(dot(V_,-L)*.5+.5,0.,1.),5.)*1.25+.10)*v.up;
  let wet=v.sky.x;
  let shine=pow(clamp(dot(n,normalize(L+V_)),0.,1.),28.)*(.05+.2*wet)*v.up;
  var c=v.c*(solar.suncol.xyz*sun*(clamp(dot(n,L)*.85+.15,0.,1.)*.9*ao+through*vec3f(.9,.95,.4))+skyLight(n,ao)*1.1+localLight(v.wp,n));
  c+=solar.suncol.xyz*sun*shine*.35;
  c=mix(c,vec3f(.7,.74,.8)*(solar.skyamb.xyz+solar.suncol.xyz*sun*.5),v.sky.y*v.up);
  return finish(c,v.wp);
}
