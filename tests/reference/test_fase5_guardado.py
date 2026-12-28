"""Suite Fase 5 (guardado): códec v2 con checksum, migración v1,
ranuras con respaldo, perfil de campaña y ajustes saneados.
Espejo de src/save_system/save_codec.gd y save_manager.gd."""
import json
import math
import struct
import tempfile
import unittest
from pathlib import Path

import velo_guardado as G
import velo_progresion as P


def _payload_completo():
    """Payload genérico de ejemplo con la forma que rellenará el
    coordinador: campaña + snapshot de sim, con floats que el parser
    JSON de Godot no redondea exactos y claves reservadas."""
    return {
        "campana": {"episodio": 2, "nivel": 3, "secreto": False,
                    "dificultad": "verdugo", "semilla": 123456789,
                    "tiempo_campana_seg": 3723.456},
        "progresion": {"cartas_activas": ["piel_piedra"],
                       "reliquias": ["corazon_piedra", "filo_ceniza"]},
        "secretos_encontrados": ["e1secreto"],
        "sim": {
            "tick": 987654,
            "jugador": {"pos": [12.345678901234567, -3.3333333333333335],
                        "angulo": 1.2345678901234567, "vida": 87.65,
                        "armadura": 40.0, "sigilos": ["brasa"],
                        "municion": {"cartuchos": 17, "virotes": 0}},
            "enemigos": [
                {"tipo": "verdugo", "vida": 160.0, "dormido": True,
                 "pos": [0.1, 1e-16]},
                {"tipo": "cuervo", "vida": 12.5, "dormido": False,
                 "pos": [-0.0, 9007199254740991]},
            ],
            "sectores_moviles": [{"tag": 3, "altura": 0.016666666666666666,
                                  "estado": None}],
            "rng_estado": 305419896,
            "texto": "Vigía «corona» \n\t \"ceniza\" \\ áéí 😀",
            "reservado": {"$f": "no es un float", "$dict": [1, 2.5]},
            "solo_f": {"$f": "tampoco"},
        },
    }


def _bits(v):
    return struct.pack("<d", v)


class TestCanonico(unittest.TestCase):
    def test_constantes_espejadas_del_catalogo(self):
        self.assertEqual(set(G.DIFICULTADES), set(P.DIFICULTADES))
        self.assertEqual(set(G.RELIQUIAS_CAMPANA), set(P.RELIQUIAS))
        self.assertEqual(G.DIFICULTAD_DEFECTO, P.DIFICULTAD_DEFECTO)

    def test_canonico_exacto(self):
        self.assertEqual(G.canonico({"b": 1, "a": [True, None, "x"]}),
                         '{"a":[true,null,"x"],"b":1}')
        self.assertEqual(G.canonico(3), "3")
        self.assertEqual(G.canonico(3.0), "3")  # int y float integral
        self.assertEqual(G.canonico(-0.0), "0")
        self.assertEqual(G.canonico(0.1), "f:9a9999999999b93f")
        self.assertEqual(G.canonico("a\nb\"c"), '"a\\nb\\"c"')
        self.assertEqual(G.canonico("\x01"), '"\\u0001"')
        # Claves ordenadas por punto de código.
        self.assertEqual(G.canonico({"á": 1, "z": 2, "A": 3}),
                         '{"A":3,"z":2,"á":1}')

    def test_canonico_rechaza_no_admisibles(self):
        for malo in (float("nan"), float("inf"), 2 ** 53, {1: "x"},
                     object(), b"bytes"):
            self.assertEqual(G.canonico(malo), "", repr(malo))
            self.assertEqual(G.checksum_canonico(malo), "")

    def test_checksum_determinista_y_sensible(self):
        a = G.checksum_canonico(_payload_completo())
        b = G.checksum_canonico(_payload_completo())
        self.assertEqual(a, b)
        self.assertEqual(len(a), 64)
        otro = _payload_completo()
        otro["sim"]["tick"] += 1
        self.assertNotEqual(a, G.checksum_canonico(otro))


class TestCodec(unittest.TestCase):
    def test_ida_y_vuelta_exacta(self):
        payload = _payload_completo()
        metadatos = {"fecha": "2026-12-25T18:30:00", "episodio": 2,
                     "nivel": 3, "secreto": False,
                     "dificultad": "verdugo",
                     "tiempo_campana_seg": 3723.456, "vida": 87.65}
        texto = G.codificar(payload, metadatos)
        sobre = json.loads(texto)
        self.assertEqual(sobre["formato"], "velo-de-ceniza-guardado")
        self.assertEqual(sobre["save_version"], 2)
        self.assertEqual(sobre["metadatos"]["dificultad"], "verdugo")
        r = G.decodificar(texto)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["motivo"], "")
        self.assertEqual(r["migrado_desde"], 0)
        self.assertEqual(r["payload"], payload)
        # Bit-exacto en los floats delicados.
        pos = r["payload"]["sim"]["jugador"]["pos"]
        self.assertEqual(_bits(pos[0]), _bits(12.345678901234567))
        self.assertEqual(_bits(r["payload"]["sim"]["enemigos"][0]
                               ["pos"][1]), _bits(1e-16))
        self.assertEqual(_bits(r["payload"]["sim"]["enemigos"][1]
                               ["pos"][0]), _bits(-0.0))
        # Float integral (40.0) viaja como entero plano: valor exacto,
        # tipo no conservado (documentado en el códec).
        self.assertEqual(r["payload"]["sim"]["jugador"]["armadura"], 40)
        self.assertEqual(r["metadatos"]["episodio"], 2)
        # Re-codificar lo decodificado reproduce el mismo archivo.
        self.assertEqual(G.codificar(r["payload"], r["metadatos"]),
                         texto)

    def test_metadatos_saneados(self):
        m = G.metadatos_normalizados(
            {"episodio": 99, "nivel": -3, "dificultad": "imposible",
             "vida": -5, "tiempo_campana_seg": float("nan"),
             "secreto": "sí", "fecha": 42})
        self.assertEqual(m, {"fecha": "", "episodio": 4, "nivel": 1,
                             "secreto": False, "dificultad": "vigia",
                             "tiempo_campana_seg": 0.0, "vida": 0.0})
        self.assertEqual(G.metadatos_normalizados(None)["vida"], 100.0)

    def test_codificar_rechaza_payload_invalido(self):
        for malo in (None, [1, 2], {"x": float("nan")},
                     {"x": 2 ** 53}, {1: "clave entera"},
                     {"x": object()}):
            self.assertEqual(G.codificar(malo), "", repr(malo))

    def test_checksum_detecta_manipulacion(self):
        texto = G.codificar(_payload_completo(), {})
        sobre = json.loads(texto)
        sobre["payload"]["sim"]["tick"] += 1
        r = G.decodificar(json.dumps(sobre))
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "checksum_no_coincide")
        # Manipular un float etiquetado también se detecta.
        sobre = json.loads(texto)
        sobre["payload"]["sim"]["jugador"]["vida"]["$f"] = \
            "000000000000f03f"
        r = G.decodificar(json.dumps(sobre))
        self.assertEqual(r["motivo"], "checksum_no_coincide")

    def test_motivos_de_rechazo(self):
        casos = [
            ("", "json_corrupto"),
            ("{esto no es json", "json_corrupto"),
            ('{"formato": "otro-juego", "save_version": 2}',
             "formato_desconocido"),
            ('[1, 2, 3]', "formato_desconocido"),
            ('{"formato": "velo-de-ceniza-guardado"}',
             "formato_desconocido"),
            ('{"formato": "velo-de-ceniza-guardado",'
             ' "save_version": 0, "payload": {}}',
             "version_no_soportada"),
            ('{"formato": "velo-de-ceniza-guardado",'
             ' "save_version": 2}', "payload_ausente"),
            ('{"formato": "velo-de-ceniza-guardado",'
             ' "save_version": 2, "payload": {}}', "checksum_ausente"),
            ('{"formato": "velo-de-ceniza-guardado",'
             ' "save_version": 2, "checksum": "00",'
             ' "payload": {"x": {"$f": "zz"}}}', "payload_invalido"),
        ]
        for texto, motivo in casos:
            r = G.decodificar(texto)
            self.assertFalse(r["ok"], texto)
            self.assertEqual(r["motivo"], motivo, texto)
            self.assertEqual(r["payload"], {})

    def test_version_futura_rechazada_con_motivo(self):
        sobre = json.loads(G.codificar(_payload_completo(), {}))
        sobre["save_version"] = 3
        r = G.decodificar(json.dumps(sobre))
        self.assertFalse(r["ok"])
        self.assertEqual(r["motivo"], "version_futura")
        self.assertEqual(r["save_version"], 3)


class TestMigracionV1(unittest.TestCase):
    def _texto_v1(self):
        return json.dumps({
            "formato": "velo-de-ceniza-guardado",
            "save_version": 1,
            "fecha": "2026-11-01T10:00:00",
            "episodio": 1, "nivel": 4, "secreto": False,
            "dificultad": "novicio", "tiempo_campana_seg": 900.5,
            "vida": 55.0,
            "payload": {
                "campana": {"episodio": 1, "nivel": 4},
                "cartas_activas": ["ojo_vigia"],
                "reliquias": ["campana_vigia"],
                "sim": {"tick": 4242, "jugador": {"vida": 55.0}},
            },
        })

    def test_v1_migra_sin_inventar_progreso(self):
        r = G.decodificar(self._texto_v1())
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["migrado_desde"], 1)
        self.assertEqual(r["save_version"], 2)
        self.assertEqual(r["metadatos"]["episodio"], 1)
        self.assertEqual(r["metadatos"]["nivel"], 4)
        self.assertEqual(r["metadatos"]["dificultad"], "novicio")
        self.assertEqual(r["payload"]["progresion"],
                         {"cartas_activas": ["ojo_vigia"],
                          "reliquias": ["campana_vigia"]})
        self.assertNotIn("cartas_activas", r["payload"])
        self.assertEqual(r["payload"]["secretos_encontrados"], [])
        self.assertEqual(r["payload"]["sim"]["tick"], 4242)
        # Lo migrado se re-guarda como v2 válido con checksum.
        texto2 = G.codificar(r["payload"], r["metadatos"])
        r2 = G.decodificar(texto2)
        self.assertTrue(r2["ok"])
        self.assertEqual(r2["migrado_desde"], 0)
        self.assertEqual(r2["payload"], r["payload"])

    def test_v1_sin_progresion_rellena_vacio(self):
        sobre = {"formato": "velo-de-ceniza-guardado", "save_version": 1,
                 "payload": {"sim": {"tick": 1}}}
        r = G.decodificar(json.dumps(sobre))
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["payload"]["progresion"],
                         {"cartas_activas": [], "reliquias": []})
        self.assertEqual(r["metadatos"]["dificultad"], "vigia")
        self.assertEqual(G.migrar_v1_a_v2({"formato": "x"}), {})


class TestGestorRanuras(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        raiz = Path(self.tmp.name)
        self.gestor = G.GestorGuardado(raiz / "saves",
                                       raiz / "settings.cfg")

    def tearDown(self):
        self.tmp.cleanup()

    def test_guardar_cargar_listar_borrar(self):
        payload = _payload_completo()
        r = self.gestor.guardar("ranura_1", payload,
                                {"episodio": 2, "nivel": 3,
                                 "dificultad": "verdugo", "vida": 87.65})
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["metadatos"]["fecha"])  # sellada
        carga = self.gestor.cargar("ranura_1")
        self.assertTrue(carga["ok"])
        self.assertEqual(carga["origen"], "principal")
        self.assertEqual(carga["payload"], payload)

        lista = self.gestor.listar_ranuras()
        self.assertEqual([e["ranura"] for e in lista],
                         ["ranura_1", "ranura_2", "ranura_3",
                          "autoguardado"])
        self.assertEqual(lista[0]["estado"], "ok")
        self.assertEqual(lista[0]["metadatos"]["episodio"], 2)
        self.assertNotIn("payload", lista[0])
        self.assertEqual(lista[1]["estado"], "vacia")
        self.assertTrue(lista[3]["es_autoguardado"])

        # Borrar exige confirmación delegada a la UI.
        r = self.gestor.borrar("ranura_1")
        self.assertEqual(r["motivo"], "confirmacion_requerida")
        self.assertTrue(self.gestor.cargar("ranura_1")["ok"])
        r = self.gestor.borrar("ranura_1", confirmado=True)
        self.assertTrue(r["ok"])
        self.assertEqual(self.gestor.cargar("ranura_1")["motivo"],
                         "sin_guardado")
        self.assertEqual(self.gestor.borrar("ranura_1", True)["motivo"],
                         "sin_guardado")

    def test_autoguardado_y_ranura_invalida(self):
        self.assertTrue(self.gestor.autoguardar(
            _payload_completo(), {})["ok"])
        self.assertTrue(self.gestor.cargar("autoguardado")["ok"])
        self.assertEqual(self.gestor.guardar("ranura_9", {})["motivo"],
                         "ranura_invalida")
        self.assertEqual(self.gestor.cargar("ranura_9")["motivo"],
                         "ranura_invalida")
        self.assertEqual(
            self.gestor.guardar("ranura_2", {"x": float("inf")})["motivo"],
            "payload_invalido")

    def test_respaldo_recupera_tras_corrupcion(self):
        primero = _payload_completo()
        segundo = _payload_completo()
        segundo["sim"]["tick"] = 111
        self.gestor.guardar("ranura_2", primero, {"nivel": 2})
        self.gestor.guardar("ranura_2", segundo, {"nivel": 3})
        ruta = Path(self.tmp.name) / "saves" / "ranura_2.json"
        self.assertTrue(Path(str(ruta) + ".bak").exists())
        self.assertFalse(Path(str(ruta) + ".tmp").exists())
        # Corrupción del principal: se anuncia y se carga el respaldo.
        ruta.write_text("{corrupto", encoding="utf-8")
        lista = {e["ranura"]: e for e in self.gestor.listar_ranuras()}
        self.assertEqual(lista["ranura_2"]["estado"], "recuperable")
        self.assertEqual(lista["ranura_2"]["motivo"], "json_corrupto")
        self.assertEqual(lista["ranura_2"]["metadatos"]["nivel"], 2)
        carga = self.gestor.cargar("ranura_2")
        self.assertTrue(carga["ok"])
        self.assertEqual(carga["origen"], "respaldo")
        self.assertEqual(carga["motivo_principal"], "json_corrupto")
        self.assertEqual(carga["payload"], primero)
        # Manipulación con checksum roto también cae al respaldo.
        self.gestor.guardar("ranura_2", segundo, {"nivel": 3})
        sobre = json.loads(ruta.read_text(encoding="utf-8"))
        sobre["payload"]["sim"]["tick"] = 999
        ruta.write_text(json.dumps(sobre), encoding="utf-8")
        carga = self.gestor.cargar("ranura_2")
        self.assertTrue(carga["ok"])
        self.assertEqual(carga["origen"], "respaldo")
        self.assertEqual(carga["motivo_principal"],
                         "checksum_no_coincide")
        # Ambos corruptos: rechazo con motivo, sin inventar datos.
        Path(str(ruta) + ".bak").write_text("basura", encoding="utf-8")
        carga = self.gestor.cargar("ranura_2")
        self.assertFalse(carga["ok"])
        self.assertEqual(carga["motivo"], "checksum_no_coincide")
        self.assertEqual(carga["payload"], {})


class TestPerfil(unittest.TestCase):
    def test_perfil_inicial_y_desbloqueos(self):
        p = G.perfil_inicial()
        self.assertEqual(p["episodios_desbloqueados"], [1])
        self.assertEqual(p["niveles_desbloqueados"], ["e1m1"])
        self.assertFalse(p["corona_desbloqueada"])
        p = G.registrar_nivel_completado(p, 1, 1, "vigia")
        self.assertIn("e1m2", p["niveles_desbloqueados"])
        self.assertIn("e1m1", p["niveles_completados"])
        p = G.registrar_nivel_completado(p, 1, 5, "vigia")
        self.assertIn(2, p["episodios_desbloqueados"])
        self.assertIn("e2m1", p["niveles_desbloqueados"])
        # Inválidos no cambian nada (salvo normalizar).
        self.assertEqual(G.registrar_nivel_completado(p, 9, 1), p)
        self.assertEqual(G.registrar_nivel_completado(p, 1, 0), p)

    def test_corona_solo_tras_verdugo(self):
        for dificultad in ("novicio", "vigia", "corona"):
            p = G.registrar_nivel_completado(G.perfil_inicial(), 4, 5,
                                             dificultad)
            self.assertIn(dificultad, p["campana_completada_en"])
            self.assertFalse(p["corona_desbloqueada"], dificultad)
            self.assertFalse(G.dificultad_disponible(p, "corona"))
        p = G.registrar_nivel_completado(G.perfil_inicial(), 4, 5,
                                         "verdugo")
        self.assertTrue(p["corona_desbloqueada"])
        self.assertTrue(G.dificultad_disponible(p, "corona"))
        self.assertTrue(G.dificultad_disponible(p, "novicio"))
        self.assertFalse(G.dificultad_disponible(p, "imposible"))
        # Perfil manipulado: corona sin verdugo se corrige.
        falso = G.perfil_inicial()
        falso["corona_desbloqueada"] = True
        self.assertFalse(G.normalizar_perfil(falso)["corona_desbloqueada"])

    def test_secretos_reliquias_estadisticas(self):
        p = G.perfil_inicial()
        p = G.registrar_secreto_encontrado(p, 2)
        p = G.registrar_secreto_encontrado(p, 2)
        p = G.registrar_secreto_encontrado(p, 9)
        self.assertEqual(p["secretos_encontrados"], ["e2secreto"])
        p = G.registrar_reliquia_campana(p, "filo_ceniza")
        p = G.registrar_reliquia_campana(p, "reliquia_inventada")
        self.assertEqual(p["reliquias_campana"], ["filo_ceniza"])
        p = G.registrar_estadisticas(
            p, {"tiempo_total_seg": 61.5, "muertes": 2,
                "enemigos_eliminados": 30, "muertes_extra": 99,
                "disparos": -4})
        self.assertEqual(p["estadisticas"]["tiempo_total_seg"], 61.5)
        self.assertEqual(p["estadisticas"]["muertes"], 2)
        self.assertEqual(p["estadisticas"]["disparos"], 0)

    def test_normalizar_perfil_basura(self):
        p = G.normalizar_perfil({
            "episodios_desbloqueados": [3, 3, 99, "x"],
            "niveles_desbloqueados": ["e3m2", "e9m9"],
            "reliquias_campana": ["ojo_explorador", "nada"],
            "ultima_dificultad": "corona",
            "estadisticas": {"muertes": -1, "tiempo_total_seg": "x"},
        })
        self.assertEqual(p["episodios_desbloqueados"], [1, 3])
        self.assertEqual(p["niveles_desbloqueados"], ["e1m1", "e3m2"])
        self.assertEqual(p["reliquias_campana"], ["ojo_explorador"])
        self.assertEqual(p["estadisticas"]["muertes"], 0)
        self.assertEqual(G.normalizar_perfil(None), G.perfil_inicial())
        self.assertEqual(G.normalizar_perfil("basura"),
                         G.perfil_inicial())

    def test_perfil_persistente_con_respaldo(self):
        with tempfile.TemporaryDirectory() as tmp:
            gestor = G.GestorGuardado(Path(tmp) / "saves",
                                      Path(tmp) / "settings.cfg")
            r = gestor.cargar_perfil()
            self.assertTrue(r["ok"])
            self.assertEqual(r["origen"], "nuevo")
            r = gestor.registrar_nivel_completado(4, 5, "verdugo")
            self.assertTrue(r["ok"])
            self.assertTrue(r["corona_recien_desbloqueada"])
            r = gestor.registrar_nivel_completado(4, 5, "verdugo")
            self.assertFalse(r["corona_recien_desbloqueada"])
            gestor.registrar_secreto_encontrado(1)
            gestor.registrar_reliquia_campana("corazon_piedra")
            gestor.registrar_estadisticas({"muertes": 3})
            # Otro gestor sobre el mismo directorio ve el perfil.
            otro = G.GestorGuardado(Path(tmp) / "saves",
                                    Path(tmp) / "settings.cfg")
            r = otro.cargar_perfil()
            self.assertEqual(r["origen"], "principal")
            self.assertTrue(r["perfil"]["corona_desbloqueada"])
            self.assertEqual(r["perfil"]["secretos_encontrados"],
                             ["e1secreto"])
            self.assertEqual(r["perfil"]["estadisticas"]["muertes"], 3)
            # Principal corrupto -> respaldo anunciable.
            ruta = Path(tmp) / "saves" / "perfil.json"
            ruta.write_text("{}", encoding="utf-8")
            r = otro.cargar_perfil()
            self.assertTrue(r["ok"])
            self.assertEqual(r["origen"], "respaldo")
            self.assertEqual(r["motivo"], "formato_desconocido")
            # Ambos corruptos -> inicial con ok=False, sin inventar.
            Path(str(ruta) + ".bak").write_text("x", encoding="utf-8")
            r = otro.cargar_perfil()
            self.assertFalse(r["ok"])
            self.assertEqual(r["perfil"], G.perfil_inicial())


class TestAjustes(unittest.TestCase):
    def test_defaults_y_saneado(self):
        d = G.ajustes_por_defecto()
        self.assertEqual(d["volumen_musica"], 0.8)
        self.assertEqual(d["calidad"], "alta")
        self.assertTrue(d["bobbing"])
        a = G.normalizar_ajustes({
            "volumen_musica": 7.5, "volumen_efectos": -2,
            "sensibilidad_raton": 0.0, "escala_ui": 99,
            "sacudida_camara": float("nan"), "invertir_y": "sí",
            "silencio_general": True, "calidad": "extrema",
            "clave_rara": 1,
        })
        self.assertEqual(a["volumen_musica"], 1.0)
        self.assertEqual(a["volumen_efectos"], 0.0)
        self.assertEqual(a["sensibilidad_raton"], 0.1)
        self.assertEqual(a["escala_ui"], 1.5)
        self.assertEqual(a["sacudida_camara"], 1.0)
        self.assertFalse(a["invertir_y"])
        self.assertTrue(a["silencio_general"])
        self.assertEqual(a["calidad"], "alta")
        self.assertNotIn("clave_rara", a)
        self.assertEqual(G.normalizar_ajustes(None), d)
        self.assertEqual(G.normalizar_ajustes(
            {"calidad": "ultra"})["calidad"], "ultra")

    def test_ajustes_persistentes_cfg(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta_cfg = Path(tmp) / "settings.cfg"
            gestor = G.GestorGuardado(Path(tmp) / "saves", ruta_cfg)
            r = gestor.cargar_ajustes()
            self.assertTrue(r["ok"])
            self.assertEqual(r["origen"], "defecto")
            ajustes = dict(G.ajustes_por_defecto(),
                           volumen_musica=0.25, invertir_y=True,
                           bobbing=False, calidad="media",
                           sensibilidad_raton=1.75)
            r = gestor.guardar_ajustes(ajustes)
            self.assertTrue(r["ok"])
            texto = ruta_cfg.read_text(encoding="utf-8")
            self.assertIn("[audio]", texto)
            self.assertIn("volumen_musica=0.25", texto)
            self.assertIn('calidad="media"', texto)
            otro = G.GestorGuardado(Path(tmp) / "saves", ruta_cfg)
            r = otro.cargar_ajustes()
            self.assertEqual(r["origen"], "archivo")
            self.assertEqual(r["ajustes"], G.normalizar_ajustes(ajustes))
            # cfg corrupto -> defaults con motivo, el juego sigue.
            ruta_cfg.write_text("esto no es un cfg", encoding="utf-8")
            r = otro.cargar_ajustes()
            self.assertFalse(r["ok"])
            self.assertEqual(r["motivo"], "ajustes_corruptos")
            self.assertEqual(r["ajustes"], G.ajustes_por_defecto())
            # Valores fuera de rango en el archivo se sanean al cargar.
            ruta_cfg.write_text(
                "[audio]\nvolumen_musica=42.0\n"
                "[rendimiento]\ncalidad=\"baja\"\n", encoding="utf-8")
            r = otro.cargar_ajustes()
            self.assertTrue(r["ok"])
            self.assertEqual(r["ajustes"]["volumen_musica"], 1.0)
            self.assertEqual(r["ajustes"]["calidad"], "baja")


if __name__ == "__main__":
    unittest.main()
