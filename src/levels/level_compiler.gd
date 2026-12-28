class_name LevelCompiler
extends RefCounted
## Compilador/validador de niveles: cierre de sectores, alcanzabilidad,
## sigilos antes que sus puertas, salida, navegación, visibilidad y
## datos de mallas 3D. Espejo en velo_reference.py (compilar_nivel).
## Devuelve {"ok": true, "compilado": {...}} o error con código exacto.


static func _error(codigo: String, detalle: String = "") -> Dictionary:
	return {"ok": false, "codigo": codigo, "detalle": detalle}


static func _bucles_sector(nivel: Dictionary, indice: int) -> Dictionary:
	var aristas: Array = []
	for li in nivel["linedefs"].size():
		var ld: Dictionary = nivel["linedefs"][li]
		for par in [["lado_izquierdo", false], ["lado_derecho", true]]:
			var sd: int = ld[par[0]]
			if sd >= 0 and nivel["sidedefs"][sd]["sector"] == indice:
				var a: Vector2 = nivel["vertices"][ld["v2"] if par[1] else ld["v1"]]
				var b: Vector2 = nivel["vertices"][ld["v1"] if par[1] else ld["v2"]]
				aristas.append([a, b])
	if aristas.is_empty():
		return _error("sector_sin_aristas", str(indice))
	var bucles: Array = []
	var restantes: Array = aristas.duplicate()
	while not restantes.is_empty():
		var primera: Array = restantes.pop_front()
		var inicio: Vector2 = primera[0]
		var actual: Vector2 = primera[1]
		var bucle: Array = [inicio, actual]
		while actual != inicio:
			var encontrada := -1
			for k in restantes.size():
				if restantes[k][0] == actual:
					encontrada = k
					break
			if encontrada < 0:
				return _error("sector_no_cerrado", "sector %d" % indice)
			actual = restantes[encontrada][1]
			restantes.remove_at(encontrada)
			if actual != inicio:
				bucle.append(actual)
		if bucle.size() < 3:
			return _error("sector_no_cerrado", str(indice))
		bucles.append(bucle)
	return {"ok": true, "bucles": bucles}


static func sector_en_punto(poligonos: Array, p: Vector2) -> int:
	var candidatos: Array = []
	for i in poligonos.size():
		var dentro := false
		for bucle in poligonos[i]:
			if VeloGeometry.punto_en_poligono(p, bucle):
				dentro = not dentro
		if dentro:
			candidatos.append(i)
	if candidatos.is_empty():
		return -1
	if candidatos.size() == 1:
		return candidatos[0]
	var mejor: int = candidatos[0]
	var mejor_area := INF
	for i in candidatos:
		var area := 0.0
		for bucle in poligonos[i]:
			area += VeloGeometry.area_firmada(bucle)
		if absf(area) < mejor_area:
			mejor_area = absf(area)
			mejor = i
	return mejor


## ¿Puede el jugador cruzar caminando? Fase 3: los sectores móviles
## cuentan con todo su rango de suelo (un ascensor conecta el piso
## bajo y el alto) y su techo máximo.
static func _transitable(nivel: Dictionary, ld: Dictionary,
		sigilos: Array) -> bool:
	if not ld["banderas"].has("dos_lados") \
			or ld["banderas"].has("bloquea_paso"):
		return false
	var sa: Dictionary = nivel["sectores"][
		nivel["sidedefs"][ld["lado_izquierdo"]]["sector"]]
	var sb: Dictionary = nivel["sectores"][
		nivel["sidedefs"][ld["lado_derecho"]]["sector"]]
	var techo: float = minf(sa["techo"], sb["techo"])
	var suelo: float = maxf(sa["suelo_min"], sb["suelo_min"])
	if techo - suelo < VeloConstants.PLAYER_HEIGHT:
		return false
	if sa["suelo_max"] + VeloConstants.STEP_HEIGHT < sb["suelo_min"]:
		return false
	if sb["suelo_max"] + VeloConstants.STEP_HEIGHT < sa["suelo_min"]:
		return false
	if ld["especial"] == "puerta_sigilo":
		if ld["tag"] < 1 or ld["tag"] > 3:
			return false
		return sigilos.has(VeloConstants.SIGILOS[ld["tag"] - 1])
	return true


## Sectores que se mueven en juego: puertas (especial de sector) y
## destinos por tag de ascensor/plataforma/techo_trampa/interruptor.
## Devuelve {sector: tipo}; puerta manda sobre el resto.
static func sectores_moviles(nivel: Dictionary) -> Dictionary:
	var moviles: Dictionary = {}
	for ld in nivel["linedefs"]:
		if VeloConstants.ESPECIALES_MOVIL.has(ld["especial"]) \
				and ld["tag"] != 0:
			for i in nivel["sectores"].size():
				if nivel["sectores"][i]["tag"] == ld["tag"] \
						and not moviles.has(i):
					moviles[i] = ld["especial"]
	for i in nivel["sectores"].size():
		if nivel["sectores"][i]["especial"] == "puerta":
			moviles[i] = "puerta"
	return moviles


static func compilar(nivel: Dictionary) -> Dictionary:
	var poligonos: Array = []
	for i in nivel["sectores"].size():
		var res := _bucles_sector(nivel, i)
		if not res["ok"]:
			return res
		var bucles: Array = res["bucles"]
		bucles.sort_custom(func(a, b):
			return absf(VeloGeometry.area_firmada(a)) \
				> absf(VeloGeometry.area_firmada(b)))
		for k in bucles.size():
			var area := VeloGeometry.area_firmada(bucles[k])
			if (k == 0 and area < 0.0) or (k > 0 and area > 0.0):
				bucles[k].reverse()
		poligonos.append(bucles)
	var usados := {}
	for ld in nivel["linedefs"]:
		for clave in ["lado_derecho", "lado_izquierdo"]:
			if ld[clave] >= 0:
				if usados.has(ld[clave]):
					return _error("sidedef_repetido", str(ld[clave]))
				usados[ld[clave]] = true
	if usados.size() != nivel["sidedefs"].size():
		return _error("sidedef_huerfano")
	var sector_cosa: Array = []
	for c in nivel["cosas"]:
		var s := sector_en_punto(poligonos, c["pos"])
		if s < 0:
			return _error("cosa_fuera_de_sector", c["tipo"])
		sector_cosa.append(s)
	var sector_inicio := -1
	for i in nivel["cosas"].size():
		if nivel["cosas"][i]["tipo"] == "inicio_jugador":
			sector_inicio = sector_cosa[i]
	# Fase 3: especiales bien formados, con destino real
	var moviles := sectores_moviles(nivel)
	for li in nivel["linedefs"].size():
		var ld: Dictionary = nivel["linedefs"][li]
		var esp: String = ld["especial"]
		if esp == "puerta_sigilo" and (ld["tag"] < 1 or ld["tag"] > 3):
			return _error("sigilo_invalido", str(li))
		if esp == "pared_secreta" \
				and not ld["banderas"].has("dos_lados"):
			return _error("especial_no_cruzable",
				"pared_secreta linedef %d" % li)
		if esp in ["puerta", "puerta_sigilo", "puerta_cierre"]:
			var junto_a_puerta := false
			for clave in ["lado_derecho", "lado_izquierdo"]:
				if ld[clave] >= 0 and nivel["sectores"][
						nivel["sidedefs"][ld[clave]]["sector"]
						]["especial"] == "puerta":
					junto_a_puerta = true
			if not junto_a_puerta:
				return _error("puerta_sin_sector", str(li))
		if VeloConstants.ESPECIALES_MOVIL.has(esp):
			var hay_destino := false
			for sec in nivel["sectores"]:
				if sec["tag"] == ld["tag"] and ld["tag"] != 0:
					hay_destino = true
			if not hay_destino:
				return _error("especial_sin_destino",
					"%s linedef %d" % [esp, li])
		if esp in ["teletransporte", "techo_trampa"] \
				and not ld["banderas"].has("dos_lados"):
			return _error("especial_no_cruzable",
				"%s linedef %d" % [esp, li])
		if esp == "teletransporte":
			var hay_destino := false
			for ci in nivel["cosas"].size():
				if nivel["cosas"][ci]["tipo"] \
						== "destino_teletransporte" and ld["tag"] != 0 \
						and nivel["sectores"][sector_cosa[ci]]["tag"] \
						== ld["tag"]:
					hay_destino = true
			if not hay_destino:
				return _error("especial_sin_destino",
					"teletransporte linedef %d" % li)
	for i in moviles:
		var sec: Dictionary = nivel["sectores"][i]
		if moviles[i] in ["ascensor", "plataforma"] \
				and sec["suelo_max"] <= sec["suelo_min"]:
			return _error("movil_sin_rango", "sector %d" % i)
		if moviles[i] == "techo_trampa" \
				and sec["techo_min"] >= sec["techo"]:
			return _error("movil_sin_rango", "sector %d" % i)
	var ady: Array = []
	for i in nivel["sectores"].size():
		ady.append([])
	for li in nivel["linedefs"].size():
		var ld: Dictionary = nivel["linedefs"][li]
		if not ld["banderas"].has("dos_lados"):
			continue
		var a: int = nivel["sidedefs"][ld["lado_izquierdo"]]["sector"]
		var b: int = nivel["sidedefs"][ld["lado_derecho"]]["sector"]
		ady[a].append([b, li])
		ady[b].append([a, li])
	for li in nivel["linedefs"].size():
		var ld: Dictionary = nivel["linedefs"][li]
		if ld["especial"] != "teletransporte":
			continue
		var destinos: Array = []
		for ci in nivel["cosas"].size():
			if nivel["cosas"][ci]["tipo"] == "destino_teletransporte" \
					and nivel["sectores"][sector_cosa[ci]]["tag"] \
					== ld["tag"]:
				destinos.append(sector_cosa[ci])
		for clave in ["lado_derecho", "lado_izquierdo"]:
			if ld[clave] >= 0:
				var origen_s: int = \
					nivel["sidedefs"][ld[clave]]["sector"]
				for d in destinos:
					ady[origen_s].append([d, li])
	var sigilos: Array = []
	var alcanzables := {sector_inicio: true}
	var cambio := true
	while cambio:
		cambio = false
		for s in alcanzables.keys():
			for par in ady[s]:
				if not alcanzables.has(par[0]) and _transitable(
						nivel, nivel["linedefs"][par[1]], sigilos):
					alcanzables[par[0]] = true
					cambio = true
		for i in nivel["cosas"].size():
			var tipo: String = nivel["cosas"][i]["tipo"]
			if alcanzables.has(sector_cosa[i]) \
					and tipo.begins_with("sigilo_"):
				var nombre := tipo.trim_prefix("sigilo_")
				if not sigilos.has(nombre):
					sigilos.append(nombre)
					cambio = true
	var salidas: Array = []
	for li in nivel["linedefs"].size():
		var ld: Dictionary = nivel["linedefs"][li]
		if ld["especial"] in ["salida", "salida_secreta"]:
			for clave in ["lado_derecho", "lado_izquierdo"]:
				if ld[clave] >= 0 and alcanzables.has(
						nivel["sidedefs"][ld[clave]]["sector"]):
					salidas.append(li)
	if salidas.is_empty():
		return _error("salida_no_alcanzable")
	for ld in nivel["linedefs"]:
		if ld["especial"] == "puerta_sigilo" \
				and ld["tag"] >= 1 and ld["tag"] <= 3:
			var nombre: String = VeloConstants.SIGILOS[ld["tag"] - 1]
			var hay := false
			for i in nivel["cosas"].size():
				if nivel["cosas"][i]["tipo"] == "sigilo_" + nombre \
						and alcanzables.has(sector_cosa[i]):
					hay = true
			if not hay:
				return _error("sigilo_tras_su_puerta", nombre)
	var avisos: Array = []
	for i in nivel["sectores"].size():
		var s: Dictionary = nivel["sectores"][i]
		if s["techo"] - s["suelo"] < VeloConstants.PLAYER_HEIGHT:
			continue
		if not alcanzables.has(i):
			avisos.append(("secreto_no_alcanzable:%d" % i)
				if s["especial"] == "secreto"
				else ("sector_no_alcanzable:%d" % i))
	return {"ok": true, "compilado": {
		"nivel": nivel, "poligonos": poligonos,
		"sector_inicio": sector_inicio, "sector_cosa": sector_cosa,
		"alcanzables": alcanzables.keys(), "sigilos": sigilos,
		"salidas": salidas, "avisos": avisos,
		"mallas": _generar_mallas(nivel, poligonos),
		"navegacion": _generar_navegacion(nivel, poligonos),
		"visibilidad": _generar_visibilidad(ady),
		"moviles": moviles,
		"secretos_total": nivel["sectores"].filter(
			func(sec): return sec["especial"] == "secreto").size()}}


static func _tri3d(puntos2d: Array, altura: float, textura: String,
		luz: float, dinamico: bool, sector: int = -1,
		parte: String = "", ancla_tipo: String = "") -> Dictionary:
	var verts: Array = []
	for p in puntos2d:
		verts.append({
			"pos": Vector3(p.x, altura, -p.y),
			"uv": Vector2(p.x, p.y) / VeloConstants.TEXTURE_WORLD_SIZE,
			"luz": luz, "ancla_sector": sector,
			"ancla_tipo": ancla_tipo})
	return {"textura": textura, "verts": verts, "dinamico": dinamico,
		"sector": sector, "parte": parte}


## Quad vertical a->b entre h0..h1. ancla_abajo/arriba:
## [sector, "suelo"|"techo"] que arrastra cada borde cuando ese
## sector se mueve; [] = borde fijo.
static func _quad_pared(a: Vector2, b: Vector2, h0: float, h1: float,
		textura: String, luz: float, offset: Vector2,
		dinamico: bool, sector: int = -1,
		ancla_abajo: Array = [], ancla_arriba: Array = []) -> Array:
	var largo := a.distance_to(b)
	var u0 := offset.x / VeloConstants.TEXTURE_WORLD_SIZE
	var u1 := u0 + largo / VeloConstants.TEXTURE_WORLD_SIZE
	var v0 := (h0 + offset.y) / VeloConstants.TEXTURE_WORLD_SIZE
	var v1 := (h1 + offset.y) / VeloConstants.TEXTURE_WORLD_SIZE
	var esquinas := [
		[Vector3(a.x, h0, -a.y), Vector2(u0, v0), ancla_abajo],
		[Vector3(b.x, h0, -b.y), Vector2(u1, v0), ancla_abajo],
		[Vector3(b.x, h1, -b.y), Vector2(u1, v1), ancla_arriba],
		[Vector3(a.x, h1, -a.y), Vector2(u0, v1), ancla_arriba],
	]
	var tris: Array = []
	for idx in [[0, 1, 2], [0, 2, 3]]:
		var verts: Array = []
		for i in idx:
			var ancla: Array = esquinas[i][2]
			verts.append({"pos": esquinas[i][0], "uv": esquinas[i][1],
				"luz": luz,
				"ancla_sector": ancla[0] if not ancla.is_empty() else -1,
				"ancla_tipo": ancla[1] if not ancla.is_empty() else ""})
		tris.append({"textura": textura, "verts": verts,
			"dinamico": dinamico, "sector": sector, "parte": "pared"})
	return tris


static func _es_dinamico(nivel: Dictionary, moviles: Dictionary,
		sector_idx: int) -> bool:
	var s: Dictionary = nivel["sectores"][sector_idx]
	return moviles.has(sector_idx) \
		or s["especial"] in ["luz_parpadeante", "luz_pulsante"]


static func _generar_mallas(nivel: Dictionary, poligonos: Array) -> Array:
	var moviles := sectores_moviles(nivel)
	var tris: Array = []
	for i in nivel["sectores"].size():
		var sector: Dictionary = nivel["sectores"][i]
		var bucles: Array = poligonos[i]
		var res := VeloGeometry.triangular(bucles[0], bucles.slice(1))
		if res.has("error"):
			continue
		var luz := float(sector["luz"]) / 255.0
		var dinamico := _es_dinamico(nivel, moviles, i)
		for t in res["tris"]:
			var tri: Array = [res["puntos"][t.x], res["puntos"][t.y],
				res["puntos"][t.z]]
			tris.append(_tri3d(tri, sector["suelo"],
				sector["tex_suelo"], luz, dinamico, i, "suelo", "suelo"))
			var inv: Array = [tri[2], tri[1], tri[0]]
			tris.append(_tri3d(inv, sector["techo"],
				sector["tex_techo"], luz, dinamico, i, "techo", "techo"))
	for li in nivel["linedefs"].size():
		var ld: Dictionary = nivel["linedefs"][li]
		var v1: Vector2 = nivel["vertices"][ld["v1"]]
		var v2: Vector2 = nivel["vertices"][ld["v2"]]
		for par in [["lado_izquierdo", false], ["lado_derecho", true]]:
			var sd_idx: int = ld[par[0]]
			if sd_idx < 0:
				continue
			var sd: Dictionary = nivel["sidedefs"][sd_idx]
			var si: int = sd["sector"]
			var sector: Dictionary = nivel["sectores"][si]
			var a: Vector2 = v2 if par[1] else v1
			var b: Vector2 = v1 if par[1] else v2
			var luz := float(sector["luz"]) / 255.0
			var otra_clave := "lado_derecho" \
				if par[0] == "lado_izquierdo" else "lado_izquierdo"
			var otro_idx: int = ld[otra_clave]
			if otro_idx < 0:
				var tex: String = sd["tex_media"] \
					if sd["tex_media"] != "" else "muro_oscuro"
				tris.append_array(_quad_pared(a, b, sector["suelo"],
					sector["techo"], tex, luz, sd["offset"],
					_es_dinamico(nivel, moviles, si), si,
					[si, "suelo"], [si, "techo"]))
			else:
				var oi: int = nivel["sidedefs"][otro_idx]["sector"]
				var otro: Dictionary = nivel["sectores"][oi]
				var dinamico := _es_dinamico(nivel, moviles, si) \
					or _es_dinamico(nivel, moviles, oi)
				# pared inferior: también si el otro puede subir
				# (ascensor), aunque nazca degenerada; el ancla estira
				if otro["suelo_max"] > sector["suelo_min"]:
					var tex: String = sd["tex_inferior"] \
						if sd["tex_inferior"] != "" else "muro_oscuro"
					tris.append_array(_quad_pared(a, b, sector["suelo"],
						otro["suelo"], tex, luz, sd["offset"], dinamico,
						si, [si, "suelo"], [oi, "suelo"]))
				if otro["techo_min"] < sector["techo"]:
					var tex: String = sd["tex_superior"] \
						if sd["tex_superior"] != "" else "muro_oscuro"
					# La cara visible de una puerta cerrada es
					# este quad: usa la textura de puerta del
					# lado del sector puerta, no la del muro
					# (la puerta se confundía con la pared).
					if otro["especial"] == "puerta":
						var tex_puerta: String = nivel["sidedefs"][
							otro_idx]["tex_superior"]
						if tex_puerta.begins_with("puerta") \
								or tex_puerta.begins_with("runas"):
							tex = tex_puerta
					tris.append_array(_quad_pared(a, b, otro["techo"],
						sector["techo"], tex, luz, sd["offset"],
						dinamico, si, [oi, "techo"], [si, "techo"]))
				# Textura media solo donde la línea se ve pero no
				# se cruza (bloquea_paso) o es pared secreta. En
				# aberturas y puertas tapaba el paso visualmente
				# (spawn mirando a una pared que no existía).
				var banderas: Array = ld["banderas"]
				if sd["tex_media"] != "" and ("bloquea_paso" in banderas
						or "secreta" in banderas):
					var suelo: float = maxf(sector["suelo"], otro["suelo"])
					var techo: float = minf(sector["techo"], otro["techo"])
					if techo > suelo:
						var bajo := si \
							if sector["suelo"] >= otro["suelo"] else oi
						var alto := si \
							if sector["techo"] <= otro["techo"] else oi
						var secreta := "secreta" in banderas
						var quad := _quad_pared(a, b, suelo, techo,
							sd["tex_media"], luz, sd["offset"],
							dinamico or secreta,
							si, [bajo, "suelo"], [alto, "techo"])
						for tri in quad:
							tri["linedef"] = li
							if secreta:
								tri["parte"] = "media_secreta"
						tris.append_array(quad)
	return tris


static func _generar_navegacion(nivel: Dictionary,
		poligonos: Array) -> Dictionary:
	var min_x := INF
	var min_y := INF
	var max_x := -INF
	var max_y := -INF
	for v in nivel["vertices"]:
		min_x = minf(min_x, v.x)
		min_y = minf(min_y, v.y)
		max_x = maxf(max_x, v.x)
		max_y = maxf(max_y, v.y)
	var origen := Vector2(floorf(min_x), floorf(min_y))
	var ancho := int(ceilf((max_x - origen.x) / VeloConstants.NAV_CELL))
	var alto := int(ceilf((max_y - origen.y) / VeloConstants.NAV_CELL))
	var filas: Array = []
	for fila in alto:
		var linea := ""
		for col in ancho:
			var p := origen + Vector2(col + 0.5, fila + 0.5) \
				* VeloConstants.NAV_CELL
			var sec := sector_en_punto(poligonos, p)
			var ok: bool = sec >= 0 and nivel["sectores"][sec]["techo"] \
					- nivel["sectores"][sec]["suelo"] \
					>= VeloConstants.PLAYER_HEIGHT
			if ok:
				for ld in nivel["linedefs"]:
					if not ld["banderas"].has("solida") \
							and not ld["banderas"].has("bloquea_paso"):
						continue
					if VeloGeometry.distancia_punto_segmento(p,
							nivel["vertices"][ld["v1"]],
							nivel["vertices"][ld["v2"]]) < 0.3:
						ok = false
						break
			linea += "." if ok else "#"
		filas.append(linea)
	return {"origen": origen, "celda": VeloConstants.NAV_CELL,
		"filas": filas}


static func _generar_visibilidad(ady: Array) -> Array:
	var pares := {}
	for s in ady.size():
		for par in ady[s]:
			pares[Vector2i(mini(s, par[0]), maxi(s, par[0]))] = true
			for par2 in ady[par[0]]:
				if par2[0] != s:
					pares[Vector2i(mini(s, par2[0]),
						maxi(s, par2[0]))] = true
	var lista: Array = pares.keys()
	lista.sort()
	return lista
