#!/usr/bin/env python3
"""Constructor de niveles de VELO DE CENIZA (flujo de autoría Fase 3).

Método: cada sector se declara como polígono CCW (interior a la
izquierda). Una arista compartida por dos sectores se convierte en
linedef dos_lados; una arista sin pareja, en sólida. Los especiales
se asignan por regla: por pareja de sectores (REGLAS) o por arista
concreta (REGLAS_ARISTA, clave (frozenset(sectores), a, b)).

Las cosas son tuplas (tipo, [x, y], ángulo) o, desde la Fase 4,
(tipo, [x, y], ángulo, dificultades): [] = aparece en todas las
dificultades; lista no vacía = solo en esas (novicio/vigia/verdugo/
corona). Sin cuarto elemento: [] salvo inicio_jugador, que va en
todas. Así se añaden enemigos extra en verdugo/corona y recogidas
extra en novicio sin tocar la geometría.

Un sector es un dict:
  nombre, poli [(x,y),...] CCW, suelo, techo, tex_suelo, tex_techo,
  luz, especial, tag, tex_pared, y opcional suelo_min/suelo_max/
  techo_min para sectores móviles (ascensor/plataforma/trampa).

Una regla es un dict opcional: especial, tag, banderas (extra),
tex_media (ambos lados) o tex_media_por_sector {nombre: textura}.

El nivel resultante se valida siempre con tools/validar_nivel.py o
con el compilador espejo antes de entrar al juego: ningún nivel sin
pasar el validador.
"""
import json
import os


def _area(poli):
    s = 0.0
    for i in range(len(poli)):
        x1, y1 = poli[i]
        x2, y2 = poli[(i + 1) % len(poli)]
        s += x1 * y2 - x2 * y1
    return s / 2.0


def construir_nivel(nombre, episodio, nivel, secreto, sectores, cosas,
                    reglas=None, reglas_arista=None):
    reglas = reglas or {}
    reglas_arista = reglas_arista or {}
    for s in sectores:
        assert _area(s["poli"]) > 0, \
            "sector %s no es CCW (área %.2f)" % (s["nombre"],
                                                 _area(s["poli"]))
    vertices, indice_vertice = [], {}

    def vid(p):
        clave = (float(p[0]), float(p[1]))
        if clave not in indice_vertice:
            indice_vertice[clave] = len(vertices)
            vertices.append([clave[0], clave[1]])
        return indice_vertice[clave]

    aristas = {}
    for si, s in enumerate(sectores):
        poli = s["poli"]
        for k in range(len(poli)):
            a = (float(poli[k][0]), float(poli[k][1]))
            b = (float(poli[(k + 1) % len(poli)][0]),
                 float(poli[(k + 1) % len(poli)][1]))
            assert (a, b) not in aristas, \
                "arista duplicada %s en %s" % ((a, b), s["nombre"])
            aristas[(a, b)] = si

    linedefs, sidedefs, procesadas = [], [], set()

    def nuevo_sidedef(sector_idx, tex_pared):
        sidedefs.append({"sector": sector_idx, "tex_superior": tex_pared,
                         "tex_media": tex_pared,
                         "tex_inferior": tex_pared, "offset": [0, 0]})
        return len(sidedefs) - 1

    def regla_para(nombre_i, nombre_j, a, b):
        clave = (frozenset((nombre_i, nombre_j)) if nombre_j else nombre_i,
                 a, b)
        if clave in reglas_arista:
            return reglas_arista[clave]
        clave_inv = (clave[0], b, a)
        if clave_inv in reglas_arista:
            return reglas_arista[clave_inv]
        if nombre_j:
            return reglas.get(frozenset((nombre_i, nombre_j)), {})
        return {}

    for (a, b), si in list(aristas.items()):
        if (a, b) in procesadas:
            continue
        procesadas.add((a, b))
        nombre_i = sectores[si]["nombre"]
        if (b, a) in aristas:
            procesadas.add((b, a))
            sj = aristas[(b, a)]
            nombre_j = sectores[sj]["nombre"]
            izq = nuevo_sidedef(si, sectores[si]["tex_pared"])
            der = nuevo_sidedef(sj, sectores[sj]["tex_pared"])
            regla = regla_para(nombre_i, nombre_j, a, b)
            if "tex_media" in regla:
                sidedefs[izq]["tex_media"] = regla["tex_media"]
                sidedefs[der]["tex_media"] = regla["tex_media"]
            for nombre_s, sd in ((nombre_i, izq), (nombre_j, der)):
                tex = regla.get("tex_media_por_sector", {}).get(nombre_s)
                if tex:
                    sidedefs[sd]["tex_media"] = tex
            linedefs.append({
                "v1": vid(a), "v2": vid(b),
                "banderas": ["dos_lados"] + regla.get("banderas", []),
                "especial": regla.get("especial", ""),
                "tag": regla.get("tag", 0),
                "lado_derecho": der, "lado_izquierdo": izq})
        else:
            izq = nuevo_sidedef(si, sectores[si]["tex_pared"])
            regla = regla_para(nombre_i, None, a, b)
            if "tex_media" in regla:
                sidedefs[izq]["tex_media"] = regla["tex_media"]
            linedefs.append({
                "v1": vid(a), "v2": vid(b),
                "banderas": ["solida"] + regla.get("banderas", []),
                "especial": regla.get("especial", ""),
                "tag": regla.get("tag", 0),
                "lado_derecho": -1, "lado_izquierdo": izq})

    sectores_json = []
    for s in sectores:
        entrada = {"suelo": s["suelo"], "techo": s["techo"],
                   "tex_suelo": s["tex_suelo"],
                   "tex_techo": s["tex_techo"], "luz": s["luz"],
                   "especial": s.get("especial", ""),
                   "tag": s.get("tag", 0)}
        for campo in ("suelo_min", "suelo_max", "techo_min"):
            if campo in s:
                entrada[campo] = s[campo]
        sectores_json.append(entrada)
    cosas_json = []
    for cosa in cosas:
        t, p, ang = cosa[0], cosa[1], cosa[2]
        if len(cosa) > 3:
            dificultades = list(cosa[3])
        elif t == "inicio_jugador":
            dificultades = ["novicio", "vigia", "verdugo", "corona"]
        else:
            dificultades = []
        assert set(dificultades) <= {"novicio", "vigia", "verdugo",
                                     "corona"}, \
            "dificultades inválidas en %s: %s" % (t, dificultades)
        cosas_json.append({"tipo": t, "pos": list(p), "angulo": ang,
                           "dificultades": dificultades})
    return {"formato": "velo-de-ceniza-nivel", "version": 1,
            "nombre": nombre, "episodio": episodio, "nivel": nivel,
            "secreto": secreto, "vertices": vertices,
            "linedefs": linedefs, "sidedefs": sidedefs,
            "sectores": sectores_json, "cosas": cosas_json}


def escribir_nivel(datos, ruta_relativa):
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    destino = os.path.join(raiz, ruta_relativa)
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    print("escrito", destino, len(datos["vertices"]), "vértices,",
          len(datos["linedefs"]), "linedefs,",
          len(datos["sectores"]), "sectores,", len(datos["cosas"]),
          "cosas")
    return destino
