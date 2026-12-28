#!/usr/bin/env python3
"""Autoría asistida de la sala de prueba de la Fase 1.

Define sectores como polígonos y deriva vértices/linedefs/sidedefs:
arista compartida por dos sectores = linedef dos_lados; arista sin
pareja = linedef solida. Los especiales/banderas/texturas se asignan
por reglas explícitas sobre pares de sectores. El JSON resultante debe
pasar el compilador (tests/reference) y, en Godot, el mismo cargador.

Uso: python3 tools/autoria_nivel_prueba.py
Escribe assets/levels/prueba_fase1.json
"""
import json
import os

# Sector: nombre, polígono CCW, suelo, techo, tex_suelo, tex_techo,
# luz, especial, tag, tex_pared
SECTORES = [
    ("sala_entrada", [(0, 0), (12, 0), (12, 10), (0, 10)],
     0.0, 5.0, "suelo_losa", "techo_boveda", 185, "", 0, "piedra_catedral"),
    ("pilar_oeste", [(2.5, 4), (3.5, 4), (3.5, 5), (2.5, 5)],
     4.9, 5.0, "muro_oscuro", "techo_boveda", 120, "", 0, "muro_oscuro"),
    ("pilar_este", [(8.5, 4), (9.5, 4), (9.5, 5), (8.5, 5)],
     4.9, 5.0, "muro_oscuro", "techo_boveda", 120, "", 0, "muro_oscuro"),
    ("pasillo_norte", [(4, 10), (8, 10), (8, 18), (4, 18)],
     0.0, 3.2, "suelo_losa", "techo_boveda", 145, "", 0, "piedra_catedral"),
    ("sala_este", [(12, 2), (20, 2), (20, 10), (12, 10)],
     0.5, 4.5, "marmol_agrietado", "techo_boveda", 170, "", 0,
     "marmol_agrietado"),
    ("repisa_alta", [(12, 10), (20, 10), (20, 14), (12, 14)],
     1.6, 5.0, "suelo_ceniza", "techo_boveda", 150, "", 0, "muro_oscuro"),
    ("escalon_1", [(4, 18), (8, 18), (8, 19.5), (4, 19.5)],
     0.25, 3.4, "suelo_losa", "techo_boveda", 150, "", 0, "piedra_catedral"),
    ("escalon_2", [(4, 19.5), (8, 19.5), (8, 21), (4, 21)],
     0.5, 3.7, "suelo_losa", "techo_boveda", 155, "", 0, "piedra_catedral"),
    ("escalon_3", [(4, 21), (8, 21), (8, 22.5), (4, 22.5)],
     0.75, 4.0, "suelo_losa", "techo_boveda", 160, "", 0, "piedra_catedral"),
    ("sala_alta", [(2, 22.5), (14, 22.5), (14, 30), (2, 30)],
     1.0, 5.5, "suelo_losa", "techo_boveda", 195, "", 0, "piedra_catedral"),
    ("secreto_este", [(14, 24), (18, 24), (18, 28), (14, 28)],
     1.0, 4.0, "suelo_ceniza", "techo_boveda", 110, "secreto", 0,
     "runas_sigilo"),
    ("paso_bajo", [(8, 10), (12, 10), (12, 18), (8, 18)],
     0.0, 2.0, "suelo_losa", "techo_boveda", 130, "", 0, "muro_oscuro"),
    ("techo_imposible", [(0, 10), (4, 10), (4, 18), (0, 18)],
     0.0, 1.7, "suelo_ceniza", "techo_boveda", 90, "", 0, "muro_oscuro"),
    ("puerta_sur", [(5, -1.2), (7, -1.2), (7, 0), (5, 0)],
     0.0, 3.0, "suelo_losa", "techo_boveda", 140, "puerta", 7,
     "puerta_piedra"),
    ("sala_sur", [(2, -10), (10, -10), (10, -1.2), (2, -1.2)],
     0.0, 4.0, "suelo_ceniza", "techo_boveda", 165, "", 0,
     "piedra_catedral"),
    ("foso", [(-6, 2), (-2, 2), (-2, 8), (-6, 8)],
     -1.5, 4.0, "suelo_ceniza", "techo_boveda", 100, "", 0, "muro_oscuro"),
    ("foso_escalon_bajo", [(-2, 4), (-1, 4), (-1, 6), (-2, 6)],
     -1.0, 4.0, "suelo_ceniza", "techo_boveda", 110, "", 0, "muro_oscuro"),
    ("foso_escalon_alto", [(-1, 4), (0, 4), (0, 6), (-1, 6)],
     -0.5, 4.0, "suelo_ceniza", "techo_boveda", 120, "", 0, "muro_oscuro"),
]
IDX = {s[0]: i for i, s in enumerate(SECTORES)}

# Reglas sobre aristas compartidas: (sector_a, sector_b) -> dict con
# especial/tag/banderas extra/tex por lado. La clave es el par sin orden.
REGLAS = {
    frozenset(("sala_entrada", "puerta_sur")): {
        "especial": "puerta", "tag": 7},
    frozenset(("puerta_sur", "sala_sur")): {
        "especial": "puerta", "tag": 7},
    frozenset(("sala_alta", "secreto_este")): {
        "especial": "pared_secreta", "banderas": ["secreta"]},
}
# Salida: arista sólida concreta (sector, v1, v2)
SALIDA = ("sala_sur", (5, -10), (7, -10))


def construir():
    vertices = []
    indice_vertice = {}

    def vid(p):
        clave = (float(p[0]), float(p[1]))
        if clave not in indice_vertice:
            indice_vertice[clave] = len(vertices)
            vertices.append([clave[0], clave[1]])
        return indice_vertice[clave]

    # aristas dirigidas por sector (polígono CCW, interior a la izquierda)
    aristas = {}  # (a,b) -> sector dueño del lado izquierdo
    for si, s in enumerate(SECTORES):
        poli = s[1]
        for k in range(len(poli)):
            a = (float(poli[k][0]), float(poli[k][1]))
            b = (float(poli[(k + 1) % len(poli)][0]),
                 float(poli[(k + 1) % len(poli)][1]))
            assert (a, b) not in aristas, "arista duplicada %s" % ((a, b),)
            aristas[(a, b)] = si

    linedefs = []
    sidedefs = []
    procesadas = set()

    def nuevo_sidedef(sector_idx, tex_pared):
        sidedefs.append({
            "sector": sector_idx, "tex_superior": tex_pared,
            "tex_media": tex_pared, "tex_inferior": tex_pared,
            "offset": [0, 0]})
        return len(sidedefs) - 1

    for (a, b), si in list(aristas.items()):
        if (a, b) in procesadas:
            continue
        procesadas.add((a, b))
        nombre_i = SECTORES[si][0]
        if (b, a) in aristas:
            procesadas.add((b, a))
            sj = aristas[(b, a)]
            nombre_j = SECTORES[sj][0]
            # linedef v1=a v2=b: izquierdo = si, derecho = sj
            izq = nuevo_sidedef(si, SECTORES[si][9])
            der = nuevo_sidedef(sj, SECTORES[sj][9])
            regla = REGLAS.get(frozenset((nombre_i, nombre_j)), {})
            banderas = ["dos_lados"] + regla.get("banderas", [])
            linedefs.append({
                "v1": vid(a), "v2": vid(b), "banderas": banderas,
                "especial": regla.get("especial", ""),
                "tag": regla.get("tag", 0),
                "lado_derecho": der, "lado_izquierdo": izq})
        else:
            # sólida: interior a la izquierda de a->b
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

    # La sala de entrada comparte arista parcial con sala_este (x=12,
    # y 2..10 dentro de su arista y 0..10): partir su arista este en
    # segmentos para que las aristas coincidan. Se resuelve definiendo
    # el polígono de sala_entrada con vértices intermedios.
    sectores = [{
        "suelo": s[2], "techo": s[3], "tex_suelo": s[4],
        "tex_techo": s[5], "luz": s[6], "especial": s[7], "tag": s[8]}
        for s in SECTORES]
    cosas = [
        {"tipo": "inicio_jugador", "pos": [6, 5], "angulo": 90,
         "dificultades": ["novicio", "vigia", "verdugo", "corona"]},
        {"tipo": "antorcha", "pos": [1, 9], "angulo": 0, "dificultades": []},
        {"tipo": "antorcha", "pos": [11, 9], "angulo": 0, "dificultades": []},
        {"tipo": "antorcha", "pos": [6, 17], "angulo": 0, "dificultades": []},
        {"tipo": "antorcha", "pos": [8, 29], "angulo": 0, "dificultades": []},
        {"tipo": "antorcha", "pos": [19, 9], "angulo": 0, "dificultades": []},
        {"tipo": "sigilo_brasa", "pos": [6, -8], "angulo": 0,
         "dificultades": []},
        {"tipo": "cristal", "pos": [10, 16], "angulo": 0, "dificultades": []},
        {"tipo": "cristal", "pos": [16, 26], "angulo": 0, "dificultades": []},
    ]
    return {"formato": "velo-de-ceniza-nivel", "version": 1,
            "nombre": "Sala de prueba Fase 1", "episodio": 0, "nivel": 0,
            "secreto": False, "vertices": vertices,
            "linedefs": linedefs, "sidedefs": sidedefs,
            "sectores": sectores, "cosas": cosas}


if __name__ == "__main__":
    # sala_entrada necesita vértices intermedios donde otros sectores
    # tocan sus aristas: este (12,2), norte (4,10)/(8,10), sur (5,0)/(7,0),
    # oeste (0,4)/(0,6) por los escalones del foso.
    SECTORES[0] = ("sala_entrada",
                   [(0, 0), (5, 0), (7, 0), (12, 0), (12, 2), (12, 10),
                    (8, 10), (4, 10), (0, 10), (0, 6), (0, 4)],
                   0.0, 5.0, "suelo_losa", "techo_boveda", 185, "", 0,
                   "piedra_catedral")
    # sala_sur: arista norte partida por la puerta (5,-1.2)-(7,-1.2) y
    # arista sur partida para la salida (5,-10)-(7,-10)
    SECTORES[IDX["sala_sur"]] = (
        "sala_sur",
        [(2, -10), (5, -10), (7, -10), (10, -10), (10, -1.2), (7, -1.2),
         (5, -1.2), (2, -1.2)],
        0.0, 4.0, "suelo_ceniza", "techo_boveda", 165, "", 0,
        "piedra_catedral")
    # pasillo_norte: lados partidos por paso_bajo/techo_imposible no
    # hacen falta (aristas completas), pero su arista norte coincide
    # con escalon_1 completa. sala_alta: arista este partida por secreto
    SECTORES[IDX["sala_alta"]] = (
        "sala_alta",
        [(2, 22.5), (4, 22.5), (8, 22.5), (14, 22.5), (14, 24), (14, 28), (14, 30), (2, 30)],
        1.0, 5.5, "suelo_losa", "techo_boveda", 195, "", 0,
        "piedra_catedral")
    # foso: arista este partida por los escalones (y 4..6)
    SECTORES[IDX["foso"]] = (
        "foso",
        [(-6, 2), (-2, 2), (-2, 4), (-2, 6), (-2, 8), (-6, 8)],
        -1.5, 4.0, "suelo_ceniza", "techo_boveda", 100, "", 0,
        "muro_oscuro")
    SECTORES[IDX["paso_bajo"]] = (
        "paso_bajo",
        [(8, 10), (12, 10), (12, 14), (12, 18), (8, 18)],
        0.0, 2.0, "suelo_losa", "techo_boveda", 130, "", 0, "muro_oscuro")
    datos = construir()
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    destino = os.path.join(raiz, "assets", "levels", "prueba_fase1.json")
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    print("escrito", destino, len(datos["vertices"]), "vértices,",
          len(datos["linedefs"]), "linedefs,",
          len(datos["sectores"]), "sectores")
