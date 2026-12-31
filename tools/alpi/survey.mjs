// Ground of the original world on a 4 m grid, the starting point of the mountains.
//   node tools/alpi/survey.mjs WORK
import {pathToFileURL} from 'node:url';
import fs from 'node:fs';
import {Worker,isMainThread,workerData,parentPort} from 'node:worker_threads';
const x0=-8192,z0=-6794,W=4096,H=2048;
if(isMainThread){
  const N=4,parts=[];
  await Promise.all([...Array(N)].map((_,k)=>new Promise((ok,no)=>{
    const w=new Worker(new URL(import.meta.url),{workerData:{k,N,base:process.cwd()}});
    w.on('message',m=>{parts[k]=m;ok()});w.on('error',no);
  })));
  const out=new Float32Array(W*H);
  parts.forEach((p,k)=>{for(let j=k,n=0;j<H;j+=N,n++)out.set(p.h.subarray(n*W,n*W+W),j*W)});
  fs.writeFileSync(process.argv[2]+'/old4.f32',Buffer.from(out.buffer));
  fs.writeFileSync(process.argv[2]+'/shore.f32',Buffer.from(parts[0].s.buffer));
}else{
  const {k,N,base}=workerData;
  const land=await import(pathToFileURL(base+'/generators/world/land.js'));
  const rows=Math.ceil((H-k)/N),h=new Float32Array(rows*W),s=new Float32Array(W);
  for(let j=k,n=0;j<H;j+=N,n++)for(let i=0;i<W;i++)h[n*W+i]=land.groundHeight(x0+i*4,z0+j*4);
  for(let i=0;i<W;i++)s[i]=land.shoreZ(x0+i*4);
  parentPort.postMessage({h,s});
}
