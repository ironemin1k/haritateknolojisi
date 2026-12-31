"""Add the summit road and the lane below the church after the old roads have
been graded. Both ride on the same triangulated ground as the existing network.
Run with a finished survey and a separate output folder, optionally a raw map pack.
"""
from pathlib import Path
import os, shutil, sys
if __name__=='__main__': os.environ.setdefault('NUMBA_NUM_THREADS','1')
from store import Pack
from survey_detail import Survey, Masonry
from junctions import update_normals
from bc import single_chain
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
import numpy as np
from survey_detail import side,unit,terrain,smooth

def controls(s,name):
    village=name=='vrh'
    r=s.lines[name]
    end=679 if village else 100
    o=r[-1,[0,2]]
    if village:
        # Offsets in metres in the same frame as the final Motovun station.
        points=[(0,0),(-8,1.5),(-17,3.6),(-23,3.6),(-29,1),(-31.8,-5),(-30,-13),(-25,-21),(-17,-29),(-11,-37)]
    else:
        points=np.loadtxt(Path(__file__).parent/'surveys/pod-kulom.txt')[:-1]
    points=np.vstack([o+points,r[end,[0,2]]])
    t=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))]
    start=r[-1,3:5]
    finish=np.array([.04,-1]) if village else -side(r[end,3:5])
    curve=CubicSpline(t,points,axis=0,bc_type=((1,start),(1,finish)))
    grid=np.linspace(0,t[-1],int(t[-1]*4))
    path=curve(grid)
    dist=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
    sample=np.linspace(0,dist[-1],1+round(dist[-1]/2))
    a=np.interp(sample,dist,grid)
    xz=curve(a)
    v=unit(curve(a,1))
    return xz,v,end

def grade(y0,start,end,head,tail,k):
    # Minimise total cut and fill. Constrain the pitch change per station and
    # ease the gradient on switchbacks, fixing both endpoint tangents.
    from scipy.sparse import eye, hstack, vstack, diags
    from scipy.optimize import linprog
    n=len(y0)
    def D(coeff):
        return diags(coeff,np.arange(len(coeff)),shape=(n-len(coeff)+1,n))
    d1=D([-1,1]); d2=D([1,-2,1])
    I=eye(n);zero=I.tocsr()*0
    A=vstack([hstack([I,-I]),hstack([-I,-I]),hstack([d1,zero[:-1]]),hstack([-d1,zero[:-1]]),hstack([d2,zero[:-2]]),hstack([-d2,zero[:-2]])])
    limits=.50-.136*smooth(.025,.06,abs(k[:-1]))
    limits[:6]=.48
    accel=np.full(n-2,.041)
    b=np.r_[y0,-y0,limits,limits,accel,accel]
    bounds=[(None,None)]*n+[(0,None)]*n
    for ix,val in [(0,start),(1,start+head*2),(n-2,end-tail*2),(n-1,end)]:bounds[ix]=(val,val)
    sol=linprog(np.r_[np.zeros(n),np.ones(n)],A_ub=A,b_ub=b,bounds=bounds,method='highs')
    if not sol.success:raise ValueError(sol.message)
    y=sol.x[:n]
    padded=np.r_[start-head*2*np.arange(18,0,-1),y,end+tail*2*np.arange(1,19)]
    filtered=gaussian_filter1d(padded,3.)[18:-18]
    return y+(filtered-y)*smooth(2.,11.,np.minimum(np.arange(n),np.arange(n)[::-1]))

def profile(s,name):
    xz,v,end=controls(s,name)
    r=s.lines[name]
    N=len(xz)
    t=2*np.arange(N)
    y0=terrain(s,xz)
    k=np.gradient(np.unwrap(np.arctan2(v[:,1],v[:,0])),2.)
    if name=='vrh':
        edge=r[end]
        slope=((r[end+1,1]-r[end-1,1])*.25*edge[3:5]-edge[7]*side(edge[3:5]))
        y=CubicSpline([0.,6.,16.,30.,42.,54.,t[-1]-10.,t[-1]-5.,t[-1]],
                      [r[-1,1],228.28,227.38,225.26,222.35,219.71,216.9,edge[1]-5*slope@v[-1],edge[1]],bc_type=((1,.076),(1,slope@v[-1])))(t)
        width=2.54+.66*smooth(10.,0.,t)+.38*smooth(8.,0.,t[-1]-t)
        bank=r[-1,7]*smooth(8.,0.,t)-slope@side(v[-1])*smooth(10.,4.,t[-1]-t)
    else:
        y=grade(y0,r[-1,1],r[end,1],.205,0.,k)
        width=2.90+.8*smooth(.018,.046,abs(k))-.2*smooth(14.,0.,t)
        bank=np.clip(-k*1.1,-.04,.04)*smooth(0.,15.,t)*smooth(0.,15.,t[-1]-t)
    return np.column_stack([xz[:,0],y,xz[:,1],v,width,k,bank]),end

ROUTES=[('t_torre','pod_kulom','Pod Kulom',5),('vrh','pod_zidinama','Pod zidinama',4)]

def roads(s,out,tracks):
    # Only replace changed cell lists. Their high bits and the sparse urban
    # lookup following the grid belong to urban_tiles and must not move.
    from collections import defaultdict
    changes=defaultdict(list)
    b=Pack(out,'roads')
    b.db=dict(s.net)
    cells=s.view('roads',s.net['cells'],'<u4').copy()
    seg=s.view('roads',s.net['segments'],'<f4').reshape(-1,12)
    s.ways["d8e"].setdefault("accesses",[]).append([138.,180.,1])
    lines=[s.mark]
    for old,name,label,kind in ROUTES:
        q,end=tracks[old]
        number=len(b.db['roads'])
        assert number<128 and s.ways[old]['joins'][1] is None
        s.ways[old]['joins'][1]=[name,0]
        joins=[[old,len(s.lines[old])-1],[old,end]]
        b.db['roads'].append(dict(name=name,label=label,kind=kind,old=False,
            first=sum(map(len,lines)),count=len(q),spans=[],joins=joins,meets=[]))
        lines.append(q.astype('<f4'))
        for k,(a,c) in enumerate(zip(q,q[1:])):
            flags=512 if kind==4 else 0
            if k>=len(q)-6:flags|=3
            row=(a[0],a[2],c[0],c[2],a[1],c[1],a[5],c[5],2.*k,
                 kind+64*number+(flags<<13),a[6],a[7])
            margin=max(a[5],c[5])+3.
            ends=np.array(row[:4]).reshape(2,2)-s.origin
            x,z=np.floor((ends.min(0)-margin)/s.net['cell']).astype(int)
            u,v=np.floor((ends.max(0)+margin)/s.net['cell']).astype(int)
            for i in range(z,v+1):
                for j in range(x,u+1): changes[i*s.net['cw']+j].append(row)
    data=[seg]
    first=len(seg)
    for cell,rows in sorted(changes.items()):
        code=int(cells[cell])
        base=(code>>8)&0x7fffff
        batch=np.vstack([seg[base:base+(code&255)],np.array(rows,'<f4')])
        assert first<0x800000 and len(batch)<256
        cells[cell]=(code&0x80000000)|(first<<8)|len(batch)
        first+=len(batch)
        data.append(batch)
    b.db.update(line=b.put(np.vstack(lines)),cells=b.put(cells),segments=b.put(np.vstack(data)))
    b.close()

class Route:
    def __init__(self,q):
        self.line=q
        self.pos=q[:,[0,2]]
        self.tree=cKDTree(self.pos)

    def project(self,p):
        # The closest point can be on either side of the nearest station.
        k=self.tree.query(p)[1]
        i=np.clip(k[:,None]+[-1,0],0,len(self.pos)-2)
        delta=self.pos[i+1]-self.pos[i]
        t=np.clip(((p[:,None]-self.pos[i])*delta).sum(2)/(delta*delta).sum(2),0.,1.)
        gap=p[:,None]-self.pos[i]-delta*t[:,:,None]
        d=np.linalg.norm(gap,axis=2)
        j=(np.arange(len(p)),np.argmin(d,axis=1))
        seg,w=i[j],t[j]
        a=self.line[seg]+w[:,None]*(self.line[seg+1]-self.line[seg])
        g=(gap[j]*side(unit(a[:,3:5]))).sum(1)
        return d[j],a[:,1]-a[:,7]*g,a[:,5],seg+w

def footprint(s,q,pad):
    x,z=q[:,[0,2]].T
    lo=np.floor((np.array([min(x),min(z)])-pad-s.origin)/2).astype(int)
    hi=np.ceil((np.array([max(x),max(z)])+pad-s.origin)/2).astype(int)
    ij=np.stack(np.meshgrid(*[np.arange(a,b+1) for a,b in zip(lo,hi)]),-1).reshape(-1,2)
    return ij,s.origin+2*ij

def shape(s,old,q,end):
    village=old=='vrh'
    r=s.lines[old]
    ij,p=footprint(s,q,44)
    near=Route(q).tree.query(p)[0]<43
    p,ij=p[near],ij[near]
    d,y,w,t=Route(np.vstack([r[-17:-1],q])).project(p)
    # Match the incoming street through the first turn. The receiving
    # road crosses it at the bottom, so preserve that entire crossfall.
    native=terrain(s,p)
    length=np.clip(1.45*abs(y-native)+6.,6.,36.)
    if village:length=np.minimum(6.,length)
    amount=smooth(w+2.6+length,w+2.6,d)*smooth(12.,16.,t)
    tail=Route(r[end-52:end+24])
    gap,h,hw,_=tail.project(p)
    amount*=smooth(hw+.05,hw+1.9,gap)
    # Restrict the transition inside the receiving road to its existing plane.
    join=smooth(hw+1.75,hw+.25,gap)*smooth(w+3.,w+1.,d)
    source=native
    native=native+join*(h-native)
    target=native+(y-native)*amount
    # Keep the footprint of the old building foundations on the high side.
    if village:
        local=p-q[0,[0,2]]
        for x,y0,z,radius in [(-14.,229.,-9.,7.2),(-9.,228.75,-24.,4.)]:
            weight=smooth(radius+4.,radius,np.linalg.norm(local-[x,z],axis=1))*smooth(w+2.3,w+5.2,d)
            target+=weight*np.maximum(0.,y0-target)
        # Level the uphill door landing and the two house fronts without
        # disturbing the wheel strips or the historic road below.
        for x,z,height,radius in [(-2.4,-13.,228.05,3.7),(-6.,-11.6,229.1,2.3),
                                  (-16.,10.,227.7,4.5),(-12.,13.,228.2,4.)]:
            weight=smooth(radius+4.2,radius,np.linalg.norm(local-[x,z],axis=1))
            target+=weight*smooth(w+1.45,w+3.4,d)*np.minimum(0.,height-target)
        # The lower street runs parallel under this terrace. The third
        # vertex of a road triangle can be more than two metres past the kerb.
        apron=smooth(14.,8.,np.linalg.norm(p-q[-1,[0,2]],axis=1))
        protect=(1-apron)*smooth(hw+3.75,hw+2.35,gap)
        target+=protect*(source-target)
    use=abs(target-source)>.0005
    return ij[use],target[use]

def bay_width(at):
    # Outside the bend in Makarska, leave the road level at the lip and
    # give a stranded vehicle room to turn gently back into traffic.
    return 5.35*smooth(69.,77.,at)*smooth(89.,82.,at)

def bay_grade(s):
    q=s.lines['d8e'][58:101]
    ij,p=footprint(s,q,20)
    _,_,w,t=Route(q).project(p)
    i=np.minimum(t.astype(int),len(q)-2)
    a=q[i]+(q[i+1]-q[i])*(t-i)[:,None]
    u=((p-a[:,[0,2]])*side(a[:,3:5])).sum(1)
    width=bay_width(t+58)
    lip=w+1.22+width
    # Stay out of the original D8 wheel strips. A shallow outward crossfall
    # replaces the steep stone bank outside the walking path.
    y=a[:,1]-a[:,7]*np.minimum(u,w+1.)-.024*np.maximum(0.,u-w-1.)
    weight=smooth(w+.38,w+2.,u)*smooth(lip+2.6,lip+.35,u)*smooth(0.,1.2,width)
    native=terrain(s,p)
    target=native+weight*np.maximum(0.,y-native)
    use=abs(target-native)>.0005
    return ij[use],target[use]

def ground(s,out,tracks):
    changes=[shape(s,n,q,k) for n,(q,k) in tracks.items()]
    changes.append(bay_grade(s))
    write_ground(s,out,changes)

def write_ground(s,out,changes):
    dest=out/'land.bin'
    for ext in ['bin','json']:shutil.copyfile(s.src/('land.'+ext),out/('land.'+ext))
    def writable(name,arr):
        return np.memmap(dest,mode='r+',dtype=arr.dtype,offset=s.land[name][0],shape=arr.shape)
    s.hm=writable('heights',s.hm)
    s.bounds=writable('ranges',s.bounds)
    halo=set()
    for ij,y in changes:
        for i,j in np.unique(ij//64,axis=0):
            r=np.all(ij//64==[i,j],1)
            x,z=(ij[r]%64).T
            patch=s.hm[j*64:j*64+64,i*64:i*64+64]
            a,b=s.bounds[j,i].astype(float)
            h=a+patch*b
            h[z,x]=y[r]
            if h.min()<a or h.max()>a+65535*b:
                s.bounds[j,i]=[h.min()-.01,(np.ptp(h)+.02)/65535]
                a,b=s.bounds[j,i].astype(float)
            patch[:]=np.rint((h-a)/b).clip(0,65535)
            halo.update((i+dx,j+dz) for dx in [-1,0,1] for dz in [-1,0,1])
    s.hm.flush()
    s.bounds.flush()
    halo={(i,j) for i,j in halo if 0<=j<s.bounds.shape[0] and 0<=i<s.bounds.shape[1]}
    update_normals(s,dest,halo)
    print('Terrain blocks with normal halo',len(halo),flush=True)

def road_masks(s,out,raw,tracks):
    # The wheel material and the relief exclusion mask use different grids.
    # Decode the existing BC4 road blocks so the two roads combine at junctions.
    import json
    for ext in ['bin','json']:shutil.copyfile(raw/('maps.'+ext),out/('maps.'+ext))
    maps=json.loads((out/'maps.json').read_bytes())
    dest=out/'maps.bin'
    desc=maps['drive']
    drive=np.memmap(dest,mode='r+',dtype='u1',offset=desc['data'][0],shape=(desc['h'],desc['w'],4))
    road=maps['textures']['road']
    levels=[np.memmap(dest,mode='r+',dtype='<u8',offset=loc[0],shape=(road['h']>>(2+m),road['w']>>(2+m)))
            for m,loc in enumerate(road['levels'][0][:5])]
    for old,(q,end) in tracks.items():
        reach=max(11.,float(q[:,5].max())+6.)
        ij,p=footprint(s,q,reach+1.)
        near=Route(q).tree.query(p)[0]<reach
        d,_,w,_=Route(q).project(p[near])
        radius=d if old=='t_torre' else np.maximum(0.,d-w)+2.7
        x,z=ij[near].T
        grid=(x%2==0)&(z%2==0)
        u,v=x[grid]//2,z[grid]//2
        amount=smooth(4.4,2.6,radius[grid])
        drive[v,u,1]=np.maximum(drive[v,u,1],np.rint(255*amount))
        for k in [0,3]:drive[v,u,k]=np.rint(drive[v,u,k]*(1-amount))
        for i,j in np.unique(ij[near]//64,axis=0):
            select=(x//64==i)&(z//64==j)&(radius<8)
            if not select.any():continue
            rawbits=levels[0][16*j:16*j+16,16*i:16*i+16]
            hi=(rawbits&255).astype(float)
            lo=((rawbits>>8)&255).astype(float)
            assert np.all(hi>=lo)
            code=(rawbits[:,:,None]>>(16+3*np.arange(16,dtype=np.uint64)))&7
            f=np.array([0,7,1,2,3,4,5,6])[code]/7.
            orig=hi[:,:,None]*(1-f)+lo[:,:,None]*f
            values=orig.reshape(16,16,4,4).transpose(0,2,1,3).reshape(64,64)/255.
            idx=(z[select]%64,x[select]%64)
            change=np.zeros_like(values,dtype=bool)
            change[idx]=values[idx]<1-radius[select]/8
            values[idx]=np.maximum(values[idx],1-radius[select]/8)
            for m,data in enumerate(single_chain(values.astype('f4'),5)):
                n=16>>m
                update=change.reshape(n,64//n,n,64//n).any(axis=(1,3))
                dst=levels[m][j*n:(j+1)*n,i*n:(i+1)*n]
                dst[update]=np.frombuffer(data,dtype='<u8').reshape(n,n)[update]
    drive.flush()
    for tex in levels:tex.flush()

def rooted_in_road(lines,rows,models):
    """Filter real plant footprints against the final banked road network.
    Vines follow parcel rows and can cross a road even when the 4 m crop
    mask is correct. Preserve the fields above a tunnel or below a deck."""
    q=np.vstack(lines)
    tree=cKDTree(q[:,:3])
    # The two-metre sample interval is short but its round caps leave
    # scallops at the verge. Test both segments abutting the nearest point.
    ends=np.cumsum([len(line) for line in lines])
    left=np.maximum(np.arange(len(q))-1,0)
    right=np.minimum(np.arange(len(q))+1,len(q)-1)
    left[ends[:-1]]+=1
    right[ends[:-1]-1]-=1
    radius=np.array([m['radius']*m['scale'] for m in models])
    found=np.zeros(len(rows),bool)
    for start in range(0,len(rows),131072):
        part=rows[start:start+131072]
        d,k=tree.query(part['p'],distance_upper_bound=q[:,5].max()+4.)
        take=np.flatnonzero(np.isfinite(d))
        if not len(take):continue
        w=part['w'][take]
        spread=radius[w&63]*(((w>>14)&255)/255.*1.7+.3)
        k=k[take]
        p=part['p'][take].astype(float)
        a=q[k]
        delta=p[:,[0,2]]-a[:,[0,2]]
        for adj in [left[k],right[k]]:
            step=q[adj]-a
            axis=step[:,[0,2]]
            t=np.clip((delta*axis).sum(1)/np.maximum((axis*axis).sum(1),1.e-9),0.,1.)
            row=a+t[:,None]*step
            offset=delta-axis*t[:,None]
            u=(offset*side(row[:,3:5])).sum(1)
            rise=p[:,1]-row[:,1]+u*row[:,7]
            touch=np.linalg.norm(offset,axis=1)<row[:,5]+.4+np.minimum(1.35,spread*.72)
            found[start+take]|=touch&(abs(rise)<1.55)
    return found

def forests(s,out,raw,tracks,plants=None,finished=None):
    import json
    before=Survey(s.src)
    data=json.loads((raw/'woods.json').read_bytes())
    models=json.loads(((plants or raw)/'plants.json').read_bytes())['models']
    radius=np.array([m['radius']*m['scale'] for m in models])
    p=Pack(out,'woods')
    p.db['cell']=data['cell']
    for name in ['trees','shrubs','rocks']:
        src=data[name]
        rows=np.memmap(raw/'woods.bin',mode='r',offset=src['data'][0],shape=(src['count'],),
                       dtype=[('p','<f4',3),('w','<u4')])
        keep=np.ones(len(rows),bool)
        adjusted=[]
        layby=s.lines['d8e'][69:91].copy()
        layby[:,5]+=bay_width(np.arange(69,91))
        for q,end in [*tracks.values()]+([(layby,0)] if 'vrh' in tracks else []):
            road=Route(q)
            x,z=rows['p'][:,0],rows['p'][:,2]
            a,b=road.pos.min(0)-64.
            c,d=road.pos.max(0)+64.
            idx=np.flatnonzero((x>a)&(x<c)&(z>b)&(z<d))
            pos=rows['p'][idx][:,[0,2]].astype(float)
            dist,_,hw,_=road.project(pos)
            bits=rows['w'][idx]
            size=radius[bits&63]*(((bits>>14)&255)/255*1.7+.3)
            clearance={'trees':.48,'shrubs':.74,'rocks':1.08}[name]
            keep[idx]&=dist>hw+1.35+size*clearance
            # Re-seat on changed terrain, retaining the model's original sink.
            delta=terrain(s,pos)-terrain(before,pos)
            disturbed=abs(delta)>.01
            if name=='rocks':keep[idx]&=~(disturbed&(abs(delta)>size+.6))
            affected=disturbed&keep[idx]
            adjusted.append((idx[affected],delta[affected]))
        rows=np.asarray(rows)[keep]
        order=np.cumsum(keep)-1
        for ix,dy in adjusted:
            live=keep[ix]
            rows['p'][order[ix[live]],1]+=dy[live]
        if finished is not None and name=='shrubs':
            mask=rooted_in_road(finished,rows,models)
            print('Shrubs reaching road or shoulder',mask.sum(),flush=True)
            rows=rows[~mask]
        # The original cell order and horizontal positions are unchanged.
        cell=((rows['p'][:,2]-s.origin[1])//128).astype(int)*160+((rows['p'][:,0]-s.origin[0])//128).astype(int)
        start=np.searchsorted(cell,np.arange(160*128+1))
        full=np.where(np.diff(start)>0)[0]
        span=np.zeros((160*128,2),'<f4')
        span[full,0]=np.minimum.reduceat(rows['p'][:,1],start[full])
        span[full,1]=np.maximum.reduceat(rows['p'][:,1],start[full])
        p.db[name]=dict(count=len(rows),data=p.put(rows),start=p.put(start.astype('<u4')),span=p.put(span))
        print(name,'cleared',np.count_nonzero(~keep),'moved',sum(len(x) for x,y in adjusted))
    p.close()

def trim_blocks(m,route):
    # Identify the packed batches by position and size, independently of
    # preceding buildings. Abort if the upstream building kit has changed.
    def chunk(x,y,z,count):
        match=[i for i,c in enumerate(m.chunks) if c['count']==count and
               np.linalg.norm(np.array(c['centre'])-[x,y,z])<1.]
        if len(match)!=1:raise ValueError('Re-survey church square before trimming')
        return match[0]
    # The middle block on the north side remains, including its close LOD.
    for count,start,stop in [(2199,354,567),(7908,1364,1950)]:
        j=chunk(-7792.25,233.8,-6414.3,count)
        c=m.chunks[j]
        c['first']+=3*start
        c['count']=3*(stop-start)
        _,p=m.part(j)
        pos=p[m.indices[c['first']:c['first']+c['count']]]
        assert pos[:,2].min()>-6410
    # Remove the redundant facade lights from the night batch too.
    m.indices=m.indices.copy()
    m.i[0]=m.indices
    j=chunk(-7789.,233.8,-6413.35,480)
    c=m.chunks[j]
    _,p=m.part(j)
    i=m.indices[c['first']:c['first']+c['count']].reshape(-1,3)
    keep=i[p[i,2].mean(1)>-6416]
    i[:len(keep)]=keep
    c['count']=3*len(keep)
    # Roll down the existing six longitudinal kerb strips at the T.
    j=chunk(-7777.2,217.5,-6458.8,2046)
    v,p=m.part(j)
    assert np.all(v['c'][:,3]==30)
    gap,_,hw,_=route.project(p[:,[0,2]])
    sink=np.maximum(p[:,1]-terrain(m.s,p[:,[0,2]])+.07,0.)*smooth(hw+2.1,hw+.75,gap)
    y=v['p'][:,1].astype(float)-np.rint(sink*32767/m.frames[j,3])
    assert np.max(abs(y))<32767
    v['p'][:,1]=y

def sanctuary(m):
    from kit import Site, DRY, BLOCK, IRON
    # Reuse the removed houses' fixed IDs for foundations and church steps.
    # Breakable props keep their indices and their original material.
    original=m.s.boxes
    def box(x,z):
        i=np.argmin(np.linalg.norm(original[:,[0,2]]-[-7776+x,-6416+z],axis=1))
        assert np.linalg.norm(original[i,[0,2]]-[-7776+x,-6416+z])<.05
        return i
    a,b,c=[box(*xz) for xz in [(-13.19,-7.28),(-8.67,-7.01),(-20.35,4.71)]]
    weak=m.s.view('sites',m.s.sites['weak'],'<u4').reshape(-1,2)
    assert not np.isin(weak[:,0],[a,b,c]).any()
    for is_church,index,fixed in [(False,box(-8.77,-24.38),b),(True,box(-13.99,-8.30),a)]:
        x,y,z,w,h,d,yaw=original[index].astype(float)
        if is_church:
            candidates=[j for j,o in enumerate(m.chunks) if o['count']==438 and
                        np.linalg.norm(np.array(o['centre'])[[0,2]]-[x,z])<.4]
            assert len(candidates)==1
            j=candidates[0]
            m.f[j]=m.f[j].copy()
            m.f[j][1]-=1.85
            m.chunks[j]['centre'][1]-=1.85
            m.revised[index,1]-=1.85
            y-=1.85
        top=y-h+(.35 if is_church else .16)
        foot=214.
        base=Site(x,top,z,yaw,reach=3200.)
        stone=(.94,.92,.88)
        base.box(0.,(foot-top)/2,0.,w+.07,(top-foot)/2,d+.07,DRY,stone)
        base.box(0.,-.11,0.,w+.15,.11,d+.15,BLOCK,(1.14,1.11,1.04))
        m.revised[fixed]=[x,(foot+top)/2,z,w+.08,(top-foot)/2,d+.08,yaw]
        for sx in [-1,1]:
            for offset in np.linspace(-d+.4,d-.4,4 if is_church else 2):
                base.box(sx*(w+.06),-3.65,offset,.22,3.37,.27,BLOCK,stone)
                base.box(sx*(w+.06),-.32,offset,.27,.095,.32,BLOCK)
        if is_church:
            # Treads are external to the carriageway, between the portal and
            # the original, higher street. The full stair is backed by stone.
            for k in range(12):
                rise=.73-.17*k
                base.box(0.,rise-1.2,d+.25+.305*k,1.58,1.2,.164,BLOCK,(1.14,1.09,1.))
            for sign in [-1,1]:
                for k in [0,5,11]:
                    base.box(sign*1.5,1.1-.17*k,d+.25+.305*k,.038,.46,.038,IRON,(.34,.33,.31))
                base.tube([[sign*1.5,1.56,d+.25],[sign*1.5,-.31,d+3.605]],.044,IRON,8,(.3,.3,.32))
            p=base.out([0.,-.6,d+1.94])+base.o
            m.revised[c]=[*p,1.58,1.29,1.86,yaw]
        m.add(base)

def square(m):
    from kit import Site, BLOCK, IRON, PLANK, LAMP
    s=m.s
    # The waypoints of the demolished houses would otherwise put sitting
    # people in the traffic lane, including after unloading and revisiting.
    m.spots=s.view('sites',s.sites['spots'],'<f4').reshape(-1,5).copy()
    ref=np.array([-7776.,-6416.])
    def move(x,z,to,face,kind):
        i=np.argmin(np.linalg.norm(m.spots[:,[1,3]]-ref-[x,z],axis=1))
        assert np.linalg.norm(m.spots[i,[1,3]]-ref-[x,z])<.05
        m.spots[i]=[kind,*to,face]
    centre=ref+[-7.78,-3.87]
    street=Site(centre[0],terrain(s,centre),centre[1],.4,reach=260.)
    face=.4-np.pi*.5
    def at(x,z):
        p=street.o+street.out([x,0.,z])
        p[1]=terrain(s,p[[0,2]])
        return p
    move(-11.16,-13.74,at(-3.45,0.),face,0)
    move(-26.62,5.79,at(1.95,.1),face,0)
    move(-25.75,4.12,at(-2.14,-.63),face,8)
    move(-25.90,3.68,at(-.36,.02),face,3)
    move(-25.78,4.39,at(.36,.02),face,3)
    # Slatted bench with a forged underframe, against the flank of the church.
    for sign in (-1,1):
        street.box(.63*sign,.07,0.,.08,.34,.19,BLOCK)
        street.box(.63*sign,.64,-.20,.03,.31,.03,IRON,(.27,.24,.2))
    for k in range(4):
        street.box(0.,.434,-.145+k*.108,.91,.028,.047,PLANK,(.83,.61,.38))
    for k in range(3):
        street.box(0.,.64+k*.126,-.16,.91,.053,.024,PLANK,(.83,.61,.38))
    m.fixed_walls.append([*list(street.o+[0.,.38,0.]),.89,.44,.20,.4])
    for x in [-6.45,1.35]:
        # Brackets anchored in the stone. Glass sits inside the iron frame.
        ink=(.25,.24,.22)
        street.box(x,2.83,-.98,.105,.27,.065,IRON,ink)
        street.box(x,3.02,-.69,.038,.036,.30,IRON,ink)
        street.box(x,2.90,-.43,.032,.16,.032,IRON,ink)
        street.box(x,2.50,-.43,.135,.205,.135,LAMP,(1.32,1.01,.67))
        for y in [2.27,2.72]:
            street.box(x,y,-.43,.19,.031,.19,IRON,ink)
        for dx in [-.14,.14]:
            for dz in [-.14,.14]:
                street.box(x+dx,2.50,-.43+dz,.013,.225,.013,IRON,ink)
    m.add(street)

def parapet(m,q,start,stop,sign,town=False):
    # Each stone course shares the endpoint of the next, including its slope.
    # The profile follows the outer shoulder through the increasing bend width.
    from kit import Site, BLOCK, DRY, IRON, PAINT
    site=Site(0,0,0,reach=1350.)
    r=q[start//2:stop//2+1]
    right=side(r[:,3:5])
    u=sign*(r[:,5]+(.91 if town else 1.16))
    xz=r[:,[0,2]]+u[:,None]*right
    y=terrain(m.s,xz)
    edge=np.c_[xz[:,0],y,xz[:,1]]
    across=np.c_[right[:,0],np.zeros(len(r)),right[:,1]]
    up=np.array([0.,1.,0.])
    crown=.77 if town else .60
    def course(a,b,low,high,thick,mat,tint,ends):
        corners=[edge[k]+up*h+across[k]*v for k in (a,b)
                 for h,v in [(low,-thick),(high,-thick),(high,thick),(low,thick)]]
        for i in range(4):
            j=(i+1)%4
            site.quad(corners[i],corners[j],corners[j+4],corners[i+4],mat,tint)
        if ends or a==0:site.quad(*corners[3::-1],mat,tint)
        if ends or b==len(edge)-1:site.quad(*corners[4:],mat,tint)
    for i in range(len(edge)-1):
        course(i,i+1,-1.,crown,.205,DRY,(.96,.92,.84),False)
        tone=.98+.065*np.sin(17*i)
        course(i,i+1,crown,crown+.115,.244,BLOCK,(tone*1.15,tone*1.1,tone),True)
        a,b=edge[i:i+2]
        x,_,z=(a+b)*.5
        length=np.linalg.norm((b-a)[[0,2]])
        angle=np.arctan2(a[2]-b[2],b[0]-a[0])
        top=max(a[1],b[1])+crown+.115
        bottom=min(a[1],b[1])-1.
        m.fixed_walls.append([x,(top+bottom)/2,z,.5*length+.04,(top-bottom)/2,.23,angle])
    for i in (0,len(edge)-1):
        x,y,z=edge[i]
        angle=np.arctan2(-r[i,4],r[i,3])
        site.box(x,y+.12,z,.265,.88,.27,BLOCK,(.93,.91,.84),turn=angle)
        site.box(x,y+1.05,z,.30,.065,.30,BLOCK,(1.12,1.1,1.04),turn=angle)
        if not town:
            site.box(x,y+.77,z,.27,.144,.275,IRON,(.23,.24,.25),turn=angle)
            site.box(x,y+.77,z,.276,.073,.11,PAINT,(1.52,.36,.07),turn=angle)
    m.add(site)

def makarska(m):
    # Replace just the affected length of the old wall, including its cap.
    # Keep the original object IDs for the first piece of each 6 m panel.
    q=m.s.lines['d8e']
    road=Route(q[:127])
    def nearby(x,z,count):
        candidates=[j for j,o in enumerate(m.chunks) if o['count']==count and
                    np.linalg.norm(np.array(o['centre'])[[0,2]]-[x,z])<.5]
        assert len(candidates)==1
        return candidates[0]
    j=nearby(5695.5,4004.88,984)
    _,p=m.part(j)
    c=m.chunks[j]
    i=m.indices[c['first']:c['first']+c['count']].reshape(-1,3)
    k=road.project(p[:,[0,2]])[-1]
    station=k[i].mean(1)
    inside=(station>69.)&(station<90.)
    assert inside.sum()==21*8
    i[:sum(~inside)]=i[~inside]
    c['count']=3*int(sum(~inside))
    # Ease the continuous bevel down through the mouth of the lay-by.
    j=nearby(5698.36,4013.42,3759)
    v,p=m.part(j)
    k=road.project(p[:,[0,2]])[-1]
    grade=terrain(m.s,p[:,[0,2]])
    lower=np.maximum(p[:,1]-grade+.055,0.)*smooth(69.,72.,k)*smooth(90.,87.,k)
    y=v['p'][:,1].astype(float)-np.rint(lower*32767/m.frames[j,3])
    assert np.max(abs(y))<32767
    v['p'][:,1]=y
    stretch=q[69:91].copy()
    stretch[:,5]+=.34+bay_width(np.arange(69,91))
    orig=stretch[:,[0,2]]+side(stretch[:,3:5])*(q[69:91,5,None]+1.25)
    ids=cKDTree(m.s.boxes[:,[0,2]]).query(orig[1::3])
    assert max(ids[0])<.02
    start=len(m.fixed_walls)
    parapet(m,stretch,0,42,1,True)
    for i,row in enumerate(m.fixed_walls[start:]):
        if i%3==1:m.revised[ids[1][i//3]]=row
        else:m.extra_walls.append(row)
    del m.fixed_walls[start:]

def streets(s,out,tracks):
    m=Masonry(s)
    m.revised=s.boxes.copy()
    m.extra_walls=[]
    m.fixed_walls=[]
    q,_=tracks['vrh']
    trim_blocks(m,Route(q))
    sanctuary(m)
    square(m)
    makarska(m)
    parapet(m,q,20,62,-1,True)
    q,_=tracks['t_torre']
    for a,b,sign in [(142,190,1),(256,294,1),(570,608,-1),(642,688,-1),
                     (750,804,-1),(810,854,-1),(928,970,1),(1364,1394,1),
                     (1860,1900,-1),(1934,1974,-1),(2022,2052,1)]:
        parapet(m,q,a,b,sign)
    m.save(out)

def validate(original,out):
    """Check the actual packed float and quantised triangle data, after writing."""
    from paved_crossings import strip
    s=Survey(out)
    if not np.array_equal(original.mark,s.mark[:len(original.mark)]):
        raise ValueError('Original road stations changed')
    print('Unchanged original road stations',len(original.mark))
    grid=s.view('roads',s.net['cells'],'<u4')
    segments=s.view('roads',s.net['segments'],'<f4').reshape(-1,12)
    def section(name,stations):
        p,y=strip(s,name,stations,np.linspace(-.9,.9,11))
        return p,terrain(s,p)-y
    for parent,name,_,_ in ROUTES:
        q=s.lines[name]
        for end,(other,k) in enumerate(s.ways[name]['joins']):
            delta=np.max(abs(s.lines[other][k,:3]-q[-end,:3]))
            print('Join',name,other,k,'coordinate error',delta)
            if delta>.001 or other!=parent:
                raise ValueError('Open connection on '+name)
        road_id=list(s.ways).index(name)
        mid=(q[:-1,[0,2]]+q[1:,[0,2]])*.5
        for k,(x,z) in enumerate(np.floor((mid-s.origin)/s.net['cell']).astype(int)):
            cell=int(grid[z*s.net['cw']+x])
            start=(cell>>8)&0x7fffff
            block=segments[start:start+(cell&255)]
            key=(block[:,9].astype(int)>>6)&127
            if not np.any((key==road_id)&(block[:,8]==2*k)):
                raise ValueError(f'Undrawn section on {name} at {k*2} m')
        p,err=section(name,np.arange(0,len(q)-1,.1))
        print(name,'length',2*(len(q)-1),'min radius',round(1/max(abs(q[:,6])),2),
              'max grade %',round(max(abs(np.diff(q[:,1])))*50,2),
              'samples',err.size,'min/max',np.round([err.min(),err.max()],5))
        if not np.all(abs(err)<.10):raise ValueError('Wheel strip outside tolerance on '+name)
        r=s.lines[parent]
        p,err=section(parent,np.arange(.1,len(r)-1,.1))
        prev=terrain(original,p)
        diff=terrain(s,p)-prev
        changed=abs(diff).max(1)>.005
        if changed.any():
            print(parent,'modified cross sections',int(sum(changed)),'previous max / now',
                  np.round([abs((err-diff)[changed]).max(),abs(err[changed]).max()],5))
            if not np.all(abs(err[changed])<.06):
                raise ValueError('Recheck the verge below '+name)
    p,_=section('d8e',np.arange(60.,101.,.1))
    delta=np.max(abs(terrain(s,p)-terrain(original,p)))
    print('Makarska D8 wheel strip samples',p.shape[0]*p.shape[1],'max height change',delta)
    if delta>.005:raise ValueError('D8 lane changed at the turnout')
    p=np.array([5691.155294,4016.513229])
    print('Height at F1 #46 before/after',terrain(original,p),terrain(s,p))

def finish(src,out,raw):
    if out.resolve() in (src.resolve(),raw.resolve()):raise ValueError('Use separate staging directory')
    s=Survey(src)
    if 'pod_kulom' in s.ways or not s.sites.get('streetDetail'):
        raise ValueError('Input must be the original finished survey')
    tracks={n:profile(s,n) for n,*rest in ROUTES}
    roads(s,out,tracks)
    ground(s,out,tracks)
    road_masks(s,out,raw,tracks)
    forests(s,out,raw,tracks)
    streets(s,out,tracks)
    validate(Survey(src),out)

if __name__=='__main__':
    src,out=map(Path,sys.argv[1:3])
    finish(src,out,Path(sys.argv[3]) if len(sys.argv)>3 else src)

