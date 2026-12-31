// Croatian road signs: the art (after the national sign ordinance) and the plates that carry it.
// Everything is drawn into the rows of the shared sign atlas that the shops leave free.
import {MAT} from './mesher.js';
import {signRows} from './insegne.js';

const YELLOW='#fdc31c',LEMON='#ffdf12',INK='#0c0c0d',WHITE='#f6f6f2',BLUE='#0d4c93',ROADBLUE='#17669c',BROWN='#6d3517',RED='#d1101a',GREEN='#00853e';
const font=(px,style='bold')=>`${style} ${px}px Bahnschrift, Arial`;
const wide=1024,tall=256*signRows;

function text(g,str,x,y,px,{align='left',max=1e4,style='bold'}={}){
  g.textAlign=align;g.textBaseline='alphabetic';g.font=font(px,style);
  const w=g.measureText(str).width;
  if(w>max){g.font=font(px,style+' condensed');}
  g.fillText(str,x,y,max);
  return Math.min(max,g.measureText(str).width);
}
function round(g,x,y,w,h,r){
  g.beginPath();g.moveTo(x+r,y);
  g.arcTo(x+w,y,x+w,y+h,r);g.arcTo(x+w,y+h,x,y+h,r);g.arcTo(x,y+h,x,y,r);g.arcTo(x,y,x+w,y,r);g.closePath();
}
/** A field with the thin inset line every Croatian board has. */
function field(g,x,y,w,h,bg,fg,line=5,inset=5,r=16){
  g.fillStyle=bg;g.fillRect(x,y,w,h);
  g.strokeStyle=fg;g.lineWidth=line;round(g,x+inset+line/2,y+inset+line/2,w-2*inset-line,h-2*inset-line,r);g.stroke();
  g.fillStyle=fg;
}
/** Number of a state road: white on blue, white line. Returns its width. */
function shield(g,x,y,label,h){
  const w=h*(.62+.42*label.length);
  g.save();g.fillStyle=ROADBLUE;round(g,x,y,w,h,h*.14);g.fill();
  g.strokeStyle=WHITE;g.lineWidth=h*.06;round(g,x+h*.07,y+h*.07,w-h*.14,h-h*.14,h*.1);g.stroke();
  g.fillStyle=WHITE;text(g,label,x+w/2,y+h*.775,h*.76,{align:'center'});g.restore();
  return w;
}
function arrow(g,x,y,size,turn){
  g.save();g.translate(x,y);g.rotate(turn);g.lineWidth=size*.2;g.lineCap='butt';g.lineJoin='miter';
  g.beginPath();g.moveTo(-size*.5,0);g.lineTo(size*.4,0);g.stroke();
  g.beginPath();g.moveTo(size*.02,-size*.42);g.lineTo(size*.44,0);g.lineTo(size*.02,size*.42);g.stroke();
  g.restore();
}
/** Names left, kilometres right, the road's number on top. */
const distances=(road,rows)=>(g,w,h)=>{
  field(g,0,0,w,h,YELLOW,INK);
  shield(g,24,16,road,40);
  const pitch=(h-72)/rows.length;
  rows.forEach(([name,km],i)=>{
    const y=57+pitch*(i+.5)+20;
    text(g,name,28,y,56,{max:300});
    text(g,String(km),w-96,y,56,{align:'right'});text(g,'km',w-24,y,40,{align:'right'});
  });
};
/** What the next junction leads to, with how far off it is on the white strip. */
const ahead=(rows,road,far)=>(g,w,h)=>{
  const strip=58,top=h-strip;
  field(g,0,0,w,top,YELLOW,INK);
  rows.forEach((name,i)=>{
    const y=top*(i+.5)/rows.length+(rows.length>1?i?14:26:21),t=text(g,name,30,y,64,{max:330});
    if(i===rows.length-1)shield(g,48+t,y-46,road,46);
  });
  field(g,0,top,w,strip,WHITE,INK,4,4,8);
  text(g,far,w/2,h-15,42,{align:'center'});
};
/** The body of a pointer. The black tip is real metal on whichever side the turn is. */
const pointer=(name,{road,km,bg=YELLOW,fg=INK,px=74}={})=>Object.assign((g,w,h)=>{
  g.fillStyle=bg;g.fillRect(0,0,w,h);g.fillStyle=fg;
  g.fillRect(0,5,w,5);g.fillRect(0,h-10,w,5);
  let x=30;
  if(road)x+=shield(g,x,h/2-29,road,58)+18;
  const end=km?w-138:w-24;
  text(g,name,x,h/2+px*.36,px,{max:end-x});
  if(km)text(g,km+' km',w-22,h/2+18,50,{align:'right'});
},{open:fg===WHITE?[.86,.86,.84]:[.012,.012,.012]});
const town=(name)=>(g,w,h)=>{
  g.fillStyle=LEMON;g.fillRect(0,0,w,h);g.strokeStyle=INK;g.lineWidth=9;round(g,12,12,w-24,h-24,22);g.stroke();
  g.fillStyle=INK;text(g,name,w/2,h/2+30,86,{align:'center',max:w-60});
};
const icons={
  castle(g){g.fillRect(-34,-4,68,38);for(const x of [-34,-6,22])g.fillRect(x,-18,12,16);g.fillRect(-14,-34,28,40);for(const x of [-14,-3,8])g.fillRect(x,-42,6,10);
    g.save();g.fillStyle=BROWN;g.beginPath();g.arc(0,20,8,Math.PI,0);g.lineTo(8,34);g.lineTo(-8,34);g.fill();g.restore();},
  arches(g){g.fillRect(-38,-30,76,14);g.save();for(const x of [-38,-14,10,32])g.fillRect(x,-18,7,50);g.lineWidth=7;for(const x of [-23,1,24]){g.beginPath();g.arc(x,-2,11,Math.PI,0);g.stroke();}g.restore();},
  water(g){g.lineWidth=8;for(const y of [-16,4,24]){g.beginPath();g.moveTo(-38,y);for(let i=0;i<4;i++)g.quadraticCurveTo(-28+i*20,y+(i%2?12:-12),-18+i*19,y);g.stroke();}},
  view(g){g.beginPath();g.moveTo(-40,30);g.lineTo(-10,-24);g.lineTo(8,6);g.lineTo(20,-10);g.lineTo(40,30);g.fill();g.beginPath();g.arc(26,-26,9,0,7);g.fill();},
  pine(g){for(const [y,w] of [[-36,18],[-18,26],[2,34]]){g.beginPath();g.moveTo(0,y-6);g.lineTo(w,y+24);g.lineTo(-w,y+24);g.fill();}g.fillRect(-5,24,10,14);},
  house(g){g.beginPath();g.moveTo(-40,0);g.lineTo(0,-34);g.lineTo(40,0);g.fill();g.fillRect(-28,0,56,34);g.save();g.fillStyle=BROWN;g.fillRect(-8,10,16,24);g.restore();},
  beach(g){g.beginPath();g.arc(-4,-4,34,Math.PI*1.08,Math.PI*2.02);g.fill();g.fillRect(-6,-8,6,44);g.fillRect(-40,32,80,6);}
};
/** Brown board for a sight: white pictogram, white letters, how far to the gravel. */
const sight=(name,icon,sub)=>(g,w,h)=>{
  field(g,0,0,w,h,BROWN,WHITE,4,5,12);
  g.save();g.translate(62,h/2+2);g.scale(.98,.98);g.strokeStyle=WHITE;icons[icon](g);g.restore();
  // sights off the road all lie to the right of whoever reads the board
  text(g,name,118,sub?h*.5:h/2+22,60,{max:w-(sub?212:140)});
  if(sub){text(g,sub,120,h*.84,34,{max:w-220});g.strokeStyle=WHITE;arrow(g,w-52,h/2,62,0);}
};
const street=(name)=>(g,w,h)=>{
  field(g,0,0,w,h,'#143f7c',WHITE,4,6,8);
  text(g,name,w/2,h/2+22,62,{align:'center',max:w-44});
};
const banner=(left,right)=>(g,w,h)=>{
  g.fillStyle=BLUE;g.fillRect(0,0,w,h);
  for(let i=0;i<4;i++)for(let j=0;j<5;j++)for(const x of [0,w-4*h/5]){
    g.fillStyle=(i+j)%2?WHITE:RED;g.fillRect(x+i*h/5,j*h/5,h/5+.5,h/5+.5);
  }
  g.fillStyle=WHITE;text(g,left,112,h/2+18,52,{max:470});
  text(g,right,w-112,h/2+27,78,{align:'right',max:300});
};
const stroke=(g,pts,w)=>{g.lineWidth=w;g.lineCap='butt';g.lineJoin='round';g.beginPath();pts.forEach(p=>g.lineTo(...p));g.stroke();};
/** Warning triangle, drawn on a square cell; the plate itself is cut to shape. */
const warning=(draw)=>(g,w,h)=>{
  g.fillStyle=RED;g.fillRect(0,0,w,h);
  g.save();g.scale(w/192,h/192);
  g.fillStyle=WHITE;g.beginPath();g.moveTo(96,50);g.lineTo(163,164);g.lineTo(29,164);g.closePath();g.fill();
  g.fillStyle=g.strokeStyle=INK;draw(g);g.restore();
};
const signsDrawn={
  bends(g){stroke(g,[[86,158],[86,134],[104,118],[104,96],[92,82]],11);g.beginPath();g.moveTo(80,66);g.lineTo(106,76);g.lineTo(84,94);g.fill();},
  wind(g){stroke(g,[[62,158],[62,92]],5);g.lineWidth=3;
    g.beginPath();g.moveTo(64,92);g.lineTo(134,112);g.lineTo(131,126);g.lineTo(64,118);g.closePath();g.fill();
    g.fillStyle=RED;for(const [a,b] of [[80,92],[106,118]]){const p=t=>[92+(t-64)*20/70,118+(t-64)*8/67];g.beginPath();g.moveTo(a,p(a)[0]);g.lineTo(b,p(b)[0]);g.lineTo(b,p(b)[1]);g.lineTo(a,p(a)[1]);g.fill();}},
  rocks(g){g.beginPath();g.moveTo(152,160);g.lineTo(104,160);g.lineTo(110,128);g.lineTo(104,104);g.lineTo(112,84);g.lineTo(118,96);g.fill();
    for(const [x,y,r] of [[88,104,7],[78,122,9],[92,136,8],[62,142,9],[76,154,8],[50,157,6]]){g.beginPath();for(let i=0;i<5;i++)g.lineTo(x+r*Math.cos(i*1.26+x),y+r*Math.sin(i*1.26+x));g.fill();}},
  deer(g){stroke(g,[[70,124],[104,112]],19);stroke(g,[[104,110],[116,90],[126,92]],9);stroke(g,[[70,126],[54,142],[48,156]],6);stroke(g,[[74,128],[66,150]],6);
    stroke(g,[[106,118],[124,126],[132,140]],5);stroke(g,[[102,120],[116,134],[114,146]],5);stroke(g,[[116,90],[106,74],[108,64]],3.5);stroke(g,[[112,80],[100,74]],3);stroke(g,[[118,88],[120,72]],3);}
};
const limit=(n)=>(g,w,h)=>{
  g.fillStyle=RED;g.fillRect(0,0,w,h);g.fillStyle=WHITE;g.beginPath();g.arc(w/2,h/2,w*.385,0,7);g.fill();
  g.fillStyle=INK;text(g,String(n),w/2,h/2+w*.19,w*.52,{align:'center'});
};
const kilometre=(road,section,km)=>(g,w,h)=>{
  field(g,0,0,w,h,WHITE,INK,3,2,7);
  g.fillRect(4,h*.44,w-8,3);
  g.fillStyle=ROADBLUE;round(g,8,8,w*.46,h*.32,4);g.fill();
  g.fillStyle=WHITE;text(g,road,8+w*.23,h*.345,27,{align:'center'});
  g.fillStyle=INK;text(g,section,w-14,h*.36,28,{align:'right'});
  text(g,'km',10,h*.87,24);text(g,km,w-12,h*.89,44,{align:'right',max:w*.62});
};
/** Farm boards are lettered by hand, on whatever board was left over. */
const farm=(bg,fg,head,lines,foot)=>(g,w,h)=>{
  g.fillStyle=bg;g.fillRect(0,0,w,h);
  g.globalAlpha=.10;for(let i=0;i<40;i++){g.fillStyle=i%2?'#000':'#fff';g.fillRect(0,(i*37)%h,w,1+i%3);}g.globalAlpha=1;
  g.fillStyle=fg;g.strokeStyle=fg;g.lineWidth=5;g.strokeRect(12,12,w-24,h-24);
  const hand=(s,x,y,px,max)=>{g.textAlign='center';g.textBaseline='alphabetic';g.font=`bold ${px}px Georgia, serif`;g.fillText(s,x,y,max);};
  hand(head,w/2,h*.27,h*.17,w-60);
  g.fillRect(60,h*.335,w-120,3);
  lines.forEach((s,i)=>hand(s,w/2,h*(lines.length>1?.565+i*.24:.64),h*(lines.length>1?.225:.27),w-52));
  if(foot)hand(foot,w/2,h*.89,h*.13,w-80);
};
function bridge(g,w,h){
  field(g,0,0,w,h,BLUE,WHITE,5,6,16);
  g.save();g.translate(w/2,h*.36);g.strokeStyle=WHITE;stroke(g,[[-190,-34],[190,-34]],10);
  g.lineWidth=9;g.beginPath();g.ellipse(0,50,130,76,0,Math.PI,0);g.stroke();
  for(const x of [-160,-108,-58,58,108,160])stroke(g,[[x,-34],[x,Math.abs(x)>130?50:50-76*Math.sqrt(Math.max(0,1-(x/130)**2))]],6);
  g.restore();
  text(g,'Most Zora',30,h-36,66,{max:310});text(g,'472 m',w-30,h-36,48,{align:'right'});
}

// name: [pixels across, pixels down, metres across, art]
const art={
  d8west:[512,256,2.9,distances('D8',[['Omiš',37],['Split',62],['Zagreb',446]])],
  d8east:[512,192,2.9,distances('D8',[['Makarska',14],['Dubrovnik',151]])],
  d62north:[512,192,2.9,distances('D62',[['Vrgorac',28],['Zagreb',446]])],
  d62south:[512,256,2.9,distances('D62',[['Stara Luka',5],['Makarska',14],['Split',62]])],
  village500:[512,256,2.9,ahead(['Gornje Selo'],'D512','500 m')],
  coast500:[512,256,2.9,ahead(['Stara Luka','Dubrovnik'],'D8','500 m')],
  pass200:[512,256,2.9,ahead(['Prijevoj Bura'],'D512','200 m')],
  bridge:[512,192,2.9,bridge],
  vineyard:[512,256,1.9,farm('#5b1f2a','#f1dca6','OPG  Pod lukovima',['VINOGRADI'],'Bucavac • degustacija vina')],
  honey:[512,256,1.5,farm('#e9dfc6','#5a3512','OPG  Pod lukovima',['MED','MASLINOVO ULJE'])],
  figs:[512,256,1.5,farm('#39512f','#f3ecd2','DOMAĆE',['VINO • SMOKVE','RAKIJA'])],
  start:[1024,96,8.4,banner('D512  Prijevoj Bura','START')],
  finish:[1024,96,8.4,banner('Prijevoj Bura  228 m','CILJ')],
  toPass:[512,112,2.3,pointer('Prijevoj Bura',{road:'D512'})],
  toVillage:[512,112,2.3,pointer('Gornje Selo',{road:'D512'})],
  toValley:[512,112,2.3,pointer('Zlatno polje',{road:'D62'})],
  toCoast:[512,112,2.3,pointer('Sunčana obala',{road:'D8'})],
  toPines:[512,112,1.9,pointer('Borova šuma',{bg:BROWN,fg:WHITE,px:70})],
  toLodge:[512,112,1.7,pointer('Planinarski dom',{bg:'#f2f0e6',fg:INK,px:62})],
  oldTown:[512,144,2.1,town('Stara Luka')],
  village:[512,144,2.1,town('Gornje Selo')],
  fortress:[512,144,2.5,sight('Utvrda Sokolgrad','castle','makadam 50 m')],
  arches:[512,144,2.5,sight('Put lukova','arches','makadam 50 m')],
  river:[512,144,2.5,sight('Zora','water','makadam 50 m')],
  lake:[512,144,2.5,sight('Stakleno jezero','water','makadam 50 m')],
  terrace:[512,112,2.3,sight('Vidikovac Terasa','view')],
  serpentine:[512,112,2.3,pointer('Serpentine',{road:'D512'})],
  lodge:[512,112,4.4,sight('Dom Borova šuma','house')],
  square:[512,112,1.1,street('Trg pod zvonikom')],
  olives:[512,112,1.1,street('Ulica maslina')],
  market:[512,112,1.1,street('Tržna ulica')],
  bends:[192,192,.95,warning(signsDrawn.bends)],
  wind:[192,192,.95,warning(signsDrawn.wind)],
  rocks:[192,192,.95,warning(signsDrawn.rocks)],
  deer:[192,192,.95,warning(signsDrawn.deer)],
  limit50:[128,128,.62,limit(50)],
  limit70:[128,128,.62,limit(70)],
  bura:[192,56,.95,(g,w,h)=>{field(g,0,0,w,h,WHITE,INK,3,2,6);text(g,'BURA',w/2,h*.79,45,{align:'center'});}],
  zone:[192,56,.95,(g,w,h)=>{field(g,0,0,w,h,WHITE,INK,3,2,6);text(g,'0 – 2 km',w/2,h*.76,36,{align:'center'});}],
};
[['D8','26','4'],['D8','26','5'],['D512','2','1'],['D512','2','2'],['D62','4','11'],['D62','4','14']]
  .forEach(([road,section,km])=>{art[`km${road}-${km}`]=[144,112,.52,kilometre(road,section,km)];});

// Shelves, tallest first, in the two runs of rows that belong to the road: the first seven and the last five.
const place={};
{
  const shelves=[];
  let runs=[[0,1792],[tall-1280,tall]];
  for(const [name,[w,h]] of Object.entries(art).sort((a,b)=>b[1][1]-a[1][1]||b[1][0]-a[1][0])){
    let shelf=shelves.find(s=>s.h>=h&&s.x+w<=wide);
    if(!shelf){
      const run=runs.find(r=>r[0]+h<=r[1]);
      if(!run)throw Error('The sign atlas is full at '+name);
      shelves.push(shelf={x:0,y:run[0],h});run[0]+=h;
    }
    place[name]=[shelf.x,shelf.y];shelf.x+=w;
  }
}
export function paintSigns(g){
  for(const [name,[w,h,,draw]] of Object.entries(art)){
    g.save();g.translate(...place[name]);
    g.beginPath();g.rect(0,0,w,h);g.clip();draw(g,w,h);g.restore();
  }
}
/** Metres across and down. */
export const signSize=(name,k=1)=>[art[name][2]*k,art[name][2]*k*art[name][1]/art[name][0]];
const zinc=[.40,.41,.41],alu=[.33,.335,.335];
const outline={
  board:(w,h)=>{const r=Math.min(.055,h*.2),q=r*.3;return [[q,q],[r,0],[w-r,0],[w-q,q],[w,r],[w,h-r],[w-q,h-q],[w-r,h],[r,h],[q,h-q],[0,h-r],[0,r]];},
  disc:(w,h)=>Array.from({length:18},(_,i)=>[w/2+w/2*Math.cos(i*Math.PI/9),h/2+h/2*Math.sin(i*Math.PI/9)]),
  // the red margin of the cell runs past the plate, so only its shape is cut here
  triangle:(w,h)=>[[.05,.06],[.09,.035],[.91,.035],[.95,.06],[.955,.1],[.54,.87],[.5,.892],[.46,.87],[.045,.1]].map(([x,y])=>[x*w,y*h]),
};
/** One plate facing +z, its lower edge at y, centred on x. `point`: -1 or 1 adds the black tip of a pointer on that side. */
export function signPlate(m,name,x,y,z,{k=1,shape='board',point=0,back=true}={}){
  const [W,H]=signSize(name,k),[pw,ph]=art[name],[px,py]=place[name];
  const rim=point?[[0,0],[W,0],[W,H],[0,H]]:outline[shape](W,H);
  const world=([u,v],d=0)=>[x-W/2+u,y+v,z+d];
  const st=([u,v])=>[(px+1+(pw-2)*u/W)/wide,1-(py+1+(ph-2)*(1-v/H))/tall];
  m.face(rim.map(p=>world(p)),[1,1,1],MAT.direction).lastUVs(rim.map(st));
  // the line that closes the field, except where the tip grows out of it
  const line=art[name][3].open;
  if(line)for(const e of [-1,1])if(e!==point){
    const a=e<0?W*.008:W*.982,b=a+W*.010;
    m.face([[a,H*.05],[b,H*.05],[b,H*.95],[a,H*.95]].map(p=>world(p,.003)),line,MAT.paint);
  }
  const tip=point?[[point>0?W:0,0],[point>0?W+H*.62:-H*.62,H/2],[point>0?W:0,H]]:null;
  if(tip){
    const cut=H*.2,X=point>0?W:0,flip=a=>point>0?a:a.reverse();
    // the field runs on into the point, then the black chevron closes it
    m.face(flip([[X,0],[X+point*H*.36,H/2],[X,H]]).map(p=>world(p)),[1,1,1],MAT.direction)
      .lastUVs(flip([[0,0],[1,1],[0,2]]).map(([a,b])=>[(px+8+a*6)/wide,1-(py+ph*.34+b*6)/tall]));
    for(const s of [0,1]){
      const e=s?H:0;
      const q=[[X-point*cut*.2,e],[X+point*cut,e],[X+point*H*.62,H/2],[X+point*H*.34,H/2]];
      m.face((point>0)===(s===0)?q.map(p=>world(p,.002)):q.reverse().map(p=>world(p,.002)),line??[.012,.012,.012],MAT.paint);
    }
  }
  if(!back)return;
  const all=point>0?[...rim.slice(0,2),tip[1],...rim.slice(2)]:point<0?[...rim,tip[1]]:rim;
  m.face(all.map(p=>world(p,-.028)).reverse(),alu,MAT.metal);
  for(let i=0;i<all.length;i++){
    const a=all[i],b=all[(i+1)%all.length];
    m.face([world(a,-.028),world(b,-.028),world(b),world(a)],alu,MAT.metal);
  }
}
/** Galvanised tube posts with the plates clamped in front of them. Drawn in the caller's frame, facing +z.
 *  plates: [[name, height of the lower edge, options]...]. One breakable 'sign' with its post and its plates. */
export function signpost(m,plates,{posts=null,foot=-.45,solid=true,top=null}={}){
  const first=m.count;
  const width=Math.max(...plates.map(([n,,o])=>signSize(n,o?.k)[0])),stand=posts??(width>1.25?[-width*.33,width*.33]:[0]);
  const high=top??Math.max(...plates.map(([n,y,o])=>y+signSize(n,o?.k)[1]*(o?.shape==='triangle'?.72:.94)));
  const r=width>1.6?.045:.032;
  for(const x of stand)m.lathe(x,-r-.03,[[r,foot],[r,high],[r*.3,high+.02]],8,zinc,MAT.metal);
  const plate=m.count;
  for(const [name,y,o] of plates){
    signPlate(m,name,o?.x??0,y,0,o);
    const [w,h]=signSize(name,o?.k);
    for(const f of h>.5?[.24,.72]:[.5])m.box(o?.x??0,y+h*f-.02,-.04,Math.min(w*.8,Math.max(.2,(stand.at(-1)-stand[0])+.24)),.04,.022,zinc,MAT.metal,{bottom:true});
  }
  if(solid){
    const span=stand.at(-1)-stand[0]+.12;
    m.solid(first,'sign',0,(high-.1)*.5,0,span,high+.1,.16);
    m.solids.at(-1).push([['post',0,plate-first],['plate',plate-first,m.count-plate]]);
  }
  return high;
}

/** Which way a plate must turn to face whoever drives along `dir` past the road point p. */
export const facing=(p,dir=1)=>Math.atan2(-dir*p.hx,-dir*p.hz);
/** Plastic edge post: slanted black band, red reflector on the right of the road, white on the left.
 *  Local x runs with the road; `side` is 1 on the right of it. */
export function delineator(m,side,foot=-.12){
  const white=[.74,.74,.71],ring=(h,s)=>[[-.05,-.06],[.05,-.06],[.05,.06],[-.05,.06]].map(([x,z])=>[x,h-s*side*z,z]);
  const rings=[ring(foot,0),ring(.60,.9),ring(.80,.9),ring(.92,.55)];
  for(let k=0;k<3;k++)for(let i=0;i<4;i++){
    const j=(i+1)%4;
    m.face([rings[k][j],rings[k][i],rings[k+1][i],rings[k+1][j]],k===1?[.018,.018,.02]:white,MAT.paint);
  }
  m.face([rings[3][3],rings[3][2],rings[3][1],rings[3][0]],white,MAT.paint);
  for(const x of [-1,1]){
    const q=[[x*.053,.655,x*.026],[x*.053,.655,-x*.026],[x*.053,.775,-x*.026],[x*.053,.775,x*.026]];
    m.face(q,x*side<0?[.78,.035,.02]:[.86,.86,.84],MAT.paint);
  }
}
