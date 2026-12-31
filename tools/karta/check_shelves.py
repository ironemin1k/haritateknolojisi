"""Compare a finished pre-shelf survey with the final packed game.
Usage: py -3.12 tools/karta/check_shelves.py old/data/wild new/data/wild
"""
from pathlib import Path
import sys,re
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import Survey,Masonry,terrain,unit,side,smooth
from paved_crossings import strip,ground_stations
from shore_guards import walls
from check_decks import inspect

def shelves(s):
    # Read the actual coefficients compiled into C++ and emitted in WGSL.
    src=(Path(__file__).resolve().parents[2]/'src/road_shelves.h').read_text()
    data=src.split('RoadShelf shelves[] = {')[1].split('};')[0]
    v=np.array([float(x) for x in re.findall(r'-?\d*\.\d*',data)]).reshape(-1,21)
    for (name,k,sg),row in zip([('kanjon',2630,-1),('d8f',779,1),('d8d',3758,-1)],v,strict=True):
        r=s.lines[name][k-5:k+6]
        a=unit(r[5,3:5]); n=side(a)*sg
        edge=r[:,[0,2]]+side(unit(r[:,3:5]))*(sg*r[:,5:6])
        origin=edge[5]
        at=(edge-origin)@a
        print(name,'edge reference and fitted coefficients')
        print(np.r_[origin,a,sg])
        assert abs(row[:5]-np.r_[origin,a,sg]).max()<2.e-6
        for j,values in enumerate([(edge-origin)@n,r[:,1]-sg*r[:,5]*r[:,7],-sg*r[:,7]]):
            fit=np.polynomial.polynomial.polyfit(at,values,3)
            print(fit)
            err=abs(values-np.polynomial.polynomial.polyval(at,row[5+4*j:9+4*j]))
            assert err.max() < (.03,.003,.0003)[j]
    return v

def height(s,p,profiles):
    y=terrain(s,p)
    for values in profiles:
        x,z,tx,tz,sg=values[:5]
        run,apron,blend,sense=values[-4:]
        mask=(abs(p[...,0]-x)<15.)&(abs(p[...,1]-z)<15.)
        if not mask.any():continue
        dx,dz=(p[mask]-[x,z]).T
        t=tx*dx+tz*dz
        def cubic(i):return np.polynomial.polynomial.polyval(t,values[i:i+4])
        d=sg*(tx*dz-tz*dx)-cubic(5)
        top=cubic(9)+d*cubic(13)-sense*.012
        alpha=smooth(run,run-2,abs(t))*smooth(2.6,1.4,-d)*smooth(blend,apron,d)
        y[mask]+=sense*np.maximum(0,sense*(top-y[mask]))*alpha
    return y

def check_kanjon(s,profiles):
    # Compare the final road surface to the same survey without the upper
    # fill, including the paint strip where a wheel could drop between cells.
    for name,a,b in [('d8d',7499,7528),('kanjon',5240,5276)]:
        pos=np.arange(a,b,.05)/2
        p,y=strip(s,name,pos,np.linspace(-1.,1.,81))
        before=height(s,p,profiles[:-1])
        after=height(s,p,profiles)
        print(name, 'samples', y.size,'largest drop before/after (m)',
              round((y-before).max(),4),round((y-after).max(),4))
        if name=='kanjon':
            assert np.array_equal(before,after)
        else:
            assert abs(y-after).max()<.04
            assert (y-before).max()>.5

def roads(old,new):
    assert old.net==new.net and np.array_equal(old.mark,new.mark)
    profiles=shelves(new)
    check_kanjon(new,profiles)
    used=[]
    high=np.zeros(2,int)
    low=np.zeros(2,int)
    for name,w in new.ways.items():
        # Native scan at odd metres, excluding tunnels and bridges.
        pos=np.arange(.5,w['count']-1.5)
        for _,a,b in w['spans']:pos=pos[(pos<a)|(pos>b)]
        p,y=strip(new,name,pos,np.linspace(-.9,.9,5))
        err=np.stack([terrain(old,p)-y,height(new,p,profiles)-y])
        for fail in [err>.22,err<-.35]:
            assert not np.any(fail[1]&~fail[0]),name
        if w['old']:assert np.array_equal(err[0],err[1]),name
        if w['kind']==5:continue
        high+=(err>.22).sum(axis=(1,2))
        low+=(err<-.35).sum(axis=(1,2))
        if np.any(err[1]>.22):
            print('High',name,'stations (m)',(2*pos[(err[1]>.22).any(1)]).astype(int),'max',round(float(err[1].max()),4))
        # Independent longitudinal scan. Offset from both the fitting grid
        # and world-test by 25 cm. Compare the change of slope over a metre.
        pos=np.arange(.375,w['count']-1,.5)
        pos=pos[ground_stations(w,pos)]
        p,y=strip(new,name,pos,np.linspace(-.87,.87,9))
        surface=np.stack([terrain(old,p),height(new,p,profiles)])
        if w['old']:assert np.array_equal(surface[0],surface[1]),name
        d=np.diff(surface,2,axis=1)*100.
        cont=np.diff(pos)==.5
        changed=(abs(d[0]-d[1])>1.e-4)&(cont[1:]&cont[:-1])[:,None]
        if changed.any():used.append(abs(d[:,changed]))
    a=np.concatenate(used,axis=1)
    print('Asphalt above and below limits old/new',high,low)
    print('Changed slope samples',a.shape[1], 'absolute grade change p95 in percentage points',np.percentile(a,95,axis=1))
    print('RMS grade change',np.sqrt(np.mean(a*a,axis=1)), 'worst',np.max(a,axis=1))
    assert high[1]<high[0] and low[1]<=low[0] and np.percentile(a[1],95)<np.percentile(a[0],95)
    print('Verified',len(old.mark),'unchanged road samples and all legacy surfaces')

def parapets(old,new):
    assert new.sites.get('shoreGuards')
    old_count=len(old.boxes)
    weak=lambda s:s.view('sites',s.sites['weak'],'<u4').reshape(-1,2)
    prior,after=weak(old),weak(new)
    assert np.array_equal(prior,after[:len(prior)])
    extra=after[len(prior):]
    assert len(extra)==12 and np.all(extra[:,1]==6)
    assert np.array_equal(extra[:,0],np.arange(old_count,old_count+len(extra)))
    assert len(new.boxes)==new.sites['boxCount']==old_count+len(extra)+10
    assert len(after)==new.sites['weakCount']
    assert np.isfinite(new.boxes).all() and (new.boxes[old_count:,3:6]>0).all()
    # Textures live after the collision arrays. A correct byte count alone
    # cannot detect an offset into the wrong mip or material.
    count=0
    assert old.sites['textures'].keys()==new.sites['textures'].keys()
    for name,tex in old.sites['textures'].items():
        target=new.sites['textures'][name]
        for layers in zip(tex['levels'],target['levels'],strict=True):
            for a,b in zip(*layers,strict=True):
                assert np.array_equal(old.view('sites',a,'u1'),new.view('sites',b,'u1')),name
                count+=1
    print('Unchanged site texture levels',count)
    diff=(new.boxes[:old_count]!=old.boxes)
    assert not diff[:,[0,2,3,4,5,6]].any()
    ids=set(np.flatnonzero(diff[:,1]))
    assert ids<=set(prior[prior[:,1]==6,0])
    for k in ('spots','streams','fallVertices','fallIndices','mist'):
        assert np.array_equal(old.view('sites',old.sites[k],'u1'),new.view('sites',new.sites[k],'u1'))
    print('Adjusted parapet box heights',len(ids),'added breakable',len(after)-len(prior),'fixed',len(new.boxes)-old_count-len(after)+len(prior))
    original={}
    for s in (old,new):
        m=Masonry(s)
        ranges={}
        errors=[]
        for j,v,p,k,y,boxes,sg in walls(m):
            ranges[j]=k
            base=p[:k*2:2,1]+.7
            errors.extend(abs(y-base))
            assert abs(s.boxes[boxes,1]-base[1::3]-.1).max()<.008
        print('Parapet samples',len(errors),'worst base error m',round(max(errors),4),'over 20 cm',sum(np.array(errors)>.2))
        if s is old:original=ranges
        else:
            assert ranges==original and max(errors)<.2
            print('Original parapet batches checked',len(original))
        del m
    # Swept samples along the entire usable width at 10 cm intervals.
    # Include both sides of every new fixed wall and every revised parapet.
    idx=sorted(ids)+list(range(old_count,len(new.boxes)))
    boxes=new.boxes[idx]
    tree=cKDTree(boxes[:,[0,2]])
    nearest=1.e6
    for name,w in new.ways.items():
        r=new.lines[name]
        near=np.flatnonzero(tree.query(r[:,[0,2]])[0]<r[:,5]+8)
        if not len(near):continue
        pos=(near[:,None]+np.arange(20)*.05).ravel()
        pos=pos[pos<len(r)-1]
        p,y=strip(new,name,pos,np.linspace(-1,1,41))
        for x,cy,z,a,b,c,turn in boxes:
            dx=p[...,0]-x;dz=p[...,1]-z
            m=(y<cy+b)&(y+1.6>cy-b)
            if not m.any():continue
            u=np.maximum(0,abs(dx*np.cos(turn)-dz*np.sin(turn))-a)
            v=np.maximum(0,abs(dx*np.sin(turn)+dz*np.cos(turn))-c)
            nearest=min(nearest,np.hypot(u[m],v[m]).min())
    print('Minimum sampled horizontal clearance to altered collision boxes m',nearest)
    assert nearest>0.

if __name__=='__main__':
    before,after=map(Survey,sys.argv[1:3])
    roads(before,after)
    parapets(before,after)
    assert np.array_equal(inspect(before),inspect(after))
    print('Shelf, wall and deck checks passed')
