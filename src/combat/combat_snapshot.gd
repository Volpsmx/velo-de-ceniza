class_name CombatSnapshot
extends RefCounted
## Snapshot completo y restaurable de CombatSim en mitad de nivel:
## solo tipos JSON, claves String. Restaurar sobre una sim recién
## construida con el mismo nivel, dificultad y progresión deja el
## estado exacto: guardar + cargar + seguir = no haber guardado.
## Espejo: estado_guardable() y restaurar_estado() en velo_combate.py.

static func _v2a(v: Vector2) -> Variant:
	if is_finite(v.x) and is_finite(v.y):
		return [v.x, v.y]
	return null


static func _a_v2(datos: Variant, defecto: Vector2) -> Vector2:
	if datos is Array and (datos as Array).size() == 2:
		return Vector2(float(datos[0]), float(datos[1]))
	return defecto


static func _claves_int(datos: Variant) -> Dictionary:
	var salida: Dictionary = {}
	if datos is Dictionary:
		for clave in datos:
			salida[int(clave)] = datos[clave]
	return salida


static func capturar(sim: CombatSim) -> Dictionary:
	var enemigos_d: Array = []
	for e in sim.enemigos:
		var ruta_d: Array = []
		for punto in e.ruta:
			ruta_d.append(_v2a(punto))
		var umbrales: Array = []
		for fase in e.umbrales_llamada:
			umbrales.append(int(fase))
		enemigos_d.append({
			"id": e.id, "tipo": e.tipo, "x": e.x, "y": e.y,
			"z": e.z, "sector": e.sector, "yaw": e.yaw,
			"vida": e.vida, "estado": e.estado,
			"temporizador": e.temporizador,
			"enfriamiento": e.enfriamiento, "ruta": ruta_d,
			"ticks_ruta": e.ticks_ruta,
			"ultima_pos_jugador": _v2a(e.ultima_pos_jugador),
			"tiene_ultima_pos": e.tiene_ultima_pos,
			"flash_dano": e.flash_dano,
			"muerto_tick": e.muerto_tick,
			"altura_vuelo": e.altura_vuelo,
			"modo_vuelo": e.modo_vuelo,
			"objetivo_picado": _v2a(e.objetivo_picado),
			"ticks_picado": e.ticks_picado,
			"veces_resucitado": e.veces_resucitado,
			"objetivo_resurreccion": e.objetivo_resurreccion,
			"es_jefe": e.es_jefe, "fase_jefe": e.fase_jefe,
			"umbrales_llamada": umbrales,
			"veneno_ticks": e.veneno_ticks,
			"veneno_dps": e.veneno_dps,
			"veneno_acumulado": e.veneno_acumulado,
			"objetivo_ataque": _v2a(e.objetivo_ataque),
			"direccion_ataque": e.direccion_ataque,
			"ticks_huevo": e.ticks_huevo,
			"huevos_puestos": e.huevos_puestos,
			"escudo_activo": e.escudo_activo,
			"ticks_modo": e.ticks_modo})
	var destructibles_d: Array = []
	for d in sim.destructibles:
		destructibles_d.append({
			"id": d.id, "tipo": d.tipo, "x": d.x, "y": d.y,
			"z": d.z, "sector": d.sector, "vida": d.vida,
			"vida_max": d.vida_max, "radio": d.radio,
			"altura": d.altura, "temporizador": d.temporizador,
			"jefe_id": d.jefe_id, "flash_dano": d.flash_dano})
	var proyectiles_d: Array = []
	for p in sim.proyectiles:
		proyectiles_d.append({
			"x": p.x, "y": p.y, "z": p.z, "dx": p.dx, "dy": p.dy,
			"pendiente_z": p.pendiente_z,
			"velocidad": p.velocidad, "dano": p.dano,
			"radio_area": p.radio_area,
			"del_jugador": p.del_jugador, "tipo": p.tipo,
			"vivo": p.vivo})
	var recogidas_d: Array = []
	for r in sim.recogidas:
		recogidas_d.append({"tipo": r.tipo, "x": r.x, "y": r.y,
			"recogida": r.recogida})
	var puertas_d: Dictionary = {}
	for sector_idx in sim.mundo.puertas:
		var puerta: DoorSim = sim.mundo.puertas[sector_idx]
		puertas_d[str(sector_idx)] = {
			"techo": puerta.techo, "estado": puerta.estado,
			"temporizador": puerta.temporizador,
			"modo_cierre": puerta.modo_cierre,
			"permanente": puerta.permanente}
	var moviles_d: Dictionary = {}
	for sector_idx in sim.mundo.moviles:
		var movil: SectorMovil = sim.mundo.moviles[sector_idx]
		moviles_d[str(sector_idx)] = {
			"suelo": movil.suelo, "techo": movil.techo,
			"estado": movil.estado,
			"destino_suelo": movil.destino_suelo,
			"destino_techo": movil.destino_techo,
			"temporizador": movil.temporizador,
			"direccion": movil.direccion}
	var paredes_d: Dictionary = {}
	for linedef_idx in sim.mundo.paredes_secretas:
		paredes_d[str(linedef_idx)] = \
			sim.mundo.paredes_secretas[linedef_idx]
	var visitados_d: Array = []
	for sector_idx in sim.mundo.visitados:
		visitados_d.append(int(sector_idx))
	var secreto_aviso_d: Dictionary = {}
	for sector_idx in sim._secreto_ultimo_aviso:
		secreto_aviso_d[str(sector_idx)] = \
			int(sim._secreto_ultimo_aviso[sector_idx])
	var secretos_d: Array = []
	for sector_idx in sim.secretos_encontrados:
		secretos_d.append(int(sector_idx))
	return {
		"version_snapshot": 1,
		"tick_count": sim.tick_count, "rng_estado": sim.rng.estado,
		"jugador": {"x": sim.jugador.x, "y": sim.jugador.y, "z": sim.jugador.z,
			"vx": sim.jugador.vx, "vy": sim.jugador.vy, "vz": sim.jugador.vz,
			"yaw": sim.jugador.yaw, "sector": sim.jugador.sector,
			"en_suelo": sim.jugador.en_suelo,
			"ultima_caida": sim.jugador.ultima_caida,
			"tick_count": sim.jugador.tick_count},
		"vida": sim.vida, "armadura": sim.armadura,
		"tipo_armadura": sim.tipo_armadura,
		"municion": sim.municion.duplicate(),
		"armas": sim.armas.duplicate(), "arma_actual": sim.arma_actual,
		"arma_estado": sim.arma_estado,
		"arma_temporizador": sim.arma_temporizador,
		"arma_pendiente": sim.arma_pendiente,
		"cargadores": sim.cargadores.duplicate(),
		"sigilos": sim.sigilos.duplicate(),
		"enemigos": enemigos_d,
		"destructibles": destructibles_d,
		"proyectiles": proyectiles_d,
		"recogidas": recogidas_d,
		"muerto": sim.muerto, "completado": sim.completado,
		"disparos": sim.disparos, "impactos": sim.impactos,
		"eliminados": sim.eliminados,
		"nivel_completado": sim.nivel_completado,
		"salida_secreta": sim.salida_secreta,
		"secretos_encontrados": secretos_d,
		"recogidas_obtenidas": sim.recogidas_obtenidas,
		"dano_recibido": sim.dano_recibido,
		"dano_sector_acumulado": sim._dano_sector_acumulado,
		"aplastado_acumulado": sim._aplastado_acumulado,
		"escudo": sim.escudo,
		"segundo_aliento_disponible": sim.segundo_aliento_disponible,
		"veneno_ticks": sim.veneno_ticks, "veneno_dps": sim.veneno_dps,
		"veneno_acumulado": sim._veneno_acumulado,
		"ticks_sin_dano": sim._ticks_sin_dano,
		"secreto_ultimo_aviso": secreto_aviso_d,
		"jefe_id": sim._jefe.id if sim._jefe != null else -1,
		"jefe_anunciado": sim._jefe_anunciado,
		"siguiente_id": sim._siguiente_id,
		"mundo": {"puertas": puertas_d, "moviles": moviles_d,
			"paredes_secretas": paredes_d,
			"visitados": visitados_d,
			"sigilos_jugador": sim.mundo.sigilos_jugador.duplicate(),
			"tick_count": sim.mundo.tick_count}}


static func restaurar(sim: CombatSim, datos: Dictionary) -> bool:
	if int(datos.get("version_snapshot", 0)) != 1:
		return false
	sim.tick_count = int(datos["tick_count"])
	sim.rng.estado = int(datos["rng_estado"]) & 0xFFFFFFFF
	if sim.rng.estado == 0:
		sim.rng.estado = 0x9E3779B9
	var j: Dictionary = datos["jugador"]
	sim.jugador.x = float(j["x"])
	sim.jugador.y = float(j["y"])
	sim.jugador.z = float(j["z"])
	sim.jugador.vx = float(j["vx"])
	sim.jugador.vy = float(j["vy"])
	sim.jugador.vz = float(j["vz"])
	sim.jugador.yaw = float(j["yaw"])
	sim.jugador.sector = int(j["sector"])
	sim.jugador.en_suelo = bool(j["en_suelo"])
	sim.jugador.ultima_caida = float(j["ultima_caida"])
	sim.jugador.tick_count = int(j["tick_count"])
	sim.jugador._z_max_caida = sim.jugador.z
	sim.vida = float(datos["vida"])
	sim.armadura = float(datos["armadura"])
	sim.tipo_armadura = String(datos["tipo_armadura"])
	sim.municion = (datos["municion"] as Dictionary).duplicate()
	for clave in sim.municion:
		# aceite es continuo (consumo por segundo): no truncar
		sim.municion[clave] = float(sim.municion[clave]) \
			if clave == "aceite" else int(sim.municion[clave])
	sim.armas = (datos["armas"] as Dictionary).duplicate()
	sim.arma_actual = String(datos["arma_actual"])
	sim.arma_estado = String(datos["arma_estado"])
	sim.arma_temporizador = int(datos["arma_temporizador"])
	sim.arma_pendiente = String(datos["arma_pendiente"])
	sim.cargadores = (datos["cargadores"] as Dictionary).duplicate()
	for clave in sim.cargadores:
		sim.cargadores[clave] = int(sim.cargadores[clave])
	sim.sigilos = (datos["sigilos"] as Array).duplicate()
	sim.enemigos = []
	sim._jefe = null
	for ed in datos["enemigos"]:
		var e := CombatSim.Enemigo.new()
		e.id = int(ed["id"])
		e.tipo = String(ed["tipo"])
		e.es_jefe = bool(ed["es_jefe"])
		e.defn = BossCatalog.JEFES[e.tipo] if e.es_jefe \
			else EnemyCatalog.ENEMIGOS[e.tipo]
		e.x = float(ed["x"])
		e.y = float(ed["y"])
		e.z = float(ed["z"])
		e.sector = int(ed["sector"])
		e.yaw = float(ed["yaw"])
		e.vida = float(ed["vida"])
		e.estado = String(ed["estado"])
		e.temporizador = int(ed["temporizador"])
		e.enfriamiento = int(ed["enfriamiento"])
		e.ruta = []
		for punto in ed["ruta"]:
			e.ruta.append(_a_v2(punto, Vector2.ZERO))
		e.ticks_ruta = int(ed["ticks_ruta"])
		e.ultima_pos_jugador = _a_v2(ed["ultima_pos_jugador"],
			Vector2.ZERO)
		e.tiene_ultima_pos = bool(ed["tiene_ultima_pos"])
		e.flash_dano = int(ed["flash_dano"])
		e.muerto_tick = int(ed["muerto_tick"])
		e.altura_vuelo = float(ed["altura_vuelo"])
		e.modo_vuelo = String(ed["modo_vuelo"])
		e.objetivo_picado = _a_v2(ed["objetivo_picado"],
			Vector2.ZERO)
		e.ticks_picado = int(ed["ticks_picado"])
		e.veces_resucitado = int(ed["veces_resucitado"])
		e.objetivo_resurreccion = int(ed["objetivo_resurreccion"])
		e.fase_jefe = int(ed["fase_jefe"])
		e.umbrales_llamada = {}
		for fase in ed["umbrales_llamada"]:
			e.umbrales_llamada[int(fase)] = true
		e.veneno_ticks = int(ed["veneno_ticks"])
		e.veneno_dps = float(ed["veneno_dps"])
		e.veneno_acumulado = float(ed["veneno_acumulado"])
		e.objetivo_ataque = _a_v2(ed["objetivo_ataque"],
			Vector2.INF)
		e.direccion_ataque = float(ed["direccion_ataque"])
		e.ticks_huevo = int(ed["ticks_huevo"])
		e.huevos_puestos = int(ed["huevos_puestos"])
		e.escudo_activo = bool(ed["escudo_activo"])
		e.ticks_modo = int(ed["ticks_modo"])
		sim.enemigos.append(e)
		if e.es_jefe:
			sim._jefe = e
	sim.destructibles = []
	for dd in datos["destructibles"]:
		var d := CombatSim.Destructible.new()
		d.id = int(dd["id"])
		d.tipo = String(dd["tipo"])
		d.x = float(dd["x"])
		d.y = float(dd["y"])
		d.z = float(dd["z"])
		d.sector = int(dd["sector"])
		d.vida = float(dd["vida"])
		d.vida_max = float(dd["vida_max"])
		d.radio = float(dd["radio"])
		d.altura = float(dd["altura"])
		d.temporizador = int(dd["temporizador"])
		d.jefe_id = int(dd["jefe_id"])
		d.flash_dano = int(dd["flash_dano"])
		sim.destructibles.append(d)
	sim.proyectiles = []
	for pd in datos["proyectiles"]:
		var p := CombatSim.Proyectil.new()
		p.x = float(pd["x"])
		p.y = float(pd["y"])
		p.z = float(pd["z"])
		p.dx = float(pd["dx"])
		p.dy = float(pd["dy"])
		p.pendiente_z = float(pd["pendiente_z"])
		p.velocidad = float(pd["velocidad"])
		p.dano = float(pd["dano"])
		p.radio_area = float(pd["radio_area"])
		p.del_jugador = bool(pd["del_jugador"])
		p.tipo = String(pd["tipo"])
		p.vivo = bool(pd["vivo"])
		sim.proyectiles.append(p)
	sim.recogidas = []
	for rd in datos["recogidas"]:
		var r := CombatSim.Recogida.new()
		r.tipo = String(rd["tipo"])
		r.x = float(rd["x"])
		r.y = float(rd["y"])
		r.recogida = bool(rd["recogida"])
		sim.recogidas.append(r)
	sim.muerto = bool(datos["muerto"])
	sim.completado = bool(datos["completado"])
	sim.disparos = int(datos["disparos"])
	sim.impactos = int(datos["impactos"])
	sim.eliminados = int(datos["eliminados"])
	sim.nivel_completado = bool(datos["nivel_completado"])
	sim.salida_secreta = bool(datos["salida_secreta"])
	sim.secretos_encontrados = {}
	for sector_idx in datos["secretos_encontrados"]:
		sim.secretos_encontrados[int(sector_idx)] = true
	sim.recogidas_obtenidas = int(datos["recogidas_obtenidas"])
	sim.dano_recibido = float(datos["dano_recibido"])
	sim._dano_sector_acumulado = float(datos["dano_sector_acumulado"])
	sim._aplastado_acumulado = float(datos["aplastado_acumulado"])
	sim.escudo = float(datos["escudo"])
	sim.segundo_aliento_disponible = \
		bool(datos["segundo_aliento_disponible"])
	sim.veneno_ticks = int(datos["veneno_ticks"])
	sim.veneno_dps = float(datos["veneno_dps"])
	sim._veneno_acumulado = float(datos["veneno_acumulado"])
	sim._ticks_sin_dano = int(datos["ticks_sin_dano"])
	sim._secreto_ultimo_aviso = {}
	for clave in datos.get("secreto_ultimo_aviso", {}):
		sim._secreto_ultimo_aviso[int(clave)] = \
			int(datos["secreto_ultimo_aviso"][clave])
	sim._jefe_anunciado = bool(datos["jefe_anunciado"])
	sim._siguiente_id = int(datos["siguiente_id"])
	var mundo_d: Dictionary = datos["mundo"]
	for clave in mundo_d["puertas"]:
		var sector_idx := int(clave)
		if sim.mundo.puertas.has(sector_idx):
			var puerta: DoorSim = sim.mundo.puertas[sector_idx]
			var pd2: Dictionary = mundo_d["puertas"][clave]
			puerta.techo = float(pd2["techo"])
			puerta.estado = String(pd2["estado"])
			puerta.temporizador = float(pd2["temporizador"])
			puerta.modo_cierre = bool(pd2["modo_cierre"])
			puerta.permanente = bool(pd2["permanente"])
	for clave in mundo_d["moviles"]:
		var sector_idx := int(clave)
		if sim.mundo.moviles.has(sector_idx):
			var movil: SectorMovil = sim.mundo.moviles[sector_idx]
			var md: Dictionary = mundo_d["moviles"][clave]
			movil.suelo = float(md["suelo"])
			movil.techo = float(md["techo"])
			movil.estado = String(md["estado"])
			movil.destino_suelo = float(md["destino_suelo"])
			movil.destino_techo = float(md["destino_techo"])
			movil.temporizador = float(md["temporizador"])
			movil.direccion = int(md["direccion"])
	sim.mundo.paredes_secretas = {}
	for clave in mundo_d["paredes_secretas"]:
		sim.mundo.paredes_secretas[int(clave)] = \
			float(mundo_d["paredes_secretas"][clave])
	sim.mundo.visitados = {}
	for sector_idx in mundo_d["visitados"]:
		sim.mundo.visitados[int(sector_idx)] = true
	sim.mundo.sigilos_jugador = \
		(mundo_d["sigilos_jugador"] as Array).duplicate()
	sim.mundo.tick_count = int(mundo_d["tick_count"])
	sim.mundo.eventos_pendientes = []
	sim.eventos = []
	sim._actualizar_jefe_actual()
	return true
