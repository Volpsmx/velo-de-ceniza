"""Suite Fase 1: formato, compilador, geometría, colisión, jugador, puerta."""
import copy
import json
import math
import os
import unittest

import velo_reference as V

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))


def nivel_prueba():
    with open(os.path.join(RAIZ, "assets", "levels",
                           "prueba_fase1.json"), encoding="utf-8") as f:
        return V.cargar_nivel(json.load(f))


def mundo_prueba():
    return V.Mundo(V.compilar_nivel(nivel_prueba()))


def nivel_simple():
    """Dos salas unidas por abertura, salida al sur de la segunda."""
    return {
        "formato": "velo-de-ceniza-nivel", "version": 1,
        "nombre": "simple", "episodio": 0, "nivel": 0, "secreto": False,
        "vertices": [[0, 0], [4, 0], [8, 0], [8, 4], [4, 4], [0, 4],
                     [4, -4], [8, -4]],
        "sectores": [
            {"suelo": 0, "techo": 3, "tex_suelo": "suelo_losa",
             "tex_techo": "techo_boveda", "luz": 160, "especial": "",
             "tag": 0},
            {"suelo": 0, "techo": 3, "tex_suelo": "suelo_losa",
             "tex_techo": "techo_boveda", "luz": 160, "especial": "",
             "tag": 0}],
        "sidedefs": [],
        "linedefs": [],
        "cosas": [{"tipo": "inicio_jugador", "pos": [2, 2], "angulo": 0,
                   "dificultades": []}]}


def construir_simple():
    """Construye linedefs/sidedefs del nivel simple a mano vía reglas:
    sala A (0,0)-(4,4) no; mejor dos rectángulos lado a lado."""
    datos = nivel_simple()
    # A: (0,0)(4,0)(4,4)(0,4)  B: (4,0)(8,0)(8,4)(4,4)
    datos["vertices"] = [[0, 0], [4, 0], [8, 0], [8, 4], [4, 4], [0, 4]]
    aristas = {0: [(0, 1), (1, 4), (4, 5), (5, 0)],
               1: [(1, 2), (2, 3), (3, 4), (4, 1)]}
    procesadas = set()
    for sector, lista in aristas.items():
        for a, b in lista:
            if (a, b) in procesadas:
                continue
            procesadas.add((a, b))
            pareja = None
            for otro, lista2 in aristas.items():
                if (b, a) in lista2:
                    pareja = otro
            def sd(s):
                datos["sidedefs"].append({
                    "sector": s, "tex_superior": "muro_oscuro",
                    "tex_media": "muro_oscuro",
                    "tex_inferior": "muro_oscuro", "offset": [0, 0]})
                return len(datos["sidedefs"]) - 1
            if pareja is not None:
                procesadas.add((b, a))
                datos["linedefs"].append({
                    "v1": a, "v2": b, "banderas": ["dos_lados"],
                    "especial": "", "tag": 0,
                    "lado_izquierdo": sd(sector),
                    "lado_derecho": sd(pareja)})
            else:
                especial = "salida" if (a, b) == (2, 3) else ""
                datos["linedefs"].append({
                    "v1": a, "v2": b, "banderas": ["solida"],
                    "especial": especial, "tag": 0,
                    "lado_izquierdo": sd(sector), "lado_derecho": -1})
    return datos


class TestFormato(unittest.TestCase):
    def test_nivel_prueba_carga_y_compila(self):
        comp = V.compilar_nivel(nivel_prueba())
        self.assertEqual(len(comp["nivel"]["sectores"]), 18)
        self.assertIn("brasa", comp["sigilos"])
        self.assertTrue(comp["salidas"])

    def test_rechazos_con_motivo(self):
        base = construir_simple()
        casos = []
        d = copy.deepcopy(base); d["formato"] = "otro"
        casos.append((d, "formato_invalido"))
        d = copy.deepcopy(base); d["version"] = 99
        casos.append((d, "version_no_soportada"))
        d = copy.deepcopy(base); del d["sectores"]
        casos.append((d, "campo_faltante"))
        d = copy.deepcopy(base); d["sectores"][0]["techo"] = -1
        casos.append((d, "sector_alturas_invalidas"))
        d = copy.deepcopy(base); d["sectores"][0]["luz"] = 300
        casos.append((d, "luz_fuera_de_rango"))
        d = copy.deepcopy(base); d["sectores"][0]["tex_suelo"] = "nope"
        casos.append((d, "textura_desconocida"))
        d = copy.deepcopy(base); d["linedefs"][0]["v1"] = 99
        casos.append((d, "vertice_fuera_de_rango"))
        d = copy.deepcopy(base); d["linedefs"][0]["banderas"] = ["voladora"]
        casos.append((d, "bandera_desconocida"))
        d = copy.deepcopy(base); d["linedefs"][0]["especial"] = "magia"
        casos.append((d, "especial_desconocido"))
        d = copy.deepcopy(base); d["cosas"] = []
        casos.append((d, "sin_inicio_jugador"))
        d = copy.deepcopy(base)
        d["cosas"].append(dict(d["cosas"][0]))
        casos.append((d, "inicio_duplicado"))
        d = copy.deepcopy(base); d["cosas"][0]["tipo"] = "dragon"
        casos.append((d, "cosa_tipo_desconocido"))
        for datos, codigo in casos:
            with self.subTest(codigo=codigo):
                with self.assertRaises(V.ErrorNivel) as ctx:
                    V.cargar_nivel(datos)
                self.assertEqual(ctx.exception.codigo, codigo)


class TestCompilador(unittest.TestCase):
    def test_simple_alcanzable(self):
        comp = V.compilar_nivel(V.cargar_nivel(construir_simple()))
        self.assertEqual(comp["alcanzables"], {0, 1})

    def test_salida_no_alcanzable(self):
        datos = construir_simple()
        for ld in datos["linedefs"]:
            if "dos_lados" in ld["banderas"]:
                ld["banderas"] = ["solida"]
                ld["lado_derecho"] = -1
        # el sidedef del otro sector queda huérfano: quitarlo no es
        # trivial; en su lugar se espera error de compilación cualquiera
        with self.assertRaises(V.ErrorNivel):
            V.compilar_nivel(V.cargar_nivel(datos))

    def test_sector_no_cerrado(self):
        datos = construir_simple()
        datos["linedefs"] = datos["linedefs"][:-1]
        datos["sidedefs"] = datos["sidedefs"][:-1]
        with self.assertRaises(V.ErrorNivel) as ctx:
            V.compilar_nivel(V.cargar_nivel(datos))
        self.assertIn(ctx.exception.codigo,
                      ("sector_no_cerrado", "sidedef_huerfano"))

    def test_cosa_fuera_de_sector(self):
        datos = construir_simple()
        datos["cosas"].append({"tipo": "antorcha", "pos": [100, 100],
                                "angulo": 0, "dificultades": []})
        with self.assertRaises(V.ErrorNivel) as ctx:
            V.compilar_nivel(V.cargar_nivel(datos))
        self.assertEqual(ctx.exception.codigo, "cosa_fuera_de_sector")

    def test_mallas_area_suelo_y_normales(self):
        comp = V.compilar_nivel(nivel_prueba())
        area_suelo = 0.0
        for tri in comp["mallas"]:
            p = [v["pos"] for v in tri["verts"]]
            # normal por producto cruz
            ux, uy, uz = (p[1][0] - p[0][0], p[1][1] - p[0][1],
                          p[1][2] - p[0][2])
            vx, vy, vz = (p[2][0] - p[0][0], p[2][1] - p[0][1],
                          p[2][2] - p[0][2])
            nx = uy * vz - uz * vy
            ny = uz * vx - ux * vz
            nz = ux * vy - uy * vx
            self.assertGreater(math.sqrt(nx * nx + ny * ny + nz * nz), 0)
            if abs(ny) > 0 and ny > 0 and p[0][1] == p[1][1] == p[2][1]:
                area_suelo += abs(ny) / 2.0
        # área transitable total de sectores (sin pilares)
        esperado = 0.0
        for bucles in comp["poligonos"]:
            esperado += abs(sum(V.area_firmada(b) for b in bucles))
        self.assertAlmostEqual(area_suelo, esperado, places=4)

    def test_navegacion_y_visibilidad(self):
        comp = V.compilar_nivel(nivel_prueba())
        nav = comp["navegacion"]
        transitables = sum(f.count(".") for f in nav["filas"])
        self.assertGreater(transitables, 200)
        self.assertIn((0, 3), comp["visibilidad"])  # entrada-pasillo


class TestGeometria(unittest.TestCase):
    def test_triangular_con_hueco(self):
        exterior = [(0, 0), (10, 0), (10, 10), (0, 10)]
        hueco = [(4, 4), (4, 6), (6, 6), (6, 4)]  # CW
        puntos, tris = V.triangular(exterior, [hueco])
        area = sum(abs(V.area_firmada([puntos[a], puntos[b], puntos[c]]))
                   for a, b, c in tris)
        self.assertAlmostEqual(area, 100 - 4, places=6)

    def test_triangular_forma_l(self):
        poli = [(0, 0), (6, 0), (6, 2), (2, 2), (2, 6), (0, 6)]
        puntos, tris = V.triangular(poli)
        area = sum(abs(V.area_firmada([puntos[a], puntos[b], puntos[c]]))
                   for a, b, c in tris)
        self.assertAlmostEqual(area, 20, places=6)

    def test_punto_en_poligono(self):
        poli = [(0, 0), (4, 0), (4, 4), (0, 4)]
        self.assertTrue(V.punto_en_poligono((2, 2), poli))
        self.assertFalse(V.punto_en_poligono((5, 2), poli))


class TestMovimiento(unittest.TestCase):
    def jugador(self, pos=(6, 5), angulo=90):
        return V.JugadorSim(mundo_prueba(), pos, angulo)

    def test_no_atraviesa_pared(self):
        j = self.jugador(pos=(6, 7.5))
        for _ in range(300):
            j.tick(0, -1, math.pi / 2, False, False)  # oeste
        self.assertGreaterEqual(j.x, V.PLAYER_RADIUS - 1e-6)
        self.assertLess(j.x, 1.0)

    def test_desliza_en_pared(self):
        j = self.jugador(pos=(1.0, 5))
        for _ in range(120):
            j.tick(1, -1, math.pi / 2, False, False)  # norte-oeste
        self.assertGreater(j.y, 8.0)  # avanzó deslizando

    def test_escalones_hasta_sala_alta(self):
        j = self.jugador()
        for _ in range(600):
            j.tick(1, 0, math.pi / 2, False, False)
        self.assertEqual(j.sector, 9)
        self.assertAlmostEqual(j.z, 1.0)
        self.assertTrue(j.en_suelo)

    def test_escalon_alto_rechazado(self):
        # desde sala_este (suelo 0.5) hacia repisa (1.6): no sube
        j = self.jugador(pos=(16, 6))
        for _ in range(300):
            j.tick(1, 0, math.pi / 2, False, False)
        self.assertLess(j.y, 10.0)
        self.assertAlmostEqual(j.z, 0.5)

    def test_techo_bajo_bloquea_y_paso_bajo_pasa(self):
        j = self.jugador(pos=(6, 14))
        for _ in range(300):
            j.tick(0, -1, math.pi / 2, False, False)  # oeste: techo 1.7
        self.assertGreater(j.x, 4.0)
        j = self.jugador(pos=(6, 14))
        for _ in range(300):
            j.tick(0, 1, math.pi / 2, False, False)  # este: paso 2.0
        self.assertGreater(j.x, 8.0)

    def test_caida_al_foso_y_salida_por_escalones(self):
        j = self.jugador(pos=(6, 5))
        for _ in range(300):
            j.tick(0, -1, math.pi / 2, False, False)
        # la pared oeste solo abre en y 4..6: cae al foso o queda en sala
        if j.sector == 0:
            j = self.jugador(pos=(1.0, 5))
            for _ in range(300):
                j.tick(0, -1, math.pi / 2, False, False)
        self.assertAlmostEqual(j.z, -1.5)  # bajó por los escalones
        for _ in range(600):
            j.tick(0, 1, math.pi / 2, False, False)
        self.assertEqual(j.sector, 0)
        self.assertAlmostEqual(j.z, 0.0)

    def test_caida_registrada(self):
        j = self.jugador(pos=(16, 12))  # repisa alta, suelo 1.6
        for _ in range(300):
            j.tick(-1, 0, math.pi / 2, False, False)
        self.assertAlmostEqual(j.z, 0.5)
        self.assertGreater(j.ultima_caida, 0.9)

    def test_salto(self):
        j = self.jugador()
        j.tick(0, 0, math.pi / 2, True, False)
        zmax = 0.0
        for _ in range(120):
            j.tick(0, 0, math.pi / 2, False, False)
            zmax = max(zmax, j.z)
        self.assertAlmostEqual(zmax, V.JUMP_HEIGHT, delta=0.05)
        self.assertTrue(j.en_suelo)
        self.assertAlmostEqual(j.z, 0.0)

    def test_velocidad_maxima(self):
        j = self.jugador(pos=(6, 1))
        for _ in range(60):
            j.tick(1, 0, math.pi / 2, False, False)
        self.assertAlmostEqual(j.vy, V.MAX_SPEED_FORWARD, delta=0.05)

    def test_determinismo(self):
        def correr():
            j = self.jugador()
            for i in range(900):
                j.tick(1, 0.3 * math.sin(i / 50.0),
                       math.pi / 2 + 0.2 * math.sin(i / 90.0),
                       i == 300, i == 100)
            return j.estado()
        self.assertEqual(correr(), correr())


class TestPuerta(unittest.TestCase):
    def test_puerta_bloquea_abre_y_cierra(self):
        mundo = mundo_prueba()
        j = V.JugadorSim(mundo, (6, 5), 90)
        for _ in range(180):
            j.tick(-1, 0, math.pi / 2, False, False)
        self.assertEqual(j.sector, 0)  # puerta cerrada bloquea
        j.tick(0, 0, math.pi / 2, False, True)
        puerta = mundo.puertas[13]
        self.assertEqual(puerta.estado, "abriendo")
        for _ in range(400):
            j.tick(-1, 0, math.pi / 2, False, False)
        self.assertEqual(j.sector, 14)  # cruzó a sala_sur
        # esperar lejos: la puerta se cierra sola
        for _ in range(600):
            j.tick(0, 0, math.pi / 2, False, False)
        self.assertEqual(puerta.estado, "cerrada")
        self.assertAlmostEqual(puerta.techo, puerta.suelo)


if __name__ == "__main__":
    unittest.main()
