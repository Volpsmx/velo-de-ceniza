#!/usr/bin/env python3
"""Validador Fase 6 (QA y entrega final) de VELO DE CENIZA v1.0.0.

Corre todo lo verificable en esta máquina:
- estructura, versión 1.0.0 en proyecto y presets, documentos finales;
- auditoría completa (tools/qa_fase6_auditoria.py): GDScript,
  referencias, señales, llamadas, botones, arte y audio;
- suites espejo completas (Fases 1-6) con unittest discover;
- fuzzing de invariantes (240 partidas x 1800 ticks por defecto);
- campaña completa simulada en Novicio (24 niveles en cadena);
- Godot 4.2.2 headless real desde extracción limpia del zip v1.0
  (importación + arranque 180 frames, 0 errores de script) y
  verificación del zip archivo por archivo contra el proyecto.

Uso:
  python3 tools/validate_fase6.py            # todo (tarda ~15 min)
  python3 tools/validate_fase6.py --rapido   # sin campaña ni fuzz
                                             # completo (iteración)

La campaña en Vigía/Verdugo/Corona es evidencia documentada en
docs/qa-fase6-sistemas.md (Vigía completada en cadena en una
corrida; el bot tiene varianza alta), no puerta automática aquí.
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Rutas configurables: VELO_ZIP (paquete final, opcional) y GODOT.
ZIP_FINAL = os.environ.get("VELO_ZIP") or os.path.join(
    os.path.dirname(RAIZ), "your_files", "velo-de-ceniza_v1.0.zip")
GODOT = os.environ.get("GODOT") or shutil.which("godot") or ""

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


def correr(args, cwd=RAIZ, timeout=1800):
    print("+", " ".join(args))
    res = subprocess.run(args, cwd=cwd, capture_output=True,
                         text=True, timeout=timeout)
    salida = (res.stdout or "") + (res.stderr or "")
    print("\n".join(salida.strip().splitlines()[-12:]))
    return res.returncode, salida


def archivos_paquete():
    """Archivos que deben ir en el zip v1.0 (relativos a RAIZ)."""
    excluidos_dirs = {".godot", "__pycache__"}
    resultado = []
    for carpeta, dirs, archivos in os.walk(RAIZ):
        dirs[:] = [d for d in dirs if d not in excluidos_dirs]
        rel_dir = os.path.relpath(carpeta, RAIZ)
        partes = [] if rel_dir == "." else rel_dir.split(os.sep)
        if "originales" in partes:
            dirs[:] = []
            continue
        for nombre in archivos:
            rel = os.path.normpath(os.path.join(rel_dir, nombre))
            if "/hoja_contacto" in rel or "/composicion" in rel:
                continue
            if nombre.endswith((".pyc", ".pyo")):
                continue
            resultado.append(rel)
    return sorted(resultado)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rapido", action="store_true",
                    help="omite campaña y fuzzing completo")
    args = ap.parse_args()

    # --- estructura y versión ---
    for ruta in ["README.md", "README-TECNICO.md", "CHANGELOG.md",
                 "docs/14-validacion-fase6-entrega-final.md",
                 "docs/15-primera-apertura-godot.md",
                 "docs/qa-fase6-sistemas.md",
                 "docs/qa-fase6-auditoria.md",
                 "docs/qa-fase6-capturas.md",
                 "tools/qa_fase6_sistemas.py",
                 "tools/qa_fase6_auditoria.py",
                 "tools/captura_qa.gd",
                 "tests/reference/test_fase6_sistemas.py",
                 "assets/ui/fondo_titulo.png",
                 "assets/ui/emblema_velo.png",
                 "assets/fonts/NotoSerifDisplay-ExtraBold.ttf"]:
        comprobar(os.path.isfile(os.path.join(RAIZ, ruta)),
                  "falta " + ruta)
    proyecto = leer("project.godot")
    comprobar('config/version="1.0.0"' in proyecto,
              "project.godot sin versión 1.0.0")
    presets = leer("export_presets.cfg")
    comprobar(presets.count("1.0.0") >= 4,
              "export_presets.cfg sin 1.0.0 en los presets")
    comprobar("originales" in presets,
              "presets sin exclusión de originales")
    for nombre in ("Windows Desktop", "Linux", "macOS", "Android"):
        comprobar('name="%s"' % nombre in presets,
                  "preset ausente: " + nombre)
    niveles = ["e%dm%d" % (e, m) for e in range(1, 5)
               for m in range(1, 6)] + \
              ["e%dsecreto" % e for e in range(1, 5)]
    for n in niveles:
        comprobar(os.path.isfile(os.path.join(
            RAIZ, "assets/levels/%s.json" % n)), "falta nivel " + n)

    # --- auditoría completa ---
    rc, _ = correr([sys.executable, "tools/qa_fase6_auditoria.py"],
                   timeout=900)
    comprobar(rc == 0, "auditoría Fase 6 con errores duros")

    # --- suites espejo completas ---
    rc, salida = correr(
        [sys.executable, "-m", "unittest", "discover",
         "-p", "test_*.py"],
        cwd=os.path.join(RAIZ, "tests", "reference"), timeout=1800)
    comprobar(rc == 0, "suite espejo completa falló")
    m = re.search(r"Ran (\d+) tests", salida)
    print("suite espejo:", m.group(0) if m else "?")

    # --- campaña + fuzzing ---
    if args.rapido:
        print("AVISO --rapido: campaña y fuzzing completo omitidos; "
              "evidencia en docs/qa-fase6-sistemas.md")
        rc, _ = correr([sys.executable, "tools/qa_fase6_sistemas.py",
                        "fuzz", "--partidas", "24", "--ticks", "600"],
                       timeout=900)
        comprobar(rc == 0, "fuzzing corto con violaciones")
    else:
        rc, _ = correr([sys.executable, "tools/qa_fase6_sistemas.py",
                        "campana", "--dificultades", "novicio"],
                       timeout=3600)
        comprobar(rc == 0, "campaña Novicio no completada")
        rc, _ = correr([sys.executable, "tools/qa_fase6_sistemas.py",
                        "fuzz", "--partidas", "240",
                        "--ticks", "1800"], timeout=3600)
        comprobar(rc == 0, "fuzzing con violaciones")

    # --- zip final: contenido exacto + Godot desde extracción limpia ---
    if not os.path.isfile(ZIP_FINAL):
        if os.environ.get("VELO_ZIP"):
            comprobar(False, "falta el paquete final " + ZIP_FINAL)
        else:
            print("AVISO: sin zip final; se omite su comparación")
    else:
        esperados = archivos_paquete()
        with zipfile.ZipFile(ZIP_FINAL) as z:
            nombres = sorted(n for n in z.namelist()
                             if not n.endswith("/"))
            comprobar(nombres == esperados,
                      "zip no coincide con el proyecto: "
                      "solo-zip=%s solo-proyecto=%s" % (
                          sorted(set(nombres) - set(esperados))[:8],
                          sorted(set(esperados) - set(nombres))[:8]))
            discrepancias = 0
            for n in nombres:
                datos_zip = z.read(n)
                with open(os.path.join(RAIZ, n), "rb") as f:
                    datos_disco = f.read()
                if hashlib.sha256(datos_zip).digest() != \
                        hashlib.sha256(datos_disco).digest():
                    discrepancias += 1
                    print("HASH DISTINTO:", n)
            comprobar(discrepancias == 0,
                      "%d archivos con hash distinto en el zip"
                      % discrepancias)
            comprobar(not any("__pycache__" in n or
                              "/originales/" in n or
                              "/hoja_contacto" in n or
                              "/composicion" in n for n in nombres),
                      "zip con __pycache__, originales u hojas")
            print("zip v1.0: %d archivos, %.2f MiB" % (
                len(nombres),
                os.path.getsize(ZIP_FINAL) / 1048576.0))

    # --- Godot real sobre una copia limpia del proyecto ---
    comprobar(os.path.isfile(GODOT),
              "Godot no encontrado (define la variable GODOT)")
    if os.path.isfile(GODOT):
        with tempfile.TemporaryDirectory() as tmp:
            copia = os.path.join(tmp, "proyecto")
            if os.path.isfile(ZIP_FINAL):
                with zipfile.ZipFile(ZIP_FINAL) as z:
                    z.extractall(copia)
            else:
                shutil.copytree(RAIZ, copia, ignore=shutil.ignore_patterns(
                    ".godot", ".git", "__pycache__"))
            for nombre, godot_args in (
                    ("importación", ["--import"]),
                    ("prueba de niveles",
                     ["res://tests/godot/prueba_niveles.tscn"])):
                rc, salida = correr(
                    [GODOT, "--headless", "--path", copia,
                     "--audio-driver", "Dummy"] + godot_args,
                    timeout=900)
                comprobar(rc == 0, "Godot %s exit %d" % (nombre, rc))
                comprobar("SCRIPT ERROR" not in salida,
                          "Godot %s con errores de script" % nombre)

    print("validate_fase6: %d comprobaciones, %d fallos"
          % (total, len(fallos)))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
