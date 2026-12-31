// Atmosphere, weather and shadow functions shared with the native mountain renderer.
//   node tools/alpi/skylib.mjs bin/data/wild/sky.wgsl
import '../source.mjs';
import fs from 'node:fs';
import path from 'node:path';
const {skyLib,shadowLib}=await import('../../generators/sky/lib.js');
const code=n=>(n.functionNode??n).code;
let text=[skyLib,shadowLib].map(code).join('\n');
if(!text.includes('var<uniform> solar:'))throw Error('Light block missing from the sky library');
text=text.replace(/\b(SUN|SUNCOL|ZEN|HOR|GLOW|SKYAMB|GNDAMB)\b/g,(_,key)=>'solar.'+key.toLowerCase()+'.xyz');
const out=process.argv[2];
fs.mkdirSync(path.dirname(out),{recursive:true});
fs.writeFileSync(out,text);
console.log('sky.wgsl',text.length);
