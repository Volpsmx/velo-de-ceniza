class_name LevelRenderer
extends Node3D
## Presentación: convierte los datos de mallas del compilador en
## MeshInstance3D agrupados por textura, con luz de sector como color
## de vértice. Fase 3: los triángulos dinámicos (puertas, ascensores,
## plataformas, techos trampa y luz parpadeante/pulsante) se
## reconstruyen cuando cambia la firma de alturas/luces, siguiendo
## las anclas (sector, suelo/techo) de cada vértice. Solo lee estado.

const RUTA_TEXTURAS := "res://assets/textures/%s.png"
const COLORES_RESPALDO := {
	"piedra_catedral": Color(0.32, 0.30, 0.34),
	"muro_oscuro": Color(0.16, 0.15, 0.18),
	"suelo_losa": Color(0.28, 0.27, 0.30),
	"techo_boveda": Color(0.20, 0.18, 0.22),
	"madera_oscura": Color(0.30, 0.20, 0.12),
	"hierro_herrajes": Color(0.22, 0.22, 0.26),
	"puerta_piedra": Color(0.36, 0.30, 0.26),
	"vitral_luz": Color(0.55, 0.16, 0.20),
	"suelo_ceniza": Color(0.38, 0.36, 0.38),
	"marmol_agrietado": Color(0.45, 0.43, 0.46),
	"runas_sigilo": Color(0.30, 0.20, 0.38),
	"cristal_morado": Color(0.42, 0.20, 0.55),
}

var _materiales: Dictionary = {}
var _tris_dinamicos: Array = []
var _nodos_dinamicos: Dictionary = {}  # textura -> MeshInstance3D
var _firma_dinamica: String = ""
var _nivel: Dictionary = {}


func construir(compilado: Dictionary, mundo: WorldModel) -> void:
	_nivel = compilado["nivel"]
	var estaticos: Dictionary = {}  # textura -> Array de tris
	for tri in compilado["mallas"]:
		if tri["dinamico"]:
			_tris_dinamicos.append(tri)
		else:
			if not estaticos.has(tri["textura"]):
				estaticos[tri["textura"]] = []
			estaticos[tri["textura"]].append(tri)
	for textura in estaticos:
		add_child(_instancia(estaticos[textura], textura, null))
	var por_textura: Dictionary = {}
	for tri in _tris_dinamicos:
		if not por_textura.has(tri["textura"]):
			por_textura[tri["textura"]] = []
		por_textura[tri["textura"]].append(tri)
	for textura in por_textura:
		var nodo := _instancia(por_textura[textura], textura, mundo)
		nodo.name = "Dinamico_%s" % textura
		add_child(nodo)
		_nodos_dinamicos[textura] = nodo
	_firma_dinamica = _firma(mundo)
	# antorchas: luz cálida puntual con presupuesto fijo
	for cosa in compilado["nivel"]["cosas"]:
		if cosa["tipo"] == "antorcha":
			var luz := OmniLight3D.new()
			var s := mundo.sector_en(cosa["pos"])
			var altura := mundo.suelo_en(s) + 2.2 if s >= 0 else 2.2
			luz.position = Vector3(cosa["pos"].x, altura, -cosa["pos"].y)
			luz.light_color = Color(1.0, 0.62, 0.32)
			luz.light_energy = 2.4
			luz.omni_range = 11.0
			luz.omni_attenuation = 1.15
			add_child(luz)


func _firma(mundo: WorldModel) -> String:
	var partes: Array = []
	for i in mundo.puertas:
		partes.append("%.3f" % mundo.puertas[i].techo)
	for i in mundo.moviles:
		partes.append("%.3f/%.3f" % [mundo.moviles[i].suelo,
			mundo.moviles[i].techo])
	for li in mundo.paredes_secretas:
		partes.append("sec%.3f" % mundo.paredes_secretas[li])
	for i in _nivel["sectores"].size():
		var esp: String = _nivel["sectores"][i]["especial"]
		if esp in ["luz_parpadeante", "luz_pulsante"]:
			partes.append("%.3f" % mundo.luz_en(i))
	return ",".join(partes)


## Reconstruye las mallas dinámicas si cambió alguna altura o luz.
## Nombre histórico de la Fase 1; cubre todos los especiales.
func actualizar_puertas(mundo: WorldModel) -> void:
	var firma := _firma(mundo)
	if firma == _firma_dinamica:
		return
	_firma_dinamica = firma
	var por_textura: Dictionary = {}
	for tri in _tris_dinamicos:
		if not por_textura.has(tri["textura"]):
			por_textura[tri["textura"]] = []
		por_textura[tri["textura"]].append(tri)
	for textura in por_textura:
		var nodo: MeshInstance3D = _nodos_dinamicos[textura]
		nodo.mesh = _malla(por_textura[textura], mundo)


func _pos_vertice(v: Dictionary, mundo: WorldModel) -> Vector3:
	var pos: Vector3 = v["pos"]
	if mundo == null or v["ancla_sector"] < 0:
		return pos
	var sector_def: Dictionary = _nivel["sectores"][v["ancla_sector"]]
	if v["ancla_tipo"] == "suelo":
		pos.y += mundo.suelo_en(v["ancla_sector"]) - sector_def["suelo"]
	elif v["ancla_tipo"] == "techo":
		pos.y += mundo.techo_en(v["ancla_sector"]) - sector_def["techo"]
	return pos


func _malla(tris: Array, mundo: WorldModel) -> ArrayMesh:
	var vertices := PackedVector3Array()
	var normales := PackedVector3Array()
	var uvs := PackedVector2Array()
	var colores := PackedColorArray()
	for tri in tris:
		var p: Array = []
		for v in tri["verts"]:
			p.append(_pos_vertice(v, mundo))
		if mundo != null and tri.get("parte", "") == "media_secreta":
			# La pared secreta se levanta al abrirse: el borde
			# inferior sube con la apertura de la lógica.
			var apertura: float = mundo.paredes_secretas.get(
				tri.get("linedef", -1), 0.0)
			if apertura > 0.0:
				var y_min := INF
				var y_max := -INF
				for punto in p:
					y_min = minf(y_min, punto.y)
					y_max = maxf(y_max, punto.y)
				for k in p.size():
					if is_equal_approx(p[k].y, y_min):
						p[k].y += apertura * (y_max - y_min)
		var normal: Vector3 = (p[1] - p[0]).cross(p[2] - p[0])
		normal = normal.normalized() if normal.length() > 0.0 \
			else Vector3.UP
		for k in tri["verts"].size():
			var v: Dictionary = tri["verts"][k]
			vertices.append(p[k])
			normales.append(normal)
			uvs.append(v["uv"])
			var l: float = v["luz"]
			if mundo != null and tri["sector"] >= 0:
				l = mundo.luz_en(tri["sector"])
			# Remapeo de presentación (Fase 6): la luz de sector
			# 110-200/255 sobre texturas ya oscuras dejaba suelo
			# y techo casi negros (media 5-27/255 en captura).
			# Suelo alto + ganancia: dark legible, sin tocar los
			# datos de nivel ni la lógica de luz.
			var l_disp := clampf(0.44 + 0.68 * l, 0.0, 1.25)
			colores.append(Color(l_disp, l_disp, l_disp))
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_NORMAL] = normales
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_COLOR] = colores
	var malla := ArrayMesh.new()
	malla.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return malla


func _instancia(tris: Array, textura: String,
		mundo: WorldModel) -> MeshInstance3D:
	var instancia := MeshInstance3D.new()
	instancia.mesh = _malla(tris, mundo)
	instancia.material_override = _material(textura)
	return instancia


func _material(textura: String) -> StandardMaterial3D:
	if _materiales.has(textura):
		return _materiales[textura]
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	var ruta := RUTA_TEXTURAS % textura
	if ResourceLoader.exists(ruta):
		mat.albedo_texture = load(ruta)
	else:
		mat.albedo_color = COLORES_RESPALDO.get(textura,
			Color(0.4, 0.4, 0.4))
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	mat.roughness = 0.95
	# Suelo/techo se descartaban por winding: negros absolutos.
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	if mat.albedo_texture != null:
		# Base emisiva suave con la propia textura: la piedra se
		# lee en penumbra y las antorchas siguen mandando encima.
		mat.emission_enabled = true
		mat.emission_texture = mat.albedo_texture
		mat.emission = Color(1, 1, 1)
		mat.emission_energy_multiplier = 0.14
	_materiales[textura] = mat
	return mat
