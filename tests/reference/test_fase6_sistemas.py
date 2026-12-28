#!/usr/bin/env python3
"""Fase 6 (QA de sistemas): fuzzing de invariantes reducido,
analisis anti soft-lock de los 24 niveles y, con
QA_FASE6_CAMPANA=1, la campana completa guionizada
E1M1->E4M5 + 4 secretos en Vigia/Verdugo/Corona.

La herramienta completa (tablas de balance, fuzzing grande,
JSON de resultados) es tools/qa_fase6_sistemas.py; este test
ejecuta la misma logica en tamano de suite. Ver
docs/qa-fase6-sistemas.md.
"""
import os
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(RAIZ, 'tools'))
sys.path.insert(0, os.path.join(RAIZ, 'tests', 'reference'))
import qa_fase6_sistemas as QA  # noqa: E402
import velo_guardado as G  # noqa: E402


class TestSoftlock(unittest.TestCase):
    def test_24_niveles_sin_softlock(self):
        datos = QA.analisis_softlock()
        self.assertEqual(datos['violaciones'], [])
        self.assertEqual(len(datos['detalle']), 24)
        for nombre, detalle in datos['detalle'].items():
            self.assertGreaterEqual(detalle['secretos'], 2, nombre)


class TestMoverCirculoSinTunel(unittest.TestCase):
    def test_delta_grande_no_cruza_pared(self):
        # Regresion fuzz Fase 6 (e1m3, semilla 22261231): la
        # separacion enemigo/jugador empujaba un acolito a traves
        # de la pared norte de la sala inicial y quedaba en
        # (9.34, 8.35), fuera de todo sector.
        sim = QA.C.CombateSim(QA.cargar('e1m3'), 1, 'vigia')
        for delta in ((0.0, 0.7), (0.0, 1.4), (0.3, 0.7)):
            pos = sim.mundo.mover_circulo(
                (9.34, 7.65), delta, 0.35, 0.0, True)
            self.assertLessEqual(pos[1], 7.65 + 1e-9, delta)
            self.assertGreaterEqual(sim.mundo.sector_en(pos), 0,
                                    delta)


class TestSnapshotSecretoCercano(unittest.TestCase):
    def test_aviso_secreto_sobrevive_guardado(self):
        # Regresion fuzz Fase 6 (e2m2, semilla 26261243): el
        # enfriamiento del aviso secreto_cercano no estaba en el
        # snapshot y al cargar se re-emitia el evento.
        sim = QA.C.CombateSim(QA.cargar('e2m2'), 7, 'verdugo')
        sim._secreto_ultimo_aviso = {17: 123}
        snap = sim.estado_guardable()
        self.assertEqual(snap['secreto_ultimo_aviso'], {'17': 123})
        sim2 = QA.C.CombateSim(QA.cargar('e2m2'), 999, 'verdugo')
        self.assertTrue(sim2.restaurar_estado(snap))
        self.assertEqual(sim2._secreto_ultimo_aviso, {17: 123})
        self.assertEqual(G.canonico(sim2.estado_guardable()),
                         G.canonico(snap))


class TestSnapshotAceite(unittest.TestCase):
    def test_aceite_fraccionario_sobrevive_guardado(self):
        # Regresion fuzz Fase 6 (e4m4, semilla 62261351): al
        # restaurar se truncaba la municion a entero y el aceite
        # continuo (44.75) volvia como 44.
        sim = QA.C.CombateSim(QA.cargar('e4m4'), 7, 'corona')
        sim.municion['aceite'] = 44.75
        snap = sim.estado_guardable()
        sim2 = QA.C.CombateSim(QA.cargar('e4m4'), 999, 'corona')
        self.assertTrue(sim2.restaurar_estado(snap))
        self.assertEqual(sim2.municion['aceite'], 44.75)
        self.assertEqual(G.canonico(sim2.estado_guardable()),
                         G.canonico(snap))


class TestFuzzReducido(unittest.TestCase):
    def test_fuzz_invariantes_determinismo_guardado(self):
        datos = QA.fuzz(partidas=24, ticks=900, verbose=False)
        self.assertEqual(datos['violaciones'], [])
        self.assertEqual(datos['partidas'], 24)
        self.assertEqual(datos['ticks'], 24 * 900)
        self.assertGreater(datos['invariantes'], 100000)
        self.assertGreaterEqual(datos['guardados'], 4)
        self.assertGreaterEqual(datos['determinismo'], 2)


class TestFlujoCampana(unittest.TestCase):
    def test_objetivos_y_semillas_cubren_24_niveles(self):
        self.assertEqual(sorted(QA.OBJ), sorted(QA.NIVELES))
        # formula de main.gd: E1M1 vigia y secreto tras E1M1
        self.assertEqual(QA.semilla_nivel(1, 0, False, 'vigia'),
                         20261224 + 100003 + 17)
        self.assertEqual(QA.semilla_nivel(1, 0, True, 'vigia'),
                         20261224 + 100003 + 7001 + 17)
        self.assertEqual(QA.ORIGEN_SECRETO,
                         {1: 0, 2: 1, 3: 1, 4: 1})

    def test_corona_solo_tras_verdugo(self):
        perfil = G.perfil_inicial()
        self.assertFalse(G.dificultad_disponible(perfil, 'corona'))
        perfil = G.registrar_fin_campana(perfil, 'vigia')
        self.assertFalse(G.dificultad_disponible(perfil, 'corona'))
        perfil = G.registrar_fin_campana(perfil, 'verdugo')
        self.assertTrue(G.dificultad_disponible(perfil, 'corona'))


@unittest.skipUnless(os.environ.get('QA_FASE6_CAMPANA'),
                     'campana completa: QA_FASE6_CAMPANA=1')
class TestCampanaCompleta(unittest.TestCase):
    def test_vigia_verdugo_corona(self):
        perfil = G.perfil_inicial()
        for dificultad in ('vigia', 'verdugo', 'corona'):
            if dificultad == 'corona':
                self.assertTrue(
                    G.dificultad_disponible(perfil, 'corona'))
            datos, perfil = QA.jugar_campana(
                dificultad, perfil, verbose=False)
            self.assertTrue(datos['completada'], dificultad)
            ok = [n for n in datos['niveles'] if n['completado']]
            self.assertEqual(len(ok), 24, dificultad)
            for n in ok:
                if n['jefe']:
                    self.assertFalse(n['jefe']['vivo'],
                                     n['nivel'])
            secretos = [n for n in ok if n['salida_secreta']]
            self.assertEqual(len(secretos), 4, dificultad)


if __name__ == '__main__':
    unittest.main()
