"""C3 0.20.7: targeted gameplay/visual audit, additive to 0.20.6.
Inventory saves retain the historic total-owned ledger; bag displays only free units.
"""
from pathlib import Path
import sys,re,json
root=Path(sys.argv[1])
def edit(path,pairs):
    p=root/path;s=p.read_text(encoding="utf-8")
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f"{path}: expected 1 anchor, got {s.count(a)}: {a[:100]!r}")
        s=s.replace(a,b,1)
    p.write_text(s,encoding="utf-8")
def append(path,s):
    p=root/path;p.write_text(p.read_text(encoding="utf-8")+s,encoding="utf-8")
# Separate pants slot from boots; all starter gear is level 1 no grade.
p=root/"field/loot.gd"
s=p.read_text(encoding="utf-8")
a=s.index("const ITEMS :=");b=s.index("# resource",a)
items=json.loads(s[a+len("const ITEMS :="):b].strip())
items.update({
 "ng_pants":["Кожаные штаны новичка","Низ",3,"NG",1,85,"boots"],
 "ng_robe_top":["Туника ученика","Грудь",3,"NG",1,85,"chest"],
 "ng_robe_bottom":["Штаны ученика","Низ",2,"NG",1,65,"boots"],
 "ng_beginner_hammer":["Молот новичка","Оружие",5,"NG",1,95,"hammer"]})
s=s[:a]+"const ITEMS := "+json.dumps(items,ensure_ascii=False,indent=2)+"\n"+s[b:]
p.write_text(s,encoding="utf-8")
edit("field/careers.gd",[
 ('var equipment := {}','var equipment := {}\nvar starter_kit_received:=false'),
 ('for slot in ["Голова","Грудь","Запястья","Ноги","Щит","Кольцо","Спина"]:','for slot in ["Голова","Грудь","Низ","Запястья","Ноги","Щит","Кольцо","Спина"]:'),
 ('"soul_enabled","spirit_enabled","quests"]','"soul_enabled","spirit_enabled","quests","starter_kit_received"]'),
 ('muted = bool(file.get_value("hero","muted",false))','muted = bool(file.get_value("hero","muted",false))\n\t\tstarter_kit_received=bool(file.get_value("hero","starter_kit_received",false))'),
])
append("field/careers.gd",'''
# Existing saves count owned equipment and bag items together. A worn unit is
# reserved, so it cannot be shown, sold or consumed as a free bag item.
func bag_count(id:String)->int:
	return maxi(0,int(inventory.get(id,0))-int(equipment.values().has(id)))

func ensure_starter_kit()->bool:
	if starter_kit_received:return false
	if not TREE.has(race) or not TREE[race].has(origin):return false
	var weapon:="ng_staff" if mystic() else ("ng_beginner_hammer" if race=="Гном" else "ng_sword")
	var kit:Dictionary={"Грудь":"ng_robe_top" if mystic() else "ng_chest","Низ":"ng_robe_bottom" if mystic() else "ng_pants","Оружие":weapon}
	for slot in kit:
		if str(equipment.get(slot,""))!="":continue
		var id:String=kit[slot]
		if int(inventory.get(id,0))<1:inventory[id]=1
		equipment[slot]=id
	starter_kit_received=true
	return true
''')
p=root/"field/careers.gd";s=p.read_text(encoding="utf-8")
# Only an unequipped unit may be consumed by generic crafting transactions.
a=s.index("func consume_one(");b=s.find("\nfunc ",a+5);b=len(s) if b<0 else b
part=s[a:b].replace("inventory.get(id,0)<=0","bag_count(id)<=0")
s=s[:a]+part+s[b:];p.write_text(s,encoding="utf-8")
# Inventory layout: the existing eight slots stay in place; trousers below portrait.
p=root/"field/floating_panel.gd";s=p.read_text(encoding="utf-8")
s=s.replace('const SLOTS:=["Голова","Грудь","Запястья","Ноги","Оружие","Щит","Кольцо","Спина"]','const SLOTS:=["Голова","Грудь","Запястья","Ноги","Оружие","Щит","Кольцо","Спина","Низ"]')
s=s.replace("if hero.inventory.get(id,0)<=0: continue","if hero.bag_count(id)<=0: continue")
s=s.replace("hero.inventory[id]","hero.bag_count(id)").replace("hero.inventory[chosen]","hero.bag_count(chosen)")
s=s.replace('func gear_cell(i: int) -> Rect2:\n','func gear_cell(i: int) -> Rect2:\n\tif i==8:return Rect2(145,222,73,45)\n')
s=s.replace("for i in 8:","for i in SLOTS.size():").replace("for pt in SHAPES[i]:","for pt in SHAPES[3 if i==8 else i]:")
s=s.replace("portrait.size=Vector2(172,191)","portrait.size=Vector2(172,152)")
s=s.replace('if hero.equipment.values().has(id): line(r.position+Vector2(3,14),"◆",11,GOLD)','if false: line(r.position+Vector2(3,14),"◆",11,GOLD)')
s=s.replace('elif if false:', 'elif false:') # preserve possible elif from forge upgrade
# The bag never uses worn-only rows, and worn gear is taken off in the sheet.
p.write_text(s,encoding="utf-8")
p=root/"ford/world.gd";s=p.read_text(encoding="utf-8")
if s.count("\tspells=Skills.book(profile)")<1:raise RuntimeError("Missing profile startup")
s=s.replace("\tspells=Skills.book(profile)","\tvar c3_new_kit:bool=profile.ensure_starter_kit()\n\tspells=Skills.book(profile)",1)
# Keep existing save payload format, extending it with the one-time starter flag.
s=s.replace('profile.muted=bool(state.get("muted",false))','profile.muted=bool(state.get("muted",false))\n\tprofile.starter_kit_received=bool(state.get("starter_kit_received",false))',1)
m=re.search(r'(?m)^(\tfor key in \["first","second","total_xp"[^\n]*\]):\n\t\tstate\[key\]=profile.get\(key\)',s)
if not m:raise RuntimeError("Online save key list missing")
s=s[:m.start()]+m.group(0).replace("]:",',"starter_kit_received"]:',1)+s[m.end():]
s=s.replace('if profile.inventory.get(id,0)<1: continue','if profile.bag_count(id)<1: continue')
s=s.replace('if not catalog.has(key) or profile.inventory.get(id,0)<=0: return','if not catalog.has(key) or profile.bag_count(id)<=0: return')
# Two shared training targets are no longer instantiated. No server data erased.
old_raid='\tif not online_character.is_empty() and OS.has_feature("web"):\n\t\traid_view=preload("res://ford/raid_view.gd").new()\n\t\traid_view.configure(self)\n\t\tadd_child(raid_view)'
if s.count(old_raid)!=1:raise RuntimeError("Shared training target initialization anchor missing")
s=s.replace(old_raid,'\tif c3_new_kit:save_hero.call_deferred()',1)
# Movement retains target but cancels queued attack/click path when manually steered.
old='\tif not axis.is_zero_approx():\n\t\tclear_target()\n\t\tvar delta := axis.rotated(-yaw)*speed*dt'
new='''	if not axis.is_zero_approx():
		route.clear()
		pending=""
		collecting=null
		auto_enabled=false
		cursor.hide()
		var delta := axis.rotated(-yaw)*speed*dt'''
if s.count(old)!=1:raise RuntimeError("Manual movement anchor missing")
s=s.replace(old,new,1)
# Substep movement checks on thin obstacles; avoid snapping through a corner.
old='''		if ground.legal(actor+delta): actor+=delta
		elif ground.legal(actor+Vector2(delta.x,0)): actor.x+=delta.x
		elif ground.legal(actor+Vector2(0,delta.y)): actor.y+=delta.y'''
new='''		var steps:=maxi(1,ceili(delta.length()/.10))
		var slice_:=delta/float(steps)
		for i in steps:
			if ground.legal(actor+slice_):actor+=slice_
			elif ground.legal(actor+Vector2(slice_.x,0)):actor.x+=slice_.x
			elif ground.legal(actor+Vector2(0,slice_.y)):actor.y+=slice_.y'''
if s.count(old)!=1:raise RuntimeError("Movement collision anchor missing")
s=s.replace(old,new,1)
s=s.replace('if moving and motion.length()>.008:\n\t\theading=atan2(motion.x,motion.y)','if moving and motion.length()>.008 and (swing<=0 or not axis.is_zero_approx()):\n\t\theading=atan2(motion.x,motion.y)',1)
# Upgrade NPCs using the same imported rig; labels, interactions and coordinates
# remain on the legacy root. Preserve the root if asset loading fails.
for a,b in [
 ('Looks.fit(npc,race,"male",ix%4)','Looks.fit(npc,race,"male",ix%4)\n\t\t\tupgrade_npc_visual(npc,race,"male")'),
 ('Looks.fit(merchant,"Человек","female",1)','Looks.fit(merchant,"Человек","female",1)\n\tupgrade_npc_visual(merchant,"Человек","female")'),
 ('Looks.fit(smith,"Гном","male",2)','Looks.fit(smith,"Гном","male",2)\n\tupgrade_npc_visual(smith,"Гном","male")'),
 ('Looks.fit(npc,entry[4],"female" if entry[0]=="scout" else "male",1)','Looks.fit(npc,entry[4],"female" if entry[0]=="scout" else "male",1)\n\t\tupgrade_npc_visual(npc,entry[4],"female" if entry[0]=="scout" else "male")'),
 ('Looks.fit(avatar,str(row.get("race","Человек")),"male",0)','Looks.fit(avatar,str(row.get("race","Человек")),"male",0)\n\t\t\t\t\tupgrade_npc_visual(avatar,str(row.get("race","Человек")),"male")')]:
    if s.count(a)!=1:raise RuntimeError("NPC anchor missing: "+a)
    s=s.replace(a,b,1)
s=s.replace('race_visual.sync_weapon(str(profile.equipment.get("Оружие","")))','race_visual.sync_weapon(str(profile.equipment.get("Оружие","")))\n\trace_visual.sync_outfit(profile.equipment)',1) if False else s
# Sync visible starter armour on existing skin rig. The signature changes only
# when equipment changes, so per-frame refresh doesn't allocate new meshes.
s=s.replace('\t\trace_visual.sync_weapon(str(profile.equipment.get("Оружие","")))','\t\trace_visual.sync_weapon(str(profile.equipment.get("Оружие","")))\n\t\trace_visual.sync_outfit(profile.equipment)')
s=s.replace('\n\trace_visual.sync_weapon(str(profile.equipment.get("Оружие","")))','\n\trace_visual.sync_weapon(str(profile.equipment.get("Оружие","")))\n\trace_visual.sync_outfit(profile.equipment)',1)
s+='''
func upgrade_npc_visual(model:Node3D,race:String,gender:String)->void:
	var visual:=preload("res://ford/race_visual.gd").new()
	visual.name="C3NPCVisual"
	if not visual.install(race,gender):
		visual.free()
		return
	model.scale=Vector3.ONE
	model.add_child(visual)
	hide_legacy_race_meshes(model,visual)
	var gear:Dictionary={"Грудь":"ng_chest","Низ":"ng_pants"}
	visual.sync_outfit(gear)
'''
p.write_text(s,encoding="utf-8")
# Replace old character-sheet mannequin with the new model too.
p=root/"field/floating_panel.gd";s=p.read_text(encoding="utf-8")
old='''		preload("res://ford/looks.gd").fit(figure,hero.race,hero.gender,hero.appearance)
		Dress.fit(figure,hero.equipment)'''
if s.count(old)==1:
    s=s.replace(old,'''		var old:=figure.get_node_or_null("PortraitRace")
		if old!=null:figure.remove_child(old);old.queue_free()
		var visual=load("res://ford/race_visual.gd").new()
		visual.name="PortraitRace"
		if visual.install(hero.race,hero.gender):
			figure.scale=Vector3.ONE
			figure.add_child(visual)
			for child in figure.get_children():
				if child==visual:continue
				if child is MeshInstance3D:child.hide()
				for mesh in child.find_children("*","MeshInstance3D",true,false):mesh.hide()
			visual.sync_weapon(str(hero.equipment.get("Оружие","")))
			visual.sync_outfit(hero.equipment)
		else:
			visual.free()
			preload("res://ford/looks.gd").fit(figure,hero.race,hero.gender,hero.appearance)
			Dress.fit(figure,hero.equipment)''')
else:raise RuntimeError("Portrait refresh anchor missing")
p.write_text(s,encoding="utf-8")
# Equipment layers on a skinned model: use bone-aligned material panels, not a
# second character body. Mesh lengths scale with actual rig, including dwarves.
append("ford/race_visual.gd",'''
var outfit_key:=""
var outfit_layers:Array[Node3D]=[]

func sync_outfit(gear:Dictionary)->void:
	var key:=str(gear.get("Грудь",""))+"|"+str(gear.get("Низ",""))
	if key==outfit_key or skeleton==null:return
	outfit_key=key
	for node in outfit_layers:
		if is_instance_valid(node):
			node.get_parent().remove_child(node)
			node.queue_free()
	outfit_layers.clear()
	# Existing rig texture is the base cloth. Tint only actual armour panels,
	# and fit them to the skeleton's world-rest width/height.
	var chest:String=gear.get("Грудь","")
	var pants:String=gear.get("Низ","")
	if chest!="":
		var color:=Color("#6a5741") if chest!="ng_robe_top" else Color("#485d65")
		if Loot.ITEMS.has(chest) and Loot.ITEMS[chest][3]!="NG":color=Loot.grade_color(chest).darkened(.32)
		add_gear_panel("spine_03","spine_01",color,.58,.30)
	if pants!="":
		var color:=Color("#52483b") if pants!="ng_robe_bottom" else Color("#3f505d")
		add_gear_panel("thigh_l","calf_l",color,.46,.43)
		add_gear_panel("thigh_r","calf_r",color,.46,.43)

func add_gear_panel(bone:String,end_bone:String,color:Color,width_ratio:float,depth_ratio:float)->void:
	var ix:=skeleton.find_bone(bone)
	var end:=skeleton.find_bone(end_bone)
	if ix<0 or end<0:return
	var rest:=skeleton.get_bone_global_rest(ix)
	var tip:=skeleton.get_bone_global_rest(end).origin
	var height:=rest.origin.distance_to(tip)
	if height<.05 or height>2.0:return
	var attach:=BoneAttachment3D.new()
	skeleton.add_child(attach)
	attach.bone_idx=ix
	outfit_layers.append(attach)
	var world_pose:=Transform3D(Basis.IDENTITY,(rest.origin+tip)*.5)
	var panel:=Looks.piece(attach,Vector3.ZERO,Vector3(height*width_ratio,height*.78,height*depth_ratio),color,true)
	var dimensions:=panel.scale
	panel.transform=rest.affine_inverse()*world_pose
	panel.scale=dimensions
''')
# Shape and material changes on mobs preserve their behaviour and navigation.
p=root/"ford/creature.gd";s=p.read_text(encoding="utf-8")
s=s.replace('var navigation\n','var navigation\nvar visual_bob:=0.0\nvar visual_strike:=0.0\n')
s=s.replace('for limb in limbs: contacts.append(limb.position)','polish_monster()\n\tfor limb in limbs: contacts.append(limb.position)')
s=s.replace('torso.scale=Vector3.ONE*(1.0+.045*hit_flash/.16)','torso.scale=Vector3.ONE') # no squash/stretch when hit
s=s.replace('torso.rotation.x=-.29*sin(PI*swing/.35) if swing>0 else .04*walking','visual_strike=lerpf(visual_strike,-.23*sin(PI*swing/.35) if swing>0 else .025*walking,1-exp(-12*dt))\n\ttorso.rotation.x=visual_strike')
s=s.replace('torso.position.y=.024*sin(phase*2.1)+walking*.045*absf(sin(cycle))','visual_bob=lerpf(visual_bob,.012*sin(phase*2.1)+walking*.035*absf(sin(cycle)),1-exp(-12*dt))\n\ttorso.position.y=visual_bob')
s+='''
static var surface_maps:Dictionary={}

func detail_map(type_:int)->NoiseTexture2D:
	if surface_maps.has(type_):return surface_maps[type_]
	var noise:=FastNoiseLite.new()
	noise.seed=112+type_*97
	noise.frequency=.14 if type_==1 else .085
	var ramp:=Gradient.new()
	ramp.set_color(0,Color(.52,.48,.43))
	ramp.set_color(1,Color(.98,.96,.91))
	var texture:=NoiseTexture2D.new()
	texture.width=128
	texture.height=128
	texture.seamless=true
	texture.noise=noise
	texture.color_ramp=ramp
	surface_maps[type_]=texture
	return texture

func polish_monster()->void:
	var texture:=detail_map(kind)
	# Rootlings retain their authored bark silhouette; wolves and slate beasts
	# get smoother surface meshes, textured material and less blocky joints.
	for n in find_children("*","MeshInstance3D",true,false):
		var part:MeshInstance3D=n
		if part.mesh==null:continue
		if part.mesh is SphereMesh:
			var smooth:=part.mesh.duplicate() as SphereMesh
			smooth.radial_segments=16
			smooth.rings=8
			part.mesh=smooth
		for i in part.mesh.get_surface_count():
			var source=part.get_active_material(i)
			if not source is StandardMaterial3D:continue
			var material:=source.duplicate() as StandardMaterial3D
			material.roughness=.94
			if material.albedo_color.get_luminance()>.19 and material.albedo_texture==null:
				material.albedo_texture=texture
				material.uv1_triplanar=true
				material.uv1_scale=Vector3(2.5,2.5,2.5)
			part.set_surface_override_material(i,material)
	if kind==1:
		# Raised muzzle, neck ruff and haunches improve the wolf silhouette.
		var fur:=Color("#81796d")
		Looks.piece(torso,Vector3(0,.73,.32),Vector3(.60,.66,.65),fur,true)
		Looks.piece(torso,Vector3(0,.85,.88),Vector3(.30,.24,.46),Color("#635b50"),true)
		Looks.piece(torso,Vector3(0,.78,1.12),Vector3(.15,.10,.11),Color("#292620"),true)
		for i in limbs.size():
			Looks.piece(limbs[i],Vector3(0,-.47,.045),Vector3(.20,.14,.27),fur.darkened(.18),true)
	elif kind==2:
		# Layered stone plates, rather than a single plastic slab.
		for side in [-1,1]:
			Looks.piece(torso,Vector3(side*.42,1.27,.02),Vector3(.45,.39,.49),Color("#77766d"),true)
			Looks.piece(torso,Vector3(side*.24,1.08,.36),Vector3(.30,.37,.15),Color("#686c67"),true)
'''
p.write_text(s,encoding="utf-8")
# Grass should be fine blades, not large floating green cones.
p=root/"ford/world.gd";s=p.read_text(encoding="utf-8")
s=s.replace('mesh.size=Vector3(.16,.42,.08)','mesh.size=Vector3(.045,.19,.035)')
s=s.replace('Vector3.UP*.19*sc','Vector3.UP*.08*sc')
s=s.replace('Color("#819657")','Color("#71874e")')
p.write_text(s,encoding="utf-8")
# Actual starter inventory and equipment checks for all 9 classes.
(root/"audit_0207_test.gd").write_text('''extends SceneTree
const Hero=preload("res://field/careers.gd")
const Loot=preload("res://field/loot.gd")
func _initialize()->void:
	call_deferred("run_test")
func fail(message:String)->void:
	push_error(message)
	quit(1)
func run_test()->void:
	var checked:=0
	for race in Hero.TREE:
		for origin in Hero.TREE[race]:
			var h:=Hero.new()
			h.race=race
			h.origin=origin
			if not h.ensure_starter_kit() or h.equipment.size()!=3:
				fail("Missing starter kit "+race+" "+origin);return
			for slot in ["Грудь","Низ","Оружие"]:
				var id:String=h.equipment.get(slot,"")
				if not Loot.ITEMS.has(id) or Loot.ITEMS[id][3]!="NG" or Loot.requirement(id)!=1 or h.bag_count(id)!=0:
					fail("Invalid starter item "+slot);return
			var weapon:String=h.equipment["Оружие"]
			if h.sell_item(weapon) or h.consume_one(weapon):
				fail("Equipped item was removed from ownership");return
			if not h.toggle_item(weapon) or h.bag_count(weapon)!=1 or h.equipment.has("Оружие"):
				fail("Unequip did not return to bag");return
			if h.ensure_starter_kit() or not h.toggle_item(weapon) or h.bag_count(weapon)!=0:
				fail("Starter duplicated or equip did not reserve item");return
			h.inventory[weapon]=2
			if h.bag_count(weapon)!=1:
				fail("Spare item hidden");return
			checked+=1
	if checked!=9:fail("Wrong starting class count");return
	var w=preload("res://ford/ford.tscn").instantiate()
	root.add_child(w)
	await process_frame
	if w.raid_view!=null:
		fail("Training targets still active");return
	if w.profile.equipment.get("Оружие","")=="":
		fail("Game player lacks starter weapon");return
	if w.race_visual==null or not w.hero.scale.is_equal_approx(Vector3.ONE):
		fail("Imported hero distortion");return
	for npc in w.trainers+w.quest_npcs+[w.merchant,w.smith]:
		if npc.get_node_or_null("C3NPCVisual")==null:
			fail("NPC visual not replaced");return
	print("C3 AUDIT 0207 PASS: nine starting classes, bag, equipment, NPCs and training targets")
	quit(0)
''',encoding="utf-8")
print("C3 0207 gameplay and visual audit patch applied")
