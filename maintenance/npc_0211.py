"""C3 0.21.1: role-specific NPC outfits and independent relaxed idle animations.
Additive to tested 0.21.0. No changes to character saves, NPC dialogue or balance.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(path,pairs):
    p=root/path;s=p.read_text(encoding="utf-8")
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f"{path}: {s.count(a)} occurrences of {a[:100]!r}")
        s=s.replace(a,b,1)
    p.write_text(s,encoding="utf-8")

(root/"ford/npc_style.gd").write_text('''extends RefCounted
# Distinct palettes and equipment per role. Trainer accents vary by discipline.
const PRESETS={
	"smith":["#493b31","#292c30","ng_beginner_hammer","work"],
	"merchant":["#8f503c","#574044","","civil"],
	"guard":["#435b72","#353e4a","ng_sword","guard"],
	"captain":["#842f39","#3f3949","ng_sword","guard"],
	"scout":["#536a44","#414c36","ng_bow","civil"],
	"miner":["#8b7652","#514a40","ng_beginner_hammer","work"],
	"warrior":["#6e4937","#42424b","ng_sword","guard"],
	"mage":["#584e80","#3d365d","ng_staff","civil"],
	"villager":["#82704c","#524a3d","","civil"],
	"visitor":["#5d6d6b","#41474a","","civil"]
}
const ACCENTS:=["#b69770","#6c9b8e","#8493b9","#a47b66","#a0a273","#8f7eaa","#b6a68b","#728c9e","#9e8c72"]
const HAIR:=["#bda28b","#8a6952","#b8b8b2","#d3b17a"]
const EYES:=["#8eb5b0","#a4a5c9","#b9a078","#8faca2"]
const SKIN:=["#fff8ef","#e5d5c4","#f0e3dc","#dec9b6"]
static func palette(role:String,variant:int)->Array:
	var p:Array=PRESETS.get(role,PRESETS.villager)
	var top:=Color(p[0])
	var bottom:=Color(p[1])
	if role in ["warrior","mage","visitor","villager"]:
		var accent:=Color(ACCENTS[posmod(variant,ACCENTS.size())])
		top=top.lerp(accent,.38)
		bottom=bottom.lerp(accent,.13)
	return [top,bottom,p[2],p[3]]

static func tint_mesh(part:MeshInstance3D,color:Color,roughness:float)->void:
	if part.mesh==null:return
	for i in part.mesh.get_surface_count():
		var source=part.get_active_material(i)
		if not source is StandardMaterial3D:continue
		var material:=source.duplicate() as StandardMaterial3D
		material.albedo_color=color
		material.roughness=roughness
		part.set_surface_override_material(i,material)

static func complexion(body:Node3D,variant:int)->void:
	var i:=posmod(variant,4)
	for child in body.find_children("*","MeshInstance3D",true,false):
		var part:MeshInstance3D=child
		var label:=str(part.name).to_lower()
		if label.contains("c3gear"):continue
		if label.contains("hair"):tint_mesh(part,Color(HAIR[i]),.88)
		elif label.contains("eyes"):tint_mesh(part,Color(EYES[i]),.52)
		elif label.contains("body"):tint_mesh(part,Color(SKIN[i]),.83)

# Aim the upper arm toward a downward vector in the actual rig rest space,
# rather than guessing the direction/sign of a rotation around the world Z axis.
static func relaxed_arm(rig:Skeleton3D,side:String,forward:float,spread:float)->Quaternion:
	var ix:=rig.find_bone("upperarm_"+side)
	var elbow:=rig.find_bone("lowerarm_"+side)
	if ix<0 or elbow<0:return Quaternion.IDENTITY
	var rest:=rig.get_bone_global_rest(ix)
	var local_direction:=rig.get_bone_rest(elbow).origin.normalized()
	var outward:=rest.origin.x-rig.get_bone_global_rest(rig.find_bone("spine_03")).origin.x
	var sign_:float=1.0 if outward>=0.0 else -1.0
	var down:=Vector3(sign_*spread,-1.0,forward).normalized()
	var local_goal:Vector3=rest.basis.orthonormalized().inverse()*down
	var base:=rig.get_bone_rest(ix).basis.orthonormalized().get_rotation_quaternion()
	return (base*Quaternion(local_direction,local_goal.normalized())).normalized()

static func idle(owner_:Node3D,rig:Skeleton3D,stance:String)->Animation:
	var anim:=Animation.new()
	anim.length=3.6 if stance=="guard" else 4.2
	anim.loop_mode=Animation.LOOP_LINEAR
	var path:=str(owner_.get_path_to(rig))
	for joint in ["upperarm_l","upperarm_r","lowerarm_l","lowerarm_r","spine_03"]:
		var ix:=rig.find_bone(joint)
		if ix<0:continue
		var track:=anim.add_track(Animation.TYPE_ROTATION_3D)
		anim.track_set_path(track,NodePath(path+":"+joint))
		var rest:=rig.get_bone_rest(ix).basis.orthonormalized().get_rotation_quaternion()
		var axis_map:=rig.get_bone_global_rest(ix).basis.orthonormalized().inverse()
		for frame in 25:
			var t:=float(frame)/24.0
			var wave:=sin(TAU*t)
			var q:=rest
			if joint.begins_with("upperarm_"):
				var side:String=str(joint).right(1)
				var forward:=.05 if stance=="guard" else (.18 if stance=="work" else .09)
				var spread:=.20 if stance=="guard" else .13
				if side=="r" and stance=="work":forward=.31
				q=relaxed_arm(rig,side,forward+.022*wave,spread)
			elif joint.begins_with("lowerarm_"):
				# Gentle elbow flex; stay close to the relaxed authored rest.
				q=(rest*Quaternion((axis_map*Vector3.RIGHT).normalized(),-.10-.025*wave)).normalized()
			else:
				q=(rest*Quaternion((axis_map*Vector3.UP).normalized(),.025*wave)).normalized()
			anim.rotation_track_insert_key(track,t*anim.length,q)
	return anim
''',encoding="utf-8")

p=root/"ford/race_visual.gd";s=p.read_text(encoding="utf-8")
s+='''
const NPCStyle=preload("res://ford/npc_style.gd")
var npc_role:=""
var npc_variant:=0
var npc_palette:Array=[]
var appearance_variant:=-1

func _ready()->void:
	# install() is also called before this node enters the scene tree.
	# Evaluate again after the AnimationPlayer can resolve its skeleton paths.
	set_process(false)
	if clip_player!=null:clip_player.advance(0.0)

func configure_appearance(style:int)->void:
	if body==null or appearance_variant==style:return
	appearance_variant=style
	NPCStyle.complexion(body,style)

func configure_npc(role:String,variant:int)->void:
	if clip_player==null or skeleton==null:return
	npc_role=role
	npc_variant=variant
	npc_palette=NPCStyle.palette(role,variant)
	configure_appearance(variant)
	var robe:=role in ["mage","merchant"]
	sync_outfit({"Грудь":"ng_robe_top" if robe else "ng_chest","Низ":"ng_robe_bottom" if robe else "ng_pants"})
	for entry in [["C3GearTop",0],["C3GearBottom",1]]:
		for child in body.find_children(str(entry[0])+"*","MeshInstance3D",true,false):
			NPCStyle.tint_mesh(child,npc_palette[entry[1]],.94 if robe else .83)
	sync_weapon(str(npc_palette[2]))
	var lib:=AnimationLibrary.new()
	lib.add_animation("idle",NPCStyle.idle(self,skeleton,str(npc_palette[3])))
	clip_player.stop()
	clip_player.add_animation_library("npc",lib)
	clip_player.play("npc/idle")
	clip_player.advance(0.0)
	clip_player.seek(fposmod(float(variant)*.37,clip_player.current_animation_length),true)
	set_process(true)
	apply_npc_accessory()

func apply_npc_accessory()->void:
	# Small role props follow the spine, without touching collision geometry.
	if npc_role not in ["smith","merchant","captain","guard","mage","miner"]:return
	var ix:=skeleton.find_bone("spine_03")
	if ix<0:return
	var rest:=skeleton.get_bone_global_rest(ix)
	var attach:=BoneAttachment3D.new()
	attach.name="RoleAccessory"
	skeleton.add_child(attach)
	attach.bone_idx=ix
	var layer:=Node3D.new()
	attach.add_child(layer)
	# Convert from rig rest coordinates into the attachment's local frame.
	layer.transform=Transform3D(rest.basis.orthonormalized().inverse(),Vector3.ZERO)
	var torso_length:=.32
	var neck:=skeleton.find_bone("neck_01")
	if neck>=0:torso_length=clampf(rest.origin.distance_to(skeleton.get_bone_global_rest(neck).origin),.20,.40)
	if npc_role=="smith":
		Looks.piece(layer,Vector3(0,-torso_length*.75,.14),Vector3(torso_length*.85,torso_length*1.55,.045),Color("#49362a"))
	elif npc_role in ["guard","captain"]:
		for side in [-1,1]:
			Looks.piece(layer,Vector3(side*torso_length*.60,.035,0),Vector3(.17,.085,.17),Color("#9ba5a4") if npc_role=="guard" else Color("#b9a270"),true)
	elif npc_role=="mage":
		Looks.piece(layer,Vector3(0,-.025,.145),Vector3(.070,.085,.035),Color("#bfa96b"),true)
	else:
		Looks.piece(layer,Vector3(torso_length*.66,-torso_length*.86,.045),Vector3(.15,.19,.11),Color("#795334"),true)

func _process(dt:float)->void:
	if npc_role.is_empty() or clip_player==null or not is_visible_in_tree():return
	# Manual AnimationPlayers for NPCs have their own process loop. No duplicate
	# advance on the player rig and no animation work on hidden region NPCs.
	var camera:=get_viewport().get_camera_3d()
	if camera!=null and global_position.distance_squared_to(camera.global_position)>42.0*42.0:return
	clip_player.advance(dt)
'''
p.write_text(s,encoding="utf-8")
p=root/"ford/world.gd";s=p.read_text(encoding="utf-8")
def replace(a,b):
    global s
    if s.count(a)!=1:raise RuntimeError("NPC integration anchor "+a)
    s=s.replace(a,b,1)
replace('upgrade_npc_visual(npc,race,"male")','upgrade_npc_visual(npc,race,"male","mage" if str(discipline).begins_with("Ученик") else "warrior",ix)')
replace('upgrade_npc_visual(merchant,"Человек","female")','upgrade_npc_visual(merchant,"Человек","female","merchant",2)')
replace('upgrade_npc_visual(smith,"Гном","male")','upgrade_npc_visual(smith,"Гном","male","smith",1)')
replace('upgrade_npc_visual(npc,entry[4],"female" if entry[0]=="scout" else "male")','upgrade_npc_visual(npc,entry[4],"female" if entry[0]=="scout" else "male",str(entry[0]),["guard","scout","captain","miner"].find(entry[0]))')
# Remote avatars keep their existing equipment policy; only apply a relaxed
# visual stance, never give them an invented weapon.
replace('upgrade_npc_visual(avatar,str(row.get("race","Человек")),"male")','upgrade_npc_visual(avatar,str(row.get("race","Человек")),"male","visitor",posmod(str(row.get("id","")).hash(),9))')
replace('func upgrade_npc_visual(model:Node3D,race:String,gender:String)->void:','func upgrade_npc_visual(model:Node3D,race:String,gender:String,role:String="villager",variant:int=0)->void:')
replace('var gear:Dictionary={"Грудь":"ng_chest","Низ":"ng_pants"}\n\tvisual.sync_outfit(gear)','visual.configure_npc(role,variant)')
replace('race_visual_key=key\n\thide_legacy_race_meshes(hero,race_visual)','race_visual_key=key\n\trace_visual.configure_appearance(profile.appearance)\n\thide_legacy_race_meshes(hero,race_visual)')
p.write_text(s,encoding="utf-8")
edit("field/floating_panel.gd",[
 ('visual.sync_weapon(str(hero.equipment.get("Оружие","")))','visual.configure_appearance(hero.appearance)\n\t\t\tvisual.sync_weapon(str(hero.equipment.get("Оружие","")))'),
])
# Verify actual arm geometry, not merely the name of the animation.
(root/"npc_0211_test.gd").write_text('''extends SceneTree
const Race=preload("res://ford/race_visual.gd")
const Style=preload("res://ford/npc_style.gd")
func _initialize()->void:
	call_deferred("check")
func fail(message:String)->void:
	push_error(message)
	quit(1)
func check()->void:
	var count:=0
	for race in ["Человек","Эльф","Тёмный эльф","Орк","Гном"]:
		for gender in ["male","female"]:
			var v:=Race.new()
			root.add_child(v)
			if not v.install(race,gender):
				fail("NPC rig missing");return
			v.configure_npc("guard",count)
			v.clip_player.seek(.5,true)
			v.skeleton.force_update_all_bone_transforms()
			for side in ["l","r"]:
				var shoulder:=v.skeleton.find_bone("upperarm_"+side)
				var elbow:=v.skeleton.find_bone("lowerarm_"+side)
				var direction:Vector3=(v.skeleton.get_bone_global_pose(elbow).origin-v.skeleton.get_bone_global_pose(shoulder).origin).normalized()
				if direction.y>-.72:
					fail("NPC shoulder remains raised: "+race+" "+gender+" "+side+" "+str(direction));return
			var before:=v.clip_player.current_animation_position
			v._process(.12)
			if is_equal_approx(before,v.clip_player.current_animation_position):
				fail("NPC idle does not advance");return
			v.hide()
			before=v.clip_player.current_animation_position
			v._process(.12)
			if not is_equal_approx(before,v.clip_player.current_animation_position):
				fail("Hidden NPC animation still advancing");return
			v.free()
			count+=1
	var w=preload("res://ford/ford.tscn").instantiate()
	root.add_child(w)
	await process_frame
	var palettes:Dictionary={}
	var roles:Dictionary={}
	for npc in w.trainers+w.quest_npcs+[w.merchant,w.smith]:
		var v=npc.get_node_or_null("C3NPCVisual")
		if v==null or v.npc_role.is_empty() or not v.is_processing():
			fail("World NPC idle/style missing");return
		if v.clip_player.current_animation!="npc/idle":
			fail("World NPC incorrect active animation");return
		palettes[str(v.npc_palette[0])+"|"+str(v.npc_palette[1])]=true
		roles[v.npc_role]=true
	if palettes.size()<8 or not roles.has("smith") or not roles.has("merchant") or not roles.has("guard") or not roles.has("mage"):
		fail("NPC outfits not varied");return
	print("C3 NPC 0211 PASS: ten relaxed rigs, %d role palettes, %d roles" % [palettes.size(),roles.size()])
	quit(0)
''',encoding="utf-8")
print("C3 0211 independent NPC idle and role outfits applied")
