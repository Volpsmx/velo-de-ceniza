"""Espejo Python del guardado de VELO DE CENIZA (Fase 5, diseño §12):
códec versionado con checksum, migración v1->v2, perfil de campaña,
ajustes y gestor de ranuras con escritura atómica y respaldo.

Espejo de src/save_system/save_codec.gd (códec puro) y
src/save_system/save_manager.gd (gestor + perfil + ajustes);
semántica, motivos y constantes idénticos en ambos lados.

Formato v2 (JSON, claves ordenadas, una línea + salto final):
    {"checksum": "<sha256 hex>", "formato": "velo-de-ceniza-guardado",
     "metadatos": {"dificultad": "vigia", "episodio": 1,
                   "fecha": "2026-12-25T18:30:00", "nivel": 1,
                   "secreto": false, "tiempo_campana_seg": 0.0,
                   "vida": 100.0},
     "payload": {...}, "save_version": 2}

El payload es un dict genérico del coordinador (estado de campaña +
snapshot de sim); el códec no conoce la sim. Tipos admitidos en el
payload: dict con claves str, list, str, bool, None, int con
|v| <= 2**53-1 y float finito. Los float viajan etiquetados como
{"$f": "<16 hex, bits IEEE-754 little-endian>"} porque el parser
numérico JSON de Godot 4.2 no redondea siempre al double exacto
(pierde 1 ulp a veces y manda a 0 magnitudes < ~1e-14): con la
etiqueta la ida y vuelta es bit-exacta en GDScript y en Python.
Un dict que contenga la clave "$f" o "$dict" se escapa como
{"$dict": [[clave, valor], ...]} para no colisionar con la etiqueta.

Checksum: SHA-256 hex de canonico(payload) en UTF-8. La forma
canónica es JSON compacto con claves ordenadas por punto de código,
cadenas escapadas de forma mínima (" \\ y controles), enteros en
decimal, float integral dentro del rango seguro como entero (así el
int 3 y el float 3.0 canonicalizan igual: en GDScript todo número
JSON parseado es float) y cualquier otro float como f:<hex bits>.

Formato v1 (histórico, solo lectura): mismo sobre sin checksum, sin
bloque metadatos (campos de campaña planos en la raíz: fecha,
episodio, nivel, secreto, dificultad, tiempo_campana_seg, vida) y
payload sin empaquetar, donde la progresión viajaba plana
(cartas_activas / reliquias en la raíz del payload) y no existían
las claves "progresion" ni "secretos_encontrados". La migración
rellena defaults seguros (listas vacías) sin inventar progreso.

Perfil de campaña (archivo aparte, sobre propio con checksum):
    {"checksum": ..., "datos": {...empaquetado...},
     "formato": "velo-de-ceniza-perfil", "perfil_version": 1}
Ajustes: user://settings.cfg vía ConfigFile en GDScript; aquí un
lector/escritor mínimo del mismo formato [seccion] clave=valor.
"""
import hashlib
import json
import math
import os
import struct
from datetime import datetime
from pathlib import Path

# ------------------------------------------------------------------ códec

FORMATO_GUARDADO = "velo-de-ceniza-guardado"
SAVE_VERSION = 2
FORMATO_PERFIL = "velo-de-ceniza-perfil"
PERFIL_VERSION = 1
MAX_ENTERO_SEGURO = 9007199254740991  # 2**53 - 1

# Ids espejados de progression_catalog.gd / velo_progresion.py.
# Duplicados a propósito (save_system no depende de progression);
# la suite comprueba que coinciden con el catálogo.
DIFICULTADES = ("novicio", "vigia", "verdugo", "corona")
DIFICULTAD_DEFECTO = "vigia"
RELIQUIAS_CAMPANA = (
    "corazon_piedra", "filo_ceniza", "campana_vigia",
    "frasco_antiveneno", "escudo_umbral", "moneda_cuervo",
    "manto_ceniza", "ojo_explorador",
)

EPISODIOS = 4
NIVELES_POR_EPISODIO = 5

MOTIVOS_CODEC = (
    "json_corrupto", "formato_desconocido", "version_futura",
    "version_no_soportada", "payload_ausente", "payload_invalido",
    "checksum_ausente", "checksum_no_coincide",
)


def _es_numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _entero_en_rango(v, minimo, maximo, defecto):
    if isinstance(v, bool) or not _es_numero(v):
        return defecto
    if isinstance(v, float) and not math.isfinite(v):
        return defecto
    return max(minimo, min(maximo, int(v)))


def _float_en_rango(v, minimo, maximo, defecto):
    if isinstance(v, bool) or not _es_numero(v):
        return defecto
    f = float(v)
    if not math.isfinite(f):
        return defecto
    return max(minimo, min(maximo, f))


def metadatos_normalizados(metadatos):
    """Metadatos visibles de ranura, saneados. Nunca rechaza: lo que
    falte o esté fuera de rango toma un default seguro."""
    m = metadatos if isinstance(metadatos, dict) else {}
    fecha = m.get("fecha")
    dificultad = m.get("dificultad")
    return {
        "fecha": fecha if isinstance(fecha, str) else "",
        "episodio": _entero_en_rango(m.get("episodio"), 1, EPISODIOS, 1),
        "nivel": _entero_en_rango(
            m.get("nivel"), 1, NIVELES_POR_EPISODIO, 1),
        "secreto": m.get("secreto") is True,
        "dificultad": dificultad if dificultad in DIFICULTADES
        else DIFICULTAD_DEFECTO,
        "tiempo_campana_seg": _float_en_rango(
            m.get("tiempo_campana_seg"), 0.0, 1e9, 0.0),
        "vida": _float_en_rango(m.get("vida"), 0.0, 999.0, 100.0),
    }


def _hex_float(v):
    return struct.pack("<d", v).hex()


def _float_desde_hex(texto):
    return struct.unpack("<d", bytes.fromhex(texto))[0]


def empaquetar_valor(valor):
    """Valor genérico -> valor JSON seguro (floats etiquetados $f).
    Devuelve {"ok": bool, "valor": ...}; ok=False si hay un tipo no
    admitido, una clave no str, un entero fuera del rango seguro o
    un float no finito."""
    if valor is None or isinstance(valor, (bool, str)):
        return {"ok": True, "valor": valor}
    if isinstance(valor, int):
        if abs(valor) > MAX_ENTERO_SEGURO:
            return {"ok": False, "valor": None}
        return {"ok": True, "valor": valor}
    if isinstance(valor, float):
        if not math.isfinite(valor):
            return {"ok": False, "valor": None}
        # Float integral en rango seguro viaja como entero plano:
        # en GDScript todo número JSON es float, y así re-guardar lo
        # cargado reproduce el mismo archivo en ambos lados. El
        # valor es exacto; el tipo float integral no se conserva
        # (40.0 vuelve como 40 en Python, 40.0 en GDScript). El
        # -0.0 sí se etiqueta para no perder el signo.
        if valor == math.floor(valor) \
                and abs(valor) <= MAX_ENTERO_SEGURO \
                and not (valor == 0.0
                         and math.copysign(1.0, valor) < 0):
            return {"ok": True, "valor": int(valor)}
        return {"ok": True, "valor": {"$f": _hex_float(valor)}}
    if isinstance(valor, (list, tuple)):
        salida = []
        for item in valor:
            r = empaquetar_valor(item)
            if not r["ok"]:
                return {"ok": False, "valor": None}
            salida.append(r["valor"])
        return {"ok": True, "valor": salida}
    if isinstance(valor, dict):
        for clave in valor:
            if not isinstance(clave, str):
                return {"ok": False, "valor": None}
        if "$f" in valor or "$dict" in valor:
            pares = []
            for clave in sorted(valor):
                r = empaquetar_valor(valor[clave])
                if not r["ok"]:
                    return {"ok": False, "valor": None}
                pares.append([clave, r["valor"]])
            return {"ok": True, "valor": {"$dict": pares}}
        salida = {}
        for clave, item in valor.items():
            r = empaquetar_valor(item)
            if not r["ok"]:
                return {"ok": False, "valor": None}
            salida[clave] = r["valor"]
        return {"ok": True, "valor": salida}
    return {"ok": False, "valor": None}


def desempaquetar_valor(valor):
    """Inverso de empaquetar_valor. Los números planos (v1, metadatos)
    pasan tal cual. ok=False si una etiqueta $f/$dict está mal formada."""
    if valor is None or isinstance(valor, (bool, str)):
        return {"ok": True, "valor": valor}
    if isinstance(valor, int):
        return {"ok": True, "valor": valor}
    if isinstance(valor, float):
        if not math.isfinite(valor):
            return {"ok": False, "valor": None}
        return {"ok": True, "valor": valor}
    if isinstance(valor, list):
        salida = []
        for item in valor:
            r = desempaquetar_valor(item)
            if not r["ok"]:
                return {"ok": False, "valor": None}
            salida.append(r["valor"])
        return {"ok": True, "valor": salida}
    if isinstance(valor, dict):
        if set(valor) == {"$f"}:
            texto = valor["$f"]
            if not isinstance(texto, str) or len(texto) != 16:
                return {"ok": False, "valor": None}
            try:
                f = _float_desde_hex(texto)
            except ValueError:
                return {"ok": False, "valor": None}
            if not math.isfinite(f):
                return {"ok": False, "valor": None}
            return {"ok": True, "valor": f}
        if set(valor) == {"$dict"}:
            pares = valor["$dict"]
            if not isinstance(pares, list):
                return {"ok": False, "valor": None}
            salida = {}
            for par in pares:
                if not isinstance(par, list) or len(par) != 2 \
                        or not isinstance(par[0], str):
                    return {"ok": False, "valor": None}
                r = desempaquetar_valor(par[1])
                if not r["ok"]:
                    return {"ok": False, "valor": None}
                salida[par[0]] = r["valor"]
            return {"ok": True, "valor": salida}
        salida = {}
        for clave, item in valor.items():
            if not isinstance(clave, str):
                return {"ok": False, "valor": None}
            r = desempaquetar_valor(item)
            if not r["ok"]:
                return {"ok": False, "valor": None}
            salida[clave] = r["valor"]
        return {"ok": True, "valor": salida}
    return {"ok": False, "valor": None}


_ESCAPES = {'"': '\\"', "\\": "\\\\", "\b": "\\b", "\f": "\\f",
            "\n": "\\n", "\r": "\\r", "\t": "\\t"}


def _cadena_canonica(texto):
    partes = ['"']
    for ch in texto:
        if ch in _ESCAPES:
            partes.append(_ESCAPES[ch])
        elif ord(ch) < 0x20:
            partes.append("\\u%04x" % ord(ch))
        else:
            partes.append(ch)
    partes.append('"')
    return "".join(partes)


def canonico(valor):
    """Forma canónica para el checksum (idéntica en GDScript).
    Devuelve "" si el valor no es admisible (mismo dominio que
    empaquetar_valor)."""
    if valor is None:
        return "null"
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, str):
        return _cadena_canonica(valor)
    if isinstance(valor, int):
        if abs(valor) > MAX_ENTERO_SEGURO:
            return ""
        return str(valor)
    if isinstance(valor, float):
        if not math.isfinite(valor):
            return ""
        if valor == math.floor(valor) \
                and abs(valor) <= MAX_ENTERO_SEGURO:
            return str(int(valor))
        return "f:" + _hex_float(valor)
    if isinstance(valor, (list, tuple)):
        partes = []
        for item in valor:
            c = canonico(item)
            if c == "":
                return ""
            partes.append(c)
        return "[" + ",".join(partes) + "]"
    if isinstance(valor, dict):
        partes = []
        for clave in sorted(valor):
            if not isinstance(clave, str):
                return ""
            c = canonico(valor[clave])
            if c == "":
                return ""
            partes.append(_cadena_canonica(clave) + ":" + c)
        return "{" + ",".join(partes) + "}"
    return ""


def checksum_canonico(valor):
    """SHA-256 hex de canonico(valor) en UTF-8; "" si no admisible."""
    texto = canonico(valor)
    if texto == "":
        return ""
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _decimal_texto(v):
    """Float plano (solo metadatos) como texto JSON decimal con
    precisión de sobra para mostrar; no entra en el checksum."""
    if v == math.floor(v) and abs(v) <= MAX_ENTERO_SEGURO:
        return str(int(v)) + ".0"
    d = 17
    s = abs(v)
    while s < 0.125 and d < 60:
        s *= 10.0
        d += 1
    return format(v, ".%df" % d).rstrip("0").rstrip(".")


def _json_texto(valor):
    """Serializa el sobre (ya empaquetado: sin floats salvo metadatos)
    como JSON compacto con claves ordenadas. "" si no admisible."""
    if valor is None:
        return "null"
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, str):
        return _cadena_canonica(valor)
    if isinstance(valor, int):
        return str(valor)
    if isinstance(valor, float):
        if not math.isfinite(valor):
            return ""
        return _decimal_texto(valor)
    if isinstance(valor, list):
        partes = [_json_texto(item) for item in valor]
        if "" in partes:
            return ""
        return "[" + ",".join(partes) + "]"
    if isinstance(valor, dict):
        partes = []
        for clave in sorted(valor):
            if not isinstance(clave, str):
                return ""
            c = _json_texto(valor[clave])
            if c == "":
                return ""
            partes.append(_cadena_canonica(clave) + ":" + c)
        return "{" + ",".join(partes) + "}"
    return ""


def sobre_v2(payload, metadatos=None):
    """Sobre v2 como dict listo para serializar; {} si el payload no
    es un dict admisible."""
    if not isinstance(payload, dict):
        return {}
    empaquetado = empaquetar_valor(payload)
    if not empaquetado["ok"]:
        return {}
    return {
        "formato": FORMATO_GUARDADO,
        "save_version": SAVE_VERSION,
        "metadatos": metadatos_normalizados(metadatos),
        "checksum": checksum_canonico(payload),
        "payload": empaquetado["valor"],
    }


def serializar_sobre(sobre):
    """Sobre ya empaquetado -> texto JSON del archivo. "" si no es
    serializable. Lo usa el perfil; codificar lo usa para v2."""
    texto = _json_texto(sobre)
    return texto + "\n" if texto else ""


def codificar(payload, metadatos=None):
    """Payload + metadatos -> texto del archivo v2. "" si el payload
    no es admisible (el gestor lo traduce a motivo payload_invalido)."""
    sobre = sobre_v2(payload, metadatos)
    if not sobre:
        return ""
    return serializar_sobre(sobre)


def _resultado_error(motivo, save_version=0):
    return {"ok": False, "motivo": motivo, "payload": {},
            "metadatos": {}, "save_version": save_version,
            "migrado_desde": 0}


def _payload_migrado_v1(payload):
    """Payload v1 -> payload v2: la progresión plana sube a
    "progresion" y lo que no existía se rellena vacío, sin inventar
    progreso. No muta la entrada."""
    salida = dict(payload)
    progresion = salida.get("progresion")
    if not isinstance(progresion, dict):
        progresion = {}
        for clave in ("cartas_activas", "reliquias"):
            valor = salida.pop(clave, [])
            progresion[clave] = valor if isinstance(valor, list) else []
    else:
        progresion = dict(progresion)
        for clave in ("cartas_activas", "reliquias"):
            if not isinstance(progresion.get(clave), list):
                progresion[clave] = []
            salida.pop(clave, None)
    salida["progresion"] = progresion
    if not isinstance(salida.get("secretos_encontrados"), list):
        salida["secretos_encontrados"] = []
    return salida


def migrar_v1_a_v2(sobre):
    """Sobre v1 (dict ya parseado) -> sobre v2 listo para serializar.
    {} si no es un v1 válido (formato, versión o payload)."""
    if not isinstance(sobre, dict) \
            or sobre.get("formato") != FORMATO_GUARDADO \
            or sobre.get("save_version") != 1 \
            or not isinstance(sobre.get("payload"), dict):
        return {}
    payload = _payload_migrado_v1(sobre["payload"])
    metadatos = {clave: sobre.get(clave) for clave in
                 ("fecha", "episodio", "nivel", "secreto", "dificultad",
                  "tiempo_campana_seg", "vida")}
    return sobre_v2(payload, metadatos)


def decodificar(texto):
    """Texto de archivo -> {"ok", "motivo", "payload", "metadatos",
    "save_version", "migrado_desde"}. Corrupto se rechaza con motivo
    exacto, nunca se inventan datos. Un v1 válido se migra en memoria
    (migrado_desde=1, save_version=2); re-guardarlo lo escribe v2."""
    if not isinstance(texto, str) or not texto.strip():
        return _resultado_error("json_corrupto")
    try:
        sobre = json.loads(texto)
    except (ValueError, RecursionError):
        return _resultado_error("json_corrupto")
    if not isinstance(sobre, dict) \
            or sobre.get("formato") != FORMATO_GUARDADO:
        return _resultado_error("formato_desconocido")
    version = sobre.get("save_version")
    if isinstance(version, bool) or not _es_numero(version) \
            or float(version) != math.floor(float(version)):
        return _resultado_error("formato_desconocido")
    version = int(version)
    if version > SAVE_VERSION:
        return _resultado_error("version_futura", version)
    if version < 1:
        return _resultado_error("version_no_soportada", version)
    if not isinstance(sobre.get("payload"), dict):
        return _resultado_error("payload_ausente", version)
    if version == 1:
        migrado = migrar_v1_a_v2(sobre)
        if not migrado:
            return _resultado_error("payload_invalido", version)
        payload = _payload_migrado_v1(sobre["payload"])
        return {"ok": True, "motivo": "", "payload": payload,
                "metadatos": migrado["metadatos"],
                "save_version": SAVE_VERSION, "migrado_desde": 1}
    checksum = sobre.get("checksum")
    if not isinstance(checksum, str) or not checksum:
        return _resultado_error("checksum_ausente", version)
    desempaquetado = desempaquetar_valor(sobre["payload"])
    if not desempaquetado["ok"] \
            or not isinstance(desempaquetado["valor"], dict):
        return _resultado_error("payload_invalido", version)
    payload = desempaquetado["valor"]
    if checksum_canonico(payload) != checksum.lower():
        return _resultado_error("checksum_no_coincide", version)
    return {"ok": True, "motivo": "", "payload": payload,
            "metadatos": metadatos_normalizados(sobre.get("metadatos")),
            "save_version": version, "migrado_desde": 0}


def metadatos_desde_texto(texto):
    """Solo metadatos + estado de integridad, sin entregar el payload
    (para listar ranuras). {"ok", "motivo", "metadatos",
    "save_version", "migrado_desde"}."""
    r = decodificar(texto)
    return {"ok": r["ok"], "motivo": r["motivo"],
            "metadatos": r["metadatos"],
            "save_version": r["save_version"],
            "migrado_desde": r["migrado_desde"]}


# ------------------------------------------------------------------ perfil

_ESTADISTICAS_ENTERAS = (
    "enemigos_eliminados", "muertes", "disparos", "impactos",
    "partidas_iniciadas", "niveles_superados",
)


def _id_nivel(episodio, nivel):
    return "e%dm%d" % (episodio, nivel)


def _id_secreto(episodio):
    return "e%dsecreto" % episodio


def _lista_ids_validos(valor, validos):
    salida = []
    if isinstance(valor, list):
        for item in valor:
            if item in validos and item not in salida:
                salida.append(item)
    return sorted(salida, key=validos.index)


def perfil_inicial():
    return {
        "episodios_desbloqueados": [1],
        "niveles_desbloqueados": ["e1m1"],
        "niveles_completados": [],
        "secretos_encontrados": [],
        "reliquias_campana": [],
        "campana_completada_en": [],
        "corona_desbloqueada": False,
        "ultima_dificultad": DIFICULTAD_DEFECTO,
        "estadisticas": dict(
            {"tiempo_total_seg": 0.0},
            **{clave: 0 for clave in _ESTADISTICAS_ENTERAS}),
    }


def normalizar_perfil(datos):
    """Perfil saneado con la forma exacta del esquema. Corona solo
    puede estar desbloqueada si la campaña consta completada en
    Verdugo (invariante del diseño §9); un perfil manipulado que la
    afirme sin Verdugo se corrige a False."""
    d = datos if isinstance(datos, dict) else {}
    inicial = perfil_inicial()
    episodios = []
    if isinstance(d.get("episodios_desbloqueados"), list):
        for e in d["episodios_desbloqueados"]:
            if _es_numero(e) and float(e) == math.floor(float(e)) \
                    and 1 <= int(e) <= EPISODIOS \
                    and int(e) not in episodios:
                episodios.append(int(e))
    if 1 not in episodios:
        episodios.append(1)
    ids_nivel = [_id_nivel(e, n) for e in range(1, EPISODIOS + 1)
                 for n in range(1, NIVELES_POR_EPISODIO + 1)]
    niveles = _lista_ids_validos(d.get("niveles_desbloqueados"),
                                  ids_nivel)
    if "e1m1" not in niveles:
        niveles.insert(0, "e1m1")
    completados = _lista_ids_validos(d.get("niveles_completados"),
                                      ids_nivel)
    secretos = _lista_ids_validos(
        d.get("secretos_encontrados"),
        [_id_secreto(e) for e in range(1, EPISODIOS + 1)])
    reliquias = _lista_ids_validos(d.get("reliquias_campana"),
                                    list(RELIQUIAS_CAMPANA))
    campana = _lista_ids_validos(d.get("campana_completada_en"),
                                  list(DIFICULTADES))
    ultima = d.get("ultima_dificultad")
    estadisticas_in = d.get("estadisticas") \
        if isinstance(d.get("estadisticas"), dict) else {}
    estadisticas = {
        "tiempo_total_seg": _float_en_rango(
            estadisticas_in.get("tiempo_total_seg"), 0.0, 1e12, 0.0),
    }
    for clave in _ESTADISTICAS_ENTERAS:
        estadisticas[clave] = _entero_en_rango(
            estadisticas_in.get(clave), 0, 2 ** 31 - 1, 0)
    return {
        "episodios_desbloqueados": sorted(episodios),
        "niveles_desbloqueados": niveles,
        "niveles_completados": completados,
        "secretos_encontrados": secretos,
        "reliquias_campana": reliquias,
        "campana_completada_en": campana,
        "corona_desbloqueada": bool(d.get("corona_desbloqueada"))
        and "verdugo" in campana,
        "ultima_dificultad": ultima if ultima in DIFICULTADES
        else inicial["ultima_dificultad"],
        "estadisticas": estadisticas,
    }


def dificultad_disponible(perfil, dificultad):
    """Corona solo si está desbloqueada; desconocida -> False."""
    if dificultad not in DIFICULTADES:
        return False
    if dificultad == "corona":
        return normalizar_perfil(perfil)["corona_desbloqueada"]
    return True


def registrar_fin_campana(perfil, dificultad):
    """Marca la campaña completada en esa dificultad. Solo completar
    en Verdugo desbloquea Corona (diseño §9). Devuelve perfil nuevo."""
    salida = normalizar_perfil(perfil)
    if dificultad not in DIFICULTADES:
        return salida
    if dificultad not in salida["campana_completada_en"]:
        salida["campana_completada_en"].append(dificultad)
        salida["campana_completada_en"].sort(key=DIFICULTADES.index)
    if dificultad == "verdugo":
        salida["corona_desbloqueada"] = True
    return normalizar_perfil(salida)


def registrar_nivel_completado(perfil, episodio, nivel,
                               dificultad=DIFICULTAD_DEFECTO):
    """Completa un nivel: lo marca, desbloquea el siguiente (o el
    primer nivel del episodio siguiente tras el jefe) y, si es e4m5,
    registra el fin de campaña en esa dificultad. Episodio/nivel
    inválidos -> perfil normalizado sin cambios. Perfil nuevo."""
    salida = normalizar_perfil(perfil)
    if isinstance(episodio, bool) or isinstance(nivel, bool) \
            or not _es_numero(episodio) or not _es_numero(nivel):
        return salida
    episodio, nivel = int(episodio), int(nivel)
    if not (1 <= episodio <= EPISODIOS
            and 1 <= nivel <= NIVELES_POR_EPISODIO):
        return salida
    if dificultad in DIFICULTADES:
        salida["ultima_dificultad"] = dificultad
    actual = _id_nivel(episodio, nivel)
    for clave, valor in (("niveles_desbloqueados", actual),
                         ("niveles_completados", actual)):
        if valor not in salida[clave]:
            salida[clave].append(valor)
    if episodio not in salida["episodios_desbloqueados"]:
        salida["episodios_desbloqueados"].append(episodio)
    if nivel < NIVELES_POR_EPISODIO:
        siguiente = _id_nivel(episodio, nivel + 1)
        if siguiente not in salida["niveles_desbloqueados"]:
            salida["niveles_desbloqueados"].append(siguiente)
    elif episodio < EPISODIOS:
        if episodio + 1 not in salida["episodios_desbloqueados"]:
            salida["episodios_desbloqueados"].append(episodio + 1)
        primero = _id_nivel(episodio + 1, 1)
        if primero not in salida["niveles_desbloqueados"]:
            salida["niveles_desbloqueados"].append(primero)
    salida["estadisticas"]["niveles_superados"] += 1
    salida = normalizar_perfil(salida)
    if episodio == EPISODIOS and nivel == NIVELES_POR_EPISODIO \
            and dificultad in DIFICULTADES:
        salida = registrar_fin_campana(salida, dificultad)
    return salida


def registrar_secreto_encontrado(perfil, episodio):
    """Nivel secreto de un episodio encontrado (diseño §7: no bloquea
    ni desbloquea progreso de campaña). Perfil nuevo."""
    salida = normalizar_perfil(perfil)
    if isinstance(episodio, bool) or not _es_numero(episodio):
        return salida
    episodio = int(episodio)
    if 1 <= episodio <= EPISODIOS:
        secreto = _id_secreto(episodio)
        if secreto not in salida["secretos_encontrados"]:
            salida["secretos_encontrados"].append(secreto)
    return normalizar_perfil(salida)


def registrar_reliquia_campana(perfil, reliquia_id):
    """Reliquia permanente de campaña obtenida; id desconocido se
    ignora. Perfil nuevo."""
    salida = normalizar_perfil(perfil)
    if reliquia_id in RELIQUIAS_CAMPANA \
            and reliquia_id not in salida["reliquias_campana"]:
        salida["reliquias_campana"].append(reliquia_id)
    return normalizar_perfil(salida)


def registrar_estadisticas(perfil, delta):
    """Suma un delta de estadísticas (claves conocidas, valores
    negativos se ignoran). Perfil nuevo."""
    salida = normalizar_perfil(perfil)
    if isinstance(delta, dict):
        tiempo = delta.get("tiempo_total_seg")
        if _es_numero(tiempo) and math.isfinite(float(tiempo)) \
                and float(tiempo) > 0:
            salida["estadisticas"]["tiempo_total_seg"] += float(tiempo)
        for clave in _ESTADISTICAS_ENTERAS:
            valor = delta.get(clave)
            if _es_numero(valor) and math.isfinite(float(valor)) \
                    and float(valor) > 0:
                salida["estadisticas"][clave] += int(valor)
    return normalizar_perfil(salida)


# ----------------------------------------------------------------- ajustes

# clave -> (sección ConfigFile, default, mínimo, máximo)
_AJUSTES_NUMERICOS = {
    "volumen_musica": ("audio", 0.8, 0.0, 1.0),
    "volumen_efectos": ("audio", 1.0, 0.0, 1.0),
    "volumen_ambiente": ("audio", 0.8, 0.0, 1.0),
    "volumen_interfaz": ("audio", 0.7, 0.0, 1.0),
    "sensibilidad_raton": ("controles", 1.0, 0.1, 3.0),
    "sacudida_camara": ("accesibilidad", 1.0, 0.0, 1.0),
    "escala_ui": ("interfaz", 1.0, 0.75, 1.5),
}
_AJUSTES_BOOLEANOS = {
    "silencio_general": ("audio", False),
    "invertir_y": ("controles", False),
    "bobbing": ("accesibilidad", True),
}
CALIDADES = ("baja", "media", "alta", "ultra")
CALIDAD_DEFECTO = "alta"


def ajustes_por_defecto():
    salida = {clave: spec[1]
              for clave, spec in _AJUSTES_NUMERICOS.items()}
    salida.update({clave: spec[1]
                   for clave, spec in _AJUSTES_BOOLEANOS.items()})
    salida["calidad"] = CALIDAD_DEFECTO
    return salida


def normalizar_ajustes(ajustes):
    """Ajustes saneados: fuera de rango se recorta, tipo incorrecto o
    clave ausente -> default, claves desconocidas fuera."""
    a = ajustes if isinstance(ajustes, dict) else {}
    salida = {}
    for clave, (_seccion, defecto, minimo, maximo) \
            in _AJUSTES_NUMERICOS.items():
        salida[clave] = _float_en_rango(a.get(clave), minimo, maximo,
                                        defecto)
    for clave, (_seccion, defecto) in _AJUSTES_BOOLEANOS.items():
        valor = a.get(clave)
        salida[clave] = valor if isinstance(valor, bool) else defecto
    calidad = a.get("calidad")
    salida["calidad"] = calidad if calidad in CALIDADES \
        else CALIDAD_DEFECTO
    return salida


def _ajustes_a_cfg(ajustes):
    """Texto ConfigFile ([seccion] clave=valor) de ajustes saneados."""
    a = normalizar_ajustes(ajustes)
    secciones = {}
    for clave, (seccion, *_resto) in _AJUSTES_NUMERICOS.items():
        secciones.setdefault(seccion, []).append(
            "%s=%s" % (clave, _decimal_texto(a[clave])))
    for clave, (seccion, _defecto) in _AJUSTES_BOOLEANOS.items():
        secciones.setdefault(seccion, []).append(
            "%s=%s" % (clave, "true" if a[clave] else "false"))
    secciones.setdefault("rendimiento", []).append(
        'calidad="%s"' % a["calidad"])
    lineas = []
    for seccion in ("audio", "controles", "accesibilidad", "interfaz",
                    "rendimiento"):
        if seccion in secciones:
            lineas.append("[%s]" % seccion)
            lineas.extend(sorted(secciones[seccion]))
            lineas.append("")
    return "\n".join(lineas)


def _ajustes_desde_cfg(texto):
    """Parseo mínimo del formato ConfigFile. Devuelve dict plano sin
    sanear, o None si el texto no es interpretable."""
    salida = {}
    seccion = None
    for linea in texto.splitlines():
        linea = linea.strip()
        if not linea or linea.startswith(";"):
            continue
        if linea.startswith("[") and linea.endswith("]"):
            seccion = linea[1:-1].strip()
            continue
        if seccion is None or "=" not in linea:
            return None
        clave, _sep, valor = linea.partition("=")
        clave, valor = clave.strip(), valor.strip()
        if valor in ("true", "false"):
            salida[clave] = valor == "true"
        elif len(valor) >= 2 and valor[0] == '"' and valor[-1] == '"':
            salida[clave] = valor[1:-1]
        else:
            try:
                salida[clave] = float(valor)
            except ValueError:
                return None
    return salida


# ------------------------------------------------------------------ gestor

RANURAS_MANUALES = ("ranura_1", "ranura_2", "ranura_3")
RANURA_AUTOGUARDADO = "autoguardado"
RANURAS = RANURAS_MANUALES + (RANURA_AUTOGUARDADO,)


class GestorGuardado:
    """Espejo de SaveManager (save_manager.gd): 3 ranuras manuales +
    autoguardado en un directorio, escritura atómica .tmp con
    rotación .bak, perfil de campaña y ajustes. En GDScript el
    directorio es user://saves/ y los ajustes user://settings.cfg;
    aquí rutas del sistema de archivos para poder probarlo."""

    def __init__(self, directorio, ruta_ajustes=None):
        self.directorio = Path(directorio)
        self.ruta_ajustes = Path(ruta_ajustes) if ruta_ajustes \
            else self.directorio.parent / "settings.cfg"
        self.perfil_actual = {}

    # -- rutas y escritura atómica ------------------------------------
    def _ruta_ranura(self, ranura):
        return self.directorio / (ranura + ".json")

    def _ruta_perfil(self):
        return self.directorio / "perfil.json"

    @staticmethod
    def _escribir_atomico(ruta, texto, rotar_respaldo=True):
        """Escribe ruta.tmp, rota el principal anterior a .bak y
        renombra. Con rotar_respaldo=False el principal se sustituye
        sin tocar el .bak: guardar sobre un principal corrupto no debe
        destruir el último respaldo bueno. {"ok", "motivo"}; motivos:
        directorio_no_creado, error_escritura, error_renombrado."""
        try:
            ruta.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            return {"ok": False, "motivo": "directorio_no_creado"}
        temporal = ruta.with_name(ruta.name + ".tmp")
        respaldo = ruta.with_name(ruta.name + ".bak")
        try:
            with open(temporal, "w", encoding="utf-8", newline="\n") as f:
                f.write(texto)
                f.flush()
                os.fsync(f.fileno())
        except OSError:
            return {"ok": False, "motivo": "error_escritura"}
        try:
            if rotar_respaldo and ruta.exists():
                os.replace(ruta, respaldo)
            os.replace(temporal, ruta)
        except OSError:
            if not ruta.exists() and respaldo.exists():
                try:
                    os.replace(respaldo, ruta)
                except OSError:
                    pass
            return {"ok": False, "motivo": "error_renombrado"}
        return {"ok": True, "motivo": ""}

    @staticmethod
    def _leer(ruta):
        try:
            return ruta.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None

    # -- ranuras --------------------------------------------------------
    def guardar(self, ranura, payload, metadatos=None):
        """{"ok", "motivo", "ranura", "metadatos"}. Si metadatos no
        trae fecha, se sella con la hora local ISO."""
        if ranura not in RANURAS:
            return {"ok": False, "motivo": "ranura_invalida",
                    "ranura": ranura, "metadatos": {}}
        m = dict(metadatos) if isinstance(metadatos, dict) else {}
        if not m.get("fecha"):
            m["fecha"] = datetime.now().isoformat(timespec="seconds")
        texto = codificar(payload, m)
        if not texto:
            return {"ok": False, "motivo": "payload_invalido",
                    "ranura": ranura, "metadatos": {}}
        ruta = self._ruta_ranura(ranura)
        anterior = self._leer(ruta)
        rotar = anterior is not None and decodificar(anterior)["ok"]
        r = self._escribir_atomico(ruta, texto, rotar_respaldo=rotar)
        return {"ok": r["ok"], "motivo": r["motivo"], "ranura": ranura,
                "metadatos": metadatos_normalizados(m) if r["ok"]
                else {}}

    def autoguardar(self, payload, metadatos=None):
        return self.guardar(RANURA_AUTOGUARDADO, payload, metadatos)

    def cargar(self, ranura):
        """{"ok", "motivo", "ranura", "payload", "metadatos",
        "save_version", "migrado_desde", "origen", "motivo_principal",
        "motivo_respaldo"}. Si el principal falla y el .bak carga,
        ok=True con origen="respaldo" (anunciable a la UI) y
        motivo_principal con la causa."""
        base = {"ok": False, "motivo": "", "ranura": ranura,
                "payload": {}, "metadatos": {}, "save_version": 0,
                "migrado_desde": 0, "origen": "",
                "motivo_principal": "", "motivo_respaldo": ""}
        if ranura not in RANURAS:
            base["motivo"] = "ranura_invalida"
            return base
        ruta = self._ruta_ranura(ranura)
        respaldo = ruta.with_name(ruta.name + ".bak")
        texto = self._leer(ruta)
        if texto is not None:
            r = decodificar(texto)
            if r["ok"]:
                base.update(r, origen="principal")
                return base
            base["motivo_principal"] = r["motivo"]
        else:
            base["motivo_principal"] = "sin_guardado" \
                if not ruta.exists() else "error_lectura"
        texto_bak = self._leer(respaldo)
        if texto_bak is not None:
            r = decodificar(texto_bak)
            if r["ok"]:
                base.update(r, origen="respaldo")
                return base
            base["motivo_respaldo"] = r["motivo"]
        else:
            base["motivo_respaldo"] = "sin_guardado" \
                if not respaldo.exists() else "error_lectura"
        base["motivo"] = base["motivo_principal"]
        return base

    def listar_ranuras(self):
        """Una entrada por ranura (3 manuales + autoguardado) con
        metadatos sin entregar el payload. estado: "vacia", "ok",
        "recuperable" (principal mal, respaldo bien: metadatos del
        respaldo) o "corrupta"."""
        salida = []
        for ranura in RANURAS:
            ruta = self._ruta_ranura(ranura)
            respaldo = ruta.with_name(ruta.name + ".bak")
            entrada = {"ranura": ranura,
                       "es_autoguardado": ranura == RANURA_AUTOGUARDADO,
                       "existe": False, "estado": "vacia", "motivo": "",
                       "metadatos": {}, "save_version": 0,
                       "tiene_respaldo": respaldo.exists()}
            texto = self._leer(ruta)
            if texto is not None:
                entrada["existe"] = True
                r = metadatos_desde_texto(texto)
                if r["ok"]:
                    entrada.update(estado="ok", metadatos=r["metadatos"],
                                   save_version=r["save_version"])
                    salida.append(entrada)
                    continue
                entrada["motivo"] = r["motivo"]
                entrada["estado"] = "corrupta"
            texto_bak = self._leer(respaldo)
            if texto_bak is not None:
                r = metadatos_desde_texto(texto_bak)
                if r["ok"]:
                    entrada.update(existe=True, estado="recuperable",
                                   metadatos=r["metadatos"],
                                   save_version=r["save_version"])
            salida.append(entrada)
        return salida

    def borrar(self, ranura, confirmado=False):
        """La confirmación es de la UI: sin confirmado=True no borra
        (motivo confirmacion_requerida). Borra principal, .bak y .tmp."""
        if ranura not in RANURAS:
            return {"ok": False, "motivo": "ranura_invalida",
                    "ranura": ranura}
        if not confirmado:
            return {"ok": False, "motivo": "confirmacion_requerida",
                    "ranura": ranura}
        ruta = self._ruta_ranura(ranura)
        existia = False
        for sufijo in ("", ".bak", ".tmp"):
            objetivo = ruta.with_name(ruta.name + sufijo)
            if objetivo.exists():
                existia = True
                try:
                    objetivo.unlink()
                except OSError:
                    return {"ok": False, "motivo": "error_escritura",
                            "ranura": ranura}
        if not existia:
            return {"ok": False, "motivo": "sin_guardado",
                    "ranura": ranura}
        return {"ok": True, "motivo": "", "ranura": ranura}

    # -- perfil ---------------------------------------------------------
    def _texto_perfil(self, perfil):
        datos = normalizar_perfil(perfil)
        empaquetado = empaquetar_valor(datos)
        sobre = {"formato": FORMATO_PERFIL,
                 "perfil_version": PERFIL_VERSION,
                 "checksum": checksum_canonico(datos),
                 "datos": empaquetado["valor"]}
        return serializar_sobre(sobre)

    def _perfil_desde_texto(self, texto):
        try:
            sobre = json.loads(texto)
        except (ValueError, RecursionError):
            return {"ok": False, "motivo": "json_corrupto",
                    "perfil": {}}
        if not isinstance(sobre, dict) \
                or sobre.get("formato") != FORMATO_PERFIL:
            return {"ok": False, "motivo": "formato_desconocido",
                    "perfil": {}}
        version = sobre.get("perfil_version")
        if isinstance(version, bool) or not _es_numero(version):
            return {"ok": False, "motivo": "formato_desconocido",
                    "perfil": {}}
        if int(version) > PERFIL_VERSION:
            return {"ok": False, "motivo": "version_futura",
                    "perfil": {}}
        if int(version) < 1:
            return {"ok": False, "motivo": "version_no_soportada",
                    "perfil": {}}
        if not isinstance(sobre.get("datos"), dict):
            return {"ok": False, "motivo": "payload_ausente",
                    "perfil": {}}
        if not isinstance(sobre.get("checksum"), str) \
                or not sobre["checksum"]:
            return {"ok": False, "motivo": "checksum_ausente",
                    "perfil": {}}
        desempaquetado = desempaquetar_valor(sobre["datos"])
        if not desempaquetado["ok"]:
            return {"ok": False, "motivo": "payload_invalido",
                    "perfil": {}}
        if checksum_canonico(desempaquetado["valor"]) \
                != sobre["checksum"].lower():
            return {"ok": False, "motivo": "checksum_no_coincide",
                    "perfil": {}}
        return {"ok": True, "motivo": "",
                "perfil": normalizar_perfil(desempaquetado["valor"])}

    def cargar_perfil(self):
        """{"ok", "motivo", "perfil", "origen"}; origen principal /
        respaldo / nuevo (sin archivo: perfil inicial, ok=True). Si
        principal y respaldo están corruptos, ok=False con el perfil
        inicial para poder seguir, sin tocar los archivos."""
        ruta = self._ruta_perfil()
        respaldo = ruta.with_name(ruta.name + ".bak")
        motivo_principal = "sin_guardado"
        texto = self._leer(ruta)
        if texto is not None:
            r = self._perfil_desde_texto(texto)
            if r["ok"]:
                self.perfil_actual = r["perfil"]
                return {"ok": True, "motivo": "", "perfil": r["perfil"],
                        "origen": "principal"}
            motivo_principal = r["motivo"]
        texto_bak = self._leer(respaldo)
        if texto_bak is not None:
            r = self._perfil_desde_texto(texto_bak)
            if r["ok"]:
                self.perfil_actual = r["perfil"]
                return {"ok": True, "motivo": motivo_principal,
                        "perfil": r["perfil"], "origen": "respaldo"}
            motivo_principal = motivo_principal \
                if texto is not None else r["motivo"]
        if texto is None and texto_bak is None \
                and not ruta.exists() and not respaldo.exists():
            self.perfil_actual = perfil_inicial()
            return {"ok": True, "motivo": "",
                    "perfil": self.perfil_actual, "origen": "nuevo"}
        self.perfil_actual = perfil_inicial()
        return {"ok": False, "motivo": motivo_principal,
                "perfil": self.perfil_actual, "origen": ""}

    def guardar_perfil(self, perfil):
        datos = normalizar_perfil(perfil)
        ruta = self._ruta_perfil()
        anterior = self._leer(ruta)
        rotar = anterior is not None \
            and self._perfil_desde_texto(anterior)["ok"]
        r = self._escribir_atomico(ruta, self._texto_perfil(datos),
                                   rotar_respaldo=rotar)
        if r["ok"]:
            self.perfil_actual = datos
        return {"ok": r["ok"], "motivo": r["motivo"], "perfil": datos}

    def _aplicar_registro(self, nuevo_perfil):
        antes = normalizar_perfil(self.perfil_actual) \
            if self.perfil_actual else self.cargar_perfil()["perfil"]
        corona_antes = antes["corona_desbloqueada"]
        r = self.guardar_perfil(nuevo_perfil)
        r["corona_recien_desbloqueada"] = bool(
            r["ok"] and r["perfil"]["corona_desbloqueada"]
            and not corona_antes)
        return r

    def _perfil_base(self):
        if not self.perfil_actual:
            self.cargar_perfil()
        return self.perfil_actual

    def registrar_nivel_completado(self, episodio, nivel,
                                   dificultad=DIFICULTAD_DEFECTO):
        """Aplica al perfil en memoria y lo persiste.
        {"ok", "motivo", "perfil", "corona_recien_desbloqueada"}."""
        return self._aplicar_registro(registrar_nivel_completado(
            self._perfil_base(), episodio, nivel, dificultad))

    def registrar_secreto_encontrado(self, episodio):
        return self._aplicar_registro(registrar_secreto_encontrado(
            self._perfil_base(), episodio))

    def registrar_reliquia_campana(self, reliquia_id):
        return self._aplicar_registro(registrar_reliquia_campana(
            self._perfil_base(), reliquia_id))

    def registrar_estadisticas(self, delta):
        return self._aplicar_registro(registrar_estadisticas(
            self._perfil_base(), delta))

    # -- ajustes --------------------------------------------------------
    def cargar_ajustes(self):
        """{"ok", "motivo", "ajustes", "origen"}; sin archivo ->
        defaults (origen defecto, ok=True); cfg corrupto -> defaults
        con ok=False y motivo ajustes_corruptos."""
        texto = self._leer(self.ruta_ajustes)
        if texto is None:
            if not self.ruta_ajustes.exists():
                return {"ok": True, "motivo": "",
                        "ajustes": ajustes_por_defecto(),
                        "origen": "defecto"}
            return {"ok": False, "motivo": "error_lectura",
                    "ajustes": ajustes_por_defecto(),
                    "origen": "defecto"}
        crudos = _ajustes_desde_cfg(texto)
        if crudos is None:
            return {"ok": False, "motivo": "ajustes_corruptos",
                    "ajustes": ajustes_por_defecto(),
                    "origen": "defecto"}
        return {"ok": True, "motivo": "",
                "ajustes": normalizar_ajustes(crudos),
                "origen": "archivo"}

    def guardar_ajustes(self, ajustes):
        saneados = normalizar_ajustes(ajustes)
        r = self._escribir_atomico(self.ruta_ajustes,
                                   _ajustes_a_cfg(saneados))
        # El .bak de ajustes no se usa al cargar; se retira para no
        # dejar un settings.cfg.bak huérfano junto al cfg.
        respaldo = self.ruta_ajustes.with_name(
            self.ruta_ajustes.name + ".bak")
        if r["ok"] and respaldo.exists():
            try:
                respaldo.unlink()
            except OSError:
                pass
        return {"ok": r["ok"], "motivo": r["motivo"],
                "ajustes": saneados}
