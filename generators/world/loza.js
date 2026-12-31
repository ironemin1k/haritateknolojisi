// What grows and lies in the walled plots: goblet vines, lavender, weeds and the stones the hoe turns up.
// The far layer is light and always there; leaves, canes, grapes and pebbles join it close to the eye.
import * as THREE from 'three/webgpu';
import {canvasOf,makeCoverageTexture,readRGBA} from '../storm/vegetation/atlas.js';
import {rng,clamp,lerp,fbm2} from '../core/math.js';

/** Filled while the walls are built: [x, y, z, scale, turn, stretch] or [x, y, z, normal, turn, scale]. */
export const pocket={vines:[],lavender:[],weeds:[],litter:[]};
const V=THREE.Vector3,TAU=Math.PI*2;

// ---- the sheet: two sprays of leaves, four small clusters, lavender, stone, weeds, grape and clod
const SHEET=1024;
const cell={sprayA:[0,0,512,512],sprayB:[512,0,512,512],small:[[0,512,256,256],[256,512,256,256],[0,768,256,256],[256,768,256,256]],
  lavender:[512,512,256,512],stone:[768,512,256,176],bark:[768,688,256,80],weed:[768,768,256,192],grape:[768,960,64,64],clod:[832,960,192,64]};
const css=(r,g,b,k=1)=>`rgb(${[r,g,b].map(v=>Math.max(0,Math.min(255,v*k))|0).join(',')})`;

/** A vine leaf seen from above: five toothed lobes round the notch where the stalk joins. */
function vineLeaf(g,r,x,y,size,turn,[cr,cg,cb]){
  const lobes=[[0,1,.62],[.92,.87,.55],[-.92,.87,.55],[1.92,.68,.6],[-1.92,.68,.6]].map(([a,l,w])=>[a+.12*(r()-.5),l*(.92+.16*r()),w]);
  const edge=t=>{
    let k=.5*(1-Math.pow(Math.abs(t)/Math.PI,9));
    for(const [a,l,w] of lobes)k=Math.max(k,l*(1-.52*Math.pow(Math.abs(t-a)/w,1.45)));
    return Math.max(.12,k)*size;
  };
  const flat=.62+.38*r(),at=(t,k)=>[Math.sin(t)*k*flat,-Math.cos(t)*k];
  g.save();g.translate(x,y);g.rotate(turn);
  const outline=()=>{
    g.beginPath();
    for(let i=0;i<=92;i++){
      const t=-Math.PI+TAU*i/92,p=at(t,edge(t)*(i%2?1.035:.945));
      if(i)g.lineTo(...p);else g.moveTo(...p);
    }
    g.closePath();
  };
  // its shade on the leaves below it
  g.globalCompositeOperation='source-atop';g.save();g.translate(size*.1,size*.15);outline();g.fillStyle='rgba(12,20,4,.5)';g.fill();g.restore();
  g.globalCompositeOperation='source-over';
  const light=g.createLinearGradient(-size*flat,-size*.4,size*flat,size*.3);
  light.addColorStop(0,css(cr,cg,cb,1.18));light.addColorStop(.49,css(cr,cg,cb,1.02));light.addColorStop(.51,css(cr,cg,cb,.84));light.addColorStop(1,css(cr,cg,cb,.74));
  outline();g.fillStyle=light;g.fill();
  g.lineWidth=Math.max(1,size*.02);g.strokeStyle=css(cr*.9,cg*.92,cb*.9,.8);g.stroke();
  // the blade puffs up between its ribs
  for(const [a,l] of lobes)for(const s of [-1,1]){
    const p=at(a+s*.2,l*size*.56);
    const puff=g.createRadialGradient(...p,0,...p,size*.24);
    puff.addColorStop(0,`rgba(214,232,140,${s<0?.3:.12})`);puff.addColorStop(1,'rgba(214,232,140,0)');
    g.save();outline();g.clip();g.fillStyle=puff;g.fillRect(-size*1.2,-size*1.2,size*2.4,size*2.4);g.restore();
  }
  g.strokeStyle=`rgba(${[cr*1.32,cg*1.2,cb*1.75].map(v=>Math.min(255,v)|0).join(',')},.72)`;g.lineCap='round';
  for(const [a,l] of lobes){
    g.lineWidth=Math.max(1,size*.024);g.beginPath();g.moveTo(0,size*.1);g.lineTo(...at(a,l*size*.9));g.stroke();
    g.lineWidth=Math.max(.7,size*.012);
    for(let k=.3;k<.8;k+=.17)for(const s of [-1,1]){
      const p=at(a,l*size*k),q=at(a+s*.36*(1.1-k*.5),l*size*(k+.2));
      g.beginPath();g.moveTo(...p);g.lineTo(...q);g.stroke();
    }
  }
  g.restore();
}
const greens=r=>{const k=.8+.42*r(),y=r();return [lerp(92,142,y)*k,lerp(134,160,y)*k,lerp(46,54,y)*k];};
const turned=r=>{const k=.85+.3*r();return r()<.5?[196*k,150*k,42*k]:[168*k,86*k,38*k];};
function spray(g,r,size,autumn){
  // a cane or two, then leaves from the back to the front
  for(let i=0;i<3;i++){
    g.strokeStyle=css(134,112,62,.75+.4*r());g.lineWidth=5-i;g.beginPath();g.moveTo(size*(.45+.1*r()),size*.98);
    g.quadraticCurveTo(size*(.3+.4*r()),size*.55,size*(.2+.3*i),size*(.1+.14*r()));g.stroke();
  }
  for(let i=0;i<26;i++){
    const a=i*2.4,d=size*.345*Math.sqrt((25.6-i)/26),x=size*.5+d*Math.cos(a)*.98,y=size*.49+d*Math.sin(a);
    vineLeaf(g,r,x,y,size*(.105+.045*r()),Math.atan2(x-size/2,size/2-y)*.6+(r()-.5)*1.5,r()<autumn?turned(r):greens(r));
  }
}
function lavenderFan(g,r,w,h){
  for(let i=0;i<150;i++){
    const t=(i%50)/49*2-1+.05*(r()-.5),long=i>=50&&i<96,len=h*(long?.72+.24*r():.3+.28*r())*(1-.2*t*t);
    const x0=w*(.5+t*.1),x1=w*(.5+t*.44),y1=h-len,cx=w*(.5+t*.17),cy=h-len*.55;
    if(long){
      g.strokeStyle=css(128,140,98,.8+.4*r());g.lineWidth=2.1;g.beginPath();g.moveTo(x0,h);g.quadraticCurveTo(cx,cy,x1,y1);g.stroke();
      const a=Math.atan2(x1-cx,cy-y1),n=7;
      for(let k=0;k<n;k++){
        const f=k/n,px=x1+Math.sin(a)*(10-f*62),py=y1-Math.cos(a)*(10-f*62),k2=.75+.5*r();
        if(k===n-1&&r()<.6)continue;
        g.fillStyle=css(112,88,158,k2);
        for(const s of [-1,1]){g.beginPath();g.ellipse(px+s*(2.2+1.6*r()),py+4*(r()-.5),2.3+1.2*r(),4.4+1.4*r(),a+s*.5+.5*(r()-.5),0,TAU);g.fill();}
        g.fillStyle=css(138,116,184,k2);g.beginPath();g.ellipse(px-1,py-1.5,2.2,3.2,a,0,TAU);g.fill();
      }
    }else{
      const k=.62+.5*r();
      g.strokeStyle=css(142,156,122,i<50?k*.72:k);g.lineWidth=3.6;g.beginPath();g.moveTo(x0,h);g.quadraticCurveTo(cx,cy,x1,y1);g.stroke();
    }
  }
}
/** Weathered rock, grain by grain: broad stains, pits, and pale fresh chips. */
function stoneFace(g,r,x,y,w,h,base,stain){
  const im=g.getImageData(x,y,w,h),d=im.data;
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    const broad=fbm2(i*.017+x,j*.021+y,4),fine=fbm2(i*.11-y,j*.12+x,3),bed=fbm2(i*.012+3,j*.075+9,3),o=(j*w+i)*4;
    let k=.62+.5*broad+.26*fine+.2*(bed-.5)+.13*(r()-.5);
    if(fine<.34)k*=.88;if(fine>.7)k*=1.07;
    const s=clamp((broad-.5)*4)*stain;
    for(let c=0;c<3;c++)d[o+c]=Math.max(0,Math.min(255,base[c]*k*(1-s*[.3,.3,.42][c])));
    d[o+3]=255;
  }
  g.putImageData(im,x,y);
}
function sheet(){
  const {ctx:g}=canvasOf(SHEET,SHEET),r=rng(60217);
  const inside=([x,y,w,h],draw)=>{const c=canvasOf(w,h);draw(c.ctx,w,h);g.drawImage(c.canvas??c.ctx.canvas,x,y);};
  inside(cell.sprayA,(c,w)=>spray(c,r,w,.02));
  inside(cell.sprayB,(c,w)=>spray(c,r,w,.12));
  cell.small.forEach((at,i)=>inside(at,(c,w)=>{
    c.strokeStyle=css(138,116,62);c.lineWidth=5;c.beginPath();c.moveTo(w*.5,w*.99);c.quadraticCurveTo(w*.46,w*.7,w*.52,w*.4);c.stroke();
    const n=[3,4,2,3][i];
    for(let k=0;k<n;k++){
      const a=k*2.3+i,d=n===2?.2:.23;
      vineLeaf(c,r,w*(.5+d*Math.cos(a)),w*(.46+d*Math.sin(a)*.9),w*(n===2?.31:.275)*(.9+.2*r()),Math.cos(a)*.8+(r()-.5)*.7,i===3&&k===0?turned(r):greens(r));
    }
  }));
  inside(cell.lavender,(c,w,h)=>lavenderFan(c,r,w,h));
  stoneFace(g,r,...cell.stone,[214,207,190],1);
  { // old wood: grey-brown strips that peel along the stem
    const [x,y,w,h]=cell.bark,im=g.getImageData(x,y,w,h);
    for(let j=0;j<h;j++)for(let i=0;i<w;i++){
      const strip=fbm2(i*.034+4,j*.27+3.4*fbm2(i*.045,j*.06,2),4),fine=fbm2(i*.09,j*.7,2),o=(j*w+i)*4,k=.6+.55*strip+.34*(fine-.5)+.24*(fbm2(i*.07+9,j*.16,3)-.5)-(strip<.4?.12:0);
      [172,148,122].forEach((v,c)=>{im.data[o+c]=clamp(v*k,0,255);});im.data[o+3]=255;
    }
    g.putImageData(im,x,y);
  }
  stoneFace(g,r,...cell.clod,[166,92,62],.4);
  inside(cell.weed,(c,w,h)=>{
    for(let i=0;i<120;i++){
      const t=r()*2-1,len=h*(.35+.6*r())*(1-.4*t*t),dry=r()<.42,k=.7+.5*r();
      c.fillStyle=dry?css(196,170,104,k):css(112,136,58,k);
      const x=w*(.5+t*.3),u=w*(.5+t*.47),b=2+2.4*r();
      c.beginPath();c.moveTo(x-b,h);c.quadraticCurveTo(x,h-len*.6,u,h-len);c.quadraticCurveTo(x+b*1.6,h-len*.5,x+b,h);c.fill();
    }
  });
  const [gx,gy,gw,gh]=cell.grape,bloom=g.createLinearGradient(0,gy,0,gy+gh);
  bloom.addColorStop(0,css(126,122,164));bloom.addColorStop(.4,css(66,54,98));bloom.addColorStop(1,css(34,22,48));
  g.fillStyle=bloom;g.fillRect(gx,gy,gw,gh);
  const tiles=[cell.sprayA,cell.sprayB,...cell.small,cell.lavender,cell.stone,cell.bark,cell.weed,cell.grape,cell.clod].map(([x,y,w,h])=>({x,y,w,h}));
  return makeCoverageTexture(readRGBA(g,SHEET,SHEET),SHEET,SHEET,tiles,{levels:7,cutoff:.42,anisotropy:8,colorSpace:THREE.SRGBColorSpace});
}

// ---- shapes
class Shape{
  constructor(){this.p=[];this.n=[];this.t=[];this.k=[];this.i=[];}
  put(p,n,u,v,kind,open){this.p.push(p.x,p.y,p.z);const l=Math.hypot(n.x,n.y,n.z)||1;this.n.push(n.x/l,n.y/l,n.z/l);this.t.push(u,v);this.k.push(kind,open);return this.p.length/3-1;}
  tri(...a){this.i.push(...a);}
  /** A leaf card, creased along its middle like a real blade. */
  card(at,face,lift,w,h,[x,y,cw,ch],heart,open,fold=.2,flip=false){
    const right=new V().crossVectors(lift,face).normalize(),up=new V().crossVectors(face,right).normalize(),id=[];
    for(let j=0;j<2;j++)for(let i=0;i<3;i++){
      const u=i/2,p=at.clone().addScaledVector(right,(u-.5)*w).addScaledVector(up,(j-.5)*h).addScaledVector(face,(i===1?1:-1)*fold*w*.5);
      const n=p.clone().sub(heart).normalize().multiplyScalar(.85).addScaledVector(face,.55).addScaledVector(right,(u-.5)*.7);
      id.push(this.put(p,n,(x+3+(cw-6)*(flip?1-u:u))/SHEET,(y+ch-3-(ch-6)*j)/SHEET,1,clamp(open*(.72+.36*j))));
    }
    for(const i of [0,1])this.tri(id[i],id[i+1],id[i+4],id[i],id[i+4],id[i+3]);
  }
  /** Round wood along a path of [point, radius]. */
  tube(path,sides,knots=0){
    const [cx,cy,cw,ch]=cell.bark,shift=40*this.p.length%97,run=sides>3?cw-108:7;
    const rings=path.map(([p,r],j)=>{
      const d=new V().subVectors(path[Math.min(path.length-1,j+1)][0],path[Math.max(0,j-1)][0]).normalize();
      const a=new V().crossVectors(d,Math.abs(d.y)>.8?new V(1,0,0):new V(0,1,0)).normalize(),b=new V().crossVectors(d,a);
      return Array.from({length:sides+1},(_,i)=>{
        const t=i/sides*TAU,k=r*(1+knots*Math.sin(t*3+j*1.9)*.5+knots*Math.sin(t*2-j*2.7)*.5),n=a.clone().multiplyScalar(Math.cos(t)).addScaledVector(b,Math.sin(t));
        return this.put(p.clone().addScaledVector(n,k),n,(cx+4+shift+run*j/(path.length-1))/SHEET,(cy+4+(ch-8)*(1-Math.abs(1-2*i/sides)))/SHEET,1,.43);
      });
    });
    for(let j=0;j+1<rings.length;j++)for(let i=0;i<sides;i++){
      const a=rings[j][i],b=rings[j][i+1],c=rings[j+1][i+1],d=rings[j+1][i];
      this.tri(a,b,c,a,c,d);
    }
  }
  /** A worn stone, bedded in the ground: a low dome on an uneven outline. */
  stone(r,x,z,w,h,sides,[cx,cy,cw,ch],sink=0){
    const turn=r()*TAU,long=1+.6*r(),lean=(r()-.5)*.4,ox=cx+cw*(.3+.4*r()),oy=cy+ch*(.3+.4*r()),s=Math.min(cw,ch)*.27;
    const rim=Array.from({length:sides},()=>.8+.36*r());
    const at=(i,k,y)=>{const t=i/sides*TAU,q=rim[i%sides]*k*w/2,a=Math.cos(t)*q*long,b=Math.sin(t)*q;
      return [new V(x+a*Math.cos(turn)-b*Math.sin(turn),y+lean*a*.5-sink,z+a*Math.sin(turn)+b*Math.cos(turn)),Math.cos(t+turn),Math.sin(t+turn),ox+s*k*Math.cos(t),oy+s*k*Math.sin(t)];};
    const rows=(sides>5?[[1,-.25*h,.25],[1.02,.32*h,.5],[.7,.86*h,1.3]]:[[1,-.2*h,.3],[.74,.72*h,1]]).map(([k,y,up])=>
      Array.from({length:sides},(_,i)=>{const [p,a,b,u,v]=at(i,k,y);return this.put(p,new V(a,up,b),u/SHEET,v/SHEET,1,.43);}));
    const top=this.put(new V(x,h-sink,z),new V(lean*-.6,1,0),ox/SHEET,oy/SHEET,1,.43);
    for(let j=0;j+1<rows.length;j++)for(let i=0;i<sides;i++){const n=(i+1)%sides;this.tri(rows[j][i],rows[j+1][i],rows[j+1][n],rows[j][i],rows[j+1][n],rows[j][n]);}
    const last=rows.at(-1);for(let i=0;i<sides;i++)this.tri(last[i],top,last[(i+1)%sides]);
  }
  build(){
    const g=new THREE.BufferGeometry();
    for(const [name,a,n] of [['position',this.p,3],['normal',this.n,3],['uv',this.t,2],['part',this.k,2]])g.setAttribute(name,new THREE.BufferAttribute(new Float32Array(a),n));
    g.setIndex(this.i);
    // Marked like a tree without a bole: the game then keeps this art instead of a scanned shrub of the maquis.
    g.userData.trunk=[0,0,0,0];
    return g;
  }
}
const polar=(a,k,y)=>new V(Math.cos(a)*k,y,Math.sin(a)*k);
/** An old bush vine: a stump thick as an arm, a knuckled head, arms, and this year's canes hanging in leaf. */
function gobletVine(seed){
  const r=rng(seed),far=new Shape(),near=new Shape(),bend=r()*TAU,lean=.05+.1*r(),H=.3+.08*r();
  // Wood runs along smooth curves, thick at the knuckles.
  const limb=(shape,points,radii,rings,sides,knots)=>{
    const line=new THREE.CatmullRomCurve3(points),n=radii.length-1;
    shape.tube(Array.from({length:rings},(_,i)=>{const t=i/(rings-1),k=Math.min(n-1,Math.floor(t*n));return [line.getPoint(t),lerp(radii[k],radii[k+1],t*n-k)];}),sides,knots);
  };
  const head=polar(bend,lean,H);
  limb(far,[new V(0,-.16,0),polar(bend+3,.012,.02),polar(bend+2.2,.03+.03*r(),H*.45),polar(bend,lean*.72,H*.8),head,head.clone().add(new V(0,.05,0))],[.082,.066,.05,.05,.068,.022],10,8,.36);
  const heart=new V(head.x*.8,.46,head.z*.8),arms=3+Math.floor(2*r()),canes=[];
  for(let i=0;i<arms;i++){
    const a=bend+i*TAU/arms+.6*(r()-.5),out=.15+.09*r(),tip=head.clone().add(polar(a,out,.09+.09*r())),elbow=head.clone().lerp(tip,.5).add(new V(0,-.03+.05*r(),0));
    limb(far,[head.clone().add(new V(0,-.03,0)),elbow,tip,tip.clone().add(polar(a,.01,.035))],[.044,.034,.03,.012],6,6,.4);
    for(let k=0;k<3;k++)canes.push([tip,a+(k-1)*.75+.4*(r()-.5)]);
  }
  for(const [root,a] of canes){
    const rise=.12+.2*r(),out=.18+.17*r(),q=root.clone().add(polar(a,out*.5,rise)),e=root.clone().add(polar(a,out,rise-.08-.24*r()));
    limb(near,[root,q,e],[.0052,.0042,.0025],9,3,0);
    const curve=new THREE.QuadraticBezierCurve3(root,q.clone().add(new V(0,.05,0)),e);
    for(let k=0;k<6;k++){
      const t=.12+.88*(k+r()*.6)/6,p=curve.getPoint(Math.min(1,t)),side=polar(a+(k%2?1.5:-1.5)+.5*(r()-.5),.05+.05*r(),(r()-.45)*.07);p.add(side);
      const face=p.clone().sub(heart).normalize().multiplyScalar(.75).add(new V((r()-.5)*.9,.5+.5*r(),(r()-.5)*.9)).normalize();
      const size=.15+.09*r(),deep=clamp(.3+1.5*Math.hypot(p.x-heart.x,(p.y-heart.y)*.9,p.z-heart.z));
      near.card(p,face,new V((r()-.5)*1.1,-.35-.65*r(),(r()-.5)*1.1).normalize().negate(),size,size,cell.small[Math.floor(4*r()*.999)],heart,deep,.13+.16*r(),r()<.5);
    }
  }
  // broad sprays carry the crown from afar and close the gaps from near
  for(let i=0;i<17;i++){
    const f=(i+.5)/17,a=i*2.4+.5*r(),up=1-1.55*f,k=Math.sqrt(Math.max(.06,1-up*up*.92));
    const p=new V(heart.x+Math.cos(a)*k*(.27+.05*r()),heart.y+up*.26+.04,heart.z+Math.sin(a)*k*(.27+.05*r()));
    const face=p.clone().sub(heart).normalize().add(new V((r()-.5)*.6,.32,(r()-.5)*.6)).normalize(),size=.31+.1*r();
    far.card(p,face,new V((r()-.5)*.9,1,(r()-.5)*.9).normalize(),size,size,r()<.72?cell.sprayA:cell.sprayB,heart,clamp(.56+.36*up+.2*r()),.16,r()<.5);
  }
  const ball=new THREE.IcosahedronGeometry(1,0),berry=mergeVertices(ball);
  for(let b=0;b<3;b++){
    const a=bend+b*2.1+r(),c=polar(a,.2+.07*r(),.36+.1*r()).add(new V(head.x*.7,0,head.z*.7));
    for(let i=0;i<19;i++){
      const y=i/19,w=.03*(1-y*.8)*(i%3?1:.45),t=i*2.4,s=.0115+.003*r(),o=new V(c.x+Math.cos(t)*w,c.y-y*.11+.006*r(),c.z+Math.sin(t)*w),base=near.p.length/3;
      for(const [x,yy,z] of berry.v)near.put(new V(o.x+x*s,o.y+yy*s,o.z+z*s),new V(x,yy,z),(cell.grape[0]+20+12*x)/SHEET,(cell.grape[1]+32-24*yy)/SHEET,1,.43);
      near.tri(...berry.i.map(k=>base+k));
    }
  }
  return [far.build(),near.build()];
}
function mergeVertices(g){
  const p=g.attributes.position,v=[],i=[],seen=new Map();
  for(let k=0;k<p.count;k++){
    const q=[p.getX(k),p.getY(k),p.getZ(k)],key=q.map(a=>a.toFixed(3)).join();
    if(!seen.has(key)){seen.set(key,v.length);v.push(q);}
    i.push(seen.get(key));
  }
  return {v,i};
}
function lavenderBush(seed){
  const r=rng(seed),far=new Shape(),near=new Shape(),heart=new V(0,.02,0);
  const fans=(s,n,size,low)=>{
    for(let i=0;i<n;i++){
      const a=i*2.4+r(),t=low+(1.05-low)*Math.sqrt((i+.5)/n),dir=new V(Math.cos(a)*Math.sin(t),Math.cos(t),Math.sin(a)*Math.sin(t));
      const h=size*(.85+.3*r())*(1-.12*t),face=new V(Math.cos(a+1.5),.25,Math.sin(a+1.5)).add(new V(r()-.5,0,r()-.5)).normalize();
      s.card(dir.clone().multiplyScalar(h*.46).add(new V(0,-.03,0)),face,dir,h*.62,h,cell.lavender,heart,.62+.35*Math.cos(t),.07,r()<.5);
    }
  };
  fans(far,9,.56,.1);fans(near,15,.5,.25);
  return [far.build(),near.build()];
}
function litter(seed){
  const r=rng(seed),s=new Shape(),R=1.32,place=()=>{const a=r()*TAU,d=R*Math.sqrt(r());return [Math.cos(a)*d,Math.sin(a)*d];};
  for(let i=0;i<5;i++){const w=.1+.14*r();s.stone(r,...place(),w,w*(.22+.2*r()),9,cell.stone,.01);}
  for(let i=0;i<22;i++){const w=.04+.07*r();s.stone(r,...place(),w,w*(.3+.25*r()),6,cell.stone,.004);}
  for(let i=0;i<36;i++){const w=.02+.03*r();s.stone(r,...place(),w,w*(.4+.3*r()),4,cell.stone);}
  for(let i=0;i<9;i++){const w=.04+.07*r();s.stone(r,...place(),w,w*(.2+.2*r()),6,cell.clod,.004);}
  return s.build();
}
function weed(seed){
  const r=rng(seed),s=new Shape();
  for(let i=0;i<5;i++){
    const a=i*1.26+r(),h=.2+.16*r();
    s.card(polar(a,.05*r(),h*.44),polar(a+1.57,1,.1).normalize(),new V((r()-.5)*.5,1,(r()-.5)*.5),h*1.35,h,cell.weed,new V(0,-.3,0),.8,.06,r()<.5);
  }
  return s.build();
}

/** Every plant of the plots. `material(texture, sway, reach)` gives the foliage shader. */
export function pocketPlants(material){
  const art=sheet(),out=[],d=new THREE.Object3D(),up=new V(0,1,0),tilt=new THREE.Quaternion(),yaw=new THREE.Quaternion();
  const lay=(shapes,places,size,mat,reach)=>{
    const patches=new Map();
    places.forEach((p,i)=>{
      const key=Math.floor(p[0]/size)+','+Math.floor(p[2]/size)+','+i%shapes.length;
      if(!patches.has(key))patches.set(key,[]);
      patches.get(key).push(p);
    });
    for(const [key,list] of patches){
      const mesh=new THREE.InstancedMesh(shapes[+key.split(',')[2]],mat,list.length);
      list.forEach(([x,y,z,s,turn,tall=1,n],i)=>{
        yaw.setFromAxisAngle(up,turn);
        d.position.set(x,y,z);d.quaternion.copy(n?tilt.setFromUnitVectors(up,n).multiply(yaw):yaw);d.scale.set(s,s*tall,s);
        d.updateMatrix();mesh.setMatrixAt(i,d.matrix);
      });
      mesh.computeBoundingSphere();
      out.push(Object.assign(mesh,{reach}));
    }
  };
  const vines=[11,29,47,83].map(gobletVine),bushes=[5,17,71].map(lavenderBush);
  const farMat=material(art,.03,620),nearMat=material(art,.03,64),ground=material(art,0,52);
  lay(vines.map(v=>v[0]),pocket.vines,58,farMat,620);
  lay(vines.map(v=>v[1]),pocket.vines,44,nearMat,64);
  lay(bushes.map(v=>v[0]),pocket.lavender,58,farMat,620);
  lay(bushes.map(v=>v[1]),pocket.lavender,44,nearMat,64);
  lay([3,8,21].map(litter),pocket.litter,40,ground,52);
  lay([4,9].map(weed),pocket.weeds,44,nearMat,64);
  console.log('[loza]',pocket.vines.length,'vines,',pocket.lavender.length,'lavender,',pocket.litter.length,'stone beds,',pocket.weeds.length,'weeds in',out.length,'patches;',
    [vines[0][0],vines[0][1],bushes[0][0],bushes[0][1],out.at(-3)?.geometry].map(g=>g?.attributes.position.count).join('/'),'vertices each');
  for(const list of Object.values(pocket))list.length=0;
  return out;
}
