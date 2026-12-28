class_name SaveManager
extends Node
## Gestor de guardado (diseño §12, Fase 5): 3 ranuras manuales +
## autoguardado en user://saves/, escritura atómica .tmp con rotación
## .bak y recuperación de respaldo anunciable, perfil de campaña
## separado (user://saves/perfil.json) y ajustes en
## user://settings.cfg vía ConfigFile. Listo para instanciar desde
## main: var gestor := SaveManager.new(); add_child(gestor).
## La integración en menús y cuándo autoguardar (al entrar en nivel,
## tras jefe, cada 120 s) es del coordinador.
##
## El códec (formato/checksum/migración) vive en save_codec.gd; aquí
## van los archivos, el esquema de perfil y el de ajustes, con la
## lógica pura en funciones static probables sin nodo. Espejo:
## tests/reference/velo_guardado.py (GestorGuardado + funciones de
## perfil/ajustes), misma semántica y motivos.

signal guardado_completado(ranura: String)
signal carga_completada(ranura: String, desde_respaldo: bool)
signal operacion_fallida(ranura: String, motivo: String)
signal perfil_actualizado(perfil: Dictionary)
signal corona_desbloqueada
signal ajustes_actualizados(ajustes: Dictionary)

const FORMATO_PERFIL: String = "velo-de-ceniza-perfil"
const PERFIL_VERSION: int = 1
const RANURAS_MANUALES: Array[String] = [
	"ranura_1", "ranura_2", "ranura_3",
]
const RANURA_AUTOGUARDADO: String = "autoguardado"
const RANURAS: Array[String] = [
	"ranura_1", "ranura_2", "ranura_3", "autoguardado",
]

# Reliquias espejadas de progression_catalog.gd (duplicadas para no
# depender de progression; la suite Python comprueba la coincidencia).
const RELIQUIAS_CAMPANA: Array[String] = [
	"corazon_piedra", "filo_ceniza", "campana_vigia",
	"frasco_antiveneno", "escudo_umbral", "moneda_cuervo",
	"manto_ceniza", "ojo_explorador",
]
const ESTADISTICAS_ENTERAS: Array[String] = [
	"enemigos_eliminados", "muertes", "disparos", "impactos",
	"partidas_iniciadas", "niveles_superados",
]

# Ajustes: clave -> [sección ConfigFile, default, mínimo, máximo].
const AJUSTES_NUMERICOS: Dictionary = {
	"volumen_musica": ["audio", 0.8, 0.0, 1.0],
	"volumen_efectos": ["audio", 1.0, 0.0, 1.0],
	"volumen_ambiente": ["audio", 0.8, 0.0, 1.0],
	"volumen_interfaz": ["audio", 0.7, 0.0, 1.0],
	"sensibilidad_raton": ["controles", 1.0, 0.1, 3.0],
	"sacudida_camara": ["accesibilidad", 1.0, 0.0, 1.0],
	"escala_ui": ["interfaz", 1.0, 0.75, 1.5],
}
# clave -> [sección ConfigFile, default].
const AJUSTES_BOOLEANOS: Dictionary = {
	"silencio_general": ["audio", false],
	"invertir_y": ["controles", false],
	"bobbing": ["accesibilidad", true],
}
const CALIDADES: Array[String] = ["baja", "media", "alta", "ultra"]
const CALIDAD_DEFECTO: String = "alta"

## Directorio de ranuras y perfil; configurable (pruebas, perfiles
## de usuario del sistema). Por defecto user://saves/.
var directorio_base: String = "user://saves"
## Ruta del ConfigFile de ajustes.
var ruta_ajustes: String = "user://settings.cfg"
## Perfil en memoria; se rellena con cargar_perfil() o al registrar.
var perfil_actual: Dictionary = {}


# ---------------------------------------------------------------- perfil
# Esquema de datos del perfil (normalizar_perfil lo garantiza):
# {"episodios_desbloqueados": [1..4], "niveles_desbloqueados":
#  ["e1m1", ...], "niveles_completados": [...],
#  "secretos_encontrados": ["e1secreto", ...],
#  "reliquias_campana": [ids de RELIQUIAS_CAMPANA],
#  "campana_completada_en": [dificultades],
#  "corona_desbloqueada": bool (solo si consta Verdugo, §9),
#  "ultima_dificultad": id,
#  "estadisticas": {"tiempo_total_seg": float, enteras >= 0}}

static func _id_nivel(episodio: int, nivel: int) -> String:
	return "e%dm%d" % [episodio, nivel]


static func _lista_ids_validos(valor: Variant,
		validos: Array) -> Array:
	var salida: Array = []
	if typeof(valor) == TYPE_ARRAY:
		for id in validos:
			if valor.has(id):
				salida.append(id)
	return salida


static func perfil_inicial() -> Dictionary:
	var estadisticas: Dictionary = {"tiempo_total_seg": 0.0}
	for clave in ESTADISTICAS_ENTERAS:
		estadisticas[clave] = 0
	return {
		"episodios_desbloqueados": [1],
		"niveles_desbloqueados": ["e1m1"],
		"niveles_completados": [],
		"secretos_encontrados": [],
		"reliquias_campana": [],
		"campana_completada_en": [],
		"corona_desbloqueada": false,
		"ultima_dificultad": SaveCodec.DIFICULTAD_DEFECTO,
		"estadisticas": estadisticas,
	}


## Perfil saneado con la forma exacta del esquema. Corona solo puede
## estar desbloqueada si la campaña consta completada en Verdugo
## (invariante del diseño §9); un perfil manipulado que la afirme sin
## Verdugo se corrige a false.
static func normalizar_perfil(datos: Variant) -> Dictionary:
	var d: Dictionary = datos if typeof(datos) == TYPE_DICTIONARY else {}
	var episodios: Array = []
	if typeof(d.get("episodios_desbloqueados")) == TYPE_ARRAY:
		for e in d["episodios_desbloqueados"]:
			if (typeof(e) == TYPE_INT or typeof(e) == TYPE_FLOAT) \
					and float(e) == floorf(float(e)) \
					and int(e) >= 1 and int(e) <= SaveCodec.EPISODIOS \
					and not episodios.has(int(e)):
				episodios.append(int(e))
	if not episodios.has(1):
		episodios.append(1)
	episodios.sort()
	var ids_nivel: Array = []
	for e in range(1, SaveCodec.EPISODIOS + 1):
		for n in range(1, SaveCodec.NIVELES_POR_EPISODIO + 1):
			ids_nivel.append(_id_nivel(e, n))
	var niveles: Array = _lista_ids_validos(
		d.get("niveles_desbloqueados"), ids_nivel)
	if not niveles.has("e1m1"):
		niveles.insert(0, "e1m1")
	var ids_secreto: Array = []
	for e in range(1, SaveCodec.EPISODIOS + 1):
		ids_secreto.append("e%dsecreto" % e)
	var campana: Array = _lista_ids_validos(
		d.get("campana_completada_en"), SaveCodec.DIFICULTADES)
	var ultima: Variant = d.get("ultima_dificultad", "")
	var estadisticas_in: Dictionary = d.get("estadisticas") \
		if typeof(d.get("estadisticas")) == TYPE_DICTIONARY else {}
	var estadisticas: Dictionary = {
		"tiempo_total_seg": SaveCodec._float_en_rango(
			estadisticas_in.get("tiempo_total_seg"), 0.0, 1e12, 0.0),
	}
	for clave in ESTADISTICAS_ENTERAS:
		estadisticas[clave] = SaveCodec._entero_en_rango(
			estadisticas_in.get(clave), 0, 2147483647, 0)
	return {
		"episodios_desbloqueados": episodios,
		"niveles_desbloqueados": niveles,
		"niveles_completados": _lista_ids_validos(
			d.get("niveles_completados"), ids_nivel),
		"secretos_encontrados": _lista_ids_validos(
			d.get("secretos_encontrados"), ids_secreto),
		"reliquias_campana": _lista_ids_validos(
			d.get("reliquias_campana"), RELIQUIAS_CAMPANA),
		"campana_completada_en": campana,
		"corona_desbloqueada": d.get("corona_desbloqueada", false) == true \
			and campana.has("verdugo"),
		"ultima_dificultad": ultima \
			if SaveCodec.DIFICULTADES.has(ultima) \
			else SaveCodec.DIFICULTAD_DEFECTO,
		"estadisticas": estadisticas,
	}


## Corona solo si está desbloqueada; dificultad desconocida -> false.
static func dificultad_disponible(perfil: Variant,
		dificultad: String) -> bool:
	if not SaveCodec.DIFICULTADES.has(dificultad):
		return false
	if dificultad == "corona":
		return normalizar_perfil(perfil)["corona_desbloqueada"]
	return true


## Marca la campaña completada en esa dificultad. Solo completar en
## Verdugo desbloquea Corona (diseño §9). Devuelve perfil nuevo.
static func registrar_fin_campana(perfil: Variant,
		dificultad: String) -> Dictionary:
	var salida: Dictionary = normalizar_perfil(perfil)
	if not SaveCodec.DIFICULTADES.has(dificultad):
		return salida
	if not salida["campana_completada_en"].has(dificultad):
		salida["campana_completada_en"].append(dificultad)
	if dificultad == "verdugo":
		salida["corona_desbloqueada"] = true
	return normalizar_perfil(salida)


## Completa un nivel: lo marca, desbloquea el siguiente (o el primer
## nivel del episodio siguiente tras el jefe) y, si es e4m5, registra
## el fin de campaña en esa dificultad. Episodio/nivel fuera de rango
## -> perfil normalizado sin cambios. Devuelve perfil nuevo.
static func registrar_nivel_completado(perfil: Variant, episodio: int,
		nivel: int,
		dificultad: String = SaveCodec.DIFICULTAD_DEFECTO) -> Dictionary:
	var salida: Dictionary = normalizar_perfil(perfil)
	if episodio < 1 or episodio > SaveCodec.EPISODIOS \
			or nivel < 1 or nivel > SaveCodec.NIVELES_POR_EPISODIO:
		return salida
	if SaveCodec.DIFICULTADES.has(dificultad):
		salida["ultima_dificultad"] = dificultad
	var actual: String = _id_nivel(episodio, nivel)
	for clave in ["niveles_desbloqueados", "niveles_completados"]:
		if not salida[clave].has(actual):
			salida[clave].append(actual)
	if not salida["episodios_desbloqueados"].has(episodio):
		salida["episodios_desbloqueados"].append(episodio)
	if nivel < SaveCodec.NIVELES_POR_EPISODIO:
		var siguiente: String = _id_nivel(episodio, nivel + 1)
		if not salida["niveles_desbloqueados"].has(siguiente):
			salida["niveles_desbloqueados"].append(siguiente)
	elif episodio < SaveCodec.EPISODIOS:
		if not salida["episodios_desbloqueados"].has(episodio + 1):
			salida["episodios_desbloqueados"].append(episodio + 1)
		var primero: String = _id_nivel(episodio + 1, 1)
		if not salida["niveles_desbloqueados"].has(primero):
			salida["niveles_desbloqueados"].append(primero)
	salida["estadisticas"]["niveles_superados"] += 1
	salida = normalizar_perfil(salida)
	if episodio == SaveCodec.EPISODIOS \
			and nivel == SaveCodec.NIVELES_POR_EPISODIO \
			and SaveCodec.DIFICULTADES.has(dificultad):
		salida = registrar_fin_campana(salida, dificultad)
	return salida


## Nivel secreto de un episodio encontrado (diseño §7: no bloquea ni
## desbloquea progreso de campaña). Devuelve perfil nuevo.
static func registrar_secreto_encontrado(perfil: Variant,
		episodio: int) -> Dictionary:
	var salida: Dictionary = normalizar_perfil(perfil)
	if episodio >= 1 and episodio <= SaveCodec.EPISODIOS:
		var secreto: String = "e%dsecreto" % episodio
		if not salida["secretos_encontrados"].has(secreto):
			salida["secretos_encontrados"].append(secreto)
	return normalizar_perfil(salida)


## Reliquia permanente de campaña obtenida; id desconocido se ignora.
## Devuelve perfil nuevo.
static func registrar_reliquia_campana(perfil: Variant,
		reliquia_id: String) -> Dictionary:
	var salida: Dictionary = normalizar_perfil(perfil)
	if RELIQUIAS_CAMPANA.has(reliquia_id) \
			and not salida["reliquias_campana"].has(reliquia_id):
		salida["reliquias_campana"].append(reliquia_id)
	return normalizar_perfil(salida)


## Suma un delta de estadísticas (claves conocidas; valores
## negativos o no numéricos se ignoran). Devuelve perfil nuevo.
static func registrar_estadisticas(perfil: Variant,
		delta: Dictionary) -> Dictionary:
	var salida: Dictionary = normalizar_perfil(perfil)
	var tiempo: Variant = delta.get("tiempo_total_seg")
	if SaveCodec._es_numero(tiempo) and is_finite(float(tiempo)) \
			and float(tiempo) > 0.0:
		salida["estadisticas"]["tiempo_total_seg"] += float(tiempo)
	for clave in ESTADISTICAS_ENTERAS:
		var valor: Variant = delta.get(clave)
		if SaveCodec._es_numero(valor) and is_finite(float(valor)) \
				and float(valor) > 0.0:
			salida["estadisticas"][clave] += int(valor)
	return normalizar_perfil(salida)


# ---------------------------------------------------------------- ajustes
# Esquema plano (normalizar_ajustes lo garantiza): volúmenes
# musica/efectos/ambiente/interfaz 0..1, silencio_general bool,
# sensibilidad_raton 0.1..3, invertir_y bool, bobbing bool,
# sacudida_camara 0..1 (intensidad), escala_ui 0.75..1.5,
# calidad baja|media|alta|ultra. En el .cfg van por secciones
# audio/controles/accesibilidad/interfaz/rendimiento.

static func ajustes_por_defecto() -> Dictionary:
	var salida: Dictionary = {}
	for clave in AJUSTES_NUMERICOS:
		salida[clave] = AJUSTES_NUMERICOS[clave][1]
	for clave in AJUSTES_BOOLEANOS:
		salida[clave] = AJUSTES_BOOLEANOS[clave][1]
	salida["calidad"] = CALIDAD_DEFECTO
	return salida


## Ajustes saneados: fuera de rango se recorta, tipo incorrecto o
## clave ausente -> default, claves desconocidas fuera.
static func normalizar_ajustes(ajustes: Variant) -> Dictionary:
	var a: Dictionary = ajustes \
		if typeof(ajustes) == TYPE_DICTIONARY else {}
	var salida: Dictionary = {}
	for clave in AJUSTES_NUMERICOS:
		var spec: Array = AJUSTES_NUMERICOS[clave]
		salida[clave] = SaveCodec._float_en_rango(
			a.get(clave), spec[2], spec[3], spec[1])
	for clave in AJUSTES_BOOLEANOS:
		var valor: Variant = a.get(clave)
		salida[clave] = valor if typeof(valor) == TYPE_BOOL \
			else AJUSTES_BOOLEANOS[clave][1]
	var calidad: Variant = a.get("calidad", "")
	salida["calidad"] = calidad if CALIDADES.has(calidad) \
		else CALIDAD_DEFECTO
	return salida


# ---------------------------------------------------------------- archivos

func _ruta_ranura(ranura: String) -> String:
	return directorio_base.path_join(ranura + ".json")


func _ruta_perfil() -> String:
	return directorio_base.path_join("perfil.json")


# {"estado": "ok"|"ausente"|"error", "texto": String}
func _leer(ruta: String) -> Dictionary:
	if not FileAccess.file_exists(ruta):
		return {"estado": "ausente", "texto": ""}
	var archivo: FileAccess = FileAccess.open(ruta, FileAccess.READ)
	if archivo == null:
		return {"estado": "error", "texto": ""}
	var texto: String = archivo.get_as_text()
	archivo.close()
	return {"estado": "ok", "texto": texto}


# Escribe ruta.tmp, rota el principal anterior a .bak y renombra.
# Con rotar_respaldo=false el principal se sustituye sin tocar el
# .bak: guardar sobre un principal corrupto no debe destruir el
# último respaldo bueno. {"ok", "motivo"}: directorio_no_creado,
# error_escritura, error_renombrado.
func _escribir_atomico(ruta: String, texto: String,
		rotar_respaldo: bool = true) -> Dictionary:
	var directorio: String = ruta.get_base_dir()
	if directorio != "" and not DirAccess.dir_exists_absolute(directorio):
		if DirAccess.make_dir_recursive_absolute(directorio) != OK:
			return {"ok": false, "motivo": "directorio_no_creado"}
	var temporal: String = ruta + ".tmp"
	var respaldo: String = ruta + ".bak"
	var archivo: FileAccess = FileAccess.open(temporal, FileAccess.WRITE)
	if archivo == null:
		return {"ok": false, "motivo": "error_escritura"}
	archivo.store_string(texto)
	archivo.flush()
	archivo.close()
	if rotar_respaldo and FileAccess.file_exists(ruta):
		if DirAccess.rename_absolute(ruta, respaldo) != OK:
			DirAccess.remove_absolute(temporal)
			return {"ok": false, "motivo": "error_renombrado"}
	if DirAccess.rename_absolute(temporal, ruta) != OK:
		if rotar_respaldo and not FileAccess.file_exists(ruta) \
				and FileAccess.file_exists(respaldo):
			DirAccess.rename_absolute(respaldo, ruta)
		return {"ok": false, "motivo": "error_renombrado"}
	return {"ok": true, "motivo": ""}


# ---------------------------------------------------------------- ranuras

## Guarda en una ranura ("ranura_1".."ranura_3" o "autoguardado").
## {"ok", "motivo", "ranura", "metadatos"}. Si metadatos no trae
## fecha, se sella con la hora local ISO.
func guardar(ranura: String, payload: Dictionary,
		metadatos: Dictionary = {}) -> Dictionary:
	if not RANURAS.has(ranura):
		operacion_fallida.emit(ranura, "ranura_invalida")
		return {"ok": false, "motivo": "ranura_invalida",
			"ranura": ranura, "metadatos": {}}
	var m: Dictionary = metadatos.duplicate()
	if typeof(m.get("fecha")) != TYPE_STRING or m.get("fecha") == "":
		m["fecha"] = Time.get_datetime_string_from_system()
	var texto: String = SaveCodec.codificar(payload, m)
	if texto == "":
		operacion_fallida.emit(ranura, "payload_invalido")
		return {"ok": false, "motivo": "payload_invalido",
			"ranura": ranura, "metadatos": {}}
	var ruta: String = _ruta_ranura(ranura)
	var anterior: Dictionary = _leer(ruta)
	var rotar: bool = anterior["estado"] == "ok" \
		and SaveCodec.decodificar(anterior["texto"])["ok"]
	var r: Dictionary = _escribir_atomico(ruta, texto, rotar)
	if r["ok"]:
		guardado_completado.emit(ranura)
	else:
		operacion_fallida.emit(ranura, r["motivo"])
	return {"ok": r["ok"], "motivo": r["motivo"], "ranura": ranura,
		"metadatos": SaveCodec.metadatos_normalizados(m)
			if r["ok"] else {}}


func autoguardar(payload: Dictionary,
		metadatos: Dictionary = {}) -> Dictionary:
	return guardar(RANURA_AUTOGUARDADO, payload, metadatos)


## {"ok", "motivo", "ranura", "payload", "metadatos", "save_version",
## "migrado_desde", "origen", "motivo_principal", "motivo_respaldo"}.
## Si el principal falla y el .bak carga, ok=true con
## origen="respaldo" (anunciable a la UI) y motivo_principal con la
## causa. Si ambos fallan, motivo es el del principal.
func cargar(ranura: String) -> Dictionary:
	var base: Dictionary = {"ok": false, "motivo": "", "ranura": ranura,
		"payload": {}, "metadatos": {}, "save_version": 0,
		"migrado_desde": 0, "origen": "", "motivo_principal": "",
		"motivo_respaldo": ""}
	if not RANURAS.has(ranura):
		base["motivo"] = "ranura_invalida"
		operacion_fallida.emit(ranura, "ranura_invalida")
		return base
	var ruta: String = _ruta_ranura(ranura)
	var principal: Dictionary = _leer(ruta)
	if principal["estado"] == "ok":
		var r: Dictionary = SaveCodec.decodificar(principal["texto"])
		if r["ok"]:
			base.merge(r, true)
			base["origen"] = "principal"
			carga_completada.emit(ranura, false)
			return base
		base["motivo_principal"] = r["motivo"]
	else:
		base["motivo_principal"] = "sin_guardado" \
			if principal["estado"] == "ausente" else "error_lectura"
	var respaldo: Dictionary = _leer(ruta + ".bak")
	if respaldo["estado"] == "ok":
		var r: Dictionary = SaveCodec.decodificar(respaldo["texto"])
		if r["ok"]:
			base.merge(r, true)
			base["origen"] = "respaldo"
			carga_completada.emit(ranura, true)
			return base
		base["motivo_respaldo"] = r["motivo"]
	else:
		base["motivo_respaldo"] = "sin_guardado" \
			if respaldo["estado"] == "ausente" else "error_lectura"
	base["motivo"] = base["motivo_principal"]
	operacion_fallida.emit(ranura, base["motivo"])
	return base


## Una entrada por ranura (3 manuales + autoguardado) con metadatos
## sin entregar el payload. estado: "vacia", "ok", "recuperable"
## (principal mal, respaldo bien: metadatos del respaldo) o
## "corrupta". Entrada: {"ranura", "es_autoguardado", "existe",
## "estado", "motivo", "metadatos", "save_version", "tiene_respaldo"}.
func listar_ranuras() -> Array:
	var salida: Array = []
	for ranura in RANURAS:
		var ruta: String = _ruta_ranura(ranura)
		var entrada: Dictionary = {"ranura": ranura,
			"es_autoguardado": ranura == RANURA_AUTOGUARDADO,
			"existe": false, "estado": "vacia", "motivo": "",
			"metadatos": {}, "save_version": 0,
			"tiene_respaldo": FileAccess.file_exists(ruta + ".bak")}
		var principal: Dictionary = _leer(ruta)
		var listo: bool = false
		if principal["estado"] == "ok":
			entrada["existe"] = true
			var r: Dictionary = SaveCodec.metadatos_desde_texto(
				principal["texto"])
			if r["ok"]:
				entrada["estado"] = "ok"
				entrada["metadatos"] = r["metadatos"]
				entrada["save_version"] = r["save_version"]
				listo = true
			else:
				entrada["motivo"] = r["motivo"]
				entrada["estado"] = "corrupta"
		if not listo:
			var respaldo: Dictionary = _leer(ruta + ".bak")
			if respaldo["estado"] == "ok":
				var r: Dictionary = SaveCodec.metadatos_desde_texto(
					respaldo["texto"])
				if r["ok"]:
					entrada["existe"] = true
					entrada["estado"] = "recuperable"
					entrada["metadatos"] = r["metadatos"]
					entrada["save_version"] = r["save_version"]
		salida.append(entrada)
	return salida


## La confirmación es de la UI: sin confirmado=true no borra (motivo
## confirmacion_requerida). Borra principal, .bak y .tmp.
func borrar(ranura: String, confirmado: bool = false) -> Dictionary:
	if not RANURAS.has(ranura):
		return {"ok": false, "motivo": "ranura_invalida",
			"ranura": ranura}
	if not confirmado:
		return {"ok": false, "motivo": "confirmacion_requerida",
			"ranura": ranura}
	var ruta: String = _ruta_ranura(ranura)
	var existia: bool = false
	for sufijo in ["", ".bak", ".tmp"]:
		var objetivo: String = ruta + sufijo
		if FileAccess.file_exists(objetivo):
			existia = true
			if DirAccess.remove_absolute(objetivo) != OK:
				return {"ok": false, "motivo": "error_escritura",
					"ranura": ranura}
	if not existia:
		return {"ok": false, "motivo": "sin_guardado", "ranura": ranura}
	return {"ok": true, "motivo": "", "ranura": ranura}


# ------------------------------------------------------- perfil persistente

func _texto_perfil(perfil: Dictionary) -> String:
	var datos: Dictionary = normalizar_perfil(perfil)
	var empaquetado: Dictionary = SaveCodec.empaquetar_valor(datos)
	var sobre: Dictionary = {"formato": FORMATO_PERFIL,
		"perfil_version": PERFIL_VERSION,
		"checksum": SaveCodec.checksum_canonico(datos),
		"datos": empaquetado["valor"]}
	return SaveCodec.serializar_sobre(sobre)


func _perfil_desde_texto(texto: String) -> Dictionary:
	var sobre: Variant = JSON.parse_string(texto)
	if typeof(sobre) != TYPE_DICTIONARY \
			or sobre.get("formato", "") != FORMATO_PERFIL:
		if sobre == null and texto.strip_edges() != "null":
			return {"ok": false, "motivo": "json_corrupto", "perfil": {}}
		return {"ok": false, "motivo": "formato_desconocido",
			"perfil": {}}
	var version: Variant = sobre.get("perfil_version")
	if not SaveCodec._es_numero(version):
		return {"ok": false, "motivo": "formato_desconocido",
			"perfil": {}}
	if int(version) > PERFIL_VERSION:
		return {"ok": false, "motivo": "version_futura", "perfil": {}}
	if int(version) < 1:
		return {"ok": false, "motivo": "version_no_soportada",
			"perfil": {}}
	if typeof(sobre.get("datos")) != TYPE_DICTIONARY:
		return {"ok": false, "motivo": "payload_ausente", "perfil": {}}
	var checksum: Variant = sobre.get("checksum", "")
	if typeof(checksum) != TYPE_STRING or checksum == "":
		return {"ok": false, "motivo": "checksum_ausente", "perfil": {}}
	var desempaquetado: Dictionary = SaveCodec.desempaquetar_valor(
		sobre["datos"])
	if not desempaquetado["ok"]:
		return {"ok": false, "motivo": "payload_invalido", "perfil": {}}
	if SaveCodec.checksum_canonico(desempaquetado["valor"]) \
			!= checksum.to_lower():
		return {"ok": false, "motivo": "checksum_no_coincide",
			"perfil": {}}
	return {"ok": true, "motivo": "",
		"perfil": normalizar_perfil(desempaquetado["valor"])}


## {"ok", "motivo", "perfil", "origen"}; origen principal / respaldo /
## nuevo (sin archivo: perfil inicial, ok=true). Si principal y
## respaldo están corruptos, ok=false con el perfil inicial para
## poder seguir, sin tocar los archivos.
func cargar_perfil() -> Dictionary:
	var ruta: String = _ruta_perfil()
	var motivo_principal: String = "sin_guardado"
	var principal: Dictionary = _leer(ruta)
	if principal["estado"] == "ok":
		var r: Dictionary = _perfil_desde_texto(principal["texto"])
		if r["ok"]:
			perfil_actual = r["perfil"]
			return {"ok": true, "motivo": "", "perfil": r["perfil"],
				"origen": "principal"}
		motivo_principal = r["motivo"]
	var respaldo: Dictionary = _leer(ruta + ".bak")
	if respaldo["estado"] == "ok":
		var r: Dictionary = _perfil_desde_texto(respaldo["texto"])
		if r["ok"]:
			perfil_actual = r["perfil"]
			return {"ok": true, "motivo": motivo_principal,
				"perfil": r["perfil"], "origen": "respaldo"}
		if principal["estado"] != "ok":
			motivo_principal = r["motivo"]
	if principal["estado"] == "ausente" \
			and respaldo["estado"] == "ausente":
		perfil_actual = perfil_inicial()
		return {"ok": true, "motivo": "", "perfil": perfil_actual,
			"origen": "nuevo"}
	perfil_actual = perfil_inicial()
	return {"ok": false, "motivo": motivo_principal,
		"perfil": perfil_actual, "origen": ""}


func guardar_perfil(perfil: Dictionary) -> Dictionary:
	var datos: Dictionary = normalizar_perfil(perfil)
	var ruta: String = _ruta_perfil()
	var anterior: Dictionary = _leer(ruta)
	var rotar: bool = anterior["estado"] == "ok" \
		and _perfil_desde_texto(anterior["texto"])["ok"]
	var r: Dictionary = _escribir_atomico(ruta, _texto_perfil(datos),
		rotar)
	if r["ok"]:
		perfil_actual = datos
		perfil_actualizado.emit(datos)
	return {"ok": r["ok"], "motivo": r["motivo"], "perfil": datos}


func _perfil_base() -> Dictionary:
	if perfil_actual.is_empty():
		cargar_perfil()
	return perfil_actual


func _aplicar_registro(nuevo_perfil: Dictionary) -> Dictionary:
	var corona_antes: bool = normalizar_perfil(perfil_actual)[
		"corona_desbloqueada"] if not perfil_actual.is_empty() else false
	var r: Dictionary = guardar_perfil(nuevo_perfil)
	r["corona_recien_desbloqueada"] = r["ok"] \
		and r["perfil"]["corona_desbloqueada"] and not corona_antes
	if r["corona_recien_desbloqueada"]:
		corona_desbloqueada.emit()
	return r


## Aplica al perfil en memoria y lo persiste (carga el perfil si aún
## no estaba). {"ok", "motivo", "perfil",
## "corona_recien_desbloqueada"}.
func aplicar_nivel_completado(episodio: int, nivel: int,
		dificultad: String = SaveCodec.DIFICULTAD_DEFECTO) -> Dictionary:
	return _aplicar_registro(registrar_nivel_completado(
		_perfil_base(), episodio, nivel, dificultad))


func aplicar_secreto_encontrado(episodio: int) -> Dictionary:
	return _aplicar_registro(registrar_secreto_encontrado(
		_perfil_base(), episodio))


func aplicar_reliquia_campana(reliquia_id: String) -> Dictionary:
	return _aplicar_registro(registrar_reliquia_campana(
		_perfil_base(), reliquia_id))


func aplicar_estadisticas(delta: Dictionary) -> Dictionary:
	return _aplicar_registro(registrar_estadisticas(
		_perfil_base(), delta))


# ------------------------------------------------------ ajustes persistentes

## {"ok", "motivo", "ajustes", "origen"}; sin archivo -> defaults
## (origen defecto, ok=true); cfg corrupto -> defaults con ok=false
## y motivo ajustes_corruptos.
func cargar_ajustes() -> Dictionary:
	if not FileAccess.file_exists(ruta_ajustes):
		return {"ok": true, "motivo": "",
			"ajustes": ajustes_por_defecto(), "origen": "defecto"}
	var cfg := ConfigFile.new()
	if cfg.load(ruta_ajustes) != OK:
		return {"ok": false, "motivo": "ajustes_corruptos",
			"ajustes": ajustes_por_defecto(), "origen": "defecto"}
	var crudos: Dictionary = {}
	for clave in AJUSTES_NUMERICOS:
		crudos[clave] = cfg.get_value(AJUSTES_NUMERICOS[clave][0],
			clave, null)
	for clave in AJUSTES_BOOLEANOS:
		crudos[clave] = cfg.get_value(AJUSTES_BOOLEANOS[clave][0],
			clave, null)
	crudos["calidad"] = cfg.get_value("rendimiento", "calidad", null)
	return {"ok": true, "motivo": "",
		"ajustes": normalizar_ajustes(crudos), "origen": "archivo"}


## Escribe settings.cfg saneado, atómico vía .tmp + renombrado (sin
## .bak: los ajustes corruptos caen a defaults, no a un respaldo).
func guardar_ajustes(ajustes: Dictionary) -> Dictionary:
	var saneados: Dictionary = normalizar_ajustes(ajustes)
	var cfg := ConfigFile.new()
	for clave in AJUSTES_NUMERICOS:
		cfg.set_value(AJUSTES_NUMERICOS[clave][0], clave, saneados[clave])
	for clave in AJUSTES_BOOLEANOS:
		cfg.set_value(AJUSTES_BOOLEANOS[clave][0], clave, saneados[clave])
	cfg.set_value("rendimiento", "calidad", saneados["calidad"])
	var directorio: String = ruta_ajustes.get_base_dir()
	if directorio != "" and not DirAccess.dir_exists_absolute(directorio):
		if DirAccess.make_dir_recursive_absolute(directorio) != OK:
			return {"ok": false, "motivo": "directorio_no_creado",
				"ajustes": saneados}
	var temporal: String = ruta_ajustes + ".tmp"
	if cfg.save(temporal) != OK:
		return {"ok": false, "motivo": "error_escritura",
			"ajustes": saneados}
	if DirAccess.rename_absolute(temporal, ruta_ajustes) != OK:
		DirAccess.remove_absolute(temporal)
		return {"ok": false, "motivo": "error_renombrado",
			"ajustes": saneados}
	ajustes_actualizados.emit(saneados)
	return {"ok": true, "motivo": "", "ajustes": saneados}
