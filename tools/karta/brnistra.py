"""Flowering broom for the two existing shrub slots. Regenerates the
branches, normals and the 64 views of each crown from one branching plan.
No roads, collision measurements, plant IDs or other species change.
py -3.12 tools/karta/brnistra.py bin/data/wild WORK
"""
import json
import sys
from pathlib import Path
import cv2
import moderngl
import numpy as np
from scipy.ndimage import distance_transform_edt
from bc import colour_chain, normal_chain, mask_chain, halve
from oven import Renderer, Mesh, VERT
from store import Pack

VERTEX = np.dtype([('p','<f4',3),('t','<f4',2),('n','i1',4),('d','u1',4)])
UP = np.array([0.,1.,0.])


def unit(a):
    return a / np.maximum(1.e-7, np.linalg.norm(a,axis=-1,keepdims=True))


def racemes():
    """Sixteen sprays, each with pairs of wing petals, a folded upper
    petal, a keel and progressively smaller buds towards the end."""
    rng=np.random.default_rng(436)
    img=np.zeros((2048,2048,4),'u1')
    height=np.zeros(img.shape[:2],'f4')
    for tile in range(16):
        x,y=512*(tile%4),512*(tile//4)
        c=img[y:y+512,x:x+512]
        h=height[y:y+512,x:x+512]
        def ellipse(p,rx,ry,d,colour,z):
            pos=tuple(np.rint(p).astype(int))
            axes=(max(1,round(rx)),max(1,round(ry)))
            deg=np.degrees(d)
            cv2.ellipse(c,pos,axes,deg,0,360,tuple(map(float,colour))+(255,),-1,cv2.LINE_AA)
            cv2.ellipse(h,pos,axes,deg,0,360,z,-1)
        def stem(a,b,sag,rad,base):
            w=np.linspace(0.,1.,18)[:,None]
            points=a+(b-a)*w+w*(1.-w)*sag
            for k,(p,q) in enumerate(zip(points,points[1:])):
                cv2.line(c,tuple(p.astype(int)),tuple(q.astype(int)),base,max(1,round(rad*(1.-.72*k/17))),cv2.LINE_AA)
                cv2.line(h,tuple(p.astype(int)),tuple(q.astype(int)),.34,max(1,round(rad*(1.-.72*k/17))))
            return points
        tip=np.array([468.,rng.uniform(214,298)])
        leader=stem(np.array([8.,256.]),tip,np.array([2.,rng.uniform(-118,118)]),9,(79,92,36,255))
        for j in range(16):
            k=j+1
            side=(-1)**j
            a=leader[k]
            b=a+np.array([rng.uniform(65,218),side*rng.uniform(64.,177.)])*(1.-.49*k/17.)
            b=b.clip(42.,465.)
            g=rng.uniform(.75,1.2)
            branch=stem(a,b,np.array([rng.uniform(-18,22),side*rng.uniform(-62,46)]),
                        rng.uniform(3,6),(76*g,94*g,41*g,255))
            for t in range(3,17,2):
                v=branch[t+1]-branch[t]
                angle=np.arctan2(v[1],v[0])+(-1)**(t//2)*rng.uniform(.23,.76)
                l=rng.uniform(6,17)
                q=branch[t]+l*np.array([np.cos(angle),np.sin(angle)])
                ellipse(q,l,rng.uniform(1.5,3.8),angle,np.array([96,114,47])*rng.uniform(.63,1.2),.48)
            if tile%4==0 or rng.random()>(.39+.12*(tile%4)):
                continue
            for t in range(9,18,rng.integers(2,4)):
                angle=rng.uniform(-1.4,1.4)
                size=rng.uniform(.69,1.22)*(1.-.54*(t-9)/8)
                p=branch[t]
                d=np.array([np.cos(angle),np.sin(angle)])*size
                w=np.array([-d[1],d[0]])
                ellipse(p+3*d,7*size,3.6*size,angle,(97,95,35),.58)
                light=rng.uniform(.73,1.06)
                ellipse(p+10*d,9*size,9.6*size,angle,np.array([221,153,14])*light,.67)
                for sign in (-1.,1.):
                    ellipse(p+11*d+sign*4*w,7*size,4.5*size,angle+sign*.38,
                            np.array([254,202,37])*light,.85)
                ellipse(p+8*d,5*size,2.9*size,angle,(190,107,7),1.)
                ellipse(p+12*d,4*size,1.8*size,angle,(254,215,77),1.)
    # Bleed only into transparent texels. The cutouts keep their alpha.
    alpha=img[...,3].astype('f4')/255.
    pos=distance_transform_edt(alpha<.3,return_distances=False,return_indices=True)
    rgb=(img[pos[0],pos[1],:3].astype('f4')/255.)**2.2
    y,x=np.gradient(cv2.GaussianBlur(height,(7,7),1.22))
    n=unit(np.stack([-x*4.5,y*4.5,np.ones_like(x)],2))
    return img,rgb,alpha,n


def shoots(model,layer,seed):
    """A clump regenerating from woody stools. Each new year's shoot
    follows the parent axis, then arches outward under its own weight."""
    rng=np.random.default_rng(seed)
    h=model['height']
    radius=model['radius']
    centre=np.array(model['centre'])
    short=h<1.4
    stems=[]
    sprays=[]
    for k in range(13 if short else 17):
        phi=2.4*k+rng.uniform(-.33,.33)
        out=np.array([np.cos(phi),0.,np.sin(phi)])
        side=np.cross(out,UP)
        width=rng.uniform(.12,.54)
        reach=rng.uniform(.34,.61)-.29*width
        drift=side*rng.uniform(-.14,.14)+np.array([.055,0.,.0])
        def limb(u):
            return h*(out*(.046+width*u**1.35)+UP*(-.061+(reach+.18)*u-.11*u**3)+
                      drift*u*u+.031*side*np.sin(u*5.+phi))
        path=np.array([limb(u) for u in np.linspace(0.,1.,6)])
        stems.append(path)
        for j,u in enumerate([1.,.32,.54,.76,.92]):
            # Each attachment is exactly on a segment, including at distance.
            index=min(4,int(u*5))
            base=path[index]+(path[index+1]-path[index])*(u*5-index)
            aim=unit(out*rng.uniform(.17,.75)+side*rng.uniform(-.68,.68)+
                     UP*(rng.uniform(.52,1.33)-width*.62))
            length=h*rng.uniform(.26,.49)*(1. if j!=0 else 1.15)
            sag=out*rng.uniform(-.22,.13)-UP*rng.uniform(.025,.30)
            edge=unit(np.cross(aim,side+UP*rng.uniform(-1.55,1.55)))
            tile=int(rng.integers(0,16)) if u>.42 else 4*int(rng.integers(0,4))
            sprays.append((base,aim,sag,edge,length,tile,rng.random(),j))
    lods=[]
    for lod in range(2):
        vertices=[]
        indices=[]
        def add(p,n,uv,ao,phase,material,faces):
            start=len(vertices)
            for xyz,normal,t in zip(p,n,uv):
                wind=np.clip(xyz[1]/h,0.,1.)**1.35
                shade=np.clip(ao+.32*xyz[1]/h,.25,.98)
                vertices.append((xyz,t,np.rint(np.r_[unit(normal),float(material<64)]*127),
                                 np.rint([shade*255,wind*191,phase*255,material])))
            indices.extend((np.asarray(faces)+start).ravel())
        for k,path in enumerate(stems):
            sides=3 if lod else 5
            low=path[[0,3,5]] if lod else path
            # Keep every stool, including the ones on the skyline.
            a=np.arange(sides+1)*np.pi*2/sides
            for i,(p,q) in enumerate(zip(low,low[1:])):
                along=unit(q-p)
                x=unit(np.cross(along,[.22,0.,1.]))
                y=np.cross(x,along)
                n=np.cos(a[:,None])*x+np.sin(a[:,None])*y
                t=i/(len(low)-1)
                r=h*(.0085-.0069*t)
                st=np.column_stack((a/(2*np.pi),np.full(len(a),t)))
                m=np.arange(sides)
                f=np.stack([m,m+1,m+sides+1,m+1,m+sides+2,m+sides+1],1)
                add(np.vstack([p+n*r,q+n*(r-.0069*h/(len(low)-1))]),np.vstack([n,n]),
                    np.vstack([st,st+[0,1./(len(low)-1)]]),.51,.5,64,f)
        for number,(base,aim,sag,edge,length,tile,phase,j) in enumerate(sprays):
            if lod and j in (1,4):continue
            if lod:
                # Reattach each lateral shoot to the simplified stem.
                trunk=stems[number//5]
                u=[1.,.32,.54,.76,.92][j]
                if u<.6: base=trunk[0]+(trunk[3]-trunk[0])*(u/.6)
                else: base=trunk[3]+(trunk[5]-trunk[3])*((u-.6)/.4)
            for plane in range(1 if lod else 2):
                across=unit(np.cross(aim,edge)) if plane else edge
                width=length*(.54 if lod else .44)
                p=[]; n=[]; uv=[]; f=[]
                div=1 if lod else 3
                for k in range(div+1):
                    t=k/div
                    mid=base+length*(aim*t+sag*t*t)
                    for sign in [-1.,1.]:
                        a=mid+sign*width*across
                        p.append(a)
                        n.append(unit((a-centre)*.76+UP*h*.31+sign*across*.14))
                        uv.append([(tile%4+.009+.982*t)/4,(tile//4+.5+.49*sign)/4])
                    if k:
                        f.append(np.array([0,1,2,1,3,2])+2*k-2)
                add(p,n,uv,.62,phase,layer,f)
        v=np.array(vertices,dtype=VERTEX)
        i=np.array(indices,dtype='<u4')
        lods.append((v,i))
    for v,i in lods:
        p=v['p']
        p[:,1]*=h/p[:,1].max()
        # Preserve the survey envelope used by shadows and touch.
        d=p-centre
        p[:]=centre+d*np.minimum(1.,radius*.992/np.maximum(.01,np.linalg.norm(d,axis=1,keepdims=True)))
        assert np.isfinite(p).all() and np.max(i)<len(v)
    return lods


FOLIAGE = """#version 330
uniform sampler2D colour;
uniform bool stem;
in vec3 N; in vec2 T; in float D; in float O;
layout(location=0) out vec4 c;
layout(location=1) out vec4 m;
void main(){
    vec4 paint=texture(colour,T);
    if(!stem && paint.a<.42) discard;
    c=vec4((stem?vec3(.071,.048,.027):pow(paint.rgb,vec3(2.2)))*O,1.);
    m=vec4(normalize(N)*.5+.5,D*.5+.5);
}
"""


def images(r,model,lod):
    v,i=lod
    tri=i.reshape(-1,3)
    items=[]
    for stem in (False,True):
        ix=tri[(v['d'][tri[:,0],3]>=64)==stem]
        w=v[ix]
        p=w['p']
        n=w['n'][...,:3]/127.
        t=w['t']
        vao,b=r.upload(Mesh('','',p,n,t))
        b.write(np.concatenate([p,n,t,w['d'][...,:1]/255.],axis=2).astype('f4').tobytes())
        items.append((vao,b,stem))
    px=192
    ss=4
    edge=px*ss
    target,col,normal=r.target(edge,edge)
    target.use()
    r.ctx.viewport=(0,0,edge,edge)
    r.ctx.enable_only(moderngl.DEPTH_TEST)
    r.prog['frame'].write(np.eye(3,dtype='f4').tobytes())
    c=np.array(model['centre'])
    radius=model['radius']
    def read(tex):
        rgb=np.frombuffer(tex.read(),'<f2').reshape(edge,edge,4)[::-1].astype('f4')
        return cv2.resize(rgb,(px,px),interpolation=cv2.INTER_AREA)
    atlas=np.zeros((px*8,px*8,8),'f4')
    for j in range(8):
        for i in range(8):
            x,z=np.array([i,j])/7.*2.-1.
            a,b=.5*(x-z),.5*(x+z)
            eye=unit(np.array([a,max(0.,1-abs(a)-abs(b)),b]))
            right=unit(np.cross(UP,eye))
            vp=np.eye(4)
            vp[:3,:3]=np.stack([right,np.cross(eye,right),-eye])/radius
            vp[:3,3]=-vp[:3,:3]@c
            target.clear(0,0,0,0,depth=1.)
            r.prog['vp'].write(vp.T.astype('f4').tobytes())
            for vao,_,stem in items:
                r.prog['stem']=stem
                vao.render()
            atlas[j*px:(j+1)*px,i*px:(i+1)*px]=np.concatenate([read(col),read(normal)],2)
    for vao,b,_ in items:
        vao.release()
        b.release()
    a=atlas[:,:,3].copy()
    assert np.all(a.reshape(8,px,8,px).mean(axis=(1,3))>.04)
    pos=distance_transform_edt(a<.04,return_distances=False,return_indices=True)
    raw=atlas[pos[0],pos[1]]
    raw/=np.maximum(.01,raw[...,3:4].copy())
    return colour_chain(raw[:,:,:3],a,coverage=.45,levels=7),mask_chain(halve(raw[:,:,4:]),levels=6)


def bake(src,dst):
    if src.resolve()==dst.resolve():
        raise ValueError('Use a separate output folder')
    db=json.loads((src/'plants.json').read_bytes())
    raw=np.memmap(src/'plants.bin','u1','r')
    def fetch(pair):
        return raw[pair[0]:pair[0]+pair[1]]
    models=db['models']
    atlas_id=db.get('brnistra',db['textures']['leaf']['layers'])
    assert atlas_id<64
    textures={}
    for name,t in db['textures'].items():
        textures[name]=[[fetch(entry) for entry in levels] for levels in t['levels']]
    image,rgb,alpha,normals=racemes()
    print('Leaf coverage',round(float((alpha>.45).mean()),4),flush=True)
    textures['leaf'][atlas_id:atlas_id+1]=[colour_chain(rgb,alpha,coverage=.45)]
    textures['leafNormal'][atlas_id:atlas_id+1]=[normal_chain(normals[:,:,:2])]
    r=Renderer()
    r.prog=r.ctx.program(vertex_shader=VERT,fragment_shader=FOLIAGE)
    texture=r.ctx.texture((2048,2048),4,image.tobytes())
    texture.build_mipmaps()
    texture.anisotropy=8.
    texture.use(0)
    old_v=fetch(db['vertices']).view(VERTEX)
    old_i=fetch(db['indices']).view('<u4')
    vertices=[]
    indices=[]
    vo=io=0
    for m in models:
        broom=m['name'] in ('broom1','broom2')
        if broom:
            pairs=shoots(m,atlas_id,61 if m['name']=='broom1' else 160)
            textures['crown'][m['image']],textures['crownNormal'][m['image']]=images(r,m,pairs[0])
            m['tint']=[.91,.98,.78]
            m['triangles']=[len(i)//3 for v,i in pairs]
            print(m['name'],m['triangles'],'64 views',flush=True)
        else:
            pairs=[]
            for a,count,base in m['lods']:
                i=old_i[a:a+count]
                v=old_v[base:base+int(i.max())+1]
                pairs.append((v,i))
        m['lods']=[]
        for v,i in pairs:
            assert len(i)%3==0 and i.max()<len(v)
            m['lods'].append([io,len(i),vo])
            vertices.append(v)
            indices.append(i)
            vo+=len(v)
            io+=len(i)
    out=Pack(dst,'plants')
    for key,t in db['textures'].items():
        for chain in textures[key]:
            assert [len(a) for a in chain]==[pair[1] for pair in t['levels'][0]]
        out.texture(key,t['format'],t['w'],t['h'],textures[key],t['dim'])
    out.db.update(vertices=out.put(np.concatenate(vertices)),indices=out.put(np.concatenate(indices)),
                  models=models,grown=db['grown'],brnistra=atlas_id)
    out.close()


if __name__=='__main__':
    bake(Path(sys.argv[1]),Path(sys.argv[2]))
