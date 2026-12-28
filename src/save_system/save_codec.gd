class_name SaveCodec
extends RefCounted
## Códec de guardado versionado (diseño §12, Fase 5). Lógica pura,
## sin nodos: el payload es un Dictionary genérico que rellena el
## coordinador (estado de campaña + snapshot de sim); el códec no
## conoce la sim. Espejo: tests/reference/velo_guardado.py, con la
## misma semántica, motivos y forma canónica.
##
## Formato v2 (JSON compacto, claves ordenadas, salto final):
## {"checksum": "<sha256 hex>", "formato": "velo-de-ceniza-guardado",
##  "metadatos": {"dificultad", "episodio", "fecha", "nivel",
##                "secreto", "tiempo_campana_seg", "vida"},
##  "payload": {...}, "save_version": 2}
##
## Tipos admitidos en el payload: Dictionary con claves String,
## Array, String, bool, null, int con |v| <= 2^53-1 y float finito.
## Los float viajan etiquetados {"$f": "<16 hex, bits IEEE-754
## little-endian>"} porque el parser numérico JSON de Godot 4.2 no
## redondea siempre al double exacto (pierde 1 ulp a veces y manda a
## 0 magnitudes < ~1e-14): con la etiqueta la ida y vuelta es
## bit-exacta. Un Dictionary con clave "$f" o "$dict" se escapa como
## {"$dict": [[clave, valor], ...]} para no colisionar.
##
## Checksum: SHA-256 hex de canonico(payload) en UTF-8. Forma
## canónica: JSON compacto con claves ordenadas por punto de código,
## escapes mínimos, enteros en decimal, float integral en rango
## seguro como entero (en GDScript todo número JSON parseado es
## float: el int 3 y el float 3.0 canonicalizan igual) y cualquier
## otro float como f:<hex bits>.
##
## Formato v1 (solo lectura): mismo sobre sin checksum, campos de
## campaña planos en la raíz en vez de bloque metadatos y payload sin
## empaquetar con la progresión plana (cartas_activas / reliquias en
## la raíz del payload, sin "progresion" ni "secretos_encontrados").
## La migración rellena defaults seguros sin inventar progreso.
##
## Ojo al cargar: los enteros del payload vuelven como float (es el
## parser JSON de Godot); el coordinador debe castear con int() donde
## necesite int. Los float etiquetados sí vuelven bit-exactos.

const FORMATO_GUARDADO: String = "velo-de-ceniza-guardado"
const SAVE_VERSION: int = 2
const MAX_ENTERO_SEGURO: int = 9007199254740991  # 2^53 - 1
const EPISODIOS: int = 4
const NIVELES_POR_EPISODIO: int = 5

# Ids espejados de progression_catalog.gd; duplicados a propósito
# (save_system no depende de progression). La suite Python comprueba
# que coinciden con el catálogo.
const DIFICULTADES: Array[String] = [
	"novicio", "vigia", "verdugo", "corona",
]
const DIFICULTAD_DEFECTO: String = "vigia"

const MOTIVOS: Array[String] = [
	"json_corrupto", "formato_desconocido", "version_futura",
	"version_no_soportada", "payload_ausente", "payload_invalido",
	"checksum_ausente", "checksum_no_coincide",
]


static func _es_numero(v: Variant) -> bool:
	return typeof(v) == TYPE_INT or typeof(v) == TYPE_FLOAT


static func _entero_en_rango(v: Variant, minimo: int, maximo: int,
		defecto: int) -> int:
	if not _es_numero(v):
		return defecto
	if typeof(v) == TYPE_FLOAT and not is_finite(v):
		return defecto
	return clampi(int(v), minimo, maximo)


static func _float_en_rango(v: Variant, minimo: float, maximo: float,
		defecto: float) -> float:
	if not _es_numero(v):
		return defecto
	var f: float = float(v)
	if not is_finite(f):
		return defecto
	return clampf(f, minimo, maximo)


## Metadatos visibles de ranura, saneados. Nunca rechaza: lo que
## falte o esté fuera de rango toma un default seguro.
static func metadatos_normalizados(metadatos: Variant) -> Dictionary:
	var m: Dictionary = metadatos if typeof(metadatos) == TYPE_DICTIONARY \
		else {}
	var fecha: Variant = m.get("fecha", "")
	var dificultad: Variant = m.get("dificultad", "")
	return {
		"fecha": fecha if typeof(fecha) == TYPE_STRING else "",
		"episodio": _entero_en_rango(m.get("episodio"), 1, EPISODIOS, 1),
		"nivel": _entero_en_rango(m.get("nivel"), 1,
			NIVELES_POR_EPISODIO, 1),
		"secreto": m.get("secreto", false) == true \
			and typeof(m.get("secreto", false)) == TYPE_BOOL,
		"dificultad": dificultad if DIFICULTADES.has(dificultad) \
			else DIFICULTAD_DEFECTO,
		"tiempo_campana_seg": _float_en_rango(
			m.get("tiempo_campana_seg"), 0.0, 1e9, 0.0),
		"vida": _float_en_rango(m.get("vida"), 0.0, 999.0, 100.0),
	}


static func _hex_float(v: float) -> String:
	var bytes := PackedByteArray()
	bytes.resize(8)
	bytes.encode_double(0, v)
	return bytes.hex_encode()


## Valor genérico -> valor JSON seguro (floats etiquetados $f).
## Devuelve {"ok": bool, "valor": Variant}; ok=false si hay un tipo
## no admitido, una clave no String, un entero fuera del rango
## seguro o un float no finito.
static func empaquetar_valor(valor: Variant) -> Dictionary:
	match typeof(valor):
		TYPE_NIL, TYPE_BOOL, TYPE_STRING:
			return {"ok": true, "valor": valor}
		TYPE_INT:
			if valor > MAX_ENTERO_SEGURO or valor < -MAX_ENTERO_SEGURO:
				return {"ok": false, "valor": null}
			return {"ok": true, "valor": valor}
		TYPE_FLOAT:
			if not is_finite(valor):
				return {"ok": false, "valor": null}
			# Float integral en rango seguro viaja como entero
			# plano: todo número JSON parseado es float, y así
			# re-guardar lo cargado reproduce el mismo archivo en
			# GDScript y en Python. El -0.0 sí se etiqueta para no
			# perder el signo (1.0 / -0.0 = -inf).
			if valor == floorf(valor) \
					and absf(valor) <= float(MAX_ENTERO_SEGURO) \
					and not (valor == 0.0 and 1.0 / valor < 0.0):
				return {"ok": true, "valor": int(valor)}
			return {"ok": true, "valor": {"$f": _hex_float(valor)}}
		TYPE_ARRAY:
			var salida: Array = []
			for item in valor:
				var r: Dictionary = empaquetar_valor(item)
				if not r["ok"]:
					return {"ok": false, "valor": null}
				salida.append(r["valor"])
			return {"ok": true, "valor": salida}
		TYPE_DICTIONARY:
			for clave in valor:
				if typeof(clave) != TYPE_STRING:
					return {"ok": false, "valor": null}
			if valor.has("$f") or valor.has("$dict"):
				var claves: Array = valor.keys()
				claves.sort()
				var pares: Array = []
				for clave in claves:
					var r: Dictionary = empaquetar_valor(valor[clave])
					if not r["ok"]:
						return {"ok": false, "valor": null}
					pares.append([clave, r["valor"]])
				return {"ok": true, "valor": {"$dict": pares}}
			var salida: Dictionary = {}
			for clave in valor:
				var r: Dictionary = empaquetar_valor(valor[clave])
				if not r["ok"]:
					return {"ok": false, "valor": null}
				salida[clave] = r["valor"]
			return {"ok": true, "valor": salida}
	return {"ok": false, "valor": null}


## Inverso de empaquetar_valor. Los números planos (v1, metadatos)
## pasan tal cual. ok=false si una etiqueta $f/$dict está mal formada.
static func desempaquetar_valor(valor: Variant) -> Dictionary:
	match typeof(valor):
		TYPE_NIL, TYPE_BOOL, TYPE_STRING, TYPE_INT:
			return {"ok": true, "valor": valor}
		TYPE_FLOAT:
			if not is_finite(valor):
				return {"ok": false, "valor": null}
			return {"ok": true, "valor": valor}
		TYPE_ARRAY:
			var salida: Array = []
			for item in valor:
				var r: Dictionary = desempaquetar_valor(item)
				if not r["ok"]:
					return {"ok": false, "valor": null}
				salida.append(r["valor"])
			return {"ok": true, "valor": salida}
		TYPE_DICTIONARY:
			if valor.size() == 1 and valor.has("$f"):
				var texto: Variant = valor["$f"]
				if typeof(texto) != TYPE_STRING or texto.length() != 16:
					return {"ok": false, "valor": null}
				for i in texto.length():
					var cp: int = texto.unicode_at(i)
					var es_hex: bool = (cp >= 48 and cp <= 57) \
						or (cp >= 97 and cp <= 102) \
						or (cp >= 65 and cp <= 70)
					if not es_hex:
						return {"ok": false, "valor": null}
				var bytes: PackedByteArray = texto.hex_decode()
				if bytes.size() != 8:
					return {"ok": false, "valor": null}
				var f: float = bytes.decode_double(0)
				if not is_finite(f):
					return {"ok": false, "valor": null}
				return {"ok": true, "valor": f}
			if valor.size() == 1 and valor.has("$dict"):
				var pares: Variant = valor["$dict"]
				if typeof(pares) != TYPE_ARRAY:
					return {"ok": false, "valor": null}
				var salida: Dictionary = {}
				for par in pares:
					if typeof(par) != TYPE_ARRAY or par.size() != 2 \
							or typeof(par[0]) != TYPE_STRING:
						return {"ok": false, "valor": null}
					var r: Dictionary = desempaquetar_valor(par[1])
					if not r["ok"]:
						return {"ok": false, "valor": null}
					salida[par[0]] = r["valor"]
				return {"ok": true, "valor": salida}
			var salida: Dictionary = {}
			for clave in valor:
				if typeof(clave) != TYPE_STRING:
					return {"ok": false, "valor": null}
				var r: Dictionary = desempaquetar_valor(valor[clave])
				if not r["ok"]:
					return {"ok": false, "valor": null}
				salida[clave] = r["valor"]
			return {"ok": true, "valor": salida}
	return {"ok": false, "valor": null}


static func _cadena_canonica(texto: String) -> String:
	var partes: Array[String] = ['"']
	for i in texto.length():
		var cp: int = texto.unicode_at(i)
		match cp:
			34:  # "
				partes.append('\\"')
			92:  # \
				partes.append("\\\\")
			8:
				partes.append("\\b")
			12:
				partes.append("\\f")
			10:
				partes.append("\\n")
			13:
				partes.append("\\r")
			9:
				partes.append("\\t")
			_:
				if cp < 0x20:
					partes.append("\\u%04x" % cp)
				else:
					partes.append(texto.substr(i, 1))
	partes.append('"')
	return "".join(partes)


## Forma canónica para el checksum (idéntica en Python). Devuelve ""
## si el valor no es admisible (mismo dominio que empaquetar_valor).
static func canonico(valor: Variant) -> String:
	match typeof(valor):
		TYPE_NIL:
			return "null"
		TYPE_BOOL:
			return "true" if valor else "false"
		TYPE_STRING:
			return _cadena_canonica(valor)
		TYPE_INT:
			if valor > MAX_ENTERO_SEGURO or valor < -MAX_ENTERO_SEGURO:
				return ""
			return str(valor)
		TYPE_FLOAT:
			if not is_finite(valor):
				return ""
			if valor == floorf(valor) \
					and absf(valor) <= float(MAX_ENTERO_SEGURO):
				return str(int(valor))
			return "f:" + _hex_float(valor)
		TYPE_ARRAY:
			var partes: Array[String] = []
			for item in valor:
				var c: String = canonico(item)
				if c == "":
					return ""
				partes.append(c)
			return "[" + ",".join(partes) + "]"
		TYPE_DICTIONARY:
			for clave in valor:
				if typeof(clave) != TYPE_STRING:
					return ""
			var claves: Array = valor.keys()
			claves.sort()
			var partes: Array[String] = []
			for clave in claves:
				var c: String = canonico(valor[clave])
				if c == "":
					return ""
				partes.append(_cadena_canonica(clave) + ":" + c)
			return "{" + ",".join(partes) + "}"
	return ""


## SHA-256 hex de canonico(valor) en UTF-8; "" si no admisible.
static func checksum_canonico(valor: Variant) -> String:
	var texto: String = canonico(valor)
	if texto == "":
		return ""
	var contexto := HashingContext.new()
	contexto.start(HashingContext.HASH_SHA256)
	contexto.update(texto.to_utf8_buffer())
	return contexto.finish().hex_encode()


# Float plano (solo metadatos) como texto JSON decimal con precisión
# de sobra para mostrar; no entra en el checksum.
static func _decimal_texto(v: float) -> String:
	if v == floorf(v) and absf(v) <= float(MAX_ENTERO_SEGURO):
		return str(int(v)) + ".0"
	var decimales: int = 17
	var escala: float = absf(v)
	while escala < 0.125 and decimales < 60:
		escala *= 10.0
		decimales += 1
	var salida: String = ("%." + str(decimales) + "f") % v
	while salida.ends_with("0"):
		salida = salida.left(salida.length() - 1)
	if salida.ends_with("."):
		salida = salida.left(salida.length() - 1)
	return salida


# Serializa el sobre (ya empaquetado: sin floats salvo metadatos)
# como JSON compacto con claves ordenadas. "" si no admisible.
static func _json_texto(valor: Variant) -> String:
	match typeof(valor):
		TYPE_NIL:
			return "null"
		TYPE_BOOL:
			return "true" if valor else "false"
		TYPE_STRING:
			return _cadena_canonica(valor)
		TYPE_INT:
			return str(valor)
		TYPE_FLOAT:
			if not is_finite(valor):
				return ""
			return _decimal_texto(valor)
		TYPE_ARRAY:
			var partes: Array[String] = []
			for item in valor:
				var c: String = _json_texto(item)
				if c == "":
					return ""
				partes.append(c)
			return "[" + ",".join(partes) + "]"
		TYPE_DICTIONARY:
			for clave in valor:
				if typeof(clave) != TYPE_STRING:
					return ""
			var claves: Array = valor.keys()
			claves.sort()
			var partes: Array[String] = []
			for clave in claves:
				var c: String = _json_texto(valor[clave])
				if c == "":
					return ""
				partes.append(_cadena_canonica(clave) + ":" + c)
			return "{" + ",".join(partes) + "}"
	return ""


## Sobre v2 como Dictionary listo para serializar; {} si el payload
## no es admisible.
static func sobre_v2(payload: Dictionary,
		metadatos: Variant = {}) -> Dictionary:
	var empaquetado: Dictionary = empaquetar_valor(payload)
	if not empaquetado["ok"]:
		return {}
	return {
		"formato": FORMATO_GUARDADO,
		"save_version": SAVE_VERSION,
		"metadatos": metadatos_normalizados(metadatos),
		"checksum": checksum_canonico(payload),
		"payload": empaquetado["valor"],
	}


## Sobre ya empaquetado -> texto JSON del archivo. "" si no es
## serializable. Lo usa el perfil; codificar lo usa para v2.
static func serializar_sobre(sobre: Dictionary) -> String:
	var texto: String = _json_texto(sobre)
	return texto + "\n" if texto != "" else ""


## Payload + metadatos -> texto del archivo v2. "" si el payload no
## es admisible (el gestor lo traduce a motivo payload_invalido).
static func codificar(payload: Dictionary,
		metadatos: Variant = {}) -> String:
	var sobre: Dictionary = sobre_v2(payload, metadatos)
	if sobre.is_empty():
		return ""
	return serializar_sobre(sobre)


static func _resultado_error(motivo: String,
		save_version: int = 0) -> Dictionary:
	return {"ok": false, "motivo": motivo, "payload": {},
		"metadatos": {}, "save_version": save_version,
		"migrado_desde": 0}


# Payload v1 -> payload v2: la progresión plana sube a "progresion"
# y lo que no existía se rellena vacío, sin inventar progreso.
# No muta la entrada.
static func _payload_migrado_v1(payload: Dictionary) -> Dictionary:
	var salida: Dictionary = payload.duplicate()
	var progresion: Dictionary = {}
	if typeof(salida.get("progresion")) == TYPE_DICTIONARY:
		progresion = salida["progresion"].duplicate()
		for clave in ["cartas_activas", "reliquias"]:
			if typeof(progresion.get(clave)) != TYPE_ARRAY:
				progresion[clave] = []
			salida.erase(clave)
	else:
		for clave in ["cartas_activas", "reliquias"]:
			var valor: Variant = salida.get(clave, [])
			progresion[clave] = valor \
				if typeof(valor) == TYPE_ARRAY else []
			salida.erase(clave)
	salida["progresion"] = progresion
	if typeof(salida.get("secretos_encontrados")) != TYPE_ARRAY:
		salida["secretos_encontrados"] = []
	return salida


## Sobre v1 (Dictionary ya parseado) -> sobre v2 listo para
## serializar. {} si no es un v1 válido.
static func migrar_v1_a_v2(sobre: Dictionary) -> Dictionary:
	if sobre.get("formato", "") != FORMATO_GUARDADO:
		return {}
	var version: Variant = sobre.get("save_version")
	if not _es_numero(version) or int(version) != 1 \
			or float(version) != 1.0:
		return {}
	if typeof(sobre.get("payload")) != TYPE_DICTIONARY:
		return {}
	var payload: Dictionary = _payload_migrado_v1(sobre["payload"])
	var metadatos: Dictionary = {}
	for clave in ["fecha", "episodio", "nivel", "secreto",
			"dificultad", "tiempo_campana_seg", "vida"]:
		metadatos[clave] = sobre.get(clave)
	return sobre_v2(payload, metadatos)


## Texto de archivo -> {"ok", "motivo", "payload", "metadatos",
## "save_version", "migrado_desde"}. Corrupto se rechaza con motivo
## exacto, nunca se inventan datos. Un v1 válido se migra en memoria
## (migrado_desde=1, save_version=2); re-guardarlo lo escribe v2.
static func decodificar(texto: String) -> Dictionary:
	if texto.strip_edges() == "":
		return _resultado_error("json_corrupto")
	var sobre: Variant = JSON.parse_string(texto)
	if typeof(sobre) != TYPE_DICTIONARY \
			or sobre.get("formato", "") != FORMATO_GUARDADO:
		# JSON.parse_string devuelve null si no parsea; un "null"
		# literal también cae aquí como formato desconocido.
		if sobre == null and texto.strip_edges() != "null":
			return _resultado_error("json_corrupto")
		return _resultado_error("formato_desconocido")
	var version_cruda: Variant = sobre.get("save_version")
	if not _es_numero(version_cruda) \
			or float(version_cruda) != floorf(float(version_cruda)):
		return _resultado_error("formato_desconocido")
	var version: int = int(version_cruda)
	if version > SAVE_VERSION:
		return _resultado_error("version_futura", version)
	if version < 1:
		return _resultado_error("version_no_soportada", version)
	if typeof(sobre.get("payload")) != TYPE_DICTIONARY:
		return _resultado_error("payload_ausente", version)
	if version == 1:
		var migrado: Dictionary = migrar_v1_a_v2(sobre)
		if migrado.is_empty():
			return _resultado_error("payload_invalido", version)
		return {"ok": true, "motivo": "",
			"payload": _payload_migrado_v1(sobre["payload"]),
			"metadatos": migrado["metadatos"],
			"save_version": SAVE_VERSION, "migrado_desde": 1}
	var checksum: Variant = sobre.get("checksum", "")
	if typeof(checksum) != TYPE_STRING or checksum == "":
		return _resultado_error("checksum_ausente", version)
	var desempaquetado: Dictionary = desempaquetar_valor(sobre["payload"])
	if not desempaquetado["ok"] \
			or typeof(desempaquetado["valor"]) != TYPE_DICTIONARY:
		return _resultado_error("payload_invalido", version)
	var payload: Dictionary = desempaquetado["valor"]
	if checksum_canonico(payload) != checksum.to_lower():
		return _resultado_error("checksum_no_coincide", version)
	return {"ok": true, "motivo": "", "payload": payload,
		"metadatos": metadatos_normalizados(sobre.get("metadatos")),
		"save_version": version, "migrado_desde": 0}


## Solo metadatos + estado de integridad, sin entregar el payload
## (para listar ranuras). Nota: el sobre JSON se parsea entero (no
## hay parseo parcial), pero el payload no se desempaqueta ni sale
## de aquí. {"ok", "motivo", "metadatos", "save_version",
## "migrado_desde"}.
static func metadatos_desde_texto(texto: String) -> Dictionary:
	var r: Dictionary = decodificar(texto)
	return {"ok": r["ok"], "motivo": r["motivo"],
		"metadatos": r["metadatos"],
		"save_version": r["save_version"],
		"migrado_desde": r["migrado_desde"]}
