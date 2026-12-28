"""Espejo Python del combate de VELO DE CENIZA (Fases 2-5).

Lógica pura determinista a tick fijo de 60 Hz: armas por máquina de
estados, enemigos por estados con alerta por vista/sonido propagado
por sectores, navegación A* sobre la rejilla del compilador, daño y
armadura, proyectiles, recogidas y botín. Espejo de
src/weapons/, src/enemies/ y src/combat/ en GDScript; el validador
comprueba que catálogos y constantes coinciden.

Números del diseño (docs/01-diseno-juego.md §3–5). Lo marcado
provisional en el diseño se fija aquí con valor exacto documentado:
radio de alerta de cetro 15 m e incensario 10 m; cargadores y
recargas de ballesta; cantidades de recogida; probabilidad de dolor
y de botín por enemigo.
"""
import heapq
import math

import velo_reference as V
import velo_progresion as P

DT = V.DT
VIDA_MAX = 100.0
ARMADURA_MAX = 100.0
CAMBIO_ARMA_TICKS = 21          # 0,35 s de diseño
RADIO_RECOGIDA = 0.8
CONO_VISTA_GRADOS = 180.0
RANGO_VISTA = 40.0

# ---------------------------------------------------------------- RNG
class Rng:
    """xorshift32 con semilla: misma semilla, misma partida."""
    def __init__(self, semilla):
        self.estado = (semilla & 0xFFFFFFFF) or 0x9E3779B9

    def siguiente(self):
        x = self.estado
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= x >> 17
        x ^= (x << 5) & 0xFFFFFFFF
        self.estado = x & 0xFFFFFFFF
        return self.estado

    def uniforme(self):
        return self.siguiente() / 4294967296.0

    def rango(self, minimo, maximo):
        return minimo + (maximo - minimo) * self.uniforme()

    def probabilidad(self, p):
        return self.uniforme() < p


# ------------------------------------------------------------ catálogos
# tipo: cuerpo_a_cuerpo | hitscan | proyectil | chorro
# cadencia_ticks = round(60 / disparos_por_segundo del diseño)
ARMAS = {
    "daga": {
        "nombre": "Daga de ceniza", "tipo": "cuerpo_a_cuerpo",
        "dano_min": 50.0, "dano_max": 60.0, "perdigones": 1,
        "cadencia_ticks": 27, "alcance": 1.9, "dispersion_grados": 0.0,
        "municion": "", "cargador": 0, "recarga_ticks": 0,
        "radio_alerta": 0.0, "velocidad_proyectil": 0.0,
        "radio_area": 0.0, "sprite": "arma_daga_ceniza"},
    "escopeta": {
        "nombre": "Escopeta de trinchera", "tipo": "hitscan",
        "dano_min": 16.0, "dano_max": 20.0, "perdigones": 7,
        "cadencia_ticks": 67, "alcance": 60.0, "dispersion_grados": 3.5,
        "municion": "cartuchos", "cargador": 6, "recarga_ticks": 96,
        "radio_alerta": 14.0, "velocidad_proyectil": 0.0,
        "radio_area": 0.0, "sprite": "arma_escopeta_trinchera"},
    "ballesta": {
        "nombre": "Ballesta de repetición", "tipo": "hitscan",
        "dano_min": 32.0, "dano_max": 40.0, "perdigones": 1,
        "cadencia_ticks": 17, "alcance": 80.0, "dispersion_grados": 0.4,
        "municion": "virotes", "cargador": 12, "recarga_ticks": 72,
        "radio_alerta": 8.0, "velocidad_proyectil": 0.0,
        "radio_area": 0.0, "sprite": "arma_ballesta_repeticion"},
    "cetro": {
        "nombre": "Cetro de cristal", "tipo": "proyectil",
        "dano_min": 80.0, "dano_max": 80.0, "perdigones": 1,
        "cadencia_ticks": 43, "alcance": 80.0, "dispersion_grados": 0.0,
        "municion": "cristales", "cargador": 0, "recarga_ticks": 0,
        "radio_alerta": 15.0, "velocidad_proyectil": 18.0,
        "radio_area": 2.0, "sprite": "arma_cetro_cristal"},
    "incensario": {
        "nombre": "Incensario de guerra", "tipo": "chorro",
        "dano_min": 25.0, "dano_max": 25.0, "perdigones": 1,
        "cadencia_ticks": 1, "alcance": 6.0, "dispersion_grados": 14.0,
        "municion": "aceite", "cargador": 0, "recarga_ticks": 0,
        "radio_alerta": 10.0, "velocidad_proyectil": 0.0,
        "radio_area": 0.0, "sprite": "arma_incensario_guerra"},
    "canon": {
        "nombre": "Cañón de asedio portátil", "tipo": "proyectil",
        "dano_min": 120.0, "dano_max": 120.0, "perdigones": 1,
        "cadencia_ticks": 120, "alcance": 80.0, "dispersion_grados": 0.0,
        "municion": "nucleos", "cargador": 0, "recarga_ticks": 0,
        "radio_alerta": 40.0, "velocidad_proyectil": 22.0,
        "radio_area": 4.0, "sprite": "arma_canon_asedio"},
}
ORDEN_ARMAS = ("daga", "escopeta", "ballesta", "cetro", "incensario",
               "canon")
MUNICION_MAX = {"cartuchos": 100, "virotes": 180, "cristales": 60,
                "aceite": 200, "nucleos": 20}
ACEITE_POR_SEGUNDO = 5.0        # consumo del incensario (provisional)

# Bestiario completo de 8 enemigos (diseño §5, Fase 4). Campos
# extra de la Fase 4 en todos: armadura_pct (fracción de daño que
# ignora), veneno_dps/veneno_ticks (veneno al jugador al acertar),
# altura_vuelo (m sobre el suelo en vuelo; 0 = terrestre) y
# velocidad_picado (cuervo).
ENEMIGOS = {
    "acolito": {
        "nombre": "Acólito de ceniza", "vida": 40.0, "velocidad": 3.2,
        "radio": 0.35, "altura": 1.8, "ataque": "proyectil",
        "dano": 10.0, "alcance_ataque": 30.0, "distancia_ideal": 9.0,
        "preparacion_ticks": 30, "enfriamiento_ticks": 132,
        "velocidad_proyectil": 12.0, "prob_dolor": 0.6,
        "dolor_ticks": 12, "prob_botin": 0.4,
        "botin": "municion_cristales", "sprite": "enemigo_acolito_ceniza",
        "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0,
        "altura_vuelo": 0.0, "velocidad_picado": 0.0},
    "brumol": {
        "nombre": "Brumol corrupto", "vida": 90.0, "velocidad": 4.5,
        "radio": 0.45, "altura": 1.5, "ataque": "cuerpo_a_cuerpo",
        "dano": 18.0, "alcance_ataque": 1.7, "distancia_ideal": 0.0,
        "preparacion_ticks": 27, "enfriamiento_ticks": 66,
        "velocidad_proyectil": 0.0, "prob_dolor": 0.35,
        "dolor_ticks": 10, "prob_botin": 0.3,
        "botin": "vida", "sprite": "enemigo_brumol_corrupto",
        "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0,
        "altura_vuelo": 0.0, "velocidad_picado": 0.0},
    "sombraulla": {
        "nombre": "Sombraúlla", "vida": 70.0, "velocidad": 5.5,
        "radio": 0.4, "altura": 1.2, "ataque": "cuerpo_a_cuerpo",
        "dano": 14.0, "alcance_ataque": 1.6, "distancia_ideal": 0.0,
        "preparacion_ticks": 18, "enfriamiento_ticks": 54,
        "velocidad_proyectil": 0.0, "prob_dolor": 0.45,
        "dolor_ticks": 10, "prob_botin": 0.25,
        "botin": "municion_cartuchos", "sprite": "enemigo_sombraulla",
        "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0,
        "altura_vuelo": 0.0, "velocidad_picado": 0.0},
    "arana": {
        "nombre": "Araña de Velo", "vida": 60.0, "velocidad": 3.8,
        "radio": 0.4, "altura": 0.9, "ataque": "veneno",
        "dano": 0.0, "alcance_ataque": 1.6, "distancia_ideal": 0.0,
        "preparacion_ticks": 24, "enfriamiento_ticks": 90,
        "velocidad_proyectil": 0.0, "prob_dolor": 0.5,
        "dolor_ticks": 10, "prob_botin": 0.35,
        "botin": "municion_aceite", "sprite": "enemigo_arana_velo",
        "armadura_pct": 0.0, "veneno_dps": 6.0, "veneno_ticks": 150,
        "altura_vuelo": 0.0, "velocidad_picado": 0.0},
    "centinela": {
        "nombre": "Centinela de piedra", "vida": 220.0, "velocidad": 2.2,
        "radio": 0.6, "altura": 2.6, "ataque": "area",
        "dano": 30.0, "alcance_ataque": 2.8, "distancia_ideal": 0.0,
        "preparacion_ticks": 48, "enfriamiento_ticks": 150,
        "velocidad_proyectil": 0.0, "prob_dolor": 0.12,
        "dolor_ticks": 14, "prob_botin": 1.0,
        "botin": "armadura_placas", "sprite": "enemigo_centinela_piedra",
        "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0,
        "altura_vuelo": 0.0, "velocidad_picado": 0.0},
    "cantor": {
        "nombre": "Cantor del Velo", "vida": 80.0, "velocidad": 3.0,
        "radio": 0.35, "altura": 1.9, "ataque": "resurreccion",
        "dano": 0.0, "alcance_ataque": 10.0, "distancia_ideal": 8.0,
        "preparacion_ticks": 60, "enfriamiento_ticks": 360,
        "velocidad_proyectil": 0.0, "prob_dolor": 0.55,
        "dolor_ticks": 12, "prob_botin": 0.5,
        "botin": "vida", "sprite": "enemigo_cantor_velo",
        "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0,
        "altura_vuelo": 0.0, "velocidad_picado": 0.0},
    "cuervo": {
        "nombre": "Cuervo de guerra", "vida": 35.0, "velocidad": 6.5,
        "radio": 0.3, "altura": 0.7, "ataque": "picado",
        "dano": 12.0, "alcance_ataque": 9.0, "distancia_ideal": 0.0,
        "preparacion_ticks": 18, "enfriamiento_ticks": 72,
        "velocidad_proyectil": 0.0, "prob_dolor": 0.65,
        "dolor_ticks": 8, "prob_botin": 0.3,
        "botin": "municion_cartuchos", "sprite": "enemigo_cuervo_guerra",
        "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0,
        "altura_vuelo": 2.2, "velocidad_picado": 10.0},
    "verdugo": {
        "nombre": "Verdugo", "vida": 160.0, "velocidad": 3.6,
        "radio": 0.45, "altura": 2.0, "ataque": "cuerpo_a_cuerpo",
        "dano": 30.0, "alcance_ataque": 1.9, "distancia_ideal": 0.0,
        "preparacion_ticks": 36, "enfriamiento_ticks": 96,
        "velocidad_proyectil": 0.0, "prob_dolor": 0.2,
        "dolor_ticks": 12, "prob_botin": 0.6,
        "botin": "armadura_cuero", "sprite": "enemigo_verdugo",
        "armadura_pct": 0.3, "veneno_dps": 0.0, "veneno_ticks": 0,
        "altura_vuelo": 0.0, "velocidad_picado": 0.0},
}

# Resurrección del cantor: límites anti-bucle exactos. Resucita con
# el 50 % de su vida máxima, una sola vez por enemigo, nunca a otro
# cantor ni a un jefe; enfriamiento 360 ticks (6 s) entre cantos y
# preparación telegrafiada de 60 ticks interrumpible por dolor.
RESURRECCION_VIDA_FRACCION = 0.5
RESURRECCION_MAX_POR_ENEMIGO = 1
RESURRECCION_BUSQUEDA_RADIO = 20.0   # se acerca a caídos a <= 20 m
# Cuervo: sube/baja a 3 m/s hasta su altura de vuelo; en picado
# desciende hasta 0,6 m sobre el suelo a 4,5 m/s verticales.
CUERVO_SUBIDA_POR_SEGUNDO = 3.0
CUERVO_DESCENSO_PICADO_POR_SEGUNDO = 4.5
CUERVO_ALTURA_PICADO = 0.6
CUERVO_PICADO_MAX_TICKS = 75
CUERVO_PICADO_RADIO_IMPACTO = 1.0

# Recogidas: tipo de cosa -> efecto exacto
RECOGIDAS = {
    "vida": ("vida", 25.0),
    "armadura_cuero": ("armadura_cuero", 50.0),
    "armadura_placas": ("armadura_placas", 100.0),
    "municion_cartuchos": ("cartuchos", 24),
    "municion_virotes": ("virotes", 36),
    "municion_cristales": ("cristales", 10),
    "municion_aceite": ("aceite", 80),
    "municion_nucleos": ("nucleos", 5),
    "arma_escopeta": ("arma", "escopeta"),
    "arma_ballesta": ("arma", "ballesta"),
    "arma_cetro": ("arma", "cetro"),
    "arma_incensario": ("arma", "incensario"),
    "arma_canon": ("arma", "canon"),
    "sigilo_brasa": ("sigilo", "brasa"),
    "sigilo_velo": ("sigilo", "velo"),
    "sigilo_ceniza": ("sigilo", "ceniza"),
}
MUNICION_AL_RECOGER_ARMA = {"escopeta": ("cartuchos", 24),
                            "ballesta": ("virotes", 36),
                            "cetro": ("cristales", 10),
                            "incensario": ("aceite", 80),
                            "canon": ("nucleos", 5)}


# ------------------------------------------------------------- geometría
def _cruce_rayo_segmento(origen, direccion, a, b):
    """t >= 0 donde el rayo cruza el segmento, o None."""
    ex, ey = b[0] - a[0], b[1] - a[1]
    den = direccion[0] * ey - direccion[1] * ex
    if abs(den) < 1e-12:
        return None
    dx, dy = a[0] - origen[0], a[1] - origen[1]
    t = (dx * ey - dy * ex) / den
    u = (dx * direccion[1] - dy * direccion[0]) / den
    if t >= 0.0 and 0.0 <= u <= 1.0:
        return t
    return None


def _apertura(mundo, ld, indice=None):
    """(suelo_apertura, techo_apertura) de una linedef dos_lados,
    con puerta/pared secreta en su estado actual (Mundo.apertura)."""
    return mundo.apertura(ld, indice)


def distancia_pared(mundo, origen, direccion, z_origen, pendiente_z,
                    alcance, bloquea_proyectiles=True):
    """Distancia horizontal a la primera pared que corta el rayo
    (origen 2D, dirección unitaria, z crece pendiente_z por metro).
    Una linedef dos_lados solo bloquea fuera de su abertura."""
    mejor = None
    fin = (origen[0] + direccion[0] * alcance,
           origen[1] + direccion[1] * alcance)
    caja_rayo = (min(origen[0], fin[0]), min(origen[1], fin[1]),
                 max(origen[0], fin[0]), max(origen[1], fin[1]))
    for li, ld in enumerate(mundo.nivel["linedefs"]):
        caja = mundo._linedef_cajas[li]
        if caja[2] < caja_rayo[0] or caja[0] > caja_rayo[2] or \
                caja[3] < caja_rayo[1] or caja[1] > caja_rayo[3]:
            continue
        if bloquea_proyectiles and \
                "bloquea_proyectiles" in ld["banderas"]:
            pass  # bloquea como sólida a efectos de rayo
        elif "dos_lados" in ld["banderas"] and \
                "solida" not in ld["banderas"] and \
                "bloquea_paso" not in ld["banderas"]:
            a = mundo.nivel["vertices"][ld["v1"]]
            b = mundo.nivel["vertices"][ld["v2"]]
            t = _cruce_rayo_segmento(origen, direccion, a, b)
            if t is None or t > alcance or t < 1e-4:
                continue
            suelo_ap, techo_ap = _apertura(mundo, ld, li)
            z = z_origen + pendiente_z * t
            if suelo_ap - 1e-9 <= z <= techo_ap + 1e-9:
                continue  # pasa por la abertura
            if mejor is None or t < mejor:
                mejor = t
            continue
        a = mundo.nivel["vertices"][ld["v1"]]
        b = mundo.nivel["vertices"][ld["v2"]]
        t = _cruce_rayo_segmento(origen, direccion, a, b)
        if t is None or t > alcance or t < 1e-4:
            continue
        if mejor is None or t < mejor:
            mejor = t
    return mejor


def hay_linea_vista(mundo, desde, z_desde, hasta, z_hasta):
    """Línea de vista real contra linedefs (paredes y aberturas)."""
    dx, dy = hasta[0] - desde[0], hasta[1] - desde[1]
    dist = math.hypot(dx, dy)
    if dist < 1e-9:
        return True
    direccion = (dx / dist, dy / dist)
    pendiente = (z_hasta - z_desde) / dist
    t = distancia_pared(mundo, desde, direccion, z_desde, pendiente,
                        dist - 1e-6)
    return t is None


def sectores_alcanzados_por_sonido(mundo, origen, radio):
    """Propagación de sonido por sectores conectados (técnica Doom):
    Dijkstra sobre sectores; cruzar una linedef dos_lados cuesta la
    distancia entre puntos de cruce; una puerta cerrada (abertura
    < 1,8 m) o una pared sellada no deja pasar el sonido.
    Devuelve {sector: (coste_acumulado, punto_de_entrada)}."""
    if radio <= 0.0:
        return {}
    sector_origen = mundo.sector_en(origen)
    if sector_origen < 0:
        return {}
    # adyacencia sector -> [(sector, punto_medio_linedef)]
    ady = {}
    for li, ld in enumerate(mundo.nivel["linedefs"]):
        if "dos_lados" not in ld["banderas"] or \
                "bloquea_paso" in ld["banderas"]:
            continue
        suelo_ap, techo_ap = _apertura(mundo, ld, li)
        if techo_ap - suelo_ap < V.PLAYER_HEIGHT:
            continue  # puerta cerrada o abertura imposible: sella
        sa = mundo.nivel["sidedefs"][ld["lado_izquierdo"]]["sector"]
        sb = mundo.nivel["sidedefs"][ld["lado_derecho"]]["sector"]
        a = mundo.nivel["vertices"][ld["v1"]]
        b = mundo.nivel["vertices"][ld["v2"]]
        medio = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        ady.setdefault(sa, []).append((sb, medio))
        ady.setdefault(sb, []).append((sa, medio))
    coste = {sector_origen: 0.0}
    punto = {sector_origen: origen}
    cola = [(0.0, sector_origen)]
    while cola:
        c, s = heapq.heappop(cola)
        if c > coste.get(s, 1e18):
            continue
        for vecino, medio in ady.get(s, []):
            nuevo = c + math.hypot(medio[0] - punto[s][0],
                                   medio[1] - punto[s][1])
            if nuevo <= radio and nuevo < coste.get(vecino, 1e18):
                coste[vecino] = nuevo
                punto[vecino] = medio
                heapq.heappush(cola, (nuevo, vecino))
    return {s: (coste[s], punto[s]) for s in coste}


# ------------------------------------------------------------- navegación
def buscar_ruta(navegacion, desde, hasta):
    """A* sobre la rejilla del compilador. Devuelve lista de puntos
    (centros de celda) o [] si no hay ruta."""
    filas = navegacion["filas"]
    origen = navegacion["origen"]
    celda = navegacion["celda"]
    alto = len(filas)
    ancho = len(filas[0]) if alto else 0

    def a_celda(p):
        return (int(math.floor((p[0] - origen[0]) / celda)),
                int(math.floor((p[1] - origen[1]) / celda)))

    def centro(c):
        return (origen[0] + (c[0] + 0.5) * celda,
                origen[1] + (c[1] + 0.5) * celda)

    def libre(c):
        return 0 <= c[0] < ancho and 0 <= c[1] < alto and \
            filas[c[1]][c[0]] == "."

    def celda_libre_cercana(c):
        if libre(c):
            return c
        for r in range(1, 7):
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if libre((c[0] + dx, c[1] + dy)):
                        return (c[0] + dx, c[1] + dy)
        return None

    inicio = celda_libre_cercana(a_celda(desde))
    meta = celda_libre_cercana(a_celda(hasta))
    if inicio is None or meta is None:
        return []
    if inicio == meta:
        return [hasta]
    abierto = [(0.0, inicio)]
    coste = {inicio: 0.0}
    padre = {inicio: None}
    while abierto:
        _, actual = heapq.heappop(abierto)
        if actual == meta:
            break
        for dx, dy, paso in ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0),
                             (0, -1, 1.0), (1, 1, 1.41421356),
                             (1, -1, 1.41421356), (-1, 1, 1.41421356),
                             (-1, -1, 1.41421356)):
            vecino = (actual[0] + dx, actual[1] + dy)
            if not libre(vecino):
                continue
            if dx and dy and not (libre((actual[0] + dx, actual[1]))
                                  and libre((actual[0],
                                             actual[1] + dy))):
                continue  # no cortar esquinas
            nuevo = coste[actual] + paso
            if nuevo < coste.get(vecino, 1e18):
                coste[vecino] = nuevo
                padre[vecino] = actual
                h = math.hypot(meta[0] - vecino[0], meta[1] - vecino[1])
                heapq.heappush(abierto, (nuevo + h, vecino))
    if meta not in padre:
        return []
    celdas = []
    c = meta
    while c is not None:
        celdas.append(c)
        c = padre[c]
    celdas.reverse()
    puntos = [centro(c) for c in celdas[1:]]
    puntos.append(hasta)
    return puntos


# ------------------------------------------------------------------ daño
def aplicar_dano_jugador(vida, armadura, tipo_armadura, dano):
    """Armadura de cuero absorbe 1/3, de placas 1/2 (diseño §3).
    Devuelve (vida, armadura) nuevos, nunca negativos."""
    if dano <= 0.0 or vida <= 0.0:
        return vida, armadura
    fraccion = {"cuero": 1.0 / 3.0, "placas": 0.5}.get(tipo_armadura, 0.0)
    absorbido = min(armadura, dano * fraccion)
    armadura -= absorbido
    vida = max(0.0, vida - (dano - absorbido))
    return vida, armadura


def dano_area(dano_base, distancia, radio_area):
    """Caída lineal hasta el 50 % en el borde del área."""
    if distancia >= radio_area:
        return 0.0
    return dano_base * (1.0 - 0.5 * distancia / radio_area)


# --------------------------------------------------------------- entidades
class Enemigo:
    def __init__(self, tipo, pos, angulo_grados, mundo, id_enemigo=1,
                 defn=None, es_jefe=False):
        self.id = id_enemigo
        self.tipo = tipo
        self.defn = defn if defn is not None else ENEMIGOS[tipo]
        self.es_jefe = es_jefe
        self.x, self.y = pos
        self.sector = mundo.sector_en(pos)
        self.z = mundo.suelo_en(self.sector) if self.sector >= 0 else 0.0
        self.yaw = math.radians(angulo_grados)
        self.vida = self.defn["vida"]
        self.estado = "dormido"   # dormido|alerta|persecucion|ataque|
        #                           dolor|muerto
        self.temporizador = 0
        self.enfriamiento = 0
        self.ruta = []
        self.ticks_ruta = 0
        self.ultima_pos_jugador = None
        self.flash_dano = 0       # ticks, para presentación
        self.muerto_tick = -1
        # Fase 4: vuelo (cuervo), resurrección, jefe, veneno recibido
        self.altura_vuelo = 0.0   # m sobre el suelo; z = suelo + esto
        self.modo_vuelo = "reposo"  # reposo|vuelo|picado|recuperacion
        self.objetivo_picado = None
        self.ticks_picado = 0
        self.veces_resucitado = 0
        self.objetivo_resurreccion = -1
        self.fase_jefe = 1
        self.umbrales_llamada = set()  # fases cuya llamada ya salió
        self.veneno_ticks = 0     # veneno del filo de ceniza
        self.veneno_dps = 0.0
        self._veneno_acumulado = 0.0
        # Fase 5: jefes 2-4 (objetivo/dirección telegrafiados,
        # ritmo de huevos de la Madre, escudo del Cantor Mayor,
        # ciclo vuelo/suelo de Vharok)
        self.objetivo_ataque = None
        self.direccion_ataque = 0.0
        self.ticks_huevo = 0
        self.huevos_puestos = 0
        self.escudo_activo = False
        self.ticks_modo = 0

    @property
    def vivo(self):
        return self.estado != "muerto"


class Proyectil:
    def __init__(self, origen, z, direccion, pendiente_z, velocidad,
                 dano, radio_area, del_jugador, tipo):
        self.x, self.y = origen
        self.z = z
        self.dx, self.dy = direccion
        self.pendiente_z = pendiente_z
        self.velocidad = velocidad
        self.dano = dano
        self.radio_area = radio_area
        self.del_jugador = del_jugador
        self.tipo = tipo
        self.vivo = True


class Recogida:
    def __init__(self, tipo, pos):
        self.tipo = tipo
        self.x, self.y = pos
        self.recogida = False


class Destructible:
    """Entidad destructible de jefe (Fase 5): huevo de la Madre
    (eclosiona en araña al expirar su temporizador) o cristal del
    escudo del Cantor Mayor. Vida propia; la golpean daga, hitscan,
    chorro, proyectiles y explosiones como a un enemigo, pero no
    se mueve ni ataca. defn replica radio/altura/vida para que el
    bot y el renderer la traten como blanco."""
    def __init__(self, id_destructible, tipo, pos, mundo, vida,
                 radio, altura, temporizador, jefe_id):
        self.id = id_destructible
        self.tipo = tipo          # huevo | cristal_escudo
        self.x, self.y = pos
        self.sector = mundo.sector_en(pos)
        self.z = mundo.suelo_en(self.sector) if self.sector >= 0 \
            else 0.0
        self.vida = vida
        self.vida_max = vida
        self.radio = radio
        self.altura = altura
        self.temporizador = temporizador  # ticks a eclosión (huevo)
        self.jefe_id = jefe_id
        self.flash_dano = 0
        self.defn = {"radio": radio, "altura": altura, "vida": vida}

    @property
    def vivo(self):
        return self.vida > 0.0


# ------------------------------------------------------------------ armas
class ArmaEstado:
    """Máquina de estados: reposo, disparando (cadencia), recargando,
    bajando/subiendo durante el cambio de arma."""
    def __init__(self):
        self.actual = "daga"
        self.estado = "reposo"
        self.temporizador = 0
        self.pendiente = ""
        self.cargadores = {a: ARMAS[a]["cargador"] for a in ORDEN_ARMAS}


class CombateSim:
    """Simulación de combate completa sobre un nivel compilado.
    Entrada por tick: dict con adelante, lateral, yaw, pitch, saltar,
    usar, disparar (mantenido), recargar, cambiar_a (arma o "")."""

    def __init__(self, compilado, semilla=20261224, dificultad="vigia",
                 progresion=None, estado_jugador=None):
        """dificultad: novicio|vigia|verdugo|corona (defecto vigia;
        id desconocido -> vigia). progresion: dict serializable
        {"cartas_activas": [...], "reliquias": [...]} o None; las
        cartas se aplican a este nivel y quedan consumidas para el
        siguiente (exportar_progresion). estado_jugador: dict de
        exportar_estado_jugador() del nivel anterior o None (inicio
        de episodio); los sigilos nunca viajan entre niveles."""
        self.compilado = compilado
        self.mundo = V.Mundo(compilado)
        self.rng = Rng(semilla)
        self.dificultad = P.dificultad_valida(dificultad)
        self._dif = P.DIFICULTADES[self.dificultad]
        self.progresion = P.normalizar_estado(progresion)
        self.modificadores = P.modificadores(self.progresion)
        self.vida_max = self.modificadores["vida_max"]
        inicio = None
        for cosa in compilado["nivel"]["cosas"]:
            if cosa["tipo"] == "inicio_jugador":
                inicio = cosa
        self.jugador = V.JugadorSim(self.mundo, inicio["pos"],
                                    inicio["angulo"])
        self.vida = VIDA_MAX
        self.armadura = 0.0
        self.tipo_armadura = ""
        self.municion = {"cartuchos": 50, "virotes": 0, "cristales": 0,
                         "aceite": 0, "nucleos": 0}
        self.armas = {"daga": True, "escopeta": True, "ballesta": False,
                      "cetro": False, "incensario": False, "canon": False}
        self.arma = ArmaEstado()
        self.sigilos = []
        if estado_jugador:
            self._importar_estado_jugador(estado_jugador)
        # efectos de entrada de cartas/reliquias (una sola vez)
        mods = self.modificadores
        if mods["armadura_inicial_extra"] > 0.0:
            if not self.tipo_armadura:
                self.tipo_armadura = "cuero"
            self.armadura = min(ARMADURA_MAX, self.armadura
                                + mods["armadura_inicial_extra"])
        if mods["curacion_inicial"] > 0.0:
            self.vida = min(self.vida_max,
                            self.vida + mods["curacion_inicial"])
        for tipo_mun, cantidad in mods["municion_inicial"].items():
            if cantidad:
                self.municion[tipo_mun] = min(
                    self._municion_max(tipo_mun),
                    self.municion[tipo_mun] + cantidad)
        self.escudo = mods["escudo_max"]
        self._ticks_sin_dano = 10 ** 9
        self.segundo_aliento_disponible = mods["segundo_aliento"]
        # veneno al jugador (araña): ticks exactos, ver aplicar_veneno
        self.veneno_ticks = 0
        self.veneno_dps = 0.0
        self._veneno_acumulado = 0.0
        self.enemigos = []
        self.destructibles = []
        self.recogidas = []
        self._jefe = None
        self._jefe_anunciado = False
        self._siguiente_id = 1
        enemigos_vistos = {}
        for cosa in compilado["nivel"]["cosas"]:
            if not P.cosa_aparece(cosa, self.dificultad):
                continue
            tipo = cosa["tipo"]
            if tipo.startswith("enemigo_"):
                enemigos_vistos[tipo] = enemigos_vistos.get(tipo, 0) + 1
                if not P.enemigo_presente(enemigos_vistos[tipo],
                                          self.dificultad):
                    continue
            if tipo.startswith("enemigo_") and tipo[8:] in ENEMIGOS:
                e = Enemigo(tipo[8:], cosa["pos"], cosa["angulo"],
                            self.mundo, self._siguiente_id)
                self._siguiente_id += 1
                self.enemigos.append(e)
            elif tipo.startswith("jefe_") and tipo[5:] in P.JEFES \
                    and P.JEFES[tipo[5:]]["jugable"]:
                # Fase 5: los 4 jefes son jugables con fases
                e = Enemigo(tipo[5:], cosa["pos"], cosa["angulo"],
                            self.mundo, self._siguiente_id,
                            defn=P.JEFES[tipo[5:]], es_jefe=True)
                self._siguiente_id += 1
                self.enemigos.append(e)
                self._jefe = e
            elif tipo in RECOGIDAS:
                self.recogidas.append(Recogida(tipo, cosa["pos"]))
        self.proyectiles = []
        self.eventos = []
        self.tick_count = 0
        self.muerto = False
        self.completado = False
        self.disparos = 0
        self.impactos = 0
        self.eliminados = 0
        # Fase 5: estado inicial de los jefes 2-4. El Cantor Mayor
        # nace con el escudo de cristales de la fase 1 levantado
        # (se pueden romper antes de despertarlo); la Madre pone
        # su primer huevo a los huevo_cada_ticks de estar despierta;
        # Vharok empieza en el suelo 180 ticks y despega.
        if self._jefe is not None:
            if self._jefe.tipo == "cantor_mayor":
                self._levantar_escudo(self._jefe, 1)
            elif self._jefe.tipo == "madre_aranas":
                self._jefe.ticks_huevo = P.params_fase_jefe(
                    "madre_aranas", 1)["huevo_cada_ticks"]
            elif self._jefe.tipo == "vharok_heraldo":
                self._jefe.modo_vuelo = "suelo"
                self._jefe.ticks_modo = 180
        # Fase 3: nivel vivo
        self.nivel_completado = False
        self.salida_secreta = False
        self.secretos_encontrados = set()
        self.secretos_total = compilado.get("secretos_total", 0)
        self.recogidas_iniciales = len(self.recogidas)
        self.recogidas_obtenidas = 0
        self.dano_recibido = 0.0
        self._dano_sector_acumulado = 0.0
        self._aplastado_acumulado = 0.0
        # centros de sectores secretos para ojo del Vigía/explorador
        self._secretos_pos = []
        for i, s in enumerate(compilado["nivel"]["sectores"]):
            if s["especial"] == "secreto":
                bucle = compilado["poligonos"][i][0]
                self._secretos_pos.append(
                    (i, (sum(p[0] for p in bucle) / len(bucle),
                         sum(p[1] for p in bucle) / len(bucle))))
        self._secreto_ultimo_aviso = {}

    # ------------------------------------------- estado entre niveles
    def _municion_max(self, tipo_mun):
        return P.municion_maxima(MUNICION_MAX[tipo_mun],
                                 self.modificadores)

    def _importar_estado_jugador(self, estado):
        self.vida = max(1.0, min(self.vida_max,
                                 float(estado.get("vida", VIDA_MAX))))
        self.armadura = max(0.0, min(ARMADURA_MAX,
                                     float(estado.get("armadura", 0.0))))
        tipo_arm = estado.get("tipo_armadura", "")
        self.tipo_armadura = tipo_arm if tipo_arm in ("cuero",
                                                      "placas") else ""
        if self.armadura <= 0.0:
            self.tipo_armadura = ""
        for arma_id, tiene in (estado.get("armas") or {}).items():
            if arma_id in self.armas:
                self.armas[arma_id] = bool(tiene)
        self.armas["daga"] = True
        for tipo_mun, cantidad in (estado.get("municion")
                                   or {}).items():
            if tipo_mun in self.municion:
                self.municion[tipo_mun] = max(
                    0, min(self._municion_max(tipo_mun),
                           int(cantidad)))
        for arma_id, carga in (estado.get("cargadores") or {}).items():
            if arma_id in self.arma.cargadores:
                self.arma.cargadores[arma_id] = max(
                    0, min(ARMAS[arma_id]["cargador"], int(carga)))
        actual = estado.get("arma_actual", "daga")
        self.arma.actual = actual if actual in ARMAS and \
            self.armas.get(actual) else "daga"
        # los sigilos no viajan entre niveles (diseño §7)

    def exportar_estado_jugador(self):
        """Estado serializable para el siguiente nivel del episodio:
        vida, armadura/tipo, armas, munición, cargadores y arma
        actual. Sin sigilos. La muerte/reintento la decide la UI
        con el estado de entrada al nivel."""
        return {
            "vida": self.vida, "vida_max": self.vida_max,
            "armadura": self.armadura,
            "tipo_armadura": self.tipo_armadura,
            "armas": dict(self.armas),
            "municion": dict(self.municion),
            "cargadores": dict(self.arma.cargadores),
            "arma_actual": self.arma.actual,
        }

    def exportar_progresion(self):
        """Progresión para el siguiente nivel: cartas consumidas,
        reliquias intactas."""
        estado, _consumidas = P.consumir_cartas(self.progresion)
        return estado

    @property
    def jefe_actual(self):
        """{"id", "nombre", "vida", "vida_max", "fase"} o None si
        no hay jefe jugable vivo en el nivel (barra de HUD)."""
        e = self._jefe
        if e is None or not e.vivo:
            return None
        params = P.params_fase_jefe(e.tipo, e.fase_jefe) or {}
        return {"id": e.tipo, "nombre": e.defn["nombre"],
                "vida": e.vida, "vida_max": e.defn["vida"],
                "fase": e.fase_jefe,
                "escudo_activo": e.escudo_activo,
                "cristales_vivos": len(self._destructibles_vivos(
                    "cristal_escudo")),
                "huevos_vivos": len(self._destructibles_vivos(
                    "huevo")),
                "modo_vuelo": e.modo_vuelo,
                "furia": bool(params.get("furia", False))}

    def enemigos_dormidos_automapa(self):
        """Campana de vigía: dormidos visibles en automapa. Sin la
        reliquia devuelve [] siempre."""
        if not self.modificadores["automapa_dormidos"]:
            return []
        return [{"id": e.id, "enemigo": e.tipo, "pos": (e.x, e.y)}
                for e in self.enemigos if e.estado == "dormido"]

    # ---------------------------------------------------------- utilidades
    def _evento(self, tipo, **datos):
        e = {"tipo": tipo, "tick": self.tick_count}
        e.update(datos)
        self.eventos.append(e)

    def pos_jugador(self):
        return (self.jugador.x, self.jugador.y)

    def ojo_jugador(self):
        return self.jugador.z + V.EYE_HEIGHT

    def enemigos_vivos(self):
        return [e for e in self.enemigos if e.vivo]

    # --------------------------------------------------------------- ruido
    def hacer_ruido(self, origen, radio):
        radio = radio * self.modificadores["radio_alerta_mult"]
        if radio <= 0.0:
            return []
        alcanzados = sectores_alcanzados_por_sonido(self.mundo, origen,
                                                    radio)
        despertados = []
        for e in self.enemigos:
            if e.estado != "dormido":
                continue
            entrada = alcanzados.get(e.sector)
            if entrada is None:
                continue
            coste, punto = entrada
            # coste hasta la entrada del sector + tramo hasta el enemigo
            if coste + math.hypot(e.x - punto[0],
                                  e.y - punto[1]) <= radio:
                self._despertar(e, "sonido")
                despertados.append(e.id)
        return despertados

    def _despertar(self, enemigo, motivo):
        if enemigo.estado == "dormido":
            enemigo.estado = "alerta"
            enemigo.temporizador = self._dif["reaccion_ticks"] + \
                self.modificadores["reaccion_extra_ticks"]
            enemigo.ultima_pos_jugador = self.pos_jugador()
            self._evento("enemigo_despierta", id=enemigo.id,
                         enemigo=enemigo.tipo, motivo=motivo)

    # ---------------------------------------------------------------- daño
    def danar_jugador(self, dano, fuente, desde=None,
                      ignorar_armadura=False):
        """Resistencia (corazón de brasa) reduce todo el daño
        entrante; el escudo del umbral absorbe antes que la
        armadura; el veneno ignora la armadura pero no el escudo.
        Segundo aliento revive una sola vez por nivel."""
        if self.muerto or dano <= 0.0:
            return
        dano = dano * (1.0 - self.modificadores["resistencia"])
        self._ticks_sin_dano = 0
        if self.escudo > 0.0:
            absorbido = min(self.escudo, dano)
            self.escudo -= absorbido
            dano -= absorbido
            self._evento("escudo_absorbe", dano=absorbido,
                         escudo=self.escudo, fuente=fuente)
            if dano <= 0.0:
                return
        antes = self.vida
        if ignorar_armadura:
            self.vida = max(0.0, self.vida - dano)
        else:
            self.vida, self.armadura = aplicar_dano_jugador(
                self.vida, self.armadura, self.tipo_armadura, dano)
        angulo = None
        if desde is not None:
            angulo = math.atan2(desde[1] - self.jugador.y,
                                desde[0] - self.jugador.x)
        self.dano_recibido += antes - self.vida
        self._evento("jugador_danado", dano=antes - self.vida,
                     fuente=fuente, angulo_desde=angulo)
        if self.vida <= 0.0:
            if self.segundo_aliento_disponible:
                self.segundo_aliento_disponible = False
                self.vida = min(
                    self.vida_max,
                    self.modificadores["segundo_aliento_vida"])
                self.veneno_ticks = 0
                self.veneno_dps = 0.0
                self._veneno_acumulado = 0.0
                self._evento("segundo_aliento", vida=self.vida,
                             fuente=fuente)
                return
            self.muerto = True
            self._evento("jugador_muere", fuente=fuente)

    def aplicar_veneno_jugador(self, dps, duracion_ticks, fuente):
        """Veneno al jugador con ticks exactos: dps durante
        duracion_ticks, aplicado en trozos de 1 punto (el resto al
        expirar). Refrescar conserva el dps mayor y la duración
        mayor. Frasco antiveneno lo bloquea entero."""
        if self.muerto or dps <= 0.0 or duracion_ticks <= 0:
            return False
        if self.modificadores["inmunidad_veneno"]:
            self._evento("veneno_bloqueado", fuente=fuente)
            return False
        self.veneno_dps = max(self.veneno_dps, dps)
        self.veneno_ticks = max(self.veneno_ticks, duracion_ticks)
        self._evento("veneno_aplicado", dps=self.veneno_dps,
                     duracion_ticks=self.veneno_ticks, fuente=fuente)
        return True

    def _tick_veneno_jugador(self):
        if self.veneno_ticks <= 0 or self.muerto:
            return
        self.veneno_ticks -= 1
        self._veneno_acumulado += self.veneno_dps * DT
        if self._veneno_acumulado >= 1.0 - 1e-9 or \
                self.veneno_ticks == 0:
            dano = self._veneno_acumulado
            self._veneno_acumulado = 0.0
            self._evento("veneno_tick", dano=dano,
                         ticks_restantes=self.veneno_ticks)
            self.danar_jugador(dano, "veneno", ignorar_armadura=True)
        if self.veneno_ticks == 0:
            self.veneno_dps = 0.0
            self._evento("veneno_termina")

    def _tick_escudo(self):
        self._ticks_sin_dano += 1
        escudo_max = self.modificadores["escudo_max"]
        if escudo_max > 0.0 and self.escudo < escudo_max and \
                self._ticks_sin_dano > \
                self.modificadores["escudo_regen_espera_ticks"]:
            self.escudo = min(
                escudo_max, self.escudo + self.modificadores[
                    "escudo_regen_por_segundo"] * DT)

    def danar_enemigo(self, enemigo, dano, fuente,
                      ignorar_armadura_enemiga=False):
        """La armadura del verdugo (30 %) reduce el daño entrante
        salvo el veneno del filo de ceniza y el aplastamiento, que
        la ignoran. Devuelve True si el daño entró."""
        if not enemigo.vivo or dano <= 0.0:
            return False
        if enemigo.tipo == "cantor_mayor" and enemigo.escudo_activo:
            # escudo de cristales: invulnerable (factor 0,0 del
            # catálogo) mientras quede un cristal vivo
            params = self._params_enemigo(enemigo)
            factor = params.get("escudo_factor_dano", 0.0)
            enemigo.flash_dano = 6
            self._evento("escudo_bloquea", id=enemigo.id,
                         dano_bruto=dano, fuente=fuente,
                         cristales_vivos=len(
                             self._destructibles_vivos(
                                 "cristal_escudo")))
            if factor <= 0.0:
                return False
            dano = dano * factor
        dano_bruto = dano
        if not ignorar_armadura_enemiga:
            dano = dano * (1.0 - enemigo.defn.get("armadura_pct", 0.0))
        enemigo.vida -= dano
        enemigo.flash_dano = 6
        self._evento("enemigo_danado", id=enemigo.id, dano=dano,
                     dano_bruto=dano_bruto, fuente=fuente,
                     pos=(enemigo.x, enemigo.y))
        if enemigo.vida <= 0.0:
            enemigo.estado = "muerto"
            enemigo.muerto_tick = self.tick_count
            enemigo.veneno_ticks = 0
            self.eliminados += 1
            self._evento("enemigo_muere", id=enemigo.id,
                         enemigo=enemigo.tipo,
                         pos=(enemigo.x, enemigo.y))
            if enemigo.es_jefe:
                self._evento("jefe_muere", id=enemigo.id,
                             jefe=enemigo.tipo,
                             nombre=enemigo.defn["nombre"])
                # sus destructibles se marchitan con él: los
                # huevos no eclosionan tras la Madre y el escudo
                # del Cantor Mayor cae con su dueño
                for d in self.destructibles:
                    if d.vivo and d.jefe_id == enemigo.id:
                        d.vida = 0.0
                        self._evento(
                            "huevo_destruido" if d.tipo == "huevo"
                            else "cristal_destruido",
                            id=d.id, jefe=enemigo.id,
                            pos=(d.x, d.y), motivo="jefe_muerto")
                enemigo.escudo_activo = False
            prob_botin = min(1.0, enemigo.defn["prob_botin"]
                             + self.modificadores["prob_botin_extra"])
            if self.rng.probabilidad(prob_botin):
                self.recogidas.append(Recogida(enemigo.defn["botin"],
                                               (enemigo.x, enemigo.y)))
                self._evento("botin", recogida=enemigo.defn["botin"],
                             pos=(enemigo.x, enemigo.y))
            if not self.enemigos_vivos() and self.enemigos and \
                    self.compilado["nivel"]["episodio"] == 0:
                self.completado = True
                self._evento("arena_completada")
            return True
        if enemigo.es_jefe:
            self._comprobar_fase_jefe(enemigo)
        if enemigo.estado == "dormido":
            self._despertar(enemigo, "dano")
        elif enemigo.estado == "ataque" and enemigo.tipo in (
                "cantor", "cantor_mayor") \
                and self.rng.probabilidad(enemigo.defn["prob_dolor"]):
            # el canto de resurrección sí se interrumpe con dolor
            enemigo.estado = "dolor"
            enemigo.temporizador = enemigo.defn["dolor_ticks"]
            enemigo.objetivo_resurreccion = -1
            self._evento("cantor_interrumpido", id=enemigo.id)
        elif enemigo.estado not in ("ataque", "dolor") and \
                self.rng.probabilidad(enemigo.defn["prob_dolor"]):
            enemigo.estado = "dolor"
            enemigo.temporizador = enemigo.defn["dolor_ticks"]
        enemigo.ultima_pos_jugador = self.pos_jugador()
        return True

    # ------------------------------------------------------------- jefe
    def _comprobar_fase_jefe(self, jefe):
        nueva = P.fase_jefe(jefe.tipo, jefe.vida, jefe.defn["vida"])
        if nueva <= jefe.fase_jefe:
            return
        # cruzar dos umbrales de un golpe dispara ambas llamadas
        for fase in range(jefe.fase_jefe + 1, nueva + 1):
            params = P.params_fase_jefe(jefe.tipo, fase)
            self._evento("jefe_fase", id=jefe.id, jefe=jefe.tipo,
                         fase=fase, vida=jefe.vida,
                         vida_max=jefe.defn["vida"])
            if params and params["llamada_acolitos"] > 0 and \
                    fase not in jefe.umbrales_llamada:
                jefe.umbrales_llamada.add(fase)
                self._llamar_acolitos(jefe,
                                      params["llamada_acolitos"])
            if params and params.get("llamada_cuervos", 0) > 0 and \
                    fase not in jefe.umbrales_llamada:
                jefe.umbrales_llamada.add(fase)
                self._llamar_enemigos(jefe,
                                      params["llamada_cuervos"],
                                      "cuervo",
                                      "jefe_llama_cuervos")
            if jefe.tipo == "cantor_mayor" and fase == nueva:
                # el escudo de cristales renace en cada fase: hay
                # que romperlo para volver a herirlo
                self._levantar_escudo(jefe, fase)
            if params and params.get("furia"):
                self._evento("jefe_furia", id=jefe.id,
                             jefe=jefe.tipo, fase=fase)
        jefe.fase_jefe = nueva

    def _posicion_llamada_valida(self, jefe, pos):
        sector = self.mundo.sector_en(pos)
        if sector < 0:
            return False
        if abs(self.mundo.suelo_en(sector)
               - self.mundo.suelo_en(jefe.sector)) > V.STEP_HEIGHT:
            return False
        nav = self.compilado["navegacion"]
        cx = int(math.floor((pos[0] - nav["origen"][0]) / nav["celda"]))
        cy = int(math.floor((pos[1] - nav["origen"][1]) / nav["celda"]))
        filas = nav["filas"]
        if not (0 <= cy < len(filas) and 0 <= cx < len(filas[0])
                and filas[cy][cx] == "."):
            return False
        if math.hypot(pos[0] - self.jugador.x,
                      pos[1] - self.jugador.y) < 2.5:
            return False
        for otro in self.enemigos:
            if otro.vivo and math.hypot(pos[0] - otro.x,
                                        pos[1] - otro.y) < 0.9:
                return False
        return hay_linea_vista(self.mundo, (jefe.x, jefe.y),
                               jefe.z + 1.0, pos,
                               self.mundo.suelo_en(sector) + 1.0)

    def _llamar_acolitos(self, jefe, cantidad):
        self._llamar_enemigos(jefe, cantidad, "acolito",
                              "jefe_llama_acolitos")

    def _llamar_enemigos(self, jefe, cantidad, tipo, evento_llamada):
        """Posiciones deterministas: anillos de 2,5 y 3,5 m en 8
        direcciones fijas alrededor del jefe, validadas (sector,
        suelo, rejilla navegable, lejos del jugador y de otros
        enemigos, con línea de vista). Si ninguna vale, aparece
        junto al jefe. Los cuervos nacen ya en vuelo."""
        ids = []
        for _ in range(cantidad):
            pos = None
            for radio in (2.5, 3.5):
                for grados in (45, 135, 225, 315, 0, 90, 180, 270):
                    candidata = (
                        jefe.x + radio * math.cos(math.radians(grados)),
                        jefe.y + radio * math.sin(math.radians(grados)))
                    if self._posicion_llamada_valida(jefe, candidata):
                        pos = candidata
                        break
                if pos is not None:
                    break
            if pos is None:
                pos = (jefe.x + 0.9, jefe.y)
            e = Enemigo(tipo, pos, 0, self.mundo,
                        self._siguiente_id)
            self._siguiente_id += 1
            e.estado = "persecucion"
            e.ultima_pos_jugador = self.pos_jugador()
            e.yaw = math.atan2(self.jugador.y - e.y,
                               self.jugador.x - e.x)
            if e.defn["altura_vuelo"] > 0.0:
                e.modo_vuelo = "vuelo"
                e.altura_vuelo = e.defn["altura_vuelo"]
                e.z = self.mundo.suelo_en(e.sector) + e.altura_vuelo
            self.enemigos.append(e)
            ids.append(e.id)
            self._evento("enemigo_aparece", id=e.id, enemigo=tipo,
                         pos=pos)
        self._evento(evento_llamada, id=jefe.id,
                     jefe=jefe.tipo, cantidad=cantidad, ids=ids)

    def _params_enemigo(self, e):
        """Parámetros efectivos: el jefe usa su fase actual."""
        if e.es_jefe:
            params = P.params_fase_jefe(e.tipo, e.fase_jefe)
            if params:
                return params
        return e.defn

    def _enfriamiento_escalado(self, e):
        base = self._params_enemigo(e)["enfriamiento_ticks"]
        return max(1, int(round(base
                                * self._dif["enfriamiento_mult"])))

    # --------------------------------------- destructibles de jefe
    def _destructibles_vivos(self, tipo=None):
        return [d for d in self.destructibles if d.vivo
                and (tipo is None or d.tipo == tipo)]

    def _crear_destructible(self, tipo, pos, vida, radio, altura,
                            temporizador, jefe):
        d = Destructible(self._siguiente_id, tipo, pos, self.mundo,
                         vida, radio, altura, temporizador, jefe.id)
        self._siguiente_id += 1
        self.destructibles.append(d)
        return d

    def _posicion_destructible_valida(self, jefe, pos):
        if not self._posicion_llamada_valida(jefe, pos):
            return False
        for d in self.destructibles:
            if d.vivo and math.hypot(pos[0] - d.x,
                                     pos[1] - d.y) < 1.2:
                return False
        return True

    def _levantar_escudo(self, jefe, fase):
        """Cristales del Cantor Mayor en anillo determinista
        (radio 7 m, con 5/9/11/4 de reserva) alrededor del jefe,
        validados como una llamada; si ninguna posición vale, el
        cristal nace a 2,5 m del jefe en su dirección del anillo.
        Mientras quede uno vivo el jefe es invulnerable."""
        params = P.params_fase_jefe(jefe.tipo, fase)
        ids = []
        for i in range(params["cristales"]):
            grados = (fase - 1) * 30.0 + i * 360.0 / params[
                "cristales"]
            pos = None
            for radio in (7.0, 5.0, 9.0, 11.0, 4.0):
                for giro in (0.0, 20.0, -20.0, 45.0, -45.0):
                    ang = math.radians(grados + giro)
                    candidata = (jefe.x + radio * math.cos(ang),
                                 jefe.y + radio * math.sin(ang))
                    if self._posicion_destructible_valida(
                            jefe, candidata):
                        pos = candidata
                        break
                if pos is not None:
                    break
            if pos is None:
                ang = math.radians(grados)
                pos = (jefe.x + 2.5 * math.cos(ang),
                       jefe.y + 2.5 * math.sin(ang))
            d = self._crear_destructible(
                "cristal_escudo", pos, params["cristal_vida"],
                0.5, 2.2, 0, jefe)
            ids.append(d.id)
        jefe.escudo_activo = True
        self._evento("escudo_cristales_levanta", id=jefe.id,
                     jefe=jefe.tipo, fase=fase, cristales=ids)

    def _poner_huevo(self, madre):
        """Huevo de la Madre en anillo determinista que rota con
        cada puesta (2,2/3,2/4,2 m), validado como una llamada."""
        params = self._params_enemigo(madre)
        base = madre.huevos_puestos * 60.0
        pos = None
        for radio in (2.2, 3.2, 4.2):
            for giro in (0.0, 45.0, 90.0, 135.0, 180.0, 225.0,
                         270.0, 315.0):
                ang = math.radians(base + giro)
                candidata = (madre.x + radio * math.cos(ang),
                             madre.y + radio * math.sin(ang))
                if self._posicion_destructible_valida(madre,
                                                      candidata):
                    pos = candidata
                    break
            if pos is not None:
                break
        if pos is None:
            pos = (madre.x + 1.5, madre.y)
        d = self._crear_destructible(
            "huevo", pos, params["huevo_vida"], 0.45, 0.9,
            params["huevo_eclosion_ticks"], madre)
        madre.huevos_puestos += 1
        self._evento("huevo_puesto", id=d.id, jefe=madre.id,
                     pos=pos,
                     eclosion_ticks=params["huevo_eclosion_ticks"],
                     huevos_vivos=len(self._destructibles_vivos(
                         "huevo")))

    def danar_destructible(self, d, dano, fuente):
        if not d.vivo or dano <= 0.0:
            return False
        d.vida -= dano
        d.flash_dano = 6
        self._evento("destructible_danado", id=d.id,
                     destructible=d.tipo, dano=dano, fuente=fuente,
                     pos=(d.x, d.y), vida=max(0.0, d.vida))
        if d.vida <= 0.0:
            self._evento("huevo_destruido" if d.tipo == "huevo"
                         else "cristal_destruido",
                         id=d.id, jefe=d.jefe_id, pos=(d.x, d.y),
                         motivo="dano")
            if d.tipo == "cristal_escudo" and not \
                    self._destructibles_vivos("cristal_escudo"):
                jefe = self._jefe
                if jefe is not None and jefe.vivo and \
                        jefe.escudo_activo:
                    jefe.escudo_activo = False
                    self._evento("escudo_cristales_cae", id=jefe.id,
                                 jefe=jefe.tipo,
                                 fase=jefe.fase_jefe)
        return True

    def _tick_destructibles(self):
        for d in list(self.destructibles):
            if d.flash_dano > 0:
                d.flash_dano -= 1
            if not d.vivo or d.tipo != "huevo":
                continue
            d.temporizador -= 1
            if d.temporizador > 0:
                continue
            d.vida = 0.0
            e = Enemigo("arana", (d.x, d.y), 0, self.mundo,
                        self._siguiente_id)
            self._siguiente_id += 1
            e.estado = "persecucion"
            e.ultima_pos_jugador = self.pos_jugador()
            e.yaw = math.atan2(self.jugador.y - e.y,
                               self.jugador.x - e.x)
            self.enemigos.append(e)
            self._evento("huevo_eclosiona", id=d.id, arana=e.id,
                         pos=(d.x, d.y))
            self._evento("enemigo_aparece", id=e.id,
                         enemigo="arana", pos=(d.x, d.y))

    def _explosion(self, centro, z, dano_base, radio_area, fuente):
        self._evento("explosion", pos=centro, z=z, radio=radio_area)
        for e in list(self.enemigos):
            if not e.vivo:
                continue
            dist = math.hypot(e.x - centro[0], e.y - centro[1])
            dano = dano_area(dano_base, dist, radio_area)
            if dano > 0.0 and hay_linea_vista(
                    self.mundo, centro, z, (e.x, e.y),
                    e.z + e.defn["altura"] * 0.6):
                self.danar_enemigo(e, dano, fuente)
        for d in list(self.destructibles):
            if not d.vivo:
                continue
            dist = math.hypot(d.x - centro[0], d.y - centro[1])
            dano = dano_area(dano_base, dist, radio_area)
            if dano > 0.0 and hay_linea_vista(
                    self.mundo, centro, z, (d.x, d.y),
                    d.z + d.altura * 0.6):
                self.danar_destructible(d, dano, fuente)
        dist_j = math.hypot(self.jugador.x - centro[0],
                            self.jugador.y - centro[1])
        dano_j = dano_area(dano_base, dist_j, radio_area)
        if dano_j > 0.0 and hay_linea_vista(
                self.mundo, centro, z, self.pos_jugador(),
                self.ojo_jugador()):
            self.danar_jugador(dano_j, fuente, desde=centro)

    # --------------------------------------------------------------- armas
    def _puede_disparar(self):
        if self.arma.estado != "reposo" or self.muerto:
            return False
        defn = ARMAS[self.arma.actual]
        if defn["municion"]:
            if defn["cargador"] > 0:
                return self.arma.cargadores[self.arma.actual] > 0
            if self.arma.actual == "incensario":
                return self.municion["aceite"] >= ACEITE_POR_SEGUNDO * DT
            return self.municion[defn["municion"]] > 0
        return True

    def _iniciar_recarga(self):
        defn = ARMAS[self.arma.actual]
        if defn["cargador"] <= 0 or self.arma.estado != "reposo":
            return False
        if self.arma.cargadores[self.arma.actual] >= defn["cargador"]:
            return False
        if self.municion[defn["municion"]] <= 0:
            return False
        self.arma.estado = "recargando"
        self.arma.temporizador = max(1, int(round(
            defn["recarga_ticks"]
            * self.modificadores["recarga_mult"])))
        self._evento("recarga_inicio", arma=self.arma.actual)
        return True

    def _completar_recarga(self):
        defn = ARMAS[self.arma.actual]
        falta = defn["cargador"] - self.arma.cargadores[self.arma.actual]
        carga = min(falta, self.municion[defn["municion"]])
        self.arma.cargadores[self.arma.actual] += carga
        self.municion[defn["municion"]] -= carga
        self._evento("recarga_fin", arma=self.arma.actual)

    def _cambiar_arma(self, destino):
        if destino not in ARMAS or not self.armas.get(destino):
            return False
        if destino == self.arma.actual and not self.arma.pendiente:
            return False
        if self.arma.estado in ("bajando", "subiendo"):
            self.arma.pendiente = destino
            return True
        self.arma.estado = "bajando"
        self.arma.temporizador = CAMBIO_ARMA_TICKS // 2
        self.arma.pendiente = destino
        self._evento("arma_baja", arma=self.arma.actual)
        return True

    def _disparar(self, yaw, pitch):
        nombre = self.arma.actual
        defn = ARMAS[nombre]
        origen = self.pos_jugador()
        ojo = self.ojo_jugador()
        if defn["tipo"] != "chorro":
            self.disparos += defn["perdigones"] \
                if defn["tipo"] == "hitscan" else 1
        self._evento("disparo", arma=nombre, pos=origen)
        if defn["radio_alerta"] > 0.0:
            self.hacer_ruido(origen, defn["radio_alerta"])
        if defn["cargador"] > 0:
            self.arma.cargadores[nombre] -= 1
        elif defn["municion"] and nombre != "incensario":
            self.municion[defn["municion"]] -= 1
        if defn["tipo"] == "cuerpo_a_cuerpo":
            alcance = defn["alcance"] \
                + self.modificadores["alcance_daga_extra"]
            mejor, mejor_dist = None, alcance
            # blancos: enemigos y destructibles de jefe (huevos y
            # cristales se rompen también a daga)
            blancos = [(e, e.defn["radio"], e.defn["altura"])
                       for e in self.enemigos_vivos()]
            blancos += [(d, d.radio, d.altura)
                        for d in self._destructibles_vivos()]
            for e, radio_e, altura_e in blancos:
                dist = math.hypot(e.x - origen[0], e.y - origen[1])
                if dist > alcance + radio_e:
                    continue
                if abs(e.z - self.jugador.z) > 1.6:
                    continue  # cuervo/Vharok en vuelo: daga no llega
                ang = math.atan2(e.y - origen[1], e.x - origen[0])
                dif = abs((ang - yaw + math.pi) % (2 * math.pi) - math.pi)
                if dif > math.radians(50.0):
                    continue
                if dist < mejor_dist and hay_linea_vista(
                        self.mundo, origen, ojo, (e.x, e.y),
                        e.z + altura_e * 0.6):
                    mejor, mejor_dist = e, dist
            if mejor is not None:
                self.impactos += 1
                dano_daga = self.rng.rango(defn["dano_min"],
                                           defn["dano_max"])
                if isinstance(mejor, Destructible):
                    self.danar_destructible(mejor, dano_daga, nombre)
                else:
                    self.danar_enemigo(mejor, dano_daga, nombre)
                if not isinstance(mejor, Destructible) and \
                        mejor.vivo and \
                        self.modificadores["daga_veneno_dps"] > 0.0:
                    mejor.veneno_dps = max(
                        mejor.veneno_dps,
                        self.modificadores["daga_veneno_dps"])
                    mejor.veneno_ticks = max(
                        mejor.veneno_ticks,
                        self.modificadores["daga_veneno_ticks"])
                    self._evento("enemigo_envenenado", id=mejor.id,
                                 dps=mejor.veneno_dps,
                                 duracion_ticks=mejor.veneno_ticks)
            else:
                self._evento("impacto_aire", arma=nombre)
        elif defn["tipo"] == "hitscan":
            dispersion = defn["dispersion_grados"] \
                * self.modificadores["dispersion_mult"]
            for _ in range(defn["perdigones"]):
                desvio_yaw = math.radians(self.rng.rango(
                    -dispersion, dispersion))
                desvio_pitch = math.radians(self.rng.rango(
                    -dispersion, dispersion)) * 0.6
                self._hitscan(yaw + desvio_yaw, pitch + desvio_pitch,
                              defn, nombre)
        elif defn["tipo"] == "proyectil":
            direccion = (math.cos(yaw), math.sin(yaw))
            self.proyectiles.append(Proyectil(
                (origen[0] + direccion[0] * 0.5,
                 origen[1] + direccion[1] * 0.5),
                ojo - 0.1, direccion, math.tan(pitch),
                defn["velocidad_proyectil"], defn["dano_max"],
                defn["radio_area"], True, nombre))
        elif defn["tipo"] == "chorro":
            self.municion["aceite"] = max(
                0.0, self.municion["aceite"] - ACEITE_POR_SEGUNDO * DT)
            blancos = [(e, e.defn["radio"], e.defn["altura"])
                       for e in self.enemigos_vivos()]
            blancos += [(d, d.radio, d.altura)
                        for d in self._destructibles_vivos()]
            for e, radio_e, altura_e in blancos:
                dist = math.hypot(e.x - origen[0], e.y - origen[1])
                if dist > defn["alcance"] + radio_e:
                    continue
                ang = math.atan2(e.y - origen[1], e.x - origen[0])
                dif = abs((ang - yaw + math.pi) % (2 * math.pi) - math.pi)
                if dif > math.radians(defn["dispersion_grados"]):
                    continue
                if hay_linea_vista(self.mundo, origen, ojo, (e.x, e.y),
                                   e.z + altura_e * 0.6):
                    # el chorro no cuenta para la precisión
                    if isinstance(e, Destructible):
                        self.danar_destructible(
                            e, defn["dano_max"] * DT, nombre)
                    else:
                        self.danar_enemigo(
                            e, defn["dano_max"] * DT, nombre)
        if nombre != "incensario":
            self.arma.estado = "disparando"
            self.arma.temporizador = defn["cadencia_ticks"]

    def _hitscan(self, yaw, pitch, defn, nombre):
        origen = self.pos_jugador()
        ojo = self.ojo_jugador()
        direccion = (math.cos(yaw), math.sin(yaw))
        pendiente = math.tan(pitch)
        t_pared = distancia_pared(self.mundo, origen, direccion, ojo,
                                  pendiente, defn["alcance"])
        limite = t_pared if t_pared is not None else defn["alcance"]
        mejor, mejor_t = None, limite
        blancos = [(e, e.defn["radio"], e.defn["altura"])
                   for e in self.enemigos_vivos()]
        blancos += [(d, d.radio, d.altura)
                    for d in self._destructibles_vivos()]
        for e, radio_e, altura_e in blancos:
            rx, ry = e.x - origen[0], e.y - origen[1]
            t = rx * direccion[0] + ry * direccion[1]
            if t <= 0.0 or t > mejor_t:
                continue
            perp = abs(rx * direccion[1] - ry * direccion[0])
            if perp > radio_e:
                continue
            z = ojo + pendiente * t
            if e.z - 0.1 <= z <= e.z + altura_e:
                mejor, mejor_t = e, t
        if mejor is not None:
            self.impactos += 1
            dano = self.rng.rango(defn["dano_min"], defn["dano_max"])
            if nombre == "escopeta":
                dano *= self.modificadores["dano_escopeta_mult"]
            if isinstance(mejor, Destructible):
                self._evento("impacto_destructible", id=mejor.id,
                             pos=(mejor.x, mejor.y))
                self.danar_destructible(mejor, dano, nombre)
            else:
                self._evento("impacto_enemigo", id=mejor.id,
                             pos=(mejor.x, mejor.y))
                self.danar_enemigo(mejor, dano, nombre)
        elif t_pared is not None:
            self._evento("impacto_pared",
                         pos=(origen[0] + direccion[0] * t_pared,
                              origen[1] + direccion[1] * t_pared),
                         z=ojo + pendiente * t_pared)

    # ------------------------------------------------------------ enemigos
    def _ve_al_jugador(self, e):
        if self.muerto:
            return False
        dx = self.jugador.x - e.x
        dy = self.jugador.y - e.y
        dist = math.hypot(dx, dy)
        if dist > RANGO_VISTA * self.modificadores["rango_vista_mult"]:
            return False
        if dist > 1.2:
            ang = math.atan2(dy, dx)
            dif = abs((ang - e.yaw + math.pi) % (2 * math.pi) - math.pi)
            if dif > math.radians(CONO_VISTA_GRADOS / 2.0):
                return False
        return hay_linea_vista(self.mundo, (e.x, e.y),
                               e.z + e.defn["altura"] * 0.85,
                               self.pos_jugador(), self.ojo_jugador())

    def _mover_enemigo(self, e, destino, velocidad):
        dx, dy = destino[0] - e.x, destino[1] - e.y
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            return
        paso = min(dist, velocidad * DT)
        delta = (dx / dist * paso, dy / dist * paso)
        volando = e.altura_vuelo > 0.05
        nueva = self.mundo.mover_circulo((e.x, e.y), delta,
                                         e.defn["radio"], e.z,
                                         not volando)
        # separación entre enemigos (no si hay diferencia de altura:
        # el cuervo en vuelo pasa por encima) y con el jugador
        for otro in self.enemigos:
            if otro is e or not otro.vivo:
                continue
            if abs(e.z - otro.z) > 1.2:
                continue
            ddx, ddy = nueva[0] - otro.x, nueva[1] - otro.y
            d = math.hypot(ddx, ddy)
            minimo = e.defn["radio"] + otro.defn["radio"]
            if 1e-9 < d < minimo:
                nueva = (otro.x + ddx / d * minimo,
                         otro.y + ddy / d * minimo)
        if e.altura_vuelo <= 1.0:
            ddx, ddy = nueva[0] - self.jugador.x, nueva[1] - self.jugador.y
            d = math.hypot(ddx, ddy)
            minimo = e.defn["radio"] + V.PLAYER_RADIUS
            if 1e-9 < d < minimo:
                nueva = (self.jugador.x + ddx / d * minimo,
                         self.jugador.y + ddy / d * minimo)
        # revalidar contra paredes tras la separación
        nueva = self.mundo.mover_circulo((e.x, e.y),
                                         (nueva[0] - e.x, nueva[1] - e.y),
                                         e.defn["radio"], e.z,
                                         not volando)
        e.x, e.y = nueva
        sector = self.mundo.sector_en((e.x, e.y))
        if sector >= 0:
            e.sector = sector
            suelo = self.mundo.suelo_en(sector)
            if e.defn["altura_vuelo"] > 0.0:
                e.z = suelo + e.altura_vuelo
            elif abs(suelo - e.z) <= V.STEP_HEIGHT:
                e.z = suelo

    def _resurreccion_max(self, cantor):
        """Cantor normal: 1 vez por enemigo. Cantor Mayor: hasta
        resurreccion_max (2) por enemigo de su arena."""
        if cantor.es_jefe:
            return self._params_enemigo(cantor).get(
                "resurreccion_max", RESURRECCION_MAX_POR_ENEMIGO)
        return RESURRECCION_MAX_POR_ENEMIGO

    def _cadaver_resucitable(self, cantor):
        """Caído elegible más cercano dentro del alcance del canto,
        con línea de vista. Nunca un jefe; el cantor normal nunca
        resucita a otro cantor, el Cantor Mayor sí a cantores
        normales de su arena. Tope por enemigo: _resurreccion_max."""
        mejor, mejor_dist = None, cantor.defn["alcance_ataque"]
        maximo = self._resurreccion_max(cantor)
        for otro in self.enemigos:
            if otro.vivo or otro.es_jefe:
                continue
            if cantor.tipo == "cantor" and otro.tipo == "cantor":
                continue
            if otro.veces_resucitado >= maximo:
                continue
            dist = math.hypot(otro.x - cantor.x, otro.y - cantor.y)
            if dist <= mejor_dist and hay_linea_vista(
                    self.mundo, (cantor.x, cantor.y),
                    cantor.z + cantor.defn["altura"] * 0.85,
                    (otro.x, otro.y), otro.z + 0.5):
                mejor, mejor_dist = otro, dist
        return mejor

    def _tick_veneno_enemigo(self, e):
        if e.veneno_ticks <= 0 or not e.vivo:
            return
        e.veneno_ticks -= 1
        e._veneno_acumulado += e.veneno_dps * DT
        if e._veneno_acumulado >= 1.0 - 1e-9 or e.veneno_ticks == 0:
            dano = e._veneno_acumulado
            e._veneno_acumulado = 0.0
            self.danar_enemigo(e, dano, "filo_ceniza",
                               ignorar_armadura_enemiga=True)
        if e.veneno_ticks == 0:
            e.veneno_dps = 0.0

    def _tick_picado(self, e):
        """Picado del cuervo: vuela al punto donde estaba el jugador
        al empezar (esquivable), desciende a 0,6 m y golpea 12
        (x dificultad) si pasa a 1,0 m del jugador ya bajo."""
        e.ticks_picado += 1
        objetivo = e.objetivo_picado or self.pos_jugador()
        suelo = self.mundo.suelo_en(e.sector)
        e.altura_vuelo = max(
            CUERVO_ALTURA_PICADO,
            e.altura_vuelo - CUERVO_DESCENSO_PICADO_POR_SEGUNDO * DT)
        e.z = suelo + e.altura_vuelo
        self._mover_enemigo(e, objetivo, e.defn["velocidad_picado"])
        dist_j = math.hypot(self.jugador.x - e.x, self.jugador.y - e.y)
        dist_obj = math.hypot(objetivo[0] - e.x, objetivo[1] - e.y)
        impacto = dist_j <= CUERVO_PICADO_RADIO_IMPACTO and \
            e.altura_vuelo <= 1.4 and not self.muerto
        if impacto or dist_obj < 0.5 or \
                e.ticks_picado >= CUERVO_PICADO_MAX_TICKS:
            if impacto:
                self._evento("cuervo_picado_impacta", id=e.id)
                self.danar_jugador(
                    e.defn["dano"] * self._dif["dano_enemigo_mult"],
                    e.tipo, desde=(e.x, e.y))
            else:
                self._evento("cuervo_picado_falla", id=e.id)
            e.modo_vuelo = "recuperacion"
            e.objetivo_picado = None
            e.enfriamiento = self._enfriamiento_escalado(e)

    def _tick_vuelo_vharok(self, e):
        """Ciclo de Vharok: suelo (vulnerable a daga) -> despegue
        (2,5 m/s) -> vuelo a altura_vuelo (3,2 m: la daga no lo
        alcanza, aliento en cono) -> aterrizaje (3,0 m/s) -> suelo.
        Duraciones de vuelo/suelo por fase; si la fase cambia a
        mitad de ciclo, la cuenta en curso se respeta."""
        params = self._params_enemigo(e)
        suelo = self.mundo.suelo_en(e.sector)
        if e.modo_vuelo == "suelo":
            e.ticks_modo -= 1
            if e.ticks_modo <= 0:
                e.modo_vuelo = "despegue"
                self._evento("jefe_despega", id=e.id, jefe=e.tipo,
                             fase=e.fase_jefe)
        elif e.modo_vuelo == "despegue":
            e.altura_vuelo = min(
                e.defn["altura_vuelo"],
                e.altura_vuelo + 2.5 * DT)
            if e.altura_vuelo >= e.defn["altura_vuelo"] - 1e-9:
                e.modo_vuelo = "vuelo"
                e.ticks_modo = params["vuelo_ticks"]
                self._evento("jefe_en_vuelo", id=e.id, jefe=e.tipo,
                             altura=e.altura_vuelo)
        elif e.modo_vuelo == "vuelo":
            e.ticks_modo -= 1
            if e.ticks_modo <= 0:
                e.modo_vuelo = "aterrizaje"
                self._evento("jefe_inicia_aterrizaje", id=e.id,
                             jefe=e.tipo, fase=e.fase_jefe)
        elif e.modo_vuelo == "aterrizaje":
            e.altura_vuelo = max(0.0, e.altura_vuelo - 3.0 * DT)
            if e.altura_vuelo <= 0.0:
                e.modo_vuelo = "suelo"
                e.ticks_modo = params["suelo_ticks"]
                self._evento("jefe_aterriza", id=e.id, jefe=e.tipo,
                             fase=e.fase_jefe)
        e.z = suelo + e.altura_vuelo

    def _tick_enemigo(self, e):
        if e.flash_dano > 0:
            e.flash_dano -= 1
        if not e.vivo:
            return
        self._tick_veneno_enemigo(e)
        if not e.vivo:
            return
        if e.enfriamiento > 0:
            e.enfriamiento -= 1
        dist_j = math.hypot(self.jugador.x - e.x, self.jugador.y - e.y)
        ve = self._ve_al_jugador(e)
        if e.estado == "dormido":
            if ve:
                self._despertar(e, "vista")
            return
        if ve:
            e.ultima_pos_jugador = self.pos_jugador()
            e.yaw = math.atan2(self.jugador.y - e.y,
                               self.jugador.x - e.x)
        # Fase 5: la Madre pone huevos con ritmo de fase mientras
        # está despierta (también atacando o en dolor)
        if e.tipo == "madre_aranas":
            e.ticks_huevo -= 1
            if e.ticks_huevo <= 0:
                params_m = self._params_enemigo(e)
                e.ticks_huevo = params_m["huevo_cada_ticks"]
                if len(self._destructibles_vivos("huevo")) < \
                        params_m["max_huevos"]:
                    self._poner_huevo(e)
        # cuervo: despega al despertar y mantiene altura de vuelo.
        # Vharok tiene su propio ciclo suelo/vuelo (abajo).
        if e.defn["altura_vuelo"] > 0.0 and e.modo_vuelo != "picado" \
                and e.tipo != "vharok_heraldo":
            e.modo_vuelo = "vuelo" if e.modo_vuelo == "reposo" \
                else e.modo_vuelo
            objetivo_altura = e.defn["altura_vuelo"]
            if e.altura_vuelo < objetivo_altura:
                e.altura_vuelo = min(
                    objetivo_altura, e.altura_vuelo
                    + CUERVO_SUBIDA_POR_SEGUNDO * DT)
            suelo = self.mundo.suelo_en(e.sector)
            e.z = suelo + e.altura_vuelo
            if e.modo_vuelo == "recuperacion" and \
                    e.altura_vuelo >= objetivo_altura - 1e-9:
                e.modo_vuelo = "vuelo"
        if e.estado == "alerta":
            e.temporizador -= 1
            if e.temporizador <= 0:
                e.estado = "persecucion"
            return
        if e.estado == "dolor":
            e.temporizador -= 1
            if e.temporizador <= 0:
                e.estado = "persecucion"
            return
        if e.estado == "ataque":
            e.temporizador -= 1
            if e.temporizador > 0:
                return
            self._resolver_ataque(e, dist_j, ve)
            e.estado = "persecucion"
            if e.modo_vuelo != "picado":
                e.enfriamiento = self._enfriamiento_escalado(e)
            return
        # persecución
        if e.modo_vuelo == "picado":
            self._tick_picado(e)
            return
        if e.tipo == "vharok_heraldo":
            self._tick_vuelo_vharok(e)
        objetivo = e.ultima_pos_jugador or self.pos_jugador()
        alcance = e.defn["alcance_ataque"]
        params = self._params_enemigo(e)
        puede_atacar = False
        if e.defn["ataque"] == "proyectil":
            puede_atacar = ve and dist_j <= alcance and \
                e.enfriamiento <= 0
        elif e.defn["ataque"] == "resurreccion":
            cadaver = self._cadaver_resucitable(e) \
                if e.enfriamiento <= 0 else None
            if cadaver is not None and not self.muerto:
                e.estado = "ataque"
                e.temporizador = params["preparacion_ticks"]
                e.objetivo_resurreccion = cadaver.id
                self._evento("cantor_prepara_resurreccion", id=e.id,
                             objetivo=cadaver.id)
                if e.es_jefe:
                    self._evento("jefe_prepara_resurreccion",
                                 id=e.id, jefe=e.tipo,
                                 fase=e.fase_jefe,
                                 objetivo=cadaver.id)
                self._evento("enemigo_prepara_ataque", id=e.id,
                             enemigo=e.tipo)
                return
        elif e.defn["ataque"] == "veneno_area":
            # Madre: escupe veneno en área sobre el punto donde
            # está el jugador al telegrafiar (esquivable saliendo
            # del radio antes de que caiga)
            puede_atacar = ve and dist_j <= alcance and \
                e.enfriamiento <= 0
        elif e.defn["ataque"] == "aliento":
            # Vharok: en vuelo aliento en cono a distancia; en el
            # suelo golpe de área cuerpo a cuerpo
            if e.modo_vuelo == "vuelo":
                puede_atacar = ve and e.enfriamiento <= 0 and \
                    dist_j <= params["aliento_alcance"]
            elif e.modo_vuelo == "suelo":
                puede_atacar = ve and e.enfriamiento <= 0 and \
                    dist_j <= alcance + V.PLAYER_RADIUS
        elif e.defn["ataque"] == "picado":
            puede_atacar = ve and e.enfriamiento <= 0 and \
                2.5 <= dist_j <= alcance and \
                e.altura_vuelo >= 1.8 and e.modo_vuelo == "vuelo"
        else:
            puede_atacar = dist_j <= alcance + V.PLAYER_RADIUS and \
                e.enfriamiento <= 0 and ve
        if puede_atacar and not self.muerto:
            e.estado = "ataque"
            e.temporizador = params["preparacion_ticks"]
            self._evento("enemigo_prepara_ataque", id=e.id,
                         enemigo=e.tipo)
            if e.tipo == "cuervo":
                self._evento("cuervo_prepara_picado", id=e.id)
            if e.es_jefe:
                radio_tel = alcance + 0.6
                if e.defn["ataque"] == "veneno_area":
                    e.objetivo_ataque = self.pos_jugador()
                    radio_tel = params["radio_veneno"]
                    self._evento("jefe_prepara_veneno", id=e.id,
                                 jefe=e.tipo, fase=e.fase_jefe,
                                 pos=e.objetivo_ataque,
                                 radio=radio_tel,
                                 preparacion_ticks=params[
                                     "preparacion_ticks"])
                elif e.defn["ataque"] == "aliento" and \
                        e.modo_vuelo == "vuelo":
                    e.objetivo_ataque = self.pos_jugador()
                    e.direccion_ataque = math.atan2(
                        self.jugador.y - e.y, self.jugador.x - e.x)
                    radio_tel = params["aliento_alcance"]
                    self._evento("jefe_prepara_aliento", id=e.id,
                                 jefe=e.tipo, fase=e.fase_jefe,
                                 pos=e.objetivo_ataque,
                                 direccion=e.direccion_ataque,
                                 cono_grados=params[
                                     "aliento_cono_grados"],
                                 alcance=radio_tel,
                                 preparacion_ticks=params[
                                     "preparacion_ticks"])
                self._evento("jefe_prepara_golpe", id=e.id,
                             jefe=e.tipo, fase=e.fase_jefe,
                             radio=radio_tel)
            return
        if e.tipo == "vharok_heraldo" and e.modo_vuelo in (
                "despegue", "aterrizaje"):
            return  # sube/baja en vertical, sin desplazamiento
        velocidad = params["velocidad"] * self._dif["velocidad_mult"]
        if e.tipo == "vharok_heraldo" and e.modo_vuelo == "vuelo":
            velocidad = params["velocidad_vuelo"] * \
                self._dif["velocidad_mult"]
        # brumol carga y sombraúlla salta cuando ven al jugador
        if ve and e.tipo == "brumol" and 3.0 < dist_j < 11.0:
            velocidad *= 1.45
        if ve and e.tipo == "sombraulla" and 2.5 < dist_j < 6.5:
            velocidad *= 1.6
        # el cantor se acerca a caídos resucitables aunque el jugador
        # esté lejos; si no hay, mantiene su distancia ideal
        if e.tipo in ("cantor", "cantor_mayor") and \
                e.enfriamiento <= 0:
            cercano, dist_c = None, RESURRECCION_BUSQUEDA_RADIO
            maximo = self._resurreccion_max(e)
            for otro in self.enemigos:
                if otro.vivo or otro.es_jefe:
                    continue
                if e.tipo == "cantor" and otro.tipo == "cantor":
                    continue
                if otro.veces_resucitado >= maximo:
                    continue
                d = math.hypot(otro.x - e.x, otro.y - e.y)
                if d < dist_c:
                    cercano, dist_c = otro, d
            if cercano is not None and dist_c > alcance:
                self._mover_enemigo(e, (cercano.x, cercano.y), velocidad)
                return
        ideal = e.defn["distancia_ideal"]
        if ideal > 0.0 and ve and dist_j < ideal - 1.5:
            # acólito y cantor retroceden para mantener distancia
            away = (e.x + (e.x - self.jugador.x), e.y +
                    (e.y - self.jugador.y))
            self._mover_enemigo(e, away, velocidad)
            return
        if ideal > 0.0 and ve and dist_j <= ideal + 1.0:
            return  # en posición
        destino = objetivo
        if e.tipo == "vharok_heraldo" and e.modo_vuelo == "vuelo" \
                and ve and dist_j < 6.5:
            # en vuelo no se pega al jugador: retrocede para
            # mantener el cono del aliento a distancia
            destino = (e.x + (e.x - self.jugador.x),
                       e.y + (e.y - self.jugador.y))
            self._mover_enemigo(e, destino, velocidad)
            return
        if e.defn["altura_vuelo"] > 0.0:
            destino = objetivo  # el cuervo vuela directo, sin rejilla
        elif not ve or dist_j > 2.0:
            e.ticks_ruta -= 1
            if e.ticks_ruta <= 0 or not e.ruta:
                e.ruta = buscar_ruta(self.compilado["navegacion"],
                                     (e.x, e.y), objetivo)
                e.ticks_ruta = 30
            while e.ruta and math.hypot(e.ruta[0][0] - e.x,
                                        e.ruta[0][1] - e.y) < 0.35:
                e.ruta.pop(0)
            if e.ruta:
                destino = e.ruta[0]
        self._mover_enemigo(e, destino, velocidad)

    def _resolver_ataque(self, e, dist_j, ve):
        if self.muerto:
            return
        mult = self._dif["dano_enemigo_mult"]
        if e.defn["ataque"] == "proyectil":
            if not ve:
                return
            origen = (e.x, e.y)
            z = e.z + e.defn["altura"] * 0.8
            dx, dy = self.jugador.x - e.x, self.jugador.y - e.y
            dist = max(0.1, math.hypot(dx, dy))
            direccion = (dx / dist, dy / dist)
            pendiente = (self.ojo_jugador() - 0.3 - z) / dist
            self.proyectiles.append(Proyectil(
                origen, z, direccion, pendiente,
                e.defn["velocidad_proyectil"], e.defn["dano"] * mult,
                0.0, False, e.tipo))
            self._evento("enemigo_dispara", id=e.id, enemigo=e.tipo)
        elif e.defn["ataque"] == "area":
            self._evento("golpe_area", id=e.id, pos=(e.x, e.y),
                         radio=e.defn["alcance_ataque"] + 0.6)
            if dist_j <= e.defn["alcance_ataque"] + 0.6 and ve:
                dano = self._params_enemigo(e)["dano"] * mult
                self.danar_jugador(dano, e.tipo, desde=(e.x, e.y))
        elif e.defn["ataque"] == "veneno_area":
            params = self._params_enemigo(e)
            objetivo = e.objetivo_ataque or self.pos_jugador()
            e.objetivo_ataque = None
            dist_obj = math.hypot(self.jugador.x - objetivo[0],
                                  self.jugador.y - objetivo[1])
            impacta = dist_obj <= params["radio_veneno"] and ve
            self._evento("veneno_area", id=e.id, pos=objetivo,
                         radio=params["radio_veneno"],
                         impacta=impacta)
            if impacta:
                self.danar_jugador(params["dano"] * mult, e.tipo,
                                   desde=(e.x, e.y))
                self.aplicar_veneno_jugador(
                    params["veneno_dps"] * mult,
                    params["veneno_ticks"], e.tipo)
        elif e.defn["ataque"] == "aliento":
            params = self._params_enemigo(e)
            if e.modo_vuelo == "suelo":
                self._evento("golpe_area", id=e.id, pos=(e.x, e.y),
                             radio=e.defn["alcance_ataque"] + 0.6)
                if dist_j <= e.defn["alcance_ataque"] + 0.6 and ve:
                    self.danar_jugador(params["dano"] * mult,
                                       e.tipo, desde=(e.x, e.y))
            else:
                ang = math.atan2(self.jugador.y - e.y,
                                 self.jugador.x - e.x)
                dif = abs((ang - e.direccion_ataque + math.pi)
                          % (2 * math.pi) - math.pi)
                impacta = ve and dist_j <= params[
                    "aliento_alcance"] and dif <= math.radians(
                        params["aliento_cono_grados"] / 2.0)
                self._evento("aliento", id=e.id,
                             direccion=e.direccion_ataque,
                             cono_grados=params[
                                 "aliento_cono_grados"],
                             alcance=params["aliento_alcance"],
                             impacta=impacta)
                if impacta:
                    self.danar_jugador(
                        params["aliento_dano"] * mult, e.tipo,
                        desde=(e.x, e.y))
            e.objetivo_ataque = None
        elif e.defn["ataque"] == "veneno":
            if dist_j <= e.defn["alcance_ataque"] + V.PLAYER_RADIUS \
                    + 0.4 and ve:
                self.aplicar_veneno_jugador(
                    e.defn["veneno_dps"] * mult,
                    e.defn["veneno_ticks"], e.tipo)
            else:
                self._evento("enemigo_falla", id=e.id)
        elif e.defn["ataque"] == "resurreccion":
            objetivo = next((o for o in self.enemigos
                             if o.id == e.objetivo_resurreccion), None)
            e.objetivo_resurreccion = -1
            if objetivo is None or objetivo.vivo or objetivo.es_jefe \
                    or (e.tipo == "cantor"
                        and objetivo.tipo == "cantor") or \
                    objetivo.veces_resucitado >= \
                    self._resurreccion_max(e) or \
                    math.hypot(objetivo.x - e.x, objetivo.y - e.y) > \
                    e.defn["alcance_ataque"] + 2.0:
                self._evento("cantor_resurreccion_falla", id=e.id)
                return
            objetivo.estado = "persecucion"
            objetivo.vida = objetivo.defn["vida"] * \
                RESURRECCION_VIDA_FRACCION
            objetivo.veces_resucitado += 1
            objetivo.enfriamiento = 60
            objetivo.ultima_pos_jugador = self.pos_jugador()
            objetivo.muerto_tick = -1
            self.eliminados = max(0, self.eliminados - 1)
            self._evento("enemigo_resucita", id=objetivo.id,
                         enemigo=objetivo.tipo, por=e.id,
                         vida=objetivo.vida)
        elif e.defn["ataque"] == "picado":
            e.modo_vuelo = "picado"
            e.ticks_picado = 0
            e.objetivo_picado = self.pos_jugador()
            self._evento("cuervo_picado_inicio", id=e.id,
                         objetivo=e.objetivo_picado)
        else:
            if dist_j <= e.defn["alcance_ataque"] + V.PLAYER_RADIUS + 0.4 \
                    and ve:
                self.danar_jugador(e.defn["dano"] * mult, e.tipo,
                                   desde=(e.x, e.y))
            else:
                self._evento("enemigo_falla", id=e.id)

    # ----------------------------------------------------------- proyectiles
    def _tick_proyectiles(self):
        for p in self.proyectiles:
            if not p.vivo:
                continue
            paso = p.velocidad * DT
            direccion = (p.dx, p.dy)
            t_pared = distancia_pared(self.mundo, (p.x, p.y), direccion,
                                      p.z, p.pendiente_z, paso)
            # impacto con entidades dentro del paso
            impacto = None
            if p.del_jugador:
                blancos = [(e, e.defn["radio"], e.defn["altura"])
                           for e in self.enemigos_vivos()]
                blancos += [(d, d.radio, d.altura)
                            for d in self._destructibles_vivos()]
                for e, radio_e, altura_e in blancos:
                    rx, ry = e.x - p.x, e.y - p.y
                    t = rx * p.dx + ry * p.dy
                    if 0.0 <= t <= paso:
                        perp = abs(rx * p.dy - ry * p.dx)
                        z = p.z + p.pendiente_z * t
                        if perp <= radio_e + 0.15 and \
                                e.z - 0.1 <= z <= e.z + altura_e:
                            if impacto is None or t < impacto[0]:
                                impacto = (t, e)
            else:
                rx, ry = self.jugador.x - p.x, self.jugador.y - p.y
                t = rx * p.dx + ry * p.dy
                if 0.0 <= t <= paso and not self.muerto:
                    perp = abs(rx * p.dy - ry * p.dx)
                    z = p.z + p.pendiente_z * t
                    if perp <= V.PLAYER_RADIUS + 0.1 and \
                            self.jugador.z - 0.1 <= z <= \
                            self.jugador.z + V.PLAYER_HEIGHT:
                        impacto = (t, "jugador")
            if impacto is not None and (t_pared is None or
                                        impacto[0] <= t_pared):
                t, blanco = impacto
                cx, cy = p.x + p.dx * t, p.y + p.dy * t
                cz = p.z + p.pendiente_z * t
                p.vivo = False
                if p.radio_area > 0.0:
                    self._explosion((cx, cy), cz, p.dano, p.radio_area,
                                    p.tipo)
                elif blanco == "jugador":
                    self.danar_jugador(p.dano, p.tipo, desde=(p.x, p.y))
                elif isinstance(blanco, Destructible):
                    self.impactos += 1
                    self.danar_destructible(blanco, p.dano, p.tipo)
                else:
                    self.impactos += 1
                    self.danar_enemigo(blanco, p.dano, p.tipo)
                continue
            if t_pared is not None:
                cx, cy = p.x + p.dx * t_pared, p.y + p.dy * t_pared
                cz = p.z + p.pendiente_z * t_pared
                p.vivo = False
                if p.radio_area > 0.0:
                    self._explosion((cx, cy), cz, p.dano, p.radio_area,
                                    p.tipo)
                else:
                    self._evento("impacto_pared", pos=(cx, cy), z=cz)
                continue
            p.x += p.dx * paso
            p.y += p.dy * paso
            p.z += p.pendiente_z * paso
            sector = self.mundo.sector_en((p.x, p.y))
            if sector < 0 or p.z < self.mundo.suelo_en(sector) or \
                    p.z > self.mundo.techo_en(sector):
                p.vivo = False
                if p.radio_area > 0.0:
                    self._explosion((p.x, p.y), p.z, p.dano,
                                    p.radio_area, p.tipo)
        self.proyectiles = [p for p in self.proyectiles if p.vivo]

    # ------------------------------------------------------------- recogidas
    def _tick_recogidas(self):
        if self.muerto:
            return
        for r in self.recogidas:
            if r.recogida:
                continue
            if math.hypot(r.x - self.jugador.x,
                          r.y - self.jugador.y) > RADIO_RECOGIDA \
                    * self.modificadores["radio_recogida_mult"]:
                continue
            clase, valor = RECOGIDAS[r.tipo]
            aceptada = False
            if clase == "vida":
                if self.vida < self.vida_max:
                    self.vida = min(self.vida_max, self.vida + valor)
                    aceptada = True
            elif clase in ("armadura_cuero", "armadura_placas"):
                tipo = clase.split("_")[1]
                if self.armadura < valor or \
                        (tipo == "placas" and
                         self.tipo_armadura != "placas"):
                    self.tipo_armadura = tipo
                    self.armadura = max(self.armadura, valor)
                    aceptada = True
            elif clase == "arma":
                if not self.armas[valor]:
                    self.armas[valor] = True
                    mun, cantidad = MUNICION_AL_RECOGER_ARMA[valor]
                    self.municion[mun] = min(self._municion_max(mun),
                                             self.municion[mun] + cantidad)
                    aceptada = True
            elif clase == "sigilo":
                if valor not in self.sigilos:
                    self.sigilos.append(valor)
                    aceptada = True
            else:  # munición
                if self.municion[clase] < self._municion_max(clase):
                    self.municion[clase] = min(self._municion_max(clase),
                                               self.municion[clase]
                                               + valor)
                    aceptada = True
            if aceptada:
                r.recogida = True
                self.recogidas_obtenidas += 1
                self._evento("recogida", recogida=r.tipo,
                             pos=(r.x, r.y))

    # ------------------------------------------------------------------ tick
    def _tick_especiales_sector(self):
        """Daño de suelo, secreto al entrar y aplastamiento del
        jugador; enemigos que pisan un móvil van con su suelo y un
        techo trampa también los aplasta."""
        if self.muerto or self.nivel_completado:
            return
        sector = self.mundo.nivel["sectores"][self.jugador.sector]
        esp = sector["especial"]
        if esp == "secreto" and \
                self.jugador.sector not in self.secretos_encontrados:
            self.secretos_encontrados.add(self.jugador.sector)
            self._evento("secreto_encontrado",
                         sector=self.jugador.sector,
                         encontrados=len(self.secretos_encontrados),
                         total=self.secretos_total)
        if esp in ("dano_5", "dano_10", "dano_20") and \
                self.jugador.en_suelo:
            self._dano_sector_acumulado += int(esp[5:]) * DT
            if self._dano_sector_acumulado >= 1.0:
                dano = self._dano_sector_acumulado
                self._dano_sector_acumulado = 0.0
                self.danar_jugador(dano, "suelo_danino")
        hueco = self.mundo.techo_en(self.jugador.sector) - \
            self.mundo.suelo_en(self.jugador.sector)
        if hueco < V.PLAYER_HEIGHT and self.jugador.en_suelo:
            self._aplastado_acumulado += V.DANO_APLASTAMIENTO * DT
            if self._aplastado_acumulado >= 1.0:
                dano = self._aplastado_acumulado
                self._aplastado_acumulado = 0.0
                self.danar_jugador(dano, "aplastamiento")
        for e in self.enemigos:
            if not e.vivo:
                continue
            suelo = self.mundo.suelo_en(e.sector)
            if e.altura_vuelo > 0.05:
                e.z = suelo + e.altura_vuelo
                continue  # en vuelo no lo aplasta el techo trampa
            if e.sector in self.mundo.moviles:
                e.z = suelo
            hueco_e = self.mundo.techo_en(e.sector) - suelo
            if hueco_e < e.defn["altura"]:
                self.danar_enemigo(
                    e, V.DANO_APLASTAMIENTO * DT, "aplastamiento",
                    ignorar_armadura_enemiga=True)

    def _tick_secretos_cercanos(self):
        radio = self.modificadores["secretos_radio"]
        if radio <= 0.0 or self.muerto:
            return
        for sector, pos in self._secretos_pos:
            if sector in self.secretos_encontrados:
                continue
            dist = math.hypot(pos[0] - self.jugador.x,
                              pos[1] - self.jugador.y)
            if dist > radio:
                continue
            ultimo = self._secreto_ultimo_aviso.get(sector, -10 ** 9)
            if self.tick_count - ultimo >= P.EFECTOS[
                    "secretos_evento_enfriamiento_ticks"]:
                self._secreto_ultimo_aviso[sector] = self.tick_count
                self._evento("secreto_cercano", sector=sector,
                             distancia=dist)

    def estadisticas(self):
        """Estadísticas de fin de nivel (diseño §7)."""
        total_enemigos = len(self.enemigos)
        return {
            "tiempo_s": self.tick_count / 60.0,
            "eliminados": self.eliminados,
            "enemigos_total": total_enemigos,
            "eliminados_pct": (100.0 * self.eliminados / total_enemigos
                               if total_enemigos else 100.0),
            "secretos": len(self.secretos_encontrados),
            "secretos_total": self.secretos_total,
            "secretos_pct": (100.0 * len(self.secretos_encontrados)
                             / self.secretos_total
                             if self.secretos_total else 100.0),
            "recogidas": min(self.recogidas_obtenidas,
                             self.recogidas_iniciales),
            "recogidas_total": self.recogidas_iniciales,
            "precision_pct": (100.0 * self.impactos / self.disparos
                              if self.disparos else 0.0),
            "vida": self.vida, "armadura": self.armadura,
            "dano_recibido": self.dano_recibido,
            "municion": dict(self.municion),
            "salida_secreta": self.salida_secreta,
            "muerto": self.muerto,
            "dificultad": self.dificultad,
            "jefe": self.jefe_actual,
        }

    def tick(self, entrada):
        self.eventos = []
        if self.nivel_completado:
            return self.eventos
        self.tick_count += 1
        if self._jefe is not None and not self._jefe_anunciado:
            self._jefe_anunciado = True
            self._evento("jefe_aparece", id=self._jefe.id,
                         jefe=self._jefe.tipo,
                         nombre=self._jefe.defn["nombre"],
                         vida=self._jefe.vida,
                         vida_max=self._jefe.defn["vida"], fase=1)
        self.mundo.sigilos_jugador = list(self.sigilos)
        yaw = entrada.get("yaw", self.jugador.yaw)
        pitch = entrada.get("pitch", 0.0)
        if self.muerto:
            # el mundo sigue vivo aunque el Vigía haya caído
            self.mundo.tick_especiales(self.jugador.sector)
        if not self.muerto:
            self.jugador.tick(entrada.get("adelante", 0.0),
                              entrada.get("lateral", 0.0), yaw,
                              entrada.get("saltar", False),
                              entrada.get("usar", False))
            # velo ligero: desplazamiento extra exacto sobre el
            # movimiento base (la velocidad máxima del jugador vive
            # en JugadorSim; el impulso respeta paredes)
            mult_vel = self.modificadores["velocidad_mult"]
            if mult_vel > 1.0 and self.jugador.en_suelo:
                f = max(-1.0, min(1.0, entrada.get("adelante", 0.0)))
                s = max(-1.0, min(1.0, entrada.get("lateral", 0.0)))
                mag = math.hypot(f, s)
                if mag > 1e-9:
                    f, s = f / mag, s / mag
                    dx = (math.cos(yaw) * f + math.sin(yaw) * s) \
                        * V.MAX_SPEED_FORWARD * (mult_vel - 1.0) * DT
                    dy = (math.sin(yaw) * f - math.cos(yaw) * s) \
                        * V.MAX_SPEED_FORWARD * (mult_vel - 1.0) * DT
                    nueva = self.mundo.mover_circulo(
                        (self.jugador.x, self.jugador.y), (dx, dy),
                        V.PLAYER_RADIUS, self.jugador.z, True)
                    self.jugador.x, self.jugador.y = nueva
                    sector = self.mundo.sector_en(nueva)
                    if sector >= 0:
                        self.jugador.sector = sector
                        self.mundo.visitados.add(sector)
        # máquina de estados del arma
        arma = self.arma
        if arma.estado in ("disparando", "recargando", "bajando",
                           "subiendo"):
            arma.temporizador -= 1
            if arma.temporizador <= 0:
                if arma.estado == "recargando":
                    self._completar_recarga()
                    arma.estado = "reposo"
                elif arma.estado == "bajando":
                    arma.actual = arma.pendiente
                    arma.pendiente = ""
                    arma.estado = "subiendo"
                    arma.temporizador = CAMBIO_ARMA_TICKS - \
                        CAMBIO_ARMA_TICKS // 2
                    self._evento("arma_sube", arma=arma.actual)
                elif arma.estado == "subiendo" and arma.pendiente \
                        and arma.pendiente != arma.actual:
                    # cambio pedido durante la subida: no se pierde,
                    # baja de nuevo hacia el arma encolada
                    arma.estado = "bajando"
                    arma.temporizador = CAMBIO_ARMA_TICKS // 2
                    self._evento("arma_baja", arma=arma.actual)
                else:
                    arma.estado = "reposo"
                    arma.pendiente = ""
        cambiar = entrada.get("cambiar_a", "")
        if cambiar:
            self._cambiar_arma(cambiar)
        if entrada.get("recargar", False):
            self._iniciar_recarga()
        if entrada.get("disparar", False):
            if self._puede_disparar():
                self._disparar(yaw, pitch)
            elif arma.estado == "reposo" and \
                    ARMAS[arma.actual]["cargador"] > 0 and \
                    arma.cargadores[arma.actual] <= 0:
                self._iniciar_recarga()   # recarga automática
        for e in list(self.enemigos):
            self._tick_enemigo(e)
        self._tick_destructibles()
        self._tick_veneno_jugador()
        self._tick_escudo()
        self._tick_secretos_cercanos()
        self._tick_proyectiles()
        self._tick_recogidas()
        self._tick_especiales_sector()
        # eventos de especiales del mundo (puertas, sigilo que falta,
        # interruptor, trampa, teletransporte, salida)
        for e in self.mundo.eventos_pendientes:
            evento = {"tick": self.tick_count}
            evento.update(e)
            self.eventos.append(evento)
            if e["tipo"] == "salida" and not self.muerto:
                self.nivel_completado = True
                self.salida_secreta = e["secreta"]
                self._evento("nivel_completado",
                             secreta=self.salida_secreta,
                             estadisticas=self.estadisticas())
        self.mundo.eventos_pendientes = []
        return self.eventos

    def estado_resumen(self):
        return {
            "tick": self.tick_count, "vida": round(self.vida, 3),
            "armadura": round(self.armadura, 3),
            "arma": self.arma.actual, "estado_arma": self.arma.estado,
            "municion": dict(self.municion),
            "enemigos": [(e.id, e.tipo, e.estado, round(e.x, 3),
                          round(e.y, 3), round(e.vida, 2))
                         for e in self.enemigos],
            "muerto": self.muerto, "completado": self.completado,
            "dificultad": self.dificultad, "jefe": self.jefe_actual,
            "veneno_ticks": self.veneno_ticks,
            "escudo": round(self.escudo, 3),
            "enemigos_z": [(e.id, round(e.z, 3),
                            round(e.altura_vuelo, 3))
                           for e in self.enemigos],
            "eliminados": self.eliminados,
            "destructibles": [(d.id, d.tipo, round(d.x, 3),
                               round(d.y, 3), round(d.vida, 2))
                              for d in self.destructibles],
            "nivel_completado": self.nivel_completado,
            "secretos": len(self.secretos_encontrados),
            "visitados": sorted(self.mundo.visitados)}

    # --------------------------------------- guardado (Fase 5)
    # Espejo de estado_guardable()/restaurar_estado() en
    # combat_sim.gd: mismo esquema de claves.
    def estado_guardable(self):
        def v2(p):
            if p is None:
                return None
            x, y = p
            if x != x or y != y or abs(x) == float("inf") \
                    or abs(y) == float("inf"):
                return None
            return [x, y]
        enemigos = []
        for e in self.enemigos:
            enemigos.append({
                "id": e.id, "tipo": e.tipo, "x": e.x, "y": e.y,
                "z": e.z, "sector": e.sector, "yaw": e.yaw,
                "vida": e.vida, "estado": e.estado,
                "temporizador": e.temporizador,
                "enfriamiento": e.enfriamiento,
                "ruta": [v2(p) for p in e.ruta],
                "ticks_ruta": e.ticks_ruta,
                "ultima_pos_jugador": v2(e.ultima_pos_jugador),
                "tiene_ultima_pos": e.ultima_pos_jugador is not None,
                "flash_dano": e.flash_dano,
                "muerto_tick": e.muerto_tick,
                "altura_vuelo": e.altura_vuelo,
                "modo_vuelo": e.modo_vuelo,
                "objetivo_picado": v2(e.objetivo_picado),
                "ticks_picado": e.ticks_picado,
                "veces_resucitado": e.veces_resucitado,
                "objetivo_resurreccion": e.objetivo_resurreccion,
                "es_jefe": e.es_jefe, "fase_jefe": e.fase_jefe,
                "umbrales_llamada": sorted(e.umbrales_llamada),
                "veneno_ticks": e.veneno_ticks,
                "veneno_dps": e.veneno_dps,
                "veneno_acumulado": e._veneno_acumulado,
                "objetivo_ataque": v2(e.objetivo_ataque),
                "direccion_ataque": e.direccion_ataque,
                "ticks_huevo": e.ticks_huevo,
                "huevos_puestos": e.huevos_puestos,
                "escudo_activo": e.escudo_activo,
                "ticks_modo": e.ticks_modo})
        j = self.jugador
        return {
            "version_snapshot": 1,
            "tick_count": self.tick_count,
            "rng_estado": self.rng.estado,
            "jugador": {"x": j.x, "y": j.y, "z": j.z,
                        "vx": j.vx, "vy": j.vy, "vz": j.vz,
                        "yaw": j.yaw, "sector": j.sector,
                        "en_suelo": j.en_suelo,
                        "ultima_caida": j.ultima_caida,
                        "tick_count": j.tick_count},
            "vida": self.vida, "armadura": self.armadura,
            "tipo_armadura": self.tipo_armadura,
            "municion": dict(self.municion),
            "armas": dict(self.armas),
            "arma_actual": self.arma.actual,
            "arma_estado": self.arma.estado,
            "arma_temporizador": self.arma.temporizador,
            "arma_pendiente": self.arma.pendiente,
            "cargadores": dict(self.arma.cargadores),
            "sigilos": list(self.sigilos),
            "enemigos": enemigos,
            "destructibles": [{
                "id": d.id, "tipo": d.tipo, "x": d.x, "y": d.y,
                "z": d.z, "sector": d.sector, "vida": d.vida,
                "vida_max": d.vida_max, "radio": d.radio,
                "altura": d.altura,
                "temporizador": d.temporizador,
                "jefe_id": d.jefe_id, "flash_dano": d.flash_dano}
                for d in self.destructibles],
            "proyectiles": [{
                "x": p.x, "y": p.y, "z": p.z, "dx": p.dx,
                "dy": p.dy, "pendiente_z": p.pendiente_z,
                "velocidad": p.velocidad, "dano": p.dano,
                "radio_area": p.radio_area,
                "del_jugador": p.del_jugador, "tipo": p.tipo,
                "vivo": p.vivo} for p in self.proyectiles],
            "recogidas": [{
                "tipo": r.tipo, "x": r.x, "y": r.y,
                "recogida": r.recogida} for r in self.recogidas],
            "muerto": self.muerto, "completado": self.completado,
            "disparos": self.disparos, "impactos": self.impactos,
            "eliminados": self.eliminados,
            "nivel_completado": self.nivel_completado,
            "salida_secreta": self.salida_secreta,
            "secretos_encontrados":
                sorted(self.secretos_encontrados),
            "recogidas_obtenidas": self.recogidas_obtenidas,
            "dano_recibido": self.dano_recibido,
            "dano_sector_acumulado": self._dano_sector_acumulado,
            "aplastado_acumulado": self._aplastado_acumulado,
            "escudo": self.escudo,
            "segundo_aliento_disponible":
                self.segundo_aliento_disponible,
            "veneno_ticks": self.veneno_ticks,
            "veneno_dps": self.veneno_dps,
            "veneno_acumulado": self._veneno_acumulado,
            "ticks_sin_dano": self._ticks_sin_dano,
            "secreto_ultimo_aviso": {
                str(k): v for k, v in
                self._secreto_ultimo_aviso.items()},
            "jefe_id": self._jefe.id if self._jefe else -1,
            "jefe_anunciado": self._jefe_anunciado,
            "siguiente_id": self._siguiente_id,
            "mundo": {
                "puertas": {str(i): {
                    "techo": p.techo, "estado": p.estado,
                    "temporizador": p.temporizador,
                    "modo_cierre": p.modo_cierre,
                    "permanente": p.permanente}
                    for i, p in self.mundo.puertas.items()},
                "moviles": {str(i): {
                    "suelo": m.suelo, "techo": m.techo,
                    "estado": m.estado,
                    "destino_suelo": m.destino_suelo,
                    "destino_techo": m.destino_techo,
                    "temporizador": m.temporizador,
                    "direccion": m.direccion}
                    for i, m in self.mundo.moviles.items()},
                "paredes_secretas": {
                    str(i): a for i, a in
                    self.mundo.paredes_secretas.items()},
                "visitados": sorted(self.mundo.visitados),
                "sigilos_jugador": list(self.mundo.sigilos_jugador),
                "tick_count": self.mundo.tick_count}}

    def restaurar_estado(self, datos):
        if int(datos.get("version_snapshot", 0)) != 1:
            return False

        def v2(d):
            if isinstance(d, (list, tuple)) and len(d) == 2:
                return (float(d[0]), float(d[1]))
            return None
        self.tick_count = int(datos["tick_count"])
        self.rng.estado = int(datos["rng_estado"]) & 0xFFFFFFFF
        if self.rng.estado == 0:
            self.rng.estado = 0x9E3779B9
        jd = datos["jugador"]
        j = self.jugador
        j.x, j.y, j.z = float(jd["x"]), float(jd["y"]), float(jd["z"])
        j.vx, j.vy, j.vz = (float(jd["vx"]), float(jd["vy"]),
                            float(jd["vz"]))
        j.yaw = float(jd["yaw"])
        j.sector = int(jd["sector"])
        j.en_suelo = bool(jd["en_suelo"])
        j.ultima_caida = float(jd["ultima_caida"])
        j.tick_count = int(jd["tick_count"])
        j._z_max_caida = j.z
        self.vida = float(datos["vida"])
        self.armadura = float(datos["armadura"])
        self.tipo_armadura = datos["tipo_armadura"]
        # aceite es continuo (consumo por segundo): no truncar
        self.municion = {k: (float(v) if k == "aceite"
                             else int(v))
                         for k, v in datos["municion"].items()}
        self.armas = dict(datos["armas"])
        self.arma.actual = datos["arma_actual"]
        self.arma.estado = datos["arma_estado"]
        self.arma.temporizador = int(datos["arma_temporizador"])
        self.arma.pendiente = datos["arma_pendiente"]
        self.arma.cargadores = {k: int(v) for k, v in
                                datos["cargadores"].items()}
        self.sigilos = list(datos["sigilos"])
        self.enemigos = []
        self._jefe = None
        for ed in datos["enemigos"]:
            e = Enemigo.__new__(Enemigo)
            e.id = int(ed["id"])
            e.tipo = ed["tipo"]
            e.es_jefe = bool(ed["es_jefe"])
            e.defn = P.JEFES[e.tipo] if e.es_jefe \
                else ENEMIGOS[e.tipo]
            e.x, e.y, e.z = (float(ed["x"]), float(ed["y"]),
                             float(ed["z"]))
            e.sector = int(ed["sector"])
            e.yaw = float(ed["yaw"])
            e.vida = float(ed["vida"])
            e.estado = ed["estado"]
            e.temporizador = int(ed["temporizador"])
            e.enfriamiento = int(ed["enfriamiento"])
            e.ruta = [v2(p) for p in ed["ruta"]]
            e.ticks_ruta = int(ed["ticks_ruta"])
            e.ultima_pos_jugador = v2(ed["ultima_pos_jugador"]) \
                if ed["tiene_ultima_pos"] else None
            e.flash_dano = int(ed["flash_dano"])
            e.muerto_tick = int(ed["muerto_tick"])
            e.altura_vuelo = float(ed["altura_vuelo"])
            e.modo_vuelo = ed["modo_vuelo"]
            e.objetivo_picado = v2(ed["objetivo_picado"])
            e.ticks_picado = int(ed["ticks_picado"])
            e.veces_resucitado = int(ed["veces_resucitado"])
            e.objetivo_resurreccion = int(
                ed["objetivo_resurreccion"])
            e.fase_jefe = int(ed["fase_jefe"])
            e.umbrales_llamada = {int(f)
                                  for f in ed["umbrales_llamada"]}
            e.veneno_ticks = int(ed["veneno_ticks"])
            e.veneno_dps = float(ed["veneno_dps"])
            e._veneno_acumulado = float(ed["veneno_acumulado"])
            e.objetivo_ataque = v2(ed["objetivo_ataque"])
            e.direccion_ataque = float(ed["direccion_ataque"])
            e.ticks_huevo = int(ed["ticks_huevo"])
            e.huevos_puestos = int(ed["huevos_puestos"])
            e.escudo_activo = bool(ed["escudo_activo"])
            e.ticks_modo = int(ed["ticks_modo"])
            self.enemigos.append(e)
            if e.es_jefe:
                self._jefe = e
        self.destructibles = []
        for dd in datos["destructibles"]:
            d = Destructible.__new__(Destructible)
            d.id = int(dd["id"])
            d.tipo = dd["tipo"]
            d.x, d.y, d.z = (float(dd["x"]), float(dd["y"]),
                             float(dd["z"]))
            d.sector = int(dd["sector"])
            d.vida = float(dd["vida"])
            d.vida_max = float(dd["vida_max"])
            d.radio = float(dd["radio"])
            d.altura = float(dd["altura"])
            d.temporizador = int(dd["temporizador"])
            d.jefe_id = int(dd["jefe_id"])
            d.flash_dano = int(dd["flash_dano"])
            d.defn = {"radio": d.radio, "altura": d.altura,
                      "vida": d.vida_max}
            self.destructibles.append(d)
        self.proyectiles = []
        for pd in datos["proyectiles"]:
            p = Proyectil.__new__(Proyectil)
            p.x, p.y, p.z = (float(pd["x"]), float(pd["y"]),
                             float(pd["z"]))
            p.dx, p.dy = float(pd["dx"]), float(pd["dy"])
            p.pendiente_z = float(pd["pendiente_z"])
            p.velocidad = float(pd["velocidad"])
            p.dano = float(pd["dano"])
            p.radio_area = float(pd["radio_area"])
            p.del_jugador = bool(pd["del_jugador"])
            p.tipo = pd["tipo"]
            p.vivo = bool(pd["vivo"])
            self.proyectiles.append(p)
        self.recogidas = []
        for rd in datos["recogidas"]:
            r = Recogida.__new__(Recogida)
            r.tipo = rd["tipo"]
            r.x, r.y = float(rd["x"]), float(rd["y"])
            r.recogida = bool(rd["recogida"])
            self.recogidas.append(r)
        self.muerto = bool(datos["muerto"])
        self.completado = bool(datos["completado"])
        self.disparos = int(datos["disparos"])
        self.impactos = int(datos["impactos"])
        self.eliminados = int(datos["eliminados"])
        self.nivel_completado = bool(datos["nivel_completado"])
        self.salida_secreta = bool(datos["salida_secreta"])
        self.secretos_encontrados = {
            int(s) for s in datos["secretos_encontrados"]}
        self.recogidas_obtenidas = int(datos["recogidas_obtenidas"])
        self.dano_recibido = float(datos["dano_recibido"])
        self._dano_sector_acumulado = float(
            datos["dano_sector_acumulado"])
        self._aplastado_acumulado = float(
            datos["aplastado_acumulado"])
        self.escudo = float(datos["escudo"])
        self.segundo_aliento_disponible = bool(
            datos["segundo_aliento_disponible"])
        self.veneno_ticks = int(datos["veneno_ticks"])
        self.veneno_dps = float(datos["veneno_dps"])
        self._veneno_acumulado = float(datos["veneno_acumulado"])
        self._ticks_sin_dano = int(datos["ticks_sin_dano"])
        self._secreto_ultimo_aviso = {
            int(k): int(v) for k, v in
            datos.get("secreto_ultimo_aviso", {}).items()}
        self._jefe_anunciado = bool(datos["jefe_anunciado"])
        self._siguiente_id = int(datos["siguiente_id"])
        md = datos["mundo"]
        for clave, pd2 in md["puertas"].items():
            i = int(clave)
            if i in self.mundo.puertas:
                puerta = self.mundo.puertas[i]
                puerta.techo = float(pd2["techo"])
                puerta.estado = pd2["estado"]
                puerta.temporizador = float(pd2["temporizador"])
                puerta.modo_cierre = bool(pd2["modo_cierre"])
                puerta.permanente = bool(pd2["permanente"])
        for clave, md2 in md["moviles"].items():
            i = int(clave)
            if i in self.mundo.moviles:
                movil = self.mundo.moviles[i]
                movil.suelo = float(md2["suelo"])
                movil.techo = float(md2["techo"])
                movil.estado = md2["estado"]
                movil.destino_suelo = float(md2["destino_suelo"])
                movil.destino_techo = float(md2["destino_techo"])
                movil.temporizador = float(md2["temporizador"])
                movil.direccion = int(md2["direccion"])
        self.mundo.paredes_secretas = {
            int(k): float(v)
            for k, v in md["paredes_secretas"].items()}
        self.mundo.visitados = {int(s) for s in md["visitados"]}
        self.mundo.sigilos_jugador = list(md["sigilos_jugador"])
        self.mundo.tick_count = int(md["tick_count"])
        self.mundo.eventos_pendientes = []
        self.eventos = []
        return True
