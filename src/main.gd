extends Node3D
## Escena principal Fase 5: campaña completa (4 episodios x 5
## niveles + 4 secretos, 4 jefes), cartas/reliquias entre niveles
## y episodios, guardado versionado con autoguardado, perfil con
## desbloqueos y dificultad Corona, menús completos, opciones
## persistentes y audio adaptativo. La lógica pura (CombatSim)
## avanza a tick fijo; esta escena recoge entrada, interpola la
## cámara y presenta mundo, combate, HUD y automapa. Solo
## presentación/flujo: no decide reglas de combate ni progresión.
##
## Contrato Fase 4 (lógica en producción paralela, uso defensivo):
## CombatSim.new(compilado, semilla, dificultad, progresion,
## estado_jugador); sim.exportar_estado_jugador() -> Dictionary;
## sim.jefe_actual (Dictionary o null) y sim.modificadores se leen
## en el HUD con .get. ProgressionCatalog (CARTAS/RELIQUIAS,
## ofrecer_cartas/ofrecer_reliquias) se carga dinámicamente si existe
## para no romper el parseo mientras llega; si falta, hay datos y
## elección determinista de respaldo con los ids del contrato.
## progresion = {"cartas_activas": [...],
## "reliquias": [...]}; estado_jugador = {} en partida nueva o el
## dict exportado al salir del nivel anterior.

const NOMBRES_EPISODIO := {
	1: "La Catedral Hundida", 2: "Las Galerías del Velo",
	3: "El Coro Ahogado", 4: "La Corona Interior",
}
const NOMBRES_JEFE := {
	1: "El Portero de la Vigilia",
	2: "La Madre de Arañas del Velo",
	3: "El Cantor Mayor del Velo",
	4: "Vharok menor, Heraldo de la Corona",
}


static func rutas_episodio(episodio: int) -> Array:
	var rutas: Array = []
	for indice in 5:
		rutas.append("res://assets/levels/e%dm%d.json"
			% [episodio, indice + 1])
	return rutas


static func ruta_secreto(episodio: int) -> String:
	return "res://assets/levels/e%dsecreto.json" % episodio
const RUTA_ARENA := "res://assets/levels/arena_fase2.json"
const RUTA_E1M1 := "res://assets/levels/e1m1.json"
static var ruta_nivel := RUTA_E1M1
const SENSIBILIDAD := 0.0022
const SEMILLA_BASE := 20261224
const DIFICULTADES: Array[String] = [
	"novicio", "vigia", "verdugo", "corona"]
const NOMBRES_DIFICULTAD := {
	"novicio": "Novicio", "vigia": "Vigía",
	"verdugo": "Verdugo", "corona": "Corona",
}
const RUTAS_CATALOGO_PROGRESION: Array[String] = [
	"res://src/progression/progression_catalog.gd",
]
# Respaldo de presentación si el catálogo real aún no existe: ids del
# contrato, nombres/descripciones de docs/01 §8 donde existen y
# cualitativos en el resto (sin magnitudes inventadas).
const CARTAS_RESPALDO := {
	"escopeta_consagrada": {"nombre": "Escopeta consagrada",
		"descripcion": "+25 % de daño de escopeta el próximo nivel.",
		"rareza": "rara"},
	"pasos_silenciosos": {"nombre": "Pasos silenciosos",
		"descripcion": "Radio de alerta de tus armas −50 % el próximo nivel.",
		"rareza": "comun"},
	"piel_piedra": {"nombre": "Piel de piedra",
		"descripcion": "+50 de armadura al empezar el próximo nivel.",
		"rareza": "comun"},
	"ojo_vigia": {"nombre": "Ojo del Vigía",
		"descripcion": "Los secretos cercanos suenan el próximo nivel.",
		"rareza": "rara"},
	"manos_rapidas": {"nombre": "Manos rápidas",
		"descripcion": "Recarga −30 % el próximo nivel.",
		"rareza": "comun"},
	"sangre_vigia": {"nombre": "Sangre del Vigía",
		"descripcion": "Vida máxima +25 y curación de 25 el próximo nivel.",
		"rareza": "rara"},
	"bolsillos_hondos": {"nombre": "Bolsillos hondos",
		"descripcion": "Munición máxima +50 % y munición extra al empezar el próximo nivel.",
		"rareza": "comun"},
	"filo_largo": {"nombre": "Filo largo",
		"descripcion": "La daga alcanza más lejos el próximo nivel.",
		"rareza": "comun"},
	"corazon_brasa": {"nombre": "Corazón de brasa",
		"descripcion": "Recibes −15 % de daño el próximo nivel.",
		"rareza": "rara"},
	"velo_ligero": {"nombre": "Velo ligero",
		"descripcion": "Te mueves más rápido el próximo nivel.",
		"rareza": "comun"},
	"punteria_firme": {"nombre": "Puntería firme",
		"descripcion": "Menos dispersión al disparar el próximo nivel.",
		"rareza": "rara"},
	"segundo_aliento": {"nombre": "Segundo aliento",
		"descripcion": "Si caes el próximo nivel, revives una vez con 50 de vida.",
		"rareza": "epica"},
}
const RELIQUIAS_RESPALDO := {
	"corazon_piedra": {"nombre": "Corazón de piedra",
		"descripcion": "Vida máxima 125, permanente.", "rareza": "epica"},
	"filo_ceniza": {"nombre": "Filo de ceniza",
		"descripcion": "La daga envenena, permanente.", "rareza": "rara"},
	"campana_vigia": {"nombre": "Campana de vigía",
		"descripcion": "Enemigos dormidos visibles en el automapa.",
		"rareza": "rara"},
	"frasco_antiveneno": {"nombre": "Frasco antiveneno",
		"descripcion": "Inmunidad al veneno, permanente.",
		"rareza": "comun"},
	"escudo_umbral": {"nombre": "Escudo del umbral",
		"descripcion": "Escudo de 20 puntos que se regenera, permanente.",
		"rareza": "epica"},
	"moneda_cuervo": {"nombre": "Moneda del cuervo",
		"descripcion": "Los caídos dejan más botín, permanente.",
		"rareza": "rara"},
	"manto_ceniza": {"nombre": "Manto de ceniza",
		"descripcion": "Los enemigos te ven a −30 % de distancia, permanente.",
		"rareza": "rara"},
	"ojo_explorador": {"nombre": "Ojo explorador",
		"descripcion": "Radio de recogida ×2 y secretos cercanos audibles, permanente.",
		"rareza": "comun"},
}

enum Estado { MENU, JUGANDO, PAUSA, ELECCION, FIN }

var _sim: CombatSim
var _render: LevelRenderer
var _combate: CombatRenderer
var _camara: Camera3D
var _hud: Hud
var _estado: Estado = Estado.MENU
var _yaw := 0.0
var _pitch := 0.0
var _pos_prev := Vector3.ZERO
var _pos_actual := Vector3.ZERO
var _nombre_nivel := ""
var _usar_pendiente := false
var _saltar_pendiente := false
var _recargar_pendiente := false
var _cambiar_pendiente := ""
var _automapa_abierto := false
var _episodio := 1
var _nivel_num := 1
var _es_secreto := false
# Flujo de episodio
var _dificultad := "vigia"
var _indice_nivel := 0  # 0..4 dentro del episodio
var _en_secreto := false
var _retorno_secreto := 1  # índice al salir del secreto (5 = fin)
var _modo_arena := false
var _retorno_episodio: Dictionary = {}
var _cartas_activas: Array = []  # solo el nivel actual
var _reliquias: Array = []  # permanentes del episodio
var _historial_cartas: Array = []
var _entrada_estado: Dictionary = {}
var _entrada_cartas: Array = []
var _entrada_reliquias: Array = []
var _estado_salida: Dictionary = {}
var _destino_tras_eleccion := 1
var _jefe_derrotado := false
var _totales: Dictionary = {}
var _ultima_carga: Dictionary = {}
var _script_progresion: GDScript = null
var _datos_cache: Dictionary = {}
# Fase 5: campaña, perfil, guardado, ajustes y audio.
var _guardado: SaveManager
var _perfil: Dictionary = {}
var _ajustes: Dictionary = {}
var _pantalla_previa := "menu"  # menu | pausa (volver de subpantalla)
var _subpantalla_abierta := false  # campaña/ranuras/opciones/créditos
var _ticks_autoguardado := 0
var _musica_estado := ""
var _en_cadena_campana := true
var _sacudida := 0.0  # false si entró por selector suelto


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	get_tree().paused = false
	_camara = Camera3D.new()
	_camara.fov = 75.0
	_camara.near = 0.05
	_camara.far = 120.0
	add_child(_camara)
	# Brasa del Vigía: luz cálida cercana para que la arquitectura
	# inmediata se lea (Fase 6; antes suelo/techo casi negros).
	var brasa := OmniLight3D.new()
	brasa.light_color = Color(1.0, 0.72, 0.45)
	brasa.light_energy = 0.9
	brasa.omni_range = 8.5
	brasa.omni_attenuation = 1.15
	brasa.position = Vector3(0.25, -0.05, -0.35)
	_camara.add_child(brasa)
	var ambiente := WorldEnvironment.new()
	var entorno := Environment.new()
	entorno.background_mode = Environment.BG_COLOR
	entorno.background_color = Color(0.03, 0.03, 0.045)
	entorno.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	entorno.ambient_light_color = Color(0.44, 0.42, 0.50)
	entorno.ambient_light_energy = 0.80
	entorno.fog_enabled = true
	entorno.fog_light_color = Color(0.07, 0.06, 0.08)
	entorno.fog_density = 0.008
	entorno.adjustment_enabled = true
	entorno.adjustment_brightness = 1.06
	entorno.adjustment_contrast = 1.04
	entorno.adjustment_saturation = 1.08
	ambiente.environment = entorno
	add_child(ambiente)
	_hud = Hud.new()
	add_child(_hud)
	_hud.reanudar.connect(_reanudar)
	_hud.reiniciar.connect(_reintentar_nivel)
	_hud.arena.connect(_ir_a_arena)
	_hud.volver_episodio.connect(_volver_episodio)
	_hud.reiniciar_episodio.connect(
		func() -> void: _iniciar_episodio(_dificultad, _episodio))
	_hud.siguiente_episodio.connect(_siguiente_episodio)
	_hud.menu_principal.connect(_mostrar_menu)
	_hud.reintentar_carga.connect(_reintentar_carga)
	_hud.salir.connect(func() -> void: get_tree().quit())
	_hud.dificultad_elegida.connect(_on_dificultad_elegida)
	_hud.eleccion.connect(_on_eleccion)
	_hud.continuar_partida.connect(
		func() -> void: _cargar_de("autoguardado"))
	_hud.abrir_campana.connect(_abrir_campana)
	_hud.abrir_cargar.connect(
		func() -> void: _abrir_ranuras("cargar"))
	_hud.abrir_opciones.connect(_abrir_opciones)
	_hud.abrir_creditos.connect(_abrir_creditos)
	_hud.guardar_en.connect(_on_guardar_en)
	_hud.cargar_de.connect(_cargar_de)
	_hud.borrar_de.connect(_borrar_de)
	_hud.nivel_elegido.connect(_on_nivel_elegido)
	_hud.ajuste_cambiado.connect(_on_ajuste_cambiado)
	_hud.volver_pantalla.connect(_volver_pantalla)
	_hud.titulo_aceptado.connect(_mostrar_menu)
	_guardado = SaveManager.new()
	add_child(_guardado)
	var perfil_cargado := _guardado.cargar_perfil()
	_perfil = perfil_cargado.get("perfil",
		SaveManager.perfil_inicial())
	_dificultad = String(_perfil.get("ultima_dificultad", "vigia"))
	if _dificultad == "corona" and not bool(
			_perfil.get("corona_desbloqueada", false)):
		_dificultad = "vigia"
	var ajustes_cargados := _guardado.cargar_ajustes()
	_ajustes = ajustes_cargados.get("ajustes",
		SaveManager.ajustes_por_defecto())
	_aplicar_ajustes()
	_reiniciar_totales()
	# E1M1 preparado tras el título (oculto: el arte manda); si
	# aún no carga, el menú sigue usable y el error se muestra
	# al intentar empezar.
	_preparar_nivel(_params_nivel(0, false, false, {}, [], []))
	_mostrar_titulo()


func _params_nivel(indice: int, secreto: bool, arena: bool,
		estado_jugador: Dictionary, cartas: Array,
		reliquias: Array, episodio: int = 0) -> Dictionary:
	var ep := _episodio if episodio <= 0 else episodio
	var ruta: String = RUTA_ARENA if arena else (
		ruta_secreto(ep) if secreto else rutas_episodio(ep)[
			clampi(indice, 0, 4)])
	return {"ruta": ruta, "indice": indice, "secreto": secreto,
		"arena": arena, "episodio": ep,
		"estado": estado_jugador.duplicate(true),
		"cartas": cartas.duplicate(), "reliquias": reliquias.duplicate()}


func _semilla_nivel(indice: int, secreto: bool, arena: bool) -> int:
	return SEMILLA_BASE + _episodio * 100003 + indice * 101 \
		+ (7001 if secreto else 0) \
		+ (31337 if arena else 0) \
		+ DIFICULTADES.find(_dificultad) * 17


# ------------------------------------------------------------ carga

## Construye sim+render del nivel. No cambia el estado de flujo:
## quien llama decide menú/juego/error. Devuelve {ok, codigo, detalle}.
func _preparar_nivel(params: Dictionary) -> Dictionary:
	_ultima_carga = params.duplicate(true)
	var ruta: String = params["ruta"]
	if not FileAccess.file_exists(ruta):
		return {"ok": false, "codigo": "nivel_ausente",
			"detalle": "No existe el archivo del nivel %s."
				% ruta}
	var carga := LevelLoader.cargar_archivo(ruta)
	if not carga.get("ok", false):
		return {"ok": false, "codigo": String(carga.get("codigo", "?")),
			"detalle": String(carga.get("detalle", "Nivel rechazado."))}
	var compilacion := LevelCompiler.compilar(carga["nivel"])
	if not compilacion.get("ok", false):
		return {"ok": false,
			"codigo": String(compilacion.get("codigo", "?")),
			"detalle": String(compilacion.get("detalle",
				"Nivel no compila."))}
	var compilado: Dictionary = compilacion["compilado"]
	var nivel: Dictionary = carga["nivel"]
	_nombre_nivel = String(nivel.get("nombre",
		ruta.get_file().get_basename().to_upper()))
	_episodio = int(nivel.get("episodio",
		int(params.get("episodio", 1))))
	_nivel_num = int(nivel.get("nivel", int(params["indice"]) + 1))
	_es_secreto = bool(nivel.get("secreto", params["secreto"]))
	_indice_nivel = int(params["indice"])
	_en_secreto = bool(params["secreto"])
	_modo_arena = bool(params["arena"])
	_cartas_activas = (params["cartas"] as Array).duplicate()
	_reliquias = (params["reliquias"] as Array).duplicate()
	_entrada_estado = (params["estado"] as Dictionary).duplicate(true)
	_entrada_cartas = _cartas_activas.duplicate()
	_entrada_reliquias = _reliquias.duplicate()
	_jefe_derrotado = false
	ruta_nivel = ruta
	var progresion := {"cartas_activas": _cartas_activas.duplicate(),
		"reliquias": _reliquias.duplicate()}
	_sim = _crear_sim(compilado,
		_semilla_nivel(_indice_nivel, _en_secreto, _modo_arena),
		progresion, _entrada_estado.duplicate(true))
	if _render != null:
		_render.queue_free()
	if _combate != null:
		_combate.queue_free()
	_render = LevelRenderer.new()
	add_child(_render)
	_render.construir(compilado, _sim.mundo)
	_combate = CombatRenderer.new()
	add_child(_combate)
	_render.visible = _estado == Estado.JUGANDO
	_combate.visible = _estado == Estado.JUGANDO
	_yaw = _sim.jugador.yaw
	_pitch = 0.0
	_pos_actual = _pos_camara()
	_pos_prev = _pos_actual
	return {"ok": true, "codigo": "", "detalle": ""}


## CombatSim del contrato Fase 4 con 5 argumentos; si la lógica
## paralela aún expone la firma Fase 3, se construye con los que
## tenga y se fijan dificultad/progresión si existen propiedades.
func _crear_sim(compilado: Dictionary, semilla: int,
		progresion: Dictionary, estado_jugador: Dictionary) \
		-> CombatSim:
	var script: GDScript = load("res://src/combat/combat_sim.gd")
	var argumentos := 2
	if script != null:
		for metodo in script.get_script_method_list():
			if String(metodo.get("name", "")) == "_init":
				argumentos = (metodo.get("args", []) as Array).size()
	var sim: CombatSim
	if argumentos >= 5:
		sim = CombatSim.new(compilado, semilla, _dificultad,
			progresion, estado_jugador)
	elif argumentos == 4:
		sim = CombatSim.new(compilado, semilla, _dificultad, progresion)
	elif argumentos == 3:
		sim = CombatSim.new(compilado, semilla, _dificultad)
	else:
		sim = CombatSim.new(compilado, semilla)
	if argumentos < 5:
		_fijar_si_existe(sim, "dificultad", _dificultad)
		_fijar_si_existe(sim, "progresion", progresion)
		_fijar_si_existe(sim, "estado_jugador", estado_jugador)
	return sim


func _fijar_si_existe(objeto: Object, propiedad: String,
		valor: Variant) -> void:
	for definicion in objeto.get_property_list():
		if String(definicion.get("name", "")) == propiedad:
			objeto.set(propiedad, valor)
			return


func _exportar_estado() -> Dictionary:
	if _sim != null and _sim.has_method("exportar_estado_jugador"):
		var estado: Variant = _sim.call("exportar_estado_jugador")
		if estado is Dictionary:
			return (estado as Dictionary).duplicate(true)
	if _sim == null:
		return {}
	# Respaldo con la firma Fase 3: mismo contenido esperable.
	return {"vida": _sim.vida, "armadura": _sim.armadura,
		"tipo_armadura": _sim.tipo_armadura,
		"municion": _sim.municion.duplicate(),
		"armas": _sim.armas.duplicate(),
		"arma_actual": _sim.arma_actual,
		"sigilos": _sim.sigilos.duplicate()}


## Entrar a jugar un nivel; si la carga falla, pantalla de error con
## reintento (sin botones muertos) y el flujo queda donde estaba.
func _entrar_nivel(params: Dictionary) -> void:
	var resultado := _preparar_nivel(params)
	if not resultado["ok"]:
		_mostrar_error_carga(resultado)
		return
	_fijar_estado(Estado.JUGANDO)
	_hud.ocultar_pantallas()
	EventBus.level_started.emit(_episodio, _nivel_num, _es_secreto)
	_ticks_autoguardado = 0
	_musica("exploracion")
	if not _modo_arena:
		_autoguardar()
	# El nombre ya trae el código (E1M1 …): no duplicarlo.
	var prefijo := "Arena — " if _modo_arena else (
		"Nivel secreto — " if _en_secreto else "")
	_hud.mensaje(prefijo + _nombre_nivel, 3.0)


func _mostrar_error_carga(resultado: Dictionary) -> void:
	_fijar_estado(Estado.FIN)
	_hud.mostrar_fin("NIVEL NO DISPONIBLE",
		"%s\nCódigo: %s\n\nEl episodio no avanza ni se pierde: "
		% [resultado["detalle"], resultado["codigo"]]
		+ "reintenta la carga cuando el nivel exista.",
		[["reintentar_carga", "Reintentar carga"],
			["menu", "Menú principal"],
			["arena", "Arena de combate"],
			["salir", "Salir"]])


func _reintentar_carga() -> void:
	if _estado != Estado.FIN or _ultima_carga.is_empty():
		return
	_entrar_nivel(_ultima_carga.duplicate(true))


# ------------------------------------------------------------ flujo

func _fijar_estado(nuevo: Estado) -> void:
	_estado = nuevo
	_subpantalla_abierta = false
	_limpiar_pendientes()
	if nuevo != Estado.JUGANDO:
		_automapa_abierto = false
		_hud.ocultar_automapa()
	var jugando := nuevo == Estado.JUGANDO
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if jugando \
		else Input.MOUSE_MODE_VISIBLE
	_hud.set_controles_tactiles(jugando)
	_hud.mostrar_hud_combate(jugando)
	_hud.set_barra_jefe_permitida(jugando)
	# Tras título/menús/pausa/fin manda el arte de pantalla: el
	# mundo 3D oculto evita sprites transparentándose (halo de
	# puntos del menú, Fase 6).
	if _render != null:
		_render.visible = jugando
	if _combate != null:
		_combate.visible = jugando
	if jugando:
		# Que Espacio/Enter no reactiven el botón que se acaba de usar.
		get_viewport().gui_release_focus()


func _limpiar_pendientes() -> void:
	_usar_pendiente = false
	_saltar_pendiente = false
	_recargar_pendiente = false
	_cambiar_pendiente = ""


func _mostrar_titulo() -> void:
	_fijar_estado(Estado.MENU)
	_pantalla_previa = "menu"
	_musica("menu")
	_hud.mostrar_titulo()


func _mostrar_menu() -> void:
	_fijar_estado(Estado.MENU)
	_pantalla_previa = "menu"
	_musica("menu")
	var hay_continuar := false
	for datos in _guardado.listar_ranuras():
		if String(datos["ranura"]) == "autoguardado":
			hay_continuar = String(datos["estado"]) in ["ok",
				"recuperable"]
	var completados: Array = _perfil.get("niveles_completados", [])
	var secretos: Array = _perfil.get("secretos_encontrados", [])
	var info := "Niveles completados: %d/20 · Secretos: %d/4" \
		% [completados.size(), secretos.size()]
	if bool(_perfil.get("corona_desbloqueada", false)):
		info += " · Corona desbloqueada"
	_hud.mostrar_menu(_dificultad, hay_continuar,
		bool(_perfil.get("corona_desbloqueada", false)), info)


func _on_dificultad_elegida(id: String) -> void:
	# En menú empieza el episodio; en pausa lo reinicia (avisado en UI).
	if _estado != Estado.MENU and _estado != Estado.PAUSA:
		return
	if id in DIFICULTADES:
		_iniciar_episodio(id)


func _iniciar_episodio(dificultad: String,
		episodio: int = 1) -> void:
	if dificultad == "corona" and not bool(
			_perfil.get("corona_desbloqueada", false)):
		_hud.mensaje("Corona se desbloquea terminando la "
			+ "campaña en Verdugo.", 3.0)
		return
	_dificultad = dificultad
	_episodio = clampi(episodio, 1, 4)
	_en_cadena_campana = true
	_reiniciar_totales()
	_historial_cartas = []
	_retorno_episodio = {}
	_retorno_secreto = 1
	_entrar_nivel(_params_nivel(0, false, false, {}, [],
		_reliquias_campana(), _episodio))


func _reliquias_campana() -> Array:
	return (_perfil.get("reliquias_campana", []) as Array).duplicate()


func _reintentar_nivel() -> void:
	# Muerte o pausa: mismo nivel con el estado de entrada exacto
	# (cartas y reliquias de entrada intactas).
	if _estado != Estado.FIN and _estado != Estado.PAUSA:
		return
	_entrar_nivel(_params_nivel(_indice_nivel, _en_secreto,
		_modo_arena, _entrada_estado, _entrada_cartas,
		_entrada_reliquias))


func _ir_a_arena() -> void:
	if _estado == Estado.JUGANDO or _estado == Estado.ELECCION:
		return
	if not _modo_arena and _estado != Estado.MENU:
		# Guardar el punto del episodio para volver sin perderlo.
		_retorno_episodio = {
			"indice": _indice_nivel, "secreto": _en_secreto,
			"retorno_secreto": _retorno_secreto,
			"estado": _entrada_estado.duplicate(true),
			"cartas": _entrada_cartas.duplicate(),
			"reliquias": _entrada_reliquias.duplicate(),
			"totales": _totales.duplicate(true),
			"historial": _historial_cartas.duplicate(),
		}
	_entrar_nivel(_params_nivel(0, false, true, {}, [], []))


func _volver_episodio() -> void:
	if _retorno_episodio.is_empty():
		_mostrar_menu()
		return
	_totales = (_retorno_episodio["totales"] as Dictionary) \
		.duplicate(true)
	_historial_cartas = (_retorno_episodio["historial"] as Array) \
		.duplicate()
	_retorno_secreto = int(_retorno_episodio["retorno_secreto"])
	var params := _params_nivel(int(_retorno_episodio["indice"]),
		bool(_retorno_episodio["secreto"]), false,
		_retorno_episodio["estado"], _retorno_episodio["cartas"],
		_retorno_episodio["reliquias"])
	_retorno_episodio = {}
	_entrar_nivel(params)


func _pausar() -> void:
	if _estado != Estado.JUGANDO:
		return
	_fijar_estado(Estado.PAUSA)
	_pantalla_previa = "pausa"
	_hud.mostrar_pausa(true, _dificultad, _info_pausa(), _modo_arena)


func _reanudar() -> void:
	if _estado != Estado.PAUSA:
		return
	_hud.mostrar_pausa(false)
	_fijar_estado(Estado.JUGANDO)


func _info_pausa() -> String:
	var donde := "Arena (Fase 2)" if _modo_arena else (
		"Nivel secreto" if _en_secreto
		else "E%dM%d" % [_episodio, _indice_nivel + 1])
	return "%s — %s · Dificultad: %s\n%s" % [donde, _nombre_nivel,
		NOMBRES_DIFICULTAD[_dificultad], _texto_progresion()]


# ------------------------------------------------- fin de nivel/muerte

func _reiniciar_totales() -> void:
	_totales = {"tiempo_s": 0.0, "eliminados": 0, "enemigos_total": 0,
		"secretos": 0, "secretos_total": 0, "recogidas": 0,
		"recogidas_total": 0, "dano_recibido": 0.0, "disparos": 0,
		"impactos": 0, "niveles": 0}


func _acumular_totales(est: Dictionary) -> void:
	for clave in ["tiempo_s", "eliminados", "enemigos_total",
			"secretos", "secretos_total", "recogidas",
			"recogidas_total", "dano_recibido"]:
		_totales[clave] = float(_totales[clave]) \
			+ float(est.get(clave, 0.0))
	_totales["disparos"] = int(_totales["disparos"]) \
		+ int(_sim.get("disparos") if _sim.get("disparos") != null else 0)
	_totales["impactos"] = int(_totales["impactos"]) \
		+ int(_sim.get("impactos") if _sim.get("impactos") != null else 0)
	_totales["niveles"] = int(_totales["niveles"]) + 1


func _detalle_estadisticas(est: Dictionary) -> String:
	return "Tiempo: %.0f s · Eliminados: %d/%d (%.0f%%)\n" \
		% [float(est.get("tiempo_s", 0.0)),
			int(est.get("eliminados", 0)),
			int(est.get("enemigos_total", 0)),
			float(est.get("eliminados_pct", 0.0))] \
		+ "Secretos: %d/%d (%.0f%%) · Recogidas: %d/%d\n" \
		% [int(est.get("secretos", 0)),
			int(est.get("secretos_total", 0)),
			float(est.get("secretos_pct", 0.0)),
			int(est.get("recogidas", 0)),
			int(est.get("recogidas_total", 0))] \
		+ "Precisión: %.0f%% · Vida: %d · Daño recibido: %.0f" \
		% [float(est.get("precision_pct", 0.0)),
			int(ceil(float(est.get("vida", 0.0)))),
			float(est.get("dano_recibido", 0.0))]


func _detalle_totales() -> String:
	var precision := 100.0 * int(_totales["impactos"]) \
		/ int(_totales["disparos"]) \
		if int(_totales["disparos"]) > 0 else 0.0
	var minutos := int(float(_totales["tiempo_s"])) / 60
	var segundos := int(float(_totales["tiempo_s"])) % 60
	return "Campaña en %s · Niveles cerrados: %d\n" \
		% [NOMBRES_DIFICULTAD[_dificultad], int(_totales["niveles"])] \
		+ "Tiempo total: %d:%02d · Eliminados: %d/%d\n" \
		% [minutos, segundos, int(_totales["eliminados"]),
			int(_totales["enemigos_total"])] \
		+ "Secretos: %d/%d · Recogidas: %d/%d\n" \
		% [int(_totales["secretos"]), int(_totales["secretos_total"]),
			int(_totales["recogidas"]),
			int(_totales["recogidas_total"])] \
		+ "Precisión: %.0f%% · Daño recibido: %.0f" \
		% [precision, float(_totales["dano_recibido"])]


## Salida alcanzada (normal o secreta) o arena limpia. Se llama una
## sola vez: el estado sale de JUGANDO antes de mostrar nada, así el
## tick deja de avanzar y no hay doble avance de nivel.
func _completar_nivel(salida_secreta: bool) -> void:
	if _estado != Estado.JUGANDO:
		return
	var est := _sim.estadisticas()
	_estado_salida = _exportar_estado()
	if _modo_arena:
		_fijar_estado(Estado.FIN)
		_hud.mostrar_fin("ARENA LIMPIA",
			_detalle_estadisticas(est)
			+ "\nLa catedral respira. Por ahora.",
			[["reintentar", "Reintentar arena"],
				["volver", "Volver al episodio"
					if not _retorno_episodio.is_empty()
					else "Menú principal"],
				["menu", "Menú principal"],
				["salir", "Salir"]])
		return
	_acumular_totales(est)
	EventBus.level_finished.emit(_episodio, _nivel_num, est)
	_musica("victoria")
	_registrar_en_perfil(est)
	if salida_secreta and not _en_secreto:
		# Directo al secreto, sin carta: la carta activa se consume
		# al cerrar este nivel y el secreto es el reto/recompensa.
		# Al salir del secreto se vuelve al nivel siguiente a este.
		_retorno_secreto = _indice_nivel + 1
		_entrar_nivel(_params_nivel(_indice_nivel, true, false,
			_estado_salida, [], _reliquias))
		if _estado == Estado.JUGANDO:
			_hud.mensaje("Salida secreta — %s" % _nombre_nivel, 3.6)
		return
	var destino := _retorno_secreto if _en_secreto \
		else _indice_nivel + 1
	if destino >= 5:
		# M5 cerrado (o secreto hallado en M5): reliquia
		# garantizada tras el jefe y fin de episodio/campaña.
		_destino_tras_eleccion = destino
		_fijar_estado(Estado.ELECCION)
		var opciones := _opciones(_elegir_reliquias(), "reliquia")
		if opciones.is_empty():
			_mostrar_fin_episodio("")
			return
		var titulo: String = "%s HA CAÍDO" % NOMBRES_JEFE[_episodio] \
			.to_upper() if _jefe_derrotado \
			else "FIN DEL EPISODIO %d" % _episodio
		_hud.mostrar_eleccion(titulo + " — elige una reliquia",
			_detalle_estadisticas(est) + "\n\n"
			+ _detalle_totales()
			+ "\nLa reliquia es permanente para la campaña.",
			opciones, "reliquia")
		return
	_destino_tras_eleccion = destino
	_fijar_estado(Estado.ELECCION)
	var titulo_nivel := "NIVEL SECRETO COMPLETADO" if _en_secreto \
		else "NIVEL COMPLETADO"
	_hud.mostrar_eleccion(titulo_nivel + " — elige una carta",
		_detalle_estadisticas(est)
		+ "\nLa carta actúa solo el próximo nivel (E%dM%d)."
		% [_episodio, destino + 1],
		_opciones(_elegir_cartas(destino + 1), "carta"), "carta")


func _morir() -> void:
	if _estado != Estado.JUGANDO:
		return
	_fijar_estado(Estado.FIN)
	_musica("derrota")
	if not _modo_arena:
		_guardado.aplicar_estadisticas({"muertes": 1})
		_perfil = _guardado.perfil_actual
	var est := _sim.estadisticas()
	var acciones: Array = [["reintentar",
		"Reintentar arena" if _modo_arena else
		"Reintentar nivel (estado de entrada)"]]
	if not _modo_arena:
		acciones.append(["episodio",
			"Reiniciar episodio (E%dM1, %%s)" % _episodio
			% NOMBRES_DIFICULTAD[_dificultad]])
	acciones.append(["volver" if _modo_arena else "arena",
		("Volver al episodio"
			if not _retorno_episodio.is_empty()
			else "Menú principal") if _modo_arena
		else "Arena de combate"])
	acciones.append(["menu", "Menú principal"])
	acciones.append(["salir", "Salir"])
	_hud.mostrar_fin("HAS CAÍDO",
		_detalle_estadisticas(est)
		+ "\nLa ceniza te reclama. Reintentar conserva las cartas "
		+ "y reliquias con las que entraste al nivel.", acciones)


func _mostrar_fin_episodio(reliquia_id: String) -> void:
	_fijar_estado(Estado.FIN)
	_musica("victoria")
	var detalle := _detalle_totales()
	if reliquia_id != "":
		detalle += "\nReliquia obtenida: %s" \
			% _nombre_progresion(reliquia_id, "reliquia")
	if not _reliquias.is_empty():
		var nombres: Array = []
		for id in _reliquias:
			nombres.append(_nombre_progresion(String(id), "reliquia"))
		detalle += "\nReliquias: " + ", ".join(nombres)
	if _episodio >= 4:
		detalle += "\n\nLa Corona Interior se apaga. El Velo " \
			+ "se cierra y la ceniza, por fin, descansa.\n" \
			+ "Has completado la campaña en %s." \
			% NOMBRES_DIFICULTAD[_dificultad]
		if _dificultad == "verdugo" and bool(
				_perfil.get("corona_desbloqueada", false)):
			detalle += "\nDificultad Corona desbloqueada."
		_hud.mostrar_fin_campana("CAMPAÑA COMPLETADA", detalle)
		EventBus.campaign_finished.emit(_totales.duplicate(true))
		return
	detalle += "\nEpisodio %d completado: %s.\n" \
		% [_episodio, NOMBRES_EPISODIO[_episodio]] \
		+ "Siguiente: Episodio %d — %s. Tu estado, cartas " \
		% [_episodio + 1, NOMBRES_EPISODIO[_episodio + 1]] \
		+ "y reliquias viajan contigo."
	_hud.mostrar_fin(
		"EPISODIO %d COMPLETADO" % _episodio, detalle, [
			["siguiente_episodio",
				"Seguir al episodio %d" % (_episodio + 1)],
			["episodio", "Jugar el episodio otra vez"],
			["campana", "Selector de campaña"],
			["menu", "Menú principal"],
			["salir", "Salir"],
		])


func _siguiente_episodio() -> void:
	# Cadena de campaña: estado de salida y reliquias viajan; la
	# carta se elige al cerrar el primer nivel del episodio nuevo
	# (la reliquia del jefe fue la recompensa de este cierre).
	_episodio = mini(4, _episodio + 1)
	_retorno_secreto = 1
	_en_cadena_campana = true
	_entrar_nivel(_params_nivel(0, false, false,
		_estado_salida, [], _reliquias, _episodio))


func _on_eleccion(id: String, tipo: String) -> void:
	if _estado != Estado.ELECCION:
		return
	# Salir de ELECCION antes de cargar: imposible elegir dos veces.
	_fijar_estado(Estado.FIN)
	# Aplicar con el catálogo real: respeta topes, no repite
	# reliquias y la recompensa sustituta cura de verdad.
	var script := _script_catalogo()
	if script != null and id != "":
		var resultado: Variant = script.call("aplicar_eleccion",
			{"cartas_activas": [], "reliquias": _reliquias.duplicate()},
			id, _estado_salida.duplicate(true))
		if resultado is Dictionary \
				and not (resultado as Dictionary).is_empty():
			var prog: Dictionary = resultado["progresion"]
			_reliquias = (prog["reliquias"] as Array).duplicate()
			_estado_salida = (resultado["estado_jugador"]
				as Dictionary).duplicate(true)
			if tipo == "carta":
				var activas: Array = prog["cartas_activas"]
				_historial_cartas.append_array(activas)
				for cid in activas:
					EventBus.card_chosen.emit(StringName(cid))
				_entrar_nivel(_params_nivel(
					_destino_tras_eleccion, false, false,
					_estado_salida, activas, _reliquias))
				return
			EventBus.relic_acquired.emit(StringName(id))
			_mostrar_fin_episodio(id)
			return
	if tipo == "reliquia":
		if id != "" and id not in _reliquias:
			_reliquias.append(id)
			EventBus.relic_acquired.emit(StringName(id))
		_mostrar_fin_episodio(id)
		return
	var cartas_siguientes: Array = []
	if id != "":
		cartas_siguientes = [id]
		_historial_cartas.append(id)
		EventBus.card_chosen.emit(StringName(id))
	_entrar_nivel(_params_nivel(_destino_tras_eleccion, false, false,
		_estado_salida, cartas_siguientes, _reliquias))


# ------------------------------------------- catálogo de progresión

func _script_catalogo() -> GDScript:
	if _script_progresion != null:
		return _script_progresion
	for ruta in RUTAS_CATALOGO_PROGRESION:
		if ResourceLoader.exists(ruta):
			_script_progresion = load(ruta)
			return _script_progresion
	return null


func _constante_catalogo(nombre: String) -> Variant:
	var script := _script_catalogo()
	if script == null:
		return null
	var constantes: Dictionary = script.get_script_constant_map()
	return constantes.get(nombre, null)


## Normaliza CARTAS/RELIQUIAS reales (dict id->datos o array de
## dicts con id) sobre el respaldo de presentación. Devuelve
## {datos, ids_reales}: si el catálogo real existe, las ofertas
## salen solo de sus ids; el respaldo solo da nombres a ids sueltos.
func _datos_progresion(tipo: String) -> Dictionary:
	if _datos_cache.has(tipo):
		return _datos_cache[tipo]
	var respaldo: Dictionary = CARTAS_RESPALDO if tipo == "carta" \
		else RELIQUIAS_RESPALDO
	var datos: Dictionary = respaldo.duplicate(true)
	var ids_reales: Array = []
	var crudo: Variant = _constante_catalogo(
		"CARTAS" if tipo == "carta" else "RELIQUIAS")
	if crudo is Dictionary:
		for id in crudo:
			if crudo[id] is Dictionary:
				datos[String(id)] = crudo[id]
				ids_reales.append(String(id))
	elif crudo is Array:
		for entrada in crudo:
			if entrada is Dictionary and entrada.has("id"):
				datos[String(entrada["id"])] = entrada
				ids_reales.append(String(entrada["id"]))
	var resultado := {"datos": datos, "ids_reales": ids_reales}
	if _script_catalogo() != null:
		_datos_cache[tipo] = resultado
	return resultado


func _nombre_progresion(id: String, tipo: String) -> String:
	var datos: Dictionary = _datos_progresion(tipo)["datos"]
	var entrada: Dictionary = datos.get(id, {})
	return String(entrada.get("nombre",
		id.replace("_", " ").capitalize()))


## Llama a ofrecer_cartas/ofrecer_reliquias reales adaptándose a su
## aridad; si no existen o devuelven algo inválido, elección
## determinista por semilla entre los ids disponibles.
func _elegir_desde_catalogo(funcion: String, argumentos: Array,
		tipo: String, excluidas: Array, semilla: int) -> Array:
	var script := _script_catalogo()
	if script != null:
		for metodo in script.get_script_method_list():
			if String(metodo.get("name", "")) == funcion:
				var aridad := (metodo.get("args", []) as Array).size()
				var resultado: Variant = script.callv(funcion,
					argumentos.slice(0, mini(aridad,
						argumentos.size())))
				var validos := _ids_validos(resultado, excluidas)
				if not validos.is_empty():
					return validos.slice(0, 3)
	var info := _datos_progresion(tipo)
	var pool: Array = info["ids_reales"] \
		if not (info["ids_reales"] as Array).is_empty() \
		else (info["datos"] as Dictionary).keys()
	pool = pool.filter(func(id: Variant) -> bool:
		return String(id) not in excluidas)
	var rng := RandomNumberGenerator.new()
	rng.seed = semilla
	for i in range(pool.size() - 1, 0, -1):
		var j := rng.randi_range(0, i)
		var temporal: Variant = pool[i]
		pool[i] = pool[j]
		pool[j] = temporal
	return pool.slice(0, mini(3, pool.size()))


func _ids_validos(resultado: Variant, excluidas: Array) -> Array:
	var validos: Array = []
	if resultado is Array:
		for id in resultado:
			var texto := String(id)
			if texto != "" and texto not in validos \
					and texto not in excluidas:
				validos.append(texto)
	return validos


func _elegir_cartas(nivel_destino: int) -> Array:
	var semilla := SEMILLA_BASE + _episodio * 100003 \
		+ nivel_destino * 101 \
		+ DIFICULTADES.find(_dificultad) * 17
	# La carta activa del nivel cerrado ya se consumió: la oferta
	# parte de progresión sin cartas, con las reliquias poseídas.
	var estado := {"cartas_activas": [],
		"reliquias": _reliquias.duplicate()}
	return _elegir_desde_catalogo("ofrecer_cartas",
		[semilla, nivel_destino, estado], "carta", [], semilla)


func _elegir_reliquias() -> Array:
	var semilla := SEMILLA_BASE + _episodio * 5005 \
		+ DIFICULTADES.find(_dificultad) * 17
	var estado := {"cartas_activas": [],
		"reliquias": _reliquias.duplicate()}
	return _elegir_desde_catalogo("ofrecer_reliquias",
		[semilla, 5, estado], "reliquia",
		_reliquias.duplicate(), semilla)


func _opciones(ids: Array, tipo: String) -> Array:
	var datos: Dictionary = _datos_progresion(tipo)["datos"]
	var opciones: Array = []
	for id in ids:
		var texto_id := String(id)
		var entrada: Dictionary = datos.get(texto_id, {})
		var ruta_icono := "res://assets/ui/%s_%s.png" % [tipo, texto_id]
		opciones.append({
			"id": texto_id,
			"nombre": String(entrada.get("nombre",
				texto_id.replace("_", " ").capitalize())),
			"descripcion": String(entrada.get("descripcion", "")),
			"rareza": String(entrada.get("rareza", "comun")),
			"icono": ruta_icono if ResourceLoader.exists(ruta_icono)
				else "",
		})
	return opciones


func _texto_progresion() -> String:
	var partes: Array = []
	if not _cartas_activas.is_empty():
		var nombres: Array = []
		for id in _cartas_activas:
			nombres.append(_nombre_progresion(String(id), "carta"))
		partes.append("Carta: " + ", ".join(nombres))
	if not _reliquias.is_empty():
		var nombres_r: Array = []
		for id in _reliquias:
			nombres_r.append(_nombre_progresion(String(id), "reliquia"))
		partes.append("Reliquias: " + ", ".join(nombres_r))
	var modificadores: Variant = _sim.get("modificadores") \
		if _sim != null else null
	if modificadores is Dictionary \
			and not (modificadores as Dictionary).is_empty():
		# Solo magnitudes activas (distintas del valor base), con
		# nombre legible: nada de claves internas en la pausa.
		var etiquetas := {
			"dano_escopeta_mult": ["daño de escopeta", 1.0],
			"radio_alerta_mult": ["radio de alerta", 1.0],
			"armadura_inicial_extra": ["armadura inicial extra", 0.0],
			"secretos_radio": ["secretos audibles a (m)", 0.0],
			"recarga_mult": ["tiempo de recarga", 1.0],
			"vida_max": ["vida máxima", 100.0],
			"curacion_inicial": ["curación inicial", 0.0],
			"municion_max_mult": ["munición máxima", 1.0],
			"alcance_daga_extra": ["alcance de daga extra (m)", 0.0],
			"resistencia": ["resistencia al daño", 0.0],
			"velocidad_mult": ["velocidad", 1.0],
			"dispersion_mult": ["dispersión", 1.0],
			"daga_veneno_dps": ["veneno de daga (daño/s)", 0.0],
			"escudo_max": ["escudo", 0.0],
			"prob_botin_extra": ["botín extra", 0.0],
			"rango_vista_mult": ["distancia de detección", 1.0],
			"radio_recogida_mult": ["radio de recogida", 1.0],
		}
		var magnitudes: Array = []
		for clave in etiquetas:
			if not modificadores.has(clave):
				continue
			var valor := float(modificadores[clave])
			if is_equal_approx(valor, float(etiquetas[clave][1])):
				continue
			magnitudes.append("%s %s" % [etiquetas[clave][0],
				_formatear_magnitud(valor)])
		if modificadores.get("segundo_aliento", false) == true:
			magnitudes.append("segundo aliento listo")
		if modificadores.get("inmunidad_veneno", false) == true:
			magnitudes.append("inmunidad al veneno")
		if modificadores.get("automapa_dormidos", false) == true:
			magnitudes.append("dormidos en el automapa")
		if not magnitudes.is_empty():
			partes.append("Efectos: " + " · ".join(magnitudes))
	return "\n".join(partes) if not partes.is_empty() \
		else "Sin cartas ni reliquias todavía."


## Para el HUD en juego: solo lo activo y legible; vacío si no
## hay cartas, reliquias ni efectos (nada de depuración).
func _texto_progresion_hud() -> String:
	var texto := _texto_progresion()
	return "" if texto == "Sin cartas ni reliquias todavía." \
		else texto


func _formatear_magnitud(valor: Variant) -> String:
	if valor is float or valor is int:
		var numero := float(valor)
		if numero == floorf(numero):
			return str(int(numero))
		return "%.2f" % numero
	return str(valor)


# ------------------------------------------------------------ entrada

func _pos_camara() -> Vector3:
	return Vector3(_sim.jugador.x,
		_sim.jugador.z + VeloConstants.EYE_HEIGHT, -_sim.jugador.y)


func _unhandled_input(evento: InputEvent) -> void:
	if evento.is_action_pressed("pause_game"):
		# Esc: vuelve de subpantallas (campaña/ranuras/opciones/
		# créditos), cierra automapa, pausa en juego, reanuda en
		# pausa. En menú/elección/fin no hace nada.
		if _subpantalla_abierta:
			_volver_pantalla()
			return
		if _estado == Estado.JUGANDO and _automapa_abierto:
			_automapa_abierto = false
			_hud.ocultar_automapa()
		elif _estado == Estado.JUGANDO:
			_pausar()
		elif _estado == Estado.PAUSA:
			_reanudar()
		return
	if evento.is_action_pressed("automap") \
			and _estado == Estado.JUGANDO:
		_automapa_abierto = not _automapa_abierto
		if not _automapa_abierto:
			_hud.ocultar_automapa()
		return
	if _estado != Estado.JUGANDO:
		return
	if evento is InputEventMouseMotion \
			and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var mov := evento as InputEventMouseMotion
		if mov.relative.length() > 240.0:
			# Salto de captura/warp, no un giro del jugador: sin
			# esto el spawn podía amanecer mirando a la pared.
			return
		var sens := SENSIBILIDAD * float(
			_ajustes.get("sensibilidad_raton", 1.0))
		var signo_y := 1.0 if bool(
			_ajustes.get("invertir_y", false)) else -1.0
		_yaw -= mov.relative.x * sens
		_pitch = clampf(_pitch + signo_y * mov.relative.y * sens,
			deg_to_rad(-80.0), deg_to_rad(80.0))
	if evento is InputEventMouseButton and evento.pressed \
			and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	if evento.is_action_pressed("use"):
		_usar_pendiente = true
	if evento.is_action_pressed("jump"):
		_saltar_pendiente = true
	if evento.is_action_pressed("reload"):
		_recargar_pendiente = true
	for i in WeaponCatalog.ORDEN.size():
		if evento.is_action_pressed("weapon_%d" % (i + 1)):
			_cambiar_pendiente = WeaponCatalog.ORDEN[i]
	if evento.is_action_pressed("weapon_next"):
		_cambiar_pendiente = _arma_vecina(1)
	if evento.is_action_pressed("weapon_prev"):
		_cambiar_pendiente = _arma_vecina(-1)


func _arma_vecina(paso: int) -> String:
	var indice := WeaponCatalog.ORDEN.find(_sim.arma_actual)
	for k in range(1, WeaponCatalog.ORDEN.size() + 1):
		var candidata: String = WeaponCatalog.ORDEN[
			(indice + paso * k) % WeaponCatalog.ORDEN.size()]
		if _sim.armas.get(candidata, false):
			return candidata
	return _sim.arma_actual


# ------------------------------------------------------------ bucle

func _physics_process(_delta: float) -> void:
	if _sim == null or _estado != Estado.JUGANDO:
		return
	var adelante := Input.get_axis("move_back", "move_forward")
	var lateral := Input.get_axis("move_left", "move_right")
	if _hud.eje_tactil != Vector2.ZERO:
		adelante = -_hud.eje_tactil.y
		lateral = _hud.eje_tactil.x
	if Input.is_action_pressed("walk_slow"):
		adelante *= 0.45
		lateral *= 0.45
	if _hud.arma_siguiente_tactil:
		_cambiar_pendiente = _arma_vecina(1)
		_hud.arma_siguiente_tactil = false
	_pos_prev = _pos_actual
	var eventos := _sim.tick({
		"adelante": adelante, "lateral": lateral, "yaw": _yaw,
		"pitch": _pitch,
		"saltar": _saltar_pendiente or _hud.saltar_tactil,
		"usar": _usar_pendiente or _hud.usar_tactil,
		"disparar": Input.is_action_pressed("fire")
			or _hud.disparar_tactil,
		"recargar": _recargar_pendiente or _hud.recargar_tactil,
		"cambiar_a": _cambiar_pendiente,
	})
	_limpiar_pendientes()
	_hud.saltar_tactil = false
	_hud.usar_tactil = false
	_hud.recargar_tactil = false
	_pos_actual = _pos_camara()
	_combate.procesar_eventos(eventos)
	_hud.procesar_eventos(eventos, _yaw)
	AudioManager.procesar_eventos(eventos)
	if not _modo_arena:
		_ticks_autoguardado += 1
		if _ticks_autoguardado >= 7200:  # 120 s a 60 Hz
			_ticks_autoguardado = 0
			_autoguardar()
	# Música adaptativa: jefe > combate (alguien despierto cerca)
	# > exploración, con histéresis simple por estado actual.
	if _sim.jefe_actual != null:
		_musica("jefe")
	elif _musica_estado in ["exploracion", "combate", "jefe"]:
		var en_combate := false
		for e in _sim.enemigos:
			if e.vivo() and e.estado in ["persecucion", "ataque"]:
				en_combate = true
				break
		_musica("combate" if en_combate else "exploracion")
	var nivel_completado := false
	var secreta := false
	var arena_completada := false
	var murio := false
	for e in eventos:
		match String(e.get("tipo", "")):
			"disparo":
				var defn: Dictionary = WeaponCatalog.ARMAS.get(
					String(e.get("arma", "")), {})
				if float(defn.get("radio_alerta", 0.0)) > 0.0 \
						and e.has("pos"):
					EventBus.noise_made.emit(e["pos"],
						float(defn["radio_alerta"]))
			"jugador_danado":
				_sacudida = minf(1.0, _sacudida + 0.55)
				EventBus.player_damaged.emit(
					int(e.get("dano", 0)),
					StringName(String(e.get("fuente", ""))))
			"jugador_muere":
				murio = true
			"enemigo_muere":
				EventBus.enemy_died.emit(
					StringName(String(e.get("enemigo", ""))),
					e.get("pos", Vector2.ZERO))
			"jefe_aparece":
				pass  # mensaje y barra los lleva el HUD
			"jefe_fase":
				EventBus.boss_phase_changed.emit(
					StringName(String(e.get("jefe",
						e.get("id", "")))),
					int(e.get("fase", 1)))
			"jefe_muere":
				_jefe_derrotado = true
				_autoguardar()
				EventBus.boss_defeated.emit(
					StringName(String(e.get("jefe",
						e.get("id", "")))))
				if not _modo_arena and _indice_nivel >= 4 \
						and not _en_secreto:
					_hud.mensaje(
						"%s ha caído. Busca la salida."
						% NOMBRES_JEFE[_episodio], 4.0)
			"arena_completada":
				arena_completada = true
			"nivel_completado":
				nivel_completado = true
				secreta = bool(e.get("secreta",
					_sim.get("salida_secreta") == true))
			"secreto_encontrado":
				EventBus.secret_found.emit(
					StringName("sector_%d"
						% int(e.get("sector", 0))))
			"teletransporte":
				_yaw = deg_to_rad(float(e.get("angulo", 0.0)))
			"recogida":
				var recogida := String(e.get("recogida", ""))
				if recogida.begins_with("sigilo_"):
					EventBus.sigil_acquired.emit(StringName(
						recogida.trim_prefix("sigilo_")))
	# Transiciones una sola vez y con prioridad a completar: salir
	# por la puerta el mismo tick de morir cuenta como salida.
	if nivel_completado or _sim.nivel_completado:
		_completar_nivel(secreta or _sim.salida_secreta)
	elif arena_completada and (_modo_arena
			or (_indice_nivel >= 4 and not _en_secreto)):
		# Arena limpia; en E1M5 sin salida usable, fin de episodio.
		# En un nivel normal limpiar enemigos no sustituye la salida.
		_completar_nivel(false)
	elif murio or _sim.muerto:
		EventBus.player_died.emit()
		_morir()


func _process(delta: float) -> void:
	if _sim == null:
		return
	if _hud.mirar_delta != Vector2.ZERO \
			and _estado == Estado.JUGANDO:
		var sens_t := SENSIBILIDAD * 2.0 * float(
			_ajustes.get("sensibilidad_raton", 1.0))
		var signo_t := 1.0 if bool(
			_ajustes.get("invertir_y", false)) else -1.0
		_yaw -= _hud.mirar_delta.x * sens_t
		_pitch = clampf(_pitch + signo_t * _hud.mirar_delta.y
			* sens_t, deg_to_rad(-80.0), deg_to_rad(80.0))
	_hud.mirar_delta = Vector2.ZERO
	var fraccion := Engine.get_physics_interpolation_fraction() \
		if _estado == Estado.JUGANDO else 1.0
	_camara.position = _pos_prev.lerp(_pos_actual, fraccion)
	_sacudida = maxf(0.0, _sacudida - delta * 2.6)
	var sac := _sacudida * float(
		_ajustes.get("sacudida_camara", 1.0)) * 0.028
	var tiempo_sac := Time.get_ticks_msec() / 1000.0
	_camara.rotation = Vector3(
		_pitch + sin(tiempo_sac * 47.0) * sac,
		_yaw - PI / 2.0 + cos(tiempo_sac * 39.0) * sac, 0.0)
	_render.actualizar_puertas(_sim.mundo)
	# En pausa/menús la presentación se congela con la lógica.
	_combate.sincronizar(_sim,
		delta if _estado == Estado.JUGANDO else 0.0)
	if _hud.mapa_tactil:
		_hud.mapa_tactil = false
		if _estado == Estado.JUGANDO:
			_automapa_abierto = not _automapa_abierto
			if not _automapa_abierto:
				_hud.ocultar_automapa()
	if _automapa_abierto and _estado == Estado.JUGANDO:
		# Campana de vigía: la sim solo devuelve dormidos si la
		# reliquia está activa; sin ella, [] y nada se filtra.
		_hud.mostrar_automapa(_sim.mundo.lineas_automapa(),
			_sim.pos_jugador(), _yaw,
			_sim.enemigos_dormidos_automapa())
	var velocidad := Vector2(_sim.jugador.vx, _sim.jugador.vy).length()
	_hud.actualizar(_sim, _nombre_nivel, delta,
		velocidad > 0.5 and _sim.jugador.en_suelo
			and _estado == Estado.JUGANDO,
		{"dificultad": NOMBRES_DIFICULTAD[_dificultad],
			"progresion_texto": _texto_progresion_hud()
				if _estado == Estado.JUGANDO else ""})


# ------------------------------------------- Fase 5: perfil/audio

func _registrar_en_perfil(est: Dictionary) -> void:
	if _en_secreto:
		_guardado.aplicar_secreto_encontrado(_episodio)
	else:
		_guardado.aplicar_nivel_completado(_episodio,
			_indice_nivel + 1, _dificultad)
	_guardado.aplicar_estadisticas({
		"tiempo_total_seg": float(est.get("tiempo_s", 0.0)),
		"enemigos_eliminados": int(est.get("eliminados", 0)),
		"disparos": int(_sim.disparos),
		"impactos": int(_sim.impactos),
		"niveles_superados": 1})
	_perfil = _guardado.perfil_actual


func _musica(estado: String) -> void:
	if estado == _musica_estado:
		return
	_musica_estado = estado
	AudioManager.reproducir_musica(estado)


func _aplicar_ajustes() -> void:
	AudioManager.aplicar_volumenes({
		"Musica": float(_ajustes.get("volumen_musica", 0.8)),
		"Efectos": float(_ajustes.get("volumen_efectos", 1.0)),
		"Ambiente": float(_ajustes.get("volumen_ambiente", 0.8)),
		"Interfaz": float(_ajustes.get("volumen_interfaz", 0.7))})
	AudioManager.set_mute("Master",
		bool(_ajustes.get("silencio_general", false)))
	if _hud != null:
		_hud.bobbing_activo = bool(_ajustes.get("bobbing", true))
	var ventana := get_window()
	if ventana != null:
		ventana.content_scale_factor = clampf(
			float(_ajustes.get("escala_ui", 1.0)), 0.75, 1.5)
	if _hud != null:
		_hud.call_deferred("reajustar_paneles")
	# Calidad: escala 3D y niebla según preset (documentado).
	var calidad := String(_ajustes.get("calidad", "alta"))
	var escala_3d: float = float({"baja": 0.7, "media": 0.85,
		"alta": 1.0, "ultra": 1.0}.get(calidad, 1.0))
	if ventana != null:
		ventana.scaling_3d_scale = escala_3d


func _on_ajuste_cambiado(clave: String, valor: Variant) -> void:
	_ajustes[clave] = valor
	_ajustes = SaveManager.normalizar_ajustes(_ajustes)
	_guardado.guardar_ajustes(_ajustes)
	_aplicar_ajustes()
	if clave.begins_with("volumen_"):
		AudioManager.ui("ui_clic")


func _abrir_campana() -> void:
	if _estado == Estado.JUGANDO:
		return
	_fijar_estado(Estado.MENU)
	_pantalla_previa = "menu"
	_musica("menu")
	AudioManager.ui("ui_clic")
	_subpantalla_abierta = true
	_hud.mostrar_campana(_perfil, _dificultad)


func _abrir_creditos() -> void:
	if _estado == Estado.JUGANDO:
		return
	_pantalla_previa = "menu"
	AudioManager.ui("ui_clic")
	_subpantalla_abierta = true
	_hud.mostrar_creditos()


func _abrir_opciones() -> void:
	if _estado == Estado.JUGANDO:
		return
	AudioManager.ui("ui_clic")
	_subpantalla_abierta = true
	_hud.mostrar_opciones(_ajustes)


func _volver_pantalla() -> void:
	_subpantalla_abierta = false
	AudioManager.ui("ui_clic")
	if _pantalla_previa == "pausa" and _sim != null \
			and not _sim.muerto and not _sim.nivel_completado:
		_fijar_estado(Estado.PAUSA)
		_hud.mostrar_pausa(true, _dificultad, _info_pausa(),
			_modo_arena)
	else:
		_mostrar_menu()


func _on_nivel_elegido(episodio: int, indice: int, secreto: bool,
		dificultad: String) -> void:
	if dificultad == "corona" and not bool(
			_perfil.get("corona_desbloqueada", false)):
		_hud.mensaje("Corona se desbloquea terminando la "
			+ "campaña en Verdugo.", 3.0)
		_abrir_campana()
		return
	_dificultad = dificultad
	_episodio = clampi(episodio, 1, 4)
	# Nivel suelto desde el selector: equipo de vigilia y reliquias
	# de campaña; al cerrarlo la cadena sigue desde ahí.
	_en_cadena_campana = false
	_reiniciar_totales()
	_historial_cartas = []
	_retorno_episodio = {}
	_retorno_secreto = indice + 1 if secreto else 1
	AudioManager.ui("ui_confirmar")
	_entrar_nivel(_params_nivel(indice, secreto, false, {}, [],
		_reliquias_campana(), _episodio))


# ------------------------------------------- Fase 5: guardado

func _payload_guardado() -> Dictionary:
	return {
		"campana": {
			"episodio": _episodio, "indice": _indice_nivel,
			"secreto": _en_secreto,
			"retorno_secreto": _retorno_secreto,
			"dificultad": _dificultad,
			"reliquias": _reliquias.duplicate(),
			"cartas_activas": _cartas_activas.duplicate(),
			"entrada_estado": _entrada_estado.duplicate(true),
			"entrada_cartas": _entrada_cartas.duplicate(),
			"entrada_reliquias": _entrada_reliquias.duplicate(),
			"totales": _totales.duplicate(true),
			"historial": _historial_cartas.duplicate(),
			"jefe_derrotado": _jefe_derrotado,
			"en_cadena": _en_cadena_campana},
		"snapshot": _sim.estado_guardable()
			if _sim != null else {}}


func _metadatos_guardado() -> Dictionary:
	return {"episodio": _episodio,
		"nivel": _indice_nivel + 1, "secreto": _en_secreto,
		"dificultad": _dificultad,
		"tiempo_campana_seg": float(_totales.get("tiempo_s", 0.0)),
		"vida": _sim.vida if _sim != null else 100.0}


func _autoguardar() -> void:
	if _modo_arena or _sim == null:
		return
	_guardado.autoguardar(_payload_guardado(),
		_metadatos_guardado())


func _on_guardar_en(ranura: String) -> void:
	if ranura == "__abrir__":
		_abrir_ranuras("guardar")
		return
	if _sim == null or _modo_arena:
		_hud.mensaje("No se puede guardar en la arena.", 2.6)
		return
	var resultado := _guardado.guardar(ranura,
		_payload_guardado(), _metadatos_guardado())
	if resultado["ok"]:
		AudioManager.ui("ui_guardar")
		EventBus.game_saved.emit(
			SaveManager.RANURAS.find(ranura))
		_hud.mensaje("Partida guardada.", 2.2)
		_volver_pantalla()
	else:
		AudioManager.ui("ui_error")
		_hud.mensaje("No se pudo guardar: %s"
			% resultado["motivo"], 3.0)
		_abrir_ranuras("guardar")


func _abrir_ranuras(modo: String) -> void:
	if _estado == Estado.JUGANDO:
		return
	AudioManager.ui("ui_clic")
	var filas: Array = []
	for datos in _guardado.listar_ranuras():
		var ranura := String(datos["ranura"])
		var titulo := "Autoguardado" if ranura == "autoguardado" \
			else "Ranura %s" % ranura.trim_prefix("ranura_")
		var detalle := "Vacía"
		var estado_ranura := String(datos["estado"])
		if estado_ranura in ["ok", "recuperable"]:
			var m: Dictionary = datos["metadatos"]
			detalle = "E%dM%d%s · %s · %s · vida %d" % [
				int(m.get("episodio", 1)), int(m.get("nivel", 1)),
				" secreto" if bool(m.get("secreto", false))
					else "",
				NOMBRES_DIFICULTAD.get(
					String(m.get("dificultad", "vigia")), "Vigía"),
				String(m.get("fecha", "")).replace("T", " "),
				int(ceil(float(m.get("vida", 0.0))))]
			if estado_ranura == "recuperable":
				detalle += " · principal dañado, hay respaldo"
		elif estado_ranura == "corrupta":
			detalle = "Dañada (%s)" % String(datos["motivo"])
		filas.append({"ranura": ranura, "titulo": titulo,
			"detalle": detalle,
			"puede_cargar": estado_ranura in ["ok", "recuperable"],
			"puede_borrar": estado_ranura != "vacia"})
	_subpantalla_abierta = true
	_hud.mostrar_ranuras(modo, filas)


func _borrar_de(ranura: String) -> void:
	var resultado := _guardado.borrar(ranura, true)
	if resultado["ok"]:
		AudioManager.ui("ui_confirmar")
		_hud.mensaje("Guardado borrado.", 2.2)
	else:
		AudioManager.ui("ui_error")
		_hud.mensaje("No se pudo borrar: %s"
			% resultado["motivo"], 3.0)
	_abrir_ranuras("cargar")


func _cargar_de(ranura: String) -> void:
	if _estado == Estado.JUGANDO:
		return
	var resultado := _guardado.cargar(ranura)
	if not resultado["ok"]:
		AudioManager.ui("ui_error")
		_hud.mensaje("No se pudo cargar: %s"
			% resultado["motivo"], 3.2)
		_abrir_ranuras("cargar")
		return
	var payload: Dictionary = resultado["payload"]
	var campana: Dictionary = payload.get("campana", {})
	if campana.is_empty():
		# Guardado migrado v1 sin bloque de campaña: se entra al
		# nivel de los metadatos con equipo de vigilia.
		var m: Dictionary = resultado["metadatos"]
		_on_nivel_elegido(int(m.get("episodio", 1)),
			clampi(int(m.get("nivel", 1)) - 1, 0, 4),
			bool(m.get("secreto", false)),
			String(m.get("dificultad", "vigia")))
		return
	_dificultad = String(campana.get("dificultad", "vigia"))
	_episodio = clampi(int(campana.get("episodio", 1)), 1, 4)
	_retorno_secreto = int(campana.get("retorno_secreto", 1))
	_totales = (campana.get("totales", {}) as Dictionary) \
		.duplicate(true)
	if _totales.is_empty():
		_reiniciar_totales()
	_historial_cartas = (campana.get("historial", []) as Array) \
		.duplicate()
	_en_cadena_campana = bool(campana.get("en_cadena", true))
	_retorno_episodio = {}
	var params := _params_nivel(
		clampi(int(campana.get("indice", 0)), 0, 4),
		bool(campana.get("secreto", false)), false,
		campana.get("entrada_estado", {}),
		campana.get("entrada_cartas", []),
		campana.get("entrada_reliquias", []), _episodio)
	var carga := _preparar_nivel(params)
	if not carga["ok"]:
		_mostrar_error_carga(carga)
		return
	var snapshot: Dictionary = payload.get("snapshot", {})
	if not snapshot.is_empty() \
			and not _sim.restaurar_estado(snapshot):
		_hud.mensaje("Guardado incompatible: nivel reiniciado "
			+ "desde su entrada.", 3.2)
	_jefe_derrotado = bool(campana.get("jefe_derrotado", false))
	_yaw = _sim.jugador.yaw
	_pitch = 0.0
	_pos_actual = _pos_camara()
	_pos_prev = _pos_actual
	_fijar_estado(Estado.JUGANDO)
	_hud.ocultar_pantallas()
	EventBus.level_started.emit(_episodio, _nivel_num, _es_secreto)
	EventBus.game_loaded.emit(SaveManager.RANURAS.find(ranura))
	_musica("exploracion")
	var aviso := "Partida cargada."
	if String(resultado.get("origen", "")) == "respaldo":
		aviso = "Principal dañado: cargado desde el respaldo."
	elif int(resultado.get("migrado_desde", 0)) > 0:
		aviso = "Guardado antiguo migrado y cargado."
	_hud.mensaje(aviso, 3.0)
