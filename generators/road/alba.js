// Rio Alba descends from the northern hills, then opens into a shallow
// backwater. Both branches and the gravel shore share one sloping water table.
import {smoothstep,lerp,noise2} from '../core/math.js';
export const waterLevel=z=>130.3-(z+1780)*.0048;
export function floodplain(x,z) {
  if(z < -2770 || z > -1010 || x<60 || x>1360)return null;
  const d=z+1780;
  const centre=482+31*Math.sin(d*.011)+19*Math.sin(d*.024)+58*Math.sin(d*.0058);
  const lake=Math.exp(-(((d-148)/152)**2));
  const width=13+5*Math.cos(d*.021)+44*lake+5*Math.sin(d*.043);
  const junction=1-smoothstep(-1940,-1870,z);
  const creek=435+(-1940-z)*.7+24*Math.sin(d*.018);
  const branch=Math.abs(x-creek)-8.5+265*(1-junction);
  const main=Math.abs(x-centre)-width;
  const edge=Math.min(main,branch)+5*(noise2(.056*x,.048*z)-.5)
    +5.5*(noise2(.036*x,.029*z)-.5)+1.1*Math.sin(x*.32+z*.51);
  const ends=smoothstep(-2770,-2560,z)*smoothstep(-1010,-1170,z);
  return {edge,depth:main<branch?.82+lake*.55:.33,level:waterLevel(z),ends};
}
export function carveAlba(x,z,h) {
  const v=floodplain(x,z);
  if(!v || v.edge>242)return h;
  const bank=smoothstep(-10,14,v.edge);
  const wet=lerp(-v.depth,1.26,bank)+.13*(noise2(x*.123,z*.116)-.5);
  const terrace=1.1+Math.max(0,v.edge-9)*.088+noise2(x*.023,z*.021)*2.6;
  const bench=lerp(wet,terrace,smoothstep(5,45,v.edge));
  const cut=lerp(v.level+bench,Math.max(h,v.level+bench),smoothstep(28,242,v.edge));
  return lerp(h,cut,v.ends*smoothstep(242,163,v.edge));
}
