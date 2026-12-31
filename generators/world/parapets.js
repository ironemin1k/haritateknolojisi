// Road edges of the coast road and the pass, in the section's own metric frame:
// rough limestone walls, rows of blocks with gaps, whitewashed guard stones and
// W-beam rails. Everything drawn here belongs to one destructible wall length.
import {MAT} from './mesher.js';
import {passAt,village,lookout,passLength} from '../road/pass.js';
import {rng,lerp,noise2,smoothstep} from '../core/math.js';
const shade=(c,k)=>c.map(v=>v*k);
export const EDGE={wall:0,blocks:1,rail:2,stones:3};
const LIME=[.53,.505,.44],GREY=[.375,.37,.345],HONEY=[.55,.475,.355],WASH=[.8,.79,.74];
/** What guards the drop here. Long runs, as the road crews left them. */
export function edgeStyle(s,side,coast){
  const run=noise2(s*(coast?.0093:.0121)+4.7,coast?51.3:17.9+6.1*side);
  const cut=noise2(s*.021+88.4,coast?7.7:29.4*side);
  if(coast)return run>.545?EDGE.rail:run<.35?EDGE.blocks:cut>.70?EDGE.stones:EDGE.wall;
  return run>.55?EDGE.rail:run<.2?EDGE.stones:cut>.62?EDGE.blocks:EDGE.wall;
}
// The pass has a wall only where the road falls away or bends.
function guarded(s,side){
  if(s<79 || s>=passLength-54 || village(s)>.18 || (side<0 && s>=1553 && s<1803))return false;
  const a=passAt(s);
  return lookout(s)>.1 || Math.abs(a.k)>.021 || side<0 || side*a.k<0;
}
// Half a W-beam seen from the end: out from the post, up from the middle.
const BEAM=[[.012,-.155],[.07,-.129],[.084,-.1],[.07,-.071],[.004,-.03],[.004,.03],[.07,.071],[.084,.1],[.07,.129],[.012,.155]];
const BEAM_N=BEAM.map((_,i)=>{
  const a=BEAM[Math.max(0,i-1)],b=BEAM[Math.min(BEAM.length-1,i+1)],d=Math.hypot(b[0]-a[0],b[1]-a[1]);
  return [(b[1]-a[1])/d,(a[0]-b[0])/d];
});
export function parapetSkin(m,point,s,len,half,foot,level,side,coast,base,ends){
  const rand=rng(Math.floor(11717*s)+6733*side+(coast?83:3881));
  const face1=coast?side:-side; // side of the road in the caller's own terms
  const style=edgeStyle(s,face1,coast);
  if(!ends)ends={from:!guarded(s-2,face1)||edgeStyle(s-2,face1,coast)!==style,
    to:!guarded(s+2,face1)||edgeStyle(s+2,face1,coast)!==style,reach:0};
  const work=noise2(.069*s,coast?32.41:side*22.19),age=noise2(.0207*s+39.28,coast?27.19:2.05*side);
  const cut=noise2(s*.031+17.3,side*48.13);
  const stone=LIME.map((v,i)=>lerp(lerp(v,GREY[i],.75*age),HONEY[i],.55*work*work)*(.86+.24*cut));
  // Follow the same road chord as the solid, also for a rail end that
  // reaches a little past it.
  const edge=point,left=[edge(s,0,0),edge(s,1,0)],right=[edge(s+len,0,0),edge(s+len,1,0)];
  point=(t,u,y)=>left[0].map((a,i)=>lerp(a+u*(left[1][i]-a),
    right[0][i]+u*(right[1][i]-right[0][i]),(t-s)/len)+(i===1?y:0));
  const across=left[1].map((v,i)=>v-left[0][i]);
  const end=s+len;
  const face=(u,v,c,d,a,b,col,kind)=>{
    m.face([point(a,u,v),point(b,u,v),point(b,c,d),point(a,c,d)],col,kind);
    m.lastUVs([[a,v],[b,v],[b,d],[a,d]]);
  };
  // The footing. It holds up the edge of the road wherever the ground falls away.
  const plinth=style===EDGE.wall?level-.075:style===EDGE.blocks?.13:style===EDGE.stones?.05:.035;
  const footing=style===EDGE.wall?stone:style===EDGE.rail?GREY:stone;
  const under=(a,b)=>{
    face(half,foot,half,plinth,a,b,style===EDGE.wall&&side>0?shade(stone,.5):footing,MAT.rubble);
    face(-half,plinth,-half,foot,a,b,style===EDGE.wall&&side<0?shade(stone,.5):footing,MAT.rubble);
    face(half,plinth,-half,plinth,a,b,style===EDGE.rail?[.40,.395,.37]:shade(stone,.86),MAT.dressed);
    for(const t of [a,b]){
      const corners=[point(t,-half,foot),point(t,half,foot),point(t,half,plinth),point(t,-half,plinth)];
      m.face(t===a?corners:corners.reverse(),stone,MAT.rubble);
    }
  };
  under(s,end+(ends.reach??0));
  // One hewn block: sides, a chipped arris all round, and a top that is never level.
  const hewn=(a,b,lo,hi,w,col,kind=MAT.dressed,out=0)=>{
    const c=.016+.02*rand(),e=.012+.016*rand();
    const y=[0,0,0,0].map(()=>hi+(rand()-.5)*.028);
    const plan=[[a,w+out],[b,w+out],[b,-w],[a,-w]],top=[[a+e,w+out-c],[b-e,w+out-c],[b-e,-w+c],[a+e,-w+c]];
    for(let i=0;i<4;i++){
      const j=(i+1)%4,[p,q,P,Q]=[plan[i],plan[j],top[i],top[j]];
      m.face([point(...p,lo),point(...q,lo),point(...q,y[j]-c),point(...p,y[i]-c)],shade(col,i===1||i===3?.84:1),kind);
      m.face([point(...p,y[i]-c),point(...q,y[j]-c),point(...Q,y[j]),point(...P,y[i])],shade(col,1.14),MAT.dressed);
    }
    m.face(top.map((p,i)=>point(...p,y[i])),shade(col,1.09),MAT.dressed);
  };
  if(style===EDGE.wall){
    // Beds of unequal field stones on the side the driver sees. The edge of
    // a bed is shared with its neighbour, so the joints are really recessed.
    const h=plinth,rows=work>.6?3:4,far=work>.6?.5:.36;
    const bed=(i,t)=>-.1+(h+.1)*i/rows+(i===0||i===rows?0:.105*(noise2(t*1.83,21.37*i+side)-.5));
    for(let row=0;row<rows;row++){
      const n=Math.max(2,Math.round(len/(far*(.8+.44*rand()))));
      let lo=s;
      for(let i=1;i<=n;i++){
        const hi=i===n?end:s+len*(i+.62*(rand()-.5))/n;
        const rise=.012+rand()**1.4*.045,chip=.5+1.4*rand();
        const tint=shade(rand()<.16?HONEY:stone,.62+rand()*.56);
        const ring=(delta,u)=>{
          const a=lo+delta,b=hi-delta;
          const base=bed(row,a)+delta,low=bed(row,b)+delta,top=bed(row+1,a)-delta,high=bed(row+1,b)-delta;
          return [[a+.039*chip,base],[b-.025*chip,low],[b,low+.024],[b-.007,high-.027],
            [b-.033*chip,high],[a+.03*chip,top],[a,top-.016*chip],[a+.006,base+.021]]
            .map(([t,v])=>point(t,side*(half+u),v));
        };
        const front=ring(.008,rise),back=ring(.001,-.003);
        m.face(front,tint,MAT.dressed);
        for(let j=0;j<8;j++){
          const q=(j+1)%8;
          m.face([back[j],back[q],front[q],front[j]],shade(tint,j===0?.44:.83),MAT.dressed);
        }
        lo=hi;
      }
    }
    // Flat slabs laid across the top, each as long as the quarry gave it.
    const count=Math.max(2,Math.round(len/(.46+.42*rand())));
    let a=s;
    for(let i=0;i<count;i++){
      const b=i+1===count?end:s+len*(i+.72+.52*rand())/count;
      hewn(a+.006,b-.006,h-.02,level+.02+(rand()-.5)*.05,half+.012+.03*rand(),shade(stone,.86+.34*rand()));
      a=b;
    }
  }else if(style===EDGE.blocks){
    // Squared blocks with a gap to let the rain, and the sea, through.
    const n=Math.max(1,Math.round(len/(1.22+.2*age))),pitch=len/n,gap=.3+.12*cut;
    for(let i=0;i<n;i++){
      const a=s+pitch*i+gap*.5,b=a+pitch-gap,lean=(rand()-.5)*.02;
      hewn(a+lean,b+lean,plinth-.01,level-.02+.05*rand(),half-.035,shade(rand()<.2?HONEY:stone,.95+.26*rand()));
    }
  }else if(style===EDGE.stones){
    // Kolobrani: guard stones the road mender whitewashes every spring.
    const n=Math.max(1,Math.round(len/1.12));
    for(let i=0;i<n;i++){
      const t=s+len*(i+.5)/n,r=.145+.016*rand(),top=level-.03+.06*rand(),turn=rand()*.8;
      const rings=[[r,plinth-.02],[r*.95,.24],[r*.86,top-.09],[r*.5,top]];
      const at=(k,j)=>point(t+rings[k][0]*Math.cos(turn+j*Math.PI/4),rings[k][0]*Math.sin(turn+j*Math.PI/4),rings[k][1]);
      for(let k=0;k<3;k++)for(let j=0;j<8;j++)
        m.face([at(k,j+1),at(k,j),at(k+1,j),at(k+1,j+1)],k?shade(WASH,.86+.16*rand()):shade(stone,.95),k?MAT.lining:MAT.dressed);
      m.face(Array.from({length:8},(_,j)=>at(3,7-j)),WASH,MAT.lining);
    }
  }else{
    // Hot-dip galvanised beam on the coast. On the mountain the older
    // rails have gone brown all over.
    const rust=!coast && noise2(s*.011+3.3,61.2*side)>.38;
    const zinc=rust?[.155,.082,.047]:shade([.47,.485,.49],.88+.2*work);
    const metal=rust?MAT.dressed:MAT.metal;
    const y=level-.115,out=side*.075,stop=end+(ends.reach??0);
    const flare=.42,from=ends.from?s-.05:s,to=ends.to?stop+.05:stop;
    const cuts=[from];
    if(ends.from)cuts.push(from+flare*.5,from+flare);
    if(ends.to)cuts.push(to-flare,to-flare*.5);
    cuts.push(to);
    // Towards a loose end the two ribs flatten into a fishtail plate.
    const tail=t=>Math.max(ends.from?1-(t-from)/flare:0,ends.to?1-(to-t)/flare:0,0);
    const at=(t,i,back)=>{
      const f=tail(t),[u,v]=BEAM[i],bend=f*f*.09;
      return point(t,out+side*(lerp(u,.03,Math.min(1,f*1.6))-bend-(back?.007:0)),y+v*(1+.34*f*(1-.5*f)));
    };
    const normal=(i,back,f)=>{
      const k=(back?-1:1)*side,flat=1-Math.min(1,f*1.6);
      return [across[0]*k*BEAM_N[i][0],across[1]*k*BEAM_N[i][0]+(back?-1:1)*BEAM_N[i][1]*flat,across[2]*k*BEAM_N[i][0]];
    };
    for(let c=0;c+1<cuts.length;c++){
      const a=cuts[c],b=cuts[c+1],fa=tail(a),fb=tail(b);
      for(let i=0;i<BEAM.length-1;i++)for(const back of [false,true]){
        const pts=[at(a,i,back),at(b,i,back),at(b,i+1,back),at(a,i+1,back)];
        const nrm=[normal(i,back,fa),normal(i,back,fb),normal(i+1,back,fb),normal(i+1,back,fa)];
        const flip=(side>0)===back;
        m.face(flip?pts.reverse():pts,zinc,metal,flip?nrm.reverse():nrm);
        const uv=[[a,i*.05],[b,i*.05],[b,i*.05+.05],[a,i*.05+.05]];
        m.lastUVs(flip?uv.reverse():uv);
      }
    }
    // Lap joint, its bolts, and the reflector clipped into the groove.
    const plate=(t,v,w,h,u,col,kind)=>{
      const pts=[point(t-w,out+side*u,v-h),point(t+w,out+side*u,v-h),point(t+w,out+side*u,v+h),point(t-w,out+side*u,v+h)];
      m.face(side>0?pts:pts.reverse(),col,kind);
    };
    if(!ends.from)for(const dt of [.04,.2])for(const v of [-.1,.1])plate(s+dt,y+v,.013,.013,.089,shade(zinc,.55),MAT.metal);
    const post=s+(stop-s)*.5;
    plate(post,y,.045,.02,.014,rust?[.62,.05,.03]:[.72,.72,.7],MAT.paint);
    const upright=(t,w,d,u,lo,hi,col)=>{
      const q=[[t-w,u-d],[t+w,u-d],[t+w,u+d],[t-w,u+d]];
      for(let i=0;i<4;i++){
        const [a,b]=[q[(i+1)%4],q[i]];
        m.face([point(...a,lo),point(...b,lo),point(...b,hi),point(...a,hi)],shade(col,i%2?.8:1),metal);
      }
      m.face([q[3],q[2],q[1],q[0]].map(p=>point(...p,hi)),col,metal);
    };
    upright(post,.03,.052,side*-.035,plinth-.03,level+.025,shade(zinc,.9));
    upright(post,.05,.036,side*.05,y-.09,y+.09,shade(zinc,.78));
  }
  // Caper and ivy rooted in the upper joints of the oldest walls.
  const growth=smoothstep(.45,.8,noise2(s*.039,side*36.82));
  if(style<EDGE.rail && rand()<.42*growth){
    const root=s+(.2+.6*rand())*len,crown=style===EDGE.wall?level+.05:plinth+.05,depth=.2+.4*rand();
    const hue=coast?[.085,.115,.04]:[.05,.082,.028];
    for(let k=0;k<3;k++){
      const x=root+(rand()-.5)*.5,span=depth*(.5+.5*rand()),lean=(rand()-.5)*.4;
      for(let j=0;j<3;j++){
        const f=j/3,v=crown-span*f,t=x+lean*f,u=side*(half+.05+rand()*.04),w=(.1+.05*rand())*(1-.5*f);
        m.face([point(t-w,u,v),point(t+w,u,v+.05),point(t+w*.5,u+side*.05,v-span*.42),
          point(t-w*.47,u,v-span*.36)],shade(hue,.7+.7*rand()),MAT.leaf);
      }
    }
  }
}
