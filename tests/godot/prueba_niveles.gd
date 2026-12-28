extends Node
## Prueba de humo sobre el juego real: arranca main.tscn, carga todos
## los niveles, recorre los menús y revisa el catálogo de progresión.
## No escribe partidas, perfil ni ajustes del jugador.
## Uso: godot --headless --path . res://tests/godot/prueba_niveles.tscn
## Sale con código 0 si todo va bien y 1 si algo falla.

const TICKS_POR_NIVEL := 60

var _fallos: Array[String] = []


func _ready() -> void:
	var juego: Node = (load("res://src/main.tscn") as PackedScene) \
		.instantiate()
	add_child(juego)
	await get_tree().process_frame
	# Si main.gd (o algo de lo que depende) no compila, el nodo
	# queda sin script y el juego sería una pantalla vacía.
	if not juego.has_method("_preparar_nivel"):
		_fallos.append("main.gd no compila: revisa los errores de arriba")
		_terminar()
		return
	await _probar_niveles(juego)
	await _probar_menus(juego)
	_probar_catalogo(juego)
	_terminar()


func _probar_niveles(juego: Node) -> void:
	var cargados := 0
	for episodio in range(1, 5):
		for i in 6:
			var secreto := i == 5
			var nombre := "E%d %s" % [episodio,
				"secreto" if secreto else "M%d" % (i + 1)]
			var resultado: Dictionary = juego._preparar_nivel(
				juego._params_nivel(0 if secreto else i, secreto,
					false, {}, [], [], episodio))
			if not resultado["ok"]:
				_fallos.append("%s no carga: %s"
					% [nombre, resultado["detalle"]])
				continue
			juego._fijar_estado(juego.Estado.JUGANDO)
			juego._hud.ocultar_pantallas()
			for t in TICKS_POR_NIVEL:
				await get_tree().physics_frame
			var antes: String = JSON.stringify(
				juego._sim.estado_guardable(), "", true, true)
			if not juego._sim.restaurar_estado(JSON.parse_string(antes)):
				_fallos.append("%s: no restaura su snapshot" % nombre)
			cargados += 1
	print("niveles cargados: %d/24" % cargados)


func _probar_menus(juego: Node) -> void:
	juego._pausar()
	await get_tree().process_frame
	juego._reanudar()
	for funcion in ["_mostrar_menu", "_abrir_campana",
			"_abrir_opciones", "_abrir_creditos", "_mostrar_titulo"]:
		juego.call(funcion)
		await get_tree().process_frame
	print("menús recorridos")


func _probar_catalogo(juego: Node) -> void:
	var sustituta: String = ProgressionCatalog.RECOMPENSA_SUSTITUTA["id"]
	for grupo in [["carta", ProgressionCatalog.CARTAS.keys()],
			["reliquia", ProgressionCatalog.RELIQUIAS.keys()]]:
		var ids: Array = grupo[1].duplicate()
		ids.append(sustituta)
		for opcion in juego._opciones(ids, grupo[0]):
			if String(opcion["descripcion"]) == "":
				_fallos.append("%s sin descripción: %s"
					% [grupo[0], opcion["id"]])
	print("catálogo revisado")


func _terminar() -> void:
	for fallo in _fallos:
		printerr("FALLO: " + fallo)
	print("PRUEBA OK" if _fallos.is_empty()
		else "PRUEBA FALLIDA (%d)" % _fallos.size())
	get_tree().quit(0 if _fallos.is_empty() else 1)
