class_name ProgressionCatalog
extends RefCounted
## Progresión entre niveles (diseño §8-9, Fase 4): 12 cartas
## (próximo nivel), 8 reliquias permanentes, dificultades y
## elección determinista 1 de 3. Estado serializable:
## {"cartas_activas": [...], "reliquias": [...]}. Las cartas se
## aplican al entrar en el nivel siguiente y quedan consumidas
## para el posterior; las reliquias no se repiten.
## Corona solo se selecciona con el desbloqueo persistente del
## perfil (campaña completada en Verdugo).
## Espejo: velo_progresion.py; constantes idénticas.



# Dificultades (diseño §9): daño enemigo x0,7/1/1,3/1,6;
# reaccion_ticks tras despertar, velocidad_mult en
# persecución (no en el picado) y enfriamiento_mult
# entre ataques (redondeado, mínimo 1). La preparación
# telegrafiada no se acorta: debe ser legible.

const DIFICULTADES: Dictionary = {
	"novicio": {"nombre": "Novicio", "dano_enemigo_mult": 0.5, "reaccion_ticks": 45, "velocidad_mult": 0.85, "enfriamiento_mult": 1.7, "fraccion_enemigos": 0.4},
	"vigia": {"nombre": "Vigía", "dano_enemigo_mult": 0.7, "reaccion_ticks": 36, "velocidad_mult": 0.9, "enfriamiento_mult": 1.4, "fraccion_enemigos": 0.55},
	"verdugo": {"nombre": "Verdugo", "dano_enemigo_mult": 1.0, "reaccion_ticks": 18, "velocidad_mult": 1.0, "enfriamiento_mult": 1.0, "fraccion_enemigos": 0.75},
	"corona": {"nombre": "Corona", "dano_enemigo_mult": 1.4, "reaccion_ticks": 12, "velocidad_mult": 1.1, "enfriamiento_mult": 0.85, "fraccion_enemigos": 1.0},
}

const DIFICULTAD_DEFECTO: String = "vigia"

const CARTAS: Dictionary = {
	"escopeta_consagrada": {"nombre": "Escopeta consagrada", "rareza": "comun", "duracion": "proximo_nivel", "max_apilado": 2, "descripcion": "+25 % de daño de escopeta el próximo nivel (apilable: ×1,5625 con dos)."},
	"pasos_silenciosos": {"nombre": "Pasos silenciosos", "rareza": "comun", "duracion": "proximo_nivel", "max_apilado": 2, "descripcion": "Radio de alerta de tus armas −50 % el próximo nivel (apilable: −75 % con dos)."},
	"piel_piedra": {"nombre": "Piel de piedra", "rareza": "comun", "duracion": "proximo_nivel", "max_apilado": 2, "descripcion": "+50 de armadura al empezar el próximo nivel (de cuero si no llevas otra; tope 100)."},
	"ojo_vigia": {"nombre": "Ojo del Vigía", "rareza": "rara", "duracion": "proximo_nivel", "max_apilado": 1, "descripcion": "Los secretos sin encontrar a 12 m o menos suenan el próximo nivel (cada 5 s por secreto)."},
	"manos_rapidas": {"nombre": "Manos rápidas", "rareza": "comun", "duracion": "proximo_nivel", "max_apilado": 2, "descripcion": "Recarga −30 % el próximo nivel (apilable: ×0,49 con dos)."},
	"sangre_vigia": {"nombre": "Sangre del Vigía", "rareza": "rara", "duracion": "proximo_nivel", "max_apilado": 2, "descripcion": "Vida máxima +25 y curación de 25 al empezar el próximo nivel (apilable)."},
	"bolsillos_hondos": {"nombre": "Bolsillos hondos", "rareza": "comun", "duracion": "proximo_nivel", "max_apilado": 2, "descripcion": "Munición máxima +50 % el próximo nivel y al empezarlo recibes 12 cartuchos, 24 virotes, 6 cristales, 50 de aceite y 2 núcleos por copia (con el nuevo tope)."},
	"filo_largo": {"nombre": "Filo largo", "rareza": "comun", "duracion": "proximo_nivel", "max_apilado": 2, "descripcion": "Alcance de la daga +0,7 m el próximo nivel (1,9 m a 2,6 m; 3,3 m con dos)."},
	"corazon_brasa": {"nombre": "Corazón de brasa", "rareza": "rara", "duracion": "proximo_nivel", "max_apilado": 2, "descripcion": "Resistencia: recibes −15 % de daño el próximo nivel (apilable: −30 % con dos)."},
	"velo_ligero": {"nombre": "Velo ligero", "rareza": "comun", "duracion": "proximo_nivel", "max_apilado": 2, "descripcion": "Velocidad de movimiento +12 % el próximo nivel (apilable: ×1,2544 con dos)."},
	"punteria_firme": {"nombre": "Puntería firme", "rareza": "rara", "duracion": "proximo_nivel", "max_apilado": 1, "descripcion": "Dispersión de la escopeta y la ballesta −50 % el próximo nivel."},
	"segundo_aliento": {"nombre": "Segundo aliento", "rareza": "epica", "duracion": "proximo_nivel", "max_apilado": 1, "descripcion": "Si caes el próximo nivel, revives una sola vez con 50 de vida y sin veneno."},
}

const RELIQUIAS: Dictionary = {
	"corazon_piedra": {"nombre": "Corazón de piedra", "rareza": "rara", "duracion": "permanente", "max_apilado": 1, "descripcion": "Vida máxima 125 (100 + 25) de forma permanente; las recogidas de vida curan hasta 125."},
	"filo_ceniza": {"nombre": "Filo de ceniza", "rareza": "rara", "duracion": "permanente", "max_apilado": 1, "descripcion": "La daga envenena: 4 de daño por segundo durante 3 s (12 en total), ignora la armadura del verdugo y se refresca al volver a golpear."},
	"campana_vigia": {"nombre": "Campana de vigía", "rareza": "rara", "duracion": "permanente", "max_apilado": 1, "descripcion": "Los enemigos dormidos se ven en el automapa."},
	"frasco_antiveneno": {"nombre": "Frasco antiveneno", "rareza": "comun", "duracion": "permanente", "max_apilado": 1, "descripcion": "Inmunidad al veneno: el veneno de la araña no se aplica."},
	"escudo_umbral": {"nombre": "Escudo del umbral", "rareza": "epica", "duracion": "permanente", "max_apilado": 1, "descripcion": "Escudo de 20 puntos que absorbe daño antes que la armadura (también veneno); se regenera a 5/s tras 5 s sin recibir daño."},
	"moneda_cuervo": {"nombre": "Moneda del cuervo", "rareza": "comun", "duracion": "permanente", "max_apilado": 1, "descripcion": "Probabilidad de botín de cada enemigo +25 puntos porcentuales (tope 100 %)."},
	"manto_ceniza": {"nombre": "Manto de ceniza", "rareza": "rara", "duracion": "permanente", "max_apilado": 1, "descripcion": "Sigilo: los enemigos te ven a −30 % de distancia (40 m a 28 m) y tardan 0,2 s más en reaccionar al despertar."},
	"ojo_explorador": {"nombre": "Ojo explorador", "rareza": "rara", "duracion": "permanente", "max_apilado": 1, "descripcion": "Radio de recogida ×2 (0,8 m a 1,6 m) y los secretos sin encontrar a 16 m o menos suenan."},
}

# Recompensa sustituta exacta sin reliquias nuevas.

const RECOMPENSA_SUSTITUTA: Dictionary = {
	"id": "bendicion_de_la_vigilia",
	"nombre": "Bendición de la Vigilia",
	"rareza": "rara",
	"duracion": "inmediata",
	"max_apilado": 99,
	"descripcion": "Sin reliquias nuevas: +50 de vida y +50 de armadura (de cuero si no llevas otra; topes vida máxima y 100) sobre el estado del jugador que entra en el próximo nivel.",
}

# Magnitudes exactas de los efectos (sim y UI).

const EFECTOS: Dictionary = {
	"escopeta_dano_mult_por_carta": 1.25,
	"radio_alerta_mult_por_carta": 0.5,
	"armadura_inicial_por_carta": 50.0,
	"secretos_radio_ojo_vigia": 12.0,
	"secretos_radio_ojo_explorador": 16.0,
	"secretos_evento_enfriamiento_ticks": 300,
	"recarga_mult_por_carta": 0.7,
	"vida_max_por_sangre": 25.0,
	"curacion_inicial_por_sangre": 25.0,
	"municion_max_mult_por_carta": 1.5,
	"municion_inicial_por_carta": {"cartuchos": 12, "virotes": 24, "cristales": 6, "aceite": 50, "nucleos": 2},
	"alcance_daga_extra_por_carta": 0.7,
	"resistencia_por_carta": 0.15,
	"velocidad_mult_por_carta": 1.12,
	"dispersion_mult_punteria": 0.5,
	"segundo_aliento_vida": 50.0,
	"vida_max_extra_corazon_piedra": 25.0,
	"daga_veneno_dps": 4.0,
	"daga_veneno_ticks": 180,
	"escudo_max": 20.0,
	"escudo_regen_por_segundo": 5.0,
	"escudo_regen_espera_ticks": 300,
	"prob_botin_extra_moneda": 0.25,
	"rango_vista_mult_manto": 0.7,
	"reaccion_extra_ticks_manto": 12,
	"radio_recogida_mult_explorador": 2.0,
	"sustituta_vida": 50.0,
	"sustituta_armadura": 50.0,
}



## Id desconocido -> vigia (contrato para UI: ids exactos).
static func dificultad_valida(dificultad: String) -> String:
	return dificultad if DIFICULTADES.has(dificultad) \
		else DIFICULTAD_DEFECTO


## Cosas con dificultades=[] aparecen en todas; si la lista no
## está vacía, solo en esas dificultades (diseño §9).
static func cosa_aparece(cosa: Dictionary, dificultad: String) -> bool:
	var lista: Array = cosa.get("dificultades", [])
	return lista.is_empty() or lista.has(dificultad)


## Reparte de forma uniforme y determinista la fracción de enemigos
## comunes de la dificultad. n = 1, 2, 3... por tipo de enemigo, así
## que cada tipo del nivel conserva al menos uno.
static func enemigo_presente(n: int, dificultad: String) -> bool:
	var fraccion := float(DIFICULTADES[dificultad_valida(dificultad)]
		["fraccion_enemigos"])
	return int(ceil(n * fraccion - 0.001)) \
		> int(ceil((n - 1) * fraccion - 0.001))


static func estado_inicial() -> Dictionary:
	return {"cartas_activas": [], "reliquias": []}


## Copia saneada: ids desconocidos fuera, topes de apilado
## respetados, reliquias sin repetir. Nunca muta la entrada.
static func normalizar_estado(estado: Dictionary) -> Dictionary:
	var cartas: Array = []
	var conteo: Dictionary = {}
	for cid in estado.get("cartas_activas", []):
		if CARTAS.has(cid) and int(conteo.get(cid, 0)) \
				< int(CARTAS[cid]["max_apilado"]):
			cartas.append(cid)
			conteo[cid] = int(conteo.get(cid, 0)) + 1
	var reliquias: Array = []
	for rid in estado.get("reliquias", []):
		if RELIQUIAS.has(rid) and not reliquias.has(rid):
			reliquias.append(rid)
	return {"cartas_activas": cartas, "reliquias": reliquias}


## Magnitudes exactas combinadas de cartas activas + reliquias.
## Es lo que la sim aplica y lo que la UI muestra.
static func modificadores(estado_in: Dictionary) -> Dictionary:
	var estado := normalizar_estado(estado_in)
	var cartas: Array = estado["cartas_activas"]
	var reliquias: Array = estado["reliquias"]
	var n := func(cid: String) -> int: return cartas.count(cid)
	var e: Dictionary = EFECTOS
	var secretos_radio := 0.0
	if n.call("ojo_vigia") > 0:
		secretos_radio = maxf(secretos_radio,
			e["secretos_radio_ojo_vigia"])
	if reliquias.has("ojo_explorador"):
		secretos_radio = maxf(secretos_radio,
			e["secretos_radio_ojo_explorador"])
	var vida_max: float = 100.0 \
		+ e["vida_max_por_sangre"] * n.call("sangre_vigia") \
		+ (e["vida_max_extra_corazon_piedra"]
			if reliquias.has("corazon_piedra") else 0.0)
	var municion_inicial: Dictionary = {}
	for tipo_mun in e["municion_inicial_por_carta"]:
		municion_inicial[tipo_mun] = \
			int(e["municion_inicial_por_carta"][tipo_mun]) \
			* n.call("bolsillos_hondos")
	return {
		"dano_escopeta_mult": pow(e["escopeta_dano_mult_por_carta"],
			n.call("escopeta_consagrada")),
		"radio_alerta_mult": pow(e["radio_alerta_mult_por_carta"],
			n.call("pasos_silenciosos")),
		"armadura_inicial_extra": e["armadura_inicial_por_carta"]
			* n.call("piel_piedra"),
		"secretos_radio": secretos_radio,
		"recarga_mult": pow(e["recarga_mult_por_carta"],
			n.call("manos_rapidas")),
		"vida_max": vida_max,
		"curacion_inicial": e["curacion_inicial_por_sangre"]
			* n.call("sangre_vigia"),
		"municion_max_mult": pow(e["municion_max_mult_por_carta"],
			n.call("bolsillos_hondos")),
		"municion_inicial": municion_inicial,
		"alcance_daga_extra": e["alcance_daga_extra_por_carta"]
			* n.call("filo_largo"),
		"resistencia": minf(0.6, e["resistencia_por_carta"]
			* n.call("corazon_brasa")),
		"velocidad_mult": pow(e["velocidad_mult_por_carta"],
			n.call("velo_ligero")),
		"dispersion_mult": e["dispersion_mult_punteria"]
			if n.call("punteria_firme") > 0 else 1.0,
		"segundo_aliento": n.call("segundo_aliento") > 0,
		"segundo_aliento_vida": e["segundo_aliento_vida"],
		"daga_veneno_dps": e["daga_veneno_dps"]
			if reliquias.has("filo_ceniza") else 0.0,
		"daga_veneno_ticks": e["daga_veneno_ticks"]
			if reliquias.has("filo_ceniza") else 0,
		"automapa_dormidos": reliquias.has("campana_vigia"),
		"inmunidad_veneno": reliquias.has("frasco_antiveneno"),
		"escudo_max": e["escudo_max"]
			if reliquias.has("escudo_umbral") else 0.0,
		"escudo_regen_por_segundo": e["escudo_regen_por_segundo"],
		"escudo_regen_espera_ticks": e["escudo_regen_espera_ticks"],
		"prob_botin_extra": e["prob_botin_extra_moneda"]
			if reliquias.has("moneda_cuervo") else 0.0,
		"rango_vista_mult": e["rango_vista_mult_manto"]
			if reliquias.has("manto_ceniza") else 1.0,
		"reaccion_extra_ticks": e["reaccion_extra_ticks_manto"]
			if reliquias.has("manto_ceniza") else 0,
		"radio_recogida_mult": e["radio_recogida_mult_explorador"]
			if reliquias.has("ojo_explorador") else 1.0,
	}


## Al entrar en un nivel las cartas quedan consumidas para el
## siguiente: devuelve [estado_sin_cartas, cartas_consumidas].
static func consumir_cartas(estado_in: Dictionary) -> Array:
	var estado := normalizar_estado(estado_in)
	return [{"cartas_activas": [],
		"reliquias": estado["reliquias"].duplicate()},
		estado["cartas_activas"].duplicate()]


static func _barajar(ids: Array, semilla: int, nivel: int,
		sal: int) -> Array:
	# Fisher-Yates determinista por semilla+nivel+sal (xorshift32)
	var rng := VeloRng.new((semilla & 0xFFFFFFFF) \
		^ ((nivel * 0x9E3779B9) & 0xFFFFFFFF) ^ sal)
	var lista := ids.duplicate()
	for i in range(lista.size() - 1, 0, -1):
		var j := mini(i, int(rng.uniforme() * (i + 1)))
		var tmp: Variant = lista[i]
		lista[i] = lista[j]
		lista[j] = tmp
	return lista


## 3 cartas distintas, deterministas por semilla+nivel, sin
## superar el tope de apilado con las ya activas. Si el mazo no
## llega a 3, se rellena con la recompensa sustituta (una vez).
static func ofrecer_cartas(semilla: int, nivel: int,
		estado_in: Dictionary = {}) -> Array:
	var estado := normalizar_estado(estado_in)
	var disponibles: Array = []
	for cid in CARTAS:
		if estado["cartas_activas"].count(cid) \
				< int(CARTAS[cid]["max_apilado"]):
			disponibles.append(cid)
	var oferta := _barajar(disponibles, semilla, nivel, 0xCA27A)
	oferta = oferta.slice(0, 3)
	if oferta.size() < 3:
		oferta.append(RECOMPENSA_SUSTITUTA["id"])
	return oferta


## 3 reliquias distintas que no posees, deterministas por
## semilla+nivel. Si quedan menos de 3, se completa con la
## recompensa sustituta; si no queda ninguna, solo la sustituta.
static func ofrecer_reliquias(semilla: int, nivel: int,
		estado_in: Dictionary = {}) -> Array:
	var estado := normalizar_estado(estado_in)
	var disponibles: Array = []
	for rid in RELIQUIAS:
		if not estado["reliquias"].has(rid):
			disponibles.append(rid)
	var oferta := _barajar(disponibles, semilla, nivel, 0x9E11C)
	oferta = oferta.slice(0, 3)
	if oferta.size() < 3:
		oferta.append(RECOMPENSA_SUSTITUTA["id"])
	return oferta


## Aplica la elección 1 de 3. Devuelve {"progresion": ...,
## "estado_jugador": ...}; el estado_jugador solo cambia con la
## recompensa sustituta (+50 vida y +50 armadura; si viene vacío
## se parte de vida 100 sin armadura). Id desconocido: devuelve
## {} sin tocar nada.
static func aplicar_eleccion(estado_in: Dictionary,
		eleccion_id: String,
		estado_jugador_in: Dictionary = {}) -> Dictionary:
	var estado := normalizar_estado(estado_in)
	var jugador := estado_jugador_in.duplicate()
	if CARTAS.has(eleccion_id):
		if estado["cartas_activas"].count(eleccion_id) \
				< int(CARTAS[eleccion_id]["max_apilado"]):
			estado["cartas_activas"].append(eleccion_id)
	elif RELIQUIAS.has(eleccion_id):
		if not estado["reliquias"].has(eleccion_id):
			estado["reliquias"].append(eleccion_id)
	elif eleccion_id == RECOMPENSA_SUSTITUTA["id"]:
		if jugador.is_empty():
			jugador = {"vida": 100.0, "armadura": 0.0,
				"tipo_armadura": ""}
		var vida_max: float = modificadores(estado)["vida_max"]
		jugador["vida"] = minf(vida_max,
			float(jugador.get("vida", 100.0))
			+ EFECTOS["sustituta_vida"])
		if String(jugador.get("tipo_armadura", "")) == "":
			jugador["tipo_armadura"] = "cuero"
		jugador["armadura"] = minf(100.0,
			float(jugador.get("armadura", 0.0))
			+ EFECTOS["sustituta_armadura"])
	else:
		return {}
	return {"progresion": estado, "estado_jugador": jugador}


## Tope de munición con bolsillos hondos (entero, suelo).
static func municion_maxima(base: int, mods: Dictionary) -> int:
	return int(floor(base * float(mods["municion_max_mult"])))

