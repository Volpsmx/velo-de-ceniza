#!/usr/bin/env python3
"""Valida un nivel de VELO DE CENIZA antes de jugarlo (Fase 3).

Uso:
  python3 tools/validar_nivel.py assets/levels/e1m1.json
  python3 tools/validar_nivel.py assets/levels/e1m1.json --json

Comprueba formato, cierre de sectores, especiales con destino,
alcanzabilidad con sigilos progresivos (incluido teletransporte),
salida alcanzable, sigilo antes que su puerta y sectores o secretos
inalcanzables (avisos). Salida 0 si el nivel es válido y sin avisos,
1 si hay error o avisos. Los errores salen con código estable y
detalle legible para el autor.
"""
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "tests", "reference"))
import velo_reference as V  # noqa: E402


def validar(ruta):
    with open(ruta, encoding="utf-8") as f:
        datos = json.load(f)
    nivel = V.cargar_nivel(datos)
    comp = V.compilar_nivel(nivel)
    enemigos = sum(1 for c in nivel["cosas"]
                   if c["tipo"].startswith("enemigo_"))
    recogidas = sum(1 for c in nivel["cosas"]
                    if c["tipo"] not in ("inicio_jugador", "antorcha",
                                         "destino_teletransporte")
                    and not c["tipo"].startswith("enemigo_"))
    especiales = {}
    for ld in nivel["linedefs"]:
        if ld["especial"]:
            especiales[ld["especial"]] = \
                especiales.get(ld["especial"], 0) + 1
    return {
        "ok": not comp["avisos"],
        "nombre": nivel["nombre"],
        "episodio": nivel["episodio"], "nivel": nivel["nivel"],
        "secreto": nivel["secreto"],
        "sectores": len(nivel["sectores"]),
        "linedefs": len(nivel["linedefs"]),
        "enemigos": enemigos, "recogidas": recogidas,
        "secretos": comp["secretos_total"],
        "sigilos": sorted(comp["sigilos"]),
        "especiales": especiales,
        "avisos": comp["avisos"],
    }


def main(argv):
    rutas = [a for a in argv if not a.startswith("--")]
    if not rutas:
        print(__doc__)
        return 2
    salida_json = "--json" in argv
    todo_ok = True
    for ruta in rutas:
        try:
            informe = validar(ruta)
        except (OSError, ValueError) as e:
            print("ERROR %s: no se pudo leer (%s)" % (ruta, e))
            todo_ok = False
            continue
        except V.ErrorNivel as e:
            print("ERROR %s: %s%s" % (ruta, e.codigo,
                                      " — " + e.detalle
                                      if e.detalle else ""))
            todo_ok = False
            continue
        if salida_json:
            print(json.dumps(informe, ensure_ascii=False))
        else:
            print("%s: %s (episodio %d nivel %d%s)" % (
                ruta, informe["nombre"], informe["episodio"],
                informe["nivel"], ", secreto" if informe["secreto"]
                else ""))
            print("  %d sectores, %d linedefs, %d enemigos, "
                  "%d recogidas, %d secretos, sigilos: %s" % (
                      informe["sectores"], informe["linedefs"],
                      informe["enemigos"], informe["recogidas"],
                      informe["secretos"],
                      ", ".join(informe["sigilos"]) or "ninguno"))
            print("  especiales: %s" % (
                ", ".join("%s×%d" % kv
                          for kv in sorted(informe["especiales"].items()))
                or "ninguno"))
            if informe["avisos"]:
                print("  AVISOS: %s" % ", ".join(informe["avisos"]))
                todo_ok = False
            else:
                print("  OK: alcanzable, sin avisos")
        if not informe["ok"]:
            todo_ok = False
    return 0 if todo_ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
