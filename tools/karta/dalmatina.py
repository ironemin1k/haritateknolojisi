"""Carry Dalmatina through the ridge and down to the D512. Input is the
finished, quantised country. Coordinates and stations are in metres."""
from pathlib import Path
import os, sys, shutil
if __name__=='__main__':os.environ.setdefault('NUMBA_NUM_THREADS','1')
import numpy as np
from scipy.interpolate import CubicSpline, CubicHermiteSpline
from scipy.spatial import cKDTree
from survey_detail import Survey, Masonry, terrain, side, unit, smooth
from hill_roads import Route
from store import Pack

HIGHWAY='a1b'
RECEIVER='biokovo'
JOIN=13215
FIRST=4818 # first station of the final, partial 40-interval mesh
HALF=10.75

def alignment(s):
    old=s.lines[HIGHWAY]
    target=s.lines[RECEIVER]
    end=target[JOIN]
    base=old[-1,[0,2]]
    assert len(old)==4835 and np.allclose(base,[10144.,704.])
    # Integrate a symmetric half turn with soft curvature transitions.
    run=np.arange(0.,865.,2.)
    soft=74.
    inc=np.minimum(1.,np.minimum(run[:-1]+1.,run[-1]-run[:-1]-1.)/soft)
    angle=np.r_[0.,np.cumsum(inc)]*(np.pi/inc.sum())
    heading=np.column_stack([-np.sin(angle),np.cos(angle)])
    bends=np.vstack([base,base+np.cumsum(heading[1:]+heading[:-1],axis=0)])
    bends[:,0]=base[0]+(bends[:,0]-base[0])*504./(base[0]-bends[-1,0])
    # A straight section through the portal lets the last course of asphalt
    # lie on a single aligned row of terrain triangles.
    portal=np.array([9640.,400.])
    straight=bends[-1]-np.arange(2.,305.,2.)[:,None]*[0.,1.]
    assert np.allclose(straight[-1],portal,atol=.001)
    axis=np.vstack([old[FIRST:,[0,2]],bends[1:],straight])
    last=len(axis)-1
    controls=np.vstack([portal, base+np.array([(-504,-344),(-510,-392),
        (-536,-445),(-585,-484),(-654,-504),(-738,-517),(-792,-540)]),end[[0,2]]])
    t=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(controls,axis=0),axis=1))]
    finish=-side(end[3:5])
    curve=CubicSpline(t,controls,axis=0,bc_type=((1,[0.,-1.]),(1,finish)))
    fine=np.arange(0.,t[-1],.1)
    fine=np.r_[fine,t[-1]]
    chain=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(curve(fine),axis=0),axis=1))]
    a=np.interp(np.linspace(0.,chain[-1],1+round(chain[-1]*.5)),chain,fine)
    xz=np.vstack([axis,curve(a[1:])])
    v=unit(np.gradient(xz,axis=0))
    v[:17]=old[FIRST:,3:5]
    v[last]=[0.,-1.]
    v[-1]=finish
    k=np.gradient(np.unwrap(np.arctan2(v[:,1],v[:,0])),2.)
    t=2*(np.arange(len(xz))-last)
    grade=(target[JOIN+1,1]-target[JOIN-1,1])*.25
    # The last 20 metres meet the crossfall of the receiving road.
    last_grade=grade*end[3:5]-end[7]*side(end[3:5])
    h=CubicHermiteSpline([t[16],-480.,-145.,-30.,0.,34.,148.,290.,t[-1]-32.,t[-1]],
        [old[-1,1],279.,283.,283.,283.,281.6,272.8,267.45,end[1]+.65,end[1]],
        [0.,.014,0.,0.,0.,-.068,-.067,-.014,-.035,last_grade@finish])(t)
    h[:17]=old[FIRST:,1]
    bank=-last_grade@side(finish)*smooth(t[-1]-32.,t[-1]-8.,t)
    hw=HALF-(HALF-4.05)*smooth(58.,255.,t)
    q=np.column_stack([xz[:,0],h,xz[:,1],v,hw,k,bank])
    q[:17]=old[FIRST:]
    return q,last


def network(s,out,q,last):
    from collections import defaultdict
    changes=defaultdict(list)
    pack=Pack(out,'roads')
    pack.db=s.net
    cells=s.view('roads',s.net['cells'],'<u4').copy()
    segments=s.view('roads',s.net['segments'],'<f4').reshape(-1,12)
    names=list(s.ways)
    number=names.index(HIGHWAY)
    trunk=names.index(RECEIVER)
    way=s.ways[HIGHWAY]
    base=way['first']+way['count']
    extra=q[way['count']-FIRST:].astype('<f4')
    assert way['joins'][1] is None and way['spans'][-1]==[1,4698,4832]
    way['spans'][-1][2]=FIRST+last
    way['count']+=len(extra)
    way['joins'][1]=[RECEIVER,JOIN]
    for w in s.ways.values():
        if w['first']>=base:w['first']+=len(extra)
    # Keep the packed IDs. All references in the game (decks, GPS and
    # saved trips) use the road number and distance, never the byte offset.
    line=np.vstack([s.mark[:base],extra,s.mark[base:]])
    for k,(a,c) in enumerate(zip(q,q[1:])):
        flags=0 if k<last else 1024
        if k>=len(q)-8:flags|=3
        mask=number*64+(32 if k<last else 0)+(flags<<13)
        row=(a[0],a[2],c[0],c[2],a[1],c[1],a[5],c[5],2.*(k+FIRST),mask,a[6],a[7])
        margin=max(a[5],c[5])+3.
        ends=np.array(row[:4]).reshape(2,2)-s.origin
        x,z=np.floor((ends.min(0)-margin)/s.net['cell']).astype(int)
        u,v=np.floor((ends.max(0)+margin)/s.net['cell']).astype(int)
        for i in range(z,v+1):
            for j in range(x,u+1):changes[i*s.net['cw']+j].append(row)
    data=[segments]
    first=len(segments)
    for cell,rows in sorted(changes.items()):
        code=int(cells[cell])
        start=(code>>8)&0x7fffff
        old=segments[start:start+(code&255)]
        owner=(old[:,9].astype(int)>>6)&127
        retain=old[~((owner==number)&(old[:,8]>=2*FIRST))]
        tag=(((retain[:,9].astype(int)>>6)&127)==trunk)&(abs(retain[:,8]-2*JOIN)<18)
        retain[tag,9]=retain[tag,9].astype(int)|8192
        batch=np.vstack([retain,np.array(rows,'<f4')])
        assert first<0x800000 and len(batch)<256
        cells[cell]=(code&0x80000000)|(first<<8)|len(batch)
        first+=len(batch)
        data.append(batch)
    pack.db.update(line=pack.put(line),cells=pack.put(cells),segments=pack.put(np.vstack(data)))
    pack.close()

def ground(s,out,q,last):
    from hill_roads import footprint,write_ground
    # Restore cover over the former dead end. Beyond this hollow the
    # natural ridge already clears the entire shell, including shoulders.
    ix,xy=footprint(s,q[16:17],58.)
    delta=xy-q[16,[0,2]]
    native=terrain(s,xy)
    cap=303.-.005*delta[:,0]**2+.04*delta[:,1]
    h=native+np.maximum(0.,cap-native)*smooth(53.,18.,np.linalg.norm(delta,axis=1))
    use=(h-native)>.0005
    changes=[(ix[use],h[use])]
    # One cut in the terrain. Leave a square shoulder behind the lintel
    # and match the D512 crossfall all the way through the turning area.
    exposed=q[last:]
    ij,p=footprint(s,exposed,42)
    road=Route(exposed)
    near=road.tree.query(p)[0]<41.
    ij,p=ij[near],p[near]
    d,y,w,t=road.project(p)
    native=terrain(s,p)
    reach=np.clip(1.65*abs(y-native)+6.,8.,25.)
    weight=smooth(w+2.6+reach,w+2.6,d)
    behind=p[:,1]-exposed[0,2]
    weight*=smooth(2.,0.,behind)
    tail=Route(s.lines[RECEIVER][JOIN-48:JOIN+48])
    gap,grade,hw,_=tail.project(p)
    weight*=smooth(hw+.05,hw+2.,gap)
    apron=smooth(hw+1.75,hw+.25,gap)*smooth(w+3.,w+1.,d)
    surface=native+apron*(grade-native)
    h=surface+weight*(y-surface)
    arch=smooth(23.,15.,abs(p[:,0]-exposed[0,0]))*smooth(18.,2.,behind)*smooth(0.,2.,behind)
    h+=arch*(exposed[0,1]+9.1-h)
    use=abs(h-native)>.0005
    changes.append((ij[use],h[use]))
    write_ground(s,out,changes)


from kit import Site,ASPHALT,LAMP,IRON,PAINT,CONCRETE
from tube_detail import WALL,WALK,VAULT,services,panel
Y=np.array([0.,1.,0.])

def snap(p):
    # Adjacent chunks may be quantised with different frame scales.
    return np.rint(p*512.)/512.

def strip(mesh,a,b,layer,colour,flip=False,offset=0.):
    tangent=np.gradient(.5*(a+b),axis=0)
    normal=unit(np.cross(b-a,tangent))
    p=np.stack([a,b],axis=1).reshape(-1,3)
    uv=np.zeros((len(p),2))
    uv[:,0]=np.repeat(2.*np.arange(len(a))+offset,2)
    uv[1::2,1]=np.linalg.norm(b-a,axis=1)
    if layer==WALL:uv/=2.6
    i=2*np.arange(len(a)-1)
    ids=np.stack([i,i+2,i+1,i+1,i+2,i+3],1)
    mesh.add(snap(p),np.repeat(-normal if flip else normal,2,axis=0),uv,
             ids[:,::-1] if flip else ids,layer,colour)

def facing(q):
    return np.column_stack([-q[:,4],np.zeros(len(q)),q[:,3]])

def tunnel_section(m,line,start,end,portal):
    mesh=Site(0,0,0,reach=900.)
    q=line[start:end+1]
    n=len(q)
    u=facing(q)
    p=q[:,:3]
    along=2.*np.arange(n)
    across=np.linspace(-HALF,HALF,5)
    floor=p[:,None]+u[:,None]*across[None,:,None]+Y*.02
    if end==portal:
        floor[-1,:,1]=p[-1,1]+.002
    grad=np.gradient(p[:,1],2.)
    normal=unit(Y-np.column_stack([q[:,3],np.zeros(n),q[:,4]])*grad[:,None])
    def grid(pos,norm,uv,layer,tint):
        width=pos.shape[1]
        k=(np.arange(n-1)[:,None]*width+np.arange(width-1)).ravel()
        ids=np.stack([k,k+1,k+width,k+1,k+1+width,k+width],1)
        mesh.add(snap(pos.reshape(-1,3)),norm.reshape(-1,3),uv.reshape(-1,2),ids,layer,tint)
    # Contact lookup and lane paint share this exact first set of triangles.
    uv=np.stack(np.meshgrid(across,along),-1)
    colour=np.array([20*HALF,31.,128.+list(m.s.ways).index(HIGHWAY)])/127.5
    grid(floor,np.repeat(normal,5,axis=0),uv,ASPHALT,colour)
    angle=np.linspace(0.,np.pi,15)
    width=HALF+1.05
    arch=p[:,None]+u[:,None]*(width*np.cos(angle))[:,None]+Y*(6.2*(.34+.66*np.sin(angle)))[:,None]
    depth=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(arch[0],axis=0),axis=1))]
    uv=np.stack(np.meshgrid(depth,along+2.*start-888.*round((2.*start+n-1)/888.)),-1)[:,:,::-1]
    grid(arch,unit(p[:,None]+Y*2.79-arch),uv,VAULT,(.60,.59,.56))
    for sg in (-1,1):
        a=p+sg*u*HALF
        b=p+sg*u*width
        strip(mesh,b-Y*1.7,b+Y*2.108,WALL,(.80,.79,.76),sg>0)
        strip(mesh,a+Y*.02,a+Y*.18,WALK,(1.6,1.58,1.47),sg>0)
        strip(mesh,a+Y*.18,b+Y*.18,WALK,(1.02,1.,.96),sg<0)
        for k in range(n-1):
            if (start+k-FIRST)%7!=3:continue
            mesh.box(*(p[k]+sg*u[k]*width*.52+Y*5.58),.75,.05,.14,LAMP,(1.9,1.7,1.35),
                     turn=-np.arctan2(q[k,4],q[k,3]))
    m.add(mesh)
    m.f[-1][7]=2*start+1.
    services(m,line,4698,portal,start,end)

def find_chunk(m,origin,reach):
    d=[np.linalg.norm(np.array(c['centre'])-origin) if c['reach']==reach else np.inf for c in m.chunks]
    index=int(np.argmin(d))
    assert d[index]<25.,(origin,reach,d[index])
    return index

def portal_move(m,q,last):
    # Keep the fitted masonry, stone wings, inset reveals, coping, and the
    # six solid shapes as a unit. Both cross sections are level and straight.
    old,new=q[14,:3],q[last,:3]
    turn=np.array([-1,1,-1])
    c=[i for i,ch in enumerate(m.chunks) if ch['reach']==3600.
       and np.linalg.norm(np.array(ch['centre'])-old)<14.]
    assert len(c)==2
    for i in c:
        v,_=m.part(i)
        v['p']*=turn.astype('i2')
        v['n']*=-1
        frame=m.frames[i].copy()
        frame[:3]=new+turn*(frame[:3]-old)
        m.f[i]=frame
        m.chunks[i]['centre']=(new+turn*(np.array(m.chunks[i]['centre'])-old)).tolist()
    delta=m.revised[:,:3]-old
    select=(abs(delta[:,0])>11.9)&(abs(delta[:,0])<17.)&(abs(delta[:,2])<6.)&(abs(delta[:,1])<5.)
    # Exclude the two end boxes of the side walls, which remain in service.
    select&=(abs(m.revised[:,6])<.01)
    assert select.sum()==6,np.flatnonzero(select)
    m.revised[select,:3]=new+turn*delta[select]

def tunnel(m,q,last):
    line=np.vstack([m.s.lines[HIGHWAY][:FIRST],q])
    portal_move(m,q,last)
    centre=q[7,:3]
    old=[find_chunk(m,centre,r) for r in (900.,385.)]
    assert m.frames[old[0],7]==2*FIRST+1
    for k in range(0,last,40):
        tunnel_section(m,line,FIRST+k,FIRST+min(k+40,last),FIRST+last)
        if k==0:
            # Replace both original short end chunks in the draw list.
            for i in old[::-1]:
                m.chunks[i]=m.chunks.pop()
                m.f[i]=m.f.pop()
    for k in range(16,last,3):
        row=q[k]
        for sg in (-1,1):
            centre=row[:3]+facing(q[k:k+1])[0]*sg*(HALF+1.35)+Y*1.60
            m.fixed_walls.append([*centre,3.36,2.,.32,-np.arctan2(row[4],row[3])])


def median(m,q,last):
    limit=last+61
    colour=(1.05,1.05,1.02)
    for a in range(16,limit,40):
        b=min(a+40,limit)
        mesh=Site(0,0,0,reach=2600.)
        r=q[a:b+1]
        p,u=r[:,:3],facing(r)
        for sg in (-1,1):
            kerb=p+u*sg*.24+Y*.10
            strip(mesh,p+u*sg*.31-Y*.05,kerb,PAINT,colour,sg<0)
            strip(mesh,kerb,p+u*sg*.11+Y*.82,PAINT,colour,sg<0)
        strip(mesh,p-u*.11+Y*.82,p+u*.11+Y*.82,PAINT,(1.1,1.1,1.07),True)
        for k in range(a,b):
            if k%8!=0:continue
            centre=q[k,:3]+Y*.872
            turn=-np.arctan2(q[k,4],q[k,3])
            mesh.box(*centre,.07,.058,.093,IRON,(.31,.31,.3),turn=turn)
            mesh.box(*centre,.075,.033,.07,LAMP,(.22,.15,.037),turn=turn)
        m.add(mesh)
    # The last existing 6 m collider extends three metres beyond the joint.
    for k in range(19,limit,3):
        row=q[k]
        m.fixed_walls.append([*(row[:3]+Y*.4),3.1,.45,.3,-np.arctan2(row[4],row[3])])
    mesh=Site(0,0,0,reach=680.)
    for k in range(limit,limit+3):
        row=q[k]
        yaw=-np.arctan2(row[4],row[3])
        mesh.box(*(row[:3]+Y*.405),1.01,.415,.39,IRON,(.42,.40,.39),turn=yaw)
        mesh.box(*(row[:3]+Y*.48),.93,.31,.405,PAINT,(1.84,1.15,.025),turn=yaw)
        m.fixed_walls.append([*(row[:3]+Y*.4),1.02,.47,.41,yaw])
    face=row[:3]+np.array([row[3],0,row[4]])*1.025
    for i in range(3):
        mesh.box(*(face+Y*(.16+.28*i)),.02,.07,.39,PAINT,(1.87,1.25,.08),turn=yaw)
    m.add(mesh)

def rails(m,q,last):
    # The return is a steel W beam with a rolled top, set outside the
    # narrowing shoulder. Posts follow the slope rather than floating on it.
    u=facing(q)
    for sg in (-1,1):
        start,stop=last+3,last+138
        base=q[:,:3]+u*sg*(q[:,5]+.72)[:,None]
        for a in range(start,stop,40):
            b=min(a+40,stop)
            mesh=Site(0,0,0,reach=1250.)
            k=np.arange(a,b+1)
            h=smooth(stop,stop-6,k)*smooth(start,start+5,k)
            rail=base[k]+Y*(.83*h-.19)[:,None]
            profile=[(-.16,.06),(-.09,-.045),(0.,.017),(.09,-.045),(.16,.06),(.145,.132)]
            pts=[rail+Y*y+u[k]*sg*x for y,x in profile]
            for i,(lo,hi) in enumerate(zip(pts,pts[1:])):
                c=[.87,1.14,.89,1.22,1.04][i]
                strip(mesh,lo,hi,IRON,(c,c,c*.99),sg>0)
                strip(mesh,lo,hi,IRON,(.71,.72,.73),sg<0)
            for i in k[:-1]:
                if i%2:continue
                turn=-np.arctan2(q[i,4],q[i,3])
                post=rail[i-a]+u[i]*.14*sg
                mesh.box(*(post-Y*.32),.068,.47,.066,IRON,(.78,.78,.76),turn=turn)
                if i%8==0 and i<stop-4:
                    mesh.box(*(post+Y*.22),.046,.09,.072,PAINT,(1.57,1.55,1.51),turn=turn)
                    mesh.box(*(post+Y*.22),.052,.063,.051,LAMP,(.24,.042,.017) if sg>0 else (.17,.17,.16),turn=turn)
            m.add(mesh)
        for k in range(start+2,stop-1,2):
            p=(base[k-1]+base[k+1])*.5
            d=base[k+1]-base[k-1]
            m.fixed_walls.append([*(p+Y*.37),np.linalg.norm(d)*.5+.05,.44,.135,-np.arctan2(d[2],d[0])])

def boards(m,q,last):
    # Yield at the end of the motorway and mark the fork across the D512.
    row=q[-8]
    yaw=-np.arctan2(row[4],row[3])
    origin=row[:3]+facing(q[-8:-7])[0]*5.25
    mesh=Site(*origin,yaw=yaw,reach=520.)
    mesh.box(0,1.,0,.047,1.35,.047,IRON)
    for x,r,tint in [(-.055,.61,(1.56,.04,.025)),(-.063,.43,(1.81,1.8,1.73))]:
        panel(mesh,[(x,2.36+r*.5,-r*.866),(x,2.36+r*.5,r*.866),(x,2.36-r,0)],[-1.,0.,0.],PAINT,tint)
    m.add(mesh)
    row=q[-1]
    origin=row[:3]+np.array([row[3],0.,row[4]])*5.8
    origin[1]=terrain(m.s,origin[None,[0,2]])[0]
    mesh=Site(*origin,yaw=-np.arctan2(row[4],row[3]),reach=650.)
    white=(1.85,1.84,1.82)
    for sg in (-1,1):
        mesh.box(0,.84,sg*1.45,.045,1.1,.045,IRON)
    mesh.box(0,1.75,0,.05,.48,2.56,IRON)
    mesh.box(-.06,1.75,0,.015,.455,2.53,PAINT,(1.58,.04,.014))
    for sg in (-1,1):
        for u in (.14,.93,1.72):
            for h in (-1,1):
                panel(mesh,[(-.08,1.75,sg*(u+.34)),(-.08,1.75+.42*h,sg*u),
                            (-.08,1.75+.42*h,sg*(u+.32)),(-.08,1.75,sg*(u+.66))],[-1,0,0],PAINT,white)
    m.add(mesh)

def validate(original,out):
    from hill_roads import rooted_in_road
    from check_tunnel_floor import inspect
    s=Survey(out)
    old=Survey(original)
    assert list(s.lines)==list(old.lines)
    for name,r in old.lines.items():
        assert np.array_equal(r,s.lines[name][:len(r)])
    assert s.ways[HIGHWAY]['joins'][1]==[RECEIVER,JOIN]
    line=s.lines[HIGHWAY]
    k=s.ways[HIGHWAY]['spans'][-1][2]
    assert np.array_equal(line[-1,:3],s.lines[RECEIVER][JOIN,:3])
    print('Preserved stations',len(old.mark),'roads',len(s.lines),'added',len(s.mark)-len(old.mark))
    tube=line[FIRST:k]
    cover=min((terrain(s,tube[:,[0,2]]+u*side(tube[:,3:5]))-tube[:,1]).min()
              for u in np.linspace(-HALF-1.05,HALF+1.05,19))
    grade=max(abs(np.diff(line[FIRST:,1])))*.5
    radius=1./max(abs(tube[:,6]))
    assert cover>8. and grade<.09 and radius>=250.
    print('Cover m',round(float(cover),3),'radius m',round(float(radius),2),'grade %',round(grade*100,3))
    a=line[k:]
    steps=np.arange(len(a))
    along=np.linspace(0.,steps[-1],10*steps[-1]+1)
    stations=np.column_stack([np.interp(along,steps,col) for col in a.T])
    error=0.
    for u in np.linspace(-1.,1.,41):
        x=stations[:,[0,2]]+side(unit(stations[:,3:5]))*(stations[:,5,None]*u)
        error=max(error,abs(terrain(s,x)-stations[:,1]+u*stations[:,5]*stations[:,7]).max())
    print('Uncovered road',41*len(stations),'probes, max difference mm',round(error*1000,3))
    assert error<.025
    inspect(out)

def finish(src,out,raw):
    from hill_roads import road_masks,forests
    if out.resolve() in (src.resolve(),raw.resolve()):raise ValueError('Use separate staging directory')
    s=Survey(src)
    q,last=alignment(s)
    network(s,out,q,last)
    ground(s,out,q,last)
    exposed={HIGHWAY:(q[last:],0)}
    road_masks(s,out,src,exposed)
    lines=[r if key!=HIGHWAY else np.vstack([r[:FIRST],q]) for key,r in s.lines.items()]
    forests(s,out,src,{**exposed,'old_cut':(q[:27],0)},raw,lines)
    m=Masonry(s)
    m.revised=s.boxes.copy()
    m.fixed_walls=[]
    m.extra_walls=[]
    tunnel(m,q,last)
    median(m,q,last)
    rails(m,q,last)
    boards(m,q,last)
    m.save(out)
    validate(src,out)
    print('A1b exit',2*(FIRST+last),'junction',2*(FIRST+len(q)-1),'fixed pieces',len(m.fixed_walls))

if __name__=='__main__':
    src,out=map(Path,sys.argv[1:3])
    finish(src,out,Path(sys.argv[3]) if len(sys.argv)>3 else src)

