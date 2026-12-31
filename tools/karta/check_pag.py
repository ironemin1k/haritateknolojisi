"""Acceptance on decoded GPU geometry, independent of construction formulas.
Reads the final country folder after the other limestone and harbour passes.
"""
from pathlib import Path
import sys
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import Survey,Masonry,side,terrain,unit

def verify(folder):
    s=Survey(folder)
    db=s.sites['pagStructure']
    m=Masonry(s)
    road=s.lines['pag']
    index=s.sites.get('pagBend',{}).get('crown',340)
    origin,f,base=road[index,[0,2]],unit(road[index,3:5]),road[index,1]
    sub=road[index-220:index+208]
    tree=cKDTree(sub[:,[0,2]])
    def projection(p):
        planar=p[:,[0,2]]
        idx=tree.query(planar)[1]
        delta=planar-sub[idx][:,[0,2]]
        tangent=sub[idx,3:5]
        return 2.*(idx-220)+(delta*tangent).sum(1),(delta*side(tangent)).sum(1)
    def along(p):return projection(p)[0]
    def across(p):return projection(p)[1]
    def level(x):return np.interp(x,2.*(np.arange(len(sub))-220),sub[:,1])
    if index!=340:
        successive=np.linalg.norm(np.diff(sub[:221,[0,2]],axis=0),axis=1)
        assert np.max(abs(successive-2.))<.012
        on_curve=road[index-66:index-50]
        radius=1./np.mean(np.diff(np.unwrap(np.arctan2(on_curve[:,4],on_curve[:,3])))/2.)
        assert abs(radius-100.)<.03
        print('D106 central arc measured radius %.3f m, maximum sample interval %.4f m'%(radius,max(successive)))
    assert m.indices.nbytes%4==0
    j=db['arch']
    v,p=m.part(j)
    x,z=projection(p)
    y=p[:,1]-base
    # The superstructure follows the curve but the ring stays on its axis.
    ring=p[:193*2*8]
    x[:len(ring)]=(ring[:,[0,2]]-origin)@f
    z[:len(ring)]=(ring[:,[0,2]]-origin)@side(f)
    # Sample the finished mesh, not the unquantised Site.
    stone=(v['c'][:,3]==20)&(np.arange(len(v))<len(ring))
    endpoints=[]
    for position in (-96.6,0.,96.6):
        q=stone&(abs(x-position)<.006)&(abs(abs(z)-3.5)<.16)
        ring=y[q&(abs(abs(z)-3.50)<.007)]
        assert abs(np.ptp(z[q])-7.)<.012
        assert abs(np.ptp(ring)+.26-(2.3 if position else 3.))<.012
        endpoints.append(float(ring.max())+.11)
    rise=endpoints[1]-np.mean(endpoints[::2])
    assert abs(rise-27.6)<.01
    print('Arch section span 193.20 m, decoded rise %.4f m, width 7.00 m'%rise)
    # Inspect the web and top/bottom flange of both girders in both spans.
    for axis in (-81.55,81.55):
        for line in (-2.3,2.3):
            q=(v['c'][:,3]==8)&(abs(x-axis)<.006)&(abs(abs(z-line)-.36)<.006)
            r=(v['c'][:,3]==8)&(abs(x-axis)<.006)&(abs(abs(z-line)-.4)<.006)
            assert q.any() and r.any()
            assert abs(y[q].max()-y[r].min()-1.5)<.01
    print('2 steel runs, paired 1.50 m girders at 4.60 m centres')
    b=s.boxes[db['supports']]
    assert b.shape==(44,7)
    axes=np.array([-104.85,-81.55,-58.25,-34.95,-23.3,23.3,34.95,58.25,81.55,104.85,128.15])
    shafts=b[1::2]
    assert np.max(abs(along(shafts)-np.repeat(axes,2)))<.026
    assert np.max(abs(across(shafts)-np.tile([-2.3,2.3],11)))<.006
    assert np.max(abs(b[::2,1]+b[::2,4]-shafts[:,1]+shafts[:,4]))<.001
    assert (shafts[:,1]+shafts[:,4]<level(along(shafts))-2.73).all()
    for axis,line,col in zip(np.repeat(axes,2),np.tile([-2.3,2.3],11),shafts):
        # Eight actual corners at the bottom and top collars of each jacket.
        for end in [-1,1]:
            h=col[1]-base+end*(col[4]+.015)
            q=(abs(y-h)<.006)&(np.linalg.norm(p[:,[0,2]]-col[[0,2]],axis=1)<.68)&(v['c'][:,3]==8)
            pts=np.unique(p[q],axis=0)
            assert len(pts)==8,(axis,line,h,len(pts))
    print('11 pairs of octagonal jackets, 44 foot and shaft contact boxes')
    full=[]
    for j in db['deck']:
        v,p=m.part(j)
        x=along(p)
        seg=(x>=-128.15)&(x<=151.45)
        for station in np.unique(np.rint(x[seg]/2.)*2.):
            take=abs(x-station)<.08
            t=take&(v['c'][:,3]==11)
            slab=take&(v['c'][:,3]==20)
            if not t.any() or not slab.any():continue
            full.append([station,np.ptp(across(p[t])),np.ptp(across(p[slab])),
                         np.max(abs(p[t,1]-level(x[t])-.02))])
    count,width,total,err=np.array(full).T
    assert np.array_equal(np.unique(count),np.arange(-128,152,2))
    assert np.max(abs(width-7.6))<.007 and np.max(abs(total-10.5))<.007 and max(err)<.005
    print('Deck stations',len(np.unique(count)),'min/max carriageway %.4f/%.4f m, outside %.4f/%.4f m, max grade error %.3f mm'%
          (min(width),max(width),min(total),max(total),max(err)*1000))
    if 'pagBend' in s.sites:
        # Independent check of the packed per-vertex distances used by
        # BridgeContact. A stale origin on the far bank jumps 28 metres.
        road_id=list(s.ways).index('pag')
        residual=[]
        for j,chunk in enumerate(m.chunks):
            if chunk['reach']!=9000.:continue
            color=m.vertices[chunk['base']]['c']
            if color[3]!=11 or color[2]!=128+road_id:continue
            v,p=m.part(j)
            select=v['c'][:,3]==11
            frame=m.frames[j]
            dist=frame[7]-1.+frame[5]+v['uv'][select,1].astype(float)*frame[6]/32767.
            keep=abs(dist-index*2.)<350.
            residual.extend(abs(dist[keep]-index*2.-along(p[select][keep])))
        assert len(residual)>1500 and max(residual)<.065
        b=s.boxes
        mask=(np.linalg.norm(b[:,[0,2]]-origin,axis=1)<402.)&(abs(b[:,5]-.16)<.003)&(abs(b[:,3]-3.1)<1.)
        u,z=projection(b[mask])
        assert min(abs(z))>4.20 and max(abs(z))<4.30
        for sign in (-1,1):
            keep=sign*z>0.
            order=np.argsort(u[keep])
            lengths=b[mask][keep,3][order]
            # A guard crossing a curve has a different plan length on
            # each side. Verify the physical overlap, not station spacing.
            spaces=np.linalg.norm(np.diff(b[mask][keep][:,[0,2]][order],axis=0),axis=1)
            assert max(spaces-lengths[:-1]-lengths[1:])<.01
        print('Checked',len(residual),'distance tags, max tangent projection difference %.3f m'%max(residual),
              'and',len(u),'guard volumes on both sides')
    first,n,start,number=db['coast']
    solids=s.boxes[start:start+number]
    points=np.concatenate([m.part(j)[1] for j in range(first,first+n)])
    roadtree=cKDTree(s.mark[:,[0,2]])
    # The widening moves the two curbs out by 20 cm. Measure across
    # the D106 tangent and check for any other road even closer.
    def margin(p):
        d,k=roadtree.query(p[:,[0,2]])
        return np.minimum(abs(across(p))-3.80,d-s.mark[k,5])
    gap=margin(points).min()
    clear=(margin(solids)-np.hypot(solids[:,3],solids[:,5])).min()
    assert gap>.70 and clear>1. and len(solids)==number
    # The spurs cannot narrow the channel and the fill cannot break the slab.
    assert min(abs(along(points)))>86.
    grid=np.stack(np.meshgrid(np.arange(-189.,189.,.5),np.arange(-5.,5.1,.5)),-1).reshape(-1,2)
    site=grid[:,0]
    centre=np.column_stack([np.interp(site,2.*(np.arange(len(sub))-220),sub[:,j]) for j in [0,2,3,4]])
    h=terrain(s,centre[:,:2]+grid[:,1:]*side(centre[:,2:4]))
    headroom=level(grid[:,0])-h
    assert np.min(headroom)>.90
    print('Packed shore %d vertices, %d solids, clearance to road %.3f/%.3f m, minimum fill depth %.3f m'%
          (len(points),number,gap,clear,np.min(headroom)))
    print('Pag structure passed')
if __name__=='__main__':verify(Path(sys.argv[1]))
