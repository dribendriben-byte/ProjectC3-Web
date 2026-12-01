"""C3 0.20.9: authored animal silhouette meshes and lightweight river shader.
Keep existing AI, animated pivots, terrain heights, obstacle bounds and hitboxes.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
(root/"ford/monster_art.gd").write_text('''extends RefCounted

static var geometry:Dictionary={}
static var materials:Dictionary={}

# Cache low-cost textured materials shared between all mobs of a species.
static func material(key:String,tint:Color)->StandardMaterial3D:
	if materials.has(key):return materials[key]
	var noise:=FastNoiseLite.new()
	noise.seed=328+key.hash()%10000
	noise.frequency=.18 if key.begins_with("fur") else .09
	var ramp:=Gradient.new()
	ramp.set_color(0,Color(.52,.49,.45))
	ramp.set_color(1,Color(.98,.96,.93))
	var color_map:=NoiseTexture2D.new()
	color_map.width=128
	color_map.height=128
	color_map.seamless=true
	color_map.noise=noise
	color_map.color_ramp=ramp
	var normal_map:=NoiseTexture2D.new()
	normal_map.width=128
	normal_map.height=128
	normal_map.seamless=true
	normal_map.noise=noise
	normal_map.as_normal_map=true
	normal_map.bump_strength=3.0
	var mat:=StandardMaterial3D.new()
	mat.albedo_color=tint
	mat.albedo_texture=color_map
	mat.normal_enabled=true
	mat.normal_texture=normal_map
	mat.normal_scale=.45
	mat.roughness=.92
	mat.uv1_triplanar=true
	mat.uv1_scale=Vector3(3.0,2.0,3.0)
	mat.cull_mode=BaseMaterial3D.CULL_DISABLED
	materials[key]=mat
	return mat

# Elliptical cross-section sculpting rather than separate stretched boxes.
# Sections are (z, centre_y, half_width, half_height) and use smooth normals.
static func loft(parent:Node3D,key:String,sections:Array,mat:Material)->MeshInstance3D:
	if not geometry.has(key):
		var tool:=SurfaceTool.new()
		tool.begin(Mesh.PRIMITIVE_TRIANGLES)
		var count:=12
		for i in range(sections.size()-1):
			for k in count:
				var a:=ring_point(sections[i],k,count)
				var b:=ring_point(sections[i+1],k,count)
				var c:=ring_point(sections[i+1],(k+1)%count,count)
				var d:=ring_point(sections[i],(k+1)%count,count)
				for v in [a,c,b,a,d,c]:
					tool.set_smooth_group(0)
					tool.add_vertex(v)
		tool.generate_normals()
		tool.index()
		geometry[key]=tool.commit()
	var node:=MeshInstance3D.new()
	node.mesh=geometry[key]
	node.material_override=mat
	parent.add_child(node)
	return node

static func ring_point(s:Array,k:int,n:int)->Vector3:
	var t:=TAU*float(k)/n
	return Vector3(cos(t)*float(s[2]),float(s[1])+sin(t)*float(s[3]),float(s[0]))

static func clear_parts(parent:Node3D)->void:
	for child in parent.get_children():
		if child is MeshInstance3D:
			parent.remove_child(child)
			child.queue_free()

static func oval(parent:Node3D,key:String,at:Vector3,size_:Vector3,mat:Material)->MeshInstance3D:
	if not geometry.has(key):
		var m:=SphereMesh.new()
		m.radius=.5
		m.height=1.0
		m.radial_segments=12
		m.rings=6
		geometry[key]=m
	var node:=MeshInstance3D.new()
	node.mesh=geometry[key]
	node.material_override=mat
	node.position=at
	node.scale=size_
	parent.add_child(node)
	return node

static func wolf(torso:Node3D,limbs:Array)->void:
	clear_parts(torso)
	var fur:=material("fur",Color("#81756a"))
	var dark:=material("fur_dark",Color("#4e443c"))
	var pale:=material("fur_chest",Color("#a79b86"))
	loft(torso,"wolf_body",[
		[-.76,.66,.025,.025],[-.61,.66,.25,.25],[-.30,.65,.25,.25],
		[.10,.70,.23,.27],[.39,.77,.32,.34],[.61,.85,.23,.27],[.71,.89,.06,.12]],fur)
	loft(torso,"wolf_head",[
		[.40,.89,.08,.14],[.55,.97,.23,.24],[.76,.99,.22,.21],
		[.92,.93,.14,.12],[1.10,.88,.09,.08],[1.16,.88,.025,.025]],fur)
	oval(torso,"oval",Vector3(0,.84,.99),Vector3(.26,.17,.34),pale)
	oval(torso,"oval",Vector3(0,.90,1.15),Vector3(.18,.12,.10),dark)
	for side in [-1,1]:
		var ear:=oval(torso,"oval",Vector3(side*.16,1.19,.60),Vector3(.15,.31,.16),dark)
		ear.rotation.z=-side*.22
		var eye:=oval(torso,"oval",Vector3(side*.175,1.02,.85),Vector3(.065,.050,.060),material("eye",Color("#d7a353")))
		eye.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var tail:=loft(torso,"wolf_tail",[
		[-1.28,.40,.015,.015],[-1.14,.47,.09,.09],[-.94,.57,.11,.11],[-.73,.69,.08,.08],[-.58,.72,.03,.03]],dark)
	tail.name="WolfTail"
	for i in limbs.size():
		var limb:Node3D=limbs[i]
		clear_parts(limb)
		oval(limb,"oval",Vector3(0,-.12,0),Vector3(.24,.33,.23),fur)
		oval(limb,"oval",Vector3(0,-.33,.025),Vector3(.135,.28,.14),dark)
		oval(limb,"oval",Vector3(0,-.48,.085),Vector3(.20,.13,.29),dark)

static func stone_skin(root:Node3D)->void:
	var rock:=material("stone",Color("#817d73"))
	for child in root.find_children("*","MeshInstance3D",true,false):
		var part:MeshInstance3D=child
		if part.mesh==null:continue
		for i in part.mesh.get_surface_count():
			var source=part.get_active_material(i)
			if not source is StandardMaterial3D:continue
			if source.albedo_color.r>source.albedo_color.b*1.35:continue
			part.set_surface_override_material(i,rock)

static func bark_skin(root:Node3D)->void:
	var bark:=material("bark",Color("#8d7455"))
	for child in root.find_children("*","MeshInstance3D",true,false):
		var part:MeshInstance3D=child
		if part.mesh==null:continue
		for i in part.mesh.get_surface_count():
			var source=part.get_active_material(i)
			if not source is StandardMaterial3D:continue
			var mat:=source.duplicate() as StandardMaterial3D
			mat.normal_enabled=true
			mat.normal_texture=bark.normal_texture
			mat.normal_scale=.6
			mat.uv1_triplanar=true
			mat.uv1_scale=Vector3(3.0,1.4,3.0)
			part.set_surface_override_material(i,mat)
''',encoding="utf-8")
p=root/"ford/creature.gd";s=p.read_text(encoding="utf-8")
a='\tpolish_monster()\n\tfor limb in limbs: contacts.append(limb.position)'
b='''	polish_monster()
	var art=preload("res://ford/monster_art.gd")
	if kind==1:art.wolf(torso,limbs)
	elif kind==2:art.stone_skin(torso)
	else:art.bark_skin(self)
	for limb in limbs: contacts.append(limb.position)'''
if s.count(a)!=1:raise RuntimeError("Monster art insertion anchor changed")
s=s.replace(a,b)
p.write_text(s,encoding="utf-8")

# Cheap analytic ripples, bank gradient and sun glints. No screen textures,
# reflection probes, compute shaders or real-time displacement on collision mesh.
(root/"ford/water.gdshader").write_text('''shader_type spatial;
render_mode cull_disabled;
varying vec3 local_pos;
void vertex(){local_pos=VERTEX;}
void fragment(){
	vec2 p=local_pos.xz;
	float bank=abs(p.x-(.105*p.y+1.15*sin(p.y*.16)));
	float shallows=smoothstep(.35,2.42,bank);
	float wave_a=sin(p.x*3.4+p.y*5.2-TIME*1.35);
	float wave_b=sin(p.x*6.2-p.y*1.8+TIME*.85);
	vec3 deep=vec3(.057,.186,.205);
	vec3 shallow=vec3(.22,.37,.31);
	vec3 water=mix(deep,shallow,shallows);
	float crests=smoothstep(.86,1.0,wave_a)*smoothstep(.15,.93,wave_b);
	float foam=smoothstep(2.24,2.64,bank)*smoothstep(.40,.98,sin(p.y*8.0+TIME*.7+wave_b));
	ALBEDO=mix(water,vec3(.63,.72,.66),crests*.14+foam*.36);
	NORMAL_MAP=vec3(.5+.045*wave_a,.5+.045*wave_b,1.0);
	NORMAL_MAP_DEPTH=.65;
	ROUGHNESS=.42+shallows*.20;
	SPECULAR=.38;
}
''',encoding="utf-8")
print("C3 0209 wolf silhouette, shared fur/rock/bark materials and river shading")
