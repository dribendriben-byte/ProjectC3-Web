"""v0.35.4 isolated server equipment and combat panel candidate."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(path,pairs):
    p=root/path;s=p.read_text(encoding="utf-8")
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f"{path}: expected one anchor {a[:100]!r}, got {s.count(a)}")
        s=s.replace(a,b,1)
    p.write_text(s,encoding="utf-8")

edit("project.godot",[('config/version="0.35.3-class-pvp"','config/version="0.35.4-core-combat"')])
edit("entry/online_preview.gd",[
 ('"/rest/v1/rpc/c3_v0353_pvp"]','"/rest/v1/rpc/c3_v0353_pvp","/rest/v1/rpc/c3_v0354_pvp","/rest/v1/rpc/c3_v0354_gear"]'),
 ('await post("/rest/v1/rpc/c3_v0353_pvp",','await post("/rest/v1/rpc/c3_v0354_pvp",'),
])
with (root/"entry/online_preview.gd").open("a",encoding="utf-8") as f:f.write(r'''
func core_gear_rpc(action:String,args:Dictionary={})->Dictionary:
	if not has_character() or blocked or closing:return {"error":"Нет активного персонажа."}
	if action not in ["status","equip","enchant"]:return {"error":"Неизвестное действие."}
	var payload:Dictionary=args.duplicate()
	payload.merge(identity(),true)
	var lease:String=str(active.get("lease",""))
	var result:Dictionary=await post("/rest/v1/rpc/c3_v0354_gear",{"p_action":action,"p_payload":payload})
	if str(active.get("lease",""))!=lease:return {"error":"Сессия завершилась."}
	return result
''')
edit("ford/online_world.gd",[
 ('"Skill cooldown":"Навык ещё восстанавливается."','"Movement verification":"Проверка перемещения. PvP временно недоступен.","Line of sight blocked":"Цель за препятствием.","PvP ruleset mismatch":"Заверши PvP в версии, в которой он был включён.","Skill cooldown":"Навык ещё восстанавливается."'),
 ('var field_skill:Button','''var field_skill:Button
var core_stats_label:Label
var gear_rows:VBoxContainer
var gear_content:VBoxContainer
var gear_status:Label
var gear_state:Dictionary={}
var gear_busy:bool=false
var gear_pending:Dictionary={}'''),
 ('\tfield_open.pressed.connect(show_field)','''\tfield_open.pressed.connect(show_field)
\tvar gear_open:Button=w.hud.button("PvP · экипировка и характеристики")
\tpanel_rows.add_child(gear_open)
\tgear_open.pressed.connect(show_core_gear)'''),
 ('\tfield_rows.add_child(field_hp)','''\tfield_rows.add_child(field_hp)
\tcore_stats_label=w.hud.label("",14)
\tcore_stats_label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
\tfield_rows.add_child(core_stats_label)
\tvar gear_open:Button=w.hud.button("Экипировка PvP")
\tfield_rows.add_child(gear_open)
\tgear_open.pressed.connect(show_core_gear)'''),
 ('\tfield_hp.value=clampf(float(field_state.get("hp",100)),0,100)','''\tfield_hp.value=clampf(float(field_state.get("hp",100)),0,100)
\tif is_instance_valid(core_stats_label):
\t\tcore_stats_label.text=core_stats_text(field_state.get("stats",{})) if field_known else "Характеристики: нет данных сервера"'''),
 ('return clampf(float(state.get("attack_range",3.2)),3.2,8.0)','return clampf(float(state.get("attack_range",3.2)),3.2,10.0)'),
 ('field_next_attack=Time.get_ticks_msec()+1500','field_next_attack=Time.get_ticks_msec()+clampi(int(field_state.get("attack_ms",1500)),500,2500)'),
 ('"hit":"Урон: −%d HP."%int(field_state.get("damage",0))','"hit":("Критический удар: " if bool(field_state.get("critical",false)) else "Урон: ")+"−%d HP."%int(field_state.get("damage",0)),"miss":"Промах!"'),
 ('return field_peers.has(id) and bool(field_peers[id].get("attackable",false)) and actors.has(id)','return field_peers.has(id) and bool(field_peers[id].get("attackable",false)) and float(field_peers[id].get("distance",100))<=field_attack_range(field_state) and actors.has(id)'),
])
with (root/"ford/online_world.gd").open("a",encoding="utf-8") as f:f.write(r'''
static func core_stats_text(stats:Dictionary)->String:
	if stats.is_empty():return "Характеристики: нет данных сервера"
	return ("STR %d · DEX %d · CON %d\nINT %d · WIT %d · MEN %d\nP. Atk %d · M. Atk %d\nP. Def %d · M. Def %d\nAccuracy %d · Evasion %d\nCrit %d%% · M. Crit %d%%\nAtk/s %.2f · Cast/s %.2f")%[
		int(stats.get("str",0)),int(stats.get("dex",0)),int(stats.get("con",0)),
		int(stats.get("int",0)),int(stats.get("wit",0)),int(stats.get("men",0)),
		int(stats.get("p_atk",0)),int(stats.get("m_atk",0)),int(stats.get("p_def",0)),int(stats.get("m_def",0)),
		int(stats.get("accuracy",0)),int(stats.get("evasion",0)),int(stats.get("crit_pct",0)),int(stats.get("magic_crit_pct",0)),
		float(stats.get("attack_speed",0)),float(stats.get("cast_speed",0))]
	
static func core_item_title(item:Dictionary)->String:
	var kind:String=str(item.get("kind",""))
	var name_:String=str({"melee":"Меч","bow":"Лук","staff":"Посох","armor":"Комплект брони"}.get(kind,"Предмет"))
	var rank:int=int(item.get("rank",0))
	return name_+" "+str(item.get("grade","NG"))+(" +%d"%rank if rank>0 else "")+(" · надето" if bool(item.get("equipped",false)) else "")

static func core_scroll_count(item:Dictionary,scrolls:Array)->int:
	var slot:String="armor" if str(item.get("kind",""))=="armor" else "weapon"
	for scroll in scrolls:
		if scroll is Dictionary and str(scroll.get("grade",""))==str(item.get("grade","")) and str(scroll.get("slot",""))==slot:
			return maxi(0,int(scroll.get("amount",0)))
	return 0

static func core_request_id()->String:
	var raw:String=Crypto.new().generate_random_bytes(16).hex_encode()
	if raw.length()!=32:return ""
	return "%s-%s-%s-%s-%s"%[raw.substr(0,8),raw.substr(8,4),raw.substr(12,4),raw.substr(16,4),raw.substr(20,12)]

func core_gear_visible()->bool:
	return is_instance_valid(gear_rows) and gear_rows.is_inside_tree() and gear_rows.is_visible_in_tree() and is_instance_valid(gear_content)

func show_core_gear()->void:
	gear_rows=w.hud.show_panel("PvP · экипировка")
	var info:Label=w.hud.label("Отдельный серверный комплект PvP. Обычный инвентарь и PvE не изменяются. Смена и заточка — в городе, вне боя.",14)
	info.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	gear_rows.add_child(info)
	gear_status=w.hud.label("Загрузка…",14)
	gear_status.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	gear_rows.add_child(gear_status)
	var refresh:Button=w.hud.button("Обновить")
	gear_rows.add_child(refresh)
	refresh.pressed.connect(request_core_gear.bind("status",{}))
	gear_content=VBoxContainer.new()
	gear_rows.add_child(gear_content)
	var back:Button=w.hud.button("Назад к PvP")
	gear_rows.add_child(back)
	back.pressed.connect(show_field)
	render_core_gear()
	if not gear_busy:request_core_gear("status")

func render_core_gear()->void:
	if not core_gear_visible():return
	for node in gear_content.get_children():
		gear_content.remove_child(node)
		node.queue_free()
	if gear_busy:
		gear_status.text="Запрос к серверу…"
	if gear_state.is_empty():return
	var stats:Label=w.hud.label(core_stats_text(gear_state.get("stats",{})),14)
	stats.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	gear_content.add_child(stats)
	var scrolls:Array=gear_state.get("scrolls",[])
	for item in gear_state.get("items",[]):
		if not item is Dictionary:continue
		var id:String=str(item.get("id",""))
		var count:int=core_scroll_count(item,scrolls)
		var title_:Label=w.hud.label(core_item_title(item)+" · свитки: %d"%count,15)
		title_.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
		gear_content.add_child(title_)
		var actions:=HBoxContainer.new()
		gear_content.add_child(actions)
		var equip:Button=w.hud.button("Надеть")
		actions.add_child(equip)
		equip.disabled=gear_busy or bool(item.get("equipped",false))
		equip.pressed.connect(request_core_gear.bind("equip",{"item":id}))
		var enchant:Button=w.hud.button("Заточить +%d"%(int(item.get("rank",0))+1))
		actions.add_child(enchant)
		enchant.disabled=gear_busy or count<=0 or int(item.get("rank",0))>=10
		enchant.pressed.connect(core_confirm_enchant.bind(item.duplicate()))

func core_confirm_enchant(item:Dictionary)->void:
	if gear_busy:return
	gear_rows=w.hud.show_panel("Подтвердить PvP-заточку")
	var info:Label=w.hud.label(core_item_title(item)+"\nБудет использован 1 свиток. После +3 возможна потеря одного уровня заточки.",15)
	info.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	gear_rows.add_child(info)
	var yes:Button=w.hud.button("Подтвердить")
	gear_rows.add_child(yes)
	yes.pressed.connect(core_enchant_item.bind(str(item.get("id",""))))
	var no:Button=w.hud.button("Отмена")
	gear_rows.add_child(no)
	no.pressed.connect(show_core_gear)

func core_enchant_item(id:String)->void:
	if gear_busy or id.is_empty():return
	var req:String=str(gear_pending.get(id,""))
	if req.is_empty():
		req=core_request_id()
		if req.is_empty():return
		gear_pending[id]=req
	# Reopen the equipment panel without starting a competing status request.
	gear_busy=true
	show_core_gear()
	gear_busy=false
	await request_core_gear("enchant",{"item":id,"request":req})

func request_core_gear(action:String,args:Dictionary={})->void:
	if gear_busy or not OnlinePreview.has_character() or OnlinePreview.closing or OnlinePreview.blocked:return
	gear_busy=true
	render_core_gear()
	var res:Dictionary=await OnlinePreview.core_gear_rpc(action,args)
	gear_busy=false
	if not is_inside_tree() or not w.in_world:return
	var message:String=""
	if res.has("error"):
		var raw:String=str(res.error)
		message=str({"Town only":"Доступно только в городе.","Combat lock":"Выключи PvP и дождись конца боя.","No matching scroll":"Нет подходящего свитка.","Item not owned":"Предмет не принадлежит персонажу.","Duel in progress":"Сначала заверши дуэль."}.get(raw,raw))
	elif res.get("data") is Dictionary:
		gear_state=res.data
		message="Данные подтверждены сервером."
		if action=="enchant":
			gear_pending.erase(str(args.get("item","")))
			var result:Dictionary=gear_state.get("result",{})
			message=("Заточка успешна" if bool(result.get("success",false)) else "Заточка не удалась")+" · +%d"%int(result.get("rank",0))
		elif action=="equip":message="Экипировка изменена."
		if action!="status":
			field_clock=5.0
			if not field_busy:request_field("status")
	else:
		message="Нет корректного ответа сервера."
	if core_gear_visible():
		gear_status.text=message
		render_core_gear()
''')
edit("integration-tests/preview_test.gd",[
 ('\tprint("C3 V034 ONLINE PASS','''\tif not is_equal_approx(FieldNet.field_attack_range({"attack_range":10.0}),10.0):
\t\tfail("Core bow range invalid");return
\tvar core_item:Dictionary={"kind":"bow","grade":"D","rank":6,"equipped":true}
\tif not FieldNet.core_item_title(core_item).contains("+6") or FieldNet.core_scroll_count(core_item,[{"grade":"NG","slot":"weapon","amount":9},{"grade":"D","slot":"armor","amount":7},{"grade":"D","slot":"weapon","amount":2}])!=2:
\t\tfail("Core gear label or scroll filter invalid");return
\tif FieldNet.core_request_id().length()!=36 or not FieldNet.core_stats_text({"str":40,"p_atk":55}).contains("P. Atk 55"):
\t\tfail("Core request or stat formatting invalid");return
\tprint("C3 CORE UI 0354 PASS: bow range, gear labels, matching scrolls, request ID, stats")
\tprint("C3 V034 ONLINE PASS'''),
])
print("C3 0354 core combat UI applied")
