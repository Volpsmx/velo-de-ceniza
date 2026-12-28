class_name AutomapView
extends Control
## Automapa-pergamino (Fase 3): dibuja solo las líneas que la lógica
## declara visibles (WorldModel.lineas_automapa: sectores visitados,
## secretas sin abrir como pared normal) sobre el pergamino de la
## Fase 1, con el jugador y su orientación. Solo presentación.

const COLORES := {
	"pared": Color(0.45, 0.36, 0.24),
	"puerta": Color(0.85, 0.70, 0.40),
	"sigilo_brasa": Color(0.95, 0.30, 0.18),
	"sigilo_velo": Color(0.70, 0.40, 0.95),
	"sigilo_ceniza": Color(0.80, 0.75, 0.55),
	"salida": Color(0.45, 0.95, 0.55),
	"salida_secreta": Color(0.95, 0.85, 0.30),
}

var _lineas: Array = []
var _dormidos: Array = []  # Campana de vigía: [{pos, enemigo}]
var _jugador := Vector2.ZERO
var _yaw := 0.0
var _pergamino: TextureRect
var _titulo: Label
var _leyenda: Label


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	anchor_right = 1.0
	anchor_bottom = 1.0
	offset_left = 0
	offset_top = 0
	offset_right = 0
	offset_bottom = 0
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false
	_pergamino = TextureRect.new()
	if ResourceLoader.exists("res://assets/ui/automapa_pergamino.png"):
		_pergamino.texture = load("res://assets/ui/automapa_pergamino.png")
	_pergamino.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_pergamino.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_pergamino.set_anchors_preset(Control.PRESET_FULL_RECT)
	_pergamino.modulate = Color(1, 1, 1, 0.92)
	_pergamino.mouse_filter = Control.MOUSE_FILTER_IGNORE
	# El _draw del padre va antes que los hijos: sin esto el
	# pergamino tapaba las líneas y marcadores del mapa.
	_pergamino.show_behind_parent = true
	add_child(_pergamino)
	_titulo = Label.new()
	_titulo.text = "AUTOMAPA — Tab o Mapa para cerrar"
	_titulo.add_theme_font_size_override("font_size", 20)
	_titulo.add_theme_color_override("font_color",
		Color(0.94, 0.82, 0.56))
	_titulo.set_anchors_preset(Control.PRESET_CENTER_TOP)
	_titulo.offset_left = -260
	_titulo.offset_top = 18
	_titulo.offset_right = 260
	_titulo.offset_bottom = 48
	_titulo.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_titulo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_titulo)
	_leyenda = Label.new()
	_leyenda.text = "◆ enemigo dormido (Campana de vigía)"
	_leyenda.add_theme_font_size_override("font_size", 17)
	_leyenda.add_theme_color_override("font_color",
		Color(0.55, 0.25, 0.75))
	_leyenda.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	_leyenda.offset_left = -260
	_leyenda.offset_top = -46
	_leyenda.offset_right = 260
	_leyenda.offset_bottom = -16
	_leyenda.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_leyenda.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_leyenda.visible = false
	add_child(_leyenda)


## dormidos: salida de CombatSim.enemigos_dormidos_automapa();
## vacía sin la reliquia Campana de vigía, así que sin ella no se
## filtra ningún enemigo por esta vía.
func mostrar(lineas: Array, jugador: Vector2, yaw: float,
		dormidos: Array = []) -> void:
	_lineas = lineas
	_dormidos = dormidos
	_jugador = jugador
	_yaw = yaw
	visible = true
	# Bajo CanvasLayer el tamaño podía quedar en 0 y el mapa
	# no se dibujaba: anclas y offsets explícitos al mostrar.
	anchor_right = 1.0
	anchor_bottom = 1.0
	offset_left = 0
	offset_top = 0
	offset_right = 0
	offset_bottom = 0
	if _leyenda != null:
		_leyenda.visible = not _dormidos.is_empty()
	queue_redraw()


func ocultar() -> void:
	visible = false


func _draw() -> void:
	if _lineas.is_empty():
		return
	var min_p := _jugador
	var max_p := _jugador
	for linea in _lineas:
		var a: Vector2 = linea["a"]
		var b: Vector2 = linea["b"]
		min_p = Vector2(minf(min_p.x, minf(a.x, b.x)), minf(min_p.y, minf(a.y, b.y)))
		max_p = Vector2(maxf(max_p.x, maxf(a.x, b.x)), maxf(max_p.y, maxf(a.y, b.y)))
	# La Campana revela dormidos también fuera de lo visitado:
	# el encuadre los incluye para que el marcador se vea.
	for dormido in _dormidos:
		var pos_d: Vector2 = dormido["pos"]
		min_p = Vector2(minf(min_p.x, pos_d.x),
			minf(min_p.y, pos_d.y))
		max_p = Vector2(maxf(max_p.x, pos_d.x),
			maxf(max_p.y, pos_d.y))
	var diferencia := max_p - min_p
	var tam := Vector2(maxf(diferencia.x, 1.0), maxf(diferencia.y, 1.0))
	var margen := 70.0
	var escala: float = minf((size.x - margen * 2.0) / tam.x,
		(size.y - margen * 2.0) / tam.y)
	var centro_mapa := (min_p + max_p) / 2.0
	var centro_pantalla := size / 2.0
	var a_pantalla := func(p: Vector2) -> Vector2:
		# norte del mapa (+y) hacia arriba de la pantalla
		return centro_pantalla + Vector2(
			(p.x - centro_mapa.x) * escala,
			-(p.y - centro_mapa.y) * escala)
	for linea in _lineas:
		var color: Color = COLORES.get(linea["tipo"], COLORES["pared"])
		var ancho := 3.0 if linea["tipo"] != "pared" else 2.0
		draw_line(a_pantalla.call(linea["a"]),
			a_pantalla.call(linea["b"]), color, ancho)
	# Dormidos (solo con Campana de vigía): rombo violeta con
	# anillo brasa, legible sobre el pergamino y distinto de la
	# flecha del jugador y de los colores de pared/puerta.
	for dormido in _dormidos:
		var pd: Vector2 = a_pantalla.call(dormido["pos"])
		draw_circle(pd, 18.0, Color(0.05, 0.03, 0.08, 0.72))
		draw_arc(pd, 17.0, 0.0, TAU, 32,
			Color(1.0, 0.60, 0.22), 3.0)
		draw_colored_polygon(PackedVector2Array([
			pd + Vector2(0, -13), pd + Vector2(9, 0),
			pd + Vector2(0, 13), pd + Vector2(-9, 0)]),
			Color(0.68, 0.34, 1.0))
		draw_circle(pd, 3.5, Color(1.0, 0.88, 0.58))
	# jugador: flecha según yaw (0 = +x este, antihorario)
	var pj: Vector2 = a_pantalla.call(_jugador)
	var dir := Vector2(cos(_yaw), -sin(_yaw))
	var perp := Vector2(-dir.y, dir.x)
	draw_colored_polygon(PackedVector2Array([
		pj + dir * 14.0, pj - dir * 8.0 + perp * 7.0,
		pj - dir * 8.0 - perp * 7.0]), Color(0.95, 0.90, 0.75))
