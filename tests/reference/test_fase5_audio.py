#!/usr/bin/env python3
"""Verificación por código del audio de la Fase 5 (VELO DE CENIZA).

Comprueba cada OGG de assets/audio/ contra el catálogo de
tools/generar_audio.py y el manifiesto:
  * ffprobe: códec Vorbis, 44100 Hz, canales según categoría
    (música/ambiente estéreo; SFX e interfaz mono para posicional 3D).
  * Pico máximo decodificado <= -1 dBFS (sin clipping, con margen tras
    el sobrepaso que puede introducir Vorbis).
  * RMS > -40 dBFS (ningún archivo mudo o casi).
  * Duración coherente con el manifiesto y con su categoría.
  * Silencio inicial: en SFX/interfaz, señal sobre -50 dBFS antes de
    60 ms; en loops, energía real en los primeros 250 ms.
  * Salto de loop medido en los loops: |x[0] - x[-1]| en dBFS. Debe ser
    <= -34 dBFS o no mayor que el percentil 99,9 del paso normal entre
    muestras contiguas (si el paso del loop es indistinguible de la
    pendiente normal de la onda, no hay clic; el diseño es periódico
    por construcción y lo que queda es residuo del códec).
  * src/audio/audio_manager.gd: sin class_name (autoload), buses
    Musica/Efectos/Ambiente/Interfaz, y todo nombre de audio que
    referencia existe como .ogg.

Uso: python3 tests/reference/test_fase5_audio.py
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent.parent
DIR_AUDIO = RAIZ / "assets" / "audio"
SR = 44100
UMBRAL_PICO_DB = -1.0
UMBRAL_SALTO_LOOP_DB = -34.0  # o p99,9 del paso normal, el mayor

fallos: list[str] = []
comprobaciones = 0


def check(condicion: bool, mensaje: str) -> None:
    global comprobaciones
    comprobaciones += 1
    if not condicion:
        fallos.append(mensaje)
        print(f"  FALLO: {mensaje}")


def cargar_catalogo() -> dict:
    ruta = RAIZ / "tools" / "generar_audio.py"
    spec = importlib.util.spec_from_file_location("generar_audio", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.CATALOGO


def ffprobe(ruta: Path) -> dict:
    salida = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=codec_name,sample_rate,channels",
         "-of", "json", str(ruta)],
        check=True, capture_output=True, text=True).stdout
    return json.loads(salida)["streams"][0]


def decodificar(ruta: Path, canales: int) -> np.ndarray:
    crudo = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(ruta),
         "-f", "f32le", "-ac", str(canales), "-ar", str(SR), "-"],
        check=True, capture_output=True).stdout
    return np.frombuffer(crudo, dtype=np.float32).reshape(-1, canales)


def db(x: float) -> float:
    return 20 * np.log10(x + 1e-12)


def main() -> int:
    catalogo = cargar_catalogo()
    manifiesto = json.loads((DIR_AUDIO / "manifest_audio.json").read_text())
    check(set(manifiesto) == set(catalogo),
          "el manifiesto y el catálogo de generar_audio.py coinciden")
    oggs_en_disco = {p.stem for p in DIR_AUDIO.glob("*.ogg")}
    check(oggs_en_disco == set(catalogo),
          f"los .ogg en disco son exactamente el catálogo "
          f"(sobran {sorted(oggs_en_disco - set(catalogo))}, "
          f"faltan {sorted(set(catalogo) - oggs_en_disco)})")

    print(f"{'archivo':36s} {'dur':>6s} {'pico':>7s} {'RMS':>7s} "
          f"{'sil.ini':>8s} {'salto loop':>11s} {'KiB':>8s}")
    peor_pico = (-999.0, "")
    peor_salto = (-999.0, "")
    total_bytes = 0
    for nombre, (_fn, categoria, es_loop, _q) in catalogo.items():
        ruta = DIR_AUDIO / f"{nombre}.ogg"
        canales = 2 if categoria in ("musica", "ambiente") else 1
        info = ffprobe(ruta)
        check(info["codec_name"] == "vorbis", f"{nombre}: códec vorbis")
        check(int(info["sample_rate"]) == SR, f"{nombre}: 44100 Hz")
        check(int(info["channels"]) == canales,
              f"{nombre}: {canales} canal(es)")
        x = decodificar(ruta, canales)
        dur = len(x) / SR
        pico = float(np.max(np.abs(x)))
        rms = float(np.sqrt(np.mean(x.astype(np.float64) ** 2)))
        check(db(pico) <= UMBRAL_PICO_DB,
              f"{nombre}: pico {db(pico):.2f} dBFS <= {UMBRAL_PICO_DB}")
        check(db(rms) > -40.0, f"{nombre}: RMS {db(rms):.2f} dBFS > -40")
        entrada = manifiesto[nombre]
        check(abs(dur - entrada["duracion_s"]) < 0.06,
              f"{nombre}: duración {dur:.3f} s = manifiesto")
        check(entrada["loop"] == es_loop
              and entrada["categoria"] == categoria
              and entrada["canales"] == canales,
              f"{nombre}: manifiesto coherente con el catálogo")
        if categoria == "musica":
            check(20.0 <= dur <= 65.0, f"{nombre}: tema de 20-65 s")
        elif categoria == "ambiente":
            check(dur >= 25.0, f"{nombre}: ambiente de >= 25 s")
        else:
            check(dur <= 4.0, f"{nombre}: SFX de <= 4 s")
        # silencio inicial
        envolvente = np.max(np.abs(x), axis=1)
        sobre = np.nonzero(envolvente > 10 ** (-50 / 20))[0]
        sil_ini_ms = (sobre[0] / SR * 1000) if len(sobre) else 9999.0
        if es_loop:
            energia_ini = float(np.max(envolvente[:int(0.25 * SR)]))
            check(db(energia_ini) > -40.0,
                  f"{nombre}: energía en los primeros 250 ms del loop")
        else:
            check(sil_ini_ms < 60.0,
                  f"{nombre}: silencio inicial {sil_ini_ms:.1f} ms < 60")
        # salto de loop
        salto_txt = "-"
        if es_loop:
            salto = float(np.max(np.abs(x[0] - x[-1])))
            pasos = np.abs(np.diff(x.astype(np.float64), axis=0))
            p999 = float(np.percentile(pasos, 99.9))
            limite = max(UMBRAL_SALTO_LOOP_DB, db(p999))
            salto_txt = f"{db(salto):.1f} dB"
            check(db(salto) <= limite,
                  f"{nombre}: salto de loop {db(salto):.2f} dBFS "
                  f"<= {limite:.2f} (p99,9 del paso normal "
                  f"{db(p999):.2f} dBFS)")
            if db(salto) > peor_salto[0]:
                peor_salto = (db(salto), nombre)
        if db(pico) > peor_pico[0]:
            peor_pico = (db(pico), nombre)
        total_bytes += ruta.stat().st_size
        print(f"{nombre:36s} {dur:6.2f} {db(pico):7.2f} {db(rms):7.2f} "
              f"{sil_ini_ms:7.1f}m {salto_txt:>11s} "
              f"{ruta.stat().st_size / 1024:8.1f}")

    # --- gestor ------------------------------------------------------------
    gestor = (RAIZ / "src" / "audio" / "audio_manager.gd").read_text()
    check(not re.search(r"^class_name", gestor, re.M),
          "audio_manager.gd sin class_name (autoload AudioManager)")
    check(gestor.startswith("extends Node"), "audio_manager.gd extends Node")
    for bus in ["Musica", "Efectos", "Ambiente", "Interfaz"]:
        check(f'"{bus}"' in gestor, f"gestor crea/usa el bus {bus}")
    for funcion in ["reproducir_musica", "reproducir_ambiente",
                    "ambiente_para_episodio", "sfx", "ui", "iniciar_bucle",
                    "detener_bucle", "procesar_eventos", "set_volumen",
                    "set_mute", "duck_musica"]:
        check(f"func {funcion}(" in gestor, f"gestor expone {funcion}()")
    # todo nombre de audio referenciado (valores de MUSICA_POR_ESTADO,
    # AMBIENTE_POR_NOMBRE y SFX_POR_EVENTO, y llamadas sfx/ui/bucle)
    # existe en el catálogo
    literales = set(re.findall(
        r'"(?:menu|exploracion|combate|jefe|victoria|derrota|viento|'
        r'catedral|galerias|coro_ahogado|corona)": "([a-z_]+)"', gestor))
    bloque = gestor.split("SFX_POR_EVENTO")[1].split("}")[0]
    literales |= set(re.findall(r': "([a-z_]+)"', bloque))
    literales |= set(re.findall(
        r'(?:sfx|ui|iniciar_bucle|detener_bucle)\("([a-z_]+)"', gestor))
    literales |= {"enemigo_%s_%s" % (f, a)
                  for f in ["humanoide", "bestia", "arana", "cuervo",
                            "piedra"]
                  for a in ["despertar", "dolor", "muerte"]}
    literales |= {"disparo_" + a for a in
                  ["daga", "escopeta", "ballesta", "cetro", "canon"]}
    for nombre in sorted(n for n in literales
                         if not n.endswith("_")):
        check(nombre in catalogo,
              f"el gestor referencia '{nombre}' y existe en el catálogo")
    for estado in ["menu", "exploracion", "combate", "jefe", "victoria",
                   "derrota"]:
        check(f'"{estado}"' in gestor, f"estado de música '{estado}'")

    print(f"\n{len(catalogo)} archivos, {total_bytes / 1048576:.2f} MiB; "
          f"peor pico {peor_pico[0]:.2f} dBFS ({peor_pico[1]}); "
          f"peor salto de loop {peor_salto[0]:.2f} dBFS ({peor_salto[1]})")
    print(f"{comprobaciones} comprobaciones, {len(fallos)} fallos")
    if fallos:
        print("RESULTADO: FALLO")
        return 1
    print("RESULTADO: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
