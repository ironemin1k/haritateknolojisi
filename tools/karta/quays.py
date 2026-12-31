"""Finish the street kit after packing. No changes to the buildings' footprints,
collision volumes or traffic. The sign atlas is the source
of truth for each shop, including doors split across chunk boundaries.
"""
from collections import Counter
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import unit
from kit import Site, SHOP, PLATE, GLASS, PAINT, RAIL, PLANK, IRON, BLOCK, CLOTH, CONCRETE

FAN=34
# Indices in dom.TRADES, not translated display text.
FLOWERS=9
GROCERY=(4,21)
FRUIT=[(1.5,.3,.15),(1.5,1.1,.2),(.4,1.,.25),(1.4,.65,.15)]
UP=np.array([0.,1.,0.])
def rgb(c):
    return np.rint(np.asarray(c)*127.5).astype(np.uint8)

def faces(m,j):
    v,p=m.part(j)
    k=len(p)//4*4
    f=m.frames[j]
    return (v['c'][:k].reshape(-1,4,4),p[:k].reshape(-1,4,3),
            f[4:6]+v['uv'][:k].reshape(-1,4,2).astype(float)*(f[6]/32767.))

def signs(m,awnings):
    result=[]
    for j,c in enumerate(m.chunks[:len(m.frames)]):
        if not c['count'] or c['reach']!=5200.:continue
        col,p,t=faces(m,j)
        awnings.extend(p[(col[:,0,3]==CLOTH)&(abs(t[:,0,1]-.9)<.01)].copy())
        for k in np.flatnonzero(col[:,0,3]==PLATE):
            u,v=t[k].mean(0)
            trade=int(u*2)+2*int(v*16)
            if not 0<=trade<22:continue
            r=unit(p[k,1]-p[k,0])
            result.append((p[k].mean(0),r,np.cross(r,UP),trade))
    return result

def match(signs,tree,at):
    for i in tree.query_ball_point(at,9.5):
        o,x,z,k=signs[i]
        yield at-o,x,z,k

def tag_glass(m,j,col,p,t,signs,tree,counts):
    # A constant per pane avoids a room changing halfway across the opening.
    room=(col[:,0,3]==GLASS)&(col[:,0,1]==64)
    ids=np.flatnonzero(room)
    if len(ids):
        centers=p[ids].mean(axis=1)
        seed=np.rint(centers*12).astype(np.int64)@[3917,1709,269]
        col[ids,:,1]=52+(seed[:,None]%24)
        counts['stable rooms']+=len(ids)
    for i in np.flatnonzero((col[:,0,3]==SHOP)&(col[:,0,0]==121)):
        q=p[i]
        across=unit(q[1]-q[0])
        # Only the sign in this wall, immediately above the opening. Door
        # glazing sits 6cm farther into the wall than the display window.
        door=t[i,:,0].min()<.05
        depth=.38 if door else .32
        top=.2
        candidates=[]
        for d,x,z,k in match(signs,tree,q[2:4].mean(0)):
            if across@x<.995 or abs(d@z+depth)>.05 or not -.55<d[1]<-top:continue
            candidates.append((abs(d@x),k))
        if not candidates:
            counts['generic panes']+=1
            continue
        trade=min(candidates)[1]
        width=np.linalg.norm(q[1]-q[0])
        # Store the width in 4 cm units, and keep the original per-pane seed.
        # Green 64..85 means display, 96..117 means door. Unmarked glass
        # (e.g. a car dealership) still uses its original material.
        col[i,:,0]=np.clip(round(width*25),1,255)
        col[i,:,1]=64+trade+32*int(door)
        fr=m.frames[j]
        v=m.vertices[m.chunks[j]['base']+i*4:m.chunks[j]['base']+i*4+4]
        v['uv'][:,0]=np.rint((t[i,:,0]-min(t[i,:,0])-fr[4])*32767./fr[6]).clip(-32767,32767)
        counts['shop doors' if door else 'shop windows']+=1
        counts['trade '+str(trade)]+=1

def rails(mesh,col,p,counts):
    # Each side has two faces with opposite winding. Use one to locate the
    # square handrail and end stiles. Preserve the existing far silhouette.
    ids=np.flatnonzero(col[:,0,3]==RAIL)
    if len(ids)<2:return
    ids=ids[:-1][(np.diff(ids)==1)&(np.linalg.norm(p[ids[:-1],0]-p[ids[1:],1],axis=1)<.01)]
    if not len(ids):return
    ids=ids[abs(p[ids,3,1]-p[ids,0,1]-.98)<.012]
    if not len(ids):return
    # Four open-sided strips per handrail, batched in a single detail mesh.
    a=p[ids,0]-mesh.o
    b=p[ids,1]-mesh.o
    across=unit(b-a)
    normal=np.cross(across,UP)
    tint=col[ids,0,:3].astype(float)/127.5
    def bars(start,end,x,y):
        runs=np.stack([x+y,y-x,-x-y,x-y],axis=1)
        quads=np.stack([start[:,None,:]+runs,start[:,None,:]+np.roll(runs,-1,axis=1),
                        end[:,None,:]+np.roll(runs,-1,axis=1),end[:,None,:]+runs],axis=2)
        norms=unit(np.cross(quads[:,:,1]-quads[:,:,0],quads[:,:,3]-quads[:,:,0]))
        index=np.arange(len(start)*4)[:,None]*4+[0,1,2,0,2,3]
        uv=np.tile([[0.,0.],[.04,0.],[.04,1.],[0.,1.]],(len(start)*4,1))
        mesh.add(quads.reshape(-1,3),np.repeat(norms.reshape(-1,3),4,axis=0),
                 uv,index,PAINT,np.repeat(tint,16,axis=0))
    bars(a+UP*.98,b+UP*.98,UP*.021,normal*.029)
    # Only the front gets posts. The returns terminate in a wall.
    front=np.linalg.norm(b-a,axis=1)>1.24
    if front.any():
        tint=np.tile(tint[front],(2,1))
        post=np.concatenate((a[front],b[front]))
        bars(post,post+UP*.974,np.tile(normal[front],(2,1))*.021,np.tile(across[front],(2,1))*.021)
    counts['rail sections']+=len(ids)

def trays(mesh,col,p,signs,tree,counts):
    # The original boxes already have six independent faces. Recess their
    # tops and keep their sides as dividers below the goods.
    palette=rgb(FRUIT)
    is_fruit=(col[:,0,3]==PAINT)&np.any(np.all(col[:,0,None,:3]==palette,axis=2),axis=1)
    starts=np.flatnonzero(is_fruit&~np.roll(is_fruit,1))
    if is_fruit[0] and 0 not in starts:starts=np.r_[0,starts]
    for start in starts:
        k=start
        while k+6<=len(p) and np.all(is_fruit[k:k+6]):
            q=p[k:k+6].reshape(-1,3)
            # Dom.box emits x, X, y, Y, z, Z. Verify dimensions too in case
            # a new piece of furniture uses the same paint.
            u=p[k,1]-p[k,0]
            if abs(np.linalg.norm(u)-.45)>.012:
                k+=1
                continue
            at=q.mean(axis=0)
            candidates=[(np.linalg.norm(d),trade,x,z) for d,x,z,trade in match(signs,tree,at)
                        if trade in (4,9,12,21) and abs(u@z)>.44 and .1<d@z<1.16 and -3.6<d[1]<-.7]
            if not candidates:
                k+=6
                continue
            _,trade,x,z=min(candidates,key=lambda a:a[0])
            top=q[:,1].max()
            height=top-q[:,1].min()
            if not .04<height<.16:
                k+=6
                continue
            # Shallow timber tray with a recessed bed, never a bright cube.
            col[k:k+6,:,:3]=rgb((.33,.22,.115))
            col[k:k+6,:,3]=PLANK
            point=at-mesh.o+UP*(height/2.)
            seed=int(abs(at@[1231,943,1597])*100)%1000000
            g=np.random.default_rng(seed)
            angle=-np.arctan2(x[2],x[0])
            mesh.box(*(point+z*.22),.094,.018,.009,PLANK,(1.22,.93,.64),turn=angle)
            if trade==FLOWERS:
                # Clusters of cut flowers in the trough, with leaves between.
                petal=[(1.65,.14,.26),(1.45,.55,.15),(1.52,1.28,.75),(.76,.22,.84),(1.6,.52,.68)][seed%5]
                for j in range(4):
                    h=g.uniform(.1,.25)
                    c=point+z*(j*.105-.155)+x*g.uniform(-.034,.034)
                    mesh.box(*(c+UP*h*.5),.013,h*.5,.012,PAINT,(.15,.36,.092),turn=angle)
                    tuft(mesh,c+UP*h*.47,.077,.082,(.12,.38,.095),g)
                    bouquet(mesh,c+UP*h,x,z,petal,g)
                counts['flowers']+=1
            elif trade==12:
                for i in range(3):
                    size=g.uniform(.07,.14)
                    c=point+z*(i*.142-.14)
                    tuft(mesh,c+UP*size*.6,.065,size*.78,(.18,.56,.77) if i%2 else (1.,.35,.18),g)
                counts['pottery']+=1
            else:
                tint=FRUIT[seed%4]
                for i in range(8):
                    c=point+x*((i%2-.5)*.087)+z*(i//2*.108-.16)+UP*.036
                    tuft(mesh,c,.046,.044,tint,g)
                counts['produce']+=1
            k+=6

def bouquet(mesh,at,x,z,dye,g):
    # A spray of individual heads above the leaves. Tilt the outside blooms
    # towards the street and stagger their height, including the yellow discs.
    a=np.arange(5)*(2*np.pi/5)+g.uniform(0,6.)
    outward=np.cos(a)[:,None]*x+np.sin(a)[:,None]*z
    centers=at+outward*g.uniform(.025,.051,(5,1))+g.uniform(-.042,.05,(5,1))*UP
    axis=unit(UP*.69+z*.59+outward*.58)
    u=unit(np.cross(axis,x))
    v=np.cross(axis,u)
    phase=np.arange(12)*np.pi/6.+g.uniform(0,1.)
    angles=np.cos(phase)[None,:,None]*u[:,None,:]+np.sin(phase)[None,:,None]*v[:,None,:]
    rim=np.tile([.041,.024],6)[None,:,None]*angles
    pos=np.concatenate([np.zeros_like(axis[:,None,:]),angles*.010,rim+axis[:,None,:]*.016],axis=1)
    colors=np.ones_like(pos)*np.array(dye)
    colors[:,0:13]=[1.75,1.22,.15]
    colors[:,13:]*=g.uniform(.77,1.13,(5,1,1))
    i=np.arange(12)+1;j=i%12+1
    tri=np.column_stack([i*0,i,j,i,i+12,j,j,i+12,j+12]).ravel()
    mesh.add((centers[:,None]+pos).reshape(-1,3),np.repeat(axis,25,axis=0),
             pos[:,:,[0,2]].reshape(-1,2),np.arange(5)[:,None]*25+tri,PAINT,colors.reshape(-1,3))

def tuft(mesh,at,r,h,tint,rng):
    ang=np.arange(6)*np.pi/3.+rng.uniform(0,1.)
    ring=np.column_stack((np.cos(ang),np.zeros(6),np.sin(ang)))
    n=np.vstack([-UP,ring-UP*.38,ring*.78+UP*.6,UP])
    i=np.arange(6)+1;j=i%6+1
    tri=np.column_stack((i,j,i*0,i,i+6,j,j,i+6,j+6,j+6,i+6,i*0+13))
    mesh.add(at+n*[r,h,r],unit(n),n[:,[0,2]]*.5+.5,tri,PAINT,
             np.asarray(tint)*rng.uniform(.82,1.1)*(1.+.22*n[:,1:2]))

def repack(m,j,ids,points):
    f=m.frames[j]
    c=m.chunks[j]
    ix=c['base']+ids[:,None]*4+np.arange(4)
    value=np.rint((points-f[:3])*32767/f[3])
    assert abs(value).max()<=32767
    m.vertices['p'][ix]=value
    c['radius']=max(c['radius'],float(np.linalg.norm(points-c['centre'],axis=2).max()+.08))

def mount(m,j,col,p,t,counts):
    # Move the entire framed shop sign onto the projecting slab if the
    # ground-floor fascia and a first-floor balcony occupy the same space.
    for i in np.flatnonzero(col[:,0,3]==PLATE):
        u,v=t[i].mean(0)
        if not 0<=int(u*2)+2*int(v*16)<22:continue
        x=unit(p[i,1]-p[i,0])
        z=np.cross(x,UP)
        origin=p[i].mean(0)
        a=(p-origin)@np.stack([x,UP,z],1)
        low,high=a.min(1),a.max(1)
        width,height=high[i,:2]-low[i,:2]
        lip=np.flatnonzero(np.isin(col[:,0,3],[BLOCK,CONCRETE])&
            (abs(high[:,1]-low[:,1]-.16)<.012)&(high[:,0]-low[:,0]>2.)&
            (low[:,2]>.66)&(high[:,2]<1.78)&(high[:,2]-low[:,2]<.015)&
            (low[:,1]<height*.5+.1)&(high[:,1]>-height*.5)&
            (low[:,0]<.05)&(high[:,0]>-.05))
        if len(lip)!=1:continue
        k=lip[0]
        # Five painted faces surround the lettering in the original survey.
        frame=np.flatnonzero((col[:,0,3]==PAINT)&(abs(low[:,2]+.01)<.009)&
            (abs(high[:,2]+.01)<.009)&(abs(low[:,0]+width*.5+.03)<.009)&
            (abs(high[:,0]-width*.5-.03)<.009)&(abs(low[:,1]+height*.5+.03)<.009))
        if len(frame)!=1:continue
        ids=np.r_[frame[0]+np.arange(5),i]
        assert (col[ids[:-1],0,3]==PAINT).all()
        scale=min(1.,(high[k,0]-low[k,0]-.18)/width)
        off=.5*(low[k]+high[k])
        off[2]+=.09
        q=origin+(off+a[ids]*[scale,scale,1.])@np.stack([x,UP,z])
        repack(m,j,ids,q)
        counts['balcony signs']+=1

def fold(m,j,col,p,t,awnings,tree,counts):
    # A parasol has eight double-sided gores. Use the hub to identify
    # the set, including on terraces that kept their original furniture.
    cloth=np.flatnonzero((col[:,0,3]==CLOTH)&(abs(t[:,0,1]-20.)<.01))
    if not len(cloth):return
    assert len(cloth)%16==0
    for ids in cloth.reshape(-1,16):
        hub=p[ids[0],2]
        assert np.linalg.norm(p[ids,2]-hub,axis=1).max()<.012
        radius=np.linalg.norm((p[ids[0],0]-hub)[[0,2]])
        clearance=[]
        for i in tree.query_ball_point(hub,10.):
            q=awnings[i]
            x=unit(q[1]-q[0])
            z=unit(np.cross(x,UP))
            w=(q-hub)@np.stack([x,z],1)
            distance=np.linalg.norm(np.clip(np.zeros(2),w.min(0),w.max(0)))
            if distance<radius+.06 and abs(hub[1]-q[:,1].mean())<1.2:
                clearance.append(q[:,1].min()-.24)
        if not clearance:continue
        pole=np.flatnonzero((col[:,0,3]==PAINT)&(abs(np.ptp(p[:,:,1],axis=1)-2.45)<.02)&
            (np.linalg.norm((p.mean(1)-hub)[:,[0,2]],axis=1)<.045))
        assert len(pole)==4
        bottom=p[pole,:,1].min()
        top=min(bottom+1.94,min(clearance)-.08)
        assert top>bottom+1.1
        post=p[pole].copy()
        post[:,:,1]=bottom+(post[:,:,1]-bottom)*(top-bottom-.015)/2.45
        repack(m,j,pole,post)
        clothpoints=p[ids].copy()
        clothpoints[:,:,[0,2]]=hub[[0,2]]+(clothpoints[:,:,[0,2]]-hub[[0,2]])*(.119/radius)
        clothpoints[:,:,1]=top
        clothpoints[:,:2,1]=max(top-.84,bottom+.93)
        repack(m,j,ids,clothpoints)
        # Recalculate both sides' normals after changing the canopy angle.
        n=unit(np.cross(clothpoints[:,1]-clothpoints[:,0],clothpoints[:,2]-clothpoints[:,0]))
        xz=n[:,[0,2]]/abs(n).sum(1,keepdims=True)
        enc=np.where(n[:,1:2]<0,(1-abs(xz[:,::-1]))*np.where(xz>=0,1.,-1.),xz)
        ix=m.chunks[j]['base']+ids[:,None]*4+np.arange(4)
        m.vertices['n'][ix]=np.rint(127*enc[:,None])
        counts['folded parasols']+=1

def detail(m):
    counts=Counter()
    awnings=[]
    boards=signs(m,awnings)
    shade=cKDTree([a.mean(0) for a in awnings])
    tree=cKDTree([b[0] for b in boards])
    for j,c in enumerate(m.chunks[:len(m.frames)]):
        if not c['count'] or c['reach'] not in (340.,5200.):continue
        col,p,t=faces(m,j)
        if not len(p):continue
        mesh=Site(*c['centre'],reach=110.)
        if c['reach']==5200.:
            tag_glass(m,j,col,p,t,boards,tree,counts)
            rails(mesh,col,p,counts)
            mount(m,j,col,p,t,counts)
        else:
            fan=np.all(col[:,0]==[*rgb((.35,.36,.37)),PAINT],axis=1)
            fan&=(np.abs(np.linalg.norm(p[:,1]-p[:,0],axis=1)-.42)<.012)&(abs(p[:,3,1]-p[:,0,1]-.43)<.012)
            col[fan,:,3]=FAN
            counts['condenser grilles']+=int(fan.sum())
            trays(mesh,col,p,boards,tree,counts)
            fold(m,j,col,p,t,awnings,shade,counts)
        m.add(mesh)
    print('Street details',dict(counts))
    m.s.sites['shopDetail']=1

