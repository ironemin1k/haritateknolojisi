import {MAT} from './mesher.js';
import {rifugio,shore,nearHut,lake} from './lago.js';
import {elevation,channel} from './fields.js';
import {boulder,tone,seat} from './clutter.js';
import {walling} from './house.js';
import {enamel,flag as banner} from './insegne.js';
import {rng,fbm2} from '../core/math.js';

const beam=[.12,.072,.038], fir=[.2,.115,.06], red=[.2,.035,.024], roofRed=[.36,.105,.055];
const granite=[.52,.495,.43], lime=[.68,.66,.59], iron=[.044,.046,.045];
const flag=[.76,.684,.472],dark=[.017,.022,.019];

// Overlapping flat tiles with exposed lower lips. Stagger the vertical
// joints and vary the fired colour over whole batches as well as tiles.
function roofTiles(m,seed){
  const roll=rng(seed);
  const point=(x,z,up)=>[x,6.88-z*(2.87/4.55)+up,z];
  for(let row=0;row<14;row++){
    const a=4.55*row/14,b=4.55*(row+1)/14;
    const n=32+Math.floor(roll()*5);
    let x=-7.155;
    for(let j=1;j<=n;j++){
      const next=j===n?7.155:-7.155+14.31*(j+.41*(roll()-.5))/n;
      const edge=b+.014+roll()*.013,h=.064+roll()*.016;
      const burnt=fbm2(1.2*x+seed*.001,1.4*b,3);
      const col=tone([.36,.105,.055],.55+.4*roll()+.45*burnt);
      const l=x+.004,r=next-.004;
      const lo=point(l,edge,h),hi=point(r,edge,h-.006);
      m.face([point(l,a,.024),lo,hi,point(r,a,.021)],col,MAT.dressed);
      m.face([lo,point(l,edge,-.01),point(r,edge,-.01),hi],tone(col,.54),MAT.dressed);
      x=next;
    }
  }
}

// The timber loft projects over a low stone storey. Both pitches extend
// beyond the gable, with individual barge boards, purlins and rafter tails.
function lodge(blocks,r){
  const {x,z}=rifugio,y=elevation(x,z);
  const m=blocks.at(x,z).push([x,y,z]),start=m.count;
  m.setWear(.63,5);
  // White stone up to the eaves. Only the gables and the balcony are timber.
  m.setWear(.3,4.4);
  walling(m,0,-3,0,12,7.42,6.56,granite,MAT.limestone,6,3.28,0,0);
  m.setWear(.63,5);
  m.box(0,2.3,0,12.16,.17,6.72,lime,MAT.dressed);
  for(const side of [-1,1]){
    m.push([0,0,0],side===1?0:Math.PI);
    const roof=[[-7.16,6.88,0],[-7.16,4.01,4.55],[7.16,4.01,4.55],[7.16,6.88,0]];
    m.face(roof,beam,MAT.wood);
    roofTiles(m,side===1?4512:1728);
    m.face(roof.map(([u,h,v])=>[u,h-.15,v]),beam,MAT.wood);
    m.box(0,3.81,4.53,14.38,.21,.16,beam,MAT.wood);
    m.box(0,3.91,4.67,14.41,.097,.13,iron,MAT.metal);
    m.face([[6,4.31,-3.3],[6,6.76,0],[6,4.31,3.3]],fir,MAT.wood);
    for(const s of [-1,1]){
      m.rod([7.12,4.,4.59*s],[7.12,6.85,0],.19,fir,MAT.wood);
      m.rod([6.12,4.36,3.18*s],[6.12,6.58,0],.16,beam,MAT.wood);
    }
    m.box(6.055,4.38,0,.21,2.36,.23,beam,MAT.wood);
    m.push([6,0,0],Math.PI*.5);
    // Stone window reveals, sill, timber trim and a pair of loft vents.
    for(const u of [-1.66,1.59]){
      for(const y of [.91,2.96]){
        m.slab(u,y-.08,.093,1.1,1.16,.18,lime,MAT.dressed);
        m.plate(u,y,.189,.81,.91,[.151,.186,.179],MAT.glass);
        m.slab(u,y,.203,.048,.944,.046,lime,MAT.paint);
        m.slab(u,y+.45,.207,.81,.045,.052,lime,MAT.paint);
        m.slab(u,y-.115,.185,1.18,.086,.32,granite,MAT.dressed);
      }
      m.slab(u*.5,4.62,.023,.49,.54,.116,dark,MAT.wood);
      for(let k=0;k<5;k++)m.slab(u*.5,4.64+.106*k,.11,.52,.068,.12,fir,MAT.wood);
    }
    m.box(0,2.34,.068,6.73,.15,.23,beam,MAT.wood);
    m.box(0,4.23,.08,6.58,.16,.23,beam,MAT.wood);
    for(const u of [-3.15,0,3.15])m.box(u,2.41,.107,.182,1.86,.16,beam,MAT.wood);
    m.pop();
    for(let j=0;j<=18;j++){
      const u=(j-9)*.755;
      m.rod([u,4.6,3.07],[u,3.77,4.49],.14,beam,MAT.wood);
      if(j%3===0)m.box(u,4.37,2.85,.19,.2,1.15,fir,MAT.wood);
    }
    for(let j=-24;j<=24;j++)r();
    for(const u of [-4.43,-2.24,0,2.24,4.43]){
      for(const h of [.84,2.88]){
        if(!u && h<1)continue;
        m.slab(u,h-.073,3.37,1.14,1.26,.135,lime,MAT.dressed);
        m.plate(u,h,3.446,.89,1.047,[.18,.218,.219],MAT.glass);
        m.slab(u,h,3.459,.056,1.06,.056,lime,MAT.paint);
        m.slab(u,h+.54,3.46,.92,.055,.056,lime,MAT.paint);
        m.slab(u,h-.115,3.46,1.25,.086,.28,granite,MAT.dressed);
        for(const s of [-1,1]){
          // hut shutters, quartered in red and white
          for(const k of [0,1])m.slab(u+s*.8,h-.02+k*.56,3.39,.427,.56,.084,k===(s+1)/2?red:lime,MAT.paint);
          for(const k of [.15,.91])m.slab(u+s*.69,h+k,3.447,.32,.04,.042,iron,MAT.metal);
        }
      }
      if(side===1 && u){
        m.box(u,2.58,4.394,1.24,.205,.27,fir,MAT.wood);
        for(let j=0;j<27;j++){
          const a=u+r()*1.22-.61,h=2.73+.19*r(),v=4.37+.21*r();
          m.plate(a,h,v,.115,.17,j%3?[.063,.105,.021]:j%2?red:flag,MAT.leaf);
        }
      }
    }
    m.slab(0,.03,3.35,1.46,2.17,.23,beam,MAT.wood);
    m.slab(0,.09,3.485,1.23,2.01,.075,red,MAT.wood);
    m.slab(.43,1.05,3.55,.13,.055,.13,iron,MAT.metal);
    m.box(0,-.21,3.71,1.93,.291,.81,granite,MAT.dressed);
    m.box(0,2.32,3.74,11.92,.154,1.28,beam,MAT.wood);
    for(let j=-23;j<=23;j++){
      const u=j*.246;
      m.box(u,2.46,4.27,.125,.73,.094,tone(fir,.84+.23*r()),MAT.wood);
      if(j%5===0)m.rod([u,1.57,3.23],[u,2.39,4.14],.112,beam,MAT.wood);
    }
    m.box(0,3.17,4.27,11.96,.106,.144,beam,MAT.wood);
    m.pop();
  }
  m.box(0,6.78,0,14.53,.19,.27,roofRed,MAT.dressed);
  // the board over the door, and the flag
  enamel(m,0,2.52,4.372,3.1,.62,MAT.direction,0,'hut');
  m.rod([5.6,2.6,4.2],[6.3,5.1,5.4],.04,lime,MAT.metal);
  banner(m,6.2,4.35,5.24,1.3);
  m.box(-3.9,5.4,-1.,.91,2.57,.92,granite,MAT.limestone);
  m.box(-3.9,7.94,-1.,1.17,.18,1.18,iron,MAT.dressed);
  for(const a of [-4.21,-3.59])m.box(a,8,-1,.175,.49,.81,granite,MAT.dressed);
  m.box(-3.9,8.46,-1.,1.16,.12,1.17,roofRed,MAT.dressed);
  m.solid(start,'tower',0,2.12,0,12.18,7.27,7.12);
  m.pop();
}

export function buildLake(blocks){
  const r=rng(44595);
  lodge(blocks,r);
  // Loose moraine follows the water's curve and the small offshore skerry.
  for(let j=0;j<2350;j++){
    const x=lake.x+(r()-.5)*330,z=lake.z+(r()-.5)*185,y=elevation(x,z);
    const depth=lake.level-y;
    if(depth>1.2||depth< -2.5||nearHut(x,z,5)||channel(x,z)===5||shore(x,z)>14)continue;
    const seam=fbm2(x*.035,z*.043,3);
    if(seam<.45||r()>.68)continue;
    const size=(.23+2.6*r()**3)*(.41+seam);
    if(size*.47<depth)continue;
    boulder(blocks.at(x,z),r,x,seat(elevation,x,z,size),z,size);
  }
  // A summit cross with a split granite plinth and three guy wires.
  const x=1760,z=-1365,y=elevation(x,z);
  const m=blocks.at(x,z).push([x,y,z],-.44),first=m.count;
  m.box(0,-2,0,1.66,2.64,1.52,granite,MAT.limestone);
  m.box(0,.6,0,1.75,.18,1.63,lime,MAT.dressed);
  m.box(0,.76,0,.36,6.36,.34,beam,MAT.wood);
  m.box(0,5.28,.14,3.96,.34,.28,fir,MAT.wood);
  m.box(0,7.11,0,.47,.083,.43,iron,MAT.metal);
  m.slab(0,1.52,.175,.44,.55,.05,flag,MAT.metal);
  for(const [a,b] of [[-2,1.1],[2,1.1],[0,-2.4]])m.rod([0,4.98,0],[a,-.3,b],.017,iron,MAT.metal);
  m.solid(first,'stone',0,2.6,0,1.49,7.6,1.4);
  m.pop();
}
