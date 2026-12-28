class_name GameHud
extends CanvasLayer
## HUD funcional de Fases 3-5 (módulo ui, presentación). Fase 5
## añade panel derecho con scroll (mano de cartas con iconos,
## draft 1 de 3, modificadores, reliquias y objetivos/renombre),
## selección de entrada de mazmorra con botón Entrar, órdenes de
## expedición y barra de guardián. Emite
## intenciones por señales; nunca muta el estado del juego ni de la
## simulación. Ningún botón sin función.
##
## Fase 3 añade: barra de recursos (6 recursos cantidad/capacidad +
## población), panel de construcción abajo a la izquierda (rejilla con
## scroll si no cabe), botón de entrenar trabajador, toggle de
## auto-asignación y panel de selección (edificio/trabajador) dentro
## de la misma columna izquierda para que nunca se solape con el
## panel de construcción ni con el minimapa (abajo a la derecha).
##
## Nombre/coste/requisito salen de BuildingCatalog (lógica pura);
## aquí solo vive el texto de ayuda de los tooltips. La autoridad
## sobre validez es SettlementSim: si un botón dijera "alcanza" y
## la lógica dijera que no, manda la lógica y su motivo se muestra
## en el estado.
##
## Identidad grimdark: paneles sombríos de piedra/madera oscura,
## texto hueso, acentos de dorado viejo y rojo sangre; la luz
## cálida queda para el tablero (antorchas/ventanas).
##
## Entrada: paneles MOUSE_FILTER_STOP (un clic sobre el HUD nunca
## llega al tablero), etiquetas IGNORE (el clic cae en el panel),
## y TODOS los controles interactivos con FOCUS_NONE para que
## Espacio (pausa) no reactive el último botón pulsado.

signal restart_requested
signal difficulty_selected(index: int)
signal flag_mode_changed(enabled: bool)
signal build_requested(building_id: StringName)
signal train_worker_requested
signal auto_assign_changed(enabled: bool)
signal upgrade_requested(instance_id: int)
signal demolish_requested(instance_id: int)
signal repair_requested(instance_id: int)
signal work_at_requested(instance_id: int)
signal stop_worker_requested(worker_id: int)
signal hunt_requested(creature_id: int)
signal recruit_requested(barracks_id: int, type_id: StringName)
signal cancel_recruit_requested(barracks_id: int)
## order: move/attack_move/patrol/hold/stop (move/attack_move/
## patrol arman el modo y el siguiente clic en el tablero manda).
signal unit_order_requested(order: StringName)
signal attack_enemy_requested(enemy_id: int)
## Fase 5: intenciones de mazmorra/cartas (decide SettlementSim).
signal enter_dungeon_requested(dungeon_id: int)
signal attack_dungeon_enemy_requested(enemy_id: int)
signal card_play_requested(card_id: StringName)
signal card_discard_requested(card_id: StringName)
signal card_draw_requested
signal draft_choose_requested(card_id: StringName,
		discard_card_id: StringName)
signal card_target_cancelled
## Fase 6: pantallas/ajustes/velocidad (decide game.gd).
signal pause_requested
signal options_requested
signal main_menu_requested
signal speed_cycle_requested
signal tutorial_skip_requested

## Nombres cortos por índice de WorldData.ResourceType (0 sin uso).
const RESOURCE_SHORT: Array[String] = [
	"", "Madera", "Piedra", "Hierro", "Oro", "Alimentos", "Cristales",
]
const RESOURCE_COLORS: Array[Color] = [
	Color.WHITE,
	Color(0.72, 0.54, 0.34),  # madera oscura
	Color(0.66, 0.66, 0.68),  # piedra gris
	Color(0.85, 0.48, 0.26),  # hierro óxido
	Color(0.88, 0.68, 0.26),  # dorado viejo
	Color(0.62, 0.74, 0.42),  # alimentos musgo
	Color(0.36, 0.76, 0.80),  # cristales apagados
]
const RESOURCE_ICON_PATHS: Dictionary = {
	1: "res://assets/sprites/recurso_madera.png",
	2: "res://assets/sprites/recurso_piedra.png",
	3: "res://assets/sprites/recurso_hierro.png",
	4: "res://assets/sprites/recurso_oro.png",
	5: "res://assets/sprites/recurso_alimentos.png",
	6: "res://assets/sprites/recurso_cristal_magico.png",
}
const COLOR_BONE: Color = Color(0.88, 0.84, 0.74)
const COLOR_BLOOD: Color = Color(0.78, 0.20, 0.16)
## Coste de entrenar trabajador (spec Fase 3): 20 alimentos, 5 oro.
const TRAIN_COST: Dictionary = {5: 20, 4: 5}

## Pistas de tooltip por edificio (solo texto de presentación;
## las reglas viven en BuildingCatalog/SettlementSim).
const HINTS: Dictionary = {
	&"command_center": "Entrena trabajadores. Población +5, almacén base.",
	&"house": "Población +4 por nivel.",
	&"warehouse": "Capacidad +200 por nivel. Punto de entrega.",
	&"farm": "Produce alimentos con 1 trabajador. Pradera o costa.",
	&"mine": "Produce piedra (hierro si hay depósito adyacente). "
		+ "Montaña, desierto, nieve o junto a depósito.",
	&"barracks": "Requiere 1 Casa en pie. Recluta las 6 unidades; " + "mejorar acelera el entrenamiento.",
	&"defensive_tower": "Dispara proyectiles a enemigos en alcance; " + "mejorar sube daño/alcance y baja el enfriamiento.",
	&"wall": "Bloquea el paso y recibe el asedio. La puerta deja pasar solo a tus unidades. Sin mejora.",
	&"gate": "Requiere 1 Muralla en pie. Construida deja pasar a tus unidades y trabajadores; bloquea a enemigos y fauna, que la atacan como estructura. En obra bloquea a todos.",
	&"workshop": "Con un Taller en pie, recolectar es más rápido.",
	&"smithy": "Con trabajador: 1 hierro + 1 madera → 2 oro.",
	&"watchtower": "Al completarse revela casillas seguras en radio 3.",
}

## Iconos del panel de construcción: sprite real de cada edificio
## (set dark, docs/11-integracion-sprites.md). Rutas literales.
const BUILDING_ICON_PATHS: Dictionary = {
	&"command_center": "res://assets/sprites/edificio_centro_mando.png",
	&"house": "res://assets/sprites/edificio_casa.png",
	&"warehouse": "res://assets/sprites/edificio_almacen.png",
	&"farm": "res://assets/sprites/edificio_granja.png",
	&"mine": "res://assets/sprites/edificio_mina.png",
	&"barracks": "res://assets/sprites/edificio_cuartel.png",
	&"defensive_tower": "res://assets/sprites/edificio_torre_defensa.png",
	&"wall": "res://assets/sprites/edificio_muralla_recta.png",
	&"gate": "res://assets/sprites/edificio_muralla_puerta.png",
	&"workshop": "res://assets/sprites/edificio_taller.png",
	&"smithy": "res://assets/sprites/edificio_herreria.png",
	&"watchtower": "res://assets/sprites/edificio_torre_vigilancia.png",
}
var _icon_cache: Dictionary = {}

var _dangers_label: Label
var _status_label: Label
var _seed_label: Label
var _tile_label: Label
var _difficulty_option: OptionButton
var _flag_mode_check: CheckBox
var _resource_labels: Array[Label] = []
var _population_label: Label
var _build_grid: GridContainer
var _build_scroll: ScrollContainer
var _build_buttons: Dictionary = {}  # StringName -> Button
var _train_button: Button
var _auto_assign_check: CheckBox
var _selection_box: VBoxContainer
var _selection_title: Label
var _selection_info: Label
var _upgrade_button: Button
var _demolish_button: Button
var _repair_button: Button
var _work_button: Button
var _stop_button: Button
var _hunt_button: Button
var _selected_instance_id: int = -1
var _selected_worker_id: int = -1
var _selected_creature_id: int = -1
var _selected_enemy_id: int = -1
## Fase 4: HUD militar, aviso de oleada, barra de jefe,
## reclutamiento y órdenes.
var _military_label: Label
var _wave_label: Label
var _boss_row: HBoxContainer
var _campaign_label: Label
var _tutorial_row: HBoxContainer
var _tutorial_label: Label
var _campaign_locked_buildings: Array = []
var _boss_label: Label
var _boss_bar: ProgressBar
var _recruit_box: VBoxContainer
var _recruit_buttons: Dictionary = {}
var _queue_label: Label
var _cancel_recruit_button: Button
var _order_buttons: Dictionary = {}
var _attack_enemy_button: Button
## Fase 5: selección de mazmorra/expedición y panel derecho.
var _selected_dungeon_id: int = -1
var _selected_dungeon_enemy_id: int = -1
var _enter_dungeon_button: Button
var _attack_dungeon_enemy_button: Button
var _retreat_button: Button
var _exit_dungeon_button: Button
var _kingdom_label: Label
var _pause_button: Button
var _speed_button: Button
var _phase5_panel: PanelContainer
var _phase5_toggle: Button
var _phase5_collapsed: bool = false
var _cards_section: VBoxContainer
var _relics_section: VBoxContainer
var _objectives_section: VBoxContainer
var _hand_box: VBoxContainer
var _draft_box: VBoxContainer
var _relics_box: VBoxContainer
var _objectives_box: VBoxContainer
var _deck_label: Label
var _modifiers_label: Label
var _target_row: HBoxContainer
var _target_label: Label
var _draw_button: Button
var _phase5_signature: String = ""
var _draft_discard_id: StringName = &""
var _draft_options_cache: Array = []
var _hand_cache: Array = []

## Iconos de reclutamiento: sprites contratados de Fase 4; si el
## PNG aún no existe, el botón queda solo con texto.
const UNIT_ICON_PATHS: Dictionary = {
	&"guerrero": "res://assets/sprites/unidad_guerrero.png",
	&"arquero": "res://assets/sprites/unidad_arquero.png",
	&"explorador": "res://assets/sprites/unidad_explorador.png",
	&"lancero": "res://assets/sprites/unidad_lancero.png",
	&"caballeria": "res://assets/sprites/unidad_caballeria.png",
	&"mago": "res://assets/sprites/unidad_mago.png",
}


## Iconos de cartas: mapa semántico id lógico -> icono de
## docs/15 (los nombres no coinciden literalmente; documentado en
## docs/14-validacion-fase5.md). No renombrar la lógica.
const CARD_ICON_PATHS: Dictionary = {
	&"cosecha_negra": "res://assets/sprites/carta_cosecha_negra.png",
	&"veta_menor": "res://assets/sprites/carta_cantera_viva.png",
	&"vendaje_de_campo": "res://assets/sprites/carta_raciones_ceniza.png",
	&"paso_de_niebla": "res://assets/sprites/carta_ojos_cuervo.png",
	&"manos_incansables": "res://assets/sprites/carta_tala_urgente.png",
	&"reparacion_urgente": "res://assets/sprites/carta_remiendos_guerra.png",
	&"filo_consagrado": "res://assets/sprites/carta_juramento_hierro.png",
	&"muro_de_sombras": "res://assets/sprites/carta_muro_espinas.png",
	&"lluvia_de_flechas": "res://assets/sprites/carta_flechas_tejo.png",
	&"marcha_de_ceniza": "res://assets/sprites/carta_marcha_vigilia.png",
	&"corazon_del_reino": "res://assets/sprites/carta_corazon_mina.png",
	&"juicio_del_velo": "res://assets/sprites/carta_amanecer_sangriento.png",
}
## Iconos de reliquias: mismo mapa semántico documentado.
const RELIC_ICON_PATHS: Dictionary = {
	&"corazon_de_piedra": "res://assets/sprites/reliquia_corazon_piedra.png",
	&"filo_de_ceniza": "res://assets/sprites/reliquia_colmillo_sombraulla.png",
	&"escudo_del_umbral": "res://assets/sprites/reliquia_velo_ceniza.png",
	&"moneda_del_cuervo": "res://assets/sprites/reliquia_moneda_rey_muerto.png",
	&"ojo_del_explorador": "res://assets/sprites/reliquia_llave_profundidades.png",
	&"campana_de_vigia": "res://assets/sprites/reliquia_campana_niebla.png",
	&"manto_de_niebla": "res://assets/sprites/reliquia_ojo_vorath.png",
	&"frasco_antiveneno": "res://assets/sprites/reliquia_corona_raices.png",
}


## Icono precargado por ruta con caché; null si el PNG falta.
func _icon_for_path(path: String) -> Texture2D:
	if path == "":
		return null
	if _icon_cache.has(path):
		return _icon_cache[path]
	var texture: Texture2D = null
	if ResourceLoader.exists(path):
		var resource: Resource = load(path)
		if resource is Texture2D:
			texture = resource as Texture2D
	_icon_cache[path] = texture
	return texture


## Icono de edificio precargado con caché; null si el PNG falta
## (el botón queda solo con texto, sin errores).
func _building_icon(building_id: StringName) -> Texture2D:
	if _icon_cache.has(building_id):
		return _icon_cache[building_id]
	var texture: Texture2D = null
	var path: String = BUILDING_ICON_PATHS.get(building_id, "")
	if path != "" and ResourceLoader.exists(path):
		var resource: Resource = load(path)
		if resource is Texture2D:
			texture = resource as Texture2D
	_icon_cache[building_id] = texture
	return texture


## Entrada del catálogo normalizada para presentación:
## {id, name, cost, work, hp, max_level, buildable, prereq, hint}.
static func building_info(building_id: StringName) -> Dictionary:
	var entry: Dictionary = BuildingCatalog.get_entry(building_id)
	if entry.is_empty():
		return {}
	entry["id"] = building_id
	entry["work"] = int(entry.get("build_work", 0))
	entry["hint"] = String(HINTS.get(building_id, ""))
	return entry


static func building_name(building_id: StringName) -> String:
	var entry: Dictionary = building_info(building_id)
	if entry.is_empty():
		return String(building_id)
	return String(entry["name"])


## "30 madera · 10 piedra" en orden de índice de recurso.
static func cost_text(cost: Dictionary) -> String:
	var parts: Array[String] = []
	for resource: int in range(1, 7):
		if cost.has(resource) and int(cost[resource]) > 0:
			parts.append("%d %s" % [int(cost[resource]),
					RESOURCE_SHORT[resource].to_lower()])
	if parts.is_empty():
		return "sin coste"
	return " · ".join(parts)


func _ready() -> void:
	_build_vignette()
	var panel_style: StyleBoxFlat = _make_panel_style()
	_build_top_panel(panel_style)
	_build_left_panel(panel_style)
	_build_phase5_panel(panel_style)
	get_viewport().size_changed.connect(_apply_responsive_layout)
	_apply_responsive_layout()
	reset_panels()


## Viñeta suave: oscurece los bordes y centra la mirada en el
## asentamiento. MOUSE_FILTER_IGNORE: jamás captura un clic.
func _build_vignette() -> void:
	var gradient: Gradient = Gradient.new()
	gradient.set_color(0, Color(0, 0, 0, 0))
	gradient.set_color(1, Color(0.01, 0.01, 0.02, 0.55))
	gradient.offsets = PackedFloat32Array([0.62, 1.0])
	var texture: GradientTexture2D = GradientTexture2D.new()
	texture.gradient = gradient
	texture.fill = GradientTexture2D.FILL_RADIAL
	texture.fill_from = Vector2(0.5, 0.5)
	texture.fill_to = Vector2(1.0, 0.5)
	texture.width = 512
	texture.height = 512
	var vignette: TextureRect = TextureRect.new()
	vignette.texture = texture
	vignette.set_anchors_preset(Control.PRESET_FULL_RECT)
	vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vignette.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	vignette.stretch_mode = TextureRect.STRETCH_SCALE
	add_child(vignette)
	# Debajo de paneles y minimapa (hijos de escena ya presentes).
	move_child(vignette, 0)


func _set_button_icon(button: Button, path: String) -> void:
	if ResourceLoader.exists(path):
		var resource: Resource = load(path)
		if resource is Texture2D:
			button.icon = resource as Texture2D
			button.expand_icon = true
			button.icon_alignment = HORIZONTAL_ALIGNMENT_LEFT


func _make_panel_style() -> StyleBoxFlat:
	return DarkTheme.panel_style(0.94)


func _build_top_panel(panel_style: StyleBoxFlat) -> void:
	var panel: PanelContainer = PanelContainer.new()
	panel.set_anchors_preset(Control.PRESET_TOP_WIDE)
	panel.mouse_filter = Control.MOUSE_FILTER_STOP
	panel.add_theme_stylebox_override("panel", panel_style)
	add_child(panel)

	var column: VBoxContainer = VBoxContainer.new()
	column.add_theme_constant_override("separation", 2)
	panel.add_child(column)

	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", 14)
	column.add_child(row)

	_dangers_label = _make_label(row, "Peligros: —", 17)
	_status_label = _make_label(row, "Revela una casilla para empezar", 17)
	_status_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_status_label.clip_text = true
	_status_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_seed_label = _make_label(row, "Semilla: —", 15)

	_difficulty_option = OptionButton.new()
	_difficulty_option.focus_mode = Control.FOCUS_NONE
	_difficulty_option.add_theme_font_size_override("font_size", 15)
	DarkTheme.style_option(_difficulty_option)
	_difficulty_option.add_item("Pequeña 24×18")
	_difficulty_option.add_item("Estándar 40×30")
	_difficulty_option.add_item("Grande 64×48")
	_difficulty_option.item_selected.connect(
			func(index: int) -> void: difficulty_selected.emit(index))
	row.add_child(_difficulty_option)

	_flag_mode_check = CheckBox.new()
	_flag_mode_check.focus_mode = Control.FOCUS_NONE
	_flag_mode_check.add_theme_font_size_override("font_size", 15)
	DarkTheme.style_check(_flag_mode_check)
	_flag_mode_check.text = "Modo bandera"
	_flag_mode_check.tooltip_text = \
			"Con modo bandera, el clic izquierdo marca en vez de " \
			+ "revelar/seleccionar/ordenar."
	_flag_mode_check.toggled.connect(
			func(enabled: bool) -> void: flag_mode_changed.emit(enabled))
	row.add_child(_flag_mode_check)

	var restart_button: Button = Button.new()
	restart_button.focus_mode = Control.FOCUS_NONE
	restart_button.custom_minimum_size = Vector2(0, 40)
	restart_button.add_theme_font_size_override("font_size", 15)
	restart_button.text = "Nueva partida"
	_style_button(restart_button)
	restart_button.pressed.connect(
			func() -> void: restart_requested.emit())
	row.add_child(restart_button)
	_pause_button = Button.new()
	_pause_button.text = "Pausa"
	_pause_button.tooltip_text = "Pausa completa (Espacio o Esc sin selección)."
	_pause_button.custom_minimum_size = Vector2(92, 40)
	_set_button_icon(_pause_button, "res://assets/ui/icono_pausa.png")
	_style_button(_pause_button)
	_pause_button.pressed.connect(func() -> void: pause_requested.emit())
	row.add_child(_pause_button)
	_speed_button = Button.new()
	_speed_button.text = "1×"
	_speed_button.tooltip_text = "Velocidad de simulación: pulsa para alternar 0,5× / 1× / 2× / 3×."
	_speed_button.custom_minimum_size = Vector2(74, 40)
	_set_button_icon(_speed_button, "res://assets/ui/icono_velocidad.png")
	_style_button(_speed_button)
	_speed_button.pressed.connect(func() -> void: speed_cycle_requested.emit())
	row.add_child(_speed_button)
	var options_button: Button = Button.new()
	options_button.text = "Opciones"
	options_button.tooltip_text = "Audio, velocidad, calidad, efectos y controles reasignables."
	options_button.custom_minimum_size = Vector2(112, 40)
	_set_button_icon(options_button, "res://assets/ui/icono_ajustes.png")
	_style_button(options_button)
	options_button.pressed.connect(func() -> void: options_requested.emit())
	row.add_child(options_button)
	var menu_button: Button = Button.new()
	menu_button.text = "Menú"
	menu_button.tooltip_text = "Volver al menú principal sin perder la partida en memoria."
	menu_button.custom_minimum_size = Vector2(70, 40)
	_style_button(menu_button)
	menu_button.pressed.connect(func() -> void: main_menu_requested.emit())
	row.add_child(menu_button)

	# Fila de recursos con salto de línea: en ventana pequeña se
	# reparte en dos filas en vez de expulsar controles.
	var resources_row: HFlowContainer = HFlowContainer.new()
	resources_row.add_theme_constant_override("h_separation", 16)
	resources_row.add_theme_constant_override("v_separation", 0)
	column.add_child(resources_row)
	_resource_labels.clear()
	_resource_labels.append(null)  # índice 0 sin uso
	for resource: int in range(1, 7):
		var resource_box: HBoxContainer = HBoxContainer.new()
		resource_box.add_theme_constant_override("separation", 4)
		resource_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
		resources_row.add_child(resource_box)
		var icon: TextureRect = TextureRect.new()
		icon.custom_minimum_size = Vector2(24, 24)
		icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var icon_path: String = String(RESOURCE_ICON_PATHS[resource])
		if ResourceLoader.exists(icon_path):
			var icon_resource: Resource = load(icon_path)
			if icon_resource is Texture2D:
				icon.texture = icon_resource as Texture2D
		resource_box.add_child(icon)
		var label: Label = _make_label(resource_box,
				"%s: —" % RESOURCE_SHORT[resource], 15)
		label.tooltip_text = "%s en almacén / capacidad total." % RESOURCE_SHORT[resource]
		label.add_theme_color_override(
				"font_color", RESOURCE_COLORS[resource])
		_resource_labels.append(label)
	_population_label = _make_label(resources_row, "Población: —", 15)
	_population_label.add_theme_color_override(
			"font_color", COLOR_BONE)
	_kingdom_label = _make_label(resources_row, "Reino: —", 15)
	_kingdom_label.add_theme_color_override(
			"font_color", Color(0.72, 0.52, 1.0))
	_military_label = _make_label(resources_row, "Ejército: —", 15)
	_military_label.add_theme_color_override(
			"font_color", Color(0.85, 0.66, 0.35))
	_wave_label = _make_label(column, "", 15)
	_wave_label.add_theme_color_override("font_color", COLOR_BLOOD)
	_wave_label.visible = false
	_boss_row = HBoxContainer.new()
	_boss_row.add_theme_constant_override("separation", 10)
	_boss_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	column.add_child(_boss_row)
	_boss_label = _make_label(_boss_row, "", 16)
	_boss_label.add_theme_color_override("font_color", COLOR_BLOOD)
	_boss_bar = ProgressBar.new()
	_boss_bar.focus_mode = Control.FOCUS_NONE
	_boss_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_boss_bar.custom_minimum_size = Vector2(320.0, 18.0)
	_boss_bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_boss_bar.min_value = 0.0
	_boss_bar.max_value = 1.0
	_boss_bar.show_percentage = false
	var boss_bg: StyleBoxFlat = StyleBoxFlat.new()
	boss_bg.bg_color = Color(0.10, 0.06, 0.06, 0.95)
	boss_bg.border_color = Color(0.45, 0.30, 0.18)
	boss_bg.set_border_width_all(1)
	boss_bg.set_corner_radius_all(3)
	_boss_bar.add_theme_stylebox_override("background", boss_bg)
	var boss_fill: StyleBoxFlat = StyleBoxFlat.new()
	boss_fill.bg_color = Color(0.72, 0.16, 0.12)
	boss_fill.set_corner_radius_all(3)
	_boss_bar.add_theme_stylebox_override("fill", boss_fill)
	_boss_row.add_child(_boss_bar)
	_boss_row.visible = false

	# Fase 8: objetivos de campaña + tutorial progresivo.
	_campaign_label = _make_label(column, "", 15)
	_campaign_label.add_theme_color_override("font_color",
			Color(0.85, 0.72, 0.38))
	_campaign_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_campaign_label.visible = false
	_tutorial_row = HBoxContainer.new()
	_tutorial_row.add_theme_constant_override("separation", 10)
	_tutorial_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	column.add_child(_tutorial_row)
	_tutorial_label = _make_label(_tutorial_row, "", 15)
	_tutorial_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_tutorial_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_tutorial_label.add_theme_color_override("font_color",
			Color(0.72, 0.82, 0.62))
	var skip_button: Button = Button.new()
	skip_button.focus_mode = Control.FOCUS_NONE
	skip_button.custom_minimum_size = Vector2(0, 40)
	skip_button.add_theme_font_size_override("font_size", 14)
	skip_button.text = "Saltar tutorial"
	skip_button.tooltip_text = \
			"Oculta la guía; la campaña sigue igual."
	_style_button(skip_button)
	skip_button.pressed.connect(
			func() -> void: tutorial_skip_requested.emit())
	_tutorial_row.add_child(skip_button)
	_tutorial_row.visible = false

	# Info de casilla en su propia fila: no expulsa los controles.
	_tile_label = _make_label(column, "Casilla: —", 15)
	_tile_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL


func _build_left_panel(panel_style: StyleBoxFlat) -> void:
	var panel: PanelContainer = PanelContainer.new()
	panel.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	panel.grow_horizontal = Control.GROW_DIRECTION_END
	panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
	panel.offset_left = 12.0
	panel.offset_right = 12.0
	panel.offset_top = -12.0
	panel.offset_bottom = -12.0
	panel.mouse_filter = Control.MOUSE_FILTER_STOP
	panel.add_theme_stylebox_override("panel", panel_style)
	add_child(panel)

	var column: VBoxContainer = VBoxContainer.new()
	column.add_theme_constant_override("separation", 6)
	panel.add_child(column)

	# --- Selección (oculta sin selección) ---
	_selection_box = VBoxContainer.new()
	_selection_box.add_theme_constant_override("separation", 3)
	column.add_child(_selection_box)
	_selection_title = _make_label(_selection_box, "Selección", 16)
	_selection_info = _make_label(_selection_box, "", 14)
	_selection_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_selection_info.custom_minimum_size.x = 300.0
	var selection_buttons: HFlowContainer = HFlowContainer.new()
	selection_buttons.add_theme_constant_override("h_separation", 6)
	selection_buttons.add_theme_constant_override("v_separation", 4)
	_selection_box.add_child(selection_buttons)
	_upgrade_button = _make_button(selection_buttons, "Mejorar",
			func() -> void: upgrade_requested.emit(_selected_instance_id))
	_repair_button = _make_button(selection_buttons, "Reparar",
			func() -> void: repair_requested.emit(_selected_instance_id))
	_work_button = _make_button(selection_buttons, "Trabajar",
			func() -> void: work_at_requested.emit(_selected_instance_id))
	_demolish_button = _make_button(selection_buttons, "Demoler",
			func() -> void: demolish_requested.emit(_selected_instance_id))
	_stop_button = _make_button(selection_buttons, "Detener",
			func() -> void: stop_worker_requested.emit(_selected_worker_id))
	_hunt_button = _make_button(selection_buttons, "Cazar",
			func() -> void: hunt_requested.emit(_selected_creature_id))
	_attack_enemy_button = _make_button(selection_buttons,
			"Atacar con el ejército",
			func() -> void:
				attack_enemy_requested.emit(_selected_enemy_id))
	_attack_enemy_button.visible = false
	_enter_dungeon_button = _make_button(selection_buttons,
			"Entrar en la mazmorra",
			func() -> void:
				enter_dungeon_requested.emit(_selected_dungeon_id))
	_enter_dungeon_button.visible = false
	_attack_dungeon_enemy_button = _make_button(selection_buttons,
			"Atacar con la expedición",
			func() -> void: attack_dungeon_enemy_requested.emit(
					_selected_dungeon_enemy_id))
	_attack_dungeon_enemy_button.visible = false
	# Órdenes militares (selección de unidades).
	var order_row: HFlowContainer = HFlowContainer.new()
	order_row.add_theme_constant_override("h_separation", 6)
	order_row.add_theme_constant_override("v_separation", 4)
	_selection_box.add_child(order_row)
	var order_defs: Array = [
		[&"move", "Mover (M)"], [&"attack_move", "Atacar-mover (F)"],
		[&"patrol", "Patrullar (P)"], [&"hold", "Mantener (H)"],
		[&"stop", "Detener (X)"],
	]
	for definition in order_defs:
		var order_id: StringName = definition[0]
		var order_button: Button = _make_button(order_row,
				String(definition[1]),
				func() -> void: unit_order_requested.emit(order_id))
		order_button.visible = false
		_order_buttons[order_id] = order_button
	_retreat_button = _make_button(order_row,
			"Retirarse a la entrada (R)",
			func() -> void:
				unit_order_requested.emit(&"dungeon_retreat"))
	_retreat_button.visible = false
	_exit_dungeon_button = _make_button(order_row,
			"Salir (T, en la entrada)",
			func() -> void:
				unit_order_requested.emit(&"dungeon_exit"))
	_exit_dungeon_button.visible = false
	# Reclutamiento (cuartel construido seleccionado).
	_recruit_box = VBoxContainer.new()
	_recruit_box.add_theme_constant_override("separation", 4)
	_selection_box.add_child(_recruit_box)
	var recruit_title: Label = _make_label(_recruit_box,
			"Reclutar", 15)
	recruit_title.tooltip_text = \
			"Coste al ordenar; cola máxima 5 por cuartel. " \
			+ "Cancelar devuelve el coste completo de la última."
	var recruit_grid: GridContainer = GridContainer.new()
	recruit_grid.columns = 2
	recruit_grid.add_theme_constant_override("h_separation", 6)
	recruit_grid.add_theme_constant_override("v_separation", 6)
	_recruit_box.add_child(recruit_grid)
	for type_id: StringName in UnitCatalog.ORDER:
		var button: Button = Button.new()
		button.focus_mode = Control.FOCUS_NONE
		button.add_theme_font_size_override("font_size", 13)
		button.custom_minimum_size = Vector2(150.0, 52.0)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_style_button(button)
		var icon_path: String = UNIT_ICON_PATHS.get(type_id, "")
		if icon_path != "" and ResourceLoader.exists(icon_path):
			var resource: Resource = load(icon_path)
			if resource is Texture2D:
				button.icon = resource as Texture2D
				button.expand_icon = true
				button.icon_alignment = HORIZONTAL_ALIGNMENT_LEFT
		button.pressed.connect(func() -> void:
				recruit_requested.emit(_selected_instance_id,
						type_id))
		recruit_grid.add_child(button)
		_recruit_buttons[type_id] = button
	_queue_label = _make_label(_recruit_box, "Cola: —", 13)
	_queue_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_queue_label.custom_minimum_size.x = 300.0
	_cancel_recruit_button = _make_button(_recruit_box,
			"Cancelar última (reembolso completo)",
			func() -> void: cancel_recruit_requested.emit(
					_selected_instance_id))
	_recruit_box.visible = false
	_selection_box.visible = false
	var separator: HSeparator = HSeparator.new()
	column.add_child(separator)

	# --- Construcción ---
	var build_title: Label = _make_label(column, "Construir", 16)
	build_title.tooltip_text = \
			"Elige un edificio y haz clic en una casilla revelada. " \
			+ "Clic derecho o Esc cancela. Mayús+clic coloca varias."
	_build_scroll = ScrollContainer.new()
	# FOCUS_NONE también en el scroll: si tomara el foco, Espacio
	# dejaría de llegar a la pausa.
	_build_scroll.focus_mode = Control.FOCUS_NONE
	_build_scroll.mouse_filter = Control.MOUSE_FILTER_STOP
	_build_scroll.horizontal_scroll_mode = \
			ScrollContainer.SCROLL_MODE_DISABLED
	_build_scroll.custom_minimum_size = Vector2(316.0, 276.0)
	column.add_child(_build_scroll)
	_build_grid = GridContainer.new()
	_build_grid.columns = 2
	_build_grid.add_theme_constant_override("h_separation", 6)
	_build_grid.add_theme_constant_override("v_separation", 6)
	_build_grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_build_scroll.add_child(_build_grid)
	for building_id: StringName in BuildingCatalog.buildable_ids():
		var entry: Dictionary = building_info(building_id)
		var button: Button = Button.new()
		button.focus_mode = Control.FOCUS_NONE
		button.toggle_mode = true
		button.add_theme_font_size_override("font_size", 14)
		button.custom_minimum_size = Vector2(150.0, 56.0)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_style_button(button)
		button.text = "%s\n%s" % [String(entry["name"]),
				cost_text(entry["cost"])]
		# Icono del sprite real del edificio (set dark integrado).
		var icon: Texture2D = _building_icon(building_id)
		if icon != null:
			button.icon = icon
			button.expand_icon = true
			button.icon_alignment = HORIZONTAL_ALIGNMENT_LEFT
		button.tooltip_text = "%s — %s\n%s" % [String(entry["name"]),
				cost_text(entry["cost"]), String(entry["hint"])]
		# Captura por valor: building_id es local de la iteración.
		button.pressed.connect(
				func() -> void: build_requested.emit(building_id))
		_build_grid.add_child(button)
		_build_buttons[building_id] = button

	_train_button = Button.new()
	_train_button.focus_mode = Control.FOCUS_NONE
	_train_button.custom_minimum_size = Vector2(0, 40)
	_train_button.add_theme_font_size_override("font_size", 14)
	_train_button.text = "Entrenar trabajador\n%s" % cost_text(TRAIN_COST)
	_style_button(_train_button)
	_train_button.tooltip_text = \
			"Se entrena en el centro de mando (10 s). " \
			+ "Cuesta %s." % cost_text(TRAIN_COST)
	_train_button.pressed.connect(
			func() -> void: train_worker_requested.emit())
	column.add_child(_train_button)

	_auto_assign_check = CheckBox.new()
	_auto_assign_check.focus_mode = Control.FOCUS_NONE
	_auto_assign_check.add_theme_font_size_override("font_size", 14)
	DarkTheme.style_check(_auto_assign_check)
	_auto_assign_check.text = "Auto-asignación"
	_auto_assign_check.tooltip_text = \
			"Los trabajadores sin tarea recolectan solos del " \
			+ "depósito descubierto más cercano."
	_auto_assign_check.toggled.connect(
			func(enabled: bool) -> void: auto_assign_changed.emit(enabled))
	column.add_child(_auto_assign_check)

	var help_label: Label = _make_label(column,
			"Clic en unidad: seleccionar · Ctrl+arrastre: grupo · "
			+ "clic derecho: mover/atacar · F atacar-mover · "
			+ "P patrullar · H mantener · X detener · "
			+ "clic en criatura: cazar · clic en entrada de "
			+ "mazmorra descubierta: inspeccionar/entrar · dentro: "
			+ "clic suelo mover, clic enemigo atacar, H mantener, "
			+ "R retirarse, T salir", 12)
	help_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	help_label.custom_minimum_size.x = 300.0
	help_label.add_theme_color_override(
			"font_color", Color(0.62, 0.58, 0.50))


## Botón sombrío de piedra/madera con borde de latón viejo;
## pulsado en rojo sangre apagado, deshabilitado casi negro.
func _style_button(button: Button) -> void:
	DarkTheme.style_button(button)


func _make_label(parent: Control, text: String, font_size: int) -> Label:
	var label: Label = Label.new()
	label.text = text
	label.clip_text = false
	# IGNORE: el clic atraviesa la etiqueta y lo consume el panel.
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	DarkTheme.style_label(label, font_size, COLOR_BONE)
	label.add_theme_font_size_override("font_size", font_size)
	parent.add_child(label)
	return label


func _make_button(parent: Control, text: String,
		on_pressed: Callable) -> Button:
	var button: Button = Button.new()
	button.focus_mode = Control.FOCUS_NONE
	button.add_theme_font_size_override("font_size", 14)
	# Objetivo táctil mínimo ~40 px (QA Fase 9).
	button.custom_minimum_size = Vector2(0, 40)
	button.text = text
	_style_button(button)
	button.pressed.connect(on_pressed)
	parent.add_child(button)
	return button


## Ventana pequeña: una columna de botones y scroll más bajo para
## que el panel izquierdo no tape el superior ni el minimapa.
## Ventana grande: dos columnas y altura para ver casi todo sin
## scroll. Nunca se expulsa un control fuera de pantalla.
func _apply_responsive_layout() -> void:
	if _build_grid == null:
		return
	var viewport_size: Vector2 = get_viewport().get_visible_rect().size
	if viewport_size.x < 900.0:
		_build_grid.columns = 1
		_build_scroll.custom_minimum_size.x = 196.0
		_selection_info.custom_minimum_size.x = 196.0
	else:
		_build_grid.columns = 2
		_build_scroll.custom_minimum_size.x = 316.0
		_selection_info.custom_minimum_size.x = 300.0
	# Deja sitio al panel superior (~110) y al resto de la columna
	# izquierda (título, entrenar, auto-asignación, selección).
	var available: float = viewport_size.y - 360.0
	if _selection_box.visible:
		available -= 130.0
	if _recruit_box != null and _recruit_box.visible:
		available -= 230.0
	_build_scroll.custom_minimum_size.y = clampf(available, 112.0, 312.0)
	# En ventana estrecha la semilla cede su sitio a los controles.
	_seed_label.visible = viewport_size.x >= 820.0
	# Panel Fase 5: más estrecho en ventana pequeña y con scroll;
	# nunca tapa el minimapa (abajo a la derecha) ni el panel
	# superior. En ventana baja sube y el scroll hace el resto.
	if _phase5_panel != null:
		var panel_width: float = 312.0 if viewport_size.x >= 900.0 \
				else 238.0
		_phase5_panel.offset_left = -(panel_width + 12.0)
		_phase5_panel.offset_top = 160.0 \
				if viewport_size.y >= 620.0 else 128.0
		_phase5_toggle.offset_left = -(panel_width + 12.0)
		_phase5_toggle.offset_top = _phase5_panel.offset_top - 44.0
		_phase5_toggle.offset_bottom = _phase5_panel.offset_top - 4.0


# --- API hacia la escena principal (solo presentación) ---

func set_dangers_remaining(value: int) -> void:
	_dangers_label.text = "Peligros: %d" % value


func set_status(text: String) -> void:
	_status_label.text = text


func set_seed(seed_value: int) -> void:
	_seed_label.text = "Semilla: %d" % seed_value


func set_tile_info(text: String) -> void:
	_tile_label.text = text


func set_difficulty(index: int) -> void:
	_difficulty_option.selected = index


func set_paused(paused: bool) -> void:
	if _pause_button != null:
		_pause_button.text = "Seguir" if paused else "Pausa"


func set_speed_label(speed: float) -> void:
	if _speed_button != null:
		_speed_button.text = ("%s×" % str(speed)).replace(".0", "")


## Refresca recursos/población/botones desde un snapshot de la sim.
## amounts: tamaño 7 por índice de recurso. train_reason vacío =
## se puede entrenar; si no, es el motivo visible de deshabilitado.
func update_settlement(amounts: Array, capacity: int, population: int,
		pop_cap: int, starving: bool, has_house: bool,
		build_mode_id: StringName, auto_assign: bool,
		train_reason: String, has_wall: bool = false) -> void:
	for resource: int in range(1, 7):
		var amount: int = 0
		if resource < amounts.size():
			amount = int(amounts[resource])
		_resource_labels[resource].text = "%s: %d/%d" % [
			RESOURCE_SHORT[resource], amount, capacity]
	# Alimentos en rojo si hay hambre: aviso sin robar el estado.
	_resource_labels[WorldData.ResourceType.FOOD] \
			.add_theme_color_override("font_color",
				COLOR_BLOOD if starving
				else RESOURCE_COLORS[WorldData.ResourceType.FOOD])
	_population_label.text = "Población: %d/%d" % [population, pop_cap]
	_auto_assign_check.set_pressed_no_signal(auto_assign)
	_train_button.disabled = train_reason != ""
	_train_button.text = "Entrenar trabajador\n%s" % cost_text(TRAIN_COST)
	if train_reason != "":
		_train_button.text += "\n(%s)" % train_reason
	for building_id: StringName in BuildingCatalog.buildable_ids():
		var entry: Dictionary = building_info(building_id)
		var button: Button = _build_buttons[building_id]
		var reason: String = ""
		if _campaign_locked_buildings.has(building_id):
			reason = "se desbloquea en otra región"
		elif entry["prereq"] == &"house" and not has_house:
			reason = "requiere Casa"
		elif entry["prereq"] == &"wall" and not has_wall:
			reason = "requiere Muralla"
		elif not _can_afford(amounts, entry["cost"]):
			reason = "sin recursos"
		button.disabled = reason != ""
		button.set_pressed_no_signal(building_id == build_mode_id)
		button.text = "%s\n%s" % [String(entry["name"]),
				cost_text(entry["cost"])]
		if reason != "":
			button.text += "\n(%s)" % reason
		button.tooltip_text = "%s — %s\n%s" % [String(entry["name"]),
				cost_text(entry["cost"]), String(entry["hint"])]
		if reason != "":
			button.tooltip_text += "\nNo disponible: %s." % reason


func _can_afford(amounts: Array, cost: Dictionary) -> bool:
	for resource: Variant in cost.keys():
		var index: int = int(resource)
		var have: int = int(amounts[index]) if index < amounts.size() else 0
		if have < int(cost[resource]):
			return false
	return true


## info: title, lines, instance_id y etiquetas/visibilidad de los
## botones (upgrade_label/can_upgrade, repair_label/can_repair,
## demolish_label/can_demolish). Lo prepara la escena principal.
func _hide_military_selection() -> void:
	_attack_enemy_button.visible = false
	_enter_dungeon_button.visible = false
	_attack_dungeon_enemy_button.visible = false
	_retreat_button.visible = false
	_exit_dungeon_button.visible = false
	for order_id: Variant in _order_buttons.keys():
		var button: Button = _order_buttons[order_id]
		button.visible = false
	_recruit_box.visible = false


func show_building_selection(info: Dictionary) -> void:
	_selected_instance_id = int(info.get("instance_id", -1))
	_selected_worker_id = -1
	_selected_creature_id = -1
	_selected_enemy_id = -1
	_hide_military_selection()
	_selection_title.text = String(info.get("title", "Edificio"))
	_selection_info.text = String(info.get("lines", ""))
	_upgrade_button.visible = bool(info.get("can_upgrade", false))
	_upgrade_button.text = String(info.get("upgrade_label", "Mejorar"))
	_repair_button.visible = bool(info.get("can_repair", false))
	_repair_button.text = String(info.get("repair_label", "Reparar"))
	_work_button.visible = bool(info.get("can_work", false))
	_work_button.text = String(info.get("work_label", "Trabajar"))
	_demolish_button.visible = bool(info.get("can_demolish", false))
	_demolish_button.text = String(info.get("demolish_label", "Demoler"))
	_stop_button.visible = false
	_hunt_button.visible = false
	# Panel de reclutamiento si es cuartel construido.
	var recruit: Array = info.get("recruit", [])
	if not recruit.is_empty():
		_recruit_box.visible = true
		for item in recruit:
			var entry: Dictionary = item
			var type_id: StringName = entry.get("type_id", &"")
			if not _recruit_buttons.has(type_id):
				continue
			var button: Button = _recruit_buttons[type_id]
			button.text = String(entry.get("label", ""))
			button.tooltip_text = String(entry.get("tooltip", ""))
			button.disabled = bool(entry.get("disabled", false))
		_queue_label.text = String(info.get("queue_text", "Cola: —"))
		_cancel_recruit_button.disabled = \
				not bool(info.get("can_cancel_recruit", false))
	_selection_box.visible = true
	_apply_responsive_layout()


## info: title, lines, worker_id.
func show_worker_selection(info: Dictionary) -> void:
	_selected_worker_id = int(info.get("worker_id", -1))
	_selected_instance_id = -1
	_selected_creature_id = -1
	_selected_enemy_id = -1
	_hide_military_selection()
	_selection_title.text = String(info.get("title", "Trabajador"))
	_selection_info.text = String(info.get("lines", ""))
	_upgrade_button.visible = false
	_repair_button.visible = false
	_work_button.visible = false
	_demolish_button.visible = false
	_stop_button.visible = true
	_stop_button.text = "Detener"
	_hunt_button.visible = false
	_selection_box.visible = true
	_apply_responsive_layout()


## info: title, lines, creature_id. Botón Cazar siempre visible:
## la orden repetida no duplica tarea (la sim sube prioridad).
func show_creature_selection(info: Dictionary) -> void:
	_selected_creature_id = int(info.get("creature_id", -1))
	_selected_instance_id = -1
	_selected_worker_id = -1
	_selected_enemy_id = -1
	_hide_military_selection()
	_selection_title.text = String(info.get("title", "Criatura"))
	_selection_info.text = String(info.get("lines", ""))
	_upgrade_button.visible = false
	_repair_button.visible = false
	_work_button.visible = false
	_demolish_button.visible = false
	_stop_button.visible = false
	_hunt_button.visible = true
	_hunt_button.text = "Cazar"
	_selection_box.visible = true
	_apply_responsive_layout()


## info: title, lines (una o varias unidades seleccionadas).
func show_unit_selection(info: Dictionary) -> void:
	_selected_instance_id = -1
	_selected_worker_id = -1
	_selected_creature_id = -1
	_selected_enemy_id = -1
	_hide_military_selection()
	_selection_title.text = String(info.get("title", "Ejército"))
	_selection_info.text = String(info.get("lines", ""))
	_upgrade_button.visible = false
	_repair_button.visible = false
	_work_button.visible = false
	_demolish_button.visible = false
	_stop_button.visible = false
	_hunt_button.visible = false
	var interior: bool = bool(info.get("interior", false))
	for order_id: Variant in _order_buttons.keys():
		var button: Button = _order_buttons[order_id]
		# Dentro solo Mantener (H); fuera, las cinco órdenes.
		button.visible = not interior or order_id == &"hold"
	_retreat_button.visible = interior
	_exit_dungeon_button.visible = interior
	_selection_box.visible = true
	_apply_responsive_layout()


## info: title, lines, enemy_id, can_attack.
func show_enemy_selection(info: Dictionary) -> void:
	_selected_enemy_id = int(info.get("enemy_id", -1))
	_selected_instance_id = -1
	_selected_worker_id = -1
	_selected_creature_id = -1
	_hide_military_selection()
	_selection_title.text = String(info.get("title", "Enemigo"))
	_selection_info.text = String(info.get("lines", ""))
	_upgrade_button.visible = false
	_repair_button.visible = false
	_work_button.visible = false
	_demolish_button.visible = false
	_stop_button.visible = false
	_hunt_button.visible = false
	_attack_enemy_button.visible = bool(info.get("can_attack", false))
	_selection_box.visible = true
	_apply_responsive_layout()


## HUD militar + oleada + jefe. wave_text vacío oculta el aviso;
## boss_hp_max 0 oculta la barra de jefe.
func update_military(military_pop: int, upkeep: int,
		queue_total: int, military_starving: bool, wave_text: String,
		boss_name: String, boss_hp: int, boss_hp_max: int,
		boss_phase: int) -> void:
	_military_label.text = "Ejército: %d pob. · manutención %d" % [
		military_pop, upkeep]
	if queue_total > 0:
		_military_label.text += " · cola %d" % queue_total
	if military_starving:
		_military_label.text += " · ¡HAMBRE!"
	_military_label.add_theme_color_override("font_color",
			COLOR_BLOOD if military_starving
			else Color(0.85, 0.66, 0.35))
	_wave_label.text = wave_text
	_wave_label.visible = wave_text != ""
	if boss_hp_max > 0:
		_boss_row.visible = true
		_boss_label.text = "%s — fase %d · %d/%d" % [boss_name,
				boss_phase, boss_hp, boss_hp_max]
		_boss_bar.value = clampf(float(boss_hp) / float(boss_hp_max),
				0.0, 1.0)
	else:
		_boss_row.visible = false


## Fase 8: objetivos de la región y paso actual del tutorial.
## Textos vacíos ocultan cada fila (modo libre / tutorial hecho).
func update_campaign(objectives_text: String,
		tutorial_text: String) -> void:
	_campaign_label.text = objectives_text
	_campaign_label.visible = objectives_text != ""
	_tutorial_label.text = tutorial_text
	_tutorial_row.visible = tutorial_text != ""


func set_campaign_locked_buildings(locked: Array) -> void:
	_campaign_locked_buildings = locked.duplicate()


func clear_selection() -> void:
	_selected_instance_id = -1
	_selected_worker_id = -1
	_selected_creature_id = -1
	_selected_enemy_id = -1
	_selected_dungeon_id = -1
	_selected_dungeon_enemy_id = -1
	_hide_military_selection()
	_selection_box.visible = false
	_apply_responsive_layout()


## Nueva partida / sin sim: paneles a su estado inicial, sin emitir
## señales (la escena principal resetea su propio estado).
func reset_panels() -> void:
	clear_selection()
	_flag_mode_check.set_pressed_no_signal(false)
	_auto_assign_check.set_pressed_no_signal(true)
	for building_id: Variant in _build_buttons.keys():
		var button: Button = _build_buttons[building_id]
		button.set_pressed_no_signal(false)
		button.disabled = true
	_train_button.disabled = true
	_train_button.text = "Entrenar trabajador\n%s" % cost_text(TRAIN_COST)
	for resource: int in range(1, 7):
		_resource_labels[resource].text = "%s: —" % RESOURCE_SHORT[resource]
	_population_label.text = "Población: —"
	_military_label.text = "Ejército: —"
	_wave_label.text = ""
	_wave_label.visible = false
	_boss_row.visible = false
	if _campaign_label != null:
		_campaign_label.visible = false
	if _tutorial_row != null:
		_tutorial_row.visible = false
	_campaign_locked_buildings = []
	_kingdom_label.text = "Reino: —"
	_phase5_signature = ""
	_draft_discard_id = &""
	_draft_options_cache = []
	_hand_cache = []
	_phase5_collapsed = false
	if _phase5_panel != null:
		_phase5_panel.visible = true
		_phase5_toggle.text = "Cartas · Reliquias · Objetivos ▾"
		_cards_section.visible = true
		_relics_section.visible = true
		_objectives_section.visible = true
		_clear_box(_hand_box)
		_clear_box(_draft_box)
		_draft_box.visible = false
		_clear_box(_relics_box)
		_clear_box(_objectives_box)
		_deck_label.text = "Mazo: —"
		_modifiers_label.text = ""
		_target_row.visible = false


# --- Fase 5: panel derecho (cartas/reliquias/objetivos) ------------------
# Panel con scroll propio: consume clics, controles FOCUS_NONE y
# responsive (ver _apply_responsive_layout). La mano va arriba para
# que siga visible; draft encima de la mano cuando está activo.

func _build_phase5_panel(panel_style: StyleBoxFlat) -> void:
	_phase5_toggle = Button.new()
	_phase5_toggle.focus_mode = Control.FOCUS_NONE
	_phase5_toggle.custom_minimum_size = Vector2(0, 40)
	_phase5_toggle.add_theme_font_size_override("font_size", 14)
	_phase5_toggle.text = "Cartas · Reliquias · Objetivos ▾"
	_style_button(_phase5_toggle)
	_phase5_toggle.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_phase5_toggle.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_phase5_toggle.offset_left = -324.0
	_phase5_toggle.offset_right = -12.0
	_phase5_toggle.offset_top = 116.0
	_phase5_toggle.offset_bottom = 156.0
	_phase5_toggle.pressed.connect(_on_phase5_toggle)
	add_child(_phase5_toggle)

	_phase5_panel = PanelContainer.new()
	_phase5_panel.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_phase5_panel.anchor_bottom = 1.0
	_phase5_panel.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_phase5_panel.offset_left = -324.0
	_phase5_panel.offset_right = -12.0
	_phase5_panel.offset_top = 160.0
	# Sobre el minimapa (160 px + márgenes): nunca lo tapa.
	_phase5_panel.offset_bottom = -184.0
	_phase5_panel.mouse_filter = Control.MOUSE_FILTER_STOP
	_phase5_panel.add_theme_stylebox_override("panel", panel_style)
	add_child(_phase5_panel)

	var scroll: ScrollContainer = ScrollContainer.new()
	scroll.focus_mode = Control.FOCUS_NONE
	scroll.mouse_filter = Control.MOUSE_FILTER_STOP
	scroll.horizontal_scroll_mode = \
			ScrollContainer.SCROLL_MODE_DISABLED
	_phase5_panel.add_child(scroll)
	var column: VBoxContainer = VBoxContainer.new()
	column.add_theme_constant_override("separation", 6)
	column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(column)

	var tabs: HFlowContainer = HFlowContainer.new()
	tabs.add_theme_constant_override("h_separation", 6)
	tabs.add_theme_constant_override("v_separation", 4)
	column.add_child(tabs)
	_make_button(tabs, "Cartas", func() -> void:
			_cards_section.visible = not _cards_section.visible)
	_make_button(tabs, "Reliquias", func() -> void:
			_relics_section.visible = not _relics_section.visible)
	_make_button(tabs, "Objetivos", func() -> void:
			_objectives_section.visible = \
					not _objectives_section.visible)

	# Draft 1 de 3 (solo visible con draft activo).
	_draft_box = VBoxContainer.new()
	_draft_box.add_theme_constant_override("separation", 5)
	column.add_child(_draft_box)
	_draft_box.visible = false

	_cards_section = VBoxContainer.new()
	_cards_section.add_theme_constant_override("separation", 5)
	column.add_child(_cards_section)
	var cards_title: Label = _make_label(_cards_section,
			"Mano de cartas", 16)
	cards_title.tooltip_text = "Jugar o descartar roba una carta " \
			+ "de reemplazo. Robar es libre si la mano no está llena."
	_deck_label = _make_label(_cards_section, "Mazo: —", 13)
	_modifiers_label = _make_label(_cards_section, "", 13)
	_modifiers_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_modifiers_label.add_theme_color_override(
			"font_color", Color(0.72, 0.62, 0.95))
	_target_row = HBoxContainer.new()
	_target_row.add_theme_constant_override("separation", 6)
	_cards_section.add_child(_target_row)
	_target_label = _make_label(_target_row, "", 13)
	_target_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_target_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_make_button(_target_row, "Cancelar objetivo (Esc)",
			func() -> void: card_target_cancelled.emit())
	_target_row.visible = false
	_hand_box = VBoxContainer.new()
	_hand_box.add_theme_constant_override("separation", 6)
	_cards_section.add_child(_hand_box)
	_draw_button = _make_button(_cards_section, "Robar carta",
			func() -> void: card_draw_requested.emit())

	_relics_section = VBoxContainer.new()
	_relics_section.add_theme_constant_override("separation", 5)
	column.add_child(_relics_section)
	_make_label(_relics_section, "Reliquias", 16)
	_relics_box = VBoxContainer.new()
	_relics_box.add_theme_constant_override("separation", 6)
	_relics_section.add_child(_relics_box)

	_objectives_section = VBoxContainer.new()
	_objectives_section.add_theme_constant_override("separation", 5)
	column.add_child(_objectives_section)
	_make_label(_objectives_section, "Renombre y objetivos", 16)
	_objectives_box = VBoxContainer.new()
	_objectives_box.add_theme_constant_override("separation", 5)
	_objectives_section.add_child(_objectives_box)


func _on_phase5_toggle() -> void:
	_phase5_collapsed = not _phase5_collapsed
	_phase5_panel.visible = not _phase5_collapsed
	_phase5_toggle.text = "Cartas · Reliquias · Objetivos %s" \
			% ("▸" if _phase5_collapsed else "▾")


func _clear_box(box: VBoxContainer) -> void:
	if box == null:
		return
	for child: Node in box.get_children():
		box.remove_child(child)
		child.queue_free()


func _rarity_text(rarity: StringName) -> String:
	match rarity:
		&"rara":
			return "Rara"
		&"epica":
			return "Épica"
		_:
			return "Común"


func _rarity_color(rarity: StringName) -> Color:
	match rarity:
		&"rara":
			return Color(0.45, 0.70, 0.95)
		&"epica":
			return Color(0.78, 0.52, 1.0)
		_:
			return Color(0.78, 0.76, 0.68)


## Fila de carta: icono mapeado, nombre, rareza, coste exacto y
## descripción exacta del catálogo (vía snapshot de game.gd).
func _card_row(parent: Control, entry: Dictionary,
		buttons: Array) -> void:
	var box: VBoxContainer = VBoxContainer.new()
	box.add_theme_constant_override("separation", 2)
	parent.add_child(box)
	var head: HBoxContainer = HBoxContainer.new()
	head.add_theme_constant_override("separation", 8)
	box.add_child(head)
	var card_id: StringName = entry.get("card_id", &"")
	var icon: TextureRect = TextureRect.new()
	icon.custom_minimum_size = Vector2(46, 46)
	icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	icon.texture = _icon_for_path(
			String(CARD_ICON_PATHS.get(card_id, "")))
	head.add_child(icon)
	var title: Label = _make_label(head, "%s · %s\nCoste: %s" % [
			String(entry.get("name", "")),
			_rarity_text(entry.get("rarity", &"comun")),
			String(entry.get("cost_text", ""))], 14)
	title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	title.add_theme_color_override("font_color",
			_rarity_color(entry.get("rarity", &"comun")))
	var description: Label = _make_label(box,
			String(entry.get("description", "")), 13)
	description.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	if buttons.is_empty():
		return
	var row: HFlowContainer = HFlowContainer.new()
	row.add_theme_constant_override("h_separation", 6)
	row.add_theme_constant_override("v_separation", 4)
	box.add_child(row)
	for definition in buttons:
		var label: String = String(definition[0])
		var action: StringName = definition[1]
		var button: Button = _make_button(row, label,
				func() -> void:
					if action == &"play":
						card_play_requested.emit(card_id)
					elif action == &"discard":
						card_discard_requested.emit(card_id)
					elif action == &"choose":
						draft_choose_requested.emit(card_id,
								_draft_discard_id))
		if action == &"choose" and bool(entry.get("choose_disabled",
				false)):
			button.disabled = true
			button.text = label + " (elige descarte)"


func _rebuild_hand(hand: Array) -> void:
	_clear_box(_hand_box)
	if hand.is_empty():
		var empty: Label = _make_label(_hand_box,
				"Mano vacía: roba una carta.", 13)
		empty.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		return
	for entry: Dictionary in hand:
		var play_label: String = "Jugar (objetivo…)" \
				if bool(entry.get("needs_target", false)) else "Jugar"
		_card_row(_hand_box, entry,
				[[play_label, &"play"], ["Descartar", &"discard"]])


func _rebuild_draft(draft: Dictionary, hand: Array) -> void:
	_clear_box(_draft_box)
	if draft.is_empty():
		_draft_box.visible = false
		_draft_options_cache = []
		return
	_draft_box.visible = true
	# Un draft nuevo nunca queda escondido tras el panel plegado.
	if _phase5_collapsed:
		_on_phase5_toggle()
	var title: Label = _make_label(_draft_box,
			"Elige 1 carta de 3 (%s)" \
					% String(draft.get("source_text", "draft")), 16)
	title.add_theme_color_override("font_color", COLOR_BLOOD)
	title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var hand_full: bool = hand.size() >= CardCatalog.HAND_LIMIT
	if hand_full:
		var note: Label = _make_label(_draft_box,
				"Mano llena (%d/%d): elige primero qué carta "
						% [hand.size(), CardCatalog.HAND_LIMIT]
						+ "descartas para hacer hueco.", 13)
		note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		for entry: Dictionary in hand:
			var hand_id: StringName = entry.get("card_id", &"")
			var chosen: bool = hand_id == _draft_discard_id
			var button: Button = _make_button(_draft_box,
					"%sDescartar: %s" % ["✓ " if chosen else "",
							String(entry.get("name", ""))],
					func() -> void:
						_draft_discard_id = hand_id
						_rebuild_draft(draft, hand))
			button.toggle_mode = true
			button.set_pressed_no_signal(chosen)
	for entry: Dictionary in draft.get("options", []):
		var option: Dictionary = entry.duplicate()
		option["choose_disabled"] = hand_full \
				and _draft_discard_id == &""
		_card_row(_draft_box, option, [["Elegir esta", &"choose"]])


func _rebuild_relics(relics: Array) -> void:
	_clear_box(_relics_box)
	if relics.is_empty():
		var empty: Label = _make_label(_relics_box,
				"Sin reliquias: derrota a un guardián de mazmorra "
						+ "o a Vorath.", 13)
		empty.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		return
	for entry: Dictionary in relics:
		var head: HBoxContainer = HBoxContainer.new()
		head.add_theme_constant_override("separation", 8)
		_relics_box.add_child(head)
		var icon: TextureRect = TextureRect.new()
		icon.custom_minimum_size = Vector2(42, 42)
		icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
		icon.texture = _icon_for_path(String(RELIC_ICON_PATHS.get(
				entry.get("relic_id", &""), "")))
		head.add_child(icon)
		var text: Label = _make_label(head, "%s\n%s" % [
				String(entry.get("name", "")),
				String(entry.get("description", ""))], 13)
		text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		text.size_flags_horizontal = Control.SIZE_EXPAND_FILL


func _rebuild_objectives(info: Dictionary) -> void:
	_clear_box(_objectives_box)
	var head: Label = _make_label(_objectives_box,
			String(info.get("kingdom_text", "")), 14)
	head.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	head.add_theme_color_override("font_color",
			Color(0.72, 0.62, 0.95))
	for entry: Dictionary in info.get("objectives", []):
		var completed: bool = bool(entry.get("completed", false))
		var text: Label = _make_label(_objectives_box,
				"%s %s (%d/%d)\n%s\nRecompensa: %s" % [
						"✓" if completed else "○",
						String(entry.get("name", "")),
						int(entry.get("progress", 0)),
						int(entry.get("target", 0)),
						String(entry.get("description", "")),
						String(entry.get("reward_text", ""))], 13)
		text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		text.add_theme_color_override("font_color",
				Color(0.55, 0.85, 0.50) if completed else COLOR_BONE)


## Snapshot Fase 5 de game.gd. Reconstruye solo si cambia la
## estructura (mano/draft/reliquias/objetivos); textos volátiles
## (mazo, modificadores con tiempo, objetivo) se actualizan siempre
## sin recrear controles bajo el cursor.
func update_phase5(info: Dictionary) -> void:
	_kingdom_label.text = String(info.get("kingdom_short", "Reino: —"))
	_deck_label.text = "Mazo: %d · descarte: %d · mano: %d/%d" % [
			int(info.get("deck_count", 0)),
			int(info.get("discard_count", 0)),
			(info.get("hand", []) as Array).size(),
			CardCatalog.HAND_LIMIT]
	var modifiers: String = String(info.get("modifiers_text", ""))
	_modifiers_label.text = modifiers
	_modifiers_label.visible = modifiers != ""
	var target_name: String = String(info.get("target_card_name", ""))
	_target_row.visible = target_name != ""
	if target_name != "":
		_target_label.text = "Objetivo de %s: clic en una casilla " \
				% target_name + "del mapa exterior (Esc cancela)."
	var draw_reason: String = String(info.get("draw_reason", ""))
	_draw_button.disabled = draw_reason != ""
	_draw_button.text = "Robar carta" if draw_reason == "" \
			else "Robar carta (%s)" % draw_reason
	var signature: String = String(info.get("signature", ""))
	if signature == _phase5_signature:
		return
	var draft: Dictionary = info.get("draft", {})
	var options: Array = draft.get("options", [])
	var options_key: String = ""
	for entry: Dictionary in options:
		options_key += String(entry.get("card_id", "")) + ","
	var cached_key: String = ""
	for entry: Dictionary in _draft_options_cache:
		cached_key += String(entry.get("card_id", "")) + ","
	if options_key != cached_key:
		_draft_discard_id = &""
	if _draft_discard_id != &"":
		var discard_still_in_hand: bool = false
		for entry: Dictionary in info.get("hand", []):
			if entry.get("card_id", &"") == _draft_discard_id:
				discard_still_in_hand = true
				break
		if not discard_still_in_hand:
			_draft_discard_id = &""
	_phase5_signature = signature
	_hand_cache = info.get("hand", [])
	_draft_options_cache = options
	_rebuild_hand(_hand_cache)
	_rebuild_draft(draft, _hand_cache)
	_rebuild_relics(info.get("relics", []))
	_rebuild_objectives(info)


## Barra del guardián visible (reutiliza la fila de jefe; game.gd
## la llama tras update_military solo si el guardián se ve).
func update_guardian(guardian_name: String, hp: int, hp_max: int,
		phase: int) -> void:
	if hp_max <= 0:
		return
	_boss_row.visible = true
	_boss_label.text = "%s — fase %d · %d/%d" % [
			guardian_name, phase, hp, hp_max]
	_boss_bar.value = clampf(float(hp) / float(hp_max), 0.0, 1.0)


## info: title, lines, dungeon_id, can_enter, enter_label. Sin
## unidades válidas no hay botón muerto: can_enter false lo oculta
## y el motivo exacto va en lines (lo prepara game.gd).
func show_dungeon_selection(info: Dictionary) -> void:
	_selected_dungeon_id = int(info.get("dungeon_id", -1))
	_selected_instance_id = -1
	_selected_worker_id = -1
	_selected_creature_id = -1
	_selected_enemy_id = -1
	_selected_dungeon_enemy_id = -1
	_hide_military_selection()
	_selection_title.text = String(info.get("title", "Mazmorra"))
	_selection_info.text = String(info.get("lines", ""))
	_upgrade_button.visible = false
	_repair_button.visible = false
	_work_button.visible = false
	_demolish_button.visible = false
	_stop_button.visible = false
	_hunt_button.visible = false
	_enter_dungeon_button.visible = bool(info.get("can_enter", false))
	_enter_dungeon_button.text = String(info.get("enter_label",
			"Entrar en la mazmorra"))
	_selection_box.visible = true
	_apply_responsive_layout()


## info: title, lines, enemy_id, can_attack (enemigo interior
## visible; con expedición seleccionada el clic ya ataca).
func show_dungeon_enemy_selection(info: Dictionary) -> void:
	_selected_dungeon_enemy_id = int(info.get("enemy_id", -1))
	_selected_instance_id = -1
	_selected_worker_id = -1
	_selected_creature_id = -1
	_selected_enemy_id = -1
	_selected_dungeon_id = -1
	_hide_military_selection()
	_selection_title.text = String(info.get("title", "Enemigo"))
	_selection_info.text = String(info.get("lines", ""))
	_upgrade_button.visible = false
	_repair_button.visible = false
	_work_button.visible = false
	_demolish_button.visible = false
	_stop_button.visible = false
	_hunt_button.visible = false
	_attack_dungeon_enemy_button.visible = bool(
			info.get("can_attack", false))
	_selection_box.visible = true
	_apply_responsive_layout()
