import numpy as np
from survey_detail import Survey,unit,side
from survey_detail import terrain

def analyse(s):
    summary={}
    for name,w in s.ways.items():
        r=s.lines[name];line=(r[:-1]+r[1:])*.5
        run=np.arange(len(line))*2+1
        ground=run<2*(len(r)-1)-1
        near=np.full(len(run),999999)
        tube=near.copy()
        for kind,a,b in w['spans']:
            ground[a:b]=False
            dist=np.minimum(abs(run-2*a),abs(run-2*b))
            if kind:tube=np.minimum(tube,dist)
            else:near=np.minimum(near,dist)
        u=line[:,5:6]*np.linspace(-.9,.9,5)
        p=line[:,None,[0,2]]+u[...,None]*side(unit(line[:,3:5]))[:,None,:]
        e=terrain(s,p)-line[:,1:2]+u*line[:,7:8]
        outside=ground[:,None]&((e>.22)|(e<-.35))
        for group,mask in [('bridge',near<=2),('approach',(near>2)&(near<=9)),('portal',(tube<=4)&(near>9)),('else',(near>9)&(tube>4))]:
            bad=mask[:,None]&outside
            if not bad.any():continue
            key=group+(' old' if w['old'] else ' dirt' if w['kind']==5 else ' tar')
            c=summary.setdefault(key,[0,0,0.,0.])
            c[0]+=(e[bad]>.22).sum();c[1]+=(e[bad]<-.35).sum()
            c[2]=max(c[2],e[bad].max());c[3]=min(c[3],e[bad].min())
            if group in ('else','approach') and not w['old']:
                print(name,group,run[np.any(bad,axis=1)].tolist(),np.round(e[bad].min(),2),np.round(e[bad].max(),2))
    for k,v in summary.items():print(k,np.round(v,3))
    print("Total",np.sum(list(summary.values()),axis=0)[:2])
if __name__=="__main__":
    import sys
    analyse(Survey(sys.argv[1]))

