// The native simulation supplies world transforms to the same instance streams
// for the colour pass, reflections and the moving shadow map.
import * as THREE from 'three/webgpu';
import { wgslFn, attribute, varying, screenCoordinate } from 'three/tsl';
import { Mesher, builtMaterial, MAT } from './mesher.js';
import { leaves, tone, boulder } from './clutter.js';
import { rng } from '../core/math.js';

const transform = wgslFn(`
fn farmPlace(p:vec3f, pos:vec4f, q:vec4f, size:vec4f, normal:bool)->vec3f {
  let v=select(p*size.xyz,p/max(size.xyz,vec3f(.0001)),normal);
  let rotated=v+2.0*cross(q.xyz,cross(q.xyz,v)+q.w*v);
  return select(pos.xyz+rotated,normalize(rotated),normal);
}`);
// Ordered coverage keeps the depth attachment and motion blur correct.
// The shadow caster retains its full silhouette.
const canopy = wgslFn(`
fn canopy(col:vec4f, pixel:vec2f, coverage:f32)->vec4f {
  let noise=fract(52.982 * fract(dot(floor(pixel),vec2f(.06711056,.00583715))));
  if (noise>coverage) { discard; }
  return col;
}`);
// The plank pool includes dry crates and timber recovered from the water.
const soaked = wgslFn(`
fn soaked(col:vec4f, dry:f32)->vec4f {
  return vec4f(col.rgb*mix(vec3f(.38,.32,.265),vec3f(1.),dry),col.a);
}`);
const timber = [.31,.169,.067], end = [.47,.295,.142], iron = [.104,.102,.095];
const honey = [.58,.32,.122], dark = [.185,.092,.036];
const citrus = [[.94,.187,.006],[.91,.118,.005],[.94,.251,.008]];
function plank(m) {
  // End grain and bright torn fibres are exposed where the split runs.
  const a = [[-.50,-.5,-.5],[-.46,.5,-.5],[-.51,.5,.5],[-.49,-.5,.5]];
  const b = [[.51,-.5,-.5],[.46,.5,-.5],[.49,.5,.5],[.50,-.5,.5]];
  for(let i=0;i<4;i++)m.face([a[i],a[(i+1)%4],b[(i+1)%4],b[i]],i===1?timber:dark,MAT.wood);
  m.face(a.reverse(),end,MAT.wood);m.face(b,end,MAT.wood);
}
function rail(m) {
  for(const side of [-1,1]){
    const x=1.524*side;
    m.box(x,-.21,0,.146,1.34,.146,dark,MAT.wood,{bottom:true});
    m.box(x,1.13,0,.153,.031,.153,end,MAT.wood);
    m.box(x,.91,0,.151,.073,.151,iron,MAT.metal);
    m.box(x,.994,0,.15,.078,.15,[.836,.757,.526],MAT.paint);
  }
  for(const y of [.34,.81]){
    m.box(0,y,.10,3.18,.137,.079,timber,MAT.wood,{bottom:true});
    m.box(0,y+.132,.10,3.18,.012,.081,end,MAT.wood);
    for(const side of [-1,1])m.box(side*1.525,y+.05,.139,.031,.031,.012,iron,MAT.metal);
  }
}
function orange(m,x,y,z,c) {
  const phase=31*x+79*z+61*y;
  m.push([x,y,z],phase,1+.04*Math.sin(phase));
  // Shared latitude rings, continuous normals and a shallow stem recess.
  const n=14, base=m.count;
  for(let j=0;j<=8;j++){
    const angle=(j-4)*Math.PI/8, r=Math.cos(angle), h=Math.sin(angle);
    const tint=tone(c,.91+.09*h-.23*(j===8));
    for(let i=0;i<=n;i++){
      const phi=i*2*Math.PI/n, u=r*Math.cos(phi), v=r*Math.sin(phi);
      const ripple=1+.016*Math.cos(5*phi)*h*h;
      m.vertex({x:.076*u*ripple,y:.073*h-(j===8?.009:0),z:.076*v*ripple},
        {x:u,y:h,z:v},tint,MAT.citrus,i/n,j/10);
      if(i===n || j===8) continue;
      const k=base+j*(n+1)+i;
      if(j!==0)m.index.push(k,k+n+1,k+1);
      if(j!==7)m.index.push(k+1,k+n+1,k+n+2);
    }
  }
  m.rod([0,.063,0],[.004,.081,.002],.006,[.093,.086,.009],MAT.wood);
  m.face([[0,.074,0],[.023,.08,.011],[.046,.069,.004],[.021,.077,-.01]],[.049,.126,.008],MAT.paint);
  m.pop();
}
function sapling(m) {
  const rand=rng(8145), bark=[.135,.071,.032], green=[.047,.132,.017];
  m.rod([0,-.22,0],[-.055,.76,.03],.195,bark,MAT.wood);
  m.rod([-.055,.71,.03],[.12,1.54,.01],.142,timber,MAT.wood);
  for(let j=0;j<7;j++){
    const a=j*2.40, r=j===6?.12:.72+rand()*.22;
    const x=r*Math.cos(a), z=r*Math.sin(a);
    const y=j===6?2.86:1.88+rand()*.61;
    m.rod([0,.82+j*.071,0],[x*.68,y-.62,z*.68],.091,bark,MAT.wood);
    m.rod([x*.68,y-.65,z*.68],[x,y+.11,z],.047,timber,MAT.wood);
    m.rod([x*.68,y-.65,z*.68],[x-.33*z,y-.17,z+.33*x],.039,bark,MAT.wood);
    leaves(m,rand,x,y-.16,z,.76,.66,.74,100,.315,tone(green,.63+rand()*.22));
    leaves(m,rand,x,y+.19,z,.79,.69,.78,115,.276,tone(green,1+rand()*.37));
    for(let k=-1;k<=1;k++){
      const b=a+k*.97, d=.42+rand()*.25;
      orange(m,x+d*Math.cos(b),y-.52+rand()*.56,z+d*Math.sin(b),citrus[k+1]);
    }
  }
}
function crate(m) {
  m.setWear(.24,1);
  m.box(0,.01,0,1,.062,.74,timber,MAT.wood,{bottom:true});
  for(const x of [-.432,.432])for(const z of [-.31,.31])
    m.box(x,.045,z,.074,.533,.068,timber,MAT.wood);
  for(const s of [-1,1]) {
    for(let i=0;i<4;i++){
      m.box(0,.08+i*.128,s*.357,.98,.104,.05,i%2?end:honey,MAT.wood,{bottom:true});
      m.box(s*.478,.08+i*.128,0,.05,.104,.68,i%2?end:honey,MAT.wood,{bottom:true});
      for(const x of [-.432,.432])m.box(x,.123+i*.128,s*.383,.015,.015,.006,iron,MAT.metal);
    }
    m.box(0,.183,s*.384,.38,.218,.015,[.87,.74,.45],MAT.paint);
    for(let i=-1;i<2;i++)m.box(i*.10,.21,s*.396,.10,.165,.015,[[.16,.20,.035],[.93,.90,.80],[.16,.20,.035]][i+1],MAT.paint);
  }
  m.box(0,.295,0,.87,.138,.62,[.32,.086,.006],MAT.wood);
  for(let i=0;i<5;i++)for(let j=0;j<4;j++)
    orange(m,(i-2)*.159,.508+Math.sin(i*7+j*2)*.018,(j-1.5)*.152,citrus[(i+j)%3]);
  for(let i=0;i<4;i++) for(let j=0;j<2;j++)
    orange(m,(i-1.5)*.16,.624,(j-.5)*.158,citrus[(i+j*2)%3]);
}
function pennant(m){
  const pine=[.012,.095,.098],sun=[.98,.42,.026],linen=[.96,.87,.6];
  m.rod([0,-.2,0],[0,2.76,0],.034,dark,MAT.wood);
  for(const y of [.19,.40,.61])m.rod([0,y,0],[0,y+.105,0],.04,linen,MAT.paint);
  // Narrow, curved two-sided fabric with a pair of uphill chevrons.
  const bands=[[0,pine],[.07,sun],[.14,pine],[.32,linen],[.40,pine],[.51,linen],
    [.59,pine],[.80,sun],[.92,pine],[1,null]];
  function at(t,k){
    const j=(k>2 && k<7)?1-Math.abs(t*2-1):0;
    const y=.95+bands[k][0]*1.75+.17*j-.12*t*t;
    return [.067*Math.sin(5*t+y),y,.012+t*(.53+.05*Math.sin(3*y))];
  }
  for(let j=0;j<bands.length-1;j++)for(let i=0;i<8;i++){
    const a=i/8,b=(i+1)/8;
    const quad=[at(a,j),at(b,j),at(b,j+1),at(a,j+1)];
    m.face(quad,bands[j][1],MAT.cloth);
    m.face(quad.reverse(),bands[j][1],MAT.cloth);
  }
}
// Folded oak blade with alternating lobes, a raised midrib and a petiole.
// One indexed mesh serves both settled and windborne leaves.
function oakLeaf(m) {
  const rib=i=>[-.65+.29*i,.017+.054*((i-2)/2)**2,.0];
  const tip=(i,side)=>{
    const [x,y]=rib(i);
    return [x,y+.051+.024*Math.sin(i*1.34+side),side*.329];
  };
  for(let i=0;i<4;i++)for(const side of [-1,1]){
    const face=[rib(i),tip(i,side),tip(i+1,side),rib(i+1)];
    m.face(side>0?face:face.reverse(),tone([.324,.162,.048],side>0?.94:.77),MAT.cloth);
  }
}
const litterColour=wgslFn(`
fn litterColour(col:vec4f, seed:f32, blade:vec3f)->vec4f {
  let t=fract(seed);
  let x=blade.x+.49;
  let y=blade.z-.014*sin(5.8*x+3.*t)*max(0.,x);
  let edge=abs(y);
  let lobe=5.5*x-.37*edge+.11*sign(y)+.19*t;
  let outline=pow(max(0.,4.*x*(1.-x)),.68)*(.214+.084*x)*(.82+.19*cos(6.283*lobe));
  let rachis=.0095-.006*x;
  let limit=max(rachis,outline);
  if(edge>limit || x>1.) { discard; }
  let vein=abs(fract(lobe-1.04*edge+.5)-.5);
  let filaments=1.-smoothstep(.0,.038,vein);
  let mottled=sin(48.*x+sin(86.*y)+38.*t)*sin(39.*y+6.*x);
  let margin=smoothstep(.68,1.,edge/max(.001,limit));
  let age=fract(t*7.73);
  let bronze=mix(vec3f(.24,.153,.069),vec3f(.76,.302,.078),smoothstep(.04,.56,t));
  let gold=mix(bronze,vec3f(1.17,1.22,.46),smoothstep(.53,.94,t));
  let tint=mix(gold,vec3f(.34,.53,.22),smoothstep(.88,1.,age));
  let dry=select(1.,.53,seed>=1.);
  let detail=(1.-smoothstep(2.1,3.55,col.a-2.));
  let veinMask=1.-smoothstep(rachis*.38,rachis*1.4,edge);
  let surface=(.81+.24*age-.31*margin+.14*mottled)*tint+
              (.11*filaments+.31*veinMask)*detail*vec3f(1.,.95,.72);
  return vec4f(col.rgb*surface*dry,col.a);
}`);
// A closed, chipped block of limestone. The fresh break is paler than
// the weathered bedding faces.
function masonry(m) {
  const rim=[[-.46,-.5],[.39,-.5],[.5,-.37],[.5,.43],[.41,.5],[-.35,.5],[-.5,.33],[-.5,-.41]];
  const ring=(y,k)=>rim.map(([x,z])=>[x*k,y,z*k]);
  const a=ring(-.50,.932), b=ring(-.39,1), c=ring(.36,1), d=ring(.50,.951);
  const core=[.56,.53,.455], split=[.63,.60,.525], lime=[.60,.57,.49];
  m.face(a,lime,MAT.stone);
  m.face([...d].reverse(),lime,MAT.stone);
  for(let i=0;i<a.length;++i){
    const j=(i+1)%a.length;
    m.face([a[i],b[i],b[j],a[j]],split,MAT.stone);
    m.face([b[i],c[i],c[j],b[j]],i%2?split:core,MAT.stone);
    m.face([c[i],d[i],d[j],c[j]],lime,MAT.stone);
  }
}
const firedClay=wgslFn(`
fn clay(col:vec4f, tone:f32, p:vec3f)->vec4f {
  let warm=mix(vec3f(.72,.70,.66),vec3f(1.08,1.04,.95),smoothstep(.0,.8,tone));
  let salt=mix(warm,vec3f(1.2,1.2,1.17),smoothstep(.76,.99,tone));
  let grit=fract(sin(dot(floor(p*vec3f(90.,42.,72.)),vec3f(17.4,42.7,81.))) * 745.3);
  return vec4f(col.rgb*salt*(.90+.2*grit),col.a);
}`);
export function farmProps(world) {
  const parts = {};
  for(const [kind,count,build] of [['rail',64,rail],['crate',20,crate],['board',640,plank],['pennant',32,pennant],
                                    ['orange',640,m=>orange(m,0,0,0,citrus[0])],['tree',20,sapling],
                                    ['leaf',7168,oakLeaf],['stone',512,m=>boulder(m,rng(410),0,0,0,1)],
                                    ['brick',2048,masonry]]){
    const m=new Mesher();
    build(m);
    const geometry=new THREE.InstancedBufferGeometry().copy(m.build());
    geometry.instanceCount=count;
    const args={};
    for(const key of ['pos','q','size']){
      const a=new THREE.InstancedBufferAttribute(new Float32Array(count*4),4);
      geometry.setAttribute('farm_'+key,a.setUsage(THREE.DynamicDrawUsage));
      args[key]=attribute('farm_'+key,'vec4');
    }
    const wp=transform({p:attribute('position','vec3'),...args,normal:false});
    const nrm=transform({p:attribute('normal','vec3'),...args,normal:true});
    const mat=builtMaterial(world.deps,{wp:varying(wp,'vFarmPos'),nrm:varying(nrm,'vFarmN')});
    if(kind==='board') mat.fragmentNode=soaked({col:mat.fragmentNode,dry:varying(args.size.w,'vDry')});
    if(kind==='brick') mat.fragmentNode=firedClay({col:mat.fragmentNode,tone:varying(args.size.w,'vFiring'),p:varying(attribute('position','vec3'),'vCore')});
    if(kind==='leaf') mat.fragmentNode=litterColour({col:mat.fragmentNode,seed:varying(args.size.w,'vLeafTint'),blade:varying(attribute('position','vec3'),'vBlade')});
    if(kind==='tree') mat.fragmentNode=canopy({
      col:mat.fragmentNode,pixel:screenCoordinate.xy,coverage:varying(args.size.w,'vCoverage'),
    });
    mat.positionNode=wp;
    const mesh=new THREE.Mesh(geometry,mat);
    mesh.frustumCulled=false;
    world.scene.add(mesh);
    if(kind!=='leaf') world.carShadow.add(mesh,wp);
    parts['farm.'+kind]={mesh};
  }
  return parts;
}
