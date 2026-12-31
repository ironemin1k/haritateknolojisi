"""Ground contact and entry lights in town, plus paint guides at two-way bends.
Road cell references still point to the original line work. The upper bit
signals a second, sparse lookup in the same GPU buffer (see road.wgsl).
"""
import json
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import smooth

def corners(s):
    # Only a pair of paved roads, never a crossing or a third arm.
    for key,w in s.ways.items():
        join=w['joins'][1]
        if not join or join[1]!=0 or w['kind']!=2:continue
        other=join[0]
        back=s.ways[other]['joins'][0]
        if not back or back[0]!=key or s.ways[other]['kind']!=2:continue
        k=back[1]
        a,b=s.lines[key],s.lines[other]
        center=b[0,[0,2]]
        if np.linalg.norm(center-a[k,[0,2]])>.4:continue
        if any(np.linalg.norm(q[[0,2]]-center)<15 for name,_,_,_,_,q in s.joins() if name not in (key,other)):continue
        dot=a[k,3:5]@b[0,3:5]
        if dot>.8 or dot<-.55:continue
        n=3 if dot<-.22 else 4
        yield np.array([2*n,b[0,1],*a[k-n,[0,2]],*center,*b[n,[0,2]]],dtype='<f4')

def towns(s,out,emitters):
    cells=s.view('roads',s.net['cells'],'<u4').copy()
    w,h=s.net['cw'],s.net['ch']
    assert s.net['cell']==16 and w%8==h%8==0 and not np.any(cells>>31)
    b=s.boxes
    houses=b[(b[:,3]>2.25)&(b[:,4]>2.4)&(b[:,5]>2.6)&(b[:,3]<12)&(b[:,5]<12)].astype(float)
    buildings=cKDTree(houses[:,[0,2]])
    emitters=np.array(emitters)
    lamps=cKDTree(emitters[:,[0,2]])
    anchors=set()
    guides={}
    def nearby(p,r):
        a,b=np.floor((p-s.origin-r)/16).astype(int)
        c,d=np.floor((p-s.origin+r)/16).astype(int)
        for z in range(max(0,b),min(h,d+1)):
            for x in range(max(0,a),min(w,c+1)):yield x,z
    for q in houses:anchors.update(nearby(q[[0,2]],np.linalg.norm(q[[3,5]])+6))
    for lamp in emitters:anchors.update(nearby(lamp[[0,2]],7))
    arcs=list(corners(s))
    for arc in arcs:
        for tag in nearby(arc[4:6],12):
            anchors.add(tag)
            guides[tag]=arc
    # Per square metre: contact and lamp energy (8 bits each), terrain
    # elevation (16 bits). Shared border samples prevent seams in motion.
    keys=np.array(sorted(anchors))
    head=8
    tiles=np.zeros((len(keys),head+17*17),dtype='<u4')
    texel=np.indices((17,17))[::-1].reshape(2,-1).T
    for start in range(0,len(keys),64):
        sl=slice(start,start+64)
        p=(keys[sl,None,:]*16+texel[None,:,:]+s.origin).reshape(-1,2)
        _,idx=buildings.query(p,k=6)
        q=houses[idx]
        x,z=np.moveaxis(p[:,None,:]-q[:,:,[0,2]],-1,0)
        c,t=np.cos(q[:,:,6]),np.sin(q[:,:,6])
        dx=np.maximum(0,abs(c*x-t*z)-q[:,:,3])
        dz=np.maximum(0,abs(t*x+c*z)-q[:,:,5])
        edges=np.partition(np.hypot(dx,dz),1,axis=1)
        shade=.75*np.exp(-1.55*edges[:,0])+.25*smooth(5.,1.,edges[:,1])
        d,i=lamps.query(p)
        y=s.height(p.clip(s.origin,s.origin+np.array([w,h])*16-4))
        light=np.exp(-d*d*.185)*smooth(6.,3.5,abs(emitters[i,1]-y))
        word=lambda a:np.rint(a).astype('<u4')
        data=word(shade*255)+(word(light*255)<<8)+(word((y+512).clip(0,4095)*16)<<16)
        tiles[sl,head:]=data.reshape(-1,289)
    table=np.zeros(w*h//64,dtype='<u4')
    sub={}
    base=len(cells)+len(table)
    for i,(x,z) in enumerate(keys):
        if (x,z) in guides:tiles[i,:head]=guides[x,z].view('<u4')
        block=(z//8)*(w//8)+x//8
        if block not in sub:
            table[block]=base+64*len(sub)
            sub[block]=np.zeros(64,dtype='<u4')
        sub[block][(z%8)*8+x%8]=i
        cells[z*w+x]|=np.uint32(1<<31)
    with (out/'roads.bin').open('r+b') as f:
        f.seek(s.net['segments'][0])
        segments=f.read(s.net['segments'][1])
        offset=s.net['cells'][0]
        f.seek(offset)
        cells.tofile(f)
        table.tofile(f)
        indices=np.array(list(sub.values()))
        (np.uint32(base+64*len(sub))+indices*np.uint32(tiles.shape[1])).tofile(f)
        tiles.tofile(f)
        s.net['cells']=[offset,f.tell()-offset]
        f.write(bytes(-f.tell()%256))
        s.net['segments'][0]=f.tell()
        f.write(segments)
    (out/'roads.json').write_text(json.dumps(s.net,separators=(',',':')),encoding='utf8')
    print('Street tiles',len(keys),'turns',len(arcs),'bytes',s.net['cells'][1])
