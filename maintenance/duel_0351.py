"""0.35.1: isolated opt-in duel UI on top of the tested server RPC."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(path,pairs):
    p=root/path;s=p.read_text(encoding="utf-8")
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f"{path}: expected one anchor {a[:100]!r}, got {s.count(a)}")
        s=s.replace(a,b,1)
    p.write_text(s,encoding="utf-8")
edit("project.godot",[('config/version="0.35.0-equipment"','config/version="0.35.1-duel"')])
edit("entry/online_preview.gd",[
 ('"/rest/v1/rpc/c3_v034"]:return','"/rest/v1/rpc/c3_v034","/rest/v1/rpc/c3_v0351_duel"]:return'),
])
p=root/"entry/online_preview.gd"
with p.open("a",encoding="utf-8") as f:f.write('''
func duel_rpc(action:String,args:Dictionary={})->Dictionary:
	if not has_character() or blocked or closing:return {"error":"Нет активного персонажа."}
	if action not in ["status","challenge","accept","strike","decline","forfeit"]:return {"error":"Неизвестное действие."}
	var payload:=args.duplicate()
	payload.merge(identity(),true)
	var current_lease:String=str(active.get("lease",""))
	var result:Dictionary=await post("/rest/v1/rpc/c3_v0351_duel",{"p_action":action,"p_payload":payload})
	if str(active.get("lease",""))!=current_lease:return {"error":"Сессия завершилась."}
	return result
''')
edit("ford/online_world.gd",[
 ('var action_busy:=false','''var action_busy:=false
var duel:Dictionary={"phase":"none"}
var duel_clock:=4.0
var duel_busy:=false
var duel_error:=""
var duel_rows:VBoxContainer
var duel_status:Label
var duel_hp:ProgressBar
var duel_foe_hp:ProgressBar
var duel_target:OptionButton
var duel_challenge:Button
var duel_accept:Button
var duel_decline:Button
var duel_strike:Button
var duel_forfeit:Button
var duel_notice:Label
var duel_next_attack:=0
var duel_known:=false'''),
 ('idle_clock+=dt','''idle_clock+=dt
	duel_clock+=dt
	if not duel_busy and duel_clock>=(1.5 if duel.get("phase") in ["pending","active"] else 4.0):
		if duel_panel_visible() or not actors.is_empty() or duel.get("phase","none")!="none":
			duel_clock=0.0
			request_duel("status")'''),
 ('indicator.text=label_text','''if duel.get("phase")=="pending":label_text+=" · Дуэль!"
		elif duel.get("phase")=="active":label_text+=" · Дуэль"
		indicator.text=label_text'''),
 ('\t\tif not motion.is_empty() and int(motion.seq)!=int(record.last_seq):','''		if duel.get("phase")=="active" and str(duel.get("opponent_id",""))==id:
			record.tag.modulate=Color("#c293ff")
		if not motion.is_empty() and int(motion.seq)!=int(record.last_seq):'''),
 ('panel_rows=w.hud.show_panel("Чат / Группа")','''panel_rows=w.hud.show_panel("Чат / Группа")
	var duel_open:Button=w.hud.button("Дуэли · PvP")
	panel_rows.add_child(duel_open)
	duel_open.pressed.connect(show_duel)'''),
])
p=root/"ford/online_world.gd"
with p.open("a",encoding="utf-8") as f:f.write('''
# Duels deliberately use separate server HP. Never change the ordinary
# character's HP, inventory, XP, death state or PvE damage from this UI.
static func duel_actions(phase:String,initiator:bool)->Array[String]:
	match phase:
		"none","finished","cancelled":return ["challenge"]
		"pending":return ["decline"] if initiator else ["accept","decline"]
		"active":return ["strike","forfeit"]
	return []

static func duel_message(raw:String)->String:
	var errors={"Safe zone":"В деревне дуэли запрещены.","Target too far":"Подойди ближе к сопернику.",
		"Attack cooldown":"Удар ещё восстанавливается.","Challenge cooldown":"Повтори вызов через несколько секунд.",
		"Duel not accepted":"Соперник ещё не принял вызов.","Already in duel":"Один из игроков уже участвует в дуэли.",
		"Duel expired":"Время дуэли истекло.","Target unavailable":"Соперник недоступен.",
		"Session expired":"Сессия истекла.","Duel unavailable":"Дуэль недоступна."}
	return str(errors.get(raw,raw))

func duel_panel_visible()->bool:
	return is_instance_valid(duel_rows) and duel_rows.is_inside_tree() and duel_rows.is_visible_in_tree()

func show_duel()->void:
	duel_rows=w.hud.show_panel("Дуэли · тренировочный PvP")
	var rules:Label=w.hud.label("За пределами деревни. Оба игрока должны согласиться. 100 HP, удар 20 HP, без потери вещей и опыта.",14)
	rules.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	duel_rows.add_child(rules)
	duel_status=w.hud.label("Проверка сервера…",15)
	duel_status.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	duel_rows.add_child(duel_status)
	duel_hp=ProgressBar.new()
	duel_hp.max_value=100
	duel_hp.custom_minimum_size.y=24
	duel_rows.add_child(duel_hp)
	duel_foe_hp=ProgressBar.new()
	duel_foe_hp.max_value=100
	duel_foe_hp.custom_minimum_size.y=24
	duel_rows.add_child(duel_foe_hp)
	duel_target=OptionButton.new()
	duel_rows.add_child(duel_target)
	duel_challenge=w.hud.button("Вызвать на дуэль")
	duel_rows.add_child(duel_challenge)
	duel_challenge.pressed.connect(challenge_duel)
	duel_accept=w.hud.button("Принять вызов")
	duel_rows.add_child(duel_accept)
	duel_accept.pressed.connect(duel_match_action.bind("accept"))
	duel_decline=w.hud.button("Отменить / отклонить")
	duel_rows.add_child(duel_decline)
	duel_decline.pressed.connect(duel_match_action.bind("decline"))
	duel_strike=w.hud.button("Удар · 20 HP")
	duel_rows.add_child(duel_strike)
	duel_strike.pressed.connect(duel_match_action.bind("strike"))
	duel_forfeit=w.hud.button("Сдаться")
	duel_rows.add_child(duel_forfeit)
	duel_forfeit.pressed.connect(duel_match_action.bind("forfeit"))
	duel_notice=w.hud.label("",13)
	duel_notice.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	duel_rows.add_child(duel_notice)
	var back:Button=w.hud.button("Чат / Группа")
	duel_rows.add_child(back)
	back.pressed.connect(show_social)
	update_duel_ui()
	if not duel_busy:request_duel("status")

func update_duel_ui()->void:
	if not duel_panel_visible() or not is_instance_valid(duel_notice):return
	var phase:String=str(duel.get("phase","none"))
	var actions:Array[String]=duel_actions(phase,bool(duel.get("initiator",false)))
	var name_:String=str(duel.get("opponent_name",""))
	var selected:String=str(duel_target.get_item_metadata(duel_target.selected)) if duel_target.selected>=0 else ""
	duel_target.clear()
	for row in peers:
		var id:String=str(row.get("id",""))
		if not actors.has(id):continue
		var pos:=Vector2(float(row.get("x",0)),float(row.get("z",0)))
		if Ground.within_walls(pos) or pos.distance_to(w.actor)>10.0:continue
		duel_target.add_item(str(row.get("name","")))
		duel_target.set_item_metadata(duel_target.item_count-1,id)
		if id==selected:duel_target.select(duel_target.item_count-1)
	duel_status.text="Выбери игрока рядом."
	if not duel_known:duel_status.text="Проверка сервера…"
	elif phase=="pending":duel_status.text=("Ожидание ответа: " if bool(duel.get("initiator",false)) else "Вызов от: ")+name_
	elif phase=="active":duel_status.text="Ты: %d HP · %s: %d HP"%[int(duel.get("hp",0)),name_,int(duel.get("opponent_hp",0))]
	elif phase=="finished":duel_status.text="Победа!" if str(duel.get("winner",""))==str(OnlinePreview.active.get("id","")) else "Дуэль проиграна."
	elif phase=="cancelled":duel_status.text="Дуэль отменена."
	duel_hp.visible=phase=="active"
	duel_foe_hp.visible=phase=="active"
	duel_hp.value=clampf(float(duel.get("hp",0)),0,100)
	duel_foe_hp.value=clampf(float(duel.get("opponent_hp",0)),0,100)
	duel_target.visible="challenge" in actions
	duel_challenge.visible=duel_target.visible
	duel_accept.visible="accept" in actions
	duel_decline.visible="decline" in actions
	duel_strike.visible="strike" in actions
	duel_forfeit.visible="forfeit" in actions
	var safe:bool=Ground.within_walls(w.actor)
	duel_challenge.disabled=duel_busy or not duel_known or safe or duel_target.item_count==0
	duel_accept.disabled=duel_busy or safe
	duel_decline.disabled=duel_busy
	duel_strike.disabled=duel_busy or safe or Time.get_ticks_msec()<duel_next_attack
	duel_forfeit.disabled=duel_busy
	duel_notice.text=duel_error if not duel_error.is_empty() else ("Безопасная зона." if safe else "")

func challenge_duel()->void:
	if not duel_panel_visible() or duel_target.selected<0:return
	await request_duel("challenge",{"target":str(duel_target.get_item_metadata(duel_target.selected))})

func duel_match_action(action:String)->void:
	if not action in duel_actions(str(duel.get("phase","none")),bool(duel.get("initiator",false))):return
	if action=="strike" and Time.get_ticks_msec()<duel_next_attack:return
	await request_duel(action,{"match":str(duel.get("match",""))})

func request_duel(action:String,args:Dictionary={})->void:
	if duel_busy or not OnlinePreview.has_character() or OnlinePreview.closing or OnlinePreview.blocked:return
	duel_busy=true
	update_duel_ui()
	var result:Dictionary=await OnlinePreview.duel_rpc(action,args)
	duel_busy=false
	if not is_inside_tree() or not w.in_world:return
	duel_clock=0.0
	if result.has("error"):
		duel_error=duel_message(str(result.error))
		if action=="status":duel_known=false
	elif result.get("data") is Dictionary:
		duel_known=true
		duel_error=""
		duel=result.data
		if action=="strike":
			duel_next_attack=Time.get_ticks_msec()+1500
			action_serial+=1
			action_started=Time.get_ticks_msec()
			last_action={"seq":action_serial,"stance":"fists","shot":"","contact":.18,"duration":.45,"heavy":false}
	update_duel_ui()
''')
# Avoid refreshing the full menu every frame; unlock attack at the local
# deadline even if the next status poll is delayed by the network.
edit("ford/online_world.gd",[
 ('\tif is_instance_valid(indicator):\n\t\tvar label_text','''	if duel_panel_visible() and is_instance_valid(duel_strike) and duel_strike.visible:
		duel_strike.disabled=duel_busy or Ground.within_walls(w.actor) or Time.get_ticks_msec()<duel_next_attack
	if is_instance_valid(indicator):
		var label_text'''),
])
edit("integration-tests/preview_test.gd",[
 ('\tprint("C3 V034 ONLINE PASS','''	var DuelNet=preload("res://ford/online_world.gd")
	if DuelNet.duel_actions("pending",true)!=["decline"] or DuelNet.duel_actions("pending",false)!=["accept","decline"]:
		fail("Duel consent controls incorrect");return
	if DuelNet.duel_actions("active",false)!=["strike","forfeit"] or DuelNet.duel_actions("finished",true)!=["challenge"] or not DuelNet.duel_actions("invalid",false).is_empty():
		fail("Duel phase controls incorrect");return
	if DuelNet.duel_message("Safe zone")!="В деревне дуэли запрещены.":
		fail("Duel error mapping incorrect");return
	print("C3 DUEL UI 0351 PASS: consent, phase controls and error mapping")
	print("C3 V034 ONLINE PASS'''),
])
print("C3 0351 duel UI applied")
