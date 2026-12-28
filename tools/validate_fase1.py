#!/usr/bin/env python3
"""Validador Fase 1: estructura, constantes espejadas GDScript↔Python,
referencias res://, nivel de prueba compilado por el espejo, arte
presente y suite espejo ejecutada."""
import json
import os
import re
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "tests", "reference"))
import velo_reference as V  # noqa: E402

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


# estructura y archivos de la fase
for ruta in [
        "src/core/constants.gd", "src/core/event_bus.gd",
        "src/world/geometry.gd", "src/world/world_model.gd",
        "src/world/door_sim.gd", "src/levels/level_loader.gd",
        "src/levels/level_compiler.gd", "src/player/player_sim.gd",
        "src/render/level_renderer.gd", "src/ui/hud.gd",
        "src/main.gd", "src/main.tscn",
        "assets/levels/prueba_fase1.json",
        "tests/reference/velo_reference.py",
        "tests/reference/test_fase1_reference.py",
        "docs/07-validacion-fase1.md", "docs/08-arte.md"]:
    comprobar(os.path.isfile(os.path.join(RAIZ, ruta)), "falta " + ruta)

# project.godot: escena principal y versión
proyecto = leer("project.godot")
comprobar('run/main_scene="res://src/main.tscn"' in proyecto,
          "project.godot sin escena principal Fase 1")
comprobar('config/version="0.2.0-fase1"' in proyecto,
          "versión no es 0.2.0-fase1")

# constantes espejadas
gd = leer("src/core/constants.gd")
constantes = {
    "TICK_RATE": V.TICK_RATE, "PLAYER_RADIUS": V.PLAYER_RADIUS,
    "PLAYER_HEIGHT": V.PLAYER_HEIGHT, "EYE_HEIGHT": V.EYE_HEIGHT,
    "MAX_SPEED_FORWARD": V.MAX_SPEED_FORWARD,
    "MAX_SPEED_LATERAL": V.MAX_SPEED_LATERAL,
    "ACCEL_RATE_GROUND": V.ACCEL_RATE_GROUND,
    "ACCEL_RATE_AIR": V.ACCEL_RATE_AIR, "STEP_HEIGHT": V.STEP_HEIGHT,
    "GRAVITY": V.GRAVITY, "JUMP_HEIGHT": V.JUMP_HEIGHT,
    "JUMP_VELOCITY": V.JUMP_VELOCITY, "DOOR_SPEED": V.DOOR_SPEED,
    "DOOR_OPEN_TIME": V.DOOR_OPEN_TIME, "USE_RANGE": V.USE_RANGE,
    "NAV_CELL": V.NAV_CELL, "TEXTURE_WORLD_SIZE": V.TEXTURE_WORLD_SIZE,
    "VERSION_NIVEL": V.VERSION_NIVEL,
}
for nombre, valor in constantes.items():
    m = re.search(r"const %s[^=]*=\s*([0-9.]+)" % nombre, gd)
    comprobar(m is not None and abs(float(m.group(1)) - valor) < 1e-9,
              "constante %s no espejada (%s vs %s)"
              % (nombre, m.group(1) if m else "?", valor))
for catalogo, valores in [("TEXTURAS", V.TEXTURAS),
                          ("TIPOS_COSA", V.TIPOS_COSA),
                          ("BANDERAS", V.BANDERAS)]:
    for v in valores:
        comprobar('"%s"' % v in gd, "%s sin %s" % (catalogo, v))

# referencias res:// existentes en GDScript y escena
for carpeta, _, archivos in os.walk(os.path.join(RAIZ, "src")):
    for archivo in archivos:
        if not archivo.endswith((".gd", ".tscn")):
            continue
        ruta = os.path.join(carpeta, archivo)
        texto = open(ruta, encoding="utf-8").read()
        for ref in re.findall(r'res://([^"\s]+)', texto):
            if "%" in ref:
                continue
            comprobar(os.path.isfile(os.path.join(RAIZ, ref)),
                      "referencia rota %s en %s" % (ref, archivo))

# nivel de prueba: carga, compila, alcanzabilidad y puerta
datos = json.load(open(os.path.join(
    RAIZ, "assets", "levels", "prueba_fase1.json"), encoding="utf-8"))
try:
    nivel = V.cargar_nivel(datos)
    comp = V.compilar_nivel(nivel)
    comprobar(len(comp["mallas"]) > 100, "mallas insuficientes")
    comprobar("brasa" in comp["sigilos"], "sigilo brasa no alcanzable")
    comprobar(bool(comp["salidas"]), "sin salida alcanzable")
    mundo = V.Mundo(comp)
    comprobar(len(mundo.puertas) == 1, "puerta de prueba ausente")
except V.ErrorNivel as e:
    comprobar(False, "nivel de prueba rechazado: %s" % e.codigo)

# arte: texturas del catálogo, armas, enemigos, jefes, UI
for tex in V.TEXTURAS:
    comprobar(os.path.isfile(os.path.join(
        RAIZ, "assets", "textures", tex + ".png")),
        "falta textura " + tex)
for arma in ("daga_ceniza", "escopeta_trinchera", "ballesta_repeticion",
             "cetro_cristal", "incensario_guerra", "canon_asedio"):
    comprobar(os.path.isfile(os.path.join(
        RAIZ, "assets", "sprites", "arma_%s.png" % arma)),
        "falta arma " + arma)
for enemigo in ("acolito_ceniza", "brumol_corrupto", "sombraulla",
                "arana_velo", "centinela_piedra", "cantor_velo",
                "cuervo_guerra", "verdugo"):
    comprobar(os.path.isfile(os.path.join(
        RAIZ, "assets", "sprites", "enemigo_%s.png" % enemigo)),
        "falta enemigo " + enemigo)
for jefe in ("portero_vigilia", "madre_aranas", "cantor_mayor",
             "vharok_heraldo"):
    comprobar(os.path.isfile(os.path.join(
        RAIZ, "assets", "sprites", "jefe_%s.png" % jefe)),
        "falta jefe " + jefe)
for ui in ("marco_hud", "icono_vida", "icono_armadura", "icono_municion",
           "sigilo_brasa", "sigilo_velo", "sigilo_ceniza", "mira",
           "automapa_pergamino", "fondo_menu"):
    comprobar(os.path.isfile(os.path.join(
        RAIZ, "assets", "ui", ui + ".png")), "falta UI " + ui)

# suite espejo ejecutada
res = subprocess.run(
    [sys.executable, "-m", "unittest", "test_fase1_reference"],
    cwd=os.path.join(RAIZ, "tests", "reference"),
    capture_output=True, text=True)
comprobar(res.returncode == 0, "suite espejo en rojo:\n" + res.stderr[-800:])
m = re.search(r"Ran (\d+) tests", res.stderr)
print("Suite espejo:", m.group(1) if m else "?", "pruebas")

print("Comprobaciones: %d · Fallos: %d" % (total, len(fallos)))
if fallos:
    sys.exit(1)
print("RESULTADO: OK — Fase 1 estructuralmente válida y lógica "
      "probada en espejo Python")
print("Limitación: sin Godot instalado no se validó importación, "
      "parseo/ejecución GDScript en motor, render ni captura de ratón.")
