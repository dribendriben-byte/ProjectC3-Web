"""v0.34.6: optional adaptive render scale, cheaper map/UI, decor and network.
No changes to combat timing, collisions, character progression or server schema.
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

edit("project.godot",[('config/version="0.34.5-multiplayer"','config/version="0.34.6-performance"')])
(root/"field/adaptive_scale.gd").write_text('''extends RefCounted
# A slow feedback controller. Never raise rendering above the user's chosen scale.
var ceiling:=1.0
var scale_now:=1.0
var elapsed:=0.0
var frames:=0
var good_windows:=0
var target:=60.0
func reset(max_scale:float,cap:int)->void:
	ceiling=clampf(max_scale,.50,1.0)
	scale_now=ceiling
	target=float(cap) if cap>0 else 60.0
	elapsed=0
	frames=0
	good_windows=0

func sample(dt:float)->float:
	if dt<=0 or dt>.25:
		elapsed=0
		frames=0
		good_windows=0
		return scale_now
	elapsed+=dt
	frames+=1
	if elapsed<2.0:return scale_now
	var fps:=float(frames)/elapsed
	elapsed=0
	frames=0
	if fps<target*.88:
		scale_now=maxf(.50,scale_now-.10)
		good_windows=0
	elif fps>=target*.97:
		good_windows+=1
		if good_windows>=3:
			scale_now=minf(ceiling,scale_now+.05)
			good_windows=0
	else:good_windows=0
	return scale_now
''',encoding="utf-8")
edit("field/options_window.gd",[
 ('choices(row("Разрешение 3D"),["60%","85%","100%"],P.v(cfg,"scale"),option.bind("scale"))',
  'choices(row("Разрешение 3D"),["60%","85%","100%"],P.v(cfg,"scale"),option.bind("scale"))\n\t\t\ttoggle("Авторазрешение (при падении FPS)","adaptive_scale")'),
])
edit("field/village_ui.gd",[
 ('var tab:="audio"','var tab:="audio"\nvar adaptive:=preload("res://field/adaptive_scale.gd").new()'),
 ('vp.scaling_3d_scale=P.SCALES[P.v(config,"scale")]','vp.scaling_3d_scale=P.SCALES[P.v(config,"scale")]\n\tadaptive.reset(vp.scaling_3d_scale,P.CAPS[P.v(config,"cap")])'),
])
p=root/"field/village_ui.gd"
with p.open("a",encoding="utf-8") as f:f.write('''
func sample_render_scale(dt:float)->void:
	if not bool(P.v(config,"adaptive_scale")) or h.test_started>0:return
	var vp:Viewport=w.get_viewport()
	var next_scale:=adaptive.sample(dt)
	if absf(vp.scaling_3d_scale-next_scale)>.005:
		vp.scaling_3d_scale=next_scale
''')
edit("ford/world.gd",[
 ('if not is_node_ready() or hud.shade.visible: return\n\tvar keyboard','if not is_node_ready() or not in_world or hud.shade.visible: return\n\tmenus.sample_render_scale(dt)\n\tvar keyboard'),
])
# Map draws only points visible in its viewport; full map still includes all mobs.
# Avoid expensive circle tessellation and commands for hundreds of offscreen dots.
edit("field/world_map.gd",[
 ('\tfor p in creatures:\n\t\tpoint(at(p),1.65 if large else 1.25,Color("#fa786e"))','\tvar visible_rect:=Rect2(Vector2.ZERO,size).grow(5.0)\n\tfor p in creatures:\n\t\tvar q:=at(p)\n\t\tif visible_rect.has_point(q):point(q,1.65 if large else 1.25,Color("#fa786e"))'),
 ('\t\tvar q:=at(p)\n\t\tdraw_circle(q,3.3','\t\tvar q:=at(p)\n\t\tif not visible_rect.has_point(q):continue\n\t\tdraw_circle(q,3.3'),
 ('\t\temblem(loc[0],at(loc[1]),13. if large else 10.4)','\t\tvar q:=at(loc[1])\n\t\tif visible_rect.grow(8).has_point(q):emblem(loc[0],q,13. if large else 10.4)'),
 ('\t\tfor p:Vector2 in SITES.PLACES.values():\n\t\t\tdraw_circle(at(p),2.2,Color("#22463e"),true,-1,true)\n\t\t\tdraw_circle(at(p),1.42,Color("#b6f4ab"),true,-1,true)','\t\tfor p:Vector2 in SITES.PLACES.values():\n\t\t\tvar q:=at(p)\n\t\t\tif not visible_rect.has_point(q):continue\n\t\t\tdraw_circle(q,2.2,Color("#22463e"),true,-1,true)\n\t\t\tdraw_circle(q,1.42,Color("#b6f4ab"),true,-1,true)'),
])
# Update actual cooldown state on all 30 slots but redraw only visible controls.
# Hidden slots repaint on the first visible frame, avoiding a stale icon on page switch.
edit("field/skill_button.gd",[
 ('\tset_process(false)\n\nfunc display','\tset_process(false)\n\tvisibility_changed.connect(repaint_when_visible)\n\nfunc repaint_when_visible()->void:\n\tif is_visible_in_tree():queue_redraw()\n\nfunc display'),
 ('\tqueue_redraw()\n\nfunc flash_cast','\tif is_visible_in_tree():queue_redraw()\n\nfunc flash_cast'),
])
# Purely decorative NPC poses at 25 Hz; all other village logic remains at the
# original cadence. Accumulate dt so the idle and look direction keep their speed.
edit("ford/settlement.gd",[
 ('func animate(dt:float,actor:Vector2) -> void:\n\ttime+=dt\n\tfor i in ROLES.size():\n\t\tvar n:Node3D=people[ROLES[i]]\n\t\tif actor.distance_squared_to(PLACES[ROLES[i]])>576: continue\n\t\tFolk.walk(n,0,0,0,time+i)\n\t\tif actor.distance_to(PLACES[ROLES[i]])<3:\n\t\t\tvar d:Vector2=actor-PLACES[ROLES[i]]\n\t\t\tn.rotation.y=lerp_angle(n.rotation.y,atan2(d.x,d.y),1-exp(-3*dt))',
  '''var decorative_elapsed:=0.0
func animate(dt:float,actor:Vector2) -> void:
	time+=dt
	decorative_elapsed+=dt
	if decorative_elapsed>=.04:
		var elapsed:=decorative_elapsed
		decorative_elapsed=0.0
		for i in ROLES.size():
			var n:Node3D=people[ROLES[i]]
			var delta:Vector2=actor-PLACES[ROLES[i]]
			var d2:=delta.length_squared()
			if d2>576:continue
			Folk.walk(n,0,0,0,time+i)
			if d2<9:
				n.rotation.y=lerp_angle(n.rotation.y,atan2(delta.x,delta.y),1-exp(-3*elapsed))'''),
])
# Expensive peer presence queries remain fast during movement/combat.
# Idle with no nearby players uses a slower heartbeat, well inside lease expiry.
edit("ford/online_world.gd",[
 ('var action_started:=0','var action_started:=0\nvar last_sent_pos:=Vector2.INF\nvar last_sent_heading:=0.0\nvar last_sent_gear:Dictionary={}'),
 ('if tick_clock>=0.8 and not ticking:','if tick_clock>=presence_interval() and not ticking:'),
 ('if social_clock>=(2.0 if social_panel_visible() else 4.0) and not social_busy:','if social_clock>=social_interval(social_panel_visible(),not actors.is_empty(),not social.get("party",[]).is_empty()) and not social_busy:'),
 ('func poll_peers()->void:\n\tticking=true\n\tvar started:=Time.get_ticks_msec()','''static func idle_interval(moving:bool,nearby:bool,action_recent:bool)->float:
	return .8 if moving or nearby or action_recent else 1.6

static func social_interval(panel_open:bool,nearby:bool,in_party:bool)->float:
	return 2.0 if panel_open else (4.0 if nearby or in_party else 8.0)

func presence_interval()->float:
	var moving:bool=not last_sent_pos.is_finite() or last_sent_pos.distance_squared_to(w.actor)>.01 or absf(angle_difference(last_sent_heading,w.heading))>.06 or last_sent_gear!=w.profile.equipment
	var recent:=not last_action.is_empty() and Time.get_ticks_msec()-action_started<=2500
	return idle_interval(moving,not actors.is_empty(),recent)

func poll_peers()->void:
	ticking=true
	last_sent_pos=w.actor
	last_sent_heading=w.heading
	last_sent_gear=w.profile.equipment.duplicate()
	var started:=Time.get_ticks_msec()'''),
 ('w.hud.server_ping_ms=int(Time.get_ticks_msec()-started)','w.hud.server_ping_ms=int(result.get("rtt_ms",Time.get_ticks_msec()-started))'),
])
# Capture the HTTP RTT in the Fetch implementation, excluding delays before
# Godot resumes the coroutine. It still includes server processing and is not ICMP.
edit("entry/online_preview.gd",[
 ('const job = {done:false,response:""};','const job = {done:false,response:""};\n      const started=performance.now();'),
 ('job.response=JSON.stringify({data});','job.response=JSON.stringify({data,rtt_ms:Math.round(performance.now()-started)});'),
])
# Update browser mock tests: they are generated by the earlier transport patch.
p=root.parent/"test_browser_transport.cjs";s=p.read_text(encoding="utf-8")
s=s.replace('const job = {done:false,response:""};','const job = {done:false,response:""};\n      const started=performance.now();').replace('job.response=JSON.stringify({data});','job.response=JSON.stringify({data,rtt_ms:Math.round(performance.now()-started)});')
for a,b in [
 ("assert.deepEqual(await request(200,'[{\"slot\":1}]'),{data:[{slot:1}]});","const ok=await request(200,'[{\"slot\":1}]'); assert.deepEqual(ok.data,[{slot:1}]); assert.ok(Number.isFinite(ok.rtt_ms)&&ok.rtt_ms>=0);"),
 ("assert.deepEqual(await request(200,'true'),{data:true});","assert.equal((await request(200,'true')).data,true);"),
 ("assert.deepEqual(await request(200,'{\"access_token\":\"fake\"}'),{data:{access_token:\"fake\"}});","assert.deepEqual((await request(200,'{\"access_token\":\"fake\"}')).data,{access_token:\"fake\"});")
]:
    assert s.count(a)==1,a
    s=s.replace(a,b,1)
p.write_text(s,encoding="utf-8")
edit("integration-tests/preview_test.gd",[
 ('\tprint("C3 V034 ONLINE PASS','''	var adaptive_test:=preload("res://field/adaptive_scale.gd").new()
	adaptive_test.reset(1.0,60)
	for i in range(250):adaptive_test.sample(1.0/30.0)
	if adaptive_test.scale_now>=.85 or adaptive_test.scale_now<.50:
		fail("Adaptive downscale failed");return
	for i in range(1200):adaptive_test.sample(1.0/60.0)
	if adaptive_test.scale_now<=.60 or adaptive_test.scale_now>1.0:
		fail("Adaptive recovery failed");return
	adaptive_test.reset(.60,30)
	for i in range(180):adaptive_test.sample(1.0/30.0)
	if not is_equal_approx(adaptive_test.scale_now,.60):
		fail("30 FPS target or scale ceiling ignored");return
	var Net=preload("res://ford/online_world.gd")
	if Net.idle_interval(false,false,false)!=1.6 or Net.idle_interval(true,false,false)!=.8 or Net.idle_interval(false,false,true)!=.8 or Net.social_interval(false,false,false)!=8.0 or Net.social_interval(true,false,false)!=2.0:
		fail("Network cadence policy incorrect");return
	print("C3 PERF 0346 PASS: adaptive scale, recovery, FPS cap and network cadence")
	print("C3 V034 ONLINE PASS'''),
])
print("C3 0346 performance patch applied")
