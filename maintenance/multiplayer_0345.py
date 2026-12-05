"""C3 0.34.5: visual multiplayer sync and reliable social UI.
No server schema changes; _c3_motion is optional metadata in the existing
bounded gear payload. Never apply remote damage or trust a remote action.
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
edit("project.godot",[('config/version="0.34.4-fps"','config/version="0.34.5-multiplayer"')])
p=root/"ford/online_world.gd"
s=p.read_text(encoding="utf-8")
def change(a,b):
    global s
    if s.count(a)!=1:raise RuntimeError("Online anchor "+repr(a[:100]))
    s=s.replace(a,b,1)
change('var idle_clock:=0.0','''var idle_clock:=0.0
var last_peer_reply:=0.0
var action_serial:=0
var last_action:Dictionary={}
var action_started:=0
var invite_button:Button
var leave_button:Button
var send_button:Button
var social_dirty:=false
var social_error:=""
var social_notice:=""
const STANCES=["fists","sword","hammer","bow","staff"]''')
change('w=world\n\tw.hud.server_online=true','w=world\n\tlast_peer_reply=Time.get_ticks_msec()*.001\n\tw.hud.server_online=true')
change('if not disconnected:\n\t\t\tdisconnected=true','if not disconnected:\n\t\t\tdisconnected=true\n\t\t\tclear_peers()')
change('if social_clock>=4.0 and not social_busy:','if social_clock>=(2.0 if social_panel_visible() else 4.0) and not social_busy:')
change('if is_instance_valid(indicator):\n\t\tvar label_text','if Time.get_ticks_msec()*.001-last_peer_reply>10.0 and not actors.is_empty():\n\t\tclear_peers()\n\tif is_instance_valid(indicator):\n\t\tvar label_text')
change('''	for id in actors:
		var record:Dictionary=actors[id]
		var holder:Node3D=record.node
		var previous:=holder.position
		holder.position=holder.position.lerp(record.goal,1.0-exp(-5.0*dt))
		holder.rotation.y=lerp_angle(holder.rotation.y,float(record.heading),1.0-exp(-8.0*dt))
		var travel:=holder.position.distance_to(previous)
		record.phase=fposmod(float(record.phase)+travel*6.0,TAU)
		record.blend=lerpf(float(record.blend),clampf(travel/maxf(dt,.001)/2.0,0,1),minf(1,dt*9.0))
		var visual:Node3D=record.visual
		Folk.walk(visual,record.phase,record.blend,0.0,idle_clock)
		Folk.ready_hands(visual.get_node("Body"),Worn.stance(str(record.gear.get("Оружие",""))),0.0)
func poll_peers()->void:''','''	animate_peers(dt)

func capture_strike()->void:
	action_serial+=1
	action_started=Time.get_ticks_msec()
	var shot:String=str(w.shot_style)
	last_action={"seq":action_serial,"stance":str(w.strike_stance),"shot":shot,
		"contact":float(w.release_time if not shot.is_empty() else w.strike_contact),
		"duration":float(w.strike_duration),"heavy":not w.strike_skill.is_empty()}

func network_gear()->Dictionary:
	var gear:Dictionary=w.profile.equipment.duplicate()
	if not last_action.is_empty():
		var age:=Time.get_ticks_msec()-action_started
		if age<=2500:
			var motion:=last_action.duplicate()
			motion["age"]=age
			gear["_c3_motion"]=motion
	return gear

static func sanitize_motion(raw:Variant)->Dictionary:
	if not raw is Dictionary:return {}
	var seq:Variant=raw.get("seq")
	var age:Variant=raw.get("age")
	var contact:Variant=raw.get("contact")
	var duration:Variant=raw.get("duration")
	if not (seq is int or seq is float) or not (age is int or age is float) or not (contact is int or contact is float) or not (duration is int or duration is float):return {}
	if not is_finite(float(seq)) or not is_finite(float(age)) or not is_finite(float(contact)) or not is_finite(float(duration)):return {}
	if float(seq)<1 or float(seq)>1000000000 or float(age)<0 or float(age)>2500:return {}
	var stance:String=str(raw.get("stance",""))
	if stance not in STANCES:return {}
	var shot:String=str(raw.get("shot",""))
	return {"seq":int(seq),"stance":stance,"shot":shot.left(32),
		"contact":clampf(float(contact),.08,.65),"duration":clampf(maxf(float(duration),clampf(float(contact),.08,.65)+.12),.25,1.25),
		"heavy":bool(raw.get("heavy",false))}

func clear_peers()->void:
	for id in actors.keys():
		var node:Node3D=actors[id].node
		if is_instance_valid(node):node.queue_free()
	actors.clear()
	peers.clear()
	update_social_ui()

func animate_peers(dt:float)->void:
	for id in actors:
		var record:Dictionary=actors[id]
		var holder:Node3D=record.node
		var previous:=holder.position
		var goal:Vector3=record.goal
		if previous.distance_to(goal)>8.0:
			holder.position=goal
			previous=goal
		else:holder.position=previous.lerp(goal,1.0-exp(-5.0*dt))
		holder.rotation.y=lerp_angle(holder.rotation.y,float(record.heading),1.0-exp(-8.0*dt))
		var travel:=Vector2(holder.position.x-previous.x,holder.position.z-previous.z).length()
		var wet:=Ground.water_depth(Vector2(holder.position.x,holder.position.z))
		record.wet=lerpf(float(record.wet),wet,1.0-exp(-8.0*dt))
		record.phase=fposmod(float(record.phase)+lerpf(travel*6.0,dt*3.2,float(record.wet)),TAU)
		record.blend=lerpf(float(record.blend),clampf(travel/maxf(dt,.001)/2.0,0,1),minf(1,dt*9.0))
		var visual:Node3D=record.visual
		var body:Node3D=visual.get_node("Body")
		var stance:=Worn.stance(str(record.gear.get("Оружие","")))
		Folk.walk(visual,record.phase,record.blend,record.wet,idle_clock)
		Folk.ready_hands(body,stance,record.wet)
		var motion:Dictionary=record.motion
		if not motion.is_empty() and float(record.motion_elapsed)<float(motion.duration):
			var elapsed:float=record.motion_elapsed
			if not str(motion.shot).is_empty():
				Folk.shot_pose(body,elapsed,motion.contact,motion.duration,motion.shot=="arrow",false)
			elif motion.stance=="hammer" and motion.heavy:
				Folk.dwarf_slam(body,elapsed,motion.contact,motion.duration)
			else:
				Folk.weapon_pose(body,elapsed,motion.contact,motion.duration,motion.stance,motion.heavy)
			record.motion_elapsed=elapsed+dt

func poll_peers()->void:''')
change('"gear":w.profile.equipment})','"gear":network_gear()})')
change('''	if not result.get("data") is Array:return
	peers=result.data
	var seen:Dictionary={}
	for row in peers:''','''	if not result.get("data") is Array:return
	last_peer_reply=Time.get_ticks_msec()*.001
	apply_peers(result.data)

func apply_peers(rows:Array)->void:
	peers=[]
	var seen:Dictionary={}
	for row in rows:''')
change('''		if not point.is_finite() or not w.ground.legal(point):continue''','''		if not point.is_finite() or not w.ground.legal(point):continue
		var angle:float=float(row.get("heading",0))
		if not is_finite(angle):continue
		if not row.get("look",{}) is Dictionary:continue''')
change('''		seen[id]=true
		var gear:Dictionary={}''','''		seen[id]=true
		peers.append(row)
		var gear:Dictionary={}
		var motion:Dictionary={}''')
change('''			for slot in row.gear:
				var item:String=str(row.gear[slot])
				if Loot.ITEMS.has(item) and Loot.ITEMS[item][1]==slot:gear[slot]=item''','''			motion=sanitize_motion(row.gear.get("_c3_motion"))
			for slot in row.gear:
				var item:String=str(row.gear[slot])
				if Loot.ITEMS.has(item) and Loot.ITEMS[item][1]==slot:gear[slot]=item''')
change('holder.rotation.y=float(row.get("heading",0))','holder.rotation.y=angle')
change('''			actors[id]={"node":holder,"visual":visual,"goal":holder.position,"heading":holder.rotation.y,"gear":gear,"phase":0.0,"blend":0.0}''','''			actors[id]={"node":holder,"visual":visual,"tag":tag,"goal":holder.position,"heading":holder.rotation.y,"gear":gear,"phase":0.0,"blend":0.0,"wet":0.0,"motion":{},"motion_elapsed":0.0,"last_seq":0}''')
change('''		record.goal=Ground.point(point);record.heading=float(row.get("heading",0))''','''		var goal:=Ground.point(point)
		var wet:=Ground.water_depth(point)
		if wet>0.0:goal.y=maxf(Ground.bed(point),lerpf(goal.y,Ground.water_y(point.y)-.57,wet))
		record.goal=goal
		record.heading=angle
		record.tag.text=str(row.get("name","")).left(24)
		record.tag.modulate=Color("#9ce2bf")
		for member in social.get("party",[]):
			if member is Dictionary and str(member.get("id",""))==id:
				record.tag.modulate=Color("#f4d580")
				break
		if not motion.is_empty() and int(motion.seq)!=int(record.last_seq):
			record.last_seq=motion.seq
			record.motion=motion
			record.motion_elapsed=0.0''')
change('''			actors[id].node.queue_free();actors.erase(id)
func show_social()->void:''','''			actors[id].node.queue_free();actors.erase(id)
	update_social_ui()

func social_panel_visible()->bool:
	return is_instance_valid(panel_rows) and panel_rows.is_inside_tree() and panel_rows.is_visible_in_tree()

func show_social()->void:''')
change('''	var send:Button=w.hud.button("Отправить")
	panel_rows.add_child(send);send.pressed.connect(send_chat)''','''	send_button=w.hud.button("Отправить")
	panel_rows.add_child(send_button);send_button.pressed.connect(send_chat)''')
change('''	var invite:Button=w.hud.button("Пригласить игрока рядом");panel_rows.add_child(invite);invite.pressed.connect(invite_selected)
	var leave:Button=w.hud.button("Покинуть группу");panel_rows.add_child(leave);leave.pressed.connect(social_action.bind("party_leave",{}))''','''	invite_button=w.hud.button("Пригласить игрока рядом");panel_rows.add_child(invite_button);invite_button.pressed.connect(invite_selected)
	leave_button=w.hud.button("Покинуть группу");panel_rows.add_child(leave_button);leave_button.pressed.connect(social_action.bind("party_leave",{}))''')
change('''	if social_busy or not OnlinePreview.has_character():return
	social_busy=true''','''	if not OnlinePreview.has_character():return
	if social_busy:
		social_dirty=true
		return
	social_busy=true
	social_dirty=false''')
change('''	if result.has("error"):
		if is_instance_valid(panel_status):panel_status.text=str(result.error)
		return
	if result.get("data") is Dictionary:social=result.data
	update_social_ui()''','''	if result.has("error"):
		social_error=str(result.error)
	else:
		social_error=""
		if result.get("data") is Dictionary:social=result.data
	update_social_ui()
	if social_dirty:poll_social.call_deferred()''')
change('if not is_instance_valid(panel_rows) or not panel_rows.is_visible_in_tree():return','if not social_panel_visible():return')
change('''	for row in peers:
		target_select.add_item(str(row.name));target_select.set_item_metadata(target_select.item_count-1,str(row.id))
		if selected==str(row.id):target_select.select(target_select.item_count-1)''','''	var member_ids:Array=[]
	for member in social.get("party",[]):
		if member is Dictionary:member_ids.append(str(member.get("id","")))
	for row in peers:
		if not actors.has(str(row.id)) or member_ids.has(str(row.id)) or row.get("party")!=null:continue
		target_select.add_item(str(row.name));target_select.set_item_metadata(target_select.item_count-1,str(row.id))
		if selected==str(row.id):target_select.select(target_select.item_count-1)
	invite_button.disabled=action_busy or target_select.item_count==0
	leave_button.disabled=action_busy or members.is_empty()
	accept_button.disabled=action_busy or not invitation is Dictionary
	send_button.disabled=action_busy
	if members.is_empty() and channel.selected==1:channel.select(0)
	panel_status.text=social_error if not social_error.is_empty() else social_notice''')
change('''	var text:=chat_input.text.strip_edges()
	if text.is_empty():return
	var result:Dictionary=await social_action("chat_send",{"message":text,"channel":"party" if channel.selected==1 else "world"})
	if not result.has("error") and is_instance_valid(chat_input):chat_input.clear()''','''	var input:LineEdit=chat_input
	var original:=input.text
	var text:=original.strip_edges()
	if text.is_empty():return
	var result:Dictionary=await social_action("chat_send",{"message":text,"channel":"party" if channel.selected==1 else "world"})
	if not result.has("error") and is_instance_valid(input) and input==chat_input and input.text==original:input.clear()''')
change('if target_select.selected<0:return','if not is_instance_valid(target_select) or target_select.selected<0:return')
change('''	action_busy=true
	var result:Dictionary=await OnlinePreview.active_rpc(action,payload)
	action_busy=false
	if is_instance_valid(panel_status):panel_status.text=str(result.get("error","Готово"))
	if not result.has("error"):poll_social()
	return result''','''	action_busy=true
	social_notice="Отправка…"
	update_social_ui()
	var result:Dictionary=await OnlinePreview.active_rpc(action,payload)
	action_busy=false
	social_notice=str(result.get("error","Готово"))
	update_social_ui()
	if not result.has("error"):poll_social()
	return result''')
p.write_text(s,encoding="utf-8")
edit("ford/world.gd",[
 ('\t\tif strike_stance=="hammer" and not sk.is_empty():strike_duration=.69\n\t\treturn','\t\tif strike_stance=="hammer" and not sk.is_empty():strike_duration=.69\n\t\tif network!=null:network.capture_strike()\n\t\treturn'),
 ('\t\tdrawn_bow=preload("res://ford/worn.gd").mount_bow(grip,"DrawnBow")\n\nfunc clear_shot','\t\tdrawn_bow=preload("res://ford/worn.gd").mount_bow(grip,"DrawnBow")\n\tif network!=null:network.capture_strike()\n\nfunc clear_shot')
])
# GM: display connection freshness, distinguish deleted and banned. No client authority.
edit("entry/lobby.gd",[
 ('button("%s · %s%s"%[row.name,row.race," · удалён" if row.get("retired_at")!=null else (" · бан" if row.banned else "")],gm_character.bind(row))',
  'button("%s · %s · %s"%[row.name,row.race,gm_connection(row)],gm_character.bind(row))')
])
p=root/"entry/lobby.gd"
with p.open("a",encoding="utf-8") as f:f.write('''
func gm_connection(row:Dictionary)->String:
	if row.get("retired_at")!=null:return "Удалён"
	if bool(row.get("banned",false)):return "Бан"
	var stamp:String=str(row.get("seen_at",""))
	if row.get("seen_at")!=null and stamp.length()>=19:
		var seconds:=Time.get_unix_time_from_datetime_string(stamp.left(19).replace(" ","T"))
		if absf(Time.get_unix_time_from_system()-seconds)<30:return "ONLINE"
	return "Офлайн"
''')
# Regression with actual avatar construction, gear attachment and peer pose.
p=root/"integration-tests/preview_test.gd"
s=p.read_text(encoding="utf-8")
a='\tprint("C3 V034 ONLINE PASS'
assert s.count(a)==1
s=s.replace(a,'''	var remote_test:=preload("res://integration-tests/peer_fixture.gd").new()
	get_tree().root.add_child(remote_test)
	var net:=preload("res://ford/online_world.gd").new()
	remote_test.add_child(net)
	net.set_process(false)
	net.w=remote_test
	var peer:=Hero.new()
	peer.race="Человек"
	peer.origin="Ратник"
	peer.grant_starter_gear()
	var row:Dictionary={"id":"peer-a","name":"PeerTest","race":peer.race,"discipline":peer.origin,"look":peer.appearance,"x":180.0,"z":25.8,"heading":0.0,"gear":peer.equipment.duplicate()}
	var motion:Dictionary={"seq":1,"age":100,"stance":"sword","shot":"","contact":.15,"duration":.4,"heavy":false}
	row.gear["_c3_motion"]=motion
	net.apply_peers([row])
	if net.actors.size()!=1 or net.actors["peer-a"].gear!=peer.equipment:
		fail("Remote spawn or gear sanitation failed");return
	var record:Dictionary=net.actors["peer-a"]
	if record.last_seq!=1:
		fail("Remote action not received");return
	net.animate_peers(.10)
	if float(record.motion_elapsed)<.09:
		fail("Remote action did not advance");return
	var elapsed:float=record.motion_elapsed
	net.apply_peers([row])
	if float(record.motion_elapsed)!=elapsed:
		fail("Remote action replayed twice");return
	row.gear={}
	net.apply_peers([row])
	if not record.gear.is_empty() or record.visual.get_meta("stance")!="fists":
		fail("Remote unequip failed");return
	if not net.sanitize_motion({"seq":"bad"}).is_empty():
		fail("Malformed motion accepted");return
	net.apply_peers([])
	if not net.actors.is_empty() or not net.peers.is_empty():
		fail("Remote despawn failed");return
	remote_test.free()
	print("C3 MULTIPLAYER 0345 PASS: spawn, gear, action, duplicate suppression, despawn")
	print("C3 V034 ONLINE PASS''',1)
p.write_text(s,encoding="utf-8")
(root/"integration-tests/peer_fixture.gd").write_text('''extends Node3D
var ground=preload("res://ford/ground.gd").new()
''',encoding="utf-8")
print("C3 0345 multiplayer client patch applied")
