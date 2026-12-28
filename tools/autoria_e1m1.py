#!/usr/bin/env python3
"""Autoría de E1M1 — La Catedral Hundida (Fase 3).

Primer nivel completo de campaña: entrada con primer acólito, pasillo
con luz parpadeante, puerta que cierra tras cruzar, nave central con
pilares y emboscada, ala este tras puerta con la cámara del sigilo
de brasa bajo techo trampa, pared secreta al oeste (incensario y
armadura de placas), puerta de sigilo al norte, ascensor a la
galería, plataforma sobre foso de ceniza que daña hacia la cámara
con salida secreta, teletransporte de atajo a la entrada, interruptor
que abre la puerta remota y sala de salida guardada por un centinela.

Uso: python3 tools/autoria_e1m1.py
Escribe assets/levels/e1m1.json. Validar con tools/validar_nivel.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nivel_builder import construir_nivel, escribir_nivel  # noqa: E402


def sector(nombre, poli, suelo, techo, tex_suelo, tex_techo, luz,
           tex_pared, especial="", tag=0, **extra):
    s = {"nombre": nombre, "poli": poli, "suelo": suelo,
         "techo": techo, "tex_suelo": tex_suelo, "tex_techo": tex_techo,
         "luz": luz, "tex_pared": tex_pared, "especial": especial,
         "tag": tag}
    s.update(extra)
    return s


SECTORES = [
    sector("entrada", [(0, 0), (10, 0), (10, 8), (7, 8), (3, 8), (0, 8)],
           0.0, 5.0, "suelo_losa", "techo_boveda", 180,
           "piedra_catedral", tag=9),
    sector("pasillo", [(3, 8), (7, 8), (7, 12), (3, 12)],
           0.0, 3.6, "suelo_losa", "techo_boveda", 140,
           "piedra_catedral", especial="luz_parpadeante"),
    sector("puerta_nave", [(3, 12), (7, 12), (7, 13.2), (3, 13.2)],
           0.0, 3.4, "suelo_losa", "techo_boveda", 140, "puerta_piedra",
           especial="puerta"),
    sector("nave", [(-8, 13.2), (3, 13.2), (7, 13.2), (18, 13.2),
                    (18, 17), (18, 19), (18, 26), (7, 26), (3, 26),
                    (-8, 26), (-8, 19), (-8, 17)],
           0.0, 7.0, "suelo_ceniza", "techo_boveda", 165, "muro_oscuro"),
    sector("pilar_so", [(-4, 17), (-3, 17), (-3, 18), (-4, 18)],
           6.9, 7.0, "muro_oscuro", "techo_boveda", 110, "muro_oscuro"),
    sector("pilar_se", [(13, 17), (14, 17), (14, 18), (13, 18)],
           6.9, 7.0, "muro_oscuro", "techo_boveda", 110, "muro_oscuro"),
    sector("pilar_no", [(-4, 21), (-3, 21), (-3, 22), (-4, 22)],
           6.9, 7.0, "muro_oscuro", "techo_boveda", 110, "muro_oscuro"),
    sector("pilar_ne", [(13, 21), (14, 21), (14, 22), (13, 22)],
           6.9, 7.0, "muro_oscuro", "techo_boveda", 110, "muro_oscuro"),
    sector("puerta_este", [(18, 17), (19.2, 17), (19.2, 19), (18, 19)],
           0.0, 3.4, "suelo_losa", "techo_boveda", 140, "puerta_piedra",
           especial="puerta"),
    sector("ala_este", [(19.2, 13.2), (28, 13.2), (28, 20), (26, 20),
                        (24, 20), (22, 20), (22, 26), (19.2, 26),
                        (19.2, 19), (19.2, 17)],
           0.0, 5.5, "marmol_agrietado", "techo_boveda", 150,
           "marmol_agrietado"),
    sector("camara_sigilo", [(22, 20), (24, 20), (26, 20), (28, 20),
                             (28, 26), (22, 26)],
           0.0, 5.5, "marmol_agrietado", "techo_boveda", 170,
           "runas_sigilo", especial="luz_pulsante", tag=7,
           techo_min=0.2),
    sector("secreto_oeste", [(-18, 14), (-10, 14), (-10, 17), (-8, 17),
                             (-8, 19), (-10, 19), (-10, 24), (-18, 24)],
           0.0, 4.5, "suelo_losa", "techo_boveda", 120, "muro_oscuro",
           especial="secreto"),
    sector("puerta_sigilo", [(3, 26), (7, 26), (7, 27.2), (3, 27.2)],
           0.0, 3.6, "suelo_losa", "techo_boveda", 150, "puerta_piedra",
           especial="puerta"),
    sector("sala_ascensor", [(0, 27.2), (3, 27.2), (7, 27.2), (10, 27.2),
                             (10, 34), (7, 34), (7, 30), (3, 30),
                             (3, 34), (0, 34)],
           0.0, 8.0, "suelo_losa", "techo_boveda", 160,
           "piedra_catedral"),
    sector("ascensor", [(3, 30), (7, 30), (7, 34), (3, 34)],
           0.0, 8.0, "hierro_herrajes", "techo_boveda", 150,
           "hierro_herrajes", tag=3, suelo_min=0.0, suelo_max=3.0),
    sector("galeria", [(0, 34), (3, 34), (7, 34), (10, 34), (10, 36),
                       (10, 38), (10, 40), (7, 40), (3, 40), (2, 40),
                       (1, 40), (0, 40), (0, 38), (0, 36)],
           3.0, 8.0, "suelo_losa", "techo_boveda", 170,
           "piedra_catedral"),
    sector("foso_sur", [(-10, 34), (0, 34), (0, 36), (-10, 36)],
           1.4, 8.0, "suelo_ceniza", "techo_boveda", 110, "muro_oscuro",
           especial="dano_10"),
    sector("plataforma", [(-10, 36), (0, 36), (0, 38), (-10, 38)],
           1.9, 8.0, "hierro_herrajes", "techo_boveda", 140,
           "hierro_herrajes", tag=5, suelo_min=1.9, suelo_max=2.6),
    sector("foso_norte", [(-10, 38), (0, 38), (0, 40), (-10, 40)],
           1.4, 8.0, "suelo_ceniza", "techo_boveda", 110, "muro_oscuro",
           especial="dano_10"),
    sector("camara_secreta", [(-16, 34), (-10, 34), (-10, 36),
                              (-10, 38), (-10, 40), (-16, 40),
                              (-16, 38), (-16, 36)],
           3.0, 6.0, "marmol_agrietado", "techo_boveda", 130,
           "marmol_agrietado", especial="secreto"),
    sector("alcoba_tele", [(10, 36), (11.5, 36), (11.5, 38), (10, 38)],
           3.0, 8.0, "suelo_losa", "techo_boveda", 150, "runas_sigilo"),
    sector("puerta_remota", [(3, 40), (7, 40), (7, 41.2), (3, 41.2)],
           3.0, 6.4, "suelo_losa", "techo_boveda", 150, "puerta_piedra",
           especial="puerta", tag=4),
    sector("sala_salida", [(0, 41.2), (3, 41.2), (7, 41.2), (10, 41.2),
                           (10, 48), (6, 48), (4, 48), (0, 48)],
           3.0, 8.0, "suelo_losa", "techo_boveda", 185,
           "piedra_catedral"),
]

REGLAS = {
    frozenset(("pasillo", "puerta_nave")): {"especial": "puerta_cierre"},
    frozenset(("puerta_nave", "nave")): {"especial": "puerta_cierre"},
    frozenset(("nave", "puerta_este")): {"especial": "puerta"},
    frozenset(("puerta_este", "ala_este")): {"especial": "puerta"},
    frozenset(("nave", "secreto_oeste")): {
        "especial": "pared_secreta", "banderas": ["secreta"],
        "tex_media": "muro_oscuro"},
    frozenset(("nave", "puerta_sigilo")): {
        "especial": "puerta_sigilo", "tag": 1,
        "tex_media_por_sector": {"nave": "runas_sigilo"}},
    frozenset(("puerta_sigilo", "sala_ascensor")): {"especial": "puerta"},
    frozenset(("sala_ascensor", "ascensor")): {
        "especial": "ascensor", "tag": 3},
    frozenset(("ascensor", "galeria")): {"especial": "ascensor",
                                         "tag": 3},
    frozenset(("galeria", "alcoba_tele")): {
        "especial": "teletransporte", "tag": 9},
}
REGLAS_ARISTA = {
    (frozenset(("ala_este", "camara_sigilo")), (24.0, 20.0),
     (26.0, 20.0)): {"especial": "techo_trampa", "tag": 7},
    # el resto de la cámara solo se ve, no se cruza: la única entrada
    # es el segmento de la trampa
    (frozenset(("ala_este", "camara_sigilo")), (22.0, 20.0),
     (24.0, 20.0)): {"banderas": ["bloquea_paso"],
                     "tex_media": "marmol_agrietado"},
    (frozenset(("ala_este", "camara_sigilo")), (26.0, 20.0),
     (28.0, 20.0)): {"banderas": ["bloquea_paso"],
                     "tex_media": "marmol_agrietado"},
    (frozenset(("ala_este", "camara_sigilo")), (22.0, 20.0),
     (22.0, 26.0)): {"banderas": ["bloquea_paso"],
                     "tex_media": "marmol_agrietado"},
    (frozenset(("galeria", "plataforma")), (0.0, 36.0),
     (0.0, 38.0)): {"especial": "plataforma", "tag": 5},
    ("galeria", (1.0, 40.0), (2.0, 40.0)): {
        "especial": "interruptor", "tag": 4,
        "tex_media": "runas_sigilo"},
    ("sala_salida", (4.0, 48.0), (6.0, 48.0)): {
        "especial": "salida", "tex_media": "vitral_luz"},
    ("camara_secreta", (-16.0, 36.0), (-16.0, 38.0)): {
        "especial": "salida_secreta", "tex_media": "vitral_luz"},
}

COSAS = [
    ("inicio_jugador", [5, 2], 90),
    ("destino_teletransporte", [5, 5], 90),
    ("enemigo_acolito", [5, 6.8], 270),
    ("municion_cartuchos", [8, 4], 0), ("vida", [2, 4], 0),
    ("antorcha", [1, 7], 0), ("antorcha", [9, 7], 0),
    ("antorcha", [5, 10], 0),
    # nave central: emboscada y ballesta
    ("enemigo_brumol", [-4, 23], 270), ("enemigo_brumol", [13, 23], 270),
    ("enemigo_sombraulla", [5, 24], 270),
    ("enemigo_acolito", [-6, 15], 45), ("enemigo_acolito", [16, 15], 135),
    ("arma_ballesta", [0, 15], 0), ("municion_virotes", [1.5, 15], 0),
    ("armadura_cuero", [10, 15], 0), ("vida", [5, 20], 0),
    ("municion_cartuchos", [-6, 24], 0),
    ("antorcha", [-7, 25], 0), ("antorcha", [17, 25], 0),
    # ala este y cámara del sigilo
    ("enemigo_brumol", [24, 16], 180),
    ("enemigo_acolito", [26, 18], 180),
    ("arma_cetro", [26, 14.5], 0), ("municion_cristales", [24.5, 14.5], 0),
    ("vida", [20.5, 24.5], 0),
    ("enemigo_sombraulla", [23.5, 24], 270),
    ("sigilo_brasa", [26.5, 24], 0), ("antorcha", [27, 21], 0),
    # secreto oeste
    ("enemigo_sombraulla", [-14, 19], 0),
    ("arma_incensario", [-16, 22], 0), ("municion_aceite", [-16, 20], 0),
    ("armadura_placas", [-16, 16], 0), ("vida", [-12, 16], 0),
    # sala del ascensor
    ("enemigo_brumol", [1.5, 32], 0),
    ("enemigo_acolito", [8.5, 32], 180),
    ("municion_cartuchos", [8.5, 28.5], 0), ("vida", [1.5, 28.5], 0),
    ("antorcha", [1, 33], 0), ("antorcha", [9, 33], 0),
    # galería
    ("enemigo_sombraulla", [8, 38], 180),
    ("enemigo_acolito", [2, 38], 0),
    ("municion_virotes", [5, 35], 0), ("vida", [9, 39.5], 0),
    # cámara secreta tras la plataforma
    ("municion_nucleos", [-14, 38], 0), ("vida", [-14, 36], 0),
    ("municion_cartuchos", [-12, 37], 0),
    # sala de salida
    ("enemigo_centinela", [5, 45.5], 270),
    ("enemigo_acolito", [2, 46], 270),
    ("vida", [8.5, 42.5], 0), ("municion_cristales", [1.5, 42.5], 0),
    ("antorcha", [1, 47], 0), ("antorcha", [9, 47], 0),
]


def construir():
    return construir_nivel(
        "E1M1 La Catedral Hundida", 1, 1, False, SECTORES, COSAS,
        REGLAS, REGLAS_ARISTA)


if __name__ == "__main__":
    escribir_nivel(construir(), "assets/levels/e1m1.json")
