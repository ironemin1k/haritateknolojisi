// Offline, cylindrical storm panorama. No photographic inputs. Azimuth wraps
// in 3D and sampling stops at a common altitude above the camera.
// Pack optical coverage, diffuse irradiance and falling rain separately so
// the renderer can relight the cloud bank at night and during lightning.
import {createCanvas} from '@napi-rs/canvas';
import {writeFileSync} from 'node:fs';

const W=3072,H=512;
const canvas=createCanvas(W,H), ctx=canvas.getContext('2d');
const image=ctx.createImageData(W,H);
let seed=753165;
function rand(){
  seed=(Math.imul(seed,1664525)+1013904223)>>>0;
  return (seed>>>8)/16777216;
}
const field=Float32Array.from({length:128**3},rand);
const mix=(a,b,f)=>a+f*(b-a);
const sat=x=>Math.min(1,Math.max(0,x));
const smooth=x=>x*x*(3-2*x);
function noise(x,y,z){
  const i=Math.floor(x),j=Math.floor(y),k=Math.floor(z);
  const u=smooth(x-i),v=smooth(y-j),w=smooth(z-k);
  const a=i&127,b=(i+1)&127,c=(j&127)<<7,d=((j+1)&127)<<7,e=(k&127)<<14,f=((k+1)&127)<<14;
  return mix(mix(mix(field[a+c+e],field[b+c+e],u),mix(field[a+d+e],field[b+d+e],u),v),
             mix(mix(field[a+c+f],field[b+c+f],u),mix(field[a+d+f],field[b+d+f],u),v),w);
}
function density(x,y,z){
  const climate=noise(.31*x,7.2,.31*z);
  const bottom=.51+.46*climate+.185*noise(x,19,z);
  if(y<bottom-.14 || y>4.4) return 0;
  const u=x+.37*y,v=y*1.43;
  const mass=.56*noise(u*.81,v*.72,z*.81)+.29*noise(u*2,v*2,z*2)+.15*noise(x*4.9,y*4.9,z*4.9);
  const detail=.5*noise(u*9,v*9,z*9)+.26*noise(x*22,y*22,z*22)+.15*noise(z*49,v*49,x*49)+.09*noise(u*113,y*113,z*113);
  const base=y-bottom+.45*(mass-.5)+.21*(detail-.5);
  const billows=mass-.53+.42*(climate-.42)+.38*(detail-.5)+.18*sat((2.6-y)*.8);
  return sat(base*12)*sat(billows*5.1)*sat(4.4-y);
}
// A lower arcus forms where descending cold air lifts a layer of warm
// air ahead of it. Filter its eroded edge at progressively smaller scales.
// Work on the unit cylinder so the due-south meridian remains continuous.
function bank(x,z,h){
  const a=noise(x*3.77,6.17,z*3.77), b=noise(x*11.8,37.5,z*11.8);
  const twist=h+.035*(noise(x*14,h*12,z*14)-.5);
  const c=noise(x*32,twist*29,z*32), d=noise(z*79,twist*67,x*79);
  const e=noise(z*167,h*142,x*167), rag=noise(x*344,h*315,z*344);
  const roll=.046+.108*a+.056*(b-.5)+.044*(c-.5)+.027*(d-.5)+.011*(e-.5)+.006*(rag-.5);
  const dist=h-roll;
  const fold=.34*a+.32*b+.22*c+.12*d;
  // Crepuscular bands of falling rain lean in the wind. Rain is thickest
  // below the broken lip, with narrow shafts and streaks within the band.
  const lean=h*(.11+.19*a)+.002*(e-.5), u=x+lean*z,v=z-lean*x;
  const shaft=.38*noise(u*8,7,v*8)+.30*noise(u*25,h*1.4,v*25)+
              .18*noise(v*83,h*4,u*83)+.085*noise(u*225,h*6,v*225)+.055*noise(u*439,h*8,v*439);
  const rain=smooth(sat((shaft-.315)*3.03))*smooth(sat((.024-dist)*31));
  const lip=smooth(sat(.58+dist*63))*(1-smooth(sat((dist-.033)*7.1)));
  const scud=sat(.25+1.36*(fold-.42)+.32*(c-.5)+.22*(d-.5)+.12*(e-.5));
  const soft=Math.exp(-Math.abs(dist)*19);
  return {rain,lip,soft,scud};
}
for(let j=0;j<H;j++){
  const dy=(j+.5)*.58/H,flat=Math.sqrt(1-dy*dy);
  for(let i=0;i<W;i++){
    const az=((i+.5)/W-.5)*Math.PI*2;
    const dx=Math.sin(az)*flat,dz=-Math.cos(az)*flat;
    let T=1,light=0,edge=0;
    const step=.043+.051*sat(1-dy*3);
    for(let t=.385/dy+step*rand();t<17 && t*dy<4.4 && T>.006;t+=step){
      const x=dx*t,y=dy*t,z=dz*t;
      const a=density(x,y,z);
      if(a<.002)continue;
      const shade=density(x-.073,y+.085,z+.035)*.8+density(x-.21,y+.25,z+.1)*1.1+
                  density(x-.56,y+.61,z+.22)*1.5;
      const path=T*(1-Math.exp(-step*a*6.8));
      const trans=Math.exp(-shade);
      light+=path*(.095+.55*trans+.145*sat(y-1)+.18*sat(t*.066));
      edge+=path*Math.exp(-shade*.5)*(1-.6*a);
      T-=path;
    }
    const {rain,lip,soft,scud}=bank(dx/flat,dz/flat,dy);
    const depth=1-T;
    const irradiance=(light+.19*edge)/Math.max(.003,depth);
    const under=sat((irradiance-.13)*1.86);
    const rim=.052+scud*scud*.45+soft*scud*.14;
    const shade=mix(under,rim,lip*.81);
    const offset=4*((H-j-1)*W+i);
    image.data.set([255*mix(depth,1,lip),255*shade*mix(depth,1,lip),255*rain,255],offset);
  }
}
ctx.putImageData(image,0,0);
writeFileSync(new URL('../generators/sky/front.png',import.meta.url),canvas.toBuffer('image/png'));
