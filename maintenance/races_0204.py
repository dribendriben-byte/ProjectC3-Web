"""Install the user-approved race model bundle into the existing online alpha.
No account, profession, combat stats, inventory, or save migration.
"""
from pathlib import Path
import hashlib, sys, zipfile, json, struct
root=Path(sys.argv[1])
archive=Path(sys.argv[2])
assert hashlib.sha256(archive.read_bytes()).hexdigest()=="a3165128080633d702559418293d3c008f8cc48346f2cf6f3b05f298a76d8485", "Upload the exact prepared c3-races-0204.zip"
races=("Human","Elf","DarkElf","Orc","Dwarf")
names=[f"races/{r}_{s}.glb" for r in races for s in ("Male","Female")]
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    assert set(z.namelist())==set(names+["race_manifest.json","Quaternius_License.txt"])
    for name in names:
        b=z.read(name)
        magic,version,length=struct.unpack_from("<4sII",b)
        assert magic==b"glTF" and version==2 and length==len(b)
        j=json.loads(b[20:20+struct.unpack_from("<I",b,12)[0]])
        assert len(j["skins"][0]["joints"])==65
        assert any(n.get("name")=="hand_r" for n in j["nodes"])
    for name in z.namelist():
        path=root/"ford"/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(z.read(name))
(root/"ford/race_visual.gd").write_text('''extends Node3D
# Original models: Quaternius Fantasy Races Kit. Modified for Project C3.
const RACES={"Человек":"Human","Эльф":"Elf","Тёмный эльф":"DarkElf","Темный эльф":"DarkElf","Орк":"Orc","Гном":"Dwarf"}
const Loot=preload("res://field/loot.gd")
const Looks=preload("res://ford/looks.gd")
var skeleton:Skeleton3D
var body:Node3D
var grip:BoneAttachment3D
var phase:=0.0
var blend:=0.0
var strike_blend:=0.0
var bones:Dictionary={}
var rest_axes:Dictionary={}
var rest_rotations:Dictionary={}
var weapon_id:="__init__"

func install(race:String,gender:String)->bool:
	var key:String=RACES.get(race,"Human")
	var sex:="Female" if gender.to_lower() in ["female","женский","женщина","f"] else "Male"
	var path:="res://ford/races/%s_%s.glb" % [key,sex]
	if not ResourceLoader.exists(path):return false
	var scene:=load(path) as PackedScene
	if scene==null:return false
	body=scene.instantiate() as Node3D
	if body==null:return false
	add_child(body)
	# Legacy NPCs are oversized relative to the imported models. Keep a readable
	# race-specific height, without scaling the gameplay root or collision radius.
	scale=Vector3.ONE*(1.14 if key=="Dwarf" else 1.08)
	var found:=body.find_children("*","Skeleton3D",true,false)
	if found.is_empty():return false
	skeleton=found[0] as Skeleton3D
	if skeleton.get_bone_count()!=65:return false
	for name_ in ["upperarm_l","upperarm_r","lowerarm_l","lowerarm_r","thigh_l","thigh_r","calf_l","calf_r","spine_03"]:
		var ix:=skeleton.find_bone(name_)
		if ix<0:return false
		bones[name_]=ix
		rest_axes[name_]=skeleton.get_bone_global_rest(ix).basis.orthonormalized().inverse()
		rest_rotations[name_]=skeleton.get_bone_rest(ix).basis.orthonormalized().get_rotation_quaternion()
	var hand:=skeleton.find_bone("hand_r")
	if hand<0:return false
	grip=BoneAttachment3D.new()
	grip.name="RightHandGrip"
	skeleton.add_child(grip)
	grip.bone_idx=hand
	animate(0,0,0)
	return true

func pose(name_:String,axis:Vector3,angle:float,axis2:=Vector3.ZERO,angle2:=0.0)->void:
	if skeleton==null or not bones.has(name_):return
	var transform_:Basis=rest_axes[name_]
	var rest:Quaternion=rest_rotations[name_]
	var q:=Quaternion((transform_*axis).normalized(),angle)
	if not axis2.is_zero_approx():q=Quaternion((transform_*axis2).normalized(),angle2)*q
	skeleton.set_bone_pose_rotation(bones[name_],(rest*q).normalized())

func animate(dt:float,travel:float,attack:float)->void:
	if skeleton==null:return
	blend=lerpf(blend,1.0 if travel>.001 else 0.0,1-exp(-14.0*dt))
	phase=fmod(phase+travel*TAU/1.38,TAU)
	var stride:=sin(phase)*blend
	var wanted_strike:=sin(PI*clampf(attack,0.0,1.0))
	strike_blend=lerpf(strike_blend,wanted_strike,1-exp(-18.0*dt))
	var strike:=strike_blend
	pose("upperarm_l",Vector3.BACK,-1.24,Vector3.RIGHT,-.31*stride)
	pose("upperarm_r",Vector3.BACK,1.24,Vector3.RIGHT,.31*stride-1.02*strike)
	pose("lowerarm_l",Vector3.RIGHT,-.14-.15*absf(stride))
	pose("lowerarm_r",Vector3.RIGHT,-.14-.65*strike)
	pose("thigh_l",Vector3.RIGHT,.48*stride)
	pose("thigh_r",Vector3.RIGHT,-.48*stride)
	pose("calf_l",Vector3.RIGHT,maxf(0.0,-sin(phase))*.58*blend)
	pose("calf_r",Vector3.RIGHT,maxf(0.0,sin(phase))*.58*blend)
	pose("spine_03",Vector3.UP,.09*stride+.18*strike)

func sync_weapon(id:String)->void:
	if grip==null or id==weapon_id:return
	weapon_id=id
	for node in grip.get_children():
		grip.remove_child(node)
		node.queue_free()
	if id.is_empty() or not Loot.ITEMS.has(id):return
	var type_:String=str(Loot.ITEMS[id][6])
	# Provisional weapon visual mounted to the real right-hand bone, not the old limb.
	var layer:=Node3D.new()
	layer.name="EquippedWeapon"
	grip.add_child(layer)
	layer.position=Vector3(0,.08,0)
	var steel:=Loot.grade_color(id).lightened(.28)
	var wood:=Color("#765436")
	if type_=="staff":
		Looks.piece(layer,Vector3(0,0,.40),Vector3(.065,.065,1.24),wood)
		Looks.piece(layer,Vector3(0,0,.99),Vector3(.16,.16,.20),steel,true)
	elif type_=="bow":
		for i in 7:
			var angle:float=(i-3)*.23
			var segment:=Looks.piece(layer,Vector3(0,sin(angle)*.68,.12+cos(angle)*.28),Vector3(.055,.16,.06),wood)
			segment.rotation.x=angle
		Looks.piece(layer,Vector3(0,0,.33),Vector3(.012,.87,.012),Color("#e1d5b7"))
	elif type_=="hammer":
		Looks.piece(layer,Vector3(0,0,.27),Vector3(.065,.065,.68),wood)
		Looks.piece(layer,Vector3(0,0,.62),Vector3(.29,.24,.20),steel)
	else:
		var length:=.35 if type_=="knife" else .72
		Looks.piece(layer,Vector3(0,0,0),Vector3(.075,.075,.20),wood)
		Looks.piece(layer,Vector3(0,0,.11),Vector3(.22,.06,.06),Color("#b89c68"))
		Looks.piece(layer,Vector3(0,0,.15+length*.5),Vector3(.085,.035,length),steel)
''',encoding="utf-8")
p=root/"ford/world.gd"
s=p.read_text(encoding="utf-8")
def replace(old,new):
    global s
    assert s.count(old)==1, f"Race integration anchor mismatch: {old[:80]!r}"
    s=s.replace(old,new,1)
replace("var profile := Hero.new()","var profile := Hero.new()\nvar race_visual\nvar race_visual_key:=\"\"")
replace("\tfocus=hero.position+Vector3(2,0,-.6)","\tinstall_race_visual()\n\tfocus=hero.position+Vector3(2,0,-.6)")
replace("var distance := 13.4","var distance := 10.0")
replace("var wanted_distance:=13.4","var wanted_distance:=10.0")
replace("var pitch:=.63","var pitch:=.50")
replace("var wanted_pitch:=.63","var wanted_pitch:=.50")
replace("\trefresh_time-=dt","\tif race_visual!=null:race_visual.animate(dt,motion.length(),clampf(swing/.38,0.0,1.0))\n\trefresh_time-=dt")
# Smooth aim without changing combat timing; avoid snapping on tiny path corrections.
s=s.replace("if moving:\n\t\theading=atan2(motion.x,motion.y)", "if moving and motion.length()>.008:\n\t\theading=atan2(motion.x,motion.y)")
replace("func update_ui() -> void:\n","func update_ui() -> void:\n\tif race_visual!=null:\n\t\thide_legacy_race_meshes(hero,race_visual)\n\t\thero.scale=Vector3.ONE\n\t\trace_visual.sync_weapon(str(profile.equipment.get(\"Оружие\",\"\")))\n")
s+='''
func hide_legacy_race_meshes(model:Node3D,keep:Node3D)->void:
	for child in model.get_children():
		if child==keep:continue
		if child is MeshInstance3D:child.hide()
		for mesh in child.find_children("*","MeshInstance3D",true,false):mesh.hide()

func install_race_visual()->void:
	var key:String=profile.race+":"+profile.gender
	if key==race_visual_key and race_visual!=null:return
	var visual:=preload("res://ford/race_visual.gd").new()
	visual.name="C3RaceVisual"
	if not visual.install(profile.race,profile.gender):
		visual.free()
		push_error("C3 race visual failed: "+key)
		return
	if race_visual!=null:
		hero.remove_child(race_visual)
		race_visual.queue_free()
	# The imported race already carries its own proportions.
	hero.scale=Vector3.ONE
	hero.add_child(visual)
	race_visual=visual
	race_visual_key=key
	hide_legacy_race_meshes(hero,race_visual)
	race_visual.sync_weapon(str(profile.equipment.get("Оружие","")))
'''
p.write_text(s,encoding="utf-8")
(root/"race_0204_test.gd").write_text('''extends SceneTree
const Race=preload("res://ford/race_visual.gd")
func _initialize()->void:
	call_deferred("check")
func fail(reason:String)->void:
	push_error(reason)
	quit(1)
func check()->void:
	for race in ["Человек","Эльф","Тёмный эльф","Орк","Гном"]:
		for gender in ["male","female"]:
			var model:=Race.new()
			root.add_child(model)
			if not model.install(race,gender):
				fail("Failed race: "+race+" "+gender);return
			if model.skeleton.get_bone_count()!=65 or model.grip.bone_idx<0:
				fail("Invalid rig or weapon bone");return
			model.animate(.016,.06,.6)
			model.sync_weapon("")
			if model.grip.get_child_count()!=0:
				fail("Unarmed hero has visible weapon");return
			root.remove_child(model)
			model.free()
	var world=preload("res://ford/ford.tscn").instantiate()
	root.add_child(world)
	await process_frame
	if world.race_visual==null:
		fail("Actual game hero missing race visual");return
	if not world.hero.scale.is_equal_approx(Vector3.ONE):
		fail("Legacy race scaling distorts imported mesh");return
	if world.race_visual_key!=world.profile.race+":"+world.profile.gender:
		fail("Race does not match existing character");return
	for child in world.hero.get_children():
		if child==world.race_visual:continue
		if child is MeshInstance3D and child.visible:
			fail("Legacy mesh visible");return
		for mesh in child.find_children("*","MeshInstance3D",true,false):
			if mesh.visible:
				fail("Legacy mesh visible");return
	print("C3 RACE 0204 SMOKE TEST PASSED")
	quit(0)
''',encoding="utf-8")
print("C3 race 0204 asset and adapter integration complete")
