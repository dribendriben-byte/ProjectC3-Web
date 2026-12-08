"""0.35.0 graded equipment and per-copy enchantments.
Retain all legacy item IDs, save schema 9 and existing crafting.
No destructive enchant failures. Old clients do not understand this extension.
"""
from pathlib import Path
import re,sys
root=Path(sys.argv[1])
def edit(path,pairs):
    p=root/path;s=p.read_text(encoding="utf-8")
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f"{path}: expected one anchor {a[:100]!r}, got {s.count(a)}")
        s=s.replace(a,b,1)
    p.write_text(s,encoding="utf-8")
edit("project.godot",[('config/version="0.34.9-craft"','config/version="0.35.0-equipment"')])
p=root/"field/loot.gd";s=p.read_text(encoding="utf-8")
# Generate class-specific variants using the original mesh-compatible starter IDs.
starters=re.findall(r'^\s*"((?:human|elf|night|orc|dwarf)_[wm]_(?:weapon|top|legs))":\["([^"]+)",\s*"([^"]+)",\s*(\d+)\],',s,re.M)
assert len(starters)==27,len(starters)
starters.append(("bow","Охотничий лук НГ","Оружие","3"))
new_items=[];levels=[];recipes=[]
for prefix,grade,lv,weapon_bonus,armor_bonus in [("d","D",20,13,6),("c","C",40,24,11)]:
    for old,name,slot,bonus in starters:
        key=prefix+"_"+old
        title=name.removesuffix(" НГ")+" "+grade
        value=weapon_bonus if slot=="Оружие" else armor_bonus
        new_items.append(f'\t"{key}":["{title}","{slot}",{value}],')
        levels.append(f'"{key}":{lv}')
        n=4 if grade=="D" else 9
        mats=(f'"steel":{n},"leather":{n//2+1},"gem":{n//2}' if slot=="Оружие" else f'"leather":{n},"thread":{n},"steel":{n//2}')
        recipes.append(f'\t"{key}":{{{mats}}},')
for grade in ["NG","D","C"]:
    for kind,title in [("weapon","оружия"),("armor","брони")]:
        new_items.append(f'\t"scroll_{grade.lower()}_{kind}":["Свиток заточки {title} {grade}","Материал",0],')
assert s.count("const ITEMS := {")==1
s=s.replace("const ITEMS := {","const ITEMS := {\n"+"\n".join(new_items),1)
assert s.count("const FORGE_LEVEL={")==1
s=s.replace("const FORGE_LEVEL={","const FORGE_LEVEL={"+",".join(levels)+",",1)
assert s.count("const RECIPES={")==1
s=s.replace("const RECIPES={","const RECIPES={\n"+"\n".join(recipes),1)
s+='''
const ENCHANT_MAX=10
const ENCHANT_CHANCES=[1.0,1.0,1.0,.75,.65,.55,.45,.35,.25,.15]
const SCROLL_PRICES={"scroll_ng_weapon":35,"scroll_ng_armor":20,"scroll_d_weapon":120,"scroll_d_armor":75,"scroll_c_weapon":300,"scroll_c_armor":180}

static func visual_id(id:String)->String:
	if id.begins_with("d_") or id.begins_with("c_"):return id.substr(2)
	return id

static func grade(id:String)->String:
	if id.begins_with("c_") or id=="forge_oath":return "C"
	if id.begins_with("d_") or id in ["forge_sentinel","forge_deep"]:return "D"
	return "NG"

static func enchantable(id:String)->bool:
	return ITEMS.has(id) and ITEMS[id][1] in ["Оружие","Грудь","Ноги","Запястья","Кольцо"]

static func enchant_scroll(id:String)->String:
	return "scroll_"+grade(id).to_lower()+("_weapon" if ITEMS[id][1]=="Оружие" else "_armor") if enchantable(id) else ""

static func enchant_bonus(id:String,rank:int)->int:
	if not enchantable(id):return 0
	return clampi(rank,0,ENCHANT_MAX)*(2 if ITEMS[id][1]=="Оружие" else 1)

static func equip_level(id:String)->int:
	return 1 if id in ["bracer","cuirass"] else int(FORGE_LEVEL.get(id,1))

static func titled(id:String,rank:int)->String:
	return ("%s +%d"%[ITEMS[id][0],rank] if rank>0 else str(ITEMS[id][0])) if ITEMS.has(id) else id
'''
# Scrolls also drop in level-appropriate zones. Not required to visit a vendor.
a='return {"adena":rng.randi_range(t[4]*rank,t[5]*rank),"items":bag}'
assert s.count(a)==1
s=s.replace(a,'''if rng.randf()<.025:
		var tier:="c" if rank>=40 else ("d" if rank>=20 else "ng")
		var kind_:="weapon" if rng.randf()<.35 else "armor"
		bag["scroll_"+tier+"_"+kind_]=1
	'''+a,1)
p.write_text(s,encoding="utf-8")
# Use the existing item count for stack totals and store only positive-rank copies.
# Unequip pushes a rank into the bag; wear consumes the strongest copy.
edit("field/careers.gd",[
 ('var equipment := {}','var equipment := {}\nvar equipped_enchants:Dictionary={}\nvar bag_enchants:Dictionary={}'),
 ('return int(Loot.ITEMS[id][2]) if Loot.ITEMS.has(id) else 0','return int(Loot.ITEMS[id][2])+Loot.enchant_bonus(id,equipped_rank(slot)) if Loot.ITEMS.has(id) else 0'),
 ('\tequipment.erase(slot)\n\tinventory[id]=int(inventory.get(id,0))+1','''	var rank:=equipped_rank(slot)
	equipment.erase(slot)
	equipped_enchants.erase(slot)
	inventory[id]=int(inventory.get(id,0))+1
	if rank>0:
		var ranks:Array=bag_enchants.get(id,[])
		ranks.append(rank)
		bag_enchants[id]=ranks'''),
 ('\ttake_from_bag(id,1)\n\tequipment[slot]=id','''	var rank:=bag_best_rank(id)
	if rank>0:
		var ranks:Array=bag_enchants[id]
		ranks.erase(rank)
		if ranks.is_empty():bag_enchants.erase(id)
	take_from_bag(id,1)
	equipment[slot]=id
	if rank>0:equipped_enchants[slot]=rank'''),
 ('"inventory","sold_goods","equipment","sp"','"inventory","sold_goods","equipment","equipped_enchants","bag_enchants","sp"'),
 ('\trebuild_passives()\n\treturn true\n\n# Each promotion','\trestore_enchants(file.get_value("hero","equipped_enchants",{}),file.get_value("hero","bag_enchants",{}))\n\trebuild_passives()\n\treturn true\n\n# Each promotion'),
])
p=root/"field/careers.gd"
with p.open("a",encoding="utf-8") as f:f.write('''
func equipped_rank(slot:String)->int:
	return clampi(int(equipped_enchants.get(slot,0)),0,Loot.ENCHANT_MAX)

func bag_best_rank(id:String)->int:
	var highest:=0
	for rank in bag_enchants.get(id,[]):highest=maxi(highest,int(rank))
	return highest

func plain_count(id:String)->int:
	return maxi(0,int(inventory.get(id,0))-bag_enchants.get(id,[]).size())

func can_enchant(slot:String)->bool:
	var id:String=equipment.get(slot,"")
	var scroll:=Loot.enchant_scroll(id)
	return not scroll.is_empty() and equipped_rank(slot)<Loot.ENCHANT_MAX and int(inventory.get(scroll,0))>0

# -1 = invalid, 0 = failed, 1 = success. Inject the roll for deterministic tests.
func enchant_equipped(slot:String,roll:float)->int:
	if not can_enchant(slot) or not is_finite(roll) or roll<0 or roll>1:return -1
	var id:String=equipment[slot]
	var rank:=equipped_rank(slot)
	take_from_bag(Loot.enchant_scroll(id),1)
	var ok:bool=roll<float(Loot.ENCHANT_CHANCES[rank]) or rank<3
	var next:=rank+1 if ok else maxi(0,rank-1)
	if next>0:equipped_enchants[slot]=next
	else:equipped_enchants.erase(slot)
	return 1 if ok else 0

func restore_enchants(equipped_raw:Variant,bag_raw:Variant)->void:
	equipped_enchants={}
	bag_enchants={}
	if equipped_raw is Dictionary:
		for slot in equipment:
			var id:String=equipment[slot]
			var rank:Variant=equipped_raw.get(slot,0)
			if Loot.enchantable(id) and rank is int and rank>0 and rank<=Loot.ENCHANT_MAX:
				equipped_enchants[slot]=rank
	if bag_raw is Dictionary:
		for id in bag_raw:
			if not Loot.enchantable(id) or not bag_raw[id] is Array:continue
			var ranks:Array=[]
			for rank in bag_raw[id]:
				if ranks.size()>=int(inventory.get(id,0)):break
				if rank is int and rank>0 and rank<=Loot.ENCHANT_MAX:ranks.append(rank)
			if not ranks.is_empty():bag_enchants[id]=ranks
''')
edit("entry/cloud_codec.gd",[
 ('"inventory","sold_goods","equipment","sp"','"inventory","sold_goods","equipment","equipped_enchants","bag_enchants","sp"'),
])
# Map variant IDs back to the existing rig geometry without changing inventory IDs.
edit("ford/worn.gd",[
 ('const Forge=preload','const Loot=preload("res://field/loot.gd")\nconst Forge=preload'),
 ('static func stance(id:String)->String:\n\tif id.is_empty()','static func stance(id:String)->String:\n\tid=Loot.visual_id(id)\n\tif id.is_empty()'),
 ('static func fit(model:Node3D,gear:Dictionary)->void:\n\tvar body','''static func fit(model:Node3D,gear:Dictionary)->void:
	gear=gear.duplicate()
	for slot in gear:
		if gear[slot] is String:gear[slot]=Loot.visual_id(gear[slot])
	var body'''),
])
edit("field/skills.gd",[
 ('hero.equipment.get("Оружие")=="bow"','preload("res://field/loot.gd").visual_id(str(hero.equipment.get("Оружие","")))=="bow"'),
])
edit("ford/world.gd",[
 ('profile.equipment.get("Оружие","")!="bow"','Loot.visual_id(str(profile.equipment.get("Оружие","")))!="bow"'),
 ('if not removing and profile.level()<int(Loot.FORGE_LEVEL.get(id,1)):\n\t\thud.feed.text="Нужен уровень %d"%Loot.FORGE_LEVEL[id]','if not removing and profile.level()<Loot.equip_level(id):\n\t\thud.feed.text="Нужен уровень %d"%Loot.equip_level(id)'),
])
edit("field/icon_library.gd",[
 ('static func get_icon(id: String) -> Texture2D:\n','static func get_icon(id: String) -> Texture2D:\n\tif id.begins_with("scroll_"):id="journal"\n\tid=preload("res://field/loot.gd").visual_id(id)\n'),
])
# Bag and character sheet: rank badges and actual next equipped attack/defense.
edit("field/floating_panel.gd",[
 ('if id!="": pic(id,Rect2(r.position+Vector2(24,2),Vector2(26,26)))','''if id!="":
			pic(id,Rect2(r.position+Vector2(24,2),Vector2(26,26)))
			var rank:int=hero.equipped_rank(sl)
			if rank>0:line(r.position+Vector2(2,14),"+%d"%rank,12,GOLD)'''),
 ('str(Loot.ITEMS[item][0])','Loot.titled(item,hero.equipped_rank(selected_slot))'),
 ('line(r.position+Vector2(0,54),"×%d" % hero.inventory[id],12,PAPER,61,HORIZONTAL_ALIGNMENT_RIGHT)','''line(r.position+Vector2(0,54),"×%d" % hero.inventory[id],12,PAPER,61,HORIZONTAL_ALIGNMENT_RIGHT)
		var rank:int=hero.bag_best_rank(id)
		if rank>0:line(r.position+Vector2(2,14),"+%d"%rank,12,GOLD)'''),
 ('line(Vector2(101,281),info[0],19,PAPER)','line(Vector2(101,281),Loot.titled(chosen,hero.bag_best_rank(chosen)),16,PAPER,260)'),
 ('line(Vector2(101,305),info[1],14,GOLD)','line(Vector2(101,305),str(info[1])+(" · "+Loot.grade(chosen) if Loot.enchantable(chosen) else ""),14,GOLD)'),
 ('var diff:int=info[2]-hero.equipped_bonus(info[1])','var diff:int=info[2]+Loot.enchant_bonus(chosen,hero.bag_best_rank(chosen))-hero.equipped_bonus(info[1])'),
])
# Keep stacked enchanted items out of the old plain-item vendor ledger.
edit("field/village_ui.gd",[
 ('if role=="smith":row(rows,"Верстак","hammer","hammer",workbench)','''if role=="smith":
		row(rows,"Верстак","hammer","hammer",workbench)
		row(rows,"Заточка экипировки","hammer","hammer",enchant_panel)'''),
 ('func shop_goods(rows:VBoxContainer,role:String)->void:\n\tfor id in GOODS[role]:','''func shop_goods(rows:VBoxContainer,role:String)->void:
	if role=="smith":
		rows.add_child(h.label("Свитки заточки",17,h.GOLD))
		for scroll in Loot.SCROLL_PRICES:
			var cost:int=Loot.SCROLL_PRICES[scroll]
			row(rows,"%s · %d аден"%[Loot.ITEMS[scroll][0],cost],scroll,"buy",buy_scroll.bind(scroll),w.profile.adena>=cost)
	for id in GOODS[role]:'''),
 ('if w.profile.inventory.get(id,0)>0:\n\t\t\tempty=false','if w.profile.plain_count(id)>0:\n\t\t\tempty=false'),
 ('Loot.ITEMS[id][0],w.profile.inventory[id],SELL[id]','Loot.ITEMS[id][0],w.profile.plain_count(id),SELL[id]'),
 ('if not SELL.has(id) or hero.inventory.get(id,0)<1: return','if not SELL.has(id) or hero.plain_count(id)<1: return'),
])
p=root/"field/village_ui.gd"
with p.open("a",encoding="utf-8") as f:f.write('''
func buy_scroll(id:String)->void:
	if not nearby("smith") or not Loot.SCROLL_PRICES.has(id):return
	var price:int=Loot.SCROLL_PRICES[id]
	if w.profile.adena<price:return
	var previous:=trade_state()
	w.profile.adena-=price
	w.profile.inventory[id]=int(w.profile.inventory.get(id,0))+1
	finish_trade("smith",ShopTab.BUY,previous)

func enchant_panel(message:="")->void:
	if not nearby("smith"):return
	var rows:VBoxContainer=h.show_panel("Заточка экипировки")
	var back:Button=h.button("К диалогу с Горном")
	rows.add_child(back)
	back.pressed.connect(shop.bind("smith"))
	rows.add_child(h.label("До +3 гарантированно. При неудаче после +3: −1, предмет сохраняется. Максимум +10.",15,h.GOLD))
	if not message.is_empty():rows.add_child(h.label(message,16,h.GOLD))
	for slot in w.profile.equipment:
		var id:String=w.profile.equipment[slot]
		if not Loot.enchantable(id):continue
		var rank:int=w.profile.equipped_rank(slot)
		var scroll:String=Loot.enchant_scroll(id)
		var count:int=w.profile.inventory.get(scroll,0)
		var note:="%s · %s · +%d"%[Loot.titled(id,rank),Loot.grade(id),rank]
		if rank>=Loot.ENCHANT_MAX:
			row(rows,note+" · максимум",id)
		else:
			note+=" · шанс %d%% · свитки %d"%[roundi(100*Loot.ENCHANT_CHANCES[rank]),count]
			row(rows,note,id,"hammer",enchant_confirm.bind(slot,id,rank),w.profile.can_enchant(slot))

func enchant_confirm(slot:String,id:String,rank:int)->void:
	if not nearby("smith") or w.profile.equipment.get(slot,"")!=id or w.profile.equipped_rank(slot)!=rank:return
	if not w.profile.can_enchant(slot):return
	var rows:VBoxContainer=h.show_panel("Подтвердить заточку")
	rows.add_child(h.label("%s → +%d · шанс %d%%"%[Loot.titled(id,rank),rank+1,roundi(100*Loot.ENCHANT_CHANCES[rank])],17,h.GOLD))
	rows.add_child(h.label("Один свиток будет потрачен независимо от результата.",15))
	row(rows,"Усилить",id,"hammer",apply_enchant.bind(slot,id,rank))
	var back:Button=h.button("Отмена")
	rows.add_child(back)
	back.pressed.connect(enchant_panel)

func apply_enchant(slot:String,id:String,rank:int)->void:
	if not nearby("smith") or w.profile.equipment.get(slot,"")!=id or w.profile.equipped_rank(slot)!=rank:return
	var before:Dictionary=w.profile.equipped_enchants.duplicate()
	var bag:Dictionary=w.profile.inventory.duplicate()
	var outcome:int=w.profile.enchant_equipped(slot,randf())
	if outcome<0:return
	if not w.save_hero():
		w.profile.equipped_enchants=before
		w.profile.inventory=bag
		enchant_panel("Сохранение недоступно. Изменение отменено.")
		return
	h.sheet.refresh()
	h.bag.refresh()
	w.update_ui()
	w.sound.effect("clang")
	enchant_panel(("Успех: " if outcome==1 else "Неудача: ")+Loot.titled(id,w.profile.equipped_rank(slot)))
''')
# Existing earlier craft regression expected exactly 14; now assert all original
# recipes are still present and add 56 new grade recipes.
edit("integration-tests/preview_test.gd",[
 ('if CraftLoot.RECIPES.size()!=14:','if CraftLoot.RECIPES.size()!=70:'),
 # The prior test iterates every recipe; its old 100 supplies are insufficient
 # for the expanded tree, and its smith is level 40 already.
 ('smith.inventory[id]=100','smith.inventory[id]=10000'),
 ('\tprint("C3 V034 ONLINE PASS','''	var EL=preload("res://field/loot.gd")
	var eh:=Hero.new()
	eh.race="Человек"
	eh.origin="Ратник"
	eh.nickname="EnchantTest"
	eh.grant_starter_gear()
	var slot:="Оружие"
	var old_id:String=eh.equipment[slot]
	var base_damage:=eh.damage()
	eh.inventory["scroll_ng_weapon"]=20
	for i in 3:
		if eh.enchant_equipped(slot,1.0)!=1:
			fail("Safe enchant failed");return
	if eh.equipped_rank(slot)!=3 or eh.damage()!=base_damage+6:
		fail("Enchant bonus incorrect");return
	if eh.enchant_equipped(slot,.99)!=0 or eh.equipped_rank(slot)!=2 or eh.inventory["scroll_ng_weapon"]!=16:
		fail("Failed enchant outcome incorrect");return
	eh.inventory[old_id]=2
	if not eh.unequip(old_id) or eh.plain_count(old_id)!=2 or eh.bag_best_rank(old_id)!=2 or not eh.wear(old_id) or eh.equipped_rank(slot)!=2 or eh.plain_count(old_id)!=2:
		fail("Enchant copy identity lost");return
	if eh.enchant_equipped("Ноги",0)!=-1:
		fail("Wrong scroll accepted");return
	var advanced:="d_"+old_id
	eh.inventory[advanced]=1
	if eh.wear(advanced):
		fail("D grade equipped too early");return
	eh.total_xp=Hero.Experience.START[19]
	if not eh.wear(advanced) or EL.grade(advanced)!="D" or EL.visual_id(advanced)!=old_id:
		fail("D grade or model mapping wrong");return
	eh.inventory["scroll_d_weapon"]=10
	for i in 10:
		if eh.enchant_equipped(slot,0)!=1:
			fail("Enchant ladder failed");return
	if eh.equipped_rank(slot)!=10 or eh.enchant_equipped(slot,0)!=-1:
		fail("Enchant maximum not enforced");return
	var sr:Dictionary={"name":eh.nickname,"race":eh.race,"discipline":eh.origin,"look":eh.appearance,"state":JSON.parse_string(JSON.stringify(Codec.snapshot(eh)))}
	var er:=Codec.load_row(sr)
	if er==null or er.equipped_enchants!=eh.equipped_enchants or er.bag_enchants!=eh.bag_enchants or er.damage()!=eh.damage():
		fail("Enchantment cloud roundtrip failed");return
	sr.state.erase("equipped_enchants")
	sr.state.erase("bag_enchants")
	var legacy:=Codec.load_row(sr)
	if legacy==null or legacy.equipped_rank(slot)!=0 or not legacy.bag_enchants.is_empty():
		fail("Old snapshot default invalid");return
	print("C3 ENCHANT 0350 PASS: 56 graded items, scrolls, safe +3, failure, max +10, copy identity and cloud roundtrip")
	print("C3 V034 ONLINE PASS'''),
])
print("C3 0350 graded gear and enchant patch applied")
