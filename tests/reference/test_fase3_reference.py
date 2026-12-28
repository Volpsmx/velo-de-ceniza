"""Suite Fase 3: especiales de nivel uno a uno, automapa, E1M1
completable por jugador guionizado y rechazos del compilador."""
import copy
import json
import math
import os
import sys
import unittest

import velo_reference as V
import velo_combate as C

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(RAIZ, "tools"))


def e1m1():
    with open(os.path.join(RAIZ, "assets", "levels", "e1m1.json"),
              encoding="utf-8") as f:
        return V.compilar_nivel(V.cargar_nivel(json.load(f)))


def sim_e1m1():
    return C.CombateSim(e1m1())


def poner_jugador(sim, pos, angulo=90):
    sim.jugador.x, sim.jugador.y = pos
    sim.jugador.sector = sim.mundo.sector_en(pos)
    sim.jugador.z = sim.mundo.suelo_en(sim.jugador.sector)
    sim.jugador.vx = sim.jugador.vy = sim.jugador.vz = 0.0
    sim.jugador.en_suelo = True
    sim.mundo.visitados.add(sim.jugador.sector)
    return math.radians(angulo)


def ticks(sim, n, entrada=None):
    eventos = []
    for _ in range(n):
        eventos.extend(sim.tick(dict(entrada or {})))
    return eventos


def sector_por_tag(sim, tag):
    return next(i for i, s in enumerate(sim.mundo.nivel["sectores"])
                if s["tag"] == tag)


class TestEspecialesE1M1(unittest.TestCase):
    def test_e1m1_compila_sin_avisos_y_contenido(self):
        comp = e1m1()
        self.assertEqual(comp["avisos"], [])
        self.assertEqual(comp["secretos_total"], 2)
        sim = C.CombateSim(comp)
        self.assertEqual(len(sim.enemigos), 11)  # Vigía: 55 %
        especiales = {ld["especial"] for ld in comp["nivel"]["linedefs"]}
        self.assertTrue({"puerta", "puerta_sigilo", "puerta_cierre",
                         "ascensor", "plataforma", "techo_trampa",
                         "teletransporte", "interruptor",
                         "pared_secreta", "salida",
                         "salida_secreta"} <= especiales)

    def test_puerta_sigilo_sin_sigilo_avisa_y_no_abre(self):
        sim = sim_e1m1()
        poner_jugador(sim, (5, 25))
        eventos = ticks(sim, 1, {"usar": True, "yaw": math.pi / 2})
        falta = [e for e in eventos if e["tipo"] == "sigilo_falta"]
        self.assertEqual(len(falta), 1)
        self.assertEqual(falta[0]["sigilo"], "brasa")
        puerta = next(p for p in sim.mundo.puertas.values()
                      if p.sector == sim.mundo.sector_en((5, 26.6)))
        self.assertEqual(puerta.estado, "cerrada")

    def test_puerta_sigilo_con_sigilo_abre(self):
        sim = sim_e1m1()
        sim.sigilos.append("brasa")
        poner_jugador(sim, (5, 25))
        ticks(sim, 1, {"usar": True, "yaw": math.pi / 2})
        ticks(sim, 200, {"yaw": math.pi / 2})
        puerta = next(p for p in sim.mundo.puertas.values()
                      if p.sector == sim.mundo.sector_en((5, 26.6)))
        self.assertEqual(puerta.estado, "abierta")

    def test_puerta_cierre_cierra_tras_cruzar(self):
        sim = sim_e1m1()
        poner_jugador(sim, (5, 11))
        ticks(sim, 1, {"usar": True, "yaw": math.pi / 2})
        for _ in range(600):
            sim.tick({"adelante": 1.0, "yaw": math.pi / 2})
            if sim.jugador.y > 15:
                break
        self.assertGreater(sim.jugador.y, 14)
        puerta = next(p for p in sim.mundo.puertas.values()
                      if p.sector == sim.mundo.sector_en((5, 12.6)))
        # sin esperar los 4 s de una puerta normal: ya va cerrando
        ticks(sim, 90, {"yaw": math.pi / 2})
        self.assertIn(puerta.estado, ("cerrando", "cerrada"))

    def test_ascensor_sube_con_el_jugador(self):
        sim = sim_e1m1()
        poner_jugador(sim, (5, 32.8))
        ticks(sim, 1, {"usar": True, "yaw": math.pi / 2})
        ticks(sim, 60 * 5, {"yaw": math.pi / 2})
        self.assertAlmostEqual(sim.jugador.z, 3.0, delta=0.05)
        ascensor = sim.mundo.moviles[sector_por_tag(sim, 3)]
        self.assertEqual(ascensor.estado, "reposo")
        self.assertAlmostEqual(ascensor.suelo, 3.0)

    def test_plataforma_ciclo_con_pausa(self):
        sim = sim_e1m1()
        plataforma = sim.mundo.moviles[sector_por_tag(sim, 5)]
        suelos = []
        for _ in range(60 * 8):
            sim.tick({})
            suelos.append(plataforma.suelo)
        self.assertAlmostEqual(max(suelos), 2.6, delta=0.01)
        self.assertAlmostEqual(min(suelos), 1.9, delta=0.01)
        self.assertGreater(suelos.count(2.6), 30)  # pausa arriba

    def test_techo_trampa_baja_aplasta_y_sube(self):
        sim = sim_e1m1()
        sim.vida = 1000.0  # aislar la trampa del combate
        poner_jugador(sim, (25, 18.5))
        for _ in range(300):
            sim.tick({"adelante": 1.0, "yaw": math.pi / 2})
            if sim.jugador.y > 23:
                break
        camara = sim.mundo.moviles[sector_por_tag(sim, 7)]
        self.assertIn(camara.estado, ("moviendo", "pausa"))
        vida_antes = sim.vida
        ticks(sim, 60 * 4, {"yaw": math.pi / 2})
        self.assertLess(sim.vida, vida_antes)  # aplastamiento
        ticks(sim, 60 * 8, {"yaw": math.pi / 2})
        self.assertAlmostEqual(camara.techo, 5.5, delta=0.05)
        self.assertEqual(camara.estado, "reposo")

    def test_dano_de_sector_por_segundo(self):
        sim = sim_e1m1()
        poner_jugador(sim, (-5, 35))  # foso de ceniza, dano_10
        ticks(sim, 60, {})
        self.assertAlmostEqual(sim.vida, 90.0, delta=1.5)

    def test_secreto_cuenta_una_vez(self):
        sim = sim_e1m1()
        poner_jugador(sim, (-14, 19))
        eventos = ticks(sim, 30, {})
        encontrados = [e for e in eventos
                       if e["tipo"] == "secreto_encontrado"]
        self.assertEqual(len(encontrados), 1)
        self.assertEqual(encontrados[0]["total"], 2)
        eventos = ticks(sim, 30, {})
        self.assertEqual([e for e in eventos
                          if e["tipo"] == "secreto_encontrado"], [])

    def test_teletransporte_a_la_entrada(self):
        sim = sim_e1m1()
        poner_jugador(sim, (9, 37), angulo=0)
        for _ in range(300):
            sim.tick({"adelante": 1.0, "yaw": 0.0})
            if sim.jugador.x < 8 and sim.jugador.y < 10:
                break
        self.assertAlmostEqual(sim.jugador.x, 5.0, delta=1.5)
        self.assertLess(sim.jugador.y, 10)

    def test_interruptor_abre_puerta_remota(self):
        sim = sim_e1m1()
        poner_jugador(sim, (1.5, 39))
        eventos = ticks(sim, 1, {"usar": True, "yaw": math.pi / 2})
        self.assertTrue(any(e["tipo"] == "interruptor"
                            and e["activados"] == 1 for e in eventos))
        ticks(sim, 60 * 4, {})
        puerta = next(p for p in sim.mundo.puertas.values()
                      if sim.mundo.nivel["sectores"][p.sector]["tag"] == 4)
        self.assertEqual(puerta.estado, "abierta")

    def test_pared_secreta_bloquea_y_se_abre(self):
        sim = sim_e1m1()
        sim.vida = 1000.0  # aislar la pared del combate
        poner_jugador(sim, (-6.5, 18), angulo=180)
        for _ in range(240):
            sim.tick({"adelante": 1.0, "yaw": math.pi})
        self.assertGreater(sim.jugador.x, -8.5)  # no cruzó
        poner_jugador(sim, (-6.8, 18), angulo=180)
        eventos = ticks(sim, 1, {"usar": True, "yaw": math.pi})
        self.assertTrue(any(e["tipo"] == "pared_secreta_abre"
                            for e in eventos))
        ticks(sim, 180, {"yaw": math.pi})
        for _ in range(300):
            sim.tick({"adelante": 1.0, "yaw": math.pi})
            if sim.jugador.x < -11:
                break
        self.assertLess(sim.jugador.x, -11)

    def test_luz_dinamica_determinista(self):
        sim_a, sim_b = sim_e1m1(), sim_e1m1()
        pasillo = sim_a.mundo.sector_en((5, 10))
        camara = sim_a.mundo.sector_en((25, 23))
        valores_pasillo, valores_camara = set(), set()
        for _ in range(60 * 5):
            sim_a.tick({})
            sim_b.tick({})
            self.assertEqual(sim_a.mundo.luz_en(pasillo),
                             sim_b.mundo.luz_en(pasillo))
            valores_pasillo.add(round(sim_a.mundo.luz_en(pasillo), 3))
            valores_camara.add(round(sim_a.mundo.luz_en(camara), 3))
        self.assertGreater(len(valores_pasillo), 1)   # parpadea
        self.assertGreater(len(valores_camara), 10)   # pulsa suave

    def test_salida_y_estadisticas(self):
        sim = sim_e1m1()
        poner_jugador(sim, (5, 46.8))
        eventos = ticks(sim, 1, {"usar": True, "yaw": math.pi / 2})
        self.assertTrue(sim.nivel_completado)
        self.assertFalse(sim.salida_secreta)
        fin = [e for e in eventos if e["tipo"] == "nivel_completado"]
        self.assertEqual(len(fin), 1)
        est = fin[0]["estadisticas"]
        self.assertEqual(est["enemigos_total"], 11)
        self.assertEqual(est["secretos_total"], 2)
        self.assertIn("precision_pct", est)
        # tras completar, la simulación se congela
        tick_antes = sim.tick_count
        sim.tick({"adelante": 1.0})
        self.assertEqual(sim.tick_count, tick_antes)

    def test_salida_secreta(self):
        sim = sim_e1m1()
        poner_jugador(sim, (-14.8, 37), angulo=180)
        ticks(sim, 1, {"usar": True, "yaw": math.pi})
        self.assertTrue(sim.nivel_completado)
        self.assertTrue(sim.salida_secreta)


class TestAutomapa(unittest.TestCase):
    def test_solo_visitado_y_secreta_oculta(self):
        sim = sim_e1m1()
        lineas = sim.mundo.lineas_automapa()
        tipos = {l["tipo"] for l in lineas}
        self.assertNotIn("salida", tipos)
        self.assertNotIn("salida_secreta", tipos)
        self.assertNotIn("sigilo_brasa", tipos)
        # visitar la nave: aparece la puerta de sigilo en su color y
        # la pared secreta sigue dibujada como pared normal
        poner_jugador(sim, (5, 20))
        lineas = sim.mundo.lineas_automapa()
        tipos = {l["tipo"] for l in lineas}
        self.assertIn("sigilo_brasa", tipos)
        secreta = [l for l in lineas
                   if sim.mundo.nivel["linedefs"][l["linedef"]]
                   ["especial"] == "pared_secreta"]
        self.assertEqual(secreta[0]["tipo"], "pared")
        # al abrirla, ya se dibuja como puerta
        poner_jugador(sim, (-6.8, 18), angulo=180)
        ticks(sim, 1, {"usar": True, "yaw": math.pi})
        lineas = sim.mundo.lineas_automapa()
        secreta = [l for l in lineas
                   if sim.mundo.nivel["linedefs"][l["linedef"]]
                   ["especial"] == "pared_secreta"]
        self.assertEqual(secreta[0]["tipo"], "puerta")


class TestRechazosCompilador(unittest.TestCase):
    def datos_e1m1(self):
        with open(os.path.join(RAIZ, "assets", "levels", "e1m1.json"),
                  encoding="utf-8") as f:
            return json.load(f)

    def assert_rechaza(self, datos, codigo):
        with self.assertRaises(V.ErrorNivel) as ctx:
            V.compilar_nivel(V.cargar_nivel(datos))
        self.assertEqual(ctx.exception.codigo, codigo)

    def test_especial_sin_destino(self):
        datos = self.datos_e1m1()
        for ld in datos["linedefs"]:
            if ld["especial"] == "interruptor":
                ld["tag"] = 99
        self.assert_rechaza(datos, "especial_sin_destino")

    def test_sigilo_invalido(self):
        datos = self.datos_e1m1()
        for ld in datos["linedefs"]:
            if ld["especial"] == "puerta_sigilo":
                ld["tag"] = 7
        self.assert_rechaza(datos, "sigilo_invalido")

    def test_puerta_sin_sector(self):
        datos = self.datos_e1m1()
        for ld in datos["linedefs"]:
            if ld["especial"] == "salida":
                ld["especial"] = "puerta"
        self.assert_rechaza(datos, "puerta_sin_sector")

    def test_movil_sin_rango(self):
        datos = self.datos_e1m1()
        for s in datos["sectores"]:
            if s.get("tag") == 3:
                s["suelo_max"] = s["suelo"]
        self.assert_rechaza(datos, "movil_sin_rango")

    def test_rango_suelo_invalido(self):
        datos = self.datos_e1m1()
        datos["sectores"][0]["suelo_min"] = 5.0
        self.assert_rechaza(datos, "sector_rango_suelo_invalido")


class TestBotE1M1(unittest.TestCase):
    def test_jugador_guionizado_completa_e1m1(self):
        comp = e1m1()
        sim = C.CombateSim(comp)
        nav = comp["navegacion"]

        def ir_a(pos, destino):
            ruta = C.buscar_ruta(nav, pos, destino)
            wp = ruta[0] if ruta else destino
            return {"yaw": math.atan2(wp[1] - pos[1], wp[0] - pos[0]),
                    "adelante": 1.0}

        def cerca(pos, destino, radio=0.9):
            return math.hypot(pos[0] - destino[0],
                              pos[1] - destino[1]) < radio

        # subobjetivos: (tipo, datos) tipo ir|usar|esperar_puerta|
        # esperar_ascensor|combatir
        objetivos = [
            ("ir", (5, 10)), ("usar", (5, 11.2)),
            ("ir", (5, 16)), ("ir", (0, 15)), ("ir", (10, 15)),
            ("usar", (17, 18)), ("ir", (21, 18)), ("ir", (26, 14.5)),
            ("ir_sin_combate", (26.5, 24)),
            ("ir_sin_combate", (25, 17.5)),
            ("ir", (5, 20)), ("usar", (-6.8, 18)),
            ("esperar", 150), ("ir", (-14, 19)), ("ir", (-16, 22)),
            ("ir", (-16, 16)), ("ir", (-5, 18)),
            ("usar", (5, 25)), ("ir", (5, 28.5)),
            ("ir", (5, 33.0)), ("usar", None),
            ("esperar_ascensor", None), ("ir", (5, 37)),
            ("usar", (1.5, 39)), ("esperar", 200),
            ("ir", (5, 43)), ("usar", (5, 47.2)),
        ]
        indice = 0
        espera = 0
        pos_atasco = None
        ticks_atasco = 0
        for t in range(60 * 900):
            if sim.nivel_completado or sim.muerto:
                break
            j = sim.jugador
            pos = (j.x, j.y)
            if indice >= len(objetivos):
                break
            tipo, datos = objetivos[indice]
            visibles = [e for e in sim.enemigos_vivos()
                        if C.hay_linea_vista(
                            sim.mundo, pos, sim.ojo_jugador(),
                            (e.x, e.y), e.z + e.defn["altura"] * 0.6)
                        and math.hypot(e.x - j.x, e.y - j.y) < 28]
            if visibles and tipo not in ("ir_sin_combate", "esperar",
                                         "esperar_ascensor"):
                e = min(visibles,
                        key=lambda e: math.hypot(e.x - j.x, e.y - j.y))
                d = math.hypot(e.x - j.x, e.y - j.y)
                entrada = {
                    "yaw": math.atan2(e.y - j.y, e.x - j.x),
                    "pitch": math.atan2(
                        (e.z + e.defn["altura"] * 0.6)
                        - sim.ojo_jugador(), max(0.5, d)),
                    "disparar": True,
                    "lateral": 0.8 if (t // 40) % 2 == 0 else -0.8}
                if e.tipo == "centinela" and sim.armas["cetro"] and \
                        sim.municion["cristales"] > 0 and d > 6:
                    deseada = "cetro"
                elif d < 7 and (sim.municion["cartuchos"] > 0 or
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
                if d < 4.5:
                    entrada["adelante"] = -1.0
                elif d > 11:
                    entrada["adelante"] = 0.8
                sim.tick(entrada)
                continue
            if tipo in ("ir", "ir_sin_combate"):
                if cerca(pos, datos):
                    indice += 1
                    pos_atasco = None
                    continue
                # antiatasco: si una puerta se cerró delante, re-usar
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
                    sim.tick({"usar": True, "yaw": j.yaw})
                    continue
                sim.tick(ir_a(pos, datos))
            elif tipo == "usar":
                if datos is not None and not cerca(pos, datos, 0.7):
                    sim.tick(ir_a(pos, datos))
                else:
                    sim.tick({"usar": True, "yaw": j.yaw})
                    indice += 1
            elif tipo == "esperar":
                espera += 1
                sim.tick({"yaw": j.yaw})
                if espera >= datos:
                    espera = 0
                    indice += 1
            elif tipo == "esperar_ascensor":
                espera += 1
                if espera > 120 and j.z < 0.1:
                    espera = 0
                    sim.tick({"usar": True, "yaw": j.yaw})
                else:
                    sim.tick({"yaw": j.yaw})
                if j.z >= 2.9:
                    espera = 0
                    indice += 1
        est = sim.estadisticas()
        self.assertTrue(sim.nivel_completado,
                        "bot no completó E1M1: %s pos=(%.1f,%.1f) "
                        "objetivo=%d" % (est, sim.jugador.x,
                                         sim.jugador.y, indice))
        self.assertFalse(sim.muerto)
        self.assertFalse(sim.salida_secreta)
        self.assertGreaterEqual(len(sim.secretos_encontrados), 1)
        self.assertIn("brasa", sim.sigilos)
        print("E1M1 bot:", {k: (round(v, 1) if isinstance(v, float)
                                else v)
                            for k, v in est.items()
                            if k != "municion"},
              "municion:", est["municion"])


if __name__ == "__main__":
    unittest.main()
