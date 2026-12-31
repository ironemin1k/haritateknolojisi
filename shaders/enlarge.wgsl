// A smaller picture made ready for a larger screen, in two steps: an enlargement that follows edges, then
// contrast put back where it was lost. After AMD FidelityFX Super Resolution 1.0 (EASU and RCAS), MIT licence,
// see licenses/FSR.txt. Every frame stands for itself, so nothing trails behind a fast car.
@group(0) @binding(0) var image: texture_2d<f32>;
struct VS { @builtin(position) pos:vec4f, @location(0) uv:vec2f }
@vertex fn vs(@builtin(vertex_index) i:u32)->VS{
  let uv=vec2f(f32((i<<1u)&2u),f32(i&2u));
  return VS(vec4f(uv*vec2f(2.,-2.)+vec2f(-1.,1.),0.,1.),uv);
}
fn at(p:vec2i)->vec3f{return textureLoad(image,clamp(p,vec2i(0),vec2i(textureDimensions(image))-1),0).rgb;}
fn luma(c:vec3f)->f32{return c.b*.5+c.r*.5+c.g;}
struct Edge { dir:vec2f, len:f32 }
// One of the four pixels around the point: which way its edge runs and how clear it is.
fn look(e:Edge,w:f32,a:f32,b:f32,c:f32,d:f32,g:f32)->Edge{
  let dc=d-c; let cb=c-b; let dx=d-b;
  var lx=clamp(abs(dx)/max(max(abs(dc),abs(cb)),1e-5),0.,1.);
  let gc=g-c; let ca=c-a; let dy=g-a;
  var ly=clamp(abs(dy)/max(max(abs(gc),abs(ca)),1e-5),0.,1.);
  return Edge(e.dir+vec2f(dx,dy)*w,e.len+(lx*lx+ly*ly)*w);
}
struct Sum { c:vec3f, w:f32 }
fn tap(s:Sum,off:vec2f,dir:vec2f,len:vec2f,lob:f32,clp:f32,c:vec3f)->Sum{
  let v=vec2f(dot(off,dir),dot(off,vec2f(-dir.y,dir.x)))*len;
  let d2=min(dot(v,v),clp);
  var b=.4*d2-1.; var a=lob*d2-1.;
  b*=b; a*=a;
  b=1.5625*b-.5625;
  let w=b*a;
  return Sum(s.c+c*w,s.w+w);
}
@fragment fn enlarge(v:VS)->@location(0) vec4f{
  let p=v.uv*vec2f(textureDimensions(image))-.5;
  let o=vec2i(floor(p)); let pp=p-floor(p);
  //     b c
  //   e f g h
  //   i j k l
  //     n o
  let b=at(o+vec2i(0,-1)); let c=at(o+vec2i(1,-1));
  let e=at(o+vec2i(-1,0)); let f=at(o); let g=at(o+vec2i(1,0)); let h=at(o+vec2i(2,0));
  let i=at(o+vec2i(-1,1)); let j=at(o+vec2i(0,1)); let k=at(o+vec2i(1,1)); let l=at(o+vec2i(2,1));
  let n=at(o+vec2i(0,2)); let q=at(o+vec2i(1,2));
  let bL=luma(b); let cL=luma(c); let eL=luma(e); let fL=luma(f); let gL=luma(g); let hL=luma(h);
  let iL=luma(i); let jL=luma(j); let kL=luma(k); let lL=luma(l); let nL=luma(n); let qL=luma(q);
  var s=Edge(vec2f(0.),0.);
  s=look(s,(1.-pp.x)*(1.-pp.y),bL,eL,fL,gL,jL);
  s=look(s,pp.x*(1.-pp.y),cL,fL,gL,hL,kL);
  s=look(s,(1.-pp.x)*pp.y,fL,iL,jL,kL,nL);
  s=look(s,pp.x*pp.y,gL,jL,kL,lL,qL);
  let r=dot(s.dir,s.dir);
  let dir=select(s.dir*inverseSqrt(max(r,1e-9)),vec2f(1.,0.),r<1./32768.);
  let len=(s.len*.5)*(s.len*.5);
  let stretch=1./max(abs(dir.x),abs(dir.y));
  let len2=vec2f(1.+(stretch-1.)*len,1.-.5*len);
  let lob=.5+(.21-.5)*len;
  let clp=1./lob;
  var a=Sum(vec3f(0.),0.);
  a=tap(a,vec2f(0.,-1.)-pp,dir,len2,lob,clp,b); a=tap(a,vec2f(1.,-1.)-pp,dir,len2,lob,clp,c);
  a=tap(a,vec2f(-1.,1.)-pp,dir,len2,lob,clp,i); a=tap(a,vec2f(0.,1.)-pp,dir,len2,lob,clp,j);
  a=tap(a,vec2f(0.,0.)-pp,dir,len2,lob,clp,f); a=tap(a,vec2f(-1.,0.)-pp,dir,len2,lob,clp,e);
  a=tap(a,vec2f(1.,1.)-pp,dir,len2,lob,clp,k); a=tap(a,vec2f(2.,1.)-pp,dir,len2,lob,clp,l);
  a=tap(a,vec2f(2.,0.)-pp,dir,len2,lob,clp,h); a=tap(a,vec2f(1.,0.)-pp,dir,len2,lob,clp,g);
  a=tap(a,vec2f(1.,2.)-pp,dir,len2,lob,clp,q); a=tap(a,vec2f(0.,2.)-pp,dir,len2,lob,clp,n);
  // The four nearest set the limits: no halo.
  return vec4f(clamp(a.c/a.w,min(min(f,g),min(j,k)),max(max(f,g),max(j,k))),1.);
}
@group(0) @binding(1) var overlay: texture_2d<f32>;
@group(0) @binding(2) var linearSampler: sampler;
@fragment fn sharpen(v:VS)->@location(0) vec4f{
  let size=vec2f(textureDimensions(image));
  let shape=size.x*9./(size.y*16.);
  let ui=textureSampleLevel(overlay,linearSampler,(v.uv-.5)*vec2f(max(shape,1.),max(1./shape,1.))+.5,0.);
  let p=vec2i(v.uv*size);
  let b=at(p+vec2i(0,-1)); let d=at(p+vec2i(-1,0)); let e=at(p); let f=at(p+vec2i(1,0)); let h=at(p+vec2i(0,1));
  let bL=luma(b); let dL=luma(d); let eL=luma(e); let fL=luma(f); let hL=luma(h);
  let high=max(max(bL,dL),max(eL,max(fL,hL))); let low=min(min(bL,dL),min(eL,min(fL,hL)));
  // A single odd pixel is noise, not detail.
  let noise=1.-.5*clamp(abs(.25*(bL+dL+fL+hL)-eL)/max(high-low,1e-4),0.,1.);
  let mn=min(min(b,d),min(f,h)); let mx=max(max(b,d),max(f,h));
  let hitLow=min(mn,e)/max(4.*mx,vec3f(1e-4)); let hitHigh=(1.-max(mx,e))/min(4.*mn-4.,vec3f(-1e-4));
  let lobes=max(-hitLow,hitHigh);
  let lobe=max(-.1875,min(max(lobes.r,max(lobes.g,lobes.b)),0.))*.84*noise;
  let c=(lobe*(b+d+f+h)+e)/(4.*lobe+1.);
  return vec4f(ui.rgb+(1.-ui.a)*c,1.);
}
