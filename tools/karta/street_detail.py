"""Street frontages, kerb returns, step-free crossings, stone alleys and enamel numbers."""
import math
import numpy as np
from scipy.spatial import cKDTree
from scipy import ndimage as ndi
from survey_detail import smooth, side, unit, terrain
from kit import Site, BLOCK, PAINT, IRON, LAMP, PLASTER, WALL, DRY
KERB=30
ADDRESS=31
LANTERN=32

def streets(m):
    s=m.s
    boxes=s.boxes
    houses=boxes[(boxes[:,3]>2.25)&(boxes[:,4]>2.4)&(boxes[:,5]>2.6)&(boxes[:,3]<12)&(boxes[:,5]<12)]
    facades=cKDTree(houses[:,[0,2]])
    joins=np.array([p[[0,2]] for *_,p in s.joins()])
    nodes=cKDTree(joins)
    walks={}
    length=0.
    caps=0
    crossings=[]
    for key,r in s.ways.items():
        if r['kind'] not in (2,3,4): continue
        p=s.lines[key]
        axis=p[:,[0,2]]
        near,_=nodes.query(axis)
        enabled=(near>15.)&(abs(p[:,6])<.047)&(p[:,5]>=2.95)
        for _,a,b in r['spans']:enabled[max(a-9,0):b+10]=False
        tags=np.zeros(len(p),int)
        tangent=p[:,3:5]
        normal=side(tangent)
        for sg in (-1,1):
            probe=axis+normal*sg*(p[:,5:6]+1.1)
            hypothetical=probe+normal*sg*5.
            distance,j=facades.query(hypothetical,k=3)
            q=houses[j]
            mask=(distance<10.5)&(np.abs(q[:,:,1]-p[:,1:2])<q[:,:,4]+1.8)
            urban=ndi.binary_closing(np.any(mask,axis=1),iterations=6)&enabled
            if not np.any(urban): continue
            gy=s.height(probe)
            front=s.height(probe-normal*sg*.94)
            urban&=(abs(gy-front)<.29)&(abs(front-p[:,1])<.42)
            urban=ndi.binary_opening(urban,iterations=4)
            tags[urban]|=16 if sg<0 else 32
        both=(tags&48)==48
        for part in ndi.find_objects(ndi.label(both)[0]):
            a,b=part[0].start,part[0].stop
            if b-a<23:continue
            for middle in range(a+11,b-6,61):
                j=(middle//2)*2
                if abs(p[j,6])>.013 or abs(p[j+3,1]-p[j-3,1])>.92:continue
                tags[j:j+2]|=64
                crossings.append((key,j*2))
        for sg,flag in ((-1,16),(1,32)):
            active=(tags&flag)>0
            if not active.any(): continue
            # Ramp down smoothly at ends and zebra crossings. Outside the kerb
            # the stone paving is drawn on the terrain itself, without a second floor.
            high=smooth(0.,2.35,ndi.distance_transform_edt(active))
            stripe=np.nonzero((tags&64)!=0)[0][::2]
            for j in stripe:high*=smooth(1.,2.8,abs(np.arange(len(p))-(j+1)))
            for part in ndi.find_objects(ndi.label(active)[0]):
                a,b=part[0].start,part[0].stop
                if b-a<5: continue
                # Tags refer to whole two-metre segments. Finish at the far
                # endpoint of the last segment, not one segment short.
                b=min(b,len(p)-1)
                length+=2*(b-a)
                for start in range(a,b,30):
                    end=min(start+30,b)
                    path=np.arange(start,end+.1,.25)
                    sample=lambda arr:np.interp(path,np.arange(len(p)),arr)
                    row=np.column_stack([sample(p[:,j]) for j in (0,1,2,3,4,5)])
                    edge=unit(side(row[:,3:5]))*sg
                    centre=row[:,[0,2]]
                    clear=sample(high)*smooth(0.,1.8,np.minimum(path-a,b-path))
                    u=path*2.
                    mesh=Site(*row[0,:3],reach=335.)
                    # Low rolled kerb, with a real bevel, anchored into the verge.
                    def ribbon(offset,y):
                        xz=centre+edge*(row[:,5:6]+offset)
                        return np.column_stack([xz[:,0],terrain(s,xz)+y,xz[:,1]])-mesh.o
                    strip=[ribbon(.084,-.155),ribbon(.084,.069*clear+.008),ribbon(.108,.091*clear+.008),
                           ribbon(.304,.091*clear+.008),ribbon(.34,.062*clear+.008),ribbon(.46,.012*clear+.004),ribbon(.46,-.13)]
                    for n,(A,B) in enumerate(zip(strip,strip[1:])):
                        h=len(A)
                        xyz=np.stack([A,B],axis=1).reshape(-1,3)
                        tangent_=np.gradient((A+B)*.5,axis=0)
                        N=unit(np.cross(B-A,tangent_))*sg
                        idx=np.arange(h-1)[:,None]*2+np.array([0,1,2,2,1,3])
                        if sg<0:idx=idx[:,::-1]
                        uv=np.column_stack([np.repeat(u,2),np.tile([n*.05+.05,n*.05+.1],h)])
                        mesh.add(xyz,np.repeat(N,2,axis=0),uv,idx,KERB,(1.1,1.08,1.035) if n<4 else (.81,.82,.8))
                    # Close both low ends. A fan from the buried rear corner
                    # would invert at the bevel, so use a strip triangulation.
                    for k,sgn in [(0,-1),(-1,1)]:
                        if (k==0 and start!=a) or (k==-1 and end!=b):continue
                        q=np.array([piece[k] for piece in strip])
                        nr=unit(np.array([row[k,3],0.,row[k,4]]))*sgn
                        tri=np.array([[0,1,2],[0,2,3],[0,3,6],[3,4,6],[4,5,6]])
                        uv=np.stack([u[k]+(q[:,[0,2]]-q[0,[0,2]])@edge[k],q[:,1]-q[0,1]],axis=1)
                        mesh.add(q,nr,uv,tri,KERB,(.88,.83,.76))
                        caps+=1
                    m.add(mesh)
        if tags.any():walks[key]=tags
    print('Closed kerb ends',caps)
    print('Raised stone kerbs',length,'m, streets',len(walks),'crossings',len(crossings),crossings[:10])
    return walks

def frontages(m):
    # The small blue face beside each actual doorway is a separate enamel plate
    # in the near mesh. The numbering is stable and tied to the building, not the camera.
    lights=plates=shaded=0
    m.emitters=[]
    s=m.s
    for index,c in enumerate(m.chunks[:len(m.frames)]):
        if c['reach']!=340.:continue
        v,P=m.part(index)
        cloth=v['c']
        addr=np.flatnonzero(np.all(cloth==[20,38,79,8],axis=1))
        if not len(addr):continue
        mesh=Site(*c['centre'],reach=155.)
        for k in addr:
            if k+4>len(P) or not (np.all(cloth[k:k+4]==[20,38,79,8])):continue
            pts=P[k:k+4]
            if not (.174<np.linalg.norm(pts[1]-pts[0])<.186 and .135<pts[2,1]-pts[1,1]<.145):continue
            x=unit(pts[1]-pts[0])
            z=np.cross(x,np.array([0.,1.,0.]))
            o=pts.mean(axis=0)
            plate=1+int(abs(o[0]*.64+o[2]*.38))%97
            cloth[k:k+4,3]=ADDRESS
            cloth[k:k+4,0]=plate
            plates+=1
            if (plate*29+index)%5>1:continue
            # A short wrought bracket fixed beside the jamb, not in the path of the door.
            at=o-mesh.o+np.array([0.,.46,0.])
            yaw=-math.atan2(x[2],x[0])
            def box(y,depth,a,b,d,layer,tint):
                mesh.box(*(at+np.array([0.,y,0.])+z*depth),a,b,d,layer,tint,turn=yaw)
            iron=(.32,.32,.29)
            box(.04,.008,.055,.145,.043,IRON,iron)
            box(.175,.175,.019,.018,.19,IRON,iron)
            box(.105,.32,.019,.065,.02,IRON,iron)
            box(.027,.32,.124,.026,.114,IRON,iron)
            box(-.116,.32,.086,.12,.078,LANTERN,(1.8,1.38,.76))
            box(-.25,.32,.105,.019,.10,IRON,iron)
            for sg in (-1,1):
                for d in (.238,.402):
                    mesh.box(*(at+np.array([0.,-.114,0.])+x*sg*.086+z*d),.009,.13,.009,IRON,iron,turn=yaw)
            m.emitters.append(at+mesh.o+z*.32+[0.,-.116,0.])
            lights+=1
        m.add(mesh)
    # Local ambient occlusion at the bases of buildings. Skip highway decks and other civil structures.
    for i,c in enumerate(m.chunks[:len(m.frames)-1]):
        if c['reach']!=5200. or m.chunks[i+1]['reach']!=340.:continue
        v,p=m.part(i)
        shade=np.isin(v['c'][:,3],[PLASTER,WALL,DRY,BLOCK])
        if not shade.any():continue
        q=p[shade]
        up=q[:,1]-s.height(q[:,[0,2]])
        occ=.68+.32*smooth(-.55,1.95,up)
        v['c'][shade,:3]=np.rint(v['c'][shade,:3]*occ[:,None])
        shaded+=int((occ<.99).sum())
    print('Enamels',plates,'door lights',lights,'shaded base vertices',shaded)

