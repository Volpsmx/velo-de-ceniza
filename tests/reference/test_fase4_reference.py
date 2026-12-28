"""Suite Fase 4 (solo núcleo lógico): bestiario completo, Portero
de la Vigilia, dificultades, cartas/reliquias con efectos exactos,
elección 1 de 3, persistencia entre niveles y determinismo.
Los niveles JSON de campaña los prueba el agente de niveles."""
import math
import unittest

import velo_reference as V
import velo_combate as C
import velo_progresion as P

# El compilador de niveles (fuera de este núcleo) debe registrar los
# tipos de cosa nuevos en TIPOS_COSA; si aún no lo hizo, la suite los
# añade localmente para probar la lógica de combate.
for _tipo in ("enemigo_arana", "enemigo_cantor", "enemigo_cuervo",
              "enemigo_verdugo", "jefe_portero"):
    if _tipo not in V.TIPOS_COSA:
        V.TIPOS_COSA = V.TIPOS_COSA + (_tipo,)


def _nivel(cosas, ancho=24, alto=16, secreto=False):
    """Sala única con salida al este; con secreto, cámara secreta
    al este (centro 18,6) tras abertura."""
    if secreto:
        polis = [[(0, 0), (16, 0), (16, 5), (16, 7), (16, 12), (0, 12)],
                 [(16, 5), (20, 5), (20, 7), (16, 7)]]
        especiales = ["", "secreto"]
        x_salida = 16
    else:
        polis = [[(0, 0), (ancho, 0), (ancho, alto), (0, alto)]]
        especiales = [""]
        x_salida = ancho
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
                             "banderas": ["dos_lados"], "especial": "",
                             "tag": 0, "lado_derecho": sd(sj),
                             "lado_izquierdo": sd(si)})
        else:
            especial = "salida" if a[0] == b[0] and a[0] == x_salida \
                else ""
            linedefs.append({"v1": vid(a), "v2": vid(b),
                             "banderas": ["solida"], "especial": especial,
                             "tag": 0, "lado_derecho": -1,
                             "lado_izquierdo": sd(si)})
    datos = {
        "formato": "velo-de-ceniza-nivel", "version": 1,
        "nombre": "sala fase4", "episodio": 1, "nivel": 5,
        "secreto": False, "vertices": vertices, "linedefs": linedefs,
        "sidedefs": sidedefs,
        "sectores": [{"suelo": 0, "techo": 4, "tex_suelo": "suelo_losa",
                      "tex_techo": "techo_boveda", "luz": 170,
                      "especial": esp, "tag": 0} for esp in especiales],
        "cosas": cosas}
    return V.compilar_nivel(V.cargar_nivel(datos))


def cosa(tipo, pos, angulo=0, dificultades=None):
    return {"tipo": tipo, "pos": list(pos), "angulo": angulo,
            "dificultades": dificultades or []}


def sim_con(cosas, pos_jugador=(2, 8), **kw):
    nivel_kw = {k: kw.pop(k) for k in ("ancho", "alto", "secreto")
                if k in kw}
    comp = _nivel([cosa("inicio_jugador", pos_jugador)] + cosas,
                  **nivel_kw)
    return C.CombateSim(comp, **kw)


def ticks(sim, n, entrada=None):
    eventos = []
    for _ in range(n):
        eventos.extend(sim.tick(dict(entrada or {})))
    return eventos


def de_tipo(eventos, tipo):
    return [e for e in eventos if e["tipo"] == tipo]


def enemigo(sim, tipo):
    return next(e for e in sim.enemigos if e.tipo == tipo)


class TestCatalogos(unittest.TestCase):
    def test_bestiario_ocho_numeros_diseno(self):
        self.assertEqual(len(C.ENEMIGOS), 8)
        esperado = {"arana": (60.0, 3.8), "cantor": (80.0, 3.0),
                    "cuervo": (35.0, 6.5), "verdugo": (160.0, 3.6)}
        for tipo, (vida, vel) in esperado.items():
            self.assertEqual(C.ENEMIGOS[tipo]["vida"], vida, tipo)
            self.assertEqual(C.ENEMIGOS[tipo]["velocidad"], vel, tipo)
        self.assertEqual(C.ENEMIGOS["arana"]["veneno_dps"], 6.0)
        self.assertEqual(C.ENEMIGOS["arana"]["veneno_ticks"], 150)  # Fase 6: 240->150
        self.assertEqual(C.ENEMIGOS["cuervo"]["dano"], 12.0)
        self.assertEqual(C.ENEMIGOS["verdugo"]["dano"], 30.0)
        self.assertEqual(C.ENEMIGOS["verdugo"]["armadura_pct"], 0.3)

    def test_jefes_cuatro_todos_jugables_fase5(self):
        self.assertEqual(set(P.JEFES), {"portero", "madre_aranas",
                                        "cantor_mayor",
                                        "vharok_heraldo"})
        # Fase 5: los 4 jefes son jugables con 3 fases cada uno.
        for jefe in P.JEFES:
            self.assertTrue(P.JEFES[jefe]["jugable"], jefe)
            self.assertEqual(len(P.JEFES[jefe]["fases"]), 3, jefe)
        fases = P.JEFES["portero"]["fases"]
        self.assertEqual([f["llamada_acolitos"] for f in fases],
                         [0, 2, 3])

    def test_cartas_y_reliquias_ids_exactos(self):
        self.assertEqual(set(P.CARTAS), {
            "escopeta_consagrada", "pasos_silenciosos", "piel_piedra",
            "ojo_vigia", "manos_rapidas", "sangre_vigia",
            "bolsillos_hondos", "filo_largo", "corazon_brasa",
            "velo_ligero", "punteria_firme", "segundo_aliento"})
        self.assertEqual(set(P.RELIQUIAS), {
            "corazon_piedra", "filo_ceniza", "campana_vigia",
            "frasco_antiveneno", "escudo_umbral", "moneda_cuervo",
            "manto_ceniza", "ojo_explorador"})
        for carta in P.CARTAS.values():
            self.assertEqual(carta["duracion"], "proximo_nivel")
            self.assertIn(carta["rareza"], ("comun", "rara", "epica"))
            self.assertGreaterEqual(carta["max_apilado"], 1)
            self.assertTrue(carta["descripcion"])
        for reliquia in P.RELIQUIAS.values():
            self.assertEqual(reliquia["duracion"], "permanente")
            self.assertEqual(reliquia["max_apilado"], 1)


class TestEnemigosNuevos(unittest.TestCase):
    def test_arana_veneno_exacto_15_en_150_ticks(self):
        # Fase 6 QA: duracion 240->150 ticks (24->15 de dano)
        # tras medir E2M5 imposible para el bot en Vigia.
        sim = sim_con([cosa("enemigo_arana", (4, 8), 180)])
        eventos = []
        for _ in range(300):
            eventos.extend(sim.tick({}))
            if de_tipo(eventos, "veneno_aplicado"):
                break
        aplicado = de_tipo(eventos, "veneno_aplicado")
        self.assertEqual(len(aplicado), 1)
        self.assertAlmostEqual(aplicado[0]["dps"], 4.2)  # 6 x 0.7
        self.assertEqual(aplicado[0]["duracion_ticks"], 150)
        sim.danar_enemigo(enemigo(sim, "arana"), 999.0, "prueba")
        eventos = ticks(sim, 300)
        total = sum(e["dano"] for e in de_tipo(eventos, "veneno_tick"))
        self.assertAlmostEqual(total, 10.5, places=6)
        self.assertAlmostEqual(sim.vida, 89.5, places=6)
        self.assertEqual(sim.veneno_ticks, 0)
        self.assertTrue(de_tipo(eventos, "veneno_termina"))

    def test_antiveneno_bloquea_y_sin_reliquia_no(self):
        sim = sim_con([], progresion={"cartas_activas": [],
                                      "reliquias": ["frasco_antiveneno"]})
        self.assertFalse(sim.aplicar_veneno_jugador(6.0, 240, "arana"))
        self.assertTrue(de_tipo(sim.eventos, "veneno_bloqueado"))
        ticks(sim, 300)
        self.assertEqual(sim.vida, 100.0)
        sim2 = sim_con([])
        self.assertTrue(sim2.aplicar_veneno_jugador(6.0, 240, "arana"))

    def test_cantor_resucita_una_vez_con_limites(self):
        sim = sim_con([cosa("enemigo_cantor", (10, 8), 180),
                       cosa("enemigo_acolito", (8, 8), 180)])
        acolito = enemigo(sim, "acolito")
        sim.danar_enemigo(acolito, 999.0, "prueba")
        self.assertEqual(sim.eliminados, 1)
        eventos = ticks(sim, 300)
        self.assertTrue(de_tipo(eventos, "cantor_prepara_resurreccion"))
        resucita = de_tipo(eventos, "enemigo_resucita")
        self.assertEqual(len(resucita), 1)
        self.assertTrue(acolito.vivo)
        self.assertEqual(acolito.vida, 20.0)  # 50 % de 40
        self.assertEqual(sim.eliminados, 0)
        # segunda muerte: anti-bucle, no resucita otra vez
        sim.danar_enemigo(acolito, 999.0, "prueba")
        eventos = ticks(sim, 900)
        self.assertFalse(acolito.vivo)
        self.assertEqual(de_tipo(eventos, "enemigo_resucita"), [])

    def test_cantor_no_resucita_a_otro_cantor(self):
        sim = sim_con([cosa("enemigo_cantor", (12, 8), 180),
                       cosa("enemigo_cantor", (14, 8), 180)],
                      pos_jugador=(4, 8))
        cantores = [e for e in sim.enemigos if e.tipo == "cantor"]
        sim.danar_enemigo(cantores[1], 999.0, "prueba")
        eventos = ticks(sim, 300)
        self.assertFalse(cantores[1].vivo)
        self.assertEqual(de_tipo(eventos, "enemigo_resucita"), [])

    def test_cuervo_vuela_y_pica_12(self):
        sim = sim_con([cosa("enemigo_cuervo", (12, 8), 180)])
        cuervo = enemigo(sim, "cuervo")
        altura_max = 0.0
        eventos = []
        for _ in range(600):
            eventos.extend(sim.tick({}))
            altura_max = max(altura_max, cuervo.altura_vuelo)
            self.assertAlmostEqual(
                cuervo.z, sim.mundo.suelo_en(cuervo.sector)
                + cuervo.altura_vuelo, places=9)
            if de_tipo(eventos, "cuervo_picado_impacta"):
                break
        self.assertGreaterEqual(altura_max, 2.0)
        self.assertTrue(de_tipo(eventos, "cuervo_prepara_picado"))
        self.assertTrue(de_tipo(eventos, "cuervo_picado_inicio"))
        self.assertAlmostEqual(sim.vida, 91.6, places=6)  # 12 x 0.7

    def test_cuervo_picado_esquivable(self):
        sim = sim_con([cosa("enemigo_cuervo", (12, 8), 180)])
        eventos = []
        for _ in range(600):
            eventos.extend(sim.tick({}))
            if de_tipo(eventos, "cuervo_picado_inicio"):
                sim.jugador.x, sim.jugador.y = 2.0, 2.0
                sim.jugador.sector = sim.mundo.sector_en((2, 2))
            if de_tipo(eventos, "cuervo_picado_falla"):
                break
        self.assertTrue(de_tipo(eventos, "cuervo_picado_falla"))
        self.assertEqual(sim.vida, 100.0)

    def test_verdugo_armadura_30_y_hacha_30(self):
        sim = sim_con([cosa("enemigo_verdugo", (4, 8), 180)])
        verdugo = enemigo(sim, "verdugo")
        sim.danar_enemigo(verdugo, 100.0, "prueba")
        self.assertAlmostEqual(verdugo.vida, 90.0, places=9)  # -70
        for _ in range(300):
            sim.tick({})
            if sim.vida < 100.0:
                break
        self.assertAlmostEqual(sim.vida, 79.0, places=6)  # hacha 30 x 0.7

    def test_alerta_vista_y_sonido_nuevos(self):
        # de espaldas no despierta por vista; el ruido sí
        sim = sim_con([cosa("enemigo_arana", (14, 8), 0)])
        eventos = ticks(sim, 30)
        self.assertEqual(enemigo(sim, "arana").estado, "dormido")
        sim.arma.actual = "escopeta"
        eventos = sim.tick({"yaw": math.pi / 2, "disparar": True})
        despierta = de_tipo(eventos, "enemigo_despierta")
        self.assertEqual(len(despierta), 1)
        self.assertEqual(despierta[0]["motivo"], "sonido")
        # de frente despierta por vista
        sim2 = sim_con([cosa("enemigo_cantor", (12, 8), 180)])
        eventos = ticks(sim2, 5)
        despierta = de_tipo(eventos, "enemigo_despierta")
        self.assertEqual(despierta[0]["motivo"], "vista")


class TestJefePortero(unittest.TestCase):
    def _sim_jefe(self, pos_jefe=(20, 8), **kw):
        return sim_con([cosa("jefe_portero", pos_jefe, 180)],
                       ancho=30, **kw)

    def test_aparece_barra_y_fases_con_llamadas(self):
        sim = self._sim_jefe()
        eventos = sim.tick({})
        aparece = de_tipo(eventos, "jefe_aparece")
        self.assertEqual(len(aparece), 1)
        self.assertEqual(sim.jefe_actual["id"], "portero")
        self.assertEqual(sim.jefe_actual["nombre"],
                         "Portero de la Vigilia")
        self.assertEqual(sim.jefe_actual["vida_max"], 900.0)
        self.assertEqual(sim.jefe_actual["fase"], 1)
        jefe = enemigo(sim, "portero")
        sim.danar_enemigo(jefe, 400.0, "prueba")   # 500/900 = 55 %
        self.assertEqual(sim.jefe_actual["fase"], 2)
        acolitos = [e for e in sim.enemigos if e.tipo == "acolito"]
        self.assertEqual(len(acolitos), 2)
        for a in acolitos:  # posiciones válidas deterministas
            self.assertGreaterEqual(a.sector, 0)
            self.assertEqual(a.estado, "persecucion")
        sim.danar_enemigo(jefe, 250.0, "prueba")   # 250/900 = 27 %
        self.assertEqual(sim.jefe_actual["fase"], 3)
        self.assertEqual(len([e for e in sim.enemigos
                              if e.tipo == "acolito"]), 5)
        # más daño en la misma fase no repite la llamada
        sim.danar_enemigo(jefe, 50.0, "prueba")
        self.assertEqual(len([e for e in sim.enemigos
                              if e.tipo == "acolito"]), 5)
        fases = de_tipo(sim.eventos, "jefe_fase")
        self.assertTrue(fases)

    def test_golpe_area_telegrafiado_y_dano_por_fase(self):
        sim = self._sim_jefe(pos_jefe=(5, 8))
        eventos = []
        for _ in range(300):
            eventos.extend(sim.tick({}))
            if de_tipo(eventos, "golpe_area"):
                break
        prepara = de_tipo(eventos, "jefe_prepara_golpe")
        self.assertEqual(len(prepara), 1)
        self.assertAlmostEqual(prepara[0]["radio"], 3.8)
        self.assertAlmostEqual(sim.vida, 72.0, places=6)  # fase 1: 40 x 0.7
        # fase 3: daño 50, preparación 36 ticks
        jefe = enemigo(sim, "portero")
        sim.danar_enemigo(jefe, 700.0, "prueba")
        for a in [e for e in sim.enemigos if e.tipo == "acolito"]:
            sim.danar_enemigo(a, 999.0, "prueba")
        sim.vida = 100.0
        sim.jugador.x, sim.jugador.y = jefe.x - 3.0, jefe.y
        jefe.estado = "persecucion"
        jefe.enfriamiento = 0
        eventos = []
        for _ in range(300):
            eventos.extend(sim.tick({}))
            if de_tipo(eventos, "golpe_area"):
                break
        self.assertAlmostEqual(sim.vida, 65.0, places=6)  # 50 x 0.7

    def test_muerte_jefe(self):
        sim = self._sim_jefe()
        sim.tick({})
        jefe = enemigo(sim, "portero")
        sim.danar_enemigo(jefe, 9999.0, "prueba")
        self.assertTrue(de_tipo(sim.eventos, "jefe_muere"))
        self.assertIsNone(sim.jefe_actual)
        self.assertTrue(any(r.tipo == "armadura_placas"
                            for r in sim.recogidas))


class TestDificultades(unittest.TestCase):
    COSAS = [cosa("enemigo_acolito", (10, 8), 180),
             cosa("enemigo_brumol", (12, 8), 180,
                  ["verdugo", "corona"]),
             cosa("enemigo_sombraulla", (14, 8), 180, ["novicio"]),
             cosa("vida", (5, 5), 0, ["corona"]),
             cosa("municion_cartuchos", (6, 5))]

    def test_conteo_por_banderas(self):
        esperado = {"novicio": (2, 1), "vigia": (1, 1),
                    "verdugo": (2, 1), "corona": (2, 2)}
        for dificultad, (n_enemigos, n_recogidas) in esperado.items():
            sim = sim_con(list(self.COSAS), dificultad=dificultad)
            self.assertEqual(len(sim.enemigos), n_enemigos, dificultad)
            self.assertEqual(len(sim.recogidas), n_recogidas,
                             dificultad)
        # defecto vigia e id desconocido -> vigia
        self.assertEqual(sim_con([]).dificultad, "vigia")
        self.assertEqual(sim_con([], dificultad="inventada").dificultad,
                         "vigia")

    def test_dano_enemigo_escalado_exacto(self):
        # hacha 30 escalada: 15 / 21 / 30 / 42
        for dificultad, vida_esperada in (("novicio", 85.0),
                                          ("vigia", 79.0),
                                          ("verdugo", 70.0),
                                          ("corona", 58.0)):
            sim = sim_con([cosa("enemigo_verdugo", (4, 8), 180)],
                          dificultad=dificultad)
            for _ in range(300):
                sim.tick({})
                if sim.vida < 100.0:
                    break
            self.assertAlmostEqual(sim.vida, vida_esperada, places=6,
                                   msg=dificultad)

    def test_reaccion_por_dificultad(self):
        for dificultad, reaccion in (("novicio", 45), ("vigia", 36),
                                     ("verdugo", 18), ("corona", 12)):
            sim = sim_con([cosa("enemigo_acolito", (12, 8), 180)],
                          dificultad=dificultad)
            sim.tick({})
            acolito = enemigo(sim, "acolito")
            self.assertEqual(acolito.estado, "alerta", dificultad)
            self.assertEqual(acolito.temporizador, reaccion, dificultad)


class TestEleccion(unittest.TestCase):
    def test_1_de_3_determinista(self):
        a = P.ofrecer_cartas(12345, 5)
        b = P.ofrecer_cartas(12345, 5)
        self.assertEqual(a, b)
        self.assertEqual(len(a), 3)
        self.assertEqual(len(set(a)), 3)
        self.assertTrue(all(c in P.CARTAS for c in a))
        r = P.ofrecer_reliquias(12345, 5)
        self.assertEqual(r, P.ofrecer_reliquias(12345, 5))
        self.assertEqual(len(set(r)), 3)

    def test_reliquias_no_se_repiten_y_sustituta(self):
        todas = list(P.RELIQUIAS)
        estado = {"cartas_activas": [], "reliquias": todas}
        self.assertEqual(P.ofrecer_reliquias(7, 5, estado),
                         ["bendicion_de_la_vigilia"])
        estado["reliquias"] = todas[:-1]
        oferta = P.ofrecer_reliquias(7, 5, estado)
        self.assertIn(todas[-1], oferta)
        self.assertIn("bendicion_de_la_vigilia", oferta)
        # aplicar la sustituta: +50/+50 exactos
        res = P.aplicar_eleccion(estado, "bendicion_de_la_vigilia",
                                 {"vida": 40.0, "armadura": 0.0,
                                  "tipo_armadura": ""})
        self.assertEqual(res["estado_jugador"]["vida"], 90.0)
        self.assertEqual(res["estado_jugador"]["armadura"], 50.0)
        self.assertEqual(res["estado_jugador"]["tipo_armadura"],
                         "cuero")

    def test_aplicar_eleccion_topes(self):
        estado = P.estado_inicial()
        estado = P.aplicar_eleccion(estado, "piel_piedra")["progresion"]
        estado = P.aplicar_eleccion(estado, "piel_piedra")["progresion"]
        estado = P.aplicar_eleccion(estado, "piel_piedra")["progresion"]
        self.assertEqual(estado["cartas_activas"].count("piel_piedra"), 2)
        estado = P.aplicar_eleccion(estado, "corazon_piedra")["progresion"]
        estado = P.aplicar_eleccion(estado, "corazon_piedra")["progresion"]
        self.assertEqual(estado["reliquias"], ["corazon_piedra"])
        with self.assertRaises(ValueError):
            P.aplicar_eleccion(estado, "inventada")


class TestEfectosCartas(unittest.TestCase):
    def _sim_carta(self, cartas, cosas=(), **kw):
        return sim_con(list(cosas),
                       progresion={"cartas_activas": list(cartas),
                                   "reliquias": []}, **kw)

    def test_modificadores_exactos(self):
        mods = P.modificadores(
            {"cartas_activas": ["escopeta_consagrada",
                                "escopeta_consagrada",
                                "pasos_silenciosos", "manos_rapidas",
                                "corazon_brasa", "velo_ligero",
                                "punteria_firme", "segundo_aliento"],
             "reliquias": ["corazon_piedra", "escudo_umbral"]})
        self.assertAlmostEqual(mods["dano_escopeta_mult"], 1.5625)
        self.assertAlmostEqual(mods["radio_alerta_mult"], 0.5)
        self.assertAlmostEqual(mods["recarga_mult"], 0.7)
        self.assertAlmostEqual(mods["resistencia"], 0.15)
        self.assertAlmostEqual(mods["velocidad_mult"], 1.12)
        self.assertAlmostEqual(mods["dispersion_mult"], 0.5)
        self.assertTrue(mods["segundo_aliento"])
        self.assertEqual(mods["vida_max"], 125.0)
        self.assertEqual(mods["escudo_max"], 20.0)

    def test_escopeta_consagrada_dano_real(self):
        danos = []
        for cartas in ([], ["escopeta_consagrada"]):
            sim = self._sim_carta(
                cartas, [cosa("enemigo_centinela", (6, 8), 0)])
            sim.arma.actual = "escopeta"
            eventos = sim.tick({"yaw": 0.0, "disparar": True})
            danos.append(sum(e["dano"] for e in
                             de_tipo(eventos, "enemigo_danado")))
        self.assertGreater(danos[0], 0.0)
        self.assertAlmostEqual(danos[1] / danos[0], 1.25, places=9)

    def test_pasos_silenciosos_radio_real(self):
        sim = sim_con([cosa("enemigo_arana", (22, 8), 0)])
        self.assertEqual(sim.hacer_ruido((2, 8), 25.0),
                         [enemigo(sim, "arana").id])
        sim2 = self._sim_carta(["pasos_silenciosos"],
                               [cosa("enemigo_arana", (22, 8), 0)])
        self.assertEqual(sim2.hacer_ruido((2, 8), 25.0), [])

    def test_piel_piedra_y_sangre_al_entrar(self):
        sim = self._sim_carta(["piel_piedra"])
        self.assertEqual(sim.armadura, 50.0)
        self.assertEqual(sim.tipo_armadura, "cuero")
        sim = self._sim_carta(["sangre_vigia", "sangre_vigia"])
        self.assertEqual(sim.vida_max, 150.0)
        self.assertEqual(sim.vida, 150.0)

    def test_ojo_vigia_secretos_suenan(self):
        sim = self._sim_carta(["ojo_vigia"], secreto=True,
                              pos_jugador=(8, 6))
        eventos = ticks(sim, 5)
        cercano = de_tipo(eventos, "secreto_cercano")
        self.assertEqual(len(cercano), 1)
        self.assertAlmostEqual(cercano[0]["distancia"], 10.0, places=6)
        sim2 = sim_con([], secreto=True, pos_jugador=(8, 6))
        self.assertEqual(de_tipo(ticks(sim2, 5), "secreto_cercano"), [])

    def test_manos_rapidas_recarga_67_ticks(self):
        for cartas, esperado in (([], 96), (["manos_rapidas"], 67)):
            sim = self._sim_carta(cartas)
            sim.arma.actual = "escopeta"
            sim.arma.cargadores["escopeta"] = 3
            sim.tick({"recargar": True})
            self.assertEqual(sim.arma.estado, "recargando")
            self.assertEqual(sim.arma.temporizador, esperado)

    def test_bolsillos_hondos_municion(self):
        sim = self._sim_carta(
            ["bolsillos_hondos"],
            [cosa("municion_cartuchos", (2, 8))])
        self.assertEqual(sim.municion["cartuchos"], 62)  # 50 + 12 de la carta
        self.assertEqual(sim.municion["virotes"], 24)
        self.assertEqual(sim.municion["nucleos"], 2)
        sim.municion["cartuchos"] = 140
        ticks(sim, 2)
        self.assertEqual(sim.municion["cartuchos"], 150)  # tope 100x1,5

    def test_filo_largo_alcance_daga(self):
        for cartas, golpea in (([], False), (["filo_largo"], True)):
            sim = self._sim_carta(
                cartas, [cosa("enemigo_brumol", (4.5, 8), 0)])
            brumol = enemigo(sim, "brumol")
            sim.tick({"yaw": 0.0, "disparar": True})
            self.assertEqual(brumol.vida < 90.0, golpea, cartas)

    def test_corazon_brasa_resistencia(self):
        sim = self._sim_carta(["corazon_brasa"])
        sim.danar_jugador(20.0, "prueba")
        self.assertAlmostEqual(sim.vida, 83.0, places=9)
        sim2 = self._sim_carta(["corazon_brasa", "corazon_brasa"])
        sim2.danar_jugador(20.0, "prueba")
        self.assertAlmostEqual(sim2.vida, 86.0, places=9)

    def test_velo_ligero_velocidad_real(self):
        distancias = []
        for cartas in ([], ["velo_ligero"]):
            sim = self._sim_carta(cartas)
            ticks(sim, 120, {"adelante": 1.0, "yaw": 0.0})
            distancias.append(sim.jugador.x - 2.0)
        self.assertGreater(distancias[1], distancias[0] * 1.05)

    def test_segundo_aliento_una_sola_vez(self):
        sim = self._sim_carta(["segundo_aliento"])
        sim.danar_jugador(150.0, "prueba")
        self.assertFalse(sim.muerto)
        self.assertEqual(sim.vida, 50.0)
        self.assertTrue(de_tipo(sim.eventos, "segundo_aliento"))
        sim.danar_jugador(150.0, "prueba")
        self.assertTrue(sim.muerto)


class TestEfectosReliquias(unittest.TestCase):
    def _sim_reliquia(self, reliquias, cosas=(), **kw):
        return sim_con(list(cosas),
                       progresion={"cartas_activas": [],
                                   "reliquias": list(reliquias)}, **kw)

    def test_corazon_piedra_vida_max_125(self):
        sim = self._sim_reliquia(["corazon_piedra"],
                                 [cosa("vida", (2, 8))])
        self.assertEqual(sim.vida_max, 125.0)
        sim.vida = 110.0
        ticks(sim, 2)
        self.assertEqual(sim.vida, 125.0)

    def test_filo_ceniza_veneno_12_ignora_armadura(self):
        sim = self._sim_reliquia(
            ["filo_ceniza"], [cosa("enemigo_verdugo", (3.5, 8), 0)])
        verdugo = enemigo(sim, "verdugo")
        eventos = sim.tick({"yaw": 0.0, "disparar": True})
        self.assertTrue(de_tipo(eventos, "enemigo_envenenado"))
        vida_tras_daga = verdugo.vida
        ticks(sim, 200)
        self.assertAlmostEqual(vida_tras_daga - verdugo.vida, 12.0,
                               places=6)

    def test_campana_vigia_automapa(self):
        cosas = [cosa("enemigo_acolito", (20, 8), 0)]
        sim = self._sim_reliquia(["campana_vigia"], cosas)
        dormidos = sim.enemigos_dormidos_automapa()
        self.assertEqual(len(dormidos), 1)
        self.assertEqual(dormidos[0]["enemigo"], "acolito")
        sim2 = sim_con(cosas)
        self.assertEqual(sim2.enemigos_dormidos_automapa(), [])

    def test_escudo_umbral_absorbe_y_regenera(self):
        sim = self._sim_reliquia(["escudo_umbral"])
        self.assertEqual(sim.escudo, 20.0)
        sim.danar_jugador(30.0, "prueba")
        self.assertEqual(sim.escudo, 0.0)
        self.assertEqual(sim.vida, 90.0)
        sim2 = self._sim_reliquia(["escudo_umbral"])
        sim2.danar_jugador(10.0, "prueba")
        self.assertEqual(sim2.escudo, 10.0)
        ticks(sim2, 360)  # 5 s espera + 1 s a 5/s
        self.assertAlmostEqual(sim2.escudo, 15.0, delta=0.2)

    def test_moneda_cuervo_botin(self):
        sim = self._sim_reliquia(["moneda_cuervo"])
        self.assertEqual(sim.modificadores["prob_botin_extra"], 0.25)
        conteos = []
        for reliquias in ([], ["moneda_cuervo"]):
            botines = 0
            for semilla in range(60):
                s = self._sim_reliquia(
                    reliquias, [cosa("enemigo_brumol", (10, 8), 0)],
                    semilla=1000 + semilla * 7919)
                s.danar_enemigo(enemigo(s, "brumol"), 999.0, "prueba")
                botines += len(de_tipo(s.eventos, "botin"))
            conteos.append(botines)
        self.assertGreater(conteos[1], conteos[0])

    def test_manto_ceniza_sigilo(self):
        cosas = [cosa("enemigo_acolito", (34, 8), 180)]
        sim = sim_con(cosas, ancho=44)
        sim.tick({})
        self.assertEqual(enemigo(sim, "acolito").estado, "alerta")
        sim2 = self._sim_reliquia(["manto_ceniza"], cosas, ancho=44)
        ticks(sim2, 10)
        self.assertEqual(enemigo(sim2, "acolito").estado, "dormido")
        self.assertEqual(sim2.modificadores["rango_vista_mult"], 0.7)
        self.assertEqual(sim2.modificadores["reaccion_extra_ticks"], 12)

    def test_ojo_explorador_recogida_y_secretos(self):
        cosas = [cosa("vida", (3.4, 8))]
        sim = self._sim_reliquia(["ojo_explorador"], cosas)
        sim.vida = 50.0
        ticks(sim, 2)
        self.assertEqual(sim.vida, 75.0)  # radio 1,6 alcanza a 1,4 m
        sim2 = sim_con(cosas)
        sim2.vida = 50.0
        ticks(sim2, 2)
        self.assertEqual(sim2.vida, 50.0)
        self.assertEqual(sim.modificadores["secretos_radio"], 16.0)


class TestPersistenciaYDeterminismo(unittest.TestCase):
    def test_estado_entre_niveles_y_cartas_consumidas(self):
        sim = sim_con([], progresion={
            "cartas_activas": ["piel_piedra"],
            "reliquias": ["corazon_piedra"]})
        sim.vida = 73.0
        sim.armas["ballesta"] = True
        sim.municion["virotes"] = 30
        sim.arma.cargadores["escopeta"] = 4
        sim.arma.actual = "escopeta"
        sim.sigilos.append("brasa")
        estado = sim.exportar_estado_jugador()
        self.assertNotIn("sigilos", estado)
        progresion = sim.exportar_progresion()
        self.assertEqual(progresion["cartas_activas"], [])
        self.assertEqual(progresion["reliquias"], ["corazon_piedra"])
        # siguiente nivel: inventario viaja, sigilos no, carta gastada
        sim2 = sim_con([], progresion=progresion,
                       estado_jugador=estado)
        self.assertEqual(sim2.vida, 73.0)
        self.assertEqual(sim2.vida_max, 125.0)
        self.assertEqual(sim2.armadura, 50.0)  # piel de piedra aplicada
        self.assertTrue(sim2.armas["ballesta"])
        self.assertEqual(sim2.municion["virotes"], 30)
        self.assertEqual(sim2.arma.cargadores["escopeta"], 4)
        self.assertEqual(sim2.arma.actual, "escopeta")
        self.assertEqual(sim2.sigilos, [])

    def test_determinismo_fase4(self):
        cosas = [cosa("enemigo_arana", (10, 8), 180),
                 cosa("enemigo_cuervo", (14, 10), 180),
                 cosa("enemigo_cantor", (18, 8), 180),
                 cosa("enemigo_acolito", (16, 6), 180),
                 cosa("jefe_portero", (22, 8), 180)]
        resumenes = []
        for _ in range(2):
            sim = sim_con(list(cosas), ancho=30, semilla=777,
                          dificultad="verdugo",
                          progresion={"cartas_activas": ["filo_largo"],
                                      "reliquias": ["escudo_umbral"]})
            for t in range(300):
                sim.tick({"adelante": 0.5 if t < 60 else 0.0,
                          "yaw": 0.1 * math.sin(t / 20.0),
                          "disparar": t % 50 == 0})
            resumenes.append(sim.estado_resumen())
        self.assertEqual(resumenes[0], resumenes[1])


class TestCambioArmaEncolado(unittest.TestCase):
    def test_cambio_pedido_durante_subida_no_se_pierde(self):
        # Regresión Fase 4: pedir otra arma mientras la anterior
        # sube dejaba pendiente atascado y el arma nunca cambiaba.
        estado = {"vida": 100, "armadura": 0, "tipo_armadura": "",
                  "armas": {"daga": True, "escopeta": True,
                            "ballesta": True, "cetro": True,
                            "incensario": False, "canon": False},
                  "municion": {"cartuchos": 12, "virotes": 12,
                               "cristales": 6, "aceite": 0,
                               "nucleos": 0},
                  "cargadores": {"escopeta": 6, "ballesta": 12,
                                 "cetro": 6},
                  "arma_actual": "daga"}
        sim = sim_con([], estado_jugador=estado)
        sim.tick({"cambiar_a": "escopeta"})
        ticks(sim, 12)  # baja (10) y empieza a subir
        self.assertEqual(sim.arma.estado, "subiendo")
        sim.tick({"cambiar_a": "ballesta"})
        ticks(sim, 60)
        self.assertEqual(sim.arma.actual, "ballesta")
        self.assertEqual(sim.arma.pendiente, "")
        self.assertEqual(sim.arma.estado, "reposo")


if __name__ == "__main__":
    unittest.main()
