"""Scans from Poly Haven (CC0). Data files only, checksums verified.
   py -3.12 tools/alpi/fetch.py FOLDER tex|1k|2k names..."""
import sys,json,os,hashlib,urllib.request,concurrent.futures as cf
root,kind,names=sys.argv[1],sys.argv[2],sys.argv[3:]
UA={'User-Agent':'asset-fetch/1.0'}
def get(url):
    return urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=120).read()
jobs=[]
for n in names:
    d=json.loads(get('https://api.polyhaven.com/files/'+n))
    base=os.path.join(root,n);os.makedirs(base,exist_ok=True)
    if kind=='tex':
        for m in ('Diffuse','nor_gl','Displacement','AO','Rough'):
            if m not in d: print('missing',n,m,list(d)); continue
            r=d[m]['2k'];e=r.get('jpg') or r['png'];jobs.append((e['url'],os.path.join(base,m+'.'+e['url'].rsplit('.',1)[1]),e['md5']))
    else:
        e=d['gltf'][kind]['gltf'];jobs.append((e['url'],os.path.join(base,n+'.gltf'),e['md5']))
        for rel,x in e['include'].items():
            rel=rel.replace('\\','/')
            if '..' in rel or rel.startswith('/') or ':' in rel: raise SystemExit('bad path '+rel)
            p=os.path.join(base,rel);os.makedirs(os.path.dirname(p),exist_ok=True);jobs.append((x['url'],p,x['md5']))
def run(j):
    url,p,md5=j
    if not url.startswith('https://dl.polyhaven.org/'): return 'host '+url
    if os.path.exists(p) and hashlib.md5(open(p,'rb').read()).hexdigest()==md5: return None
    for a in range(3):
        try:
            b=get(url)
            if hashlib.md5(b).hexdigest()==md5: open(p,'wb').write(b); return None
        except Exception as e: err=str(e)
    return 'failed '+url
with cf.ThreadPoolExecutor(8) as ex:
    bad=[r for r in ex.map(run,jobs) if r]
print(kind,len(jobs),'files',bad)
