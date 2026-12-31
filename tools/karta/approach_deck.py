"""Re-seat the short D8D deck after the Obala junction is regraded.
The source chunk already has the split terminal triangles. Keep their indices.
"""
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import terrain,side,unit,smooth

def abutment(s):
    r=s.lines['d8d']
    tube,a,b=s.ways['d8d']['spans'][0]
    assert not tube and a==2 and b==19
    path=r[a-1:b+2]
    q=path[0]
    n=len(path)
    o=q[[0,2]]
    edge=q[5]
    geom=s.sites
    road=list(s.ways).index('d8d')
    def array(key,typ):
        start,size=geom[key]
        return np.memmap(s.src/'sites.bin',dtype=typ,offset=start,mode='r+',shape=size//np.dtype(typ).itemsize)
    v=array('vertices',np.dtype([('p','<i2',3),('uv','<i2',2),('n','i1',2),('c','u1',4)]))
    frames=array('frames','<f4').reshape(-1,8)
    indices=array('indices','<u2')
    boxes=array('boxes','<f4').reshape(-1,7)
    chunks=geom['chunks']
    matches=[j for j,c in enumerate(chunks) if c['reach']==5200 and v[c['base']]['c'][3]==11
             and v[c['base']]['c'][2]==128+road and abs(frames[j,7]-3.)<.01]
    assert len(matches)==1
    head=matches[0]
    def part(j):
        c=chunks[j];f=frames[j]
        index=indices[c['first']:c['first']+c['count']]
        vert=v[c['base']:c['base']+1+int(index.max())]
        return vert,f[:3]+vert['p'].astype(float)*(f[3]/32767.)
    verts,xyz=part(head)
    rows=xyz[:5*n].reshape(n,5,3)
    width=np.linspace(-edge,edge,5)
    old=rows[:,:,1].copy()
    # Drain towards the same side as the through road. Ease out of that
    # crown across the span, without lifting the footing above the ground.
    top=path[:,1,None]-width*path[:,7,None]+.020
    end=terrain(s,rows[0][:,[0,2]])+.01
    top+=(end-top[0])*smooth(6.,0.,np.arange(n)*2.)[:,None]
    # Ease the original 12 cm kink just beyond the first joint.
    from scipy.ndimage import gaussian_filter1d
    blend=smooth(18.,11.,np.arange(n)*2.)*smooth(0.,6.,np.arange(n)*2.)
    top+=(gaussian_filter1d(top,1.2,axis=0,mode='nearest')-top)*blend[:,None]
    delta=(top-old)*smooth(20.,14.,np.arange(n)*2.)[:,None]
    tree=cKDTree(path[:,[0,2]])
    def offset(xz):
        # Invert the changing local road frame, including on the outer
        # edge where every span of a turn is longer than two metres.
        u=tree.query(xz)[1].astype(float)
        for _ in range(6):
            i=np.minimum(u.astype(int),n-2)
            ref=path[i]+(u-i)[:,None]*(path[i+1]-path[i])
            vec=xz-ref[:,[0,2]]
            along=np.sum(vec*unit(ref[:,3:5]),axis=1)
            u=np.clip(u+along*.5,0,n-1)
        across=np.sum(vec*side(unit(ref[:,3:5])),axis=1)
        h=np.clip((across/edge+1.)*2.,0.,4.)
        col=np.minimum(h.astype(int),3)
        def sample(j):return delta[j,col]+(h-col)*(delta[j,col+1]-delta[j,col])
        return sample(i)+(u-i)*(sample(i+1)-sample(i))
    # The kerbs, parapets and their fittings use the same displacements
    # as the deck. Identify short detail batches by position and material.
    batches=0
    for j,c in enumerate(chunks):
        if j!=head and (c['reach'] not in (245.,420.) or np.linalg.norm(np.array(c['centre'])[[0,2]]-o)>c['radius']+8.):continue
        vertex,p=part(j)
        if j!=head:
            d,i=tree.query(p[:,[0,2]])
            if not np.all((d>edge-.22)&(d<edge+1.6)):continue
            if np.max(abs(p[:,1]-path[i,1]))>1.96:continue
        shift=offset(p[:,[0,2]])
        if j==head:
            shift[:n*5]=delta.ravel()
            # Cap copies and inserted seam vertices have different indices
            # but must describe exactly the same edge as the terrain.
            along=(p[:,[0,2]]-o)@q[3:5]
            near=(abs(along)<.004)&(np.linalg.norm(p[:,[0,2]]-o,axis=1)<edge+.01)
            across=(p[:,[0,2]]-o)@side(q[3:5])
            knots=np.min(abs(across[:,None]-width),axis=1)<.003
            inserted=near&~knots
            shift[inserted]=terrain(s,p[inserted][:,[0,2]])+.01-p[inserted,1]
        # The left rail actually starts on the second cross-section.
        # The generator had left an isolated upright a full bay earlier,
        # inside the swept edge of the through road. Recess the kerb here
        # and terminate the rail on the first real post instead.
        if j==head:
            left=5*n+40
            for k in (left,left+1,left+4*n,left+4*n+1,left+8*n):
                shift[k]=end[0]+(.012 if k!=left else -.008)-p[k,1]
        elif c['reach']==420. and (p[0,[0,2]]-o)@side(q[3:5])<0.:
            # The lower end-cap closes the slab. Only the post cap moves.
            first=path[1]
            face=first[[0,2]]-side(first[3:5])*(edge+.88)
            if len(p)!=48:raise ValueError('Unexpected first post geometry')
            post=p[24:]-p[24:].mean(axis=0)
            b=first[3:5]
            normal=side(b)
            ax=post[:,[0,2]]@q[3:5]
            az=post[:,[0,2]]@side(q[3:5])
            xz=face-.035*b+ax[:,None]*b+az[:,None]*normal
            unit_=frames[j,3]/32767.
            coords=np.rint((xz-frames[j,[0,2]])/unit_)
            assert abs(coords).max()<=32767
            vertex['p'][24:,0]=coords[:,0];vertex['p'][24:,2]=coords[:,1]
            p[24:,0]=xz[:,0];p[24:,2]=xz[:,1]
            shift[24:]=post[:,1]+old[1,0]+delta[1,0]+.509-p[24:,1]
            shift[:24]=end[0]-.234+np.where(p[:24,1]>p[:24,1].mean(),.245,-.39)-p[:24,1]
        step=frames[j,3]/32767.
        coord=vertex['p'][:,1].astype(float)+np.rint(shift/step)
        assert np.max(abs(coord))<=32767
        vertex['p'][:,1]=coord
        if j==head:
            xyz=vertex['p'][:5*n].astype(float).reshape(n,5,3)
            norm=unit(np.cross(np.gradient(xyz,axis=1),np.gradient(xyz,axis=0)))
            assert np.min(norm[:,:,1])>.9
            octa=norm/abs(norm).sum(2,keepdims=True)
            vertex['n'][:5*n]=np.rint(octa[:,:,[0,2]].reshape(-1,2)*127.)
            # The insertions at the joint are part of the same smooth ribbon.
            extra=near&(vertex['c'][:,3]==11)&(np.arange(len(vertex))>=5*n)
            across=(p[extra][:,[0,2]]-o)@side(q[3:5])
            for f,k in enumerate((0,2)):
                vertex['n'][extra,f]=np.rint(np.interp(across,width,octa[0,:,k])*127.)
        p[:,1]=frames[j,1]+coord*step
        c['radius']=max(c['radius'],float(np.linalg.norm(p-c['centre'],axis=1).max()+.08))
        batches+=1
    assert batches==4,batches
    # Take barrier centres from the *new* deck, not the pre-fit design bank.
    points=boxes[:,[0,2]]
    d,i=tree.query(points)
    keep=(np.max(abs(boxes[:,3:6]-[3.1,.55,.16]),axis=1)<.002)&(d<edge+1.3)&(i<10)
    ids=np.flatnonzero(keep)
    assert len(ids)==6
    near=path[i[ids]]
    across=np.sum((points[ids]-near[:,[0,2]])*side(near[:,3:5]),axis=1)
    boxes[ids,1]=(old+delta)[i[ids],np.where(across<0,0,4)]+.50
    for idx,sg in zip(ids,across):
        if i[idx]!=1:continue
        # Keep the far end fixed. Do not leave an invisible extension
        # where the barrier opens into Obala.
        x,_,z,h,_,_,yaw=boxes[idx]
        axis=np.array([np.cos(yaw),-np.sin(yaw)])
        k=1 if sg<0 else 0
        foot=path[k,[0,2]]+np.sign(sg)*(edge+1.)*side(path[k,3:5])
        cut=((foot-[x,z])@axis+h-.06)*.5
        assert 0.<cut<h-.4
        boxes[idx,[0,2]]+=axis*cut
        boxes[idx,3]-=cut
    print('Bridge',head,'batches',batches,'rail boxes',ids,'largest deck shift m',round(float(abs(delta).max()),4))
    v.flush();boxes.flush()

