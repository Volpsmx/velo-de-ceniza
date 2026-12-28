class_name WorldModel
extends RefCounted
## Mundo compilado + estado dinámico (puertas, sectores móviles,
## paredes secretas, luz dinámica, sectores visitados para el
## automapa). Consultas y colisión círculo contra linedefs.
## Los eventos de especiales se acumulan en eventos_pendientes y los
## recoge la simulación de combate. Lógica pura sin nodos;
## espejo: Mundo en velo_reference.py.

var compilado: Dictionary
var nivel: Dictionary
var puertas: Dictionary = {}  # sector_idx -> DoorSim
var moviles: Dictionary = {}  # sector_idx -> SectorMovil
var paredes_secretas: Dictionary = {}  # linedef_idx -> apertura 0..1
var visitados: Dictionary = {}  # sector_idx -> true
var eventos_pendientes: Array = []
var tick_count: int = 0
var sigilos_jugador: Array = []
var _linedef_cajas: Array = []


func _init(compilado_in: Dictionary) -> void:
	compilado = compilado_in
	nivel = compilado["nivel"]
	var moviles_comp: Dictionary = compilado.get("moviles", {})
	for i in moviles_comp:
		var s: Dictionary = nivel["sectores"][i]
		if moviles_comp[i] == "puerta":
			puertas[i] = DoorSim.new(i, s["suelo"], s["techo"])
		else:
			moviles[i] = SectorMovil.new(i, moviles_comp[i], s)
	if moviles_comp.is_empty():
		for i in nivel["sectores"].size():
			var s: Dictionary = nivel["sectores"][i]
			if s["especial"] == "puerta":
				puertas[i] = DoorSim.new(i, s["suelo"], s["techo"])
	for li in nivel["linedefs"].size():
		if nivel["linedefs"][li]["especial"] == "pared_secreta":
			paredes_secretas[li] = 0.0
	for ld in nivel["linedefs"]:
		var a: Vector2 = nivel["vertices"][ld["v1"]]
		var b: Vector2 = nivel["vertices"][ld["v2"]]
		_linedef_cajas.append(Rect2(
			Vector2(minf(a.x, b.x), minf(a.y, b.y)),
			Vector2(absf(b.x - a.x), absf(b.y - a.y))))


func _evento(tipo: String, datos: Dictionary = {}) -> void:
	var e: Dictionary = {"tipo": tipo}
	for clave in datos:
		e[clave] = datos[clave]
	eventos_pendientes.append(e)


func sector_en(p: Vector2) -> int:
	return LevelCompiler.sector_en_punto(compilado["poligonos"], p)


func suelo_en(sector_idx: int) -> float:
	if moviles.has(sector_idx):
		return moviles[sector_idx].suelo
	return nivel["sectores"][sector_idx]["suelo"]


func techo_en(sector_idx: int) -> float:
	if puertas.has(sector_idx):
		return puertas[sector_idx].techo
	if moviles.has(sector_idx):
		return moviles[sector_idx].techo
	return nivel["sectores"][sector_idx]["techo"]


## Luz actual 0..1 del sector, con parpadeo/pulso determinista por
## tick (técnica Doom: luz por sector, coste cero).
func luz_en(sector_idx: int) -> float:
	var s: Dictionary = nivel["sectores"][sector_idx]
	var base := float(s["luz"]) / 255.0
	if s["especial"] == "luz_parpadeante":
		var bloque := tick_count / 6
		var h := (sector_idx * 2654435761 + bloque * 40503) & 0xFFFFFFFF
		h ^= h >> 13
		return base * 0.25 if h % 4 == 0 else base
	if s["especial"] == "luz_pulsante":
		var fase := float(tick_count % 144) / 144.0
		return base * (0.45 + 0.55 * (0.5 - 0.5 * cos(fase * TAU)))
	return base


## (suelo, techo) de la abertura de una linedef dos_lados, con
## puerta/pared secreta en su estado actual.
func apertura(ld: Dictionary, indice: int = -1) -> Vector2:
	var sa: int = nivel["sidedefs"][ld["lado_izquierdo"]]["sector"]
	var sb: int = nivel["sidedefs"][ld["lado_derecho"]]["sector"]
	var suelo_ap: float = maxf(suelo_en(sa), suelo_en(sb))
	var techo_ap: float = minf(techo_en(sa), techo_en(sb))
	if indice >= 0 and paredes_secretas.has(indice):
		var apertura_p: float = paredes_secretas[indice]
		techo_ap = suelo_ap + apertura_p * (techo_ap - suelo_ap)
	return Vector2(suelo_ap, techo_ap)


func _bloquea(ld: Dictionary, z: float, en_suelo: bool,
		indice: int = -1) -> bool:
	if ld["banderas"].has("solida") or ld["banderas"].has("bloquea_paso"):
		return true
	if not ld["banderas"].has("dos_lados"):
		return true
	var ap := apertura(ld, indice)
	if ap.y - ap.x < VeloConstants.PLAYER_HEIGHT:
		return true
	if ap.x - z > VeloConstants.STEP_HEIGHT:
		return true
	if z + VeloConstants.PLAYER_HEIGHT > ap.y + 1e-9 and en_suelo:
		return true
	return false


## Mueve un círculo en el plano deslizando contra linedefs bloqueantes.
## Subpasos de <= radio/2: sin ellos un delta grande (la separación
## entre enemigos/jugador) cruzaba la línea central de una pared y el
## empuje de salida dejaba la entidad al otro lado, fuera de todo
## sector (fuzz Fase 6, e1m3 semilla 22261231).
func mover_circulo(pos: Vector2, delta: Vector2, radio: float,
		z: float, en_suelo: bool) -> Vector2:
	var pasos := maxi(1, mini(32, int(ceil(
		delta.length() / maxf(0.01, radio * 0.5)))))
	var actual := pos
	for _paso in pasos:
		actual = _mover_circulo_paso(actual, delta / float(pasos),
			radio, z, en_suelo)
	return actual


func _mover_circulo_paso(pos: Vector2, delta: Vector2, radio: float,
		z: float, en_suelo: bool) -> Vector2:
	var x := pos.x + delta.x
	var y := pos.y + delta.y
	for _i in 3:
		var empujado := false
		for li in nivel["linedefs"].size():
			var caja: Rect2 = _linedef_cajas[li]
			if x < caja.position.x - radio \
					or x > caja.position.x + caja.size.x + radio \
					or y < caja.position.y - radio \
					or y > caja.position.y + caja.size.y + radio:
				continue
			var ld: Dictionary = nivel["linedefs"][li]
			if not _bloquea(ld, z, en_suelo, li):
				continue
			var a: Vector2 = nivel["vertices"][ld["v1"]]
			var b: Vector2 = nivel["vertices"][ld["v2"]]
			var cercano := VeloGeometry.punto_mas_cercano_segmento(
				Vector2(x, y), a, b)
			var dx := x - cercano.x
			var dy := y - cercano.y
			var dist := sqrt(dx * dx + dy * dy)
			if dist < radio:
				if dist < 1e-9:
					var e := b - a
					var largo := e.length()
					if largo == 0.0:
						largo = 1.0
					dx = -e.y / largo
					dy = e.x / largo
					x += dx * radio
					y += dy * radio
				else:
					x = cercano.x + dx / dist * radio
					y = cercano.y + dy / dist * radio
				empujado = true
		if not empujado:
			break
	return Vector2(x, y)


# --------------------------------------------------------- especiales
## Avanza puertas, móviles y paredes secretas un tick y marca el
## sector del jugador como visitado (automapa).
func tick_especiales(sector_jugador: int) -> void:
	tick_count += 1
	if sector_jugador >= 0:
		visitados[sector_jugador] = true
	for puerta in puertas.values():
		puerta.tick(sector_jugador == puerta.sector)
	for movil in moviles.values():
		if movil.tick():
			_evento("movil_llega", {"sector": movil.sector,
				"movil": movil.tipo})
	for li in paredes_secretas.keys():
		var apertura_p: float = paredes_secretas[li]
		if apertura_p > 0.0 and apertura_p < 1.0:
			paredes_secretas[li] = minf(1.0,
				apertura_p + VeloConstants.DT * 0.5)


## Interruptor/ascensor: alterna puertas y móviles con el tag.
## Devuelve cuántos se activaron.
func activar_tag(tag: int, origen: String) -> int:
	var activados := 0
	for i in puertas:
		if nivel["sectores"][i]["tag"] == tag and puertas[i].usar():
			puertas[i].permanente = true
			activados += 1
	for i in moviles:
		if nivel["sectores"][i]["tag"] == tag and moviles[i].alternar():
			activados += 1
			_evento("movil_inicio", {"sector": i,
				"movil": moviles[i].tipo, "origen": origen})
	return activados


## Usar (E) en una posición: especial de linedef más cercano dentro
## de USE_RANGE. Genera eventos; true si algo respondió (incluido el
## aviso de sigilo que falta).
func usar_en(pos: Vector2) -> bool:
	var mejor := -1
	var mejor_dist := VeloConstants.USE_RANGE
	for li in nivel["linedefs"].size():
		var ld: Dictionary = nivel["linedefs"][li]
		if ld["especial"] in ["", "teletransporte", "techo_trampa",
				"plataforma"]:
			continue
		var a: Vector2 = nivel["vertices"][ld["v1"]]
		var b: Vector2 = nivel["vertices"][ld["v2"]]
		var d := VeloGeometry.distancia_punto_segmento(pos, a, b)
		if d <= mejor_dist:
			mejor = li
			mejor_dist = d
	if mejor < 0:
		return false
	var ld: Dictionary = nivel["linedefs"][mejor]
	var esp: String = ld["especial"]
	if esp in ["puerta", "puerta_cierre", "puerta_sigilo"]:
		if esp == "puerta_sigilo":
			var nombre: String = VeloConstants.SIGILOS[ld["tag"] - 1] \
				if ld["tag"] >= 1 and ld["tag"] <= 3 else ""
			if not sigilos_jugador.has(nombre):
				_evento("sigilo_falta", {"sigilo": nombre})
				return true
		for clave in ["lado_derecho", "lado_izquierdo"]:
			if ld[clave] >= 0:
				var s: int = nivel["sidedefs"][ld[clave]]["sector"]
				if puertas.has(s):
					if puertas[s].usar(esp == "puerta_cierre"):
						_evento("puerta_abre", {"sector": s,
							"especial": esp})
					return true
		return false
	if esp == "pared_secreta":
		if paredes_secretas.get(mejor, 1.0) <= 0.0:
			paredes_secretas[mejor] = VeloConstants.DT * 0.5
			_evento("pared_secreta_abre", {"linedef": mejor})
		return true
	if esp in ["ascensor", "interruptor"]:
		var activados := activar_tag(ld["tag"], esp)
		if esp == "interruptor":
			_evento("interruptor", {"tag": ld["tag"],
				"activados": activados})
		return activados > 0
	if esp in ["salida", "salida_secreta"]:
		_evento("salida", {"secreta": esp == "salida_secreta"})
		return true
	return false


## Especiales de cruce (teletransporte, techo trampa) cuyo segmento
## cruzó el jugador este tick. Devuelve [pos, angulo_grados] del
## destino de teletransporte o [] si no hubo.
func comprobar_cruces(pos_prev: Vector2, pos_nueva: Vector2) -> Array:
	var destino: Array = []
	for li in nivel["linedefs"].size():
		var ld: Dictionary = nivel["linedefs"][li]
		if ld["especial"] not in ["teletransporte", "techo_trampa"]:
			continue
		var a: Vector2 = nivel["vertices"][ld["v1"]]
		var b: Vector2 = nivel["vertices"][ld["v2"]]
		if not VeloGeometry.segmentos_se_cruzan(pos_prev, pos_nueva, a, b):
			continue
		if ld["especial"] == "techo_trampa":
			# solo al entrar en el sector trampa, no al salir
			var sector_nuevo := sector_en(pos_nueva)
			for i in moviles:
				if nivel["sectores"][i]["tag"] == ld["tag"] \
						and sector_nuevo == i \
						and moviles[i].activar_trampa():
					_evento("trampa_activada", {"sector": i})
		else:
			for ci in nivel["cosas"].size():
				var cosa: Dictionary = nivel["cosas"][ci]
				var s: int = compilado["sector_cosa"][ci]
				if cosa["tipo"] == "destino_teletransporte" \
						and nivel["sectores"][s]["tag"] == ld["tag"]:
					destino = [cosa["pos"], cosa["angulo"]]
					_evento("teletransporte", {"pos": cosa["pos"],
						"angulo": cosa["angulo"]})
	return destino


## Líneas visibles del automapa-pergamino: solo linedefs con algún
## sector adyacente visitado; las secretas sin abrir se dibujan como
## pared normal; no_visible_automapa nunca sale.
## tipo: pared|puerta|sigilo_brasa|sigilo_velo|sigilo_ceniza|salida|
## salida_secreta.
func lineas_automapa() -> Array:
	var lineas: Array = []
	for li in nivel["linedefs"].size():
		var ld: Dictionary = nivel["linedefs"][li]
		if ld["banderas"].has("no_visible_automapa"):
			continue
		var adyacentes: Array = []
		for clave in ["lado_derecho", "lado_izquierdo"]:
			if ld[clave] >= 0:
				adyacentes.append(
					nivel["sidedefs"][ld[clave]]["sector"])
		var alguno_visitado := false
		var todos_visitados := true
		for s in adyacentes:
			if visitados.has(s):
				alguno_visitado = true
			else:
				todos_visitados = false
		if not alguno_visitado:
			continue
		var esp: String = ld["especial"]
		var tipo := "pared"
		if esp == "pared_secreta" \
				and paredes_secretas.get(li, 0.0) <= 0.0 \
				and not todos_visitados:
			tipo = "pared"
		elif esp == "puerta_sigilo" and ld["tag"] >= 1 and ld["tag"] <= 3:
			tipo = "sigilo_" + VeloConstants.SIGILOS[ld["tag"] - 1]
		elif esp in ["puerta", "puerta_cierre", "pared_secreta"]:
			tipo = "puerta"
		elif esp in ["salida", "salida_secreta"]:
			tipo = esp
		lineas.append({
			"a": nivel["vertices"][ld["v1"]],
			"b": nivel["vertices"][ld["v2"]],
			"tipo": tipo, "linedef": li})
	return lineas
