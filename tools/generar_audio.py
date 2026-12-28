#!/usr/bin/env python3
"""Generador de audio original de VELO DE CENIZA (Fase 5).

Sintetiza TODO el audio del juego localmente con numpy/scipy y lo codifica
a OGG Vorbis con ffmpeg/libvorbis. Sin samples ni material con copyright:
cada sonido nace de osciladores aditivos, ruido filtrado y envolventes.

Identidad (docs/01-diseno-juego.md §11, docs/05-direccion-artistica.md):
catedral bajo ceniza — drones graves en Re, órgano y coro sintetizados,
campanas inarmónicas, percusión ritual en combate/jefe.

Loops limpios por construcción:
  * Las frecuencias de drones/pads se cuantizan a un número entero de
    ciclos por duración del loop (f = round(f*T)/T).
  * El ruido de fondo es periódico (FFT con fase aleatoria y magnitud
    moldeada en frecuencia; filtrar en frecuencia conserva la periodicidad).
  * Campanas, golpes y colas de reverberación se suman con wrap-around
    (la cola que pasa del final reaparece al principio), así el punto de
    loop es continuo en valor y derivada.
  * La reverberación de los loops es convolución circular (FFT).

Uso:
    python3 tools/generar_audio.py            # genera assets/audio/*.ogg
    python3 tools/generar_audio.py --solo musica_menu,disparo_escopeta

Salida: assets/audio/*.ogg + assets/audio/manifest_audio.json
Verificación: tests/reference/test_fase5_audio.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 44100
RAIZ = Path(__file__).resolve().parent.parent
DIR_AUDIO = RAIZ / "assets" / "audio"

# ---------------------------------------------------------------- utilidades


def rng_de(nombre: str) -> np.random.Generator:
    """RNG determinista por nombre: regenerar da el mismo audio."""
    semilla = int(hashlib.sha256(nombre.encode()).hexdigest()[:8], 16)
    return np.random.default_rng(semilla)


def midi(m: float) -> float:
    return 440.0 * 2.0 ** ((m - 69.0) / 12.0)


def t_de(n: int) -> np.ndarray:
    return np.arange(n) / SR


def db_a_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


def normalizar(x: np.ndarray, pico_db: float) -> np.ndarray:
    pico = np.max(np.abs(x))
    if pico <= 0:
        return x
    return x * (db_a_lin(pico_db) / pico)


def suave_clip(x: np.ndarray, drive: float = 1.15) -> np.ndarray:
    return np.tanh(x * drive) / np.tanh(drive)


def suma_wrap(buf: np.ndarray, sig: np.ndarray, inicio: int) -> None:
    """Suma `sig` (mono o estéreo) en `buf` envolviendo al llegar al final.

    Es la pieza que hace los loops continuos: una campana golpeada cerca
    del final deja su cola al principio del loop, como sonaría al repetir.
    """
    n = buf.shape[0]
    idx = (inicio + np.arange(sig.shape[0])) % n
    if buf.ndim == 2 and sig.ndim == 1:
        sig = np.column_stack([sig, sig])
    np.add.at(buf, idx, sig)


def env_exp(dur: float, tau: float) -> np.ndarray:
    return np.exp(-t_de(int(dur * SR)) / tau)


def env_ataque_caida(dur: float, ataque: float, tau: float) -> np.ndarray:
    n = int(dur * SR)
    t = t_de(n)
    return (1.0 - np.exp(-t / max(ataque, 1e-4))) * np.exp(-t / tau)


def filtro(x: np.ndarray, tipo: str, fc, orden: int = 4) -> np.ndarray:
    sos = signal.butter(orden, fc, btype=tipo, fs=SR, output="sos")
    return signal.sosfilt(sos, x, axis=0)


def ruido(rng: np.random.Generator, dur: float) -> np.ndarray:
    return rng.standard_normal(int(dur * SR))


def ruido_periodico(rng: np.random.Generator, dur: float, molde,
                    estereo: bool = True) -> np.ndarray:
    """Ruido exactamente periódico de `dur` segundos.

    `molde(f_hz)` devuelve la magnitud espectral deseada; filtrar así en
    frecuencia no rompe la periodicidad (a diferencia de un IIR).
    """
    n = int(round(dur * SR))
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    mag = molde(freqs)
    mag[0] = 0.0
    canales = []
    for _ in range(2 if estereo else 1):
        fase = rng.uniform(0, 2 * np.pi, len(freqs))
        esp = mag * np.exp(1j * fase)
        x = np.fft.irfft(esp, n)
        x /= (np.max(np.abs(x)) + 1e-12)
        canales.append(x)
    return np.column_stack(canales) if estereo else canales[0]


def resp_lp(f: np.ndarray, fc: float, orden: int = 2) -> np.ndarray:
    return 1.0 / np.sqrt(1.0 + (f / fc) ** (2 * orden))


def resp_hp(f: np.ndarray, fc: float, orden: int = 2) -> np.ndarray:
    return 1.0 / np.sqrt(1.0 + (fc / np.maximum(f, 1e-6)) ** (2 * orden))


def resp_bp(f: np.ndarray, f_lo: float, f_hi: float) -> np.ndarray:
    return resp_hp(f, f_lo) * resp_lp(f, f_hi)


def reverb_circular(x: np.ndarray, rng: np.random.Generator,
                    dur_ir: float = 2.8, mezcla: float = 0.35,
                    lp_hz: float = 3800.0) -> np.ndarray:
    """Reverberación de catedral por convolución circular (conserva loop)."""
    n = x.shape[0]
    m = int(dur_ir * SR)
    t = t_de(m)
    ir = rng.standard_normal((m, 2)) * np.exp(-t / (dur_ir / 3.5))[:, None]
    ir = filtro(ir, "lowpass", lp_hz, 2)
    ir /= np.sqrt(np.sum(ir ** 2) + 1e-12)
    humedo = np.empty_like(x)
    for c in range(2):
        humedo[:, c] = np.fft.irfft(
            np.fft.rfft(x[:, c]) * np.fft.rfft(ir[:, c], n), n)
    return (1.0 - mezcla) * x + mezcla * humedo * 2.2


def reverb_lineal(x: np.ndarray, rng: np.random.Generator,
                  dur_ir: float = 1.6, mezcla: float = 0.3,
                  lp_hz: float = 4200.0) -> np.ndarray:
    """Reverberación para SFX (no loop): convolución lineal truncada a x."""
    m = int(dur_ir * SR)
    t = t_de(m)
    ir = rng.standard_normal(m) * np.exp(-t / (dur_ir / 3.5))
    ir = filtro(ir, "lowpass", lp_hz, 2)
    ir /= np.sqrt(np.sum(ir ** 2) + 1e-12)
    humedo = signal.fftconvolve(x, ir)[: len(x)] * 2.2
    return (1.0 - mezcla) * x + mezcla * humedo


# ------------------------------------------------- instrumentos (loops)


def tono_periodico(freq: float, dur: float, armonicos, fase: float = 0.0,
                   detune_cents: float = 0.0) -> np.ndarray:
    """Tono aditivo con frecuencia cuantizada a ciclos enteros del loop."""
    n = int(round(dur * SR))
    f = round(freq * dur) / dur * 2.0 ** (detune_cents / 1200.0)
    # el detune rompe la cuantización: se cuantiza después de aplicarlo
    f = round(f * dur) / dur
    t = t_de(n)
    x = np.zeros(n)
    for mult, amp in armonicos:
        x += amp * np.sin(2 * np.pi * f * mult * t + fase * mult)
    return x


ARMONICOS_ORGANO = [(1, 1.0), (2, 0.55), (3, 0.30), (4, 0.22), (6, 0.10),
                    (8, 0.06)]
ARMONICOS_DRONE = [(1, 1.0), (2, 0.35), (3, 0.12), (4, 0.05)]


def pesos_coro(freq: float, vocal: str = "ah"):
    """Pesos armónicos con formantes vocálicos (coro sintetizado)."""
    formantes = {"ah": [(730, 1.0), (1090, 0.6), (2440, 0.25)],
                 "oh": [(570, 1.0), (840, 0.5), (2410, 0.15)],
                 "oo": [(440, 1.0), (1020, 0.3), (2240, 0.08)]}[vocal]
    pares = []
    for k in range(1, 24):
        fh = freq * k
        if fh > 6000:
            break
        w = sum(a * np.exp(-0.5 * ((fh - fc) / (fc * 0.35)) ** 2)
                for fc, a in formantes)
        pares.append((k, w / k ** 0.7))
    pico = max(a for _, a in pares) or 1.0
    return [(k, a / pico) for k, a in pares]


def pad_acordes(acordes, dur_bar: float, dur_total: float, tipo: str,
                ganancia: float, xf: float = 1.6,
                vocal: str = "ah") -> np.ndarray:
    """Pad estéreo de acordes (listas de notas MIDI) con crossfade entre
    compases, envolviendo del último acorde al primero (loop continuo)."""
    n = int(round(dur_total * SR))
    buf = np.zeros((n, 2))
    n_xf = int(xf * SR)
    for i, acorde in enumerate(acordes):
        inicio = int(round(i * dur_bar * SR))
        largo = int(round(dur_bar * SR)) + 2 * n_xf
        seg = np.zeros((largo, 2))
        t = t_de(largo)
        for nota in acorde:
            f = midi(nota)
            arm = (ARMONICOS_ORGANO if tipo == "organo"
                   else pesos_coro(f, vocal))
            for c, det in enumerate((-4.0, 4.0)):
                # tono del segmento: frecuencia cuantizada al loop total
                fq = round(f * 2 ** (det / 1200.0) * dur_total) / dur_total
                vib = 1.0
                if tipo == "coro":
                    # vibrato de 5 Hz cuantizado al loop: fase integrada
                    f_vib = round(5.0 * dur_total) / dur_total
                    fase_vib = 2 * np.pi * f_vib * (inicio / SR + t)
                    vib = 1.0 + 0.004 * np.sin(fase_vib + nota)
                for mult, amp in arm:
                    seg[:, c] += amp * np.sin(
                        2 * np.pi * fq * mult * vib * t
                        + 2 * np.pi * fq * mult * (inicio - n_xf) / SR)
        seg /= max(len(acorde), 1)
        # ventana trapezoidal con crossfade de entrada/salida
        ventana = np.ones(largo)
        rampa = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n_xf))
        ventana[:n_xf] = rampa
        ventana[-n_xf:] = rampa[::-1]
        suma_wrap(buf, seg * ventana[:, None] * ganancia, inicio - n_xf)
    return buf


def drone(nota_midi: float, dur: float, ganancia: float,
          quinta: bool = True) -> np.ndarray:
    n = int(round(dur * SR))
    buf = np.zeros((n, 2))
    for c, det in enumerate((-5.0, 5.0)):
        buf[:, c] += tono_periodico(midi(nota_midi), dur, ARMONICOS_DRONE,
                                    detune_cents=det)
        buf[:, c] += 0.6 * tono_periodico(midi(nota_midi + 12), dur,
                                          ARMONICOS_DRONE, detune_cents=-det)
        if quinta:
            buf[:, c] += 0.35 * tono_periodico(midi(nota_midi + 19), dur,
                                               ARMONICOS_DRONE)
    # respiración lenta: LFO cuantizado al loop
    t = t_de(n)
    f_lfo = round(0.07 * dur) / dur
    buf *= (0.85 + 0.15 * np.sin(2 * np.pi * f_lfo * t))[:, None]
    return buf * ganancia


def campana_en(buf: np.ndarray, freq: float, inicio_s: float,
               ganancia: float, tau: float = 2.2, paneo: float = 0.0) -> None:
    """Campana inarmónica golpeada en `inicio_s`, cola con wrap-around."""
    dur = min(tau * 6, 14.0)
    n = int(dur * SR)
    t = t_de(n)
    parciales = [(1.0, 1.0), (2.02, 0.55), (2.74, 0.38), (3.76, 0.24),
                 (5.40, 0.10), (0.5, 0.45)]
    x = np.zeros(n)
    for mult, amp in parciales:
        x += amp * np.sin(2 * np.pi * freq * mult * t) * np.exp(
            -t / (tau / (0.6 + 0.5 * mult)))
    x *= 1.0 - np.exp(-t / 0.002)
    est = np.column_stack([x * np.sqrt(0.5 * (1 - paneo)),
                           x * np.sqrt(0.5 * (1 + paneo))])
    suma_wrap(buf, est * ganancia, int(inicio_s * SR))


def tambor_en(buf: np.ndarray, rng: np.random.Generator, inicio_s: float,
              ganancia: float, f0: float = 92.0) -> None:
    """Tambor ritual grave: seno con caída de tono + golpe de piel."""
    dur = 0.9
    n = int(dur * SR)
    t = t_de(n)
    f = f0 * (0.55 + 0.45 * np.exp(-t / 0.06))
    fase = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(fase) * np.exp(-t / 0.28)
    piel = filtro(ruido(rng, dur), "bandpass", [180, 900], 2)
    piel /= np.max(np.abs(piel)) + 1e-12
    x += 0.35 * piel * np.exp(-t / 0.05)
    suma_wrap(buf, x * ganancia, int(inicio_s * SR))


def sacudida_en(buf: np.ndarray, rng: np.random.Generator, inicio_s: float,
                ganancia: float) -> None:
    """Shaker ritual: ráfaga corta de ruido agudo."""
    dur = 0.22
    x = filtro(ruido(rng, dur), "highpass", 5200, 2)
    x /= np.max(np.abs(x)) + 1e-12
    t = t_de(len(x))
    x *= (1 - np.exp(-t / 0.008)) * np.exp(-t / 0.055)
    suma_wrap(buf, x * ganancia, int(inicio_s * SR))


def golpe_metal_en(buf: np.ndarray, inicio_s: float, ganancia: float,
                   freq: float = 1244.0) -> None:
    dur = 1.4
    t = t_de(int(dur * SR))
    x = np.zeros_like(t)
    for mult, amp in [(1, 1), (1.51, 0.6), (2.09, 0.4), (2.94, 0.25)]:
        x += amp * np.sin(2 * np.pi * freq * mult * t) * np.exp(
            -t / (0.5 / mult))
    suma_wrap(buf, x * ganancia * 0.4, int(inicio_s * SR))


def bajo_en(buf: np.ndarray, nota_midi: float, inicio_s: float,
            dur_nota: float, ganancia: float) -> None:
    """Nota de bajo aserrada filtrada (pulso de combate)."""
    n = int((dur_nota + 0.25) * SR)
    t = t_de(n)
    f = midi(nota_midi)
    x = np.zeros(n)
    for k in range(1, 9):
        x += np.sin(2 * np.pi * f * k * t) / k
    x = filtro(x, "lowpass", 520, 2)
    x /= np.max(np.abs(x)) + 1e-12
    x *= (1 - np.exp(-t / 0.006)) * np.exp(-t / (dur_nota * 0.75))
    suma_wrap(buf, x * ganancia, int(inicio_s * SR))


def ventana_loop(dur: float, entra: float, sale: float) -> np.ndarray:
    """Ventana suave sobre la fase del loop (0..1): entra/sale en fracción.
    Periódica por construcción (cosenos sobre la fase)."""
    n = int(round(dur * SR))
    fase = np.arange(n) / n
    w = np.ones(n)
    if entra > 0:
        m = fase < entra
        w[m] = 0.5 - 0.5 * np.cos(np.pi * fase[m] / entra)
    if sale < 1:
        m = fase > sale
        w[m] = 0.5 + 0.5 * np.cos(np.pi * (fase[m] - sale) / (1 - sale))
    return w


# ------------------------------------------------------------------- música
# Acordes en Re menor / frigio. Notas MIDI.
DM = [50, 53, 57, 62]
DM_BAJO = [38, 50, 53, 57]
BB = [46, 50, 53, 58]
GM = [43, 55, 58, 62]
A_MAY = [45, 49, 52, 57]
EB = [51, 55, 58, 63]
F_MAY = [53, 57, 60, 65]
C_MAY = [48, 52, 55, 60]
CS_DIM = [49, 52, 55, 58]


def musica_menu() -> np.ndarray:
    """48 s, 60 bpm, 12 compases: órgano + drone + coro que entra + campanas."""
    rng = rng_de("musica_menu")
    dur, bar = 48.0, 4.0
    prog = [DM, DM, BB, GM, DM, DM, BB, A_MAY, DM, BB, GM, A_MAY]
    x = drone(38, dur, 0.30)
    x += pad_acordes(prog, bar, dur, "organo", 0.16)
    coro = pad_acordes(prog, bar, dur, "coro", 0.20, xf=2.2, vocal="oh")
    x += coro * ventana_loop(dur, 0.30, 0.88)[:, None]
    # melodía de campana escasa (Re menor), una nota por compás aprox.
    melodia = [(0.0, 74), (8.0, 72), (16.0, 70), (24.0, 69), (28.0, 74),
               (36.0, 77), (42.0, 74)]
    for inicio, nota in melodia:
        campana_en(x, midi(nota), inicio, 0.16, tau=3.0,
                   paneo=0.3 if int(inicio) % 16 == 0 else -0.3)
    campana_en(x, midi(50), 0.0, 0.20, tau=4.5)  # campana grave de apertura
    x = reverb_circular(x, rng, 3.2, 0.38)
    return normalizar(suave_clip(x), -2.0)


def musica_exploracion() -> np.ndarray:
    """48 s, 60 bpm: frigio (Re–Mi bemol), casi sin coro, viento de ceniza."""
    rng = rng_de("musica_exploracion")
    dur, bar = 48.0, 4.0
    prog = [DM, EB, DM, GM, DM, EB, BB, A_MAY, DM, GM, EB, A_MAY]
    x = drone(38, dur, 0.34)
    x += pad_acordes(prog, bar, dur, "organo", 0.11, xf=2.4)
    coro = pad_acordes(prog, bar, dur, "coro", 0.12, xf=2.6, vocal="oo")
    x += coro * ventana_loop(dur, 0.55, 0.95)[:, None]
    viento = ruido_periodico(rng, dur,
                             lambda f: resp_bp(f, 180, 1400) / (1 + f / 300))
    t = t_de(len(viento))
    f_lfo = round(0.05 * dur) / dur
    viento *= (0.6 + 0.4 * np.sin(2 * np.pi * f_lfo * t))[:, None]
    x += viento * 0.05
    for inicio, nota in [(4.0, 69), (20.0, 75), (32.0, 74), (44.0, 70)]:
        campana_en(x, midi(nota), inicio, 0.11, tau=3.4,
                   paneo=-0.4 if inicio < 24 else 0.4)
    x = reverb_circular(x, rng, 3.4, 0.42)
    return normalizar(suave_clip(x), -2.0)


def _percusion_ritual(x, rng, dur, bar, patron_tambor, patron_shaker,
                      gan_tambor=0.55, gan_shaker=0.10):
    """Patrones en fracciones de compás, repetidos cada compás."""
    n_bares = int(round(dur / bar))
    for b in range(n_bares):
        for frac, acento in patron_tambor:
            tambor_en(x, rng, (b + frac) * bar, gan_tambor * acento)
        for frac, acento in patron_shaker:
            sacudida_en(x, rng, (b + frac) * bar, gan_shaker * acento)


def musica_combate() -> np.ndarray:
    """32 s, 120 bpm, 16 compases: tambor ritual, bajo pulsante, órgano
    en golpes, coro que canta en los acentos."""
    rng = rng_de("musica_combate")
    dur, bar = 32.0, 2.0
    prog = [DM, DM, DM, EB, DM, DM, BB, A_MAY] * 2
    x = drone(38, dur, 0.22, quinta=False)
    x += pad_acordes(prog, bar, dur, "organo", 0.10, xf=0.35)
    coro = pad_acordes(prog, bar, dur, "coro", 0.16, xf=0.5, vocal="ah")
    x += coro * ventana_loop(dur, 0.45, 0.97)[:, None]
    _percusion_ritual(
        x, rng, dur, bar,
        patron_tambor=[(0.0, 1.0), (0.375, 0.55), (0.5, 0.85), (0.875, 0.6)],
        patron_shaker=[(i / 8, 0.5 + 0.5 * (i % 2 == 0)) for i in range(8)])
    # bajo en corcheas: raíz del acorde, quinta en el último tiempo
    raices = [38, 38, 38, 39, 38, 38, 34, 33] * 2
    for b, raiz in enumerate(raices):
        for i in range(8):
            nota = raiz + (7 if i == 7 else 0) + (12 if i % 4 == 2 else 0)
            bajo_en(x, nota, (b + i / 8) * bar, bar / 8, 0.30)
    for b in range(0, 16, 4):
        golpe_metal_en(x, b * bar, 0.30, freq=midi(86))
    x = reverb_circular(x, rng, 2.2, 0.30)
    return normalizar(suave_clip(x, 1.3), -2.0)


def musica_jefe() -> np.ndarray:
    """~27,4 s, 140 bpm, 16 compases: tritono, campana grave cada 2
    compases, percusión densa, coro en cluster frigio."""
    rng = rng_de("musica_jefe")
    bar = 60.0 / 140.0 * 4
    dur = bar * 16
    prog = [DM, EB, DM, CS_DIM, DM, EB, BB, A_MAY] * 2
    x = drone(38, dur, 0.26, quinta=False)
    x += pad_acordes(prog, bar, dur, "organo", 0.11, xf=0.3)
    x += pad_acordes(prog, bar, dur, "coro", 0.17, xf=0.45, vocal="ah")
    _percusion_ritual(
        x, rng, dur, bar,
        patron_tambor=[(0.0, 1.0), (0.25, 0.5), (0.5, 0.9), (0.75, 0.65),
                       (0.875, 0.8)],
        patron_shaker=[(i / 16, 0.4 + 0.6 * (i % 4 == 0)) for i in range(16)],
        gan_tambor=0.62, gan_shaker=0.08)
    raices = [38, 39, 38, 37, 38, 39, 34, 33] * 2
    for b, raiz in enumerate(raices):
        for i in range(8):
            nota = raiz + (6 if i == 6 else 0)  # tritono: la marca del jefe
            bajo_en(x, nota, (b + i / 8) * bar, bar / 8, 0.32)
    for b in range(0, 16, 2):
        campana_en(x, midi(38), b * bar, 0.30, tau=2.6)
    x = reverb_circular(x, rng, 2.4, 0.32)
    return normalizar(suave_clip(x, 1.3), -4.2)  # RMS a la par del resto


def musica_victoria() -> np.ndarray:
    """24 s, 80 bpm, 8 compases: luz tras el jefe — Fa mayor modal,
    arpegio de campanas, coro abierto. Loop para fin de nivel/episodio."""
    rng = rng_de("musica_victoria")
    dur, bar = 24.0, 3.0
    prog = [F_MAY, BB, F_MAY, C_MAY, F_MAY, BB, GM, A_MAY]
    x = drone(41, dur, 0.20)
    x += pad_acordes(prog, bar, dur, "organo", 0.15, xf=1.2)
    x += pad_acordes(prog, bar, dur, "coro", 0.18, xf=1.4, vocal="ah")
    arpegio = [65, 69, 72, 77, 72, 69]
    for b in range(8):
        for i, nota in enumerate(arpegio):
            campana_en(x, midi(nota), (b + i / 6) * bar, 0.07, tau=1.6,
                       paneo=-0.5 + i / 5)
    tambor_en(x, rng, 0.0, 0.35, f0=78)
    tambor_en(x, rng, 12.0, 0.35, f0=78)
    x = reverb_circular(x, rng, 3.0, 0.38)
    return normalizar(suave_clip(x), -2.0)


def musica_derrota() -> np.ndarray:
    """24 s, 50 bpm: descenso Re–Do–Si bemol–La, campana que se apaga,
    coro que se retira. Loop de muerte/derrota."""
    rng = rng_de("musica_derrota")
    dur, bar = 24.0, 4.8
    prog = [DM, C_MAY, BB, A_MAY, DM]
    x = drone(38, dur, 0.32)
    x += pad_acordes(prog, bar, dur, "organo", 0.13, xf=2.0)
    coro = pad_acordes(prog, bar, dur, "coro", 0.16, xf=2.2, vocal="oo")
    x += coro * ventana_loop(dur, 0.05, 0.70)[:, None]
    for inicio, nota, g in [(0.0, 62, 0.22), (4.8, 60, 0.18), (9.6, 58, 0.15),
                            (14.4, 57, 0.12), (19.2, 50, 0.20)]:
        campana_en(x, midi(nota), inicio, g, tau=3.6)
    x = reverb_circular(x, rng, 3.6, 0.45)
    return normalizar(suave_clip(x), -2.0)


# ----------------------------------------------------------------- ambientes


def _goteo_en(buf, rng, inicio_s, ganancia, paneo):
    """Gota de agua en piedra: seno breve con caída de tono + eco corto."""
    dur = 0.5
    t = t_de(int(dur * SR))
    f = 1400 * (0.6 + 0.4 * np.exp(-t / 0.02)) * rng.uniform(0.85, 1.2)
    fase = 2 * np.pi * np.cumsum(np.full_like(t, f)) / SR
    x = np.sin(fase) * np.exp(-t / 0.07)
    est = np.column_stack([x * np.sqrt(0.5 * (1 - paneo)),
                           x * np.sqrt(0.5 * (1 + paneo))])
    suma_wrap(buf, est * ganancia, int(inicio_s * SR))
    suma_wrap(buf, est * ganancia * 0.35, int((inicio_s + 0.23) * SR))


def ambiente_viento_ceniza() -> np.ndarray:
    """30 s: viento con ceniza sobre la catedral (exterior / menú)."""
    rng = rng_de("ambiente_viento_ceniza")
    dur = 30.0
    x = ruido_periodico(rng, dur,
                        lambda f: resp_bp(f, 90, 2600) / (1 + f / 220))
    t = t_de(len(x))
    for c in range(2):
        f1 = round(0.06 * dur) / dur
        f2 = round(0.17 * dur) / dur
        x[:, c] *= (0.62 + 0.26 * np.sin(2 * np.pi * f1 * t + c * 1.7)
                    + 0.12 * np.sin(2 * np.pi * f2 * t + c))
    # silbido lejano entre torres: banda estrecha modulada
    silbido = ruido_periodico(rng, dur,
                              lambda f: resp_bp(f, 700, 950) * resp_lp(f, 1200))
    x += silbido * 0.10 * ventana_loop(dur, 0.2, 0.8)[:, None]
    return normalizar(x, -6.0)


def ambiente_catedral() -> np.ndarray:
    """30 s, Ep.1 Catedral Hundida: resonancia grave, goteo, campana lejana."""
    rng = rng_de("ambiente_catedral")
    dur = 30.0
    x = ruido_periodico(rng, dur, lambda f: resp_lp(f, 240) / (1 + f / 90))
    x *= 0.55
    x += drone(38, dur, 0.10)
    for inicio in (2.3, 7.9, 13.4, 19.8, 25.1):
        _goteo_en(x, rng, inicio, 0.16, paneo=rng.uniform(-0.7, 0.7))
    campana_en(x, midi(45), 10.0, 0.05, tau=4.5, paneo=-0.4)
    campana_en(x, midi(43), 24.0, 0.04, tau=4.5, paneo=0.4)
    x = reverb_circular(x, rng, 3.4, 0.5)
    return normalizar(x, -6.0)


def ambiente_galerias() -> np.ndarray:
    """30 s, Ep.2 Galerías del Velo: humedad, goteo frecuente, roces
    lejanos de patas sobre piedra."""
    rng = rng_de("ambiente_galerias")
    dur = 30.0
    x = ruido_periodico(rng, dur, lambda f: resp_lp(f, 320) / (1 + f / 120))
    x *= 0.45
    for inicio in np.linspace(1.2, 28.5, 11) + rng.uniform(-0.6, 0.6, 11):
        _goteo_en(x, rng, float(inicio), 0.13, paneo=rng.uniform(-0.8, 0.8))
    # roces: ráfagas cortas de ruido agudo muy suaves, en grupos
    for base in (5.0, 16.5, 26.0):
        for i in range(6):
            sacudida_en(x, rng, base + i * rng.uniform(0.09, 0.16), 0.028)
    x += drone(36, dur, 0.07)
    x = reverb_circular(x, rng, 2.6, 0.45)
    return normalizar(x, -6.0)


def ambiente_coro_ahogado() -> np.ndarray:
    """30 s, Ep.3 Coro Ahogado: agua lejana, coro ahogado bajo la
    superficie, burbujas."""
    rng = rng_de("ambiente_coro_ahogado")
    dur = 30.0
    x = ruido_periodico(rng, dur, lambda f: resp_lp(f, 500) / (1 + f / 160))
    t = t_de(len(x))
    f_lfo = round(0.08 * dur) / dur
    x *= (0.55 + 0.45 * np.sin(2 * np.pi * f_lfo * t))[:, None] * 0.6
    coro = pad_acordes([DM, BB, DM, A_MAY], dur / 4, dur, "coro", 0.16,
                       xf=3.0, vocal="oo")
    # "bajo el agua": quitar agudos en frecuencia (conserva el loop)
    for c in range(2):
        esp = np.fft.rfft(coro[:, c])
        freqs = np.fft.rfftfreq(len(coro), 1 / SR)
        coro[:, c] = np.fft.irfft(esp * resp_lp(freqs, 700, 3), len(coro))
    x += coro
    for inicio in (3.1, 9.7, 15.2, 21.6, 27.3):
        # burbuja: seno que sube de tono
        d = 0.35
        tt = t_de(int(d * SR))
        f = 300 + 700 * (tt / d) ** 1.5
        b = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / d)
        suma_wrap(x, b * 0.05, int(inicio * SR))
    x = reverb_circular(x, rng, 3.0, 0.5, lp_hz=1600)
    return normalizar(x, -6.0)


def ambiente_corona() -> np.ndarray:
    """30 s, Ep.4 Corona Interior: viento alto, cristal que tintinea,
    drone profundo."""
    rng = rng_de("ambiente_corona")
    dur = 30.0
    x = ruido_periodico(rng, dur,
                        lambda f: resp_bp(f, 140, 3200) / (1 + f / 260))
    t = t_de(len(x))
    f_lfo = round(0.09 * dur) / dur
    x *= (0.55 + 0.45 * np.sin(2 * np.pi * f_lfo * t + 0.8))[:, None] * 0.7
    x += drone(33, dur, 0.14)
    for inicio, nota in [(2.0, 86), (8.5, 89), (14.0, 84), (20.5, 91),
                         (26.0, 86)]:
        campana_en(x, midi(nota), inicio, 0.045, tau=2.8,
                   paneo=rng.uniform(-0.6, 0.6))
    x = reverb_circular(x, rng, 3.0, 0.42)
    return normalizar(x, -6.0)


# ---------------------------------------------------------------------- SFX
# Mono (AudioStreamPlayer3D exige mono para posicional). Pico -2 dBFS salvo
# indicación; el gestor aplica volumen por bus.


def barrido(f0: float, f1: float, dur: float, armonicos=((1, 1.0),),
            curva: float = 1.0) -> np.ndarray:
    t = t_de(int(dur * SR))
    f = f0 * (f1 / f0) ** ((t / dur) ** curva)
    fase = 2 * np.pi * np.cumsum(f) / SR
    x = np.zeros_like(t)
    for mult, amp in armonicos:
        x += amp * np.sin(fase * mult)
    return x


def ruido_filtrado(rng, dur, tipo, fc, orden=4) -> np.ndarray:
    x = filtro(ruido(rng, dur), tipo, fc, orden)
    return x / (np.max(np.abs(x)) + 1e-12)


def metal(freq: float, dur: float, tau: float = 0.4) -> np.ndarray:
    t = t_de(int(dur * SR))
    x = np.zeros_like(t)
    for mult, amp in [(1, 1), (1.51, 0.6), (2.09, 0.42), (2.94, 0.26),
                      (4.20, 0.14)]:
        x += amp * np.sin(2 * np.pi * freq * mult * t) * np.exp(
            -t / (tau / mult ** 0.7))
    return x * (1 - np.exp(-t / 0.0015))


def voz(rng, dur, f_ini, f_fin, vocal="ah", aspereza=0.0, ruido_amt=0.15,
        vibrato=0.0) -> np.ndarray:
    """Voz de criatura: fuente aserrada con formantes y contorno de tono.

    aspereza: AM grave (gruñido). ruido_amt: respiración/siseo mezclado.
    """
    n = int(dur * SR)
    t = t_de(n)
    f = f_ini * (f_fin / f_ini) ** (t / dur)
    if vibrato > 0:
        f = f * (1 + vibrato * np.sin(2 * np.pi * 6.0 * t))
    fase = 2 * np.pi * np.cumsum(f) / SR
    x = np.zeros(n)
    f_media = float(np.mean(f))
    for mult, amp in pesos_coro(f_media, vocal):
        x += amp * np.sin(fase * mult)
    if aspereza > 0:
        x *= 1 - aspereza + aspereza * np.abs(
            np.sin(2 * np.pi * 24.0 * t)) ** 0.6
    if ruido_amt > 0:
        siseo = ruido_filtrado(rng, dur, "bandpass", [500, 3400], 2)
        x += ruido_amt * siseo * (0.6 + 0.4 * np.sin(2 * np.pi * 13 * t))
    env = (1 - np.exp(-t / 0.03)) * np.exp(-np.maximum(t - dur * 0.55, 0)
                                            / (dur * 0.22))
    return x * env


def golpe_grave(rng, dur=0.8, f0=70.0, tau=0.3) -> np.ndarray:
    t = t_de(int(dur * SR))
    f = f0 * (0.5 + 0.5 * np.exp(-t / 0.05))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / tau)
    x += 0.4 * ruido_filtrado(rng, dur, "lowpass", 300) * np.exp(-t / 0.08)
    return x


def crujido_piedra(rng, dur, densidad=26.0) -> np.ndarray:
    """Chasquidos aleatorios de piedra: impulsos cortos filtrados."""
    n = int(dur * SR)
    x = np.zeros(n)
    for _ in range(int(dur * densidad)):
        pos = rng.integers(0, n - 2000)
        largo = int(rng.uniform(0.01, 0.05) * SR)
        seg = rng.standard_normal(largo) * np.exp(
            -np.arange(largo) / SR / 0.008)
        x[pos:pos + largo] += seg * rng.uniform(0.2, 1.0)
    return filtro(x, "bandpass", [300, 2600], 2)


# --- armas ---------------------------------------------------------------


def sfx_disparo_daga():
    rng = rng_de("disparo_daga")
    dur = 0.32
    # silbido de hoja: banda estrecha que barre hacia abajo + roce metálico
    x = ruido_filtrado(rng, dur, "bandpass", [1800, 5200], 2)
    t = t_de(len(x))
    x *= np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5
    x += 0.25 * barrido(3200, 1400, dur) * env_exp(dur, 0.09)
    return normalizar(x, -4.0)


def sfx_disparo_escopeta():
    rng = rng_de("disparo_escopeta")
    dur = 1.1
    x = ruido_filtrado(rng, dur, "lowpass", 5200) * env_exp(dur, 0.16)
    x += 0.9 * golpe_grave(rng, dur, f0=64, tau=0.22)
    x += 0.35 * ruido_filtrado(rng, dur, "highpass", 3000) * env_exp(dur, 0.03)
    x = reverb_lineal(x, rng, 1.2, 0.30)
    return normalizar(suave_clip(x, 1.5), -3.0)


def sfx_disparo_ballesta():
    rng = rng_de("disparo_ballesta")
    dur = 0.55
    # chasquido de cuerda + silbido del virote + golpe seco de la caja
    x = 0.7 * ruido_filtrado(rng, dur, "bandpass", [900, 4200], 2) \
        * env_exp(dur, 0.045)
    x += 0.35 * barrido(2600, 900, dur) * env_exp(dur, 0.14)
    x += 0.5 * golpe_grave(rng, dur, f0=120, tau=0.07)
    x += 0.2 * metal(740, dur, tau=0.12)
    return normalizar(x, -2.5)


def sfx_disparo_cetro():
    rng = rng_de("disparo_cetro")
    dur = 0.85
    # cristal del Velo: parciales agudos que caen + zumbido grave
    x = barrido(1900, 640, dur, ((1, 1), (2.76, 0.5), (5.4, 0.22))) \
        * env_ataque_caida(dur, 0.008, 0.30)
    x += 0.5 * barrido(190, 95, dur, ((1, 1), (2, 0.4))) * env_exp(dur, 0.35)
    x += 0.25 * ruido_filtrado(rng, dur, "bandpass", [2400, 7000], 2) \
        * env_exp(dur, 0.18)
    x = reverb_lineal(x, rng, 1.0, 0.28, lp_hz=6000)
    return normalizar(x, -2.5)


def sfx_incensario_loop():
    """Chorro continuo del incensario: loop de 2,4 s (fuego + cadenas)."""
    rng = rng_de("incensario_loop")
    dur = 2.4
    x = ruido_periodico(rng, dur, lambda f: resp_bp(f, 320, 4200),
                        estereo=False)
    t = t_de(len(x))
    for f_lfo, prof in [(round(3.1 * dur) / dur, 0.20),
                        (round(7.7 * dur) / dur, 0.12),
                        (round(13.3 * dur) / dur, 0.07)]:
        x *= 1 + prof * np.sin(2 * np.pi * f_lfo * t + f_lfo)
    grave = ruido_periodico(rng, dur, lambda f: resp_lp(f, 220),
                            estereo=False)
    x = x * 0.8 + grave * 0.55
    # tintineo de cadenas: golpes metálicos cortos con wrap
    buf = x.copy()
    for inicio in (0.31, 0.97, 1.58, 2.11):
        seg = metal(rng.uniform(2100, 3400), 0.3, tau=0.05) * 0.10
        idx = (int(inicio * SR) + np.arange(len(seg))) % len(buf)
        np.add.at(buf, idx, seg)
    return normalizar(buf, -3.0)


def sfx_disparo_canon():
    rng = rng_de("disparo_canon")
    dur = 1.8
    x = ruido_filtrado(rng, dur, "lowpass", 3400) * env_exp(dur, 0.42)
    x += 1.2 * golpe_grave(rng, dur, f0=48, tau=0.55)
    x += 0.3 * metal(196, dur, tau=0.8)
    x = reverb_lineal(x, rng, 1.8, 0.36)
    return normalizar(suave_clip(x, 1.6), -3.4)


def sfx_recarga():
    rng = rng_de("recarga")
    dur = 0.9
    x = np.zeros(int(dur * SR))
    # dos golpes metálicos: abrir / cerrar el mecanismo
    for inicio, freq, g in [(0.02, 620, 0.7), (0.42, 880, 0.9)]:
        seg = metal(freq, 0.35, tau=0.06) * g
        seg += 0.5 * ruido_filtrado(rng, 0.35, "bandpass", [700, 3600], 2) \
            * env_exp(0.35, 0.03)
        pos = int(inicio * SR)
        x[pos:pos + len(seg)] += seg[:len(x) - pos]
    return normalizar(x, -4.0)


def sfx_cambio_arma():
    rng = rng_de("cambio_arma")
    dur = 0.42
    x = ruido_filtrado(rng, dur, "bandpass", [500, 3000], 2) \
        * np.sin(np.pi * t_de(int(dur * SR)) / dur) ** 2
    x += 0.4 * metal(980, dur, tau=0.08) * env_exp(dur, 0.2)
    return normalizar(x, -5.0)


def sfx_sin_municion():
    rng = rng_de("sin_municion")
    dur = 0.18
    x = metal(1500, dur, tau=0.025)
    x += 0.6 * ruido_filtrado(rng, dur, "highpass", 2400) * env_exp(dur, 0.015)
    return normalizar(x, -6.0)


def sfx_impacto_pared():
    rng = rng_de("impacto_pared")
    dur = 0.5
    x = ruido_filtrado(rng, dur, "bandpass", [400, 3800], 2) \
        * env_exp(dur, 0.06)
    x += 0.55 * crujido_piedra(rng, dur, 40) * env_exp(dur, 0.12)
    x += 0.4 * golpe_grave(rng, dur, f0=95, tau=0.09)
    return normalizar(x, -3.5)


def sfx_impacto_enemigo():
    rng = rng_de("impacto_enemigo")
    dur = 0.42
    x = ruido_filtrado(rng, dur, "lowpass", 900) * env_exp(dur, 0.07)
    x += 0.8 * golpe_grave(rng, dur, f0=82, tau=0.11)
    x += 0.22 * ruido_filtrado(rng, dur, "bandpass", [900, 2800], 2) \
        * env_exp(dur, 0.035)
    return normalizar(x, -3.0)


def sfx_impacto_aire():
    rng = rng_de("impacto_aire")
    dur = 0.3
    x = ruido_filtrado(rng, dur, "bandpass", [1200, 4600], 2)
    x *= np.sin(np.pi * t_de(len(x)) / dur) ** 2
    return normalizar(x, -12.0)


def sfx_explosion():
    rng = rng_de("explosion")
    dur = 1.9
    x = ruido_filtrado(rng, dur, "lowpass", 2600) * env_exp(dur, 0.5)
    x += 1.3 * golpe_grave(rng, dur, f0=42, tau=0.7)
    x += 0.4 * crujido_piedra(rng, dur, 30) * env_exp(dur, 0.5)
    x = reverb_lineal(x, rng, 1.8, 0.35)
    return normalizar(suave_clip(x, 1.6), -3.2)


# --- enemigos por familia --------------------------------------------------
# humanoide: acólito/cantor/verdugo · bestia: brumol/sombraúlla ·
# arana · cuervo · piedra: centinela


def sfx_enemigo_humanoide_despertar():
    rng = rng_de("enemigo_humanoide_despertar")
    x = voz(rng, 0.85, 196, 262, "ah", aspereza=0.25, ruido_amt=0.10)
    return normalizar(reverb_lineal(x, rng, 1.0, 0.25), -3.0)


def sfx_enemigo_humanoide_dolor():
    rng = rng_de("enemigo_humanoide_dolor")
    x = voz(rng, 0.38, 330, 196, "ah", aspereza=0.35, ruido_amt=0.18)
    return normalizar(x, -3.5)


def sfx_enemigo_humanoide_muerte():
    rng = rng_de("enemigo_humanoide_muerte")
    x = voz(rng, 1.15, 262, 82, "oh", aspereza=0.4, ruido_amt=0.22)
    x += 0.5 * golpe_grave(rng, 1.15, f0=70, tau=0.2) \
        * np.roll(env_exp(1.15, 0.25), int(0.55 * SR))
    return normalizar(reverb_lineal(x, rng, 1.2, 0.3), -2.5)


def sfx_enemigo_bestia_despertar():
    rng = rng_de("enemigo_bestia_despertar")
    x = voz(rng, 1.0, 98, 147, "oh", aspereza=0.75, ruido_amt=0.30)
    return normalizar(reverb_lineal(x, rng, 1.0, 0.25), -2.5)


def sfx_enemigo_bestia_dolor():
    rng = rng_de("enemigo_bestia_dolor")
    x = voz(rng, 0.45, 220, 110, "ah", aspereza=0.7, ruido_amt=0.35)
    return normalizar(x, -3.0)


def sfx_enemigo_bestia_muerte():
    rng = rng_de("enemigo_bestia_muerte")
    x = voz(rng, 1.3, 165, 55, "oh", aspereza=0.8, ruido_amt=0.4)
    x += 0.6 * golpe_grave(rng, 1.3, f0=58, tau=0.3) \
        * np.roll(env_exp(1.3, 0.3), int(0.7 * SR))
    return normalizar(reverb_lineal(x, rng, 1.2, 0.3), -2.5)


def sfx_enemigo_arana_despertar():
    rng = rng_de("enemigo_arana_despertar")
    dur = 0.8
    # chasquidos de quelíceros + siseo agudo que sube
    x = crujido_piedra(rng, dur, 55) * 0.8
    x = filtro(x, "highpass", 1600, 2)
    x += 0.5 * barrido(2400, 3900, dur, ((1, 1), (1.5, 0.4))) \
        * env_ataque_caida(dur, 0.08, 0.3)
    return normalizar(x, -4.0)


def sfx_enemigo_arana_dolor():
    rng = rng_de("enemigo_arana_dolor")
    dur = 0.4
    x = barrido(3600, 2100, dur, ((1, 1), (1.47, 0.5))) * env_exp(dur, 0.13)
    x += 0.5 * crujido_piedra(rng, dur, 60)
    return normalizar(filtro(x, "highpass", 900, 2), -4.5)


def sfx_enemigo_arana_muerte():
    rng = rng_de("enemigo_arana_muerte")
    dur = 1.0
    x = barrido(3200, 420, dur, ((1, 1), (1.47, 0.45)), curva=0.7) \
        * env_ataque_caida(dur, 0.02, 0.4)
    x += 0.7 * crujido_piedra(rng, dur, 38) * env_exp(dur, 0.45)
    x += 0.35 * ruido_filtrado(rng, dur, "lowpass", 700) * env_exp(dur, 0.3)
    return normalizar(x, -3.5)


def sfx_enemigo_cuervo_despertar():
    rng = rng_de("enemigo_cuervo_despertar")
    # graznido áspero: dos sílabas con aspereza fuerte
    x = np.zeros(int(0.75 * SR))
    for inicio, f0 in [(0.0, 880), (0.34, 740)]:
        seg = voz(rng, 0.32, f0, f0 * 0.72, "ah", aspereza=0.85,
                  ruido_amt=0.45)
        pos = int(inicio * SR)
        x[pos:pos + len(seg)] += seg[:len(x) - pos]
    return normalizar(filtro(x, "bandpass", [500, 5200], 2), -3.5)


def sfx_enemigo_cuervo_dolor():
    rng = rng_de("enemigo_cuervo_dolor")
    x = voz(rng, 0.32, 1175, 660, "ah", aspereza=0.8, ruido_amt=0.4)
    return normalizar(filtro(x, "bandpass", [500, 5600], 2), -4.0)


def sfx_enemigo_cuervo_muerte():
    rng = rng_de("enemigo_cuervo_muerte")
    dur = 1.1
    x = voz(rng, dur, 990, 220, "ah", aspereza=0.85, ruido_amt=0.5)
    # aleteo final: ráfagas de ruido grave
    aleteo = ruido_filtrado(rng, dur, "lowpass", 1100)
    t = t_de(len(x))
    aleteo *= (np.abs(np.sin(2 * np.pi * 7 * t)) ** 3) * env_exp(dur, 0.45)
    x = filtro(x, "bandpass", [420, 5200], 2) + 0.5 * aleteo
    return normalizar(x, -3.0)


def sfx_enemigo_piedra_despertar():
    rng = rng_de("enemigo_piedra_despertar")
    dur = 1.6
    # piedra que se despierta: roce grave + crujidos + gruñido mineral
    x = ruido_filtrado(rng, dur, "lowpass", 420) \
        * env_ataque_caida(dur, 0.25, 0.9)
    x += 0.8 * crujido_piedra(rng, dur, 20) * env_ataque_caida(dur, 0.2, 0.8)
    x += 0.6 * barrido(58, 73, dur, ((1, 1), (2, 0.5), (3, 0.25))) \
        * env_ataque_caida(dur, 0.3, 0.8)
    return normalizar(reverb_lineal(x, rng, 1.4, 0.3), -2.5)


def sfx_enemigo_piedra_dolor():
    rng = rng_de("enemigo_piedra_dolor")
    dur = 0.55
    x = crujido_piedra(rng, dur, 46) * env_exp(dur, 0.18)
    x += 0.7 * golpe_grave(rng, dur, f0=66, tau=0.14)
    x += 0.3 * metal(392, dur, tau=0.2)
    return normalizar(x, -3.0)


def sfx_enemigo_piedra_muerte():
    rng = rng_de("enemigo_piedra_muerte")
    dur = 2.2
    # derrumbe: golpe enorme + cascada de escombros que se apaga
    x = golpe_grave(rng, dur, f0=46, tau=0.65)
    x += ruido_filtrado(rng, dur, "lowpass", 1600) * env_exp(dur, 0.55)
    x += 0.9 * crujido_piedra(rng, dur, 34) * env_exp(dur, 0.85)
    x = reverb_lineal(x, rng, 1.8, 0.35)
    return normalizar(suave_clip(x, 1.4), -2.0)


def sfx_enemigo_dispara():
    rng = rng_de("enemigo_dispara")
    dur = 0.6
    x = barrido(1240, 420, dur, ((1, 1), (2.4, 0.4))) \
        * env_ataque_caida(dur, 0.01, 0.22)
    x += 0.3 * ruido_filtrado(rng, dur, "bandpass", [900, 4200], 2) \
        * env_exp(dur, 0.12)
    return normalizar(x, -4.5)


def sfx_cantor_canto():
    rng = rng_de("cantor_canto")
    dur = 1.8
    # canto de resurrección: dos notas de coro solista con vibrato
    x = np.zeros(int(dur * SR))
    for inicio, f0, largo in [(0.0, 294, 0.85), (0.8, 440, 1.0)]:
        seg = voz(rng, largo, f0, f0 * 1.01, "ah", ruido_amt=0.04,
                  vibrato=0.008)
        pos = int(inicio * SR)
        x[pos:pos + len(seg)] += seg[:len(x) - pos]
    return normalizar(reverb_lineal(x, rng, 1.6, 0.4), -3.5)


def sfx_enemigo_resucita():
    rng = rng_de("enemigo_resucita")
    dur = 1.2
    x = barrido(180, 720, dur, ((1, 1), (2, 0.45), (3, 0.2))) \
        * env_ataque_caida(dur, 0.35, 0.5)
    x += 0.4 * ruido_filtrado(rng, dur, "bandpass", [600, 3600], 2) \
        * env_ataque_caida(dur, 0.4, 0.45)
    return normalizar(reverb_lineal(x, rng, 1.2, 0.35), -3.5)


# --- jefe ------------------------------------------------------------------


def sfx_jefe_aparece():
    rng = rng_de("jefe_aparece")
    dur = 2.6
    x = voz(rng, dur, 73, 110, "oh", aspereza=0.7, ruido_amt=0.3)
    buf = np.zeros((int(dur * SR), 2))
    campana_en(buf, midi(38), 0.05, 0.5, tau=3.2)
    x += buf[:, 0]
    x += 0.7 * golpe_grave(rng, dur, f0=44, tau=0.7)
    return normalizar(reverb_lineal(x, rng, 2.0, 0.4), -2.0)


def sfx_jefe_telegrafiado():
    rng = rng_de("jefe_telegrafiado")
    dur = 0.9
    # aviso inconfundible: tono que sube + roce de piedra (telegrafiado §6)
    x = barrido(220, 660, dur, ((1, 1), (2, 0.5), (3, 0.25)), curva=1.6) \
        * env_ataque_caida(dur, 0.12, 0.55)
    x += 0.45 * ruido_filtrado(rng, dur, "lowpass", 600) \
        * env_ataque_caida(dur, 0.2, 0.5)
    x += 0.3 * crujido_piedra(rng, dur, 22)
    return normalizar(x, -3.0)


def sfx_jefe_golpe():
    rng = rng_de("jefe_golpe")
    dur = 1.6
    x = golpe_grave(rng, dur, f0=40, tau=0.6) * 1.3
    x += ruido_filtrado(rng, dur, "lowpass", 2000) * env_exp(dur, 0.4)
    x += 0.8 * crujido_piedra(rng, dur, 40) * env_exp(dur, 0.6)
    x = reverb_lineal(x, rng, 1.8, 0.38)
    return normalizar(suave_clip(x, 1.5), -3.6)


def sfx_jefe_fase():
    rng = rng_de("jefe_fase")
    dur = 1.5
    x = voz(rng, dur, 98, 165, "ah", aspereza=0.8, ruido_amt=0.35)
    buf = np.zeros((int(dur * SR), 2))
    campana_en(buf, midi(45), 0.0, 0.35, tau=2.4)
    campana_en(buf, midi(51), 0.28, 0.30, tau=2.4)  # tritono: furia
    x += buf[:, 0]
    return normalizar(reverb_lineal(x, rng, 1.6, 0.38), -2.2)


def sfx_jefe_muerte():
    rng = rng_de("jefe_muerte")
    dur = 3.4
    x = voz(rng, 2.4, 147, 41, "oh", aspereza=0.75, ruido_amt=0.4)
    x = np.pad(x, (0, int(dur * SR) - len(x)))
    x += golpe_grave(rng, dur, f0=38, tau=0.9) \
        * np.roll(env_exp(dur, 0.9), int(1.5 * SR))
    x += 0.9 * crujido_piedra(rng, dur, 30) * env_exp(dur, 1.4)
    buf = np.zeros((int(dur * SR), 2))
    campana_en(buf, midi(50), 1.55, 0.4, tau=3.6)
    x += buf[:, 0]
    return normalizar(reverb_lineal(x, rng, 2.2, 0.42), -1.8)


# --- mundo -----------------------------------------------------------------


def sfx_puerta_piedra():
    rng = rng_de("puerta_piedra")
    dur = 2.8
    t = t_de(int(dur * SR))
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.7
    x = ruido_filtrado(rng, dur, "lowpass", 380) * env
    x += 0.75 * crujido_piedra(rng, dur, 24) * env
    x += 0.55 * barrido(52, 46, dur, ((1, 1), (2, 0.4))) * env
    # golpe final al encajar
    x += 0.9 * golpe_grave(rng, dur, f0=58, tau=0.35) \
        * np.roll(env_exp(dur, 0.35), int(2.45 * SR))
    return normalizar(reverb_lineal(x, rng, 1.6, 0.32), -2.5)


def sfx_ascensor_loop():
    """Sector móvil en marcha: loop de 3 s (retumbo + cadena + chirrido)."""
    rng = rng_de("ascensor_loop")
    dur = 3.0
    x = ruido_periodico(rng, dur, lambda f: resp_lp(f, 300), estereo=False)
    t = t_de(len(x))
    x *= 0.8 + 0.2 * np.sin(2 * np.pi * (round(0.9 * dur) / dur) * t)
    chirrido = ruido_periodico(rng, dur, lambda f: resp_bp(f, 900, 1500),
                               estereo=False)
    x = x * 0.85 + chirrido * 0.16
    buf = x.copy()
    for inicio in np.arange(0.12, dur, 0.375):  # eslabones regulares
        seg = metal(rng.uniform(700, 1100), 0.22, tau=0.045) * 0.16
        idx = (int(inicio * SR) + np.arange(len(seg))) % len(buf)
        np.add.at(buf, idx, seg)
    return normalizar(buf, -4.0)


def sfx_ascensor_llega():
    rng = rng_de("ascensor_llega")
    dur = 0.9
    x = golpe_grave(rng, dur, f0=56, tau=0.3)
    x += 0.6 * crujido_piedra(rng, dur, 30) * env_exp(dur, 0.25)
    x += 0.35 * metal(523, dur, tau=0.35)
    return normalizar(reverb_lineal(x, rng, 1.2, 0.3), -3.0)


def sfx_interruptor():
    rng = rng_de("interruptor")
    dur = 0.7
    x = metal(466, dur, tau=0.16)
    x += 0.7 * ruido_filtrado(rng, dur, "bandpass", [600, 3200], 2) \
        * env_exp(dur, 0.05)
    x += 0.5 * golpe_grave(rng, dur, f0=74, tau=0.16) \
        * np.roll(env_exp(dur, 0.16), int(0.18 * SR))
    return normalizar(reverb_lineal(x, rng, 1.0, 0.3), -3.5)


def sfx_teletransporte():
    rng = rng_de("teletransporte")
    dur = 1.3
    x = barrido(320, 2560, dur * 0.62, ((1, 1), (2.76, 0.45), (5.4, 0.2)),
                curva=1.8)
    x = np.pad(x, (0, int(dur * SR) - len(x)))
    t = t_de(len(x))
    x *= env_ataque_caida(dur, 0.1, 0.55)
    buf = np.zeros((len(x), 2))
    campana_en(buf, midi(74), 0.72, 0.30, tau=1.8)
    x += buf[:, 0]
    x += 0.3 * ruido_filtrado(rng, dur, "bandpass", [1200, 6400], 2) \
        * np.sin(np.pi * np.clip(t / dur, 0, 1))
    return normalizar(reverb_lineal(x, rng, 1.4, 0.4, lp_hz=7000), -3.0)


def sfx_trampa():
    rng = rng_de("trampa")
    dur = 0.8
    x = metal(831, dur, tau=0.3)
    x += 0.8 * ruido_filtrado(rng, dur, "highpass", 2000) * env_exp(dur, 0.04)
    x += 0.6 * golpe_grave(rng, dur, f0=68, tau=0.2)
    return normalizar(reverb_lineal(x, rng, 1.0, 0.3), -3.0)


def sfx_sigilo_recogido():
    rng = rng_de("sigilo_recogido")
    dur = 1.6
    buf = np.zeros((int(dur * SR), 2))
    # acorde de campanas: brasa/velo/ceniza, el momento del sigilo
    for inicio, nota, g in [(0.0, 62, 0.4), (0.14, 69, 0.36), (0.3, 74, 0.34),
                            (0.5, 81, 0.26)]:
        campana_en(buf, midi(nota), inicio, g, tau=2.2)
    x = buf[:, 0] + 0.4 * barrido(196, 392, dur, ((1, 1), (2, 0.4))) \
        * env_ataque_caida(dur, 0.2, 0.8)
    return normalizar(reverb_lineal(x, rng, 1.6, 0.4), -3.0)


def sfx_sigilo_falta():
    rng = rng_de("sigilo_falta")
    dur = 0.65
    # negación: zumbido grave desafinado, sin campana
    x = barrido(147, 139, dur, ((1, 1), (2, 0.6), (3, 0.4))) \
        * env_ataque_caida(dur, 0.015, 0.3)
    x += 0.5 * barrido(156, 147, dur, ((1, 1), (2, 0.5))) \
        * env_ataque_caida(dur, 0.015, 0.3)
    return normalizar(x, -4.5)


def sfx_secreto():
    rng = rng_de("secreto")
    dur = 1.8
    buf = np.zeros((int(dur * SR), 2))
    for inicio, nota in [(0.0, 69), (0.22, 74), (0.44, 77), (0.72, 81)]:
        campana_en(buf, midi(nota), inicio, 0.30, tau=2.4)
    x = buf[:, 0]
    x += 0.35 * crujido_piedra(rng, dur, 16) * env_exp(dur, 0.8)
    return normalizar(reverb_lineal(x, rng, 1.8, 0.42), -3.0)


def sfx_secreto_cercano():
    rng = rng_de("secreto_cercano")
    dur = 0.9
    buf = np.zeros((int(dur * SR), 2))
    campana_en(buf, midi(86), 0.0, 0.16, tau=1.4)
    campana_en(buf, midi(86), 0.4, 0.11, tau=1.4)
    return normalizar(reverb_lineal(buf[:, 0], rng, 1.0, 0.4), -7.0)


def sfx_recogida_vida():
    rng = rng_de("recogida_vida")
    dur = 0.7
    x = barrido(523, 784, dur, ((1, 1), (2, 0.35))) \
        * env_ataque_caida(dur, 0.02, 0.3)
    buf = np.zeros((int(dur * SR), 2))
    campana_en(buf, midi(76), 0.16, 0.22, tau=1.2)
    x += buf[:, 0]
    return normalizar(x, -4.5)


def sfx_recogida_municion():
    rng = rng_de("recogida_municion")
    dur = 0.5
    x = np.zeros(int(dur * SR))
    for inicio, freq in [(0.0, 1047), (0.11, 1319)]:
        seg = metal(freq, 0.3, tau=0.07) * 0.7
        pos = int(inicio * SR)
        x[pos:pos + len(seg)] += seg[:len(x) - pos]
    x += 0.3 * ruido_filtrado(rng, dur, "bandpass", [900, 4200], 2) \
        * env_exp(dur, 0.06)
    return normalizar(x, -5.0)


def sfx_recogida_armadura():
    rng = rng_de("recogida_armadura")
    dur = 0.8
    x = metal(349, dur, tau=0.4)
    x += 0.5 * metal(523, dur, tau=0.3) * np.roll(env_exp(dur, 0.3),
                                                  int(0.13 * SR))
    x += 0.4 * golpe_grave(rng, dur, f0=88, tau=0.15)
    return normalizar(reverb_lineal(x, rng, 1.0, 0.3), -4.0)


def sfx_carta():
    rng = rng_de("carta")
    dur = 1.1
    buf = np.zeros((int(dur * SR), 2))
    for inicio, nota in [(0.0, 74), (0.18, 81)]:
        campana_en(buf, midi(nota), inicio, 0.30, tau=1.8)
    x = buf[:, 0] + 0.25 * ruido_filtrado(rng, dur, "bandpass",
                                          [1600, 6000], 2) \
        * env_ataque_caida(dur, 0.05, 0.35)
    return normalizar(reverb_lineal(x, rng, 1.2, 0.38), -4.0)


def sfx_reliquia():
    rng = rng_de("reliquia")
    dur = 2.0
    buf = np.zeros((int(dur * SR), 2))
    for inicio, nota, g in [(0.0, 57, 0.4), (0.2, 64, 0.36), (0.42, 69, 0.34),
                            (0.68, 76, 0.3), (1.0, 81, 0.24)]:
        campana_en(buf, midi(nota), inicio, g, tau=2.6)
    x = buf[:, 0] + 0.45 * voz(rng, dur, 220, 220, "ah", ruido_amt=0.03,
                               vibrato=0.006) * env_ataque_caida(dur, 0.4, 1.1)
    return normalizar(reverb_lineal(x, rng, 1.8, 0.42), -3.0)


def sfx_nivel_completado():
    rng = rng_de("nivel_completado")
    dur = 2.2
    buf = np.zeros((int(dur * SR), 2))
    for inicio, nota, g in [(0.0, 62, 0.42), (0.3, 66, 0.38), (0.6, 69, 0.36),
                            (0.95, 74, 0.4)]:
        campana_en(buf, midi(nota), inicio, g, tau=2.8)
    x = buf[:, 0] + 0.5 * golpe_grave(rng, dur, f0=62, tau=0.6)
    return normalizar(reverb_lineal(x, rng, 1.8, 0.4), -2.8)


# --- jugador ---------------------------------------------------------------


def sfx_jugador_danado():
    rng = rng_de("jugador_danado")
    dur = 0.5
    x = voz(rng, dur, 247, 165, "oh", aspereza=0.45, ruido_amt=0.25)
    x += 0.6 * golpe_grave(rng, dur, f0=76, tau=0.13)
    return normalizar(x, -2.8)


def sfx_jugador_muerte():
    rng = rng_de("jugador_muerte")
    dur = 2.6
    x = voz(rng, 1.7, 220, 55, "oh", aspereza=0.55, ruido_amt=0.3)
    x = np.pad(x, (0, int(dur * SR) - len(x)))
    buf = np.zeros((len(x), 2))
    campana_en(buf, midi(45), 1.15, 0.45, tau=3.4)
    x += buf[:, 0]
    x += 0.7 * golpe_grave(rng, dur, f0=50, tau=0.5) \
        * np.roll(env_exp(dur, 0.5), int(0.95 * SR))
    return normalizar(reverb_lineal(x, rng, 2.0, 0.42), -2.2)


def sfx_escudo_absorbe():
    rng = rng_de("escudo_absorbe")
    dur = 0.6
    x = metal(1175, dur, tau=0.28)
    x += 0.4 * barrido(880, 1320, dur) * env_exp(dur, 0.2)
    return normalizar(reverb_lineal(x, rng, 0.9, 0.3, lp_hz=6500), -4.5)


def sfx_segundo_aliento():
    rng = rng_de("segundo_aliento")
    dur = 1.4
    x = barrido(196, 587, dur, ((1, 1), (2, 0.5), (3, 0.25)), curva=0.8) \
        * env_ataque_caida(dur, 0.3, 0.7)
    buf = np.zeros((int(dur * SR), 2))
    campana_en(buf, midi(74), 0.55, 0.3, tau=2.0)
    x += buf[:, 0]
    return normalizar(reverb_lineal(x, rng, 1.4, 0.4), -3.0)


def sfx_veneno():
    rng = rng_de("veneno")
    dur = 0.9
    # burbujeo ácido: gotas de tono descendente + siseo
    x = np.zeros(int(dur * SR))
    for inicio in (0.0, 0.16, 0.34, 0.55):
        seg = barrido(rng.uniform(900, 1400), 320, 0.22) * env_exp(0.22, 0.06)
        pos = int(inicio * SR)
        x[pos:pos + len(seg)] += seg[:len(x) - pos] * 0.6
    x += 0.35 * ruido_filtrado(rng, dur, "bandpass", [2400, 7200], 2) \
        * env_ataque_caida(dur, 0.05, 0.4)
    return normalizar(x, -5.0)


# --- interfaz --------------------------------------------------------------


def sfx_ui_clic():
    dur = 0.16
    buf = np.zeros((int(dur * SR), 2))
    campana_en(buf, midi(84), 0.0, 0.5, tau=0.35)
    return normalizar(buf[:, 0], -8.0)


def sfx_ui_confirmar():
    dur = 0.55
    buf = np.zeros((int(dur * SR), 2))
    campana_en(buf, midi(74), 0.0, 0.45, tau=0.9)
    campana_en(buf, midi(81), 0.13, 0.4, tau=1.1)
    return normalizar(buf[:, 0], -6.0)


def sfx_ui_error():
    dur = 0.5
    x = barrido(220, 185, dur, ((1, 1), (2, 0.55), (3, 0.3))) \
        * env_ataque_caida(dur, 0.01, 0.22)
    x += 0.6 * barrido(233, 196, dur, ((1, 1), (2, 0.5))) \
        * env_ataque_caida(dur, 0.01, 0.22)
    return normalizar(x, -6.5)


def sfx_ui_guardar():
    rng = rng_de("ui_guardar")
    dur = 0.9
    buf = np.zeros((int(dur * SR), 2))
    for inicio, nota in [(0.0, 69), (0.16, 74), (0.34, 81)]:
        campana_en(buf, midi(nota), inicio, 0.32, tau=1.4)
    return normalizar(reverb_lineal(buf[:, 0], rng, 1.0, 0.35), -6.0)


# ------------------------------------------------------------------ catálogo
# nombre -> (función, categoría, es_loop, calidad vorbis)
CATALOGO = {
    # música adaptativa por estado (estéreo, loop)
    "musica_menu": (musica_menu, "musica", True, 5),
    "musica_exploracion": (musica_exploracion, "musica", True, 5),
    "musica_combate": (musica_combate, "musica", True, 5),
    "musica_jefe": (musica_jefe, "musica", True, 5),
    "musica_victoria": (musica_victoria, "musica", True, 5),
    "musica_derrota": (musica_derrota, "musica", True, 5),
    # ambientes (estéreo, loop)
    "ambiente_viento_ceniza": (ambiente_viento_ceniza, "ambiente", True, 4),
    "ambiente_catedral": (ambiente_catedral, "ambiente", True, 4),
    "ambiente_galerias": (ambiente_galerias, "ambiente", True, 4),
    "ambiente_coro_ahogado": (ambiente_coro_ahogado, "ambiente", True, 4),
    "ambiente_corona": (ambiente_corona, "ambiente", True, 4),
    # armas y combate (mono)
    "disparo_daga": (sfx_disparo_daga, "sfx", False, 4),
    "disparo_escopeta": (sfx_disparo_escopeta, "sfx", False, 4),
    "disparo_ballesta": (sfx_disparo_ballesta, "sfx", False, 4),
    "disparo_cetro": (sfx_disparo_cetro, "sfx", False, 4),
    "incensario_loop": (sfx_incensario_loop, "sfx", True, 4),
    "disparo_canon": (sfx_disparo_canon, "sfx", False, 4),
    "recarga": (sfx_recarga, "sfx", False, 4),
    "cambio_arma": (sfx_cambio_arma, "sfx", False, 4),
    "sin_municion": (sfx_sin_municion, "sfx", False, 4),
    "impacto_pared": (sfx_impacto_pared, "sfx", False, 4),
    "impacto_enemigo": (sfx_impacto_enemigo, "sfx", False, 4),
    "impacto_aire": (sfx_impacto_aire, "sfx", False, 4),
    "explosion": (sfx_explosion, "sfx", False, 4),
    # enemigos por familia: despertar / dolor / muerte
    "enemigo_humanoide_despertar": (sfx_enemigo_humanoide_despertar, "sfx", False, 4),
    "enemigo_humanoide_dolor": (sfx_enemigo_humanoide_dolor, "sfx", False, 4),
    "enemigo_humanoide_muerte": (sfx_enemigo_humanoide_muerte, "sfx", False, 4),
    "enemigo_bestia_despertar": (sfx_enemigo_bestia_despertar, "sfx", False, 4),
    "enemigo_bestia_dolor": (sfx_enemigo_bestia_dolor, "sfx", False, 4),
    "enemigo_bestia_muerte": (sfx_enemigo_bestia_muerte, "sfx", False, 4),
    "enemigo_arana_despertar": (sfx_enemigo_arana_despertar, "sfx", False, 4),
    "enemigo_arana_dolor": (sfx_enemigo_arana_dolor, "sfx", False, 4),
    "enemigo_arana_muerte": (sfx_enemigo_arana_muerte, "sfx", False, 4),
    "enemigo_cuervo_despertar": (sfx_enemigo_cuervo_despertar, "sfx", False, 4),
    "enemigo_cuervo_dolor": (sfx_enemigo_cuervo_dolor, "sfx", False, 4),
    "enemigo_cuervo_muerte": (sfx_enemigo_cuervo_muerte, "sfx", False, 4),
    "enemigo_piedra_despertar": (sfx_enemigo_piedra_despertar, "sfx", False, 4),
    "enemigo_piedra_dolor": (sfx_enemigo_piedra_dolor, "sfx", False, 4),
    "enemigo_piedra_muerte": (sfx_enemigo_piedra_muerte, "sfx", False, 4),
    "enemigo_dispara": (sfx_enemigo_dispara, "sfx", False, 4),
    "cantor_canto": (sfx_cantor_canto, "sfx", False, 4),
    "enemigo_resucita": (sfx_enemigo_resucita, "sfx", False, 4),
    # jefe
    "jefe_aparece": (sfx_jefe_aparece, "sfx", False, 4),
    "jefe_telegrafiado": (sfx_jefe_telegrafiado, "sfx", False, 4),
    "jefe_golpe": (sfx_jefe_golpe, "sfx", False, 4),
    "jefe_fase": (sfx_jefe_fase, "sfx", False, 4),
    "jefe_muerte": (sfx_jefe_muerte, "sfx", False, 4),
    # mundo
    "puerta_piedra": (sfx_puerta_piedra, "sfx", False, 4),
    "ascensor_loop": (sfx_ascensor_loop, "sfx", True, 4),
    "ascensor_llega": (sfx_ascensor_llega, "sfx", False, 4),
    "interruptor": (sfx_interruptor, "sfx", False, 4),
    "teletransporte": (sfx_teletransporte, "sfx", False, 4),
    "trampa": (sfx_trampa, "sfx", False, 4),
    "sigilo_recogido": (sfx_sigilo_recogido, "sfx", False, 4),
    "sigilo_falta": (sfx_sigilo_falta, "sfx", False, 4),
    "secreto": (sfx_secreto, "sfx", False, 4),
    "secreto_cercano": (sfx_secreto_cercano, "sfx", False, 4),
    "recogida_vida": (sfx_recogida_vida, "sfx", False, 4),
    "recogida_municion": (sfx_recogida_municion, "sfx", False, 4),
    "recogida_armadura": (sfx_recogida_armadura, "sfx", False, 4),
    "carta": (sfx_carta, "sfx", False, 4),
    "reliquia": (sfx_reliquia, "sfx", False, 4),
    "nivel_completado": (sfx_nivel_completado, "sfx", False, 4),
    # jugador
    "jugador_danado": (sfx_jugador_danado, "sfx", False, 4),
    "jugador_muerte": (sfx_jugador_muerte, "sfx", False, 4),
    "escudo_absorbe": (sfx_escudo_absorbe, "sfx", False, 4),
    "segundo_aliento": (sfx_segundo_aliento, "sfx", False, 4),
    "veneno": (sfx_veneno, "sfx", False, 4),
    # interfaz (bus Interfaz)
    "ui_clic": (sfx_ui_clic, "interfaz", False, 4),
    "ui_confirmar": (sfx_ui_confirmar, "interfaz", False, 4),
    "ui_error": (sfx_ui_error, "interfaz", False, 4),
    "ui_guardar": (sfx_ui_guardar, "interfaz", False, 4),
}


def codificar_ogg(x: np.ndarray, destino: Path, calidad: int,
                  nombre: str) -> None:
    """WAV temporal float -> OGG Vorbis con libvorbis vía ffmpeg."""
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "tmp.wav"
        wavfile.write(wav, SR, x.astype(np.float32))
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(wav),
             "-c:a", "libvorbis", "-q:a", str(calidad),
             "-metadata", f"title=VELO DE CENIZA - {nombre}",
             "-metadata", "comment=Audio original sintetizado "
                          "(tools/generar_audio.py), sin samples",
             str(destino)],
            check=True)


def medir_ogg(ruta: Path, canales: int) -> dict:
    """Decodifica el OGG final y mide duración/pico/RMS reales post-códec."""
    crudo = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(ruta),
         "-f", "f32le", "-ac", str(canales), "-ar", str(SR), "-"],
        check=True, capture_output=True).stdout
    x = np.frombuffer(crudo, dtype=np.float32).reshape(-1, canales)
    pico = float(np.max(np.abs(x))) if len(x) else 0.0
    rms = float(np.sqrt(np.mean(x.astype(np.float64) ** 2))) if len(x) else 0.0
    return {
        "duracion_s": round(len(x) / SR, 3),
        "pico_dbfs": round(20 * np.log10(pico + 1e-12), 2),
        "rms_dbfs": round(20 * np.log10(rms + 1e-12), 2),
    }


def _entrada_manifiesto(nombre: str) -> dict:
    _funcion, categoria, es_loop, _calidad = CATALOGO[nombre]
    destino = DIR_AUDIO / f"{nombre}.ogg"
    canales = 2 if categoria in ("musica", "ambiente") else 1
    entrada = {
        "archivo": destino.name,
        "categoria": categoria,
        "loop": es_loop,
        "canales": canales,
        "bytes": destino.stat().st_size,
    }
    entrada.update(medir_ogg(destino, canales))
    return entrada


def _escribir_manifiesto(manifiesto: dict) -> None:
    ordenado = {n: manifiesto[n] for n in CATALOGO if n in manifiesto}
    (DIR_AUDIO / "manifest_audio.json").write_text(
        json.dumps(ordenado, indent=1, ensure_ascii=False) + "\n")


def generar(nombres) -> dict:
    DIR_AUDIO.mkdir(parents=True, exist_ok=True)
    manifiesto = {}
    ruta_manifiesto = DIR_AUDIO / "manifest_audio.json"
    if ruta_manifiesto.exists() and set(nombres) != set(CATALOGO):
        manifiesto = json.loads(ruta_manifiesto.read_text())
    for nombre in nombres:
        funcion, categoria, es_loop, calidad = CATALOGO[nombre]
        x = funcion()
        destino = DIR_AUDIO / f"{nombre}.ogg"
        codificar_ogg(x, destino, calidad, nombre)
        manifiesto[nombre] = _entrada_manifiesto(nombre)
        _escribir_manifiesto(manifiesto)  # incremental: un fallo no lo pierde
        e = manifiesto[nombre]
        print(f"{nombre:34s} {categoria:9s} "
              f"{e['duracion_s']:6.2f} s  "
              f"{'loop' if es_loop else '    '}  "
              f"pico {e['pico_dbfs']:6.2f} dBFS  "
              f"RMS {e['rms_dbfs']:6.2f} dBFS  "
              f"{e['bytes'] / 1024:8.1f} KiB", flush=True)
    total = sum(v["bytes"] for v in manifiesto.values())
    print(f"\n{len(manifiesto)} archivos en el manifiesto, "
          f"{total / 1024 / 1024:.2f} MiB en {DIR_AUDIO}")
    return manifiesto


def reconstruir_manifiesto() -> dict:
    """Rellena el manifiesto midiendo los .ogg que ya existen en disco."""
    manifiesto = {}
    for nombre in CATALOGO:
        if (DIR_AUDIO / f"{nombre}.ogg").exists():
            manifiesto[nombre] = _entrada_manifiesto(nombre)
    _escribir_manifiesto(manifiesto)
    print(f"Manifiesto reconstruido: {len(manifiesto)} archivos")
    return manifiesto


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--solo", default="",
                    help="lista separada por comas de nombres a regenerar")
    ap.add_argument("--reconstruir-manifiesto", action="store_true",
                    help="solo remide los .ogg existentes y reescribe el "
                         "manifiesto")
    args = ap.parse_args()
    if args.reconstruir_manifiesto:
        reconstruir_manifiesto()
        return 0
    if args.solo:
        nombres = [n.strip() for n in args.solo.split(",") if n.strip()]
        desconocidos = [n for n in nombres if n not in CATALOGO]
        if desconocidos:
            print(f"Nombres desconocidos: {desconocidos}", file=sys.stderr)
            return 2
    else:
        nombres = list(CATALOGO)
    generar(nombres)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
