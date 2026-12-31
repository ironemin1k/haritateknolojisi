// A farm track above the coastal road. Distances share the road's (s,u) frame.
import { smoothstep, lerp, rng } from '../core/math.js';
import { nearest, surface } from './path.js';

// The upper pasture sits between the two legs of the mountain road.
export const terrace = s => smoothstep(194,265,s)*(1-smoothstep(370,446,s));
export function width(s) {
  return 48*smoothstep(46,145,s)*(1-smoothstep(481,581,s)) +
    terrace(s)*(44 + 3.4*Math.cos((s-264)*.058) + 1.1*Math.sin(.15*s));
}
export function track(s) {
  const gate = smoothstep(99,196,s) * (1-smoothstep(461,551,s));
  const bend = 29 + 7*Math.sin((s-212)*.037) - 16*Math.exp(-(((s-350)/44)**2));
  return 3.55 + gate*bend;
}
export const forks=[212,409];
export const summit=298;
export function ridge(s) {
  if (s<=forks[0] || s>=forks[1]) return track(s);
  const high=73+6*Math.cos((s-293)*.047)+2.6*Math.sin((s-295)*.096);
  return lerp(track(s),high,smoothstep(forks[0],278,s)*(1-smoothstep(350,forks[1],s)));
}
// Short ascending hairpin from the starting straight. Export exactly these
// samples for the map, directions and the native tyre contact test.
export const spur=Array.from({length:49},(_,i)=>{
  const t=i/48,v=1-t;
  return [v*v*v*344+3*v*v*t*361+3*v*t*t*381+t*t*t*352,
          v*v*v*track(344)+3*v*v*t*11+3*v*t*t*65+t*t*t*ridge(352)];
});
// Salto delle Ginestre. A fork midway up the switchback leads to a straight
// run on the contour. Its far end flows back onto the Colle Verde road.
export const salto={start:350,end:226,lip:292,turn:20};
export function runway(s){
  return lerp(track(s),51.1-.00105*(s-330)**2,smoothstep(salto.end,244,s));
}
salto.lane=Array.from({length:salto.start-salto.end+1},(_,i)=>runway(salto.end+i));
salto.entry=Array.from({length:25},(_,i)=>{
  const t=i/24,v=1-t,[s,u]=spur[salto.turn];
  return [s*v**3+3*368*v*v*t+3*364*v*t*t+salto.start*t**3,
          u*v**3+3*42*v*v*t+3*50.19*v*t*t+runway(salto.start)*t**3];
});
function pathDistance(s,u,path) {
  let best=1e4;
  for(let i=1;i<path.length;i++){
    const [a,b]=path[i-1],dx=path[i][0]-a,dz=path[i][1]-b;
    const w=Math.max(0,Math.min(1,((s-a)*dx+(u-b)*dz)/(dx*dx+dz*dz)));
    best=Math.min(best,(s-a-w*dx)**2+(u-b-w*dz)**2);
  }
  return Math.sqrt(best);
}
export const avenue=[];
for(let s=247;s<=361;s+=8) {
  for(const side of [-1,1]){
    if((side<0 && (Math.abs(s-summit)<14 || s>344)) || (side>0 && s>357))continue;
    const u=ridge(s)+side*(5.4+.38*Math.cos(s*.17));
    avenue.push([s,u,1.04+.18*Math.sin(s*1.33+side)]);
  }
}
export function trailMask(s,u) {
  if (s<96 || s>555 || u<3.6) return 0;
  let across = Math.min(Math.abs(track(s)-u),Math.abs(ridge(s)-u));
  if(s>=salto.end && s<=salto.start)across=Math.min(across,Math.abs(runway(s)-u)*.81);
  if(s>339 && s<375 && u<83)across=Math.min(across,pathDistance(s,u,spur),pathDistance(s,u,salto.entry));
  // Carry linear distance through the terrain mesh. The fragment shader
  // resolves narrow tyre grooves within a triangle, even on the lower tiers.
  return Math.max(0,1-across/3.6);
}
// Both the instanced leaves and the blossom geometry use these roots.
export function* broomPatches(){
  const draw=rng(7041);
  for(let i=0;i<66;i++){
    const station=249+draw()*99,side=i%2?1:-1;
    const shoulder=5.5+draw()*8, count=2+Math.floor(draw()*5);
    for(let j=0;j<count;j++){
      const s=station+draw()*4-2;
      const u=runway(s)+side*(shoulder+draw()*3-1.5);
      if(trailMask(s,u)>.035 || Math.abs(u-runway(s))<4.85)continue;
      const size=.23+draw()**2*.64;
      yield {s,u,size,angle:draw()*6.28,aspect:.68+draw()*.53,bloom:draw()<.58};
    }
  }
}
export function textureMask(x,z) {
  if(x<1130 || z<285) return 0;
  const n = nearest(x,z);
  return n ? trailMask(n.s,n.u) : 0;
}
export function clearField([x,,z]) {
  if(x<1130 || z<285) return true;
  const n = nearest(x,z);
  return !n || n.u<0 || width(n.s)<.1 || n.u>width(n.s)+6.5;
}
// Integrate a smooth change of grade, keeping both shoulders continuous.
function transition(x,length){
  if(x<=0)return 0;
  return x<length?x*x/(2*length):x-.5*length;
}
function jumpBench(s,u,ground){
  if(s<242||s>358)return ground;
  const z=u-runway(s),side=Math.abs(z);
  if(side>=12)return ground;
  const d=(310-s)*.889;
  const profile=66.72-.006*d+.286*transition(d,8)-.58*transition(d-15.6,4.2)+
    .256*transition(d-24,6)+.06*transition(d-36,9);
  const lane=profile-.014*side+.011*Math.sin(.66*d+.3*z)+.007*Math.sin(1.1*d-z);
  const apron=smoothstep(242,259,s)*(1-smoothstep(342,358,s));
  return lerp(ground,lane,apron*(1-smoothstep(3.9,12,side)));
}
export function fieldHeight(s,u,r,original) {
  let room=width(s), d=u-r.hw;
  if(room<=0 || d<0 || d>room+11) return original;
  const rise=terrace(s);
  const join = smoothstep(0,10,room) * (1-smoothstep(room+1+rise*3,room+11,d));
  const rut=1-smoothstep(.13,.45,Math.abs(3.6*(1-trailMask(s,u))-.84));
  const contour=t=>smoothstep(.75,42,t)*(3.7+1.1*Math.sin(s*.055))+
    smoothstep(32,88,t)*rise*(9.8+1.25*Math.cos((s-summit)*.07));
  // Cut a shallow bench for the upper gravel road. Match the undisturbed
  // hillside beyond both verges, with a small crossfall for drainage.
  const middle=ridge(s),offset=u-middle;
  const bench=smoothstep(42,63,middle)*(1-smoothstep(2.5,9.6,Math.abs(offset)));
  const profile=lerp(contour(d),contour(middle-r.hw)+.033*offset,bench);
  const height = r.y + surface(s,r.hw,r.bank) - .05 + profile - .027*rut*smoothstep(2,9,d) +
    rise*smoothstep(room+.65,room+4,d)*(5.3+.85*Math.cos(s*.34)) +
    smoothstep(1,8,d)*(.12*Math.sin(s*.25+u*.23)+.07*Math.cos(s*.37-u*.48));
  return lerp(original,jumpBench(s,u,height),join);
}
