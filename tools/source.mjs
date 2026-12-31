// Use the local scene and audio generators only during the build.
import { registerHooks } from 'node:module';
import { readFileSync, mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
export const output = fileURLToPath(new URL(process.env.COAST_STAGE === '1' ? '../build-release/staging/' : '../bin/data/', import.meta.url));
mkdirSync(output,{recursive:true});
globalThis.location = {search:'?q='+(process.env.COAST_QUALITY || 'high')};
registerHooks({
  resolve(id, ctx, next) {
    if (id.startsWith('three/')) return next(id,{...ctx,parentURL:import.meta.url});
    return next(id,ctx);
  },
  load(url,ctx,next) {
    if(url.endsWith('.glb?url')) return {format:'module',shortCircuit:true,source:'export default "data:application/octet-stream;base64,'+readFileSync(new URL(url)).toString('base64')+'"'};
    if(!url.startsWith(new URL('../generators/',import.meta.url).href)) return next(url,ctx);
    let src = readFileSync(new URL(url),'utf8');
    // Expose the generator's private data for serialization, in memory only.
    if(url.endsWith('/people.js')) src=src.replace('count: n,','list, count: n,');
    if(url.endsWith('/boats.js')) src=src.replace('    meshes,','    boats, meshes,');
    if(url.endsWith('/birds.js')) {
      src=src.replace('    mesh,','    birds, mesh,');
      // Read parameters from the exact paths selected by the obstruction test.
      for(const [name,params] of [
        ['circle','type:0,x:cx+ox,y:h+lift,z:cz+oz,angle:a0+turn,speed,rr,w:wob'],
        ['follow','type:1,boat:working.indexOf(boat),y:h+lift,angle:a0,speed,rr,back'],
        ['burst','type:2,x:sx,y:sy,z:sz,angle:a0,speed:spin,rr,w,rise:rise+lift,late,tx:TOWER.x,tz:TOWER.z']
      ]){
        const start=src.indexOf('const '+name+' =');
        const pos=src.indexOf('(t, out) => {',start)+'(t, out) => {'.length;
        src=src.slice(0,pos)+'if(out===null)return {'+params+'};'+src.slice(pos);
      }
    }
    if(url.endsWith('/engine.js')) src+='\nexport {loop};';
    if(url.endsWith('/math.js')) src+='\nexport {PERM, VAL};';
    return {shortCircuit:true,format:'module',source:src};
  }
});
