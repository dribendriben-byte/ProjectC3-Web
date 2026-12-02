"""C3 0.21.2: weapon-specific motion and learnable active/passive class skills.
Preserve existing skill names, profession tree, save fields and ten hotbar slots.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(path,pairs):
    p=root/path;s=p.read_text(encoding="utf-8")
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f"{path}: expected one match, got {s.count(a)}: {a[:100]!r}")
        s=s.replace(a,b,1)
    p.write_text(s,encoding="utf-8")

# Keep legacy indexes at the front of each book; learn new skills using the
# existing SP, level, trainer and learned-name validation.
p=root/"field/skills.gd";s=p.read_text(encoding="utf-8")
a='\tif SECOND.has(hero.second):\n\t\t_append(list,SECOND[hero.second],[40,52,64])\n\treturn list'
b='''	if SECOND.has(hero.second):
		_append(list,SECOND[hero.second],[40,52,64])
	_append(list,EXTRA_ACTIVE[hero.origin],[3,12,17])
	if FIRST.has(hero.first):
		append_profession(list,hero.first,FIRST[hero.first],false)
	if SECOND.has(hero.second):
		append_profession(list,hero.second,SECOND[hero.second],true)
	for entry in BASE_PASSIVE[hero.origin]:
		append_passive(list,entry[0],entry[1],entry[2],entry[3])
	if FIRST.has(hero.first):
		append_profession_passives(list,hero.first,FIRST[hero.first],false)
	if SECOND.has(hero.second):
		append_profession_passives(list,hero.second,SECOND[hero.second],true)
	return list'''
if s.count(a)!=1:raise RuntimeError("Book anchor")
s=s.replace(a,b,1)
s=s.replace('\t\t5: return 50','\t\t3: return 25\n\t\t4: return 40\n\t\t5: return 50\n\t\t8: return 140\n\t\t12: return 350\n\t\t17: return 750\n\t\t24: return 2600\n\t\t32: return 6500\n\t\t44: return 20000\n\t\t58: return 42000',1)
s+='''
# New active skills use established combat effects; passives change real stats.
const EXTRA_ACTIVE={
	"Ратник":["Короткий выпад/strike","Железная воля/guard","Рассечение/crush"],
	"Ученик чар":["Огненный заряд/ranged","Магический покров/guard","Сильная искра/pierce"],
	"Страж":["Быстрый выстрел/ranged","Ускользание/haste","Стрела пробития/pierce"],
	"Ученик росы":["Морозная игла/ranged","Защитная роса/guard","Ледяное копьё/pierce"],
	"Воин тени":["Удар исподтишка/strike","Кровавый порез/drain","Ночной прокол/pierce"],
	"Ученик сумерек":["Стрела мрака/ranged","Поглощение жизни/drain","Сумрачное копьё/pierce"],
	"Боец":["Удар плечом/stun","Рывок зверя/haste","Раскалывающий удар/crush"],
	"Ученик духов":["Искра шамана/ranged","Оберег предков/guard","Волна духов/pierce"],
	"Подгорный боец":["Прицельный молот/strike","Каменная стойка/guard","Раскол руды/crush"]
}
# [name, stat, magnitude, required level]. Flat stats or percentage points.
const BASE_PASSIVE={
	"Ратник":[["Владение мечом","damage",5,4],["Крепкое тело","hp",8,8],["Владение доспехами","defense",2,14]],
	"Ученик чар":[["Магическое искусство","damage",5,4],["Запас маны","mp",12,8],["Сосредоточение","mana_cost",7,14]],
	"Страж":[["Лёгкая поступь","speed",3,4],["Зоркий глаз","accuracy",3,8],["Точный выстрел","crit",3,14]],
	"Ученик росы":[["Ледяное искусство","damage",5,4],["Источник росы","mp",12,8],["Чистая магия","mana_cost",7,14]],
	"Воин тени":[["Искусство кинжала","damage",5,4],["Теневая точность","accuracy",3,8],["Удар в слабое место","crit",4,14]],
	"Ученик сумерек":[["Искусство сумерек","damage",6,4],["Ночной резерв","mp",10,8],["Экономия тьмы","mana_cost",7,14]],
	"Боец":[["Сила орка","damage",6,4],["Выносливость","hp",10,8],["Крепкая кожа","defense",2,14]],
	"Ученик духов":[["Мудрость духов","mp",12,4],["Кровь предков","hp",8,8],["Ритуальная экономия","mana_cost",7,14]],
	"Подгорный боец":[["Мастерство молота","damage",5,4],["Горная крепость","hp",10,8],["Панцирь камня","defense",2,14]]
}
const STAT_LABEL={"damage":"Урон +%d%%","hp":"Макс. ОЗ +%d%%","mp":"Макс. МП +%d%%","defense":"Защита +%d","speed":"Скорость бега +%d%%","accuracy":"Точность +%d п.п.","crit":"Критический шанс +%d п.п.","mana_cost":"Расход маны −%d%%"}

static func append_passive(list:Array[Dictionary],name_:String,stat:String,amount:int,lv:int)->void:
	list.append({"name":name_,"effect":"passive","passive":true,"stat":stat,"amount":amount,"level":lv,"sp":sp_cost(lv),"mp":0,"cd":0.0,"description":(str(STAT_LABEL[stat]) % amount)+". Действует после изучения."})

static func profession_focus(entries:Array)->String:
	var effects:Array=[]
	for entry in entries:effects.append(str(entry).get_slice("/",1))
	if effects.has("heal") or effects.has("mend") or effects.has("renew"):return "mp"
	if effects.has("guard") or effects.has("barrier"):return "defense"
	if effects.has("ranged") or effects.has("pierce"):return "accuracy"
	if effects.has("haste") or effects.has("surge"):return "speed"
	return "damage"

static func append_profession(list:Array[Dictionary],name_:String,entries:Array,advanced:bool)->void:
	# Existing mechanics, new profession-specific training ranks and names.
	var focus:=profession_focus(entries)
	var effect:String={"mp":"mend","defense":"barrier","accuracy":"pierce","speed":"surge","damage":"crush"}[focus]
	_append(list,[name_+": техника/"+str(entries[0]).get_slice("/",1),name_+": мастерство/"+effect],[44,58] if advanced else [24,32])

static func append_profession_passives(list:Array[Dictionary],name_:String,entries:Array,advanced:bool)->void:
	var focus:=profession_focus(entries)
	var amount:int={"mp":10,"defense":3,"accuracy":3,"speed":3,"damage":5}[focus]
	append_passive(list,name_+": подготовка",focus,amount,44 if advanced else 24)
	append_passive(list,name_+": стойкость","hp" if focus!="mp" else "mana_cost",7,58 if advanced else 32)
'''
p.write_text(s,encoding="utf-8")

# Passive bonus lookup derives from learned names in existing saves. No new
# persistence fields, automatic reapplication on reload and promotion.
p=root/"field/careers.gd";s=p.read_text(encoding="utf-8")
s+='''
var passive_cache_key:=""
var passive_cache:Dictionary={}
func passive_bonus(stat:String)->int:
	var key:=race+"|"+origin+"|"+first+"|"+second+"|"+str(learned.hash())
	if key!=passive_cache_key:
		passive_cache_key=key
		passive_cache.clear()
		if TREE.has(race) and TREE[race].has(origin):
			for sk in Skills.book(self):
				if sk.get("passive",false) and learned.has(sk.name) and level()>=int(sk.level):
					var k:String=sk.stat
					passive_cache[k]=int(passive_cache.get(k,0))+int(sk.amount)
	return int(passive_cache.get(stat,0))

func mana_cost(sk:Dictionary)->int:
	return ceili(float(sk.get("mp",0))*(1.0-minf(.30,float(passive_bonus("mana_cost"))*.01)))
'''
s=s.replace('+"|"+str(learned.hash())','+"|"+str(level())+"|"+str(learned.hash())')
def stat_return(name,transform):
    global s
    a=s.index("func "+name+"()")
    b=s.find("\nfunc ",a+1);b=len(s) if b<0 else b
    part=s[a:b]
    import re
    part,n=re.subn(r"(?m)^\treturn (.+)$",lambda m:"\treturn "+transform(m.group(1)),part)
    if n!=1:raise RuntimeError("Stat return anchor "+name)
    s=s[:a]+part+s[b:]
for name,stat in [("hp_max","hp"),("mana_max","mp"),("damage","damage")]:
    stat_return(name,lambda x,stat=stat:"roundi(("+x+")*(1.0+float(passive_bonus(\""+stat+"\"))*.01))")
stat_return("defense",lambda x:x+'+passive_bonus("defense")')
p.write_text(s,encoding="utf-8")
edit("field/actions.gd",[
 ('if not rec.has("index") or hero.knows(rec): result[i]=id','if not rec.get("passive",false) and (not rec.has("index") or hero.knows(rec)): result[i]=id'),
])
# The book now has pagination and a genuine passive tab, with no drag/drop or
# hotbar assignment for learned passive entries.
p=root/"field/spellbook.gd";s=p.read_text(encoding="utf-8")
s=s.replace("var passive:=false","var passive:=false\nvar page:=0\nconst PREV=Rect2(390,89,50,38)\nconst NEXT=Rect2(524,89,50,38)",1)
s=s.replace("passive=false\n\tchosen","passive=false\n\tpage=0\n\tchosen",1)
s=s.replace('func allowed(id:String)->bool:\n\treturn catalog.has(id) and (not catalog[id].has("index") or hero.knows(catalog[id]))','''func allowed(id:String)->bool:
	return catalog.has(id) and not catalog[id].get("passive",false) and known(id)

func known(id:String)->bool:
	return catalog.has(id) and (not catalog[id].has("index") or hero.knows(catalog[id]))''',1)
a=s.index("func spell_ids()->Array:");b=s.index("\nfunc card_rect",a)
s=s[:a]+'''func spell_ids()->Array:
	var ids:Array=[]
	for group in 3:
		for id in catalog:
			var sk:Dictionary=catalog[id]
			if sk.has("index") and bool(sk.get("passive",false))==passive and group_of(sk)==group:
				ids.append(id)
	return ids

func page_count()->int:
	return maxi(1,ceili(spell_ids().size()/10.0))

func page_ids()->Array:
	var ids:=spell_ids()
	page=clampi(page,0,page_count()-1)
	return ids.slice(page*10,page*10+10)
'''+s[b:]
s=s.replace("var ids:=spell_ids()\n\tfor i in mini(ids.size(),10):","var ids:=page_ids()\n\tfor i in mini(ids.size(),10):",1)
s=s.replace('passive=PASSIVE.has_point(p);chosen="";return','passive=PASSIVE.has_point(p);page=0;chosen="";return\n\tif PREV.has_point(p) or NEXT.has_point(p):\n\t\tpage=clampi(page+(-1 if PREV.has_point(p) else 1),0,page_count()-1);chosen="";return',1)
s=s.replace('if ACTION.has_point(p):\n\t\t\tif allowed(chosen):','if ACTION.has_point(p):\n\t\t\tif rec.get("passive",false):\n\t\t\t\tif not known(chosen) and training and hero.level()>=rec.level and hero.sp>=rec.sp:learn_requested.emit(rec.index)\n\t\t\t\treturn\n\t\t\tif allowed(chosen):',1)
s=s.replace('var ids:=spell_ids()\n\tif passive:words(Vector2(49,181),"Пассивные навыки пока не реализованы.",17,MUTED,520)','centered(PREV,"<")\n\tcentered(NEXT,">")\n\twords(Vector2(442,113),str(page+1)+"/"+str(page_count()),14,GOLD,78,HORIZONTAL_ALIGNMENT_CENTER)\n\tvar ids:=page_ids()',1)
s=s.replace('var known:=allowed(id)','var known_:bool=known(id)').replace(' if known else ',' if known_ else ')
s=s.replace('str(["Атака","Усиление","Ослабление"][group_of(sk)])','"Пассивное" if sk.get("passive",false) else str(["Атака","Усиление","Ослабление"][group_of(sk)])')
s=s.replace('if sk.has("index"):\n\t\t\twords(Vector2(603,212),"Мана: %d  ·  КД: %.1f с" % [sk.mp,sk.cd],15,PAPER)','if sk.has("index"):\n\t\t\twords(Vector2(603,212),"Постоянный эффект" if sk.get("passive",false) else "Мана: %d  ·  КД: %.1f с" % [hero.mana_cost(sk),sk.cd],15,PAPER)')
s=s.replace('if allowed(chosen):\n\t\t\tif hero.hotbar.has(chosen):centered(REMOVE,"Убрать с панели")','if sk.get("passive",false) and known(chosen):\n\t\t\tcentered(ACTION,"Изучено · действует",true)\n\t\telif allowed(chosen):\n\t\t\tif hero.hotbar.has(chosen):centered(REMOVE,"Убрать с панели")')
# A passive tab needs an icon, not an empty sprite.
p.write_text(s,encoding="utf-8")
edit("field/icon_library.gd",[
 ('const TEXTURES := {','const TEXTURES := {\n\t"passive":preload("res://field/art/icons/guard.svg"),'),
])

# Distinct animation resources for five weapon styles, preserving existing
# clip names and looping locomotion. No damage/cooldown timing baked into clips.
p=root/"ford/motion_clips.gd";s=p.read_text(encoding="utf-8")
s=s.replace('["idle","walk","run","melee","cast","hurt","death"]','["idle","walk","run","melee","cast","hurt","death","sword","hammer","dagger","bow","staff","fists"]',1)
s=s.replace('[2.6,.94,.66,.38,.72,.24,1.1]','[2.6,.94,.66,.38,.72,.24,1.1,.46,.60,.32,.58,.66,.38]',1)
s=s.replace('\tvar left_arm:float=-arm*.18 if name_=="melee" else -arm\n\tvar right_arm:float=arm','''	# Weapon-specific anticipation, strike/release and recovery.
	var left_arm:float=-arm*.18 if name_=="melee" else -arm
	var right_arm:float=arm
	var pulse:=sin(PI*t)
	var wind:=sin(PI*clampf(t/.35,0,1)) if t<.35 else 0.0
	var release:=sin(PI*clampf((t-.28)/.72,0,1))
	match name_:
		"sword":
			right_arm=-.65*wind+1.45*release
			left_arm=-.25*pulse
			elbow_r=-.18-.60*wind
			twist=-.32*wind+.35*release
		"hammer":
			right_arm=-1.35*wind+1.65*release
			left_arm=-.38*wind
			elbow_r=-.25-.70*wind
			bow=.23*release
		"dagger":
			right_arm=.92*release-.23*wind
			left_arm=-.44*pulse
			elbow_r=-.45-.32*wind
			twist=.24*release
		"bow":
			left_arm=-1.32*pulse
			right_arm=-.72*pulse
			elbow_r=-.20-1.20*pulse
			twist=-.28*pulse
		"staff":
			left_arm=-.64*pulse
			right_arm=-1.08*wind+.76*release
			elbow_r=-.24-.48*pulse
			bow=-.12*wind+.10*release
		"fists":
			left_arm=-.42*pulse
			right_arm=1.20*release
			elbow_l=-.70*pulse
			elbow_r=-.35-.75*wind
			twist=.20*release''',1)
p.write_text(s,encoding="utf-8")
p=root/"ford/race_visual.gd";s=p.read_text(encoding="utf-8")
s=s.replace('if attack>previous_attack+.12 and action_state not in ["cast","death"]:','if attack>previous_attack+.12 and action_time<=0:',1)
s=s.replace('action_time=maxf(0.0,action_time-dt)\n\tvar speed','action_time=maxf(0.0,action_time-dt)\n\tif action_time<=0:action_state=""\n\tvar speed',1)
s+='''
func weapon_motion(id:String)->String:
	var kind:String=Loot.ITEMS[id][6] if Loot.ITEMS.has(id) else ""
	return str({"sword":"sword","hammer":"hammer","knife":"dagger","dagger":"dagger","bow":"bow","staff":"staff"}.get(kind,"fists"))

func play_weapon_attack(id:String)->void:
	if clip_player==null:return
	var clip:=weapon_motion(id)
	request_motion(clip,clip_player.get_animation(clip).length)
'''
p.write_text(s,encoding="utf-8")
p=root/"ford/world.gd";s=p.read_text(encoding="utf-8")
s=s.replace('var cooldowns: Array[float] = [0,0,0,0,0,0,0,0,0,0]','var cooldowns: Array[float] = ['+','.join(['0.0']*64)+']',1)
# Guard passive activation in both click/cast paths. Learning remains at masters.
s=s.replace('var sk: Dictionary=catalog[id]','var sk: Dictionary=catalog[id]\n\tif sk.get("passive",false):return',1)
s=s.replace('mp<int(sk.mp)','mp<profile.mana_cost(sk)').replace('mp-=int(sk.mp)','mp-=profile.mana_cost(sk)')
s=s.replace('if not profile.knows(sk) or profile.level()<sk.level','if sk.get("passive",false) or not profile.knows(sk) or profile.level()<sk.level',1)
s=s.replace('\tif race_visual!=null:race_visual.request_motion("cast",.72)\n','',1)
s=s.replace('\tcooldowns[sk.index]=sk.cd\n\tmp-=profile.mana_cost(sk)','\tif race_visual!=null and profile.mystic():race_visual.request_motion("cast",.72)\n\tcooldowns[sk.index]=sk.cd\n\tmp-=profile.mana_cost(sk)',1)
s=s.replace('\tvar weapon_id:String=profile.equipment.get("Оружие","")','\tvar weapon_id:String=profile.equipment.get("Оружие","")\n\tif race_visual!=null and (kind=="hit" or not profile.mystic()):race_visual.play_weapon_attack(weapon_id)',1)
s=s.replace('var speed:=SPEED*(1.25 if haste_time>0 else 1.0)','var speed:=SPEED*(1.25 if haste_time>0 else 1.0)*(1.0+float(profile.passive_bonus("speed"))*.01)',1)
s=s.replace('float(profile.level()-target.rank)*.025,.55,.98)','float(profile.level()-target.rank)*.025+float(profile.passive_bonus("accuracy"))*.01,.55,.98)',1)
s=s.replace('clampf(.10+profile.dexterity()*.003,.1,.25)','clampf(.10+profile.dexterity()*.003+float(profile.passive_bonus("crit"))*.01,.1,.35)',1)
if 'var cooldowns: Array[float] = [0.0,0.0' not in s:raise RuntimeError("Cooldown capacity not expanded")
p.write_text(s,encoding="utf-8")
# Retain old class test assertions for the original historical build; add a new
# test after the expansion, including all 31 advanced professions.
(root/"skills_0212_test.gd").write_text('''extends SceneTree
const Hero=preload("res://field/careers.gd")
const Skills=preload("res://field/skills.gd")
const Actions=preload("res://field/actions.gd")
func _initialize()->void:
	call_deferred("check")
func fail(message:String)->void:
	push_error(message)
	quit(1)
func check()->void:
	var count:=0
	for race in Hero.TREE:
		for origin in Hero.TREE[race]:
			for first in Hero.TREE[race][origin]:
				for second in Hero.TREE[race][origin][first]:
					var h:=Hero.new()
					h.race=race
					h.origin=origin
					h.total_xp=Hero.Experience.START[63]
					h.sp=10000000
					if not h.promote(first) or not h.promote(second):
						fail("Promotion failed");return
					var book:=Skills.book(h)
					var passive_count:=0
					var active_count:=0
					var names:Dictionary={}
					var records:=Actions.build(book)
					for sk in book:
						if names.has(sk.name):
							fail("Duplicate skill name");return
						names[sk.name]=true
						if sk.get("passive",false):
							passive_count+=1
							var before:=h.passive_bonus(sk.stat)
							if not h.learn(sk) or h.learn(sk) or h.passive_bonus(sk.stat)!=before+int(sk.amount):
								fail("Passive learning/bonus invalid "+str(sk.name));return
							var bar:=Actions.initial()
							bar[0]="spell/"+str(sk.name)
							if Actions.normalize(bar,records,h)[0]!="":
								fail("Passive entered hotbar");return
						else:active_count+=1
					if active_count!=17 or passive_count!=7 or book.size()>64:
						fail("Class skill count wrong");return
					count+=1
	var world=preload("res://ford/ford.tscn").instantiate()
	root.add_child(world)
	await process_frame
	if world.cooldowns.size()<24:
		fail("Cooldown capacity invalid");return
	var visual=world.race_visual
	for pair in [["ng_sword","sword"],["ng_beginner_hammer","hammer"],["knife","dagger"],["ng_bow","bow"],["ng_staff","staff"],["","fists"]]:
		if visual.weapon_motion(pair[0])!=pair[1]:
			fail("Wrong weapon clip");return
		visual.play_weapon_attack(pair[0])
		if visual.clip_state!=pair[1]:
			fail("Weapon animation not selected");return
	world.hud.show_book(world.profile,world.catalog,true)
	var book_ui=world.hud.book_editor
	book_ui.passive=true
	if book_ui.spell_ids().size()<3:
		fail("Passive tab empty");return
	for id in book_ui.spell_ids():
		if not world.catalog[id].get("passive",false) or book_ui.allowed(id):
			fail("Passive tab accepts active assignment");return
	print("C3 SKILLS 0212 PASS: ",count," advanced branches, 17 active + 7 passive each, six weapon clips")
	quit(0)
''',encoding="utf-8")
print("C3 0212 weapon motion and skills expansion applied")
