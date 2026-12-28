extends Node
## Gestor de audio de VELO DE CENIZA (Fase 5, diseño §11).
##
## Se registra como autoload "AudioManager" (sin class_name, para no
## colisionar con el nombre del autoload). Todo el audio es original y
## sintetizado: assets/audio/*.ogg generados por tools/generar_audio.py.
##
## API pública:
##   reproducir_musica(estado, fundido=2.0)
##       estado: "menu" | "exploracion" | "combate" | "jefe" |
##               "victoria" | "derrota". Crossfade entre dos reproductores;
##       pedir el estado ya activo no reinicia el tema.
##   detener_musica(fundido=1.5) / estado_musica() -> String
##   reproducir_ambiente(nombre, fundido=2.5)
##       nombre: "viento" | "catedral" | "galerias" | "coro_ahogado" |
##               "corona" (o el nombre completo "ambiente_*").
##   ambiente_para_episodio(episodio, fundido=2.5)  # 1..4; 0 = viento
##   detener_ambiente(fundido=1.5)
##   sfx(nombre, posicion=null, volumen_db=0.0)
##       Sin posición: 2D. Con Vector3 global: posicional 3D
##       (AudioStreamPlayer3D; los SFX son mono por eso). Pool con
##       cooldown por nombre y variación de pitch ±5 %.
##   ui(nombre, volumen_db=0.0)   # bus Interfaz, sin variación de pitch
##   iniciar_bucle(nombre, posicion=null, volumen_db=0.0)
##   detener_bucle(nombre, fundido=0.3) / bucle_activo(nombre) -> bool
##       Para sonidos continuos: "incensario_loop", "ascensor_loop".
##   procesar_eventos(eventos: Array)
##       Traduce los eventos de la sim (combat_sim/world_model, dicts con
##       "tipo") a SFX según la tabla de abajo. Es la vía principal:
##       trae posiciones y familias. No cambia la música de estado: eso
##       lo decide el coordinador con reproducir_musica().
##   set_volumen(bus, valor_0_a_1) / get_volumen(bus) -> float
##   set_mute(bus, muteado) / esta_muteado(bus) -> bool
##       bus: "Musica" | "Efectos" | "Ambiente" | "Interfaz" | "Master"
##       (también acepta "musica"/"efectos"/"ambiente"/"interfaz").
##   volumenes() -> Dictionary / aplicar_volumenes(d: Dictionary)
##       Para guardar/cargar la configuración desde menús.
##   duck_musica(db=-5.0, ataque=0.12, mantener=0.25, recuperacion=0.8)
##       Baja la música un instante (daño, telegrafiado de jefe...).
##       Se aplica solo al recibir "jugador_danado" en procesar_eventos.
##
## EventBus: escucha solo las señales que NO vienen de la sim (carta,
## reliquia, guardado/cargado y level_started -> ambiente del episodio),
## para no duplicar sonidos si el coordinador usa procesar_eventos.
## Desactivable con escuchar_event_bus = false antes de añadirlo al árbol,
## o en caliente con set_escuchar_event_bus(false).
##
## Buses: crea Musica/Efectos/Ambiente/Interfaz por código si no existen
## (si el proyecto define un bus layout propio, reutiliza los suyos).

const DIR_AUDIO := "res://assets/audio/"
const BUSES: Array[String] = ["Musica", "Efectos", "Ambiente", "Interfaz"]

const MUSICA_POR_ESTADO: Dictionary = {
	"menu": "musica_menu",
	"exploracion": "musica_exploracion",
	"combate": "musica_combate",
	"jefe": "musica_jefe",
	"victoria": "musica_victoria",
	"derrota": "musica_derrota",
}
const AMBIENTE_POR_NOMBRE: Dictionary = {
	"viento": "ambiente_viento_ceniza",
	"catedral": "ambiente_catedral",
	"galerias": "ambiente_galerias",
	"coro_ahogado": "ambiente_coro_ahogado",
	"corona": "ambiente_corona",
}
const AMBIENTE_POR_EPISODIO: Dictionary = {
	0: "viento", 1: "catedral", 2: "galerias", 3: "coro_ahogado",
	4: "corona",
}
## Familia sonora de cada enemigo/jefe (catálogos de enemigos y jefes).
const FAMILIA_ENEMIGO: Dictionary = {
	"acolito": "humanoide", "cantor": "humanoide", "verdugo": "humanoide",
	"brumol": "bestia", "sombraulla": "bestia",
	"arana": "arana", "cuervo": "cuervo", "centinela": "piedra",
	"portero": "piedra", "madre_aranas": "arana",
	"cantor_mayor": "humanoide", "vharok_heraldo": "bestia",
}
## Eventos de la sim con traducción directa evento -> SFX. Los que
## dependen de datos (arma, familia, recogida) se resuelven en
## reproducir_evento(); los no listados se ignoran en silencio.
const SFX_POR_EVENTO: Dictionary = {
	"recarga_inicio": "recarga",
	"arma_sube": "cambio_arma",
	"arma_baja": "cambio_arma",
	"impacto_pared": "impacto_pared",
	"impacto_enemigo": "impacto_enemigo",
	"impacto_aire": "impacto_aire",
	"explosion": "explosion",
	"enemigo_dispara": "enemigo_dispara",
	"cantor_prepara_resurreccion": "cantor_canto",
	"enemigo_resucita": "enemigo_resucita",
	"cantor_interrumpido": "enemigo_humanoide_dolor",
	"cuervo_picado_impacta": "impacto_enemigo",
	"cuervo_picado_falla": "impacto_aire",
	"jefe_aparece": "jefe_aparece",
	"jefe_prepara_golpe": "jefe_telegrafiado",
	"golpe_area": "jefe_golpe",
	"jefe_fase": "jefe_fase",
	"jefe_muere": "jefe_muerte",
	"puerta_abre": "puerta_piedra",
	"pared_secreta_abre": "puerta_piedra",
	"interruptor": "interruptor",
	"teletransporte": "teletransporte",
	"trampa_activada": "trampa",
	"sigilo_falta": "sigilo_falta",
	"secreto_encontrado": "secreto",
	"secreto_cercano": "secreto_cercano",
	"nivel_completado": "nivel_completado",
	"arena_completada": "nivel_completado",
	"jugador_danado": "jugador_danado",
	"jugador_muere": "jugador_muerte",
	"escudo_absorbe": "escudo_absorbe",
	"segundo_aliento": "segundo_aliento",
	"veneno_aplicado": "veneno",
	"movil_llega": "ascensor_llega",
}
## Cooldown mínimo entre dos reproducciones del mismo SFX (ms).
const COOLDOWN_MS: Dictionary = {
	"impacto_pared": 60, "impacto_enemigo": 60, "impacto_aire": 90,
	"disparo_ballesta": 70, "disparo_daga": 120,
	"secreto_cercano": 1500, "veneno": 900, "jugador_danado": 220,
	"enemigo_dispara": 120, "ui_clic": 40,
}
const COOLDOWN_DEFECTO_MS := 45
const TAM_POOL_2D := 24
const TAM_POOL_3D := 16
const DB_SILENCIO := -42.0

var escuchar_event_bus: bool = true

var _streams: Dictionary = {}  # nombre -> AudioStream (cache)
var _musica: Array[AudioStreamPlayer] = []
var _musica_activo: int = 0
var _estado_musica: String = ""
var _tween_musica: Tween = null
var _ambiente: Array[AudioStreamPlayer] = []
var _ambiente_activo: int = 0
var _nombre_ambiente: String = ""
var _tween_ambiente: Tween = null
var _pool_2d: Array[AudioStreamPlayer] = []
var _pool_3d: Array[AudioStreamPlayer3D] = []
var _siguiente_2d: int = 0
var _siguiente_3d: int = 0
var _ultimo_sfx_ms: Dictionary = {}
var _bucles: Dictionary = {}  # nombre -> Node (player 2D o 3D)
var _volumenes: Dictionary = {
	"Musica": 0.8, "Efectos": 1.0, "Ambiente": 0.7, "Interfaz": 0.8,
	"Master": 1.0,
}
var _efecto_duck: AudioEffectAmplify = null
var _tween_duck: Tween = null
var _incensario_ultimo_ms: int = -100000
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.randomize()
	_crear_buses()
	for i in 2:
		_musica.append(_nuevo_player_2d("Musica"))
		_ambiente.append(_nuevo_player_2d("Ambiente"))
	for i in TAM_POOL_2D:
		_pool_2d.append(_nuevo_player_2d("Efectos"))
	for i in TAM_POOL_3D:
		var p := AudioStreamPlayer3D.new()
		p.bus = "Efectos"
		p.unit_size = 3.0
		p.max_distance = 45.0
		add_child(p)
		_pool_3d.append(p)
	for bus in _volumenes:
		set_volumen(bus, float(_volumenes[bus]))
	_precargar()
	if escuchar_event_bus:
		_conectar_event_bus()


func _process(_delta: float) -> void:
	# El incensario es un chorro continuo: su evento "disparo" llega cada
	# tick mientras se mantiene el gatillo. Si deja de llegar, se apaga.
	if _bucles.has("incensario_loop") \
			and Time.get_ticks_msec() - _incensario_ultimo_ms > 300:
		detener_bucle("incensario_loop", 0.18)


# --------------------------------------------------------------------- buses


func _crear_buses() -> void:
	for nombre in BUSES:
		if AudioServer.get_bus_index(nombre) == -1:
			var idx := AudioServer.bus_count
			AudioServer.add_bus(idx)
			AudioServer.set_bus_name(idx, nombre)
			AudioServer.set_bus_send(idx, "Master")
	# Ducking: amplificador dedicado en el bus Musica (no pisa el volumen
	# del usuario, que vive en el volumen del bus).
	var idx_musica := AudioServer.get_bus_index("Musica")
	for i in AudioServer.get_bus_effect_count(idx_musica):
		var efecto := AudioServer.get_bus_effect(idx_musica, i)
		if efecto is AudioEffectAmplify:
			_efecto_duck = efecto
			break
	if _efecto_duck == null:
		_efecto_duck = AudioEffectAmplify.new()
		_efecto_duck.volume_db = 0.0
		AudioServer.add_bus_effect(idx_musica, _efecto_duck)


func _indice_bus(bus: String) -> int:
	var nombre := bus
	match bus.to_lower():
		"musica":
			nombre = "Musica"
		"efectos":
			nombre = "Efectos"
		"ambiente":
			nombre = "Ambiente"
		"interfaz":
			nombre = "Interfaz"
		"master":
			nombre = "Master"
	return AudioServer.get_bus_index(nombre)


func _nombre_bus(bus: String) -> String:
	var idx := _indice_bus(bus)
	return AudioServer.get_bus_name(idx) if idx >= 0 else ""


func set_volumen(bus: String, valor: float) -> void:
	var idx := _indice_bus(bus)
	if idx < 0:
		push_warning("AudioManager: bus desconocido '%s'" % bus)
		return
	var v := clampf(valor, 0.0, 1.0)
	_volumenes[AudioServer.get_bus_name(idx)] = v
	AudioServer.set_bus_volume_db(idx, linear_to_db(maxf(v, 0.0001)))
	AudioServer.set_bus_mute(idx, v <= 0.0)


func get_volumen(bus: String) -> float:
	var nombre := _nombre_bus(bus)
	return float(_volumenes.get(nombre, 1.0)) if nombre != "" else 0.0


func set_mute(bus: String, muteado: bool) -> void:
	var idx := _indice_bus(bus)
	if idx >= 0:
		AudioServer.set_bus_mute(idx, muteado)


func esta_muteado(bus: String) -> bool:
	var idx := _indice_bus(bus)
	return AudioServer.is_bus_mute(idx) if idx >= 0 else false


func volumenes() -> Dictionary:
	return _volumenes.duplicate()


func aplicar_volumenes(datos: Dictionary) -> void:
	for bus in datos:
		set_volumen(String(bus), float(datos[bus]))


func duck_musica(db: float = -5.0, ataque: float = 0.12,
		mantener: float = 0.25, recuperacion: float = 0.8) -> void:
	if _efecto_duck == null:
		return
	if _tween_duck != null and _tween_duck.is_valid():
		_tween_duck.kill()
	_tween_duck = create_tween()
	_tween_duck.tween_property(_efecto_duck, "volume_db", db, ataque)
	_tween_duck.tween_interval(mantener)
	_tween_duck.tween_property(_efecto_duck, "volume_db", 0.0, recuperacion)


# ------------------------------------------------------------------- streams


func _nuevo_player_2d(bus: String) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	p.bus = bus
	add_child(p)
	return p


func _stream(nombre: String) -> AudioStream:
	if _streams.has(nombre):
		return _streams[nombre]
	var ruta := DIR_AUDIO + nombre + ".ogg"
	if not ResourceLoader.exists(ruta):
		push_warning("AudioManager: no existe %s" % ruta)
		_streams[nombre] = null
		return null
	var stream := load(ruta) as AudioStream
	if stream is AudioStreamOggVorbis \
			and (nombre.begins_with("musica_")
				or nombre.begins_with("ambiente_")
				or nombre.ends_with("_loop")):
		(stream as AudioStreamOggVorbis).loop = true
	_streams[nombre] = stream
	return stream


func _precargar() -> void:
	# SFX e interfaz en cache desde el arranque (son pequeños); música y
	# ambiente se cargan al pedirlos para no pagar los 11 loops al inicio.
	for nombre in SFX_POR_EVENTO.values():
		_stream(String(nombre))
	for familia in ["humanoide", "bestia", "arana", "cuervo", "piedra"]:
		for accion in ["despertar", "dolor", "muerte"]:
			_stream("enemigo_%s_%s" % [familia, accion])
	for nombre in ["disparo_daga", "disparo_escopeta", "disparo_ballesta",
			"disparo_cetro", "disparo_canon", "incensario_loop",
			"ascensor_loop", "sin_municion", "recogida_vida",
			"recogida_municion", "recogida_armadura", "sigilo_recogido",
			"carta", "reliquia", "ui_clic", "ui_confirmar", "ui_error",
			"ui_guardar"]:
		_stream(nombre)


# -------------------------------------------------------------------- música


func reproducir_musica(estado: String, fundido: float = 2.0) -> void:
	if estado == _estado_musica and _musica[_musica_activo].playing:
		return
	if not MUSICA_POR_ESTADO.has(estado):
		push_warning("AudioManager: estado de música desconocido '%s'"
			% estado)
		return
	_estado_musica = estado
	_crossfade(_musica, _musica_activo,
		_stream(String(MUSICA_POR_ESTADO[estado])), fundido, true)
	_musica_activo = 1 - _musica_activo


func detener_musica(fundido: float = 1.5) -> void:
	_estado_musica = ""
	_crossfade(_musica, _musica_activo, null, fundido, true)
	_musica_activo = 1 - _musica_activo


func estado_musica() -> String:
	return _estado_musica


func reproducir_ambiente(nombre: String, fundido: float = 2.5) -> void:
	var archivo := String(AMBIENTE_POR_NOMBRE.get(nombre, nombre))
	if archivo == _nombre_ambiente and _ambiente[_ambiente_activo].playing:
		return
	_nombre_ambiente = archivo
	_crossfade(_ambiente, _ambiente_activo, _stream(archivo), fundido,
		false)
	_ambiente_activo = 1 - _ambiente_activo


func ambiente_para_episodio(episodio: int, fundido: float = 2.5) -> void:
	reproducir_ambiente(String(AMBIENTE_POR_EPISODIO.get(episodio, "viento")),
		fundido)


func detener_ambiente(fundido: float = 1.5) -> void:
	_nombre_ambiente = ""
	_crossfade(_ambiente, _ambiente_activo, null, fundido, false)
	_ambiente_activo = 1 - _ambiente_activo


## Crossfade entre el reproductor activo y el libre del par. Con stream
## null solo apaga el activo. Devuelve nada; el llamante alterna su índice.
func _crossfade(par: Array[AudioStreamPlayer], activo: int,
		stream: AudioStream, fundido: float, es_musica: bool) -> void:
	var saliente := par[activo]
	var entrante := par[1 - activo]
	if es_musica and _tween_musica != null and _tween_musica.is_valid():
		_tween_musica.kill()
	if not es_musica and _tween_ambiente != null \
			and _tween_ambiente.is_valid():
		_tween_ambiente.kill()
	var tween := create_tween()
	tween.set_parallel(true)
	if saliente.playing:
		tween.tween_property(saliente, "volume_db", DB_SILENCIO, fundido)
		tween.tween_callback(saliente.stop).set_delay(fundido)
	if stream != null:
		entrante.stream = stream
		entrante.volume_db = DB_SILENCIO
		entrante.play()
		tween.tween_property(entrante, "volume_db", 0.0, fundido)
	if es_musica:
		_tween_musica = tween
	else:
		_tween_ambiente = tween


# ----------------------------------------------------------------------- sfx


func sfx(nombre: String, posicion: Variant = null,
		volumen_db: float = 0.0) -> void:
	_reproducir_sfx(nombre, posicion, volumen_db, "Efectos", true)


func ui(nombre: String, volumen_db: float = 0.0) -> void:
	_reproducir_sfx(nombre, null, volumen_db, "Interfaz", false)


func _reproducir_sfx(nombre: String, posicion: Variant, volumen_db: float,
		bus: String, variar_pitch: bool) -> void:
	var ahora := Time.get_ticks_msec()
	var cooldown := int(COOLDOWN_MS.get(nombre, COOLDOWN_DEFECTO_MS))
	if ahora - int(_ultimo_sfx_ms.get(nombre, -100000)) < cooldown:
		return
	var stream := _stream(nombre)
	if stream == null:
		return
	_ultimo_sfx_ms[nombre] = ahora
	var pitch := _rng.randf_range(0.95, 1.05) if variar_pitch else 1.0
	if posicion is Vector3:
		var p := _pool_3d[_siguiente_3d]
		_siguiente_3d = (_siguiente_3d + 1) % TAM_POOL_3D
		p.stream = stream
		p.bus = bus
		p.volume_db = volumen_db
		p.pitch_scale = pitch
		p.global_position = posicion
		p.play()
	else:
		var p := _pool_2d[_siguiente_2d]
		_siguiente_2d = (_siguiente_2d + 1) % TAM_POOL_2D
		p.stream = stream
		p.bus = bus
		p.volume_db = volumen_db
		p.pitch_scale = pitch
		p.play()


func iniciar_bucle(nombre: String, posicion: Variant = null,
		volumen_db: float = 0.0) -> void:
	if _bucles.has(nombre):
		return
	var stream := _stream(nombre)
	if stream == null:
		return
	if posicion is Vector3:
		var p3 := AudioStreamPlayer3D.new()
		p3.bus = "Efectos"
		p3.unit_size = 3.0
		p3.max_distance = 45.0
		p3.stream = stream
		p3.volume_db = volumen_db
		add_child(p3)
		p3.global_position = posicion
		p3.play()
		_bucles[nombre] = p3
	else:
		var p := _nuevo_player_2d("Efectos")
		p.stream = stream
		p.volume_db = volumen_db
		p.play()
		_bucles[nombre] = p


func detener_bucle(nombre: String, fundido: float = 0.3) -> void:
	if not _bucles.has(nombre):
		return
	var p: Node = _bucles[nombre]
	_bucles.erase(nombre)
	if fundido <= 0.0:
		p.queue_free()
		return
	var tween := create_tween()
	tween.tween_property(p, "volume_db", DB_SILENCIO, fundido)
	tween.tween_callback(p.queue_free)


func bucle_activo(nombre: String) -> bool:
	return _bucles.has(nombre)


# -------------------------------------------------------------------- eventos


func procesar_eventos(eventos: Array) -> void:
	for e in eventos:
		if e is Dictionary:
			reproducir_evento(e)


## Posición 3D del evento si trae "pos" (Vector2 de la sim -> Vector3,
## misma convención que combat_renderer: x, z, -y). null si no trae.
func _posicion_evento(e: Dictionary, z_defecto: float = 1.2) -> Variant:
	var pos: Variant = e.get("pos", null)
	if pos is Vector2:
		return Vector3(pos.x, float(e.get("z", z_defecto)), -pos.y)
	if pos is Vector3:
		return pos
	return null


func reproducir_evento(e: Dictionary) -> void:
	var tipo := String(e.get("tipo", ""))
	match tipo:
		"disparo":
			var arma := String(e.get("arma", ""))
			if arma == "incensario":
				_incensario_ultimo_ms = Time.get_ticks_msec()
				iniciar_bucle("incensario_loop", null, -3.0)
			elif arma != "":
				sfx("disparo_" + arma)
		"recarga_fin":
			sfx("cambio_arma", null, -7.0)
		"enemigo_despierta", "enemigo_aparece":
			sfx("enemigo_%s_despertar" % _familia(e),
				_posicion_evento(e, 1.4))
		"enemigo_danado":
			sfx("impacto_enemigo", _posicion_evento(e))
			if e.has("enemigo"):
				sfx("enemigo_%s_dolor" % _familia(e),
					_posicion_evento(e), -3.0)
		"enemigo_muere":
			sfx("enemigo_%s_muerte" % _familia(e), _posicion_evento(e, 1.0))
		"recogida", "botin":
			_sfx_recogida(String(e.get("recogida", "")),
				_posicion_evento(e, 0.8))
		"movil_inicio":
			iniciar_bucle("ascensor_loop", null, -5.0)
		"movil_llega":
			detener_bucle("ascensor_loop", 0.25)
			sfx("ascensor_llega", _posicion_evento(e, 0.6))
		"jugador_danado":
			sfx("jugador_danado")
			duck_musica(-4.0, 0.08, 0.18, 0.7)
		"jefe_prepara_golpe":
			sfx("jefe_telegrafiado", _posicion_evento(e, 1.6))
			duck_musica(-3.0, 0.15, 0.3, 0.9)
		"jefe_llama_acolitos":
			sfx("jefe_fase", _posicion_evento(e, 1.6), -6.0)
		"cuervo_prepara_picado":
			sfx("enemigo_cuervo_despertar", _posicion_evento(e, 2.2), -6.0)
		"cuervo_picado_inicio":
			sfx("impacto_aire", _posicion_evento(e, 2.0), -4.0)
		"enemigo_envenenado", "veneno_tick":
			sfx("veneno", _posicion_evento(e), -9.0)
		"veneno_bloqueado":
			sfx("escudo_absorbe", null, -6.0)
		# Eventos de vuelo del Heraldo (episodio 4): defensivo, si la sim
		# los emite suenan; si no, no pasa nada.
		"jefe_despega", "jefe_inicia_aterrizaje":
			sfx("jefe_telegrafiado", _posicion_evento(e, 2.4), -4.0)
		"jefe_aterriza":
			sfx("jefe_golpe", _posicion_evento(e, 0.6), -3.0)
		# Telegrafiados y mecánicas de jefe (Fase 5): sin esto el
		# aliento, el veneno en área, la resurrección del Cantor
		# Mayor, su escudo y los huevos de la Madre eran mudos.
		"jefe_prepara_aliento", "jefe_prepara_veneno", \
				"jefe_prepara_resurreccion":
			sfx("jefe_telegrafiado", _posicion_evento(e, 1.6), -3.0)
			duck_musica(-3.0, 0.15, 0.3, 0.9)
		"aliento":
			sfx("explosion", _posicion_evento(e, 1.6), -6.0)
		"veneno_area":
			sfx("veneno", _posicion_evento(e, 0.8), -4.0)
		"jefe_furia":
			sfx("jefe_fase", _posicion_evento(e, 1.6), -2.0)
		"escudo_cristales_levanta":
			sfx("reliquia", _posicion_evento(e, 1.6), -5.0)
		"escudo_cristales_cae", "cristal_destruido":
			sfx("impacto_enemigo", _posicion_evento(e, 1.2), -2.0)
		"escudo_bloquea":
			sfx("escudo_absorbe", _posicion_evento(e, 1.4), -4.0)
		"huevo_puesto":
			sfx("enemigo_arana_despertar", _posicion_evento(e, 0.8),
				-6.0)
		"huevo_eclosiona":
			sfx("enemigo_arana_dolor", _posicion_evento(e, 0.8), -4.0)
		"huevo_destruido", "destructible_danado", \
				"impacto_destructible":
			sfx("impacto_enemigo", _posicion_evento(e, 0.9), -5.0)
		"cantor_resurreccion_falla":
			sfx("enemigo_humanoide_dolor", _posicion_evento(e, 1.4),
				-6.0)
		_:
			if SFX_POR_EVENTO.has(tipo):
				sfx(String(SFX_POR_EVENTO[tipo]), _posicion_evento(e))
			# Ignorados a propósito: salida (lo cubre nivel_completado),
			# enemigo_prepara_ataque y enemigo_falla (demasiado frecuentes;
			# el telegrafiado que importa es el del jefe), veneno_termina.


func _familia(e: Dictionary) -> String:
	var tipo := String(e.get("enemigo", e.get("jefe", "")))
	return String(FAMILIA_ENEMIGO.get(tipo, "humanoide"))


func _sfx_recogida(tipo_recogida: String, posicion: Variant) -> void:
	if tipo_recogida == "vida":
		sfx("recogida_vida", posicion)
	elif tipo_recogida.begins_with("municion_"):
		sfx("recogida_municion", posicion)
	elif tipo_recogida.begins_with("armadura_"):
		sfx("recogida_armadura", posicion)
	elif tipo_recogida.begins_with("sigilo_"):
		sfx("sigilo_recogido")
	elif tipo_recogida != "":
		sfx("recogida_municion", posicion, -4.0)


# ------------------------------------------------------------------- EventBus


func set_escuchar_event_bus(escuchar: bool) -> void:
	escuchar_event_bus = escuchar
	if escuchar:
		_conectar_event_bus()
	elif is_inside_tree() and get_node_or_null("/root/EventBus") != null:
		var bus := get_node("/root/EventBus")
		for senal in ["level_started", "card_chosen", "relic_acquired",
				"game_saved", "game_loaded"]:
			if bus.has_signal(senal):
				for conexion in bus.get_signal_connection_list(senal):
					var callable: Callable = conexion["callable"]
					if callable.get_object() == self:
						bus.disconnect(senal, callable)


func _conectar_event_bus() -> void:
	var bus := get_node_or_null("/root/EventBus")
	if bus == null:
		return
	# Solo señales que no duplican eventos de la sim (ver cabecera).
	if bus.has_signal("level_started") and not bus.is_connected("level_started", _on_level_started):
		bus.connect("level_started", _on_level_started)
	if bus.has_signal("card_chosen") and not bus.is_connected("card_chosen", _on_card_chosen):
		bus.connect("card_chosen", _on_card_chosen)
	if bus.has_signal("relic_acquired") and not bus.is_connected("relic_acquired", _on_relic_acquired):
		bus.connect("relic_acquired", _on_relic_acquired)
	if bus.has_signal("game_saved") and not bus.is_connected("game_saved", _on_game_saved):
		bus.connect("game_saved", _on_game_saved)
	if bus.has_signal("game_loaded") and not bus.is_connected("game_loaded", _on_game_loaded):
		bus.connect("game_loaded", _on_game_loaded)


func _on_level_started(episode: int, _level: int, _secret: bool) -> void:
	ambiente_para_episodio(episode)


func _on_card_chosen(_card_id: StringName) -> void:
	sfx("carta")


func _on_relic_acquired(_relic_id: StringName) -> void:
	sfx("reliquia")


func _on_game_saved(_slot: int) -> void:
	ui("ui_guardar")


func _on_game_loaded(_slot: int) -> void:
	ui("ui_confirmar")
