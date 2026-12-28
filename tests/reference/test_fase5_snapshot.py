"""Prueba reina Fase 5: guardar en mitad de nivel + cargar +
seguir = estado exacto como sin guardar, con el códec real
(velo_guardado) de por medio. Niveles: e1m1 (puertas/secretos),
e3m5 (jefe con escudo de cristales) y e4m5 (Vharok en vuelo)."""
import copy
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import velo_reference as V
import velo_combate as C
import velo_guardado as G

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))


def cargar(nombre):
    with open(os.path.join(RAIZ, "assets", "levels",
                           nombre + ".json")) as f:
        nivel = json.load(f)
    return V.compilar_nivel(V.cargar_nivel(nivel))


def entrada(tick):
    # Entrada determinista variada: avanzar, girar, disparar a
    # ráfagas, usar y cambiar de arma de vez en cuando.
    return {"adelante": 1.0 if tick % 240 < 180 else -0.5,
            "lateral": 0.4 if tick % 120 < 60 else -0.4,
            "yaw": (tick % 720) / 720.0 * 6.283185307179586,
            "pitch": 0.0, "saltar": tick % 300 == 0,
            "usar": tick % 90 == 0,
            "disparar": tick % 50 < 25,
            "recargar": tick % 400 == 0,
            "cambiar_a": "escopeta" if tick == 500 else ""}


class TestPruebaReina(unittest.TestCase):
    def _reina(self, nombre, ticks_antes, ticks_despues):
        compilado = cargar(nombre)
        sim = C.CombateSim(compilado, 20261224, "vigia")
        for t in range(ticks_antes):
            sim.tick(entrada(t))
        payload = {"snapshot": sim.estado_guardable(),
                   "campana": {"episodio": 1, "indice": 0}}
        texto = G.codificar(payload, {"episodio": 1, "nivel": 1})
        self.assertTrue(texto)
        dec = G.decodificar(texto)
        self.assertTrue(dec["ok"], dec)
        sim2 = C.CombateSim(compilado, 999, "vigia")
        self.assertTrue(sim2.restaurar_estado(
            dec["payload"]["snapshot"]))
        # El snapshot restaurado se re-exporta idéntico.
        self.assertEqual(
            G.canonico(sim2.estado_guardable()),
            G.canonico(payload["snapshot"]))
        for t in range(ticks_antes, ticks_antes + ticks_despues):
            e1 = sim.tick(entrada(t))
            e2 = sim2.tick(entrada(t))
            self.assertEqual(
                [(e["tipo"]) for e in e1],
                [(e["tipo"]) for e in e2],
                "eventos divergen en tick %d de %s" % (t, nombre))
        self.assertEqual(sim.estado_resumen(),
                         sim2.estado_resumen(), nombre)
        self.assertEqual(
            G.canonico(sim.estado_guardable()),
            G.canonico(sim2.estado_guardable()), nombre)

    def test_reina_e1m1(self):
        self._reina("e1m1", 900, 900)

    def test_reina_e3m5_jefe_escudo(self):
        self._reina("e3m5", 1200, 900)

    def test_reina_e4m5_vharok(self):
        self._reina("e4m5", 1200, 900)

    def test_snapshot_version_rechazada(self):
        compilado = cargar("e1m1")
        sim = C.CombateSim(compilado, 1, "vigia")
        datos = copy.deepcopy(sim.estado_guardable())
        datos["version_snapshot"] = 99
        self.assertFalse(sim.restaurar_estado(datos))


if __name__ == "__main__":
    unittest.main(verbosity=2)
