"""v0.34.3: responsive viewport, fullscreen settings and measured server RTT."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(path,pairs):
    p=root/path;s=p.read_text(encoding="utf-8")
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f"{path}: expected one anchor {a[:90]!r}, got {s.count(a)}")
        s=s.replace(a,b,1)
    p.write_text(s,encoding="utf-8")
edit("project.godot",[
 ('config/version="0.34.1-online-alpha"','config/version="0.34.3-display"'),
 ('window/stretch/aspect="keep"','window/stretch/aspect="expand"'),
])
edit("field/options_window.gd",[
 ('\t\t_:\n\t\t\tslider_row("Яркость"', '''		_:
			var screen:=row("Режим экрана")
			screen.add_child(button("На весь экран / В окно",toggle_fullscreen))
			toggle("Показывать FPS и пинг (мс)","show_fps")
			slider_row("Яркость"'''),
 ('\t\t\ttoggle("Показывать FPS и время кадра","show_fps")\n',''),
])
p=root/"field/options_window.gd";s=p.read_text(encoding="utf-8")
s+='''
func toggle_fullscreen()->void:
	if OS.has_feature("web"):
		# Request from a real button gesture; desktop and Android browsers support it.
		# The result is asynchronous, so do not claim fullscreen before confirmation.
		JavaScriptBridge.eval("""(() => {
			const d=document;
			const current=d.fullscreenElement||d.webkitFullscreenElement;
			if(current){
				const exit=d.exitFullscreen||d.webkitExitFullscreen;
				if(exit) Promise.resolve(exit.call(d)).catch(()=>{});
				return;
			}
			const el=d.documentElement;
			const enter=el.requestFullscreen||el.webkitRequestFullscreen;
			if(!enter)return;
			try{
				Promise.resolve(enter.call(el)).then(()=>{
					if(screen.orientation&&screen.orientation.lock)
						screen.orientation.lock('landscape').catch(()=>{});
				}).catch(()=>{});
			}catch(_){}
		})()""",true)
		footer.text="Если браузер не открыл полный экран, проверь разрешения."
	else:
		var mode:=DisplayServer.window_get_mode()
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED if mode in [DisplayServer.WINDOW_MODE_FULLSCREEN,DisplayServer.WINDOW_MODE_EXCLUSIVE_FULLSCREEN] else DisplayServer.WINDOW_MODE_FULLSCREEN)
'''
p.write_text(s,encoding="utf-8")
# Expanded logical viewport with edge-aligned HUD. Retain the fixed 960x540
# coordinate space inside each dialog, spellbook and draggable panel.
p=root/"field/hud.gd";s=p.read_text(encoding="utf-8")
def replace(a,b):
    global s
    if s.count(a)!=1:raise RuntimeError("HUD anchor "+a[:70])
    s=s.replace(a,b,1)
replace("var last_frame_usec:=0","var last_frame_usec:=0\nvar server_ping_ms:=-1\nvar server_online:=false\nvar viewport_extra:=Vector2.ZERO")
replace('frame_stats.text="%.0f FPS  ·  p95 %.0f мс" % [30000.0/maxf(total,.001),frame_times[28]]','frame_stats.text="%.0f FPS  ·  %s" % [30000.0/maxf(total,.001),ping_text()]')
replace('book_editor.page=mobile_page if phone else book_editor.page','book_editor.page=mobile_page if phone else book_editor.page\n\tlayout_game_edges()')
replace('control.size = rect.size\n','control.size = rect.size\n\tif parent==ui:control.set_meta("c3_base_pos",rect.position)\n',)
replace('shade.visibility_changed.connect(cancel_bar_drag)','shade.visibility_changed.connect(cancel_bar_drag)\n\tget_viewport().size_changed.connect(resize_hud)\n\tresize_hud()')
replace('frame.position=Vector2(193,39)','frame.position=Vector2(193,39)+viewport_extra*.5')
replace('place(ui,frame_stats,Rect2(740,217,204,24))','place(ui,frame_stats,Rect2(710,217,234,24))')
s+='''
func ping_text()->String:
	if not server_online:return "Пинг —"
	return "Пинг %d мс"%server_ping_ms if server_ping_ms>=0 else "Пинг …"

func layout_game_edges()->void:
	if not is_instance_valid(log_plate):return
	var x:=viewport_extra.x
	var y:=viewport_extra.y
	for i in slots.size():
		var rect:=SkillButton.phone_rect(i%10) if phone else SkillButton.bar_rect(i)
		slots[i].position=rect.position+Vector2(x if phone else x*.5,y)
	stick.position=Vector2(0,308+y)
	log_plate.position=(Vector2(143,485) if phone else Vector2(145,430-(row_count-1)*60))+Vector2(x*.5,y)
	target_plate.position=(Vector2(148,447) if phone else Vector2(704,428-(row_count-1)*60))+Vector2(0 if phone else x,y)
	gateway.position=(Vector2(584,432) if phone else Vector2(884,373-(row_count-1)*60))+Vector2(x,y)
	row_key.position=(Vector2(617,488) if phone else Vector2(885,478))+Vector2(x,y)

func resize_hud()->void:
	viewport_extra=(get_viewport().get_visible_rect().size-Vector2(960,540)).max(Vector2.ZERO)
	for child in ui.get_children():
		if not child is Control or not child.has_meta("c3_base_pos"):continue
		if child in slots or child in [log_plate,target_plate,gateway,row_key,stick,shade,veil,desks,drag_ghost]:continue
		var base:Vector2=child.get_meta("c3_base_pos")
		var dx:=viewport_extra.x if base.x>=640 else (viewport_extra.x*.5 if base.x>=310 else 0.0)
		child.position=base+Vector2(dx,0)
	shade.size=Vector2(960,540)+viewport_extra
	veil.size=shade.size
	desks.size=shade.size
	frame.position=Vector2(193,39)+viewport_extra*.5
	options.position=Vector2(116,15)+viewport_extra*.5
	book_editor.position=viewport_extra*.5
	# Keep floating windows within the new canvas without resetting their layout.
	for panel_ in [bag,sheet]:
		panel_.position=panel_.position.clamp(Vector2.ZERO,(desks.size-panel_.size).max(Vector2.ZERO))
	layout_game_edges()
	cancel_bar_drag()
'''
p.write_text(s,encoding="utf-8")
edit("field/floating_panel.gd",[
 ('Vector2(960,540)-size','(get_viewport_rect().size-size).max(Vector2.ZERO)'),
])
edit("ford/online_world.gd",[
 ('\tw=world\n\tindicator=','\tw=world\n\tw.hud.server_online=true\n\tindicator='),
 ('\tw.hud.place(w.hud.ui,indicator,Rect2(315,4,300,18))','\tw.hud.place(w.hud.ui,indicator,Rect2(315,4,300,18))\n\tw.hud.resize_hud()'),
 ('\tticking=true\n\tvar result:Dictionary=await OnlinePreview.active_rpc("tick"','\tticking=true\n\tvar started:=Time.get_ticks_msec()\n\tvar result:Dictionary=await OnlinePreview.active_rpc("tick"'),
 ('\tif result.has("error"):tick_error=str(result.error);return\n\ttick_error=""','\tif result.has("error"):\n\t\ttick_error=str(result.error)\n\t\tw.hud.server_ping_ms=-1\n\t\treturn\n\tw.hud.server_ping_ms=int(Time.get_ticks_msec()-started)\n\ttick_error=""'),
])
# The lobby background fills the viewport while its 16:9 UI composition stays
# centered. The settings modal remains reachable on ultrawide and portrait.
edit("entry/lobby.gd",[
 ('var online_pending:=false','var online_pending:=false\nvar lobby_border:Panel'),
 ('\tvar border:=Panel.new()\n\tborder.position=','\tvar border:=Panel.new()\n\tlobby_border=border\n\tborder.position='),
 ('\tlobby_setting_changed("video","cap")','\tlobby_setting_changed("video","cap")\n\tget_viewport().size_changed.connect(resize_lobby)\n\tresize_lobby()'),
])
p=root/"entry/lobby.gd";s=p.read_text(encoding="utf-8")
s+='''
func resize_lobby()->void:
	var offset:Vector2=(get_viewport().get_visible_rect().size-Vector2(960,540)).max(Vector2.ZERO)*.5
	brand.position=Vector2(44,403)+offset
	place.position=Vector2(46,465)+offset
	lobby_border.position=Vector2(516,25)+offset
	preview.position=Vector2(36,36)+offset
	preview_controls.position=Vector2(116,465)+offset
	preferences.position=Vector2(116,15)+offset
'''
p.write_text(s,encoding="utf-8")
# Add the new checks to the existing native regression scene; no database
# requests or test account creation from CI.
p=root/"integration-tests/preview_test.gd";s=p.read_text(encoding="utf-8")
# This test is later converted to Node by the existing build workflow.
assert 'print("C3 V034 ONLINE PASS' in s
s=s.replace('\tprint("C3 V034 ONLINE PASS','\tif ProjectSettings.get_setting("display/window/stretch/aspect")!="expand":\n\t\tfail("Viewport does not expand");return\n\tvar hud:=preload("res://field/hud.gd").new()\n\tget_tree().root.add_child(hud)\n\thud.phone=true\n\thud.viewport_extra=Vector2(320,0)\n\thud.layout_game_edges()\n\tif hud.slots[0].position.x<1100 or hud.stick.position.x!=0:\n\t\tfail("Wide phone HUD edges incorrect");return\n\thud.server_online=true\n\thud.server_ping_ms=87\n\tif hud.ping_text()!="Пинг 87 мс":\n\t\tfail("Measured ping readout incorrect");return\n\thud.phone=false\n\thud.layout_game_edges()\n\tif not is_equal_approx(hud.slots[0].position.x,307):\n\t\tfail("Desktop hotbar centering incorrect");return\n\thud.free()\n\tprint("C3 DISPLAY 0343 PASS: viewport, wide mobile HUD, desktop bar and ping readout")\n\tprint("C3 V034 ONLINE PASS',1)
p.write_text(s,encoding="utf-8")
print("C3 0343 display and network timing applied")
