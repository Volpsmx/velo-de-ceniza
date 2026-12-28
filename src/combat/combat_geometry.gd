class_name CombatGeometry
extends RefCounted
## Geometría de combate pura: rayos contra linedefs, línea de vista,
## propagación de sonido por sectores, ruta A* sobre la rejilla del
## compilador y fórmulas de daño. Espejo: velo_combate.py.


static func _cruce_rayo_segmento(origen: Vector2, direccion: Vector2,
		a: Vector2, b: Vector2) -> float:
	var e := b - a
	var den := direccion.x * e.y - direccion.y * e.x
	if absf(den) < 1e-12:
		return -1.0
	var d := a - origen
	var t := (d.x * e.y - d.y * e.x) / den
	var u := (d.x * direccion.y - d.y * direccion.x) / den
	if t >= 0.0 and u >= 0.0 and u <= 1.0:
		return t
	return -1.0


static func apertura(mundo: WorldModel, ld: Dictionary,
		indice: int = -1) -> Vector2:
	return mundo.apertura(ld, indice)


## Distancia horizontal a la primera pared que corta el rayo, o -1.
## Una linedef dos_lados solo bloquea fuera de su abertura.
static func distancia_pared(mundo: WorldModel, origen: Vector2,
		direccion: Vector2, z_origen: float, pendiente_z: float,
		alcance: float) -> float:
	var mejor := -1.0
	var fin := origen + direccion * alcance
	var caja_rayo := Rect2(
		Vector2(minf(origen.x, fin.x), minf(origen.y, fin.y)),
		Vector2(absf(fin.x - origen.x), absf(fin.y - origen.y)))
	for li in mundo.nivel["linedefs"].size():
		var caja: Rect2 = mundo._linedef_cajas[li]
		if caja.position.x + caja.size.x < caja_rayo.position.x \
				or caja.position.x > caja_rayo.position.x \
					+ caja_rayo.size.x \
				or caja.position.y + caja.size.y < caja_rayo.position.y \
				or caja.position.y > caja_rayo.position.y \
					+ caja_rayo.size.y:
			continue
		var ld: Dictionary = mundo.nivel["linedefs"][li]
		var a: Vector2 = mundo.nivel["vertices"][ld["v1"]]
		var b: Vector2 = mundo.nivel["vertices"][ld["v2"]]
		var t := _cruce_rayo_segmento(origen, direccion, a, b)
		if t < 1e-4 or t > alcance:
			continue
		if ld["banderas"].has("dos_lados") \
				and not ld["banderas"].has("solida") \
				and not ld["banderas"].has("bloquea_paso") \
				and not ld["banderas"].has("bloquea_proyectiles"):
			var ap := apertura(mundo, ld, li)
			var z := z_origen + pendiente_z * t
			if z >= ap.x - 1e-9 and z <= ap.y + 1e-9:
				continue
		if mejor < 0.0 or t < mejor:
			mejor = t
	return mejor


static func hay_linea_vista(mundo: WorldModel, desde: Vector2,
		z_desde: float, hasta: Vector2, z_hasta: float) -> bool:
	var delta := hasta - desde
	var dist := delta.length()
	if dist < 1e-9:
		return true
	var direccion := delta / dist
	var pendiente := (z_hasta - z_desde) / dist
	return distancia_pared(mundo, desde, direccion, z_desde,
		pendiente, dist - 1e-6) < 0.0


## Propagación de sonido por sectores conectados (técnica Doom):
## Dijkstra sobre sectores; puerta cerrada o pared sellada no deja
## pasar. Devuelve {sector: [coste, punto_de_entrada]}.
static func sectores_alcanzados_por_sonido(mundo: WorldModel,
		origen: Vector2, radio: float) -> Dictionary:
	if radio <= 0.0:
		return {}
	var sector_origen := mundo.sector_en(origen)
	if sector_origen < 0:
		return {}
	var ady: Dictionary = {}
	for li in mundo.nivel["linedefs"].size():
		var ld: Dictionary = mundo.nivel["linedefs"][li]
		if not ld["banderas"].has("dos_lados") \
				or ld["banderas"].has("bloquea_paso"):
			continue
		var ap := apertura(mundo, ld, li)
		if ap.y - ap.x < VeloConstants.PLAYER_HEIGHT:
			continue
		var sa: int = mundo.nivel["sidedefs"][ld["lado_izquierdo"]]["sector"]
		var sb: int = mundo.nivel["sidedefs"][ld["lado_derecho"]]["sector"]
		var a: Vector2 = mundo.nivel["vertices"][ld["v1"]]
		var b: Vector2 = mundo.nivel["vertices"][ld["v2"]]
		var medio := (a + b) / 2.0
		if not ady.has(sa):
			ady[sa] = []
		if not ady.has(sb):
			ady[sb] = []
		ady[sa].append([sb, medio])
		ady[sb].append([sa, medio])
	var coste: Dictionary = {sector_origen: 0.0}
	var punto: Dictionary = {sector_origen: origen}
	var cola: Array = [[0.0, sector_origen]]
	while not cola.is_empty():
		var mejor_i := 0
		for i in cola.size():
			if cola[i][0] < cola[mejor_i][0]:
				mejor_i = i
		var actual: Array = cola[mejor_i]
		cola.remove_at(mejor_i)
		var c: float = actual[0]
		var s: int = actual[1]
		if c > coste.get(s, 1e18):
			continue
		for par in ady.get(s, []):
			var medio: Vector2 = par[1]
			var nuevo: float = c + medio.distance_to(punto[s])
			if nuevo <= radio and nuevo < coste.get(par[0], 1e18):
				coste[par[0]] = nuevo
				punto[par[0]] = medio
				cola.append([nuevo, par[0]])
	var resultado: Dictionary = {}
	for s in coste:
		resultado[s] = [coste[s], punto[s]]
	return resultado


## A* sobre la rejilla del compilador. Lista de puntos o [].
static func buscar_ruta(navegacion: Dictionary, desde: Vector2,
		hasta: Vector2) -> Array:
	var filas: Array = navegacion["filas"]
	var origen: Vector2 = navegacion["origen"]
	var celda: float = navegacion["celda"]
	var alto := filas.size()
	var ancho := 0
	if alto > 0:
		ancho = filas[0].length()

	var libre := func(c: Vector2i) -> bool:
		return c.x >= 0 and c.x < ancho and c.y >= 0 and c.y < alto \
			and filas[c.y][c.x] == "."

	var a_celda := func(p: Vector2) -> Vector2i:
		return Vector2i(int(floorf((p.x - origen.x) / celda)),
			int(floorf((p.y - origen.y) / celda)))

	var cercana := func(c: Vector2i) -> Vector2i:
		if libre.call(c):
			return c
		for r in range(1, 7):
			for dy in range(-r, r + 1):
				for dx in range(-r, r + 1):
					var cand := Vector2i(c.x + dx, c.y + dy)
					if libre.call(cand):
						return cand
		return Vector2i(-1, -1)

	var inicio: Vector2i = cercana.call(a_celda.call(desde))
	var meta: Vector2i = cercana.call(a_celda.call(hasta))
	if inicio.x < 0 or meta.x < 0:
		return []
	if inicio == meta:
		return [hasta]
	var abierto: Array = [[0.0, inicio]]
	var coste: Dictionary = {inicio: 0.0}
	var padre: Dictionary = {inicio: Vector2i(-1, -1)}
	var pasos := [
		[1, 0, 1.0], [-1, 0, 1.0], [0, 1, 1.0], [0, -1, 1.0],
		[1, 1, 1.41421356], [1, -1, 1.41421356],
		[-1, 1, 1.41421356], [-1, -1, 1.41421356],
	]
	while not abierto.is_empty():
		var mejor_i := 0
		for i in abierto.size():
			if abierto[i][0] < abierto[mejor_i][0]:
				mejor_i = i
		var actual: Vector2i = abierto[mejor_i][1]
		abierto.remove_at(mejor_i)
		if actual == meta:
			break
		for paso in pasos:
			var vecino := Vector2i(actual.x + paso[0], actual.y + paso[1])
			if not libre.call(vecino):
				continue
			if paso[0] != 0 and paso[1] != 0:
				if not libre.call(Vector2i(actual.x + paso[0], actual.y)) \
						or not libre.call(
							Vector2i(actual.x, actual.y + paso[1])):
					continue
			var nuevo: float = coste[actual] + paso[2]
			if nuevo < coste.get(vecino, 1e18):
				coste[vecino] = nuevo
				padre[vecino] = actual
				var h := Vector2(meta - vecino).length()
				abierto.append([nuevo + h, vecino])
	if not padre.has(meta):
		return []
	var celdas: Array = []
	var c := meta
	while c.x >= 0:
		celdas.append(c)
		c = padre[c]
	celdas.reverse()
	var puntos: Array = []
	for k in range(1, celdas.size()):
		var cel: Vector2i = celdas[k]
		puntos.append(origen + Vector2(cel.x + 0.5, cel.y + 0.5) * celda)
	puntos.append(hasta)
	return puntos


## Armadura de cuero absorbe 1/3, de placas 1/2 (diseño §3).
## Devuelve [vida, armadura] nuevos, nunca negativos.
static func aplicar_dano_jugador(vida: float, armadura: float,
		tipo_armadura: String, dano: float) -> Array:
	if dano <= 0.0 or vida <= 0.0:
		return [vida, armadura]
	var fraccion := 0.0
	if tipo_armadura == "cuero":
		fraccion = 1.0 / 3.0
	elif tipo_armadura == "placas":
		fraccion = 0.5
	var absorbido := minf(armadura, dano * fraccion)
	return [maxf(0.0, vida - (dano - absorbido)), armadura - absorbido]


## Caída lineal hasta el 50 % en el borde del área.
static func dano_area(dano_base: float, distancia: float,
		radio_area: float) -> float:
	if distancia >= radio_area:
		return 0.0
	return dano_base * (1.0 - 0.5 * distancia / radio_area)
