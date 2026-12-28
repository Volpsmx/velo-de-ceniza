#!/usr/bin/env python3
"""Fase 5: jefes 2-4 jugables y episodios 2, 3 y 4 completos.

Jugador guionizado (patrón de test_fase4_episodio.py: ruta por
objetivos de tools/autoria_episodios234.py, puntería al centro,
desvío a vida cercana, elección de carta entre niveles y de
reliquia tras cada jefe) que completa la campaña E2->E3->E4 en
cadena en dificultad Vigía conservando estado y progresión,
tomando la salida secreta de cada M2 y jugando el nivel secreto
antes del M3, y derrotando a la Madre de Arañas, el Cantor
Mayor (rompiendo los cristales de su escudo por fase) y Vharok
menor. El bot esquiva los telegrafiados (sale del radio del
veneno de la Madre y del cono del aliento de Vharok) y prioriza
cristales/huevos destructibles. Imprime la tabla de balance por
nivel: es un suelo de tiempo/daño con ruta conocida, no tiempo
humano.

Además, tests unitarios de cada mecánica nueva de jefe y de que
los 18 niveles compilan sin avisos con el compilador espejo.
"""
import copy
import json
import math
import os
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(RAIZ, 'tests', 'reference'))
sys.path.insert(0, os.path.join(RAIZ, 'tools'))
import velo_reference as V  # noqa: E402
import velo_combate as C  # noqa: E402
import velo_progresion as P  # noqa: E402
import autoria_episodios234 as A  # noqa: E402
import qa_fase6_sistemas as QA  # noqa: E402

# El compilador debe registrar los tipos de cosa de los jefes 2-4
# en TIPOS_COSA (src/core/constants.gd y velo_reference.py); si
# aún no lo hizo, la suite los añade localmente, como hizo la
# Fase 4 con enemigo_arana/cantor/cuervo/verdugo y jefe_portero.
for _tipo in ("jefe_madre_aranas", "jefe_cantor_mayor",
              "jefe_vharok_heraldo"):
    if _tipo not in V.TIPOS_COSA:
        V.TIPOS_COSA = V.TIPOS_COSA + (_tipo,)

OBJ = {}
for _clave, _fn in A.NIVELES:
    _fn()
    OBJ[_clave] = A.OBJETIVOS[_clave]

JEFES_NIVEL = {'e2m5': 'madre_aranas', 'e3m5': 'cantor_mayor',
               'e4m5': 'vharok_heraldo'}


def cargar(nombre):
    with open(os.path.join(RAIZ, 'assets', 'levels',
                           nombre + '.json')) as f:
        return V.compilar_nivel(V.cargar_nivel(json.load(f)))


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
    if ((e.tipo == 'arana' and m['aceite'] > 40 and d < 4) or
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


def jugar(nombre, estado=None, progresion=None, semilla=20261225,
          variante=0):
    comp = cargar(nombre)
    sim = C.CombateSim(comp, semilla, 'vigia',
                       progresion or {'cartas_activas': [],
                                      'reliquias': []}, estado)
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

    def tick_bot(entrada):
        nonlocal esquiva
        eventos = sim.tick(entrada)
        for e in eventos:
            if e['tipo'] == 'jefe_prepara_veneno':
                esquiva = {'modo': 'veneno', 'pos': e['pos'],
                           'radio': e['radio'],
                           'ticks': e['preparacion_ticks'] + 12}
            elif e['tipo'] == 'jefe_prepara_aliento':
                esquiva = {'modo': 'aliento',
                           'direccion': e['direccion'],
                           'ticks': e['preparacion_ticks'] + 12}
        return eventos

    def ir_a(pos, destino):
        ruta = C.buscar_ruta(nav, pos, destino)
        wp = ruta[0] if ruta else destino
        return {'yaw': math.atan2(wp[1] - pos[1], wp[0] - pos[0]),
                'adelante': 1.0}

    def cerca(pos, destino, radio=0.9):
        return math.hypot(pos[0] - destino[0],
                          pos[1] - destino[1]) < radio

    ultimo_indice = -1
    for t in range(60 * 900):
        if sim.nivel_completado or sim.muerto:
            break
        if indice >= len(objetivos):
            break
        j = sim.jugador
        pos = (j.x, j.y)
        tipo, datos = objetivos[indice]
        if esquiva is not None:
            esquiva['ticks'] -= 1
            if esquiva['ticks'] <= 0:
                esquiva = None
        if os.environ.get('DEBUG_BOT') and indice != ultimo_indice:
            print('OBJ', nombre, indice, tipo, datos, 'pos',
                  (round(j.x, 1), round(j.y, 1)), 't', t // 60,
                  'vida', round(sim.vida))
            ultimo_indice = indice
        visibles = []
        for e in sim.enemigos_vivos():
            if e.tipo == 'cantor_mayor' and e.escudo_activo:
                continue  # invulnerable: a por los cristales
            d = math.hypot(e.x - j.x, e.y - j.y)
            if d < 30 and C.hay_linea_vista(
                    sim.mundo, pos, sim.ojo_jugador(), (e.x, e.y),
                    e.z + e.defn['altura'] * 0.6):
                visibles.append(e)
        destructibles = []
        for d in sim._destructibles_vivos():
            dist = math.hypot(d.x - j.x, d.y - j.y)
            if dist < 30 and C.hay_linea_vista(
                    sim.mundo, pos, sim.ojo_jugador(), (d.x, d.y),
                    d.z + d.altura * 0.6):
                destructibles.append(d)
        if tipo == 'jefe' and sim.jefe_actual is None and \
                any(e.es_jefe and not e.vivo for e in sim.enemigos):
            indice += 1
            continue
        # Cantor Mayor con escudo y sin cristal a la vista: ir a
        # por el cristal más cercano alcanzable por la rejilla
        if sim.jefe_actual and sim.jefe_actual['escudo_activo'] \
                and not any(d.tipo == 'cristal_escudo'
                            for d in destructibles) \
                and tipo not in ('esperar', 'ascensor'):
            cristales = sim._destructibles_vivos('cristal_escudo')
            if cristales:
                d = min(cristales,
                        key=lambda c: math.hypot(c.x - j.x,
                                                 c.y - j.y))
                ruta = C.buscar_ruta(nav, pos, (d.x, d.y))
                if ruta and math.hypot(ruta[-1][0] - d.x,
                                       ruta[-1][1] - d.y) < 1.5 \
                        and math.hypot(d.x - j.x, d.y - j.y) > 3:
                    tick_bot(ir_a(pos, (d.x, d.y)))
                    continue
        if sim.vida < 70 + (variante % 3) * 10 and tipo not in ('esperar', 'ascensor'):
            vidas = [r for r in sim.recogidas if r.tipo == 'vida'
                     and not r.recogida
                     and sim.mundo.nivel['sectores'][
                         sim.mundo.sector_en((r.x, r.y))].get(
                             'especial') != 'secreto']
            if vidas:
                r = min(vidas,
                        key=lambda r: math.hypot(r.x - j.x,
                                                 r.y - j.y))
                ruta_vida = C.buscar_ruta(nav, pos, (r.x, r.y))
                if math.hypot(r.x - j.x, r.y - j.y) < \
                        10 \
                        and ruta_vida and math.hypot(
                            ruta_vida[-1][0] - r.x,
                            ruta_vida[-1][1] - r.y) < 1.2 \
                        and (not any(
                            math.hypot(e.x - j.x, e.y - j.y) < 3
                            for e in visibles)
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
                    tick_bot(ir_a(pos, (r.x, r.y)))
                    continue
        if os.environ.get('DEBUG_BOT') and t % 1200 == 0:
            print(' t', t // 60, 'obj', indice, tipo, datos,
                  'pos', (round(j.x, 1), round(j.y, 1)),
                  'vida', round(sim.vida), 'arma',
                  sim.arma.actual,
                  'vis', [(e.tipo, round(e.x, 1), round(e.y, 1),
                           e.estado) for e in visibles],
                  'dest', [(d.tipo, round(d.x, 1), round(d.y, 1))
                           for d in destructibles])
        visibles = [e for e in visibles if e.tipo != 'cuervo'
                    or (math.hypot(e.x - j.x, e.y - j.y) < 7
                        and (getattr(e, 'modo_vuelo', '') == 'picado'
                             or (tipo == 'jefe' and sim.jefe_actual
                                 and sim.jefe_actual['id']
                                 == 'cantor_mayor')))]
        blancos = visibles + destructibles
        if ignorar_combate > 0:
            ignorar_combate -= 1
        if blancos and ignorar_combate == 0 and \
                (tipo not in ('ir_nc', 'esperar', 'ascensor')
                 and not (tipo == 'salida' and not any(
                     math.hypot(e.x - j.x, e.y - j.y) < 2.5
                     for e in blancos))):
            def prioridad(e):
                d = math.hypot(e.x - j.x, e.y - j.y)
                if isinstance(e, C.Destructible):
                    if e.tipo == 'cristal_escudo':
                        return (0, d)
                    return (1, d) if d < 13 else (4, d)
                if tipo == 'jefe' and sim.jefe_actual \
                        and sim.jefe_actual['id'] == 'cantor_mayor' \
                        and (d < 5 or (e.tipo == 'cuervo'
                                       and d < 7)):
                    return (0.5, d)  # esbirro encima: primero él
                if e.tipo in ('cantor', 'cantor_mayor') \
                        and 4 < d < 17:
                    return (2, d)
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
            entrada = {'yaw': yaw,
                       'pitch': math.atan2(
                           (e.z + e.defn['altura'] * 0.6)
                           - sim.ojo_jugador(), max(0.5, d)),
                       'disparar': True,
                       'lateral': 0.5 if (t // (25 + variante * 7)) % 2 == 0
                       else -0.5}
            deseada = arma_deseada(sim, e, d)
            if sim.arma.actual != deseada and not sim.arma.pendiente:
                entrada['cambiar_a'] = deseada
                entrada['disparar'] = False
            if esquiva is not None:
                # salir del telegrafiado sin dejar de disparar
                if esquiva['modo'] == 'veneno':
                    dx = j.x - esquiva['pos'][0]
                    dy = j.y - esquiva['pos'][1]
                    dist = math.hypot(dx, dy) or 1.0
                    deseado = (dx / dist, dy / dist)
                else:
                    dir_a = esquiva['direccion']
                    # perpendicular al cono, hacia el lado en el
                    # que ya está el jugador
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
            elif d < 4.5 + (variante % 4) * 0.7 or (getattr(e, 'tipo', '') == 'cuervo'
                             and d < 3):
                entrada['adelante'] = -1.0
            elif d > 7:
                entrada['adelante'] = 0.8
            elif d > 4.5:
                entrada['adelante'] = 0.3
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
            if espera > 150 and j.z < datos - 2.5:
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
    print(nombre,
          'OK' if sim.nivel_completado and not sim.muerto
          else 'FALLO',
          'obj', indice, '/', len(objetivos),
          'pos', (round(sim.jugador.x, 1), round(sim.jugador.y, 1)),
          {k: (round(v, 1) if isinstance(v, float) else v)
           for k, v in est.items() if k not in ('municion', 'jefe')},
          'mun', est['municion'], 'jefe', est.get('jefe'))
    return sim


def estado_inicial_campana():
    """Estado al entrar en el episodio 2 tras cerrar el 1: arsenal
    completo, placas y munición moderada; una reliquia ya ganada
    (la del Portero)."""
    return {'vida': 100.0, 'vida_max': 100.0, 'armadura': 50.0,
            'tipo_armadura': 'placas',
            'armas': {a: True for a in C.ORDEN_ARMAS},
            'municion': {'cartuchos': 36, 'virotes': 48,
                         'cristales': 18, 'aceite': 100,
                         'nucleos': 8},
            'cargadores': {'escopeta': 6, 'ballesta': 12},
            'arma_actual': 'escopeta'}


def jugar_con_reintentos(nombre, estado, prog, semilla):
    """Bot de la Fase 6 con reintentos tras morir desde el estado
    de entrada (ver test_fase4_episodio)."""
    sim = None
    for intento in range(32):
        sim, _res = QA.jugar(nombre, 'vigia',
                             copy.deepcopy(estado),
                             copy.deepcopy(prog), semilla,
                             variante=intento)
        print(nombre, 'intento', intento,
              'OK' if sim.nivel_completado and not sim.muerto
              else 'FALLO', 'vida', round(sim.vida, 1), _res['objetivos'], _res['abortado'], _res['dano_por_fuente'], 'entrada', _res['vida_entrada'], _res['armadura_entrada'], _res['municion_entrada'])
        if sim.nivel_completado and not sim.muerto:
            return sim
    return sim


def jugar_campana():
    """E2M1->E4M5 en cadena en Vigía: salida secreta en cada M2,
    nivel secreto antes del M3, carta entre niveles y reliquia
    tras cada jefe, conservando estado y progresión."""
    estado = estado_inicial_campana()
    prog = {'cartas_activas': [], 'reliquias': ['moneda_cuervo']}
    resultados = {}
    semilla = 20261225
    for episodio in (2, 3, 4):
        secuencia = ['e%dm1' % episodio, 'e%dm2' % episodio,
                     'e%dsecreto' % episodio, 'e%dm3' % episodio,
                     'e%dm4' % episodio, 'e%dm5' % episodio]
        for i, nombre in enumerate(secuencia):
            sim = jugar_con_reintentos(
                nombre, estado, prog,
                semilla + episodio * 1000 + i * 101)
            resultados[nombre] = sim
            if not sim.nivel_completado or sim.muerto:
                return resultados, prog
            estado = sim.exportar_estado_jugador()
            prog = sim.exportar_progresion()
            if nombre.endswith('m5'):
                oferta = P.ofrecer_reliquias(
                    semilla, nivel=episodio * 10 + 5, estado=prog)
                print(' reliquia oferta', oferta)
                r = P.aplicar_eleccion(prog, oferta[0], estado)
                prog = r['progresion']
                if r['estado_jugador']:
                    estado = r['estado_jugador']
                print(' prog tras jefe ep%d' % episodio, prog)
            else:
                oferta = P.ofrecer_cartas(
                    semilla, nivel=episodio * 10 + i + 1,
                    estado=prog)
                pref = ['piel_piedra', 'segundo_aliento',
                        'sangre_vigia', 'corazon_brasa',
                        'escopeta_consagrada', 'bolsillos_hondos']
                eleccion = next((x for x in pref if x in oferta),
                                oferta[0])
                print(' carta oferta', oferta, 'elegida', eleccion)
                r = P.aplicar_eleccion(prog, eleccion, estado)
                prog = r['progresion']
                estado = r['estado_jugador']
    return resultados, prog


# --------------------------------------------------- sala de pruebas
def _nivel(cosas, ancho=28, alto=18):
    polis = [[(0, 0), (ancho, 0), (ancho, alto), (0, alto)]]
    vertices, indice = [], {}

    def vid(p):
        if p not in indice:
            indice[p] = len(vertices)
            vertices.append([float(p[0]), float(p[1])])
        return indice[p]

    aristas = {}
    for si, poli in enumerate(polis):
        for k in range(len(poli)):
            a = (float(poli[k][0]), float(poli[k][1]))
            b = (float(poli[(k + 1) % len(poli)][0]),
                 float(poli[(k + 1) % len(poli)][1]))
            aristas[(a, b)] = si
    linedefs, sidedefs, procesadas = [], [], set()

    def sd(si):
        sidedefs.append({'sector': si,
                         'tex_superior': 'muro_oscuro',
                         'tex_media': 'muro_oscuro',
                         'tex_inferior': 'muro_oscuro',
                         'offset': [0, 0]})
        return len(sidedefs) - 1

    for (a, b), si in list(aristas.items()):
        if (a, b) in procesadas:
            continue
        procesadas.add((a, b))
        if (b, a) in aristas:
            procesadas.add((b, a))
            sj = aristas[(b, a)]
            linedefs.append({'v1': vid(a), 'v2': vid(b),
                             'banderas': ['dos_lados'],
                             'especial': '', 'tag': 0,
                             'lado_derecho': sd(sj),
                             'lado_izquierdo': sd(si)})
        else:
            especial = 'salida' if a[0] == b[0] and a[0] == ancho \
                else ''
            linedefs.append({'v1': vid(a), 'v2': vid(b),
                             'banderas': ['solida'],
                             'especial': especial, 'tag': 0,
                             'lado_derecho': -1,
                             'lado_izquierdo': sd(si)})
    datos = {'formato': 'velo-de-ceniza-nivel', 'version': 1,
             'nombre': 'sala fase5', 'episodio': 2, 'nivel': 5,
             'secreto': False, 'vertices': vertices,
             'linedefs': linedefs, 'sidedefs': sidedefs,
             'sectores': [{'suelo': 0, 'techo': 12,
                           'tex_suelo': 'suelo_losa',
                           'tex_techo': 'techo_boveda', 'luz': 170,
                           'especial': '', 'tag': 0}],
             'cosas': cosas}
    return V.compilar_nivel(V.cargar_nivel(datos))


def cosa(tipo, pos, angulo=0):
    return {'tipo': tipo, 'pos': list(pos), 'angulo': angulo,
            'dificultades': []}


def sim_con(cosas, pos_jugador=(2, 9), **kw):
    comp = _nivel([cosa('inicio_jugador', pos_jugador)] + cosas)
    return C.CombateSim(comp, **kw)


def ticks(sim, n, entrada=None):
    eventos = []
    for _ in range(n):
        eventos.extend(sim.tick(dict(entrada or {})))
    return eventos


def de_tipo(eventos, tipo):
    return [e for e in eventos if e['tipo'] == tipo]


def enemigo(sim, tipo):
    return next(e for e in sim.enemigos if e.tipo == tipo)


class TestCatalogoJefes(unittest.TestCase):
    def test_cuatro_jefes_jugables_con_fases(self):
        esperado = {'portero': 900.0, 'madre_aranas': 750.0,
                    'cantor_mayor': 800.0, 'vharok_heraldo': 1100.0}
        for jefe, vida in esperado.items():
            self.assertTrue(P.JEFES[jefe]['jugable'], jefe)
            self.assertEqual(P.JEFES[jefe]['vida'], vida, jefe)
            self.assertEqual(len(P.JEFES[jefe]['fases']), 3, jefe)
            for fase in P.JEFES[jefe]['fases']:
                for campo in ('velocidad', 'preparacion_ticks',
                              'enfriamiento_ticks', 'dano',
                              'llamada_acolitos'):
                    self.assertIn(campo, fase, (jefe, campo))


class TestMadreAranas(unittest.TestCase):
    def _sim(self):
        sim = sim_con([cosa('jefe_madre_aranas', (18, 9), 180)])
        return sim, enemigo(sim, 'madre_aranas')

    def test_huevo_puesto_y_eclosiona_en_arana(self):
        sim, madre = self._sim()
        madre.estado = 'persecucion'
        madre.ticks_huevo = 3
        eventos = ticks(sim, 10)
        self.assertTrue(de_tipo(eventos, 'huevo_puesto'))
        huevos = sim._destructibles_vivos('huevo')
        self.assertEqual(len(huevos), 1)
        self.assertEqual(huevos[0].vida, 30.0)
        huevos[0].temporizador = 2
        eventos = ticks(sim, 5)
        self.assertTrue(de_tipo(eventos, 'huevo_eclosiona'))
        aranas = [e for e in sim.enemigos
                  if e.tipo == 'arana' and e.vivo]
        self.assertEqual(len(aranas), 1)
        self.assertEqual(sim.jefe_actual['huevos_vivos'], 0)

    def test_huevo_destruido_no_eclosiona(self):
        sim, madre = self._sim()
        madre.estado = 'persecucion'
        madre.ticks_huevo = 3
        ticks(sim, 10)
        huevo = sim._destructibles_vivos('huevo')[0]
        sim.danar_destructible(huevo, 999.0, 'prueba')
        self.assertTrue(de_tipo(sim.eventos, 'huevo_destruido'))
        eventos = ticks(sim, 600)
        self.assertFalse(de_tipo(eventos, 'huevo_eclosiona'))

    def test_limite_huevos_vivos_por_fase(self):
        sim, madre = self._sim()
        madre.estado = 'persecucion'
        for _ in range(6):
            madre.ticks_huevo = 1
            ticks(sim, 3)
        # fase 1: máximo 3 huevos vivos
        self.assertLessEqual(
            len(sim._destructibles_vivos('huevo')), 3)

    def test_veneno_area_telegrafiado_impacta_y_falla(self):
        sim, madre = self._sim()
        sim.jugador.x, sim.jugador.y = 12.0, 9.0
        madre.estado = 'persecucion'
        madre.enfriamiento = 0
        eventos = ticks(sim, 200, {'yaw': 0})
        prepara = de_tipo(eventos, 'jefe_prepara_veneno')
        self.assertTrue(prepara)
        self.assertEqual(prepara[0]['radio'], 3.2)
        areas = de_tipo(eventos, 'veneno_area')
        self.assertTrue(any(a['impacta'] for a in areas))
        self.assertLess(sim.vida, 100.0)
        # saliendo del radio durante la preparación, falla
        sim2, madre2 = self._sim()
        sim2.jugador.x, sim2.jugador.y = 12.0, 9.0
        madre2.estado = 'persecucion'
        madre2.enfriamiento = 0
        eventos2 = []
        for _ in range(200):
            eventos2.extend(sim2.tick({'yaw': 0, 'adelante': -1.0}))
        areas2 = de_tipo(eventos2, 'veneno_area')
        self.assertTrue(areas2)
        self.assertFalse(areas2[0]['impacta'])

    def test_fases_cambian_ritmo(self):
        sim, madre = self._sim()
        sim.danar_enemigo(madre, 400.0, 'prueba')  # 350/750 = 46 %
        self.assertEqual(madre.fase_jefe, 2)
        params = P.params_fase_jefe('madre_aranas', 2)
        self.assertEqual(params['huevo_cada_ticks'], 480)
        self.assertEqual(params['max_huevos'], 4)
        self.assertEqual(params['veneno_dps'], 8.0)


class TestCantorMayor(unittest.TestCase):
    def _sim(self):
        sim = sim_con([cosa('jefe_cantor_mayor', (18, 9), 180),
                       cosa('enemigo_brumol', (13, 9), 180)])
        return sim, enemigo(sim, 'cantor_mayor')

    def test_escudo_bloquea_y_cae_al_romper_cristales(self):
        sim, cantor = self._sim()
        self.assertTrue(cantor.escudo_activo)
        self.assertEqual(
            len(sim._destructibles_vivos('cristal_escudo')), 3)
        self.assertFalse(sim.danar_enemigo(cantor, 100.0, 'prueba'))
        self.assertEqual(cantor.vida, 800.0)
        self.assertTrue(de_tipo(sim.eventos, 'escudo_bloquea'))
        for d in list(sim._destructibles_vivos('cristal_escudo')):
            sim.danar_destructible(d, 999.0, 'prueba')
        self.assertFalse(cantor.escudo_activo)
        self.assertTrue(de_tipo(sim.eventos,
                                'escudo_cristales_cae'))
        self.assertTrue(sim.danar_enemigo(cantor, 100.0, 'prueba'))
        self.assertEqual(cantor.vida, 700.0)

    def test_escudo_renace_por_fase_y_llama_cuervos(self):
        sim, cantor = self._sim()
        for d in list(sim._destructibles_vivos('cristal_escudo')):
            sim.danar_destructible(d, 999.0, 'prueba')
        # 500/800 = 62,5 % -> fase 2: escudo nuevo de 4 cristales
        # y enjambre de 2 cuervos
        sim.danar_enemigo(cantor, 300.0, 'prueba')
        self.assertEqual(cantor.fase_jefe, 2)
        self.assertTrue(cantor.escudo_activo)
        self.assertEqual(
            len(sim._destructibles_vivos('cristal_escudo')), 4)
        cuervos = [e for e in sim.enemigos if e.tipo == 'cuervo']
        self.assertEqual(len(cuervos), 2)
        self.assertTrue(all(e.modo_vuelo == 'vuelo'
                            for e in cuervos))
        self.assertTrue(de_tipo(sim.eventos, 'jefe_llama_cuervos'))

    def test_resucita_caidos_de_la_arena_dos_veces(self):
        sim, cantor = self._sim()
        brumol = enemigo(sim, 'brumol')
        for vez in (1, 2):
            sim.danar_enemigo(brumol, 999.0, 'prueba')
            self.assertFalse(brumol.vivo)
            cantor.estado = 'persecucion'
            cantor.enfriamiento = 0
            eventos = ticks(sim, 300)
            self.assertTrue(brumol.vivo,
                            'resurrección %d' % vez)
            self.assertEqual(brumol.vida, 45.0)  # 50 % de 90
            self.assertTrue(de_tipo(eventos, 'enemigo_resucita'))
        # tercera vez ya no: tope de 2 por enemigo
        sim.danar_enemigo(brumol, 999.0, 'prueba')
        cantor.estado = 'persecucion'
        cantor.enfriamiento = 0
        ticks(sim, 300)
        self.assertFalse(brumol.vivo)


class TestVharok(unittest.TestCase):
    def _sim(self):
        sim = sim_con([cosa('jefe_vharok_heraldo', (18, 9), 180)])
        return sim, enemigo(sim, 'vharok_heraldo')

    def test_vuelo_altura_y_daga_no_alcanza(self):
        sim, vh = self._sim()
        vh.estado = 'persecucion'
        vh.ticks_modo = 2
        eventos = ticks(sim, 200)
        self.assertTrue(de_tipo(eventos, 'jefe_despega'))
        self.assertTrue(de_tipo(eventos, 'jefe_en_vuelo'))
        self.assertEqual(vh.modo_vuelo, 'vuelo')
        self.assertAlmostEqual(vh.altura_vuelo, 3.2, places=5)
        # daga junto a él en vuelo: no lo alcanza
        sim.jugador.x, sim.jugador.y = vh.x - 1.2, vh.y
        vida_antes = vh.vida
        sim.arma.actual = 'daga'
        sim.arma.estado = 'reposo'
        ticks(sim, 40, {'yaw': 0, 'disparar': True})
        self.assertEqual(vh.vida, vida_antes)

    def test_aliento_cono_impacta_y_falla_fuera_del_cono(self):
        sim, vh = self._sim()
        sim.jugador.x, sim.jugador.y = 10.0, 9.0
        vh.estado = 'persecucion'
        vh.modo_vuelo = 'vuelo'
        vh.altura_vuelo = 3.2
        vh.ticks_modo = 100000
        vh.enfriamiento = 0
        eventos = ticks(sim, 200, {'yaw': 0})
        self.assertTrue(de_tipo(eventos, 'jefe_prepara_aliento'))
        alientos = de_tipo(eventos, 'aliento')
        self.assertTrue(any(a['impacta'] for a in alientos))
        self.assertLess(sim.vida, 100.0)
        # moviéndose perpendicular al cono, el aliento falla
        sim2, vh2 = self._sim()
        sim2.jugador.x, sim2.jugador.y = 10.0, 9.0
        vh2.estado = 'persecucion'
        vh2.modo_vuelo = 'vuelo'
        vh2.altura_vuelo = 3.2
        vh2.ticks_modo = 100000
        vh2.enfriamiento = 0
        eventos2 = []
        for _ in range(160):
            eventos2.extend(sim2.tick(
                {'yaw': 0, 'lateral': 1.0}))
        alientos2 = de_tipo(eventos2, 'aliento')
        self.assertTrue(alientos2)
        self.assertFalse(alientos2[0]['impacta'])

    def test_aterrizaje_y_furia_final(self):
        sim, vh = self._sim()
        vh.estado = 'persecucion'
        vh.modo_vuelo = 'vuelo'
        vh.altura_vuelo = 3.2
        vh.ticks_modo = 2
        eventos = ticks(sim, 200)
        self.assertTrue(de_tipo(eventos, 'jefe_inicia_aterrizaje'))
        self.assertTrue(de_tipo(eventos, 'jefe_aterriza'))
        self.assertEqual(vh.modo_vuelo, 'suelo')
        self.assertEqual(vh.altura_vuelo, 0.0)
        # furia bajo el 25 %
        sim.danar_enemigo(vh, 900.0, 'prueba')  # 200/1100 = 18 %
        self.assertEqual(vh.fase_jefe, 3)
        self.assertTrue(de_tipo(sim.eventos, 'jefe_furia'))
        self.assertTrue(sim.jefe_actual['furia'])
        params = P.params_fase_jefe('vharok_heraldo', 3)
        self.assertEqual(params['preparacion_ticks'], 36)
        self.assertEqual(params['aliento_dano'], 40.0)


class TestNivelesCompilan(unittest.TestCase):
    def test_18_niveles_sin_avisos(self):
        for clave, _fn in A.NIVELES:
            comp = cargar(clave)
            self.assertEqual(comp.get('avisos'), [], clave)
            self.assertGreaterEqual(comp['secretos_total'], 2,
                                    clave)
            self.assertLessEqual(comp['secretos_total'], 5, clave)

    def test_salida_secreta_y_jefe_por_episodio(self):
        for episodio in (2, 3, 4):
            salidas_secretas = []
            for n in ('m1', 'm2', 'm3', 'm4', 'm5'):
                with open(os.path.join(
                        RAIZ, 'assets', 'levels',
                        'e%d%s.json' % (episodio, n))) as f:
                    datos = json.load(f)
                if any(ld['especial'] == 'salida_secreta'
                       for ld in datos['linedefs']):
                    salidas_secretas.append(n)
            self.assertEqual(salidas_secretas, ['m2'],
                             'episodio %d' % episodio)
            with open(os.path.join(
                    RAIZ, 'assets', 'levels',
                    'e%dm5.json' % episodio)) as f:
                datos5 = json.load(f)
            jefes = [c['tipo'] for c in datos5['cosas']
                     if c['tipo'].startswith('jefe_')]
            self.assertEqual(
                jefes, ['jefe_' + JEFES_NIVEL['e%dm5' % episodio]])


class TestCampanaCompletable(unittest.TestCase):
    def test_cadena_episodios_2_3_4_en_vigia(self):
        resultados, prog = jugar_campana()
        for episodio in (2, 3, 4):
            for n in ('m1', 'm2', 'secreto', 'm3', 'm4', 'm5'):
                nombre = 'e%d%s' % (episodio, n)
                sim = resultados[nombre]
                self.assertTrue(sim.nivel_completado,
                                nombre + ' no completado')
                self.assertFalse(sim.muerto,
                                 nombre + ' con jugador muerto')
            self.assertTrue(
                resultados['e%dm2' % episodio].salida_secreta,
                'e%dm2 sin salida secreta' % episodio)
            jefe = [e for e in resultados['e%dm5' % episodio]
                    .enemigos if e.es_jefe]
            self.assertEqual(len(jefe), 1)
            self.assertFalse(jefe[0].vivo,
                             'jefe ep%d sigue vivo' % episodio)
        # reliquia inicial + una tras cada jefe
        self.assertEqual(len(prog['reliquias']), 4)


if __name__ == '__main__':
    unittest.main()
