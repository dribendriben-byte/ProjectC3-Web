"""Original C3 medieval village assets. Offline deterministic generator; no third-party art.
Usage: python dion_assets.py PATH_TO_Ford3D
Requires numpy and Pillow. Produces textured GLB meshes, standalone PBR textures and a manifest.
"""
import sys, json, struct, math, io, hashlib
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
root=Path(sys.argv[1])
out=root/"ford/models"
tex=root/"ford/dion_materials"
tex.mkdir(exist_ok=True)
rng=np.random.default_rng(302)
N=512
# Repeating masonry, timber and tile patterns with coherent small-scale weathering.
def texture(name, color, kind):
    gray=Image.new("L",(N,N),185)
    d=ImageDraw.Draw(gray)
    if kind in ("stone","roof","cobble"):
        cols,rows={"stone":(4,8),"roof":(9,12),"cobble":(7,9)}[kind]
        w,h=N/cols,N/rows
        d.rectangle((0,0,N,N),fill=90)
        for y in range(-1,rows+1):
            for x in range(-2,cols+2):
                l=int(x*w+(y%2)*w*.5);t=int(y*h)
                v=int(rng.integers(150,225))
                gap=2 if kind=="roof" else 3
                d.rounded_rectangle((l+gap,t+gap,int(l+w)-gap,int(t+h)-gap),radius=3,fill=v)
                d.line((l+gap+2,t+gap+1,int(l+w)-gap-2,t+gap+1),fill=min(255,v+25),width=2)
                d.line((l+gap,int(t+h)-gap-1,int(l+w)-gap,int(t+h)-gap-1),fill=v-30,width=3)
    elif kind=="wood":
        d.rectangle((0,0,N,N),fill=180)
        for x in range(0,N,64):
            d.line((x,0,x,N),fill=95,width=3)
        for i in range(240):
            x=int(rng.integers(N));y=int(rng.integers(N))
            d.line((x,y,x+int(rng.integers(-3,4)),y+int(rng.integers(15,180))),fill=int(rng.integers(130,220)),width=int(rng.integers(1,3)))
    elif kind=="leaves":
        for i in range(1100):
            x,y=rng.integers(N,size=2);r=int(rng.integers(3,12))
            d.ellipse((int(x)-r,int(y)-r,int(x)+r,int(y)+r),fill=int(rng.integers(110,230)))
    elif kind in ("grass","dirt"):
        for i in range(3300):
            x,y=rng.integers(N,size=2)
            d.line((int(x),int(y),int(x)+int(rng.integers(-3,4)),int(y)+int(rng.integers(1,8))),fill=int(rng.integers(100,225)),width=1)
    broad=np.asarray(Image.fromarray(rng.integers(0,255,(32,32),dtype=np.uint8)).resize((N,N),Image.Resampling.BICUBIC),dtype=float)
    height=np.asarray(gray,dtype=float)*.88+broad*.12+rng.normal(0,5,(N,N))
    lum=np.clip(height/200,.34,1.20)
    rgb=np.uint8(np.clip(lum[:,:,None]*np.array(color)[None,None,:],0,255))
    Image.fromarray(rgb).save(tex/(name+"_base.png"),optimize=True)
    dx=(np.roll(height,-1,axis=1)-np.roll(height,1,axis=1))*.012
    dy=(np.roll(height,-1,axis=0)-np.roll(height,1,axis=0))*.012
    normal=np.stack((-dx,dy,np.ones_like(dx)),axis=-1)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    Image.fromarray(np.uint8((normal*.5+.5)*255)).save(tex/(name+"_normal.png"),optimize=True)
    Image.fromarray(np.uint8(np.clip(228-height*.12,0,255))).save(tex/(name+"_rough.png"),optimize=True)
specs={
 "stone":((166,158,137),"stone"),"plaster":((218,198,160),"plaster"),
 "timber":((90,63,43),"wood"),"roof":((163,76,48),"roof"),
 "door":((114,83,54),"wood"),"grass":((119,144,76),"grass"),
 "dirt":((165,144,104),"dirt"),"cobble":((172,162,141),"cobble"),
 "foliage":((112,144,79),"leaves"),"bark":((107,83,57),"wood"),
 "glass":((57,78,80),"plaster")}
for name,(color,kind) in specs.items():texture(name,color,kind)

class GLB:
    def __init__(self,path):
        self.path=path
        b=path.read_bytes();n=struct.unpack_from("<I",b,12)[0]
        self.j=json.loads(b[20:20+n]);self.buf=bytearray(b[28+n:])
        self.mat={}
        for key in ("images","textures","samplers"):self.j.setdefault(key,[])
        self.j["samplers"].append({"magFilter":9729,"minFilter":9987,"wrapS":10497,"wrapT":10497})
        self.sampler=len(self.j["samplers"])-1
    def add(self,key,item):
        a=self.j.setdefault(key,[]);a.append(item);return len(a)-1
    def view(self,data,target=None):
        self.buf.extend(b"\0"*((-len(self.buf))%4));offset=len(self.buf)
        self.buf.extend(data)
        a={"buffer":0,"byteOffset":offset,"byteLength":len(data)}
        if target:a["target"]=target
        return self.add("bufferViews",a)
    def read(self,i):
        a=self.j["accessors"][i];v=self.j["bufferViews"][a["bufferView"]]
        dt={5126:"<f4",5121:"u1",5123:"<u2",5125:"<u4"}[a["componentType"]]
        k={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}[a["type"]]
        arr=np.frombuffer(self.buf,dtype=dt,count=a["count"]*k,offset=v.get("byteOffset",0)+a.get("byteOffset",0)).reshape(-1,k).copy()
        if a.get("normalized"):arr=arr.astype(np.float32)/np.iinfo(np.dtype(dt)).max
        return arr
    def accessor(self,arr,kind,ctype=5126,target=34962,bounds=False):
        dt={5126:"<f4",5125:"<u4"}[ctype];arr=np.ascontiguousarray(arr,dtype=dt)
        a={"bufferView":self.view(arr.tobytes(),target),"componentType":ctype,"count":len(arr),"type":kind}
        if bounds:a.update(min=arr.min(axis=0).tolist(),max=arr.max(axis=0).tolist())
        return self.add("accessors",a)
    def image(self,name,part,neutral=False):
        b=(tex/(name+"_"+part+".png")).read_bytes()
        if neutral:
            im=Image.open(io.BytesIO(b)).convert("L")
            v=np.asarray(im,dtype=float);v=np.clip(v/max(1,np.percentile(v,90))*255,100,255).astype("uint8")
            f=io.BytesIO();Image.fromarray(v).convert("RGB").save(f,format="PNG");b=f.getvalue()
        i=self.add("images",{"bufferView":self.view(b),"mimeType":"image/png","name":name+"_"+part})
        return self.add("textures",{"sampler":self.sampler,"source":i})
    def material(self,name,neutral=False):
        k=(name,neutral)
        if k in self.mat:return self.mat[k]
        m={"name":"Dion_"+name+("_tinted" if neutral else ""),"doubleSided":True,
           "pbrMetallicRoughness":{"baseColorTexture":{"index":self.image(name,"base",neutral)},"metallicFactor":0,"roughnessFactor":.94},
           "normalTexture":{"index":self.image(name,"normal"),"scale":.36 if name in ("grass","foliage","plaster") else .65}}
        if name=="glass":m["normalTexture"]["scale"]=0;m["pbrMetallicRoughness"]["roughnessFactor"]=.65
        i=self.add("materials",m);self.mat[k]=i;return i
    def finish(self):
        self.buf.extend(b"\0"*((-len(self.buf))%4))
        self.j["buffers"][0]["byteLength"]=len(self.buf)
        j=json.dumps(self.j,separators=(",",":")).encode();j+=b" "*((-len(j))%4)
        self.path.write_bytes(struct.pack("<4sII",b"glTF",2,28+len(j)+len(self.buf))+struct.pack("<I4s",len(j),b"JSON")+j+struct.pack("<I4s",len(self.buf),b"BIN\0")+self.buf)

def project_uv(p,n,scale):
    axis=np.argmax(np.abs(n),axis=1)
    uv=p[:,[0,2]].copy()
    uv[axis==0]=p[axis==0][:,[2,1]]
    uv[axis==2]=p[axis==2][:,[0,1]]
    return uv/scale

class House:
    def __init__(self):self.parts={}
    def tri(self,kind,a,b,c):
        p=np.array([a,b,c],dtype=float);n=np.cross(p[1]-p[0],p[2]-p[0])
        length=np.linalg.norm(n)
        if length<1e-8:return
        n/=length
        self.parts.setdefault(kind,[]).append((p,np.tile(n,(3,1))))
    def quad(self,k,a,b,c,d):
        self.tri(k,a,b,c);self.tri(k,a,c,d)
    def box(self,k,x0,y0,z0,x1,y1,z1):
        a,b,c,d=(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0)
        e,f,g,h=(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)
        for q in [(a,d,c,b),(e,f,g,h),(a,e,h,d),(b,c,g,f),(d,h,g,c),(a,b,f,e)]:self.quad(k,*q)
    def beam(self,k,a,b,width,depth):
        # Timber on an x/y facade, with solid bevel-free thickness.
        x,y,z=a;X,Y,Z=b;L=math.hypot(X-x,Y-y)
        if L<1e-6:return
        dx,dy=-(Y-y)/L*width*.5,(X-x)/L*width*.5
        v=[(x+dx,y+dy,z),(X+dx,Y+dy,z),(X-dx,Y-dy,z),(x-dx,y-dy,z)]
        w=[(q[0],q[1],q[2]+depth) for q in v]
        self.quad(k,*v);self.quad(k,*w)
        for i in range(4):self.quad(k,v[i],v[(i+1)%4],w[(i+1)%4],w[i])
    def model(self,g,lo,hi,variant):
        # Normalize detailed mesh to the existing building silhouette bounds.
        w,d,h=2.8,2.4,3.9+variant*.28
        e=h*.68;plinth=.72; t=.12
        self.box("stone",-w,0,-d,w,plinth,d)
        self.box("plaster",-w+.06,plinth,-d+.06,w-.06,e,d-.06)
        # Gable ends and sloping roof, with a ridge cap and deep eaves.
        for z in [-d,d]:
            self.tri("plaster",(-w,e,z),(w,e,z),(0,h,z))
        for side in [-1,1]:
            x=side*(w+.18)
            self.quad("roof",(0,h,-d-.15),(x,e-.06,-d-.15),(x,e-.06,d+.15),(0,h,d+.15))
            self.box("timber",min(x,x-side*.11),e-.18,-d-.16,max(x,x-side*.11),e-.04,d+.16)
        self.box("roof",-.08,h-.04,-d-.19,.08,h+.09,d+.19)
        for z,sign in [(-d,-1),(d,1)]:
            z+=sign*.035
            for x in [-w+.13,0,w-.13]:
                self.box("timber",x-t/2,plinth,z-.06,x+t/2,e,z+.06)
            for y in [plinth,e*.58,e]:
                self.box("timber",-w,y-.07,z-.06,w,y+.07,z+.06)
            self.beam("timber",(-w,e,z),(0,h,z),.13,.07*sign)
            self.beam("timber",(0,h,z),(w,e,z),.13,.07*sign)
            self.beam("timber",(0,e,z),(0,h,z),.12,.07*sign)
            for x in [-w+.22,w-.22]:
                inner=x*.35
                self.beam("timber",(x,plinth+.12,z),(inner,e*.58,z),.11,.07*sign)
            for x in [-1.55,1.55]:
                y=e*.72
                self.box("timber",x-.44,y-.39,z-.08,x+.44,y+.39,z+.08)
                self.box("glass",x-.34,y-.30,z-.10,x+.34,y+.30,z+.10)
                self.box("timber",x-.035,y-.31,z-.12,x+.035,y+.31,z+.12)
                self.box("timber",x-.34,y-.035,z-.12,x+.34,y+.035,z+.12)
                for s in [-1,1]:
                    self.box("door",x+s*.44-.12,y-.36,z-.10,x+s*.44+.12,y+.36,z+.10)
                self.box("stone",x-.49,y-.44,z-.16,x+.49,y-.35,z+.16)
            self.box("timber",-.63,0,z-.12,.63,1.82,z+.12)
            self.box("door",-.51,.08,z-.14,.51,1.67,z+.14)
            self.box("stone",-.68,0,z-.22,.68,.12,z+.22)
        for x in [-w,w]:
            for z in [-d+.12,0,d-.12]:
                self.box("timber",x-.055,plinth,z-.065,x+.055,e,z+.065)
            for y in [plinth,e*.58,e]:
                self.box("timber",x-.06,y-.065,-d,x+.06,y+.065,d)
        cx=1.35 if variant!=1 else -1.35
        self.box("stone",cx-.27,e*.8,-.40,cx+.27,h+.65,.40)
        self.box("stone",cx-.34,h+.55,-.47,cx+.34,h+.70,.47)
        self.box("roof",cx-.35,h+.70,-.48,cx+.35,h+.80,.48)
        pts=np.concatenate([p for part in self.parts.values() for p,n in part])
        mn,mx=pts.min(axis=0),pts.max(axis=0);lo=np.array(lo);hi=np.array(hi)
        scale=(hi-lo)/(mx-mn)
        prim=[]
        for k,part in self.parts.items():
            p=np.concatenate([p for p,n in part]);n=np.concatenate([n for p,n in part])
            p=(p-mn)*scale+lo;n=n/scale;n/=np.linalg.norm(n,axis=1,keepdims=True)
            attrs={"POSITION":g.accessor(p,"VEC3",bounds=True),"NORMAL":g.accessor(n,"VEC3"),"TEXCOORD_0":g.accessor(project_uv(p,n,1.6 if k=="roof" else 2.0),"VEC2"),"COLOR_0":g.accessor(np.ones((len(p),3)),"VEC3")}
            prim.append({"attributes":attrs,"material":g.material(k)})
        return prim

def dress_existing(g,node):
    mesh=g.j["meshes"][node["mesh"]]
    pr=mesh["primitives"][0];a=pr["attributes"]
    if "indices" in pr or "COLOR_0" not in a:return
    p=g.read(a["POSITION"]);n=g.read(a["NORMAL"]);c=g.read(a["COLOR_0"])[:,:3].reshape(-1,3,3).mean(axis=1)
    r,green,b=c.T
    # Preserve original vertex tint. Group triangles by surface material, not by object position.
    cat=np.full(len(c),"stone",dtype="<U12")
    if node["name"] in ("ground","Body"):
        cat[:]="dirt"
    if node["name"]=="Wheel":cat[:]="timber"
    cat[(green>r*1.12)&(green>b*1.18)]="foliage" if node["name"] not in ("ground","Body") else "grass"
    cat[(r>green*1.42)&(green>b*1.18)]="timber"
    if node["name"] not in ("ground","Body","Wheel","Garden","Square"):
        cat[(r>green*1.7)&(b<green*.9)]="roof"
    cat[(b>r*.96)&(green>r*1.05)]="glass"
    if node["name"]=="ground":cat[green>r*1.05]="grass"
    if node["name"]=="Garden":cat[(r>green*1.12)&(green>b*1.18)]="bark"
    uv=g.accessor(project_uv(p,n,2.7 if node["name"] in ("ground","Body") else 1.7),"VEC2")
    attrs={**a,"TEXCOORD_0":uv}
    mesh["primitives"]=[]
    for k in sorted(set(cat)):
        ids=np.flatnonzero(cat==k);idx=(ids[:,None]*3+np.arange(3)).reshape(-1)
        mesh["primitives"].append({"attributes":attrs,"indices":g.accessor(idx,"SCALAR",5125,34963),"material":g.material(k,True)})

manifest={"version":"Dion Starter Village 0.20.3","license":"Original generated artwork; no Lineage 2 assets copied","replaced":[],"retextured":[],"materials":list(specs),"triangles":0}
for filename in ["city.glb","ford.glb"]:
    g=GLB(out/filename)
    for node in g.j["nodes"]:
        if "mesh" not in node:continue
        name=node["name"];mesh=g.j["meshes"][node["mesh"]]
        if filename=="city.glb" and name.startswith("Houses_") and name!="Houses_4_1":
            old=g.j["accessors"][mesh["primitives"][0]["attributes"]["POSITION"]]
            lo,hi=old["min"],old["max"]
            assert all(hi[i]>lo[i] for i in range(3))
            mesh["primitives"]=House().model(g,lo,hi,int(name.split("_")[-1])%3)
            manifest["replaced"].append(name)
        else:
            dress_existing(g,node);manifest["retextured"].append(filename+"/"+name)
    for mesh in g.j["meshes"]:
        for pr in mesh["primitives"]:
            a=g.j["accessors"][pr.get("indices",pr["attributes"]["POSITION"])]
            manifest["triangles"]+=a["count"]//3
    g.finish()
assert len(manifest["replaced"])>=20
for name in ("city.glb","ford.glb"):manifest[name+"_sha256"]=hashlib.sha256((out/name).read_bytes()).hexdigest()
(root/"ford/dion_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
print("DION_ASSETS_OK",len(manifest["replaced"]),"houses;",len(specs),"PBR materials;",manifest["triangles"],"triangles")
