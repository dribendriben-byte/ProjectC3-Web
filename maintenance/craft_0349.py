"""Craft and spoil expansion, preserving existing save IDs and recipes."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(path,pairs):
    p=root/path;s=p.read_text(encoding="utf-8")
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f"{path}: expected one anchor {a[:100]!r}, got {s.count(a)}")
        s=s.replace(a,b,1)
    p.write_text(s,encoding="utf-8")
edit("project.godot",[('config/version="0.34.8-careers"','config/version="0.34.9-craft"')])
edit("field/loot.gd",[
 ('const FORGE_LEVEL={"sealring":14,','const FORGE_LEVEL={"thread":3,"leather":5,"steel":8,"gem":12,"bracer":5,"cuirass":8,"sealring":14,'),
 ('const ITEMS := {','''const ITEMS := {
	"fiber":["Грубое волокно","Материал",0],
	"bone":["Осколок кости","Материал",0],
	"iron_ore":["Железная руда","Материал",0],
	"rough_gem":["Неогранённый камень","Материал",0],
	"thread":["Прочная нить","Материал",0],
	"leather":["Выделанная кожа","Материал",0],
	"steel":["Стальная заготовка","Материал",0],
	"gem":["Огранённый камень","Материал",0],'''),
 ('const RECIPES={','''const RECIPES={
	"thread":{"fiber":3,"branch":1},
	"leather":{"hide":2,"resin":1},
	"steel":{"iron_ore":3,"slate":2},
	"gem":{"rough_gem":2,"mica":2},
	"bracer":{"thread":2,"bark":2,"branch":2},
	"cuirass":{"leather":2,"thread":2,"bone":3},
	"forge_sentinel":{"steel":4,"leather":3,"gem":1,"clinker":4},
	"forge_deep":{"steel":8,"leather":5,"gem":3,"claw":2},
	"forge_oath":{"steel":14,"leather":8,"gem":6,"clinker":12,"claw":3},'''),
 ('# resource, gear, independent chances, guaranteed adena range per level.','''const REFINED=["thread","leather","steel","gem"]
const CRAFT_FEE={"forge_sentinel":90,"forge_deep":180,"forge_oath":360}
const SPOIL_TABLE=[
	["fiber","resin",.26],
	["bone","fiber",.22],
	["iron_ore","rough_gem",.22],
	["bone","rough_gem",.55],
	["bone","fiber",.27],
	["bone","fiber",.30],
	["rough_gem","fiber",.20]
]

# The normal drop table is independent of marked remains.
static func spoil_reward(kind:int,mob_level:int,skill_rank:int,hero_level:int,collector:bool,rng:RandomNumberGenerator)->Dictionary:
	if kind<0 or kind>=TABLE.size():return {}
	# Avoid unlimited high-level farming of beginner monsters.
	if hero_level>mob_level+8:return {}
	var tier:=clampi(skill_rank,1,3)
	var spec:Array=SPOIL_TABLE[kind]
	var result:Dictionary={str(spec[0]):1}
	if tier>=2 and rng.randf()<.35+.15*float(tier-2):result[spec[0]]+=1
	if collector and rng.randf()<.35:result[spec[0]]+=1
	if rng.randf()<minf(.85,float(spec[2])+.10*float(tier-1)+(.12 if collector else 0.0)):
		result[spec[1]]=1
	# Preserve the original guaranteed species resource.
	result[TABLE[kind][0]]=int(result.get(TABLE[kind][0],0))+1
	return result

static func craft_output(id:String)->int:
	return 2 if id=="thread" else 1

static func craft_specialty(id:String)->String:
	if id=="forge_oath":return "Рунный кузнец"
	if id in ["forge_sentinel","forge_deep"]:return "Мастеровой"
	return ""

# resource, gear, independent chances, guaranteed adena range per level.'''),
 ('\tif kind==3:\n\t\tbag.hide=rng.randi_range(2,4)','''	# Low-rate ordinary material sources keep starter crafting available to all races.
	var raw:String=str(SPOIL_TABLE[kind][0])
	if rng.randf()<.12:bag[raw]=int(bag.get(raw,0))+1
	var secondary:String=str(SPOIL_TABLE[kind][1])
	if rng.randf()<.05:bag[secondary]=int(bag.get(secondary,0))+1
	if kind==3:
		bag.hide=rng.randi_range(2,4)'''),
])
# Preserve legacy crafting semantics and guard all inputs before mutation.
edit("field/careers.gd",[
 ('if slot in ["Материал","Расходник"] or level()<int(Loot.FORGE_LEVEL.get(id,1)):return false','if slot in ["Материал","Расходник"] or level()<(1 if id in ["bracer","cuirass"] else int(Loot.FORGE_LEVEL.get(id,1))):return false'),
 ('''func can_craft(id:String)->bool:
	if not Loot.RECIPES.has(id) or level()<int(Loot.FORGE_LEVEL[id]):return false
	for material in Loot.RECIPES[id]:
		if inventory.get(material,0)<Loot.RECIPES[id][material]:return false
	return true

func craft(id:String)->bool:
	if not can_craft(id):return false
	for material in Loot.RECIPES[id]:take_from_bag(material,Loot.RECIPES[id][material])
	inventory[id]=int(inventory.get(id,0))+1
	return true''','''func craft_allowed(id:String)->bool:
	var specialty:String=Loot.craft_specialty(id)
	if specialty=="Мастеровой":return first=="Мастеровой"
	if specialty=="Рунный кузнец":return second=="Рунный кузнец"
	return true

func can_craft(id:String)->bool:
	if not Loot.RECIPES.has(id) or level()<int(Loot.FORGE_LEVEL[id]) or not craft_allowed(id):return false
	if adena<int(Loot.CRAFT_FEE.get(id,0)):return false
	for material in Loot.RECIPES[id]:
		if inventory.get(material,0)<Loot.RECIPES[id][material]:return false
	return true

func craft(id:String)->bool:
	if not can_craft(id):return false
	for material in Loot.RECIPES[id]:take_from_bag(material,Loot.RECIPES[id][material])
	adena-=int(Loot.CRAFT_FEE.get(id,0))
	inventory[id]=int(inventory.get(id,0))+Loot.craft_output(id)
	return true'''),
])
edit("field/icon_library.gd",[
 ('return TEXTURES.get(id,TEXTURES.locked)','return TEXTURES.get({"fiber":"branch","bone":"fang","iron_ore":"slate","rough_gem":"mica","thread":"sinew","leather":"hide","steel":"slate","gem":"mica"}.get(id,id),TEXTURES.locked)'),
])
edit("ford/creature.gd",[
 ('var spoiled := false','var spoiled := false\nvar spoil_rank:=1'),
 ('hp=max_hp; spoiled=false; stun=0;','hp=max_hp; spoiled=false; spoil_rank=1; stun=0;'),
])
edit("ford/world.gd",[
 ('\t\tif sk.effect=="spoil" and target.spoiled:','''		if sk.effect=="spoil" and profile.level()>target.rank+8:
			hud.feed.text="Слишком слабая цель для спойла."
			return
		if sk.effect=="spoil" and target.spoiled:'''),
 ('\t\t\ttarget.spoiled=true','\t\t\ttarget.spoiled=true\n\t\t\ttarget.spoil_rank=rank'),
 ('''	if victim.spoiled:
		var stash:={"items":{str(Loot.TABLE[victim.kind][0]):1},"adena":0,"place":victim.flat(),"sweep_kind":victim.kind,"expires":Time.get_unix_time_from_system()+25.0}
		profile.ground_loot.append(stash)
		spawn_remains(stash)''','''	if victim.spoiled:
		var materials:=Loot.spoil_reward(victim.kind,victim.rank,victim.spoil_rank,profile.level(),profile.first=="Сборщик",rng)
		if not materials.is_empty():
			var stash:={"items":materials,"adena":0,"place":victim.flat(),"sweep_kind":victim.kind,"expires":Time.get_unix_time_from_system()+60.0}
			profile.ground_loot.append(stash)
			spawn_remains(stash)'''),
 ('hud.feed.text="Извлечено · %s. Подбери с земли."%Loot.ITEMS[drop.items.keys()[0]][0]','''var contents:=PackedStringArray()
	for id in drop.items:
		contents.append("%s ×%d"%[Loot.ITEMS[id][0],drop.items[id]])
	hud.feed.text="Извлечено: "+", ".join(contents)+". Подбери с земли."'''),
])
edit("field/village_ui.gd",[
 ('const SELL={"clinker":9,','const SELL={"fiber":2,"bone":3,"iron_ore":4,"rough_gem":5,"thread":3,"leather":10,"steel":12,"gem":12,"clinker":9,'),
 ('''	var recipes:=Loot.RECIPES.keys()
	recipes.sort_custom(func(a,b):return Loot.FORGE_LEVEL[a]<Loot.FORGE_LEVEL[b])
	for id in recipes:
		var bill:=PackedStringArray()
		for mat in Loot.RECIPES[id]:
			bill.append("%s %d/%d"%[Loot.ITEMS[mat][0],w.profile.inventory.get(mat,0),Loot.RECIPES[id][mat]])
		row(rows,"%s · ур. %d"%[Loot.ITEMS[id][0],Loot.FORGE_LEVEL[id]],id,"hammer",make_item.bind(id),w.profile.can_craft(id))
		rows.add_child(h.label("   "+", ".join(bill),14,h.GOLD))''','''	rows.add_child(h.label("Аден: %d · 100%% успех при наличии материалов"%w.profile.adena,16,h.GOLD))
	var recipes:=Loot.RECIPES.keys()
	recipes.sort_custom(func(a,b):return Loot.FORGE_LEVEL[a]<Loot.FORGE_LEVEL[b])
	for section in ["Переработка ресурсов","Экипировка","Кузнечные изделия"]:
		rows.add_child(h.label(section,18,h.GOLD))
		for id in recipes:
			var group:="Переработка ресурсов" if id in Loot.REFINED else ("Кузнечные изделия" if not Loot.craft_specialty(id).is_empty() else "Экипировка")
			if group!=section:continue
			var bill:=PackedStringArray()
			for mat in Loot.RECIPES[id]:
				bill.append("%s %d/%d"%[Loot.ITEMS[mat][0],w.profile.inventory.get(mat,0),Loot.RECIPES[id][mat]])
			var specialty:String=Loot.craft_specialty(id)
			var caption:="%s ×%d · ур. %d"%[Loot.ITEMS[id][0],Loot.craft_output(id),Loot.FORGE_LEVEL[id]]
			if not specialty.is_empty():caption+=" · "+specialty
			if Loot.CRAFT_FEE.has(id):caption+=" · %d аден"%Loot.CRAFT_FEE[id]
			row(rows,caption,id,"hammer",make_item.bind(id),w.profile.can_craft(id))
			var label:Label=h.label("   "+", ".join(bill),14,h.GOLD if w.profile.can_craft(id) else G.MUTED)
			label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
			rows.add_child(label)'''),
])
# Validate the full chain using actual Hero methods and JSON serialization.
edit("integration-tests/preview_test.gd",[
 ('\tprint("C3 V034 ONLINE PASS','''	var CraftLoot=preload("res://field/loot.gd")
	var craft_rng:=RandomNumberGenerator.new()
	craft_rng.seed=349
	var smith:=Hero.new()
	smith.race="Гном"
	smith.origin="Подгорный боец"
	smith.nickname="CraftTest"
	smith.grant_starter_gear()
	smith.total_xp=Hero.Experience.START[39]
	smith.adena=100000
	if CraftLoot.RECIPES.size()!=14:
		fail("Craft recipe count incorrect");return
	for kind in CraftLoot.TABLE.size():
		for skill_rank in [1,2,3]:
			var materials:Dictionary=CraftLoot.spoil_reward(kind,15,skill_rank,20,true,craft_rng)
			if materials.is_empty() or not materials.has(CraftLoot.TABLE[kind][0]) or not materials.has(CraftLoot.SPOIL_TABLE[kind][0]):
				fail("Spoil resources missing");return
			for id in materials:
				if not CraftLoot.ITEMS.has(id) or int(materials[id])<1:
					fail("Invalid spoil material");return
	if not CraftLoot.spoil_reward(0,1,3,20,true,craft_rng).is_empty():
		fail("Low level spoil restriction missing");return
	for id in CraftLoot.ITEMS:
		if CraftLoot.ITEMS[id][1]=="Материал":smith.inventory[id]=100
	if smith.can_craft("forge_sentinel") or not smith.promote("Мастеровой") or not smith.can_craft("forge_sentinel") or smith.can_craft("forge_oath") or not smith.promote("Рунный кузнец"):
		fail("Craft profession gate failed");return
	for id in CraftLoot.RECIPES:
		var before:Dictionary=smith.inventory.duplicate()
		var coins:=smith.adena
		if not smith.craft(id):
			fail("Craft failed: "+str(id));return
		if int(smith.inventory.get(id,0))!=int(before.get(id,0))+CraftLoot.craft_output(id) or smith.adena!=coins-int(CraftLoot.CRAFT_FEE.get(id,0)):
			fail("Craft output or fee wrong");return
		for mat in CraftLoot.RECIPES[id]:
			if int(smith.inventory.get(mat,0))!=int(before.get(mat,0))-int(CraftLoot.RECIPES[id][mat]):
				fail("Craft material deduction wrong");return
	smith.adena=0
	var unchanged:Dictionary=smith.inventory.duplicate()
	if smith.craft("forge_oath") or smith.inventory!=unchanged:
		fail("Unpaid craft mutated inventory");return
	smith.inventory.erase("fiber")
	unchanged=smith.inventory.duplicate()
	if smith.craft("thread") or smith.inventory!=unchanged:
		fail("Missing material mutated inventory");return
	if not smith.wear("forge_sentinel"):
		fail("Crafted weapon cannot equip");return
	var saved:Dictionary={"name":smith.nickname,"race":smith.race,"discipline":smith.origin,"look":smith.appearance,"state":JSON.parse_string(JSON.stringify(Codec.snapshot(smith)))}
	var recovered:=Codec.load_row(saved)
	if recovered==null or recovered.inventory!=smith.inventory or recovered.equipment!=smith.equipment:
		fail("Craft cloud roundtrip failed");return
	print("C3 CRAFT 0349 PASS: 14 recipes, profession gates, spoil tables, fees and cloud roundtrip")
	print("C3 V034 ONLINE PASS'''),
])
print("C3 0349 craft and spoil patch applied")
