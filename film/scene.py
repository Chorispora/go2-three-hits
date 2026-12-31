"""Offline camera. Mesh poses are always recomputed from saved qpos."""
from pathlib import Path
import sys, subprocess, ctypes as ct, time
import numpy as np
from PIL import Image
DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from sim import mj, design, run, scene, reset, STATIONS, WIDTH, N, LENGTH, RADIUS
F=np.float32
def unit(d): return d/np.linalg.norm(d)

class Scene:
    def __init__(self, cfg, w=1920, h=1080):
        self.w,self.h=w,h
        self.cfg=cfg
        m=self.m=scene(cfg,True)
        self.d=reset(m,cfg)
        self.vid=[]
        self.tri=[]
        self.n=0
        self.c=np.zeros((1024,4),F)
        self.buf=np.empty((h,w,4),np.uint8)
        lib=DIR/'film.dylib'
        if not lib.exists() or lib.stat().st_mtime<(DIR/'device.mm').stat().st_mtime:
            subprocess.run(['clang++','-fobjc-arc','-O3','-std=c++17','-dynamiclib','-framework','Foundation','-framework','Metal',str(DIR/'device.mm'),'-o',str(lib)],check=True)
        self.g=g=ct.CDLL(str(lib))
        g.init_film.argtypes=[ct.c_char_p,ct.c_int,ct.c_int]
        g.geometry.argtypes=[ct.c_void_p,ct.c_int,ct.c_void_p,ct.c_int]
        g.geometry.restype=None
        g.frame.argtypes=[ct.c_void_p,ct.c_void_p]
        if g.init_film(str(DIR/'studio.metal').encode(),w,h): raise RuntimeError('Metal init failed')
        self.bones=np.array([i for i,k in enumerate(m.geom_dataid) if k>=0 and m.geom_type[i]==mj.mjtGeom.mjGEOM_MESH])
        for b,i in enumerate(self.bones):
            j=m.geom_dataid[i]
            v=m.mesh_vertadr[j]
            n=m.mesh_normaladr[j]
            f=m.mesh_faceadr[j]
            fs=slice(f,f+m.mesh_facenum[j])
            inds=m.mesh_face[fs]
            if np.array_equal(inds,m.mesh_facenormal[fs]):
                self.add(m.mesh_vert[v:v+m.mesh_vertnum[j]],m.mesh_normal[n:n+m.mesh_normalnum[j]],inds,b+1,m.geom_matid[i])
            else:
                k=m.mesh_vertnum[j]
                self.add(m.mesh_vert[v+inds.ravel()],m.mesh_normal[n+m.mesh_facenormal[fs].ravel()],np.arange(inds.size).reshape(-1,3),b+1,m.geom_matid[i])
        # Static tiles have the same size and position as the collision boxes.
        self.box((3,0,-.295),(50,50,.02),11)
        self.box((-1,0,-.11),(1,.74,.11),4)
        self.box((N*WIDTH+1,0,-.11),(1,.74,.11),4)
        for j,h0 in enumerate(cfg['heights']):
            self.box(((j+.5)*WIDTH,0,h0-.11),(WIDTH/2,.74,.11),4+(j%2))
        self.anchors=[]
        for i,x in enumerate(STATIONS):
            b=50+i
            y=.34*cfg['sides'][i]
            self.anchors.append(m.body('hammer'+str(i)).id)
            self.orb((0,0,-LENGTH),RADIUS,6,b)
            self.tube((0,0,-.51),.009,.52,7,b)
            self.tube((0,0,-.876),.022,.03,14,b)
            self.tube((0,0,-.843),.021,.008,9,b)
            self.tube((0,0,-.061),.018,.06,8,b)
            self.box((x,0,1.478),(.038,1.57,.045),8)
            self.box((x,0,1.435),(.036,1.42,.004),13)
            self.box((x,y,1.413),(.095,.053,.045),9)
            self.box((x,y,1.376),(.063,.046,.044),7)
            for side in [-1,1]:
                self.box((x,side*1.55,.6),(.041,.05,.874),8)
                self.box((x,side*1.55,-.255),(.28,.23,.027),14)
                self.box((x,side*1.55,.05),(.065,.069,.282),8)
                self.box((x,side*1.55,.32),(.068,.068,.022),9)
                for k in range(i+1):
                    self.box((x+.042,side*1.55,1.16+k*.064),(.002,.042,.012),13)
            self.c[16+i,0]=x
        self.gids=[m.geom(leg).id for leg in ('FL','FR','RL','RR')]
        self.hids=[m.geom('bob'+str(i)).id for i in range(3)]
        verts=np.ascontiguousarray(np.vstack(self.vid),F)
        indices=np.ascontiguousarray(np.vstack(self.tri),np.uint32)
        g.geometry(verts.ctypes.data,len(verts),indices.ctypes.data,indices.size)
        self.vid.clear()
        self.tri.clear()
        self.c[32:].reshape(-1,4,4)[0,1:,:3]=np.eye(3)

    def add(self,p,n,f,b,m):
        pts=np.empty((len(p),8),F)
        pts[:,:3]=p;pts[:,3]=b;pts[:,4:7]=n;pts[:,7]=m
        self.vid.append(pts)
        self.tri.append(np.array(f).reshape(-1,3)+self.n)
        self.n+=len(p)
    def box(self,p,sz,m,b=0):
        for k in range(3):
            for sign in [-1,1]:
                a=np.zeros((4,3))
                a[:,k]=sign
                a[:,(k+1)%3]=[1,1,-1,-1]
                a[:,(k+2)%3]=[1,-1,-1,1]
                self.add(p+a*sz,np.eye(3)[k]*sign,[[0,1,2],[0,2,3]],b,m)
    def revolve(self,p,z,r,nz,nr,m,b):
        u,v=np.meshgrid(np.linspace(0,2*np.pi,81),z)
        co,si=np.cos(u),np.sin(u)
        a=np.stack([co*r[:,None],si*r[:,None],v],2).reshape(-1,3)
        n=np.stack([co*nr[:,None],si*nr[:,None],nz[:,None]+v*0],2).reshape(-1,3)
        j=np.arange(u.size).reshape(u.shape)[:-1,:-1].reshape(-1,1)
        self.add(a+p,n,np.vstack([j+[0,1,81],j+[1,81,82]]),b,m)
    def orb(self,p,r,m,b):
        t=np.linspace(-np.pi/2,np.pi/2,59)
        self.revolve(p,r*np.sin(t),r*np.cos(t),np.sin(t),np.cos(t),m,b)
    def tube(self,p,r,h,m,b):
        self.revolve(p,h*np.array([-1,-1,-1,1,1,1]),r*np.array([0,1,1,1,1,0]),np.array([-1,-1,0,0,1,1]),np.array([0,0,1,1,0,0]),m,b)

    def draw(self,row,eye,target,fov=36):
        c=self.c; d=self.d
        d.qpos[:]=row[1:23]
        mj.mj_forward(self.m,d)
        transforms=c[32:].reshape(-1,4,4)
        for rows,pos,rot in [(transforms[1:1+len(self.bones)],d.geom_xpos[self.bones],d.geom_xmat[self.bones]),
                             (transforms[50:53],d.xpos[self.anchors],d.xmat[self.anchors])]:
            rows[:,0,:3]=pos
            rows[:,1:,:3]=rot.reshape(-1,3,3).transpose(0,2,1)
        front=unit(np.array(target)-eye)
        right=unit(np.cross(front,[0,0,1]))
        up=np.cross(right,front)
        foc=1/np.tan(np.radians(fov)*.5)
        c[:4,:3]=[eye,front,right*foc*self.h/self.w,up*foc]
        light=unit(np.array([.45,-.68,1.28]))
        u=unit(np.cross(light,[0,0,1]))
        c[4:8,:3]=[[row[1],0,0],light,u/3.45,np.cross(light,u)/3.45]
        c[8,:3]=row[1:4]
        c[9:13,:3]=d.geom_xpos[self.gids]
        c[13:16,:3]=d.geom_xpos[self.hids]
        if self.g.frame(c.ctypes.data,self.buf.ctypes.data): raise RuntimeError('frame failed')
        return Image.fromarray(self.buf).convert('RGB')

if __name__=='__main__':
    cfg=design(73)
    r,a=run(73,record=True)
    print(r)
    render=Scene(cfg)
    t=time.time()
    for i in range(12):
        row=a[int(r['t1']*500-100+i*15)]
        x,y,z=row[1:4]
        im=render.draw(row,[x+.86,-1.28,.93],[x+.07,0,.34],33)
        if i in (0,6,10): im.resize((1152,648)).save(DIR.parent.parent/f'test{i}.png')
    print((time.time()-t)/12)
