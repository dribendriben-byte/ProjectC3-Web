"""Generate skinned starter clothes from the licensed race meshes.
Run after audit_0207.py. No new dependencies beyond numpy/Pillow used by Dion.
Original mesh, rig, bone weights, UVs and materials remain intact.
"""
import sys,struct,json,io
from pathlib import Path
import numpy as np
from PIL import Image
root=Path(sys.argv[1])
def dress(path):
    b=path.read_bytes();ln=struct.unpack_from("<I",b,12)[0]
    j=json.loads(b[20:20+ln]);buf=bytearray(b[28+ln:])
    def add(k,v):
        j.setdefault(k,[]).append(v);return len(j[k])-1
    def view(data,target=None):
        buf.extend(b"\0"*((-len(buf))%4));off=len(buf);buf.extend(data)
        v={"buffer":0,"byteOffset":off,"byteLength":len(data)}
        if target:v["target"]=target
        return add("bufferViews",v)
    types={5120:"i1",5121:"u1",5122:"<i2",5123:"<u2",5125:"<u4",5126:"<f4"}
    components={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}
    def read(i):
        a=j["accessors"][i];dt=np.dtype(types[a["componentType"]]);cols=components[a["type"]]
        def read_view(index,offset,count,dtype,width):
            v=j["bufferViews"][index]
            assert v["buffer"]==0
            return np.ndarray((count,width),dtype=dtype,buffer=buf,offset=v.get("byteOffset",0)+offset,strides=(v.get("byteStride",dtype.itemsize*width),dtype.itemsize)).copy()
        # glTF morph targets may be sparse with no base bufferView.
        # Absent base storage means an array of zeroes, not invalid geometry.
        if "bufferView" in a:
            out=read_view(a["bufferView"],a.get("byteOffset",0),a["count"],dt,cols)
        else:
            out=np.zeros((a["count"],cols),dtype=dt)
        if "sparse" in a:
            sp=a["sparse"];ix=sp["indices"];val=sp["values"]
            indices=read_view(ix["bufferView"],ix.get("byteOffset",0),sp["count"],np.dtype(types[ix["componentType"]]),1).reshape(-1)
            assert np.all(indices<a["count"]) and np.all(indices[1:]>indices[:-1]),"Invalid sparse accessor"
            out[indices]=read_view(val["bufferView"],val.get("byteOffset",0),sp["count"],dt,cols)
        return out
    def accessor(arr,typ,ctype,target=34962,normalized=False,bounds=False):
        arr=np.ascontiguousarray(arr,dtype=types[ctype])
        a={"bufferView":view(arr.tobytes(),target),"componentType":ctype,"count":len(arr),"type":typ}
        if normalized:a["normalized"]=True
        if bounds:a.update(min=arr.min(0).tolist(),max=arr.max(0).tolist())
        return add("accessors",a)
    body_id=next(i for i,n in enumerate(j["nodes"]) if n.get("skin")==0 and n["name"].endswith("_Body"))
    body=j["nodes"][body_id];mesh=j["meshes"][body["mesh"]];pr=mesh["primitives"][0]
    attrs=pr["attributes"]
    p=read(attrs["POSITION"]);n=read(attrs["NORMAL"]);tri=read(pr["indices"]).reshape(-1,3)
    h=float(p[:,1].max());c=p[tri].mean(1)
    rng=np.random.default_rng(208)
    yy,xx=np.indices((128,128))
    weave=12*np.sin(xx*np.pi/2)+8*np.cos(yy*np.pi/2)
    grain=rng.normal(0,4,(128,128));lum=np.clip(202+weave+grain,150,242).astype("uint8")
    im=Image.fromarray(lum).convert("RGB");f=io.BytesIO();im.save(f,format="PNG")
    sampler=add("samplers",{"magFilter":9729,"minFilter":9987,"wrapS":10497,"wrapT":10497})
    image=add("images",{"bufferView":view(f.getvalue()),"mimeType":"image/png","name":"C3 woven cloth"})
    tex=add("textures",{"source":image,"sampler":sampler})
    mat=add("materials",{"name":"C3 Starter Cloth","doubleSided":True,"pbrMetallicRoughness":{"baseColorTexture":{"index":tex},"baseColorFactor":[.40,.35,.29,1],"metallicFactor":0,"roughnessFactor":.92}})
    parent=next(node for node in j["nodes"] if body_id in node.get("children",[]))
    # Cover the torso and shoulders, and the hips/legs down to boot cuffs.
    # Never include face, fingers or toes. Use identical joint influences.
    bands={"C3GearTop":(c[:,1]>.515*h)&(c[:,1]<.823*h)&(np.abs(c[:,0])<.225*h),
           "C3GearBottom":(c[:,1]>.07*h)&(c[:,1]<=.535*h)&(np.abs(c[:,0])<.22*h)}
    result={}
    for name,mask in bands.items():
        selected=tri[mask];ids,inv=np.unique(selected.reshape(-1),return_inverse=True)
        assert len(selected)>150 and len(ids)>100,(path,name,len(selected))
        # Inflate by 1.2 cm along smooth body normals to prevent z fighting.
        normal=n[ids];normal=normal/np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-8)
        pos=p[ids]+normal*.012
        new={}
        for k,i in attrs.items():
            if k.startswith("COLOR_"):continue
            a=j["accessors"][i];arr=read(i)[ids]
            if k=="POSITION":arr=pos
            if k=="TEXCOORD_0":arr=arr*4
            new[k]=accessor(arr,a["type"],a["componentType"],normalized=a.get("normalized",False),bounds=k=="POSITION")
        target=accessor(inv.reshape(-1,1),"SCALAR",5125,34963)
        primitive={"attributes":new,"indices":target,"material":mat}
        if pr.get("targets"):
            primitive["targets"]=[]
            for t in pr["targets"]:
                primitive["targets"].append({k:accessor(read(i)[ids],j["accessors"][i]["type"],j["accessors"][i]["componentType"]) for k,i in t.items()})
        garment={"name":name,"primitives":[primitive]}
        if "weights" in mesh:garment["weights"]=mesh["weights"]
        if "extras" in mesh:garment["extras"]=mesh["extras"]
        mi=add("meshes",garment)
        ni=add("nodes",{"mesh":mi,"skin":body["skin"],"name":name})
        parent["children"].append(ni)
        result[name]=len(selected)
    buf.extend(b"\0"*((-len(buf))%4));j["buffers"][0]["byteLength"]=len(buf)
    raw=json.dumps(j,separators=(",",":")).encode();raw+=b" "*((-len(raw))%4)
    path.write_bytes(struct.pack("<4sII",b"glTF",2,28+len(raw)+len(buf))+struct.pack("<I4s",len(raw),b"JSON")+raw+struct.pack("<I4s",len(buf),b"BIN\0")+buf)
    print(path.name,result)
for path in sorted((root/"ford/races").glob("*.glb")):dress(path)
assert len(list((root/"ford/races").glob("*.glb")))==10

p=root/"ford/race_visual.gd";s=p.read_text(encoding="utf-8")
# Remove the provisional bone-mounted armour panels. New garments are actual
# skinned meshes sharing the character's skeleton and follow all movements.
start=s.index('var outfit_key:=""')
s=s[:start]+'''
var outfit_key:="__init__"
var garment_materials:Dictionary={}

func sync_outfit(gear:Dictionary)->void:
	var key:=str(gear.get("Грудь",""))+"|"+str(gear.get("Низ",""))
	if key==outfit_key or skeleton==null:return
	outfit_key=key
	for entry in [["C3GearTop","Грудь"],["C3GearBottom","Низ"]]:
		var id:String=str(gear.get(entry[1],""))
		for child in body.find_children(str(entry[0])+"*","MeshInstance3D",true,false):
			var part:MeshInstance3D=child
			part.visible=id!="" and Loot.ITEMS.has(id)
			if not part.visible:continue
			if not garment_materials.has(part.get_instance_id()):
				var original:=part.get_active_material(0) as StandardMaterial3D
				if original==null:continue
				var mat:=original.duplicate() as StandardMaterial3D
				garment_materials[part.get_instance_id()]=mat
				part.set_surface_override_material(0,mat)
			var material:StandardMaterial3D=garment_materials[part.get_instance_id()]
			var robe:=id in ["ng_robe_top","ng_robe_bottom"]
			var color:=Color("#576e7d") if robe else Color("#806345")
			if Loot.ITEMS[id][3]!="NG":color=Loot.grade_color(id).darkened(.27)
			if entry[1]=="Низ":color=color.darkened(.18)
			material.albedo_color=color
			material.roughness=.95 if robe else .80
'''
def replace(a,b):
    global s
    if s.count(a)!=1:raise RuntimeError("Race rig anchor: "+a[:80])
    s=s.replace(a,b,1)
replace('var strike_blend:=0.0','var strike_blend:=0.0\nvar idle_clock:=0.0\nvar cadence:=0.0')
replace('animate(0,0,0)\n\treturn true','animate(0,0,0)\n\tsync_outfit({})\n\treturn true')
replace('phase=fmod(phase+travel*TAU/1.38,TAU)','''idle_clock=fmod(idle_clock+dt,60.0)
	var speed:=travel/maxf(dt,.0001)
	cadence=lerpf(cadence,clampf(speed/3.75,0.0,1.0),1-exp(-10.0*dt))
	phase=fmod(phase+travel*TAU/1.52,TAU)''')
replace('var stride:=sin(phase)*blend','var stride:=sin(phase)*blend*(.45+.55*cadence)')
replace('pose("spine_03",Vector3.UP,.09*stride+.18*strike)','pose("spine_03",Vector3.UP,.055*stride+.14*strike,Vector3.RIGHT,.018*sin(idle_clock*2.1)+.055*cadence)')
replace('layer.position=Vector3(0,.08,0)','layer.position=Vector3(-.025,.055,.004)')
# Close fingers on an equipped weapon, resetting to their authored rest when unarmed.
replace('weapon_id=id\n\tfor node in grip.get_children():','''weapon_id=id
	for finger in ["index","middle","ring","pinky"]:
		for segment in ["01","02","03"]:
			var ix:=skeleton.find_bone(finger+"_"+segment+"_r")
			if ix<0:continue
			var rest:=skeleton.get_bone_rest(ix).basis.orthonormalized().get_rotation_quaternion()
			var angle:=0.0 if id.is_empty() else .62
			skeleton.set_bone_pose_rotation(ix,rest*Quaternion(Vector3.BACK,angle))
	for node in grip.get_children():''')
p.write_text(s,encoding="utf-8")

# Ensure the default autoattack range matches the actual equipped weapon. Fists
# always use melee reach; class alone no longer grants invisible ranged attacks.
p=root/"ford/world.gd";s=p.read_text(encoding="utf-8")
old='''		if style=="bow": return 4.8
		if style=="staff": return 5.2
		return 5.2 if profile.mystic() else (4.8 if profile.role_score("Дальний бой")>0 else REACH)'''
new='''		if style=="bow":return 10.0
		if style=="staff":return 8.0
		return REACH'''
if s.count(old)!=1:raise RuntimeError("Attack range anchor")
s=s.replace(old,new)
# Remove the instant root yaw jump when starting autoattack. The existing
# lerp_angle in physics now handles facing consistently.
s=s.replace('\n\t\thero.rotation.y=heading\n\t\tattack(profile.damage())','\n\t\tattack(profile.damage())',1)
p.write_text(s,encoding="utf-8")
(root/"armor_0208_test.gd").write_text('''extends SceneTree
const Race=preload("res://ford/race_visual.gd")
func _initialize()->void:
	call_deferred("check")
func fail(message:String)->void:
	push_error(message)
	quit(1)
func check()->void:
	for race in ["Человек","Эльф","Тёмный эльф","Орк","Гном"]:
		for gender in ["male","female"]:
			var model:=Race.new()
			root.add_child(model)
			if not model.install(race,gender):
				fail("Missing race "+race+" "+gender);return
			for prefix in ["C3GearTop","C3GearBottom"]:
				var parts:=model.body.find_children(prefix+"*","MeshInstance3D",true,false)
				if parts.is_empty():
					fail("Missing skinned garment "+prefix);return
				for child in parts:
					if child.visible or child.skin==null:
						fail("Garment visibility or skin invalid");return
			model.sync_outfit({"Грудь":"ng_chest","Низ":"ng_pants"})
			for prefix in ["C3GearTop","C3GearBottom"]:
				for child in model.body.find_children(prefix+"*","MeshInstance3D",true,false):
					if not child.visible:
						fail("Equipped garment not visible");return
			for i in 60:
				model.animate(1.0/60.0,.06,0.0)
			model.sync_outfit({})
			for child in model.body.find_children("C3Gear*","MeshInstance3D",true,false):
				if child.visible:
					fail("Unequipped garment still visible");return
			root.remove_child(model)
			model.free()
	print("C3 ARMOR 0208 PASS: ten rigs, skinned outfit visibility and animation")
	quit(0)
''',encoding="utf-8")
print("C3 0208 skinned garments and animation applied")
