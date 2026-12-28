#!/usr/bin/env python3
"""QA Fase 6 (sistemas): campaña completa simulada + fuzzing.

Campaña: jugador guionizado con ruta conocida (objetivos de
test_fase4_episodio.py para el episodio 1 y de
tools/autoria_episodios234.py para los episodios 2-4; bot basado
en el de test_fase5_niveles.py) que juega E1M1->E4M5 mas los 4
niveles secretos en cadena, en el flujo real de src/main.gd:

- salida secreta (E1M1, E2M2, E3M2, E4M2) directa al secreto,
  sin carta; al salir del secreto se vuelve al nivel siguiente
  y entonces se elige carta;
- carta 1 de 3 tras cada nivel normal no final, reliquia tras
  cada jefe; estado y reliquias viajan entre niveles/episodios,
  los sigilos no;
- semillas de nivel y de ofertas con las formulas exactas de
  main.gd (SEMILLA_BASE=20261224);
- perfil (velo_guardado): completar en Verdugo desbloquea
  Corona de forma legal y solo entonces se juega Corona.

El bot no hace trampas: solo entradas por tick (moverse, mirar,
disparar, usar, cambiar de arma), punteria al centro del blanco
visible y desvio a vida cercana. Es un suelo de tiempo/dano con
ruta conocida, no tiempo humano (objetivo de diseno 6-12 min).

Fuzzing: partidas aleatorias deterministas (semillas registradas)
sobre los 24 niveles y las 4 dificultades, con progresion/estado
inicial aleatorios validos y ordenes aleatorias por tramos.
Invariantes comprobados por tick y en profundidad cada N ticks;
determinismo y guardado ida/vuelta (codec real velo_guardado +
snapshot) en subconjuntos; analisis estatico anti soft-lock
(alcanzabilidad con sigilos progresivos, destinos de especiales).

Uso:
  python3 tools/qa_fase6_sistemas.py campana [--dificultades vigia,verdugo,corona]
  python3 tools/qa_fase6_sistemas.py fuzz [--partidas 240] [--ticks 1800]
  python3 tools/qa_fase6_sistemas.py todo [--json ruta.json]
Salida: tablas Markdown por stdout y, con --json, datos completos.
Codigo de salida 1 si hay violaciones o campana incompleta.
"""
import argparse
import copy
import hashlib
import json
import math
import os
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, 'tests', 'reference'))
sys.path.insert(0, os.path.join(RAIZ, 'tools'))
import velo_reference as V  # noqa: E402
import velo_combate as C  # noqa: E402
import velo_progresion as P  # noqa: E402
import velo_guardado as G  # noqa: E402
import autoria_episodios234 as A234  # noqa: E402

SEMILLA_BASE = 20261224
DIFICULTADES = ['novicio', 'vigia', 'verdugo', 'corona']
NIVELES = ['e%dm%d' % (e, m) for e in range(1, 5)
           for m in range(1, 6)] + \
          ['e%dsecreto' % e for e in range(1, 5)]
# Nivel (indice 0-4) cuya salida secreta lleva al secreto.
ORIGEN_SECRETO = {1: 0, 2: 1, 3: 1, 4: 1}
JEFES_NIVEL = {'e1m5': 'portero', 'e2m5': 'madre_aranas',
               'e3m5': 'cantor_mayor', 'e4m5': 'vharok_heraldo'}

# Objetivos del episodio 1 (test_fase4_episodio.py), con la cola
# de E1M1 cambiada: en vez de la salida normal se cruza la
# plataforma de la galeria hasta la camara secreta y se toma la
# salida secreta, como en el flujo real de campana.
OBJ_E1 = {
    'e1m1': [("ir", (5, 10)), ("usar", (5, 11.2)), ("ir", (5, 16)),
             ("ir", (0, 15)), ("ir", (10, 15)), ("usar", (17, 18)),
             ("ir", (21, 18)), ("ir", (26, 14.5)),
             ("ir_nc", (26.5, 24)), ("ir_nc", (25, 17.5)),
             ("ir", (5, 20)), ("usar", (-6.8, 18)),
             ("esperar", 150), ("ir", (-14, 19)), ("ir", (-16, 22)),
             ("ir", (-16, 16)), ("ir", (-5, 18)), ("usar", (5, 25)),
             ("ir", (5, 28.5)), ("ir", (5, 33)), ("usar", None),
             ("ascensor", 2.9), ("ir", (5, 37)),
             ("ir_nc", (-2, 37)), ("ir_nc", (-9, 37)),
             ("ir", (-13, 37)), ("salida", (-15.6, 37))],
    'e1secreto': [("ir", (7, 3.5)), ("usar", (9.5, 3.5)),
                  ("ir", (16, 3.5)), ("ir", (20, 8)),
                  ("ir", (16, 10.5)), ("ir", (16, 14)),
                  ("usar", (20.5, 13)), ("ir", (26, 18)),
                  ("ir", (29, 22.5)), ("ir", (26, 23)),
                  ("salida", (26, 23.6))],
    'e1m2': [("ir", (8, 4.5)), ("usar", (10.5, 4.5)),
             ("ir", (17.5, 9)), ("ir", (21, 10)),
             ("usar", (24.5, 9)), ("ir", (30, 9)),
             ("ir_nc", (33, 13.5)), ("ir_nc", (34.5, 14.5)),
             ("ir_nc", (33, 12.8)), ("ir", (27, 13.5)),
             ("usar", (27, 12.8)), ("ir", (27, 20)),
             ("ir", (27, 27)), ("usar", (27, 29)),
             ("ir", (27, 32)), ("salida", (27, 33.6))],
    'e1m3': [("ir", (5, 8)), ("usar", (5, 9.5)), ("ir", (8, 12)),
             ("ir", (8, 16)), ("usar", (15.5, 15)), ("ir", (21, 15)),
             ("ir_nc", (24.5, 17.5)), ("ir_nc", (21, 13)),
             ("ir", (8, 18)), ("ir", (8, 22)), ("usar", (8, 25)),
             ("ir", (8, 28)), ("usar", None), ("ascensor", 2.9),
             ("ir", (8, 35)), ("ir", (8, 38.5)),
             ("usar", (8, 39.2)), ("ir", (8, 45)),
             ("usar", (3, 51.2)), ("esperar", 120),
             ("ir", (14.5, 50.5)), ("ir", (1.5, 50.5)),
             ("ir", (13.5, 50)), ("ir", (13.5, 54)),
             ("usar", None), ("ascensor", 5.9), ("ir", (9, 61)),
             ("ir", (13, 59)), ("salida", (13, 61.6))],
    'e1m4': [("ir", (12, 7.5)), ("ir", (7, 4.5)),
             ("usar", (7, 8.5)), ("ir", (6, 11.5)),
             ("ir_nc", (10.5, 23)), ("ir_nc", (1.5, 23)),
             ("ir_nc", (6, 20)), ("usar", (11.2, 21)),
             ("ir_nc", (14.5, 11.5)), ("ir_nc", (20, 11.5)),
             ("ir_nc", (26.5, 11.5)), ("ir", (20, 18)),
             ("usar", (21, 10.8)), ("esperar", 90),
             ("ir", (24, 22)), ("usar", (28.5, 18)),
             ("ir", (35, 18)), ("ir", (31, 23.5)),
             ("ir", (35, 11)), ("ir", (38.5, 11)),
             ("usar", (34, 10.8)), ("ir", (36, 5)),
             ("ir", (38, 2)), ("salida", (39.6, 4.5))],
    'e1m5': [("ir", (8, 5)), ("ir", (11, 8.5)),
             ("usar", (8, 9.5)), ("ir", (9, 15)),
             ("ir", (12.5, 12.5)), ("ir", (5.5, 17.5)),
             ("ir", (9, 18.3)), ("ir", (8, 5)),
             ("usar", (15.2, 5)), ("ir", (20, 5)),
             ("ir", (42, 8)), ("jefe", (42, 14)),
             ("usar", (49, 23.6)), ("esperar", 150),
             ("ir_nc", (42, 27)), ("salida", (42, 30.6))],
}

OBJ = dict(OBJ_E1)
for _clave, _fn in A234.NIVELES:
    _fn()
    OBJ[_clave] = A234.OBJETIVOS[_clave]

_COMPILADOS = {}


def cargar(nombre):
    if nombre not in _COMPILADOS:
        with open(os.path.join(RAIZ, 'assets', 'levels',
                               nombre + '.json')) as f:
            _COMPILADOS[nombre] = V.compilar_nivel(
                V.cargar_nivel(json.load(f)))
    return _COMPILADOS[nombre]


def semilla_nivel(episodio, indice, secreto, dificultad):
    """Formula exacta de main.gd _semilla_nivel."""
    return (SEMILLA_BASE + episodio * 100003 + indice * 101
            + (7001 if secreto else 0)
            + DIFICULTADES.index(dificultad) * 17)


# --------------------------------------------------------------- bot
def arma_deseada(sim, e, d):
    m = sim.municion
    cg = sim.arma.cargadores
    if isinstance(e, C.Destructible):
        if e.tipo == 'huevo' and m['aceite'] > 40 and d < 4.5 \
                and sim.armas.get('incensario'):
            return 'incensario'
        if d >= 6 and sim.armas.get('ballesta') and \
                (m['virotes'] > 0 or cg['ballesta'] > 0):
            return 'ballesta'
        if m['cartuchos'] > 0 or cg['escopeta'] > 0:
            return 'escopeta'
        return 'ballesta'
    if (e.es_jefe or e.tipo in ('centinela', 'verdugo')) \
            and sim.armas.get('canon') and m['nucleos'] > 0 \
            and d > 7:
        return 'canon'
    if e.tipo in ('centinela', 'verdugo') or e.es_jefe:
        if sim.armas.get('cetro') and m['cristales'] > 0 and d > 5:
            return 'cetro'
    if ((e.tipo == 'arana' and m['aceite'] > 30 and d < 5.5) or
            (e.tipo in ('brumol', 'sombraulla', 'verdugo')
             and m['aceite'] > 150 and d < 5.5)) \
            and sim.armas.get('incensario'):
        return 'incensario'
    if (d < 9 or (e.tipo == 'cuervo' and d < 11)) and \
            (m['cartuchos'] > 0 or cg['escopeta'] > 0):
        return 'escopeta'
    if e.tipo in ('cantor', 'cuervo') or d >= 14:
        if sim.armas.get('ballesta') and \
                (m['virotes'] > 0 or cg['ballesta'] > 0):
            return 'ballesta'
    if m['cartuchos'] > 0 or cg['escopeta'] > 0:
        return 'escopeta'
    if sim.armas.get('ballesta') and \
            (m['virotes'] > 0 or cg['ballesta'] > 0):
        return 'ballesta'
    if sim.armas.get('cetro') and m['cristales'] > 0:
        return 'cetro'
    return 'daga'


class Metricas:
    """Envuelve danar_jugador para medir dano bruto entrante
    (antes de resistencia/escudo/armadura); sim.dano_recibido
    solo cuenta vida perdida."""

    def __init__(self, sim):
        self.dano_bruto = 0.0
        self.dano_por_fuente = {}
        self.eventos = {}
        self.vida_min = sim.vida
        orig = sim.danar_jugador

        def envuelto(dano, fuente, desde=None,
                     ignorar_armadura=False):
            if not sim.muerto and dano > 0:
                self.dano_bruto += dano
                self.dano_por_fuente[fuente] = \
                    self.dano_por_fuente.get(fuente, 0.0) + dano
            return orig(dano, fuente, desde=desde,
                        ignorar_armadura=ignorar_armadura)
        sim.danar_jugador = envuelto

    def registrar(self, sim, eventos):
        for e in eventos:
            self.eventos[e['tipo']] = \
                self.eventos.get(e['tipo'], 0) + 1
        if sim.vida < self.vida_min:
            self.vida_min = sim.vida


def jugar(nombre, dificultad, estado=None, progresion=None,
          semilla=SEMILLA_BASE, variante=0, max_ticks=60 * 600):
    """Juega un nivel con el bot. variante>0 cambia el patron de
    strafe/desvio (reintento humano distinto, misma semilla)."""
    comp = cargar(nombre)
    sim = C.CombateSim(comp, semilla, dificultad,
                       progresion or {'cartas_activas': [],
                                      'reliquias': []}, estado)
    met = Metricas(sim)
    enemigos_iniciales = len(sim.enemigos)
    vida_entrada = sim.vida
    armadura_entrada = sim.armadura
    municion_entrada = dict(sim.municion)
    nav = comp['navegacion']
    objetivos = list(OBJ[nombre])
    indice = 0
    espera = 0
    pos_atasco = None
    ticks_atasco = 0
    objetivo_combate = None
    ticks_combate = 0
    ignorar_combate = 0
    esquiva = None
    falta_sigilo = None
    ultimo_indice = -1
    visibles_cache = []
    destructibles_cache = []
    ticks_sin_objetivo = 0
    abortado = ''
    orbita_destino = None
    orbita_hasta = -1
    orbita_sentido = 1 if variante % 2 == 0 else -1
    desvio_clave = None
    desvio_desde = 0
    recogidas_ignoradas = {}
    pos_combate_ref = None
    tick_combate_ref = 0
    umbral_vida = {'novicio': 60, 'vigia': 80, 'verdugo': 85,
                   'corona': 90}[dificultad] + (variante % 8) * 5

    def tick_bot(entrada):
        nonlocal esquiva, falta_sigilo
        # saltar sobre suelo danino: el dano solo aplica en suelo
        sector = sim.mundo.nivel['sectores'][sim.jugador.sector]
        if sector.get('especial', '').startswith('dano_') \
                and sim.jugador.en_suelo:
            entrada = dict(entrada)
            entrada['saltar'] = True
        eventos = sim.tick(entrada)
        met.registrar(sim, eventos)
        for e in eventos:
            if e['tipo'] == 'jefe_prepara_veneno':
                esquiva = {'modo': 'veneno', 'pos': e['pos'],
                           'radio': e['radio'],
                           'ticks': e['preparacion_ticks'] + 12}
            elif e['tipo'] == 'jefe_prepara_golpe' and sim._jefe \
                    is not None and e.get('jefe') in (
                        'portero', 'vharok_heraldo'):
                esquiva = {'modo': 'veneno',
                           'pos': (sim._jefe.x, sim._jefe.y),
                           'radio': e.get('radio', 3.8),
                           'ticks': 66}
            elif e['tipo'] == 'sigilo_falta':
                falta_sigilo = e.get('sigilo')
            elif e['tipo'] == 'jefe_prepara_aliento':
                esquiva = {'modo': 'aliento',
                           'direccion': e['direccion'],
                           'ticks': e['preparacion_ticks'] + 12}
        return eventos

    ruta_cache = {}

    def ruta_a(pos, destino):
        clave = (round(destino[0], 1), round(destino[1], 1))
        guardada = ruta_cache.get(clave)
        if guardada is not None and sim.tick_count - guardada[0] < 45:
            return guardada[1]
        ruta = C.buscar_ruta(nav, pos, destino)
        ruta_cache[clave] = (sim.tick_count, ruta)
        return ruta

    def ir_a(pos, destino):
        ruta = ruta_a(pos, destino)
        wp = destino
        for punto in ruta:
            if math.hypot(punto[0] - pos[0],
                          punto[1] - pos[1]) > 0.6:
                wp = punto
                break
        return {'yaw': math.atan2(wp[1] - pos[1], wp[0] - pos[0]),
                'adelante': 1.0}

    def ruta_cruza_sigilo(ruta):
        # True si la ruta cruza una puerta de sigilo que aun no
        # se tiene (la rejilla de navegacion la ignora)
        if not ruta:
            return False
        puntos = [pos_actual[0]] + list(ruta)
        for li, ld in enumerate(sim.mundo.nivel['linedefs']):
            if ld['especial'] != 'puerta_sigilo':
                continue
            if 1 <= ld['tag'] <= 3 and \
                    C.V.SIGILOS[ld['tag'] - 1] in sim.sigilos:
                continue
            a = sim.mundo.nivel['vertices'][ld['v1']]
            b = sim.mundo.nivel['vertices'][ld['v2']]
            for p1, p2 in zip(puntos, puntos[1:]):
                d1 = ((p2[0] - p1[0]) * (a[1] - p1[1])
                      - (p2[1] - p1[1]) * (a[0] - p1[0]))
                d2 = ((p2[0] - p1[0]) * (b[1] - p1[1])
                      - (p2[1] - p1[1]) * (b[0] - p1[0]))
                d3 = ((b[0] - a[0]) * (p1[1] - a[1])
                      - (b[1] - a[1]) * (p1[0] - a[0]))
                d4 = ((b[0] - a[0]) * (p2[1] - a[1])
                      - (b[1] - a[1]) * (p2[0] - a[0]))
                if ((d1 > 0) != (d2 > 0)) and \
                        ((d3 > 0) != (d4 > 0)):
                    return True
        return False

    pos_actual = [(0.0, 0.0)]

    def cerca(pos, destino, radio=0.9):
        return math.hypot(pos[0] - destino[0],
                          pos[1] - destino[1]) < radio

    for t in range(max_ticks):
        if sim.nivel_completado or sim.muerto:
            break
        if indice >= len(objetivos):
            break
        j = sim.jugador
        pos = (j.x, j.y)
        pos_actual[0] = pos
        tipo, datos = objetivos[indice]
        if indice != ultimo_indice:
            ultimo_indice = indice
            ticks_sin_objetivo = 0
            if os.environ.get('DEBUG_BOT'):
                print('OBJ', nombre, indice, tipo, datos, 'pos',
                      (round(j.x, 1), round(j.y, 1)), 't', t // 60,
                      'vida', round(sim.vida, 1), 'arm',
                      round(sim.armadura, 1), 'arma', sim.arma.actual,
                      flush=True)
        else:
            ticks_sin_objetivo += 1
            if ticks_sin_objetivo > 60 * 240:
                abortado = 'sin_progreso_objetivo_240s'
                break
        if os.environ.get('DEBUG_BOT') and t % 600 == 0:
            print(' t', t // 60, 'obj', indice, tipo, datos,
                  'pos', (round(j.x, 1), round(j.y, 1)),
                  'z', round(j.z, 2), 'vida', round(sim.vida, 1),
                  'arma', sim.arma.actual, sim.arma.estado,
                  'vis', [(e.tipo, round(e.x, 1), round(e.y, 1),
                           e.estado, round(e.vida)) for e in
                          sim.enemigos_vivos()
                          if abs(e.x - j.x) < 15
                          and abs(e.y - j.y) < 15], flush=True)
        if esquiva is not None:
            esquiva['ticks'] -= 1
            if esquiva['ticks'] <= 0:
                esquiva = None
        # LOS recalculada cada 4 ticks (reaccion de bot de 66 ms);
        # entre medias se reutiliza filtrando muertos
        if t % 4 == 0:
            visibles_cache = []
            for e in sim.enemigos_vivos():
                if e.tipo == 'cantor_mayor' and e.escudo_activo:
                    continue
                d = math.hypot(e.x - j.x, e.y - j.y)
                if d < 30 and C.hay_linea_vista(
                        sim.mundo, pos, sim.ojo_jugador(),
                        (e.x, e.y), e.z + e.defn['altura'] * 0.6):
                    visibles_cache.append(e)
            destructibles_cache = []
            for d in sim._destructibles_vivos():
                dist = math.hypot(d.x - j.x, d.y - j.y)
                if dist < 30 and C.hay_linea_vista(
                        sim.mundo, pos, sim.ojo_jugador(),
                        (d.x, d.y), d.z + d.altura * 0.6):
                    destructibles_cache.append(d)
        visibles = [e for e in visibles_cache if e.vivo
                    and not (e.tipo == 'cantor_mayor'
                             and e.escudo_activo)]
        destructibles = [d for d in destructibles_cache if d.vivo]
        if tipo == 'jefe' and sim.jefe_actual is None and \
                any(e.es_jefe and not e.vivo for e in sim.enemigos):
            indice += 1
            continue
        if sim.jefe_actual and sim.jefe_actual['escudo_activo'] \
                and not any(d.tipo == 'cristal_escudo'
                            for d in destructibles) \
                and tipo not in ('esperar', 'ascensor'):
            cristales = sim._destructibles_vivos('cristal_escudo')
            if cristales:
                d = min(cristales,
                        key=lambda c: math.hypot(c.x - j.x,
                                                 c.y - j.y))
                ruta = ruta_a(pos, (d.x, d.y))
                if ruta and math.hypot(ruta[-1][0] - d.x,
                                       ruta[-1][1] - d.y) < 1.5 \
                        and math.hypot(d.x - j.x, d.y - j.y) > 3:
                    tick_bot(ir_a(pos, (d.x, d.y)))
                    continue
        # sigilo necesario o cercano sin recoger: a por el
        # (pasar a 0,9 m del objetivo no lo recoge: radio 0,8)
        sigilo_obj = None
        sigilo_en_objetivo = False
        for r in sim.recogidas:
            if r.tipo.startswith('sigilo_') and not r.recogida \
                    and r.tipo[7:] not in sim.sigilos:
                dist_r = math.hypot(r.x - j.x, r.y - j.y)
                en_objetivo = datos is not None and isinstance(
                    datos, (tuple, list)) and math.hypot(
                        r.x - datos[0], r.y - datos[1]) < 1.5
                if falta_sigilo == r.tipo[7:] or dist_r < 2.5 \
                        or en_objetivo:
                    sigilo_obj = r
                    sigilo_en_objetivo = en_objetivo
                    break
        if esquiva is None and sigilo_obj is not None and tipo not in (
                'esperar', 'ascensor', 'salida') and (
                falta_sigilo == sigilo_obj.tipo[7:]
                or sigilo_en_objetivo
                or not any(
                    e.estado != 'dormido'
                    and math.hypot(e.x - j.x, e.y - j.y) < 8
                    for e in visibles)):
            ruta_sig = ruta_a(pos, (sigilo_obj.x, sigilo_obj.y))
            if ruta_sig and math.hypot(
                    ruta_sig[-1][0] - sigilo_obj.x,
                    ruta_sig[-1][1] - sigilo_obj.y) < 1.6:
                if math.hypot(sigilo_obj.x - j.x,
                              sigilo_obj.y - j.y) < 0.5:
                    tick_bot({'yaw': j.yaw})
                else:
                    tick_bot(ir_a(pos, (sigilo_obj.x,
                                        sigilo_obj.y)))
                continue
        jefe_visible = any(e.es_jefe for e in visibles)
        # tope solo en arena de jefe: sin el, en Verdugo/Corona
        # el umbral con jefe (100-120) supera la vida maxima y
        # el bot busca vida sin parar corriendo hacia esbirros.
        # Fuera de arena el umbral alto es la ruta protectora
        # que hace viable e1secreto en Verdugo (variante 8).
        umbral_ef = umbral_vida + (15 if jefe_visible else 0)
        if jefe_visible:
            umbral_ef = min(umbral_ef, sim.vida_max - 25)
        necesidades = []
        if sim.vida < umbral_ef:
            necesidades.append('vida')
        if jefe_visible and sim.armadura < 40:
            necesidades += ['armadura_placas', 'armadura_cuero']
        if tipo == 'salida' and sim.armadura < 60:
            # rematar vida/armadura antes de salir: el estado
            # viaja al siguiente nivel/episodio
            necesidades += ['armadura_placas', 'armadura_cuero']
        if jefe_visible and sim.municion['nucleos'] < 2:
            necesidades.append('municion_nucleos')
        if sim.municion['cartuchos'] \
                + sim.arma.cargadores['escopeta'] < 12:
            necesidades.append('municion_cartuchos')
        if sim.municion['virotes'] \
                + sim.arma.cargadores['ballesta'] < 24:
            necesidades.append('municion_virotes')
        if sim.municion['aceite'] < 60:
            necesidades.append('municion_aceite')
        if sim.municion['cristales'] < 10:
            necesidades.append('municion_cristales')
        if esquiva is None and necesidades and tipo not in ('esperar', 'ascensor',
                                        'ir_nc'):
            radio_tipo = {'vida': 20 if (jefe_visible or tipo == 'salida') else 14,
                          'armadura_placas': 20 if jefe_visible
                          else 12,
                          'armadura_cuero': 8,
                          'municion_nucleos': 12,
                          'municion_cartuchos': 12,
                          'municion_virotes': 12,
                          'municion_aceite': 12,
                          'municion_cristales': 12}
            vidas = [r for r in sim.recogidas
                     if r.tipo in necesidades
                     and math.hypot(r.x - j.x, r.y - j.y)
                     < radio_tipo.get(r.tipo, 10)
                     and not r.recogida
                     and recogidas_ignoradas.get(
                         (r.tipo, r.x, r.y), -1) < t
                     and sim.mundo.nivel['sectores'][
                         sim.mundo.sector_en((r.x, r.y))].get(
                             'especial') != 'secreto']
            if vidas:
                def coste_recogida(r):
                    coste = math.hypot(r.x - j.x, r.y - j.y)
                    if sim._jefe is not None and sim._jefe.vivo:
                        dj = math.hypot(r.x - sim._jefe.x,
                                        r.y - sim._jefe.y)
                        if dj < 8:
                            coste += (8 - dj) * 2.0
                    return (necesidades.index(r.tipo), coste)
                r = min(vidas, key=coste_recogida)
                clave_r = (r.tipo, r.x, r.y)
                if desvio_clave == clave_r \
                        and t - desvio_desde > 300:
                    recogidas_ignoradas[clave_r] = t + 900
                    desvio_clave = None
                    r = None
                elif desvio_clave != clave_r:
                    desvio_clave = clave_r
                    desvio_desde = t
                ruta_vida = ruta_a(pos, (r.x, r.y)) if r else []
                if r is not None and not ruta_cruza_sigilo(ruta_vida) and math.hypot(r.x - j.x, r.y - j.y) < (20 if (jefe_visible or tipo == 'salida') else 14) \
                        and ruta_vida and math.hypot(
                            ruta_vida[-1][0] - r.x,
                            ruta_vida[-1][1] - r.y) < 1.2 \
                        and (not any(
                            math.hypot(e.x - j.x, e.y - j.y) < 3
                            for e in visibles)
                             or sim.vida < 55
                             or jefe_visible
                             or (tipo == 'jefe' and sim.vida < 50
                                 and sim.jefe_actual
                                 and sim.jefe_actual['id']
                                 in ('cantor_mayor',
                                     'vharok_heraldo'))):
                    if pos_atasco is not None and math.hypot(
                            pos[0] - pos_atasco[0],
                            pos[1] - pos_atasco[1]) < 0.25:
                        ticks_atasco += 1
                    else:
                        pos_atasco = pos
                        ticks_atasco = 0
                    if ticks_atasco > 90:
                        ticks_atasco = 0
                        pos_atasco = None
                        for k in range(8):
                            tick_bot({'usar': True,
                                      'yaw': k * math.pi / 4})
                        continue
                    # tambien dormidos cercanos: uno dormido sobre
                    # la ruta a la vida bloquea el paso por colision
                    # y el desvio oscila sin llegar (e1secreto)
                    despiertos_vis = [e for e in visibles
                                      if e.estado != 'dormido'
                                      or math.hypot(e.x - j.x,
                                                    e.y - j.y)
                                      < 7]
                    if despiertos_vis:
                        blanco = min(
                            despiertos_vis,
                            key=lambda e: math.hypot(e.x - j.x,
                                                     e.y - j.y))
                        yaw_b = math.atan2(blanco.y - j.y,
                                           blanco.x - j.x)
                        wp_r = (r.x, r.y)
                        for punto in ruta_vida:
                            if math.hypot(punto[0] - j.x,
                                          punto[1] - j.y) > 0.6:
                                wp_r = punto
                                break
                        dx = wp_r[0] - j.x
                        dy = wp_r[1] - j.y
                        dist_r = math.hypot(dx, dy) or 1.0
                        deseado = (dx / dist_r, dy / dist_r)
                        tick_bot({
                            'yaw': yaw_b,
                            'pitch': math.atan2(
                                (blanco.z
                                 + blanco.defn['altura'] * 0.6)
                                - sim.ojo_jugador(),
                                max(0.5, math.hypot(
                                    blanco.x - j.x,
                                    blanco.y - j.y))),
                            # sin salpicadura propia en el desvio
                            # con vida alta la salpicadura del
                            # canon en el desvio compensa (limpia
                            # el enjambre de e1secreto Verdugo)
                            'disparar': not (
                                sim.arma.actual == 'canon'
                                and sim.vida < 60
                                and math.hypot(blanco.x - j.x,
                                               blanco.y - j.y)
                                < 12),
                            'adelante': (deseado[0]
                                         * math.cos(yaw_b)
                                         + deseado[1]
                                         * math.sin(yaw_b)),
                            'lateral': (deseado[0]
                                        * math.sin(yaw_b)
                                        - deseado[1]
                                        * math.cos(yaw_b))})
                    else:
                        tick_bot(ir_a(pos, (r.x, r.y)))
                    continue
        visibles_todos = list(visibles)
        visibles = [e for e in visibles if e.tipo != 'cuervo'
                    or (math.hypot(e.x - j.x, e.y - j.y) < 7
                        and (getattr(e, 'modo_vuelo', '') == 'picado'
                             or (tipo == 'jefe' and sim.jefe_actual
                                 and sim.jefe_actual['id']
                                 == 'cantor_mayor')))]
        # no disparar a dormidos lejanos: el ruido despierta la
        # sala siguiente; la ruta ya acercara al bot
        visibles = [e for e in visibles
                    if e.estado != 'dormido' or tipo == 'jefe'
                    or math.hypot(e.x - j.x, e.y - j.y) <= 13]
        if ticks_sin_objetivo > 60 * 90:
            # anti-atasco: tras 90 s en el mismo objetivo, los
            # dormidos no bloquean el avance (e1secreto Verdugo:
            # arana dormida sobre el objetivo + desvio a vida
            # oscilando sin llegar nunca)
            visibles = [e for e in visibles
                        if e.estado != 'dormido']
        blancos = visibles + destructibles
        if ignorar_combate > 0:
            ignorar_combate -= 1
        if blancos and ignorar_combate == 0 and \
                ((tipo not in ('ir_nc', 'esperar', 'ascensor')
                  or any(e.estado != 'dormido'
                         and math.hypot(e.x - j.x, e.y - j.y) < 7
                         for e in visibles))
                 and not (tipo == 'salida' and not any(
                     math.hypot(e.x - j.x, e.y - j.y) < 2.5
                     for e in blancos))):
            def prioridad(e):
                d = math.hypot(e.x - j.x, e.y - j.y)
                if isinstance(e, C.Destructible):
                    if e.tipo == 'cristal_escudo':
                        return (0, d)
                    return (2.0, d) if d < 13 else (4, d)
                if tipo == 'jefe' and sim.jefe_actual \
                        and sim.jefe_actual['id'] == 'cantor_mayor' \
                        and (d < 5 or (e.tipo == 'cuervo'
                                       and d < 7)):
                    return (0.5, d)
                if d < 4 and e.tipo != 'cuervo':
                    return (0.5, d)  # quien te esta pegando
                if any(v.es_jefe for v in visibles) \
                        and not e.es_jefe and (
                            d < 7
                            or (e.tipo == 'arana' and d < 12)
                            or (e.tipo in ('verdugo', 'brumol',
                                           'sombraulla')
                                and d < 9)
                            or (e.tipo in ('acolito', 'cantor')
                                and d < 15)):
                    # esbirros de la arena antes que el jefe;
                    # los de proyectil primero y el cuervo solo
                    # manda si esta picando encima
                    if e.tipo == 'cuervo':
                        return (1.2, d) if d < 5 else (3.0, d)
                    if e.tipo == 'arana' and d < 8:
                        return (1.05, d)
                    if e.tipo in ('acolito', 'cantor'):
                        return (1.1, d)
                    return (1.2, d)
                if e.es_jefe:
                    if sim.municion['nucleos'] > 0 \
                            and 9.5 < d < 17:
                        return (1.05, d)  # canon al jefe en grupo
                    return (2.8, d)
                if e.tipo in ('cantor', 'cantor_mayor') \
                        and 4 < d < 17:
                    return (1.0, d)
                if e.tipo == 'cuervo':
                    return (5, d)
                return (3, d)
            blancos.sort(key=prioridad)
            e = blancos[0]
            d = math.hypot(e.x - j.x, e.y - j.y)
            if objetivo_combate == e.id:
                ticks_combate += 1
            else:
                objetivo_combate = e.id
                ticks_combate = 0
            if ticks_combate > 900:
                ticks_combate = 0
                objetivo_combate = None
                ignorar_combate = 180
                tick_bot({'usar': True, 'yaw': j.yaw})
                continue
            yaw = math.atan2(e.y - j.y, e.x - j.x)
            periodo = max(7, (25, 17, 31, 13)[variante % 4]
                          - (variante // 4) * 2)
            entrada = {'yaw': yaw,
                       'pitch': math.atan2(
                           (e.z + e.defn['altura'] * 0.6)
                           - sim.ojo_jugador(), max(0.5, d)),
                       'disparar': True,
                       'lateral': (1.0 if any(
                           v.estado == 'ataque'
                           and math.hypot(v.x - j.x, v.y - j.y) < 12
                           for v in visibles) else 0.5)
                       * (1 if (t // periodo) % 2 == 0 else -1)}
            deseada = arma_deseada(sim, e, d)
            if deseada == 'incensario' \
                    and getattr(e, 'tipo', '') == 'arana' \
                    and not any(v.es_jefe for v in visibles_todos) \
                    and sum(1 for v in visibles
                            if v.tipo == 'arana') < 3:
                # fuera de arena la escopeta mata la arana antes
                # de que el veneno se acumule; el chorro es para
                # huevos/enjambre de la Madre
                deseada = 'escopeta' if (
                    sim.municion['cartuchos'] > 0
                    or sim.arma.cargadores['escopeta'] > 0) \
                    else 'ballesta'
            despiertos = [v for v in visibles_todos
                          if v.estado != 'dormido'
                          and math.hypot(v.x - j.x,
                                         v.y - j.y) < 20]
            jefe_dist = None
            if sim._jefe is not None and sim._jefe.vivo:
                jefe_dist = math.hypot(sim._jefe.x - j.x,
                                       sim._jefe.y - j.y)
            if len(despiertos) >= 3 and not isinstance(
                    e, C.Destructible):
                if sim.armas.get('canon') \
                        and sim.municion['nucleos'] > 0 and d > 12 \
                        and (jefe_dist is not None
                             and jefe_dist > 9.5
                             or sim.municion['nucleos'] > 2):
                    deseada = 'canon'
                elif sim.armas.get('cetro') \
                        and sim.municion['cristales'] > 3 and d > 5:
                    deseada = 'cetro'
                elif sim.armas.get('incensario') \
                        and sim.municion['aceite'] > 60 and d < 5:
                    deseada = 'incensario'
            if getattr(e, 'es_jefe', False):
                if sim.armas.get('canon') \
                        and sim.municion['nucleos'] > 0 and d > 12:
                    deseada = 'canon'
                elif sim.armas.get('cetro') \
                        and sim.municion['cristales'] > 0 and d > 6:
                    deseada = 'cetro'
                elif sim.armas.get('ballesta') and (
                        sim.municion['virotes'] > 0
                        or sim.arma.cargadores['ballesta'] > 0):
                    deseada = 'ballesta'
            if getattr(e, 'estado', '') == 'dormido' and d > 6 \
                    and sim.armas.get('ballesta') and (
                        sim.municion['virotes'] > 0
                        or sim.arma.cargadores['ballesta'] > 0):
                deseada = 'ballesta'  # radio de alerta 8 m
            # armas de area: nunca dispararlas con el blanco o
            # cualquier despierto dentro del radio de salpicadura
            # (el dano propio de canon/cetro mataba al bot)
            cercano = min((math.hypot(v.x - j.x, v.y - j.y)
                           for v in despiertos), default=99.0)
            def respaldo():
                # primera arma con municion util a esta distancia
                if d < 9 and (sim.municion['cartuchos'] > 0
                              or sim.arma.cargadores['escopeta']
                              > 0):
                    return 'escopeta'
                if sim.municion['virotes'] > 0 \
                        or sim.arma.cargadores['ballesta'] > 0:
                    return 'ballesta'
                if sim.municion['aceite'] > 10:
                    return 'incensario'
                if sim.municion['cristales'] > 0 and d > 6.5:
                    return 'cetro'
                return 'daga'
            if deseada == 'canon' and (d <= 12 or cercano < 8.5):
                deseada = 'cetro' if d > 6.5 and \
                    sim.municion['cristales'] > 0 else respaldo()
            if deseada == 'cetro' and (d <= 6.5 or cercano < 5):
                deseada = respaldo()
            if deseada in ('canon', 'cetro') and sim.vida < 35:
                deseada = respaldo()  # sin salpicadura a 1 HP
            if deseada == 'ballesta' and not (
                    sim.municion['virotes'] > 0
                    or sim.arma.cargadores['ballesta'] > 0):
                deseada = respaldo()
            if deseada == 'escopeta' and not (
                    sim.municion['cartuchos'] > 0
                    or sim.arma.cargadores['escopeta'] > 0):
                deseada = respaldo()
            actual = sim.arma.actual
            viable = (
                (actual == 'escopeta' and d < 11
                 and (sim.municion['cartuchos'] > 0
                      or sim.arma.cargadores['escopeta'] > 0))
                or (actual == 'ballesta' and d > 4
                    and (sim.municion['virotes'] > 0
                         or sim.arma.cargadores['ballesta'] > 0))
                or (actual == 'cetro' and d > 6.5
                    and sim.municion['cristales'] > 0)
                or (actual == 'canon' and d > 12
                    and sim.municion['nucleos'] > 0)
                or (actual == 'incensario' and d < 5.5
                    and sim.municion['aceite'] > 10
                    and (getattr(e, 'tipo', '') in ('arana', 'huevo')
                         or len(despiertos) >= 3))
                or (actual == 'daga' and d < 1.8))
            # excepcion: arma pesada contra jefe/tanque manda
            pesada = (deseada in ('canon', 'cetro', 'ballesta')
                      and getattr(e, 'es_jefe', False)
                      and actual in ('incensario', 'escopeta',
                                     'daga')) \
                or (deseada in ('canon', 'cetro')
                      and actual not in ('canon', 'cetro')) \
                or (deseada == 'ballesta' and actual == 'escopeta'
                    and getattr(e, 'estado', '') == 'dormido') \
                or (deseada == 'incensario'
                    and getattr(e, 'tipo', '') == 'arana'
                    and actual in ('escopeta', 'ballesta',
                                   'cetro', 'canon'))
            if viable and not pesada:
                deseada = actual
            if sim.arma.actual != deseada and not sim.arma.pendiente:
                entrada['cambiar_a'] = deseada
                entrada['disparar'] = False
            # disciplina de gatillo: con canon/cetro en mano no
            # disparar si algo despierto esta dentro de la
            # salpicadura aunque el cambio de arma este en curso
            if actual == 'canon' and cercano < 8.5:
                entrada['disparar'] = False
            if esquiva is not None:
                if esquiva['modo'] == 'veneno':
                    dx = j.x - esquiva['pos'][0]
                    dy = j.y - esquiva['pos'][1]
                    dist = math.hypot(dx, dy)
                    if dist < esquiva.get('radio', 3.2) + 1.0 \
                            and sim._jefe is not None:
                        # salir en tangente: la huida radial desde
                        # el centro telegrafiado es inestable
                        rx = j.x - sim._jefe.x
                        ry = j.y - sim._jefe.y
                        rd = math.hypot(rx, ry) or 1.0
                        deseado = (-ry / rd * orbita_sentido,
                                   rx / rd * orbita_sentido)
                    else:
                        dist = dist or 1.0
                        deseado = (dx / dist * 0.75
                                   - dy / dist * 0.65
                                   * orbita_sentido,
                                   dy / dist * 0.75
                                   + dx / dist * 0.65
                                   * orbita_sentido)
                else:
                    dir_a = esquiva['direccion']
                    perp = (-math.sin(dir_a), math.cos(dir_a))
                    jefe = sim._jefe
                    lado = (j.x - jefe.x) * perp[0] + \
                        (j.y - jefe.y) * perp[1]
                    if lado < 0:
                        perp = (-perp[0], -perp[1])
                    deseado = perp
                entrada['adelante'] = (deseado[0] * math.cos(yaw)
                                       + deseado[1] * math.sin(yaw))
                entrada['lateral'] = (deseado[0] * math.sin(yaw)
                                      - deseado[1] * math.cos(yaw))
            elif sim._jefe is not None and sim._jefe.vivo \
                    and sim._jefe in visibles_todos \
                    and jefe_dist is not None and jefe_dist < 22 \
                    and tipo in ('ir', 'usar', 'jefe'):
                # Orbita de arena: punto en anillo alrededor del
                # jefe alcanzado por ruta navegable, no huida
                # radial pura (eso arrinconaba al bot en las
                # esquinas sur de E1M5). El sentido alterna por
                # variante y se invierte si el anillo no tiene
                # ruta valida en ese sentido.
                if orbita_destino is None or t > orbita_hasta \
                        or math.hypot(orbita_destino[0] - j.x,
                                      orbita_destino[1] - j.y) < 1.4:
                    radio_orbita = (11.0, 10.0, 12.0, 13.0)[
                        variante % 4] + (variante // 4) * 1.5
                    ang = math.atan2(j.y - sim._jefe.y,
                                     j.x - sim._jefe.x)
                    elegido = None
                    for sentido in (orbita_sentido,
                                    -orbita_sentido):
                        for giro in (0.95, 0.65, 1.25, 0.35):
                            cand = (
                                sim._jefe.x + radio_orbita
                                * math.cos(ang + sentido * giro),
                                sim._jefe.y + radio_orbita
                                * math.sin(ang + sentido * giro))
                            if sim.mundo.sector_en(cand) < 0:
                                continue
                            ruta_c = ruta_a(pos, cand)
                            if ruta_c and math.hypot(
                                    ruta_c[-1][0] - cand[0],
                                    ruta_c[-1][1] - cand[1]) < 1.6:
                                elegido = cand
                                orbita_sentido = sentido
                                break
                        if elegido is not None:
                            break
                    if elegido is None and tipo == 'jefe' \
                            and datos is not None:
                        elegido = datos
                    orbita_destino = elegido
                    orbita_hasta = t + 150
                if orbita_destino is not None:
                    ruta_o = ruta_a(pos, orbita_destino)
                    wp = orbita_destino
                    for punto in ruta_o:
                        if math.hypot(punto[0] - j.x,
                                      punto[1] - j.y) > 0.6:
                            wp = punto
                            break
                    dx = wp[0] - j.x
                    dy = wp[1] - j.y
                    dist_o = math.hypot(dx, dy) or 1.0
                    vx, vy = dx / dist_o, dy / dist_o
                    for v in despiertos:
                        dv = math.hypot(v.x - j.x, v.y - j.y)
                        limite = 9.0 if v.es_jefe else 6.0
                        if 0.01 < dv < limite:
                            peso = (limite - dv) / 2.5
                            if v.es_jefe:
                                peso *= 1.6
                            vx += (j.x - v.x) / dv * peso
                            vy += (j.y - v.y) / dv * peso
                    norm = math.hypot(vx, vy) or 1.0
                    deseado = (vx / norm, vy / norm)
                    entrada['adelante'] = (
                        deseado[0] * math.cos(yaw)
                        + deseado[1] * math.sin(yaw))
                    entrada['lateral'] = (
                        deseado[0] * math.sin(yaw)
                        - deseado[1] * math.cos(yaw))
            elif variante >= 12 and esquiva is None:
                # Estilo puerta (reintentos muy tardios): retroceder
                # disparando si hay melee despierto cerca, en vez de
                # cargar a la sala; avanzar solo sin melee a <9 m.
                melee_cerca = [v for v in despiertos
                               if v.defn['ataque'] in (
                                   'cuerpo_a_cuerpo', 'area',
                                   'veneno')
                               and math.hypot(v.x - j.x,
                                              v.y - j.y)
                               < 9 + (variante % 3)]
                entrada['lateral'] = 0.35 * (
                    1 if (t // max(9, 19 - (variante - 12))) % 2 == 0 else -1)
                if melee_cerca and (sim.vida > 40 or d < 6):
                    entrada['adelante'] = -1.0
                elif d > 8:
                    entrada['adelante'] = 0.7
                else:
                    entrada['adelante'] = 0.0
            elif variante >= 8 and esquiva is None:
                # Movimiento estilo bot Fase 5 (reintentos tardios):
                # acercarse disparando, retroceder solo encima.
                # Parametros por variante: sin esto los reintentos
                # 8-15 eran identicos y morian en el mismo sitio.
                periodo8 = max(9, 25 - 2 * (variante - 8))
                amplitud = 0.5 + 0.07 * (variante % 4)
                retroceso = 4.5 + 0.4 * (variante % 3)
                entrada['lateral'] = amplitud if (
                    t // periodo8) % 2 == 0 else -amplitud
                if d < retroceso:
                    entrada['adelante'] = -1.0
                elif d > 7:
                    entrada['adelante'] = 0.8
                elif d > retroceso:
                    entrada['adelante'] = 0.3
            elif variante >= 4:
                # Movimiento de combate generico (reintentos): banda radial al
                # blanco + tangente + repulsion de despiertos
                # cercanos + atraccion suave al objetivo. Sustituye
                # al strafe/retroceso ciego que arrinconaba al bot.
                ux = (j.x - e.x) / d if d > 0.01 else 1.0
                uy = (j.y - e.y) / d if d > 0.01 else 0.0
                sentido = orbita_sentido * (
                    1 if (t // periodo) % 2 == 0 else -1)
                peso_tan = 0.65 + 0.15 * (variante % 4)
                vx = -uy * peso_tan * sentido
                vy = ux * peso_tan * sentido
                if deseada in ('incensario', 'daga') and d > 4.0:
                    vx += -ux * 1.1
                    vy += -uy * 1.1
                elif d < 5.0 + (variante % 3):
                    peso_r = (5.0 + (variante % 3) - d) / 2.5 + 0.3
                    vx += ux * peso_r
                    vy += uy * peso_r
                elif d > 11.0 and getattr(e, 'estado', '') \
                        != 'dormido':
                    vx += -ux * 0.2
                    vy += -uy * 0.2
                for v in despiertos:
                    if v is e:
                        continue
                    dv = math.hypot(v.x - j.x, v.y - j.y)
                    if 0.01 < dv < 5.0:
                        peso = (5.0 - dv) / 2.0
                        vx += (j.x - v.x) / dv * peso
                        vy += (j.y - v.y) / dv * peso
                if tipo in ('ir', 'usar', 'jefe') \
                        and datos is not None:
                    dist_obj = math.hypot(datos[0] - j.x,
                                          datos[1] - j.y)
                    if dist_obj > 3.0:
                        ruta_obj = ruta_a(pos, datos)
                        wp = datos
                        for punto in ruta_obj:
                            if math.hypot(punto[0] - j.x,
                                          punto[1] - j.y) > 0.6:
                                wp = punto
                                break
                        dw = math.hypot(wp[0] - j.x,
                                        wp[1] - j.y) or 1.0
                        peso_obj = 0.1 if any(
                            v.defn['ataque'] in (
                                'cuerpo_a_cuerpo', 'area',
                                'veneno')
                            and math.hypot(v.x - j.x,
                                           v.y - j.y) < 8
                            for v in despiertos) else 2.2 if sim.mundo.nivel[
                            'sectores'][j.sector].get(
                                'especial', '').startswith(
                                    'dano_') else 0.45
                        vx += (wp[0] - j.x) / dw * peso_obj
                        vy += (wp[1] - j.y) / dw * peso_obj
                norm = math.hypot(vx, vy) or 1.0
                deseado = (vx / norm, vy / norm)
                entrada['adelante'] = (
                    deseado[0] * math.cos(yaw)
                    + deseado[1] * math.sin(yaw))
                entrada['lateral'] = (
                    deseado[0] * math.sin(yaw)
                    - deseado[1] * math.cos(yaw))
            elif tipo in ('ir', 'usar') and datos is not None \
                    and math.hypot(datos[0] - j.x,
                                   datos[1] - j.y) > 10 \
                    and d > 4.5:
                # no dejarse empujar lejos de la ruta: avanzar
                # al objetivo disparando al blanco
                ruta_obj = ruta_a(pos, datos)
                wp = datos
                for punto in ruta_obj:
                    if math.hypot(punto[0] - j.x,
                                  punto[1] - j.y) > 0.6:
                        wp = punto
                        break
                dx = wp[0] - j.x
                dy = wp[1] - j.y
                dist_wp = math.hypot(dx, dy) or 1.0
                deseado = (dx / dist_wp, dy / dist_wp)
                entrada['adelante'] = (deseado[0] * math.cos(yaw)
                                       + deseado[1] * math.sin(yaw))
                entrada['lateral'] = (deseado[0] * math.sin(yaw)
                                      - deseado[1] * math.cos(yaw))
            elif sim.vida < 40:
                entrada['adelante'] = -1.0  # kiteo con vida baja
            elif d < 4.5 or (getattr(e, 'tipo', '') == 'cuervo'
                             and d < 3):
                entrada['adelante'] = -1.0
            elif deseada == 'daga' and (
                    sim.municion['cristales'] > 0
                    or sim.municion['nucleos'] > 0):
                # sin municion directa pero con area: retroceder
                # a distancia segura de cetro/canon, no a daga
                entrada['adelante'] = -1.0
            elif deseada in ('incensario', 'daga') and d > 4.5:
                entrada['adelante'] = 0.8  # chorro/daga: acercarse
            elif tipo == 'jefe' and d > 9:
                entrada['adelante'] = 0.5
            elif d > 9:
                entrada['adelante'] = 0.0  # disparar sin entrar
            elif d > 7:
                entrada['adelante'] = 0.3
            elif d > 4.5:
                entrada['adelante'] = 0.15
            tick_bot(entrada)
            continue
        if tipo in ('ir', 'ir_nc', 'jefe'):
            if tipo != 'jefe' and cerca(pos, datos):
                indice += 1
                pos_atasco = None
                ticks_atasco = 0
                continue
            if pos_atasco is not None and math.hypot(
                    pos[0] - pos_atasco[0],
                    pos[1] - pos_atasco[1]) < 0.25:
                ticks_atasco += 1
            else:
                pos_atasco = pos
                ticks_atasco = 0
            if ticks_atasco > 90:
                ticks_atasco = 0
                pos_atasco = None
                tick_bot({'usar': True, 'yaw': j.yaw})
                continue
            tick_bot(ir_a(pos, datos))
        elif tipo in ('usar', 'salida'):
            radio = 0.7 if tipo == 'salida' else 1.5
            if datos is not None and not cerca(pos, datos, radio):
                if pos_atasco is not None and math.hypot(
                        pos[0] - pos_atasco[0],
                        pos[1] - pos_atasco[1]) < 0.25:
                    ticks_atasco += 1
                else:
                    pos_atasco = pos
                    ticks_atasco = 0
                if ticks_atasco > 90:
                    ticks_atasco = 0
                    pos_atasco = None
                    for k in range(8):
                        tick_bot({'usar': True,
                                  'yaw': k * math.pi / 4})
                    continue
                tick_bot(ir_a(pos, datos))
            else:
                for k in range(8):
                    tick_bot({'usar': True, 'yaw': k * math.pi / 4})
                indice += 1
                pos_atasco = None
                ticks_atasco = 0
        elif tipo == 'esperar':
            espera += 1
            tick_bot({'yaw': j.yaw})
            if espera >= datos:
                espera = 0
                indice += 1
                pos_atasco = None
                ticks_atasco = 0
        elif tipo == 'ascensor':
            espera += 1
            # sector movil ascensor que alcanza la altura pedida
            destino_xy = None
            for si, movil in sim.mundo.moviles.items():
                if movil.tipo == 'ascensor' \
                        and movil.suelo_max >= datos - 0.1:
                    bucle = comp['poligonos'][si][0]
                    centro = (sum(p[0] for p in bucle) / len(bucle),
                              sum(p[1] for p in bucle) / len(bucle))
                    if destino_xy is None or math.hypot(
                            centro[0] - j.x, centro[1] - j.y) \
                            < math.hypot(destino_xy[0] - j.x,
                                         destino_xy[1] - j.y):
                        destino_xy = centro
            if destino_xy is not None and j.sector not in \
                    sim.mundo.moviles and not cerca(pos, destino_xy,
                                                    1.2):
                tick_bot(ir_a(pos, destino_xy))
            elif espera > 150 and j.z < datos - 2.5:
                espera = 0
                tick_bot({'usar': True, 'yaw': j.yaw})
            else:
                tick_bot({'yaw': j.yaw})
            if j.z >= datos:
                espera = 0
                indice += 1
                pos_atasco = None
                ticks_atasco = 0
    est = sim.estadisticas()
    jefe = next((e for e in sim.enemigos if e.es_jefe), None)
    resultado = {
        'nivel': nombre, 'dificultad': dificultad,
        'semilla': semilla, 'variante': variante,
        'completado': bool(sim.nivel_completado),
        'muerto': bool(sim.muerto),
        'salida_secreta': bool(sim.salida_secreta),
        'objetivos': [indice, len(objetivos)],
        'ticks': sim.tick_count,
        'tiempo_s': round(est['tiempo_s'], 2),
        'dano_vida_perdida': round(est['dano_recibido'], 2),
        'dano_bruto': round(met.dano_bruto, 2),
        'dano_por_fuente': {k: round(v, 2) for k, v in
                            sorted(met.dano_por_fuente.items())},
        'vida_entrada': round(vida_entrada, 2),
        'vida_min': round(met.vida_min, 2),
        'vida_salida': round(sim.vida, 2),
        'vida_max': sim.vida_max,
        'armadura_entrada': round(armadura_entrada, 2),
        'armadura_salida': round(sim.armadura, 2),
        'tipo_armadura': sim.tipo_armadura,
        'escudo_salida': round(sim.escudo, 2),
        'municion_entrada': municion_entrada,
        'municion_salida': dict(sim.municion),
        'cargadores_salida': dict(sim.arma.cargadores),
        'armas_salida': sorted(a for a, t in sim.armas.items() if t),
        'eliminados': est['eliminados'],
        'enemigos_iniciales': enemigos_iniciales,
        'enemigos_total': est['enemigos_total'],
        'enemigos_vivos': len(sim.enemigos_vivos()),
        'secretos': est['secretos'],
        'secretos_total': est['secretos_total'],
        'recogidas': est['recogidas'],
        'recogidas_total': est['recogidas_total'],
        'disparos': sim.disparos, 'impactos': sim.impactos,
        'precision_pct': round(est['precision_pct'], 2),
        'sigilos': list(sim.sigilos),
        'jefe': ({'id': jefe.tipo, 'vivo': bool(jefe.vivo),
                  'vida': round(jefe.vida, 2),
                  'vida_max': jefe.defn['vida'],
                  'fase': jefe.fase_jefe} if jefe else None),
        'eventos': dict(sorted(met.eventos.items())),
        'abortado': abortado,
        'estado_salida': sim.exportar_estado_jugador(),
        'pos_final': [round(sim.jugador.x, 2),
                      round(sim.jugador.y, 2)],
    }
    return sim, resultado


PREF_CARTAS = ['segundo_aliento', 'sangre_vigia', 'piel_piedra',
               'corazon_brasa', 'escopeta_consagrada',
               'bolsillos_hondos', 'manos_rapidas', 'velo_ligero',
               'punteria_firme', 'pasos_silenciosos', 'filo_largo',
               'ojo_vigia']
PREF_RELIQUIAS = ['escudo_umbral', 'corazon_piedra',
                  'frasco_antiveneno', 'manto_ceniza',
                  'moneda_cuervo', 'ojo_explorador', 'filo_ceniza',
                  'campana_vigia']


def elegir(oferta, preferencias):
    return next((x for x in preferencias if x in oferta), oferta[0])


def jugar_campana(dificultad, perfil, max_reintentos=15,
                  verbose=True):
    """Campana completa en cadena. Devuelve (datos, perfil).
    Reintento tras muerte: mismo estado/semilla de entrada,
    variante de bot distinta (como un humano que reintenta)."""
    datos = {'dificultad': dificultad, 'niveles': [],
             'elecciones': [], 'muertes': 0, 'reintentos': 0,
             'completada': False}
    estado = None
    reliquias = []
    for episodio in (1, 2, 3, 4):
        cartas = []
        indice = 0
        en_secreto = False
        retorno = None
        while True:
            if en_secreto:
                nombre = 'e%dsecreto' % episodio
                indice_nivel = retorno - 1
            else:
                nombre = 'e%dm%d' % (episodio, indice + 1)
                indice_nivel = indice
            semilla = semilla_nivel(episodio, indice_nivel,
                                    en_secreto, dificultad)
            prog = {'cartas_activas': list(cartas),
                    'reliquias': list(reliquias)}
            sim = None
            for intento in range(max_reintentos + 1):
                sim, res = jugar(
                    nombre, dificultad,
                    copy.deepcopy(estado), copy.deepcopy(prog),
                    semilla, variante=intento)
                res['episodio'] = episodio
                res['es_secreto'] = en_secreto
                res['intento'] = intento
                res['cartas_entrada'] = list(cartas)
                res['reliquias_entrada'] = list(reliquias)
                if sim.nivel_completado and not sim.muerto:
                    break
                datos['muertes'] += 1 if sim.muerto else 0
                datos['reintentos'] += 1
                res['fallo'] = 'muerto' if sim.muerto else \
                    'no_completado'
                datos['niveles'].append(res)
                if verbose:
                    print('  FALLO %s %s intento %d: %s t=%.1fs '
                          'vida=%.1f obj=%s' % (
                              dificultad, nombre, intento,
                              res['fallo'], res['tiempo_s'],
                              res['vida_salida'], res['objetivos']))
                sim = None
            if sim is None:
                return datos, perfil
            datos['niveles'].append(res)
            if verbose:
                print('  %s %-10s t=%6.1fs dano_bruto=%6.1f '
                      'vida %5.1f->%5.1f (min %5.1f) arm=%5.1f '
                      'elim=%d/%d sec=%d/%d%s' % (
                          dificultad, nombre, res['tiempo_s'],
                          res['dano_bruto'], res['vida_entrada'],
                          res['vida_salida'], res['vida_min'],
                          res['armadura_salida'],
                          res['eliminados'],
                          res['enemigos_total'], res['secretos'],
                          res['secretos_total'],
                          ' SALIDA-SECRETA'
                          if res['salida_secreta'] else ''))
            estado = sim.exportar_estado_jugador()
            # perfil: registrar como main.gd
            if en_secreto:
                perfil = G.registrar_secreto_encontrado(
                    perfil, episodio)
            else:
                perfil = G.registrar_nivel_completado(
                    perfil, episodio, indice + 1, dificultad)
            if res['salida_secreta'] and not en_secreto:
                # directo al secreto, sin carta
                retorno = indice + 1
                en_secreto = True
                cartas = []
                continue
            destino = retorno if en_secreto else indice + 1
            en_secreto = False
            if destino >= 5:
                # reliquia tras el jefe
                sem_oferta = (SEMILLA_BASE + episodio * 5005
                              + DIFICULTADES.index(dificultad) * 17)
                oferta = P.ofrecer_reliquias(
                    sem_oferta, 5,
                    {'cartas_activas': [],
                     'reliquias': list(reliquias)})
                eleccion = elegir(oferta, PREF_RELIQUIAS)
                r = P.aplicar_eleccion(
                    {'cartas_activas': [],
                     'reliquias': list(reliquias)},
                    eleccion, estado)
                reliquias = r['progresion']['reliquias']
                if r['estado_jugador']:
                    estado = r['estado_jugador']
                perfil = G.registrar_reliquia_campana(
                    perfil, eleccion)
                datos['elecciones'].append({
                    'tras': nombre, 'tipo': 'reliquia',
                    'oferta': oferta, 'elegida': eleccion,
                    'semilla_oferta': sem_oferta})
                if verbose:
                    print('  reliquia ep%d: oferta %s -> %s'
                          % (episodio, oferta, eleccion))
                break
            # carta para el siguiente nivel
            nivel_destino = destino + 1
            sem_oferta = (SEMILLA_BASE + episodio * 100003
                          + nivel_destino * 101
                          + DIFICULTADES.index(dificultad) * 17)
            oferta = P.ofrecer_cartas(
                sem_oferta, nivel_destino,
                {'cartas_activas': [],
                 'reliquias': list(reliquias)})
            eleccion = elegir(oferta, PREF_CARTAS)
            r = P.aplicar_eleccion(
                {'cartas_activas': [],
                 'reliquias': list(reliquias)}, eleccion, estado)
            cartas = r['progresion']['cartas_activas']
            estado = r['estado_jugador']
            datos['elecciones'].append({
                'tras': nombre, 'tipo': 'carta', 'oferta': oferta,
                'elegida': eleccion, 'semilla_oferta': sem_oferta,
                'para': 'e%dm%d' % (episodio, nivel_destino)})
            indice = destino
    datos['completada'] = True
    datos['reliquias_finales'] = list(reliquias)
    return datos, perfil


def resumir_campana(datos):
    ok = [n for n in datos['niveles'] if n['completado']
          and not n['muerto']]
    resumen = {'dificultad': datos['dificultad'],
               'completada': datos['completada'],
               'niveles_ok': len(ok),
               'muertes': datos['muertes'],
               'reintentos': datos['reintentos'],
               'tiempo_s': round(sum(n['tiempo_s'] for n in ok), 2),
               'dano_bruto': round(sum(n['dano_bruto']
                                       for n in ok), 2),
               'dano_vida_perdida': round(
                   sum(n['dano_vida_perdida'] for n in ok), 2),
               'eliminados': sum(n['eliminados'] for n in ok),
               'enemigos_total': sum(n['enemigos_total']
                                     for n in ok),
               'secretos': sum(n['secretos'] for n in ok),
               'secretos_total': sum(n['secretos_total']
                                     for n in ok),
               'recogidas': sum(n['recogidas'] for n in ok),
               'recogidas_total': sum(n['recogidas_total']
                                      for n in ok),
               'disparos': sum(n['disparos'] for n in ok),
               'impactos': sum(n['impactos'] for n in ok),
               'vida_min_global': min((n['vida_min'] for n in ok),
                                      default=None),
               'episodios': {}}
    for episodio in (1, 2, 3, 4):
        niveles = [n for n in ok if n['episodio'] == episodio]
        if niveles:
            resumen['episodios'][str(episodio)] = {
                'niveles': len(niveles),
                'tiempo_s': round(sum(n['tiempo_s']
                                      for n in niveles), 2),
                'dano_bruto': round(sum(n['dano_bruto']
                                        for n in niveles), 2),
                'eliminados': sum(n['eliminados']
                                  for n in niveles),
                'enemigos_total': sum(n['enemigos_total']
                                      for n in niveles),
                'secretos': sum(n['secretos'] for n in niveles),
                'secretos_total': sum(n['secretos_total']
                                      for n in niveles),
                'vida_salida': niveles[-1]['vida_salida'],
                'armadura_salida': niveles[-1]['armadura_salida'],
                'municion_salida': niveles[-1]['municion_salida']}
    if ok:
        resumen['vida_final'] = ok[-1]['vida_salida']
        resumen['armadura_final'] = ok[-1]['armadura_salida']
        resumen['municion_final'] = ok[-1]['municion_salida']
    return resumen


# ------------------------------------------------------------ fuzzing
ESTADOS_ENEMIGO = {'dormido', 'alerta', 'persecucion', 'ataque',
                   'dolor', 'muerto'}
MODOS_VUELO = {'reposo', 'vuelo', 'picado', 'recuperacion',
               'suelo', 'despegue', 'aterrizaje'}
ESTADOS_PUERTA = {'cerrada', 'abriendo', 'abierta', 'cerrando'}
ESTADOS_MOVIL = {'reposo', 'moviendo', 'pausa'}
ESTADOS_ARMA = {'reposo', 'disparando', 'recargando', 'bajando',
                'subiendo'}


class Invariantes:
    def __init__(self):
        self.comprobaciones = 0
        self.violaciones = []

    def ok(self, cond, mensaje):
        self.comprobaciones += 1
        if not cond and len(self.violaciones) < 50:
            self.violaciones.append(mensaje)
        return cond

    def finito(self, valor, mensaje):
        return self.ok(isinstance(valor, (int, float))
                       and math.isfinite(valor), mensaje)


def _finitos_recursivo(inv, valor, ruta):
    if isinstance(valor, bool) or valor is None \
            or isinstance(valor, str):
        return
    if isinstance(valor, (int, float)):
        inv.finito(valor, 'no finito en %s: %r' % (ruta, valor))
    elif isinstance(valor, dict):
        for k, v in valor.items():
            _finitos_recursivo(inv, v, ruta + '.' + str(k))
    elif isinstance(valor, (list, tuple)):
        for i, v in enumerate(valor):
            _finitos_recursivo(inv, v, '%s[%d]' % (ruta, i))


def comprobar_invariantes(sim, inv, contexto, profundo=False):
    """Invariantes de sistemas. Baratos cada tick; profundo
    (sector de cada entidad + snapshot finito) cada N ticks."""
    mods = sim.modificadores
    inv.ok(0.0 <= sim.vida <= sim.vida_max + 1e-9,
           '%s vida fuera de rango %r/%r' % (contexto, sim.vida,
                                              sim.vida_max))
    inv.ok(sim.vida_max == mods['vida_max'],
           '%s vida_max incoherente' % contexto)
    inv.ok(0.0 <= sim.armadura <= C.ARMADURA_MAX + 1e-9,
           '%s armadura %r' % (contexto, sim.armadura))
    inv.ok(sim.tipo_armadura in ('', 'cuero', 'placas'),
           '%s tipo_armadura %r' % (contexto, sim.tipo_armadura))
    inv.ok(0.0 <= sim.escudo <= mods['escudo_max'] + 1e-9,
           '%s escudo %r/%r' % (contexto, sim.escudo,
                                 mods['escudo_max']))
    for tipo_mun, cantidad in sim.municion.items():
        inv.finito(cantidad, '%s municion %s' % (contexto, tipo_mun))
        inv.ok(0 <= cantidad <= sim._municion_max(tipo_mun) + 1e-9,
               '%s municion %s=%r max=%r' % (
                   contexto, tipo_mun, cantidad,
                   sim._municion_max(tipo_mun)))
    for arma_id, carga in sim.arma.cargadores.items():
        inv.ok(0 <= carga <= C.ARMAS[arma_id]['cargador'],
               '%s cargador %s=%r' % (contexto, arma_id, carga))
    inv.ok(sim.arma.actual in C.ARMAS
           and sim.armas.get(sim.arma.actual),
           '%s arma actual %r' % (contexto, sim.arma.actual))
    inv.ok(sim.arma.estado in ESTADOS_ARMA,
           '%s estado arma %r' % (contexto, sim.arma.estado))
    inv.ok(sim.arma.pendiente in ('',) + C.ORDEN_ARMAS,
           '%s arma pendiente %r' % (contexto, sim.arma.pendiente))
    inv.ok(len(sim.sigilos) == len(set(sim.sigilos))
           and all(s in V.SIGILOS for s in sim.sigilos),
           '%s sigilos %r' % (contexto, sim.sigilos))
    inv.ok(sim.veneno_ticks >= 0 and sim.veneno_dps >= 0
           and (sim.veneno_ticks > 0 or sim.veneno_dps == 0),
           '%s veneno jugador %r/%r' % (contexto, sim.veneno_ticks,
                                         sim.veneno_dps))
    inv.ok(sim.muerto == (sim.vida <= 0.0) or sim.muerto,
           '%s muerto/vida incoherente' % contexto)
    j = sim.jugador
    for campo in ('x', 'y', 'z', 'vx', 'vy', 'vz', 'yaw'):
        inv.finito(getattr(j, campo),
                   '%s jugador.%s' % (contexto, campo))
    inv.ok(0 <= j.sector < len(sim.mundo.nivel['sectores']),
           '%s sector jugador %r' % (contexto, j.sector))
    inv.ok(sim.eliminados >= 0 and sim.disparos >= sim.impactos >= 0,
           '%s contadores' % contexto)
    inv.ok(len(sim.secretos_encontrados) <= sim.secretos_total,
           '%s secretos' % contexto)
    ids = set()
    for e in sim.enemigos:
        inv.ok(e.id not in ids, '%s id enemigo duplicado %d'
               % (contexto, e.id))
        ids.add(e.id)
        inv.ok(e.estado in ESTADOS_ENEMIGO,
               '%s enemigo %s estado %r' % (contexto, e.tipo,
                                             e.estado))
        inv.ok(e.modo_vuelo in MODOS_VUELO,
               '%s enemigo %s modo_vuelo %r' % (contexto, e.tipo,
                                                 e.modo_vuelo))
        inv.finito(e.x, '%s enemigo x' % contexto)
        inv.finito(e.y, '%s enemigo y' % contexto)
        inv.finito(e.z, '%s enemigo z' % contexto)
        inv.finito(e.vida, '%s enemigo vida' % contexto)
        inv.ok(e.vida <= e.defn['vida'] + 1e-9,
               '%s enemigo %s vida %r > max %r' % (
                   contexto, e.tipo, e.vida, e.defn['vida']))
        inv.ok(e.vivo == (e.estado != 'muerto'),
               '%s enemigo %s vivo/estado' % (contexto, e.tipo))
        if not e.vivo:
            inv.ok(e.vida <= 0.0,
                   '%s enemigo muerto con vida %r' % (contexto,
                                                       e.vida))
        inv.ok(0 <= e.sector < len(sim.mundo.nivel['sectores']),
               '%s enemigo %s sector %r' % (contexto, e.tipo,
                                             e.sector))
        inv.ok(e.veces_resucitado <= 2,
               '%s resurrecciones %d' % (contexto,
                                          e.veces_resucitado))
        if e.es_jefe:
            inv.ok(e.fase_jefe in (1, 2, 3),
                   '%s fase jefe %r' % (contexto, e.fase_jefe))
            if e.tipo == 'cantor_mayor' and e.vivo:
                inv.ok(e.escudo_activo == bool(
                    sim._destructibles_vivos('cristal_escudo')),
                    '%s escudo cantor incoherente' % contexto)
            if e.tipo == 'madre_aranas' and e.vivo:
                params = P.params_fase_jefe(e.tipo, e.fase_jefe)
                inv.ok(len(sim._destructibles_vivos('huevo'))
                       <= params['max_huevos'],
                       '%s huevos sobre maximo' % contexto)
    for d in sim.destructibles:
        inv.ok(d.tipo in ('huevo', 'cristal_escudo'),
               '%s destructible %r' % (contexto, d.tipo))
        inv.finito(d.x, '%s destructible x' % contexto)
        inv.finito(d.y, '%s destructible y' % contexto)
        inv.ok(d.vida <= d.vida_max + 1e-9,
               '%s destructible vida sobre max' % contexto)
        inv.ok(0 <= d.sector < len(sim.mundo.nivel['sectores']),
               '%s destructible sector %r' % (contexto, d.sector))
    for p in sim.proyectiles:
        inv.finito(p.x, '%s proyectil x' % contexto)
        inv.finito(p.y, '%s proyectil y' % contexto)
        inv.finito(p.z, '%s proyectil z' % contexto)
    for i, puerta in sim.mundo.puertas.items():
        inv.ok(puerta.estado in ESTADOS_PUERTA,
               '%s puerta %d estado %r' % (contexto, i,
                                            puerta.estado))
        inv.ok(puerta.suelo - 1e-9 <= puerta.techo
               <= puerta.techo_abierta + 1e-9,
               '%s puerta %d techo %r fuera [%r,%r]' % (
                   contexto, i, puerta.techo, puerta.suelo,
                   puerta.techo_abierta))
    for i, movil in sim.mundo.moviles.items():
        inv.ok(movil.estado in ESTADOS_MOVIL,
               '%s movil %d estado %r' % (contexto, i, movil.estado))
        inv.ok(movil.suelo_min - 1e-9 <= movil.suelo
               <= movil.suelo_max + 1e-9,
               '%s movil %d suelo %r fuera [%r,%r]' % (
                   contexto, i, movil.suelo, movil.suelo_min,
                   movil.suelo_max))
        inv.ok(movil.techo_min - 1e-9 <= movil.techo
               <= movil.techo_max + 1e-9,
               '%s movil %d techo %r fuera [%r,%r]' % (
                   contexto, i, movil.techo, movil.techo_min,
                   movil.techo_max))
    for li, apertura in sim.mundo.paredes_secretas.items():
        inv.ok(0.0 <= apertura <= 1.0,
               '%s pared secreta %d apertura %r' % (contexto, li,
                                                     apertura))
    if profundo:
        # cada entidad dentro de un sector real del mapa
        inv.ok(sim.mundo.sector_en((j.x, j.y)) >= 0,
               '%s jugador fuera de sector (%r,%r)'
               % (contexto, j.x, j.y))
        for e in sim.enemigos:
            inv.ok(sim.mundo.sector_en((e.x, e.y)) >= 0,
                   '%s enemigo %s fuera de sector (%r,%r)'
                   % (contexto, e.tipo, e.x, e.y))
        for d in sim.destructibles:
            if d.vivo:
                inv.ok(sim.mundo.sector_en((d.x, d.y)) >= 0,
                       '%s destructible fuera de sector' % contexto)
        for r in sim.recogidas:
            if not r.recogida:
                inv.ok(sim.mundo.sector_en((r.x, r.y)) >= 0,
                       '%s recogida %s fuera de sector'
                       % (contexto, r.tipo))
        _finitos_recursivo(inv, sim.estado_guardable(),
                           contexto + '.snapshot')


def _ordenes_aleatorias(rng, ticks):
    """Ordenes por tramos de 5-30 ticks, deterministas por rng.
    Incluye extremos finitos y cambios a armas no poseidas."""
    ordenes = []
    t = 0
    yaw = rng.rango(-math.pi, math.pi)
    while t < ticks:
        tramo = 5 + int(rng.uniforme() * 26)
        yaw += rng.rango(-1.6, 1.6)
        base = {
            'adelante': rng.rango(-1.0, 1.0),
            'lateral': rng.rango(-1.0, 1.0),
            'yaw': yaw,
            'pitch': rng.rango(-0.7, 0.7),
            'disparar': rng.uniforme() < 0.55,
            'usar': rng.uniforme() < 0.10,
            'saltar': rng.uniforme() < 0.08,
            'recargar': rng.uniforme() < 0.05,
            'cambiar_a': '',
        }
        if rng.uniforme() < 0.12:
            base['cambiar_a'] = C.ORDEN_ARMAS[
                int(rng.uniforme() * len(C.ORDEN_ARMAS)) % 6]
        if rng.uniforme() < 0.03:  # extremo finito
            base['adelante'] = rng.rango(-5.0, 5.0)
            base['lateral'] = rng.rango(-5.0, 5.0)
            base['pitch'] = rng.rango(-3.0, 3.0)
        for _ in range(min(tramo, ticks - t)):
            orden = dict(base)
            if rng.uniforme() < 0.05:
                orden['usar'] = True
            ordenes.append(orden)
            t += 1
    return ordenes


def _estado_aleatorio(rng):
    cartas = []
    for cid in P.CARTAS:
        if rng.uniforme() < 0.18:
            cartas.append(cid)
    reliquias = [r for r in P.RELIQUIAS if rng.uniforme() < 0.30]
    prog = P.normalizar_estado({'cartas_activas': cartas,
                                'reliquias': reliquias})
    armas = {a: rng.uniforme() < 0.75 for a in C.ORDEN_ARMAS}
    armas['daga'] = True
    estado = {
        'vida': rng.rango(25.0, 100.0),
        'armadura': rng.rango(0.0, 100.0),
        'tipo_armadura': ('placas' if rng.uniforme() < 0.5
                          else 'cuero'),
        'armas': armas,
        'municion': {k: int(rng.uniforme() * (v + 1))
                     for k, v in C.MUNICION_MAX.items()},
        'cargadores': {'escopeta': int(rng.uniforme() * 7),
                       'ballesta': int(rng.uniforme() * 13)},
        'arma_actual': C.ORDEN_ARMAS[
            int(rng.uniforme() * 6) % 6],
    }
    if estado['armadura'] < 1.0:
        estado['tipo_armadura'] = ''
    return prog, estado


def _hash_snapshot(sim):
    texto = G.canonico(sim.estado_guardable())
    return hashlib.sha256(texto.encode()).hexdigest()[:16]


def fuzz(partidas=240, ticks=1800, semilla_base=20261225,
         verbose=True):
    inv = Invariantes()
    datos = {'partidas': 0, 'ticks': 0, 'ordenes': 0,
             'guardados': 0, 'determinismo': 0,
             'eventos': {}, 'por_dificultad': {},
             'por_nivel': {}, 'muertes': 0, 'completados': 0,
             'semilla_base': semilla_base,
             'semillas': []}
    for i in range(partidas):
        semilla = semilla_base + i * 1000003
        rng = C.Rng(semilla ^ 0xF022)
        nombre = NIVELES[i % len(NIVELES)]
        dificultad = DIFICULTADES[(i // len(NIVELES)
                                   + i) % len(DIFICULTADES)]
        prog, estado = _estado_aleatorio(rng)
        ordenes = _ordenes_aleatorias(rng, ticks)
        datos['semillas'].append(semilla)
        comp = cargar(nombre)
        sim = C.CombateSim(comp, semilla, dificultad,
                           copy.deepcopy(prog),
                           copy.deepcopy(estado))
        contexto = 'fuzz%d %s %s semilla=%d' % (i, nombre,
                                                dificultad,
                                                semilla)
        comprobar_invariantes(sim, inv, contexto + ' t0',
                              profundo=True)
        # subconjuntos: determinismo y guardado a mitad de partida
        hacer_det = (i % 10 == 0)
        hacer_save = (i % 6 == 0)
        tick_save = ticks // 3
        sim_det = None
        sim_save = None
        eventos_save = None
        if hacer_det:
            sim_det = C.CombateSim(comp, semilla, dificultad,
                                   copy.deepcopy(prog),
                                   copy.deepcopy(estado))
        for t, orden in enumerate(ordenes):
            eventos = sim.tick(dict(orden))
            datos['ticks'] += 1
            datos['ordenes'] += 1
            for e in eventos:
                datos['eventos'][e['tipo']] = \
                    datos['eventos'].get(e['tipo'], 0) + 1
            comprobar_invariantes(
                sim, inv, '%s t%d' % (contexto, t),
                profundo=(t % 60 == 0 or t == ticks - 1))
            if inv.violaciones:
                break
            if sim_det is not None:
                sim_det.tick(dict(orden))
            if hacer_save and t == tick_save:
                payload = {'snapshot': sim.estado_guardable(),
                           'campana': {'episodio': int(nombre[1]),
                                       'indice': 0,
                                       'dificultad': dificultad}}
                texto = G.codificar(payload,
                                    {'episodio': int(nombre[1]),
                                     'nivel': 1})
                inv.ok(bool(texto), contexto + ' codificar vacio')
                dec = G.decodificar(texto)
                inv.ok(dec.get('ok'), contexto + ' decodificar '
                       + str(dec))
                if dec.get('ok'):
                    sim_save = C.CombateSim(
                        comp, 999999, dificultad,
                        copy.deepcopy(prog),
                        copy.deepcopy(estado))
                    inv.ok(sim_save.restaurar_estado(
                        dec['payload']['snapshot']),
                        contexto + ' restaurar')
                    inv.ok(G.canonico(sim_save.estado_guardable())
                           == G.canonico(payload['snapshot']),
                           contexto + ' snapshot ida/vuelta '
                           'no identico')
                    texto2 = G.codificar(
                        {'snapshot': sim_save.estado_guardable(),
                         'campana': payload['campana']},
                        {'episodio': int(nombre[1]), 'nivel': 1})
                    inv.ok(texto2 == texto,
                           contexto + ' re-guardar no byte-identico')
                    datos['guardados'] += 1
                    eventos_save = []
            elif sim_save is not None:
                ev2 = sim_save.tick(dict(orden))
                eventos_save.append([e['tipo'] for e in ev2])
                if [e['tipo'] for e in eventos] != \
                        eventos_save[-1]:
                    inv.ok(False, contexto + ' eventos tras '
                           'guardar/cargar divergen t%d' % t)
                    break
        datos['partidas'] += 1
        datos['por_dificultad'][dificultad] = \
            datos['por_dificultad'].get(dificultad, 0) + 1
        datos['por_nivel'][nombre] = \
            datos['por_nivel'].get(nombre, 0) + 1
        datos['muertes'] += 1 if sim.muerto else 0
        datos['completados'] += 1 if sim.nivel_completado else 0
        if sim_det is not None and not inv.violaciones:
            inv.ok(_hash_snapshot(sim) == _hash_snapshot(sim_det),
                   contexto + ' determinismo snapshot')
            inv.ok(sim.estado_resumen() == sim_det.estado_resumen(),
                   contexto + ' determinismo resumen')
            datos['determinismo'] += 1
        if sim_save is not None and not inv.violaciones:
            inv.ok(G.canonico(sim.estado_guardable())
                   == G.canonico(sim_save.estado_guardable()),
                   contexto + ' seguir tras cargar != sin guardar')
        if inv.violaciones:
            print('VIOLACION:', inv.violaciones[0])
            break
        if verbose and (i + 1) % 60 == 0:
            print('  fuzz %d/%d partidas, %d ticks, %d '
                  'invariantes, 0 violaciones'
                  % (i + 1, partidas, datos['ticks'],
                     inv.comprobaciones))
    datos['invariantes'] = inv.comprobaciones
    datos['violaciones'] = inv.violaciones
    datos['eventos'] = dict(sorted(datos['eventos'].items()))
    return datos


# ------------------------------------------- anti soft-lock estatico
def analisis_softlock():
    """Alcanzabilidad independiente: grafo de sectores con
    sigilos progresivos, puertas, paredes secretas, ascensores/
    plataformas (conectan ambos extremos), teletransportes.
    Verifica salida, salida secreta, sigilos, secretos y jefe
    alcanzables y destinos de especiales existentes."""
    inv = Invariantes()
    detalle = {}
    for nombre in NIVELES:
        comp = cargar(nombre)
        nivel = comp['nivel']
        inv.ok(comp.get('avisos') == [],
               '%s avisos compilador %r' % (nombre,
                                             comp.get('avisos')))
        sectores = nivel['sectores']
        # adyacencia con requisitos
        ady = {i: [] for i in range(len(sectores))}
        salidas = []
        salidas_secretas = []
        for li, ld in enumerate(nivel['linedefs']):
            esp = ld['especial']
            if esp == 'salida':
                salidas.append(li)
            elif esp == 'salida_secreta':
                salidas_secretas.append(li)
            if 'dos_lados' not in ld['banderas'] \
                    or 'bloquea_paso' in ld['banderas']:
                continue
            sa = nivel['sidedefs'][ld['lado_izquierdo']]['sector']
            sb = nivel['sidedefs'][ld['lado_derecho']]['sector']
            # abertura transitable en algun estado del especial:
            # puerta abierta, pared secreta abierta, movil en
            # extremo favorable -> basta altura de paso potencial
            suelo_a = sectores[sa].get('suelo_min',
                                       sectores[sa]['suelo'])
            suelo_b = sectores[sb].get('suelo_min',
                                       sectores[sb]['suelo'])
            techo_a = sectores[sa]['techo']
            techo_b = sectores[sb]['techo']
            if min(techo_a, techo_b) - max(suelo_a, suelo_b) \
                    < V.PLAYER_HEIGHT - 0.55:
                # puede ser escalon de ascensor: suelo_max acerca
                suelo_a2 = sectores[sa].get('suelo_max',
                                            sectores[sa]['suelo'])
                suelo_b2 = sectores[sb].get('suelo_max',
                                            sectores[sb]['suelo'])
                if min(techo_a, techo_b) - min(
                        max(suelo_a, suelo_b),
                        max(suelo_a2, suelo_b2)) \
                        < V.PLAYER_HEIGHT - 0.55:
                    continue
            requisito = None
            if esp == 'puerta_sigilo':
                inv.ok(1 <= ld['tag'] <= 3,
                       '%s puerta_sigilo tag %r' % (nombre,
                                                     ld['tag']))
                requisito = V.SIGILOS[ld['tag'] - 1] \
                    if 1 <= ld['tag'] <= 3 else None
            ady[sa].append((sb, requisito, esp))
            ady[sb].append((sa, requisito, esp))
        inv.ok(len(salidas) == 1,
               '%s salidas=%d' % (nombre, len(salidas)))
        episodio = int(nombre[1])
        es_origen = (not nombre.endswith('secreto')
                     and int(nombre[3]) - 1
                     == ORIGEN_SECRETO[episodio])
        inv.ok(len(salidas_secretas) == (1 if es_origen else 0),
               '%s salidas_secretas=%d origen=%s'
               % (nombre, len(salidas_secretas), es_origen))
        # destinos de especiales
        tags_moviles = {s['tag'] for s in sectores if s['tag']}
        for li, ld in enumerate(nivel['linedefs']):
            if ld['especial'] in ('ascensor', 'interruptor',
                                  'techo_trampa', 'plataforma',
                                  'teletransporte'):
                inv.ok(ld['tag'] in tags_moviles,
                       '%s %s tag %d sin sector destino'
                       % (nombre, ld['especial'], ld['tag']))
            if ld['especial'] in ('puerta', 'puerta_sigilo',
                                  'puerta_cierre'):
                secs = [nivel['sidedefs'][ld[c]]['sector']
                        for c in ('lado_derecho', 'lado_izquierdo')
                        if ld[c] >= 0]
                inv.ok(any(sectores[s].get('especial') == 'puerta'
                           for s in secs),
                       '%s %s sin sector puerta' % (nombre,
                                                     ld['especial']))
        # alcanzabilidad progresiva con sigilos y teletransportes
        inicio = next(c for c in nivel['cosas']
                      if c['tipo'] == 'inicio_jugador')
        sector_inicio = comp['sector_cosa'][
            nivel['cosas'].index(inicio)]
        alcanzados = {sector_inicio}
        sigilos = set()
        cambio = True
        while cambio:
            cambio = False
            for i, cosa in enumerate(nivel['cosas']):
                if comp['sector_cosa'][i] in alcanzados \
                        and cosa['tipo'].startswith('sigilo_'):
                    sig = cosa['tipo'][7:]
                    if sig not in sigilos:
                        sigilos.add(sig)
                        cambio = True
            for s in list(alcanzados):
                for vecino, requisito, esp in ady[s]:
                    if requisito and requisito not in sigilos:
                        continue
                    if vecino not in alcanzados:
                        alcanzados.add(vecino)
                        cambio = True
            # teletransportes desde sectores alcanzados
            for li, ld in enumerate(nivel['linedefs']):
                if ld['especial'] != 'teletransporte':
                    continue
                secs = [nivel['sidedefs'][ld[c]]['sector']
                        for c in ('lado_derecho', 'lado_izquierdo')
                        if ld[c] >= 0]
                if not any(s in alcanzados for s in secs):
                    continue
                for i, cosa in enumerate(nivel['cosas']):
                    if cosa['tipo'] == 'destino_teletransporte' \
                            and sectores[comp['sector_cosa'][i]][
                                'tag'] == ld['tag'] \
                            and comp['sector_cosa'][i] \
                            not in alcanzados:
                        alcanzados.add(comp['sector_cosa'][i])
                        cambio = True
        # salida alcanzable: sector adyacente a la linedef salida
        for li in salidas + salidas_secretas:
            ld = nivel['linedefs'][li]
            secs = [nivel['sidedefs'][ld[c]]['sector']
                    for c in ('lado_derecho', 'lado_izquierdo')
                    if ld[c] >= 0]
            inv.ok(any(s in alcanzados for s in secs),
                   '%s %s no alcanzable' % (nombre, ld['especial']))
        secretos = [i for i, s in enumerate(sectores)
                    if s.get('especial') == 'secreto']
        for s in secretos:
            inv.ok(s in alcanzados,
                   '%s secreto sector %d no alcanzable'
                   % (nombre, s))
        for i, cosa in enumerate(nivel['cosas']):
            if cosa['tipo'].startswith(('sigilo_', 'jefe_')):
                inv.ok(comp['sector_cosa'][i] in alcanzados,
                       '%s %s no alcanzable' % (nombre,
                                                 cosa['tipo']))
        detalle[nombre] = {
            'sectores': len(sectores),
            'alcanzados': len(alcanzados),
            'secretos': len(secretos),
            'sigilos': sorted(sigilos)}
    return {'invariantes': inv.comprobaciones,
            'violaciones': inv.violaciones, 'detalle': detalle}


# ---------------------------------------------------------------- CLI
def tabla_campana(datos):
    lineas = []
    for d in datos['niveles']:
        if not d['completado']:
            continue
        mun = '/'.join(str(round(d['municion_salida'][k])) for k in
                       ('cartuchos', 'virotes', 'cristales',
                        'aceite', 'nucleos'))
        lineas.append(
            '| %s | %.1f | %.1f | %.1f | %.1f/%.1f | %s | '
            '%d/%d | %d/%d | %d/%d | %.0f%% |' % (
                d['nivel'].upper(), d['tiempo_s'], d['dano_bruto'],
                d['dano_vida_perdida'], d['vida_salida'],
                d['armadura_salida'], mun, d['eliminados'],
                d['enemigos_total'], d['secretos'],
                d['secretos_total'], d['recogidas'],
                d['recogidas_total'], d['precision_pct']))
    return lineas


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('modo', choices=('campana', 'fuzz', 'todo'))
    ap.add_argument('--dificultades',
                    default='vigia,verdugo,corona')
    ap.add_argument('--partidas', type=int, default=240)
    ap.add_argument('--ticks', type=int, default=1800)
    ap.add_argument('--json', default='')
    args = ap.parse_args()
    salida = {}
    fallos = 0
    inicio = time.time()
    if args.modo in ('campana', 'todo'):
        perfil = G.perfil_inicial()
        salida['campanas'] = {}
        for dificultad in args.dificultades.split(','):
            dificultad = dificultad.strip()
            if dificultad == 'corona':
                legal = G.dificultad_disponible(perfil, 'corona')
                print('Corona disponible en perfil: %s '
                      '(campana_completada_en=%s)'
                      % (legal, perfil['campana_completada_en']))
                if not legal:
                    print('Corona NO desbloqueada: se fuerza solo '
                          'en prueba registrando fin de campana '
                          'en Verdugo en el perfil de QA')
                    perfil = G.registrar_fin_campana(perfil,
                                                     'verdugo')
            print('== Campana %s ==' % dificultad)
            datos, perfil = jugar_campana(dificultad, perfil)
            resumen = resumir_campana(datos)
            datos['resumen'] = resumen
            salida['campanas'][dificultad] = datos
            print('| Nivel | t bot s | dano bruto | vida '
                  'perdida | vida/arm salida | mun c/v/cr/a/n | '
                  'elim | secretos | recogidas | precision |')
            print('|---|---:|---:|---:|---:|---|---:|---:|---:|'
                  '---:|')
            for linea in tabla_campana(datos):
                print(linea)
            print('Resumen %s: %s' % (dificultad, json.dumps(
                resumen, ensure_ascii=False)))
            print('Elecciones: %s' % json.dumps(
                datos['elecciones'], ensure_ascii=False))
            if not datos['completada']:
                fallos += 1
        salida['perfil_final'] = perfil
        print('Perfil final: corona=%s completada_en=%s '
              'secretos=%s reliquias=%s' % (
                  perfil['corona_desbloqueada'],
                  perfil['campana_completada_en'],
                  perfil['secretos_encontrados'],
                  perfil['reliquias_campana']))
    if args.modo in ('fuzz', 'todo'):
        print('== Analisis anti soft-lock ==')
        soft = analisis_softlock()
        salida['softlock'] = soft
        print('softlock: %d invariantes, %d violaciones'
              % (soft['invariantes'], len(soft['violaciones'])))
        for v in soft['violaciones']:
            print('  VIOLACION', v)
        fallos += len(soft['violaciones'])
        print('== Fuzzing ==')
        datos_fuzz = fuzz(args.partidas, args.ticks)
        salida['fuzz'] = datos_fuzz
        print('fuzz: %d partidas, %d ticks/ordenes, %d '
              'invariantes, %d guardados ida/vuelta, %d '
              'determinismo, %d muertes, %d completados, '
              '%d violaciones' % (
                  datos_fuzz['partidas'], datos_fuzz['ticks'],
                  datos_fuzz['invariantes'],
                  datos_fuzz['guardados'],
                  datos_fuzz['determinismo'],
                  datos_fuzz['muertes'],
                  datos_fuzz['completados'],
                  len(datos_fuzz['violaciones'])))
        print('por_dificultad: %s por_nivel: %s' % (
            datos_fuzz['por_dificultad'],
            datos_fuzz['por_nivel']))
        fallos += len(datos_fuzz['violaciones'])
    print('Tiempo total QA: %.1f s' % (time.time() - inicio))
    if args.json:
        with open(args.json, 'w', encoding='utf-8') as f:
            json.dump(salida, f, ensure_ascii=False, indent=1)
        print('JSON escrito en', args.json)
    return 1 if fallos else 0


if __name__ == '__main__':
    sys.exit(main())
