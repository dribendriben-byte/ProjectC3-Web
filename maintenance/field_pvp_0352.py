"""0.35.2 field PvP alpha; independent of PvE state."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(path,pairs):
    p=root/path;s=p.read_text(encoding="utf-8")
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f"{path}: expected one anchor {a[:100]!r}, got {s.count(a)}")
        s=s.replace(a,b,1)
    p.write_text(s,encoding="utf-8")
edit("project.godot",[('config/version="0.35.1-duel"','config/version="0.35.2-field-pvp"')])
edit("entry/online_preview.gd",[
 ('"/rest/v1/rpc/c3_v0351_duel"]:return','"/rest/v1/rpc/c3_v0351_duel","/rest/v1/rpc/c3_v0352_pvp"]:return'),
])
with (root/"entry/online_preview.gd").open("a",encoding="utf-8") as f:f.write('''
func field_pvp_rpc(action:String,args:Dictionary={})->Dictionary:
	if not has_character() or blocked or closing:return {"error":"Нет активного персонажа."}
	if action not in ["status","enable","disable","strike","recover"]:return {"error":"Неизвестное действие."}
	var payload:=args.duplicate()
	payload.merge(identity(),true)
	var lease:String=str(active.get("lease",""))
	var result:Dictionary=await post("/rest/v1/rpc/c3_v0352_pvp",{"p_action":action,"p_payload":payload})
	if str(active.get("lease",""))!=lease:return {"error":"Сессия завершилась."}
	return result
''')
edit("ford/online_world.gd",[
 ('var duel_known:=false','''var duel_known:=false
var field_state:Dictionary={}
var field_peers:Dictionary={}
var field_clock:=5.0
var field_busy:=false
var field_known:=false
var field_error:=""
var field_notice:=""
var field_next_attack:=0
var field_rows:VBoxContainer
var field_summary:Label
var field_hp:ProgressBar
var field_target:OptionButton
var field_enable:Button
var field_disable:Button
var field_attack:Button
var field_recover:Button
var field_feedback:Label
var field_signature:=""'''),
 ('\tduel_clock+=dt','''	field_clock+=dt
	if not field_busy and field_clock>=(2.0 if bool(field_state.get("enabled",false)) or field_panel_visible() else 5.0):
		if field_panel_visible() or not actors.is_empty() or bool(field_state.get("enabled",false)) or not field_known:
			field_clock=0.0
			request_field("status")
	if field_panel_visible() and is_instance_valid(field_attack) and field_attack.visible:
		field_attack.disabled=not field_can_attack()
	duel_clock+=dt'''),
 ('\t\tindicator.text=label_text','''		if field_known:
			if bool(field_state.get("enabled",false)):label_text+=" · PvP"
			elif int(field_state.get("karma",0))>0:label_text+=" · PK"
		indicator.text=label_text
		indicator.modulate=field_color(str(field_state.get("color","white"))) if field_known else Color.WHITE'''),
 ('\t\tif duel.get("phase")=="active" and str(duel.get("opponent_id",""))==id:\n\t\t\trecord.tag.modulate=Color("#c293ff")','''		if duel.get("phase")=="active" and str(duel.get("opponent_id",""))==id:
			record.tag.modulate=Color("#c293ff")
		elif field_known and field_peers.has(id):
			var color_name:String=str(field_peers[id].get("color","white"))
			if color_name!="white":record.tag.modulate=field_color(color_name)'''),
 ('\tduel_open.pressed.connect(show_duel)','''	duel_open.pressed.connect(show_duel)
	var field_open:Button=w.hud.button("PvP / PK · полевая альфа")
	panel_rows.add_child(field_open)
	field_open.pressed.connect(show_field)'''),
])
with (root/"ford/online_world.gd").open("a",encoding="utf-8") as f:f.write(r'''
static func field_color(color_name:String)->Color:
	match color_name:
		"red":return Color("#ff5a5a")
		"purple":return Color("#c293ff")
	return Color.WHITE

static func field_commands(state:Dictionary)->Array[String]:
	if state.is_empty():return []
	var commands:Array[String]=[]
	if bool(state.get("enabled",false)):
		if int(state.get("hp",0))>0 and not bool(state.get("immune",false)) and not bool(state.get("safe",true)):
			commands.append("strike")
		if not bool(state.get("combat_locked",true)):commands.append("disable")
	elif not bool(state.get("safe",true)):
		commands.append("enable")
	if bool(state.get("can_recover",false)):commands.append("recover")
	return commands

func field_panel_visible()->bool:
	return is_instance_valid(field_rows) and field_rows.is_inside_tree() and field_rows.is_visible_in_tree()

func show_field()->void:
	field_rows=w.hud.show_panel("Полевой PvP · альфа")
	var rules:Label=w.hud.label("Добровольный режим. Атаки только участников за городом. Отдельные 100 HP, удар 20 HP, без потери обычного HP, вещей или EXP.",14)
	rules.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	field_rows.add_child(rules)
	field_summary=w.hud.label("Проверка сервера…",15)
	field_summary.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	field_rows.add_child(field_summary)
	field_hp=ProgressBar.new()
	field_hp.max_value=100
	field_hp.custom_minimum_size.y=24
	field_rows.add_child(field_hp)
	field_enable=w.hud.button("Включить полевой PvP")
	field_rows.add_child(field_enable)
	field_enable.pressed.connect(request_field.bind("enable",{}))
	field_disable=w.hud.button("Выключить PvP")
	field_rows.add_child(field_disable)
	field_disable.pressed.connect(request_field.bind("disable",{}))
	field_target=OptionButton.new()
	field_rows.add_child(field_target)
	field_signature=""
	field_attack=w.hud.button("Атаковать выбранного игрока")
	field_rows.add_child(field_attack)
	field_attack.pressed.connect(field_attack_selected)
	field_recover=w.hud.button("Восстановить PvP HP")
	field_rows.add_child(field_recover)
	field_recover.pressed.connect(request_field.bind("recover",{}))
	field_feedback=w.hud.label("",14)
	field_feedback.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	field_rows.add_child(field_feedback)
	var back:Button=w.hud.button("Чат / Группа")
	field_rows.add_child(back)
	back.pressed.connect(show_social)
	update_field_ui()
	if not field_busy:request_field("status")

func field_can_attack()->bool:
	if not field_known or field_busy or Time.get_ticks_msec()<field_next_attack:return false
	if not is_instance_valid(field_target) or field_target.selected<0:return false
	if not "strike" in field_commands(field_state) or Ground.within_walls(w.actor):return false
	var id:String=str(field_target.get_item_metadata(field_target.selected))
	return field_peers.has(id) and bool(field_peers[id].get("attackable",false)) and actors.has(id)

func update_field_ui()->void:
	if not field_panel_visible() or not is_instance_valid(field_feedback):return
	var commands:Array[String]=field_commands(field_state) if field_known else []
	var enabled:bool=bool(field_state.get("enabled",false))
	var color_name:String=str(field_state.get("color","white"))
	field_summary.text="Режим: %s · HP %d/100\nPvP %d · PK %d · Карма %d"%["ВКЛ" if enabled else "ВЫКЛ",int(field_state.get("hp",100)),int(field_state.get("pvp",0)),int(field_state.get("pk",0)),int(field_state.get("karma",0))] if field_known else "Сервер PvP недоступен или подключается."
	field_summary.modulate=field_color(color_name)
	field_hp.value=clampf(float(field_state.get("hp",100)),0,100)
	field_enable.visible=not enabled
	field_enable.disabled=field_busy or not "enable" in commands or Ground.within_walls(w.actor)
	field_disable.visible=enabled
	field_disable.disabled=field_busy or not "disable" in commands
	field_target.visible=enabled
	field_attack.visible=enabled
	field_recover.visible=int(field_state.get("hp",100))==0
	field_recover.disabled=field_busy or not "recover" in commands
	var choices:Array=[]
	for row in field_state.get("nearby",[]):
		if not row is Dictionary:continue
		if not bool(row.get("attackable",false)) or float(row.get("distance",100))>3.2:continue
		var id:String=str(row.get("id",""))
		if not actors.has(id):continue
		var prefix:String={"red":"[PK] ","purple":"[PvP] "}.get(str(row.get("color","white")),"")
		choices.append([id,prefix+str(row.get("name",""))+" · %d HP"%int(row.get("hp",0))])
	var sig:=JSON.stringify(choices)
	if sig!=field_signature:
		var selected:String=str(field_target.get_item_metadata(field_target.selected)) if field_target.selected>=0 else ""
		field_target.clear()
		for choice in choices:
			field_target.add_item(choice[1])
			field_target.set_item_metadata(field_target.item_count-1,choice[0])
			if selected==choice[0]:field_target.select(field_target.item_count-1)
		field_signature=sig
	field_attack.disabled=not field_can_attack()
	var status:="Безопасная зона." if bool(field_state.get("safe",false)) else ("Выход заблокирован на время боя." if bool(field_state.get("combat_locked",false)) else "")
	if bool(field_state.get("immune",false)):status="Защита после восстановления."
	field_feedback.text=field_error if not field_error.is_empty() else (field_notice if not field_notice.is_empty() else status)

func field_attack_selected()->void:
	if not field_panel_visible() or not field_can_attack():return
	var id:String=str(field_target.get_item_metadata(field_target.selected))
	await request_field("strike",{"target":id})

func request_field(action:String,args:Dictionary={})->void:
	if field_busy or not OnlinePreview.has_character() or OnlinePreview.closing or OnlinePreview.blocked:return
	if action!="status" and (not field_known or not action in field_commands(field_state)):return
	field_busy=true
	update_field_ui()
	var res:Dictionary=await OnlinePreview.field_pvp_rpc(action,args)
	field_busy=false
	if not is_inside_tree() or not w.in_world:return
	field_clock=0.0
	if res.has("error"):
		var raw:String=str(res.error)
		field_error=str({"Combat lock":"Нельзя выйти из PvP во время боя.","Recovery protection":"Действует защита после восстановления.","Target not participating":"Игрок не участвует в PvP.","Party member":"Нельзя атаковать члена группы.","Duel in progress":"Сначала заверши дуэль.","Recovery unavailable":"Восстановление ещё недоступно."}.get(raw,duel_message(raw)))
		if action=="status":
			field_known=false
			field_peers.clear()
	elif res.get("data") is Dictionary:
		field_known=true
		field_error=""
		field_state=res.data
		field_peers.clear()
		for row in field_state.get("nearby",[]):
			if row is Dictionary:field_peers[str(row.get("id",""))]=row
		if action=="strike":
			field_next_attack=Time.get_ticks_msec()+1500
			action_serial+=1
			action_started=Time.get_ticks_msec()
			last_action={"seq":action_serial,"stance":"fists","shot":"","contact":.18,"duration":.45,"heavy":false}
			field_notice=str({"hit":"Удар: −20 HP.","pvp":"Победа PvP!","pk":"PK! +100 кармы."}.get(str(field_state.get("outcome","")),""))
		elif action!="status":field_notice=""
		if action=="status" and int(field_state.get("hp",0))==0:field_notice="Ты повержен. Дождись восстановления."
	update_field_ui()
''')
edit("integration-tests/preview_test.gd",[
 ('\tprint("C3 V034 ONLINE PASS','''	var FieldNet=preload("res://ford/online_world.gd")
	if FieldNet.field_commands({"safe":true,"enabled":false})!=[] or FieldNet.field_commands({"safe":false,"enabled":false})!=["enable"]:
		fail("Field PvP opt-in controls incorrect");return
	if FieldNet.field_commands({"safe":false,"enabled":true,"hp":100,"combat_locked":true})!=["strike"]:
		fail("Field combat lock incorrect");return
	if FieldNet.field_commands({"safe":false,"enabled":true,"hp":0,"combat_locked":false,"can_recover":true})!=["disable","recover"]:
		fail("Field recovery controls incorrect");return
	if FieldNet.field_color("red")==FieldNet.field_color("purple"):
		fail("PvP and PK colors identical");return
	print("C3 FIELD UI 0352 PASS: opt-in, combat lock, recovery and name colors")
	print("C3 V034 ONLINE PASS'''),
])
print("C3 0352 field PvP UI applied")
