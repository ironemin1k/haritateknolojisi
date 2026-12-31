"""Restore cliff-side parapets from their own road stations.
Run after deck_detail.decks, or on a previously finished pack in a staging area.
"""
from pathlib import Path
import sys
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import Survey,Masonry,terrain,unit,side
from kit import Site,WALL,BLOCK,IRON,PAINT,METRES
UP=np.array([0.,1.,0.])

def walls(m):
    # Four ribbons, two solid end posts, and one breakable box per three spans.
    boxes=m.s.view('sites',m.s.sites['weak'],'<u4').reshape(-1,2)
    ids=boxes[boxes[:,1]==6,0]
    tree=cKDTree(m.s.boxes[ids][:,[0,2]])
    r=m.s.mark.astype(float)
    normal=side(unit(r[:,3:5]))*(r[:,5:6]+1.05)
    edges=cKDTree(np.vstack([r[:,[0,2]]-normal,r[:,[0,2]]+normal]))
    for j,c in enumerate(m.chunks[:len(m.frames)]):
        if c['reach']!=1500 or (c['count']-72)%24 or not 120<=c['count']<=1032:continue
        k=(c['count']-72)//24+1
        v,p=m.part(j)
        if len(v)!=k*8+48 or not np.all(v['c'][k*4:,3]==BLOCK):continue
        q=p[:2*k:2,[0,2]]
        outward=unit(p[2*k:4*k:2,[0,2]]-q)
        d,a=tree.query(q[1::3]+outward[1::3]*.2)
        if d.max()>.015:continue
        error,i=edges.query(q)
        assert error.max()<.06 and np.all(np.diff(i)==1)
        sg=1 if i[0]>=len(r) else -1
        path=r[i%len(r)]
        level=path[:,1]-sg*(path[:,5]+1.05)*path[:,7]
        yield j,v,p,k,level,ids[a],sg

def encode(n):
    xz=n[:,[0,2]]/np.maximum(abs(n).sum(1,keepdims=True),1e-10)
    return np.rint(127*np.where(n[:,1:2]<0,(1-abs(xz[:,::-1]))*np.where(xz>=0,1.,-1.),xz))

def fix(m):
    if not hasattr(m,'revised'):m.revised=m.s.boxes.copy()
    count=total=0
    peak=0.
    for j,v,p,k,level,boxes,sg in walls(m):
        error=level-(p[:k*2:2,1]+.7)
        total+=k
        peak=max(peak,abs(error).max())
        if abs(error).max()<.20:continue
        # Keep identical endpoints on adjacent chunks. The entire cap and
        # both fascia faces move together, including the closing piers.
        dy=np.sign(error)*np.maximum(0.,abs(error)-.06)
        strip=p[:8*k].reshape(4,k,2,3)
        strip[:,:,:,1]+=dy[None,:,None]
        p[8*k:8*k+24,1]+=dy[0]
        p[8*k+24:,1]+=dy[-1]
        m.revised[boxes,1]+=dy[1::3]
        # Remeasure texture length along the restored coping. Otherwise a
        # formerly vertical section repeats a dozen courses in two metres.
        uv=[]
        for s,band in enumerate(strip):
            a,b=band.transpose(1,0,2)
            t=np.gradient((a+b)*.5,axis=0)
            n=unit(np.cross(b-a,t))
            if (sg>0)!=(s==2):n=-n
            v['n'][s*k*2:(s+1)*k*2]=np.repeat(encode(n),2,axis=0)
            along=np.r_[0.,np.cumsum(np.linalg.norm(np.diff((a+b)*.5,axis=0),axis=1))]
            uv.append(np.column_stack([np.repeat(along,2),np.stack([along*0,np.linalg.norm(b-a,axis=1)],axis=1).ravel()])/METRES[v['c'][s*k*2,3]])
        frame=m.frames[j].astype(float)
        uv=np.vstack([*uv,frame[4:6]+v['uv'][8*k:]*frame[6]/32767.])
        frame[4:6]=(uv.min(0)+uv.max(0))*.5
        frame[6]=abs(uv-frame[4:6]).max()*1.0001
        v['uv']=np.rint((uv-frame[4:6])*32767/frame[6])
        m.f[j]=frame
        q=np.rint((p-frame[:3])*32767/frame[3])
        assert abs(q).max()<=32767
        v['p']=q
        c=m.chunks[j]
        c['radius']=max(c['radius'],float(np.linalg.norm(p-c['centre'],axis=1).max()+.08))
        count+=1
        # Return the foot into the rock, without stretching the courses on
        # the road side. Only the outer face needs a deeper foundation.
        outside=strip[1,:,1,:].copy()
        depth=outside[:,1]-terrain(m.s,outside[:,[0,2]])
        if depth.max()>.04:
            site=Site(*outside[0],reach=1000.)
            toe=outside.copy()
            toe[:,1]-=np.clip(depth+.6,.15,5.8)
            for a,b,c,d in zip(toe,toe[1:],outside[1:],outside):
                face(site,a,b,c,d,WALL,(.78,.77,.74),sg<0)
            m.add(site)
    print('Parapet stations',total,'peak departure m',round(peak,4),'corrected batches',count)

def face(site,a,b,c,d,layer,tint,reverse=False,uv=None):
    q=np.array([a,b,c,d])-site.o
    if reverse:
        q=q[::-1]
        if uv is not None:uv=uv[::-1]
    if uv is None:
        site.quad(*q,layer,tint)
    else:
        # Site.quad adds local offsets to its UV argument. These coordinates
        # are already absolute metres along the masonry.
        n=unit(np.cross(q[1]-q[0],q[3]-q[0]))
        site.add(q,n,uv,[0,1,2,0,2,3],layer,tint)

def point(xz,y):
    return np.column_stack([xz[:,0],y,xz[:,1]])

def ribbon(site,a,b,material,tint,flip=False):
    # Continuous distance coordinates, also over curved courses.
    length=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(a,axis=0),axis=1))]
    h=np.linalg.norm(b-a,axis=1)
    for i in range(len(a)-1):
        x,y=length[i:i+2]
        uv=np.array([[x,h[i]],[y,h[i+1]],[y,0],[x,0]])/METRES[material]
        face(site,a[i],a[i+1],b[i+1],b[i],material,tint,flip,uv)

def parapet(m,name,a,b,sg,offset):
    path=m.s.lines[name][a//2:b//2+1]
    r=path[:,5]+offset
    n=sg*side(unit(path[:,3:5]))
    u=point(n,np.zeros(len(n)))
    y=path[:,1]-sg*r*path[:,7]-.035
    front=point(path[:,[0,2]]+r[:,None]*n,y)
    back=front+.42*u
    site=Site(*front[0],reach=1500.)
    coping=(1.39,1.36,1.29)
    limestone=(1.02,1.,.95)
    h=.58
    toe=back.copy()
    toe[:,1]=np.minimum(y-.68,np.maximum(y-5.,terrain(m.s,back[:,[0,2]])-.5))
    ribbon(site,front-.75*UP,front+h*UP,BLOCK,limestone,sg>0)
    ribbon(site,toe,back+h*UP,WALL,limestone,sg<0)
    ribbon(site,front+h*UP,back+h*UP,BLOCK,limestone,sg>0)
    low=front-.035*u+(h-.025)*UP
    high=back+.035*u+(h-.025)*UP
    ribbon(site,low,low+.105*UP,BLOCK,coping,sg>0)
    ribbon(site,high,high+.105*UP,BLOCK,coping,sg<0)
    ribbon(site,low+.105*UP,high+.105*UP,BLOCK,coping,sg>0)
    # The collision segments follow the chords on each bend. Their indices
    # come after the survey so damage to existing objects keeps the same IDs.
    if not hasattr(m,'extra_walls'):m.extra_walls=[]
    for i in range(0,len(front)-1,2):
        k=min(i+2,len(front)-1)
        A=front[i]+.21*u[i]
        B=front[k]+.21*u[k]
        c=(A+B)*.5
        d=B-A
        yaw=-np.arctan2(d[2],d[0])
        m.extra_walls.append([c[0],c[1]+.07,c[2],np.hypot(d[0],d[2])*.5+.024,.60,.215,yaw])
    # Inset reflector plates on the traffic side, recessed below the cap.
    for i in range(2,len(front)-1,5):
        t=path[i,3:5]
        angle=-np.arctan2(t[1],t[0])
        pos=front[i]+.37*UP-site.o
        site.box(*(pos-.017*u[i]),.114,.084,.021,IRON,(.35,.36,.36),turn=angle)
        site.box(*(pos-.043*u[i]),.083,.052,.008,PAINT,(1.9,.34,.09) if sg>0 else (1.8,1.8,1.67),turn=angle)
    for i in (0,-1):
        t=path[i,3:5]
        site.box(*(front[i]+.21*u[i]+.12*UP-site.o),.155,.59,.254,BLOCK,coping,turn=-np.arctan2(t[1],t[0]))
    m.add(site)

def drain(m,name,a,b,sg,width):
    # Stone gutter from the shoulder to the inner face. No asphalt overlay.
    q=m.s.lines[name][a//2:b//2+1]
    n=sg*side(unit(q[:,3:5]))
    y=q[:,1]-sg*q[:,5]*q[:,7]
    lip=point(q[:,[0,2]]+(q[:,5]+.06)[:,None]*n,y+.032)
    heel=point(q[:,[0,2]]+(q[:,5]+width+.04)[:,None]*n,y-sg*width*q[:,7]+.045)
    site=Site(*lip[0],reach=900.)
    ribbon(site,lip,heel,BLOCK,(.84,.84,.82),sg>0)
    ribbon(site,lip-.65*UP,lip,BLOCK,(.65,.65,.64),sg>0)
    for i in (0,-1):
        face(site,lip[i]-.6*UP,heel[i]-.6*UP,heel[i],lip[i],BLOCK,(.85,.83,.79),(i==0)==(sg<0))
    m.add(site)

def canyon(m):
    # The two roads run on opposite sides of a narrow rock cut. The upper
    # guard and the lower foundation follow different horizontal curves.
    q=m.s.lines['kanjon'][2625:2636]
    path=m.s.lines['d8d']
    n=-side(unit(q[:,3:5]))
    N=point(n,np.zeros(len(q)))
    pos=q[:,[0,2]]+n*(q[:,5:6]+.19)
    near=cKDTree(path[:,[0,2]]).query(pos)[1]
    k=near+np.sum((pos-path[near][:,[0,2]])*path[near,3:5],axis=1)*.5
    idx=k.astype(int)
    r=path[idx]+(path[idx+1]-path[idx])*(k-idx)[:,None]
    top=r[:,1]+r[:,7]*(r[:,5]+.72)
    road=q[:,1]+q[:,7]*q[:,5]
    face_y=top-.04
    behind=point(r[:,[0,2]]-side(unit(r[:,3:5]))*(r[:,5:6]+.64),top)
    front=point(pos,face_y)
    bottom=point(pos,road-.44)
    assert np.all(top>road+1.) and np.all(np.diff(k)<0)
    site=Site(*front[0],reach=1500.)
    # Cut stone with common courses. Measure distance at the cornice,
    # not on the steeply descending road at its foot.
    crown=(1.25,1.21,1.15)
    wall=(.92,.90,.85)
    ribbon(site,bottom,front,WALL,wall)
    ribbon(site,front,behind,BLOCK,(.76,.75,.70),True)
    nose=front-.082*N
    ribbon(site,nose-.15*UP,nose+.04*UP,BLOCK,crown)
    ribbon(site,nose+.04*UP,front+.14*N+.04*UP,BLOCK,crown,True)
    ribbon(site,nose-.15*UP,front-.15*UP,BLOCK,(.51,.49,.45))
    foot=point(pos,road+.23)-.075*N
    ribbon(site,foot-.56*UP,foot,BLOCK,(.71,.69,.66))
    ribbon(site,foot,foot+.105*N,BLOCK,crown,True)
    # Close both returns down into the cut, also when seen from the deck.
    for i in (0,-1):
        end=behind[i].copy()
        end[1]=bottom[i,1]
        face(site,bottom[i],end,behind[i],front[i],WALL,wall,i==0)
    m.fixed_walls=[]
    for i in range(len(q)-1):
        mid=(bottom[i]+bottom[i+1])*.5
        d=bottom[i+1]-bottom[i]
        yaw=-np.arctan2(d[2],d[0])
        c=mid+.135*N[i]
        hi=max(top[i],top[i+1])
        lo=min(road[i],road[i+1])-.24
        m.fixed_walls.append([c[0],(hi+lo)*.5,c[2],np.hypot(d[0],d[2])*.5+.01,(hi-lo)*.5,.17,yaw])
        # Weep holes with a limestone lintel and a shaded opening.
        scupper=mid-site.o+1.03*UP-.046*N[i]
        site.box(*scupper,.14,.088,.046,IRON,(.16,.16,.15),turn=yaw)
        site.box(*(scupper+.124*UP),.18,.037,.057,BLOCK,(1.,.99,.95),turn=yaw)
    for i in (0,3,6,10):
        yaw=-np.arctan2(q[i,4],q[i,3])
        h=(top[i]-road[i])*.5
        base=bottom[i]-site.o-.026*N[i]
        site.box(*(base+(h+.24)*UP),.204,h+.16,.096,BLOCK,(1.,.98,.94),turn=yaw)
        site.box(*(base+(2*h+.16)*UP),.24,.09,.116,BLOCK,crown,turn=yaw)
        # Delineators face oncoming traffic; keep them within the pilaster.
        site.box(*(base+1.35*UP-.108*N[i]),.14,.113,.022,IRON,(.37,.36,.35),turn=yaw)
        site.box(*(base+1.35*UP-.137*N[i]),.096,.068,.013,PAINT,(1.65,1.6,1.48),turn=yaw)
    m.add(site)

def shores(m):
    if m.s.sites.get('shoreGuards'):raise ValueError('Parapets already installed')
    fix(m)
    # Missing course above the southern tunnel where the upper road
    # overhangs the lower one and the ground survey opens a false gap.
    parapet(m,'d8f',1560,1574,1,1.05)
    drain(m,'d8f',1548,1576,1,1.05)
    # The outside of the upper hairpin is directly above Kanjon.
    # Align the coping with the start of the bridge parapet.
    parapet(m,'d8d',7498,7528,-1,.30)
    drain(m,'d8d',7502,7528,-1,.30)
    canyon(m)
    m.s.sites['shoreGuards']=1

if __name__=='__main__':
    src,dst=map(Path,sys.argv[1:3])
    if src.resolve()==dst.resolve():raise ValueError('Use an independent staging folder')
    dst.mkdir(exist_ok=True,parents=True)
    s=Survey(src)
    if not s.sites.get('streetDetail'):raise ValueError('Use finish_world.py on raw surveys')
    m=Masonry(s)
    shores(m)
    m.save(dst)

