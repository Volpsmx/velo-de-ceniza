class_name Hud
extends CanvasLayer
## HUD y pantallas (Fases 4-5): vida, armadura, munición, arma,
## sigilos, barra de jefe (nombre/fase), indicador de veneno,
## cartas/reliquias activas con magnitud, mira con hitmarker,
## flash y flecha de daño, mensajes de eventos (jefe, veneno,
## secreto cercano, cantor que resucita, carta/reliquia aplicada),
## automapa-pergamino, pantalla inicial con selector de dificultad,
## pausa con cambio de dificultad, elección 1 de 3 (carta/reliquia)
## con icono/nombre/descripción/rareza, fin de nivel/muerte, fin de
## episodio y controles táctiles.
## Solo presentación: lee CombatSim y emite intenciones por
## señales; nunca modifica la simulación.

signal reanudar
signal reiniciar  # reintentar el nivel/arena actual
signal arena  # ir a la arena Fase 2
signal volver_episodio  # salir de la arena al episodio guardado
signal reiniciar_episodio
signal menu_principal
signal reintentar_carga  # reintentar cargar un nivel que faltaba
signal salir
signal dificultad_elegida(id: String)
signal eleccion(id: String, tipo: String)  # tipo: carta|reliquia
# Fase 5: menús completos, campaña, guardado y opciones.
signal continuar_partida  # cargar el autoguardado
signal abrir_campana
signal abrir_cargar
signal abrir_opciones
signal abrir_creditos
signal guardar_en(ranura: String)
signal cargar_de(ranura: String)
signal borrar_de(ranura: String)
signal nivel_elegido(episodio: int, indice: int, secreto: bool,
		dificultad: String)
signal ajuste_cambiado(clave: String, valor: Variant)
signal siguiente_episodio
signal volver_pantalla  # de subpantalla a menú o pausa (decide main)
signal titulo_aceptado  # tecla/clic en la pantalla de título

## id, nombre, descripción corta (docs/01 §9). Corona solo se
## selecciona si el perfil la desbloqueó (campaña en Verdugo).
const DIFICULTADES: Array = [
	["novicio", "Novicio", "daño enemigo ×0,7 · más suministros"],
	["vigia", "Vigía", "la vigilia tal como fue jurada (×1)"],
	["verdugo", "Verdugo", "daño enemigo ×1,3 · más enemigos"],
	["corona", "Corona", "daño enemigo ×1,6 · sin piedad"],
]
const COLORES_RAREZA := {
	"comun": Color(0.72, 0.70, 0.66), "común": Color(0.72, 0.70, 0.66),
	"rara": Color(0.55, 0.65, 1.0), "raro": Color(0.55, 0.65, 1.0),
	"epica": Color(0.95, 0.75, 0.30), "épica": Color(0.95, 0.75, 0.30),
	"legendaria": Color(1.0, 0.45, 0.25),
	"legendario": Color(1.0, 0.45, 0.25),
}

var eje_tactil := Vector2.ZERO
var mirar_delta := Vector2.ZERO
var saltar_tactil := false
var usar_tactil := false
var disparar_tactil := false
var arma_siguiente_tactil := false
var recargar_tactil := false
var mapa_tactil := false
var bobbing_activo := true  # ajuste Fase 5

var _etiqueta_sala: Label
var _etiqueta_vida: Label
var _etiqueta_armadura: Label
var _etiqueta_municion: Label
var _etiqueta_arma: Label
var _etiqueta_estado: Label
var _etiqueta_progresion: Label
var _etiqueta_mensaje: Label
var _etiqueta_veneno: Label
var _arma: TextureRect
var _mira: TextureRect
var _arma_actual_mostrada: String = ""
var _fogonazo: ColorRect
var _hitmarker: Label
var _flash_dano: ColorRect
var _flash_veneno: ColorRect
var _flecha_dano: Label
var _iconos_sigilo: Dictionary = {}
var _menu: Control
var _pausa: Control
var _fin: Control
var _fin_titulo: Label
var _fin_detalle: Label
var _fin_botones: VBoxContainer
var _eleccion_panel: Control
var _eleccion_titulo: Label
var _eleccion_detalle: Label
var _eleccion_cartas: HBoxContainer
var _eleccion_tipo: String = "carta"
var _eleccion_botones: Array = []
var _jefe_panel: PanelContainer
var _jefe_nombre: Label
var _jefe_barra: ProgressBar
var _jefe_visible_forzado: bool = false
var _jefe_permitido: bool = true
var _botones_dificultad_pausa: Dictionary = {}
var _pausa_info: Label
var _pausa_en_arena: bool = false
var _pausa_boton_arena: Button
var _joy_base: Control
var _joy_boton: Control
var _joy_id: int = -1
var _joy_centro := Vector2.ZERO
var _botones_tactiles: Array = []
var _tactil_activo: bool = false
var _tiempo: float = 0.0
var _retroceso: float = 0.0
var _fogonazo_t: float = 0.0
var _hitmarker_t: float = 0.0
var _flash_t: float = 0.0
var _flecha_t: float = 0.0
var _mensaje_t: float = 0.0
var _veneno_t: float = 0.0
var _automapa: AutomapView
# Fase 5
var _campana: Control
var _campana_caja: VBoxContainer
var _ranuras: Control
var _ranuras_titulo: Label
var _ranuras_caja: VBoxContainer
var _ranuras_modo: String = "cargar"  # cargar | guardar
var _opciones: Control
var _opciones_caja: VBoxContainer
var _creditos: Control
var _menu_boton_continuar: Button
var _menu_info: Label
var _corona_desbloqueada: bool = false
var _dificultad_campana: String = "vigia"
var _botones_dificultad_campana: Dictionary = {}
var _paneles_centrados: Array = []  # [panel, ancho, alto]
# Fase 6: sistema visual de menús + corrección de anclajes.
var _titulo_pantalla: Control
var _titulo_pulsa: Label
var _elementos_combate: Array = []
var _combate_visible: bool = false
var _arma_tam: float = 340.0
var _fuente_display: Font = null
var _textura_particula: Texture2D = null
const TAM_ARMA := {
	"daga": 320.0, "escopeta": 360.0, "ballesta": 400.0,
	"cetro": 340.0, "incensario": 340.0, "canon": 380.0,
}
const ICONOS_MENU := {
	"Continuar": "sigilo_brasa", "Campaña": "sigilo_velo",
	"Cargar partida": "sigilo_ceniza", "Guardar partida": "sigilo_ceniza",
	"Opciones": "icono_armadura", "Créditos": "carta_ojo_vigia",
	"Arena de combate": "icono_municion",
	"Volver al episodio": "sigilo_velo", "Salir": "icono_vida",
	"Volver": "sigilo_ceniza", "Continuar (sin autoguardado)": "sigilo_brasa",
}


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	layer = 10
	if ResourceLoader.exists(
			"res://assets/fonts/NotoSerifDisplay-ExtraBold.ttf"):
		var variacion := FontVariation.new()
		variacion.base_font = load(
			"res://assets/fonts/NotoSerifDisplay-ExtraBold.ttf")
		variacion.spacing_glyph = 2
		_fuente_display = variacion
	_etiqueta_sala = _etiqueta(Vector2(16, 12), 20,
		Color(0.92, 0.80, 0.55))
	_etiqueta_sala.size = Vector2(520, 28)
	_etiqueta_estado = _etiqueta(Vector2(16, 42), 14,
		Color(0.78, 0.75, 0.70))
	_etiqueta_estado.size = Vector2(520, 20)
	_etiqueta_progresion = _etiqueta(Vector2(16, 64), 14,
		Color(0.95, 0.78, 0.45))
	_etiqueta_progresion.size = Vector2(430, 44)
	_etiqueta_progresion.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var ayuda := _etiqueta(Vector2.ZERO, 13, Color(0.70, 0.66, 0.60))
	_anclar(ayuda, Control.PRESET_BOTTOM_LEFT,
		Vector2(16, -28), Vector2(900, 20))
	ayuda.text = "WASD mover · ratón mirar · clic disparar · " \
		+ "Espacio saltar · E usar · R recargar · 1-6/rueda arma · " \
		+ "Shift despacio · Tab automapa · Esc pausa"
	var icono_vida := _icono("icono_vida", Vector2(16, -150))
	_etiqueta_vida = _etiqueta(Vector2.ZERO, 34,
		Color(0.95, 0.88, 0.72))
	_anclar(_etiqueta_vida, Control.PRESET_BOTTOM_LEFT,
		Vector2(64, -148), Vector2(110, 44))
	_etiqueta_veneno = _etiqueta(Vector2.ZERO, 18,
		Color(0.45, 0.95, 0.40))
	_anclar(_etiqueta_veneno, Control.PRESET_BOTTOM_LEFT,
		Vector2(150, -140), Vector2(180, 26))
	_etiqueta_veneno.text = "☠ VENENO"
	_etiqueta_veneno.visible = false
	var icono_armadura := _icono("icono_armadura", Vector2(16, -104))
	_etiqueta_armadura = _etiqueta(Vector2.ZERO, 22,
		Color(0.78, 0.85, 0.95))
	_anclar(_etiqueta_armadura, Control.PRESET_BOTTOM_LEFT,
		Vector2(64, -100), Vector2(220, 30))
	_etiqueta_arma = _etiqueta(Vector2.ZERO, 20,
		Color(0.92, 0.80, 0.55))
	_anclar(_etiqueta_arma, Control.PRESET_BOTTOM_RIGHT,
		Vector2(-346, -104), Vector2(330, 30))
	_etiqueta_arma.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_etiqueta_municion = _etiqueta(Vector2.ZERO, 32,
		Color(0.95, 0.88, 0.72))
	_anclar(_etiqueta_municion, Control.PRESET_BOTTOM_RIGHT,
		Vector2(-346, -72), Vector2(330, 42))
	_etiqueta_municion.horizontal_alignment = \
		HORIZONTAL_ALIGNMENT_RIGHT
	var iconos_sigilo: Array = []
	var x_sigilo := 180
	for sigilo in VeloConstants.SIGILOS:
		var icono := _icono("sigilo_" + sigilo,
			Vector2(x_sigilo, -104))
		icono.modulate = Color(1, 1, 1, 0.18)
		_iconos_sigilo[sigilo] = icono
		iconos_sigilo.append(icono)
		x_sigilo += 48
	if ResourceLoader.exists("res://assets/ui/mira.png"):
		_mira = TextureRect.new()
		_mira.texture = load("res://assets/ui/mira.png")
		_mira.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		_anclar(_mira, Control.PRESET_CENTER,
			Vector2(-16, -16), Vector2(32, 32))
		_mira.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_mira.z_index = 3
		add_child(_mira)
	_hitmarker = _etiqueta(Vector2.ZERO, 26, Color(1.0, 0.45, 0.3))
	_anclar(_hitmarker, Control.PRESET_CENTER,
		Vector2(-14, -20), Vector2(28, 36))
	_hitmarker.text = "✕"
	_hitmarker.modulate.a = 0.0
	_hitmarker.z_index = 3
	_flash_dano = _velo(Color(0.55, 0.05, 0.03, 0.0))
	_flash_veneno = _velo(Color(0.10, 0.45, 0.08, 0.0))
	_flash_dano.z_index = 2
	_flash_veneno.z_index = 2
	_flecha_dano = _etiqueta(Vector2.ZERO, 34,
		Color(1.0, 0.35, 0.25))
	_anclar(_flecha_dano, Control.PRESET_CENTER,
		Vector2(-16, -120), Vector2(32, 44))
	_flecha_dano.pivot_offset = Vector2(16, 22)
	_flecha_dano.text = "▲"
	_flecha_dano.modulate.a = 0.0
	_flecha_dano.z_index = 3
	_etiqueta_mensaje = _etiqueta(Vector2.ZERO, 21,
		Color(0.95, 0.86, 0.62))
	_anclar(_etiqueta_mensaje, Control.PRESET_CENTER_TOP,
		Vector2(-400, 118), Vector2(800, 32))
	_etiqueta_mensaje.horizontal_alignment = \
		HORIZONTAL_ALIGNMENT_CENTER
	_etiqueta_mensaje.z_index = 3
	_arma = TextureRect.new()
	_arma.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_arma.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_anclar(_arma, Control.PRESET_BOTTOM_RIGHT,
		Vector2(-370, -328), Vector2(340, 340))
	_arma.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_arma.z_index = -2
	add_child(_arma)
	_fogonazo = ColorRect.new()
	_fogonazo.color = Color(1.0, 0.72, 0.30, 0.0)
	_anclar(_fogonazo, Control.PRESET_CENTER,
		Vector2(-46, 30), Vector2(92, 26))
	_fogonazo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_fogonazo.z_index = 1
	add_child(_fogonazo)
	_elementos_combate = [_etiqueta_sala, _etiqueta_estado,
		_etiqueta_progresion, ayuda, icono_vida, _etiqueta_vida,
		icono_armadura, _etiqueta_armadura, _etiqueta_arma,
		_etiqueta_municion, _hitmarker, _flecha_dano,
		_etiqueta_mensaje, _arma, _fogonazo] + iconos_sigilo
	if _mira != null:
		_elementos_combate.append(_mira)
	_automapa = AutomapView.new()
	_automapa.z_index = 5
	add_child(_automapa)
	_crear_barra_jefe()
	_crear_titulo()
	_crear_menu()
	_crear_campana()
	_crear_ranuras()
	_crear_opciones()
	_crear_creditos()
	_crear_pausa()
	_crear_fin()
	_crear_eleccion()
	_crear_tactil()
	get_tree().root.size_changed.connect(reajustar_paneles)
	reajustar_paneles()
	mostrar_hud_combate(false)


## Ancla con offsets explícitos. Bajo CanvasLayer, asignar
## `position` tras set_anchors_preset resolvía contra un área
## padre de tamaño 0 y dejaba controles fuera de pantalla
## (arma, números del HUD, mensaje y paneles: Fase 6).
func _anclar(control: Control, preset: int, pos: Vector2,
		tam: Vector2) -> void:
	control.set_anchors_preset(preset)
	control.offset_left = pos.x
	control.offset_top = pos.y
	control.offset_right = pos.x + tam.x
	control.offset_bottom = pos.y + tam.y


func _velo(color: Color) -> ColorRect:
	var velo := ColorRect.new()
	velo.color = color
	velo.set_anchors_preset(Control.PRESET_FULL_RECT)
	velo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(velo)
	return velo


func _etiqueta(pos: Vector2, tam: int, color: Color) -> Label:
	var e := Label.new()
	e.position = pos
	e.add_theme_font_size_override("font_size", tam)
	e.add_theme_color_override("font_color", color)
	e.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.85))
	e.add_theme_constant_override("shadow_offset_x", 1)
	e.add_theme_constant_override("shadow_offset_y", 1)
	e.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(e)
	return e


func _icono(nombre: String, pos: Vector2) -> TextureRect:
	var icono := TextureRect.new()
	var ruta := "res://assets/ui/%s.png" % nombre
	if ResourceLoader.exists(ruta):
		icono.texture = load(ruta)
	icono.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	icono.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_anclar(icono, Control.PRESET_BOTTOM_LEFT, pos, Vector2(42, 42))
	icono.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(icono)
	return icono


# ------------------------------------------------------------ estilos

func _estilo(fondo: Color, borde: Color, ancho_borde: int = 1) \
		-> StyleBoxFlat:
	var estilo := StyleBoxFlat.new()
	estilo.bg_color = fondo
	estilo.border_color = borde
	estilo.set_border_width_all(ancho_borde)
	estilo.set_corner_radius_all(4)
	estilo.set_content_margin_all(14.0)
	return estilo


func _panel(con_marco: bool = true) -> PanelContainer:
	# Marco forjado de la Fase 1 (marco_hud) como 9-slice: piedra,
	# hierro y latón con remaches, centro oscuro opaco. Sustituye
	# al panel plano genérico en todas las pantallas.
	var panel := PanelContainer.new()
	if con_marco and ResourceLoader.exists(
			"res://assets/ui/marco_hud.png"):
		var estilo := StyleBoxTexture.new()
		estilo.texture = load("res://assets/ui/marco_hud.png")
		estilo.texture_margin_left = 76.0
		estilo.texture_margin_right = 76.0
		estilo.texture_margin_top = 48.0
		estilo.texture_margin_bottom = 48.0
		estilo.content_margin_left = 124.0
		estilo.content_margin_right = 124.0
		estilo.content_margin_top = 88.0
		estilo.content_margin_bottom = 62.0
		estilo.modulate_color = Color(1.08, 1.02, 0.95)
		panel.add_theme_stylebox_override("panel", estilo)
	else:
		panel.add_theme_stylebox_override("panel",
			_estilo(Color(0.05, 0.045, 0.06, 0.97),
				Color(0.55, 0.42, 0.20), 2))
	return panel


func _estilo_boton(fondo: Color, borde: Color,
		ancho_izquierdo: int = 3) -> StyleBoxFlat:
	var estilo := StyleBoxFlat.new()
	estilo.bg_color = fondo
	estilo.border_color = borde
	estilo.border_width_left = ancho_izquierdo
	estilo.border_width_top = 1
	estilo.border_width_right = 1
	estilo.border_width_bottom = 1
	estilo.set_corner_radius_all(3)
	estilo.content_margin_left = 18.0
	estilo.content_margin_right = 18.0
	estilo.content_margin_top = 8.0
	estilo.content_margin_bottom = 8.0
	estilo.shadow_color = Color(0, 0, 0, 0.55)
	estilo.shadow_size = 4
	estilo.shadow_offset = Vector2(0, 2)
	return estilo


func _boton(texto: String, alto: float = 52.0) -> Button:
	var boton := Button.new()
	boton.text = texto
	boton.custom_minimum_size = Vector2(0, maxf(alto, 48.0))
	boton.focus_mode = Control.FOCUS_ALL
	if _fuente_display != null:
		boton.add_theme_font_override("font", _fuente_display)
	boton.add_theme_font_size_override("font_size", 19)
	boton.add_theme_color_override("font_color",
		Color(0.92, 0.84, 0.66))
	boton.add_theme_color_override("font_hover_color",
		Color(1.0, 0.93, 0.74))
	boton.add_theme_color_override("font_focus_color",
		Color(1.0, 0.93, 0.74))
	boton.add_theme_color_override("font_pressed_color",
		Color(1.0, 0.80, 0.50))
	boton.add_theme_color_override("font_disabled_color",
		Color(0.48, 0.45, 0.42))
	boton.add_theme_color_override("font_shadow_color",
		Color(0, 0, 0, 0.9))
	boton.add_theme_constant_override("shadow_offset_x", 1)
	boton.add_theme_constant_override("shadow_offset_y", 2)
	# Piedra oscura translúcida con filo de latón a la izquierda;
	# hover/foco encienden la brasa. Nada de gris de motor.
	boton.add_theme_stylebox_override("normal",
		_estilo_boton(Color(0.07, 0.06, 0.08, 0.82),
			Color(0.62, 0.47, 0.22)))
	boton.add_theme_stylebox_override("hover",
		_estilo_boton(Color(0.20, 0.10, 0.05, 0.92),
			Color(1.0, 0.58, 0.22), 6))
	boton.add_theme_stylebox_override("focus",
		_estilo_boton(Color(0.16, 0.09, 0.05, 0.92),
			Color(1.0, 0.72, 0.30), 6))
	boton.add_theme_stylebox_override("pressed",
		_estilo_boton(Color(0.30, 0.14, 0.05, 0.95),
			Color(1.0, 0.80, 0.38), 6))
	boton.add_theme_stylebox_override("disabled",
		_estilo_boton(Color(0.05, 0.05, 0.06, 0.55),
			Color(0.30, 0.26, 0.20), 2))
	var icono_nombre: String = ICONOS_MENU.get(texto, "")
	if icono_nombre != "":
		var ruta_icono := "res://assets/ui/%s.png" % icono_nombre
		if ResourceLoader.exists(ruta_icono):
			boton.icon = load(ruta_icono)
			boton.expand_icon = true
			boton.add_theme_constant_override("icon_max_width", 30)
			boton.alignment = HORIZONTAL_ALIGNMENT_LEFT
	boton.mouse_entered.connect(_boton_resaltar.bind(boton, true))
	boton.mouse_exited.connect(_boton_resaltar.bind(boton, false))
	boton.focus_entered.connect(_boton_resaltar.bind(boton, true))
	boton.focus_exited.connect(_boton_resaltar.bind(boton, false))
	boton.pressed.connect(_sonido_boton)
	return boton


## Resalte con presencia: el botón crece un pelo al pasar el
## ratón o recibir foco de teclado/mando.
func _boton_resaltar(boton: Button, activo: bool) -> void:
	if boton.disabled:
		return
	boton.pivot_offset = boton.size * 0.5
	var destino := Vector2.ONE * (1.035 if activo else 1.0)
	var tween := create_tween()
	tween.tween_property(boton, "scale", destino, 0.12) \
		.set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


## Clic de interfaz si el autoload de audio está presente.
func _sonido_boton() -> void:
	var audio := get_node_or_null("/root/AudioManager")
	if audio != null and audio.has_method("ui"):
		audio.call("ui", "ui_clic")


func _titulo(texto: String, tam: int = 26) -> Label:
	var e := Label.new()
	e.text = texto
	e.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	e.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	if _fuente_display != null:
		e.add_theme_font_override("font", _fuente_display)
	e.add_theme_font_size_override("font_size", tam)
	e.add_theme_color_override("font_color", Color(0.96, 0.83, 0.54))
	e.add_theme_color_override("font_shadow_color",
		Color(0, 0, 0, 0.95))
	e.add_theme_constant_override("shadow_offset_x", 2)
	e.add_theme_constant_override("shadow_offset_y", 3)
	e.add_theme_color_override("font_outline_color",
		Color(0.10, 0.05, 0.02, 0.9))
	e.add_theme_constant_override("outline_size",
		8 if tam >= 40 else 4)
	return e


func _texto(texto: String, tam: int = 16,
		color: Color = Color(0.86, 0.82, 0.74)) -> Label:
	var e := Label.new()
	e.text = texto
	e.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	e.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	e.add_theme_font_size_override("font_size", tam)
	e.add_theme_color_override("font_color", color)
	e.add_theme_color_override("font_shadow_color",
		Color(0, 0, 0, 0.9))
	e.add_theme_constant_override("shadow_offset_x", 1)
	e.add_theme_constant_override("shadow_offset_y", 1)
	return e


func _emblema(tam: float) -> TextureRect:
	var emblema := TextureRect.new()
	if ResourceLoader.exists("res://assets/ui/emblema_velo.png"):
		emblema.texture = load("res://assets/ui/emblema_velo.png")
	emblema.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	emblema.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	emblema.custom_minimum_size = Vector2(tam, tam)
	emblema.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	emblema.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return emblema


func _separador() -> HSeparator:
	var sep := HSeparator.new()
	var estilo := StyleBoxLine.new()
	estilo.color = Color(0.72, 0.54, 0.24, 0.85)
	estilo.thickness = 2
	sep.add_theme_stylebox_override("separator", estilo)
	sep.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return sep


## Fondo de pantalla: arte de la catedral-fortaleza (título para
## título/menú, fondo_menu para el resto), velo para legibilidad,
## ceniza cayendo y brasas subiendo. El mundo 3D se oculta tras
## estas pantallas (main), así ningún sprite se transparenta.
func _fondo_pantalla(es_titulo: bool = false) -> Control:
	var raiz := Control.new()
	raiz.set_anchors_preset(Control.PRESET_FULL_RECT)
	raiz.visible = false
	add_child(raiz)
	var ruta := "res://assets/ui/fondo_titulo.png" if es_titulo \
		else "res://assets/ui/fondo_menu.png"
	if not ResourceLoader.exists(ruta):
		ruta = "res://assets/ui/fondo_menu.png"
	if ResourceLoader.exists(ruta):
		var fondo := TextureRect.new()
		fondo.texture = load(ruta)
		fondo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		fondo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		fondo.set_anchors_preset(Control.PRESET_FULL_RECT)
		fondo.modulate = Color(1.02, 1.0, 1.0) if es_titulo \
			else Color(0.72, 0.70, 0.74)
		fondo.mouse_filter = Control.MOUSE_FILTER_IGNORE
		raiz.add_child(fondo)
	var velo := ColorRect.new()
	velo.color = Color(0.02, 0.02, 0.03, 0.16 if es_titulo else 0.48)
	velo.set_anchors_preset(Control.PRESET_FULL_RECT)
	velo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	raiz.add_child(velo)
	# Viñeta inferior para asentar texto y botones.
	var sombra := ColorRect.new()
	sombra.color = Color(0, 0, 0, 0.42)
	_anclar(sombra, Control.PRESET_BOTTOM_WIDE,
		Vector2(0, -190), Vector2(0, 190))
	sombra.mouse_filter = Control.MOUSE_FILTER_IGNORE
	raiz.add_child(sombra)
	raiz.add_child(_particulas_ceniza())
	raiz.add_child(_particulas_brasa())
	return raiz


func _textura_punto() -> Texture2D:
	if _textura_particula != null:
		return _textura_particula
	var tam := 32
	var imagen := Image.create(tam, tam, false, Image.FORMAT_RGBA8)
	for y in tam:
		for x in tam:
			var d := Vector2(x - tam / 2.0, y - tam / 2.0).length() \
				/ (tam / 2.0)
			var alfa := clampf(1.0 - d, 0.0, 1.0)
			imagen.set_pixel(x, y, Color(1, 1, 1, alfa * alfa))
	_textura_particula = ImageTexture.create_from_image(imagen)
	return _textura_particula


func _particulas_ceniza() -> CPUParticles2D:
	var p := CPUParticles2D.new()
	p.amount = 110
	p.lifetime = 7.0
	p.preprocess = 7.0
	p.position = Vector2(640, -20)
	p.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	p.emission_rect_extents = Vector2(700, 10)
	p.direction = Vector2(0.25, 1)
	p.spread = 18.0
	p.gravity = Vector2(6, 26)
	p.initial_velocity_min = 14.0
	p.initial_velocity_max = 34.0
	p.scale_amount_min = 0.10
	p.scale_amount_max = 0.30
	p.color = Color(0.85, 0.82, 0.78, 0.55)
	p.texture = _textura_punto()
	return p


func _particulas_brasa() -> CPUParticles2D:
	var p := CPUParticles2D.new()
	p.amount = 42
	p.lifetime = 4.5
	p.preprocess = 4.5
	p.position = Vector2(640, 740)
	p.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	p.emission_rect_extents = Vector2(620, 10)
	p.direction = Vector2(-0.15, -1)
	p.spread = 22.0
	p.gravity = Vector2(-4, -30)
	p.initial_velocity_min = 22.0
	p.initial_velocity_max = 52.0
	p.scale_amount_min = 0.08
	p.scale_amount_max = 0.22
	p.color = Color(1.0, 0.55, 0.20, 0.85)
	p.texture = _textura_punto()
	return p


## Entrada con presencia: la pantalla aparece fundiendo desde
## negro ceniza en vez de aparecer de golpe.
func _animar_entrada(raiz: Control) -> void:
	raiz.modulate = Color(1, 1, 1, 0)
	var tween := create_tween()
	tween.tween_property(raiz, "modulate:a", 1.0, 0.45) \
		.set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


func _centrar(panel: PanelContainer, ancho: float,
		alto: float) -> void:
	panel.set_anchors_preset(Control.PRESET_CENTER)
	_paneles_centrados.append([panel, ancho, alto])
	_ajustar_panel(panel, ancho, alto)


## Con escala_ui alta el área útil se reduce (1280x720 / 1,5 =
## 853x480) y un panel fijo de 1080x680 desbordaría con botones
## inalcanzables: cada panel se escala para caber con margen.
func reajustar_paneles() -> void:
	for entrada in _paneles_centrados:
		_ajustar_panel(entrada[0], float(entrada[1]),
			float(entrada[2]))


func _ajustar_panel(panel: PanelContainer, ancho: float,
		alto: float) -> void:
	var vista := Vector2(1280.0, 720.0)
	if is_inside_tree():
		vista = get_viewport().get_visible_rect().size
	var escala := minf(1.0, minf((vista.x - 24.0) / ancho,
		(vista.y - 24.0) / alto))
	escala = maxf(escala, 0.1)
	# Offsets explícitos: `position` bajo CanvasLayer dejaba el
	# panel fuera de pantalla según el momento de la llamada.
	panel.offset_left = -ancho * 0.5
	panel.offset_top = -alto * 0.5
	panel.offset_right = ancho * 0.5
	panel.offset_bottom = alto * 0.5
	panel.pivot_offset = Vector2(ancho, alto) * 0.5
	panel.scale = Vector2.ONE * escala


func _enfocar_primero(botones: Array) -> void:
	for boton in botones:
		if boton is Control and boton.visible \
				and boton.focus_mode != Control.FOCUS_NONE \
				and not (boton is BaseButton and boton.disabled):
			(boton as Control).call_deferred("grab_focus")
			return


# ------------------------------------------------------------ pantallas

func _crear_barra_jefe() -> void:
	_jefe_panel = _panel(false)
	_anclar(_jefe_panel, Control.PRESET_CENTER_TOP,
		Vector2(-330, 14), Vector2(660, 78))
	_jefe_panel.visible = false
	_jefe_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_jefe_panel)
	var caja := VBoxContainer.new()
	caja.add_theme_constant_override("separation", 4)
	caja.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_jefe_panel.add_child(caja)
	_jefe_nombre = _titulo("", 22)
	_jefe_nombre.mouse_filter = Control.MOUSE_FILTER_IGNORE
	caja.add_child(_jefe_nombre)
	_jefe_barra = ProgressBar.new()
	_jefe_barra.custom_minimum_size = Vector2(0, 22)
	_jefe_barra.min_value = 0.0
	_jefe_barra.max_value = 1.0
	_jefe_barra.value = 1.0
	_jefe_barra.show_percentage = false
	_jefe_barra.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_jefe_barra.add_theme_stylebox_override("background",
		_estilo(Color(0.08, 0.05, 0.05, 0.9), Color(0.45, 0.30, 0.16)))
	_jefe_barra.add_theme_stylebox_override("fill",
		_estilo(Color(0.62, 0.10, 0.08, 0.95), Color(0.85, 0.45, 0.20)))
	caja.add_child(_jefe_barra)


func _on_dificultad(id: String) -> void:
	dificultad_elegida.emit(id)


func _marcar_dificultad(registro: Dictionary, actual: String) -> void:
	for id in registro:
		var boton: Button = registro[id]
		boton.modulate = Color(1.25, 1.12, 0.85) if id == actual \
			else Color.WHITE


## Pantalla de título: arte a pantalla completa, emblema y
## título con tratamiento propio; cualquier tecla/clic entra
## al menú principal. Es la primera imagen del juego.
func _crear_titulo() -> void:
	_titulo_pantalla = _fondo_pantalla(true)
	_titulo_pantalla.mouse_filter = Control.MOUSE_FILTER_STOP
	_titulo_pantalla.gui_input.connect(_on_titulo_input)
	var caja := VBoxContainer.new()
	caja.add_theme_constant_override("separation", 6)
	_anclar(caja, Control.PRESET_CENTER_TOP,
		Vector2(-520, 26), Vector2(1040, 430))
	caja.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_titulo_pantalla.add_child(caja)
	caja.add_child(_emblema(168.0))
	var titulo := _titulo("VELO DE CENIZA", 84)
	caja.add_child(titulo)
	caja.add_child(_separador())
	caja.add_child(_texto(
		"— LA VIGILIA BAJO LA CENIZA —", 19,
		Color(0.95, 0.78, 0.45)))
	caja.add_child(_texto(
		"4 episodios · 20 niveles · 4 secretos · 4 jefes", 16,
		Color(0.84, 0.80, 0.72)))
	_titulo_pulsa = _texto(
		"Pulsa una tecla o haz clic para entrar en la vigilia",
		21, Color(1.0, 0.88, 0.62))
	_anclar(_titulo_pulsa, Control.PRESET_CENTER_BOTTOM,
		Vector2(-520, -92), Vector2(1040, 34))
	_titulo_pulsa.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_titulo_pantalla.add_child(_titulo_pulsa)
	var version := _texto("v1.0 · FPS oscuro original en Godot 4",
		13, Color(0.66, 0.62, 0.56))
	_anclar(version, Control.PRESET_BOTTOM_RIGHT,
		Vector2(-430, -34), Vector2(410, 22))
	version.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	version.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_titulo_pantalla.add_child(version)


func mostrar_titulo() -> void:
	ocultar_pantallas()
	_titulo_pantalla.visible = true
	_animar_entrada(_titulo_pantalla)


func _on_titulo_input(evento: InputEvent) -> void:
	if not _titulo_pantalla.visible:
		return
	if (evento is InputEventMouseButton and evento.pressed) \
			or evento is InputEventScreenTouch and evento.pressed:
		_titulo_pantalla.visible = false
		titulo_aceptado.emit()


func _unhandled_key_input(evento: InputEvent) -> void:
	if _titulo_pantalla != null and _titulo_pantalla.visible \
			and evento is InputEventKey and evento.pressed \
			and not evento.echo:
		_titulo_pantalla.visible = false
		titulo_aceptado.emit()
		get_viewport().set_input_as_handled()


## Menú principal sin panel plano: columna de mando a la
## izquierda sobre el arte, emblema y título arriba, la puerta
## de la catedral respirando a la derecha.
func _crear_menu() -> void:
	_menu = _fondo_pantalla(true)
	var caja := VBoxContainer.new()
	caja.add_theme_constant_override("separation", 9)
	_anclar(caja, Control.PRESET_TOP_LEFT,
		Vector2(64, 34), Vector2(430, 660))
	_menu.add_child(caja)
	var fila_titulo := HBoxContainer.new()
	fila_titulo.add_theme_constant_override("separation", 12)
	fila_titulo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	caja.add_child(fila_titulo)
	var emblema := _emblema(92.0)
	emblema.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	fila_titulo.add_child(emblema)
	var titulo := _titulo("VELO\nDE CENIZA", 44)
	titulo.autowrap_mode = TextServer.AUTOWRAP_OFF
	titulo.custom_minimum_size = Vector2(320, 112)
	titulo.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	titulo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	fila_titulo.add_child(titulo)
	caja.add_child(_separador())
	var descripcion := _texto(
		"Campaña completa: 4 episodios, 20 niveles, "
		+ "4 secretos y 4 jefes bajo la ceniza.", 15)
	descripcion.custom_minimum_size = Vector2(430, 0)
	descripcion.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	caja.add_child(descripcion)
	_menu_info = _texto("", 14, Color(0.88, 0.76, 0.52))
	_menu_info.custom_minimum_size = Vector2(430, 0)
	_menu_info.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	caja.add_child(_menu_info)
	_menu_boton_continuar = _boton("Continuar", 52.0)
	_menu_boton_continuar.pressed.connect(
		func() -> void: continuar_partida.emit())
	caja.add_child(_menu_boton_continuar)
	var boton_campana := _boton("Campaña", 52.0)
	boton_campana.pressed.connect(
		func() -> void: abrir_campana.emit())
	caja.add_child(boton_campana)
	var boton_cargar := _boton("Cargar partida", 52.0)
	boton_cargar.pressed.connect(
		func() -> void: abrir_cargar.emit())
	caja.add_child(boton_cargar)
	var boton_opciones := _boton("Opciones", 52.0)
	boton_opciones.pressed.connect(
		func() -> void: abrir_opciones.emit())
	caja.add_child(boton_opciones)
	var boton_creditos := _boton("Créditos", 52.0)
	boton_creditos.pressed.connect(
		func() -> void: abrir_creditos.emit())
	caja.add_child(boton_creditos)
	var boton_arena := _boton("Arena de combate", 52.0)
	boton_arena.pressed.connect(func() -> void: arena.emit())
	caja.add_child(boton_arena)
	var boton_salir := _boton("Salir", 52.0)
	boton_salir.pressed.connect(func() -> void: salir.emit())
	caja.add_child(boton_salir)
	var ayuda := _texto(
		"WASD · ratón · E usar · Tab automapa · Esc pausa",
		13, Color(0.72, 0.68, 0.62))
	_anclar(ayuda, Control.PRESET_BOTTOM_LEFT,
		Vector2(64, -36), Vector2(560, 22))
	ayuda.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	ayuda.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_menu.add_child(ayuda)
	_menu.set_meta("boton_campana", boton_campana)


func mostrar_menu(dificultad_actual: String,
		hay_continuar: bool = false,
		corona_desbloqueada: bool = false,
		info: String = "") -> void:
	ocultar_pantallas()
	_corona_desbloqueada = corona_desbloqueada
	_dificultad_campana = dificultad_actual
	_menu_boton_continuar.disabled = not hay_continuar
	_menu_boton_continuar.text = "Continuar" if hay_continuar \
		else "Continuar (sin autoguardado)"
	_menu_info.text = info
	_menu.visible = true
	_animar_entrada(_menu)
	_enfocar_primero([_menu_boton_continuar,
		_menu.get_meta("boton_campana")])


func _crear_pausa() -> void:
	_pausa = _fondo_pantalla()
	var panel := _panel()
	_centrar(panel, 720.0, 712.0)
	_pausa.add_child(panel)
	var caja := VBoxContainer.new()
	caja.add_theme_constant_override("separation", 9)
	panel.add_child(caja)
	caja.add_child(_titulo("VELO DE CENIZA — Pausa", 28))
	caja.add_child(_separador())
	_pausa_info = _texto("", 14, Color(0.80, 0.72, 0.52))
	caja.add_child(_pausa_info)
	var boton_continuar := _boton("Continuar", 52.0)
	boton_continuar.pressed.connect(func() -> void: reanudar.emit())
	caja.add_child(boton_continuar)
	var boton_reintentar := _boton(
		"Reintentar nivel (estado de entrada)", 52.0)
	boton_reintentar.pressed.connect(func() -> void: reiniciar.emit())
	caja.add_child(boton_reintentar)
	var fila_guardado := HBoxContainer.new()
	fila_guardado.add_theme_constant_override("separation", 8)
	fila_guardado.alignment = BoxContainer.ALIGNMENT_CENTER
	caja.add_child(fila_guardado)
	var boton_guardar := _boton("Guardar partida", 52.0)
	boton_guardar.custom_minimum_size = Vector2(170, 52)
	boton_guardar.pressed.connect(
		func() -> void: guardar_en.emit("__abrir__"))
	fila_guardado.add_child(boton_guardar)
	var boton_cargar_p := _boton("Cargar partida", 52.0)
	boton_cargar_p.custom_minimum_size = Vector2(170, 52)
	boton_cargar_p.pressed.connect(
		func() -> void: abrir_cargar.emit())
	fila_guardado.add_child(boton_cargar_p)
	var boton_opciones_p := _boton("Opciones", 52.0)
	boton_opciones_p.custom_minimum_size = Vector2(140, 52)
	boton_opciones_p.pressed.connect(
		func() -> void: abrir_opciones.emit())
	fila_guardado.add_child(boton_opciones_p)
	_pausa_boton_arena = _boton("Arena de combate", 52.0)
	_pausa_boton_arena.pressed.connect(_on_boton_arena_pausa)
	caja.add_child(_pausa_boton_arena)
	caja.add_child(_texto(
		"Cambiar dificultad reinicia el episodio actual:", 15,
		Color(0.92, 0.80, 0.55)))
	var fila := HBoxContainer.new()
	fila.add_theme_constant_override("separation", 8)
	fila.alignment = BoxContainer.ALIGNMENT_CENTER
	caja.add_child(fila)
	for entrada in DIFICULTADES:
		var id: String = entrada[0]
		var boton := _boton(String(entrada[1]), 52.0)
		boton.custom_minimum_size = Vector2(118, 52)
		boton.tooltip_text = String(entrada[2])
		boton.pressed.connect(_on_dificultad.bind(id))
		fila.add_child(boton)
		_botones_dificultad_pausa[id] = boton
	var boton_salir := _boton("Salir", 52.0)
	boton_salir.pressed.connect(func() -> void: salir.emit())
	caja.add_child(boton_salir)
	_pausa.set_meta("boton_continuar", boton_continuar)




func _on_boton_arena_pausa() -> void:
	if _pausa_en_arena:
		volver_episodio.emit()
	else:
		arena.emit()


func mostrar_pausa(visible_pausa: bool, dificultad_actual: String = "",
		info: String = "", en_arena: bool = false) -> void:
	if not visible_pausa:
		_pausa.visible = false
		return
	_pausa_en_arena = en_arena
	_pausa_info.text = info
	_pausa_boton_arena.text = "Volver al episodio" if en_arena \
		else "Arena de combate"
	_marcar_dificultad(_botones_dificultad_pausa, dificultad_actual)
	_pausa.visible = true
	_animar_entrada(_pausa)
	_enfocar_primero([_pausa.get_meta("boton_continuar")])


func _crear_fin() -> void:
	_fin = _fondo_pantalla()
	var panel := _panel()
	_centrar(panel, 680.0, 660.0)
	_fin.add_child(panel)
	var caja := VBoxContainer.new()
	caja.add_theme_constant_override("separation", 12)
	panel.add_child(caja)
	caja.add_child(_emblema(84.0))
	_fin_titulo = _titulo("", 34)
	caja.add_child(_fin_titulo)
	caja.add_child(_separador())
	_fin_detalle = _texto("", 17)
	caja.add_child(_fin_detalle)
	_fin_botones = VBoxContainer.new()
	_fin_botones.add_theme_constant_override("separation", 10)
	caja.add_child(_fin_botones)


## acciones: Array de [id, etiqueta]; ids: reintentar, episodio,
## arena, volver, menu, reintentar_carga, salir. Sin botones muertos:
## cada id emite su señal y main decide el flujo.
func mostrar_fin(titulo: String, detalle: String,
		acciones: Array = [["reintentar", "Reintentar nivel"],
			["episodio", "Reiniciar episodio (E1M1)"],
			["arena", "Arena de combate"],
			["salir", "Salir"]]) -> void:
	ocultar_pantallas()
	_fin_titulo.text = titulo
	_fin_detalle.text = detalle
	for hijo in _fin_botones.get_children():
		hijo.queue_free()
	var botones: Array = []
	for accion in acciones:
		var boton := _boton(String(accion[1]), 54.0)
		boton.pressed.connect(_on_accion.bind(String(accion[0])))
		_fin_botones.add_child(boton)
		botones.append(boton)
	_fin.visible = true
	_animar_entrada(_fin)
	_enfocar_primero(botones)


func _on_accion(id: String) -> void:
	match id:
		"reintentar":
			reiniciar.emit()
		"episodio":
			reiniciar_episodio.emit()
		"arena":
			arena.emit()
		"volver":
			volver_episodio.emit()
		"campana":
			abrir_campana.emit()
		"siguiente_episodio":
			siguiente_episodio.emit()
		"menu":
			menu_principal.emit()
		"reintentar_carga":
			reintentar_carga.emit()
		"salir":
			salir.emit()


func _crear_eleccion() -> void:
	_eleccion_panel = _fondo_pantalla()
	var panel := _panel()
	_centrar(panel, 1160.0, 712.0)
	_eleccion_panel.add_child(panel)
	var caja := VBoxContainer.new()
	caja.add_theme_constant_override("separation", 10)
	panel.add_child(caja)
	_eleccion_titulo = _titulo("", 32)
	caja.add_child(_eleccion_titulo)
	_eleccion_detalle = _texto("", 15)
	caja.add_child(_eleccion_detalle)
	_eleccion_cartas = HBoxContainer.new()
	_eleccion_cartas.add_theme_constant_override("separation", 16)
	_eleccion_cartas.alignment = BoxContainer.ALIGNMENT_CENTER
	caja.add_child(_eleccion_cartas)
	caja.add_child(_texto(
		"Elige una (clic, toque, flechas + Enter o teclas 1-3).",
		14, Color(0.62, 0.60, 0.56)))


## opciones: Array de Dictionary {id, nombre, descripcion, rareza,
## icono} donde icono es una ruta de recurso o "" (se usa el marco del HUD
## como respaldo si el arte aún no existe). tipo: carta|reliquia.
func mostrar_eleccion(titulo: String, detalle: String,
		opciones: Array, tipo: String) -> void:
	ocultar_pantallas()
	_eleccion_tipo = tipo
	_eleccion_titulo.text = titulo
	_eleccion_detalle.text = detalle
	for hijo in _eleccion_cartas.get_children():
		hijo.queue_free()
	_eleccion_botones = []
	if opciones.is_empty():
		# Nunca una pantalla sin salida: continuar sin elegir.
		var boton := _boton("Continuar", 64.0)
		boton.custom_minimum_size = Vector2(320, 64)
		boton.pressed.connect(_on_eleccion.bind(""))
		_eleccion_cartas.add_child(boton)
		_eleccion_botones.append(boton)
	for i in opciones.size():
		var opcion: Dictionary = opciones[i]
		var boton := _boton("", 370.0)
		boton.custom_minimum_size = Vector2(288, 370)
		var color_rareza: Color = COLORES_RAREZA.get(
			String(opcion.get("rareza", "")).to_lower(),
			Color(0.62, 0.47, 0.22))
		boton.add_theme_stylebox_override("normal",
			_estilo_boton(Color(0.07, 0.06, 0.08, 0.92),
				color_rareza, 5))
		boton.add_theme_stylebox_override("hover",
			_estilo_boton(Color(0.20, 0.10, 0.05, 0.95),
				color_rareza.lightened(0.35), 7))
		boton.add_theme_stylebox_override("focus",
			_estilo_boton(Color(0.16, 0.09, 0.05, 0.95),
				color_rareza.lightened(0.45), 7))
		boton.pressed.connect(
			_on_eleccion.bind(String(opcion.get("id", ""))))
		var caja := VBoxContainer.new()
		caja.add_theme_constant_override("separation", 8)
		caja.set_anchors_preset(Control.PRESET_FULL_RECT)
		caja.offset_left = 16
		caja.offset_top = 16
		caja.offset_right = -16
		caja.offset_bottom = -16
		caja.mouse_filter = Control.MOUSE_FILTER_IGNORE
		boton.add_child(caja)
		var icono := TextureRect.new()
		var ruta_icono := String(opcion.get("icono", ""))
		if ruta_icono == "" or not ResourceLoader.exists(ruta_icono):
			ruta_icono = "res://assets/ui/marco_hud.png"
		if ResourceLoader.exists(ruta_icono):
			icono.texture = load(ruta_icono)
		icono.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icono.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		icono.custom_minimum_size = Vector2(0, 160)
		icono.mouse_filter = Control.MOUSE_FILTER_IGNORE
		caja.add_child(icono)
		var nombre := _titulo(String(opcion.get("nombre",
			opcion.get("id", "?"))), 23)
		nombre.mouse_filter = Control.MOUSE_FILTER_IGNORE
		caja.add_child(nombre)
		var rareza := String(opcion.get("rareza", ""))
		var etiqueta_rareza := _texto(
			"%d · %s" % [i + 1, rareza.capitalize()], 16,
			COLORES_RAREZA.get(rareza.to_lower(),
				Color(0.80, 0.76, 0.66)))
		etiqueta_rareza.mouse_filter = Control.MOUSE_FILTER_IGNORE
		caja.add_child(etiqueta_rareza)
		var descripcion := _texto(
			String(opcion.get("descripcion", "")), 16)
		descripcion.mouse_filter = Control.MOUSE_FILTER_IGNORE
		caja.add_child(descripcion)
		_eleccion_cartas.add_child(boton)
		_eleccion_botones.append(boton)
	_eleccion_panel.visible = true
	_animar_entrada(_eleccion_panel)
	_enfocar_primero(_eleccion_botones)


func _on_eleccion(id: String) -> void:
	# Un solo avance: se oculta antes de emitir y main guarda estado.
	if not _eleccion_panel.visible:
		return
	_eleccion_panel.visible = false
	eleccion.emit(id, _eleccion_tipo)


func ocultar_pantallas() -> void:
	if _titulo_pantalla != null:
		_titulo_pantalla.visible = false
	_menu.visible = false
	_pausa.visible = false
	_fin.visible = false
	_eleccion_panel.visible = false
	if _campana != null:
		_campana.visible = false
	if _ranuras != null:
		_ranuras.visible = false
	if _opciones != null:
		_opciones.visible = false
	if _creditos != null:
		_creditos.visible = false


## Todo el HUD de combate solo en juego: en título/menús/pausa
## ninguna etiqueta, arma ni icono se transparenta tras el arte.
func mostrar_hud_combate(visible_combate: bool) -> void:
	_combate_visible = visible_combate
	for elemento in _elementos_combate:
		(elemento as Control).visible = visible_combate
	if not visible_combate:
		_etiqueta_veneno.visible = false
		_hitmarker.modulate.a = 0.0
		_fogonazo.color.a = 0.0


# ------------------------------------------------------------ táctil

func _crear_tactil() -> void:
	_joy_base = Control.new()
	_anclar(_joy_base, Control.PRESET_BOTTOM_LEFT,
		Vector2(30, -330), Vector2(160, 160))
	_joy_base.visible = false
	add_child(_joy_base)
	_joy_boton = ColorRect.new()
	_joy_boton.color = Color(0.8, 0.7, 0.5, 0.35)
	_joy_boton.size = Vector2(64, 64)
	_joy_boton.position = Vector2(48, 48)
	_joy_base.add_child(_joy_boton)
	var botones := [
		["Disparar", Vector2(-150, -300)], ["Usar", Vector2(-270, -210)],
		["Saltar", Vector2(-150, -190)], ["Arma", Vector2(-270, -300)],
		["Recargar", Vector2(-390, -210)],
		["Mapa", Vector2(-150, -410)],
		["Pausa", Vector2(-150, 16)],
	]
	for par in botones:
		var boton := Button.new()
		boton.text = par[0]
		boton.custom_minimum_size = Vector2(104, 72)
		boton.size = Vector2(104, 72)
		boton.focus_mode = Control.FOCUS_NONE
		_anclar(boton, Control.PRESET_BOTTOM_RIGHT
			if par[0] != "Pausa" else Control.PRESET_TOP_RIGHT,
			par[1], Vector2(104, 72))
		boton.visible = false
		match par[0]:
			"Disparar":
				boton.button_down.connect(
					func() -> void: disparar_tactil = true)
				boton.button_up.connect(
					func() -> void: disparar_tactil = false)
			"Usar":
				boton.button_down.connect(
					func() -> void: usar_tactil = true)
			"Saltar":
				boton.button_down.connect(
					func() -> void: saltar_tactil = true)
			"Arma":
				boton.button_down.connect(
					func() -> void: arma_siguiente_tactil = true)
			"Recargar":
				boton.button_down.connect(
					func() -> void: recargar_tactil = true)
			"Mapa":
				boton.button_down.connect(
					func() -> void: mapa_tactil = true)
			"Pausa":
				# Esc táctil: misma acción que la tecla, la procesa main.
				boton.button_down.connect(func() -> void:
					var evento := InputEventAction.new()
					evento.action = "pause_game"
					evento.pressed = true
					Input.parse_input_event(evento))
		add_child(boton)
		_botones_tactiles.append(boton)


## Controles táctiles solo jugando: en menú/elección/fin los botones
## de pantalla mandan y el joystick no debe robar toques.
func set_controles_tactiles(activos: bool) -> void:
	_tactil_activo = activos and DisplayServer.is_touchscreen_available()
	_joy_base.visible = _tactil_activo
	for boton in _botones_tactiles:
		boton.visible = _tactil_activo
	if not activos:
		_joy_id = -1
		eje_tactil = Vector2.ZERO
		mirar_delta = Vector2.ZERO
		disparar_tactil = false
		usar_tactil = false
		saltar_tactil = false
		recargar_tactil = false
		mapa_tactil = false
		arma_siguiente_tactil = false
		if _joy_boton != null:
			_joy_boton.position = Vector2(48, 48)


func _sobre_boton_tactil(posicion: Vector2) -> bool:
	for boton in _botones_tactiles:
		if boton.visible and boton.get_global_rect().has_point(posicion):
			return true
	return false


## dormidos: solo con Campana de vigía (la sim devuelve []
## sin la reliquia); ver automap_view.mostrar.
func mostrar_automapa(lineas: Array, jugador: Vector2,
		yaw: float, dormidos: Array = []) -> void:
	_automapa.mostrar(lineas, jugador, yaw, dormidos)


func ocultar_automapa() -> void:
	_automapa.ocultar()


func mensaje(texto: String, segundos: float = 2.6) -> void:
	_mensaje_t = segundos
	_etiqueta_mensaje.text = texto


func _nombre_recogida(tipo: String) -> String:
	var nombres := {
		"vida": "vida", "armadura_cuero": "armadura de cuero",
		"armadura_placas": "armadura de placas",
		"municion_cartuchos": "cartuchos",
		"municion_virotes": "virotes",
		"municion_cristales": "cristales",
		"municion_aceite": "aceite",
		"municion_nucleos": "núcleos",
		"sigilo_brasa": "sigilo de brasa",
		"sigilo_velo": "sigilo de velo",
		"sigilo_ceniza": "sigilo de ceniza",
		"arma_escopeta": "escopeta de trinchera",
		"arma_ballesta": "ballesta de repetición",
		"arma_cetro": "cetro de cristal",
		"arma_incensario": "incensario de guerra",
		"arma_canon": "cañón de asedio portátil",
	}
	return String(nombres.get(tipo, tipo.replace("_", " ")))


func _nombre_enemigo(tipo_crudo: String) -> String:
	var tipo := tipo_crudo.trim_prefix("enemigo_") \
		.trim_prefix("jefe_")
	var defn: Dictionary = EnemyCatalog.ENEMIGOS.get(tipo, {})
	if defn.has("nombre"):
		return String(defn["nombre"])
	return tipo.replace("_", " ").capitalize()


# ------------------------------------------------------------ eventos

func procesar_eventos(eventos: Array, yaw_jugador: float) -> void:
	for e in eventos:
		match String(e.get("tipo", "")):
			"disparo":
				_retroceso = 1.0
				if e.get("arma", "") != "daga":
					_fogonazo_t = 0.07
			"impacto_enemigo", "enemigo_danado", "jefe_danado":
				_hitmarker_t = 0.16
			"jugador_danado":
				_flash_t = 0.45
				if e.get("tiene_angulo", false):
					_flecha_t = 0.9
					var relativo: float = wrapf(
						yaw_jugador - float(e.get("angulo_desde", 0.0)),
						-PI, PI)
					_flecha_dano.rotation = -relativo
			"jugador_envenenado", "veneno_aplicado":
				var duracion := float(e.get("duracion_s",
					e.get("duracion", 0.0)))
				if duracion <= 0.0 and e.has("duracion_ticks"):
					duracion = float(e["duracion_ticks"]) / 60.0
				_veneno_t = maxf(_veneno_t,
					duracion if duracion > 0.0 else 4.0)
				mensaje("¡Veneno en la sangre!", 2.2)
			"veneno_fin", "jugador_desvenenado", "veneno_termina":
				_veneno_t = 0.0
			"recogida", "botin":
				mensaje("Recogido: %s"
					% _nombre_recogida(String(e.get("recogida", ""))),
					2.4)
			"enemigo_muere":
				mensaje("%s ha caído"
					% _nombre_enemigo(String(e.get("enemigo", ""))), 2.4)
			"jefe_aparece":
				_jefe_visible_forzado = true
				mensaje("⚔ %s" % String(e.get("nombre",
					_nombre_enemigo(String(e.get("jefe",
						e.get("id", "jefe")))))), 3.6)
			"jefe_fase":
				_jefe_visible_forzado = true
				mensaje("%s — ¡fase %s!" % [
					String(e.get("nombre", "El jefe")),
					str(e.get("fase", "?"))], 3.0)
			"jefe_muere":
				_jefe_visible_forzado = false
				_jefe_panel.visible = false
				mensaje("%s ha caído. La catedral respira."
					% String(e.get("nombre", "El jefe")), 4.0)
			"escudo_cristales_levanta":
				mensaje("El Cantor Mayor se protege tras sus cristales. "
					+ "Rómpelos para herirlo.", 3.4)
			"escudo_cristales_cae":
				mensaje("¡El escudo de cristales ha caído!", 3.0)
			"jefe_furia":
				mensaje("¡Vharok entra en furia!", 3.0)
			"cantor_resucita", "enemigo_resucita":
				mensaje("El Cantor levanta a los caídos…", 2.8)
			"secreto_cercano":
				# Sin spam: solo si no hay otro mensaje en pantalla.
				if _mensaje_t <= 0.0:
					mensaje("Algo resuena tras la pared…", 2.0)
			"carta_aplicada":
				mensaje("Carta activa: %s" % String(e.get("nombre",
					String(e.get("carta", e.get("id", "")))
						.replace("_", " ").capitalize())), 3.2)
			"reliquia_aplicada":
				mensaje("Reliquia: %s" % String(e.get("nombre",
					String(e.get("reliquia", e.get("id", "")))
						.replace("_", " ").capitalize())), 3.2)
			"recarga_inicio":
				mensaje("Recargando…", 1.2)
			"sigilo_falta":
				mensaje("Sellado. Necesitas el sigilo de %s."
					% String(e.get("sigilo", "")))
			"secreto_encontrado":
				mensaje("¡Secreto encontrado! (%d de %d)"
					% [int(e.get("encontrados", 0)),
						int(e.get("total", 0))], 3.2)
			"pared_secreta_abre":
				mensaje("La pared se mueve…")
			"interruptor":
				mensaje("Algo se mueve en la catedral…")
			"trampa_activada":
				mensaje("¡El techo cae!", 1.6)
			"teletransporte":
				mensaje("La ceniza te escupe en otro lugar.")
			"movil_inicio":
				if e.get("movil", "") == "ascensor":
					mensaje("El ascensor se mueve.", 1.6)


# ------------------------------------------------------------ actualizar

## extra (opcional, lo construye main): {dificultad: String,
## progresion_texto: String con cartas/reliquias y magnitudes}.
func actualizar(sim: CombatSim, nombre_sala: String, delta: float,
		moviendo: bool, extra: Dictionary = {}) -> void:
	_tiempo += delta
	if _titulo_pantalla != null and _titulo_pantalla.visible \
			and _titulo_pulsa != null:
		_titulo_pulsa.modulate.a = 0.62 \
			+ 0.38 * absf(sin(_tiempo * 2.2))
	_etiqueta_sala.text = nombre_sala
	var dificultad := String(extra.get("dificultad", ""))
	_etiqueta_estado.text = "Enemigos restantes: %d · Eliminados: %d%s" \
		% [sim.enemigos_vivos().size(), sim.eliminados,
			" · " + dificultad if dificultad != "" else ""]
	var texto_prog := String(extra.get("progresion_texto", ""))
	_etiqueta_progresion.text = texto_prog
	_etiqueta_progresion.visible = _combate_visible \
		and texto_prog != ""
	_etiqueta_vida.text = str(int(ceil(sim.vida)))
	_etiqueta_vida.add_theme_color_override("font_color",
		Color(0.95, 0.40, 0.32) if sim.vida <= 30.0
		else Color(0.92, 0.85, 0.70))
	_actualizar_veneno(sim, delta)
	_actualizar_jefe(sim)
	_etiqueta_armadura.text = "%d %s" % [int(ceil(sim.armadura)),
		sim.tipo_armadura]
	var defn: Dictionary = WeaponCatalog.ARMAS.get(sim.arma_actual, {})
	_etiqueta_arma.text = String(defn.get("nombre", sim.arma_actual)) + (
		" (recargando)" if sim.arma_estado == "recargando" else "")
	if String(defn.get("municion", "")) == "":
		_etiqueta_municion.text = "—"
	elif int(defn.get("cargador", 0)) > 0:
		_etiqueta_municion.text = "%d / %d" % [
			int(sim.cargadores.get(sim.arma_actual, 0)),
			int(sim.municion.get(defn["municion"], 0))]
	else:
		_etiqueta_municion.text = str(
			int(sim.municion.get(defn["municion"], 0)))
	for sigilo in _iconos_sigilo:
		_iconos_sigilo[sigilo].modulate = Color(1, 1, 1,
			1.0 if sim.sigilos.has(sigilo) else 0.18)
	if _arma_actual_mostrada != sim.arma_actual:
		_arma_actual_mostrada = sim.arma_actual
		var ruta := "res://assets/sprites/%s.png" \
			% String(defn.get("sprite", ""))
		_arma.texture = load(ruta) if ResourceLoader.exists(ruta) \
			else null
		_arma_tam = float(TAM_ARMA.get(sim.arma_actual, 340.0))
	_retroceso = maxf(0.0, _retroceso - delta * 7.0)
	var balanceo := sin(_tiempo * 9.0) * 8.0 \
		if moviendo and bobbing_activo else 0.0
	var bajada := 130.0 if sim.arma_estado in ["bajando", "subiendo"] \
		else 0.0
	# Vista de arma abajo a la derecha, ~47 % del alto de pantalla
	# (antes 460 px y, por el anclaje roto, fuera de pantalla).
	var desplaza := Vector2(balanceo * 0.6,
		absf(balanceo) + _retroceso * 26.0 + bajada)
	_arma.offset_left = -30.0 - _arma_tam + desplaza.x
	_arma.offset_right = -30.0 + desplaza.x
	_arma.offset_top = 12.0 - _arma_tam + desplaza.y
	_arma.offset_bottom = 12.0 + desplaza.y
	_fogonazo_t = maxf(0.0, _fogonazo_t - delta)
	_fogonazo.color.a = 0.75 if _fogonazo_t > 0.0 else 0.0
	_hitmarker_t = maxf(0.0, _hitmarker_t - delta)
	_hitmarker.modulate.a = 1.0 if _hitmarker_t > 0.0 else 0.0
	_flash_t = maxf(0.0, _flash_t - delta)
	_flash_dano.color.a = _flash_t * 0.75
	_flecha_t = maxf(0.0, _flecha_t - delta)
	_flecha_dano.modulate.a = clampf(_flecha_t, 0.0, 1.0)
	_mensaje_t = maxf(0.0, _mensaje_t - delta)
	if _mensaje_t <= 0.0:
		_etiqueta_mensaje.text = ""


func _actualizar_veneno(sim: CombatSim, delta: float) -> void:
	# Contrato Fase 4: campo aún por cerrar; se aceptan varias formas.
	var restante := 0.0
	var veneno: Variant = sim.get("veneno_restante_s")
	if veneno == null:
		veneno = sim.get("veneno_restante")
	if veneno != null:
		restante = float(veneno)
	elif sim.get("veneno_ticks") != null:
		restante = float(sim.get("veneno_ticks")) / 60.0
	elif sim.get("envenenado") == true:
		restante = maxf(_veneno_t, 0.1)
	_veneno_t = maxf(0.0, maxf(restante, _veneno_t - delta)
		if restante <= 0.0 else restante)
	_etiqueta_veneno.visible = _combate_visible and _veneno_t > 0.0
	if _veneno_t > 0.0:
		_etiqueta_veneno.text = "☠ VENENO %.0f s" % ceil(_veneno_t)
		_etiqueta_veneno.modulate.a = 0.65 \
			+ 0.35 * absf(sin(_tiempo * 6.0))
		_flash_veneno.color.a = 0.10 + 0.05 * absf(sin(_tiempo * 6.0))
	else:
		_flash_veneno.color.a = 0.0


## En menú/elección/fin la barra no debe tapar la pantalla.
func set_barra_jefe_permitida(permitida: bool) -> void:
	_jefe_permitido = permitida
	if not permitida and _jefe_panel != null:
		_jefe_panel.visible = false


func _actualizar_jefe(sim: CombatSim) -> void:
	if not _jefe_permitido:
		_jefe_panel.visible = false
		return
	var jefe: Variant = sim.get("jefe_actual")
	if jefe is Dictionary and not (jefe as Dictionary).is_empty():
		var datos: Dictionary = jefe
		var vida_max := float(datos.get("vida_max", 0.0))
		var vida := float(datos.get("vida", 0.0))
		if vida_max > 0.0 and vida > 0.0:
			_jefe_visible_forzado = true
			_jefe_panel.visible = true
			var fase := int(datos.get("fase", 1))
			_jefe_nombre.text = "%s · Fase %d" % [
				String(datos.get("nombre",
					_nombre_enemigo(String(datos.get("id", "jefe"))))),
				fase]
			_jefe_barra.value = clampf(vida / vida_max, 0.0, 1.0)
			return
	if not _jefe_visible_forzado:
		_jefe_panel.visible = false
	elif jefe == null:
		# Apareció por evento pero la lógica aún no expone jefe_actual:
		# barra llena con nombre genérico hasta que muera o aparezca.
		_jefe_panel.visible = true
		if _jefe_nombre.text == "":
			_jefe_nombre.text = "Jefe"
		_jefe_barra.value = 1.0


func _unhandled_input(evento: InputEvent) -> void:
	# Atajos 1-3 solo en la pantalla de elección.
	if not _eleccion_panel.visible:
		return
	if evento is InputEventKey and evento.pressed \
			and not evento.echo:
		var tecla := (evento as InputEventKey).keycode
		var indice := -1
		match tecla:
			KEY_1, KEY_KP_1:
				indice = 0
			KEY_2, KEY_KP_2:
				indice = 1
			KEY_3, KEY_KP_3:
				indice = 2
		if indice >= 0 and indice < _eleccion_botones.size():
			(_eleccion_botones[indice] as Button).emit_signal("pressed")
			get_viewport().set_input_as_handled()


func _input(evento: InputEvent) -> void:
	if not _tactil_activo:
		return
	if evento is InputEventScreenTouch:
		var toque := evento as InputEventScreenTouch
		var rect := Rect2(_joy_base.global_position, _joy_base.size)
		if toque.pressed and rect.has_point(toque.position) \
				and _joy_id == -1:
			_joy_id = toque.index
			_joy_centro = rect.get_center()
		elif not toque.pressed and toque.index == _joy_id:
			_joy_id = -1
			eje_tactil = Vector2.ZERO
			_joy_boton.position = Vector2(48, 48)
	elif evento is InputEventScreenDrag:
		var arrastre := evento as InputEventScreenDrag
		if arrastre.index == _joy_id:
			var d := (arrastre.position - _joy_centro) / 60.0
			eje_tactil = d.limit_length(1.0)
			_joy_boton.position = Vector2(48, 48) + eje_tactil * 44.0
		elif arrastre.position.x > get_viewport().get_visible_rect() \
				.size.x * 0.4 and not _sobre_boton_tactil(
					arrastre.position):
			mirar_delta += arrastre.relative


# ------------------------------------------------- pantallas Fase 5

const EPISODIOS_UI: Array = [
	[1, "La Catedral Hundida"],
	[2, "Las Galerías del Velo"],
	[3, "El Coro Ahogado"],
	[4, "La Corona Interior"],
]


func _crear_campana() -> void:
	_campana = _fondo_pantalla()
	var panel := _panel()
	_centrar(panel, 980.0, 712.0)
	_campana.add_child(panel)
	_campana_caja = VBoxContainer.new()
	_campana_caja.add_theme_constant_override("separation", 6)
	panel.add_child(_campana_caja)


## perfil: dict de SaveManager (niveles_desbloqueados/completados,
## secretos_encontrados, corona_desbloqueada). dificultad_actual
## preseleccionada; Corona bloqueada si el perfil no la desbloqueó.
func mostrar_campana(perfil: Dictionary,
		dificultad_actual: String) -> void:
	ocultar_pantallas()
	_corona_desbloqueada = bool(
		perfil.get("corona_desbloqueada", false))
	_dificultad_campana = dificultad_actual
	if _dificultad_campana == "corona" \
			and not _corona_desbloqueada:
		_dificultad_campana = "vigia"
	for hijo in _campana_caja.get_children():
		hijo.queue_free()
	_campana_caja.add_child(_titulo("CAMPAÑA", 34))
	_campana_caja.add_child(_texto(
		"Elige episodio y nivel desbloqueado. Empezar un nivel "
		+ "suelto entra con equipo de vigilia y tus reliquias "
		+ "de campaña; la cadena completa conserva cartas "
		+ "y estado entre niveles.", 14))
	var fila_dif := HBoxContainer.new()
	fila_dif.add_theme_constant_override("separation", 8)
	fila_dif.alignment = BoxContainer.ALIGNMENT_CENTER
	_campana_caja.add_child(fila_dif)
	_botones_dificultad_campana = {}
	var botones: Array = []
	for entrada in DIFICULTADES:
		var id: String = entrada[0]
		var boton := _boton(String(entrada[1]), 50.0)
		boton.custom_minimum_size = Vector2(150, 50)
		boton.tooltip_text = String(entrada[2])
		if id == "corona" and not _corona_desbloqueada:
			boton.disabled = true
			boton.text = "Corona 🔒"
			boton.tooltip_text = "Termina la campaña en " \
				+ "Verdugo para desbloquearla."
		boton.pressed.connect(_on_dificultad_campana.bind(id))
		fila_dif.add_child(boton)
		_botones_dificultad_campana[id] = boton
		botones.append(boton)
	_marcar_dificultad(_botones_dificultad_campana,
		_dificultad_campana)
	var desbloqueados: Array = perfil.get(
		"niveles_desbloqueados", ["e1m1"])
	var completados: Array = perfil.get("niveles_completados", [])
	var secretos: Array = perfil.get("secretos_encontrados", [])
	for episodio_datos in EPISODIOS_UI:
		var episodio: int = episodio_datos[0]
		var cabecera := _titulo(
			"Episodio %d — %s" % [episodio, episodio_datos[1]], 19)
		cabecera.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
		_campana_caja.add_child(cabecera)
		var fila := HBoxContainer.new()
		fila.add_theme_constant_override("separation", 8)
		fila.alignment = BoxContainer.ALIGNMENT_CENTER
		_campana_caja.add_child(fila)
		for indice in 5:
			var id_nivel := "e%dm%d" % [episodio, indice + 1]
			var etiqueta := "M%d" % (indice + 1)
			if id_nivel in completados:
				etiqueta += " ✓"
			var boton_n := _boton(etiqueta, 50.0)
			boton_n.custom_minimum_size = Vector2(104, 50)
			boton_n.disabled = id_nivel not in desbloqueados
			if boton_n.disabled:
				boton_n.text = etiqueta + " 🔒"
			boton_n.pressed.connect(_on_nivel_campana.bind(
				episodio, indice, false))
			fila.add_child(boton_n)
			botones.append(boton_n)
		var id_secreto := "e%dsecreto" % episodio
		var boton_s := _boton("Secreto", 50.0)
		boton_s.custom_minimum_size = Vector2(130, 50)
		boton_s.disabled = id_secreto not in secretos
		if boton_s.disabled:
			boton_s.text = "Secreto 🔒"
			boton_s.tooltip_text = "Encuentra la salida " \
				+ "secreta del episodio para desbloquearlo."
		elif id_secreto in completados:
			boton_s.text = "Secreto ✓"
		boton_s.pressed.connect(_on_nivel_campana.bind(
			episodio, 1, true))
		fila.add_child(boton_s)
		botones.append(boton_s)
	var boton_volver := _boton("Volver", 52.0)
	boton_volver.pressed.connect(
		func() -> void: volver_pantalla.emit())
	_campana_caja.add_child(boton_volver)
	botones.append(boton_volver)
	_campana.visible = true
	_animar_entrada(_campana)
	_enfocar_primero(botones)


func _on_dificultad_campana(id: String) -> void:
	if id == "corona" and not _corona_desbloqueada:
		return
	_dificultad_campana = id
	_marcar_dificultad(_botones_dificultad_campana, id)


func _on_nivel_campana(episodio: int, indice: int,
		secreto: bool) -> void:
	if not _campana.visible:
		return
	_campana.visible = false
	nivel_elegido.emit(episodio, indice, secreto,
		_dificultad_campana)


func _crear_ranuras() -> void:
	_ranuras = _fondo_pantalla()
	var panel := _panel()
	_centrar(panel, 800.0, 680.0)
	_ranuras.add_child(panel)
	_ranuras_caja = VBoxContainer.new()
	_ranuras_caja.add_theme_constant_override("separation", 10)
	panel.add_child(_ranuras_caja)


## modo: "guardar" | "cargar". ranuras: salida de
## SaveManager.listar_ranuras() ya formateada por main como
## [{ranura, titulo, detalle, puede_cargar, puede_borrar}].
func mostrar_ranuras(modo: String, ranuras: Array) -> void:
	ocultar_pantallas()
	_ranuras_modo = modo
	for hijo in _ranuras_caja.get_children():
		hijo.queue_free()
	_ranuras_titulo = _titulo(
		"GUARDAR PARTIDA" if modo == "guardar"
		else "CARGAR PARTIDA", 32)
	_ranuras_caja.add_child(_ranuras_titulo)
	var botones: Array = []
	for datos in ranuras:
		var ranura := String(datos["ranura"])
		_ranuras_caja.add_child(_texto(
			"%s\n%s" % [datos["titulo"], datos["detalle"]], 15))
		var fila := HBoxContainer.new()
		fila.add_theme_constant_override("separation", 8)
		fila.alignment = BoxContainer.ALIGNMENT_CENTER
		_ranuras_caja.add_child(fila)
		if modo == "guardar" and ranura != "autoguardado":
			var boton_g := _boton("Guardar aquí", 50.0)
			boton_g.custom_minimum_size = Vector2(200, 50)
			boton_g.pressed.connect(
				func() -> void: guardar_en.emit(ranura))
			fila.add_child(boton_g)
			botones.append(boton_g)
		var boton_c := _boton("Cargar", 50.0)
		boton_c.custom_minimum_size = Vector2(160, 50)
		boton_c.disabled = not bool(datos["puede_cargar"])
		boton_c.pressed.connect(
			func() -> void: cargar_de.emit(ranura))
		fila.add_child(boton_c)
		botones.append(boton_c)
		if ranura != "autoguardado":
			var boton_b := _boton("Borrar", 50.0)
			boton_b.custom_minimum_size = Vector2(140, 50)
			boton_b.disabled = not bool(datos["puede_borrar"])
			boton_b.pressed.connect(_on_borrar_ranura.bind(
				ranura, boton_b))
			fila.add_child(boton_b)
			botones.append(boton_b)
	var boton_volver := _boton("Volver", 52.0)
	boton_volver.pressed.connect(
		func() -> void: volver_pantalla.emit())
	_ranuras_caja.add_child(boton_volver)
	botones.append(boton_volver)
	_ranuras.visible = true
	_animar_entrada(_ranuras)
	_enfocar_primero(botones)


## Borrado con doble clic de confirmación en el propio botón.
func _on_borrar_ranura(ranura: String, boton: Button) -> void:
	if boton.text != "¿Seguro? Borrar":
		boton.text = "¿Seguro? Borrar"
		return
	borrar_de.emit(ranura)


func _crear_opciones() -> void:
	_opciones = _fondo_pantalla()
	var panel := _panel()
	_centrar(panel, 760.0, 712.0)
	_opciones.add_child(panel)
	_opciones_caja = VBoxContainer.new()
	_opciones_caja.add_theme_constant_override("separation", 5)
	panel.add_child(_opciones_caja)


## ajustes: dict de SaveManager (claves volumen_*, sensibilidad_
## raton, invertir_y, bobbing, silencio_general, escala_ui,
## calidad). Cada cambio emite ajuste_cambiado al instante.
func mostrar_opciones(ajustes: Dictionary) -> void:
	ocultar_pantallas()
	for hijo in _opciones_caja.get_children():
		hijo.queue_free()
	_opciones_caja.add_child(_titulo("OPCIONES", 32))
	var botones: Array = []
	var deslizantes: Array = [
		["volumen_musica", "Música", 0.0, 1.0],
		["volumen_efectos", "Efectos", 0.0, 1.0],
		["volumen_ambiente", "Ambiente", 0.0, 1.0],
		["volumen_interfaz", "Interfaz", 0.0, 1.0],
		["sensibilidad_raton", "Sensibilidad del ratón", 0.1, 3.0],
		["sacudida_camara", "Sacudida de cámara", 0.0, 1.0],
		["escala_ui", "Escala de interfaz", 0.75, 1.5],
	]
	for spec in deslizantes:
		var clave: String = spec[0]
		var fila := HBoxContainer.new()
		fila.add_theme_constant_override("separation", 10)
		_opciones_caja.add_child(fila)
		var etiqueta := _texto(String(spec[1]), 16)
		etiqueta.custom_minimum_size = Vector2(220, 28)
		etiqueta.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
		fila.add_child(etiqueta)
		var deslizador := HSlider.new()
		deslizador.min_value = float(spec[2])
		deslizador.max_value = float(spec[3])
		deslizador.step = 0.05
		deslizador.value = float(ajustes.get(clave, spec[2]))
		deslizador.custom_minimum_size = Vector2(260, 28)
		for nombre_estilo in ["slider", "grabber_area",
				"grabber_area_highlight"]:
			var pista := StyleBoxFlat.new()
			pista.bg_color = Color(0.55, 0.22, 0.06, 0.95) \
				if nombre_estilo != "slider" \
				else Color(0.10, 0.08, 0.09, 0.92)
			pista.border_color = Color(1.0, 0.58, 0.22) \
				if nombre_estilo != "slider" \
				else Color(0.45, 0.34, 0.18)
			pista.set_border_width_all(1)
			pista.set_corner_radius_all(3)
			pista.content_margin_top = 3.0
			pista.content_margin_bottom = 3.0
			deslizador.add_theme_stylebox_override(
				nombre_estilo, pista)
		deslizador.value_changed.connect(
			func(valor: float) -> void:
				ajuste_cambiado.emit(clave, valor))
		fila.add_child(deslizador)
		botones.append(deslizador)
	var interruptores: Array = [
		["silencio_general", "Silencio general"],
		["invertir_y", "Invertir eje Y"],
		["bobbing", "Balanceo de cámara y arma"],
	]
	for spec in interruptores:
		var clave: String = spec[0]
		var interruptor := CheckBox.new()
		interruptor.text = String(spec[1])
		interruptor.button_pressed = bool(ajustes.get(clave, false))
		interruptor.custom_minimum_size = Vector2(0, 32)
		if _fuente_display != null:
			interruptor.add_theme_font_override(
				"font", _fuente_display)
		interruptor.add_theme_font_size_override("font_size", 17)
		interruptor.add_theme_constant_override("h_separation", 14)
		interruptor.add_theme_color_override("font_color",
			Color(0.92, 0.84, 0.66))
		interruptor.add_theme_color_override("font_hover_color",
			Color(1.0, 0.93, 0.74))
		interruptor.add_theme_color_override("font_focus_color",
			Color(1.0, 0.93, 0.74))
		interruptor.add_theme_stylebox_override("normal",
			_estilo_boton(Color(0.07, 0.06, 0.08, 0.82),
				Color(0.62, 0.47, 0.22)))
		interruptor.add_theme_stylebox_override("hover",
			_estilo_boton(Color(0.20, 0.10, 0.05, 0.92),
				Color(1.0, 0.58, 0.22), 6))
		interruptor.add_theme_stylebox_override("focus",
			_estilo_boton(Color(0.16, 0.09, 0.05, 0.92),
				Color(1.0, 0.72, 0.30), 6))
		interruptor.toggled.connect(
			func(activo: bool) -> void:
				ajuste_cambiado.emit(clave, activo))
		_opciones_caja.add_child(interruptor)
		botones.append(interruptor)
	var fila_calidad := HBoxContainer.new()
	fila_calidad.add_theme_constant_override("separation", 10)
	_opciones_caja.add_child(fila_calidad)
	var etiqueta_c := _texto("Calidad", 16)
	etiqueta_c.custom_minimum_size = Vector2(240, 44)
	etiqueta_c.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	fila_calidad.add_child(etiqueta_c)
	var selector := OptionButton.new()
	selector.custom_minimum_size = Vector2(220, 48)
	if _fuente_display != null:
		selector.add_theme_font_override("font", _fuente_display)
	selector.add_theme_font_size_override("font_size", 18)
	selector.add_theme_color_override("font_color",
		Color(0.92, 0.84, 0.66))
	selector.add_theme_color_override("font_hover_color",
		Color(1.0, 0.93, 0.74))
	selector.add_theme_color_override("font_focus_color",
		Color(1.0, 0.93, 0.74))
	selector.add_theme_stylebox_override("normal",
		_estilo_boton(Color(0.07, 0.06, 0.08, 0.88),
			Color(0.62, 0.47, 0.22)))
	selector.add_theme_stylebox_override("hover",
		_estilo_boton(Color(0.20, 0.10, 0.05, 0.92),
			Color(1.0, 0.58, 0.22), 6))
	selector.add_theme_stylebox_override("focus",
		_estilo_boton(Color(0.16, 0.09, 0.05, 0.92),
			Color(1.0, 0.72, 0.30), 6))
	var calidades: Array[String] = ["baja", "media", "alta", "ultra"]
	for i in calidades.size():
		selector.add_item(calidades[i].capitalize(), i)
	selector.selected = maxi(0, calidades.find(
		String(ajustes.get("calidad", "alta"))))
	selector.item_selected.connect(
		func(indice: int) -> void:
			ajuste_cambiado.emit("calidad", calidades[indice]))
	fila_calidad.add_child(selector)
	botones.append(selector)
	var boton_volver := _boton("Volver", 52.0)
	boton_volver.pressed.connect(
		func() -> void: volver_pantalla.emit())
	_opciones_caja.add_child(boton_volver)
	botones.append(boton_volver)
	_opciones.visible = true
	_animar_entrada(_opciones)
	_enfocar_primero(botones)


func _crear_creditos() -> void:
	_creditos = _fondo_pantalla()
	var panel := _panel()
	_centrar(panel, 720.0, 660.0)
	_creditos.add_child(panel)
	var caja := VBoxContainer.new()
	caja.add_theme_constant_override("separation", 10)
	panel.add_child(caja)
	caja.add_child(_emblema(96.0))
	caja.add_child(_titulo("CRÉDITOS", 32))
	caja.add_child(_separador())
	caja.add_child(_texto(
		"VELO DE CENIZA\n\n"
		+ "FPS oscuro original en Godot 4.\n\n"
		+ "Motor por sectores, alerta por sonido y máquinas "
		+ "de estados estudiados del código fuente de Doom "
		+ "(id Software, GPL): técnicas, no código ni assets. "
		+ "Código, arte, niveles y audio 100 % originales.\n\n"
		+ "El último Vigía de la catedral-fortaleza eres tú.\n"
		+ "La ceniza no perdona. La vigilia tampoco.", 16))
	var boton_volver := _boton("Volver", 52.0)
	boton_volver.pressed.connect(
		func() -> void: volver_pantalla.emit())
	caja.add_child(boton_volver)
	_creditos.set_meta("boton_volver", boton_volver)


func mostrar_creditos() -> void:
	ocultar_pantallas()
	_creditos.visible = true
	_animar_entrada(_creditos)
	_enfocar_primero([_creditos.get_meta("boton_volver")])


## Fin de campaña (Fase 5): reutiliza la pantalla de fin con
## acciones de campaña.
func mostrar_fin_campana(titulo: String, detalle: String) -> void:
	mostrar_fin(titulo, detalle, [
		["campana", "Selector de campaña"],
		["episodio", "Jugar el episodio otra vez"],
		["menu", "Menú principal"],
		["arena", "Arena de combate"],
		["salir", "Salir"],
	])
