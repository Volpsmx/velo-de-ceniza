class_name CombatRenderer
extends Node3D
## Presentación del combate Fase 4: enemigos y jefes billboard con
## animación procedural (balanceo, flash de daño, telegrafiado
## visible con pulso/escala, muerte con aplastado y desvanecido),
## cuervo elevado con aleteo si el enemigo expone z, recogidas
## flotantes, proyectiles luminosos e impactos/explosiones sobrios
## en clave dark. Solo lee el estado de CombatSim; no toca lógica.
##
## Defensivo ante el contrato en producción paralela: sprite,
## altura y radio salen de e.defn si existen; si no, del catálogo
## (EnemyCatalog/BossCatalog cargado dinámicamente) o de los mapas
## de respaldo por tipo con los 8 enemigos y 4 jefes del contrato.

const RUTA_SPRITE := "res://assets/sprites/%s.png"
const RUTA_UI := "res://assets/ui/%s.png"
const ICONOS_RECOGIDA := {
	"vida": "icono_vida", "armadura_cuero": "icono_armadura",
	"armadura_placas": "icono_armadura",
	"municion_cartuchos": "icono_municion",
	"municion_virotes": "icono_municion",
	"municion_cristales": "icono_municion",
	"municion_aceite": "icono_municion",
	"municion_nucleos": "icono_municion",
	"sigilo_brasa": "sigilo_brasa", "sigilo_velo": "sigilo_velo",
	"sigilo_ceniza": "sigilo_ceniza",
}
const COLORES_PROYECTIL := {
	"cetro": Color(0.75, 0.45, 1.0), "canon": Color(1.0, 0.55, 0.2),
	"acolito": Color(0.55, 0.9, 0.6), "arana": Color(0.45, 0.95, 0.35),
	"veneno": Color(0.45, 0.95, 0.35),
	"cantor": Color(0.65, 0.45, 1.0), "cuervo": Color(0.5, 0.5, 0.7),
	"verdugo": Color(1.0, 0.35, 0.2), "jefe": Color(1.0, 0.4, 0.15),
	"portero": Color(1.0, 0.55, 0.25),
	"madre_aranas": Color(0.5, 1.0, 0.4),
	"cantor_mayor": Color(0.75, 0.5, 1.0),
	"vharok_heraldo": Color(1.0, 0.3, 0.35),
}
# Respaldo por tipo (docs/01 §5-6): sprite en assets/sprites,
# altura/radio orientativos si el catálogo aún no los expone.
const RESPALDO_TIPO := {
	"acolito": {"sprite": "enemigo_acolito_ceniza",
		"altura": 1.8, "radio": 0.35},
	"brumol": {"sprite": "enemigo_brumol_corrupto",
		"altura": 1.5, "radio": 0.45},
	"sombraulla": {"sprite": "enemigo_sombraulla",
		"altura": 1.2, "radio": 0.4},
	"arana": {"sprite": "enemigo_arana_velo",
		"altura": 1.0, "radio": 0.45},
	"centinela": {"sprite": "enemigo_centinela_piedra",
		"altura": 2.6, "radio": 0.6},
	"cantor": {"sprite": "enemigo_cantor_velo",
		"altura": 1.9, "radio": 0.35},
	"cuervo": {"sprite": "enemigo_cuervo_guerra",
		"altura": 0.8, "radio": 0.3},
	"verdugo": {"sprite": "enemigo_verdugo",
		"altura": 2.1, "radio": 0.5},
	"portero": {"sprite": "jefe_portero_vigilia",
		"altura": 3.4, "radio": 0.9},
	"madre_aranas": {"sprite": "jefe_madre_aranas",
		"altura": 2.8, "radio": 1.0},
	"cantor_mayor": {"sprite": "jefe_cantor_mayor",
		"altura": 3.0, "radio": 0.7},
	"vharok_heraldo": {"sprite": "jefe_vharok_heraldo",
		"altura": 3.2, "radio": 0.8},
}
const JEFES: Array[String] = [
	"portero", "madre_aranas", "cantor_mayor", "vharok_heraldo"]
const RUTAS_CATALOGO_JEFES: Array[String] = [
	"res://src/bosses/boss_catalog.gd",
]
const ESTADOS_TELEGRAFIADO: Array[String] = [
	"ataque", "preparacion", "preparando", "telegrafiado",
	"cargando", "embestida", "picado",
]

var _nodos_enemigo: Dictionary = {}
var _nodos_recogida: Dictionary = {}
var _nodos_destructible: Dictionary = {}
var _nodos_proyectil: Dictionary = {}
var _efectos: Array = []
var _tiempo: float = 0.0
var _texturas: Dictionary = {}
var _jefes_catalogo: Dictionary = {}
var _jefes_buscados: bool = false


func _textura(ruta: String) -> Texture2D:
	if not _texturas.has(ruta):
		_texturas[ruta] = load(ruta) if ResourceLoader.exists(ruta) \
			else null
	return _texturas[ruta]


func _billboard(textura: Texture2D, altura_m: float) -> Sprite3D:
	var sprite := Sprite3D.new()
	sprite.texture = textura
	sprite.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	sprite.alpha_cut = Sprite3D.ALPHA_CUT_DISCARD
	sprite.alpha_scissor_threshold = 0.32
	sprite.pixel_size = altura_m / 900.0
	# Sin mipmaps: con ellos el alfa medio caía bajo el umbral
	# de recorte y el enemigo se deshacía en puntos (halo del
	# menú y enemigos fantasma a distancia, Fase 6).
	sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR
	return sprite


## Definición visual del enemigo: defn de la lógica primero, luego
## catálogos, luego respaldo por tipo. Nunca devuelve vacío.
func _defn_visual(enemigo: Variant) -> Dictionary:
	var tipo_crudo := String(enemigo.get("tipo")
		if enemigo.get("tipo") != null else "")
	# La cosa del nivel es jefe_portero; el tipo puede venir con o
	# sin prefijo según la lógica. Se normaliza para catálogo/sprite.
	var tipo := tipo_crudo.trim_prefix("enemigo_").trim_prefix("jefe_")
	var visual: Dictionary = (RESPALDO_TIPO.get(tipo, {}) as Dictionary) \
		.duplicate()
	var de_catalogo: Dictionary = EnemyCatalog.ENEMIGOS.get(tipo, {})
	if de_catalogo.is_empty():
		de_catalogo = _jefe_de_catalogo(tipo)
	for clave in de_catalogo:
		visual[clave] = de_catalogo[clave]
	var defn: Variant = enemigo.get("defn")
	if defn is Dictionary:
		for clave in defn:
			visual[clave] = defn[clave]
	if not visual.has("sprite"):
		visual["sprite"] = "enemigo_" + tipo
	if not visual.has("altura"):
		visual["altura"] = 3.2 if tipo in JEFES else 1.8
	if not visual.has("radio"):
		visual["radio"] = 0.8 if tipo in JEFES else 0.4
	visual["tipo"] = tipo
	visual["es_jefe"] = tipo in JEFES \
		or tipo_crudo.begins_with("jefe_") \
		or enemigo.get("es_jefe") == true
	return visual


func _jefe_de_catalogo(tipo: String) -> Dictionary:
	if not _jefes_buscados:
		_jefes_buscados = true
		for ruta in RUTAS_CATALOGO_JEFES:
			if ResourceLoader.exists(ruta):
				var script: GDScript = load(ruta)
				if script != null:
					var constantes: Dictionary = \
						script.get_script_constant_map()
					var jefes: Variant = constantes.get("JEFES", null)
					if jefes is Dictionary:
						_jefes_catalogo = jefes
					elif jefes is Array:
						for entrada in jefes:
							if entrada is Dictionary \
									and entrada.has("id"):
								_jefes_catalogo[String(entrada["id"])] \
									= entrada
				break
	var entrada: Variant = _jefes_catalogo.get(tipo, {})
	return entrada if entrada is Dictionary else {}


func sincronizar(sim: CombatSim, delta: float) -> void:
	_tiempo += delta
	for e in sim.enemigos:
		var visual := _defn_visual(e)
		var altura := float(visual["altura"])
		var radio := float(visual["radio"])
		var clave_enemigo: Variant = e.get("id")
		if clave_enemigo == null:
			clave_enemigo = e.get_instance_id()
		if not _nodos_enemigo.has(clave_enemigo):
			var nodo_nuevo := _billboard(
				_textura(RUTA_SPRITE % String(visual["sprite"])),
				altura * 1.12)
			add_child(nodo_nuevo)
			_nodos_enemigo[clave_enemigo] = nodo_nuevo
		var nodo: Sprite3D = _nodos_enemigo[clave_enemigo]
		var estado := String(e.get("estado")
			if e.get("estado") != null else "")
		var tipo: String = visual["tipo"]
		var es_jefe: bool = visual["es_jefe"]
		# Ancho según radio: tanques y jefes se leen más anchos.
		var ancho := clampf(radio * 2.4 / maxf(altura, 0.1), 0.7, 1.7)
		var balanceo := 0.0
		if estado in ["persecucion", "persiguiendo", "caza"]:
			balanceo = absf(sin(_tiempo * 9.0
				+ float(clave_enemigo))) * 0.06
		var z: float = float(e.get("z")) if e.get("z") != null else 0.0
		if tipo == "cuervo" and estado != "muerto":
			# Elevado: z de la lógica + flotación y aleteo visibles.
			balanceo += sin(_tiempo * 7.0
				+ float(clave_enemigo)) * 0.16
			ancho *= 1.0 + 0.18 * sin(_tiempo * 16.0
				+ float(clave_enemigo))
		nodo.position = Vector3(float(e.get("x")), z + altura * 0.56
			+ balanceo, -float(e.get("y")))
		var luz := 1.0
		var sector: int = int(e.get("sector")) \
			if e.get("sector") != null else -1
		if sector >= 0 and sector < sim.mundo.nivel["sectores"].size():
			luz = 0.78 + 0.42 * float(
				sim.mundo.nivel["sectores"][sector]["luz"]) / 255.0
		var flash: int = int(e.get("flash_dano")) \
			if e.get("flash_dano") != null else 0
		var telegrafiando: bool = estado in ESTADOS_TELEGRAFIADO \
			or e.get("telegrafiando") == true \
			or e.get("preparando_ataque") == true
		if estado == "muerto":
			var muerto_tick: int = int(e.get("muerto_tick")) \
				if e.get("muerto_tick") != null else sim.tick_count
			var t := clampf(float(sim.tick_count - muerto_tick)
				/ (90.0 if es_jefe else 60.0), 0.0, 1.0)
			nodo.scale = Vector3(ancho * (1.0 + t * 0.3),
				1.0 - t * 0.75, 1.0)
			nodo.modulate = Color(luz, luz * 0.7, luz * 0.7, 1.0 - t)
			nodo.visible = t < 1.0
		elif flash > 0:
			nodo.visible = true
			nodo.scale = Vector3(ancho, 1.0, 1.0)
			nodo.modulate = Color(2.2, 0.7, 0.6)
		elif telegrafiando:
			# Telegrafiado claro: crece, pulsa y se tiñe de brasa;
			# en jefes el pulso es mayor (golpe de área, §6).
			nodo.visible = true
			var amplitud := 0.13 if es_jefe else 0.08
			var pulso := 1.0 + amplitud \
				+ amplitud * sin(_tiempo * 26.0)
			nodo.scale = Vector3(ancho * pulso, pulso, 1.0)
			nodo.modulate = Color(luz * 1.6, luz * 0.95, luz * 0.65)
		elif estado == "dormido":
			nodo.visible = true
			nodo.scale = Vector3(ancho, 1.0, 1.0)
			nodo.modulate = Color(luz * 0.62, luz * 0.62, luz * 0.7)
		else:
			nodo.visible = true
			nodo.scale = Vector3(ancho, 1.0, 1.0)
			nodo.modulate = Color(luz, luz, luz)
	_sincronizar_destructibles(sim)
	_sincronizar_recogidas(sim)
	_sincronizar_proyectiles(sim)
	_actualizar_efectos(delta)


func _sincronizar_recogidas(sim: CombatSim) -> void:
	for r in sim.recogidas:
		var clave: int = r.get_instance_id()
		if not _nodos_recogida.has(clave):
			var textura: Texture2D
			var tipo_r := String(r.get("tipo")
				if r.get("tipo") != null else "")
			if tipo_r.begins_with("arma_"):
				var arma_id := tipo_r.trim_prefix("arma_")
				var defn_arma: Dictionary = \
					WeaponCatalog.ARMAS.get(arma_id, {})
				textura = _textura(RUTA_SPRITE
					% String(defn_arma.get("sprite", "")))
			elif tipo_r.begins_with("carta_") \
					or tipo_r.begins_with("reliquia_"):
				textura = _textura(RUTA_UI % tipo_r)
				if textura == null:
					textura = _textura(RUTA_UI % "marco_hud")
			else:
				textura = _textura(RUTA_UI
					% ICONOS_RECOGIDA.get(tipo_r, "icono_municion"))
			var nodo := _billboard(textura, 0.55)
			add_child(nodo)
			_nodos_recogida[clave] = nodo
		var nodo_r: Sprite3D = _nodos_recogida[clave]
		nodo_r.visible = not bool(r.get("recogida"))
		if nodo_r.visible:
			var x := float(r.get("x"))
			var y := float(r.get("y"))
			var sector := sim.mundo.sector_en(Vector2(x, y))
			var suelo := sim.mundo.suelo_en(sector) if sector >= 0 else 0.0
			nodo_r.position = Vector3(x, suelo + 0.55
				+ sin(_tiempo * 2.4 + x) * 0.08, -y)


func _color_proyectil(tipo: String) -> Color:
	if COLORES_PROYECTIL.has(tipo):
		return COLORES_PROYECTIL[tipo]
	for clave in COLORES_PROYECTIL:
		if tipo.contains(clave):
			return COLORES_PROYECTIL[clave]
	return Color(1.0, 0.8, 0.5)


func _sincronizar_proyectiles(sim: CombatSim) -> void:
	var vistos: Dictionary = {}
	for p in sim.proyectiles:
		var clave_p: int = p.get_instance_id()
		vistos[clave_p] = true
		if not _nodos_proyectil.has(clave_p):
			var nodo_p := MeshInstance3D.new()
			var esfera := SphereMesh.new()
			var radio_area: float = float(p.get("radio_area")) \
				if p.get("radio_area") != null else 0.0
			esfera.radius = 0.16 if radio_area > 0.0 else 0.11
			esfera.height = esfera.radius * 2.0
			nodo_p.mesh = esfera
			var mat := StandardMaterial3D.new()
			var color := _color_proyectil(String(p.get("tipo")
				if p.get("tipo") != null else ""))
			mat.albedo_color = color
			mat.emission_enabled = true
			mat.emission = color
			mat.emission_energy_multiplier = 2.4
			nodo_p.material_override = mat
			if radio_area > 0.0:
				var luz_p := OmniLight3D.new()
				luz_p.light_color = color
				luz_p.light_energy = 1.4
				luz_p.omni_range = 6.0
				nodo_p.add_child(luz_p)
			add_child(nodo_p)
			_nodos_proyectil[clave_p] = nodo_p
		_nodos_proyectil[clave_p].position = Vector3(
			float(p.get("x")),
			float(p.get("z")) if p.get("z") != null else 1.2,
			-float(p.get("y")))
	for clave_p in _nodos_proyectil.keys():
		if not vistos.has(clave_p):
			_nodos_proyectil[clave_p].queue_free()
			_nodos_proyectil.erase(clave_p)


## Efectos desde eventos de la lógica (impactos, explosiones, área
## y eventos Fase 4: jefe, veneno, secreto cercano, resurrección).
func procesar_eventos(eventos: Array) -> void:
	for e in eventos:
		match String(e.get("tipo", "")):
			"impacto_pared", "impacto_enemigo":
				var pos := _pos_evento(e)
				if pos != Vector3.INF:
					_efecto_esfera(pos, 0.14,
						Color(1.0, 0.75, 0.45, 0.9), 0.18)
			"explosion":
				var pos_e := _pos_evento(e)
				if pos_e != Vector3.INF:
					_efecto_esfera(pos_e,
						float(e.get("radio", 2.0)) * 0.8,
						Color(1.0, 0.55, 0.25, 0.55), 0.35, true)
			"golpe_area":
				var pos_a := _pos_evento(e, 0.35)
				if pos_a != Vector3.INF:
					_efecto_esfera(pos_a,
						float(e.get("radio", 2.0)),
						Color(0.75, 0.65, 0.55, 0.4), 0.3)
			"jefe_aparece":
				var pos_j := _pos_evento(e, 1.6)
				if pos_j != Vector3.INF:
					_efecto_esfera(pos_j, 2.2,
						Color(0.85, 0.35, 0.15, 0.5), 0.8, true)
			"jefe_fase":
				var pos_f := _pos_evento(e, 1.6)
				if pos_f != Vector3.INF:
					_efecto_esfera(pos_f, 2.6,
						Color(1.0, 0.45, 0.15, 0.6), 0.9, true)
			"jefe_muere":
				var pos_m := _pos_evento(e, 1.4)
				if pos_m != Vector3.INF:
					_efecto_esfera(pos_m, 3.2,
						Color(1.0, 0.6, 0.25, 0.65), 1.2, true)
			"cantor_resucita":
				var pos_c := _pos_evento(e, 1.0)
				if pos_c != Vector3.INF:
					_efecto_esfera(pos_c, 1.1,
						Color(0.55, 0.9, 0.55, 0.55), 0.8, true)
			"jugador_envenenado":
				var pos_v := _pos_evento(e, 1.2)
				if pos_v != Vector3.INF:
					_efecto_esfera(pos_v, 0.7,
						Color(0.4, 0.95, 0.35, 0.5), 0.6)
			"secreto_cercano":
				var pos_s := _pos_evento(e, 1.2)
				if pos_s != Vector3.INF:
					_efecto_esfera(pos_s, 0.35,
						Color(0.95, 0.8, 0.35, 0.7), 0.5)


## Posición 3D del evento si trae pos (Vector2) y z opcional.
func _pos_evento(e: Dictionary, z_defecto: float = 1.2) -> Vector3:
	var pos: Variant = e.get("pos", null)
	if pos is Vector2:
		return Vector3(pos.x, float(e.get("z", z_defecto)), -pos.y)
	if pos is Vector3:
		return pos
	return Vector3.INF


func _efecto_esfera(pos: Vector3, radio: float, color: Color,
		duracion: float, con_luz: bool = false) -> void:
	var nodo := MeshInstance3D.new()
	var esfera := SphereMesh.new()
	esfera.radius = radio
	esfera.height = radio * 2.0
	nodo.mesh = esfera
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.emission_enabled = true
	mat.emission = Color(color.r, color.g, color.b)
	mat.emission_energy_multiplier = 1.6
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	nodo.material_override = mat
	nodo.position = pos
	if con_luz:
		var luz := OmniLight3D.new()
		luz.light_color = Color(color.r, color.g, color.b)
		luz.light_energy = 2.2
		luz.omni_range = radio * 3.0
		nodo.add_child(luz)
	add_child(nodo)
	_efectos.append({"nodo": nodo, "t": 0.0, "duracion": duracion,
		"radio": radio, "color": color})


func _actualizar_efectos(delta: float) -> void:
	var vivos: Array = []
	for fx in _efectos:
		fx["t"] += delta
		var fraccion: float = fx["t"] / fx["duracion"]
		if fraccion >= 1.0:
			fx["nodo"].queue_free()
			continue
		var escala := 0.4 + fraccion * 1.1
		fx["nodo"].scale = Vector3(escala, escala, escala)
		var mat: StandardMaterial3D = fx["nodo"].material_override
		var color: Color = fx["color"]
		mat.albedo_color = Color(color.r, color.g, color.b,
			color.a * (1.0 - fraccion))
		vivos.append(fx)
	_efectos = vivos


## Destructibles de jefe (Fase 5): huevos de la Madre y cristales
## del escudo del Cantor Mayor como billboards con textura
## procedural generada en código (sin arte nuevo que fingir):
## huevo pálido con venas verdes que pulsa al acercarse la
## eclosión; cristal morado facetado que gira y brilla.
func _textura_destructible(tipo: String) -> Texture2D:
	var clave := "destructible_" + tipo
	if _texturas.has(clave):
		return _texturas[clave]
	var tam := 256
	var imagen := Image.create(tam, tam, false, Image.FORMAT_RGBA8)
	for y in tam:
		for x in tam:
			var u := (float(x) / tam - 0.5) * 2.0
			var v := (float(y) / tam - 0.5) * 2.0
			var color := Color(0, 0, 0, 0)
			if tipo == "huevo":
				# Óvalo más ancho abajo, sombreado radial.
				var ancho := 0.62 - 0.18 * v
				var d := (u / ancho) * (u / ancho) + v * v
				if d < 1.0:
					var luz := clampf(1.15 - d * 0.75
						- u * 0.25 - v * 0.15, 0.25, 1.2)
					var vena := 0.5 + 0.5 * sin(u * 22.0
						+ sin(v * 9.0) * 3.0)
					color = Color(0.72 * luz, 0.78 * luz,
						0.55 * luz, 1.0)
					if vena > 0.92:
						color = Color(0.35 * luz, 0.62 * luz,
							0.30 * luz, 1.0)
			else:
				# Cristal: rombo vertical facetado morado.
				var ancho_c := 0.55 * (1.0 - absf(v))
				if absf(u) < ancho_c:
					var faceta := 0.75 + 0.45 * signf(u) \
						+ 0.25 * (1.0 - absf(v))
					var brillo := clampf(1.2 - absf(u) * 1.6,
						0.4, 1.3)
					color = Color(0.48 * faceta * brillo,
						0.26 * faceta * brillo,
						0.85 * faceta * brillo, 1.0)
			imagen.set_pixel(x, y, color)
	var textura := ImageTexture.create_from_image(imagen)
	_texturas[clave] = textura
	return textura


func _sincronizar_destructibles(sim: CombatSim) -> void:
	var vivos: Dictionary = {}
	for d in sim.destructibles:
		if not d.vivo():
			continue
		vivos[d.id] = true
		if not _nodos_destructible.has(d.id):
			var nodo_nuevo := _billboard(
				_textura_destructible(d.tipo), d.altura * 1.05)
			add_child(nodo_nuevo)
			_nodos_destructible[d.id] = nodo_nuevo
		var nodo: Sprite3D = _nodos_destructible[d.id]
		var pulso := 1.0
		if d.tipo == "huevo" and d.temporizador < 120:
			# Eclosión cercana: pulsa cada vez más rápido.
			pulso = 1.0 + 0.10 * sin(_tiempo * 18.0)
		elif d.tipo != "huevo":
			pulso = 1.0 + 0.05 * sin(_tiempo * 4.0
				+ float(d.id))
		nodo.position = Vector3(d.x, d.z + d.altura * 0.52,
			-d.y)
		nodo.scale = Vector3(pulso, pulso, 1.0)
		if d.flash_dano > 0:
			nodo.modulate = Color(2.2, 0.8, 0.7)
		else:
			var fraccion := clampf(d.vida / maxf(d.vida_max, 1.0),
				0.35, 1.0)
			nodo.modulate = Color(fraccion, fraccion, fraccion)
		nodo.visible = true
	for clave in _nodos_destructible.keys():
		if not vivos.has(clave):
			(_nodos_destructible[clave] as Node).queue_free()
			_nodos_destructible.erase(clave)
