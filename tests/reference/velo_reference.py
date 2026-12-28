"""Espejo Python de la lógica pura de VELO DE CENIZA (Fase 1).

Replica exacta de las constantes y algoritmos de los GDScript puros:
formato de nivel, cargador/validador, compilador (alcanzabilidad, fugas,
sigilos, navegación, visibilidad, mallas), geometría, colisión círculo
contra linedefs, movimiento del jugador a tick fijo y puerta básica.

Convenciones (docs/01 y 02): 1 unidad = 1 m; plano del mapa (x este,
y norte); ángulo en grados, 0 = +x, 90 = +y, antihorario. En Godot 3D:
pos3d = (x, altura, -y). Lado derecho de una linedef = sector a la
derecha de v1->v2. Polígonos de sector antihorarios (interior a la
izquierda de cada arista dirigida).
"""
import math

# --- Constantes espejadas (src/core/constants.gd) ---
TICK_RATE = 60
DT = 1.0 / 60.0
PLAYER_RADIUS = 0.35
PLAYER_HEIGHT = 1.8
EYE_HEIGHT = 1.62
MAX_SPEED_FORWARD = 7.5
MAX_SPEED_LATERAL = 5.5
ACCEL_RATE_GROUND = 10.0
ACCEL_RATE_AIR = 1.5
STEP_HEIGHT = 0.55
GRAVITY = 22.0
JUMP_HEIGHT = 0.9
JUMP_VELOCITY = 6.47  # calibrada: ápice discreto a 60 Hz = 0,9 m
DOOR_SPEED = 1.2          # m/s de techo de puerta
DOOR_OPEN_TIME = 4.0      # s abierta antes de cerrar
USE_RANGE = 1.6           # m para usar puerta
NAV_CELL = 0.5            # m por celda de navegación
TEXTURE_WORLD_SIZE = 2.0  # m por repetición de textura

FORMATO_NIVEL = "velo-de-ceniza-nivel"
VERSION_NIVEL = 1

BANDERAS = ("solida", "dos_lados", "bloquea_enemigos",
            "bloquea_proyectiles", "bloquea_paso", "secreta",
            "no_visible_automapa")
ESPECIALES_LINEDEF = ("", "puerta", "puerta_sigilo", "puerta_cierre",
                      "ascensor", "plataforma", "techo_trampa",
                      "teletransporte", "interruptor", "pared_secreta",
                      "salida", "salida_secreta")
ESPECIALES_SECTOR = ("", "dano_5", "dano_10", "dano_20", "secreto",
                     "luz_parpadeante", "luz_pulsante", "puerta")
TIPOS_COSA = ("inicio_jugador", "antorcha", "destino_teletransporte",
              "sigilo_brasa", "sigilo_velo",
              "sigilo_ceniza", "cristal", "municion", "vida", "decoracion",
              "enemigo_acolito", "enemigo_brumol", "enemigo_sombraulla",
              "enemigo_centinela", "enemigo_arana",
              "enemigo_cantor", "enemigo_cuervo", "enemigo_verdugo",
              "jefe_portero", "jefe_madre_aranas",
              "jefe_cantor_mayor", "jefe_vharok_heraldo", "arma_escopeta", "arma_ballesta",
              "arma_cetro", "arma_incensario", "arma_canon",
              "municion_cartuchos", "municion_virotes",
              "municion_cristales", "municion_aceite",
              "municion_nucleos", "armadura_cuero", "armadura_placas")
TEXTURAS = ("piedra_catedral", "muro_oscuro", "suelo_losa", "techo_boveda",
            "madera_oscura", "hierro_herrajes", "puerta_piedra",
            "vitral_luz", "suelo_ceniza", "marmol_agrietado",
            "runas_sigilo", "cristal_morado")
SIGILOS = ("brasa", "velo", "ceniza")

# Especiales de nivel (Fase 3), espejadas en constants.gd
ASCENSOR_SPEED = 1.0        # m/s del suelo de un ascensor
PLATAFORMA_SPEED = 0.8      # m/s de plataforma en ciclo continuo
PLATAFORMA_PAUSA = 1.0      # s de pausa en cada extremo
TECHO_TRAMPA_SPEED = 2.5    # m/s al bajar el techo trampa
TECHO_TRAMPA_SUBIDA = 1.4   # m/s al recuperarse
TECHO_TRAMPA_PAUSA = 1.0    # s abajo antes de subir
DANO_APLASTAMIENTO = 10.0   # por segundo bajo un techo trampa
PUERTA_CIERRE_TIEMPO = 1.2  # s abierta la puerta que cierra tras cruzar
ESPECIALES_MOVIL = ("ascensor", "plataforma", "techo_trampa",
                    "interruptor")


class ErrorNivel(Exception):
    """Rechazo de nivel con motivo exacto (código estable)."""
    def __init__(self, codigo, detalle=""):
        super().__init__(codigo + (": " + detalle if detalle else ""))
        self.codigo = codigo
        self.detalle = detalle


# --- Geometría básica ---
def area_firmada(poli):
    s = 0.0
    for i in range(len(poli)):
        x1, y1 = poli[i]
        x2, y2 = poli[(i + 1) % len(poli)]
        s += x1 * y2 - x2 * y1
    return s / 2.0


def punto_en_poligono(p, poli):
    """Ray casting par-impar. Borde cuenta como dentro (eps)."""
    x, y = p
    dentro = False
    n = len(poli)
    for i in range(n):
        x1, y1 = poli[i]
        x2, y2 = poli[(i + 1) % n]
        if distancia_punto_segmento(p, (x1, y1), (x2, y2)) < 1e-9:
            return True
        if (y1 > y) != (y2 > y):
            xin = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if xin > x:
                dentro = not dentro
    return dentro


def distancia_punto_segmento(p, a, b):
    px, py = p; ax, ay = a; bx, by = b
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 == 0.0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def punto_mas_cercano_segmento(p, a, b):
    px, py = p; ax, ay = a; bx, by = b
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 == 0.0:
        return a
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return (ax + t * dx, ay + t * dy)


def segmentos_se_cruzan(a, b, c, d):
    def cruz(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    d1 = cruz(c, d, a); d2 = cruz(c, d, b)
    d3 = cruz(a, b, c); d4 = cruz(a, b, d)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))


def _en_triangulo(p, a, b, c):
    def cruz(o, q, r):
        return (q[0] - o[0]) * (r[1] - o[1]) - (q[1] - o[1]) * (r[0] - o[0])
    d1 = cruz(a, b, p); d2 = cruz(b, c, p); d3 = cruz(c, a, p)
    neg = (d1 < -1e-12) or (d2 < -1e-12) or (d3 < -1e-12)
    pos = (d1 > 1e-12) or (d2 > 1e-12) or (d3 > 1e-12)
    return not (neg and pos)


def triangular(exterior, huecos=()):
    """Ear clipping con huecos por puente. exterior CCW, huecos CW.
    Devuelve lista de triángulos (índices sobre la lista de puntos
    devuelta) y la lista de puntos."""
    puntos = list(exterior)
    poli = list(range(len(exterior)))
    for hueco in huecos:
        base = len(puntos)
        puntos.extend(hueco)
        idx_hueco = list(range(base, base + len(hueco)))
        # vértice del hueco más a la derecha
        hi = max(idx_hueco, key=lambda i: puntos[i][0])
        # vértice visible del polígono actual: el más cercano cuyo puente
        # no cruce aristas y cuyo punto medio caiga dentro
        mejor = None; mejor_d = None
        for pi in poli:
            a, b = puntos[hi], puntos[pi]
            if a == b:
                continue
            cruza = False
            for k in range(len(poli)):
                c = puntos[poli[k]]; d = puntos[poli[(k + 1) % len(poli)]]
                if c in (a, b) or d in (a, b):
                    continue
                if segmentos_se_cruzan(a, b, c, d):
                    cruza = True; break
            if cruza:
                continue
            medio = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
            if not punto_en_poligono(medio, [puntos[i] for i in poli]):
                continue
            dist = math.hypot(a[0] - b[0], a[1] - b[1])
            if mejor_d is None or dist < mejor_d:
                mejor, mejor_d = pi, dist
        if mejor is None:
            raise ErrorNivel("triangulacion_fallida", "hueco sin puente")
        # insertar hueco tras el vértice puente, cerrando el puente
        pos = poli.index(mejor)
        orden = []
        i = idx_hueco.index(hi)
        for k in range(len(idx_hueco)):
            orden.append(idx_hueco[(i + k) % len(idx_hueco)])
        poli = poli[:pos + 1] + orden + [hi, mejor] + poli[pos + 1:]

    tris = []
    trabajo = list(poli)
    guardia = 0
    while len(trabajo) > 3:
        guardia += 1
        if guardia > 10000:
            raise ErrorNivel("triangulacion_fallida", "sin orejas")
        cortada = False
        for i in range(len(trabajo)):
            ia = trabajo[i - 1]; ib = trabajo[i]
            ic = trabajo[(i + 1) % len(trabajo)]
            a, b, c = puntos[ia], puntos[ib], puntos[ic]
            cruz = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if cruz <= 1e-12:
                continue
            ok = True
            for j in trabajo:
                if j in (ia, ib, ic):
                    continue
                if puntos[j] in (a, b, c):
                    continue
                if _en_triangulo(puntos[j], a, b, c):
                    ok = False; break
            if not ok:
                continue
            tris.append((ia, ib, ic))
            del trabajo[i]
            cortada = True
            break
        if not cortada:
            raise ErrorNivel("triangulacion_fallida", "polígono no simple")
    tris.append((trabajo[0], trabajo[1], trabajo[2]))
    return puntos, tris


# --- Cargador del formato de nivel v1 ---
def _exigir(cond, codigo, detalle=""):
    if not cond:
        raise ErrorNivel(codigo, detalle)


def cargar_nivel(datos):
    """Valida el dict JSON y devuelve el nivel normalizado.
    Rechaza con ErrorNivel(codigo exacto)."""
    _exigir(isinstance(datos, dict), "formato_invalido", "raíz no es objeto")
    _exigir(datos.get("formato") == FORMATO_NIVEL, "formato_invalido",
            str(datos.get("formato")))
    _exigir(datos.get("version") == VERSION_NIVEL, "version_no_soportada",
            str(datos.get("version")))
    for campo in ("nombre", "vertices", "linedefs", "sidedefs",
                  "sectores", "cosas"):
        _exigir(campo in datos, "campo_faltante", campo)
    vertices = []
    for i, v in enumerate(datos["vertices"]):
        _exigir(isinstance(v, (list, tuple)) and len(v) == 2
                and all(isinstance(c, (int, float)) for c in v),
                "vertice_invalido", str(i))
        vertices.append((float(v[0]), float(v[1])))
    _exigir(len(vertices) >= 3, "vertices_insuficientes")
    sectores = []
    for i, s in enumerate(datos["sectores"]):
        for campo in ("suelo", "techo", "tex_suelo", "tex_techo", "luz"):
            _exigir(campo in s, "campo_faltante", "sector %d %s" % (i, campo))
        _exigir(float(s["techo"]) > float(s["suelo"]),
                "sector_alturas_invalidas", str(i))
        _exigir(0 <= int(s["luz"]) <= 255, "luz_fuera_de_rango", str(i))
        for t in (s["tex_suelo"], s["tex_techo"]):
            _exigir(t in TEXTURAS, "textura_desconocida", str(t))
        esp = s.get("especial", "")
        _exigir(esp in ESPECIALES_SECTOR, "especial_sector_desconocido", esp)
        # Fase 3: rangos de movimiento opcionales (ascensor/plataforma/
        # techo trampa). Sin ellos el sector es fijo, como en Fase 1.
        suelo = float(s["suelo"]); techo = float(s["techo"])
        suelo_min = float(s.get("suelo_min", suelo))
        suelo_max = float(s.get("suelo_max", suelo))
        techo_min = float(s.get("techo_min", techo))
        _exigir(suelo_min <= suelo <= suelo_max,
                "sector_rango_suelo_invalido", str(i))
        _exigir(suelo <= techo_min <= techo,
                "sector_rango_techo_invalido", str(i))
        sectores.append({
            "suelo": suelo, "techo": techo,
            "tex_suelo": s["tex_suelo"], "tex_techo": s["tex_techo"],
            "luz": int(s["luz"]), "especial": esp,
            "tag": int(s.get("tag", 0)),
            "suelo_min": suelo_min, "suelo_max": suelo_max,
            "techo_min": techo_min})
    _exigir(len(sectores) >= 1, "sin_sectores")
    sidedefs = []
    for i, sd in enumerate(datos["sidedefs"]):
        _exigir("sector" in sd, "campo_faltante", "sidedef %d sector" % i)
        _exigir(0 <= int(sd["sector"]) < len(sectores),
                "sidedef_sector_invalido", str(i))
        for clave in ("tex_superior", "tex_media", "tex_inferior"):
            t = sd.get(clave, "")
            _exigir(t == "" or t in TEXTURAS, "textura_desconocida", str(t))
        off = sd.get("offset", [0, 0])
        sidedefs.append({
            "sector": int(sd["sector"]),
            "tex_superior": sd.get("tex_superior", ""),
            "tex_media": sd.get("tex_media", ""),
            "tex_inferior": sd.get("tex_inferior", ""),
            "offset": (float(off[0]), float(off[1]))})
    linedefs = []
    for i, ld in enumerate(datos["linedefs"]):
        for campo in ("v1", "v2", "banderas", "lado_derecho",
                      "lado_izquierdo"):
            _exigir(campo in ld, "campo_faltante", "linedef %d %s" % (i, campo))
        v1, v2 = int(ld["v1"]), int(ld["v2"])
        _exigir(0 <= v1 < len(vertices) and 0 <= v2 < len(vertices),
                "vertice_fuera_de_rango", str(i))
        _exigir(v1 != v2, "linedef_degenerada", str(i))
        banderas = list(ld["banderas"])
        for b in banderas:
            _exigir(b in BANDERAS, "bandera_desconocida", b)
        der, izq = int(ld["lado_derecho"]), int(ld["lado_izquierdo"])
        for lado in (der, izq):
            _exigir(lado == -1 or 0 <= lado < len(sidedefs),
                    "sidedef_fuera_de_rango", str(i))
        if "solida" in banderas:
            _exigir((der == -1) != (izq == -1), "linedef_lados_invalidos",
                    "solida %d" % i)
        if "dos_lados" in banderas:
            _exigir(der >= 0 and izq >= 0, "linedef_lados_invalidos",
                    "dos_lados %d" % i)
        _exigir(not ("solida" in banderas and "dos_lados" in banderas),
                "linedef_lados_invalidos", "ambas %d" % i)
        esp = ld.get("especial", "")
        _exigir(esp in ESPECIALES_LINEDEF, "especial_desconocido", esp)
        linedefs.append({
            "v1": v1, "v2": v2, "banderas": banderas, "especial": esp,
            "tag": int(ld.get("tag", 0)),
            "lado_derecho": der, "lado_izquierdo": izq})
    cosas = []
    inicios = 0
    for i, c in enumerate(datos["cosas"]):
        _exigir(c.get("tipo") in TIPOS_COSA, "cosa_tipo_desconocido",
                str(c.get("tipo")))
        pos = c.get("pos", [0, 0])
        cosas.append({"tipo": c["tipo"],
                      "pos": (float(pos[0]), float(pos[1])),
                      "angulo": float(c.get("angulo", 0)),
                      "dificultades": list(c.get("dificultades", []))})
        if c["tipo"] == "inicio_jugador":
            inicios += 1
    _exigir(inicios >= 1, "sin_inicio_jugador")
    _exigir(inicios == 1, "inicio_duplicado")
    return {"nombre": datos["nombre"],
            "episodio": int(datos.get("episodio", 0)),
            "nivel": int(datos.get("nivel", 0)),
            "secreto": bool(datos.get("secreto", False)),
            "vertices": vertices, "linedefs": linedefs,
            "sidedefs": sidedefs, "sectores": sectores, "cosas": cosas}


def _bucles_sector(nivel, indice_sector):
    """Aristas dirigidas (interior a la izquierda) del sector, encadenadas
    en bucles cerrados. Error sector_no_cerrado si no encadenan."""
    aristas = []
    for li, ld in enumerate(nivel["linedefs"]):
        for clave, invertida in (("lado_izquierdo", False),
                                 ("lado_derecho", True)):
            sd = ld[clave]
            if sd >= 0 and nivel["sidedefs"][sd]["sector"] == indice_sector:
                a = nivel["vertices"][ld["v2"] if invertida else ld["v1"]]
                b = nivel["vertices"][ld["v1"] if invertida else ld["v2"]]
                aristas.append((a, b))
    _exigir(aristas, "sector_sin_aristas", str(indice_sector))
    bucles = []
    restantes = list(aristas)
    while restantes:
        inicio, actual = restantes.pop(0)
        bucle = [inicio, actual]
        while actual != inicio:
            siguiente = None
            for k, (a, b) in enumerate(restantes):
                if a == actual:
                    siguiente = restantes.pop(k)
                    break
            _exigir(siguiente is not None, "sector_no_cerrado",
                    "sector %d" % indice_sector)
            actual = siguiente[1]
            if actual != inicio:
                bucle.append(actual)
        _exigir(len(bucle) >= 3, "sector_no_cerrado", str(indice_sector))
        bucles.append(bucle)
    return bucles


_CAJAS = {}


def _sector_en_punto(poligonos, p):
    """poligonos: lista por sector de bucles. Devuelve índice o -1.
    Si varios contienen el punto (no debería), el de menor área."""
    # la caché retiene la referencia: si no, Python reutiliza el id()
    # de una lista liberada y devuelve cajas de otro nivel
    entrada = _CAJAS.get(id(poligonos))
    cajas = entrada[1] if entrada is not None else None
    if cajas is None:
        cajas = []
        for bucles in poligonos:
            pts = [p for b in bucles for p in b]
            cajas.append((min(q[0] for q in pts), min(q[1] for q in pts),
                          max(q[0] for q in pts), max(q[1] for q in pts)))
        _CAJAS[id(poligonos)] = (poligonos, cajas)
    candidatos = []
    for i, bucles in enumerate(poligonos):
        c = cajas[i]
        if p[0] < c[0] or p[1] < c[1] or p[0] > c[2] or p[1] > c[3]:
            continue
        dentro = False
        for bucle in bucles:
            if punto_en_poligono(p, bucle):
                dentro = not dentro
        if dentro:
            candidatos.append(i)
    if not candidatos:
        return -1
    if len(candidatos) == 1:
        return candidatos[0]
    return min(candidatos, key=lambda i: abs(
        sum(area_firmada(b) for b in poligonos[i])))


def _adyacencias(nivel):
    """sector -> lista de (vecino, linedef) por linedefs dos_lados."""
    ady = [[] for _ in nivel["sectores"]]
    for li, ld in enumerate(nivel["linedefs"]):
        if "dos_lados" not in ld["banderas"]:
            continue
        a = nivel["sidedefs"][ld["lado_izquierdo"]]["sector"]
        b = nivel["sidedefs"][ld["lado_derecho"]]["sector"]
        ady[a].append((b, li))
        ady[b].append((a, li))
    return ady


def _apertura(nivel, ld):
    """(suelo_apertura, techo_apertura) de una linedef dos_lados."""
    sa = nivel["sectores"][nivel["sidedefs"][ld["lado_izquierdo"]]["sector"]]
    sb = nivel["sectores"][nivel["sidedefs"][ld["lado_derecho"]]["sector"]]
    return (max(sa["suelo"], sb["suelo"]), min(sa["techo"], sb["techo"]))


def _transitable(nivel, ld, sigilos):
    """¿Puede el jugador cruzar caminando (sin saltar) esta linedef?
    Fase 3: los sectores móviles cuentan con todo su rango de suelo
    (un ascensor conecta el piso bajo y el alto) y su techo máximo."""
    if "dos_lados" not in ld["banderas"] or \
            "bloquea_paso" in ld["banderas"]:
        return False
    sa = nivel["sectores"][nivel["sidedefs"][ld["lado_izquierdo"]]["sector"]]
    sb = nivel["sectores"][nivel["sidedefs"][ld["lado_derecho"]]["sector"]]
    techo = min(sa["techo"], sb["techo"])
    suelo = max(sa["suelo_min"], sb["suelo_min"])
    if techo - suelo < PLAYER_HEIGHT:
        return False
    # los rangos de suelo, expandidos por el escalón, deben tocarse
    if sa["suelo_max"] + STEP_HEIGHT < sb["suelo_min"]:
        return False
    if sb["suelo_max"] + STEP_HEIGHT < sa["suelo_min"]:
        return False
    if ld["especial"] == "puerta_sigilo":
        # el tag codifica el sigilo: 1 brasa, 2 velo, 3 ceniza
        necesario = SIGILOS[ld["tag"] - 1] if 1 <= ld["tag"] <= 3 else None
        return necesario in sigilos
    return True


def sectores_moviles(nivel):
    """Sectores que se mueven en juego: puertas (especial de sector) y
    destinos por tag de ascensor/plataforma/techo_trampa/interruptor.
    Devuelve {sector: tipo} con tipo puerta/ascensor/plataforma/
    techo_trampa/interruptor (el primero que lo reclame, en ese orden
    de prioridad: puerta manda sobre el resto)."""
    moviles = {}
    for ld in nivel["linedefs"]:
        if ld["especial"] in ESPECIALES_MOVIL and ld["tag"] != 0:
            for i, s in enumerate(nivel["sectores"]):
                if s["tag"] == ld["tag"] and i not in moviles:
                    moviles[i] = ld["especial"]
    for i, s in enumerate(nivel["sectores"]):
        if s["especial"] == "puerta":
            moviles[i] = "puerta"
    return moviles


def compilar_nivel(nivel):
    """Valida el nivel cargado y genera datos compilados:
    polígonos por sector, mallas (triángulos 3D con textura/uv/luz),
    navegación, visibilidad, alcanzabilidad. ErrorNivel con motivo."""
    poligonos = []
    for i in range(len(nivel["sectores"])):
        bucles = _bucles_sector(nivel, i)
        # exterior CCW (área positiva), huecos CW
        bucles.sort(key=lambda b: -abs(area_firmada(b)))
        for k, bucle in enumerate(bucles):
            area = area_firmada(bucle)
            if k == 0 and area < 0:
                bucles[k] = list(reversed(bucle))
            elif k > 0 and area > 0:
                bucles[k] = list(reversed(bucle))
        poligonos.append(bucles)
    # linedefs huérfanas: sidedef no referenciado o sector sin bucle
    usados = set()
    for ld in nivel["linedefs"]:
        for clave in ("lado_derecho", "lado_izquierdo"):
            if ld[clave] >= 0:
                _exigir(ld[clave] not in usados, "sidedef_repetido",
                        str(ld[clave]))
                usados.add(ld[clave])
    _exigir(len(usados) == len(nivel["sidedefs"]), "sidedef_huerfano")
    # cosas dentro de un sector
    sector_cosa = []
    for c in nivel["cosas"]:
        s = _sector_en_punto(poligonos, c["pos"])
        _exigir(s >= 0, "cosa_fuera_de_sector", c["tipo"])
        sector_cosa.append(s)
    inicio = next(c for c in nivel["cosas"]
                  if c["tipo"] == "inicio_jugador")
    sector_inicio = _sector_en_punto(poligonos, inicio["pos"])
    # Fase 3: especiales bien formados, con destino real
    moviles = sectores_moviles(nivel)
    for li, ld in enumerate(nivel["linedefs"]):
        esp = ld["especial"]
        if esp == "puerta_sigilo":
            _exigir(1 <= ld["tag"] <= 3, "sigilo_invalido", str(li))
        if esp == "pared_secreta":
            # panel secreto en la propia linedef (se abre al usar)
            _exigir("dos_lados" in ld["banderas"],
                    "especial_no_cruzable", "pared_secreta linedef %d" % li)
        if esp in ("puerta", "puerta_sigilo", "puerta_cierre"):
            junto_a_puerta = any(
                ld[clave] >= 0 and nivel["sectores"][
                    nivel["sidedefs"][ld[clave]]["sector"]]["especial"]
                == "puerta"
                for clave in ("lado_derecho", "lado_izquierdo"))
            _exigir(junto_a_puerta, "puerta_sin_sector", str(li))
        if esp in ESPECIALES_MOVIL:
            _exigir(ld["tag"] != 0 and any(
                s["tag"] == ld["tag"] for s in nivel["sectores"]),
                "especial_sin_destino", "%s linedef %d" % (esp, li))
        if esp in ("teletransporte", "techo_trampa"):
            _exigir("dos_lados" in ld["banderas"],
                    "especial_no_cruzable", "%s linedef %d" % (esp, li))
        if esp == "teletransporte":
            _exigir(ld["tag"] != 0 and any(
                c["tipo"] == "destino_teletransporte"
                and nivel["sectores"][s]["tag"] == ld["tag"]
                for c, s in zip(nivel["cosas"], sector_cosa)),
                "especial_sin_destino", "teletransporte linedef %d" % li)
    for i, tipo in moviles.items():
        s = nivel["sectores"][i]
        if tipo in ("ascensor", "plataforma"):
            _exigir(s["suelo_max"] > s["suelo_min"],
                    "movil_sin_rango", "sector %d" % i)
        if tipo == "techo_trampa":
            _exigir(s["techo_min"] < s["techo"],
                    "movil_sin_rango", "sector %d" % i)
    # alcanzabilidad con sigilos progresivos
    ady = _adyacencias(nivel)
    # teletransporte: arista desde sus sectores al sector destino
    for li, ld in enumerate(nivel["linedefs"]):
        if ld["especial"] != "teletransporte":
            continue
        destinos = [s for c, s in zip(nivel["cosas"], sector_cosa)
                    if c["tipo"] == "destino_teletransporte"
                    and nivel["sectores"][s]["tag"] == ld["tag"]]
        for clave in ("lado_derecho", "lado_izquierdo"):
            if ld[clave] >= 0:
                origen_s = nivel["sidedefs"][ld[clave]]["sector"]
                for d in destinos:
                    ady[origen_s].append((d, li))
    sigilos = set()
    alcanzables = {sector_inicio}
    cambio = True
    while cambio:
        cambio = False
        for s in list(alcanzables):
            for vecino, li in ady[s]:
                if vecino not in alcanzables and _transitable(
                        nivel, nivel["linedefs"][li], sigilos):
                    alcanzables.add(vecino); cambio = True
        for c, s in zip(nivel["cosas"], sector_cosa):
            if s in alcanzables and c["tipo"].startswith("sigilo_"):
                nombre = c["tipo"][len("sigilo_"):]
                if nombre not in sigilos:
                    sigilos.add(nombre); cambio = True
    # salida alcanzable (linedef especial salida/salida_secreta tocando
    # un sector alcanzable, o sector con especial de salida vía linedef)
    salidas = []
    for li, ld in enumerate(nivel["linedefs"]):
        if ld["especial"] in ("salida", "salida_secreta"):
            for clave in ("lado_derecho", "lado_izquierdo"):
                if ld[clave] >= 0:
                    s = nivel["sidedefs"][ld[clave]]["sector"]
                    if s in alcanzables:
                        salidas.append(li)
    _exigir(salidas, "salida_no_alcanzable")
    # sigilo tras su propia puerta: si una puerta de sigilo guarda el
    # único sigilo que pide, el sector tras ella queda inalcanzable y
    # la salida probablemente también; se reporta explícito
    for li, ld in enumerate(nivel["linedefs"]):
        if ld["especial"] == "puerta_sigilo" and 1 <= ld["tag"] <= 3:
            nombre = SIGILOS[ld["tag"] - 1]
            hay = any(c["tipo"] == "sigilo_" + nombre
                      and s in alcanzables
                      for c, s in zip(nivel["cosas"], sector_cosa))
            _exigir(hay, "sigilo_tras_su_puerta", nombre)
    avisos = []
    for i, s in enumerate(nivel["sectores"]):
        if s["techo"] - s["suelo"] < PLAYER_HEIGHT:
            continue  # pilar/relleno: no es espacio transitable
        if i not in alcanzables and s["especial"] != "secreto":
            avisos.append("sector_no_alcanzable:%d" % i)
        if s["especial"] == "secreto" and i not in alcanzables:
            avisos.append("secreto_no_alcanzable:%d" % i)
    mallas = _generar_mallas(nivel, poligonos)
    navegacion = _generar_navegacion(nivel, poligonos)
    visibilidad = _generar_visibilidad(nivel, ady)
    return {"nivel": nivel, "poligonos": poligonos,
            "sector_inicio": sector_inicio, "sector_cosa": sector_cosa,
            "alcanzables": alcanzables, "sigilos": sigilos,
            "salidas": salidas, "avisos": avisos, "mallas": mallas,
            "navegacion": navegacion, "visibilidad": visibilidad,
            "moviles": moviles,
            "secretos_total": sum(1 for s in nivel["sectores"]
                                   if s["especial"] == "secreto")}


def _tri3d(puntos2d, altura, textura, luz, dinamico=False, sector=-1,
           parte="", ancla_tipo=""):
    """Triángulo de suelo/techo a altura dada. UV por posición mundial.
    Fase 3: cada vértice lleva ancla (sector, suelo/techo) para que la
    presentación siga el movimiento y la luz dinámica del sector."""
    verts = []
    for (x, y) in puntos2d:
        verts.append({"pos": (x, altura, -y),
                      "uv": (x / TEXTURE_WORLD_SIZE,
                             y / TEXTURE_WORLD_SIZE),
                      "luz": luz, "ancla_sector": sector,
                      "ancla_tipo": ancla_tipo})
    return {"textura": textura, "verts": verts, "dinamico": dinamico,
            "sector": sector, "parte": parte}


def _quad_pared(a, b, h0, h1, textura, luz, offset, dinamico=False,
                sector=-1, ancla_abajo=None, ancla_arriba=None):
    """Quad vertical de a->b (plano mapa) entre alturas h0..h1.
    ancla_abajo/arriba: (sector, "suelo"|"techo") que arrastra cada
    borde cuando ese sector se mueve; None = borde fijo."""
    largo = math.hypot(b[0] - a[0], b[1] - a[1])
    u0 = offset[0] / TEXTURE_WORLD_SIZE
    u1 = u0 + largo / TEXTURE_WORLD_SIZE
    v0 = (h0 + offset[1]) / TEXTURE_WORLD_SIZE
    v1 = (h1 + offset[1]) / TEXTURE_WORLD_SIZE
    esquinas = [((a[0], h0, -a[1]), (u0, v0), ancla_abajo),
                ((b[0], h0, -b[1]), (u1, v0), ancla_abajo),
                ((b[0], h1, -b[1]), (u1, v1), ancla_arriba),
                ((a[0], h1, -a[1]), (u0, v1), ancla_arriba)]
    tris = []
    for idx in ((0, 1, 2), (0, 2, 3)):
        verts = []
        for i in idx:
            ancla = esquinas[i][2]
            verts.append({"pos": esquinas[i][0], "uv": esquinas[i][1],
                          "luz": luz,
                          "ancla_sector": ancla[0] if ancla else -1,
                          "ancla_tipo": ancla[1] if ancla else ""})
        tris.append({"textura": textura, "dinamico": dinamico,
                     "sector": sector, "parte": "pared", "verts": verts})
    return tris


def _generar_mallas(nivel, poligonos):
    moviles = sectores_moviles(nivel)

    def es_dinamico(sector_idx):
        s = nivel["sectores"][sector_idx]
        return (sector_idx in moviles
                or s["especial"] in ("luz_parpadeante", "luz_pulsante"))

    tris = []
    for i, sector in enumerate(nivel["sectores"]):
        bucles = poligonos[i]
        puntos, indices = triangular(bucles[0], bucles[1:])
        luz = sector["luz"] / 255.0
        dinamico = es_dinamico(i)
        for (ia, ib, ic) in indices:
            tri = [puntos[ia], puntos[ib], puntos[ic]]
            tris.append(_tri3d(tri, sector["suelo"],
                               sector["tex_suelo"], luz, dinamico, i,
                               "suelo", "suelo"))
            tris.append(_tri3d(list(reversed(tri)), sector["techo"],
                               sector["tex_techo"], luz, dinamico, i,
                               "techo", "techo"))
    for li, ld in enumerate(nivel["linedefs"]):
        v1 = nivel["vertices"][ld["v1"]]
        v2 = nivel["vertices"][ld["v2"]]
        for clave, invertida in (("lado_izquierdo", False),
                                 ("lado_derecho", True)):
            sd_idx = ld[clave]
            if sd_idx < 0:
                continue
            sd = nivel["sidedefs"][sd_idx]
            si = sd["sector"]
            sector = nivel["sectores"][si]
            a, b = (v2, v1) if invertida else (v1, v2)
            luz = sector["luz"] / 255.0
            otra_clave = "lado_derecho" if clave == "lado_izquierdo" \
                else "lado_izquierdo"
            otro_idx = ld[otra_clave]
            if otro_idx < 0:
                tex = sd["tex_media"] or "muro_oscuro"
                tris += _quad_pared(
                    a, b, sector["suelo"], sector["techo"], tex, luz,
                    sd["offset"], es_dinamico(si), si,
                    (si, "suelo"), (si, "techo"))
            else:
                oi = nivel["sidedefs"][otro_idx]["sector"]
                otro = nivel["sectores"][oi]
                dinamico = es_dinamico(si) or es_dinamico(oi)
                # pared inferior: del suelo propio al suelo del otro;
                # se genera también si el otro puede subir (ascensor),
                # aunque nazca degenerada, y el ancla la estira
                if otro["suelo_max"] > sector["suelo_min"]:
                    tex = sd["tex_inferior"] or "muro_oscuro"
                    tris += _quad_pared(
                        a, b, sector["suelo"], otro["suelo"], tex, luz,
                        sd["offset"], dinamico, si,
                        (si, "suelo"), (oi, "suelo"))
                # pared superior: del techo del otro al techo propio
                if otro["techo_min"] < sector["techo"]:
                    tex = sd["tex_superior"] or "muro_oscuro"
                    # Cara visible de puerta: textura de puerta
                    # del sector puerta, no la del muro.
                    if otro["especial"] == "puerta":
                        tex_puerta = nivel["sidedefs"][otro_idx][
                            "tex_superior"]
                        if tex_puerta.startswith(("puerta", "runas")):
                            tex = tex_puerta
                    tris += _quad_pared(
                        a, b, otro["techo"], sector["techo"], tex, luz,
                        sd["offset"], dinamico, si,
                        (oi, "techo"), (si, "techo"))
                # Media solo en bloquea_paso/secreta (espejo del
                # compilador GDScript): en aberturas/puertas
                # tapaba el paso visualmente.
                banderas = ld["banderas"]
                if sd["tex_media"] and ("bloquea_paso" in banderas
                                        or "secreta" in banderas):
                    suelo = max(sector["suelo"], otro["suelo"])
                    techo = min(sector["techo"], otro["techo"])
                    if techo > suelo:
                        bajo = si if sector["suelo"] >= otro["suelo"] else oi
                        alto = si if sector["techo"] <= otro["techo"] else oi
                        secreta = "secreta" in banderas
                        quad = _quad_pared(
                            a, b, suelo, techo, sd["tex_media"], luz,
                            sd["offset"], dinamico or secreta, si,
                            (bajo, "suelo"), (alto, "techo"))
                        for tri in quad:
                            tri["linedef"] = li
                            if secreta:
                                tri["parte"] = "media_secreta"
                        tris += quad
    return tris


def _generar_navegacion(nivel, poligonos):
    xs = [v[0] for v in nivel["vertices"]]
    ys = [v[1] for v in nivel["vertices"]]
    origen = (math.floor(min(xs)), math.floor(min(ys)))
    ancho = int(math.ceil((max(xs) - origen[0]) / NAV_CELL))
    alto = int(math.ceil((max(ys) - origen[1]) / NAV_CELL))
    solidas = [ld for ld in nivel["linedefs"]
               if "solida" in ld["banderas"]
               or "bloquea_paso" in ld["banderas"]]
    filas = []
    for fila in range(alto):
        linea = ""
        for col in range(ancho):
            p = (origen[0] + (col + 0.5) * NAV_CELL,
                 origen[1] + (fila + 0.5) * NAV_CELL)
            s = _sector_en_punto(poligonos, p)
            ok = s >= 0 and nivel["sectores"][s]["techo"] \
                - nivel["sectores"][s]["suelo"] >= PLAYER_HEIGHT
            if ok:
                for ld in solidas:
                    if distancia_punto_segmento(
                            p, nivel["vertices"][ld["v1"]],
                            nivel["vertices"][ld["v2"]]) < 0.3:
                        ok = False; break
            linea += "." if ok else "#"
        filas.append(linea)
    return {"origen": origen, "celda": NAV_CELL, "filas": filas}


def _generar_visibilidad(nivel, ady):
    """Pares de sectores potencialmente visibles: adyacencia y
    adyacencia de adyacencia (provisional, se refina en Fase 2)."""
    pares = set()
    for s, vecinos in enumerate(ady):
        for vecino, _ in vecinos:
            pares.add((min(s, vecino), max(s, vecino)))
            for vecino2, _ in ady[vecino]:
                if vecino2 != s:
                    pares.add((min(s, vecino2), max(s, vecino2)))
    return sorted(pares)


# --- Simulación: especiales, puertas y jugador (tick determinista) ---
class Puerta:
    """Sector puerta: el techo baja hasta el suelo al cerrar.
    Estados: cerrada, abriendo, abierta, cerrando.
    modo_cierre (puerta_cierre): cierra en cuanto el jugador sale
    del sector tras cruzarlo, o a los PUERTA_CIERRE_TIEMPO segundos."""
    def __init__(self, sector_idx, suelo, techo_abierta):
        self.sector = sector_idx
        self.suelo = suelo
        self.techo_abierta = techo_abierta
        self.techo = suelo  # nace cerrada
        self.estado = "cerrada"
        self.temporizador = 0.0
        self.modo_cierre = False
        self.permanente = False  # abierta por interruptor: no cierra
        self._ocupada = False

    def usar(self, modo_cierre=False):
        if self.estado in ("cerrada", "cerrando"):
            self.estado = "abriendo"
            self.modo_cierre = modo_cierre
            self._ocupada = False
            return True
        return False

    def tick(self, jugador_en_sector):
        if self.modo_cierre and self.estado in ("abriendo", "abierta"):
            if jugador_en_sector:
                self._ocupada = True
            elif self._ocupada:
                self.estado = "cerrando"
                self.modo_cierre = False
        if self.estado == "abriendo":
            self.techo = min(self.techo_abierta,
                             self.techo + DOOR_SPEED * DT)
            if self.techo >= self.techo_abierta:
                self.estado = "abierta"
                self.temporizador = (PUERTA_CIERRE_TIEMPO
                                     if self.modo_cierre
                                     else DOOR_OPEN_TIME)
        elif self.estado == "abierta":
            if self.permanente:
                return
            if jugador_en_sector:
                self.temporizador = (PUERTA_CIERRE_TIEMPO
                                     if self.modo_cierre
                                     else DOOR_OPEN_TIME)
            else:
                self.temporizador -= DT
                if self.temporizador <= 0.0:
                    self.estado = "cerrando"
                    self.modo_cierre = False
        elif self.estado == "cerrando":
            if jugador_en_sector and not self.modo_cierre:
                self.estado = "abriendo"
            else:
                self.techo = max(self.suelo,
                                 self.techo - DOOR_SPEED * DT)
                if self.techo <= self.suelo:
                    self.estado = "cerrada"


class SectorMovil:
    """Suelo o techo móvil de un sector (Fase 3): ascensor (alternar
    al usar), plataforma (ciclo continuo con pausa), techo trampa
    (baja al cruzar, pausa, sube) e interruptor (alternar remoto).
    El movimiento es lineal a velocidad declarada, por tick."""
    def __init__(self, sector_idx, tipo, sector):
        self.sector = sector_idx
        self.tipo = tipo
        self.suelo = sector["suelo"]
        self.techo = sector["techo"]
        self.suelo_min = sector["suelo_min"]
        self.suelo_max = sector["suelo_max"]
        self.techo_min = sector["techo_min"]
        self.techo_max = sector["techo"]
        self.estado = "reposo"      # reposo|moviendo|pausa
        self.destino_suelo = self.suelo
        self.destino_techo = self.techo
        self.temporizador = 0.0
        self.direccion = 1          # plataforma: 1 sube, -1 baja
        if tipo == "plataforma":
            self.estado = "moviendo"
            self.destino_suelo = self.suelo_max

    def _velocidad(self, bajando_techo=False):
        if self.tipo == "plataforma":
            return PLATAFORMA_SPEED
        if self.tipo == "techo_trampa":
            return TECHO_TRAMPA_SPEED if bajando_techo \
                else TECHO_TRAMPA_SUBIDA
        return ASCENSOR_SPEED

    def alternar(self):
        """Ascensor/interruptor: ir al extremo contrario del suelo
        (o del techo si el suelo no tiene rango). Ignora en marcha."""
        if self.estado == "moviendo":
            return False
        if self.suelo_max > self.suelo_min:
            self.destino_suelo = (self.suelo_min
                                  if self.suelo >= self.suelo_max - 1e-9
                                  else self.suelo_max)
        elif self.techo_min < self.techo_max:
            self.destino_techo = (self.techo_max
                                  if self.techo <= self.techo_min + 1e-9
                                  else self.techo_min)
        else:
            return False
        self.estado = "moviendo"
        return True

    def activar_trampa(self):
        if self.estado != "reposo" or self.techo < self.techo_max - 1e-9:
            return False
        self.destino_techo = self.techo_min
        self.estado = "moviendo"
        return True

    def tick(self):
        """Avanza un tick. Devuelve True si llegó a destino este tick."""
        if self.estado == "pausa":
            self.temporizador -= DT
            if self.temporizador <= 0.0:
                if self.tipo == "plataforma":
                    self.direccion = -self.direccion
                    self.destino_suelo = (self.suelo_max
                                          if self.direccion > 0
                                          else self.suelo_min)
                    self.estado = "moviendo"
                elif self.tipo == "techo_trampa":
                    self.destino_techo = self.techo_max
                    self.estado = "moviendo"
                else:
                    self.estado = "reposo"
            return False
        if self.estado != "moviendo":
            return False
        llego = True
        if self.suelo != self.destino_suelo:
            paso = self._velocidad() * DT
            if abs(self.destino_suelo - self.suelo) <= paso:
                self.suelo = self.destino_suelo
            else:
                self.suelo += paso if self.destino_suelo > self.suelo \
                    else -paso
                llego = False
        if self.techo != self.destino_techo:
            bajando = self.destino_techo < self.techo
            paso = self._velocidad(bajando) * DT
            if abs(self.destino_techo - self.techo) <= paso:
                self.techo = self.destino_techo
            else:
                self.techo += -paso if bajando else paso
                llego = False
        if llego:
            if self.tipo == "plataforma":
                self.estado = "pausa"
                self.temporizador = PLATAFORMA_PAUSA
            elif self.tipo == "techo_trampa" and \
                    self.techo <= self.techo_min + 1e-9:
                self.estado = "pausa"
                self.temporizador = TECHO_TRAMPA_PAUSA
            else:
                self.estado = "reposo"
        return llego


class Mundo:
    """Mundo compilado + estado dinámico (puertas, sectores móviles,
    paredes secretas, luz dinámica, sectores visitados para el
    automapa). Consultas puras; los eventos de especiales se acumulan
    en eventos_pendientes y los recoge la simulación de combate."""
    def __init__(self, compilado):
        self.compilado = compilado
        self.nivel = compilado["nivel"]
        self.puertas = {}
        self.moviles = {}
        for i, tipo in compilado.get("moviles", {}).items():
            s = self.nivel["sectores"][i]
            if tipo == "puerta":
                self.puertas[i] = Puerta(i, s["suelo"], s["techo"])
            else:
                self.moviles[i] = SectorMovil(i, tipo, s)
        # compatibilidad: niveles compilados sin "moviles" (Fase 1)
        if not compilado.get("moviles"):
            for i, s in enumerate(self.nivel["sectores"]):
                if s["especial"] == "puerta":
                    self.puertas[i] = Puerta(i, s["suelo"], s["techo"])
        self.paredes_secretas = {}   # linedef -> apertura 0..1
        for li, ld in enumerate(self.nivel["linedefs"]):
            if ld["especial"] == "pared_secreta":
                self.paredes_secretas[li] = 0.0
        self.visitados = set()
        self.eventos_pendientes = []
        self.tick_count = 0
        self.sigilos_jugador = []
        self._linedef_cajas = [
            (min(self.nivel["vertices"][ld["v1"]][0],
                 self.nivel["vertices"][ld["v2"]][0]),
             min(self.nivel["vertices"][ld["v1"]][1],
                 self.nivel["vertices"][ld["v2"]][1]),
             max(self.nivel["vertices"][ld["v1"]][0],
                 self.nivel["vertices"][ld["v2"]][0]),
             max(self.nivel["vertices"][ld["v1"]][1],
                 self.nivel["vertices"][ld["v2"]][1]))
            for ld in self.nivel["linedefs"]]

    def _evento(self, tipo, **datos):
        e = {"tipo": tipo}
        e.update(datos)
        self.eventos_pendientes.append(e)

    def sector_en(self, p):
        return _sector_en_punto(self.compilado["poligonos"], p)

    def suelo_en(self, sector_idx):
        if sector_idx in self.moviles:
            return self.moviles[sector_idx].suelo
        return self.nivel["sectores"][sector_idx]["suelo"]

    def techo_en(self, sector_idx):
        if sector_idx in self.puertas:
            return self.puertas[sector_idx].techo
        if sector_idx in self.moviles:
            return self.moviles[sector_idx].techo
        return self.nivel["sectores"][sector_idx]["techo"]

    def luz_en(self, sector_idx):
        """Luz actual 0..1 del sector, con parpadeo/pulso determinista
        por tick (técnica Doom: luz por sector, coste cero)."""
        s = self.nivel["sectores"][sector_idx]
        base = s["luz"] / 255.0
        if s["especial"] == "luz_parpadeante":
            # patrón pseudoaleatorio estable por sector y bloque de
            # 0,1 s: a veces cae al 25 % (hash entero, sin RNG global)
            bloque = self.tick_count // 6
            h = (sector_idx * 2654435761 + bloque * 40503) & 0xFFFFFFFF
            h ^= h >> 13
            return base * 0.25 if h % 4 == 0 else base
        if s["especial"] == "luz_pulsante":
            fase = (self.tick_count % 144) / 144.0   # periodo 2,4 s
            return base * (0.45 + 0.55 * (0.5 - 0.5 * math.cos(
                fase * 2.0 * math.pi)))
        return base

    def apertura(self, ld, indice=None):
        """(suelo, techo) de la abertura de una linedef dos_lados,
        con puerta/pared secreta en su estado actual."""
        sa = self.nivel["sidedefs"][ld["lado_izquierdo"]]["sector"]
        sb = self.nivel["sidedefs"][ld["lado_derecho"]]["sector"]
        suelo_ap = max(self.suelo_en(sa), self.suelo_en(sb))
        techo_ap = min(self.techo_en(sa), self.techo_en(sb))
        if indice is not None and indice in self.paredes_secretas:
            apertura = self.paredes_secretas[indice]
            techo_ap = suelo_ap + apertura * (techo_ap - suelo_ap)
        return suelo_ap, techo_ap

    def _bloquea(self, ld, z, en_suelo, indice=None):
        if "solida" in ld["banderas"] or \
                "bloquea_paso" in ld["banderas"]:
            return True
        if "dos_lados" not in ld["banderas"]:
            return True
        suelo_ap, techo_ap = self.apertura(ld, indice)
        if techo_ap - suelo_ap < PLAYER_HEIGHT:
            return True
        if suelo_ap - z > STEP_HEIGHT:
            return True
        if z + PLAYER_HEIGHT > techo_ap + 1e-9 and en_suelo:
            return True
        return False

    def mover_circulo(self, pos, delta, radio, z, en_suelo):
        """Mueve un círculo en el plano deslizando contra linedefs
        bloqueantes. Devuelve la nueva posición.

        Subpasos de <= radio/2: sin ellos un delta grande (la
        separación entre enemigos/jugador) cruzaba la línea
        central de una pared y el empuje de salida dejaba la
        entidad al otro lado, fuera de todo sector (fuzz Fase 6,
        e1m3 semilla 22261231)."""
        pasos = max(1, min(32, int(math.ceil(
            math.hypot(delta[0], delta[1]) / max(0.01, radio * 0.5)))))
        x, y = pos[0], pos[1]
        for _paso in range(pasos):
            x, y = self._mover_circulo_paso(
                (x, y), (delta[0] / pasos, delta[1] / pasos),
                radio, z, en_suelo)
        return (x, y)

    def _mover_circulo_paso(self, pos, delta, radio, z, en_suelo):
        x, y = pos[0] + delta[0], pos[1] + delta[1]
        for _ in range(3):
            empujado = False
            for li, ld in enumerate(self.nivel["linedefs"]):
                caja = self._linedef_cajas[li]
                if x < caja[0] - radio or x > caja[2] + radio or \
                        y < caja[1] - radio or y > caja[3] + radio:
                    continue
                if not self._bloquea(ld, z, en_suelo, li):
                    continue
                a = self.nivel["vertices"][ld["v1"]]
                b = self.nivel["vertices"][ld["v2"]]
                cercano = punto_mas_cercano_segmento((x, y), a, b)
                dx, dy = x - cercano[0], y - cercano[1]
                dist = math.hypot(dx, dy)
                if dist < radio:
                    if dist < 1e-9:
                        ex, ey = b[0] - a[0], b[1] - a[1]
                        largo = math.hypot(ex, ey) or 1.0
                        dx, dy = -ey / largo, ex / largo
                        x += dx * radio
                        y += dy * radio
                    else:
                        x = cercano[0] + dx / dist * radio
                        y = cercano[1] + dy / dist * radio
                    empujado = True
            if not empujado:
                break
        return (x, y)

    # ---------------------------------------------------- especiales
    def tick_especiales(self, sector_jugador):
        """Avanza puertas, móviles y paredes secretas un tick y marca
        el sector del jugador como visitado (automapa)."""
        self.tick_count += 1
        if sector_jugador >= 0:
            self.visitados.add(sector_jugador)
        for puerta in self.puertas.values():
            puerta.tick(sector_jugador == puerta.sector)
        for movil in self.moviles.values():
            if movil.tick():
                self._evento("movil_llega", sector=movil.sector,
                             movil=movil.tipo)
        for li in list(self.paredes_secretas):
            apertura = self.paredes_secretas[li]
            if 0.0 < apertura < 1.0:
                self.paredes_secretas[li] = min(1.0, apertura + DT * 0.5)

    def activar_tag(self, tag, origen):
        """Interruptor/ascensor: alterna puertas y móviles con el tag.
        Devuelve cuántos se activaron."""
        activados = 0
        for i, puerta in self.puertas.items():
            if self.nivel["sectores"][i]["tag"] == tag and puerta.usar():
                puerta.permanente = True
                activados += 1
        for i, movil in self.moviles.items():
            if self.nivel["sectores"][i]["tag"] == tag and \
                    movil.alternar():
                activados += 1
                self._evento("movil_inicio", sector=i, movil=movil.tipo,
                             origen=origen)
        return activados

    def usar_en(self, pos):
        """Usar (E) en una posición: especial de linedef más cercano
        dentro de USE_RANGE. Genera eventos; True si algo respondió
        (incluido el aviso de sigilo que falta)."""
        mejor = None
        mejor_dist = USE_RANGE
        for li, ld in enumerate(self.nivel["linedefs"]):
            if ld["especial"] in ("", "teletransporte", "techo_trampa",
                                  "plataforma"):
                continue
            a = self.nivel["vertices"][ld["v1"]]
            b = self.nivel["vertices"][ld["v2"]]
            d = distancia_punto_segmento(pos, a, b)
            if d <= mejor_dist:
                mejor, mejor_dist = li, d
        if mejor is None:
            return False
        ld = self.nivel["linedefs"][mejor]
        esp = ld["especial"]
        if esp in ("puerta", "puerta_cierre", "puerta_sigilo"):
            if esp == "puerta_sigilo":
                nombre = SIGILOS[ld["tag"] - 1] \
                    if 1 <= ld["tag"] <= 3 else ""
                if nombre not in self.sigilos_jugador:
                    self._evento("sigilo_falta", sigilo=nombre)
                    return True
            for clave in ("lado_derecho", "lado_izquierdo"):
                if ld[clave] >= 0:
                    s = self.nivel["sidedefs"][ld[clave]]["sector"]
                    if s in self.puertas:
                        if self.puertas[s].usar(
                                modo_cierre=esp == "puerta_cierre"):
                            self._evento("puerta_abre", sector=s,
                                         especial=esp)
                        return True
            return False
        if esp == "pared_secreta":
            if self.paredes_secretas.get(mejor, 1.0) <= 0.0:
                self.paredes_secretas[mejor] = DT * 0.5
                self._evento("pared_secreta_abre", linedef=mejor)
            return True
        if esp in ("ascensor", "interruptor"):
            activados = self.activar_tag(ld["tag"], esp)
            if esp == "interruptor":
                self._evento("interruptor", tag=ld["tag"],
                             activados=activados)
            return activados > 0
        if esp in ("salida", "salida_secreta"):
            self._evento("salida", secreta=esp == "salida_secreta")
            return True
        return False

    def comprobar_cruces(self, pos_prev, pos_nueva):
        """Especiales de cruce (teletransporte, techo trampa) cuyo
        segmento cruzó el jugador este tick. Devuelve el destino de
        teletransporte (pos, angulo_grados) o None."""
        destino = None
        for li, ld in enumerate(self.nivel["linedefs"]):
            if ld["especial"] not in ("teletransporte", "techo_trampa"):
                continue
            a = self.nivel["vertices"][ld["v1"]]
            b = self.nivel["vertices"][ld["v2"]]
            if not segmentos_se_cruzan(pos_prev, pos_nueva, a, b):
                continue
            if ld["especial"] == "techo_trampa":
                # solo al entrar en el sector trampa, no al salir:
                # si no, la salida reactivaría el techo y encerraría
                sector_nuevo = self.sector_en(pos_nueva)
                for i, movil in self.moviles.items():
                    if self.nivel["sectores"][i]["tag"] == ld["tag"] \
                            and sector_nuevo == i \
                            and movil.activar_trampa():
                        self._evento("trampa_activada", sector=i)
            else:
                for cosa, s in zip(self.nivel["cosas"],
                                   self.compilado["sector_cosa"]):
                    if cosa["tipo"] == "destino_teletransporte" and \
                            self.nivel["sectores"][s]["tag"] == ld["tag"]:
                        destino = (cosa["pos"], cosa["angulo"])
                        self._evento("teletransporte", pos=cosa["pos"],
                                     angulo=cosa["angulo"])
        return destino

    def lineas_automapa(self):
        """Líneas visibles del automapa-pergamino: solo linedefs con
        algún sector adyacente visitado; las secretas sin abrir se
        dibujan como pared normal; no_visible_automapa nunca sale.
        tipo: pared|puerta|sigilo_brasa|sigilo_velo|sigilo_ceniza|
        salida|salida_secreta."""
        lineas = []
        for li, ld in enumerate(self.nivel["linedefs"]):
            if "no_visible_automapa" in ld["banderas"]:
                continue
            adyacentes = []
            for clave in ("lado_derecho", "lado_izquierdo"):
                if ld[clave] >= 0:
                    adyacentes.append(
                        self.nivel["sidedefs"][ld[clave]]["sector"])
            if not any(s in self.visitados for s in adyacentes):
                continue
            esp = ld["especial"]
            if esp == "pared_secreta" and \
                    self.paredes_secretas.get(li, 0.0) <= 0.0 and \
                    not all(s in self.visitados for s in adyacentes):
                tipo = "pared"
            elif esp == "puerta_sigilo" and 1 <= ld["tag"] <= 3:
                tipo = "sigilo_" + SIGILOS[ld["tag"] - 1]
            elif esp in ("puerta", "puerta_cierre", "pared_secreta"):
                tipo = "puerta"
            elif esp in ("salida", "salida_secreta"):
                tipo = esp
            else:
                tipo = "pared"
            lineas.append({
                "a": self.nivel["vertices"][ld["v1"]],
                "b": self.nivel["vertices"][ld["v2"]],
                "tipo": tipo, "linedef": li})
        return lineas


class JugadorSim:
    """Jugador en lógica pura: posición, velocidad, pies z, sector.
    La mirada (yaw) llega en la entrada; pitch es solo presentación.
    Fase 3: arrastra con el suelo móvil que pisa y dispara los
    especiales de cruce (teletransporte/trampa)."""
    def __init__(self, mundo, pos, angulo_grados):
        self.mundo = mundo
        self.x, self.y = pos
        self.sector = mundo.sector_en(pos)
        self.z = mundo.suelo_en(self.sector)
        self.vx = self.vy = self.vz = 0.0
        self.yaw = math.radians(angulo_grados)
        self.en_suelo = True
        self.ultima_caida = 0.0
        self._z_max_caida = self.z
        self.tick_count = 0
        mundo.visitados.add(self.sector)

    def tick(self, adelante, lateral, yaw, saltar, usar):
        """adelante/lateral en [-1,1]; yaw radianes (0=+x, CCW)."""
        self.tick_count += 1
        self.yaw = yaw
        mundo = self.mundo
        suelo_prev = mundo.suelo_en(self.sector)
        mundo.tick_especiales(self.sector)
        if usar:
            mundo.usar_en((self.x, self.y))
        # si el suelo que pisa se movió, el jugador va con él
        if self.en_suelo:
            self.z += mundo.suelo_en(self.sector) - suelo_prev
        f = max(-1.0, min(1.0, adelante))
        s = max(-1.0, min(1.0, lateral))
        mag = math.hypot(f, s)
        if mag > 1.0:
            f /= mag; s /= mag
        cos_y, sin_y = math.cos(yaw), math.sin(yaw)
        deseada_x = cos_y * f * MAX_SPEED_FORWARD \
            + sin_y * s * MAX_SPEED_LATERAL
        deseada_y = sin_y * f * MAX_SPEED_FORWARD \
            - cos_y * s * MAX_SPEED_LATERAL
        tasa = ACCEL_RATE_GROUND if self.en_suelo else ACCEL_RATE_AIR
        k = min(1.0, tasa * DT)
        self.vx += (deseada_x - self.vx) * k
        self.vy += (deseada_y - self.vy) * k
        if saltar and self.en_suelo:
            self.vz = JUMP_VELOCITY
            self.en_suelo = False
            self._z_max_caida = self.z
        pos_prev = (self.x, self.y)
        for _ in range(2):
            nueva = mundo.mover_circulo(
                (self.x, self.y),
                (self.vx * DT / 2.0, self.vy * DT / 2.0),
                PLAYER_RADIUS, self.z, self.en_suelo)
            self.x, self.y = nueva
        destino = mundo.comprobar_cruces(pos_prev, (self.x, self.y))
        if destino is not None:
            (self.x, self.y), angulo = destino
            self.yaw = math.radians(angulo)
            self.vx = self.vy = 0.0
        nuevo_sector = mundo.sector_en((self.x, self.y))
        if nuevo_sector >= 0:
            self.sector = nuevo_sector
            mundo.visitados.add(nuevo_sector)
        suelo = mundo.suelo_en(self.sector)
        if self.en_suelo:
            if suelo <= self.z + STEP_HEIGHT and \
                    suelo >= self.z - STEP_HEIGHT:
                self.z = suelo
            elif suelo < self.z - STEP_HEIGHT:
                self.en_suelo = False
                self.vz = 0.0
                self._z_max_caida = self.z
            else:
                self.z = min(self.z, suelo)
        if not self.en_suelo:
            self.vz -= GRAVITY * DT
            self.z += self.vz * DT
            self._z_max_caida = max(self._z_max_caida, self.z)
            if self.z <= suelo:
                self.ultima_caida = self._z_max_caida - suelo
                self.z = suelo
                self.vz = 0.0
                self.en_suelo = True

    def estado(self):
        return (round(self.x, 6), round(self.y, 6), round(self.z, 6),
                round(self.vx, 6), round(self.vy, 6), round(self.vz, 6),
                self.sector, self.en_suelo, self.tick_count)
