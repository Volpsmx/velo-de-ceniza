#!/usr/bin/env python3
"""Validador Fase 3: estructura, constantes de especiales espejadas
GDScript↔Python, referencias res://, E1M1 compilado sin avisos con
todos los especiales, flujo de autoría (validar_nivel + plantilla),
parser GDScript y suites Fase 1+2+3 ejecutadas."""
import json
import os
import re
import subprocess
import sys
import tempfile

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
        "src/world/sector_movil.gd", "src/world/world_model.gd",
        "src/world/door_sim.gd", "src/ui/automap_view.gd",
        "src/ui/hud.gd", "src/main.gd",
        "assets/levels/e1m1.json", "assets/levels/arena_fase2.json",
        "assets/levels/prueba_fase1.json",
        "assets/ui/automapa_pergamino.png",
        "tests/reference/test_fase3_reference.py",
        "tools/nivel_builder.py", "tools/autoria_e1m1.py",
        "tools/validar_nivel.py", "tools/plantilla_nivel.py",
        "docs/10-validacion-fase3.md", "docs/11-autoria-niveles.md"]:
    comprobar(os.path.isfile(os.path.join(RAIZ, ruta)), "falta " + ruta)

proyecto = leer("project.godot")
comprobar('config/version="0.4.0-fase3"' in proyecto,
          "versión no es 0.4.0-fase3")
for accion in ["automap", "use", "fire", "pause_game"]:
    comprobar(accion + "={" in proyecto, "sin acción " + accion)

# constantes de especiales espejadas
gd_const = leer("src/core/constants.gd")
for nombre, valor in [
        ("ASCENSOR_SPEED", V.ASCENSOR_SPEED),
        ("PLATAFORMA_SPEED", V.PLATAFORMA_SPEED),
        ("PLATAFORMA_PAUSA", V.PLATAFORMA_PAUSA),
        ("TECHO_TRAMPA_SPEED", V.TECHO_TRAMPA_SPEED),
        ("TECHO_TRAMPA_SUBIDA", V.TECHO_TRAMPA_SUBIDA),
        ("TECHO_TRAMPA_PAUSA", V.TECHO_TRAMPA_PAUSA),
        ("DANO_APLASTAMIENTO", V.DANO_APLASTAMIENTO),
        ("PUERTA_CIERRE_TIEMPO", V.PUERTA_CIERRE_TIEMPO)]:
    m = re.search(r"const %s[^=]*=\s*([0-9.]+)" % nombre, gd_const)
    comprobar(m is not None and abs(float(m.group(1)) - valor) < 1e-9,
              "constante %s no espejada" % nombre)
for nombre in ["bloquea_paso", "destino_teletransporte"]:
    comprobar('"%s"' % nombre in gd_const, "constants sin " + nombre)
for esp in V.ESPECIALES_LINEDEF:
    if esp:
        comprobar('"%s"' % esp in gd_const, "especial sin " + esp)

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

# E1M1: compila sin avisos, contenido y especiales completos
with open(os.path.join(RAIZ, "assets", "levels", "e1m1.json"),
          encoding="utf-8") as f:
    comp = V.compilar_nivel(V.cargar_nivel(json.load(f)))
comprobar(comp["avisos"] == [], "E1M1 con avisos: %s" % comp["avisos"])
comprobar(comp["nivel"]["episodio"] == 1 and comp["nivel"]["nivel"] == 1,
          "E1M1 no es episodio 1 nivel 1")
comprobar(comp["secretos_total"] == 2, "E1M1 sin 2 secretos")
especiales = {ld["especial"] for ld in comp["nivel"]["linedefs"]}
for esp in ["puerta", "puerta_sigilo", "puerta_cierre", "ascensor",
            "plataforma", "techo_trampa", "teletransporte",
            "interruptor", "pared_secreta", "salida", "salida_secreta"]:
    comprobar(esp in especiales, "E1M1 sin especial " + esp)
sim = C.CombateSim(comp)
comprobar(len(sim.enemigos) == 16, "E1M1 sin 16 enemigos")
comprobar(len(sim.mundo.lineas_automapa()) > 0, "automapa vacío")

# flujo de autoría: validar_nivel acepta E1M1 y la plantilla, y
# rechaza un nivel roto con código legible
res = subprocess.run(
    [sys.executable, "tools/validar_nivel.py", "assets/levels/e1m1.json",
     "assets/levels/arena_fase2.json"],
    cwd=RAIZ, capture_output=True, text=True)
comprobar(res.returncode == 0,
          "validar_nivel rechazó niveles buenos: " + res.stdout[-400:])
with tempfile.TemporaryDirectory() as tmp:
    plantilla = os.path.join(tmp, "plantilla.json")
    res = subprocess.run(
        [sys.executable, "tools/plantilla_nivel.py", plantilla],
        cwd=RAIZ, capture_output=True, text=True)
    comprobar(res.returncode == 0 and os.path.isfile(plantilla),
              "plantilla no se generó: " + res.stderr[-300:])
    res = subprocess.run(
        [sys.executable, "tools/validar_nivel.py", plantilla],
        cwd=RAIZ, capture_output=True, text=True)
    comprobar(res.returncode == 0,
              "la plantilla no valida: " + res.stdout[-300:])
    roto = os.path.join(tmp, "roto.json")
    with open(plantilla, encoding="utf-8") as f:
        datos = json.load(f)
    datos["linedefs"][0]["especial"] = "interruptor"
    datos["linedefs"][0]["tag"] = 99
    with open(roto, "w", encoding="utf-8") as f:
        json.dump(datos, f)
    res = subprocess.run(
        [sys.executable, "tools/validar_nivel.py", roto],
        cwd=RAIZ, capture_output=True, text=True)
    comprobar(res.returncode == 1
              and "especial_sin_destino" in res.stdout,
              "validar_nivel no rechazó el nivel roto: "
              + res.stdout[-300:])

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

# suites espejo ejecutadas (Fase 1 + 2 + 3)
res = subprocess.run(
    [sys.executable, "-m", "unittest", "test_fase1_reference",
     "test_fase2_reference", "test_fase3_reference"],
    cwd=os.path.join(RAIZ, "tests", "reference"),
    capture_output=True, text=True)
comprobar(res.returncode == 0, "suite espejo falló:\n" + res.stderr[-800:])
m = re.search(r"Ran (\d+) tests", res.stderr)
print("suite espejo:", m.group(0) if m else "?")

print("validate_fase3: %d comprobaciones, %d fallos" % (total,
                                                        len(fallos)))
sys.exit(1 if fallos else 0)
