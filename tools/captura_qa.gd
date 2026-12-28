extends Node
## Arnés de captura QA (Fase 6): NO forma parte del juego ni se
## registra en project.godot del entregable. Se añade como autoload
## solo en la copia usada para capturar (ver
## docs/qa-fase6-capturas.md). Recorre título -> menú -> campaña
## -> opciones -> E1M1 (spawn congelado) -> automapa sin/con
## Campana de vigía -> las 6 armas -> E4M1 y guarda PNG reales
## del viewport renderizado.
## Uso: godot --path <copia> -- --salida=/ruta/carpeta

var _salida := "/tmp/velo-capturas"


func _ready() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--salida="):
			_salida = arg.trim_prefix("--salida=")
	DirAccess.make_dir_recursive_absolute(_salida)
	_ejecutar.call_deferred()


func _esperar(frames: int) -> void:
	for i in frames:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw


func _capturar(nombre: String) -> void:
	await RenderingServer.frame_post_draw
	var imagen := get_viewport().get_texture().get_image()
	var ruta := _salida.path_join(nombre)
	var error := imagen.save_png(ruta)
	print("CAPTURA_QA ", nombre, " ", imagen.get_size(),
		" error=", error)


func _volcar(main: Node, etiqueta: String) -> void:
	var sim: Variant = main.get("_sim")
	var camara: Camera3D = main.get("_camara")
	print("CAPTURA_QA ", etiqueta,
		" viewport=", get_viewport().get_visible_rect().size,
		" jugador=", sim.pos_jugador(),
		" yaw_grados=", rad_to_deg(sim.jugador.yaw),
		" camara_pos=", camara.position,
		" camara_rot_y_grados=", rad_to_deg(camara.rotation.y),
		" vida=", sim.vida, " arma=", sim.arma_actual)
	var hud: Node = main.get("_hud")
	for hijo in hud.get_children():
		if hijo is Control and (hijo as Control).visible:
			var c := hijo as Control
			var texto := ""
			if c is Label:
				texto = (c as Label).text.replace("\n", " | ")
			print("CAPTURA_QA HUD ", c.get_class(),
				" rect=", c.get_global_rect(),
				" texto='", texto, "'")


func _ejecutar() -> void:
	await _esperar(45)
	var main := get_tree().current_scene
	if main == null:
		main = get_node_or_null("/root/Main")
	if main == null:
		push_error("CAPTURA_QA sin escena principal")
		get_tree().quit(2)
		return
	await _capturar("titulo.png")
	main.call("_mostrar_menu")
	await _esperar(35)
	await _capturar("menu.png")
	main.call("_abrir_campana")
	await _esperar(35)
	await _capturar("campana.png")
	main.call("_abrir_opciones")
	await _esperar(35)
	await _capturar("opciones.png")
	# E1M1 desde el flujo real; congelar enseguida (PAUSA sin
	# panel) para capturar el spawn tal cual, sin que el tiempo
	# de render por software deje acercarse a los enemigos.
	main.call("_iniciar_episodio", "vigia", 1)
	main.set("_estado", 2)  # Estado.PAUSA
	main.get("_render").visible = true
	main.get("_combate").visible = true
	main.get("_hud").mostrar_hud_combate(true)
	await _esperar(20)
	_volcar(main, "e1m1-spawn")
	await _capturar("e1m1.png")
	# Automapa: sin reliquia no debe filtrar dormidos; con la
	# Campana (forzada solo en el arnés) deben verse marcadores.
	var sim: Variant = main.get("_sim")
	print("CAPTURA_QA dormidos sin campana=",
		sim.enemigos_dormidos_automapa().size())
	main.get("_hud").mostrar_automapa(
		sim.mundo.lineas_automapa(), sim.pos_jugador(),
		sim.jugador.yaw, sim.enemigos_dormidos_automapa())
	await _esperar(12)
	await _capturar("automapa_sin_campana.png")
	sim.modificadores["automapa_dormidos"] = true
	print("CAPTURA_QA dormidos con campana=",
		sim.enemigos_dormidos_automapa().size())
	main.get("_hud").mostrar_automapa(
		sim.mundo.lineas_automapa(), sim.pos_jugador(),
		sim.jugador.yaw, sim.enemigos_dormidos_automapa())
	await _esperar(12)
	await _capturar("automapa_con_campana.png")
	main.get("_hud").ocultar_automapa()
	sim.modificadores["automapa_dormidos"] = false
	# Las 6 armas en el mismo encuadre congelado.
	for arma in ["daga", "escopeta", "ballesta", "cetro",
			"incensario", "canon"]:
		sim.armas[arma] = true
		sim.arma_actual = arma
		sim.arma_estado = "reposo"
		await _esperar(10)
		await _capturar("arma_%s.png" % arma)
	# Nivel tardío por el selector de campaña real.
	main.call("_on_nivel_elegido", 4, 0, false, "vigia")
	main.set("_estado", 2)
	main.get("_render").visible = true
	main.get("_combate").visible = true
	main.get("_hud").mostrar_hud_combate(true)
	await _esperar(20)
	_volcar(main, "e4m1-spawn")
	await _capturar("e4m1.png")
	# Pantallas restantes del sistema visual (verificación).
	var hud: Node = main.get("_hud")
	hud.mostrar_pausa(true, "vigia",
		"E4M1 — Dificultad: Vigía\nSin cartas ni reliquias todavía.")
	await _esperar(30)
	await _capturar("pausa.png")
	hud.mostrar_eleccion("Elige una carta",
		"La vigilia te ofrece tres caminos.", [
		{"id": "ojo_vigia", "nombre": "Ojo del Vigía",
			"rareza": "rara",
			"descripcion": "Ves a los enemigos a través del velo.",
			"icono": "res://assets/ui/carta_ojo_vigia.png"},
		{"id": "corazon_brasa", "nombre": "Corazón de brasa",
			"rareza": "epica",
			"descripcion": "Tu vida máxima crece con cada brasa.",
			"icono": "res://assets/ui/icono_vida.png"},
		{"id": "filo_ceniza", "nombre": "Filo de ceniza",
			"rareza": "comun",
			"descripcion": "La daga corta más hondo.",
			"icono": "res://assets/ui/sigilo_brasa.png"},
	], "carta")
	await _esperar(30)
	await _capturar("eleccion.png")
	hud.mostrar_fin("La vigilia continúa",
		"E4M1 completado. Secretos 1/2 · Eliminados 24/24.")
	await _esperar(30)
	await _capturar("fin.png")
	hud.mostrar_ranuras("cargar", [
		{"ranura": "autoguardado", "titulo": "Autoguardado",
			"detalle": "E4M1 · Vigía · 12:40",
			"puede_cargar": true, "puede_borrar": false},
		{"ranura": "ranura_1", "titulo": "Ranura 1",
			"detalle": "Vacía",
			"puede_cargar": false, "puede_borrar": false},
		{"ranura": "ranura_2", "titulo": "Ranura 2",
			"detalle": "Vacía",
			"puede_cargar": false, "puede_borrar": false},
		{"ranura": "ranura_3", "titulo": "Ranura 3",
			"detalle": "Vacía",
			"puede_cargar": false, "puede_borrar": false},
	])
	await _esperar(30)
	await _capturar("ranuras.png")
	hud.mostrar_creditos()
	await _esperar(30)
	await _capturar("creditos.png")
	print("CAPTURA_QA FIN")
	get_tree().quit()
