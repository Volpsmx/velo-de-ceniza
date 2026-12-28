class_name VeloGeometry
extends RefCounted
## Geometría pura 2D del plano del mapa (x este, y norte, metros).
## Espejo: tests/reference/velo_reference.py. Sin nodos.


static func area_firmada(poli: Array) -> float:
	var s := 0.0
	for i in poli.size():
		var a: Vector2 = poli[i]
		var b: Vector2 = poli[(i + 1) % poli.size()]
		s += a.x * b.y - b.x * a.y
	return s / 2.0


static func distancia_punto_segmento(p: Vector2, a: Vector2, b: Vector2) -> float:
	var d := b - a
	var l2 := d.length_squared()
	if l2 == 0.0:
		return p.distance_to(a)
	var t := clampf((p - a).dot(d) / l2, 0.0, 1.0)
	return p.distance_to(a + d * t)


static func punto_mas_cercano_segmento(p: Vector2, a: Vector2, b: Vector2) -> Vector2:
	var d := b - a
	var l2 := d.length_squared()
	if l2 == 0.0:
		return a
	var t := clampf((p - a).dot(d) / l2, 0.0, 1.0)
	return a + d * t


static func punto_en_poligono(p: Vector2, poli: Array) -> bool:
	var dentro := false
	for i in poli.size():
		var a: Vector2 = poli[i]
		var b: Vector2 = poli[(i + 1) % poli.size()]
		if distancia_punto_segmento(p, a, b) < 1e-9:
			return true
		if (a.y > p.y) != (b.y > p.y):
			var xin := a.x + (p.y - a.y) * (b.x - a.x) / (b.y - a.y)
			if xin > p.x:
				dentro = not dentro
	return dentro


static func segmentos_se_cruzan(a: Vector2, b: Vector2, c: Vector2, d: Vector2) -> bool:
	var d1 := (d - c).cross(a - c)
	var d2 := (d - c).cross(b - c)
	var d3 := (b - a).cross(c - a)
	var d4 := (b - a).cross(d - a)
	return ((d1 > 0.0) != (d2 > 0.0)) and ((d3 > 0.0) != (d4 > 0.0))


static func _en_triangulo(p: Vector2, a: Vector2, b: Vector2, c: Vector2) -> bool:
	var d1 := (b - a).cross(p - a)
	var d2 := (c - b).cross(p - b)
	var d3 := (a - c).cross(p - c)
	var neg := d1 < -1e-12 or d2 < -1e-12 or d3 < -1e-12
	var pos := d1 > 1e-12 or d2 > 1e-12 or d3 > 1e-12
	return not (neg and pos)


## Ear clipping con huecos por puente. exterior CCW, huecos CW.
## Devuelve {"puntos": Array[Vector2], "tris": Array[Vector3i]} o
## {"error": "triangulacion_fallida"}.
static func triangular(exterior: Array, huecos: Array = []) -> Dictionary:
	var puntos: Array = exterior.duplicate()
	var poli: Array = []
	for i in exterior.size():
		poli.append(i)
	for hueco in huecos:
		var base := puntos.size()
		var idx_hueco: Array = []
		for k in hueco.size():
			puntos.append(hueco[k])
			idx_hueco.append(base + k)
		var hi: int = idx_hueco[0]
		for i in idx_hueco:
			if puntos[i].x > puntos[hi].x:
				hi = i
		var mejor := -1
		var mejor_d := INF
		for pi in poli:
			var a: Vector2 = puntos[hi]
			var b: Vector2 = puntos[pi]
			if a == b:
				continue
			var cruza := false
			for k in poli.size():
				var c: Vector2 = puntos[poli[k]]
				var d: Vector2 = puntos[poli[(k + 1) % poli.size()]]
				if c == a or c == b or d == a or d == b:
					continue
				if segmentos_se_cruzan(a, b, c, d):
					cruza = true
					break
			if cruza:
				continue
			var medio := (a + b) / 2.0
			var poli_puntos: Array = []
			for i in poli:
				poli_puntos.append(puntos[i])
			if not punto_en_poligono(medio, poli_puntos):
				continue
			var dist := a.distance_to(b)
			if dist < mejor_d:
				mejor = pi
				mejor_d = dist
		if mejor < 0:
			return {"error": "triangulacion_fallida"}
		var pos := poli.find(mejor)
		var orden: Array = []
		var inicio := idx_hueco.find(hi)
		for k in idx_hueco.size():
			orden.append(idx_hueco[(inicio + k) % idx_hueco.size()])
		var nuevo: Array = []
		for k in pos + 1:
			nuevo.append(poli[k])
		nuevo.append_array(orden)
		nuevo.append(hi)
		nuevo.append(mejor)
		for k in range(pos + 1, poli.size()):
			nuevo.append(poli[k])
		poli = nuevo
	var tris: Array = []
	var trabajo: Array = poli.duplicate()
	var guardia := 0
	while trabajo.size() > 3:
		guardia += 1
		if guardia > 10000:
			return {"error": "triangulacion_fallida"}
		var cortada := false
		for i in trabajo.size():
			var ia: int = trabajo[i - 1]
			var ib: int = trabajo[i]
			var ic: int = trabajo[(i + 1) % trabajo.size()]
			var a: Vector2 = puntos[ia]
			var b: Vector2 = puntos[ib]
			var c: Vector2 = puntos[ic]
			if (b - a).cross(c - a) <= 1e-12:
				continue
			var ok := true
			for j in trabajo:
				if j == ia or j == ib or j == ic:
					continue
				if puntos[j] == a or puntos[j] == b or puntos[j] == c:
					continue
				if _en_triangulo(puntos[j], a, b, c):
					ok = false
					break
			if not ok:
				continue
			tris.append(Vector3i(ia, ib, ic))
			trabajo.remove_at(i)
			cortada = true
			break
		if not cortada:
			return {"error": "triangulacion_fallida"}
	tris.append(Vector3i(trabajo[0], trabajo[1], trabajo[2]))
	return {"puntos": puntos, "tris": tris}
