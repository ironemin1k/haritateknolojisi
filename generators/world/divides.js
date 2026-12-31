// Broad relief, evaluated before road grading. Distances in the local
// strike/dip frame of each ridge. Unequal flanks leave a gentler way up.
import {noise2,fbm2,smoothstep} from '../core/math.js';

// centre, half length, dip width, rise, strike, scarp side, erosion
const ranges=[
  // Crete: chalk gullies split the shoulder above the western drove road.
  [-518,-1323,351,151,56,.09,1,12],
  [-298,-1271,192,102,39,.37,1,8],
  // Lunga: a dip slope to the south, a split rim facing the wheat plain.
  [1650,-1126,718,420,132,-.27,-1,21],
  [1468,-1187,396,147,75,-.08,-1,14],
  [1873,-1288,267,186,101,-.74,1,16],
  [1943,-1060,278,119,57,-.51,-1,13],
  [1105,-991,214,129,42,-.41,1,9],
  // Nearer foothills in front of the high watershed.
  [-795,-2394,673,302,92,-.25,1,19],
  [2162,-2350,814,294,126,.18,1,17],
  [2780,-2186,431,211,86,.46,1,11],
  [3168,-1426,552,190,74,-1.51,-1,13],
  // Broken limestone teeth on the west divide, with a broad col between
  // the spires. A long, shallow approach wraps around the eastern cirque.
  [-1220,-2230,412,229,92,-.95,1,13],
  [-1020,-2508,298,163,85,.47,-1,15],
  [-442,-2398,246,170,73,-.82,1,14],
  [-1347,-1670,336,178,61,-1.49,1,11],
  [1823,-2392,432,208,84,.61,1,12],
  [2307,-2507,360,183,94,-.28,1,17],
  [2745,-2375,297,160,69,-.93,-1,14],
  [3022,-1800,351,181,57,.94,1,9]
].map(([x,z,a,b,h,angle,side,cut])=>({x,z,a,b,h,c:Math.cos(angle),s:Math.sin(angle),side,cut}));

export function folds(x,z){
  let height=0;
  for(const f of ranges){
    const u=(x-f.x)*f.c+(z-f.z)*f.s;
    const v=((z-f.z)*f.c-(x-f.x)*f.s)*f.side;
    if(Math.abs(u)>f.a || Math.abs(v)>f.b)continue;
    const warp=fbm2(u*.0085+15,v*.0067+31,3)-.5;
    const spine=v/f.b-.18*warp-.075*Math.sin(u*.021);
    const end=1-smoothstep(.36,1,Math.abs(u)/f.a);
    const foot=1-smoothstep(.12,1,Math.abs(v)/f.b);
    const rise=spine>0?1-smoothstep(-.08,.56,spine):1-smoothstep(0,1,-spine);
    const split=fbm2(u*.017+warp*.45+9.5,v*.005+7.2,4);
    const gully=1-smoothstep(.02,.31,Math.abs(split-.49));
    const bed=(rise*f.h+.16*u+warp*7)/11;
    const ledge=smoothstep(.26,.87,bed-Math.floor(bed))-(bed-Math.floor(bed));
    height+=end*foot*(rise*f.h*(.91+.37*warp)
      +f.cut*(.28-gully)*smoothstep(.04,.49,rise)+ledge*2.15*smoothstep(.03,.28,spine));
  }
  // Taper before the stitched border and the lake catchment.
  const alpine=smoothstep(-2010,-2400,z)*smoothstep(1110,1570,Math.abs(x-640));
  if(alpine>0){
    // Narrow drainage cuts widen towards the foot. A shadowed cirque at
    // the headwall opens onto a fan crossed by rideable contour benches.
    const warp=fbm2(x*.0051+27,z*.0049+11,4)-.5;
    const fall=fbm2(x*.016+warp*.82,z*.0041+36,4);
    const slot=1-smoothstep(.012,.197,Math.abs(fall-.49));
    const bench=(height+.13*x+.12*z+warp*32)/16;
    const phase=bench-Math.floor(bench);
    const ledge=smoothstep(.23,.86,phase)-phase;
    height+=alpine*(warp*23 + smoothstep(7,76,height)*(5.8*ledge-14*slot));
  }
  return height*smoothstep(-2780,-2590,z)*smoothstep(3395,3250,x)*smoothstep(-1595,-1450,x);
}

// Successive crags overlap in plan. The skyline follows a jointed ridge,
// rather than a row of round summits of equal prominence.
const crest=[
  [-2650,-1870,920,418,463,-.75],[-2125,-2560,895,516,607,-.44],
  [-1130,-3310,678,534,489,.05],[-685,-3490,771,418,457,-.32],
  [678,-3210,610,351,405,.17],[1160,-3480,890,451,641,-.29],
  [1640,-3710,757,574,527,-.39],[2160,-3620,681,442,365,.09],
  [3590,-2895,890,602,672,-.35],[4030,-2230,715,369,521,.88],
  [3820,-815,877,442,363,-.95]
];
// Discontinuous dolomite rim. The long talus slope meets a band of
// resistant limestone. Separate saddles break the table into pinnacles.
const rim=[
  [-1805,-3230,590,340,353,-.29],[-1510,-3430,279,212,295,.25],
  [-14,-3940,715,285,332,.14],[317,-3810,239,146,202,.58],
  [2470,-3240,421,223,382,-.32],[2782,-3180,232,198,259,.02],
  [3780,-1640,515,274,276,.93]
].map(([x,z,w,d,h,yaw])=>({x,z,w,d,h,c:Math.cos(yaw),s:Math.sin(yaw)}));
export function crags(x,z){
  if(x> -1560 && x<3390 && z> -2790)return 0;
  const fault=fbm2(x*.0047+8.9,z*.0038-8.2,4)-.5;
  const flute=fbm2(x*.0147+fault,z*.0116-4,3)-.5;
  let rise=0;
  for(const [a,b,w,d,h,k] of crest){
    const u=(x-a+k*(z-b))/w,v=(z-b-k*(x-a))/d;
    if(Math.abs(u)>1.3||Math.abs(v)>1.3)continue;
    const spine=v+.22*fault+.071*flute+.065*Math.sin(u*11);
    const r=Math.hypot(u,spine*(spine>0?1.45:.94));
    if(r>=1)continue;
    const knife=1-smoothstep(.015,.24,Math.abs(noise2(9.3*u+fault,2.1*v+42)-.49));
    const split=1-smoothstep(.018,.128,Math.abs(noise2(17.*u+1.1*v,4.8*v+15)-.5));
    const ridge=Math.pow(1-r,.86)*(.82+.29*fault+.18*flute+.083*Math.cos(17*u-5*v)
       +.13*knife-.114*split);
    const cut=1-smoothstep(.023,.42,Math.abs(noise2(23*u+2*v+fault,5*v+6)-.46));
    rise=Math.max(rise,h*ridge*(1-.137*cut));
  }
  for(const p of rim){
    const u=((x-p.x)*p.c+(z-p.z)*p.s)/p.w;
    const v=((z-p.z)*p.c-(x-p.x)*p.s)/p.d;
    if(Math.abs(u)>1.3 || Math.abs(v)>1.3)continue;
    const lip=v+fault*.34+flute*.19;
    const r=Math.pow(Math.pow(Math.abs(u),3.4)+Math.pow(Math.abs(lip),3.4),1/3.4);
    const notch=Math.abs(noise2(7*u+fault+.78*v,1.1*v+18)-.46);
    const fin=smoothstep(.016,.166,notch+.18*flute);
    const massif=.44*smoothstep(1.18,.29,r)+.56*smoothstep(.69,.44,r+.16*(1-fin));
    const bench=massif*(.73+.25*fin+.22*flute+.11*fault-.12*lip);
    rise=Math.max(rise,p.h*bench);
  }
  return rise*Math.max(smoothstep(-1605,-1965,x),smoothstep(3410,3690,x),smoothstep(-2795,-3060,z));
}
