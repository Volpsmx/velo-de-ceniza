#!/usr/bin/env python3
"""Validador Fase 2: estructura, constantes y catálogos espejados
GDScript↔Python, referencias res://, arena compilada por el espejo,
arte de combate presente, parser GDScript y suites ejecutadas."""
import json
import os
import re
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "tests", "reference"))
import velo_reference as V  # noqa: E402
import velo_combate as C  # noqa: E402

fallos = []
total = 0


def comprobar(cond, mensaje):
    global total
    total += 1
    if not cond:
        fallos.append(mensaje)
        print("FALLO:", mensaje)


def leer(ruta):
    with open(os.path.join(RAIZ, ruta), encoding="utf-8") as f:
        return f.read()


for ruta in [
        "src/core/constants.gd", "src/core/rng.gd",
        "src/weapons/weapon_catalog.gd", "src/enemies/enemy_catalog.gd",
        "src/combat/combat_geometry.gd", "src/combat/combat_sim.gd",
        "src/render/combat_renderer.gd", "src/ui/hud.gd",
        "src/main.gd", "assets/levels/arena_fase2.json",
        "assets/levels/prueba_fase1.json",
        "tests/reference/velo_combate.py",
        "tests/reference/test_fase2_reference.py",
        "tools/autoria_arena_fase2.py",
        "docs/09-validacion-fase2.md"]:
    comprobar(os.path.isfile(os.path.join(RAIZ, ruta)), "falta " + ruta)

proyecto = leer("project.godot")
comprobar('config/version="0.3.0-fase2"' in proyecto,
          "versión no es 0.3.0-fase2")
for accion in ["fire", "reload", "weapon_1", "weapon_6",
               "weapon_next", "weapon_prev", "use", "jump",
               "pause_game"]:
    comprobar(accion + "={" in proyecto, "sin acción " + accion)

# constantes de combate espejadas
gd_const = leer("src/core/constants.gd")
for nombre, valor in [("VIDA_MAX", C.VIDA_MAX),
                      ("ARMADURA_MAX", C.ARMADURA_MAX),
                      ("CAMBIO_ARMA_TICKS", C.CAMBIO_ARMA_TICKS),
                      ("RADIO_RECOGIDA", C.RADIO_RECOGIDA),
                      ("CONO_VISTA_GRADOS", C.CONO_VISTA_GRADOS),
                      ("RANGO_VISTA", C.RANGO_VISTA)]:
    m = re.search(r"const %s[^=]*=\s*([0-9.]+)" % nombre, gd_const)
    comprobar(m is not None and abs(float(m.group(1)) - valor) < 1e-9,
              "constante %s no espejada" % nombre)
for tipo in V.TIPOS_COSA:
    comprobar('"%s"' % tipo in gd_const, "TIPOS_COSA sin " + tipo)


def catalogo_gd(ruta, nombre_const):
    """Extrae entradas de una línea: "clave": {"campo": valor, ...}"""
    texto = leer(ruta)
    entradas = {}
    for linea in texto.splitlines():
        m = re.match(r'\s*"(\w+)": \{(.+)\},?\s*$', linea)
        if m:
            campos = {}
            for cm in re.finditer(r'"(\w+)":\s*("[^"]*"|[0-9.]+)', m.group(2)):
                v = cm.group(2)
                campos[cm.group(1)] = v.strip('"') if v.startswith('"') \
                    else float(v)
            entradas[m.group(1)] = campos
    return entradas


armas_gd = catalogo_gd("src/weapons/weapon_catalog.gd", "ARMAS")
comprobar(set(armas_gd) == set(C.ARMAS), "catálogo de armas distinto")
for nombre, defn in C.ARMAS.items():
    for campo in ["dano_min", "dano_max", "perdigones",
                  "cadencia_ticks", "alcance", "dispersion_grados",
                  "cargador", "recarga_ticks", "radio_alerta",
                  "velocidad_proyectil", "radio_area"]:
        comprobar(abs(armas_gd[nombre][campo] - defn[campo]) < 1e-9,
                  "arma %s campo %s: GD %s vs Py %s"
                  % (nombre, campo, armas_gd[nombre].get(campo),
                     defn[campo]))
    for campo in ["tipo", "municion", "sprite"]:
        comprobar(armas_gd[nombre][campo] == defn[campo],
                  "arma %s campo %s distinto" % (nombre, campo))

enemigos_gd = catalogo_gd("src/enemies/enemy_catalog.gd", "ENEMIGOS")
comprobar(set(enemigos_gd) == set(C.ENEMIGOS),
          "catálogo de enemigos distinto")
for nombre, defn in C.ENEMIGOS.items():
    for campo in ["vida", "velocidad", "radio", "altura", "dano",
                  "alcance_ataque", "distancia_ideal",
                  "preparacion_ticks", "enfriamiento_ticks",
                  "velocidad_proyectil", "prob_dolor", "dolor_ticks",
                  "prob_botin"]:
        comprobar(abs(enemigos_gd[nombre][campo] - defn[campo]) < 1e-9,
                  "enemigo %s campo %s: GD %s vs Py %s"
                  % (nombre, campo, enemigos_gd[nombre].get(campo),
                     defn[campo]))
    for campo in ["ataque", "botin", "sprite"]:
        comprobar(enemigos_gd[nombre][campo] == defn[campo],
                  "enemigo %s campo %s distinto" % (nombre, campo))

# arte de combate presente (set de la Fase 1, sin rehacer)
for defn in list(C.ARMAS.values()) + list(C.ENEMIGOS.values()):
    ruta = os.path.join(RAIZ, "assets", "sprites",
                        defn["sprite"] + ".png")
    comprobar(os.path.isfile(ruta), "falta sprite " + defn["sprite"])
for icono in ["icono_vida", "icono_armadura", "icono_municion",
              "sigilo_brasa", "sigilo_velo", "sigilo_ceniza", "mira"]:
    comprobar(os.path.isfile(os.path.join(RAIZ, "assets", "ui",
                                          icono + ".png")),
              "falta icono " + icono)

# referencias res:// existentes
for carpeta, _, archivos in os.walk(os.path.join(RAIZ, "src")):
    for archivo in archivos:
        if not archivo.endswith((".gd", ".tscn")):
            continue
        texto = leer(os.path.relpath(os.path.join(carpeta, archivo), RAIZ))
        for ref in re.findall(r'res://([^"%]+)', texto):
            if "%" in ref:
                continue
            comprobar(os.path.exists(os.path.join(RAIZ, ref)),
                      "referencia rota res://%s en %s" % (ref, archivo))

# arena compila y contiene lo prometido
with open(os.path.join(RAIZ, "assets", "levels", "arena_fase2.json"),
          encoding="utf-8") as f:
    comp = V.compilar_nivel(V.cargar_nivel(json.load(f)))
comprobar(comp["avisos"] == [], "arena con avisos: %s" % comp["avisos"])
sim = C.CombateSim(comp)
comprobar(len(sim.enemigos) == 9, "arena sin 9 enemigos")
comprobar({e.tipo for e in sim.enemigos}
          == {"acolito", "brumol", "sombraulla", "centinela"},
          "arena sin los 4 tipos de la fase")
armas_recogida = {r.tipo for r in sim.recogidas
                  if r.tipo.startswith("arma_")}
comprobar(armas_recogida == {"arma_ballesta", "arma_cetro",
                             "arma_incensario", "arma_canon"},
          "arena sin las 4 armas recogibles")

# parser GDScript externo si está disponible
gdparse = None
for candidato in ["gdparse", os.path.expanduser("~/.local/bin/gdparse")]:
    if os.path.isfile(candidato) or subprocess.run(
            ["which", candidato], capture_output=True).returncode == 0:
        gdparse = candidato
        break
if gdparse:
    archivos_gd = []
    for carpeta, _, archivos in os.walk(os.path.join(RAIZ, "src")):
        archivos_gd += [os.path.join(carpeta, a) for a in archivos
                        if a.endswith(".gd")]
    env = dict(os.environ)
    env["PYTHONPATH"] = os.path.expanduser(
        "~/.local/lib/python3.12/site-packages")
    res = subprocess.run([gdparse] + sorted(archivos_gd),
                         capture_output=True, text=True, env=env)
    comprobar(res.returncode == 0,
              "gdparse falló: " + res.stderr[-400:])
else:
    print("AVISO: gdparse no disponible, parseo no comprobado")

# suites espejo ejecutadas (Fase 1 + Fase 2)
res = subprocess.run(
    [sys.executable, "-m", "unittest", "test_fase1_reference",
     "test_fase2_reference"],
    cwd=os.path.join(RAIZ, "tests", "reference"),
    capture_output=True, text=True)
comprobar(res.returncode == 0, "suite espejo falló:\n" + res.stderr[-800:])
m = re.search(r"Ran (\d+) tests", res.stderr)
print("suite espejo:", m.group(0) if m else "?")

print("validate_fase2: %d comprobaciones, %d fallos" % (total,
                                                        len(fallos)))
sys.exit(1 if fallos else 0)
