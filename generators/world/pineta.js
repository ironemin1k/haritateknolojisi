// Pine sprays for the Dalmatian coast. Bake a hierarchy of forked
// shoots into the existing canopy atlas, keeping its channel convention.
import { canvasOf, enc, makeCoverageTexture, readRGBA } from '../storm/vegetation/atlas.js';
import { createFoliageAtlas, FOLIAGE_GRID, LEAF } from '../storm/vegetation/textures.js';
import { rng } from '../core/math.js';

export const stonePine=[LEAF.PINE_A,LEAF.PINE_B,15];

function spray(g,seed) {
  const r=rng(826+seed), shoots=[];
  const stem=(x,y,X,Y,w,light)=>{
    const u=.52*x+.48*X, v=.56*y+.44*Y+7*r();
    g.beginPath();g.moveTo(x,y);g.quadraticCurveTo(u,v,X,Y);
    g.strokeStyle=enc(light,.12,.98);g.lineWidth=w;g.stroke();
  };
  g.lineCap='round';
  // The lower edge is the branch attachment. Tufts grow out of the
  // last two years' wood, with air between adjacent branch tips.
  for(let j=0;j<9;j++){
    const t=(j-4)/4, x=255+t*167+(r()-.5)*23;
    const y=135+t*t*153+r()*62+(seed===1?27*t:0);
    const rootX=253+t*24,rootY=395+r()*24;
    stem(255,470,rootX,rootY,7,.27);
    stem(rootX,rootY,x,y,3.8,.35);
    const base=.33+.35*r(),warm=.08+.44*r();
    for(let k=0;k<12;k++){
      const f=.18+.82*(k+r())/12;
      const a=rootX+(x-rootX)*f,b=rootY+(y-rootY)*f;
      const side=k%2?1:-1;
      const ex=a+side*(12+42*r())+t*12,ey=b-23-r()*55;
      if(ex<50||ex>462||ey<51)continue;
      stem(a,b,ex,ey,1.83,.4);
      shoots.push({x:ex,y:ey,light:base*(.66+.57*f),warm,z:r(),tilt:t*.54+side*.36});
    }
  }
  shoots.sort((a,b)=>a.z-b.z);
  for(const {x,y,light,warm,z,tilt} of shoots) {
    const length=19+r()*16;
    for(let row=0;row<5;row++){
      const value=light*(.54+.45*z)*(.58+.23*row);
      g.strokeStyle=enc(value,warm+.05*row,0);
      g.lineWidth=2.8-.38*row;
      g.beginPath();
      for(let i=0;i<17;i++){
        const a=tilt+(r()-.5)*3.45,h=length*(.38+.72*r());
        const u=x+(r()-.5)*16,v=y+10*r();
        g.moveTo(u,v);g.lineTo(u+Math.sin(a)*h,v-Math.cos(a)*h);
      }
      g.stroke();
    }
  }
}

// Genista. Pack the clusters of yellow flowers into the unused bark
// swatch. The bark pass already reads its own independent scanned texture.
function broom(g){
  const rand=rng(963251);
  g.lineCap='round';
  for(let j=0;j<26;j++){
    const t=(j-12.5)/12.5,tx=257+t*(116+69*rand()),ty=36+113*t*t+115*rand();
    const bx=235+44*rand(),by=495-37*rand();
    const wind=(rand()-.5)*91;
    const x=f=>bx+f*(tx-bx)+4*f*(1-f)*wind;
    const y=f=>by+(ty-by)*f;
    g.strokeStyle=enc(.37,.31,.46);
    g.lineWidth=2.4;
    g.beginPath();g.moveTo(bx,by);g.quadraticCurveTo(.5*(bx+tx)+2*wind,.5*(ty+by),tx,ty);g.stroke();
    for(let k=0;k<29;k++){
      const f=.21+.79*rand(),a=(k%2?-1:1)*(.26+rand()*.74);
      const u=x(f),v=y(f),l=11+22*rand();
      g.fillStyle=enc(.31+.49*rand(),.17+.37*rand(),0);
      g.beginPath();g.ellipse(u,v,1.6+rand()*2.6,l*.54,a,0,Math.PI*2);g.fill();
      if(f<.71 || rand()<.67)continue;
      for(let i=0;i<4;i++){
        g.fillStyle=enc(.76+.23*rand(),1,0);
        g.beginPath();g.ellipse(u+Math.sin(a)*l*.46+i*2-4,v-8+rand()*10,3,5,a+i*.51,0,Math.PI*2);g.fill();
      }
    }
  }
}

export function woodlandAtlas(){
  const original=createFoliageAtlas(), {width,height,data}=original.image;
  const edge=width/FOLIAGE_GRID, cells=[];
  for(let i=0;i<FOLIAGE_GRID**2;i++){
    const x=i%FOLIAGE_GRID*edge,y=Math.floor(i/FOLIAGE_GRID)*edge;
    cells.push({x,y,w:edge,h:edge});
    const index=stonePine.indexOf(i);
    if(index<0 && i!==LEAF.BARK)continue;
    const {ctx}=canvasOf(edge,edge);
    if(i===LEAF.BARK)broom(ctx);else spray(ctx,index);
    const tile=readRGBA(ctx,edge,edge);
    for(let j=0;j<edge;j++)
      data.set(tile.subarray(j*edge*4,(j+1)*edge*4),((y+j)*width+x)*4);
  }
  original.dispose();
  return makeCoverageTexture(data,width,height,cells,{levels:7,cutoff:.45,anisotropy:4});
}
