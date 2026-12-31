// Texture projections blend across a curved wing. A single projection
// stretches into stripes on the boot, and spins the mud on a parked tyre.
fn earthGrain(p:vec3f,axis:vec3f) -> vec3f {
  let w=axis*axis;
  let a=textureSampleLevel(noiseMap,smp,p.zy,0.).rgb;
  let b=textureSampleLevel(noiseMap,smp,p.xz,0.).rgb;
  let c=textureSampleLevel(noiseMap,smp,p.xy,0.).rgb;
  return (w.x*a+w.y*b+w.z*c)/max(.001,w.x+w.y+w.z);
}
// Change the size and profile per grain. The outer edge dries first.
fn gritCell(p:vec2f,density:f32,scale:f32) -> f32 {
  let q=p*scale;
  let h=hash3(vec3f(floor(q),scale));
  let d=fract(q)-(.5+.23*h.xy);
  let r=.092+.159*h.z*h.z;
  let e=length(d*vec2f(1.,1.4+.58*h.y));
  let rim=smoothstep(.55*r,r,e);
  return (1.-smoothstep(r-.047,r+.047,e))*(.54+.46*rim)*smoothstep(.24,.64,density+.35*h.y+.20*h.z);
}
// Rotate the sampling frames away from panel seams. Blend by the rest
// normal so the pattern never slides as the camera or suspension moves.
fn speckle(p:vec3f,n:vec3f,density:f32,scale:f32,slope:f32) -> f32 {
  let w=n*n*n*n;
  let flank=vec2f(p.x+slope*p.y,p.y-slope*p.x);
  let side=gritCell(flank,density,scale);
  let tail=gritCell(p.zy+vec2f(-.2,.37)*p.y,density,scale);
  let top=gritCell(p.xz+vec2f(.08,-.44)*p.x,density,scale);
  return dot(vec3f(tail,top,side),w)/max(.001,w.x+w.y+w.z);
}
// The clods in layers 2 and 3 are frozen in the same coordinate system
// as the projection walls in MudMould. Each panel keeps its own history.
fn adhesion(v:CarOut,c:CarData,n:ptr<function,vec3f>) -> f32 {
  let p=v.lp;
  let x=p.x-c.middle.x;
  let flank=abs(v.ln.z)>abs(v.ln.x);
  let band=select(select(0.,2048.,x<0.),select(2560.,3072.,p.z>0.),flank);
  let span=select(512.,640.,band==0.);
  let at=vec2f(.5+.5*select(p.z/c.shellFilm.z,x/c.size.x,flank),
               (band+span*clamp(p.y/c.size.y,.006,.994))/3584.);
  let layer=i32(c.sediment.x);
  let h=textureSampleLevel(bodyRain,edgeSmp,at,layer,0.).x;
  if(h<=.001){return 0.;}
  let pixel=1./vec2f(textureDimensions(bodyRain));
  let dx=vec2f(pixel.x,0.); let dy=vec2f(0.,pixel.y);
  let left=textureSampleLevel(bodyRain,edgeSmp,at-dx,layer,0.).x;
  let right=textureSampleLevel(bodyRain,edgeSmp,at+dx,layer,0.).x;
  let top=textureSampleLevel(bodyRain,edgeSmp,at+dy,layer,0.).x;
  let bottom=textureSampleLevel(bodyRain,edgeSmp,at-dy,layer,0.).x;
  let tangent=select(c.slot[0][2].xyz,c.slot[0][0].xyz,flank);
  let mask=1.-smoothstep(.45,.96,abs(v.ln.y));
  *n=normalize(*n+.16*mask*(tangent*clamp(left-right,-1.,1.)+c.slot[0][1].xyz*clamp(bottom-top,-1.,1.)));
  return mask*clamp(h*.51+.105*(top+left+bottom+right),.0,1.);
}
fn soiled(o:ptr<function,Look>,v:CarOut,c:CarData,dist:f32,n:ptr<function,vec3f>) -> f32 {
  let wheel=v.tag.y>=WHEEL;
  let pattern=i32(rows[v.tag.x*4u+3u].x+.5);
  if(!wheel && (pattern==7 || pattern==8 || pattern==6)){return 0.;}
  let p=v.lp;
  let x=p.x-c.middle.x;
  let flank=smoothstep(.58,.9,abs(p.z)/max(.5,c.size.z));
  let end=smoothstep(.64,.94,abs(x)/max(1.,c.size.x));
  let outer=select(max(flank,end),1.,wheel);
  if(outer<.001){return 0.;}
  let rear=1.-smoothstep(-.67,.52,x);
  let side=smoothstep(-.48,.48,p.z);
  var w=vec4f((1.-side)*(1.-rear),side*(1.-rear),(1.-side)*rear,side*rear);
  if(wheel){w=vec4f(0.);w[v.tag.w]=1.;}
  let amount=dot(c.soil,w);
  let rinse=dot(c.spray,w)*outer;
  let height=select(p.y,.24,wheel);
  let wet=rinse*(.52+.48*(1.-smoothstep(.32,1.15,height)));
  let dryDust=.052*(1.-smoothstep(.09,.52,height))*outer;
  (*o).alb=mix((*o).alb,vec3f(.17,.14,.10),dryDust);
  (*o).coat*=1.-dryDust;
  if(amount<.001 && rinse<.001 && dot(c.soil,vec4f(1.))<.001){return 0.;}
  // A clean tyre entering mud must not move existing spots elsewhere.
  let seed=fract(c.size.w*.61803+c.middle.y*.73+c.middle.z*.39);
  let bias=vec3f(21.27,4.38,13.73)*seed+fract(c.size.w*.137);
  let g=earthGrain(p*.48+bias,v.ln);
  let f=earthGrain(p*2.36+bias.zyx,v.ln);
  let arch=1.-smoothstep(.22,.87,min(abs(p.x-c.middle.y),abs(p.x-c.middle.z)));
  let base=amount*outer*(1.-smoothstep(.17,.75+.26*arch+.09*rear,height+.22*(g.y-.5)));
  var plume=0.;
  var plumeSeed=0.;
  var slope=-.4;
  let detail=1.-smoothstep(8.,20.,dist);
  let mapped=!wheel && c.sediment.x>=2.;
  var parcel=0.;
  if(mapped&&detail>.001&&p.y<1.41){
    parcel=adhesion(v,c,n)*outer*detail;
  }
  if(!wheel && p.y<1.36 && detail>.001){
    // Adjacent wheels can both throw onto a door. The back panel can
    // receive either rear plume, attenuated towards the opposite side.
    for(var axle=0u;axle<2u;axle++){
      let hub=select(c.middle.y,c.middle.z,axle==1u);
      let along=p.x-hub;
      if(abs(along)>1.95){continue;}
      let k=6u*axle+select(0u,3u,p.z>0.);
      for(var j=0u;j<3u;j++){
        let m=c.splashes[k+j];
        if(m.z<.001){continue;}
        let run=along*sign(m.x);
        let travel=clamp(run/abs(m.x),0.,1.8);
        let rise=.11+m.y*travel*(1.27-.32*travel);
        let width=.09+.21*travel;
        let dy=(p.y-rise+.13*(g.z-.5)+.085*(f.x-.5))/width;
        let dx=(run-abs(m.x))/(.31+.37*abs(m.x));
        let strength=m.z*(1.-smoothstep(.04,2.15,dx*dx+dy*dy));
        if(strength>plume){plume=strength;slope=sign(m.x)*.48;plumeSeed=m.w;}
      }
    }
    plume*=outer*(.43+.57*flank)*detail*(1.-smoothstep(.71,1.14,p.y));
  }
  let fan=clamp(.66*base+.69*plume,0.,1.);
  var grain=.26*g.x+.39*f.y+.15*g.z+.20*f.x;
  var spots=0.;
  if(detail>.001 && fan>.018){
    let at=p+bias+.019*(f-.5);
    let grit=earthGrain(p*9.21+bias.yxz,v.ln);
    grain=mix(grain,.61*grit.x+.39*grit.z,.48*detail);
    let density=fan+.43*(g.z-.5)+.33*(f.z-.5);
    spots=detail*min(1.,fan*5.)*(speckle(at,v.ln,density-.015,12.,-.31)+
        speckle(at,v.ln,density+.16,39.,.24)+.64*speckle(at+plumeSeed,v.ln,density+.07,81.,slope));
  }
  let clod=smoothstep(.735,.812,grain+.305*fan)*min(1.,fan*3.);
  let airborne=.22*base+.12*plume+clod*.31+spots*.33+parcel*(1.15+.42*grain);
  let cover=clamp(mix(.28*base+.085*plume+clod*.76+spots,airborne,select(0.,detail,mapped)),0.,.98);
  let clay=mix(vec3f(.098,.056,.032),vec3f(.37,.285,.16),dot(c.sand,w));
  let edge=smoothstep(.02,.28,parcel)*(1.-smoothstep(.32,.68,parcel));
  (*o).alb=mix((*o).alb*(1.-.12*wet),clay*(.42+.43*f.x+.24*g.z+.49*grain+.23*spots+.4*edge)*(1.-.39*wet),cover);
  (*o).metal*=1.-cover; (*o).flake*=1.-cover;
  (*o).coat=clamp((*o).coat*(1.-cover)+(.34+.19*parcel)*wet,0.,1.);
  (*o).rough=mix((*o).rough,.89,cover)*(1.-.37*wet);
  return wet;
}
