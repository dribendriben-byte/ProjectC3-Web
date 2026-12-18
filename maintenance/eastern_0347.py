"""v0.34.7: extend the existing eastern hunting zones, quest chain and map labels.
No terrain bounds, save format, RPC or old quest index changes.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(path,pairs):
    p=root/path;s=p.read_text(encoding="utf-8")
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f"{path}: expected one anchor, got {s.count(a)}: {a[:100]!r}")
        s=s.replace(a,b,1)
    p.write_text(s,encoding="utf-8")
edit("project.godot",[('config/version="0.34.6-performance"','config/version="0.34.7-eastern-lands"')])
edit("field/careers.gd",[
 ('"end":"На этот раз дым наш. За работу получай долю артели."}\n]', '''"end":"На этот раз дым наш. За работу получай долю артели."},
	{"title":"Безопасный тракт","role":"merchant","level":16,"goal":"east_road","count":6,"xp":72000,"sp":2160,"coins":260,"text":"Вересковый тракт за Каменным яром снова открыт, но волки не дают караванам пройти. Уничтожь шесть трактовых или седых волков. Ищи их около дорожного знака на востоке.","end":"Караван добрался до Янтарного луга. Горн просит проверить следующую стоянку."},
	{"title":"Янтарная стоянка","role":"smith","level":17,"goal":"east_meadow","count":6,"xp":85000,"sp":2550,"coins":320,"text":"На Янтарном лугу кабаны разоряют стоянку рудокопов. Одолей шесть янтарных или бурых вепрей к юго-востоку от тракта.","end":"Рабочие вернулись на стоянку. На Лиловом кряже они видели странных сланцевиков."},
	{"title":"Камень под луной","role":"elder","level":18,"goal":"east_ridge","count":6,"xp":102000,"sp":3060,"coins":380,"text":"Лиловый кряж на северо-востоке опасен даже днём. Одолей шесть кряжевых или аметистовых сланцевиков и возвращайся ко мне.","end":"Кристальная жила больше не угрожает деревне. Осталось проверить Дальний дозор."},
	{"title":"Последний дозор","role":"elder","level":19,"goal":"east_watch","count":6,"xp":162000,"sp":4860,"coins":450,"text":"У дозорной башни на дальнем востоке поселились медведи. Одолей шесть дозорных или черногривых медведей. После этого Радан ждёт тебя для выбора первой профессии на 20-м уровне.","end":"Восточная дорога свободна. Теперь ты готов к следующему этапу своего пути."}
]'''),
])
edit("field/village_ui.gd",[
 ('"keeper":"Хозяин горна"}','"keeper":"Хозяин горна","east_road":"Волки тракта","east_meadow":"Вепри луга","east_ridge":"Сланцевики кряжа","east_watch":"Медведи дозора"}'),
 ('var progress:="%s %d/%d"%[YARD_OBJECTIVES[job.goal],hero.yard_count,job.count]','var progress:="%s %d/%d"%[YARD_OBJECTIVES[job.goal],job.count if done else hero.yard_count,job.count]'),
])
edit("ford/landmarks.gd",[
 ('const EAST_NAMES=["Вересковый тракт","Янтарный луг","Лиловый кряж","Дальний дозор"]','''const EAST_NAMES=["Вересковый тракт","Янтарный луг","Лиловый кряж","Дальний дозор"]
const EAST_GOALS=["east_road","east_meadow","east_ridge","east_watch"]
const EAST_VARIANTS=["Седой волк","Бурый вепрь","Аметистовый сланцевик","Черногривый медведь"]
const EAST_COLORS=["#9ea9b8","#ae805e","#b09dd4","#726f80"]
const EAST_EXTRA=[Vector2(-18,4),Vector2(17,13)]
static func east_level_label(region:int)->String:
	return "%s · ур. %d–%d"%[EAST_NAMES[region],15+region,17+region]

# Deterministic dry, legal sites separated from every existing spawn.
static func hunting_point(ground,center:Vector2,occupied:Array[Vector2])->Vector2:
	for i in range(120):
		var point:=center+Vector2.from_angle(i*2.39996)*sqrt(float(i))*.55
		if not ground.legal(point) or ground.water_depth(point)>.1:continue
		if point.x<283 or point.x>454 or absf(point.y)>123:continue
		var clear:=true
		for other in occupied:
			if point.distance_squared_to(other)<9.0:
				clear=false
				break
		if clear:return point
	return Vector2.INF
'''),
])
edit("field/world_map.gd",[
 ('["stone",G.Map.EAST_SITES[0],G.Map.EAST_NAMES[0]],["stone",G.Map.EAST_SITES[1],G.Map.EAST_NAMES[1]],','["stone",G.Map.EAST_SITES[0],"Вересковый тракт (15–17)"],["stone",G.Map.EAST_SITES[1],"Янтарный луг (16–18)"],'),
 ('["stone",G.Map.EAST_SITES[2],G.Map.EAST_NAMES[2]],["village",G.Map.EAST_SITES[3],G.Map.EAST_NAMES[3]],','["stone",G.Map.EAST_SITES[2],"Лиловый кряж (17–19)"],["village",G.Map.EAST_SITES[3],"Дальний дозор (18–20)"],'),
])
edit("ford/creature.gd",[
 ('var kiln_role:=""','var kiln_role:=""\nvar east_goal:=""'),
])
p=root/"ford/creature.gd"
with p.open("a",encoding="utf-8") as f:f.write('''
# Reuse the original animated model and textures, with a locally duplicated
# material. Do not tint the resource shared by all instances of the species.
func eastern_variant(region:int)->void:
	title=Ground.Map.EAST_VARIANTS[region]
	east_goal=Ground.Map.EAST_GOALS[region]
	var tint:=Color(Ground.Map.EAST_COLORS[region])
	for child in find_children("*","MeshInstance3D",true,false):
		var mesh_node:MeshInstance3D=child
		if mesh_node.mesh==null:continue
		for i in mesh_node.mesh.get_surface_count():
			var base:=mesh_node.get_active_material(i)
			if not base is StandardMaterial3D:continue
			var mat:=base.duplicate() as StandardMaterial3D
			mat.albedo_color=mat.albedo_color.lerp(mat.albedo_color*tint,.72)
			mesh_node.set_surface_override_material(i,mat)
	# Scale the whole rig slightly; gameplay hit radius and kind remain unchanged.
	scale*=1.04
''')
edit("ford/world.gd",[
 ('\t\t\tmobs.back().title=["Трактовый волк","Янтарный вепрь","Кряжевый сланцевик","Дозорный медведь"][region]',
  '''			mobs.back().title=["Трактовый волк","Янтарный вепрь","Кряжевый сланцевик","Дозорный медведь"][region]
			mobs.back().east_goal=Map.EAST_GOALS[region]
	# Eight additional eastern opponents, without exceeding world boundaries.
	var occupied:Array[Vector2]=[]
	for mob in mobs:occupied.append(mob.home)
	for region in Map.EAST_SITES.size():
		for j in Map.EAST_EXTRA.size():
			var point:=Map.hunting_point(ground,Map.EAST_SITES[region]+Map.EAST_EXTRA[j],occupied)
			if not point.is_finite():continue
			var kind:int=[1,5,2,4][region]
			spawn_mob(point,16+region+j,260+region*2+j,false,kind)
			mobs.back().eastern_variant(region)
			occupied.append(mobs.back().home)'''),
 ('\tif victim.kind==1 and victim.home.distance_to(Map.WOLF_DEN)<15:profile.mark_yard("wolves")','\tif not victim.east_goal.is_empty():profile.mark_yard(victim.east_goal)\n\tif victim.kind==1 and victim.home.distance_to(Map.WOLF_DEN)<15:profile.mark_yard("wolves")'),
 ('\t\tvar tier:int=15+Map.east_region(actor)\n\t\thud.target_name.text="%s · ур. %d–%d"%[sector,tier,tier+2]','\t\thud.target_name.text=Map.east_level_label(Map.east_region(actor))'),
 ('\tquest_marker.text=("!  " if profile.quest_state==0 else ("?  " if profile.quest_state==1 and profile.quest_kills>=3 else ""))+Sites.TITLES.elder','''	for role in Sites.ROLES:
		var mark:=""
		if role=="elder" and profile.quest_state<2:
			mark="!  " if profile.quest_state==0 else ("?  " if profile.quest_kills>=3 else "")
		elif profile.yard_step<profile.YARD_JOBS.size():
			var job:Dictionary=profile.YARD_JOBS[profile.yard_step]
			var gate:bool=profile.mine_quest==2 if profile.yard_step>=profile.MINE_GATE else profile.quest_state==2
			if gate and job.role==role:
				if profile.yard_active:
					mark="?  " if profile.yard_ready() else ""
				elif profile.level()>=int(job.level):
					mark="!  "
		village.tags[role].text=mark+Sites.TITLES[role]'''),
])
edit("ford/valley.gd",[
 ('\t\tsite.position=G.point(at)\n\t\tmatch index:', '''		site.position=G.point(at)
		var zone:=Label3D.new()
		zone.text=G.Map.east_level_label(index)
		zone.font_size=38
		zone.pixel_size=.012
		zone.billboard=BaseMaterial3D.BILLBOARD_ENABLED
		zone.modulate=Color("#ffe2a4")
		zone.outline_size=7
		zone.visibility_range_end=28
		site.add_child(zone)
		zone.position.y=8.7 if index==3 else 4.8 if index==2 else 3.5
		match index:'''),
])
edit("integration-tests/preview_test.gd",[
 ('\tprint("C3 V034 ONLINE PASS', '''	var east_hero:=Hero.new()
	east_hero.race="Человек"
	east_hero.origin="Ратник"
	east_hero.nickname="EastTest"
	east_hero.grant_starter_gear()
	east_hero.quest_state=2
	east_hero.mine_quest=2
	east_hero.yard_step=7
	east_hero.total_xp=Hero.Experience.START[15]
	var east_map=preload("res://ford/landmarks.gd")
	if Hero.YARD_JOBS.size()!=11:
		fail("Old quest indexes or new count wrong");return
	var east_ground=preload("res://ford/ground.gd").new()
	var reserved:Array[Vector2]=[]
	for region in 4:
		for offset in [Vector2(-12,-8),Vector2(10,8),Vector2(0,-13),Vector2(-10,10),Vector2(15,-6)]:
			reserved.append(east_map.EAST_SITES[region]+offset)
	for region in 4:
		var job:Dictionary=Hero.YARD_JOBS[7+region]
		east_hero.total_xp=maxi(east_hero.total_xp,Hero.Experience.START[int(job.level)-1])
		var before_xp:=east_hero.total_xp
		var before_adena:=east_hero.adena
		if not east_hero.yard_action(job.role) or east_hero.yard_ready():
			fail("Cannot accept east quest");return
		east_hero.mark_yard("wolves")
		if east_hero.yard_count!=0:
			fail("Wrong zone counted");return
		for i in int(job.count)+2:east_hero.mark_yard(east_map.EAST_GOALS[region])
		if not east_hero.yard_ready() or east_hero.yard_count!=int(job.count):
			fail("East objective progression failed");return
		var state:Dictionary=Codec.snapshot(east_hero)
		var row_data:Dictionary={"name":east_hero.nickname,"race":east_hero.race,"discipline":east_hero.origin,"look":east_hero.appearance,"state":JSON.parse_string(JSON.stringify(state))}
		var restored:=Codec.load_row(row_data)
		if restored==null or restored.yard_step!=7+region or not restored.yard_ready():
			fail("East quest save roundtrip failed");return
		if not east_hero.yard_action(job.role) or east_hero.total_xp!=before_xp+int(job.xp) or east_hero.adena!=before_adena+int(job.coins) or east_hero.yard_count!=0 or east_hero.yard_active:
			fail("East quest reward wrong");return
		for j in 2:
			var point:Vector2=east_map.hunting_point(east_ground,east_map.EAST_SITES[region]+east_map.EAST_EXTRA[j],reserved)
			if not point.is_finite() or not east_ground.legal(point) or east_ground.water_depth(point)>.1:
				fail("East spawn illegal");return
			var creature:=preload("res://ford/creature.gd").new()
			get_tree().root.add_child(creature)
			creature.setup(point,16+region+j,260+region*2+j,false,[1,5,2,4][region])
			creature.eastern_variant(region)
			if creature.east_goal!=job.goal or creature.title!=east_map.EAST_VARIANTS[region]:
				fail("East variant failed");return
			creature.free()
			reserved.append(point)
	if east_hero.yard_step!=11 or east_hero.level()<20 or east_hero.yard_action("elder"):
		fail("Quest chain did not finish");return
	print("C3 EAST 0347 PASS: four quests, rewards, save roundtrip, eight legal variant spawns")
	print("C3 V034 ONLINE PASS'''),
])
print("C3 0347 eastern lands patch applied")
