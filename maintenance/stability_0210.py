"""C3 0.21.0 stability pass. Applied after all prior gameplay patches.
No new gameplay features or database changes. Existing save formats retained.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
bridge=Path(sys.argv[2])
def edit(path,pairs):
    p=root/path;s=p.read_text(encoding="utf-8")
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f"{path}: {s.count(a)} matches for {a[:110]!r}")
        s=s.replace(a,b,1)
    p.write_text(s,encoding="utf-8")

# Shared, immutable AnimationLibrary for rigs with identical tracks and rests.
edit("ford/motion_clips.gd",[
 ('const JOINTS:=','static var libraries:Dictionary={}\nconst JOINTS:='),
 ('var path:=str(owner_.get_path_to(rig))\n\tfor clip in NAMES.size():','''var path:=str(owner_.get_path_to(rig))
	var signature:=path
	for joint in JOINTS:
		var index:=rig.find_bone(joint)
		if index>=0:signature+="|"+str(rig.get_bone_rest(index))+"|"+str(rig.get_bone_global_rest(index).basis)
	if libraries.has(signature):
		player.add_animation_library("",libraries[signature])
		return player
	for clip in NAMES.size():'''),
 ('player.add_animation_library("",library)\n\treturn player','libraries[signature]=library\n\tplayer.add_animation_library("",library)\n\treturn player'),
])
# A request for a new action should blend from the current pose; restart
# only the same action, not every transition from locomotion.
edit("ford/race_visual.gd",[
 ('clip_state=name_\n\tclip_player.stop(true)\n\tclip_player.play(name_,.08)','''if clip_state==name_:clip_player.stop(true)
	clip_state=name_
	clip_player.play(name_,.08)'''),
])
# Cache NPC rig visibility. Inactive cities/fields don't render extra grass,
# and hidden portraits need only a single rendering when equipment changes.
p=root/"ford/world.gd";s=p.read_text(encoding="utf-8")
old='''	if race_visual!=null:
		hide_legacy_race_meshes(hero,race_visual)
		hero.scale=Vector3.ONE
		race_visual.sync_weapon(str(profile.equipment.get("Оружие","")))
		race_visual.sync_outfit(profile.equipment)'''
new='''	if race_visual!=null:
		hero.scale=Vector3.ONE
		race_visual.sync_weapon(str(profile.equipment.get("Оружие","")))
		race_visual.sync_outfit(profile.equipment)'''
if s.count(old)!=1:raise RuntimeError("HUD visual refresh anchor")
s=s.replace(old,new,1)
# Worn.fit is called on equipment/promotion events and can show old meshes;
# explicitly hide only when a change actually occurs, not every HUD update.
s=s.replace('preload("res://ford/worn.gd").fit(hero,profile.equipment)','preload("res://ford/worn.gd").fit(hero,profile.equipment)\n' if False else 'preload("res://ford/worn.gd").fit(hero,profile.equipment)')
lines=s.splitlines(keepends=True)
for i,line in enumerate(lines):
    if 'preload("res://ford/worn.gd").fit(hero,profile.equipment)' in line:
        indent=line[:len(line)-len(line.lstrip())]
        lines[i]=line+indent+'if race_visual!=null:hide_legacy_race_meshes(hero,race_visual)\n'
s="".join(lines)
# Height/width inference in sight_clear is approximate. Retain its behaviour,
# but skip allocation of blocker records for distant mobs.
s=s.replace('if mob.hp>0:blockers.append([mob.flat(),.60 if mob.kind==2 else .48])','if mob.hp>0 and mob.flat().distance_squared_to(candidate)<4.0:blockers.append([mob.flat(),.60 if mob.kind==2 else .48])')
# Don't build grass when the user turns it off, and don't draw it in town.
old='''	if ui_grass.is_empty():build_ui_grass()
	var grass_mode:=clampi(int(opts.get("grass",1)),0,2)
	for patch in ui_grass:
		patch.visible=grass_mode!=0
		patch.visibility_range_end=24.0 if grass_mode==1 else 0.0'''
new='''	ui_grass_mode=clampi(int(opts.get("grass",1)),0,2)
	if ui_grass_mode>0 and ui_grass.is_empty():build_ui_grass()
	for patch in ui_grass:
		patch.visible=ui_grass_mode!=0 and not town
		patch.visibility_range_end=18.0 if ui_grass_mode==1 else 0.0'''
if s.count(old)!=1:raise RuntimeError("Grass settings anchor")
s=s.replace(old,new,1).replace("var ui_grass:Array[MultiMeshInstance3D]=[]","var ui_grass:Array[MultiMeshInstance3D]=[]\nvar ui_grass_mode:=1",1)
# Frame measurement uses real monotonic time; background pauses invalidate
# the sample rather than reporting artificially excellent average FPS.
s=s.replace("var ui_bench_frames:=0","var ui_bench_frames:=0\nvar ui_bench_started:int=0\nvar ui_bench_last:int=0\nvar ui_bench_samples:PackedFloat32Array=PackedFloat32Array()",1)
s=s.replace("ui_bench_frames=0\n\tui_fps_label.visible=true","ui_bench_frames=0\n\tui_bench_started=Time.get_ticks_usec()\n\tui_bench_last=ui_bench_started\n\tui_bench_samples.clear()\n\tui_fps_label.visible=true",1)
a='''	if ui_bench_time>0:
		ui_bench_time-=dt
		ui_bench_frames+=1
		if ui_bench_time<=0 and ui_fps_label!=null:
			ui_fps_label.text="Тест: %.1f FPS" % (ui_bench_frames/20.0)
			ui_fps_label.visible=true
			ui_bench_time=-1.0'''
b='''	if ui_bench_time>0:
		var now:=Time.get_ticks_usec()
		var frame_ms:=float(now-ui_bench_last)/1000.0
		ui_bench_last=now
		if frame_ms>1500.0:
			ui_bench_time=-1.0
			ui_fps_label.text="Тест прерван"
		else:
			ui_bench_samples.append(frame_ms)
			ui_bench_frames+=1
			var seconds:=float(now-ui_bench_started)/1000000.0
			ui_bench_time=20.0-seconds
			if ui_bench_time<=0:
				var sample:=ui_bench_samples.duplicate()
				sample.sort()
				var p99:float=sample[mini(sample.size()-1,floori(sample.size()*.99))]
				var fps:=float(ui_bench_frames)/maxf(seconds,.001)
				ui_fps_label.text="%.1f FPS | p99 %.0f ms" % [fps,p99]
				ui_fps_label.visible=true
				ui_bench_time=-1.0
				print("C3 BENCHMARK: avg_fps=%.2f p99_frame_ms=%.2f frames=%d" % [fps,p99,ui_bench_frames])'''
if s.count(a)!=1:raise RuntimeError("Benchmark anchor")
s=s.replace(a,b,1)
s=s.replace('hud.place(hud.ui,ui_fps_label,Rect2(322,10,110,25))','hud.place(hud.ui,ui_fps_label,Rect2(322,10,238,25))',1)
s=s.replace('for mob in mobs:\n\t\tif mob.label!=null:mob.label.visible=ui_names==0 or mob==target','for patch in ui_grass:patch.visible=ui_grass_mode!=0 and not town\n\tfor mob in mobs:\n\t\tif mob.label!=null:mob.label.visible=ui_names==0 or mob==target',1)
p.write_text(s,encoding="utf-8")
# Mobile defaults are lighter, but explicit previously saved preferences win.
s=bridge.read_text(encoding="utf-8")
old='const defaults={layout:matchMedia("(pointer: coarse)").matches?"mobile":"desktop",quality:2,resolution:2,shadows:2,distance:2,grass:1,'
new='const mobileDevice=matchMedia("(pointer: coarse)").matches;\\n  const defaults={layout:mobileDevice?"mobile":"desktop",quality:mobileDevice?1:2,resolution:mobileDevice?1:2,shadows:mobileDevice?1:2,distance:mobileDevice?1:2,grass:1,'
new=new.replace("\\n","\n")
if s.count(old)!=1:raise RuntimeError("Mobile preferences anchor")
s=s.replace(old,new,1)
old='names:0,fps:1,aa:true,brightness:100'
if s.count(old)!=1:raise RuntimeError("FPS preferences anchor")
s=s.replace(old,'names:mobileDevice?1:0,fps:mobileDevice?0:1,aa:!mobileDevice,brightness:100',1)
bridge.write_text(s,encoding="utf-8")

# Check scene stability and resource reuse, without claiming headless FPS is
# equivalent to performance on a real phone GPU.
(root/"stability_0210_test.gd").write_text('''extends SceneTree
const Race=preload("res://ford/race_visual.gd")
func _initialize()->void:
	call_deferred("check")
func fail(message:String)->void:
	push_error(message)
	quit(1)
func check()->void:
	var a:=Race.new()
	var b:=Race.new()
	root.add_child(a)
	root.add_child(b)
	if not a.install("Эльф","female") or not b.install("Эльф","female"):
		fail("Identical rigs failed to load");return
	if a.clip_player.get_animation_library("")!=b.clip_player.get_animation_library(""):
		fail("Identical rigs do not share animation resources");return
	a.free()
	b.free()
	var w=preload("res://ford/ford.tscn").instantiate()
	root.add_child(w)
	await process_frame
	var nodes_before:=get_node_count()
	var started:=Time.get_ticks_usec()
	# Exercise the same regular UI refresh that runs while a player moves.
	for i in 180:
		w.update_ui()
	var ui_ms:=float(Time.get_ticks_usec()-started)/1000.0
	var nodes_after:=get_node_count()
	if nodes_after>nodes_before+10:
		fail("Regular HUD refresh leaked nodes");return
	if not w.hero.scale.is_equal_approx(Vector3.ONE):
		fail("Legacy scaling returned");return
	w.apply_ui_graphics({"quality":0,"grass":0,"shadows":0,"resolution":0,"fps":0,"aa":false})
	if Engine.max_fps!=30 or w.get_node("Sun").shadow_enabled:
		fail("Low performance preset not applied");return
	for patch in w.ui_grass:
		if patch.visible:fail("Grass visible on disabled preset");return
	w.apply_ui_graphics({"quality":1,"grass":1,"shadows":1,"resolution":1,"fps":1,"aa":false})
	if Engine.max_fps!=60 or not w.get_node("Sun").shadow_enabled:
		fail("Medium performance preset not applied");return
	for i in 90:
		await physics_frame
		if not w.actor.is_finite() or not w.ground.legal(w.actor):
			fail("Invalid hero position during soak");return
	print("C3 STABILITY METRICS: ui_180_ms=%.3f nodes_before=%d nodes_after=%d" % [ui_ms,nodes_before,nodes_after])
	print("C3 STABILITY 0210 PASS")
	quit(0)
''',encoding="utf-8")
print("C3 0210 stability optimizations and regression tests applied")
