"""v0.34.8: active and trainable passive skills for every career.
Preserves old skill names, cooldown indices 0–7, hotbar IDs and save schema 9.
Second promotions already exist: add their previously missing skill lists.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(path,pairs):
    p=root/path;s=p.read_text(encoding="utf-8")
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f"{path}: expected one anchor {a[:110]!r}, got {s.count(a)}")
        s=s.replace(a,b,1)
    p.write_text(s,encoding="utf-8")
edit("project.godot",[('config/version="0.34.7-eastern-lands"','config/version="0.34.8-careers"')])
p=root/"field/skills.gd"
s=p.read_text(encoding="utf-8")
a='static func book(hero) -> Array[Dictionary]:'
assert s.count(a)==1
s=s.replace(a,'''# Every origin gains two more actions; original starting skills are unchanged.
const BASE_MORE = {
	"Ратник":["Стальной натиск/crush","Второе дыхание/heal"],
	"Ученик чар":["Пламенная волна/crush","Магическая печать/stun"],
	"Страж":["Лесной натиск/crush","Дыхание рощи/heal"],
	"Ученик росы":["Морозный разлом/crush","Ледяной покров/guard"],
	"Воин тени":["Удар из тени/crush","Проклятие клинка/stun"],
	"Ученик сумерек":["Разлом ночи/crush","Теневой покров/guard"],
	"Боец":["Дробящий кулак/crush","Тотем жизни/heal"],
	"Ученик духов":["Гром предков/stun","Пламя земли/crush"],
	"Подгорный боец":["Камнедробитель/crush","Отдых шахтёра/heal"]
}
const FIRST_MORE = {
	"Латник":["Несокрушимость/heal","Стальной вердикт/crush"],
	"Клинок":["Удар вихря/strike","Рывок клинка/stun"],
	"Искатель":["Зоркость/focus","Остановка следа/stun"],
	"Заклинатель":["Огненная печать/stun","Источник огня/renew"],
	"Служитель":["Священный свет/ranged","Благословение/focus"],
	"Страж рощи":["Гнев дуба/crush","Весенний ветер/haste"],
	"Дозорный":["Стрела корней/stun","Соколиный глаз/focus"],
	"Чародей росы":["Морозная броня/guard","Холодный источник/renew"],
	"Оракул рощи":["Свет звезды/ranged","Древний оберег/guard"],
	"Страж пепла":["Пепельный разлом/crush","Теневое восстановление/heal"],
	"Ловчий":["Стрела тишины/stun","Скорость охоты/haste"],
	"Чародей мглы":["Печать бури/stun","Источник тьмы/renew"],
	"Оракул ночи":["Лунный луч/ranged","Благословение ночи/focus"],
	"Налётчик":["Кровь битвы/heal","Быстрый натиск/haste"],
	"Боец круга":["Стальная ладонь/guard","Дыхание тигра/heal"],
	"Шаман":["Громовой тотем/stun","Тотем покоя/renew"],
	"Сборщик":["Крепкие руки/guard","Удар старателя/strike"],
	"Мастеровой":["Жар кузни/focus","Молот мастера/stun"]
}
# Each advanced profession uses its own title and one of six distinct roles.
const ADVANCED = {
	"Щит":["Крепость/guard","Кара/crush"],
	"Дальний бой":["Прицельный залп/ranged","Сковывающая стрела/stun"],
	"Натиск":["Сокрушение/crush","Боевой порыв/haste"],
	"Восстановление":["Великое исцеление/heal","Источник силы/renew"],
	"Добыча":["Точный удар/crush","Чутьё/focus"],
	"Оружейник":["Рунный удар/crush","Броня мастера/guard"]
}
const RACE_PASSIVES = {
	"Человек":["Человеческая стойкость","hp",8,"guard"],
	"Эльф":["Лёгкость эльфа","mp",6,"renew"],
	"Тёмный эльф":["Тёмное наследие","damage",2,"moon"],
	"Орк":["Кровь орка","hp",10,"fist"],
	"Гном":["Каменная выносливость","defense",2,"hammer"]
}
const ORIGIN_PASSIVES = {
	"Ратник":[["Школа меча","damage",2,"strike"],["Стойкость ратника","defense",2,"guard"]],
	"Ученик чар":[["Познание огня","damage",2,"ember"],["Арканный резерв","mp",7,"renew"]],
	"Страж":[["Лесная выучка","damage",2,"ranged"],["Дубовая кожа","defense",2,"roots"]],
	"Ученик росы":[["Сила льда","damage",2,"frost"],["Резерв росы","mp",7,"renew"]],
	"Воин тени":[["Теневой клинок","damage",2,"strike"],["Выносливость тени","hp",8,"moon"]],
	"Ученик сумерек":[["Сила сумерек","damage",2,"moon"],["Ночная память","mp",7,"renew"]],
	"Боец":[["Железный кулак","damage",2,"fist"],["Крепость бойца","hp",10,"guard"]],
	"Ученик духов":[["Мудрость предков","mp",7,"renew"],["Сила тотемов","damage",2,"ember"]],
	"Подгорный боец":[["Владение молотом","damage",2,"hammer"],["Горная крепость","defense",2,"guard"]]
}
const ROLE_PASSIVES = {
	"Щит":[["Защита","defense",3,"guard"],["Живучесть","hp",12,"heal"]],
	"Дальний бой":[["Меткость","damage",3,"ranged"],["Выносливость","mp",5,"renew"]],
	"Натиск":[["Мастерство","damage",3,"crush"],["Закалка","hp",10,"guard"]],
	"Восстановление":[["Медитация","mp",10,"renew"],["Жизненная сила","hp",10,"heal"]],
	"Добыча":[["Мастерство добычи","damage",3,"spoil"],["Выносливость","hp",10,"guard"]],
	"Оружейник":[["Мастерство молота","damage",3,"hammer"],["Закалка","defense",3,"guard"]]
}
const STAT_LABELS={"hp":"макс. ОЗ","mp":"макс. МП","damage":"урон","defense":"защита"}
const COOLDOWN_SLOTS=14

static func profession_role(hero,title:String)->String:
	for role in hero.ROLES:
		if title in hero.ROLES[role]:return role
	return "Натиск"

static func passive_record(spec:Array,lv:int,prefix:String="")->Dictionary:
	var name:String=prefix+str(spec[0])
	return {"name":name,"effect":"passive","passive":true,"stat":spec[1],"bonus":spec[2],
		"icon":spec[3],"level":lv,"sp":sp_cost(lv),"mp":0,"cd":0.0,
		"description":"Постоянно: +%d к %s за каждый изученный ранг."%[spec[2],STAT_LABELS[spec[1]]]}

static func passives(hero)->Array[Dictionary]:
	var list:Array[Dictionary]=[]
	list.append(passive_record(RACE_PASSIVES[hero.race],4))
	var basic:Array=ORIGIN_PASSIVES[hero.origin]
	list.append(passive_record(basic[0],8))
	list.append(passive_record(basic[1],14))
	for stage in [hero.first,hero.second]:
		if str(stage).is_empty():continue
		var specs:Array=ROLE_PASSIVES[profession_role(hero,str(stage))]
		var lv:int=22 if stage==hero.first else 42
		list.append(passive_record(specs[0],lv,str(stage)+": "))
		list.append(passive_record(specs[1],lv+4,str(stage)+": "))
	return list

static func damage_factor(effect:String,rank:int)->float:
	var base:float=float({"crush":2.8,"drain":1.8,"stun":1.7}.get(effect,2.0))
	return base*(1.0+.24*(clampi(rank,1,3)-1))

static func book(hero) -> Array[Dictionary]:''',1)
a='\tfor sk in list:\n\t\tif hero.mystic()'
assert s.count(a)==1
s=s.replace(a,'''	# Old indexes are stable, including the optional bow action at index 7.
	for i in list.size():list[i]["cooldown_slot"]=7 if list[i].get("requires_bow",false) else i
	_append(list,BASE_MORE[hero.origin],[12,19])
	list[-2]["cooldown_slot"]=8
	list[-1]["cooldown_slot"]=9
	if FIRST_MORE.has(hero.first):
		_append(list,FIRST_MORE[hero.first],[24,32])
		list[-2]["cooldown_slot"]=10
		list[-1]["cooldown_slot"]=11
	if not str(hero.second).is_empty():
		var entries:Array=[]
		for value in ADVANCED[profession_role(hero,hero.second)]:
			entries.append(str(hero.second)+": "+str(value))
		_append(list,entries,[40,48])
		list[-2]["cooldown_slot"]=12
		list[-1]["cooldown_slot"]=13
	for sk in list:
		if hero.mystic()''',1)
# Adjust resource costs/cooldowns only for added career tiers; names and unlocks remain stable.
a='\t\tif offensive(sk.effect) and projectile(hero,sk)!="":'
assert s.count(a)==1
s=s.replace(a,'''		if int(sk.cooldown_slot)>=10:
			sk.mp=int(sk.mp)+2 if int(sk.mp)>0 else 0
			sk.cd=float(sk.cd)+1.0
		if offensive(sk.effect) and projectile(hero,sk)!="":''',1)
p.write_text(s,encoding="utf-8")

edit("field/careers.gd",[
 ('var learned := {}','var learned := {}\nvar passive_bonuses:Dictionary={}'),
 ('return 42 + int(BONUSES[race][0]) + (level()-1)*5 + (8 if first != "" else 0)','return 42 + int(BONUSES[race][0]) + (level()-1)*5 + (8 if first != "" else 0) + int(passive_bonuses.get("hp",0))'),
 ('+ (8 if second != "" else 0)','+ (8 if second != "" else 0) + int(passive_bonuses.get("damage",0))'),
 ('\t\tsecond = choice\n\treturn true','\t\tsecond = choice\n\trebuild_passives()\n\treturn true'),
 ('return (40 if mystic() else 26) + level()*2','return (40 if mystic() else 26) + level()*2 + int(passive_bonuses.get("mp",0))'),
 ('+ equipped_bonus("Ноги") + equipped_bonus("Кольцо")','+ equipped_bonus("Ноги") + equipped_bonus("Кольцо") + int(passive_bonuses.get("defense",0))'),
 ('if not Skills.book(self).has(sk) or not can_train(sk): return false','if not (Skills.passives(self) if sk.get("passive",false) else Skills.book(self)).has(sk) or not can_train(sk): return false'),
 ('learned[sk.name]=rank_of(sk)+1\n\treturn true','learned[sk.name]=rank_of(sk)+1\n\tif sk.get("passive",false):rebuild_passives()\n\treturn true'),
 ('if int(file.get_value("hero","version",4))<7: grant_starter_gear()\n\treturn true','if int(file.get_value("hero","version",4))<7: grant_starter_gear()\n\trebuild_passives()\n\treturn true'),
])
p=root/"field/careers.gd"
with p.open("a",encoding="utf-8") as f:f.write('''
func rebuild_passives()->void:
	passive_bonuses.clear()
	for sk in Skills.passives(self):
		if level()<int(sk.level):continue
		var rank:=rank_of(sk)
		if rank>0:
			passive_bonuses[sk.stat]=int(passive_bonuses.get(sk.stat,0))+rank*int(sk.bonus)
''')
edit("field/actions.gd",[
 ('record["index"]=7 if record.get("requires_bow",false) else i','record["index"]=int(record.get("cooldown_slot",i))'),
])
edit("ford/world.gd",[
 ('var cooldowns: Array[float] = [0,0,0,0,0,0,0,0]','var cooldowns: Array[float] = [0,0,0,0,0,0,0,0,0,0,0,0,0,0]'),
 ('amount=roundi(strike_power*(3 if sk.effect=="crush" else 2)*(1+.24*(rank-1)))','amount=roundi(strike_power*Skills.damage_factor(sk.effect,rank))'),
])
edit("field/village_ui.gd",[
 ('\tfor job in w.profile.choices(): row(rows,"Профессия · "+job,"career","yes",promote.bind(job))','''	rows.add_child(h.label("Пассивные умения",17,h.GOLD))
	for sk in preload("res://field/skills.gd").passives(w.profile):
		var tier:int=w.profile.rank_of(sk)
		var price:Dictionary=w.profile.lesson(sk)
		var note:="%s · III · освоено"%sk.name if tier==3 else "%s · ур. %d / %d SP / %d аден"%[sk.name,price.level,price.sp,price.adena]
		row(rows,note,sk.icon,"train",train.bind(sk),w.profile.can_train(sk))
	for job in w.profile.choices(): row(rows,"Профессия · "+job,"career","yes",promote.bind(job))'''),
])
# Scroll-free pagination, separate from the quickbar page number.
edit("field/spellbook.gd",[
 ('const GROUPS=["Действия","Боевые умения","Поддержка"]','const GROUPS=["Действия","Боевые умения","Поддержка"]\nconst Skills=preload("res://field/skills.gd")\nconst BOOK_PAGE:=Rect2(350,90,122,38)\nconst PAGE_SIZE=7\nvar book_page:=0'),
 ('\tpassive=false\n\tplacing=false','\tpassive=false\n\tbook_page=0\n\tplacing=false'),
 ('func card_at(p: Vector2) -> String:\n\tif passive:return ""\n\tfor group in 3:\n\t\tfor i in groups[group].size():\n\t\t\tif glyph_rect(group,i).has_point(p):return groups[group][i]\n\treturn ""','''func visible_group(group:int)->Array:
	var start:=book_page*PAGE_SIZE
	return groups[group].slice(start,start+PAGE_SIZE)

func book_pages()->int:
	var count:=traits().size() if passive else maxi(groups[0].size(),maxi(groups[1].size(),groups[2].size()))
	return maxi(1,ceili(float(count)/PAGE_SIZE))

func card_at(p: Vector2) -> String:
	if passive:return ""
	for group in 3:
		var items:=visible_group(group)
		for i in items.size():
			if glyph_rect(group,i).has_point(p):return items[i]
	return ""'''),
 ('elif PASSIVE.has_point(p):click_control="passive"','elif PASSIVE.has_point(p):click_control="passive"\n\t\t\telif BOOK_PAGE.has_point(p):click_control="book_page"'),
 ('\t\tpassive=click_control=="passive"\n\t\tplacing=false','\t\tpassive=click_control=="passive"\n\t\tbook_page=0\n\t\tplacing=false'),
 ('\tif passive:\n\t\tfor i in traits().size():\n\t\t\tif glyph_rect(0,i).has_point(p):selected_passive=i\n\t\treturn','''	if click_control=="book_page" and BOOK_PAGE.has_point(p):
		book_page=(book_page+1)%book_pages()
		if passive:selected_passive=book_page*PAGE_SIZE
		return
	if passive:
		var start:=book_page*PAGE_SIZE
		for i in mini(PAGE_SIZE,traits().size()-start):
			if glyph_rect(0,i).has_point(p):selected_passive=start+i
		return'''),
 ('\treturn list\n\nfunc heading','\tfor sk in Skills.passives(hero):list.append([sk.name,sk.icon,sk.description,sk])\n\treturn list\n\nfunc heading'),
 ('return "урон ×%.2f"%((3 if effect=="crush" else 2)*(1.0+.24*(rank-1)))','return "урон ×%.2f"%Skills.damage_factor(effect,rank)'),
 ('\t\theading(Vector2(left,155),t[0],25)\n\t\twords(Vector2(left,188),"Пассивное · действует постоянно",16,G.GOLD)\n\t\tdraw_multiline_string(ThemeDB.fallback_font,Vector2(left,226),t[2],HORIZONTAL_ALIGNMENT_LEFT,375,17,3,G.PAPER)\n\t\treturn','''		heading(Vector2(left,155),t[0],20 if str(t[0]).length()>23 else 25)
		if t.size()>3:
			var sk:Dictionary=t[3]
			var rank:int=hero.rank_of(sk)
			words(Vector2(left,188),"Пассивное · ранг %d / 3"%rank,16,G.GOLD)
			draw_multiline_string(ThemeDB.fallback_font,Vector2(left,226),t[2],HORIZONTAL_ALIGNMENT_LEFT,375,17,3,G.PAPER)
			words(Vector2(left,274),"Текущий бонус: +%d"% (rank*int(sk.bonus)),16,G.GOLD)
			if rank<3:
				var cost:Dictionary=hero.lesson(sk)
				words(Vector2(left,305),"Наставник · ур. %d · %d SP · %d аден"%[cost.level,cost.sp,cost.adena],15,G.MUTED)
		else:
			words(Vector2(left,188),"Пассивное · действует постоянно",16,G.GOLD)
			draw_multiline_string(ThemeDB.fallback_font,Vector2(left,226),t[2],HORIZONTAL_ALIGNMENT_LEFT,375,17,3,G.PAPER)
		return'''),
 ('heading(Vector2(left,155),sk.name,25)','heading(Vector2(left,155),sk.name,20 if str(sk.name).length()>23 else 25)'),
 ('\ttile(PASSIVE,"Пассивные",passive)','\ttile(PASSIVE,"Пассивные",passive)\n\ttile(BOOK_PAGE,"Стр. %d/%d"%[book_page+1,book_pages()],book_pages()>1)'),
 ('\t\tfor i in list.size():icon_cell(glyph_rect(0,i),Icons.get_icon(list[i][1]),selected_passive==i,true,"",0)','''		var start:=book_page*PAGE_SIZE
		for i in mini(PAGE_SIZE,list.size()-start):
			var t:Array=list[start+i]
			var rank:int=hero.rank_of(t[3]) if t.size()>3 else 1
			icon_cell(glyph_rect(0,i),Icons.get_icon(t[1]),selected_passive==start+i,rank>0,str(rank) if t.size()>3 else "",0)'''),
 ('\t\t\tfor i in groups[g].size():\n\t\t\t\tvar id:String=groups[g][i]','\t\t\tvar items:=visible_group(g)\n\t\t\tfor i in items.size():\n\t\t\t\tvar id:String=items[i]'),
])
edit("integration-tests/preview_test.gd",[
 ('\tprint("C3 V034 ONLINE PASS','''	var CareerSkills=preload("res://field/skills.gd")
	var CareerActions=preload("res://field/actions.gd")
	var advanced_count:=0
	var first_count:=0
	for race in Hero.TREE:
		for origin in Hero.TREE[race]:
			var h:=Hero.new()
			h.race=race
			h.origin=origin
			h.nickname="CareerTest"
			h.grant_starter_gear()
			h.total_xp=Hero.Experience.START[18]
			if not h.choices().is_empty() or CareerSkills.book(h).size()<6 or CareerSkills.passives(h).size()!=3:
				fail("Base career invalid");return
			h.total_xp=Hero.Experience.START[19]
			for first in Hero.TREE[race][origin]:
				h.first=""
				h.second=""
				h.learned.clear()
				h.rebuild_passives()
				h.total_xp=Hero.Experience.START[19]
				if not h.promote(first) or CareerSkills.book(h).size()<11 or CareerSkills.passives(h).size()!=5:
					fail("First promotion invalid: "+first);return
				first_count+=1
				h.total_xp=Hero.Experience.START[38]
				if not h.choices().is_empty():
					fail("Second promotion unlocked early");return
				for second in Hero.TREE[race][origin][first]:
					h.second=""
					h.learned.clear()
					h.rebuild_passives()
					h.total_xp=Hero.Experience.START[39]
					if not h.promote(second) or CareerSkills.passives(h).size()!=7:
						fail("Second promotion invalid: "+second);return
					advanced_count+=1
					var skills:Array[Dictionary]=CareerSkills.book(h)
					var entries:Dictionary=CareerActions.build(skills,h)
					var indexes:Dictionary={}
					for sk in skills:
						var index:int=entries["spell/"+str(sk.name)].index
						if index<0 or index>=CareerSkills.COOLDOWN_SLOTS or indexes.has(index):
							fail("Cooldown collision: "+second);return
						indexes[index]=true
					if not indexes.has(12) or not indexes.has(13):
						fail("Advanced actions missing");return
					h.total_xp=Hero.Experience.START[59]
					h.sp=10000000
					h.adena=10000000
					for sk in CareerSkills.passives(h):
						var old:int=int(h.passive_bonuses.get(sk.stat,0))
						for rank in 3:
							if not h.train(sk):
								fail("Passive training failed: "+str(sk.name));return
						if h.rank_of(sk)!=3 or h.can_train(sk) or int(h.passive_bonuses.get(sk.stat,0))!=old+3*int(sk.bonus):
							fail("Passive rank/bonus wrong");return
					var raw:Dictionary={"name":h.nickname,"race":race,"discipline":origin,"look":h.appearance,"state":JSON.parse_string(JSON.stringify(Codec.snapshot(h)))}
					var restored:=Codec.load_row(raw)
					if restored==null or restored.second!=second or restored.passive_bonuses!=h.passive_bonuses or restored.learned!=h.learned or restored.hp_max()!=h.hp_max() or restored.damage()!=h.damage():
						fail("Career save roundtrip failed");return
					h.hotbar=CareerActions.normalize([],entries,h)
					var book:=preload("res://field/spellbook.gd").new()
					book.present(h,entries)
					for g in 3:
						if book.visible_group(g).size()>7:
							fail("Spellbook overflow");return
					book.passive=true
					if book.book_pages()<2:
						fail("Passive paging unavailable");return
					book.free()
	print("C3 CAREERS 0348 PASS: ",first_count," first and ",advanced_count," advanced careers, skill slots, passive ranks and saved stats")
	print("C3 V034 ONLINE PASS'''),
])
print("C3 0348 career skills applied")
