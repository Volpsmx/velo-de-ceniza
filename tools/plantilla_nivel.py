#!/usr/bin/env python3
"""Genera un nivel plantilla mínimo y válido para empezar a autorar.

Uso: python3 tools/plantilla_nivel.py assets/levels/e1m2.json

La plantilla trae dos salas unidas por una puerta, un acólito, vida,
cartuchos y salida. Edítala con tools/nivel_builder.py (sectores como
polígonos CCW) o a mano en JSON, y valida siempre con
tools/validar_nivel.py antes de jugar. Guía completa en
docs/11-autoria-niveles.md.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nivel_builder import construir_nivel, escribir_nivel  # noqa: E402
from autoria_e1m1 import sector  # noqa: E402

SECTORES = [
    sector("entrada", [(0, 0), (8, 0), (8, 3), (8, 5), (8, 8), (0, 8)],
           0.0, 4.5, "suelo_losa", "techo_boveda", 180,
           "piedra_catedral"),
    sector("puerta", [(8, 3), (9.2, 3), (9.2, 5), (8, 5)],
           0.0, 3.4, "suelo_losa", "techo_boveda", 140, "puerta_piedra",
           especial="puerta"),
    sector("sala", [(9.2, 0), (18, 0), (18, 8), (9.2, 8), (9.2, 5),
                    (9.2, 3)],
           0.0, 5.0, "suelo_ceniza", "techo_boveda", 165, "muro_oscuro"),
]
REGLAS = {
    frozenset(("entrada", "puerta")): {"especial": "puerta"},
    frozenset(("puerta", "sala")): {"especial": "puerta"},
}
REGLAS_ARISTA = {
    ("sala", (18.0, 3.0), (18.0, 5.0)): {"especial": "salida",
                                         "tex_media": "vitral_luz"},
}
# la pared este de la sala necesita los vértices de la salida
SECTORES[2]["poli"] = [(9.2, 0), (18, 0), (18, 3), (18, 5), (18, 8),
                       (9.2, 8), (9.2, 5), (9.2, 3)]
COSAS = [
    ("inicio_jugador", [2, 4], 0),
    ("municion_cartuchos", [2, 6], 0),
    ("enemigo_acolito", [15, 4], 180),
    ("vida", [16, 7], 0),
    ("antorcha", [1, 7], 0), ("antorcha", [17, 1], 0),
]


def construir():
    return construir_nivel("Plantilla", 1, 2, False, SECTORES, COSAS,
                           REGLAS, REGLAS_ARISTA)


if __name__ == "__main__":
    destino = sys.argv[1] if len(sys.argv) > 1 else \
        "assets/levels/plantilla.json"
    escribir_nivel(construir(), destino)
    print("valida con: python3 tools/validar_nivel.py", destino)
