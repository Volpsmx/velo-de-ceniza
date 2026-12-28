class_name LevelLoader
extends RefCounted
## Cargador del formato de nivel JSON v1 (docs/02-arquitectura.md).
## Valida y rechaza con código exacto; espejo en velo_reference.py.
## Devuelve {"ok": true, "nivel": {...}} o
## {"ok": false, "codigo": String, "detalle": String}.


static func _error(codigo: String, detalle: String = "") -> Dictionary:
	return {"ok": false, "codigo": codigo, "detalle": detalle}


static func cargar(datos: Variant) -> Dictionary:
	if typeof(datos) != TYPE_DICTIONARY:
		return _error("formato_invalido", "raíz no es objeto")
	if datos.get("formato", "") != VeloConstants.FORMATO_NIVEL:
		return _error("formato_invalido", str(datos.get("formato", "")))
	if int(datos.get("version", -1)) != VeloConstants.VERSION_NIVEL:
		return _error("version_no_soportada", str(datos.get("version", "")))
	for campo in ["nombre", "vertices", "linedefs", "sidedefs",
			"sectores", "cosas"]:
		if not datos.has(campo):
			return _error("campo_faltante", campo)
	var vertices: Array = []
	for i in datos["vertices"].size():
		var v = datos["vertices"][i]
		if typeof(v) != TYPE_ARRAY or v.size() != 2:
			return _error("vertice_invalido", str(i))
		vertices.append(Vector2(float(v[0]), float(v[1])))
	if vertices.size() < 3:
		return _error("vertices_insuficientes")
	var sectores: Array = []
	for i in datos["sectores"].size():
		var s: Dictionary = datos["sectores"][i]
		for campo in ["suelo", "techo", "tex_suelo", "tex_techo", "luz"]:
			if not s.has(campo):
				return _error("campo_faltante", "sector %d %s" % [i, campo])
		if float(s["techo"]) <= float(s["suelo"]):
			return _error("sector_alturas_invalidas", str(i))
		if int(s["luz"]) < 0 or int(s["luz"]) > 255:
			return _error("luz_fuera_de_rango", str(i))
		for t in [s["tex_suelo"], s["tex_techo"]]:
			if not VeloConstants.TEXTURAS.has(t):
				return _error("textura_desconocida", str(t))
		var esp: String = s.get("especial", "")
		if not VeloConstants.ESPECIALES_SECTOR.has(esp):
			return _error("especial_sector_desconocido", esp)
		# Fase 3: rangos de movimiento opcionales (ascensor/plataforma/
		# techo trampa). Sin ellos el sector es fijo, como en Fase 1.
		var suelo := float(s["suelo"])
		var techo := float(s["techo"])
		var suelo_min := float(s.get("suelo_min", suelo))
		var suelo_max := float(s.get("suelo_max", suelo))
		var techo_min := float(s.get("techo_min", techo))
		if suelo_min > suelo or suelo > suelo_max:
			return _error("sector_rango_suelo_invalido", str(i))
		if techo_min < suelo or techo_min > techo:
			return _error("sector_rango_techo_invalido", str(i))
		sectores.append({
			"suelo": suelo, "techo": techo,
			"tex_suelo": s["tex_suelo"], "tex_techo": s["tex_techo"],
			"luz": int(s["luz"]), "especial": esp,
			"tag": int(s.get("tag", 0)),
			"suelo_min": suelo_min, "suelo_max": suelo_max,
			"techo_min": techo_min})
	if sectores.is_empty():
		return _error("sin_sectores")
	var sidedefs: Array = []
	for i in datos["sidedefs"].size():
		var sd: Dictionary = datos["sidedefs"][i]
		if not sd.has("sector"):
			return _error("campo_faltante", "sidedef %d sector" % i)
		if int(sd["sector"]) < 0 or int(sd["sector"]) >= sectores.size():
			return _error("sidedef_sector_invalido", str(i))
		for clave in ["tex_superior", "tex_media", "tex_inferior"]:
			var t: String = sd.get(clave, "")
			if t != "" and not VeloConstants.TEXTURAS.has(t):
				return _error("textura_desconocida", t)
		var off: Array = sd.get("offset", [0, 0])
		sidedefs.append({
			"sector": int(sd["sector"]),
			"tex_superior": sd.get("tex_superior", ""),
			"tex_media": sd.get("tex_media", ""),
			"tex_inferior": sd.get("tex_inferior", ""),
			"offset": Vector2(float(off[0]), float(off[1]))})
	var linedefs: Array = []
	for i in datos["linedefs"].size():
		var ld: Dictionary = datos["linedefs"][i]
		for campo in ["v1", "v2", "banderas", "lado_derecho",
				"lado_izquierdo"]:
			if not ld.has(campo):
				return _error("campo_faltante", "linedef %d %s" % [i, campo])
		var v1 := int(ld["v1"])
		var v2 := int(ld["v2"])
		if v1 < 0 or v1 >= vertices.size() or v2 < 0 \
				or v2 >= vertices.size():
			return _error("vertice_fuera_de_rango", str(i))
		if v1 == v2:
			return _error("linedef_degenerada", str(i))
		var banderas: Array = ld["banderas"]
		for b in banderas:
			if not VeloConstants.BANDERAS.has(b):
				return _error("bandera_desconocida", str(b))
		var der := int(ld["lado_derecho"])
		var izq := int(ld["lado_izquierdo"])
		for lado in [der, izq]:
			if lado != -1 and (lado < 0 or lado >= sidedefs.size()):
				return _error("sidedef_fuera_de_rango", str(i))
		if banderas.has("solida") and (der == -1) == (izq == -1):
			return _error("linedef_lados_invalidos", "solida %d" % i)
		if banderas.has("dos_lados") and (der < 0 or izq < 0):
			return _error("linedef_lados_invalidos", "dos_lados %d" % i)
		if banderas.has("solida") and banderas.has("dos_lados"):
			return _error("linedef_lados_invalidos", "ambas %d" % i)
		var esp: String = ld.get("especial", "")
		if not VeloConstants.ESPECIALES_LINEDEF.has(esp):
			return _error("especial_desconocido", esp)
		linedefs.append({
			"v1": v1, "v2": v2, "banderas": banderas, "especial": esp,
			"tag": int(ld.get("tag", 0)),
			"lado_derecho": der, "lado_izquierdo": izq})
	var cosas: Array = []
	var inicios := 0
	for c in datos["cosas"]:
		if not VeloConstants.TIPOS_COSA.has(c.get("tipo", "")):
			return _error("cosa_tipo_desconocido", str(c.get("tipo", "")))
		var pos: Array = c.get("pos", [0, 0])
		cosas.append({
			"tipo": c["tipo"],
			"pos": Vector2(float(pos[0]), float(pos[1])),
			"angulo": float(c.get("angulo", 0)),
			"dificultades": c.get("dificultades", [])})
		if c["tipo"] == "inicio_jugador":
			inicios += 1
	if inicios < 1:
		return _error("sin_inicio_jugador")
	if inicios > 1:
		return _error("inicio_duplicado")
	return {"ok": true, "nivel": {
		"nombre": datos["nombre"],
		"episodio": int(datos.get("episodio", 0)),
		"nivel": int(datos.get("nivel", 0)),
		"secreto": bool(datos.get("secreto", false)),
		"vertices": vertices, "linedefs": linedefs,
		"sidedefs": sidedefs, "sectores": sectores, "cosas": cosas}}


static func cargar_archivo(ruta: String) -> Dictionary:
	if not FileAccess.file_exists(ruta):
		return _error("archivo_no_existe", ruta)
	var texto := FileAccess.get_file_as_string(ruta)
	var datos: Variant = JSON.parse_string(texto)
	if datos == null:
		return _error("json_invalido", ruta)
	return cargar(datos)
