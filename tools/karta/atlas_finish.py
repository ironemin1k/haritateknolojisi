"""Postprocess packed survey and sites in a separate directory, before install."""
from pathlib import Path
import sys
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import Survey,Masonry,terrain
from hill_roads import write_ground
from pag import crossing,timber,cut
from karst import ranges,escarpments,ribs,glasshouses

def gardens(s,m):
    # Extract ground-level dom.pergola and its furniture by the post
    # layout. Ignore roof terraces and partial, differently sized arbours.
    objects=[]
    for j,c in enumerate(m.chunks[:-1]):
        if c['reach']!=3600 or m.chunks[j+1]['reach']!=340:continue
        v,p=m.part(j)
        oak=(v['c']==[140,121,102,2]).all(1)
        if oak.sum()!=96:continue
        posts=p[oak][:64].reshape(4,16,3).mean(1)
        x,z=posts[2]-posts[0],posts[1]-posts[0]
        if abs(np.linalg.norm(x)-4.2)>.02 or abs(np.linalg.norm(z)-3.1)>.02:continue
        x/=4.2; z/=3.1
        at=posts.mean(0);at[1]-=1.05
        if abs(at[1]-terrain(s,at[::2]))>.91:continue
        v1,p1=m.part(j+1)
        col=v1['c']
        top=(col==[140,138,128,8]).all(1)
        if top.sum()!=24 or np.linalg.norm(p1[top].mean(0)-at-.8*x-.05*z-[0,.72,0])>.04:continue
        # Remove both draw levels of the same geometry before substituting
        # destructible parts. Keep doors, shutters, steps and wall vines.
        cut(m,j,oak|((v['c'][:,3]==23)&(abs((p-at)@x)<2.34)&(abs((p-at)@z)<1.81)&(p[:,1]>at[1]+2.2)))
        local=p1-at
        u=local@x;w=local@z; h=local[:,1]
        roof=(col==[140,121,102,2]).all(1)
        foliage=(col[:,3]==23)&(w>1.71)&(w<1.84)&(h>1.12)
        furniture=top|((col==[54,33,19,8]).all(1))|((col==[38,24,14,8]).all(1))
        stem=(col[:,3]==5)&(abs(u-.8)<.06)&(abs(w-.05)<.06)&(h<.74)
        remove=roof|foliage|furniture|stem
        yaw=-np.arctan2(x[2],x[0])
        objects.append(['pergola',*at,yaw])
        objects.append(['garden',*(at+x*.8+z*.05),yaw])
        pots=np.flatnonzero((col==[84,38,22,8]).all(1))
        if len(pots)%20==0:
            for group in pots.reshape(-1,20):
                q=p1[group]
                if np.ptp(q,axis=0).max()>1:continue
                pos=(q.max(0)+q.min(0))*.5
                pos[1]=q[:,1].min()+.1
                rel=p1-pos
                remove[group]=True
                remove|=(col[:,3]==23)&(np.hypot(rel[:,0],rel[:,2])<.85)&(rel[:,1]<1.75)
                objects.append(['pot',*pos,yaw])
        cut(m,j+1,remove)
    print('Gardens',len(objects),'components',sum(o[0]=='pergola' for o in objects),'pergolas')
    assert any(o[0]=='pergola' and abs(o[1]+298.4)<2 and abs(o[3]+3252)<2 for o in objects)
    s.sites['gardens']=objects

def build(root,out,maps):
    assert root.resolve()!=out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    s=Survey(root)
    assert 'gardens' not in s.sites
    m=Masonry(s)
    m.revised=s.boxes.copy()
    m.extra_walls=[];m.fixed_walls=[]
    m.i[0]=m.indices.copy()
    gardens(s,m)
    timber(s,m)
    bridge=crossing(s,m,out)
    road=cKDTree(s.mark[:,[0,2]])
    changes=escarpments(s,road)
    write_ground(s,out,changes+[bridge])
    ranges(s,out)
    from armatura import drape
    drape(s,m)
    ribs(s,m,road)
    glasshouses(s,m,road,maps)
    # Preserve chunk and vertex IDs, compact only the removed triangles.
    indices=m.i[0]; kept=[]
    for c in m.chunks[:len(m.frames)]:
        a=c['first']
        tri=indices[a:a+c['count']].reshape(-1,3)
        keep=tri[np.any(tri!=0,axis=1)].ravel()
        c['count']=len(keep)
        kept.append(keep)
    # Replace the removed viaduct support group with the new arch mesh,
    # so even readers that require a nonempty draw see a valid group.
    empty=[i for i,a in enumerate(kept) if not len(a)]
    for i in empty:
        j=len(m.frames)
        kept[i]=m.i[1]
        m.f[i]=m.f[j]; m.chunks[i]=m.chunks[j].copy()
        del m.i[1],m.f[j],m.chunks[j]
    m.i=kept+m.i[1:]
    assert len(m.i)==len(m.f)==len(m.chunks)
    cursor=0
    for c,idx in zip(m.chunks,m.i):
        assert c['count']==len(idx)>0
        c['first']=cursor;cursor+=len(idx)
    if cursor%2:m.i.append(np.zeros(1,'<u2'))
    m.save(out)

if __name__=='__main__':build(*map(Path,sys.argv[1:4]))

