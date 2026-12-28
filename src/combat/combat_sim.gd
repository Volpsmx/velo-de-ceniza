class_name CombatSim
extends RefCounted
## Simulación de combate completa sobre un nivel compilado, a tick
## fijo determinista de 60 Hz: armas por máquina de estados, enemigos
## por estados con alerta por vista/sonido, navegación A*, daño y
## armadura, proyectiles, recogidas y botín. Fase 4: bestiario
## completo (araña venenosa, cantor que resucita, cuervo en vuelo
## con picado, verdugo con armadura), jefe Portero con fases,
## dificultades y cartas/reliquias con efectos exactos.
## Fase 5: jefes 2-4 jugables (Madre de Arañas con huevos
## destructibles y veneno en área, Cantor Mayor con escudo de
## cristales destructibles/resurrección de arena/cuervos y
## Vharok con vuelo/aliento en cono/furia).
## Lógica pura sin nodos; emite eventos por tick para la
## presentación. Espejo: CombateSim en velo_combate.py.

const RECOGIDAS: Dictionary = {
	"vida": ["vida", 25.0],
	"armadura_cuero": ["armadura_cuero", 50.0],
	"armadura_placas": ["armadura_placas", 100.0],
	"municion_cartuchos": ["cartuchos", 12],
	"municion_virotes": ["virotes", 24],
	"municion_cristales": ["cristales", 6],
	"municion_aceite": ["aceite", 50],
	"municion_nucleos": ["nucleos", 4],
	"arma_escopeta": ["arma", "escopeta"],
	"arma_ballesta": ["arma", "ballesta"],
	"arma_cetro": ["arma", "cetro"],
	"arma_incensario": ["arma", "incensario"],
	"arma_canon": ["arma", "canon"],
	"sigilo_brasa": ["sigilo", "brasa"],
	"sigilo_velo": ["sigilo", "velo"],
	"sigilo_ceniza": ["sigilo", "ceniza"],
}
const MUNICION_AL_RECOGER_ARMA: Dictionary = {
	"escopeta": ["cartuchos", 12], "ballesta": ["virotes", 24],
	"cetro": ["cristales", 6], "incensario": ["aceite", 50],
	"canon": ["nucleos", 4],
}


class Enemigo:
	var id: int
	var tipo: String
	var defn: Dictionary
	var x: float
	var y: float
	var z: float
	var sector: int
	var yaw: float
	var vida: float
	var estado: String = "dormido"
	var temporizador: int = 0
	var enfriamiento: int = 0
	var ruta: Array = []
	var ticks_ruta: int = 0
	var ultima_pos_jugador: Vector2 = Vector2.ZERO
	var tiene_ultima_pos: bool = false
	var flash_dano: int = 0
	var muerto_tick: int = -1
	# Fase 4: vuelo (cuervo), resurrección, jefe, veneno recibido.
	# altura_vuelo = m sobre el suelo; z = suelo + altura_vuelo,
	# compatible con el renderer que ya lee z.
	var altura_vuelo: float = 0.0
	var modo_vuelo: String = "reposo"  # reposo|vuelo|picado|recuperacion
	var objetivo_picado: Vector2 = Vector2.ZERO
	var ticks_picado: int = 0
	var veces_resucitado: int = 0
	var objetivo_resurreccion: int = -1
	var es_jefe: bool = false
	var fase_jefe: int = 1
	var umbrales_llamada: Dictionary = {}  # fase -> true
	var veneno_ticks: int = 0
	var veneno_dps: float = 0.0
	var veneno_acumulado: float = 0.0
	# Fase 5: jefes 2-4 (objetivo/dirección telegrafiados, ritmo
	# de huevos de la Madre, escudo del Cantor Mayor, ciclo
	# vuelo/suelo de Vharok)
	var objetivo_ataque: Vector2 = Vector2.INF
	var direccion_ataque: float = 0.0
	var ticks_huevo: int = 0
	var huevos_puestos: int = 0
	var escudo_activo: bool = false
	var ticks_modo: int = 0

	func vivo() -> bool:
		return estado != "muerto"


class Proyectil:
	var x: float
	var y: float
	var z: float
	var dx: float
	var dy: float
	var pendiente_z: float
	var velocidad: float
	var dano: float
	var radio_area: float
	var del_jugador: bool
	var tipo: String
	var vivo: bool = true


class Recogida:
	var tipo: String
	var x: float
	var y: float
	var recogida: bool = false


## Entidad destructible de jefe (Fase 5): huevo de la Madre
## (eclosiona en araña al expirar su temporizador) o cristal del
## escudo del Cantor Mayor. Vida propia; la golpean daga, hitscan,
## chorro, proyectiles y explosiones como a un enemigo, pero no
## se mueve ni ataca.
class Destructible:
	var id: int
	var tipo: String  # huevo | cristal_escudo
	var x: float
	var y: float
	var z: float
	var sector: int
	var vida: float
	var vida_max: float
	var radio: float
	var altura: float
	var temporizador: int = 0  # ticks a eclosión (huevo)
	var jefe_id: int
	var flash_dano: int = 0

	func vivo() -> bool:
		return vida > 0.0


var compilado: Dictionary
var mundo: WorldModel
var rng: VeloRng
var jugador: PlayerSim
var vida: float = VeloConstants.VIDA_MAX
var armadura: float = 0.0
var tipo_armadura: String = ""
var municion: Dictionary = {
	"cartuchos": 24, "virotes": 0, "cristales": 0, "aceite": 0,
	"nucleos": 0,
}
var armas: Dictionary = {
	"daga": true, "escopeta": true, "ballesta": false, "cetro": false,
	"incensario": false, "canon": false,
}
var arma_actual: String = "daga"
var arma_estado: String = "reposo"
var arma_temporizador: int = 0
var arma_pendiente: String = ""
var cargadores: Dictionary = {}
var sigilos: Array = []
var enemigos: Array = []
var destructibles: Array = []
var recogidas: Array = []
var proyectiles: Array = []
var eventos: Array = []
var tick_count: int = 0
var muerto: bool = false
var completado: bool = false
var disparos: int = 0
var impactos: int = 0
var eliminados: int = 0
# Fase 3: nivel vivo
var nivel_completado: bool = false
var salida_secreta: bool = false
var secretos_encontrados: Dictionary = {}  # sector -> true
var secretos_total: int = 0
var recogidas_iniciales: int = 0
var recogidas_obtenidas: int = 0
var dano_recibido: float = 0.0
var _dano_sector_acumulado: float = 0.0
var _aplastado_acumulado: float = 0.0
# Fase 4: dificultad, progresión, jefe, veneno y escudo
var dificultad: String = "vigia"
var _dif: Dictionary = {}
var progresion: Dictionary = {"cartas_activas": [], "reliquias": []}
var modificadores: Dictionary = {}
var vida_max: float = VeloConstants.VIDA_MAX
var escudo: float = 0.0
var segundo_aliento_disponible: bool = false
var veneno_ticks: int = 0
var veneno_dps: float = 0.0
var jefe_actual: Variant = null  # dict {id,nombre,vida,vida_max,fase} o null
var _ticks_sin_dano: int = 1000000000
var _veneno_acumulado: float = 0.0
var _jefe: Enemigo = null
var _jefe_anunciado: bool = false
var _siguiente_id: int = 1
var _secretos_pos: Array = []  # [sector, Vector2 centro]
var _secreto_ultimo_aviso: Dictionary = {}


## dificultad: novicio|vigia|verdugo|corona (defecto vigia; id
## desconocido -> vigia). progresion_in: {"cartas_activas": [...],
## "reliquias": [...]}; las cartas se aplican a este nivel y quedan
## consumidas para el siguiente (exportar_progresion).
## estado_jugador_in: dict de exportar_estado_jugador() del nivel
## anterior o {} (inicio de episodio); los sigilos nunca viajan.
func _init(compilado_in: Dictionary, semilla: int = 20261224,
		dificultad_in: String = "vigia",
		progresion_in: Dictionary = {},
		estado_jugador_in: Dictionary = {}) -> void:
	compilado = compilado_in
	mundo = WorldModel.new(compilado)
	rng = VeloRng.new(semilla)
	dificultad = ProgressionCatalog.dificultad_valida(dificultad_in)
	_dif = ProgressionCatalog.DIFICULTADES[dificultad]
	progresion = ProgressionCatalog.normalizar_estado(progresion_in)
	modificadores = ProgressionCatalog.modificadores(progresion)
	vida_max = modificadores["vida_max"]
	var inicio: Dictionary = {}
	for cosa in compilado["nivel"]["cosas"]:
		if cosa["tipo"] == "inicio_jugador":
			inicio = cosa
	jugador = PlayerSim.new(mundo, inicio["pos"], inicio["angulo"])
	for nombre in WeaponCatalog.ORDEN:
		cargadores[nombre] = WeaponCatalog.ARMAS[nombre]["cargador"]
	if not estado_jugador_in.is_empty():
		_importar_estado_jugador(estado_jugador_in)
	# efectos de entrada de cartas/reliquias (una sola vez)
	if modificadores["armadura_inicial_extra"] > 0.0:
		if tipo_armadura == "":
			tipo_armadura = "cuero"
		armadura = minf(VeloConstants.ARMADURA_MAX, armadura
			+ modificadores["armadura_inicial_extra"])
	if modificadores["curacion_inicial"] > 0.0:
		vida = minf(vida_max, vida + modificadores["curacion_inicial"])
	for tipo_mun in modificadores["municion_inicial"]:
		var cantidad: int = modificadores["municion_inicial"][tipo_mun]
		if cantidad != 0:
			municion[tipo_mun] = mini(_municion_max(tipo_mun),
				int(municion[tipo_mun]) + cantidad)
	escudo = modificadores["escudo_max"]
	segundo_aliento_disponible = modificadores["segundo_aliento"]
	for cosa in compilado["nivel"]["cosas"]:
		if not ProgressionCatalog.cosa_aparece(cosa, dificultad):
			continue
		var tipo: String = cosa["tipo"]
		if tipo.begins_with("enemigo_") \
				and EnemyCatalog.ENEMIGOS.has(tipo.trim_prefix("enemigo_")):
			var e := Enemigo.new()
			e.id = _siguiente_id
			_siguiente_id += 1
			e.tipo = tipo.trim_prefix("enemigo_")
			e.defn = EnemyCatalog.ENEMIGOS[e.tipo]
			e.x = cosa["pos"].x
			e.y = cosa["pos"].y
			e.sector = mundo.sector_en(cosa["pos"])
			e.z = mundo.suelo_en(e.sector) if e.sector >= 0 else 0.0
			e.yaw = deg_to_rad(cosa["angulo"])
			e.vida = e.defn["vida"]
			enemigos.append(e)
		elif tipo.begins_with("jefe_") \
				and BossCatalog.JEFES.has(tipo.trim_prefix("jefe_")) \
				and BossCatalog.JEFES[tipo.trim_prefix("jefe_")]["jugable"]:
				# Fase 5: los 4 jefes son jugables con fases
			var e := Enemigo.new()
			e.id = _siguiente_id
			_siguiente_id += 1
			e.tipo = tipo.trim_prefix("jefe_")
			e.defn = BossCatalog.JEFES[e.tipo]
			e.es_jefe = true
			e.x = cosa["pos"].x
			e.y = cosa["pos"].y
			e.sector = mundo.sector_en(cosa["pos"])
			e.z = mundo.suelo_en(e.sector) if e.sector >= 0 else 0.0
			e.yaw = deg_to_rad(cosa["angulo"])
			e.vida = e.defn["vida"]
			enemigos.append(e)
			_jefe = e
		elif RECOGIDAS.has(tipo):
			var r := Recogida.new()
			r.tipo = tipo
			r.x = cosa["pos"].x
			r.y = cosa["pos"].y
			recogidas.append(r)
	# Fase 5: estado inicial de los jefes 2-4. El Cantor Mayor
	# nace con el escudo de cristales de la fase 1 levantado (se
	# pueden romper antes de despertarlo); la Madre pone su
	# primer huevo a los huevo_cada_ticks de estar despierta;
	# Vharok empieza en el suelo 180 ticks y despega.
	if _jefe != null:
		if _jefe.tipo == "cantor_mayor":
			_levantar_escudo(_jefe, 1)
		elif _jefe.tipo == "madre_aranas":
			_jefe.ticks_huevo = BossCatalog.params_fase_jefe(
				"madre_aranas", 1)["huevo_cada_ticks"]
		elif _jefe.tipo == "vharok_heraldo":
			_jefe.modo_vuelo = "suelo"
			_jefe.ticks_modo = 180
	secretos_total = compilado.get("secretos_total", 0)
	recogidas_iniciales = recogidas.size()
	for i in compilado["nivel"]["sectores"].size():
		if compilado["nivel"]["sectores"][i]["especial"] == "secreto":
			var bucle: Array = compilado["poligonos"][i][0]
			var centro := Vector2.ZERO
			for p in bucle:
				centro += p
			_secretos_pos.append([i, centro / bucle.size()])
	_actualizar_jefe_actual()


func _municion_max(tipo_mun: String) -> int:
	return ProgressionCatalog.municion_maxima(
		WeaponCatalog.MUNICION_MAX[tipo_mun], modificadores)


func _importar_estado_jugador(estado: Dictionary) -> void:
	vida = clampf(float(estado.get("vida", VeloConstants.VIDA_MAX)),
		1.0, vida_max)
	armadura = clampf(float(estado.get("armadura", 0.0)), 0.0,
		VeloConstants.ARMADURA_MAX)
	var tipo_arm: String = estado.get("tipo_armadura", "")
	tipo_armadura = tipo_arm if tipo_arm in ["cuero", "placas"] else ""
	if armadura <= 0.0:
		tipo_armadura = ""
	for arma_id in estado.get("armas", {}):
		if armas.has(arma_id):
			armas[arma_id] = bool(estado["armas"][arma_id])
	armas["daga"] = true
	for tipo_mun in estado.get("municion", {}):
		if municion.has(tipo_mun):
			municion[tipo_mun] = clampi(
				int(estado["municion"][tipo_mun]), 0,
				_municion_max(tipo_mun))
	for arma_id in estado.get("cargadores", {}):
		if cargadores.has(arma_id):
			cargadores[arma_id] = clampi(
				int(estado["cargadores"][arma_id]), 0,
				WeaponCatalog.ARMAS[arma_id]["cargador"])
	var actual: String = estado.get("arma_actual", "daga")
	arma_actual = actual if WeaponCatalog.ARMAS.has(actual) \
		and armas.get(actual, false) else "daga"
	# los sigilos no viajan entre niveles (diseño §7)


## Estado serializable para el siguiente nivel del episodio: vida,
## armadura/tipo, armas, munición, cargadores y arma actual. Sin
## sigilos. La muerte/reintento la decide la UI con el estado de
## entrada al nivel.
func exportar_estado_jugador() -> Dictionary:
	return {
		"vida": vida, "vida_max": vida_max,
		"armadura": armadura, "tipo_armadura": tipo_armadura,
		"armas": armas.duplicate(),
		"municion": municion.duplicate(),
		"cargadores": cargadores.duplicate(),
		"arma_actual": arma_actual,
	}


## Progresión para el siguiente nivel: cartas consumidas,
## reliquias intactas.
func exportar_progresion() -> Dictionary:
	return ProgressionCatalog.consumir_cartas(progresion)[0]


func _actualizar_jefe_actual() -> void:
	if _jefe == null or not _jefe.vivo():
		jefe_actual = null
	else:
		var params := BossCatalog.params_fase_jefe(_jefe.tipo,
			_jefe.fase_jefe)
		jefe_actual = {"id": _jefe.tipo, "nombre": _jefe.defn["nombre"],
			"vida": _jefe.vida, "vida_max": _jefe.defn["vida"],
			"fase": _jefe.fase_jefe,
			"escudo_activo": _jefe.escudo_activo,
			"cristales_vivos": _destructibles_vivos(
				"cristal_escudo").size(),
			"huevos_vivos": _destructibles_vivos("huevo").size(),
			"modo_vuelo": _jefe.modo_vuelo,
			"furia": bool(params.get("furia", false))}


## Campana de vigía: dormidos visibles en automapa. Sin la
## reliquia devuelve [] siempre.
func enemigos_dormidos_automapa() -> Array:
	if not modificadores["automapa_dormidos"]:
		return []
	var dormidos: Array = []
	for e in enemigos:
		if e.estado == "dormido":
			dormidos.append({"id": e.id, "enemigo": e.tipo,
				"pos": Vector2(e.x, e.y)})
	return dormidos


func _evento(tipo: String, datos: Dictionary = {}) -> void:
	var e: Dictionary = {"tipo": tipo, "tick": tick_count}
	for clave in datos:
		e[clave] = datos[clave]
	eventos.append(e)


func pos_jugador() -> Vector2:
	return Vector2(jugador.x, jugador.y)


func ojo_jugador() -> float:
	return jugador.z + VeloConstants.EYE_HEIGHT


func enemigos_vivos() -> Array:
	var vivos: Array = []
	for e in enemigos:
		if e.vivo():
			vivos.append(e)
	return vivos


# ---------------------------------------------------------------- ruido
func hacer_ruido(origen: Vector2, radio: float) -> Array:
	var despertados: Array = []
	radio = radio * modificadores["radio_alerta_mult"]
	if radio <= 0.0:
		return despertados
	var alcanzados := CombatGeometry.sectores_alcanzados_por_sonido(
		mundo, origen, radio)
	for e in enemigos:
		if e.estado != "dormido" or not alcanzados.has(e.sector):
			continue
		var entrada: Array = alcanzados[e.sector]
		var coste: float = entrada[0]
		var punto: Vector2 = entrada[1]
		if coste + Vector2(e.x, e.y).distance_to(punto) <= radio:
			_despertar(e, "sonido")
			despertados.append(e.id)
	return despertados


func _despertar(e: Enemigo, motivo: String) -> void:
	if e.estado == "dormido":
		e.estado = "alerta"
		e.temporizador = int(_dif["reaccion_ticks"]) \
			+ int(modificadores["reaccion_extra_ticks"])
		e.ultima_pos_jugador = pos_jugador()
		e.tiene_ultima_pos = true
		_evento("enemigo_despierta", {"id": e.id, "enemigo": e.tipo,
			"motivo": motivo})


# ----------------------------------------------------------------- daño
## Resistencia (corazón de brasa) reduce todo el daño entrante;
## el escudo del umbral absorbe antes que la armadura; el veneno
## ignora la armadura pero no el escudo. Segundo aliento revive
## una sola vez por nivel.
func danar_jugador(dano: float, fuente: String,
		desde: Vector2 = Vector2.INF,
		ignorar_armadura: bool = false) -> void:
	if muerto or dano <= 0.0:
		return
	dano = dano * (1.0 - modificadores["resistencia"])
	_ticks_sin_dano = 0
	if escudo > 0.0:
		var absorbido := minf(escudo, dano)
		escudo -= absorbido
		dano -= absorbido
		_evento("escudo_absorbe", {"dano": absorbido,
			"escudo": escudo, "fuente": fuente})
		if dano <= 0.0:
			return
	var antes := vida
	if ignorar_armadura:
		vida = maxf(0.0, vida - dano)
	else:
		var res := CombatGeometry.aplicar_dano_jugador(
			vida, armadura, tipo_armadura, dano)
		vida = res[0]
		armadura = res[1]
	dano_recibido += antes - vida
	var angulo := 0.0
	var tiene_angulo := desde != Vector2.INF
	if tiene_angulo:
		angulo = atan2(desde.y - jugador.y, desde.x - jugador.x)
	_evento("jugador_danado", {"dano": antes - vida, "fuente": fuente,
		"angulo_desde": angulo, "tiene_angulo": tiene_angulo})
	if vida <= 0.0:
		if segundo_aliento_disponible:
			segundo_aliento_disponible = false
			vida = minf(vida_max, modificadores["segundo_aliento_vida"])
			veneno_ticks = 0
			veneno_dps = 0.0
			_veneno_acumulado = 0.0
			_evento("segundo_aliento", {"vida": vida, "fuente": fuente})
			return
		muerto = true
		_evento("jugador_muere", {"fuente": fuente})


## Veneno al jugador con ticks exactos: dps durante
## duracion_ticks, aplicado en trozos de 1 punto (el resto al
## expirar). Refrescar conserva el dps mayor y la duración mayor.
## Frasco antiveneno lo bloquea entero.
func aplicar_veneno_jugador(dps: float, duracion_ticks: int,
		fuente: String) -> bool:
	if muerto or dps <= 0.0 or duracion_ticks <= 0:
		return false
	if modificadores["inmunidad_veneno"]:
		_evento("veneno_bloqueado", {"fuente": fuente})
		return false
	veneno_dps = maxf(veneno_dps, dps)
	veneno_ticks = maxi(veneno_ticks, duracion_ticks)
	_evento("veneno_aplicado", {"dps": veneno_dps,
		"duracion_ticks": veneno_ticks, "fuente": fuente})
	return true


func _tick_veneno_jugador() -> void:
	if veneno_ticks <= 0 or muerto:
		return
	veneno_ticks -= 1
	_veneno_acumulado += veneno_dps * VeloConstants.DT
	if _veneno_acumulado >= 1.0 - 1e-9 or veneno_ticks == 0:
		var dano := _veneno_acumulado
		_veneno_acumulado = 0.0
		_evento("veneno_tick", {"dano": dano,
			"ticks_restantes": veneno_ticks})
		danar_jugador(dano, "veneno", Vector2.INF, true)
	if veneno_ticks == 0:
		veneno_dps = 0.0
		_evento("veneno_termina")


func _tick_escudo() -> void:
	_ticks_sin_dano += 1
	var escudo_max: float = modificadores["escudo_max"]
	if escudo_max > 0.0 and escudo < escudo_max \
			and _ticks_sin_dano \
			> int(modificadores["escudo_regen_espera_ticks"]):
		escudo = minf(escudo_max, escudo
			+ modificadores["escudo_regen_por_segundo"]
			* VeloConstants.DT)


## La armadura del verdugo (30 %) reduce el daño entrante salvo
## el veneno del filo de ceniza y el aplastamiento, que la ignoran.
func danar_enemigo(e: Enemigo, dano: float, fuente: String,
		ignorar_armadura_enemiga: bool = false) -> bool:
	if not e.vivo() or dano <= 0.0:
		return false
	if e.tipo == "cantor_mayor" and e.escudo_activo:
		# escudo de cristales: invulnerable (factor 0,0 del
		# catálogo) mientras quede un cristal vivo
		var params_escudo := _params_enemigo(e)
		var factor: float = params_escudo.get(
			"escudo_factor_dano", 0.0)
		e.flash_dano = 6
		_evento("escudo_bloquea", {"id": e.id,
			"dano_bruto": dano, "fuente": fuente,
			"cristales_vivos": _destructibles_vivos(
				"cristal_escudo").size()})
		if factor <= 0.0:
			return false
		dano = dano * factor
	var dano_bruto := dano
	if not ignorar_armadura_enemiga:
		dano = dano * (1.0 - float(e.defn.get("armadura_pct", 0.0)))
	e.vida -= dano
	e.flash_dano = 6
	_evento("enemigo_danado", {"id": e.id, "dano": dano,
		"dano_bruto": dano_bruto, "fuente": fuente,
		"pos": Vector2(e.x, e.y)})
	if e.vida <= 0.0:
		e.estado = "muerto"
		e.muerto_tick = tick_count
		e.veneno_ticks = 0
		eliminados += 1
		_evento("enemigo_muere", {"id": e.id, "enemigo": e.tipo,
			"pos": Vector2(e.x, e.y)})
		if e.es_jefe:
			_evento("jefe_muere", {"id": e.id, "jefe": e.tipo,
				"nombre": e.defn["nombre"]})
			# sus destructibles se marchitan con él: los huevos
			# no eclosionan tras la Madre y el escudo del Cantor
			# Mayor cae con su dueño
			for d in destructibles:
				if d.vivo() and d.jefe_id == e.id:
					d.vida = 0.0
					_evento("huevo_destruido" if d.tipo == "huevo"
						else "cristal_destruido",
						{"id": d.id, "jefe": e.id,
						"pos": Vector2(d.x, d.y),
						"motivo": "jefe_muerto"})
			e.escudo_activo = false
			_actualizar_jefe_actual()
		var prob_botin := minf(1.0, e.defn["prob_botin"]
			+ modificadores["prob_botin_extra"])
		if rng.probabilidad(prob_botin):
			var r := Recogida.new()
			r.tipo = e.defn["botin"]
			r.x = e.x
			r.y = e.y
			recogidas.append(r)
			_evento("botin", {"recogida": r.tipo,
				"pos": Vector2(e.x, e.y)})
		if enemigos_vivos().is_empty() and not enemigos.is_empty() \
				and compilado["nivel"]["episodio"] == 0:
			completado = true
			_evento("arena_completada")
		return true
	if e.es_jefe:
		_comprobar_fase_jefe(e)
		_actualizar_jefe_actual()
	if e.estado == "dormido":
		_despertar(e, "dano")
	elif e.estado == "ataque" and e.tipo in ["cantor", "cantor_mayor"] \
			and rng.probabilidad(e.defn["prob_dolor"]):
		# el canto de resurrección sí se interrumpe con dolor
		e.estado = "dolor"
		e.temporizador = e.defn["dolor_ticks"]
		e.objetivo_resurreccion = -1
		_evento("cantor_interrumpido", {"id": e.id})
	elif e.estado != "ataque" and e.estado != "dolor" \
			and rng.probabilidad(e.defn["prob_dolor"]):
		e.estado = "dolor"
		e.temporizador = e.defn["dolor_ticks"]
	e.ultima_pos_jugador = pos_jugador()
	e.tiene_ultima_pos = true
	return true


func _comprobar_fase_jefe(jefe: Enemigo) -> void:
	var nueva := BossCatalog.fase_jefe(jefe.tipo, jefe.vida,
		jefe.defn["vida"])
	if nueva <= jefe.fase_jefe:
		return
	# cruzar dos umbrales de un golpe dispara ambas llamadas
	for fase in range(jefe.fase_jefe + 1, nueva + 1):
		var params := BossCatalog.params_fase_jefe(jefe.tipo, fase)
		_evento("jefe_fase", {"id": jefe.id, "jefe": jefe.tipo,
			"fase": fase, "vida": jefe.vida,
			"vida_max": jefe.defn["vida"]})
		if not params.is_empty() and params["llamada_acolitos"] > 0 \
				and not jefe.umbrales_llamada.has(fase):
			jefe.umbrales_llamada[fase] = true
			_llamar_acolitos(jefe, params["llamada_acolitos"])
		if not params.is_empty() \
				and int(params.get("llamada_cuervos", 0)) > 0 \
				and not jefe.umbrales_llamada.has(fase):
			jefe.umbrales_llamada[fase] = true
			_llamar_enemigos(jefe, params["llamada_cuervos"],
				"cuervo", "jefe_llama_cuervos")
		if jefe.tipo == "cantor_mayor" and fase == nueva:
			# el escudo de cristales renace en cada fase: hay
			# que romperlo para volver a herirlo
			_levantar_escudo(jefe, fase)
		if not params.is_empty() and bool(params.get("furia", false)):
			_evento("jefe_furia", {"id": jefe.id, "jefe": jefe.tipo,
				"fase": fase})
	jefe.fase_jefe = nueva


func _posicion_llamada_valida(jefe: Enemigo, pos: Vector2) -> bool:
	var sector := mundo.sector_en(pos)
	if sector < 0:
		return false
	if absf(mundo.suelo_en(sector) - mundo.suelo_en(jefe.sector)) \
			> VeloConstants.STEP_HEIGHT:
		return false
	var nav: Dictionary = compilado["navegacion"]
	var cx := int(floor((pos.x - nav["origen"].x) / nav["celda"]))
	var cy := int(floor((pos.y - nav["origen"].y) / nav["celda"]))
	var filas: Array = nav["filas"]
	if cy < 0 or cy >= filas.size() or cx < 0 \
			or cx >= String(filas[cy]).length() \
			or String(filas[cy]).substr(cx, 1) != ".":
		return false
	if pos.distance_to(pos_jugador()) < 2.5:
		return false
	for otro in enemigos:
		if otro.vivo() and pos.distance_to(Vector2(otro.x, otro.y)) < 0.9:
			return false
	return CombatGeometry.hay_linea_vista(mundo,
		Vector2(jefe.x, jefe.y), jefe.z + 1.0, pos,
		mundo.suelo_en(sector) + 1.0)


func _llamar_acolitos(jefe: Enemigo, cantidad: int) -> void:
	_llamar_enemigos(jefe, cantidad, "acolito",
		"jefe_llama_acolitos")


## Posiciones deterministas: anillos de 2,5 y 3,5 m en 8
## direcciones fijas alrededor del jefe, validadas (sector, suelo,
## rejilla navegable, lejos del jugador y de otros enemigos, con
## línea de vista). Si ninguna vale, aparece junto al jefe. Los
## cuervos nacen ya en vuelo.
func _llamar_enemigos(jefe: Enemigo, cantidad: int, tipo: String,
		evento_llamada: String) -> void:
	var ids: Array = []
	for _i in cantidad:
		var pos := Vector2.INF
		for radio in [2.5, 3.5]:
			for grados in [45, 135, 225, 315, 0, 90, 180, 270]:
				var candidata := Vector2(jefe.x, jefe.y) + Vector2(
					radio * cos(deg_to_rad(grados)),
					radio * sin(deg_to_rad(grados)))
				if _posicion_llamada_valida(jefe, candidata):
					pos = candidata
					break
			if pos != Vector2.INF:
				break
		if pos == Vector2.INF:
			pos = Vector2(jefe.x + 0.9, jefe.y)
		var e := Enemigo.new()
		e.id = _siguiente_id
		_siguiente_id += 1
		e.tipo = tipo
		e.defn = EnemyCatalog.ENEMIGOS[tipo]
		e.x = pos.x
		e.y = pos.y
		e.sector = mundo.sector_en(pos)
		e.z = mundo.suelo_en(e.sector) if e.sector >= 0 else jefe.z
		e.estado = "persecucion"
		e.ultima_pos_jugador = pos_jugador()
		e.tiene_ultima_pos = true
		e.yaw = atan2(jugador.y - e.y, jugador.x - e.x)
		e.vida = e.defn["vida"]
		if e.defn["altura_vuelo"] > 0.0:
			e.modo_vuelo = "vuelo"
			e.altura_vuelo = e.defn["altura_vuelo"]
			e.z = mundo.suelo_en(e.sector) + e.altura_vuelo
		enemigos.append(e)
		ids.append(e.id)
		_evento("enemigo_aparece", {"id": e.id, "enemigo": tipo,
			"pos": pos})
	_evento(evento_llamada, {"id": jefe.id, "jefe": jefe.tipo,
		"cantidad": cantidad, "ids": ids})


## Parámetros efectivos: el jefe usa su fase actual.
func _params_enemigo(e: Enemigo) -> Dictionary:
	if e.es_jefe:
		var params := BossCatalog.params_fase_jefe(e.tipo, e.fase_jefe)
		if not params.is_empty():
			return params
	return e.defn


func _enfriamiento_escalado(e: Enemigo) -> int:
	var base: int = _params_enemigo(e)["enfriamiento_ticks"]
	return maxi(1, int(round(base * _dif["enfriamiento_mult"])))


# ------------------------------------------- destructibles de jefe
func _destructibles_vivos(tipo: String = "") -> Array:
	var vivos: Array = []
	for d in destructibles:
		if d.vivo() and (tipo == "" or d.tipo == tipo):
			vivos.append(d)
	return vivos


func _crear_destructible(tipo: String, pos: Vector2, vida: float,
		radio: float, altura: float, temporizador: int,
		jefe: Enemigo) -> Destructible:
	var d := Destructible.new()
	d.id = _siguiente_id
	_siguiente_id += 1
	d.tipo = tipo
	d.x = pos.x
	d.y = pos.y
	d.sector = mundo.sector_en(pos)
	d.z = mundo.suelo_en(d.sector) if d.sector >= 0 else 0.0
	d.vida = vida
	d.vida_max = vida
	d.radio = radio
	d.altura = altura
	d.temporizador = temporizador
	d.jefe_id = jefe.id
	destructibles.append(d)
	return d


func _posicion_destructible_valida(jefe: Enemigo,
		pos: Vector2) -> bool:
	if not _posicion_llamada_valida(jefe, pos):
		return false
	for d in destructibles:
		if d.vivo() and pos.distance_to(Vector2(d.x, d.y)) < 1.2:
			return false
	return true


## Cristales del Cantor Mayor en anillo determinista (radio 7 m,
## con 5/9/11/4 de reserva) alrededor del jefe, validados como
## una llamada; si ninguna posición vale, el cristal nace a
## 2,5 m del jefe en su dirección del anillo. Mientras quede
## uno vivo el jefe es invulnerable.
func _levantar_escudo(jefe: Enemigo, fase: int) -> void:
	var params := BossCatalog.params_fase_jefe(jefe.tipo, fase)
	var ids: Array = []
	for i in int(params["cristales"]):
		var grados: float = (fase - 1) * 30.0 \
			+ i * 360.0 / int(params["cristales"])
		var pos := Vector2.INF
		for radio in [7.0, 5.0, 9.0, 11.0, 4.0]:
			for giro in [0.0, 20.0, -20.0, 45.0, -45.0]:
				var ang := deg_to_rad(grados + giro)
				var candidata := Vector2(jefe.x, jefe.y) + Vector2(
					radio * cos(ang), radio * sin(ang))
				if _posicion_destructible_valida(jefe, candidata):
					pos = candidata
					break
			if pos != Vector2.INF:
				break
		if pos == Vector2.INF:
			var ang := deg_to_rad(grados)
			pos = Vector2(jefe.x, jefe.y) + Vector2(
				2.5 * cos(ang), 2.5 * sin(ang))
		var d := _crear_destructible("cristal_escudo", pos,
			params["cristal_vida"], 0.5, 2.2, 0, jefe)
		ids.append(d.id)
	jefe.escudo_activo = true
	_evento("escudo_cristales_levanta", {"id": jefe.id,
		"jefe": jefe.tipo, "fase": fase, "cristales": ids})
	_actualizar_jefe_actual()


## Huevo de la Madre en anillo determinista que rota con cada
## puesta (2,2/3,2/4,2 m), validado como una llamada.
func _poner_huevo(madre: Enemigo) -> void:
	var params := _params_enemigo(madre)
	var base: float = madre.huevos_puestos * 60.0
	var pos := Vector2.INF
	for radio in [2.2, 3.2, 4.2]:
		for giro in [0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0,
				315.0]:
			var ang := deg_to_rad(base + giro)
			var candidata := Vector2(madre.x, madre.y) + Vector2(
				radio * cos(ang), radio * sin(ang))
			if _posicion_destructible_valida(madre, candidata):
				pos = candidata
				break
		if pos != Vector2.INF:
			break
	if pos == Vector2.INF:
		pos = Vector2(madre.x + 1.5, madre.y)
	var d := _crear_destructible("huevo", pos, params["huevo_vida"],
		0.45, 0.9, params["huevo_eclosion_ticks"], madre)
	madre.huevos_puestos += 1
	_evento("huevo_puesto", {"id": d.id, "jefe": madre.id,
		"pos": pos,
		"eclosion_ticks": params["huevo_eclosion_ticks"],
		"huevos_vivos": _destructibles_vivos("huevo").size()})


func danar_destructible(d: Destructible, dano: float,
		fuente: String) -> bool:
	if not d.vivo() or dano <= 0.0:
		return false
	d.vida -= dano
	d.flash_dano = 6
	_evento("destructible_danado", {"id": d.id,
		"destructible": d.tipo, "dano": dano, "fuente": fuente,
		"pos": Vector2(d.x, d.y), "vida": maxf(0.0, d.vida)})
	if d.vida <= 0.0:
		_evento("huevo_destruido" if d.tipo == "huevo"
			else "cristal_destruido",
			{"id": d.id, "jefe": d.jefe_id,
			"pos": Vector2(d.x, d.y), "motivo": "dano"})
		if d.tipo == "cristal_escudo" \
				and _destructibles_vivos("cristal_escudo").is_empty():
			if _jefe != null and _jefe.vivo() \
					and _jefe.escudo_activo:
				_jefe.escudo_activo = false
				_evento("escudo_cristales_cae", {"id": _jefe.id,
					"jefe": _jefe.tipo, "fase": _jefe.fase_jefe})
	_actualizar_jefe_actual()
	return true


func _tick_destructibles() -> void:
	for d in destructibles.duplicate():
		if d.flash_dano > 0:
			d.flash_dano -= 1
		if not d.vivo() or d.tipo != "huevo":
			continue
		d.temporizador -= 1
		if d.temporizador > 0:
			continue
		d.vida = 0.0
		var e := Enemigo.new()
		e.id = _siguiente_id
		_siguiente_id += 1
		e.tipo = "arana"
		e.defn = EnemyCatalog.ENEMIGOS["arana"]
		e.x = d.x
		e.y = d.y
		e.sector = mundo.sector_en(Vector2(d.x, d.y))
		e.z = mundo.suelo_en(e.sector) if e.sector >= 0 else d.z
		e.estado = "persecucion"
		e.ultima_pos_jugador = pos_jugador()
		e.tiene_ultima_pos = true
		e.yaw = atan2(jugador.y - e.y, jugador.x - e.x)
		e.vida = e.defn["vida"]
		enemigos.append(e)
		_evento("huevo_eclosiona", {"id": d.id, "arana": e.id,
			"pos": Vector2(d.x, d.y)})
		_evento("enemigo_aparece", {"id": e.id, "enemigo": "arana",
			"pos": Vector2(d.x, d.y)})


func _explosion(centro: Vector2, z: float, dano_base: float,
		radio_area: float, fuente: String) -> void:
	_evento("explosion", {"pos": centro, "z": z, "radio": radio_area})
	for e in enemigos:
		if not e.vivo():
			continue
		var dist := Vector2(e.x, e.y).distance_to(centro)
		var dano := CombatGeometry.dano_area(dano_base, dist, radio_area)
		if dano > 0.0 and CombatGeometry.hay_linea_vista(mundo, centro,
				z, Vector2(e.x, e.y), e.z + e.defn["altura"] * 0.6):
			danar_enemigo(e, dano, fuente)
	for d in destructibles.duplicate():
		if not d.vivo():
			continue
		var dist_d := Vector2(d.x, d.y).distance_to(centro)
		var dano_d := CombatGeometry.dano_area(dano_base, dist_d,
			radio_area)
		if dano_d > 0.0 and CombatGeometry.hay_linea_vista(mundo,
				centro, z, Vector2(d.x, d.y),
				d.z + d.altura * 0.6):
			danar_destructible(d, dano_d, fuente)
	var dist_j := pos_jugador().distance_to(centro)
	var dano_j := CombatGeometry.dano_area(dano_base, dist_j, radio_area)
	if dano_j > 0.0 and CombatGeometry.hay_linea_vista(mundo, centro, z,
			pos_jugador(), ojo_jugador()):
		danar_jugador(dano_j, fuente, centro)


# ---------------------------------------------------------------- armas
func _puede_disparar() -> bool:
	if arma_estado != "reposo" or muerto:
		return false
	var defn: Dictionary = WeaponCatalog.ARMAS[arma_actual]
	if defn["municion"] != "":
		if defn["cargador"] > 0:
			return cargadores[arma_actual] > 0
		if arma_actual == "incensario":
			return municion["aceite"] >= \
				WeaponCatalog.ACEITE_POR_SEGUNDO * VeloConstants.DT
		return municion[defn["municion"]] > 0
	return true


func _iniciar_recarga() -> bool:
	var defn: Dictionary = WeaponCatalog.ARMAS[arma_actual]
	if defn["cargador"] <= 0 or arma_estado != "reposo":
		return false
	if cargadores[arma_actual] >= defn["cargador"]:
		return false
	if municion[defn["municion"]] <= 0:
		return false
	arma_estado = "recargando"
	arma_temporizador = maxi(1, int(round(defn["recarga_ticks"]
		* modificadores["recarga_mult"])))
	_evento("recarga_inicio", {"arma": arma_actual})
	return true


func _completar_recarga() -> void:
	var defn: Dictionary = WeaponCatalog.ARMAS[arma_actual]
	var falta: int = defn["cargador"] - cargadores[arma_actual]
	var carga: int = mini(falta, int(municion[defn["municion"]]))
	cargadores[arma_actual] += carga
	municion[defn["municion"]] -= carga
	_evento("recarga_fin", {"arma": arma_actual})


func _cambiar_arma(destino: String) -> bool:
	if not WeaponCatalog.ARMAS.has(destino) \
			or not armas.get(destino, false):
		return false
	if destino == arma_actual and arma_pendiente == "":
		return false
	if arma_estado == "bajando" or arma_estado == "subiendo":
		arma_pendiente = destino
		return true
	arma_estado = "bajando"
	arma_temporizador = VeloConstants.CAMBIO_ARMA_TICKS / 2
	arma_pendiente = destino
	_evento("arma_baja", {"arma": arma_actual})
	return true


func _disparar(yaw: float, pitch: float) -> void:
	var nombre := arma_actual
	var defn: Dictionary = WeaponCatalog.ARMAS[nombre]
	var origen := pos_jugador()
	var ojo := ojo_jugador()
	if defn["tipo"] != "chorro":
		disparos += defn["perdigones"] \
			if defn["tipo"] == "hitscan" else 1
	_evento("disparo", {"arma": nombre, "pos": origen})
	if defn["radio_alerta"] > 0.0:
		hacer_ruido(origen, defn["radio_alerta"])
	if defn["cargador"] > 0:
		cargadores[nombre] -= 1
	elif defn["municion"] != "" and nombre != "incensario":
		municion[defn["municion"]] -= 1
	match defn["tipo"]:
		"cuerpo_a_cuerpo":
			var alcance: float = defn["alcance"] \
				+ modificadores["alcance_daga_extra"]
			var mejor: Variant = null
			var mejor_dist: float = alcance
			# blancos: enemigos y destructibles de jefe (huevos
			# y cristales se rompen también a daga)
			var blancos: Array = []
			for e in enemigos_vivos():
				blancos.append([e, e.defn["radio"],
					e.defn["altura"]])
			for d in _destructibles_vivos():
				blancos.append([d, d.radio, d.altura])
			for blanco in blancos:
				var e: Variant = blanco[0]
				var dist := Vector2(e.x, e.y).distance_to(origen)
				if dist > alcance + blanco[1]:
					continue
				if absf(e.z - jugador.z) > 1.6:
					continue  # cuervo/Vharok en vuelo: no llega
				var ang := atan2(e.y - origen.y, e.x - origen.x)
				var dif := absf(wrapf(ang - yaw, -PI, PI))
				if dif > deg_to_rad(50.0):
					continue
				if dist < mejor_dist and CombatGeometry.hay_linea_vista(
						mundo, origen, ojo, Vector2(e.x, e.y),
						e.z + blanco[2] * 0.6):
					mejor = e
					mejor_dist = dist
			if mejor != null:
				impactos += 1
				var dano_daga := rng.rango(defn["dano_min"],
					defn["dano_max"])
				if mejor is Destructible:
					danar_destructible(mejor, dano_daga, nombre)
				else:
					danar_enemigo(mejor, dano_daga, nombre)
				if not (mejor is Destructible) and mejor.vivo() \
						and modificadores["daga_veneno_dps"] > 0.0:
					mejor.veneno_dps = maxf(mejor.veneno_dps,
						modificadores["daga_veneno_dps"])
					mejor.veneno_ticks = maxi(mejor.veneno_ticks,
						int(modificadores["daga_veneno_ticks"]))
					_evento("enemigo_envenenado", {"id": mejor.id,
						"dps": mejor.veneno_dps,
						"duracion_ticks": mejor.veneno_ticks})
			else:
				_evento("impacto_aire", {"arma": nombre})
		"hitscan":
			var dispersion: float = defn["dispersion_grados"] \
				* modificadores["dispersion_mult"]
			for _i in defn["perdigones"]:
				var desvio_yaw := deg_to_rad(rng.rango(
					-dispersion, dispersion))
				var desvio_pitch := deg_to_rad(rng.rango(
					-dispersion, dispersion)) * 0.6
				_hitscan(yaw + desvio_yaw, pitch + desvio_pitch,
					defn, nombre)
		"proyectil":
			var direccion := Vector2(cos(yaw), sin(yaw))
			var p := Proyectil.new()
			p.x = origen.x + direccion.x * 0.5
			p.y = origen.y + direccion.y * 0.5
			p.z = ojo - 0.1
			p.dx = direccion.x
			p.dy = direccion.y
			p.pendiente_z = tan(pitch)
			p.velocidad = defn["velocidad_proyectil"]
			p.dano = defn["dano_max"]
			p.radio_area = defn["radio_area"]
			p.del_jugador = true
			p.tipo = nombre
			proyectiles.append(p)
		"chorro":
			municion["aceite"] = maxf(0.0, municion["aceite"]
				- WeaponCatalog.ACEITE_POR_SEGUNDO * VeloConstants.DT)
			var blancos: Array = []
			for e in enemigos_vivos():
				blancos.append([e, e.defn["radio"],
					e.defn["altura"]])
			for d in _destructibles_vivos():
				blancos.append([d, d.radio, d.altura])
			for blanco in blancos:
				var e: Variant = blanco[0]
				var dist := Vector2(e.x, e.y).distance_to(origen)
				if dist > defn["alcance"] + blanco[1]:
					continue
				var ang := atan2(e.y - origen.y, e.x - origen.x)
				var dif := absf(wrapf(ang - yaw, -PI, PI))
				if dif > deg_to_rad(defn["dispersion_grados"]):
					continue
				if CombatGeometry.hay_linea_vista(mundo, origen, ojo,
						Vector2(e.x, e.y),
						e.z + blanco[2] * 0.6):
					# el chorro no cuenta para la precisión
					if e is Destructible:
						danar_destructible(e, defn["dano_max"]
							* VeloConstants.DT, nombre)
					else:
						danar_enemigo(e, defn["dano_max"]
							* VeloConstants.DT, nombre)
	if nombre != "incensario":
		arma_estado = "disparando"
		arma_temporizador = defn["cadencia_ticks"]


func _hitscan(yaw: float, pitch: float, defn: Dictionary,
		nombre: String) -> void:
	var origen := pos_jugador()
	var ojo := ojo_jugador()
	var direccion := Vector2(cos(yaw), sin(yaw))
	var pendiente := tan(pitch)
	var t_pared := CombatGeometry.distancia_pared(mundo, origen,
		direccion, ojo, pendiente, defn["alcance"])
	var limite: float = t_pared if t_pared >= 0.0 else defn["alcance"]
	var mejor: Variant = null
	var mejor_t := limite
	var blancos: Array = []
	for e in enemigos_vivos():
		blancos.append([e, e.defn["radio"], e.defn["altura"]])
	for d in _destructibles_vivos():
		blancos.append([d, d.radio, d.altura])
	for blanco in blancos:
		var e: Variant = blanco[0]
		var r := Vector2(e.x - origen.x, e.y - origen.y)
		var t := r.dot(direccion)
		if t <= 0.0 or t > mejor_t:
			continue
		var perp := absf(r.x * direccion.y - r.y * direccion.x)
		if perp > blanco[1]:
			continue
		var z := ojo + pendiente * t
		if z >= e.z - 0.1 and z <= e.z + blanco[2]:
			mejor = e
			mejor_t = t
	if mejor != null:
		impactos += 1
		var dano := rng.rango(defn["dano_min"], defn["dano_max"])
		if nombre == "escopeta":
			dano *= modificadores["dano_escopeta_mult"]
		if mejor is Destructible:
			_evento("impacto_destructible", {"id": mejor.id,
				"pos": Vector2(mejor.x, mejor.y)})
			danar_destructible(mejor, dano, nombre)
		else:
			_evento("impacto_enemigo", {"id": mejor.id,
				"pos": Vector2(mejor.x, mejor.y)})
			danar_enemigo(mejor, dano, nombre)
	elif t_pared >= 0.0:
		_evento("impacto_pared", {
			"pos": origen + direccion * t_pared,
			"z": ojo + pendiente * t_pared})


# -------------------------------------------------------------- enemigos
func _ve_al_jugador(e: Enemigo) -> bool:
	if muerto:
		return false
	var delta := pos_jugador() - Vector2(e.x, e.y)
	var dist := delta.length()
	if dist > VeloConstants.RANGO_VISTA \
			* modificadores["rango_vista_mult"]:
		return false
	if dist > 1.2:
		var ang := atan2(delta.y, delta.x)
		var dif := absf(wrapf(ang - e.yaw, -PI, PI))
		if dif > deg_to_rad(VeloConstants.CONO_VISTA_GRADOS / 2.0):
			return false
	return CombatGeometry.hay_linea_vista(mundo, Vector2(e.x, e.y),
		e.z + e.defn["altura"] * 0.85, pos_jugador(), ojo_jugador())


func _mover_enemigo(e: Enemigo, destino: Vector2,
		velocidad: float) -> void:
	var delta := destino - Vector2(e.x, e.y)
	var dist := delta.length()
	if dist < 1e-6:
		return
	var paso := minf(dist, velocidad * VeloConstants.DT)
	var volando := e.altura_vuelo > 0.05
	var nueva := mundo.mover_circulo(Vector2(e.x, e.y),
		delta / dist * paso, e.defn["radio"], e.z, not volando)
	for otro in enemigos:
		if otro == e or not otro.vivo():
			continue
		if absf(e.z - otro.z) > 1.2:
			continue  # el cuervo en vuelo pasa por encima
		var d := nueva - Vector2(otro.x, otro.y)
		var dist_o := d.length()
		var minimo: float = e.defn["radio"] + otro.defn["radio"]
		if dist_o > 1e-9 and dist_o < minimo:
			nueva = Vector2(otro.x, otro.y) + d / dist_o * minimo
	if e.altura_vuelo <= 1.0:
		var dj := nueva - pos_jugador()
		var dist_j := dj.length()
		var minimo_j: float = e.defn["radio"] \
			+ VeloConstants.PLAYER_RADIUS
		if dist_j > 1e-9 and dist_j < minimo_j:
			nueva = pos_jugador() + dj / dist_j * minimo_j
	nueva = mundo.mover_circulo(Vector2(e.x, e.y),
		nueva - Vector2(e.x, e.y), e.defn["radio"], e.z, not volando)
	e.x = nueva.x
	e.y = nueva.y
	var sector := mundo.sector_en(nueva)
	if sector >= 0:
		e.sector = sector
		var suelo := mundo.suelo_en(sector)
		if e.defn["altura_vuelo"] > 0.0:
			e.z = suelo + e.altura_vuelo
		elif absf(suelo - e.z) <= VeloConstants.STEP_HEIGHT:
			e.z = suelo


## Cantor normal: 1 vez por enemigo. Cantor Mayor: hasta
## resurreccion_max (2) por enemigo de su arena.
func _resurreccion_max(cantor: Enemigo) -> int:
	if cantor.es_jefe:
		return int(_params_enemigo(cantor).get(
			"resurreccion_max",
			EnemyCatalog.RESURRECCION_MAX_POR_ENEMIGO))
	return EnemyCatalog.RESURRECCION_MAX_POR_ENEMIGO


## Caído elegible más cercano dentro del alcance del canto, con
## línea de vista. Nunca un jefe; el cantor normal nunca resucita
## a otro cantor, el Cantor Mayor sí a cantores normales de su
## arena. Tope por enemigo: _resurreccion_max.
func _cadaver_resucitable(cantor: Enemigo) -> Enemigo:
	var mejor: Enemigo = null
	var mejor_dist: float = cantor.defn["alcance_ataque"]
	var maximo := _resurreccion_max(cantor)
	for otro in enemigos:
		if otro.vivo() or otro.es_jefe:
			continue
		if cantor.tipo == "cantor" and otro.tipo == "cantor":
			continue
		if otro.veces_resucitado >= maximo:
			continue
		var dist := Vector2(otro.x, otro.y).distance_to(
			Vector2(cantor.x, cantor.y))
		if dist <= mejor_dist and CombatGeometry.hay_linea_vista(
				mundo, Vector2(cantor.x, cantor.y),
				cantor.z + cantor.defn["altura"] * 0.85,
				Vector2(otro.x, otro.y), otro.z + 0.5):
			mejor = otro
			mejor_dist = dist
	return mejor


func _tick_veneno_enemigo(e: Enemigo) -> void:
	if e.veneno_ticks <= 0 or not e.vivo():
		return
	e.veneno_ticks -= 1
	e.veneno_acumulado += e.veneno_dps * VeloConstants.DT
	if e.veneno_acumulado >= 1.0 - 1e-9 or e.veneno_ticks == 0:
		var dano := e.veneno_acumulado
		e.veneno_acumulado = 0.0
		danar_enemigo(e, dano, "filo_ceniza", true)
	if e.veneno_ticks == 0:
		e.veneno_dps = 0.0


## Picado del cuervo: vuela al punto donde estaba el jugador al
## empezar (esquivable), desciende a 0,6 m y golpea 12
## (x dificultad) si pasa a 1,0 m del jugador ya bajo.
func _tick_picado(e: Enemigo) -> void:
	e.ticks_picado += 1
	var suelo := mundo.suelo_en(e.sector)
	e.altura_vuelo = maxf(EnemyCatalog.CUERVO_ALTURA_PICADO,
		e.altura_vuelo
		- EnemyCatalog.CUERVO_DESCENSO_PICADO_POR_SEGUNDO
		* VeloConstants.DT)
	e.z = suelo + e.altura_vuelo
	_mover_enemigo(e, e.objetivo_picado, e.defn["velocidad_picado"])
	var dist_j := pos_jugador().distance_to(Vector2(e.x, e.y))
	var dist_obj := e.objetivo_picado.distance_to(Vector2(e.x, e.y))
	var impacto := dist_j \
		<= EnemyCatalog.CUERVO_PICADO_RADIO_IMPACTO \
		and e.altura_vuelo <= 1.4 and not muerto
	if impacto or dist_obj < 0.5 \
			or e.ticks_picado >= EnemyCatalog.CUERVO_PICADO_MAX_TICKS:
		if impacto:
			_evento("cuervo_picado_impacta", {"id": e.id})
			danar_jugador(e.defn["dano"] * _dif["dano_enemigo_mult"],
				e.tipo, Vector2(e.x, e.y))
		else:
			_evento("cuervo_picado_falla", {"id": e.id})
		e.modo_vuelo = "recuperacion"
		e.enfriamiento = _enfriamiento_escalado(e)


## Ciclo de Vharok: suelo (vulnerable a daga) -> despegue
## (2,5 m/s) -> vuelo a altura_vuelo (3,2 m: la daga no lo
## alcanza, aliento en cono) -> aterrizaje (3,0 m/s) -> suelo.
## Duraciones de vuelo/suelo por fase; si la fase cambia a
## mitad de ciclo, la cuenta en curso se respeta.
func _tick_vuelo_vharok(e: Enemigo) -> void:
	var params := _params_enemigo(e)
	var suelo := mundo.suelo_en(e.sector)
	match e.modo_vuelo:
		"suelo":
			e.ticks_modo -= 1
			if e.ticks_modo <= 0:
				e.modo_vuelo = "despegue"
				_evento("jefe_despega", {"id": e.id,
					"jefe": e.tipo, "fase": e.fase_jefe})
		"despegue":
			e.altura_vuelo = minf(e.defn["altura_vuelo"],
				e.altura_vuelo + 2.5 * VeloConstants.DT)
			if e.altura_vuelo >= e.defn["altura_vuelo"] - 1e-9:
				e.modo_vuelo = "vuelo"
				e.ticks_modo = params["vuelo_ticks"]
				_evento("jefe_en_vuelo", {"id": e.id,
					"jefe": e.tipo, "altura": e.altura_vuelo})
		"vuelo":
			e.ticks_modo -= 1
			if e.ticks_modo <= 0:
				e.modo_vuelo = "aterrizaje"
				_evento("jefe_inicia_aterrizaje", {"id": e.id,
					"jefe": e.tipo, "fase": e.fase_jefe})
		"aterrizaje":
			e.altura_vuelo = maxf(0.0, e.altura_vuelo
				- 3.0 * VeloConstants.DT)
			if e.altura_vuelo <= 0.0:
				e.modo_vuelo = "suelo"
				e.ticks_modo = params["suelo_ticks"]
				_evento("jefe_aterriza", {"id": e.id,
					"jefe": e.tipo, "fase": e.fase_jefe})
	e.z = suelo + e.altura_vuelo


func _tick_enemigo(e: Enemigo) -> void:
	if e.flash_dano > 0:
		e.flash_dano -= 1
	if not e.vivo():
		return
	_tick_veneno_enemigo(e)
	if not e.vivo():
		return
	if e.enfriamiento > 0:
		e.enfriamiento -= 1
	var dist_j := pos_jugador().distance_to(Vector2(e.x, e.y))
	var ve := _ve_al_jugador(e)
	if e.estado == "dormido":
		if ve:
			_despertar(e, "vista")
		return
	if ve:
		e.ultima_pos_jugador = pos_jugador()
		e.tiene_ultima_pos = true
		e.yaw = atan2(jugador.y - e.y, jugador.x - e.x)
	# Fase 5: la Madre pone huevos con ritmo de fase mientras
	# está despierta (también atacando o en dolor)
	if e.tipo == "madre_aranas":
		e.ticks_huevo -= 1
		if e.ticks_huevo <= 0:
			var params_m := _params_enemigo(e)
			e.ticks_huevo = params_m["huevo_cada_ticks"]
			if _destructibles_vivos("huevo").size() \
					< int(params_m["max_huevos"]):
				_poner_huevo(e)
	# cuervo: despega al despertar y mantiene altura de vuelo.
	# Vharok tiene su propio ciclo suelo/vuelo.
	if e.defn["altura_vuelo"] > 0.0 and e.modo_vuelo != "picado" \
			and e.tipo != "vharok_heraldo":
		if e.modo_vuelo == "reposo":
			e.modo_vuelo = "vuelo"
		var objetivo_altura: float = e.defn["altura_vuelo"]
		if e.altura_vuelo < objetivo_altura:
			e.altura_vuelo = minf(objetivo_altura, e.altura_vuelo
				+ EnemyCatalog.CUERVO_SUBIDA_POR_SEGUNDO
				* VeloConstants.DT)
		e.z = mundo.suelo_en(e.sector) + e.altura_vuelo
		if e.modo_vuelo == "recuperacion" \
				and e.altura_vuelo >= objetivo_altura - 1e-9:
			e.modo_vuelo = "vuelo"
	match e.estado:
		"alerta", "dolor":
			e.temporizador -= 1
			if e.temporizador <= 0:
				e.estado = "persecucion"
			return
		"ataque":
			e.temporizador -= 1
			if e.temporizador > 0:
				return
			_resolver_ataque(e, dist_j, ve)
			e.estado = "persecucion"
			if e.modo_vuelo != "picado":
				e.enfriamiento = _enfriamiento_escalado(e)
			return
	# persecución
	if e.modo_vuelo == "picado":
		_tick_picado(e)
		return
	if e.tipo == "vharok_heraldo":
		_tick_vuelo_vharok(e)
	var objetivo := e.ultima_pos_jugador if e.tiene_ultima_pos \
		else pos_jugador()
	var alcance: float = e.defn["alcance_ataque"]
	var params := _params_enemigo(e)
	var puede_atacar := false
	if e.defn["ataque"] == "proyectil":
		puede_atacar = ve and dist_j <= alcance and e.enfriamiento <= 0
	elif e.defn["ataque"] == "resurreccion":
		var cadaver: Enemigo = _cadaver_resucitable(e) \
				if e.enfriamiento <= 0 else null
		if cadaver != null and not muerto:
			e.estado = "ataque"
			e.temporizador = params["preparacion_ticks"]
			e.objetivo_resurreccion = cadaver.id
			_evento("cantor_prepara_resurreccion", {"id": e.id,
				"objetivo": cadaver.id})
			if e.es_jefe:
				_evento("jefe_prepara_resurreccion",
					{"id": e.id, "jefe": e.tipo,
					"fase": e.fase_jefe, "objetivo": cadaver.id})
			_evento("enemigo_prepara_ataque", {"id": e.id,
				"enemigo": e.tipo})
			return
	elif e.defn["ataque"] == "veneno_area":
		# Madre: escupe veneno en área sobre el punto donde está
		# el jugador al telegrafiar (esquivable saliendo del
		# radio antes de que caiga)
		puede_atacar = ve and dist_j <= alcance \
			and e.enfriamiento <= 0
	elif e.defn["ataque"] == "aliento":
		# Vharok: en vuelo aliento en cono a distancia; en el
		# suelo golpe de área cuerpo a cuerpo
		if e.modo_vuelo == "vuelo":
			puede_atacar = ve and e.enfriamiento <= 0 \
				and dist_j <= params["aliento_alcance"]
		elif e.modo_vuelo == "suelo":
			puede_atacar = ve and e.enfriamiento <= 0 and dist_j \
				<= alcance + VeloConstants.PLAYER_RADIUS
	elif e.defn["ataque"] == "picado":
		puede_atacar = ve and e.enfriamiento <= 0 \
			and dist_j >= 2.5 and dist_j <= alcance \
			and e.altura_vuelo >= 1.8 and e.modo_vuelo == "vuelo"
	else:
		puede_atacar = dist_j <= alcance + VeloConstants.PLAYER_RADIUS \
			and e.enfriamiento <= 0 and ve
	if puede_atacar and not muerto:
		e.estado = "ataque"
		e.temporizador = params["preparacion_ticks"]
		_evento("enemigo_prepara_ataque", {"id": e.id,
			"enemigo": e.tipo})
		if e.tipo == "cuervo":
			_evento("cuervo_prepara_picado", {"id": e.id})
		if e.es_jefe:
			var radio_tel: float = alcance + 0.6
			if e.defn["ataque"] == "veneno_area":
				e.objetivo_ataque = pos_jugador()
				radio_tel = params["radio_veneno"]
				_evento("jefe_prepara_veneno", {"id": e.id,
					"jefe": e.tipo, "fase": e.fase_jefe,
					"pos": e.objetivo_ataque, "radio": radio_tel,
					"preparacion_ticks":
						params["preparacion_ticks"]})
			elif e.defn["ataque"] == "aliento" \
					and e.modo_vuelo == "vuelo":
				e.objetivo_ataque = pos_jugador()
				e.direccion_ataque = atan2(jugador.y - e.y,
					jugador.x - e.x)
				radio_tel = params["aliento_alcance"]
				_evento("jefe_prepara_aliento", {"id": e.id,
					"jefe": e.tipo, "fase": e.fase_jefe,
					"pos": e.objetivo_ataque,
					"direccion": e.direccion_ataque,
					"cono_grados": params["aliento_cono_grados"],
					"alcance": radio_tel,
					"preparacion_ticks":
						params["preparacion_ticks"]})
			_evento("jefe_prepara_golpe", {"id": e.id, "jefe": e.tipo,
				"fase": e.fase_jefe, "radio": radio_tel})
		return
	if e.tipo == "vharok_heraldo" and e.modo_vuelo in \
			["despegue", "aterrizaje"]:
		return  # sube/baja en vertical, sin desplazamiento
	var velocidad: float = params["velocidad"] * _dif["velocidad_mult"]
	if e.tipo == "vharok_heraldo" and e.modo_vuelo == "vuelo":
		velocidad = params["velocidad_vuelo"] \
			* _dif["velocidad_mult"]
	if ve and e.tipo == "brumol" and dist_j > 3.0 and dist_j < 11.0:
		velocidad *= 1.45
	if ve and e.tipo == "sombraulla" and dist_j > 2.5 and dist_j < 6.5:
		velocidad *= 1.6
	# el cantor se acerca a caídos resucitables aunque el jugador
	# esté lejos; si no hay, mantiene su distancia ideal
	if e.tipo in ["cantor", "cantor_mayor"] and e.enfriamiento <= 0:
		var cercano: Enemigo = null
		var dist_c := EnemyCatalog.RESURRECCION_BUSQUEDA_RADIO
		var maximo := _resurreccion_max(e)
		for otro in enemigos:
			if otro.vivo() or otro.es_jefe:
				continue
			if e.tipo == "cantor" and otro.tipo == "cantor":
				continue
			if otro.veces_resucitado >= maximo:
				continue
			var d := Vector2(otro.x, otro.y).distance_to(
				Vector2(e.x, e.y))
			if d < dist_c:
				cercano = otro
				dist_c = d
		if cercano != null and dist_c > alcance:
			_mover_enemigo(e, Vector2(cercano.x, cercano.y), velocidad)
			return
	var ideal: float = e.defn["distancia_ideal"]
	if ideal > 0.0 and ve and dist_j < ideal - 1.5:
		_mover_enemigo(e, Vector2(2.0 * e.x - jugador.x,
			2.0 * e.y - jugador.y), velocidad)
		return
	if ideal > 0.0 and ve and dist_j <= ideal + 1.0:
		return
	var destino := objetivo
	if e.tipo == "vharok_heraldo" and e.modo_vuelo == "vuelo" \
			and ve and dist_j < 6.5:
		# en vuelo no se pega al jugador: retrocede para
		# mantener el cono del aliento a distancia
		destino = Vector2(2.0 * e.x - jugador.x,
			2.0 * e.y - jugador.y)
		_mover_enemigo(e, destino, velocidad)
		return
	if e.defn["altura_vuelo"] > 0.0:
		destino = objetivo  # el cuervo vuela directo, sin rejilla
	elif not ve or dist_j > 2.0:
		e.ticks_ruta -= 1
		if e.ticks_ruta <= 0 or e.ruta.is_empty():
			e.ruta = CombatGeometry.buscar_ruta(
				compilado["navegacion"], Vector2(e.x, e.y), objetivo)
			e.ticks_ruta = 30
		while not e.ruta.is_empty() and Vector2(e.x, e.y).distance_to(
				e.ruta[0]) < 0.35:
			e.ruta.pop_front()
		if not e.ruta.is_empty():
			destino = e.ruta[0]
	_mover_enemigo(e, destino, velocidad)


func _resolver_ataque(e: Enemigo, dist_j: float, ve: bool) -> void:
	if muerto:
		return
	var mult: float = _dif["dano_enemigo_mult"]
	match e.defn["ataque"]:
		"proyectil":
			if not ve:
				return
			var z: float = e.z + e.defn["altura"] * 0.8
			var delta := pos_jugador() - Vector2(e.x, e.y)
			var dist := maxf(0.1, delta.length())
			var direccion := delta / dist
			var p := Proyectil.new()
			p.x = e.x
			p.y = e.y
			p.z = z
			p.dx = direccion.x
			p.dy = direccion.y
			p.pendiente_z = (ojo_jugador() - 0.3 - z) / dist
			p.velocidad = e.defn["velocidad_proyectil"]
			p.dano = e.defn["dano"] * mult
			p.radio_area = 0.0
			p.del_jugador = false
			p.tipo = e.tipo
			proyectiles.append(p)
			_evento("enemigo_dispara", {"id": e.id, "enemigo": e.tipo})
		"area":
			_evento("golpe_area", {"id": e.id,
				"pos": Vector2(e.x, e.y),
				"radio": e.defn["alcance_ataque"] + 0.6})
			if dist_j <= e.defn["alcance_ataque"] + 0.6 and ve:
				danar_jugador(_params_enemigo(e)["dano"] * mult,
					e.tipo, Vector2(e.x, e.y))
		"veneno_area":
			var params := _params_enemigo(e)
			var objetivo := e.objetivo_ataque \
				if e.objetivo_ataque != Vector2.INF \
				else pos_jugador()
			e.objetivo_ataque = Vector2.INF
			var dist_obj := pos_jugador().distance_to(objetivo)
			var impacta: bool = dist_obj <= params["radio_veneno"] and ve
			_evento("veneno_area", {"id": e.id, "pos": objetivo,
				"radio": params["radio_veneno"],
				"impacta": impacta})
			if impacta:
				danar_jugador(params["dano"] * mult, e.tipo,
					Vector2(e.x, e.y))
				aplicar_veneno_jugador(params["veneno_dps"] * mult,
					int(params["veneno_ticks"]), e.tipo)
		"aliento":
			var params := _params_enemigo(e)
			if e.modo_vuelo == "suelo":
				_evento("golpe_area", {"id": e.id,
					"pos": Vector2(e.x, e.y),
					"radio": e.defn["alcance_ataque"] + 0.6})
				if dist_j <= e.defn["alcance_ataque"] + 0.6 and ve:
					danar_jugador(params["dano"] * mult, e.tipo,
						Vector2(e.x, e.y))
			else:
				var ang := atan2(jugador.y - e.y, jugador.x - e.x)
				var dif := absf(wrapf(ang - e.direccion_ataque,
					-PI, PI))
				var impacta: bool = ve \
					and dist_j <= params["aliento_alcance"] \
					and dif <= deg_to_rad(
						params["aliento_cono_grados"] / 2.0)
				_evento("aliento", {"id": e.id,
					"direccion": e.direccion_ataque,
					"cono_grados": params["aliento_cono_grados"],
					"alcance": params["aliento_alcance"],
					"impacta": impacta})
				if impacta:
					danar_jugador(params["aliento_dano"] * mult,
						e.tipo, Vector2(e.x, e.y))
			e.objetivo_ataque = Vector2.INF
		"veneno":
			if dist_j <= e.defn["alcance_ataque"] \
					+ VeloConstants.PLAYER_RADIUS + 0.4 and ve:
				aplicar_veneno_jugador(e.defn["veneno_dps"] * mult,
					int(e.defn["veneno_ticks"]), e.tipo)
			else:
				_evento("enemigo_falla", {"id": e.id})
		"resurreccion":
			var objetivo: Enemigo = null
			for o in enemigos:
				if o.id == e.objetivo_resurreccion:
					objetivo = o
			e.objetivo_resurreccion = -1
			if objetivo == null or objetivo.vivo() or objetivo.es_jefe \
					or (e.tipo == "cantor"
						and objetivo.tipo == "cantor") \
					or objetivo.veces_resucitado \
					>= _resurreccion_max(e) \
					or Vector2(objetivo.x, objetivo.y).distance_to(
						Vector2(e.x, e.y)) \
					> e.defn["alcance_ataque"] + 2.0:
				_evento("cantor_resurreccion_falla", {"id": e.id})
				return
			objetivo.estado = "persecucion"
			objetivo.vida = objetivo.defn["vida"] \
				* EnemyCatalog.RESURRECCION_VIDA_FRACCION
			objetivo.veces_resucitado += 1
			objetivo.enfriamiento = 60
			objetivo.ultima_pos_jugador = pos_jugador()
			objetivo.tiene_ultima_pos = true
			objetivo.muerto_tick = -1
			eliminados = maxi(0, eliminados - 1)
			_evento("enemigo_resucita", {"id": objetivo.id,
				"enemigo": objetivo.tipo, "por": e.id,
				"vida": objetivo.vida})
		"picado":
			e.modo_vuelo = "picado"
			e.ticks_picado = 0
			e.objetivo_picado = pos_jugador()
			_evento("cuervo_picado_inicio", {"id": e.id,
				"objetivo": e.objetivo_picado})
		_:
			if dist_j <= e.defn["alcance_ataque"] \
					+ VeloConstants.PLAYER_RADIUS + 0.4 and ve:
				danar_jugador(e.defn["dano"] * mult, e.tipo,
					Vector2(e.x, e.y))
			else:
				_evento("enemigo_falla", {"id": e.id})


# ----------------------------------------------------------- proyectiles
func _tick_proyectiles() -> void:
	for p in proyectiles:
		if not p.vivo:
			continue
		var paso: float = p.velocidad * VeloConstants.DT
		var direccion := Vector2(p.dx, p.dy)
		var t_pared := CombatGeometry.distancia_pared(mundo,
			Vector2(p.x, p.y), direccion, p.z, p.pendiente_z, paso)
		var impacto_t := -1.0
		var impacto_enemigo: Variant = null
		var impacto_jugador := false
		if p.del_jugador:
			var blancos: Array = []
			for e in enemigos_vivos():
				blancos.append([e, e.defn["radio"],
					e.defn["altura"]])
			for d in _destructibles_vivos():
				blancos.append([d, d.radio, d.altura])
			for blanco in blancos:
				var e: Variant = blanco[0]
				var r := Vector2(e.x - p.x, e.y - p.y)
				var t := r.dot(direccion)
				if t < 0.0 or t > paso:
					continue
				var perp := absf(r.x * p.dy - r.y * p.dx)
				var z: float = p.z + p.pendiente_z * t
				if perp <= blanco[1] + 0.15 \
						and z >= e.z - 0.1 \
						and z <= e.z + blanco[2]:
					if impacto_t < 0.0 or t < impacto_t:
						impacto_t = t
						impacto_enemigo = e
		elif not muerto:
			var r := pos_jugador() - Vector2(p.x, p.y)
			var t := r.dot(direccion)
			if t >= 0.0 and t <= paso:
				var perp := absf(r.x * p.dy - r.y * p.dx)
				var z: float = p.z + p.pendiente_z * t
				if perp <= VeloConstants.PLAYER_RADIUS + 0.1 \
						and z >= jugador.z - 0.1 \
						and z <= jugador.z + VeloConstants.PLAYER_HEIGHT:
					impacto_t = t
					impacto_jugador = true
		if impacto_t >= 0.0 and (t_pared < 0.0 or impacto_t <= t_pared):
			var centro := Vector2(p.x, p.y) + direccion * impacto_t
			var cz: float = p.z + p.pendiente_z * impacto_t
			p.vivo = false
			if p.radio_area > 0.0:
				_explosion(centro, cz, p.dano, p.radio_area, p.tipo)
			elif impacto_jugador:
				danar_jugador(p.dano, p.tipo, Vector2(p.x, p.y))
			elif impacto_enemigo is Destructible:
				impactos += 1
				danar_destructible(impacto_enemigo, p.dano, p.tipo)
			else:
				impactos += 1
				danar_enemigo(impacto_enemigo, p.dano, p.tipo)
			continue
		if t_pared >= 0.0:
			var centro := Vector2(p.x, p.y) + direccion * t_pared
			var cz: float = p.z + p.pendiente_z * t_pared
			p.vivo = false
			if p.radio_area > 0.0:
				_explosion(centro, cz, p.dano, p.radio_area, p.tipo)
			else:
				_evento("impacto_pared", {"pos": centro, "z": cz})
			continue
		p.x += p.dx * paso
		p.y += p.dy * paso
		p.z += p.pendiente_z * paso
		var sector := mundo.sector_en(Vector2(p.x, p.y))
		if sector < 0 or p.z < mundo.suelo_en(sector) \
				or p.z > mundo.techo_en(sector):
			p.vivo = false
			if p.radio_area > 0.0:
				_explosion(Vector2(p.x, p.y), p.z, p.dano,
					p.radio_area, p.tipo)
	var vivos: Array = []
	for p in proyectiles:
		if p.vivo:
			vivos.append(p)
	proyectiles = vivos


# ------------------------------------------------------------- recogidas
func _tick_recogidas() -> void:
	if muerto:
		return
	for r in recogidas:
		if r.recogida:
			continue
		if Vector2(r.x, r.y).distance_to(pos_jugador()) \
				> VeloConstants.RADIO_RECOGIDA \
				* modificadores["radio_recogida_mult"]:
			continue
		var clase: String = RECOGIDAS[r.tipo][0]
		var valor: Variant = RECOGIDAS[r.tipo][1]
		var aceptada := false
		if clase == "vida":
			if vida < vida_max:
				vida = minf(vida_max, vida + valor)
				aceptada = true
		elif clase == "armadura_cuero" or clase == "armadura_placas":
			var tipo := clase.trim_prefix("armadura_")
			if armadura < valor or (tipo == "placas" \
					and tipo_armadura != "placas"):
				tipo_armadura = tipo
				armadura = maxf(armadura, valor)
				aceptada = true
		elif clase == "arma":
			if not armas[valor]:
				armas[valor] = true
				var mun: String = MUNICION_AL_RECOGER_ARMA[valor][0]
				var cantidad: int = MUNICION_AL_RECOGER_ARMA[valor][1]
				municion[mun] = mini(_municion_max(mun),
					int(municion[mun]) + cantidad)
				aceptada = true
		elif clase == "sigilo":
			if not sigilos.has(valor):
				sigilos.append(valor)
				aceptada = true
		else:
			if municion[clase] < _municion_max(clase):
				municion[clase] = mini(_municion_max(clase),
					int(municion[clase]) + int(valor))
				aceptada = true
		if aceptada:
			r.recogida = true
			recogidas_obtenidas += 1
			_evento("recogida", {"recogida": r.tipo,
				"pos": Vector2(r.x, r.y)})


# ------------------------------------------------------------------ tick
## Entrada: adelante, lateral, yaw, pitch, saltar, usar, disparar
## (mantenido), recargar, cambiar_a (arma o "").
## Daño de suelo, secreto al entrar y aplastamiento del jugador;
## enemigos que pisan un móvil van con su suelo y un techo trampa
## también los aplasta.
func _tick_especiales_sector() -> void:
	if muerto or nivel_completado:
		return
	var sector: Dictionary = mundo.nivel["sectores"][jugador.sector]
	var esp: String = sector["especial"]
	if esp == "secreto" and not secretos_encontrados.has(jugador.sector):
		secretos_encontrados[jugador.sector] = true
		_evento("secreto_encontrado", {"sector": jugador.sector,
			"encontrados": secretos_encontrados.size(),
			"total": secretos_total})
	if esp in ["dano_5", "dano_10", "dano_20"] and jugador.en_suelo:
		_dano_sector_acumulado += float(esp.substr(5)) * VeloConstants.DT
		if _dano_sector_acumulado >= 1.0:
			var dano := _dano_sector_acumulado
			_dano_sector_acumulado = 0.0
			danar_jugador(dano, "suelo_danino")
	var hueco := mundo.techo_en(jugador.sector) \
		- mundo.suelo_en(jugador.sector)
	if hueco < VeloConstants.PLAYER_HEIGHT and jugador.en_suelo:
		_aplastado_acumulado += VeloConstants.DANO_APLASTAMIENTO \
			* VeloConstants.DT
		if _aplastado_acumulado >= 1.0:
			var dano := _aplastado_acumulado
			_aplastado_acumulado = 0.0
			danar_jugador(dano, "aplastamiento")
	for e in enemigos:
		if not e.vivo():
			continue
		var suelo := mundo.suelo_en(e.sector)
		if e.altura_vuelo > 0.05:
			e.z = suelo + e.altura_vuelo
			continue  # en vuelo no lo aplasta el techo trampa
		if mundo.moviles.has(e.sector):
			e.z = suelo
		if mundo.techo_en(e.sector) - suelo < e.defn["altura"]:
			danar_enemigo(e,
				VeloConstants.DANO_APLASTAMIENTO * VeloConstants.DT,
				"aplastamiento", true)


## Ojo del Vigía / explorador: secretos cercanos suenan.
func _tick_secretos_cercanos() -> void:
	var radio: float = modificadores["secretos_radio"]
	if radio <= 0.0 or muerto:
		return
	for entrada in _secretos_pos:
		var sector: int = entrada[0]
		if secretos_encontrados.has(sector):
			continue
		var dist: float = entrada[1].distance_to(pos_jugador())
		if dist > radio:
			continue
		var ultimo: int = _secreto_ultimo_aviso.get(sector, -1000000000)
		if tick_count - ultimo >= int(ProgressionCatalog.EFECTOS[
				"secretos_evento_enfriamiento_ticks"]):
			_secreto_ultimo_aviso[sector] = tick_count
			_evento("secreto_cercano", {"sector": sector,
				"distancia": dist})


## Estadísticas de fin de nivel (diseño §7).
func estadisticas() -> Dictionary:
	var total_enemigos := enemigos.size()
	return {
		"tiempo_s": tick_count / 60.0,
		"eliminados": eliminados,
		"enemigos_total": total_enemigos,
		"eliminados_pct": 100.0 * eliminados / total_enemigos
			if total_enemigos > 0 else 100.0,
		"secretos": secretos_encontrados.size(),
		"secretos_total": secretos_total,
		"secretos_pct": 100.0 * secretos_encontrados.size()
			/ secretos_total if secretos_total > 0 else 100.0,
		"recogidas": mini(recogidas_obtenidas, recogidas_iniciales),
		"recogidas_total": recogidas_iniciales,
		"precision_pct": 100.0 * impactos / disparos
			if disparos > 0 else 0.0,
		"vida": vida, "armadura": armadura,
		"dano_recibido": dano_recibido,
		"municion": municion.duplicate(),
		"salida_secreta": salida_secreta,
		"muerto": muerto,
		"dificultad": dificultad,
		"jefe": jefe_actual,
	}


func tick(entrada: Dictionary) -> Array:
	eventos = []
	if nivel_completado:
		return eventos
	tick_count += 1
	if _jefe != null and not _jefe_anunciado:
		_jefe_anunciado = true
		_evento("jefe_aparece", {"id": _jefe.id, "jefe": _jefe.tipo,
			"nombre": _jefe.defn["nombre"], "vida": _jefe.vida,
			"vida_max": _jefe.defn["vida"], "fase": 1})
	mundo.sigilos_jugador = sigilos.duplicate()
	var yaw: float = entrada.get("yaw", jugador.yaw)
	var pitch: float = entrada.get("pitch", 0.0)
	if muerto:
		# el mundo sigue vivo aunque el Vigía haya caído
		mundo.tick_especiales(jugador.sector)
	if not muerto:
		jugador.tick(entrada.get("adelante", 0.0),
			entrada.get("lateral", 0.0), yaw,
			entrada.get("saltar", false), entrada.get("usar", false))
		# velo ligero: desplazamiento extra exacto sobre el
		# movimiento base (la velocidad máxima vive en PlayerSim;
		# el impulso respeta paredes)
		var mult_vel: float = modificadores["velocidad_mult"]
		if mult_vel > 1.0 and jugador.en_suelo:
			var f := clampf(entrada.get("adelante", 0.0), -1.0, 1.0)
			var s := clampf(entrada.get("lateral", 0.0), -1.0, 1.0)
			var mag := sqrt(f * f + s * s)
			if mag > 1e-9:
				f /= mag
				s /= mag
				var extra := Vector2(
					cos(yaw) * f + sin(yaw) * s,
					sin(yaw) * f - cos(yaw) * s) \
					* VeloConstants.MAX_SPEED_FORWARD \
					* (mult_vel - 1.0) * VeloConstants.DT
				var nueva := mundo.mover_circulo(
					Vector2(jugador.x, jugador.y), extra,
					VeloConstants.PLAYER_RADIUS, jugador.z, true)
				jugador.x = nueva.x
				jugador.y = nueva.y
				var sector := mundo.sector_en(nueva)
				if sector >= 0:
					jugador.sector = sector
					mundo.visitados[sector] = true
	if arma_estado in ["disparando", "recargando", "bajando", "subiendo"]:
		arma_temporizador -= 1
		if arma_temporizador <= 0:
			match arma_estado:
				"recargando":
					_completar_recarga()
					arma_estado = "reposo"
				"bajando":
					arma_actual = arma_pendiente
					arma_pendiente = ""
					arma_estado = "subiendo"
					arma_temporizador = VeloConstants.CAMBIO_ARMA_TICKS \
						- VeloConstants.CAMBIO_ARMA_TICKS / 2
					_evento("arma_sube", {"arma": arma_actual})
				"subiendo":
					if arma_pendiente != "" \
							and arma_pendiente != arma_actual:
						# cambio pedido durante la subida: no se
						# pierde, baja hacia el arma encolada
						arma_estado = "bajando"
						arma_temporizador = \
							VeloConstants.CAMBIO_ARMA_TICKS / 2
						_evento("arma_baja", {"arma": arma_actual})
					else:
						arma_estado = "reposo"
						arma_pendiente = ""
				_:
					arma_estado = "reposo"
					arma_pendiente = ""
	var cambiar: String = entrada.get("cambiar_a", "")
	if cambiar != "":
		_cambiar_arma(cambiar)
	if entrada.get("recargar", false):
		_iniciar_recarga()
	if entrada.get("disparar", false):
		if _puede_disparar():
			_disparar(yaw, pitch)
		elif arma_estado == "reposo" \
				and WeaponCatalog.ARMAS[arma_actual]["cargador"] > 0 \
				and cargadores[arma_actual] <= 0:
			_iniciar_recarga()
	for e in enemigos.duplicate():
		_tick_enemigo(e)
	_tick_destructibles()
	_tick_veneno_jugador()
	_tick_escudo()
	_tick_secretos_cercanos()
	_tick_proyectiles()
	_tick_recogidas()
	_tick_especiales_sector()
	for e in mundo.eventos_pendientes:
		var evento: Dictionary = {"tick": tick_count}
		for clave in e:
			evento[clave] = e[clave]
		eventos.append(evento)
		if e["tipo"] == "salida" and not muerto:
			nivel_completado = true
			salida_secreta = e["secreta"]
			_evento("nivel_completado", {"secreta": salida_secreta,
				"estadisticas": estadisticas()})
	mundo.eventos_pendientes = []
	_actualizar_jefe_actual()
	return eventos


# ------------------------------------------- guardado (Fase 5)
## Snapshot completo y restaurable de la sim en mitad de nivel:
## solo tipos JSON (Dictionary/Array/String/bool/número/null),
## claves String. Restaurar sobre una sim recién construida con el
## mismo nivel compilado, dificultad y progresión deja el estado
## exacto: guardar + cargar + seguir = no haber guardado (prueba
## reina en el espejo Python). Espejo: estado_guardable() y
## restaurar_estado() en velo_combate.py.

func _v2a(v: Vector2) -> Variant:
	if is_finite(v.x) and is_finite(v.y):
		return [v.x, v.y]
	return null


func _a_v2(datos: Variant, defecto: Vector2) -> Vector2:
	if datos is Array and (datos as Array).size() == 2:
		return Vector2(float(datos[0]), float(datos[1]))
	return defecto


func _claves_int(datos: Variant) -> Dictionary:
	var salida: Dictionary = {}
	if datos is Dictionary:
		for clave in datos:
			salida[int(clave)] = datos[clave]
	return salida


func estado_guardable() -> Dictionary:
	var enemigos_d: Array = []
	for e in enemigos:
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
	for d in destructibles:
		destructibles_d.append({
			"id": d.id, "tipo": d.tipo, "x": d.x, "y": d.y,
			"z": d.z, "sector": d.sector, "vida": d.vida,
			"vida_max": d.vida_max, "radio": d.radio,
			"altura": d.altura, "temporizador": d.temporizador,
			"jefe_id": d.jefe_id, "flash_dano": d.flash_dano})
	var proyectiles_d: Array = []
	for p in proyectiles:
		proyectiles_d.append({
			"x": p.x, "y": p.y, "z": p.z, "dx": p.dx, "dy": p.dy,
			"pendiente_z": p.pendiente_z,
			"velocidad": p.velocidad, "dano": p.dano,
			"radio_area": p.radio_area,
			"del_jugador": p.del_jugador, "tipo": p.tipo,
			"vivo": p.vivo})
	var recogidas_d: Array = []
	for r in recogidas:
		recogidas_d.append({"tipo": r.tipo, "x": r.x, "y": r.y,
			"recogida": r.recogida})
	var puertas_d: Dictionary = {}
	for sector_idx in mundo.puertas:
		var puerta: DoorSim = mundo.puertas[sector_idx]
		puertas_d[str(sector_idx)] = {
			"techo": puerta.techo, "estado": puerta.estado,
			"temporizador": puerta.temporizador,
			"modo_cierre": puerta.modo_cierre,
			"permanente": puerta.permanente}
	var moviles_d: Dictionary = {}
	for sector_idx in mundo.moviles:
		var movil: SectorMovil = mundo.moviles[sector_idx]
		moviles_d[str(sector_idx)] = {
			"suelo": movil.suelo, "techo": movil.techo,
			"estado": movil.estado,
			"destino_suelo": movil.destino_suelo,
			"destino_techo": movil.destino_techo,
			"temporizador": movil.temporizador,
			"direccion": movil.direccion}
	var paredes_d: Dictionary = {}
	for linedef_idx in mundo.paredes_secretas:
		paredes_d[str(linedef_idx)] = \
			mundo.paredes_secretas[linedef_idx]
	var visitados_d: Array = []
	for sector_idx in mundo.visitados:
		visitados_d.append(int(sector_idx))
	var secreto_aviso_d: Dictionary = {}
	for sector_idx in _secreto_ultimo_aviso:
		secreto_aviso_d[str(sector_idx)] = \
			int(_secreto_ultimo_aviso[sector_idx])
	var secretos_d: Array = []
	for sector_idx in secretos_encontrados:
		secretos_d.append(int(sector_idx))
	return {
		"version_snapshot": 1,
		"tick_count": tick_count, "rng_estado": rng.estado,
		"jugador": {"x": jugador.x, "y": jugador.y, "z": jugador.z,
			"vx": jugador.vx, "vy": jugador.vy, "vz": jugador.vz,
			"yaw": jugador.yaw, "sector": jugador.sector,
			"en_suelo": jugador.en_suelo,
			"ultima_caida": jugador.ultima_caida,
			"tick_count": jugador.tick_count},
		"vida": vida, "armadura": armadura,
		"tipo_armadura": tipo_armadura,
		"municion": municion.duplicate(),
		"armas": armas.duplicate(), "arma_actual": arma_actual,
		"arma_estado": arma_estado,
		"arma_temporizador": arma_temporizador,
		"arma_pendiente": arma_pendiente,
		"cargadores": cargadores.duplicate(),
		"sigilos": sigilos.duplicate(),
		"enemigos": enemigos_d,
		"destructibles": destructibles_d,
		"proyectiles": proyectiles_d,
		"recogidas": recogidas_d,
		"muerto": muerto, "completado": completado,
		"disparos": disparos, "impactos": impactos,
		"eliminados": eliminados,
		"nivel_completado": nivel_completado,
		"salida_secreta": salida_secreta,
		"secretos_encontrados": secretos_d,
		"recogidas_obtenidas": recogidas_obtenidas,
		"dano_recibido": dano_recibido,
		"dano_sector_acumulado": _dano_sector_acumulado,
		"aplastado_acumulado": _aplastado_acumulado,
		"escudo": escudo,
		"segundo_aliento_disponible": segundo_aliento_disponible,
		"veneno_ticks": veneno_ticks, "veneno_dps": veneno_dps,
		"veneno_acumulado": _veneno_acumulado,
		"ticks_sin_dano": _ticks_sin_dano,
		"secreto_ultimo_aviso": secreto_aviso_d,
		"jefe_id": _jefe.id if _jefe != null else -1,
		"jefe_anunciado": _jefe_anunciado,
		"siguiente_id": _siguiente_id,
		"mundo": {"puertas": puertas_d, "moviles": moviles_d,
			"paredes_secretas": paredes_d,
			"visitados": visitados_d,
			"sigilos_jugador": mundo.sigilos_jugador.duplicate(),
			"tick_count": mundo.tick_count}}


func restaurar_estado(datos: Dictionary) -> bool:
	if int(datos.get("version_snapshot", 0)) != 1:
		return false
	tick_count = int(datos["tick_count"])
	rng.estado = int(datos["rng_estado"]) & 0xFFFFFFFF
	if rng.estado == 0:
		rng.estado = 0x9E3779B9
	var j: Dictionary = datos["jugador"]
	jugador.x = float(j["x"])
	jugador.y = float(j["y"])
	jugador.z = float(j["z"])
	jugador.vx = float(j["vx"])
	jugador.vy = float(j["vy"])
	jugador.vz = float(j["vz"])
	jugador.yaw = float(j["yaw"])
	jugador.sector = int(j["sector"])
	jugador.en_suelo = bool(j["en_suelo"])
	jugador.ultima_caida = float(j["ultima_caida"])
	jugador.tick_count = int(j["tick_count"])
	jugador._z_max_caida = jugador.z
	vida = float(datos["vida"])
	armadura = float(datos["armadura"])
	tipo_armadura = String(datos["tipo_armadura"])
	municion = (datos["municion"] as Dictionary).duplicate()
	for clave in municion:
		# aceite es continuo (consumo por segundo): no truncar
		municion[clave] = float(municion[clave]) \
			if clave == "aceite" else int(municion[clave])
	armas = (datos["armas"] as Dictionary).duplicate()
	arma_actual = String(datos["arma_actual"])
	arma_estado = String(datos["arma_estado"])
	arma_temporizador = int(datos["arma_temporizador"])
	arma_pendiente = String(datos["arma_pendiente"])
	cargadores = (datos["cargadores"] as Dictionary).duplicate()
	for clave in cargadores:
		cargadores[clave] = int(cargadores[clave])
	sigilos = (datos["sigilos"] as Array).duplicate()
	enemigos = []
	_jefe = null
	for ed in datos["enemigos"]:
		var e := Enemigo.new()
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
		enemigos.append(e)
		if e.es_jefe:
			_jefe = e
	destructibles = []
	for dd in datos["destructibles"]:
		var d := Destructible.new()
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
		destructibles.append(d)
	proyectiles = []
	for pd in datos["proyectiles"]:
		var p := Proyectil.new()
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
		proyectiles.append(p)
	recogidas = []
	for rd in datos["recogidas"]:
		var r := Recogida.new()
		r.tipo = String(rd["tipo"])
		r.x = float(rd["x"])
		r.y = float(rd["y"])
		r.recogida = bool(rd["recogida"])
		recogidas.append(r)
	muerto = bool(datos["muerto"])
	completado = bool(datos["completado"])
	disparos = int(datos["disparos"])
	impactos = int(datos["impactos"])
	eliminados = int(datos["eliminados"])
	nivel_completado = bool(datos["nivel_completado"])
	salida_secreta = bool(datos["salida_secreta"])
	secretos_encontrados = {}
	for sector_idx in datos["secretos_encontrados"]:
		secretos_encontrados[int(sector_idx)] = true
	recogidas_obtenidas = int(datos["recogidas_obtenidas"])
	dano_recibido = float(datos["dano_recibido"])
	_dano_sector_acumulado = float(datos["dano_sector_acumulado"])
	_aplastado_acumulado = float(datos["aplastado_acumulado"])
	escudo = float(datos["escudo"])
	segundo_aliento_disponible = \
		bool(datos["segundo_aliento_disponible"])
	veneno_ticks = int(datos["veneno_ticks"])
	veneno_dps = float(datos["veneno_dps"])
	_veneno_acumulado = float(datos["veneno_acumulado"])
	_ticks_sin_dano = int(datos["ticks_sin_dano"])
	_secreto_ultimo_aviso = {}
	for clave in datos.get("secreto_ultimo_aviso", {}):
		_secreto_ultimo_aviso[int(clave)] = \
			int(datos["secreto_ultimo_aviso"][clave])
	_jefe_anunciado = bool(datos["jefe_anunciado"])
	_siguiente_id = int(datos["siguiente_id"])
	var mundo_d: Dictionary = datos["mundo"]
	for clave in mundo_d["puertas"]:
		var sector_idx := int(clave)
		if mundo.puertas.has(sector_idx):
			var puerta: DoorSim = mundo.puertas[sector_idx]
			var pd2: Dictionary = mundo_d["puertas"][clave]
			puerta.techo = float(pd2["techo"])
			puerta.estado = String(pd2["estado"])
			puerta.temporizador = float(pd2["temporizador"])
			puerta.modo_cierre = bool(pd2["modo_cierre"])
			puerta.permanente = bool(pd2["permanente"])
	for clave in mundo_d["moviles"]:
		var sector_idx := int(clave)
		if mundo.moviles.has(sector_idx):
			var movil: SectorMovil = mundo.moviles[sector_idx]
			var md: Dictionary = mundo_d["moviles"][clave]
			movil.suelo = float(md["suelo"])
			movil.techo = float(md["techo"])
			movil.estado = String(md["estado"])
			movil.destino_suelo = float(md["destino_suelo"])
			movil.destino_techo = float(md["destino_techo"])
			movil.temporizador = float(md["temporizador"])
			movil.direccion = int(md["direccion"])
	mundo.paredes_secretas = {}
	for clave in mundo_d["paredes_secretas"]:
		mundo.paredes_secretas[int(clave)] = \
			float(mundo_d["paredes_secretas"][clave])
	mundo.visitados = {}
	for sector_idx in mundo_d["visitados"]:
		mundo.visitados[int(sector_idx)] = true
	mundo.sigilos_jugador = \
		(mundo_d["sigilos_jugador"] as Array).duplicate()
	mundo.tick_count = int(mundo_d["tick_count"])
	mundo.eventos_pendientes = []
	eventos = []
	_actualizar_jefe_actual()
	return true
