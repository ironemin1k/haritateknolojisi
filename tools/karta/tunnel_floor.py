"""Seat the first/last asphalt triangles of the packed bores on the actual land.
Run on a graded survey. Old level extensions donate space for the new boundary
vertices, so box IDs, frame IDs and all remaining draw calls are unchanged.
"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from deck_edges import breaks
from survey_detail import Survey, Masonry, terrain, side

ASPHALT, VAULT = 11, 28
SEAL = .003  # allow a few mm for the quantised terrain edge


def fit_chunk(m, stream, j, name, start, a, b):
    s, chunk = m.s, m.chunks[j]
    n = min(b - start, 40) + 1
    path = s.lines[name][start:start+n]
    head = n * 5
    vertices, xyz = m.part(j)
    frame = m.frames[j].astype(float)
    unit = frame[3] / 32767.
    indices = m.indices[chunk['first']:chunk['first']+chunk['count']]
    ends = []
    if start == a:
        ends.append((0, head))
    if start+n-1 == b:
        ends.append((head-5, head+20))
    # Remove *all* faces of the horizontal 2.4 m extensions including their
    # end walls. The exposed ground already carries the approach.
    cut = 24 * (n-1) + 96
    assert np.all(vertices['c'][:head,3] == ASPHALT)
    assert np.sum(vertices['c'][:,3] == ASPHALT) == head + len(ends)*10
    free = head + 40
    stop = free + len(ends)*50
    old = indices[cut:cut+len(ends)*120]
    assert not len(old) or (old.min() == free and old.max() < stop)
    vertices['c'][free:stop,3] = 0

    # Rebuild the road UVs with exact chainage. A remote vault previously
    # stretched one texture unit to 15 cm at some road ends. 888 m is a
    # common period of the 8 m pours and 3.7 / 2.4 m noise textures.
    uv = frame[4:6] + vertices['uv'].astype(float) * (frame[6]/32767.)
    uv[free:stop] = 0
    u = path[:,5,None] * np.linspace(-1.,1.,5)
    uv[:head,0] = u.ravel()
    uv[:head,1] = np.repeat(np.arange(n)*2.,5)
    vault = vertices['c'][:,3] == VAULT
    assert vault.sum() == n*15
    scale = 1. if s.ways[name]['kind'] < 3 else 2.6
    uv[vault,0] = np.repeat(2*np.arange(n) + 2*start - 888*round((2*start+n)/888),15) / scale
    arc = xyz[vault].reshape(n,15,3)[0]
    uv[vault,1] = np.tile(np.r_[0.,np.cumsum(np.linalg.norm(np.diff(arc,axis=0),axis=1))]/scale,n)
    # Make the asphalt normal follow the road's gradient and camber.
    line = s.lines[name]
    grade = (line[start+1:start+n+1,1]-line[start-1:start+n-1,1])*.25
    slope = path[:,3:5]*grade[:,None] - side(path[:,3:5])*path[:,7,None]
    packed = -127*slope/(1+np.abs(slope).sum(axis=1,keepdims=True))
    vertices['n'][:head] = np.repeat(np.rint(packed),5,axis=0)

    def place(i, pos):
        value = np.rint((pos-frame[:3])/unit)
        assert np.max(abs(value)) <= 32767
        vertices['p'][i] = value

    splits = {}
    for first, cap in ends:
        top = xyz[first:first+5].copy()
        top[:,1] = terrain(s,top[:,[0,2]])+SEAL
        for row in (first, cap, cap+10):
            for k,pt in enumerate(top):
                place(row+k*(1 if row == first else 2), pt)
        for k in range(4):
            l,r = top[k:k+2]
            t = np.array(breaks(s,l,r))
            if not len(t):
                continue
            points = l + t[:,None]*(r-l)
            h = terrain(s,points[:,[0,2]]) + SEAL
            if np.max(abs(h-points[:,1])) < .0015:
                continue
            points[:,1] = h
            # The vertical skirt is wound both ways. Keep its boundary on
            # exactly the same quantised positions as the asphalt.
            for x,y in ((first+k,first+k+1),(cap+2*k,cap+2*k+2),(cap+10+2*k,cap+12+2*k)):
                ids = []
                for p,f in zip(points,t):
                    if free >= stop:
                        raise ValueError(f'Portal vertex budget {name} {start}')
                    vertices[free] = vertices[x]
                    place(free,p)
                    uv[free] = uv[x]*(1-f)+uv[y]*f
                    ids.append(free)
                    free += 1
                splits[x,y] = ids
                splits[y,x] = ids[::-1]

    faces = []
    for tri in indices[:cut].reshape(-1,3):
        for k in range(3):
            x,y,h = map(int, np.roll(tri,-k))
            if (x,y) in splits:
                edge = [x, *splits[x,y], y]
                faces.extend((left,right,h) for left,right in zip(edge,edge[1:]))
                break
        else:
            faces.append(tri)
    updated = np.concatenate([np.asarray(faces,dtype='<u2').ravel(),indices[cut+len(old):]])
    assert len(updated) <= len(indices)
    chunk['count'] = len(updated)
    lo,hi = uv.min(0),uv.max(0)
    frame[4:6] = (lo+hi)*.5
    frame[6] = max(.01,(hi-lo).max()*.50002)
    vertices['uv'] = np.rint((uv-frame[4:6])*(32767/frame[6]))
    for label,offset,values in [('indices',chunk['first']*2,updated),
                                ('vertices',chunk['base']*16,vertices),
                                ('frames',j*32,frame.astype('<f4'))]:
        stream.seek(s.sites[label][0]+offset)
        stream.write(values.tobytes())
    return len(ends)


def finish(folder):
    s = Survey(folder)
    if not s.sites.get('gradedJunctions') or s.sites.get('fittedTunnels'):
        raise ValueError('Expected a graded survey without fitted bore floors')
    m = Masonry(s)
    names = list(s.ways)
    spans = {(name,k):(a,b) for name,w in s.ways.items()
             for bore,a,b in w['spans'] if bore for k in range(a,b,40)}
    count,parts = 0,len(spans)
    with (folder/'sites.bin').open('r+b') as stream:
        for j,c in enumerate(m.chunks):
            if c['reach'] != 900:
                continue
            head = m.vertices[c['base']]['c']
            if head[3] != ASPHALT:
                continue
            name = names[int(head[2])-128]
            start = int(m.frames[j,7]-1)//2
            a,b = spans.pop((name,start))
            count += fit_chunk(m,stream,j,name,start,a,b)
    assert not spans and count == 2*sum(t for w in s.ways.values() for t,_,_ in w['spans'])
    s.sites['fittedTunnels'] = 1
    (folder/'sites.json').write_text(json.dumps(s.sites),encoding='utf8')
    print('Fitted', count,'tunnel mouths in',parts,'chunks')


if __name__ == '__main__':
    src,dst = map(Path,sys.argv[1:3])
    dst.mkdir(parents=True,exist_ok=False)
    for kind in ('sites','roads','land'):
        for ext in ('bin','json'):
            shutil.copyfile(src/(kind+'.'+ext),dst/(kind+'.'+ext))
    finish(dst)

