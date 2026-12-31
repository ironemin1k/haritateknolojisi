"""A final pass on the exact packed survey used for drawing and wheel contact."""
from pathlib import Path
import json
import numpy as np

def unit(v):
    return v / np.maximum(1.e-8, np.linalg.norm(v,axis=-1,keepdims=True))

def side(v):
    return np.stack([-v[...,1], v[...,0]], -1)

def smooth(a, b, x):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)

def terrain(s,p):
    uv=(p-s.origin)/2.
    base=np.floor(uv).astype(int)
    x,z=np.moveaxis(base,-1,0)
    u,v=np.moveaxis(uv-base,-1,0)
    def sample(x,z):
        a,b=np.moveaxis(s.bounds[z//64,x//64],-1,0)
        return a+s.hm[z,x]*b
    return np.where(u+v<1,(1-u-v)*sample(x,z)+u*sample(x+1,z)+v*sample(x,z+1),
                     (u+v-1)*sample(x+1,z+1)+(1-v)*sample(x+1,z)+(1-u)*sample(x,z+1))

class Survey:
    def __init__(self, src):
        self.src = Path(src)
        self.land = self.meta('land')['land']
        self.net = self.meta('roads')
        self.mark = self.view('roads',self.net['line'],'<f4').reshape(-1,8)
        self.ways = {r['name']:r for r in self.net['roads']}
        self.lines = {k:self.mark[r['first']:r['first']+r['count']].astype(float) for k,r in self.ways.items()}
        h=self.land
        self.origin=np.array([h['x0'],h['z0']])
        self.hm=self.view('land',h['heights'],'<u2').reshape(h['h'],h['w'])
        self.bounds=self.view('land',h['ranges'],'<f4').reshape(h['h']//64,h['w']//64,2)
        self.sites=self.meta("sites")
        self.boxes=self.view('sites',self.sites['boxes'],'<f4').reshape(-1,7)

    def meta(self,what):
        return json.loads((self.src/(what+'.json')).read_text(encoding='utf8'))

    def view(self,key,loc,dtype):
        return np.memmap(self.src/(key+'.bin'),mode='r',dtype=dtype,offset=loc[0],shape=(loc[1]//np.dtype(dtype).itemsize,))

    def height(self, xz):
        ij=(xz-self.origin)/self.land['step']
        x,z=np.moveaxis(np.floor(ij).astype(int),-1,0)
        u,v=np.moveaxis(ij-np.floor(ij),-1,0)
        def at(i,j):
            lo,q=np.moveaxis(self.bounds[j//64,i//64],-1,0)
            return lo+q*self.hm[j,i]
        return (1-v)*((1-u)*at(x,z)+u*at(x+1,z))+v*((1-u)*at(x,z+1)+u*at(x+1,z+1))

    def joins(self):
        for key,r in self.ways.items():
            for end,join in enumerate(r['joins']):
                if not join: continue
                other,k=join
                yield key,end,other,k,self.lines[key][::1-2*end],self.lines[other][k]

class Masonry:
    """Append closed, locally quantised street meshes. Keep all original links,
    interactive objects, collision IDs, signs, decals and texture chains intact."""
    def __init__(self, s):
        self.s=s
        db=s.sites
        self.vertices=s.view('sites',db['vertices'],np.dtype([('p','<i2',3),('uv','<i2',2),('n','i1',2),('c','u1',4)])).copy()
        self.indices=s.view('sites',db['indices'],'<u2')
        self.frames=s.view('sites',db['frames'],'<f4').reshape(-1,8)
        self.chunks=db['chunks']
        self.v=[self.vertices]
        self.f=list(self.frames)
        self.i=[self.indices]
        self.nv,self.ni=len(self.vertices),len(self.indices)

    def part(self,j):
        c=self.chunks[j]
        k=self.indices[c['first']:c['first']+c['count']]
        v=self.vertices[c['base']:c['base']+int(max(k))+1]
        fr=self.frames[j]
        return v,fr[:3]+v['p'].astype(float)*(fr[3]/32767.)

    def add(self,site):
        if not site.v:return
        v=np.concatenate(site.v)
        idx=np.concatenate(site.i)
        assert len(v)<65535 and np.isfinite(v['p']).all() and np.isfinite(v['t']).all()
        lo,hi=v['p'].min(0).astype(float),v['p'].max(0).astype(float)
        step=1./1024
        while (hi-lo).max()*.5+step>step*32767: step*=2.
        mid=np.round((lo+hi)*.5/step)*step
        a,b=v['t'].min(0).astype(float),v['t'].max(0).astype(float)
        tc=(a+b)*.5
        ts=max(float((b-a).max())*.50005,.001)
        o=np.empty(len(v),self.vertices.dtype)
        o['p']=np.rint((v['p']-mid)/step)
        o['uv']=np.rint((v['t']-tc)*(32767/ts))
        norm=v['n'][:,:3].astype(float)
        norm/=np.maximum(np.abs(norm).sum(1),1e-9)[:,None]
        xz=norm[:,[0,2]]
        o['n']=np.rint(127*np.where(norm[:,1:2]<0,(1-abs(xz[:,::-1]))*np.where(xz>=0,1.,-1.),xz))
        o['c']=v['c']
        self.f.append([*mid,step*32767,*tc,ts,0.])
        self.chunks.append(dict(first=self.ni,count=len(idx),base=self.nv,centre=mid.tolist(),radius=float(np.linalg.norm(hi-lo)*.5+.1),reach=site.reach))
        self.v.append(o);self.i.append(idx.astype('<u2'))
        self.nv+=len(v); self.ni+=len(idx)

    def save(self,out):
        db=self.s.sites
        with (out/'sites.bin').open('wb') as f:
            def write(buffers):
                start=(f.tell()+255)//256*256;f.seek(start)
                for a in buffers: f.write(a)
                return [start,f.tell()-start]
            db['vertices']=write(self.v)
            db['indices']=write(self.i)
            db['frames']=write([np.array(self.f,dtype='<f4')])
            # Preserve every existing collision ID. New stretches of breakable
            # parapet are appended, keeping the following buffers aligned.
            if hasattr(self,'extra_walls'):
                offset=db['spots'][0]
                wk=self.s.view('sites',db['weak'],'<u4').reshape(-1,2)
                boxes=getattr(self,'revised',self.s.boxes)
                additions=np.array(self.extra_walls,dtype='<f4')
                ids=np.arange(len(boxes),len(boxes)+len(additions),dtype='<u4')
                extra=np.column_stack([ids,np.full_like(ids,6)])
                fixed=np.asarray(getattr(self,'fixed_walls',[]),dtype='<f4').reshape(-1,7)
                db['boxes']=write([boxes,additions,fixed])
                db['weak']=write([wk,extra])
                db['boxCount']=len(boxes)+len(additions)+len(fixed)
                db['weakCount']=len(wk)+len(extra)
                tail=('spots','streams','fallVertices','fallIndices','mist')
            else:
                offset=db['boxes'][0]
                tail=('boxes','weak','spots','streams','fallVertices','fallIndices','mist')
            start=(f.tell()+255)//256*256;f.seek(start)
            import shutil
            with (self.s.src/'sites.bin').open('rb') as old:
                old.seek(offset)
                shutil.copyfileobj(old,f,4*1024*1024)
            if hasattr(self,'revised') and not hasattr(self,'extra_walls'):
                f.seek(start); f.write(self.revised)
            for key in tail:
                db[key][0]+=start-offset
            if hasattr(self,'spots'):
                assert self.spots.nbytes==db['spots'][1]
                f.seek(db['spots'][0]); f.write(self.spots)
            for tex in db['textures'].values():
                for chain in tex['levels']:
                    for addr in chain: addr[0]+=start-offset
        print('Added vertices',self.nv-len(self.vertices),'chunks',len(self.f)-len(self.frames))
        (out/'sites.json').write_text(json.dumps(db),encoding='utf8')

