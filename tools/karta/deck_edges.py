"""Subdivide the original terminal triangles at the diagonals of the terrain.
Keep the neighbouring strip, guard and material indices intact.
"""
import numpy as np
from survey_detail import terrain

def breaks(s,a,b):
    # Triangles change plane on x, z or x+z crossing a lattice line.
    p=(a[[0,2]]-s.origin)/2.
    d=(b[[0,2]]-a[[0,2]])/2.
    result=[]
    for x,v in zip((*p,p.sum()),(*d,d.sum())):
        if abs(v)<1.e-6:continue
        for n in range(int(np.floor(min(x,x+v)))+1,int(np.ceil(max(x,x+v)))):
            at=(n-x)/v
            if .003<at<.997:result.append(at)
    return sorted(set(result))

def stitch(m,j,v,rows,head,tail):
    s=m.s
    frame=m.f[j]
    step=frame[3]/32767.
    c=m.chunks[j]
    xyz=frame[:3]+step*v['p'].astype(float)
    add=[]
    split={}
    for start,first,cap in ((head,0,5*rows),(tail,5*(rows-1),5*rows+20)):
        if not start:continue
        for k in range(4):
            a,b=xyz[first+k:first+k+2]
            t=np.array(breaks(s,a,b))
            if not len(t):continue
            p=a+t[:,None]*(b-a)
            contact=terrain(s,p[:,[0,2]])+.01
            if np.max(abs(contact-p[:,1]))<.007:continue
            p[:,1]=contact
            local=np.rint((p-frame[:3])/step)
            assert np.max(abs(local))<=32767
            # Two copies of the side face have opposite winding. Split
            # both, using the identical quantized position as the road top.
            for left,right in ((first+k,first+k+1),(cap+k*2,cap+k*2+2),(cap+10+k*2,cap+12+k*2)):
                assert np.max(abs(xyz[left]-a))<.005
                ids=[]
                for pos,u in zip(local,t):
                    if ids and np.array_equal(add[-1]['p'],pos):continue
                    point=v[left].copy()
                    point['p']=pos
                    point['uv']=np.rint(v[left]['uv']*(1.-u)+v[right]['uv']*u)
                    ids.append(len(v)+len(add))
                    add.append(point)
                split[left,right]=ids
                split[right,left]=ids[::-1]
    if not add:return
    # Reference the refined chunk in the original draw call. It replaces
    # the former index range, so there is no overlay or coincident triangle.
    src=m.indices[c['first']:c['first']+c['count']].reshape(-1,3)
    limit=24*(rows-1)+96
    faces=[]
    for tri in src[:limit//3]:
        for i in range(3):
            a,b,h=map(int,(tri[i],tri[(i+1)%3],tri[(i+2)%3]))
            if (a,b) not in split:continue
            edge=[a,*split[a,b],b]
            faces.extend((x,y,h) for x,y in zip(edge,edge[1:]))
            break
        else:faces.append(tri)
    out=np.concatenate([v,np.array(add,dtype=v.dtype)])
    idx=np.concatenate([np.array(faces,dtype='<u2'),src[limit//3:]]).ravel()
    assert len(out)<65535 and len(idx)==len(src)*3+3*len(add)
    m.v.append(out)
    m.i.append(idx)
    c.update(base=m.nv,first=m.ni,count=len(idx))
    m.nv+=len(out)
    m.ni+=len(idx)
