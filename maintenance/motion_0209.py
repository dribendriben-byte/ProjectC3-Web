"""C3 0.20.9: authored skeletal clips, navigation sweeps, magic visuals.
Additive after armor_0208.py; keep game rules, saves and locations.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(path,pairs):
    p=root/path;s=p.read_text(encoding="utf-8")
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f"{path}: anchor {a[:90]!r} has {s.count(a)} matches")
        s=s.replace(a,b,1)
    p.write_text(s,encoding="utf-8")
def append(path,body):
    p=root/path;p.write_text(p.read_text(encoding="utf-8")+"\n"+body,encoding="utf-8")

# Reusable Godot Animation resources, authored in the rig's own rest space.
# No runtime bone resets and no root translation baked into the locomotion clips.
(root/"ford/motion_clips.gd").write_text('''extends RefCounted

const NAMES:=["idle","walk","run","melee","cast","hurt","death"]
const DURATIONS:=[2.6,.94,.66,.38,.72,.24,1.1]
const JOINTS:=["upperarm_l","upperarm_r","lowerarm_l","lowerarm_r","thigh_l","thigh_r","calf_l","calf_r","spine_03"]

static func angles(name_:String,t:float)->Array:
	var wave:=sin(TAU*t)
	var left:float=0.0
	var right:float=0.0
	var arm:float=0.0
	var twist:float=0.0
	var bow:float=.018*sin(TAU*t)
	var elbow_l:float=-.14
	var elbow_r:float=-.14
	var knee_l:float=0.0
	var knee_r:float=0.0
	match name_:
		"walk","run":
			var power:=.32 if name_=="walk" else .62
			left=wave*power
			right=-left
			arm=wave*power*.70
			knee_l=maxf(0.0,-wave)*power*1.10
			knee_r=maxf(0.0,wave)*power*1.10
			twist=wave*.07
			bow=.04 if name_=="walk" else .12
		"melee":
			# Anticipation, forward strike, recovery.
			var wind:=sin(PI*clampf(t/.30,0,1)) if t<.30 else 0.0
			var hit:=sin(PI*clampf((t-.18)/.82,0,1))
			arm=-.52*wind+1.30*hit
			elbow_r=-.24-.66*wind-.22*hit
			twist=-.24*wind+.30*hit
			bow=.09*hit
		"cast":
			var lift:=sin(PI*t)
			arm=.86*lift
			elbow_l=-.14-.75*lift
			elbow_r=elbow_l
			bow=-.09*lift
		"hurt":
			bow=-.20*sin(PI*t)
			twist=.11*sin(PI*t)
		"death":
			bow=.34*t
			knee_l=.38*t
			knee_r=.38*t
	var left_arm:float=-arm*.18 if name_=="melee" else -arm
	var right_arm:float=arm
	return [
		[Vector3.BACK,-1.24,Vector3.RIGHT,left_arm],
		[Vector3.BACK,1.24,Vector3.RIGHT,right_arm],
		[Vector3.RIGHT,elbow_l,Vector3.ZERO,0.0],
		[Vector3.RIGHT,elbow_r,Vector3.ZERO,0.0],
		[Vector3.RIGHT,left,Vector3.ZERO,0.0],
		[Vector3.RIGHT,right,Vector3.ZERO,0.0],
		[Vector3.RIGHT,knee_l,Vector3.ZERO,0.0],
		[Vector3.RIGHT,knee_r,Vector3.ZERO,0.0],
		[Vector3.UP,twist,Vector3.RIGHT,bow]
	]

static func build(owner_:Node3D,rig:Skeleton3D)->AnimationPlayer:
	var player:=AnimationPlayer.new()
	player.name="C3MotionClips"
	owner_.add_child(player)
	player.root_node=NodePath("..")
	player.callback_mode_process=AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	var library:=AnimationLibrary.new()
	var path:=str(owner_.get_path_to(rig))
	for clip in NAMES.size():
		var anim:=Animation.new()
		anim.length=DURATIONS[clip]
		anim.loop_mode=Animation.LOOP_LINEAR if clip<3 else Animation.LOOP_NONE
		var samples:=maxi(8,ceili(anim.length*24))
		for k in JOINTS.size():
			var index:=rig.find_bone(JOINTS[k])
			if index<0:continue
			var axis_map:=rig.get_bone_global_rest(index).basis.orthonormalized().inverse()
			var rest:=rig.get_bone_rest(index).basis.orthonormalized().get_rotation_quaternion()
			var track:=anim.add_track(Animation.TYPE_ROTATION_3D)
			anim.track_set_path(track,NodePath(path+":"+JOINTS[k]))
			for frame in range(samples+1):
				var t:=float(frame)/samples
				var values:Array=angles(NAMES[clip],t)[k]
				var axis:Vector3=values[0]
				var axis2:Vector3=values[2]
				var q:=Quaternion((axis_map*axis).normalized(),float(values[1]))
				if not axis2.is_zero_approx():q=Quaternion((axis_map*axis2).normalized(),float(values[3]))*q
				anim.rotation_track_insert_key(track,t*anim.length,(rest*q).normalized())
		library.add_animation(NAMES[clip],anim)
	player.add_animation_library("",library)
	return player
''',encoding="utf-8")
p=root/"ford/race_visual.gd";s=p.read_text(encoding="utf-8")
s=s.replace('var idle_clock:=0.0','var idle_clock:=0.0\nvar clip_player:AnimationPlayer\nvar clip_state:="idle"\nvar action_time:=0.0\nvar action_state:=""\nvar previous_attack:=0.0')
s=s.replace('animate(0,0,0)\n\tsync_outfit({})','clip_player=preload("res://ford/motion_clips.gd").build(self,skeleton)\n\tclip_player.play("idle")\n\tclip_player.advance(0.0)\n\tsync_outfit({})')
a=s.index("func animate(dt:float,travel:float,attack:float)->void:")
b=s.index("\nfunc sync_weapon(",a)
s=s[:a]+'''func request_motion(name_:String,duration:float)->void:
	if clip_player==null or not clip_player.has_animation(name_):return
	action_state=name_
	action_time=duration
	clip_state=name_
	clip_player.stop(true)
	clip_player.play(name_,.08)
	clip_player.advance(0.0)

func animate(dt:float,travel:float,attack:float)->void:
	if clip_player==null:return
	if attack>previous_attack+.12 and action_state not in ["cast","death"]:
		request_motion("melee",.38)
	previous_attack=attack
	action_time=maxf(0.0,action_time-dt)
	var speed:=travel/maxf(dt,.0001)
	var next:="idle"
	if action_time>0.0:next=action_state
	elif speed>.10:next="run" if speed>2.1 else "walk"
	if next!=clip_state:
		clip_state=next
		clip_player.play(next,.13)
	clip_player.speed_scale=clampf(speed/(3.6 if next=="run" else 1.65),.55,1.5) if next in ["walk","run"] else 1.0
	clip_player.advance(dt)
''' + s[b:]
if 'clip_player=preload("res://ford/motion_clips.gd")' not in s:raise RuntimeError("Clip install anchor missing")
p.write_text(s,encoding="utf-8")

# Collision sweep is shared between click paths, manual movement and mobs.
# Small substeps prevent traversing blocked scenery in a single large frame.
append("ford/ground.gd",'''
func segment_clear(a:Vector2,b:Vector2,spacing:float=.12)->bool:
	var n:=maxi(1,ceili(a.distance_to(b)/spacing))
	for i in range(1,n+1):
		if not legal(a.lerp(b,float(i)/n)):return false
	return true

func swept_move(start:Vector2,delta:Vector2,slide:bool=true)->Vector2:
	var n:=maxi(1,ceili(delta.length()/.10))
	var step:=delta/float(n)
	var result:=start
	for i in n:
		if legal(result+step):result+=step
		elif slide:
			if legal(result+Vector2(step.x,0)):result.x+=step.x
			if legal(result+Vector2(0,step.y)):result.y+=step.y
		else:break
	return result

func sight_clear(a:Vector2,b:Vector2)->bool:
	# Block tall obstacles only; low stumps/rocks do not interrupt a ranged cast.
	# Legacy obstacle records contain only XZ extents, so height is inferred from
	# authored footprint. Leave river out: arrows may cross water.
	for block in blocks:
		var half:=Vector2(float(block[2]),float(block[3]))
		if maxf(half.x,half.y)<.65:continue
		var centre:=Vector2(float(block[0]),float(block[1]))
		var direction:=b-a
		var enter:=.001
		var leave:=.999
		for axis in 2:
			var delta:float=direction[axis]
			var low:float=centre[axis]-half[axis]
			var high:float=centre[axis]+half[axis]
			if absf(delta)<.00001:
				if a[axis]<low or a[axis]>high:enter=2.0;break
			else:
				var first:float=(low-a[axis])/delta
				var last:float=(high-a[axis])/delta
				enter=maxf(enter,minf(first,last))
				leave=minf(leave,maxf(first,last))
		if enter<=leave:return false
	return true
''')
p=root/"ford/world.gd";s=p.read_text(encoding="utf-8")
old='''		var steps:=maxi(1,ceili(delta.length()/.10))
		var slice_:=delta/float(steps)
		for i in steps:
			if ground.legal(actor+slice_):actor+=slice_
			elif ground.legal(actor+Vector2(slice_.x,0)):actor.x+=slice_.x
			elif ground.legal(actor+Vector2(0,slice_.y)):actor.y+=slice_.y'''
if s.count(old)!=1:raise RuntimeError("Joystick collision anchor changed")
s=s.replace(old,'\t\tactor=ground.swept_move(actor,delta)',1)
old='''			if gap<=travel:
				actor=route[0]
				route.remove_at(0)
				travel-=gap
			else:
				actor=actor.move_toward(route[0],travel)
				travel=0'''
new='''			var next_point:=actor.move_toward(route[0],travel)
			var safe:Vector2=ground.swept_move(actor,next_point-actor,false)
			if not safe.is_equal_approx(next_point):
				actor=safe
				route.clear()
				break
			actor=safe
			if gap<=travel:
				route.remove_at(0)
				travel-=gap
			else:travel=0'''
if s.count(old)!=1:raise RuntimeError("Click path anchor changed")
s=s.replace(old,new,1)
s=s.replace('\tif collecting!=null and actor.distance_to(collecting.point)<=1.65: take_pile()', '\tactor=resolve_body_spacing(prev,actor)\n\tif collecting!=null and actor.distance_to(collecting.point)<=1.65: take_pile()',1)
s=s.replace('if actor.distance_to(target.flat())<=action_range("hit") and attack_wait<=0:','if actor.distance_to(target.flat())<=action_range("hit") and attack_wait<=0 and ground.sight_clear(actor,target.flat()):',1)
s=s.replace('elif target!=null and pending!="" and actor.distance_to(target.flat())<=action_range(pending):','elif target!=null and pending!="" and actor.distance_to(target.flat())<=action_range(pending) and ground.sight_clear(actor,target.flat()):',1)
s=s.replace('func cast(sk: Dictionary) -> void:\n','func cast(sk: Dictionary) -> void:\n\tif race_visual!=null:race_visual.request_motion("cast",.72)\n\tif profile.mystic() and not Skills.offensive(sk.effect):spell_visual(hero.position+Vector3.UP*1.0,hero.position+Vector3.UP*.8,"arcane")\n',1)
s=s.replace('\t\tdeath_wait=maxf(0,death_wait-dt)\n','\t\tif race_visual!=null:\n\t\t\tif race_visual.action_state!="death":race_visual.request_motion("death",1.1)\n\t\t\trace_visual.animate(dt,0,0)\n\t\tdeath_wait=maxf(0,death_wait-dt)\n',1)
s=s.replace('\t\t\t\thurt_motion=.22','\t\t\t\thurt_motion=.22\n\t\t\t\tif race_visual!=null and race_visual.action_time<=0:race_visual.request_motion("hurt",.24)',1)
# The damage stays synchronous with existing server/client combat; projectile is
# visual only, tracks the selected mob's position at launch.
s=s.replace('func attack(amount: int,kind: String="hit") -> void:\n','''func attack(amount: int,kind: String="hit") -> void:
	if target==null or target.hp<=0:return
	var weapon_id:String=profile.equipment.get("Оружие","")
	if Loot.ITEMS.has(weapon_id) and Loot.ITEMS[weapon_id][6] in ["staff","bow"]:
		spell_visual(hero.position+Vector3.UP*1.12,target.position+Vector3.UP*.75,"arrow" if Loot.ITEMS[weapon_id][6]=="bow" else "arcane")
''',1)
s+='''
func resolve_body_spacing(previous:Vector2,candidate:Vector2)->Vector2:
	if previous.is_equal_approx(candidate):return candidate
	var blockers:Array=[]
	if not town:
		for mob in mobs:
			if mob.hp>0:blockers.append([mob.flat(),.60 if mob.kind==2 else .48])
	else:
		for npc in trainers+quest_npcs+[merchant,smith]:
			if is_instance_valid(npc) and npc.visible:
				blockers.append([Vector2(npc.position.x,npc.position.z),.43])
	var result:=candidate
	for entry in blockers:
		var centre:Vector2=entry[0]
		var radius:float=entry[1]
		var offset:=result-centre
		var gap:=offset.length()
		if gap>=radius or gap>=previous.distance_to(centre):continue
		if gap<.0001:offset=previous-centre
		if offset.is_zero_approx():offset=Vector2.RIGHT
		var corrected:=centre+offset.normalized()*radius
		if ground.segment_clear(previous,corrected):result=corrected
		else:result=previous
	return result

func spell_visual(start:Vector3,end:Vector3,style:String)->void:
	var fx:=preload("res://ford/spell_flight.gd").new()
	add_child(fx)
	fx.launch(start,end,style)
'''
p.write_text(s,encoding="utf-8")
p=root/"ford/creature.gd";s=p.read_text(encoding="utf-8")
old='''		var next:=previous.move_toward(goal,speed*dt)
		if navigation==null or navigation.legal(next): position=Ground.point(next)'''
new='''		var next:=previous.move_toward(goal,speed*dt)
		if navigation!=null:next=navigation.swept_move(previous,next-previous)
		position=Ground.point(next)'''
if s.count(old)!=1:raise RuntimeError("Creature collision anchor changed")
s=s.replace(old,new,1)
p.write_text(s,encoding="utf-8")

# Lightweight bounded projectile effect, with emissive core and tapered ribbon.
(root/"ford/spell_flight.gd").write_text('''extends Node3D
var from_:Vector3
var to_:Vector3
var elapsed:=0.0
var duration:=.35
var style:="arcane"
var mesh:=ImmediateMesh.new()
var material:=StandardMaterial3D.new()
var core:MeshInstance3D
var tone:=Color("#89baff")
func launch(start:Vector3,end:Vector3,kind:String)->void:
	from_=start
	to_=end
	style=kind
	position=start
	duration=clampf(start.distance_to(end)/16.0,.13,.62)
	if kind=="arrow":tone=Color("#ffe3a2")
	material.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
	material.vertex_color_use_as_albedo=true
	material.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA
	material.cull_mode=BaseMaterial3D.CULL_DISABLED
	var ribbon:=MeshInstance3D.new()
	ribbon.mesh=mesh
	ribbon.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(ribbon)
	core=MeshInstance3D.new()
	var sphere:=SphereMesh.new()
	sphere.radius=.075 if kind=="arcane" else .035
	sphere.height=sphere.radius*2.0
	sphere.radial_segments=12
	sphere.rings=6
	var m:=StandardMaterial3D.new()
	m.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color=tone.lightened(.5)
	sphere.material=m
	core.mesh=sphere
	core.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(core)
func point(t:float)->Vector3:
	var p:=from_.lerp(to_,clampf(t,0,1))
	p.y+=sin(PI*clampf(t,0,1))*(.22 if style=="arrow" else .38)
	return p-from_
func _process(dt:float)->void:
	elapsed+=dt
	var t:=clampf(elapsed/duration,0,1)
	core.position=point(t)
	mesh.clear_surfaces()
	mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES,material)
	var direction:Vector3=(to_-from_).normalized()
	var side:=direction.cross(Vector3.UP).normalized()
	if side.is_zero_approx():side=Vector3.RIGHT
	for i in 8:
		var fraction:=float(i)/8.0
		var a:=point(t-fraction*.30)
		var b:=point(t-(fraction+.125)*.30)
		var width:float=(.075 if style=="arcane" else .023)*(1-fraction)
		for axis in [side,Vector3.UP]:
			var offset:Vector3=axis*width
			mesh.surface_set_color(Color(tone,(1-fraction)*.75))
			for p in [a-offset,a+offset,b+offset,a-offset,b+offset,b-offset]:
				mesh.surface_add_vertex(p)
	mesh.surface_end()
	if elapsed>=duration:queue_free()
''',encoding="utf-8")

(root/"motion_0209_test.gd").write_text('''extends SceneTree
const Race=preload("res://ford/race_visual.gd")
const Ground=preload("res://ford/ground.gd")
func _initialize()->void:
	call_deferred("check")
func fail(message:String)->void:
	push_error(message)
	quit(1)
func check()->void:
	for race in ["Человек","Эльф","Тёмный эльф","Орк","Гном"]:
		for gender in ["male","female"]:
			var v:=Race.new()
			root.add_child(v)
			if not v.install(race,gender):
				fail("Rig load failed");return
			for clip in ["idle","walk","run","melee","cast","hurt","death"]:
				if not v.clip_player.has_animation(clip):
					fail("Missing clip "+clip);return
				var anim:Animation=v.clip_player.get_animation(clip)
				if anim.get_track_count()!=9 or anim.track_get_key_count(0)<8:
					fail("Invalid animation channels");return
			for i in 30:v.animate(1.0/60.0,.055,0.0)
			if v.clip_state!="run":
				fail("Run state not selected");return
			v.request_motion("cast",.72)
			v.animate(.016,0,0)
			if v.clip_state!="cast":
				fail("Cast state not selected");return
			root.remove_child(v)
			v.free()
	var nav:=Ground.new()
	var start:=Vector2(-5,5)
	if not nav.legal(start):start=Vector2(-5,1.7)
	var end:=nav.swept_move(start,Vector2(60,0),false)
	if not nav.legal(end) or not nav.segment_clear(start,end) or end.distance_to(start)>=59:
		fail("Collision sweep crossed blocked terrain");return
	var fx=preload("res://ford/spell_flight.gd").new()
	root.add_child(fx)
	fx.launch(Vector3.ZERO,Vector3(4,1,3),"arcane")
	await process_frame
	if fx.core==null:
		fail("Spell flight missing core");return
	fx.free()
	print("C3 MOTION 0209 PASS: 70 clips, movement sweeps and spell effects")
	quit(0)
''',encoding="utf-8")
print("C3 0209 clip, collision and spell patch applied")
