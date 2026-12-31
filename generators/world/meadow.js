// Light Through the Storm clumps, drawn by a small, persistent set of native streams.
import {lattice} from '../core/surfaces.js';
import * as THREE from 'three/webgpu';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {attribute,positionWorld,texture,sampler,uv,wgslFn} from 'three/tsl';
import {skyLib,shadowLib,lightInputs,LIGHT_PARAMS} from '../sky/lib.js';
import {U} from '../core/uniforms.js';
import {grassNear,grassMid,grassFar,wheatNear,wheatMid,wheatFar,flowers,reedClump} from '../storm/vegetation/grass-geometry.js';
import {createGrassAtlas} from '../storm/vegetation/grass-textures.js';

const bend=wgslFn(`
fn swayClump(p:vec3f,tan0:vec3f,blade:vec4f,base:vec4f,field:vec4f,eye:vec3f,t:f32,car:mat4x4f) -> vec3f {
  let h=abs(base.w);
  let yaw=fract(field.z)*6.2831853;
  let stamp=floor(field.z);
  let fold=select(0.,select(.55,.91,stamp>32.),stamp>0.);
  let heading=(stamp-1.)*.19634954;
  // All distance transitions run every frame in the vertex stage. The
  // CPU only submits overlapping shells with a spare movement margin.
  let range=distance(eye,base.xyz);
  let packed=floor(field.w/512.);
  let reach=floor(field.w)-512.*packed;
  let level=range*32./max(1.,packed);
  let stage=i32(floor(blade.w));
  let nearMix=smoothstep(10.,21.,level);
  let farMix=smoothstep(29.,63.,level);
  var weight=1.;
  if(stage==0){weight=1.-nearMix;}
  if(stage==1){weight=nearMix*(1.-farMix);}
  if(stage==2){weight=farMix;}
  if(stage==3){weight=1.-smoothstep(31.,64.,level);}
  if(stage==4){weight=1.-smoothstep(56.,105.,level);}
  let width=weight*(1.-smoothstep(.58*reach,reach,range));
  let spread=select(1.,1.18,base.w<0. && blade.z<2.5)+smoothstep(71.,289.,range)*.62;
  let turn=mat2x2f(cos(yaw),sin(yaw),-sin(yaw),cos(yaw));
  // Shape a tussock around its root. All detail levels have the same
  // footprint, even when the two overlapping meshes use different seeds.
  let shape=fract(17.31*fract(field.z)+3.81*fract(field.w));
  let wildTuft=base.w>0. && stage<3;
  var footprint=select(vec2f(1.),vec2f(.72+.61*shape,1.23-.46*shape),wildTuft);
  var rise=1.;
  var slant=vec2f(0.);
  var vigour=1.;
  // Stage 3 and stage 5 share the same local seed. Quantise away the
  // extra rounding bit in stage+seed before moving either half.
  let herb=stage==3 || stage==5;
  let sprig=floor(fract(blade.w)*512.+.5)*.001953125;
  let bud=fract(shape*7.71+sprig*(13.97+fract(field.z)*5.87));
  if(herb){
    vigour=smoothstep(.05,.39,bud+.22*(shape-.4));
    rise=.52+.43*vigour+.36*fract(bud*7.49);
    footprint=vec2f(.71+.72*shape,1.28-.61*shape);
    slant=vec2f(bud-.5,fract(5.74*bud)-.5)*(.24*p.y*p.y);
  }
  let off=turn*(p.xz*footprint+slant)*spread;
  let axis=turn*(tan0.xz*footprint);
  var world=base.xyz+vec3f(off.x,p.y*h*rise+dot(field.xy,off)-.027,off.y);
  let view=normalize(eye-world+vec3f(.0001,0.,0.));
  let right=normalize(vec3f(view.z,0.,-view.x)+vec3f(.00001,0.,0.));
  if(blade.z==2.){
    // Preserve the head and stem anchors. Compensate for sub-pixel
    // petals before the flowers blend into the meadow tint.
    let size=width*vigour*(.62+.56*fract(9.42*bud)+smoothstep(15.,122.,range)*.96+smoothstep(94.,366.,range)*1.58);
    let phi=yaw+sprig*28.16;
    let tilt=.27+1.05*fract(bud*3.79)+.09*sin(t*1.91+phi);
    let petalAxis=vec3f(cos(phi),0.,sin(phi));
    let facing=vec3f(-sin(phi)*sin(tilt),cos(tilt),cos(phi)*sin(tilt));
    let bowl=petalAxis*tan0.x+cross(facing,petalAxis)*tan0.y+facing*tan0.z;
    // At sub-pixel sizes keep coverage; the near flower never tracks the eye.
    let turnToEye=smoothstep(8.,27.,level);
    // Shortest rotation towards the view plane avoids collapsing or
    // flipping a bloom when its azimuth opposes the camera's right axis.
    let normal=normalize(mix(facing,view,turnToEye)+vec3f(0.,.00001,0.));
    let arc=cross(facing,normal);
    let rotated=bowl+cross(arc,bowl)+cross(arc,cross(arc,bowl))/max(.0001,1.+dot(facing,normal));
    world+=(rotated-normal*(tan0.z*turnToEye))*size;
  }else{
    let across=normalize(cross(vec3f(axis.x,tan0.y*h,axis.y),view)+right*.00001);
    let edge=across*blade.x*select(1.32,.96*spread,blade.z>2.5)*width*vigour;
    world+=edge;
    if(blade.z==3.){world.y+=dot(field.xy,edge.xz);}
  }
  let crest=clamp(blade.y,0.,1.);
  let blow=solar.wind.xy; let clock=solar.wind.z; let air=airAt(base.xz); let squall=frontAt(base.xz,30.);
  let roll=sin(dot(world.xz,blow)*.43-clock*1.9);
  let gust=sin(dot(world.xz,vec2f(blow.x+blow.y,blow.y-blow.x))*.72-clock*3.14+roll*.74);
  let force=min(2.7,air.x*(.75+.25*air.x)*(1.+.5*gustAt(base.xz)*clamp(air.x-1.,0.,1.))+1.9*squall);
  let wind=h*crest*crest*(.104+.093*roll+.052*gust+.02*sin(yaw+4.1*clock+fract(blade.w)*5.))*(1.+.63*solar.zen.w)*force;
  world+=wind*vec3f(blow.x,-.15*force,blow.y)*(1.-fold);
  if(fold>0.){
    let flat=vec2f(cos(heading),sin(heading))*fold*h*crest;
    world+=vec3f(flat.x,dot(field.xy,flat)-fold*h*crest+.036*crest,flat.y);
  }
  let local=(car*vec4f(world,1.)).xyz;
  if(abs(local.x)<3.1 && abs(local.z)<1.7 && abs(local.y)<2.2){
    let push=(1.-smoothstep(1.92,3.1,abs(local.x)))*(1.-smoothstep(.82,1.7,abs(local.z)))
      *(1.-smoothstep(1.64,2.2,abs(local.y)))*smoothstep(0.,.51,crest);
    world.y-=max(0.,p.y*h-.03)*push;
    world+=vec3f(car[0].z,car[1].z,car[2].z)*(.34*clamp(local.z*3.,-1.,1.)*push);
  }
  return world;
}`,[skyLib]);

const straw=wgslFn(`
fn strawLight(wp:vec3f,coord:vec2f,base:vec4f,field:vec4f,blade:vec4f,eye:vec3f,
  atlas:texture_2d<f32>,sm:sampler,${LIGHT_PARAMS}) -> vec4f {
  let range=distance(wp,eye);
  // Species follow the same broad patches as the distant meadow, with
  // a mixed margin. Give each its own petal silhouette as well as colour.
  var band=0.;
  if(blade.z==2.){
    band=4.2*(groundField(base.xz*.016+vec2f(8.7,17.6))-.5)+1.51*(groundField(base.xz*.069)-.5)+
      .53*(fract(field.z)-.5)+.31*(fract(blade.w)-.5);
  }
  let species=select(select(0.,2.,band>.46),select(1.,3.,band< -1.23),band< -.56);
  let shifted=coord+vec2f(species*.125,0.);
  // The far clumps project to a few pixels. Keep their tips irregular in
  // local space, so a moving camera never reseeds the silhouette.
  let card=blade.z>2.5;
  let clump=fract(field.z)*25.+fract(blade.w)*8.5;
  let tufts=sin(clump+blade.x*23.)*.125+sin(clump*1.87-blade.x*49.)*.097;
  let trim=select(0.,tufts+.27*smoothstep(.1,.49,abs(blade.x)),card);
  let pixel=textureSampleBias(atlas,sm,shifted,select(select(0.,-.43,blade.z==2.),-.82,card));
  let end=select(0.,smoothstep(.28,.53,abs(blade.x)),card);
  if(pixel.a<.4-select(.081,.212,blade.z==2.)*smoothstep(19.,128.,range)+end*.64+trim){discard;}
  let high=clamp(blade.y,0.,1.);
  let sunlit=sunAt(wp+vec3f(0.,.11,0.),.56,smat,smap,sh,wmat,wmap,cmat,cmap);
  let straw=base.w<0.;
  let tintMix=fract(field.w);
  let variation=fract(field.z);
  let ear=max(pixel.g,select(0.,1.,blade.z==1.));
  let grass=mix(vec3f(.048,.084,.017),vec3f(.294,.207,.071),tintMix);
  let bank=1.-smoothstep(.0,7.,abs(base.y-130.3+(base.z+1780.)*.0048));
  let strawTint=mix(vec3f(.105,.051,.016),vec3f(.267,.159,.055),tintMix);
  var tint=select(mix(grass,vec3f(.044,.096,.034),bank*.63),strawTint,straw);
  tint=mix(tint,select(vec3f(.324,.257,.112),vec3f(.312,.197,.081),straw),ear*.82);
  tint*=mix(.83,1.16,fract(blade.w))*(.42+.84*pixel.r);
  if(blade.z==2.){
    let rim=length((coord-vec2f(.5625,.3125))*16.);
    if(rim>1.){discard;}
    let young=fract(blade.w);
    var petal=select(vec3f(.71,.694,.55),mix(vec3f(.38,.012,.008),vec3f(.72,.08,.025),young),band>.46);
    if(band<-.56){petal=mix(vec3f(.51,.232,.017),vec3f(.84,.53,.064),young);}
    if(band< -1.23){petal=mix(vec3f(.103,.076,.324),vec3f(.44,.246,.61),young);}
    let heart=mix(vec3f(.71,.327,.019),vec3f(.115,.039,.019),smoothstep(.12,.58,band));
    let core=max(pixel.b*.81,1.-smoothstep(.12,.32,rim));
    let shaded=(.44+.49*pixel.r+.13*young)*(.69+.35*smoothstep(.16,.71,rim));
    tint=mix(petal,heart,core)*shaded*mix(.71,1.,smoothstep(.12,.83,pixel.a));
  }
  let v=normalize(eye-wp);
  let through=pow(max(dot(-v,SUN),0.),4.)*(.09+.12*high);
  let wrinkle=.76+.24*fract(blade.w)+.085*sin(wp.x*1.09+wp.z*.8);
  let cloudCover=weatherLight(wp);
  // The terrain derivatives come from the same root sample as the
  // blade positions. Do not light an entire hillside as a level field.
  let slope=normalize(vec3f(-field.x,1.,-field.y));
  let slopeMix=select(0.,smoothstep(.08,.56,length(field.xy))*smoothstep(29.,89.,range),card);
  let exposed=mix(max(SUN.y,0.),max(dot(SUN,slope),0.),slopeMix);
  let light=SKYAMB*(.5+.35*high)+SUNCOL*(.145+.46*exposed+through)*sunlit*wrinkle*cloudCover;
  let horizon=select(0.,smoothstep(36.,132.,range),blade.z>2.5);
  // Blend the sparse distant silhouettes into the same sunlit colours as
  // their ground cover. Keep high contrast on individual foreground stems.
  let canopy=select(mix(vec3f(.063,.107,.024),vec3f(.189,.154,.061),tintMix),vec3f(.259,.158,.053),straw);
  let dryFace=slopeMix*(1.-smoothstep(-1450.,-1930.,wp.z))*smoothstep(-174.,-430.,wp.x);
  let chaff=vec3f(.304,.238,.148)*(.83+.34*variation);
  tint=mix(tint,mix(canopy,chaff,dryFace),horizon*.86);
  tint=sward(tint,wp.y);
  let cover=snowCover(wp.y);
  if(cover>.01) {
    let snow=cover*smoothstep(.15,.89,high+.37*pixel.g+.21*variation);
    tint=mix(tint,vec3f(.66,.744,.82)*(.71+.43*pixel.r),snow);
  }
  if(card){tint*=(1.-.18*smoothstep(.125,.48,abs(blade.x))+.48*tufts)*(1.-.18*slopeMix*(1.-dryFace));}
  let bottom=select(.33,.54+.41*horizon,blade.z>2.5);
  let shade=select(mix(bottom,1.,smoothstep(.02,.84,high)),1.01-.31*smoothstep(27.,185.,range),blade.z==2.);
  let colour=tint*shade*mix(.63+.57*tintMix,1.08,horizon)*select(1.,.68,field.z>=1.)*(light+localLight(wp,vec3f(0.,1.,0.)))*(1.-.29*weatherAt(wp.xz).y);
  return vec4f(aerial(colour,eye,wp),2.+log(max(range,1.)));
}
${lattice}`,[skyLib,shadowLib]);

export function buildMeadow(deps){
  const atlas=texture(createGrassAtlas());
  const mat=new THREE.NodeMaterial();
  mat.side=THREE.DoubleSide;
  const blade=attribute('aBlade','vec4'),base=attribute('aRoot','vec4'),field=attribute('aField','vec4');
  mat.positionNode=bend({p:attribute('position','vec3'),tan0:attribute('aTan','vec3'),
    blade,base,field,eye:U.camPos,t:U.time,car:U.carInv});
  mat.fragmentNode=straw({wp:positionWorld,coord:uv(),base,field,blade,eye:U.camPos,
    atlas,sm:sampler(atlas),...lightInputs(deps)});
  function stream(geo,capacity,stage){
    const g=new THREE.InstancedBufferGeometry().copy(geo);
    const blade=g.getAttribute('aBlade');
    for(let i=0;i<blade.count;i++)blade.setW(i,stage+Math.min(.999,blade.getW(i)));
    for(const key of ['aRoot','aField'])
      g.setAttribute(key,new THREE.InstancedBufferAttribute(new Float32Array(capacity*4),4).setUsage(THREE.DynamicDrawUsage));
    g.instanceCount=capacity;
    const m=new THREE.Mesh(g,mat);
    m.frustumCulled=false;
    return m;
  }
  const whole=({stems,heads})=>mergeGeometries([stems,heads]);
  // Petal cups stay in view after the individual stalks are too fine to resolve.
  const blossom=flowers(93,{count:7,radius:.47,head:.044,leaves:9});
  function parts(heads){
    const part=blossom.clone();
    part.setIndex(Array.from(blossom.index.array).filter(i=>(blossom.attributes.aBlade.getZ(i)===2)===heads));
    return part;
  }
  return [
    stream(whole(grassNear()),9500,0),stream(whole(wheatNear()),9500,0),
    stream(grassMid(),32000,1),stream(wheatMid(),32000,1),
    stream(grassFar(),96000,2),stream(wheatFar(),96000,2),
    stream(parts(false),4800,3),stream(reedClump(),2200,4),
    stream(parts(true),24000,5)
  ];
}
