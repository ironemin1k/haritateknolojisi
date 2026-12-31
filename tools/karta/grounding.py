"""Seat vegetation and free rocks on the final triangulated country.
Preserve the cell order, IDs, horizontal positions and all packed bits.
Can be re-run safely after the final atlas or a hand edit of its elevations.
"""
import sys
from pathlib import Path
import numpy as np
from survey_detail import Survey,terrain

def clipped(s,q):
    bounds=s.origin+2.*np.array([s.land['w']-1,s.land['h']-1])
    return terrain(s,np.clip(q,s.origin,bounds-.001))

def seat_plants(s,pos,words,models,tree):
    xy=pos[:,[0,2]]
    centre=clipped(s,xy)
    high=pos[:,1]-centre
    idx=np.flatnonzero(high>.012)
    k=(words[idx]&63).astype(int)
    widths=np.array([m['height']*m['scale'] for m in models])
    h=widths[k]*(.3+1.7*((words[idx]>>14)&255)/255.)
    r=np.clip(h*(.029 if tree else .078),.055,.47)
    samples=[centre[idx]]
    for a in np.arange(8)*np.pi/4:
        samples.append(clipped(s,xy[idx]+r[:,None]*[np.cos(a),np.sin(a)]))
    # Respect the downhill half of the root plate without letting a single
    # outlier at a ledge pull the whole trunk through the cliff.
    contact=np.minimum(centre[idx],np.sort(samples,axis=0)[2])
    pos[idx,1]=np.maximum(contact,centre[idx]-r*1.1)-.05-.41*r
    assert np.max(pos[:,1]-centre)<=.0121
    print('trees' if tree else 'shrubs',len(pos),'lowered',len(idx),'max gap before',round(high.max(),3))
def seat_stone(s,pos,words,pack):
    vertices=s.view('plants',pack['vertices'],np.dtype([('p','<f4',3),('other','u1',16)]))
    triangles=s.view('plants',pack['indices'],'<u4')
    changed=0
    for k in np.unique(words&63):
        m=pack['models'][k]
        rows=np.flatnonzero((words&63)==k)
        if m['name'] in ('crag','cliff1','cliff2','face1','face2'):
            # Wall panels are anchored laterally to the cliff.
            continue
        a,n,base=m['lods'][1]
        pts=vertices['p'][np.unique(triangles[a:a+n])+base].astype(float)
        # The lower envelope of the collision hull, tested after yaw and
        # scale. A centre above a gully is valid if the stone straddles it.
        pts=pts[pts[:,1]<=np.quantile(pts[:,1],.57)]
        for start in range(0,len(rows),1024):
            ii=rows[start:start+1024]
            w=words[ii]
            yaw=((w>>6)&255)*.0245436926
            c=np.cos(yaw)[:,None]
            b=np.sin(yaw)[:,None]
            scale=(.3+1.7*((w>>14)&255)/255.)*m['scale']
            x,y,z=np.moveaxis(scale[:,None,None]*pts[None],2,0)
            sample=np.stack([c*x+b*z,c*z-b*x],axis=-1)+pos[ii][:,None,[0,2]]
            clearance=pos[ii,1,None]+y-clipped(s,sample)
            depth=np.minimum(.155,.031+.035*m['radius']*scale)
            gap=np.min(clearance,axis=1)
            move=np.where(gap>.006,gap+depth,0.)
            pos[ii,1]-=move
            changed+=np.count_nonzero(move)
            assert (gap-move<=.0061).all()
    print('rock records',len(pos),'lowered',changed)

def bake(folder):
    s=Survey(folder)
    pack=s.meta('plants')
    woods=s.meta('woods')
    src=folder/'woods.bin'
    raw=np.fromfile(src,'u1')
    for name in ['trees','shrubs','rocks']:
        data=woods[name]
        positions=np.ndarray((data['count'],4),'<f4',buffer=raw,offset=data['data'][0])
        words=positions[:,3].view('<u4')
        if name=='rocks':seat_stone(s,positions[:,:3],words,pack)
        else:seat_plants(s,positions[:,:3],words,pack['models'],name=='trees')
        start=s.view('woods',data['start'],'<u4')
        band=np.ndarray((len(start)-1,2),'<f4',buffer=raw,offset=data['span'][0])
        populated=np.flatnonzero(np.diff(start))
        band[populated,0]=np.minimum.reduceat(positions[:,1],start[populated])
        band[populated,1]=np.maximum.reduceat(positions[:,1],start[populated])
        assert np.isfinite(positions[:,:3]).all() and np.all(band[:,0]<=band[:,1])
        del start
    tmp=src.with_suffix('.tmp')
    raw.tofile(tmp)
    tmp.replace(src)
if __name__=='__main__':bake(Path(sys.argv[1]))
