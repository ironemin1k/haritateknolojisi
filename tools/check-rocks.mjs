// Finds loose stones that hang free: the drawn corners of every 'rock' solid against the ground below them.
// The country behind the coast is surveyed while the world is built, so the game writes its ground out first:
//   CoastRun.exe --heights FILE, then GROUND=FILE [DATA=FOLDER] node tools/check-rocks.mjs [list]
import {openSync,readSync,readFileSync,closeSync} from 'node:fs';
const land=await import('../generators/world/land.js');
const {nearest,roadAt}=await import('../generators/road/path.js');
const g=readFileSync(process.env.GROUND), survey=new Float32Array(g.buffer,g.byteOffset,g.length>>2);
const at=(i,j)=>survey[(j*4096+i)*2];
const ground=(x,z)=>{
  if(z>-300){
    const y=land.groundHeight(x,z), n=nearest(x,z);
    if(!n)return y;
    const r=roadAt(n.s,{}), off=Math.abs(n.u)-r.hw;
    return off<(n.u>0?.75:1)&&n.d<9 ? Math.max(y,r.y-.05) : y;
  }
  const u=(x+8192)/4,v=(z+6794)/4,i=Math.floor(u),j=Math.floor(v),a=u-i,b=v-j;
  return (at(i,j)*(1-a)+at(i+1,j)*a)*(1-b)+(at(i,j+1)*(1-a)+at(i+1,j+1)*a)*b;
};
const file=name=>process.env.DATA?process.env.DATA+'/'+name:new URL('../bin/data/'+name,import.meta.url);
const db=JSON.parse(readFileSync(file('scene.json'),'utf8')), fd=openSync(file('world.bin'),'r');
const streams=new Map();
const stream=id=>{
  if(!streams.has(id)){
    const [from,n]=db.resources[id].data, b=Buffer.alloc(n);
    readSync(fd,b,0,n,from);
    streams.set(id,new Float32Array(b.buffer,b.byteOffset,n>>2));
  }
  return streams.get(id);
};
const all=[];
for(const [id,kind,start,count,x,y,z] of db.landscape.solids){
  if(kind!=='rock'||count!==96)continue; // a loose stone of clutter.js; the outcrops belong on a face
  const v=stream(id); let low=1e9,lx=0,lz=0,touch=1e9,top=-1e9;
  for(let i=start*3;i<(start+count)*3;i+=3){
    if(v[i+1]<low)low=v[i+1],lx=v[i],lz=v[i+2];
    touch=Math.min(touch,v[i+1]-ground(v[i],v[i+2])); top=Math.max(top,v[i+1]);
  }
  const n=nearest(x,z), slope=Math.hypot(ground(x+.5,z)-ground(x-.5,z),ground(x,z+.5)-ground(x,z-.5));
  all.push({x,y,z,free:low-ground(lx,lz),touch,slope,size:top-low,wet:ground(x,z)<0&&low<.2,s:n?n.s:NaN,u:n?n.u:NaN});
}
closeSync(fd);
const line=r=>`s ${r.s.toFixed(0)} u ${r.u.toFixed(1)} at ${r.x.toFixed(1)} ${r.y.toFixed(1)} ${r.z.toFixed(1)} size ${r.size.toFixed(2)} free ${r.free.toFixed(2)} touch ${r.touch.toFixed(2)} slope ${r.slope.toFixed(2)}`;
const dry=all.filter(r=>!r.wet), open=dry.filter(r=>r.free>.3), clear=dry.filter(r=>r.touch>.05), steep=dry.filter(r=>r.slope>1.3&&r.size>.25);
console.log(`Loose stones ${all.length}, in the sea ${all.length-dry.length}. On land: low corner over 0.3 m up ${open.length}, touching nothing ${clear.length}, on ground too steep to lie ${steep.length}`);
if(process.argv[2]==='list')for(const [name,q] of [['open',open],['clear',clear],['steep',steep]])for(const r of q.sort((a,b)=>b.free-a.free))console.log(name,line(r));
