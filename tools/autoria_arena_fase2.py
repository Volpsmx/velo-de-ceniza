#!/usr/bin/env python3
"""Autoría asistida de la arena de combate de la Fase 2.

Mismo método que la sala de la Fase 1: sectores como polígonos CCW,
arista compartida = linedef dos_lados, arista sin pareja = sólida.
La arena ejercita todo el combate: enemigos dormidos tras una puerta
cerrada (el sonido sellado no los despierta; al abrir y disparar,
sí), emboscada en la sala central, las 6 armas disponibles
(daga y escopeta de inicio; ballesta, cetro, incensario y cañón como
recogidas), munición, vida, armaduras y un centinela al norte.

Uso: python3 tools/autoria_arena_fase2.py
Escribe assets/levels/arena_fase2.json
"""
import json
import os

# nombre, polígono CCW, suelo, techo, tex_suelo, tex_techo, luz,
# especial, tag, tex_pared
SECTORES = [
    ("entrada", [(0, 0), (10, 0), (10, 8), (7, 8), (3, 8), (0, 8)],
     0.0, 4.5, "suelo_losa", "techo_boveda", 180, "", 0,
     "piedra_catedral"),
    ("pasillo", [(3, 8), (7, 8), (7, 12), (3, 12)],
     0.0, 3.4, "suelo_losa", "techo_boveda", 140, "", 0,
     "piedra_catedral"),
    ("arena", [(-6, 12), (3, 12), (7, 12), (16, 12), (16, 17), (16, 19),
               (16, 26), (10, 26), (0, 26), (-6, 26)],
     0.0, 6.0, "suelo_ceniza", "techo_boveda", 165, "", 0,
     "muro_oscuro"),
    ("pilar_so", [(-2, 16), (-1, 16), (-1, 17), (-2, 17)],
     5.9, 6.0, "muro_oscuro", "techo_boveda", 110, "", 0, "muro_oscuro"),
    ("pilar_se", [(11, 16), (12, 16), (12, 17), (11, 17)],
     5.9, 6.0, "muro_oscuro", "techo_boveda", 110, "", 0, "muro_oscuro"),
    ("pilar_no", [(-2, 21), (-1, 21), (-1, 22), (-2, 22)],
     5.9, 6.0, "muro_oscuro", "techo_boveda", 110, "", 0, "muro_oscuro"),
    ("pilar_ne", [(11, 21), (12, 21), (12, 22), (11, 22)],
     5.9, 6.0, "muro_oscuro", "techo_boveda", 110, "", 0, "muro_oscuro"),
    ("puerta_este", [(16, 17), (17.2, 17), (17.2, 19), (16, 19)],
     0.0, 3.2, "suelo_losa", "techo_boveda", 130, "puerta", 5,
     "puerta_piedra"),
    ("sala_vecina", [(17.2, 14), (26, 14), (26, 24), (17.2, 24),
                     (17.2, 19), (17.2, 17)],
     0.0, 4.5, "marmol_agrietado", "techo_boveda", 150, "", 0,
     "marmol_agrietado"),
    ("sala_norte", [(0, 26), (10, 26), (10, 34), (6, 34), (4, 34),
                    (0, 34)],
     0.25, 5.5, "suelo_losa", "techo_boveda", 175, "", 0,
     "piedra_catedral"),
]
IDX = {s[0]: i for i, s in enumerate(SECTORES)}
REGLAS = {
    frozenset(("arena", "puerta_este")): {"especial": "puerta", "tag": 5},
    frozenset(("puerta_este", "sala_vecina")): {"especial": "puerta",
                                                "tag": 5},
}
SALIDA = ("sala_norte", (6, 34), (4, 34))

COSAS = [
    ("inicio_jugador", [5, 2], 90),
    ("antorcha", [1, 7], 0), ("antorcha", [9, 7], 0),
    ("antorcha", [-5, 25], 0), ("antorcha", [15, 13], 0),
    ("antorcha", [25, 23], 0), ("antorcha", [1, 33], 0),
    # armas y suministros de entrada
    ("arma_ballesta", [2, 4], 0), ("municion_virotes", [2, 5.5], 0),
    ("municion_cartuchos", [8, 4], 0), ("vida", [8, 6], 0),
    # arena central: emboscada
    ("enemigo_brumol", [-3, 23], 270), ("enemigo_brumol", [13, 23], 270),
    ("enemigo_sombraulla", [5, 24], 270),
    ("enemigo_acolito", [-4, 14], 45), ("enemigo_acolito", [14, 14], 135),
    ("arma_cetro", [5, 19], 0), ("municion_cristales", [6.5, 19], 0),
    ("arma_incensario", [-4, 19], 0), ("municion_aceite", [-4, 20.5], 0),
    ("armadura_cuero", [14, 19], 0), ("vida", [14, 20.5], 0),
    ("municion_cartuchos", [0, 13], 0), ("municion_virotes", [10, 13], 0),
    # sala vecina tras puerta: dormidos, botín y sigilo
    ("enemigo_brumol", [23, 21], 180), ("enemigo_acolito", [24, 16], 180),
    ("sigilo_brasa", [24.5, 22.5], 0), ("vida", [19, 15], 0),
    ("municion_nucleos", [19, 23], 0),
    # sala norte: centinela y cañón
    ("enemigo_centinela", [5, 31], 270),
    ("enemigo_sombraulla", [1.5, 32], 270),
    ("arma_canon", [8.5, 27.5], 0), ("municion_nucleos", [8.5, 29], 0),
    ("armadura_placas", [1.5, 27.5], 0), ("vida", [5, 27.5], 0),
]


def construir():
    vertices, indice_vertice = [], {}

    def vid(p):
        clave = (float(p[0]), float(p[1]))
        if clave not in indice_vertice:
            indice_vertice[clave] = len(vertices)
            vertices.append([clave[0], clave[1]])
        return indice_vertice[clave]

    aristas = {}
    for si, s in enumerate(SECTORES):
        poli = s[1]
        for k in range(len(poli)):
            a = (float(poli[k][0]), float(poli[k][1]))
            b = (float(poli[(k + 1) % len(poli)][0]),
                 float(poli[(k + 1) % len(poli)][1]))
            assert (a, b) not in aristas, "arista duplicada %s" % ((a, b),)
            aristas[(a, b)] = si

    linedefs, sidedefs, procesadas = [], [], set()

    def nuevo_sidedef(sector_idx, tex_pared):
        sidedefs.append({"sector": sector_idx, "tex_superior": tex_pared,
                         "tex_media": tex_pared,
                         "tex_inferior": tex_pared, "offset": [0, 0]})
        return len(sidedefs) - 1

    for (a, b), si in list(aristas.items()):
        if (a, b) in procesadas:
            continue
        procesadas.add((a, b))
        nombre_i = SECTORES[si][0]
        if (b, a) in aristas:
            procesadas.add((b, a))
            sj = aristas[(b, a)]
            izq = nuevo_sidedef(si, SECTORES[si][9])
            der = nuevo_sidedef(sj, SECTORES[sj][9])
            regla = REGLAS.get(frozenset((nombre_i, SECTORES[sj][0])), {})
            linedefs.append({
                "v1": vid(a), "v2": vid(b),
                "banderas": ["dos_lados"] + regla.get("banderas", []),
                "especial": regla.get("especial", ""),
                "tag": regla.get("tag", 0),
                "lado_derecho": der, "lado_izquierdo": izq})
        else:
            izq = nuevo_sidedef(si, SECTORES[si][9])
            especial = ""
            if nombre_i == SALIDA[0] and a == tuple(
                    map(float, SALIDA[1])) and b == tuple(
                    map(float, SALIDA[2])):
                especial = "salida"
                sidedefs[izq]["tex_media"] = "vitral_luz"
            linedefs.append({
                "v1": vid(a), "v2": vid(b), "banderas": ["solida"],
                "especial": especial, "tag": 0,
                "lado_derecho": -1, "lado_izquierdo": izq})

    sectores = [{"suelo": s[2], "techo": s[3], "tex_suelo": s[4],
                 "tex_techo": s[5], "luz": s[6], "especial": s[7],
                 "tag": s[8]} for s in SECTORES]
    cosas = [{"tipo": t, "pos": p, "angulo": ang,
              "dificultades": ["novicio", "vigia", "verdugo", "corona"]
              if t == "inicio_jugador" else []}
             for t, p, ang in COSAS]
    return {"formato": "velo-de-ceniza-nivel", "version": 1,
            "nombre": "Arena de combate Fase 2", "episodio": 0,
            "nivel": 0, "secreto": False, "vertices": vertices,
            "linedefs": linedefs, "sidedefs": sidedefs,
            "sectores": sectores, "cosas": cosas}


if __name__ == "__main__":
    datos = construir()
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    destino = os.path.join(raiz, "assets", "levels", "arena_fase2.json")
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    print("escrito", destino, len(datos["vertices"]), "vértices,",
          len(datos["linedefs"]), "linedefs,",
          len(datos["sectores"]), "sectores,", len(datos["cosas"]), "cosas")
