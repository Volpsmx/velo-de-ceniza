class_name LevelRenderer
extends Node3D
## Presentación: convierte los datos de mallas del compilador en
## MeshInstance3D agrupados por textura, con luz de sector como color
## de vértice. Fase 3: los triángulos dinámicos (puertas, ascensores,
## plataformas, techos trampa y luz parpadeante/pulsante) se
## reconstruyen cuando cambia la firma de alturas/luces, siguiendo
## las anclas (sector, suelo/techo) de cada vértice. Solo lee estado.

const RUTA_TEXTURAS := "res://assets/textures/%s.png"
const SHADER_MURO := preload("res://src/render/muro_piedra.gdshader")
# Molduras y pilastras: solo adorno, sin colisión. Sobresalen menos
# que el radio del jugador para que nunca atraviesen la cámara.
const ZOCALO_ALTO := 0.28
const CORNISA_ALTO := 0.22
const MOLDURA_FONDO := 0.20
const PILASTRA_LADO := 0.34
const PILASTRA_PASO := 4.0
const TEX_MOLDURA := "marmol_agrietado"
const TEX_PILASTRA := "muro_oscuro"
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
var _adornos_secretos: Dictionary = {}  # linedef -> Node3D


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
	_construir_adornos(compilado["mallas"])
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
	for linedef in _adornos_secretos:
		_adornos_secretos[linedef].visible = \
			float(mundo.paredes_secretas.get(linedef, 0.0)) <= 0.0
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
	var contacto := PackedVector2Array()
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
		var es_muro := absf(normal.y) < 0.5
		var base_y: float = minf(p[0].y, minf(p[1].y, p[2].y))
		var tope_y: float = maxf(p[0].y, maxf(p[1].y, p[2].y))
		for k in tri["verts"].size():
			var v: Dictionary = tri["verts"][k]
			vertices.append(p[k])
			normales.append(normal)
			contacto.append(Vector2(p[k].y - base_y, tope_y - p[k].y)
				if es_muro else Vector2(99.0, 99.0))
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
	arrays[Mesh.ARRAY_TEX_UV2] = contacto
	var malla := ArrayMesh.new()
	malla.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return malla


func _instancia(tris: Array, textura: String,
		mundo: WorldModel) -> MeshInstance3D:
	var instancia := MeshInstance3D.new()
	instancia.mesh = _malla(tris, mundo)
	instancia.material_override = _material(textura)
	return instancia


func _material(textura: String) -> ShaderMaterial:
	if _materiales.has(textura):
		return _materiales[textura]
	var mat := ShaderMaterial.new()
	mat.shader = SHADER_MURO
	var ruta := RUTA_TEXTURAS % textura
	if ResourceLoader.exists(ruta):
		mat.set_shader_parameter("textura", load(ruta))
	else:
		mat.set_shader_parameter("tinte", COLORES_RESPALDO.get(textura,
			Color(0.4, 0.4, 0.4)))
	_materiales[textura] = mat
	return mat


# ------------------------------------------------- molduras y pilastras

## Añade zócalo, cornisa y pilastras a los muros ciegos fijos (de
## suelo a techo) y a las paredes secretas, para que un secreto no
## se distinga de un muro normal.
func _construir_adornos(tris: Array) -> void:
	var vistos: Dictionary = {}
	var fijos := _nuevo_lote()
	var secretos: Dictionary = {}  # linedef -> lote
	for tri in tris:
		var secreta: bool = tri.get("parte", "") == "media_secreta"
		if not secreta and (tri["dinamico"] or tri["parte"] != "pared"):
			continue
		var sector: int = tri["sector"]
		if sector < 0:
			continue
		var a := Vector2.INF
		var b := Vector2.INF
		var y0 := INF
		var y1 := -INF
		for v in tri["verts"]:
			var pos: Vector3 = v["pos"]
			var plano := Vector2(pos.x, pos.z)
			y0 = minf(y0, pos.y)
			y1 = maxf(y1, pos.y)
			if a == Vector2.INF:
				a = plano
			elif not plano.is_equal_approx(a):
				b = plano
		if b == Vector2.INF:
			continue
		var def: Dictionary = _nivel["sectores"][sector]
		if not secreta and (absf(y0 - float(def["suelo"])) > 0.01
				or absf(y1 - float(def["techo"])) > 0.01):
			continue
		# los dos triángulos de un quad comparten tramo: uno basta
		var invertir := b.x < a.x or (b.x == a.x and b.y < a.y)
		var clave := "%s|%s|%.2f" % [b if invertir else a,
			a if invertir else b, y0]
		if vistos.has(clave) or y1 - y0 < 1.0:
			continue
		vistos[clave] = true
		var luz: float = tri["verts"][0]["luz"]
		var lote := fijos
		if secreta:
			var linedef: int = tri.get("linedef", -1)
			if not secretos.has(linedef):
				secretos[linedef] = _nuevo_lote()
			lote = secretos[linedef]
		_adornar_tramo(lote, a, b, y0, y1, luz)
	_volcar_lote(fijos, self)
	for linedef in secretos:
		var nodo := Node3D.new()
		add_child(nodo)
		_volcar_lote(secretos[linedef], nodo)
		_adornos_secretos[linedef] = nodo


func _nuevo_lote() -> Dictionary:
	return {TEX_MOLDURA: [], TEX_PILASTRA: []}


func _adornar_tramo(lote: Dictionary, a: Vector2, b: Vector2,
		y0: float, y1: float, luz: float) -> void:
	var largo := a.distance_to(b)
	var eje := (b - a) / largo
	var centro := (a + b) * 0.5
	_caja(lote[TEX_MOLDURA], centro, eje, largo, MOLDURA_FONDO,
		y0, y0 + ZOCALO_ALTO, y0, y1, luz)
	_caja(lote[TEX_MOLDURA], centro, eje, largo, MOLDURA_FONDO,
		y1 - CORNISA_ALTO, y1, y0, y1, luz)
	var tramos := maxi(1, int(round(largo / PILASTRA_PASO)))
	for i in tramos + 1:
		var punto := a.lerp(b, float(i) / tramos)
		_caja(lote[TEX_PILASTRA], punto, eje, PILASTRA_LADO,
			PILASTRA_LADO, y0, y1, y0, y1, luz * 1.12)


## Prisma sin tapas horizontales salvo la superior e inferior, en el
## mismo formato de triángulos que entrega el compilador.
func _caja(destino: Array, centro: Vector2, eje: Vector2, largo: float,
		fondo: float, y0: float, y1: float, muro_y0: float,
		muro_y1: float, luz: float) -> void:
	var u := eje * largo * 0.5
	var w := eje.orthogonal() * fondo * 0.5
	var esquinas: Array[Vector2] = [centro - u - w, centro + u - w,
		centro + u + w, centro - u + w]
	var punto := func(i: int, y: float) -> Vector3:
		return Vector3(esquinas[i].x, y, esquinas[i].y)
	var caras: Array = []
	for i in 4:
		var j := (i + 1) % 4
		var ancho := esquinas[i].distance_to(esquinas[j])
		caras.append([[punto.call(i, y0), punto.call(j, y0),
			punto.call(j, y1), punto.call(i, y1)],
			Vector2(ancho, y1 - y0)])
	for y in [y0, y1]:
		if y > muro_y0 + 0.01 and y < muro_y1 - 0.01:
			caras.append([[punto.call(0, y), punto.call(1, y),
				punto.call(2, y), punto.call(3, y)],
				Vector2(largo, fondo)])
	for cara in caras:
		var p: Array = cara[0]
		var medida: Vector2 = cara[1] / VeloConstants.TEXTURE_WORLD_SIZE
		var uv: Array[Vector2] = [Vector2(0.0, medida.y), medida,
			Vector2(medida.x, 0.0), Vector2.ZERO]
		for indices in [[0, 1, 2], [0, 2, 3]]:
			var verts: Array = []
			for k in indices:
				verts.append({"pos": p[k], "uv": uv[k], "luz": luz,
					"ancla_sector": -1, "ancla_tipo": ""})
			destino.append({"verts": verts, "sector": -1})


func _volcar_lote(lote: Dictionary, padre: Node) -> void:
	for textura in lote:
		if not (lote[textura] as Array).is_empty():
			padre.add_child(_instancia(lote[textura], textura, null))
