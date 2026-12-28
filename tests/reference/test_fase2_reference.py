"""Suite Fase 2: armas, enemigos, alerta, navegación, daño, recogidas
y arena completable por jugador guionizado."""
import json
import math
import os
import unittest

import velo_reference as V
import velo_combate as C

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))


def compilar(datos):
    return V.compilar_nivel(V.cargar_nivel(datos))


def arena():
    with open(os.path.join(RAIZ, "assets", "levels", "arena_fase2.json"),
              encoding="utf-8") as f:
        return compilar(json.load(f))


def nivel_dos_salas(puerta=False, enemigo_en_b="enemigo_brumol",
                    angulo_enemigo=180):
    """Dos salas 8x6; A oeste (jugador), B este (enemigo dormido).
    Con puerta: sector puerta cerrado entre ambas. Sin puerta:
    abertura directa. Salida en la pared este de B."""
    if puerta:
        sectores = [
            (0, 0, 8, 6), (8, 2, 9.2, 4), (9.2, 0, 17.2, 6)]
        polis = [[(0, 0), (8, 0), (8, 2), (8, 4), (8, 6), (0, 6)],
                 [(8, 2), (9.2, 2), (9.2, 4), (8, 4)],
                 [(9.2, 0), (17.2, 0), (17.2, 6), (9.2, 6),
                  (9.2, 4), (9.2, 2)]]
        especiales = ["", "puerta", ""]
    else:
        sectores = [(0, 0, 8, 6), (8, 0, 16, 6)]
        polis = [[(0, 0), (8, 0), (8, 2), (8, 4), (8, 6), (0, 6)],
                 [(8, 0), (16, 0), (16, 6), (8, 6), (8, 4), (8, 2)]]
        especiales = ["", ""]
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
        sidedefs.append({"sector": si, "tex_superior": "muro_oscuro",
                         "tex_media": "muro_oscuro",
                         "tex_inferior": "muro_oscuro", "offset": [0, 0]})
        return len(sidedefs) - 1

    for (a, b), si in list(aristas.items()):
        if (a, b) in procesadas:
            continue
        procesadas.add((a, b))
        if (b, a) in aristas:
            procesadas.add((b, a))
            sj = aristas[(b, a)]
            linedefs.append({"v1": vid(a), "v2": vid(b),
                             "banderas": ["dos_lados"],
                             "especial": "puerta" if puerta else "",
                             "tag": 0, "lado_derecho": sd(sj),
                             "lado_izquierdo": sd(si)})
        else:
            especial = "salida" if a[0] == b[0] and a[0] > 15 else ""
            linedefs.append({"v1": vid(a), "v2": vid(b),
                             "banderas": ["solida"], "especial": especial,
                             "tag": 0, "lado_derecho": -1,
                             "lado_izquierdo": sd(si)})
    datos = {
        "formato": "velo-de-ceniza-nivel", "version": 1,
        "nombre": "dos salas", "episodio": 0, "nivel": 0,
        "secreto": False, "vertices": vertices, "linedefs": linedefs,
        "sidedefs": sidedefs,
        "sectores": [{"suelo": 0, "techo": 4, "tex_suelo": "suelo_losa",
                      "tex_techo": "techo_boveda", "luz": 170,
                      "especial": esp, "tag": 0} for esp in especiales],
        "cosas": [
            {"tipo": "inicio_jugador", "pos": [2, 3], "angulo": 0,
             "dificultades": []},
            {"tipo": enemigo_en_b, "pos": [13, 3],
             "angulo": angulo_enemigo, "dificultades": []}]}
    return compilar(datos)


def sim_dos_salas(**kw):
    return C.CombateSim(nivel_dos_salas(**kw))


def ticks(sim, n, entrada):
    eventos = []
    for _ in range(n):
        eventos.extend(sim.tick(dict(entrada)))
    return eventos


class TestArmas(unittest.TestCase):
    def test_catalogo_seis_armas_numeros_diseno(self):
        self.assertEqual(len(C.ARMAS), 6)
        self.assertEqual(C.ARMAS["daga"]["radio_alerta"], 0.0)
        self.assertEqual(C.ARMAS["escopeta"]["perdigones"], 7)
        self.assertEqual(C.ARMAS["escopeta"]["radio_alerta"], 14.0)
        self.assertEqual(C.ARMAS["ballesta"]["radio_alerta"], 8.0)
        self.assertEqual(C.ARMAS["canon"]["radio_alerta"], 40.0)
        self.assertEqual(C.ARMAS["canon"]["dano_max"], 120.0)
        self.assertEqual(C.ARMAS["escopeta"]["recarga_ticks"], 96)

    def test_cadencia_exacta_escopeta(self):
        sim = sim_dos_salas()
        sim.tick({"cambiar_a": "escopeta", "yaw": 0.0})
        ticks(sim, 30, {"yaw": 0.0})
        self.assertEqual(sim.arma.actual, "escopeta")
        disparos = []
        for t in range(300):
            for e in sim.tick({"yaw": 0.0, "disparar": True}):
                if e["tipo"] == "disparo":
                    disparos.append(e["tick"])
        # cadencia 67 ticks entre disparos (mantenido)
        diferencias = [b - a for a, b in zip(disparos, disparos[1:])]
        self.assertTrue(all(d == 67 for d in diferencias[:3]),
                        diferencias)

    def test_recarga_automatica_y_manual(self):
        sim = sim_dos_salas()
        sim.arma.actual = "escopeta"
        sim.arma.cargadores["escopeta"] = 1
        ticks(sim, 2, {"yaw": 0.0, "disparar": True})
        self.assertEqual(sim.arma.cargadores["escopeta"], 0)
        ticks(sim, 80, {"yaw": 0.0})          # fin de cadencia
        sim.tick({"yaw": 0.0, "disparar": True})   # sin carga: recarga
        self.assertEqual(sim.arma.estado, "recargando")
        ticks(sim, 100, {"yaw": 0.0})
        self.assertEqual(sim.arma.estado, "reposo")
        self.assertEqual(sim.arma.cargadores["escopeta"], 6)
        self.assertEqual(sim.municion["cartuchos"], 50 - 6)

    def test_cambio_arma_21_ticks(self):
        sim = sim_dos_salas()
        sim.tick({"cambiar_a": "escopeta", "yaw": 0.0})
        self.assertEqual(sim.arma.estado, "bajando")
        ticks(sim, 10, {"yaw": 0.0})
        self.assertEqual(sim.arma.actual, "escopeta")
        self.assertEqual(sim.arma.estado, "subiendo")
        ticks(sim, 11, {"yaw": 0.0})
        self.assertEqual(sim.arma.estado, "reposo")

    def test_daga_silenciosa_no_despierta(self):
        sim = sim_dos_salas(angulo_enemigo=0)  # de espaldas, a 11 m
        ticks(sim, 90, {"yaw": 0.0, "disparar": True})
        self.assertEqual(sim.enemigos[0].estado, "dormido")

    def test_escopeta_despierta_en_sala_vecina(self):
        sim = sim_dos_salas()
        sim.arma.actual = "escopeta"
        sim.tick({"yaw": math.pi, "disparar": True})  # dispara al oeste
        self.assertIn(sim.enemigos[0].estado, ("alerta", "persecucion"))

    def test_puerta_cerrada_sella_sonido(self):
        sim = sim_dos_salas(puerta=True)
        sim.arma.actual = "escopeta"
        sim.tick({"yaw": math.pi, "disparar": True})
        self.assertEqual(sim.enemigos[0].estado, "dormido")

    def test_ballesta_radio_corto_no_alcanza(self):
        sim = sim_dos_salas(angulo_enemigo=0)
        sim.armas["ballesta"] = True
        sim.municion["virotes"] = 24
        sim.arma.actual = "ballesta"
        sim.tick({"yaw": math.pi, "disparar": True})
        # enemigo a 11 m por sectores; radio 8 m: no despierta
        self.assertEqual(sim.enemigos[0].estado, "dormido")

    def test_hitscan_dano_en_rango_y_muerte(self):
        sim = sim_dos_salas(enemigo_en_b="enemigo_acolito")
        sim.armas["ballesta"] = True
        sim.municion["virotes"] = 24
        sim.arma.actual = "ballesta"
        vida0 = sim.enemigos[0].vida
        for _ in range(200):
            sim.tick({"yaw": 0.0, "pitch": -0.02, "disparar": True})
            if not sim.enemigos[0].vivo:
                break
        self.assertFalse(sim.enemigos[0].vivo)
        self.assertEqual(sim.eliminados, 1)
        self.assertTrue(sim.completado)

    def test_proyectil_cetro_area_y_pared_bloquea(self):
        # daño de área exacto
        self.assertEqual(C.dano_area(40.0, 0.0, 2.0), 40.0)
        self.assertEqual(C.dano_area(40.0, 2.0, 2.0), 0.0)
        self.assertAlmostEqual(C.dano_area(40.0, 1.0, 2.0), 30.0)
        sim = sim_dos_salas(puerta=True)
        sim.armas["cetro"] = True
        sim.municion["cristales"] = 6
        sim.arma.actual = "cetro"
        vida0 = sim.enemigos[0].vida
        ticks(sim, 120, {"yaw": 0.0, "pitch": 0.0,
                         "disparar": sim.tick_count == 0})
        # el proyectil explota contra la puerta cerrada: sin daño
        self.assertEqual(sim.enemigos[0].vida, vida0)

    def test_canon_dano_propio_cerca(self):
        sim = sim_dos_salas()
        sim.armas["canon"] = True
        sim.municion["nucleos"] = 4
        sim.arma.actual = "canon"
        sim.tick({"yaw": math.pi, "pitch": -0.3, "disparar": True})
        ticks(sim, 60, {"yaw": math.pi})
        self.assertLess(sim.vida, 100.0)

    def test_incensario_aceite_y_dano_continuo(self):
        sim = sim_dos_salas(enemigo_en_b="enemigo_brumol")
        sim.armas["incensario"] = True
        sim.municion["aceite"] = 50
        sim.arma.actual = "incensario"
        e = sim.enemigos[0]
        e.x, e.y = 5.5, 3.0     # a 3,5 m, dentro del chorro
        e.sector = sim.mundo.sector_en((e.x, e.y))
        vida0 = e.vida
        ticks(sim, 60, {"yaw": 0.0, "disparar": True})
        self.assertAlmostEqual(vida0 - e.vida, 25.0, delta=1.0)
        self.assertAlmostEqual(sim.municion["aceite"], 45.0, delta=0.2)


class TestEnemigos(unittest.TestCase):
    def test_despierta_por_vista_cono(self):
        sim = sim_dos_salas(angulo_enemigo=180)  # mirando al jugador
        ticks(sim, 5, {"yaw": 0.0})
        self.assertIn(sim.enemigos[0].estado, ("alerta", "persecucion"))

    def test_no_ve_de_espaldas(self):
        sim = sim_dos_salas(angulo_enemigo=0)    # mirando al este
        ticks(sim, 120, {"yaw": 0.0})
        self.assertEqual(sim.enemigos[0].estado, "dormido")

    def test_persecucion_con_ruta_y_ataque(self):
        sim = sim_dos_salas()
        sim.hacer_ruido(sim.pos_jugador(), 25.0)
        vida0 = sim.vida
        for _ in range(60 * 20):
            sim.tick({"yaw": 0.0})
            if sim.vida < vida0:
                break
        self.assertLess(sim.vida, vida0)   # llegó y mordió/embistió
        e = sim.enemigos[0]
        self.assertLess(math.hypot(e.x - 2, e.y - 3), 3.0)

    def test_acolito_dispara_solo_con_vista(self):
        sim = sim_dos_salas(puerta=True,
                            enemigo_en_b="enemigo_acolito")
        e = sim.enemigos[0]
        sim._despertar(e, "prueba")
        eventos = ticks(sim, 300, {"yaw": 0.0})
        self.assertFalse(any(ev["tipo"] == "enemigo_dispara"
                             for ev in eventos))
        self.assertEqual(sim.vida, 100.0)

    def test_acolito_proyectil_dana(self):
        sim = sim_dos_salas(enemigo_en_b="enemigo_acolito")
        sim.hacer_ruido(sim.pos_jugador(), 25.0)
        for _ in range(60 * 15):
            sim.tick({"yaw": 0.0})
            if sim.vida < 100.0:
                break
        self.assertLess(sim.vida, 100.0)

    def test_centinela_golpe_area_telegrafiado(self):
        sim = sim_dos_salas(enemigo_en_b="enemigo_centinela")
        e = sim.enemigos[0]
        e.x, e.y = 4.2, 3.0
        e.sector = sim.mundo.sector_en((e.x, e.y))
        sim._despertar(e, "prueba")
        eventos = []
        for _ in range(300):
            eventos.extend(sim.tick({"yaw": 0.0}))
            if sim.vida < 100.0:
                break
        self.assertTrue(any(ev["tipo"] == "enemigo_prepara_ataque"
                            for ev in eventos))
        self.assertAlmostEqual(sim.vida, 79.0, delta=0.01)

    def test_separacion_sin_solape(self):
        sim = C.CombateSim(arena())
        sim.hacer_ruido((5, 19), 60.0)
        for _ in range(600):
            sim.tick({"yaw": math.pi / 2})
        vivos = sim.enemigos_vivos()
        for i, a in enumerate(vivos):
            for b in vivos[i + 1:]:
                d = math.hypot(a.x - b.x, a.y - b.y)
                self.assertGreater(
                    d, (a.defn["radio"] + b.defn["radio"]) * 0.7,
                    "%s/%s solapados" % (a.tipo, b.tipo))

    def test_ruta_evita_pilares(self):
        comp = arena()
        ruta = C.buscar_ruta(comp["navegacion"], (5, 13), (5, 25))
        self.assertTrue(ruta)
        for x, y in ruta:
            for px, py in [(-1.5, 16.5), (11.5, 16.5), (-1.5, 21.5),
                           (11.5, 21.5)]:
                self.assertFalse(abs(x - px) < 0.5 and abs(y - py) < 0.5,
                                 "ruta por pilar %s" % ((x, y),))


class TestDanoYRecogidas(unittest.TestCase):
    def test_armadura_cuero_y_placas_exactas(self):
        vida, arm = C.aplicar_dano_jugador(100, 50, "cuero", 30)
        self.assertAlmostEqual(arm, 40.0)
        self.assertAlmostEqual(vida, 80.0)
        vida, arm = C.aplicar_dano_jugador(100, 50, "placas", 30)
        self.assertAlmostEqual(arm, 35.0)
        self.assertAlmostEqual(vida, 85.0)
        vida, arm = C.aplicar_dano_jugador(100, 5, "placas", 30)
        self.assertAlmostEqual(arm, 0.0)
        self.assertAlmostEqual(vida, 75.0)

    def test_muerte_jugador(self):
        sim = sim_dos_salas()
        sim.danar_jugador(150.0, "prueba")
        self.assertTrue(sim.muerto)
        self.assertEqual(sim.vida, 0.0)

    def test_recogidas_arena(self):
        sim = C.CombateSim(arena())
        # camina sobre la ballesta (2,4) desde (5,2)
        for _ in range(240):
            j = sim.jugador
            yaw = math.atan2(4 - j.y, 2 - j.x)
            sim.tick({"adelante": 1.0, "yaw": yaw})
            if sim.armas["ballesta"]:
                break
        self.assertTrue(sim.armas["ballesta"])
        self.assertGreater(sim.municion["virotes"], 0)

    def test_vida_no_se_recoge_con_vida_llena(self):
        sim = C.CombateSim(arena())
        r = [x for x in sim.recogidas if x.tipo == "vida"][0]
        sim.jugador.x, sim.jugador.y = r.x, r.y
        sim.tick({"yaw": 0.0})
        self.assertFalse(r.recogida)
        sim.vida = 50.0
        sim.tick({"yaw": 0.0})
        self.assertTrue(r.recogida)
        self.assertEqual(sim.vida, 75.0)

    def test_botin_al_morir_centinela(self):
        sim = sim_dos_salas(enemigo_en_b="enemigo_centinela")
        sim.danar_enemigo(sim.enemigos[0], 999.0, "prueba")
        self.assertTrue(any(r.tipo == "armadura_placas"
                            for r in sim.recogidas))


class TestArenaCompletable(unittest.TestCase):
    def test_arena_compila_sin_avisos(self):
        comp = arena()
        self.assertEqual(comp["avisos"], [])
        sim = C.CombateSim(comp)
        self.assertEqual(len(sim.enemigos), 7)  # Vigía: 55 %
        tipos = {e.tipo for e in sim.enemigos}
        self.assertEqual(tipos, {"acolito", "brumol", "sombraulla",
                                 "centinela"})

    def test_dormidos_tras_puerta_en_arena(self):
        sim = C.CombateSim(arena())
        # disparo de escopeta en la entrada: la sala vecina, tras la
        # puerta cerrada, sigue dormida
        sim.arma.actual = "escopeta"
        sim.tick({"yaw": math.pi / 2, "disparar": True})
        vecina = [e for e in sim.enemigos if e.x > 17]
        self.assertTrue(all(e.estado == "dormido" for e in vecina))

    def test_jugador_guionizado_completa_arena(self):
        comp = arena()
        sim = C.CombateSim(comp)

        def ir_a(pos, destino):
            ruta = C.buscar_ruta(comp["navegacion"], pos, destino)
            if not ruta:
                return {}
            wp = ruta[0]
            return {"yaw": math.atan2(wp[1] - pos[1], wp[0] - pos[0]),
                    "adelante": 1.0, "usar": True}

        fase = 0
        for t in range(60 * 300):
            j = sim.jugador
            pos = (j.x, j.y)
            if fase == 0:
                entrada = ir_a(pos, (2, 4))
                if sim.armas["ballesta"]:
                    fase = 1
            elif fase == 1:
                entrada = ir_a(pos, (5, 10.5))
                if math.hypot(pos[0] - 5, pos[1] - 10.5) < 0.8:
                    fase = 2
            else:
                vivos = sim.enemigos_vivos()
                if not vivos:
                    break

                def dist(e):
                    return math.hypot(e.x - j.x, e.y - j.y)
                visibles = [e for e in vivos if C.hay_linea_vista(
                    sim.mundo, pos, sim.ojo_jugador(), (e.x, e.y),
                    e.z + e.defn["altura"] * 0.6)]
                e = min(visibles or vivos, key=dist)
                d = dist(e)
                entrada = {
                    "yaw": math.atan2(e.y - j.y, e.x - j.x),
                    "pitch": math.atan2(
                        (e.z + e.defn["altura"] * 0.6)
                        - sim.ojo_jugador(), max(0.5, d))}
                if sim.armas["canon"] and e.tipo == "centinela" and \
                        sim.municion["nucleos"] > 0 and d > 8:
                    deseada = "canon"
                elif d < 6 and (sim.municion["cartuchos"] > 0 or
                                sim.arma.cargadores["escopeta"] > 0):
                    deseada = "escopeta"
                elif sim.armas["ballesta"] and (
                        sim.municion["virotes"] > 0 or
                        sim.arma.cargadores["ballesta"] > 0):
                    deseada = "ballesta"
                elif sim.municion["cartuchos"] > 0 or \
                        sim.arma.cargadores["escopeta"] > 0:
                    deseada = "escopeta"
                else:
                    deseada = "daga"
                if sim.arma.actual != deseada and not sim.arma.pendiente:
                    entrada["cambiar_a"] = deseada
                if e in visibles:
                    entrada["disparar"] = True
                    if d < 5:
                        entrada["adelante"] = -1.0
                    elif d > 11:
                        entrada["adelante"] = 0.8
                    entrada["lateral"] = 0.8 if (t // 40) % 2 == 0 else -0.8
                else:
                    entrada.update(ir_a(pos, (e.x, e.y)))
            sim.tick(entrada)
            if sim.completado or sim.muerto:
                break
        self.assertTrue(sim.completado,
                        "bot no completó: %s" % sim.estado_resumen())
        self.assertFalse(sim.muerto)
        self.assertEqual(sim.eliminados, 7)

    def test_determinismo_combate(self):
        def correr():
            sim = C.CombateSim(arena(), semilla=777)
            sim.arma.actual = "escopeta"
            for t in range(900):
                sim.tick({"adelante": 1.0 if t < 300 else 0.0,
                          "yaw": math.pi / 2, "pitch": 0.0,
                          "disparar": t % 70 == 0,
                          "lateral": 0.5 if (t // 60) % 2 else -0.5})
            return sim.estado_resumen()
        self.assertEqual(correr(), correr())


if __name__ == "__main__":
    unittest.main()
