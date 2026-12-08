"""Isolated class combat candidate UI; apply after field_pvp_0352.py."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(path,pairs):
    p=root/path;s=p.read_text(encoding="utf-8")
    for a,b in pairs:
        if s.count(a)!=1:raise RuntimeError(f"{path}: expected one anchor {a[:100]!r}, got {s.count(a)}")
        s=s.replace(a,b,1)
    p.write_text(s,encoding="utf-8")
edit("project.godot",[('config/version="0.35.2-field-pvp"','config/version="0.35.3-class-pvp"')])
edit("entry/online_preview.gd",[
 ('"/rest/v1/rpc/c3_v0352_pvp"]','"/rest/v1/rpc/c3_v0352_pvp","/rest/v1/rpc/c3_v0353_pvp"]'),
 ('["status","enable","disable","strike","recover"]','["status","enable","disable","strike","skill","recover"]'),
 ('await post("/rest/v1/rpc/c3_v0352_pvp",','await post("/rest/v1/rpc/c3_v0353_pvp",'),
])
edit("ford/online_world.gd",[
 ('var field_attack:Button','var field_attack:Button\nvar field_skill:Button'),
 ('Добровольный режим. Атаки только участников за городом. Отдельные 100 HP, удар 20 HP, без потери обычного HP, вещей или EXP.','Добровольный режим за городом. Урон и дальность зависят от базового класса; скилл имеет отдельный кулдаун. Отдельные 100 HP, без потери обычного HP, вещей или EXP.'),
 ('\tfield_attack.pressed.connect(field_attack_selected)','''\tfield_attack.pressed.connect(field_attack_selected)
\tfield_skill=w.hud.button("Боевой навык")
\tfield_rows.add_child(field_skill)
\tfield_skill.pressed.connect(field_skill_selected)'''),
 ('\t\tfield_attack.disabled=not field_can_attack()','''\t\tfield_attack.disabled=not field_can_attack()
\t\tif is_instance_valid(field_skill):field_skill.disabled=not field_can_attack() or not bool(field_state.get("skill_ready",false))'''),
 ('\tfield_attack.visible=enabled','''\tfield_attack.visible=enabled
\tfield_skill.visible=enabled
\tfield_skill.text=str(field_state.get("skill_name","Боевой навык"))+(" · готов" if bool(field_state.get("skill_ready",false)) else " · кулдаун")
\tfield_skill.disabled=not field_can_attack() or not bool(field_state.get("skill_ready",false))'''),
 ('float(row.get("distance",100))>3.2','float(row.get("distance",100))>field_attack_range(field_state)'),
 ('\tawait request_field("strike",{"target":id})','''\tawait request_field("strike",{"target":id})

static func field_attack_range(state:Dictionary)->float:
\treturn clampf(float(state.get("attack_range",3.2)),3.2,8.0)

func field_skill_selected()->void:
\tif not field_panel_visible() or not field_can_attack() or not bool(field_state.get("skill_ready",false)):return
\tvar id:String=str(field_target.get_item_metadata(field_target.selected))
\tawait request_field("skill",{"target":id})'''),
 ('not action in field_commands(field_state)','not (("strike" if action=="skill" else action) in field_commands(field_state))'),
 ('"Combat lock":"Нельзя выйти из PvP во время боя."','"Skill cooldown":"Навык ещё восстанавливается.","Combat lock":"Нельзя выйти из PvP во время боя."'),
 ('\t\tif action=="strike":\n\t\t\tfield_next_attack=','\t\tif action in ["strike","skill"]:\n\t\t\tfield_next_attack='),
 ('"hit":"Удар: −20 HP."','"hit":"Урон: −%d HP."%int(field_state.get("damage",0))'),
])
edit("integration-tests/preview_test.gd",[
 ('\tprint("C3 V034 ONLINE PASS','''\tif not is_equal_approx(FieldNet.field_attack_range({"attack_range":8.0}),8.0) or not is_equal_approx(FieldNet.field_attack_range({}),3.2):
\t\tfail("Class range display invalid");return
\tprint("C3 COMBAT UI 0353 PASS: class range defaults")
\tprint("C3 V034 ONLINE PASS'''),
])
print("C3 0353 class combat candidate UI applied")
