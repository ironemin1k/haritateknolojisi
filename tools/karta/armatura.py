"""Drape steel rockfall mesh and its tension cables over steep D8 road cuts."""
import numpy as np
from kit import Site,IRON,PAINT,unit
from survey_detail import terrain,side

def drape(s,m):
    # UV follows the unrolled face. Pegs sit on the same samples as
    # the mesh, the lower skirt stays outside the shoulder.
    road=s.lines['d8a']
    for a,b in [(4928,4949),(4951,4975),(4977,5001),(5003,5025),(5027,5045)]:
        t=np.linspace(a,b,(b-a)*4+1)
        q=np.stack([np.interp(t,np.arange(len(road)),r) for r in road.T],1)
        outward=-side(q[:,3:5])
        crest=10.6+1.2*np.sin(.14*t)+.4*np.sin(t*.57)
        reach=q[:,5:6]+2.54+np.linspace(0.,1.,31)[None,:]*crest[:,None]
        xz=q[:,None,[0,2]]+outward[:,None]*reach[...,None]
        height=terrain(s,xz)
        # Use short panels at high curvature. The anchors run through
        # the net into the hillside, not through the road.
        origin=q[0,:3]
        mesh=Site(*origin,reach=175.)
        pts=np.stack([xz[...,0],height+.147,xz[...,1]],2)-origin
        row,col,_=pts.shape
        norms=unit(np.cross(np.gradient(pts,axis=0),np.gradient(pts,axis=1)))
        if np.mean(norms[:,:,1])<0:norms=-norms
        vert=np.cumsum(np.linalg.norm(np.diff(pts,axis=1),axis=2).mean(axis=0))
        uv=np.stack(np.meshgrid(2*(t-a),np.r_[0.,vert],indexing='ij'),2)
        k=(np.arange(row-1)[:,None]*col+np.arange(col-1)).ravel()
        triangles=np.stack([k,k+col,k+1,k+1,k+col,k+col+1],1)
        mesh.add(pts.reshape(-1,3),norms.reshape(-1,3),uv.reshape(-1,2),triangles,36,(.42,.46,.47))
        for i in [0,15,30]:
            mesh.tube(pts[:,i]+norms[:,i]*.034,.023,IRON,5,(.74,.77,.76))
        for j in np.unique(np.r_[0:row:8,row-1]):
            mesh.tube(pts[j]+norms[j]*.03,.018,IRON,5,(.69,.72,.76))
            for k in (0,15,30):
                foot=pts[j,k]
                n=norms[j,k]
                mesh.tube([foot-n*.25,foot+n*.068],.042,IRON,6)
                mesh.tube([foot+n*.034,foot+n*.06],.109,PAINT,6,(.51,.54,.56))
        m.add(mesh)
    print('D8 netting panels 5, stations 9856 to 10090 m')

