"""Verify the packed D8 rockfall nets against the final road and terrain.
Usage: py -3.12 tools/karta/check_drape.py Maestral-Windows-x64/data/wild
"""
import sys
from pathlib import Path
import numpy as np
from survey_detail import Survey, terrain


def inspect(root):
    s = Survey(root)
    data = s.sites
    dtype = np.dtype([('p','<i2',3), ('uv','<i2',2), ('n','i1',2), ('c','u1',4)])
    v = s.view('sites', data['vertices'], dtype)
    indices = s.view('sites', data['indices'], '<u2')
    frames = s.view('sites', data['frames'], '<f4').reshape(-1,8)
    road = s.lines['d8a']
    legs, pegs, failures, hidden = 0, 0, 0, 0
    gaps, covers = [], []
    for i, c in enumerate(data['chunks']):
        base = c['base']
        if int(v[base]['c'][3]) != 36:
            continue
        tri = indices[c['first']:c['first']+c['count']].reshape(-1,3)
        section = v[base:base+int(tri.max())+1]
        xyz = frames[i,:3] + section['p'].astype(float)*(frames[i,3]/32767.)
        n = int(sum(section['c'][:,3] == 36))
        assert n % 31 == 0 and (section['c'][:n,3] == 36).all()
        rows = n//31
        mesh = xyz[:n].reshape(rows,31,3)
        # The three row cables use five-sided tubes with two end caps.
        pos = n + 3*(6*rows+14)
        pins = []
        for j in np.unique(np.r_[0:rows:8, rows-1]):
            pos += 6*31+14
            for k in (0,15,30):
                # Hexagonal peg and cover plate. Probe the cap centres,
                # including both ends, after the local integer quantisation.
                a, b = xyz[pos+14], xyz[pos+22]
                pins.append([a,b])
                assert np.linalg.norm((a*.068+b*.25)/.318-mesh[j,k]) < .004
                assert .313 < np.linalg.norm(b-a) < .323
                pos += 60
        assert pos == len(xyz)
        pin = np.array(pins)
        clearance = pin[:,:,1]-terrain(s,pin[:,:,[0,2]])
        bad = (clearance[:,0] >= 0) | (clearance[:,1] <= 0)
        faces = tri[np.all(tri < n, axis=1)]
        assert len(faces) == (rows-1)*60
        mid = xyz[faces].mean(axis=1)
        gap = mid[:,1]-terrain(s,mid[:,[0,2]])
        # Project onto local road segments, not just their two-metre samples.
        foot = mesh[::max(1,rows-1),0][:,[0,2]]
        start, end = np.argmin(np.linalg.norm(foot[:,None]-road[None,:,[0,2]],axis=2),axis=1)
        strip = road[start-4:end+5]
        d = np.diff(strip[:,[0,2]],axis=0)
        delta = xyz[:,None,[0,2]]-strip[None,:-1,[0,2]]
        t = np.clip(np.sum(delta*d,axis=2)/np.sum(d*d,axis=1),0,1)
        edge = np.linalg.norm(delta-d*t[:,:,None],axis=2)-strip[:-1,5]-t*np.diff(strip[:,5])
        print('D8',start*2,end*2,'m, anchors',len(pin),'unseated',sum(bad),
              'edge clearance',round(float(edge.min()),3),'m, buried centres',sum(gap<0),'/',len(mid))
        assert edge.min() > 2.
        legs += 1
        pegs += len(pin)
        failures += int(sum(bad))
        hidden += int(sum(gap<0))
        gaps.extend(gap)
        covers.extend(-clearance[:,0])
    assert legs == 5
    print('Panels',legs,'anchors',pegs,'unseated',failures,'buried triangle centres',hidden,'of',len(gaps))
    print('Embedment min/median/max (m)',np.round(np.percentile(covers,[0,50,100]),4))
    print('Triangle centre clearance min/median/max (m)',np.round(np.percentile(gaps,[0,50,100]),4))
    print('Base terrain only. Does not include displaced rock scans, shrubs or masonry.')
    assert not failures, 'Check anchor contact with the slope'


if __name__ == '__main__':
    inspect(Path(sys.argv[1]))
