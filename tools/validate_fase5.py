#!/usr/bin/env python3
"""Validador Fase 5 (campaña completa): estructura, 24 niveles
compilados sin avisos con jefe correcto por episodio, 4 jefes
jugables con 3 fases espejados, guardado/perfil/ajustes, audio
(72 OGG + manifiesto), menús conectados sin botones muertos,
referencias res://, suites espejo Fase 1-5 ejecutadas y, si el
zip final existe, Godot 4.2.2 headless real desde extracción
limpia (importación + arranque 180 frames, 0 errores de script).
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "tests", "reference"))
import velo_reference as V  # noqa: E402
import velo_combate as C  # noqa: E402
import velo_progresion as P  # noqa: E402
import velo_guardado as G  # noqa: E402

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


NIVELES = ["e%dm%d" % (e, m) for e in range(1, 5)
           for m in range(1, 6)] + \
          ["e%dsecreto" % e for e in range(1, 5)]
JEFES_EPISODIO = {1: "portero", 2: "madre_aranas",
                  3: "cantor_mayor", 4: "vharok_heraldo"}

for ruta in ["src/main.gd", "src/ui/hud.gd",
             "src/combat/combat_sim.gd",
             "src/bosses/boss_catalog.gd",
             "src/save_system/save_codec.gd",
             "src/save_system/save_manager.gd",
             "src/audio/audio_manager.gd",
             "tools/autoria_episodios234.py",
             "tools/generar_audio.py",
             "tests/reference/test_fase5_niveles.py",
             "tests/reference/test_fase5_guardado.py",
             "tests/reference/test_fase5_audio.py",
             "tests/reference/test_fase5_snapshot.py",
             "tests/reference/velo_guardado.py",
             "assets/audio/manifest_audio.json",
             "docs/13-validacion-fase5.md"] + \
        ["assets/levels/%s.json" % n for n in NIVELES]:
    comprobar(os.path.isfile(os.path.join(RAIZ, ruta)),
              "falta " + ruta)

proyecto = leer("project.godot")
comprobar('config/version="0.6.0-fase5"' in proyecto,
          "versión no es 0.6.0-fase5")
comprobar('AudioManager="*res://src/audio/audio_manager.gd"'
          in proyecto, "autoload AudioManager no registrado")

# --- jefes: 4 jugables, 3 fases, tipos de cosa registrados ---
gd_jefes = leer("src/bosses/boss_catalog.gd")
gd_const = leer("src/core/constants.gd")
for jefe, defn in P.JEFES.items():
    comprobar(defn["jugable"] is True, jefe + " no jugable")
    comprobar(len(defn["fases"]) == 3, jefe + " sin 3 fases")
    comprobar('"jugable": true' in gd_jefes,
              "boss_catalog.gd sin jugable true")
    comprobar('"jefe_%s"' % jefe in gd_const,
              "constants.gd sin tipo jefe_" + jefe)
    comprobar("jefe_" + jefe in V.TIPOS_COSA,
              "velo_reference sin tipo jefe_" + jefe)
    sprite = os.path.join(RAIZ, "assets", "sprites",
                          defn["sprite"] + ".png")
    comprobar(os.path.isfile(sprite), "sin sprite " + defn["sprite"])

# --- 24 niveles: compilan sin avisos, jefe en M5, secretos ---
for nombre in NIVELES:
    with open(os.path.join(RAIZ, "assets", "levels",
                           nombre + ".json"), encoding="utf-8") as f:
        comp = V.compilar_nivel(V.cargar_nivel(json.load(f)))
    comprobar(comp["avisos"] == [],
              "%s con avisos: %s" % (nombre, comp["avisos"]))
    comprobar(1 <= comp["secretos_total"] <= 5,
              "%s secretos fuera de 1-5: %d"
              % (nombre, comp["secretos_total"]))
    sim = C.CombateSim(comp)
    if nombre.endswith("m5"):
        episodio = int(nombre[1])
        comprobar(sim.jefe_actual is not None
                  and sim.jefe_actual["id"]
                  == JEFES_EPISODIO[episodio],
                  "%s sin su jefe %s"
                  % (nombre, JEFES_EPISODIO[episodio]))
    print(nombre, "enemigos vigía:",
          len([e for e in sim.enemigos if not e.es_jefe]),
          "secretos:", comp["secretos_total"])

res = subprocess.run(
    [sys.executable, "tools/validar_nivel.py"]
    + ["assets/levels/%s.json" % n for n in NIVELES],
    cwd=RAIZ, capture_output=True, text=True)
comprobar(res.returncode == 0,
          "validar_nivel rechazó niveles: " + res.stdout[-400:])

# --- audio: 72 OGG con .import y manifiesto coherente ---
ogg = sorted(f for f in os.listdir(os.path.join(RAIZ, "assets",
                                                "audio"))
             if f.endswith(".ogg"))
comprobar(len(ogg) == 72, "audio: %d OGG != 72" % len(ogg))
for nombre in ogg:
    comprobar(os.path.isfile(os.path.join(
        RAIZ, "assets", "audio", nombre + ".import")),
        "sin .import " + nombre)
with open(os.path.join(RAIZ, "assets", "audio",
                       "manifest_audio.json"),
          encoding="utf-8") as f:
    manifiesto = json.load(f)
entradas = manifiesto if isinstance(manifiesto, list) \
    else manifiesto.get("archivos", manifiesto)
comprobar(len(entradas) == 72,
          "manifiesto audio con %d entradas" % len(entradas))

# --- menús/guardado/audio conectados en main+hud (sin muertos) ---
gd_main = leer("src/main.gd")
gd_hud = leer("src/ui/hud.gd")
for senal in ("continuar_partida", "abrir_campana", "abrir_cargar",
              "abrir_opciones", "abrir_creditos", "guardar_en",
              "cargar_de", "borrar_de", "nivel_elegido",
              "ajuste_cambiado", "volver_pantalla",
              "siguiente_episodio"):
    comprobar("signal " + senal in gd_hud,
              "hud.gd sin señal " + senal)
    comprobar("_hud." + senal + ".connect" in gd_main,
              "main.gd no conecta " + senal)
for nombre in ("mostrar_campana", "mostrar_ranuras",
               "mostrar_opciones", "mostrar_creditos",
               "mostrar_fin_campana"):
    comprobar("func " + nombre in gd_hud, "hud.gd sin " + nombre)
for nombre in ("SaveManager", "autoguardar", "restaurar_estado",
               "estado_guardable", "AudioManager.procesar_eventos",
               "AudioManager.reproducir_musica",
               "aplicar_nivel_completado", "corona_desbloqueada"):
    comprobar(nombre in gd_main, "main.gd sin " + nombre)
comprobar("func estado_guardable" in leer("src/combat/combat_sim.gd"),
          "combat_sim.gd sin snapshot")

# --- referencias res:// existentes ---
for carpeta, _, archivos in os.walk(os.path.join(RAIZ, "src")):
    for archivo in archivos:
        if not archivo.endswith((".gd", ".tscn")):
            continue
        texto = leer(os.path.relpath(
            os.path.join(carpeta, archivo), RAIZ))
        for m in re.finditer(r'res://([^"%]+)', texto):
            ref = m.group(1)
            # Plantillas con formato ("...e%dm%d.json"): el % corta
            # la captura; no son referencias literales.
            if texto[m.end():m.end() + 1] == "%" \
                    or ref.endswith("/"):
                continue
            comprobar(os.path.exists(os.path.join(RAIZ, ref)),
                      "referencia rota res://%s en %s"
                      % (ref, archivo))

# --- suites espejo Fase 1-5 ejecutadas ---
res = subprocess.run(
    [sys.executable, "-m", "unittest",
     "test_fase1_reference", "test_fase2_reference",
     "test_fase3_reference", "test_fase4_reference",
     "test_fase4_episodio", "test_fase5_niveles",
     "test_fase5_guardado", "test_fase5_audio",
     "test_fase5_snapshot"],
    cwd=os.path.join(RAIZ, "tests", "reference"),
    capture_output=True, text=True)
comprobar(res.returncode == 0,
          "suite espejo falló:\n" + res.stderr[-1200:])
m = re.search(r"Ran (\d+) tests", res.stderr)
print("suite espejo:", m.group(0) if m else "?")

# --- Godot headless real desde extracción limpia del zip ---
ruta_zip = os.path.join(
    os.path.dirname(RAIZ), "your_files",
    "velo-de-ceniza_fase5.zip")
godot = os.path.expanduser(
    "~/workspace/tools/godot-4.2.2/"
    "Godot_v4.2.2-stable_linux.x86_64")
if os.path.isfile(ruta_zip) and os.path.isfile(godot):
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(ruta_zip) as z:
            z.extractall(tmp)
        raiz_zip = tmp
        if not os.path.isfile(os.path.join(tmp, "project.godot")):
            for carpeta, _, archivos in os.walk(tmp):
                if "project.godot" in archivos:
                    raiz_zip = carpeta
                    break
        for args in (["--headless", "--import", "."],
                     ["--headless", "--quit-after", "180", "."]):
            res = subprocess.run([godot] + args, cwd=raiz_zip,
                                 capture_output=True, text=True,
                                 timeout=300)
            salida = res.stdout + res.stderr
            comprobar("SCRIPT ERROR" not in salida,
                      "Godot %s con errores de script:\n%s"
                      % (args[1], salida[-800:]))
        print("Godot headless desde zip: importación + 180 "
              "frames sin errores de script")
else:
    print("AVISO: zip final o Godot no presentes; verificación "
          "en motor desde zip pendiente de empaquetar")

print("validate_fase5: %d comprobaciones, %d fallos"
      % (total, len(fallos)))
sys.exit(1 if fallos else 0)
