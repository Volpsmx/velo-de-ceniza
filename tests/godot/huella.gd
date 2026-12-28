extends SceneTree
## Huella determinista de CombatSim: corre todos los niveles con una
## entrada fija y resume el estado en un SHA-256 por nivel. Sirve para
## comprobar que un cambio de código NO alteró el comportamiento.
## Uso: godot --headless --path . --script res://tests/godot/huella.gd

const TICKS := 1500


func _init() -> void:
	var rutas: Array = []
	for archivo in DirAccess.get_files_at("res://assets/levels"):
		if archivo.ends_with(".json"):
			rutas.append("res://assets/levels/" + archivo)
	rutas.sort()
	var total := ""
	for ruta in rutas:
		for dificultad in ["vigia", "corona"]:
			var h := _correr(ruta, dificultad)
			total += h
			print("%s %s %s" % [ruta.get_file(), dificultad, h.left(16)])
	print("TOTAL ", total.sha256_text())
	quit()


func _correr(ruta: String, dificultad: String) -> String:
	var compilado: Dictionary = LevelCompiler.compilar(
		LevelLoader.cargar_archivo(ruta)["nivel"])["compilado"]
	var sim := CombatSim.new(compilado, 1234, dificultad)
	for arma in sim.armas:
		sim.armas[arma] = true
	for tipo in sim.municion:
		sim.municion[tipo] = 200
	var acumulado := ""
	var armas: Array = WeaponCatalog.ORDEN
	for t in TICKS:
		# vida alta para que la IA tenga tiempo de usar todo
		if t % 60 == 0:
			sim.vida = 100.0
		if t % 200 == 5:
			sim.hacer_ruido(sim.pos_jugador(), 500.0)
		var yaw := float(t) * 0.031
		# apuntar al enemigo vivo más cercano la mitad del tiempo
		if (t / 150) % 2 == 0:
			var mejor := INF
			for e in sim.enemigos_vivos():
				var d: float = sim.pos_jugador().distance_to(
					Vector2(e.x, e.y))
				if d < mejor:
					mejor = d
					yaw = atan2(e.y - sim.jugador.y, e.x - sim.jugador.x)
		# golpes periódicos a jefes: fuerza sus fases
		if t % 90 == 45:
			for e in sim.enemigos_vivos():
				if e.es_jefe:
					sim.danar_enemigo(e, e.defn["vida"] * 0.07, "daga")
		var entrada := {"yaw": yaw, "pitch": 0.0,
			"adelante": 1.0 if (t / 90) % 3 == 0 else 0.0,
			"lateral": 1.0 if (t / 130) % 4 == 1 else 0.0,
			"disparar": t % 7 < 4, "usar": t % 45 == 0,
			"saltar": t % 211 == 0, "recargar": t % 307 == 0}
		if t % 180 == 90:
			entrada["cambiar_a"] = armas[(t / 180) % armas.size()]
		var eventos: Array = sim.tick(entrada)
		acumulado = (acumulado + var_to_str(eventos)).sha256_text()
		if t % 250 == 249:
			var foto := JSON.stringify(sim.estado_guardable(), "", true, true)
			acumulado = (acumulado + foto).sha256_text()
		# guardar/restaurar en mitad del nivel
		if t == 700:
			var datos: Dictionary = JSON.parse_string(
				JSON.stringify(sim.estado_guardable(), "", true, true))
			sim = CombatSim.new(compilado, 1234, dificultad)
			sim.restaurar_estado(datos)
	return acumulado
