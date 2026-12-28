#!/usr/bin/env python3
"""Validador Fase 4: estructura, catálogos espejados GDScript↔Python
(bestiario 8, jefes 4, dificultades, cartas 12, reliquias 8),
referencias res://, episodio 1 completo compilado sin avisos con
conteos por dificultad, arte de enemigos/jefes/cartas/reliquias,
parser GDScript si está disponible y suites espejo Fase 1-4 más
el jugador guionizado del episodio ejecutadas."""
import json
import os
import re
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "tests", "reference"))
import velo_reference as V  # noqa: E402
import velo_combate as C  # noqa: E402
import velo_progresion as P  # noqa: E402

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
        "src/enemies/enemy_catalog.gd", "src/bosses/boss_catalog.gd",
        "src/progression/progression_catalog.gd",
        "src/combat/combat_sim.gd", "src/main.gd", "src/ui/hud.gd",
        "src/render/combat_renderer.gd",
        "assets/levels/e1m1.json", "assets/levels/e1m2.json",
        "assets/levels/e1m3.json", "assets/levels/e1m4.json",
        "assets/levels/e1m5.json", "assets/levels/e1secreto.json",
        "assets/ui/hoja_contacto_cartas_reliquias.png",
        "tests/reference/test_fase4_reference.py",
        "tests/reference/test_fase4_episodio.py",
        "tests/reference/velo_progresion.py",
        "tools/autoria_episodio1.py", "tools/validar_nivel.py",
        "docs/12-validacion-fase4.md"]:
    comprobar(os.path.isfile(os.path.join(RAIZ, ruta)), "falta " + ruta)

proyecto = leer("project.godot")
comprobar('config/version="0.5.0-fase4"' in proyecto,
          "versión no es 0.5.0-fase4")

# --- catálogos espejados: ids y números clave en el GDScript ---
gd_enemigos = leer("src/enemies/enemy_catalog.gd")
comprobar(len(C.ENEMIGOS) == 8, "bestiario Python sin 8 enemigos")
for tipo, defn in C.ENEMIGOS.items():
    comprobar('"%s":' % tipo in gd_enemigos,
              "enemy_catalog.gd sin " + tipo)
    for campo in ("vida", "velocidad", "dano"):
        comprobar('"%s": %s' % (campo, defn[campo]) in gd_enemigos
                  or '"%s": %s' % (campo, int(defn[campo]))
                  in gd_enemigos,
                  "enemy_catalog.gd %s.%s no espejado" % (tipo, campo))
    sprite = os.path.join(RAIZ, "assets", "sprites",
                          defn["sprite"] + ".png")
    comprobar(os.path.isfile(sprite), "sin sprite " + defn["sprite"])

gd_jefes = leer("src/bosses/boss_catalog.gd")
comprobar(len(P.JEFES) == 4, "catálogo Python sin 4 jefes")
for jefe, defn in P.JEFES.items():
    comprobar('"%s":' % jefe in gd_jefes, "boss_catalog.gd sin " + jefe)
    comprobar('"vida": %s' % defn["vida"] in gd_jefes,
              "boss_catalog.gd %s.vida no espejado" % jefe)
    sprite = os.path.join(RAIZ, "assets", "sprites",
                          defn["sprite"] + ".png")
    comprobar(os.path.isfile(sprite), "sin sprite " + defn["sprite"])
comprobar(P.JEFES["portero"]["jugable"]
          and not any(P.JEFES[j]["jugable"] for j in P.JEFES
                      if j != "portero"),
          "solo el Portero debe ser jugable en Fase 4")

gd_prog = leer("src/progression/progression_catalog.gd")
comprobar(len(P.CARTAS) == 12, "Python sin 12 cartas")
comprobar(len(P.RELIQUIAS) == 8, "Python sin 8 reliquias")
comprobar(len(P.DIFICULTADES) == 4, "Python sin 4 dificultades")
for grupo, catalogo in (("dificultad", P.DIFICULTADES),
                        ("carta", P.CARTAS), ("reliquia", P.RELIQUIAS)):
    for ident in catalogo:
        comprobar('"%s":' % ident in gd_prog,
                  "progression_catalog.gd sin %s %s" % (grupo, ident))
for dif, defn in P.DIFICULTADES.items():
    comprobar('"dano_enemigo_mult": %s' % defn["dano_enemigo_mult"]
              in gd_prog, "dificultad %s no espejada" % dif)
for nombre in ("ofrecer_cartas", "ofrecer_reliquias",
               "aplicar_eleccion", "cartas_activas"):
    comprobar(nombre in gd_prog, "progression_catalog.gd sin " + nombre)
    comprobar(nombre in leer("src/main.gd"),
              "main.gd no usa el contrato " + nombre)

# --- arte cartas/reliquias: 512x512 RGBA, esquinas transparentes ---
try:
    from PIL import Image
    for prefijo, catalogo in (("carta", P.CARTAS),
                              ("reliquia", P.RELIQUIAS)):
        for ident in catalogo:
            ruta = os.path.join(RAIZ, "assets", "ui",
                                "%s_%s.png" % (prefijo, ident))
            comprobar(os.path.isfile(ruta), "falta arte " + ruta)
            if os.path.isfile(ruta):
                with Image.open(ruta) as img:
                    comprobar(img.size == (512, 512)
                              and img.mode == "RGBA",
                              "arte %s no es 512x512 RGBA" % ident)
                    alfa = img.getchannel("A")
                    esquinas = [alfa.getpixel(p) for p in
                                ((0, 0), (511, 0), (0, 511), (511, 511))]
                    comprobar(esquinas == [0, 0, 0, 0],
                              "arte %s con esquinas opacas" % ident)
except ImportError:
    print("AVISO: PIL no disponible, arte no comprobado por código")

# --- referencias res:// existentes ---
for carpeta, _, archivos in os.walk(os.path.join(RAIZ, "src")):
    for archivo in archivos:
        if not archivo.endswith((".gd", ".tscn")):
            continue
        texto = leer(os.path.relpath(os.path.join(carpeta, archivo),
                                     RAIZ))
        for ref in re.findall(r'res://([^"%]+)', texto):
            if "%" in ref:
                continue
            comprobar(os.path.exists(os.path.join(RAIZ, ref)),
                      "referencia rota res://%s en %s" % (ref, archivo))

# --- episodio 1: compila sin avisos, contenido por dificultad ---
esperado_vigia = {  # enemigos en Vigía (E1M5 sin contar el jefe)
    "e1m1": 16, "e1m2": 22, "e1m3": 26, "e1m4": 24, "e1m5": 11,
    "e1secreto": 16}
for nombre, enemigos_vigia in esperado_vigia.items():
    with open(os.path.join(RAIZ, "assets", "levels", nombre + ".json"),
              encoding="utf-8") as f:
        comp = V.compilar_nivel(V.cargar_nivel(json.load(f)))
    comprobar(comp["avisos"] == [],
              "%s con avisos: %s" % (nombre, comp["avisos"]))
    conteos = {}
    for dificultad in ("novicio", "vigia", "verdugo", "corona"):
        sim = C.CombateSim(comp, dificultad=dificultad)
        conteos[dificultad] = len(
            [e for e in sim.enemigos if not e.es_jefe])
    comprobar(conteos["vigia"] == enemigos_vigia,
              "%s enemigos Vigía %d != %d"
              % (nombre, conteos["vigia"], enemigos_vigia))
    if nombre != "e1m1":  # E1M1 es de Fase 3, sin flags de dificultad
        comprobar(conteos["verdugo"] > conteos["vigia"]
                  and conteos["corona"] >= conteos["verdugo"],
                  "%s sin escalado de enemigos por dificultad: %s"
                  % (nombre, conteos))
    print(nombre, "enemigos por dificultad:", conteos,
          "secretos:", comp["secretos_total"])
    if nombre == "e1m5":
        sim = C.CombateSim(comp)
        comprobar(sim.jefe_actual is not None
                  and sim.jefe_actual["id"] == "portero"
                  and sim.jefe_actual["vida_max"] == 900.0,
                  "E1M5 sin Portero de 900 HP")

res = subprocess.run(
    [sys.executable, "tools/validar_nivel.py"]
    + ["assets/levels/%s.json" % n for n in esperado_vigia],
    cwd=RAIZ, capture_output=True, text=True)
comprobar(res.returncode == 0,
          "validar_nivel rechazó el episodio: " + res.stdout[-400:])

# --- parser GDScript externo si está disponible ---
gdparse = None
for candidato in ("/tmp/gdvenv/bin/gdparse", "gdparse",
                  os.path.expanduser("~/.local/bin/gdparse")):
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
              "gdparse falló: " + (res.stderr or res.stdout)[-400:])
else:
    print("AVISO: gdparse no disponible, parseo no comprobado aquí")

# --- suites espejo ejecutadas (Fase 1-4 + episodio guionizado) ---
res = subprocess.run(
    [sys.executable, "-m", "unittest", "test_fase1_reference",
     "test_fase2_reference", "test_fase3_reference",
     "test_fase4_reference", "test_fase4_episodio"],
    cwd=os.path.join(RAIZ, "tests", "reference"),
    capture_output=True, text=True)
comprobar(res.returncode == 0, "suite espejo falló:\n" + res.stderr[-800:])
m = re.search(r"Ran (\d+) tests", res.stderr)
print("suite espejo:", m.group(0) if m else "?")

print("validate_fase4: %d comprobaciones, %d fallos"
      % (total, len(fallos)))
sys.exit(1 if fallos else 0)
